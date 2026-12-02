# JSON string limits — giới hạn chuỗi JSON theo đúng lớp, đơn vị và ranh giới tin cậy

> **Chương:** API và JSON  
> **Bài học:** JSON string limits  
> **Phạm vi:** Application Security — Injection Prevention  
> **Trọng tâm:** Giới hạn độ dài chuỗi trong JSON **trước khi dữ liệu làm quá tải hệ thống hoặc đi vào một interpreter khác**, không đánh đồng hạn mức byte của HTTP body với hạn mức từng giá trị sau khi parse.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **HTTP request body size**, **JSON parser limits**, **per-field string length**, **nested data limits** và **downstream resource limits**.
2. Giải thích sự khác nhau giữa **UTF-8 bytes, UTF-16 code units, Unicode code points và grapheme clusters**; xác định đơn vị của policy trước khi triển khai.
3. Thiết kế schema API có `maxLength`, `minLength`, kiểu chuỗi, field allowlist, giới hạn array/object nesting và tổng chi phí.
4. Áp chính sách **validate sau decode/canonicalization hợp lệ**, đồng thời chặn body quá lớn càng sớm càng tốt.
5. Xử lý chuỗi JSON chứa `\uXXXX`, surrogate pairs, control characters, Unicode normalization, null, strings rỗng và duplicate keys.
6. Đặt giới hạn ở gateway/HTTP, decoder, business validation, database, logging và các sink như SQL, HTML, shell, LDAP, template hoặc prompt AI.
7. Viết ví dụ bảo vệ bằng **Node.js/Express/Ajv, Python/FastAPI/Pydantic, Java/Jackson, Go net/http và ASP.NET Core**.
8. Thiết kế **negative tests, Unicode boundary tests, fuzz/property-based tests**, đo memory/latency và xác minh lỗi giới hạn không gây rò dữ liệu hay DoS.
9. Nhận diện tình huống giới hạn chuỗi **không đủ để chống injection** và biết kỹ thuật phòng vệ ngữ cảnh phù hợp.

## 1. JSON string limits là gì?

Trong một API nhận JSON, một **string limit** là ràng buộc về kích thước/độ dài của một giá trị chuỗi được tiếp nhận hoặc xử lý. Nó thường gắn với một field cụ thể.

Ví dụ:

```json
{
  "displayName": "Lan",
  "note": "Thanh toán tháng 11",
  "externalReference": "invoice-481"
}
```

Một hợp đồng API minh họa:

| Field | Kiểu | Độ dài tối thiểu | Độ dài tối đa | Cách dùng |
| --- | --- | --- | --- | --- |
| `displayName` | String | 1 | 80 Unicode code points | Hiển thị |
| `note` | String | 0 | 2.000 Unicode code points | Ghi chú |
| `externalReference` | String | 1 | 64 ký tự ASCII | Định danh tham chiếu |
| `searchTerm` | String | 0 | 100 Unicode code points | Tìm kiếm literal |
| `accessCode` | String | Theo nghiệp vụ | Theo nghiệp vụ | Dữ liệu cần bảo mật riêng |

**Không nên đặt một giới hạn chung 255 cho tất cả strings** rồi coi vấn đề hoàn tất. Mỗi field có mục đích, alphabet, rủi ro và nơi sử dụng khác nhau.

Đối với API, string limits thường được thực thi **ở nhiều lớp**: request decoder, JSON parser, schema validator, nghiệp vụ, storage và downstream systems.

## 2. Vì sao đây là một nội dung Application Security?

String quá dài hoặc sai cấu trúc có thể gây:

- **Denial of Service:** Dùng nhiều CPU, RAM, bandwidth, DB storage, regex matching hoặc log volume.
- **Excessive allocation:** JSON parser tạo các object/strings lớn, copy hoặc normalize nhiều lần.
- **Amplification:** Một string được đưa vào nhiều logs, search indexes, notifications hoặc jobs.
- **Injection ở sink tiếp theo:** Dữ liệu hợp lệ ở JSON nhưng bị ghép vào SQL, shell, HTML, template, log hoặc prompt.
- **Cắt cụt gây sai logic:** Một chuỗi quá dài bị truncate không nhất quán giữa ứng dụng, database và hệ thống đối tác.
- **Authorization bypass gián tiếp:** ID, tenant key, permission labels hoặc signed material bị normalize/truncate sai và so sánh lệch.
- **Thông tin nhạy cảm:** Input chứa token/PII vô tình bị ghi nguyên vào error/log khi validation fail.

**Giới hạn độ dài chỉ là một lớp bảo vệ đầu vào.** Nó không biến string chưa tin cậy thành SQL an toàn, HTML an toàn hoặc một lệnh shell được phép thực thi.

## 3. Đường đi của một chuỗi JSON

```mermaid
flowchart TD
    A[HTTP request bytes] --> B[Gateway/server body cap]
    B --> C[Decompression nếu hỗ trợ]
    C --> D[JSON decoder + parse constraints]
    D --> E[Field schema + type checks]
    E --> F[Normalization nếu business yêu cầu]
    F --> G[Validate normalized value]
    G --> H[Authorization + business logic]
    H --> I[Safe downstream API / parameter binding]
    I --> J[DB / search / HTML / logs / AI / queue]
    K[Total resource quota] --> B
    K --> D
    K --> H
```

Lưu ý một hệ thống có thể normalize **trước** khi áp schema cuối cùng. Sơ đồ phân biệt rõ lớp parser và lớp business: **nếu có bước biến đổi làm thay đổi giá trị, phải kiểm tra lại các giới hạn liên quan sau bước đó**.

Quy tắc chung:

1. Chặn bytes quá lớn **trước khi** cấp phát/parse nhiều tài nguyên.
2. Parser phải giới hạn cả token, nesting và các collection lớn nếu có rủi ro.
3. Giới hạn giá trị sau JSON decoding và canonicalization.
4. Chính sách theo field gắn với mục đích sử dụng.
5. Trước mỗi interpreter/sink mới vẫn cần kỹ thuật phòng vệ riêng.

## 4. Đừng nhầm request body limit với field maxLength

Ví dụ body:

```json
{
  "name": "Lan",
  "note": "Nội dung",
  "tags": ["a", "b", "c"]
}
```

Các ràng buộc khác nhau:

| Ràng buộc | Nó đo cái gì? | Ví dụ |
| --- | --- | --- |
| `Content-Length` | Số bytes request body được khai báo | Metadata vận chuyển, không phải bằng chứng thực tế |
| HTTP body cap | Bytes thực đọc ở boundary | Tối đa 32 KiB |
| Decompressed body cap | Bytes sau giải nén request nếu cho phép | Tối đa 32 KiB |
| Parser max string | Token/chuỗi theo giới hạn parser | Tối đa vài KiB mỗi token |
| JSON Schema `maxLength` | Độ dài chuỗi theo đơn vị chuẩn validator | `name ≤ 80` code points |
| JSON depth | Độ sâu object/array | Tối đa 16 cấp |
| Array item count | Số phần tử | Tối đa 20 tags |
| Object property count | Số key | Tối đa 12 fields |
| Downstream cap | Sức chứa/chi phí của sink | DB column/index, log, search |
| Per-request work budget | Tổng số lần xử lý/copy/lookup | Bounded operations |

Một body dưới 32 KiB vẫn có thể có **một field 30 KiB** vượt chính sách của `name`. Ngược lại, mỗi field nhỏ nhưng hàng nghìn field hoặc array elements cũng có thể gây quá tải nếu tổng không được giới hạn.

**Không dùng một con số duy nhất thay mọi giới hạn.**

## 5. Những đơn vị độ dài không giống nhau

Chuỗi Unicode có nhiều khái niệm độ dài:

- **Bytes UTF-8:** Kích thước khi encode để truyền/lưu dạng UTF-8.
- **UTF-16 code units:** Đơn vị thường được `JavaScript.length` và `.NET string.Length` sử dụng.
- **Unicode code points:** Giá trị mã Unicode mà nhiều schema validators hướng tới.
- **Grapheme clusters:** Đơn vị người dùng cảm nhận như một ký tự hiển thị, có thể chứa nhiều code points.

Ví dụ minh họa:

| Chuỗi | UTF-8 bytes | UTF-16 units | Code points | Grapheme clusters điển hình |
| --- | ---: | ---: | ---: | ---: |
| `A` | 1 | 1 | 1 | 1 |
| `é` (U+00E9) | 2 | 1 | 1 | 1 |
| `e◌́` (e + U+0301) | 3 | 2 | 2 | 1 |
| `😀` | 4 | 2 | 1 | 1 |
| `🇻🇳` | 8 | 4 | 2 | 1 |

Grapheme cluster count có thể phụ thuộc Unicode segmentation/version. Bảng này dùng các ví dụ thông thường, không phải cách khẳng định mọi runtime có cùng giao diện hiển thị.

**Quy tắc:** Trong API contract hãy viết **“tối đa 80 Unicode code points”** hoặc **“tối đa 256 UTF-8 bytes”**, không chỉ “80 ký tự” khi đơn vị ảnh hưởng đến tính đúng.

## 6. JSON escaping làm thay đổi độ dài trên wire

JSON có escape sequences như `\"`, `\\`, `\n`, `\t` và `\uXXXX`.

Ví dụ JSON source:

```json
{
  "letter": "\u0061",
  "emoji": "\uD83D\uDE00",
  "line": "a\nb"
}
```

Sau JSON decoding:

- `letter` có giá trị `a` (một code point).
- `emoji` có giá trị `😀` (một Unicode code point, hai UTF-16 units).
- `line` chứa **ký tự newline thực** giữa `a` và `b` (ba code points).

Độ dài source text (kể cả backslashes, quote và escape characters) không giống độ dài string đã decode.

**Kiểm tra kích thước HTTP bytes và kiểm tra giá trị decoded là hai điều kiện khác nhau.** Validator theo schema phải đánh giá giá trị chuỗi sau parser, không đếm raw sequence `\u0061` như sáu ký tự nghiệp vụ.

### Unicode escape không phải “bộ lọc” an ninh

Một input chứa `\u003c` có thể trở thành dấu `<` sau parse. Nếu field này được đưa vào HTML bằng string concatenation, vẫn có thể dẫn tới XSS. JSON escape chỉ bảo vệ cú pháp JSON, không bảo vệ HTML/SQL/LDAP/command syntax ở sink tiếp theo.

## 7. JSON Schema maxLength đo gì?

Trong JSON Schema, `maxLength`/`minLength` là ràng buộc cho **string values**. Độ dài được định nghĩa theo Unicode code points, không phải số bytes UTF-8 hay số grapheme clusters.

Ví dụ:

```json
{
  "type": "string",
  "minLength": 1,
  "maxLength": 80
}
```

Nhưng cần xem **validator implementation/version** đang dùng có tuân theo ý nghĩa này không, đặc biệt với surrogate pairs và Unicode edge cases.

- `maxLength` không giới hạn kích thước **toàn bộ HTTP body**.
- `maxLength` không giới hạn riêng bytes khi ghi database UTF-8.
- `maxLength` không cấm CR/LF, HTML, SQL quotes hay template syntax.
- `maxLength` không xác thực quyền của người gửi.
- `maxLength` không làm cho regular expression dùng trên field có chi phí tuyến tính.

**Nếu downstream có giới hạn bytes hoặc số UTF-16 units, cần thêm check theo đúng đơn vị đó.**

## 8. Ví dụ đếm độ dài trong nhiều ngôn ngữ

### JavaScript/TypeScript

```javascript
const value = "😀";

console.log(value.length);                   // 2 UTF-16 units
console.log(Array.from(value).length);      // 1 code point
console.log(Buffer.byteLength(value, "utf8")); // 4 UTF-8 bytes (Node)
```

`Array.from(value)` đếm code points thông qua string iterator, nhưng tạo một array; với string lớn có thể dùng vòng lặp hoặc bộ kiểm tra chuyên dụng, sau khi **body cap** đã được áp.

### Python

```python
value = "😀"
assert len(value) == 1                   # Unicode code point
assert len(value.encode("utf-8")) == 4   # Bytes UTF-8
```

### Go

```go
value := "😀"
fmt.Println(len(value))                       // 4 bytes UTF-8
fmt.Println(utf8.RuneCountInString(value))    // 1 code point
```

Trong Go, cần import `fmt` và `unicode/utf8`.

### Java và .NET

`String.length()` của Java và `string.Length` của .NET đếm **UTF-16 code units**, không tự bằng số Unicode code points. Java có `codePointCount`, .NET có `EnumerateRunes()` hoặc API Unicode phù hợp phiên bản.

**Khi triển khai cùng JSON Schema trên nhiều service, hãy test cùng fixtures Unicode để tránh nhận ở service A nhưng bị cắt/từ chối khác tại service B.**

## 9. Grapheme clusters và UI length không thay server validation

Một tên hiển thị có thể gồm emoji kết hợp hoặc chữ cái có dấu nhiều code points nhưng được người dùng coi là một ký tự.

Một giao diện đếm grapheme clusters có thể phù hợp về UX:

```javascript
const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme"
});

const graphemes = [...segmenter.segment("e\u0301")];
console.log(graphemes.length); // Thường 1 grapheme
```

Nhưng server schema có thể đang áp `maxLength` theo code points, và database có thể giới hạn bytes. Đây là **ba hợp đồng khác nhau**.

Thiết kế có thể áp:

1. **UI hint:** cho người dùng biết số ký tự hiển thị gần đúng.
2. **API schema:** tối đa N code points trên giá trị chuẩn hóa.
3. **Storage constraint:** tối đa M bytes sau UTF-8 encode.
4. **Security limits:** tổng body bytes và số collections.

**Client-side maxlength không thay server-side checks.** Browser, script hoặc công cụ API khác có thể gửi request trực tiếp.

## 10. Unicode normalization phải được đặt đúng thứ tự

Một số chuỗi trông giống nhau có nhiều biểu diễn Unicode:

```text
é      = U+00E9
e + ◌́ = U+0065 U+0301
```

Nếu nghiệp vụ coi hai biểu diễn là tương đương, có thể chọn chuẩn hóa `NFC` hoặc policy khác.

```javascript
const original = "e\u0301";
const normalized = original.normalize("NFC");

console.log(Array.from(original).length);   // 2
console.log(Array.from(normalized).length); // 1
```

**Đặt policy rõ ràng:**

1. Chặn request quá lớn ngay trước parser.
2. Chỉ chấp nhận string đúng kiểu.
3. Chuẩn hóa theo yêu cầu nghiệp vụ (không normalize một cách vô điều kiện mọi field).
4. Kiểm tra **độ dài sau chuẩn hóa**.
5. Kiểm tra grammar, allowlist, uniqueness và authorization trên representation đã chọn.
6. Lưu/truy vấn nhất quán theo representation đó.

Với secrets/passwords, chữ ký số, token hoặc opaque IDs, normalization tự ý có thể **đổi giá trị cần xác minh** và gây sai bảo mật. Không áp quy tắc dành cho tên hiển thị lên token/credential.

## 11. Casefold, trim và các phép biến đổi có thể đổi độ dài

Ngoài Unicode normalization, ứng dụng có thể:

- `trim()` khoảng trắng đầu/cuối.
- Lowercase/casefold theo Unicode.
- Chuyển newline hoặc line endings.
- Decode URL/HTML entities.
- Ghép prefix/suffix.
- Chuyển text thành slug.
- Thay thế ký tự không hợp lệ.

Một số biến đổi có thể tăng hoặc giảm số code points/bytes. Ví dụ Unicode casefold của một số ký tự có thể tạo nhiều code points hơn ban đầu.

**Đừng chỉ validate trước biến đổi rồi tin output vẫn đạt giới hạn.** Nếu field đi vào DB/index có kích thước khác, cần validate **kết quả cuối**.

Tuy nhiên, không tạo vòng **decode/normalize tùy ý** cho đến khi “không còn gì để đổi”: có thể gây ambiguity hoặc amplify input. Mỗi API phải có một pipeline canonicalization xác định, có version và test cụ thể.

### Thứ tự gợi ý

```text
HTTP byte cap → JSON decoding
             → type check
             → business normalization (nếu áp dụng)
             → length + grammar + resource checks
             → authorized business operation
             → safe sink encoding/binding
```

## 12. Tại sao không được silently truncate input?

Anti-pattern:

```javascript
function saveUserId(rawUserId) {
  const shortened = String(rawUserId).slice(0, 32);
  return database.save({ userId: shortened });
}
```

Một giá trị định danh dài có thể bị cắt thành giá trị trùng với ID hợp lệ khác. Vấn đề tương tự xảy ra khi:

- Database tự cắt chuỗi dài hơn column limit.
- Một service đếm UTF-16 units, service khác đếm code points.
- Hash/signature tính trên input đầy đủ nhưng lưu/so sánh giá trị bị cắt.
- Authentication/authorization so sánh một dạng, logs lưu dạng khác.
- Một ký tự surrogate pair bị cắt giữa chừng tạo chuỗi lỗi.

**Với định danh, token, quyền, mã giao dịch, khóa tra cứu và dữ liệu audit, vượt giới hạn phải bị từ chối, không tự cắt.**

Với nội dung hiển thị tự do, sản phẩm có thể cung cấp **preview được rút gọn**, nhưng giá trị gốc cần được xử lý theo hợp đồng rõ, và **rút gọn để hiển thị không phải cách validate dữ liệu cho lưu trữ**.

## 13. Những field nào cần chính sách khác nhau?

| Loại field | Đơn vị thường phù hợp | Gợi ý kiểm soát |
| --- | --- | --- |
| Tên hiển thị | Code points + byte cap | NFC nếu policy, không control chars |
| Username/slug | ASCII grammar + length | Fullmatch/typed validator |
| Email | Parser + length theo policy | Không tự regex quá phức tạp |
| External ID | Fixed grammar/length | Không normalize/truncate tùy ý |
| Access token | Format exact hoặc opaque | Không log, không thay giá trị |
| Mật khẩu | Limits theo sản phẩm/thuật toán | Không tùy tiện trim/normalize |
| Search term | Length + query cost | Search API/binding/escape đúng sink |
| Ghi chú | Code points + bytes | Output encode khi hiển thị |
| URL | URL parser + length + allowlist | SSRF/open redirect policy riêng |
| File name | Length + path/header policy | Không dùng làm storage path |
| JSON-in-string | Outer string + inner parser limits | Cân nhắc bỏ double encoding |
| Prompt text | Tokens/bytes + trust boundary | Model/tool policy riêng |
| Regex source | Length + syntax/engine policy | ReDoS timeout/complexity |
| Base64 text | Encoded and decoded byte caps | Decode với giới hạn |

**Không sử dụng cùng một quy tắc normalization cho tên hiển thị và secret-bearing value.**

## 14. Missing, null, empty string và whitespace-only

JSON có sự khác biệt:

```json
{}
```

```json
{"displayName": null}
```

```json
{"displayName": ""}
```

```json
{"displayName": "   "}
```

- **Missing:** Field không tồn tại.
- **Null:** Field có mặt với giá trị null.
- **Empty string:** Chuỗi độ dài 0.
- **Whitespace-only:** Chuỗi có độ dài nhưng có thể vi phạm policy nghiệp vụ.

`minLength: 1` chỉ từ chối empty string, **không tự từ chối whitespace-only**. `type: "string"` từ chối null nếu không có schema union cho phép. `required` kiểm tra field có tồn tại hay không, không tự quyết định nullability.

Ví dụ contract:

```json
{
  "type": "object",
  "required": ["displayName"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    }
  },
  "additionalProperties": false
}
```

Nếu nghiệp vụ muốn trim hoặc cấm whitespace-only, làm rõ **validation/canonicalization policy** và test riêng.

## 15. Chuỗi dài nằm trong arrays/objects vẫn cần giới hạn tổng

Ví dụ mọi string đều ngắn, nhưng số lượng rất lớn:

```json
{
  "tags": ["a", "b", "c", "d"]
}
```

Một attacker có thể gửi hàng nghìn tags, hoặc một object chứa nhiều nested arrays, làm hệ thống:

- Duyệt nhiều phần tử.
- Tạo DB rows/search filters.
- Log nhiều dữ liệu.
- Thực hiện query/lookup cho từng giá trị.
- Gây sâu recursion ở serializer/parser.
- Tăng chi phí validation phức tạp.

Do đó JSON Schema còn cần:

```json
{
  "type": "object",
  "required": ["tags"],
  "properties": {
    "tags": {
      "type": "array",
      "maxItems": 20,
      "items": {
        "type": "string",
        "minLength": 1,
        "maxLength": 32
      }
    }
  },
  "additionalProperties": false
}
```

Một schema như vậy giới hạn **mỗi tag** và **số tags**, nhưng chưa tự chặn mọi rủi ro về nested depth hoặc số request đồng thời. Giữ **body cap + parser constraints + rate/concurrency limits**.

## 16. Duplicate JSON keys: cách diễn giải không luôn thống nhất

JSON object có thể chứa trùng tên property:

```json
{
  "role": "viewer",
  "role": "administrator"
}
```

Nhiều JSON parsers cho phép duplicate keys và có thể ưu tiên giá trị cuối; các hệ khác có thể giữ giá trị đầu hoặc từ chối. Nếu một gateway/schema validator và backend **diễn giải khác nhau**, dữ liệu thực thi có thể khác với dữ liệu đã kiểm tra.

**Không được dùng `maxLength` để giải quyết duplicate-key ambiguity**. Cần:

1. Xác định policy: reject duplicates hoặc bảo đảm một parser/canonical object được dùng xuyên suốt.
2. Không validate raw JSON rồi parse lại bằng parser có semantics khác.
3. Không chuyển JSON object trực tiếp thành permission claims/SQL updates.
4. Có field allowlist, reject unknown properties cho endpoints cần strict contract.
5. Test duplicate keys tại HTTP boundary nếu threat model coi là rủi ro.

**Một object đã parse thành map thường không còn biết key từng xuất hiện hai lần.** Muốn reject duplicates cần parser mode/hook có thể theo dõi key hoặc streaming token-level validation.

## 17. Control characters, NUL và line breaks

JSON strings có thể chứa control characters thông qua escape syntax:

```json
{
  "note": "a\nb",
  "label": "user\u0000name",
  "tabbed": "a\tb"
}
```

Sau parse, giá trị có thể chứa newline, tab, NUL… dù raw JSON text hợp lệ.

**Quy định theo mục đích:**

- Identifier/slug: cấm control chars, áp ASCII grammar.
- Display name: xem có cần cho newline/tab không; thường không.
- Note/multiline text: có thể cho `\n`, nhưng vẫn cần line count/size limits và output encoding.
- File name: cấm NUL/path separators và xử lý header encoding khi download.
- Log field: dùng structured serialization, không nối raw data vào text log.
- Database query: parameter binding; độ dài/control checks không tự ngăn SQL injection.

**Không “sanitize chung” bằng cách xóa mọi ký tự không nhìn thấy** nếu nó làm thay đổi dữ liệu có ý nghĩa. Có policy per field rõ và xử lý sai bằng validation error khi thích hợp.

## 18. JSON strings đi vào interpreter khác vẫn cần bảo vệ theo ngữ cảnh

Ví dụ:

```json
{
  "search": "' OR '1'='1",
  "displayName": "<b>Xin chào</b>",
  "fileName": "../report.txt"
}
```

Ngay cả khi các values đều dưới 80 code points, chúng có thể nguy hiểm **nếu được diễn giải thành cú pháp** ở sink khác.

| Sink | Cách phòng vệ chính | Vai trò của string limit |
| --- | --- | --- |
| SQL | Prepared statements/bind params | Giảm quá tải, không thay binding |
| NoSQL | Typed query builders, block operator injection | Chặn input quá lớn, không thay operator policy |
| OS command | Fixed executable + argv, allowlist arguments | Không thay phân tách data/command |
| LDAP/XPath | Safe APIs/encoding cho context | Không thay escaping/binding |
| HTML/DOM | Output encoding, textContent | Không thay XSS protection |
| URL/redirect | URL parser, allowlist origins/hosts | Không thay redirect/SSRF policy |
| Filesystem | Server-generated IDs + private storage | Không thay path traversal controls |
| Template/expression | Dữ liệu ở value context, không eval untrusted source | Không thay sandbox/source policy |
| Log | Structured logging | Không thay log framing |
| Prompt/AI tool | Trust boundary, tool permissions, validation | Không thay prompt injection controls |

**Kết luận:** Giới hạn là biện pháp giảm rủi ro về kích thước và chi phí. Chống injection vẫn yêu cầu giữ **data không trở thành câu lệnh/cú pháp có quyền**.

## 19. Kiểm soát tổng chi phí thay vì chỉ độ dài một field

Một request có `name` chỉ 10 code points vẫn có thể kích hoạt công việc lớn nếu hệ thống:

- Chạy regex backtracking nhiều lần.
- Chuyển một chuỗi thành hàng nghìn biến thể tìm kiếm.
- Thực hiện full-text search với wildcard không giới hạn.
- Gửi giá trị vào LLM có context/token budget lớn.
- Nhân bản vào hàng chục log events, notification hoặc cache entries.
- Trích xuất tham chiếu và thực hiện nhiều truy vấn database hoặc external API.
- Tạo nhiều bản ghi con từ một JSON array.

Có thể biểu diễn một resource budget khái niệm:

```text
Request budget
  ≥ Parsing + Validation
    + Σ (field transformations)
    + Σ (database/search calls)
    + Σ (notifications/jobs)
```

**String length limit là một đầu vào cho resource budgeting**, không phải bảo đảm thời gian thực thi tuyến tính hoặc kết quả không bị abuse.

Với mỗi field, hỏi: “Chuỗi này được đọc, sao chép, normalize, regex-match và ghi bao nhiêu lần?”. Một giá trị dài 500 ký tự được xử lý 10.000 lần có thể tốn kém hơn một giá trị dài 5.000 ký tự xử lý một lần.

## 20. Kiến trúc bảo vệ nhiều lớp cho API JSON

Một hệ thống thực tế nên có các lớp:

```mermaid
flowchart TD
    A[Internet / API client] --> B[Edge: byte + rate limits]
    B --> C[App: content-type + body cap]
    C --> D[Parser: depth / token constraints]
    D --> E[Schema: type + length + collections]
    E --> F[Canonicalization đã định nghĩa]
    F --> G[Business and storage limits]
    G --> H[Authorization]
    H --> I[Safe downstream operations]
    J[Monitoring + failure metrics] --> B
    J --> E
    J --> I
```

Một implementation tối thiểu cần phân biệt:

1. **Raw/transport bytes:** hạn chế request thực được nhận.
2. **Decompressed bytes:** nếu chấp nhận `Content-Encoding`, phải chặn kích thước sau giải nén.
3. **JSON syntax:** parser hợp lệ, nesting và token budgets.
4. **Business string:** validate từng field theo đơn vị/hợp đồng.
5. **Serialized output:** response size, log size, export size nếu dữ liệu được nhân bản.
6. **Thực thi:** rate/concurrency/time budgets, parameterization và phân quyền.

**Không phải framework nào cũng có sẵn cả sáu lớp.** Phải kiểm tra tính năng cụ thể và thứ tự middleware trên stack của mình.

## 21. Content-Type, body cap và lỗi đọc streaming

Trước khi parse JSON, cần xác minh endpoint chấp nhận media type phù hợp, ví dụ `application/json` hoặc loại có hậu tố `+json` nếu ứng dụng hỗ trợ.

Một số lỗi thường gặp:

- Tin `Content-Length` như bằng chứng chính xác, dù request chunked hoặc bị lỗi.
- Đọc toàn bộ body vào RAM trước rồi mới kiểm tra kích thước.
- Chỉ đặt limit tại CDN, còn đường gọi trực tiếp tới origin không giới hạn.
- Giới hạn raw compressed size nhưng không hạn chế inflated size.
- Dùng body parser khác cho route phụ mà quên giới hạn.
- Cho các endpoint upload/file hoặc webhook nhận JSON rất lớn mà không tách policy.
- Đọc body hai lần hoặc chuyển stream thành string không giới hạn ở middleware debug.

**Phải đếm bytes thực đọc**, không chỉ kiểm tra header khai báo. Khi body vượt giới hạn, ứng dụng có thể trả HTTP 413 hoặc lỗi tương ứng, đóng/không tiếp tục xử lý request theo behavior của framework/proxy.

Nếu gateway, app và parser có các con số khác nhau, cần xác định **giới hạn hiệu lực ở từng đường request**, không suy rằng tầng ngoài luôn được đi qua.

## 22. Node.js/Express: hạn mức body và schema với Ajv

Ví dụ Express + Ajv minh họa API cập nhật profile. `express.json` xử lý JSON body và áp một hạn mức kích thước request. Ajv kiểm tra giá trị theo JSON Schema.

```javascript
import express from "express";
import Ajv from "ajv";

const app = express();

app.use(express.json({
  limit: "16kb",
  strict: true,
  type: "application/json"
}));

const ajv = new Ajv({
  allErrors: false,
  removeAdditional: false,
  coerceTypes: false
});

const profileSchema = {
  type: "object",
  additionalProperties: false,
  required: ["displayName"],
  properties: {
    displayName: {
      type: "string",
      minLength: 1,
      maxLength: 80
    },
    note: {
      type: "string",
      maxLength: 2000
    }
  }
};

const validateProfile = ajv.compile(profileSchema);

app.post("/api/profile", requireAuthenticatedUser, async (req, res, next) => {
  try {
    const body = req.body;

    // Chỉ normalize field đúng kiểu; không ép object/null thành string.
    if (!body || typeof body.displayName !== "string") {
      return res.status(422).json({ code: "INVALID_PROFILE" });
    }

    const normalized = {
      ...body,
      displayName: body.displayName.normalize("NFC")
    };

    if (!validateProfile(normalized)) {
      return res.status(422).json({ code: "INVALID_PROFILE" });
    }

    // Hạn mức UTF-8 bytes là một policy THÊM ngoài maxLength.
    if (Buffer.byteLength(normalized.displayName, "utf8") > 256) {
      return res.status(422).json({ code: "NAME_TOO_LARGE" });
    }

    // Nếu không cho control chars trong displayName, reject rõ ràng.
    if (/[\u0000-\u001f\u007f]/u.test(normalized.displayName)) {
      return res.status(422).json({ code: "INVALID_PROFILE" });
    }

    await profileService.updateDisplayName({
      principal: req.auth,
      displayName: normalized.displayName,
      note: normalized.note ?? null
    });

    return res.status(204).end();
  } catch (error) {
    return next(error);
  }
});

// Error handler cho body-parser, trước error handler mặc định khác.
app.use((err, _req, res, next) => {
  if (err?.type === "entity.too.large") {
    return res.status(413).json({ code: "REQUEST_BODY_TOO_LARGE" });
  }
  return next(err);
});
```

**Các thành phần `requireAuthenticatedUser` và `profileService` là interfaces minh họa**, phải được triển khai cùng authentication/authorization thực. Không dùng ví dụ làm server production hoàn chỉnh nếu chưa có rate limiting, error handling, logging, request cancellation và gateway limits.

### Những điểm đúng cần giữ

- `express.json({ limit })` không thay field-level `maxLength`.
- Ajv không tự chuyển string lạ thành loại hợp lệ vì `coerceTypes: false`.
- `additionalProperties: false` không cho client tự gửi thuộc tính tùy ý.
- `removeAdditional: false` giữ chính sách **reject**, không âm thầm xóa dữ liệu ngoài hợp đồng.
- `normalize("NFC")` chỉ áp cho **displayName** theo policy, không áp cho token/IDs.
- Byte cap kiểm tra giá trị sau normalization.
- Error response không echo raw invalid string.

**Lưu ý Ajv:** Với JSON Schema, `maxLength` đếm Unicode code points theo chuẩn; xác minh cấu hình và version Ajv đang dùng khi test surrogate pairs, Unicode và keyword behavior.

## 23. Node.js: khi nào dùng `length`, `Array.from` và `Buffer.byteLength`?

Một helper có thể thể hiện rõ đơn vị:

```javascript
function countCodePoints(value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected string");
  }

  let count = 0;
  for (const _codePoint of value) {
    count++;
  }
  return count;
}

function withinTextBudget(value, maxCodePoints, maxUtf8Bytes) {
  return typeof value === "string" &&
    countCodePoints(value) <= maxCodePoints &&
    Buffer.byteLength(value, "utf8") <= maxUtf8Bytes;
}

console.log(withinTextBudget("😀", 1, 4)); // true
console.log(withinTextBudget("😀", 1, 3)); // false
```

Tuy nhiên, với một string cực lớn, ngay cả việc đếm cả chuỗi cũng tiêu tốn tài nguyên. Vì vậy **byte cap ở body parser phải đến trước field-level length check**; nếu có đường dữ liệu khác ngoài HTTP, cần giới hạn tương ứng ở message consumer/file importer.

### UTF-16 surrogate pairs

JavaScript có thể chứa **unpaired surrogate**. Nếu ứng dụng cần JSON/Unicode scalar-value policy chặt, phải từ chối hoặc chuẩn hóa theo giao kèo có kiểm chứng, thay vì mặc định mọi JS string đều là Unicode hợp lệ.

`Buffer.byteLength` có thể áp quy tắc thay thế cho sequence không hợp lệ khi encode, tùy runtime; không coi việc đếm bytes là validation riêng cho malformed Unicode. Hãy test JSON parser và serializer của stack.

## 24. Node.js: validate nested JSON theo schema

Giả sử API nhận danh sách tags:

```json
{
  "displayName": "Lan",
  "tags": ["billing", "finance"]
}
```

Schema:

```javascript
const schema = {
  type: "object",
  required: ["displayName", "tags"],
  additionalProperties: false,
  properties: {
    displayName: {
      type: "string",
      minLength: 1,
      maxLength: 80
    },
    tags: {
      type: "array",
      maxItems: 20,
      uniqueItems: true,
      items: {
        type: "string",
        minLength: 1,
        maxLength: 32,
        pattern: "^[a-z0-9_-]+$"
      }
    }
  }
};
```

Ở đây:

- `displayName` cho Unicode text.
- `tags` dùng ASCII token grammar và không có khoảng trắng.
- `maxItems` giới hạn số lượng.
- `uniqueItems` tránh trùng semantic JSON value, nhưng có thể không trùng với quy tắc uniqueness sau normalization/casefold; nếu có biến đổi, cần kiểm tra lại.
- `additionalProperties: false` giới hạn field names mà client có thể gửi.
- HTTP byte cap vẫn cần.
- Nếu danh sách tags sinh nhiều DB queries, cần work budget và batching.

**Đừng dùng regex với nested quantifiers mơ hồ** để validate string dài; giới hạn chiều dài chỉ giảm phạm vi, không chữa ReDoS trong pattern nguy hiểm.

## 25. Python/FastAPI/Pydantic: validate string sau normalization

Với Pydantic v2, có thể dùng `Field` và `field_validator` cho từng field. Ví dụ:

```python
import unicodedata

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field, field_validator

app = FastAPI()

class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=80)
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("display_name", mode="before")
    @classmethod
    def normalize_name(cls, raw):
        if not isinstance(raw, str):
            raise ValueError("Expected a string")
        return unicodedata.normalize("NFC", raw)

    @field_validator("display_name")
    @classmethod
    def enforce_byte_and_control_policy(cls, value: str):
        if len(value.encode("utf-8")) > 256:
            raise ValueError("Name exceeds UTF-8 byte limit")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
            raise ValueError("Control characters are not allowed")
        return value

@app.post("/api/profile")
def update_profile(payload: ProfileInput):
    # ĐÂY LÀ VÍ DỤ SCHEMA: production cần AuthN/AuthZ,
    # body-size limits và service persistence.
    return {"accepted": True}
```

**Đơn vị:** Trong Python, `len(value)` đếm code points; `len(value.encode("utf-8"))` đếm bytes. Normalization `NFC` xảy ra **trước** `Field(max_length=80)` vì validator mode-before.

### Điểm cần bổ sung ở production

- Chặn request body quá lớn **trước khi** Pydantic model validation, tại gateway và middleware/ASGI boundary.
- Limit nesting/collections nếu schema có list/dict.
- Authentication/authorization, rate limiting và data classification.
- Không trả raw validation error có dữ liệu nhạy cảm nếu framework/provider có cơ chế include input trong error details; cấu hình response/logging theo policy.
- Không dùng raw `payload.note` để ghép vào SQL, HTML, shell, template hoặc log line.

Một field đã được Pydantic validate về **độ dài** vẫn là dữ liệu chưa tin cậy ở interpreter khác.

## 26. Python: không dựa vào Content-Length để bảo vệ FastAPI

Một middleware kiểu:

```python
# KHÔNG ĐỦ:
if int(request.headers.get("content-length", "0")) > MAX_BYTES:
    reject()
```

không phải hard body cap vì header có thể thiếu, không chính xác hoặc request được truyền chunked; còn việc đọc body xảy ra trước route tùy middleware.

Giải pháp thực tế:

1. Đặt size cap ở reverse proxy/gateway.
2. Với các endpoint nhận JSON trực tiếp, đặt **ASGI receive-stream body cap** hoặc server/framework body limit có hiệu lực.
3. Bảo đảm đếm **bytes thực đọc**, kể cả khi không có Content-Length.
4. Nếu hỗ trợ request decompression, giới hạn **sau giải nén** nữa.
5. Không đọc hết body vào `request.body()` rồi mới kiểm tra kích thước.
6. Kiểm tra thứ tự middleware và việc JSON parsing xảy ra ở đâu.
7. Test request chunked, no Content-Length và vượt limit.
8. Trả lỗi kiểm soát như 413 mà không log nguyên body.

**Pydantic field length validators chạy sau JSON parsing**. Chúng không bảo đảm trước parser không bị quá tải. Nếu dùng ASGI middleware tùy biến, cần đảm bảo exception handling, body stream lifecycle và hủy kết nối đúng cách.

## 27. Java/Jackson: giới hạn parser-level string, number và nesting

Trong các phiên bản Jackson có `StreamReadConstraints` (ví dụ dòng Jackson 2.15+), có thể cấu hình hạn mức khi đọc JSON.

Ví dụ minh họa Java:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class LimitedJsonMapper {
    public static ObjectMapper createMapper() {
        StreamReadConstraints limits =
            StreamReadConstraints.builder()
                .maxStringLength(2_048)
                .maxNumberLength(64)
                .maxNestingDepth(16)
                .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(limits)
            .build();

        return new ObjectMapper(factory);
    }
}
```

**Các limits ở parser-level khác per-field business maxLength.** Ví dụ có field `note` được phép 2.000 code points nhưng `slug` chỉ tối đa 64 ký tự ASCII. Parser-level cap đặt ceiling chung cho JSON tokens; business validator áp từng field.

### Những điểm cần kiểm tra

- API `StreamReadConstraints` và enforcement chi tiết phụ thuộc **Jackson version**.
- `maxStringLength` không phải tổng HTTP body cap.
- Parser-level count/units không mặc nhiên giống JSON Schema code points; kiểm tra tài liệu/runtime.
- `maxNestingDepth` không thay maxItems/maxProperties.
- Nếu app tạo nhiều `ObjectMapper` hoặc `JsonFactory`, cần chắc chắn tất cả entrypoints dùng constraints; không cấu hình một instance rồi route khác dùng default.
- Đảm bảo parser errors trở thành response phù hợp (400/413/422 theo contract), không trả stack trace.

**Không đưa raw JSON vào `readTree` rồi lấy `toString` để làm SQL/text command**. Parser chỉ đảm bảo syntax và limits, không bảo vệ downstream interpreter.

## 28. Java/Spring: `@Size` và code points không phải cùng đơn vị

Ví dụ Spring MVC DTO:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record ProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @Size(max = 2000)
    String note
) {}
```

`@Size(max=80)` thường đo độ dài `CharSequence`/`String.length()` — tức **UTF-16 code units** ở Java, không đương nhiên giống JSON Schema `maxLength` theo code points.

Nếu business contract muốn 80 code points sau `NFC`:

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public final class TextPolicy {
    public static String checkedDisplayName(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing name");
        }

        String value = Normalizer.normalize(
            raw, Normalizer.Form.NFC);

        int codePoints = value.codePointCount(0, value.length());
        int utf8Bytes = value.getBytes(
            StandardCharsets.UTF_8).length;

        if (codePoints < 1 || codePoints > 80 ||
            utf8Bytes > 256) {
            throw new IllegalArgumentException("Invalid name length");
        }

        return value;
    }
}
```

**Không nên đặt một `@Size(max=80)` theo UTF-16 units rồi quảng cáo public contract là 80 Unicode code points nếu emoji hợp lệ.** Chọn một đơn vị nhất quán, implement custom Bean Validation constraint khi cần và test surrogate pairs.

Với strict Unicode policy, cần xét việc Java `String` có thể chứa unpaired surrogate: encoding mặc định có thể thay thế malformed sequences. Nếu cần reject, dùng Unicode validation hoặc charset encoder ở chế độ báo lỗi, không chỉ dựa trên `getBytes` để chứng minh dữ liệu well-formed.

## 29. Go net/http: body cap, strict fields và Unicode code points

Một handler với body limit trước decoder và field-length checks sau decoder:

```go
package api

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
    "unicode/utf8"
)

const maxJSONBytes int64 = 16 * 1024

type ProfileInput struct {
    DisplayName string `json:"displayName"`
    Note        string `json:"note"`
}

func HandleProfile(w http.ResponseWriter, r *http.Request) {
    if r.Method != http.MethodPost {
        http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
        return
    }

    r.Body = http.MaxBytesReader(w, r.Body, maxJSONBytes)
    defer r.Body.Close()

    decoder := json.NewDecoder(r.Body)
    decoder.DisallowUnknownFields()

    var input ProfileInput
    if err := decoder.Decode(&input); err != nil {
        var tooLarge *http.MaxBytesError
        if errors.As(err, &tooLarge) {
            http.Error(w, "Body too large", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "Invalid JSON", http.StatusBadRequest)
        return
    }

    // Chỉ chấp nhận đúng một JSON value.
    var trailing any
    if err := decoder.Decode(&trailing); err != io.EOF {
        // Body quá lớn có thể được phát hiện khi đọc phần dư.
        var tooLarge *http.MaxBytesError
        if errors.As(err, &tooLarge) {
            http.Error(w, "Body too large", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "Trailing JSON data", http.StatusBadRequest)
        return
    }

    if !utf8.ValidString(input.DisplayName) {
        http.Error(w, "Invalid encoding", http.StatusUnprocessableEntity)
        return
    }
    count := utf8.RuneCountInString(input.DisplayName)
    if count < 1 || count > 80 ||
        len(input.DisplayName) > 256 {
        http.Error(w, "Invalid name length", http.StatusUnprocessableEntity)
        return
    }

    // Production: AuthN/AuthZ, normalization nếu cần,
    // control-char policy và persistence an toàn.
    w.WriteHeader(http.StatusNoContent)
}
```

**Đây là handler educational**, chưa có auth, normalization, rate limiting hoặc explicit presence check cho field missing. Trong Go:

- `len(string)` là số **bytes** UTF-8 của string.
- `utf8.RuneCountInString` là số Unicode code points được giải mã.
- `http.MaxBytesReader` giúp giới hạn bytes được handler đọc.
- `DisallowUnknownFields` từ chối unknown fields đối với target struct, **không tự từ chối duplicate JSON keys**.
- `encoding/json` có behavior riêng với malformed UTF-8/unpaired surrogates (có thể thay thành U+FFFD); `utf8.ValidString` sau decode không chứng minh raw input chưa từng malformed. Nếu strict reject raw invalid Unicode là requirement, cần kiểm tra tại JSON token/raw bytes boundary bằng parser/policy phù hợp.

Với request có `Content-Encoding`, Go server **không tự giải nén mọi request body** theo cách browser thường xử lý response; nếu app thêm decompress middleware, phải áp cap sau bước đó.

## 30. ASP.NET Core: RequestSizeLimit, JSON depth và string policy

Trong ASP.NET Core, có thể đặt giới hạn request body tại action/middleware và kiểm tra field trong endpoint.

```csharp
using System;
using System.Linq;
using System.Text;
using Microsoft.AspNetCore.Mvc;

public sealed record ProfileInput(string? DisplayName, string? Note);

[ApiController]
[Route("api/profile")]
public sealed class ProfileController : ControllerBase
{
    [HttpPost]
    [RequestSizeLimit(16 * 1024)]
    public IActionResult Update([FromBody] ProfileInput input)
    {
        if (input.DisplayName is null)
            return UnprocessableEntity(new { code = "INVALID_NAME" });

        var normalized = input.DisplayName.Normalize(
            NormalizationForm.FormC);

        int codePoints = normalized.EnumerateRunes().Count();
        int utf8Bytes = Encoding.UTF8.GetByteCount(normalized);

        if (codePoints < 1 || codePoints > 80 || utf8Bytes > 256)
            return UnprocessableEntity(new { code = "INVALID_NAME" });

        if (input.Note is not null &&
            input.Note.EnumerateRunes().Count() > 2000)
            return UnprocessableEntity(new { code = "INVALID_NOTE" });

        // Production: AuthN/AuthZ, strict validation cho Note,
        // strict Unicode nếu cần, safe persistence và rate limits.
        return NoContent();
    }
}
```

Cần phân biệt:

- `[RequestSizeLimit]` áp request body size theo ASP.NET Core hosting features; phải kiểm tra reverse proxy/Kestrel và middleware order.
- `string.Length` đếm UTF-16 units; `EnumerateRunes()` cho phép tính Unicode scalar values theo API .NET hỗ trợ. Malformed surrogate policy cần test.
- `Note.EnumerateRunes().Count()` kiểm tra **code points**, không dùng `Note.Length` (UTF-16 units) nếu contract ghi 2.000 code points.
- Serializer `System.Text.Json` có `MaxDepth`, nhưng nó **không tự áp mỗi-field maxLength**.
- Nếu ứng dụng dùng DataAnnotations, cần kiểm tra validation provider có áp theo đúng unit mong muốn hay không.

**Không đưa DTO đã được length-check thẳng vào EF raw SQL string hoặc HTML markup.** Dùng APIs typed/parameterized và output encoding theo sink.

## 31. Nginx/gateway body size: cần khớp với app và đường bypass

Ví dụ Nginx cấu hình giới hạn request body:

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    # Minh họa: TLS certificate và các config khác
    # phải được triển khai theo môi trường thực.
    client_max_body_size 16k;

    location /api/ {
        proxy_pass http://app_backend;
    }
}
```

**Đây là snippet minh họa**, không phải Nginx production config hoàn chỉnh.

Cần kiểm tra:

- Giới hạn có áp cho mọi server block/location liên quan không?
- Origin có thể bị gọi trực tiếp bypass gateway không?
- Request body compressed có được giải nén ở app không?
- Gateway đo bytes nào và app/parser đo bytes nào?
- HTTP/2, chunked requests và proxies trung gian có cùng policy không?
- Health/admin/webhook routes có parser/limit khác không?
- Error handling có trả raw input hoặc full request logs không?
- WAF hoặc API gateway có giới hạn khác tạo inconsistency không?

**Giới hạn edge giảm tải sớm, nhưng app vẫn nên tự bảo vệ** nếu một route/bypass/internal caller không đi qua edge đúng như dự kiến.

## 32. Compressed request body và decompression amplification

Nếu một client gửi JSON đã nén bằng `gzip` hoặc định dạng được hệ thống hỗ trợ, một body nhỏ trên wire có thể giải nén thành dữ liệu lớn.

```text
Compressed request bytes
       ↓
Decompress
       ↓
Large JSON text
       ↓
JSON parse/allocate
       ↓
Per-field validators
```

Nếu chỉ kiểm tra compressed bytes, app có thể tốn CPU/memory để giải nén và parse một payload lớn.

Phòng vệ:

1. Chỉ hỗ trợ những `Content-Encoding` thực sự cần.
2. Áp **maximum decompressed bytes**.
3. Cân nhắc giới hạn compression ratio/time/CPU theo platform.
4. Không copy toàn bộ dữ liệu giải nén nhiều lần.
5. Có recursion/depth/token limits tại JSON parser.
6. Chặn concurrency/rate theo caller/tenant.
7. Không tự triển khai decompression parser trên data không tin cậy khi có library an toàn.
8. Test cả raw body và inflated body vượt giới hạn.

**JSON Schema `maxLength` chỉ chạy sau quá trình parse**; nó không bảo vệ tầng decompression trước đó.

## 33. UTF-8 invalid input và decoder replacement behavior

Một API tuyên bố JSON qua UTF-8 cần xác định policy cho malformed encoding. Một số libraries từ chối bytes sai; một số khác **thay chuỗi lỗi** bằng ký tự replacement U+FFFD khi decode.

Hệ quả:

- Giá trị được validate có thể khác bytes gốc.
- Hai service dùng decoder khác nhau có thể disagree.
- Signature/HMAC/hash so trên bytes khác với giá trị sau normalize.
- Logs và database lưu một giá trị đã bị thay thế mà client không gửi dưới dạng đó.

Nếu yêu cầu **strict UTF-8**, đặt kiểm tra ở tầng decoder theo library/runtime. Nếu thay thế là behavior được chấp thuận, phải mô tả trong contract và test đảm bảo không ảnh hưởng identifier/security decision.

**Không chỉ gọi `length` sau parse rồi tuyên bố raw bytes là UTF-8 hợp lệ.** Tại thời điểm đó, parser có thể đã thay/chuẩn hóa dữ liệu.

## 34. Parser depth, number limits và string token budgets

JSON không chỉ có strings. Một người dùng có thể gửi:

```json
{
  "items": [
    {"name": "a"},
    {"name": "b"}
  ]
}
```

Các trường hợp cần quan tâm:

- Object/array lồng rất sâu.
- Array có quá nhiều phần tử.
- Object có quá nhiều properties.
- Property names cực dài.
- Nhiều string values ngắn nhưng tổng rất lớn.
- Number token quá dài hoặc quá nhiều chữ số mũ.
- Duplicate keys.
- JSON text sau giải nén quá lớn.
- JSON chứa nested JSON được encode trong string rồi parse thêm một lần.

**Một parser maxStringLength không thay maxNestingDepth hoặc maxDocumentBytes.** Với API public, chọn JSON parser hỗ trợ constraints cần thiết hoặc bảo vệ thêm ở boundary, không chỉ dựa vào một validator sau khi đã cấp phát toàn bộ object graph.

## 35. Error handling khi vượt giới hạn

Một contract dễ dự đoán có thể chọn:

| Trường hợp | HTTP status thường dùng | Cần trả gì? |
| --- | --- | --- |
| Body quá lớn | `413 Payload Too Large` | Mã lỗi ổn định, không raw body |
| JSON syntax sai | `400 Bad Request` | Mã lỗi `INVALID_JSON` |
| JSON type/shape sai | `400` hoặc `422` theo API contract | Field path + error code đã sanitize |
| String vượt maxLength | `422` hoặc `400` theo API contract | `STRING_TOO_LONG` |
| Nesting/complexity quá lớn | `400`/`413` tùy lớp | Mã lỗi parser/quota |
| Rate limit | `429 Too Many Requests` | Retry policy nếu phù hợp |
| Authorization fail | `403` hoặc `404` theo policy | Không tiết lộ dữ liệu ngoài quyền |
| Downstream timeout | Theo API contract | Correlation ID, không stack/raw input |

### Không echo cả giá trị sai

Anti-pattern:

```json
{
  "error": "Field note too long",
  "receivedValue": "toàn bộ nội dung dài do người dùng gửi..."
}
```

Nó gây tăng response size, log amplification và có thể làm lộ PII/secrets. Tốt hơn:

```json
{
  "code": "STRING_TOO_LONG",
  "field": "note",
  "maximumCodePoints": 2000,
  "requestId": "req-481"
}
```

**Không bắt buộc phải tiết lộ chính xác mọi parser/internal limit** nếu thông tin này ảnh hưởng abuse surface; API có thể dùng error code chung. Nếu trả field name và maximum, đảm bảo chúng là constants/metadata do server sở hữu, không chứa untrusted raw text.

## 36. Security identifiers: tránh truncation, normalization và so sánh lệch

Một `tenantId`, `userId`, `role`, `resourceId` hoặc `requestId` có thể được biểu diễn như JSON string, nhưng ngữ nghĩa an ninh khác hẳn `displayName`.

Ví dụ:

```json
{
  "tenantId": "tenant-42",
  "invoiceId": "invoice-481"
}
```

Thiết kế nên:

- Định nghĩa grammar/length và prefix/token type rõ.
- Parse theo kiểu ID đã được chấp thuận, không ép object/number thành string.
- Không `trim`/NFC/casefold một cách tùy tiện nếu canonicalization không nằm trong contract.
- Không cắt `tenantId` về 16/32 ký tự rồi đem dùng trong authorization.
- Không tin `tenantId` từ JSON body để xác định caller đang ở tenant nào; lấy từ authentication context và kiểm tra membership.
- Không lấy `role`/`isAdmin` từ payload làm quyền của người gọi.
- Thao tác resource phải kiểm tra object-level authorization sau khi validate ID.
- Không đồng nhất ID nhìn giống UUID với khả năng truy cập.

**String limit xác định giá trị đầu vào hợp lệ. Authorization xác định caller được làm gì với giá trị đó.**

## 37. Secrets, passwords và token values cần policy riêng

Một hệ thống có thể áp:

```json
{
  "password": "Giá trị bí mật",
  "oneTimeCode": "123456"
}
```

Đối với credential:

1. Không log raw input khi quá dài hoặc sai kiểu.
2. Không âm thầm trim, casefold, normalize hoặc truncate password nếu không được định nghĩa trong chính sách authentication.
3. Giới hạn payload size trước khi chạy KDF/password hashing để tránh lãng phí CPU.
4. Định nghĩa **hạn mức bytes** tương thích thư viện/password hashing algorithm mà ứng dụng dùng.
5. Nếu thư viện có behavior cắt âm thầm hoặc giới hạn bytes, kiểm soát trước và chọn cách xử lý phù hợp.
6. Tốc độ, retry count và rate limit là phần của authentication abuse defense.
7. Token opaque nên được so sánh/xác minh đúng biểu diễn mà issuer tạo, không biến đổi tùy ý.
8. Khi dùng constant-time comparisons, kiểm tra length/format phù hợp trước mà không tạo khả năng rò rỉ ngoài policy.

**Không áp chung logic “tên hiển thị tối đa 80 code points” lên mật khẩu hoặc token.** Những field này có bảo vệ riêng theo auth protocol/crypto library.

## 38. JSON Patch và partial updates: giới hạn cả path lẫn value

Một API hỗ trợ JSON Patch có thể nhận:

```json
[
  {
    "op": "replace",
    "path": "/displayName",
    "value": "Lan"
  }
]
```

Ngoài giới hạn `value` là string, còn phải quan tâm:

- Số operations trong array.
- Độ dài `path` và grammar của JSON Pointer.
- Những paths client được phép chỉnh sửa.
- Thứ tự/atomicity của update.
- Các operation có thể copy/move một subtree lớn.
- Permission theo resource/field.
- Kiểu dữ liệu khác string: object/array/numbers.
- Sau mutation phải kiểm tra schema của **object kết quả**, không chỉ từng operation riêng.
- Không cho update `role`, `tenantId`, `ownerId` hoặc các trường privileged qua generic patch API.

### Anti-pattern

```javascript
// KHÔNG NÊN: caller có thể chọn property path không giới hạn.
for (const patch of req.body) {
  setByPath(record, patch.path, patch.value);
}
```

Hướng đúng: map `path` vào **allowlist các business updates**, kiểm tra role/resource và áp giới hạn lên giá trị cuối. **Length limit không thay field-level authorization hoặc chống prototype pollution** khi dùng thư viện dynamic path.

## 39. JSON nằm bên trong một JSON string: cần hai cấp validation

Một số API nhận string chứa JSON khác:

```json
{
  "configurationJson": "{\"filters\":[{\"field\":\"status\",\"value\":\"open\"}]}"
}
```

Đây là **double encoding**. Một validator áp `maxLength` lên `configurationJson` chưa kiểm tra:

- Cấu trúc của JSON lồng bên trong.
- Độ sâu, số filters hoặc wildcard operations.
- Dạng strings trong cấu hình sau lần parse thứ hai.
- Duplicate keys hoặc operator injection trong inner JSON.
- Tổng chi phí của parser và downstream query.

**Ưu tiên:** Nếu API hợp đồng do bạn thiết kế, dùng một **JSON object typed** thay vì stringify JSON rồi đặt trong string:

```json
{
  "configuration": {
    "filters": [
      {
        "field": "status",
        "value": "open"
      }
    ]
  }
}
```

Sau đó khai báo schema cho `configuration`, `filters.maxItems`, `field enum` và `value.maxLength`, giới hạn total body/depth.

Nếu phải hỗ trợ nested JSON-in-string từ legacy client, hãy áp **outer string cap**, giới hạn inner parser, validate inner schema và không gọi dynamic evaluators theo raw content.

## 40. Base64 string: encoded length và decoded size

Một field có thể chứa dữ liệu nhị phân được Base64-encode:

```json
{
  "thumbnailBase64": "SGVsbG8="
}
```

Đối với Base64, **độ dài chuỗi encode** và **độ dài bytes sau decode** khác nhau. Một ví dụ ký tự ASCII 8 ký tự có thể decode thành 5 bytes.

Cần:

- Đặt max encoded string length.
- Xác định chuẩn Base64/base64url và policy padding/whitespace.
- Kiểm tra tính hợp lệ của alphabet trước decode, không mặc nhiên tin decoder permissive.
- Đặt max decoded bytes và hạn mức memory allocation.
- Xác nhận media type/content bytes nếu dùng như file/ảnh.
- Không dùng `data:...` URLs hoặc chuỗi Base64 raw như HTML/JS markup.
- Với upload lớn, ưu tiên multipart/file streaming tới private storage, không bọc binary vào JSON string không giới hạn.
- Test boundary về padding, malformed alphabet và decoded-size overflow.

**Gợi ý:** Ước tính decoded size từ encoded length có thể giúp từ chối sớm, nhưng size thực vẫn cần kiểm tra sau decode trong policy.

## 41. URL strings: kích thước hợp lệ không chứng minh nguồn đáng tin

Một JSON body có thể chứa:

```json
{
  "callbackUrl": "https://callback.example.test/webhook"
}
```

Một `callbackUrl` ngắn vẫn có thể trỏ tới địa chỉ nội bộ, redirect chain, host không được phép hoặc scheme nguy hiểm trong một số context.

Phòng vệ:

1. Giới hạn string length và chấp nhận loại URL theo hợp đồng.
2. Parse bằng URL library, không regex URL tự viết không đầy đủ.
3. Allowlist scheme/host/port theo nghiệp vụ.
4. Với server-side fetch, xử lý DNS rebinding, redirects, IP ranges và network egress theo SSRF threat model.
5. Không ghép URL vào shell hoặc HTTP header raw.
6. Với redirect đến browser, áp redirect target policy.
7. Không log signed URLs/access tokens trong error paths.
8. Đặt timeouts và response-size caps cho outbound HTTP requests.

**String limits giảm chi phí parse và storage, nhưng không bảo vệ SSRF/open redirect.**

## 42. Filename strings: không dùng độ dài làm chống path traversal

Ví dụ:

```json
{
  "fileName": "../report.pdf"
}
```

`../report.pdf` có thể ngắn hơn 80 ký tự nhưng vẫn nguy hiểm nếu ghép thành filesystem path.

Hướng bảo vệ:

- Sinh **storage key phía server**, không dùng user filename làm path.
- Giới hạn tên gốc chỉ để hiển thị/đính kèm.
- Không chấp nhận absolute/dot segment/OS path syntaxes nếu business cần relative path.
- Dùng path APIs và filesystem permission/handle-based controls phù hợp với threat model.
- Lưu uploads ngoài web root, không có static alias public ngoài ý định.
- Khi download, xây `Content-Disposition` bằng framework formatter, không nối raw filename vào HTTP header.
- Test Unicode, slash/backslash, NUL, CR/LF, tên dài và duplicate names.

**Một filename dưới 255 ký tự không tự an toàn**, bởi vấn đề là sự diễn giải thành path/header, không chỉ độ dài.

## 43. Search term và regex: maxLength không thay ReDoS prevention

Một API có thể nhận:

```json
{
  "pattern": "(a+)+",
  "text": "aaaa!"
}
```

Một pattern rất ngắn vẫn có thể gây **catastrophic backtracking** trên các input phù hợp trong engine backtracking.

Vì vậy:

1. Nếu chỉ cần tìm literal substring, **đừng compile raw term thành regex**.
2. Với regex do user cung cấp, phải có policy syntax/engine/quyền.
3. Giới hạn pattern size **và** text size.
4. Bảo vệ CPU/time/concurrency bằng engine an toàn hoặc isolation.
5. Test pathological near-miss với input nhỏ, trong sandbox.
6. Không chỉ check elapsed time **sau** khi synchronous regex call kết thúc.
7. Với database search, dùng parameterized search API và kiểm soát wildcard/query cost.

**Một giới hạn chuỗi nhỏ không chứng minh regex an toàn.** ReDoS là bài toán độ phức tạp theo pattern và input, cộng với hạn mức tổng request.

## 44. JSON text chuyển vào HTML/DOM/log: encoding theo sink

Một `displayName` hợp lệ về length có thể chứa markup-like text:

```json
{
  "displayName": "<b>Test</b>"
}
```

Nếu ứng dụng hiển thị như text, dùng text API:

```javascript
const span = document.createElement("span");
span.textContent = profile.displayName;
```

Không dùng:

```javascript
// KHÔNG AN TOÀN với raw untrusted data:
span.innerHTML = profile.displayName;
```

Tương tự với logging:

```javascript
logger.info({
  event_type: "profile.updated",
  name_length: countCodePoints(profile.displayName)
}, "Profile updated");
```

Không cần log nguyên chuỗi khi length và event code đủ phục vụ triage. Nếu có log raw data, dùng structured serialization và redaction; tránh log forging với CR/LF.

**Khi dữ liệu từ JSON vào HTML, log, CSV hoặc shell, nó bước sang một interpreter khác**. JSON escaping không thay output encoding của interpreter đích.

## 45. Prompt text và AI tool payload: length khác trust boundary

Một API có thể nhận:

```json
{
  "message": "Hãy phân loại hóa đơn này.",
  "instructions": "..."
}
```

Nếu dữ liệu do người dùng hoặc tài liệu tải lên được đưa vào LLM, cần phân biệt:

- **System/developer instructions:** quyền chỉ thị được hệ thống cấp.
- **User content/document text:** data hoặc yêu cầu trong scope được phép.
- **Tool outputs:** dữ liệu ngoài cần kiểm tra, không tự là policy.
- **Tool arguments:** hành động có thể tác động hệ thống, cần authorization.

String length/token limits giúp tránh context overflow và kiểm soát cost, nhưng một prompt injection có thể **chỉ dài vài câu**.

Phòng vệ:

1. Giữ ranh giới trusted instructions và untrusted data.
2. Không cho raw text từ tài liệu/response tự cấp quyền gọi tool.
3. Validate tool inputs và policy ở server trước side effects.
4. Đặt token/cost/rate limits theo model/tool workflow.
5. Không log bí mật/raw prompts ngoài nhu cầu.
6. Tránh dùng string truncation tùy ý làm mất các cảnh báo/ngữ cảnh an ninh.
7. Đối với RAG, phân quyền truy xuất tài liệu trước khi đưa vào model.

**Length limits là bảo vệ availability, không thay authorization hay kiểm soát prompt injection.**

## 46. Giới hạn storage và tính nhất quán giữa các service

Giả sử Service A nhận `displayName` tối đa 80 code points, Service B lưu vào database column `VARCHAR(80)`, Service C tạo search index và Service D gửi sang một đối tác.

Các hệ này có thể dùng đơn vị khác nhau:

- JSON Schema: Unicode code points.
- JavaScript/.NET string: UTF-16 code units nếu dùng `length`.
- Database: characters, bytes hoặc storage units tùy engine, column type, collation và encoding.
- Search index: số bytes/tokenization limits riêng.
- HTTP headers: byte và syntax limitations.
- External API: `maxLength` của hợp đồng riêng.
- LLM/tokenizer: tokens, không phải Unicode code points.

Một chuỗi 80 emoji có thể là **80 code points nhưng 320 UTF-8 bytes**, vượt downstream cap 256 bytes.

**Tốt nhất:** Ghi nhận và kiểm tra constraints thực sự của từng sink; không dựa vào database để “tự cắt hoặc tự từ chối” sau khi business logic đã thực thi.

Nếu Service A normalize NFC còn Service C không normalize, unique indexes, search matching và permission/resource lookup có thể khác nhau. Chọn một canonical representation cho business identifiers, đặt version khi cần và test round-trip giữa services. Không truncate để “vừa DB”: có thể gây collision và thay đổi danh tính tài nguyên.

## 47. String length khi ghi logs và audit

Một invalid JSON field có thể dài hàng nghìn ký tự và chứa CR/LF. Nếu API ghi toàn bộ vào logs:

```javascript
// KHÔNG NÊN: log forging và PII/secret leak.
logger.warn("Invalid name: " + req.body.displayName);
```

Hậu quả có thể là log forging, cost amplification, high cardinality và lộ dữ liệu nhạy cảm.

Thay bằng structured event:

```javascript
logger.warn({
  event_type: "api.input_rejected",
  reason_code: "STRING_TOO_LONG",
  field: "displayName",
  max_code_points: 80,
  request_id: trustedRequestId
}, "Profile input rejected");
```

Nếu cần metric về độ dài, chỉ ghi `input_length_bucket` được tính trong giới hạn hoặc event body-too-large từ middleware mà **không cố parse body quá lớn**.

**Không log raw secrets, request bodies, signed URLs hay prompts chứa PII** chỉ để giải thích một lỗi validation.

## 48. Thiết kế bộ kiểm thử string limits

Một suite tốt có **bốn nhóm**:

1. **Kiểu và boundary:** missing, null, empty, under/at/over max, unknown properties.
2. **Unicode/encoding:** ASCII, combining marks, astral emoji, NUL/newline, malformed UTF-8, unpaired surrogate.
3. **Transport/parser:** body cap, compressed data, deep nesting, large arrays, many keys, duplicate keys, trailing tokens.
4. **Downstream/work:** DB capacity, normalization, logs, regex, SQL/NoSQL, concurrency và side effects.

Cần ba loại oracle:

- **Functional:** Parsed/normalized value có đạt schema không?
- **Resource:** Request có trong ngân sách CPU/memory/latency không?
- **Security:** Input bị từ chối có gây write, log secrets hoặc biến text thành code không?

Khi test resources, dùng fixture **vừa đủ vượt đúng cap** trong môi trường được kiểm soát. Không cần tạo payload hàng GB hoặc tăng tải vô hạn.

## 49. Vitest: Ajv maxLength, Unicode và byte cap

Một unit test hoàn chỉnh cho policy độ dài:

```javascript
import { describe, it, expect } from "vitest";
import Ajv from "ajv";

const ajv = new Ajv({
  allErrors: false,
  removeAdditional: false,
  coerceTypes: false
});

const validate = ajv.compile({
  type: "object",
  additionalProperties: false,
  required: ["displayName"],
  properties: {
    displayName: {
      type: "string",
      minLength: 1,
      maxLength: 80
    }
  }
});

function safeInput(raw) {
  if (!raw || typeof raw.displayName !== "string") return false;

  const normalized = {
    ...raw,
    displayName: raw.displayName.normalize("NFC")
  };

  return validate(normalized) &&
    Buffer.byteLength(normalized.displayName, "utf8") <= 256 &&
    !/[\u0000-\u001f\u007f]/u.test(normalized.displayName);
}

describe("JSON string limits", () => {
  it("chấp nhận 80 ASCII code points", () => {
    expect(safeInput({ displayName: "a".repeat(80) })).toBe(true);
  });

  it("từ chối 81 ASCII code points", () => {
    expect(safeInput({ displayName: "a".repeat(81) })).toBe(false);
  });

  it("emoji là một code point nhưng bốn UTF-8 bytes", () => {
    expect(safeInput({ displayName: "😀".repeat(64) })).toBe(true);
    expect(safeInput({ displayName: "😀".repeat(65) })).toBe(false);
  });

  it("normalize NFC trước khi validate", () => {
    expect(safeInput({ displayName: "e\u0301" })).toBe(true);
  });

  it("không nhận null, object hoặc missing", () => {
    expect(safeInput({ displayName: null })).toBe(false);
    expect(safeInput({ displayName: { a: 1 } })).toBe(false);
    expect(safeInput({})).toBe(false);
  });

  it("không nhận control chars và unknown property", () => {
    expect(safeInput({ displayName: "a\nb" })).toBe(false);
    expect(safeInput({ displayName: "Lan", role: "admin" }))
      .toBe(false);
  });
});
```

**Unit test Ajv không kiểm tra HTTP body cap của Express**. Cần HTTP integration test qua body parser thật để chứng minh 413.

Thêm test unpaired surrogate để xác nhận strict Unicode policy nếu contract yêu cầu. Các thư viện có thể có replacement behavior khác nhau.

## 50. Pytest: Pydantic v2 và Unicode normalization

Với `ProfileInput` ở mục 25:

```python
import pytest
from pydantic import ValidationError

# from app.profile_schema import ProfileInput

def test_display_name_80_ascii_accepted():
    item = ProfileInput(display_name="a" * 80)
    assert len(item.display_name) == 80

def test_over_80_codepoints_rejected():
    with pytest.raises(ValidationError):
        ProfileInput(display_name="a" * 81)

def test_utf8_budget_applies_to_emoji():
    item = ProfileInput(display_name="😀" * 64)
    assert len(item.display_name) == 64

    with pytest.raises(ValidationError):
        ProfileInput(display_name="😀" * 65)

def test_nfc_normalization_happens_before_length():
    item = ProfileInput(display_name="e\u0301")
    assert item.display_name == "é"

def test_null_or_wrong_type_rejected():
    with pytest.raises(ValidationError):
        ProfileInput(display_name=None)
    with pytest.raises(ValidationError):
        ProfileInput(display_name={"value": "Lan"})

def test_control_char_rejected():
    with pytest.raises(ValidationError):
        ProfileInput(display_name="a\nb")

def test_unknown_property_rejected():
    with pytest.raises(ValidationError):
        ProfileInput(display_name="Lan", role="admin")
```

Ví dụ giả định import `ProfileInput` và sử dụng Pydantic v2. Pydantic v1 hoặc framework khác có API/behavior riêng. Không dùng test schema để khẳng định byte limit ở HTTP boundary.

### Test qua HTTP

Với `httpx`/`TestClient`, gửi body vừa dưới và vượt giới hạn, kiểm tra status/error code và không side effects. Middleware/gateway body cap phải thật sự được cấu hình trong test server, nếu không assertion 413 không có cơ sở.

## 51. Go httptest: body cap và unknown fields

Với `HandleProfile` ở mục 29:

```go
package api

import (
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func postJSON(body string) *httptest.ResponseRecorder {
    req := httptest.NewRequest(
        http.MethodPost, "/api/profile", strings.NewReader(body))
    req.Header.Set("Content-Type", "application/json")

    recorder := httptest.NewRecorder()
    HandleProfile(recorder, req)
    return recorder
}

func TestAcceptsSmallJSON(t *testing.T) {
    got := postJSON("{\"displayName\":\"Lan\"}")
    if got.Code != http.StatusNoContent {
        t.Fatalf("unexpected status %d", got.Code)
    }
}

func TestRejectsTooLongField(t *testing.T) {
    payload := "{\"displayName\":\"" +
        strings.Repeat("a", 81) + "\"}"
    got := postJSON(payload)
    if got.Code != http.StatusUnprocessableEntity {
        t.Fatalf("unexpected status %d", got.Code)
    }
}

func TestRejectsUnknownProperty(t *testing.T) {
    got := postJSON(
        "{\"displayName\":\"Lan\",\"admin\":true}")
    if got.Code != http.StatusBadRequest {
        t.Fatalf("unexpected status %d", got.Code)
    }
}

func TestRejectsOversizeBody(t *testing.T) {
    payload := "{\"displayName\":\"" +
        strings.Repeat("x", 17*1024) + "\"}"
    got := postJSON(payload)
    if got.Code != http.StatusRequestEntityTooLarge {
        t.Fatalf("unexpected status %d", got.Code)
    }
}
```

Fixture chỉ dài khoảng 17 KiB để vượt đúng cap, không dùng payload khổng lồ. Nếu lỗi body cap xảy ra ở bước decoder đọc trailing content, handler cũng phải map `http.MaxBytesError` về 413.

Go `encoding/json` có behavior riêng cho duplicate keys và malformed UTF-8; strict contract cần parser policy/test bổ sung.

## 52. Java/JUnit: code-point length và byte limit

Với `TextPolicy.checkedDisplayName` ở mục 28:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class TextPolicyTest {
    @Test
    void acceptsAsciiBoundary() {
        assertEquals(
            80,
            TextPolicy.checkedDisplayName("a".repeat(80)).length()
        );
    }

    @Test
    void rejectsOverlongAscii() {
        assertThrows(IllegalArgumentException.class, () ->
            TextPolicy.checkedDisplayName("a".repeat(81))
        );
    }

    @Test
    void accepts64EmojiWithinByteCap() {
        String name = "😀".repeat(64);
        assertEquals(name, TextPolicy.checkedDisplayName(name));
    }

    @Test
    void rejects65EmojiOverByteCap() {
        assertThrows(IllegalArgumentException.class, () ->
            TextPolicy.checkedDisplayName("😀".repeat(65))
        );
    }

    @Test
    void normalizesCombiningSequence() {
        assertEquals(
            "é", TextPolicy.checkedDisplayName("e\u0301")
        );
    }
}
```

`TextPolicy` mục 28 chỉ kiểm tra code points/bytes, chưa cấm control chars hoặc malformed Unicode; cần mở rộng nếu business policy yêu cầu.

Với `LimitedJsonMapper.createMapper()`, thêm regression tests cho `maxStringLength`, `maxNestingDepth`, `maxNumberLength` của version thực tế và behavior khi mapper fail. Test body cap riêng ở server/gateway; không coi `@Size` là kiểm tra code-point length nếu contract quy định khác.

## 53. .NET tests: UTF-16, Rune và body limits

Test `ProfileController.Update` ở mục 30:

- 80 ASCII code points hợp lệ, 81 bị từ chối.
- 64 emoji hợp lệ trong 256 UTF-8 bytes; 65 bị từ chối.
- `e + combining acute` trở thành `é` nếu NFC được áp.
- `null`, JSON type sai và input control chars được xử lý đúng policy.
- `Note` được kiểm theo **đơn vị đã công bố**.
- Request body > 16 KiB bị từ chối qua **HTTP server thật**, không chỉ gọi controller trực tiếp.

Đo ba đơn vị:

```csharp
using System.Linq;
using System.Text;

string emoji = "😀";

int utf16Units = emoji.Length;                    // 2
int codePoints = emoji.EnumerateRunes().Count();  // 1
int bytes = Encoding.UTF8.GetByteCount(emoji);    // 4
```

**Cần hoàn thiện trước production:** Kiểm tra thêm byte cap cho `Note` nếu storage yêu cầu; bổ sung policy control chars và error handling phù hợp. Không được thay `Note.EnumerateRunes().Count()` trong ví dụ bằng `Note.Length` nếu hợp đồng công bố code points.

Nếu cần reject malformed UTF-16, test strict Unicode policy riêng vì các APIs đếm/encode có thể thay thế invalid sequences theo runtime.

## 54. Kiểm thử HTTP integration và fuzzing có giới hạn

Một bộ thử qua gateway/server test có thể bao gồm:

```text
Valid ASCII JSON
Valid Unicode JSON
Field đúng bằng limit
Field vượt limit 1 code point
Field dưới code-point cap nhưng vượt UTF-8 byte cap
Body đúng ở HTTP size cap
Body vượt size cap vài bytes
Request chunked không Content-Length
Compressed body nhỏ nhưng inflated body vượt cap
Deeply nested objects/arrays
Array chứa quá nhiều strings
Duplicate keys
Malformed UTF-8 hoặc unpaired surrogate theo policy
Trailing extra JSON token
Missing/null/wrong-type field
Unknown property
```

### Những assert quan trọng

1. HTTP status và error code phù hợp hợp đồng.
2. Không trả raw invalid values trong response.
3. Không ghi secrets và input dài vào logs.
4. Không có DB write, email hoặc external side effect khi từ chối.
5. Parser không tiêu tốn CPU/memory không tương xứng.
6. Normalization không làm thay đổi quyền/identifier ngoài policy.
7. Unicode/byte semantics đồng nhất giữa staging và production.
8. Không bypass body cap bằng chunked/no Content-Length.
9. Không có endpoint phụ dùng parser không giới hạn.
10. Có limits cho concurrency/throughput, không chỉ mỗi request.

**Property-based/fuzzing:** Dùng generators có max size/depth/examples, lưu seed và chạy với hard deadline trong môi trường test. Không gửi payload khổng lồ hoặc decompression bombs vào production/shared CI.

## 55. Ma trận kiểm thử JSON string limits

| Input/tình huống | Lớp cần kiểm tra | Kỳ vọng |
| --- | --- | --- |
| `displayName` = 80 chữ ASCII | Schema | Chấp nhận nếu đúng policy |
| `displayName` = 81 chữ ASCII | Schema | Từ chối |
| 64 emoji (256 UTF-8 bytes) | Code points + byte cap | Chấp nhận nếu contract cho phép |
| 65 emoji (260 UTF-8 bytes) | Code points + byte cap | Từ chối theo cap 256 |
| `e + combining acute` | NFC normalization | Canonicalized trước khi validate |
| `displayName` chứa `\n` | Control-char policy | Từ chối nếu không cho multiline |
| `note` chứa newline | Note policy | Chấp nhận/từ chối theo contract |
| `displayName: null` | Type/schema | Từ chối nếu chỉ string |
| `displayName` missing | Required | Từ chối |
| `displayName: 123` | Type | Không ép number thành string |
| Unknown property `admin` | Field allowlist | Từ chối |
| Duplicate key `role` | Parser semantics | Reject hoặc policy thống nhất |
| JSON escaped `\u0061` | Decoder/schema | Tính theo `a` sau decode |
| Malformed UTF-8 | Decoder | Theo strict/replacement policy |
| Unpaired surrogate | Unicode policy | Behavior được xác minh |
| Body vượt 16 KiB | HTTP body cap | 413 hoặc lỗi body-too-large thích hợp |
| Body chunked quá lớn | Byte counting | Không bypass cap |
| Compressed JSON nở quá lớn | Decompress limit | Reject đúng ngân sách |
| Object sâu vượt max depth | JSON parser | Không parse vô hạn |
| Array quá nhiều tags | Schema/work budget | Từ chối theo maxItems |
| Property name quá dài | Parser/schema | Có cap hoặc từ chối |
| Base64 decode thành blob lớn | Decoded bytes policy | Không cấp phát vượt cap |
| Nested JSON string sai | Inner parser | Reject theo contract |
| JSON Patch sửa `tenantId` | Authorization/field allowlist | Từ chối dù value ngắn |
| Search term có SQL operators | SQL sink | Bind parameters, không nối syntax |
| HTML-like displayName | Browser sink | Text output, không raw innerHTML |
| Regex pattern ngắn nhưng mơ hồ | Regex engine | ReDoS/complexity policy |
| File name có `../` | File storage | Không được chọn raw path |
| Prompt text có chỉ thị điều khiển | AI tool boundary | Không tự cấp quyền tool |
| Validator error chứa PII | Error/log | Không echo secret |
| DB limit nhỏ hơn API max | Storage contract | Reject trước write, không truncate |
| Nhiều requests sát cap liên tiếp | Rate/concurrency | Không cạn tài nguyên |

## 56. Case study: API tạo tài liệu có tags, tiêu đề và ghi chú

Một ứng dụng nhận:

```json
{
  "title": "Hợp đồng tháng 11",
  "note": "Mô tả",
  "tags": ["finance", "legal"],
  "externalReference": "contract-481"
}
```

### Thiết kế ban đầu có lỗi

- Chỉ kiểm tra `Content-Length`, không đếm bytes thực.
- JSON được parse hết mới kiểm tra body size.
- `title.length <= 80` trong JavaScript nhưng docs nói “80 ký tự”, downstream Python dùng `len`.
- `note` không có maxLength; hàng trăm KB được log và index.
- `tags` không có maxItems, mỗi tag tạo một DB query.
- `externalReference` bị cắt 32 UTF-16 units trước khi lưu với unique key.
- `sortBy` lấy raw từ JSON rồi nối vào SQL `ORDER BY`.
- `title` được đưa vào `innerHTML`.
- Validation errors echo raw note.

Rủi ro là **độ dài không nhất quán, log amplification, DoS, key collision, SQL injection/XSS ở downstream sinks và rò dữ liệu trong logs**.

### Thiết kế mới

1. **Gateway:** byte cap thực; không cho direct-origin bypass.
2. **Parser:** giới hạn depth/token/document size theo runtime.
3. **Schema:** `title ≤ 80 code points + 256 UTF-8 bytes`; `note ≤ 2.000 code points`; `tags ≤ 20`, mỗi tag ASCII 1–32; `externalReference` có grammar riêng, không truncate.
4. **Canonicalization:** NFC cho title, không biến đổi opaque IDs.
5. **Validation:** reject wrong type, missing, extra fields và giá trị dài sau normalize.
6. **Authorization:** tenant/owner từ principal, không từ JSON.
7. **Database:** typed APIs, parameterization, transactional uniqueness.
8. **Sort/filter:** enum/constant map, không raw SQL grammar.
9. **UI:** output encoding hoặc `textContent` cho title/note.
10. **Logs:** chỉ event code, field, length bucket, không raw note.
11. **Quotas:** số documents/tags/search queries, rate và concurrency.
12. **Tests:** Unicode boundary, body 413, compressed input, duplicate keys, SQL/HTML sinks, cross-tenant và invalid input không side effects.

```mermaid
flowchart TD
    A[Create document JSON] --> B[HTTP/inflated body cap]
    B --> C[JSON parser constraints]
    C --> D[Field schema + NFC + byte budget]
    D --> E[AuthN/AuthZ]
    E --> F[Typed service + bound DB queries]
    F --> G[Stored document]
    G --> H[Safe HTML text rendering]
    D --> I[Safe validation errors]
    E --> J[Structured audit without raw payload]
```

**Kết quả mong muốn:** Client gửi text trong giới hạn nghiệp vụ nhưng không thể làm rối parser, gây cấp phát không giới hạn, thay tenant/identity hoặc biến text thành SQL/HTML syntax.

## 57. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “HTTP body limit đã giới hạn từng field.” | Tổng bytes và per-field length khác nhau. |
| “`maxLength: 80` nghĩa là 80 UTF-8 bytes.” | JSON Schema quy định theo Unicode code points. |
| “`string.length` đếm ký tự người dùng thấy.” | JavaScript/.NET đếm UTF-16 units. |
| “`len` trong Go giống `len` Python.” | Go string length là bytes; Python str là code points. |
| “Đếm code points là đủ cho DB bytes.” | UTF-8 bytes có thể lớn hơn nhiều. |
| “Grapheme counter ở UI là server validation.” | UI hint và API/storage limits độc lập. |
| “Chuỗi JSON có `\uXXXX` tính theo sáu ký tự.” | JSON parser decode trước schema check. |
| “Schema limit bảo vệ JSON parser.” | Parser có thể cấp phát trước khi schema chạy. |
| “Chỉ check Content-Length là đủ.” | Phải đếm bytes thực và hỗ trợ chunked/no header. |
| “Request nén nhỏ không thể DoS.” | Inflated bytes có thể lớn. |
| “Một `maxStringLength` giới hạn mọi JSON.” | Cần depth, array, property và total body caps. |
| “Missing, null, empty string giống nhau.” | JSON và schema phân biệt rõ. |
| “`minLength: 1` cấm whitespace-only.” | Nó không cấm spaces/tabs. |
| “Cắt chuỗi quá dài là an toàn.” | Dễ collision, sai identifier/authorization. |
| “Đã normalize thì không cần validate lại.” | Transform có thể đổi length/grammar. |
| “Một quy tắc NFC dùng được cho password và displayName.” | Secrets cần representation policy riêng. |
| “Duplicate keys không liên quan string limits.” | Có thể gây parser disagreement/metadata spoofing. |
| “Ajv/Pydantic length validation chống SQL injection.” | SQL cần bind parameters. |
| “Regex ngắn không thể ReDoS.” | Pattern ngắn vẫn có thể catastrophic backtracking. |
| “Filename ngắn không thể traversal.” | `../` rất ngắn nhưng có path semantics. |
| “String limit tự chống prompt injection.” | Trust boundary/tool authorization độc lập. |
| “DB tự truncate đúng policy.” | Truncation có thể làm sai key và business logic. |
| “Chỉ cần test ASCII boundary.” | Cần emoji, combining marks và byte mismatch. |
| “Validation error nên trả raw input để debug.” | Có thể rò secret và gây response/log amplification. |
| “Unit test schema chứng minh 413.” | Phải test HTTP body parser/gateway thật. |

## 58. Checklist review JSON string limits

- [ ] Đã định nghĩa field schema và string type riêng cho từng endpoint?
- [ ] Đã phân biệt body bytes, inflated bytes, parser tokens, code points và storage bytes?
- [ ] Có cap bytes thực ở gateway và app, không chỉ `Content-Length`?
- [ ] Origin/internal routes có body cap nếu gateway bị bypass?
- [ ] Nếu chấp nhận compressed requests, có cap decompressed bytes và CPU/time?
- [ ] Parser có limits cho nesting, tokens/strings/numbers và version đã xác minh?
- [ ] Có reject trailing JSON tokens nếu endpoint chỉ nhận một value?
- [ ] Có duplicate-key policy nhất quán giữa gateway/app/DB parser?
- [ ] Có policy strict/replacement cho UTF-8 và unpaired surrogates?
- [ ] Schema có `required`, `type`, `additionalProperties`, `maxLength`, `minLength`?
- [ ] Đã phân biệt missing, null, empty và whitespace-only values?
- [ ] maxLength được xác định theo nghiệp vụ, không một con số cho mọi fields?
- [ ] Có kiểm tra Unicode code points và UTF-8 bytes theo contract?
- [ ] Có dùng UTF-16-unit limit nếu downstream thực sự cần và không nhầm với code points?
- [ ] Normalization/casefold/trim rõ theo field và validate lại sau biến đổi?
- [ ] Không tự normalize/truncate credentials, opaque IDs, resource/tenant IDs?
- [ ] Không silently truncate giá trị dài rồi đem so sánh hoặc lưu?
- [ ] Arrays có `maxItems` và object fields có bounds phù hợp?
- [ ] Có total work budget cho loops, regex, search, DB calls và async jobs?
- [ ] JSON-in-string được bỏ hoặc có inner parser/schema limits?
- [ ] Base64 có encoded cap, decoded bytes cap và media policy?
- [ ] Không tin role/tenant/user ID trong JSON như authorization context?
- [ ] SQL/NoSQL dùng binding/typed APIs và allowlist cho sort/identifiers?
- [ ] HTML/DOM dùng output encoding/`textContent`, không raw `innerHTML`?
- [ ] Shell/LDAP/XPath/template contexts có phòng vệ chuyên biệt?
- [ ] URL/path có parser/allowlist/authorization riêng, không chỉ length?
- [ ] Regex patterns và texts có ReDoS controls ngoài maxLength?
- [ ] Prompt/AI tool workflow vẫn có trust boundaries và permissions khi text ngắn?
- [ ] DB/search/external API field lengths có tương thích schema?
- [ ] Không có đường parse JSON lần hai với limits khác?
- [ ] Error responses không echo raw values, secrets, stack traces?
- [ ] Structured logs chỉ ghi event/reason/length bucket cần thiết?
- [ ] Có HTTP integration tests cho 413, 400/422 và không side effects?
- [ ] Có Unicode boundary tests emoji, combining marks, bytes/codepoints?
- [ ] Có tests invalid encoding, escaped Unicode, control chars, duplicate keys?
- [ ] Có tests nested JSON, arrays, unknown fields, trailing tokens?
- [ ] Có tests compressed body và no Content-Length/chunked?
- [ ] Có bounded fuzz/property tests, không gây DoS trong CI?
- [ ] Có monitoring rejects, parser failures, latency, memory và rate abuse?
- [ ] Khi nâng runtime/parser/validator, đã chạy Unicode regression corpus?

## 59. Ghi nhớ

**JSON string limits** không chỉ là đặt `maxLength` vào schema. Đó là một hợp đồng nhiều lớp giữa **bytes trên wire**, **parser**, **giá trị Unicode sau decode/normalize**, **business logic** và **các hệ thống nhận dữ liệu tiếp theo**.

Sáu nguyên tắc cốt lõi:

1. **Đếm đúng thứ:** HTTP body bytes khác Unicode code points; UTF-16 units khác UTF-8 bytes và grapheme clusters.
2. **Chặn sớm:** Áp body/inflated-size caps và parser constraints trước khi schema/business logic xử lý.
3. **Validate theo field:** Mỗi chuỗi có type, length, grammar, normalization và byte budget riêng; kiểm tra sau biến đổi.
4. **Không cắt âm thầm:** Đặc biệt với identifier, credentials, permission, signed values và khóa lookup.
5. **Giữ dữ liệu không thành code:** Length validation không thay SQL parameterization, HTML output encoding, path/URL policies, log serialization hoặc AI tool authorization.
6. **Kiểm chứng end-to-end:** Tests phải bao gồm boundary Unicode, body size, parser depth, collections, downstream constraints và behavior khi từ chối.

**Bất biến quan trọng nhất:** **Dữ liệu JSON từ nguồn chưa tin cậy chỉ được đi qua các lớp xử lý trong giới hạn tài nguyên và kiểu dữ liệu đã công bố; việc một chuỗi đạt giới hạn độ dài không cấp cho nó quyền điều khiển cú pháp, thực thi hay quyền truy cập của bất kỳ hệ thống nào.**








