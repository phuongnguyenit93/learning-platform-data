# Thu hồi session cũ khi đổi mật khẩu

## 1. Vì sao đổi mật khẩu chưa đủ để bảo vệ tài khoản?

Khi người dùng **đổi mật khẩu**, máy chủ thường xác minh mật khẩu hiện tại, kiểm tra mật khẩu mới rồi tạo **password hash** mới bằng Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt và tham số chi phí phù hợp. Đây là bước cần thiết để ngăn người khác tiếp tục đăng nhập bằng **mật khẩu cũ**.

Tuy nhiên, một người có thể đã đăng nhập từ trước. Sau khi đăng nhập thành công, ứng dụng thường phát hành một **session cookie**, **access token** hoặc **refresh token**. Các giá trị này cho phép gửi yêu cầu đã xác thực mà **không nhập lại mật khẩu trong mỗi request**.

Nếu attacker đã đánh cắp một session token, việc thay password hash trong database **không tự động làm token đó hết hiệu lực**. Attacker có thể tiếp tục sử dụng phiên đã chiếm cho đến khi ứng dụng thực sự từ chối phiên, token hết hạn hoặc bị thu hồi theo một cơ chế có hiệu lực.

Vì vậy, trong chương **Đổi mật khẩu**, mục tiêu của bài này là trả lời:

1. Những session nào cần bị thu hồi khi mật khẩu thay đổi?
2. Làm thế nào để phiên cũ **không còn được cấp quyền**, kể cả khi token vẫn tồn tại trên thiết bị?
3. Khác biệt giữa session phía server, JWT và refresh token là gì?
4. Làm sao ngăn lỗi *race condition*, cache cũ hoặc hệ thống nhiều node khiến phiên cũ vẫn hoạt động?
5. Kiểm thử thế nào để chứng minh session đã bị vô hiệu hóa trong phạm vi thiết kế?

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, thu hồi session là lớp bảo vệ **sau xác thực mật khẩu**, bổ trợ cho password hashing chống dò đoán ngoại tuyến. Một thuật toán KDF mạnh không thay thế được việc quản lý phiên.

> **Ghi nhớ trước:** **Đổi mật khẩu không đồng nghĩa tự đăng xuất các thiết bị.** Cần thiết kế và kiểm tra một **cơ chế thu hồi session/token** riêng. Nếu nghi ngờ bị chiếm tài khoản, nên thu hồi toàn bộ các phiên có nguy cơ, không chỉ thay mật khẩu.

## 2. Phân biệt password hash, session và refresh token

| Thành phần | Nó chứng minh hoặc cho phép điều gì? | Nơi thường lưu | Đổi mật khẩu có tự vô hiệu hóa không? |
| --- | --- | --- | --- |
| **Password hash** | Dùng để xác minh mật khẩu người dùng nhập | Database tài khoản | **Có thay đổi** khi tạo hash mới từ mật khẩu mới |
| **Session ID dạng opaque** | Tham chiếu một phiên đã xác thực mà server quản lý | Cookie client; trạng thái session ở server | **Không**, trừ khi server xóa/đánh dấu hết hiệu lực |
| **Access token tự chứa (JWT)** | Mang các claim để API xác nhận quyền trong thời hạn token | Client hoặc cookie, tùy kiến trúc | **Không mặc nhiên**; chữ ký vẫn hợp lệ tới khi hết hạn hoặc có kiểm tra thu hồi |
| **Refresh token** | Xin access token mới mà không phải nhập lại mật khẩu | Client bảo vệ an toàn; thông tin token/family ở server | **Không**, nếu không thu hồi hoặc vô hiệu hóa token family |
| **Persistent login / “Remember me”** | Duy trì trạng thái đăng nhập dài hạn | Cookie/token lâu dài và record phía server | Cần xử lý **riêng** nếu không dùng chung cơ chế thu hồi |
| **API key / app password** | Cấp quyền cho chương trình hoặc thiết bị cụ thể | Kho credential/token riêng | Không nhất thiết chịu ảnh hưởng của đổi mật khẩu người dùng |
| **Kết nối WebSocket đã mở** | Truyền dữ liệu qua kết nối đang được xác thực | Kết nối sống trên máy chủ | Không tự đóng chỉ vì database đã đổi password hash |

**Password hash** không phải một loại session token. Password KDF như Argon2id dùng salt ngẫu nhiên và work factor để làm mỗi phép thử ngoại tuyến tốn CPU/RAM. Trong khi đó, **session token** thường phải đủ ngẫu nhiên để không thể đoán và được kiểm tra theo trạng thái cấp quyền hiện tại.

Một token phiên ngẫu nhiên 256 bit có thể lưu dưới dạng **digest SHA-256 của token** trong session store, vì đầu vào là token sinh bằng CSPRNG có entropy cao. Điều này **khác hoàn toàn** với việc lưu mật khẩu người dùng bằng `SHA256(password)` — vốn quá nhanh cho dữ liệu dễ đoán.

## 3. Quyết định chính sách thu hồi theo tình huống

Không có một cách giữ/thu hồi phiên duy nhất cho mọi sản phẩm. Cần công bố rõ chính sách theo loại sự kiện và mức rủi ro:

| Sự kiện | Chính sách thường nên cân nhắc | Ghi chú |
| --- | --- | --- |
| **Đổi mật khẩu chủ động**, đã xác minh lại mật khẩu cũ và yếu tố cần thiết | Thu hồi **mọi phiên khác**; phiên hiện tại có thể được **xoay token** và giữ sau khi kiểm tra lại | UX thuận tiện nhưng phải có bảo vệ chống session fixation/hijack |
| **Đổi mật khẩu trong tình huống nghi ngờ lộ session** | Thu hồi **tất cả phiên cũ**, kể cả phiên đang dùng; chỉ tạo phiên mới sau khi xác thực phù hợp | Không để attacker giữ phiên đã chiếm |
| **Đặt lại mật khẩu khi quên** qua token/email khôi phục | Mặc định ưu tiên **thu hồi toàn bộ session và refresh token cũ** | Không tự suy rằng người đặt lại đã đăng nhập ở mọi thiết bị |
| **Cưỡng bức đặt lại sau sự cố / admin reset** | Thu hồi mọi credential phiên thuộc phạm vi sự cố, yêu cầu xác thực lại | Cân nhắc API keys, kết nối dài hạn và hệ thống liên kết |
| **Nâng work factor/rehash** nhưng mật khẩu đầu vào **không đổi** | Không phải lúc nào cũng cần đăng xuất mọi thiết bị | Đây là nâng cấp dữ liệu xác minh, không phải sự kiện đổi bí mật |
| **Tài khoản bị khóa, xóa hoặc vô hiệu hóa** | Thu hồi hoặc từ chối ngay các phiên theo chính sách | Không để session cũ vượt qua trạng thái bị chặn |

**Quan trọng:** Nếu attacker **biết mật khẩu mới**, thu hồi session cũ không ngăn họ đăng nhập lại. Nếu attacker có **refresh token hoặc API key riêng**, chỉ đổi password hash cũng không thu hồi được chúng. Cần xác định đầy đủ bề mặt credential của hệ thống.

### “Đăng xuất khỏi tất cả thiết bị” nghĩa là gì?

Một nút bấm mang tên này phải có định nghĩa kiểm thử được: sau khi hoàn tất, **mọi session thuộc phạm vi thu hồi** phải bị từ chối tại điểm kiểm tra quyền tương ứng, trong thời gian truyền hiệu lực đã công bố. Không nên hứa “đăng xuất tức thì” nếu JWT đang hoạt động vẫn có thể dùng đến hết hạn mà không có cơ chế kiểm tra thu hồi.

Nếu giữ phiên hiện tại, cần **cấp token mới**, không mặc định giữ nguyên session ID trước khi đổi mật khẩu. Với luồng rủi ro cao, có thể yêu cầu đăng nhập mới toàn bộ.

## 4. Luồng đổi mật khẩu và thu hồi phiên

Một luồng an toàn điển hình:

1. Client gửi yêu cầu đổi mật khẩu qua **HTTPS**, trong một phiên đang được phép hoạt động.
2. Server kiểm tra **CSRF** nếu dùng cookie tự gửi, giới hạn tốc độ và xác nhận quyền/phiên hiện hành.
3. Với thay đổi nhạy cảm, yêu cầu **xác minh lại mật khẩu hiện tại** và/hoặc **MFA/step-up authentication** theo chính sách.
4. Kiểm tra mật khẩu mới (độ dài, mật khẩu phổ biến/bị lộ, giới hạn đầu vào) và tạo **hash mới** với salt ngẫu nhiên, work factor phù hợp.
5. Trong **một giao dịch nhất quán**, thay password hash và cập nhật trạng thái/phiên bản xác thực; thu hồi các session/refresh token cũ thuộc phạm vi yêu cầu.
6. Nếu được phép tiếp tục ở thiết bị hiện tại, tạo **session mới có token ngẫu nhiên mới** sau khi điều kiện an toàn được đáp ứng.
7. Phản hồi thành công chỉ khi việc cập nhật bảo mật bắt buộc đã hoàn tất; thông báo thay đổi mật khẩu bằng kênh phù hợp, **không gửi mật khẩu**.
8. Các API ở những thiết bị cũ phải từ chối token bị thu hồi, trả lỗi xác thực phù hợp và yêu cầu đăng nhập lại.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as API đổi mật khẩu
    participant D as Database/Session store
    participant K as Password KDF
    actor O as Thiết bị có phiên cũ
    U->>A: Đổi mật khẩu qua HTTPS + phiên hiện hành
    A->>D: Đọc credential + kiểm tra phiên
    A->>K: Verify mật khẩu hiện tại
    K-->>A: Hợp lệ
    A->>A: Chính sách mật khẩu mới / MFA nếu cần
    A->>K: Tạo hash mới với salt mới
    K-->>A: Verifier mới
    A->>D: Transaction: cập nhật hash + tăng auth_version + revoke phiên cũ
    D-->>A: Commit thành công
    A-->>U: Xác nhận; phiên mới nếu chính sách cho phép
    O->>A: Gửi request bằng session cũ
    A->>D: Kiểm tra revoked/auth_version
    D-->>A: Phiên không hợp lệ
    A-->>O: 401; yêu cầu đăng nhập lại
~~~

**Đừng tách “đã đổi mật khẩu” và “sẽ thu hồi session sau” thành hai kết quả được coi là an toàn như nhau** nếu chính sách yêu cầu thu hồi đồng thời. Một job nền bị trễ hoặc lỗi có thể tạo khoảng thời gian mà mật khẩu đã đổi nhưng phiên attacker vẫn hoạt động.

## 5. Hai cơ chế phổ biến: session store và phiên bản xác thực

### 5.1. Thu hồi theo từng session

Nếu dùng **session phía server**, bảng hoặc kho session có thể chứa:

~~~text
session_token_digest | user_id | issued_at | expires_at | revoked_at
~~~

Khi đổi mật khẩu, server tìm tất cả session của người dùng và:

- Đặt `revoked_at` cho session thuộc phạm vi thu hồi; hoặc
- Xóa session record khỏi kho quản lý, nếu mô hình lưu trữ cho phép.

Mỗi request bảo vệ phải kiểm tra **session tồn tại, chưa bị thu hồi, chưa hết hạn và tài khoản còn hợp lệ**. Chỉ xóa cookie ở **trình duyệt đang thao tác** là chưa đủ: attacker vẫn giữ bản sao token trên thiết bị khác.

**Rủi ro:** Nếu hệ thống có cache session không kiểm tra trạng thái nguồn hoặc cache không bị vô hiệu hóa, một token đã thu hồi ở DB vẫn có thể được chấp nhận từ cache.

### 5.2. Thu hồi bằng `auth_version` hoặc `session_epoch`

Một cơ chế bổ sung là lưu một **số phiên bản xác thực tăng đơn điệu** của tài khoản:

~~~text
accounts:
  id = 42
  auth_version = 8

sessions:
  user_id = 42
  auth_version = 8
~~~

Khi đổi mật khẩu, tăng `auth_version` từ 8 lên 9. Khi xác minh một request, server chỉ chấp nhận session nếu:

\[
\text{session.auth\_version}
=\text{account.auth\_version}
\]

Phiên có version 8 lập tức trở thành **lỗi thời theo trạng thái authoritative**. Điều này giúp vô hiệu hóa hàng loạt session **kể cả khi một record session cũ bị bỏ sót**, miễn là mọi API đều kiểm tra phiên bản hiện hành ở nguồn nhất quán.

| Cơ chế | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Xóa/đánh dấu từng session | Quản lý cụ thể từng thiết bị, có thể thu hồi riêng từng phiên | Phải biết đủ nơi lưu và xử lý cache/replica |
| `auth_version` cấp tài khoản | Thu hồi hàng loạt đơn giản; hỗ trợ phòng vệ bổ sung khi quên một session | Đòi hỏi kiểm tra phiên bản ở mỗi lần cấp quyền hoặc cache có cơ chế vô hiệu hóa đúng |
| Kết hợp cả hai | Quản lý từng phiên **và** thu hồi toàn bộ khi đổi mật khẩu | Tăng trách nhiệm vận hành và đồng bộ |

**Version tăng nguyên tử** thường tránh được nhiều vấn đề của cách so timestamp như `issued_at < password_changed_at`. Timestamp có thể có độ phân giải thấp, lệch đồng hồ giữa node hoặc lỗi biên khi hai thao tác xảy ra trong cùng một giây.

## 6. Ví dụ Python: Argon2id + SQLite thu hồi toàn bộ session cũ

Ví dụ dưới mô phỏng **một tiến trình** với database **SQLite trong bộ nhớ**. Mục tiêu là làm rõ bốn điều:

1. Mật khẩu được lưu bằng **Argon2id**, không lưu plaintext.
2. Session token được tạo từ nguồn ngẫu nhiên mật mã, chỉ lưu **SHA-256 digest của token ngẫu nhiên**.
3. Đổi mật khẩu tăng `credential_version` và `auth_version`, đồng thời đánh dấu mọi session cũ đã thu hồi.
4. Phiên mới (nếu chính sách cho phép) có **token mới** và version mới; token cũ phải bị từ chối.

**Ví dụ minh họa, không phải server đăng nhập production.** Thư viện: `python -m pip install argon2-cffi`. Ứng dụng thật còn phải có kiểm tra CSRF, MFA/step-up, giới hạn tốc độ, policy mật khẩu, kết nối DB an toàn, phân tán nhiều node và kiểm soát cookie/refresh token.

~~~python
import hashlib
import secrets
import sqlite3
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB: chỉ là ứng viên để benchmark.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

db = sqlite3.connect(":memory:", isolation_level=None)
db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")
db.executescript("""
CREATE TABLE accounts (
    id INTEGER PRIMARY KEY,
    password_hash TEXT NOT NULL,
    credential_version INTEGER NOT NULL DEFAULT 1,
    auth_version INTEGER NOT NULL DEFAULT 1,
    account_state TEXT NOT NULL DEFAULT 'ACTIVE'
);
CREATE TABLE sessions (
    token_digest BLOB PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES accounts(id),
    auth_version INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    revoked_at INTEGER
);
""")


def digest_token(raw_token: str) -> bytes:
    # Token được tạo ngẫu nhiên 256 bit, KHÔNG phải mật khẩu người dùng.
    return hashlib.sha256(raw_token.encode("ascii")).digest()


def active_session(raw_token: str, now: int):
    if (
        not isinstance(raw_token, str)
        or not raw_token.isascii()
        or len(raw_token) > 256
    ):
        return None
    return db.execute(
        """SELECT s.user_id, s.auth_version, a.credential_version
           FROM sessions AS s
           JOIN accounts AS a ON a.id = s.user_id
           WHERE s.token_digest = ?
             AND s.revoked_at IS NULL
             AND s.expires_at > ?
             AND s.auth_version = a.auth_version
             AND a.account_state = 'ACTIVE'""",
        (digest_token(raw_token), now),
    ).fetchone()


def issue_demo_session(user_id: int, now: int) -> str:
    # Chỉ dùng ở demo: production phải xác minh credential và kiểm tra
    # phiên bản/ngữ cảnh cấp phiên trong transaction.
    row = db.execute(
        "SELECT auth_version FROM accounts WHERE id = ?",
        (user_id,),
    ).fetchone()
    token = secrets.token_urlsafe(32)
    db.execute(
        """INSERT INTO sessions(
             token_digest, user_id, auth_version, expires_at, revoked_at)
           VALUES (?, ?, ?, ?, NULL)""",
        (digest_token(token), user_id, row["auth_version"], now + 3600),
    )
    return token


def change_password(
    old_session_token: str,
    old_password: str,
    new_password: str,
    now: int,
) -> str | None:
    # Demo: production phải dùng policy mật khẩu và MFA/step-up phù hợp.
    if len(new_password.encode("utf-8")) < 12:
        return None

    session_before = active_session(old_session_token, now)
    if session_before is None:
        return None

    user_id = session_before["user_id"]
    account = db.execute(
        "SELECT password_hash, credential_version FROM accounts WHERE id = ?",
        (user_id,),
    ).fetchone()
    if account is None:
        return None

    try:
        hasher.verify(account["password_hash"], old_password)
    except (VerificationError, InvalidHashError):
        return None

    # KDF nặng được chạy TRƯỚC transaction, tránh giữ lock quá lâu.
    new_hash = hasher.hash(new_password)
    replacement_token = secrets.token_urlsafe(32)

    db.execute("BEGIN IMMEDIATE")
    try:
        # Kiểm tra lại để tránh race với đổi mật khẩu, thu hồi hay khóa
        # tài khoản xảy ra trong lúc đang verify/hash.
        current = active_session(old_session_token, now)
        if (
            current is None
            or current["user_id"] != user_id
            or current["credential_version"]
               != account["credential_version"]
        ):
            db.rollback()
            return None

        changed = db.execute(
            """UPDATE accounts
               SET password_hash = ?,
                   credential_version = credential_version + 1,
                   auth_version = auth_version + 1
               WHERE id = ?
                 AND credential_version = ?
                 AND account_state = 'ACTIVE'""",
            (new_hash, user_id, account["credential_version"]),
        )
        if changed.rowcount != 1:
            db.rollback()
            return None

        # Tất cả session cũ, kể cả session hiện tại, bị thu hồi.
        db.execute(
            """UPDATE sessions SET revoked_at = ?
               WHERE user_id = ? AND revoked_at IS NULL""",
            (now, user_id),
        )

        # Chính sách demo: tạo lại phiên hiện tại với token mới.
        db.execute(
            """INSERT INTO sessions(
                 token_digest, user_id, auth_version,
                 expires_at, revoked_at)
               VALUES (?, ?, ?, ?, NULL)""",
            (
                digest_token(replacement_token),
                user_id,
                current["auth_version"] + 1,
                now + 3600,
            ),
        )
        db.commit()
        return replacement_token
    except Exception:
        db.rollback()
        raise


now = int(time.time())
db.execute(
    "INSERT INTO accounts(id, password_hash) VALUES (?, ?)",
    (42, hasher.hash("mat-khau-cu-chi-dung-demo")),
)
old_session_a = issue_demo_session(42, now)
old_session_b = issue_demo_session(42, now)

new_session = change_password(
    old_session_a,
    "mat-khau-cu-chi-dung-demo",
    "mat-khau-moi-rieng-cho-demo",
    now + 10,
)
assert new_session is not None
assert active_session(old_session_a, now + 11) is None
assert active_session(old_session_b, now + 11) is None
assert active_session(new_session, now + 11) is not None

updated_hash = db.execute(
    "SELECT password_hash FROM accounts WHERE id = 42"
).fetchone()["password_hash"]
assert hasher.verify(updated_hash, "mat-khau-moi-rieng-cho-demo")
db.close()
~~~

### Vì sao code kiểm tra lại trạng thái trong transaction?

Việc xác minh Argon2id và tạo hash mới có thể tốn thời gian. Trong khoảng đó:

- Một request khác có thể đã đổi mật khẩu.
- Chủ tài khoản có thể đã đặt lại mật khẩu và thu hồi session.
- Tài khoản có thể bị khóa bởi hệ thống rủi ro.

Nếu server cập nhật mà **không kiểm tra lại**, một thao tác chạy chậm có thể ghi đè credential mới hoặc tái cấp phiên trái với trạng thái thu hồi. Vì vậy, code minh họa dùng `credential_version` để bảo vệ cập nhật và `auth_version` để làm phiên cũ không còn hợp lệ.

**Giới hạn:** SQLite trong bộ nhớ chỉ mô phỏng tính nguyên tử ở phạm vi demo. Trong production cần transaction/locking và chính sách nhất quán ở DB thật; có thể phải dùng session store riêng, nhiều service, event bus, cache và các cơ chế bảo vệ khác. Các yếu tố MFA/CSRF/cookie không được triển khai trong đoạn mã.

## 7. JWT tự chứa: tại sao chỉ thay password hash không thu hồi được?

Một **JWT có chữ ký hợp lệ** có thể được API xác minh bằng chữ ký, claim `exp` và các điều kiện khác **mà không đọc database của tài khoản**.

Giả sử:

~~~text
T0: JWT của user 42 được phát hành, exp = T0 + 15 phút.
T1: User 42 đổi mật khẩu, server tăng auth_version.
T2: API chỉ kiểm tra JWT signature + exp, không kiểm tra auth_version.
T3: JWT cũ vẫn có thể được API chấp nhận tới khi hết hạn.
~~~

Đổi password hash **không làm chữ ký JWT cũ tự sai**. Muốn thu hồi trước `exp` cần cơ chế bổ sung:

| Cơ chế | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| **Token version / auth_version claim** | Đưa version vào token và so với version hiện hành ở nguồn tin cậy | Cần kiểm tra trạng thái ở mỗi request hoặc cache vô hiệu hóa đúng |
| **Denylist theo `jti`** | Đánh dấu JWT cụ thể đã bị thu hồi cho tới khi hết hạn | Phải lưu và kiểm tra danh sách thu hồi; quản lý TTL và đồng bộ |
| **Access token TTL ngắn** | Giảm cửa sổ sử dụng của token cũ | **Không thu hồi ngay**, chỉ giới hạn thời gian tồn tại |
| **Token introspection / gateway tập trung** | Mọi API hỏi một thành phần xác thực về hiệu lực token | Tăng phụ thuộc availability, độ trễ và cache |
| **Đổi khóa ký JWT** | Làm vô hiệu token ký bằng khóa bị loại bỏ | Ảnh hưởng phạm vi lớn; không phải giải pháp thông thường cho đổi mật khẩu của một user |

**Ví dụ thiết kế:** JWT chứa claim `auth_version=7`; sau khi đổi mật khẩu, DB có `auth_version=8`. API phải đối chiếu và **từ chối** token version 7. Nếu API không đối chiếu trạng thái mới, claim version đơn thuần **không có tác dụng thu hồi**.

Không thể vừa hứa **JWT hoàn toàn stateless, không bao giờ tra cứu trạng thái**, vừa bảo đảm **thu hồi ngay toàn bộ JWT đã cấp** theo từng người dùng. Đây là sự đánh đổi kiến trúc phải được công bố rõ.

## 8. Refresh token và “Remember me” cần thu hồi riêng

Một access token hết hạn nhanh vẫn có thể được cấp mới nếu **refresh token cũ** còn hợp lệ. Vì vậy, nếu chỉ thu hồi access token mà bỏ quên refresh token, attacker có thể tiếp tục duy trì truy cập.

Một hệ thống thường quản lý refresh token theo **token family** hoặc từng thiết bị:

~~~text
account_id | token_family_id | token_digest | issued_at | expires_at
           | rotated_at      | revoked_at  | auth_version
~~~

Khi đổi mật khẩu và chính sách yêu cầu đăng xuất tất cả:

1. Vô hiệu hóa **mọi refresh token/token family cũ** của tài khoản.
2. Vô hiệu hóa persistent login / “Remember me” token tương ứng.
3. Làm access token cũ không được phép cấp quyền sau khi thu hồi, bằng version/introspection/denylist theo mục tiêu.
4. Nếu người dùng được giữ phiên hiện tại, tạo **refresh token mới** gắn phiên bản xác thực mới và bảo vệ nó đúng cách.
5. Nếu phát hiện refresh token bị sử dụng lại sau rotation, kích hoạt biện pháp phát hiện replay và thu hồi token family theo chính sách.

**Refresh token rotation** thường có nghĩa một lần dùng token thành công sẽ cấp token mới và làm token trước đó không còn dùng lại được. Khi có nhiều request refresh đồng thời, phải xử lý race, token family và tính nguyên tử theo thiết kế; không để hai refresh token “mới nhất” đều sống lâu ngoài ý muốn.

Với ứng dụng mobile, việc xóa token ở client **không đủ** nếu bản sao token ở thiết bị khác vẫn hợp lệ. Trạng thái từ chối phải được thực thi ở server hoặc thành phần xác thực dùng chung.

## 9. Race condition: phiên cũ có thể sống lại như thế nào?

### 9.1. Đổi mật khẩu đồng thời với đăng nhập

~~~text
Request A: verify mật khẩu cũ        -> hợp lệ
Request B: đổi mật khẩu mới          -> commit + tăng auth_version
Request A: phát hành session mới     -> nếu không kiểm tra lại,
                                       có thể cấp quyền từ credential cũ
~~~

**Giải pháp:** Sau khi verify password, lúc **phát hành session**, phải kiểm tra tài khoản và `credential_version`/`auth_version` vẫn tương ứng với bản ghi đã xác minh. Nếu credential đã thay đổi, **không phát hành session** từ kết quả verify cũ.

Chỉ tăng `auth_version` **không đủ** nếu một request đăng nhập đến muộn đọc phiên bản mới để gắn lên session nhưng lại dựa trên **mật khẩu cũ đã xác minh trước khi đổi**.

### 9.2. Hai yêu cầu đổi mật khẩu cùng lúc

Nếu hai request đọc cùng password hash cũ, cùng xác minh thành công, cả hai có thể tính hash mới khác nhau. Nếu ghi mù, request chạy chậm sẽ ghi đè kết quả mới hơn.

**Giải pháp:** Dùng `credential_version` và điều kiện so phiên bản trong giao dịch (*optimistic locking* / compare-and-swap); chỉ một update ứng với phiên bản đã đọc được chấp nhận. Request còn lại phải xử lý thất bại có kiểm soát hoặc yêu cầu xác minh lại từ trạng thái mới.

### 9.3. Phiên đang xử lý request khi bị thu hồi

Nếu một request đã qua bước kiểm tra session **trước thời điểm thu hồi**, nó có thể tiếp tục chạy trong khi phiên vừa bị vô hiệu hóa. Điều này có nghĩa:

- Kiểm tra token đầu request **không nhất thiết hủy được mọi tác vụ đã bắt đầu**.
- Với thao tác nhạy cảm (chuyển tiền, đổi email, tạo API key, đổi mật khẩu), có thể cần **kiểm tra lại quyền/trạng thái ngay trước commit** hoặc cơ chế giao dịch nhất quán.
- Với WebSocket và background jobs, cần thiết kế đóng kết nối, kiểm tra lại version ở điểm có ý nghĩa hoặc truyền sự kiện thu hồi.

**Không nên hứa “thu hồi ngay lập tức” nếu request đã được xác nhận trước đó vẫn có thể hoàn tất.** Hãy xác định rõ ranh giới hiệu lực và kiểm thử.

## 10. Cache, nhiều node và nhiều vùng dữ liệu

Trong hệ thống nhiều instance, phiên có thể được xác minh bằng cache local, Redis, database chính, read replica hoặc auth gateway.

~~~mermaid
flowchart LR
    U["Client giữ token cũ"] --> G["API Gateway"]
    G --> A["API node A"]
    G --> B["API node B"]
    A --> C["Cache auth_version"]
    B --> C
    C --> D["Kho trạng thái xác thực authoritative"]
    D --> E["Thay mật khẩu + tăng auth_version"]
    E --> F["Sự kiện vô hiệu cache / cập nhật trạng thái"]
    F --> C
~~~

**Rủi ro:** Node A đọc version cũ từ cache và tiếp tục chấp nhận session sau khi Node B đã thay password hash và version ở DB.

Giảm rủi ro bằng cách:

1. Xác định **nguồn trạng thái authoritative** cho version/thu hồi và độ nhất quán yêu cầu.
2. Đảm bảo mọi API có quyền truy cập dữ liệu nhạy cảm đều **thực thi** kiểm tra session/token; không chỉ kiểm tra ở màn hình frontend.
3. Có cơ chế **vô hiệu hóa cache** (pub/sub, event bus, versioned cache key) và giới hạn TTL phù hợp. Đánh giá độ trễ phát tán, mất sự kiện và cache lỗi thời.
4. Với tác vụ bảo mật cao, cân nhắc đọc trạng thái từ nguồn **đủ nhất quán** và từ chối có kiểm soát nếu hệ thống thu hồi không sẵn sàng (*fail closed* khi chính sách yêu cầu).
5. Đo **thời gian từ commit đổi mật khẩu đến lúc mọi API từ chối phiên cũ**, kể cả giữa các region/node.
6. Kiểm tra kết nối dài hạn, API gateway, hệ thống xử lý hàng đợi và worker có mang theo quyền được cấp từ phiên cũ hay không.

Nếu cache version có TTL 60 giây mà không có invalidation, **cửa sổ còn chấp nhận phiên cũ có thể kéo dài đến khi cache hết hạn**. Hãy nêu rõ giới hạn này trong thiết kế; không gắn nhãn “revoke tức thì”.

## 11. Cookie, CSRF và bảo vệ phiên mới

Thu hồi phiên cũ chỉ hữu ích nếu **phiên mới** không bị lộ hoặc gắn vào session attacker đã kiểm soát.

Trong ứng dụng web dựa trên cookie:

- Ưu tiên cookie phiên có `HttpOnly` và `Secure`, dùng `SameSite` phù hợp với luồng đăng nhập thực tế.
- Có thể dùng tên cookie bắt đầu bằng `__Host-` nếu đáp ứng yêu cầu của trình duyệt: `Secure`, `Path=/` và **không** đặt `Domain`.
- Không đặt session token trong URL, log, analytics hoặc cookie có thể đọc từ JavaScript nếu không cần thiết.
- Bảo vệ POST đổi mật khẩu bằng **CSRF token** hoặc cơ chế chống CSRF phù hợp. `SameSite` là một lớp hỗ trợ nhưng không mặc nhiên thay thế mọi biện pháp CSRF.
- **Xoay session ID/token sau sự kiện nhạy cảm** để giảm rủi ro session fixation; nếu cấp refresh token mới, lưu theo chính sách bảo vệ token.
- Không tạo lại session cũ bằng cách khôi phục cookie từ local storage hoặc đồng bộ token lịch sử trên thiết bị.
- Có thời hạn phiên, kiểm soát không hoạt động, ghi nhận thiết bị và khả năng “đăng xuất khỏi các thiết bị khác” khi sản phẩm hỗ trợ.

Ví dụ header cho **một session cookie mới**:

~~~http
Set-Cookie: __Host-session=<token-moi>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Đây là mẫu minh họa. Khi thực tế dùng cookie bearer và cấu hình đường dẫn/redirect, cần xem chính sách domain, CSRF, cross-site login, reverse proxy và rủi ro XSS. Không phải mọi dịch vụ đều phù hợp với một giá trị `SameSite` cố định.

## 12. Email thông báo và xử lý sự cố sau đổi mật khẩu

Sau khi đổi mật khẩu thành công, nên gửi thông báo đến kênh đã được xác minh theo chính sách:

- Xác nhận rằng mật khẩu đã được thay đổi, thời điểm tương ứng và thông tin thiết bị/hoạt động phù hợp.
- Nêu rõ các phiên cũ đã bị đăng xuất, hay chỉ các phiên trên thiết bị khác — **đúng với hành vi thực tế**.
- Nếu không phải người dùng thực hiện, hướng dẫn thao tác khóa tài khoản/khôi phục an toàn.
- Không đưa mật khẩu mới/cũ, password hash, session cookie, refresh token hoặc thông tin đủ để chiếm quyền tài khoản vào email.

Nếu việc đổi mật khẩu xảy ra do **nghi ngờ xâm nhập**, cân nhắc:

1. Thu hồi tất cả phiên, refresh token và các credential phụ thuộc có nguy cơ.
2. Đánh giá việc thay/revoke API key, app password, token bên thứ ba theo phạm vi đã cấp.
3. Kiểm tra thông tin khôi phục, email/số điện thoại, MFA và thiết bị đã đăng ký có bị thay đổi trái phép hay không.
4. Kiểm tra hành vi bất thường, lịch sử đăng nhập và những thao tác nhạy cảm đã xảy ra.
5. Chặn đăng nhập bằng mật khẩu cũ; người dùng đặt mật khẩu mới khó đoán, không tái sử dụng, được hash bằng password KDF đúng cách.

Email thông báo **không phải cơ chế thu hồi**. Việc thu hồi phải diễn ra ở server; gửi email có thể bất đồng bộ sau khi thay đổi trạng thái bảo mật đã commit.

## 13. Khi có IdP/SSO, OAuth và dịch vụ thứ ba

Trong một kiến trúc có **Identity Provider (IdP)**, việc đổi mật khẩu ở một nơi có thể **không tự thu hồi** session ở mọi ứng dụng liên kết:

| Thành phần | Việc cần xác minh |
| --- | --- |
| **IdP session** | IdP có chính sách thu hồi session khi đổi/reset mật khẩu không? |
| **Ứng dụng OIDC/SAML** | Ứng dụng có session riêng sau khi SSO? Có nhận và thực thi logout/back-channel event không? |
| **Access/refresh tokens OAuth** | Có endpoint revoke và chính sách thu hồi token/grant chưa? |
| **Ứng dụng bên thứ ba đã ủy quyền** | Quyền truy cập của grant có cần thu hồi khi tài khoản bị chiếm không? |
| **Mobile/offline clients** | Cache token ra sao, khi nào phải re-auth và có thể gửi lệnh logout hiệu lực đến đâu? |
| **WebSocket và job nền** | Quyền phát sinh từ phiên cũ có còn được dùng sau sự kiện thu hồi không? |

Không khẳng định “đổi mật khẩu sẽ đăng xuất khỏi mọi ứng dụng” nếu hệ thống không có cơ chế liên kết và kiểm chứng. Thậm chí một dịch vụ có thể dùng **API key độc lập với mật khẩu**, yêu cầu thu hồi bằng quy trình riêng.

Với quyền truy cập nhạy cảm, hãy có **danh mục loại credential** và hợp đồng thu hồi cho từng loại; ghi rõ thành phần chịu trách nhiệm và cửa sổ hiệu lực.

## 14. Kiểm thử thu hồi session cũ

Một bộ thử nghiệm tốt phải tạo nhiều phiên **bằng dữ liệu kiểm thử**, đổi mật khẩu và thử lại từ các phiên cũ qua **đường xác thực thật** (không chỉ xem số dòng trong DB).

| Tình huống thử | Kết quả mong đợi |
| --- | --- |
| Hai thiết bị A, B đăng nhập; A đổi mật khẩu | Theo chính sách đã chọn, B bị từ chối; A cũng bị thu hồi hoặc xoay token mới |
| Dùng lại cookie/session ID cũ sau đổi mật khẩu | Bị từ chối ở mọi API thuộc phạm vi bảo vệ |
| Đăng nhập bằng mật khẩu cũ sau khi đổi | Không được xác minh thành công |
| Đăng nhập bằng mật khẩu mới | Thành công nếu tài khoản và các yếu tố khác hợp lệ |
| Refresh token cũ xin access token mới | Bị từ chối sau thu hồi |
| JWT cũ còn hạn và API có kiểm tra version | Bị từ chối do `auth_version` đã tăng |
| JWT cũ còn hạn, API **không** kiểm tra version | Có thể tiếp tục hợp lệ đến `exp`; phải ghi nhận đây là giới hạn thiết kế |
| Nhiều API node và cache riêng | Từ chối token cũ trong thời gian hiệu lực đã định |
| Hai yêu cầu đổi mật khẩu đồng thời | Không xảy ra ghi đè mật khẩu mới bằng kết quả verify cũ |
| Đăng nhập mật khẩu cũ đồng thời với đổi mật khẩu | Không phát hành phiên mới từ credential đã bị thay |
| Request nhạy cảm bắt đầu trước lúc revoke | Kiểm tra lại quyền trước commit nếu chính sách yêu cầu |
| Tài khoản bị khóa trong lúc xử lý đổi mật khẩu | Không phát hành session mới hoặc mở khóa ngoài ý muốn |
| WebSocket mở trước khi đổi mật khẩu | Bị đóng hoặc bị chặn thao tác cần quyền theo thiết kế |
| Logout all nhưng dữ liệu cache lỗi thời | Hệ thống phát hiện, từ chối có kiểm soát hoặc báo đúng khoảng hiệu lực |
| Quên mật khẩu / reset qua email | Mọi session cũ và refresh token thuộc phạm vi bị thu hồi |
| User chỉ rehash do tăng cost, không đổi mật khẩu | Hành vi thu hồi đúng chính sách; không vô tình đăng xuất hàng loạt |

### Chỉ số vận hành nên theo dõi

- Số session/refresh token bị thu hồi theo **nhóm sự kiện** và tỷ lệ lỗi thu hồi.
- Thời gian từ **commit đổi mật khẩu** đến khi từng API từ chối session cũ.
- Số token lỗi thời bị thử lại, phát hiện refresh replay và hành vi đáng ngờ.
- Độ trễ của bước đổi mật khẩu, gồm password KDF, transaction và session store.
- Tỷ lệ lỗi 401/403 ở các API bảo vệ sau sự kiện thu hồi, không ghi token vào log.
- Độ trễ vô hiệu hóa cache/event ở hệ thống nhiều node và nhiều region.

**Đừng đo độ an toàn chỉ bằng việc frontend chuyển về màn hình đăng nhập.** Attacker có thể gửi request trực tiếp bằng token cũ; phải kiểm tra việc từ chối **ở server**.

## 15. Các lỗi triển khai thường gặp

**“Đã đổi Argon2id hash thì session cũ sẽ sai ngay.”** Sai. Hash dùng để xác minh mật khẩu; session đang tồn tại cần cơ chế thu hồi riêng.

**“Xóa cookie ở trình duyệt hiện tại là đăng xuất mọi thiết bị.”** Sai. Bản sao token ở thiết bị khác vẫn có thể được server chấp nhận.

**“JWT đã có `exp` nên coi như thu hồi ngay.”** Sai. Exp ngắn giới hạn cửa sổ rủi ro, không làm JWT cũ vô hiệu ngay sau đổi mật khẩu.

**“Đặt `auth_version` trong JWT nhưng không kiểm tra ở API là đủ.”** Sai. Claim không tự biết version mới; phải đối chiếu với nguồn trạng thái phù hợp.

**“Chỉ thu hồi access token, không cần refresh token.”** Sai. Refresh token còn hợp lệ có thể xin access token mới.

**“Dùng timestamp đổi mật khẩu là luôn an toàn hơn version.”** Không hẳn. Clock skew và độ phân giải có thể gây lỗi biên; phiên bản tăng nguyên tử thường rõ ràng hơn.

**“Rehash tăng work factor giống như đổi mật khẩu.”** Không chính xác. Rehash cùng mật khẩu không làm bí mật cũ hết hiệu lực; chính sách thu hồi phải phân biệt hai sự kiện.

**“Nếu người dùng đổi mật khẩu từ thiết bị A thì giữ nguyên cookie A cũng được.”** Có nguy cơ session fixation; nếu giữ đăng nhập, nên xoay session ID/token sau xác thực lại theo chính sách.

**“Thu hồi có thể chạy job nền lúc nào cũng được.”** Không phù hợp khi yêu cầu an toàn là thu hồi ngay khi đổi mật khẩu commit. Job có thể trễ/lỗi, tạo cửa sổ rủi ro.

**“Thêm cache giúp auth_version mà không cần invalidation.”** Sai. Cache cũ có thể khiến token bị thu hồi vẫn được chấp nhận trong một khoảng thời gian.

**“Sau khi đổi mật khẩu thành công, mọi WebSocket tự đóng.”** Không mặc nhiên. Cần truyền sự kiện đóng hoặc kiểm tra lại quyền theo thiết kế.

**“Chỉ cần đếm số session revoked trong DB là đã kiểm thử xong.”** Không đủ. Phải thử token cũ với API thật, cả refresh và gateway/cache phân tán.

## 16. Checklist thiết kế thu hồi session khi đổi mật khẩu

- [ ] Xác định rõ sự kiện đổi mật khẩu, reset, nghi ngờ chiếm tài khoản và rehash do tăng cost.
- [ ] Công bố chính sách thu hồi: mọi phiên hay chỉ phiên khác; xử lý phiên hiện tại thế nào.
- [ ] Yêu cầu phiên còn hợp lệ, xác minh mật khẩu hiện tại và MFA/step-up theo mức rủi ro.
- [ ] Dùng HTTPS, rate limit và CSRF protection phù hợp với loại client/cookie.
- [ ] Hash mật khẩu mới bằng Argon2id hoặc KDF được phê duyệt, salt ngẫu nhiên mới và cost được benchmark.
- [ ] Đổi password hash và tăng phiên bản xác thực/thu hồi session trong một quy trình nhất quán.
- [ ] Mọi API bảo vệ đều phải kiểm tra session còn hạn, chưa revoked và `auth_version` đang hợp lệ.
- [ ] Nếu giữ đăng nhập thiết bị hiện tại, xoay session token và gắn version mới, không tái dùng session ID cũ.
- [ ] Vô hiệu hóa refresh token/token family, “Remember me” và credential phụ nếu thuộc phạm vi chính sách.
- [ ] Nếu dùng JWT, xác định rõ cơ chế kiểm tra thu hồi trước `exp` hoặc giới hạn còn hiệu lực và công bố đúng.
- [ ] Chống race khi đăng nhập, đổi mật khẩu, reset và phát hành session bằng version/transaction/compare-and-swap.
- [ ] Đồng bộ cache, gateway, DB replica và các node, xác định SLO phát tán thu hồi.
- [ ] Xử lý các kết nối đã mở, tác vụ dài và thao tác nhạy cảm bắt đầu trước thời điểm thu hồi.
- [ ] Bảo vệ cookie bằng `Secure`, `HttpOnly`, `SameSite` phù hợp; tránh lộ token trong URL/log.
- [ ] Gửi thông báo đổi mật khẩu, có luồng ứng phó khi người dùng không nhận ra hoạt động.
- [ ] Kiểm thử bằng ít nhất hai session và một refresh token cũ; xác nhận server từ chối sau đổi mật khẩu.
- [ ] Ghi nhận metric thu hồi, độ trễ phát tán và lỗi mà không ghi mật khẩu, session token hay token refresh.

## 17. Câu hỏi tự kiểm tra

1. **Đổi mật khẩu thành công có tự thu hồi cookie phiên ở thiết bị khác không?** Không. Password hash thay đổi không tác động trực tiếp đến session store nếu ứng dụng không có cơ chế thu hồi.
2. **Vì sao cần thu hồi refresh token cùng access token?** Vì refresh token còn hợp lệ có thể tạo access token mới sau khi access token cũ hết hạn hoặc bị chặn.
3. **`auth_version` giúp thu hồi hàng loạt như thế nào?** Tăng version ở tài khoản; session/token mang version cũ bị từ chối khi API đối chiếu với trạng thái hiện hành.
4. **Có thể thu hồi JWT tự chứa ngay bằng cách đổi password hash không?** Không. Cần tra cứu trạng thái/denylist/introspection hoặc chấp nhận thời gian hiệu lực còn lại đến `exp`.
5. **Vì sao cần kiểm tra lại credential version lúc phát hành session?** Để một request đăng nhập đã xác minh mật khẩu cũ trước đó không phát hành phiên hợp lệ sau khi mật khẩu bị thay.
6. **Nếu muốn giữ đăng nhập trên thiết bị đang đổi mật khẩu, nên làm gì với token hiện tại?** Thu hồi token cũ và cấp token ngẫu nhiên mới theo phiên bản xác thực mới sau khi đã xác minh lại phù hợp.
7. **Tại sao xóa cookie trên trình duyệt không đủ cho “logout all”?** Server vẫn có thể chấp nhận bản sao token từ thiết bị/attacker khác.
8. **Một session cũ vẫn được cache chấp nhận sau commit là vấn đề gì?** Đây là rủi ro nhất quán/phát tán thu hồi; cần invalidation hoặc kiểm tra nguồn authoritative.
9. **Vì sao rehash tăng cost không giống đổi mật khẩu?** Rehash cùng bí mật không thay mật khẩu thực, nên không tự vô hiệu hóa một mật khẩu đã bị lộ.
10. **Làm sao kiểm chứng thu hồi đã thực sự hiệu lực?** Dùng các token cũ gửi request tới API bảo vệ, thử refresh, nhiều node và trường hợp đồng thời; không chỉ nhìn UI đăng xuất.

**Ghi nhớ:** **Thu hồi session cũ** là bước bảo vệ độc lập nhưng thiết yếu sau **đổi hoặc đặt lại mật khẩu**. Đổi hash bằng Argon2id/bcrypt/scrypt/PBKDF2 khiến mật khẩu cũ không còn xác minh được, nhưng **không làm các session/refresh token đã cấp tự biến mất**. Hãy thu hồi bằng session store và/hoặc `auth_version`, xoay token được giữ lại, xử lý giao dịch và race, đồng bộ cache/JWT, rồi kiểm thử việc từ chối token cũ ngay tại API.
