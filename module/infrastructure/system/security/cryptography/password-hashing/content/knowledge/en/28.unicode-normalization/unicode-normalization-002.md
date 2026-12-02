# Normalization

Người dùng đặt mật khẩu có dấu tiếng Việt trên điện thoại, sau đó nhập cùng những ký tự “trông giống hệt” trên laptop nhưng không đăng nhập được. Lỗi không nhất thiết nằm ở Argon2id, bcrypt hay cơ sở dữ liệu: hai chuỗi có thể hiển thị giống nhau nhưng được biểu diễn bằng **những dãy Unicode code point và byte UTF-8 khác nhau**. Password hashing làm việc với dữ liệu đầu vào ở dạng byte; nếu ứng dụng không xác định rõ cách chuyển đổi, cùng một mật khẩu theo cảm nhận của người dùng có thể tạo thành hai password verifier không tương thích.

**Normalization (chuẩn hóa Unicode)** là quá trình chuyển chuỗi Unicode sang một dạng biểu diễn được định nghĩa nhất quán, chẳng hạn **NFC**, để những chuỗi **tương đương chuẩn tắc** (*canonically equivalent*) có cùng dạng trước khi được mã hóa thành byte và đưa vào password KDF. Chuẩn hóa **không phải** làm chữ thường, xóa khoảng trắng, chuyển mọi ký tự nhìn giống nhau thành một ký tự hay tăng sức mạnh của mật khẩu.

Bài **“Normalization”** nằm trong chương **Unicode và chuẩn hóa** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng tới lưu và xác minh mật khẩu chống dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này giải thích **normalization nằm ở đâu trong pipeline**, cách chọn chính sách, tác động tới entropy và khả năng tương thích, cũng như cách triển khai/migration mà không làm hỏng password verifier đã lưu.

## 1. Ba tầng cần phân biệt: ký tự nhìn thấy, code point và byte

Khi nhập mật khẩu, người dùng nhìn thấy *ký tự* trên màn hình. Nhưng chương trình xử lý ít nhất ba tầng:

1. **Grapheme cluster** — một đơn vị chữ mà người dùng thường nhận là một ký tự; có thể gồm nhiều code point.
2. **Unicode code point** — đơn vị trừu tượng được ký hiệu như `U+00E9` hoặc `U+0301`.
3. **Byte encoding** — cách chuyển các code point thành byte để hàm mật mã xử lý, thường là **UTF-8**.

Ví dụ chữ `é` có thể được biểu diễn theo hai cách:

| Biểu diễn | Chuỗi code point | UTF-8 ở dạng hex | Điều người dùng nhìn thấy |
| --- | --- | --- | --- |
| Composed | `U+00E9` (LATIN SMALL LETTER E WITH ACUTE) | `C3 A9` | é |
| Decomposed | `U+0065 U+0301` (e + COMBINING ACUTE ACCENT) | `65 CC 81` | é |

Hai ô ở cột cuối có thể hiển thị **gần như giống hệt**, tùy font/hệ điều hành. Nhưng khi so sánh byte, `C3 A9` khác `65 CC 81`.

Trong tiếng Việt cũng có trường hợp tương tự:

```text
Ký tự nhìn thấy: "ắ"

Biểu diễn 1: U+1EAF
  LATIN SMALL LETTER A WITH BREVE AND ACUTE

Biểu diễn 2: U+0061 U+0306 U+0301
  'a' + COMBINING BREVE + COMBINING ACUTE ACCENT

UTF-8 của hai biểu diễn ban đầu khác nhau;
NFC của cả hai biểu diễn trở về cùng chuỗi code point.
```

**Hệ quả với password hash:** cùng salt và cùng tham số Argon2id nhưng hai chuỗi byte khác nhau thường tạo hai giá trị dẫn xuất khác nhau. Khi thư viện có salt ngẫu nhiên cho mỗi lần hash, hai chuỗi verifier mới còn khác nhau ngay cả khi **cùng** mật khẩu; vì vậy không được so sánh trực tiếp hai chuỗi verifier để kết luận người dùng nhập giống/khác.

### Độ dài phụ thuộc cách đếm

| Biểu thức với Python | Giá trị của `"é"` | Giá trị của `"e\u0301"` |
| --- | --- | --- |
| `len(text)` — số code point trong `str` (với dữ liệu này) | 1 | 2 |
| `len(text.encode("utf-8"))` — số byte UTF-8 | 2 | 3 |
| Số grapheme cluster người dùng thấy | Thường 1 | Thường 1 |

`len()` trong Python không phải bộ đếm grapheme cluster tổng quát. Một emoji nhiều thành phần, ký tự ghép hoặc chuỗi có *zero-width joiner* có thể gồm nhiều code point nhưng hiển thị thành một biểu tượng. Trong các hệ khác, `length` của chuỗi còn có thể tính theo **UTF-16 code unit** thay vì code point.

## 2. Bốn dạng chuẩn hóa Unicode

Unicode Standard Annex #15 (UAX #15) định nghĩa bốn dạng chuẩn hóa:

| Dạng | Tên | Hành vi chính | Ví dụ dễ hình dung |
| --- | --- | --- | --- |
| **NFD** | Canonical Decomposition | Tách các ký tự thành biểu diễn phân rã **chuẩn tắc** | `é` → `e` + dấu sắc kết hợp |
| **NFC** | Canonical Decomposition, followed by Composition | Phân rã chuẩn tắc rồi ghép lại khi có dạng ghép chuẩn tắc | `e` + dấu sắc kết hợp → `é` |
| **NFKD** | Compatibility Decomposition | Phân rã cả tương đương **tương thích** | Ký tự toàn chiều rộng `Ａ` → `A` |
| **NFKC** | Compatibility Decomposition, followed by Composition | Phân rã tương thích rồi ghép lại | `Ａ` → `A`; ligature `ﬃ` → `ffi` |

Ví dụ:

```text
Chuỗi đầu vào                    NFC             NFD             NFKC
---------------------------------------------------------------------------
"é" (U+00E9)                   "é"             "e\u0301"       "é"
"e\u0301"                      "é"             "e\u0301"       "é"
"Ａ" (FULLWIDTH LATIN A)       "Ａ"             "Ａ"             "A"
"ﬃ" (LATIN LIGATURE FFI)      "ﬃ"             "ﬃ"             "ffi"
```

**NFC và NFD bảo toàn tương đương chuẩn tắc**; **NFKC và NFKD** còn gộp những khác biệt tương thích mà trong một số ngữ cảnh người dùng muốn coi là khác biệt có chủ ý. Đây là lý do không nên chọn NFKC cho mật khẩu một cách tùy tiện chỉ vì “chuẩn hóa nhiều hơn”.

### Điều NFC làm được và không làm được

- **Làm được:** hai chuỗi canonically equivalent, như `U+00E9` và `U+0065 U+0301`, có cùng kết quả NFC.
- **Không làm được:** biến mọi ký tự **trông giống nhau** thành một ký tự. Chữ `a` Latin và một ký tự của bảng chữ khác trông tương tự có thể vẫn khác.
- **Không làm được:** đổi `Password` thành `password` — đó là *case folding* hoặc chuyển chữ thường, **không phải NFC**.
- **Không làm được:** tự xóa khoảng trắng ở đầu/cuối — `strip()` không phải Unicode normalization.
- **Không bảo đảm:** hai cách nhập trông giống hệt sẽ luôn cùng byte nếu khác biệt không thuộc canonical equivalence.

**Chuẩn hóa không phải phép “làm sạch mọi ký tự lạ”.** Nếu hệ thống muốn xử lý control characters, ký tự vô hình, bidi control hoặc số lượng byte lớn, phải có chính sách độc lập, được công bố và kiểm thử; không được âm thầm loại bỏ các ký tự tùy ý khi tạo/xác minh password.

## 3. Vì sao nhiều chính sách mật khẩu chọn NFC?

Mục tiêu của chuẩn hóa trong password verification là giảm trường hợp **cùng một chuỗi về mặt chuẩn tắc** bị xem là hai mật khẩu khác nhau do bộ gõ, hệ điều hành hoặc cách lưu văn bản.

Ví dụ, người dùng tạo password từ một tổ hợp chữ có dấu được nhập ở dạng decomposed trên thiết bị A. Đến lần đăng nhập bằng thiết bị B, bộ gõ gửi ký tự precomposed. Nếu cả hai luồng đều:

```text
nhận Unicode string
    -> NFC toàn chuỗi
    -> UTF-8
    -> password KDF với salt/params đã lưu
```

thì hai cách biểu diễn tương đương chuẩn tắc tạo ra **cùng dãy byte đầu vào password KDF**.

NIST SP 800-63B khuyến nghị dùng **NFC** khi chấp nhận mật khẩu có Unicode, trước khi hashing. Đây là một quyết định thiết kế có căn cứ, nhưng **hệ thống đã vận hành với chính sách khác không thể tự đổi sang NFC mà không xét dữ liệu lịch sử**.

NFC hữu ích vì:

1. Giải quyết nhóm **canonical equivalence** thường gặp ở dấu kết hợp.
2. Không gộp rộng các ký tự tương thích như NFKC, do đó ít thay đổi không gian mật khẩu hơn.
3. Có API được chuẩn hóa và hỗ trợ rộng, ví dụ `unicodedata.normalize("NFC", ...)` trong Python.
4. Có thể **idempotent**: chuẩn hóa NFC thêm lần nữa trên kết quả đã là NFC không đổi chuỗi.

**Không có câu trả lời “bắt buộc NFC” cho mọi hệ thống legacy.** Nếu dữ liệu đã hash **raw UTF-8** trong nhiều năm, việc tự áp NFC khi verify sẽ làm một số mật khẩu hợp lệ không còn khớp. Cần **version hóa chính sách đầu vào** và triển khai migration có kiểm soát.

## 4. Pipeline đúng: normalize trước hashing, không sửa hash đã lưu

Password hasher xử lý dữ liệu byte. Salt và work factor phải được quản lý bởi thư viện mật mã; normalization là **bước chuyển đổi đầu vào trước khi gọi KDF**.

```mermaid
flowchart TD
    A[Người dùng nhập mật khẩu Unicode] --> B[Server nhận input qua HTTPS/TLS]
    B --> C[Kiểm tra kiểu, giới hạn kích thước và chính sách]
    C --> D[Áp dụng NFC theo input_policy]
    D --> E[Encode UTF-8 nhất quán]
    E --> F[Password KDF: Argon2id/scrypt/bcrypt/PBKDF2]
    F --> G[Verifier: algorithm, salt, cost, hash]
    G --> H[(DB: verifier + input_policy_version)]
```

Ở bước **tạo mật khẩu** (đăng ký, đổi, đặt lại), tạo salt ngẫu nhiên mới và verifier mới. Ở bước **xác minh**:

- Đọc **chính sách chuyển đổi đầu vào đã gắn với verifier**; không suy từ “mặc định hiện nay”.
- Áp đúng normalization/encoding như khi **verifier cụ thể đó được tạo**.
- Dùng API `verify()` với salt/cost/algorithm được lưu, không tạo salt mới để so sánh chuỗi hash.
- Sau khi verify đúng, có thể rehash bằng chính sách mới và salt mới theo quy trình migration.

**Không sửa chuỗi hash đã lưu để biểu thị “đã normalize”.** Hash Argon2id của `NFD bytes` không thể biến thành hash của `NFC bytes` chỉ bằng đổi nhãn hay sửa salt. Nếu muốn đổi phép tiền xử lý, cần có **mật khẩu ứng viên đã được xác minh** hoặc quy trình đặt lại mật khẩu đã xác thực.

## 5. Chuẩn hóa là một phần của hợp đồng verifier

Một password verifier tự mô tả như chuỗi PHC của Argon2id có thể chứa:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Các phần `<...>` chỉ là minh họa, không phải verifier có thể chạy. Chuỗi này cho biết **thuật toán, phiên bản, cost, salt và hash**, nhưng **không tự cho biết ứng dụng có áp NFC trước hashing hay không**. Một phần mềm đọc được PHC không có nghĩa nó biết chính sách Unicode đã dùng ở tầng ứng dụng.

Ứng dụng có thể lưu **metadata riêng**:

| Trường | Ví dụ | Vai trò |
| --- | --- | --- |
| `password_verifier` | Chuỗi PHC Argon2id | Phép KDF và tham số xác minh |
| `input_policy` | `utf8-nfc-v1` | Cách chuyển mật khẩu Unicode thành dữ liệu đầu vào |
| `password_algorithm` (nếu cần) | `argon2id` | Chọn verifier thư viện; thường có sẵn trong PHC |
| `credential_version` | `8` | Chống cập nhật cạnh tranh khi rehash/change |
| `password_changed_at` | Timestamp | Theo dõi lần **đổi mật khẩu** thật |

Lưu ý: `input_policy` **khác với** `v=19` của Argon2, khác cost `m,t,p`, và khác phiên bản bảng database. Không nên tự nhét metadata tùy ý vào chuỗi PHC nếu thư viện không hỗ trợ format đó.

Một dự án có thể định nghĩa:

```text
utf8-raw-v0:  Unicode string -> UTF-8 (không normalize)
utf8-nfc-v1:  Unicode string -> NFC -> UTF-8
```

Đó là **tên policy do ứng dụng đặt**, không phải identifier chuẩn của Unicode. Với dữ liệu bị thiếu metadata, đừng tự đoán rằng mọi bản ghi đều được tạo theo policy mới.

## 6. Không nhầm password normalization với username normalization

Email, username, tên hiển thị và mật khẩu là những **loại dữ liệu có ngữ nghĩa khác nhau**.

| Loại dữ liệu | Thường cần gì? | Không nên áp từ loại khác sang |
| --- | --- | --- |
| Email/username | Quy tắc tra cứu, duy nhất, case/Unicode policy theo sản phẩm và tiêu chuẩn liên quan | Không áp các phép `lower()`, `strip()` email trực tiếp lên password |
| Tên hiển thị | Định dạng UI, tìm kiếm, kiểm soát giả mạo trực quan | Không lấy chính sách hiển thị làm bí mật xác thực |
| Password | Tôn trọng chuỗi bí mật người dùng chọn; NFC nếu policy quy định, UTF-8 nhất quán, KDF mạnh | Không tự trim, casefold, bỏ dấu, xóa ký tự vô hình |
| Recovery code | Dữ liệu ngẫu nhiên theo alphabet/encoding của chính token | Không dùng Unicode normalization password cho token ngẫu nhiên |

Ví dụ:

```text
Password 1: " Secret "
Password 2: "Secret"

NFC(Password 1) != NFC(Password 2)

Password 3: "ABC"
Password 4: "abc"

NFC(Password 3) != NFC(Password 4)
```

Nếu ứng dụng lặng lẽ dùng `.strip().lower()` lên mật khẩu, nhiều chuỗi bí mật khác nhau sẽ được xem là tương đương không theo chủ ý. Điều đó làm giảm số giá trị khác biệt mà kẻ tấn công phải thử trong một số trường hợp và có thể tạo nhầm lẫn khi người dùng dựa vào chữ hoa hoặc khoảng trắng.

## 7. NFKC, case folding và việc vô tình gộp nhiều mật khẩu

NFKC có tác dụng vượt ngoài canonical equivalence: nó có thể thay các ký tự tương thích về biểu diễn thông thường.

```text
Chuỗi A: "ＡBC"  (ký tự A đầu là FULLWIDTH LATIN CAPITAL A)
Chuỗi B: "ABC"   (ký tự A đầu là ASCII A)

NFC(A)  != NFC(B)
NFKC(A) == NFKC(B)

Chuỗi C: "ﬃ"    (ligature U+FB03)
Chuỗi D: "ffi"

NFC(C)  != NFC(D)
NFKC(C) == NFKC(D)
```

Với password, đây là **đánh đổi về không gian bí mật và trải nghiệm**:

- Gộp ký tự tương thích có thể làm một số cách nhập thuận tiện hơn.
- Nhưng cũng khiến hai chuỗi người dùng tưởng là khác nhau trở thành **cùng bí mật đầu vào KDF**.
- Việc đổi từ raw hoặc NFC sang NFKC có thể làm một số mật khẩu lịch sử **không còn xác minh được** nếu không có kế hoạch tương thích.
- Tự ý kết hợp `NFKC` với `casefold()` còn làm gộp thêm khác biệt chữ hoa/chữ thường; đây không phải hành vi mặc định của NFC.

**Khuyến nghị thực hành:** với hệ thống mới chấp nhận Unicode, đánh giá chính sách **NFC** rõ ràng và tránh các biến đổi tương thích/case/whitespace tùy tiện. Nếu có tiêu chuẩn hoặc giao thức cụ thể bắt buộc profile khác, phải tuân theo profile đó **đồng bộ từ đăng ký đến xác minh**, ghi rõ phiên bản và kiểm thử tác động tới người dùng.

## 8. Python: quan sát NFC, NFD, NFKC và byte UTF-8

Ví dụ sau **chỉ dùng thư viện chuẩn Python**. Nó giúp trực tiếp nhìn thấy khác biệt code point và byte, không cần kết nối database hay thư viện hash.

```python
import unicodedata


def inspect(label: str, value: str) -> None:
    codepoints = [f"U+{ord(ch):04X}" for ch in value]
    utf8_hex = value.encode("utf-8").hex(" ")
    print(
        f"{label}: repr={value!r}, codepoints={codepoints}, "
        f"utf8={utf8_hex}, len={len(value)}, bytes={len(value.encode('utf-8'))}"
    )


composed = "\u00e9"        # é
decomposed = "e\u0301"     # e + combining acute accent
inspect("composed", composed)
inspect("decomposed", decomposed)

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
assert unicodedata.normalize("NFD", composed) == decomposed

# Trường hợp tiếng Việt:
vietnamese_composed = "\u1eaf"  # ắ
vietnamese_decomposed = "a\u0306\u0301"
assert vietnamese_composed != vietnamese_decomposed
assert unicodedata.normalize("NFC", vietnamese_composed) == (
    unicodedata.normalize("NFC", vietnamese_decomposed)
)

# Compatibility normalization và case sensitivity:
fullwidth = "\uff21"  # Ａ
ascii_a = "A"
assert unicodedata.normalize("NFC", fullwidth) != ascii_a
assert unicodedata.normalize("NFKC", fullwidth) == ascii_a
assert unicodedata.normalize("NFC", "ABC") != (
    unicodedata.normalize("NFC", "abc")
)

print("NFC canonical equivalence: PASS")
```

Điều rút ra từ chương trình:

1. **Mắt người nhìn gần giống** không chứng minh byte giống nhau.
2. **NFC làm hai chuỗi canonically equivalent thành cùng đầu vào**.
3. **NFKC gộp thêm fullwidth/compatibility characters**, do đó không thể coi là cùng chính sách với NFC.
4. **NFC vẫn phân biệt chữ hoa/chữ thường**.

Đối với Python, `str.encode("utf-8")` với chế độ xử lý lỗi mặc định `strict` sẽ từ chối dữ liệu Unicode không hợp lệ với UTF-8, chẳng hạn surrogate code point lẻ. Trong hệ thống web, cần xác định rõ cách decoder JSON/form dữ liệu đầu vào xử lý encoding và lỗi; không tự thay ký tự lỗi bằng dấu thay thế rồi tiếp tục xác thực.

## 9. Ví dụ Argon2id: chuẩn hóa nhất quán khi đăng ký và login

Một cách triển khai là **bắt buộc lớp ứng dụng áp input policy trước khi gọi password hasher**. API cấp cao của `argon2-cffi` có thể nhận chuỗi `str` và mã hóa chúng thành UTF-8; hãy truyền **chuỗi đã chuẩn hóa** vào cả `hash()` và `verify()`, không tự xử lý một chiều ở hai endpoint khác nhau.

```python
from dataclasses import dataclass
from enum import Enum
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


NFC_POLICY = "utf8-nfc-v1"
LEGACY_RAW_POLICY = "utf8-raw-v0"
LAB_MAX_PASSWORD_BYTES = 4096  # Giới hạn LAB minh họa, không phải chuẩn chung.


class UnsupportedInputPolicy(Exception):
    pass


class InvalidPasswordInput(Exception):
    pass


@dataclass(frozen=True)
class StoredCredential:
    verifier: str
    input_policy: str
    credential_version: int


@dataclass(frozen=True)
class VerificationResult:
    matched: bool
    replacement_verifier: str | None = None
    replacement_policy: str | None = None


hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB, chỉ là cấu hình ví dụ.
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def prepare_password(password: str, *, policy: str) -> str:
    if not isinstance(password, str):
        raise InvalidPasswordInput("invalid input type")

    if policy == NFC_POLICY:
        prepared = unicodedata.normalize("NFC", password)
    elif policy == LEGACY_RAW_POLICY:
        prepared = password
    else:
        raise UnsupportedInputPolicy("unsupported credential policy")

    # Kiểm tra byte thực tế; không strip(), lower() hoặc casefold().
    try:
        byte_length = len(prepared.encode("utf-8", errors="strict"))
    except UnicodeEncodeError as exc:
        raise InvalidPasswordInput("invalid Unicode input") from exc

    if byte_length > LAB_MAX_PASSWORD_BYTES:
        raise InvalidPasswordInput("input exceeds LAB limit")
    return prepared


def create_credential(password: str) -> StoredCredential:
    prepared = prepare_password(password, policy=NFC_POLICY)
    return StoredCredential(
        verifier=hasher.hash(prepared),  # Salt ngẫu nhiên từ thư viện.
        input_policy=NFC_POLICY,
        credential_version=1,
    )


def verify_and_plan_upgrade(
    candidate: str,
    saved: StoredCredential,
) -> VerificationResult:
    # Chính sách đọc từ record đã lưu, không từ request client.
    try:
        prepared = prepare_password(candidate, policy=saved.input_policy)
    except (UnsupportedInputPolicy, InvalidPasswordInput):
        return VerificationResult(matched=False)

    try:
        hasher.verify(saved.verifier, prepared)
    except VerifyMismatchError:
        return VerificationResult(matched=False)
    except (InvalidHashError, VerificationError):
        # Verifier lỗi khác password mismatch; không fallback SHA-256.
        # Hệ thống thật phải ghi mã sự cố kỹ thuật đã khử dữ liệu nhạy cảm.
        return VerificationResult(matched=False)

    # Chỉ khi VERIFY THÀNH CÔNG mới được nâng input policy hoặc cost.
    upgrade_needed = (
        saved.input_policy != NFC_POLICY
        or hasher.check_needs_rehash(saved.verifier)
    )
    if not upgrade_needed:
        return VerificationResult(matched=True)

    normalized = prepare_password(candidate, policy=NFC_POLICY)
    return VerificationResult(
        matched=True,
        replacement_verifier=hasher.hash(normalized),
        replacement_policy=NFC_POLICY,
    )


# Ví dụ:
# saved = credentials_repo.read(user_id)
# result = verify_and_plan_upgrade(password_input, saved)
# if result.matched and result.replacement_verifier is not None:
#     credentials_repo.compare_and_swap_replace(
#         user_id=user_id,
#         expected_version=saved.credential_version,
#         new_verifier=result.replacement_verifier,
#         new_input_policy=result.replacement_policy,
#     )
# Nếu matched: tiếp tục MFA, kiểm soát phiên, risk policy và đăng nhập.
```

### Giới hạn bảo mật và vận hành của mã

- Đây là **mã minh họa**, không phải endpoint đăng nhập hoàn chỉnh. Production còn cần account enumeration protection, rate limiting, giới hạn KDF đồng thời, MFA, session, audit, cost benchmark và xử lý dependency.
- `LAB_MAX_PASSWORD_BYTES` là giới hạn an toàn tài nguyên **chỉ cho ví dụ**; phải đánh giá theo tiêu chuẩn sử dụng và loại password. Không đặt giới hạn thấp khiến passphrase dài hợp lệ bị từ chối; đồng thời bảo vệ request/KDF khỏi dữ liệu quá lớn.
- Ví dụ giả định **tất cả verifier là Argon2id**. Nếu có bcrypt, scrypt hoặc PBKDF2 legacy, hãy dùng **dispatcher được phê duyệt** đọc algorithm identifier/format và tham số thật; không đưa hash bcrypt trực tiếp vào `PasswordHasher.verify()` của Argon2.
- Phải **kiểm tra định dạng/cost** của verifier trước khi gọi KDF theo ngân sách CPU/RAM. Một bản ghi `m`/`t` bất thường không được yêu cầu server cấp phát vô hạn.
- Chuỗi `input_policy` được lấy từ **metadata đáng tin của DB**. Không cho client gửi `input_policy=legacy` để tự buộc máy chủ chuyển sang xử lý tùy ý.
- `VerificationError` có thể bao gồm các lỗi không phải password mismatch. Code demo trả kết quả chung ra ngoài; hệ thống thật cần phân biệt mã lỗi nội bộ và giám sát.
- `compare_and_swap_replace` là API giả định, cần **cập nhật verifier và input_policy trong cùng transaction**, kiểm tra credential version và không ghi đè thay mật khẩu vừa xảy ra.
- **Login rehash không phải thay password**: không thay trạng thái `password_changed_at` hoặc xóa cờ bắt buộc đổi khi chỉ nâng normalization/cost của một mật khẩu đã xác minh.

## 10. Migration từ hệ thống legacy không normalize

Đây là tình huống khó nhất: trong quá khứ hệ thống gọi password hasher trực tiếp trên `password.encode("utf-8")` mà không chuẩn hóa.

Giả sử người dùng từng đặt chuỗi dạng decomposed:

```text
Password lịch sử (raw UTF-8):
    "e\u0301" -> bytes 65 CC 81

Password người dùng nhập lần sau trên thiết bị khác:
    "é"       -> bytes C3 A9

Nếu verify RAW:
    C3 A9 không khớp verifier đã tạo từ 65 CC 81.

Nếu tự chuyển verify sang NFC mà không đổi verifier:
    NFC("e\u0301") -> C3 A9
    Cũng không khớp verifier RAW của 65 CC 81.
```

### Kế hoạch chuyển đổi an toàn

1. **Kiểm kê chính sách thực tế trước đây** bằng dữ liệu phát hành, tài liệu thiết kế và kiểm thử hợp lệ; không kết luận mọi bản ghi cũ đều raw chỉ từ tuổi đời.
2. **Gắn metadata input policy theo nguồn gốc đáng tin** nếu có thể xác định. Nếu không có căn cứ, không tự đổi policy hoặc thử những phép chuẩn hóa tùy ý đến khi password khớp.
3. **Với record legacy**, verify theo đúng cách đã tạo verifier ban đầu, cùng algorithm/cost/salt và encoding.
4. **Sau khi verify đúng**, áp chính sách mới NFC cho **password vừa được xác minh** rồi sinh verifier mới với salt/params hiện hành.
5. **Lưu verifier và input_policy mới nguyên tử** bằng CAS/credential version; tránh login rehash ghi đè một thao tác đổi password đồng thời.
6. **Kiểm thử rollout nhiều node**: node nào nhận login cũng phải đọc được cả input policy cũ và mới trước khi ứng dụng bắt đầu tạo record mới.
7. **Với tài khoản không thể verify** vì không thể tái tạo đúng chuỗi byte, dùng luồng đặt lại mật khẩu đã xác thực chủ sở hữu; không phục hồi bằng cách cho qua xác minh.

```mermaid
flowchart TD
    A[Đọc credential và input_policy] --> B{Policy đã lưu?}
    B -->|utf8-nfc-v1| C[NFC candidate rồi verify]
    B -->|utf8-raw-v0| D[RAW UTF-8 candidate rồi verify]
    B -->|Không biết/không hỗ trợ| E[Fail closed / recovery có kiểm soát]
    C --> F{Khớp?}
    D --> F
    F -->|Không| G[Từ chối chung; kiểm soát thử sai]
    F -->|Có| H{Policy/cost cần nâng cấp?}
    H -->|Có| I[NFC candidate rồi hash mới với salt mới]
    I --> J[CAS: lưu verifier + policy trong một transaction]
    H -->|Không| K[Tiếp tục MFA và quản lý phiên]
    J --> K
```

### Có nên thử cả RAW rồi NFC ở mỗi lần login?

Thử tất cả kiểu normalization nghe như một cách sửa tương thích, nhưng có những nguy cơ:

- Tăng số phép KDF trên mỗi request, kéo theo chi phí CPU/RAM và rủi ro DoS.
- Làm một số chuỗi đầu vào được chấp nhận dù **khác quy tắc khi tạo verifier**, có thể tăng tập bí mật tương đương mà không thông báo.
- Khó lý giải nguyên nhân login thành công và khó version hóa khi thay thư viện.
- Có thể che giấu tình trạng metadata bị hỏng hoặc nhập nhằng giữa nhiều đời triển khai.

**Đường mặc định nên là dispatch theo policy đã biết cho từng verifier.** Nếu một hệ thống legacy thực sự thiếu metadata và buộc phải duy trì tương thích, mọi nhánh fallback phải được thiết kế theo bằng chứng thực tế, giới hạn và phê duyệt bảo mật riêng, có đường rút bỏ và kiểm thử; tuyệt đối không dùng logic “không rõ thì thử mọi thuật toán/chuẩn hóa đến khi khớp” như một cách sửa ngẫu nhiên.

## 11. Bcrypt và giới hạn 72 byte trong thế giới Unicode

Bcrypt truyền thống thường có giới hạn **72 byte đầu vào**. Một số implementation lịch sử cắt dữ liệu dài hơn 72 byte, trong khi những thư viện/phiên bản khác từ chối bằng lỗi; ứng dụng không được giả định mọi bcrypt xử lý giống nhau.

Điểm dễ sai:

```text
24 ký tự emoji đơn giản, mỗi ký tự 4 byte UTF-8:
    24 × 4 = 96 byte > 72 byte

Một mật khẩu có 72 "ký tự" người dùng nhìn thấy
    KHÔNG nhất thiết có 72 byte.
```

NFC đôi khi làm hai biểu diễn canonically equivalent có cùng byte và thay số byte so với dạng decomposed, nhưng **không giải quyết giới hạn 72 byte của bcrypt**. Không được dựa vào NFC để bảo đảm password bất kỳ nằm trong 72 byte.

Nếu hệ thống mới hỗ trợ Unicode/passphrase dài, **Argon2id** thường linh hoạt hơn với bộ nhớ và thời gian cấu hình phù hợp. Nếu hệ thống legacy vẫn dùng bcrypt:

- Biết rõ library/variant và cách xử lý dữ liệu dài từ thời điểm tạo hash.
- Không tự cắt 72 byte một cách âm thầm trong ứng dụng mới.
- Không tự ý prehash bằng SHA-256 rồi đưa vào bcrypt nếu chưa có thiết kế/định dạng và đánh giá tương thích rõ; prehash có thể tạo thêm vấn đề encoding/đầu vào.
- Trong quá trình chuyển đổi, verify bằng chính sách legacy thực tế; sau khi đúng, chuyển sang thuật toán/policy hiện hành với salt mới.

Với scrypt và PBKDF2, cũng cần lưu đủ tham số như `N,r,p` hoặc PRF/iterations/output length. **Normalization không thay thế thuật toán KDF**, và work factor không thể bù cho lỗi tiền xử lý làm các mật khẩu khác nhau bị gộp ngoài ý muốn.

## 12. Normalization và kiểm tra mật khẩu bị lộ (blocklist)

Nếu hệ thống kiểm tra mật khẩu mới có nằm trong danh sách phổ biến/bị lộ hay không, cần xác định **mật khẩu nào được đem đi tra cứu**:

```text
Ứng dụng chọn NFC_POLICY.

Đăng ký/đổi mật khẩu:
    candidate
      -> NFC
      -> kiểm tra blocklist theo policy
      -> hash bằng KDF từ cùng chuỗi NFC

Đăng nhập:
    candidate
      -> đọc input_policy của verifier
      -> xử lý theo policy lịch sử
      -> verify
```

Nếu blocklist kiểm tra **raw input** nhưng KDF xử lý **NFKC** thành một chuỗi khác, có thể vô tình chấp nhận một biểu diễn tương thích được biến thành mật khẩu phổ biến sau khi chuẩn hóa. Ngược lại, với NFC, cần bảo đảm cách kiểm tra blocklist và giá trị được hash **nhất quán**. Chính sách kiểm tra có thể có những biến thể do sản phẩm định nghĩa, nhưng không nên mâu thuẫn với tiền xử lý thực tế.

**Lưu ý riêng tư:** một dịch vụ tra cứu bên ngoài không được nhận plaintext password nếu kiến trúc không cho phép. Những giải pháp như blocklist cục bộ hoặc mô hình range query cần được đánh giá riêng; trong mô hình range query dùng SHA-1 để tra cứu password bị lộ, SHA-1 **không được dùng làm password verifier**.

Không lưu mật khẩu vừa bị từ chối vào log để “kiểm tra sau”. Không đưa mật khẩu hoặc toàn bộ byte/digest tới analytics, APM và công cụ ghi lại phiên sử dụng.

## 13. Password history và xác định mật khẩu “trùng”

Khi người dùng đổi mật khẩu, một sản phẩm có thể muốn cấm dùng lại password cũ. Vì salt ngẫu nhiên khác nhau, **so sánh chuỗi verifier** không cho biết hai mật khẩu có cùng nội dung hay không.

Để kiểm tra:

1. Xác định **input policy của mỗi verifier** hiện tại hoặc lịch sử.
2. Áp chính sách đó lên **password ứng viên**.
3. Gọi `verify(history_verifier, prepared_candidate)` với thuật toán/params đã lưu.
4. Nếu khớp, áp dụng policy tái sử dụng; nếu không, tiếp tục theo giới hạn được cấu hình.

Với nhiều history verifier dùng cả `utf8-raw-v0` và `utf8-nfc-v1`, **không được áp một kiểu chuẩn hóa mới lên tất cả** rồi kết luận password chưa từng sử dụng. Tuy nhiên, mỗi lượt kiểm tra có thể tốn KDF memory-hard: giới hạn số bản ghi history, chi phí tài nguyên, thư viện legacy được hỗ trợ và số verify đồng thời.

Việc cho phép hai biểu diễn canonically equivalent trở thành cùng password theo NFC có thể dẫn tới những thay đổi ở kết quả “đã dùng trước đây” so với hệ thống raw. **Đó là thay đổi chính sách có ý nghĩa**, không phải chỉ sửa một chi tiết hiển thị.

## 14. Confusable, ký tự vô hình và bidi không được NFC giải quyết toàn bộ

Unicode có những lớp ký tự có thể gây nhầm lẫn ở UI:

| Tình huống | Điều có thể xảy ra | Hướng xử lý |
| --- | --- | --- |
| **Confusable / homoglyph** | Hai ký tự ở bảng chữ khác nhau nhìn giống nhau | Không tự chuyển chúng thành cùng password; kiểm tra UI và threat model |
| **Zero-width joiner / non-joiner** | Chuỗi có ký tự khó nhìn thấy, ảnh hưởng grapheme | Không âm thầm strip; cân nhắc cảnh báo hoặc chính sách có giải thích |
| **Bidi control** | Thứ tự hiển thị văn bản có thể khác thứ tự lưu | Kiểm soát hiển thị an toàn, thông báo rõ nếu hạn chế ký tự |
| **Variation selector / emoji sequence** | Một biểu tượng có nhiều cách biểu diễn | Kiểm thử bộ gõ, thiết bị và mật khẩu Unicode; không giả định NFC gộp mọi cách |
| **Whitespace khác nhau** | Space, non-breaking space và các loại khoảng trắng không luôn giống nhau | Không áp trim/replace toàn bộ “whitespace” khi không có policy |
| **Ký tự không hợp lệ ở biên UTF-8** | Decoder có thể báo lỗi hoặc thay bằng U+FFFD | Từ chối encoding sai nhất quán, không tự đổi secret |

NFC **không phải một hàm phát hiện phishing**. Ví dụ, tên tài khoản có thể cần kiểm tra confusable để hạn chế giả mạo, nhưng đó là chính sách cho **identifier/hiển thị**, không nên tự động áp cho mật khẩu theo cách làm giảm các giá trị bí mật khác biệt.

Nếu password manager tạo chuỗi phức tạp hoặc passphrase có nhiều dạng Unicode, hệ thống nên **hỗ trợ input đúng và nhất quán** thay vì đưa ra thông báo mơ hồ kiểu “mật khẩu sai ký tự lạ”. Các yêu cầu về accessibility và IME của người dùng đa ngôn ngữ cần được kiểm thử thực tế.

## 15. Đăng ký, login, đổi và khôi phục phải chung một hợp đồng

Một lỗi thường gặp là mỗi endpoint tự xử lý đầu vào khác nhau:

| Endpoint | Sai lầm | Hành vi đúng |
| --- | --- | --- |
| **Register** | Frontend gọi `NFC`, backend hash raw mà không có policy | Backend áp chính sách authoritative và lưu metadata |
| **Login** | Backend `strip()` rồi NFC trong khi register chỉ NFC | Dùng đúng policy gắn với verifier đã tạo |
| **Password change** | Chỉ kiểm tra blocklist trên raw, nhưng hash trên normalized | Kiểm tra theo policy nhất quán; verifier mới có policy mới |
| **Password reset** | Dùng module validation khác không normalize | Cùng quy tắc tạo password mới như register |
| **Admin-assisted recovery** | Nhân viên đặt “temporary password” bị trim/casefold | Dùng luồng đặt mật khẩu an toàn, không gửi plaintext qua kênh hỗ trợ |
| **Mobile SDK** | Áp normalization khác backend hoặc thay ký tự khi copy/paste | Backend là nguồn sự thật, client tránh biến đổi âm thầm |
| **Legacy login** | Mặc định NFC cho hash raw cũ | Dispatcher theo `input_policy` lịch sử, migration sau verify |

**Nơi chuẩn hóa có thẩm quyền nên nằm trong server-side authentication component**, hoặc một lớp thư viện chung được mọi luồng tạo/xác minh credential sử dụng. Client có thể hiển thị gợi ý nhập liệu, nhưng **không nên là thành phần duy nhất quyết định normalization**: client có thể bị sửa, bị lỗi hoặc không cùng phiên bản.

```mermaid
flowchart LR
    A[Web signup] --> P[Server password input policy]
    B[Mobile signup] --> P
    C[Password change] --> P
    D[Password reset] --> P
    P --> E[NFC + UTF-8 + approved KDF]
    E --> F[(Credential DB: verifier + policy)]
    G[Web/Mobile login] --> H[Read per-record input policy]
    H --> I[Apply stored policy + verify]
    F --> H
    I --> J[Optional CAS rehash to current policy]
```

## 16. Unicode version và tính tương thích qua thời gian

Unicode normalization có cơ chế ổn định chuẩn tắc để hạn chế việc chuỗi đã được chuẩn hóa thay đổi ý nghĩa khi chuẩn Unicode được mở rộng. Dù vậy, ứng dụng thực tế vẫn nên theo dõi:

- Phiên bản Unicode database mà runtime sử dụng; trong Python có `unicodedata.unidata_version`.
- Sự khác biệt giữa các thư viện/OS nếu có thành phần không dùng cùng triển khai chuẩn.
- **Ký tự mới hoặc trước đây chưa được hỗ trợ**, cùng các trường hợp decoder/encoder không giống nhau.
- Tên/version của **application input policy**, vốn còn bao gồm giới hạn byte, thứ tự transform và xử lý Unicode không hợp lệ; đây là metadata quan trọng ngoài phiên bản Unicode.
- Các bài test canonical equivalence và compatibility cụ thể qua từng lần nâng cấp thư viện.

Không nên coi việc nâng phiên bản Python là lý do tự động **rehash toàn bộ verifier** hoặc tuyên bố mọi password bị thay. Khi có thay đổi thật về policy đầu vào, phải thiết kế versioning/migration có bằng chứng; nếu không, giữ tính tương thích.

Một chuỗi **đã NFC** khi normalize thêm lần nữa vẫn là chuỗi đó. Nhưng quy tắc `trim → NFKC → casefold` hoàn toàn khác `NFC`, và nếu ứng dụng thay đổi chuỗi các bước thì không thể che giấu nó dưới cùng một tên `input_policy=NFC`.

## 17. An toàn tài nguyên, giới hạn độ dài và thông báo lỗi

Unicode normalization và KDF đều có chi phí. Một attacker có thể gửi payload cực lớn hoặc nhiều combining marks để ép server xử lý/giữ nhiều dữ liệu, sau đó chạy password hashing đắt tài nguyên.

Biện pháp:

1. **Giới hạn kích thước HTTP request** và decode an toàn trước khi tạo chuỗi lớn.
2. **Giới hạn byte ở tầng ứng dụng** theo chính sách cho phép passphrase đủ dài; kiểm tra sự khác biệt code point/UTF-8 byte, không dựa riêng vào `len()`.
3. **Đặt giới hạn trước phép KDF** cho cả signup, login, reset, đổi password và dummy verification.
4. **Rate limit và KDF concurrency** theo nguồn/tài khoản/tenant và ngân sách toàn máy chủ; Argon2id/scrypt có thể tiêu RAM đáng kể, bcrypt/PBKDF2 có thể gây CPU exhaustion.
5. **Không normalize nhiều lần vô ích** ở các middleware; tập trung vào một pipeline authoritative, có unit test và profiling.
6. **Không log plaintext hoặc normalized password**, kể cả ở nhánh lỗi. Tránh ghi `repr(password)` hoặc mảng code point của password người dùng thật vào telemetry.
7. **Phản hồi lỗi đủ chung khi verify thất bại** để không làm lộ tài khoản tồn tại, loại normalization hoặc thuật toán. Phân biệt nguyên nhân nội bộ (malformed verifier, unsupported policy, dependency error) để giám sát.

Chính sách **cấm ký tự kết hợp vì sợ DoS** có thể gây ảnh hưởng không công bằng tới nhiều ngôn ngữ. Cần đánh giá bằng phép đo và giới hạn tài nguyên trước khi quyết định chặn toàn bộ một lớp ký tự.

## 18. Bộ kiểm thử normalization

Một bộ test cần kiểm tra cả tính đúng đắn, khả năng tương thích và phòng vệ. Dùng **test vectors tổng hợp**, không đưa mật khẩu thật vào test report.

| Test | Input | Kỳ vọng |
| --- | --- | --- |
| Canonical equivalence | `"\u00e9"` và `"e\u0301"` | Sau NFC có cùng code point/byte |
| Tiếng Việt ghép dấu | `"\u1eaf"` và `"a\u0306\u0301"` | Sau NFC tương đương |
| NFKC compatibility | `"Ａ"` và `"A"` | NFC còn khác, NFKC bằng nhau |
| Ligature | `"ﬃ"` và `"ffi"` | Không được gộp bởi NFC |
| Case sensitivity | `"ABC"` và `"abc"` | NFC không làm bằng nhau |
| Khoảng trắng | `" Secret "` và `"Secret"` | NFC không trim |
| Idempotence | `NFC(NFC(x))` | Bằng `NFC(x)` |
| UTF-8 strict | Chuỗi chứa surrogate lẻ | Không thay âm thầm bằng replacement char |
| RAW legacy | Verifier raw từ `"e\u0301"` | Verify raw đúng, NFC trực tiếp với hash cũ không được tự coi là đúng |
| Migration sau match | Legacy raw verify thành công | Hash NFC mới, cập nhật verifier + policy bằng CAS |
| Login mismatch | Raw legacy hash từ decomposed, candidate composed | Không tự thử fallback vô hạn |
| Không đổi password khi rehash | Cùng bí mật đã verify | Không thay `password_changed_at`/cờ forced change |
| Bcrypt 72-byte | Nhiều emoji hoặc ký tự nhiều byte | Không tự cắt âm thầm, tuân hành vi thư viện |
| Blocklist sau normalization | Input canonically equivalent với giá trị bị chặn | Kết quả kiểm tra phù hợp chính sách |
| Unknown input policy | `utf8-mystery-v99` | Fail closed, không hash nhanh mặc định |
| Concurrent password change | Login rehash đồng thời change | CAS không ghi đè credential mới |
| Unicode version rollout | Hai node dùng thư viện khác | Có kiểm thử vectors; thống nhất policy và khả năng đọc |
| Long combining sequence | Payload vượt giới hạn đã thiết kế | Từ chối trước KDF, không OOM |

### Unit test Python cho các dạng chuẩn

```python
import unicodedata


def normalized_utf8(value: str) -> bytes:
    return unicodedata.normalize("NFC", value).encode("utf-8")


def test_canonical_equivalence():
    assert normalized_utf8("\u00e9") == normalized_utf8("e\u0301")
    assert normalized_utf8("\u1eaf") == normalized_utf8("a\u0306\u0301")


def test_nfc_does_not_casefold_or_trim():
    assert normalized_utf8("ABC") != normalized_utf8("abc")
    assert normalized_utf8(" Secret ") != normalized_utf8("Secret")


def test_compatibility_is_not_canonical():
    assert normalized_utf8("\uff21") != normalized_utf8("A")
    assert unicodedata.normalize("NFKC", "\uff21") == "A"


def test_idempotence():
    sample = "a\u0306\u0301"
    once = unicodedata.normalize("NFC", sample)
    twice = unicodedata.normalize("NFC", once)
    assert once == twice
```

Những unit test này kiểm tra **biến đổi Unicode**, không đủ để chứng minh một hệ thống xác thực an toàn. Cần thêm integration test với password KDF, DB transaction, migration, rate limiter, MFA và xử lý trường hợp verifier lỗi.

## 19. Tình huống áp dụng

### Tình huống A — Tiếng Việt nhập từ hai bộ gõ

Người dùng tạo mật khẩu có dấu ở một thiết bị, thiết bị khác gửi biểu diễn decomposed của cùng chuỗi.

**Phân tích:** nếu hệ thống mới dùng NFC nhất quán trước Argon2id, hai dạng canonically equivalent dẫn tới cùng đầu vào KDF. Nếu verifier legacy dùng raw UTF-8, phải verify theo policy cũ trước khi rehash; không tự sửa hash trong DB.

### Tình huống B — Chỉ normalize lúc đăng ký

Code đăng ký gọi `unicodedata.normalize("NFC", password)`, nhưng code login truyền chuỗi thô cho bcrypt.

**Phân tích:** đây là lỗi bất đối xứng. Đưa normalization vào một lớp password input policy chung và lưu metadata, áp cùng chính sách lúc tạo và verify.

### Tình huống C — Backend chuyển mọi password thành chữ thường

Để “giúp người dùng đỡ gõ sai”, hệ thống chạy `password.lower().strip()`.

**Phân tích:** đây là chuyển đổi khác NFC, làm gộp nhiều bí mật và có thể làm khó tương thích. Không áp quy tắc chuẩn hóa username cho password; chỉ thay theo chính sách đã được phân tích, công bố và migration đầy đủ.

### Tình huống D — NFKC làm password toàn chiều rộng trùng ASCII

Một người dùng xem `ＡBC` và `ABC` như hai mật khẩu khác nhau, nhưng hệ thống dùng NFKC.

**Phân tích:** NFKC gộp hai giá trị. Chọn NFC nếu phù hợp yêu cầu, tránh tự ý làm mất khác biệt compatibility; nếu đã triển khai NFKC lịch sử, phải version hóa/migration thay vì âm thầm đổi.

### Tình huống E — Bcrypt và mật khẩu dài nhiều emoji

Frontend đếm 30 ký tự, backend bcrypt legacy chỉ xử lý tối đa 72 byte hoặc từ chối tùy phiên bản.

**Phân tích:** đếm Unicode code point/grapheme không bằng byte UTF-8. Kiểm tra hành vi thư viện, không cắt âm thầm; cân nhắc Argon2id cho policy mới và migration legacy đúng cách.

### Tình huống F — Password manager sao chép một ký tự vô hình

Người dùng nhập một chuỗi có ký tự vô hình, UI hiện giống chuỗi không có ký tự đó.

**Phân tích:** NFC không mặc định xóa ký tự vô hình; không tự `strip()`, thay bằng cách hỗ trợ xác minh input hoặc thông báo/kiểm tra theo policy. Tuyệt đối không in nguyên mật khẩu ra log để debug.

### Tình huống G — Hai đời mobile app dùng chính sách khác nhau

App cũ truyền raw Unicode, app mới tự NFKC, backend lại dùng NFC; login lúc được lúc không.

**Phân tích:** backend phải là nơi quyết định authoritative normalization; client không biến đổi password âm thầm. Triển khai kiểm thử dữ liệu với các bộ gõ, ứng dụng và Unicode versions.

### Tình huống H — Hash upgrade ghi đè password đã đổi

Login đọc verifier raw legacy rồi bắt đầu rehash NFC. Trong lúc đó người dùng đổi mật khẩu trên thiết bị khác.

**Phân tích:** cập nhật `verifier` và `input_policy` bằng CAS/version. Rehash cũ bị thất bại phải **không** ghi đè mật khẩu mới.

### Tình huống I — Không biết một hash cũ đã được normalize chưa

Hệ thống nhập một tập verifier từ nền tảng khác nhưng không biết nó dùng RAW, NFC hay NFKC.

**Phân tích:** cần tìm dữ liệu chuyển đổi/truy vết đáng tin và kiểm thử tương thích; không tự thử mọi normalization/KDF với request người dùng để đoán. Nếu không thể chứng minh và xác minh an toàn, áp quy trình reset có xác thực.

### Tình huống J — Blocklist và password hasher bất đồng

Blocklist chạy trên raw password, password hasher dùng NFKC rồi hai mật khẩu tương thích bị gộp thành một giá trị phổ biến đã lộ.

**Phân tích:** kiểm tra blocklist theo policy đầu vào thực tế được hash. Không dùng normalization tùy ý như một phép thay thế kiểm tra mật khẩu bị lộ.

## 20. Lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nhìn giống nhau thì coi byte như nhau | Login khác thiết bị không khớp | Hiểu code point/UTF-8, NFC khi policy chọn |
| Dùng `SHA-256(password)` nhanh để giải quyết Unicode | Vẫn dễ dò đoán offline | Unicode normalization **và** KDF chuyên dụng là hai lớp riêng |
| Chỉ normalize ở register | Login không khớp cho chuỗi decomposed | Dùng chung input policy mọi đường |
| Đổi raw → NFC ngay cho toàn DB không rehash | Verifier lịch sử không còn đúng với input mới | Verify legacy, rehash sau thành công |
| Không lưu input policy/version | Khó biết hash tạo từ dạng nào | Metadata theo credential và rollout có kiểm soát |
| Tự động `lower()/strip()/casefold()` | Gộp bí mật ngoài ý muốn | Không biến đổi ngoài policy được phê duyệt |
| Dùng NFKC không đánh giá compatibility | Thêm các chuỗi tương đương có thể không mong muốn | Phân biệt canonical và compatibility; ưu tiên phân tích NFC |
| Coi confusable là canonical equivalence | Sai về phạm vi Unicode NFC | Chỉ NFC cho canonical equivalence; UI/security policy riêng |
| Đếm `len(password)` rồi kết luận dưới 72 byte bcrypt | UTF-8 có ký tự nhiều byte | Kiểm tra byte và library-specific behavior |
| Mặc định hash mới khi login, rồi so chuỗi | Salt mới khiến hai verifier khác nhau | Dùng `verify()` đọc salt đã lưu |
| Tự sửa cost/algorithm/normalization tag của hash cũ | Làm mất khả năng verify | Tạo verifier mới từ password đã xác minh |
| Fallback nhiều normalization không giới hạn | Thêm work factor, login confusion/DoS | Dispatch theo policy; migration có phê duyệt |
| Log `repr(password)` để debug Unicode | Lộ plaintext và byte nhạy cảm | Dùng test vectors tổng hợp, log mã lỗi tối thiểu |
| Client tự quyết định normalization | Các thiết bị/phiên bản khác nhau | Server authoritative, kiểm thử đa nền tảng |
| Rehash login ghi đè lần đổi password mới | Khóa người dùng hoặc khôi phục password cũ | CAS theo credential version |

## 21. Bảng kiểm trước khi triển khai

| Câu hỏi | Dấu hiệu hoàn tất |
| --- | --- |
| Có định nghĩa input normalization policy rõ ràng không? | Ví dụ `utf8-nfc-v1`, mô tả thứ tự chuyển đổi |
| Có hiểu canonical equivalence và compatibility không? | Không nhầm NFC với NFKC/strip/casefold |
| Có áp policy tại server cho cả register/login/change/reset không? | Mọi đường credential dùng chung implementation |
| Có dùng UTF-8/decoder với chế độ lỗi được xác định không? | Không âm thầm thay byte/ký tự khi có dữ liệu lỗi |
| Có lưu input_policy cùng verifier không? | Có thể tái tạo đúng phép tạo hash của từng record |
| Có phân biệt normalization với algorithm/version/cost không? | Metadata tách biệt và có hợp đồng định dạng |
| Có bảo vệ dữ liệu cũ khi thay policy không? | Verify legacy trước, rehash mới bằng CAS |
| Có cách xử lý policy unknown/legacy không hỗ trợ không? | Fail closed, phục hồi có xác thực, không tự đoán |
| Có tránh trim/lower/casefold password không? | Không biến đổi ngoài mục đích và policy |
| Có kiểm tra byte length khác code point length không? | Hỗ trợ Unicode/passphrase dài, không cắt bcrypt âm thầm |
| Có kiểm tra blocklist theo đầu vào đúng policy không? | Không đưa mật khẩu phổ biến vào KDF sau biến đổi khác |
| Có thử Unicode tiếng Việt, combining marks, emoji và confusable không? | Unit/integration test vectors rõ ràng |
| Có kiểm thử đa thiết bị và runtime/Unicode version không? | Đọc/verify được trên mọi node, không lỗi font/bộ gõ |
| Có chống OOM/CPU DoS từ input cực lớn và KDF không? | Payload limit, KDF concurrency, rate limit |
| Có tránh log password/normalized value không? | Không lộ plaintext, verifier hoặc input bytes |
| Có xử lý hash upgrade cạnh tranh với password change không? | CAS không ghi đè credential mới |
| Có tài liệu cho người dùng và support về Unicode không? | Giải thích trung thực, không yêu cầu họ gửi password để debug |

## 22. Ghi nhớ

- **Mật khẩu là dữ liệu Unicode trước khi thành byte đầu vào KDF.** Hai chuỗi nhìn giống nhau có thể khác code point và UTF-8, đặc biệt với dấu tiếng Việt.
- **NFC gộp các biểu diễn canonically equivalent**, như ký tự ghép sẵn và chữ cái kèm combining accent. **NFKC gộp thêm compatibility characters**, không phải thay thế NFC mặc định.
- **Không đánh đồng normalization với lowercase, casefold, trim hay lọc confusable**. Những phép biến đổi này có thể làm các mật khẩu người dùng nghĩ là khác nhau trở thành cùng bí mật.
- **Áp cùng input policy ở đăng ký, đăng nhập, đổi và reset password**, do server kiểm soát và lưu metadata/version cùng password verifier.
- **Không đổi normalization của hash lịch sử bằng sửa metadata.** Verify theo policy cũ, rồi rehash từ mật khẩu đã xác minh đúng thành policy mới với salt mới và cập nhật CAS.
- **Unicode normalization không thay password hashing**. Vẫn cần Argon2id/scrypt/bcrypt/PBKDF2 cấu hình phù hợp, salt ngẫu nhiên, work factor và MFA/rate limiting.
- **Độ dài ký tự không bằng số byte**; lưu ý bcrypt 72-byte behavior, ký tự nhiều byte, giới hạn tài nguyên và thông điệp lỗi không lộ mật khẩu.

### Tài liệu tham khảo

- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): định nghĩa NFC, NFD, NFKC, NFKD và tính ổn định của normalization.
- [Unicode Standard Annex #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme cluster và ranh giới ký tự theo cách người dùng cảm nhận.
- [Unicode Technical Standard #39 — Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/): security considerations về confusable và ký tự Unicode có thể bị lợi dụng.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): chính sách password Unicode, NFC, bảo vệ verifier và xác thực.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id/scrypt/bcrypt/PBKDF2, salt, work factor và rehash.
- [Python — unicodedata](https://docs.python.org/3/library/unicodedata.html): API `normalize()` và phiên bản Unicode database trong Python.
- [Python — str.encode](https://docs.python.org/3/library/stdtypes.html#str.encode): quy tắc chuyển chuỗi thành byte và error handling.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash()`, `verify()` và `check_needs_rehash()`.
