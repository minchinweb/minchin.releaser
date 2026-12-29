"""Sort imports using the release project's configuration."""

import pathlib
import shutil
import subprocess

import isort

try:
    import tomllib
except ImportError:  # Python < 3.11
    import tomli as tomllib


def _uses_ruff(here):
    if any((here / name).is_file() for name in (".ruff.toml", "ruff.toml")):
        return True
    pyproject = here / "pyproject.toml"
    if not pyproject.is_file():
        return False
    with pyproject.open("rb") as config:
        return "ruff" in tomllib.load(config).get("tool", {})


def sort_imports(here: pathlib.Path, source, test=None):
    """Sort Python imports in the source and optional test directories."""
    paths = [here / source]
    if test is not None and str(test).lower() != "none":
        paths.append(here / test)

    if _uses_ruff(here):
        ruff = shutil.which("ruff")
        if not ruff:
            raise FileNotFoundError(
                "Ruff is configured but not on PATH. Install ruff or use --skip-isort."
            )
        subprocess.run(
            [
                ruff,
                "check",
                "--select",
                "I001",
                "--fix",
                "--config",
                'include = ["*.py"]',
                "--",
                *paths,
            ],
            cwd=here,
            check=True,
        )
    else:
        for path in paths:
            for file in path.rglob("*.py"):
                isort.file(file)
                print(".", end="")
