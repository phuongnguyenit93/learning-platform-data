# Xác minh theo algorithm: định tuyến password verifier an toàn khi đăng nhập

**Chương:** Đăng nhập  
**Chủ đề:** Xác minh theo algorithm  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa hai chiều; so sánh Argon2id, bcrypt, scrypt và PBKDF2; dùng salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một hệ thống đang có nhiều loại password hash cần **định tuyến (dispatch) thuật toán theo bộ xác minh đã lưu**, chứ không theo tham số từ request đăng nhập.
2. Phân biệt **nhận diện định dạng**, **kiểm tra tính hợp lệ và giới hạn chi phí**, **verify mật khẩu**, **cấp phiên** và **rehash**.
3. Thực hiện xác minh bằng API của thư viện phù hợp cho **Argon2id, bcrypt, scrypt, PBKDF2-HMAC**, với salt và tham số riêng cho từng bản ghi.
4. Nhận biết lỗi **algorithm confusion**, fallback sang hash yếu, bcrypt cắt 72 byte, thông số KDF quá lớn và xung đột giữa metadata ngoài DB với encoded hash.
5. Thiết kế nâng cấp bcrypt/PBKDF2/scrypt sang Argon2id sau khi xác minh thành công, không giải mã mật khẩu và không ghi đè thao tác đổi mật khẩu đang chạy song song.
6. Kiểm thử đường đăng nhập cả về tính đúng đắn, kiểm soát timing, chống brute force và ngân sách CPU/RAM.

## 1. Vì sao cần “xác minh theo algorithm”?

Một ứng dụng mới có thể chỉ tạo password hash bằng **Argon2id**. Tuy nhiên, cơ sở dữ liệu của một hệ thống lâu năm có thể chứa nhiều thế hệ bộ xác minh:

- Tài khoản mới: Argon2id với các tham số `m/t/p` hiện hành.
- Tài khoản cũ: bcrypt với `cost` và prefix tương ứng.
- Tài khoản được nhập từ nền tảng khác: scrypt với `N/r/p`.
- Tài khoản theo yêu cầu tương thích hoặc tuân thủ: PBKDF2-HMAC-SHA256 với `iterations`.
- Tài khoản quá cũ: một vòng SHA-256/MD5 hoặc format không có scheme rõ ràng, cần kế hoạch migration riêng.

**Không thể kiểm tra mọi bản ghi bằng cùng một lời gọi Argon2id** chỉ vì chính sách hiện hành đã chọn Argon2id. Password hash được tạo bằng thuật toán nào phải được xác minh theo đúng thuật toán, salt, tham số và quy tắc xử lý đầu vào đã dùng để tạo nó.

Ngược lại, không nên để một client gửi `algorithm=md5` hoặc `algorithm=bcrypt` trong request rồi server tin theo. **Nguồn quyết định thuật toán là record được lưu trữ và allowlist của server**, không phải lựa chọn do người dùng hay kẻ tấn công trực tiếp cung cấp.

### Ví dụ tình huống

```text
POST /login
{
  "username": "example-user",
  "password": "<mật khẩu người dùng nhập>"
}

Database:
  user_id = 42
  password_scheme = "bcrypt-2b-v1"
  password_verifier = "$2b$12$..."

Server:
  1. Đọc record của user_id=42.
  2. Xác nhận scheme/prefix/cost hợp lệ theo chính sách legacy.
  3. Dùng bcrypt.checkpw(...) với mật khẩu ứng viên.
  4. Nếu đúng, thực hiện kiểm tra xác thực bổ sung.
  5. Có thể tạo hash Argon2id mới từ mật khẩu vừa được xác minh.
```

Hash không phải mã hóa hai chiều: không có bước giải mã `$2b$...` thành mật khẩu gốc. Luồng verify tính hoặc xác minh kết quả từ **mật khẩu ứng viên**, sau đó trả về đúng/sai.

## 2. Những thành phần phải đi cùng password verifier

Một record cần đủ thông tin để lặp lại phép xác minh trong tương lai, dù thư viện hoặc cấu hình mặc định của ứng dụng đã thay đổi.

| Thành phần | Mục đích | Lưu ở đâu? |
| --- | --- | --- |
| Thuật toán/variant | Chọn Argon2id, bcrypt, scrypt, PBKDF2-HMAC... | Trong encoded hash hoặc cột metadata có kiểm chứng |
| Version | Phân biệt định dạng và quy tắc tiền xử lý của từng thế hệ | Trong hash/metadata |
| Salt | Phân biệt các lần hash, giảm lợi ích tính trước | Trong encoded hash hoặc cột DB; **không cần bí mật** |
| Work factor | Argon2id `m/t/p`, bcrypt `cost`, scrypt `N/r/p`, PBKDF2 `iterations` | Trong encoded hash hoặc metadata |
| Derived key/hash | Giá trị dùng để kiểm tra mật khẩu ứng viên | Trong DB, bảo vệ như dữ liệu nhạy cảm |
| `pepper_id` nếu có | Chỉ đến phiên bản bí mật ngoài DB | Metadata; **không** chứa pepper gốc |
| `auth_version`/credential version | Giúp quản lý tranh chấp và thu hồi phiên khi đổi mật khẩu | DB/trạng thái tài khoản |

Nếu format tự chứa như PHC Argon2id hoặc chuỗi bcrypt đã có salt/chi phí, không nên tự ý tách chúng thành cột rồi làm mất khả năng dùng `verify` của thư viện. Nếu dùng nhiều cột cho PBKDF2/scrypt, cần có **schema rõ ràng và version**.

**Salt khác pepper:** salt là giá trị công khai riêng theo lần hash; pepper là bí mật ngoài DB, đòi hỏi cơ chế khóa, quyền truy cập và vòng đời riêng. Xác minh đúng thuật toán vẫn có thể thất bại nếu bỏ qua sơ đồ pepper từng áp dụng.

## 3. Ba bước tách biệt: identify, validate, verify

Định tuyến thuật toán không nên là một khối code “thử đến khi đúng”. Hãy tách thành ba bước trước khi nghĩ đến rehash:

| Bước | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| **Identify** | Record thuộc **scheme/version đã biết nào**? | Không đoán; từ chối và xử lý record legacy/hỏng theo quy trình |
| **Validate** | Cú pháp, salt, version, tham số và resource bounds có hợp lệ? | **Không chạy KDF** nếu record bất thường |
| **Verify** | Mật khẩu ứng viên có khớp theo scheme đã định danh không? | Từ chối đăng nhập với phản hồi không lộ chi tiết |

Ví dụ chuỗi:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
```

cho biết đây là **Argon2id**, không phải bcrypt; `m=65536` thường là KiB, `t=3` là time cost và `p=1` là parallelism. Máy chủ có thể áp dụng giới hạn chi phí đã phê duyệt rồi chuyển cho thư viện Argon2id verify.

Tương tự, một chuỗi bắt đầu `$2b$12$...` thường là bcrypt, với cost 12, nhưng phải kiểm tra toàn bộ định dạng và tương thích prefix. Không được suy từ chữ `$2` rằng mọi biến thể lịch sử đều được hỗ trợ.

**Một record parse được chưa phải record an toàn để chạy.** Ví dụ Argon2id `m=999999999` có thể gây yêu cầu cấp phát bộ nhớ khổng lồ; PBKDF2 `iterations` quá lớn có thể chiếm CPU rất lâu. Resource bounds phải được kiểm tra **trước** KDF.

## 4. Quy trình đăng nhập có định tuyến thuật toán

```mermaid
flowchart TD
    A["POST /login: username + password"] --> B["Giới hạn kích thước input, chống lạm dụng"]
    B --> C["Lookup tài khoản và verifier"]
    C --> D{"Có bản ghi và được phép xác thực?"}
    D -->|Không| E["Nhánh từ chối chung, chính sách chống enumeration"]
    D -->|Có| F["Identify scheme/version từ record"]
    F --> G{"Allowlist, format và resource bounds hợp lệ?"}
    G -->|Không| H["Fail closed; cảnh báo lỗi record"]
    G -->|Có| I["Điều tiết số KDF đồng thời"]
    I --> J{"Scheme đã được chấp nhận"}
    J -->|Argon2id| K["argon2-cffi verify"]
    J -->|bcrypt legacy| L["bcrypt.checkpw"]
    J -->|scrypt legacy| M["hashlib.scrypt + compare_digest"]
    J -->|PBKDF2 legacy| N["pbkdf2_hmac + compare_digest"]
    K --> O{"Mật khẩu đúng?"}
    L --> O
    M --> O
    N --> O
    O -->|Không| P["Thông báo chung; ghi nhận thất bại"]
    O -->|Có| Q["MFA / risk check / trạng thái tài khoản"]
    Q --> R{"Xác thực đầy đủ?"}
    R -->|Không| P
    R -->|Có| S["Cân nhắc rehash chính sách mới và CAS"]
    S --> T["Cấp phiên/token theo auth_version hiện tại"]
```

**Thứ tự rất quan trọng.** Nên áp dụng kiểm soát input/rate limit và xác minh dữ liệu record hợp lệ **trước** khi chạy KDF. KDF có thể tốn CPU/RAM, đặc biệt với Argon2id/scrypt. Một hệ thống không điều tiết dễ bị biến thành bộ máy chạy hàng loạt hash theo yêu cầu của kẻ tấn công.

Sau khi mật khẩu đúng, hệ thống vẫn phải kiểm tra **MFA, rủi ro, trạng thái khóa hoặc vô hiệu hóa tài khoản**, rồi mới cấp phiên. Việc verify mật khẩu chỉ là một bước trong xác thực hoàn chỉnh.

## 5. Cách định danh thuật toán và tránh algorithm confusion

### 5.1. Các tín hiệu thông dụng

| Kiểu lưu | Ví dụ minh họa | Trường dùng để chọn verifier |
| --- | --- | --- |
| Argon2id PHC | `$argon2id$v=19$m=65536,t=3,p=1$...` | Prefix, version và tham số trong chuỗi |
| bcrypt MCF | `$2b$12$...` | Prefix bcrypt đã phê duyệt và cost |
| scrypt | `scrypt-v1$16384$8$1$...` | Scheme/version và N/r/p theo format ứng dụng |
| PBKDF2-HMAC | `pbkdf2-sha256-v1$600000$...` | Scheme/PRF/iterations theo format ứng dụng |
| Một vòng SHA-256 legacy | Chỉ digest hex hoặc scheme cũ | **Không tự đoán** từ chiều dài; cần mapping legacy xác nhận |

Các chuỗi scrypt/PBKDF2 trong bảng **chỉ là format minh họa do ứng dụng có thể tự quy định**; không phải chuẩn thống nhất được mọi framework hỗ trợ. Khi sử dụng một framework cụ thể, cần bám định dạng có tài liệu của framework đó.

### 5.2. Allowlist thay vì chọn thuật toán tùy ý

Server cần xác định tập được phép, ví dụ:

```text
allowed_for_verify:
  - argon2id (hiện hành)
  - bcrypt-2b (legacy có kiểm thử)
  - scrypt-v1 (legacy có kiểm thử)
  - pbkdf2-sha256-v1 (legacy có kiểm thử)

allowed_for_new_hash:
  - argon2id
```

**Danh sách được phép để xác minh có thể rộng hơn danh sách được phép tạo mới.** Đây là nền tảng của migration: giữ khả năng đăng nhập cho tài khoản cũ mà không sinh thêm password verifier lỗi thời.

Nếu DB lưu `algorithm="argon2id"` bên ngoài nhưng encoded hash là `$2b$...`, phải coi là **record mâu thuẫn**, không tự tin một bên và không “thử cả hai”. Nếu thuật toán không có trong allowlist, không được fallback sang `SHA256(password)`, `MD5` hoặc bất kỳ lựa chọn nào do client gợi ý.

### 5.3. Đừng coi việc parse đúng là chứng minh nguồn gốc hợp pháp

Kẻ tấn công có quyền sửa password hash trong DB có thể thay bằng một hash **đúng định dạng** của mật khẩu do họ biết. Parser không thể biết hash đó được ghi bởi luồng đổi mật khẩu hợp lệ hay bởi một tác nhân không có quyền.

Cần bảo vệ riêng **quyền ghi database, kiểm soát giao dịch, audit, backup và quy trình ứng phó sự cố**. Format validation giảm lỗi và DoS, không thay thế toàn vẹn dữ liệu hay phân quyền.

## 6. Xác minh Argon2id

Argon2id thường là lựa chọn ưu tiên cho password hashing của ứng dụng mới vì có **memory-hardness** và hỗ trợ tham số `m/t/p` để điều chỉnh chi phí.

Một PHC string điển hình:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Các thông tin cần quan tâm:

- Prefix `argon2id`, không âm thầm chấp nhận `argon2i`/`argon2d` nếu không nằm trong chính sách.
- Version `v=19` là version thuật toán, không phải số lần rehash.
- `m` thường biểu diễn **KiB** của vùng bộ nhớ làm việc; `t` là time cost; `p` là parallelism.
- Salt phải là ngẫu nhiên riêng cho mỗi lần tạo verifier; encoded hash cho phép thư viện đọc lại salt.
- Tham số được lưu trong hash để có thể verify **hash cũ bằng thông số cũ**, không phải luôn bằng thông số mặc định mới của ứng dụng.

Dùng `PasswordHasher.verify(stored_hash, candidate)` của `argon2-cffi` hoặc API tương đương từ thư viện được duy trì. **Không tự tính lại Argon2id rồi so hai encoded hash mới tạo**, vì salt mới sẽ khác.

### Kiểm tra ngân sách trước khi chạy

Nếu `m=65536 KiB` tương ứng khoảng **64 MiB** cho một phép KDF, 40 verify đồng thời có thể cần **2.560 MiB (2,5 GiB)** riêng cho vùng làm việc, chưa tính overhead. Một record bất thường với `m` cực lớn cần bị chặn trước thư viện; tổng số KDF concurrent cũng cần giới hạn độc lập với kiểm tra từng record.

Không nên nâng tham số chỉ vì “càng cao càng tốt” mà không benchmark. Work factor phải giúp làm chậm offline guessing nhưng vẫn nằm trong ngân sách RAM/CPU phục vụ người dùng hợp lệ.

## 7. Xác minh bcrypt legacy

Bcrypt có encoded hash gồm prefix, cost, salt và kết quả. Một format thường gặp:

```text
$2b$12$<22 ký tự salt><31 ký tự bcrypt output>
```

- `$2b$`, `$2a$`, `$2y$` và các prefix lịch sử không tự động tương đương trong mọi thư viện.
- Cost tăng theo thang gần `2^cost`; cost 14 tốn khoảng bốn lần công việc cốt lõi so với cost 12, không phải tăng thêm 2 vòng đơn giản.
- Bcrypt chủ yếu tăng chi phí CPU; nó không memory-hard như Argon2id hoặc scrypt.
- Nhiều triển khai bcrypt chỉ sử dụng **72 byte đầu tiên** của mật khẩu; một số thư viện mới từ chối mật khẩu dài hơn thay vì cắt âm thầm.

**Điểm dễ sai khi dispatch:** nếu một tài khoản dùng bcrypt legacy, server phải biết liệu bản ghi ban đầu được tạo từ phiên bản thư viện có cắt đầu vào ở byte 72 hay có quy tắc prehash/Unicode riêng. Không thể chỉ dựa vào tiền tố `$2b$` để xác nhận mọi byte mật khẩu người dùng nhập đã tham gia xác minh.

Nếu verifier cũ **từng cắt âm thầm**, một ứng viên có cùng 72 byte đầu nhưng phần đuôi khác có thể được coi là khớp trong hệ thống cũ. **Không nên rehash nguyên toàn bộ ứng viên dài thành Argon2id** như thể phần đuôi đã được chứng minh. Cần đường migration/đặt lại mật khẩu sau kiểm tra quyền phù hợp.

Với hệ thống mới cần hỗ trợ passphrase Unicode dài, ưu tiên KDF không vướng giới hạn bcrypt này. Nếu vẫn giữ bcrypt, chính sách phải minh bạch và các đường đăng ký/đổi/reset/login phải xử lý input nhất quán.

## 8. Xác minh scrypt legacy

scrypt sử dụng các tham số như:

```text
N (hay n) = hệ số chi phí, thông thường là lũy thừa của 2
r          = block-size parameter
p          = parallelization parameter
salt       = giá trị ngẫu nhiên riêng cho record
dkLen      = độ dài derived key
```

Thư viện nhận `password + salt + N/r/p` và dẫn xuất một chuỗi byte; server so sánh với derived key đã lưu bằng API timing-safe. **Không được tự tính scrypt bằng tham số hiện hành rồi bỏ qua N/r/p của hash cũ**.

Một ước lượng thường dùng cho vùng nhớ chính là **khoảng `128 × N × r` byte**, chưa tính overhead và khác biệt triển khai. Ví dụ `N=16384,r=8` tương ứng khoảng 16 MiB cho cấu trúc chính; các ràng buộc API hoặc OpenSSL có thể yêu cầu ngân sách lớn hơn. Phải validate `N/r/p`, độ dài output và giới hạn `maxmem` thích hợp trước khi gọi thư viện.

Nếu một cột DB `password_scheme=scrypt-v1` nhưng metadata n/r/p bị thiếu hoặc bị sửa, không thử các tập tham số khác nhau “đến khi match”. Đó là đường verify thiếu định dạng và làm bề mặt lỗi tăng lên.

## 9. Xác minh PBKDF2-HMAC legacy

PBKDF2 dùng PRF như **HMAC-SHA256**, salt và tham số `iterations`. Một format do ứng dụng quy định có thể là:

```text
pbkdf2-sha256-v1$600000$<salt-base64>$<derived-key-base64>
```

Để verify:

1. Xác định chính xác PRF (HMAC-SHA256 ở ví dụ này), iterations, salt và độ dài output của record.
2. Kiểm tra iterations là số nguyên trong phạm vi được hỗ trợ; không dùng `eval`, số thực hoặc `1e9` tự do.
3. Tính `PBKDF2-HMAC-SHA256(candidate, salt, iterations, dklen)`.
4. So sánh derived key mới với giá trị lưu bằng `hmac.compare_digest`.

PBKDF2 có work factor CPU nhưng **không memory-hard** như Argon2id/scrypt. Một bản ghi với số vòng thấp có thể **vẫn được phép verify legacy**, sau đó chuyển sang cấu hình/thuật toán mới khi có mật khẩu đúng. Ngược lại, metadata iterations khổng lồ có thể dẫn đến CPU DoS và cần bị chặn.

Nếu một hệ thống cũ từng dùng PBKDF2-HMAC-SHA1, đó phải là **scheme riêng được kiểm kê và đánh giá**, không được âm thầm coi là HMAC-SHA256. Không suy thuật toán từ số ký tự hex/base64 của kết quả.

## 10. Ví dụ Python: dispatch bốn thuật toán theo record

Ví dụ sau trình bày một tập **format có chủ đích**:

- Argon2id PHC `v=19`;
- bcrypt `$2b$` đã được kiểm thử;
- `scrypt-v1$N$r$p$salt_b64$dk_b64`;
- `pbkdf2-sha256-v1$iterations$salt_b64$dk_b64`.

Đây là **ví dụ giáo dục**, không phải bộ xác thực production hoàn chỉnh. Các ngưỡng số học chỉ minh họa cách giới hạn work factor, **không phải khuyến nghị cố định**. Production phải căn cứ trên thư viện, hash legacy thật, thông số phần cứng và chính sách an ninh.

```python
# Cài thư viện cần thiết trong dự án:
# python -m pip install argon2-cffi bcrypt
import base64
import binascii
import hashlib
import hmac
import re

import bcrypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

MAX_RECORD_CHARS = 512
MAX_PASSWORD_BYTES = 1024

# Parser hẹp: chỉ format mà ví dụ này đã định nghĩa.
ARGON2ID = re.compile(
    r"\$argon2id\$v=19\$m=([1-9][0-9]*),"
    r"t=([1-9][0-9]*),p=([1-9][0-9]*)\$"
    r"([A-Za-z0-9+/]+)\$([A-Za-z0-9+/]+)"
)
BCRYPT_2B = re.compile(r"\$2b\$([0-9]{2})\$[./A-Za-z0-9]{53}")
SCRYPT_V1 = re.compile(
    r"scrypt-v1\$([1-9][0-9]*)\$([1-9][0-9]*)\$"
    r"([1-9][0-9]*)\$([A-Za-z0-9+/=]+)\$([A-Za-z0-9+/=]+)"
)
PBKDF2_V1 = re.compile(
    r"pbkdf2-sha256-v1\$([1-9][0-9]*)\$"
    r"([A-Za-z0-9+/=]+)\$([A-Za-z0-9+/=]+)"
)

argon = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # Tham số tạo mới minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

class InvalidVerifierRecord(ValueError):
    """Lỗi dữ liệu verifier, khác với nhập sai mật khẩu."""

def canonical_b64(value: str, *, phc: bool = False) -> bytes:
    if len(value) > 128:
        raise InvalidVerifierRecord("Encoded field too long")
    raw_value = value if not phc else value + "=" * (-len(value) % 4)
    try:
        decoded = base64.b64decode(raw_value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InvalidVerifierRecord("Bad base64 field") from exc
    again = base64.b64encode(decoded).decode("ascii")
    if (again.rstrip("=") if phc else again) != value:
        raise InvalidVerifierRecord("Non-canonical base64 field")
    return decoded

def check_password_input(password: str) -> bytes:
    if not isinstance(password, str):
        raise ValueError("Password must be text")
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password too large")
    # Chính sách Unicode/normalization và breached passwords
    # phải nhất quán với scheme và được áp dụng riêng.
    return raw

def verify_by_algorithm(password: str, encoded: str,
                        declared_scheme: str) -> bool:
    raw = check_password_input(password)

    if not isinstance(encoded, str):
        raise InvalidVerifierRecord("Verifier type")
    if not (1 <= len(encoded) <= MAX_RECORD_CHARS):
        raise InvalidVerifierRecord("Verifier size")
    if not encoded.isascii():
        raise InvalidVerifierRecord("Verifier must be ASCII")

    a = ARGON2ID.fullmatch(encoded)
    if a is not None:
        if declared_scheme != "argon2id":
            raise InvalidVerifierRecord("Scheme conflict")
        m_kib, t, p = map(int, a.group(1, 2, 3))
        if not (32768 <= m_kib <= 262144 and
                1 <= t <= 8 and 1 <= p <= 4 and m_kib >= 8 * p):
            raise InvalidVerifierRecord("Argon2id parameters")
        salt = canonical_b64(a.group(4), phc=True)
        digest = canonical_b64(a.group(5), phc=True)
        if not (16 <= len(salt) <= 32 and 16 <= len(digest) <= 64):
            raise InvalidVerifierRecord("Argon2id lengths")
        try:
            return argon.verify(encoded, password)
        except VerifyMismatchError:
            return False
        except (InvalidHashError, VerificationError) as exc:
            raise InvalidVerifierRecord("Argon2 verifier error") from exc

    b = BCRYPT_2B.fullmatch(encoded)
    if b is not None:
        if declared_scheme != "bcrypt-2b-legacy":
            raise InvalidVerifierRecord("Scheme conflict")
        cost = int(b.group(1))
        if not (10 <= cost <= 15):
            raise InvalidVerifierRecord("bcrypt cost")
        if len(raw) > 72:
            # Không cố xử lý legacy truncation bằng cách cắt âm thầm.
            # Tài khoản legacy cần policy/flow khôi phục riêng.
            raise InvalidVerifierRecord("bcrypt input policy mismatch")
        try:
            return bcrypt.checkpw(raw, encoded.encode("ascii"))
        except ValueError as exc:
            raise InvalidVerifierRecord("bcrypt verifier error") from exc

    s = SCRYPT_V1.fullmatch(encoded)
    if s is not None:
        if declared_scheme != "scrypt-v1":
            raise InvalidVerifierRecord("Scheme conflict")
        n, r, p = map(int, s.group(1, 2, 3))
        if n not in (16384, 32768) or r != 8 or p not in (1, 2):
            raise InvalidVerifierRecord("scrypt parameters")
        # 128*n*r ước lượng vùng RAM chính, không tính overhead.
        if 128 * n * r > 64 * 1024 * 1024:
            raise InvalidVerifierRecord("scrypt memory cap")
        salt = canonical_b64(s.group(4))
        expected = canonical_b64(s.group(5))
        if len(salt) != 16 or len(expected) != 32:
            raise InvalidVerifierRecord("scrypt lengths")
        try:
            actual = hashlib.scrypt(
                raw, salt=salt, n=n, r=r, p=p,
                dklen=32, maxmem=128 * 1024 * 1024,
            )
        except ValueError as exc:
            raise InvalidVerifierRecord("scrypt verifier error") from exc
        return hmac.compare_digest(actual, expected)

    k = PBKDF2_V1.fullmatch(encoded)
    if k is not None:
        if declared_scheme != "pbkdf2-sha256-v1":
            raise InvalidVerifierRecord("Scheme conflict")
        iterations = int(k.group(1))
        if not (100000 <= iterations <= 2000000):
            raise InvalidVerifierRecord("PBKDF2 iterations")
        salt = canonical_b64(k.group(2))
        expected = canonical_b64(k.group(3))
        if len(salt) != 16 or len(expected) != 32:
            raise InvalidVerifierRecord("PBKDF2 lengths")
        actual = hashlib.pbkdf2_hmac(
            "sha256", raw, salt, iterations, dklen=32
        )
        return hmac.compare_digest(actual, expected)

    # Không thử lại SHA-256/MD5, không nhận prefix lạ.
    raise InvalidVerifierRecord("Unknown verifier scheme")
```

### 10.1. Những gì đoạn mã đã thể hiện

- **Tách scheme khai báo và encoded hash:** hai nguồn metadata phải phù hợp; mâu thuẫn bị từ chối.
- **Allowlist hẹp:** không tự động chấp nhận Argon2i/d, bcrypt prefix lịch sử, PBKDF2 PRF khác hoặc một vòng SHA-256.
- **Giới hạn resource trước KDF:** kiểm tra `m/t/p`, `cost`, `N/r/p`, `iterations` và độ dài record trước khi chạy.
- **Dùng API của thư viện:** `argon.verify`, `bcrypt.checkpw`, `hashlib.scrypt`, `hashlib.pbkdf2_hmac`.
- **So sánh derived key an toàn:** `hmac.compare_digest` được dùng cho hai kết quả scrypt/PBKDF2 có độ dài cố định.
- **Không coi record lỗi là mật khẩu sai ở logic nội bộ:** exception `InvalidVerifierRecord` cho phép cảnh báo về format/hỏng dữ liệu.

### 10.2. Giới hạn phải ghi nhớ

Đây **không phải auth service đầy đủ**. Nó chưa có:

- Rate limit, hàng đợi KDF, bộ giới hạn concurrency hoặc ngân sách toàn hệ thống.
- Truy vấn DB, transaction, MFA, khóa tài khoản, session token, audit/monitoring.
- Pepper, HMAC prehash, Unicode normalization phiên bản cũ hoặc danh sách mật khẩu bị lộ.
- Kiểm tra integrity của bản ghi, bảo vệ quyền ghi DB và xử lý import từ hệ thống khác.
- Hỗ trợ các format legacy ngoài bốn scheme được định nghĩa.

Đặc biệt, dải cost dùng trong ví dụ có thể **từ chối tài khoản legacy hợp lệ** nếu dữ liệu thực tế có tham số ngoài dải. Trong production phải kiểm kê bản ghi thật, thiết kế allowlist có phiên bản và mở rộng có chủ đích, không gỡ bỏ mọi giới hạn để “login cho dễ”.

**Vấn đề Python exception:** lỗi thư viện do thiếu bộ nhớ, vấn đề môi trường hoặc cấu hình phải được coi là **lỗi dịch vụ**, không cấp phiên và không bị nuốt im lặng thành kết quả thành công. Ở lớp HTTP có thể trả thông điệp chung, nhưng telemetry nội bộ cần phân biệt sai mật khẩu, record hỏng và lỗi hệ thống.

## 11. Sinh dữ liệu thử để kiểm tra dispatch

Dùng **mật khẩu giả**, không sử dụng mật khẩu sản xuất:

```python
import secrets

synthetic_password = "test-passphrase-khong-dung-that"

# Argon2id do thư viện tự sinh salt mới.
a = argon.hash(synthetic_password)
assert verify_by_algorithm(synthetic_password, a, "argon2id")
assert not verify_by_algorithm("wrong-password", a, "argon2id")

# bcrypt giả lập legacy (đầu vào dưới 72 byte UTF-8).
b = bcrypt.hashpw(
    synthetic_password.encode("utf-8"),
    bcrypt.gensalt(rounds=12),
).decode("ascii")
assert verify_by_algorithm(synthetic_password, b, "bcrypt-2b-legacy")

# scrypt: format riêng của ví dụ, salt và dk dài 16/32 byte.
salt_s = secrets.token_bytes(16)
dk_s = hashlib.scrypt(
    synthetic_password.encode("utf-8"),
    salt=salt_s, n=16384, r=8, p=1, dklen=32,
    maxmem=128 * 1024 * 1024,
)
s = "$".join([
    "scrypt-v1", "16384", "8", "1",
    base64.b64encode(salt_s).decode("ascii"),
    base64.b64encode(dk_s).decode("ascii"),
])
assert verify_by_algorithm(synthetic_password, s, "scrypt-v1")

# PBKDF2-HMAC-SHA256: format riêng của ví dụ.
salt_p = secrets.token_bytes(16)
dk_p = hashlib.pbkdf2_hmac(
    "sha256", synthetic_password.encode("utf-8"),
    salt_p, 600_000, dklen=32,
)
p = "$".join([
    "pbkdf2-sha256-v1", "600000",
    base64.b64encode(salt_p).decode("ascii"),
    base64.b64encode(dk_p).decode("ascii"),
])
assert verify_by_algorithm(synthetic_password, p, "pbkdf2-sha256-v1")
assert not verify_by_algorithm("wrong-password", p, "pbkdf2-sha256-v1")
```

Bộ dữ liệu này mô tả **cách gọi và đối chiếu format**, không phải chứng nhận bảo mật. Kiểm thử thật còn phải đo hoạt động under load, record malformed, cạnh tranh DB, timeout, tình trạng khóa tài khoản và pepper nếu có.

## 12. Khi một thuật toán đã cũ: verify trước, rehash sau

**Nâng cấp hash không đồng nghĩa sửa trường `algorithm` hoặc tăng số vòng trong DB.** Bộ xác minh mới phải được tạo từ mật khẩu **đúng** hoặc mật khẩu **mới** trong luồng reset đáng tin cậy.

Một chính sách đơn giản:

```text
current_creation_scheme = argon2id
accepted_for_verify = argon2id + danh sách legacy được kiểm thử

Login hợp lệ qua legacy:
  verify với salt/PRF/cost/version cũ
  hoàn tất bước MFA/risk theo chính sách
  tạo Argon2id hash mới từ mật khẩu vừa verify
  cập nhật DB có điều kiện (CAS)
  cấp phiên nếu credential/account state vẫn nhất quán
```

### Tại sao dùng compare-and-swap?

Hai request có thể chạy song song:

1. Request đăng nhập A đọc hash bcrypt cũ và đang chạy verify.
2. Request B đổi mật khẩu thành công, lưu hash Argon2id của mật khẩu mới.
3. A hoàn thành verify bcrypt cũ và tạo hash Argon2id từ mật khẩu **cũ**.
4. Nếu A ghi đè mù quáng, thao tác đổi mật khẩu B bị đảo ngược.

Một cập nhật có điều kiện có thể kiểm tra **hash/credential version vẫn là giá trị đã đọc ban đầu**:

```sql
UPDATE account_credentials
SET password_verifier = :new_hash,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND password_verifier = :observed_hash;
```

Nếu số dòng cập nhật bằng 0, không được ép ghi lại hash cũ. Phải xử lý tình huống credential đã thay đổi, và **không tự động cấp phiên dựa trên credential snapshot đã lỗi thời** nếu chính sách an ninh yêu cầu xác minh lại. Đối với token phiên chứa `auth_version`, cần kiểm tra trạng thái hiện tại trước khi phát hành.

### Khi legacy bcrypt từng cắt mật khẩu dài

Đừng rehash toàn bộ chuỗi dài sau khi một thư viện bcrypt cũ chỉ xác minh được 72 byte đầu. Cần **đường xử lý legacy có phân biệt** và quy trình đặt mật khẩu mới/step-up đủ mạnh. Một lần verify theo hành vi truncation không chứng minh suffix đã được kiểm tra.

### Hash cũ quá yếu và sự cố lộ DB

Nếu từng lưu SHA-256 một vòng, bản ghi cũ có thể được đưa vào luồng migration chuyên biệt sau đánh giá rủi ro, hoặc hệ thống có thể yêu cầu reset cho nhóm tài khoản đó. **Không mặc định bật fallback tự động** để mọi login “nếu Argon2id sai thì thử SHA-256”.

Nếu database đã bị lộ, rehash sau này **không xóa** các mật khẩu đã bị đối phương đoán từ bản dump. Phải áp dụng quy trình ứng phó sự cố, có thể buộc reset, thu hồi phiên/refresh token và tăng xác thực đa yếu tố.

## 13. Pepper và tiền xử lý làm thay đổi cách verify

Một hệ thống có thể dùng sơ đồ như:

```text
scheme = "argon2id-hmac-prehash-v2"
pepper_id = "pepper-v3"
KDF_input = HMAC-SHA256(key=pepper_v3, message=password_bytes)
verifier = Argon2id(KDF_input, salt, m, t, p)
```

Đây là **sơ đồ minh họa**, không tự động tương đương một triển khai chuẩn của mọi thư viện. Nếu dùng nó, cần quy định chính xác encoding của password, đầu ra HMAC, version, pepper và cách verify.

Hệ thống không được:

- Đưa plaintext password trực tiếp vào Argon2id khi record thực tế đã dùng HMAC prehash, rồi kết luận mật khẩu sai.
- Bỏ qua pepper khi kho bí mật lỗi để “đăng nhập tạm”.
- Lấy một `pepper_id` tùy ý từ DB để truy cập mọi khóa trong secret manager.
- Lưu khóa pepper cùng password hash hoặc log khóa khi gặp lỗi.
- Tự tăng `pepper_id` mà không tạo verifier tương ứng.

**Pepper và salt có chức năng khác nhau.** Salt thường lưu trong verifier; pepper là bí mật quản lý ngoài DB. Mọi biến thể có pepper phải được đưa vào **scheme/version riêng trong dispatch**, không chỉ thêm một cờ boolean rồi bỏ qua khi lỗi.

## 14. So sánh timing-safe: dùng đúng chỗ

Khi verify Argon2id hoặc bcrypt, hãy dùng **hàm verify của thư viện** để kiểm tra mật khẩu. Không tự tính hai encoded hash mới rồi so `==`; salt ngẫu nhiên làm kết quả thay đổi.

Với các scheme như PBKDF2 và scrypt mà ứng dụng tự lưu derived key, dùng:

```python
import hmac

if len(actual) == len(expected):
    matched = hmac.compare_digest(actual, expected)
else:
    matched = False
```

`compare_digest` được thiết kế giảm khả năng nội dung bí mật bị rò qua thời gian so sánh. Nhưng nó **không đảm bảo** che giấu khác biệt về độ dài/kiểu dữ liệu, và **không làm toàn bộ endpoint constant-time**.

Ví dụ luồng login có thể vẫn chênh lệch đáng kể:

```text
Tài khoản tồn tại:
  DB lookup -> Argon2id verify -> sai

Tài khoản không tồn tại:
  DB lookup -> không có hash -> trả lỗi
```

Kẻ tấn công có thể thử suy ra **sự tồn tại của tài khoản** từ latency, mã lỗi hoặc kích thước response. Có thể dùng một dummy verifier trong một số thiết kế để giảm chênh lệch, nhưng phải giới hạn request và KDF concurrency; **không chạy KDF đắt vô hạn cho username giả** chỉ để làm đều thời gian.

Thông báo lỗi chung là cần thiết nhưng chưa đủ: phải kiểm tra cả timing, rate limit, log, side effect và tình trạng tài khoản.

## 15. Điều tiết chi phí xác minh theo thuật toán

Mỗi thuật toán có kiểu tiêu thụ tài nguyên khác nhau:

| Scheme | Tham số quyết định chi phí | Nguy cơ nếu metadata không được giới hạn |
| --- | --- | --- |
| Argon2id | `m/t/p` | Cấp phát RAM lớn, tăng CPU và contention |
| scrypt | `N/r/p` và giới hạn bộ nhớ thư viện | Cạn RAM/CPU, lỗi do cấu hình OpenSSL |
| bcrypt | `cost` | CPU bị chiếm lâu vì cost tăng theo lũy thừa |
| PBKDF2-HMAC | `iterations`, `dkLen` | CPU cao kéo dài, tính quá nhiều block đầu ra |
| Hash nhanh một vòng | Không có work factor thích hợp | Dễ bị offline guessing; **không dùng tạo mới** |

Khi vận hành, phải đặt cả:

1. **Giới hạn chi phí của từng record** trước khi verify.
2. **Giới hạn số phép KDF đồng thời trên instance/pool**, tính tổng login, register, change-password và reset.
3. **Giới hạn tốc độ/độ lớn request**, phát hiện automation, hàng đợi hữu hạn và timeout.
4. **Quan sát p50/p95/p99**, CPU, RSS/RAM, hàng đợi, số tác vụ đang chạy, lỗi KDF và tỷ lệ verify theo scheme.

Không chọn thuật toán dựa trên việc **login có vẻ nhanh nhất**. Password hashing cố ý đắt để làm khó offline guessing; cần lựa chọn mức giá hợp lý cho bảo mật **và** khả năng phục vụ.

## 16. Phân biệt sai mật khẩu, record lỗi và hệ thống lỗi

Đối với phía client, nhiều nhánh có thể dùng thông báo chung để không tiết lộ tài khoản hay scheme. Nhưng **bên trong** phải phân biệt rõ:

| Trạng thái nội bộ | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `BAD_PASSWORD` | Record hợp lệ, đã verify và không khớp | Từ chối, ghi nhận thử sai/rate limit |
| `UNKNOWN_ACCOUNT` | Không có tài khoản | Phản hồi chung và chống enumeration |
| `INVALID_VERIFIER` | Scheme không biết, hash hỏng, tham số vượt cap hoặc metadata mâu thuẫn | **Không verify**; fail closed và cảnh báo dữ liệu |
| `KDF_UNAVAILABLE` | Lỗi thiếu RAM, backend crypto lỗi hoặc bị điều tiết | Không cấp phiên; có cơ chế báo lỗi dịch vụ |
| `PEPPER_UNAVAILABLE` | Thiếu khóa cần thiết cho scheme có pepper | Fail closed; không downgrade |
| `MFA_REQUIRED` | Password đúng nhưng chưa đủ điều kiện cấp phiên | Yêu cầu MFA/step-up, không coi đã login xong |
| `SUCCESS` | Toàn bộ điều kiện xác thực được đáp ứng | Cấp phiên theo phiên bản credential hiện tại |

**Đừng nuốt mọi exception thành `False` rồi coi đó là sai mật khẩu.** Nếu một đợt deploy làm hỏng format của 100.000 bản ghi, hệ thống cần cảnh báo/điều tra; nếu xem hết là sai mật khẩu, vừa che giấu sự cố vừa có thể kích hoạt khóa tài khoản hàng loạt.

Ngược lại, không in raw exception chứa verifier/secret hoặc stack trace ra response HTTP. Log nên ghi mã lỗi tối thiểu, scheme/phiên bản đã cho phép, request correlation ID và trạng thái không nhạy cảm; tránh ghi plaintext password, raw verifier, pepper, token reset hay dữ liệu HMAC trung gian.

## 17. Ma trận kiểm thử xác minh theo algorithm

| Test case | Kỳ vọng |
| --- | --- |
| Argon2id PHC hợp lệ, đúng mật khẩu | Verify đúng, tiếp tục MFA và cấp phiên khi đủ điều kiện |
| Argon2id PHC hợp lệ, sai mật khẩu | Verify sai, không cấp phiên |
| Argon2id `m` quá lớn | Từ chối trước KDF, không cấp phát RAM theo giá trị đó |
| Argon2i/d xuất hiện khi chỉ allowlist Argon2id | Không tự verify, cần nhánh legacy riêng nếu được phê duyệt |
| bcrypt `$2b$` đúng password/cost | Verify đúng bằng bcrypt và có thể rehash |
| bcrypt prefix `$2y$` không hỗ trợ | Fail closed, không tự thay prefix |
| bcrypt legacy input dài trên 72 byte | Không cắt âm thầm; xử lý chính sách legacy/reset |
| scrypt N/r/p hợp lệ | Verify bằng đúng tham số đã lưu |
| scrypt N/r/p quá lớn hoặc sai cấu trúc | Chặn trước khi gọi `hashlib.scrypt` |
| PBKDF2 PRF/SHA-256 đúng và iterations hợp lệ | Derived key so khớp bằng `compare_digest` |
| PBKDF2 iterations âm, `1e9`, salt hỏng | Fail closed trước KDF |
| Metadata ngoài nói Argon2id, hash có prefix bcrypt | Record conflict, không “thử cả hai” |
| Client gửi `algorithm=md5` hoặc `algorithm=argon2id` | Tham số client không điều khiển verifier dispatch |
| Hash hỏng, lỗi bộ nhớ hoặc lỗi KMS | Không tạo phiên, có cảnh báo và phản hồi bên ngoài phù hợp |
| Password đúng nhưng MFA chưa hoàn tất | Không cấp phiên đăng nhập đầy đủ |
| Login legacy đúng và đủ điều kiện | Rehash Argon2id với salt mới, CAS DB |
| Đồng thời có yêu cầu đổi/reset mật khẩu | Login/re-hash không ghi đè credential mới hoặc cấp phiên từ snapshot lỗi thời |
| Hai tài khoản cùng mật khẩu | Salt khác nhau tạo verifier khác nhau |
| Khôi phục backup có hash legacy | Verify được nhánh được phê duyệt, policy migration không bị đảo ngược |
| Nhiều request sai đồng thời | Rate limit, queue và giới hạn KDF bảo vệ CPU/RAM |
| Account tồn tại/không tồn tại | Không tiết lộ rõ qua lỗi, status/body, timing dễ khai thác |
| Kiểm tra log/trace | Không chứa plaintext password, raw hash, pepper và token nhạy cảm |

### Kiểm thử biên và fuzz

Hãy tạo các **fixture giả** và biến đổi chúng: cắt chuỗi ở mọi vị trí, nhân đôi dấu `$`, đổi một ký tự base64, tăng `m` hoặc `iterations` lên số rất lớn, thêm newline/NUL, đổi tiền tố `$2b$` thành `$2y$`, làm mâu thuẫn cột `scheme`.

Tiêu chí: record sai **bị từ chối trước KDF**, không crash, không vô tình thử thuật toán khác và không tiết lộ dữ liệu bí mật trong lỗi. Dùng môi trường test được phép; tránh tạo tải stress trên production.

## 18. Những hiểu lầm phổ biến

| Hiểu lầm | Giải thích đúng |
| --- | --- |
| “Cứ dùng hàm verify Argon2id cho mọi hash” | Hash bcrypt, scrypt và PBKDF2 cần verifier tương ứng với format cũ |
| “Client biết thuật toán nào nên server tin tham số algorithm” | Server chọn theo record và allowlist, client không được chọn đường xác minh |
| “Nếu bcrypt không khớp, thử SHA-256 rồi MD5 cho tiện” | Fallback tùy tiện tạo đường yếu và lỗi confusion; chỉ legacy scheme có chủ đích mới được verify |
| “Hash có prefix hợp lệ thì có thể chạy ngay” | Phải validate toàn bộ format, cost, salt/length và resource bounds |
| “Thay cost trong hash là đã nâng cấp” | Đổi tham số không tạo verifier mới; cần rehash từ mật khẩu đã xác minh |
| “bcrypt checkpw đúng chứng minh cả mật khẩu 100 byte đúng” | Legacy có thể đã cắt 72 byte; phải biết quy tắc xử lý lịch sử |
| “Salt phải giữ bí mật nên không được lưu trong hash” | Salt thường công khai và lưu cùng verifier; pepper mới là bí mật ngoài DB |
| “Dùng compare_digest thì toàn bộ login constant-time” | Nó chỉ bảo vệ bước so sánh cụ thể, không che DB lookup, KDF và MFA |
| “Tăng work factor vô hạn sẽ an toàn hơn” | Có thể tạo CPU/RAM DoS; phải benchmark và giới hạn đồng thời |
| “Verify đúng mật khẩu là có thể cấp phiên ngay” | Còn MFA, trạng thái tài khoản, phiên bản credential và các kiểm tra rủi ro |

## 19. Bài tập tình huống

Một nền tảng có 200.000 tài khoản:

- Nhóm A: Argon2id PHC `m=65536,t=3,p=1`.
- Nhóm B: bcrypt `$2b$` cost 12, trong đó một số bản ghi do thư viện legacy từng cắt đầu vào trên 72 byte.
- Nhóm C: PBKDF2-HMAC-SHA256 có iterations riêng ở mỗi record.
- Nhóm D: scrypt có salt và `N/r/p` trong metadata.

Nhóm vận hành muốn tạo hash mới **chỉ bằng Argon2id** nhưng vẫn cho người dùng cũ đăng nhập và nâng cấp dần.

**Câu hỏi 1.** Tại sao không thể gọi Argon2id verify cho cả bốn nhóm?

**Gợi ý:** Mỗi nhóm có thuật toán, salt, format và work factor khác nhau. Phải định danh scheme từ record và gọi verifier đúng; chỉ tạo Argon2id hash mới từ mật khẩu hợp lệ.

**Câu hỏi 2.** Một request login có `algorithm="pbkdf2"` nhưng DB record là bcrypt. Nên dùng thuật toán nào?

**Gợi ý:** Bỏ qua/không tin tham số algorithm của client, chỉ xác minh bằng scheme đã được server nhận diện và cho phép từ record. Nếu metadata xung đột, fail closed.

**Câu hỏi 3.** Một record Argon2id được sửa thành `m=999999999`. Thư viện có thể hiểu cú pháp; server có nên gọi verify không?

**Gợi ý:** Không. Cần chặn theo resource cap trước KDF để tránh cấp phát bộ nhớ quá mức.

**Câu hỏi 4.** Người dùng nhập một mật khẩu bcrypt legacy 90 byte và verify thành công bằng thư viện từng cắt suffix. Có nên rehash nguyên cả 90 byte ngay?

**Gợi ý:** Không mặc nhiên. Nếu chỉ 72 byte đầu đã được kiểm tra, suffix chưa được chứng minh. Cần quy trình đặt mật khẩu mới/step-up phù hợp.

**Câu hỏi 5.** Vì sao cần CAS khi rehash sau đăng nhập?

**Gợi ý:** Để không ghi đè một lần đổi/reset mật khẩu đã hoàn tất ở request khác và không cấp phiên dựa trên bản ghi credential quá cũ.

**Câu hỏi 6.** Nếu hệ thống có PBKDF2 hash cũ 100.000 vòng, có thể sửa cột iterations thành 600.000 và tiếp tục verify không?

**Gợi ý:** Không. Hash đã được tính theo tham số cũ. Sau verify đúng, phải tạo verifier mới với salt mới và tham số/thuật toán hiện hành.

**Câu hỏi 7.** Nếu hash password lưu ở DB bị lộ, rate limit 5 lần/phút của API có ngăn kẻ tấn công đoán offline không?

**Gợi ý:** Không. Đối phương có thể chạy KDF trên hạ tầng riêng. Password hash phải có salt và chi phí phù hợp; rate limit giúp bảo vệ đường online.

## 20. Câu hỏi tự kiểm tra

**1. Tên thuật toán để verify lấy từ đâu?**  
Từ định dạng và metadata password verifier đã được server phân loại/validate theo allowlist, không từ lựa chọn tự do trong request.

**2. Vì sao hash mới và hash cũ có thể dùng thuật toán khác nhau?**  
Do chính sách mật mã và work factor thay đổi theo thời gian. Hệ thống có thể chấp nhận legacy verify nhưng chỉ tạo hash mới bằng thuật toán hiện hành.

**3. Salt Argon2id có cần nằm ở một cột bí mật riêng không?**  
Không. Salt là giá trị công khai, thường nằm trong encoded PHC string. Không cần giữ kín nhưng phải bảo toàn nguyên vẹn.

**4. Đối với PBKDF2, có thể bỏ qua iterations đã lưu và dùng mặc định mới không?**  
Không. Cần đúng PRF, salt, iterations và dkLen đã dùng khi tạo verifier cũ.

**5. Với scrypt, vì sao phải validate `N/r/p` trước verify?**  
Vì các tham số quyết định CPU và bộ nhớ. Giá trị quá lớn gây DoS hoặc lỗi thư viện.

**6. Tại sao không tự chuyển `$2y$` thành `$2b$` để mọi thư viện bcrypt chấp nhận?**  
Prefix phản ánh các biến thể/tương thích lịch sử; thay chuỗi không chứng minh hành vi tương đương. Cần adapter legacy đã kiểm thử.

**7. Khi nào nên rehash?**  
Sau khi verify đúng và theo chính sách đủ điều kiện, tạo hash mới từ mật khẩu vừa xác minh với salt mới, rồi cập nhật có điều kiện.

**8. Nếu pepper cần thiết không truy cập được, có thể verify bỏ pepper không?**  
Không. Phải fail closed; lỗi kho bí mật không được tạo đường hạ cấp.

**9. Vì sao `compare_digest` không thay thế Argon2id/bcrypt?**  
Nó chỉ so sánh các byte/digest; password KDF mới làm một lần thử ứng viên tốn CPU/bộ nhớ và bảo vệ trước offline guessing.

**10. Password verify thành công đã đủ cấp session chưa?**  
Chưa chắc. Cần MFA, kiểm tra trạng thái/rủi ro và bảo đảm credential version chưa bị thay đổi bởi luồng đồng thời.

## Ghi nhớ cốt lõi

**Xác minh theo algorithm là quyết định có kiểm soát dựa trên password verifier được lưu**: nhận diện đúng scheme/version, kiểm tra format và resource bounds, rồi giao cho thư viện tương ứng xác minh mật khẩu. Argon2id là lựa chọn hiện hành phổ biến; bcrypt, scrypt và PBKDF2 có thể được hỗ trợ để verify legacy với salt, work factor và encoding lịch sử. **Không tin algorithm từ client, không fallback sang hash nhanh, không bỏ pepper khi lỗi và không thay tham số trong hash để “nâng cấp”.** Khi người dùng xác thực đầy đủ, có thể rehash sang Argon2id bằng mật khẩu vừa xác minh, salt mới và cập nhật DB có điều kiện. Bao quanh toàn bộ quy trình bằng rate limit, MFA, kiểm soát CPU/RAM, chống enumeration và quản lý phiên an toàn.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — so sánh KDF, salt, work factor, pepper và migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — đăng nhập, MFA, phản hồi lỗi, chống brute force và enumeration.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id, tham số và định dạng hash.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt, các tham số N/r/p và đặc tính tài nguyên.
- [RFC 8018 — PKCS #5 Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2 và các tham số dẫn xuất khóa.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/) — API `PasswordHasher.verify` và `check_needs_rehash`.
- [Python bcrypt package](https://pypi.org/project/bcrypt/) — API `checkpw`, prefix và hành vi đầu vào của các phiên bản.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — `scrypt` và `pbkdf2_hmac`.
- [Python hmac documentation](https://docs.python.org/3/library/hmac.html#hmac.compare_digest) — so sánh derived key có kiểm soát timing.
