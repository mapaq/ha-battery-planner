"""Digest Auth Request"""

import logging
import hashlib
import re
from typing import Callable

import requests
from requests import Response

from homeassistant.core import HomeAssistant

from ...const import GET, POST, REQUEST_TIMEOUT

_LOGGER = logging.getLogger(__name__)


class DigestAuthRequest:
    """Create HTTP requests usig digest authorization.
    For some reason the HTTPDigestAuth from requests.auth does
    not work with Fronius Solarnet. That's why this class was created."""

    _host: str
    _username: str
    _password: str
    _auth_data: dict[str, str]

    def __init__(self, host: str, username: str, password: str, hass: HomeAssistant):
        self._host = host
        self._username = username
        self._password = password
        self._auth_data = {}
        self._hass = hass

    async def get(self, digest_uri: str) -> Response:
        """GET request"""
        request_type = GET

        def request_builder(url, headers) -> Callable:
            def request():
                _LOGGER.debug("%s %s with headers=%s", GET, url, headers)
                return requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)

            return request

        return await self._send_async(digest_uri, request_type, request_builder)

    async def post_json(self, digest_uri: str, payload: object = None) -> Response:
        """POST request with JSON data"""
        request_type = POST

        def request_builder(url, headers) -> Callable:
            def request():
                _LOGGER.debug("%s %s with headers=%s", POST, url, headers)
                return requests.post(
                    url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT
                )

            return request

        return await self._send_async(digest_uri, request_type, request_builder)

    async def _send_async(
        self, digest_uri: str, request_type: str, request_builder: Callable
    ):
        url = f"{self._host}{digest_uri}"

        headers = self._create_headers(digest_uri, request_type)

        response: Response = await self._hass.async_add_executor_job(
            request_builder(url, headers)
        )

        if response.status_code == 401:
            self._auth_data = parse_auth_data_from_response(response)
            headers = self._create_headers(digest_uri, request_type)

            response = await self._hass.async_add_executor_job(
                request_builder(url, headers)
            )

        response.raise_for_status()
        return response

    def _create_headers(self, digest_uri: str, request_type: str):
        headers = {}
        if self._auth_data:
            headers = {
                "Authorization": create_auth_header(
                    request_type,
                    self._auth_data,
                    digest_uri,
                    self._username,
                    self._password,
                )
            }
        return headers


def create_auth_header(
    method: str,
    auth_data: dict[str, str],
    digest_uri: str,
    username: str,
    password: str,
) -> str:
    """Create headers for digest auth request"""

    realm = auth_data["realm"]
    algorithm = auth_data["algorithm"]
    nonce = auth_data["nonce"]
    qop = auth_data["qop"]
    nonce_count = "00000001"
    cnonce = "NaN"

    algorithm_normalized = algorithm.upper().replace("-", "")
    if algorithm_normalized == "MD5":
        hash_function = hashlib.md5
    elif algorithm_normalized == "SHA256":
        hash_function = hashlib.sha256
    else:
        raise ValueError(f'Algorithm "{algorithm}" not supported')

    # Fronius always hashes the first part (username:realm:password) with MD5,
    # also when the inverter asks for SHA256 (GEN24 firmware 1.38.6 and later)
    ha1 = hashlib.md5(f"{username}:{realm}:{password}".encode()).hexdigest()
    ha2 = hash_function(f"{method}:{digest_uri}".encode()).hexdigest()
    response = hash_function(
        f"{ha1}:{nonce}:{nonce_count}:{cnonce}:{qop}:{ha2}".encode()
    ).hexdigest()
    auth_header = (
        f"Digest "
        f'username="{username}", '
        f'realm="{realm}", '
        f'nonce="{nonce}", '
        f'uri="{digest_uri}", '
        f'response="{response}", '
        f"algorithm={algorithm}, "
        f"qop={qop}, "
        f"nc={nonce_count}, "
        f'cnonce="{cnonce}"'
    )
    return auth_header


def parse_auth_data_from_response(response: Response) -> dict[str, str]:
    """Extract auth data from response"""
    auth_data = {}
    auth_data_string = response.headers["X-WWW-Authenticate"]
    auth_data["realm"] = parse_parameter_from_auth_data("realm", auth_data_string)
    auth_data["algorithm"] = parse_parameter_from_auth_data(
        "algorithm", auth_data_string
    )
    auth_data["nonce"] = parse_parameter_from_auth_data("nonce", auth_data_string)
    auth_data["qop"] = parse_parameter_from_auth_data("qop", auth_data_string)
    return auth_data


def parse_parameter_from_auth_data(parameter: str, auth_data_string: str) -> str:
    """Extract a parameter from an auth data string"""
    regex_pattern = f"{parameter}=[^,]+"
    result: list[str] = re.findall(regex_pattern, auth_data_string)
    value = result[0].replace(parameter, "").replace("=", "").replace('"', "")
    return value
