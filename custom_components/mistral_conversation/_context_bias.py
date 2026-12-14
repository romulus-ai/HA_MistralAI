"""Context bias for speech-to-text: terms Voxtral should spell right (MA-18)."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from homeassistant.components.conversation import DOMAIN as CONVERSATION_DOMAIN
from homeassistant.components.homeassistant.exposed_entities import (
    async_should_expose,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr

from .const import STT_CONTEXT_TERM_MAX_CHARS


def _clean(terms: Iterable[Any], seen: set[str]) -> list[str]:
    """Trimmed, non-empty, shortened terms not in *seen*; adds them to *seen*."""
    cleaned: list[str] = []
    for term in terms:
        if not isinstance(term, str):
            continue
        term = term.strip()[:STT_CONTEXT_TERM_MAX_CHARS].strip()
        key = term.casefold()
        if term and key not in seen:
            seen.add(key)
            cleaned.append(term)
    return cleaned


def build_context_bias(
    own_terms: Iterable[Any], home_names: Iterable[Any], limit: int
) -> tuple[list[str], int]:
    """The entries to send, and how many were left out over *limit*.

    The user's own terms come first, then the home names that do not repeat
    one of them (ignoring case). The limit applies to all of them together.
    """
    seen: set[str] = set()
    terms = _clean(own_terms, seen) + _clean(home_names, seen)
    limit = max(limit, 0)
    return terms[:limit], max(len(terms) - limit, 0)


def count_context_bias(
    own_terms: Iterable[Any], home_names: Iterable[Any]
) -> tuple[int, int]:
    """How many own terms there are, and how many home names come on top."""
    seen: set[str] = set()
    return len(_clean(own_terms, seen)), len(_clean(home_names, seen))


def _sorted(names: set[str]) -> list[str]:
    return sorted(names, key=str.casefold)


@callback
def async_home_names(hass: HomeAssistant) -> list[str]:
    """Names Assist knows for the entities exposed to it.

    Aliases first, then the areas and floors that hold an exposed entity
    (names and aliases), then the entity names: the user picked aliases for
    speaking, and areas appear in most commands. Each group is sorted, so
    the same home always gives the same list.
    """
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    aliases: set[str] = set()
    names: set[str] = set()
    area_ids: set[str] = set()

    for state in hass.states.async_all():
        if not async_should_expose(hass, CONVERSATION_DOMAIN, state.entity_id):
            continue
        names.add(state.name)
        if (entry := entities.async_get(state.entity_id)) is None:
            continue
        # The list also holds a marker for "the entity's own name"; that name
        # is added below with the entity names.
        aliases.update(a for a in entry.aliases if isinstance(a, str))
        area_id = entry.area_id
        if area_id is None and entry.device_id is not None:
            device = devices.async_get(entry.device_id)
            area_id = device.area_id if device else None
        if area_id is not None:
            area_ids.add(area_id)

    areas = ar.async_get(hass)
    places: set[str] = set()
    floor_ids: set[str] = set()
    for area_id in area_ids:
        if (area := areas.async_get_area(area_id)) is None:
            continue
        places.add(area.name)
        places.update(area.aliases)
        if area.floor_id is not None:
            floor_ids.add(area.floor_id)

    floors = fr.async_get(hass)
    floor_places: set[str] = set()
    for floor_id in floor_ids:
        if (floor := floors.async_get_floor(floor_id)) is not None:
            floor_places.add(floor.name)
            floor_places.update(floor.aliases)

    return [
        *_sorted(aliases),
        *_sorted(places),
        *_sorted(floor_places),
        *_sorted(names),
    ]
