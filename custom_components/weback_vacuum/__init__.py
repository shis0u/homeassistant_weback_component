"""Support for WeBack robot vacuums."""

import logging

from homeassistant.helpers.discovery import load_platform
from homeassistant.helpers import config_validation as cv
import voluptuous as vol
from homeassistant.util import slugify
from homeassistant.const import (
    CONF_API_VERSION,
    CONF_CLIENT_ID,
    CONF_PASSWORD,
    CONF_USERNAME,
)

from .vacdevice import VacDevice
from .webackapi import WebackApi

_LOGGER = logging.getLogger(__name__)

DOMAIN = "weback_vacuum"
CONF_REGION = "region"
CONF_LANGUAGE = "language"
CONF_APP = "application"

# Default values
DEFAULT_LANGUAGE = "en"
DEFAULT_APP = "WeBack"
DEFAULT_CLIENT_ID = "yugong_app"
# WeBack app sends its own versionName as api_version
DEFAULT_API_VERS = "6.1.7"

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Required(CONF_USERNAME): cv.string,
                vol.Required(CONF_PASSWORD): cv.string,
                vol.Required(CONF_REGION): cv.string,
                vol.Optional(CONF_LANGUAGE, default=DEFAULT_LANGUAGE): cv.string,
                vol.Optional(CONF_APP, default=DEFAULT_APP): cv.string,
                vol.Optional(CONF_CLIENT_ID, default=DEFAULT_CLIENT_ID): cv.string,
                vol.Optional(CONF_API_VERSION, default=DEFAULT_API_VERS): cv.string,
            },
        ),
    },
    extra=vol.ALLOW_EXTRA,
)


async def async_setup(hass, config):
    """Set up the Weback component."""
    _LOGGER.info("Creating new Weback Vacuum Robot component")

    hass.data[DOMAIN] = []

    weback_api = WebackApi(
        config[DOMAIN].get(CONF_USERNAME),
        config[DOMAIN].get(CONF_PASSWORD),
        config[DOMAIN].get(CONF_REGION),
        config[DOMAIN].get(CONF_LANGUAGE),
        config[DOMAIN].get(CONF_APP),
        config[DOMAIN].get(CONF_CLIENT_ID),
        config[DOMAIN].get(CONF_API_VERSION),
    )
    _LOGGER.debug("Weback vacuum robots: login started")

    # Login into Weback server's
    log_res = await weback_api.login()
    if not log_res:
        _LOGGER.error("Weback component was unable to login. Failed to setup")
        return False

    # Getting robots lists
    robots = await weback_api.get_robot_list()
    if not robots:
        _LOGGER.error("Weback component was unable to find any robots. Failed to setup")
        return False

    _LOGGER.debug("Weback vacuum robots: %s", robots)

    for robot in robots:
        _LOGGER.info(
            "Found robot : %s, nickname : %s",
            robot["thing_name"],
            robot["thing_nickname"],
        )

        vacuum_device = VacDevice(
            robot["thing_name"],
            robot["thing_nickname"],
            robot["sub_type"],
            robot["thing_status"],
            config[DOMAIN].get(CONF_USERNAME),
            config[DOMAIN].get(CONF_PASSWORD),
            config[DOMAIN].get(CONF_REGION),
            config[DOMAIN].get(CONF_LANGUAGE),
            config[DOMAIN].get(CONF_APP),
            config[DOMAIN].get(CONF_CLIENT_ID),
            config[DOMAIN].get(CONF_API_VERSION),
        )
        # Reuse the login done above instead of one more login per robot
        vacuum_device.adopt_session(weback_api)
        # Show the map of the last run until a new one starts
        vacuum_device.map_file = hass.config.path(
            ".storage", f"weback_vacuum_map_{slugify(vacuum_device.name)}.png"
        )
        await hass.async_add_executor_job(vacuum_device.load_saved_map)
        await vacuum_device.load_maps()
        # Legacy gyro firmware already reports the cleaning path in its status
        if vacuum_device.path_map.update_from_status(vacuum_device.robot_status):
            vacuum_device.render_map()
        hass.data[DOMAIN].append(vacuum_device)

    if hass.data[DOMAIN]:
        _LOGGER.debug("Starting vacuum robot components")
        load_platform(hass, "vacuum", DOMAIN, {}, config)
        load_platform(hass, "camera", DOMAIN, {}, config)
        load_platform(hass, "sensor", DOMAIN, {}, config)
    return True
