# Tránh API lỗi thời

Một hệ thống có thể đã từng triển khai lưu mật khẩu đúng theo hướng dẫn tại thời điểm ra đời, nhưng vài năm sau **thư viện, API, mặc định cấu hình và thuật toán** của nó không còn phù hợp. Những đoạn code như `MD5(password)`, `SHA256(password + salt)`, một hàm `crypt` phụ thuộc hệ điều hành, hay lời gọi một thư viện lâu ngày không được bảo trì đều đáng được kiểm tra. Nguy hiểm không chỉ nằm ở việc phần mềm có cảnh báo *deprecated*: một API vẫn chạy bình thường có thể âm thầm sử dụng **tham số quá yếu**, cắt ngắn mật khẩu hoặc trả lỗi theo cách khiến ứng dụng cho phép đăng nhập sai.

Bài **“Tránh API lỗi thời”** thuộc chương **Thư viện và API** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu là học cách chọn API password hashing còn được hỗ trợ, nhận diện những mẫu triển khai lỗi thời, phân biệt việc **tạo hash mới** với việc **xác minh hash lịch sử**, và di trú dần sang cấu hình mạnh hơn mà không tạo đường hạ cấp bảo mật. Các ví dụ sử dụng **Argon2id, bcrypt, scrypt, PBKDF2**, salt, work factor và các luồng đăng ký, đăng nhập, đổi/đặt lại mật khẩu.

> **Nguyên tắc cốt lõi:** Không xem “hàm vẫn chạy” là bằng chứng nó an toàn, và cũng không xem “thư viện lâu đời” là bằng chứng nó đã lỗi thời. Đánh giá **thuật toán, cấu hình, hợp đồng API, trạng thái bảo trì, bản ghi đã lưu và cách vận hành**. Với mật khẩu mới, chỉ tạo hash bằng thuật toán và tham số được duyệt; với hash cũ, nếu cần hỗ trợ, chỉ dùng verifier legacy trong một lộ trình migration được kiểm soát.

## 1. “API lỗi thời” có nhiều nghĩa

Trong thực tế cần phân biệt ít nhất năm lớp vấn đề:

| Nhóm | Dấu hiệu | Rủi ro | Cách xử lý |
| --- | --- | --- | --- |
| **API đã deprecated/removed** | Nhà phát triển thư viện thông báo không nên dùng, đã bỏ ở phiên bản mới | Hỏng khi nâng runtime; mất sửa lỗi bảo mật | Chuyển sang API thay thế đã được xác minh và kiểm thử |
| **Thư viện không còn được bảo trì** | Không có bản sửa lỗi, release hoặc hỗ trợ môi trường mới trong thời gian đáng kể | Lỗi chưa vá, phụ thuộc bị bỏ rơi | Đánh giá thay thế, quyền sở hữu và lộ trình chuyển đổi |
| **Thuật toán không phù hợp với password storage** | Dùng MD5/SHA-1/SHA-256 trực tiếp, hoặc mã hóa có thể giải ngược | Dò đoán ngoại tuyến nhanh hoặc lộ bí mật qua khóa giải mã | Dùng password KDF chuyên dụng |
| **Thuật toán vẫn hợp lệ nhưng tham số cũ** | Argon2id memory/time cost thấp; PBKDF2 iterations quá ít; bcrypt cost thấp | Từng phép đoán quá rẻ so với mô hình đe dọa hiện tại | Benchmark, nâng cấu hình và rehash an toàn |
| **Sử dụng API sai** | Hash lại bằng salt mới để so; nuốt mọi exception; không kiểm soát memory cost; truncate password | Verify sai, hạ cấp, DoS hoặc mở đường chiếm tài khoản | Sửa hợp đồng ứng dụng, test đúng ca lỗi |

Ví dụ **PBKDF2-HMAC** không tự trở thành “deprecated” chỉ vì có Argon2id. Nó vẫn có vai trò trong những môi trường và yêu cầu tuân thủ nhất định; vấn đề nằm ở **PRF, số vòng, salt, quy trình cấu hình và môi trường sử dụng**. Tương tự, **bcrypt** không phải thuật toán bị cấm nói chung, nhưng cần xử lý giới hạn byte và tham số cost; **Argon2d** không nên được dùng thay cho Argon2id trong ngữ cảnh password storage thông thường nếu chính sách cần kháng tấn công side-channel phù hợp.

**Không đoán trạng thái hỗ trợ theo tên gói.** Với một thư viện cụ thể, cần xem tài liệu và thông báo bảo mật của **phiên bản đang triển khai**, kiểm tra API được hỗ trợ và kế hoạch cập nhật. Những trạng thái này thay đổi theo thời gian và không nên được đóng đinh bằng một câu nói thiếu phiên bản.

### 1.1. “Băm được” không có nghĩa “băm mật khẩu an toàn”

```python
# MẪU KHÔNG AN TOÀN: chỉ minh họa để nhận diện trong code cũ.
import hashlib


def obsolete_password_hash(password: str) -> str:
    return hashlib.md5(password.encode("utf-8")).hexdigest()


def still_not_a_password_kdf(password: str, salt: bytes) -> str:
    return hashlib.sha256(
        password.encode("utf-8") + salt
    ).hexdigest()
```

Thêm salt cho SHA-256 giúp giảm khả năng dùng lại kết quả tính trước giữa các tài khoản, **nhưng không làm SHA-256 trở thành một password KDF có work factor phù hợp**. Nỗi lo chính đối với password storage không chỉ là collision của MD5/SHA-1; đó còn là **tốc độ rất cao của các hàm băm tổng quát khi đối thủ thử mật khẩu ngoại tuyến**.

### 1.2. “Hỗ trợ xác minh legacy” không phải “cho phép tạo legacy hash mới”

Một ứng dụng có thể còn hàng nghìn tài khoản dùng bcrypt cost thấp hoặc định dạng MD5 cũ. Việc tắt ngay mọi verifier cũ có thể khóa người dùng. Mặt khác, để endpoint đăng ký tiếp tục tạo MD5 vì “cần tương thích” là duy trì rủi ro mới.

Nên phân định rõ:

```text
NEW CREDENTIAL:
  -> chỉ thuật toán/cost hiện hành được phép

LEGACY VERIFY:
  -> chỉ verifier cho đúng record lịch sử, có allowlist và theo dõi
  -> nếu MATCH và các điều kiện khác đạt: di trú/rehash có điều kiện
  -> không tự thử tất cả thuật toán khi kết quả sai

UNSUPPORTED/CORRUPT RECORD:
  -> fail closed + recovery/reset theo chính sách
  -> không đoán dữ liệu hoặc tự ghi hash mới
```

## 2. Vì sao API lỗi thời đặc biệt nguy hiểm với mật khẩu?

Mật khẩu do người dùng chọn thường không có entropy cao như token ngẫu nhiên 256 bit. Đối thủ có thể bắt đầu từ mật khẩu phổ biến, mật khẩu đã lộ và các biến thể dự đoán được. Nếu họ lấy được bản sao bảng hash, họ có thể **dò đoán ngoại tuyến**, hoàn toàn không chịu rate limiting của API đăng nhập.

```mermaid
flowchart TD
    A[Hệ thống lưu password hash] --> B{Cơ chế lưu nào?}
    B -->|MD5/SHA-256 thuần| C[Phép thử ứng viên ngoại tuyến rất rẻ]
    B -->|KDF đúng nhưng cost quá thấp| D[Thử ứng viên vẫn tương đối rẻ]
    B -->|Argon2id/scrypt/bcrypt/PBKDF2 được cấu hình phù hợp| E[Mỗi ứng viên tốn nhiều tài nguyên hơn]
    C --> F[Nguy cơ khôi phục mật khẩu yếu]
    D --> F
    E --> G[Vẫn cần mật khẩu khó đoán và không bị lộ]
    F --> H[Cần xử lý sự cố và yêu cầu đổi/reset khi phù hợp]
```

Đối thủ có hash, salt và metadata sẽ thử ứng viên bằng **đúng thuật toán/đúng tham số của bản ghi**. Một API thư viện đời cũ có thể sử dụng cost thấp hoặc encode thiếu metadata khiến việc nâng cấp gặp khó khăn.

### 2.1. Hai bề mặt tấn công phải được giải quyết riêng

- **Offline:** đối thủ có bản sao hash DB; phòng thủ bằng password KDF phù hợp, salt riêng, cost được benchmark, mật khẩu độc nhất và chính sách từ chối mật khẩu đã lộ. Họ không gọi server nên **không chịu backoff**.
- **Online:** đối thủ gọi `POST /login` hoặc điểm verify mật khẩu hiện tại; phòng thủ bằng rate limiting, backoff không blocking, MFA/passkey, chống enumeration, kiểm soát session và giới hạn KDF concurrency.

Một thư viện Argon2id tốt cũng có thể bị lợi dụng gây **DoS** nếu API nhận hàng nghìn yêu cầu hash/verify đồng thời mà không có giới hạn RAM/CPU. API mạnh cần đi cùng **cách vận hành mạnh**.

## 3. Dấu hiệu API/thiết kế nên được rà soát

Khi kiểm kê mã nguồn, có thể tìm các nhóm dấu hiệu sau; chúng **không tự kết luận có lỗ hổng** nếu chưa xem ngữ cảnh:

| Mẫu trong code | Vì sao đáng kiểm tra? | Câu hỏi cần trả lời |
| --- | --- | --- |
| `md5`, `sha1`, `sha256` trong login/password module | Có thể đang dùng hash nhanh để lưu mật khẩu | Chúng dùng cho **password storage** hay cho checksum/token digest/giao thức khác? |
| `encrypt(password)`, `decrypt(password)` | Có thể lưu mật khẩu dưới dạng giải mã được | Tại sao hệ thống cần khôi phục mật khẩu gốc? |
| `base64(password)` | Encoding không bảo vệ bí mật | Có đang hiểu nhầm encoding thành hashing? |
| `hash(password + global_salt)` | Có thể dùng salt cố định/chung | Salt có độc lập cho từng record không? |
| `bcrypt.hashpw` với wrapper tự `[:72]` | Có thể âm thầm cắt mật khẩu dài | Thư viện xử lý ranh giới 72 byte ra sao? |
| `pbkdf2_hmac` với iterations hardcode cũ | Cost có thể thấp, khó nâng cấp | Có lưu iterations/PRF cùng mỗi record? |
| `hashlib.scrypt` không lưu `N/r/p` | Verify hoặc migration thiếu metadata | Format và giới hạn tham số được quản lý ra sao? |
| `argon2.PasswordHasher` không cấu hình/giám sát | Mặc định thay đổi theo phiên bản thư viện, cost có thể chưa phù hợp hạ tầng | Có quyết định cost bằng benchmark và version policy? |
| `except Exception: return False` quanh verifier | Che lỗi hạ tầng thành mật khẩu sai | Có phân biệt mismatch với corrupt hash/OOM/DB outage? |
| `hash(input) == stored` | Sinh salt mới làm so chuỗi sai | Đã dùng API `verify` chuyên dụng chưa? |
| `verify_any_scheme` thử lần lượt các hàm | Dễ tạo đường fallback và khó kiểm toán | Record có scheme identifier đáng tin không? |
| `set password_hash = ...` không có điều kiện | Dễ ghi đè password vừa đổi/reset | Có dùng version/CAS/transaction không? |
| Bản ghi hash trong `VARCHAR(60)` | Có thể cắt chuỗi PHC Argon2id | DB có lưu nguyên vẹn encoded hash không? |

Không phải mọi ứng dụng gọi `hashlib.sha256` đều sai: SHA-256 có thể phù hợp để lưu **digest tra cứu một reset token ngẫu nhiên cao entropy**, khác hoàn toàn với SHA-256 của mật khẩu con người. Phải đọc mục đích sử dụng trước khi thay API.

## 4. Chọn thuật toán và API hiện hành theo nhu cầu

### 4.1. Bảng quyết định

| Lựa chọn | Mục đích và đặc tính | Khi xem lại ứng dụng cũ |
| --- | --- | --- |
| **Argon2id** | Password hashing có chi phí bộ nhớ (`m`), thời gian (`t`), mức song song (`p`) | Thường là lựa chọn tốt cho hash mới khi hạ tầng cho phép; kiểm tra kiểu `id`, format PHC và ngân sách RAM |
| **scrypt** | KDF memory-hard, tham số `N/r/p` | Có thể dùng khi đã có thư viện/API đáng tin; ghi đủ metadata và kiểm soát memory limit |
| **bcrypt** | Password hashing với cost, format tự mô tả phổ biến | Có thể giữ verifier legacy; đặc biệt kiểm tra giới hạn hiệu lực khoảng 72 byte và cách triển khai xử lý input dài |
| **PBKDF2-HMAC** | Password KDF dựa trên PRF và số vòng lặp | Vẫn có vai trò ở môi trường/chính sách nhất định; không dùng số vòng cũ không đánh giá |
| **MD5/SHA-1/SHA-256 thuần** | Hàm băm tổng quát, rất nhanh | Không tạo password hash mới; lên kế hoạch migration/reset nếu từng dùng làm mật khẩu |
| **Mã hóa đảo ngược/encoding** | Giải mã được hoặc chỉ đổi biểu diễn | Không thay thế password hashing để xác minh đăng nhập |

Không có một dãy cost bất biến đúng cho mọi hệ thống và mọi thời điểm. Hãy dựa trên tiêu chuẩn mà tổ chức phải tuân thủ, khả năng phần cứng, rủi ro ngoại tuyến và **độ trễ/giới hạn tài nguyên khi hoạt động thật**. Tham số ví dụ ở các đoạn code bên dưới là dữ liệu minh họa, không phải khuyến nghị production.

### 4.2. API cấp cao và API cấp thấp

**API cấp cao** thường cung cấp:

```text
hash(password) -> encoded_hash (scheme + params + salt + digest)
verify(encoded_hash, password) -> MATCH/MISMATCH hoặc exception
needs_rehash(encoded_hash) -> true/false
```

**API cấp thấp** như hàm dẫn xuất scrypt/PBKDF2 thường trả raw key:

```text
derive(password_bytes, salt, N/r/p/iterations, dklen) -> bytes
```

Khi dùng cấp thấp, ứng dụng phải tự thiết kế **format có phiên bản**, sinh salt an toàn, kiểm tra tham số đầu vào, lưu metadata và so digest đúng cách. API cấp cao có thể giảm lỗi triển khai, nhưng **không tự bảo đảm** chính sách người dùng, input Unicode, rate limiting, migration hoặc an toàn phiên.

## 5. Ví dụ Python: thay một lời gọi hash nhanh bằng Argon2id

`argon2-cffi` cung cấp lớp `PasswordHasher`. Ví dụ này dùng cấu hình **để học API**; cần kiểm thử đúng phiên bản thư viện đã khóa trong dependency lockfile trước khi đưa vào môi trường thực.

```bash
python -m pip install argon2-cffi
```

### 5.1. Adapter tạo hash mới

```python
from argon2 import PasswordHasher
from argon2.low_level import Type
from argon2.exceptions import HashingError


CURRENT_HASHER = PasswordHasher(
    type=Type.ID,        # Chọn Argon2id, không suy từ mặc định.
    memory_cost=65536,   # KiB = 64 MiB, chỉ minh họa.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def hash_new_password(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("Password must be text")
    # Server phải kiểm tra request size, password policy,
    # breached-password list và KDF admission trước đây.
    try:
        return CURRENT_HASHER.hash(password)
    except (HashingError, MemoryError, OSError):
        # Không giảm cost, không fallback sang SHA-256/MD5.
        raise
```

Trong API cấp cao này, **salt được sinh ngẫu nhiên khi hash** và được ghi vào encoded hash. Không đặt salt cố định “cho dễ test” trong code production; không tái sử dụng salt giữa các bản ghi. Cũng không biến mật khẩu thành `password.encode()[:72]`: ứng dụng phải xử lý **toàn bộ giá trị được chấp nhận**.

### 5.2. Verify đúng hash đã lưu

```python
from dataclasses import dataclass
from enum import Enum, auto
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class VerifyStatus(Enum):
    MATCH = auto()
    MISMATCH = auto()
    INVALID_HASH = auto()
    UNSUPPORTED_SCHEME = auto()
    VERIFY_ERROR = auto()


@dataclass(frozen=True)
class VerifyResult:
    status: VerifyStatus
    needs_rehash: bool = False


def verify_argon2id(password: str, encoded_hash: str) -> VerifyResult:
    if not isinstance(password, str):
        return VerifyResult(VerifyStatus.VERIFY_ERROR)
    if not isinstance(encoded_hash, str) or len(encoded_hash) > 512:
        return VerifyResult(VerifyStatus.INVALID_HASH)
    if not encoded_hash.startswith("$argon2id$"):
        return VerifyResult(VerifyStatus.UNSUPPORTED_SCHEME)

    # Production: parse/allowlist giới hạn version, m, t, p
    # và độ dài các trường trước khi chạy KDF.
    try:
        CURRENT_HASHER.verify(encoded_hash, password)
    except VerifyMismatchError:
        return VerifyResult(VerifyStatus.MISMATCH)
    except InvalidHashError:
        return VerifyResult(VerifyStatus.INVALID_HASH)
    except (VerificationError, MemoryError, OSError):
        return VerifyResult(VerifyStatus.VERIFY_ERROR)

    try:
        need_upgrade = CURRENT_HASHER.check_needs_rehash(encoded_hash)
    except (InvalidHashError, ValueError, TypeError):
        return VerifyResult(VerifyStatus.VERIFY_ERROR)

    return VerifyResult(VerifyStatus.MATCH, need_upgrade)
```

Ở một số phiên bản phổ biến, `VerifyMismatchError` kế thừa `VerificationError`. Vì vậy thứ tự bắt exception là **mismatch trước, verification error sau**. Thư viện có thể thay đổi API giữa các phiên bản; việc pin phiên bản và test hợp đồng exception là cần thiết.

**Tiền kiểm tra** độ dài, tiền tố hash và dữ liệu từ DB chưa đủ để kiểm soát tài nguyên. Ứng dụng thực cần **parser/allowlist đáng tin cậy** bảo đảm tham số `m/t/p` trong PHC không thể bắt verifier dùng RAM/CPU vượt chính sách. Không tin một encoded hash do client gửi làm nguồn xác thực.

### 5.3. Test round-trip và salt

```python
demo_password = "example-long-unique-password-for-learning"
encoded_a = hash_new_password(demo_password)
encoded_b = hash_new_password(demo_password)

assert encoded_a.startswith("$argon2id$")
assert encoded_a != encoded_b  # Salt ngẫu nhiên khác nhau.
assert verify_argon2id(demo_password, encoded_a).status is VerifyStatus.MATCH
assert verify_argon2id(demo_password, encoded_b).status is VerifyStatus.MATCH
assert verify_argon2id("different", encoded_a).status is VerifyStatus.MISMATCH
```

**Không** kết luận password sai bằng phép so sánh:

```python
# SAI: mỗi lần hash tạo salt mới.
if CURRENT_HASHER.hash(user_input) == stored_hash:
    allow_login()
```

Phải dùng `verify(stored_hash, user_input)` để thư viện lấy **salt và cost của hash cũ**. Bản ghi có thể được tạo bởi cấu hình cũ vẫn có thể xác minh chính xác; sau đó mới kiểm tra có cần rehash không.

## 6. JavaScript/Node.js: tránh phụ thuộc vào hợp đồng cũ

Trong Node.js, một gói Argon2 có thể cung cấp API Promise `hash`/`verify`. Mẫu sau minh họa cách bọc API để lỗi không bị biến thành kết quả “mật khẩu sai”:

```javascript
import argon2 from "argon2";

const HASH_OPTIONS = Object.freeze({
  type: argon2.argon2id,
  memoryCost: 65536, // KiB, chỉ minh họa
  timeCost: 3,
  parallelism: 1,
  saltLength: 16,
  hashLength: 32,
});

export async function hashNewPassword(password) {
  if (typeof password !== "string") {
    throw new TypeError("Expected password string");
  }
  // Validate request/body, policy, KDF admission trước đây.
  return argon2.hash(password, HASH_OPTIONS);
}

export async function verifyExistingPassword(password, encodedHash) {
  if (typeof password !== "string" ||
      typeof encodedHash !== "string" ||
      encodedHash.length > 512) {
    return { status: "INVALID_INPUT" };
  }
  if (!encodedHash.startsWith("$argon2id$")) {
    return { status: "UNSUPPORTED_SCHEME" };
  }

  try {
    // API của gói này thường trả boolean khi verify thành công.
    const matches = await argon2.verify(encodedHash, password);
    return { status: matches ? "MATCH" : "MISMATCH" };
  } catch (_err) {
    // Không log password/encodedHash hoặc toàn bộ request.
    return { status: "VERIFY_ERROR" };
  }
}
```

**Đừng coi `async` là không tốn tài nguyên.** Các phép Argon2id vẫn sử dụng RAM/CPU, bất kể được thực thi qua worker/libuv hay thư viện native. Đặt **giới hạn số phép KDF đồng thời** và kiểm soát hàng đợi.

Lời gọi API trong ví dụ cần được xác nhận với **phiên bản package đang pin**, vì tên options, kiểu trả về và quy tắc throw có thể thay đổi khi nâng cấp. Không nâng một major version của gói password hashing như thay một thư viện UI: phải có kiểm thử round-trip, legacy verify và xử lý lỗi trước khi rollout.

## 7. Bcrypt: không nhầm một API còn sử dụng được với hành vi legacy

Bcrypt vẫn xuất hiện rộng rãi trong hệ thống đang hoạt động. Vấn đề cần chú ý không chỉ là cost, mà còn **cách thư viện chuyển password thành byte** và giới hạn lịch sử **khoảng 72 byte**.

### 7.1. Ví dụ Python dùng API bcrypt

```python
import bcrypt


def hash_new_with_bcrypt(password: str) -> bytes:
    raw = password.encode("utf-8", errors="strict")
    # Không tự cắt ngắn nếu vượt giới hạn truyền thống.
    if len(raw) > 72:
        raise ValueError("Unsupported bcrypt input byte length")
    # rounds chỉ minh họa cách truyền cost.
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12))


def verify_bcrypt_legacy(password: str, encoded_hash: bytes) -> bool:
    # Phải dùng đúng contract của thư viện và bản ghi lịch sử.
    return bcrypt.checkpw(
        password.encode("utf-8", errors="strict"),
        encoded_hash,
    )
```

Ở một số triển khai bcrypt cũ, phần sau 72 byte **bị bỏ qua**; thư viện hoặc phiên bản khác có thể **từ chối** đầu vào vượt giới hạn. Đừng âm thầm thêm `[:72]` vào wrapper “để tương thích”, vì hai mật khẩu khác nhau ở hậu tố có thể trở thành cùng đầu vào xác minh.

**Không khuyến khích chuyển mọi hệ thống từ bcrypt sang Argon2id chỉ bằng cách đổi tên thuật toán trong encoded hash.** Thư viện verify phải biết đúng format, salt, cost và bytes trước đây. Với tài khoản legacy, cần một lộ trình migration có kiểm soát; trong trường hợp không thể xác minh tương thích an toàn, sử dụng reset/recovery.

### 7.2. Vì sao bcrypt legacy cần metadata lịch sử?

| Điều cần biết | Rủi ro nếu không biết |
| --- | --- |
| Phiên bản/prefix hash | Chọn sai verifier hoặc decode không đúng |
| Quy tắc chuyển Unicode sang byte | Password nhìn giống nhau nhưng byte khác |
| Có truncate hay reject khi vượt 72 byte | Sai nghĩa “mật khẩu hiện tại” của bản ghi |
| Cost đã dùng | Không thể benchmark hoặc đánh giá nâng cấp chính xác |
| Wrapper pre-hash trước bcrypt (nếu từng có) | Hash mới/verify mới không tương thích |
| Salt/encoding của dữ liệu lịch sử | Có thể không parse được hoặc dễ tạo fallback nguy hiểm |

Thay đổi cách diễn giải mật khẩu trong verifier có thể **khóa account cũ** hoặc, ngược lại, chấp nhận những giá trị trước đây không được xem là tương đương. Không tùy ý thử toàn bộ biến thể Unicode/truncation để đạt MATCH.

## 8. Scrypt/PBKDF2: API cấp thấp không sai, nhưng dễ làm thiếu metadata

`hashlib.scrypt` và `hashlib.pbkdf2_hmac` trong Python là ví dụ các API dẫn xuất khóa có thể dùng trong password hashing theo thiết kế đúng. Chúng **không tự đóng gói một format password hash hoàn chỉnh** cho ứng dụng.

### 8.1. Scrypt: tạo derived key với salt mới

```python
import hashlib
import hmac
import secrets


def make_scrypt_record(password: str) -> dict:
    salt = secrets.token_bytes(16)
    params = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
    derived = hashlib.scrypt(
        password.encode("utf-8", errors="strict"),
        salt=salt,
        **params,
    )
    return {
        "scheme": "scrypt",
        "salt": salt,
        "digest": derived,
        **params,
    }


def verify_scrypt_record(password: str, record: dict) -> bool:
    # Production: validate scheme, salt/digest length và n/r/p/dklen,
    # dùng record server-side, chống parameter-based DoS.
    derived = hashlib.scrypt(
        password.encode("utf-8", errors="strict"),
        salt=record["salt"],
        n=record["n"],
        r=record["r"],
        p=record["p"],
        dklen=record["dklen"],
    )
    return hmac.compare_digest(derived, record["digest"])
```

Tham số `2**14, r=8, p=1` chỉ nhằm minh họa API, **không phải chuẩn cost hiện hành**. Một số thư viện/runtimes có giới hạn bộ nhớ mặc định có thể không chấp nhận mọi cấu hình; việc lựa chọn `N/r/p` phải đi qua benchmark và chính sách tài nguyên.

### 8.2. PBKDF2-HMAC: giữ PRF, iterations và salt

```python
def make_pbkdf2_record(password: str) -> dict:
    salt = secrets.token_bytes(16)
    prf = "sha256"
    iterations = 200_000  # Giá trị minh họa, không phải khuyến nghị.
    derived = hashlib.pbkdf2_hmac(
        prf, password.encode("utf-8", errors="strict"),
        salt, iterations, dklen=32
    )
    return {
        "scheme": "pbkdf2-hmac",
        "prf": prf,
        "iterations": iterations,
        "salt": salt,
        "digest": derived,
    }


def verify_pbkdf2_record(password: str, record: dict) -> bool:
    # Production phải validate allowlist PRF, iterations, length và salt.
    derived = hashlib.pbkdf2_hmac(
        record["prf"], password.encode("utf-8", errors="strict"),
        record["salt"], record["iterations"],
        dklen=len(record["digest"]),
    )
    return hmac.compare_digest(derived, record["digest"])
```

Điểm cần nhận ra:

- **Hash mới:** sinh salt mới, sử dụng chính sách cost hiện hành.
- **Verify:** dùng **salt, PRF, iterations, tham số và output length đã lưu**, không thay bằng giá trị cấu hình mới trong lúc verify.
- **Rehash:** chỉ tạo bản ghi mới sau khi verify MATCH và cần nâng cấp; phải cập nhật DB bằng điều kiện chống race.
- **Lưu trữ:** trong production, byte `salt`/`digest` cần được lưu nhị phân hoặc mã hóa Base64 theo một format có phiên bản rõ, không lưu một biểu diễn `repr(bytes)` tự chế.

Không suy ra `PBKDF2-HMAC-SHA256` là “SHA-256 thuần”. PBKDF2 bao gồm cơ chế lặp theo mật khẩu và salt; nhưng nếu số vòng quá ít, nó vẫn có thể yếu theo yêu cầu hiện hành.

## 9. Dấu hiệu cấu hình đã cũ dù API vẫn hoạt động

### 9.1. Tham số chi phí thấp

Một encoded hash có thể được tạo nhiều năm trước bằng work factor thấp. Thư viện hiện tại vẫn verify được, vì nó sử dụng tham số **đã lưu trong record**. Đó là hành vi đúng để duy trì tính tương thích, không chứng minh record mạnh theo chính sách ngày nay.

Ví dụ:

```text
Record X: Argon2id, m thấp, t thấp, salt S_X
Record Y: Argon2id, m/t mới, salt S_Y

Verify(X) vẫn hợp lệ nếu password đúng.
Nhưng X có thể bị đánh dấu needs_rehash.
```

Không thể nâng bảo mật chỉ bằng cách **sửa `m=...` hoặc `t=...` trong PHC string**: digest được tạo với tham số cũ, nên việc sửa metadata làm record không còn diễn giải đúng. Phải có **mật khẩu vừa được verify thành công** để tạo hash mới.

### 9.2. Salt cố định, sai nguồn ngẫu nhiên hoặc bị tái sử dụng

```python
# SAI: salt cố định làm nhiều account có thể dùng chung kết quả.
SALT = b"same-salt-for-all-users"

# SAI: tự sinh salt từ username hoặc thời gian.
salt = user_id.encode("utf-8")
```

Salt nên do **CSPRNG** tạo riêng cho mỗi lần hash mới hoặc để thư viện cấp cao tạo tự động. Salt không cần giấu như pepper, nhưng cần **ngẫu nhiên và không được tái sử dụng có chủ ý** giữa các bản ghi mới.

### 9.3. Định dạng lưu trữ bị cắt

Một schema `VARCHAR(60)` có thể phù hợp với format bcrypt thông dụng dài 60 ký tự, nhưng chuỗi PHC Argon2id thường dài hơn. Nếu DB/ORM cắt chuỗi, verifier báo invalid hash; **không** coi đó là nhập sai rồi ghi đè hash từ mật khẩu chưa được chứng minh.

Lưu trọn scheme, version, cost, salt và digest; kiểm tra round-trip của hash qua database và các API serialization.

### 9.4. Thư viện đổi mặc định nhưng không có policy version

Nếu code chỉ gọi `PasswordHasher()` không cấu hình, một bản cập nhật thư viện có thể thay đổi **mặc định thuật toán hoặc cost** theo chính sách nhà phát triển. Điều này có thể là cải thiện bảo mật, nhưng cũng làm thay đổi RAM/latency và khiến việc đối soát bản ghi khó dự đoán.

Tốt hơn nên xác định rõ:

```text
password_hashing_policy:
    new_scheme: argon2id
    cost_profile: approved-profile-vN
    input_profile: utf8-raw-vN (hoặc Unicode profile đã duyệt)
    supported_legacy_schemes: allowlist có hạn
```

Các giá trị `vN` ở đây là **nhãn khái niệm** chứ không phải một định dạng cần copy máy móc. Việc cấu hình tường minh cần đi cùng **quy trình nâng cấp định kỳ có kiểm soát**, tránh giữ mãi cấu hình cũ chỉ vì đã pin.

## 10. Tránh biến migration thành đường hạ cấp

Định dạng hash lịch sử có thể cần verify để người dùng tiếp tục truy cập. Nhưng một adapter có fallback tùy ý rất dễ tạo lỗ hổng:

```python
# MẪU KHÔNG AN TOÀN: tuyệt đối không triển khai kiểu này.
def unsafe_verify(password, stored):
    if try_argon2id(password, stored):
        return True
    if try_bcrypt(password, stored):
        return True
    if try_old_fast_hash(password, stored):
        return True
    return False
```

Ở ví dụ sai này, code không phân biệt **MISMATCH** với **lỗi format/KDF**, thử các thuật toán không dựa trên metadata đáng tin cậy và có thể cho dữ liệu/tên scheme không hợp lệ đi vào verifier yếu.

### 10.1. Dùng định tuyến scheme có danh sách cho phép

```text
credential.scheme = argon2id
    -> verify bằng adapter Argon2id, chỉ đọc cost hợp lệ

credential.scheme = bcrypt
    -> verify bằng adapter bcrypt legacy đúng version

credential.scheme = scrypt
    -> verify bằng scrypt với N/r/p/salt/dklen đã lưu

credential.scheme = pbkdf2-hmac
    -> verify bằng PBKDF2 với PRF/iterations/salt đã lưu

credential.scheme không được hỗ trợ
    -> UNSUPPORTED_SCHEME, KHÔNG thử tất cả thuật toán
```

Nếu dữ liệu của hệ thống có format tự mô tả scheme, vẫn phải **kiểm tra allowlist**; không tin tên scheme hay tham số do client cung cấp. Nếu các record lịch sử không lưu scheme rõ ràng, cần một bước kiểm kê/migration có kiểm soát ở tầng dữ liệu, không dựa vào “hash dài 32 ký tự chắc là MD5” như quy tắc vĩnh viễn.

### 10.2. Rehash-on-login sau MATCH

```mermaid
flowchart TD
    A[Đọc credential và metadata] --> B[Chọn verifier theo scheme allowlist]
    B --> C{Kết quả verify?}
    C -->|MISMATCH| D[Từ chối đăng nhập, không thay hash]
    C -->|INVALID / ERROR| E[Fail closed, xử lý dữ liệu hoặc recovery]
    C -->|MATCH| F[Kiểm tra account state/MFA theo chính sách]
    F --> G{Scheme/cost còn phù hợp?}
    G -->|Có| H[Tiếp tục quyết định phiên]
    G -->|Không| I[Hash password vừa nhập bằng Argon2id + salt mới]
    I --> J[CAS UPDATE nếu version/hash cũ chưa thay đổi]
    J -->|Thành công| H
    J -->|Conflict| K[Không ghi đè; đánh giá lại trạng thái credential/phiên]
```

Phải dùng **mật khẩu người dùng vừa nhập và đã verify thành công**, không phải hash cũ, để tạo Argon2id hash mới. Không thể “chuyển đổi” một MD5 digest thành Argon2id hash của mật khẩu gốc chỉ bằng cách băm lại digest.

### 10.3. Pseudocode giao diện di trú

```text
function authenticate_and_upgrade(account_id, supplied_password):
    credential = repository.load(account_id)
    if credential is unavailable:
        return AUTHENTICATION_UNAVAILABLE

    verifier = approved_verifier_for(credential.scheme)
    if verifier is absent:
        return SECURE_RECOVERY_REQUIRED

    result = verifier.verify(
        supplied_password,
        credential.encoded_hash,
        credential.input_profile
    )
    if result == MISMATCH:
        return INVALID_CREDENTIALS
    if result != MATCH:
        return AUTHENTICATION_UNAVAILABLE

    enforce_account_state_and_step_up_policy()

    if policy.requires_rehash(credential):
        replacement = current_hasher.hash_new(supplied_password)
        outcome = repository.compare_and_swap(
            account_id,
            credential.version,
            credential.encoded_hash,
            replacement,
        )
        if outcome == CONFLICT:
            return RECHECK_CREDENTIAL_AND_SESSION_POLICY
        if outcome == DB_ERROR:
            return AUTHENTICATION_UNAVAILABLE_OR_POLICY_DEFINED_RETRY

    return SESSION_DECISION_UNDER_AUTHENTICATION_POLICY
```

Đây là **pseudocode**, không phải code runnable. Với ứng dụng thật, cần xử lý transaction, hạn mức retry, commit outcome unknown, thu hồi session và quyết định liệu rehash failure có chặn login hay không theo **chính sách rủi ro**; tuyệt đối không tự trả success khi dữ liệu credential đã thay đổi trái kỳ vọng.

### 10.4. Compare-and-swap ở database

```sql
-- Pseudocode PostgreSQL: bind tham số, chạy trong transaction.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_hash = :expected_old_hash
RETURNING credential_version;
```

Nếu không cập nhật hàng nào, **không** thử bỏ điều kiện version để ghi đè. Có thể một request đổi/reset mật khẩu đã commit trong lúc login đang rehash. Khi biết state đã thay đổi, ứng dụng cần đánh giá lại quyền phiên, không mặc nhiên cấp session dựa trên chứng cứ cũ.

Nếu cơ sở dữ liệu so chuỗi theo **collation không phân biệt hoa/thường**, việc so encoded hash ở CAS cần dùng phép so **chính xác byte/ký tự**; bản ghi Base64 phân biệt chữ hoa/thường. `credential_version` giúp thể hiện xung đột rõ hơn.

## 11. Xử lý lỗi thư viện: không biến operational failure thành “mật khẩu sai”

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| `MATCH` | KDF xác minh đúng bản ghi | Kiểm tra account/MFA/session; có thể rehash |
| `MISMATCH` | Mật khẩu không khớp với hash hợp lệ | Từ chối; rate limit/backoff theo policy |
| `INVALID_HASH` | Dữ liệu lưu bị hỏng/cắt/metadata sai | Fail closed; điều tra hoặc recovery |
| `UNSUPPORTED_SCHEME` | Scheme không thuộc allowlist hỗ trợ | Không thử fallback; migration/reset |
| `VERIFY_ERROR` | Lỗi runtime/thư viện/KDF, cạn RAM | Fail closed, alert và kiểm soát tải |
| `DB_UNAVAILABLE` | Không có bản ghi đáng tin để verify | Không cấp session; xử lý availability |
| `REHASH_CONFLICT` | Record thay đổi sau verify | Không ghi đè; đánh giá lại credential/session |

Không dùng:

```python
# SAI: che tất cả lỗi thành password mismatch.
try:
    result = verify(password, stored_hash)
except Exception:
    result = False
```

Ví dụ, lỗi do tham số Argon2id trong hash vượt giới hạn hoặc do thư viện không cấp phát được RAM **không chứng minh** người dùng gõ sai. Nếu cộng vào bộ đếm backoff, một sự cố hạ tầng có thể khiến người dùng thật bị khóa hàng loạt.

**Cách tách tầng:** adapter phân loại kết quả nội bộ; lớp HTTP có thể trả một phản hồi công khai đủ chung để tránh liệt kê tài khoản; hệ thống quan sát ghi **mã lỗi không chứa bí mật** để vận hành. Tránh trả chi tiết thuật toán, salt, hash, stack trace hoặc trạng thái account trong thông báo cho người chưa xác thực.

## 12. Unicode, byte length và hợp đồng API qua các phiên bản

Password hashing xử lý **byte**, nhưng nhiều API ứng dụng nhận `string`. JavaScript `String.length` đếm UTF-16 code units; Python `len(str)` đếm Unicode code points; UTF-8 có thể dùng nhiều byte cho một code point. Một thư viện legacy có thể biến đổi Unicode trước hash, trong khi bản mới dùng nguyên byte đầu vào.

### 12.1. Hai cách biểu diễn có thể nhìn giống nhau

```python
import unicodedata

composed = "\u00e9"    # é dựng sẵn
decomposed = "e\u0301" # e + combining accent

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
```

Đừng âm thầm thêm `strip()`, `lower()`, `NFC` hoặc `NFKC` cho mọi account khi nâng thư viện. Nếu bản ghi cũ được tạo từ raw UTF-8, đổi input profile trước verify có thể khiến password đúng bị từ chối hoặc làm thay đổi tập giá trị được chấp nhận.

**Hướng xử lý:** xác định input profile có phiên bản, giữ verifier lịch sử đúng format trong thời gian migration, rồi yêu cầu chọn mật khẩu mới hoặc rehash có kiểm soát. Không thử vô hạn mọi biến thể normalization/truncation để tìm MATCH.

### 12.2. Bcrypt 72 byte không phải 72 ký tự

Nếu thư viện bcrypt cũ chỉ dùng 72 byte đầu, hai mật khẩu khác nhau ở phần sau có thể bị coi như một. Với emoji hoặc tiếng Việt có dấu, **72 byte** có thể tương ứng số ký tự thấp hơn nhiều. Nâng API bcrypt phải có test đúng giới hạn và hành vi **truncate vs reject**; với hash mới không chấp nhận âm thầm cắt hậu tố.

**Không** lấy giới hạn bcrypt áp cho Argon2id, scrypt hoặc PBKDF2; chúng có hợp đồng đầu vào và giới hạn tài nguyên riêng. Nên hỗ trợ password/passphrase dài trong một giới hạn kỹ thuật hợp lý để chống request quá lớn.

## 13. Quản lý vòng đời thư viện và dependency

Ngay cả khi thuật toán đúng, package không còn được cập nhật hoặc được cài từ nguồn không tin cậy có thể gây rủi ro. Vòng đời thư viện phải là một phần của việc vận hành password hashing.

### 13.1. Những việc cần xác minh khi chọn thư viện

1. **Nguồn gốc:** package có phải dự án chính thức/được tổ chức phê duyệt? Có nguy cơ tên gói giống nhau (*typosquatting*)?
2. **Tình trạng bảo trì:** có bản sửa lỗi, thông báo bảo mật, nhà phát triển hoạt động và hỗ trợ runtime đang dùng không?
3. **Hợp đồng API:** `hash`/`verify` trả gì, ném ngoại lệ nào, xử lý Unicode/byte và cost ra sao?
4. **Định dạng dữ liệu:** có tự mô tả scheme/version/params/salt/digest? Có kiểm tra input untrusted trước KDF không?
5. **Cấu hình bảo mật:** có chọn rõ Argon2id, salt length, work factor và giới hạn input không?
6. **Môi trường thực thi:** package có hỗ trợ bản Python/Node/OS/CPU kiến trúc đang triển khai và giới hạn RAM không?
7. **Khả năng nâng cấp:** hash tạo ở version cũ có verify ở version mới không? Có kế hoạch migration nếu thay format không?
8. **Chuỗi cung ứng:** có lockfile, kiểm soát dependency và giám sát advisory/vulnerability không?

Không có tiêu chí nào tự mình đủ. Một gói được cài hàng triệu lần vẫn có thể bị lỗi; ngược lại một thư viện ít phổ biến không tự động sai nếu được bảo trì và đánh giá đầy đủ.

### 13.2. Pin phiên bản không đồng nghĩa pin vĩnh viễn

Một thiết kế tốt có **lockfile và cập nhật có kiểm soát**:

```text
Thử nghiệm:
  - pin phiên bản runtime và thư viện trong lockfile
  - test round-trip hash/verify với sample giả
  - test legacy hash format và input Unicode
  - test exception, memory/cost limits

Rollout:
  - triển khai canary theo tỷ lệ nhỏ
  - theo dõi latency, RAM, VERIFY_ERROR và mismatch bất thường
  - có kế hoạch rollback code KHÔNG làm mất tương thích record mới

Vận hành:
  - xem advisory/update định kỳ
  - thay thư viện không còn được hỗ trợ theo kế hoạch
```

Chỉ pin mà không rà soát update có thể giữ mãi lỗ hổng đã được sửa. Chỉ nâng tự động không kiểm thử có thể làm thay đổi default work factor, kiểu input hoặc ngoại lệ, gây outage đăng nhập. Nên dùng **kiểm thử, giám sát, canary và kiểm soát thay đổi**.

### 13.3. Thận trọng với rollback

Một bản mới có thể bắt đầu **tạo Argon2id hash mới**; nếu rollback code xuống bản cũ **không biết verify Argon2id**, các account vừa đổi password có thể không đăng nhập được. Trước khi bật hash format mới:

- Deploy khả năng **verify định dạng mới** rộng rãi trước.
- Chỉ sau đó cho phép **tạo hash mới** theo scheme/cost mới.
- Bảo đảm rollback code vẫn có khả năng đọc các record vừa được tạo.
- Đo tỷ lệ legacy, kiểm soát rehash và có phương án recovery.

Đây là chiến lược **expand-then-migrate**: mở rộng khả năng đọc trước rồi đổi đường ghi, thay vì đổi cả hai đồng thời một cách khó rollback.

## 14. Lộ trình thay API lỗi thời trong một hệ thống đang hoạt động

### Giai đoạn 1 — Kiểm kê và phân loại

Trước khi sửa, xác định:

- Mọi endpoint **tạo hash**: đăng ký, đổi password, reset, initial credential, quản trị.
- Mọi endpoint **verify**: đăng nhập, current password khi đổi, step-up/re-auth, API nội bộ.
- Các **scheme và encoded format** hiện diện trong DB, phân bố cost và salt length.
- Bản runtime, package, API và wrapper đang hoạt động, cùng trạng thái bảo trì.
- Các account/passwordless/SSO không có hash nội bộ.
- Trường hợp Unicode normalization, bcrypt truncation hoặc pre-hash legacy.

Không tìm kiếm trong các file rồi tự động thay tất cả chuỗi `md5` bằng Argon2id: MD5 cũng có thể đang dùng cho checksum không liên quan, còn bản ghi hash cũ cần một verifier riêng để di trú.

### Giai đoạn 2 — Chốt chính sách mới

Định nghĩa rõ:

```text
NEW:
  scheme: Argon2id
  cost: profile đã benchmark trên hạ tầng thực
  salt: sinh bằng CSPRNG ở mỗi lần hash
  storage: encoded PHC không cắt
  input: Unicode policy và giới hạn byte rõ ràng

VERIFY:
  allowlist theo scheme lịch sử đã được duyệt
  format/cost validation trước khi chạy KDF
  phân loại MATCH / MISMATCH / INVALID / ERROR

MIGRATION:
  sau verify thành công thì rehash khi cần
  CAS/credential_version để ngăn race
  recovery/reset nếu format legacy không thể xử lý an toàn
```

### Giai đoạn 3 — Triển khai adapter và kiểm thử

Không viết custom Argon2id/bcrypt/KDF. Viết **adapter** quanh thư viện chuyên dụng, giữ API thống nhất ở tầng nghiệp vụ. Kiểm thử cả success, wrong password, hash hỏng, cost quá cao, KDF OOM, Unicode và concurrent password change.

### Giai đoạn 4 — Đổi đường ghi và nâng cấp dần

Đặt **mọi hash mới** về scheme hiện hành; giữ verifier legacy được cho phép. Nâng cấp hash khi người dùng xác minh thành công và thực hiện CAS. Với tài khoản không còn đăng nhập hoặc hash quá yếu/không thể xác minh an toàn, dùng luồng **reset có bằng chứng một lần** theo chính sách thay vì chờ mãi.

### Giai đoạn 5 — Theo dõi và loại bỏ legacy

Theo dõi tỷ lệ hash theo scheme và cost, số lần rehash thành công/thất bại, lỗi verify và tác động RAM/latency. Khi phần lớn tài khoản đã được nâng, xác định thời điểm tắt verifier cũ và kế hoạch thông báo/khôi phục cho nhóm còn lại.

**Lưu ý:** nâng record đang lưu **không thu hồi được bản hash cũ** mà kẻ tấn công có thể đã lấy trong một sự cố trước đó. Nếu đã xảy ra breach, phải đánh giá bắt buộc đổi password, thu hồi phiên, MFA và thông báo; rehash đơn thuần không giải quyết hết nguy cơ.

## 15. Backoff, session và xử lý tài nguyên khi thay API

Một lần nâng API có thể tăng memory/time cost của mỗi phép verify. Nếu tăng cost nhưng không đo tải, hệ thống có thể **bị quá tải ngay trên traffic đăng nhập hợp pháp** hoặc bị DoS bằng request đồng thời.

### 15.1. Bài toán RAM minh họa

Ví dụ một cấu hình Argon2id dùng `memory_cost=65536 KiB`, tức khoảng **64 MiB** RAM làm việc theo tham số. Với 20 phép verify đồng thời:

\[
20\times64\ \text{MiB}=1280\ \text{MiB}\approx1.25\ \text{GiB}.
\]

Đây là **ước tính để học**, chưa gồm overhead tiến trình, request buffers và hệ thống khác. Không lấy số 64 MiB làm khuyến nghị bắt buộc; cần benchmark và điều chỉnh theo threat model.

### 15.2. Những kiểm soát đi cùng

- **Rate limiting/backoff** theo account/actor/source; chống brute force và password spraying.
- **KDF concurrency/admission control** trước lời gọi memory-hard KDF.
- **Giới hạn kích thước password/input** và request body, không truncate âm thầm.
- **Timeout và phân loại lỗi** khi DB/Redis/KDF không khả dụng; không fallback sang hash nhanh.
- **MFA/passkey** và chính sách phiên, không cấp full session chỉ vì KDF verify trả MATCH.
- **Theo dõi RAM và p95/p99 latency** khi rollout cost mới.

Nếu một session bị đánh cắp, đối thủ có thể muốn đổi mật khẩu; yêu cầu xác minh current password hoặc step-up phù hợp. Khi reset/đổi password, thực thi chính sách thu hồi session/refresh token và không giả định đổi hash làm JWT đã phát hành tự vô hiệu.

## 16. Lỗi thường gặp khi “nâng cấp thư viện”

| Lỗi | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Chỉ thay `md5(...)` bằng `argon2.hash(...)` ở login | Hash cũ không thể verify bằng format mới | Tách verifier legacy và new-hash writer |
| Tạo Argon2id hash mới bằng cách băm MD5 digest cũ | Không bảo vệ đúng mật khẩu gốc | Rehash từ mật khẩu vừa verify; hoặc reset |
| Xóa verifier bcrypt trước khi các account cũ nâng cấp | Người dùng bị khóa | Expand read support trước migrate/write |
| Thay Unicode normalization mặc định | Mật khẩu trước kia đúng có thể sai | Version input profile, migration có kiểm soát |
| Dùng `SHA256(password + salt)` vì có salt | Vẫn là hash nhanh | Password KDF với cost phù hợp |
| Dùng cost Argon2id từ bất kỳ record mà không kiểm tra | Dữ liệu sai/malicious có thể gây OOM | Parser/allowlist/cost limits |
| Khi KDF lỗi, fallback sang SHA-256 để tiếp tục | Tạo hash mới rất yếu | Fail closed và điều tiết tải |
| Bắt mọi exception của verifier thành `False` | Che lỗi hạ tầng, tạo lockout sai | Phân loại mismatch và operational error |
| Rehash mà không kiểm tra credential version | Ghi đè password vừa đổi/reset | CAS/transaction |
| DB `VARCHAR(60)` cắt Argon2id PHC | Hash mới malformed, account không login được | Schema lưu hash đầy đủ và round-trip test |
| Nhầm bcrypt 72 byte với 72 Unicode ký tự | Truncation hoặc lỗi login ngoài dự kiến | Kiểm soát byte theo contract thư viện |
| Nâng gói mà không pin/test hash từ version cũ | Hỏng verify hoặc đổi default cost | Lockfile, regression tests và canary |
| Rollback code không biết đọc format hash mới | Account vừa cập nhật không login được | Expand-then-migrate, kiểm tra backward compatibility |
| Coi kết quả verify MATCH là đủ cấp session | Bỏ qua MFA/trạng thái account | Account/session/risk checks |
| Log encoded hash để debug migration | Tạo kho dữ liệu cho offline cracking | Redact logs/APM, chỉ log mã lỗi an toàn |

## 17. Kiểm thử tính tương thích giữa các phiên bản

Một bộ test tốt không chỉ chứng minh rằng **hash và verify trong cùng một phiên bản** hoạt động. Phải kiểm tra **dữ liệu do version cũ tạo** có được code mới giải thích đúng không.

### 17.1. Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Hash password mới bằng Argon2id | Encoded PHC đầy đủ, salt mới, cost đúng policy |
| Hash cùng password hai lần | Hai hash khác nhau nhưng verify cùng MATCH |
| Verify password sai | `MISMATCH`, không cấp session |
| Verify hash bị cắt/hỏng | `INVALID_HASH` hoặc lỗi dữ liệu, không ghi đè |
| Record dùng scheme ngoài allowlist | `UNSUPPORTED_SCHEME`, không thử fallback |
| Record có `m/t/p` vượt giới hạn | Chặn trước KDF tốn tài nguyên |
| KDF hết RAM | `VERIFY_ERROR`, không fallback SHA-256 |
| Hash cũ Argon2id cost thấp | Verify theo cost cũ; đánh dấu needs_rehash |
| Rehash trên MATCH | Hash mới + salt mới, CAS chống ghi đè |
| Password đổi đồng thời với rehash | CAS conflict, không phục hồi mật khẩu cũ |
| Bcrypt lịch sử với password hơn 72 byte | Hành vi theo library/version thật, không tự cắt mới |
| Bcrypt/các phiên bản wrapper cũ | Verify đúng format theo allowlist và migration |
| Scrypt record cũ | Giữ đúng salt/N/r/p/dklen, kiểm tra cost |
| PBKDF2 record cũ | Giữ đúng PRF/iterations/salt, kiểm tra cost |
| Unicode raw vs NFC | Verify theo input profile có phiên bản |
| Account không tồn tại | Phản hồi chống enumeration; limiter bảo vệ dummy KDF nếu có |
| Login/signup đồng thời lớn | Có giới hạn KDF concurrency, không OOM |
| DB timeout hoặc unknown commit | Không khẳng định thao tác đổi credential thành công |
| Reset token đã dùng/hết hạn | Không cập nhật credential; one-time consume |
| Rollback deployment code | Vẫn đọc/verify được format hash vừa tạo |
| Logs, APM và metrics | Không chứa password, encoded hash, pepper, token |

### 17.2. Unit test round-trip và lỗi

```python
def test_new_hash_round_trip() -> None:
    password = "test-only-long-independent-passphrase"
    a = hash_new_password(password)
    b = hash_new_password(password)
    assert a != b
    assert verify_argon2id(password, a).status is VerifyStatus.MATCH
    assert verify_argon2id(password, b).status is VerifyStatus.MATCH
    assert verify_argon2id("wrong", a).status is VerifyStatus.MISMATCH


def test_unsupported_and_invalid() -> None:
    unsupported = verify_argon2id("demo", "$2b$12$legacy-placeholder")
    invalid = verify_argon2id("demo", "$argon2id$" + "x" * 600)
    assert unsupported.status is VerifyStatus.UNSUPPORTED_SCHEME
    assert invalid.status is VerifyStatus.INVALID_HASH
```

Test khác cần giả lập lỗi DB, KDF OOM và cập nhật CAS đồng thời; dùng **test double** thay vì chủ động làm cạn RAM trên production. Không dùng mật khẩu thật, hash production hoặc reset token thật làm test fixture.

### 17.3. Kiểm thử migration nhiều bước

```text
GIVEN credential.version = 7, scheme = legacy
AND password P được legacy verifier xác minh MATCH
WHEN tạo Argon2id hash H mới và thực hiện CAS
THEN chỉ thay H nếu credential/version vẫn là bản đã verify
AND version tăng đúng một lần
AND record mới verify(P) == MATCH
AND verifier legacy không được dùng để tạo hash mới

GIVEN request đổi password đã đưa version thành 8
WHEN login cũ định ghi H dựa trên version 7
THEN CAS thất bại
AND credential version 8 không bị ghi đè
AND login không được tự cấp session nếu policy yêu cầu đánh giá lại
```

## 18. Bài tập tình huống

### Tình huống A: API hash nhanh còn chạy được

Một ứng dụng dùng `hashlib.md5(password)` từ nhiều năm trước. Sau khi nâng Python, hàm vẫn trả digest bình thường, nên nhóm khẳng định “API chưa bị xóa thì không lỗi thời”.

**Phân tích:** Việc thư viện cung cấp MD5 cho mục đích tổng quát không biến nó thành cơ chế lưu mật khẩu an toàn. Đối thủ có hash DB sẽ thử ứng viên cực nhanh. Cần dừng tạo hash mới bằng MD5, xây verifier migration có giới hạn, nâng sang KDF phù hợp sau MATCH hoặc yêu cầu reset.

### Tình huống B: PBKDF2 cũ với iterations rất thấp

Hệ thống vẫn dùng PBKDF2-HMAC đúng API, nhưng `iterations` là một hằng số được chọn từ nhiều năm trước và chưa từng benchmark lại.

**Phân tích:** API chưa chắc deprecated; **chính sách tham số** mới là phần có thể lỗi thời. Kiểm kê số vòng trong từng record, chọn mục tiêu chi phí theo tiêu chuẩn/hạ tầng hiện hành và rehash khi mật khẩu được xác minh.

### Tình huống C: nâng thư viện đổi mặc định Argon2

Một bản cập nhật package thay đổi thông số mặc định, khiến hash mới tốn RAM nhiều hơn. Dịch vụ đăng ký bắt đầu có nhiều lỗi OOM.

**Phân tích:** Phải pin/test các lựa chọn cấu hình và benchmark concurrency. Không tự giảm xuống SHA-256 khi quá tải; áp dụng admission control, thiết kế policy version, theo dõi rollout và chọn cost phù hợp.

### Tình huống D: mã cũ thử fallback sau mismatch

Khi Argon2id trả mismatch, ứng dụng thử tiếp bcrypt và MD5 với cùng chuỗi lưu cho tới khi có một verifier trả MATCH.

**Phân tích:** Đây là đường fallback mơ hồ, có thể dẫn đến downgrade và oracle. Mỗi record phải chọn **một scheme được tin cậy**; lỗi mismatch không phải lý do thử một thuật toán khác.

### Tình huống E: hash bị cắt trong database

Một dự án thay bcrypt bằng Argon2id nhưng vẫn dùng cột `VARCHAR(60)`. Hash mới ghi thành công qua ORM nhưng phần cuối bị cắt khi lưu.

**Phân tích:** “Lời gọi `hash` thành công” chưa đủ. Phải test round-trip từ API tới DB rồi verify; schema cần hỗ trợ encoded hash đầy đủ. Không tự cắt hash hoặc giảm salt để vừa 60 ký tự.

### Tình huống F: rehash đè lên reset

Request login verify mật khẩu cũ thành công; trong lúc nó đang tính Argon2id hash mới, người dùng đã reset password. Login hoàn tất và ghi hash mật khẩu cũ không kiểm tra version.

**Phân tích:** Đây là lỗi race nghiêm trọng, có thể phục hồi password cũ. Cập nhật với `WHERE credential_version = expected` và/hoặc old hash, xử lý xung đột và quyết định phiên theo chính sách.

### Tình huống G: bcrypt truncate khi nâng package

Một phiên bản bcrypt cũ âm thầm cắt sau 72 byte, bản cập nhật có thể từ chối input dài. Người dùng có password nhiều emoji báo login thất bại.

**Phân tích:** Phải hiểu format và hành vi thư viện đã tạo record, không coi lỗi là người dùng nhớ sai. Cần lộ trình di trú hoặc reset an toàn, đồng thời không duy trì truncation cho hash mới.

### Tình huống H: kiểm tra library advisory nhưng quên hash policy

Một đội cập nhật tất cả package mỗi tháng nhưng không có bảng theo dõi các hash đang lưu dùng cost nào. Một lượng lớn tài khoản vẫn dùng bcrypt cost thấp hoặc PBKDF2 iterations thấp.

**Phân tích:** Dependency maintenance là cần thiết nhưng chưa đủ. Phải quản lý **hash policy, data migration và metrics** cho từng scheme/cost. Hash cũ không tự tăng work factor khi code được nâng phiên bản.

### Tình huống I: SHA-256 trong module reset token

Một công cụ quét tìm `hashlib.sha256` và yêu cầu thay tất cả bằng Argon2id. Trong module reset, SHA-256 chỉ được dùng để lưu digest của token ngẫu nhiên 256 bit.

**Phân tích:** Phân biệt **password do người dùng chọn** và **token CSPRNG entropy cao**. SHA-256 digest của token dài dùng để tra cứu có thể phù hợp; đổi thành Argon2id có thể tăng tải không cần thiết mà không khắc phục vấn đề chính. Phải xét mục đích chứ không sửa theo tên hàm.

## 19. Checklist đánh giá và thay API lỗi thời

- [ ] Có danh sách các endpoint **hash** và **verify** mật khẩu, kể cả đổi, reset, reauthentication và onboarding.
- [ ] Phân biệt **API deprecated**, **gói không còn bảo trì**, **thuật toán không phù hợp**, **cost cũ** và **sử dụng API sai**.
- [ ] Kiểm tra trạng thái hỗ trợ của **phiên bản thư viện thực tế**, advisory và hợp đồng exception/options.
- [ ] Với hash mới, chỉ cho phép Argon2id/scrypt/bcrypt/PBKDF2 được duyệt, có **salt riêng** và cost đã benchmark.
- [ ] Không dùng MD5/SHA-1/SHA-256 thuần, Base64 hoặc mã hóa giải ngược để **lưu mật khẩu**.
- [ ] Lưu toàn bộ encoded hash, scheme/version/cost/salt/digest và input profile cần thiết; không cắt chuỗi ở DB.
- [ ] Verify bằng **scheme/params/salt từ record cũ**, không hash mới rồi so chuỗi.
- [ ] Đầu vào PHC/metadata phải được kiểm tra **scheme allowlist, format và giới hạn chi phí** trước KDF.
- [ ] Phân biệt `MATCH`, `MISMATCH`, `INVALID_HASH`, `UNSUPPORTED_SCHEME` và lỗi KDF/DB; **fail closed**.
- [ ] Migration legacy chỉ dùng verifier tương ứng được phê duyệt; **không fallback thử mọi thuật toán**.
- [ ] Sau MATCH, kiểm tra `needs_rehash`, tạo hash mới từ **mật khẩu vừa verify** với salt mới và cập nhật CAS/version.
- [ ] Không đổi Unicode normalization, byte encoding hoặc quy tắc bcrypt 72 byte một cách âm thầm.
- [ ] Có lockfile, rà soát bản vá, kiểm thử tương thích hash giữa versions và kế hoạch rollout/rollback.
- [ ] Có rate limiting, backoff, giới hạn input và **KDF concurrency/admission control**, không giảm cost vì quá tải.
- [ ] Đăng nhập chỉ cấp session sau account/MFA/risk policy, không chỉ dựa vào một `MATCH`.
- [ ] Reset/đổi password dùng bằng chứng hợp lệ, transaction/CAS, one-time token và thu hồi session theo chính sách.
- [ ] Không log mật khẩu, encoded hash, pepper, reset token, raw request body hoặc SQL parameters nhạy cảm.
- [ ] Có test round-trip, two-salt, malformed hash, wrong password, legacy, cost DoS, Unicode, bcrypt truncation, race, rollback và commit-unknown.

**Kết luận:** **Tránh API lỗi thời** trong password hashing là cả một quá trình quản lý **thuật toán, thư viện, tham số, metadata và vòng đời credential**, không chỉ thay tên một hàm. Hãy dừng tạo hash mới bằng cơ chế không phù hợp, dùng thư viện được duy trì và cấu hình được duyệt, **giữ verifier legacy có phạm vi để di trú**, rồi nâng cấp sau khi xác minh mật khẩu thành công bằng transaction/CAS. Kết hợp password KDF với salt và work factor, chống dò đoán online/offline, bảo vệ session và giám sát tài nguyên sẽ giúp các lần cập nhật thư viện **nâng bảo mật mà không phá luồng đăng nhập của người dùng**.
