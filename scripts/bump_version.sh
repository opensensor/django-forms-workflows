#!/usr/bin/env bash
# Usage: ./scripts/bump_version.sh [new_version]
# Omit the version to choose a major, minor, or patch bump interactively.
# Example: ./scripts/bump_version.sh 0.13.4
#
# This script:
#   1. Updates the version in pyproject.toml (the single source of truth)
#   2. Runs ruff format on the package (to keep CI clean)
#   3. Commits the change
#   4. Creates a git tag
#   5. Pushes main + the tag  →  triggers the PyPI publish workflow
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$REPO_DIR"

# Detect current version from pyproject.toml
OLD_VERSION=$(python3 -c "import tomllib; data=tomllib.load(open('pyproject.toml','rb')); print(data['tool']['poetry']['version'])")
NEW_VERSION="${1:-}"
if [[ -z "$NEW_VERSION" ]]; then
  echo "Current version: $OLD_VERSION"
  if [[ ! "$OLD_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "Cannot bump automatically. Specify the new version with $0 <new_version>." >&2
    exit 1
  fi
  IFS=. read -r major minor patch <<< "$OLD_VERSION"
  while true; do
    read -r -p "Enter the version change type (major/minor/patch): " change_type || exit 1
    case "${change_type,,}" in
      major) NEW_VERSION="$((10#$major + 1)).0.0" ;;
      minor) NEW_VERSION="$major.$((10#$minor + 1)).0" ;;
      patch) NEW_VERSION="$major.$minor.$((10#$patch + 1))" ;;
      *)
        echo "Invalid input. Please enter 'major', 'minor', or 'patch'."
        continue
        ;;
    esac
    break
  done
fi
echo "Bumping $OLD_VERSION → $NEW_VERSION"

# 1. Update pyproject.toml
sed -i "s/^version = \"$OLD_VERSION\"/version = \"$NEW_VERSION\"/" pyproject.toml

# Verify the substitution worked
VERIFY=$(python3 -c "import tomllib; data=tomllib.load(open('pyproject.toml','rb')); print(data['tool']['poetry']['version'])")
if [[ "$VERIFY" != "$NEW_VERSION" ]]; then
  echo "ERROR: pyproject.toml version is '$VERIFY', expected '$NEW_VERSION'. Aborting."
  exit 1
fi

# 2. Format (keeps ruff --check happy in CI)
ruff format django_forms_workflows/ 2>/dev/null && echo "ruff format OK" || true

# 3. Commit
PRE_COMMIT_ALLOW_NO_CONFIG=1 git add pyproject.toml
# Also stage any ruff-formatted files
git diff --name-only django_forms_workflows/ | xargs -r git add
PRE_COMMIT_ALLOW_NO_CONFIG=1 git commit -m "chore: bump version $OLD_VERSION → $NEW_VERSION"

# 4. Tag
git tag "v$NEW_VERSION"

# 5. Push main + tag  →  triggers publish-to-pypi.yml
PRE_COMMIT_ALLOW_NO_CONFIG=1 git push origin main --tags

echo ""
echo "✅  Version bumped to $NEW_VERSION, tag v$NEW_VERSION pushed."
echo "    PyPI publish workflow will start shortly:"
echo "    https://github.com/opensensor/django-forms-workflows/actions"

