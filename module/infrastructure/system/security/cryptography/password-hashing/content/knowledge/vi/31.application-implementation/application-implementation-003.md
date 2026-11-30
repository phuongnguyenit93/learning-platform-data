# API hash và verify

Trong một ứng dụng có đăng nhập bằng mật khẩu, hai thao tác nền tảng là **hash** (tạo bản ghi băm khi đặt mật khẩu) và **verify** (xác minh một mật khẩu người dùng vừa nhập so với bản ghi đã lưu). Viết hai thao tác này đúng ngay từ đầu giúp hệ thống không cần giữ mật khẩu bản rõ, có thể thay đổi tham số chi phí mà không làm hỏng các tài khoản cũ, và phân biệt **mật khẩu không khớp** với **lỗi hạ tầng hoặc dữ liệu**.

Bài **“API hash và verify”** thuộc chương **Cài đặt ứng dụng** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Chúng ta sẽ thiết kế một lớp API password hashing an toàn, thực hành với **Argon2id** trong Python và Node.js, đối chiếu API của **bcrypt, scrypt, PBKDF2**, quản lý salt và định dạng lưu trữ, xác minh khi đăng nhập, nâng cấp hash trong khi người dùng đăng nhập và bảo vệ hệ thống khỏi thử mật khẩu trực tuyến hoặc dò đoán ngoại tuyến.

> **Nguyên tắc:** Dùng **thư viện password hashing chuyên dụng**. Khi tạo hash, lưu **toàn bộ encoded hash kèm thuật toán, salt và tham số**; khi verify, đưa **mật khẩu vừa nhập và encoded hash đã lưu** vào API tương ứng. **Không** tự hash lại mật khẩu với một salt mới rồi so hai chuỗi, không giải mã hash thành mật khẩu và không chuyển sang MD5/SHA-256 thuần khi hệ thống bị quá tải.

## 1. Hai API làm hai công việc khác nhau

### 1.1. Hash: tạo bản ghi xác thực mới

```text
Mật khẩu mới từ người dùng
        |
        +--> Validate input và policy mật khẩu mới
        |
        +--> CSPRNG sinh salt riêng (thư viện có thể tự làm)
        |
        +--> Argon2id(password, salt, m, t, p)
        |
        +--> Encoded hash:
             thuật toán + version + cost + salt + digest
        |
        +--> Lưu vào DB, KHÔNG lưu mật khẩu bản rõ
```

Hàm `hash(password)` thường được gọi khi:

- Đăng ký tài khoản bằng mật khẩu.
- Người dùng đổi sang mật khẩu mới sau khi xác minh mật khẩu hiện tại.
- Đặt lại mật khẩu qua token khôi phục hợp lệ, có thời hạn và chỉ dùng một lần.
- Hoàn tất lời mời/initial credential để thiết lập mật khẩu riêng.
- **Rehash sau khi verify thành công** nếu thuật toán hoặc work factor đã cũ.

Mỗi lần tạo hash mới nên sinh **salt ngẫu nhiên mới**; hai lần hash cùng một chuỗi có thể cho **hai encoded hash khác nhau** mà cả hai đều xác minh được cùng mật khẩu.

### 1.2. Verify: kiểm tra giá trị nhập so với bản ghi đã lưu

```text
Mật khẩu vừa nhập lúc đăng nhập        Encoded hash từ DB
             |                                |
             +--------------+-----------------+
                            |
                   PasswordHasher.verify(...)
                            |
           +----------------+----------------+
           |                |                |
         MATCH           MISMATCH       ERROR / INVALID
       khớp mật khẩu    không khớp      không thể kết luận
```

`verify(stored_hash, password)` phải sử dụng **salt và tham số nằm trong bản ghi cũ**, không lấy cost mới nhất rồi cố kiểm tra mọi tài khoản bằng cùng một salt. Trong thư viện cấp cao, API tự đọc định dạng và thực hiện đúng phép tính.

**Verify thành công chỉ chứng minh mật khẩu khớp với credential đã lưu**, chưa bảo đảm account đang hoạt động hoặc được quyền đăng nhập. Hệ thống vẫn cần kiểm tra trạng thái tài khoản, MFA/step-up, rate limiting, rủi ro phiên và các chính sách bảo mật khác.

## 2. Không nhầm password hashing với mã hóa và hash tổng quát

| Kỹ thuật | Mục tiêu | Có phù hợp lưu mật khẩu đăng nhập? |
| --- | --- | --- |
| **Argon2id** | Password KDF có tham số thời gian/bộ nhớ/số luồng | **Có**, với salt, cost và thư viện được duyệt |
| **scrypt** | Password KDF memory-hard, tham số `N/r/p` | **Có** trong hệ thống phù hợp |
| **bcrypt** | Password hashing có cost và salt | **Có**, lưu ý giới hạn byte/triển khai lịch sử |
| **PBKDF2-HMAC** | Password KDF theo PRF/iterations | **Có** trong môi trường/chính sách phù hợp |
| **SHA-256(password)** | Hash tổng quát rất nhanh | **Không** |
| **MD5(password)** | Hash tổng quát lỗi thời và rất nhanh | **Không** |
| **Mã hóa đối xứng password bằng AES** | Có thể giải mã nếu có khóa | **Không phải** mô hình lưu mật khẩu xác thực thông thường |
| **Base64(password)** | Đổi biểu diễn byte thành văn bản | **Không**, không mang lại bảo vệ mật mã |

Password hashing là phép **một chiều** nhằm xác minh mật khẩu mà không cần lưu bản rõ. Mã hóa đối xứng được thiết kế để **giải mã** bằng khóa; base64 chỉ là cách biểu diễn, không giấu được dữ liệu.

Với một bản ghi hash bị đánh cắp, đối thủ vẫn có thể thử mật khẩu ứng viên **ngoại tuyến**. Salt và tham số cost được lưu cạnh hash không có nghĩa đây là dữ liệu an toàn để công khai; chúng là metadata cần thiết để verify. Argon2id/scrypt giúp mỗi phép thử tốn bộ nhớ và thời gian, nhưng không bảo đảm mật khẩu phổ biến không bị đoán sớm.

## 3. Hợp đồng API nên được thiết kế ra sao?

Một tầng chuyên trách như `PasswordHashService` thường cung cấp các thao tác:

| API | Đầu vào | Đầu ra | Điều kiện |
| --- | --- | --- | --- |
| `hash_new(password)` | Mật khẩu **mới** đã qua policy, input profile đã chọn | Encoded hash đầy đủ | Tạo salt mới, dùng scheme/cost hiện hành |
| `verify_existing(password, stored_hash)` | Mật khẩu vừa nhập và bản ghi hash hiện hữu | `MATCH`, `MISMATCH` hoặc **mã lỗi riêng** | Dùng scheme/salt/cost của record |
| `needs_rehash(stored_hash)` | Bản ghi hash đã xác minh hợp lệ | Cần nâng cấp hay chưa | Không tự đổi credential khi chỉ mới đọc hash |
| `verify_legacy(...)` | Credential được đánh dấu thuộc scheme cũ được phép | Kết quả phân loại | Chỉ hỗ trợ qua allowlist migration |
| `rehash_if_current(...)` | Mật khẩu vừa được verify, old hash/version | Có thể ghi hash mới nếu trạng thái còn nguyên | DB compare-and-swap, không ghi đè đổi mật khẩu đồng thời |

**Không phải tất cả thư viện đều có đúng các tên hàm trên**: đây là giao diện ở tầng ứng dụng. Phương pháp của thư viện có thể là `hash`/`verify`, `hashpw`/`checkpw` hoặc API dẫn xuất khóa cấp thấp. Tầng ứng dụng phải chuẩn hóa cách gọi và cách báo lỗi mà **không tự sáng tạo thuật toán password hashing**.

### 3.1. Kết quả verify nên có nhiều hơn Boolean

Một hàm trả `True/False` rất tiện cho demo, nhưng ở hệ thống thực **False** thường không đủ để mô tả mọi tình huống:

```text
MATCH
  Mật khẩu vừa nhập khớp bản ghi hợp lệ.

MISMATCH
  Verifier thực sự hoàn tất và xác định mật khẩu sai.

INVALID_HASH
  Bản ghi bị cắt/hỏng, metadata không hợp lệ.

UNSUPPORTED_SCHEME
  Bản ghi dùng scheme không có trong danh sách được hỗ trợ.

VERIFY_ERROR
  KDF không chạy được, lỗi thư viện hoặc thiếu tài nguyên.

CREDENTIAL_UNAVAILABLE
  Database không đọc được hoặc record không có.
```

**Không bắt mọi exception rồi trả “mật khẩu sai”.** Lỗi Argon2id hết RAM hoặc DB mất kết nối không chứng minh người dùng nhập sai và không được dùng để tăng bộ đếm nhập sai hoặc cho phép reset/đổi credential trái phép.

## 4. Encoded hash và trường dữ liệu cần lưu

Đối với Argon2id, các thư viện thường tạo chuỗi theo kiểu PHC:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
```

Đây là **mô tả định dạng**, không phải một bản ghi hash dùng được. Trong chuỗi thật, giá trị `salt` và `digest` thay bằng các đoạn được mã hóa phù hợp. Những thành phần chính:

| Thành phần | Tác dụng |
| --- | --- |
| `argon2id` | Thuật toán đã dùng |
| `v=19` | Phiên bản Argon2 theo định dạng đang dùng |
| `m` | Chi phí bộ nhớ, thường biểu diễn bằng KiB |
| `t` | Số lượt tính toán |
| `p` | Mức song song của thuật toán |
| `salt` | Salt riêng cho bản ghi, được sinh ngẫu nhiên |
| `digest` | Kết quả dẫn xuất mật khẩu để so khi verify |

**Đừng lưu riêng mỗi `digest`** rồi làm mất salt/cost; verifier không thể kiểm tra đúng nếu thiếu metadata. Cũng đừng dùng cột `VARCHAR(60)` theo độ dài bcrypt cũ để chứa Argon2id PHC rồi cắt chuỗi. Nên chọn kiểu text/byte phù hợp và kiểm tra round-trip qua ORM/DB.

### 4.1. Những gì không cần lưu

- **Mật khẩu bản rõ** hoặc giá trị có thể giải mã ngược để phục vụ login.
- Một bản `SHA256(password)` làm “hash dự phòng” không có salt/cost.
- Salt/pepper trong log; salt đã có trong encoded hash còn pepper phải nằm trong hệ thống quản lý bí mật khác.
- Đầu vào mật khẩu, token khôi phục hoặc password-confirmation trong audit event.

Nếu ứng dụng áp dụng **Unicode input profile** trước hash (ví dụ raw UTF-8 hoặc NFC), thông tin đó **không nằm mặc định trong PHC string**. Cần xác định profile từ một chính sách có phiên bản hoặc lưu metadata bên ngoài theo thiết kế.

### 4.2. Tách hashing scheme khỏi chính sách mật khẩu

**Password policy** quyết định mật khẩu mới nào được chấp nhận (độ dài, mật khẩu đã lộ, hỗ trợ passphrase, Unicode). **Hasher policy** quyết định tạo hash như thế nào (thuật toán, salt, memory/time cost). Không gộp hai việc thành `if len(password) > 12: sha256(...)` hoặc tự đổi cost theo độ dài mật khẩu.

## 5. Thực hành Python: lớp Argon2id hash/verify

Ví dụ sử dụng thư viện `argon2-cffi`. Có thể cài trong môi trường thử nghiệm:

```bash
python -m pip install argon2-cffi
```

Các tham số dưới đây **chỉ mang tính minh họa cách gọi API**, không phải khuyến nghị copy nguyên vào production. Cấu hình thực phải được benchmark với khả năng CPU/RAM, số request đồng thời và tiêu chuẩn vận hành.

### 5.1. Cấu hình hasher và hợp đồng kết quả

```python
from dataclasses import dataclass
from enum import Enum, auto

from argon2 import PasswordHasher
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class PasswordVerifyStatus(Enum):
    MATCH = auto()
    MISMATCH = auto()
    INVALID_HASH = auto()
    UNSUPPORTED_SCHEME = auto()
    VERIFY_ERROR = auto()


@dataclass(frozen=True)
class PasswordVerifyResult:
    status: PasswordVerifyStatus
    needs_rehash: bool = False


CURRENT_HASHER = PasswordHasher(
    type=Type.ID,         # Argon2id
    memory_cost=65536,    # KiB = 64 MiB, minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,          # Salt 16 byte ngẫu nhiên
    hash_len=32,          # Độ dài digest minh họa
)
```

Với `PasswordHasher`, thư viện tự sinh salt khi gọi `hash` và trả chuỗi encode chứa metadata cần thiết. Nếu dùng API mức thấp và tự cung cấp salt, phải dùng **CSPRNG** thích hợp; không dùng timestamp, email, username hoặc salt cố định.

### 5.2. Tạo hash mới

```python
def hash_new_password(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("Password must be text")
    # Giả định tầng service đã validate policy, request size
    # và encoding trước khi gọi hàm đắt này.
    try:
        return CURRENT_HASHER.hash(password)
    except (HashingError, MemoryError, OSError):
        # Tầng gọi phải map thành lỗi tạm thời/operational failure.
        # KHÔNG ghi SHA-256/MD5 như một đường dự phòng.
        raise


demo_hash_a = hash_new_password("demo-only-long-passphrase-01")
demo_hash_b = hash_new_password("demo-only-long-passphrase-01")

assert demo_hash_a.startswith("$argon2id$")
assert demo_hash_b.startswith("$argon2id$")
assert demo_hash_a != demo_hash_b  # Salt riêng mỗi lần
```

Hai chuỗi khác nhau không chứng minh có hai mật khẩu khác nhau. Chúng khác nhau chủ yếu vì mỗi lần `hash` sinh salt ngẫu nhiên mới.

**Tuyệt đối không in `demo_hash_a` hoặc mật khẩu thật vào log** chỉ để kiểm tra xem hàm trả gì. Trong môi trường thử nghiệm, chỉ nên xác nhận scheme/độ dài/trạng thái mà không lưu các giá trị nhạy cảm ở nhiều nơi.

### 5.3. Verify với xử lý lỗi phân biệt

```python
def verify_existing_password(
    password: str,
    encoded_hash: str,
) -> PasswordVerifyResult:
    if not isinstance(password, str):
        return PasswordVerifyResult(PasswordVerifyStatus.VERIFY_ERROR)
    if not isinstance(encoded_hash, str) or len(encoded_hash) > 512:
        return PasswordVerifyResult(PasswordVerifyStatus.INVALID_HASH)

    # Chỉ cho phép Argon2id ở adapter này.
    # Scheme khác phải được dispatch qua verifier được duyệt.
    if not encoded_hash.startswith("$argon2id$"):
        return PasswordVerifyResult(
            PasswordVerifyStatus.UNSUPPORTED_SCHEME
        )

    # Production cần parser/allowlist kiểm tra m/t/p, chiều dài
    # và format metadata trước khi thực thi một hash không tin cậy.
    try:
        CURRENT_HASHER.verify(encoded_hash, password)
    except VerifyMismatchError:
        return PasswordVerifyResult(PasswordVerifyStatus.MISMATCH)
    except InvalidHashError:
        return PasswordVerifyResult(PasswordVerifyStatus.INVALID_HASH)
    except (VerificationError, MemoryError, OSError):
        return PasswordVerifyResult(PasswordVerifyStatus.VERIFY_ERROR)

    # Chỉ kiểm tra nhu cầu rehash SAU KHI verify thành công.
    try:
        upgrade = CURRENT_HASHER.check_needs_rehash(encoded_hash)
    except (InvalidHashError, ValueError, TypeError):
        # Hash đã verify được nhưng metadata kiểm tra nâng cấp lỗi:
        # không cấp quyền ghi credential dựa trên dự đoán.
        return PasswordVerifyResult(PasswordVerifyStatus.VERIFY_ERROR)

    return PasswordVerifyResult(
        PasswordVerifyStatus.MATCH,
        needs_rehash=upgrade,
    )
```

**Bắt `VerifyMismatchError` trước `VerificationError`** vì ở những phiên bản phổ biến của `argon2-cffi`, mismatch là một dạng lỗi verification. Nếu bắt lỗi tổng quát trước, mã ứng dụng có thể báo mật khẩu sai là “lỗi thư viện”.

**Cần phân biệt hai tầng bảo vệ:** kiểm tra tiền tố `$argon2id$` và độ dài bản ghi chỉ là *preflight*. Chúng **không bảo đảm** tham số `m/t/p` an toàn. Trong production, record từ DB phải được coi là **dữ liệu cần kiểm tra giới hạn**, nhất là nếu một sự cố/migration có thể đưa PHC string với `m` cực lớn vào DB. Dùng thư viện/parser đáng tin cậy, giới hạn scheme/cost theo chính sách lưu trữ và bảo vệ KDF concurrency trước khi verify.

### 5.4. Dùng API đúng nghĩa

```python
match = verify_existing_password(
    "demo-only-long-passphrase-01", demo_hash_a
)
wrong = verify_existing_password(
    "different-demo-password", demo_hash_a
)

assert match.status is PasswordVerifyStatus.MATCH
assert wrong.status is PasswordVerifyStatus.MISMATCH
```

Không dùng:

```python
# SAI: hàm hash tự sinh salt mới, nên không thể so chuỗi.
if CURRENT_HASHER.hash(user_input) == stored_hash:
    authenticate_user()

# SAI: bỏ qua tham số trong hash cũ, tự tạo digest chung.
if sha256(user_input.encode("utf-8")).hexdigest() == stored_hash:
    authenticate_user()
```

Việc so sánh digest/byte bằng constant-time chỉ hữu ích khi **đúng thuật toán và định dạng** đã được chọn. Với Argon2id, dùng **`PasswordHasher.verify`** thay vì tự bóc PHC, băm lại và so chuỗi. Trong các API mức thấp như scrypt/PBKDF2, nếu phải so hai byte string đã dẫn xuất đúng tham số, dùng `hmac.compare_digest` hoặc API tương đương.

### 5.5. Vì sao không trả `bool` cho mọi nhánh?

Tầng UI có thể chỉ cần nói “Không thể đăng nhập”, nhưng vận hành cần biết:

| Kết quả nội bộ | Có thể coi mật khẩu sai? | Có cấp phiên? |
| --- | --- | --- |
| `MATCH` | Không | Chỉ **sau** các chính sách account/MFA/session |
| `MISMATCH` | **Có** | Không |
| `INVALID_HASH` | **Không** | Không; điều tra hoặc recovery |
| `UNSUPPORTED_SCHEME` | **Không** | Không; migration có kiểm soát |
| `VERIFY_ERROR` | **Không** | Không; cảnh báo và fail closed |
| DB timeout trước verify | **Không** | Không; lỗi dịch vụ |

Một lỗi dữ liệu hash không hợp lệ không thể được “sửa” bằng cách hash mật khẩu người dùng vừa nhập rồi ghi đè vì chưa có bằng chứng mật khẩu đó là đúng.

## 6. Node.js: cùng ý tưởng với API bất đồng bộ

Trong Node.js có các thư viện Argon2 cung cấp `hash` và `verify` theo kiểu Promise. Ví dụ API phổ biến của gói `argon2`:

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
    throw new TypeError("Password must be a string");
  }
  // Request validation, password policy và admission control
  // phải được thực thi trước khi gọi KDF.
  return await argon2.hash(password, HASH_OPTIONS);
}

export async function verifyExistingPassword(password, encodedHash) {
  if (typeof password !== "string" ||
      typeof encodedHash !== "string") {
    return { status: "INVALID_INPUT" };
  }
  if (encodedHash.length > 512 || !encodedHash.startsWith("$argon2id$")) {
    return { status: "UNSUPPORTED_OR_INVALID_HASH" };
  }

  try {
    // Trả Boolean khớp/không khớp ở API này.
    // Sai format/tham số hoặc lỗi runtime có thể throw.
    const matched = await argon2.verify(encodedHash, password);
    return { status: matched ? "MATCH" : "MISMATCH" };
  } catch (_err) {
    // Không ghi _err kèm input hoặc toàn bộ hash vào log.
    return { status: "VERIFY_ERROR" };
  }
}
```

**Đây là ví dụ cấu trúc, không phải endpoint sản xuất hoàn chỉnh.** Cần pin phiên bản thư viện, kiểm tra hợp đồng options/exceptions đang dùng, bảo vệ tham số chi phí trong encoded hash và kiểm thử đường ném lỗi. Node.js async không có nghĩa KDF dùng **0 RAM/CPU**: libuv/worker pool và toàn bộ tiến trình vẫn có giới hạn tài nguyên, cần kiểm soát số phép đang chạy.

### 6.1. Không bắt lỗi thành mismatch

Lỗi `argon2.verify` do encoded hash bị hỏng hoặc do thiếu tài nguyên **không giống** kết quả Boolean `false` từ việc mật khẩu không khớp. Việc trả `VERIFY_ERROR` ở ví dụ nhấn mạnh không được cấp phiên; tầng repository/service cần phân loại lỗi cấu trúc, phiên bản, KDF và nguồn dữ liệu chi tiết hơn trong nội bộ.

### 6.2. Hỗ trợ Unicode nhất quán

Trong Node.js, `String.length` đếm UTF-16 code units, còn `Buffer.byteLength(password, "utf8")` đếm byte UTF-8. Nếu hệ thống chọn Unicode normalization, phải áp dụng **cùng profile** ở tạo và verify; không tự `trim`, viết thường hoặc cắt byte. Với bcrypt, cần đặc biệt chú ý giới hạn lịch sử khoảng 72 **byte**, không phải 72 ký tự.

## 7. Những khác biệt API của bcrypt, scrypt và PBKDF2

Không nên áp dụng nguyên cú pháp Argon2id cho mọi thuật toán. Bảng sau tóm tắt cách một số API phổ biến xử lý:

| Thuật toán | Tạo hash/derived key | Verify | Metadata cần lưu |
| --- | --- | --- | --- |
| **Argon2id** với `argon2-cffi` | `PasswordHasher.hash(password)` | `PasswordHasher.verify(encoded, password)` | Encoded PHC chứa algorithm/version/m/t/p/salt/digest |
| **bcrypt** với `bcrypt` Python | `bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=...))` | `bcrypt.checkpw(candidate_bytes, encoded_hash_bytes)` | Encoded bcrypt string chứa prefix, cost, salt và digest |
| **scrypt** với `hashlib` Python | `hashlib.scrypt(password_bytes, salt=s, n=N, r=r, p=p, dklen=d)` | Dẫn xuất lại với **đúng metadata**, so bằng `hmac.compare_digest` | Scheme/version, salt, `N/r/p`, `dklen`, digest |
| **PBKDF2-HMAC** với `hashlib` Python | `hashlib.pbkdf2_hmac(prf, password_bytes, salt, iterations, dklen)` | Dẫn xuất lại với PRF/salt/iterations/dklen cũ, so an toàn | Scheme/version, PRF, iterations, salt, digest |

Các giá trị cost cụ thể phải được **benchmark** và chọn theo mục tiêu bảo vệ; không dùng thời gian chạy một lần trên laptop để quyết định cấu hình production.

### 7.1. Bcrypt: ví dụ API và bẫy 72 byte

```python
import bcrypt


def bcrypt_hash_new(password: str) -> bytes:
    raw = password.encode("utf-8")
    # Với nhiều triển khai bcrypt truyền thống, >72 byte
    # có thể bị truncate. Ví dụ chọn TỪ CHỐI thay vì cắt.
    if len(raw) > 72:
        raise ValueError("Password exceeds bcrypt byte limit")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12))  # Ví dụ cost


def bcrypt_verify_legacy(password: str, encoded_hash: bytes) -> bool:
    # Hành vi với mật khẩu >72 byte phụ thuộc version thư viện
    # và lịch sử cách tạo record. KHÔNG thay đổi mù quáng ở legacy.
    return bcrypt.checkpw(password.encode("utf-8"), encoded_hash)
```

Một số thư viện bcrypt có thể **từ chối** input hơn 72 byte, một số triển khai cũ **cắt ngắn âm thầm**. Đối với password mới nên dùng giải pháp cho phép mật khẩu dài một cách phù hợp (thường ưu tiên Argon2id) thay vì đặt trần tùy tiện theo lịch sử bcrypt. Với account legacy, phải xác minh chính **hành vi đã dùng khi record được tạo** trước khi di trú.

### 7.2. Scrypt/PBKDF2: API thấp hơn đòi ứng dụng giữ format

```python
import hashlib
import hmac
import secrets


def example_scrypt_material(password: str) -> dict:
    salt = secrets.token_bytes(16)
    params = {"n": 2**15, "r": 8, "p": 1, "dklen": 32}
    key = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        **params,
    )
    return {"scheme": "scrypt", "salt": salt, "digest": key, **params}


def verify_scrypt_material(password: str, record: dict) -> bool:
    # Không dùng record lấy từ client; cần kiểm tra các giới hạn
    # n/r/p/dklen trước khi dẫn xuất để tránh tham số gây DoS.
    key = hashlib.scrypt(
        password.encode("utf-8"),
        salt=record["salt"],
        n=record["n"],
        r=record["r"],
        p=record["p"],
        dklen=record["dklen"],
    )
    return hmac.compare_digest(key, record["digest"])


def example_pbkdf2_material(password: str) -> dict:
    salt = secrets.token_bytes(16)
    iterations = 200_000  # Chỉ để minh họa, KHÔNG phải chuẩn cost
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"),
        salt, iterations, dklen=32
    )
    return {
        "scheme": "pbkdf2-hmac-sha256",
        "salt": salt,
        "iterations": iterations,
        "digest": digest,
    }
```

Đây là ví dụ về **dẫn xuất và metadata trong bộ nhớ**, không phải một định dạng database hoàn chỉnh hay cấu hình production. Khi dùng API raw, phải định nghĩa **encoded format có phiên bản**, parse an toàn, kiểm tra allowlist thuật toán/cost, lưu salt/digest dưới byte hoặc Base64 rõ ràng và tránh tự viết parser mơ hồ. Với scrypt, một số API còn có giới hạn bộ nhớ mặc định cần cấu hình/benchmark; không giả định mọi bộ tham số minh họa chạy trên mọi runtime.

**Sai lầm phổ biến:** tạo scrypt/PBKDF2 hash mới với salt mới rồi so chuỗi với digest lưu cũ. Cả hai API này cần **dùng lại salt và tham số cũ khi verify**, sau đó mới cân nhắc tạo record mới bằng salt/cost hiện hành nếu cần upgrade.

## 8. Chọn work factor và giới hạn tài nguyên

Password KDF được chọn để biến mỗi phép dò đoán thành công việc đủ tốn kém. Nhưng khi một user đăng nhập, **máy chủ cũng phải trả chi phí** đó.

| Thuật toán | Thành phần chi phí | Điều cần đo |
| --- | --- | --- |
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism` | Peak RAM/KDF, p95/p99 verify latency, concurrency |
| **scrypt** | `N/r/p` và memory limit của thư viện | RAM/CPU theo mỗi hash và tải đồng thời |
| **bcrypt** | Cost, tăng chi phí tính toán theo thuật toán | CPU, thời gian trên máy chủ, giới hạn byte |
| **PBKDF2** | Số vòng, PRF/độ dài digest | CPU và khả năng đáp ứng tải |

### 8.1. Ví dụ ngân sách bộ nhớ

Giả sử Argon2id đặt `memory_cost=65536 KiB`, tức khoảng **64 MiB** RAM làm việc theo tham số. Với 20 phép verify chạy cùng lúc:

\[
20\times64\ \text{MiB}=1280\ \text{MiB}\approx1.25\ \text{GiB}.
\]

Đó **chưa** gồm bộ đệm, runtime và các worker khác. Không nên cho phép số phép KDF đồng thời tăng vô hạn theo số request HTTP.

**Giải pháp:** rate limiting, backoff, giới hạn độ dài đầu vào, admission control/semaphore theo RAM và CPU, connection pool có giới hạn, timeout và cảnh báo. Không giải quyết quá tải bằng cách tự giảm cost khi hash mới hoặc fallback sang `SHA256(password)`.

### 8.2. Metadata cost đã lưu cũng là dữ liệu phải kiểm tra

Một PHC string có thể chứa tham số cost khác thời điểm hiện tại. Điều này cần thiết cho verify hash cũ, nhưng không có nghĩa server phải chấp nhận **bất kỳ** `m/t/p` nào từ DB hoặc request:

1. Chỉ hỗ trợ scheme/version được phê duyệt.
2. Giới hạn giá trị tối thiểu và tối đa theo chính sách migration và năng lực vận hành.
3. Không lấy hash hoặc cost từ **client** làm nguồn tin cậy cho endpoint đăng nhập.
4. Từ chối/đánh dấu dữ liệu không hợp lệ trước khi thực thi KDF có tham số nguy hiểm.
5. Ghi mã lỗi nội bộ, không log toàn bộ encoded hash.

Nếu metadata quá cũ, sau khi verify thành công có thể nâng cấp; nếu metadata **không an toàn để chạy**, cần quy trình recovery/migration có kiểm soát thay vì chạy KDF vô hạn tài nguyên.

## 9. API hash/verify trong các luồng ứng dụng

### 9.1. Đăng ký

```mermaid
flowchart TD
    A[POST đăng ký qua TLS] --> B[Kiểm tra kích thước, định dạng, rate limit]
    B --> C[Kiểm tra policy mật khẩu mới và breached list]
    C -->|Không đạt| D[Từ chối, không tạo hash hoặc account]
    C -->|Đạt| E[hash_new: Argon2id + salt mới]
    E --> F[Transaction INSERT account + event]
    F --> G{Commit?}
    G -->|Có| H[Thông báo tiếp nhận, chờ xác minh theo policy]
    G -->|Lỗi/không rõ| I[Rollback hoặc đối soát; không tự cấp session]
```

Ràng buộc unique trên khóa đăng nhập phải nằm ở DB để tránh race. Nếu email/username trùng, **không được ghi đè password hash của tài khoản cũ**. Nếu Argon2id hết RAM, không tạo account bằng mật khẩu bản rõ hoặc hash yếu để “cho người dùng qua”.

### 9.2. Đăng nhập

```text
1. Nhận username + password qua TLS.
2. Kiểm tra input/size, rate limiter và KDF admission.
3. Tra cứu account (tránh account enumeration ở phản hồi).
4. Đọc encoded_hash và metadata có giới hạn.
5. Gọi verifier đúng scheme được lưu.
6. MISMATCH -> phản hồi credentials chung, ghi mismatch an toàn.
7. INVALID_HASH/KDF_ERROR/DB_ERROR -> fail closed, mã lỗi nội bộ.
8. MATCH -> kiểm tra trạng thái account, MFA và rủi ro phiên.
9. Nếu scheme/cost cũ -> lên kế hoạch rehash bằng password vừa nhập.
10. Chỉ cấp session theo đúng chính sách và phiên bản credential.
```

**Mật khẩu khớp không đồng nghĩa session được cấp ngay.** Account có thể bị vô hiệu hóa, chưa xác minh email, yêu cầu MFA hoặc cần bước thay mật khẩu vì chính sách mới.

### 9.3. Đổi mật khẩu

Luồng đổi thường cần **reauthentication bằng mật khẩu hiện tại** hoặc phương thức mạnh tương đương theo chính sách. Sau verify, kiểm tra policy mật khẩu mới rồi tạo hash mới với salt mới. Ghi vào DB bằng **compare-and-swap** trên `credential_version` và/hoặc hash cũ, tránh request song song ghi đè thay đổi vừa commit.

Nếu current password không khớp, không thay hash. Nếu verifier gặp lỗi KDF hoặc DB, không coi đó là bằng chứng mật khẩu sai.

### 9.4. Đặt lại mật khẩu

Người quên mật khẩu cũ phải có **luồng recovery độc lập**, không dùng `verify_existing` với một mật khẩu không biết. Reset token phải khó đoán, có scope, TTL và **one-time use**. Sau khi validate token/policy, tạo hash mới rồi **tiêu thụ token và cập nhật credential trong cùng transaction**. Chỉ thông báo hoàn tất sau khi xác nhận commit.

### 9.5. Tài khoản SSO hoặc passwordless

Account chỉ dùng IdP/passkey có thể không có `password_hash`. Không nên tạo hash của chuỗi rỗng hay mật khẩu mặc định để “lấp cột DB”. Adapter phải phân biệt **không có credential nội bộ** với **credential sai** và chuyển tới luồng xác thực tương ứng.

## 10. Rehash-on-login: nâng cấp an toàn sau khi verify thành công

Một bản ghi Argon2id được tạo năm trước có thể dùng chi phí thấp hơn chính sách hiện tại. Thư viện có thể verify bằng cost **đã lưu**, sau đó kiểm tra có cần rehash theo cấu hình mới không.

```mermaid
flowchart TD
    A[Login password + stored hash] --> B[Verify bằng scheme/salt/cost cũ]
    B --> C{Kết quả}
    C -->|MISMATCH| D[Từ chối, không sửa hash]
    C -->|ERROR| E[Fail closed, không sửa hash]
    C -->|MATCH| F{needs_rehash?}
    F -->|Không| G[Tiếp tục account/MFA policy]
    F -->|Có| H[hash_new bằng password vừa nhập + salt mới]
    H --> I[CAS UPDATE nếu hash/version chưa đổi]
    I --> J{Cập nhật thành công?}
    J -->|Có| G
    J -->|Xung đột| K[Đánh giá credential hiện tại, không ghi đè]
    K --> G
```

### 10.1. Pseudocode service + repository

```text
credential = repository.load(account_id)
verdict = password_service.verify_existing(password, credential.hash)

if verdict == MISMATCH:
    return INVALID_CREDENTIALS
if verdict != MATCH:
    return AUTHENTICATION_UNAVAILABLE

if credential.account_state requires MFA or step-up:
    complete_required_checks_before_full_session()

if verdict.needs_rehash:
    new_encoded_hash = password_service.hash_new(password)
    updated = repository.compare_and_swap(
        account_id,
        expected_version=credential.version,
        expected_old_hash=credential.hash,
        replacement_hash=new_encoded_hash
    )
    if not updated:
        # Credential đã thay đổi trong khi login xử lý:
        # không được ghi đè; cần xét chính sách session/version.
        handle_concurrent_credential_change()

return authentication_decision_under_session_policy()
```

**Không hash lại hash cũ.** Rehash phải dùng **mật khẩu bản rõ người dùng vừa nhập và đã verify thành công**, sau đó sinh salt mới. Việc bọc `Argon2id(old_encoded_hash)` không biến hash yếu trước đây thành mật khẩu mới; nếu hash cũ từng bị lộ, đối thủ có thể biết đúng chuỗi đầu vào bọc và cuộc tấn công lịch sử vẫn còn rủi ro.

### 10.2. SQL compare-and-swap

```sql
-- Pseudocode SQL với tham số được bind, trong transaction.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    credential_version = credential_version + 1,
    password_scheme = 'argon2id',
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_hash = :expected_old_hash
RETURNING credential_version;
```

Nếu trả **0 hàng**, không retry bằng cách **xóa predicate version**. Một yêu cầu đổi mật khẩu hoặc reset có thể vừa ghi bản ghi mới. Tầng đăng nhập cần xử lý **trạng thái xác thực đã cũ** theo chính sách phiên; không mặc định cấp full session dựa trên credential cũ khi đã biết có xung đột.

### 10.3. Rehash khác reset và change

| Thao tác | Ai chọn mật khẩu? | Mục đích thay đổi hash |
| --- | --- | --- |
| **Rehash** | Không chọn lại; dùng mật khẩu vừa verify | Nâng scheme/cost/salt sau xác minh |
| **Change password** | Người dùng chọn mật khẩu mới | Đổi bí mật hiện tại sau reauthentication |
| **Password reset** | Người dùng chọn mật khẩu mới, dựa vào token recovery | Khôi phục quyền truy cập khi không biết mật khẩu hiện tại |

Nếu mật khẩu cũ đã bị lộ hoặc quá yếu, chỉ rehash chưa chắc đáp ứng chính sách. Có thể yêu cầu người dùng **chọn một mật khẩu mới** và thực hiện change/reset theo quy trình riêng.

## 11. Hỗ trợ nhiều thuật toán mà không tạo đường downgrade

Hệ thống lâu năm có thể chứa bcrypt, scrypt và PBKDF2 cùng lúc. Không nên tự “thử lần lượt mọi thuật toán” cho một record. Dùng một **schema/scheme identifier đáng tin cậy** để định tuyến:

```text
password_scheme = argon2id
    -> Argon2id verifier

password_scheme = bcrypt
    -> bcrypt verifier legacy đã duyệt

password_scheme = scrypt
    -> scrypt verifier với N/r/p/salt/dklen đã lưu

password_scheme = pbkdf2-hmac-sha256
    -> PBKDF2 verifier với PRF/iterations/salt đã lưu

password_scheme không được hỗ trợ
    -> UNSUPPORTED_SCHEME, không tự fallback MD5/chuỗi plaintext
```

Nếu định dạng encoded hash đã tự mô tả scheme, repository vẫn cần **allowlist** và quy tắc kiểm tra metadata; không suy đoán scheme từ chiều dài chuỗi hay ký tự đầu tiên khi định dạng không có hợp đồng rõ ràng.

### 11.1. Lộ trình migration an toàn

1. Kiểm kê các định dạng hash lịch sử và tham số thật sự đã dùng.
2. Giữ verifier legacy **chỉ** cho record được đánh dấu đúng scheme; không mở thuật toán yếu cho hash mới.
3. Khi verify legacy thành công, tạo **Argon2id hash mới với salt mới** và cập nhật bằng CAS.
4. Có chính sách hết hạn/mốc chấm dứt cho verifier legacy và đường reset an toàn cho account không còn khả năng di trú.
5. Theo dõi tỷ lệ record còn dùng thuật toán cũ, lỗi verify và thất bại CAS bằng metric an toàn.

Nếu hệ thống trước kia dùng MD5/SHA-1, phải xem đây là **nợ bảo mật nghiêm trọng**: chỉ hỗ trợ trong migration được đánh giá hoặc yêu cầu reset; **không sử dụng** cho tài khoản mới. Việc chuyển từ MD5 sang Argon2id ở DB không xóa được bản hash MD5 đã bị kẻ tấn công giữ từ một sự cố trước đó.

## 12. Unicode, độ dài input và truncation

Password hashing làm việc trên **byte**. Cùng một ký tự nhìn thấy có thể được mã hóa thành các chuỗi Unicode khác nhau: `"é"` dựng sẵn và `"e\u0301"` tổ hợp là ví dụ điển hình.

### 12.1. Thống nhất input profile

| Chính sách | Tạo hash | Verify | Cần lưu/kiểm thử |
| --- | --- | --- | --- |
| `utf8-raw-v1` | Dùng chuỗi nguyên dạng chuyển sang UTF-8 | Cùng cách chuyển | Không tự trim/lower/normalize |
| `utf8-nfc-v1` | NFC rồi UTF-8 | NFC rồi UTF-8 | Phiên bản xử lý/profile, tương thích legacy |
| Input profile cũ không rõ | Không tạo record mới bằng cách đoán | Chỉ đường migration được duyệt | Có thể cần reset an toàn |

PHC string Argon2id chứa cost, salt và digest nhưng **không tự cho biết ứng dụng đã chuẩn hóa Unicode theo kiểu nào**. Nếu thay đổi `raw` sang `NFC` mà không có version, một số password cũ có thể không verify được. Đừng thử tất cả biến thể normalization vô hạn chỉ để tăng tỷ lệ MATCH.

### 12.2. Không cắt ngắn mật khẩu

```python
# SAI: tự làm mất phần cuối bí mật.
password = password[:72]
raw = password.encode("utf-8")[:72]

# SAI: tự biến đổi password không có chính sách.
password = password.strip().lower()
```

Bcrypt ở nhiều triển khai lịch sử có giới hạn hiệu lực khoảng **72 byte**; với Unicode, 72 byte có thể ít hơn 72 ký tự. Nếu thư viện hoặc ứng dụng bỏ phần sau ranh giới đó, hai password khác nhau ở hậu tố có thể được xác minh như nhau. Không giải quyết bằng cách cắt ở ranh giới Unicode rồi hash; hoặc chấp nhận **toàn bộ**, hoặc **từ chối rõ ràng**.

Đối với tài khoản legacy từng dùng truncation, cần biết hành vi thực tế trước khi đổi cách verify. Không thể lấy từ hash để biết những byte hậu tố từng bị bỏ qua; có thể phải yêu cầu người dùng đặt mật khẩu mới theo luồng được xác thực.

### 12.3. Phân biệt min length và giới hạn kỹ thuật

Chính sách tối thiểu của **mật khẩu mới** không nên được áp đặt cứng trước khi verify các mật khẩu legacy đã tạo từ thời ngưỡng thấp hơn. Nhưng vẫn cần giới hạn **kích thước request** để chặn dữ liệu cực lớn trước KDF. Mục tiêu là hỗ trợ passphrase/password manager dài mà không mở cửa DoS.

## 13. Bảo vệ API hash/verify trước các loại lỗi và tấn công

### 13.1. Account enumeration và timing

Nếu account tồn tại thì server chạy Argon2id, còn account không tồn tại trả lỗi ngay, **thời gian phản hồi** có thể giúp đối thủ suy đoán account hợp lệ. Có thể cân nhắc dùng **dummy hash** với tham số phù hợp để giảm khác biệt, nhưng việc verify giả **vẫn tốn RAM/CPU**, nên phải kết hợp limiter và admission control.

**Không có một kỹ thuật làm timing hoàn toàn bằng nhau trong mọi môi trường.** Cần đánh giá HTTP status, body, headers, latency, MFA prompts và rate limit theo account/nguồn cùng nhau; không chỉ đổi thông báo lỗi thành “Sai tài khoản hoặc mật khẩu”.

### 13.2. Mật khẩu sai khác lỗi hệ thống

Ví dụ:

```text
Verifier trả MISMATCH:
  -> có thể tăng password_mismatch_count
  -> backoff/rate limit phù hợp

Verifier ném lỗi KDF hoặc hash không hợp lệ:
  -> không kết luận mật khẩu sai
  -> fail closed, metric/alert vận hành

DB mất kết nối:
  -> không đọc được hash và không có kết quả verify
  -> không cấp session; xử lý availability policy
```

Đừng cho một sự cố database khiến toàn bộ người dùng bị đánh dấu nhập sai mật khẩu và khóa tài khoản. Tương tự, không giải quyết lỗi hash format bằng cách cho phép mật khẩu bất kỳ hoặc tự đặt lại hash của record.

### 13.3. Rate limiting, backoff và KDF concurrency

Đối thủ có thể gửi nhiều request `POST /login`, hoặc abuse `POST /signup` và `POST /reset` để máy chủ phải tính nhiều password hash. Nên:

- Giới hạn request theo account/actor/source và dấu hiệu spraying.
- Giới hạn kích thước body và mật khẩu **trước** KDF.
- Có semaphore/admission limit cho Argon2id/scrypt, tính ngân sách RAM theo concurrency.
- Không dùng `sleep()` giữ worker HTTP để thực thi backoff; lưu `next_allowed_at` rồi từ chối sớm.
- Thực hiện update state rate limit nguyên tử khi có nhiều instance.
- Không để đối thủ dùng account-level lockout vô hạn làm nạn nhân không đăng nhập được.

Backoff chỉ làm chậm **thử online**. Nếu hash DB lộ, attacker đoán **offline** nên phải dùng password KDF mạnh và mật khẩu không phổ biến/đã lộ.

### 13.4. Không log bí mật

Các dữ liệu tuyệt đối không nên đưa vào log/APM/trace:

- Mật khẩu hiện tại, mật khẩu mới, mật khẩu confirmation, mật khẩu tạm.
- Encoded password hash hoặc raw derived key.
- Token reset/activation, cookie/refresh token, pepper hoặc khóa bí mật.
- Toàn bộ request body/SQL parameters có chứa dữ liệu password.
- URL reset có token trong query/path và ngoại lệ chứa input nhạy cảm.

Sự kiện kỹ thuật an toàn (dữ liệu giả):

```json
{
  "event": "password_verification",
  "outcome": "VERIFY_ERROR",
  "reason_code": "KDF_RESOURCE_FAILURE",
  "scheme": "argon2id",
  "component": "password_hash_service",
  "correlation_id": "example-request-314",
  "latency_bucket": "100-250ms"
}
```

Nếu cần liên hệ account để điều tra, dùng ID nội bộ giới hạn quyền thay vì tạo nhãn metric bằng email, username hoặc password fingerprint. Đừng ghi raw exception chứa request data hoặc SQL query có bind values.

## 14. Kiểm thử API hash/verify

### 14.1. Unit tests cho round-trip và salt

```python
def test_round_trip_and_salt():
    password = "long-demo-password-for-tests-only"
    h1 = hash_new_password(password)
    h2 = hash_new_password(password)

    assert h1.startswith("$argon2id$")
    assert h2.startswith("$argon2id$")
    assert h1 != h2
    assert (
        verify_existing_password(password, h1).status
        is PasswordVerifyStatus.MATCH
    )
    assert (
        verify_existing_password(password, h2).status
        is PasswordVerifyStatus.MATCH
    )
    assert (
        verify_existing_password("different", h1).status
        is PasswordVerifyStatus.MISMATCH
    )


def test_rejects_unsupported_scheme():
    result = verify_existing_password(
        "any-demo-password", "$2b$12$legacy-placeholder"
    )
    assert result.status is PasswordVerifyStatus.UNSUPPORTED_SCHEME


def test_rejects_oversized_hash_record():
    result = verify_existing_password("test", "$argon2id$" + "x" * 600)
    assert result.status is PasswordVerifyStatus.INVALID_HASH
```

Không đặt các hash hoặc mật khẩu thật từ production vào unit tests. Các ví dụ này dùng dữ liệu giả và chỉ minh họa contract; API version thực và parser hash/cost cần được kiểm tra khi triển khai.

### 14.2. Ma trận lỗi và hành vi mong đợi

| Test | Kết quả đúng | Điều không được xảy ra |
| --- | --- | --- |
| Hash cùng password hai lần | Hai salt/encoded hash khác nhau, verify đều MATCH | Dùng salt cố định hoặc đòi hash bằng nhau |
| Verify mật khẩu sai với hash hợp lệ | `MISMATCH` | Cấp session |
| Hash bị cắt hoặc malformed | `INVALID_HASH` hoặc lỗi dữ liệu riêng | Ghi đè hash bằng mật khẩu vừa nhập |
| Scheme không hỗ trợ | `UNSUPPORTED_SCHEME` | Tự thử MD5/SHA-1 |
| KDF bị lỗi RAM/CPU | `VERIFY_ERROR`/hashing failure | Fallback SHA-256 thuần |
| Account DB không khả dụng | Lỗi dịch vụ; không xác minh được | Quy là mật khẩu sai |
| Rehash cần thiết sau MATCH | Tạo hash mới, salt mới, CAS | Hash lại hash cũ |
| Credential đổi giữa verify và rehash | CAS thất bại, không ghi đè | Mở rộng transaction/viết đè bỏ version |
| Bản ghi chứa tham số `m` rất lớn | Bị chặn/giới hạn trước KDF | Cho phép DoS qua metadata |
| Unicode raw/NFC khác nhau | Theo profile đã lưu, kết quả nhất quán | Âm thầm thay biến đổi khi nâng version |
| Bcrypt legacy vượt 72 byte | Theo hợp đồng version đã kiểm soát | Truncate password mới không cảnh báo |
| Request với mật khẩu cực dài | Chặn trước KDF theo giới hạn kỹ thuật | Dùng hết RAM để parse/hash |
| Rate limiter hết kết nối | Áp dụng failure policy được duyệt | Cho verify vô hạn |
| Account không tồn tại | Phản hồi tránh enumeration | Trả khác biệt lộ account |
| Đặt lại mật khẩu sai token | Không đổi hash, không consume thành công | Cấp session hoặc tạo hash làm đăng nhập được |
| Hash DB bị lộ | Có quy trình incident response | Coi backoff đủ ngăn crack ngoại tuyến |
| Logs/APM/metrics | Không chứa password/hash/token | Sao chép bí mật sang nơi quan sát |

### 14.3. Integration test cùng database

Một test end-to-end cần chứng minh:

1. Hash được lưu **nguyên vẹn**, ORM/DB không cắt PHC string.
2. Sau khi đọc lại, verifier vẫn lấy đúng scheme/salt/cost và trả MATCH.
3. Hai account dùng cùng password tạo **hai hash khác nhau** do salt mới.
4. Khi upgrade hash, CAS chỉ cập nhật nếu `credential_version` và hash cũ chưa thay đổi.
5. Request đăng nhập sai, DB timeout, malformed hash, KDF failure có kết quả **phân loại khác nhau ở nội bộ**.
6. Token/session được cấp chỉ sau account/MFA/session policy phù hợp.
7. Tất cả dữ liệu mật khẩu/encoded hash/token **không xuất hiện trong log/trace**.

Nên dùng database thử nghiệm và data giả. Không cần gây OOM thật trên production; mô phỏng lỗi KDF bằng test double và benchmark có kiểm soát.

## 15. Bài tập tình huống

### Tình huống A: hash lại rồi so chuỗi

Một kỹ sư tạo account bằng `hasher.hash(password)`, khi login lại gọi `hasher.hash(input) == stored`. Tất cả mật khẩu đúng đều bị từ chối.

**Phân tích:** Mỗi lần hash sinh salt mới, nên hai chuỗi encoded thường khác nhau. Phải dùng `hasher.verify(stored, input)`.

### Tình huống B: hash database bị cắt

Schema cũ lưu bcrypt `VARCHAR(60)`. Khi chuyển sang Argon2id, PHC string dài hơn bị cắt; verifier báo format lỗi.

**Phân tích:** Đây là lỗi lưu trữ, không phải mật khẩu sai. Sửa schema và thực hiện migration an toàn; không giải quyết bằng cách giảm digest hoặc cắt salt.

### Tình huống C: cấu hình Argon2id đổi nhưng không rehash

Hệ thống nâng `memory_cost` cho hash mới. Một user tạo tài khoản từ năm trước vẫn đăng nhập thành công với hash cũ chứa cost thấp hơn.

**Phân tích:** Verify dùng cost **đã lưu**, không tự “nâng” hash cũ. Sau MATCH, kiểm tra `check_needs_rehash` và CAS tạo hash mới bằng mật khẩu vừa nhập với salt/cost hiện tại.

### Tình huống D: verifier ném lỗi nhưng service coi là mật khẩu sai

Thư viện hết RAM khi verify, service bắt mọi exception rồi trả `False`, đồng thời tăng bộ đếm thất bại account.

**Phân tích:** Lỗi KDF không chứng minh mismatch. Phải fail closed với mã lỗi vận hành, giới hạn concurrency và không làm nạn nhân bị khóa do sự cố tài nguyên.

### Tình huống E: hash SHA-256 để login nhanh

Một nhóm đề xuất thay Argon2id bằng `SHA256(password)` vì p95 login đang cao, đồng thời giữ rate limiter.

**Phân tích:** Rate limiter chỉ áp dụng online; nếu DB bị lộ đối thủ vẫn đoán offline cực nhanh. Cần xử lý admission/concurrency, phân tích cost và hạ tầng, không hạ thuật toán lưu password.

### Tình huống F: nâng cấp hash đè mật khẩu vừa đổi

Request login A verify mật khẩu cũ thành công và chuẩn bị rehash. Request B đổi mật khẩu mới rồi commit. A tiếp tục ghi hash dựa trên mật khẩu cũ **không có CAS**.

**Phân tích:** A vừa phục hồi mật khẩu cũ một cách ngoài ý muốn. Cần `WHERE credential_version = expected` và/hoặc `password_hash = expected_old`, xử lý conflict và session state phù hợp.

### Tình huống G: Unicode bị biến đổi ở verify

Khi đăng ký, password được encode raw UTF-8. Bản mới tự gọi NFC trong login, khiến một password chứa dấu tổ hợp không xác minh được.

**Phân tích:** Input profile phải nhất quán và có phiên bản, không tự normalize tùy ý; nếu cần di trú, verify theo profile cũ có kiểm soát rồi chuyển qua chính sách mới hoặc reset.

### Tình huống H: PHC metadata từ DB không bị giới hạn

Một bản ghi có `m` cực lớn vì dữ liệu sai hoặc bị sửa trái phép. Login lập tức đưa chuỗi đó vào Argon2id verifier, gây cạn RAM.

**Phân tích:** Phải bảo vệ hash metadata bằng allowlist/cost limits trước KDF, giới hạn work queue/concurrency và phân loại thành dữ liệu không hợp lệ hoặc không thể xác minh. Không thực hiện mọi tham số theo ý dữ liệu mà không có kiểm soát.

## 16. Checklist code review cho API hash và verify

- [ ] Dùng API **password hashing chuyên dụng**, không dùng MD5/SHA-1/SHA-256 thuần hoặc mã hóa đối xứng để lưu mật khẩu.
- [ ] `hash_new` sinh salt mới từ CSPRNG (trực tiếp hoặc do thư viện), dùng scheme/cost đã benchmark.
- [ ] Lưu **toàn bộ encoded hash** cùng metadata đủ verify; không cắt chuỗi vì schema cũ.
- [ ] `verify_existing` dùng salt và tham số từ record đã lưu; **không hash lại với salt mới rồi so chuỗi**.
- [ ] Phân biệt `MATCH`, `MISMATCH`, `INVALID_HASH`, `UNSUPPORTED_SCHEME`, `VERIFY_ERROR` và DB failure.
- [ ] Bắt exception theo thứ tự đúng API thư viện; mismatch không bị biến thành lỗi hệ thống.
- [ ] Có danh sách scheme/version/cost được phép; kiểm tra input và metadata trước KDF để chống resource abuse.
- [ ] Đăng ký/đổi/reset kiểm tra **mật khẩu mới** theo policy độ dài, Unicode, breached password và giới hạn request.
- [ ] Login credential cũ không bị chặn chỉ vì min length mới; có migration/reset an toàn khi cần.
- [ ] Hỗ trợ Argon2id/scrypt/bcrypt/PBKDF2 với verifier/metadata chính xác; legacy được giới hạn phạm vi và thời hạn.
- [ ] Sau MATCH, có `needs_rehash` và nâng cấp bằng **mật khẩu vừa verify**, salt mới, DB CAS/version.
- [ ] Không tự cấp session chỉ vì password MATCH; tiếp tục account state, MFA, session và risk policy.
- [ ] Rate limit/backoff và **giới hạn KDF concurrency**, không dùng backoff dạng blocking `sleep` trong HTTP handler.
- [ ] Có đường xử lý khi KDF/DB lỗi và commit-unknown; **fail closed** và không ghi password/hash yếu.
- [ ] Không log password, encoded hash, token, pepper, raw SQL parameters hoặc request body nhạy cảm.
- [ ] Có test round-trip, hai salt khác nhau, mismatch, malformed hash, cost DoS, Unicode, bcrypt 72 byte, rehash race, DB và KDF failure.

**Kết luận:** Thiết kế tốt **API hash và verify** giúp ứng dụng lưu mật khẩu mà không phải biết lại bản rõ từ database, xác minh chính xác với salt và cost gắn với từng bản ghi, và nâng cấp dần sang cấu hình mạnh hơn khi người dùng đăng nhập. **Hash** là tạo mới với salt và policy hiện hành; **verify** là kiểm tra bằng metadata cũ và phân loại đúng kết quả; **rehash** chỉ diễn ra sau MATCH và phải cập nhật bằng CAS để tránh ghi đè. Kết hợp Argon2id/scrypt/bcrypt/PBKDF2, chống dò đoán online/offline, input/metadata validation, MFA, session policy và logging an toàn mới bảo vệ được toàn bộ luồng xác thực trong ứng dụng thực tế.
