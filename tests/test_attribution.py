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

    def test_live_legacy_verifier_supported(self) -> None:
        skill = {"tier": 1, "verifier": "Jane Doe, CPA"}
        self.assertEqual(format_trust(skill, live=True), "tier 1, approved by Jane Doe, CPA")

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
