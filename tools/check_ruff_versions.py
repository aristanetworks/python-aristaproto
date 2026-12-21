"""Check that the developer Ruff hook and locked CI tools select one version."""

import argparse
import re
import sys
from pathlib import Path

import tomllib
import yaml


def check_versions(root: Path) -> dict[str, str]:
    hook_text = (root / ".pre-commit-config.yaml").read_text()
    hooks = yaml.safe_load(hook_text)["repos"]
    ruff_hooks = [
        hook
        for hook in hooks
        if hook.get("repo") == "https://github.com/astral-sh/ruff-pre-commit"
    ]
    if len(ruff_hooks) != 1:
        raise ValueError("Expected exactly one Ruff hook repository")
    revision = ruff_hooks[0]["rev"]
    # Renovate maintains both the immutable SHA and this frozen version label.
    frozen_versions = re.findall(
        rf"^[ \t]*rev:[ \t]*{re.escape(revision)}[ \t]+#[ \t]*frozen:[ \t]*v(\d+\.\d+\.\d+)[ \t]*$",
        hook_text,
        re.MULTILINE,
    )
    if len(frozen_versions) != 1:
        raise ValueError("Expected a frozen Ruff version label beside its revision")

    manifest = tomllib.loads((root / "pyproject.toml").read_text())
    lint_pins = [
        match.group(1)
        for requirement in manifest["dependency-groups"]["lint"]
        if isinstance(requirement, str)
        and (match := re.fullmatch(r"ruff==(\d+\.\d+\.\d+)", requirement))
    ]
    if len(lint_pins) != 1:
        raise ValueError("Expected exactly one explicit Ruff pin in the lint group")
    lock = tomllib.loads((root / "uv.lock").read_text())
    lock_versions = [
        package["version"] for package in lock["package"] if package["name"] == "ruff"
    ]
    if len(lock_versions) != 1:
        raise ValueError("Expected exactly one Ruff version in uv.lock")
    versions = {
        "hook": frozen_versions[0],
        "lint": lint_pins[0],
        "lock": lock_versions[0],
    }
    if len(set(versions.values())) != 1:
        raise ValueError(
            "Ruff version mismatch: "
            + ", ".join(f"{name}={version}" for name, version in versions.items())
        )
    return versions


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    args = parser.parse_args()
    try:
        versions = check_versions(args.root)
    except (KeyError, OSError, TypeError, ValueError, yaml.YAMLError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"Ruff versions aligned: hook/lint/lock = {versions['hook']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
