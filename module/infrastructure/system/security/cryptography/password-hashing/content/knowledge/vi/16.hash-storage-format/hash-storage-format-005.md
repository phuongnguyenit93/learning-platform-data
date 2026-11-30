# Hash encoding

**Hash encoding** là cách biểu diễn và đóng gói kết quả **password hashing** để lưu trữ, trao đổi nội bộ và xác minh về sau. Kết quả tính toán của một hàm mật mã thường là **dãy byte**; cơ sở dữ liệu hoặc thư viện xác thực lại có thể yêu cầu một **chuỗi ký tự**. Một thiết kế đúng không chỉ biến byte thành chữ: nó còn phải giữ được **thuật toán, phiên bản, tham số chi phí, salt và hash** để hệ thống có thể xác minh mật khẩu cũ và nâng cấp an toàn.

Bài này thuộc chương **Định dạng lưu trữ** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu là hiểu sự khác nhau giữa *hashing*, *encoding* và *encryption*; cách đọc các định dạng Argon2id, bcrypt và những dạng lưu scrypt/PBKDF2; thực hành với API thư viện; tránh sai lệch khi lưu trong database, di trú và bảo vệ luồng đăng nhập.

> **Nguyên tắc cốt lõi:** **Encoding không làm hash an toàn hơn.** Base64, hex và các cú pháp chứa ký tự `$` chỉ là cách **biểu diễn dữ liệu**. An toàn khi lưu mật khẩu đến từ **mật khẩu khó đoán, salt ngẫu nhiên riêng, thuật toán password hashing chuyên dụng và work factor phù hợp**, cộng với việc bảo vệ database và luồng xác thực.

## 1. Ba khái niệm rất dễ bị nhầm

| Khái niệm | Đầu vào và đầu ra | Có thể lấy lại dữ liệu gốc không? | Ví dụ |
| --- | --- | --- | --- |
| **Encoding** (mã hóa biểu diễn) | Byte ⇄ chuỗi theo một quy ước | **Có**, nếu giữ nguyên chuỗi hợp lệ và biết quy tắc | Hex, Base64, Base64url |
| **Encryption** (mã hóa bảo mật) | Bản rõ + khóa + tham số → bản mã | **Có**, khi có khóa và cơ chế giải mã thích hợp | AES-GCM với nonce và quản lý khóa đúng |
| **Cryptographic hashing** (băm mật mã) | Dữ liệu → digest | Không có thao tác giải ngược chuẩn | SHA-256, MD5 |
| **Password hashing/KDF** | Mật khẩu + salt + work factor → kết quả dẫn xuất | Không giải ngược; xác minh bằng cách thử một mật khẩu ứng viên | Argon2id, scrypt, bcrypt, PBKDF2-HMAC |

Một dãy byte `digest` có thể được mã hóa thành chuỗi hex:

```text
digest bytes:       0x0a 0xff 0x20
hex encoding:       0aff20
Base64 encoding:    Cv8g
```

Hai chuỗi `0aff20` và `Cv8g` chỉ là **hai cách hiển thị cùng ba byte**. Không có mật khẩu nào được bảo vệ thêm nhờ chọn cách hiển thị dài hoặc khó đọc hơn. Nếu dữ liệu lưu chứa hash mật khẩu bị đánh cắp, đối thủ có thể giải mã phần biểu diễn này để tiếp tục đoán mật khẩu ngoại tuyến.

**Lưu ý về từ “hash encoding”:** trong ngữ cảnh password storage, thuật ngữ này đôi khi được dùng để chỉ **toàn bộ chuỗi hash tự mô tả**, không chỉ hex/Base64 của digest. Hai tầng này cần được phân biệt:

1. **Byte-to-text encoding:** biến salt và digest từ byte sang ký tự.
2. **Serialization/record format:** gói thuật toán, tham số, salt và digest vào một cấu trúc có thể lưu và kiểm tra về sau.

## 2. Vì sao không chỉ lưu phần digest?

Giả sử một người đăng ký bằng Argon2id. Để xác minh chính xác sau một năm, hệ thống cần biết **đã tạo hash bằng công thức nào**, với **salt và tham số nào**. Nếu chỉ lưu 32 byte kết quả, nhiều thông tin quan trọng có thể bị mất.

```text
Không đủ thông tin:
  users.password_hash = <chỉ digest>

Thông tin cần thiết cho mỗi bản ghi:
  algorithm          = argon2id
  algorithm_version  = ...
  parameters         = memory cost, time cost, parallelism
  salt               = dãy byte sinh ngẫu nhiên khi tạo hash
  digest             = kết quả băm tương ứng
  format_version     = phiên bản schema khi cần
```

Đối với một thuật toán, có thể lưu các trường này trong **một chuỗi đã chuẩn hóa** hoặc **những cột riêng có schema rõ ràng**. Điều quan trọng là phải giữ nguyên đủ thông tin và xác định chính xác cách giải mã.

### Một bản ghi xác thực điển hình

| Thành phần | Ý nghĩa | Có cần giữ bí mật? | Có cần để verify/rehash? |
| --- | --- | --- | --- |
| Định danh thuật toán | Chẳng hạn Argon2id hoặc scrypt | Không | Có |
| Phiên bản thuật toán/format | Phân biệt biến thể/serialization nếu có | Không | Có khi định dạng hỗ trợ |
| Tham số chi phí | Argon2id: `m,t,p`; scrypt: `N,r,p`; bcrypt: `cost`; PBKDF2: iterations/PRF | Không | Có |
| Salt | Giá trị ngẫu nhiên riêng cho lần tạo hash | **Không** | Có |
| Digest/hash | Kết quả password hashing | Không phải bản rõ, nhưng cần bảo vệ truy cập | Có |
| Pepper (nếu áp dụng) | Bí mật bổ sung theo thiết kế được đánh giá | **Có** | Có thể cần theo giao thức, nhưng **không lưu chung với DB hash** |

Không nên thêm mật khẩu bản rõ, mật khẩu đã mã hóa có thể giải ngược hoặc token đăng nhập vào bản ghi hash. **Salt công khai** là một đặc tính bình thường; **hash không phải dữ liệu vô hại** vì người lấy được nó có thể thực hiện tấn công đoán mật khẩu ngoại tuyến.

## 3. Những dạng biểu diễn byte thường gặp

### 3.1. Hex

Mỗi byte được biểu diễn bằng hai ký tự thuộc `0–9` và `a–f`; ví dụ `b"\x01\xab"` trở thành `01ab`. Ưu điểm là đơn giản, dễ quan sát trong công cụ debug. Nhược điểm là kích thước text **gấp đôi** số byte.

Nếu 32 byte digest được chuyển sang hex, nó thành 64 ký tự, **không có nghĩa** kết quả chứa 64 byte dữ liệu mới. Chuỗi hex có thể viết chữ hoa hoặc chữ thường; cần quy ước rõ cách chuẩn hóa nếu dùng định dạng tự thiết kế.

### 3.2. Base64

Base64 biểu diễn dữ liệu nhị phân bằng một bảng 64 ký tự; chuỗi có thể chứa `+`, `/` và dấu `=` dùng để padding tùy biến thể. Nó thường ngắn hơn hex cho cùng dữ liệu, nhưng **không mã hóa bảo mật**.

Ví dụ 16 byte salt thường thành **24 ký tự Base64 có padding**; 32 byte digest thường thành **44 ký tự Base64 có padding**. Độ dài biểu diễn có thể thay đổi tùy việc bỏ padding hoặc chọn bảng ký tự khác.

### 3.3. Base64url và các biến thể chuyên dụng

**Base64url** thay một số ký tự để phù hợp hơn với URL hoặc JSON token; việc có bỏ dấu `=` cuối chuỗi hay không phụ thuộc giao thức. **bcrypt dùng bảng ký tự Base64 riêng** trong encoding của nó; không thể mặc định dùng hàm Base64 tiêu chuẩn để giải mã một đoạn bcrypt.

Trong các chuỗi **PHC** của Argon2, các trường salt/hash thường được biểu diễn bằng Base64 **không padding** theo quy ước format; không tự thêm hoặc xóa ký tự để “sửa lỗi” nếu chưa hiểu parser của thư viện. Chọn đúng **định dạng của thư viện đang dùng**, không suy đoán theo tên chung “Base64”.

| Dạng | Giải mã lại byte gốc được không? | Điểm cần chú ý |
| --- | --- | --- |
| Hex | Có | Dùng hai ký tự cho mỗi byte; khác biệt chữ hoa/chữ thường khi lưu text |
| Base64 chuẩn | Có | `+`, `/`, padding `=` tùy trường hợp |
| Base64url | Có | `-`, `_` và quy tắc padding có thể khác |
| bcrypt custom Base64 | Có khi theo **đúng parser bcrypt** | Không thay bằng Base64 tiêu chuẩn |
| PHC encoded field | Có khi theo **đúng format thư viện** | Cần bảo toàn thuật toán/phiên bản và cấu trúc toàn chuỗi |

### 3.4. Ví dụ Python: round-trip, không có bí mật thực

```python
import base64

raw = bytes([0x01, 0xAB, 0xFE, 0x00])

hex_text = raw.hex()
b64_text = base64.b64encode(raw).decode("ascii")

assert bytes.fromhex(hex_text) == raw
assert base64.b64decode(b64_text, validate=True) == raw

assert hex_text == "01abfe00"
assert b64_text == "Aav+AA=="
```

Lời gọi `decode` biến chuỗi trở lại **byte đã có**, không “giải mã mật khẩu”. Dùng `validate=True` với Base64 chuẩn giúp phát hiện nhiều loại ký tự không hợp lệ thay vì âm thầm bỏ qua.

## 4. PHC string: một ví dụ về định dạng hash tự mô tả

Nhiều thư viện Argon2 trả về chuỗi theo **PHC string format**. Một giá trị minh họa:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

**Đây chỉ là sơ đồ cấu trúc**, không phải hash thực để đưa vào hàm verify. Các phần thường có ý nghĩa:

| Thành phần | Ý nghĩa |
| --- | --- |
| `$argon2id` | Định danh biến thể Argon2id |
| `$v=19` | Mã phiên bản thuật toán thường gặp |
| `$m=65536,t=3,p=1` | Bộ nhớ 65.536 KiB (64 MiB), số lượt 3, parallelism 1 |
| `$<salt-base64>` | Salt đã dùng khi tạo hash; thường ở dạng Base64 không padding |
| `$<hash-base64>` | Kết quả dẫn xuất của cùng mật khẩu/salt/tham số |

**Không lưu riêng đoạn cuối sau dấu `$` rồi bỏ các phần trước.** Nếu lưu nguyên chuỗi do thư viện trả về, khi xác minh hệ thống có thể biết hash đó dùng tham số gì, kể cả khi phiên bản thư viện hoặc chính sách hiện tại đã thay đổi.

### 4.1. PHC không đồng nghĩa Base64 của toàn chuỗi

Chuỗi PHC bao gồm **ký tự phân tách và metadata dạng văn bản**, chứ không chỉ một bản Base64 của digest. Khi bạn đem toàn chuỗi PHC đi Base64 thêm lần nữa, điều đó chỉ tạo một **lớp encoding bên ngoài không cần thiết**. Nó không làm tăng mức bảo mật và gây phức tạp khi truy vấn/di trú. Nếu phải encode để vận chuyển qua một kênh đặc biệt, cần định nghĩa giao thức rõ và giải mã đối xứng trước khi verify.

### 4.2. PHC không phải định dạng phổ quát cho mọi thuật toán

Không nên ép mọi loại hash vào cùng một parser Argon2. Dù các chuỗi có dấu `$`, ngữ pháp, bảng ký tự và ý nghĩa tham số có thể khác nhau. Dựa vào **API xác minh tương ứng với thuật toán cụ thể**, được quản lý bằng danh sách format cho phép.

## 5. Các định dạng hash của những thuật toán khác

### 5.1. bcrypt

Một chuỗi bcrypt thường có hình thức:

```text
$2b$12$<22-ký-tự-salt><31-ký-tự-hash>
```

Đây là cách minh họa cấu trúc: `2b` là một định danh phiên bản phổ biến, `12` là cost, tiếp đến là các ký tự salt và hash được mã hóa theo quy ước của bcrypt. Chuỗi bcrypt hoàn chỉnh thường dài **60 ký tự** đối với những biến thể thông dụng.

Đừng tách 22 ký tự salt và 31 ký tự digest rồi đưa vào decoder Base64 chuẩn của Python: bcrypt sử dụng **bảng ký tự riêng** và cách đóng gói theo đặc tả/triển khai. Hãy để thư viện bcrypt làm việc với **toàn chuỗi**. Ngoài encoding, cần chú ý rằng nhiều triển khai bcrypt có giới hạn đầu vào khoảng **72 byte**, không phải 72 ký tự Unicode.

### 5.2. scrypt

scrypt là thuật toán có tham số `N, r, p`, salt và độ dài đầu ra, nhưng **không phải tất cả thư viện scrypt đều trả một chuỗi chung giống nhau**. Ví dụ `hashlib.scrypt` trong Python trả về **byte dẫn xuất**, không tự sinh salt hoặc tự lưu `N/r/p`.

Một ứng dụng có thể lưu record được phiên bản hóa (ví dụ mô tả, **không phải định dạng chuẩn liên hệ thống**):

```json
{
  "scheme": "scrypt",
  "format_version": 1,
  "n": 32768,
  "r": 8,
  "p": 1,
  "dklen": 32,
  "salt_b64": "<base64-của-salt>",
  "hash_b64": "<base64-của-digest>"
}
```

Khi thiết kế format mới, cần xác định encoding, phiên bản, giới hạn giá trị các tham số, so sánh digest và chính sách rehash; ưu tiên một framework/thư viện được duy trì có định dạng rõ ràng thay vì tự sáng tạo cú pháp không kiểm thử.

### 5.3. PBKDF2-HMAC

PBKDF2 cần biết **hàm PRF** (ví dụ HMAC-SHA-256), **số vòng lặp**, **salt** và **độ dài digest**. Một số framework, chẳng hạn Django, dùng format riêng với các trường như:

```text
pbkdf2_sha256$<iterations>$<salt>$<hash>
```

Các thành phần minh họa này là format **framework-specific**, không phải một chuỗi chuẩn bắt buộc cho mọi hệ thống PBKDF2. Đừng giả định mọi trường `salt` đều là Base64: trong một số framework salt vốn là chuỗi ký tự được sinh theo quy tắc riêng.

### 5.4. Bảng đối chiếu format

| Thuật toán | Chuỗi/record thường gặp | Thông tin cần giữ | Cách xác minh |
| --- | --- | --- | --- |
| Argon2id | PHC string `$argon2id$...` | Phiên bản, `m/t/p`, salt, hash | `PasswordHasher.verify` hoặc tương đương |
| bcrypt | `$2b$...` và các phiên bản được thư viện hỗ trợ | Identifier, cost, salt/hash dạng bcrypt | API bcrypt hoặc framework tương ứng |
| scrypt | Chuỗi riêng của thư viện hoặc cột/JSON có phiên bản | `N/r/p`, salt, `dklen`, digest | API scrypt + parser/verify đã được kiểm thử |
| PBKDF2-HMAC | Format framework hoặc record có metadata | PRF, iterations, salt, digest | Framework verify hoặc PBKDF2 + so sánh thích hợp |
| MD5/SHA-256 thuần | Có thể chỉ hex digest | Không đủ thành phần bảo vệ mật khẩu hiện đại | **Chỉ xử lý trong luồng di trú legacy được kiểm soát** |

Không nên phân loại thuật toán **chỉ bằng độ dài hash**: chuỗi 32 hex không chứng minh chắc chắn là MD5, 64 hex không chứng minh PBKDF2 hay SHA-256 thuần, và bản ghi bị cắt ngắn có thể đánh lừa parser. Định dạng cần có **định danh và phiên bản đã xác nhận**.

## 6. Thực hành với thư viện Argon2id: giữ nguyên encoded hash

Ví dụ Python sử dụng `argon2-cffi` (`python -m pip install argon2-cffi`). Các tham số chỉ **minh họa**, cần benchmark trước khi sử dụng trong production.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type


policy = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB cho một phép băm
    time_cost=3,
    parallelism=1,
    salt_len=16,        # byte
    hash_len=32,        # byte
)


def create_encoded_hash(password: str) -> str:
    # API tạo salt mới và tự đóng gói format PHC.
    return policy.hash(password)


def verify_encoded_hash(password: str, stored: str) -> bool:
    try:
        return bool(policy.verify(stored, password))
    except (InvalidHashError, VerificationError):
        return False


example = "classroom-only-not-a-real-password"
encoded_a = create_encoded_hash(example)
encoded_b = create_encoded_hash(example)

assert encoded_a.startswith("$argon2id$")
assert encoded_b.startswith("$argon2id$")
assert encoded_a != encoded_b  # salt ngẫu nhiên mới
assert verify_encoded_hash(example, encoded_a)
assert verify_encoded_hash(example, encoded_b)
assert not verify_encoded_hash("different", encoded_a)
```

Trong thực tế, hãy lưu nguyên `encoded_a` (hoặc `encoded_b`) dưới dạng text không bị biến đổi. Khi xác minh **không tạo salt mới** và **không gọi `hash(password)` rồi so sánh hai chuỗi**: hash mới khác vì salt mới. Hàm `verify` trích xuất đúng salt/tham số từ chuỗi đã lưu để thử ứng viên.

**Không** xuất giá trị thật của `encoded_a` ra log/tracing/analytics để chứng minh code chạy. Hash đã encode vẫn là đầu vào cho cracking ngoại tuyến nếu bị sao chép. Chỉ cần kiểm tra thuộc tính và kết quả verify bằng dữ liệu giả.

### 6.1. Rehash khi chính sách đã thay đổi

```python
def verify_and_plan_rehash(
    password: str, stored: str
) -> tuple[bool, str | None]:
    try:
        policy.verify(stored, password)
    except (InvalidHashError, VerificationError):
        return False, None

    if policy.check_needs_rehash(stored):
        # Tạo salt mới và encoded hash với tham số hiện tại.
        return True, policy.hash(password)
    return True, None
```

Không sửa `m/t/p` **ngay trên chuỗi đã lưu** để nâng chi phí; hash cũ được tính bằng các tham số cũ, nên thay metadata làm phép verify thất bại. Cần xác minh bằng salt/tham số cũ, rồi tạo hash mới từ **mật khẩu vừa xác minh đúng**. Khi ghi vào DB, nên dùng **compare-and-swap**: chỉ cập nhật nếu hash hiện còn bằng chuỗi đã đọc, tránh ghi đè lần đổi mật khẩu ở request song song.

`check_needs_rehash` của `argon2-cffi` dành cho hash Argon2 tương thích mà thư viện hỗ trợ; **không dùng nó để xác minh bcrypt, scrypt hoặc PBKDF2**. Để di trú đa thuật toán, cần điều phối verifier theo định dạng được phép, sau đó hash mới bằng thuật toán hiện hành.

## 7. Nếu thư viện chỉ trả byte: record có phiên bản và Base64

Trường hợp phải dùng API dẫn xuất byte như `hashlib.pbkdf2_hmac`, ứng dụng cần tự lưu metadata. Ví dụ dưới đây minh họa **cách encoding và xác minh nhất quán**, không khuyến khích tự xây một framework password hashing mới.

```python
import base64
import hashlib
import hmac
import secrets


# CHỈ LÀ VÍ DỤ CHO BÀI HỌC, không phải mức bảo mật khuyến nghị.
CURRENT_ITERATIONS = 600_000
VALID_LEGACY_ITERATIONS = {400_000, 600_000}
SALT_BYTES = 16
DIGEST_BYTES = 32


def to_b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def from_b64_strict(value: str, max_chars: int) -> bytes:
    if not isinstance(value, str) or len(value) > max_chars:
        raise ValueError("Invalid encoded field")
    raw = base64.b64decode(value, validate=True)
    if to_b64(raw) != value:
        raise ValueError("Noncanonical Base64")
    return raw


def make_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        CURRENT_ITERATIONS,
        dklen=DIGEST_BYTES,
    )
    return {
        "scheme": "pbkdf2-hmac-sha256",
        "format_version": 1,
        "iterations": CURRENT_ITERATIONS,
        "salt_b64": to_b64(salt),
        "digest_b64": to_b64(digest),
    }


def verify_record(password: str, record: dict[str, object]) -> bool:
    try:
        if record.get("scheme") != "pbkdf2-hmac-sha256":
            return False
        if record.get("format_version") != 1:
            return False

        iterations = record.get("iterations")
        # Chặn giá trị không hợp lệ hoặc gây DoS; không ép kiểu tự do.
        if type(iterations) is not int:
            return False
        if iterations not in VALID_LEGACY_ITERATIONS:
            return False

        salt = from_b64_strict(record["salt_b64"], max_chars=64)
        expected = from_b64_strict(record["digest_b64"], max_chars=128)
        if len(salt) != SALT_BYTES or len(expected) != DIGEST_BYTES:
            return False

        candidate = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            iterations,
            dklen=DIGEST_BYTES,
        )
        return hmac.compare_digest(candidate, expected)
    except (KeyError, ValueError, TypeError, OverflowError):
        return False


demo = make_record("only-demo-secret")
assert verify_record("only-demo-secret", demo)
assert not verify_record("incorrect", demo)
```

Đoạn code dùng **hai chính sách iterations được phép** để minh họa rằng verifier có thể hỗ trợ format cũ khi di trú nhưng không chấp nhận bất kỳ con số nào. Các số minh họa **không phải hướng dẫn tham số chuẩn hiện hành**. Với hệ thống thật, cần dựa vào hướng dẫn cập nhật, benchmark CPU/RAM/độ trễ, kiểm soát phiên bản và ưu tiên API password hashing cấp cao.

Phần code cũng cố ý giới hạn kích thước chuỗi Base64 trước khi decode, kiểm tra độ dài đầu ra và dùng `hmac.compare_digest`. Chúng bảo vệ khỏi một số lỗi xử lý record, nhưng **không thay thế** việc bảo vệ tính toàn vẹn dữ liệu trong DB hoặc kiểm soát tấn công trực tuyến.

### 7.1. Dấu hiệu không nên tự viết parser

Nếu một thư viện có sẵn `verify(encoded_hash, password)`, đừng tách chuỗi bằng `split("$")` rồi dùng decoder Base64 của riêng mình. Những định dạng như bcrypt có bảng ký tự và quy tắc độc lập; Argon2 có version, tham số, các biến thể và encoding được thư viện định nghĩa. Parser tự viết dễ dẫn đến sai lệch Unicode, bypass policy, lỗi do input bị cắt ngắn hoặc chi phí tài nguyên không kiểm soát.

Ví dụ PBKDF2 ở trên mang tính giáo dục cho trường hợp **API thấp không có record format**. Trong ứng dụng sản xuất, một wrapper/framework được duy trì thường giúp giảm lỗi và nâng cấp dễ hơn.

## 8. Các lỗi lưu trữ khiến encoded hash không còn đúng

Encoding còn là **vấn đề độ bền dữ liệu và toàn vẹn**. Chọn thuật toán đúng nhưng lưu chuỗi sai vẫn có thể làm người dùng không thể đăng nhập hoặc tạo rủi ro bảo mật.

| Lỗi lưu trữ | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Cột DB quá ngắn | Chuỗi hash bị cắt, mất tham số hoặc digest; xác minh thất bại | Dành dung lượng cột đủ cho các format hiện tại **và dự kiến nâng cấp**; kiểm tra length trước/sau ghi |
| Dùng `CHAR(n)` có thêm khoảng trắng cuối | Chuỗi có thể bị padding hoặc bị xử lý khác nhau giữa driver | Ưu tiên kiểu text/varchar phù hợp và đọc nguyên vẹn byte ký tự |
| Collation không phân biệt hoa/thường | Hai chuỗi Base64 khác nhau có thể bị xem như bằng nhau trong thao tác so sánh của DB | Sử dụng collation phân biệt chính xác ký tự hoặc kiểu nhị phân khi đối chiếu hash |
| Tự chuyển hash sang chữ thường | Base64, bcrypt/PHC có phân biệt hoa/thường, hash có thể bị hỏng | Không gọi `lower()`/`upper()` trên toàn encoded hash |
| Tự `trim()` hoặc xóa ký tự `$` | Phá cấu trúc định dạng | Lưu **nguyên chuỗi** từ API |
| Giải mã bcrypt bằng Base64 chuẩn | Trích xuất sai byte vì khác bảng ký tự/packing | Gọi đúng parser/verifier bcrypt |
| Chỉ lưu digest, không lưu metadata | Không biết salt, chi phí, thuật toán cũ; không verify đúng | Lưu format tự mô tả hoặc record có schema đầy đủ |
| Không ghi phiên bản format | Không phân biệt format lịch sử khi nâng cấp | Dùng identifier và phiên bản cho bản ghi tự thiết kế |
| Tự suy luận algorithm theo chiều dài | Có thể kiểm tra sai thuật toán hoặc cho phép downgrade | Gán định danh đáng tin cậy, dùng allowlist các scheme |
| Đưa encoded hash vào log | Tạo thêm bản sao cho cracking offline | Loại bỏ khỏi request log/debug/trace/analytics |

### 8.1. Độ dài cột nên là bao nhiêu?

Không có một độ dài cột **phổ quát** cho mọi encoded password hash. Bcrypt thường có chuỗi 60 ký tự, nhưng Argon2id có độ dài tùy `salt_len`, `hash_len` và số chữ số của các tham số; các format scrypt/PBKDF2 cũng khác nhau.

Một trường text có dung lượng đủ rộng, chẳng hạn được đội phát triển quyết định dựa trên **giới hạn độ dài thực tế của tất cả scheme được hỗ trợ**, thường thuận tiện hơn kiểu cột vừa khít một định dạng. Cần kiểm tra ranh giới ở **byte và ký tự**, cách driver mã hóa text, và giới hạn do ORM/schema áp đặt. Đừng đưa ra quy tắc rằng “mọi password hash đều dài 60” rồi đặt cột đó cho Argon2id.

### 8.2. So sánh hash trong database hay trong thư viện?

Tại bước đăng nhập, cơ sở dữ liệu dùng tên đăng nhập/ID để lấy **encoded hash**. Thư viện xác minh nhận **mật khẩu vừa nhập** và encoded hash, rồi thực hiện các phép tính an toàn. Đừng thực hiện xác thực bằng truy vấn kiểu:

```sql
-- Không dùng truy vấn này để xác minh mật khẩu:
SELECT account_id
FROM users
WHERE login = :login
  AND password_hash = :newly_calculated_hash;
```

Nếu `newly_calculated_hash` được tạo bằng cách hash lại mật khẩu với salt mới, nó sẽ thường khác chuỗi lưu. Việc để DB tự so hash cũng không giải quyết đúng việc trích salt/chi phí hay bảo vệ timing. Đọc bản ghi, dùng API verify trong ứng dụng hoặc framework xác thực đã được kiểm chứng.

Một ngoại lệ khác là **cập nhật có điều kiện** khi rehash: so sánh `old_encoded_hash` trong mệnh đề `WHERE` của câu `UPDATE` nhằm tránh ghi đè thay đổi đồng thời. Đó là thao tác kiểm soát **tính nhất quán dữ liệu**, không phải thao tác kiểm tra mật khẩu.

## 9. Parsing an toàn và ranh giới tin cậy

Hash được lưu trong DB thường do máy chủ tạo, nhưng **không nên mặc định dữ liệu đó không thể sai hoặc bị sửa**. Các sự cố import, migration, khôi phục backup, thao tác thủ công hoặc một lỗ hổng khác có thể đưa chuỗi bất thường vào cột hash.

Cần xây dựng chính sách nhận dạng format và giới hạn tài nguyên:

1. **Allowlist thuật toán:** chấp nhận Argon2id và các scheme lịch sử thật sự được phê duyệt; không tự chọn một “fallback” yếu khi parser lỗi.
2. **Allowlist phiên bản:** định dạng hoặc biến thể phải được thư viện và kế hoạch migration hỗ trợ; từ chối phiên bản lạ bằng phản hồi an toàn.
3. **Giới hạn tham số chi phí:** chuỗi hash có `m` rất lớn hoặc `N` phi lý có thể làm verify cấp phát RAM quá mức; bảo vệ metadata và thực hiện kiểm soát trước khi tính nặng, ưu tiên khả năng của thư viện/framework.
4. **Giới hạn tổng độ dài và cấu trúc:** không cho phép chuỗi dài vô hạn, Base64 phi chuẩn hoặc field thiếu/trùng gây parser mơ hồ.
5. **Không chấp nhận algorithm từ request tùy ý:** logic chọn verifier phải dựa trên dữ liệu account đáng tin cậy và những format đã được phê duyệt.
6. **Thông điệp lỗi nhất quán cho người dùng:** hash bị hỏng hoặc thuật toán không được hỗ trợ nên được giám sát nội bộ nhưng phản hồi login không tiết lộ chi tiết nhạy cảm.

Đừng viết một “universal parser” tự động thử mọi thuật toán cho tới khi một thuật toán trả kết quả đúng. Hành vi đó dễ mở rộng bề mặt tấn công, tạo lỗ hổng downgrade và giữ các scheme yếu sống lâu hơn dự kiến.

### 9.1. Nhận diện định dạng không đồng nghĩa xác minh mật khẩu

Nhìn thấy chuỗi bắt đầu bằng `$argon2id$` chỉ gợi ý **cú pháp**, không chứng minh hash hợp lệ hoặc đã được tính đúng. Một bản ghi có thể bị cắt hoặc có tham số sai. Chỉ một API verify phù hợp thực sự kiểm tra được mật khẩu ứng viên; đồng thời phải giới hạn đầu vào dữ liệu và chi phí để tránh DoS.

### 9.2. Unicode, text encoding và mật khẩu đầu vào

**Encoding của chuỗi hash lưu trữ** và **encoding của mật khẩu người dùng** là hai chủ đề khác nhau. Bản thân PHC string thường gồm ký tự ASCII; mật khẩu có thể chứa dấu tiếng Việt, emoji, khoảng trắng và nhiều code point.

- Chuyển mật khẩu sang byte theo một chính sách nhất quán giữa đăng ký và đăng nhập, chẳng hạn UTF-8 nếu API yêu cầu byte.
- Không tự ý `strip()`, viết thường, bỏ dấu hay chuẩn hóa Unicode trên một nhánh xử lý mà nhánh khác không thực hiện.
- Nếu có chính sách Unicode normalization, phải được thiết kế, ghi rõ và áp dụng nhất quán; thay đổi về sau có thể gây lỗi xác thực cho mật khẩu cũ.
- Đối với bcrypt, phân biệt **số byte sau encoding** với số ký tự hiển thị; một số triển khai giới hạn đầu vào ở khoảng 72 byte và có thể xử lý dài vượt giới hạn khác nhau.

Tuy encoding không phải hàm mật mã, lỗi encoding mật khẩu có thể khiến hệ thống băm **một dãy byte khác** và từ chối mật khẩu đúng.

## 10. Nâng cấp hash không làm mất tính tương thích

Mục đích quan trọng nhất của format tự mô tả là hỗ trợ **thay đổi thuật toán hoặc work factor theo thời gian**.

```mermaid
flowchart TD
    A[Nhận mật khẩu qua kết nối an toàn] --> B[Giới hạn request, tra tài khoản]
    B --> C[Đọc encoded hash đã lưu]
    C --> D{Scheme/format được phép?}
    D -->|Không| E[Từ chối hoặc hướng dẫn khôi phục, log mã lỗi an toàn]
    D -->|Có| F[Verify bằng đúng thư viện và tham số đã lưu]
    F --> G{Mật khẩu đúng?}
    G -->|Không| H[Phản hồi thất bại chung]
    G -->|Có| I{Cần nâng cấp thuật toán/chi phí?}
    I -->|Có| J[Tạo hash mới từ mật khẩu vừa nhập với salt mới]
    J --> K[Cập nhật có điều kiện, tránh ghi đè mật khẩu mới]
    K --> L[Kiểm soát trạng thái tài khoản và MFA]
    I -->|Không| L
    L --> M[Cấp phiên theo chính sách]
```

Giả sử bản ghi cũ dùng `bcrypt` nhưng chính sách hiện hành là `Argon2id`:

1. Lấy encoded hash bcrypt cũ **nguyên vẹn** từ DB.
2. Dùng **thư viện bcrypt** để xác minh mật khẩu vừa nhập; không lấy chuỗi bcrypt làm mật khẩu để hash lần hai.
3. Khi xác minh thành công, tạo **Argon2id PHC string mới** từ chính mật khẩu vừa nhập với salt mới.
4. Cập nhật **đồng thời** định danh thuật toán và encoded hash, bằng compare-and-swap kiểm tra giá trị cũ.
5. Với tài khoản không đăng nhập lâu hoặc format cũ không thể xác minh an toàn, dùng quy trình **reset mật khẩu**.

**Không** thay tiền tố `$2b$` thành `$argon2id$`, không nâng giá trị `t` trong chuỗi Argon2id mà giữ digest cũ, và không xóa salt cũ trước khi verify. Đổi cách biểu diễn không phải nâng cấp mật mã.

Nếu một bảng hash cũ đã bị rò rỉ, việc tạo hash mới **không thu hồi** bản sao bị đánh cắp. Đánh giá sự cố, đặt lại mật khẩu hoặc buộc MFA có thể cần thiết tùy tình huống.

### 10.1. Quan sát việc nâng cấp mà không log hash

Những chỉ số vận hành hữu ích: số tài khoản theo scheme/phiên bản, tỉ lệ rehash thành công, lỗi parsing, thời gian verify p50/p95/p99, RAM/CPU đỉnh, số lần đồng thời và lỗi OOM. Có thể tổng hợp số lượng bằng metadata mà **không xuất mật khẩu, salt, hash hoặc token** ra công cụ quan sát.

## 11. Tình huống thực hành

### Tình huống A: cùng mật khẩu nhưng hai encoded hash khác nhau

Hai lần gọi `PasswordHasher.hash("same-secret")` trả hai chuỗi PHC không giống nhau. Nhóm phát triển nghi ngờ encoding có lỗi.

**Phân tích:** Đây là hành vi đúng khi mỗi lần tạo hash sinh **salt ngẫu nhiên mới**. Kết quả nên khác, nhưng cả hai phải được `verify` bằng cùng mật khẩu thành công. Không đặt salt cố định để làm chuỗi hash giống nhau.

### Tình huống B: cột `VARCHAR(60)` khi chuyển từ bcrypt sang Argon2id

Ứng dụng trước đây chỉ lưu bcrypt 60 ký tự; nay bắt đầu lưu PHC Argon2id dài hơn. Login của một số tài khoản mới thất bại.

**Phân tích:** Trường `VARCHAR(60)` có thể **không đủ chỗ** cho PHC string, dẫn đến lỗi ghi hoặc cắt ngắn. Phải kiểm thử schema/ORM/driver, tăng dung lượng phù hợp với tất cả định dạng dự kiến, và bảo đảm các ứng dụng không âm thầm rút ngắn chuỗi.

### Tình huống C: decoder Base64 tiêu chuẩn cho bcrypt

Một lập trình viên lấy 53 ký tự cuối của bcrypt rồi dùng `base64.b64decode` để trích salt và hash.

**Phân tích:** bcrypt sử dụng alphabet và quy tắc đóng gói riêng. Không được giải mã hoặc phân tích bcrypt bằng parser Base64 chuẩn; dùng API bcrypt để verify toàn chuỗi.

### Tình huống D: chỉnh `m=65536` thành `m=131072`

Nhóm muốn tăng memory cost của mọi hash Argon2id bằng cách dùng câu lệnh SQL thay `m=65536` bằng `m=131072`, không tính lại hash.

**Phân tích:** Sai. Hash đã tính bằng `m` cũ, dữ liệu mới không tương thích. Chỉ rehash từ mật khẩu vừa xác minh đúng, dùng salt mới và chính sách mới, rồi cập nhật an toàn.

### Tình huống E: cùng salt lưu dưới hai biểu diễn

Một salt nhị phân được lưu Base64, nhưng code verify lại chuyển **chuỗi Base64 thành UTF-8 byte** và dùng trực tiếp làm salt thay vì giải mã Base64.

**Phân tích:** Đây là hai dãy byte khác nhau; dù cùng mật khẩu và tham số, digest sẽ không khớp. Định nghĩa một format chuẩn, giải mã trước khi đưa vào KDF, và dùng phép thử round-trip.

### Tình huống F: database dùng collation không phân biệt hoa/thường

Một bảng chứa encoded hash được dùng trong câu lệnh cập nhật compare-and-swap. DB so sánh chuỗi không phân biệt chữ hoa/thường; hai chuỗi Base64 khác nhau chỉ ở `A` và `a` có thể được coi bằng nhau.

**Phân tích:** Encoding Base64 phân biệt hoa/thường. Khi so sánh encoded hash để kiểm soát ghi đồng thời cần so sánh **đúng ký tự/byte**, bằng collation nhị phân hoặc cơ chế tương đương. Mật khẩu vẫn phải được verify bằng thư viện, không bằng phép so sánh text của DB.

### Tình huống G: format scrypt tự thiết kế không có phiên bản

Ứng dụng lưu `salt_b64` và `hash_b64`, không lưu `N/r/p`. Sau một lần nâng cấp thư viện, login của tài khoản cũ thất bại.

**Phân tích:** Thiếu metadata khiến ứng dụng không biết cấu hình đã dùng. Cần lưu schema có phiên bản, thuật toán, tham số chi phí và salt; các bản ghi cũ không thể xác minh an toàn phải đi qua quy trình khôi phục hoặc di trú có căn cứ.

## 12. Checklist thiết kế hash encoding

- [ ] Phân biệt **password hashing, encryption và text encoding**; không xem Base64/hex là lớp bảo mật.
- [ ] Lưu **đủ thuật toán, phiên bản/format, work factor, salt và digest** cho mỗi bản ghi.
- [ ] Nếu thư viện cung cấp encoded hash tự mô tả, giữ **nguyên chuỗi** và xác minh bằng API tương ứng.
- [ ] Không tự giải mã bcrypt bằng Base64 chuẩn, không tùy ý sửa PHC string hoặc hạ chữ thường các ký tự.
- [ ] Salt được sinh ngẫu nhiên riêng ở lúc tạo hash, không sinh mới khi verify.
- [ ] Độ dài cột/kiểu dữ liệu hỗ trợ cả định dạng hiện tại và kế hoạch nâng cấp, không cắt ngắn chuỗi.
- [ ] Collation và phép so sánh cập nhật DB phải bảo toàn chính xác từng byte/ký tự có phân biệt hoa–thường.
- [ ] Parser/algorithm routing chỉ chấp nhận scheme/phiên bản/tham số đã được phê duyệt; giới hạn kích thước và tài nguyên để tránh DoS.
- [ ] Mật khẩu đầu vào được xử lý Unicode/byte nhất quán; không trim hay chuyển đổi âm thầm.
- [ ] Rehash chỉ sau khi verify đúng, sinh salt mới và cập nhật có điều kiện để không ghi đè lần đổi mật khẩu đồng thời.
- [ ] Có chính sách di trú legacy và reset cho tài khoản không thể xác minh bằng format cũ.
- [ ] Không log mật khẩu, encoded hash, pepper hoặc token; bảo vệ DB và bản sao lưu khỏi truy cập trái phép.
- [ ] Đo độ trễ và RAM/CPU của thuật toán trên hạ tầng thực khi thay đổi work factor; theo dõi tỉ lệ format cũ còn lại.

**Kết luận:** *Hash encoding* là nền tảng vận hành của password storage chứ không phải cơ chế làm mật khẩu mạnh hơn. Một hệ thống có thể dùng Argon2id rất tốt nhưng vẫn thất bại nếu **cắt ngắn PHC string, làm sai Base64, bỏ salt/tham số hoặc phân tích định dạng bằng parser không phù hợp**. Hãy lưu đúng **encoded hash và metadata** do thư viện đáng tin cậy tạo, xác minh với API của chính thuật toán, bảo vệ giá trị lưu trữ, và nâng cấp hash theo chính sách chi phí qua rehash an toàn.
