# Unicode, chuẩn hóa chuỗi và so sánh không phân biệt hoa thường

Trong một API tích hợp, hai chuỗi **trông giống nhau trên màn hình** vẫn có thể chứa những dãy mã điểm Unicode và byte khác nhau. Ngược lại, một phép so sánh không phân biệt hoa thường có thể biến hai chuỗi ban đầu khác nhau thành **cùng một khóa**. Nếu hệ thống định danh, CRM, kho dữ liệu và ứng dụng phía đối tác dùng quy tắc khác nhau, kết quả có thể là không tìm thấy tài nguyên, tạo tài khoản trùng, gán nhầm quyền hoặc lỗi khi đồng bộ dữ liệu.

Ví dụ, hai tên `café` và `café` có thể được hiển thị gần như không phân biệt được. Chuỗi đầu chứa chữ `é` dựng sẵn; chuỗi sau chứa `e` rồi đến dấu sắc kết hợp. Nếu hệ thống A so sánh byte còn hệ thống B chuẩn hóa Unicode, chúng có thể bất đồng về việc **đây là một tên đăng nhập hay hai tên khác nhau**.

Bài học thuộc chương **Ngữ nghĩa của trường dữ liệu và các trường hợp biên** trong module nền tảng thiết kế API như một hợp đồng giao tiếp giữa các hệ thống. Mục tiêu là xác định chính xác ý nghĩa của dữ liệu chuỗi, chuẩn hóa và so sánh theo từng trường; từ đó bảo đảm tính nhất quán, bảo mật, hiệu năng và khả năng tương thích khi tích hợp qua HTTP/JSON.

Sau bài này, bạn cần biết cách:

- Phân biệt ký tự hiển thị, mã điểm Unicode, byte UTF-8 và đơn vị độ dài.
- Hiểu NFC, NFD, NFKC, NFKD và lựa chọn có chủ đích.
- Phân biệt Unicode case folding với lowercase, collation theo ngôn ngữ và tìm kiếm bỏ dấu.
- Thiết kế canonical key, chỉ mục duy nhất, validation và lỗi hợp đồng.
- Xử lý các trường hợp biên như chữ `ß`, `İ`, dấu tiếng Việt, emoji, ký tự tương tự nhau và các trường bảo mật.
- Viết kiểm thử đủ để client, backend, database và các hệ thống liên quan cùng hiểu một chuỗi theo một quy tắc.

## 1. Unicode, UTF-8 và ý nghĩa của một “ký tự”

**Unicode** gán các mã điểm (code point) cho ký tự và ký hiệu. **UTF-8** mã hóa các mã điểm thành byte để lưu trữ và truyền đi. Một “chữ” người dùng nhìn thấy có thể gồm **nhiều mã điểm**.

~~~text
Hiển thị:          é

Dạng dựng sẵn:     U+00E9
UTF-8:             C3 A9

Dạng tổ hợp:       U+0065 U+0301    (e + dấu sắc kết hợp)
UTF-8:             65 CC 81
~~~

Hai chuỗi trên có thể hiển thị như một chữ `é`, nhưng nếu so sánh theo byte, chúng khác nhau. HTTP truyền byte, nên sự khác biệt này ảnh hưởng đến hash, chữ ký request, dữ liệu lưu, tên tài nguyên và kết quả so khớp.

### Không nhầm code point, byte và grapheme cluster

| Đơn vị | Đo cái gì? | Nơi thường quan tâm |
| --- | --- | --- |
| Byte UTF-8 | Số byte truyền hoặc lưu | Giới hạn payload, database, log |
| Unicode code point | Số mã điểm trong chuỗi | Một số ngôn ngữ lập trình và JSON Schema |
| UTF-16 code unit | Đơn vị mã hóa UTF-16 | `string.length` trong JavaScript |
| Grapheme cluster | Ký tự người dùng nhìn thấy | Giới hạn tên hiển thị, bộ đếm trên UI |

Emoji `👩‍💻` thường hiển thị như một hình, nhưng chứa nhiều mã điểm Unicode. Nếu giao diện giới hạn 30 “ký tự” theo grapheme còn backend giới hạn 30 mã điểm hoặc 30 byte, hai phía có thể đưa ra kết quả khác nhau.

**Hợp đồng API phải nói rõ đơn vị giới hạn độ dài.** Không nên chỉ viết “tối đa 64 ký tự” nếu có thể nhận chuỗi Unicode phức tạp.

### JSON không tự chuẩn hóa Unicode

~~~json
{
  "name1": "é",
  "name2": "e\u0301"
}
~~~

JSON hỗ trợ ký tự Unicode và các escape như `\uXXXX`. Biểu diễn `"\u00E9"` và `"é"` sau parse mang cùng mã điểm `U+00E9`, nhưng `"e\u0301"` chứa dãy mã điểm khác. **Escape trong JSON không phải phép chuẩn hóa Unicode.**

## 2. Bốn dạng chuẩn hóa NFC, NFD, NFKC và NFKD

Unicode định nghĩa các dạng chuẩn hóa (normalization forms) để đưa những dãy mã điểm tương đương về dạng nhất quán.

| Dạng | Ý nghĩa | Đặc trưng |
| --- | --- | --- |
| **NFD** | Canonical Decomposition | Phân rã các ký tự tương đương chuẩn tắc |
| **NFC** | Canonical Decomposition + Composition | Phân rã rồi tái hợp khi có thể |
| **NFKD** | Compatibility Decomposition | Phân rã thêm những tương đương tương thích |
| **NFKC** | Compatibility Decomposition + Composition | Phân rã tương thích rồi tái hợp |

### NFC và NFD: chuẩn hóa tương đương chuẩn tắc

~~~text
Chuỗi A: "café"       (chứa U+00E9)
Chuỗi B: "cafe\u0301"  (chứa U+0065 U+0301)

So sánh mã điểm A == B trước normalize → false
NFC(A) == NFC(B) → true
NFD(A) == NFD(B) → true
~~~

Chữ tiếng Việt có dấu cũng có thể xuất hiện dưới dạng dựng sẵn hoặc dãy ký tự cơ sở cùng dấu kết hợp. Một chính sách **lưu NFC** có thể giúp nhiều ứng dụng trao đổi tên người, tên sản phẩm và mô tả nhất quán hơn.

Tuy vậy, NFC không tự biến hoa thành thường, không xóa khoảng trắng và không bỏ dấu. Nó chỉ xử lý **tương đương Unicode theo quy tắc chuẩn tắc**.

### NFKC và NFKD: tương đương tương thích

~~~text
"①"  → NFKC → "1"
"Ａ"  → NFKC → "A"
"ﬀ"  → NFKC → "ff"
~~~

Đây là những ví dụ về các ký tự có cách trình bày khác nhau nhưng có thể được đưa về một dạng tương thích. Với tìm kiếm hoặc một profile identifier được thiết kế riêng, điều này có thể có ích. Nhưng với mã sản phẩm, tên thương hiệu, tài liệu khoa học hoặc một định danh đã phát hành, **NFKC có thể gộp những giá trị mà nghiệp vụ muốn phân biệt**.

Không nên chuyển từ NFC sang NFKC chỉ vì cho rằng “chuẩn hóa nhiều hơn sẽ tốt hơn”. Đổi phép chuẩn hóa có thể tạo **va chạm khóa duy nhất**, làm thay đổi lookup hoặc gây lỗi dữ liệu đã tồn tại.

### Ví dụ Python

~~~python
import unicodedata

a = "café"
b = "cafe\u0301"

print(a == b)  # False
print(unicodedata.normalize("NFC", a)
      == unicodedata.normalize("NFC", b))  # True

print(unicodedata.normalize("NFKC", "①"))  # "1"
print(unicodedata.normalize("NFKC", "Ａ"))  # "A"
print(unicodedata.unidata_version)         # Phiên bản dữ liệu Unicode
~~~

Mỗi dạng chuẩn hóa là phép biến đổi có định nghĩa cụ thể. Áp dụng lại cùng dạng lên chuỗi đã được chuẩn hóa không làm thay đổi kết quả. Nhưng **không có nghĩa có thể chuẩn hóa bừa bãi mọi field**, đặc biệt khi dữ liệu đang được dùng làm chữ ký số, token hoặc khóa tham chiếu.

## 3. So sánh không phân biệt hoa thường là một quyết định riêng

Có ít nhất bốn nhu cầu rất khác nhau:

1. **ASCII-insensitive:** coi `A` và `a` tương đương, chỉ trong phạm vi chữ Latin ASCII.
2. **Unicode default caseless matching:** sử dụng các quy tắc case folding của Unicode.
3. **Locale-sensitive comparison:** so sánh theo quy tắc một ngôn ngữ/khu vực, ví dụ tiếng Thổ Nhĩ Kỳ.
4. **Tìm kiếm linh hoạt:** có thể bỏ dấu, bỏ một số dấu câu, hỗ trợ từ gần đúng hoặc ranking.

Một endpoint không nên chỉ ghi “không phân biệt hoa thường” rồi để mỗi client tự lựa chọn cách xử lý. **Tên đăng nhập, sắp xếp tên khách hàng và tìm kiếm sản phẩm có thể dùng những quy tắc khác nhau.**

### Chuyển chữ thường không phải full case folding

~~~python
print("Straße".lower())       # "straße"
print("Straße".casefold())    # "strasse"
print("STRASSE".lower())      # "strasse"
print("STRASSE".casefold())   # "strasse"
~~~

Nếu chỉ dùng `lower()`, `Straße` và `STRASSE` vẫn có thể khác nhau. Unicode `casefold()` hướng đến so khớp không phân biệt hoa thường và có thể ánh xạ một ký tự thành nhiều ký tự.

Một ví dụ về chính sách khóa đăng nhập:

~~~python
import unicodedata

def username_key(value: str) -> str:
    nfc = unicodedata.normalize("NFC", value)
    folded = nfc.casefold()
    return unicodedata.normalize("NFC", folded)

assert username_key("Straße") == username_key("STRASSE")
assert username_key("café") == username_key("cafe\u0301")
assert username_key("ma") != username_key("má")
~~~

Đây là **quy tắc ứng dụng minh họa**: NFC → casefold → NFC. Nó không tự thay thế mọi thuật toán so sánh không phân biệt hoa thường theo một chuẩn danh tính đặc thù. Nếu API phải tương thích một tiêu chuẩn/protocol cụ thể, cần tuân thủ đúng profile của tiêu chuẩn đó.

### Không phân biệt chữ hoa không có nghĩa không phân biệt dấu

~~~text
"ma" và "MA"  → có thể cùng case-insensitive key
"má" và "MÁ"  → có thể cùng case-insensitive key
"ma" và "má"  → khác nhau nếu không có quy tắc bỏ dấu riêng
~~~

Tiếng Việt có nhiều cặp từ mà dấu ảnh hưởng đến nghĩa. Không nên bỏ dấu vô điều kiện chỉ để tên đăng nhập “dễ tìm hơn”. Một hệ thống có thể cho tìm kiếm không dấu, nhưng đó là **ngữ nghĩa truy vấn**, không nhất thiết là **ngữ nghĩa định danh**.

## 4. Những trường hợp biên quan trọng: Đức, Thổ Nhĩ Kỳ, Hy Lạp và tiếng Việt

### `ß` trong tiếng Đức

~~~text
"Straße".casefold()    → "strasse"
"STRASSE".casefold()   → "strasse"
~~~

Nếu trước đây đã cấp hai username khác nhau và sau đó đổi sang full casefold, hai tên có thể trở thành **một canonical key**. Đây là thay đổi hợp đồng có khả năng phá tính tương thích.

### `I`, `İ`, `i`, `ı` trong tiếng Thổ Nhĩ Kỳ

~~~python
print("I".casefold())    # "i"
print("İ".casefold())    # "i\u0307" (i + dấu chấm kết hợp)
print("i".casefold())    # "i"
print("ı".casefold())    # "ı"
~~~

Unicode default folding không tương đương quy tắc chuyển chữ theo locale `tr-TR`. Nếu API dùng locale-sensitive comparison, phải định nghĩa ngôn ngữ áp dụng và tránh để locale của máy chủ tùy ý quyết định danh tính.

### Sigma trong tiếng Hy Lạp

Chữ sigma có dạng thường `σ` và dạng cuối từ `ς`. Full case folding có thể đưa chúng về một khóa so sánh. Một phép lowercase đơn giản trong một số môi trường không thể thay thế hoàn toàn việc định nghĩa caseless matching.

### Dấu tiếng Việt và ký tự kết hợp

Tên `Thắng` có thể được mã hóa bằng các ký tự dựng sẵn hoặc các ký tự cơ sở cùng dấu kết hợp. NFC có thể giúp hợp nhất các biểu diễn tương đương chuẩn tắc; nhưng `Thắng` và `Thăng` vẫn là hai chuỗi khác nhau về dấu/âm, không nên bị gộp chỉ vì “nhìn gần giống”.

### Emoji và ký tự vô hình

Emoji ghép, zero-width joiner, dấu kết hợp và dấu điều hướng văn bản có thể ảnh hưởng độ dài, sắp xếp và hiển thị. Không nên xóa mọi ký tự vô hình khỏi mọi chuỗi: một số ký tự là thành phần hợp lệ của chữ viết hoặc emoji. Thay vào đó, **đặt chính sách cho từng field**: username có thể giới hạn chặt, displayName có thể linh hoạt hơn, còn secret/token phải theo quy tắc riêng của giao thức.

## 5. Bảng chính sách theo từng trường dữ liệu

Không có hàm `normalizeEverything()` nào phù hợp cho tất cả API. Các trường sau có ý nghĩa khác nhau:

| Field | Vai trò | Quy tắc cần cân nhắc |
| --- | --- | --- |
| `displayName` | Văn bản hiển thị | Hỗ trợ Unicode; có thể lưu NFC và giữ cách viết phù hợp |
| `username` | Khóa đăng nhập | Chính sách normalization + casefold có version, unique trong phạm vi rõ |
| `userId` | ID opaque do server cấp | So khớp chính xác theo hợp đồng; không tự casefold |
| `sku` | Mã hàng nghiệp vụ | Có thể case-sensitive hoặc insensitive tùy quy định của tổ chức |
| `orderReference` | Mã đối chiếu với bên thứ ba | Theo đúng semantics của hệ thống phát hành |
| `email` | Địa chỉ hộp thư | Phân biệt quy tắc domain, local-part và chính sách xác minh |
| `searchQuery` | Từ khóa tìm kiếm | Có thể normalizing, case/accent-insensitive nhưng không dùng làm unique key |
| `accessToken` / `apiKey` | Bí mật xác thực | Không tùy ý biến đổi mã điểm/byte |
| `password` | Bí mật xác thực | Chỉ biến đổi theo profile đã công bố, nhất quán đăng ký/đăng nhập |
| `eventId` / `idempotencyKey` | Định danh yêu cầu hoặc sự kiện | So khớp chính xác theo contract; không tự gộp khác case |
| `countryCode` | Giá trị từ danh mục chuẩn | Tuân thủ bộ mã và quy tắc case của chuẩn tương ứng |

Đây là **gợi ý thiết kế**, không phải luật phổ quát. Một doanh nghiệp có thể quy định SKU không phân biệt hoa thường, doanh nghiệp khác có thể phân biệt. Hợp đồng API phải chỉ rõ điều đó thay vì dựa vào thói quen của từng ngôn ngữ lập trình.

### Tài liệu của một field phải trả lời được

1. Chấp nhận Unicode rộng hay chỉ một subset?
2. Chuẩn hóa NFC, NFKC hay không chuẩn hóa?
3. Có case folding, ASCII lower hoặc locale-specific comparison không?
4. Có bỏ dấu, trim, gộp whitespace hay không?
5. Đơn vị độ dài là byte, mã điểm hay grapheme?
6. Tính duy nhất áp dụng toàn hệ thống, trong tenant hay trong tài nguyên cha?
7. Ai là nơi tính canonical key và kiểm tra uniqueness?
8. Client sẽ thấy giá trị gốc, giá trị NFC hay cả hai?
9. Khi quy tắc đổi, tài nguyên và client cũ được hỗ trợ ra sao?

## 6. Tên hiển thị, tên đăng nhập và ID không phải một thứ

Giả sử user có:

~~~json
{
  "id": "usr_17",
  "username": "Straße",
  "displayName": "Nguyễn Văn An",
  "organizationId": "org_a"
}
~~~

Ba định danh/phần thông tin có vai trò khác nhau:

- `id` là ID ổn định để các hệ thống khác lưu và tham chiếu.
- `username` là giá trị đăng nhập, có thể cần so khớp không phân biệt hoa thường.
- `displayName` phục vụ hiển thị, có thể thay đổi, có thể trùng và thường không làm khóa định danh.

Nếu hệ thống định danh dùng `username_key = "strasse"`, dịch vụ thanh toán không nên tự tạo foreign key bằng cách casefold trường `displayName` hoặc `username`. Nó nên lưu `userId` do hệ thống sở hữu danh tính phát hành.

### Ví dụ hai tenant có cùng username

~~~text
organizationId = org_a, username_key = strasse → usr_17
organizationId = org_b, username_key = strasse → usr_82
~~~

Nếu tính duy nhất theo tenant, đây là hai tài khoản hợp lệ. Một lookup chỉ dùng `username_key` mà bỏ `organizationId` có thể trả sai người. Phân quyền phải gắn với ID người dùng và tổ chức đã được xác thực, **không phải cách viết của username**.

## 7. Canonical key và ràng buộc duy nhất ở nơi sở hữu dữ liệu

Một mô hình hiệu quả là lưu **giá trị hiển thị** và **khóa đối chiếu** riêng:

~~~text
username       = "Straße"
username_key   = "strasse"
organizationId = "org_a"
userId         = "usr_17"
~~~

`username_key` do một thuật toán xác định và có quản lý phiên bản tạo ra. Mọi đường ghi và tra cứu dùng cùng quy tắc. Database thực thi unique constraint trên cặp (`organizationId`, `username_key`).

~~~mermaid
flowchart LR
    A["Input username"] --> B["Parse UTF-8 / validate"]
    B --> C["Normalize NFC"]
    C --> D["Unicode casefold"]
    D --> E["Normalize NFC"]
    E --> F["Unique key theo tenant"]
    F -->|"Hợp lệ"| G["Lưu user ID và key"]
    F -->|"Đã có"| H["409 Conflict"]
~~~

### Vì sao phải có unique constraint?

Nếu chỉ dùng:

~~~text
Request A: SELECT username_key = "strasse" → chưa có
Request B: SELECT username_key = "strasse" → chưa có
Request A: INSERT thành công
Request B: INSERT thành công nếu không có ràng buộc duy nhất
~~~

hai request đồng thời có thể tạo bản ghi trùng. Kiểm tra trước giúp tạo thông báo dễ hiểu, nhưng **không thay thế tính nguyên tử của ràng buộc unique ở kho dữ liệu**.

Ví dụ SQL minh họa:

~~~sql
CREATE TABLE users (
    id              VARCHAR(64) PRIMARY KEY,
    organization_id VARCHAR(64) NOT NULL,
    username        TEXT NOT NULL,
    username_key    TEXT NOT NULL
);

CREATE UNIQUE INDEX users_username_key_unique
    ON users (organization_id, username_key);
~~~

Tầng ứng dụng phải tính khóa theo policy, lưu cùng một giao dịch và xử lý lỗi unique constraint. Việc cài đặt trong nhiều microservice cần có **một nguồn sở hữu định nghĩa tính duy nhất** thay vì mỗi nơi tính canonical key theo cách khác.

### Lỗi tên đăng nhập trùng

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/username-unavailable",
  "title": "Username is unavailable",
  "status": 409,
  "code": "USERNAME_NOT_AVAILABLE",
  "field": "username"
}
~~~

`code` và `field` là trường mở rộng do API định nghĩa. Với một số luồng đăng ký, phản hồi cụ thể như vậy có thể làm lộ sự tồn tại tài khoản; chính sách chống **user enumeration** có thể yêu cầu cách phản hồi khác. Việc bảo vệ danh tính và quyền được quyết định cùng hợp đồng bảo mật.

## 8. Database collation, casefold và search không thể dùng lẫn nhau

**Collation** của database quyết định cách so sánh/sắp xếp chuỗi. Nó có thể phụ thuộc locale, độ nhạy hoa thường/dấu và phiên bản ICU/Unicode. Case-insensitive collation không tự nói rằng nó tương đương thuật toán casefold đã công bố ở API.

| Nhu cầu | Ví dụ | Giải pháp cần cân nhắc |
| --- | --- | --- |
| Equality username | `Straße` vs `STRASSE` | Một canonical key rõ và unique constraint |
| Sort tên người | Danh sách người theo tiếng Việt | Collation phù hợp locale |
| Search không dấu | `ca phe` tìm `cà phê` | Search analyzer/ranking riêng |
| Equality ID opaque | `ord_A1` vs `ord_a1` | So khớp chính xác theo hợp đồng |
| Khử trùng bản ghi | Hai hồ sơ có thể cùng người thật | Quy tắc xác minh nghiệp vụ, không chỉ một chuỗi |

Một số collations còn **accent-insensitive**, khiến `ma` và `má` có thể được so sánh bằng nhau. Điều này có thể đúng cho search nhưng nguy hiểm cho ID hoặc username nếu hợp đồng không muốn bỏ dấu.

Khi dùng nhiều database, hệ thống tìm kiếm, cache hoặc message bus, không nên mặc định các thành phần thực thi cùng collation. Đối với khóa danh tính quan trọng, lưu một **canonical key do service có thẩm quyền tính** thường dễ kiểm soát hơn việc giao cho từng hệ thống tự suy ra.

## 9. Email, đường dẫn URI và token là những trường hợp đặc biệt

### Không dùng `lowercase(email)` làm chuẩn chung vô điều kiện

Trong email, phần domain tuân thủ quy tắc tên miền; local-part trước `@` có các ngữ nghĩa khác và nhà cung cấp thực tế có thể có chính sách riêng.

~~~text
User@Example.com
user@example.com
~~~

Không thể khẳng định hai địa chỉ luôn là một mailbox trên mọi hệ thống chỉ vì chuyển toàn bộ email về chữ thường. Tương tự, không được tự bỏ dấu chấm hoặc `+tag` của local-part theo một nhà cung cấp rồi áp dụng cho tất cả nhà cung cấp email. Nếu API dùng email để đăng nhập/đối chiếu, cần **chính sách xác minh và so khớp rõ ràng**, thay vì gọi đó là quy tắc Unicode mặc định.

### Không tự lowercase ID trong URI

~~~text
GET /v1/orders/ord_A1
GET /v1/orders/ord_a1
~~~

Hai URI có thể tham chiếu hai đối tượng khác nhau nếu `orderId` là opaque ID phân biệt chữ hoa/thường. Quy tắc username không được áp dụng máy móc cho path parameter, SKU, event ID hay idempotency key.

### Percent-encoding không phải normalization

~~~text
/v1/users/caf%C3%A9
/v1/users/cafe%CC%81
~~~

Sau percent-decoding UTF-8, hai giá trị có thể tương đương về Unicode chuẩn tắc nhưng khác dãy mã điểm. **Cú pháp URI không tự quy định chúng là một danh tính.** Nếu username trong path được hỗ trợ, API phải xác định rõ cách normalize, route và phân quyền; các lớp gateway/cache không được hiểu khác backend.

### Token, chữ ký, OTP và mật khẩu

Một số giá trị phải được giữ chính xác theo giao thức phát hành. Nếu tự NFC/casefold API key hoặc chuỗi request được ký, có thể làm thất bại xác thực hoặc vô tình biến hai bí mật khác nhau thành một.

Với mật khẩu, một profile xác thực có thể quy định xử lý Unicode trước khi băm; nếu có, phải áp dụng nhất quán từ đăng ký đến đăng nhập và quản lý thay đổi một cách an toàn. Không triển khai quy tắc casefold mới cho mật khẩu hiện hữu mà không có thiết kế và kế hoạch bảo mật cụ thể.

## 10. Unicode confusables và rủi ro nhầm danh tính

Một số ký tự ở các bảng chữ khác nhau trông giống nhau nhưng không tương đương theo Unicode normalization:

~~~text
"admin"  → chữ a Latin U+0061
"аdmin"  → chữ а Cyrillic U+0430, còn lại Latin
~~~

Hai chuỗi có thể trông gần giống trên một số font. NFC hoặc NFKC không có nghĩa sẽ tự gộp chúng. Đây là nhóm rủi ro **homograph/confusable**, liên quan đến giả mạo tên hiển thị và nhầm danh tính.

Biện pháp bảo vệ cần cân nhắc:

- Chọn profile ký tự cho username và những khóa có độ tin cậy cao.
- Hạn chế trộn script khi nghiệp vụ không có nhu cầu chính đáng.
- Kiểm tra tên dành riêng như `admin`, `support` theo **cùng canonical key** dùng cho tài khoản thường.
- Dùng user ID và quyền tài nguyên thực để kiểm soát truy cập, không dựa trên tên hiển thị.
- Xử lý ký tự điều khiển, định hướng văn bản, zero-width và khoảng trắng theo chính sách từng field.
- Nếu cần chống giả mạo hiển thị, dùng cơ chế phát hiện confusable chuyên biệt và đánh giá false positive, thay vì cho rằng normalize là đủ.

**Không xóa hết mọi ký tự không nhìn thấy** trong dữ liệu Unicode nói chung: một số ký tự là thành phần hợp lệ của nhiều ngôn ngữ/emoji. Bảo mật hiệu quả cần đúng phạm vi của từng trường.

## 11. Validation: thứ tự xử lý, giới hạn độ dài và schema

Một luồng tạo tài khoản có thể thiết kế như sau:

~~~text
1. Parse JSON/UTF-8 hợp lệ
2. Giới hạn kích thước request trước khi xử lý sâu
3. Kiểm tra kiểu dữ liệu và tập ký tự được phép
4. Áp dụng normalization form của field
5. Tạo canonical key theo thuật toán được công bố
6. Kiểm tra giới hạn sau chuẩn hóa và yêu cầu nghiệp vụ
7. Kiểm tra uniqueness qua database constraint
8. Ghi biểu diễn và canonical key trong cùng transaction
9. Trả ID và giá trị theo schema đã công bố
~~~

Thứ tự cụ thể có thể khác tùy hợp đồng. Cần nhớ case folding có thể **đổi độ dài chuỗi**, ví dụ `ß` thành `ss`. Nếu kiểm tra độ dài đầu vào khác giới hạn khóa sau biến đổi, phải có thông báo lỗi rõ và không tạo lỗi khó hiểu ở database.

### Trích đoạn OpenAPI

~~~yaml
openapi: 3.0.3
info:
  title: Identity API
  version: 1.0.0
paths:
  /v1/users:
    post:
      summary: Tạo người dùng
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [username, displayName]
              properties:
                username:
                  type: string
                  minLength: 3
                  maxLength: 64
                  description: >
                    Unicode; server tạo unique key bằng NFC, full
                    casefold rồi NFC, không tự bỏ dấu hoặc trim.
                    Uniqueness được kiểm tra trong từng tenant.
                displayName:
                  type: string
                  maxLength: 120
                  description: Tên hiển thị Unicode được lưu ở dạng NFC.
      responses:
        '201':
          description: Đã tạo
        '409':
          description: Username trùng theo canonical key
~~~

Đây chỉ là trích đoạn minh họa, chưa đầy đủ security scheme và response schema. Mô tả trong OpenAPI **không khiến framework tự triển khai thuật toán**; backend, database và kiểm thử vẫn phải thực thi quy tắc.

Theo JSON Schema, `minLength`/`maxLength` đo số **mã điểm Unicode**, không phải số byte hoặc grapheme cluster. Nếu giao diện nói “tối đa 120 ký tự người dùng nhìn thấy”, server có thể cần một quy tắc bổ sung về grapheme. Cần công bố rõ cách đo thay vì để từng client đo khác nhau.

## 12. Python và JavaScript: thư viện có khả năng khác nhau

### Python: canonical key minh họa

~~~python
import unicodedata

def canonical_username(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("username must be a string")
    nfc = unicodedata.normalize("NFC", value)
    return unicodedata.normalize("NFC", nfc.casefold())

assert canonical_username("Straße") == canonical_username("STRASSE")
assert canonical_username("café") == canonical_username("cafe\u0301")
assert canonical_username("ma") != canonical_username("má")
assert canonical_username("I") != canonical_username("ı")
~~~

Hàm này không tự kiểm tra toàn bộ chính sách độ dài, script, ký tự bị cấm hoặc phiên bản thuật toán. Nó minh họa **phép tạo khóa** chứ không phải chức năng tạo tài khoản hoàn chỉnh.

### JavaScript: normalize nhưng không mặc định full casefold

~~~javascript
const a = "café";
const b = "cafe\u0301";

console.log(a === b); // false
console.log(a.normalize("NFC") === b.normalize("NFC")); // true

console.log("Straße".toLowerCase()); // "straße"
console.log("STRASSE".toLowerCase()); // "strasse"

// toLowerCase() không tương đương Unicode full casefold.
~~~

JavaScript hỗ trợ `String.prototype.normalize()` nhưng `toLowerCase()` không thực hiện đầy đủ quy tắc Python `casefold()`. `toLocaleLowerCase()` lại là một hướng khác, liên quan đến locale. Nếu client và backend phải tạo cùng khóa, cần **một thuật toán/phiên bản được chia sẻ hoặc một service duy nhất có thẩm quyền**, thay vì tùy tiện dùng cách viết ngắn nhất trong mỗi ngôn ngữ.

### Phân biệt ba quyết định thường bị trộn trong code

~~~text
key = input.trim().toLowerCase()
~~~

Đoạn code trên đã ngầm quyết định **xóa khoảng trắng**, **đổi hoa thường** và **dùng quy tắc lowercase của runtime**. Nó không giải quyết đầy đủ chuẩn hóa Unicode, cũng chưa xác định accent handling. Việc dùng hàm ngắn không thay thế mô tả hợp đồng.

## 13. Equality, sorting, deduplication và tìm kiếm không dấu

Một trường `name` có thể tham gia những thao tác rất khác nhau:

- **Equality:** hai username có phải một tài khoản?
- **Sorting:** danh sách tên khách hàng được sắp theo ngôn ngữ nào?
- **Deduplication:** hai hồ sơ có thật sự thuộc cùng một người ngoài đời?
- **Search:** người dùng nhập `ca phe` có tìm thấy `cà phê` không?

Không được dùng một phép xử lý cho cả bốn câu hỏi.

### Tìm kiếm có thể bỏ dấu nhưng identity thì không

~~~text
product.name          = "Cà phê sữa"
product.nameSearchKey = "ca phe sua"  (minh họa search analyzer)
product.id            = "sku_17"
~~~

~~~http
GET /v1/products?q=ca%20phe HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {"id": "sku_17", "name": "Cà phê sữa"}
  ],
  "query": "ca phe"
}
~~~

Search key giúp truy xuất thuận tiện nhưng **không phải khóa định danh duy nhất**. Nhiều sản phẩm có thể cùng search key; tên hiển thị có thể thay; ID tài nguyên phải được giữ ổn định.

### Collation để sắp xếp không quyết định username equality

Danh sách `Anh`, `Ánh`, `Bình` có thể cần collation tiếng Việt để sắp xếp phù hợp. Nhưng collation đó không tự trở thành quy tắc đánh giá tên đăng nhập trùng. Nếu một database hỗ trợ accent-insensitive collation còn nơi khác không hỗ trợ, kết quả truy vấn có thể lệch; dùng **quy tắc theo nhu cầu và kiểm thử đa hệ thống**.

## 14. Thay đổi normalization là thay đổi hợp đồng

Giả sử hệ thống cũ cho phép:

~~~text
org_a, username "Minh" → usr_17
org_a, username "minh" → usr_18
~~~

Sau đó đội phát triển muốn bật case-insensitive login. Hai username có thể trở thành một canonical key. Nếu cập nhật ngay unique index hoặc phép lookup mà không kiểm tra dữ liệu, có thể gây mất quyền truy cập, trả sai người hoặc fail migration.

Quy trình an toàn hơn:

1. Ghi rõ phiên bản thuật toán đang dùng và phiên bản muốn chuyển.
2. Trích ra các canonical key mới cho toàn bộ dữ liệu hiện có trong môi trường kiểm thử.
3. Liệt kê **mọi va chạm** trước khi đổi schema/index.
4. Xác định cách xử lý va chạm bằng quy tắc nghiệp vụ, không tự gộp user ID.
5. Cập nhật các service đọc/ghi, cache, SDK và bộ test theo một kế hoạch điều phối.
6. Dùng unique constraint bảo đảm dữ liệu mới không tạo thêm xung đột.
7. Công bố thay đổi, phiên bản/đường chuyển đổi nếu có client cũ phụ thuộc vào hành vi trước đó.
8. Theo dõi lỗi `409`, lookup sai và các trường hợp không đăng nhập được sau rollout.

Cần xem xét cả **nâng cấp Unicode data, ICU và database collation**: kết quả so sánh hoặc chuẩn hóa của một số ký tự có thể thay đổi theo phiên bản. Một bộ test golden vectors giúp phát hiện sớm khác biệt giữa môi trường.

## 15. Bộ kiểm thử tình huống biên cho API

Bộ test phải vượt ra ngoài `"Alice"`/`"alice"`:

| Dữ liệu | Kỳ vọng với chính sách NFC → casefold → NFC | Ý nghĩa |
| --- | --- | --- |
| `café` và `cafe\u0301` | Cùng canonical key | Canonical equivalence |
| `Straße` và `STRASSE` | Cùng key | Full case folding |
| `Minh` và `minh` | Cùng key | Khác chữ hoa/thường |
| `ma` và `má` | Khác key | Không mặc định bỏ dấu |
| `I` và `ı` | Khác key | Default folding không là locale Thổ Nhĩ Kỳ |
| `①` và `1` | Khác key với NFC + casefold | NFKC có thể gộp nhưng NFC không |
| `Ａ` và `A` | Khác key nếu không dùng NFKC | Compatibility forms |
| `admin` và `аdmin` (Cyrillic a) | Khác key | Confusables không được normalize gộp |
| `An` và ` An ` | Khác key nếu không trim | Whitespace có ngữ nghĩa riêng |
| `👩‍💻` | Theo profile field | Nhiều mã điểm, một grapheme hiển thị |
| `a\u200B` | Theo profile field | Zero-width character |
| `ord_A1` và `ord_a1` | Đối với ID opaque: theo contract riêng | Không tái dùng username key |

Các biểu diễn `\uXXXX` trong bảng là cách mô tả mã điểm. Khi chạy test, phải đảm bảo đã tạo ra **chuỗi Unicode thực**, không vô tình so sánh chuỗi ký tự dấu gạch chéo và chữ `u`.

### Kiểm thử cả ba lớp dữ liệu và giao tiếp

~~~text
POST /v1/users {"username":"Straße"} → 201 Created, id=usr_17
POST /v1/users {"username":"STRASSE"} → 409 Conflict trong cùng tenant

GET /v1/users/usr_17 → 200, đúng userId
GET /v1/users?username=STRASSE → đúng usr_17 nếu API hỗ trợ lookup theo username

POST đồng thời cả hai cách viết → chỉ một bản ghi được tạo
~~~

Ngoài ra cần kiểm tra:

- Dữ liệu NFC/NFD được gửi bằng UTF-8 qua JSON và URI.
- Proxy/gateway và backend không tự giải mã hoặc canonicalize path theo những quy tắc mâu thuẫn.
- Cache key và search index không làm trả sai tenant hoặc user.
- Upgrade Python/JavaScript/ICU không thay đổi golden vectors ngoài các thay đổi đã xét.
- Unicode lỗi, độ dài vượt ngưỡng và ký tự bị cấm được phản hồi theo mã lỗi ổn định.

## 16. Case study: tên đăng nhập đa ngôn ngữ trong hệ thống multi-tenant

**Bối cảnh:** Nền tảng SaaS quản lý nhiều tổ chức. `userId` duy nhất toàn hệ thống; `username` chỉ cần duy nhất trong từng tổ chức; `displayName` hỗ trợ tiếng Việt và nhiều ngôn ngữ. Các ứng dụng frontend dùng JavaScript, Identity Service dùng Python và database dùng SQL.

**Chính sách được chọn:**

1. `userId` do server cấp, không đổi theo username.
2. `displayName` có thể lưu NFC, không bị casefold khi hiển thị.
3. `username` dùng canonical key **NFC → casefold → NFC**, không tự bỏ dấu hoặc trim.
4. Uniqueness là `(organizationId, usernameKey)` tại Identity Service.
5. Mọi service khác tham chiếu người dùng bằng `userId`, không tự tạo username key làm khóa ngoại.
6. `201 Created` nếu tạo được; `409 Conflict` nếu unique key trùng; lỗi validation có mã và trường rõ.
7. API công bố giới hạn ký tự, độ dài và chính sách xử lý phiên bản Unicode.
8. Lookup và quyền truy cập dùng ID/tenant tin cậy, không dùng tên hiển thị.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Identity API
    participant D as Database
    A->>S: POST username "Straße", tenant org_a
    S->>S: key = "strasse"
    S->>D: INSERT (org_a, strasse)
    D-->>S: Thành công
    S-->>A: 201 Created + userId usr_17
    B->>S: POST username "STRASSE", tenant org_a
    S->>S: key = "strasse"
    S->>D: INSERT (org_a, strasse)
    D-->>S: Unique conflict
    S-->>B: 409 Conflict
~~~

Nếu request của B thuộc `org_b`, nó có thể thành công vì chính sách duy nhất theo tổ chức. Khi user đổi tên, mọi hệ thống vẫn tham chiếu `usr_17`; audit log và quyền không được gán lại bằng cách so khớp chữ hiển thị.

## 17. Những nhầm lẫn phổ biến và cách sửa

| Nhầm lẫn | Vì sao sai | Cách làm tốt hơn |
| --- | --- | --- |
| “UTF-8 làm mọi chuỗi trông giống nhau có cùng byte” | UTF-8 chỉ mã hóa dãy mã điểm | Chọn normalization form theo field |
| “NFC tự chuyển chữ hoa sang thường” | NFC xử lý tương đương chuẩn tắc | Có quy tắc casefold/collation riêng |
| “NFKC luôn tốt hơn NFC” | Gộp một số compatibility characters | Dùng NFKC chỉ khi hợp đồng chấp nhận |
| “Lowercase đủ cho toàn bộ Unicode” | `ß`, sigma và Turkish I có các quy tắc đặc biệt | Dùng thuật toán đúng với mục tiêu |
| “Không phân biệt hoa là không phân biệt dấu” | Hai quyết định độc lập | Tách case-insensitive và accent-insensitive |
| “Database collation tự đồng bộ mọi hệ thống” | Locale, ICU và implementation có thể khác | Canonical key thống nhất và test |
| “Tên hiển thị có thể làm user ID” | Tên có thể trùng và đổi | Dùng ID opaque |
| “SELECT trước INSERT là đủ tránh trùng” | Hai request đồng thời có thể vượt kiểm tra | Unique constraint/transaction |
| “Casefold mọi string cho đơn giản” | Có thể đổi SKU, token, ID và chữ ký | Field-specific policy |
| “Email toàn bộ không phân biệt hoa thường” | Quy tắc local-part khác nhau | Theo chính sách email đã xác minh |
| “Confusables tự bị NFC gộp” | Ký tự khác script vẫn khác | Kiểm tra profile/script khi cần |
| “maxLength luôn là số ký tự nhìn thấy” | Code point/byte/grapheme khác nhau | Nêu rõ đơn vị đo |
| “Đổi normalization không phá client” | Khóa có thể va chạm, lookup thay đổi | Migration và quản lý version |

## 18. Checklist thiết kế và kiểm thử trường chuỗi

- [ ] Đã xác định vai trò của từng field: hiển thị, định danh, tìm kiếm, mã nghiệp vụ hay bí mật.
- [ ] Có chính sách UTF-8/Unicode và xử lý chuỗi không hợp lệ.
- [ ] Có quyết định về NFC/NFD/NFKC/NFKD hoặc giữ nguyên.
- [ ] Đã phân biệt case-sensitive, ASCII-insensitive, Unicode casefold và locale-sensitive.
- [ ] Có quy tắc riêng về dấu, khoảng trắng, zero-width, ký tự điều khiển và script.
- [ ] Đơn vị độ dài byte, code point hay grapheme được công bố rõ.
- [ ] Uniqueness và phạm vi tenant được kiểm tra nguyên tử tại kho dữ liệu có thẩm quyền.
- [ ] Client không tự chuyển tên hiển thị thành ID hoặc áp quy tắc username cho ID opaque.
- [ ] Token, password, API key và dữ liệu ký số không bị tự normalize trái giao thức.
- [ ] Search matching/ranking tách khỏi equality danh tính.
- [ ] Có lỗi `400`/`422`/`409` phù hợp và body có mã ổn định, không rò dữ liệu nhạy cảm.
- [ ] Có kiểm thử Python, JavaScript, DB và gateway bằng cùng bộ test vectors.
- [ ] Có kiểm thử đồng thời tạo trùng và rà soát dữ liệu cũ trước khi đổi chính sách.
- [ ] Đã xét compatibility khi cập nhật thư viện Unicode, ICU hoặc collation.
- [ ] OpenAPI/tài liệu giải thích thuật toán, ví dụ input–output và trách nhiệm của server.

## 19. Tự luyện

**Tình huống 1.** Hệ thống A cho tạo hai username `café` và `cafe\u0301` vì so byte. Hệ thống B dùng NFC. Rủi ro?

**Gợi ý:** B có thể thấy hai khóa bằng nhau và không đồng bộ được. Không tự gộp tài khoản; phải giải quyết tại service sở hữu danh tính.

**Tình huống 2.** Client dùng `casefold()`, server dùng `lower()`. Với `Straße` và `STRASSE`, hai phía khác nhau ở đâu?

**Gợi ý:** Casefold có thể coi hai chuỗi là một; lowercase đơn giản có thể không. Cần một thuật toán hợp đồng chung và unique constraint phía server.

**Tình huống 3.** Hệ thống đổi NFC sang NFKC; đang tồn tại mã `①` và `1`. Điều gì có thể xảy ra?

**Gợi ý:** NFKC có thể gộp chúng, gây va chạm. Cần khảo sát dữ liệu và migration trước triển khai.

**Tình huống 4.** Người dùng nhập `ca phe` nhưng muốn tìm `cà phê`. Có nên bỏ dấu cả username và product ID?

**Gợi ý:** Không. Có thể thiết kế search analyzer bỏ dấu, nhưng ID và username cần quy tắc equality riêng.

**Tình huống 5.** Client tự lowercase `GET /orders/ord_A1` thành `GET /orders/ord_a1`. Kết quả `404` có phải lỗi backend?

**Gợi ý:** Không nhất thiết. ID opaque có thể phân biệt case; client không được tự đổi định danh.

**Tình huống 6.** Frontend giới hạn 20 “ký tự” nhưng backend từ chối tên có emoji ghép dù UI đếm dưới 20. Vì sao?

**Gợi ý:** Giao diện có thể đếm grapheme còn backend đếm code point hoặc byte. Thống nhất đơn vị.

**Tình huống 7.** Hai request tạo cùng canonical username đến đồng thời, cả hai đều qua kiểm tra SELECT chưa có. Cách ngăn tạo trùng?

**Gợi ý:** Unique index/constraint tại DB có thẩm quyền; xử lý conflict đúng và không chỉ trông chờ kiểm tra trước.

## Ghi nhớ

**Unicode định nghĩa mã điểm, UTF-8 mã hóa thành byte, normalization xác định dạng biểu diễn tương đương, còn case folding và collation quyết định những quy tắc so sánh khác.** Một chuỗi nhìn giống nhau không chắc cùng byte; “không phân biệt hoa thường” không tự bỏ dấu; NFKC có thể tạo va chạm; và những ký tự giả mạo hiển thị không tự bị NFC xử lý.

Trong API tích hợp, hãy đặt **chính sách Unicode theo từng field**, giữ **ID tài nguyên ổn định**, tách khóa hiển thị với khóa tìm kiếm/định danh, thực thi unique constraint ở nơi sở hữu dữ liệu và quản lý phiên bản thuật toán. Khi những quy tắc đó được mô tả, kiểm thử và áp dụng nhất quán qua client–gateway–backend–database, các hệ thống sẽ không phải đoán cùng một chuỗi có nghĩa gì.
