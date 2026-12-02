# Định cấu hình tham số

**Định cấu hình tham số** trong password hashing là việc chọn, lưu, áp dụng, giám sát và nâng cấp **thuật toán dẫn xuất mật khẩu (password KDF) cùng mức chi phí tính toán** phù hợp với ứng dụng. Một bản triển khai chỉ gọi đúng hàm `hash()` hoặc `verify()` vẫn có thể không an toàn nếu đặt cost quá thấp, cấp phát RAM quá lớn khi nhiều request đồng thời, tạo salt sai, không lưu metadata của hash hoặc để tham số do client điều khiển.

Bài thuộc chương **Cài đặt ứng dụng** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Phạm vi module là lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, phân biệt password hashing một chiều với mã hóa có thể giải mã, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt riêng, hiệu chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **cấu hình có thể vận hành được**: từ một policy cho bản ghi mới đến cách xác minh bản ghi lịch sử, đo độ trễ/RAM và xử lý thay đổi khi hệ thống tăng tải.

> **Nguyên tắc:** chọn một **chính sách hash hiện hành** đã được benchmark; mỗi password record phải mang đủ **thuật toán, phiên bản, salt và tham số** để xác minh về sau. Thư viện tạo salt bằng CSPRNG; verifier sử dụng **metadata đã lưu**, không thay bằng cost mặc định mới. Mọi tham số phải được validate và giới hạn tài nguyên; chỉ nâng cấp hash **sau khi mật khẩu đã được xác minh thành công**.

## 1. Vì sao cấu hình password KDF là quyết định bảo mật?

Mật khẩu do con người chọn thường không phân bố ngẫu nhiên đều. Khi một database chứa password hash bị đánh cắp, kẻ tấn công có thể thực hiện phép thử:

```text
Ứng viên mật khẩu -> password KDF(salt, params) -> so với hash đã lấy
       |
       +-- Sai -> thử ứng viên khác
       +-- Đúng -> biết hoặc đoán được một bí mật xác thực
```

Đối tượng tấn công chạy thử **ngoại tuyến** trên thiết bị của họ, không cần gửi request đến server của bạn. Rate limiting ở API **không** làm những phép thử này chậm lại. Password KDF được thiết kế để làm mỗi ứng viên tốn công việc hơn một hàm băm nhanh như `SHA-256(password)`.

Tuy nhiên, cost cũng tác động lên server hợp lệ: mỗi lần đăng nhập cần thực hiện phép KDF với **tham số của bản ghi cần xác minh**. Nếu tăng cost không tính tới năng lực phần cứng, bot có thể gây **DoS** bằng cách yêu cầu xác minh hàng loạt. Vì vậy:

- **Cost quá thấp:** bản dump password hash dễ bị đoán nhanh hơn.
- **Cost quá cao:** server tốn CPU/RAM, độ trễ đăng nhập và chi phí hạ tầng tăng; nguy cơ quá tải khi nhiều request đồng thời.
- **Cost không nhất quán:** một số tài khoản còn dùng cấu hình cũ yếu, verifier phải hỗ trợ đúng lịch sử.
- **Cost do client chọn:** attacker có thể yêu cầu mức chi phí gây cạn tài nguyên, hoặc yêu cầu thuật toán yếu.
- **Thiếu metadata:** khi thay cấu hình mặc định, server không còn cách xác minh chắc chắn những hash được tạo theo profile cũ.

### Hai hướng tấn công phải phân biệt

| Mối đe dọa | Cơ chế chính cần dùng | Vai trò của tham số KDF |
| --- | --- | --- |
| **Dò đoán ngoại tuyến sau khi lộ DB** | Password KDF chuyên dụng, salt riêng, mật khẩu đủ khó đoán | Trực tiếp quyết định công việc trên mỗi ứng viên |
| **Credential stuffing/brute force qua login** | Rate limiting, MFA/passkey, phát hiện bất thường, lỗi công khai chung | Cost tạo thêm chi phí cho server, không thay rate limit |
| **KDF exhaustion/DoS** | Kiểm tra tham số, giới hạn concurrency, admission control | Cần chặn tham số nguy hiểm và lượng công việc đồng thời |
| **Rò plaintext/pepper trong runtime** | Quản lý secret, log redaction, OS hardening | Cost cao không xóa plaintext hoặc bảo vệ pepper đã lộ |
| **Phishing/session hijack** | MFA kháng phishing, bảo vệ phiên và khôi phục | KDF không trực tiếp chống phishing |

**Password hash không phải encryption:** không có thao tác “giải mã” để lấy lại mật khẩu cũ, bất kể tăng hay giảm cost. Khi đổi policy, hệ thống cần mật khẩu do người dùng vừa nhập đúng hoặc phải dùng quy trình đặt lại mật khẩu an toàn.

## 2. Phân biệt thuật toán, tham số, salt, pepper và output

Trước khi viết file cấu hình, cần xác định ý nghĩa của từng phần:

| Thành phần | Ví dụ | Có bí mật không? | Vai trò |
| --- | --- | --- | --- |
| **Thuật toán/scheme** | `argon2id`, `bcrypt`, `scrypt`, `pbkdf2-hmac-sha256` | Không | Xác định cơ chế dẫn xuất mật khẩu |
| **Phiên bản thuật toán** | Argon2 `v=19` trong PHC | Không | Đảm bảo dùng cùng quy tắc phiên bản khi verify |
| **Cost parameters** | Argon2 `m,t,p`; bcrypt `cost`; scrypt `N,r,p`; PBKDF2 `iterations` | Không | Điều khiển chi phí tính toán và/hoặc bộ nhớ |
| **Salt** | Chuỗi byte ngẫu nhiên riêng theo bản ghi | **Không** | Tránh các bản ghi cùng password tạo cùng hash và hạn chế tiền tính |
| **Derived tag/digest** | Đầu ra KDF được lưu | Không phải plaintext nhưng rất nhạy cảm | Giá trị dùng để xác minh ứng viên |
| **Pepper**, nếu có | Secret trong KMS/HSM/secret manager | **Có** | Lớp bảo vệ bổ sung theo sơ đồ đã thiết kế |
| **Encoding profile** | `unicode-nfc-utf8-v1` | Không | Xác định cách chuyển password Unicode sang bytes |
| **Policy version** | `password-hash-policy-v4` | Không | Ghi nhận cấu hình sinh hash mới và quyết định rehash |

Salt phải được sinh bằng **CSPRNG**, đủ dài theo policy và khác nhau với xác suất rất cao giữa các bản ghi. Nếu dùng API cấp cao của thư viện, nên để thư viện tự tạo salt; nếu dùng API cấp thấp, sinh bằng primitive an toàn như `secrets.token_bytes()`. **Không dùng username, timestamp, IP hoặc mật khẩu làm salt**, và không tái sử dụng một salt hằng cho mọi tài khoản.

**Pepper không phải salt và không phải tham số công khai.** Không ghi pepper trong PHC, database, log hoặc file cấu hình công khai. Nếu cần hỗ trợ xoay pepper, dùng một key ID/phiên bản không bí mật và logic quản lý secret phía server, có kế hoạch bảo vệ/khôi phục khi KMS mất kết nối. Không tự tạo sơ đồ trộn pepper vào mật khẩu mà thiếu thiết kế và đánh giá.

## 3. Lựa chọn thuật toán cho ứng dụng

Bốn password KDF thường được nhắc tới không dùng cùng một hệ tham số:

| Thuật toán | Tham số cấu hình chính | Tài nguyên đặc trưng | Điểm cần chú ý |
| --- | --- | --- | --- |
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism`, `hash_len`, `salt_len` | Bộ nhớ và CPU; có khả năng memory-hard | Cân đối RAM mỗi verify, số pass và song song |
| **bcrypt** | `cost`/`rounds`, salt từ `gensalt` | Chủ yếu công việc CPU tăng theo cost | Nhiều triển khai có giới hạn **72 byte** mật khẩu; kiểm tra legacy |
| **scrypt** | `N`/`n`, `r`, `p`, `dklen`, ngân sách `maxmem` của API | Memory-hard với chi phí ~`128 × N × r` byte làm việc cơ bản | `N` thường là lũy thừa hai; validation/budget đặc biệt quan trọng |
| **PBKDF2** | PRF (ví dụ HMAC-SHA-256), `iterations`, `dklen`, salt | Chủ yếu tính toán HMAC lặp lại | Không memory-hard như Argon2id; có thể phù hợp yêu cầu tương thích/tuân thủ |

**Argon2id** thường phù hợp với bản triển khai mới khi thư viện được bảo trì và hạ tầng cho phép dùng bộ nhớ có kiểm soát. **scrypt** cũng có tính memory-hard. **bcrypt** phổ biến trong hệ thống đã triển khai, nhưng cần quan tâm giới hạn độ dài byte và lịch sử thư viện. **PBKDF2-HMAC** có vai trò trong nhiều môi trường tương thích hoặc yêu cầu tuân thủ, dù không có đặc tính memory-hard như Argon2id/scrypt.

Lựa chọn không nên dựa duy nhất vào “thuật toán nhanh nhất” hoặc “con số iteration lớn nhất”. Các tham số **khác đơn vị và mô hình chi phí**, vì vậy không thể so trực tiếp `Argon2 t=3` với `PBKDF2 iterations=600000` để kết luận cái nào mạnh hơn bằng cách nhìn số.

### Không áp các giá trị minh họa như quy định chung

Các đoạn code trong bài dùng những cấu hình **minh họa để học và đo**. Không có một tập tham số đúng cho mọi phiên bản thư viện, phần cứng, mức tải, yêu cầu pháp lý hoặc mô hình đe dọa. Trước khi phát hành, cần đối chiếu hướng dẫn bảo mật/tuân thủ đang áp dụng và benchmark trên hạ tầng gần production.

## 4. Argon2id: hiểu `m`, `t` và `p` trước khi cấu hình

Định dạng encoded hash Argon2id thường có dạng PHC:

```text
$argon2id$v=19$m=65536,t=3,p=1$<base64-salt>$<base64-tag>
```

Các trường trong ví dụ:

- `argon2id`: biến thể thuật toán cần dùng.
- `v=19`: phiên bản Argon2 được mã hóa trong record, không phải cost.
- `m=65536`: ngân sách bộ nhớ Argon2, thường được biểu diễn bằng **KiB**; `65536 KiB = 64 MiB`.
- `t=3`: số lượt xử lý (*passes/time cost*) theo cách thư viện định nghĩa; tăng `t` tăng công việc.
- `p=1`: mức song song/lanes theo thuật toán; tăng `p` có thể thay đổi khả năng sử dụng luồng CPU.
- `salt`: byte salt ngẫu nhiên, thường được mã hóa Base64 trong record.
- `tag`: kết quả dẫn xuất mật khẩu để verifier đối chiếu.

**Sai lầm thường gặp:** nghĩ `p=4` nghĩa là mỗi verify tự có bốn “lượt bảo vệ độc lập”, hoặc `m=65536` là 64 MiB **mỗi lane**. Với Argon2, `memory_cost` mô tả **ngân sách tổng theo cách triển khai thuật toán**, không nên đơn giản nhân `m × p` để dự toán RAM. Đồng thời, luồng thực thi và overhead thực tế của thư viện có thể vượt vùng làm việc lý thuyết, nên phải đo trên tiến trình thật.

### Sức mạnh và tác động vận hành

| Thay đổi | Hiệu ứng mong muốn | Rủi ro nếu không đo |
| --- | --- | --- |
| Tăng `memory_cost` | Buộc mỗi phép thử dùng nhiều bộ nhớ hơn | RAM cạn khi có nhiều verify đồng thời, swapping/OOM |
| Tăng `time_cost` | Tăng công việc trên mỗi ứng viên | p95/p99 login tăng và CPU bận lâu hơn |
| Thay `parallelism` | Thay cách dùng lanes/CPU, có thể cải thiện latency trên một số máy | Tăng tranh chấp CPU dưới tải, cấu hình quá nhiều luồng |
| Tăng `salt_len` | Tăng không gian salt ngẫu nhiên | Không thay thế nhu cầu cost; metadata dài hơn |
| Tăng `hash_len` | Thay độ dài tag | Không tự làm mật khẩu yếu mạnh lên; cần thống nhất verifier |

Một điểm khởi đầu **để benchmark minh họa** có thể là `m=65536 KiB, t=3, p=1, salt_len=16 byte, hash_len=32 byte`. Đây **không phải mức tối thiểu hoặc khuyến nghị cố định** cho mọi triển khai. Ví dụ, trên máy bị giới hạn RAM và có hàng trăm request đồng thời, ngân sách 64 MiB/verify có thể không khả thi nếu không có admission control.

### Ví dụ Python `argon2-cffi`

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Policy MINH HỌA; benchmark và theo policy tổ chức trước production.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,       # KiB = 64 MiB
    parallelism=1,
    hash_len=32,             # Độ dài tag (byte).
    salt_len=16,             # Salt sinh ngẫu nhiên bởi thư viện.
    type=Type.ID,            # Argon2id.
)

encoded = hasher.hash("Mật khẩu ví dụ chỉ dùng để học")

def verify_candidate(candidate: str, stored_phc: str) -> bool:
    try:
        return bool(hasher.verify(stored_phc, candidate))
    except VerifyMismatchError:
        return False           # Sai mật khẩu.
    except (InvalidHashError, VerificationError):
        # Không công khai chi tiết lỗi format/thuật toán cho client.
        # Production: fail closed, log mã lỗi kỹ thuật an toàn.
        return False

assert verify_candidate(
    "Mật khẩu ví dụ chỉ dùng để học", encoded
)
assert not verify_candidate("sai mật khẩu", encoded)
```

**Điểm quan trọng:**

1. `hasher.hash()` **tạo salt mới** cho bản ghi mới. `hasher.verify()` đọc tham số **và salt đã mã hóa trong `stored_phc`**, không dùng `m/t/p` mặc định mới để thay thế metadata cũ.
2. `Type.ID` chọn Argon2id; không nhầm Argon2i/Argon2d và không cho client tự yêu cầu loại thuật toán tùy ý.
3. `InvalidHashError`/`VerificationError` là lỗi cần được xử lý **fail closed**, khác với điều kiện mật khẩu không khớp ở nội bộ; phản hồi công khai nên tránh lộ kiểu hash của tài khoản.
4. Mã học tập trên chưa xử lý rate limit, MFA, phiên, input-size limit, timeout và lỗi hệ thống; **không coi đây là login endpoint hoàn chỉnh**.
5. Nếu KDF dùng xử lý native/worker thread, cần thêm kiểm soát **số phép verify đồng thời** và giới hạn RAM ngoài những gì API `PasswordHasher` tự cung cấp.

## 5. bcrypt: `cost` không phải số ký tự mật khẩu

bcrypt dùng một **cost parameter** trong encoded hash, ví dụ:

```text
$2b$12$<salt-and-hash-encoded>
      ^^
      cost = 12 (minh họa)
```

Công việc bcrypt tăng **xấp xỉ theo lũy thừa hai** khi tăng cost lên một đơn vị, vì vậy đổi từ `12` sang `13` có thể làm lượng công việc mỗi phép thử **xấp xỉ gấp đôi** trong cùng điều kiện. Điều này **không có nghĩa latency luôn đúng gấp đôi** dưới mọi tải: cache, CPU, scheduler và runtime có thể ảnh hưởng.

```python
import bcrypt

def bcrypt_bytes(password: str) -> bytes:
    # Chỉ minh họa profile NFC/UTF-8 đã chọn từ đầu.
    # Hệ thống khác có thể có profile khác, cần version hóa.
    import unicodedata

    data = unicodedata.normalize("NFC", password).encode("utf-8")
    if len(data) > 72:
        raise ValueError("Password vượt chính sách bcrypt 72 byte")
    return data

def create_bcrypt_hash(password: str) -> bytes:
    return bcrypt.hashpw(
        bcrypt_bytes(password),
        bcrypt.gensalt(rounds=12),  # Giá trị minh họa.
    )

def verify_bcrypt(password: str, encoded: bytes) -> bool:
    try:
        return bcrypt.checkpw(bcrypt_bytes(password), encoded)
    except (ValueError, TypeError):
        # Lỗi định dạng/đầu vào không được biến thành login success.
        return False
```

### Giới hạn **72 byte**, không phải 72 ký tự

Nhiều triển khai bcrypt có giới hạn đầu vào lịch sử **72 byte**. Ví dụ, một emoji có thể dùng 4 byte UTF-8; 19 emoji giống nhau có thể dài 76 byte dù UI hiển thị 19 ký tự. Thư viện bcrypt cũ có thể **âm thầm cắt byte sau mốc 72**, trong khi một phiên bản mới có thể từ chối đầu vào dài.

**Không đổi ngay verifier của tất cả tài khoản cũ** sang nhánh từ chối trên rồi khiến user không thể đăng nhập. Phải xác định hành vi tạo hash lịch sử, profile Unicode/encoding, cách xử lý mật khẩu dài và kế hoạch đặt mật khẩu mới. Nếu verifier legacy chỉ chứng minh 72 byte đầu khớp, đừng mặc định **toàn bộ chuỗi ứng viên dài** đã được xác minh để nâng thành Argon2id.

Ngoài cost, cần xét prefix/version bcrypt như `$2a$`, `$2b$` hoặc biến thể lịch sử tùy thư viện. **Không ép tất cả prefix sang một giá trị mới bằng sửa chuỗi**; dùng verifier tương thích được đánh giá và quy trình nâng cấp sau xác minh.

## 6. scrypt: `N`, `r`, `p` và ngân sách bộ nhớ

Ở Python, `hashlib.scrypt()` nhận các tham số:

- `n`: tham số chi phí, thường là lũy thừa hai lớn hơn 1; tăng `n` thường tăng bộ nhớ/công việc.
- `r`: *block size* ảnh hưởng bộ nhớ/công việc.
- `p`: *parallelization parameter* ảnh hưởng công việc, không nên tự hiểu là số thread luôn được tạo đúng bằng `p`.
- `dklen`: độ dài derived key đầu ra.
- `maxmem`: giới hạn bộ nhớ theo API/triển khai, **không phải tham số sức mạnh mật mã tương đương `N/r/p`**.

Ước lượng vùng bộ nhớ chính của scrypt thường dùng:

\[
M_{\mathrm{scrypt}}\approx128\times N\times r\ \text{byte}.
\]

Ví dụ `N=2^15, r=8` tương ứng khoảng `128 × 32768 × 8 = 33,554,432 byte`, tức **32 MiB vùng làm việc chính**, chưa tính overhead. Số liệu trên **không phải giới hạn tổng RSS** của process.

### Ví dụ Python dùng record có metadata

```python
import base64
import binascii
import hashlib
import hmac
import secrets

SCRYPT_POLICY = {
    "algorithm": "scrypt",
    "n": 2**15,
    "r": 8,
    "p": 1,
    "dklen": 32,
    "maxmem": 64 * 1024 * 1024,  # Trần API minh họa.
}

def new_scrypt_record(password_bytes: bytes) -> dict:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password_bytes,
        salt=salt,
        n=SCRYPT_POLICY["n"],
        r=SCRYPT_POLICY["r"],
        p=SCRYPT_POLICY["p"],
        dklen=SCRYPT_POLICY["dklen"],
        maxmem=SCRYPT_POLICY["maxmem"],
    )
    return {
        "algorithm": "scrypt",
        "n": SCRYPT_POLICY["n"],
        "r": SCRYPT_POLICY["r"],
        "p": SCRYPT_POLICY["p"],
        "dklen": SCRYPT_POLICY["dklen"],
        "salt": base64.b64encode(salt).decode("ascii"),
        "digest": base64.b64encode(digest).decode("ascii"),
    }

def verify_scrypt(password_bytes: bytes, record: dict) -> bool:
    # Giới hạn chặt TRƯỚC khi cấp phát bộ nhớ theo record.
    if record.get("algorithm") != "scrypt":
        return False
    n, r, p, dklen = (
        record.get("n"), record.get("r"),
        record.get("p"), record.get("dklen"),
    )
    if any(type(x) is not int for x in (n, r, p, dklen)):
        return False
    if not (2**14 <= n <= 2**17 and n & (n - 1) == 0):
        return False
    if not (1 <= r <= 16 and 1 <= p <= 4 and dklen == 32):
        return False
    if 128 * n * r > 64 * 1024 * 1024:
        return False
    try:
        salt = base64.b64decode(record["salt"], validate=True)
        expected = base64.b64decode(record["digest"], validate=True)
        if len(salt) != 16 or len(expected) != dklen:
            return False
        actual = hashlib.scrypt(
            password_bytes, salt=salt,
            n=n, r=r, p=p, dklen=dklen,
            maxmem=64 * 1024 * 1024,
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, ValueError, TypeError, binascii.Error):
        return False
```

**Hạn chế của ví dụ:** các ngưỡng `n/r/p`, `maxmem`, `dklen` chỉ để minh họa **kiểm soát tài nguyên của record được chấp nhận**, không phải policy chung cho mọi hệ thống. Một số tổ hợp sát `maxmem` có thể bị thư viện từ chối do overhead; benchmark/kiểm thử trên runtime/phiên bản OpenSSL thực tế. Trong production còn cần giới hạn **kiểu/độ dài trước Base64 decode**, kích thước password, request rate, concurrency và phân loại lỗi nội bộ.

**Không lấy `n/r/p` hoặc `maxmem` từ HTTP client.** Tham số có thể được đọc từ password record đã lưu, nhưng cũng cần được xem như **dữ liệu có giới hạn**: bảng DB lỗi, migration sai hoặc bản ghi do attacker sửa có thể khiến verifier cấp phát quá mức nếu cứ tin mọi giá trị.

## 7. PBKDF2: PRF, iterations và độ dài derived key

Với PBKDF2, các thành phần tối thiểu thường gồm **PRF**, số vòng `iterations`, salt riêng và `dklen`. Ví dụ:

```text
scheme = PBKDF2-HMAC-SHA256
iterations = 600000             # MINH HỌA.
salt_len = 16 bytes
dklen = 32 bytes
text_profile = unicode-nfc-utf8-v1
```

Số vòng lặp tăng công việc mỗi lần thử, nhưng không tạo đặc tính **memory-hard** như Argon2id hoặc scrypt. Chọn PRF (ví dụ HMAC-SHA-256), xác định `iterations` theo policy đang áp dụng, và dùng so sánh đầu ra có cơ chế giảm rò timing theo byte.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

PBKDF2_ITERATIONS = 600_000       # Ví dụ minh họa.
PBKDF2_MAX_VERIFY_ITER = 2_000_000
DERIVED_KEY_LEN = 32

def new_pbkdf2_record(password_utf8: bytes) -> dict:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password_utf8,
        salt, PBKDF2_ITERATIONS, dklen=DERIVED_KEY_LEN,
    )
    return {
        "scheme": "pbkdf2-hmac-sha256",
        "iterations": PBKDF2_ITERATIONS,
        "salt": base64.b64encode(salt).decode("ascii"),
        "digest": base64.b64encode(derived).decode("ascii"),
    }

def verify_pbkdf2(password_utf8: bytes, record: dict) -> bool:
    if record.get("scheme") != "pbkdf2-hmac-sha256":
        return False
    count = record.get("iterations")
    if type(count) is not int:
        return False
    if not (100_000 <= count <= PBKDF2_MAX_VERIFY_ITER):
        return False
    try:
        salt_text = record["salt"]
        digest_text = record["digest"]
        if not isinstance(salt_text, str) or not isinstance(digest_text, str):
            return False
        if len(salt_text) > 128 or len(digest_text) > 128:
            return False
        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(digest_text, validate=True)
        if len(salt) != 16 or len(expected) != DERIVED_KEY_LEN:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password_utf8,
            salt, count, dklen=DERIVED_KEY_LEN,
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, binascii.Error):
        return False
```

### Ba lưu ý không thể bỏ qua

1. **Không dùng `SHA256(password)` trực tiếp thay PBKDF2.** Hash nhanh có chi phí thử ứng viên thấp và thường không dùng salt đúng nghĩa password KDF.
2. `hmac.compare_digest()` chỉ giảm rò rỉ **theo nội dung các byte đang so**, không biến toàn endpoint login thành constant-time; username lookup, lỗi định dạng và các KDF legacy vẫn có đường thời gian khác nhau.
3. Các cận `100000–2000000` trong code chỉ là **ví dụ về validate tham số**. Nếu có bản ghi legacy ngoài khoảng này, không tự tắt xác minh hàng loạt: cần kế hoạch verifier legacy có kiểm soát hoặc đặt lại mật khẩu. Nếu cho phép các vòng lặp cực lớn do record hỏng, có thể gây DoS.

Đối với hệ thống mới, nên ưu tiên API có hỗ trợ **định dạng encoded record, salt/iteration metadata, schema validation và verifier** được bảo trì. Code cấp thấp có ích để hiểu tham số nhưng dễ bị sai khi tự triển khai toàn bộ vòng đời.

## 8. Chính sách tạo hash mới khác với tham số của hash đã lưu

**Đây là phân biệt quan trọng nhất khi thay đổi cấu hình.**

Giả sử hôm qua hệ thống tạo hash Argon2id với `m=32768,t=3,p=1`. Hôm nay đội vận hành đổi policy sang `m=65536,t=3,p=1`. Khi người dùng đăng nhập:

1. Server lấy **record cũ** có `m=32768`.
2. Verifier dùng **tham số đã mã hóa trong record cũ** để xác minh mật khẩu ứng viên.
3. Nếu mật khẩu sai, trả lỗi chung và **không** tạo hash mới.
4. Nếu mật khẩu đúng, kiểm tra record có cần nâng lên policy hiện hành không.
5. Nếu cần, tạo **hash mới từ chính mật khẩu vừa xác minh** với salt mới và cấu hình mới.
6. Ghi hash mới bằng cập nhật có điều kiện, rồi tiếp tục MFA/phiên theo chính sách.

```mermaid
flowchart TD
    A["Đọc password record"] --> B["Chọn verifier theo scheme/profile lưu"]
    B --> C["Validate cost và cấu trúc record"]
    C --> D["Verify với salt và params CŨ"]
    D -->|Không khớp| E["Lỗi xác thực chung"]
    D -->|Khớp| F{"Cần nâng cấp policy?"}
    F -->|Không| G["Tiếp tục MFA/session"]
    F -->|Có| H["Hash lại mật khẩu ứng viên với salt và params MỚI"]
    H --> I["Conditional DB update / compare-and-swap"]
    I --> G
```

**Không tạo hash mới bằng `new_hasher.hash(candidate)` rồi so nguyên chuỗi với `stored_hash`:** salt mới làm hai chuỗi khác nhau ngay cả khi password đúng. Không cố “tăng cost” bằng cách sửa ký tự `m/t/p` trong PHC record: tag KDF được tính theo tham số cũ, sửa metadata sẽ làm verifier sai hoặc tạo bản ghi không hợp lệ.

### Ví dụ `check_needs_rehash`

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

CURRENT_POLICY = PasswordHasher(
    time_cost=3, memory_cost=65536, parallelism=1,
    hash_len=32, salt_len=16, type=Type.ID,
)

def login_verify_and_maybe_rehash(user, password, repository):
    # user.password_hash là bản ghi đã lưu và đã parse/validate.
    old_encoded = user.password_hash
    try:
        if not CURRENT_POLICY.verify(old_encoded, password):
            return False
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Record lỗi hoặc thư viện không xác minh được: fail closed.
        # Audit sự cố kỹ thuật bằng mã, không ghi plaintext/hash.
        return False

    if CURRENT_POLICY.check_needs_rehash(old_encoded):
        replacement = CURRENT_POLICY.hash(password)
        # Update có điều kiện để tránh ghi đè password reset/đổi đồng thời.
        repository.replace_hash_if_unchanged(
            user_id=user.id,
            expected_old_hash=old_encoded,
            replacement_hash=replacement,
        )
    return True  # Chỉ mới đúng yếu tố password; vẫn có thể cần MFA.
```

**Quan trọng:** đoạn trên là **pseudocode ứng dụng**: `repository.replace_hash_if_unchanged` không phải API của `argon2-cffi`. Nó cần được triển khai bằng transaction/compare-and-swap trong DB, có retry và giám sát phù hợp. Nếu bước rehash thất bại sau khi password đã xác minh, cần chính sách rõ ràng để xử lý login/telemetry mà không làm lộ plaintext; không làm mất hash cũ hoặc ghi đè thay đổi mật khẩu mới.

Mã chưa xử lý **legacy bcrypt/PBKDF2/scrypt**: cần bộ chọn verifier theo thuật toán lịch sử và chuyển đổi có kế hoạch. Không giả định `PasswordHasher.verify()` đọc được mọi định dạng hash. Thư viện có thể hỗ trợ thay đổi tham số trong cùng họ Argon2, nhưng không thể tự xác minh chuỗi bcrypt.

## 9. Thiết kế một policy cấu hình có version

Không nên rải cost của KDF thành các literal khác nhau ở signup, login, reset và background worker. Một hệ thống nên có:

- **Current policy:** dùng để tạo hash cho tài khoản mới, đổi mật khẩu và rehash được phép.
- **Accepted legacy profiles:** mô tả những định dạng/thuật toán cũ mà verifier vẫn được phép kiểm tra **trong hạn mức tài nguyên**.
- **Record metadata:** xác định chính xác thuật toán, phiên bản, salt, cost, text encoding profile và pepper key ID nếu dùng.
- **Operational guardrails:** giới hạn tổng kích thước input/record, KDF concurrency, tổng RAM, timeouts và rate limiting.
- **Policy version/audit:** cho biết lần thay đổi nào đang được áp dụng, hỗ trợ rollback/canary mà không làm hỏng password record.

Ví dụ nội dung cấu hình **minh họa**:

```yaml
password_hashing:
  current_policy: "argon2id-v3"
  policies:
    argon2id-v3:
      algorithm: "argon2id"
      time_cost: 3
      memory_cost_kib: 65536
      parallelism: 1
      salt_len_bytes: 16
      hash_len_bytes: 32
      text_profile: "unicode-nfc-utf8-v1"
  verification_guards:
    max_password_utf8_bytes: 1024
    max_encoded_record_bytes: 4096
    kdf_inflight_per_instance: 8
    request_body_limit_bytes: 8192
  legacy:
    accept_profiles:
      - "argon2id-v2"
      - "bcrypt-v1"
      - "pbkdf2-sha256-v1"
```

**Đây không phải file cần tạo cho user** và cũng không phải mẫu cấu hình chạy được trong mọi framework. Nó mô tả rõ ranh giới giữa **policy sinh mới**, **metadata của record cũ** và **guardrails vận hành**.

Các giá trị minh họa như `kdf_inflight_per_instance=8` hay `max_password_utf8_bytes=1024` cần được điều chỉnh theo tính năng, xác thực đồng thời, yêu cầu trải nghiệm và ngân sách RAM; không chọn bằng cách sao chép từ ví dụ.

### Không đặt secret vào config versioned

Pepper, khóa HMAC hoặc credential truy cập KMS **không** nên được ghi nguyên văn trong file cấu hình có thể đọc bởi đội phát triển rộng rãi hay trong mã nguồn. Cấu hình có thể chứa **tham chiếu đến secret** hoặc key ID phù hợp, còn secret được quản lý trong hệ thống phân quyền. Không log nguyên tất cả biến môi trường lúc khởi động vì có thể làm lộ secret.

## 10. Cấu hình từ biến môi trường: kiểm tra ngay khi khởi động

Để vận hành, có thể lấy một số tham số qua environment/deployment config, nhưng **phải validate ở bước khởi động**. Nếu sai, tốt hơn nên báo lỗi cấu hình và không phục vụ luồng đăng nhập theo policy không xác định, thay vì âm thầm hạ cost.

```python
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Argon2idPolicy:
    memory_kib: int
    time_cost: int
    parallelism: int
    salt_len: int
    hash_len: int

def required_int_env(name: str) -> int:
    # Không nhận số thực, số âm, chuỗi lạ hoặc giá trị mặc định âm thầm.
    raw = os.environ[name]
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 9:
        raise ValueError("Invalid integer config: " + name)
    return int(raw)

def load_policy() -> Argon2idPolicy:
    p = Argon2idPolicy(
        memory_kib=required_int_env("AUTH_ARGON2_MEMORY_KIB"),
        time_cost=required_int_env("AUTH_ARGON2_TIME_COST"),
        parallelism=required_int_env("AUTH_ARGON2_PARALLELISM"),
        salt_len=required_int_env("AUTH_ARGON2_SALT_LEN"),
        hash_len=required_int_env("AUTH_ARGON2_HASH_LEN"),
    )

    # Dải CHỈ để minh họa startup validation, không phải tiêu chuẩn.
    if not (8192 <= p.memory_kib <= 262144):
        raise ValueError("Configured memory out of validated range")
    if not (1 <= p.time_cost <= 10):
        raise ValueError("Configured time cost out of validated range")
    if not (1 <= p.parallelism <= 8):
        raise ValueError("Configured parallelism out of validated range")
    if not (16 <= p.salt_len <= 32 and 16 <= p.hash_len <= 64):
        raise ValueError("Invalid salt/hash length")
    return p

# Lỗi config phải được xử lý trong startup/deployment:
# không silently fallback sang SHA-256(password) hay cost yếu.
```

**Lưu ý:** validator không tự chứng minh cấu hình **đủ mạnh**. Một giá trị nằm trong dải code vẫn cần được kiểm định theo yêu cầu bảo mật và benchmark. Bên cạnh đó, `os.environ` không phải kho bí mật hoàn hảo, và **một số biến môi trường có thể bị đọc qua tooling/dump**; các thông số công khai của KDF không sao, nhưng pepper/khóa cần cơ chế bảo vệ riêng.

### Không cho phép client override

Các mẫu request sau đều **không được dùng để quyết định cost thực thi**:

```json
{
  "username": "user@example.test",
  "password": "example",
  "algorithm": "pbkdf2",
  "iterations": 1,
  "memory_cost": 999999999
}
```

`algorithm`, `iterations` hoặc `memory_cost` do client cung cấp không phải policy đáng tin. Server phải xác định **thuật toán/params từ record và cấu hình được quản lý**, giới hạn và xử lý dữ liệu record hợp lệ. Không vì test dễ mà cho endpoint đăng ký quyết định `rounds=1`.

## 11. Benchmark: chọn cost bằng đo lường thay vì cảm tính

Không có cách chọn tham số đáng tin chỉ bằng cách đọc một benchmark của máy khác. Môi trường khác nhau ở CPU, RAM, cgroup limit, scheduler, VM/container, CPU throttling, workload khác chạy cùng máy và mức traffic đồng thời.

### Bước 1 — Xác định yêu cầu

- **Rủi ro:** độ nhạy tài khoản, khả năng lộ database, tiêu chuẩn/chính sách áp dụng.
- **Latency budget:** thời gian hợp lý cho đăng nhập hợp lệ, p50/p95/p99, cả khi cao điểm.
- **Thông lượng:** số request đăng nhập/giây, reset/đổi mật khẩu, burst cần chịu.
- **Năng lực:** CPU cores, RAM khả dụng cho auth service, memory limit của container, cấu hình worker.
- **Rủi ro abuse:** botnet, username spray, credential stuffing, DoS vào KDF, khả năng rate limit ở edge.
- **Tính tương thích:** thuật toán legacy, password Unicode/byte length, danh sách thiết bị hay client yếu cần hỗ trợ.

### Bước 2 — Đo chi phí một phép hash và verify

Trên môi trường thử nghiệm được phép, dùng mật khẩu **giả**, tạo record với salt ngẫu nhiên, đo tạo hash và verify bằng clock monotonic. Đo riêng cả mức **cold/warm**, kiểu máy và phiên bản thư viện. Ví dụ **khung benchmark**:

```python
import statistics
import time

# Pseudocode, các hàm được truyền vào từ verifier thử nghiệm.
def measure_ms(fn, repeats: int = 20) -> dict:
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - start) * 1000)
    samples.sort()
    p95_index = min(len(samples) - 1, int(0.95 * len(samples)))
    return {
        "median_ms": statistics.median(samples),
        "p95_sample_ms": samples[p95_index],
        "max_ms": max(samples),
    }

# Chỉ truyền các operation với password giả và record test.
# Cần đo cả concurrency và RSS ở bước riêng; ví dụ chỉ đo latency.
```

**Lưu ý:** khoảng 20 mẫu chỉ cho minh họa code đo, **không đủ để khẳng định p95/p99 ổn định**. Benchmark production-grade cần warm-up, nhiều lần chạy, đo dưới tải đồng thời, công cụ đo tài nguyên, so sánh cấu hình có kiểm soát và phân tích biến động.

### Bước 3 — Đo dưới tải đồng thời

Độ trễ một phép verify đơn lẻ **không dự đoán** độ trễ khi có 50 request đến cùng lúc. Với Argon2id `memory_cost=65536 KiB`, nếu cho 16 phép chạy đồng thời, chỉ riêng ngân sách vùng làm việc đã khoảng:

\[
16\times64\,\mathrm{MiB}=1024\,\mathrm{MiB}=1\,\mathrm{GiB}.
\]

Đó chưa gồm runtime, stack, DB client, cache, bản sao KDF và overhead. Nếu mỗi node chỉ còn 1 GiB RAM trống, cho 16 phép chạy đồng thời là một thiết kế có nguy cơ cạn RAM, dù benchmark tuần tự chỉ mất một khoảng thời gian có thể chấp nhận.

**Đo:** RSS/heap, memory peak, CPU throttling, số phép KDF in-flight, queue depth, timeout, p95/p99 và số request bị từ chối đúng chính sách. Với bcrypt/PBKDF2 chủ yếu dùng CPU, cần đo tranh chấp CPU/worker; với Argon2id/scrypt cần đo đồng thời cả RAM lẫn CPU.

## 12. Tính năng lực KDF và admission control

Có thể coi mỗi phép verify như một công việc cần **giấy phép sử dụng tài nguyên**:

```text
HTTP request
    |
    v
Kiểm tra input/giới hạn request body
    |
    v
Rate limit theo source + identifier + route
    |
    v
Load record / validate scheme + params + encoding profile
    |
    v
Acquire KDF slot từ bounded semaphore/queue
    |
    +-- Hết slot / quá thời gian chờ -> từ chối có kiểm soát
    |
    v
Verify đúng KDF của record
    |
    v
Release slot trong finally
    |
    v
MFA / risk policy / session hoặc lỗi chung
```

Nếu một node có ngân sách RAM dành cho KDF là `M_budget`, mỗi phép KDF theo policy tốn khoảng `M_one`, một giới hạn sơ bộ:

\[
N_{\mathrm{concurrent}}\leq
\left\lfloor \frac{M_{\mathrm{budget}}}{M_{\mathrm{one}}+\mathrm{overhead}} \right\rfloor .
\]

**Đây chỉ là mô hình ước lượng**, phải đo RSS/thực tế. Không cộng hết RAM host vào ngân sách KDF; OS, application heap, database connections, TLS, caches và các worker khác vẫn cần tài nguyên. Khi nhiều instance dùng chung máy, ngân sách phải tính theo **tổng container/process**, không chỉ từng process.

### Vì sao phải rate limit **trước KDF**?

Nếu hệ thống chỉ ghi nhận “quá nhiều request” sau khi đã chạy Argon2id, bot đã buộc máy chủ tiêu tốn RAM/CPU trước khi bị chặn. Có thể áp nhiều tầng:

1. **Edge/API gateway:** hạn mức rẻ theo tín hiệu nguồn, kích thước body và burst.
2. **Auth service:** hạn mức theo identifier đã chuẩn hóa, hành vi và policy tài khoản, tránh account enumeration.
3. **KDF admission control:** trần số việc nặng đang thực thi; bounded queue và timeout.
4. **Security controls:** MFA/passkey, giám sát credential stuffing, cảnh báo bất thường.

Đối với username không tồn tại, việc bỏ qua KDF có thể tạo **chênh lệch timing**; dummy hash là một hướng giảm chênh lệch nhưng cũng tiêu tốn tài nguyên và phải qua cùng admission control. Không tuyên bố toàn endpoint “constant-time” chỉ vì so byte bằng `hmac.compare_digest`.

## 13. Validate tham số từ password record trước khi xác minh

Khi verifier đọc một password record, metadata tuy được lưu trong database nhưng **không phải đầu vào được miễn kiểm tra**. Record có thể bị hỏng do lỗi serialization, import dữ liệu, migration, thao tác DBA hoặc người tấn công đã có quyền sửa DB. Những giá trị bất thường có thể khiến server tiêu tốn quá nhiều CPU/RAM trước khi xác định được mật khẩu đúng hay sai.

```text
Record hợp lệ:
  argon2id, m=65536 KiB, t=3, p=1 -> Verify trong ngân sách đã đo

Record bị sửa:
  argon2id, m=1073741824 KiB, t=999999, p=999 -> OOM / DoS
```

Các giá trị bất thường trên chỉ là **ví dụ đầu vào sai**, không phải cấu hình được phép. Verifier phải từ chối **trước khi cấp phát** khi gặp tham số ngoài giới hạn.

| Dữ liệu | Kiểm tra | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| `scheme`, version | Thuật toán/phiên bản thuộc allowlist | Fallback vào thuật toán yếu hoặc parse sai |
| `Argon2 m/t/p` | Kiểu số nguyên, cận và tính hợp lệ tương quan | OOM hoặc CPU bị chiếm lâu |
| `bcrypt cost/prefix` | Prefix và cost theo profile hỗ trợ | Cost quá cao, record lỗi |
| `scrypt N/r/p` | `N` lũy thừa hai, cận và ước lượng RAM | Cấp phát quá ngân sách |
| `PBKDF2 PRF/iterations` | PRF allowlist và số vòng giới hạn | CPU bị giữ bởi số vòng khổng lồ |
| Salt/derived key | Encoding, kích thước và kiểu dữ liệu | Parser abuse hoặc lỗi record |
| Text profile | Được server hỗ trợ, lấy từ record | Xử lý Unicode sai, fallback vô hạn |
| Pepper key ID | Tham chiếu hợp lệ tới secret quản lý | Chọn key tùy ý hoặc bỏ qua secret |

**Tương thích legacy không đồng nghĩa chấp nhận vô hạn cost.** Nếu dữ liệu cũ có cost nằm ngoài policy hiện tại, cần mô tả một **legacy profile riêng có điều kiện và giới hạn rõ**, thay vì mở cận cho mọi giá trị record. Việc parser PHC/encoded bcrypt là phần nhạy cảm: ưu tiên thư viện được bảo trì; nếu thư viện không hỗ trợ validate trước khi cấp phát, cần guard ở tầng ứng dụng và giới hạn worker.

Lỗi record nên **fail closed**, không tự chuyển sang `SHA256(password)` hoặc giảm cost để đăng nhập “tạm”. Không trả nội dung như `Invalid PHC m_cost for account user@example.test` ra client: nó có thể tiết lộ trạng thái tài khoản hoặc chi tiết hệ thống. Ghi mã sự cố nội bộ đã lọc secret và phản hồi công khai phù hợp.

## 14. Unicode, byte length và cấu hình input

Password KDF xử lý byte. Trước khi gọi KDF, ứng dụng cần một chính sách nhất quán để chuyển chuỗi Unicode sang **UTF-8**, có hoặc không có bước chuẩn hóa Unicode theo policy.

```text
Password do người dùng nhập
    -> Unicode profile của record (ví dụ NFC / raw)
    -> UTF-8 encode nghiêm ngặt
    -> Kiểm tra byte length theo KDF/policy
    -> Verify với salt/cost của record
```

Những cấu hình cần được quyết định có chủ đích:

- **Normalization:** NFC, một policy khác hoặc không normalize. `é` dựng sẵn và `e + U+0301` có biểu diễn byte khác nhau khi chưa chuẩn hóa.
- **Encoding:** UTF-8 rõ, không dựa vào charset mặc định của server/mobile.
- **Xử lý lỗi:** từ chối dữ liệu Unicode/UTF-8 sai thay vì bỏ ký tự qua `ignore` hoặc thay bằng `?`.
- **Giới hạn:** request body có trần trước parser, mật khẩu có trần byte sau profile; không âm thầm cắt.
- **Bcrypt legacy:** nhiều bản có giới hạn 72 **byte**, không phải 72 ký tự; emoji/tiếng Việt dễ vượt mốc.
- **Version hóa profile:** record cũ verify theo cách đã tạo record cũ; không ép NFC mới lên toàn bộ hash lịch sử.

```python
import unicodedata

def password_to_bytes(password: str, profile: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("Password must be Unicode string")
    if profile == "unicode-nfc-utf8-v1":
        value = unicodedata.normalize("NFC", password)
    elif profile == "unicode-raw-utf8-v1":
        value = password
    else:
        raise ValueError("Unsupported text profile")
    data = value.encode("utf-8", "strict")
    if not (1 <= len(data) <= 1024):
        raise ValueError("Password byte length outside policy")
    return data
```

Ngưỡng 1024 byte là **minh họa**, không phải quy định chung. Không tự `trim()`, `lower()`, casefold hoặc bỏ dấu tiếng Việt. Nếu thư viện nhận `str` trực tiếp, cần hiểu nó tự encode ra sao để tránh áp hai policy khác nhau. **Encoding UTF-8 không tăng entropy mật khẩu**; nó chỉ biểu diễn chính xác byte đầu vào.

## 15. Salt, hash length và pepper là những cấu hình khác nhau

**Salt** là dữ liệu ngẫu nhiên riêng cho mỗi password hash, thường không bí mật. Một salt 16 byte sinh bằng CSPRNG là giá trị minh họa hay gặp ở nhiều KDF; độ dài cụ thể phải theo API và policy. Hãy để thư viện cấp cao sinh salt khi có thể. Không tái sử dụng salt hằng giữa các tài khoản hoặc tạo từ timestamp, username, IP.

`hash_len`/`dklen` là số byte của **tag dẫn xuất**. Tăng nó từ 32 lên 64 byte không tự làm một mật khẩu yếu trở thành mạnh; khi đổi độ dài, cần bảo đảm verifier biết định dạng record cũ. Không tùy ý cắt tag để khớp kích thước cột DB.

**Pepper** là một secret phía server, khác với salt. Nếu dùng pepper theo sơ đồ được đánh giá, phải quản lý nó bằng secret manager/KMS/HSM, có policy xoay secret và kiểm soát lỗi. Một key ID không bí mật có thể được lưu để chọn đúng phiên bản pepper khi verify, nhưng **không đưa giá trị pepper vào PHC string, database hash, log hoặc config công khai**.

| Loại cấu hình | Nơi lưu phù hợp | Đặc tính |
| --- | --- | --- |
| Scheme/cost/độ dài salt, tag | Policy có version và record metadata | Không bí mật, nhưng phải kiểm soát thay đổi |
| Salt per-record | Password record | Công khai, CSPRNG và riêng biệt |
| Pepper secret | Secret manager/HSM/KMS, quyền hạn hẹp | Bí mật, yêu cầu rotation và ứng phó |
| Pepper key ID | Record hoặc metadata không bí mật | Tham chiếu đúng phiên bản secret |
| Encoding profile | Record và code verifier | Quyết định byte mật khẩu trước KDF |

Khi pepper bị lộ, tăng Argon2id cost cho hash mới **không tự xóa hậu quả** đối với hash cũ. Nếu KMS không khả dụng, không được “bỏ qua pepper để người dùng vẫn login”; phải fail closed và xử lý availability theo kế hoạch.

## 16. Triển khai thay đổi policy qua nhiều phiên bản dịch vụ

Nâng `m/t/p` hoặc chuyển KDF là thay đổi cả **bảo mật, dữ liệu và vận hành**. Một quy trình triển khai có thể gồm:

1. **Kiểm kê:** số bản ghi theo scheme, cost, text profile và tính tương thích; không export hash nguyên vẹn vào dashboard.
2. **Benchmark:** latency và CPU/RAM/concurrency theo hạ tầng production-like.
3. **Định nghĩa version:** current policy mới, verifier được phép cho record lịch sử.
4. **Rollout verifier trước:** toàn bộ fleet biết đọc/verify định dạng mới, rồi mới tạo hash mới theo policy mới.
5. **Canary tạo hash:** signup/reset/change bắt đầu dùng policy mới trên phần traffic được kiểm soát.
6. **Rehash sau verify:** người dùng đăng nhập đúng thì nâng theo điều kiện, tạo salt mới, chống ghi đè reset đồng thời.
7. **Xử lý tài khoản không đăng nhập lâu:** có thể yêu cầu đặt lại mật khẩu qua kênh khôi phục an toàn thay vì cố biến đổi hash cũ.
8. **Giám sát:** p95/p99, OOM, tỷ lệ login lỗi, KDF queue, tỷ lệ record đã nâng cấp và ticket hỗ trợ.
9. **Rollback:** code rollback phải vẫn đọc được hash mới hoặc có kế hoạch tránh tạo record không tương thích; không giả định rollback image làm dữ liệu quay ngược.
10. **Đánh giá bỏ legacy:** chỉ dừng verifier yếu khi có giải pháp cho tài khoản cũ và quy trình hỗ trợ phù hợp.

**Không thể chạy batch rehash trực tiếp từ database dump** để biến hàng triệu password hash cũ thành Argon2id mới mà vẫn giữ nguyên mật khẩu người dùng: server không có plaintext để dẫn xuất lại. Một batch job chỉ có thể thống kê/đánh dấu record cần nâng cấp hoặc điều phối quy trình reset phù hợp; hash mới phải được tạo từ mật khẩu ứng viên đã xác minh hoặc mật khẩu mới người dùng thiết lập.

### Vấn đề rehash xuống cost trong rolling deployment

Giả sử node A dùng policy mới `m=65536`, node B vẫn dùng policy cũ `m=32768`. A vừa rehash một record lên policy mới, rồi request tiếp theo đến B. Nếu B gọi `check_needs_rehash()` và hiểu “khác cost của B” là “cần hash lại”, B có thể **ghi record xuống m thấp hơn**.

`check_needs_rehash` trong một thư viện có thể chỉ xác định **khác cấu hình instance đang chạy**, không biết thứ tự ưu tiên bảo mật giữa các policy của tổ chức. Cần rollout đúng thứ tự, **không downgrade**, version hóa policy hoặc tạm tắt rehash ở node cũ. Không để hai nhóm node luân phiên thay hash cùng một tài khoản.

## 17. Rehash đồng thời với password reset: tránh ghi đè

Một kịch bản race:

```text
t0  Tài khoản có H_old
t1  Login A verify H_old đúng, bắt đầu tính H_rehash
t2  User reset mật khẩu, ghi H_reset thành công
t3  Login A UPDATE password_hash=H_rehash không có điều kiện
=>  H_reset bị ghi đè, mật khẩu mới mất hiệu lực.
```

**Giải pháp:** dùng update có điều kiện dựa trên record hoặc phiên bản, không cập nhật mù:

```sql
-- PSEUDOCODE SQL, cần điều chỉnh theo DB thật.
UPDATE users
SET password_hash = :new_hash,
    hash_policy_version = :new_policy_version,
    password_record_version = password_record_version + 1
WHERE id = :user_id
  AND password_record_version = :old_record_version
  AND password_hash = :old_hash;

-- row_count=1: rehash thắng; row_count=0: đã có thay đổi khác,
-- bỏ bản rehash thay vì ghi đè credential mới.
```

Phân biệt **password_record_version** (thay đổi kỹ thuật của encoded hash) với **credential_version** (có thể dùng để thu hồi phiên khi bí mật hoặc quyền xác thực đổi). Rehash cùng mật khẩu sang cost mới **không nhất thiết phải thu hồi mọi phiên**, trong khi password reset thường làm thay đổi bí mật và có thể cần thu hồi phiên theo policy.

Chỉ rehash **sau verify thành công**, tạo salt mới, không đưa plaintext password vào hàng đợi job lâu dài. Với bcrypt legacy đã cắt 72 byte, phần đuôi mật khẩu dài có thể chưa từng được xác minh; cần xử lý migration bằng đặt mật khẩu mới an toàn nếu có độ mơ hồ, không mặc định rehash toàn bộ ứng viên dài là bí mật đã được chứng minh.

## 18. Quan sát và cảnh báo khi policy hoạt động

Cấu hình password hashing không nên chỉ tồn tại trong code hoặc tài liệu triển khai. Cần phát hiện khi **cost thực thi khác dự định**, số lượng request tăng, hạ tầng thiếu RAM hoặc đăng nhập lỗi sau rollout.

| Metric/log event minh họa | Ý nghĩa | Cần tránh |
| --- | --- | --- |
| `auth_kdf_verify_duration_ms{scheme,policy}` | Độ trễ theo thuật toán/profile | Gắn email, hash hoặc token vào metric label |
| `auth_kdf_inflight{instance}` | Số phép verify đang chạy | Nhầm throughput với concurrency |
| `auth_kdf_queue_depth{instance}` | Số request đang chờ slot | Hàng đợi không giới hạn dẫn tới DoS |
| `auth_kdf_memory_rss_bytes` | RAM thực tế của tiến trình | Chỉ nhìn `memory_cost` lý thuyết |
| `auth_kdf_failures_total{reason_class}` | Lỗi parse, resource, record format, mismatch | Log nguyên exception chứa record/secret |
| `auth_hash_rehash_total{from_policy,to_policy,outcome}` | Tiến độ nâng policy | Nhãn có cardinality theo tài khoản |
| `auth_hash_record_inventory{scheme,policy}` | Tỉ lệ tài khoản còn dùng legacy | Export toàn bộ password hash để đếm |
| `auth_rate_limit_denied_total{route,policy}` | Yêu cầu bị chặn trước KDF | Rate limit chỉ áp với tài khoản tồn tại |
| `auth_login_fail_ratio{client_cohort}` | Nhận biết lỗi sau rollout | Suy rằng tất cả login sai là tấn công |

Không log plaintext password, ứng viên sai, toàn bộ chuỗi PHC/bcrypt encoded, token reset, mã MFA, pepper hoặc derived key “cho dễ debug”. Salt không phải secret nhưng không cần sao chép vào telemetry. Sử dụng **mã sự kiện, correlation ID, phiên bản policy** với phân quyền và thời hạn lưu hợp lý.

### Cảnh báo nên cân nhắc

- p95/p99 KDF tăng mạnh sau khi nâng cost.
- Container bị OOM, CPU throttling, KDF queue đầy hoặc tỷ lệ timeout tăng.
- Lỗi `VerificationError`/`InvalidHashError` tăng sau migration.
- Hash mới không verify được trên node cũ hoặc tỷ lệ lỗi tăng ở mobile/Unicode.
- Node còn tạo hash với policy **yếu hơn** trong rolling deployment.
- Redis/rate limiter lỗi khiến degraded mode tăng tải KDF.
- Tỷ lệ tài khoản legacy giảm chậm hơn kế hoạch hoặc tăng bất thường.

Metric cung cấp tín hiệu, không tự chứng minh nguyên nhân. Cần đối chiếu release, traffic hợp lệ, profile record và tình hình hạ tầng. Phân loại lỗi nội bộ **không đồng nghĩa tiết lộ từng trạng thái hash ở phản hồi HTTP**.

## 19. Ma trận kiểm thử trước khi triển khai

Mọi test nên dùng **mật khẩu giả**. Với nhiều verifier legacy, cần kiểm tra cả định dạng record, ngữ nghĩa xác minh và hiệu năng khi nhiều request đồng thời:

| Test case | Kỳ vọng |
| --- | --- |
| Tạo hash mới theo current policy | Scheme/version, salt mới, tham số và profile đúng |
| Hash hai lần cùng password | Encoded hash thường khác nhau do salt riêng |
| Verify đúng mật khẩu | Thành công với metadata **từ record** |
| Verify mật khẩu sai | Thất bại, không nâng hash, thông báo không lộ tài khoản |
| Đổi policy Argon2id `m/t/p` | Record cũ vẫn verify, record mới dùng policy mới |
| Rehash khi verify thành công | Salt mới, update có điều kiện, không downgrade |
| Rehash khi verify thất bại | Không tạo/ghi hash thay thế |
| Bcrypt đúng 72 byte | Chạy đúng policy và phiên bản thư viện |
| Bcrypt 73 byte hoặc nhiều emoji | Policy mới không cắt âm thầm; legacy xử lý riêng |
| Password Unicode NFC/NFD | Encode nhất quán theo profile lưu |
| Record Argon2id `m` cực lớn | Từ chối trước cấp phát nguy hiểm |
| PBKDF2 iterations âm/khổng lồ | Từ chối có kiểm soát |
| Scrypt `N/r/p` sai hoặc vượt RAM | Từ chối trước tính KDF |
| Salt/tag Base64 hỏng hoặc sai kích thước | Fail closed, không đưa exception ra client |
| Pepper/KMS không sẵn sàng | Không bỏ qua kiểm tra secret |
| 100 login request cùng lúc | Admission control chặn quá tải, không OOM hoặc queue vô hạn |
| Username không tồn tại so với sai password | Không tạo oracle rõ qua body/status/header/timing |
| Hai node dùng policy khác nhau | Verify được hash mới; không rehash xuống cost cũ |
| Rollback code sau nâng policy | Có kế hoạch tương thích định dạng mới |
| Password reset và login rehash đồng thời | Không ghi đè mật khẩu mới từ reset |
| MFA chưa hoàn tất sau verify password | Không cấp full session |

### Kiểm thử chi phí và năng lực thực tế

Một unit test chạy `hasher.verify()` một lần trên laptop không đủ. Cần benchmark dưới **concurrency**, load burst, memory limit container, Redis timeout, node được autoscale, traffic pha trộn record legacy/mới, và tác động tới p95/p99. Với Argon2id/scrypt chú ý RSS/OOM, với bcrypt/PBKDF2 chú ý CPU saturation. Chặn request đúng ngưỡng trước KDF, không để client chọn cost lớn rồi mới rate limit.

**Không biến kiểm thử thành cuộc thi chọn số lớn nhất.** Nếu chỉ assert `memory_cost >= 65536` mà không đo 50 phép verify đồng thời, có thể sản xuất một hệ thống OOM. Nếu chỉ assert login rất nhanh mà không đánh giá rủi ro password hash bị lộ, có thể chọn cost quá thấp. Kiểm tra phải bao phủ **cả sức mạnh chống offline attack lẫn khả năng phục vụ hợp lệ**.

## 20. Tình huống thực hành: tăng Argon2id cost làm quá tải đăng nhập

**Bối cảnh giả định:** một dịch vụ có bốn auth replicas, mỗi replica giới hạn **2 GiB RAM**. Trước đây Argon2id dùng `m=65536 KiB` (64 MiB), `t=3`, `p=1`. Sau một đợt rà soát bảo mật, đội phát triển tăng `memory_cost` lên `262144 KiB` (256 MiB), **không thay giới hạn worker**, và chỉ deploy sang một nửa số node.

Hệ thống bắt đầu xuất hiện:

- Node mới tăng RSS và bị OOM-kill khi có nhiều login đồng thời.
- Node cũ rehash một số record về cost thấp hơn, dù node mới đã nâng cost.
- Một số tài khoản bcrypt legacy không đăng nhập được vì thư viện mới từ chối mật khẩu dài hơn 72 byte, còn bản cũ từng cắt ngầm.
- Khi Redis rate limiter timeout, ứng dụng mặc định bỏ qua limiter và vẫn chạy Argon2id không giới hạn.
- Log của một số lỗi chứa toàn bộ chuỗi `password_hash`.

### Chẩn đoán

**Vấn đề RAM:** từ 64 MiB lên 256 MiB nghĩa là **gấp 4 lần ngân sách bộ nhớ vùng làm việc mỗi phép**. Với 8 verify đồng thời, riêng `8 × 256 MiB = 2048 MiB = 2 GiB`, chưa gồm ứng dụng, hệ điều hành, stack/allocator và overhead thư viện. Container 2 GiB rất dễ OOM.

**Vấn đề policy không đồng nhất:** `check_needs_rehash` so cấu hình instance. Nếu node cũ có quyền phát hành hash mới không kiểm tra chiều mạnh/yếu, nó có thể downgrade record do node mới tạo.

**Vấn đề legacy:** verifier bcrypt đổi hành vi 72 byte; không nên giải quyết bằng cách tự cắt password mới hoặc thay đổi profile Unicode hàng loạt.

**Vấn đề DoS:** fail-open không giới hạn khi Redis lỗi biến auth service thành mục tiêu KDF exhaustion. Cần degraded mode có trần và cảnh báo.

**Vấn đề vận hành:** password hash vẫn là dữ liệu xác thực nhạy cảm, không nên xuất hiện trong log hoặc telemetry được truy cập rộng.

### Kế hoạch sửa

1. **Ổn định dịch vụ** bằng bounded KDF concurrency, rate limit trước KDF, guard tài nguyên và chính sách lỗi limiter có kiểm soát.
2. **Benchmark lại m/t/p** trên máy gần production; tính ngân sách RAM theo số verify đang chạy và toàn bộ process, không chỉ memory_cost lý thuyết.
3. **Đưa verifier mới lên toàn bộ fleet trước**, sau đó mới cho phát hành hash theo policy mới; ngăn mọi nhánh tự rehash xuống cost thấp.
4. **Tách legacy bcrypt**, xác định pipeline input lịch sử và hướng dẫn thiết lập mật khẩu mới khi cần.
5. **Cập nhật có điều kiện** để một phiên login cũ không ghi đè password reset/đổi mật khẩu đồng thời.
6. **Redact log** và giữ metadata policy/event ID thay vì nguyên hash/secret; đo tỷ lệ error theo release.
7. **Canary và giám sát** p95/p99, RAM, CPU, login success rate và số record còn ở policy cũ trước khi mở rộng rollout.

### Câu hỏi thảo luận

- Tăng `m` từ 64 MiB lên 256 MiB nhưng giữ 8 worker có thể tạo bao nhiêu GiB vùng làm việc?
- Vì sao chỉ thay cost mặc định **không** làm tăng cost của hash cũ?
- Hai node có policy khác nhau có thể gây **rehash ngược** bằng cách nào?
- Nếu bcrypt legacy đã cắt 72 byte, có thể tin mọi byte của ứng viên dài đã được xác minh không?
- Khi người dùng reset password trong lúc login cũ rehash, cần điều kiện SQL gì?
- Khi rate limiter gặp lỗi, vì sao không thể mặc định tiếp tục vô hạn KDF?

## 21. Những ngộ nhận thường gặp

**“Dùng Argon2id là tự động an toàn.”** Không. Salt, tham số, RAM concurrency, metadata và verifier đều ảnh hưởng bảo mật.

**“Cost càng cao càng tốt.”** Không. Chi phí mỗi phép verify hợp lệ cũng tăng và có thể gây OOM/DoS.

**“Config mới tự nâng hash đã lưu.”** Không. Mỗi record cần verify theo tham số cũ, rehash sau mật khẩu đúng hoặc reset.

**“Khi verify phải tạo salt mới để an toàn hơn.”** Không. Salt mới chỉ dùng khi tạo **hash mới**, verifier dùng salt đã lưu.

**“Salt và pepper đều là secret.”** Không. Salt thường công khai; pepper là bí mật phía server nếu có.

**“Có thể chuyển bcrypt thành Argon2id bằng cách hash encoded bcrypt hash.”** Không. Đầu vào đó không phải mật khẩu người dùng đã biết.

**“Sửa chuỗi `$2b$12` thành `$2b$14` là tăng cost.”** Không. Phải chạy lại KDF với mật khẩu ứng viên được xác minh.

**“Argon2id `p=4` luôn gấp bốn tổng RAM của `p=1`.”** Không. `memory_cost` là ngân sách theo thuật toán, còn consumption thực tế cần benchmark.

**“Scrypt `maxmem` càng cao thì hash càng khó crack.”** Không. `maxmem` là guard tài nguyên; tham số chính là `N/r/p`.

**“PBKDF2 600.000 vòng luôn mạnh hơn Argon2id 3 pass.”** Không thể so số vòng giữa hai thuật toán có mô hình chi phí khác nhau.

**“Record nằm trong DB nên có thể tin cost mà không validate.”** Sai. Record có thể hỏng hoặc bị sửa; phải giới hạn trước cấp phát.

**“Bật rehash trên mọi node sẽ tự nâng lên policy mạnh nhất.”** Không. Trong rollout hỗn hợp, node cũ có thể hạ cấu hình của hash mới.

**“Rate limit sau KDF bảo vệ tài nguyên tốt như trước KDF.”** Không. Phép tính tốn CPU/RAM đã xảy ra trước khi chặn.

**“Rate limiter bảo vệ trước crack offline từ DB bị lộ.”** Không. Đối tượng tấn công không cần gọi server; phải dùng KDF có salt/cost và mật khẩu khó đoán.

**“Bcrypt giới hạn 72 ký tự.”** Sai. Nhiều triển khai giới hạn **72 byte**, và Unicode có độ dài UTF-8 biến thiên.

**“Đã hash mật khẩu tốt thì không cần MFA.”** Sai. KDF không ngăn phishing, session hijacking hoặc mật khẩu bị tái sử dụng.

## 22. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist cấu hình bảo mật

- [ ] Chọn **scheme hiện hành** theo threat model, thư viện, phần cứng và yêu cầu tuân thủ.
- [ ] Benchmark **p50/p95/p99, CPU/RAM, concurrency và burst** trên môi trường gần production.
- [ ] Hiểu đúng Argon2id `m/t/p`, bcrypt `cost`, scrypt `N/r/p` và PBKDF2 PRF/iterations.
- [ ] Salt là **CSPRNG riêng cho mỗi hash**, được tạo mới và lưu cùng record.
- [ ] Record có scheme/version/cost/salt/tag/text profile cần thiết để verify lịch sử.
- [ ] Phân biệt **current policy** với **accepted legacy verifier profiles**.
- [ ] Validate mọi tham số từ record **trước khi cấp phát CPU/RAM KDF**.
- [ ] Config deployment kiểm tra ngay lúc khởi động, không fallback âm thầm về thuật toán/cost yếu.
- [ ] Client không thể quyết định algorithm/cost qua request.
- [ ] Unicode/UTF-8 và giới hạn bcrypt **72 byte** có xử lý legacy riêng.
- [ ] Pepper/KMS được quản lý như secret; không ghi vào PHC/log và không bỏ qua khi KMS lỗi.
- [ ] Rate limit hoạt động **trước KDF**, có bounded concurrency/queue, RAM/CPU guard.
- [ ] Login không lộ account existence; sau password verify vẫn áp MFA/passkey và chính sách phiên.
- [ ] Chỉ rehash **sau verify đúng**, salt mới, compare-and-swap và chống downgrade.
- [ ] Rollout/canary/rollback đảm bảo toàn fleet verify được hash mới.
- [ ] Metrics, audit và tracing không chứa plaintext, encoded hash đầy đủ, OTP, reset token hoặc pepper.
- [ ] Đã kiểm thử record hỏng, cost bất thường, OOM, Redis/KMS outage, Unicode, legacy, rehash/reset race.
- [ ] Có policy version, chủ sở hữu thay đổi, tiêu chí đánh giá và quy trình review.

### Câu hỏi tự kiểm tra

1. Vì sao tăng cost KDF bảo vệ trước crack offline nhưng cũng tăng rủi ro KDF exhaustion?
2. Argon2id `memory_cost=65536` được tính bằng đơn vị gì và tương đương bao nhiêu MiB?
3. `time_cost` và `parallelism` Argon2id có vai trò khác nhau thế nào?
4. Tăng bcrypt cost từ 12 lên 13 thường ảnh hưởng công việc ra sao?
5. Với scrypt `N=2^15, r=8`, bộ nhớ làm việc chính ước lượng bao nhiêu MiB?
6. `maxmem` trong `hashlib.scrypt` có phải một cost parameter chính tạo độ mạnh của KDF không?
7. PBKDF2 cần lưu những metadata nào để vẫn verify được sau khi thay số vòng?
8. Vì sao không được sinh salt mới rồi so encoded hash mới với stored hash?
9. Khi thay default Argon2id m/t/p, record được tạo tháng trước sẽ verify thế nào?
10. Khi database chứa tham số Argon2id cực lớn, verifier nên chặn ở bước nào?
11. `check_needs_rehash` có thể gây downgrade trong rolling deployment như thế nào?
12. Khi login rehash đồng thời với password reset, làm sao dùng update có điều kiện?
13. Vì sao giới hạn 72 byte bcrypt phải kiểm tra **sau UTF-8 encoding**?
14. Với container 2 GiB, tại sao tám Argon2 verify dùng 256 MiB mỗi phép có nguy cơ OOM?
15. Nếu pepper/KMS lỗi, vì sao không thể cho login bỏ qua pepper?
16. Rate limiting API có ngăn kẻ tấn công thử mật khẩu với hash đã đánh cắp trên máy riêng không?
17. Nêu ba chỉ số cần theo dõi ngay sau khi nâng cost và giải thích lý do.
18. Bạn sẽ rollout và rollback policy thế nào để node cũ không tạo hash yếu hơn?
19. Làm sao kiểm thử một schema scrypt/PBKDF2 để không cấp phát theo cost do record bị hỏng?
20. Tại sao password hash mạnh không thay thế MFA/passkey và bảo vệ session?

**Ghi nhớ:** định cấu hình password hashing là một **chính sách có vòng đời**, không phải vài hằng số trong source. Chọn, đo và giám sát chi phí của **Argon2id, bcrypt, scrypt, PBKDF2**; tạo **salt CSPRNG riêng**, lưu metadata để verifier dùng đúng tham số lịch sử, giới hạn cost/concurrency trước KDF và **rehash có điều kiện sau xác minh**. Kết hợp Unicode handling nhất quán, rate limiting, MFA/passkey, quy trình reset và quản lý secret để bảo vệ cả database hash lẫn dịch vụ đăng nhập đang hoạt động.
