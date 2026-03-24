import asyncio
import random
import re
import string
import uuid
import aiohttp
import ssl
import certifi


class HideMyEmail:
    base_url = "https://p154-mcc.icloud.com/cc/mail/v1/account"
    params = {
        "clientBuildNumber": "2608Hotfix36",
        "clientMasteringNumber": "2608Hotfix36",
        "clientId": "",
        "dsid": "",
    }

    def __init__(self, label: str = "", full_name: str = "", cookies: str = ""):
        """Initializes the HideMyEmail class.

        Args:
            label (str)      Label that will be set for all emails generated.
            full_name (str)  Full name attached to the alias. If empty, a random name is used.
            cookies (str)    Cookie string to be used with requests. Required for authorization.
        """
        self.params = dict(self.params)
        self.params["clientId"] = str(uuid.uuid4())
        self.label = label
        self.full_name = full_name
        self.cookies = cookies

    async def __aenter__(self):
        connector = aiohttp.TCPConnector(ssl_context=ssl.create_default_context(cafile=certifi.where()))
        self.s = aiohttp.ClientSession(
            headers={
                "Connection": "keep-alive",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.3 Safari/605.1.15",
                "Content-Type": "application/json",
                "Accept": "*/*",
                "Accept-Language": "en-US,en;q=0.9",
                "Origin": "https://www.icloud.com",
                "Sec-Fetch-Site": "same-site",
                "Sec-Fetch-Mode": "cors",
                "Sec-Fetch-Dest": "empty",
                "Referer": "https://www.icloud.com/",
                "Cookie": self.__cookies.strip(),
            },
            timeout=aiohttp.ClientTimeout(total=10),
            connector=connector,
        )
        return self

    async def __aexit__(self, exc_t, exc_v, exc_tb):
        await self.s.close()

    @property
    def cookies(self) -> str:
        return self.__cookies

    @cookies.setter
    def cookies(self, cookies: str):
        self.__cookies = cookies.strip()
        match = re.search(r'X-APPLE-WEBAUTH-USER="[^"]*d=(\d+)', self.__cookies)
        if match:
            self.params["dsid"] = match.group(1)

    def _alias_url(self):
        return f"{self.base_url}/{self.params['dsid']}/alias"

    @staticmethod
    def _random_email_id(length: int = 11) -> str:
        first = random.choice(string.ascii_lowercase)
        rest = ''.join(random.choices(string.ascii_lowercase + string.digits, k=length - 1))
        return first + rest

    def _get_full_name(self) -> str:
        """Returns the configured full_name, or generates a random one."""
        if self.full_name:
            return self.full_name
        try:
            import names
            return names.get_full_name()
        except ImportError:
            # fallback if 'names' package is not installed
            first = ''.join(random.choices(string.ascii_lowercase, k=random.randint(4, 7))).capitalize()
            last = ''.join(random.choices(string.ascii_lowercase, k=random.randint(5, 9))).capitalize()
            return f"{first} {last}"

    async def generate_email(self) -> dict:
        """Generates a Hide My Email alias."""
        try:
            email_id = self._random_email_id()
            payload = {
                "isActive": True,
                "labelColor": "#000000",
                "supportedDomains": [{"domain": "icloud.com", "allowSendFrom": True}],
                "fullName": self._get_full_name(),
                "emailId": email_id,
                "label": self.label,
            }
            async with self.s.post(
                self._alias_url(), params=self.params, json=payload
            ) as resp:
                if resp.status != 200:
                    body = await resp.text()
                    return {"error": 1, "reason": f"HTTP {resp.status} - {body[:200]}"}
                await resp.json(content_type=None)
                return {"success": True, "result": {"hme": f"{email_id}@icloud.com"}}
        except asyncio.TimeoutError:
            return {"error": 1, "reason": "Request timed out"}
        except Exception as e:
            return {"error": 1, "reason": str(e)}

    async def reserve_email(self, email: str) -> dict:
        """No-op: the new API creates and reserves in one step."""
        return {"success": True}

    async def list_email(self) -> dict:
        """List all HME aliases."""
        try:
            async with self.s.get(self._alias_url(), params=self.params) as resp:
                return await resp.json(content_type=None)
        except asyncio.TimeoutError:
            return {"error": 1, "reason": "Request timed out"}
        except Exception as e:
            return {"error": 1, "reason": str(e)}
