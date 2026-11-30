# Kiểm thử ký tự đặc biệt: Unicode và chuẩn hóa trong mật khẩu

## 1. Vì sao mật khẩu có ký tự đặc biệt cần được kiểm thử riêng?

Người dùng đặt mật khẩu `Cà-phê 🔒 2026!` và đăng ký thành công trên điện thoại. Một ngày sau, họ đăng nhập ở máy tính, nhìn thấy chuỗi có vẻ giống hệt nhưng ứng dụng báo sai mật khẩu. Vấn đề có thể không nằm ở thuật toán Argon2id: ứng dụng đã **thay đổi biểu diễn Unicode, cắt khoảng trắng, mã hóa khác nhau hoặc giới hạn theo byte** giữa hai đường xử lý.

Một ví dụ khó nhận ra hơn là chữ `é`:

```text
Cách 1: U+00E9               LATIN SMALL LETTER E WITH ACUTE
Cách 2: U+0065 U+0301        LATIN SMALL LETTER E + COMBINING ACUTE

Hiển thị thường gần như giống nhau.
UTF-8 và số code point KHÁC nhau khi chưa chuẩn hóa.
```

Hàm password hashing nhận **dãy byte** (hoặc nhận chuỗi rồi tự chuyển thành byte). Nếu hai phía tạo ra byte khác nhau, việc `verify()` có thể thất bại dù người dùng tin rằng họ đã nhập đúng.

Bài **“Kiểm thử ký tự đặc biệt”** thuộc chương **Unicode và chuẩn hóa**, mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu của mô-đun là lưu và xác minh mật khẩu chống dò đoán ngoại tuyến, phân biệt password hashing với mã hóa, sử dụng Argon2id/bcrypt/scrypt/PBKDF2, salt và work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

Sau bài này, bạn có thể:

1. Phân biệt **byte UTF-8, code point, UTF-16 code unit và grapheme cluster**.
2. Thiết kế kiểm thử cho **dấu tiếng Việt, ký tự tổ hợp, emoji, dấu cách, ký tự vô hình, dấu câu, NUL, ký tự điều khiển** và input đặc biệt ở API.
3. Hiểu tác dụng và đánh đổi của **NFC/NFD/NFKC/NFKD**, không tự ý `trim()`, `lower()` hoặc `casefold()` mật khẩu.
4. Giữ quy tắc biến đổi đầu vào **nhất quán khi đăng ký, đăng nhập, đổi/reset và rehash**, kể cả với tài khoản legacy.
5. Dùng API password hashing đúng cách, đặc biệt với **giới hạn 72 byte của nhiều triển khai bcrypt**, đồng thời tránh các lỗi serialization, database, logging và timing.

**Quy tắc quan trọng:** đừng “làm sạch” mật khẩu bằng cách tự ý loại ký tự lạ. Hãy **quy định rõ encoding/normalization**, kiểm tra theo chính sách lúc tạo, giữ nguyên bí mật theo đúng quy tắc lúc xác minh và không sửa mật khẩu ngầm.

## 2. Unicode có nhiều cách đếm độ dài

Một chuỗi mà người dùng thấy là “một ký tự” có thể gồm nhiều code point và nhiều byte UTF-8.

| Chuỗi hiển thị | Biểu diễn | Code point Python | Byte UTF-8 | Grapheme cluster thường thấy |
| --- | --- | ---: | ---: | ---: |
| `A` | U+0041 | 1 | 1 | 1 |
| `é` | U+00E9 | 1 | 2 | 1 |
| `é` | U+0065 U+0301 | 2 | 3 | 1 |
| `ắ` | U+1EAF | 1 | 3 | 1 |
| `ắ` | U+0061 U+0306 U+0301 | 3 | 5 | 1 |
| `🔒` | U+1F512 | 1 | 4 | 1 |
| `👩‍💻` | U+1F469 U+200D U+1F4BB | 3 | 11 | 1 |

Các giá trị grapheme cluster ở đây áp dụng theo cách phân đoạn Unicode thường dùng; một số môi trường hiển thị/phiên bản Unicode có thể khác. **Code point** là đơn vị ký tự Unicode, không phải “ký tự nhìn thấy”; **grapheme cluster** gần với thứ người dùng cảm nhận như một ký tự; **UTF-8 bytes** mới là dữ liệu mật mã thường nhận.

Trong Python:

```python
decomposed = "e\u0301"
composed = "\u00e9"

assert decomposed != composed
assert len(decomposed) == 2
assert len(composed) == 1
assert len(decomposed.encode("utf-8")) == 3
assert len(composed.encode("utf-8")) == 2

emoji = "🔒"
assert len(emoji) == 1               # Python: code point
assert len(emoji.encode("utf-8")) == 4
```

Với JavaScript trong trình duyệt, `"🔒".length` thường là **2 UTF-16 code units**, không phải 1 code point hoặc 4 byte. Do đó, dùng `password.length` ở frontend làm tiêu chí bảo mật duy nhất có thể khác backend. Nếu UI hiển thị số “ký tự”, phải nói rõ tiêu chí; backend vẫn có thể cần **giới hạn byte** để kiểm soát tài nguyên.

### Độ dài không phải entropy

Một mật khẩu chứa nhiều emoji **không mặc nhiên khó đoán** nếu đó là mẫu phổ biến, ví dụ lặp cùng một biểu tượng. Mật khẩu nên đủ dài, không nằm trong blocklist và khó dự đoán; bộ đếm ký tự Unicode chỉ là một phần của kiểm tra input, không phải phép đo entropy đáng tin cậy cho mật khẩu do con người đặt.

## 3. Những dạng Unicode normalization thường gặp

Unicode có các dạng chuẩn hóa ký tự:

| Dạng | Ý nghĩa | Ví dụ khái niệm | Đánh đổi trong mật khẩu |
| --- | --- | --- | --- |
| **NFC** | Canonical composition: ghép các chuỗi tương đương chuẩn tắc khi có dạng kết hợp | `e + ◌́` trở thành `é` | Giảm lỗi do cách gõ/biểu diễn dấu; vẫn làm một số byte khác nhau cùng được chấp nhận |
| **NFD** | Canonical decomposition: tách về dạng tổ hợp chuẩn tắc | `é` thành `e + ◌́` | Tương đương chuẩn tắc với NFC nhưng nhiều code point hơn |
| **NFKC** | Compatibility composition: gộp thêm các ký tự tương đương về tương thích | Chữ Latin fullwidth có thể thành chữ Latin thường | Thay đổi nhiều ký tự có vẻ khác nhau; cần cân nhắc hiệu ứng lên không gian mật khẩu |
| **NFKD** | Compatibility decomposition | Tách cả các biểu diễn tương thích | Tương tự NFKC nhưng ở dạng tách |
| **Không chuẩn hóa** | Lưu byte tương ứng chính xác với input | `é` và `e + ◌́` là hai đầu vào khác nhau | Cần bảo đảm mọi client giữ nguyên biểu diễn, có thể gây lỗi khó hiểu |

**NFC và NFKC không giống nhau.** Với một số ký tự, NFKC có thể chuyển chuỗi nhìn khác nhau thành cùng giá trị, ví dụ dạng chữ fullwidth và tương đương ASCII. Điều đó có thể giúp tương thích trong một số ứng dụng, nhưng cũng làm giảm tính phân biệt mà người dùng có thể mong đợi. Không âm thầm chuyển sang NFKC chỉ vì nó “chuẩn hóa mạnh hơn”.

Ví dụ Python:

```python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert unicodedata.normalize("NFC", decomposed) == composed
assert unicodedata.normalize("NFD", composed) == decomposed

fullwidth = "\uff21"  # FULLWIDTH LATIN CAPITAL LETTER A
assert unicodedata.normalize("NFC", fullwidth) == fullwidth
assert unicodedata.normalize("NFKC", fullwidth) == "A"
```

### 3.1. Chuẩn hóa không phải phép bảo mật “chống phishing”

NFC **không đồng nhất** mọi ký tự trông giống nhau. Ví dụ chữ Latin `a` (U+0061) và chữ Cyrillic `а` (U+0430) có hình dáng gần nhau nhưng là hai code point khác nhau. Không nên làm một “bảng thay ký tự nhìn giống” riêng để biến mật khẩu thành ASCII, vì nó có thể gộp nhiều bí mật khác nhau và tạo hành vi không dự đoán được.

Mục đích chuẩn hóa mật khẩu là **đảm bảo đầu vào được xử lý nhất quán theo chính sách rõ ràng**, không phải giải quyết tất cả vấn đề hiển thị, confusable hay phishing.

### 3.2. Quy tắc phải được chọn trước và có phiên bản

Đối với hệ thống mới, có thể **cân nhắc NFC trước khi tạo password hash và trước mỗi lần verify**, sử dụng encoding UTF-8 nhất quán. Nếu đã có tài khoản lịch sử lưu đầu vào dưới dạng byte thô, không thể thay đổi chính sách xác minh trong một đêm mà không có kế hoạch tương thích.

Nên lưu phiên bản xử lý input như `nfc_utf8_v1` hoặc `raw_utf8_legacy` trong metadata đáng tin cậy của bản ghi. **Thuật toán hash và normalization là hai quyết định khác nhau**: tiền tố `$argon2id$` chỉ cho biết thuật toán KDF, không chứng minh frontend/backend lúc tạo đã chuẩn hóa mật khẩu theo dạng nào.

## 4. Những phép biến đổi dễ làm hỏng mật khẩu

Tránh gọi các hàm sau lên mật khẩu theo thói quen xử lý tên/email:

| Phép xử lý | Ví dụ | Vì sao nguy hiểm khi thực hiện ngầm? |
| --- | --- | --- |
| `strip()` / `trim()` | `" Mat khau "` thành `"Mat khau"` | Dấu cách đầu/cuối có thể là thành phần người dùng cố tình chọn |
| `lower()` / `casefold()` | `"ABC"` thành `"abc"` | Làm các mật khẩu vốn phân biệt trở thành giống nhau |
| Xóa dấu tiếng Việt | `"mật khẩu"` thành `"mat khau"` | Gộp nhiều chuỗi có nghĩa khác nhau, giảm khả năng phân biệt |
| Thay mọi whitespace bằng dấu cách | Tab/newline/NBSP bị đổi sang U+0020 | Làm thay đổi bí mật và có thể gây lỗi không nhất quán giữa client |
| Loại bỏ ký tự vô hình | U+200B, U+200D hoặc dấu điều hướng | Có thể thay đổi emoji ZWJ hoặc đầu vào mà người dùng đã lưu |
| HTML escaping | `&` thành `&amp;` | Escape dành cho hiển thị HTML, không phải bước trước KDF |
| URL decoding tùy tiện | `%20` thành dấu cách | Dễ biến đổi mật khẩu qua nhiều lần decode |
| Cắt chuỗi theo byte/code unit mà không kiểm tra | Bỏ phần cuối mật khẩu | Đầu vào khác nhau có thể bị hệ thống chấp nhận như nhau |

**Định danh tài khoản** như email có thể có quy tắc chuẩn hóa riêng; **mật khẩu không phải định danh**. Không áp cùng các phép xử lý tên người dùng cho password field.

Nếu một sản phẩm quyết định **từ chối** một số ký tự điều khiển ở bước **tạo mật khẩu mới** vì lý do tương thích/UX, cần thông báo rõ, thực thi ở backend và có kế hoạch cho mật khẩu cũ. **Từ chối có giải thích** khác với **tự sửa đầu vào rồi âm thầm lưu**.

## 5. Ma trận ký tự đặc biệt cần kiểm thử

Không đủ chỉ thử `Password123!`. Bộ test phải bao gồm những trường hợp có thể đổi biểu diễn, khó quan sát hoặc ảnh hưởng tầng truyền tải.

| Nhóm | Input minh họa | Kỳ vọng cần kiểm tra |
| --- | --- | --- |
| Dấu câu ASCII | `' " \ / : ; ? # & = + %` | Không bị xử lý thành SQL/HTML/URL syntax ngoài ý muốn |
| Mật khẩu có khoảng trắng giữa | `"goi y bao mat"` | Giữ đúng khoảng trắng, không tự gộp |
| Dấu cách đầu/cuối | `" password "` | Không tự trim nếu chính sách chấp nhận |
| Tab | `"a\tb"` | Bảo toàn byte hoặc từ chối rõ theo chính sách mới |
| Newline | `"a\nb"` | Không tự biến thành dấu cách/loại bỏ; tránh lỗi form/JSON |
| NUL U+0000 | `"a\x00b"` | Không bị C-string truncation; API phải xử lý nhất quán |
| NBSP U+00A0 | `"a\u00a0b"` | Không tự đồng nhất với U+0020 nếu policy chỉ dùng NFC |
| Zero-width space U+200B | `"a\u200bb"` | Không âm thầm xóa, có UX hỗ trợ nếu cần |
| Zero-width joiner U+200D | `"👩‍💻"` | Không phá chuỗi emoji nhiều code point |
| Variation selector | `"❤\ufe0f"` | Không tự bỏ U+FE0F; cần kiểm tra hiển thị |
| Ký tự kết hợp | `"e\u0301"` | Có thể trùng `"\u00e9"` khi dùng NFC |
| Tiếng Việt tổ hợp | `"a\u0306\u0301"` | Có thể trùng `"\u1eaf"` khi dùng NFC |
| Chữ Hán | `"密码安全"` | UTF-8 nhiều byte, vẫn verify được |
| Chữ Ả Rập/Hebrew | `"مرحباשלום"` | Không đảo thứ tự logical của input do bidi |
| RTL override U+202E | `"ab\u202ecd"` | Không tin thứ tự hiển thị; nếu chặn phải chặn nhất quán |
| Ký tự Latin/Cyrillic gần giống | `"pa\u0441s"` so với `"pacs"` | Không gộp bừa ký tự khác script |
| Fullwidth | `"\uff21BC"` so với `"ABC"` | Khác khi NFC; có thể trùng khi NFKC |
| Emoji ngoài BMP | `"🔒🧩"` | Kiểm tra khác biệt UTF-16/UTF-8 và bàn phím |
| Emoji ZWJ nhiều phần | `"👩‍💻👨‍👩‍👧"` | Kiểm tra segmentation và paste |
| Literal backslash-u | `"\\u00e9"` | Khác với ký tự thật `"\u00e9"` |
| Ký tự có dấu ngoặc HTML | `"<script>&'\""` | Không được phản chiếu vào HTML/log không an toàn |
| Mật khẩu rất dài | Hàng nghìn byte UTF-8 hợp lệ | Giới hạn đầu vào/tài nguyên trước KDF |
| Đầu vào UTF-8 lỗi | Byte không tạo thành UTF-8 hợp lệ | Từ chối ở tầng parse/encoding, không tự thay bằng U+FFFD |
| Surrogate lẻ trong chuỗi nội bộ | `"\ud800"` | Không thể encode UTF-8 strict; xử lý lỗi an toàn |

Trong bảng, các chuỗi có ký hiệu `\u...`/`\x00` là **ký pháp escape để mô tả test**, không phải lúc nào cũng là ký tự hiển thị thật. Dùng `repr()`, dạng mã code point hoặc hex **trong môi trường kiểm thử riêng**, không ghi mật khẩu của người dùng thật vào log chỉ để chẩn đoán.

### 5.1. Phải thử **cặp input** chứ không chỉ từng chuỗi

Có ít nhất ba loại so sánh cần test:

1. **Tương đương chuẩn tắc:** `"e\u0301"` và `"\u00e9"` phải cho cùng **byte sau NFC** nếu policy sử dụng NFC.
2. **Khác nhau thực sự:** `"a"` và `"\u0430"` (Cyrillic a) vẫn phải khác nếu policy không tự gộp confusable.
3. **Khác nhau theo lựa chọn policy:** `"\uff21"` và `"A"` khác theo NFC nhưng bằng nhau theo NFKC; test phải khẳng định đúng chính sách đã công bố.

Không xây test theo cảm giác “nhìn giống” mà không nêu rõ dạng normalization.

## 6. Kiểm thử từ UI đến backend: input đi qua những tầng nào?

Lỗi Unicode có thể xuất hiện ở bất kỳ tầng nào, ngay cả khi hàm password hashing chính xác.

```mermaid
flowchart TD
    A["Gõ/paste mật khẩu trên trình duyệt hoặc mobile"] --> B["Form, password manager, bộ gõ và Unicode"]
    B --> C["JSON/form encoding qua TLS"]
    C --> D["Backend parse + UTF-8 strict + kích thước input"]
    D --> E["Chọn input_policy từ metadata đáng tin"]
    E --> F["NFC hay raw theo policy; mã hóa UTF-8 nhất quán"]
    F --> G["Argon2id/bcrypt/scrypt/PBKDF2 với salt/cost"]
    G --> H[("Lưu verifier và metadata vào database")]
    I["Đăng nhập: nhập mật khẩu ứng viên"] --> J["Parse, chọn policy của hash lịch sử"]
    H --> J
    J --> K["Đúng encoding/normalization rồi verify"]
    K --> L{"Khớp?"}
    L -->|Không| M["Lỗi chung + rate limit; không tiết lộ password"]
    L -->|Có| N["MFA/session; rehash nếu cần theo policy"]
```

### 6.1. Browser và bộ gõ

- Thử **gõ trực tiếp, paste từ password manager, autofill, bàn phím mobile** và các bộ gõ tiếng Việt khác nhau.
- Đảm bảo `input type="password"` không tự động chuyển chữ hoa, tự sửa chính tả hoặc thay Unicode theo đường không kiểm soát; thuộc tính UI giúp UX nhưng **backend vẫn là nơi thực thi chính sách**.
- Kiểm tra gửi bằng Enter, nút Submit, đóng/mở bàn phím ảo, input composition (IME): không lấy chuỗi trước khi quá trình ghép dấu hoàn tất.
- Không tự thêm hoặc xóa whitespace khi nhận dữ liệu từ form, kể cả khi giá trị được đi qua state management hay validation thư viện.

### 6.2. JSON và các dạng encode

JSON có thể truyền ký tự Unicode trực tiếp hoặc qua escape `\uXXXX`; sau parse đúng cách chúng phải tạo **cùng chuỗi code point**. Nhưng chuỗi chứa **literal** dấu gạch chéo ngược và chữ `u` là đầu vào khác.

```json
{"password":"caf\u00e9"}
```

và

```json
{"password":"café"}
```

sau parse JSON chuẩn đều biểu diễn `café`. Ngược lại, trường có text literal `caf\\u00e9` là một bí mật khác. Tránh decode hai lần hoặc xử lý lại escape trên password sau khi JSON parser đã hoàn tất.

Trong URL-encoded form, dấu `+` có thể được giải mã thành dấu cách theo quy tắc biểu diễn form; **không** tự nối chuỗi truy vấn hoặc gửi mật khẩu trong URL. Dùng API client hỗ trợ encode form/JSON đúng, qua HTTPS.

### 6.3. API, database và hạ tầng

- Mật khẩu phải được truyền qua **TLS/HTTPS**; client-side hashing tự phát không thay thế bảo vệ kênh.
- Không chuyển password qua tham số dòng lệnh, query string, log hoặc analytics.
- Database nên lưu **hash dạng text/bytes được thư viện xuất ra**, không lưu password rõ. Collation case-insensitive trên cột email không có nghĩa password có thể case-insensitive.
- Nếu cần lưu `input_policy`, nó là metadata **server-side** được kiểm soát, không được client tự chỉ định để tìm một cách verify trả True.
- API lỗi input không hợp lệ cần phản hồi có kiểm soát, không lộ stack trace, password hoặc byte hex của secret.

## 7. Thiết kế một input policy có phiên bản

Một hệ thống mới có thể chọn:

```text
input_policy = nfc_utf8_v1

Khi ĐĂNG KÝ hoặc ĐỔI/RESET mật khẩu:
    nhận chuỗi Unicode
    kiểm tra kích thước và encoding hợp lệ
    áp dụng NFC một lần ở backend
    encode UTF-8 strict
    áp password policy mới
    hash bằng KDF đã chọn với salt mới
    lưu hash và input_policy

Khi ĐĂNG NHẬP:
    lấy input_policy từ bản ghi đã lưu
    biến đổi ứng viên bằng CHÍNH policy lịch sử
    verify với hash/salt/cost lịch sử
    KHÔNG áp policy mới gây khóa mật khẩu cũ trước verify
```

### 7.1. Tại sao cần giới hạn cả trước và sau biến đổi?

Một chuỗi rất lớn có thể gây tốn CPU/RAM khi parse và chuẩn hóa, **trước cả password KDF**. Do đó:

1. Đặt trần kích thước payload ở gateway/framework.
2. Kiểm tra số code point/byte tối đa của chuỗi gốc theo giới hạn kỹ thuật rõ ràng.
3. Mã hóa/chuẩn hóa bằng API chuẩn, không tự viết bảng thay dấu.
4. Kiểm tra byte đầu ra; các thuật toán và thư viện có giới hạn riêng.

Trần byte kỹ thuật không đồng nghĩa yêu cầu người dùng phải đặt mật khẩu **tối thiểu** từng ấy byte; không nên áp mức tối thiểu của mật khẩu mới để từ chối verify mật khẩu lịch sử.

### 7.2. Ví dụ mã hóa đầu vào bằng Python

```python
import unicodedata

MAX_INPUT_CODE_POINTS = 4096   # Chỉ là trần kỹ thuật minh họa.
MAX_INPUT_UTF8_BYTES = 4096
CURRENT_INPUT_POLICY = "nfc_utf8_v1"
LEGACY_INPUT_POLICY = "raw_utf8_v0"


def password_bytes(password: str, input_policy: str) -> bytes:
    """Xử lý input nhất quán, không trim/casefold/xóa dấu."""
    if not isinstance(password, str):
        raise ValueError("Expected Unicode password")
    if len(password) > MAX_INPUT_CODE_POINTS:
        raise ValueError("Password input exceeds technical limit")

    # Từ chối surrogate không thể encode và input rất lớn từ sớm.
    raw = password.encode("utf-8", "strict")
    if len(raw) > MAX_INPUT_UTF8_BYTES:
        raise ValueError("Password input exceeds technical limit")

    if input_policy == CURRENT_INPUT_POLICY:
        prepared = unicodedata.normalize("NFC", password)
    elif input_policy == LEGACY_INPUT_POLICY:
        prepared = password
    else:
        raise ValueError("Unsupported password input policy")

    result = prepared.encode("utf-8", "strict")
    if len(result) > MAX_INPUT_UTF8_BYTES:
        raise ValueError("Password input exceeds technical limit")
    return result
```

**Giới hạn của mã:** các số 4096 chỉ để minh họa chính sách giới hạn tài nguyên; cần chọn theo UX, runtime và tải thật. `password_bytes` **không quyết định độ mạnh mật khẩu** và không xác thực người dùng; input có thể rỗng để bộ verify legacy xử lý theo metadata, còn việc tạo password mới phải dùng chính sách tối thiểu/blocklist riêng.

Hàm `str.encode("utf-8", "strict")` có thể ném `UnicodeEncodeError` với surrogate lẻ; endpoint thật phải bắt lỗi, trả phản hồi an toàn và tránh ghi nội dung mật khẩu vào log. Không dùng chế độ `errors="ignore"` hoặc `errors="replace"` vì chúng **âm thầm đổi secret**.

## 8. Thực hành Argon2id: hash/verify nhất quán cho Unicode

`argon2-cffi` có API tạo hash với salt ngẫu nhiên và verify theo salt/cost lưu trong hash. Ứng dụng chỉ nên truyền **byte được tạo theo policy nhất quán**, không tự dùng salt mới ở bước verify.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, chỉ minh họa; cần benchmark thực tế.
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def create_password_record(password: str) -> dict[str, str]:
    # Trước đó: validate mật khẩu mới theo policy/compromised blocklist.
    prepared = password_bytes(password, CURRENT_INPUT_POLICY)
    return {
        "input_policy": CURRENT_INPUT_POLICY,
        "password_hash": hasher.hash(prepared),  # Salt CSPRNG mới.
    }


def verify_password_record(
    stored: dict[str, str], candidate: str
) -> bool:
    try:
        # Metadata phải đến từ database server đã kiểm soát,
        # KHÔNG từ tham số mà client tự chọn.
        prepared = password_bytes(candidate, stored["input_policy"])
        return hasher.verify(stored["password_hash"], prepared)
    except (KeyError, TypeError, ValueError, UnicodeError,
            InvalidHashError, VerificationError):
        return False
```

Ví dụ round-trip:

```python
password = "Đừng tự cắt dấu nhé 🔒!"
record = create_password_record(password)

assert verify_password_record(record, password)
assert not verify_password_record(record, "Đừng tự cắt dấu nhé 🔒?")

precomposed = "Cafe\u0301 an toan!"
record2 = create_password_record(precomposed)
assert verify_password_record(record2, "Caf\u00e9 an toan!")
```

Đoạn mã minh họa **nguyên tắc dữ liệu**, không phải endpoint đăng ký/đăng nhập hoàn chỉnh. Production cần rate limit, quota KDF, xử lý đồng thời, kiểm tra chính sách mật khẩu mới, MFA/session, logging có bảo vệ và kiểm thử phiên bản thư viện.

### 8.1. Vì sao không so hai chuỗi hash toàn phần?

Argon2id thường sinh salt mới khi tạo hash; `hash(password)` lần 1 và lần 2 trả hai chuỗi khác nhau dù password giống nhau. Khi đăng nhập, phải gọi `verify(stored_hash, candidate)` để dùng **salt/cost của hash đã lưu**, không sinh lại hash với salt ngẫu nhiên rồi so trực tiếp hai chuỗi.

### 8.2. Một điểm nhỏ về encoding

Nếu một API password hashing nhận `str`, nó có thể tự encode UTF-8. Việc ứng dụng biến đổi input rồi encode một lần rõ ràng giúp xác định contract. **Không encode UTF-8 hai lần** (ví dụ lấy chuỗi hex/base64 của password rồi đem hash) hoặc thay đổi cách encode giữa đăng ký và đăng nhập.

## 9. Lưu ý đặc biệt: bcrypt thường giới hạn 72 byte

Nhiều triển khai bcrypt truyền thống chỉ xử lý tối đa **72 byte đầu vào**, không phải 72 “ký tự nhìn thấy”. Một số phiên bản thư viện cũ âm thầm cắt, còn phiên bản mới có thể báo lỗi thay vì cắt. Vì vậy số code point không đủ để đánh giá input bcrypt.

Ví dụ:

```python
emoji_password = "🔒" * 19
encoded = emoji_password.encode("utf-8")

assert len(emoji_password) == 19
assert len(encoded) == 76  # 19 × 4 byte.
assert len(encoded) > 72
```

Nếu một hệ thống âm thầm cắt phần cuối, hai mật khẩu khác nhau nhưng có cùng tiền tố byte có thể bị chấp nhận như nhau. Điều này đặc biệt nguy hiểm nếu giao diện không giải thích rõ; không dùng việc cắt ngầm làm phương pháp tương thích cho đăng ký mới.

### 9.1. Phân biệt đăng ký mới và xác minh legacy

| Luồng | Yêu cầu |
| --- | --- |
| Tạo bcrypt hash **mới** | Kiểm tra số byte **sau input policy**; nếu vượt giới hạn của phiên bản đang dùng, từ chối rõ hoặc chọn Argon2id thay vì cắt |
| Verify bcrypt **lịch sử** | Hiểu đúng phiên bản thư viện và cách xử lý 72 byte tại thời điểm tạo hash; tránh khóa tài khoản cũ bằng quy tắc mới không tương thích |
| Chuyển bcrypt sang Argon2id | Verify thành công theo quy tắc lịch sử, sau đó tạo hash Argon2id với salt/cost hiện tại; chuyển đổi input policy phải có quyết định và kiểm thử riêng |
| Kiểm tra Unicode | So code point/byte, NUL, emoji, dấu tổ hợp ở cả client và backend; tuyệt đối không tự thay input |

Với hệ thống mới cần cho phép passphrase Unicode dài, **Argon2id** hoặc KDF phù hợp khác thường dễ tránh lỗi giới hạn 72 byte hơn. Dù vậy, Argon2id/scrypt/PBKDF2 vẫn cần trần kích thước để ngăn DoS và bộ nhớ/CPU được kiểm soát.

## 10. PBKDF2 và scrypt: byte phải nhất quán

Khi dùng trực tiếp `hashlib.pbkdf2_hmac` hoặc `hashlib.scrypt`, ứng dụng chịu trách nhiệm chuẩn hóa, mã hóa, sinh salt CSPRNG, lưu metadata và so verifier bằng cách phù hợp.

### 10.1. PBKDF2-HMAC-SHA256 minh họa

```python
import hashlib
import hmac
import secrets

PBKDF2_ROUNDS = 600_000  # Ví dụ, cần đánh giá theo yêu cầu và benchmark.


def make_pbkdf2_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(16)  # Mới cho mỗi hash.
    prepared = password_bytes(password, CURRENT_INPUT_POLICY)
    verifier = hashlib.pbkdf2_hmac(
        "sha256", prepared, salt, PBKDF2_ROUNDS, dklen=32
    )
    return {
        "algorithm": "pbkdf2_hmac_sha256",
        "input_policy": CURRENT_INPUT_POLICY,
        "salt_hex": salt.hex(),
        "iterations": PBKDF2_ROUNDS,
        "digest_hex": verifier.hex(),
    }


def check_pbkdf2_record(record: dict[str, object], candidate: str) -> bool:
    try:
        if record["algorithm"] != "pbkdf2_hmac_sha256":
            return False
        iterations = int(record["iterations"])
        if not (100_000 <= iterations <= 2_000_000):
            return False
        salt = bytes.fromhex(str(record["salt_hex"]))
        expected = bytes.fromhex(str(record["digest_hex"]))
        if len(salt) != 16 or len(expected) != 32:
            return False
        prepared = password_bytes(candidate, str(record["input_policy"]))
        actual = hashlib.pbkdf2_hmac(
            "sha256", prepared, salt, iterations, dklen=32
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, UnicodeError):
        return False
```

`hmac.compare_digest()` tránh một số rò rỉ timing do so byte dừng sớm, **không làm toàn endpoint constant-time** khi nhánh lookup không có tài khoản bỏ qua KDF, hay khi thuật toán/cost legacy khác nhau. Khi dùng API Argon2id/bcrypt, ưu tiên `verify()`/`checkpw()` của thư viện.

### 10.2. scrypt và metadata

Với scrypt, nguyên tắc giống PBKDF2:

```python
def scrypt_hash_for_new_password(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(16)
    prepared = password_bytes(password, CURRENT_INPUT_POLICY)
    n, r, p = 1 << 15, 8, 1  # Minh họa; cần benchmark.
    output = hashlib.scrypt(
        prepared, salt=salt, n=n, r=r, p=p,
        dklen=32, maxmem=128 * 1024 * 1024,
    )
    return {
        "algorithm": "scrypt",
        "input_policy": CURRENT_INPUT_POLICY,
        "salt_hex": salt.hex(),
        "n": n, "r": r, "p": p,
        "digest_hex": output.hex(),
    }
```

Ở lần verify, dùng đúng **salt, `n/r/p` và input policy lưu trong bản ghi**; không sinh salt mới. Mọi giá trị metadata phải nằm trong tập cấu hình lịch sử cho phép, tránh parameter injection gây cạn RAM.

## 11. Bài test Python: round-trip, canonical equivalence và khác biệt thật

Kiểm thử nên xác nhận **quan hệ** giữa các đầu vào (metamorphic test), không chỉ một vài giá trị hard-code. Ví dụ pytest dưới đây dùng các hàm `create_password_record` và `verify_password_record` ở phần 8; đây là **mã minh họa, chưa thực thi trong bài học**.

### 11.1. Round-trip với ký tự đặc biệt

```python
import pytest


@pytest.mark.parametrize("password", [
    "Password with spaces!",
    "  co dau cach dau cuoi  ",
    "Dấu tiếng Việt: ắ ễ ộ!",
    "emoji 🔒🧩👩‍💻",
    "quote ' \" slash / backslash \\",
    "punctuation < > & = ? + % #",
    "a\tb",
    "a\nb",
    "a\x00b",
    "a\u00a0b",      # NBSP
    "a\u200bb",      # zero-width space
    "ab\u202ecd",    # bidi override
    "\uff21BC",      # fullwidth A
    "مرحباשלום",    # scripts hỗn hợp
    "🔒" * 19,       # >72 bytes, Argon2id vẫn xử lý.
])
def test_special_character_round_trip(password):
    record = create_password_record(password)
    assert verify_password_record(record, password)
```

Trong hệ thống thật, **policy tạo mật khẩu mới** có thể không cho phép một số chuỗi cực ngắn hoặc control character, khi đó bộ kiểm thử cần tách:

- **Test tầng codec/KDF** để xác nhận xử lý Unicode và binary.
- **Test API đăng ký** để xác nhận bị từ chối rõ theo chính sách.
- **Test API đăng nhập legacy** để không khóa người dùng đã có hash hợp lệ dưới quy tắc cũ.

Không tạo test mà âm thầm sửa input để “cho qua” chính sách.

### 11.2. NFC phải giữ canonical equivalence

```python
@pytest.mark.parametrize("decomposed,composed", [
    ("e\u0301", "\u00e9"),
    ("a\u0306\u0301", "\u1eaf"),  # tiếng Việt: ắ
])
def test_nfc_equivalent_passwords(decomposed, composed):
    prefix = "prefix-keo-dai-"
    first = prefix + decomposed
    second = prefix + composed

    assert first != second
    assert password_bytes(first, CURRENT_INPUT_POLICY) == \
           password_bytes(second, CURRENT_INPUT_POLICY)

    stored = create_password_record(first)
    assert verify_password_record(stored, second)
```

### 11.3. Không được gộp các chuỗi khác nhau theo policy NFC

```python
@pytest.mark.parametrize("left,right", [
    ("Aa-12345", "aa-12345"),      # Khác chữ hoa/thường.
    ("a-123456", "\u0430-123456"),  # Latin a vs Cyrillic a.
    ("A-123456", "\uff21-123456"),  # A thường vs fullwidth A.
    ("a b-1234", "ab-1234"),       # Dấu cách là một phần secret.
    ("a b-1234", "a\u00a0b-1234"), # Space vs NBSP theo NFC.
    ("abc-1234", "abc-1234 "),     # Trailing space.
    ("ab-12345", "a\u200bb-12345"),# Zero-width space.
])
def test_nfc_does_not_fold_unrelated_inputs(left, right):
    assert password_bytes(left, CURRENT_INPUT_POLICY) != \
           password_bytes(right, CURRENT_INPUT_POLICY)
    stored = create_password_record(left)
    assert not verify_password_record(stored, right)
```

### 11.4. Legacy raw-UTF8 phải có hành vi khác

```python
def test_legacy_raw_utf8_keeps_canonical_forms_distinct():
    raw = "e\u0301-passphrase"
    composed = "\u00e9-passphrase"
    assert password_bytes(raw, LEGACY_INPUT_POLICY) != \
           password_bytes(composed, LEGACY_INPUT_POLICY)

    legacy_hash = hasher.hash(password_bytes(raw, LEGACY_INPUT_POLICY))
    stored = {
        "input_policy": LEGACY_INPUT_POLICY,
        "password_hash": legacy_hash,
    }
    assert verify_password_record(stored, raw)
    assert not verify_password_record(stored, composed)
```

Đây là ví dụ vì sao **không áp input policy mới lên mọi hash lịch sử**. Hai biểu diễn tương đương theo NFC có thể **không** tương đương đối với những tài khoản đã được lưu dưới chính sách raw.

## 12. Kiểm thử giới hạn byte, Unicode lỗi và hành vi từ chối

Một hệ thống phải tránh biến đầu vào hợp lệ thành bí mật khác, nhưng vẫn cần **giới hạn tải và loại bỏ dữ liệu không hợp lệ** một cách nhất quán.

```python
def test_utf8_byte_length_not_visual_length():
    password = "🔒" * 19
    assert len(password) == 19
    assert len(password.encode("utf-8")) == 76
    assert len(password.encode("utf-8")) > 72


def test_no_silent_trim_or_casefold():
    assert password_bytes(" X ", CURRENT_INPUT_POLICY) != \
           password_bytes("x", CURRENT_INPUT_POLICY)
    assert password_bytes(" X ", CURRENT_INPUT_POLICY) != \
           password_bytes("X", CURRENT_INPUT_POLICY)


def test_invalid_surrogate_is_rejected():
    with pytest.raises(UnicodeEncodeError):
        password_bytes("abc\ud800", CURRENT_INPUT_POLICY)


def test_oversized_input_is_rejected_before_kdf():
    too_long = "🔒" * 2000   # Hơn giới hạn byte ví dụ.
    with pytest.raises(ValueError):
        password_bytes(too_long, CURRENT_INPUT_POLICY)


def test_unknown_policy_is_not_guessed():
    record = create_password_record("Vi du an toan!🔒")
    record["input_policy"] = "unknown-policy"
    assert not verify_password_record(record, "Vi du an toan!🔒")
```

**Cảnh báo test:** chỉ thử các case rất dài trong môi trường kiểm thử có giới hạn tài nguyên. Không để service chạy vô hạn phép KDF cho input hàng megabyte; giới hạn HTTP body, số tác vụ hash và rate limit đều cần thiết.

### 12.1. Kiểm thử metamor­phic và fuzz có ranh giới

Có thể sinh thêm dữ liệu test theo nhóm mã Unicode và kiểm tra:

1. `verify(hash(x), x)` phải đúng cho `x` được chính sách tạo hash chấp nhận.
2. Nếu `NFC(x) == NFC(y)`, việc verify với `y` phải đúng cho hash tạo từ `x` dưới policy NFC.
3. Nếu byte sau chuẩn hóa khác nhau, không được tự coi hai mật khẩu bằng nhau.
4. Input không hợp lệ hoặc quá giới hạn phải từ chối **trước** KDF, không lộ secret trong lỗi.
5. Verify không được tự tạo salt mới, áp password policy mới gây thay đổi bí mật hoặc thử nhiều phiên bản normalization không giới hạn.

Phép thử cần giới hạn số case, kích thước input và work factor trong môi trường test để không tự gây DoS. Các framework fuzzing là công cụ hữu ích, nhưng **không được chạy fuzz trực tiếp trên endpoint production hoặc dữ liệu người dùng thật khi chưa được cho phép**.

## 13. Kiểm thử bảo mật ở ranh giới HTML, SQL, log và dữ liệu vận chuyển

Các ký tự như `'`, `"`, `<`, `>`, `&`, `;` và `\` không phải lý do mặc nhiên để cấm đặt mật khẩu. Rủi ro thường đến từ việc **dùng sai dữ liệu tại ranh giới xử lý**.

### 13.1. SQL injection không được giải bằng “cấm dấu nháy”

**Sai**:

```python
# PHẢN VÍ DỤ. Không đặt password vào câu SQL bằng nối chuỗi.
sql = "SELECT * FROM users WHERE email = '" + user_input + "'"
```

**Đúng về nguyên tắc**:

```python
# API DB-API dùng parameterized query (cú pháp tùy driver).
cursor.execute(
    "SELECT password_hash, input_policy FROM users WHERE email = %s",
    (normalized_email,),
)
# Mật khẩu chỉ đi vào password_bytes() và thư viện KDF, không vào SQL text.
```

Password hashing và parameterized queries giải quyết hai rủi ro **khác nhau**. Không cố “sanitize SQL” mật khẩu bằng cách xóa ký tự nháy; như thế làm thay đổi mật khẩu.

### 13.2. XSS và HTML escaping là trách nhiệm hiển thị

Không bao giờ cần hiển thị lại mật khẩu rõ trong trang quản trị hoặc log. Nếu có lỗi nhập dữ liệu, thông báo nên chỉ nêu **điều kiện không thỏa** (ví dụ kích thước vượt trần) chứ không ghép mật khẩu vào HTML. HTML escaping áp dụng **khi render dữ liệu vào HTML**, không phải chuyển đổi mật khẩu trước khi hash.

### 13.3. Bảo vệ dữ liệu khi logging, tracing và metrics

**Không ghi mật khẩu rõ, phiên bản chuẩn hóa của nó, hex byte của mật khẩu, hash trung gian, pepper hoặc reset token** vào log/analytics. Ngay cả test failure message chứa `repr(password)` cũng cần xem là nhạy cảm nếu dữ liệu test có thể lấy từ môi trường thực.

Một sự kiện an toàn có thể chỉ lưu `event_id`, loại lỗi như `invalid_utf8`/`input_too_large`, policy version và thời gian xử lý ở mức phù hợp, không chứa bí mật. Lỗi khác nhau theo tài khoản tồn tại/không tồn tại cũng có thể dẫn tới **account enumeration**.

## 14. Unicode trong đăng ký, đăng nhập, rehash, đổi và reset mật khẩu

Một bộ test tốt phải chạy xuyên **vòng đời** chứ không dừng ở một hàm codec.

| Bước | Điều cần đảm bảo |
| --- | --- |
| **Đăng ký** | Validate mật khẩu mới; chọn policy NFC/raw rõ ràng; sinh salt CSPRNG mới; hash KDF/cost hiện tại; lưu metadata |
| **Đăng nhập** | Dùng input policy lịch sử, salt/cost lịch sử; không tự trim/lowercase; verify đúng trước MFA/session |
| **Đổi mật khẩu** | Step-up/reauthentication theo chính sách; kiểm tra mật khẩu mới; tạo hash/salt mới; không dùng byte của hash cũ làm mật khẩu mới |
| **Reset mật khẩu** | Reset token entropy cao, hạn ngắn, một lần; mật khẩu mới được xử lý theo policy hiện hành rồi hash với salt mới |
| **Rehash cùng mật khẩu** | Chỉ sau verify thành công; không tự áp normalization mới vào legacy khi chưa có quyết định migration; cập nhật có điều kiện |
| **Tài khoản legacy** | Biết encoding, normalization, bcrypt truncation và thuật toán lịch sử; không suy đoán hàng loạt biến thể |
| **MFA/step-up** | Không coi verify mật khẩu đúng là đủ nếu còn MFA; step-up trước thay đổi thông tin bảo mật |

### 14.1. Migration từ raw UTF-8 sang NFC

Giả sử hệ thống cũ lưu `raw_utf8_v0`. Một người dùng đã đặt mật khẩu decomposed `"e\u0301"`; khi đăng nhập bằng chuỗi composed `"\u00e9"`, verifier cũ có thể từ chối. Nếu backend đột ngột áp NFC cho mọi tài khoản, hành vi xác minh có thể thay đổi, và **một số mật khẩu được chấp nhận dưới chính sách mới mà trước đó không được chấp nhận**.

Quy trình an toàn hơn:

1. **Xác định phiên bản input policy đã thực sự phát hành**, không đoán từ thời điểm tạo hash nếu nguồn metadata không đáng tin.
2. Verify legacy theo **quy tắc cũ** trước, với thuật toán, salt và cost của hash đó.
3. Khi người dùng đổi/reset mật khẩu, tạo secret mới theo **policy hiện hành**, lưu version mới.
4. Nếu lựa chọn rehash sau login để chuyển normalization, phải **đánh giá trước thay đổi tập đầu vào được chấp nhận**, tương thích UX và rủi ro, ghi rõ phiên bản và test. Đôi khi nên giữ input policy cũ cho hash được rehash cho đến lần đặt mật khẩu mới.
5. Chuyển đổi có điều kiện để không ghi đè lần đổi mật khẩu đồng thời. Không “đổi mật khẩu của người dùng” bằng cách băm lại hash cũ.

### 14.2. Cẩn thận với phiên bản Unicode

Bộ thư viện Unicode, hệ điều hành và trình duyệt có thể cập nhật dữ liệu Unicode theo thời gian. Với chính sách normalization, cần kiểm thử khi nâng runtime và ghi nhận chính sách/phiên bản có ảnh hưởng đến tính tương thích. Không giả định mọi bộ gõ hoặc thiết bị giữ cùng byte khi người dùng nhập chuỗi hiển thị giống nhau.

### 14.3. Không tạo lỗ hổng timing và resource exhaustion

Một endpoint login có thể trả về rất nhanh khi input sai encoding nhưng chậm khi chạy Argon2id trên tài khoản tồn tại. Điều đó cần được đánh giá với phản hồi chung, quota và mô hình timing. Không vì muốn cân bằng thời gian mà chạy KDF vô hạn trên input lỗi; ưu tiên giới hạn kích thước, tốc độ và số KDF đồng thời.

## 15. Ma trận kiểm thử end-to-end cho sản phẩm

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| U-01 | Đăng ký mật khẩu có dấu tiếng Việt precomposed | Tạo hash và đăng nhập đúng |
| U-02 | Đăng ký decomposed, đăng nhập precomposed theo NFC | Verify đúng dưới cùng policy NFC |
| U-03 | Tài khoản legacy raw nhập dạng Unicode khác | Hành vi theo policy lịch sử, không tự chuẩn hóa |
| U-04 | Mật khẩu có dấu cách đầu/cuối | Không bị trim ngầm |
| U-05 | Tab, newline, NBSP | Giữ nguyên hoặc từ chối rõ theo policy tạo mới |
| U-06 | Emoji ngoài BMP và ZWJ emoji | Hash/verify đúng, không hỏng tại UTF-16/UTF-8 |
| U-07 | Zero-width space, variation selector | Không tự xóa khi nhận/verify |
| U-08 | Bidi/RTL control và chữ Ả Rập | Không đảo logical code point hoặc lộ secret trong UI |
| U-09 | Latin và Cyrillic confusable | Không tự gộp các ký tự khác theo NFC |
| U-10 | Fullwidth A và A dưới NFC/NFKC | Kết quả đúng dạng policy, không tự chuyển |
| U-11 | Dấu nháy, ampersand, backslash, ký tự HTML | Không gây SQL injection/XSS; xử lý dữ liệu đúng |
| U-12 | JSON escape Unicode và Unicode trực tiếp | Cùng giá trị sau parse đúng |
| U-13 | Literal backslash-u so với ký tự thật | Hai mật khẩu khác nếu byte khác |
| U-14 | Byte UTF-8 lỗi/surrogate lẻ | Trả lỗi an toàn; không thay bằng ký tự khác |
| U-15 | Mật khẩu có NUL | Xử lý nhất quán theo API; không bị cắt kiểu C-string |
| U-16 | Mật khẩu >72 byte với bcrypt mới | Từ chối rõ hoặc chọn KDF phù hợp; không cắt ngầm |
| U-17 | bcrypt legacy đã cắt ở 72 byte | Verify tương thích theo quy tắc lịch sử được kiểm soát |
| U-18 | Mật khẩu vượt trần kỹ thuật nhiều byte | Chặn trước KDF; không cạn CPU/RAM |
| U-19 | Hai hash của cùng mật khẩu | Salt ngẫu nhiên khiến verifier thường khác nhưng cả hai verify đúng |
| U-20 | Đăng nhập sai với một ký tự đặc biệt bị đổi | Không cho đăng nhập; phản hồi chung, rate limit |
| U-21 | Đổi mật khẩu Unicode rồi đăng nhập lại | Hash/salt mới và policy hiện hành; mật khẩu cũ không hợp lệ |
| U-22 | Reset mật khẩu Unicode | Token reset hợp lệ, single-use; hash mới sau reset |
| U-23 | Rehash khi nâng cost, đồng thời đổi mật khẩu | Không ghi đè hash mới bằng rehash cũ |
| U-24 | Nâng cấp runtime/Unicode library | Chạy lại bộ canonical-equivalence regression |
| U-25 | Đăng nhập trên mobile, desktop và password manager | Kết quả giống nhau theo policy đã công bố |
| U-26 | Account không tồn tại/legacy lỗi | Không lộ trạng thái qua body/status/timing rõ rệt |
| U-27 | User mất MFA trong lúc cần đổi password Unicode | Không bỏ qua MFA; dùng recovery có kiểm chứng |
| U-28 | Log/tracing/screenshot hỗ trợ khi xảy ra lỗi Unicode | Không chứa password hoặc token nhạy cảm |

### 15.1. Mẫu kiểm thử UX và API

Thực hiện thử nghiệm trên **môi trường cho phép** với tài khoản kiểm thử riêng:

1. Tạo mật khẩu gồm dấu tổ hợp, emoji và whitespace có kiểm soát; lưu trong password manager.
2. Đăng ký qua desktop và đăng nhập bằng mobile; thử cả paste và gõ trực tiếp.
3. Đổi các biểu diễn canonically equivalent (NFC) để kiểm tra đúng policy.
4. Thử những thay đổi **không tương đương** (thêm dấu cách, đổi chữ hoa, thay script) để bảo đảm không được chấp nhận.
5. Thử đổi/reset, rehash và MFA/step-up; kiểm tra audit không lưu mật khẩu.
6. Mô phỏng request đồng thời, lỗi DB/Unicode, rate limit và giới hạn bộ nhớ trước KDF.

Không dùng mật khẩu thật của người dùng để tái hiện lỗi, không copy mật khẩu vào ticket, và không ghi ảnh chụp password field đang hiện rõ nếu không có kiểm soát dữ liệu.

## 16. Case study: mật khẩu tiếng Việt nhập đúng nhưng bị từ chối

Một nền tảng lưu mật khẩu Argon2id với salt đúng cách. Người dùng đăng ký từ điện thoại bằng mật khẩu có chữ `ắ`. Frontend điện thoại gửi chuỗi precomposed `"\u1eaf"`. Một công cụ nhập liệu trên máy tính lại gửi `"a\u0306\u0301"`, trông tương tự. Khi đăng nhập, backend trả “Sai mật khẩu”.

Nhóm kỹ thuật đề xuất:

**A.** Bỏ tất cả dấu tiếng Việt và dấu cách ở cả đăng ký và đăng nhập để “tránh Unicode”.

**B.** Mỗi lần verify, thử thêm các biến thể `trim()`, `lower()`, `NFD`, `NFC`, `NFKC` và bỏ dấu cho đến khi một hash khớp.

**C.** Xác minh input policy đã dùng cho từng bản ghi; với hệ thống mới chọn normalization rõ ràng (ví dụ NFC), áp nhất quán trước khi hash và verify. Với tài khoản legacy, verify theo quy tắc cũ, hỗ trợ đổi/reset qua quy trình an toàn và có kế hoạch migration có phiên bản.

**Phương án C phù hợp nhất.**

- A làm thay đổi bí mật người dùng, có thể gộp nhiều mật khẩu khác nhau và phá tương thích.
- B khiến luồng xác minh chấp nhận **nhiều biến thể không được đặc tả**, tăng công việc KDF, tạo nguy cơ DoS/timing và khó kiểm soát an ninh.
- C cho phép sửa nguồn gốc lỗi và duy trì tính dự đoán được của password verification.

### Câu hỏi thảo luận

1. Nếu Argon2id và salt hoạt động đúng, tại sao người dùng vẫn có thể gặp lỗi “sai mật khẩu”?
2. Sự khác biệt giữa code point, byte UTF-8 và grapheme cluster thể hiện thế nào ở chữ `ắ`?
3. Vì sao `NFC` và `NFKC` không nên được thay thế cho nhau mà không có quyết định policy?
4. Nếu bcrypt cũ đã cắt đầu vào ở 72 byte, phải làm gì để người dùng nâng cấp mà không bị khóa?
5. Vì sao không nên gọi `trim()` khi xử lý mật khẩu?
6. Những kiểm thử nào cần chạy khi thay bộ gõ, trình duyệt hoặc runtime Unicode?
7. Khi mật khẩu có ký tự `'` và `<`, nên sửa vấn đề SQL/XSS ở đâu?
8. Khi chuyển input policy, tại sao phải lưu metadata và kiểm tra xung đột rehash/đổi mật khẩu?

## 17. Checklist và câu hỏi tự kiểm tra

- [ ] Có **input policy rõ ràng, có phiên bản**, được áp nhất quán khi tạo và verify hash.
- [ ] Phân biệt UTF-8 byte, Unicode code point, UTF-16 code unit và grapheme cluster.
- [ ] Test NFC equivalence cho tiếng Việt và ký tự tổ hợp; hiểu hệ quả của NFKC.
- [ ] Không âm thầm `trim`, `lower`, `casefold`, xóa dấu, chuyển whitespace hoặc bỏ ký tự vô hình.
- [ ] Test ký tự ASCII punctuation, dấu cách, newline, tab, NUL, emoji, ZWJ, bidi, NBSP và input lỗi.
- [ ] Test trực tiếp JSON/form, desktop/mobile, password manager và bộ gõ IME.
- [ ] Dùng strict UTF-8 và trần payload/byte để ngăn resource exhaustion.
- [ ] Với Argon2id/bcrypt, dùng API `verify()`/`checkpw()` thay vì băm bằng salt mới rồi so chuỗi.
- [ ] Với PBKDF2/scrypt, lưu salt, cost và input policy; so verifier bằng primitive phù hợp.
- [ ] Kiểm soát giới hạn **72 byte bcrypt** theo phiên bản thực tế, không cắt đầu vào mới âm thầm.
- [ ] Legacy dùng chính encoding/normalization cũ, migration có phiên bản và tránh xác minh nhiều biến thể tùy tiện.
- [ ] Đổi/reset mật khẩu tạo salt/hash mới; rehash cần verify thành công và update có điều kiện.
- [ ] Không đưa password vào URL, SQL string, HTML, log, metrics hoặc ticket.
- [ ] API có rate limiting, quota CPU/RAM KDF, thông báo lỗi chung, MFA/step-up và bảo vệ session.
- [ ] Test xung đột, nâng runtime/Unicode library, false positive và khả năng truy cập của người dùng.

### Tự trả lời

1. `len("🔒")` trong Python, độ dài UTF-16 JavaScript và độ dài UTF-8 khác nhau ra sao?
2. Vì sao `"e\u0301"` khác `"\u00e9"` trước NFC nhưng bằng nhau sau NFC?
3. NFC có biến ký tự fullwidth A thành ASCII A không? NFKC thì sao?
4. Vì sao ký tự zero-width joiner trong emoji không nên bị xóa tùy tiện?
5. Tại sao 19 emoji khóa có thể vượt giới hạn 72 byte bcrypt dù chỉ có 19 code point?
6. Vì sao phải giữ input policy lịch sử khi verify hash cũ?
7. Có nên cho nhiều kiểu normalization thử lại cho đến khi một hash khớp không?
8. Vì sao không thể dùng cách “cấm dấu nháy” làm phương pháp chống SQL injection cho password?
9. Unicode normalization thay đổi sức mạnh mật khẩu hay chỉ tính tương đương của biểu diễn?
10. Cần những lớp nào ngoài xử lý Unicode để bảo vệ password hashing và login trước tấn công online/offline?

**Điểm cần nhớ:** **kiểm thử ký tự đặc biệt là kiểm thử tính đúng và an toàn của toàn bộ đường truyền mật khẩu**, không chỉ hàm hash. Chọn rõ normalization (nếu có), mã hóa UTF-8 nhất quán, giữ nguyên whitespace/ký tự theo policy, kiểm soát giới hạn byte và tương thích legacy. Xác minh đúng thuật toán, salt, cost và input policy đã lưu; đừng tự sửa mật khẩu rồi thử nhiều biến thể. Kết hợp Argon2id/scrypt/bcrypt/PBKDF2 được cấu hình an toàn với rate limiting, MFA, recovery và bảo vệ phiên.

### Tài liệu tham khảo

- Unicode Consortium, [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/) — NFC, NFD, NFKC, NFKD và quy tắc tương đương.
- Unicode Consortium, [Unicode Standard Annex #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/) — grapheme cluster và phân đoạn văn bản.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets, input Unicode và yêu cầu xác thực (đối chiếu phiên bản áp dụng).
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt, work factor và giới hạn đầu vào.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — password policy, xác minh và chống lạm dụng đăng nhập.
- Python, [`unicodedata` — Unicode Database](https://docs.python.org/3/library/unicodedata.html) — API `normalize`, Unicode version và code point.
- Python, [`argon2-cffi PasswordHasher`](https://argon2-cffi.readthedocs.io/en/stable/api.html) — hash/verify, salt và tham số.
- OWASP, [SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — truy vấn tham số hóa thay vì cấm ký tự password.
