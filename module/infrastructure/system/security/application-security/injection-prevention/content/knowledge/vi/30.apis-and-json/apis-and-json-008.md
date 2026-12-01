# JSON parser configuration: Cấu hình bộ phân tích JSON an toàn tại ranh giới API

## 1. JSON parser configuration là gì?

**JSON parser configuration** là tập hợp quyết định về **cách ứng dụng nhận, giới hạn, giải mã, phân tích, kiểm tra và ánh xạ dữ liệu JSON** từ bên ngoài. Những quyết định như có chấp nhận duplicate keys, số không chuẩn, comments, trailing commas, Unicode không hợp lệ, object quá sâu hoặc các trường ngoài schema không chỉ ảnh hưởng tương thích; chúng có thể thay đổi **đối tượng mà gateway, ứng dụng và hệ thống phân quyền tin rằng client đã gửi**.

Trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, ta nghiên cứu lỗ hổng injection khi dữ liệu chưa tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi—bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection—cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Với chương **API và JSON**, JSON parser là **interpreter đầu tiên** biến bytes thành dữ liệu ứng dụng, trước các interpreter khác như query builder, ORM, template engine hoặc shell.

Một parser **thành công** chỉ chứng minh rằng nó đã diễn giải được bytes theo những quy tắc đang bật; **không chứng minh** dữ liệu hợp lệ theo nghiệp vụ, caller được phép dùng nó, hay dữ liệu an toàn cho mọi sink.

> **Nguyên tắc:** Định nghĩa một JSON input contract rõ ràng, áp dụng thống nhất tại các trust boundaries; từ chối cấu trúc mơ hồ và đầu vào vượt ngân sách; tách dữ liệu khỏi cú pháp thực thi và quyền của ứng dụng.

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **HTTP framing, JSON decoding, JSON syntax parsing, schema validation và authorization**.
2. Đặt chính sách rõ cho **Content-Type, charset, Content-Encoding, body bytes, depth, token counts và collection limits**.
3. Giải thích rủi ro **duplicate keys, first-wins/last-wins, case-insensitive binding và parser differentials**.
4. Kiểm soát **NaN, Infinity, số nguyên lớn, số thập phân và chuyển đổi kiểu**.
5. Hiểu **UTF-8, JSON escapes, unpaired surrogates và canonicalization**.
6. Phân biệt **data-only JSON parse** với unsafe object construction, mass assignment và prototype pollution ở bước dùng dữ liệu.
7. Triển khai ví dụ Python, Node.js, Java/Jackson, Go và .NET với giới hạn/kiểm tra phù hợp.
8. Thiết kế test matrix, giám sát production và checklist trước khi merge.

## 2. JSON không phải một ranh giới tin cậy duy nhất

Một HTTP API thường đi qua chuỗi:

~~~mermaid
flowchart TD
    C["Client / producer chưa tin cậy"] --> E["CDN / WAF / API Gateway"]
    E --> H["HTTP framing, content type, encoding, byte budget"]
    H --> P["JSON parser theo cấu hình xác định"]
    P --> V["Typed schema / DTO / business constraints"]
    V --> A["Authentication, tenant và resource authorization"]
    A --> S["SQL / NoSQL / templates / files / remote APIs"]
    S --> R["Response + output encoding + logging"]
    H -. "Sai khác parser/giới hạn" .-> X["Ambiguity / DoS / bypass"]
    P -. "Duplicate key, type confusion" .-> X
    V -. "Overposting / untrusted refs" .-> X
~~~

Trong chuỗi này có **ít nhất sáu câu hỏi riêng**:

| Tầng | Câu hỏi đúng | Không thể kết luận |
| --- | --- | --- |
| HTTP | Message body có đúng length, media type, content encoding và size? | JSON bên trong đúng schema. |
| Character decoding | Bytes biểu diễn text hợp lệ theo UTF-8 và policy? | JSON syntax hợp lệ. |
| JSON parsing | Một document JSON đúng grammar được biến thành giá trị gì? | Object thuộc tenant/actor hợp lệ. |
| Schema/DTO | Fields, types, enums, ranges, shape và cardinality đúng? | Actor có quyền truy cập referenced IDs. |
| Authorization | Actor có quyền với object/action/tenant? | Dữ liệu an toàn nếu nối vào SQL/HTML/shell. |
| Downstream | Có dùng safe API/parameter binding/contextual encoding? | Request đã được giới hạn tài nguyên ở đầu vào. |

### 2.1. Bất biến giữa các tầng

~~~text
For every accepted API request:
  - body bytes decoded exactly according to the contract
  - no parser disagreement about keys, numbers, or structure
  - exactly one JSON document of an approved top-level shape
  - parsing and validation work stays within resource budgets
  - only approved DTO fields reach business code
  - referenced resources are authorized for this actor
  - no value becomes code, query, command or HTML syntax
~~~

Đây là **security invariants**, không phải một hàm JSON parser tự có. Nếu gateway coi một object có ý nghĩa A nhưng backend coi là B, cần xử lý chênh lệch ấy—đừng tin kiểm tra của gateway đã bảo vệ đúng dữ liệu backend sử dụng.

## 3. Định nghĩa accepted JSON profile trước khi chọn thư viện

JSON được đặc tả trong **RFC 8259**; các thư viện vẫn có thể hỗ trợ extensions hoặc chấp nhận input không hoàn toàn tương thích tùy cấu hình. Một API nên tài liệu hóa **profile đầu vào** của mình.

Ví dụ profile cho endpoint tạo đơn:

~~~text
Media type: application/json; UTF-8
Content-Encoding: identity (hoặc danh sách đã được phê duyệt)
Root: object, không phải array/string/number
Unknown properties: reject
Duplicate object member names: reject
Nonstandard numbers (NaN/Infinity): reject
Maximum raw/decoded bytes: theo endpoint
Maximum nesting depth: giới hạn rõ
Maximum items, object fields, string lengths: theo schema
Numeric types: exact integers / decimal values theo hợp đồng
Unicode: valid UTF-8, kiểm soát unpaired surrogates
Business IDs: kiểm ownership/tenant trước khi dùng
~~~

Profile này **chặt hơn JSON grammar ở một số điểm có chủ ý**. JSON grammar cho phép top-level value là string, number, array hoặc object; API có thể hợp lý khi chỉ chấp nhận **object**.

### 3.1. Một JSON document, không phải nhiều fragments ghép nối

Một số parser hỗ trợ streaming nhiều JSON values từ cùng một byte stream. Nhưng nếu endpoint đòi **một object**, đầu vào:

~~~text
{"id":"A"} {"id":"B"}
~~~

không phải một JSON document duy nhất. Parser không được đọc object đầu rồi **im lặng bỏ qua trailing tokens**. Với định dạng nhiều records (NDJSON), phải có **endpoint/content type/parser riêng**.

### 3.2. Comments và trailing commas không thuộc JSON chuẩn

~~~javascript
// Không phải JSON hợp lệ:
{
  "name": "x", // comment
}
~~~

Một số thư viện cho bật parser leniency để chấp nhận comments, single quotes, unquoted names hoặc trailing comma. Điều này có thể hữu ích khi đọc file cấu hình **do developer kiểm soát**, nhưng **không nên mặc định bật** tại public API boundary vì tăng các cách biểu diễn cùng dữ liệu và nguy cơ lệch với WAF/validator khác.

### 3.3. JSON input không tự là JavaScript expression

JSON text có cú pháp giống một phần JavaScript object literals nhưng **không đồng nhất**. Không dùng `eval`, `Function` hoặc dynamic script interpreter để parse JSON. Dùng **JSON parser chuyên dụng** với cấu hình strict, sau đó xử lý values như dữ liệu.

## 4. HTTP Content-Type và Content-Encoding là một phần của contract

Một request body có JSON-like text không tự chứng minh client gửi đúng media type. Một endpoint public nên kiểm **`Content-Type`, transport encoding và request boundaries** trước khi cấp phát/parse.

### 4.1. Content-Type

Ví dụ:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"customerId":"C-42","items":[]}
~~~

Một số API còn hỗ trợ media types kết thúc `+json` (chẳng hạn vendor-specific types), **nếu được tài liệu hóa rõ**. Không tự chấp nhận mọi `text/plain`, `application/x-www-form-urlencoded` hay `multipart/form-data` như JSON trong cùng endpoint vì có thể khiến client, gateway/WAF và backend áp những chính sách khác nhau.

### 4.2. Charset và UTF-8

Với JSON trao đổi giữa các hệ thống mở, **UTF-8 là encoding chuẩn cần dùng**. Nếu ứng dụng nhận bytes là UTF-8, decode với chế độ **reject invalid sequences**; không tự chuyển sang encoding khác hoặc bỏ các bytes lỗi. Việc dựa vào `charset` lạ, Content-Type mơ hồ hoặc giả định BOM có thể tạo parser discrepancy.

### 4.3. Content-Encoding và decompression

Nếu endpoint nhận `Content-Encoding: gzip`, **compressed body nhỏ có thể giải nén thành dữ liệu rất lớn**. Cần giới hạn cả:

- Bytes trên đường truyền và/hoặc raw body mà gateway đọc;
- Bytes **sau decompression**;
- Độ sâu và độ phức tạp JSON sau khi decode;
- CPU/time/ratio khi giải nén nếu hệ thống xử lý nội dung nén.

Nếu sản phẩm **không cần compressed request bodies**, có thể chủ động từ chối Content-Encoding ngoài `identity`. Đảm bảo edge và backend có cùng policy; không để gateway kiểm size **trước khi giải nén** nhưng backend parse một object đã phình to.

### 4.4. Không dùng Content-Length như biện pháp duy nhất

`Content-Length` từ request là một phần HTTP framing theo parser. HTTP ingress phải kiểm request body thực tế, transfer-coding, chunked framing và size limits. Một header do client cung cấp **không tự chứng minh** body sau giải nén/decoding có đúng dung lượng ấy.

### 4.5. Fail closed khi header/method sai

Một endpoint chỉ chấp nhận JSON POST có thể từ chối request sai method/media type/encoding bằng lỗi phù hợp. Không fallback sang form parser hoặc raw-text evaluation vì “khách hàng cũ” mà chưa xác định trust boundary, backward compatibility và protection tương ứng.

## 5. Duplicate keys: một tài liệu, nhiều cách hiểu

Theo JSON grammar, một object có thể có những member names bị lặp ở bytes; RFC khuyến nghị names nên **duy nhất** để tránh hành vi không tương thích giữa parsers. Tùy thư viện, khi gặp duplicate keys có thể:

- Giữ giá trị **đầu tiên**;
- Giữ giá trị **cuối cùng**;
- Trả tất cả occurrences;
- **Từ chối** input.

Ví dụ:

~~~json
{
  "role": "viewer",
  "role": "admin"
}
~~~

Đây là **JSON text đáng ngờ** đối với một API coi `role` là singleton field. Một gateway có thể kiểm `viewer`, còn backend sau parse giữ `admin` nếu hai tầng xử lý duplicates khác nhau.

### 5.1. Chính sách đề xuất cho API nhạy cảm

**Reject duplicate object member names tại parser boundary**, trước khi map/deserialize thành object thông thường. Không tự chọn first/last rồi mong mọi downstream hiểu giống nhau.

### 5.2. Vì sao không thể kiểm sau khi đã tạo object map?

Nếu parser đã biến object thành map/dictionary và **bỏ thông tin occurrence**, hai lần xuất hiện của key có thể đã trở thành một entry duy nhất. Khi ấy kiểm `Object.keys` hoặc `dict.keys` **không thể phát hiện duplicates đã mất**.

Phải dùng:

- Parser cho phép **strict duplicate detection**;
- Token/streaming parser giữ được thứ tự member names;
- Callback như Python `object_pairs_hook` để kiểm trước khi tạo dictionary;
- Hoặc API gateway/parser có tính năng reject duplicates đã được kiểm tra và backend **cùng contract**.

### 5.3. Casing không tự giống nhau

~~~json
{
  "role": "viewer",
  "Role": "admin"
}
~~~

Về JSON, `role` và `Role` là hai strings khác nhau. Nhưng một object mapper có **case-insensitive property matching** có thể gán cả hai vào cùng một property. API cần chọn quy tắc rõ: **case-sensitive exact names**, hoặc có chính sách alias/collision cho những runtime chấp nhận case-insensitive input.

### 5.4. Unicode key aliases

Keys như `"é"` và biểu diễn gồm `"e"` cộng combining accent có thể nhìn giống nhau nhưng là **chuỗi Unicode khác nhau**. JSON parser không nên tự canonicalize names theo những cách mà chữ ký, gateway hoặc mapper không áp. Nếu business domain yêu cầu normalized identifiers, kiểm ở **schema/domain layer** với cùng một normalization contract.

### 5.5. Duplicates ở nested objects

Một parser policy tốt phải áp **mọi object level**, không chỉ root:

~~~json
{
  "profile": {
    "tenantId": "A",
    "tenantId": "B"
  }
}
~~~

Nếu chỉ kiểm root keys, nested identity/security fields vẫn mơ hồ.

## 6. JSON numbers: NaN, Infinity, precision và kiểu dữ liệu

JSON number grammar cho số như `0`, `-12`, `3.14`, `1e6` nhưng **không định nghĩa những token đặc biệt `NaN`, `Infinity` hoặc `-Infinity`** là literal JSON chuẩn.

### 6.1. Parser extensions cần bị từ chối nếu không nằm trong contract

Một số thư viện, đặc biệt khi chạy ở chế độ tương thích, có thể nhận `NaN` hoặc `Infinity` rồi trả giá trị floating-point đặc biệt. Nếu những giá trị ấy đi vào logic threshold, comparison, pricing hoặc serializer downstream, kết quả có thể khó đoán.

~~~text
NaN != NaN
NaN fails ordinary ordered comparisons
Infinity can exceed intended ranges
~~~

**Không coi NaN/Infinity là input JSON hợp lệ** cho API thông thường; dùng strict parser hoặc option/callback từ chối chúng.

### 6.2. Big integers và floating-point precision

Một số runtime như JavaScript thường biểu diễn JSON numbers bằng **IEEE-754 binary64**. Các số nguyên vượt miền **safe integer** có thể bị làm tròn hoặc không biểu diễn chính xác.

Ví dụ:

~~~json
{"invoiceId": 9007199254740993}
~~~

Nếu `invoiceId` là định danh cần chính xác, không dựa vào JS `Number` để giữ mọi integer lớn. Cân nhắc **string ID theo schema** hoặc decoder kiểu số nguyên chính xác (và thống nhất giao thức). Tương tự, tiền tệ thường cần **decimal type** hoặc số lượng đơn vị nhỏ nhất (cents) với range rõ.

### 6.3. Số đúng cú pháp chưa chắc hợp lệ nghiệp vụ

~~~json
{"quantity": -1}
~~~

Một parser có thể trả number bình thường; schema/domain phải kiểm `quantity` là integer **trong khoảng cho phép**. Tương tự, `1e100000` có thể gây chi phí/overflow ở runtime hoặc chuyển đổi khi không giới hạn exponent/number length.

### 6.4. Bool không được nhận nhầm thành integer

Trong Python, `bool` là subclass của `int`, nên `isinstance(True, int)` là `True`. Nếu API yêu cầu `quantity` là integer chứ không phải Boolean, có thể dùng `type(value) is int` sau parse. Các runtime khác có coercion rules riêng; **không tự chuyển `"123"` thành 123** nếu schema không cho phép.

### 6.5. Số âm bằng không và canonicalization

`-0` và `0` có thể có hành vi biểu diễn khác nhau ở một số ngôn ngữ/serializers. Nếu JSON được dùng để **ký, hash, tính cache key hoặc so sánh byte-for-byte**, phải xác định phương pháp canonicalization chứ không đoán mọi serializations cho cùng một byte string.

## 7. UTF-8, escapes và Unicode: cần một cách hiểu thống nhất

JSON strings có thể chứa các ký tự Unicode và escape sequences. Ba thứ sau **khác nhau**:

1. Bytes UTF-8 trên đường truyền.
2. Dãy ký tự JSON source với `\uXXXX` hoặc escapes khác.
3. Chuỗi Unicode sau khi parser đã giải mã.

### 7.1. Escaped control characters vẫn trở thành ký tự dữ liệu

~~~json
{"displayName": "line1\nline2"}
~~~

Đây là JSON source hợp lệ vì ký tự newline được escape. Sau parse, field chứa **newline thực** trong string. JSON parser chỉ bảo đảm syntax; nếu value được đưa vào **HTTP header, một dòng log, shell hoặc HTML**, cần validate/encode theo sink.

Ngược lại, một newline thô không escape trong JSON string là vi phạm grammar và cần bị từ chối ở strict parser.

### 7.2. BOM và decoding policy

Một số parsers có thể bỏ qua UTF-8 BOM ở đầu tài liệu, số khác từ chối. API nên xác định chính sách rõ cho input JSON, thường là **chỉ UTF-8 không BOM** khi không có nhu cầu tương thích. Đừng để WAF ký hoặc phân tích bytes khác với bytes mà backend cuối cùng parse.

### 7.3. Unpaired surrogates

Chuỗi JSON có thể xuất hiện escape dạng `\uD800` (high surrogate không được ghép với low surrogate). Những giá trị này có **khả năng biểu diễn và xử lý không đồng nhất** ở các runtimes. Nếu ứng dụng lưu/ghi UTF-8 hoặc dùng JSON trong canonical signing, cần **từ chối unpaired surrogate code points** ở contract thay vì dựa vào một thư viện khác tự thay thế bằng ký tự khác.

### 7.4. Unicode normalization không phải bước “sanitize” chung

NFC/NFKC có thể có ích cho một số identifiers, nhưng áp dụng không nhất quán cho keys, signatures, passwords hoặc resource IDs có thể đổi ngữ nghĩa và tạo collisions. Quy định **đối tượng nào được normalize và ở bước nào**, rồi dùng cùng representation cho validation, lookup và authorization.

### 7.5. Phân biệt chuỗi “\n” literal và newline thật

Nếu input string sau parse chứa hai ký tự backslash và n, nó khác newline U+000A. Chỉ khi có bước giải mã cụ thể mới biến escape thành control character. Không áp các phép decode lặp ngoài hợp đồng chỉ vì muốn bắt một vài chuỗi nhìn giống payload.

## 8. Giới hạn cấu trúc: bytes, depth, tokens, strings và collections

Một body không quá lớn vẫn có thể tạo **cây JSON sâu hoặc nhiều nodes** gây tốn CPU, stack hoặc RAM. Body compressed càng có thể phình đáng kể trước khi parser chạy.

| Giới hạn | Áp ở đâu | Mục tiêu |
| --- | --- | --- |
| Raw HTTP body bytes | Gateway/HTTP server trước load vào RAM | Ngăn payload quá lớn từ đầu. |
| Expanded/decompressed bytes | Decompression layer | Ngăn compressed payload amplification. |
| Nesting depth | JSON parser/stream token reader | Giới hạn recursion/stack. |
| Total tokens/nodes | Parser hoặc streaming validator | Giới hạn số phần tử cần xử lý. |
| Object member count | Schema/streaming parser | Giảm map size và chi phí xử lý keys. |
| Array length | Typed DTO/schema | Không tạo list vô hạn. |
| String length | Field validation và parser nếu hỗ trợ | Không allocate cực lớn hoặc gọi regex tốn chi phí. |
| Number token length | Parser/number converter nếu hỗ trợ | Giảm số quá lớn/exponent bất thường. |
| Time, CPU, memory | Worker/container limits | Containment khi parser vẫn đắt. |
| Concurrency/rate | API gateway/job scheduler | Ngăn nhiều requests cộng dồn gây DoS. |

### 8.1. Parser-level và post-parse limits khác nhau

Nếu parser đã dùng hết tài nguyên để dựng cây có một triệu nodes, việc sau đó chạy `if (nodes.length > 100) reject` là **quá muộn để phòng allocation ban đầu**. Dùng byte cap **trước parse** và, nếu thư viện hỗ trợ, depth/token/string/number limits **trong khi parse**.

### 8.2. Không lẫn bytes với số ký tự

`Buffer.byteLength` trong Node, số bytes UTF-8, UTF-16 code units và Unicode code points có thể khác. Ví dụ emoji thường chiếm nhiều bytes/code units. Policy nên có:

- **byte limit** tại transport/parser;
- **logical length limit** cho field nghiệp vụ;
- định nghĩa Unicode normalization/character classes phù hợp domain.

### 8.3. Không cắt chuỗi rồi xác thực prefix

Nếu body hoặc một field vượt limit, **từ chối** thay vì silently truncate rồi kiểm schema. Truncation có thể biến dữ liệu sai thành tiền tố hợp lệ và làm thay đổi chữ ký, identifier hoặc quyết định phân quyền.

### 8.4. Parser timeout và request timeout

HTTP timeout có thể chỉ dừng việc chờ response trong khi parser/validator đồng bộ vẫn chiếm CPU. Nếu cần xử lý dữ liệu đối kháng đặc biệt phức tạp, cân nhắc **worker isolation với khả năng terminate và quotas**, không tin một `Promise.race` là hủy được mọi phép parse đồng bộ.

## 9. Unknown fields, coercion và kiểu đối tượng

Sau khi parse, API thường dùng object mapper hoặc framework để bind data vào DTO/domain class. **Parser strict về grammar** không tự giải quyết mối nguy ở bước binding.

### 9.1. Exact-field allowlist

Nếu endpoint chỉ nhận:

~~~json
{
  "customerId": "C-42",
  "items": [{"sku": "SKU-1", "quantity": 2}]
}
~~~

thì những trường như `ownerId`, `approved`, `status` hoặc `tenantId` **không nên được map tự động** chỉ vì domain entity có các properties đó. Với command nhạy cảm, **reject unknown fields** thường dễ audit hơn im lặng bỏ qua.

### 9.2. Tránh type coercion ngầm

Một số frameworks chấp nhận string `"2"` cho numeric field, chuyển `null` thành default, tự chọn enum theo case-insensitive name hoặc tự khôi phục class từ type metadata. Mọi tính năng này cần **chủ đích và test**.

Ví dụ `null` và **property vắng mặt** có thể mang ý nghĩa khác nhau trong PATCH: vắng mặt có thể là “không thay đổi”, còn null có thể nghĩa “xóa”. Parser không được tự gộp hai trường hợp nếu business protocol cần phân biệt.

### 9.3. Không hydrate domain entity trực tiếp từ body

Input DTO nên có các trường **client được phép quyết định**. Server tự đặt owner/tenant/status/timestamps/permissions theo actor context và business rules. Mass assignment/overposting là lỗi **binding/authorization**, không phải JSON syntax injection thuần túy.

### 9.4. Polymorphic type metadata

Một field `"type": "AdminHandler"` không được dùng để **reflection/import arbitrary class**. Nếu API có nhiều variants, dùng enum/discriminator map tới **subtypes cố định được duyệt** và schema riêng, không bật broad default typing chỉ để tăng tiện lợi.

## 10. Parse xong vẫn phải kiểm quyền và chống injection ở sink

Ví dụ một body syntactically hợp lệ:

~~~json
{
  "customerId": "customer-from-other-tenant",
  "filter": "active",
  "pageSize": 50
}
~~~

Ngay cả khi `filter` được phép và `pageSize` có type/range hợp lệ, `customerId` vẫn cần lookup giới hạn theo **actor và tenant**. Các giá trị còn lại không được nối trực tiếp vào SQL/NoSQL query language, shell command hoặc HTML source.

~~~mermaid
flowchart TD
    P["Strict JSON parse"] --> V["Typed DTO + field allowlist"]
    V --> B["Business ranges / IDs / relationships"]
    B --> A{"Actor có quyền trên resource?"}
    A -->|"Không"| D["Deny; no side effects"]
    A -->|"Có"| Q["Parameterized DB queries / safe APIs"]
    Q --> O["Output encoding phù hợp response sink"]
~~~

### 10.1. JSON input đúng chuẩn không phải SQL parameter

~~~javascript
// KHÔNG NÊN dù JSON đã parse thành String:
const sql =
  "SELECT * FROM orders WHERE customer_id='" +
  body.customerId + "'";
~~~

Dùng prepared statements với bind parameters. Nếu user chọn sort direction/column, dùng **allowlist identifiers** do server xác định; placeholders thường chỉ áp cho **values**, không phải mọi SQL syntax position.

### 10.2. JSON input đúng chuẩn không phải HTML-safe

JSON string có thể chứa ký tự có ý nghĩa HTML/JavaScript. Khi hiển thị ở web UI, dùng `textContent`, template auto-escaping hoặc contextual output encoding. Không dùng `innerHTML` với giá trị do API trả về chỉ vì nó xuất phát từ JSON.

### 10.3. Authorization là kiểm tra theo dữ liệu thật

Field ID/type được schema chấp nhận vẫn có thể trỏ tới tài nguyên thuộc user khác. Query phải giới hạn theo actor/tenant, và mọi state change cần điều kiện phân quyền cụ thể.

## 11. Python: json.loads với duplicate-key rejection và numeric policy

**Python `json` từ thư viện chuẩn** có các hooks để kiểm tra object member names và number literals **trước khi** trả về dữ liệu ứng dụng. Đây là một điểm khác biệt hữu ích so với việc kiểm duplicate sau parse.

### 11.1. Chọn profile đầu vào

Giả sử endpoint nhận một lệnh tạo đơn với `customerId` và `items`; số item và quantity được giới hạn. Những ID trong ví dụ là giả.

~~~json
{
  "customerId": "C-42",
  "items": [
    {"sku": "SKU-1", "quantity": 2}
  ]
}
~~~

### 11.2. Triển khai parser + typed DTO

~~~python
from dataclasses import dataclass
from decimal import Decimal
import json
import re

MAX_BYTES = 16 * 1024
MAX_ITEMS = 20
MAX_NUMBER_CHARS = 40
CUSTOMER = re.compile(r"C-[0-9]{1,12}")
SKU = re.compile(r"SKU-[A-Z0-9-]{1,24}")

@dataclass(frozen=True)
class ItemInput:
    sku: str
    quantity: int

@dataclass(frozen=True)
class OrderInput:
    customer_id: str
    items: tuple[ItemInput, ...]

def reject_duplicate_members(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON member")
        obj[key] = value
    return obj

def reject_non_json_constant(token):
    # Python mặc định có thể đọc NaN, Infinity, -Infinity.
    raise ValueError("Nonstandard JSON number")

def strict_int(token):
    if len(token) > MAX_NUMBER_CHARS:
        raise ValueError("JSON integer too long")
    return int(token)

def strict_decimal(token):
    if len(token) > MAX_NUMBER_CHARS:
        raise ValueError("JSON number too long")
    return Decimal(token)

def exact_object(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError("Unexpected JSON object shape")

def valid_text(value, pattern):
    if type(value) is not str or pattern.fullmatch(value) is None:
        raise ValueError("Invalid string field")
    # Mẫu ASCII ở ví dụ đã từ chối mọi surrogate/control.
    return value

def parse_order(raw: bytes) -> OrderInput:
    if type(raw) is not bytes or not (0 < len(raw) <= MAX_BYTES):
        raise ValueError("Body size/type rejected")
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError("UTF-8 BOM not accepted")

    try:
        text = raw.decode("utf-8", errors="strict")
        payload = json.loads(
            text,
            object_pairs_hook=reject_duplicate_members,
            parse_constant=reject_non_json_constant,
            parse_int=strict_int,
            parse_float=strict_decimal,
        )
    except (UnicodeDecodeError, json.JSONDecodeError,
            RecursionError) as exc:
        raise ValueError("Malformed JSON") from exc

    exact_object(payload, {"customerId", "items"})
    customer_id = valid_text(payload["customerId"], CUSTOMER)

    entries = payload["items"]
    if type(entries) is not list or not (1 <= len(entries) <= MAX_ITEMS):
        raise ValueError("Invalid items collection")

    items = []
    for entry in entries:
        exact_object(entry, {"sku", "quantity"})
        sku = valid_text(entry["sku"], SKU)
        quantity = entry["quantity"]
        if type(quantity) is not int or not (1 <= quantity <= 100):
            raise ValueError("Invalid quantity")
        items.append(ItemInput(sku, quantity))

    return OrderInput(customer_id, tuple(items))
~~~

### 11.3. Vì sao các lựa chọn có ý nghĩa?

- `raw.decode("utf-8", errors="strict")` từ chối UTF-8 lỗi thay vì thay bằng ký tự khác.
- BOM được **từ chối tường minh** theo profile của endpoint.
- `json.loads` yêu cầu document JSON duy nhất; không âm thầm đọc root đầu rồi bỏ trailing values.
- `object_pairs_hook` kiểm **duplicate names ở từng nested object** trước khi chúng trở thành `dict`.
- `parse_constant` từ chối `NaN`/`Infinity`/`-Infinity`; `parse_int`/`parse_float` giới hạn number token length.
- `Decimal` giữ biểu diễn số thập phân, không tự dùng floating-point binary cho những số cần precision; nhưng **range/exponent và scale** vẫn cần kiểm theo business contract nếu field chấp nhận decimal.
- `type(quantity) is int` từ chối Boolean và float dù các runtime có thể cho coercion.
- `exact_object` từ chối unknown fields—bao gồm những trường server phải quản lý như `ownerId` hoặc `approved`.
- `frozen=True` giảm mutation tùy ý sau tạo DTO; **không tự làm DTO authorized**.

### 11.4. Những giới hạn của mã minh họa

- JSON parser vẫn phải được bao quanh bằng **HTTP ingress byte cap, timeout/concurrency limits**. `MAX_BYTES` trong function giúp defense in depth, không thay network-level body limit.
- Python `json.loads` không cung cấp một tham số **max nesting depth tùy chỉnh dễ dùng** trong API chuẩn; `RecursionError` không tương đương parser quota thiết kế sẵn. Với threat model đòi hard depth bound, chọn parser/streaming validation hoặc isolation phù hợp.
- `Decimal("1e999999")` có thể là một giá trị hữu hạn về mặt decimal representation nhưng **quá lớn** theo business range; ví dụ này không cho phép decimal ở `quantity`. Nếu dùng tiền hoặc measurements, thêm **max scale/exponent/magnitude**.
- Parser có thể dựng những object phụ trước khi `MAX_ITEMS` được kiểm; vì vậy byte cap và parser-level limits, khi có, vẫn quan trọng.
- Khi dùng input chứa JSON objects không theo expected shape, đừng catch tất cả lỗi rồi tự chạy một parser **lenient** làm fallback.
- Với actual API, việc customer có thuộc tenant hiện tại **chỉ có thể xác nhận ở business/service layer**.

### 11.5. Ví dụ kiểm tra vài giá trị

~~~python
valid = (
    b'{"customerId":"C-42",'
    b'"items":[{"sku":"SKU-1","quantity":2}]}'
)
order = parse_order(valid)
assert order.customer_id == "C-42"

invalid_duplicate = (
    b'{"customerId":"C-42",'
    b'"customerId":"C-99",'
    b'"items":[{"sku":"SKU-1","quantity":2}]}'
)
try:
    parse_order(invalid_duplicate)
except ValueError:
    pass
else:
    raise AssertionError("Duplicate keys must be rejected")
~~~

Kiểm thử validation cần thêm cases về số lớn, nested duplicates, BOM, encoding và unauthorized reference; xem ma trận ở cuối bài.

## 12. Node.js/Express: cấu hình JSON body parser và giới hạn còn lại

Trong Node.js, `JSON.parse` là data parser, **không tự tạo class runtime tùy ý theo tên trong JSON**. Nhưng nó có các lựa chọn/giới hạn cần hiểu: duplicate keys không tự bị từ chối, số lớn thường được biểu diễn bằng `Number`, và `JSON.parse` không kiểm business schema.

### 12.1. Ví dụ Express endpoint với parser limits

~~~javascript
import express from "express";

const app = express();

const parseJson = express.json({
  type: "application/json",
  strict: true,         // Chỉ nhận JSON object/array tại root.
  limit: "16kb",
  inflate: false        // Không nhận compressed body ở middleware này.
});

function exactlyKeys(obj, expected) {
  if (obj === null ||
      typeof obj !== "object" ||
      Array.isArray(obj) ||
      Object.getPrototypeOf(obj) !== Object.prototype) {
    return false;
  }
  const keys = Object.keys(obj);
  return keys.length === expected.length &&
    expected.every((key) =>
      Object.prototype.hasOwnProperty.call(obj, key)
    );
}

function validCustomerId(value) {
  if (typeof value !== "string") return false;
  const match = /^C-[0-9]{1,12}$/u.exec(value);
  // So sánh toàn match: '$' có thể khớp trước newline cuối.
  return match?.[0] === value;
}

app.post(
  "/api/orders",
  (req, res, next) => {
    if (!req.is("application/json")) {
      return res.status(415).json({ error: "Unsupported media type" });
    }
    next();
  },
  parseJson,
  (req, res) => {
    const body = req.body;
    if (!exactlyKeys(body, ["customerId", "items"]) ||
        !validCustomerId(body.customerId) ||
        !Array.isArray(body.items) ||
        body.items.length === 0 ||
        body.items.length > 20) {
      return res.status(400).json({ error: "Invalid order" });
    }

    for (const item of body.items) {
      if (!exactlyKeys(item, ["sku", "quantity"]) ||
          typeof item.sku !== "string" ||
          !matchesEntireAsciiSku(item.sku) ||
          !Number.isInteger(item.quantity) ||
          item.quantity < 1 ||
          item.quantity > 100) {
        return res.status(400).json({ error: "Invalid item" });
      }
    }

    // Chỉ sau đây mới lookup customerId theo actor/tenant.
    // Không tự gán ownerId/status từ JSON body.
    return res.status(202).json({ accepted: true });
  }
);
~~~

### 12.2. Những điểm cần sửa/thêm khi đưa vào production

- `strict: true` trong Express JSON middleware thường giới hạn **root là object/array**; nó **không** đồng nghĩa reject duplicate keys, unknown nested fields hoặc mọi parser differential.
- `limit` giới hạn body được middleware nhận, nhưng cần có **limits tại gateway, ingress và sau mọi decompression**; `inflate: false` là chính sách minh họa nếu không hỗ trợ compressed bodies.
- `req.is("application/json")` minh họa media-type policy; nếu API cần `application/*+json` thì phải cấu hình và test riêng.
- `JSON.parse` thông thường có thể giữ value cuối của duplicate member, vì vậy **ví dụ này CHƯA đáp ứng strict duplicate-key rejection**. Nếu endpoint yêu cầu bảo đảm ấy, phải dùng **parser/tokenizer có duplicate detection trước materialization** hoặc một strict JSON implementation được kiểm thử. Không “khắc phục” bằng `Object.keys` sau parse.
- `Object.getPrototypeOf(obj) === Object.prototype` giả định plain JSON-created objects của same realm; nếu dùng custom reviver/cross-realm objects cần contract khác.
- `JSON.parse` có thể parse escaped control characters trong string; sau parse chúng vẫn cần sink validation.
- Mã này không tự thực hiện schema validation với JSON Schema, xác thực caller, authorization hoặc database write. Dòng phản hồi `202` chỉ minh họa endpoint nhận DTO.
- Production nên có error middleware cho malformed JSON, body too large và invalid content encoding; không trả raw parser stack traces.
- Kiểm tra SKU sử dụng helper `matchesEntireAsciiSku` được định nghĩa ở phần ngay dưới, với điều kiện **toàn match bằng toàn input**, tránh chấp nhận một tiền tố khi chuỗi có newline cuối.

### 12.3. Tránh bẫy anchor `$` trong JavaScript

Một JS regex có `$` đôi khi khớp trước line terminator cuối. Với validator ASCII, có thể bảo đảm toàn chuỗi bằng:

~~~javascript
function matchesEntireAsciiSku(value) {
  if (typeof value !== "string") return false;
  const match = /^SKU-[A-Z0-9-]{1,24}$/u.exec(value);
  return match?.[0] === value;
}
~~~

Thay biểu thức `/^SKU-[A-Z0-9-]{1,24}$/u.exec(item.sku)` ở endpoint bằng `matchesEntireAsciiSku(item.sku)` nếu triển khai. **Đừng giả định `^...$` có cùng end-of-input semantics trên tất cả regex engines**, đặc biệt với newline/multiline.

### 12.4. Không dùng reviver như trình nạp arbitrary classes

`JSON.parse(text, reviver)` có thể biến giá trị theo callback của developer. Nếu callback chọn `constructor`, `className` hoặc gọi các module/service từ field do user gửi, đó là **bề mặt object construction** mới; không phải khả năng bắt buộc của JSON grammar.

Ưu tiên parse data-only, kiểm DTO rồi tạo domain objects bằng logic cố định.

## 13. Java/Jackson: strict duplicate detection và parser constraints

Với Java, Jackson có thể cấu hình **đọc JSON nghiêm ngặt hơn** bằng các tính năng của `JsonFactory`, `ObjectMapper` và những ràng buộc parser có sẵn theo version.

### 13.1. Ví dụ Jackson 2.15+ (minh họa API)

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .streamReadConstraints(StreamReadConstraints.builder()
        .maxNestingDepth(20)
        .maxStringLength(4096)
        .maxNumberLength(64)
        .build())
    .build();

ObjectMapper mapper = new ObjectMapper(factory);

mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
mapper.disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT);

// HTTP layer đã giới hạn bytes và Content-Type.
// DTO class nên chỉ chứa các input fields client được phép gửi.
// OrderInput dto = mapper.readValue(rawBytes, OrderInput.class);
~~~

**Phiên bản và khả năng hỗ trợ:** `StreamReadConstraints` với các limit methods minh họa tính năng của Jackson hiện đại (từ dòng 2.15 trở lên); xác nhận version/thư viện thực của dự án vì API và mặc định có thể thay đổi.

### 13.2. Vì sao các cấu hình này quan trọng?

- `STRICT_DUPLICATE_DETECTION` kiểm việc lặp tên member tại parser, **trước khi** tạo Java object/map.
- `maxNestingDepth` giới hạn cấu trúc lồng sâu.
- `maxStringLength` và `maxNumberLength` giới hạn một số token trước khi mapping.
- `FAIL_ON_UNKNOWN_PROPERTIES` giảm rủi ro overposting nếu DTO chỉ định nghĩa approved fields.
- `FAIL_ON_TRAILING_TOKENS` không cho một document hợp lệ bị nối thêm token khác sau đó.
- `ACCEPT_FLOAT_AS_INT` bị tắt để hạn chế chuyển số thập phân thành integer theo cách không mong muốn.

**Đây chưa phải một validator nghiệp vụ hoàn chỉnh.** Cần kiểm null, required fields, collection sizes, enum/bounds, Unicode, type coercions, authorization và cách tạo domain objects.

### 13.3. Không bật parser leniency tùy ý

Jackson có các options cho comments, single quotes, unquoted field names, trailing commas và non-numeric numbers. Chúng có use case trong các file cấu hình do developer kiểm soát, nhưng không nên bật chỉ để “nhận được nhiều dữ liệu hơn” ở public API.

Nếu bộ phận proxy/WAF dùng strict JSON parser, còn backend Jackson bật lenient features, một input có thể được **phân tích khác nhau** hoặc bypass bước kiểm tra dựa trên JSON object.

### 13.4. DTO mapping và polymorphic types

Không bật broad default typing hay cho client chỉ định arbitrary class names. Với polymorphic DTOs, dùng **known subtype allowlist/discriminator**. Một class có trên classpath không đồng nghĩa được phép nhận từ client; deserialization hooks hoặc setters cũng có thể gây side effects.

### 13.5. Giới hạn số lượng fields và arrays

Các limits `maxNestingDepth`, `maxStringLength`, `maxNumberLength` **không tự giới hạn** tổng số members trong object hoặc số phần tử array theo business contract. Đặt **max collection size** ở schema hoặc streaming validation layer và **max input bytes** trước parse. Nếu threats cần chặn trước allocation, dùng parser-level token counting/cancellation.

## 14. Go encoding/json: DisallowUnknownFields không chống duplicates

Go thư viện chuẩn có `encoding/json` và API streaming decoder. Có thể kiểm các điều kiện cơ bản, nhưng cần hiểu chính xác điều nó **không** làm.

### 14.1. Ví dụ một JSON object, unknown-field rejection, body cap

~~~go
package api

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
)

type ItemInput struct {
    SKU      string `json:"sku"`
    Quantity int    `json:"quantity"`
}

type OrderInput struct {
    CustomerID string      `json:"customerId"`
    Items      []ItemInput `json:"items"`
}

func DecodeOrder(w http.ResponseWriter, r *http.Request) (OrderInput, error) {
    var input OrderInput

    // Chặn input quá lớn trong khi đọc, không phụ thuộc
    // vào Content-Length do client gửi.
    r.Body = http.MaxBytesReader(w, r.Body, 16<<10)

    dec := json.NewDecoder(r.Body)
    dec.DisallowUnknownFields()

    if err := dec.Decode(&input); err != nil {
        return input, err
    }

    // Từ chối việc có thêm JSON value sau root object.
    var extra json.RawMessage
    if err := dec.Decode(&extra); err != io.EOF {
        if err == nil {
            return input, errors.New("Trailing JSON value")
        }
        return input, err
    }

    if input.CustomerID == "" ||
        len(input.Items) == 0 ||
        len(input.Items) > 20 {
        return input, errors.New("Invalid order shape")
    }

    // Cần kiểm thêm item SKU, quantity, ID format và authz.
    return input, nil
}
~~~

### 14.2. Điều ví dụ Go không giải quyết

- `DisallowUnknownFields` chỉ áp khi decode vào struct tương ứng; nó **không bảo đảm từ chối duplicate members**.
- `encoding/json` v1 có cơ chế matching field names và xử lý duplicates phụ thuộc trường/kiểu; có thể có **case-insensitive matching**, nên cần review nếu API yêu cầu exact property names.
- Cấu trúc `int` không thể hiện việc property **vắng mặt** so với được gửi bằng 0; dùng pointers/optional types/validation nếu phải phân biệt.
- Một API có thể cần từ chối JSON `null` tại root; decode `null` vào một số Go destination types có thể không có effect mong muốn.
- `http.MaxBytesReader` giới hạn bytes đọc qua body wrapper; nếu có layer decompress, phải giới hạn **expanded body** ở đúng boundary.
- Go `encoding/json` trong ví dụ **không cung cấp một max-depth config trực tiếp tùy chỉnh** như `StreamReadConstraints` của Jackson; nếu cần depth/token limit, dùng streaming token validation hoặc parser có quota đã kiểm thử.
- Đừng dùng `json.Unmarshal` hoặc `Decode` với `map[string]interface{}` rồi phụ thuộc `float64` để giữ mọi large integer chính xác. Cân nhắc `json.Number`, typed integers/decimal handling và range policy.

### 14.3. Khi yêu cầu strict duplicate/exact casing

Nếu contract là **duplicate-key rejection** và **case-sensitive exact JSON property names**, không thể chỉ bật `DisallowUnknownFields` rồi tuyên bố đã đạt. Cần token-level verification hoặc thư viện/format validator cung cấp đúng bất biến, và test cả nested duplicates/aliases.

## 15. .NET System.Text.Json: depth, trailing commas, comments và DTO

Với .NET, `System.Text.Json` thường được dùng để parse JSON thành DTOs. Có nhiều options giúp giới hạn behavior, nhưng **strict duplicate-key handling và business schema vẫn cần được đánh giá riêng**.

### 15.1. Ví dụ .NET 8+ với typed DTO và unknown fields

~~~csharp
using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Serialization;

public sealed record ItemInput(
    [property: JsonPropertyName("sku")] string Sku,
    [property: JsonPropertyName("quantity")] int Quantity
);

public sealed record OrderInput(
    [property: JsonPropertyName("customerId")] string CustomerId,
    [property: JsonPropertyName("items")] List<ItemInput> Items
);

public static class JsonInputBoundary
{
    public static OrderInput Parse(ReadOnlySpan<byte> jsonBytes)
    {
        if (jsonBytes.Length == 0 || jsonBytes.Length > 16384)
            throw new ArgumentException("Body size rejected");

        var options = new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = false,
            AllowTrailingCommas = false,
            ReadCommentHandling = JsonCommentHandling.Disallow,
            MaxDepth = 16,
            UnmappedMemberHandling =
                JsonUnmappedMemberHandling.Disallow
        };

        var input = JsonSerializer.Deserialize<OrderInput>(
            jsonBytes, options);

        if (input is null ||
            input.CustomerId is null ||
            input.Items is null ||
            input.Items.Count < 1 ||
            input.Items.Count > 20)
            throw new ArgumentException("Invalid order structure");

        // Kiểm string formats, item quantity, ownership, authz sau đây.
        return input;
    }
}
~~~

### 15.2. Những giới hạn chính

- `JsonUnmappedMemberHandling.Disallow` minh họa API **.NET 8+**; dự án phiên bản cũ có options khác hoặc cần manual validation.
- `MaxDepth` giúp hạn chế nesting; **không giới hạn tổng array elements** hay kích thước mọi field theo nghiệp vụ.
- `PropertyNameCaseInsensitive = false` giảm alias cases theo property matching, không tự kiểm một số dạng duplicate JSON member name có ý nghĩa giống nhau qua custom naming policies.
- `System.Text.Json` không tự cung cấp một switch `reject all duplicate keys` trong cấu hình minh họa. Với requirement này, dùng **Utf8JsonReader/token validation** hoặc thư viện có strict duplicate detection trước DTO mapping.
- Serializer có thể xử lý missing required properties theo khác biệt version/model attributes; luôn test missing/null/empty/range fields.
- Custom converters và polymorphic configuration có thể có side effects hoặc type selection; review chúng như **interpreter/constructor boundaries**.
- Input cap ở method này chỉ là defense in depth; HTTP endpoint vẫn cần enforce trước khi nạp dữ liệu vào memory.

## 16. PHP json_decode: JSON data khác PHP object serialization

PHP có `json_decode` cho JSON data. Không thay bằng `unserialize` với dữ liệu người dùng chỉ vì một tiện ích nội bộ từng lưu objects dạng PHP serialization.

### 16.1. Ví dụ JSON decode với depth và exception handling

~~~php
<?php
function decodeInput(string $raw): object {
    if (strlen($raw) === 0 || strlen($raw) > 16384) {
        throw new InvalidArgumentException("Invalid input size");
    }

    $data = json_decode(
        $raw,
        false,                // Root JSON object -> stdClass
        16,                   // Max nesting depth
        JSON_THROW_ON_ERROR
    );

    if (!$data instanceof stdClass) {
        throw new InvalidArgumentException("Expected object root");
    }

    $keys = array_keys(get_object_vars($data));
    sort($keys, SORT_STRING);
    if ($keys !== ["customerId", "items"]) {
        throw new InvalidArgumentException("Unexpected fields");
    }

    if (!is_string($data->customerId) ||
        !is_array($data->items) ||
        count($data->items) < 1 ||
        count($data->items) > 20) {
        throw new InvalidArgumentException("Invalid order");
    }

    // Cần kiểm sâu items, numeric bounds và authorization.
    return $data;
}
~~~

### 16.2. Giới hạn PHP cần lưu ý

- `JSON_THROW_ON_ERROR` chuyển lỗi parse thành exception, không biến dữ liệu thành trusted.
- `depth` giới hạn nesting; byte/body limits vẫn cần áp ở HTTP boundary.
- `json_decode` **không có tùy chọn đơn giản ở ví dụ để reject duplicate keys**. Nếu API nhạy với duplicates, dùng strict parser hoặc pre-binding token validation được kiểm thử.
- `json_decode(..., true)` trả PHP arrays cho cả JSON objects và arrays, nên nếu cần **phân biệt root object/list**, kiểu data và shape phải được kiểm đúng.
- Số lớn cần policy xử lý chính xác, ví dụ `JSON_BIGINT_AS_STRING` khi thích hợp; không ngầm tin JSON integer đã giữ precision ở mọi runtime.
- Dữ liệu phù hợp format vẫn cần authorization và output encoding.

## 17. JSON Schema: bổ sung schema, không thay parser configuration

**JSON Schema** có thể mô tả shape/type/ranges/required/properties và giúp tạo hợp đồng API rõ hơn. Nhưng nó hoạt động **trên giá trị đã parse**, nên không thay được tất cả kiểm soát parser-level.

### 17.1. Ví dụ schema cho request body

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["customerId", "items"],
  "properties": {
    "customerId": {
      "type": "string",
            "pattern": "^C-[0-9]{1,12}(?![\\s\\S])",
      "maxLength": 14
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["sku", "quantity"],
        "properties": {
          "sku": {
            "type": "string",
            "pattern": "^SKU-[A-Z0-9-]{1,24}(?![\\s\\S])",
            "maxLength": 28
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          }
        }
      }
    }
  }
}
~~~

### 17.2. Giới hạn cần hiểu

- Hai `pattern` minh họa dùng **negative lookahead cuối chuỗi** `(?![\\s\\S])` để đòi end-of-input, tránh một số regex engines coi dấu `$` là vị trí trước final newline. Khi khai báo trong JSON text, cần escape dấu backslash đúng cách. Nếu regex dialect/validator không hỗ trợ pattern này, nên dùng một field validator có full-match semantics tương đương và tests.
- JSON Schema trên object đã được materialized **không phát hiện được** duplicate keys nếu parser đã ghi đè/bỏ duplicates.
- Schema `type: integer`/`number` phụ thuộc JSON Schema validator và data representation; kiểm precision/coercion rules thực tế, đặc biệt ở JavaScript.
- `pattern` sử dụng regex semantics theo hệ sinh thái/schema implementation, cần review **ReDoS** và Unicode behavior.
- `additionalProperties: false` chặn extra fields **sau parse**; không tự chặn unknown JSON grammar extensions ở parser.
- Remote `$ref` resolution, nếu được validator triển khai, là **network/file trust boundary** cần allowlist/cache/offline policy và SSRF prevention. Không tự fetch URI do attacker kiểm soát chỉ vì schema chứa reference.
- JSON Schema không kiểm actor có quyền với `customerId` hoặc SKU hay không.

### 17.3. Một pipeline có hai loại validation

~~~text
HTTP bytes + Content-Type/Encoding
      |
      v
Strict JSON grammar + duplicate rejection + resource caps
      |
      v
JSON Schema / typed DTO / data contract
      |
      v
Domain & authorization
      |
      v
Safe downstream operations
~~~

## 18. Prototype pollution và object merge sau JSON.parse

JSON text có thể chứa keys đặc biệt:

~~~json
{
  "__proto__": {"isAdmin": true}
}
~~~

**`JSON.parse` không tự làm `Object.prototype` bị thay đổi trên toàn hệ thống chỉ vì thấy key ấy.** Rủi ro thường xuất hiện **sau parse**, khi code/library merge, copy properties, resolve dotted paths hoặc tạo object động theo keys do user kiểm soát.

### 18.1. Ví dụ không nên làm

~~~javascript
const input = JSON.parse('{"__proto__":{"isAdmin":true}}');
const target = {};

// KHÔNG NÊN dùng arbitrary untrusted keys để merge vào
// những objects mang configuration hoặc quyền.
Object.assign(target, input);
~~~

Tùy runtime/API, setter `__proto__` có thể thay prototype của **target**, không nhất thiết mọi object global. Recursive deep-merge libraries có thể có tác động khác. Cần **đánh giá chính xác sink**, không khẳng định một thao tác JSON.parse đã là exploit.

### 18.2. Chọn field allowlist theo command

~~~javascript
function toPublicProfileDto(input) {
  if (input === null ||
      typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Expected object");
  }

  const fields = Object.keys(input);
  if (fields.length !== 2 ||
      !fields.includes("displayName") ||
      !fields.includes("bio")) {
    throw new TypeError("Unexpected fields");
  }

  if (typeof input.displayName !== "string" ||
      typeof input.bio !== "string") {
    throw new TypeError("Invalid field types");
  }

  return {
    displayName: input.displayName,
    bio: input.bio
  };
}
~~~

DTO trả về chỉ chứa **hai fields được ứng dụng duyệt**; không copy arbitrary keys từ input vào domain object có trạng thái quyền.

### 18.3. Không dùng sanitizer chung thay schema

Một blacklist các keys `__proto__`, `constructor`, `prototype` có thể là một lớp bổ sung cho use case nhận dictionary tự do, nhưng **field allowlist** rõ ràng và tránh dynamic deep merge là lựa chọn ưu tiên với API commands có schema cố định.

## 19. JSON parser và object construction: không cho data tự chọn class

Một JSON parser thuần tạo ra **primitives, arrays và objects/maps** theo grammar; nhưng thư viện object mapping có thể thêm tính năng **polymorphism, custom constructors, converters hoặc default typing**.

### 19.1. Rủi ro từ type discriminator không kiểm soát

~~~json
{
  "type": "DangerousRuntimeClass",
  "arguments": {
    "path": "/internal/resource"
  }
}
~~~

JSON này có thể đúng về cú pháp. Nguy cơ bắt đầu khi application dùng `type` để nạp lớp runtime, gọi constructor hoặc tạo một object có capability ngoài use case.

~~~text
Untrusted JSON value
   |
   v
Dynamic class / module lookup
   |
   v
Object construction and custom hooks
   |
   v
Potential side effects before business validation
~~~

Không nên để client gửi tên class, module import path, function name hoặc serialized native object rồi nhờ JSON mapper dựng giúp.

### 19.2. An toàn hơn: explicit variants

~~~json
{
  "kind": "text",
  "data": { "text": "Xin chào" }
}
~~~

Mapping ứng dụng:

~~~text
kind="text"  -> TextBlockInput với shape đã định
kind="image" -> ImageBlockInput với assetId đã duyệt
unknown      -> reject
~~~

Với `image`, server vẫn kiểm **assetId có thuộc actor/tenant và có quyền sử dụng**. Discriminator đúng enum không tự cho phép user đụng tới mọi asset.

### 19.3. Không dùng JSON parser thay object deserialization an toàn

Các cơ chế như Python `pickle`, PHP `unserialize` hoặc Java native `ObjectInputStream` có bề mặt khác với data-only JSON; **không dùng chúng để đọc external JSON-adjacent payloads**. Với polymorphic mapper hay custom reviver, audit behavior thực vì một JSON document có thể dẫn tới object graph có logic/side effects.

## 20. Parser differentials giữa gateway, WAF, API và worker

Một request có thể đi qua **CDN, WAF, API gateway, reverse proxy, framework JSON middleware và service/worker**. Mỗi thành phần có parser hoặc data model riêng.

### 20.1. Khi hai tầng hiểu cùng bytes khác nhau

Ví dụ:

~~~json
{
  "tenantId": "tenant-A",
  "tenantId": "tenant-B"
}
~~~

Nếu gateway chọn `tenant-A` để kiểm rule nhưng backend chọn `tenant-B` để truy vấn dữ liệu, security check đã áp trên **đối tượng khác**. Tương tự:

- Gateway parse number rất lớn thành exact integer, backend dùng float làm tròn.
- Gateway reject comments nhưng backend chấp nhận một JSON extension.
- WAF chuẩn hóa Unicode key, backend không normalize.
- Một tầng dùng exact case matching, tầng khác bind `Role` thành property `role`.
- Worker đọc lại một JSON blob lưu trữ bằng mapper/version khác API producer.

### 20.2. Canonical representation cần dựa trên data contract

Đối với những trường nhạy cảm như `role`, `tenantId`, `ownerId`, `amount` hoặc `accountId`:

1. Dùng **cùng accepted JSON profile** hoặc một biên chuyển đổi đã được kiểm chứng.
2. Từ chối duplicate member names trước khi một tầng mất occurrence information.
3. Dùng exact key names/casing hoặc collision policy nhất quán.
4. Không cho phép gateway và backend sử dụng những numeric coercion rules khác nhau mà ảnh hưởng authorization.
5. Các biện pháp ở WAF chỉ là defense in depth; backend vẫn phải tự validate/authorize.
6. Nếu proxy rewrite/transcode JSON, phải test rằng identity, amount, keys và signed bytes giữ đúng semantics.

### 20.3. Body parsing ở một tầng không làm tầng sau đáng tin

Ngay cả khi WAF báo `parsedAsJson=true`, service vẫn phải kiểm DTO và quyền của tài nguyên. WAF có thể không hiểu custom data model, không nắm database ownership, hoặc không áp parser policy giống application.

### 20.4. Stored payload và second-order risks

Một API có thể lưu raw JSON rồi queue worker khác đọc sau. Nếu producer kiểm body bằng parser A còn consumer xử lý bằng parser B, sự khác biệt có thể xảy ra **ở lần tiêu thụ sau**, khi worker có quyền cao hơn. **Persisted data không tự trở thành dữ liệu tin cậy**.

## 21. Chữ ký, cache key và canonical JSON

Khi một API sử dụng HMAC/signature hoặc lấy hash của JSON làm cache key/idempotency key, cần phân biệt hai cách ký:

- **Ký raw bytes**: verifier phải kiểm đúng bytes đã ký, không parse rồi serialize lại tùy ý.
- **Ký canonicalized JSON**: signer và verifier phải dùng **cùng canonicalization specification/implementation** và chỉ chấp nhận input trong tập hợp được định nghĩa.

### 21.1. Cùng dữ liệu nhưng khác raw bytes

~~~json
{"a":1,"b":2}
~~~

~~~json
{
  "b": 2,
  "a": 1
}
~~~

Hai documents có thể tạo cùng một data object nếu keys duy nhất và number semantics tương đương, nhưng **raw bytes khác nhau**; raw-byte signatures sẽ khác.

### 21.2. Không tự “sort keys rồi stringify” làm canonicalizer tổng quát

Một canonicalization scheme cần quy định:

- Thứ tự member names và Unicode handling.
- Cách biểu diễn numbers và negative zero.
- Escape rules, whitespace và control characters.
- Duplicate members có bị từ chối hay không.
- Chuỗi Unicode và unpaired surrogate policy.
- Giới hạn depth/bytes/CPU trước bước ký.

Có những chuẩn canonical JSON như **JSON Canonicalization Scheme (JCS, RFC 8785)**, nhưng chỉ nên dùng qua implementation đã được kiểm tra tương thích với producer/verifier và data model. **Không tự đặt luật canonicalization theo mỗi ngôn ngữ rồi tin hai chữ ký sẽ giống nhau**.

### 21.3. Verify trước semantic processing không cần thiết

Nếu protocol ký raw payload, có thể giới hạn size và **verify authentication of bytes trước khi làm những công việc parse phức tạp**. Nếu protocol yêu cầu xác định metadata từ JSON để chọn key, cần parse tối thiểu trong parser an toàn với giới hạn và không trao cho fields do attacker chọn quyền dùng key tùy ý.

Không dùng native object deserialization để lấy field `keyId` rồi mới verify signature. Không cho `keyId` trở thành URL/key path không kiểm soát.

### 21.4. Cache keys không thể bỏ qua actor/tenant

Một API response phụ thuộc `tenantId`, credentials hoặc query variables không được public-cache chỉ theo URL `/api/search`. Cache policy phải dựa trên **phân loại dữ liệu và những biến quyết định response**, và không coi JSON body parser đã bảo vệ sự riêng tư.

## 22. PATCH, JSON Merge Patch và “null” không phải một phép cập nhật chung

Nhiều API dùng JSON làm body cho `PUT`/`PATCH`. Khi đó parser configuration chỉ là bước đầu; phải phân biệt **field vắng mặt, field có null, field có value** theo protocol.

### 22.1. Ví dụ update field

~~~json
{
  "displayName": "Tên mới",
  "isAdmin": true
}
~~~

Nếu endpoint chỉ cho user sửa `displayName`, trường `isAdmin` phải bị **từ chối** theo DTO allowlist. Parser có thể đọc Boolean `true` hoàn toàn hợp lệ về cú pháp, nhưng **không được tự đổi user role**.

### 22.2. JSON Merge Patch khác JSON Patch

- **JSON Merge Patch (RFC 7396)** có ngữ nghĩa riêng, trong đó `null` thường biểu thị xóa member khi áp patch lên object theo thuật toán.
- **JSON Patch (RFC 6902)** biểu diễn các operations như `add`, `remove`, `replace`, `test` với JSON Pointer paths.
- Một endpoint `PATCH` tùy biến có thể dùng quy tắc khác hoàn toàn.

**Đừng lấy JSON body làm patch rồi deep merge mọi keys vào domain entity** khi chưa định nghĩa protocol, allowed paths và quyền với từng field. Với JSON Patch, validate op/path/value và kiểm path có chạm resource/field server-owned không.

### 22.3. JSON Pointer/path cũng là cú pháp

Một patch path có thể chứa escaping theo JSON Pointer và có quy tắc chọn phần tử trong arrays. Không tự nối hoặc decode path lặp bằng những cách khiến policy kiểm một field nhưng patch engine sửa field khác. Dùng implementation đã kiểm thử và **allowlist paths**, không nhận arbitrary object property traversal.

### 22.4. Kiểm cùng một state dưới transaction

Parser/schema validation không giải quyết race conditions: tài nguyên có thể đã đổi owner/status trước khi patch commit. Authorization và business constraints quan trọng cần kiểm **trong transactional context** khi phù hợp.

## 23. Streaming JSON, NDJSON và nhiều documents

API có thể nhận rất nhiều records; nếu parse tất cả vào một tree trước validation, có thể dùng nhiều RAM. **Streaming/token parsers** giúp kiểm cấu trúc và kích thước trong khi đọc, nhưng phải chọn đúng định dạng.

### 23.1. JSON document chuẩn và NDJSON là hai formats khác nhau

Một JSON array:

~~~json
[
  {"id": "A"},
  {"id": "B"}
]
~~~

NDJSON thường là **mỗi dòng một JSON record**:

~~~text
{"id":"A"}
{"id":"B"}
~~~

Không cho một endpoint nhận lẫn cả hai theo cách đoán format khi một tầng có policy khác. NDJSON cần protocol/Content-Type riêng, **record size limits, total records/batch và parsing per line**. Newline trong JSON string có thể được escape hợp lệ, không được nhầm với record separator.

### 23.2. Streaming decoder phải từ chối trailing data khi chỉ cần một document

Nhiều APIs decode một JSON value rồi trả ngay. Nếu body chứa **một document hợp lệ kèm data khác**, phải bảo đảm không bỏ trailing tokens. Go decoder ví dụ đã đọc thêm lần nữa để kiểm `io.EOF`; Jackson có `FAIL_ON_TRAILING_TOKENS` cho use case tương ứng.

### 23.3. Streaming không tự chặn DoS

Một streaming parser vẫn có thể:

- Đọc quá nhiều records nếu không có batch cap;
- Gặp một string token khổng lồ;
- Chấp nhận các nested arrays quá sâu;
- Giữ cache/backpressure queue quá lớn;
- Tạo một số lượng business writes không giới hạn.

Cần phối hợp **per-record limits, total request/job budgets, incremental validation và backpressure**.

### 23.4. Không gửi side effects trước khi toàn bộ command được kiểm

Nếu endpoint xử lý một JSON array rồi **ghi DB từng item khi đang parse**, một item lỗi ở cuối có thể để lại partial state ngoài ý định. Thiết kế rõ **transaction/atomicity/idempotency**, hoặc định nghĩa partial-success semantics có kiểm soát và báo cáo đủ cho client.

## 24. Error handling: phân biệt syntax, contract và authorization

Các lỗi thường gặp:

| Loại | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Media type | `Content-Type` không được hỗ trợ | Từ chối theo HTTP/API policy, thường 415. |
| Encoding | UTF-8 lỗi hoặc Content-Encoding không hỗ trợ | Từ chối, không tự decode fallback tùy ý. |
| Syntax | Trailing comma, malformed JSON, trailing tokens | Trả lỗi input 4xx, không có business side effects. |
| Parser strictness | Duplicate keys, nonstandard numbers | Từ chối tại parser boundary. |
| Resource limits | Body/depth/string/items vượt giới hạn | Từ chối sớm; code/status theo API contract, tránh leak. |
| Schema | Thiếu required field, wrong type, unknown field | Trả validation error có cấu trúc. |
| Business | Quantity ngoài range, unsupported enum | Từ chối command theo domain rules. |
| Authorization | Actor thiếu quyền với record/tenant | Deny theo security policy, tránh rò existence. |
| Downstream | DB/network timeout hoặc conflict | Không lộ raw SQL, credentials, stack traces. |

### 24.1. Không trả raw parse exception cho client

Các lỗi parse có thể chứa snippets từ payload. Nếu body có PII/tokens, việc phản hồi raw exception hoặc log full document có thể rò dữ liệu. Sử dụng message ngắn và reason code cố định; chi tiết debug nội bộ phải tuân access control.

### 24.2. Không fallback sang parser lỏng khi strict parse lỗi

Một pattern anti-pattern:

~~~text
try strict JSON
catch:
  try permissive JSON / YAML / JavaScript eval
~~~

Điều này mở thêm đường diễn giải sau khi strict parser đã từ chối. Với public API, **fail closed** là mặc định tốt; hỗ trợ legacy format phải là một **endpoint/version có hợp đồng riêng**.

### 24.3. Lỗi validation không được tạo side effects

Nếu parser/schema từ chối body, **repository writes, payments, emails, remote API calls hoặc privileged class construction** không được diễn ra. Trong integration tests, dùng mocks/spies để kiểm số lần gọi bằng 0.

## 25. Logging, observability và secrets

Đo an toàn parser bằng telemetry:

- Parser reject rate theo **reason code**;
- Duplicate-key/unsupported-number/invalid-encoding counts;
- Max body bytes/depth/field count được chạm tới;
- Parse latency và memory pressure;
- Số request bị chặn do unknown fields/schema errors;
- Sự khác biệt giữa gateway parse decision và backend parse decision;
- Những request bị từ chối ở ingress nhưng vẫn xuất hiện trong worker queue;
- Retry/poison message counts sau khi stored JSON được đọc lại.

### 25.1. Ví dụ structured event

~~~json
{
  "requestId": "req-example-008",
  "endpoint": "POST /api/orders",
  "decision": "reject",
  "stage": "json_parser",
  "reasonCode": "DUPLICATE_MEMBER",
  "rawBytes": 326,
  "schemaVersion": "order-create-v2"
}
~~~

Dữ liệu minh họa; **không mặc định ghi raw body, `Authorization`, cookies, card data hoặc thông tin cá nhân**. Nếu cần evidence cho sự cố, áp chính sách retention và access controls riêng.

### 25.2. Log forging với JSON strings

Sau parse, một string chứa escaped `\n` có thể trở thành newline thực. Nếu ứng dụng nối nó vào một log line, có thể tạo **dòng log giả**. Dùng structured logging và tránh raw string interpolation vào format logs có control chars.

### 25.3. Không deep serialize toàn bộ object để debug

Một DTO lớn có nested cycles hoặc custom getters có thể làm logging chậm hoặc lộ secrets. Giới hạn log fields và độ dài, không gọi `toString()` trên arbitrary object graphs trước khi kiểm dữ liệu.

## 26. Case study: gateway và backend khác cách xử lý duplicate keys

Giả sử một dịch vụ xử lý yêu cầu thay đổi tùy chọn thanh toán của user. Gateway áp chính sách:

~~~text
Only allow paymentMethod = "standard" for an unverified actor.
~~~

Client gửi JSON có **hai lần xuất hiện**:

~~~json
{
  "paymentMethod": "standard",
  "paymentMethod": "priority"
}
~~~

### 26.1. Vấn đề kiến trúc

Nếu gateway dùng **first-wins** để check policy còn backend parser dùng **last-wins**, backend sẽ thấy một lệnh có ý nghĩa khác với lệnh gateway vừa chấp nhận. Đây là **parser differential**, không phải bằng chứng mọi gateway đều gặp lỗi; nó phụ thuộc đúng cách parse và policy được cấu hình.

### 26.2. Sửa ở đâu?

1. Gateway **từ chối duplicate keys** ở mọi object level nếu đang parse JSON để thực thi policy.
2. Backend cũng dùng strict duplicate policy; không dựa hoàn toàn vào gateway.
3. Định nghĩa accepted JSON profile chung cho các clients/producers/consumers.
4. Dùng typed DTO với `paymentMethod` enum và kiểm actor có quyền chọn từng option.
5. Thực hiện business authorization ở backend, không chỉ ở WAF/gateway.
6. Test cùng fixture qua **đúng protocol/topology/version** đang deploy.
7. Kiểm stored events và queue workers: không cho một parser khác xử lý bytes theo nghĩa trái với producer.

### 26.3. Một bất biến có thể kiểm thử

~~~text
For every request accepted by gateway:
    gateway.paymentMethod == backend.paymentMethod
    backend.actor can use selected paymentMethod
    no side effects occur when any check fails
~~~

### 26.4. Vì sao chỉ blacklist chuỗi chưa đủ?

Chặn substring `"paymentMethod": "priority"` bằng regex trên raw JSON body có thể không bao phủ whitespace, key order, escapes hoặc duplicate members. Bảo vệ đúng là **parse một cách nhất quán và check typed values/authorization**, không dùng pattern tìm raw bytes thay parser.

## 27. Ma trận kiểm thử JSON parser configuration

Dùng **fixtures nhỏ, có kiểm soát** trong môi trường staging/lab được phép. Test nên quan sát **parser decision, DTO nhận được, business authorization và side effects**.

| Nhóm | Input/tình huống | Kỳ vọng |
| --- | --- | --- |
| Valid JSON | Một object đúng schema | Parse và DTO mapping thành công. |
| Root primitive | `"hello"`, `42`, `true` | Từ chối nếu endpoint yêu cầu object. |
| Root array | `[]` | Từ chối ở endpoint chỉ nhận object. |
| Multiple roots | `{"x":1} {"x":2}` | Từ chối trailing JSON document/tokens. |
| Trailing comma | `{"x":1,}` | Từ chối khi strict grammar. |
| Comments | JavaScript-style comments | Từ chối; không bật lenient JSON. |
| Single quotes | Object member names/values dùng single quotes | Từ chối JSON không chuẩn. |
| Unquoted keys | `{x:1}` | Từ chối JSON không chuẩn. |
| Duplicate root key | `{"role":"user","role":"admin"}` | Strict duplicate policy từ chối. |
| Duplicate nested key | Hai `quantity` trong một item | Từ chối ở mọi nesting level. |
| Key casing alias | `role` và `Role` | Không map thành cùng security field ngoài policy. |
| Unicode key variation | Precomposed/decomposed key text | Không tạo policy/mapper mismatch. |
| Missing field | Không có `customerId` | Schema/DTO từ chối. |
| Unknown field | Có `ownerId`, `isAdmin` | Từ chối hoặc xử lý theo whitelist rõ. |
| Wrong type | `"quantity": "2"` | Không tự ép nếu schema yêu cầu integer. |
| Bool as integer | `"quantity": true` | Từ chối. |
| Null | Required field bằng `null` | Từ chối theo required/non-null contract. |
| NaN/Infinity | Nonstandard JSON number tokens | Parser từ chối. |
| Large integer | Số vượt JavaScript safe integer | Dùng exact type hoặc từ chối/ràng buộc ID. |
| Decimal/exponent | `1e9999` hoặc nhiều chữ số | Parser limit/range checks từ chối nếu vượt. |
| Trailing newline | String field sau parse có newline | Field-level validation đúng, không chỉ prefix match. |
| Escaped newline | JSON `\n` hợp lệ, giá trị chứa newline thực | Sink/log/header policy chặn khi không phù hợp. |
| Raw newline | Newline chưa escape nằm trong JSON string | Strict parser từ chối. |
| Invalid UTF-8 | Bytes lỗi hoặc truncated sequence | Decoder strict từ chối. |
| BOM | UTF-8 BOM theo profile cấm | Từ chối nhất quán qua gateway/backend. |
| Unpaired surrogate | Escape `\uD800` không ghép cặp | Từ chối theo Unicode input contract. |
| Deep nesting | Arrays/objects lồng nhiều cấp | Parser depth quota từ chối. |
| Wide collection | Hàng nghìn items | Collection/batch cap từ chối. |
| Oversized raw body | Vượt ingress/body budget | Từ chối trước parse/allocate lớn. |
| Compressed expansion | Body nén nhỏ, giải nén quá lớn | Expanded-size/CPU quota từ chối. |
| Unsupported media type | `text/plain` chứa JSON | 415 hoặc lỗi tương đương theo API contract. |
| Unsupported encoding | `Content-Encoding` không được phép | Từ chối, không fallback tự động. |
| Large strings | Field dài vượt business limit | Từ chối trước downstream regex/DB work. |
| Parser mismatch | Gateway first-wins, backend last-wins | Không cho request mơ hồ vượt qua. |
| Prototype-sensitive key | `__proto__`, `constructor` | Exact DTO schema/merge policy từ chối. |
| Dynamic class metadata | `"className"` ngoài contract | Không resolve arbitrary runtime class. |
| Overposting | `"approved": true` | Không tự sửa server-owned field. |
| Cross-tenant ID | ID đúng format nhưng thuộc actor khác | Authorization từ chối. |
| JSON Merge Patch | `null` ở protected property | Không xóa field không có quyền. |
| JSON Patch | Path trỏ server-owned field | Reject path/action theo allowlist. |
| Signature mismatch | Same data, different raw bytes | Verify theo đúng signing contract. |
| Streaming records | Một record lỗi trong batch | Không tạo side effects trái atomicity policy. |
| Parser error logging | Payload có PII/tokens/newline | Không lộ raw body hoặc giả log line. |
| Timeout/concurrency | Nhiều payload gần limits | Throttling và worker budgets giữ ổn định. |

### 27.1. Dữ liệu test không nên chứa secret thật

Sử dụng dummy accounts và resource IDs; không dùng production credentials. Những thử nghiệm về depth/size/nesting nên có **hard caps và worker isolation**; không gửi payload quá lớn tới production chỉ để chứng minh một parser thiếu limit.

### 27.2. Tách các loại assertion

**Parser acceptance:** Những JSON bytes nào được coi là document hợp lệ theo profile?

**DTO acceptance:** Document hợp lệ có được map vào đúng fields/types/ranges không?

**Authorization:** Actor có được hành động với ID/resource thật không?

**No side effects on rejection:** Bất kỳ bước nào fail thì DB write, email, payment hoặc outbound request đều không chạy.

**Agreement:** Gateway, backend và worker có cùng decision/representation với các field nhạy cảm không?

### 27.3. Test positive cases

Không nên chỉ thử malformed inputs; cần bảo đảm strict config vẫn nhận:

- Những JSON documents chuẩn với whitespace hợp lệ.
- Unicode strings hợp lệ theo schema.
- Null ở những fields thực sự nullable.
- Số trong allowed range với biểu diễn cho phép.
- Valid arrays/objects trong limits.
- Một document duy nhất có trailing whitespace hợp lệ.
- Đúng media type/charset/encoding theo hợp đồng.
- Schema versions và backward-compatible data được công bố.

## 28. Unit tests cho Python strict parser ở phần 11

Đây là tests tập trung vào **input contract**, không cần một unsafe deserializer hoặc exploit payload.

~~~python
import json

def valid_order():
    return {
        "customerId": "C-42",
        "items": [{"sku": "SKU-1", "quantity": 2}],
    }

def to_bytes(value):
    return json.dumps(value, ensure_ascii=False).encode("utf-8")

def expect_rejected(raw):
    try:
        parse_order(raw)
    except ValueError:
        return
    raise AssertionError("Expected rejection")

def test_valid():
    order = parse_order(to_bytes(valid_order()))
    assert order.customer_id == "C-42"
    assert len(order.items) == 1

def test_duplicate_root():
    expect_rejected(
        b'{"customerId":"C-42","customerId":"C-99",'
        b'"items":[{"sku":"SKU-1","quantity":2}]}'
    )

def test_duplicate_nested():
    expect_rejected(
        b'{"customerId":"C-42",'
        b'"items":[{"sku":"SKU-1","quantity":1,"quantity":2}]}'
    )

def test_unknown_field():
    data = valid_order()
    data["approved"] = True
    expect_rejected(to_bytes(data))

def test_bool_is_not_integer():
    data = valid_order()
    data["items"][0]["quantity"] = True
    expect_rejected(to_bytes(data))

def test_wrong_numeric_shape():
    data = valid_order()
    data["items"][0]["quantity"] = 2.5
    expect_rejected(to_bytes(data))

def test_nonstandard_number():
    expect_rejected(
        b'{"customerId":"C-42",'
        b'"items":[{"sku":"SKU-1","quantity":NaN}]}'
    )

def test_invalid_utf8():
    expect_rejected(
        b'{"customerId":"C-42","items":[]}' + b'\xff'
    )

def test_utf8_bom():
    expect_rejected(b"\xef\xbb\xbf" + to_bytes(valid_order()))

def test_trailing_tokens():
    expect_rejected(to_bytes(valid_order()) + b' {"extra":true}')

def test_oversized_items():
    data = valid_order()
    data["items"] = data["items"] * 21
    expect_rejected(to_bytes(data))

def test_unpaired_surrogate_in_customer_id():
    expect_rejected(
        b'{"customerId":"\\ud800",'
        b'"items":[{"sku":"SKU-1","quantity":2}]}'
    )

def test_unsupported_top_level():
    expect_rejected(b'["not", "an", "order"]')
~~~

### 28.1. Vì sao test này kiểm đúng phần quan trọng?

- `reject_duplicate_members` giữ được thông tin duplicate **trước khi** tạo dict.
- `strict_int`/`strict_decimal` và field checks tách numeric grammar khỏi business type.
- Test BOM/invalid UTF-8 xác minh decoding policy.
- Root shape và unknown fields được kiểm sau data-only parse.
- Các cases có Unicode escapes, numbers và arrays không cần gọi bất kỳ code execution hook nào.

### 28.2. Test bổ sung ở integration layer

- Ứng dụng trả mã lỗi/message đúng contract, không có raw stack traces.
- API body cap được áp **trước khi** toàn bộ body được nạp.
- Gateway và backend cùng từ chối duplicate keys/invalid encoding.
- Với payload bị reject, spy/mock xác nhận **zero DB writes** và không có outbound requests.
- Business service chỉ lấy customer bằng **actor-constrained lookup**.
- Stored queue worker không chạy decoder yếu hơn endpoint nhận dữ liệu.

### 28.3. Property-based testing có giới hạn

Có thể dùng generator tạo JSON trees với max depth/nodes/bytes và các biến thể whitespace/key order để tìm chênh lệch parse. Đừng generate nesting/number tokens vô hạn: test harness cũng có thể tự gây resource exhaustion. Khi dùng differential testing giữa hai parsers, so sánh **accept/reject + giá trị bảo mật quan trọng**, không chỉ so JSON serialization cuối.

## 29. Quy trình triển khai strict parser policy

### Bước 1 — Kiểm kê consumers và producers

Liệt kê mobile/web clients, API partners, CDN/WAF, application gateways, microservices, queue workers và batch jobs đang trao đổi JSON. Ghi rõ **runtime và parser library/version/options** ở từng hop.

### Bước 2 — Định nghĩa một accepted-message profile

Chốt grammar, encoding, media type, duplicate-key policy, number representation, root shape, unknown-field policy, max body/depth/string/array limits. Nếu có API version/legacy clients, mô tả compatibility tường minh.

### Bước 3 — Enforce ở entry point và backend

Dùng HTTP ingress limits, từ chối unsupported content encodings/media types, parse JSON strict, schema/DTO validation và business authorization tại backend. **Không ủy nhiệm toàn bộ validation cho WAF**.

### Bước 4 — Ưu tiên reject ambiguity

Đặc biệt với duplicate keys, numeric coercion, malformed encoding và unknown identity fields, không auto-repair rồi chuyển một representation mới mà tầng khác có thể hiểu khác.

### Bước 5 — Loại dynamic object construction

Chỉ map vào DTO/subtypes đã được duyệt. Không để input gửi `className`/`handler` rồi resolver chọn arbitrary runtime code. Không deep merge arbitrary user fields vào entities chứa quyền.

### Bước 6 — Chạy compatibility tests

Đánh giá clients đang gửi legacy JSON extensions, duplicate keys hoặc wrong types. Sửa client để tuân contract; nếu cần migration window, dùng một version/endpoint có kiểm soát và **không tạo bypass cho cùng business action**.

### Bước 7 — Canary, metrics và rollback

Theo dõi parse error rates, latency, body size distribution, rejected duplicates và legitimate-client compatibility. Một rollback không nên mở lại parser leniency nguy hiểm trên tất cả routes chỉ để giảm số 4xx.

### Bước 8 — Retest khi nâng cấp

Một nâng cấp Node/Express, Python, Jackson, Go, .NET, PHP, gateway/WAF hoặc JSON Schema validator có thể đổi defaults, alias resolution, depth limits hoặc duplicate handling. Chạy lại **contract + parser differential + authorization regression suite**.

## 30. Những ngộ nhận thường gặp

**“JSON hợp lệ nghĩa là dữ liệu an toàn.”** Không. Parser chỉ trả dữ liệu theo grammar; business, authz và downstream sinks còn phải kiểm.

**“Bật strict mode là từ chối mọi duplicate keys.”** Không mặc định. Ví dụ Express `strict: true` chủ yếu giới hạn top-level JSON type; cần duplicate detection riêng.

**“Kiểm `Object.keys` sau parse phát hiện được duplicates.”** Không. Parser có thể đã ghi đè và bỏ occurrence information.

**“JSON object member names không phân biệt hoa thường.”** Không. JSON names là strings; một số mappers lại bind case-insensitive, nên phải xác định policy.

**“String `"123"` là number vì backend có thể ép kiểu.”** Không theo JSON grammar. Một API có thể cố ý cho coercion, nhưng không được để một tầng tự ép trong khi tầng khác không.

**“NaN và Infinity là JSON numbers chuẩn.”** Không. Một số parsers hỗ trợ extension; cần reject nếu không thuộc contract.

**“Mọi JSON integer đều giữ precision trong JavaScript Number.”** Không. Các integer lớn có thể mất độ chính xác; dùng string IDs hoặc exact numeric types.

**“JSON escaped newline không thể tạo CRLF/log injection.”** Không. Sau parse, `\n` trong JSON source có thể trở thành newline thực cần sink validation.

**“JSON parse tự gây prototype pollution khi có __proto__.”** Không mặc định. Rủi ro thường ở **dynamic merge/path assignment** sau parse.

**“Body nhỏ hơn Content-Length limit thì không thể DoS.”** Không. Decompression, deep nesting, nhiều tokens và downstream work vẫn có thể lớn.

**“Có max array length sau parse nghĩa là parser đã có memory bound.”** Không. Object có thể được allocate trước khi ứng dụng kiểm count.

**“Chỉ cần tối đa 1 MB body là đủ.”** Không. Một số inputs nhỏ vẫn có độ sâu/cấu trúc phức tạp; quotas cần nhiều chiều.

**“Từ chối comments/trailing commas là làm hỏng JSON chuẩn.”** Không. Chúng không thuộc strict JSON grammar.

**“JSON Schema phát hiện duplicate keys dù parser đã ghi đè.”** Không. Schema chỉ thấy representation mà parser trả lại.

**“Dùng JSON Schema `pattern` luôn tránh ReDoS.”** Không. Regex engine và pattern complexity phải được review, cùng input limits.

**“Chỉ cần kiểm Content-Type để biết bytes an toàn.”** Không. Content-Type là metadata; phải kiểm body, decode strict và validate.

**“JSON parser ở WAF đã kiểm nên backend không cần kiểm.”** Không. Backend là nơi xác thực quyền và có thể có parser khác; cần agreement và fail closed.

**“Sort object keys rồi JSON.stringify là đủ để ký cross-language.”** Không. Numbers, Unicode, escapes, duplicates và canonicalization rules còn phải được xác định.

**“HMAC làm dữ liệu JSON tự hợp lệ nghiệp vụ.”** Không. HMAC chứng thực bytes theo policy; không tự xác minh schema/tenant/permissions.

**“Truncation giúp input an toàn hơn.”** Không mặc định. Cắt dữ liệu có thể khiến một prefix hợp lệ che suffix sai.

**“JSON Patch có thể cập nhật mọi field mà DTO có.”** Không. Patch paths/operations phải nằm trong field/action allowlist, kèm authz.

**“Một parser exception chứng minh không có side effects.”** Không chắc nếu app đã thực thi một phần job/batch trước khi gặp lỗi; cần atomicity và tests.

**“Nhận data từ queue nội bộ thì khỏi cần validate.”** Không. Stored data có thể bắt nguồn từ user ít quyền hoặc producer bị compromise.

**“Đổi parser version không cần security regression.”** Không. Defaults và coercion behavior có thể thay đổi; phải test lại profile.

## 31. Checklist trước khi merge

1. **Trust boundary:** Những producer/client nào có thể điều khiển JSON bytes?
2. **Topology:** Gateway, WAF, backend và worker dùng parser nào?
3. **Media type:** Endpoint chỉ nhận approved `application/json`/`+json` variants?
4. **Charset:** UTF-8 policy, invalid sequences và BOM được xác định?
5. **Content-Encoding:** Compressed bodies được từ chối hoặc bounded sau decompression?
6. **HTTP bytes:** Có request body limit tại ingress trước allocation?
7. **Top-level shape:** Object/array/scalar được cho phép theo endpoint?
8. **Single document:** Trailing tokens và concatenated JSON bị reject?
9. **Grammar strictness:** Comments, trailing commas, single quotes và unquoted keys bị chặn?
10. **Duplicates:** Duplicate members ở mọi depth được reject hoặc có policy rõ?
11. **Key casing:** Mapper không tạo alias collisions trái contract?
12. **Unicode keys:** Normalization/escaped keys không tạo parser differential?
13. **Numbers:** NaN/Infinity bị reject, integer precision và decimal range đúng?
14. **Bool/int:** Không vô tình nhận Boolean làm integer hoặc string làm number?
15. **Depth:** Parser có hard max nesting depth phù hợp?
16. **Tokens:** Có max nodes/members và số lượng items thực tế?
17. **Strings:** Field length, control characters, unpaired surrogate policy được kiểm?
18. **Unknown fields:** DTO chặn overposting, owner/role/tenant fields server-owned?
19. **Type binding:** Không arbitrary class/import/constructor từ JSON metadata?
20. **Prototype keys:** Không merge arbitrary keys vào privileged objects?
21. **Schema:** Required/null/enum/range/additionalProperties đúng version?
22. **Remote refs:** JSON Schema `$ref` resolution có SSRF/network policy?
23. **Authorization:** Referenced IDs được lookup theo actor/tenant/resource?
24. **SQL/HTML/shell:** Values được parameterize/encode theo downstream interpreter?
25. **PATCH:** Patch op/path/null semantics có contract và allowlist riêng?
26. **Signing:** Raw bytes vs canonical JSON được xác định nhất quán?
27. **Caching:** Cache keys/tenant/user/private policy đúng?
28. **Streaming:** NDJSON/array batch có record/total quotas và backpressure?
29. **Atomicity:** Invalid batch không gây partial writes ngoài contract?
30. **Failure mode:** Parser lỗi không fallback permissive hoặc eval?
31. **Logging:** Không ghi raw secrets, log forging hay object dumps vô hạn?
32. **Monitoring:** Có reason codes, rejects, latency, memory và queue metrics?
33. **Regression:** Có tests cho duplicate, invalid UTF-8, big ints, null, quotas và cross-tenant?
34. **Upgrades:** Parser/runtime/gateway changes chạy lại contract tests?
35. **Ownership:** Endpoint profile, serializer settings và exceptions có owner review?

## 32. Câu hỏi tự đánh giá

**Câu 1.** Vì sao JSON parser configuration là một vấn đề bảo mật?

**Trả lời:** Vì các tùy chọn parser quyết định dữ liệu được hiểu thành object/value nào. Duplicate keys, numeric coercion, encoding và resource limits có thể làm gateway/backend hiểu khác nhau hoặc gây DoS.

**Câu 2.** Nếu `JSON.parse` trả một object có một key `role`, có chắc raw JSON không có duplicate `role`?

**Trả lời:** Không. Parser có thể đã ghi đè một occurrence; phải kiểm duplicate ở **parser/tokenization stage**, không ở object sau parse.

**Câu 3.** `NaN` là JSON number chuẩn không?

**Trả lời:** Không. Đây là extension được một số thư viện chấp nhận; strict public API nên từ chối nếu không có contract đặc biệt.

**Câu 4.** Tại sao dùng JavaScript `Number` cho một invoice ID lớn có thể nguy hiểm?

**Trả lời:** Binary64 không giữ chính xác mọi integer lớn. Nếu ID bị làm tròn, lookup hoặc quyền có thể áp sai đối tượng. Dùng string ID hoặc exact numeric representation.

**Câu 5.** Một body 2 KB có cần depth limit không?

**Trả lời:** Có. Body nhỏ vẫn có thể lồng rất sâu hoặc dùng aliases/transformations ở các format khác; depth, nodes, work và bytes là các ngân sách riêng.

**Câu 6.** JSON Schema có thay duplicate-key rejection không?

**Trả lời:** Không. Nếu parser đã mất duplicates, schema không có cách phục hồi raw occurrences; cần parser-level detection.

**Câu 7.** `JSON.parse('{"__proto__":...}')` có tự động làm ô nhiễm prototype toàn cục không?

**Trả lời:** Không mặc định. Nguy cơ thường ở bước merge/assign/dynamic property handling sau parse. Giải pháp chính là exact DTO field allowlist và không deep-merge arbitrary properties.

**Câu 8.** Nếu request JSON hợp lệ có `customerId` đúng regex, đã được phép tạo đơn chưa?

**Trả lời:** Chưa. Backend phải xác thực actor, lookup customer có giới hạn tenant/quyền, rồi kiểm business rules trước side effects.

**Câu 9.** Vì sao gateway kiểm body nén trước decompression không đủ?

**Trả lời:** Compressed bytes nhỏ có thể phình thành nhiều bytes sau giải nén. Phải enforce max expanded size và parser/resource budgets.

**Câu 10.** Dùng raw JSON body ký HMAC có được parse rồi stringify lại trước verify không?

**Trả lời:** Không mặc định. Nếu ký raw bytes, phải verify đúng bytes. Nếu dùng canonical JSON, mọi bên phải cùng canonicalization spec và policy về numbers, Unicode, duplicate keys.

**Câu 11.** Vì sao `DisallowUnknownFields` của Go chưa đủ cho strict JSON profile?

**Trả lời:** Nó không tự reject duplicate keys, không xác nhận exact casing theo mọi trường hợp hoặc business authorization. Cần thêm parser/contract checks.

**Câu 12.** Test nào chứng minh input JSON sai không tạo side effects?

**Trả lời:** Gửi malformed/duplicate/unauthorized bodies qua API path thật, kiểm lỗi phù hợp và spy/mock xác nhận không có DB writes, emails hoặc outbound service calls.

## 33. Ghi nhớ

**JSON parser configuration là lớp phòng vệ đầu tiên khi API biến bytes chưa tin cậy thành dữ liệu.** Những lựa chọn về grammar strictness, duplicate keys, number types, UTF-8, Unicode, Content-Type/Encoding, depth/tokens/bytes và object binding quyết định liệu các tầng có cùng hiểu một message hay không.

**Chiến lược ưu tiên:** định nghĩa accepted JSON profile; từ chối đầu vào mơ hồ hoặc vượt ngân sách **trước khi tạo đối tượng lớn**; dùng parser có các strict capabilities cần thiết; kiểm schema/DTO exact fields; phân quyền theo actor/tenant/resource; và sử dụng safe APIs/parameter binding/output encoding ở từng downstream interpreter. JSON Schema, WAF, HMAC, rate limits và worker isolation đều là những **lớp bổ sung**, không thay thế các trust boundaries còn lại.

Điều này thể hiện nguyên tắc xuyên suốt **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **dữ liệu có độ tin cậy thấp không được tự quyết định cú pháp, cách hiểu, quyền hoặc ngân sách tài nguyên của hệ thống**. Một request chỉ được chấp nhận khi tất cả các tầng—từ HTTP qua JSON parser đến domain action—cùng bảo vệ đúng đối tượng.
