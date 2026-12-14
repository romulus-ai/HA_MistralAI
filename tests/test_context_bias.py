"""Context bias for speech-to-text (MA-18): own terms and names from the home."""
from __future__ import annotations

from homeassistant.components.homeassistant.exposed_entities import (
    async_expose_entity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.mistral_conversation._context_bias import (
    async_home_names,
    build_context_bias,
    count_context_bias,
)

# ---------------------------------------------------------------------------
# build_context_bias: the list that is sent
# ---------------------------------------------------------------------------


def test_own_terms_are_trimmed_and_empty_ones_dropped() -> None:
    terms, left_out = build_context_bias(["  Nachtlicht ", "", "   "], [], 100)
    assert terms == ["Nachtlicht"]
    assert left_out == 0


def test_repeated_terms_are_sent_once_ignoring_case() -> None:
    terms, _ = build_context_bias(["Hue Go", "hue go"], ["HUE GO", "Serre"], 100)
    assert terms == ["Hue Go", "Serre"]


def test_long_terms_are_cut() -> None:
    terms, _ = build_context_bias(["x" * 500], [], 100)
    assert terms == ["x" * 200]


def test_values_that_are_not_text_are_ignored() -> None:
    terms, _ = build_context_bias(["Licht an", None, 3], [None], 100)
    assert terms == ["Licht an"]


def test_own_terms_come_before_home_names() -> None:
    terms, left_out = build_context_bias(["Nachtlicht"], ["Keuken", "Serre"], 100)
    assert terms == ["Nachtlicht", "Keuken", "Serre"]
    assert left_out == 0


def test_limit_counts_own_terms_and_home_names_together() -> None:
    own = [f"term {i}" for i in range(5)]
    terms, left_out = build_context_bias(own, ["Keuken", "Serre"], 6)
    assert terms == [*own, "Keuken"]
    assert left_out == 1


def test_limit_also_cuts_own_terms() -> None:
    own = [f"term {i}" for i in range(150)]
    terms, left_out = build_context_bias(own, ["Keuken"], 100)
    assert terms == own[:100]
    assert left_out == 51


def test_counts_do_not_count_a_home_name_twice() -> None:
    assert count_context_bias(["Serre", " ", "Hue Go"], ["serre", "Keuken"]) == (2, 1)


# ---------------------------------------------------------------------------
# async_home_names: what Assist knows about the home
# ---------------------------------------------------------------------------


async def _home(hass: HomeAssistant) -> None:
    """A light in the living room (via its device), a hidden sensor, a switch."""
    assert await async_setup_component(hass, "homeassistant", {})
    config_entry = MockConfigEntry(domain="test")
    config_entry.add_to_hass(hass)
    floor = fr.async_get(hass).async_create("Erdgeschoss", aliases={"EG"})
    living = ar.async_get(hass).async_create(
        "Wohnzimmer", aliases={"Stube"}, floor_id=floor.floor_id
    )
    cellar = ar.async_get(hass).async_create("Keller")
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("test", "lamp")}
    )
    devices.async_update_device(device.id, area_id=living.id)

    entities = er.async_get(hass)
    light = entities.async_get_or_create(
        "light", "test", "lamp", device_id=device.id, suggested_object_id="lamp"
    )
    entities.async_update_entity(light.entity_id, aliases=["Leselampe"])
    hass.states.async_set(light.entity_id, "on", {"friendly_name": "Deckenlampe"})
    async_expose_entity(hass, "conversation", light.entity_id, True)

    hidden = entities.async_get_or_create(
        "sensor", "test", "secret", suggested_object_id="secret"
    )
    entities.async_update_entity(hidden.entity_id, area_id=cellar.id)
    hass.states.async_set(hidden.entity_id, "1", {"friendly_name": "Tresor"})
    async_expose_entity(hass, "conversation", hidden.entity_id, False)

    switch = entities.async_get_or_create(
        "switch", "test", "fan", suggested_object_id="fan"
    )
    hass.states.async_set(switch.entity_id, "off", {"friendly_name": "Ventilator"})
    async_expose_entity(hass, "conversation", switch.entity_id, True)


async def test_home_names_order_aliases_places_then_entities(
    hass: HomeAssistant,
) -> None:
    await _home(hass)
    assert async_home_names(hass) == [
        "Leselampe",
        "Stube",
        "Wohnzimmer",
        "EG",
        "Erdgeschoss",
        "Deckenlampe",
        "Ventilator",
    ]


async def test_home_names_skip_entities_not_exposed_and_their_area(
    hass: HomeAssistant,
) -> None:
    await _home(hass)
    names = async_home_names(hass)
    assert "Tresor" not in names
    assert "Keller" not in names


async def test_entity_without_registry_entry_gives_its_name(
    hass: HomeAssistant,
) -> None:
    assert await async_setup_component(hass, "homeassistant", {})
    hass.states.async_set("light.legacy", "on", {"friendly_name": "Altes Licht"})
    async_expose_entity(hass, "conversation", "light.legacy", True)
    assert async_home_names(hass) == ["Altes Licht"]
