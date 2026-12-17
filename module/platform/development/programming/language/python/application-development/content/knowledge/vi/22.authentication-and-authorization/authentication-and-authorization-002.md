# Đăng ký, đăng nhập, đăng xuất và quản lý trạng thái người dùng

> **Trọng tâm bài học:** Thiết kế một vòng đời tài khoản và phiên từ đăng ký, đăng nhập đến đăng xuất, với danh tính được xác nhận lại ở máy chủ trên từng yêu cầu cần bảo vệ. **Nguyên tắc cốt lõi:** Trạng thái tài khoản, hiệu lực phiên và trạng thái hiển thị là ba lớp khác nhau; xóa dữ liệu giao diện không thay thế thu hồi phiên, và xác thực thành công không thay thế kiểm tra quyền.

## Mục tiêu học tập

- Phân biệt trạng thái tài khoản, trạng thái phiên và trạng thái giao diện trong một luồng đăng nhập.
- Thiết kế hợp đồng đăng ký, đăng nhập, đọc người dùng hiện tại và đăng xuất với phản hồi nhất quán.
- Áp dụng bộ băm mật khẩu chuyên dụng, token ngẫu nhiên và kiểm tra thời hạn phía máy chủ trong lõi Python cục bộ.
- Kiểm chứng thay phiên, đăng xuất một thiết bị, đăng xuất mọi thiết bị và hai loại hết hạn bằng fixture tổng hợp.
- Xác định các yêu cầu bổ sung về cookie, CSRF, giao dịch và kho phiên dùng chung trước khi triển khai WSGI hoặc ASGI.

Một ứng dụng Python không chỉ cần biết mật khẩu vừa nhập có đúng hay không. Nó cần biết tài khoản đã được phép hoạt động chưa, yêu cầu hiện tại thuộc phiên nào, phiên còn hạn không và người dùng vừa đăng xuất có thực sự mất quyền truy cập ở phía máy chủ hay chưa. Những câu hỏi này xuất hiện trong website, API cho giao diện web và cả công cụ dòng lệnh gọi API.

Bài học xây dựng luồng tài khoản và phiên hợp lệ cho một ứng dụng Python. Ví dụ dùng kho dữ liệu trong bộ nhớ, thông tin đăng nhập tổng hợp và kiểm thử cục bộ, không liên hệ hệ thống thật. Các quy tắc về HTTP, cơ sở dữ liệu và triển khai giải thích cách chuyển mô hình học tập sang dịch vụ WSGI hoặc ASGI.

## 1. Tách ba loại trạng thái trước khi viết endpoint

### 1.1. Trạng thái tài khoản không phải trạng thái đăng nhập

**Tài khoản** là bản ghi lâu dài: mã người dùng, định danh đăng nhập, giá trị băm mật khẩu, trạng thái và các thuộc tính nghiệp vụ. **Phiên** là một lần đăng nhập cụ thể trên một trình duyệt hoặc thiết bị. Một tài khoản có thể có nhiều phiên độc lập.

| Đối tượng | Một số trạng thái | Nơi quyết định |
| --- | --- | --- |
| Tài khoản | Chờ xác minh, hoạt động, tạm khóa, vô hiệu hóa | Cơ sở dữ liệu hoặc dịch vụ danh tính |
| Phiên | Còn hiệu lực, hết hạn, đã thu hồi | Kho phiên phía máy chủ |
| Giao diện | Đang tải, khách, đã đăng nhập, cần đăng nhập lại | Trạng thái hiển thị, dựa trên phản hồi máy chủ |

Ẩn nút quản trị hoặc xóa thông tin người dùng khỏi giao diện không làm thay đổi quyền truy cập. Máy chủ phải kiểm tra phiên và quyền trên từng yêu cầu cần bảo vệ.

Luồng cơ bản:

```mermaid
flowchart TD
    A["Khách"] -->|Đăng ký hợp lệ| B["Tài khoản chờ xác minh"]
    B -->|Xác minh theo chính sách| C["Tài khoản hoạt động"]
    A -->|Đăng ký không yêu cầu xác minh| C
    C --> D["Kiểm tra thông tin đăng nhập"]
    D -->|Hợp lệ và được hoạt động| E["Cấp phiên và token CSRF mới"]
    D -->|Không hợp lệ| A
    E --> F["Yêu cầu được kiểm tra phiên và quyền"]
    F -->|Phiên còn hạn và đủ quyền| G["Trả dữ liệu được phép"]
    F -->|Phiên hết hạn| H["Kết thúc phiên"]
    E -->|Đăng xuất hợp lệ| H
    C -->|Vô hiệu hóa tài khoản| I["Chặn phiên mới và phiên đang có"]
    I --> H
    H --> A
```

Nếu sản phẩm yêu cầu xác minh email, chỉ chuyển từ `pending` sang `active` sau khi xác minh thành công. Chuỗi email đúng định dạng không chứng minh người đăng ký sở hữu hộp thư. Khi khôi phục mật khẩu hoặc đổi email, cần có một quy trình xác minh riêng, không coi đó là đăng nhập thông thường.

### 1.2. Xác thực không thay thế phân quyền

Xác thực trả lời “ai đang gửi yêu cầu?”. Phân quyền trả lời “người đó được làm gì với tài nguyên này?”. Sau khi đọc được người dùng hiện tại từ phiên, một endpoint vẫn phải kiểm tra quyền sở hữu, vai trò hoặc chính sách nghiệp vụ. Không nhận `user_id` do trình duyệt gửi rồi coi đó là danh tính đã xác thực.

Ví dụ, `GET /me` dùng mã người dùng lấy từ phiên. Một endpoint đọc đơn hàng phải kiểm tra thêm đơn hàng thuộc người dùng đó, ngay cả khi họ đã đăng nhập.

## 2. Hợp đồng cho đăng ký, đăng nhập và đăng xuất

### 2.1. Đăng ký: kiểm tra dữ liệu rồi ghi nhất quán

Một luồng đăng ký nên thực hiện các việc sau:

1. Giới hạn kích thước thân yêu cầu; kiểm tra kiểu và độ dài các trường.
2. Chuẩn hóa định danh theo chính sách đã công bố. Không tự cắt khoảng trắng hoặc đổi chữ hoa, chữ thường trong **mật khẩu**.
3. Kiểm tra chính sách mật khẩu. Ưu tiên mật khẩu dài; không áp đặt các phép biến đổi làm người dùng không thể nhập lại đúng giá trị đã đặt.
4. Băm mật khẩu bằng bộ băm chuyên dụng, có salt ngẫu nhiên riêng cho từng mật khẩu. Không lưu bản rõ, không mã hóa có thể giải mã thay cho băm và không dùng SHA-256 đơn lẻ để băm mật khẩu.
5. Tạo tài khoản trong giao dịch. Cột định danh chuẩn hóa phải có ràng buộc duy nhất ở cơ sở dữ liệu.
6. Trả phản hồi phù hợp với chính sách riêng tư. Đăng ký thành công không bắt buộc đồng nghĩa với tự động đăng nhập.

Kiểm tra “email chưa tồn tại” ở tầng ứng dụng chỉ giúp trải nghiệm; nó không ngăn hai yêu cầu đồng thời cùng ghi một email. Ràng buộc `UNIQUE` và cách xử lý xung đột mới là lớp quyết định cuối cùng.

Với hệ thống không muốn tiết lộ email đã đăng ký, có thể trả cùng một thông báo trung tính cho email mới và email đã có, chẳng hạn “Yêu cầu đã được tiếp nhận”. Việc này phải nhất quán ở mã trạng thái, nội dung và quy trình tiếp theo, không chỉ ở một câu thông báo. Nó không thay thế giới hạn tần suất hoặc kiểm soát lạm dụng.

### 2.2. Đăng nhập: cấp một phiên mới sau khi kiểm tra đủ điều kiện

Đăng nhập cần kiểm tra cả thông tin xác thực và trạng thái tài khoản:

```text
Đọc định danh --> Xác minh mật khẩu --> Kiểm tra tài khoản được hoạt động
              --> Tạo định danh phiên mới --> Lưu phiên --> Gửi cookie
```

Những điểm quan trọng:

- Dùng cùng một lỗi bên ngoài cho sai mật khẩu, định danh không tồn tại hoặc tài khoản không được đăng nhập, trừ khi có quy trình sản phẩm chủ động công bố trạng thái đó.
- Với định danh không tồn tại, thực hiện một phép xác minh mật khẩu giả để giảm chênh lệch công việc dễ quan sát. Không tuyên bố điều này làm toàn bộ endpoint có thời gian chạy hằng số.
- Giới hạn tần suất theo nhiều tín hiệu phù hợp, theo dõi tải bộ băm và tránh khóa vĩnh viễn tài khoản chỉ vì một chuỗi yêu cầu thất bại.
- Không giữ nguyên định danh phiên trước khi đăng nhập. Cấp token mới và hủy phiên trình duyệt cũ theo chính sách.
- Không tin vai trò hoặc trạng thái tài khoản gửi kèm từ máy khách.

Ứng dụng có xác thực nhiều yếu tố phải giữ trạng thái trung gian riêng. Mật khẩu đúng nhưng chưa hoàn tất yếu tố bổ sung không được tạo phiên có đầy đủ quyền.

### 2.3. Đăng xuất: thu hồi ở máy chủ và xóa ở trình duyệt

Đăng xuất một thiết bị gồm hai thao tác khác nhau:

1. Xóa hoặc thu hồi phiên tương ứng trong kho phiên.
2. Gửi cookie hết hạn với đúng tên, `Path` và phạm vi đã dùng khi tạo cookie.

Chỉ xóa cookie bỏ lại một phiên còn dùng được ở máy chủ. Chỉ xóa phiên bỏ lại một cookie vô dụng nhưng gây nhầm lẫn ở máy khách. Với cookie xác thực tự động gửi theo trình duyệt, dùng `POST` và bảo vệ CSRF cho đăng xuất, không dùng một liên kết `GET` làm thay đổi trạng thái.

“Đăng xuất tất cả thiết bị” là thao tác khác. Nó phải vô hiệu hóa toàn bộ phiên của tài khoản, thường bằng cách xóa các phiên liên quan và tăng một số phiên bản xác thực được kiểm tra ở mỗi yêu cầu.

## 3. Chọn phiên phía máy chủ cho ứng dụng web thông thường

Một mô hình dễ kiểm soát là **cookie chứa token ngẫu nhiên không mang ý nghĩa**, còn dữ liệu phiên nằm ở máy chủ:

```text
Trình duyệt: cookie token ngẫu nhiên
                 |
                 v
Máy chủ: băm token --> tra kho phiên --> kiểm tra hạn và thu hồi
                                      --> tra trạng thái tài khoản
                                      --> tạo ngữ cảnh người dùng hiện tại
```

Token phiên cần đủ ngẫu nhiên từ bộ sinh mật mã như `secrets`, không suy ra từ email, thời gian hoặc số thứ tự. Không chứa mật khẩu trong cookie. Lưu giá trị băm của token trong kho phiên giúp tránh giữ token có thể dùng trực tiếp trong bản ghi phiên. Token ngẫu nhiên có entropy cao có thể dùng SHA-256 cho mục đích tra cứu này; đó là trường hợp khác hoàn toàn với băm mật khẩu do con người chọn.

Bản ghi phiên tối thiểu cần:

| Trường | Mục đích |
| --- | --- |
| `token_hash` | Khóa tra cứu, không phải token gửi cho trình duyệt |
| `user_id` | Liên kết đến tài khoản |
| `auth_version` | Đối chiếu với phiên bản hiện tại của tài khoản |
| `created_at`, `absolute_expires_at` | Giới hạn tuổi thọ tuyệt đối |
| `last_seen_at` | Kiểm tra thời gian không hoạt động |
| `csrf_token` | Đối chiếu token CSRF của phiên theo mô hình được chọn |

Nên có cả hai giới hạn:

- **Hạn không hoạt động:** phiên hết hạn nếu không có hoạt động hợp lệ trong một khoảng thời gian.
- **Hạn tuyệt đối:** phiên luôn hết hạn sau một khoảng thời gian kể từ lúc cấp, dù vẫn được sử dụng.

Ví dụ trong bài dùng 30 phút không hoạt động và 8 giờ tuyệt đối. Đây là giá trị minh họa, không phải mặc định phù hợp mọi ứng dụng. Không cho tiến trình thăm dò giao diện vô tình duy trì phiên mãi nếu mục tiêu sản phẩm là đo hoạt động thực của người dùng.

Phiên phía máy chủ cũng có thể được thư viện cung cấp sẵn. Không suy luận rằng một cookie được ký luôn có thể thu hồi từng phiên: chữ ký chống sửa dữ liệu không tự cung cấp kho thu hồi. Với ứng dụng chỉ phục vụ website cùng nguồn, không cần chọn JWT chỉ vì đó là một định dạng phổ biến.

## 4. Sản phẩm mẫu: lõi Python minh họa với dữ liệu cục bộ

**Kịch bản đầu-cuối:** Một ứng dụng quản lý công việc cục bộ cho phép tài khoản tổng hợp `learner@example.test` đăng ký mà chưa tự đăng nhập. Người học đăng nhập trên hai thiết bị giả lập, đọc danh tính hiện tại, đăng xuất riêng thiết bị thứ nhất rồi kết thúc các phiên còn lại. Đầu vào dùng mật khẩu `Mat khau mau chi dung cuc bo 2026`, Python 3.10 trở lên và đồng hồ giả bắt đầu ở giây `10_000`; không có kết nối mạng hay tài khoản thật. Sản phẩm gồm lõi `auth_demo.py`, đoạn sử dụng bên dưới và bộ kiểm thử ở mục 6.

Mã dưới đây tập trung vào quy tắc tài khoản và phiên, không phải một máy chủ HTTP hoàn chỉnh. Nó dùng thư viện chuẩn, PBKDF2-HMAC-SHA-256 với salt riêng, token ngẫu nhiên và khóa bảo vệ các thao tác thay đổi trạng thái trong một tiến trình.

Trong dự án thật, ưu tiên cơ chế xác thực và bộ băm được framework hoặc thư viện chuyên dụng duy trì, hỗ trợ nâng cấp tham số. Argon2id là một lựa chọn thường dùng; PBKDF2 là lựa chọn có thể gặp khi cần phù hợp môi trường triển khai. Tham số phải được xem xét cùng ngân sách CPU, bộ nhớ, mức đồng thời và hướng dẫn bảo mật đang áp dụng. Không tự hạ chi phí băm chỉ để một bài kiểm thử chạy nhanh.

**Giới hạn của ví dụ:**

- Kho dữ liệu mất khi khởi động lại và không chia sẻ giữa các worker WSGI/ASGI.
- Chính sách email chỉ chấp nhận một tập ASCII đơn giản và coi toàn bộ email là không phân biệt hoa thường. Đây là quyết định riêng của ví dụ, không phải bộ kiểm tra email tổng quát.
- Tài khoản mới được hoạt động ngay để minh họa luồng cơ bản. Chưa có quy trình xác minh email, khôi phục mật khẩu hoặc xác thực nhiều yếu tố.
- Chưa có HTTP, TLS, middleware CSRF cho khách chưa đăng nhập, giới hạn tần suất và lưu trữ bền vững. Không đưa nguyên mẫu này lên Internet như một dịch vụ hoàn chỉnh.

Lưu phần sau thành `auth_demo.py` trong môi trường học tập cục bộ:

```python
from __future__ import annotations

from dataclasses import dataclass
import base64
import hashlib
import hmac
import re
import secrets
import threading
import time
from typing import Callable


ITERATIONS = 600_000
IDLE_TTL = 30 * 60
ABSOLUTE_TTL = 8 * 60 * 60
EMAIL_PATTERN = re.compile(r"[a-z0-9._+\-]+@[a-z0-9.\-]+\.[a-z]{2,}")


class InvalidInput(ValueError):
    pass


class InvalidLogin(Exception):
    pass


class InvalidCSRF(Exception):
    pass


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if len(email) > 254 or EMAIL_PATTERN.fullmatch(email) is None:
        raise InvalidInput("Định dạng email không được hỗ trợ trong ví dụ")
    return email


def password_allowed(password: str) -> bool:
    return 15 <= len(password) <= 128


def encode_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERATIONS
    )
    salt_text = base64.b64encode(salt).decode("ascii")
    digest_text = base64.b64encode(digest).decode("ascii")
    return f"pbkdf2_sha256${ITERATIONS}${salt_text}${digest_text}"


def verify_password(password: str, encoded: str) -> bool:
    # Giới hạn đầu vào trước khi gọi hàm băm tốn CPU.
    if len(password) > 128:
        return False
    try:
        algorithm, rounds, salt_text, digest_text = encoded.split("$")
        if algorithm != "pbkdf2_sha256" or rounds != str(ITERATIONS):
            return False
        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(digest_text, validate=True)
        if len(salt) != 16 or len(expected) != 32:
            return False
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERATIONS
    )
    return hmac.compare_digest(actual, expected)


@dataclass(frozen=True)
class PublicUser:
    id: str
    email: str


@dataclass
class _User:
    id: str
    email: str
    password_hash: str
    state: str = "active"
    auth_version: int = 1


@dataclass
class _Session:
    user_id: str
    auth_version: int
    csrf_token: str
    created_at: float
    last_seen_at: float
    absolute_expires_at: float


@dataclass(frozen=True)
class LoginResult:
    # Kết quả nội bộ cho adapter HTTP, không trả nguyên khối thành JSON.
    user: PublicUser
    session_token: str
    csrf_token: str


def session_key(raw_token: str | None) -> str | None:
    if raw_token is None or len(raw_token) != 43:
        return None
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def csrf_matches(expected: str, supplied: str | None) -> bool:
    if supplied is None or len(supplied) > 128:
        return False
    return hmac.compare_digest(
        expected.encode("utf-8"), supplied.encode("utf-8")
    )


class AuthService:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._users_by_email: dict[str, _User] = {}
        self._users_by_id: dict[str, _User] = {}
        self._sessions: dict[str, _Session] = {}
        self._dummy_hash = encode_password(secrets.token_urlsafe(32))

    @staticmethod
    def _public(user: _User) -> PublicUser:
        return PublicUser(id=user.id, email=user.email)

    def register(self, email: str, password: str) -> None:
        normalized = normalize_email(email)
        if not password_allowed(password):
            raise InvalidInput("Mật khẩu cần từ 15 đến 128 ký tự")
        # Tính băm ngoài khóa; không giữ khóa trong phép tính tốn CPU.
        encoded = encode_password(password)
        with self._lock:
            if normalized in self._users_by_email:
                # Cùng kết quả công khai với yêu cầu đăng ký email mới.
                return
            user = _User(secrets.token_hex(16), normalized, encoded)
            self._users_by_email[normalized] = user
            self._users_by_id[user.id] = user

    def login(
        self,
        email: str,
        password: str,
        previous_token: str | None = None,
    ) -> LoginResult:
        try:
            normalized = normalize_email(email)
        except InvalidInput:
            normalized = ""
        with self._lock:
            user = self._users_by_email.get(normalized)
            snapshot = None if user is None else (
                user.id, user.password_hash, user.state, user.auth_version
            )
        encoded = self._dummy_hash if snapshot is None else snapshot[1]
        password_ok = verify_password(password, encoded)
        if not password_ok or snapshot is None or snapshot[2] != "active":
            raise InvalidLogin("Không thể đăng nhập với thông tin này")

        with self._lock:
            current = self._users_by_id.get(snapshot[0])
            # Trạng thái có thể đã đổi trong lúc xác minh mật khẩu.
            if current is None or (
                current.password_hash, current.state, current.auth_version
            ) != (snapshot[1], "active", snapshot[3]):
                raise InvalidLogin("Không thể đăng nhập với thông tin này")
            raw_token = secrets.token_urlsafe(32)
            key = session_key(raw_token)
            assert key is not None
            while key in self._sessions:
                raw_token = secrets.token_urlsafe(32)
                key = session_key(raw_token)
                assert key is not None
            csrf_token = secrets.token_urlsafe(32)
            now = self._clock()
            old_key = session_key(previous_token)
            if old_key is not None:
                self._sessions.pop(old_key, None)
            self._sessions[key] = _Session(
                user_id=current.id,
                auth_version=current.auth_version,
                csrf_token=csrf_token,
                created_at=now,
                last_seen_at=now,
                absolute_expires_at=now + ABSOLUTE_TTL,
            )
            return LoginResult(self._public(current), raw_token, csrf_token)

    def _live_session(
        self, key: str | None, now: float
    ) -> tuple[_Session, _User] | None:
        # Chỉ gọi khi đang giữ self._lock.
        if key is None:
            return None
        session = self._sessions.get(key)
        if session is None:
            return None
        user = self._users_by_id.get(session.user_id)
        invalid = (
            user is None
            or user.state != "active"
            or user.auth_version != session.auth_version
            or now >= session.absolute_expires_at
            or now - session.last_seen_at >= IDLE_TTL
        )
        if invalid:
            self._sessions.pop(key, None)
            return None
        return session, user

    def current_user(self, raw_token: str | None) -> PublicUser | None:
        key = session_key(raw_token)
        with self._lock:
            now = self._clock()
            found = self._live_session(key, now)
            if found is None:
                return None
            session, user = found
            session.last_seen_at = now
            return self._public(user)

    def logout(self, raw_token: str | None, csrf_token: str | None) -> None:
        key = session_key(raw_token)
        with self._lock:
            found = self._live_session(key, self._clock())
            if found is None:
                return  # Gọi lại khi đã đăng xuất vẫn là thao tác an toàn.
            session, _ = found
            if not csrf_matches(session.csrf_token, csrf_token):
                raise InvalidCSRF("Yêu cầu không hợp lệ")
            self._sessions.pop(key, None)

    def logout_all(self, raw_token: str | None, csrf_token: str | None) -> None:
        key = session_key(raw_token)
        with self._lock:
            found = self._live_session(key, self._clock())
            if found is None:
                return
            session, user = found
            if not csrf_matches(session.csrf_token, csrf_token):
                raise InvalidCSRF("Yêu cầu không hợp lệ")
            user.auth_version += 1
            keys = [
                stored_key
                for stored_key, stored_session in self._sessions.items()
                if stored_session.user_id == user.id
            ]
            for stored_key in keys:
                del self._sessions[stored_key]
```

### Vì sao có những chi tiết này?

**Không trả `_User` trực tiếp:** đối tượng dùng trong lưu trữ chứa giá trị băm và trạng thái nội bộ. `PublicUser` tạo một ranh giới rõ ràng để không vô tình đưa các trường đó vào JSON.

**Xác minh ngoài khóa, kiểm tra lại trong khóa:** phép băm có chi phí đáng kể. Không nên để một lần xác minh giữ khóa toàn bộ kho. Nhưng sau khi bỏ khóa để xác minh, phải kiểm tra lại tài khoản chưa bị thay đổi trước khi tạo phiên. Trong cơ sở dữ liệu thật, cần thiết kế giao dịch hoặc cập nhật có điều kiện tương đương, không sao chép khóa Python sang nhiều máy rồi kỳ vọng nó còn hiệu lực.

**Salt và token dùng nguồn ngẫu nhiên mật mã:** hai lần đăng ký cùng mật khẩu không tạo cùng giá trị băm. Token phiên độc lập với định danh người dùng và được cấp mới sau mỗi lần đăng nhập thành công.

**`auth_version` được đối chiếu mỗi lần dùng phiên:** tăng phiên bản làm các phiên cũ không còn hợp lệ. Với cơ sở dữ liệu thật, việc tăng phiên bản và chính sách đọc cache phải bảo đảm các worker nhận được trạng thái mới, không chỉ worker xử lý đăng xuất.

**Đồng hồ đơn điệu chỉ dùng trong nguyên mẫu:** nó phù hợp đo khoảng thời gian trong cùng một tiến trình. Không lưu giá trị `time.monotonic()` vào cơ sở dữ liệu để các máy hoặc các lần khởi động khác đọc lại. Kho phiên phân tán cần thời điểm UTC thống nhất hoặc cơ chế TTL của kho, với quy tắc hết hạn do máy chủ quyết định.

Hàm kiểm tra mật khẩu minh họa chỉ hỗ trợ đúng một định dạng và một bộ tham số. Ứng dụng có dữ liệu thật cần đọc được các định dạng cũ còn được hỗ trợ, nâng cấp băm sau lần xác minh thành công và xử lý bản ghi lỗi mà không làm lộ thông tin. Không thay đổi hằng số rồi bỏ mặc toàn bộ giá trị băm cũ.

### Chạy trọn vòng đời trong bộ nhớ

Lưu đoạn sử dụng sau thành `use_auth_demo.py` cạnh `auth_demo.py`. Đây là một tiến trình mới với kho rỗng, độc lập với bộ kiểm thử; các token chỉ được giữ trong biến cục bộ, không in ra màn hình.

```python
from auth_demo import AuthService, IDLE_TTL

now = 10_000.0
auth = AuthService(clock=lambda: now)
email = "learner@example.test"
password = "Mat khau mau chi dung cuc bo 2026"

auth.register(email, password)
assert auth.current_user(None) is None
browser = auth.login(email, password)
device = auth.login(email, password)
assert auth.current_user(browser.session_token) == browser.user

auth.logout(browser.session_token, browser.csrf_token)
assert auth.current_user(browser.session_token) is None
assert auth.current_user(device.session_token) == device.user
auth.logout(browser.session_token, browser.csrf_token)  # Lặp lại an toàn.

auth.logout_all(device.session_token, device.csrf_token)
assert auth.current_user(device.session_token) is None
print("Dang ky, dang nhap va thu hoi phien: dat")

fresh = auth.login(email, password)
now += IDLE_TTL
assert auth.current_user(fresh.session_token) is None
print("Bien het han khong hoat dong: dat")
```

Khi người học chạy `python use_auth_demo.py` cục bộ, đầu ra mong đợi là hai dòng trên, không có mật khẩu, cookie hoặc token. Đăng xuất chỉ tác động đến phiên được chỉ định; lần đăng nhập sau vẫn hợp lệ vì tài khoản không bị xóa. **Nhánh biên:** ngay tại `last_seen_at + IDLE_TTL`, phiên mới nhất bị loại và `current_user()` trả `None`, dù tài khoản vẫn hoạt động. Nếu không gửi CSRF hợp lệ khi một phiên đang còn hiệu lực, `logout()` báo `InvalidCSRF` và giữ nguyên phiên; kiểm thử mục 6 xác nhận nhánh này.

## 5. Gắn lõi nghiệp vụ với HTTP và giao diện

### 5.1. Hợp đồng endpoint đề xuất

| Endpoint | Điều kiện và hành vi | Phản hồi minh họa |
| --- | --- | --- |
| `POST /auth/register` | Dữ liệu hợp lệ, chống CSRF khi dùng luồng trình duyệt, giới hạn tần suất | `202` với thông báo trung tính cho cả email mới và đã có |
| `POST /auth/login` | Chống CSRF đăng nhập, kiểm tra thông tin và trạng thái | `200` và cookie mới; lỗi xác thực trả `401` chung |
| `GET /me` | Đọc cookie, kiểm tra phiên và tài khoản | `200` với dữ liệu công khai; chưa đăng nhập trả `401` |
| `POST /auth/logout` | Kiểm tra CSRF nếu phiên còn hiệu lực, thu hồi phiên và xóa cookie | `204`; lặp lại khi không còn phiên cũng `204` |
| `POST /auth/logout-all` | Phiên hợp lệ và CSRF hợp lệ, thu hồi mọi phiên của chính tài khoản đó | `204` và xóa cookie hiện tại |

Các trường sai kiểu, quá dài hoặc không hợp lệ có thể trả `400` hoặc `422` theo hợp đồng của framework. Chọn nhất quán một cách. Với API, không đổi lỗi xác thực thành một trang HTML đăng nhập nếu máy khách đang mong JSON. `403` dùng khi yêu cầu không được phép, ví dụ kiểm tra CSRF thất bại hoặc người đã xác thực thiếu quyền nghiệp vụ.

`AuthService` giả định adapter đã kiểm tra các tham số là chuỗi. Không truyền trực tiếp đối tượng JSON bất kỳ vào `normalize_email()` hoặc hàm băm. Cũng phải giới hạn thân yêu cầu ở web server hoặc middleware, vì kiểm tra độ dài sau khi đã đọc một thân yêu cầu quá lớn là quá muộn.

### 5.2. Cookie là chi tiết triển khai có ảnh hưởng bảo mật

Ví dụ header khi triển khai HTTPS cùng nguồn:

```http
Set-Cookie: __Host-session=<token-ngau-nhien>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=28800
Cache-Control: no-store
```

- `Secure`: cookie chỉ gửi qua HTTPS.
- `HttpOnly`: JavaScript phía trình duyệt không đọc trực tiếp cookie này; không thay thế việc phòng lỗi chèn mã vào trang.
- `SameSite`: giảm việc gửi cookie trong một số ngữ cảnh khác site, nhưng không thay thế kiểm tra CSRF.
- Tiền tố `__Host-`: yêu cầu `Secure`, `Path=/` và không đặt `Domain` ở trình duyệt hỗ trợ quy tắc này.
- `Max-Age`: chỉ điều khiển việc giữ cookie. Kho phiên vẫn phải tự kiểm tra hạn, kể cả khi máy khách tiếp tục gửi token cũ.

Token phiên chỉ đi qua cookie, không cần đưa vào JSON hoặc lưu thêm ở `localStorage`. Với kết quả `LoginResult`, adapter dùng `session_token` để tạo cookie, trả `user` và cung cấp `csrf_token` qua cơ chế CSRF đã chọn. Không ghi log toàn bộ đối tượng này.

Khi đăng xuất:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store
```

Môi trường phát triển HTTP cục bộ cần cấu hình riêng rõ ràng. Không tắt `Secure` ở production chỉ để cấu hình cục bộ và production giống nhau.

### 5.3. CSRF không bắt đầu từ lúc đã có tài khoản

Các phương thức làm thay đổi trạng thái cần được bảo vệ theo mô hình của ứng dụng. Với biểu mẫu truyền thống, dùng token CSRF do framework cung cấp. Với giao diện JavaScript cùng nguồn, có thể gửi token CSRF trong header riêng và xác minh với giá trị gắn với phiên. Token CSRF không phải mật khẩu hoặc token phiên.

Đăng nhập cũng cần bảo vệ CSRF. Trước khi có phiên đăng nhập, dùng cơ chế CSRF cho khách của framework, chẳng hạn phiên trước đăng nhập với token riêng, kèm kiểm tra nguồn yêu cầu theo chính sách. Sau đăng nhập, cấp phiên và token CSRF mới. Tham số `previous_token` trong ví dụ chỉ phục vụ thay phiên cũ, **không** phải biện pháp CSRF.

Nếu giao diện và API khác nguồn, cần thiết kế đồng thời cookie, `SameSite`, CORS, nguồn được phép và việc gửi thông tin xác thực. Không cấu hình CORS mở rộng tùy tiện rồi coi đó là xác thực. Một API dùng bearer token do máy khách chủ động gắn header có mô hình khác; không trộn hai mô hình mà bỏ qua cách thông tin xác thực thực sự được gửi.

### 5.4. Trạng thái giao diện phải được xác nhận lại

Khi tải trang, giao diện gọi `GET /me` và phân biệt ba trạng thái: đang kiểm tra, đã đăng nhập và khách. Không dựa riêng vào một cờ `isLoggedIn` đã lưu từ lần mở trước.

Khi một yêu cầu trả `401`, xóa trạng thái danh tính cục bộ và mời đăng nhập lại. Lỗi mạng hoặc `500` không chứng minh người dùng đã đăng xuất; hiển thị trạng thái không kiểm tra được thay vì tự kết luận. Sau đăng xuất, xóa dữ liệu nhạy cảm đang hiển thị, đồng bộ các tab nếu ứng dụng hỗ trợ và không để cache chung phục vụ trang tài khoản cho người khác.

Với CLI, không gửi mật khẩu trong tham số dòng lệnh dễ xuất hiện ở lịch sử hoặc danh sách tiến trình. Dùng nhập ẩn khi cần và cơ chế lưu thông tin xác thực phù hợp hệ điều hành. Trình duyệt tự gửi cookie còn CLI thường quản lý thông tin xác thực chủ động; cả hai vẫn phải chịu thời hạn và thu hồi phía máy chủ.

## 6. Kiểm thử luồng hợp lệ bằng fixture tổng hợp

Các kiểm thử dưới đây chỉ gọi các phương thức nghiệp vụ công khai trong bộ nhớ. Chúng dùng miền dành cho ví dụ `example.test`, mật khẩu tổng hợp và đồng hồ điều khiển được. Không gửi yêu cầu tới một tài khoản hoặc dịch vụ thật.

Lưu thành `test_auth_demo.py` cạnh `auth_demo.py`:

```python
import unittest

from auth_demo import (
    ABSOLUTE_TTL,
    IDLE_TTL,
    AuthService,
    InvalidCSRF,
    InvalidLogin,
)


EMAIL = "learner@example.test"
PASSWORD = "Mat khau mau chi dung cuc bo 2026"


class AuthFlowTests(unittest.TestCase):
    def setUp(self):
        self.now = 10_000.0
        self.auth = AuthService(clock=lambda: self.now)
        self.auth.register(EMAIL, PASSWORD)

    def test_registration_does_not_create_a_session(self):
        self.assertIsNone(self.auth.current_user(None))
        result = self.auth.login(" LEARNER@example.test ", PASSWORD)
        self.assertEqual(result.user.email, EMAIL)
        self.assertFalse(hasattr(result.user, "password_hash"))
        self.assertEqual(
            self.auth.current_user(result.session_token), result.user
        )

    def test_repeated_registration_keeps_original_credentials(self):
        other_password = "Mat khau khac chi dung cuc bo 2026"
        self.auth.register(EMAIL, other_password)
        self.auth.login(EMAIL, PASSWORD)
        with self.assertRaises(InvalidLogin):
            self.auth.login(EMAIL, other_password)

    def test_login_errors_have_the_same_public_message(self):
        failures = []
        for email in (EMAIL, "absent@example.test"):
            with self.assertRaises(InvalidLogin) as captured:
                self.auth.login(email, "Mat khau nhap sai trong kiem thu")
            failures.append(str(captured.exception))
        self.assertEqual(failures[0], failures[1])

    def test_new_login_replaces_the_previous_browser_session(self):
        first = self.auth.login(EMAIL, PASSWORD)
        second = self.auth.login(
            EMAIL, PASSWORD, previous_token=first.session_token
        )
        self.assertNotEqual(first.session_token, second.session_token)
        self.assertIsNone(self.auth.current_user(first.session_token))
        self.assertEqual(
            self.auth.current_user(second.session_token), second.user
        )

    def test_logout_requires_csrf_and_is_repeatable(self):
        result = self.auth.login(EMAIL, PASSWORD)
        with self.assertRaises(InvalidCSRF):
            self.auth.logout(result.session_token, None)
        self.assertEqual(
            self.auth.current_user(result.session_token), result.user
        )
        self.auth.logout(result.session_token, result.csrf_token)
        self.assertIsNone(self.auth.current_user(result.session_token))
        self.auth.logout(result.session_token, result.csrf_token)

    def test_idle_expiry_at_the_boundary(self):
        result = self.auth.login(EMAIL, PASSWORD)
        self.now += IDLE_TTL
        self.assertIsNone(self.auth.current_user(result.session_token))

    def test_activity_does_not_extend_absolute_lifetime(self):
        result = self.auth.login(EMAIL, PASSWORD)
        started_at = self.now
        step = IDLE_TTL / 2
        while self.now + step < started_at + ABSOLUTE_TTL:
            self.now += step
            self.assertEqual(
                self.auth.current_user(result.session_token), result.user
            )
        self.now = started_at + ABSOLUTE_TTL
        self.assertIsNone(self.auth.current_user(result.session_token))

    def test_logout_all_revokes_two_independent_sessions(self):
        browser = self.auth.login(EMAIL, PASSWORD)
        another_device = self.auth.login(EMAIL, PASSWORD)
        self.auth.logout_all(browser.session_token, browser.csrf_token)
        self.assertIsNone(self.auth.current_user(browser.session_token))
        self.assertIsNone(self.auth.current_user(another_device.session_token))


if __name__ == "__main__":
    unittest.main()
```

Lệnh dành cho người học chạy cục bộ:

```bash
python -m unittest -v test_auth_demo.py
```

Không cần `sleep()` để kiểm tra hết hạn. Đồng hồ giả giúp xác định đúng ranh giới và tránh kiểm thử phụ thuộc tốc độ máy. Bộ kiểm thử dùng chi phí băm thật của ví dụ nên có thể chạy chậm hơn những kiểm thử chỉ thao tác chuỗi.

Đây là kiểm thử lõi, chưa chứng minh adapter HTTP đúng. Khi tích hợp framework, bổ sung kiểm thử bằng test client cục bộ để xác nhận:

- Cookie đăng nhập có đủ thuộc tính và token phiên không xuất hiện trong JSON.
- CSRF cho đăng nhập, đăng ký và thao tác thay đổi trạng thái được middleware xử lý.
- Đăng xuất vừa thu hồi phiên vừa xóa cookie với đúng phạm vi.
- `/me` không trả giá trị băm, token hoặc trường riêng tư không cần thiết.
- Mỗi yêu cầu bảo vệ đều gọi cơ chế xác thực, không chỉ trang đầu tiên sau đăng nhập.
- Phản hồi tài khoản dùng chính sách cache phù hợp.

## 7. Từ kho trong bộ nhớ sang cơ sở dữ liệu và nhiều worker

### 7.1. Mô hình lưu trữ tối thiểu

Một thiết kế cơ sở dữ liệu quan hệ có thể gồm:

```text
users
  id                   PRIMARY KEY
  email_normalized     UNIQUE NOT NULL
  password_hash        NOT NULL
  state                NOT NULL
  auth_version         NOT NULL
  created_at           NOT NULL

sessions
  token_hash           PRIMARY KEY
  user_id              FOREIGN KEY -> users.id
  auth_version         NOT NULL
  csrf_token           NOT NULL
  created_at           NOT NULL
  last_seen_at         NOT NULL
  absolute_expires_at  NOT NULL
```

Đặt chỉ mục theo `user_id` để quản lý các phiên của một tài khoản và theo thời điểm hết hạn để dọn bản ghi. Kiểm tra hạn vẫn diễn ra khi đọc phiên; tác vụ dọn dữ liệu chạy chậm không được làm phiên hết hạn sống lại.

Không dùng mẫu “đọc người dùng, đóng giao dịch, tạo phiên từ dữ liệu cũ” nếu trong khoảng đó tài khoản có thể bị vô hiệu hóa. Xác định rõ điểm giao dịch và cách kiểm tra phiên bản tài khoản. Nếu lưu phiên trong Redis và tài khoản trong SQL, cần quy tắc nhất quán cho thu hồi, TTL và cache, không giả định hai kho tự giao dịch cùng nhau.

### 7.2. Không giữ trạng thái xác thực trong biến toàn cục của từng worker

Ứng dụng có bốn worker với bốn dictionary phiên sẽ có bốn tập trạng thái khác nhau. Đăng nhập trên worker này không bảo đảm worker khác nhìn thấy phiên. Khởi động lại một worker cũng không phải một cơ chế đăng xuất đáng tin cậy.

Dùng kho phiên dùng chung hoặc giải pháp framework phù hợp. Giữ đối tượng “người dùng hiện tại” trong phạm vi yêu cầu, không dùng biến toàn cục thay đổi theo yêu cầu gần nhất. Trong ASGI, tránh để thông tin của một coroutine bị tái sử dụng cho coroutine khác.

Băm mật khẩu là công việc tốn CPU. Không thực hiện trực tiếp trong event loop ASGI đang phục vụ mọi kết nối. Dùng cơ chế chạy công việc chặn mà framework hỗ trợ, có giới hạn đồng thời và theo dõi tải. Đưa vào thread không làm phép băm trở nên miễn phí; ngân sách tài nguyên vẫn phải được quản lý.

### 7.3. Khi trạng thái tài khoản thay đổi

| Sự kiện | Hành vi cần thiết |
| --- | --- |
| Vô hiệu hóa tài khoản | Chặn đăng nhập mới và không chấp nhận các phiên đang có |
| Đổi hoặc khôi phục mật khẩu | Áp dụng chính sách thu hồi phiên rõ ràng; thường thu hồi các phiên cũ và yêu cầu xác thực lại |
| Thay đổi quyền quan trọng | Không giữ quyền cũ vô hạn trong dữ liệu phiên hoặc cache |
| Phiên hết hạn | Trả trạng thái cần đăng nhập lại, không tự khôi phục từ dữ liệu phía trình duyệt |
| Thực hiện việc nhạy cảm | Cân nhắc yêu cầu xác thực lại hoặc yếu tố bổ sung theo mức rủi ro |

Tác vụ nền không có “người dùng hiện tại” theo nghĩa cookie trình duyệt. Khi đưa một công việc vào hàng đợi, lưu danh tính người yêu cầu và dữ kiện cần thiết theo chính sách; với tác vụ nhạy cảm, xác minh lại quyền tại thời điểm thực hiện. Không đưa mật khẩu hoặc token phiên thô vào thông điệp hàng đợi.

## 8. Vận hành và quan sát trạng thái

### Quan sát mà không ghi lại bí mật

Ghi sự kiện đăng nhập thành công, đăng nhập thất bại, tạo phiên, thu hồi phiên và thay đổi trạng thái tài khoản theo chính sách lưu giữ. Dùng mã sự kiện, mã người dùng nội bộ khi thích hợp và mã tương quan yêu cầu. Không ghi mật khẩu, header `Cookie`, token phiên, token CSRF hoặc toàn bộ thân yêu cầu xác thực.

Khi lỗi kho phiên, không coi “không đọc được trạng thái” là “phiên hợp lệ”. Từ chối yêu cầu cần bảo vệ với phản hồi lỗi dịch vụ phù hợp và theo dõi sự cố. Phân biệt lỗi hạ tầng với lỗi thông tin đăng nhập trong log nội bộ, nhưng không đưa chi tiết cơ sở dữ liệu ra thông báo cho người dùng.

## Lỗi thường gặp và cách sửa

| Cách làm | Vì sao chưa đủ | Cách thay thế |
| --- | --- | --- |
| Lưu `logged_in = True` trong trình duyệt | Máy chủ không có bằng chứng phiên | Tra phiên ở máy chủ trên yêu cầu cần bảo vệ |
| Dùng cùng token trước và sau đăng nhập | Không có ranh giới phiên mới rõ ràng | Cấp token mới, thu hồi token trước theo chính sách |
| Đăng xuất chỉ xóa dữ liệu giao diện | Phiên ở máy chủ chưa bị thu hồi | Thu hồi phiên, xóa cookie, dọn dữ liệu giao diện |
| Chỉ kiểm tra email trùng bằng một câu `SELECT` | Có thể có yêu cầu đăng ký đồng thời | Ràng buộc duy nhất và xử lý xung đột ghi |
| Trả nguyên đối tượng ORM người dùng | Dễ lộ trường nội bộ | Schema phản hồi chỉ chứa trường được phép |
| Tin vai trò đã lưu lâu trong phiên | Quyền có thể đã thay đổi | Đọc chính sách hiện hành hoặc kiểm tra phiên bản quyền |
| Dùng cookie `HttpOnly` rồi bỏ CSRF | Cookie vẫn được trình duyệt tự gửi | Áp dụng bảo vệ CSRF theo framework và mô hình triển khai |

## Bài thực hành

Các bài chỉ dùng dữ kiện giả lập, không gửi yêu cầu đến dịch vụ thật. Mỗi bài có đầu vào riêng và có thể giải độc lập.

1. **Cơ bản: hợp đồng tài khoản.** Ứng dụng quản lý công việc cùng nguồn dùng email, không yêu cầu xác minh email trong bản học tập và không tự đăng nhập sau đăng ký. Đầu vào là tài khoản mới `tasker@example.test`, một đăng nhập đúng, một đăng nhập sai và một lần tải lại trang. Lập bảng cho `POST /auth/register`, `POST /auth/login`, `GET /me`, `POST /auth/logout`: điều kiện, mã HTTP, dữ liệu công khai, thay đổi cookie và trạng thái giao diện. Nêu thêm cách giao diện phân biệt `401` với lỗi mạng; không được trình bày email là “đã xác minh”.
2. **Kiểm thử biên và tính độc lập của phiên.** Dùng một `AuthService` mới cho mỗi ca, đồng hồ giả ở `10_000`, email `fixture@example.test` và mật khẩu hợp lệ `Mat khau fixture chi dung cuc bo 2026`. Viết ba phương thức `unittest`: đăng ký với `ngan` báo `InvalidInput` rồi vẫn đăng ký được bằng mật khẩu hợp lệ; `current_user(None)` trả `None`; hai lần đăng nhập độc lập rồi đăng xuất lần thứ nhất chỉ làm mất phiên đó. Đầu ra là ba ca có assertion về kết quả, không truy cập dictionary nội bộ và không dùng `sleep()`.
3. **Nhất quán dữ liệu đăng ký.** Hai giao dịch cục bộ nhận lần lượt `TEAM@example.test` và `team@example.test`, cùng chính sách chuẩn hóa của bài. Ban đầu bảng `users` rỗng. Viết ràng buộc SQL cùng trình tự giao dịch cho mỗi yêu cầu, nêu điểm xử lý lỗi trùng, kết quả số bản ghi cuối và phản hồi công khai cho cả hai. Chỉ cần thiết kế hoặc giả lập bằng văn bản, không tạo tải mạng hay chạy đồng thời trên dịch vụ thật.
4. **Tổng hợp: ba worker và thu hồi phiên.** Một tài khoản tổng hợp có hai phiên `S1`, `S2`, cùng `auth_version=7`; ba worker dùng chung SQL cho tài khoản và một kho phiên chung. Worker A xử lý đăng xuất mọi thiết bị với phiên và CSRF hợp lệ; sau khi thao tác báo thành công, worker B nhận yêu cầu từ `S2`. Thiết kế thứ tự đọc/ghi, xử lý cache, phạm vi trạng thái theo yêu cầu và hành vi khi kho phiên không đọc được. Đầu ra là sơ đồ hoặc 6–8 bước kèm tiêu chí nghiệm thu rằng B không nhận phiên cũ và lỗi kho không bị coi là phiên hợp lệ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Hợp đồng mẫu:

| Endpoint và trường hợp | Phản hồi và cookie | Giao diện |
| --- | --- | --- |
| Đăng ký hợp lệ | `202`, thông báo trung tính, không cấp cookie đăng nhập | Khách, mời đăng nhập; không gắn nhãn email đã xác minh |
| Đăng nhập đúng | `200`, dữ liệu `PublicUser`, cookie phiên mới và cơ chế cấp CSRF | Đã đăng nhập |
| Đăng nhập sai | `401`, cùng thông báo công khai cho các lỗi xác thực | Khách, cho nhập lại |
| `/me` có phiên hợp lệ | `200`, chỉ `id` và `email` | Đã đăng nhập sau khi xác nhận |
| `/me` thiếu hoặc hết phiên | `401`, không chứa dữ liệu tài khoản | Khách, cần đăng nhập lại |
| Đăng xuất hợp lệ hoặc đã không còn phiên | `204`, thu hồi nếu còn và gửi cookie hết hạn đúng phạm vi | Khách, xóa dữ liệu tài khoản đang hiển thị |

Khi tải lại trang, bắt đầu ở trạng thái “đang kiểm tra”, gọi `/me` rồi cập nhật theo phản hồi. Lỗi mạng giữ trạng thái “không kiểm tra được”, không kết luận đã đăng xuất vì chưa có bằng chứng từ máy chủ. Các thao tác trình duyệt thay đổi trạng thái vẫn cần CSRF; luồng đăng nhập cần cơ chế cho khách trước khi cấp phiên mới.

**Bài 2.** Một lời giải có thể thêm lớp kiểm thử độc lập sau vào môi trường học tập:

```python
import unittest
from auth_demo import AuthService, InvalidInput


class ExtraAuthTests(unittest.TestCase):
    def setUp(self):
        self.now = 10_000.0
        self.auth = AuthService(clock=lambda: self.now)
        self.email = "fixture@example.test"
        self.password = "Mat khau fixture chi dung cuc bo 2026"

    def test_short_password_does_not_prevent_valid_registration(self):
        with self.assertRaises(InvalidInput):
            self.auth.register(self.email, "ngan")
        self.auth.register(self.email, self.password)
        result = self.auth.login(self.email, self.password)
        self.assertEqual(result.user.email, self.email)

    def test_absent_cookie_has_no_current_user(self):
        self.assertIsNone(self.auth.current_user(None))

    def test_logout_keeps_the_other_device(self):
        self.auth.register(self.email, self.password)
        first = self.auth.login(self.email, self.password)
        second = self.auth.login(self.email, self.password)
        self.auth.logout(first.session_token, first.csrf_token)
        self.assertIsNone(self.auth.current_user(first.session_token))
        self.assertEqual(
            self.auth.current_user(second.session_token), second.user
        )
```

Lần đăng ký hợp lệ sau lỗi chứng minh yêu cầu sai không tạo tài khoản chiếm định danh. Hai lần đăng nhập không truyền `previous_token`, vì đó là hai thiết bị độc lập; nếu truyền token của lần đầu, bài toán sẽ thành thay phiên trên cùng trình duyệt.

**Bài 3.** Đặt `email_normalized` là `NOT NULL UNIQUE`. Cả hai yêu cầu chuẩn hóa thành `team@example.test`, kiểm tra dữ liệu và băm mật khẩu trước khi mở giao dịch ngắn. Mỗi giao dịch thử `INSERT`; một giao dịch commit, giao dịch còn lại gặp xung đột ràng buộc, rollback rồi ánh xạ riêng lỗi trùng thành kết quả đăng ký trung tính. Kết thúc chỉ có một bản ghi, không thay mật khẩu bản ghi đã có. Cả hai phản hồi `202` cùng nội dung; các lỗi cơ sở dữ liệu khác phải được xử lý như lỗi hạ tầng, không giả vờ đăng ký thành công. Ràng buộc quyết định tính duy nhất vì hai câu kiểm tra trước khi ghi đều có thể thấy bảng rỗng.

**Bài 4.** Một thiết kế chấp nhận được dùng các bước sau:

1. A đọc phiên `S1`, kiểm tra thời hạn, trạng thái tài khoản và CSRF trong phạm vi yêu cầu.
2. A cập nhật `auth_version` từ 7 lên 8 bằng giao dịch SQL có điều kiện phù hợp; phiên bản trong phiên cũ vẫn là 7.
3. A thu hồi các bản ghi phiên của tài khoản trong kho chung. Việc này giúp dọn dữ liệu nhưng không thay thế đối chiếu phiên bản.
4. Chỉ báo thành công sau khi cập nhật phiên bản đã commit và các điều kiện nhất quán đã được đáp ứng. Nếu dọn kho lỗi, trả lỗi dịch vụ theo hợp đồng và cho phép thử lại an toàn; không hoàn tác phiên bản chỉ để giữ phiên cũ.
5. B tra `S2` ở kho chung; không thấy thì từ chối. Nếu bản ghi cũ còn tồn tại, B đọc phiên bản tài khoản hiện hành, thấy 7 khác 8 và từ chối.
6. Không dùng cache phiên bản lỗi thời cho cam kết thu hồi ngay sau phản hồi thành công. Chọn đọc nguồn nhất quán trên mỗi yêu cầu hoặc cơ chế đồng bộ cache có bảo đảm tương đương; dữ liệu danh tính hiện tại chỉ tồn tại trong phạm vi yêu cầu của B.
7. Khi không đọc được kho cần thiết, B trả lỗi dịch vụ phù hợp, không cấp quyền và không báo sai rằng mật khẩu không đúng. Nghiệm thu bằng fake repository/test client cục bộ xác nhận cả nhánh `S2` cũ và nhánh lỗi kho đều không trả dữ liệu được bảo vệ.

Cách này làm điểm commit phiên bản trở thành mốc thu hồi chung, không phụ thuộc việc mọi worker đã xóa dictionary cục bộ. Không giả định SQL và kho phiên khác công nghệ có chung một giao dịch nguyên tử.

</details>

## Câu hỏi tự kiểm tra

1. Một tài khoản đang `active` có đồng nghĩa yêu cầu hiện tại đã được xác thực không? Vì sao?
2. Vì sao SHA-256 dùng làm khóa tra cứu token ngẫu nhiên trong bài nhưng không dùng đơn lẻ cho mật khẩu?
3. Hạn tuyệt đối khác hạn không hoạt động như thế nào khi người dùng liên tục thao tác?
4. Vì sao cookie `HttpOnly` và `SameSite=Lax` chưa đủ để bỏ bảo vệ CSRF cho đăng nhập, đăng xuất?
5. Nếu kho phiên không phản hồi, nên trả `401` như trường hợp thiếu phiên hay xử lý thế nào?
6. Xác thực bằng phiên đã thành công có đủ để đọc một đơn hàng bất kỳ không? Máy chủ phải bổ sung kiểm tra gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** `active` chỉ cho biết tài khoản được phép hoạt động. Yêu cầu còn cần phiên hợp lệ, chưa hết hạn hoặc thu hồi và gắn đúng tài khoản.
2. **Hai đầu vào có tính chất khác nhau.** Token được sinh bằng nguồn ngẫu nhiên mật mã với entropy cao; băm nhanh phục vụ tra cứu mà không giữ token thô. Mật khẩu do người chọn cần bộ băm chuyên dụng có salt và chi phí phù hợp, như cơ chế PBKDF2 minh họa hoặc bộ băm được framework duy trì.
3. **Hoạt động chỉ có thể cập nhật hạn không hoạt động.** Hạn tuyệt đối gắn với thời điểm cấp ban đầu nên vẫn kết thúc phiên dù liên tục dùng. Cả hai điều kiện đều được kiểm tra ở máy chủ, không phụ thuộc cookie còn nằm trong trình duyệt hay không.
4. **Các thuộc tính giải quyết những phần khác nhau.** `HttpOnly` ngăn JavaScript đọc trực tiếp cookie, không ngăn trình duyệt tự gửi cookie; `SameSite` chỉ hạn chế một số ngữ cảnh gửi. Cần bảo vệ CSRF theo mô hình framework, kể cả trước đăng nhập, thay vì suy luận các thuộc tính cookie tự xác nhận ý định của người dùng.
5. **Đó là trạng thái chưa xác minh được do lỗi hạ tầng.** Không trả dữ liệu cần bảo vệ; trả lỗi dịch vụ phù hợp, ví dụ `503` nếu đúng hợp đồng, và ghi nhận sự cố không kèm bí mật. `401` cho biết thiếu thông tin xác thực hợp lệ, còn lỗi kho không chứng minh phiên đã mất hiệu lực.
6. **Chưa đủ.** Sau khi lấy danh tính từ phiên, máy chủ phải kiểm tra quyền sở hữu hoặc chính sách truy cập đơn hàng tương ứng. Trạng thái đã đăng nhập không tự cấp quyền trên tài nguyên của người khác.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng nêu rõ đăng ký có xác minh email và tự đăng nhập hay không; email đúng định dạng không được gắn nhãn đã xác minh.
- [ ] Adapter giới hạn thân yêu cầu, kiểm tra kiểu và độ dài trước khi gọi lõi; không chuẩn hóa làm đổi mật khẩu.
- [ ] Mật khẩu dùng bộ băm chuyên dụng có salt, có kế hoạch nâng cấp định dạng/tham số và không xuất hiện trong log.
- [ ] Định danh chuẩn hóa có ràng buộc duy nhất ở kho chung; lỗi trùng không thay thông tin đăng nhập đã tồn tại.
- [ ] Đăng nhập thành công cấp token mới; thông báo thất bại bên ngoài nhất quán và có giới hạn tần suất phù hợp.
- [ ] Cookie production có `Secure`, `HttpOnly`, `SameSite`, phạm vi đúng; token phiên không nằm trong JSON hoặc log.
- [ ] Đăng ký, đăng nhập và thao tác thay đổi trạng thái có kiểm tra CSRF đúng mô hình, không chỉ dựa vào `SameSite`.
- [ ] Mỗi yêu cầu cần bảo vệ kiểm tra hạn không hoạt động, hạn tuyệt đối, trạng thái tài khoản, phiên bản và quyền tài nguyên.
- [ ] Kiểm thử cục bộ xác nhận đăng xuất một phiên giữ phiên khác, đăng xuất mọi thiết bị thu hồi các phiên cũ, và cookie được xóa đúng phạm vi.
- [ ] Ba worker cùng quan sát được thu hồi; trạng thái người dùng hiện tại chỉ nằm trong phạm vi yêu cầu và lỗi kho không cấp quyền.
- [ ] Giao diện phân biệt `401` với lỗi mạng/lỗi dịch vụ, dọn dữ liệu sau đăng xuất và không dùng cờ lưu cục bộ làm bằng chứng đăng nhập.
- [ ] Bộ kiểm thử dùng tài khoản tổng hợp và đồng hồ giả, bao gồm đúng ranh giới TTL; chưa coi kiểm thử lõi là bằng chứng adapter HTTP đã đúng.

## Tổng kết

Một luồng tài khoản hoàn chỉnh có ranh giới rõ ràng: đăng ký tạo bản ghi hợp lệ, đăng nhập cấp phiên mới, mỗi yêu cầu xác minh trạng thái hiện hành, còn đăng xuất kết thúc quyền sử dụng phiên ở cả máy chủ lẫn máy khách. Framework có thể cung cấp phần lớn cơ chế, nhưng ứng dụng vẫn phải quyết định và kiểm thử những ranh giới đó.

## Tài liệu tham khảo

- [Django: Using the Django authentication system](https://docs.djangoproject.com/en/stable/topics/auth/default/)
  Tra cứu API đăng nhập, đăng xuất, người dùng hiện tại và phân quyền khi thay lõi minh họa bằng cơ chế framework.
- [Django: How to use sessions](https://docs.djangoproject.com/en/stable/topics/http/sessions/)
  Tra cứu backend lưu phiên, vòng đời dữ liệu phiên, thời hạn và cấu hình cookie trong triển khai nhiều worker.
- [Django: Cross Site Request Forgery protection](https://docs.djangoproject.com/en/stable/ref/csrf/)
  Tra cứu token, middleware và các điều kiện kiểm tra CSRF cho luồng trình duyệt.
- [Python: secrets — Generate secure random numbers](https://docs.python.org/3/library/secrets.html)
  Tra cứu `token_urlsafe()` và nguồn ngẫu nhiên phù hợp để tạo token phiên, thay vì bộ sinh ngẫu nhiên thông thường.
