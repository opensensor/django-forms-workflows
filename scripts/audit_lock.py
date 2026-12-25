"""Audit every locked version, including alternate Python-version resolutions."""

import argparse
import json
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


def only_unpatched_imagemath(report):
    """Match exactly the reviewed advisory on the isolated Pillow audit."""
    dependencies = report["dependencies"]
    if len(dependencies) != 1:
        return False
    dep = dependencies[0]
    return (
        dep["name"] == "pillow"
        and dep["version"] == "13.0.0"
        and "skip_reason" not in dep
        and len(dep["vulns"]) == 1
        and dep["vulns"][0]["id"] == "CVE-2026-137940"
        and dep["vulns"][0]["fix_versions"] == []
    )


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--warn-unpatched-imagemath", action="store_true")
args = parser.parse_args()

with Path("poetry.lock").open("rb") as source:
    packages = tomllib.load(source)["package"]

# pip-audit rejects duplicate names, so audit alternate versions in separate batches.
batches = []
for package in packages:
    name, version = package["name"], package["version"]
    for batch in batches:
        if name not in batch:
            batch[name] = version
            break
    else:
        batches.append({name: version})

# Neither this package nor WeasyPrint 70 uses ImageMath. Revisit the exception
# if either the locked PDF stack or our use of Pillow changes.
reviewed = (
    args.warn_unpatched_imagemath
    and batches[0].get("weasyprint") == "70.0"
    and batches[0].get("pillow") == "13.0.0"
    and all(
        "imagemath" not in path.read_text(encoding="utf-8").lower()
        for path in Path("django_forms_workflows").rglob("*.py")
    )
)
if reviewed:
    batches.append({"pillow": batches[0].pop("pillow")})

failed = False
with tempfile.TemporaryDirectory() as directory:
    for number, batch in enumerate(batches):
        path = Path(directory) / f"requirements-{number}.txt"
        path.write_text(
            "".join(f"{name}=={version}\n" for name, version in batch.items())
        )
        check_pillow = reviewed and batch is batches[-1]
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip_audit",
                "-r",
                str(path),
                "--no-deps",
                "--disable-pip",
                *(["--format", "json", "--desc", "off"] if check_pillow else []),
            ],
            stdout=subprocess.PIPE if check_pillow else None,
            check=False,
        )
        if check_pillow:
            print(result.stdout.decode(), flush=True)
            if result.returncode == 1 and only_unpatched_imagemath(
                json.loads(result.stdout)
            ):
                print(
                    "::warning file=poetry.lock::Pillow 13.0.0 CVE-2026-137940 has no "
                    "listed fix. The PDF stack does not use ImageMath. Upgrade Pillow "
                    "and remove this exception when a fix is available."
                )
                continue
        failed |= result.returncode != 0
sys.exit(int(failed))
