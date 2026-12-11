"""Persist user-provided API tokens separately for each API endpoint."""

import getpass
import hashlib
import os
import tempfile
import warnings
from pathlib import Path

from .communicate import PzRequests


def _token_path(host):
    # Resolve aliases so a token belongs to an API URL, not an arbitrary label.
    endpoint = PzRequests._enviroments.get(host, host).rstrip("/")
    key = hashlib.sha256(endpoint.encode("utf-8")).hexdigest()
    return Path.home() / ".pzserver" / "credentials" / f"{key}.token"


def load_token(host="pz"):
    """Read a saved token without prompting or contacting the API."""
    try:
        token = _token_path(host).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return None
    return token or None


def login(token=None, host="pz"):
    """Validate and save a token, prompting with hidden input when omitted.

    Credentials are stored unencrypted under ``~/.pzserver/credentials``.
    On POSIX, the directory and files are restricted to their owner. The
    home directory must persist for credentials to survive server restarts.
    An existing credential is replaced only after successful validation.
    """
    if token is None:
        # Do not fall back to echoing a secret if hidden input is unavailable.
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            token = getpass.getpass("PzServer API token: ")
    if not isinstance(token, str) or not token.strip():
        raise ValueError("Please provide a valid token.")
    token = token.strip()
    PzRequests(token, host)

    destination = _token_path(host)
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    destination.parent.chmod(0o700)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=destination.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(token)
        # NamedTemporaryFile creates a private (0600) file on POSIX.
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def logout(host="pz"):
    """Forget saved manual and Device credentials without server revocation.

    Manual-token instances keep their in-memory credentials. Device instances
    require the saved credentials on their next request.
    """
    from .device_auth import forget_device_credentials

    forget_device_credentials(host)
    _token_path(host).unlink(missing_ok=True)
