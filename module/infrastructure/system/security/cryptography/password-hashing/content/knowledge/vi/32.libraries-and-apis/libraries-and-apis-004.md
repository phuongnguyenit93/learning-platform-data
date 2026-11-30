# API tạo salt

Khi đăng ký tài khoản, nhiều lập trình viên biết rằng không nên lưu mật khẩu dạng rõ. Nhưng sau khi chọn Argon2id, scrypt, bcrypt hoặc PBKDF2, một câu hỏi thực tế xuất hiện: **salt được tạo ở đâu, bằng API nào, lưu thế nào và lúc xác minh có cần tạo lại không?** Chỉ một sai sót như dùng salt cố định cho mọi tài khoản, lấy timestamp làm salt hoặc gọi hàm sinh salt mới ở bước verify có thể làm giảm bảo mật hoặc khiến toàn bộ người dùng không đăng nhập được.

**Salt** là một giá trị được đưa vào phép dẫn xuất password hash để làm cho mỗi bản ghi có **đầu vào mật mã riêng**, kể cả khi nhiều tài khoản dùng cùng một mật khẩu. Trong các hệ thống hiện đại, salt thường được tạo **ngẫu nhiên, riêng cho mỗi lần sinh password verifier** bằng bộ sinh số ngẫu nhiên mật mã (*CSPRNG*). Salt **không cần bí mật**; nó có thể được lưu cùng thuật toán, cost và hash. Thứ phải bí mật là **mật khẩu rõ**, và nếu có thì cả **pepper**.

Bài **“API tạo salt”** thuộc chương **Thư viện và API**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module giúp lưu/xác minh mật khẩu chống dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập. Bài tập trung vào **API tạo salt an toàn**, lúc nào giao cho thư viện, lúc nào tự dùng CSPRNG, cách truyền/lưu/đọc salt và những kiểm thử bảo đảm luồng đăng ký–đăng nhập–đổi mật khẩu vận hành đúng.

## 1. Salt làm gì trong password hashing?

Giả sử hai người dùng cùng chọn mật khẩu `MatKhauGiongNhau!`. Nếu ứng dụng chỉ tính một hash không salt, hai bản ghi thường giống nhau:

```text
User A: H = fast_hash(password)
User B: H = fast_hash(password)
=> H_A == H_B
```

Nếu mỗi lần lưu mật khẩu dùng một salt khác nhau, password KDF được gọi với đầu vào khác:

```text
User A: salt_A = CSPRNG(...)
        verifier_A = KDF(password, salt_A, cost)

User B: salt_B = CSPRNG(...)
        verifier_B = KDF(password, salt_B, cost)

Lưu: algorithm + cost + salt_X + derived_hash_X
Xác minh: KDF(candidate, salt_X, stored_cost) rồi so với hash_X
```

Salt làm cho việc dùng bảng hash tính sẵn (*rainbow table* và các hình thức precomputation tương tự) trở nên kém hữu ích, ngăn việc nhìn hai verifier giống nhau để dễ dàng suy ra hai tài khoản dùng cùng mật khẩu và khiến phép đoán phải xét salt tương ứng với từng mục tiêu. Tuy nhiên, **salt không biến mật khẩu yếu thành mật khẩu mạnh**. Khi kẻ tấn công đã có bản sao database gồm salt và verifier, họ vẫn có thể đoán ứng viên ngoại tuyến cho từng bản ghi.

| Mục tiêu bảo vệ | Salt giúp đến đâu? | Còn cần gì? |
| --- | --- | --- |
| Hai tài khoản cùng password có verifier trùng nhau | Salt khác nhau làm verifier khác nhau với xác suất rất cao | Sinh salt mới riêng từng bản ghi |
| Precomputation/rainbow tables áp cho mọi tài khoản | Làm mất phần lớn lợi ích tính sẵn chung | Salt đủ đa dạng, KDF chuyên dụng |
| Dò đoán offline từ database bị lộ | Làm các mục tiêu có đầu vào riêng nhưng **không chặn** thử password | Argon2id/scrypt/bcrypt/PBKDF2 với cost phù hợp |
| Bot thử password trực tiếp tại API login | **Không trực tiếp** giới hạn request | Rate limiting, MFA, risk controls |
| Plaintext password bị lộ qua log/email | **Không** bảo vệ bí mật đã lộ dạng rõ | Không ghi log password, xử lý sự cố và thay mật khẩu |
| Kẻ tấn công đã biết mật khẩu từ dịch vụ khác | **Không** làm password đó bí mật trở lại | Mật khẩu riêng, blocklist mật khẩu lộ, MFA |

**Salt là thuộc tính của một phép tạo verifier, không phải một “mật khẩu thứ hai” hoặc khóa dùng để mã hóa dữ liệu.**

## 2. Ba quy tắc cốt lõi khi tạo salt

Một thiết kế tốt nên tuân thủ:

1. **Dùng CSPRNG:** lấy entropy từ hệ điều hành hoặc API mật mã được bảo trì. Không dùng `random.random()`, timestamp, counter, email hay `user_id` đơn thuần làm salt.
2. **Salt mới cho mỗi verifier mới:** đăng ký, reset, đổi mật khẩu và rehash nâng thuật toán/cost đều nên sinh salt mới; không tái dùng một salt cố định xuyên suốt vòng đời account.
3. **Lưu salt để xác minh:** lần đăng nhập phải đọc salt **đã lưu**, không tạo một salt mới rồi so hai chuỗi verifier.

Nếu dùng API password hasher cấp cao tự sinh salt, **đừng tự sinh thêm salt bên ngoài chỉ để nối vào password**, trừ khi giao thức và thư viện yêu cầu rõ ràng. Với API thấp hơn như `hashlib.scrypt` hay `hashlib.pbkdf2_hmac`, lập trình viên thường **phải cung cấp** byte salt bằng CSPRNG.

### Salt mới khi nào?

| Thao tác | Có tạo salt mới không? | Vì sao? |
| --- | --- | --- |
| Đăng ký password mới | **Có** | Lần tạo verifier đầu tiên |
| Người dùng đổi sang password khác | **Có** | Verifier mới với dữ liệu mới |
| Reset password qua recovery | **Có** | Không kế thừa salt cũ |
| Lazy rehash sau verify đúng để nâng cost | **Có** | Đây là lần tạo verifier mới |
| Verify password ở login | **Không** | Dùng salt và params trong verifier đã lưu |
| Thử password sai | **Không** | Không được cập nhật verifier chỉ vì một lần thử |
| Kẻ tấn công đọc salt từ DB | Không đổi chỉ vì salt lộ | Salt vốn công khai; đánh giá verifier/credential breach theo rủi ro |
| Account passkey-only, không có password | Không liên quan | Không tự tạo password credential |

**Một verifier không nên được “nâng cấp” bằng cách sửa salt trong chuỗi đã lưu.** Thay salt mà không tính lại KDF từ mật khẩu đúng làm mất khả năng xác minh.

## 3. Salt, pepper, nonce và khóa mã hóa khác nhau

Những thuật ngữ này đều liên quan ngẫu nhiên/bí mật nhưng không thay thế nhau:

| Thành phần | Có cần bí mật? | Quy tắc sử dụng |
| --- | --- | --- |
| **Salt cho password KDF** | **Không** | Ngẫu nhiên/riêng từng verifier; lưu cùng derived hash |
| **Pepper** | **Có**, nếu triển khai | Bí mật cấp ứng dụng/hệ thống, lưu ngoài DB theo thiết kế được duyệt; có version/rotation |
| **Nonce/IV của giao thức mã hóa** | Tùy giao thức; thường không cần bí mật | Có quy tắc duy nhất/ngẫu nhiên riêng theo thuật toán, **không lấy chính sách salt làm quy tắc mặc định** |
| **CSPRNG seed nội bộ** | Phải bảo vệ | Do hệ điều hành/thư viện quản lý; không hard-code seed cho salt |
| **Reset token/recovery code** | **Có** trước khi tiêu thụ | Chính nó là credential tạm dùng một lần, không phải salt |
| **Password verifier/derived hash** | Không phải plaintext nhưng **nhạy cảm** | Hạn chế quyền truy cập vì có thể bị dò đoán offline |

Ví dụ, nếu pepper được lưu trong secret manager và tham gia vào scheme hashing, bạn **vẫn cần salt ngẫu nhiên cho mỗi bản ghi**. Pepper bị lộ yêu cầu một kế hoạch ứng phó/rotation khác với việc salt xuất hiện trong database.

**Đừng mã hóa salt để “bảo mật hơn” nếu mục đích duy nhất là giấu salt.** Mã hóa làm tăng quản lý khóa và rủi ro mất khả năng xác minh, trong khi salt được thiết kế để có thể lưu công khai cùng verifier. Tất nhiên, bản ghi DB chứa salt + hash vẫn phải được bảo vệ vì **hash là mục tiêu dò đoán**.

## 4. Chọn kích thước salt và hiểu xác suất trùng

Trong thực hành, **16 byte (128 bit)** salt ngẫu nhiên là một lựa chọn phổ biến và đủ dư cho rất nhiều hệ thống dùng các thư viện hiện đại. Một số API hoặc chuẩn có yêu cầu tối thiểu khác, nên **ưu tiên profile được khuyến nghị của thuật toán/thư viện** và không rút ngắn chỉ để tiết kiệm vài byte.

Ví dụ:

```text
16 byte = 16 × 8 = 128 bit
Số salt có thể sinh: 2^128

24 byte = 192 bit
32 byte = 256 bit
```

Khi CSPRNG chọn đều, xác suất va chạm gần đúng theo bài toán sinh nhật là:

\[
P(\text{có va chạm}) \approx 1-e^{-n(n-1)/(2\cdot 2^b)}
\]

với `n` là số salt đã sinh và `b` là số bit ngẫu nhiên trong salt. Khi `n` nhỏ hơn rất nhiều so với `2^(b/2)`, có thể xấp xỉ `n(n-1)/(2·2^b)`.

Với **một tỷ** salt ngẫu nhiên độc lập ở độ dài **128 bit**, xác suất trùng xấp xỉ **1,47 × 10⁻²¹** trong mô hình lý tưởng. Đây là phép tính xác suất, **không phải bảo đảm tuyệt đối** hoặc phép kiểm thử chất lượng CSPRNG. Salt 8 byte (64 bit) tạo nhiều rủi ro va chạm hơn đáng kể ở quy mô rất lớn.

Điều quan trọng là **entropy thực sự của nguồn và việc sinh riêng**, không phải chuỗi hiển thị dài. Base64 hóa 16 byte thành khoảng 22 ký tự **không làm tăng từ 128 bit lên 176 bit entropy**. Salt sinh từ timestamp rồi nối 40 ký tự `0` cũng không trở thành salt ngẫu nhiên 40 byte.

### Có phải bắt buộc kiểm tra salt duy nhất trong DB?

Thông thường **không cần vòng lặp tìm salt chưa tồn tại trước khi hash** nếu dùng CSPRNG 128 bit và triển khai đúng. Kiểm tra uniqueness trên tất cả user làm tăng truy vấn/race và đôi khi tạo cảm giác an toàn giả, trong khi bài toán thực sự là nguồn ngẫu nhiên yếu.

Nếu hệ thống có yêu cầu đặc biệt về uniqueness, thiết kế cần xét cost/race và phạm vi khóa; không nên thay giải pháp chuẩn bằng `salt = max(salt) + 1`. Salt có thể công khai, nhưng **không nên phụ thuộc vào định danh dễ dự đoán như nguồn duy nhất**.

## 5. CSPRNG: chọn đúng API thay vì tự tạo ngẫu nhiên

| Môi trường | API sinh byte salt an toàn | Tránh dùng để sinh salt |
| --- | --- | --- |
| **Python** | `secrets.token_bytes(16)`; hoặc `os.urandom(16)` | `random.random()`, `random.randint()` |
| **Node.js** | `crypto.randomBytes(16)` | `Math.random()` |
| **Java** | `new SecureRandom().nextBytes(byte[])` | `java.util.Random` |
| **Go** | `crypto/rand.Read(buffer)` | `math/rand` như nguồn bí mật |
| **Trình duyệt web** | `crypto.getRandomValues(...)` cho ứng dụng thích hợp | `Math.random()` |
| **Thư viện password hashing cấp cao** | `PasswordHasher.hash(...)`, `bcrypt.gensalt(...)` theo API | Sinh seed bằng tay và tự thiết kế vòng lặp hash |

**Không cần tự seed CSPRNG bằng giờ hiện tại, PID, email hoặc counter**. API chuẩn lấy ngẫu nhiên từ hệ điều hành/cơ chế thích hợp. Nếu API trả lỗi, **không fallback sang PRNG thường**; thao tác tạo verifier phải thất bại an toàn và có khả năng thử lại qua quy trình kiểm soát.

### Browser có được tự tạo salt cho password server không?

Browser có API CSPRNG hợp lệ, nhưng **server vẫn nên là bên chịu trách nhiệm tạo và lưu password verifier**. Nếu client tự chọn salt, máy chủ phải có thiết kế kiểm tra và không được cho client định đoạt algorithm/cost làm yếu verifier. Gửi password đã hash ở client thay vì password qua TLS **không tự thay thế password hashing trên server**: giá trị client-side hash có thể trở thành một *password-equivalent secret* bị replay.

Với đăng ký/đăng nhập thông thường, server nhận password qua HTTPS/TLS rồi dùng password hasher cấp cao đã được kiểm thử là đường đơn giản và ít lỗi hơn.

## 6. Tự sinh salt hay để thư viện tự sinh?

Đây là quyết định API quan trọng nhất:

| Thư viện/API | Salt được tạo như thế nào? | Khi verify dùng salt nào? |
| --- | --- | --- |
| **Python argon2-cffi `PasswordHasher.hash(password)`** | Thư viện tự sinh salt ngẫu nhiên; `salt_len` quy định độ dài | `PasswordHasher.verify(stored_phc, candidate)` đọc salt/params từ PHC |
| **Python bcrypt `bcrypt.hashpw(password_bytes, bcrypt.gensalt())`** | `gensalt()` tạo chuỗi salt bcrypt có kèm thông tin cost/prefix | `bcrypt.checkpw(candidate_bytes, stored_hash)` đọc từ hash đã lưu |
| **Python `hashlib.scrypt(password_bytes, salt=...)`** | **Caller tự cung cấp** salt bằng CSPRNG | Truyền **salt đã lưu** cùng `N,r,p` |
| **Python `hashlib.pbkdf2_hmac(...)`** | **Caller tự cung cấp** salt bằng CSPRNG | Truyền **salt đã lưu** cùng PRF/iterations |
| **Node `crypto.scrypt(password, salt, ...)`** | **Caller cung cấp** salt; dùng `crypto.randomBytes()` | Truyền salt/params của bản ghi |
| **Go `golang.org/x/crypto/argon2.IDKey`** | Hàm nhận salt byte do **caller sinh** | Truyền salt/params đã lưu và so kết quả |
| **Java `SecretKeyFactory`/`PBEKeySpec` cho PBKDF2** | Ứng dụng tự sinh salt với `SecureRandom` | Tạo `PBEKeySpec` từ salt/iterations đã lưu |

**Không có một API duy nhất đúng cho mọi thuật toán.** Dùng wrapper cấp cao để giảm lỗi nếu có; khi phải tự cấp salt, hãy dùng đúng API CSPRNG và đưa salt qua tham số chuyên dụng của KDF, không tự nối chuỗi theo công thức không có trong giao thức.

Không trộn lẫn việc **tạo salt** với việc **chọn work factor**: salt dài hơn không thể thay thế Argon2id memory cost hoặc số vòng PBKDF2. Ngược lại, tăng cost không sửa được vấn đề dùng cùng một salt cho mọi tài khoản.

## 7. Python argon2-cffi: API cấp cao tự tạo salt

Ví dụ dùng `argon2-cffi` để hash và verify. **Không gọi `secrets.token_bytes()` riêng** cho luồng này vì API cấp cao đã sinh salt và đóng gói format PHC.

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


# Cấu hình LAB để minh họa API; production phải benchmark và duyệt policy.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,        # 16 byte CSPRNG salt được thư viện tự tạo.
    hash_len=32,
)

password = "Passphrase-ViDu-Đủ-Dài!"

verifier_a = hasher.hash(password)
verifier_b = hasher.hash(password)

# Hai lần tạo verifier thường có salt khác nhau:
assert verifier_a != verifier_b

# Xác minh dùng verifier đã lưu; KHÔNG tạo salt mới:
assert hasher.verify(verifier_a, password) is True
assert hasher.verify(verifier_b, password) is True

try:
    hasher.verify(verifier_a, "SaiMatKhau")
except VerifyMismatchError:
    pass  # Sai password: kết quả xác minh thất bại.
except (InvalidHashError, VerificationError):
    # Verifier hỏng hoặc lỗi xác minh khác: telemetry riêng, fail closed.
    raise
else:
    raise AssertionError("Expected password mismatch")

# Khi nâng cost: chỉ tạo verifier mới SAU verify đúng.
if hasher.check_needs_rehash(verifier_a):
    # Phải cập nhật bằng CAS/version trong repository.
    proposed_new_verifier = hasher.hash(password)  # Salt mới.
```

Chuỗi PHC trả về thường có dạng:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<derived-hash>
```

Các đoạn `<...>` chỉ là placeholder. Trong production, **đừng parse PHC bằng cách cắt chuỗi tùy ý rồi tự chạy hash lại** nếu thư viện cung cấp hàm `verify()`. Nếu cần kiểm tra giới hạn tài nguyên trước khi gọi verify, dùng parser có allowlist algorithm/format/cost được kiểm thử và thư viện vẫn là bên thực thi xác minh mật mã.

Điểm chính là `salt_len=16` **không có nghĩa phải truyền một salt cố định bằng tay**. Nó quy định độ dài salt thư viện sinh cho **mỗi lần hash mới**. Nếu một hệ thống cũ dùng bản ghi khác format/algorithm, cần adapter hoặc migration tương thích, không thay hash cũ bằng PHC giả.

## 8. Python bcrypt: `gensalt()` không phải `secrets.token_bytes()` thay thế trực tiếp

Bcrypt có format hash và salt riêng. API Python `bcrypt` thường sử dụng `gensalt()` để tạo một giá trị salt mã hóa **kèm thông tin cost và prefix** mà `hashpw()` hiểu.

```python
import bcrypt

# Password demo ASCII; dùng Unicode phải chuẩn hóa/encode nhất quán.
password_bytes = b"Example-Unique-Long-Password!"

# rounds=12 chỉ là ví dụ, phải benchmark và áp policy.
bcrypt_salt = bcrypt.gensalt(rounds=12)
stored_hash = bcrypt.hashpw(password_bytes, bcrypt_salt)

assert bcrypt.checkpw(password_bytes, stored_hash)
assert not bcrypt.checkpw(b"wrong-password", stored_hash)

# Hash mới, salt khác:
second_hash = bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=12))
assert second_hash != stored_hash
```

**Đừng tạo `raw_salt = secrets.token_bytes(16)` rồi truyền thẳng vào `bcrypt.hashpw(password, raw_salt)`**: API này mong đợi salt **đúng định dạng bcrypt**, không phải bất kỳ 16 byte nào. `bcrypt.gensalt()` là cách đúng ở mức API đó.

Cẩn trọng với **giới hạn đầu vào truyền thống 72 byte**: một số phiên bản triển khai cũ cắt, những phiên bản mới có thể trả lỗi; hành vi cần được kiểm chứng theo package cụ thể. **Số ký tự Unicode không bằng số byte UTF-8**. Không âm thầm cắt password, đổi kiểu encoding, hoặc thêm bước prehash không có versioning khi cần verify legacy.

Với bcrypt, salt và cost đã nằm trong `stored_hash`. Khi verify, dùng `checkpw` với hash cũ, không dùng `gensalt()` rồi tính hash mới để so chuỗi.

## 9. Python `secrets.token_bytes` cho scrypt

Python `hashlib.scrypt` là KDF yêu cầu một đối số `salt`. Đây là ví dụ điển hình khi **ứng dụng phải sinh salt rõ ràng**:

```python
import hashlib
import hmac
import secrets


SALT_BYTES = 16

def scrypt_hash_new(password_bytes: bytes):
    salt = secrets.token_bytes(SALT_BYTES)  # CSPRNG.
    derived_key = hashlib.scrypt(
        password_bytes,
        salt=salt,
        n=2**14,         # CHỈ cấu hình LAB, không phải khuyến nghị production.
        r=8,
        p=1,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    return salt, derived_key


def scrypt_verify(password_bytes: bytes, stored_salt: bytes, stored_key: bytes):
    candidate_key = hashlib.scrypt(
        password_bytes,
        salt=stored_salt,  # KHÔNG gọi secrets.token_bytes() ở đây!
        n=2**14,           # Phải dùng params đã lưu cho record đó.
        r=8,
        p=1,
        dklen=len(stored_key),
        maxmem=64 * 1024 * 1024,
    )
    return hmac.compare_digest(candidate_key, stored_key)


salt, key = scrypt_hash_new(b"example-passphrase-demo")
assert scrypt_verify(b"example-passphrase-demo", salt, key)
assert not scrypt_verify(b"wrong", salt, key)
```

Ví dụ minh họa cách gọi API chứ **không định nghĩa work factor production**. Trong thực tế cần lưu `N,r,p`, độ dài derived key, thuật toán và input policy cùng salt/hash; giới hạn tham số trước khi đưa vào thư viện. Ngân sách RAM của scrypt tăng chủ yếu theo `N` và `r`, nên không chấp nhận `N,r,p` từ request chưa tin cậy hoặc metadata bị sửa.

Ngoài ra, `hashlib.scrypt` phụ thuộc backend OpenSSL/khả năng môi trường; một cấu hình có thể bị giới hạn bộ nhớ. Tránh bắt lỗi rồi **fallback sang SHA-256 nhanh** hoặc tự giảm cost mà không có chính sách. Bảo đảm verify cũ và hash mới dùng đúng thông số tương ứng.

## 10. Python `hashlib.pbkdf2_hmac`: caller sinh salt và lưu iterations

PBKDF2-HMAC cũng yêu cầu salt do ứng dụng cung cấp. Nó hữu ích khi có ràng buộc tương thích hoặc tuân thủ cụ thể, nhưng chỉ chọn `sha256` và một số iterations không tự chứng minh toàn bộ hệ thống đạt chuẩn tuân thủ; còn phụ thuộc thư viện, policy và môi trường được đánh giá.

```python
import hashlib
import hmac
import secrets


def new_pbkdf2_verifier(password_bytes: bytes):
    salt = secrets.token_bytes(16)
    iterations = 600_000  # Cấu hình minh họa, cần đo và duyệt.
    result = hashlib.pbkdf2_hmac(
        "sha256", password_bytes, salt, iterations, dklen=32
    )
    return {
        "algorithm": "pbkdf2-hmac-sha256",
        "iterations": iterations,
        "salt": salt,
        "derived_key": result,
    }


def verify_pbkdf2(password_bytes: bytes, stored: dict) -> bool:
    if stored["algorithm"] != "pbkdf2-hmac-sha256":
        return False
    iterations = stored["iterations"]
    # Ví dụ ngân sách bảo vệ tài nguyên; điều chỉnh qua legacy policy.
    if not 100_000 <= iterations <= 2_000_000:
        return False
    if len(stored["salt"]) != 16 or len(stored["derived_key"]) != 32:
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        stored["salt"],  # Salt ĐÃ LƯU.
        iterations,       # Iterations ĐÃ LƯU.
        dklen=32,
    )
    return hmac.compare_digest(actual, stored["derived_key"])


record = new_pbkdf2_verifier(b"demo-password-only")
assert verify_pbkdf2(b"demo-password-only", record)
assert not verify_pbkdf2(b"not-the-password", record)
```

**Dùng `hmac.compare_digest` cho derived key có chiều dài đã kiểm tra**, tránh tự viết vòng so sánh có thời gian phụ thuộc vị trí byte khác nhau. So sánh an toàn không thay được kiểm tra salt, algorithm, iterations hoặc quyền truy cập account.

Đừng lấy số `iterations` của ví dụ làm thông số duy nhất đúng cho mọi thời điểm; chính sách PBKDF2 phải được cập nhật theo tiêu chuẩn áp dụng, benchmark CPU và ngân sách của từng dịch vụ. Salt và iterations có chức năng khác nhau: **salt tạo sự đa dạng giữa các verifier, iterations tăng chi phí mỗi phép đoán**.

## 11. Tạo salt bằng Node.js, Java và Go

Khi tự gọi KDF cấp thấp, các runtime phổ biến đều có CSPRNG được hỗ trợ. Ví dụ dưới chỉ tập trung vào **tạo salt mới đúng kiểu byte**. Không yêu cầu tạo secret seed bằng tay.

### Node.js: `node:crypto.randomBytes`

```javascript
import { randomBytes, scrypt, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";

const scryptAsync = promisify(scrypt);

// Ví dụ LAB: 16 byte CSPRNG cho mỗi verifier mới.
const salt = randomBytes(16);
const password = "demo-passphrase-only";
const params = {
  N: 1 << 14, // LAB ONLY: không phải cấu hình production chung
  r: 8,
  p: 1,
  maxmem: 64 * 1024 * 1024,
};

const derivedKey = await scryptAsync(password, salt, 32, params);

// DB: lưu algorithm, N/r/p, salt, hash dưới format có version.
// CÓ THỂ mã hóa byte bằng base64, nhưng phải giải mã lại trước verify.
const storedSaltBase64 = salt.toString("base64");
const storedHashBase64 = derivedKey.toString("base64");

const storedSalt = Buffer.from(storedSaltBase64, "base64");
const storedHash = Buffer.from(storedHashBase64, "base64");
const candidate = await scryptAsync(password, storedSalt, storedHash.length, params);

const matched = (
  candidate.length === storedHash.length &&
  timingSafeEqual(candidate, storedHash)
);
if (!matched) throw new Error("verification failed");
```

Trong production, nên xác thực **format base64 và chiều dài** của trường đã lưu, parse/giới hạn `N,r,p` trước khi gọi `scryptAsync` và bao phủ tất cả đường KDF bằng rate limit/concurrency budget. Node.js `crypto.scrypt` bản async tránh chặn event loop trực tiếp, nhưng vẫn tiêu tài nguyên ở worker pool và không tự giới hạn toàn cụm. Đừng sử dụng `Math.random()` hay timestamp để sinh salt.

### Java: `java.security.SecureRandom`

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SaltExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int SALT_BYTES = 16;

    public static byte[] newSalt() {
        byte[] salt = new byte[SALT_BYTES];
        RNG.nextBytes(salt); // OS-backed/provider CSPRNG.
        return salt;
    }

    public static void main(String[] args) {
        byte[] salt = newSalt();
        // Base64 dùng để LƯU salt, không tăng entropy.
        String encodedSalt = Base64.getEncoder().encodeToString(salt);
        System.out.println("Salt demo: " + encodedSalt);
        // Không in password, derived key hoặc pepper.
    }
}
```

Java PBKDF2 thường dùng `SecretKeyFactory` với `PBEKeySpec`; cần truyền salt đã sinh, iteration count và độ dài kết quả rõ ràng, đồng thời quyết định **quy tắc biến đổi `char[]` thành byte/Unicode** theo provider và dữ liệu lịch sử. Java `SecureRandom` là API phù hợp; không thay bằng `java.util.Random` hoặc cố định seed.

### Go: `crypto/rand.Read`

```go
package main

import (
    "crypto/rand"
    "encoding/base64"
    "fmt"
)

func newSalt() ([]byte, error) {
    salt := make([]byte, 16)
    if _, err := rand.Read(salt); err != nil {
        return nil, err // Không fallback sang math/rand.
    }
    return salt, nil
}

func main() {
    salt, err := newSalt()
    if err != nil {
        panic("secure random unavailable")
    }
    fmt.Println("Salt demo:", base64.StdEncoding.EncodeToString(salt))
}
```

Với `golang.org/x/crypto/argon2.IDKey` hay `scrypt.Key`, ứng dụng thường truyền salt byte và params vào hàm. Không tự nối salt với password thành một chuỗi không có trong API. Kiểm tra lỗi từ `rand.Read`; khi nguồn ngẫu nhiên an toàn không sẵn có, **không sinh verifier bằng nguồn yếu**.

## 12. Salt nên được lưu ở đâu và dưới định dạng nào?

**Salt không cần bí mật**, vì vậy vị trí thông thường là **cùng bản ghi password verifier**. Bản ghi còn cần thuật toán, tham số work factor và metadata tiền xử lý đầu vào để một phiên đăng nhập trong tương lai có thể tái tạo đúng phép KDF.

Hai hướng lưu phổ biến:

| Hướng | Cấu trúc | Ưu điểm | Lưu ý |
| --- | --- | --- | --- |
| **Verifier tự mô tả** | Ví dụ Argon2id PHC, bcrypt modular crypt format | Ít nguy cơ quên salt/params, API cấp cao verify trực tiếp | Cần parser/allowlist định dạng, không cho client chọn algorithm |
| **Các trường riêng** | `algorithm`, `salt`, `params`, `derived_hash`, `input_policy` | Phù hợp adapter KDF tự quản và migration | Phải version hóa, kiểm soát encoding, đọc/ghi nhất quán |

Ví dụ một bản ghi minh họa:

```json
{
  "algorithm": "scrypt",
  "format_version": 1,
  "input_policy": "utf8-nfc-v1",
  "n": 16384,
  "r": 8,
  "p": 1,
  "derived_key_len": 32,
  "salt_b64": "<base64-of-random-16-bytes>",
  "derived_key_b64": "<base64-of-derived-32-bytes>"
}
```

Các giá trị `<...>` là **ký hiệu minh họa**, không phải chuỗi Base64 thực. Trong hệ thống thật, cần validate Base64 và chiều dài sau giải mã, kiểm tra algorithm/params và input policy theo allowlist **trước khi chạy KDF**.

### Base64/hex không phải cơ chế tăng độ mạnh

```text
Salt gốc:       16 byte ngẫu nhiên (128 bit entropy)
Biểu diễn hex:  32 ký tự ASCII
Biểu diễn b64:  khoảng 24 ký tự có thể gồm padding
Salt giải mã:   vẫn chính 16 byte ban đầu
```

Không truyền chuỗi Base64 **chưa giải mã** vào `hashlib.scrypt(..., salt=...)` nếu hệ thống tạo verifier ban đầu từ salt byte. Làm vậy sẽ thay đổi đầu vào KDF và khiến verify không khớp. Ngược lại, có một số giao thức lưu salt dạng chuỗi text và chủ ý dùng chính byte text đó; khi đó phải **ghi rõ format lịch sử**, không tự chuyển đổi vì thấy “Base64 có vẻ đúng hơn”.

**Đừng biến salt thành bí mật bằng cách giữ trong config global.** Một salt chung cho mọi user không đáp ứng mục tiêu riêng hóa mỗi verifier; cần salt gắn với record hoặc một định dạng tự mô tả tương đương.

## 13. Ví dụ end-to-end: cấp và xác minh scrypt verifier có salt riêng

Ví dụ sau cho thấy vòng đời tối thiểu: nhận mật khẩu Unicode, áp chính sách NFC, sinh salt ngẫu nhiên, gọi scrypt, lưu metadata; lúc xác minh đọc **chính salt đã lưu**, kiểm tra cấu trúc/params rồi so derived key bằng hàm so sánh thích hợp.

Đoạn mã là **bài thực hành API**, không phải một lớp authentication production hoàn chỉnh: chưa bao gồm rate limiting, MFA, blocklist, repository transaction hoặc dispatch legacy. Tham số `N=2^14,r=8,p=1` được chọn để trình bày dễ chạy trong môi trường học, **không phải khuyến nghị cost production**.

```python
from dataclasses import dataclass
import base64
import binascii
import hashlib
import hmac
import secrets
import unicodedata


ALGORITHM = "scrypt"
INPUT_POLICY = "utf8-nfc-v1"
SALT_BYTES = 16
DERIVED_BYTES = 32
LAB_N = 2**14
LAB_R = 8
LAB_P = 1
LAB_MAXMEM = 64 * 1024 * 1024
LAB_PASSWORD_BYTE_LIMIT = 4096


@dataclass(frozen=True, repr=False)
class ScryptCredential:
    algorithm: str
    input_policy: str
    n: int
    r: int
    p: int
    salt_b64: str
    hash_b64: str


def _password_bytes(value: str) -> bytes:
    if not isinstance(value, str):
        raise ValueError("invalid password input")
    # Chuỗi raw quá lớn không được đi sâu vào KDF.
    raw = value.encode("utf-8", errors="strict")
    if len(raw) > LAB_PASSWORD_BYTE_LIMIT:
        raise ValueError("input too large")
    normalized = unicodedata.normalize("NFC", value)
    data = normalized.encode("utf-8", errors="strict")
    if len(data) > LAB_PASSWORD_BYTE_LIMIT:
        raise ValueError("normalized input too large")
    return data


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def create_scrypt_credential(password: str) -> ScryptCredential:
    prepared = _password_bytes(password)
    salt = secrets.token_bytes(SALT_BYTES)
    derived = hashlib.scrypt(
        prepared,
        salt=salt,
        n=LAB_N,
        r=LAB_R,
        p=LAB_P,
        dklen=DERIVED_BYTES,
        maxmem=LAB_MAXMEM,
    )
    return ScryptCredential(
        algorithm=ALGORITHM,
        input_policy=INPUT_POLICY,
        n=LAB_N,
        r=LAB_R,
        p=LAB_P,
        salt_b64=_b64(salt),
        hash_b64=_b64(derived),
    )


def verify_scrypt_credential(
    password: str, record: ScryptCredential
) -> bool:
    # Chỉ chấp nhận policy/format đã được phục vụ có chủ đích.
    # LAB yêu cầu params đúng như khi tạo; production cần allowlist
    # cho từng phiên bản/legacy với budget KDF trước khi tính.
    if (
        record.algorithm != ALGORITHM
        or record.input_policy != INPUT_POLICY
        or (record.n, record.r, record.p) != (LAB_N, LAB_R, LAB_P)
    ):
        return False
    if len(record.salt_b64) > 128 or len(record.hash_b64) > 128:
        return False

    try:
        salt = base64.b64decode(record.salt_b64, validate=True)
        expected = base64.b64decode(record.hash_b64, validate=True)
        candidate_bytes = _password_bytes(password)
    except (ValueError, UnicodeError, binascii.Error, TypeError):
        return False

    if len(salt) != SALT_BYTES or len(expected) != DERIVED_BYTES:
        return False

    try:
        actual = hashlib.scrypt(
            candidate_bytes,
            salt=salt,  # Salt đọc từ DB, KHÔNG sinh mới!
            n=record.n,
            r=record.r,
            p=record.p,
            dklen=len(expected),
            maxmem=LAB_MAXMEM,
        )
    except (ValueError, MemoryError):
        # Phân loại lỗi thư viện/hạ tầng trong telemetry nội bộ.
        return False

    return hmac.compare_digest(actual, expected)


first = create_scrypt_credential("LongPassword-\u00e9-ForLab")
second = create_scrypt_credential("LongPassword-\u00e9-ForLab")
assert first.salt_b64 != second.salt_b64
assert first.hash_b64 != second.hash_b64
assert verify_scrypt_credential("LongPassword-e\u0301-ForLab", first)
assert not verify_scrypt_credential("wrong-password", first)
```

### Các điểm không được bỏ qua

1. `create_scrypt_credential()` chỉ được gọi khi **đã đủ quyền tạo hoặc thay mật khẩu**; kết quả không tự cấp session.
2. `secrets.token_bytes(16)` chỉ chạy lúc **tạo verifier mới**. `verify_scrypt_credential()` phải dùng `salt_b64` đã lưu, sau khi giải mã và validate.
3. `hashlib.scrypt` xử lý **byte**, do đó Unicode normalization là một **hợp đồng ứng dụng**. Không tự thay `input_policy` của verifier legacy mà không rehash đúng cách.
4. Cấu hình LAB không phải mức tối thiểu sản phẩm. Production cần tham số cập nhật theo khuyến nghị bảo mật và benchmark, thay giá trị cố định bằng **allowlist được quản lý**.
5. `hmac.compare_digest` giảm rủi ro thời gian so sánh phụ thuộc nội dung; không biến toàn bộ endpoint thành “constant-time” vì DB, KDF và request lifecycle vẫn tạo khác biệt.
6. Demo trả `False` cho cả password sai lẫn lỗi cấu trúc/lỗi thư viện. Production nên có **result type nội bộ** để phân biệt các tình huống, dù phản hồi cho khách chưa xác thực có thể chung.
7. Không log `repr(record)`, plaintext password hoặc toàn bộ derived hash; trong production còn cần phân quyền DB và bảo vệ backup.

## 14. Tại sao verify phải dùng lại salt và work factor đã lưu?

Nguyên tắc xác minh là:

\[
\operatorname{KDF}(\text{candidate},\ \text{stored salt},\ \text{stored params})
\stackrel{?}{=}\text{stored derived hash}
\]

**Không được**:

```python
# SAI: gọi salt mới mỗi lần verify sẽ tạo kết quả khác.
candidate_salt = secrets.token_bytes(16)
candidate_key = hashlib.pbkdf2_hmac(
    "sha256",
    password_bytes,
    candidate_salt,
    600_000,
    dklen=32,
)
matches = hmac.compare_digest(candidate_key, stored_derived_key)
```

Ngay cả khi password đúng, salt ngẫu nhiên mới làm derived key khác với lần ghi DB gần như chắc chắn. Trong trường hợp dùng `PasswordHasher.hash(candidate)` để tạo một chuỗi PHC mới rồi so với PHC đã lưu, **salt và metadata khác** làm phép so sánh chuỗi vô nghĩa.

```mermaid
flowchart TD
    A[Đăng ký hoặc đổi password] --> B[Sinh salt MỚI bằng CSPRNG]
    B --> C[Password KDF với salt + cost hiện hành]
    C --> D[(Lưu algorithm + salt + cost + hash)]
    E[Đăng nhập: nhận candidate] --> F[Đọc verifier ĐÃ LƯU]
    D --> F
    F --> G[Validate format và ngân sách cost]
    G --> H[Áp đúng input policy và dùng salt cũ]
    H --> I[Verify bằng KDF từ stored params]
    I --> J{Password khớp?}
    J -->|Không| K[Từ chối, không thay verifier]
    J -->|Có| L[Kiểm tra account state, MFA, cấp quyền theo policy]
```

KDF không tự quyết định **quyền đăng nhập**; kết quả password khớp chỉ là một phần của luồng authentication. Ngoài ra, việc đọc salt cùng hash từ database **không có nghĩa tin mọi byte tùy ý**: phải kiểm soát parser, thuật toán, cost và giới hạn tài nguyên trước khi gọi KDF.

## 15. Tạo salt trong đăng ký, đổi mật khẩu và reset

API tạo salt nằm trong **vòng đời credential** chứ không chỉ trong màn hình đăng ký:

| Luồng | Bước tạo salt | Điều kiện bắt buộc xung quanh |
| --- | --- | --- |
| **Register** | Khi hash password ứng viên đã qua policy | UNIQUE account identifier, rate limit, không lưu plaintext |
| **Change password** | Khi tạo verifier cho password mới | Reauthentication/MFA, verify password cũ nếu policy cần, CAS/transaction |
| **Reset password** | Khi người dùng đặt password mới sau recovery | Token/grant đúng account/purpose/TTL, tiêu thụ một lần |
| **Forced password change** | Khi sinh verifier cho **password mới**, không rehash password đã lộ rồi xóa cờ | Proof độc lập với password bị lộ, trạng thái hạn chế, xử lý session |
| **Login lazy rehash** | Sau **verify thành công**, khi nâng algorithm/cost | Dùng mật khẩu đã xác minh, CAS chống ghi đè, không giả thành user-initiated change |
| **Temporary password** | Khi sinh password tạm bằng CSPRNG rồi hash lưu | Expiry, restricted grant, thu hồi temp credential sau hoàn tất |

```mermaid
flowchart TD
    A[Change password / Reset / Rehash] --> B{Đã có bằng chứng hợp lệ?}
    B -->|Không| X[Không được thay verifier]
    B -->|Có| C[Kiểm tra password policy và input format]
    C --> D[Chọn algorithm/cost theo policy hiện hành]
    D --> E[Tạo salt MỚI hoặc để hasher tự tạo]
    E --> F[Hash password và xây verifier mới]
    F --> G[Transaction CAS: credential/version/grant]
    G --> H{Commit thành công?}
    H -->|Không| I[Không ghi đè; kiểm tra trạng thái mới]
    H -->|Có| J[Auth epoch, session, audit và thông báo]
```

**Không đặt thao tác sinh salt bên ngoài toàn bộ luồng** theo kiểu một lần khởi động dịch vụ rồi tái sử dụng giá trị global cho mọi lần hash. Salt phải được lấy lại từ CSPRNG ở **mỗi lần tạo hash mới**, không phải ở mỗi instance/server/account.

## 16. Nâng cấp hash và migration: salt mới nhưng metadata cũ vẫn có nghĩa

Một hệ thống có thể đã lưu verifier với bcrypt, scrypt, PBKDF2 hoặc Argon2id cost thấp. **Không được cập nhật verifier cũ bằng cách thay salt, cost hoặc tên thuật toán** rồi cho rằng người dùng đã được nâng cấp.

Quy trình migration:

1. Đọc verifier cũ, thuật toán, salt/cost, input policy; validate định dạng và giới hạn tài nguyên.
2. Verify **password ứng viên** bằng chính scheme đã tạo verifier cũ.
3. Chỉ khi verify đúng, tạo verifier mới bằng thuật toán/cost hiện hành, **salt mới** và input policy dự kiến.
4. Dùng **CAS theo `credential_version`** (và trạng thái liên quan) để cập nhật verifier; không ghi đè một lần đổi/reset đang diễn ra.
5. Nếu CAS thất bại, từ bỏ rehash stale, không tự bỏ điều kiện WHERE để “cố ghi”.
6. Không đánh dấu `password_changed_at` hoặc xóa cờ buộc đổi chỉ vì **rehash cùng mật khẩu**.

Ví dụ SQL:

```sql
-- Được chạy trong transaction ngắn sau khi đã verify password đúng.
UPDATE password_credentials
SET verifier = :fresh_verifier,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND verifier = :old_verifier
RETURNING credential_version;
```

**Mỗi lần hash mới sinh salt mới**, nhưng nếu user cùng lúc đổi mật khẩu thật, CAS phải bảo vệ dữ liệu mới khỏi một luồng login rehash đã đọc thông tin cũ. Một salt tốt **không giải quyết race condition của database**.

### Không coi salt là lý do buộc đổi mật khẩu

Salt được thiết kế công khai, nên **chỉ vì attacker biết salt** không có nghĩa bắt tất cả người dùng đổi mật khẩu. Nếu **bản sao verifier DB** bị lộ, cần ứng phó sự cố theo loại thuật toán/cost, tài sản và bằng chứng. Nếu **mật khẩu rõ** đã bị lộ, rehash với salt mới không làm mật khẩu đó trở lại bí mật; cần **mật khẩu khác** cùng các biện pháp xác thực/thu hồi session phù hợp.

## 17. Salt và Unicode: byte mật khẩu phải nhất quán

Nhiều API password hashing cuối cùng hoạt động với **byte**. Hai chuỗi Unicode nhìn giống nhau có thể mã hóa UTF-8 khác nhau:

```text
Composed:   "é"     = U+00E9       -> UTF-8 C3 A9
Decomposed: "e\u0301" = U+0065 U+0301 -> UTF-8 65 CC 81
```

Nếu chính sách của ứng dụng chọn NFC, pipeline cần nhất quán:

```text
Unicode password
   -> validate input + Unicode NFC
   -> encode UTF-8
   -> KDF(password_bytes, random_salt, params) lúc tạo mới
   -> KDF(candidate_bytes, stored_salt, stored_params) lúc verify
```

**Không áp `strip()`, `lower()`, `casefold()` hay bỏ dấu ngầm cho mật khẩu.** Đó là các phép biến đổi khác NFC và có thể làm gộp những mật khẩu người dùng nghĩ là khác nhau.

Nếu verifier cũ được tạo từ **raw UTF-8** còn verifier mới dùng **NFC**, phải lưu `input_policy` cho từng bản ghi. Lúc verify cũ, dùng chính sách đã tạo nó, rồi rehash khi có password đúng. Việc “chỉ thay field input_policy từ RAW sang NFC” làm một số mật khẩu có dấu không thể xác minh.

Salt được tính là **byte ngẫu nhiên**, không được chạy Unicode normalization trên salt; không dùng email, username hoặc một chuỗi được lower-case làm “salt” thay thế CSPRNG.

## 18. Chống resource exhaustion và dữ liệu verifier bị sửa

Password KDF cố tình tốn CPU/RAM. Dù salt đã sinh đúng, hệ thống có thể bị từ chối dịch vụ nếu cho một request gây ra hàng nghìn phép Argon2id/scrypt hoặc đọc tham số `m,t,p,N,r` không bị giới hạn từ bản ghi bất thường.

Kiểm soát phải kết hợp:

| Lớp | Trách nhiệm |
| --- | --- |
| **Admission control trước KDF** | Rate limit theo IP/prefix tin cậy, attempted identifier, account, tenant/global |
| **Input size limit** | Không nhận mật khẩu hoặc verifier có kích thước không kiểm soát |
| **Verifier parser và allowlist** | Kiểm tra algorithm/version/format, salt length, derived-key length |
| **Cost limits** | Chặn `m,t,p,N,r,iterations` quá giới hạn trước khi tính |
| **Bounded KDF worker pool** | Giữ số phép KDF đồng thời trong ngân sách CPU/RAM |
| **Queue có hạn** | Không tích lũy vô hạn request; không persist plaintext password |
| **MFA và recovery policy** | Password đúng chưa đủ cấp full session, đặc biệt khi password bị lộ |
| **Telemetry tối thiểu** | Đo p95/p99, RAM peak, fail/rehash rate, không log verifier/password |

Ví dụ Argon2id dùng `memory_cost=65536 KiB` (~64 MiB) và 100 phép hash cùng lúc có thể đòi khoảng **6,25 GiB vùng nhớ làm việc** trong một pha, chưa tính overhead. Đây là phép tính minh họa, không phải benchmark; số phép chạy song song, implementation và chiến lược scheduling quyết định RAM thực tế.

**Đừng giải quyết bot bằng cách bỏ salt hoặc chuyển từ Argon2id sang SHA-256 một vòng.** Salt và work factor đóng vai trò trước offline guessing; online abuse cần rate limit, concurrency control, backpressure và MFA.

### Không nhận salt “theo ý client” để giảm entropy

Trong login thông thường, salt được lấy từ **verifier đã lưu phía server**. Nếu API cho client chọn salt tùy ý rồi bảo hệ thống verify với salt ấy, một đối tượng có thể tạo đường xác minh không tương thích, tiêu tài nguyên, hoặc tìm cách ép dùng các tham số không được cho phép. Client có thể gửi **password candidate**, không được chọn `algorithm`, `salt`, `iterations` hoặc `m,t,p` của verifier account.

Trong đăng ký, server tạo salt và verifier; kể cả khi API dùng client-side password hashing cho mục đích riêng, phải có giao thức được thiết kế rõ, không xem một digest từ client là thay thế tự động cho password hashing trên server.

## 19. Logging và xử lý sự cố API tạo salt

Vì salt **không cần bí mật**, kỹ sư đôi khi ghi toàn bộ PHC vào log để “quan sát salt”. Đây là lỗi đáng tránh: **salt + hash + cost là một verifier đủ để phục vụ việc đoán offline** nếu log bị sao chép.

| Dữ liệu | Có nên log rộng rãi không? | Lý do |
| --- | --- | --- |
| Plaintext password | **Không bao giờ** | Bí mật trực tiếp |
| Reset token / recovery code | **Không** | Có thể dùng để chiếm quyền |
| Pepper / HMAC key | **Không** | Bí mật cấp hệ thống |
| Toàn bộ PHC hoặc bcrypt hash | **Không** | Tạo thêm kho verifier có thể bị dò đoán |
| Salt đơn lẻ | Thường **không cần** | Không bí mật, nhưng không có giá trị logging đủ bù rủi ro liên kết dữ liệu |
| Mã lỗi `RNG_UNAVAILABLE` | **Có**, đã khử nhạy cảm | Theo dõi khi không sinh được salt |
| Algorithm family, policy version, thời gian KDF | Có thể, theo nguyên tắc tối thiểu | Benchmark, rollout và theo dõi migration |
| `credential_version` và correlation ID | Tùy quyền và retention | Điều tra race mà không lưu password |

### Nếu CSPRNG hoặc thư viện lỗi

Không có chiến lược fallback “không sinh salt thì dùng 16 byte `0`”. Khi API CSPRNG hoặc mật mã báo lỗi:

1. **Dừng tạo verifier**, không ghi password plaintext tạm.
2. Trả lỗi hệ thống phù hợp, **không** cấp session hoặc cho bỏ qua hash.
3. Ghi mã lỗi và correlation ID, không ghi bí mật/input.
4. Cảnh báo hạ tầng và xử lý root cause; thử lại thao tác qua luồng hợp lệ.

Tương tự, nếu verifier đã lưu có salt sai format/chiều dài, không tự thay salt bằng random mới rồi thử verify; điều đó làm mất tính đúng đắn. Phân loại dữ liệu hỏng riêng với password sai, **fail closed** và hướng tới recovery có xác thực nếu không thể sửa theo chứng cứ.

## 20. Bộ kiểm thử API tạo salt

Chỉ kiểm tra một lần rằng `salt1 != salt2` **chưa đủ** để chứng minh RNG mật mã tốt, nhưng là một test hợp lý cho vòng đời API. Kết hợp test deterministic về format/behavior, integration với DB và kiểm thử tải.

### Kiểm thử unit với CSPRNG và verifier

```python
import secrets


def test_salt_length_and_distinct_instances():
    a = secrets.token_bytes(16)
    b = secrets.token_bytes(16)
    assert isinstance(a, bytes)
    assert len(a) == len(b) == 16
    # Xác suất trùng cực nhỏ, không phải chứng minh chất lượng RNG.
    assert a != b


def test_scrypt_uses_stored_salt():
    rec = create_scrypt_credential("Correct-Passphrase-\u00e9")
    assert verify_scrypt_credential("Correct-Passphrase-e\u0301", rec)
    assert not verify_scrypt_credential("Wrong-Passphrase", rec)


def test_scrypt_two_hashes_have_different_salts():
    first = create_scrypt_credential("same-password-demo")
    second = create_scrypt_credential("same-password-demo")
    assert first.salt_b64 != second.salt_b64
    assert first.hash_b64 != second.hash_b64


def test_bad_record_is_not_authenticated():
    rec = create_scrypt_credential("correct-demo")
    corrupt = ScryptCredential(
        algorithm=rec.algorithm,
        input_policy=rec.input_policy,
        n=rec.n,
        r=rec.r,
        p=rec.p,
        salt_b64="not valid base64 ?",
        hash_b64=rec.hash_b64,
    )
    assert not verify_scrypt_credential("correct-demo", corrupt)
```

**Test dùng dữ liệu tổng hợp**; không đưa mật khẩu người dùng hoặc cả verifier production vào CI log. Test “khác salt” mang xác suất cực thấp có thể trùng; để đánh giá RNG thật cần tin API CSPRNG đã được kiểm chứng và kiểm tra vận hành hệ điều hành/thư viện, **không kiểm chứng entropy bằng vài lần sinh**.

### Bảng test theo vòng đời

```text
01. Register user A -> CSPRNG salt A, verifier A, không lưu plaintext.
02. Register user B cùng password -> CSPRNG salt B, verifier B khác.
03. Verify user A đúng password -> dùng salt A đã lưu, MATCH.
04. Verify user A sai password -> MISMATCH, không cập nhật salt.
05. Reset password có grant hợp lệ -> sinh salt mới, verifier mới.
06. Reset không có grant đúng purpose -> không tạo/cập nhật verifier.
07. Change password đúng quyền -> hash trước DB, cập nhật CAS.
08. Login rehash cost mới -> salt mới, không đổi password_changed_at.
09. Login rehash gặp password change đồng thời -> CAS fail, không overwrite.
10. Salt CSPRNG unavailable -> không fallback timestamp/PRNG thường.
11. PHC malformed -> fail closed, không tự sinh salt để sửa.
12. PHC cost cực lớn -> từ chối trước KDF, tránh OOM.
13. Scrypt params N/r/p vượt giới hạn -> fail closed.
14. PBKDF2 iterations sai/thiếu -> fail closed hoặc adapter legacy có kiểm soát.
15. Bcrypt hash dùng gensalt đúng format -> checkpw verify với hash đã lưu.
16. Raw salt bytes được Base64 encode/decode -> byte không thay đổi.
17. Cùng password NFC composed/decomposed -> verify theo input_policy.
18. Record legacy raw được verify -> rehash mới theo policy khi hợp lệ.
19. Identifier không tồn tại -> không lộ account qua response/timing dễ đoán.
20. Rate limit trước KDF -> không cho spam gây hàng nghìn phép hash.
21. Worker KDF vượt concurrency -> throttle/bounded queue, không OOM.
22. Client gửi algorithm/salt tùy ý -> không thay được stored verifier.
23. Full verifier, salt+derived hash, password trong log -> không xuất hiện.
24. Pepper secret manager lỗi -> không cho bypass pepper policy.
25. Multi-node update cost -> node khác vẫn đọc được verifier mới.
26. Token/session cũ sau password reset -> thu hồi theo policy.
```

## 21. Tình huống ứng dụng và cách chẩn đoán

### Tình huống A — Hai tài khoản có cùng hash và cùng salt

Một bảng database cho thấy hàng nghìn account cùng `salt=000000...`. Các tài khoản dùng password giống nhau tạo hash giống nhau.

**Phân tích:** rất có thể salt cố định/global hoặc nguồn ngẫu nhiên bị thay sai. Phải sửa generator và luồng tạo verifier. Với các bản ghi hiện tại, **không được đổi salt trong DB trực tiếp**; phải verify password đúng rồi rehash với salt mới hoặc reset có xác thực. Đánh giá dữ liệu lộ và mức độ cần thay password theo rủi ro.

### Tình huống B — Lỗi đăng nhập sau khi chuyển sang tạo salt mới

Đội phát triển nghĩ “salt phải luôn ngẫu nhiên” nên gọi `secrets.token_bytes(16)` ở cả bước đăng ký lẫn verify scrypt.

**Phân tích:** chỉ bước **hash mới** sinh salt. Verify đọc salt đã lưu. Tách API `create_verifier` và `verify_verifier` để khó dùng sai; thêm unit test và tích hợp record tồn tại.

### Tình huống C — Dùng byte salt vào API bcrypt `hashpw`

Developer truyền 16 byte ngẫu nhiên thô vào `bcrypt.hashpw`, API trả lỗi format.

**Phân tích:** `bcrypt.hashpw` kỳ vọng salt theo format bcrypt; dùng `bcrypt.gensalt()`. Trường salt có thể đã được mã hóa cùng cost/variant, không thay bằng một `byte[16]` tùy ý như scrypt.

### Tình huống D — Migration bcrypt sang Argon2id chỉ sửa prefix

Một script sửa chuỗi `$2b$...` thành `$argon2id$...` mà không có password gốc.

**Phân tích:** không thể chuyển KDF chỉ bằng sửa nhãn. Verify bcrypt đúng bằng salt/format cũ, rồi hash Argon2id mới với salt mới và CAS; nếu không có mật khẩu đúng, dùng quy trình reset.

### Tình huống E — Salt dài 64 ký tự nhưng có rất ít entropy

Salt được tạo từ một timestamp 13 chữ số rồi thêm 51 ký tự `0`. Người viết nghĩ chiều dài 64 ký tự là “rất mạnh”.

**Phân tích:** entropy không tăng từ phần padding cố định. Thay bằng CSPRNG đúng và độ dài byte đã đánh giá, ví dụ 16 byte random nếu profile phù hợp.

### Tình huống F — Salt bị lộ nên hệ thống hoảng loạn đổi mọi hash

Một báo cáo nói tất cả salt của DB đã bị nhìn thấy, nhưng password verifier chưa được xác định có bị lộ hay không.

**Phân tích:** salt không phải bí mật. Cần xác minh dữ liệu nào thực sự lộ, phân quyền và tình trạng hash, không tự xem “lộ salt” là lộ password. Nếu verifier DB bị sao chép, lập kế hoạch ứng phó riêng.

### Tình huống G — Node.js bị nghẽn khi nhiều request scrypt

Node sử dụng `crypto.scrypt` async với salt ngẫu nhiên đúng, nhưng một đợt credential stuffing khiến worker pool bị bão hòa.

**Phân tích:** salt đúng không giải quyết DoS. Rate limit trước KDF, giới hạn concurrent jobs, ngân sách RAM/CPU, queue, timeout và kiểm thử tải; không hạ KDF sang SHA-256.

### Tình huống H — Java/Go dùng PRNG thông thường

Đội phát triển dùng `java.util.Random` hoặc `math/rand` vì cũng tạo “số ngẫu nhiên”.

**Phân tích:** bộ phát ngẫu nhiên thống kê không được thiết kế làm nguồn bí mật mật mã. Chuyển sang `SecureRandom`/`crypto/rand` và không tự hard-code seed.

### Tình huống I — Đổi cách chuẩn hóa Unicode khiến login cũ sai

Verifier lịch sử dùng raw UTF-8. Hệ thống mới áp NFC trước verify mà không lưu metadata và không rehash.

**Phân tích:** salt có thể vẫn đúng, nhưng **password bytes** đã đổi. Lưu per-record input policy, verify bằng rule cũ và migrate an toàn sau khi có password đúng, không thử mọi normalization tùy tiện.

### Tình huống J — Kẻ tấn công sửa cost trong verifier

Một bản ghi Argon2id có `m` cực lớn. Login gọi thư viện trực tiếp, cố cấp phát lượng RAM bất thường.

**Phân tích:** kiểm tra thuật toán/format/cost/chiều dài salt và hash **trước KDF**. Fail closed, điều tra quyền ghi DB và cung cấp đường recovery phù hợp; không sinh salt mới rồi bỏ qua lỗi.

### Tình huống K — Tài khoản bị lộ password rõ, chỉ đổi salt

Một mật khẩu đã xuất hiện công khai. Kỹ sư tạo salt mới rồi rehash cùng mật khẩu, cho rằng “đã an toàn lại”.

**Phân tích:** người tấn công vẫn biết cùng bí mật và có thể thử trực tiếp. Yêu cầu **mật khẩu mới khác**, bằng chứng đổi đủ mạnh, kiểm tra blocklist và đánh giá/session revocation; salt mới chỉ bảo đảm verifier mới được cá thể hóa.

## 22. Bảng kiểm trước khi triển khai

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Có dùng password KDF được duyệt không? | Không tự tạo hash nhanh SHA-256 một vòng |
| API cấp cao có tự tạo salt chưa? | Không tự nối/sinh salt không cần thiết với `PasswordHasher.hash` |
| API cấp thấp có nhận salt byte chuẩn không? | `hashlib.scrypt`/`pbkdf2_hmac` dùng `secrets.token_bytes` |
| Bcrypt có dùng `gensalt()` đúng format không? | `hashpw()` và `checkpw()` chạy với stored hash |
| Salt có được tạo từ CSPRNG không? | Không timestamp, ID, `random` hoặc `Math.random` |
| Mỗi verifier mới có salt mới không? | Register/change/reset/rehash không dùng chung global salt |
| Salt có độ dài theo chuẩn/profile không? | Ví dụ 16 byte random; không đánh đồng char length/entropy |
| Salt/params/algorithm có lưu đủ để verify không? | PHC hoặc schema/version có định dạng rõ |
| Login có dùng lại salt/cost đã lưu không? | Không tạo salt mới khi verify |
| Input Unicode/UTF-8 policy có nhất quán không? | Không trim/casefold ngoài policy, có migration legacy |
| Có kiểm tra parser, base64, format và resource limits không? | KDF không nhận `m,N,iterations` bất thường |
| Có giới hạn rate/KDF concurrency không? | Chống brute force online và KDF DoS |
| Có tách pepper và salt không? | Pepper ngoài DB nếu dùng, salt vẫn riêng mỗi hash |
| Có tránh lưu/log plaintext hoặc full verifier không? | DB ACL, secret hygiene và backup phù hợp |
| Có phân biệt password mismatch với verifier lỗi không? | Fail closed và giám sát mã lỗi riêng |
| Rehash có dựa trên verify đúng không? | Không sửa metadata hash cũ trực tiếp |
| Rehash có CAS/credential version không? | Không ghi đè lần đổi password mới |
| Có kiểm tra reset/recovery rights trước đổi verifier không? | Grant account/purpose/TTL, tiêu thụ một lần |
| Có kiểm thử hai account cùng password không? | Hash khác salt, từng record vẫn verify đúng |
| Có kiểm thử lỗi CSPRNG và dependency không? | Không fallback PRNG yếu/hash nhanh, xử lý lỗi an toàn |
| Có bao phủ multi-language/multi-node không? | Format/cost và chính sách byte tương thích |

## 23. Ghi nhớ

- **Salt là đầu vào công khai, riêng cho mỗi password verifier**, không phải pepper hay khóa mã hóa. Nó chống precomputation chung và giảm rò rỉ quan hệ giữa các bản ghi, **không tự chặn đoán offline hoặc bot online**.
- **Đúng API, đúng trách nhiệm:** `argon2-cffi.PasswordHasher.hash()` và `bcrypt.gensalt()` hỗ trợ sinh salt theo format riêng; `hashlib.scrypt`, `hashlib.pbkdf2_hmac` và nhiều API cấp thấp cần ứng dụng **tự cấp salt CSPRNG**.
- **Dùng API ngẫu nhiên mật mã:** Python `secrets.token_bytes`, Node `crypto.randomBytes`, Java `SecureRandom`, Go `crypto/rand`. Không dùng timestamp, PRNG thường hoặc salt global.
- **Salt nên được sinh khi tạo verifier mới và lưu cùng thuật toán/cost/hash**. Verify luôn dùng lại salt đã lưu; sinh salt mới ở bước verify là sai.
- **Độ dài không đồng nghĩa entropy.** 16 byte ngẫu nhiên mang 128 bit entropy; chuyển sang Base64/hex không tăng lượng entropy.
- **Không bỏ password KDF:** vẫn dùng Argon2id/scrypt/bcrypt/PBKDF2 với salt và work factor được đánh giá; lưu plaintext, SHA-256 một vòng và prehash tự chế đều không phải giải pháp.
- **Luôn kiểm tra format/cost trước KDF và giới hạn tải**, bảo vệ login bằng rate limiting/MFA, không cho client chọn algorithm/salt để thay verifier server.
- **Nâng cấp hash sau verify đúng và CAS**, sinh salt mới nhưng không xóa trạng thái forced change hay ghi đè password vừa được thay; password đã lộ rõ phải được **thay bằng password mới**, không chỉ đổi salt.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): salt, pepper, Argon2id/scrypt/bcrypt/PBKDF2, work factor, lưu verifier và rehash.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu verifier, salt, password KDF và bảo vệ luồng xác thực.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): cấu trúc Argon2, salt và memory-hard parameters.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): salt, `N,r,p` và yêu cầu hàm dẫn xuất khóa.
- [RFC 8018 — PKCS #5 Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, salt và iteration count.
- [Python — secrets](https://docs.python.org/3/library/secrets.html): CSPRNG, `token_bytes()` và API tạo token/bí mật.
- [Python — hashlib](https://docs.python.org/3/library/hashlib.html): `scrypt()` và `pbkdf2_hmac()`, tham số salt.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): tự sinh salt, PHC hash và xác minh Argon2id.
- [pyca/bcrypt — Python bcrypt](https://github.com/pyca/bcrypt): `gensalt()`, `hashpw()` và `checkpw()`.
- [Node.js — Crypto](https://nodejs.org/api/crypto.html): `randomBytes()`, `scrypt()`, `timingSafeEqual()`.
- [Java — SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html): nguồn ngẫu nhiên mật mã cho salt byte.
- [Go — crypto/rand](https://pkg.go.dev/crypto/rand): nguồn byte ngẫu nhiên an toàn cho API mật mã Go.
- [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/): NFC và normalization cho input password Unicode khi policy quy định.
