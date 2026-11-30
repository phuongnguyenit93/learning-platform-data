# Đổi iteration count: nâng cấp tham số password hashing an toàn

## 1. Đổi iteration count là gì?

**Iteration count** là số lượt lặp của một thuật toán dẫn xuất khóa dựa trên mật khẩu, đặc biệt thường gặp trong **PBKDF2-HMAC**. Tăng số vòng lặp làm mỗi phép tạo hoặc xác minh password verifier phải thực hiện nhiều công việc tính toán hơn. Mục đích là **tăng chi phí thử đoán mật khẩu ngoại tuyến** đối với kẻ tấn công có bản sao password hash và salt.

Ví dụ khái niệm: một hệ thống đã tạo các verifier PBKDF2-HMAC-SHA-256 với `iterations = 150000` và muốn chuyển sang `iterations = 300000`. Nếu các yếu tố khác không đổi, phần công việc tính PBKDF2 cho **một ứng viên** có thể tăng gần gấp đôi. Tuy vậy:

- Verifier cũ vẫn được tạo với **count cũ** và salt cũ.
- **Chỉ sửa trường iterations** trong database sẽ không biến derived key cũ thành derived key mới.
- Khi xác minh, phải dùng **PRF, count, salt và định dạng của từng record**.
- Sau khi xác minh mật khẩu hợp lệ, mới có thể **tạo verifier mới** từ chính mật khẩu người dùng vừa nhập, sử dụng **salt mới và count mới**.
- Đổi count làm tăng cả chi phí trên **server**, nên cần benchmark, rate limit, kế hoạch migration và rollback.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, đây là nội dung **Parameter upgrade**: điều chỉnh chi phí của cơ chế lưu mật khẩu nhưng không làm mất khả năng đăng nhập. Chủ đề liên quan tới Argon2id, bcrypt, scrypt và PBKDF2, sử dụng salt, nâng cấp verifier và bảo vệ toàn bộ luồng xác thực. Tuy nhiên, các KDF **không dùng cùng một cách biểu diễn work factor**.

> **Nguyên tắc:** Metadata của verifier là mô tả cách **nó đã được tạo**, không phải cấu hình “mong muốn hiện tại”. Hãy tách **writer policy mới** khỏi **reader policy cho bản ghi lịch sử**, rồi rehash có kiểm soát.

## 2. Tại sao phải tăng chi phí tính mật khẩu?

Khi database chứa password verifier bị lộ, attacker thường có thể thử đoán mật khẩu **ngoại tuyến**, không phải gửi mỗi ứng viên qua API đăng nhập. Vì vậy CAPTCHA, giới hạn số request hay HTTP 429 của dịch vụ không làm chậm trực tiếp các phép thử trên bản sao database.

Một hash nhanh như `SHA256(password)` trực tiếp có thể được tính rất nhanh; đây không phải cách lưu mật khẩu phù hợp. Các password KDF chuyên dụng buộc mỗi ứng viên tốn thêm công việc. Theo thời gian, năng lực phần cứng thay đổi, nên tham số công việc phải được xem xét và điều chỉnh.

~~~mermaid
flowchart TD
    A["Attacker có hash/salt đã lộ"] --> B["Thử một mật khẩu ứng viên"]
    B --> C["Tính đúng KDF, salt và cost của record"]
    C --> D{"Kết quả khớp?"}
    D -->|"Có"| E["Ứng viên có thể là mật khẩu"]
    D -->|"Không"| F["Ứng viên kế tiếp"]
    F --> C
    G["Tăng work factor ở hash mới"] -. "Tăng giá mỗi phép thử" .-> C
~~~

| Rủi ro | Tăng iterations giúp gì? | Cần thêm biện pháp nào? |
| --- | --- | --- |
| Dò đoán hash ngoại tuyến | Tăng chi phí mỗi ứng viên đối với **record đã nâng cấp** | Salt riêng, mật khẩu khó đoán và KDF phù hợp |
| Password phổ biến hoặc từng bị lộ | Kẻ tấn công vẫn có thể thử rất sớm | Password denylist, password manager |
| Credential stuffing | Một cặp password tái sử dụng có thể đúng ngay lần đầu | MFA/passkey, rate limit nhiều chiều |
| Password plaintext bị lộ trong log/RAM | Không vô hiệu bí mật đã lộ | Ngăn lộ và đổi/đặt lại password |
| Session/refresh token bị đánh cắp | Không trực tiếp giúp | Bảo vệ, xoay và thu hồi token |
| Flood API login | **Có thể tăng tải CPU** khi verify | Rate limit trước KDF và giới hạn đồng thời |

**Iteration count là hệ số chi phí thử**, không phải số bit entropy thêm vào mật khẩu. Một password có thể yếu dù số vòng rất cao.

## 3. PBKDF2 iterations không đồng nghĩa cost của bcrypt, scrypt hay Argon2id

| Thuật toán | Tham số chi phí quan trọng | Đặc tính tổng quan |
| --- | --- | --- |
| **PBKDF2-HMAC** | `iterations` hoặc `c` | Công việc PRF/HMAC tăng gần tuyến tính với số vòng |
| **bcrypt** | `cost` logarit | Công việc tăng gần theo `2^cost`; lưu ý giới hạn byte của nhiều implementation |
| **scrypt** | `N, r, p` | Chi phí CPU và bộ nhớ phụ thuộc bộ tham số; `N` thường cần thỏa điều kiện theo implementation |
| **Argon2id** | `m` (bộ nhớ), `t` (lượt), `p` (song song) | KDF memory-hard, phải xem kết hợp cả ba tham số |

Không có phép quy đổi tổng quát kiểu “300.000 vòng PBKDF2 bằng cost 12 của bcrypt” hoặc “PBKDF2 500.000 vòng bằng Argon2id t=3”. Mỗi thuật toán có cách sử dụng tài nguyên khác nhau; mức an toàn còn phụ thuộc cấu hình, triển khai, phần cứng và mô hình tấn công.

Với hệ thống mới, **Argon2id** thường là lựa chọn đáng ưu tiên đánh giá khi môi trường và yêu cầu tuân thủ cho phép; **scrypt** là một KDF dùng bộ nhớ khác. **bcrypt** và **PBKDF2** có vai trò trong nhiều hệ thống legacy hoặc hoàn cảnh tương thích. Nếu thay PBKDF2 bằng Argon2id, đó là **migration thuật toán**, không chỉ tăng iterations.

## 4. Cơ chế PBKDF2: những tham số quyết định derived key

PBKDF2 kết hợp mật khẩu, salt, một hàm PRF và số vòng để dẫn xuất giá trị có độ dài xác định.

\[
DK=\operatorname{PBKDF2}_{\mathrm{PRF}}(P,S,c,dkLen)
\]

Trong đó:

- \(P\): dữ liệu mật khẩu sau quy tắc Unicode/encoding đã định.
- \(S\): salt của **chính verifier đó**.
- \(c\): iteration count.
- \(dkLen\): độ dài derived key.
- \(\mathrm{PRF}\): hàm giả ngẫu nhiên, ví dụ HMAC-SHA-256.

Thay bất kỳ tham số nào có thể làm derived key khác. Hai lần tính cùng password nhưng khác salt là **điều đúng**, không phải lỗi dữ liệu.

~~~text
PBKDF2(P, salt_A, c=150000, PRF=HMAC-SHA-256) -> old_key
PBKDF2(P, salt_A, c=300000, PRF=HMAC-SHA-256) -> other_key

Thông thường: old_key != other_key.
~~~

Vì thế muốn xác minh một bản ghi cũ, phải tính bằng **count cũ**. Sau khi xác minh thành công, ứng dụng mới có cơ sở sử dụng plaintext vừa cung cấp để tạo verifier có count mới.

### Thời gian có tăng tỉ lệ với iterations không?

Với cùng PRF, implementation, CPU, dữ liệu và độ dài đầu ra, phần công việc PBKDF2 thường tăng gần tuyến tính:

\[
T_{\mathrm{KDF,new}}\approx
T_{\mathrm{KDF,old}}\frac{c_{\mathrm{new}}}{c_{\mathrm{old}}}.
\]

Ví dụ giả định phép verify với `200000` vòng tốn **70 ms** ở một host thử nghiệm; `400000` vòng có thể cần khoảng **140 ms cho phần KDF**. Đây chỉ là ví dụ toán học, **không phải ngưỡng bảo mật khuyến nghị**. Thời gian HTTP tổng thể còn có DB, mạng, queue và MFA, nên không nhất thiết tăng đúng tỉ lệ này.

Đồng thời, phần cứng và công cụ attacker có thể khác server. Không được kết luận attacker chậm **chính xác** cùng tỉ lệ chỉ từ benchmark trên host sản phẩm.

## 5. Verifier phải lưu lại thuật toán, salt và iterations

Một bản ghi PBKDF2 có thể có các trường:

| Thành phần | Ví dụ minh họa | Vì sao cần? |
| --- | --- | --- |
| Scheme/PRF | `pbkdf2_hmac_sha256` | Xác định công thức dùng để verify |
| Iterations | `150000` | Đúng số vòng đã dùng để tạo record |
| Salt | Byte ngẫu nhiên mã hóa base64 | Dùng lại khi verify record này; không cần bí mật |
| Derived key | Byte kết quả được mã hóa | So sánh với KDF của password được nhập |
| Unicode policy | `raw-utf8-v1` hoặc rule có phiên bản | Bảo đảm password input có cùng byte khi tạo/verify |
| Verifier revision | Số nguyên hoặc version record | Chống race khi nâng hash |
| Auth generation | Version của trạng thái xác thực | Thu hồi session/token khi bí mật bị đổi/reset |

Ví dụ định dạng mang thông tin về scheme và count:

~~~text
pbkdf2_sha256$150000$SALT_BASE64$DERIVED_KEY_BASE64
~~~

Đây chỉ là **format minh họa**, không phải chuẩn thống nhất cho mọi framework. Trong production, ưu tiên password encoder/format được thư viện hoặc tổ chức hỗ trợ; phải đọc lại byte-for-byte, không cắt hoặc tự lowercase verifier.

Một password hash **không cần có cùng count** với tất cả record khác. Việc tồn tại nhiều count trong quá trình nâng cấp là bình thường nếu reader dùng metadata chính xác.

## 6. Tách reader policy và writer policy

Một lỗi thiết kế là có duy nhất biến `PASSWORD_ITERATIONS` rồi dùng nó vừa để **tạo hash mới** vừa để **verify mọi hash cũ**. Sau khi đổi biến, ứng dụng bắt đầu tính sai formula đối với các record lịch sử.

Thay vào đó:

- **Writer policy**: scheme, PRF và target iterations cho mọi verifier **mới được tạo**.
- **Reader policy**: những scheme, phiên bản, khoảng iterations và format **được phép xác minh** trong database hiện tại.
- **Upgrade policy**: điều kiện để một verifier đã xác minh đúng được chuyển sang writer policy hiện hành.
- **Retirement policy**: thời hạn loại bỏ các record/reader legacy, cùng phương án reset cho tài khoản chưa được nâng.

~~~yaml
# CHỈ MINH HỌA CẤU TRÚC, KHÔNG phải số vòng khuyến nghị.
password_hash_policy:
  writer:
    algorithm: pbkdf2_hmac_sha256
    target_iterations: 300000
    salt_bytes: 16
    derived_key_bytes: 32
  reader:
    allowed_algorithms: [pbkdf2_hmac_sha256]
    min_iterations: 10000
    max_iterations: 1000000
    max_encoded_verifier_bytes: 512
  upgrade:
    on_successful_password_verify: true
    fresh_salt_required: true
    compare_and_swap_required: true
~~~

Các số là **dữ liệu giả để minh họa cách cấu hình**. Tổ chức phải chọn bằng hướng dẫn bảo mật được phê duyệt, inventory record thật và benchmark. Reader cần **cận trên count** vì metadata có thể bị hỏng hoặc sửa, khiến server tiêu tốn CPU không kiểm soát.

## 7. Vì sao sửa metadata DB không phải một lần nâng cấp?

~~~sql
-- PHẢN VÍ DỤ: không nâng mật khẩu bằng UPDATE như thế này.
UPDATE password_credentials
SET iterations = 300000
WHERE iterations = 150000;
~~~

Nếu derived key vẫn được tính với 150.000 vòng nhưng metadata tuyên bố 300.000 vòng, người dùng nhập **đúng mật khẩu** cũng thường không xác minh được. Server không thể giải ngược old hash ra password để tính lại.

Những ý tưởng sai tương tự:

- Tăng count trong config rồi cho rằng mọi hash đã lưu đều tự an toàn hơn.
- Dùng `PBKDF2(old_encoded_hash, new_salt, new_iterations)` và coi là verifier của mật khẩu cũ.
- Giữ derived key nhưng thay salt.
- Đổi PRF từ HMAC-SHA-1 sang HMAC-SHA-256 mà giữ derived key.
- Nếu verify bằng count cao không khớp, tùy tiện thử nhiều count khác nhau hoặc hạ xuống SHA-256 trực tiếp.

Các record phải được tạo bằng **công thức mà metadata mô tả**. Tăng count thực sự yêu cầu mật khẩu hợp lệ vừa được người dùng cung cấp, hoặc một luồng tạo mật khẩu mới được ủy quyền.

## 8. Ba chiến lược nâng cấp thông dụng

| Chiến lược | Cách thực hiện | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Opportunistic rehash khi login** | Verify count cũ, rồi hash lại plaintext vừa nhập với count mới | Nâng dần tài khoản hoạt động, ít gián đoạn | Tài khoản không đăng nhập không được nâng |
| **Hash bằng policy mới lúc đổi/reset** | Mật khẩu mới qua policy/denylist, tạo verifier với target count | Luồng dễ xác định, có salt và credential mới | Không ảnh hưởng tài khoản không đổi mật khẩu |
| **Đặt lại có kiểm soát** | Với record quá yếu hoặc không còn reader được hỗ trợ, yêu cầu tạo bí mật mới | Có thể loại bỏ legacy an toàn | Ảnh hưởng người dùng và tăng nhu cầu hỗ trợ |

Không thể **batch rehash toàn bộ database chỉ dựa trên hash cũ** mà không có plaintext. Tác vụ batch có thể thực hiện inventory, đánh dấu cần reset, thống kê tiến độ hoặc gửi thông báo — không thể tự tạo đúng verifier mới cho từng mật khẩu.

### Rehash không đồng nghĩa đổi bí mật

Nếu người dùng vẫn sử dụng cùng password, opportunistic rehash chỉ thay **cách lưu**. Nếu password đã bị lộ ở nơi khác, nâng iterations hoặc chuyển Argon2id **không làm bí mật đó trở nên bí mật trở lại**. Khi có bằng chứng lộ credential phải đổi/đặt lại password và xem xét MFA/session.

## 9. Luồng verify rồi nâng count

~~~mermaid
flowchart TD
    A["Login qua HTTPS"] --> B["Validate input + rate limit trước KDF"]
    B --> C["Đọc verifier, scheme, salt, count và versions"]
    C --> D["Giới hạn format/cost theo reader policy"]
    D --> E["Verify bằng count CŨ của record"]
    E --> F{"Mật khẩu khớp?"}
    F -->|"Không"| G["Từ chối; không nâng hash"]
    F -->|"Có"| H{"Count nhỏ hơn target?"}
    H -->|"Không"| I["Kiểm tra auth state/MFA"]
    H -->|"Có"| J["Tạo verifier mới: target count + salt mới"]
    J --> K["CAS nếu credential vẫn như lúc đọc"]
    K --> L{"Credential vẫn hợp lệ?"}
    L -->|"Đã đổi/reset"| M["Không dùng kết quả verify cũ để cấp phiên"]
    L -->|"Đúng"| I
    I --> N["Chỉ cấp session sau khi đủ điều kiện"]
~~~

Các bước:

1. Lấy scheme/count từ verifier, không từ giá trị yêu cầu do client gửi.
2. Chặn format và cost ngoài allowlist **trước khi chạy KDF**.
3. Verify bằng count và salt cũ; sai password không tạo hash mới.
4. Sau khi đúng, nếu thuộc diện nâng cấp, tạo verifier mới với **salt CSPRNG mới** và target count.
5. Cập nhật nguyên tử bằng **compare-and-swap (CAS)**, tránh ghi đè credential do request khác vừa thay.
6. Kiểm tra lại trạng thái account/auth version, hoàn tất MFA rồi mới cấp phiên.

Không đưa plaintext password vào **message queue, log hoặc job nền** để “nâng cấp sau”. Nếu không thể rehash trong request, có thể đợi lần xác minh hợp lệ khác hoặc áp dụng quy trình reset theo policy.

## 10. Rehash và đổi/reset mật khẩu có ảnh hưởng session khác nhau

| Sự kiện | Password người dùng biết | Verifier | Ảnh hưởng phiên/token |
| --- | --- | --- | --- |
| Rehash do tăng iterations | Không đổi | Salt/key/count thay đổi | Thường **không cần** thu hồi chỉ vì rehash |
| Đổi password | Đổi bí mật | Verifier mới | Thu hồi/rotate token theo chính sách |
| Reset password | Đổi bí mật qua luồng khôi phục | Verifier mới | Thu hồi phiên cũ theo chính sách |
| Credential đã lộ | Không còn an toàn | Cần tạo bí mật mới | Phản ứng sự cố và revoke khi phù hợp |

Nên tách hai loại phiên bản:

- **`verifier_revision`:** tăng khi row chứa verifier thay đổi, kể cả rehash thuần túy. Dùng để kiểm tra CAS.
- **`auth_version`:** tăng khi **quyền dùng credential cũ phải mất hiệu lực**, ví dụ đổi/reset password. Có thể dùng để kiểm tra token/session.

Nếu tăng `auth_version` chỉ vì rehash, người dùng có thể bị đăng xuất không cần thiết. Ngược lại, nếu đổi/reset mà không cập nhật cơ chế thu hồi session, token cũ có thể vẫn sống.

## 11. Python minh họa: tạo và xác minh PBKDF2 có count riêng

Ví dụ dùng `hashlib.pbkdf2_hmac()` và `hmac.compare_digest()`. Số vòng **20.000 và 40.000** được chọn để thử logic **không phải mức khuyến nghị cho production**. Trong sản phẩm thật, ưu tiên API password encoder được thư viện/framework hỗ trợ và chọn work factor bằng chính sách + benchmark.

~~~python
import base64
import binascii
import hashlib
import hmac
import secrets
from dataclasses import dataclass


SCHEME = "pbkdf2_sha256"
DEMO_OLD_ITERATIONS = 20_000
DEMO_TARGET_ITERATIONS = 40_000

# Demo parser limits, NOT production policy recommendations.
MIN_ALLOWED = 1_000
MAX_ALLOWED = 1_000_000
MAX_VERIFIER_CHARS = 256
MAX_PASSWORD_BYTES = 4096
SALT_BYTES = 16
DK_BYTES = 32


class InvalidVerifier(Exception):
    """Stored hash malformed or outside supported parameters."""


@dataclass(frozen=True)
class Pbkdf2Record:
    iterations: int
    salt: bytes
    derived_key: bytes


def to_base64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def from_base64(text: str) -> bytes:
    if not text or any(ord(ch) > 127 for ch in text):
        raise InvalidVerifier("non-ascii-base64")
    try:
        return base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InvalidVerifier("invalid-base64") from exc


def parse_verifier(encoded: str) -> Pbkdf2Record:
    if not isinstance(encoded, str) or len(encoded) > MAX_VERIFIER_CHARS:
        raise InvalidVerifier("invalid-record-length")
    fields = encoded.split("$")
    if len(fields) != 4 or fields[0] != SCHEME:
        raise InvalidVerifier("unsupported-scheme")

    count_text = fields[1]
    if (
        not count_text
        or len(count_text) > 7
        or any(ch not in "0123456789" for ch in count_text)
    ):
        raise InvalidVerifier("invalid-count")

    count = int(count_text)
    if not MIN_ALLOWED <= count <= MAX_ALLOWED:
        raise InvalidVerifier("count-outside-allowlist")
    salt = from_base64(fields[2])
    derived_key = from_base64(fields[3])
    if len(salt) != SALT_BYTES or len(derived_key) != DK_BYTES:
        raise InvalidVerifier("invalid-salt-or-key-length")
    return Pbkdf2Record(count, salt, derived_key)


def password_bytes(value: str) -> bytes:
    if not isinstance(value, str):
        raise ValueError("Password must be text")
    # Raw UTF-8 demo. Production must use the Unicode policy
    # that was used to create the actual stored record.
    encoded = value.encode("utf-8", errors="strict")
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise ValueError("Password input too large")
    return encoded


def create_verifier(password: str, iterations: int) -> str:
    if not MIN_ALLOWED <= iterations <= MAX_ALLOWED:
        raise ValueError("Unsupported iterations")
    salt = secrets.token_bytes(SALT_BYTES)
    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes(password),
        salt,
        iterations,
        dklen=DK_BYTES,
    )
    return "$".join((
        SCHEME, str(iterations),
        to_base64(salt), to_base64(derived_key),
    ))


def verify_password(password: str, stored: str) -> bool:
    record = parse_verifier(stored)  # Bound cost BEFORE KDF.
    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes(password),
        record.salt,
        record.iterations,
        dklen=DK_BYTES,
    )
    return hmac.compare_digest(candidate, record.derived_key)


def needs_upgrade(stored: str, target: int) -> bool:
    if not MIN_ALLOWED <= target <= MAX_ALLOWED:
        raise ValueError("Invalid target policy")
    return parse_verifier(stored).iterations < target


demo_password = "cum-tu-bi-mat-chi-dung-kiem-thu"
legacy = create_verifier(demo_password, DEMO_OLD_ITERATIONS)
assert verify_password(demo_password, legacy)
assert not verify_password("sai-password", legacy)
assert needs_upgrade(legacy, DEMO_TARGET_ITERATIONS)

upgraded = create_verifier(
    demo_password, DEMO_TARGET_ITERATIONS
)
assert verify_password(demo_password, upgraded)
assert not needs_upgrade(upgraded, DEMO_TARGET_ITERATIONS)
assert parse_verifier(legacy).salt != parse_verifier(upgraded).salt
~~~

**Điểm đúng của ví dụ:** mỗi hash có count và salt riêng, verify dùng count của record, có kiểm tra cận trên, sinh salt mới bằng CSPRNG và dùng `compare_digest()` cho derived key cùng định dạng/độ dài.

**Giới hạn:** format tự định nghĩa chỉ để học, parser cố ý chỉ hỗ trợ PBKDF2-HMAC-SHA-256 với salt 16 byte/derived key 32 byte. Không có database, MFA, rate limit, account state, session hoặc kiểm tra denylist/Unicode policy đầy đủ. `InvalidVerifier` là lỗi nội bộ phải **fail closed** và được giám sát; không tự fallback sang SHA-256 trực tiếp. Các số demo **không đủ để thay chính sách production**.

## 12. Chỉ rehash sau khi password khớp

Trong thiết kế tốt, hàm verify chỉ trả kết quả và **đề xuất nâng cấp**, còn việc ghi DB và phát hành session thuộc thành phần khác.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class VerifyPlan:
    matched: bool
    previous_hash: str | None = None
    proposed_hash: str | None = None


def verify_and_plan_upgrade(
    password: str, stored: str, target_iterations: int
) -> VerifyPlan:
    # Nếu verifier lỗi, tầng auth bên ngoài fail closed.
    if not verify_password(password, stored):
        return VerifyPlan(matched=False)
    if not needs_upgrade(stored, target_iterations):
        return VerifyPlan(matched=True)

    # Password vừa được chứng minh đúng với record cũ.
    new_hash = create_verifier(password, target_iterations)
    return VerifyPlan(
        matched=True, previous_hash=stored,
        proposed_hash=new_hash,
    )


plan = verify_and_plan_upgrade(
    demo_password, legacy, DEMO_TARGET_ITERATIONS
)
assert plan.matched and plan.proposed_hash is not None
assert verify_password(demo_password, plan.proposed_hash)
~~~

Khi record có scheme mới hoặc count cao hơn target, **không tự hạ count** chỉ vì policy writer vừa giảm. Với migration đa thuật toán, `needs_rehash` còn phải xét scheme/PRF/format/Unicode policy; hàm ở trên chỉ minh họa **tăng count của cùng một PBKDF2 scheme**.

## 13. CAS: ngăn rehash ghi đè password vừa reset

Hình dung hai request chạy đồng thời:

~~~text
T0: Login đọc record cũ, verifier_revision = 10.
T1: Người dùng reset password, ghi record mới revision = 11;
    auth_version cũng tăng.
T2: Login ở T0 verify xong password cũ, tạo hash mới với count cao.
T3: Nếu UPDATE không kiểm tra version, password CŨ sống lại.
~~~

Một UPDATE có điều kiện:

~~~sql
UPDATE password_credentials
SET encoded_verifier = :new_verifier,
    verifier_revision = verifier_revision + 1
WHERE user_id = :user_id
  AND verifier_revision = :observed_verifier_revision
  AND auth_version = :observed_auth_version
  AND credential_state = 'ACTIVE';
~~~

Nếu **một dòng** được cập nhật và commit, CAS thành công. Nếu **không có dòng** nào khớp, ứng dụng phải đọc lại trạng thái authoritative: có thể do một login khác rehash cùng password, có thể do user reset, account bị khóa hoặc thông tin đã đổi.

**Không cấp phiên từ một phép verify đã hoàn tất trên credential cũ nếu mật khẩu vừa bị thay ở request khác.** Nếu CAS xung đột, có thể cần xác minh lại với verifier hiện hành hoặc yêu cầu đăng nhập lại. Lỗi DB/timeout mà không biết commit đã xảy ra hay chưa cần hòa giải trạng thái, không retry ghi mù.

Rehash thuần túy có thể chỉ làm tăng `verifier_revision`; đổi/reset password mới làm tăng `auth_version` theo chính sách thu hồi phiên. Việc tách hai phiên bản giúp **nâng hash mà không vô cớ đăng xuất người dùng**.

## 14. Tài khoản không đăng nhập: làm sao xử lý hash cũ?

Nâng cấp khi đăng nhập có lợi thế là hệ thống nhận password hợp lệ đúng lúc cần tính lại KDF. Nhưng một số tài khoản có thể **không đăng nhập nhiều tháng hoặc nhiều năm** và mãi giữ iteration count cũ.

Cần một kế hoạch quản trị:

1. **Thống kê theo scheme/count**, không cần truy xuất plaintext.
2. Xác định **thời hạn hỗ trợ** những record có count thấp theo risk policy.
3. Giữ reader legacy đã được thẩm định trong giai đoạn chuyển đổi, có cận trên cost và giám sát.
4. Nếu policy không còn cho verify record cũ, dùng **luồng đặt lại mật khẩu an toàn** thay vì bí mật “mặc định”.
5. Với tài khoản quyền cao, có thể yêu cầu xác minh bổ sung hoặc đổi password sớm hơn theo threat model.
6. Chỉ loại bỏ reader legacy khi dữ liệu tương ứng đã hết hoặc có quy trình phục hồi được phê duyệt.

**Không thể batch rehash password thật chỉ từ các encoded hash.** Một công việc nền có thể kiểm kê, gửi thông báo, đánh dấu tài khoản cần khôi phục hoặc phân tích mức độ tồn tại của legacy, nhưng không thể tự dẫn xuất verifier mới đúng nghĩa nếu thiếu password.

### Có nên đòi tất cả người dùng đổi mật khẩu ngay?

Phụ thuộc mức rủi ro, trạng thái của KDF cũ, dữ liệu bị lộ và khả năng vận hành. Một đợt buộc đổi rộng có thể tạo tải support và reset token; cần bảo vệ endpoint reset khỏi account enumeration, token replay và lạm dụng. **Tăng cost** không tự đồng nghĩa credential của từng người đã bị lộ.

## 15. Chọn target iteration count theo dữ liệu, không chọn tùy ý

| Yếu tố | Câu hỏi cần trả lời |
| --- | --- |
| **Hướng dẫn bảo mật hiện hành** | Mức tối thiểu/PRF nào phù hợp với tiêu chuẩn được tổ chức áp dụng? |
| **Mô hình đe dọa** | Rủi ro DB compromise và giá trị tài khoản ra sao? |
| **Production CPU/runtime** | CPU quota, kiến trúc, crypto provider và khả năng xử lý? |
| **Tải đăng nhập** | Login/giây, burst, NAT, bot và thời gian cao điểm? |
| **Tỷ lệ rehash** | Bao nhiêu request cần **verify cũ cộng hash mới**? |
| **Latency/SLO** | p95/p99 login, change, reset và timeout chấp nhận được? |
| **KDF concurrency** | Có worker pool/semaphore và queue hữu hạn? |
| **Reader compatibility** | Mọi node đọc được count mới và format mới không? |
| **Legacy data** | Có record thấp hơn nhiều hay PRF/Unicode khác? |
| **MFA/passkey** | Có các lớp bảo vệ khác và các đường fallback yếu không? |

**Số vòng quá thấp** làm phép thử ngoại tuyến rẻ. **Số vòng quá cao** có thể làm server quá tải hoặc khiến kẻ tấn công trực tuyến gây denial of service. Một chính sách tốt cân bằng bảo mật với năng lực phục vụ, có đo và đánh giá lại định kỳ.

### Đừng chỉ có cận dưới

Nếu một encoded verifier báo `iterations = 999999999`, server không nên mù quáng chạy KDF theo đó. Dù metadata được lấy từ DB, record có thể bị hỏng do migration hoặc thao tác vận hành, và ở một số mô hình đe dọa còn có thể bị sửa.

Vì vậy reader phải giới hạn **scheme, PRF, số vòng, độ dài record, salt và derived key** trước KDF. Một record ngoài allowlist cần được xử lý **fail closed và cảnh báo**, không tự giảm iterations để “cố verify”.

## 16. Benchmark: đo KDF đơn lẻ và toàn bộ luồng đăng nhập

Benchmark được dùng để quyết định target count có phù hợp với phần cứng **thật** và tải dự kiến không.

### Thử nghiệm đơn lẻ

- Đo thời gian tạo hash và verify đúng/sai ở old count và nhiều target count ứng viên.
- Dùng mật khẩu thử, không đo bằng mật khẩu thật của người dùng.
- Chạy trên image/container và runtime/crypto backend gần production.
- Ghi PRF, phiên bản thư viện/provider, CPU/architecture, cấu hình tài nguyên và số vòng.
- Đo **phân bố**, không lấy một kết quả chạy duy nhất làm cam kết.

### Thử nghiệm tải

- Trộn login đúng/sai, account không tồn tại, login legacy cần rehash, MFA, change/reset.
- Đo **p50/p95/p99 end-to-end**, KDF duration, queue wait, throughput và timeout.
- Theo dõi CPU saturation, số KDF đang chạy, số worker bị chặn, lỗi DB và 429/503.
- Dùng load test được ủy quyền, không thử credential bị lộ vào dịch vụ người khác.
- Kiểm tra fairness của người dùng hợp lệ dùng chung NAT/IP và khả năng chịu bot phân tán.

### Tại sao đo login có rehash?

Một request có thể phải thực hiện:

~~~text
Verify old:
  PBKDF2(password, old_salt, old_iterations)

If match:
  PBKDF2(password, fresh_salt, target_iterations)
  -> conditional UPDATE
~~~

Thời gian cho đoạn KDF có thể xấp xỉ tổng hai phép tính:

\[
T_{\mathrm{migration}}
\approx T_{\mathrm{verify,old}}+T_{\mathrm{new,hash}}.
\]

Đường **login đầu tiên sau rollout** của người dùng legacy có thể chậm hơn nhiều so với lần đăng nhập sau đó. Nếu chỉ benchmark verify count mới, đội ngũ sẽ bỏ sót đỉnh tải trong giai đoạn chuyển đổi.

## 17. Rate limiting và giới hạn đồng thời

Đổi count là một phép cân bằng: tăng công việc mỗi phép thử offline nhưng cũng làm server tốn CPU hơn cho mỗi request xác minh password.

Các lớp bảo vệ:

1. **Rate limit trước KDF**: IP client xác minh từ trusted proxy, định danh canonical, cặp IP–định danh và toàn hệ thống/tenant.
2. **Bounded KDF concurrency** bằng semaphore/worker pool; không cho mọi request cùng chạy PBKDF2.
3. **Hàng đợi hữu hạn** với backpressure và timeout; không giữ password plaintext nhiều phút trong queue.
4. **Giới hạn kích thước input** và cost metadata trước phép tính.
5. **Risk-based MFA/passkey** để giảm lệ thuộc vào password, đặc biệt khi credential stuffing có thể đúng ngay lần đầu.
6. **Giám sát false positive** để tránh khóa nhầm hàng loạt người dùng hợp lệ.

### Giới hạn theo IP là chưa đủ

Botnet có thể dùng nhiều IP, trong khi hàng nghìn người dùng hợp lệ có thể ở sau cùng một NAT. Cần policy nhiều chiều và quan sát ở mức toàn dịch vụ. Không để 429 chỉ xảy ra với identifier tồn tại, bởi khác biệt đó có thể giúp attacker **liệt kê tài khoản**.

Khi hết quota trước khi verify, **không xem request đó là một lần mật khẩu sai**; chưa có phép xác minh nào được thực hiện.

## 18. Tác động đến timing side-channel và account enumeration

Trong giai đoạn migration, các tài khoản có **iteration count khác nhau** có thể có thời gian verify khác nhau. Nhánh account không tồn tại cũng có thể trả nhanh nếu bỏ qua KDF.

Một ứng dụng có thể dùng dummy verifier cho identifier không tồn tại để giảm một số chênh lệch timing, nhưng:

- Dummy hash vẫn tiêu tốn CPU và dễ bị lạm dụng nếu không rate limit.
- Dummy count không tự làm thời gian bằng tất cả record legacy.
- DB/cache, trạng thái account, MFA, redirect, cookie và HTTP status vẫn có thể khác.
- Thêm delay ngẫu nhiên **không triệt tiêu** chênh lệch có hệ thống khi attacker đo nhiều lần.

Hãy đánh giá hành vi **toàn endpoint** với account thử được phép; không cần hứa mọi request đúng một số mili giây. Đối với login thất bại, giữ thông điệp đủ chung và tránh trả riêng “tài khoản này cần nâng iterations”.

## 19. Cùng lúc đổi PRF, thuật toán hoặc Unicode policy

Tăng iteration count trong **cùng một scheme PBKDF2-HMAC-SHA-256** khác với các migration lớn hơn:

| Thay đổi | Vì sao phức tạp hơn? |
| --- | --- |
| PBKDF2-HMAC-SHA-1 legacy → PBKDF2-HMAC-SHA-256 | Đổi PRF và công thức dẫn xuất, không chỉ count |
| PBKDF2 → Argon2id | Đổi thuật toán, cost structure, định dạng và tài nguyên |
| bcrypt → PBKDF2/Argon2id | Phải hiểu bcrypt prefix, cost và hành vi password dài legacy |
| raw UTF-8 → NFC | Có thể đổi **bí mật hiệu lực**; cần version input policy |
| Thêm hoặc xoay pepper | Đổi pipeline cryptographic preprocessing/secret handling |
| Đổi format DB/schema | Reader/ORM có thể không hiểu verifier mới hoặc cắt dữ liệu |

Nếu migration tổng thể đã được phê duyệt, có thể chuyển trực tiếp từ PBKDF2 count cũ sang preferred scheme mới **sau verify hợp lệ**, thay vì tăng count PBKDF2 rồi lại chuyển thuật toán. Nhưng phải có **reader tương thích trước**, test format legacy, cost bounds và rollback rõ ràng.

**Không suy thuật toán từ độ dài field** và không thử lần lượt mọi KDF để “cứu” hash lạ. Dùng metadata được quản trị và allowlist các format thật sự tồn tại.

## 20. Triển khai nhiều node và rollback

Một hệ thống có nhiều phiên bản code có thể gặp lỗi nếu writer mới tạo hash với count mới nhưng reader cũ **hardcode count** hoặc giới hạn tối đa thấp hơn.

~~~mermaid
sequenceDiagram
    participant R as Reader các node
    participant W as Writer mới
    participant D as Credential DB
    Note over R,W: 1. Bật reader biết count old và new
    R->>D: Verify theo metadata trong record
    Note over R,W: 2. Canary writer với target count mới
    W->>D: Tạo verifier với salt/count mới
    Note over R,W: 3. Kiểm tra rollback và mở rộng
    R->>D: Verify được cả hash cũ và mới
~~~

Quy trình triển khai:

1. Inventory các service đăng ký, login, đổi và reset password; xác định package/runtime và DB schema.
2. Mở reader hỗ trợ **cả count cũ và count mới** trong resource policy.
3. Kiểm tra mọi node và **artifact rollback** có thể xác minh record sắp được writer tạo.
4. Canary writer target count, theo dõi lỗi xác minh và tài nguyên.
5. Nâng dần tài khoản khi login hợp lệ bằng CAS.
6. Theo dõi tỷ lệ legacy và định nghĩa ngày bỏ reader cũ.

**Rollback an toàn** có thể là ngừng tạo hash mới nhưng **giữ reader biết format mới**. Không “rollback” bằng cách sửa iterations trong DB, giảm cost hàng loạt hoặc khôi phục mật khẩu trước đó.

### Trường hợp reader cũ vẫn hiểu count mới

Nếu reader thật sự lấy count từ record và không giới hạn thấp hơn, việc tăng count có thể **không đòi đổi code parser**. Nhưng đây là điều phải **kiểm thử**, không thể đoán từ tên thuật toán hoặc việc hash vẫn trông giống nhau.

## 21. Metrics: biết tài khoản nào đã được nâng mà không log password

| Chỉ số/bằng chứng | Mục đích |
| --- | --- |
| Số verifier theo scheme/iteration bucket | Tiến độ nâng cấp |
| Writer policy revision theo node/region | Phát hiện nơi vẫn tạo count cũ |
| Reader allowlist/cost validation errors | Phát hiện record sai hoặc policy drift |
| Needs-rehash rate | Khối lượng login cần tính thêm KDF |
| CAS success/conflict/unknown commit | Chất lượng logic ghi cạnh tranh |
| KDF p50/p95/p99, throughput | Độ trễ và năng lực phục vụ |
| CPU/queue wait/KDF concurrency | Tình trạng quá tải |
| Login 401/429/503 | Tác động UX và nguy cơ lạm dụng |
| Tỷ lệ password reset/reauth | Những tài khoản cần khôi phục |
| Session revoke tests khi đổi/reset | Đảm bảo xử lý đúng auth generation |

Chỉ cần ghi **metadata ở mức cần thiết** như scheme/count/revision, event category và request ID. Không ghi plaintext, byte password, derived key, encoded verifier đầy đủ, pepper, reset/session token hoặc body request vào APM/log.

**Một triển khai thành công không đồng nghĩa 100% hash cũ đã được nâng.** Cần phân biệt **writer policy đã đổi** với **tỷ lệ record thực sự ở target count**.

## 22. Bảng lỗi thường gặp và cách xử lý

| Tình huống | Hành động an toàn |
| --- | --- |
| Record có count hợp lệ nhưng thấp hơn target | Verify cũ, sau đó rehash khi password đúng |
| Người dùng nhập sai password | Không nâng hash và không cấp session |
| Metadata cost bị hỏng | Fail closed, cảnh báo; không đoán count |
| Record có cost cực lớn | Từ chối trước KDF và kích hoạt recovery phù hợp |
| Hash library không khả dụng/OOM | Không cấp quyền; xử lý lỗi hạ tầng |
| New hash creation lỗi | Không lưu hash rỗng hoặc plaintext, không tự hạ cost |
| CAS trượt do rehash đồng thời | Đọc lại state, verify nếu cần |
| CAS trượt do đổi/reset | Không ghi đè, không cấp session dựa trên generation cũ |
| DB commit chưa rõ sau timeout | Không retry mù; xác định authoritative state |
| Node cũ không đọc count mới | Dừng writer rollout, giữ reader tương thích |
| Latency tăng quá SLO | Giảm concurrency rehash, scale capacity hoặc điều chỉnh rollout |
| Password bị lộ trước đó | Buộc đổi/thu hồi bí mật và phiên theo chính sách |

Lỗi KDF/hạ tầng **không phải password mismatch**. Tầng application có thể dùng response công khai an toàn (401 chung hoặc 503 cho sự cố chung tùy policy) nhưng phải giữ phân loại nội bộ và tránh tạo kênh **account enumeration**.

## 23. Kiểm thử trước khi đổi count

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Verifier count cũ | Đúng password verify thành công, sai password thất bại |
| Verifier count mới | Tạo và verify đúng bằng policy mới |
| Salt mới | Hai lần tạo hash cùng password có salt khác |
| Chỉ sửa trường iterations | Không tự tạo được derived key hợp lệ |
| Needs-upgrade | Dưới target → cần nâng; đã đạt target → không |
| Count cao hơn target | Không tự động downgrade |
| Record malformed | Fail closed và cảnh báo không chứa secret |
| Iterations ngoài allowlist | Từ chối trước khi KDF chiếm tài nguyên |
| Unicode/password dài | Encode nhất quán; không tự truncate |
| Scheme/PRF legacy | Chỉ reader được phê duyệt mới dùng |
| Rehash sau login sai | Không phát sinh hash mới |
| Rehash sau login đúng | Tạo hash mới với salt/target count |
| Hai login cùng rehash | CAS xử lý xung đột; không ghi đè mù |
| Login đồng thời reset | Không cấp session từ mật khẩu cũ |
| Rollback reader | Vẫn verify được record mới đã phát hành |
| Load đồng thời | p95/p99/CPU/queue trong ngân sách |
| Account không tồn tại | Không lộ trạng thái qua HTTP/timing/429 |
| Logging và telemetry | Không lộ plaintext/derived key |

### Ví dụ test Python cho cơ chế nâng count

~~~python
# Dùng các hàm ở phần 11 và 12; chỉ là ví dụ unit test.
def test_rehash_preserves_password():
    password = "cum-tu-test-khong-dung-that"
    old = create_verifier(password, DEMO_OLD_ITERATIONS)
    decision = verify_and_plan_upgrade(
        password, old, DEMO_TARGET_ITERATIONS
    )
    assert decision.matched
    assert decision.proposed_hash is not None
    assert verify_password(password, decision.proposed_hash)
    assert not needs_upgrade(
        decision.proposed_hash, DEMO_TARGET_ITERATIONS
    )


def test_wrong_password_does_not_trigger_upgrade():
    old = create_verifier(
        "password-chinh-xac-test", DEMO_OLD_ITERATIONS
    )
    result = verify_and_plan_upgrade(
        "sai-password", old, DEMO_TARGET_ITERATIONS
    )
    assert not result.matched
    assert result.proposed_hash is None


def test_metadata_change_is_not_rehash():
    password = "password-test-metadata"
    old = create_verifier(password, DEMO_OLD_ITERATIONS)
    fields = old.split("$")
    fields[1] = str(DEMO_TARGET_ITERATIONS)
    changed_only_metadata = "$".join(fields)
    assert not verify_password(password, changed_only_metadata)


def test_maliciously_large_count_is_blocked():
    old = create_verifier(
        "password-test-cost", DEMO_OLD_ITERATIONS
    )
    fields = old.split("$")
    fields[1] = "9999999"
    modified = "$".join(fields)
    try:
        verify_password("password-test-cost", modified)
    except InvalidVerifier:
        pass
    else:
        raise AssertionError("Unsafe iteration count was allowed")
~~~

Các test trên **chưa được chạy trong bước soạn tài liệu**. Trong dự án thật, thêm integration tests với DB/transaction, multi-node, session, MFA, lỗi KDF/Redis, dữ liệu legacy thực tế đã được ẩn danh và các bản build thư viện cũ.

## 24. Tình huống thực tế: tăng iteration count cho ứng dụng nhiều tài khoản

**Bối cảnh giả định:** Một ứng dụng có hàng trăm nghìn tài khoản PBKDF2-HMAC-SHA-256, salt riêng và nhiều count lịch sử. Nhóm bảo mật đã chọn target count mới cao hơn sau benchmark. Một số người dùng đăng nhập hằng ngày, số khác không truy cập trong thời gian dài.

### Cách làm dễ gây sự cố

1. Chỉ thay `PASSWORD_ITERATIONS` trong môi trường và dùng nó để verify mọi record.
2. Các verifier cũ không khớp, người dùng bị khóa ngoài hệ thống.
3. Đội hỗ trợ cố sửa `iterations` trong bảng DB, làm metadata sai thêm.
4. Team deploy lại code cũ nhưng không biết writer mới đã tạo nhiều record count cao.
5. Rehash sau login ghi đè một reset đồng thời vì SQL thiếu CAS.

### Cách triển khai có thể kiểm chứng

1. **Khảo sát** schema, PRF, count, salt, encoding/Unicode và các thuật toán còn lưu.
2. **Chọn target** từ threat model, yêu cầu và benchmark trên image production.
3. **Phân tách reader/writer**; reader verify theo count của record và kiểm tra allowlist.
4. **Triển khai reader tương thích trước** writer, thử rollback ngay từ staging.
5. **Canary hash mới** cho registration/change/reset, theo dõi lỗi và tải.
6. **Nâng khi login thành công**: verify count cũ → hash với salt/count mới → CAS.
7. **Không hồi sinh password cũ** nếu gặp reset đồng thời; recheck trạng thái trước session.
8. **Giới hạn concurrency và rate limit**; theo dõi p95/p99, CAS conflicts và tỷ lệ hash còn legacy.
9. **Tài khoản dormant** được xử lý theo thời hạn reader policy và reset bảo mật nếu cần.
10. **Kết thúc migration** khi đã đạt tiêu chí phạm vi, reader legacy không còn cần hoặc recovery đã sẵn sàng.

**Kết quả mong đợi:** hash mới dùng target count; người dùng với hash cũ vẫn có thể đăng nhập hợp lệ trong thời gian chuyển đổi; không có thay đổi password bị ghi đè; và mức tải tăng nằm trong ngân sách đã phê duyệt.

## 25. Những hiểu nhầm thường gặp

**“Tăng config iterations là đã nâng mọi hash cũ.”** Sai. Các record cũ vẫn giữ cost mà chúng được tạo.

**“Cứ UPDATE field iterations trong database là xong.”** Sai. Derived key cũ sẽ không còn tương ứng công thức verify.

**“Tăng gấp đôi iterations làm password tăng gấp đôi entropy.”** Sai. Đây là hệ số chi phí, không đổi mật khẩu người dùng.

**“PBKDF2 iterations giống bcrypt cost hoặc Argon2id t.”** Sai. Các tham số có ý nghĩa tài nguyên khác nhau.

**“Có thể nâng verifier bằng cách băm lại hash đang lưu.”** Không tạo ra verifier thông thường tương ứng password gốc.

**“Verifier không cần lưu count vì server có policy hiện tại.”** Sai. Dữ liệu lịch sử có nhiều tham số khác nhau.

**“Count càng cao càng an toàn, không cần benchmark.”** Sai. Còn SLO, CPU, availability và nguy cơ DoS.

**“Khi record cost quá lớn, thử verify với count nhỏ để tránh OOM.”** Sai. Đó là sai công thức và fallback không kiểm soát.

**“Một lần opportunistic rehash nghĩa là người dùng đổi mật khẩu.”** Không. Có thể chỉ đổi cách lưu, không đổi bí mật.

**“Nếu CAS trượt thì cứ ghi lại cho thành công.”** Nguy hiểm. Có thể password vừa bị reset ở request khác.

**“MFA và rate limit không liên quan tới iterations.”** Sai. Chúng chống stuffing/online guessing và bảo vệ tài nguyên khi KDF nặng hơn.

**“Tài khoản không login vẫn tự được rehash.”** Sai. Cần password hợp lệ hoặc quy trình tạo bí mật mới.

**“Rollback chỉ cần quay về code cũ.”** Không luôn đúng. Code cũ có thể không hỗ trợ count/format đã được writer mới phát hành.

**“Tăng count sửa được plaintext password từng lộ.”** Sai. Phải thay bí mật, có thể revoke session và MFA theo sự cố.

## 26. Checklist triển khai đổi iteration count

- [ ] Xác định thuật toán đúng: PBKDF2 iterations, bcrypt log-cost, scrypt N/r/p, Argon2id m/t/p.
- [ ] Thống kê các record theo scheme, PRF, count, salt, input/Unicode policy và format.
- [ ] Chọn target count theo hướng dẫn hiện hành, threat model và benchmark, không copy số demo.
- [ ] Tách reader policy cho legacy và writer policy cho hash mới.
- [ ] Lưu chính xác scheme/PRF/iterations/salt/derived key của từng verifier.
- [ ] Chặn format lỗi, count quá lớn hoặc ngoài allowlist trước khi tính KDF.
- [ ] Không sửa field iterations của hash cũ hoặc hash lại encoded verifier.
- [ ] Khi verify, luôn sử dụng count/salt của record cũ.
- [ ] Chỉ rehash khi password khớp, với count mới và salt CSPRNG mới.
- [ ] Không đưa password plaintext vào queue/job hoặc log để rehash sau.
- [ ] Dùng CAS trên verifier revision và kiểm tra auth version/state trước cấp phiên.
- [ ] Không hồi sinh password cũ khi request reset/đổi diễn ra đồng thời.
- [ ] Rehash thuần túy không mặc định thu hồi session; đổi/reset phải kiểm soát token.
- [ ] Triển khai reader biết count mới trước khi writer phát hành record mới.
- [ ] Kiểm thử binary rollback và khả năng đọc các record mới đã tạo.
- [ ] Benchmark verify đơn và verify cũ + hash mới ở tải nhiều request đồng thời.
- [ ] Rate limit trước KDF, giới hạn concurrency và queue, đo p95/p99/CPU.
- [ ] Không trả lỗi khác nhau làm lộ account state, count/PRF hoặc trạng thái migration.
- [ ] Có chiến lược cho tài khoản dormant và thời hạn hỗ trợ cost legacy.
- [ ] Test mismatch, metadata sửa sai, malformed verifier, race, Unicode và sự cố hạ tầng.
- [ ] Theo dõi progress, needs-rehash, CAS conflicts, drift và resource saturation.
- [ ] Nếu password đã lộ, yêu cầu **đổi bí mật**, không chỉ rehash.

## 27. Câu hỏi tự kiểm tra

1. **Iteration count là tham số nổi bật của thuật toán nào?** PBKDF2-HMAC; các thuật toán khác có work factor riêng.
2. **Vì sao không thể chỉ thay số vòng trong DB?** Derived key được tính bằng công thức với count cũ, nên count mới không tương ứng.
3. **Muốn verify PBKDF2 hash cũ sau khi tăng policy writer thì dùng count nào?** Count được lưu trong hash cũ.
4. **Khi nào được phép rehash với count mới?** Sau verify password hợp lệ hoặc ở luồng tạo/đổi/reset mật khẩu được ủy quyền.
5. **Có nên tạo salt mới khi rehash không?** Có, dùng CSPRNG cho verifier mới; salt cũ dành cho record cũ.
6. **Tăng gấp đôi iterations có làm tăng gấp đôi độ khó đoán của password về entropy không?** Không. Nó tăng công việc tính mỗi phép thử trong những điều kiện so sánh nhất định.
7. **Vì sao cần cận trên iterations?** Ngăn record bất thường làm CPU bị chiếm quá lâu.
8. **Vì sao benchmark đường login legacy?** Vì có thể chạy cả KDF xác minh cũ và KDF tạo hash mới trong một request.
9. **Opportunistic rehash có mặc định logout người dùng không?** Không; thường không đổi bí mật. Đổi/reset mới cần áp chính sách session.
10. **CAS giúp tránh điều gì?** Không ghi đè password mới bằng kết quả rehash từ password cũ.
11. **Nếu CAS trượt vì reset, có được phát session bằng kết quả verify trước reset không?** Không; phải kiểm tra lại credential/auth state hoặc yêu cầu xác thực lại.
12. **Vì sao rate limit nhiều chiều vẫn cần khi iterations cao?** Bảo vệ server khỏi online abuse và credential stuffing mà một cặp có thể đúng ngay lần đầu.
13. **Tại sao không thể batch rehash tất cả record dormant chỉ từ database?** Password KDF không thể đảo ngược để lấy plaintext.
14. **Đổi PBKDF2 sang Argon2id là đổi iterations hay đổi thuật toán?** Đổi thuật toán, cần migration format và cost riêng.
15. **Nếu password plaintext từng bị lộ, chỉ nâng count đã đủ chưa?** Không. Phải đổi/thu hồi bí mật, xử lý token và sự cố phù hợp.

**Ghi nhớ:** **Đổi iteration count** tăng chi phí thử đoán ngoại tuyến đối với **verifier đã được tạo hoặc nâng cấp**. Đừng sửa một con số trong record cũ: **verify bằng iterations/salt/PRF đã lưu**, sau đó tạo hash mới từ password hợp lệ với **target count và salt mới**, cập nhật nguyên tử bằng **CAS** và kiểm tra trạng thái trước cấp session. Hãy **triển khai reader trước writer**, benchmark login/rehash, giới hạn tải KDF và chuẩn bị lộ trình tài khoản legacy. Iterations là **tham số chi phí**, không thay thế mật khẩu khó đoán, KDF đúng cách, denylist, MFA, rate limit hoặc quản lý phiên.
