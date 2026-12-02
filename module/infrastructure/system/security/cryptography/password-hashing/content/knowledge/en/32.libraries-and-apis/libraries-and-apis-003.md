# API xác minh mật khẩu: dùng thư viện đúng cách và thiết kế luồng đăng nhập an toàn

## 1. API xác minh giải quyết vấn đề gì?

**API xác minh mật khẩu** (*password verification API*) là giao diện kiểm tra xem mật khẩu ứng viên do người dùng cung cấp có khớp **password verifier đã lưu** hay không. Ở mức thư viện, nó thường có hình thức `verify(stored_hash, candidate)`, `checkpw(candidate_bytes, stored_hash)` hoặc hàm dẫn xuất khóa kết hợp phép so sánh an toàn. Ở mức ứng dụng, việc xác minh này là **một bước** trong login, đổi mật khẩu, reset mật khẩu và nâng cấp hash — không phải toàn bộ quy trình xác thực.

Trong chương **Thư viện và API** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là hiểu cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

Ví dụ, database lưu:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

Đây là **định dạng minh họa**, không phải một verifier hợp lệ vì phần trong dấu ngoặc nhọn chỉ là placeholder. Khi đăng nhập, ứng dụng **không tạo hash mới với salt ngẫu nhiên rồi so hai chuỗi**. Nó gọi API `verify` với **verifier cũ**, để thư viện đọc đúng thuật toán, salt và cost đã mã hóa trong bản ghi; sau đó mới quyết định có cần tạo verifier mới hay không.

> **Quy tắc:** *Xác minh bằng thông số được lưu; tạo verifier mới bằng chính sách hiện hành.* Đừng thay hash mật khẩu bằng SHA-256/MD5 trực tiếp, đừng tin thuật toán do client chọn và đừng coi `verify=True` là đã đủ để cấp session.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **password hashing**, **password verification**, **rehash/migration** và **endpoint đăng nhập**.
2. Dùng đúng API Argon2id `PasswordHasher.verify`, bcrypt `checkpw`, và xác minh scrypt/PBKDF2 bằng metadata có kiểm soát.
3. Diễn giải đúng **MATCH, MISMATCH, ERROR**; không coi verifier hỏng hoặc provider lỗi là sai mật khẩu.
4. Kiểm soát thuật toán, tham số cost, định dạng, độ dài và bộ nhớ để tránh **KDF DoS** từ metadata hỏng hoặc request tự động.
5. Thiết kế API HTTP chống **account enumeration**, brute force, credential stuffing và rò rỉ dữ liệu qua log.
6. Thực hiện **rehash sau khi verify thành công**, quản lý xung đột DB và di trú các thuật toán cũ.
7. Kiểm thử password API trên nhiều thuật toán, phiên bản, Unicode, concurrency, dữ liệu hỏng và rủi ro timing.

## 2. Hai tầng API phải tách biệt

Tên gọi “API xác minh” có thể chỉ **API thư viện password KDF** hoặc **HTTP API ứng dụng xác thực**. Nhầm hai tầng thường dẫn tới việc biến kết quả của KDF thành quyền truy cập ngay lập tức.

| Tầng | Ví dụ giao diện | Đầu vào | Đầu ra | Điều **không** tự làm |
| --- | --- | --- | --- | --- |
| **Password KDF library** | `PasswordHasher.verify(stored, candidate)` | Verifier đã lưu và mật khẩu nhập | Khớp, không khớp hoặc lỗi format | MFA, rate limit, account policy, session |
| **Verifier adapter nội bộ** | `verify_password(record, candidate)` | Verifier + metadata tin cậy + input đã giới hạn | `MATCH/MISMATCH/ERROR`, `needs_rehash` | Quyết định đăng nhập cuối cùng |
| **Auth service** | `authenticate(identifier, password, context)` | Request và risk signals | Kết quả các bước xác thực / step-up | Tự chứng minh challenge/MFA bằng mật khẩu |
| **HTTP endpoint** | `POST /v1/auth/login` | Payload HTTPS + cookies/headers cần thiết | Response công khai, session sau chính sách | Tiết lộ internal verifier, salt, cost, trạng thái tồn tại account |

**Password verifier** là dữ liệu như Argon2id PHC, bcrypt modular-crypt hay record chứa salt/iterations/digest cho PBKDF2/scrypt; nó **không phải mật khẩu có thể giải mã ngược**. Thư viện so khớp ứng viên bằng phép tính được tham số hóa, không “giải mã hash”.

### 2.1. Điểm dữ liệu đi qua trong một request

```mermaid
flowchart TD
    A["Client gửi identifier và password qua HTTPS"] --> B["Validate input và rate limit sớm"]
    B --> C["Tra account hoặc dummy verifier theo policy"]
    C --> D["Đọc thuật toán, salt, cost từ stored verifier"]
    D --> E["Verifier adapter: MATCH / MISMATCH / ERROR"]
    E --> F{"Password khớp và account hợp lệ?"}
    F -- "Không" --> G["Lỗi đăng nhập chung; audit đã lọc"]
    F -- "Có" --> H["MFA/step-up nếu cần"]
    H --> I{"Mọi yếu tố và policy đều đạt?"}
    I -- "Không" --> J["Từ chối/chờ bước xác thực bổ sung"]
    I -- "Có" --> K["Tạo và commit session an toàn"]
    E -. "Nếu MATCH + cost cũ" .-> L["Rehash an toàn theo policy, CAS DB"]
    K --> M["Thông báo kết quả đúng trạng thái"]
```

Rehash có thể được thực hiện theo transaction riêng hoặc trong luồng được tổ chức phù hợp. Điều bắt buộc là **chỉ rehash một password đã verify đúng**, không biến lỗi rehash thành lý do bỏ qua MFA và không ghi đè verifier vừa được đổi bởi request khác.

## 3. Khác biệt giữa `hash`, `verify` và `check_needs_rehash`

### 3.1. Tạo verifier khi đặt mật khẩu mới

Khi người dùng đăng ký, đổi hoặc reset mật khẩu thành công, ứng dụng sử dụng API tạo hash của thư viện:

```text
candidate_password  +  fresh random salt  +  approved KDF params
                                |
                                v
                      self-describing verifier
                                |
                                v
                       store in database
```

Ví dụ Argon2id thường lưu **PHC string** chứa tên thuật toán, version, bộ nhớ `m`, số pass `t`, parallelism `p`, salt và digest. Những trường này không cần giấu như plaintext password, nhưng **toàn bộ verifier là dữ liệu nhạy cảm**, vì kẻ có được nó có thể thử mật khẩu ngoại tuyến.

**Không tạo salt thủ công nếu thư viện đã cung cấp generator an toàn**, trừ khi có lý do và contract đã kiểm tra. Salt phải ngẫu nhiên/riêng cho mỗi verifier, không dùng chung hoặc xuất phát từ user ID/timestamp.

### 3.2. Xác minh bằng verifier cũ

Khi login:

```text
stored_hash = database.password_hash
candidate   = input password qua HTTPS

MATCH? = KDF_LIBRARY.verify(stored_hash, candidate)
```

Không được làm:

```python
# SAI về logic: hash() tạo salt mới, nên hash_new thường khác stored_hash
if password_hasher.hash(candidate) == stored_hash:
    authenticated = True

# SAI về bảo mật khi dùng password do người chọn:
if hashlib.sha256(candidate.encode()).hexdigest() == stored_hash:
    authenticated = True
```

Đoạn thứ nhất so sánh hai hash có salt khác nhau; đoạn thứ hai bỏ qua password KDF chậm/memory-hard nếu `stored_hash` là hash nhanh. Nếu hệ thống có định dạng cũ dùng PBKDF2/scrypt, phải **dẫn xuất bằng đúng salt, cost và thuật toán của bản ghi** và so kết quả bằng hàm so sánh phù hợp; không thay ngay bằng chính sách mới trong lúc verify.

### 3.3. Rehash khác verify

Sau khi một mật khẩu được chứng minh đúng với verifier cũ, ứng dụng có thể phát hiện thông số hiện tại đã cũ:

- Argon2id từng dùng `m/t/p` thấp hơn policy hiện hành.
- bcrypt legacy có cost quá thấp hoặc cần di trú sang Argon2id.
- PBKDF2/scrypt cũ cần chuyển sang format có metadata đầy đủ.
- Chính sách lưu trữ thêm version/pepper đã thay đổi.

**Rehash** nghĩa là tạo *một verifier mới từ mật khẩu rõ vừa được xác minh* bằng salt mới và policy mới, sau đó **ghi có điều kiện** vào DB. Không thể “nâng cost” bằng cách sửa con số `m=...`, `t=...` hoặc iterations trong chuỗi hash cũ.

## 4. Contract nên có của verifier adapter

Không nên để mọi endpoint tự bắt các exception và suy diễn thông điệp trả về. Một **verifier adapter** tập trung có thể chuẩn hóa kết quả:

```text
VerifyResult {
    status: MATCH | MISMATCH | ERROR
    needs_rehash: boolean    # chỉ có ý nghĩa sau MATCH
    error_class?: enum       # chỉ cho audit/operator, KHÔNG ra client
}
```

| Trạng thái | Ý nghĩa | Hành động nội bộ | Phản hồi công khai |
| --- | --- | --- | --- |
| `MATCH` | Mật khẩu ứng viên khớp verifier được hỗ trợ | Kiểm tra account policy, MFA và session; có thể rehash | Không trả “thành công” trước khi hoàn tất các bước khác |
| `MISMATCH` | Verifier hợp lệ, password không khớp | Tăng bộ đếm/risk signal, audit | Lỗi đăng nhập **chung** |
| `ERROR` | Format hỏng, thuật toán không hỗ trợ, tham số quá tải, DB/KMS lỗi hoặc thư viện lỗi | Alert, phân loại lỗi, recovery; không bỏ qua | Lỗi an toàn theo policy, không tiết lộ hash/thuật toán/account |

**Không coi `ERROR` là `MISMATCH` trong vận hành**. Cả hai có thể cần **cùng thông điệp công khai** để chống enumeration, nhưng hệ thống phải có telemetry khác nhau để nhận ra triển khai hỏng/đường di trú lỗi. Ngược lại, **không coi `ERROR` là match** để giữ “khả dụng”.

### 4.1. Trước khi gọi KDF, kiểm tra cái gì?

- **Input password:** kiểu dữ liệu, giới hạn kích thước **byte**, không nhận object/danh sách cực lớn; quy tắc UTF-8/Unicode phải nhất quán với lúc tạo verifier.
- **Stored verifier:** format và version được cho phép; độ dài, ký tự encoding, các trường bắt buộc và chữ ký/cấu trúc nếu format có hỗ trợ.
- **Resource bounds:** bộ nhớ, iterations, parallelism, cost, `N/r/p` của scrypt; không chạy tham số bất hợp lý chỉ vì chuỗi lưu nói vậy.
- **Nguồn dữ liệu:** verifier phải đến từ **storage được server quản lý**, không phải giá trị `hash` do client gửi kèm form.
- **Concurrency:** rate limiter, quota theo account/nguồn/flow, và semaphore/queue giới hạn số KDF song song.
- **Lỗi**: format không hợp lệ không được dẫn đến fallback sang SHA-1/MD5 hay một thuật toán yếu khác để “thử may”.

Chính sách cho **legacy verifier** và giới hạn chi phí cần quyết định trước, có kiểm thử dữ liệu thực được cấp quyền. Không tự từ chối tất cả hash cũ chỉ vì khác policy mới: hãy có chiến lược di trú có kiểm soát.

## 5. Argon2id: API `PasswordHasher.verify` của Python

Một lựa chọn thường dùng khi không có ràng buộc đặc biệt là **Argon2id** với thư viện uy tín. Ví dụ Python dùng `argon2-cffi`, trong đó `PasswordHasher.hash` sinh salt, `verify` đọc tham số từ encoded verifier và `check_needs_rehash` so với cấu hình đang dùng.

### 5.1. Ví dụ độc lập minh họa hash, verify, rehash

```bash
pip install argon2-cffi
```

```python
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Thông số MINH HỌA; production phải benchmark và theo policy.
CURRENT_HASHER = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB mỗi lần xử lý theo thư viện.
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


class Status(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    ERROR = "error"


@dataclass(frozen=True)
class VerifyResult:
    status: Status
    needs_rehash: bool = False
    error_class: str | None = None


def verify_argon2id(candidate: str, stored: str) -> VerifyResult:
    # Hàm này chỉ minh họa adapter. Ở production phải có bộ
    # prevalidate format/version/m,t,p và resource bounds TRƯỚC KDF.
    if not isinstance(candidate, str) or not isinstance(stored, str):
        return VerifyResult(Status.ERROR, error_class="bad_input_type")
    if len(candidate.encode("utf-8")) > 4096:
        return VerifyResult(Status.ERROR, error_class="input_too_large")
    if len(stored) > 512 or not stored.startswith("$argon2id$"):
        return VerifyResult(Status.ERROR, error_class="bad_or_unsupported_hash")

    try:
        matched = CURRENT_HASHER.verify(stored, candidate)
    except VerifyMismatchError:
        return VerifyResult(Status.MISMATCH)
    except (InvalidHashError, VerificationError):
        # Có thể do encoded hash không hợp lệ hoặc lỗi xác minh.
        # Không ghi candidate hoặc stored ra log.
        return VerifyResult(Status.ERROR, error_class="verifier_failure")

    if not matched:
        return VerifyResult(Status.MISMATCH)

    try:
        rehash = CURRENT_HASHER.check_needs_rehash(stored)
    except (InvalidHashError, VerificationError, ValueError):
        # Hash đã verify nhưng metadata không thể đánh giá; xử lý
        # minh bạch ở policy nội bộ, không trả "mật khẩu sai".
        return VerifyResult(Status.ERROR, error_class="rehash_check_failed")
    return VerifyResult(Status.MATCH, needs_rehash=rehash)


def create_new_argon2id_hash(new_password: str) -> str:
    # Chỉ gọi sau khi quyền đổi/reset và chính sách password đã đạt.
    return CURRENT_HASHER.hash(new_password)
```

Ví dụ **không** có parser giới hạn tham số `m/t/p` đầy đủ, cơ chế quản lý lỗi tài nguyên, database, rate limiting, MFA hoặc session; do đó **không sao chép nguyên vào login production**. Một stored hash có metadata cực lớn có thể gây áp lực bộ nhớ/CPU **trước khi** code kịp tạo kết quả; cần validate giới hạn cost đáng tin cậy **trước `verify`**, đặt quota/concurrency và quản lý trusted storage.

**Ý nghĩa API:**

- `PasswordHasher.verify(stored, candidate)`: đọc salt và tham số của **stored** rồi kiểm chứng; sai mật khẩu có thể phát `VerifyMismatchError`.
- `InvalidHashError` và `VerificationError`: vấn đề định dạng/xác minh, khác với mismatch thông thường; cần xử lý như `ERROR`.
- `check_needs_rehash(stored)`: chỉ dùng **sau khi verify thành công** để đánh giá chênh lệch policy.
- `hash(candidate)`: tạo verifier với salt mới; **không** dùng hàm này để so trực tiếp hai chuỗi hash.

### 5.2. Kiểm thử nhanh bằng dữ liệu giả

```python
# Chỉ dùng chuỗi giả trong môi trường học tập.
encoded = create_new_argon2id_hash("DEMO_password_for_unit_test_only")

assert encoded.startswith("$argon2id$")
assert verify_argon2id(
    "DEMO_password_for_unit_test_only", encoded
).status == Status.MATCH
assert verify_argon2id(
    "another_demo_password", encoded
).status == Status.MISMATCH
assert verify_argon2id(
    "DEMO_password_for_unit_test_only", "not-a-phc-string"
).status == Status.ERROR
```

Không in `encoded`, password hoặc kết quả có chứa dữ liệu tài khoản thật vào console/CI logs. KDF là công việc tốn tài nguyên; cần giới hạn số bài test chạy song song nếu máy CI nhỏ.

### 5.3. Vì sao một lần verify thành công không nên rehash bằng `UPDATE` mù?

Giả sử request A verify mật khẩu cũ rồi chuẩn bị rehash. Trong lúc đó request B hoàn tất **đổi mật khẩu** và lưu verifier mới. Nếu A ghi đè bằng `UPDATE users SET password_hash=...` không có điều kiện, A có thể **phục hồi mật khẩu cũ**, vi phạm quyền đổi mật khẩu của B.

Do đó, chỉ ghi rehash nếu bản ghi **chưa bị thay đổi** từ lúc verify, qua version/CAS hoặc điều kiện verifier phù hợp. Thất bại CAS không chứng minh login thất bại; nó báo dữ liệu đã thay đổi và cần xem lại policy/session ở tầng trên.

## 6. bcrypt: `checkpw` và khác biệt legacy 72 byte

bcrypt có format thường bắt đầu bằng `$2a$`, `$2b$` hoặc biến thể được thư viện hỗ trợ, kèm **cost và salt**. Trong Python, một thư viện phổ biến cung cấp `bcrypt.hashpw` và `bcrypt.checkpw`:

```python
import bcrypt

# Chỉ là dữ liệu học tập, không dùng password người thật.
candidate = "example-demo-password".encode("utf-8")
stored_bcrypt = bcrypt.hashpw(candidate, bcrypt.gensalt(rounds=12))

assert bcrypt.checkpw(candidate, stored_bcrypt) is True
assert bcrypt.checkpw(b"wrong-example", stored_bcrypt) is False
```

**Điểm cần kiểm tra trong triển khai thật:**

1. `candidate` cần được encode thành **bytes đúng quy tắc lúc tạo hash**; không tự `strip()`, lowercase hoặc đổi Unicode normalization.
2. Không gọi `gensalt()` rồi `hashpw(candidate, new_salt)` để so với stored hash; `checkpw` đã dùng metadata trong verifier cũ.
3. Bcrypt lịch sử có hành vi liên quan **72 byte đầu vào**: nhiều phiên bản từng chỉ xét 72 byte, trong khi một số phiên bản mới **từ chối** input quá dài bằng exception. Phải **xác định phiên bản và format legacy** trước khi đổi thư viện.
4. Nếu gặp input dài/format hỏng, không suy ra mismatch và không tự cắt input ở lớp login mới để “tạo tương thích” khi chưa có kế hoạch.
5. Giới hạn cost và số lượt verify; không tin chuỗi bcrypt do client gửi.
6. Nếu cost của verifier cũ không còn phù hợp, chỉ di trú sau khi **checkpw đã khớp** và đã qua các kiểm soát liên quan.

**Bcrypt không nhất thiết là lựa chọn tốt nhất cho hệ thống mới** khi Argon2id đáp ứng hạ tầng/policy, nhưng nhiều hệ thống phải duy trì tương thích bcrypt an toàn trong giai đoạn nâng cấp. Đừng bỏ tài khoản legacy chỉ vì thư viện mới chọn thuật toán khác.

## 7. scrypt và PBKDF2: verifier API thường cần tự lưu metadata

Khác với Argon2id PHC string hoặc bcrypt modular crypt, một số API mức thấp của **scrypt** và **PBKDF2-HMAC** trả **derived key bytes** mà không tự tạo một string lưu trữ đầy đủ. Ứng dụng cần thống nhất và **version hóa định dạng record**: tên thuật toán, salt, tham số cost và derived key, cùng cách encode.

### 7.1. Thiết kế encoded verifier

Ví dụ format **riêng của bài học**, không phải chuẩn chung:

```text
pbkdf2_sha256$<iterations>$<salt_base64>$<derived_key_base64>
scrypt$<N>$<r>$<p>$<salt_base64>$<derived_key_base64>
```

Một hệ thống production có thể dùng PHC string cho scrypt hoặc một format chuẩn của framework. **Không trộn format tùy tiện** và không đoán thuật toán chỉ từ số ký tự. Nếu dùng format tự định nghĩa, parser cần kiểm thử kỹ, giới hạn tài nguyên, versioning và hướng di trú.

### 7.2. Python: xác minh một verifier PBKDF2-HMAC-SHA-256

Ví dụ này trình bày phép verify theo **iterations và salt được lưu**. Khoảng iterations dưới đây là **giới hạn parser minh họa**, không phải đề xuất số vòng PBKDF2 cho hệ thống production hiện hành. Work factor phải theo chuẩn/policy được duyệt và benchmark của môi trường.

```python
import base64
import binascii
import hashlib
import hmac


class InvalidVerifier(ValueError):
    pass


def verify_legacy_pbkdf2_sha256(
    candidate: str, encoded: str
) -> bool:
    if not isinstance(candidate, str) or not isinstance(encoded, str):
        raise InvalidVerifier("invalid_input_type")
    if len(candidate.encode("utf-8")) > 4096 or len(encoded) > 512:
        raise InvalidVerifier("size_limit")

    parts = encoded.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        raise InvalidVerifier("unsupported_format")

    _, iterations_str, salt_b64, key_b64 = parts
    if not iterations_str.isascii() or not iterations_str.isdecimal():
        raise InvalidVerifier("invalid_iterations")
    if len(iterations_str) > 9:
        raise InvalidVerifier("iterations_too_large")

    iterations = int(iterations_str)
    # ĐÂY LÀ ví dụ resource bounds. Số vòng production tùy policy.
    if not 100_000 <= iterations <= 2_000_000:
        raise InvalidVerifier("iterations_out_of_bounds")

    try:
        salt = base64.b64decode(salt_b64, validate=True)
        expected = base64.b64decode(key_b64, validate=True)
    except (ValueError, binascii.Error):
        raise InvalidVerifier("invalid_base64") from None
    if not 16 <= len(salt) <= 64 or len(expected) != 32:
        raise InvalidVerifier("invalid_salt_or_key_length")

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        candidate.encode("utf-8"),
        salt,
        iterations,
        dklen=len(expected),
    )
    return hmac.compare_digest(derived, expected)
```

`hmac.compare_digest` tránh một số kiểu so sánh **dừng sớm theo byte** khi hai chuỗi bytes có cùng độ dài. Nó không làm **toàn bộ endpoint** constant-time, vì parsing, DB lookup, KDF cost, account state và network vẫn có thể khác. Nếu format bất hợp lệ, raise lỗi nội bộ thay vì trả `False` rồi xem như mật khẩu sai.

**Lưu ý phiên bản:** có những bản PBKDF2 cũ dùng PRF/dklen khác, iteration count thấp hoặc encoding legacy. Không tự sửa `pbkdf2_sha256` của bản ghi cũ sang format mới mà không xác minh tương thích và có kế hoạch di trú.

### 7.3. Python: kiểm tra scrypt bằng metadata tin cậy

```python
import hashlib
import hmac


def verify_scrypt_record(
    candidate: str,
    *,
    salt: bytes,
    expected_key: bytes,
    n: int,
    r: int,
    p: int,
) -> bool:
    # API minh họa. Chỉ truyền metadata đã parse từ storage đáng tin
    # và được validate theo policy/version. Không nhận từ client.
    if not isinstance(candidate, str) or len(candidate.encode("utf-8")) > 4096:
        raise ValueError("invalid_candidate")
    if not isinstance(salt, bytes) or not 16 <= len(salt) <= 64:
        raise ValueError("invalid_salt")
    if not isinstance(expected_key, bytes) or len(expected_key) != 32:
        raise ValueError("invalid_derived_key")
    if type(n) is not int or n < 2 or (n & (n - 1)):
        raise ValueError("n_must_be_power_of_two")
    if type(r) is not int or type(p) is not int or r < 1 or p < 1:
        raise ValueError("invalid_r_or_p")

    # Ngưỡng chỉ minh họa; phải có policy/limits chính xác trong
    # hệ thống thật và kiểm soát chi phí n*r*p.
    if n > (1 << 16) or r > 8 or p > 2:
        raise ValueError("unapproved_resource_cost")

    derived = hashlib.scrypt(
        candidate.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=len(expected_key),
        maxmem=128 * 1024 * 1024,
    )
    return hmac.compare_digest(derived, expected_key)
```

Đây là ví dụ dùng API thấp để minh họa **không được bỏ metadata và resource bounds**; giá trị `N/r/p`, `maxmem` và độ dài derived key phải được chọn/đánh giá theo policy và backend crypto thực tế. Một số backend/OpenSSL có giới hạn scrypt riêng, có thể raise `ValueError` hoặc lỗi tài nguyên nếu tham số không được hỗ trợ. Đừng chuyển mọi lỗi đó thành “mật khẩu sai” và đừng hạ cost âm thầm để thử lại.

### 7.4. Không chọn tham số mới để verify hash cũ

Một verifier PBKDF2 lưu `iterations=310000` không thể được verify bằng cách chạy `600000` rồi so với digest cũ. Cũng vậy, một bản scrypt lưu `N=16384` không thể verify với `N=65536` rồi coi mismatch là sai mật khẩu.

**Xác minh:** dùng đúng tham số cũ đã lưu. **Nâng cấp:** sau khi đã match, tạo một verifier mới bằng tham số được duyệt và salt mới, update có điều kiện.

## 8. Registry nhiều thuật toán: dispatch từ dữ liệu server

Một ứng dụng tồn tại lâu có thể có tài khoản dùng Argon2id, bcrypt, PBKDF2-HMAC-SHA-256 và scrypt. Thay vì thử bừa tất cả verifier, hãy dùng **format/version đã được xác định** để chọn đúng adapter.

```text
password_verifier_service.verify(candidate, record)
    |
    +--> parse_and_validate(record.algorithm, record.version, cost, salt)
    |
    +--> ALLOWLIST dispatcher (server-side)
          |
          +--> argon2id  -> Argon2id verify API
          +--> bcrypt    -> bcrypt checkpw
          +--> scrypt    -> scrypt(password, stored params)
          +--> pbkdf2    -> PBKDF2-HMAC(password, stored params)
          +--> unknown   -> ERROR, never "try SHA256"
    |
    +--> status MATCH / MISMATCH / ERROR
    |
    +--> if MATCH and policy differs: needs_rehash
```

**Không nhận `algorithm=md5` từ HTTP request** để chọn verify branch. Algorithm được quyết định từ verifier mà server quản lý, qua một registry có version và policy. Những thuật toán không hỗ trợ cần được đưa vào **quy trình di trú/recovery**, không tự bật các hàm hash nhanh.

### 8.1. Self-describing format và giới hạn parser

Một định dạng verifier tốt nên có:

- Tên thuật toán/variant (ví dụ **Argon2id**, không chỉ “Argon2” mơ hồ).
- Phiên bản format và phiên bản thuật toán nếu cần.
- Salt riêng, digest/derived key, encoding rõ ràng.
- **Work factor**: Argon2id `m/t/p`; bcrypt cost; scrypt `N/r/p`; PBKDF2 PRF và iterations.
- Policy/version của ứng dụng khi cần quản lý migration.
- Ràng buộc kích thước, charset, các trường tùy chọn và **giới hạn tham số chi phí trước khi gọi KDF**.

Không tự đoán xem một chuỗi Base64 ngắn là PBKDF2 hay một chuỗi hex là SHA-256 chỉ dựa trên độ dài. Khác định dạng cần metadata rõ hoặc mapping legacy đã được xác minh bằng dữ liệu thử nghiệm.

### 8.2. Tránh hash-format injection và resource exhaustion

Nếu user có thể ghi đè cột verifier, một chuỗi do đối phương tạo có thể đặt `m` rất lớn hoặc cost bất thường. Một request login có thể làm service cấp lượng RAM/CPU lớn và trở thành điểm DoS.

Để phòng vệ:

1. Chặn **input có format/algorithm ngoài allowlist** trước khi gọi thư viện.
2. Giới hạn độ dài và giá trị cost từ storage, cả minimum và maximum theo chính sách migration.
3. Giới hạn số KDF đồng thời, tổng ngân sách memory, queue depth và timeout request.
4. Tách lý do `invalid_verifier` khỏi `mismatch` trong audit nội bộ.
5. Không gửi raw verifier hoặc mật khẩu ra telemetry khi trình parse gặp lỗi.

Những giới hạn này **không tự làm DB trusted**: vẫn cần phân quyền ghi, kiểm soát migrations, bảo vệ backup và quy trình response khi DB bị lộ.

## 9. HTTP API đăng nhập: contract công khai không phải verifier API

Một thiết kế minh họa:

```http
POST /v1/auth/login HTTP/1.1
Content-Type: application/json

{
  "identifier": "demo@example.invalid",
  "password": "<value-from-secure-form>"
}
```

Giá trị trong `password` là **placeholder**, không phải mẫu mật khẩu thực. Request gửi qua **HTTPS**, không đưa mật khẩu vào GET/query string, URL fragment, application log hoặc HTTP trace có quyền xem rộng.

### 9.1. Response nên trả trạng thái nào?

| Kết quả | Ví dụ xử lý công khai | Nội bộ có thể biết |
| --- | --- | --- |
| Sai identifier hoặc sai mật khẩu | **Cùng thông điệp chung** như “Thông tin đăng nhập không hợp lệ” | Account existence, KDF mismatch, policy reason được phân quyền |
| Vượt giới hạn thử/tài nguyên | `429 Too Many Requests` hoặc throttle theo policy | Rate rule, risk bucket, retry window |
| Cần MFA | Chuyển sang bước MFA theo luồng đã được chứng minh quyền | Which factors, step-up policy |
| Xác minh mật khẩu đúng và hoàn tất MFA/policy | Tạo session; response auth thành công | Session ID/claims theo quyền |
| Hash hỏng, KMS/DB lỗi | Thông báo lỗi tạm thời an toàn theo policy | `verifier_error`, provider/KMS category |
| Tài khoản không được đăng nhập theo policy | Không tiết lộ trạng thái không được phép | Lock state/ban/risk, dùng cho operator được cấp quyền |

Một API không nên trả:

```json
{
  "account_exists": true,
  "stored_hash": "$argon2id$...",
  "algorithm": "argon2id",
  "password_mismatch_at_byte": 7,
  "needs_rehash": true
}
```

Đây là **ví dụ phản diện**, không phải schema được đề xuất. Mọi chi tiết trên có thể tiết lộ trạng thái account, dữ liệu verifier hoặc nội bộ bảo mật. Đầu ra **`needs_rehash` chỉ dành cho backend**, không phải client.

### 9.2. Phòng account enumeration

Nếu endpoint trả “Email không tồn tại” cho một trường hợp và “Sai mật khẩu” cho trường hợp còn lại, kẻ xấu có thể dùng login như dịch vụ tra cứu tài khoản.

Giảm khả năng enumeration:

- Dùng **thông điệp chung**, status code và cấu trúc response được thiết kế nhất quán.
- Không khác biệt không cần thiết về challenge, lockout, MFA prompt, password reset hint theo **sự tồn tại tài khoản** khi chủ thể chưa được xác minh.
- Không bỏ qua hoàn toàn công việc KDF cho account không tồn tại nếu điều đó tạo timing oracle dễ khai thác; có thể dùng **dummy verifier hợp lệ** với tham số/cost được kiểm soát.
- Giới hạn request ngay cả khi identifier không tồn tại; tránh attacker dùng dummy KDF để đốt CPU/RAM.
- Đo latency trong điều kiện tương tự; **không hứa toàn endpoint constant-time tuyệt đối**, vì DB, OS scheduling, network và cache thay đổi.

### 9.3. Bảo vệ không gian người dùng thật

Nếu attacker có thể cố ý nhập sai liên tục cho một tài khoản, việc **khóa cứng tài khoản chỉ vì số lần sai** có thể trở thành DoS nhắm vào nạn nhân. Ưu tiên chính sách cân bằng: rate limit nhiều chiều, risk-based challenge, bảo vệ KDF pool, tín hiệu bất thường và MFA/passkeys.

MFA không được bỏ qua chỉ vì password KDF trả `MATCH`. Một yếu tố đã xác minh không tự động hoàn tất flow login nếu account yêu cầu các yếu tố khác.

## 10. Constant-time: lớp so sánh nào cần và giới hạn ở đâu?

### 10.1. Không tự viết loop so mật khẩu

Một thuật toán tự viết có thể thoát ngay tại ký tự đầu không khớp:

```python
# KHÔNG dùng để xác minh bí mật:
def unsafe_equal(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    for index, value in enumerate(a):
        if value != b[index]:
            return False
    return True
```

Thời gian thực hiện có thể phụ thuộc vào vị trí ký tự sai; trong một số threat model, đối phương đoán được thông tin về tiền tố đúng.

### 10.2. Dùng primitive phù hợp

- Với **Argon2id** hoặc **bcrypt**, dùng API verify chính thức; không trích digest ra rồi tự so sánh byte bằng loop.
- Với **PBKDF2/scrypt** khi tự dẫn xuất từ metadata, dùng `hmac.compare_digest` (Python) hoặc `crypto.timingSafeEqual` (Node.js) trên derived bytes có độ dài phù hợp.
- Đừng tưởng gọi `compare_digest` sẽ khiến **parser, KDF cost, DB lookup và response latency** không phụ thuộc account. Nó bảo vệ một **phép so sánh ở mức bytes**, không bảo đảm cả hệ thống constant-time.
- Không cung cấp debug endpoint trả vị trí byte đầu tiên sai, digest trung gian hoặc các tham số bí mật.

### 10.3. Khác biệt thời gian do `verify` thành công và thất bại

Nếu match thì ứng dụng cần kiểm tra rehash, MFA, session; nếu mismatch thì dừng. Đó là **khác biệt logic hợp lệ** có thể ảnh hưởng timing, không có nghĩa buộc mọi flow thành công/thất bại phải bằng thời gian. Mục tiêu thiết kế là **không tiết lộ bí mật không được phép biết**, đặc biệt là sự tồn tại tài khoản và nội dung mật khẩu. Có thể tối thiểu hóa sự khác biệt rõ rệt trong login failure paths mà không hứa bảo đảm thời gian tuyệt đối.

Ngụy trang bằng `sleep(0.2)` hay jitter ngẫu nhiên **không thay thế** việc dùng verify chuẩn và contract công khai phù hợp.

## 11. Rehash-on-login và migration có điều kiện

Một chiến lược nâng cấp password storage là **rehash khi người dùng đăng nhập hợp lệ**. Vì ứng dụng chỉ thấy mật khẩu rõ trong lần đăng nhập/đổi/reset, đây là thời điểm có thể tạo verifier mới mà không cần lưu mật khẩu rõ.

### 11.1. Chuỗi hành động an toàn

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Auth Service
    participant DB as Database
    C->>S: Login identifier + candidate (HTTPS)
    S->>DB: Đọc verifier + credential_version
    DB-->>S: Stored verifier, version=12
    Note over S: Rate limit + parse/bound KDF params
    Note over S: Verify bằng thuật toán đã lưu
    alt Mismatch hoặc error
        S-->>C: Lỗi chung / xử lý lỗi an toàn
    else Match
        Note over S: Đánh giá cần rehash
        opt Cần rehash
            Note over S: Tạo verifier mới từ candidate, salt mới
            S->>DB: CAS chỉ nếu credential_version=12
            DB-->>S: Updated hoặc conflict
        end
        Note over S: Kiểm tra MFA, policy và cấp session
        S-->>C: Thành công chỉ khi các bước auth hoàn tất
    end
```

**Rehash không phải cách chứng minh login thành công**; đó là một thay đổi lưu trữ sau khi password đã được chứng minh đúng. Nếu CAS thất bại vì mật khẩu đã đổi đồng thời, không được ghi đè verifier mới bằng verifier từ mật khẩu cũ. Tầng auth cần đánh giá việc account/credential vừa thay đổi và chính sách có cho cấp session hay không.

### 11.2. Ví dụ cập nhật có điều kiện

```text
PSEUDOCODE — transaction logic, không phải SQL copy-paste:

snapshot = load(user_id)
result   = verify_password(candidate, snapshot.verifier)

if result.status != MATCH:
    handle_failure_without_account_enumeration()

if result.needs_rehash:
    replacement = hash_with_current_policy(candidate, fresh_random_salt)
    updated = UPDATE users
              SET verifier=replacement,
                  credential_version=credential_version+1
              WHERE id=user_id
                AND credential_version=snapshot.credential_version
    if updated == 0:
        # Người khác có thể đã đổi/reset password.
        # Không ghi đè. Re-evaluate login/session policy.
        recheck_credential_state_if_required()

# Chỉ hoàn tất auth sau khi MFA/policy/session đã thành công.
```

Đừng giữ **DB lock dài** trong khi chạy Argon2id hoặc PBKDF2 iterations lớn nếu có thể dùng optimistic concurrency. Cũng đừng retry vô hạn rehash khi có xung đột — điều đó có thể làm cạn KDF pool.

### 11.3. Một số câu hỏi migration cần được trả lời trước

- Verifier cũ có **bao nhiêu thuật toán và version**? Có format nào không còn thư viện verify an toàn?
- Bcrypt legacy có xử lý input **trên 72 byte** như thế nào? Lớp tiền xử lý UTF-8/Unicode có đổi không?
- Có **pepper** hoặc khóa HMAC được dùng trong hash flow không? Key version và vị trí lưu có hỗ trợ migration không?
- Có điều kiện **rate limit/KDF cost** để chạy thêm một lượt hash mới trong login không?
- Có quy tắc **CAS** để tránh ghi đè credential vừa đổi/reset không?
- Với account không đăng nhập lâu, có quy trình **reset/migration có kiểm soát** thay vì giữ legacy yếu mãi không?

Không cho phép thuật toán cũ yếu hơn trở thành fallback công khai khi xác minh ở hệ thống mới gặp lỗi.

## 12. Pepper, KMS và API xác minh

Pepper là secret bổ sung **khác salt**. Salt thường lưu trong verifier và công khai theo thiết kế; pepper phải được giữ trong secret manager/KMS/HSM với vòng đời/rotation riêng.

Một số thiết kế sử dụng **HMAC sau KDF**, số khác sử dụng một bước pre-hash hoặc cấu trúc riêng. Vì vậy adapter phải hiểu **đúng thứ tự phép toán** đã dùng khi tạo verifier; không thể tùy tiện thêm `HMAC(pepper, password)` vào một dữ liệu lịch sử mà vẫn verify được.

| Tình huống | API / workflow đúng |
| --- | --- |
| Hệ thống chỉ dùng KDF + salt | Verify bằng thuật toán/param đã lưu |
| Hệ thống thêm pepper có version | Lấy **đúng key version** theo policy, xử lý trong dịch vụ đáng tin cậy và so theo scheme được ghi nhận |
| KMS tạm không sẵn sàng | `ERROR/UNAVAILABLE`, không coi là `MISMATCH` hoặc bypass pepper |
| Cần xoay pepper | Có kế hoạch versioning, rehash-on-verify hoặc reset; không đổi config rồi bỏ key cũ ngay |
| Pepper nghi bị lộ | Điều tra phạm vi và rotate/recovery theo runbook; không khẳng định tăng cost KDF giải quyết mọi rủi ro |

Không đưa pepper, key ID bí mật, request KMS có plaintext, password, hash intermediates hoặc raw exception vào log. KMS có thể giữ key không xuất sang RAM của app nếu API thực hiện phép toán trong KMS, nhưng **có những scheme không hỗ trợ trực tiếp**; đánh giá thật thay vì mặc định mọi cách dùng KMS đều tương đương.

## 13. Logging, audit, metrics và quyền riêng tư

Đội vận hành cần biết **tỷ lệ match/mismatch/error, KDF cost và độ trễ** để điều tra. Nhưng họ không cần mật khẩu, password hash hoặc token phiên.

### 13.1. Event taxonomy khuyến nghị

| Sự kiện nội bộ | Ý nghĩa | Trường nên có |
| --- | --- | --- |
| `auth.password.verify_completed` | KDF verify đã hoàn tất | Flow ID, outcome enum, algorithm family, latency bucket |
| `auth.password.verifier_error` | Verifier hỏng/unsupported/cost invalid | Error class, format version, instance; không có raw hash |
| `auth.password.rehash_needed` | Match nhưng policy lưu trữ cũ | Policy version, algorithm family, flow ID |
| `auth.password.rehash_completed` | CAS update verifier thành công | Credential version mới, result ID |
| `auth.password.rehash_conflict` | Verifier vừa thay đổi bởi luồng khác | Conflict category, không ghi candidate |
| `auth.login.throttled` | Bị hạn chế trước KDF | Rate rule, risk bucket, flow ID |
| `auth.mfa.verified` | Yếu tố bổ sung đã được xác minh | MFA outcome và policy ref đã giảm thiểu |
| `auth.session.issued` | Phiên được cấp phát an toàn | Opaque session ref theo quyền; không có raw token |

**Không log:** mật khẩu rõ cũ/mới, Argon2id PHC string, bcrypt hash, PBKDF2/scrypt derived key, salt riêng nếu không cần, pepper, OTP, reset token, bearer token, cookie, raw request body, exception chứa mật khẩu hoặc full KDF inputs.

### 13.2. Histogram thay vì nhãn chứa bí mật

Các metrics hữu ích:

- KDF verify **p50/p95/p99**, CPU, memory allocation, queue depth và limit rejection.
- Tỷ lệ MATCH/MISMATCH/ERROR theo **nhóm thuật toán**, không theo password hoặc user ID trong label.
- Rehash needed/completed/conflict; tỷ lệ migration khỏi legacy.
- Throttle count, brute-force/credential-stuffing signals, số lần xác minh giả cho account không tồn tại.
- Error breakdown: malformed format, unsupported algorithm, exceeded cost bounds, DB/KMS outage.

Metric labels thường có **cardinality và quyền truy cập rộng**, nên không nhét `email`, `password`, `salt`, `hash`, `session_id`, `token` hoặc đầy đủ identifier vào label.

### 13.3. Chẩn đoán không cần xem password

Nếu login chậm, dùng histogram KDF, queue, cost distribution, instance ID và correlation ID do server sinh. Nếu sai mismatch sau deploy, kiểm tra library version, Unicode contract và legacy format **trên dữ liệu giả**. Đừng bật debugger ở production rồi chụp `candidate_password` để tìm lỗi.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Cách sửa |
| --- | --- |
| Tạo hash mới bằng salt mới rồi so chuỗi với stored hash | Dùng `verify(stored, candidate)` để thư viện đọc salt/cost cũ |
| Lưu SHA-1/SHA-256(password) trực tiếp vì nhanh | Lưu password verifier bằng Argon2id/bcrypt/scrypt/PBKDF2 có salt/cost được duyệt |
| Khi verify lỗi format thì trả `False` như mismatch | Giữ trạng thái `ERROR` riêng cho audit và recovery |
| Chọn thuật toán từ `algorithm` trong HTTP request | Dispatch từ **stored record** server quản lý và allowlist |
| Tự set cost mới khi verify dữ liệu cũ | Xác minh bằng tham số cũ; rehash mới sau MATCH |
| Tin `HTTP 200` của endpoint auth là đủ để tạo session | Xác minh mọi điều kiện auth/MFA/policy và session commit |
| Trả `account_exists`, `needs_rehash` ra client | Dùng response công khai trung tính; chi tiết chỉ ở backend |
| Dùng vòng `for` thoát sớm để so PBKDF2 derived key | Dùng `hmac.compare_digest` với bytes hợp lệ cùng độ dài |
| Cho client gửi hash để server verify thay password | KDF verifier phải được lấy từ trusted storage; không biến API thành oracle |
| Không kiểm soát `m/t/p`, bcrypt cost, PBKDF2 iterations | Validate format/limits **trước** khi KDF, giới hạn tài nguyên |
| Bỏ MFA vì password `MATCH` | MATCH mới là một yếu tố; flow còn bước policy/MFA/session |
| Rehash bằng `UPDATE` không có version/điều kiện | CAS/recheck, không phục hồi password cũ sau concurrent reset |
| Coi bcrypt xử lý >72 byte giống nhau trên mọi version | Kiểm thử hành vi legacy/phiên bản thư viện |
| Rehash lỗi thì tạm vô hiệu hóa pepper | `ERROR`, không bỏ cơ chế bảo vệ trong trường hợp khó khăn |
| Chỉ xóa mật khẩu khỏi app log mà APM vẫn ghi raw body | Kiểm tra toàn chuỗi gateway, traces, crash report, queue và support tooling |
| Benchmark KDF chỉ lúc một request | Đo tải thực/concurrency, RAM và p95/p99; tránh DoS |

## 15. Bài tập tình huống và lời giải

### Bài 1 — Hai hash khác nhau

**Đề:** Người dùng nhập đúng mật khẩu cũ nhưng code `hash(candidate) == stored_hash` luôn sai. Vì sao?

**Lời giải:** `hash()` sinh salt mới, nên verifier khác dù candidate đúng. Dùng API `verify(stored_hash, candidate)` để đọc salt/cost của verifier cũ.

### Bài 2 — Sai mật khẩu hay hash lỗi?

**Đề:** Database chứa một record Argon2id hỏng sau migration. `verify` raise `InvalidHashError`. Dev xử lý bằng `except: return False`. Vấn đề?

**Lời giải:** Hash lỗi **không chứng minh mật khẩu sai**. Giữ trạng thái `ERROR`, ghi audit loại lỗi an toàn và kích hoạt recovery. Phản hồi client có thể vẫn trung tính để không tiết lộ tài khoản.

### Bài 3 — API bị ép dùng MD5

**Đề:** Login endpoint chấp nhận JSON `{"algorithm":"md5","password":"..."}` rồi chọn hàm verify. Vì sao thiết kế sai?

**Lời giải:** Client không được chọn thuật toán lưu/xác minh. Adapter phải dispatch theo verifier **đã lưu phía server** trên allowlist; MD5/SHA-1 trực tiếp không phải password storage phù hợp.

### Bài 4 — Đổi iterations trong PBKDF2

**Đề:** Verifier PBKDF2-HMAC-SHA-256 cũ lưu 200.000 iterations. Chính sách mới yêu cầu nhiều vòng hơn. Có thể dùng số mới ngay trong hàm verify rồi so digest cũ không?

**Lời giải:** Không. Dùng **iterations cũ để xác minh**, sau MATCH mới tạo verifier mới với cost hiện hành và salt mới. Nếu sửa metadata cũ mà không rehash, mật khẩu đúng sẽ không khớp.

### Bài 5 — `compare_digest` giải quyết tất cả timing?

**Đề:** Dev dùng `hmac.compare_digest` cho PBKDF2 và tuyên bố toàn bộ login API constant-time. Có đủ không?

**Lời giải:** Không. `compare_digest` chỉ bảo vệ phần so bytes; DB lookup, account existence, KDF cost, parsing, MFA và network vẫn có khác biệt. Cần thiết kế response/timing giảm enumeration theo threat model.

### Bài 6 — Bcrypt legacy hơn 72 byte

**Đề:** Sau cập nhật thư viện bcrypt, nhiều tài khoản có passphrase dài bị từ chối hoặc phát lỗi. Nên làm gì?

**Lời giải:** Kiểm tra phiên bản, behavior 72-byte và quy tắc encode legacy; không tự cắt input một cách âm thầm. Thiết kế migration/recovery có kiểm thử và theo dõi; đưa lỗi format/length vào `ERROR` phù hợp.

### Bài 7 — Argon2id cost trong DB bất thường

**Đề:** Một record PHC bị thay `m` thành rất lớn. Server gọi `verify` ngay, dẫn tới thiếu RAM. Bài học?

**Lời giải:** Stored metadata cũng phải có giới hạn **resource cost/format** trước khi KDF. Cùng với rate limiter, semaphore và memory budget để phòng DoS.

### Bài 8 — Rehash và đổi mật khẩu đồng thời

**Đề:** A verify mật khẩu cũ và chuẩn bị rehash, B reset thành công sang mật khẩu khác, A ghi đè bản hash mới. Sửa?

**Lời giải:** Dùng **credential_version/CAS** hoặc điều kiện so với snapshot, không ghi đè nếu bản ghi thay đổi. Tầng auth cần đánh giá phiên bản credential mới trước khi cấp session.

### Bài 9 — MATCH chưa phải login thành công

**Đề:** User bật MFA; hệ thống cấp session ngay sau `PasswordHasher.verify` trả true. Sai ở đâu?

**Lời giải:** Password chỉ là một yếu tố. Phải hoàn tất MFA/step-up, policy tài khoản và transaction cấp session; không ghi `auth.login.succeeded` khi chưa đủ điều kiện.

### Bài 10 — Unknown account và time oracle

**Đề:** Email không có account trả sau 2 ms, email có account nhưng sai mật khẩu trả sau 100 ms. Dù message giống nhau, có thể có rủi ro gì?

**Lời giải:** Khác biệt latency có thể giúp **account enumeration**. Dùng contract phản hồi giống nhau, cân nhắc dummy KDF verify được kiểm soát, hạn chế tải và kiểm thử timing; không hứa constant-time tuyệt đối.

### Bài 11 — KMS outage và pepper

**Đề:** KMS trả timeout khi cần khóa pepper; dev bỏ qua pepper và thử verify bằng hash còn lại. Hợp lý không?

**Lời giải:** Không. Thao tác sẽ khác scheme được phê duyệt, có thể tạo downgrade. Trả `ERROR/UNAVAILABLE`, áp dụng chính sách lỗi/rate limit, cảnh báo và xử lý recovery.

### Bài 12 — Audit log chứa verifier

**Đề:** Để debug xác minh thất bại, ứng dụng ghi `identifier`, `candidate_password`, `$argon2id$...` và exception. Tác hại chính?

**Lời giải:** Rò rỉ plaintext password lẫn vật liệu dò offline, có thể bị nhiều người đọc lâu dài. Thay bằng `flow_id`, outcome enum, algorithm family, policy version và latency bucket; kiểm tra cả APM/gateway/trace.

### Bài 13 — Password history nhiều thuật toán

**Đề:** Tài khoản đã chuyển sang Argon2id nhưng history còn bcrypt và PBKDF2. Dev dùng Argon2id `verify` cho mọi record; nếu raise exception thì coi không trùng. Rủi ro?

**Lời giải:** Bỏ qua password reuse ở các verifier legacy. Cần registry verifier đúng format/thuật toán, giới hạn cost và chính sách lỗi; không biến unsupported format thành mismatch.

### Bài 14 — Hệ thống có tải cao

**Đề:** Một request login chạy Argon2id với memory cost 64 MiB; có hàng trăm lần verify đồng thời. Vì sao API cần giới hạn tải ngay cả khi mọi hash đều hợp lệ?

**Lời giải:** Các lượt KDF có chi phí CPU/RAM thực, có thể làm node thiếu memory hoặc tăng latency. Thiết kế rate limiting nhiều chiều, giới hạn concurrency, queue/backpressure và đo p95/p99; không giảm work factor tùy tiện chỉ để chống tấn công.

## 16. Checklist triển khai API xác minh

- [ ] Phân biệt rõ thư viện KDF `verify`, verifier adapter, auth service và HTTP login endpoint.
- [ ] Verifier lưu trữ có thuật toán/version, salt, cost và digest rõ ràng; không lưu plaintext hoặc hash nhanh trực tiếp.
- [ ] Dùng `verify(stored, candidate)` hoặc `checkpw` chính thức; không sinh salt mới để so hai chuỗi hash.
- [ ] Dữ liệu password có giới hạn kích thước byte và contract Unicode/normalization nhất quán.
- [ ] Thuật toán dispatch từ **stored record server-side** qua allowlist; không tin tham số client.
- [ ] Kiểm tra metadata format và giới hạn cost/memory **trước KDF**; không chạy verifier có tham số vô lý.
- [ ] Xử lý riêng MATCH, MISMATCH, ERROR, gồm lỗi format, KMS, DB, thư viện và legacy unsupported.
- [ ] Xác minh PBKDF2/scrypt dùng salt/iterations/N-r-p **đã lưu** và so derived bytes bằng primitive an toàn.
- [ ] Bcrypt legacy được kiểm thử với giới hạn 72 byte và thay đổi giữa các phiên bản.
- [ ] Rehash chỉ sau MATCH, sử dụng policy mới + salt mới; ghi CAS/version có kiểm soát concurrency.
- [ ] Không coi rehash fail/conflict là tín hiệu password sai hoặc lý do bỏ qua MFA.
- [ ] Account không tồn tại và sai mật khẩu có response công khai phù hợp để giảm enumeration.
- [ ] Có rate limiting nhiều chiều, risk signals, hạn chế KDF concurrency/queue/bộ nhớ và phòng credential stuffing.
- [ ] MFA/passkeys/step-up, account policy và session commit phải hoàn tất mới báo login thành công.
- [ ] Pepper/KMS secret được quản lý tách DB; outage không gây downgrade hoặc bypass.
- [ ] Không log plaintext password, verifier, pepper, OTP, session/reset token hoặc raw request/error context.
- [ ] Có metrics độ trễ KDF, mismatch/error, cost, migration/rehash và tải hệ thống nhưng không gắn PII/bí mật.
- [ ] Kiểm thử đúng/sai, unknown account, malformed verifier, cost quá mức, Unicode, bcrypt legacy, KMS timeout và concurrent reset.
- [ ] Có runbook rollback/migration/recovery cho những verifier cũ không còn hỗ trợ, không tự bật thuật toán yếu.

**Tiêu chí hoàn thành:** Bạn triển khai được **API xác minh mật khẩu** có contract rõ ràng: đọc verifier của server, chọn đúng Argon2id/bcrypt/scrypt/PBKDF2 và tham số đã lưu, xử lý MATCH/MISMATCH/ERROR, kiểm soát time/memory và lỗi, nâng cấp hash **chỉ sau verify thành công** bằng CAS, bảo vệ HTTP login khỏi enumeration/brute force và không cấp session trước MFA/policy — đồng thời không rò mật khẩu hoặc verifier qua log, trace hay response.

### Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salt, pepper, lựa chọn tham số và migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): bảo vệ login, account enumeration, reauthentication và MFA.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): giảm thử đăng nhập bằng credential bị lộ.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash`, `verify`, `check_needs_rehash` và exception.
- [pyca/bcrypt](https://github.com/pyca/bcrypt): `hashpw`, `checkpw`, phiên bản và hành vi đầu vào dài.
- [Python `hashlib`](https://docs.python.org/3/library/hashlib.html): `pbkdf2_hmac`, `scrypt` và tham số API.
- [Python `hmac.compare_digest`](https://docs.python.org/3/library/hmac.html#hmac.compare_digest): so sánh digest hạn chế rò rỉ theo timing ở mức byte.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu password verifier, blocklist và chống tấn công đăng nhập.
