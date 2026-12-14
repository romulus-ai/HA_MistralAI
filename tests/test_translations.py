"""Every translation has the keys and placeholders of strings.json."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

COMPONENT = Path(__file__).parent.parent / "custom_components" / "mistral_conversation"
TRANSLATIONS = sorted((COMPONENT / "translations").glob("*.json"))


def _flat(node: dict[str, Any], prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in node.items():
        path = f"{prefix}.{key}" if prefix else key
        out.update(_flat(value, path) if isinstance(value, dict) else {path: value})
    return out


def _load(path: Path) -> dict[str, str]:
    return _flat(json.loads(path.read_text(encoding="utf-8")))


def _placeholders(text: str) -> set[str]:
    return set(re.findall(r"\{\w+\}", text))


def test_german_translation_exists() -> None:
    assert "de.json" in {path.name for path in TRANSLATIONS}


@pytest.mark.parametrize("path", TRANSLATIONS, ids=lambda path: path.name)
def test_same_keys_as_strings_json(path: Path) -> None:
    assert set(_load(path)) == set(_load(COMPONENT / "strings.json"))


@pytest.mark.parametrize("path", TRANSLATIONS, ids=lambda path: path.name)
def test_same_placeholders_as_strings_json(path: Path) -> None:
    source = _load(COMPONENT / "strings.json")
    translated = _load(path)
    for key, text in source.items():
        assert _placeholders(translated[key]) == _placeholders(text), key
