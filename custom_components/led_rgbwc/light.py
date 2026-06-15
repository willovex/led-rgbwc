"""LED RGBWC light platform - controls Tuya LED strips via paint_data (DP61)."""
from __future__ import annotations
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_HS_COLOR,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    PLATFORM_SCHEMA,
)
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant, callback
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.event import async_track_state_change_event

_LOGGER = logging.getLogger(__name__)

CONF_LIGHTS     = "lights"
CONF_UNDERLYING = "underlying_entity"
CONF_PAINT      = "paint_entity"
CONF_NAME       = "name"
CONF_UNIQUE_ID  = "unique_id"

LIGHT_SCHEMA = vol.Schema({
    vol.Required(CONF_NAME):       cv.string,
    vol.Optional(CONF_UNIQUE_ID):  cv.string,
    vol.Required(CONF_UNDERLYING): cv.entity_id,
    vol.Required(CONF_PAINT):      cv.entity_id,
})

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend({
    vol.Required(CONF_LIGHTS): vol.All(cv.ensure_list, [LIGHT_SCHEMA]),
})

_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


def _b64_3(n: int) -> str:
    return (_B64[(n // 262144) % 64] + _B64[(n // 4096) % 64]
            + _B64[(n // 64) % 64] + _B64[n % 64])


def _encode_white(brightness_ha: int, kelvin: int) -> str:
    br = max(10, min(1000, int(brightness_ha / 255.0 * 1000)))
    tp = max(0,  min(1000, int((kelvin - 2700.0) / 3800.0 * 1000.0)))
    p5, p6 = (br // 256) % 256, br % 256
    p7, p8 = (tp // 256) % 256, tp % 256
    return "AAAA" + _b64_3(20 * 65536 + p5) + _b64_3(p6 * 65536 + p7 * 256 + p8)


def _encode_rgb(brightness_ha: int, hue: float, saturation: float) -> str:
    vv = max(10, min(1000, int(brightness_ha / 255.0 * 1000)))
    hh = int(round(hue)) % 360
    ss = max(0,  min(1000, int(saturation / 100.0 * 1000)))
    h_hi, h_lo = (hh // 256) % 256, hh % 256
    s_hi, s_lo = (ss // 256) % 256, ss % 256
    v_hi, v_lo = (vv // 256) % 256, vv % 256
    b3p = v_hi * 65536 + v_lo * 256
    return ("AAEA"
            + _b64_3(20 * 65536 + h_hi)
            + _b64_3(h_lo * 65536 + s_hi * 256 + s_lo)
            + _B64[(b3p // 262144) % 64] + _B64[(b3p // 4096) % 64]
            + _B64[(b3p // 64) % 64] + "=")


async def async_setup_platform(
    hass: HomeAssistant,
    config: dict,
    async_add_entities,
    discovery_info=None,
) -> None:
    async_add_entities([
        LedRGBWCLight(
            name=lc[CONF_NAME],
            unique_id=lc.get(CONF_UNIQUE_ID),
            underlying=lc[CONF_UNDERLYING],
            paint=lc[CONF_PAINT],
        )
        for lc in config[CONF_LIGHTS]
    ])


class LedRGBWCLight(LightEntity):
    """Pasek LED RGBWC — sterowany przez paint_data (Tuya DP61)."""

    _attr_min_color_temp_kelvin = 2700
    _attr_max_color_temp_kelvin = 6500
    _attr_supported_color_modes = {ColorMode.HS, ColorMode.COLOR_TEMP}
    _attr_should_poll = False

    def __init__(self, name: str, unique_id: str | None,
                 underlying: str, paint: str) -> None:
        self._attr_name             = name
        self._attr_unique_id        = unique_id
        self._underlying            = underlying
        self._paint                 = paint
        self._attr_is_on            = False
        self._attr_brightness       = 255
        self._attr_color_mode       = ColorMode.COLOR_TEMP
        self._attr_color_temp_kelvin = 2700
        self._attr_hs_color         = (0.0, 100.0)

    async def async_added_to_hass(self) -> None:
        @callback
        def _on_state(event: Any) -> None:
            s = event.data.get("new_state")
            if s is not None:
                self._attr_is_on = s.state == STATE_ON
                self.async_write_ha_state()

        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self._underlying], _on_state
            )
        )
        s = self.hass.states.get(self._underlying)
        if s:
            self._attr_is_on = s.state == STATE_ON

    async def async_turn_on(self, **kwargs: Any) -> None:
        brightness = max(10, min(255, int(
            kwargs.get(ATTR_BRIGHTNESS, self._attr_brightness)
        )))

        if ATTR_HS_COLOR in kwargs:
            h, s = kwargs[ATTR_HS_COLOR]
            self._attr_hs_color    = (float(h), float(s))
            self._attr_color_mode  = ColorMode.HS
            self._attr_brightness  = brightness
            paint = _encode_rgb(brightness, h, s)

        elif ATTR_RGB_COLOR in kwargs:
            r, g, b = [x / 255.0 for x in kwargs[ATTR_RGB_COLOR]]
            mx, mn = max(r, g, b), min(r, g, b)
            delta = mx - mn
            if delta == 0:
                h = 0.0
            elif mx == r:
                h = 60.0 * (((g - b) / delta) % 6)
            elif mx == g:
                h = 60.0 * ((b - r) / delta + 2)
            else:
                h = 60.0 * ((r - g) / delta + 4)
            sat = 0.0 if mx == 0 else (delta / mx * 100.0)
            self._attr_hs_color    = (h, sat)
            self._attr_color_mode  = ColorMode.HS
            self._attr_brightness  = brightness
            paint = _encode_rgb(brightness, h, sat)

        elif ATTR_COLOR_TEMP_KELVIN in kwargs:
            k = max(2700, min(6500, int(kwargs[ATTR_COLOR_TEMP_KELVIN])))
            self._attr_color_temp_kelvin = k
            self._attr_color_mode  = ColorMode.COLOR_TEMP
            self._attr_brightness  = brightness
            paint = _encode_white(brightness, k)

        else:
            self._attr_brightness = brightness
            if self._attr_color_mode == ColorMode.HS:
                h, s = self._attr_hs_color
                paint = _encode_rgb(brightness, h, s)
            else:
                k = self._attr_color_temp_kelvin or 2700
                paint = _encode_white(brightness, k)

        self._attr_is_on = True
        self.async_write_ha_state()

        await self.hass.services.async_call(
            "text", "set_value",
            {"entity_id": self._paint, "value": paint},
            blocking=True,
        )
        await self.hass.services.async_call(
            "light", "turn_on",
            {"entity_id": self._underlying},
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._attr_is_on = False
        self.async_write_ha_state()
        await self.hass.services.async_call(
            "light", "turn_off",
            {"entity_id": self._underlying},
        )
