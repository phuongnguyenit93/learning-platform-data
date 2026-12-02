# Canonical equivalence trong Unicode và tác động đến password hashing

> **Chương:** Unicode và chuẩn hóa
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Hiểu khái niệm **canonical equivalence** của Unicode, phân biệt cách viết *precomposed* và *decomposed* với chuỗi byte UTF-8 thực tế; biết khi nào NFC/NFD làm hai chuỗi tương đương có cùng đầu vào password hashing, tại sao không được tự ý thay đổi quy tắc xử lý mật khẩu đã lưu, và cách triển khai/kiểm thử chính sách Unicode nhất quán trong đăng ký, đăng nhập, đổi và reset mật khẩu.

## 1. Canonical equivalence là gì?

Trong Unicode, một ký tự người đọc thấy trên màn hình không nhất thiết chỉ có **một cách biểu diễn bằng dãy mã Unicode** (*code points*). Một số văn bản có nhiều cách biểu diễn nhưng được chuẩn Unicode xác định là **tương đương chuẩn tắc** (*canonically equivalent*).

Ví dụ chữ **é** có thể được biểu diễn bằng:

- **Dạng ghép sẵn (precomposed):** một code point **U+00E9**, ký tự LATIN SMALL LETTER E WITH ACUTE.
- **Dạng tách (decomposed):** hai code point liên tiếp **U+0065** (chữ e) và **U+0301** (COMBINING ACUTE ACCENT).

Hai cách này trông như cùng một chữ **é** trong nhiều phông chữ và đều thuộc cùng lớp **canonical equivalence**, nhưng khi mã hóa UTF-8 chúng trở thành **dãy byte khác nhau**.

~~~text
Dạng ghép sẵn:   U+00E9                  -> UTF-8: C3 A9
Dạng tách:       U+0065 U+0301           -> UTF-8: 65 CC 81

Hiển thị thường thấy: é                     é
Chuỗi code point:  [U+00E9]              [U+0065, U+0301]
Số byte UTF-8:    2                      3
~~~

Trong ngữ cảnh **password hashing**, điều này rất quan trọng: thuật toán Argon2id, bcrypt, scrypt hay PBKDF2 về bản chất nhận **một dãy byte đầu vào**. Nếu ứng dụng không có chính sách chuẩn hóa Unicode, hai chuỗi nhìn giống nhau có thể tạo những password hash khác nhau — và một mật khẩu gõ bằng thiết bị khác có thể bị từ chối.

**Canonical equivalence không có nghĩa mọi chuỗi giống nhau về hình thức đều tương đương.** Nó là quan hệ được định nghĩa theo dữ liệu chuẩn hóa Unicode, chứ không phải do font, cảm nhận thị giác hoặc ngôn ngữ tự quyết định.

## 2. Phân biệt ký tự hiển thị, code point và byte

Ba lớp thường bị đánh đồng:

| Khái niệm | Ý nghĩa | Ví dụ với é |
| --- | --- | --- |
| **Grapheme cluster** | Đơn vị văn bản mà người dùng thường xem như một ký tự hiển thị. | Cả hai dạng thường là **một** cụm ký tự hiển thị. |
| **Unicode code point** | Giá trị U+.... biểu diễn một phần tử Unicode. | Dạng ghép sẵn có **1** code point; dạng tách có **2**. |
| **Byte UTF-8** | Dữ liệu cụ thể truyền đến thư viện mật mã sau bước encoding. | **C3 A9** hoặc **65 CC 81**. |

Hàm kiểm tra độ dài của ứng dụng có thể dùng **byte, code point hoặc grapheme cluster**, dẫn tới các số đo khác nhau. Trong Python, hàm len() trên chuỗi đếm code point (chính xác hơn: các phần tử chuỗi tương ứng code point); len() trên bytes đếm byte. Trong JavaScript, thuộc tính string.length đếm **UTF-16 code units**, vì vậy còn có khác biệt với một số ký tự ngoài BMP.

### Kiểm chứng bằng Python

~~~python
import unicodedata

precomposed = "\u00e9"  # U+00E9: é
decomposed = "e\u0301"  # U+0065 U+0301: e + dấu sắc kết hợp

assert precomposed != decomposed  # So sánh code point chưa chuẩn hóa.
assert len(precomposed) == 1
assert len(decomposed) == 2

print(precomposed.encode("utf-8").hex())  # c3a9
print(decomposed.encode("utf-8").hex())   # 65cc81

print(unicodedata.normalize("NFC", precomposed))
print(unicodedata.normalize("NFC", decomposed))
assert unicodedata.normalize("NFC", precomposed) == \
       unicodedata.normalize("NFC", decomposed)
~~~

**Lưu ý:** Kết quả assert thứ nhất ở trên nói rằng **hai chuỗi code point khác nhau**, không phải chúng là hai chữ khác nhau về mặt ngôn ngữ. Sau khi áp cùng dạng chuẩn hóa, ứng dụng có thể biến chúng về cùng biểu diễn.

### Ví dụ liên quan tiếng Việt

Với chữ **ấ**, có thể biểu diễn qua ký tự ghép sẵn hoặc qua chữ cái a và dấu kết hợp:

~~~text
U+1EA5                      LATIN SMALL LETTER A WITH CIRCUMFLEX AND ACUTE
U+0061 U+0302 U+0301        a + COMBINING CIRCUMFLEX + COMBINING ACUTE

Một cách thường thấy: ấ
~~~

Dạng tách không nhất thiết giữ nguyên thứ tự hoặc số lượng code point sau chuẩn hóa; Unicode có các quy tắc phân rã, **sắp xếp lại combining marks theo canonical combining class**, rồi ghép lại khi phù hợp. Vì vậy **không nên tự viết một bảng thay thế thủ công** chỉ cho vài chữ có dấu tiếng Việt. Dùng hàm normalize của thư viện Unicode chuẩn.

## 3. NFC và NFD bảo toàn canonical equivalence như thế nào?

Unicode Standard Annex #15 định nghĩa các dạng chuẩn hóa phổ biến:

| Dạng | Tên | Cách xử lý | Ý nghĩa đối với chuỗi tương đương |
| --- | --- | --- | --- |
| **NFD** | Normalization Form D | Canonical decomposition và sắp xếp dấu kết hợp. | Hai chuỗi canonically equivalent trở thành cùng dạng phân rã. |
| **NFC** | Normalization Form C | Canonical decomposition, sắp xếp và canonical composition. | Hai chuỗi canonically equivalent trở thành cùng dạng chuẩn hóa kết hợp. |
| **NFKD** | Normalization Form KD | **Compatibility decomposition** và canonical ordering. | Có thể gộp thêm những chuỗi *không* tương đương chuẩn tắc. |
| **NFKC** | Normalization Form KC | Compatibility decomposition rồi composition. | Có thể gộp thêm các biểu diễn tương đương tương thích. |

**NFC/NFD** dựa trên *canonical equivalence*; **NFKC/NFKD** còn dùng *compatibility equivalence*, nên có thể làm nhiều chuỗi vốn có khác biệt về biểu diễn trở nên giống nhau.

~~~python
import unicodedata

a = "\u00e9"
b = "e\u0301"

assert unicodedata.normalize("NFC", a) == "\u00e9"
assert unicodedata.normalize("NFC", b) == "\u00e9"

assert unicodedata.normalize("NFD", a) == "e\u0301"
assert unicodedata.normalize("NFD", b) == "e\u0301"

assert unicodedata.normalize("NFC", a) == \
       unicodedata.normalize("NFC", b)
assert unicodedata.normalize("NFD", a) == \
       unicodedata.normalize("NFD", b)
~~~

### Vì sao không tự thay NFC bằng NFKC?

Ví dụ ký tự **ﬁ** (U+FB01, LATIN SMALL LIGATURE FI) và chuỗi hai ký tự **fi**:

~~~python
import unicodedata

ligature = "\uFB01"  # ﬁ
ordinary = "fi"

assert unicodedata.normalize("NFC", ligature) != \
       unicodedata.normalize("NFC", ordinary)

assert unicodedata.normalize("NFKC", ligature) == \
       unicodedata.normalize("NFKC", ordinary)
~~~

NFKC có thể phù hợp trong **một profile chuẩn hóa mật khẩu đã được lựa chọn và đặc tả rõ**, nhưng điều đó **không đồng nghĩa** ứng dụng nào cũng được tự ý chuyển NFC thành NFKC. Chọn dạng chuẩn hóa là **quyết định về ngữ nghĩa mật khẩu**: thay đổi nó có thể làm mật khẩu hiện tại ngừng hoạt động hoặc làm hai mật khẩu trước đây khác nhau nay được chấp nhận như nhau.

Ngoài ra, **case folding**, trim, lowercase, loại khoảng trắng, dịch bàn phím và thay thế ký tự nhìn giống nhau **không phải thành phần mặc định của NFC/NFD**. Đừng gộp chúng với normalization như một phép xử lý vô hại.

## 4. Hai chuỗi tương đương nhưng hash không giống nhau khi chưa chuẩn hóa

Một thuật toán password hashing xử lý **byte**, không dựa vào cách chữ hiển thị trên màn hình. Nếu hai chuỗi canonically equivalent được mã hóa khác nhau, đầu vào KDF khác nhau.

~~~text
Password A: "\u00e9"      -> UTF-8 C3 A9
Password B: "e\u0301"     -> UTF-8 65 CC 81

Nếu KHÔNG chuẩn hóa:
    KDF(A, salt, parameters) dùng byte C3 A9
    KDF(B, salt, parameters) dùng byte 65 CC 81
    => verifier thông thường không xem chúng là cùng mật khẩu.

Nếu chuẩn hóa cả hai bằng NFC:
    NFC(A) -> UTF-8 C3 A9
    NFC(B) -> UTF-8 C3 A9
    => đầu vào byte của KDF giống nhau.
~~~

Ví dụ dùng SHA-256 **chỉ để kiểm chứng sự khác biệt của byte**, không phải hướng dẫn lưu mật khẩu bằng SHA-256:

~~~python
import hashlib
import unicodedata

a = "\u00e9"
b = "e\u0301"

assert a.encode("utf-8") != b.encode("utf-8")
assert hashlib.sha256(a.encode("utf-8")).digest() != \
       hashlib.sha256(b.encode("utf-8")).digest()

nfc_a = unicodedata.normalize("NFC", a).encode("utf-8")
nfc_b = unicodedata.normalize("NFC", b).encode("utf-8")
assert nfc_a == nfc_b
~~~

**Không được suy rằng đây là một “collision” của hash.** Hai chuỗi tạo cùng dãy byte **sau khi được chuẩn hóa** thì việc chúng cho cùng kết quả dưới cùng salt/cost là hành vi **được thiết kế**, không phải va chạm mật mã. Ngược lại, **hai chuỗi khác byte có thể trông rất giống nhau** nhưng password verifier sẽ coi khác trừ khi ứng dụng quy định một cách xử lý chung.

**Với Argon2id có salt ngẫu nhiên**, hai lần gọi hash() trên cùng mật khẩu sau NFC thường vẫn trả về **hai chuỗi PHC khác nhau** do salt khác. Muốn xác minh mật khẩu, phải gọi **verify(stored_hash, candidate)** trên byte đã được chuẩn hóa theo đúng quy tắc, **không** tự tạo hash mới và so chuỗi với stored_hash.

## 5. Chọn một chính sách xử lý Unicode cho mật khẩu

Có hai cách tiếp cận thiết kế rõ ràng:

- **Bảo toàn chính xác đầu vào (raw UTF-8):** cùng một dãy code point mới là cùng mật khẩu; canonical equivalence **không được xử lý** trong ứng dụng. Ưu điểm là không biến đổi bí mật; nhược điểm là người dùng có thể bị từ chối sau khi nhập một cách biểu diễn tương đương trên thiết bị khác.
- **Áp dụng một Unicode normalization profile xác định:** ví dụ **NFC rồi UTF-8** ở **mọi điểm tạo và xác minh** mật khẩu. Ưu điểm là các biểu diễn canonically equivalent được coi như cùng một mật khẩu; nhược điểm là thay đổi không gian đầu vào và phải quản lý phiên bản quy tắc.

Một số tiêu chuẩn hoặc profile giao thức dùng **NFC**, trong khi những hướng dẫn xác thực khác có thể đề xuất dạng tương thích như **NFKC/NFKD** tùy bối cảnh và phiên bản yêu cầu. Vì vậy **không có quy tắc “mọi ứng dụng luôn phải dùng NFC”** mà không cần xem xét tiêu chuẩn áp dụng. Bài này chọn **NFC** để minh họa canonical equivalence và nhấn mạnh yêu cầu **nhất quán**; triển khai thực phải quyết định profile theo giao thức, trải nghiệm người dùng, thư viện và nghĩa vụ tuân thủ của hệ thống.

Một chính sách có thể được mô tả tường minh:

~~~text
password_input_profile = "utf8_nfc_v1"
input_encoding          = "UTF-8 strict"
normalization_form      = "NFC"
case_conversion         = "none"
whitespace_trimming     = "none"
compatibility_folding   = "none"
create_hash_algorithm   = "argon2id"
create_hash_salt        = "random per hash"
~~~

**Giới hạn phạm vi:** NFC chỉ xử lý canonical equivalence. Nó **không** phát hiện mật khẩu bị lộ, không đoán độ mạnh, không ngăn password reuse, không xác minh danh tính, không thay MFA và không bảo vệ khi session bị đánh cắp.

### Điều gì xảy ra nếu không chọn policy rõ ràng?

Sự cố điển hình:

1. Ứng dụng đăng ký dùng chuỗi thô rồi chuyển UTF-8 trước Argon2id.
2. Form đăng nhập trên một thiết bị khác tự chuẩn hóa NFC trước khi gửi.
3. Dù người dùng nhìn thấy cùng một chữ, dãy byte nhập vào verifier khác bản gốc.
4. Mật khẩu hợp lệ bị từ chối; người dùng nghĩ tài khoản bị khóa hoặc bị tấn công.

Nếu frontend và backend đều có xử lý riêng, **backend phải là nơi quyết định quy tắc xác minh**; client không được khai profile tùy ý để ép backend thử đường yếu hơn. Tránh chuẩn hóa không được tài liệu hóa ở một web component hoặc framework rồi kỳ vọng hệ thống đã an toàn.

## 6. Thứ tự chuẩn hóa, validation, hashing và lưu trữ

Một thiết kế NFC cho password hashing nên xác định rõ luồng ở **đăng ký/đổi mật khẩu** và **đăng nhập**.

~~~mermaid
flowchart TD
    A["Mật khẩu Unicode người dùng nhập qua TLS"] --> B["Giới hạn kích thước request/raw input"]
    B --> C["Giải mã Unicode hợp lệ, từ chối input hỏng"]
    C --> D["Áp profile đã xác định: NFC"]
    D --> E["Mã hóa UTF-8 nhất quán"]
    E --> F{"Ngữ cảnh là gì?"}
    F -- "Tạo/đổi/reset mật khẩu" --> G["Kiểm tra chính sách mật khẩu trên giá trị đã chuẩn bị"]
    G --> H["Argon2id hash, salt ngẫu nhiên mới và cost hiện hành"]
    H --> I["Lưu PHC + password_input_profile trong DB"]
    F -- "Đăng nhập" --> J["Lấy scheme + input_profile đã lưu"]
    J --> K["Chuẩn bị input theo đúng profile của bản ghi"]
    K --> L["Verify bằng KDF + salt/cost đã lưu"]
    L --> M{"Khớp?"}
    M -- "Không" --> N["Lỗi chung, rate limit"]
    M -- "Có" --> O["MFA, policy phiên, có thể rehash/migrate an toàn"]
~~~

**Lưu ý về sơ đồ:** Với nhiều profile cũ, nhánh đăng nhập phải **tra metadata đã lưu trước khi chuẩn bị input theo profile**. Nếu một ứng dụng chỉ hỗ trợ NFC từ đầu, chuẩn bị NFC rồi verify là đủ. Khi tồn tại legacy raw UTF-8, không được normalize sớm rồi áp cho mọi bản ghi mà làm hỏng tương thích.

**Thứ tự thực hành khuyến nghị:**

1. Giới hạn **kích thước request và raw input** trước khi chạy normalization để tránh xử lý chuỗi bất thường quá lớn.
2. Xác định input Unicode hợp lệ; với API nhận JSON, kiểm soát decode nhất quán và từ chối chuỗi hỏng (như unpaired surrogates theo ngôn ngữ/runtime).
3. Áp **một profile có phiên bản** trên server, không để client quyết định.
4. Mã hóa UTF-8 theo quy tắc đã định nghĩa.
5. Khi **tạo mật khẩu mới**, kiểm tra chính sách trên giá trị phù hợp (độ dài, mật khẩu đã lộ, giới hạn sau chuẩn hóa), hash bằng Argon2id với **salt mới** và work factor đã benchmark.
6. Khi **đăng nhập**, chuẩn bị mật khẩu ứng viên theo profile của credential, gọi **API verify** dùng salt/cost trong hash đã lưu. **Không** kiểm tra các điều kiện chính sách mật khẩu mới khắt khe hơn trước khi verify credential legacy nếu có thể khóa nhầm người dùng.
7. Sau verify thành công, áp dụng MFA, rate limiting và chính sách tài khoản; chỉ khi được phép mới nâng hash/profile bằng cập nhật an toàn.

## 7. Ví dụ Python: NFC, UTF-8 và Argon2id

Phần này dùng **unicodedata** của thư viện chuẩn Python và **argon2-cffi** để thực hành. Python cần cài thư viện Argon2id:

~~~bash
pip install argon2-cffi
~~~

Mục tiêu là **chủ động chuẩn bị dãy byte UTF-8** trước khi gọi API hash/verify, nhờ đó chính sách Unicode của ứng dụng được thể hiện rõ. Ví dụ dùng giới hạn vận hành **4.096 byte** cho input thô và sau NFC; đây là số minh họa chống lạm dụng, **không phải giới hạn mật khẩu được tiêu chuẩn hóa cho mọi ứng dụng**.

~~~python
import unicodedata

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

MAX_PASSWORD_INPUT_BYTES = 4096

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; cần benchmark.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


class PasswordInputError(ValueError):
    """Input không thỏa yêu cầu định dạng/giới hạn."""


def prepare_password_utf8_nfc(value: str) -> bytes:
    if not isinstance(value, str):
        raise PasswordInputError("Expected a Unicode string")

    try:
        raw_bytes = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise PasswordInputError("Invalid Unicode input") from exc

    # Giới hạn trước normalize để giảm nguy cơ xử lý quá lớn.
    if len(raw_bytes) > MAX_PASSWORD_INPUT_BYTES:
        raise PasswordInputError("Password input too long")

    normalized = unicodedata.normalize("NFC", value)
    encoded = normalized.encode("utf-8", errors="strict")

    # Kiểm tra giới hạn trên dữ liệu THỰC SỰ đưa vào KDF.
    if len(encoded) > MAX_PASSWORD_INPUT_BYTES:
        raise PasswordInputError("Prepared password too long")

    return encoded


def create_password_hash(new_password: str) -> str:
    prepared = prepare_password_utf8_nfc(new_password)

    # Đây là guard minh họa; policy thật phải kiểm tra độ dài,
    # password breach screening, và chính sách đầu vào.
    if len(prepared) == 0:
        raise PasswordInputError("Password cannot be empty")

    # API của argon2-cffi nhận bytes và tự tạo salt mới.
    return hasher.hash(prepared)


def verify_password_nfc(stored_phc_hash: str, supplied: str) -> bool:
    prepared = prepare_password_utf8_nfc(supplied)
    try:
        return hasher.verify(stored_phc_hash, prepared)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        # Hệ thống thật báo lỗi record qua kênh vận hành,
        # không tiết lộ nội dung hash hoặc input.
        raise RuntimeError("Stored hash cannot be verified") from exc
~~~

**Giải thích:**

- **unicodedata.normalize("NFC", value)** làm chuỗi tương đương chuẩn tắc trở thành cùng chuỗi Unicode chuẩn hóa.
- **encode("utf-8", "strict")** xác định một quy tắc byte duy nhất, đồng thời từ chối Unicode không mã hóa hợp lệ thay vì thay bằng ký tự khác.
- **hasher.hash(prepared)** tạo salt ngẫu nhiên mới và lưu salt, m/t/p, version và digest trong chuỗi PHC.
- **hasher.verify(stored_hash, prepared)** dùng salt và cost đã lưu trong hash; không tạo một hash mới rồi so chuỗi.
- Hàm chuẩn bị input **không lowercase, không trim, không NFKC**. Mỗi phép biến đổi bổ sung phải là một phần của profile được xác định và kiểm thử rõ ràng.
- **Không gửi mật khẩu hoặc prepared bytes vào log**. Chỉ ghi trạng thái/loại lỗi không nhạy cảm phù hợp.

Nếu hệ thống đang dùng pepper, input profile phải định nghĩa **thứ tự xử lý** giữa NFC, encoding, HMAC với pepper và Argon2id. Không tự đổi thứ tự hoặc sử dụng pepper bị thiếu; đó có thể khiến mọi hash cũ không verify được. Pepper bí mật phải nằm ngoài cơ sở dữ liệu.

### Kiểm thử equivalence trên cùng mật khẩu

~~~python
password_a = "Ca ph\u00e9 m\u1edbi 2026!"
password_b = "Ca phe\u0301 m\u1edbi 2026!"

# Hai chuỗi code point có thể khác, nhưng tương đương theo NFC.
assert password_a != password_b
assert prepare_password_utf8_nfc(password_a) == \
       prepare_password_utf8_nfc(password_b)

stored_hash = create_password_hash(password_a)
assert verify_password_nfc(stored_hash, password_a)
assert verify_password_nfc(stored_hash, password_b)

other_hash = create_password_hash(password_b)
assert other_hash != stored_hash  # Salt ngẫu nhiên mới.
assert verify_password_nfc(other_hash, password_a)
~~~

Trong ví dụ này, chữ **é** ở từ *phé* được mã hóa hai cách; các phần còn lại của mật khẩu giống nhau. Đây chỉ là dữ liệu thử nghiệm, không nên dùng làm mật khẩu thật.

### Cần test thêm dạng tách của dấu tiếng Việt

~~~python
composed = "\u1ea5"       # ấ
decomposed = "a\u0302\u0301"  # a + dấu mũ + dấu sắc

assert composed != decomposed
assert prepare_password_utf8_nfc(composed) == \
       prepare_password_utf8_nfc(decomposed)
~~~

Với giao diện thường sử dụng bộ gõ tiếng Việt, hãy kiểm thử nhiều dấu kết hợp, ký tự đa code point, copy/paste từ văn bản khác và thiết bị/OS khác nhau; không chỉ kiểm thử ASCII.

## 8. Canonical equivalence không phải “trông giống nhau”

Unicode có các cặp ký tự *confusable* — nhìn gần giống nhau nhưng **không canonically equivalent**. Ví dụ chữ Latin **a** (U+0061) và chữ Cyrillic **а** (U+0430) có thể rất giống trong một số font, nhưng NFC không biến chúng thành cùng ký tự.

~~~python
import unicodedata

latin_a = "a"         # U+0061 LATIN SMALL LETTER A
cyrillic_a = "\u0430" # U+0430 CYRILLIC SMALL LETTER A

assert unicodedata.normalize("NFC", latin_a) != \
       unicodedata.normalize("NFC", cyrillic_a)
~~~

Một số chuỗi khác cũng không trở thành giống nhau chỉ nhờ NFC:

| Hai chuỗi | Có thể khác thế nào? | NFC có tự gộp không? |
| --- | --- | --- |
| **Password** và **password** | Khác chữ hoa/chữ thường. | **Không**; NFC không casefold. |
| **páss** và **pass** | Khác dấu. | **Không**; NFC không bỏ dấu. |
| **mật khẩu** và **mật khẩu** kèm khoảng trắng đầu/cuối | Khác code point khoảng trắng. | **Không**; NFC không trim. |
| **a** Latin và **а** Cyrillic | Khác hệ chữ nhưng có thể giống hình. | **Không**. |
| **ﬁ** ligature và **fi** | Compatibility equivalence, không phải canonical equivalence. | **Không** với NFC; NFKC có thể gộp. |
| Biến thể emoji có variation selector/ZWJ | Các chuỗi code point khác nhau, thay đổi hiển thị. | **Không mặc định** được gộp. |

**Lỗi thường gặp:** hệ thống đăng nhập “sửa hộ” chuỗi Unicode bằng lowercasing, bỏ dấu hoặc xóa các ký tự điều khiển để dễ so khớp. Việc đó có thể làm hai bí mật khác nhau trở thành một, khiến hành vi người dùng không đoán trước được. Nếu cần hạn chế một số ký tự do rủi ro xử lý hoặc UI, hãy đưa vào **chính sách đăng ký có giải thích rõ**, không lặng lẽ thay đổi mật khẩu của người dùng.

Canonical equivalence giải quyết **cách biểu diễn chuẩn tắc**, không phải một cơ chế chống giả mạo ký tự trong tên tài khoản, URL, email, IDN hay giao diện quản trị. **Chuẩn hóa định danh tài khoản** là bài toán riêng và không nên dùng quy tắc email/username để xử lý mật khẩu.

## 9. Version hóa profile: bảo vệ mật khẩu legacy

Đây là phần dễ tạo lỗi vận hành nhất. Giả sử ứng dụng từng dùng **raw UTF-8** khi người dùng đặt mật khẩu, sau đó nhóm phát triển thay sang NFC mà không lưu metadata.

~~~text
Tài khoản cũ:
    input_profile = raw_utf8_v0
    stored_hash = Argon2id(raw_utf8(password_at_registration), salt_old, cost_old)

Code mới:
    input_profile mặc định = utf8_nfc_v1
    verify(Argon2id, NFC(password_input))

Hệ quả:
    Nếu password_at_registration được nhập dưới dạng decomposed,
    nhưng code mới chuẩn hóa NFC => byte ứng viên thay đổi.
    Mật khẩu đúng trước đây có thể bị từ chối.
~~~

**Đừng làm vậy.** Không thể lấy lại mật khẩu gốc từ digest cũ để “chuẩn hóa toàn bộ DB” chỉ bằng một migration SQL.

### Lưu metadata rõ ràng

Một bản ghi có thể chứa:

~~~text
password_scheme            = argon2id
password_hash              = $argon2id$v=19$m=...,t=...,p=...$...$...
password_input_profile     = raw_utf8_v0 | utf8_nfc_v1
password_revision          = 18
password_changed_at        = ...
~~~

**password_input_profile** không phải Argon2 algorithm version. Hai hash cùng Argon2id v=19 có thể khác **ngữ nghĩa xử lý mật khẩu**. Đổi m/t/p, salt hoặc algorithm version không thay thế việc ghi nhận profile.

| Profile | Khi verify | Khi ghi hash mới |
| --- | --- | --- |
| **raw_utf8_v0** | Giữ code point đúng như người dùng nhập, encode UTF-8 theo logic legacy đã xác nhận. | **Không tạo thêm** cho đăng ký/đổi mật khẩu mới nếu đã chuyển chính sách. |
| **utf8_nfc_v1** | Chuẩn hóa NFC, encode UTF-8 rồi verify theo encoded hash. | Dùng NFC và Argon2id với salt mới/cost hiện hành. |
| **Unknown profile** | Không tự thử tất cả kiểu cho đến khi khớp; fail closed. | Yêu cầu quy trình khôi phục/đánh giá dữ liệu. |

### Đường chuyển đổi an toàn

1. **Kiểm kê dữ liệu thực:** xem phiên bản frontend/backend trước đây đã xử lý chuỗi ra sao; xác định encoding, normalization, trim/casefold và các quy tắc khác.
2. **Triển khai khả năng đọc trước:** tất cả instance đăng nhập hiểu profile cũ và mới **trước khi** bắt đầu ghi hash profile mới.
3. **Đăng ký, đổi và reset mật khẩu** mới chỉ dùng profile hiện hành; ghi đồng thời scheme/hash/profile/version.
4. **Đăng nhập legacy:** chọn đúng profile cũ từ **bản ghi server**, verify đúng byte/salt/cost cũ. Nếu đúng và chính sách cho phép, có thể yêu cầu người dùng tạo mật khẩu mới theo profile hiện hành, hoặc thực hiện migration đã được thiết kế/kiểm chứng.
5. **Không thử bừa nhiều profile:** việc thử raw rồi NFC rồi NFKC như các phương án fallback có thể chấp nhận chuỗi chưa từng được đặt làm mật khẩu, mở rộng không có kiểm soát tập giá trị hợp lệ và khó kiểm toán.
6. **CAS khi ghi nâng cấp:** so password_revision hoặc encoded hash cũ để tránh ghi đè thao tác đổi/reset đồng thời.
7. **Tài khoản không hoạt động** không thể tự nâng được nếu thiếu mật khẩu gốc; cần quy trình reset bảo mật khi ngừng hỗ trợ legacy.
8. **Rollback** phải đọc được profile/hash mới đã phát sinh; không quay về code chỉ biết raw_UTF8 và khiến tài khoản mới không đăng nhập được.

**Có thể rehash khi login thành công không?** Có, nhưng chuyển profile có thể làm thay đổi tập chuỗi được chấp nhận dù mật khẩu thực của user không đổi. Nếu dùng đúng **mật khẩu vừa được verify theo profile cũ**, ứng dụng có thể chuẩn bị NFC và lưu hash mới theo một quyết định migration đã được kiểm thử, có thông báo/UX phù hợp. Với hệ thống có yêu cầu bảo thủ, **yêu cầu người dùng đặt mật khẩu mới** rõ ràng còn dễ giải thích hơn. Không được rehash **chuỗi hash cũ** để giả làm mật khẩu gốc.

## 10. Transaction, concurrence và ràng buộc profile

Giả sử phiên đăng nhập A vừa xác minh hash legacy thành công và chuẩn bị chuyển profile sang NFC, trong khi người dùng trên thiết bị B đang đổi mật khẩu. Nếu A cập nhật hash dựa trên user_id **mà không kiểm tra revision**, hash mới của B có thể bị ghi đè.

Một bản cập nhật có điều kiện:

~~~sql
UPDATE password_credentials
SET scheme = 'argon2id',
    encoded_hash = :new_phc,
    input_profile = 'utf8_nfc_v1',
    password_revision = password_revision + 1,
    updated_at = now()
WHERE user_id = :user_id
  AND encoded_hash = :old_phc
  AND input_profile = :old_input_profile
  AND password_revision = :old_password_revision;
~~~

Nếu số hàng bị ảnh hưởng bằng **0**, phải nạp lại trạng thái và xử lý theo chính sách; **không** retry UPDATE không điều kiện. Nếu chương trình cần cập nhật thêm session epoch, reset-token revocation hoặc outbox notification, gom các thay đổi liên quan trong **một transaction ngắn** và chỉ commit khi đủ bất biến.

Password hashing Argon2id tốn CPU/RAM và nên được chuẩn bị **ngoài transaction giữ khóa**, sau khi input đã được chuẩn bị đúng profile. Cần kiểm tra lại trạng thái credential ở điểm commit vì bản ghi có thể đã thay trong lúc KDF chạy.

## 11. Độ dài, nhập liệu và giới hạn tài nguyên

Canonical equivalence còn ảnh hưởng đến **cách kiểm tra độ dài mật khẩu**. Một chữ có dấu có thể được biểu diễn bằng nhiều code point/byte trước chuẩn hóa. Nếu policy đếm code point trước NFC rồi database/KDF dùng byte sau NFC, người dùng có thể nhận những kết quả thiếu nhất quán.

### Chọn và ghi rõ đơn vị đo

| Phép đo | Ví dụ với é | Điều cần nhớ |
| --- | --- | --- |
| Grapheme cluster | Thường là 1 đơn vị hiển thị. | Phù hợp cách người dùng cảm nhận độ dài, nhưng phân đoạn Unicode phức tạp. |
| Python len() của chuỗi | 1 với precomposed, 2 với decomposed. | Đếm code point, không tự biểu diễn canonical equivalence. |
| UTF-8 byte length | 2 byte hoặc 3 byte trước NFC. | Liên quan giới hạn dữ liệu đầu vào, thư viện và network. |
| Sau NFC + UTF-8 | Cùng 2 byte trong ví dụ. | Hai chuỗi canonically equivalent được xử lý nhất quán. |

**Thực hành tốt:**

- Đặt giới hạn **kích thước raw request** để tránh truyền và phân tích đầu vào khổng lồ.
- Chuẩn hóa theo profile được chấp nhận.
- Kiểm tra giới hạn byte cuối cùng **trên dữ liệu đã chuẩn bị** trước KDF.
- Nếu policy yêu cầu chiều dài tối thiểu theo “ký tự”, xác định đó là code point hay grapheme cluster, rồi áp **đúng cùng cách** ở registration/password change/reset.
- Không cắt chuỗi bằng số byte gây mất UTF-8, và không âm thầm trim dấu cách đầu/cuối.
- Kiểm tra các dãy combining mark rất dài, ký tự vô hiệu và sự khác biệt Unicode giữa thiết bị; giới hạn tài nguyên, không giả định normalize luôn rẻ với input tùy ý.

Ví dụ:

~~~python
import unicodedata

raw = "e\u0301"
nfc = unicodedata.normalize("NFC", raw)

assert len(raw) == 2
assert len(raw.encode("utf-8")) == 3

assert len(nfc) == 1
assert len(nfc.encode("utf-8")) == 2
~~~

**Bcrypt đặc biệt cần chú ý giới hạn đầu vào** của nhiều triển khai, thường là **72 byte**. Các ký tự Unicode nhiều byte có thể chạm ngưỡng sớm hơn người dùng nghĩ. Không được tự truncate mật khẩu Unicode để “vừa 72 byte”, vì có thể làm nhiều mật khẩu khác nhau trở thành cùng đầu vào. Nếu cần bcrypt do legacy hoặc tuân thủ, phải biết rõ giới hạn và quy tắc tiền xử lý của thư viện, đồng thời có đường nâng cấp an toàn.

## 12. Các nguy cơ không được nhầm với canonical equivalence

| Nhầm lẫn | Vì sao không đúng? | Cách xử lý |
| --- | --- | --- |
| “Hai chuỗi nhìn giống thì phải verify giống nhau.” | Font có thể hiển thị confusables, nhưng Unicode canonical equivalence không bao phủ chúng. | Chỉ chuẩn hóa theo profile được quy định; đừng tự sửa ký tự nhìn giống. |
| “NFC chính là lowercase và bỏ dấu.” | NFC giữ phân biệt hoa/thường và những dấu có ý nghĩa. | Không tự casefold/strip diacritics. |
| “NFKC giống hệt NFC, đổi không ảnh hưởng.” | NFKC còn compatibility folding như ligature ﬁ. | Chọn profile cụ thể, version hóa khi thay đổi. |
| “Cứ normalize lúc login là đủ.” | Hash tạo từ input legacy raw có thể ngừng verify. | Tương thích theo profile đã lưu; migration có kiểm soát. |
| “Chỉ cần sửa trường version trong DB.” | Không thể biến hash cũ thành hash của input đã chuẩn hóa bằng metadata. | Verify đúng bản cũ rồi hash lại mật khẩu vừa nhập hoặc yêu cầu reset. |
| “Argon2id đã có salt nên Unicode không còn quan trọng.” | Salt giải quyết tấn công tính sẵn, không giải quyết chuỗi có byte khác nhau. | Quy định input profile trước KDF. |
| “Hai hash PHC của cùng mật khẩu NFC phải giống nhau.” | Salt ngẫu nhiên khiến encoded hash khác nhau. | Gọi verify() với hash đã lưu. |
| “Chuẩn hóa làm mật khẩu có entropy cao hơn.” | Nó có thể **gộp** nhiều cách biểu diễn thành một lớp và không tạo thêm độ khó đoán. | Vẫn cần passphrase mạnh và KDF cost cao. |
| “Đổi Unicode profile là một nâng cấp thuật toán hash.” | Profile quy định đầu vào byte; Argon2id v/m/t/p quy định thuật toán. | Quản lý profile riêng với scheme/params. |
| “Có thể đưa Unicode password vào log để debug.” | Mật khẩu có thể bị lộ qua log/telemetry. | Dùng test vector giả lập, metric không chứa bí mật. |
| “Rate limiting chặn được offline guessing.” | Đối thủ có DB có thể thử trên máy ngoài server. | Dùng salt, Argon2id/scrypt hoặc KDF phù hợp và bảo vệ DB. |
| “Cùng quy tắc normalizing email/username và password.” | Định danh và password có chính sách ngữ nghĩa khác nhau. | Thiết kế và kiểm thử riêng từng profile. |

### Tránh thuật ngữ “Unicode hash collision”

Khi hai biểu diễn tương đương được NFC thành **cùng một byte string**, việc hash giống nhau dưới cùng salt không phải collision. Một **cryptographic hash collision** là hai đầu vào **khác nhau** nhưng cho cùng đầu ra hash theo một định nghĩa cụ thể; vấn đề canonical equivalence ở đây là **thay đổi đầu vào trước phép hash**.

Khi cân nhắc mức bảo mật, lưu ý normalization có thể làm giảm số lượng chuỗi byte khác biệt được xem là mật khẩu khác nhau. Nó có thể cải thiện **tính nhất quán của trải nghiệm** nhưng không làm mật khẩu mạnh hơn trước dò đoán ngoại tuyến. Đừng xem NFC là biện pháp thay thế kiểm tra password breach, Argon2id hoặc MFA.

## 13. Ma trận kiểm thử và checklist triển khai

### Test vector cần có

| Trường hợp | Kết quả theo profile NFC minh họa |
| --- | --- |
| U+00E9 và U+0065 U+0301 | Sau NFC tạo cùng UTF-8 byte; verify cùng mật khẩu. |
| U+1EA5 và U+0061 U+0302 U+0301 | Sau NFC tạo cùng chuỗi; có thể xác minh cùng hash. |
| Chữ hoa/chữ thường khác nhau | **Không tự được coi là cùng mật khẩu.** |
| Có và không có khoảng trắng đầu/cuối | **Khác nhau**, không trim tự động. |
| Latin a và Cyrillic а | **Khác nhau**; NFC không xử lý confusable. |
| Ligature ﬁ và chữ fi | **Khác nhau dưới NFC**, có thể được gộp dưới NFKC. |
| Emoji có và không có variation selector/ZWJ | Không tự gộp nếu không thuộc canonical equivalence. |
| Hai lần hash cùng mật khẩu sau NFC | PHC thường **khác nhau do salt**, nhưng cùng password verify thành công. |
| Password legacy raw UTF-8 | Verify bằng **raw profile**; không tự ép NFC rồi kết luận sai mật khẩu. |
| Bản ghi có profile không hỗ trợ | **Fail closed**, cung cấp recovery an toàn. |
| Chuỗi chứa unpaired surrogate/UTF-8 lỗi | Từ chối có kiểm soát, không silently replace. |
| Chuỗi rất dài hoặc combining mark bất thường | Được kiểm tra giới hạn trước và sau normalization, không cạn tài nguyên. |
| Đổi mật khẩu hoặc reset theo profile mới | Hash trực tiếp mật khẩu mới, salt mới, lưu input profile đúng. |
| Đăng nhập đồng thời với reset/profile migration | CAS ngăn ghi đè hash vừa đổi. |
| Cùng password qua thiết bị/bộ gõ khác nhau | Các dạng canonically equivalent được chấp nhận nhất quán theo profile. |

### Kiểm thử tiêu biểu bằng Python

~~~python
import unicodedata

cases_equal_after_nfc = [
    ("\u00e9", "e\u0301"),
    ("\u1ea5", "a\u0302\u0301"),
]

for left, right in cases_equal_after_nfc:
    assert left != right
    assert unicodedata.normalize("NFC", left) == \
           unicodedata.normalize("NFC", right)

cases_not_equal_under_nfc = [
    ("Password", "password"),
    ("password ", "password"),
    ("\uFB01", "fi"),
    ("a", "\u0430"),
]

for left, right in cases_not_equal_under_nfc:
    assert unicodedata.normalize("NFC", left) != \
           unicodedata.normalize("NFC", right)
~~~

**Đây là bộ test chức năng của normalization**, không phải bằng chứng về độ mạnh password hash hoặc an toàn của toàn hệ thống. Khi kiểm thử production, cần bổ sung các bản ghi hash thực sự được tạo bằng profile legacy, thử nghiệm với thư viện/OS/framework đang dùng, và xác thực luồng hoàn chỉnh từ request tới database.

### Checklist

1. **Định nghĩa chính xác** password input profile: NFC, NFD, NFKC/NFKD hoặc raw UTF-8, kèm encoding và phiên bản.
2. **Áp dụng nhất quán ở backend** cho đăng ký, đổi/reset và verify; không để frontend tự quyết định kiểu normalization.
3. Phân biệt **canonical equivalence** với compatibility mapping, case folding, bỏ dấu, khoảng trắng và confusables.
4. Dùng **thư viện Unicode chuẩn**, không tự viết bảng ghép/tách dấu tiếng Việt bằng tay.
5. Kiểm tra **raw input limit** trước normalization và **prepared byte limit** sau normalization; không truncate.
6. Password hash mới dùng **Argon2id hoặc KDF chuyên dụng phù hợp**, salt mới mỗi lần, tham số cost được benchmark.
7. Verify bằng API của KDF, trên **dãy byte đã chuẩn bị đúng profile của hash đã lưu**.
8. **Version hóa profile** khi có hash legacy; không đổi semantics của toàn bộ credential trong một lần deploy.
9. Có kế hoạch migration/rehash hoặc reset được kiểm thử, dùng **CAS/transaction** để không ghi đè đổi mật khẩu đồng thời.
10. Duy trì rate limiting, MFA, bảo vệ phiên, chống account enumeration và chính sách thu hồi token khi đổi/reset password.
11. Không ghi **password, normalized password bytes, pepper hoặc encoded hash** vào log/telemetry không cần thiết.
12. Dùng test vector **precomposed/decomposed tiếng Việt**, confusables và emoji trên nhiều thiết bị/ngôn ngữ lập trình; theo dõi lỗi đăng nhập sau rollout.
13. Thống nhất xử lý Unicode khi qua các service; không để một service normalize và service khác bỏ qua.
14. Đối chiếu yêu cầu tiêu chuẩn áp dụng và tài liệu thư viện Unicode/KDF trước khi chọn hoặc thay một profile.

**Ghi nhớ:** **Canonical equivalence** cho phép hai chuỗi Unicode khác code point nhưng tương đương theo chuẩn được biến về **một dạng chung** bằng NFC hoặc NFD. Với password hashing, đây là quy tắc **chuẩn bị byte đầu vào trước KDF** — không phải thuộc tính tự động của Argon2id và cũng không phải cách làm mật khẩu mạnh hơn. Chọn profile rõ ràng, áp dụng đồng nhất, version hóa khi có legacy và tiếp tục dùng **salt mới + work factor đủ mạnh + verify đúng cách** để bảo vệ mật khẩu và trải nghiệm đăng nhập.

**Tài liệu tham khảo:** [Unicode Standard Annex #15 — Unicode Normalization Forms](https://unicode.org/reports/tr15/), [Unicode Standard Annex #29 — Unicode Text Segmentation](https://unicode.org/reports/tr29/), [RFC 8265 — Preparation, Enforcement, and Comparison of Internationalized Strings Representing Usernames and Passwords](https://www.rfc-editor.org/rfc/rfc8265), [Python unicodedata](https://docs.python.org/3/library/unicodedata.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html). Khi triển khai cần xác nhận profile phù hợp giao thức, phiên bản thư viện và chính sách bảo mật hiện hành.
