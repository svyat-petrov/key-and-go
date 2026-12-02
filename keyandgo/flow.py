import hmac

from keyandgo import texts
from keyandgo.actions import Action, SendConfig, SendImage, SendText
from keyandgo.interfaces import Button, IncomingMessage, KeyProvider, QrRenderer
from keyandgo.session import NEW, SessionStore

_BUTTON_IDS = (texts.KEY_TEXT, texts.KEY_QR, texts.KEY_CONFIG, texts.SUPPORT)
_KEYBOARD: list[Button] = [
    Button(texts.KEY_TEXT, texts.KEY_TEXT_LABEL),
    Button(texts.KEY_QR, texts.KEY_QR_LABEL),
    Button(texts.KEY_CONFIG, texts.KEY_CONFIG_LABEL),
    Button(texts.SUPPORT, texts.SUPPORT_LABEL),
]


class Flow:
    def __init__(
        self, secret: str, provider: KeyProvider, renderer: QrRenderer, support_contact: str
    ) -> None:
        self._secret = secret.encode()
        self._provider = provider
        self._renderer = renderer
        self._support_contact = support_contact

    def handle(self, message: IncomingMessage, sessions: SessionStore) -> list[Action]:
        if sessions.is_blocked(message.user_id):
            return []

        session = sessions.get_or_create(message.user_id)

        if message.text == "/start":
            sessions.reset(message.user_id)
            return [SendText(message.user_id, texts.START_PROMPT)]

        if session.state == NEW:
            return self._handle_new(message, sessions)
        return self._handle_authed(message)

    def _handle_new(self, message: IncomingMessage, sessions: SessionStore) -> list[Action]:
        if message.text in _BUTTON_IDS:
            return [SendText(message.user_id, texts.NEED_AUTH)]

        if hmac.compare_digest(message.text.encode(), self._secret):
            sessions.authorize(message.user_id)
            return [SendText(message.user_id, texts.AUTH_OK, buttons=_KEYBOARD)]

        left = sessions.register_fail(message.user_id)
        if left == 0:
            return [SendText(message.user_id, texts.RATE_LIMITED)]
        return [SendText(message.user_id, texts.WRONG_SECRET.format(left=left))]

    def _handle_authed(self, message: IncomingMessage) -> list[Action]:
        match message.text:
            case texts.KEY_TEXT:
                key = self._provider.issue_key(message.user_id)
                text = texts.KEY_TEXT_TEMPLATE.format(key=key.value)
                return [SendText(message.user_id, text)]
            case texts.KEY_QR:
                key = self._provider.issue_key(message.user_id)
                image = self._renderer.render(key.value)
                return [SendImage(message.user_id, image, caption=texts.QR_CAPTION)]
            case texts.KEY_CONFIG:
                key = self._provider.issue_key(message.user_id)
                # TODO формат файла — открытый вопрос 12 спеки; пока отдаём ключ как есть
                return [
                    SendConfig(message.user_id, key.value.encode(), caption=texts.CONFIG_CAPTION)
                ]
            case texts.SUPPORT:
                text = texts.SUPPORT_TEMPLATE.format(contact=self._support_contact)
                return [SendText(message.user_id, text)]
            case _:
                return [SendText(message.user_id, texts.AUTH_OK, buttons=_KEYBOARD)]
