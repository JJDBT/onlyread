"""Unit tests for the private-data scrub check helpers (harness/scrub_check.py).

All values are made up. Real-looking strings are assembled from pieces so this
file itself does not trip the scrub check it tests.
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import scrub_check


def param(name: str, value: str) -> str:
    return "?" + name + "=" + value


class PlaceholderTests(unittest.TestCase):
    def test_redacted_placeholders(self):
        for value in ["REDACTED", "REDACTEDXXXX", "REDACTED123XXX", "REDACT"]:
            with self.subTest(value=value):
                self.assertTrue(scrub_check.placeholder(value))

    def test_numeric_and_x_placeholders(self):
        for value in ["000000", "000123", "99999", "999999", "XXXXX"]:
            with self.subTest(value=value):
                self.assertTrue(scrub_check.placeholder(value))

    def test_template_and_uuid_placeholders(self):
        self.assertTrue(scrub_check.placeholder("{token}"))
        self.assertTrue(scrub_check.placeholder(
            "00000000-0000-4000-8000-" + "0" * 12))

    def test_synthetic_tokens(self):
        self.assertTrue(scrub_check.SYNTHETIC_TOKENS)
        for value in scrub_check.SYNTHETIC_TOKENS:
            with self.subTest(value=value):
                self.assertTrue(scrub_check.placeholder(value))

    def test_real_looking_values_are_not_placeholders(self):
        for value in ["AbC123xYz9", "a1b2c3d4e5f6", "hello-world-42"]:
            with self.subTest(value=value):
                self.assertFalse(scrub_check.placeholder(value))


class TokenHitsTests(unittest.TestCase):
    def test_real_looking_session_params_count(self):
        for name in ["fb_dtsg", "at", "session_id"]:
            with self.subTest(name=name):
                text = param(name, "AbC123xYz9QwErTy")
                self.assertEqual(scrub_check.token_hits(text, False, False), 1)

    def test_same_length_placeholders_do_not_count(self):
        for name in ["fb_dtsg", "at", "session_id"]:
            with self.subTest(name=name):
                text = param(name, "REDACTED" + "X" * 8)
                self.assertEqual(scrub_check.token_hits(text, False, False), 0)

    def test_google_api_key_counts(self):
        key = "AI" + "za" + "Sy" + "A" * 33
        self.assertEqual(scrub_check.token_hits(key, False, False), 1)

    def test_exempt_google_keys_do_not_count(self):
        redacted = "AI" + "za" + "SyREDACTED" + "X" * 25
        self.assertEqual(scrub_check.token_hits(redacted, False, False), 0)
        whatsapp = "AI" + "za" + "SyDR5yfaG7OG8sMTUj8kfQEb8T9pN8BM6Lk"
        self.assertEqual(scrub_check.token_hits(whatsapp, False, False), 0)

    def test_gmail_ids_only_when_recorded_or_vectors(self):
        text = "thread" + "-f:r" + "1" * 16
        self.assertEqual(scrub_check.token_hits(text, False, False), 0)
        self.assertEqual(scrub_check.token_hits(text, True, False), 1)
        self.assertEqual(scrub_check.token_hits(text, False, True), 1)

    def test_gmail_placeholder_id_never_counts(self):
        text = "msg" + "-a:r" + "9" * 14 + "12"
        self.assertEqual(scrub_check.token_hits(text, True, True), 0)

    def test_message_id_only_when_recorded_or_vectors(self):
        text = "<" + "a" * 24 + "@mail" + ".gmail>"
        self.assertEqual(scrub_check.token_hits(text, False, False), 0)
        self.assertEqual(scrub_check.token_hits(text, True, False), 1)
        self.assertEqual(scrub_check.token_hits(text, False, True), 1)

    def test_uuid_only_when_recorded(self):
        text = "123e4567-e89b-12d3-a456-" + "426614174000"
        self.assertEqual(scrub_check.token_hits(text, False, False), 0)
        self.assertEqual(scrub_check.token_hits(text, False, True), 0)
        self.assertEqual(scrub_check.token_hits(text, True, False), 1)

    def test_uuid_placeholder_never_counts(self):
        text = "00000000-0000-4000-8000-" + "0" * 12
        self.assertEqual(scrub_check.token_hits(text, True, True), 0)

    def test_fb_session_only_when_recorded_or_vectors(self):
        text = "web" + "SessionId" + '":"' + "abc123:def456:"
        self.assertEqual(scrub_check.token_hits(text, False, False), 0)
        self.assertEqual(scrub_check.token_hits(text, True, False), 1)
        self.assertEqual(scrub_check.token_hits(text, False, True), 1)

    def test_fb_session_placeholder_never_counts(self):
        text = "web" + "SessionId" + '":"' + "abc123:sess42:"
        self.assertEqual(scrub_check.token_hits(text, True, True), 0)

    def test_both_flags_do_not_double_count(self):
        gmail = "thread" + "-f:r" + "1" * 16
        self.assertEqual(scrub_check.token_hits(gmail, True, True), 1)
        uuid = "123e4567-e89b-12d3-a456-" + "426614174000"
        self.assertEqual(scrub_check.token_hits(uuid, True, True), 1)

    def test_synthetic_token_param_does_not_count(self):
        for value in scrub_check.SYNTHETIC_TOKENS:
            with self.subTest(value=value):
                text = param("session_id", value)
                self.assertEqual(scrub_check.token_hits(text, True, True), 0)

    def test_mixed_hits_add_up(self):
        text = param("at", "AbC123xYz9QwErTy") + "&" + param("fb_dtsg", "REDACTED" + "X" * 8)[1:]
        self.assertEqual(scrub_check.token_hits(text, False, False), 1)

    def test_plain_synthetic_value_stays_clean(self):
        text = "hello world, this is a made-up example with no identifiers"
        self.assertEqual(scrub_check.token_hits(text, True, True), 0)


if __name__ == "__main__":
    unittest.main()
