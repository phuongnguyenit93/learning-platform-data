# Salt encoding: lưu salt đúng byte, đúng định dạng và xác minh nhất quán

Trong hệ thống lưu mật khẩu an toàn, mỗi mật khẩu nên được xử lý bằng thuật toán **password hashing** như Argon2id, scrypt, bcrypt hoặc PBKDF2 với một **salt ngẫu nhiên riêng**. Salt giúp hai người dùng có cùng mật khẩu vẫn tạo ra các bản ghi hash khác nhau, hạn chế việc tái sử dụng phép tính và các bảng hash tính sẵn khi cơ sở dữ liệu hoặc backup bị lộ.

Salt về bản chất là **một dãy byte**, trong khi cơ sở dữ liệu, JSON, API hoặc chuỗi password hash thường lưu dưới dạng **văn bản**. Phép chuyển byte thành văn bản được gọi là **salt encoding**. Tưởng như chỉ là một chi tiết lưu trữ, nhưng lựa chọn và thực thi encoding sai có thể khiến người dùng không đăng nhập được, khiến bản ghi hash không thể khôi phục, hoặc làm ứng dụng vô tình tạo salt có ít tính ngẫu nhiên hơn dự kiến.

Bài học này tập trung vào việc **sinh salt, biểu diễn và đọc lại salt mà không thay đổi giá trị byte**, so sánh Base64/hex và định dạng tự mô tả, kiểm tra đầu vào trước khi chạy KDF, đồng thời minh họa cách tích hợp an toàn trong luồng tạo và xác minh mật khẩu.

## 1. Salt là byte ngẫu nhiên, không phải chuỗi ký tự tùy ý

Salt là dữ liệu được chọn bằng **bộ sinh số ngẫu nhiên an toàn cho mật mã (CSPRNG)**, độc lập cho mỗi lần tạo password verifier. Một ví dụ thông dụng là **16 byte ngẫu nhiên**, tương đương 128 bit không gian giá trị trước khi mã hóa.

- **Salt là ngẫu nhiên:** không lấy trực tiếp username, email, ngày sinh, timestamp hoặc chuỗi cố định làm salt.
- **Salt là riêng biệt:** hai lần tạo hash, kể cả với cùng mật khẩu, nên có salt mới được sinh độc lập.
- **Salt không cần giữ bí mật:** thông thường nó được lưu ngay cùng password hash để thư viện có thể xác minh về sau.
- **Pepper là thứ khác:** nếu sử dụng, pepper là bí mật được quản lý độc lập, không nên lưu cạnh bảng hash.
- **Salt không thay thế work factor:** biết salt không ngăn kẻ tấn công thử đoán; Argon2id/scrypt/bcrypt/PBKDF2 phải có tham số chi phí phù hợp.

Ví dụ 16 byte giả định được biểu diễn dưới dạng hex:

```text
Salt bytes (16 byte):
  8e 4a 02 b1 76 2d f9 30 ac 05 6c d8 13 7b e2 49

Hex của CÙNG dãy byte:
  8e4a02b1762df930ac056cd8137be249
```

Hex là **cách hiển thị**, không phải một salt mới. Nếu chuyển từ hex sang Base64 đúng cách, hash được xác minh bằng cùng một dãy byte ban đầu.

### Lưu chuỗi hex khác với dùng các ký tự hex làm salt

Với 16 byte như trên:

- `bytes.fromhex("8e4a02b1...")` tạo lại đúng byte gốc.
- `"8e4a02b1...".encode("utf-8")` tạo ra **32 byte ASCII**, gồm các byte mã hóa ký tự `8`, `e`, `4`, `a`…; đó **không phải** 16 byte salt ban đầu.

Đây là lỗi đặc biệt nguy hiểm khi chuyển giữa các dịch vụ dùng ngôn ngữ lập trình khác nhau. Ở bước xác minh, phải **decode chuỗi salt về byte** rồi mới đưa byte đó vào KDF, thay vì hash chuỗi ký tự biểu diễn.

## 2. Encoding và hashing là hai thao tác khác nhau

**Encoding** chỉ đổi cách biểu diễn, có thể khôi phục lại dữ liệu ban đầu:

```text
16 byte salt --hex encode--> 32 ký tự ASCII
             <--hex decode--

16 byte salt --Base64 encode--> 24 ký tự (có padding)
             <--Base64 decode--
```

**Password hashing** sử dụng mật khẩu, salt và tham số chi phí để tạo giá trị kiểm tra mật khẩu. Không có bước “decode password hash về mật khẩu gốc”:

```mermaid
flowchart TD
    A[CSPRNG sinh salt dạng byte] --> B[Salt bytes]
    B --> C[Password KDF: Argon2id, scrypt, bcrypt hoặc PBKDF2]
    P[Mật khẩu người dùng] --> C
    K[Tham số thuật toán và chi phí] --> C
    C --> D[Derived hash bytes hoặc chuỗi verifier]
    B --> E[Encode salt theo định dạng lưu]
    E --> F[(Bản ghi: thuật toán, tham số, salt, hash)]
    D --> F
    F --> G[Đọc metadata, decode salt và verify]
    G --> H{Mật khẩu ứng viên khớp?}
```

Đừng nhầm **Base64 là mã hóa bảo mật**. Base64 và hex không có khóa và có thể đảo ngược tức thì. Đối thủ đã lấy được CSDL hash thường đọc được cả salt và tham số. Mức bảo vệ đến từ mật khẩu khó đoán, **KDF có chi phí cao**, salt riêng và kiểm soát truy cập dữ liệu; không đến từ việc giấu dạng mã hóa của salt.

## 3. So sánh hex, Base64 và Base64url

Ba biểu diễn thường dùng cho dữ liệu nhị phân:

| Encoding | Bảng ký tự | Padding | 16 byte salt có độ dài | Ưu điểm / lưu ý |
| --- | --- | --- | --- | --- |
| **Hex** | `0-9a-f` hoặc chữ hoa `A-F` | Không cần | **32 ký tự** | Dễ xem, debug và đối chiếu; gấp đôi số ký tự so với byte |
| **Base64 chuẩn RFC 4648** | `A-Z`, `a-z`, `0-9`, `+`, `/` | Thường dùng `=` | **24 ký tự**, thường có `==` ở cuối với 16 byte | Gọn hơn hex; cần quy ước rõ padding |
| **Base64url** | `A-Z`, `a-z`, `0-9`, `-`, `_` | Có thể có hoặc bỏ `=` theo giao thức | **24 ký tự có padding hoặc 22 ký tự không padding** | Thuận tiện cho dữ liệu URL-safe; phải chỉ rõ quy tắc padding |

Mỗi kiểu **có thể biểu diễn cùng một salt 16 byte**; không kiểu nào làm tăng độ ngẫu nhiên của salt. Ví dụ, 16 byte sinh ngẫu nhiên đều vẫn có 128 bit không gian giá trị dù được biểu diễn bằng 32 chữ số hex hay 22 ký tự Base64url không padding.

### Cùng một định dạng nhưng khác quy ước vẫn có thể không tương thích

Cần thống nhất cả:

- **Bảng ký tự:** Base64 chuẩn có `+` và `/`; Base64url thay bằng `-` và `_`.
- **Padding:** một bên yêu cầu dấu `=`, bên còn lại cấm dấu `=`.
- **Chữ hoa/chữ thường:** Base64 **phân biệt chữ hoa/thường**; không được chuyển chữ khi lưu hoặc khi so khớp.
- **Quy tắc canonical:** cùng một dãy byte phải có một cách biểu diễn chuẩn duy nhất theo giao thức.
- **Giới hạn độ dài:** phải kiểm tra độ dài byte **sau khi decode**, không chỉ số ký tự bên ngoài.

Ví dụ 16 byte có thể cho chuỗi Base64url không padding dài 22 ký tự, nhưng điều đó **không có nghĩa 22 ký tự đều là dữ liệu ngẫu nhiên độc lập**. Một số bit ở ký tự cuối bị giới hạn bởi cơ chế mã hóa, và các biến thể không canonical cần được từ chối nếu giao thức yêu cầu một biểu diễn duy nhất.

### Bảng quy đổi nhanh

| Salt gốc | Hex | Base64 có padding | Base64 không padding |
| --- | ---: | ---: | ---: |
| 16 byte | 32 ký tự | 24 ký tự | 22 ký tự |
| 24 byte | 48 ký tự | 32 ký tự | 32 ký tự |
| 32 byte | 64 ký tự | 44 ký tự | 43 ký tự |

Độ dài Base64url có cùng kích thước với Base64 chuẩn khi áp dụng cùng quy tắc padding; khác biệt chủ yếu là bảng ký tự.

## 4. Salt encoding trong chuỗi password hash tự mô tả

Không phải hệ thống nào cũng lưu salt thành một cột riêng. Nhiều thư viện password hashing cung cấp một **chuỗi verifier đã mã hóa đầy đủ**, gồm thuật toán, phiên bản, tham số, salt và kết quả hash. Đây thường là cách đơn giản và ít lỗi hơn so với việc tự xây định dạng.

### Ví dụ Argon2id theo định dạng PHC

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Đây chỉ là **khung minh họa**, không phải một chuỗi hash hợp lệ để verify.

Ý nghĩa:

- `argon2id`: tên biến thể Argon2.
- `v=19`: phiên bản Argon2 trong cú pháp thường gặp.
- `m=65536,t=3,p=1`: chi phí bộ nhớ, số lượt xử lý và mức song song; `m` tính theo KiB.
- `<salt-base64>`: dữ liệu salt được biểu diễn dưới dạng Base64 theo quy ước của định dạng.
- `<hash-base64>`: kết quả dẫn xuất đã mã hóa để lưu dạng văn bản.

Trong các chuỗi PHC thường gặp, giá trị salt và hash dùng dạng Base64 **không padding** theo cú pháp của thư viện. Không được tự ý coi nó là Base64url, thêm dấu `=`, đổi `/` sang `_` hoặc chuyển chữ thường nếu thư viện không quy định vậy.

**Cách tích hợp được ưu tiên:** lưu nguyên chuỗi do thư viện `PasswordHasher.hash()` trả về và gọi `PasswordHasher.verify()` với chuỗi đó. Tránh tự tách `$` và decode salt để xác minh, trừ khi bạn đang xây một bộ chuyển đổi định dạng được đánh giá kỹ lưỡng.

### Ví dụ bcrypt

Chuỗi bcrypt thường có cấu trúc tương tự:

```text
$2b$12$<22-ký-tự-salt><31-ký-tự-hash>
```

Trong định dạng bcrypt phổ biến, **16 byte salt** được biểu diễn thành **22 ký tự** bằng biến thể Base64 của bcrypt, **không giống hoàn toàn Base64 chuẩn**. Bảng chữ cái và cách mã hóa của bcrypt có quy tắc riêng; không lấy hàm Base64 chuẩn rồi gắn kết quả vào chuỗi bcrypt.

Ngoài salt encoding, bcrypt còn có giới hạn đầu vào mật khẩu thường gặp **72 byte**; đó là giới hạn xử lý **mật khẩu**, không phải độ dài salt. Khi duy trì bcrypt legacy, cần để thư viện đáng tin cậy xử lý cả format, salt, phiên bản và giới hạn đầu vào.

### PBKDF2 và scrypt

PBKDF2 và scrypt có thể xuất hiện trong nhiều định dạng lưu khác nhau tùy thư viện hoặc nền tảng. Không tồn tại một chuỗi lưu **duy nhất** mà mọi thư viện PBKDF2/scrypt đều phải dùng. Nếu cần thiết kế format riêng, ít nhất phải ghi:

| Trường | Ví dụ nội dung | Lý do |
| --- | --- | --- |
| `scheme` / `version` | `pbkdf2-hmac-sha256-v2` | Biết parser và thuật toán nào phải dùng |
| `parameters` | PBKDF2: iterations; scrypt: N/r/p | Xác minh đúng work factor của bản ghi |
| `salt_encoding` hoặc quy ước của scheme | `base64url-no-padding` | Biết cách decode chính xác |
| `salt` | Chuỗi biểu diễn của salt ngẫu nhiên | Cung cấp lại đúng byte đã dùng |
| `derived_key` / `digest` | Byte kết quả đã encode | Dùng để so sánh sau khi dẫn xuất |
| `input_policy` khi cần | `utf8-exact-v1` hoặc `nfc-v1` | Nhất quán cách biến mật khẩu Unicode thành byte |

Nếu định dạng đã tự quy định encoding salt, không nhất thiết lưu thêm `salt_encoding` trên từng tài khoản; dùng một **phiên bản scheme** rõ ràng để tránh những bản ghi sử dụng quy tắc lẫn lộn.

## 5. Thiết kế bản ghi để đọc lại an toàn

Một cấu trúc logic minh họa cho PBKDF2 có thể là:

```yaml
password_verifier:
  scheme: "pbkdf2-hmac-sha256-demo-v2"
  iterations: 450000          # Minh họa, không phải số vòng lặp khuyến nghị
  salt_format: "base64url-nopad"
  salt: "<22 ký tự Base64url của 16 byte salt>"
  digest: "<43 ký tự Base64url của 32 byte derived key>"
  input_policy: "utf8-exact-v1"
```

Cả `salt` và `digest` là dữ liệu có thể đọc trong bản ghi, **không phải khóa mã hóa**. `iterations` và `scheme` cũng không phải bí mật. Với ứng dụng nhiều phiên bản, cần biết policy cũ để verify trước khi rehash.

Một schema CSDL thực tế có thể chọn một trong hai cách:

1. **Một cột `password_hash` dạng văn bản** chứa nguyên chuỗi tự mô tả do thư viện tạo; thường được ưu tiên khi thư viện hỗ trợ định dạng ổn định.
2. **Các trường cấu trúc tách biệt** như `scheme`, `parameters`, `salt` và `digest`; hữu ích cho định dạng KDF không có chuỗi chuẩn, nhưng đòi hỏi validation và versioning nghiêm ngặt hơn.

Với trường nhị phân, CSDL có thể lưu salt trực tiếp bằng kiểu `BINARY`/`VARBINARY`/`BYTEA` phù hợp thay vì Base64. Trong trường hợp này, **không cần encode thành văn bản trong CSDL**. Chỉ chuyển sang một dạng văn bản khi phải đi qua JSON, cấu hình hoặc giao thức không hỗ trợ binary và phải decode khi đọc lại.

### Cẩn trọng với collation và xử lý chuỗi

Encoded salt và verifier là dữ liệu **phân biệt từng byte**:

- Tránh thao tác `lowercase`, `uppercase`, `trim` hoặc chuẩn hóa Unicode trên chuỗi Base64/hex/verifier.
- Nếu có so khớp hoặc index theo chuỗi đã encode, phải dùng quy tắc **phân biệt hoa/thường và tương đương theo byte** phù hợp; collation không phân biệt hoa/thường có thể tạo lỗi logic.
- Chọn chiều dài cột đủ chứa **toàn bộ chuỗi verifier**, kể cả khi tham số hay thuật toán đổi trong tương lai; không cắt ngầm phần salt hoặc hash.
- Khi tạo JSON, đảm bảo các ký tự `+`, `/`, `=` và `$` được giữ nguyên theo quy tắc định dạng; đừng nhầm encode cho đường dẫn URL với encode hash.
- Không chèn chuỗi verifier vào URL, log hoặc telemetry chỉ vì nó “không phải mật khẩu bản rõ”. Nó vẫn là dữ liệu xác thực nhạy cảm trong bối cảnh rò rỉ.

## 6. Luồng lưu và xác minh: decode trước khi chạy KDF

Một quy trình cơ bản khi ứng dụng quản lý format riêng:

```mermaid
flowchart TD
    A[Đăng ký / đổi mật khẩu] --> B[CSPRNG tạo salt bytes]
    B --> C[KDF trên mật khẩu + salt bytes + chi phí]
    C --> D[Encode salt và digest bằng quy tắc version cố định]
    D --> E[(Lưu scheme, params, salt text, digest text)]
    E --> F[Đăng nhập: đọc bản ghi và kiểm tra metadata]
    F --> G[Decode salt và digest về byte]
    G --> H[Kiểm tra độ dài và canonical encoding]
    H --> I[KDF lại với mật khẩu ứng viên và salt bytes]
    I --> J[So sánh digest an toàn]
    J --> K{Trùng khớp?}
    K -->|Có| L[Tiếp tục xác thực, cân nhắc rehash]
    K -->|Không| M[Từ chối xác thực]
```

**Ba ranh giới kiểm tra chính:**

1. **Trước decode:** giới hạn kích thước chuỗi, kiểm tra bảng ký tự, version và kiểu dữ liệu; không cho một chuỗi hàng chục MB làm bộ giải mã tốn RAM vô hạn.
2. **Sau decode:** kiểm tra **số byte** salt/digest đúng theo chính sách; không tin số ký tự `salt` bên ngoài làm bằng chứng.
3. **Trước chạy KDF:** chỉ chấp nhận tham số/thuật toán đã được phê duyệt. Một bản ghi bị sửa với work factor cực lớn có thể gây tiêu thụ CPU/RAM bất thường trong lần đăng nhập.

**Không được thay salt lỗi bằng chuỗi rỗng, salt mặc định hoặc salt mới** khi verify. Nếu salt không thể decode hoặc không đúng định dạng, hãy coi bản ghi là lỗi xác minh/cần xử lý dữ liệu, không âm thầm thay giá trị rồi thử lại.

## 7. Python: encode và decode salt một cách canonical

Đoạn mã dưới đây chỉ sử dụng thư viện chuẩn Python. Nó minh họa cách:

- Tạo **16 byte salt ngẫu nhiên** bằng `secrets.token_bytes`.
- Encode dưới dạng **Base64url không padding**.
- Decode có kiểm tra **bảng chữ cái, độ dài, tính canonical**.
- Phân biệt **16 byte ban đầu** với **22 ký tự ASCII** sau khi encode.

```python
import base64
import binascii
import re
import secrets

SALT_SIZE = 16
MAX_ENCODED_CHARS = 128


def b64url_encode_nopad(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def b64url_decode_canonical(text: str, expected_size: int) -> bytes:
    # Không chấp nhận khoảng trắng, padding, dấu + hoặc /.
    if not isinstance(text, str):
        raise ValueError("Expected an encoded text value")
    if len(text) > MAX_ENCODED_CHARS:
        raise ValueError("Encoded input too large")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", text):
        raise ValueError("Invalid Base64url alphabet")

    padded = text + "=" * ((-len(text)) % 4)
    try:
        decoded = base64.b64decode(
            padded, altchars=b"-_", validate=True
        )
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Malformed Base64url") from exc

    if len(decoded) != expected_size:
        raise ValueError("Wrong decoded byte length")

    # Ngăn nhiều chuỗi không canonical cùng giải mã ra một giá trị.
    if b64url_encode_nopad(decoded) != text:
        raise ValueError("Non-canonical Base64url representation")

    return decoded


salt = secrets.token_bytes(SALT_SIZE)
encoded = b64url_encode_nopad(salt)
restored = b64url_decode_canonical(encoded, SALT_SIZE)

assert len(salt) == 16
assert len(encoded) == 22  # Ký tự, không phải byte entropy mới
assert restored == salt
```

### Vì sao kiểm tra canonical?

Ở một số bộ giải mã Base64, những bit padding không dùng hoặc cách viết có/không dấu `=` có thể được xử lý lỏng lẻo. Nếu hệ thống chấp nhận nhiều chuỗi khác nhau đại diện cùng dữ liệu, thao tác so sánh, audit, tạo fingerprint hoặc chuẩn hóa bản ghi có thể trở nên không nhất quán.

Trong ví dụ, decode xong sẽ **encode lại bằng quy tắc đã công bố** rồi so sánh với chuỗi nhập. Những cách viết khác quy ước bị từ chối thay vì được tự động “sửa”. Điều này đặc biệt hữu ích với một schema mới cần định dạng dữ liệu nhất quán. Khi đọc dữ liệu legacy, trước tiên phải biết chính xác format cũ để chuyển đổi có kiểm soát.

**Giới hạn minh họa:** `MAX_ENCODED_CHARS` là hàng rào đơn giản. Một hệ thống thực tế nên ấn định kích thước chính xác cho từng trường theo scheme, giới hạn cả kích thước bản ghi và xử lý lỗi parser riêng. Không dùng đoạn code tự viết này để phân tích chuỗi PHC của Argon2id hoặc định dạng bcrypt.

## 8. Python: tạo và xác minh verifier PBKDF2 có salt encoded

Ví dụ này cho thấy **mật khẩu được đưa vào PBKDF2 cùng salt bytes**, còn chuỗi Base64url chỉ dùng khi lưu. Chúng ta dùng PBKDF2-HMAC-SHA-256 vì thư viện chuẩn có `hashlib.pbkdf2_hmac`, không phải vì đây luôn là lựa chọn tốt nhất cho hệ thống mới. Với hệ thống có thư viện phù hợp, **Argon2id thường được ưu tiên** nhờ tham số memory-hard.

Số vòng lặp trong ví dụ chỉ dùng để minh họa **policy có phiên bản**; không phải ngưỡng khuyến nghị hoặc tuyên bố tuân thủ.

```python
from dataclasses import dataclass
import hashlib
import hmac
import secrets

# Dùng lại b64url_encode_nopad/b64url_decode_canonical ở ví dụ trước.
POLICY = "pbkdf2-sha256-example-v1"
ITERATIONS = 450_000  # Chỉ minh họa, cần benchmark/chính sách thực tế
SALT_SIZE = 16
DIGEST_SIZE = 32
MAX_PASSWORD_BYTES = 1024


@dataclass(frozen=True)
class Verifier:
    policy: str
    iterations: int
    salt_b64url: str
    digest_b64url: str


def password_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("Password must be a string")
    # Chính sách minh họa: UTF-8 nguyên bản, không tự trim/normalize.
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password input too long")
    return raw


def derive(password: str, salt_bytes: bytes) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes(password),
        salt_bytes,
        ITERATIONS,
        dklen=DIGEST_SIZE,
    )


def register(password: str) -> Verifier:
    salt_bytes = secrets.token_bytes(SALT_SIZE)
    digest_bytes = derive(password, salt_bytes)
    return Verifier(
        policy=POLICY,
        iterations=ITERATIONS,
        salt_b64url=b64url_encode_nopad(salt_bytes),
        digest_b64url=b64url_encode_nopad(digest_bytes),
    )


def verify(candidate: str, record: Verifier) -> bool:
    # Không nhận work factor tùy ý từ bản ghi.
    if record.policy != POLICY or record.iterations != ITERATIONS:
        raise ValueError("Unsupported verifier policy")

    salt_bytes = b64url_decode_canonical(
        record.salt_b64url, SALT_SIZE
    )
    expected = b64url_decode_canonical(
        record.digest_b64url, DIGEST_SIZE
    )
    actual = derive(candidate, salt_bytes)
    return hmac.compare_digest(actual, expected)


record = register("Passphrase ví dụ bằng tiếng Việt")
assert verify("Passphrase ví dụ bằng tiếng Việt", record)
assert not verify("Mật khẩu khác", record)
```

Đoạn code này là **ví dụ ghép cùng các hàm encode/decode ở mục 7**, không phải hai file độc lập có thể chạy riêng nếu chưa nhập lại các hàm hỗ trợ. Bản ghi `Verifier` cần được serialize có cấu trúc khi lưu; không ghi mật khẩu bản rõ vào CSDL hoặc log. Trong production, parser, validation, giới hạn tác vụ và các lỗi backend phải được kiểm tra đầy đủ. Không che giấu lỗi dữ liệu hỏng như thể đó chỉ là mật khẩu sai; phản hồi bên ngoài vẫn nên dùng thông báo không tiết lộ chi tiết xác thực.

Nếu chính sách chuyển từ `450_000` sang số vòng lặp khác hoặc từ PBKDF2 sang Argon2id, hệ thống **phải xác minh bản ghi cũ theo policy cũ trước**, rồi mới hash lại từ mật khẩu vừa nhập, với salt mới và tham số mới. Không lấy số vòng lặp mới để xác minh trực tiếp digest cũ.

## 9. Khi dùng Argon2id, nên để thư viện lo salt encoding

Với `argon2-cffi`, API `PasswordHasher` cung cấp phép hash và verify trên chuỗi đã mã hóa. Thư viện xử lý sinh salt, lưu tham số và encoding theo định dạng mà nó hỗ trợ:

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, ví dụ để đo tải
    time_cost=3,
    parallelism=1,
)

stored_hash = hasher.hash("Mật khẩu Unicode ví dụ")

try:
    valid = hasher.verify(stored_hash, "Mật khẩu Unicode ví dụ")
except (InvalidHashError, VerificationError):
    valid = False

assert valid

# Nếu policy cost hiện hành khác với cost trong stored_hash,
# chỉ đề nghị rehash SAU KHI xác minh đúng.
if valid and hasher.check_needs_rehash(stored_hash):
    new_stored_hash = hasher.hash("Mật khẩu Unicode ví dụ")
    # Ứng dụng thực tế cập nhật CSDL có điều kiện theo hash cũ.
```

**Lưu ý:** đoạn mã dùng mật khẩu giả lập để minh họa, không in giá trị hash và không lưu mật khẩu trong mã ứng dụng production. Các tham số `m/t/p` cần được benchmark trên tải và tài nguyên thực tế. Đặc biệt, một phép Argon2id dùng 64 MiB theo cấu hình có thể gây áp lực bộ nhớ đáng kể khi nhiều lượt verify chạy đồng thời.

### Vì sao không tự parse PHC để “lấy salt”?

Mỗi định dạng có thể có quy tắc khác nhau về vị trí trường, thứ tự tham số, bảng chữ cái, padding và phiên bản. Tự parse dễ dẫn đến:

- Giải mã theo Base64url trong khi định dạng yêu cầu một biến thể khác.
- Bỏ qua tham số `m/t/p` cũ, dùng sai chi phí khi verify.
- Cắt nhầm các ký tự `$` hoặc xử lý sai định dạng bcrypt vốn gộp salt và hash.
- Chấp nhận dữ liệu không canonical hoặc chuỗi quá dài gây tiêu tốn bộ nhớ.
- Thiếu cơ chế nâng cấp và tương thích thư viện.

Nếu không có yêu cầu chuyển đổi dữ liệu đặc biệt, **lưu nguyên kết quả `hash()`, xác minh bằng `verify()` và nâng cấp bằng `check_needs_rehash()`** là đường đi đơn giản hơn, ít nguy cơ lỗi encoding.

## 10. Migration: đổi encoding mà không làm thay salt

Giả sử CSDL cũ lưu `salt_hex`, còn schema mới muốn lưu `salt_b64url`. Đây là một thay đổi **cách biểu diễn**, không phải thay đổi thuật toán hay mật khẩu.

Quy trình đúng là:

1. Xác định định dạng và chiều dài salt cũ, giải mã **hex → byte**.
2. Kiểm tra số byte đúng theo scheme cũ.
3. Mã hóa **cùng byte đó → Base64url** theo quy tắc mới.
4. Lưu phiên bản định dạng mới cùng tham số KDF/digest gốc, nếu giao thức cho phép.
5. Kiểm tra bằng một tập bản ghi thử nghiệm rằng **decode hai biểu diễn cho ra cùng byte**, và việc verify không đổi.

```python
import base64

old_salt_hex = "8e4a02b1762df930ac056cd8137be249"
salt_bytes = bytes.fromhex(old_salt_hex)
new_salt_b64url = (
    base64.urlsafe_b64encode(salt_bytes).rstrip(b"=").decode("ascii")
)

assert len(salt_bytes) == 16
assert b64url_decode_canonical(new_salt_b64url, 16) == salt_bytes
```

Đoạn code trên dùng lại hàm `b64url_decode_canonical` ở mục 7 để kiểm tra vòng đi-về.

Nếu chỉ thay cách encode salt và **giữ nguyên byte, KDF, tham số, đầu vào mật khẩu và digest**, việc xác minh có thể tiếp tục thành công mà **không cần biết mật khẩu bản rõ**. Tuy nhiên, nếu thay salt bytes thực sự hoặc thay cách xử lý mật khẩu, kết quả KDF sẽ khác; cần tạo lại verifier **từ mật khẩu người dùng nhập sau khi xác minh thành công**, hoặc yêu cầu đặt lại mật khẩu.

### Kế hoạch migration trên hệ thống đang chạy

- Định nghĩa rõ `format_version` hoặc `scheme` để backend nhận biết cả bản ghi mới và cũ trong thời gian chuyển đổi.
- Triển khai bộ đọc hỗ trợ format cũ và mới trước khi ghi dữ liệu mới; tránh việc một replica đăng nhập không hiểu format vừa được replica khác ghi.
- Thực hiện chuyển đổi từng nhóm dữ liệu có kiểm tra; ghi số bản ghi thành công/thất bại, không ghi salt, digest hay mật khẩu vào log chẩn đoán khi không cần thiết.
- Dùng cập nhật có điều kiện theo version hoặc dữ liệu cũ, tránh ghi đè khi người dùng đổi mật khẩu đồng thời.
- Bảo vệ backup lịch sử; bản backup cũ có thể vẫn dùng schema cũ và cần bộ khôi phục/verifier tương ứng.
- Giữ đường đặt lại mật khẩu an toàn cho các bản ghi không thể xác minh hoặc chuyển đổi đáng tin cậy.

## 11. Những lỗi salt encoding thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Dùng `username.encode()` làm salt | Salt dự đoán được và có thể trùng hoặc không ngẫu nhiên | Sinh bằng CSPRNG riêng cho mỗi bản ghi |
| Dùng **chuỗi Base64 UTF-8** làm salt thay vì decode | Byte đưa vào KDF khác byte ban đầu; verify thất bại hoặc format không tương thích | Decode Base64 về byte trước KDF |
| Đọc hex bằng `.encode("utf-8")` thay cho `bytes.fromhex()` | Tăng chiều dài và đổi nội dung salt | Giải mã đúng kiểu biểu diễn |
| Coi Base64url và Base64 PHC là một | Nhầm `-`/`_` với `+`/`/` hoặc quy tắc padding | Theo đúng spec của format/thư viện |
| Dùng Base64 chuẩn để tự dựng chuỗi bcrypt | Bcrypt có biến thể Base64 riêng | Để thư viện bcrypt tạo/verify chuỗi |
| Lấy số ký tự encoded làm số byte entropy | Đánh giá sai độ dài và nguồn ngẫu nhiên | Đo `len(decoded_bytes)` và xác nhận CSPRNG |
| Tự thêm/xóa `=`, `trim` hoặc chuyển chữ thường | Tạo chuỗi không canonical hoặc không còn đúng format | Phiên bản hóa quy ước; encode/decode nhất quán |
| Lưu `VARCHAR` quá ngắn và bị cắt ngầm | Salt hoặc verifier bị mất dữ liệu; login thất bại | Chọn kiểu/cỡ cột phù hợp, từ chối khi vượt giới hạn |
| Chấp nhận salt text không giới hạn độ dài | Có thể gây tốn CPU/RAM trong decode hoặc parser | Kiểm tra scheme và chiều dài đầu vào trước decode |
| Tin trực tiếp tham số KDF lấy từ bản ghi không hợp lệ | Bản ghi bị sửa có thể yêu cầu chi phí lớn gây DoS | Giới hạn thuật toán, phiên bản và cost được phép |
| Khi decode lỗi thì dùng salt rỗng hoặc salt mới | Thay đổi kết quả xác minh và che giấu lỗi dữ liệu | Từ chối bản ghi lỗi, điều tra hoặc reset mật khẩu |
| Đổi salt bytes trong migration mà giữ nguyên digest | Không thể verify cùng mật khẩu theo công thức cũ | Chỉ re-encode cùng byte; đổi salt thật cần rehash |
| Log toàn bộ encoded verifier để debug | Tăng bề mặt rò rỉ dữ liệu cho tấn công ngoại tuyến | Chỉ log metadata và mã lỗi đã lọc bí mật |

## 12. Kiểm thử end-to-end cho salt encoding

Ngoài kiểm tra từng hàm encode/decode, cần xác minh toàn bộ quy trình đăng ký, đăng nhập, nâng cấp và phục hồi:

| Ca kiểm thử | Kết quả cần đạt |
| --- | --- |
| Sinh 16 byte salt và encode/decode qua Base64url | Trả lại **đúng 16 byte ban đầu** |
| Cùng mật khẩu nhưng đăng ký hai lần | Hash khác nhau vì thư viện sinh salt riêng |
| Giải mã salt bằng hàm sai hoặc dùng text UTF-8 làm salt | Bộ kiểm thử phát hiện kết quả không tương đương |
| Chữ hoa/thường trong Base64 bị đổi | Parser từ chối hoặc xác minh không thành công; không tự sửa |
| Padding không canonical hoặc ký tự ngoài bảng chữ cái | Parser từ chối có kiểm soát |
| Salt sau decode thiếu hoặc thừa byte | Từ chối trước khi gọi KDF |
| Metadata yêu cầu cost quá cao hoặc phiên bản không biết | Từ chối/ghi nhận lỗi dữ liệu, không thực thi KDF tùy ý |
| Mật khẩu Unicode có dấu ở đăng ký và đăng nhập | Cùng một chính sách Unicode/UTF-8, xác minh ổn định |
| Đổi salt hex sang Base64url nhưng giữ nguyên byte | Verifier cũ vẫn xác minh đúng theo định dạng mới |
| Rehash từ Argon2id cost cũ sang cost mới | Salt mới và hash mới chỉ xuất hiện sau verify thành công |
| CSDL khôi phục từ backup còn format cũ | Bộ đọc nhận diện format cũ và xác minh theo metadata lưu |
| Hai replica dùng phiên bản ứng dụng khác nhau trong rollout | Cả hai vẫn hiểu format đã được phép đọc hoặc rollout được điều phối tránh lỗi |

### Kiểm thử thuộc tính thay vì chỉ vài ví dụ cố định

Với mỗi byte salt ngẫu nhiên được tạo trong môi trường thử nghiệm, kiểm tra thuộc tính:

```text
decode(encode(salt_bytes)) == salt_bytes
```

Thử với các byte `0x00`, `0xff`, byte có bit cao và các dãy có nhiều byte `0x00` để tránh giả định salt là văn bản UTF-8 hợp lệ. Cũng nên thử các chuỗi sai định dạng như có dấu cách, có padding khi quy tắc cấm, hoặc có ký tự `+` trong Base64url không padding.

Test Unicode cho **mật khẩu** là một nhóm kiểm thử riêng: byte salt không cần Unicode normalization; mật khẩu Unicode phải được biến thành byte theo đúng chính sách đã sử dụng khi tạo hash, chẳng hạn UTF-8 nguyên bản hoặc NFC rồi UTF-8.

## 13. Tình huống thực hành

### Tình huống A — Chuỗi salt dài 22 ký tự

Một bản ghi có salt Base64url không padding gồm 22 ký tự. Developer kết luận rằng salt chứa **22 byte ngẫu nhiên**.

**Câu hỏi:** Kết luận này có đúng không?

**Gợi ý trả lời:** Không. Với cách mã hóa này, 22 ký tự thường có thể biểu diễn **16 byte** salt. Phải decode theo định dạng rồi kiểm tra độ dài byte, không dựa vào độ dài chuỗi bên ngoài để suy entropy.

### Tình huống B — Dùng nhầm text của salt

Luồng đăng ký gọi KDF với `salt_bytes`, nhưng luồng đăng nhập đọc chuỗi hex từ CSDL rồi gọi `salt_hex.encode("utf-8")` trước khi verify.

**Câu hỏi:** Vì sao người dùng không đăng nhập được dù mật khẩu đúng?

**Gợi ý trả lời:** Luồng đăng nhập sử dụng byte của **ký tự hex**, không phải byte salt gốc. Phải gọi `bytes.fromhex(salt_hex)` để khôi phục đúng salt ban đầu.

### Tình huống C — Trích salt từ bcrypt bằng Base64 chuẩn

Nhóm kỹ thuật muốn chuyển 16 byte salt của bcrypt sang cột riêng. Họ lấy 22 ký tự trong chuỗi bcrypt và decode bằng Base64url chuẩn rồi dùng lại khi tạo hash mới.

**Câu hỏi:** Điều gì chưa đúng?

**Gợi ý trả lời:** bcrypt có quy tắc Base64 riêng. Không được giả định 22 ký tự là Base64url chuẩn; phải dùng chức năng thư viện hoặc bộ chuyển đổi được kiểm thử theo định dạng bcrypt, tốt nhất tiếp tục lưu và verify chuỗi bcrypt nguyên vẹn trong hệ thống cũ.

### Tình huống D — Chuyển hex sang Base64url

Hệ thống cũ lưu salt bằng hex và digest PBKDF2, hệ thống mới cần Base64url. Nhóm vận hành muốn tạo salt ngẫu nhiên mới cho mọi bản ghi rồi giữ nguyên digest.

**Câu hỏi:** Có giữ được khả năng xác minh không?

**Gợi ý trả lời:** Không. Thay salt bytes đổi kết quả KDF. Nếu chỉ đổi encoding, hãy decode hex về byte rồi encode lại **đúng cùng dãy byte** thành Base64url. Nếu cần salt mới, phải tạo verifier mới từ mật khẩu được xác minh hợp lệ.

### Tình huống E — Hash có salt đúng nhưng mật khẩu yếu

Một bản backup chứa hàng chục nghìn hash Argon2id với salt ngẫu nhiên riêng, chuỗi PHC đầy đủ và tham số đã được benchmark. Một số tài khoản vẫn bị chiếm vì dùng mật khẩu rất phổ biến.

**Câu hỏi:** Có phải salt encoding không an toàn?

**Gợi ý trả lời:** Không nhất thiết. Salt encoding chỉ là cách lưu salt, không ngăn đối thủ thử mật khẩu phổ biến. Cần kiểm tra độ mạnh mật khẩu, MFA, bảo vệ backup và luồng đăng nhập, trong khi tiếp tục duy trì Argon2id với chi phí phù hợp.

## 14. Checklist cho schema và code review

1. **Nguồn sinh salt:** CSPRNG, mỗi lần tạo password verifier một salt mới; không lấy trực tiếp dữ liệu người dùng.
2. **Đơn vị rõ ràng:** biết số **byte** salt sau decode, không suy từ chiều dài chuỗi hex/Base64.
3. **Quy ước encoding duy nhất theo scheme:** hex, Base64, Base64url, PHC hoặc bcrypt; ghi rõ bảng chữ cái/padding.
4. **Ưu tiên API thư viện:** khi có chuỗi verifier tự mô tả, lưu nguyên và gọi `verify` thay vì tự parse.
5. **Nếu lưu format riêng:** ghi thuật toán, phiên bản, cost, salt, digest và phiên bản xử lý mật khẩu Unicode nếu cần.
6. **Không thao tác làm biến đổi encoded data:** không trim/casefold, không chuẩn hóa Unicode, không cắt ngầm hoặc dùng collation sai.
7. **Parser nghiêm ngặt:** giới hạn kích thước, kiểm tra alphabet, canonical encoding, độ dài byte và dữ liệu hỏng.
8. **Rào chắn KDF:** validate thuật toán và tham số trước khi thực thi; giới hạn RAM, CPU và số yêu cầu đồng thời.
9. **Migration an toàn:** đổi encoding mà giữ nguyên salt bytes; nếu đổi salt bytes, phải rehash từ mật khẩu đúng.
10. **Bảo vệ CSDL/backup:** salt không cần bí mật nhưng password verifier là dữ liệu nhạy cảm, cần phân quyền và bảo vệ truy cập.
11. **Kiểm thử khôi phục:** xác minh được bản ghi cũ khi đọc backup; có đường đặt lại mật khẩu nếu dữ liệu hoặc format không khôi phục an toàn.
12. **Đánh giá toàn bộ mô hình bảo mật:** salt riêng kết hợp thuật toán Argon2id/scrypt/bcrypt/PBKDF2 cấu hình đúng, mật khẩu mạnh, MFA và giám sát bất thường.

**Salt encoding là cam kết bảo toàn dữ liệu, không phải lớp mã hóa bí mật.** Dù chọn hex, Base64 hay định dạng tự mô tả của Argon2id/bcrypt, điều quan trọng là **luôn đưa lại đúng salt bytes vào thuật toán xác minh với đúng tham số và quy tắc đầu vào đã dùng khi tạo hash**. Để giảm lỗi, ưu tiên để thư viện password hashing xử lý cả sinh salt, định dạng lưu và verify; nếu buộc phải tự thiết kế schema, hãy phiên bản hóa, giới hạn dữ liệu đầu vào, kiểm tra canonical và thử nghiệm cả đường migration/restore.
