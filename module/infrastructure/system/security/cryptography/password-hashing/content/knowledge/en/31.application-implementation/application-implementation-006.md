# Không tự viết crypto: dùng đúng thư viện và thiết kế an toàn quanh password hashing

**Chương:** Cài đặt ứng dụng  
**Chủ đề:** Không tự viết crypto  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa thực tế của nguyên tắc **không tự viết crypto** và phân biệt việc tự cài thuật toán, tự tạo giao thức với việc **tích hợp API thư viện được kiểm chứng**.
2. Chọn đúng primitive cho **password storage**: Argon2id, scrypt, bcrypt hoặc PBKDF2-HMAC theo bối cảnh; không đánh đồng password hashing với SHA-256 một vòng hoặc mã hóa hai chiều.
3. Tạo và xác minh password verifier với **salt riêng**, metadata/version và work factor; sử dụng **hàm hash/verify** của thư viện thay vì tự xây hàm so sánh.
4. Nhận diện các sai sót khi tự ghép crypto: RNG yếu, salt cố định, fallback thuật toán yếu, tự xây PHC parser, nonce/key reuse, bỏ kiểm tra lỗi và timing leaks.
5. Thiết kế lớp **password service adapter** có allowlist, phiên bản format, kiểm soát chi phí và khả năng migration an toàn.
6. Tích hợp **pepper/secret manager**, rate limiting, MFA, chống user enumeration, quản lý phiên và kiểm soát tài nguyên KDF.
7. Lập kế hoạch review, kiểm thử, fuzz, kiểm tra dependency và ứng phó khi thư viện phát hiện lỗ hổng.

## 1. “Không tự viết crypto” thực sự có nghĩa gì?

Câu “Don't roll your own crypto” không có nghĩa ứng dụng không được dùng mật mã. Nó có nghĩa:

**Đừng tự phát minh hoặc tự triển khai thuật toán/giao thức mật mã nếu có API đáng tin cậy, được bảo trì và phù hợp với yêu cầu.**

Với hệ thống đăng nhập, hai lớp trách nhiệm cần tách rõ:

| Lớp | Nên giao cho thư viện/provider | Ứng dụng vẫn phải thiết kế |
| --- | --- | --- |
| Password KDF | Triển khai Argon2id, scrypt, bcrypt hoặc PBKDF2-HMAC | Chọn scheme, tham số, benchmark, lưu metadata |
| Salt | Bộ sinh số ngẫu nhiên mật mã qua API hệ điều hành/thư viện | Đảm bảo tạo salt mới mỗi lần hash, không dùng giá trị cố định |
| Hash/verify | API hash và verify đã kiểm chứng | Định tuyến verifier theo record, xác định lỗi và quyền đăng nhập |
| Constant-time primitive | API so sánh MAC/digest hoặc verify của thư viện | Giảm timing leaks ở luồng DB, KDF, user enumeration |
| Token random | API CSPRNG hoặc thư viện authentication phù hợp | TTL, purpose, dùng một lần, quản lý phiên và thu hồi |
| Key management | Secret manager/KMS/HSM khi phù hợp | Quyền truy cập, rotation, audit, xử lý outage |
| Authentication policy | Framework/provider có kiểm thử | MFA, rate limit, recovery, step-up, session revocation |

Một ứng dụng vẫn cần **mã tích hợp và nghiệp vụ**. Vấn đề không nằm ở chỗ có vài dòng code gọi thư viện; vấn đề là những dòng code đó có **thay thế việc thư viện đã giải quyết** bằng cơ chế tự chế, hoặc làm hỏng tính chất bảo mật của primitive hay không.

### Những việc nên làm

- Gọi API cấp cao của một thư viện password hashing uy tín.
- Dùng cơ chế salt tự sinh của thư viện thay vì tự viết bộ sinh ngẫu nhiên.
- Lưu encoded verifier do thư viện tạo với scheme/version/parameters.
- Gọi verify đúng theo stored record, chấp nhận legacy scheme trong một allowlist rõ.
- Cập nhật work factor khi chính sách thay đổi bằng rehash **sau verify thành công**.
- Giới hạn chi phí tài nguyên, số KDF đồng thời và số lần thử đăng nhập.

### Những việc nên tránh

- Viết lại Argon2id hoặc bcrypt từ đặc tả bằng ngôn ngữ ứng dụng.
- Hash mật khẩu bằng một vòng SHA-256 rồi coi là password storage an toàn.
- Tự nối password với secret “pepper” hoặc salt theo một công thức không được review.
- Dùng Math.random, random thông thường hay timestamp để tạo salt/token.
- Tự so sánh password hash bằng thuật toán duyệt byte có early exit.
- Tự suy đoán thuật toán bằng nhiều vòng thử fallback không có metadata.
- Tự tạo “crypto layer” chỉ vì API thư viện trông phức tạp.

## 2. Vì sao tự viết thuật toán dễ sai dù có đặc tả?

Crypto không chỉ là áp dụng đúng một vài phương trình toán học.

Một implementation an toàn thường phải xử lý **định dạng đầu vào, số học, bộ nhớ, side channel, lỗi, tham số, kiểm thử liên nền tảng và các biến thể lịch sử**. Chỉ sai một chi tiết cũng có thể làm hỏng hệ thống.

| Nhóm lỗi | Ví dụ có thể xảy ra |
| --- | --- |
| **Thuật toán** | Nhầm thứ tự bước hoặc constants của KDF |
| **Số học** | Overflow, ép kiểu signed/unsigned hoặc nhầm đơn vị KiB/byte |
| **RNG** | Salt/token được sinh từ PRNG không dành cho bảo mật |
| **Encoding** | Hash UTF-8 ở đăng ký, hash UTF-16 hoặc NFKC ở đăng nhập |
| **Định dạng** | Parse sai version, cost, salt hoặc prefix bcrypt |
| **Side channel** | So sánh digest trả sai ngay tại byte khác đầu tiên |
| **Resource exhaustion** | Chấp nhận Argon2id memory cost cực lớn từ DB record hỏng |
| **Tương thích** | Vô tình chấp nhận bcrypt variant không được kiểm thử |
| **Lỗi vận hành** | Bắt mọi exception rồi trả “đăng nhập thành công” hoặc fallback sang MD5 |
| **Chuỗi cung ứng** | Dùng package giả mạo tên gần giống thư viện thật |

Một implementation có thể **cho kết quả đúng trên vài test vectors** nhưng vẫn chứa timing leak, UB, leak secret ở log, lỗi với Unicode hoặc thiếu bảo vệ khi chạy song song.

Do đó, chỉ đọc một RFC rồi tự dịch nó thành code không đủ để khẳng định library tương đương với implementation đã được review, fuzz, benchmark và bảo trì lâu dài.

## 3. Chọn đúng primitive: password hashing không phải mã hóa

Đối với password storage, mục tiêu không phải giấu một plaintext để sau này server giải mã. Mục tiêu là lưu một **password verifier một chiều** để kiểm tra ứng viên, với chi phí thử đoán cao.

~~~text
Đúng:
  password candidate + salt + KDF parameters
            ↓
    Argon2id / scrypt / bcrypt / PBKDF2
            ↓
       stored verifier

Đăng nhập:
  password mới nhập
            ↓
  library.verify(stored_verifier, candidate)
            ↓
        đúng hoặc sai

Không có bước: decrypt(stored_verifier) → password gốc
~~~

### So sánh các lựa chọn

| Phương án | Có nên dùng lưu mật khẩu? | Đặc tính và lưu ý |
| --- | --- | --- |
| **Argon2id** | Thường ưu tiên cho hệ thống mới | Memory-hard; tham số memory/time/parallelism |
| **scrypt** | Có thể dùng khi phù hợp | Memory-hard; tham số N/r/p, cần hạn mức RAM |
| **bcrypt** | Phù hợp tương thích/legacy khi có chính sách | Cost theo lũy thừa; nhiều triển khai có giới hạn 72 byte đầu vào |
| **PBKDF2-HMAC** | Phù hợp một số ràng buộc nền tảng/tuân thủ | CPU-hard theo iterations; không memory-hard như Argon2id/scrypt |
| **SHA-256/SHA-512 một vòng** | **Không** | Quá nhanh khi thử password trong tấn công ngoại tuyến |
| **HMAC-SHA256 trực tiếp** | Không thay password KDF | HMAC phục vụ xác thực thông điệp, không tự tạo chi phí dò mật khẩu đủ cao |
| **AES encrypt(password)** | **Không dùng làm password verifier thông thường** | Mã hóa hai chiều đòi quản lý khóa giải mã và không thay thế KDF |
| **MD5/SHA-1 một vòng** | **Không** | Không thích hợp cho password storage |

**Điểm quan trọng:** có chức năng gọi là “hash” không đồng nghĩa nó là **password hashing function**.

Hash nhanh như SHA-256 là công cụ rất hữu ích cho checksum, fingerprint và nhiều giao thức khác. Nhưng khi mật khẩu do con người chọn có entropy thấp, một attacker có DB dump có thể thử lượng lớn ứng viên **offline**. Password KDF cố ý tiêu tốn CPU/RAM để tăng chi phí mỗi lần đoán.

### Không dùng một KDF đúng với tham số tùy tiện

Cùng thuật toán có thể có mức phòng vệ khác nhau do work factor:

- Argon2id: memory cost, time cost, parallelism.
- scrypt: N, r, p.
- bcrypt: cost.
- PBKDF2-HMAC: PRF và số iterations.

Tham số phải được **benchmark theo môi trường triển khai, ngân sách RAM/CPU và mục tiêu an ninh**. Đừng sao chép một con số không xác định tuổi đời hoặc hardware mà không kiểm thử. Metadata tham số phải đi cùng verifier để verify hash cũ bằng đúng giá trị đã dùng lúc tạo.

## 4. Không tự phát minh format password hash

Nhiều thư viện dùng định dạng có cấu trúc chứa tên thuật toán, version, salt và tham số. Ví dụ PHC string của Argon2id:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

Ví dụ bcrypt:

~~~text
$2b$12$<encoded-salt-and-hash>
~~~

Các chuỗi trên chỉ minh họa cú pháp; phần trong dấu ngoặc là placeholder, không phải verifier thực.

**Không nên tự ghép các trường bằng ký tự phân cách rồi mặc định parser của thư viện sẽ hiểu.** Nếu thư viện hỗ trợ encoded hash, hãy để thư viện **tạo và verify định dạng đó**.

### Khi ứng dụng có metadata riêng

Một record thực tế có thể gồm:

~~~text
account_id         : stable ID
password_scheme    : argon2id
encoded_verifier   : $argon2id$...
input_profile      : utf8-nfc-v1
credential_version : 17
pepper_id          : nếu có, chỉ là ID phiên bản khóa
~~~

Có hai nguồn thông tin phải nhất quán:

- Metadata do ứng dụng lưu để quyết định scheme và version.
- Scheme/version/parameters nằm trong encoded verifier.

Nếu cột password_scheme ghi **argon2id** nhưng chuỗi verifier là **bcrypt**, phải coi là **record mâu thuẫn**, không tự thử cả hai cho đến khi có kết quả đúng.

**Parser chấp nhận cú pháp không chứng minh record có nguồn gốc hợp pháp.** Nếu attacker có quyền sửa DB, họ có thể ghi một hash đúng format cho mật khẩu do họ biết. Cần phân quyền ghi, integrity controls và audit, không chỉ regex định dạng.

## 5. API cấp cao quan trọng hơn API mật mã nguyên thủy

Một thư viện tốt có thể cung cấp nhiều cấp độ API:

~~~text
Thấp:
  chọn primitive, sinh salt, encode, tính derived key,
  tự lưu metadata, tự compare, tự quản lý version

Cao:
  PasswordHasher.hash(password)
  PasswordHasher.verify(encoded_hash, candidate)
  PasswordHasher.check_needs_rehash(encoded_hash)
~~~

**Ưu tiên API cấp cao nếu nó đáp ứng yêu cầu.** API thấp có thể phù hợp trong adapter được review hoặc khi phải tương thích PBKDF2/scrypt record cũ, nhưng tăng trách nhiệm của đội triển khai.

### Hash, verify và rehash là ba thao tác khác nhau

- **hash:** tạo một verifier mới từ password và salt mới.
- **verify:** lấy password ứng viên và stored verifier, trả kết quả khớp hay không.
- **check needs rehash:** cho biết verifier đang có tham số/format cũ hơn chính sách tạo mới.

Sai lầm thường gặp:

~~~text
registration:
  hash(password) → có salt ngẫu nhiên

login:
  hash(candidate) → có salt ngẫu nhiên mới
  so sánh hai encoded hashes bằng ==

=> Thất bại ngay cả khi candidate đúng vì salt mới khác.
~~~

Hãy dùng **verify** với salt và tham số đã lưu, không gọi hash mới để tự so sánh hai encoded strings.

## 6. Ví dụ Python: Argon2id qua thư viện đáng tin cậy

Ví dụ minh họa dùng **argon2-cffi**. Nội dung giả định package được cài từ nguồn tin cậy, phiên bản tương thích đã được review; không yêu cầu tự cài Argon2.

~~~python
# Cài package từ registry chính thức, theo dependency pin và
# quy trình kiểm soát dependency của dự án.
# python -m pip install argon2-cffi

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Các tham số này chỉ để minh họa.
# Production phải benchmark và theo chính sách tổ chức.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, ~64 MiB
    time_cost=3,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def hash_new_password(password: str) -> str:
    # Áp dụng Unicode input profile và password policy riêng.
    # Không trim/lowercase ngầm password.
    return hasher.hash(password)

def verify_existing_password(encoded_hash: str, candidate: str) -> bool:
    # Production: xác minh scheme/version, cost bounds, record size
    # bằng lớp format validation được review TRƯỚC khi gọi KDF.
    try:
        return hasher.verify(encoded_hash, candidate)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        # Hash hỏng/hạ tầng lỗi KHÁC với nhập sai password.
        raise RuntimeError("Invalid password verifier") from exc

def needs_password_upgrade(encoded_hash: str) -> bool:
    # Chỉ gọi sau khi format đã được xác định/validate.
    return hasher.check_needs_rehash(encoded_hash)

# Chỉ dùng password GIẢ trong test.
stored = hash_new_password("test-only-strong-passphrase")
assert verify_existing_password(
    stored, "test-only-strong-passphrase"
)
assert not verify_existing_password(stored, "wrong-input")
assert not needs_password_upgrade(stored)
~~~

### Điều API đã làm thay chúng ta

- Tính Argon2id theo implementation của thư viện.
- Sinh salt cho lần tạo hash mới.
- Encode version, salt, tham số và digest vào PHC string.
- Verify candidate theo metadata của encoded hash.
- Cung cấp cách kiểm tra verifier có cần nâng cấp work factor không.

### Điều API không làm thay chúng ta

- Kiểm tra phiên/MFA hoặc quyết định cấp session.
- Rate limit và chống credential stuffing.
- Validate cost/độ dài của record hỏng trước khi sử dụng tài nguyên đắt.
- Bảo vệ pepper, database, secrets trong RAM, logs và dump.
- Chọn input profile Unicode thống nhất giữa signup/login/reset.
- Xử lý chạy song song với đổi mật khẩu.
- Kiểm tra phần phụ thuộc có nguồn gốc phù hợp hoặc đã có lỗ hổng công bố.

**Chú ý quan trọng:** một số API verify có thể nhận các Argon2 variant khác nhau dù object được cấu hình Type.ID cho hash mới. Ứng dụng cần **allowlist scheme/version** riêng nếu chính sách chỉ chấp nhận Argon2id hoặc một số legacy variant có kiểm soát. Việc khởi tạo Type.ID không tự động chứng minh mọi record được verify đều là Argon2id.

## 7. Vì sao không tự viết parser PHC và cost validator?

Encoded verifier có thể bị hỏng do migration, bug hoặc dữ liệu bị chỉnh sửa trái phép. Nếu tiếp tục chạy Argon2id với memory cost cực lớn, ứng dụng có thể bị **CPU/RAM DoS**.

Tuy nhiên, câu trả lời **không phải tự viết một parser PHC khổng lồ bằng vài regex rồi coi là đã audit**.

Thứ tự ưu tiên:

1. Dùng chức năng **kiểm tra định dạng/metadata** của thư viện hoặc framework đã được review.
2. Ràng buộc format và scheme ở **schema DB, adapter và allowlist**.
3. Thiết lập **resource bounds** cho work factor trước KDF.
4. Giới hạn tổng số **KDF đồng thời** bằng semaphore/pool và queue hữu hạn.
5. Nếu bắt buộc parse vì yêu cầu kiểm soát cost, viết **adapter tối thiểu, được kiểm thử/fuzz**, dựa trên đặc tả format và thư viện chính thống, không tự xây lại primitive.
6. Fail closed nếu metadata mâu thuẫn hoặc cost vượt giới hạn, không bỏ qua rồi verify thử.

Ví dụ nguy cơ:

~~~text
Record thật:
  $argon2id$v=19$m=65536,t=3,p=1$...

Record bất thường:
  $argon2id$v=19$m=999999999,t=999,p=1$...

Ngay cả một request đã qua account rate limit
cũng có thể gây yêu cầu RAM/CPU quá lớn.
~~~

Giới hạn cost cho **legacy verify** và policy tạo **hash mới** không nhất thiết giống nhau. Ví dụ account cũ có tham số thấp hơn hiện tại có thể vẫn cần verify rồi upgrade; nhưng tham số vượt ngưỡng tài nguyên phải được chặn hoặc xử lý qua recovery/đường nâng cấp riêng.

Không tự “sửa” record bằng cách hạ m/t/p ngay trong chuỗi encoded hash; thay tham số mà không tính lại verifier sẽ làm kết quả không còn hợp lệ.

## 8. Salt và CSPRNG: không tự tạo ngẫu nhiên

Salt là dữ liệu ngẫu nhiên **riêng cho từng lần tạo password verifier**. Salt thường được lưu cùng encoded hash và không cần bí mật. Nó hạn chế rainbow tables và làm hash cùng password có thể khác nhau giữa các account/lần đổi.

Các lỗi phổ biến:

- Dùng email, username, timestamp làm salt.
- Tái sử dụng một salt cho mọi account.
- Dùng pseudo-random generator không dành cho bảo mật.
- Dùng cùng password + cùng salt + cùng work factor và mong kết quả khác.
- Sinh salt ở client rồi tin hoàn toàn giá trị do client tự gửi.
- Xóa trường salt vì “salt phải giấu như pepper”.

Đúng hơn:

~~~text
new password hash:
  library.hash(password)
       ├─ thư viện lấy salt từ CSPRNG
       ├─ chạy password KDF với cost theo policy
       └─ trả encoded verifier gồm scheme, params, salt và hash
~~~

Nếu một thư viện chỉ cho API cấp thấp yêu cầu salt do ứng dụng cung cấp, hãy lấy từ **CSPRNG của nền tảng hoặc secrets module**, không tự xây RNG.

### Salt khác pepper

**Salt:** công khai, riêng từng verifier, sinh ngẫu nhiên.

**Pepper:** bí mật được quản lý ngoài database, dùng trong một sơ đồ cụ thể để tạo thêm lớp bảo vệ khi DB bị lộ. Pepper yêu cầu quản lý key version, rotation, quyền truy cập và xử lý outage.

Không nên “thêm pepper” bằng phép nối tùy tiện:

~~~text
custom_hash = SHA256(password + "secret-pepper" + salt)
~~~

Đây vẫn là hash nhanh một vòng, dễ lỗi encoding/delimiter, và không tương đương password KDF. Nếu tổ chức cần pepper, hãy chọn **sơ đồ được review và version hóa**, dựa trên HMAC hoặc primitive phù hợp, đồng thời bảo đảm khớp chính xác với verifier khi login.

## 9. Khi nào phải dùng primitive cấp thấp?

Một số trường hợp thực tế buộc ứng dụng dùng **scrypt** hoặc **PBKDF2-HMAC** qua API dẫn xuất khóa mà không có wrapper password hash cấp cao. Điều đó không có nghĩa phải tự triển khai thuật toán.

Ví dụ, Python có API tiêu chuẩn:

~~~python
import hashlib
import hmac
import secrets

# Fixture giả cho PBKDF2-HMAC-SHA256,
# minh họa cách gọi primitive có sẵn.
candidate = b"test-only-passphrase"
salt = secrets.token_bytes(16)
iterations = 600_000  # Ví dụ; production cần chính sách benchmark.
dklen = 32

derived = hashlib.pbkdf2_hmac(
    "sha256", candidate, salt, iterations, dklen=dklen
)

# Ở đường verify thật, expected phải được lấy từ DB record
# đã có scheme/PRF/iterations/salt/dkLen được validate.
expected = derived  # Chỉ dùng minh họa API, KHÔNG phải verify thực.
assert hmac.compare_digest(derived, expected)
~~~

Nếu thực sự lưu verifier PBKDF2, ứng dụng phải có format riêng được **định nghĩa và version hóa**, hoặc sử dụng framework đã có format tiêu chuẩn. Nó phải lưu PRF (ví dụ HMAC-SHA256), iterations, salt và derived key; verify lại theo đúng giá trị đã lưu.

**Không thay PBKDF2-HMAC-SHA1 thành PBKDF2-HMAC-SHA256 mà chỉ sửa tên scheme trong DB.** PRF đã thay đổi, verifier phải được tạo lại từ password ứng viên đã xác minh.

Với scrypt, cũng cần giữ chính xác N/r/p, salt và dkLen; có thể dùng hashlib.scrypt hoặc thư viện đáng tin, kèm giới hạn RAM. Không tự viết vòng lặp ROMix hay tối ưu primitive cho tốc độ nếu không có review mật mã chuyên sâu.

## 10. Đừng nhầm “dùng thư viện” với “cấu hình an toàn”

Hai hệ thống cùng gọi Argon2id có thể có chất lượng bảo mật rất khác nhau.

~~~text
Ứng dụng A:
  password → Argon2id, salt riêng,
  m/t/p được benchmark, format rõ,
  account rate limit + MFA + rehash an toàn

Ứng dụng B:
  password → Argon2id, nhưng:
  dùng salt cố định,
  tự cho client chọn cost,
  không validate record,
  bỏ MFA khi có lỗi provider,
  log request body và cấp session trước verify

=> Ứng dụng B vẫn không an toàn dù thuật toán lõi đúng.
~~~

Cần **kiểm tra hợp đồng API**:

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Thư viện hash có tự sinh salt không? | Tránh salt cố định/lặp |
| Hash output có lưu scheme, version và cost không? | Verify/migration đúng theo record |
| Verify có nhận toàn bộ encoded verifier không? | Tránh tự parse/so sánh sai |
| Check-needs-rehash so với policy nào? | Biết khi nào nâng cấp |
| Tham số memory/time/iterations có đơn vị gì? | Tránh nhầm KiB với byte, cost với số vòng |
| Thư viện có xử lý lỗi mismatch riêng không? | Không che lỗi DB/hạ tầng thành sai mật khẩu |
| Có giới hạn input/cost và concurrency không? | Giảm KDF DoS |
| Có hỗ trợ Unicode/UTF-8/bytes như kỳ vọng không? | Ngăn khác biệt login/signup |
| Có hoạt động trên hệ điều hành/CPU mục tiêu không? | Khả dụng và kiểm thử đa môi trường |
| Package/provider được duy trì và có advisory không? | Giảm supply-chain risk |

API có tên dễ dùng **không đủ**. Phải đọc tài liệu version đang dùng, hiểu định dạng output và kiểm thử hành vi thay vì suy đoán.

## 11. Tách password service khỏi handler HTTP

Một kiến trúc tốt đặt chính sách password hashing vào một adapter tập trung:

~~~mermaid
flowchart TD
    A["HTTP / login / signup / reset / change"] --> B["Account policy + rate limits"]
    B --> C["Password service adapter"]
    C --> D{"Operation"}
    D -->|Create| E["Hash bằng KDF hiện hành + salt mới"]
    D -->|Verify| F["Scheme/version allowlist + format/cost bounds"]
    F --> G["Library verify theo record"]
    G --> H{"Khớp?"}
    H -->|Không| I["Authentication rejected"]
    H -->|Có| J["MFA / risk / session"]
    J --> K{"Cần rehash?"}
    K -->|Có| L["Tạo verifier mới + CAS DB"]
    K -->|Không| M["Giữ record hiện tại"]
~~~

Adapter thường có các thao tác khái niệm:

~~~text
PasswordService.hash_new(password, input_profile) -> CredentialRecord

PasswordService.verify(
    candidate_password,
    stored_credential
) -> PasswordVerificationResult

PasswordService.needs_upgrade(stored_credential) -> bool

PasswordService.rehash_after_verified_password(
    candidate_password, observed_credential
) -> new_credential
~~~

**Kết quả verify** nên phân biệt:

- Mật khẩu không khớp.
- Record hỏng/scheme bị cấm.
- Backend thư viện hoặc KMS/pepper lỗi.
- Tham số KDF vượt ngân sách.
- Mật khẩu đúng và có thể nâng cấp.

HTTP layer có thể trả phản hồi chung để chống account enumeration, nhưng **nội bộ phải ghi nhận loại lỗi chính xác** mà không log secrets.

### Tránh “crypto helper” dùng chung mọi mục đích

Một hàm tên chung như **hash(anything)** có thể bị dùng nhầm cho password, reset token, API token hoặc checksum file. Những mục đích này có **yêu cầu entropy, tốc độ và single-use khác nhau**.

Ví dụ:

- Password người dùng: password KDF cost cao.
- Recovery token ngẫu nhiên 128–256 bit: digest/HMAC có thể phù hợp, cộng TTL/purpose/atomic consume.
- Session token: CSPRNG hoặc framework đáng tin, rotation và revocation.
- Data encryption: AEAD mode với key/nonce management, hoàn toàn khác password hashing.

**Không dùng một hàm tiện ích tự chế cho tất cả chỉ vì chúng đều tạo ra chuỗi hex.**

## 12. Không tự so sánh digest hoặc password theo cách rò timing

Một implementation tự viết có thể làm:

~~~python
# SAI: ví dụ minh họa so sánh có early exit.
def insecure_equals(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    for i in range(len(a)):
        if a[i] != b[i]:
            return False
    return True
~~~

Thời gian có thể phụ thuộc vị trí byte khác đầu tiên. Với MAC, token hoặc derived key, điều đó có thể tạo **timing side channel** trong điều kiện phù hợp.

Ưu tiên:

~~~python
import hmac

matched = hmac.compare_digest(actual_digest, stored_digest)
~~~

Đối với Argon2id/bcrypt, hãy gọi **hàm verify của thư viện**. Không tự tính digest rồi dùng phép so sánh thông thường nếu API chính thống đã giải quyết.

**Điểm giới hạn:** compare_digest chỉ giảm rò rỉ liên quan tới nội dung của **bước so sánh đó**; nó không biến cả login endpoint thành constant-time. DB lookup, nhánh không có tài khoản, chi phí KDF, MFA và giới hạn thử vẫn có thể làm độ trễ khác nhau.

Đừng tự viết một hàm “constant-time” rồi tuyên bố an toàn khi chưa đánh giá compiler, runtime, JIT, caching và đường exception.

## 13. Unicode, độ dài và legacy bcrypt cũng là rủi ro tích hợp

KDF chỉ xử lý các byte ứng dụng đưa vào. Vì vậy **input profile** là một phần của password scheme.

Ví dụ hai cách biểu diễn chữ é:

~~~text
"é"              → U+00E9           → UTF-8 C3 A9
"e" + U+0301      → U+0065 U+0301    → UTF-8 65 CC 81

Nếu chọn NFC nhất quán:
  hai dạng canonical-equivalent có thể tạo cùng byte.
Nếu legacy từng dùng raw UTF-8:
  verify theo đúng profile cũ của record.
~~~

Không tự **trim, lowercase, casefold, loại dấu hoặc đổi NFKC** trong một handler mà handler khác không làm. Cần profile có version, ví dụ **utf8-nfc-v1** hoặc **utf8-raw-v0**, gắn với verifier hoặc hợp đồng được biết.

### Bcrypt 72-byte legacy

Nhiều triển khai bcrypt lịch sử chỉ sử dụng **72 byte đầu tiên** của mật khẩu, không phải 72 ký tự. Một passphrase Unicode có thể vượt 72 byte nhanh hơn người dùng nghĩ.

Nếu một thư viện legacy cắt password khi verify, một ứng viên có cùng prefix 72 byte nhưng khác suffix có thể được chấp nhận. **Không tự động rehash nguyên ứng viên dài thành Argon2id như thể suffix đã được chứng minh.** Cần chính sách xử lý legacy, step-up/đặt mật khẩu mới khi cần.

Đừng dùng việc tự tiền băm SHA-256 rồi truyền kết quả hex vào bcrypt như một “fix” không có versioning và review. Với hệ thống mới có lựa chọn, Argon2id hoặc scrypt thường phù hợp hơn cho passphrase dài.

## 14. Nâng cấp hash không được làm mất tính nguyên tử

Một hệ thống triển khai thực tế có thể có nhiều loại verifier:

~~~text
Tài khoản mới  -> Argon2id hiện hành
Tài khoản cũ   -> bcrypt legacy
Tài khoản nhập -> scrypt legacy
Nhóm yêu cầu  -> PBKDF2-HMAC theo ràng buộc hợp lệ
~~~

**Không cần tự triển khai tất cả thuật toán trong một crypto helper.** Hãy dùng từng thư viện/provider được chấp nhận, định tuyến theo **scheme/version đã lưu**, rồi tạo hash mới theo chính sách khi có mật khẩu đúng.

### Verify trước, rehash sau

~~~text
1. Đọc record và credential_version.
2. Validate scheme, format, cost.
3. Gọi verifier đúng với thuật toán và Unicode profile cũ.
4. Nếu sai: từ chối chung, không rehash.
5. Nếu đúng: hoàn tất các kiểm tra xác thực theo chính sách.
6. Nếu cần upgrade: tạo verifier mới với salt mới.
7. Cập nhật có điều kiện (CAS) theo version và record đã đọc.
8. Nếu version thay đổi: không ghi đè.
9. Cấp session khi credential/account state hiện hành cho phép.
~~~

### Tại sao không UPDATE mù?

Giả sử request A đang verify bcrypt cũ, request B vừa đổi mật khẩu thành công sang Argon2id mới. A sau đó hoàn tất và ghi đè hash của mật khẩu cũ. Bị thiếu CAS, hệ thống **đảo ngược lần đổi mật khẩu mới**.

Một phép cập nhật có điều kiện minh họa:

~~~sql
UPDATE account_credentials
SET password_verifier = :new_hash,
    password_scheme = 'argon2id',
    input_profile = :new_profile,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND password_verifier = :observed_hash;
~~~

Nếu số dòng cập nhật là 0, không ép ghi lại. Phải phân biệt việc nâng cấp password verifier với **đổi mật khẩu thực sự**, để không gửi nhầm thông báo “Mật khẩu đã đổi” khi chỉ rehash cùng một bí mật.

## 15. Pepper và key management không thể giải quyết bằng nối String

Nếu dùng pepper, đó là bí mật của hệ thống, không phải salt công khai. Không hardcode pepper trong source, file cấu hình được commit, biến log hoặc chung DB với password hash.

Các nguyên tắc:

1. Lưu pepper/key ngoài database trong **secret manager, KMS hoặc HSM** theo yêu cầu.
2. Chỉ service cần dùng mới được truy cập, theo least privilege.
3. Version hóa **pepper_id** và scheme cụ thể; không để client tự chọn ID/key tùy ý.
4. Định nghĩa cách prehash/posthash đã được review, ví dụ dùng HMAC trong một scheme rõ, tránh tự nối byte tùy tiện.
5. Nếu KMS không khả dụng, **fail closed**; không verify bỏ pepper để người dùng “đỡ bị kẹt”.
6. Ghi audit truy cập khóa, kế hoạch rotation và phản ứng sự cố lộ key.
7. Giới hạn lifetime và bản sao secret trong RAM; không log pepper hoặc password candidate.
8. Đánh giá dependency vào KMS latency/quota, tránh tăng nguy cơ DoS từ hàng loạt login.

Salt và pepper giải quyết những nhu cầu khác nhau. **Pepper không thay thế salt**, và việc có pepper cũng không cho phép giảm KDF xuống SHA-256 một vòng.

### Đừng tự tạo encryption protocol cho password

Việc dùng AES-GCM/ChaCha20-Poly1305 đúng chuẩn để mã hóa dữ liệu **khác** hoàn toàn với password hashing. Mật khẩu người dùng không cần được server giải mã để xác minh, nên không cần lưu bằng encryption hai chiều.

Nếu ứng dụng có một trường hợp khác bắt buộc phải mã hóa dữ liệu, hãy dùng AEAD API và key/nonce management được review, nhưng **đừng đưa logic đó vào password verifier**.

## 16. Rate limiting và KDF resource bounds là phần bắt buộc của giải pháp

Dù gọi một thư viện Argon2id rất tốt, ứng dụng vẫn có thể bị **denial of service** nếu cho phép chạy hàng trăm KDF đồng thời.

Ví dụ một Argon2id verify dùng khoảng **64 MiB** bộ nhớ làm việc. Nếu 40 phép cùng chạy:

~~~text
40 × 64 MiB ≈ 2,5 GiB
(chưa tính Python/JVM, request buffers, DB và overhead)
~~~

Account limiter giúp ngăn nhiều lần thử nhắm cùng account, nhưng **40 request vào 40 account** vẫn có thể làm cạn RAM. Vì vậy cần nhiều lớp:

| Lớp | Mục tiêu |
| --- | --- |
| Source/global admission | Chặn lưu lượng abuse trước lookup và KDF |
| Account attempt limiter | Gộp thử password từ mọi IP nhắm cùng account |
| KDF concurrency/semaphore | Giới hạn RAM/CPU đang hoạt động |
| Queue timeout/backpressure | Không giữ password candidates lâu vô hạn |
| Cost bounds theo record | Chặn hash metadata yêu cầu tài nguyên khổng lồ |
| MFA/passkey | Giảm tác động nếu password đã bị lộ |
| Logging/monitoring | Phát hiện saturation, spray, lỗi KMS/crypto backend |

Nếu một thư viện mới thay đổi cost default, điều đó có thể ảnh hưởng **capacity và login latency**. Khi upgrade dependency phải benchmark trước, không giả định “mặc định mới luôn phù hợp cho production”.

### Thời điểm đặt gate

~~~text
POST /login
  → validate request size và source/global limits
  → identity lookup
  → account admission limit nguyên tử
  → validate stored KDF scheme/cost
  → acquire KDF concurrency slot
  → library.verify
  → MFA, account status, risk policy
  → session issuance / optional rehash
~~~

Không chỉ tăng counter **sau khi verify sai**, vì burst đồng thời có thể chạy hàng loạt KDF trước khi bộ đếm được cập nhật.

## 17. Chống account enumeration khi tích hợp crypto

Một ứng dụng có thể vô tình để lộ tài khoản tồn tại qua sự khác biệt:

~~~text
Account tồn tại:
  DB lookup → Argon2id verify → sai password

Account không tồn tại:
  DB lookup → trả lỗi ngay
~~~

Ngoài thời gian, **mã HTTP, nội dung body, số lần gửi email, header và trạng thái throttling** cũng có thể tiết lộ sự tồn tại của tài khoản.

Không tự viết “sleep 200 ms” rồi tuyên bố constant-time. Delay cố định có thể không che được phân phối thời gian thực và dễ làm tăng khả năng DoS.

Nếu sử dụng dummy verifier cho unknown accounts để giảm timing leak, phải:

- Chọn policy và dummy record phù hợp với ngưỡng tài nguyên.
- Áp dụng source/global gate trước KDF.
- Đặt KDF concurrency limit.
- Kiểm thử p50/p95 và tín hiệu khác, không chỉ đo một vài lần.
- Tránh vô tình cho đối phương ép KDF đắt với vô hạn username ngẫu nhiên.

**Phản hồi chung không thay thế monitoring nội bộ.** Server vẫn cần phân biệt sai password, record hỏng, throttled, lỗi provider và MFA chưa hoàn tất.

## 18. Tích hợp theo ngôn ngữ và framework

### Python

Ưu tiên một thư viện password KDF được duy trì (ví dụ argon2-cffi) hoặc framework có **password hasher abstraction** rõ ràng. Đối với PBKDF2/scrypt, hashlib cung cấp primitive chuẩn nhưng ứng dụng phải bảo đảm format/cost validation và timing-safe compare.

**Không tự tạo wrapper** với giả định rằng PasswordHasher.hash(password) luôn ra digest 64 ký tự, hay mọi version hash đều giống nhau. Hãy lưu encoded verifier nguyên vẹn.

### Node.js / TypeScript

Có thể dùng thư viện Argon2/bcrypt uy tín và API CSPRNG của crypto module. Phải đánh giá thư viện native binding, API async, worker threads, xử lý Buffer/String và concurrency. Không dùng Math.random để tạo salt/token; không gửi password vào logs/metrics.

Các package có tên gần giống nhau có thể khác hẳn về người duy trì, nội dung và API. Kiểm tra publisher, release history, integrity và advisory trước khi tích hợp.

### Java / Kotlin

Dùng provider/thư viện KDF được cộng đồng hoặc tổ chức review, hoặc authentication framework đã hỗ trợ password encoding. Không tự triển khai PBKDF2 bằng hàng triệu vòng SHA-256 gọi trong một vòng lặp tùy ý. Cần hiểu encoding từ Java String/char[] sang UTF-8 và cách buffer được quản lý.

### .NET

Dùng thư viện/provider được duy trì và API KDF chính thống, kiểm tra compatibility format, salt/work factor. Không vì có sẵn một utility SHA256 trong framework mà dùng nó làm password verifier. Với hệ thống cần tuân thủ, chỉ sử dụng **những provider, mode và cấu hình đã được đánh giá**; không suy ra compliance từ tên thuật toán.

### Go / Rust

Dùng package mật mã được review, kiểm tra API, input encoding, memory/cost bounds, context/timeouts và secure handling của các byte buffers. Việc ngôn ngữ có khả năng kiểm soát bộ nhớ hơn không tự thay thế review side-channel và password KDF.

### Hệ thống cần yêu cầu tuân thủ

Trong một số môi trường, việc sử dụng PBKDF2-HMAC có thể xuất phát từ yêu cầu chứng nhận hoặc tương thích. **Không tự khẳng định Argon2id “đạt FIPS” hoặc chỉ cần gọi PBKDF2 là toàn bộ hệ thống đã tuân thủ**. Phải kiểm tra ranh giới module/provider, version, operational mode và tài liệu chứng nhận cụ thể.

## 19. Chọn thư viện: checklist trước khi thêm dependency

Chọn thư viện là một quyết định an ninh và vận hành, không chỉ một dòng cài package.

| Tiêu chí | Câu hỏi đánh giá |
| --- | --- |
| Nguồn gốc | Có repository/registry chính thức và publisher rõ? |
| Duy trì | Có release, xử lý issue và security advisory cập nhật? |
| API | Có hash/verify, encoded format, rehash check hoặc documented parameters? |
| Thuật toán | Có hỗ trợ scheme thực sự cần với version rõ? |
| Memory safety | Có native binding? Đã có review và cơ chế xử lý lỗi? |
| Side channel | Có primitive/verify phù hợp và hướng dẫn constant-time? |
| Interoperability | Có test vectors và kiểm thử cross-platform? |
| Performance | Đã benchmark trên phần cứng mục tiêu và dưới tải? |
| Config | Có thay đổi defaults qua các version? |
| Dependencies | Có transitives, native binaries hoặc script cài đặt cần review? |
| License | Có phù hợp chính sách tổ chức? |
| Compliance | Nếu cần, provider/mode thực tế có chứng nhận tương ứng? |
| Migration | Có thể verify hash legacy và tạo hash mới theo policy? |
| Incident | Có đường cập nhật/rollback khi phát hiện lỗ hổng? |

### Không tin download count hoặc tên gọi là đủ

Một package giả có thể sử dụng tên rất gần package thật. Một package nổi tiếng có thể đã bị bỏ bảo trì. Ngay cả dependency tốt cũng có thể chứa bug. Vì vậy cần **pin version**, lockfile, kiểm tra nguồn và cập nhật theo quy trình được phê duyệt.

Đừng pin vĩnh viễn một phiên bản cũ có lỗ hổng chỉ vì “đang chạy ổn”. Sự ổn định của production phải được cân bằng với xử lý security advisory.

## 20. Dependency pinning, SBOM và upgrade

Một thư viện crypto là một dependency có vòng đời dài. Chính sách nên gồm:

1. **Pin version/lock dependency** trong build, tránh cài các phiên bản không dự đoán được.
2. Dùng registry hoặc artifact mirror được phê duyệt, kiểm tra integrity/signature nếu cơ chế hỗ trợ.
3. Lập **Software Bill of Materials (SBOM)** hoặc inventory phụ thuộc để biết sản phẩm đang dùng thư viện nào.
4. Theo dõi **security advisories**, CVE và thông tin thay đổi API/config.
5. Kiểm thử nâng version bằng fixture password hash cũ; không tự đổi format/Unicode profile.
6. Benchmark hiệu năng KDF và số RAM/CPU mới.
7. Rollout canary và monitoring authentication failures, latency, CPU/RAM, resource errors.
8. Có rollback có kiểm soát; lưu ý hash mới được tạo bởi version mới phải **verify được ở phiên bản cũ** hoặc rollout cần thiết kế tương thích trước.
9. Audit secret handling, native binary provenance và permission khi dependency thay đổi.
10. Cập nhật runbook ứng phó sự cố crypto dependency.

### Lỗi rollout thường gặp

Giả sử instance A dùng thư viện mới tạo hash Argon2id với định dạng/parameters mà instance B cũ không hiểu. Khi load balancer chuyển login sang B, người dùng vừa đăng ký hoặc đổi password có thể bị từ chối.

Trước khi rollout, kiểm thử **forward/backward compatibility** theo phạm vi có thể, hoặc tách giai đoạn cho phép verify format mới **trước** khi bật tạo format mới.

**Không tự sửa encoded hash để buộc bản cũ chấp nhận.** Nếu không tương thích thật, cần chiến lược deploy hoặc migration thay vì giả mạo metadata.

## 21. Kiểm thử: không chỉ test một password đúng

Một implementation password hashing cần test toàn bộ hợp đồng tích hợp, không chỉ primitive.

### Ma trận chức năng và bảo mật

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Hash cùng password hai lần | Tạo encoded verifier khác nhau do salt mới |
| Verify đúng password Argon2id | Thành công |
| Verify sai password | Trả mismatch, không cấp session |
| Input khác Unicode normalization profile | Xử lý theo profile đã lưu, không tự đoán biến thể |
| Argon2id m/t/p quá lớn | Chặn trước KDF theo resource bounds |
| Encoded verifier bị cắt/hỏng | Fail closed, telemetry nội bộ phù hợp |
| Cột scheme khác prefix của encoded hash | Không thử cả hai, đánh dấu record conflict |
| bcrypt legacy cost được phép | Verify bằng bcrypt provider đúng |
| bcrypt prefix/variant chưa được hỗ trợ | Fail closed hoặc đường legacy riêng đã được review |
| bcrypt legacy password dài hơn 72 byte | Không rehash suffix chưa được verify |
| scrypt N/r/p bất thường | Không cấp phát RAM theo tham số không kiểm soát |
| PBKDF2 PRF hoặc iterations sai | Fail closed, không tự fallback |
| KMS/pepper lỗi | Không bỏ pepper, không cấp session |
| Password đúng nhưng MFA chưa hoàn tất | Chỉ có pre-auth, không full session |
| Mật khẩu cũ đổi đồng thời rehash | CAS không ghi đè credential mới |
| Hai tài khoản cùng password | Salt khác nhau tạo verifier khác nhau |
| Login unknown account | Không rõ rò enumeration qua body/status/timing |
| Online brute force cùng account nhiều IP | Account limiter gộp mọi nguồn |
| Password spraying nhiều accounts | Source/global limit phát hiện hoặc điều tiết |
| Nhiều KDF đồng thời | Concurrency/RAM budget được bảo vệ |
| Input cực lớn | Bị từ chối sớm, không tạo nhiều KDF |
| Lỗi thư viện/native memory | Không bị nuốt thành thành công |
| Log/debug/telemetry | Không có plaintext password, pepper, raw reset token |
| Library upgrade | Hash cũ vẫn verify đúng hoặc migration có kế hoạch |
| Load test/canary | KDF p95/p99, RSS, throughput trong ngân sách |
| Account recovery/reset | Không lưu plaintext và không bypass MFA không chủ đích |

### Kiểm thử dựa trên test vectors và fixture

- Dùng **test vectors chính thức** hoặc corpus do thư viện cung cấp để xác minh integration khi API ở mức thấp.
- Dùng password giả cố định, salts giả nếu API cho phép trong test để kiểm tra tương thích.
- Dùng fuzz input formatter/parser/metadata nếu adapter có parsing riêng.
- Thử encoded strings không hợp lệ: sai prefix, thiếu trường, dài bất thường, base64 lỗi, cost vượt cap.
- Thử môi trường khác nhau: CPU architecture, OS, runtime, Unicode profile.
- Test race giữa login rehash, password change, reset và session issuance.
- Không dùng password người dùng thật để làm test fixtures.

Một bài test “hash ra đúng bytes” **không tự chứng minh an toàn trước side channel, CPU/RAM DoS hoặc supply-chain attack**. Các lĩnh vực đó cần kiểm thử và review riêng.

## 22. Kiểm thử timing và tránh hiểu lầm constant-time

Một phép so sánh đã được implement constant-time có ích, nhưng endpoint đăng nhập vẫn phụ thuộc:

- Tài khoản tồn tại hay không.
- Thuật toán/cost của record.
- Warm cache hoặc DB query.
- Lỗi MFA/pepper provider.
- Rate limit và tình trạng queue KDF.
- Session issuance, logging và network jitter.

Khi đo timing:

1. Xác định giả thuyết và nhánh nghi vấn.
2. Tách microbenchmark primitive khỏi integration test và end-to-end test.
3. Dùng **positive/negative controls** để biết test có thể phát hiện timing leak.
4. Warm-up môi trường, xen kẽ mẫu, kiểm soát tải.
5. Đo nhiều lần; xem median, p95, phân phối và nhiễu.
6. Không dùng một vài số đo để khẳng định **constant-time toàn hệ thống**.
7. Với primitive chuyên biệt, ưu tiên implementation đã được review và công cụ đánh giá phù hợp, không tự viết vòng lặp “cố định số bước” rồi kết luận an toàn.

Không dùng việc thêm sleep tùy tiện như thay thế cho API verify an toàn, response generic và rate limit.

## 23. Error handling: “mật khẩu sai” khác “hệ thống lỗi”

Một anti-pattern nguy hiểm:

~~~python
# SAI: nuốt mọi lỗi rồi fallback tùy ý.
try:
    result = argon_verify(hash_record, candidate)
except Exception:
    result = sha256_fallback(candidate)

if result:
    issue_session()
~~~

Nếu record hỏng hoặc Argon2id backend bị lỗi, đoạn code có thể kích hoạt nhánh xác minh yếu hơn không được phê duyệt.

Thiết kế nội bộ nên phân loại:

| Kết quả nội bộ | Hành vi |
| --- | --- |
| PASSWORD_MISMATCH | Không cấp phiên, ghi nhận failed attempt |
| UNKNOWN_ACCOUNT | Phản hồi chung và chống enumeration |
| INVALID_HASH_RECORD | Fail closed, cảnh báo corruption/integrity |
| UNSUPPORTED_SCHEME | Không tự thử MD5/SHA-256; migration/recovery riêng |
| KDF_RESOURCE_LIMIT | Từ chối và cảnh báo tham số bất thường |
| PEPPER_UNAVAILABLE | Fail closed, kích hoạt xử lý outage |
| KDF_BACKEND_ERROR | Lỗi dịch vụ, không cấp session |
| MFA_REQUIRED | Chỉ tiếp tục phiên xác thực một phần |
| SUCCESS | Chỉ sau khi đủ policy, có thể cấp phiên |

Phía client có thể nhận thông báo chung để tránh tiết lộ account, nhưng không dùng sự thống nhất đó làm lý do **che giấu mọi lỗi ở log nội bộ**. Telemetry phải có mã lỗi đủ cho vận hành, không lộ password hoặc hash.

## 24. Review security: những câu hỏi phải trả lời trước production

Một buổi review tích hợp password hashing nên kiểm tra:

### Thuật toán và format

- Tại sao chọn Argon2id/scrypt/bcrypt/PBKDF2?
- Có chính sách tạo hash mới, verify legacy và sunset deprecated scheme không?
- Salt có thực sự riêng từng lần không?
- Work factor đã benchmark theo hardware và tải dự kiến?
- Encoded verifier có lưu đủ version/cost/PRF/salt?
- Có cảnh báo khi xuất hiện record thuộc scheme không được phép?

### Ứng dụng và authentication flow

- Có dùng API hash/verify cấp cao không?
- Thuật toán/Unicode profile do server quyết định hay do client?
- Có account/source/global limits và KDF semaphore?
- Có MFA/step-up và session revocation?
- Có recovery code, reset token TTL và atomic single-use?
- Có thử sai user enumeration hoặc lộ timing không?
- Có xử lý concurrency/CAS cho rehash và change/reset?

### Secrets và môi trường

- Pepper/key ở đâu? Có thể truy cập từ ai và khi nào?
- KMS lỗi thì hệ thống làm gì?
- Có request body logging, heap dump, crash report hoặc APM lấy secrets không?
- Có quy trình dependency inventory, advisory, canary và rollback?
- Có runbook nếu DB hash/pepper bị lộ hoặc package bị compromise?

**Không ai nên ký duyệt chỉ vì trong code có lời gọi tên Argon2id.** Đánh giá phải xét cả hệ thống.

## 25. Bài tập tình huống

Một nhóm lập trình đang xây dựng hệ thống đăng nhập. Họ đề xuất:

- **A:** Tự viết Argon2id để tối ưu theo CPU nội bộ.
- **B:** Dùng argon2-cffi hoặc framework/password provider đã được kiểm thử; chọn cost bằng benchmark; lưu PHC string.
- **C:** Dùng một vòng SHA-256 vì bcrypt “quá chậm” khi login.
- **D:** Tự sinh salt từ email và timestamp cho dễ debug.
- **E:** Thử Argon2id trước, nếu lỗi thì tự thử SHA-256 hoặc MD5 để tương thích.
- **F:** Cập nhật hash cũ sau login đúng bằng CAS; giới hạn KDF concurrency và rate limit.
- **G:** Đưa pepper vào source code và log nếu verify lỗi.
- **H:** Pin version thư viện, theo dõi advisory và kiểm thử tương thích trước rollout.

### Câu hỏi 1. Những đề xuất nào phù hợp nhất?

**Gợi ý:** B, F và H là nền tảng phù hợp. B vẫn cần chọn thư viện/provider thực sự đáng tin và xử lý input profile, rate limits, error handling. F và H bổ sung migration an toàn và kiểm soát chuỗi cung ứng.

### Câu hỏi 2. Vì sao không chọn A dù nhóm có lập trình viên giỏi?

**Gợi ý:** Cài KDF từ đặc tả yêu cầu xử lý thuật toán, số học, side channels, memory, portability và fuzzing. Không có nhu cầu đặc biệt đã được thẩm định thì rủi ro vượt lợi ích.

### Câu hỏi 3. C sai ở đâu?

**Gợi ý:** SHA-256 một vòng quá nhanh đối với dictionary/offline guessing. Password KDF cố ý tiêu tốn tài nguyên; giải quyết tải bằng benchmark, rate limit và concurrency limits, không giảm thành fast hash.

### Câu hỏi 4. D có phải salt đủ ngẫu nhiên?

**Gợi ý:** Không. Email và timestamp có thể dự đoán, lại không đảm bảo uniqueness đủ theo mô hình. Dùng salt CSPRNG của thư viện.

### Câu hỏi 5. Vì sao E tạo authentication downgrade?

**Gợi ý:** Lỗi thư viện hoặc metadata hỏng không được phép mở đường verify yếu hơn. Chỉ hỗ trợ các legacy scheme xác định được từ record và allowlist, không thử tùy hứng.

### Câu hỏi 6. Tại sao F cần CAS?

**Gợi ý:** Một lần reset/change password đồng thời có thể xảy ra sau khi login bắt đầu. Rehash không được ghi đè credential mới.

### Câu hỏi 7. Vì sao G nguy hiểm kể cả khi pepper không nằm cùng DB?

**Gợi ý:** Hardcode và log pepper khiến nó bị lộ qua source/binary/log; không còn cô lập secret. Cần secret manager/KMS, quyền tối thiểu và không log secrets.

### Câu hỏi 8. H có thể gây rủi ro nào nếu chỉ pin version nhưng không cập nhật?

**Gợi ý:** Pin giúp build reproducible nhưng nếu giữ version có lỗ hổng quá lâu thì vẫn nguy hiểm. Phải theo dõi advisory, kiểm thử và nâng cấp theo quy trình.

### Câu hỏi 9. Nếu công ty yêu cầu dùng PBKDF2-HMAC vì ràng buộc tuân thủ, có được tự triển khai vòng lặp HMAC?

**Gợi ý:** Không cần. Dùng provider/API PBKDF2-HMAC đã được phê duyệt; kiểm tra PRF, iterations, salt, dkLen và chứng nhận/cấu hình đúng phạm vi, không tự suy ra compliance từ tên thuật toán.

### Câu hỏi 10. Nếu hash được tạo bằng thư viện tốt nhưng ứng dụng ghi password vào APM, hệ thống đã an toàn chưa?

**Gợi ý:** Chưa. Library không xóa các bản sao secret ở log/trace/dump. Phải bảo vệ toàn bộ data flow, không thu plaintext ngay từ nguồn.

## 26. Câu hỏi tự kiểm tra

**1. “Không tự viết crypto” có nghĩa không được sử dụng thuật toán mật mã trong ứng dụng không?**  
Không. Được dùng API/library được duy trì và review; tránh tự triển khai primitive/giao thức khi không cần.

**2. SHA-256 có phải password hashing function tốt chỉ vì nó là cryptographic hash?**  
Không. Nó quá nhanh cho mật khẩu do con người chọn; cần password KDF có work factor.

**3. Vì sao hash(password) hai lần thường tạo hai encoded strings khác nhau?**  
Vì mỗi lần sinh salt ngẫu nhiên mới. Cần verify với stored verifier thay vì so hai hash mới.

**4. Có thể dùng một salt chung cho mọi account không?**  
Không. Salt cần riêng cho từng verifier; thư viện cấp cao thường sinh tự động.

**5. Nếu encoded verifier báo Argon2id nhưng cột scheme báo bcrypt, nên làm gì?**  
Fail closed, phân loại record mâu thuẫn. Không thử cả hai cho đến khi một cái khớp.

**6. Một thư viện Argon2id tốt có tự bảo vệ khỏi mọi KDF DoS không?**  
Không. Ứng dụng phải giới hạn cost metadata, rate limit, concurrency và RAM/CPU.

**7. Có nên dùng compare_digest tự viết cho mọi password hash không?**  
Không. Dùng verify của library Argon2id/bcrypt; compare_digest phù hợp khi so MAC/digest cố định ở adapter PBKDF2/scrypt.

**8. Nếu KMS không lấy được pepper, có thể bỏ pepper để verify không?**  
Không. Fail closed; không tạo downgrade path.

**9. Vì sao phải pin và cập nhật dependency cùng lúc?**  
Pin làm build có thể tái lập; theo dõi advisory và cập nhật giúp không bị mắc kẹt ở version có lỗi bảo mật.

**10. Rehash tự động sau login có đủ nếu chỉ UPDATE không kiểm tra version?**  
Không. Phải dùng CAS/transaction để không ghi đè lần đổi/reset mật khẩu concurrent.

## Ghi nhớ cốt lõi

**Không tự viết crypto là chọn đúng thư viện và dùng đúng hợp đồng bảo mật của nó, chứ không chỉ gọi một hàm có chữ “hash”.** Với password storage, dùng **Argon2id** hoặc scrypt/bcrypt/PBKDF2 khi phù hợp, salt riêng sinh từ CSPRNG, work factor được benchmark, format/version rõ và **API verify đúng**. Không tự viết thuật toán, tự ghép SHA-256 một vòng, tự tạo RNG, tự chế constant-time compare hay fallback sang hash yếu. Bảo vệ đường ứng dụng bằng **cost bounds, rate limit, KDF concurrency, MFA, session management, pepper/key management và migration CAS**. Duy trì dependency, test vectors, fuzz, benchmark và quy trình xử lý lỗ hổng. Một primitive mạnh chỉ có ích khi **toàn bộ luồng xác thực** dùng nó đúng cách.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt, pepper, work factor và migration.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — lựa chọn primitive và các nguyên tắc triển khai mật mã.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — đăng nhập, throttling, MFA và chống user enumeration.
- [OWASP Software Supply Chain Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html) — quản trị dependency, provenance và rủi ro chuỗi cung ứng.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — quản lý khóa/pepper và vòng đời bí mật.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — thiết kế Argon2id và tham số.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — KDF memory-hard và N/r/p.
- [RFC 8018 — PKCS #5 Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2 và tham số.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/) — API hash, verify và check_needs_rehash.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — PBKDF2-HMAC và scrypt.
- [Python hmac.compare_digest](https://docs.python.org/3/library/hmac.html#hmac.compare_digest) — so sánh MAC/digest giảm rò timing.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — xác thực, memorized secrets và rate limiting.
