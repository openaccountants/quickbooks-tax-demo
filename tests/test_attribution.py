from __future__ import annotations

import contextlib
import io
import unittest
from unittest import mock

import pipeline
from oa_client import OAClient, format_trust


class AttributionTests(unittest.TestCase):
    def test_mock_skill_has_no_accountant_signoff(self) -> None:
        oa = OAClient(token=None)
        self.assertFalse(oa.live)
        skill = oa.get_skill("us-bookkeeping-coding")
        self.assertIsNone(skill.get("verifier"))
        self.assertEqual(skill["approval"]["status"], "sample_fixture")
        self.assertIsNone(skill["approval"]["accountant"])

    def test_mock_pipeline_output_marks_fixture_and_never_signed_off(self) -> None:
        buf = io.StringIO()
        with mock.patch.object(pipeline, "OAClient", return_value=OAClient(token=None)):
            with contextlib.redirect_stdout(buf):
                rc = pipeline.main(["pipeline.py"])
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("bundled sample fixture", out.lower())
        self.assertNotIn("signed off by", out.lower())
        self.assertNotIn("approved by", out.lower())

    def test_live_approved_prints_accountant(self) -> None:
        skill = {
            "tier": 1,
            "approval": {
                "status": "approved",
                "label": "Accountant-approved",
                "accountant": {"name": "Jane Doe, CPA"},
            },
        }
        self.assertEqual(format_trust(skill, live=True), "tier 1, approved by Jane Doe, CPA")

    def test_live_not_yet_approved_never_prints_accountant(self) -> None:
        skill = {
            "tier": 1,
            "verifier": "Legacy Name",
            "approval": {
                "status": "not_yet_approved",
                "label": "Not yet approved",
                "accountant": None,
            },
        }
        trust = format_trust(skill, live=True)
        self.assertEqual(trust, "tier 1, live skill, not yet accountant-approved")
        self.assertNotIn("approved by", trust.lower())
        self.assertNotIn("signed off by", trust.lower())

    def test_live_approved_without_name_falls_back_to_unapproved(self) -> None:
        skill = {"tier": 1, "approval": {"status": "approved", "accountant": {"name": "  "}}}
        trust = format_trust(skill, live=True)
        self.assertEqual(trust, "tier 1, live skill, not yet accountant-approved")
        self.assertNotIn("approved by", trust.lower())

    def test_live_missing_or_malformed_approval_never_prints_approved(self) -> None:
        for payload in (
            {"tier": 1, "verifier": "Legacy Lead"},
            {"tier": 1, "verifier": "Legacy Lead", "approval": None},
            {"tier": 1, "verifier": "Legacy Lead", "approval": "approved"},
            {"tier": 1, "approval": {"status": "approved", "accountant": "Jane Doe, CPA"}},
        ):
            with self.subTest(payload=payload):
                trust = format_trust(payload, live=True)
                self.assertEqual(trust, "tier 1, live skill, not yet accountant-approved")
                self.assertNotIn("approved by", trust.lower())
                self.assertNotIn("signed off by", trust.lower())

    def test_live_pipeline_end_to_end_approved_and_unapproved(self) -> None:
        class _InjectedLiveClient(OAClient):
            def __init__(self, approval_override, verifier_override=None):
                super().__init__(token="live-test-token")
                self._approval_override = approval_override
                self._verifier_override = verifier_override

            def start(self, intent: str, jurisdiction: str) -> dict:
                return OAClient(token=None).start(intent, jurisdiction)

            def get_skill(self, slug: str) -> dict:
                skill = dict(OAClient(token=None).get_skill(slug))
                skill["verifier"] = self._verifier_override
                if self._approval_override is ...:
                    skill.pop("approval", None)
                else:
                    skill["approval"] = self._approval_override
                return skill

        approved_client = _InjectedLiveClient(
            {"status": "approved", "label": "Approved", "accountant": {"name": "Jane Doe, CPA"}}
        )
        buf = io.StringIO()
        with mock.patch.object(pipeline, "OAClient", return_value=approved_client):
            with contextlib.redirect_stdout(buf):
                rc = pipeline.main(["pipeline.py"])
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("approved by Jane Doe, CPA", out)
        self.assertNotIn("bundled sample fixture", out.lower())

        for override in (
            {"status": "not_yet_approved", "label": "Not yet approved", "accountant": None},
            ...,
        ):
            unapproved_client = _InjectedLiveClient(override, verifier_override="Legacy Lead")
            buf = io.StringIO()
            with mock.patch.object(pipeline, "OAClient", return_value=unapproved_client):
                with contextlib.redirect_stdout(buf):
                    rc = pipeline.main(["pipeline.py"])
            out = buf.getvalue()
            self.assertEqual(rc, 0)
            self.assertIn("live skill, not yet accountant-approved", out)
            self.assertNotIn("approved by", out.lower())
            self.assertNotIn("Legacy Lead", out)

    def test_mock_mode_never_prints_approval_even_with_approved_payload(self) -> None:
        skill = {
            "tier": 1,
            "verifier": "Jane Doe, CPA",
            "approval": {"status": "approved", "accountant": {"name": "Jane Doe, CPA"}},
        }
        trust = format_trust(skill, live=False)
        self.assertEqual(trust, "bundled sample fixture, not accountant sign-off")
        self.assertNotIn("approved by", trust.lower())
        self.assertNotIn("signed off by", trust.lower())


if __name__ == "__main__":
    unittest.main()
