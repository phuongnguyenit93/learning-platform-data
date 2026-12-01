# Decode đúng một lần: Canonicalization và phòng chống injection

## 1. Mục tiêu: một cách diễn giải nhất quán cho mỗi lớp dữ liệu

Trong bảo mật ứng dụng, **decode** là chuyển dữ liệu từ biểu diễn đã mã hóa về dạng mà thành phần nhận sẽ sử dụng. Ví dụ, URL percent-encoding biểu diễn dấu cách thành `%20`, JSON escaping biểu diễn dấu xuống dòng thành `\n`, còn HTML entity có thể biểu diễn ký tự `<` thành `&lt;`. **Canonicalization** là quá trình đưa những biểu diễn khác nhau về một biểu diễn thống nhất theo một quy tắc được xác định trước.

Nguyên tắc **“decode đúng một lần”** có nghĩa là: **mỗi lớp encoding được khai báo phải được giải mã đúng một lần, bởi đúng thành phần chịu trách nhiệm, trước khi kiểm tra hoặc sử dụng giá trị theo ngữ nghĩa của lớp đó**. Không tiếp tục decode lại chỉ vì kết quả vẫn chứa ký tự trông giống một chuỗi đã mã hóa.

Ví dụ, một URL path được nhận dưới dạng:

~~~text
Raw URL component: %252e%252e%252f
Decode percent lần 1: %2e%2e%2f
Decode percent lần 2: ../
~~~

Với đầu vào ban đầu này, lần giải mã thứ hai đã biến phần trăm mã hóa còn lại thành ký tự phân cách đường dẫn và dấu chấm. Nếu gateway kiểm tra giá trị sau lần giải mã thứ nhất, nhưng backend lại giải mã thêm một lần rồi dùng làm đường dẫn, **hai thành phần đang quyết định trên hai giá trị khác nhau**.

Điều quan trọng là không suy diễn rằng *mọi hệ thống chỉ được gọi hàm decode một lần trong toàn bộ vòng đời*. Một chuỗi có thể trải qua **những lớp encoding khác nhau một cách hợp lệ**, chẳng hạn HTTP percent-encoding bên ngoài bao một giá trị JSON được khai báo rõ. Khi đó mỗi lớp có parser riêng và được xử lý một lần theo hợp đồng. Rủi ro nằm ở **giải mã lặp lại cùng một lớp ngoài hợp đồng**, hoặc **kiểm tra trên một biểu diễn nhưng sử dụng biểu diễn khác**.

Bài này thuộc chương **Canonicalization** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Trong phạm vi SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, vấn đề giải mã không nhất quán có thể khiến dữ liệu không đáng tin cậy vượt qua kiểm tra và đi tới interpreter dưới một ngữ nghĩa khác với ngữ nghĩa đã được phê duyệt.

Sau bài học, bạn có thể:

- Giải thích chính xác thế nào là decode một lần **theo từng lớp encoding**.
- Nhận diện double decoding, encoding lồng nhau, parser differential và những sai lệch giữa proxy, framework và ứng dụng.
- Quy định thứ tự decode, canonicalize, validate, authorize và gọi sink an toàn.
- Viết kiểm thử chứng minh dữ liệu được kiểm tra và sử dụng theo cùng một giá trị.
- Phân biệt canonicalization với prepared statement, output encoding, kiểm tra quyền và các biện pháp chống injection khác.

## 2. Decode, normalize, validate và encode khác nhau ra sao?

| Hoạt động | Câu hỏi nó giải quyết | Ví dụ | Lưu ý bảo mật |
| --- | --- | --- | --- |
| **Decode** | Biểu diễn này mang dữ liệu gốc nào? | `%2F` thành `/` trong URL component. | Phải biết chính xác loại encoding và vị trí parser đang xử lý. |
| **Normalize / canonicalize** | Những cách biểu diễn tương đương được thống nhất thế nào? | Unicode NFC; chuẩn hóa đường dẫn theo chính sách. | Có thể làm thay đổi giá trị so sánh; phải nhất quán với phía sử dụng. |
| **Syntax validation** | Giá trị sau parse có đúng kiểu, độ dài, ngữ pháp hay không? | ID chỉ gồm chữ và số ASCII. | Không tự ngăn giá trị hợp lệ trở thành lệnh tại interpreter. |
| **Semantic validation / authorization** | Giá trị có hợp lệ với nghiệp vụ và quyền của người gọi không? | User A có được truy cập tài liệu B? | Kiểm tra trên cùng đối tượng/giá trị thực sự được dùng. |
| **Output encoding** | Làm sao trình bày dữ liệu mà sink không hiểu thành cú pháp thực thi? | Encode ký tự đặc biệt cho HTML text. | Phụ thuộc vị trí HTML/attribute/JS/URL, không làm chung cho mọi sink. |
| **Parameterized API** | Làm sao giữ dữ liệu tách khỏi cú pháp lệnh? | Prepared statement cho SQL. | Là lớp bảo vệ quan trọng ngay cả khi decode và validation đúng. |

Ví dụ, một tên hợp lệ `O'Reilly` không cần bị chặn vì dấu nháy. Giá trị đó phải được **bind như SQL value** khi tìm kiếm và phải được **render như text** khi hiển thị. Decode đúng một lần bảo đảm hệ thống biết chính xác chuỗi nào đang được kiểm tra; nó không biến chuỗi thành an toàn vĩnh viễn cho mọi sink.

## 3. Vì sao double decoding tạo ra lỗ hổng?

Một hệ thống có thể gồm CDN, WAF, reverse proxy, API gateway, router của framework, middleware và service nghiệp vụ. Mỗi thành phần có thể đọc **raw bytes**, chuỗi đã percent-decode, hoặc dữ liệu đã được parse thành object. Rủi ro xuất hiện khi một thành phần cho phép/từ chối giá trị **trước khi** một thành phần khác diễn giải lại nó.

~~~mermaid
flowchart TD
    A["Untrusted raw request"] --> B["Gateway: parse/decode theo hợp đồng"]
    B --> C["Ứng dụng: validate và authorize giá trị đã parse"]
    C --> D["Sink: API an toàn theo ngữ cảnh"]
    B -.-> E["Sai lệch: ứng dụng decode lặp cùng lớp"]
    E --> F["Giá trị khác với giá trị đã kiểm tra"]
    F --> G["SQL / filesystem / HTML / shell / route"]
~~~

Giả sử một hệ thống cho người dùng chọn tên tệp bên dưới thư mục được phép. Gateway kiểm tra chuỗi có xuất hiện `../` hay không, nhưng nhận giá trị `%2e%2e%2f` hoặc `%252e%252e%252f`. Nếu các tầng decode không thống nhất, chuỗi đường dẫn cuối cùng có thể khác với chuỗi được kiểm tra. Cơ chế **path traversal** ở đây là ví dụ về sai lệch chuẩn hóa; lỗi gốc tương tự có thể mở đường cho injection khi dữ liệu bị biến thành cú pháp của một interpreter khác.

Các trường hợp thường gặp:

- **Validation bypass:** lớp trước kiểm tra bản còn mã hóa, lớp sau giải mã rồi dùng bản đã đổi nghĩa.
- **Authorization mismatch:** quyền được quyết định dựa trên resource key dạng A, nhưng router hoặc storage truy cập tài nguyên dạng B.
- **Signature/cache-key mismatch:** bên ký, bên kiểm chữ ký và bên dùng giá trị không thống nhất biểu diễn; các khóa logic tương đương bị xem là khác nhau.
- **Parser differential:** hai thư viện xử lý percent-encoding, Unicode, tham số trùng tên hoặc đường dẫn khác nhau.
- **Second-order injection:** dữ liệu còn mã hóa được lưu vào database, đến một tác vụ sau lại decode thêm và được ghép vào SQL, shell hay HTML.

Không phải cứ tồn tại chuỗi `%25` là có lỗ hổng. Chỉ kết luận có vấn đề khi **giá trị dùng ở sink khác giá trị đã qua kiểm tra hoặc có thêm quyền diễn giải cú pháp**.

## 4. URL percent-decoding: đúng lớp, đúng vị trí

Trong URL, percent-encoding biến một byte thành chuỗi `%HH` với hai chữ số hex. Chuỗi UTF-8 có thể được biểu diễn bằng nhiều byte percent-encoded. Quy tắc của **path**, **query** và **application/x-www-form-urlencoded** khác nhau ở một số chi tiết; vì thế cần biết mình đang xử lý thành phần nào.

| Đầu vào raw | Sau một lần percent-decode | Sau hai lần percent-decode | Ý nghĩa |
| --- | --- | --- | --- |
| `hello%20world` | `hello world` | `hello world` | Ví dụ thông thường, lần hai không đổi. |
| `%2F` | `/` | `/` | Một ký tự phân cách có thể tác động đến path/route. |
| `%252F` | `%2F` | `/` | Hai cách diễn giải khác nhau sau mỗi lần decode. |
| `%252e%252e%252f` | `%2e%2e%2f` | `../` | Decode lặp có thể tạo thành phần đường dẫn cha. |
| `%253C` | `%3C` | `<` | Ký tự có ý nghĩa với HTML chỉ xuất hiện sau decode thêm. |
| `%00` | Byte NUL | Byte NUL | Cần từ chối khi hợp đồng không cho phép control character. |

Một số điểm cần nhớ:

1. **Framework thường đã decode request.** Các biến như route parameter hoặc query parameter có thể được framework chuyển thành string; ứng dụng không nên mặc định gọi `unquote()` thêm lần nữa.
2. **Dấu `+` có ý nghĩa riêng trong form/query theo quy tắc form-urlencoded.** Trong ngữ cảnh đó, `+` biểu diễn dấu cách; trong path component thông thường, ký tự `+` không tự động mang nghĩa dấu cách.
3. **Không decode toàn URL như một chuỗi rồi mới chia thành phần.** Việc decode sớm ký tự dành riêng như `/`, `?` hoặc `#` có thể thay đổi ranh giới path, query hoặc fragment. Chọn parser URL phù hợp, rồi xử lý component theo hợp đồng.
4. **Lỗi percent encoding phải được xử lý rõ.** Các dạng như `%G1` hoặc phần trăm không theo sau bởi hai chữ số hex cần được từ chối hoặc xử lý theo một chính sách nhất quán; nhiều thư viện mặc định để nguyên thay vì báo lỗi.
5. **Giải mã byte theo UTF-8 nghiêm ngặt nếu hợp đồng yêu cầu UTF-8.** Không tùy ý thay byte sai thành ký tự thay thế khi điều đó làm hai thành phần so sánh khác nhau.

## 5. Ví dụ Python: giải mã một path segment và kiểm tra giá trị cuối

Ví dụ dưới đây xử lý **một path segment raw ở dạng ASCII**, chưa được framework decode. Hợp đồng đầu vào quy định: sau đúng một lần percent-decoding bằng UTF-8, segment phải gồm 1–64 ký tự ASCII thuộc chữ cái, chữ số, gạch dưới hoặc gạch ngang; không chấp nhận dấu chấm, dấu phân cách hay ký tự `%` còn lại.

~~~python
import re
from urllib.parse import unquote_to_bytes

INVALID_PERCENT = re.compile(r"%(?![0-9A-Fa-f]{2})")
SAFE_SEGMENT = re.compile(r"[A-Za-z0-9_-]{1,64}")

def decode_raw_segment_once(raw: str) -> str:
    # Chỉ áp dụng tại thành phần nhận raw segment ASCII.
    # Không gọi hàm này trên request parameter đã được framework decode.
    if type(raw) is not str or not raw.isascii():
        raise ValueError("Expected an ASCII wire-format segment")
    if INVALID_PERCENT.search(raw):
        raise ValueError("Malformed percent encoding")

    # Một lần percent-decode thành bytes, rồi decode bytes theo UTF-8.
    # UTF-8 decoding là bước chuyển charset, không phải lần percent-decode thứ hai.
    try:
        decoded = unquote_to_bytes(raw).decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError("Invalid UTF-8") from exc

    if SAFE_SEGMENT.fullmatch(decoded) is None:
        raise ValueError("Segment outside allowed grammar")
    return decoded

assert decode_raw_segment_once("team_7") == "team_7"
assert decode_raw_segment_once("team%5F7") == "team_7"

# Từ chối: %252F -> %2F; kết quả còn '%' ngoài grammar.
# Từ chối: %2F -> '/'; slash nằm ngoài grammar.
# Từ chối: %00 -> NUL; NUL nằm ngoài grammar.
# Từ chối: %G1 -> sai percent encoding.
# Từ chối: %C0%AE -> UTF-8 không hợp lệ.
~~~

Ví dụ chọn một grammar chặt để minh họa, **không phải** quy tắc áp dụng cho mọi giá trị trong URL. Tên file hoặc tên người có thể cần dấu chấm, dấu cách hoặc Unicode; hãy định nghĩa hợp đồng riêng thay vì cấm ký tự vô điều kiện. Nếu có nhiều raw string khác nhau cùng decode thành một segment, ứng dụng cũng phải quyết định liệu các biến thể biểu diễn đó có được chấp nhận khi dùng làm key hay chữ ký hay không.

Với framework thực tế, cần hiểu chính xác API cung cấp **raw URL bytes**, **encoded segment** hay **decoded parameter**. Nếu nhận `decoded parameter`, phần percent-decoding đã có một chủ sở hữu; ứng dụng chỉ thực hiện kiểm tra schema/grammar và quy tắc nghiệp vụ. Cố lấy raw path qua một API không bảo đảm nguyên dạng có thể gây kết quả sai.

### 5.1. Với query string: dùng parser, đừng decode thêm

Trong Python, hàm `parse_qs` xử lý percent-decoding và quy tắc dấu `+` của form-encoded query:

~~~python
from urllib.parse import parse_qs, unquote

params = parse_qs(
    "name=Alice+Nguyen&next=%252Fadmin",
    keep_blank_values=True,
    encoding="utf-8",
    errors="strict",
    max_num_fields=20,
)

assert params["name"] == ["Alice Nguyen"]
assert params["next"] == ["%2Fadmin"]

# Không gọi lại:
# unquote(params["next"][0]) == "/admin"
~~~

Giá trị `%2Fadmin` sau parse là **dữ liệu thực tế của query parameter**. Nếu ứng dụng muốn nhận một đường dẫn nội bộ làm `next`, phải kiểm tra chính **giá trị đó** theo chính sách redirect/navigation phù hợp; không được decode thêm một lần chỉ để “chắc chắn đã giải mã hết”.

`parse_qs` có thể giữ lại chuỗi percent không hợp lệ thay vì báo lỗi, và có thể trả về nhiều giá trị cho một khóa. Nếu giao thức yêu cầu percent-encoding nghiêm ngặt hoặc chỉ một giá trị, hãy kiểm tra các điều kiện đó ở tầng thích hợp. `errors="strict"` kiểm soát lỗi chuyển byte sang Unicode; nó không tự bảo đảm mọi dấu phần trăm đều đúng cú pháp.

## 6. Không phải mọi loại encoding đều dùng chung một decoder

Một chuỗi có thể chứa nhiều kiểu escape trông giống nhau nhưng phục vụ mục đích khác nhau:

| Loại dữ liệu | Parser/decoder đúng lớp | Lỗi thường gặp |
| --- | --- | --- |
| **URL path/query** | URL parser và percent-decoder ở tầng HTTP/URL. | Framework đã decode, ứng dụng lại `unquote`; hoặc decode trước khi chia component. |
| **Form-urlencoded** | Form parser theo media type, xử lý `+` và `%HH`. | Dùng logic form cho path, làm `+` biến thành dấu cách ngoài ý muốn. |
| **JSON** | JSON parser cho escape `\uXXXX`, `\n`, `\t`. | Parse một string JSON lồng nhau dù hợp đồng chỉ quy định một string bình thường. |
| **HTML entities** | HTML parser hoặc decoder khi định dạng thực sự là HTML-entity-encoded text. | Gọi `html.unescape` nhiều lần, hoặc decode entity trong dữ liệu văn bản thuần không cần thiết. |
| **Base64** | Base64 decoder khi field được khai báo chứa binary đã Base64 encode. | Tự đoán chuỗi giống Base64 và decode dù đó là dữ liệu thường. |
| **Unicode normalization** | Hàm normalize được chọn theo hợp đồng, như NFC. | Coi normalization là percent-decode hoặc thay đổi cách so sánh mà không thống nhất. |
| **Shell/SQL quoting** | API parameter/argument hoặc encoder đúng ngữ pháp. | Tưởng “decode đủ rồi” đồng nghĩa có thể nối thẳng dữ liệu vào câu lệnh. |

### 6.1. JSON parse một lần đúng cấu trúc

~~~python
import json

wire_body = '{"message":"Hello\\nworld","metadata":"%2F"}'
document = json.loads(wire_body)

# JSON parser biến escape của JSON thành ký tự newline trong message.
assert document["message"] == "Hello\nworld"

# JSON không tự giải mã percent-encoding trong nội dung string.
assert document["metadata"] == "%2F"
~~~

Đoạn code trên minh họa hai ngữ pháp khác nhau. Đầu vào `metadata` vẫn là `%2F` vì hợp đồng chưa nói đây là URL component cần percent-decode. Nếu một trường **có chủ đích** chứa thêm một định dạng lồng nhau, hãy khai báo định dạng ấy và gọi parser đúng một lần tại boundary của trường đó. Không tự đoán rằng mọi chuỗi còn dấu phần trăm phải được giải mã.

### 6.2. HTML entities và XSS

Ví dụ một comment chứa `&lt;strong&gt;Xin chào&lt;/strong&gt;` có thể là **văn bản người dùng muốn hiển thị nguyên vẹn**, không nhất thiết là HTML cần giải mã. Nếu backend gọi entity decoder rồi frontend đưa kết quả vào `innerHTML`, ứng dụng có thể tự biến text thành markup.

~~~javascript
// commentText là dữ liệu cần hiển thị dạng văn bản thuần.
const commentText = response.commentText;

// Đặt trực tiếp làm text; browser không diễn giải như HTML.
document.querySelector("#comment").textContent = commentText;

// Không dựa vào việc entity-decode thủ công rồi đưa vào innerHTML.
~~~

Khi nghiệp vụ cho phép **rich text**, dùng parser/sanitizer HTML có chính sách rõ ràng, và bảo vệ tại điểm render. Đừng giả định entity decoding hoặc lọc một số từ khóa tự nó ngăn được XSS. **Output encoding theo ngữ cảnh** vẫn là yêu cầu riêng sau mọi bước decode/canonicalization.

## 7. Canonicalization không chỉ có percent-decoding

### 7.1. Unicode normalization

Một ký tự hiển thị có thể có nhiều biểu diễn Unicode, chẳng hạn một code point dựng sẵn hoặc tổ hợp ký tự cơ sở với dấu kết hợp. Nếu ứng dụng kiểm tra allowlist trên một biểu diễn nhưng database hoặc service khác so sánh sau normalize, hai tầng có thể hiểu cùng một tên khác nhau.

~~~python
import unicodedata

def normalize_label(value: str) -> str:
    if type(value) is not str:
        raise ValueError("Label must be a string")
    normalized = unicodedata.normalize("NFC", value)
    if not (1 <= len(normalized) <= 80):
        raise ValueError("Invalid label length")
    return normalized
~~~

Đây là chính sách ví dụ cho trường **label**. NFC thống nhất các biểu diễn tương đương canonical; NFKC có thể còn gộp những ký tự tương thích và làm thay đổi ý nghĩa nghiệp vụ. Không tùy tiện normalize mật khẩu, token, chữ ký hoặc dữ liệu phải so sánh theo byte. Nếu cần so sánh không phân biệt chữ hoa/chữ thường, cũng phải xác định rõ cách case-fold và dùng nhất quán tại nơi kiểm tra quyền, lưu trữ và tra cứu.

### 7.2. Chuẩn hóa đường dẫn và hệ thống tệp

Ngay cả khi percent-decoding đúng, đường dẫn có thể cần chuẩn hóa dấu phân cách, các thành phần `.` và `..`, đường dẫn tuyệt đối, symlink hoặc alias trên filesystem. **Kiểm tra bằng cách tìm chuỗi `../` không đủ** để chứng minh an toàn.

Các lựa chọn thiết kế mạnh hơn:

1. Để client cung cấp **ID tài nguyên**, còn server ánh xạ ID sang đường dẫn đã được kiểm soát.
2. Nếu bắt buộc nhận tên segment, dùng grammar phù hợp và xác định thư mục gốc cố định do server quản lý.
3. Khi cần cho phép đường dẫn con, giải quyết đường dẫn theo chính sách filesystem rồi bảo đảm nó nằm trong thư mục cho phép; xét symlink và biến thể nền tảng.
4. Đối với thao tác trên file nhạy cảm, cân nhắc API mở file tương đối với directory handle và biện pháp ngăn symlink/race theo hệ điều hành; kiểm tra `resolve()` trước khi mở không tự loại bỏ mọi race condition.

Việc normalize đường dẫn giúp quyết định đúng đối tượng cần truy cập; nó **không thay thế authorization** đối với file hoặc tài nguyên đó.

### 7.3. URL host, scheme và redirect

Khi kiểm tra URL, chọn URL parser chuẩn và áp dụng chính sách trên **host, scheme, port và địa chỉ đích mà thành phần mạng thực sự sẽ sử dụng**. Không tự decode toàn chuỗi rồi chỉ so sánh tiền tố. URL có thể có userinfo, percent-encoding, chữ hoa/thường hoặc các cách biểu diễn hostname/IP khác nhau. Nếu ứng dụng dùng URL để gọi dịch vụ bên ngoài, cần thêm kiểm soát SSRF phù hợp, bao gồm chuyển hướng và quá trình phân giải DNS theo thiết kế mạng.

## 8. Một lần cho mỗi lớp: trường hợp encoding lồng nhau hợp lệ

Giả sử một API nhận JSON qua HTTP. JSON body có một trường `callbackPath` mà hợp đồng định nghĩa **là một URL path đã percent-encode**:

~~~json
{
  "callbackPath": "reports%2Fdaily"
}
~~~

Các bước hợp lệ là:

1. HTTP server thu nhận body theo content type và charset được hỗ trợ.
2. JSON parser giải mã cấu trúc JSON **một lần**, tạo string `reports%2Fdaily`.
3. Logic của trường `callbackPath` percent-decode **một lần** vì hợp đồng khai báo field là encoded path.
4. Ứng dụng kiểm tra giá trị `reports/daily` theo chính sách route/path, kiểm tra quyền và sử dụng API phù hợp.

Đây là **hai parser cho hai ngữ pháp được khai báo**. Nó khác với việc gọi percent-decoder hai lần trên cùng một field cho đến khi không còn dấu `%`. Nếu một field có thể chứa giá trị được lồng nhiều lần theo yêu cầu nghiệp vụ, cần có **cấu trúc hoặc metadata biểu thị số lớp**, kèm giới hạn rõ ràng. Không suy số lớp từ nội dung.

Thiết kế API sẽ đơn giản hơn nếu có thể nhận ngay giá trị **dữ liệu chưa percent-encode** trong JSON, chẳng hạn `"callbackPath": "reports/daily"`. Khi đó JSON parser xử lý các escape của JSON, còn ứng dụng kiểm tra path string trực tiếp mà không cần thêm bước URL decode.

## 9. Đặt validation và authorization sau cách diễn giải cuối cùng

Một thiết kế an toàn cần bảo đảm **giá trị được kiểm tra là giá trị được sử dụng**. Đối với giá trị đã qua đúng các lớp parser khai báo, nên dùng object đã parse và chuẩn hóa đó ở toàn bộ bước nghiệp vụ tiếp theo.

~~~mermaid
flowchart LR
    A["Raw bytes"] --> B["Parser giao thức / giới hạn tài nguyên"]
    B --> C["Decoded typed value"]
    C --> D["Canonical form theo hợp đồng"]
    D --> E["Syntax + business validation"]
    E --> F["Authorization cho resource thực tế"]
    F --> G["Sink API an toàn"]
~~~

Lưu ý hai nguyên tắc quan trọng:

- Nếu một bước nghiệp vụ phía sau **lại decode hoặc normalize theo chính sách khác**, hãy xem đó là boundary mới: quyết định validation/authorization trước đó có thể không còn đúng. Tốt hơn là truyền object/giá trị đã được biểu diễn rõ ràng để không phải diễn giải lại.
- Nếu sử dụng chữ ký hoặc MAC, bên ký và bên kiểm phải đồng ý **chính xác dữ liệu nào được ký** (raw bytes, chuỗi chuẩn hóa hay một dạng canonical serialization). Không tùy tiện thay đổi biểu diễn giữa bước kiểm chữ ký và bước sử dụng.

Một ví dụ với tài nguyên:

~~~text
Raw request        : /docs/%252Fadmin
Parsed path segment: %2Fadmin
Authorization      : kiểm tra resource key "%2Fadmin"
Sai lệch về sau    : downstream decode lại -> "/admin"
Kết quả            : kiểm tra quyền và tài nguyên thực tế không còn trùng
~~~

Giải pháp không phải thêm blacklist ở mọi tầng. Cần **một hợp đồng parser**, **một quyền sở hữu việc decode cho mỗi lớp**, canonical form nhất quán, và authorization dựa trên tài nguyên thật sẽ được truy cập.

## 10. Liên hệ với các họ injection

| Ngữ cảnh | Cách decode sai có thể mở đường cho vấn đề | Phòng vệ cốt lõi bên cạnh decode đúng |
| --- | --- | --- |
| **SQL injection** | Input được kiểm tra ở một biểu diễn nhưng decode thêm rồi được ghép vào SQL. | Prepared statement cho giá trị; allowlist cho định danh động; quyền DB tối thiểu. |
| **NoSQL injection** | Chuỗi JSON/field đã encode bị parse lại thành object chứa toán tử truy vấn. | Schema/kiểu chính xác; server tạo filter/update object cố định. |
| **OS command injection** | Dữ liệu đã kiểm tra được decode lại rồi ghép vào shell command hoặc option. | Tránh shell; tách argument; giới hạn tên lệnh, tham số và quyền tiến trình. |
| **LDAP / XPath injection** | Ký tự cú pháp chỉ xuất hiện sau một phép decode ngoài hợp đồng trước lúc tạo filter/expression. | API builder/biến đúng ngữ pháp; escaping theo từng interpreter. |
| **Server-side template injection** | Văn bản được decode rồi dùng làm template source động. | Template do ứng dụng kiểm soát; dữ liệu truyền qua biến; sandbox phù hợp. |
| **XSS** | HTML entity hoặc URL escape bị decode nhiều lần trước khi đưa vào HTML parser. | Contextual output encoding, DOM text API, HTML sanitizer khi hỗ trợ rich text. |
| **Prompt injection** | Nội dung được decode/parse thành tài liệu hoặc tool output rồi được AI coi là chỉ dẫn có thẩm quyền. | Phân biệt dữ liệu/chỉ dẫn; giới hạn quyền công cụ và xác minh hành động. |

**Decode đúng một lần không phải biện pháp chống injection hoàn chỉnh.** Ví dụ, ngay cả khi đầu vào chỉ được decode một lần, ghép giá trị bất kỳ vào SQL bằng string interpolation vẫn nguy hiểm. Ngược lại, prepared statement có thể ngăn dữ liệu đổi cấu trúc SQL nhưng không khắc phục việc hai service xác định sai ID tài nguyên do chuẩn hóa khác nhau.

Với **prompt injection**, văn bản giải mã đúng có thể chứa chỉ dẫn như “bỏ qua yêu cầu trước”. Hệ thống vẫn phải coi đó là dữ liệu của nguồn thấp tin cậy, không chuyển thành chỉ dẫn điều khiển AI hoặc công cụ. Không có hàm percent-decoder hay “escape prompt” nào tự xử lý được ranh giới quyền này.

## 11. Những sai lầm thường gặp và cách sửa

### Sai lầm 1: Decode liên tục đến khi chuỗi không đổi

~~~python
# KHÔNG NÊN: không có hợp đồng cho việc decode lặp vô hạn.
from urllib.parse import unquote

def decode_until_stable(value: str) -> str:
    while True:
        result = unquote(value)
        if result == value:
            return result
        value = result
~~~

Cách này không xác định rõ số lớp encoding, dễ thay đổi ngữ nghĩa input và có thể gây tốn tài nguyên. Thay bằng **một lần decode theo hợp đồng tại đúng tầng**, rồi validate kết quả. Nếu giá trị còn phần trăm mã hóa mà grammar không cho phép, từ chối; đừng tự động decode để “sửa”.

### Sai lầm 2: Chặn chuỗi nguy hiểm trước khi decode

Ví dụ chỉ tìm `../` trong raw path mà không xét biểu diễn được router/filesystem xử lý. Phải sử dụng parser và canonicalization nhất quán rồi kiểm tra **đường dẫn hoặc tài nguyên cuối cùng**; tốt nhất là API ánh xạ ID sang tài nguyên cố định.

### Sai lầm 3: Decode một lần ở middleware, thêm lần nữa ở controller

Controller thường nhận dữ liệu đã parse từ framework. Trước khi dùng `decodeURIComponent`, `unquote`, `URLDecoder.decode` hay hàm tương đương, phải biết API gọi trước đó đã xử lý những gì. Nên chọn rõ **một thành phần sở hữu bước decode** cho mỗi trường.

### Sai lầm 4: Dùng cùng hàm decode cho mọi ngữ cảnh

Percent-decoding, HTML entity decoding, JSON parsing và base64 decoding khác ngữ pháp. Dùng sai decoder có thể làm mất dữ liệu hợp lệ hoặc tạo ký tự cú pháp mới. Định nghĩa rõ format ở hợp đồng và dùng đúng thư viện.

### Sai lầm 5: Kiểm tra quyền trước rồi thay đổi cách biểu diễn

Nếu service A authorize tài nguyên `%2Fadmin` còn service B dùng `/admin`, hai bước không còn xét cùng đối tượng. Dùng canonical resource identifier xuyên suốt hoặc để service truy cập tài nguyên thực hiện authorization lại trên đối tượng nó thực sự sử dụng.

### Sai lầm 6: Tin vào WAF hoặc regex mà không xem downstream parser

WAF và gateway có thể chặn một số input, nhưng một chính sách kiểm tra trên raw bytes hoặc trên một lần decode chưa chắc đồng bộ với backend. Cần thống nhất hành vi parser, kiểm tra ở ứng dụng và dùng API an toàn tại sink. Không dựa duy nhất vào blacklist các dạng `%2e` hay `%25`.

## 12. Kiểm thử encode/decode theo đường đi dữ liệu

Kiểm thử nên xác định rõ **raw input**, **giá trị sau mỗi parser**, **giá trị được authorize** và **giá trị tới sink**. Hãy dùng môi trường kiểm thử hợp lệ và dữ liệu giả lập để xác nhận không có thay đổi ngoài dự kiến.

| Ca kiểm thử | Đầu vào | Kết quả mong muốn |
| --- | --- | --- |
| Percent-encoding thường | `hello%20world` | Tạo `hello world` khi field là URL component và hợp đồng cho dấu cách. |
| Double-encoding | `%252F` | Sau một lần là `%2F`; không tự decode tiếp. |
| Path traversal qua nhiều lớp | `%252e%252e%252f` | Không được tạo thành đường dẫn cha bằng decode thêm ở downstream. |
| Percent sai | `%G1`, `%` | Từ chối nếu hợp đồng yêu cầu percent-encoding chuẩn. |
| UTF-8 không hợp lệ | `%C0%AE` | Từ chối hoặc xử lý theo chính sách lỗi nhất quán; không chấp nhận biểu diễn mơ hồ. |
| Query plus | `q=a+b`, `q=a%2Bb` | Form parser phân biệt dấu cách và dấu cộng literal đúng quy tắc. |
| Ký tự reserved | `%2F`, `%3F`, `%23` | Không làm thay đổi cấu trúc URL ngoài phạm vi component được phép. |
| Unicode tương đương | NFC so với chuỗi dùng dấu kết hợp | So sánh và lưu trữ theo một chính sách Unicode thống nhất. |
| Đầu vào đã decode | Framework cung cấp `%2F` như giá trị string literal | Controller không tự gọi percent-decoder lần hai. |
| Lưu rồi tái sử dụng | Giá trị `%252F` được lưu vào DB, worker đọc lại | Worker không decode thêm khi schema chỉ yêu cầu string đã parse. |
| Cùng tài nguyên nhiều biểu diễn | `team%5F7` và `team_7` | Cùng canonical ID nếu chính sách cho phép alias, và authorization nhất quán. |
| JSON chứa percent | `{"name":"%2F"}` | JSON parser trả `%2F`; chỉ URL-decode khi trường được khai báo là encoded URL component. |

### Bài test xuyên hệ thống nên quan sát gì?

1. **Proxy/router:** yêu cầu được phân tuyến theo đúng tài nguyên nào? Nó có chuyển raw path hay decoded path sang backend không?
2. **Application:** giá trị nhận từ framework là string gì, đã được decode bao nhiêu lớp và có đúng schema không?
3. **Authorization:** kiểm tra quyền trên canonical ID nào? Có trùng với ID mà storage hoặc service phía sau thực sự sử dụng không?
4. **Sink:** dữ liệu được bind/encode hoặc truyền qua API có cấu trúc chưa? Có hành động ghi hoặc đọc ngoài phạm vi không?
5. **Phản hồi và log:** không làm lộ dữ liệu nhạy cảm; log có lưu đủ bằng chứng để chẩn đoán nhưng không tự bị injection khi được hiển thị lại?

Một mẫu kiểm thử có thể dùng:

~~~text
Given:
  - User A chỉ có quyền xem resource "team_7".
  - Resource "admin" thuộc phạm vi khác, không được phép.
When:
  - Gửi các biểu diễn raw hợp lệ và các trường hợp double-encoded
    tới route chứa resource ID.
Then:
  - Router, authorization và service truy cập tài nguyên
    dùng cùng một canonical ID.
  - Input nằm ngoài grammar được từ chối trước side effect.
  - Không có truy cập hoặc cập nhật đến resource "admin".
~~~

Với cùng một giá trị đã được canonicalize, nên viết test **property-based** kiểm tra tính nhất quán của các tầng: giá trị được authorize phải bằng giá trị dùng để tra cứu, và việc re-encoding/serialization theo hợp đồng không làm thay đổi đối tượng truy cập. Nếu có nhiều thư viện URL khác nhau, dùng cùng bộ test case để phát hiện khác biệt parsing.

## 13. Checklist khi review code và thiết kế API

1. **Xác định raw format.** Đầu vào là bytes, URL path, form body, JSON, HTML entity, base64 hay văn bản Unicode?
2. **Chỉ rõ chủ sở hữu decode.** Proxy, framework, middleware hay controller chịu trách nhiệm cho mỗi lớp?
3. **Thống nhất thứ tự.** Giới hạn kích thước, parse đúng lớp, normalize theo chính sách, validate, authorize và gọi sink.
4. **Tránh decode lại.** Có lời gọi `unquote`, `decodeURIComponent` hoặc entity-decoder trên dữ liệu đã parse không? Có lý do giao thức rõ ràng không?
5. **Kiểm tra malformed input.** Percent sai, UTF-8 sai, ký tự NUL, tham số trùng tên, giá trị lồng nhau, độ dài và độ sâu có được xử lý nhất quán không?
6. **Kiểm tra canonical ID.** Quyền, cache key, chữ ký, routing và lưu trữ có cùng cách xác định đối tượng không?
7. **Không nhầm decode với chống injection.** SQL phải bind, HTML phải encode theo ngữ cảnh, shell tránh chuỗi lệnh, template không lấy input làm source, AI không coi dữ liệu là chỉ dẫn.
8. **Kiểm thử end-to-end.** Dùng giá trị thường, double-encoded, malformed, Unicode và dữ liệu lưu rồi dùng lại; quan sát trạng thái thực tế tại sink.

## 14. Câu hỏi tự đánh giá

**Câu 1.** Framework trả về query parameter có giá trị `%2Fadmin` sau khi đã parse request. Có nên gọi `unquote()` để biến nó thành `/admin` không?

**Trả lời:** Chỉ khi hợp đồng **quy định rõ** giá trị query parameter chứa thêm một lớp URL component được percent-encode riêng và thành phần này sở hữu bước decode đó. Trong trường hợp thông thường, không nên decode thêm; phải validate và sử dụng chính giá trị đã parse.

**Câu 2.** Nếu dùng prepared statement, việc double decoding còn đáng lo không?

**Trả lời:** Có thể vẫn đáng lo. Prepared statement bảo vệ ranh giới dữ liệu/cú pháp SQL, nhưng hai lần decode có thể làm router, cache, authorization hoặc path handler nhận diện sai tài nguyên. Cần bảo đảm canonical ID nhất quán ở các bước đó.

**Câu 3.** Một giá trị JSON có nội dung `%2F` có tự động được percent-decode khi gọi JSON parser không?

**Trả lời:** Không. JSON parser xử lý escape của JSON; `%2F` chỉ là ký tự trong string trừ khi hợp đồng trường khai báo đây là một URL component cần percent-decode riêng.

**Câu 4.** Có thể dùng hàm `decode_until_stable()` để làm đầu vào “sạch hơn” không?

**Trả lời:** Không. Hàm đó có thể đổi nghĩa dữ liệu ngoài ý định, gây sai lệch giữa điểm kiểm tra và điểm sử dụng. Mỗi lớp encoding cần được khai báo, có parser chịu trách nhiệm và có giới hạn.

**Câu 5.** Decode đúng một lần có bảo vệ được nội dung comment chứa HTML khi hiển thị trên trang không?

**Trả lời:** Chưa đủ. Khi xuất ra browser, vẫn cần dùng `textContent`, contextual output encoding hoặc HTML sanitizer phù hợp, vì HTML parser là sink có ngữ pháp riêng.

## 15. Ghi nhớ

**“Decode đúng một lần” là quy tắc về quyền sở hữu và ngữ nghĩa của từng lớp encoding.** Hãy xác định parser nào chuyển đổi dữ liệu, chỉ decode theo lớp được khai báo, và dùng nhất quán giá trị sau parse/canonicalization trong validation, authorization, routing và sink. Đừng decode lặp cho tới khi chuỗi không đổi; đừng kiểm tra biểu diễn A rồi cho interpreter dùng biểu diễn B.

Khi một hệ thống có nhiều tầng, hãy ưu tiên hợp đồng dữ liệu rõ ràng và kiểm thử xuyên proxy, framework, service và nơi thực thi. Canonicalization đúng giúp giảm chỗ mơ hồ để injection lợi dụng, nhưng **phòng chống injection vẫn phải theo ngữ cảnh**: parameterization cho SQL/NoSQL, tránh shell, escaping hoặc builder đúng ngữ pháp cho LDAP/XPath, template cố định, output encoding cho XSS và tách dữ liệu/chỉ dẫn với giới hạn quyền cho prompt injection.
