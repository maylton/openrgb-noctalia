from __future__ import annotations

import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
SERVICE_PATH = ROOT / "openrgb-noctalia" / "service.luau"


def load_toml(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def function_body(source: str, name: str) -> str:
    match = re.search(
        rf"function {re.escape(name)}\(\)(.*?)\nend",
        source,
        re.DOTALL,
    )
    if match is None:
        raise AssertionError(f"function {name}() not found in service.luau")
    return match.group(1)


class ResumeHandlingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.service = SERVICE_PATH.read_text(encoding="utf-8")
        cls.catalog = load_toml(ROOT / "catalog.toml")["plugin"][0]
        cls.plugin = load_toml(ROOT / "openrgb-noctalia" / "plugin.toml")

    def test_plugin_api_declared_and_supports_on_resume(self):
        # onSuspend/onResume for services require plugin_api >= 48.
        self.assertGreaterEqual(self.catalog["plugin_api"], 48)
        self.assertEqual(self.plugin["plugin_api"], self.catalog["plugin_api"])

    def test_catalog_and_plugin_versions_match(self):
        self.assertEqual(self.catalog["version"], self.plugin["version"])

    def test_on_resume_forgets_previously_applied_color(self):
        body = function_body(self.service, "onResume")
        # The dedupe state must be cleared so the unchanged color is
        # re-sent after wake (devices reset across suspend).
        self.assertIn('lastAppliedInput = ""', body)
        self.assertIn('lastAppliedOutput = ""', body)
        self.assertIn("resumePending = true", body)

    def test_on_resume_clears_stuck_async_flags(self):
        body = function_body(self.service, "onResume")
        # Async callbacks pending at suspend may never fire; their
        # guards must be reset or later applies would be ignored.
        self.assertIn("commandPending = false", body)
        self.assertIn("schemePending = false", body)

    def test_update_retries_resume_apply(self):
        body = function_body(self.service, "update")
        self.assertIn("retryResumeApply()", body)

    def test_resume_hooks_are_defined_for_services(self):
        self.assertIn("function onSuspend()", self.service)
        self.assertIn("function onResume()", self.service)


if __name__ == "__main__":
    unittest.main()
