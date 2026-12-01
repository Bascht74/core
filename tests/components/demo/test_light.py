"""The tests for the demo light component."""

from collections.abc import Generator
from datetime import timedelta
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from homeassistant.components.demo import DOMAIN
from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_EFFECT,
    ATTR_MAX_COLOR_TEMP_KELVIN,
    ATTR_MIN_COLOR_TEMP_KELVIN,
    ATTR_RGB_COLOR,
    ATTR_XY_COLOR,
    DOMAIN as LIGHT_DOMAIN,
    LightService,
    LightServiceArgument,
)
from homeassistant.const import STATE_OFF, STATE_ON, Platform, TargetKey
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

ENTITY_LIGHT = "light.bed_light"
ENTITY_MOVE_LIGHT = "light.office_rgbw_lights"


@pytest.fixture
def light_only() -> Generator[None]:
    """Enable only the light platform."""
    with patch(
        "homeassistant.components.demo.COMPONENTS_WITH_CONFIG_ENTRY_DEMO_PLATFORM",
        [Platform.LIGHT],
    ):
        yield


@pytest.fixture(autouse=True)
async def setup_comp(hass: HomeAssistant, light_only: None) -> None:
    """Set up demo component."""
    assert await async_setup_component(
        hass, LIGHT_DOMAIN, {LIGHT_DOMAIN: {"platform": DOMAIN}}
    )
    await hass.async_block_till_done()


async def test_state_attributes(hass: HomeAssistant) -> None:
    """Test light state attributes."""
    await hass.services.async_call(
        LIGHT_DOMAIN,
        LightService.TURN_ON,
        {
            TargetKey.ENTITY_ID: ENTITY_LIGHT,
            LightServiceArgument.XY_COLOR: (0.4, 0.4),
            LightServiceArgument.BRIGHTNESS: 25,
        },
        blocking=True,
    )

    state = hass.states.get(ENTITY_LIGHT)
    assert state.state == STATE_ON
    assert state.attributes.get(ATTR_XY_COLOR) == (0.4, 0.4)
    assert state.attributes.get(ATTR_BRIGHTNESS) == 25
    assert state.attributes.get(ATTR_RGB_COLOR) == (255, 234, 164)
    assert state.attributes.get(ATTR_EFFECT) == "rainbow"

    await hass.services.async_call(
        LIGHT_DOMAIN,
        LightService.TURN_ON,
        {
            TargetKey.ENTITY_ID: ENTITY_LIGHT,
            LightServiceArgument.RGB_COLOR: (251, 253, 255),
        },
        blocking=True,
    )

    state = hass.states.get(ENTITY_LIGHT)
    assert state.attributes.get(ATTR_RGB_COLOR) == (251, 253, 255)
    assert state.attributes.get(ATTR_XY_COLOR) == (0.319, 0.327)

    await hass.services.async_call(
        LIGHT_DOMAIN,
        LightService.TURN_ON,
        {
            TargetKey.ENTITY_ID: ENTITY_LIGHT,
            LightServiceArgument.EFFECT: "off",
            LightServiceArgument.COLOR_TEMP_KELVIN: 2500,
        },
        blocking=True,
    )

    state = hass.states.get(ENTITY_LIGHT)
    assert state.attributes.get(ATTR_COLOR_TEMP_KELVIN) == 2500
    assert state.attributes.get(ATTR_MAX_COLOR_TEMP_KELVIN) == 6535
    assert state.attributes.get(ATTR_MIN_COLOR_TEMP_KELVIN) == 2000
    assert state.attributes.get(ATTR_EFFECT) == "off"

    await hass.services.async_call(
        LIGHT_DOMAIN,
        LightService.TURN_ON,
        {
            TargetKey.ENTITY_ID: ENTITY_LIGHT,
            LightServiceArgument.BRIGHTNESS_PCT: 50,
            LightServiceArgument.COLOR_TEMP_KELVIN: 3000,
        },
        blocking=True,
    )

    state = hass.states.get(ENTITY_LIGHT)
    assert state.attributes.get(ATTR_COLOR_TEMP_KELVIN) == 3000
    assert state.attributes.get(ATTR_BRIGHTNESS) == 128


async def test_turn_off(hass: HomeAssistant) -> None:
    """Test light turn off method."""
    await hass.services.async_call(
        LIGHT_DOMAIN,
        LightService.TURN_ON,
        {TargetKey.ENTITY_ID: ENTITY_LIGHT},
        blocking=True,
    )

    state = hass.states.get(ENTITY_LIGHT)
    assert state.state == STATE_ON

    await hass.services.async_call(
        LIGHT_DOMAIN,
        LightService.TURN_OFF,
        {TargetKey.ENTITY_ID: ENTITY_LIGHT},
        blocking=True,
    )

    state = hass.states.get(ENTITY_LIGHT)
    assert state.state == STATE_OFF


async def test_turn_off_without_entity_id(hass: HomeAssistant) -> None:
    """Test light turn off all lights."""
    await hass.services.async_call(
        LIGHT_DOMAIN, LightService.TURN_ON, {TargetKey.ENTITY_ID: "all"}, blocking=True
    )

    state = hass.states.get(ENTITY_LIGHT)
    assert state.state == STATE_ON

    await hass.services.async_call(
        LIGHT_DOMAIN, LightService.TURN_OFF, {TargetKey.ENTITY_ID: "all"}, blocking=True
    )

    state = hass.states.get(ENTITY_LIGHT)
    assert state.state == STATE_OFF


async def _call(hass: HomeAssistant, service: LightService, **data: float) -> None:
    """Call a light action on the light which can move its brightness."""
    await hass.services.async_call(
        LIGHT_DOMAIN,
        service,
        {TargetKey.ENTITY_ID: ENTITY_MOVE_LIGHT, **data},
        blocking=True,
    )


async def _wait(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float
) -> None:
    """Let time pass in the half second steps of the demo light."""
    for _ in range(int(seconds * 2)):
        freezer.tick(timedelta(seconds=0.5))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


def _brightness(hass: HomeAssistant) -> int:
    """Return the brightness of the light which can move its brightness."""
    return hass.states.get(ENTITY_MOVE_LIGHT).attributes[ATTR_BRIGHTNESS]


async def test_brightness_up_until_stopped(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Test the brightness rises until it is stopped."""
    await _call(hass, LightService.TURN_ON, brightness=100)

    await _call(hass, LightService.BRIGHTNESS_UP, sweep_time=10)
    await _wait(hass, freezer, 2)
    # 2 s of a 10 s sweep over the range 1..255: 100 + 254 * 2 / 10 = 150.8, rounded 151
    assert _brightness(hass) == 151

    await _call(hass, LightService.BRIGHTNESS_STOP)
    await _wait(hass, freezer, 2)
    assert _brightness(hass) == 151


async def test_brightness_up_ends_at_maximum(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Test the brightness rises no higher than the maximum."""
    await _call(hass, LightService.TURN_ON, brightness=200)

    await _call(hass, LightService.BRIGHTNESS_UP)
    await _wait(hass, freezer, 1)
    # The default sweep time is 5 s: 200 + 254 * 1 / 5 = 250.8, rounded 251
    assert _brightness(hass) == 251

    await _wait(hass, freezer, 4)
    assert _brightness(hass) == 255


async def test_brightness_up_turns_light_on(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Test raising the brightness of a light which is off starts at the bottom."""
    await _call(hass, LightService.TURN_OFF)

    await _call(hass, LightService.BRIGHTNESS_UP, sweep_time=10)
    assert hass.states.get(ENTITY_MOVE_LIGHT).state == STATE_ON
    assert _brightness(hass) == 1

    await _wait(hass, freezer, 1)
    # 1 s of a 10 s sweep: 1 + 254 * 1 / 10 = 26.4, rounded 26
    assert _brightness(hass) == 26


async def test_brightness_down_ends_at_minimum(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Test lowering the brightness never turns the light off."""
    await _call(hass, LightService.TURN_ON, brightness=50)

    await _call(hass, LightService.BRIGHTNESS_DOWN)
    await _wait(hass, freezer, 5)
    assert hass.states.get(ENTITY_MOVE_LIGHT).state == STATE_ON
    assert _brightness(hass) == 1


async def test_brightness_down_keeps_light_off(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Test lowering the brightness of a light which is off does nothing."""
    await _call(hass, LightService.TURN_ON, brightness=100)
    await _call(hass, LightService.TURN_OFF)

    await _call(hass, LightService.BRIGHTNESS_DOWN)
    await _wait(hass, freezer, 1)
    assert hass.states.get(ENTITY_MOVE_LIGHT).state == STATE_OFF

    await _call(hass, LightService.TURN_ON)
    assert _brightness(hass) == 100


async def test_brightness_direction_change(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Test a new direction replaces the running one."""
    await _call(hass, LightService.TURN_ON, brightness=100)

    await _call(hass, LightService.BRIGHTNESS_UP, sweep_time=10)
    await _wait(hass, freezer, 2)
    await _call(hass, LightService.BRIGHTNESS_DOWN, sweep_time=10)
    await _wait(hass, freezer, 1)
    # Down from the rounded 151: 151 - 254 * 1 / 10 = 125.6, rounded 126
    assert _brightness(hass) == 126

    # Nothing keeps moving: one stop ends the only running move
    await _call(hass, LightService.BRIGHTNESS_STOP)
    await _wait(hass, freezer, 1)
    assert _brightness(hass) == 126


@pytest.mark.parametrize(
    ("service", "data", "brightness"),
    [
        (LightService.TURN_ON, {LightServiceArgument.BRIGHTNESS: 80}, 80),
        (LightService.TURN_OFF, {}, 100),
    ],
)
async def test_turn_on_and_off_end_brightness_move(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    service: LightService,
    data: dict[str, int],
    brightness: int,
) -> None:
    """Test turning the light on or off ends a running brightness move."""
    await _call(hass, LightService.TURN_ON, brightness=100)
    await _call(hass, LightService.BRIGHTNESS_UP)

    await _call(hass, service, **data)
    await _wait(hass, freezer, 2)

    await _call(hass, LightService.TURN_ON)
    assert _brightness(hass) == brightness


async def test_remove_ends_brightness_move(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Test removing the light ends a running brightness move."""
    await _call(hass, LightService.BRIGHTNESS_UP)

    entity = hass.data[LIGHT_DOMAIN].get_entity(ENTITY_MOVE_LIGHT)
    await entity.async_remove()
    brightness = entity.brightness
    await _wait(hass, freezer, 1)
    assert entity.brightness == brightness
