import pathlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import call, patch

from minchin.releaser.imports import sort_imports


class TestImportSorting(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        for name in ("source files", "tests"):
            folder = self.root / name
            folder.mkdir()
            (folder / "sample.py").write_text("from os import getenv, getcwd\n")

    @patch("minchin.releaser.imports.isort.file")
    def test_unconfigured_project_uses_isort(self, sort):
        (self.root / "pyproject.toml").write_text("# [tool.ruff]\n[tool.isort]\n")
        sort_imports(self.root, "source files", "tests")
        self.assertEqual(
            sort.call_args_list,
            [
                call(self.root / "source files" / "sample.py"),
                call(self.root / "tests" / "sample.py"),
            ],
        )

    @patch("minchin.releaser.imports.isort.file")
    @patch("minchin.releaser.imports.shutil.which", return_value="ruff")
    @patch("minchin.releaser.imports.subprocess.run")
    def test_ruff_configs_take_precedence(self, run, which, sort):
        for name, content in (
            ("pyproject.toml", "[tool.isort]\n[tool.ruff.lint.isort]\n"),
            ("ruff.toml", ""),
            (".ruff.toml", ""),
        ):
            with self.subTest(name=name):
                config = self.root / name
                config.write_text(content)
                sort_imports(self.root, "source files")
                config.unlink()
                run.assert_called_once()
                args, kwargs = run.call_args
                self.assertEqual(
                    args[0][:5], ["ruff", "check", "--select", "I001", "--fix"]
                )
                self.assertEqual(args[0][-2:], ["--", self.root / "source files"])
                self.assertEqual(kwargs, {"cwd": self.root, "check": True})
                run.reset_mock()
        sort.assert_not_called()

    @patch("minchin.releaser.imports.shutil.which", return_value=None)
    def test_missing_ruff_stops_release(self, which):
        (self.root / "ruff.toml").touch()
        with self.assertRaisesRegex(FileNotFoundError, "--skip-isort"):
            sort_imports(self.root, "source files", "none")

    @patch("minchin.releaser.imports.shutil.which", return_value="ruff")
    @patch("minchin.releaser.imports.subprocess.run")
    def test_ruff_failure_stops_release(self, run, which):
        (self.root / "ruff.toml").touch()
        run.side_effect = subprocess.CalledProcessError(2, "ruff")
        with self.assertRaises(subprocess.CalledProcessError):
            sort_imports(self.root, "source files")

    @unittest.skipUnless(shutil.which("ruff"), "Ruff not installed")
    def test_real_ruff_respects_project_settings_and_keeps_unused_imports(self):
        (self.root / "pyproject.toml").write_text(
            "[tool.ruff.lint.isort]\nforce-single-line = true\n"
        )
        sort_imports(self.root, "source files", "tests")
        for name in ("source files", "tests"):
            self.assertEqual(
                (self.root / name / "sample.py").read_text(),
                "from os import getcwd\nfrom os import getenv\n",
            )
