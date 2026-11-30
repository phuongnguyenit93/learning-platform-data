# Xác minh email và mật khẩu khi đăng ký tài khoản

## 1. Hai việc cần xác minh, không được đánh đồng

Khi người dùng đăng ký một tài khoản mới, hệ thống thường yêu cầu **địa chỉ email** và **mật khẩu**. Đây là hai thành phần có nhiệm vụ hoàn toàn khác nhau:

1. **Xác minh email** (*email verification*): kiểm tra người đăng ký có khả năng truy cập hộp thư của địa chỉ đã khai báo tại thời điểm xác minh hay không.
2. **Kiểm tra và lưu mật khẩu** (*password validation and password hashing*): xác nhận mật khẩu mới đáp ứng chính sách bảo mật, rồi tạo một **password verifier** để xác minh những lần đăng nhập sau mà **không lưu mật khẩu gốc**.

Việc nhấn nút trong email **không chứng minh người dùng biết mật khẩu**. Ngược lại, nhập đúng mật khẩu **không chứng minh họ kiểm soát địa chỉ email**. Hai tín hiệu có thể cùng là điều kiện để kích hoạt tài khoản, nhưng không thay thế nhau.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chủ đề này nằm ở giao điểm giữa lưu mật khẩu an toàn, dùng salt và work factor với Argon2id/bcrypt/scrypt/PBKDF2, và bảo vệ luồng đăng ký–đăng nhập.

> **Nguyên tắc:** Email verification chứng minh **quyền truy cập hộp thư ở một thời điểm**, không phải xác minh danh tính pháp lý hay thay thế mật khẩu/MFA. Mật khẩu phải được **băm bằng password KDF chuyên dụng** trước khi lưu. Một tài khoản chỉ được cấp quyền đăng nhập theo **chính sách kích hoạt rõ ràng**, không phải vì đã gửi được email.

## 2. Vì sao cần xác minh email?

Địa chỉ email thường đóng vai trò:

- Kênh liên lạc và thông báo về tài khoản.
- Định danh để người dùng đăng nhập, nếu sản phẩm chọn email làm username.
- Kênh nhận thông báo bảo mật, xác nhận thay đổi và hỗ trợ khôi phục tài khoản.
- Một tín hiệu giúp giảm tài khoản đăng ký bằng địa chỉ không thuộc quyền kiểm soát của người đăng ký.

Nếu **không xác minh**, một người có thể nhập email thuộc về người khác. Hệ thống có thể gửi thông tin cá nhân hoặc thông báo nhạy cảm sai đối tượng, khóa quyền sử dụng email của chủ thật, hoặc tạo điều kiện lạm dụng quy trình đặt lại mật khẩu.

Tuy nhiên, xác minh email có giới hạn:

| Email verification có thể hỗ trợ | Email verification **không** chứng minh |
| --- | --- |
| Người thao tác nhận/đọc được thư hoặc mã xác minh tại thời điểm đó | Người đó là chủ sở hữu hợp pháp của danh tính ngoài đời |
| Địa chỉ có thể nhận thư trong điều kiện hiện tại | Hộp thư luôn an toàn hoặc sẽ không bị chiếm quyền về sau |
| Địa chỉ đã được liên kết với một quy trình đăng ký cụ thể | Người dùng đã vượt qua xác thực mật khẩu, MFA hoặc yêu cầu định danh riêng |
| Hạn chế việc kích hoạt tài khoản bằng email chưa chứng minh quyền truy cập | Chống toàn bộ email dùng một lần, email chuyển tiếp, bot và spam |

**Không coi email là kênh xác thực có độ mạnh tương đương MFA chống phishing**. Quyền truy cập hộp thư có thể bị đánh cắp, được chia sẻ hoặc bị chuyển tiếp. Các giao dịch nhạy cảm có thể cần kiểm tra bổ sung.

## 3. Luồng đăng ký an toàn từ đầu đến cuối

Một cách thiết kế phổ biến là tạo tài khoản ở trạng thái **chờ xác minh**, rồi kích hoạt sau khi dùng token hợp lệ.

~~~mermaid
flowchart TD
    A["Người dùng nhập email và mật khẩu qua HTTPS"] --> B["Giới hạn tốc độ, kiểm tra input và chính sách mật khẩu"]
    B --> C["Argon2id + salt ngẫu nhiên + cost hiện hành"]
    C --> D["Lưu password hash; trạng thái PENDING_EMAIL"]
    D --> E["Sinh token ngẫu nhiên, lưu digest + hạn dùng"]
    E --> F["Gửi liên kết/mã đến email đã khai báo"]
    F --> G["Người nhận mở trang xác minh"]
    G --> H["Xác nhận có chủ đích; kiểm tra token còn hạn/chưa dùng"]
    H --> I{"Token hợp lệ và gắn đúng email/phiên bản?"}
    I -->|"Không"| J["Thông báo phù hợp; cho phép yêu cầu gửi lại"]
    I -->|"Có"| K["Tiêu thụ token nguyên tử; đặt email_verified=true"]
    K --> L["Đủ điều kiện kích hoạt theo chính sách"]
    L --> M["Lần đăng nhập sau vẫn phải xác minh mật khẩu và MFA nếu có"]
~~~

Trạng thái có thể tổ chức như sau:

| Trạng thái | Ý nghĩa | Quyền cấp |
| --- | --- | --- |
| `PENDING_EMAIL` | Đã ghi nhận thông tin đăng ký và password hash; chưa kiểm soát được hộp thư | Chưa cấp phiên đăng nhập đầy đủ hoặc chức năng nhạy cảm |
| `ACTIVE` | Email đã được xác minh, các điều kiện kích hoạt khác đều đạt | Có thể đăng nhập **sau khi** xác thực mật khẩu và các yếu tố cần thiết |
| `DISABLED` / `SUSPENDED` | Tài khoản bị vô hiệu hóa/tạm ngưng | Không cấp phiên chỉ vì email đã xác minh |
| `RESET_REQUIRED` | Credential phải được đặt lại theo chính sách/sự cố | Yêu cầu quy trình đặt lại an toàn, không dùng mật khẩu cũ để cấp phiên |

Mô hình trạng thái không phải chuẩn cố định. Điều quan trọng là **không dùng riêng cờ `email_verified=true` để bỏ qua tình trạng khóa tài khoản, mật khẩu hoặc MFA**.

### Ba thời điểm quan trọng

1. **Ngay khi đăng ký:** kiểm tra mật khẩu, tạo password hash và tạo thử thách email; không gửi mật khẩu qua email.
2. **Khi xác minh email:** xác nhận token, hạn dùng, trạng thái và địa chỉ/phiên bản đích; tiêu thụ token một lần.
3. **Khi đăng nhập:** kiểm tra tài khoản được phép hoạt động, dùng API `verify()` của password KDF và tiếp tục MFA/quản lý phiên. Xác minh email từ trước không đồng nghĩa đã đăng nhập.

## 4. Kiểm tra mật khẩu mới trước khi lưu

Đầu vào mật khẩu mới cần một **chính sách dựa trên khả năng chống đoán thực tế**, không chỉ yêu cầu nhiều ký tự đặc biệt.

Các nguyên tắc cần cân nhắc:

- Cho phép **mật khẩu/passphrase dài**, dùng password manager và dán mật khẩu; tránh giới hạn tối đa quá thấp nếu không có lý do kỹ thuật.
- Có ngưỡng độ dài tối thiểu theo chính sách và mức rủi ro của ứng dụng; nếu tổ chức chịu tiêu chuẩn cụ thể, phải đối chiếu hướng dẫn hiện hành.
- Chặn các mật khẩu **phổ biến, đã bị lộ hoặc dễ đoán** qua danh sách kiểm tra phù hợp; không gửi plaintext mật khẩu tới dịch vụ ngoài một cách tùy tiện.
- Không tự động cắt mật khẩu, đặc biệt khi có Unicode nhiều byte.
- Kiểm tra kích thước byte đầu vào để tránh yêu cầu quá lớn gây áp lực RAM/CPU; quy tắc này phải phù hợp với trải nghiệm passphrase.
- Nếu ứng dụng áp dụng Unicode normalization, phải cố định quy tắc từ lúc tạo đến lúc xác minh; thay đổi về sau cần kế hoạch tương thích.
- Không dùng câu hỏi bảo mật yếu, hint hay mã hóa có thể giải ngược thay cho việc lưu password hash.

### Nhập lại mật khẩu có phải xác minh mật khẩu không?

Một ô `confirm_password` chỉ giúp giảm **lỗi gõ** nếu người dùng nhập lại mật khẩu; nó không chứng minh mật khẩu có độ mạnh cao hay đã được lưu an toàn. Hai ô nhập không nên được lưu vào DB hoặc log. Trình quản lý mật khẩu có thể tự điền cả hai, nên xác minh lại bằng trường nhập đôi không thể thay cho chính sách bảo mật.

### Khi mật khẩu và email được nhập cùng lúc

Ứng dụng không nên ghi password plaintext vào bảng `pending_registrations` để “đợi email xác minh rồi băm sau”. Hash ngay ở đường đăng ký bằng thư viện chuyên dụng, sau đó chỉ lưu **verifier đã băm**. Nếu quy trình đăng ký bị bỏ dở, bản ghi chờ có thể được dọn theo chính sách lưu giữ mà không cần biết mật khẩu gốc.

## 5. Tại sao dùng Argon2id thay vì SHA-256(password)?

Nếu attacker lấy được bản sao database, họ có thể thử đoán mật khẩu **ngoại tuyến** trên password hash. Một lần tính SHA-256 quá nhanh để chống lượng lớn phép thử này.

**Argon2id** là lựa chọn thường được ưu tiên cho hệ thống mới nếu có thư viện đáng tin cậy; nó cho phép điều chỉnh:

| Tham số | Ý nghĩa |
| --- | --- |
| `m` / memory cost | Dung lượng bộ nhớ cần cho một phép thử |
| `t` / time cost | Số lượt xử lý vùng nhớ |
| `p` / parallelism | Mức song song/lanes của thuật toán |
| Salt | Giá trị ngẫu nhiên riêng cho từng password hash, **không phải bí mật** |

Các lựa chọn khác:

| Thuật toán | Khi nào có thể phù hợp? | Điều cần lưu ý |
| --- | --- | --- |
| **Argon2id** | Hệ thống mới, có thư viện và ngân sách bộ nhớ phù hợp | Benchmark RAM và số phép xác minh đồng thời |
| **scrypt** | Nền tảng hỗ trợ scrypt tốt hoặc cần tương thích hệ thống cũ | Tham số `N/r/p` và áp lực bộ nhớ |
| **bcrypt** | Hệ thống đang dùng bcrypt đúng cách | Cost theo lũy thừa 2; nhiều triển khai có giới hạn khoảng **72 byte** mật khẩu |
| **PBKDF2** | Yêu cầu tương thích hoặc tiêu chuẩn cụ thể | Số vòng lặp/PRF phải theo chính sách được cập nhật; ít memory-hard hơn Argon2id |

**Không so sánh trực tiếp** `bcrypt cost=12` với `Argon2id t=3`. Các con số khác đơn vị. Khi chọn cấu hình, benchmark cả độ trễ đăng ký, đăng nhập sai/đúng, CPU/RAM và tải đồng thời.

~~~text
Mật khẩu người dùng (chỉ ở request đang xử lý)
          + salt ngẫu nhiên mới
          + cấu hình Argon2id m/t/p
                         |
                         v
                PasswordHasher.hash()
                         |
                         v
            PHC string: thuật toán + cost
                      + salt + verifier
                         |
                         v
                      Database
~~~

**Salt không phải token email**. Salt có thể được lưu ngay trong chuỗi password hash; token xác minh email là **bí mật tạm thời** dùng để chứng minh người nhận có thể truy cập hộp thư.

## 6. Token xác minh email phải có tính chất nào?

Một liên kết xác minh thường chứa **token bearer**: ai nắm được token hợp lệ có thể yêu cầu hoàn tất thao tác tương ứng. Vì vậy, việc tạo, lưu, chuyển và tiêu thụ token cần được thiết kế chặt chẽ.

| Thuộc tính | Mục đích | Ví dụ giải pháp |
| --- | --- | --- |
| **Không thể đoán** | Ngăn tìm token bằng cách thử nhiều giá trị | Sinh bằng CSPRNG, ví dụ `secrets.token_urlsafe(32)` trong Python |
| **Giới hạn thời gian** | Hạn chế thời gian lộ token có thể bị lạm dụng | Lưu `expires_at` do server kiểm tra; TTL được chọn theo chính sách |
| **Dùng một lần** | Ngăn sử dụng lại sau khi xác minh | Trường `consumed_at` và cập nhật nguyên tử |
| **Ràng buộc ngữ cảnh** | Không dùng token của tài khoản/email khác | Gắn `account_id`, email/version và loại mục đích |
| **Lưu an toàn** | Nếu DB bị lộ, không để lộ luôn link xác minh còn hạn | Lưu **digest của token ngẫu nhiên**, không lưu token gốc |
| **Có thể hủy** | Cho phép gửi lại hoặc thay email mà không chấp nhận link cũ | Xóa/đổi token hoặc tăng phiên bản email/challenge |
| **Không lộ qua telemetry** | Giảm rủi ro token bị lấy từ log, analytics, history | Cấu hình URL/log/referrer, hạn chế script bên thứ ba |
| **Giới hạn gửi và thử token** | Chống spam email, dò mã và quá tải | Rate limit theo nhiều tín hiệu, hạn mức gửi lại |

Ví dụ `secrets.token_urlsafe(32)` sinh từ **32 byte ngẫu nhiên**, tương đương 256 bit entropy trước mã hóa; kết quả thường dài khoảng **43 ký tự URL-safe**. Độ dài chuỗi hiển thị không phải số bit entropy; thuật toán sinh mới quyết định khả năng đoán.

### Vì sao SHA-256 dùng cho token ngẫu nhiên lại khác SHA-256 dùng cho mật khẩu?

Mật khẩu do con người chọn thường có entropy thấp nên `SHA256(password)` có thể bị kiểm tra bằng nhiều ứng viên phổ biến rất nhanh. Token **256 bit ngẫu nhiên từ CSPRNG** lại không có cấu trúc từ điển và rất khó đoán độc lập. Lưu `SHA256(token)` trong DB là một phương án khả thi cho loại token đủ entropy này.

Không áp dụng suy luận ấy cho **mã OTP sáu chữ số**: chỉ có khoảng một triệu giá trị, vì thế hash nhanh không tự ngăn dò mã. Mã ngắn phải được ràng buộc với challenge, giới hạn số lần thử thật nghiêm ngặt, có TTL, cơ chế hủy và các bảo vệ khác.

**Không dùng mật khẩu của người dùng làm token email** hoặc nhúng password hash vào liên kết xác minh. Password hash là credential verifier, không phải chuỗi bearer dùng một lần.

## 7. Gửi email, liên kết xác minh và rủi ro bị lộ

Thành phần gửi mail nên tạo thông điệp có thông tin rõ ràng:

- Địa chỉ và tên sản phẩm dễ nhận diện; link trỏ đúng domain HTTPS của ứng dụng.
- Mục đích: “Xác minh địa chỉ email để hoàn tất đăng ký”.
- Hạn dùng của liên kết và hướng dẫn bỏ qua nếu người nhận không đăng ký.
- Kênh hỗ trợ/đường truy cập thủ công ứng dụng mà không phải gửi mật khẩu qua email.
- Không chứa mật khẩu, password hash, cookie đăng nhập hoặc thông tin bí mật khác.

Ví dụ dạng liên kết **minh họa**, không phải giá trị thật:

~~~text
https://accounts.example.test/verify-email?account=123&token=<random-token>
~~~

Token trong URL có thể lộ qua **access log, lịch sử trình duyệt, screenshot, telemetry, công cụ phân tích hoặc referrer** nếu không quản lý phù hợp. Một số hệ thống chọn một trang đích chỉ nhận token để chuyển thành **POST xác minh có chủ đích**; có hệ thống dùng mã nhập tay. Lựa chọn phải được xem xét theo UX, khả năng gửi thư và mô hình đe dọa.

Các biện pháp thực tế:

1. Bắt buộc **HTTPS** và chỉ dùng domain do ứng dụng kiểm soát; không tạo redirect tùy ý tới URL do người dùng cung cấp.
2. Không ghi token raw trong access log, error log, analytics hoặc APM; cấu hình loại bỏ query nhạy cảm.
3. Trên trang xác minh, cân nhắc `Referrer-Policy: no-referrer` và `Cache-Control: no-store`; hạn chế script/resource từ bên thứ ba có thể thấy URL.
4. Token phải **hết hạn**, **dùng một lần** và có thể hủy khi thay email hoặc yêu cầu gửi lại.
5. Không dùng liên kết xác minh làm bằng chứng để tự động **đặt lại mật khẩu** hay cấp phiên đầy đủ nếu chính sách còn yêu cầu mật khẩu/MFA.

### Trình quét liên kết trong email

Một số hệ thống email bảo mật **mở trước URL** để quét an toàn. Nếu server kích hoạt tài khoản **ngay trong HTTP GET**, token có thể bị tiêu thụ **trước khi người dùng chủ động xác minh**.

Thiết kế chắc chắn hơn là **GET chỉ hiển thị trang xác nhận**, còn hành động thay đổi trạng thái thực hiện bằng **POST rõ ràng** sau sự kiện người dùng. GET vẫn cần tránh ghi log token; POST cũng cần chống lạm dụng/CSRF phù hợp kiểu xác thực của luồng. Nếu dùng mã nhập tay, hãy ràng buộc với challenge và giới hạn lần thử.

## 8. Thực hành Python: lưu password hash và token xác minh riêng biệt

Ví dụ sau dùng **argon2-cffi** cho mật khẩu, `secrets` cho token email, `hashlib.sha256` cho **token ngẫu nhiên** và SQLite trong bộ nhớ để minh họa tính nguyên tử. Không có SMTP thật; tầng tích hợp của ứng dụng sẽ gửi token chỉ đến hộp thư đã khai báo.

**Đây là ví dụ giảng dạy**, chưa có đủ chính sách kiểm tra mật khẩu phổ biến/bị lộ, chuẩn hóa email, rate limit, thực thi MFA, giới hạn tải, email worker, quản lý transaction nhiều node và xử lý lỗi sản xuất. Các tham số Argon2id chỉ là cấu hình minh họa cần benchmark.

~~~python
# Cài đặt: python -m pip install argon2-cffi
import hashlib
import hmac
import secrets
import sqlite3
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB; cần benchmark trên hạ tầng thật.
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

db = sqlite3.connect(":memory:", isolation_level=None)
db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")
db.executescript("""
CREATE TABLE accounts (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    email_verified INTEGER NOT NULL DEFAULT 0,
    email_version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE verification_tokens (
    account_id INTEGER PRIMARY KEY REFERENCES accounts(id),
    token_digest BLOB NOT NULL,
    email_version INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    consumed_at INTEGER
);
""")


def create_pending_account(
    email: str, password: str, now: int
) -> tuple[int, str]:
    # Production: cần kiểm tra email hợp lệ, độ dài password,
    # danh sách mật khẩu yếu, rate limit và quy tắc Unicode.
    password_hash = hasher.hash(password)
    raw_token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw_token.encode("ascii")).digest()

    db.execute("BEGIN IMMEDIATE")
    try:
        cursor = db.execute(
            "INSERT INTO accounts(email, password_hash) VALUES (?, ?)",
            (email, password_hash),
        )
        account_id = cursor.lastrowid
        db.execute(
            """INSERT INTO verification_tokens(
                 account_id, token_digest, email_version, expires_at)
               VALUES (?, ?, ?, ?)""",
            (account_id, digest, 1, now + 20 * 60),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    # Chỉ trả token cho TẦNG GỬI EMAIL phía server.
    # Tuyệt đối không trả raw_token trong response API/log.
    return account_id, raw_token


def confirm_email(account_id: int, token: str, now: int) -> bool:
    if not isinstance(token, str) or not (1 <= len(token) <= 128):
        return False
    if not token.isascii():
        return False
    digest = hashlib.sha256(token.encode("ascii")).digest()

    db.execute("BEGIN IMMEDIATE")
    try:
        row = db.execute(
            """SELECT t.token_digest, t.expires_at, t.consumed_at,
                      t.email_version AS token_version,
                      a.email_version AS account_version,
                      a.email_verified
               FROM verification_tokens t
               JOIN accounts a ON a.id = t.account_id
               WHERE t.account_id = ?""",
            (account_id,),
        ).fetchone()

        valid = (
            row is not None
            and row["consumed_at"] is None
            and row["expires_at"] > now
            and row["email_verified"] == 0
            and row["token_version"] == row["account_version"]
            and hmac.compare_digest(row["token_digest"], digest)
        )
        if not valid:
            db.rollback()
            return False

        used = db.execute(
            """UPDATE verification_tokens SET consumed_at = ?
               WHERE account_id = ? AND consumed_at IS NULL
                 AND expires_at > ? AND token_digest = ?
                 AND email_version = ?""",
            (now, account_id, now, digest, row["account_version"]),
        )
        activated = db.execute(
            """UPDATE accounts SET email_verified = 1
               WHERE id = ? AND email_verified = 0
                 AND email_version = ?""",
            (account_id, row["account_version"]),
        )
        if used.rowcount != 1 or activated.rowcount != 1:
            db.rollback()
            return False

        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


now = int(time.time())
account_id, email_token = create_pending_account(
    "learner@example.test",
    "passphrase-demo-khong-dung-lam-mat-khau-that",
    now,
)

# Chỉ trong ví dụ: giả lập người dùng đã nhận token qua email.
assert confirm_email(account_id, email_token, now + 60)
assert not confirm_email(account_id, email_token, now + 61)  # Replay.

stored = db.execute(
    "SELECT password_hash FROM accounts WHERE id = ?",
    (account_id,),
).fetchone()["password_hash"]
assert hasher.verify(
    stored, "passphrase-demo-khong-dung-lam-mat-khau-that"
)
db.close()
~~~

### Tại sao phần mật khẩu và phần token dùng cách xử lý khác nhau?

- **Mật khẩu:** `hasher.hash(password)` tạo verifier Argon2id có salt và cost; khi đăng nhập gọi `hasher.verify()`, không dùng SHA-256 trực tiếp.
- **Token email:** sinh từ CSPRNG với entropy cao, chỉ lưu `SHA256(token)` vì token không có tính dễ đoán như mật khẩu người dùng.
- **Khác vòng đời:** password hash tồn tại đến khi đổi/reset; token xác minh tồn tại ngắn, gắn với account/email version và được tiêu thụ một lần.
- **Không trao đổi vai trò:** không dùng token email làm mật khẩu hay dùng password hash làm link xác minh.

Trong ví dụ, `account_id` và `token` được truyền cùng nhau, bản ghi gắn với một `email_version`. Trong môi trường thật, phải **tăng phiên bản và thu hồi token cũ** khi thay địa chỉ email. Nếu gửi lại email, nên phát token mới và hủy hoặc thay thế challenge cũ theo chính sách.

## 9. Đảm bảo token chỉ có thể dùng một lần

Nếu hai request xác minh đến gần như đồng thời, thiết kế “đọc xem token chưa dùng, rồi update sau” mà không có giao dịch/điều kiện có thể cho cả hai cùng chấp nhận.

~~~text
Request A                          Request B
---------                          ---------
Đọc token: chưa dùng               Đọc token: chưa dùng
Chấp nhận                          Chấp nhận
Cập nhật đã dùng                   Cập nhật đã dùng
~~~

Vì thế, server cần một **thao tác nguyên tử** có điều kiện như:

~~~sql
UPDATE verification_tokens
SET consumed_at = :now
WHERE account_id = :account_id
  AND token_digest = :expected_digest
  AND consumed_at IS NULL
  AND expires_at > :now
  AND email_version = :expected_email_version;
~~~

Ứng dụng chỉ coi xác minh thành công nếu **đúng một dòng** được cập nhật và bản ghi tài khoản tương ứng vẫn ở phiên bản/trạng thái hợp lệ. Nên gộp việc **tiêu thụ token** và **thay trạng thái email** trong cùng transaction để tránh trường hợp token đã dùng nhưng tài khoản vẫn chờ kích hoạt, hoặc ngược lại.

Với SQLite, ví dụ ở trên dùng `BEGIN IMMEDIATE` để tuần tự hóa giao dịch ghi trong phạm vi kết nối demo; hệ thống production phải dùng primitive giao dịch/locking phù hợp với DB thật. Không dựa vào cơ chế khóa trong một process nếu dịch vụ có nhiều instance.

### Nếu người dùng bấm lại liên kết?

Có thể hiển thị thông báo thân thiện kiểu “Liên kết đã được sử dụng hoặc hết hạn; vui lòng đăng nhập hoặc yêu cầu gửi lại nếu cần”. **Không cần chấp nhận lại token** để thể hiện thao tác “idempotent”. Phân biệt **phản hồi giao diện ổn định** với việc token thực sự được cấp quyền sử dụng lần thứ hai.

## 10. Gửi lại email, đổi email và chống enumeration

Đăng ký thường có các trường hợp biên:

| Tình huống | Cách xử lý gợi ý |
| --- | --- |
| Email đã đăng ký và đang hoạt động | Phản hồi không làm lộ tình trạng tài khoản cho người lạ; không ghi đè mật khẩu hoặc tạo đăng ký mới |
| Email đang chờ xác minh | Áp dụng chính sách gửi lại; gửi thông báo qua kênh đã kiểm soát, không tiết lộ raw token trong API |
| Người dùng đổi email trước khi xác minh | Tăng `email_version`, thu hồi token cũ, tạo challenge gắn email mới |
| Token hết hạn | Không kích hoạt; cung cấp đường yêu cầu gửi lại được giới hạn tốc độ |
| Email bị đánh cắp hoặc token lộ | Thu hồi challenge, đánh giá sự cố và yêu cầu xác minh bổ sung khi cần |
| Nhiều request gửi lại cùng lúc | Tạo/thay token trong giao dịch, đặt hạn mức để không gửi thư hàng loạt |
| Đăng ký bị bỏ dở | Dọn bản ghi PENDING và token theo chính sách; không giữ dữ liệu không cần thiết vô hạn |
| Người đăng ký cố dùng email của người khác | Không kích hoạt nếu chưa có token hợp lệ; tránh để pending record chặn chủ thật vĩnh viễn |

### Account enumeration qua thông báo và timing

Nếu API trả “Email chưa từng tồn tại” hoặc “Email đã được đăng ký” khác nhau, kẻ khác có thể liệt kê tài khoản. Sử dụng thông điệp có cân nhắc như:

> Nếu địa chỉ có thể dùng cho quy trình này, chúng tôi sẽ gửi email hướng dẫn.

Tuy vậy, **thông báo chung không tự giải quyết timing enumeration**: tra cứu, gọi password KDF, gửi mail, trạng thái cache và các nhánh khác có thể tốn thời gian khác nhau. Đánh giá cả status code, response body, cookie, redirect và thời gian. Các biện pháp như dummy hash phù hợp, rate limiting trước KDF và hàng đợi gửi email giúp giảm một số khác biệt nhưng phải tính chi phí DoS.

Không trả kết quả quá chi tiết về sự tồn tại của tài khoản trong luồng công khai trừ khi sản phẩm đã xác định được mô hình đe dọa và quyền truy cập phù hợp.

## 11. Không để email verification vô tình thành đăng nhập

Một liên kết email có thể mang ý nghĩa “người mở link kiểm soát inbox”, nhưng **không mặc nhiên là một phiên đăng nhập đã qua kiểm tra mật khẩu**.

Khi email được xác minh, server nên:

1. Xác nhận token đúng mục đích `verify-email`, đúng account và phiên bản email.
2. Tiêu thụ token, cập nhật trạng thái email trong transaction.
3. Không tự bỏ qua mật khẩu, MFA, điều kiện tài khoản hoặc chính sách chống gian lận khi cấp phiên.
4. Nếu sản phẩm chọn **tự đăng nhập sau khi hoàn tất đăng ký**, phải định nghĩa chính xác **các yếu tố đã được kiểm tra**, mức đảm bảo, ràng buộc phiên đăng ký và biện pháp chống session fixation. Không coi việc mở email là bằng chứng tương đương đăng nhập mật khẩu một cách vô điều kiện.

Trong các hệ thống yêu cầu xác minh email trước khi dùng dịch vụ, đường đăng nhập thường là:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Ứng dụng
    participant D as Database
    participant K as Password KDF
    U->>A: Đăng ký email + mật khẩu qua TLS
    A->>K: Hash mật khẩu bằng Argon2id với salt mới
    K-->>A: Verifier có cost/metadata
    A->>D: Lưu PENDING_EMAIL + verifier + challenge
    A-->>U: Thông báo kiểm tra email
    U->>A: Xác nhận link/mã email
    A->>D: Kiểm tra, tiêu thụ token; đánh dấu verified
    D-->>A: Xác minh email thành công
    U->>A: Đăng nhập bằng mật khẩu
    A->>D: Lấy trạng thái + verifier
    A->>K: verify(mật khẩu, verifier đã lưu)
    K-->>A: Khớp / không khớp
    A->>A: MFA và chính sách cấp phiên
    A-->>U: Session nếu đủ điều kiện
~~~

**Đặc biệt với reset password**, không được tái sử dụng token email verification làm token reset hoặc ngược lại. Mỗi token phải có **mục đích, TTL, phạm vi và quy trình tiêu thụ riêng**.

## 12. Chi phí tài nguyên và nguy cơ lạm dụng luồng đăng ký

Lưu password bằng KDF là một công việc **có chủ đích tốn CPU/RAM**. Một bot có thể gửi rất nhiều request đăng ký với email giả để ép server tạo Argon2id hash và gửi email, gây quá tải.

| Lớp bảo vệ | Vì sao cần? |
| --- | --- |
| **Rate limit trước KDF** | Tránh trả chi phí băm mật khẩu cho số lượng request không giới hạn |
| **Kiểm tra kích thước và định dạng** | Loại request sai quá lớn trước khi chạy KDF tốn tài nguyên |
| **Giới hạn đồng thời KDF** | Bảo vệ RAM/CPU mỗi instance; đặc biệt quan trọng với Argon2id và scrypt |
| **Hạn mức tạo/gửi token email** | Chống spam, mailbox bombing và dùng hạ tầng mail làm công cụ lạm dụng |
| **Queue email có giới hạn** | Gửi email bất đồng bộ nhưng phải kiểm soát retry, idempotency và tình trạng không gửi được |
| **TTL và cleanup** | Dọn tài khoản chờ và challenge không dùng; hạn chế tích tụ dữ liệu |
| **Phòng ngừa bot thích hợp** | Có thể sử dụng thêm tín hiệu rủi ro, CAPTCHA khi cần nhưng không dựa vào nó như biện pháp duy nhất |
| **MFA và quản lý phiên** | Bảo vệ đăng nhập về sau; không thay thế password KDF |

### Ví dụ ngân sách bộ nhớ

Nếu một cấu hình Argon2id dùng **64 MiB cho mỗi phép tính**, có **25 request tạo hash đồng thời**, thì phần bộ nhớ KDF danh nghĩa vào khoảng:

\[
25 \times 64\ \text{MiB} = 1600\ \text{MiB}.
\]

Con số này **chưa tính** runtime, worker, hàng đợi, DB driver và overhead. Khi dùng nhiều instance/container, cần kiểm soát tổng tải; không chọn work factor chỉ từ kết quả benchmark một request trên laptop.

Đồng thời, nếu email phải được gửi qua hàng đợi, **không được đưa mật khẩu plaintext vào job** để “hash sau”. Hash mật khẩu ở luồng đăng ký có kiểm soát, chỉ gửi task chứa account/challenge ID và metadata cần cho mailer; lưu bí mật xác minh email theo mô hình bảo vệ phù hợp. Không ghi token raw vào log job.

## 13. Kiểm thử các trường hợp biên

Nên kiểm tra bằng tài khoản và email thử do nhóm phát triển kiểm soát; không dùng hộp thư người thật hoặc mật khẩu thật trong automation.

| Trường hợp thử | Kết quả mong đợi |
| --- | --- |
| Đăng ký mật khẩu hợp lệ | Chỉ lưu password verifier KDF có salt/cost; trạng thái chờ email |
| Đăng ký mật khẩu quá yếu/bị lộ | Từ chối theo chính sách, không tạo tài khoản kích hoạt |
| Hai tài khoản vô tình dùng cùng mật khẩu | Salt khác nhau khiến hash thường khác nhau |
| Email chưa xác minh, cố đăng nhập | Không cấp phiên đầy đủ nếu chính sách yêu cầu email verified |
| Token xác minh hợp lệ, còn hạn | Tiêu thụ một lần, đánh dấu đúng email được xác minh |
| Token đã dùng gửi lại | Không kích hoạt lần nữa hoặc cấp quyền khác |
| Token hết hạn hoặc token bị sửa | Không kích hoạt; phản hồi phù hợp, có đường gửi lại |
| Token của account A dùng cho account B | Bị từ chối vì token/challenge gắn account và email version |
| Thay email sau khi phát token | Token cho email cũ bị thu hồi hoặc không còn khớp version |
| Mở liên kết bằng email security scanner | GET không tự tiêu thụ token nếu dùng mô hình xác nhận qua POST |
| Hai request xác minh đồng thời | Chỉ một request có thể tiêu thụ token thành công |
| Email trùng bản ghi đang ACTIVE | Không ghi đè password hash; tránh lộ account enumeration |
| Bot gửi nhiều đăng ký | Rate limit trước KDF, giới hạn đồng thời và gửi mail |
| Hệ thống mail tạm lỗi | Challenge còn trong trạng thái quản lý được; retry/đổi token có kiểm soát |
| Bảo mật link | Không lộ token qua access log, analytics, referrer hoặc redirect |
| Thử đăng nhập sau khi xác minh | Vẫn cần mật khẩu khớp, trạng thái tài khoản và MFA nếu có |

### Kiểm thử nâng cấp hash

Khi đổi cấu hình Argon2id hoặc chuyển từ bcrypt/scrypt/PBKDF2, phải xác minh bản ghi theo **thuật toán và cost đã lưu**, rồi chỉ tạo hash mới **sau khi người dùng nhập đúng mật khẩu**. Đăng ký mới luôn dùng chính sách hiện hành. Không băm chuỗi hash cũ rồi coi như đã có verifier cho cùng mật khẩu.

Nếu mật khẩu đã bị lộ, chỉ rehash cùng mật khẩu **không làm bí mật đó hết hiệu lực**; phải đổi/đặt lại mật khẩu, đánh giá phiên có nguy cơ và theo dõi sự cố.

## 14. Các lỗi thường gặp trong triển khai

**“Đã gửi email xác minh tức là địa chỉ đã verified.”** Sai. Gửi thành công chỉ cho biết hạ tầng mail đã nhận lệnh, không chứng minh người đăng ký mở và xác minh hộp thư.

**“Ai bấm link email thì không cần mật khẩu nữa.”** Không đúng nếu ứng dụng vẫn yêu cầu xác thực bằng mật khẩu; quyền truy cập inbox là một tín hiệu khác, không thay thế chính sách cấp phiên.

**“Để đăng ký nhanh, lưu plaintext password rồi băm khi xác minh email.”** Nguy hiểm. Nếu dữ liệu pending bị lộ, mật khẩu gốc có thể bị đánh cắp. Hash trước khi lưu.

**“SHA-256 của mật khẩu đủ vì SHA-256 có 256 bit.”** Sai. SHA-256 quá nhanh đối với mật khẩu do con người chọn. Dùng password KDF chuyên dụng với salt và cost.

**“SHA-256 của token email chắc cũng sai như SHA-256 của password.”** Không hẳn. Với token đủ entropy sinh ngẫu nhiên, lưu digest SHA-256 là thiết kế khả thi; OTP ngắn là trường hợp khác và cần giới hạn số lần thử nghiêm ngặt.

**“Token hết hạn nhưng vẫn có thể dùng nếu người dùng bấm từ email thật.”** Sai. Quy tắc TTL và dùng một lần phải được server thực thi, không phụ thuộc việc thư trông hợp lệ.

**“Dùng HTTP GET thay đổi trạng thái luôn thuận tiện nhất.”** Rủi ro. Trình quét liên kết có thể mở URL, khiến token được tiêu thụ trước người dùng; nên cân nhắc xác nhận có chủ đích qua POST.

**“Có token ngẫu nhiên là không cần giới hạn tốc độ.”** Sai. Dù token khó đoán, endpoint gửi lại email và tạo hash mật khẩu vẫn có thể bị spam/DoS; mã ngắn còn phải chống brute-force.

**“Có thể dùng chung một token cho verify email, đổi email và reset password.”** Không nên. Mỗi hành động cần ngữ cảnh, phạm vi và điều kiện riêng, tránh nâng quyền ngoài ý muốn.

**“Cập nhật tài khoản và tiêu thụ token là hai thao tác độc lập.”** Nguy hiểm nếu một thao tác thành công và thao tác kia thất bại. Dùng transaction và điều kiện trạng thái phù hợp.

**“Email đã verified là không cần kiểm tra account state hoặc MFA nữa.”** Sai. Trạng thái email chỉ là một trong các điều kiện cho phép dùng tài khoản.

**“Mọi địa chỉ email đều có thể chuẩn hóa bằng cách lowercase toàn bộ mà không suy xét.”** Cần thận trọng. Domain không phân biệt hoa/thường, nhưng quy tắc local-part có khác biệt theo nhà cung cấp. Cần một chính sách canonicalization rõ ràng, nhất quán và kiểm thử trùng lặp; không tự áp các quy tắc dấu chấm/dấu cộng của một nhà cung cấp cho mọi domain.

## 15. Checklist triển khai đăng ký

- [ ] Ghi rõ sự khác biệt giữa chứng minh quyền truy cập email và xác minh mật khẩu.
- [ ] Sử dụng HTTPS; xác minh domain, canonicalization và unique constraint cho email theo chính sách được thiết kế.
- [ ] Kiểm tra mật khẩu mới theo độ dài, danh sách mật khẩu yếu/bị lộ và giới hạn tài nguyên.
- [ ] Tạo password hash ngay khi đăng ký bằng Argon2id hoặc KDF được phê duyệt, salt riêng và cost được benchmark.
- [ ] Không lưu plaintext/password confirmation, không gửi password hoặc password hash qua email.
- [ ] Tạo challenge email bằng CSPRNG, gắn account, email/version, purpose, TTL và trạng thái dùng một lần.
- [ ] Với token entropy cao, lưu digest token thay cho raw token; không tái sử dụng token cho reset mật khẩu.
- [ ] Có cơ chế thu hồi khi đổi email, gửi lại hoặc phát hiện rủi ro; tránh nhiều token hợp lệ thiếu kiểm soát.
- [ ] Không để HTTP GET vô tình kích hoạt tài khoản trước khi người dùng chủ động xác nhận.
- [ ] Chống rò token qua URL log, referrer, analytics, browser/resource bên thứ ba và redirect.
- [ ] Tiêu thụ token + cập nhật trạng thái bằng thao tác nguyên tử, kiểm tra một lần sử dụng và ngăn race.
- [ ] Không để email chưa verified được hưởng quyền vượt chính sách; sau khi verified vẫn cần password/MFA để đăng nhập.
- [ ] Chống lạm dụng ở registration, resend, verification và login bằng rate limit, giới hạn đồng thời, giám sát và biện pháp chống bot phù hợp.
- [ ] Kiểm thử hết hạn, dùng lại, đổi email, lỗi mail, account trùng, lỗi DB và hai request song song.
- [ ] Có quy trình cleanup tài khoản pending, xử lý sự cố credential và nâng cấp password hash về sau.

## 16. Câu hỏi tự kiểm tra

1. **Email verification và password verification chứng minh hai điều gì khác nhau?** Email verification chứng minh quyền truy cập hộp thư tại thời điểm đó; password verification xác nhận bí mật người dùng nhập khớp verifier đã lưu.
2. **Có nên lưu mật khẩu plaintext đến lúc người dùng xác minh email không?** Không. Phải hash mật khẩu bằng password KDF ngay trước khi lưu.
3. **Vì sao SHA-256 không phù hợp băm mật khẩu nhưng có thể dùng lưu digest token email ngẫu nhiên?** Mật khẩu con người thường dễ đoán, còn token nhiều bit ngẫu nhiên từ CSPRNG khó đoán độc lập.
4. **Token xác minh email cần ràng buộc với gì?** Ít nhất account/challenge, email hoặc phiên bản địa chỉ, mục đích và TTL; phải dùng một lần.
5. **Vì sao không kích hoạt tài khoản ngay khi server nhận GET vào link email?** Vì trình quét link có thể truy cập URL tự động; nên có bước xác nhận có chủ đích.
6. **Điều gì xảy ra nếu hai request dùng cùng token gần như đồng thời?** Chỉ một request được phép tiêu thụ thành công; cần cập nhật có điều kiện trong transaction.
7. **Sau khi email verified, có thể tự động coi mật khẩu đúng không?** Không. Khi đăng nhập vẫn cần xác minh mật khẩu theo chính sách và MFA nếu áp dụng.
8. **Vì sao cần rate limit trước khi tạo Argon2id hash khi đăng ký?** Để bot không thể buộc máy chủ tiêu tốn RAM/CPU và tạo email hàng loạt không giới hạn.
9. **Nếu người dùng đổi email trước khi xác minh, token cũ có còn hợp lệ không?** Không nên; phải thu hồi hoặc khiến token cũ không khớp phiên bản/challenge mới.
10. **Nếu hệ thống đã có hash bcrypt cũ, tăng cấu hình sang Argon2id có tự chuyển tất cả bản ghi không?** Không. Cần verify legacy rồi tạo hash mới từ mật khẩu người dùng nhập đúng, hoặc thực hiện đặt lại an toàn.

**Ghi nhớ:** **Xác minh email** và **xác minh mật khẩu** là hai cơ chế độc lập nhưng bổ trợ nhau khi đăng ký tài khoản. Hãy lưu mật khẩu bằng **password KDF có salt và cost phù hợp**, dùng **token email ngẫu nhiên, ràng buộc ngữ cảnh, có hạn và dùng một lần**, xử lý cập nhật nguyên tử, giảm rò rỉ và chống lạm dụng, rồi chỉ cấp quyền sau khi tất cả điều kiện xác thực/kích hoạt được đáp ứng.
