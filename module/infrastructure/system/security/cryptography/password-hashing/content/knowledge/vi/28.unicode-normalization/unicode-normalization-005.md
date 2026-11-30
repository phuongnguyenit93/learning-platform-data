# Truncation theo byte

**Truncation theo byte** là việc chỉ giữ một số byte đầu của mật khẩu hoặc dữ liệu đầu vào rồi bỏ phần còn lại. Trong xử lý mật khẩu, đây không phải một thao tác vô hại: nếu hệ thống âm thầm chỉ dùng **tiền tố** của mật khẩu để xác minh, nhiều chuỗi mà người dùng coi là khác nhau có thể trở thành **cùng một bí mật đối với máy chủ**. Với **Unicode và UTF-8**, rủi ro khó nhìn thấy hơn vì một ký tự có thể chiếm nhiều byte, và ranh giới cắt có thể nằm **giữa** các byte của cùng một ký tự.

Bài **“Truncation theo byte”** thuộc chương **Unicode và chuẩn hóa** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Bài giải thích đơn vị byte, code point và grapheme; ví dụ giới hạn lịch sử **72 byte của nhiều triển khai bcrypt**; quan hệ giữa Unicode normalization với byte length; cách kiểm tra độ dài mà **không cắt ngắn**; cách tích hợp với **Argon2id, scrypt, bcrypt, PBKDF2**, salt, work factor và di trú bản ghi mật khẩu cũ.

> **Nguyên tắc:** Mật khẩu phải được xác minh theo **toàn bộ giá trị đã được chấp nhận** với quy tắc chuyển thành byte nhất quán. Nếu đầu vào vượt giới hạn kỹ thuật, hãy **từ chối rõ ràng**, không tự cắt `password[:N]` hoặc `password_bytes[:N]` rồi tiếp tục hash như thể đầy đủ.

## 1. Truncation nghĩa là gì?

Giả sử một ứng dụng quyết định chỉ dùng 8 byte đầu vào:

```text
Password A:  "abcdefgh-ORIGINAL"
Password B:  "abcdefgh-ATTACKER"
                           │
                cắt còn 8 byte đầu
                           ▼
Truncated A: "abcdefgh"
Truncated B: "abcdefgh"
```

Nếu cả đăng ký và đăng nhập đều băm **chỉ 8 byte đầu**, hai mật khẩu khác nhau ở hậu tố đều được kiểm tra như cùng một giá trị. Đây là **sự đồng nhất đầu vào do cắt ngắn**, không phải một cuộc tấn công phá tính chống va chạm của Argon2id hay bcrypt.

Khi mật khẩu gốc có 100 ký tự nhưng hệ thống chỉ dùng 72 byte, người dùng có thể tin phần còn lại tăng độ khó đoán; thực tế phần đó **không tham gia xác minh** trong những triển khai truncate âm thầm.

### 1.1. Ba hành vi khác nhau khi vượt giới hạn

| Hành vi | Ví dụ | Đánh giá |
| --- | --- | --- |
| **Từ chối rõ** | “Mật khẩu vượt kích thước hỗ trợ” và không ghi hash | Có thể chấp nhận nếu giới hạn hợp lý, thống nhất và được công bố |
| **Chấp nhận toàn bộ** | Mọi byte hợp lệ của mật khẩu được đưa vào KDF theo giao thức đã chọn | Mong muốn khi giới hạn tài nguyên cho phép |
| **Âm thầm cắt** | Giữ `password_bytes[:72]` và bỏ phần còn lại | **Không an toàn** vì tạo các mật khẩu khác nhau nhưng tương đương khi verify |

Không phải mọi thư viện có giới hạn đầu vào đều truncate; một số **ném lỗi** nếu byte length vượt ngưỡng. Vì vậy phải xác định hợp đồng API và phiên bản thư viện thật đang dùng, không suy từ tên thuật toán.

## 2. “72 byte” không có nghĩa “72 ký tự”

**Byte** là đơn vị độ dài của dãy byte đưa vào thư viện mật mã. **Unicode code point** là đơn vị giá trị ký tự. **Grapheme cluster** là nhóm code point người dùng thường cảm nhận là một ký tự hiển thị. Ba đơn vị này có thể rất khác nhau.

| Dữ liệu minh họa | Code point | Byte UTF-8 | Ghi chú |
| --- | ---: | ---: | --- |
| `A` | 1 | 1 | ASCII |
| `é` dạng dựng sẵn (`U+00E9`) | 1 | 2 | Một ký tự hiển thị, hai byte |
| `e\u0301` (e + dấu sắc tổ hợp) | 2 | 3 | Thường hiển thị tương tự é |
| `🔐` | 1 | 4 | Emoji nằm ngoài BMP |
| `🔐🔐🔐` | 3 | 12 | Ba biểu tượng nhưng 12 byte |

Với ví dụ 72 byte:

```text
72 chữ cái ASCII: 72 × 1 byte = 72 byte
36 ký tự "é":    36 × 2 byte = 72 byte (nếu dạng dựng sẵn)
18 emoji "🔐":   18 × 4 byte = 72 byte

Thêm một emoji thứ 19:
  19 × 4 byte = 76 byte, vượt 72 byte
```

Nếu frontend cho phép “tối đa 72 ký tự” nhưng thư viện phía backend chỉ xử lý 72 **byte**, mật khẩu nhiều dấu tiếng Việt hoặc emoji có thể vượt ngưỡng dù UI vẫn báo hợp lệ.

### 2.1. Ví dụ Python: nhìn cùng lúc code point và byte

```python
import unicodedata

examples = [
    "A",
    "\u00e9",       # é dựng sẵn
    "e\u0301",      # e + combining acute accent
    "🔐",
    "🔐" * 19,
]

for value in examples:
    raw = value.encode("utf-8", errors="strict")
    print(
        "code_points=", len(value),
        "utf8_bytes=", len(raw),
        "nfc_bytes=", len(
            unicodedata.normalize("NFC", value).encode("utf-8")
        ),
    )

assert len("🔐" * 19) == 19
assert len(("🔐" * 19).encode("utf-8")) == 76
```

`len(password)` trong Python thường đếm **code point**, không đếm byte UTF-8. Trong JavaScript, `String.length` lại đếm **UTF-16 code unit**, nên với một emoji đơn nó thường trả 2.

### 2.2. JavaScript/Node.js: đếm đúng đơn vị

```javascript
const example = "🔐".repeat(19);
const units = example.length; // UTF-16 code units
const points = Array.from(example).length; // Unicode code points
const bytes = Buffer.byteLength(example, "utf8");

console.assert(units === 38);
console.assert(points === 19);
console.assert(bytes === 76);
```

Trong code thực, frontend có thể dùng bộ đếm ký tự để hướng dẫn người dùng, nhưng **server phải thực thi** chính sách độ dài và byte encoding theo cùng một giao thức đã được định nghĩa.

## 3. Ranh giới cắt có thể nằm giữa một ký tự UTF-8

Đây là rủi ro đặc trưng của **truncation theo byte**, không chỉ của “mật khẩu dài”.

Ví dụ mật khẩu bắt đầu bằng **71 byte ASCII**, tiếp theo là chữ `é` (dạng dựng sẵn, 2 byte UTF-8), rồi một hậu tố:

```text
71 ký tự "A"    -> 71 byte:  41 41 41 ... 41
"é"             ->  2 byte:  C3 A9
"-suffix"       -> nhiều byte ASCII

                       byte thứ 72
                            │
                            ▼
... 41 41 41  C3 | A9 2D 73 75 66 66 69 78 ...
                  ^  cắt tại ranh giới 72 byte
```

Nếu chỉ giữ 72 byte đầu, phần byte cuối cùng là `C3`: nó là **byte mở đầu của một chuỗi UTF-8 chưa hoàn chỉnh**. Kết quả cắt không còn là chuỗi UTF-8 hợp lệ. Tùy API:

- Một thư viện băm nhận **byte tùy ý** có thể vẫn xử lý tiền tố này như dữ liệu nhị phân.
- Một thành phần cố **giải mã lại thành UTF-8** có thể ném lỗi, thay byte không hợp lệ bằng ký tự thay thế hoặc xử lý khác nhau theo cấu hình.
- Một hệ thống đặt giới hạn theo **code point** thay vì byte sẽ có kết quả khác.

**Không có cơ chế chuẩn chung “cắt cho vừa ký tự” cho password hashing.** Cắt ở ranh giới ký tự vẫn là truncation và vẫn khiến hậu tố của mật khẩu không được kiểm tra. Cách xử lý đúng là **không cắt**; nếu cần giới hạn, từ chối toàn bộ giá trị vượt ngưỡng.

### 3.1. Minh họa an toàn bằng byte, không băm mật khẩu thật

```python
prefix = "A" * 71
full_bytes = (prefix + "é" + "-suffix").encode("utf-8")

assert len(prefix.encode("ascii")) == 71
assert full_bytes[71:73] == b"\xc3\xa9"

# CHỈ minh họa hành vi sai; KHÔNG dùng phép cắt này để hash.
wrongly_truncated = full_bytes[:72]
assert wrongly_truncated[-1:] == b"\xc3"

try:
    wrongly_truncated.decode("utf-8", errors="strict")
except UnicodeDecodeError:
    pass  # đúng: tiền tố đã bị cắt giữa ký tự UTF-8
else:
    raise AssertionError("Expected incomplete UTF-8 sequence")
```

Trong hệ thống có thể dùng bcrypt, kể cả khi thư viện xử lý byte cắt như một chuỗi nhị phân hợp lệ, việc **bỏ phần hậu tố** vẫn làm mất ý nghĩa bảo mật của mật khẩu mà người dùng đã nhập.

## 4. Bcrypt và giới hạn lịch sử 72 byte

Nhiều triển khai bcrypt truyền thống có **giới hạn hiệu lực khoảng 72 byte** đối với mật khẩu đầu vào. Một số phiên bản/thư viện **bỏ qua phần sau 72 byte**; các triển khai khác có thể **từ chối** mật khẩu dài thay vì cắt ngắn. Một số phiên bản bcrypt cũ còn có quy tắc xử lý byte null hoặc byte encoding đặc thù: cần kiểm tra **chính phiên bản và thư viện đã tạo hash**.

### 4.1. Hai mật khẩu dài khác nhau có thể được chấp nhận như nhau

Với triển khai bcrypt **cắt còn 72 byte đầu**:

```text
P1 = "x" × 72 + "GREEN"
P2 = "x" × 72 + "RED"

UTF-8(P1)[:72] = "x" × 72
UTF-8(P2)[:72] = "x" × 72

Nếu bcrypt chỉ nhận 72 byte đầu, cùng salt và cost:
  bcrypt(P1) theo triển khai đó == bcrypt(P2) theo triển khai đó
```

Sự tương đương này đến từ **quy tắc bỏ byte đầu vào**, không có nghĩa hai chuỗi đã tạo được *cryptographic collision* trong toàn bộ thuật toán. Người dùng có thể thay phần cuối và tưởng mật khẩu đã thay đổi, trong khi đầu vào thực sự được bcrypt sử dụng vẫn giống cũ.

Với mật khẩu gồm ký tự nhiều byte, ranh giới 72 byte xảy ra sớm hơn nhiều so với 72 code point; ví dụ **18 emoji bốn byte** đã chiếm hết 72 byte. Phần emoji thứ 19 và mọi hậu tố có thể bị bỏ qua trong những triển khai truncate âm thầm.

### 4.2. Không âm thầm cắt trong ứng dụng

```python
# SAI: tự tạo hành vi truncation.
legacy_style = password.encode("utf-8")[:72]

# SAI: cắt theo ký tự rồi hy vọng phù hợp giới hạn byte.
also_wrong = password[:72]
```

Không dùng hai phép cắt trên để tạo hash mật khẩu mới. Nếu tổ chức vẫn phải sử dụng bcrypt cho tài khoản mới:

1. Xác minh **hợp đồng byte length thật** của phiên bản thư viện đang triển khai.
2. Kiểm tra độ dài theo byte **trước** khi gọi bcrypt; không biến mật khẩu dài thành tiền tố ngắn hơn một cách im lặng.
3. Nếu giới hạn của thư viện ngắn hơn mức hỗ trợ mật khẩu dài mà chính sách đặt ra, cân nhắc chuyển sang **Argon2id** hoặc giải pháp đã được đánh giá phù hợp thay vì áp đặt trần gây hại.
4. Cung cấp lỗi rõ ràng khi input không được hỗ trợ; kiểm thử ký tự Unicode nhiều byte.
5. Không tự xây “bcrypt + băm sơ bộ” bằng cách ghép tùy ý hai thuật toán, vì có rủi ro về encoding, byte null, độ dài, định dạng và kiểm toán.

### 4.3. Có thể pre-hash trước bcrypt không?

Một số thiết kế được nghiên cứu dùng **pre-hashing có domain separation và encoding thích hợp** để xử lý mật khẩu dài trước khi đưa kết quả vào bcrypt, hoặc dùng **HMAC với khóa bí mật được quản lý** theo chính sách đặc biệt. Nhưng đây không phải thay đổi có thể tự tiện áp dụng:

- `bcrypt(SHA256(password))` có thể xử lý **digest thô chứa byte null** khác nhau giữa các triển khai, và không tương thích với bản ghi bcrypt cũ.
- `bcrypt(base64(SHA256(password)))` là **một giao thức mới**, không phải bcrypt mật khẩu gốc; phải định nghĩa rõ encoding, salt, độ dài, phiên bản và việc verify/rehash.
- Nếu dùng pepper/HMAC, phải quản lý khóa riêng khỏi database, thiết kế xoay vòng và xử lý mất khóa.

Đối với hệ thống mới, dùng một **password hashing API cấp cao** như Argon2id thường đơn giản và dễ kiểm toán hơn việc tự lắp thêm lớp để vượt giới hạn của bcrypt.

## 5. Unicode normalization thay đổi byte length và tính tương đương

**Unicode normalization** là phép biến đổi chuỗi Unicode sang một dạng biểu diễn được quy ước. Ví dụ, cùng ký tự hiển thị “é” có thể được biểu diễn bằng một code point dựng sẵn hoặc hai code point gồm `e` và dấu sắc kết hợp.

```text
Không normalize:
  "é"         U+00E9         UTF-8 C3 A9       (2 byte)
  "e" + "́"    U+0065 U+0301  UTF-8 65 CC 81    (3 byte)

NFC:
  hai biểu diễn trên thường được chuẩn hóa thành U+00E9
```

Khi áp dụng một dạng normalization, **byte length có thể đổi**. Điều đó ảnh hưởng việc kiểm tra độ dài và đôi khi thay đổi **vị trí ranh giới 72 byte** của một triển khai bcrypt cũ.

### 5.1. Các dạng thường gặp

| Dạng | Ý nghĩa khái quát | Lưu ý khi dùng với mật khẩu |
| --- | --- | --- |
| **NFC** | Chuẩn hóa canonical và ưu tiên dạng dựng sẵn khi phù hợp | Có thể khiến hai biểu diễn Unicode tương đương thành cùng một byte sequence |
| **NFD** | Canonical decomposition | Có thể tăng số code point/byte cho một số ký tự |
| **NFKC** | Compatibility decomposition rồi composition | Có thể gộp thêm các ký tự **khác về cách biểu diễn/ý nghĩa**, cần đánh giá thận trọng |
| **NFKD** | Compatibility decomposition | Cũng có thể thay đổi nhiều biểu diễn ngoài tương đương canonical |
| **Không normalize** | Giữ nguyên chuỗi/byte được cung cấp sau encoding theo chính sách | Cần nhất quán tuyệt đối giữa create và verify |

**Không có quy tắc “luôn dùng NFC” hoặc “luôn dùng NFKC” phù hợp mọi hệ thống mật khẩu.** Chọn chính sách Unicode dựa trên đặc tả xác thực và yêu cầu tương thích của sản phẩm, đặc biệt nếu đã có hash cũ. Nếu chính sách hiện hành yêu cầu chuẩn hóa, phải làm **trước khi kiểm tra byte length và trước KDF**, dùng đúng một quy tắc cho cả tạo và xác minh.

### 5.2. Ví dụ Python về thay đổi số byte

```python
import unicodedata

a = "\u00e9"
b = "e\u0301"

assert a != b                  # hai chuỗi code point khác nhau
assert a.encode("utf-8") != b.encode("utf-8")
assert len(a.encode("utf-8")) == 2
assert len(b.encode("utf-8")) == 3

assert unicodedata.normalize("NFC", a) == (
    unicodedata.normalize("NFC", b)
)
```

Trên giao diện, hai chuỗi có thể trông giống nhau; nếu đăng ký dùng dạng thứ nhất nhưng đăng nhập biến đổi thành dạng thứ hai, phép verify sẽ thất bại khi hai bên đưa **các byte khác nhau** vào KDF.

### 5.3. Không được tự thay đổi nghĩa mật khẩu

Những thao tác sau không phải normalization vô hại:

```python
# Không áp dụng mù quáng cho mật khẩu người dùng:
password = password.strip()
password = password.lower()
password = password.replace(" ", "")
```

Khoảng trắng đầu/cuối, chữ hoa, chữ thường và dấu tiếng Việt có thể là một phần bí mật người dùng cố ý đặt. Nếu ứng dụng tự xóa chúng, hai mật khẩu khác nhau có thể bị **gộp thành một**. **Đừng áp dụng quy tắc chuẩn hóa username/email cho password** chỉ vì chúng dùng chung kiểu `str`.

## 6. Thứ tự xử lý an toàn khi tạo password hash

Thứ tự phải được quy định thành một **giao thức đầu vào** ổn định, không phụ thuộc vào một đoạn code tạm thời:

```mermaid
flowchart TD
    A[Nhận mật khẩu từ request qua TLS] --> B[Giới hạn request/body và kiểu dữ liệu]
    B --> C[Áp dụng Unicode policy đã xác định nếu có]
    C --> D[Mã hóa UTF-8 theo hợp đồng]
    D --> E{Kích thước byte hợp lệ?}
    E -->|Không| F[Từ chối rõ ràng, không truncate]
    E -->|Có| G[Kiểm tra policy mật khẩu mới và danh sách bị lộ]
    G -->|Không đạt| F
    G -->|Đạt| H[Password KDF với salt mới và cost phù hợp]
    H --> I[Lưu encoded hash + metadata profile trong DB]
```

Có thể tối ưu thực tế bằng cách từ chối request quá lớn trước khi normalization, nhưng quyết định **mật khẩu hợp lệ theo byte length** phải dựa trên chuỗi **thực sự đưa vào password KDF** sau những biến đổi đã công bố.

### 6.1. Chính sách hai mức: hỗ trợ mật khẩu dài và chống DoS

Một thiết kế thường có:

- **Ngưỡng tối thiểu** theo quy tắc rõ ràng để giảm việc chọn mật khẩu ngắn/dễ đoán.
- **Ngưỡng tối đa kỹ thuật theo byte** đủ lớn để hỗ trợ passphrase và password manager, nhưng bảo vệ parser/KDF khỏi input rất lớn.
- **Bảo đảm không âm thầm cắt** trong bất kỳ tầng nào: gateway, serializer, ứng dụng, thư viện hashing và các wrapper.

Một ví dụ giáo dục có thể hỗ trợ tới **4096 byte UTF-8** cho một đường xử lý Argon2id, nhưng đây **không phải thông số chuẩn cho mọi sản phẩm**. Giới hạn phải xét hạ tầng, thuật toán, thư viện, Unicode policy và yêu cầu tổ chức. Không lấy 72 byte của bcrypt làm giới hạn chung cho mọi thuật toán.

### 6.2. Backend là nơi quyết định cuối cùng

Frontend có thể hiển thị số ký tự hoặc thông điệp nhập quá dài, nhưng người dùng/đối thủ có thể bỏ qua JavaScript. Backend cần:

1. Chặn HTTP body vượt kích thước thiết kế.
2. Áp dụng cùng chính sách Unicode ở mọi nơi tạo/verify.
3. Kiểm tra **số byte UTF-8 sau policy**, không chỉ số ký tự UI.
4. Không làm mất phần cuối password do `VARCHAR(n)`, field length hoặc hàm cắt ngắn.
5. Tách lỗi mật khẩu không hợp lệ với lỗi KDF/DB, không tự fallback sang hash yếu.

## 7. Ví dụ Python: chuyển thành byte có phiên bản, không cắt

Để minh họa, ứng dụng quy định hai **input profile**:

- `utf8-raw-v1`: chuyển nguyên chuỗi người dùng nhập thành byte UTF-8, không normalization.
- `utf8-nfc-v1`: chuẩn hóa NFC trước, rồi chuyển thành byte UTF-8.

Hai profile này có thể tạo **byte khác nhau** đối với cùng chuỗi, nên thông tin profile cần được xác định/giữ lại theo chính sách và khi di trú. Không tự thử nhiều profile cho một account nếu chưa có lộ trình tương thích và đánh giá bảo mật.

```python
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class InputProfile:
    name: str
    unicode_form: str | None
    max_utf8_bytes: int


PROFILES = {
    "utf8-raw-v1": InputProfile("utf8-raw-v1", None, 4096),
    "utf8-nfc-v1": InputProfile("utf8-nfc-v1", "NFC", 4096),
}


def prepare_password_bytes(password: str, profile_name: str) -> bytes:
    if not isinstance(password, str):
        raise ValueError("Expected password text")
    profile = PROFILES.get(profile_name)
    if profile is None:
        raise ValueError("Unsupported password input profile")

    # Chỉ normalize khi profile được chỉ định rõ.
    normalized = (
        unicodedata.normalize(profile.unicode_form, password)
        if profile.unicode_form is not None
        else password
    )

    # 'strict' không âm thầm thay ký tự không thể biểu diễn.
    try:
        raw = normalized.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError("Invalid Unicode input") from exc

    if len(raw) > profile.max_utf8_bytes:
        raise ValueError("Password byte length exceeds supported limit")
    # Trả TOÀN BỘ byte, không dùng raw[:N].
    return raw


demo_composed = "\u00e9" * 30
demo_decomposed = "e\u0301" * 30

assert prepare_password_bytes(
    demo_composed, "utf8-nfc-v1"
) == prepare_password_bytes(demo_decomposed, "utf8-nfc-v1")
assert prepare_password_bytes(
    demo_composed, "utf8-raw-v1"
) != prepare_password_bytes(demo_decomposed, "utf8-raw-v1")
```

**Giới hạn ví dụ:** `max_utf8_bytes=4096` chỉ là mức minh họa. Đối với verify mật khẩu lịch sử, cần xem **giới hạn và profile đã có khi bản ghi được tạo**; không tự áp policy mới theo cách khiến account cũ mất quyền đăng nhập. Ngoài ra còn phải kiểm tra mật khẩu mới có độ dài tối thiểu phù hợp, nằm trong danh sách lộ hay không, và có gây tải bất thường cho KDF không.

### 7.1. Không “sửa” input bằng `errors="ignore"`

```python
# SAI: bỏ byte/ký tự không hợp lệ theo đường tạo password.
unsafe = password.encode("utf-8", errors="ignore")

# Có thể thay đổi bí mật người dùng mà không được thông báo.
```

Tương tự, `errors="replace"` hoặc decoder tự chèn ký tự thay thế có thể làm hai đầu vào khác nhau thành một dãy byte. Đường xử lý password cần hợp đồng **strict và nhất quán** hoặc một profile biến đổi được định nghĩa rất rõ.

## 8. Thực hành Argon2id: hash toàn bộ byte được chấp nhận

Ví dụ sử dụng `argon2-cffi` (`python -m pip install argon2-cffi`). Tham số **chỉ minh họa**, không phải khuyến nghị copy nguyên lên production; cần benchmark RAM, CPU, độ trễ và số phép KDF đồng thời.

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


argon2_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB, chỉ minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def make_credential(password: str) -> dict[str, str]:
    profile_name = "utf8-nfc-v1"
    raw = prepare_password_bytes(password, profile_name)
    # Các kiểm tra policy mới và mật khẩu bị lộ thực hiện trước đây.
    encoded = argon2_hasher.hash(raw)  # sinh salt mới
    return {
        "scheme": "argon2id",
        "input_profile": profile_name,
        "encoded_hash": encoded,
    }


def verify_credential(password: str, record: dict[str, str]) -> bool:
    if record.get("scheme") != "argon2id":
        raise ValueError("Unsupported password hashing scheme")

    # Không đoán profile dựa vào ngôn ngữ/ký tự người dùng nhập.
    raw = prepare_password_bytes(password, record["input_profile"])
    try:
        argon2_hasher.verify(record["encoded_hash"], raw)
        return True
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Đây là lỗi dữ liệu/verify, KHÔNG phải sai mật khẩu.
        raise
```

Ở production, phải **xác thực cấu trúc record và giới hạn tài nguyên** trước khi gọi hàm verify. Không chấp nhận m/t/p cực lớn hoặc profile tùy ý từ request; record do server kiểm soát, có allowlist scheme/profile và quy tắc migration. Hàm `argon2_hasher.verify` có thể trả một giá trị thành công hoặc ném exception, tùy phiên bản API; cần pin thư viện và kiểm thử hành vi trên phiên bản thực tế.

**Chú ý quan trọng:** Một PHC string Argon2id lưu salt, cost, phiên bản và digest; nó **không tự lưu** rằng trước đó ứng dụng đã áp dụng NFC hay không. Nếu input normalization là một phần giao thức, phải lưu hoặc xác định **input profile** bằng metadata đáng tin cậy ngoài hash, không tự xem tiền tố `$argon2id$` là đủ để biết cách tạo byte đầu vào.

### 8.1. Vì sao hai mật khẩu nhìn giống nhau có thể verify khác?

Nếu account được tạo theo `utf8-raw-v1`, thì `"\u00e9"` và `"e\u0301"` là hai dãy byte khác nhau. Nếu account được tạo theo `utf8-nfc-v1`, hai giá trị thường thành cùng byte NFC. Cả hai cách có thể hợp lệ nếu **được thiết kế có chủ đích và nhất quán**; lỗi là thay đổi quy tắc giữa chừng mà không quản lý phiên bản.

### 8.2. Không chạy nhiều KDF để “thử mọi normalization”

Nếu mỗi lần đăng nhập đều thử raw, NFC, NFKC rồi thử bcrypt truncation để tìm một kết quả khớp, hệ thống có thể:

- Gia tăng chi phí RAM/CPU và bề mặt DoS.
- Tạo nhiều biến thể mật khẩu được chấp nhận ngoài ý định ban đầu.
- Làm logic account migration mơ hồ, khó kiểm toán và khó phân loại mismatch.
- Vô tình cho phép định dạng legacy yếu tồn tại mãi.

Thay vào đó, chọn một **verifier theo metadata profile/scheme đã được xác nhận**. Những ngoại lệ tương thích chỉ nên dùng trong giai đoạn di trú được phê duyệt, có phạm vi tài khoản, giám sát và thời điểm loại bỏ.

## 9. Đổi mật khẩu: ranh giới giữa legacy và chính sách mới

Khi một ứng dụng trước kia dùng bcrypt có truncation, bản ghi đã lưu có thể không chứng minh rằng **toàn bộ mật khẩu dài do người dùng từng nhập** đã tham gia vào hash. Nếu người dùng nhập:

```text
Mật khẩu cũ nhập vào:  72 byte tiền tố + phần hậu tố dài
Verifier bcrypt cũ:   chỉ kiểm tra 72 byte tiền tố
```

Khi phép verify khớp theo công thức legacy, hệ thống chỉ biết rằng **bí mật đã được bộ kiểm tra legacy thực sự kiểm tra** phù hợp với bản ghi. Không nên tuyên bố chắc chắn người dùng đã chứng minh biết toàn bộ hậu tố mà triển khai cũ bỏ qua.

### 9.1. Vì sao không thể tự sửa các hash cũ?

Password hash là một chiều: bạn không thể đọc database và khôi phục toàn bộ mật khẩu để tạo hash Argon2id mới. Đặc biệt, nếu bcrypt từng cắt hậu tố thì những byte **không tham gia hash cũ** về nguyên tắc không thể suy ra từ bản ghi.

Những hướng di trú phù hợp, tùy rủi ro:

1. **Định danh rõ các format/bcrypt version lịch sử** và quy tắc byte encoding/normalization thực sự từng dùng.
2. Trong giai đoạn chuyển tiếp, chỉ xác minh bằng verifier legacy được phê duyệt và kiểm soát; **không tự sửa đầu vào hoặc cắt ngắn tùy tiện** trong mọi endpoint.
3. Nếu một lần xác minh đủ căn cứ, yêu cầu người dùng **chọn mật khẩu mới** theo chính sách không truncate; có thể cần MFA/step-up trước khi thay đổi credential.
4. Tạo **Argon2id hoặc KDF hiện hành** từ toàn bộ mật khẩu mới đã được chuẩn hóa theo profile, với **salt mới**, cost hiện hành và metadata đầy đủ.
5. Dùng transaction/compare-and-swap cập nhật hash và credential version; thu hồi session theo chính sách và loại bỏ nhánh legacy theo kế hoạch.
6. Nếu không thể xác minh legacy an toàn hoặc không còn tin được định dạng, dùng **luồng đặt lại mật khẩu** với bằng chứng khôi phục độc lập.

Một bản ghi bcrypt đã bị truncate không thể “nâng cấp độ dài” bằng cách đổi `$2b$` thành `$argon2id$`, sửa cost trong chuỗi hay băm lại **hash cũ** rồi cho là tương đương với việc biết mật khẩu gốc.

### 9.2. Không áp policy tối thiểu mới trước verify legacy

Giả sử chính sách mới yêu cầu mật khẩu đủ dài và không bị lộ, nhưng một account cũ đang có mật khẩu ngắn vẫn hợp lệ theo bản ghi được tạo năm trước. Nếu đăng nhập **từ chối trước verify chỉ vì độ dài không đạt ngưỡng mới**, account có thể mất đường đăng nhập để được nâng cấp.

Nên phân biệt:

- **Đầu vào đăng nhập hiện tại:** kiểm soát giới hạn kích thước kỹ thuật và verify theo profile/scheme đã lưu.
- **Mật khẩu mới khi đăng ký/đổi/reset:** áp dụng đầy đủ chính sách hiện hành, bao gồm độ dài, kiểm tra đã lộ và tránh truncation.

Nếu chính sách yêu cầu buộc đổi do mật khẩu cũ yếu hoặc có nghi ngờ lộ, hãy đặt thao tác nâng cấp vào **luồng xác thực/recovery rõ ràng**, không tự đánh dấu mật khẩu cũ “sai” chỉ vì ngắn.

## 10. So sánh các thuật toán dưới góc nhìn byte truncation

| Thuật toán | Hành vi liên quan đến độ dài input | Lưu ý cần kiểm tra |
| --- | --- | --- |
| **bcrypt** | Nhiều triển khai cũ xử lý tối đa khoảng 72 byte; một số phiên bản từ chối thay vì truncate | API/version, byte encoding, đặc tính bản ghi legacy |
| **Argon2id** | Không có cùng quy tắc 72 byte lịch sử; xử lý byte input theo API | Giới hạn tài nguyên, profile Unicode, cost `m/t/p` và thư viện |
| **scrypt** | Nhận mật khẩu dạng byte trong nhiều API; không áp quy tắc bcrypt 72 byte | Salt, `N/r/p`, `dklen`, memory/cost, encoding |
| **PBKDF2-HMAC** | KDF theo byte/PRF; không áp quy tắc bcrypt 72 byte | Số vòng, PRF, salt, framework chuyển password thành byte ra sao |
| **MD5/SHA-256 thuần** | Hàm băm nhanh, có thể nhận byte tùy ý | **Không phù hợp lưu mật khẩu**, dù không có ranh giới 72 byte |

Không nên thay bcrypt bằng `SHA256(password)` để “giải quyết giới hạn độ dài”: một hash tổng quát nhanh khiến đối thủ có database dễ dò đoán ngoại tuyến. Chọn Argon2id hoặc password KDF phù hợp, với salt và work factor được benchmark.

### 10.1. Salt và work factor có sửa được truncation không?

**Không.** Nếu ứng dụng bỏ phần hậu tố trước khi băm, hàm KDF chỉ nhìn thấy tiền tố:

\[
\operatorname{KDF}(\operatorname{truncate}_{72}(P),S,\text{cost}).
\]

Salt `S` giúp cô lập bản ghi và chống việc dùng lại bảng tính trước; work factor làm phép thử tốn tài nguyên hơn. Nhưng **hai mật khẩu khác nhau có cùng tiền tố bị cắt vẫn cung cấp cùng đầu vào** cho KDF với salt/cost đó.

### 10.2. Hash encoding không phải password length

Một chuỗi bcrypt thường có 60 ký tự ở format thông dụng; một PHC Argon2id có thể dài hơn và chứa cả salt/cost. Đó là **độ dài encoded hash**, không phải độ dài mật khẩu gốc. Đừng dùng `VARCHAR(60)` cho mọi format rồi cắt bản ghi, và đừng suy luận độ dài mật khẩu từ số ký tự của hash đã lưu.

## 11. Truncation, normalization và rủi ro tài khoản

Ba biến đổi có thể tạo ra **lớp tương đương mật khẩu**:

1. **Truncation:** mọi mật khẩu có cùng tiền tố ở ranh giới cắt được xử lý như nhau.
2. **Normalization:** hai biểu diễn Unicode có thể được quy định hợp nhất thành cùng một dãy byte.
3. **Biến đổi không chủ đích:** trim/lowercase/loại dấu có thể hợp nhất các mật khẩu vốn phải khác nhau.

Sự tương đương do **normalization được công bố và chọn đúng** không nhất thiết là lỗi; nó có thể tăng tương thích cho một số đầu vào Unicode. Nhưng tương đương do **truncation âm thầm** không phản ánh ý định của người dùng và giảm khả năng phân biệt bí mật.

### 11.1. Phản hồi public và log nội bộ

Đối với thao tác tạo mật khẩu mới vượt giới hạn byte, server có thể trả thông điệp chung:

> “Mật khẩu vượt kích thước được hỗ trợ. Hãy chọn mật khẩu ngắn hơn mà vẫn độc nhất và khó đoán.”

Không nên nói “Hệ thống sẽ tự dùng 72 byte đầu” rồi vẫn chấp nhận; điều đó hợp thức hóa một hành vi không an toàn. Với đăng nhập tài khoản cũ, thông điệp lỗi phải tránh lộ account có tồn tại hay đang dùng bcrypt; tầng vận hành vẫn cần phân loại `UNSUPPORTED_INPUT`, `LEGACY_FORMAT`, `PASSWORD_MISMATCH` và `KDF_ERROR`.

Không ghi password, encoded hash, fingerprint của password, pepper hoặc reset token vào log/tracing để debug byte length. Có thể ghi **mã lỗi, profile, scheme được cho phép và khoảng độ dài** nếu phù hợp với chính sách riêng tư, nhưng tránh gắn độ dài cụ thể với email/tài khoản trong hệ thống quan sát công khai.

### 11.2. Khác biệt giữa kiểm tra độ dài và brute force control

Giới hạn input trước KDF ngăn **request cực lớn** gây tốn RAM/CPU. Rate limiting/backoff lại ngăn nhiều request thử mật khẩu trực tuyến. Argon2id/scrypt/bcrypt/PBKDF2 khiến việc đoán ngoại tuyến sau khi lộ hash tốn tài nguyên hơn. Cần **cả ba lớp**; không dùng giới hạn ký tự làm thay thế cho rate limiting hoặc hàm password hashing.

## 12. Rủi ro DoS và thứ tự xử lý

Kiểm tra Unicode và byte length cũng có chi phí:

- Decode request body có thể tạo bản sao trong RAM.
- Normalization một chuỗi cực lớn có thể tiêu tốn CPU/bộ nhớ.
- Encoding UTF-8 có thể cấp phát thêm bộ đệm.
- Hash Argon2id/scrypt thường tiêu tốn RAM đáng kể trên từng phép.

Do đó:

1. **Giới hạn HTTP body** trước khi parse dữ liệu không tin cậy.
2. **Giới hạn kiểu input/độ dài thô** trước normalization để chống đầu vào vô hạn.
3. **Normalize theo profile đã định**, không chạy nhiều biến thể cho một request.
4. **Đo byte length sau biến đổi** và từ chối toàn bộ nếu quá lớn.
5. **Rate limit và admission control** trước KDF, giới hạn số phép hash đồng thời.
6. Không fallback sang MD5/SHA-256 hoặc giảm cost tự động khi quá tải.

### 12.1. Ngân sách RAM minh họa

Nếu Argon2id được cấu hình `memory_cost=65536 KiB` (khoảng 64 MiB) và có 16 phép hash cùng lúc, riêng phần RAM làm việc theo tham số gần:

\[
16\times64\ \text{MiB}=1024\ \text{MiB}=1\ \text{GiB}.
\]

Chưa kể runtime, request buffers và overhead. Đây chỉ là **ước lượng để học**, không phải cấu hình production bắt buộc. Dù một chuỗi mật khẩu chỉ dài vài chục byte, vẫn cần giới hạn hashing concurrency vì memory cost là tài nguyên đáng kể.

### 12.2. Đừng chặn người dùng hợp pháp do byte/code point khác nhau

Một ứng dụng hiển thị “tối đa 72 ký tự” trong form nhưng backend từ chối sau 72 byte có thể làm người dùng tiếng Việt gặp lỗi khó hiểu. Hãy trình bày giới hạn **đúng đơn vị** hoặc chọn phương án UX phù hợp với password dài; ưu tiên tránh hạn chế quá ngắn, dùng thuật toán phù hợp và hỗ trợ password manager/paste/autofill.

## 13. Kiểm thử byte boundary và tương thích end-to-end

Không chỉ test chuỗi ASCII dài đúng 72 ký tự. Cần kiểm tra **nhiều cách biểu diễn Unicode** và xác minh toàn bộ luồng từ request tới database:

| Dữ liệu/kịch bản | Điều cần xác nhận |
| --- | --- |
| 71, 72 và 73 byte ASCII | Không có truncation âm thầm; tại giới hạn có phản hồi đúng |
| 18 emoji `🔐` (72 byte) | Đếm byte chính xác, không coi là 18 byte |
| 19 emoji (76 byte) | Nếu giới hạn 72 byte, từ chối thay vì cắt |
| 71 byte ASCII + `é` (2 byte) | Không cắt giữa hai byte UTF-8 |
| `é` dựng sẵn vs `e\u0301` tổ hợp | Kết quả đúng với input profile raw/NFC được chọn |
| Chuỗi có khoảng trắng đầu/cuối | Không tự trim bỏ một phần mật khẩu |
| Emoji kết hợp và modifier | Không nhầm grapheme với code point/byte |
| JavaScript `String.length` vs backend UTF-8 | UI và server công bố/thực thi nhất quán |
| Bcrypt phiên bản cũ truncate | Nhận diện hành vi cụ thể; không tạo tài khoản mới với hành vi đó |
| Bcrypt phiên bản mới từ chối input dài | Phân loại lỗi theo contract, không biến thành mismatch |
| Hash Argon2id sau migration | Xác minh toàn bộ byte của mật khẩu mới; salt mới và metadata đúng |
| Hash DB cắt ngắn vì cột quá nhỏ | Phát hiện lỗi lưu trữ, không tự “sửa” hash từ mật khẩu chưa xác minh |
| Lỗi KDF/DB hoặc thay phiên bản thư viện | Fail closed, không đổi profile hay fallback thuật toán yếu |
| Hai yêu cầu đổi mật khẩu song song | CAS/credential version ngăn ghi đè |
| Request cực lớn | Chặn trước normalization và KDF; không log nội dung |

### 13.1. Unit test minh họa cho ranh giới 72 byte

```python
def test_unicode_byte_boundaries() -> None:
    ascii_72 = "x" * 72
    ascii_73 = "x" * 73

    assert len(ascii_72.encode("utf-8")) == 72
    assert len(ascii_73.encode("utf-8")) == 73
    assert len(("🔐" * 18).encode("utf-8")) == 72
    assert len(("🔐" * 19).encode("utf-8")) == 76

    # Hành vi cắt chỉ để chứng minh vấn đề, KHÔNG dùng cho hashing.
    a = ("x" * 72 + "-first").encode("utf-8")
    b = ("x" * 72 + "-second").encode("utf-8")
    assert a != b
    assert a[:72] == b[:72]


def test_input_profile() -> None:
    composed = "\u00e9"
    decomposed = "e\u0301"
    assert (
        prepare_password_bytes(composed, "utf8-nfc-v1")
        == prepare_password_bytes(decomposed, "utf8-nfc-v1")
    )
    assert (
        prepare_password_bytes(composed, "utf8-raw-v1")
        != prepare_password_bytes(decomposed, "utf8-raw-v1")
    )
```

### 13.2. Integration test cần chứng minh gì?

Sử dụng **mật khẩu giả**, không thử trên account thật:

1. Tạo mật khẩu dài có ký tự cuối khác nhau, sinh hash mới theo giao thức không truncate và kiểm tra **chỉ mật khẩu đã đăng ký** được verify.
2. Lưu encoded hash đầy đủ trong DB, đọc lại không thay đổi byte/ký tự.
3. Chạy verify bằng cùng profile Unicode đã dùng khi tạo.
4. Kiểm tra đầu vào quá dài **bị từ chối**, không ghi account hoặc password update.
5. Với bcrypt legacy, xác nhận đúng hành vi thực tế của thư viện/version được dùng trong lịch sử, rồi kiểm tra lộ trình migration/reset.
6. Xác minh không xuất hiện password/raw bytes/encoded hash trong logs, traces, URL hoặc telemetry.

Đừng cố gây OOM thật trên production để kiểm thử giới hạn; dùng test double và môi trường benchmark được kiểm soát.

## 14. Tình huống và cách phân tích

### Tình huống A: 72 ký tự tiếng Việt

Frontend cho nhập tối đa 72 **ký tự**. Người dùng nhập 60 ký tự có dấu nhiều byte. Backend dùng một phiên bản bcrypt chỉ xử lý 72 **byte**.

**Phân tích:** Giới hạn UI và giới hạn KDF đo khác đơn vị. Một phần hậu tố có thể bị bỏ qua mà người dùng không biết. Phải xác định byte length sau encoding, không tạo hash mới bằng truncation và cân nhắc thuật toán hỗ trợ password dài phù hợp hơn.

### Tình huống B: hai mật khẩu khác nhau ở cuối

Người dùng có passphrase gồm 90 byte. Họ đổi chữ ở 10 byte cuối để “đổi mật khẩu”; hệ thống bcrypt cũ chỉ xử lý 72 byte đầu.

**Phân tích:** Nếu tiền tố 72 byte không đổi, đầu vào mà bcrypt thực sự dùng **không đổi**. Người dùng tưởng mật khẩu đã đổi nhưng về mặt verifier cũ, hai giá trị tương đương. Cần thiết kế đổi mật khẩu mới theo profile không truncate và xử lý legacy có kiểm soát.

### Tình huống C: cắt giữa byte UTF-8

Ứng dụng lấy 72 byte đầu của chuỗi gồm 71 chữ `A` rồi ký tự `é`. Phần còn lại được bỏ.

**Phân tích:** Byte `C3` của `é` được giữ nhưng byte `A9` bị bỏ, tạo tiền tố UTF-8 không hợp lệ. Không “sửa” bằng cách giải mã lỗi rồi thay bằng ký tự khác; phải từ chối hoặc xử lý toàn bộ mật khẩu theo giao thức hợp lệ.

### Tình huống D: thêm NFC làm các tài khoản cũ thất bại

Trước đây server hash raw UTF-8. Một bản cập nhật thêm `unicodedata.normalize("NFC", password)` trước verify cho mọi account mà không lưu profile.

**Phân tích:** Những mật khẩu có biểu diễn tổ hợp có thể tạo byte khác với trước. Phải giữ logic verify theo profile thực tế của bản ghi cũ hoặc dùng recovery/rehash có kiểm soát; không thay chính sách Unicode trên toàn hệ thống rồi coi mọi mismatch là người dùng nhớ sai.

### Tình huống E: giới hạn byte quá thấp ở ứng dụng mới

Một hệ thống mới dùng Argon2id nhưng copy giới hạn bcrypt 72 byte vào validator. Người dùng không thể đặt passphrase dài, dù Argon2id không có giới hạn bcrypt truyền thống đó.

**Phân tích:** Giới hạn bcrypt không phải quy tắc chung cho mọi KDF. Chọn giới hạn kỹ thuật hợp lý theo khả năng xử lý thật của stack, hỗ trợ mật khẩu dài và bảo vệ tải bằng rate limit/concurrency.

### Tình huống F: cắt trước khi kiểm tra mật khẩu đã lộ

Ứng dụng kiểm tra breached-password list trên 72 byte đầu, nhưng hash bằng một đường xử lý khác đối với toàn bộ chuỗi. Một giá trị dài có hậu tố khác nhau có thể bị kiểm tra không nhất quán.

**Phân tích:** Screening, policy và KDF phải thống nhất **quy tắc xử lý input**. Không cắt byte để “tối ưu” kiểm tra mật khẩu đã lộ. Với mật khẩu mới, xử lý toàn bộ giá trị theo profile, kiểm tra policy và lưu hash tương ứng.

### Tình huống G: đổi mật khẩu và race

Hai request cùng xác minh hash bcrypt cũ rồi đồng thời chuẩn bị hash Argon2id mới từ hai mật khẩu khác nhau.

**Phân tích:** Ngoài việc tránh truncation, cần **compare-and-swap/credential version** khi ghi. Chỉ request còn phù hợp trạng thái credential đã xác minh mới được cập nhật; yêu cầu đến sau không được ghi đè bằng kết quả verify cũ.

## 15. Checklist thiết kế không truncation

- [ ] Phân biệt **byte, Unicode code point, grapheme cluster và UTF-16 code unit**, đặc biệt với tiếng Việt có dấu và emoji.
- [ ] Mô tả rõ **Unicode input profile** dùng khi tạo và verify; nếu normalization được áp dụng, thực hiện nhất quán và có quản lý phiên bản.
- [ ] Kiểm tra byte length của **chính dãy byte đưa vào KDF**, sau các biến đổi đã được chính sách định nghĩa.
- [ ] **Không cắt ngắn âm thầm** mật khẩu theo byte, ký tự, grapheme hoặc `VARCHAR(n)`.
- [ ] Nếu vượt giới hạn kỹ thuật, từ chối toàn bộ giá trị với thông điệp phù hợp; không hash phần đầu.
- [ ] Hỗ trợ mật khẩu/passphrase dài, không copy giới hạn bcrypt 72 byte sang mọi thuật toán.
- [ ] Với bcrypt legacy, xác minh đúng phiên bản/encoding/truncation history; không tự giả định mọi thư viện giống nhau.
- [ ] Không tự pre-hash/bọc bcrypt một cách ad hoc để vượt giới hạn byte.
- [ ] Dùng Argon2id/scrypt/bcrypt/PBKDF2 theo chính sách với **salt riêng**, work factor đã benchmark và encoded hash đầy đủ.
- [ ] Không xem salt hoặc KDF mạnh là cách khắc phục truncation ở tầng input.
- [ ] Tách chính sách **tạo mật khẩu mới** khỏi việc verify **credential legacy**; có đường migration/reset an toàn.
- [ ] Bảo vệ ranh giới HTTP/body, giới hạn Unicode processing, rate limiting và số phép KDF chạy đồng thời.
- [ ] Phân biệt lỗi input, mismatch, hash invalid, KDF/DB error; **fail closed** khi không verify được.
- [ ] Không log password, raw byte, hash, pepper, token hoặc thông tin bí mật trong request/debug/APM.
- [ ] Kiểm thử 71/72/73 byte, ranh giới giữa byte UTF-8, composed/decomposed Unicode, emoji, legacy bcrypt, DB round-trip và concurrent password change.

**Kết luận:** **Truncation theo byte** là lỗi xử lý đầu vào có thể khiến **nhiều mật khẩu khác nhau trở nên tương đương** trước khi được băm. Với Unicode, một người dùng có thể nhập ít ký tự nhưng nhiều byte, hoặc rơi đúng vào vị trí cắt giữa một ký tự UTF-8. Hãy quy định rõ encoding/normalization, **không âm thầm bỏ byte hậu tố**, kiểm soát giới hạn kỹ thuật bằng cách từ chối đầu vào quá lớn và kiểm thử đầy đủ các ranh giới. Kết hợp với **Argon2id/scrypt/bcrypt/PBKDF2, salt riêng, work factor, rate limiting và di trú hash cũ** sẽ giúp hệ thống xác minh đúng **bí mật mà người dùng thực sự cung cấp** và giảm rủi ro dò đoán mật khẩu.
