# Xử lý exception khi cài đặt password hashing và xác thực mật khẩu

## 1. Vì sao exception handling là một phần của bảo mật mật khẩu?

Một luồng đăng nhập có vẻ đơn giản: tìm tài khoản, lấy password hash, gọi hàm xác minh rồi trả kết quả. Nhưng phần mềm thực tế còn phải xử lý **mật khẩu không khớp**, **verifier bị lỗi**, **tham số KDF không được phép**, **database không khả dụng**, **quá tải tài nguyên**, **lỗi khi nâng cấp hash**, **xung đột cập nhật** và **sự cố khi thu hồi phiên**.

Nếu ứng dụng gom mọi trường hợp vào một lệnh `except Exception: return True` hoặc tự chuyển sang `SHA256(password)` khi Argon2id lỗi, một trục trặc kỹ thuật có thể biến thành **lỗ hổng vượt qua xác thực**. Ngược lại, nếu API trả “Hash của tài khoản này không hợp lệ” chỉ với những email tồn tại, nó tạo ra kênh **liệt kê tài khoản**. Nếu log cả exception và request body, mật khẩu plaintext có thể bị lộ vào hệ thống giám sát.

**Xử lý exception** trong chủ đề này là cách phân loại, cô lập và phản hồi **những lỗi phát sinh khi tạo, lưu, xác minh và nâng cấp password verifier**, sao cho hệ thống vừa an toàn, vừa quan sát và khôi phục được.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, ta phân biệt password hashing với mã hóa thuận nghịch; bảo vệ hash trước dò đoán ngoại tuyến bằng Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt và work factor; và bảo vệ luồng đăng nhập. Exception handling kết nối các biện pháp đó vào **hành vi đúng khi có sự cố**, chứ không chỉ ở đường chạy thành công.

> **Ba nguyên tắc xuyên suốt:** **Sai mật khẩu không phải sự cố hạ tầng**; **sự cố hạ tầng không được biến thành đăng nhập thành công**; **thông báo công khai và log không được tiết lộ credential hoặc trạng thái tài khoản vượt quyền**.

## 2. Phân biệt “kết quả không khớp” và “không thể xác minh”

Điểm quan trọng nhất là tách **authentication outcome** khỏi **operational failure**:

| Tình huống | Bản chất | Có cấp phiên không? | Hướng xử lý |
| --- | --- | --- | --- |
| Mật khẩu không khớp verifier hợp lệ | Kết quả xác thực **bình thường** | **Không** | Trả lỗi đăng nhập chung; ghi metric thất bại thích hợp |
| Không tìm thấy tài khoản | Kết quả từ tra cứu định danh | **Không** | Không lộ sự tồn tại; cân nhắc dummy verifier để giảm timing |
| Tài khoản bị vô hiệu/khóa | Kiểm tra trạng thái truy cập | **Không** | Thực thi trạng thái; tránh tiết lộ ở endpoint công khai |
| Verifier hỏng/không nhận dạng | **Lỗi toàn vẹn dữ liệu hoặc tương thích** | **Không** | Cảnh báo vận hành; không thử một scheme yếu bất kỳ |
| KDF thiếu thư viện, hết bộ nhớ hoặc bị lỗi | **Lỗi xử lý xác thực** | **Không** | Fail closed, theo dõi; xử lý tình trạng dịch vụ |
| DB/secret manager không phản hồi | **Phụ thuộc hạ tầng bị lỗi** | **Không** | Không xác minh dựa trên dữ liệu phỏng đoán; retry có kiểm soát ở điểm phù hợp |
| Đã verify đúng nhưng lưu rehash thất bại | **Lỗi nâng cấp dữ liệu** | Phụ thuộc chính sách và trạng thái xác thực mới nhất | Không ghi đè credential; không che mất sự cố |
| Password mới không đáp ứng policy | **Lỗi validation phía người dùng** | Không tạo credential mới | Trả thông điệp chính sách, không lộ mật khẩu |
| Reset token hết hạn/đã dùng/sai | **Không có quyền thực hiện reset** | Không thay mật khẩu | Trả lỗi token chung, có đường yêu cầu lại |
| Conflict do hai luồng đổi/reset | **Trạng thái đã thay đổi** | Không dùng kết quả xác thực cũ để ghi hoặc cấp phiên | CAS/transaction; yêu cầu thực hiện lại khi cần |

### Sai mật khẩu không phải exception mà lập trình viên phải tự gây ra

Nhiều thư viện thể hiện *verify mismatch* bằng exception, ví dụ `VerifyMismatchError` của `argon2-cffi`. Dù cú pháp là exception, **ý nghĩa nghiệp vụ vẫn là người dùng nhập không khớp**. Nó nên được phân loại riêng với lỗi thư viện/IO.

Ngược lại, một bản ghi password hash có tham số bất thường hoặc một `VerificationError` do thư viện không thể hoàn tất phép xác minh **không được âm thầm biến thành chứng cứ rằng mật khẩu đúng**.

## 3. Mô hình phân tầng nơi exception có thể xuất hiện

~~~mermaid
flowchart TD
    A["Client nhập password qua HTTPS"] --> B["Gateway: kích thước, TLS, rate limit"]
    B --> C["Application: parse, Unicode, validation"]
    C --> D["Credential lookup: DB/cache/trạng thái"]
    D --> E["Scheme parser: allowlist + giới hạn cost"]
    E --> F["Password KDF verify"]
    F --> G{"Kết quả / lỗi?"}
    G -->|"Password không khớp"| H["Từ chối xác thực công khai"]
    G -->|"Verifier hỏng / KDF lỗi"| I["Fail closed + cảnh báo nội bộ"]
    G -->|"Khớp"| J["Kiểm tra lại account/version + MFA"]
    J --> K{"Có đủ quyền?"}
    K -->|"Không"| H
    K -->|"Có"| L["Cấp phiên có kiểm soát"]
    I --> M["Không cấp session; không log secret"]
~~~

Một lỗi cần được xử lý ở **đúng tầng**:

| Tầng | Ví dụ lỗi | Ai nên quyết định? |
| --- | --- | --- |
| Transport/API | JSON sai cấu trúc, body quá lớn, TLS/proxy lỗi | API boundary và gateway |
| Password policy | Mật khẩu mới quá ngắn, denylist match, Unicode không hợp lệ | Policy validator dùng chung |
| Credential repository | DB timeout, bản ghi không tồn tại, xung đột version | Repository và transaction |
| Verifier parser | Prefix lạ, salt thiếu, cost vượt allowlist | Credential codec/crypto adapter |
| KDF library | Mismatch, encoded hash hỏng, hết tài nguyên | Crypto adapter phân loại thư viện |
| Session/MFA | Bước MFA thiếu, token bị thu hồi, trạng thái thay đổi | Authentication orchestrator |
| HTTP response | 400/401/429/503 và thông điệp an toàn | Error mapper công khai |
| Observability | Metric, audit event, alert, trace | Logging/monitoring đã redact |

**Không để controller HTTP tự bắt tất cả exception của thư viện rồi quyết định trực tiếp “mật khẩu sai”.** Nên có tầng adapter chuyển ngoại lệ thư viện thành loại lỗi nội bộ rõ ràng và tầng API chỉ tiết lộ thông tin cần thiết.

## 4. Phân loại lỗi KDF theo từng thuật toán

Thuật toán password hashing có thể khác về tên exception, input type và phiên bản thư viện.

| Thuật toán/thư viện minh họa | Đường xác minh đúng | Điều có thể lỗi | Cách hiểu |
| --- | --- | --- | --- |
| **Argon2id – `argon2-cffi`** | `PasswordHasher.verify(encoded, password)` | `VerifyMismatchError`, `InvalidHashError`, `VerificationError` | Tách mismatch khỏi hash lỗi hoặc verify không hoàn tất |
| **bcrypt – thư viện Python** | `bcrypt.checkpw(password_bytes, stored_bytes)` | `ValueError`, `TypeError` và khác biệt theo phiên bản | Kiểm soát salt/hash format và giới hạn byte; không coi mọi ValueError là sai password |
| **scrypt – `hashlib.scrypt`** | Tính khóa từ input và tham số/salt đã lưu rồi so sánh | Tham số không hợp lệ, lỗi giới hạn memory, resource failure | Kiểm soát `N/r/p` trước khi cấp RAM |
| **PBKDF2-HMAC – `hashlib.pbkdf2_hmac`** | Tính từ PRF/iterations/salt đã lưu và so digest bằng hàm an toàn | PRF không hỗ trợ, iterations lỗi, input hỏng | Không tự chuyển sang số vòng thấp hơn |

**Lưu ý:** Tên và quan hệ kế thừa các exception có thể thay đổi theo phiên bản thư viện/runtime. Hãy **pin và kiểm tra phiên bản thực dùng** trong chương trình; đoạn mã minh họa ở dưới dùng nhóm exception phổ biến của `argon2-cffi`.

### Có nên catch `Exception`?

Có thể có một **ranh giới lỗi ngoài cùng** nhằm bảo đảm “không cấp quyền khi có lỗi không lường trước”, nhưng không nên dùng `except Exception: pass` ở mọi tầng:

- Ở **crypto adapter**, bắt các loại lỗi được tài liệu hóa để giữ được phân loại.
- Ở **authentication boundary**, bắt lỗi bất ngờ để trả phản hồi an toàn, **phát tín hiệu vận hành** và không tạo session.
- Không bắt `BaseException` trong Python một cách tùy tiện; nó có thể bao gồm các tín hiệu dừng tiến trình như `KeyboardInterrupt` và `SystemExit`.
- Không log toàn bộ tham số đầu vào hoặc object exception không rõ mức nhạy cảm.

Một lỗi không mong đợi phải để lại bằng chứng nội bộ **đủ điều tra nhưng không chứa mật khẩu**, thay vì bị im lặng nuốt mất.

## 5. Định dạng password hash cũng là dữ liệu đầu vào cần kiểm soát

Một password verifier như chuỗi PHC của Argon2id thường mang theo:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
~~~

Nó mô tả thuật toán, phiên bản, work factor, salt và kết quả băm. Đây **không phải plaintext password**. Thư viện dùng những tham số được lưu để xác minh credential cũ.

Tuy nhiên, nếu dữ liệu lưu trữ bị sửa hoặc ứng dụng đọc format từ một nguồn không đáng tin, các tham số như `m` cực lớn có thể gây **cạn RAM**. Các chuỗi dài bất thường, ký tự sai hoặc prefix không rõ cũng có thể gây exception.

Nên kiểm soát **trước khi gọi thư viện**:

1. Có **giới hạn kích thước** của encoded hash và salt/hash payload.
2. Chỉ chấp nhận **scheme/phiên bản** có trong allowlist.
3. Kiểm tra cost hợp lệ, gồm **cận trên để chống DoS**, không chỉ cận dưới.
4. Có chính sách riêng cho **verification legacy** và **creation mới**.
5. Không tự “cứu” hash lạ bằng việc thử hàng loạt thuật toán cho tới khi một thuật toán cho kết quả đúng.
6. Không để giá trị cost được người dùng gửi trong request trực tiếp điều khiển phân bổ RAM/CPU.

**Ví dụ:** Argon2id có thể cần memory cost tính theo KiB; scrypt có `N/r/p`; bcrypt có cost với thời gian tăng lũy thừa; PBKDF2 có số vòng lặp. Một cấu hình “không nằm trong giới hạn được phép” cần **báo động/đường migration được kiểm soát**, không tự giảm cost rồi xác minh bằng công thức khác.

### Phân biệt verify cost với writer cost

Nếu chính sách hiện hành tạo Argon2id hash có `m=65536`, điều đó **không có nghĩa** chỉ được verify đúng `m=65536`. Một tài khoản cũ có thể đã được tạo với cost hợp lệ tại thời điểm đó. Nhưng việc chấp nhận cost cũ phải nằm trong **allowlist được quản trị**, với giới hạn tải và thời hạn di chuyển.

Không dùng tham số **mới** để tính lại hash cũ trực tiếp khi login. Thư viện phải sử dụng metadata của verifier đã lưu, và việc tăng cost chỉ thực hiện **sau khi verify thành công**.

## 6. Sai phạm phổ biến: fallback và fail-open

Những “giải pháp” sau là rủi ro:

~~~python
# PHẢN VÍ DỤ - KHÔNG SỬ DỤNG
try:
    password_ok = verify_argon2id(stored_hash, supplied)
except Exception:
    password_ok = True  # Lỗi xác minh bị biến thành đăng nhập thành công!

# PHẢN VÍ DỤ - KHÔNG SỬ DỤNG
try:
    password_ok = verify_argon2id(stored_hash, supplied)
except Exception:
    password_ok = sha256(supplied) == stored_hash  # Fallback tùy tiện.
~~~

### Vì sao fallback đặc biệt nguy hiểm?

- Có thể **mở đường hạ cấp** từ một scheme mạnh sang scheme nhanh khi dữ liệu lỗi.
- Có thể cho phép attacker khai thác một hash format bất thường hoặc lỗi parse.
- Có thể che lấp dữ liệu bị hỏng khiến vấn đề tồn tại lâu dài.
- Có thể thay đổi ý nghĩa của credential: `SHA256(password)` không phải Argon2id verifier của cùng bản ghi.

Một hệ thống có nhiều thuật toán legacy **vẫn có thể đúng**, nhưng phải có **định danh scheme rõ ràng, allowlist được phê duyệt, parser từng format và lộ trình loại bỏ**. Không nhận diện bằng cách “thử mọi hàm” theo thứ tự.

### Fail closed có nghĩa gì?

Khi không thể hoàn thành xác minh mật khẩu một cách đáng tin:

1. **Không tạo session/access token/refresh token**.
2. Không đánh dấu MFA đã hoàn tất hoặc bỏ qua account-state check.
3. Không cập nhật `last_login_success`.
4. Ghi sự kiện nội bộ không chứa bí mật để người vận hành biết có lỗi.
5. Trả một phản hồi công khai **không làm lộ tình trạng tài khoản**.

Fail closed **không nhất thiết đồng nghĩa trả 401 cho mọi lỗi**. Một sự cố hạ tầng **toàn hệ thống** có thể trả 503 để client retry có kiểm soát; điều phải tránh là **status 503 chỉ xảy ra với những account thực có hash hỏng**, còn account không tồn tại trả 401, tạo kênh enumeration.

## 7. Thiết kế kết quả nội bộ và phản hồi HTTP

Một tầng nội bộ có thể phân loại lỗi chi tiết mà API công khai không phản ánh trực tiếp toàn bộ chi tiết đó.

| Kết quả nội bộ | Hành vi xử lý | Phản hồi công khai gợi ý |
| --- | --- | --- |
| `INVALID_CREDENTIALS` | Không cấp phiên, metric đăng nhập sai | **401** và cùng thông điệp đăng nhập chung |
| `UNKNOWN_IDENTIFIER` | Không cấp phiên, chống enumeration | **401** và nội dung tương đương sai password |
| `ACCOUNT_NOT_ALLOWED` | Thực thi trạng thái tài khoản | 401/challenge chung ở endpoint công khai theo policy |
| `INVALID_STORED_VERIFIER` | Không cấp quyền, cảnh báo mức cao; hỗ trợ recovery | Không tiết lộ hash/thuật toán; cân nhắc cùng 401 với login fail công khai |
| `KDF_UNAVAILABLE` | Không cấp quyền, cảnh báo vận hành | **503** nếu sự cố chung, với backoff/retry phù hợp |
| `DB_UNAVAILABLE` | Không xác minh/không phát session | **503** khi sự cố không phụ thuộc account |
| `RATE_LIMITED` | Không cho chạy KDF, bảo vệ tải | **429** nếu phù hợp; không để hành vi 429 xác nhận existence |
| `INVALID_REQUEST` | Không parse/validate được cấu trúc | **400** với thông điệp đầu vào chung |
| `PASSWORD_POLICY_REJECTED` | Không tạo hash mới | **422/400** với mã chính sách đã phê duyệt |
| `CONCURRENT_CREDENTIAL_CHANGE` | Không ghi đè credential | Với phiên đã xác thực, có thể **409** hoặc yêu cầu làm lại |

Các mã HTTP là **lựa chọn thiết kế minh họa**, không phải luật tuyệt đối. Đặc biệt, khi lỗi dữ liệu chỉ xảy ra với **một account đã tồn tại**, việc trả riêng 500/503 có thể làm lộ account. Cần thiết kế hợp đồng response với mô hình đe dọa và chính sách hỗ trợ khách hàng.

### Ví dụ thông điệp cho login

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"message":"Không thể đăng nhập với thông tin đã cung cấp."}
~~~

Không trả:

~~~text
Email user@example.test tồn tại nhưng Argon2 hash sai định dạng.
Password đúng, nhưng MFA của tài khoản này chưa được cấu hình.
Mật khẩu đang dùng bcrypt cost 10; hãy liên hệ admin.
~~~

Các thông tin nội bộ có thể hữu ích cho vận hành nhưng **không thuộc phản hồi cho người chưa được xác thực**.

## 8. Ví dụ Python: phân loại lỗi Argon2id mà không cấp quyền khi exception

Ví dụ dùng `argon2-cffi` và bộ dữ liệu thử **trong bộ nhớ**, không truy cập mạng hay database thật. Các ngưỡng cấu hình/cost **chỉ để minh họa**, cần benchmark và cập nhật theo chính sách/tiêu chuẩn hiện hành.

Mục tiêu là thực hành:

- `VerifyMismatchError` → **không khớp**.
- `InvalidHashError` hoặc verifier không đúng allowlist → **lỗi toàn vẹn bản ghi**.
- `VerificationError` khác mismatch → **không thể hoàn tất verify**.
- Luồng ngoài cùng **không bao giờ trả thành công** nếu có lỗi.
- Không log input, verifier hoặc nội dung exception không kiểm soát.

~~~python
# Cài đặt: python -m pip install argon2-cffi
from dataclasses import dataclass
from enum import Enum
import re

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class AuthenticationError(Exception):
    """Lỗi nội bộ: không đồng nghĩa password không khớp."""


class CredentialIntegrityError(AuthenticationError):
    """Verifier đã lưu bị hỏng hoặc nằm ngoài policy."""


class PasswordKdfUnavailable(AuthenticationError):
    """Phép xác minh mật khẩu không thể hoàn tất đáng tin cậy."""


class LoginOutcome(Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    # UI không được suy trực tiếp account state từ enum này.


@dataclass(frozen=True)
class Account:
    encoded_hash: str
    active: bool
    credential_version: int


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; benchmark trước production.
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

# Sinh một lần lúc khởi động, không hash dummy trên từng request.
# Mọi client vẫn bị rate limit và giới hạn KDF đồng thời.
DUMMY_PHC = hasher.hash("dummy-password-not-a-real-account")

PHC_PATTERN = re.compile(
    r"\$argon2id\$v=(\d+)\$m=(\d+),t=(\d+),p=(\d+)"
    r"\$([A-Za-z0-9+/]+)\$([A-Za-z0-9+/]+)"
)


def check_stored_argon2id(phc: str) -> None:
    """Parser giáo dục: cố ý chỉ hỗ trợ một PHC format có kiểm soát."""
    if not isinstance(phc, str) or len(phc) > 512:
        raise CredentialIntegrityError("invalid-verifier-size")

    match = PHC_PATTERN.fullmatch(phc)
    if match is None:
        raise CredentialIntegrityError("invalid-verifier-format")

    version, memory, iterations, lanes = (
        int(item) for item in match.groups()[:4]
    )
    # Ví dụ allowlist, KHÔNG phải bộ tham số bắt buộc phổ quát.
    if (
        version != 19
        or not 8192 <= memory <= 262144
        or not 1 <= iterations <= 8
        or not 1 <= lanes <= 4
        or memory < 8 * lanes
    ):
        raise CredentialIntegrityError("verifier-cost-not-allowed")


def verify_for_login(
    account: Account | None,
    submitted_password: str,
) -> LoginOutcome:
    # Demo dùng Unicode input như thư viện xử lý mặc định;
    # production phải áp cùng Unicode policy khi tạo và verify.
    if not isinstance(submitted_password, str):
        return LoginOutcome.REJECT
    try:
        if len(submitted_password.encode("utf-8")) > 4096:
            return LoginOutcome.REJECT
    except UnicodeError:
        return LoginOutcome.REJECT

    phc = DUMMY_PHC if account is None else account.encoded_hash
    check_stored_argon2id(phc)

    try:
        password_matches = bool(hasher.verify(phc, submitted_password))
    except VerifyMismatchError:
        password_matches = False
    except InvalidHashError as exc:
        raise CredentialIntegrityError(
            "library-rejected-verifier"
        ) from exc
    except VerificationError as exc:
        raise PasswordKdfUnavailable(
            "argon2-verification-failed"
        ) from exc

    if (
        account is None
        or not account.active
        or not password_matches
    ):
        return LoginOutcome.REJECT

    # Chưa cấp session: còn kiểm tra lại trạng thái/version, MFA
    # và các điều kiện auth trước khi phát hành token.
    return LoginOutcome.ACCEPT


def public_login_decision(
    account: Account | None, submitted_password: str
) -> LoginOutcome:
    try:
        return verify_for_login(account, submitted_password)
    except AuthenticationError:
        # Production: increment metric/alert theo LOẠI lỗi nội bộ.
        # KHÔNG ghi password, phc, raw exception hay request body.
        # Với lỗi riêng một account, response vẫn không lộ existence.
        return LoginOutcome.REJECT


test_account = Account(
    encoded_hash=hasher.hash("demo-passphrase-rieng-biet"),
    active=True,
    credential_version=1,
)
assert public_login_decision(
    test_account, "demo-passphrase-rieng-biet"
) == LoginOutcome.ACCEPT
assert public_login_decision(
    test_account, "sai-mat-khau"
) == LoginOutcome.REJECT
assert public_login_decision(
    None, "demo-passphrase-rieng-biet"
) == LoginOutcome.REJECT
assert public_login_decision(
    Account("not-an-argon2id-hash", True, 1),
    "demo-passphrase-rieng-biet",
) == LoginOutcome.REJECT
~~~

### Những giới hạn bắt buộc hiểu trong ví dụ

1. **Không có rate limiter/DB/MFA/session thực**; caller phải thực thi chúng trước/sau đúng chỗ.
2. `DUMMY_PHC` chỉ hỗ trợ giảm một số khác biệt thời gian; không bảo đảm toàn endpoint constant-time, và vẫn tiêu thụ CPU/RAM.
3. Parser PHC cố ý hẹp; production cần **codec đã được thẩm định**, hỗ trợ các phiên bản thực sự có dữ liệu, giới hạn kích thước salt/hash đã mã hóa và chính sách chuyển đổi có kiểm soát.
4. `LoginOutcome.ACCEPT` chỉ có nghĩa **yếu tố mật khẩu khớp** trong mô hình demo. Không được tạo session trước khi kiểm tra account state/version và MFA.
5. `public_login_decision()` gom lỗi nội bộ thành **từ chối công khai**; production phải ghi metric/cảnh báo không chứa secret. Lỗi KDF toàn hệ thống có thể cần một tín hiệu **503 chung**, nhưng không được biến nhánh riêng một account thành oracle.
6. Mỗi thư viện/phiên bản có thể có các kiểu lỗi bổ sung; ở ranh giới cuối vẫn cần **catch bất ngờ, fail closed, ghi nhận và điều tra**, không để exception chưa dự kiến biến thành 200/phiên.

**Không tự dùng regex làm bộ phân tích password hash duy nhất cho production**; nó minh họa ý tưởng **allowlist trước phân bổ tài nguyên**, không bảo đảm xử lý mọi PHC hợp lệ và trường hợp byte kỳ lạ.

## 9. Lỗi phát sinh khi tạo mật khẩu mới

Đăng ký, đổi và đặt lại mật khẩu khác login vì server phải **tạo verifier mới**. Những bước thường có:

~~~mermaid
flowchart TD
    A["Input mật khẩu mới"] --> B["Validate type, byte size, Unicode policy"]
    B --> C["Kiểm tra độ dài và password denylist"]
    C --> D{"Đáp ứng policy?"}
    D -->|"Không"| E["Từ chối: không ghi credential"]
    D -->|"Có"| F["Argon2id/scrypt/bcrypt/PBKDF2 hash + salt mới"]
    F --> G{"KDF có thành công?"}
    G -->|"Không"| H["Lỗi xử lý: không ghi dữ liệu dang dở"]
    G -->|"Có"| I["Transaction / CAS ghi verifier và version"]
    I --> J{"Commit thành công?"}
    J -->|"Không"| K["Rollback/đánh giá conflict; không cấp token mới"]
    J -->|"Có"| L["Revoke session theo policy / thông báo"]
~~~

Nhóm lỗi thường gặp:

| Nơi xảy ra | Lỗi ví dụ | Cách xử lý |
| --- | --- | --- |
| Request parsing | Input không phải chuỗi, JSON hỏng, kích thước quá lớn | 400/413 phù hợp, không gọi KDF |
| Unicode policy | Surrogate lỗi, chuẩn hóa không nhất quán | Validation rõ, không âm thầm thay byte |
| Password denylist | Password phổ biến hoặc bị lộ | Từ chối theo policy, không lưu verifier |
| Dịch vụ kiểm tra breached-password | Timeout, upstream lỗi | Chính sách fail-safe đã phê duyệt; **không coi lỗi là “không bị lộ”** |
| `PasswordHasher.hash()` | `HashingError` hoặc lỗi tài nguyên | Không lưu mật khẩu gốc hoặc hash rỗng; cảnh báo |
| Database insert/update | Unique constraint, deadlock, timeout | Phân biệt conflict với hạ tầng lỗi; transaction/rollback |
| Cập nhật session/revocation | Session store/cache lỗi | Không tuyên bố đã thu hồi mọi phiên khi chưa có hiệu lực |

### Ví dụ adapter dành cho tạo hash

~~~python
from argon2.exceptions import HashingError


class PasswordHashCreationError(Exception):
    pass


def create_argon2id_verifier(prepared_password: str, hasher) -> str:
    # Caller đã validate policy/denylist và giới hạn input.
    try:
        return hasher.hash(prepared_password)
    except HashingError as exc:
        # Không đưa password hoặc str(exc) ra public/log.
        raise PasswordHashCreationError(
            "password-hash-operation-failed"
        ) from exc
~~~

Đây là phần **adapter**: ứng dụng ngoài cùng còn phải xử lý những lỗi tài nguyên hoặc lập trình chưa dự kiến, fail closed và phát cảnh báo. Không cần tự `try/except` bao quanh từng dòng rồi nuốt mất nguyên nhân.

## 10. Bcrypt, scrypt và PBKDF2: các ngoại lệ cần phân biệt

### bcrypt

Một API Python thường gặp là `bcrypt.checkpw(password_bytes, stored_hash_bytes)`. Tùy phiên bản, dữ liệu hash không hợp lệ hoặc mật khẩu dài quá giới hạn có thể khiến thư viện **ném `ValueError`**. Không suy rằng mọi `ValueError` là “mật khẩu không khớp”:

~~~python
# Pseudocode minh họa adapter bcrypt, không chạy nếu chưa cài bcrypt.
def verify_bcrypt(password_bytes, encoded_hash, bcrypt_lib):
    if not valid_bcrypt_format_and_cost(encoded_hash):
        raise CredentialIntegrityError("invalid-bcrypt-format")
    try:
        return bool(bcrypt_lib.checkpw(password_bytes, encoded_hash))
    except (ValueError, TypeError) as exc:
        raise CredentialIntegrityError(
            "bcrypt-verifier-or-input-rejected"
        ) from exc
~~~

**Cần xác định giới hạn byte của thư viện cụ thể.** Nhiều triển khai bcrypt lịch sử chỉ xử lý khoảng **72 byte** đầu; một số phiên bản **từ chối đầu vào dài**. Nếu có bcrypt legacy, đừng “sửa” bằng cách âm thầm truncate khi gặp exception hoặc fallback sang hash nhanh. Cần chính sách Unicode/encoding và di chuyển credential có chủ đích.

### scrypt

`hashlib.scrypt()` trong Python và các thư viện khác có thể từ chối tham số không hợp lệ hoặc yêu cầu memory vượt giới hạn. Các giá trị `N`, `r`, `p` phải lấy từ **verifier được kiểm soát**, không từ JSON client chưa xác thực. Đặt cận trên trước khi gọi và giới hạn KDF đồng thời.

### PBKDF2

`hashlib.pbkdf2_hmac()` cần tên PRF, số vòng lặp, salt và độ dài đầu ra. PRF không được hỗ trợ hoặc iterations không hợp lệ là **lỗi cấu hình/dữ liệu**, không phải password mismatch. Dùng `hmac.compare_digest()` để so derived key có độ dài/format đã kiểm soát; không dùng một lần SHA-256 trực tiếp thay PBKDF2.

### Ba kết luận chung

1. **Lỗi định dạng/cấu hình** phải được phân loại và theo dõi, không bị coi là “đúng mật khẩu”.
2. **Không giảm work factor** hoặc chuyển thuật toán lúc thư viện quá tải.
3. **Không log plaintext, salt/hash đầy đủ hoặc nội dung exception** chưa được kiểm tra độ nhạy.

## 11. Exception từ Unicode, byte encoding và input validation

Mật khẩu Unicode có thể tồn tại ở dạng NFC/NFD, chứa dấu tiếng Việt, emoji hoặc byte dài. Client JavaScript, Python backend và thư viện KDF có thể dùng đơn vị độ dài khác nhau:

| Đơn vị | Ví dụ | Rủi ro |
| --- | --- | --- |
| JavaScript `string.length` | Đếm UTF-16 code unit | Không bằng số Unicode code point cho nhiều emoji |
| Python `len(str)` | Đếm code point | Không bằng số byte UTF-8 hoặc grapheme |
| `len(password.encode("utf-8"))` | Đếm byte UTF-8 | Quan trọng với giới hạn tài nguyên và bcrypt legacy |
| Grapheme cluster | Ký tự người dùng nhìn thấy | Một cụm có thể chứa nhiều code point |

Khi xử lý exception:

- **Từ chối input không hợp lệ** theo chính sách đã công bố, không tự dùng `errors="ignore"` hoặc `errors="replace"` để “làm sạch” password.
- Không tự `trim()`, `lower()`, loại dấu hoặc NFKC trên password nếu chính sách chưa quy định.
- Nếu tổ chức dùng NFC cho mật khẩu mới, **tạo và verify** phải dùng cùng policy; dữ liệu legacy có thể cần version riêng.
- Giới hạn **kích thước trước và sau** normalization; không âm thầm cắt password rồi tạo/verifier.
- Không nhầm exception của **input bị sai loại** với exception từ hash đã lưu; chúng cần cảnh báo và response khác nhau.

**Ví dụ:** `UnicodeEncodeError` ở password do client gửi sai encoding thuộc luồng validation. `InvalidHashError` của verifier Argon2id đã lưu thuộc **vùng dữ liệu credential**, không phải lỗi người dùng có thể tự sửa bằng cách nhập ngắn hơn.

## 12. DB và repository: phân biệt “không có record” với “không đọc được”

Một lỗi cực kỳ nguy hiểm là dùng:

~~~python
# PHẢN VÍ DỤ - KHÔNG SỬ DỤNG
try:
    account = db.find_by_email(email)
except Exception:
    account = None  # DB timeout bị coi như account không tồn tại.
~~~

Nếu sau đó ứng dụng tự tạo lại account, bỏ qua kiểm tra khóa hoặc cấp quyền theo nhánh “không có dữ liệu”, nó có thể gây lỗi bảo mật nghiêm trọng.

Nên có kết quả repository rõ ràng:

| Trạng thái repository | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `FOUND(record)` | Tra cứu thành công, có bản ghi | Verify theo stored scheme/policy |
| `NOT_FOUND` | Tra cứu thành công, không có bản ghi | Từ chối login theo contract chung |
| `UNAVAILABLE` | Query lỗi/timeout/connection pool cạn | Không cấp quyền, tín hiệu 503 chung hoặc chính sách lỗi an toàn |
| `INTEGRITY_ERROR` | Dữ liệu credential thiếu/không nhất quán | Không cấp quyền; alert, điều tra và recovery |

**Không dựa vào cache quá hạn để xác minh password** nếu credential có thể đã đổi hoặc account đã bị vô hiệu hóa. Nếu dùng cache, phải có cơ chế phiên bản/vô hiệu hóa và quy tắc nhất quán khi dependency lỗi.

### Có nên retry DB tự động?

Chỉ ở những thao tác **an toàn hoặc có tính lặp lại được kiểm soát**, với timeout, số lần retry hữu hạn và exponential backoff/jitter phù hợp:

- **Read-only lookup** có thể retry có giới hạn nếu không biến tải cao thành bão request.
- **Write đổi/reset password** phải được bảo vệ bằng transaction, điều kiện version hoặc idempotency; không retry mù sau timeout khi không biết commit đã thành công hay chưa.
- **Phát email reset** cần outbox/idempotency để không gửi nhiều token có hiệu lực ngoài ý muốn.

Đừng dùng retry để che một lỗi schema hoặc hash hỏng: retry một verifier không hợp lệ không thể làm nội dung của nó trở thành hợp lệ.

## 13. Lỗi nâng cấp hash sau đăng nhập: không ghi đè credential mới

Một ứng dụng có thể phải verify bản ghi bcrypt/PBKDF2/scrypt cũ, rồi sau khi mật khẩu khớp thì **rehash bằng Argon2id** với salt và cost hiện hành.

Rủi ro xuất hiện khi có luồng đồng thời:

~~~text
T0: Login đọc verifier phiên bản 7 và verify mật khẩu cũ.
T1: Người dùng reset mật khẩu ở phiên khác, ghi phiên bản 8.
T2: Login tạo Argon2id từ mật khẩu cũ rồi ghi mù.
T3: Mật khẩu vừa reset bị ghi đè bởi credential cũ.
~~~

**Giải pháp:** dùng *compare-and-swap (CAS)* hoặc transaction kiểm tra phiên bản credential quan sát được.

~~~sql
UPDATE accounts
SET password_hash = :new_encoded_hash,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1
WHERE id = :user_id
  AND credential_version = :observed_version
  AND account_state = 'ACTIVE';
~~~

Ứng dụng kiểm tra **số dòng cập nhật**:

- **1 dòng:** nâng cấp thành công nếu transaction commit.
- **0 dòng:** dữ liệu đã thay đổi hoặc không còn đủ điều kiện; không retry bằng dữ liệu cũ và **không cấp phiên chỉ dựa trên kết quả verify trước đó**.
- **Lỗi DB/timeout:** không mặc định commit thành công hay thất bại; kiểm tra trạng thái authoritative trước quyết định tiếp.

### Rehash fail có được cho đăng nhập tiếp?

Đây là **quyết định chính sách có điều kiện**:

- Nếu password đã verify đúng và **trạng thái credential/version còn nguyên** được kiểm tra lại, một số hệ thống cho phép đăng nhập, ghi nhận lỗi nâng cấp và thử lại sau. Không nên để một lần lỗi ghi rehash làm khóa mọi người dùng nếu policy cho phép.
- Nếu chính sách **bắt buộc** phải nâng cấp hoặc bản ghi không còn thuộc allowlist, phải chặn/đưa qua đặt lại mật khẩu phù hợp.
- Nếu update thất bại vì có **đổi/reset đồng thời**, tuyệt đối không phát hành session dựa trên password cũ vừa bị thay.

**Phân biệt lỗi nâng cấp tiện ích với lỗi xác minh chính:** không được cho login khi bước verify KDF không hoàn tất. Và không được đẩy plaintext password vào background job chỉ để rehash sau.

## 14. Đổi/reset mật khẩu: ranh giới transaction và thu hồi session

Sau khi mật khẩu mới được chấp nhận:

1. **Tạo verifier mới** bằng KDF có salt mới; kiểm tra denylist trước đó.
2. Trong transaction, cập nhật hash và tăng `credential_version` / `auth_version` theo policy.
3. Với reset, **tiêu thụ token đúng purpose, TTL và một lần dùng**; không reset khi token lỗi.
4. Thu hồi session/refresh token cũ theo chính sách. Nếu session store là nguồn khác DB, phải xác định rõ ranh giới giao dịch, sự kiện thu hồi và cửa sổ hiệu lực.
5. Chỉ báo thành công khi những điều kiện **bắt buộc** đã hoàn tất, không phải khi đã lên lịch một tác vụ nền có thể bị bỏ mất.

| Lỗi | Hành động an toàn |
| --- | --- |
| Token reset sai/hết hạn/đã tiêu thụ | Không đổi hash, không cấp phiên, thông báo token không dùng được |
| Password mới không đạt policy/denylist | Không thay credential, giải thích quy tắc chung |
| KDF tạo hash lỗi | Không ghi plaintext hoặc hash rỗng; trả lỗi xử lý |
| CAS không còn khớp | Không ghi đè; yêu cầu làm lại từ trạng thái mới |
| DB commit chưa xác định sau timeout | Không retry thay đổi thiếu idempotency; hòa giải trạng thái |
| Revoke token/session lỗi sau đổi password | Kích hoạt cơ chế bù trừ đã thiết kế; không tuyên bố “logout all” nếu chưa đạt |
| Gửi email thông báo lỗi sau khi commit | Không tự rollback mật khẩu đã đổi vì mail lỗi; retry thông báo qua outbox an toàn |

**Gửi email thông báo là tác dụng phụ**, khác với thao tác xác thực bắt buộc. Thiết kế nên cho phép retry email có kiểm soát mà không làm **reset token được dùng lại** hoặc **khôi phục mật khẩu cũ**.

## 15. Rate limit và resource exhaustion: lỗi 429 không phải password mismatch

Password KDF được cố ý làm tốn tài nguyên để chống dò đoán ngoại tuyến; nhưng nhiều request login cùng lúc có thể gây tải cao.

Giả sử Argon2id dùng **64 MiB** bộ nhớ danh nghĩa cho một verify. Nếu có **20 phép verify đồng thời**, riêng phần đó khoảng:

\[
20 \times 64\ \text{MiB} = 1280\ \text{MiB}.
\]

Chưa tính RAM của runtime, web worker, request body và database driver. Do đó cần:

- **Rate limiting trước KDF** theo IP tin cậy, định danh, cặp và toàn dịch vụ.
- **Semaphore/worker pool hữu hạn** để giới hạn số KDF đang chạy.
- **Request size limit**, timeouts và hàng đợi hữu hạn.
- **Allowed cost ranges** cho hash cũ và mới; không nhận tham số cực lớn.
- **Backpressure**: khi vượt ngân sách, trả 429/503 theo chính sách, không cứ chạy hết request.

### Đừng tạo kênh enumeration qua throttling

Nếu chỉ identifier có tồn tại mới tạo rate-limit counter, kẻ tấn công có thể thử vài lần rồi xem email nào nhận **429**. Nên xây dựng khóa giới hạn từ định danh đã canonicalize **trước tra cứu DB**, cả cho account tồn tại và không tồn tại, với HMAC/giới hạn cardinality khi cần.

Không lấy `X-Forwarded-For` do client tự gửi làm địa chỉ IP đáng tin. Phải dùng gateway/proxy xác minh chuỗi forwarded header.

**429** phản ánh **quá nhiều request**, không đồng nghĩa người dùng đã nhập sai password. Đừng tính một request bị chặn trước KDF là phép xác minh credential thất bại hay dùng nó để khóa cứng nạn nhân vô thời hạn.

## 16. Timing, dummy hash và thông báo lỗi nhất quán

Một tài khoản không có record có thể được từ chối nhanh hơn tài khoản thật phải chạy Argon2id. Dù UI trả cùng thông điệp, sự khác biệt **thời gian** có thể trở thành account enumeration.

Một lựa chọn là dùng **dummy password verifier** để nhánh account không tồn tại vẫn thực hiện KDF có cost phù hợp:

~~~text
Account tồn tại:
  lookup -> verify stored hash -> kiểm tra trạng thái -> kết quả

Account không tồn tại:
  lookup -> verify dummy hash -> từ chối chung
~~~

Nhưng dummy verifier **không tự bảo đảm constant-time toàn endpoint**:

- Hash legacy có cost khác Argon2id hiện hành.
- DB/cache và trạng thái account có thể có đường đi khác.
- Nhánh lỗi hash hỏng có thể bị parser từ chối sớm.
- MFA và account-locked policy có thể thay đổi thời gian hoặc status.
- Mỗi dummy verify cũng tốn RAM/CPU, tạo bề mặt DoS nếu không rate limit.

**Không dùng `sleep(random_delay)` để che mọi thứ**. Nhiễu ngẫu nhiên không loại bỏ chênh lệch có hệ thống khi đối phương có thể đo nhiều lần. Cần đo đạc bằng tài khoản thử được phép, đánh giá status/body/header/cookie/redirect và tài nguyên server.

**Chống enumeration là một mục tiêu bảo mật của error mapping**, không phải chỉ là việc dịch tất cả exception thành cùng một câu.

## 17. Logging và telemetry không được làm lộ credential

Một exception có thể chứa message, stack trace hoặc tham số có dữ liệu nhạy cảm, tùy thư viện và cách code tạo nó. Không tự gọi `logger.exception("login failed: %s", request.json)`.

| Nên ghi ở mức phù hợp | Không nên ghi |
| --- | --- |
| Mã sự kiện như `AUTH_KDF_VERIFY_ERROR` | Mật khẩu plaintext hoặc mật khẩu sau normalize |
| Loại lỗi nội bộ: mismatch, data integrity, KDF unavailable | Toàn bộ request body, password bytes |
| Request ID/correlation ID ngẫu nhiên | Session cookie, access/refresh token |
| Phiên bản chính sách và thuật toán/cost **ở mức tổng hợp** | Pepper, khóa HMAC/KDF, raw reset token |
| Lỗi DB/timeout và số retry, không kèm payload | Toàn bộ encoded verifier hoặc `str(exception)` chưa rà soát |
| p50/p95/p99 KDF và queue wait | Email + password hoặc một digest password gắn user |
| Số conflict/rehash failure/session revoke failure | URL có reset token hoặc header Authorization |

### Ví dụ sự kiện an toàn

~~~json
{
  "event": "AUTH_CREDENTIAL_INTEGRITY_ERROR",
  "request_id": "demo-request-42",
  "component": "password_verifier",
  "failure_category": "unsupported_or_malformed_format",
  "policy_revision": "example-r3"
}
~~~

**Không ghi raw exception message** nếu chưa rõ nó có chứa verifier, đường dẫn, SQL parameter hoặc plaintext không. Có thể giữ trace nội bộ đã được lọc khi cần điều tra, với quyền truy cập, retention và cơ chế redaction phù hợp.

### Một lỗi phải có hai hình thức quan sát

- **Đối với người dùng:** thông điệp an toàn, không tiết lộ chi tiết tài khoản hay credential.
- **Đối với đội vận hành:** loại lỗi đủ phân biệt để biết “password sai” hay “hash hỏng” hoặc “KDF/DB không khả dụng”.

Không đánh đổi bảo mật lấy việc debug dễ bằng cách in password; và cũng không nuốt mọi exception khiến lỗi production không thể phát hiện.

## 18. HTTP API và UX khi có exception

| Endpoint | Lỗi cần phản hồi | Trải nghiệm phù hợp |
| --- | --- | --- |
| **Đăng nhập** | Sai password hoặc account không được phép | Thông báo đăng nhập không thành công, không xác nhận email tồn tại |
| **Đăng nhập** | Dịch vụ xác thực chung gặp lỗi | Thông báo dịch vụ tạm không khả dụng, retry/backoff |
| **Đăng nhập** | Rate limit | Chờ theo hướng dẫn, không tự động retry liên tục |
| **Đăng ký** | Password mới bị denylist/không đạt chính sách | Giải thích quy tắc mật khẩu, không echo plaintext |
| **Đổi mật khẩu** | Mật khẩu hiện tại không khớp | Không thay credential; có thể yêu cầu xác minh lại |
| **Đổi mật khẩu** | Credential version đã đổi | Yêu cầu tải trạng thái/xác thực lại; không ghi đè |
| **Yêu cầu quên mật khẩu** | Email không tồn tại/không đủ điều kiện | **Cùng thông điệp** đã nhận yêu cầu xử lý theo chính sách |
| **Hoàn tất reset** | Token sai/hết hạn/dùng lại | Không thay mật khẩu; mời yêu cầu link mới |
| **Hoàn tất reset** | DB commit/thu hồi session lỗi | Không thông báo thành công giả; có đường hỗ trợ/khôi phục |

### Retry từ phía client

Không để client tự retry 10 lần một request đổi mật khẩu có thể đã commit trước timeout. Với login, retry nhiều lần còn làm tăng rate-limit và tải Argon2id. Nên:

- Dùng thông điệp rõ, không hiển thị dữ liệu nhạy cảm.
- Giới hạn số retry/backoff.
- Dùng idempotency key **ở những API có side effect** khi thiết kế cho phép, không xem key như giải pháp chung cho mọi loại thao tác.
- Sau timeout ở reset/change, xác minh trạng thái theo luồng an toàn, tránh tự dùng lại token đã tiêu thụ.

## 19. Kiểm thử exception theo bảng tình huống

Các test chỉ dùng **tài khoản, password và token giả** thuộc môi trường kiểm thử được ủy quyền. Không đưa mật khẩu thật vào log để xem lỗi.

| Ca kiểm thử | Tạo lỗi bằng cách nào? | Kết quả mong đợi |
| --- | --- | --- |
| Password sai với verifier hợp lệ | Nhập password test khác | Từ chối; không 500; không cấp session |
| Tài khoản không tồn tại | Username test chưa có | Phản hồi không lộ existence; chịu rate limit phù hợp |
| PHC Argon2id bị cắt | Bản ghi giả thiếu salt/hash | Integrity error nội bộ; từ chối, không downgrade |
| KDF cost quá lớn | Bản ghi thử có `m` vượt allowlist | Parser chặn trước cấp phát bộ nhớ quá mức |
| Hash có scheme lạ | Prefix không hỗ trợ | Không thử ngẫu nhiên scheme khác |
| Thư viện Argon2id ném lỗi verify | Dependency giả/mock lỗi | Không cấp session; có metric/alert |
| Tạo hash mới thất bại | Mock `HashingError` | Không lưu password plaintext/hash rỗng |
| Mật khẩu UTF-8 lỗi | Input test không hợp lệ | Validation an toàn, không bị sửa im lặng |
| Password không đạt denylist | Password test phổ biến | Không cập nhật credential |
| Denylist upstream timeout | Mock network timeout | Theo chính sách fail-safe, không coi “không match” |
| DB đọc timeout | Mock repository unavailable | Không giả `NOT_FOUND`, không cấp session |
| Hai request đổi mật khẩu cùng lúc | Cả hai đọc cùng version | Một CAS có thể thắng; không ghi đè mù |
| Login verify xong trong lúc reset | Reset thay credential trước cấp session | Không cấp phiên từ kết quả verify cũ |
| Rehash opportunistic lỗi | Mock DB write error | Theo chính sách, kiểm tra version mới nhất; không ghi đè |
| Token reset replay | Gửi lại challenge đã dùng | Không thay password lần hai |
| Session store revoke lỗi | Mock cache/event failure | Không tuyên bố “đăng xuất hết” khi chưa đạt |
| Rate-limit store mất kết nối | Mock Redis timeout | Bảo vệ tài nguyên KDF theo chế độ suy giảm |
| Nhiều request cùng lúc | Load test có giới hạn | Không vượt KDF concurrency/memory budget |
| Lỗi chỉ account thật | Dùng bản ghi hash hỏng trong môi trường test | Response không trở thành oracle về tồn tại account |
| Exception chứa chuỗi giả bí mật | Instrument mock exception | Log/APM/response không rò chuỗi secret marker |

### Vì sao cần fault injection?

Đường chạy bình thường hiếm khi mô phỏng đúng những tình huống như “DB commit thành công nhưng HTTP timeout”, “Redis mất kết nối giữa burst” hay “rehash xảy ra cùng reset”. Các test **mock/fault injection** nên chứng minh bất biến bảo mật: **không cấp quyền khi chưa xác minh đủ, không lưu plaintext, không làm sống lại credential cũ**.

## 20. Unit test với `pytest`: kiểm tra mapping không có fail-open

Đoạn mã sau là **minh họa cấu trúc test** cho adapter ở phần 8; khi đưa vào repository thật cần import module, tách fixture và cấu hình test phù hợp. Ví dụ không chạy trong bước soạn tài liệu này.

~~~python
# Minh họa, cần đặt trong môi trường pytest đã cài dependency.
def test_incorrect_password_does_not_authenticate():
    account = Account(
        encoded_hash=hasher.hash("demo-correct-password"),
        active=True,
        credential_version=1,
    )
    result = public_login_decision(account, "wrong-password")
    assert result is LoginOutcome.REJECT


def test_invalid_stored_hash_does_not_authenticate():
    account = Account(
        encoded_hash="invalid-hash",
        active=True,
        credential_version=1,
    )
    result = public_login_decision(account, "anything")
    assert result is LoginOutcome.REJECT


def test_missing_account_does_not_authenticate():
    result = public_login_decision(None, "anything")
    assert result is LoginOutcome.REJECT


def test_disabled_account_does_not_authenticate():
    account = Account(
        encoded_hash=hasher.hash("demo-correct-password"),
        active=False,
        credential_version=1,
    )
    assert public_login_decision(
        account, "demo-correct-password"
    ) is LoginOutcome.REJECT
~~~

Các test này **chưa chứng minh endpoint timing-safe hay an toàn production**. Cần test HTTP thật, fault injection ở KDF/DB/session store, rate limit, log redaction, concurrency và behavior nhiều node.

**Không ghi password test vào log ở CI chỉ vì đó là dữ liệu giả**: thói quen log request body trong test dễ bị sao chép sang production. Dùng marker riêng khi cần xác minh redaction và giữ ở môi trường thử có kiểm soát.

## 21. Giám sát, on-call và playbook khi lỗi thật

Đội vận hành cần biết **lỗi là bất thường ở mức nào**:

| Tín hiệu | Diễn giải có thể | Hành động |
| --- | --- | --- |
| Mismatch tăng, KDF vẫn ổn | Có thể stuffing/nhập sai hàng loạt | Xem rate limit, bot/risk telemetry, không log password |
| `INVALID_STORED_VERIFIER` tăng | Data corruption, migration/schema bug hoặc bất thường lưu trữ | Điều tra rollout, kho dữ liệu và backup, bảo vệ affected accounts |
| Lỗi cấp phát RAM KDF tăng | Work factor/concurrency vượt budget, DoS hoặc cấu hình sai | Giảm đồng thời, bật backpressure, kiểm tra hạ tầng |
| KDF unavailable ở mọi account | Lỗi thư viện/host/runtime | Fail closed, cảnh báo mức cao, rollback an toàn nếu có |
| Hash creation thất bại | Lỗi salt RNG, thư viện, memory, config hoặc I/O | Không tạo credential dang dở; điều tra theo thành phần |
| CAS conflict tăng | Race giữa login rehash, change, reset hoặc retry | Kiểm tra transaction, idempotency và event ordering |
| Reset replay/hết hạn tăng | Link cũ, email scanner, bot hoặc lỗi UX | Kiểm tra GET/POST, TTL, rate limit và phát lại |
| Session revoke thất bại | Cache/refresh store/outbox lỗi | Khắc phục, kiểm tra cửa sổ token cũ còn hợp lệ |
| 429 tăng đột ngột | Bot phân tán, rule quá chặt hoặc outage | Phân tích false positive và năng lực KDF |

### Khi phát hiện hash hỏng

1. **Không ghi đè hoặc sửa chuỗi hash bằng giá trị phỏng đoán**.
2. Xác định ảnh hưởng theo scheme, thời gian triển khai, vùng dữ liệu và phiên bản thư viện.
3. Kiểm tra log/audit đã được bảo vệ và metric; không yêu cầu người dùng gửi password cho support.
4. Nếu không thể xác minh, hướng tới **quy trình đặt lại mật khẩu có token an toàn** và biện pháp hỗ trợ phù hợp.
5. Nếu có dấu hiệu bị can thiệp hoặc dữ liệu lộ, kích hoạt phản ứng sự cố, thu hồi phiên/token và đánh giá nghĩa vụ thông báo.
6. Chỉ tiếp tục rollout sau khi test tạo/verify/rehash và rollback tương thích.

**Không trả chi tiết “password hash của bạn hỏng” cho một caller chưa được xác thực.** Một hệ thống hỗ trợ đã xác minh danh tính có thể hướng dẫn khôi phục với thông tin phù hợp quyền truy cập.

## 22. Checklist xử lý exception trong ứng dụng password hashing

- [ ] Phân biệt **verify mismatch**, **account không tồn tại**, **record hỏng**, **KDF/DB không khả dụng** và **validation lỗi**.
- [ ] Không có đường nào biến exception thành **login success** hoặc cấp session.
- [ ] Không fallback tùy tiện từ Argon2id/bcrypt/scrypt/PBKDF2 sang SHA-256 trực tiếp.
- [ ] Định nghĩa **scheme allowlist**, parser và cận trên/cận dưới các tham số KDF trước khi cấp RAM/CPU.
- [ ] Mọi password hash mới có salt riêng, work factor đã benchmark và encoded format chứa đủ metadata.
- [ ] Verify bằng thư viện đáng tin cậy; không tự so password với chuỗi hash bằng `==`.
- [ ] Có policy Unicode/byte nhất quán; kiểm tra kích thước trước KDF và không cắt password.
- [ ] Bắt exception cụ thể ở crypto adapter; outer boundary fail closed và cảnh báo lỗi không dự kiến.
- [ ] Không coi DB timeout là `NOT_FOUND`; không dùng cached account state lỗi thời để bỏ qua khóa tài khoản.
- [ ] Trả phản hồi công khai không lộ account state; đánh giá HTTP status/body/header/timing/429.
- [ ] Rate limit **trước KDF**, giới hạn concurrent Argon2id/scrypt và có backpressure khi quá tải.
- [ ] Khi tạo mật khẩu, lỗi denylist upstream không tự đồng nghĩa “password an toàn”.
- [ ] Hash creation lỗi không được lưu plaintext hoặc verifier rỗng.
- [ ] Nâng hash legacy **sau verify thành công**, dùng CAS tránh ghi đè password vừa đổi/reset.
- [ ] Login phải kiểm tra lại credential version/account state trước khi phát hành phiên.
- [ ] Reset token có TTL, một lần dùng và purpose; update credential và consume token nguyên tử.
- [ ] Đổi/reset mật khẩu thu hồi session/refresh token theo chính sách; không báo thành công giả khi revoke chưa đạt.
- [ ] Retry giới hạn, có backoff/idempotency cho side effect phù hợp; không retry mù khi commit chưa rõ.
- [ ] Không log plaintext, password bytes, encoded verifier, pepper, reset/session token hay raw exception chưa rà soát.
- [ ] Có metric và cảnh báo phân biệt mismatch với integrity/infrastructure errors, không tiết lộ bí mật.
- [ ] Test fail-open, verifier lỗi, cost độc hại, KDF OOM, DB timeout, concurrency, session revoke, log redaction và many-node.
- [ ] Có playbook xử lý verifier hỏng, lỗi migration, lộ dữ liệu, ngừng dịch vụ xác thực và khôi phục account.

## 23. Câu hỏi tự kiểm tra

1. **Vì sao `VerifyMismatchError` của Argon2id không đồng nghĩa lỗi hệ thống?** Vì nó biểu diễn một lần xác minh password không khớp, là kết quả xác thực dự kiến.
2. **Điều gì phải xảy ra nếu thư viện KDF không thể hoàn tất phép verify?** Không cấp phiên, fail closed và ghi tín hiệu vận hành an toàn.
3. **Tại sao `except Exception: return True` đặc biệt nghiêm trọng?** Vì một lỗi kỹ thuật khiến request vượt qua xác thực.
4. **Có thể thử SHA-256 để “cứu” Argon2id verifier hỏng không?** Không. Đó là fallback yếu, sai ý nghĩa scheme và tạo bề mặt downgrade.
5. **Vì sao phải kiểm tra tham số `m/t/p` trước khi verify Argon2id hash?** Để giới hạn RAM/CPU và không bị dữ liệu hash bất thường gây DoS.
6. **Khác biệt giữa `NOT_FOUND` và `UNAVAILABLE` là gì?** Một bên tra cứu thành công không có record; bên kia không thể tra cứu đáng tin cậy.
7. **Tại sao không trả 503 riêng khi chỉ verifier của một account bị hỏng?** Nó có thể làm lộ account có tồn tại; cần hợp đồng lỗi công khai không tạo oracle.
8. **Bị rate limit trước KDF có đồng nghĩa password đã được xác minh sai không?** Không. Password chưa được kiểm tra; 429 phản ánh quota.
9. **Nếu rehash lỗi sau khi password khớp, có nhất thiết phải cấm login?** Phụ thuộc policy; có thể cho phép nếu trạng thái/version được xác nhận còn hợp lệ, nhưng không được cấp phiên từ credential đã bị thay.
10. **Vì sao CAS cần khi rehash hoặc đổi password?** Để request chậm không ghi đè credential vừa được reset/đổi ở request khác.
11. **Nếu DB commit reset có thể đã thành công nhưng client timeout, có nên gửi lại y nguyên request liên tục?** Không; phải xử lý trạng thái commit chưa rõ và idempotency/token một lần dùng.
12. **Có nên log password hash hoặc exception message đầy đủ để debug không?** Không mặc định; cần phân loại lỗi bằng code, request ID, metric và dữ liệu được lọc.
13. **Password KDF thất bại có thể tự động hạ cost để server nhanh hơn không?** Không. Dùng capacity planning, rate limit và kiểm soát concurrency, không thay đổi cách verify.
14. **Lỗi ở session store sau reset có liên quan tới password hashing không?** Có ở luồng bảo mật tổng thể: đổi hash không tự thu hồi session cũ; phải có chính sách và bằng chứng revoke.

**Ghi nhớ:** **Xử lý exception** an toàn trong cài đặt password hashing là **phân biệt password không khớp với lỗi dữ liệu/hạ tầng**, **từ chối cấp quyền khi không thể xác minh**, không fallback sang thuật toán yếu, kiểm soát format/cost trước KDF, dùng transaction/CAS khi nâng cấp credential, tránh lộ trạng thái tài khoản qua response và tránh lộ password/token qua log. Argon2id, bcrypt, scrypt và PBKDF2 chỉ phát huy giá trị đầy đủ khi các nhánh lỗi cũng được thiết kế, kiểm thử và vận hành đúng.
