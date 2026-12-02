# Cho phép ký tự Unicode trong mật khẩu và passphrase

Người dùng có thể muốn đặt mật khẩu bằng tiếng Việt có dấu, chữ Ả Rập, chữ Hán, ký tự thuộc các bảng chữ cái khác, khoảng trắng hoặc emoji. **Hệ thống xác thực nên chấp nhận Unicode**, bởi việc giới hạn mật khẩu vào ASCII làm giảm lựa chọn của người dùng, gây khó khăn cho người sử dụng nhiều ngôn ngữ và dễ thúc đẩy những mẫu mật khẩu ngắn, dễ đoán.

Tuy nhiên, cho phép Unicode không đơn giản là bỏ một biểu thức kiểm tra `[A-Za-z0-9]`. Cùng một chữ nhìn thấy trên màn hình có thể được biểu diễn bằng những chuỗi mã Unicode khác nhau; giới hạn độ dài tính theo “ký tự” có thể không giống giới hạn theo byte; và một số thư viện hash hoặc tầng lưu trữ có cách xử lý chuỗi khác nhau. Nếu luồng **đăng ký**, **đổi mật khẩu** và **đăng nhập** không xử lý nhất quán, người dùng có thể nhập “đúng mật khẩu” bằng mắt nhưng vẫn bị từ chối.

Bài học này đặt Unicode vào đúng mục tiêu của module password hashing: cho phép người dùng chọn mật khẩu hoặc passphrase thuận tiện, xác minh ổn định, bảo vệ trước **dò đoán ngoại tuyến khi hash bị lộ**, đồng thời duy trì khả năng nâng cấp thuật toán và tham số hash.

## 1. Unicode là gì trong một mật khẩu?

**Unicode** là hệ thống gán mã cho các ký tự và ký hiệu của nhiều ngôn ngữ. **UTF-8** là một cách mã hóa các mã đó thành byte. Một ứng dụng web thường nhận dữ liệu dạng chuỗi rồi chuyển thành byte UTF-8 trước khi đưa vào hàm mật mã.

Cần phân biệt ba cách “đếm độ dài”:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Byte** | Đơn vị dữ liệu thực tế của UTF-8 | `A` dùng 1 byte, `é` ở dạng dựng sẵn dùng 2 byte |
| **Code point** | Một giá trị mã Unicode | `é` dựng sẵn là 1 code point; `e` + dấu sắc kết hợp là 2 code point |
| **Grapheme cluster** | Một đơn vị ký tự mà người dùng cảm nhận khi đọc hoặc sửa văn bản | Một emoji có biến thể màu da, hoặc emoji gia đình nối bằng ký tự đặc biệt, có thể gồm nhiều code point |

Trong Python, `len(text)` đếm code point của chuỗi thông thường; `len(text.encode("utf-8"))` đếm byte. Hai kết quả thường khác nhau khi có dấu tiếng Việt hoặc emoji. Việc đếm grapheme cluster cần thuật toán phân tách Unicode chuyên dụng và phụ thuộc phiên bản Unicode; không nên tự suy ra chỉ từ `len()`.

### Cùng hình thức, khác dãy mã

Ví dụ, chữ **é** có thể được biểu diễn bằng:

- Một code point dựng sẵn: `U+00E9` (LATIN SMALL LETTER E WITH ACUTE).
- Hai code point: `U+0065` (chữ `e`) và `U+0301` (COMBINING ACUTE ACCENT).

Hai chuỗi có thể nhìn giống nhau khi hiển thị, nhưng dãy byte UTF-8 ban đầu khác nhau. Nếu ứng dụng hash trực tiếp byte nhập vào mà không có chính sách chuẩn hóa, người dùng gõ từ bàn phím hoặc thiết bị khác có thể nhận kết quả xác minh khác nhau.

```text
Biểu diễn dựng sẵn:       é      U+00E9          UTF-8: C3 A9
Biểu diễn kết hợp:        e◌́     U+0065 U+0301   UTF-8: 65 CC 81
Hiển thị thường giống nhau nhưng byte gốc khác nhau.
```

Điều này đặc biệt dễ gặp với ngôn ngữ có dấu, bao gồm tiếng Việt. Đây là vấn đề **tương thích và nhất quán biểu diễn**, không phải bằng chứng cho thấy Unicode yếu hơn ASCII.

## 2. Chính sách nhập liệu: hỗ trợ Unicode mà không tự ý sửa mật khẩu

Một chính sách mật khẩu tốt nên hỗ trợ chuỗi Unicode hợp lệ theo cách được xác định trước, ổn định và áp dụng giống nhau ở mọi nơi cần xác minh.

### Những gì nên cho phép

- Chữ cái có dấu và các bảng chữ cái không thuộc ASCII.
- Khoảng trắng nằm trong passphrase, bao gồm khoảng trắng ở đầu hoặc cuối nếu chính sách cho phép; người dùng cần được biết rõ cách hệ thống xử lý.
- Ký hiệu và emoji nếu toàn bộ luồng nhập, truyền, lưu và xác minh hỗ trợ.
- Dán từ password manager; không chặn paste, không sửa ký tự khi người dùng dán.
- Mật khẩu đủ dài cho passphrase hoặc chuỗi được sinh ngẫu nhiên, thay vì giới hạn tùy tiện 16–20 ký tự.

### Những thao tác dễ gây lỗi

**Không tự động** thực hiện các thao tác sau trên mật khẩu nếu chúng không phải là một phần đã được thiết kế và công bố của chính sách:

| Thao tác | Vì sao có thể gây lỗi |
| --- | --- |
| `trim()` hoặc `strip()` | Làm mất khoảng trắng ở đầu hoặc cuối, đổi bí mật mà người dùng đã nhập |
| Chuyển toàn bộ về chữ thường hoặc `casefold()` | Khiến hai mật khẩu khác nhau trở thành tương đương và giảm tập bí mật có thể phân biệt |
| Xóa dấu tiếng Việt, ký tự kết hợp hoặc emoji | Thay đổi mật khẩu và có thể làm sai xác minh trên các thiết bị |
| Chuyển ký tự “trông giống” về ASCII | Đồng nhất những chữ khác mã, ví dụ `a` Latin với `а` Cyrillic |
| Thay liên tiếp nhiều khoảng trắng bằng một khoảng trắng | Thay đổi passphrase đã được người dùng cố ý nhập |
| Cắt chuỗi sau một số byte mà không báo lỗi | Hai mật khẩu có phần đầu giống nhau có thể được xác minh như nhau |

Quy tắc thực hành: **mật khẩu là dữ liệu bí mật cần xác minh chính xác**, không phải tên người dùng hay chuỗi tìm kiếm cần làm sạch để so khớp gần đúng. Nếu có bước chuẩn hóa, phải coi nó là một phần cụ thể của giao thức xác minh mật khẩu và áp dụng ở cả lúc tạo hash lẫn lúc kiểm tra.

## 3. Chuẩn hóa Unicode: NFC và NFKC khác nhau thế nào?

**Unicode normalization** là cách đưa những biểu diễn có quan hệ tương đương về một dạng chuẩn. Hai dạng thường gặp:

| Dạng | Mục đích | Đặc điểm quan trọng đối với mật khẩu |
| --- | --- | --- |
| **NFC** (Normalization Form C) | Gộp các biểu diễn tương đương về mặt chính tắc (canonical equivalence) vào dạng chuẩn | Có thể khiến `é` dựng sẵn và `e` + dấu sắc kết hợp trở thành cùng chuỗi chuẩn |
| **NFKC** (Normalization Form KC) | Chuẩn hóa thêm các ký tự tương thích (compatibility equivalence) | Có thể đồng nhất một số ký tự hoặc cách trình bày mà người dùng thấy là khác nhau; cần cân nhắc rõ phạm vi |

Ví dụ minh họa với Python:

```python
import unicodedata

precomposed = "café"
decomposed = "cafe" + chr(0x0301)  # e + dấu sắc kết hợp

assert precomposed != decomposed
assert unicodedata.normalize("NFC", precomposed) == unicodedata.normalize(
    "NFC", decomposed
)
```

Nếu chọn **NFC** làm chính sách, mọi điểm tạo và xác minh mật khẩu đều phải gọi cùng phép chuẩn hóa trước khi mã hóa UTF-8 và hash. Với NFKC, phạm vi tương đương rộng hơn; cần đánh giá kỳ vọng của người dùng và nguy cơ nhiều chuỗi khác nhau trở thành một giá trị xác minh. Không nên chọn một dạng chỉ vì nó làm “mọi ký tự trông giống nhau” trở nên giống nhau: **chuẩn hóa Unicode không phải thuật toán phát hiện ký tự giả mạo (confusable)**.

Trong ví dụ triển khai bên dưới, chính sách của ứng dụng là **NFC, không chuyển chữ hoa thành chữ thường, không cắt khoảng trắng, không xóa dấu**. Đây là một lựa chọn kỹ thuật minh họa; ứng dụng thực tế phải chọn chính sách nhất quán với yêu cầu sản phẩm, thư viện và cơ chế chuyển đổi tài khoản cũ.

### Tại sao không thay đổi chính sách âm thầm?

Giả sử trước đây ứng dụng hash byte UTF-8 nguyên bản, còn hôm nay thêm NFC. Một mật khẩu được đăng ký bằng chuỗi kết hợp có thể đã tạo hash từ byte khác với chuỗi NFC. Nếu ứng dụng chỉ chuyển sang xác minh NFC, một số người dùng cũ sẽ **không đăng nhập được**.

Tương tự, việc chuyển từ NFC sang NFKC có thể đổi tập mật khẩu được coi là tương đương. Chính sách chuẩn hóa phải được xem như **phiên bản của quy trình xác minh**, cần kế hoạch chuyển đổi hash hoặc đặt lại mật khẩu thay vì thay đổi im lặng.

## 4. Giới hạn độ dài: ký tự nhìn thấy không đồng nghĩa số byte

Nhiều lỗi xuất hiện khi frontend đếm ký tự còn backend hoặc thư viện hash giới hạn byte. Ví dụ một ký tự ASCII thường chiếm 1 byte UTF-8, còn chữ có dấu hoặc emoji có thể chiếm nhiều byte. Một passphrase 40 ký tự Unicode có thể vượt xa 40 byte.

Vì vậy cần phân biệt rõ:

1. **Độ dài tối thiểu** để khuyến khích mật khẩu khó đoán: nên định nghĩa theo đơn vị nhất quán (chẳng hạn code point Unicode sau chuẩn hóa), kết hợp kiểm tra mật khẩu phổ biến hoặc đã lộ. Không suy ra entropy chỉ từ số ký tự.
2. **Giới hạn tối đa hợp lý** để ngăn dữ liệu đầu vào quá lớn tiêu thụ tài nguyên: có thể kiểm soát theo byte UTF-8 sau chuẩn hóa và từ chối rõ ràng khi vượt giới hạn; không được tự cắt.
3. **Giới hạn thư viện hash**: phải kiểm tra tài liệu và hành vi thực tế của thuật toán/thư viện khi đầu vào dài và chứa Unicode.

**bcrypt** cần lưu ý đặc biệt: nhiều triển khai truyền thống chỉ xử lý tối đa **72 byte** mật khẩu. Đó là **byte**, không phải 72 ký tự Unicode. Một số thư viện cũ âm thầm bỏ phần dư; các phiên bản khác có thể báo lỗi. Cả hai điều này cần được xử lý minh bạch trong thiết kế. Nếu ứng dụng cần hỗ trợ mật khẩu Unicode dài và không muốn gặp giới hạn đó, một thư viện **Argon2id** phù hợp có thể là lựa chọn thuận tiện hơn, sau khi cấu hình chi phí và đo tải.

Không tự triển khai cách cắt đầu vào cho vừa giới hạn bcrypt. Nếu buộc phải hỗ trợ bcrypt trong một hệ thống cũ, hãy tuân theo chính sách đầu vào và sơ đồ tiền xử lý đã được kiểm chứng; mọi thay đổi tương thích cần có phiên bản và kế hoạch chuyển đổi. **Không tự coi SHA-256 của mật khẩu rồi đưa vào bcrypt là một bản sửa lỗi hiển nhiên**: thay đổi như vậy liên quan tới cách biểu diễn và mã hóa đầu vào, khả năng tương thích và quy trình xác minh.

### Mức “ký tự” nào nên hiển thị cho người dùng?

Giao diện thường cần thông báo đơn giản như “mật khẩu quá ngắn” hoặc “quá dài”. Tuy nhiên:

- Code point là đơn vị dễ triển khai và kiểm tra thống nhất giữa nhiều ngôn ngữ lập trình.
- Grapheme cluster có thể gần với cách người dùng đếm ký tự nhìn thấy, nhưng việc tách grapheme phức tạp hơn và có thể khác nhau theo phiên bản thư viện.
- Byte là đơn vị thiết yếu để phòng input cực lớn và để xác minh giới hạn thư viện.

Nếu frontend hiển thị bộ đếm, hãy đảm bảo nó không mâu thuẫn với quy tắc backend. Backend phải là nơi kiểm tra quyết định cuối cùng, còn giao diện giúp người dùng hiểu rõ giới hạn. Không dùng JavaScript `string.length` như thể nó luôn đếm code point: nó đếm đơn vị mã UTF-16, có thể trả kết quả khác cho emoji nằm ngoài BMP.

## 5. Luồng đăng ký và đăng nhập với mật khẩu Unicode

Trong hệ thống sử dụng password hashing, luồng xác minh nên có cùng phép tiền xử lý ở hai phía:

```mermaid
flowchart TD
    A[Người dùng nhập mật khẩu Unicode khi đăng ký] --> B[Kiểm tra chuỗi Unicode hợp lệ]
    B --> C[Chuẩn hóa theo chính sách đã chọn: NFC]
    C --> D[Kiểm tra chính sách và giới hạn byte]
    D --> E[Mã hóa UTF-8 và hash bằng Argon2id với salt riêng]
    E --> F[(Lưu bản ghi hash và phiên bản chính sách)]
    G[Người dùng nhập mật khẩu khi đăng nhập] --> H[Kiểm tra và chuẩn hóa NFC theo đúng phiên bản]
    H --> I[Kiểm tra giới hạn và gọi verify từ thư viện]
    F --> I
    I --> J{Khớp?}
    J -->|Có| K[Thiết lập phiên, xem xét nâng cấp hash]
    J -->|Không| L[Từ chối đăng nhập an toàn]
```

Trên thực tế có thể có thêm quy trình xử lý tài khoản cũ sử dụng phiên bản tiền xử lý khác. Điều quan trọng là **chuỗi mật khẩu phải qua cùng bước chuẩn hóa và mã hóa trước khi hash/verify theo chính sách của chính bản ghi đó**.

Các lưu ý không thể bỏ qua:

- Truyền mật khẩu qua **HTTPS/TLS**, không đưa vào URL hoặc log.
- Dùng thư viện password hashing đáng tin cậy, không tự viết phép so sánh chuỗi hash.
- Mỗi mật khẩu có **salt ngẫu nhiên riêng** được thư viện tạo; salt được phép lưu cùng hash.
- Với Argon2id, điều chỉnh bộ nhớ, thời gian và mức song song theo tài nguyên thực; với scrypt, bcrypt hoặc PBKDF2, chọn tham số chi phí phù hợp hạ tầng.
- Khi thay tham số hoặc thuật toán, chỉ **rehash từ mật khẩu người dùng nhập sau khi xác minh thành công**; việc thay đổi hash không được làm thay đổi quy tắc Unicode của tài khoản ngoài ý muốn.
- Rate limiting, MFA, quản lý phiên và bảo vệ bản sao lưu hash vẫn cần thiết; Unicode không thay thế những lớp bảo vệ này.

## 6. Ví dụ Python: chuẩn hóa NFC trước khi dùng Argon2id

Ví dụ dùng thư viện `argon2-cffi` cùng thư viện chuẩn `unicodedata`. `PasswordHasher` nhận chuỗi Python và thực hiện mã hóa UTF-8 khi hash/xác minh. Ứng dụng định nghĩa một điểm chuẩn hóa duy nhất để tránh đăng ký và đăng nhập xử lý khác nhau.

```python
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Đây là cấu hình minh họa: phải kiểm thử tải và ngân sách bộ nhớ thực tế.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
)

MAX_PASSWORD_UTF8_BYTES = 1024  # Giới hạn tài nguyên ở mức ứng dụng


def prepare_password(raw_password: str) -> str:
    if not isinstance(raw_password, str):
        raise TypeError("Password must be a string")

    normalized = unicodedata.normalize("NFC", raw_password)

    # encode còn kiểm tra các chuỗi không phải Unicode scalar hợp lệ.
    password_bytes = normalized.encode("utf-8")
    if len(password_bytes) > MAX_PASSWORD_UTF8_BYTES:
        raise ValueError("Password is too long")

    # Không trim, không casefold, không cắt ký tự hoặc byte.
    return normalized


def hash_for_registration(password: str) -> str:
    prepared = prepare_password(password)
    # Salt ngẫu nhiên và các tham số nằm trong chuỗi hash do thư viện tạo.
    return hasher.hash(prepared)


def verify_for_login(candidate: str, stored_hash: str) -> bool:
    try:
        prepared = prepare_password(candidate)
        return hasher.verify(stored_hash, prepared)
    except (
        UnicodeError,
        ValueError,
        VerifyMismatchError,
        VerificationError,
        InvalidHashError,
    ):
        return False


composed = "café"
decomposed = "cafe" + chr(0x0301)
stored_hash = hash_for_registration(composed)

assert verify_for_login(decomposed, stored_hash)
assert not verify_for_login("cafe", stored_hash)
```

Ý nghĩa của ví dụ:

- `café` dựng sẵn và `cafe` kèm dấu sắc kết hợp được NFC đưa về cùng dạng, nên xác minh thành công.
- `cafe` không có dấu vẫn là mật khẩu khác và bị từ chối.
- Hàm kiểm tra từ chối đầu vào quá dài hoặc không thể mã hóa UTF-8 đúng cách; không có cắt ngầm.
- Hash lưu ở CSDL là kết quả Argon2id có salt và chi phí, **không lưu mật khẩu chuẩn hóa ở dạng rõ**.
- Giá trị `memory_cost=65536` thể hiện chi phí bộ nhớ khoảng 64 MiB cho một lần tính; đây không phải khuyến nghị duy nhất cho mọi hệ thống. Cần đo cả mức đồng thời để tránh cạn RAM.

Ví dụ chưa trình bày đầy đủ kiểm tra mật khẩu phổ biến, quy tắc độ dài tối thiểu, kết nối CSDL, chống liệt kê tài khoản và quản lý phiên. Trong ứng dụng thật, hãy xử lý lỗi xác thực bằng thông báo chung, ghi log sự kiện đã lọc bí mật và lưu **phiên bản chính sách tiền xử lý** nếu có nhiều đời tài khoản. Không log `password`, `prepared` hay `password_bytes`.

## 7. Duy trì tương thích khi đổi chính sách Unicode

Đây là vấn đề dễ bị bỏ sót khi một hệ thống đang hoạt động mới bổ sung Unicode hoặc chuẩn hóa NFC.

Giả sử có ba thế hệ tài khoản:

| Thế hệ | Cách xử lý trước khi hash | Rủi ro khi đổi sang NFC |
| --- | --- | --- |
| **Legacy-ASCII** | Chỉ chấp nhận ASCII, hash các byte trước đây | Hầu hết mật khẩu ASCII giữ nguyên, nhưng vẫn phải xác minh theo định dạng hash cũ |
| **Legacy-UTF8-raw** | Chấp nhận Unicode và hash byte UTF-8 không chuẩn hóa | Cùng chữ nhìn thấy có thể lưu bằng byte khác; đổi đột ngột cách xác minh có thể khóa tài khoản |
| **NFC-v1** | Chuẩn hóa NFC, rồi mã hóa UTF-8 để hash | Có thể xác minh ổn định khi mọi dịch vụ dùng cùng phiên bản và quy tắc |

### Quy trình chuyển đổi an toàn

1. **Lưu/nhận diện phiên bản xử lý của từng bản ghi**, chẳng hạn `password_input_policy = "utf8-raw-v1"` hoặc `"nfc-v1"`, ngoài các thông tin về thuật toán hash. Không dùng cách suy đoán từ việc mật khẩu trông như tiếng Việt.
2. **Xác minh theo chính sách gốc** của bản ghi. Nếu bản ghi từng hash UTF-8 nguyên bản, hãy kiểm tra chính xác theo cơ chế cũ trước; không tự thay sang NFC.
3. **Sau khi xác minh thành công**, chuẩn hóa mật khẩu người dùng vừa cung cấp theo chính sách mới, tạo hash mới với salt riêng và cấu hình Argon2id phù hợp.
4. **Cập nhật có điều kiện** bản ghi hash và phiên bản chính sách trong cùng giao dịch, bảo đảm không ghi đè mật khẩu vừa được thay đổi ở nơi khác.
5. Nếu không thể xác minh an toàn do format lỗi, thiếu thông tin hoặc thư viện cũ không còn dùng được, cung cấp **quy trình đặt lại mật khẩu có kiểm soát**.

Không nên triển khai kiểu “nếu sai với NFC thì thử thêm nhiều phép chuyển chữ, xóa dấu, đổi chữ hoa và cắt khoảng trắng” để tăng tỷ lệ đăng nhập thành công. Cách đó có thể tạo nhiều đầu vào khác nhau cùng mở khóa một tài khoản, làm giảm tính chính xác và khó kiểm toán chính sách xác thực.

**Nâng cấp tham số hash** và **đổi quy tắc chuẩn hóa** là hai thay đổi riêng. Một tài khoản có thể dùng Argon2id mới nhưng chính sách Unicode cũ, hoặc ngược lại. Dữ liệu metadata cần đủ để hệ thống biết chính xác cách xác minh.

### Đồng bộ trên các nền tảng

Ứng dụng web, mobile, dịch vụ xác thực và tác vụ nền phải dùng cùng chính sách. Tránh chuẩn hóa một lần ở frontend rồi để backend chuẩn hóa theo quy tắc khác; phía backend nên là nơi áp dụng chính sách quyết định. Nếu nhiều ngôn ngữ lập trình hoặc phiên bản runtime cùng xử lý xác minh, hãy dùng **bộ test Unicode cố định** và quản lý phiên bản thư viện chuẩn hóa để phát hiện khác biệt do thay đổi bảng Unicode.

## 8. Những rủi ro giao diện và bảo mật cần xem xét

Unicode có một số đặc điểm ảnh hưởng đến khả năng sử dụng mật khẩu:

| Tình huống | Điều có thể xảy ra | Cách xử lý |
| --- | --- | --- |
| Ký tự có dấu dạng dựng sẵn hoặc kết hợp | Hiển thị giống nhưng byte gốc khác | Áp dụng NFC nhất quán nếu đó là chính sách được chọn |
| Ký tự nhìn gần giống giữa bảng chữ cái, ví dụ `a` Latin và `а` Cyrillic | Người dùng khó nhận biết nhưng là các code point khác | Không tự gộp khi xác minh; cung cấp hiển thị/nhập liệu đáng tin cậy |
| Ký tự vô hình, ký tự điều khiển hoặc hướng chữ từ phải sang trái | Khó nhìn, sao chép hoặc sửa mật khẩu | Thiết kế giao diện cho phép paste, hiển thị mật khẩu có kiểm soát và thông báo quy tắc rõ ràng |
| Emoji hoặc ký tự ngoài BMP | Frontend đếm UTF-16 khác backend đếm code point | Dùng kiểm tra độ dài nhất quán; không chặn chỉ vì bộ đếm UI khác |
| Khoảng trắng đầu/cuối | Một framework tự trim làm lệch mật khẩu | Tránh tự trim; xác minh đúng chuỗi theo chính sách |
| Chuỗi Unicode dài vượt giới hạn byte | Một số API, DB, thư viện có thể từ chối hoặc cắt ngầm | Kiểm tra đầu vào ở backend và trả lỗi rõ ràng |
| CSDL hoặc log dùng encoding sai | Dữ liệu hỏng, lộ bí mật hoặc xác minh thất bại | Sử dụng đường truyền/encoding Unicode thích hợp, không ghi mật khẩu vào log |

**Ký tự nhìn giống** và **ký tự vô hình** còn có thể bị kẻ tấn công dùng trong tên tài khoản hoặc nội dung lừa đảo. Tuy nhiên, không nên lấy các quy tắc chống nhầm tên định danh áp đặt nguyên xi vào mật khẩu. Với tên đăng nhập, việc ngăn hai định danh nhìn giống nhau có thể là yêu cầu nghiệp vụ; với mật khẩu, ưu tiên là xác minh chính xác bí mật mà người dùng đã đăng ký.

Khả năng sử dụng có ý nghĩa bảo mật: nếu người dùng không thể nhập lại passphrase Unicode trên một bàn phím khác, họ có thể liên tục đặt lại mật khẩu hoặc chuyển sang mật khẩu ngắn, phổ biến. Nên hỗ trợ password manager, sao chép/dán và cách hiển thị kiểm tra đầu vào với quyền riêng tư thích hợp, đồng thời cho phép người dùng đặt mật khẩu mới thông qua một luồng khôi phục an toàn.

## 9. Thực hành kiểm thử luồng Unicode từ đầu tới cuối

Khi kiểm thử, không cần dùng mật khẩu người dùng thực. Hãy dùng tài khoản thử nghiệm và giá trị giả lập, rồi xác nhận đăng ký, đăng nhập, đổi mật khẩu và khôi phục đều đi qua cùng chính sách.

| Mẫu đầu vào thử nghiệm | Mục đích | Kỳ vọng với chính sách NFC minh họa |
| --- | --- | --- |
| `MatKhauAnToan_2026` | Kiểm tra ASCII thông thường | Đăng ký và xác minh đúng |
| `Mật khẩu tiếng Việt có dấu` | Kiểm tra tiếng Việt, dấu và khoảng trắng | Chấp nhận nếu đáp ứng quy tắc độ dài/chính sách |
| `café` và `cafe` + dấu sắc kết hợp | Kiểm tra canonical equivalence | Sau NFC, xác minh như nhau |
| `cafe` không dấu so với `café` | Kiểm tra không tự xóa dấu | Phải là mật khẩu khác |
| ` MatKhau ` và `MatKhau` | Kiểm tra không tự trim | Phải là mật khẩu khác |
| `ABC` và `abc` | Kiểm tra phân biệt chữ hoa/chữ thường | Phải là mật khẩu khác |
| `🔐` hoặc emoji nhiều code point trong passphrase | Kiểm tra UTF-8 và bộ đếm độ dài | Không lỗi hoặc cắt ngầm; độ dài theo chính sách |
| Mật khẩu vượt giới hạn byte UTF-8 | Kiểm tra phòng ngừa cạn tài nguyên | Từ chối có kiểm soát, không lưu hash bị cắt |
| Hash cũ không chuẩn hóa và hash mới NFC | Kiểm tra chuyển đổi phiên bản | Xác minh đúng chính sách của bản ghi, chuyển đổi sau đăng nhập hợp lệ |

Ngoài kiểm thử chức năng, cần đánh giá các đường đi dữ liệu:

- Frontend gửi mật khẩu đúng nguyên bản qua HTTPS, không tự chuyển chữ hoặc cắt.
- Backend chuẩn hóa và kiểm tra theo chính sách thống nhất, không phụ thuộc ngôn ngữ giao diện.
- Thư viện hash nhận đúng chuỗi/byte UTF-8 và tự sinh salt riêng; xác minh trả kết quả đúng.
- Thao tác đổi mật khẩu tạo hash mới; không ghi mật khẩu thô hoặc chuẩn hóa vào bảng dữ liệu, log hay thông báo lỗi.
- Cơ chế đăng nhập thất bại, rate limiting và MFA hoạt động như nhau với Unicode và ASCII.
- Bản backup chứa hash và metadata cần thiết để khôi phục xác minh, nhưng không chứa mật khẩu bản rõ hoặc khóa/pepper không được phép nằm chung.
- Dịch vụ xác thực chạy trên các nền tảng và phiên bản khác nhau vượt qua cùng tập ca kiểm thử.

## 10. Bài tập tình huống

### Tình huống A — Hai thiết bị gõ cùng chữ

Một người dùng đăng ký bằng `café` dựng sẵn, sau đó đăng nhập trên thiết bị gửi `e` + dấu sắc kết hợp. Giao diện trông giống nhau nhưng xác minh thất bại.

**Câu hỏi:** Nguyên nhân có thể là gì và cần thay đổi ở đâu?

**Gợi ý:** Hai dãy mã/byte khác nhau. Có thể áp dụng NFC ở backend **trước hash và verify** nếu hệ thống lựa chọn chính sách này. Cần xem xét khả năng tương thích với hash đã tồn tại trước khi thay đổi.

### Tình huống B — Mật khẩu bị cắt ở 72 byte

Một ứng dụng cho phép passphrase tiếng Việt dài, nhưng đang dùng một phiên bản bcrypt xử lý tối đa 72 byte. Hai chuỗi khác nhau chỉ ở phần sau byte thứ 72 đều được xác minh thành công.

**Câu hỏi:** Vấn đề nằm ở đâu?

**Gợi ý:** Giới hạn đầu vào được tính theo byte; ứng dụng đã cho phép cắt ngầm, khiến hai chuỗi khác nhau trở thành tương đương. Cần ngăn cắt ngầm, kiểm soát hành vi thư viện và cân nhắc chuyển sang Argon2id với kế hoạch tương thích/rehash.

### Tình huống C — `trim()` ở giao diện

Một người dùng đăng ký passphrase có dấu cách ở cuối nhưng đăng nhập thất bại trên ứng dụng mobile vốn tự gọi `trim()`.

**Câu hỏi:** Có nên “sửa” ở backend bằng cách bỏ tất cả khoảng trắng?

**Gợi ý:** Không. Điều đó có thể thay đổi ý nghĩa mật khẩu của nhiều người. Cần bỏ bước trim ngoài chính sách, thống nhất hành vi toàn bộ client/backend và kiểm tra kế hoạch xử lý những tài khoản đã chịu ảnh hưởng.

### Tình huống D — Nâng cấp nhưng quên hash cũ

Hệ thống chuyển từ UTF-8 không chuẩn hóa sang NFC và đồng thời thay PBKDF2 bằng Argon2id. Sau khi phát hành, một số tài khoản cũ không đăng nhập được.

**Câu hỏi:** Vì sao không nên đoán nguyên nhân chỉ là đổi thuật toán?

**Gợi ý:** Có **hai thay đổi độc lập**: thuật toán hash và cách tiền xử lý đầu vào. Phải xác định policy cũ của từng bản ghi, verify theo chính sách gốc, rồi rehash từ mật khẩu vừa nhập theo chính sách mới sau khi xác minh thành công.

### Tình huống E — Unicode có bảo đảm mật khẩu mạnh?

Một người dùng chọn tên riêng tiếng Việt có dấu làm mật khẩu, còn người khác dùng 20 ký tự được sinh ngẫu nhiên và lưu trong password manager.

**Câu hỏi:** Mật khẩu Unicode có dấu có mặc nhiên mạnh hơn?

**Gợi ý:** Không. Độ khó đoán phụ thuộc quy trình tạo và phân bố ứng viên, không phải việc chuỗi chứa ký tự ngoài ASCII. Password hashing tốt, salt riêng, tham số chi phí phù hợp và chính sách mật khẩu mạnh đều cần thiết.

## 11. Ghi nhớ khi triển khai

Cho phép Unicode là một lựa chọn tốt cho **khả năng sử dụng và tính bao trùm ngôn ngữ**, nhưng đòi hỏi hệ thống phải xác định rõ **dạng chuẩn hóa**, **cách mã hóa UTF-8**, **đơn vị giới hạn độ dài** và **quy trình tương thích với mật khẩu đã lưu**. Với chính sách minh họa NFC, đăng ký và đăng nhập đều chuẩn hóa bằng NFC rồi mới gọi Argon2id; hệ thống giữ nguyên chữ hoa/thường, dấu và khoảng trắng có ý nghĩa, không tự cắt đầu vào.

Unicode không tự làm mật khẩu trở nên khó đoán và cũng không thay thế password hashing. Một dịch vụ đăng nhập an toàn kết hợp mật khẩu hoặc passphrase đủ khó đoán, thuật toán Argon2id/bcrypt/scrypt/PBKDF2 được cấu hình phù hợp, salt riêng, nâng cấp hash có kiểm soát, bảo vệ dữ liệu backup và các cơ chế phòng thủ trực tuyến như giới hạn tốc độ cùng MFA. Quan trọng nhất là **người dùng nhập cùng một bí mật phải được xác minh nhất quán trên mọi thiết bị**, mà không vô tình đồng nhất những mật khẩu vốn khác nhau.
