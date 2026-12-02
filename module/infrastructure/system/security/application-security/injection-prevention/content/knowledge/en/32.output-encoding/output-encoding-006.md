# JSON encoder: tuần tự hóa dữ liệu an toàn và giữ đúng ranh giới giữa JSON, HTML và JavaScript

> **Chương:** Output encoding  
> **Bài học:** JSON encoder  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như câu lệnh, truy vấn hoặc cú pháp thực thi. Nội dung liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các kỹ thuật phòng vệ gồm tham số hóa, output encoding, kiểm thử và kiểm soát theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **JSON encoder/serializer** chuyển cấu trúc dữ liệu thành văn bản JSON theo cú pháp, khác với URL encoding, HTML escaping hay JavaScript source escaping.
2. Nêu các ký tự cần escape trong JSON string: dấu nháy kép, dấu gạch chéo ngược, nhóm control characters và biểu diễn Unicode.
3. Phân biệt **JSON được trả bằng HTTP với MIME `application/json`** và **JSON được nhúng vào HTML/script/attribute**, vốn đi qua nhiều parser khác nhau.
4. Giải thích vì sao `JSON.stringify`/`json.dumps` **không tự ngăn `</script>` kết thúc thẻ script** khi dùng sai context; biết cách chuyển ký tự `<` thành escape JSON trước khi nhúng.
5. Dùng API chuẩn của JavaScript/Node.js, Python/Flask/Jinja2, Java/Jackson, Go, .NET, PHP để serialize và phản hồi JSON.
6. Tránh ghép JSON thủ công, double encoding, dùng `eval`/`Function` để parse, JSONP không kiểm soát và lạm dụng HTML/script sinks.
7. Kiểm tra dữ liệu đầu vào bằng schema, chọn **response DTO/field allowlist**, giới hạn bytes/depth, kiểm soát quyền và không tưởng encoding là biện pháp thay thế authorization.
8. Viết tests cho round-trip, dấu nháy, backslash, CR/LF, Unicode, nội dung trông giống HTML/script, MIME type và các tình huống lỗi.
9. Đưa ra quyết định đúng theo **context matrix**: JSON API, HTML text, HTML attribute, inline JavaScript, JSON-LD và DOM.

## 1. JSON encoder giải quyết vấn đề nào?

Một ứng dụng cần gửi dữ liệu từ server sang client:

```json
{
  "id": "DOC-42",
  "name": "Báo cáo \"tháng 11\".pdf",
  "downloadable": true
}
```

Một tên file hoặc lời nhắn do user cung cấp có thể chứa dấu `"`, gạch ngược, newline, ký tự Unicode, HTML-looking text và những ký tự có nghĩa với parser khác.

Nếu tự tạo JSON bằng phép nối chuỗi:

```javascript
// Không an toàn về cú pháp/đúng ngữ nghĩa:
const responseText =
  '{"name":"' + userProvidedName + '"}';
```

thì một giá trị có dấu `"` hoặc newline có thể làm hỏng cấu trúc JSON, thêm trường sai, khiến parser lỗi hoặc làm gateway/client giải thích khác nhau.

**JSON encoder** nhận **giá trị dữ liệu** — string, number, boolean, array, object, null — và tạo **biểu diễn JSON hợp lệ**. Nó đặt dấu nháy, escape các ký tự JSON-special và đi qua collections một cách nhất quán.

Ở Node.js, bộ encoder quen thuộc là `JSON.stringify`; ở Python là `json.dumps`; ở Java là `ObjectMapper.writeValueAsString`; ở Go là `json.Marshal`; ở .NET là `JsonSerializer.Serialize`.

**Mục tiêu chính:** dữ liệu vẫn được biểu diễn như **giá trị JSON**, không bị nâng thành cú pháp của JSON document.

## 2. JSON là data format, không phải câu lệnh JavaScript

Dù tên là *JavaScript Object Notation*, JSON không phải nguồn JavaScript tùy ý.

JSON cho phép những loại cơ bản:

- Object có keys là strings.
- Array.
- String.
- Number theo grammar JSON.
- Boolean `true`/`false`.
- `null`.

JSON không hỗ trợ:

- Chú thích `// ...`.
- Trailing comma.
- Function definition/call.
- `undefined`.
- BigInt literal kiểu `42n`.
- `NaN`, `Infinity` theo JSON chuẩn.
- Object keys không được bao bằng dấu nháy kép.
- Các biểu thức như `1 + 2`.
- Regex literals hoặc class instances.

Ví dụ:

```json
{"count": 2, "name": "An", "enabled": true}
```

hợp lệ, trong khi:

```javascript
// Không phải JSON:
{count: 1 + 1, name: "An", enabled: undefined}
```

là cú pháp JavaScript object expression theo ngữ cảnh, không phải tài liệu JSON.

**Không dùng `eval(jsonText)` để giải mã JSON.** Hãy dùng parser JSON như `JSON.parse`, `json.loads`, `ObjectMapper.readValue` hoặc tương đương.

## 3. Source → encoder → sink: sơ đồ ranh giới

```text
Untrusted data
 request / DB / webhook / filename / text
                  |
                  v
       Type and schema validation
                  |
                  v
        Server-owned response DTO
                  |
                  v
          JSON encoder/serializer
                  |
       +----------+-----------+
       |                      |
       v                      v
HTTP application/json   Embedded in HTML
       |                      |
       v                      v
 JSON parser only       HTML parser first
       |                then JS/JSON parser
       v                      |
  Client object               v
                        Extra HTML-safe
                        embedding rules
```

**Cùng một JSON string** có thể an toàn như body của một `application/json` response nhưng **không an toàn nếu nối trực tiếp vào HTML**.

Ranh giới quan trọng là **parser nào sẽ xử lý bytes tiếp theo**. Nếu bytes nằm trong HTML document, browser HTML tokenizer đọc chúng trước khi JavaScript/JSON parser có cơ hội.

## 4. Encoding theo ngữ cảnh không phải một hàm dùng chung

| Sink | Ngôn ngữ/cú pháp | Phòng vệ đúng |
|---|---|---|
| HTTP JSON body | JSON | JSON serializer chuẩn, MIME/headers đúng |
| HTML text node | HTML | HTML text escaping, template autoescape |
| HTML attribute | HTML attribute grammar | Attribute escaping và quote thuộc tính |
| Inline `<script>` JavaScript | HTML trước, JavaScript sau | Tránh inline; nếu buộc có, JS/JSON serialization **và** HTML script-boundary protection |
| `<script type="application/json">` | HTML raw text trước, JSON sau | JSON serialize, escape `<` để vô hiệu kết thúc script |
| `data-*` attribute chứa JSON | JSON sau HTML attribute | JSON serialize, sau đó HTML attribute escape |
| JavaScript DOM update | DOM APIs | `textContent`/safe binding, không `innerHTML` |
| URL/query parameter | URL grammar | URL component encoding, URL scheme/origin policy |
| CSS value | CSS grammar | Typed style API/allowlist, không raw CSS source |
| SQL query value | SQL grammar | Parameterized query, không JSON escaping |
| Shell/CLI operand | Shell/argv semantics | Không ghép shell; fixed executable và argv |
| HTTP header | Header grammar | Structured header API, field validation |
| CSV cell | CSV + spreadsheet formula grammar | CSV serialization và formula-safe export policy |

**JSON escaping chỉ giải quyết JSON grammar.** Nó không làm dữ liệu đáng tin để đưa vào HTML, SQL, shell hoặc template source.

## 5. Bộ ký tự bắt buộc escape trong JSON string

Theo grammar JSON, string được bao bằng dấu nháy kép. Những trường hợp tiêu biểu:

| Ký tự/nhóm | Biểu diễn JSON | Ý nghĩa |
|---|---|---|
| Dấu nháy kép `"` | `\"` | Không kết thúc string sớm |
| Backslash `\` | `\\` | Không bắt đầu escape tùy ý |
| Backspace U+0008 | `\b` | Escape control char |
| Form feed U+000C | `\f` | Escape control char |
| Newline U+000A | `\n` | Không chứa LF literal trong JSON string |
| Carriage return U+000D | `\r` | Không chứa CR literal |
| Tab U+0009 | `\t` | Escape control char |
| Control U+0000–U+001F | `\u00XX` nếu không có short form | Bắt buộc escape |
| Solidus `/` | `\/` *tùy chọn* | Không bắt buộc theo JSON grammar |
| Chữ Unicode thông thường | Literal Unicode hoặc `\uXXXX` | Tùy serializer/options |

Ví dụ chuỗi trong bộ nhớ chứa:

```text
Tên: "Tài liệu"
Dòng hai\temp
```

JSON representation có thể là:

```json
{"description":"Tên: \"Tài liệu\"\nDòng hai\\temp"}
```

**Lưu ý:** chuỗi nguồn ở ví dụ text có hai dòng thật; chuỗi trong JSON code block chỉ có các escape sequences. JSON string không được chứa literal unescaped U+000A.

## 6. Không phải mọi ký tự giống “payload” đều cần xóa

Một người dùng có thể nhập nội dung hợp pháp:

```text
Nhóm nghiên cứu viết: <section> và dùng dấu "quote".
```

JSON encoder phải **bảo toàn giá trị dữ liệu**, không tự ý xóa dấu `<`, `>`, quote hoặc slash.

Ví dụ:

```javascript
const value = {
  note: '<section title="Mẫu">Nội dung</section>'
};

const serialized = JSON.stringify(value);
const decoded = JSON.parse(serialized);

console.assert(decoded.note === value.note);
```

Ở JSON response đúng MIME, chuỗi này vẫn là một string. Nếu client lấy `note` và gán vào `element.textContent`, nó vẫn được hiển thị như text.

Ngược lại, nếu client dùng `element.innerHTML = note`, browser sẽ parse nó như HTML. Đó là **HTML/DOM sink** khác, không phải lỗi JSON encoder.

**Đừng nhầm encoding với nội dung policy.** Business validation quyết định dữ liệu được phép nhận; output encoding quyết định parser ở điểm hiển thị hiểu nó như dữ liệu hay cú pháp.

## 7. JavaScript: dùng JSON.stringify

```javascript
const payload = {
  filename: 'Báo cáo "A\\B".pdf',
  description: 'Dòng 1\nDòng 2',
  approved: false,
  tags: ["an toàn", "dữ liệu"],
  count: 2,
  metadata: null
};

const jsonText = JSON.stringify(payload);
const restored = JSON.parse(jsonText);

console.assert(restored.filename === payload.filename);
console.assert(restored.description === payload.description);
console.assert(restored.tags[0] === "an toàn");
```

`JSON.stringify` tự quản lý:

- Quotes và JSON punctuation.
- Escape quote, backslash và control characters trong strings.
- Nested arrays/objects.
- `true`/`false`/`null` và numbers JSON.
- Unicode representation theo JavaScript engine.

Điều nó **không** làm:

- Xác thực người dùng hoặc schema.
- Xóa trường bí mật khỏi object.
- Giới hạn dữ liệu sau serialize theo business policy.
- Biến string an toàn cho mọi HTML/JavaScript context.
- Tự chặn browser thực thi HTML nếu string được gán vào `innerHTML`.

**Đừng viết một hàm `escapeJson` thủ công để thay `JSON.stringify`.**

## 8. Round-trip semantics: serialize rồi parse

Một đặc tính cốt lõi:

```text
value
  |
  v
JSON encoder
  |
  v
serialized JSON text
  |
  v
JSON decoder
  |
  v
semantically equivalent JSON value
```

Đối với các giá trị nằm hoàn toàn trong JSON data model, kết quả nên tương đương về dữ liệu.

Tuy nhiên, round-trip có các giới hạn quan trọng:

- JSON không giữ prototype/method của JavaScript class instance.
- `Date` trong JavaScript thường được chuyển thành ISO string qua `toJSON()`.
- `Map`/`Set` không tự chuyển thành cấu trúc JSON dự kiến nếu không có mapping riêng.
- Số nguyên vượt `Number.MAX_SAFE_INTEGER` có thể không giữ chính xác khi đi qua JavaScript number.
- `undefined`/functions/symbols không có representation JSON thông thường.
- `NaN` và `Infinity` không thuộc JSON chuẩn.
- Object property order không phải hợp đồng business trừ khi có quy tắc canonicalization riêng.

**Round-trip phải được kiểm thử trên response DTO thực**, không kỳ vọng serializer bảo toàn mọi đặc tính runtime object.

## 9. JSON.stringify: undefined, function và symbol

Trong JavaScript:

```javascript
const obj = {
  name: "An",
  optional: undefined,
  callback: () => {},
  marker: Symbol("id")
};

console.log(JSON.stringify(obj)); // {"name":"An"}

console.log(JSON.stringify([undefined])); // [null]
console.log(JSON.stringify(undefined));   // undefined
```

Một `undefined` top-level dẫn tới **giá trị trả về JavaScript `undefined`**, không phải JSON text `"undefined"`.

Vì vậy:

- Không coi `JSON.stringify(value)` luôn trả string.
- Định nghĩa response schema/DTO trước serialize.
- Không gửi body tùy ý khi serialization result là undefined.
- Không dựa vào omission của `undefined` như cơ chế field-level authorization.
- Với optional fields, định nghĩa rõ missing/null semantics.
- Test response parser/client behavior cho missing và explicit null.

Một API contract tốt tránh ép khách hàng suy ra quyền/hành động từ việc trường tình cờ bị bỏ do JavaScript runtime.

## 10. JSON.stringify: non-finite numbers, BigInt, cycles và hooks

Một số trường hợp:

```javascript
console.log(JSON.stringify({x: NaN, y: Infinity}));
// {"x":null,"y":null}

console.log(JSON.stringify([NaN, -Infinity]));
// [null,null]

// JSON.stringify({id: 42n}) ném TypeError.
// Object graph có cycle cũng ném TypeError.
```

Với object có `toJSON` hoặc getter, `JSON.stringify` có thể **gọi code** khi lấy giá trị. Điều này quan trọng nếu đang serialize một object runtime phức tạp thay vì plain validated DTO.

Phòng vệ:

1. Dựng **response object gồm primitive JSON values** và các nested DTO có schema rõ.
2. Không serialize trực tiếp model/entity có secrets và virtual getters phức tạp.
3. Quy định cách biểu diễn BigInt/decimal/money dưới dạng string hoặc số trong safe range.
4. Reject non-finite values khi business contract yêu cầu.
5. Xử lý lỗi serialization như lỗi ứng dụng; đừng trả partial response gây hiểu nhầm.
6. Không coi `JSON.stringify` là sandbox cho một object có methods/getters tùy ý.

## 11. Nguy cơ ghép JSON thủ công

Ví dụ API tự dựng response:

```javascript
// Anti-pattern:
function jsonResponseUnsafe(username) {
  return '{"username":"' + username + '","enabled":true}';
}
```

Với tên `An "Junior"`, kết quả không còn JSON hợp lệ. Với ký tự backslash/newline, parser có thể hiểu khác hoặc reject.

Giải pháp:

```javascript
function jsonResponseSafe(username) {
  return JSON.stringify({
    username,
    enabled: true
  });
}
```

**Bất kể input nào**, encoder đúng phải khiến username vẫn là value string trong JSON parse tree.

Tránh những anti-pattern tương tự:

```python
# Sai:
body = '{"username":"' + username + '"}'
```

```java
// Sai:
String body = "{\"username\":\"" + username + "\"}";
```

Bằng cách xây **typed objects** và gọi serializer, ứng dụng cũng tránh phải tự quyết định escape quote, newline và Unicode.

## 12. JSON encoding và JSON parsing: hai hướng khác nhau

- **Encoding/serialization:** object → JSON text.
- **Decoding/parsing:** JSON text → object.

Quy tắc bảo vệ khác nhau:

| Hướng | Vấn đề chính | Kiểm soát |
|---|---|---|
| Encode | Data bị tự ghép thành JSON syntax sai | JSON serializer |
| Decode | Input sai type/shape/depth hoặc quá lớn | Byte/parser/schema limits |
| Encode vào HTML | HTML parser diễn giải text trước JSON parser | HTML-safe embedding |
| Decode rồi update DB | Mass assignment/NoSQL operators | DTO + field allowlist + authorization |
| Encode rồi client dùng `innerHTML` | DOM HTML injection/XSS | `textContent`/safe DOM APIs |
| Encode vào URL | URL scheme/path confusion | URL encoding + allowed origin/route |
| Encode log/CSV | CRLF/CSV formula injection | Structured log/CSV formula policy |

Một API có thể serialize đúng nhưng vẫn truyền quá nhiều thông tin hoặc đưa dữ liệu vào sink nguy hiểm. **Đúng cú pháp JSON là điều kiện cần, không phải toàn bộ security contract.**

## 13. JSON response qua HTTP là use case cơ bản

Một response JSON đúng:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff

{"documentId":"DOC-42","filename":"Báo cáo \"A\".pdf"}
```

Trong API hiện đại, framework thường xử lý content type và serialization.

Điểm cần kiểm tra:

- Header `Content-Type` phản ánh **JSON**, không trả `text/html` vì nhầm framework response API.
- `X-Content-Type-Options: nosniff` là defense-in-depth cho MIME handling; không thay đúng MIME.
- Không bật arbitrary JSONP/callback wrapping.
- Có authentication/authorization trước khi trả fields nhạy cảm.
- CORS chỉ cho origins theo policy, không cấp quyền đọc cross-origin tùy tiện.
- Session cookies và CSRF policies phải phù hợp loại endpoint/method.
- Set caching headers đúng độ nhạy cảm của response.
- Đặt response byte/resource limits với dữ liệu có thể rất lớn.
- Không chuyển serialized JSON sang HTML bằng cách nối vào template chưa kiểm soát.

**JSON response qua HTTP không cần HTML escape toàn bộ body**. Điều đó có thể làm hỏng JSON hoặc thay nội dung nếu áp nhầm HTML escaping lên structure.

## 14. Node.js/Express: res.json thay vì tự nối body

```javascript
const express = require("express");
const app = express();

app.get("/api/documents/:id", async (req, res) => {
  const document = await loadAuthorizedDocument(
    req.user, req.params.id
  );

  const dto = {
    id: document.id,
    filename: document.originalFilename,
    status: document.status
  };

  res.set("X-Content-Type-Options", "nosniff");
  return res.status(200).json(dto);
});
```

Giải thích:

- `loadAuthorizedDocument` là dependency minh họa; ứng dụng thật phải xác thực **actor/tenant/document access**.
- `res.json(dto)` sử dụng JSON serialization và đặt MIME phù hợp theo framework.
- DTO chỉ chứa fields đã được phép trả, **không truyền nguyên DB entity** nếu có secrets.
- Không thêm JSONP option cho phép callback từ request.
- Với dữ liệu dạng stream lớn, cần thiết kế pagination/bounded serialization.

Lưu ý một số frameworks có **JSON escaping settings** khác nhau. Đúng JSON response không đồng nghĩa một string do framework sinh ra có thể sao chép nguyên vào inline `<script>` mà vẫn an toàn.

## 15. Browser client: response.json() rồi dùng safe DOM sink

```javascript
async function showFilename(documentId, labelElement) {
  const response = await fetch(
    "/api/documents/" + encodeURIComponent(documentId),
    { credentials: "same-origin" }
  );

  if (!response.ok) {
    throw new Error("Document request failed");
  }

  const dto = await response.json();

  if (typeof dto.filename !== "string") {
    throw new TypeError("Unexpected API response");
  }

  labelElement.textContent = dto.filename;
}
```

`response.json()` parse response như JSON, không thực thi response text như JavaScript source. `textContent` hiển thị filename như text, không parse HTML markup.

Sai hướng:

```javascript
// Không dùng với text đến từ JSON response:
labelElement.innerHTML = dto.filename;
```

Nếu sản phẩm thực sự hỗ trợ rich HTML, phải có HTML sanitization và DOM policy riêng. **JSON decoder không phải sanitizer HTML**.

## 16. Nguy cơ đặc biệt: JSON được nhúng vào HTML

Server-side rendering thường muốn đưa initial state vào trang:

```html
<script>
  window.initialData = {"filename":"report.pdf"};
</script>
```

Một lỗi thường gặp:

```text
Server serialize user data bằng JSON serializer chuẩn.
Sau đó ghép JSON text vào nội dung <script>.
Lập trình viên kết luận: "Đã JSON encode nên chắc chắn an toàn."
```

Nhưng browser **HTML parser chạy trước JavaScript parser**. Nó không biết nội dung nằm trong `window.initialData` là string JSON hay expression; khi thấy **closing script tag** tương ứng, nó có thể kết thúc script element.

Một filename chứa text `</script>` (hoặc biểu diễn khác phù hợp với HTML parser) có thể phá ranh giới HTML dù string đó được JSON encode đúng.

**Đây là lỗi của context embedding, không phải lỗi vi phạm JSON syntax.**

## 17. Vì sao JSON.stringify không tự escape dấu <?

Ví dụ:

```javascript
const filename = "</script><p>Tên tệp</p>";

const json = JSON.stringify({ filename });

console.log(json);
// {"filename":"</script><p>Tên tệp</p>"}
```

Đây là **JSON hợp lệ**. Nhưng nếu chèn nguyên vào HTML raw text:

```html
<script>
  window.initialData = {"filename":"</script><p>Tên tệp</p>"};
</script>
```

HTML parser có thể kết thúc `<script>` tại chuỗi `</script>` bên trong JSON string, rồi xử lý phần còn lại như HTML. Nếu phần còn lại có active markup hoặc script, đó là XSS sink.

Không cần mô phỏng lệnh độc hại để chứng minh bug: một đoạn text dạng `</script><p>...` đủ minh họa **parser boundary failure**.

Điểm quan trọng: **backslash escaping của JSON quotes không có tác dụng với HTML end-tag recognition**. HTML parser không dùng JSON grammar khi phân định kết thúc thẻ script.

## 18. HTML-safe JSON embedding: escape < sau serialize

Một cách thường dùng: **serialize JSON trước**, sau đó thay ký tự `<` trong **serialized JSON text** bằng escape JSON tương đương `\u003c`.

Ví dụ JavaScript:

```javascript
function htmlSafeJsonText(value) {
  const json = JSON.stringify(value);

  if (typeof json !== "string") {
    throw new TypeError("Expected JSON-serializable value");
  }

  return json.replace(/</g, "\\u003c");
}

const state = {
  filename: "</script><p>Tên tệp</p>"
};

const safe = htmlSafeJsonText(state);

console.assert(!safe.includes("</script>"));
console.assert(JSON.parse(safe).filename === state.filename);
```

Tại sao đúng trong phạm vi này?

- Thay `<` bằng `\u003c` trong serialized JSON string không thay **giá trị sau khi JSON.parse**.
- HTML parser không nhìn thấy literal `<` để nhận diện `</script>` tại vị trí đó.
- `JSON.parse` giải mã `\u003c` trở lại ký tự `<` khi dữ liệu được dùng như data.
- Hãy áp transformation lên **serialized JSON**, không thay ký tự trước khi JSON serialize khiến backslash bị encode lần nữa.

Có thể escape thêm `>`, `&`, U+2028/U+2029 và một số ký tự theo yêu cầu compatibility; cần bảo đảm tất cả thay thế **vẫn tạo JSON hợp lệ**.

**Đừng HTML-encode JSON source bằng cách thay quotes thành `&quot;` trong raw `<script>`**; HTML entities không được diễn giải như ở HTML text/attribute trong script raw-text context.

## 19. Script data block không tự loại bỏ HTML-parser boundary

Một lựa chọn khác để không chạy inline JavaScript:

```html
<script id="bootstrap-data" type="application/json">
{"filename":"report.pdf"}
</script>
```

Sau đó client đọc:

```javascript
const node = document.getElementById("bootstrap-data");
const bootstrap = JSON.parse(node.textContent);
```

Ưu điểm:

- Content không phải executable JavaScript trong thẻ `type="application/json"`.
- Client dùng JSON parser rõ ràng.
- Có thể giảm phụ thuộc inline script execution và phù hợp kiến trúc CSP.

**Nhưng HTML parser vẫn nhận diện `</script>` trong mọi script element, kể cả `type="application/json"`.** Nếu dữ liệu có literal closing tag trong serialized JSON, nó vẫn có thể kết thúc element và phần tiếp theo thành HTML.

Vì vậy server phải xuất **HTML-safe serialized JSON text** (chẳng hạn escape `<` thành `\u003c`) trước khi đặt vào data block.

## 20. Dùng API riêng thay vì nhúng JSON: lựa chọn dễ kiểm soát

Ở nhiều ứng dụng, cách đơn giản hơn là tải dữ liệu qua endpoint:

```text
GET /page
   -> HTML shell

GET /api/bootstrap
   -> application/json
   -> fetch().json()
   -> safe DOM bindings
```

Ưu điểm:

- Không tạo `</script>` embedding hazard.
- Phân tách CSP, HTML và JSON responsibilities.
- API có thể có cache/authorization riêng.
- Tránh sinh inline script do dữ liệu người dùng.
- Dễ dùng typed schema và kiểm thử response.

Nhược điểm:

- Có thêm request hoặc điều phối client.
- Có thể ảnh hưởng SSR hydration/time-to-interactive.
- Cookie/CORS/CSRF/caching vẫn cần thiết kế.

Không có quy tắc phải luôn dùng fetch; **server-rendered state vẫn có thể an toàn** nếu dùng serializer HTML-safe, nhưng phải hiểu ranh giới parser rõ ràng.

## 21. JSON trong HTML attribute: cần hai lớp encoding

Một template muốn chứa JSON trong `data-config`:

```html
<div id="card" data-config='{"name":"report.pdf"}'></div>
```

JSON text có thể chứa dấu nháy đơn `'` (JSON không bắt buộc escape apostrophe). Nếu đặt trực tiếp vào **single-quoted HTML attribute**, dấu `'` có thể kết thúc attribute.

Quy trình đúng:

```text
Typed data object
   |
   v
JSON serialize
   |
   v
HTML ATTRIBUTE escape (quote + ampersand + angle brackets)
   |
   v
Write into quoted attribute
   |
   v
Browser HTML parser -> attribute value
   |
   v
JSON.parse(attribute value)
```

Ví dụ Python:

```python
import json
from html import escape

payload = {"filename": "An's <b>report</b>.pdf"}

json_text = json.dumps(payload, ensure_ascii=False)
attribute_text = escape(json_text, quote=True)

html_fragment = (
    '<div id="card" data-config="' +
    attribute_text +
    '"></div>'
)
```

Ở đây `html.escape(..., quote=True)` dùng cho **attribute value**. Browser sẽ decode HTML character references khi tạo DOM attribute; client đọc bằng `getAttribute("data-config")` rồi `JSON.parse`.

**Không dùng `html.escape` như bước thay thế JSON serialization**, và không dùng output attribute-escaped này nguyên trong `<script>` raw text.

## 22. HTML text context không phải JSON context

Một template có thể hiển thị JSON cho người dùng như text:

```html
<pre id="debug"></pre>
```

Client:

```javascript
const debugNode = document.getElementById("debug");
const jsonText = JSON.stringify({
  filename: "<p>report</p>"
}, null, 2);

debugNode.textContent = jsonText;
```

Cách này an toàn về HTML parsing vì `textContent` không tạo elements từ dấu `<`.

Ở server-side HTML template:

```jinja2
<pre>{{ json_display_text }}</pre>
```

Nếu autoescape đúng HTML text context, nội dung JSON được hiển thị thay vì được trình duyệt diễn giải thành markup.

Tuy nhiên **JSON text hiển thị** khác với **JSON được nhúng để parse**. Nếu HTML escape để hiển thị, chuỗi trong HTML source sẽ không còn là JSON text nguyên dạng; client phải đọc từ DOM/textContent theo cách được thiết kế.

## 23. Tránh inline event handler và javascript: URLs

Không dùng JSON encoder làm lý do để đặt dữ liệu vào:

```html
<!-- Không đưa raw JSON/string vào inline handler: -->
<button onclick="handleData(/* user-controlled source */)">Mở</button>
```

Hoặc:

```text
href="javascript:..."
```

Đây là **JavaScript source / URL scheme sinks**, có quy tắc bảo vệ khác và dễ gây XSS.

Cách tốt hơn:

```javascript
const button = document.getElementById("open-button");
button.addEventListener("click", () => {
  handleData(validatedConfig);
});
```

Và dùng safe DOM APIs để ghi text.

**Inline handler không cần thiết trong ứng dụng hiện đại**; hạn chế nó giảm số ngữ cảnh phải escape thủ công và làm CSP hiệu quả hơn.

## 24. U+2028/U+2029 và JavaScript embedding compatibility

Hai Unicode characters đáng biết:

- U+2028 LINE SEPARATOR.
- U+2029 PARAGRAPH SEPARATOR.

Trong JSON strings, các ký tự Unicode hợp lệ có thể xuất hiện literal hoặc dạng `\u2028`/`\u2029`. Lịch sử JavaScript engines từng có khác biệt khi nhúng chúng vào **JavaScript source**; ECMAScript hiện đại hỗ trợ “JSON superset” hơn các bản cũ.

Quy tắc thực dụng:

- Nếu truyền bằng `application/json` và client dùng JSON parser, không cần giả định JavaScript source grammar.
- Nếu nhúng vào inline `<script>`, có thể escape U+2028/U+2029 như lớp compatibility để code hỗ trợ cả older engines/toolchains.
- Tránh tự viết JSON encoder; dùng thư viện có options HTML-safe/JS-safe tương ứng.
- Test **runtime/client targets thực**, không tuyên bố mọi JSON string literal đều tương đương JS literal ở mọi engine lịch sử.

**Escape `<` chống HTML script-boundary và escape U+2028/U+2029 cho compatibility giải quyết hai vấn đề khác nhau.**

## 25. HTML-safe transformation phải giữ JSON parse được

Có thể viết một encoder cho việc nhúng vào `<script>` bằng **post-serialization transforms**. Ví dụ Node.js:

```javascript
function jsonForScriptElement(value) {
  const json = JSON.stringify(value);

  if (typeof json !== "string") {
    throw new TypeError("JSON object expected");
  }

  return json
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

const original = {
  title: "</script><p>& ' \"</p>",
  note: "Dòng\nmới"
};

const embedded = jsonForScriptElement(original);

console.assert(!embedded.includes("</script>"));
console.assert(
  JSON.parse(embedded).title === original.title
);
```

Một số điểm:

1. `JSON.stringify` được gọi **trước** các replacements.
2. Replacement strings là dấu `\` + `u` + bốn chữ số hex **trong JSON text**, không phải các ký tự `<`, `>`, `&` thực.
3. Khi parse, dữ liệu gốc được khôi phục.
4. String `</script>` không còn literal trong HTML source.
5. Không dùng kết quả làm HTML attribute **nếu chưa có attribute escaping**.
6. Nếu render vào JavaScript source, vẫn cần CSP/script policy và kiểm soát loại data/root expression.
7. Mỗi serializer có các options khác nhau; không nhất thiết phải tự viết transformation nếu framework cung cấp helper chuyên dụng đã kiểm thử.

## 26. Đừng escape trước rồi lại serialize

Một anti-pattern là xử lý input:

```javascript
const name = "<report>";
const preEscaped = name.replace(/</g, "\\u003c");

const json = JSON.stringify({ name: preEscaped });
```

Ở đây `preEscaped` chứa các ký tự literal `\`, `u`, `0`... Thao tác `JSON.stringify` sẽ escape backslash thêm lần nữa.

Khi `JSON.parse(json)`, kết quả có thể là literal text `\u003c`, **không phải dấu `<` gốc**. Đây là lỗi **double encoding / sai thứ tự pipeline**.

Thứ tự đúng:

```text
Untrusted original data
       |
       v
Serialize as JSON
       |
       v
Apply embedding-context encoding to serialized JSON text
       |
       v
Insert into target context
```

Nên dùng các API cụ thể như framework `tojson` helper thay vì nhiều hàm `escape...` tự viết chồng lên nhau, vì lỗi thứ tự rất dễ xảy ra.

## 27. Python json.dumps: strict và Unicode

Python stdlib:

```python
import json

data = {
    "filename": 'Báo cáo "An".pdf',
    "note": "Dòng 1\nDòng 2",
    "enabled": True,
    "count": 2,
    "other": None
}

encoded = json.dumps(
    data,
    ensure_ascii=False,
    allow_nan=False,
    separators=(",", ":")
)

decoded = json.loads(encoded)
assert decoded == data
```

Lưu ý:

- `ensure_ascii=False` cho phép Unicode không-ASCII xuất hiện ở dạng ký tự thực trong JSON text; cần đảm bảo output encoding, thường là UTF-8.
- `ensure_ascii=True` (mặc định) sẽ dùng escape cho nhiều ký tự không-ASCII; **không có nghĩa nó tự escape `<` hoặc `</script>`**.
- `allow_nan=False` yêu cầu reject NaN/Infinity thay vì xuất các token nonstandard.
- `separators=(",", ":")` là tùy chọn giảm whitespace, không phải kiểm soát bảo mật.
- Python `json.dumps` có thể ném `TypeError` với objects không JSON-serializable; nên quyết định DTO trước.
- Với decimals/money, hãy chọn cách biểu diễn đúng precision; không tùy tiện chuyển sang float.

Không tự nối JSON string để “tránh thư viện nặng”; stdlib encoder xử lý escape và cấu trúc đáng tin cậy hơn.

## 28. Python: HTML-safe JSON text cho data block

Khi cần nhúng JSON server-side vào `<script type="application/json">` mà không dùng framework helper, ta có thể dùng `json.dumps` rồi thay ký tự `<` trong **serialized text**:

```python
import json

def json_for_script_element(value: object) -> str:
    serialized = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False
    )

    return (
        serialized
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )

data = {"filename": "</script><p>Mẫu</p>"}
safe = json_for_script_element(data)

assert "</script>" not in safe
assert json.loads(safe) == data
```

Lưu ý:

- `"\\u003c"` trong source Python đại diện chuỗi **backslash + u003c**, tức JSON escape sequence được giữ trong output.
- `"\u2028"` trong source đại diện ký tự Unicode U+2028 thật, còn `"\\u2028"` là chuỗi escape JSON cần xuất.
- Tránh HTML `&lt;`/`&quot;` transformations trên JSON source trong script raw text; HTML entity decoding ở đó không tương đương với HTML text context.
- Function này **không dùng để tạo HTML attribute value** nếu không có attribute escaping.
- Nội dung HTML wrapper và vị trí chèn JSON vẫn do server template tin cậy xác định.
- Chỉ chèn đúng một serialized JSON value, không nối tùy tiện vào script language constructs khác.

**Đừng gọi `json_for_script_element(userProvidedJsonString)` rồi tưởng nó validate shape.** Nó sẽ serialize cả string thành JSON string value, không xác minh cấu trúc nghiệp vụ.

## 29. Flask: jsonify cho API

Với Flask, nên trả object qua `jsonify` hoặc JSON provider do app cấu hình thay vì tự tạo chuỗi response.

```python
from flask import Flask, jsonify, abort

app = Flask(__name__)

@app.get("/api/documents/<document_id>")
def get_document_api(document_id: str):
    # Demo: load_authorized_document phải tồn tại và
    # kiểm tra quyền đối với user/tenant thực tế.
    document = load_authorized_document(document_id)

    if document is None:
        abort(404)

    response = jsonify({
        "id": document.id,
        "filename": document.original_filename,
        "status": document.status
    })

    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
```

Cần triển khai đúng:

1. `load_authorized_document` phải dùng verified principal/tenant từ authentication context; đoạn code không phải chức năng authorization hoàn chỉnh.
2. Dữ liệu trả về phải là **response DTO có field allowlist**, không phải raw ORM model.
3. JSON provider của app được cấu hình nhất quán về custom types, Unicode và non-finite numbers.
4. Không thêm `render_template_string` để “tối ưu” JSON response.
5. Với dữ liệu nhạy cảm, cấu hình cache headers và CORS đúng policy.
6. Với lỗi, dùng JSON error serializer, không nối raw tên file vào response text.

Flask version có thể thay đổi chi tiết JSON provider và cách định nghĩa custom serializers; kiểm thử trên runtime thật.

## 30. Jinja2/Flask: dùng filter tojson khi nhúng vào script

Jinja2 cung cấp filter `tojson` chuyên để serialize giá trị sang JSON và làm output phù hợp cho **HTML document và `<script>` context**, với những hạn chế đặc thù cho HTML attributes.

Trong template do developer sở hữu:

```jinja2
<script id="bootstrap-data" type="application/json">
  {{ bootstrap_data|tojson }}
</script>
```

Client:

```javascript
const dataNode = document.getElementById("bootstrap-data");
const initialState = JSON.parse(dataNode.textContent);
```

Hoặc khi cần một JavaScript object expression trong script đáng tin:

```jinja2
<script nonce="{{ csp_nonce }}">
  window.initialState = {{ bootstrap_data|tojson }};
</script>
```

Điểm bảo vệ:

- `bootstrap_data` là object/DTO, không phải pre-serialized JSON string nếu filter đã đảm nhiệm serialization.
- Filter `tojson` xử lý những HTML-sensitive characters theo chính sách của Jinja2, giúp tránh end-tag injection khi dùng đúng.
- Nó không có nghĩa dữ liệu được phép đưa vào **raw HTML attribute double quotes**; Jinja2 hướng dẫn tránh hoặc xử lý đúng thuộc tính.
- `nonce` trong ví dụ được server sinh và cấu hình CSP cho đúng request; placeholder này không tự tạo CSP an toàn.
- Dùng data-block `type="application/json"` thường giảm nhu cầu inline code assignment.
- `|safe` không phải thay thế cho `|tojson` trên untrusted data.

**Không áp `|tojson` rồi coi dữ liệu an toàn cho SQL, shell, URL scheme hoặc HTML innerHTML.**

## 31. Jinja2: đừng dùng tojson ở ngữ cảnh HTML attribute tùy tiện

Ví dụ nguy hiểm nếu hiểu sai:

```jinja2
<!-- Không đặt JSON string chứa dấu " trực tiếp vào attribute double quotes: -->
<div data-json="{{ data|tojson }}"></div>
```

JSON serializer thường tạo dấu nháy kép `"` để bao keys và string values. Nếu output được Jinja2 đánh dấu “safe” theo ngữ cảnh của filter, HTML attribute có thể bị kết thúc sai.

Các cách tốt hơn:

- Dùng `<script type="application/json">` cùng `|tojson`.
- Dùng một template engine/HTML attribute serializer chuyên dụng với **attribute escaping sau JSON serialization**.
- Nếu dùng single-quoted attribute theo hướng dẫn framework, vẫn phải xác minh cách filter xử lý apostrophe, chính sách không cho raw/mixed source và regression tests.
- Dùng resource ID trong `data-id` thay vì nhúng một object JSON lớn khi chỉ cần một ID.
- Đặt JSON trong API endpoint và dùng `fetch` nếu hydration logic cho phép.

Bản thân `autoescape` của Jinja2 có thể không chạy một lần nữa trên một value đã được filter đánh dấu safe. **Context vẫn quyết định cách output được chèn.**

## 32. Java/Jackson: ObjectMapper để xây JSON đúng cú pháp

Trong Java, Jackson hỗ trợ chuyển DTO thành JSON text:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.List;

record DocumentResponse(
    String id,
    String filename,
    List<String> tags
) {}

public final class JsonResponseDemo {
    private static final ObjectMapper MAPPER =
        new ObjectMapper();

    public static void main(String[] args)
            throws Exception {

        DocumentResponse payload = new DocumentResponse(
            "DOC-42",
            "Báo cáo \"tháng 11\".pdf",
            List.of("report", "draft")
        );

        String json = MAPPER.writeValueAsString(payload);
        DocumentResponse restored = MAPPER.readValue(
            json, DocumentResponse.class
        );

        if (!payload.filename().equals(restored.filename())) {
            throw new AssertionError("Round trip mismatch");
        }
    }
}
```

Điểm cần hiểu:

- `ObjectMapper.writeValueAsString` xử lý quotes/strings/nested values theo JSON grammar.
- `record` là DTO do code kiểm soát, không phải ORM entity có mọi trường.
- Jackson annotations/custom serializers có thể đổi field names, formats và các giá trị được xuất.
- Đừng bật default typing/polymorphic type metadata cho untrusted JSON một cách rộng rãi; nguy cơ deserialization là chuyện riêng.
- Với HTTP API, framework Spring/JAX-RS có thể tự serialize response object, không cần tự tạo `String`.
- `ObjectMapper` JSON output **không mặc định bảo đảm HTML-script-safe embedding**; API JSON và HTML inline script là hai sinks khác nhau.

## 33. Java/Jackson: HTML-safe JSON sau serialize

Một phương án khi buộc nhúng JSON trong `<script>`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public final class HtmlSafeJson {
    private static final ObjectMapper MAPPER =
        new ObjectMapper();

    public static String serializeForScriptElement(
        Object value
    ) throws Exception {
        String json = MAPPER.writeValueAsString(value);

        return json
            .replace("<", "\\u003c")
            .replace(">", "\\u003e")
            .replace("&", "\\u0026")
            .replace("\u2028", "\\u2028")
            .replace("\u2029", "\\u2029");
    }
}
```

Lưu ý rằng một số Java source processors và Unicode escape preprocessing rules có thể tạo vấn đề khi **viết literal `\uXXXX` trực tiếp trong mã nguồn** theo cách không mong muốn. Cần xác minh output qua tests và compiler thực. Thực tế một **Jackson CharacterEscapes** tùy chỉnh hoặc helper/framework HTML-safe được kiểm thử là lựa chọn thích hợp khi ứng dụng nhúng JSON thường xuyên.

Nếu dùng `writeValueAsString` trên object có getters tùy ý, custom serializers có thể chạy code hoặc lộ trường không dự kiến. Chỉ serialize DTO đã thiết kế.

**Không bật “escape non-ASCII” rồi mặc định `<` đã được escape**: ký tự `<` là ASCII và có thể vẫn xuất hiện raw.

## 34. Spring MVC: trả DTO JSON thay vì String thủ công

Ví dụ một REST controller:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;

record FileDto(
    String id,
    String filename,
    boolean downloadable
) {}

@RestController
@RequestMapping("/api/files")
class FileController {
    private final FileService files;

    FileController(FileService files) {
        this.files = files;
    }

    @GetMapping(
        value = "/{fileId}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public FileDto detail(@PathVariable String fileId) {
        FileRecord file = files.loadAuthorized(fileId);

        return new FileDto(
            file.id(),
            file.originalFilename(),
            file.downloadable()
        );
    }
}
```

Giả định `FileService`/`FileRecord` được cung cấp trong ứng dụng thực. Đây là ví dụ **serialization boundary**, không phải hệ thống authentication/authorization hoàn chỉnh.

- `@RestController`/HTTP message converters chịu trách nhiệm serialize DTO.
- `produces` đặt contract response media type.
- Chỉ trả những fields client được phép đọc.
- Không trả `String` gồm JSON ghép thủ công, trừ khi có lý do và serializer riêng.
- Không nhúng result như HTML raw text.
- Đặt response headers, authorization và error handling theo policy của deployment.

**Response DTO tách serialization policy khỏi internal entity schema**, giảm rủi ro vô tình lộ fields như role, token hoặc private metadata.

## 35. Go encoding/json: Marshal và EscapeHTML mặc định

Go `encoding/json` có behavior đáng chú ý: khi marshal strings, **mặc định escape một số ký tự có ý nghĩa với HTML** như `<`, `>` và `&`, cùng U+2028/U+2029 theo implementation documented.

Ví dụ:

```go
package main

import (
    "encoding/json"
    "fmt"
)

type FileInfo struct {
    Filename string `json:"filename"`
    Safe     bool   `json:"safe"`
}

func main() {
    data := FileInfo{
        Filename: "</script><p>Mẫu</p>",
        Safe:     true,
    }

    out, err := json.Marshal(data)
    if err != nil {
        panic(err)
    }

    fmt.Println(string(out))
    // '<' và '>' được JSON-escaped thành \u003c và \u003e.
}
```

`json.Marshal` trả `[]byte` và error; ứng dụng phải xử lý error nếu có unsupported values hay custom marshaler.

Điểm bảo mật:

- Default HTML escaping của Go giúp giảm `</script>` issue khi **JSON được nhúng đúng vào HTML script context**, nhưng không thay nội dung CSP/DOM controls.
- `json.Encoder.SetEscapeHTML(false)` tắt escaping HTML-sensitive chars. Chỉ cân nhắc khi **output là JSON body thực**, không copy raw bytes sang HTML.
- Vẫn cần `json.Marshal`/`json.Encoder` thay vì nối strings thủ công.
- Với số lớn và field visibility, dùng DTO/types thích hợp.
- Go struct tags chỉ quyết định tên field; chúng không kiểm tra quyền truy cập.

## 36. Go net/http: dùng Encoder cho JSON response

```go
package api

import (
    "encoding/json"
    "net/http"
)

type DocumentDto struct {
    ID       string `json:"id"`
    Filename string `json:"filename"`
}

func WriteDocument(w http.ResponseWriter, doc DocumentDto) {
    raw, err := json.Marshal(doc)
    if err != nil {
        http.Error(w, "Serialization failed", 500)
        return
    }

    w.Header().Set("Content-Type", "application/json; charset=utf-8")
    w.Header().Set("X-Content-Type-Options", "nosniff")
    w.WriteHeader(http.StatusOK)
    _, _ = w.Write(raw)
}
```

Phần body được marshal **trước khi ghi HTTP status/headers**, để nếu serialization lỗi còn có thể xử lý response. Với stream lớn cần cơ chế khác và kiểm soát partial writes.

Ứng dụng thực phải thêm:

- Authentication và authorization trước khi gọi `WriteDocument`.
- Type/field allowlist của `DocumentDto`.
- Error handling/observability cho write failures nếu cần.
- Response-size/pagination limits.
- Cache controls cho dữ liệu nhạy cảm.
- Không dùng nội dung JSON làm HTML template source.

Khi dùng `json.NewEncoder(w).Encode(dto)` trực tiếp cũng an toàn về JSON syntax, nhưng sau khi bắt đầu ghi response thì có thể khó đổi status nếu encoding fail giữa chừng. Chọn cách phù hợp với nhu cầu và kích thước dữ liệu.

## 37. .NET System.Text.Json: encoder mặc định

`System.Text.Json.JsonSerializer` serialize DTO thành JSON. Encoder mặc định có chính sách escape để bảo vệ nhiều ký tự HTML-sensitive khi JSON text được nhúng vào các ngữ cảnh web, nhưng chi tiết configuration cần kiểm tra theo version.

Ví dụ C#:

```csharp
using System;
using System.Text.Json;

public sealed record FileDto(
    string Id,
    string Filename,
    bool Downloadable
);

public static class Demo {
    public static void Main() {
        var dto = new FileDto(
            "DOC-42",
            "</script><p>Mẫu</p>",
            true
        );

        string json = JsonSerializer.Serialize(dto);
        FileDto? restored =
            JsonSerializer.Deserialize<FileDto>(json);

        if (restored?.Filename != dto.Filename) {
            throw new Exception("Round trip failed");
        }
    }
}
```

**Quan trọng:** `System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping` là option **giảm escaping**. Trong một số tình huống API JSON body, điều đó có thể được chấp nhận theo policy, nhưng **không dùng nó vô tư nếu JSON được đưa nguyên vào HTML/script**.

Dù encoder mặc định escape HTML-sensitive characters, vẫn nên dùng data-block/framework helper hoặc endpoint JSON riêng và kiểm thử với `</script>` trên runtime thật.

## 38. ASP.NET Core: Results.Json và JSON DTO

Ở ASP.NET Core Minimal APIs:

```csharp
app.MapGet("/api/documents/{id}", async (
    string id,
    IDocumentService service,
    ClaimsPrincipal user
) =>
{
    var doc = await service.LoadAuthorizedAsync(
        user, id
    );

    if (doc is null) {
        return Results.NotFound();
    }

    var dto = new {
        id = doc.Id,
        filename = doc.OriginalFilename,
        status = doc.Status
    };

    return Results.Json(dto);
});
```

Đoạn code là **ví dụ kiến trúc**; cần using directives, dependency registration và authentication middleware tương ứng. `ClaimsPrincipal user` phải được tạo bởi cơ chế auth đã cấu hình, không lấy từ request field.

`Results.Json` dùng serializer/HTTP response handling của framework. Những điều API vẫn phải tự thiết kế:

- Principal và resource-level authorization.
- Response DTO/field filtering.
- JSON serialization options và errors.
- CORS, CSRF policy, cookies và caching.
- Response sizes, pagination và rate limits.
- Không tự biến result JSON thành executable JS source trong HTML.

Không nhầm `JsonSerializerOptions.WriteIndented` (pretty-print) với cơ chế output encoding tăng security.

## 39. PHP json_encode với cờ HEX khi nhúng vào HTML

PHP có `json_encode` để serialize JSON. Khi output vào HTML script element, có thể dùng các cờ escape ký tự nguy hiểm cho HTML boundary:

```php
<?php
$data = [
    'filename' => '</script><p>Mẫu</p>',
    'approved' => false,
    'tags' => ['a', 'b']
];

$json = json_encode(
    $data,
    JSON_HEX_TAG |
    JSON_HEX_AMP |
    JSON_HEX_APOS |
    JSON_HEX_QUOT |
    JSON_THROW_ON_ERROR
);

echo '<script type="application/json" id="bootstrap">';
echo $json;
echo '</script>';
?>
```

Các cờ:

- `JSON_HEX_TAG` escape angle brackets (đặc biệt `<`) trong JSON text.
- `JSON_HEX_AMP` escape ampersand.
- `JSON_HEX_APOS` escape apostrophe.
- `JSON_HEX_QUOT` escape double quotes nằm trong string values theo cách tương ứng.
- `JSON_THROW_ON_ERROR` tránh xử lý im lặng các lỗi encoding.

Đừng coi việc PHP `json_encode` có thể escape forward slash ở một số options là giải pháp toàn bộ: một lập trình viên khác có thể bật `JSON_UNESCAPED_SLASHES` và tái xuất hiện literal `</script>`. **Escape `<` trực tiếp theo HTML boundary an toàn hơn cách dựa vào slash escaping.**

Với API JSON body, dùng `header('Content-Type: application/json; charset=utf-8')` và `json_encode`, không cần nhúng script element.

## 40. JSON-LD và những script data types khác

Một trang có thể dùng structured data:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Bài viết"
}
</script>
```

Dù JavaScript engine không thực thi `application/ld+json` như code, **HTML parser vẫn có script end-tag boundary**. Nếu `headline` đến từ nguồn ngoài, cần JSON serialize rồi HTML-script-safe encode, giống `type="application/json"`.

Đừng:

- Ghép JSON-LD thủ công bằng text concatenation.
- Nhúng untrusted URL vào structured data mà không kiểm tra scheme/origin policy.
- Suy rằng vì `type` không phải JavaScript nên `</script>` được browser bỏ qua.
- Đưa JSON-LD đã encode cho HTML vào API JSON rồi tự giải mã sai.
- Coi JSON-LD là công cụ kiểm soát XSS ở phần DOM/HTML khác trên trang.

Một document có thể chứa nhiều ngữ cảnh JSON khác nhau. **Cần áp đúng helper cho từng vị trí đưa dữ liệu vào**.

## 41. JSONP là JavaScript source, không phải JSON

**JSONP** là cách cũ trả dữ liệu dưới dạng một lời gọi JavaScript:

```javascript
callbackName({"id":"DOC-42"});
```

Đây **không còn là JSON response thuần** mà là JavaScript code. Nếu callback name đến từ user mà không có allowlist/grammar, app có thể xây source nguy hiểm. Ngoài ra, endpoint JSONP có thể bị tải như script cross-origin và có mô hình bảo mật khác API JSON.

Khuyến nghị:

- Không hỗ trợ JSONP nếu sản phẩm không thật sự cần.
- Dùng `application/json` với CORS chính sách chặt.
- Với endpoint legacy, giữ **callback identifier** theo grammar hẹp/allowlist do server quyết định, không nhận arbitrary source string.
- Đặt cache/cookie/session policy để không lộ dữ liệu nhạy cảm.
- Có migration plan và tests để loại bỏ JSONP nếu có thể.

**Đừng cho rằng `JSON.stringify(data)` làm cả `callback + "(" + json + ")"` an toàn** khi callback được chọn tùy ý từ bên ngoài.

## 42. JSON và XSSI / lịch sử script inclusion

Một số hệ thống cũ thêm prefix vào JSON response để giảm rủi ro **JSON hijacking/XSSI** trong các bối cảnh browser/script inclusion lịch sử.

Điểm cần phân biệt:

- Một response có prefix như `)]}',` trước JSON body **không còn là JSON chuẩn** nếu đưa trực tiếp vào `JSON.parse`; client phải có protocol stripping được định nghĩa.
- Điều đó không thay authentication, authorization, CORS/cookies và bảo vệ dữ liệu nhạy cảm.
- Modern browsers và security models đã thay đổi nhiều so với thời JSON hijacking đầu tiên; lựa chọn prefix phải theo threat model/compatibility thực.
- Không coi prefix là permission check hoặc CSRF protection.
- Không trả JSON sensitive data với CORS wildcard credentials và mong prefix cứu được.
- Không dùng JSONP cho dữ liệu cần bảo mật.

Với API mới, thường ưu tiên **JSON MIME đúng, CORS cấu hình đúng, token/cookie security, authentication/authorization** và hạn chế cache.

## 43. CORS, CSRF và JSON encoder là các lớp khác nhau

Một ứng dụng có thể serialize JSON đúng nhưng lộ dữ liệu nếu:

- Trả dữ liệu của tenant khác do BOLA/IDOR.
- CORS cho phép origin ngoài ý định đọc response có credentials.
- Cookie/session configuration thiếu SameSite/CSRF controls cho các thao tác thay đổi trạng thái.
- CDN cache dùng key không tách tenant/user.
- API cho phép truy vấn hàng loạt không quota.
- Response chứa secrets dù JSON syntax hợp lệ.

JSON encoder giúp **giữ cú pháp dữ liệu trong JSON**, không kiểm soát “ai được phép nhận dữ liệu”. CORS là **browser-enforced read-access policy giữa origins** theo cấu hình, không thay server authentication.

CSRF là vấn đề **quyền thực hiện request có tác dụng phụ** khi browser tự gửi credentials; không được giải quyết bằng JSON escaping.

**Authorization, cookies, CORS, CSRF và caching phải được thiết kế độc lập với serializer.**

## 44. MIME sniffing và nội dung được diễn giải sai

Nếu một service trả JSON nhưng thiếu `Content-Type` hoặc trả `text/html`, client/proxy/browser có thể xử lý bytes theo cách khác với dự kiến.

Đề xuất:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Trong đó `Cache-Control: private, no-store` là **chính sách minh họa cho dữ liệu nhạy cảm**, không phải bắt buộc cho mọi JSON response công khai.

Lưu ý:

- `nosniff` bảo vệ MIME consistency ở những tình huống browser hỗ trợ; không biến JSON tùy ý thành safe HTML.
- `application/json` không thay JSON schema validation ở consumer.
- Một endpoint public có thể cache có kiểm soát nếu policy cho phép.
- Content encoding như `gzip` phải có byte/decompression limits ở receiver.
- JSON response với embedded HTML-looking text vẫn an toàn nếu client không đưa nó vào HTML parser bằng API không an toàn.
- Nếu server gửi file download dạng JSON, `Content-Disposition` cần serializer/filename policy riêng.

## 45. JSON encoding không bảo đảm field-level authorization

Một ví dụ response object chứa các fields:

```javascript
const userEntity = {
  id: "U42",
  displayName: "An",
  email: "an@example.test",
  passwordHash: "internal-only",
  mfaSecret: "internal-only",
  isAdmin: false
};

// Sai: serialize toàn bộ entity dù JSON syntax đúng.
res.json(userEntity);
```

Bộ encoder sẽ serialize cả `passwordHash`/`mfaSecret` nếu fields enumerable và chưa được loại khỏi object. **Không có lỗi escaping nào**, nhưng đó là lỗi tiết lộ dữ liệu.

Dùng response DTO:

```javascript
res.json({
  id: userEntity.id,
  displayName: userEntity.displayName
});
```

Có thể thêm email nếu principal có quyền nhận. Phòng vệ ở đây là **response schema và authorization**, không phải thay đổi encoding.

Cũng cẩn trọng với custom serialization hooks (`toJSON`, getters, Jackson annotations, Go exported fields, .NET property serializers) có thể phát tán dữ liệu ngoài ý định.

## 46. Unicode, UTF-8 và escape sequences

JSON trao đổi giữa các hệ thống mở thường dùng UTF-8, và JSON grammar cho phép Unicode characters dưới dạng literal text hoặc escape `\uXXXX`.

Điểm cần kiểm tra:

- Transport, encoder và decoder dùng encoding nhất quán.
- Invalid UTF-8 được xử lý rõ, không âm thầm chuyển dữ liệu kiểm tra quyền sang một chuỗi khác.
- Surrogate pairs cần xử lý đúng khi chuyển code points ngoài BMP.
- Một số serializer có chế độ `ensure_ascii` hoặc `EscapeNonAscii`; chúng không đồng nghĩa dữ liệu an toàn cho HTML script boundary.
- Unicode normalization không tự làm dữ liệu an toàn khỏi injection; nó liên quan identity, comparisons, uniqueness và display policy.
- JavaScript string length theo UTF-16 code units khác Python `len` và giới hạn JSON Schema.
- JSON number precision có thể khác giữa engines.

Ví dụ JSON escape:

```json
{"label":"\u0110\u01a1n h\u00e0ng"}
```

Sau `JSON.parse`, client đọc được text tương ứng; việc nó **hiển thị** trong DOM an toàn vẫn phụ thuộc `textContent`/framework escaping.

## 47. Duplicate JSON keys: encoder và decoder phải thống nhất policy

Một JSON object chứa lặp tên trường:

```json
{"role":"viewer","role":"admin"}
```

Một số parsers nhận giá trị cuối, một số có policy reject hoặc có cách xử lý riêng. Nếu gateway validate giá trị đầu còn backend dùng giá trị cuối, có thể gây mismatch trong security decisions.

Về encoding:

- Khi xây một object/map/DTO bình thường, serializer không nên tự phát ra duplicate keys.
- Custom serializers hoặc raw JSON merging có thể tạo duplicates nếu không kiểm soát.
- Đừng nối hai JSON fragments với nhau rồi giả định keys “hợp nhất an toàn”.
- Ở untrusted **input** boundary, chọn chính sách reject duplicates hoặc chuẩn hóa chắc chắn và nhất quán giữa các lớp.
- Ở output boundary, kiểm thử consumer/gateway xử lý JSON structure như contract.
- Không suy từ việc `JSON.parse` thành công rằng dữ liệu đã qua schema/business validation.

**JSON encoding không chữa parser discrepancy nếu bên gửi/nhận có assumptions khác nhau về keys và số học.**

## 48. Number precision và BigInt qua API JSON

JSON có grammar number, nhưng các runtime có numeric types khác nhau.

Ví dụ một database có integer ID hoặc số tiền rất lớn vượt giới hạn chính xác của JavaScript `Number`:

```text
Server integer: 9007199254740993
JavaScript Number: không thể biểu diễn chính xác giá trị này
```

Nếu API truyền number đó cho browser, `JSON.parse` có thể làm mất precision.

Giải pháp theo contract:

- Identifier lớn truyền dạng **string**.
- Tiền dùng **số đơn vị nhỏ nhất trong safe integer range**, decimal string hoặc schema decimal thống nhất.
- Không tự chuyển BigInt sang Number chỉ để `JSON.stringify` không ném lỗi.
- Xác thực numeric range ở cả producer/consumer.
- Không dùng JSON number để lưu hash/signature canonical input nếu chưa có canonicalization và numeric semantics rõ.

**Đây là vấn đề tính toàn vẹn dữ liệu**: encoder đúng syntax vẫn có thể gây mất thông tin do mapping number type.

## 49. Date/time và custom serialization

Các runtime biểu diễn thời gian khác nhau:

- JS `Date.toJSON()` thường tạo ISO timestamp string.
- Python `json.dumps` không mặc định serialize `datetime`, cần mapping rõ.
- Java Jackson có modules/config riêng cho Java Time.
- .NET System.Text.Json có converters cho các kiểu date/time theo runtime.
- Go `time.Time` marshals theo format chuẩn của nó, có thể thay cách biểu diễn theo precision/timezone.

Một API contract nên xác định:

```json
{
  "createdAt": "2026-11-30T08:00:00Z"
}
```

Thời gian có timezone/UTC policy, format ổn định và tests giữa producer/consumer.

Không tự làm:

```javascript
res.send('{"createdAt":"' + dateObject + '"}');
```

vì `Date.toString` có format/locale khác JSON timestamp contract. Dùng typed DTO và serializer đã cấu hình.

## 50. JSON canonicalization, signatures và hash

JSON objects thường không được hiểu như một **byte representation duy nhất**: whitespace, member ordering, string escaping và numeric formatting có thể khác nhau mà vẫn mang cùng giá trị logic.

Ví dụ:

```json
{"a":1,"b":"X"}
```

và:

```json
{ "b": "\u0058", "a": 1 }
```

có thể decode thành các giá trị tương đương, nhưng bytes khác nhau.

Nếu ký số/hash message:

- Không giả định `JSON.stringify` ở hai languages cho cùng bytes.
- Dùng chuẩn canonicalization được quy định rõ (ví dụ JCS/RFC 8785 khi phù hợp và được triển khai đúng).
- Kiểm soát duplicate keys, số học, Unicode handling và encoder options.
- Ký **đúng bytes** đang được xác thực theo protocol.
- Không parse rồi serialize lại trước signature verification nếu protocol ký raw bytes mà không có canonicalization được xác định.
- Dùng signing keys/algorithms và anti-replay policy phù hợp.

**JSON serializer dùng cho API thông thường không tự là canonical signature encoder.**

## 51. JSON output size và resource exhaustion

Một response có thể hoàn toàn đúng JSON nhưng khiến server/browser tốn tài nguyên vì:

- Object graph quá lớn.
- Circular references hoặc serializers recursion.
- Arrays hàng triệu phần tử.
- Long strings hoặc many duplicated fields.
- Custom getters/toJSON hooks tốn CPU.
- JSON formatting thụt lề quá nhiều.
- Response buffering/copies và network egress.
- Logging nguyên toàn bộ JSON response.
- Client `JSON.parse` trên main thread với payload rất lớn.

Giới hạn:

1. Pagination, max page sizes, field selection allowlists.
2. DTO construction không tạo graph vô hạn/cycles.
3. Bounded serialization/output bytes khi khả thi.
4. Streaming JSON/NDJSON khi use case thật sự yêu cầu và có backpressure.
5. CPU/memory/time quotas cho worker.
6. Limits cho numbers of records/export jobs per principal.
7. Không dump full response trong log.
8. Client performance budgets.

**Security không kết thúc ở việc encoder không ném exception**. Một JSON response có thể là nguồn DoS dù không chứa injection syntax.

## 52. Streaming JSON và JSON Lines không phải một format

Trong hệ thống export lớn có thể gặp:

- Một JSON document chuẩn: `[{"id":1},{"id":2}]`.
- **NDJSON/JSON Lines:** mỗi dòng là một JSON value, phân cách bằng newline.
- JSON streaming fragments trong một protocol riêng.

Ví dụ NDJSON:

```text
{"id":1,"filename":"a.txt"}
{"id":2,"filename":"b.txt"}
```

Đây **không phải một JSON document duy nhất** để đưa nguyên vào `JSON.parse`. Client cần parser theo từng line/protocol.

Khi stream:

1. Dùng JSON encoder cho **mỗi record**.
2. Chỉ dùng newline **ngoài JSON value** làm delimiter; newline trong JSON string phải được escape.
3. Giới hạn max line bytes, max records, total bytes và duration.
4. Áp authentication/authorization trước khi phát từng record nhạy cảm.
5. Có cancellation/backpressure và bounded memory.
6. Đảm bảo error handling sau khi headers đã gửi không phát ra một JSON record giả gây hiểu nhầm.
7. Dùng MIME type được API contract quy định, ví dụ `application/x-ndjson` nếu hai bên thống nhất.
8. Không dùng HTML escaping như serializer thay cho JSON cho từng record.

**Không trộn NDJSON và JSON array formats**; serializer và parser phải có một protocol thống nhất.

## 53. Lỗi response cũng phải được JSON encode

Một API có thể serialize thành công response bình thường nhưng lại **nối chuỗi thủ công trong error handler**:

```javascript
// Không an toàn về JSON syntax và dễ phản chiếu dữ liệu:
res.send('{"error":"' + err.message + '"}');
```

Một message có quotes/newlines/control chars có thể làm JSON lỗi. Error text có thể chứa stack trace, SQL fragments, paths hoặc nội dung từ request.

Cách tốt hơn:

```javascript
function sendApiError(res, code, status) {
  const allowed = new Set([
    "INVALID_INPUT",
    "NOT_FOUND",
    "FORBIDDEN",
    "INTERNAL_ERROR"
  ]);

  const safeCode = allowed.has(code)
    ? code
    : "INTERNAL_ERROR";

  return res.status(status).json({
    error: {
      code: safeCode,
      message: "Không thể hoàn thành yêu cầu."
    }
  });
}
```

Lưu ý:

- `status` phải do server lựa chọn theo error class/contract, không từ untrusted request.
- Không echo raw exception message nếu nó có thể chứa secrets.
- Trả structured error code/message có thể quốc tế hóa ở client.
- Không log raw payload/response đầy đủ khi báo lỗi.
- Không đổi lỗi `500` thành `200` chỉ vì body có JSON hợp lệ.

## 54. Double encoding: JSON string chứa JSON text

Giả sử phía server có object:

```javascript
const data = { id: "A1", count: 2 };
```

Đúng:

```javascript
const first = JSON.stringify(data);
console.assert(JSON.parse(first).count === 2);
```

Sai thường gặp:

```javascript
const twice = JSON.stringify(JSON.stringify(data));

const decodedOnce = JSON.parse(twice);
console.assert(typeof decodedOnce === "string");
```

Sau parse một lần, consumer nhận một **string chứa JSON text**, chứ không phải object. Một số ứng dụng cố dùng `JSON.parse(JSON.parse(payload))` để chữa, làm contract khó hiểu và tăng bề mặt parsing.

Nguồn gốc:

- Server gọi `json.dumps` rồi đưa string vào `jsonify`.
- Express `res.json(JSON.stringify(object))`.
- Gửi JSON text vào một template helper `tojson` lần nữa.
- Queue producer/consumer bất đồng về message body type.
- Một wrapper tự escape quotes thêm lần nữa.

**Định nghĩa rõ mỗi bước nhận object hay serialized JSON text.** Nếu framework tự serialize object, truyền object chứ không pre-serialize.

## 55. Re-encoding dữ liệu đã nhận và validation

Một API có thể nhận JSON, sửa và trả lại:

```text
External JSON -> Parser -> DTO/schema -> Business logic
                                 |
                                 v
                              New DTO
                                 |
                                 v
                           JSON serializer
                                 |
                                 v
                           JSON response
```

Không dùng mô hình:

```text
externalRawJsonFragment
         |
         v
string concatenation with trusted JSON fragments
         |
         v
response body
```

vì raw fragment có thể tạo duplicate keys, type confusion, JSON syntax lỗi hoặc policy mismatch.

Cần:

- Parse đúng một lớp theo contract.
- Validate nested schema/allowed properties.
- Chỉ giữ fields được phép.
- Không để JSON object/filter từ user được đưa nguyên vào NoSQL query.
- Không dùng JSON string như SQL raw expression.
- Tạo response DTO/server-owned objects mới.
- Serialize cuối pipeline bằng encoder chuẩn.
- Áp HTML script/attribute encoding **chỉ khi sink thực sự là HTML**.

## 56. Tại sao JSON encoder không ngăn SQL/NoSQL injection?

Một input string:

```json
{"sort":"created_newest","filter":{"status":"open"}}
```

dù hợp lệ vẫn có thể gây lỗi nếu service lấy `sort` làm SQL syntax hoặc `filter` làm MongoDB query raw object.

JSON encoder/decoder bảo đảm JSON structure được biểu diễn và parse đúng. Chúng **không biết**:

- Tên cột SQL nào được phép dùng trong `ORDER BY`.
- Toán tử NoSQL nào được code cho phép.
- User có quyền xem records của tenant nào.
- String nào có thể trở thành shell arguments.
- Template nào được phép compile.
- Một tên file/URL có được phép nạp không.

Phòng vệ:

- Values SQL → bind parameters.
- Dynamic identifiers → allowlist server-owned fragments.
- NoSQL filters → typed DSL và server-owned operator keys.
- File paths → resource IDs/allowlists và path policy.
- Templates → source cố định, context data binding.
- HTML output → encoding đúng context.
- Prompt/tool workflows → instruction/data separation và tool authorization.

**“Đã JSON encode” không thể được dùng làm lý do bỏ qua các ranh giới interpreter khác.**

## 57. Khi nào escape dấu / (solidus) hữu ích?

JSON cho phép escaped solidus `\/` nhưng **không yêu cầu** nó. Một số serializers có lựa chọn escape slash.

Đối với end-tag `</script>`, biến `/` thành `\/` trong JSON text có thể ngăn literal `</script>` xuất hiện trong HTML source ở trường hợp tương ứng:

```text
</script>  ->  <\/script>
```

Tuy nhiên **không khuyến khích dựa vào slash escaping như chính sách duy nhất**:

- Options như `JSON_UNESCAPED_SLASHES` có thể thay output về sau.
- HTML script parser còn có những state transitions liên quan các sequences chứa `<`.
- Một số serializers không escape slash mặc định.
- Người review khó nhận ra đây là HTML boundary protection.
- Cùng JSON text có thể đi qua nhiều tools/template transformations.

**Escape `<` thành `\u003c` trong JSON text** là chính sách rõ ràng hơn cho `<script>` context vì ngăn browser gặp token bắt đầu HTML tag.

## 58. CSP và Trusted Types: defense-in-depth

Các header/policy phía browser có thể giúp giới hạn tác động XSS:

- Content Security Policy (CSP) hạn chế script sources và inline script execution theo cấu hình.
- Nonces/hashes cho scripts do server được phép chạy.
- Trusted Types (trên browsers hỗ trợ) giúp kiểm soát một số DOM injection sinks như `innerHTML`.
- `X-Content-Type-Options: nosniff` hỗ trợ MIME handling nhất quán.

Nhưng:

1. CSP **không biến `</script>` thành JSON string hợp lệ trong HTML parser**. Nó có thể chặn một số script execution, nhưng cấu trúc DOM vẫn bị thay đổi.
2. Trusted Types không tự xử lý server-side HTML string concatenation.
3. JSON output encoding không tự bảo vệ khỏi `innerHTML` khi code cố parse HTML.
4. CSP cần kiểm tra chính sách thực (nonce, unsafe-inline, strict-dynamic...) thay vì chỉ nhìn thấy header tồn tại.
5. Một extension/browser không hỗ trợ tất cả features; backend vẫn phải escape đúng.

**Defense-in-depth không thay encode đúng parser context.**

## 59. Kiểm thử round-trip với quote, control characters và Unicode

Ví dụ Node.js:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("JSON.stringify round trips unusual text", () => {
  const values = [
    'quote " and apostrophe \'',
    "backslash \\ path",
    "line1\nline2",
    "carriage\rreturn",
    "tab\tinside",
    "null\u0000char",
    "Tiếng Việt có dấu",
    "\u2028separator\u2029",
    "</script><p>Mẫu</p>"
  ];

  for (const value of values) {
    const encoded = JSON.stringify({ value });
    assert.deepEqual(JSON.parse(encoded), { value });
  }
});
```

Test chứng minh **giá trị JSON đúng round-trip**. Nó **chưa chứng minh HTML embedding an toàn**, vì `JSON.stringify` có thể giữ literal `</script>`.

Dùng một test riêng cho HTML-safe serializer như phần tiếp theo.

## 60. Kiểm thử JSON nhúng script: không có literal end tag

Với `jsonForScriptElement` từ phần 25:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("HTML-safe JSON script text preserves data", () => {
  const payload = {
    filename: "</script><p>Mẫu</p>",
    message: "A & B < C",
    separator: "\u2028\u2029"
  };

  const encoded = jsonForScriptElement(payload);

  assert.equal(encoded.includes("</script>"), false);
  assert.equal(encoded.includes("<"), false);

  assert.deepEqual(JSON.parse(encoded), payload);
});
```

Những assertions quan trọng:

1. **Không còn literal `<`** trong text đưa vào script raw-text element.
2. JSON decoder vẫn khôi phục giá trị gốc.
3. Encode không làm đổi input value.
4. Negative case có nội dung trông như HTML/script boundary vẫn chỉ là dữ liệu.

Đối với một SSR app thật, cần integration test parse **HTML response** và kiểm tra DOM tree để chứng minh script element không bị kết thúc sớm, không xuất hiện nodes ngoài dự kiến. Unit test encoder là cần, nhưng không thay kiểm thử full template/HTML output.

## 61. Kiểm thử HTML attribute chứa JSON

Với quy trình Python `json.dumps` + `html.escape(quote=True)`:

```python
import json
from html import escape, unescape

payload = {
    "name": "An's \"report\"",
    "markup": "<div>&</div>"
}

serialized = json.dumps(payload, ensure_ascii=False)
attribute_value = escape(serialized, quote=True)

# Simulate HTML attribute entity-decoding.
recovered_json = unescape(attribute_value)
assert json.loads(recovered_json) == payload

assert "&quot;" in attribute_value
assert "&lt;" in attribute_value
assert "&#x27;" in attribute_value
```

Thực tế integration test nên dùng **HTML parser/browser DOM** để kiểm tra attribute value, vì raw HTML source representation khác DOM attribute value.

Cần xác minh:

- Attribute được bao bằng quote.
- JSON được serialize **trước** attribute escaping.
- Dấu quote/apostrophe/control chars không làm sinh attribute mới.
- Browser `getAttribute("data-config")` trả JSON text có thể `JSON.parse`.
- Không dùng kết quả này vào inline handler/CSS/URL một cách tùy tiện.

## 62. Kiểm thử HTTP response: MIME và dữ liệu đúng kiểu

Một integration test nên gửi request qua handler/framework thật và xác nhận:

1. `Content-Type` là `application/json` (có hoặc không charset tùy framework).
2. `X-Content-Type-Options: nosniff` nếu policy yêu cầu.
3. Response parse bằng JSON parser chuẩn.
4. Các nested types được giữ đúng: number, boolean, array, null, string.
5. Không có keys nội bộ như `passwordHash`/`mfaSecret`.
6. User ngoài tenant không thể nhận resource.
7. Error response cũng có JSON syntax đúng, HTTP status thích hợp.
8. Không bật JSONP callback ngoài ý định.
9. Caching không làm lộ response của người dùng khác.
10. Bounded serialization và pagination hoạt động.
11. Có test cho non-finite/BigInt/circular object theo serializer.
12. Unicode và trường tên file có dấu quote/backslash/newline không phá response.

Ví dụ Flask test client:

```python
def test_document_api_returns_json(client, authorized_session):
    response = client.get(
        "/api/documents/DOC-42"
    )

    assert response.status_code == 200
    assert response.mimetype == "application/json"

    body = response.get_json()
    assert isinstance(body["filename"], str)
    assert "passwordHash" not in body
```

Đây là test **minh họa**: `client` và `authorized_session` phải là fixtures đã định nghĩa; test app authorization bằng fixture/mock thật, không tự giả định session hợp lệ.

## 63. Kiểm thử JSON parser khác nhau và duplicate keys

Một JSON fragment với duplicate keys:

```json
{"role":"user","role":"admin"}
```

Không nên được tạo bằng manual output assembly. Với input từ ngoài, kiểm tra:

- Gateway và backend có thống nhất reject/last-wins hay cách khác không?
- Schema validator chạy trước hay sau khi keys bị gộp?
- Đã có raw JSON duplicate-key policy chưa?
- Trường nhạy cảm có thể bị parser discrepancy làm bypass logic không?
- Output encoder có custom serializer tạo duplicate fields không?

Ví dụ Python hỗ trợ phát hiện duplicate keys khi **decode**, không phải encode:

```python
import json

def reject_duplicate_pairs(pairs):
    obj = {}

    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key")
        obj[key] = value

    return obj

data = json.loads(
    '{"role":"user"}',
    object_pairs_hook=reject_duplicate_pairs
)
```

**Không dùng JSON encoder để sửa vấn đề decode policy.** Producer phải xuất DTO cấu trúc rõ, consumer phải xác nhận schema/duplicate keys/permissions.

## 64. Case study: trang xem trước tên file gây phá script block

### 64.1. Bối cảnh

Một web app có trang xem trước file và cần truyền metadata từ server đến client khi render HTML.

Server tạo object:

```json
{
  "documentId": "DOC-42",
  "filename": "report.pdf",
  "downloadable": true
}
```

Developer dùng `JSON.stringify`/`json.dumps` rồi nối vào:

```html
<script>
window.initialData = /* JSON text */;
</script>
```

Tên file được lấy từ upload metadata, tức **nguồn ít tin cậy**.

### 64.2. Vấn đề

Khi filename chứa `</script>` và HTML-looking text, JSON encoder vẫn xuất ra JSON đúng grammar, nhưng **HTML parser có thể kết thúc script element sớm**. Ranh giới “data trong JSON string” không được HTML parser tôn trọng.

Những cách vá sai:

- Chỉ escape dấu nháy kép hoặc backslash lần nữa.
- Tự thay HTML `&quot;` vào JSON text trong script raw-text.
- Chặn chuỗi `</script>` bằng một regex blacklist tùy ý nhưng không kiểm tra HTML parser behavior.
- Chỉ bật CSP và bỏ qua HTML escaping.
- Chuyển sang `<script type="application/json">` nhưng vẫn nhúng literal `</script>`.

### 64.3. Thiết kế mới

Phương án A: **Dùng API JSON riêng** và `fetch().json()`; client đưa filename vào `textContent`.

Phương án B: **Dùng HTML-safe serializer** như Jinja `tojson` hoặc `jsonForScriptElement`:

```jinja2
<script id="bootstrap-data" type="application/json">
  {{ bootstrap|tojson }}
</script>
```

Client:

```javascript
const node = document.getElementById("bootstrap-data");
const state = JSON.parse(node.textContent);

document.getElementById("filename").textContent =
  state.filename;
```

Yêu cầu thêm:

- `bootstrap` là typed response DTO, không có secrets.
- File/resource được authorize trước render.
- JSON trong HTML script đã escape `<` đúng semantics.
- Không dùng `innerHTML` để hiển thị filename.
- Test deployment CSP và caching policy.
- Không coi escape JSON là quyền đưa arbitrary HTML/script vào trang.

### 64.4. Test hồi quy

| Test | Kỳ vọng |
|---|---|
| Tên file thông thường | Hiển thị đúng |
| Tên file có `"`, `'`, `\` | JSON round-trip đúng |
| Tên file có CR/LF/tab | Vẫn là JSON string hợp lệ |
| Tên file chứa `</script>` | HTML source không có literal trong vùng JSON |
| Tên file chứa `<p>`, `&` | Hiển thị text, không tạo HTML nodes |
| Unicode tiếng Việt và emoji | Không lỗi encoding |
| U+2028/U+2029 | Pass theo target runtime/toolchain |
| Document không thuộc tenant | Không render/không trả metadata |
| DTO có trường secret | Không serialize trường secret |
| JSON lỗi/circular/BigInt | Error có kiểm soát, không partial leak |
| HTML CSP bật | Scripts/data blocks đúng policy |
| API có `application/json` | Browser fetch/JSON.parse đúng |
| Dữ liệu bị double encoded | Test phát hiện contract mismatch |

### 64.5. Kết luận case study

Lỗi xuất hiện không phải vì `JSON.stringify` “escape chưa đủ cho JSON”, mà vì **JSON text bị đưa vào HTML** nơi parser đầu tiên có grammar khác.

**Chọn JSON encoder chuẩn cho JSON, rồi chọn encoder/serializer đúng với context tiếp theo** là cách ngăn dữ liệu vượt ranh giới cú pháp.

## 65. Những hiểu nhầm thường gặp

### “JSON.stringify tự chống XSS ở mọi nơi”

Sai. Nó bảo vệ JSON grammar, không tự bảo vệ HTML script end-tags hoặc `innerHTML`.

### “Đưa vào <script type=application/json> thì không cần escape”

Sai. HTML parser vẫn nhận diện end-tag `</script>`.

### “Escaping dấu nháy là đủ để giữ JSON hợp lệ”

Sai. Backslash, control characters, cấu trúc nested, Unicode và number types cũng cần serializer chuẩn.

### “Tất cả JSON strings đều có thể đặt nguyên vào HTML attribute”

Sai. JSON thường có quotes và apostrophes; attribute grammar cần escaping bổ sung.

### “HTML.escape(jsonText) phù hợp với mọi chỗ nhúng JSON”

Sai. Trong script raw-text element, HTML entity decoding không giống HTML text/attribute.

### “JSON encode đầu vào trước khi đưa vào SQL thì an toàn”

Sai. SQL cần parameter binding; JSON encoding không làm string thành SQL literal/identifier an toàn.

### “Nếu JSON.parse thành công thì dữ liệu đã được xác thực quyền”

Sai. Parser chỉ xác minh syntax, không biết actor/resource/tenant.

### “Go json.Marshal và JavaScript JSON.stringify cho cùng escaping”

Không mặc định. Go escape HTML-sensitive chars theo policy mặc định, còn JavaScript stringify có thể giữ `<`.

### “Nhúng JSON-LD không có vấn đề end-tag vì type không phải JavaScript”

Sai. HTML parser vẫn xử lý script element boundary.

### “JSONP là JSON”

Sai. JSONP là JavaScript source bao một JSON-like value trong function call.

### “Double stringify giúp escape tốt hơn”

Sai. Nó đổi type/contract thành JSON string chứa JSON text, gây lỗi ở decoder.

### “Encoder sẽ tự bỏ passwordHash nếu không nên gửi”

Sai. Serializer không biết quyền; phải dựng response DTO đúng fields.

### “JSON pretty printing tạo thêm bảo mật”

Sai. Whitespace không thay trust boundary.

### “MIME nosniff thay việc encode đúng HTML”

Sai. MIME handling và context-aware output encoding là các lớp khác nhau.

### “Dùng JSON encoder là có thể bỏ input validation”

Sai. JSON encoder không giới hạn nested object, role fields hoặc business policy.

## 66. Quy trình review codebase

Khi review JSON API và SSR hydration:

1. **Tìm JSON producers:** `JSON.stringify`, `json.dumps`, `jsonify`, `res.json`, `ObjectMapper`, `json.Marshal`, `JsonSerializer`, `json_encode`.
2. **Tìm raw concatenation:** `'{"field":"' + value`, template literal tạo JSON hoặc manual string builder.
3. **Tìm HTML sinks:** `<script>`, `application/json` data blocks, JSON-LD, HTML attributes, inline handlers.
4. **Tìm JavaScript DOM sinks:** `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `eval`, `Function`.
5. **Xác định parser đầu tiên:** HTTP JSON parser, HTML parser, JS parser, URL parser hay template engine?
6. **Xác định output contract:** API JSON, HTML, NDJSON, JSONP legacy, download.
7. **Xác định encoder tương ứng:** JSON serialization + additional context escapes nếu HTML.
8. **Kiểm tra JSON trong script:** `<` có được escape thành `\u003c` hoặc helper HTML-safe tương đương không?
9. **Kiểm tra JSON trong attributes:** có quote, HTML attribute escaping, test apostrophe/quotes không?
10. **Kiểm tra JSONP:** có còn arbitrary callback source không?
11. **Kiểm tra JS types:** undefined, BigInt, non-finite numbers, dates, getters, cycles, custom `toJSON`.
12. **Kiểm tra Unicode/numeric precision:** UTF-8, surrogate pairs, U+2028/U+2029, large IDs.
13. **Kiểm tra response DTO:** có vô tình lộ secrets/internal fields không?
14. **Kiểm tra authorization:** user/tenant/resource scope trước serialize.
15. **Kiểm tra parser/schema ở consumer:** duplicate keys, nested objects, length/depth, field limits.
16. **Kiểm tra headers:** MIME, nosniff, CORS, caching, credentials và CSRF policies.
17. **Kiểm tra error path:** lỗi có được JSON encode đúng và redact secrets không?
18. **Kiểm tra serialization budgets:** payload bytes, pagination, streaming và memory.
19. **Kiểm tra framework helpers:** Jinja `tojson`, Go EscapeHTML, .NET encoder options theo version thực.
20. **Viết regression tests:** JSON round-trip + HTML DOM/context + unauthorized data paths.

**Không tìm một tên hàm “escape” rồi kết luận an toàn**. Điều quyết định là **dữ liệu đi tới sink nào và parser tiếp theo là gì**.

## 67. Checklist triển khai JSON encoder

- [ ] Dùng JSON serializer chuẩn, không nối quotes/braces bằng tay.
- [ ] Data được đưa vào serializer là response DTO có field allowlist.
- [ ] Không serialize secrets, session tokens hoặc private internal fields ngoài quyền.
- [ ] Input JSON đã qua body/parser/schema limits và authorization cần thiết.
- [ ] JSON API có MIME `application/json` và UTF-8 policy.
- [ ] `nosniff`/CORS/CSRF/caching được cấu hình phù hợp.
- [ ] Client dùng `response.json()`/`JSON.parse`, không `eval`.
- [ ] Client đưa text từ JSON vào `textContent`/safe framework binding.
- [ ] Không gán raw JSON string fields vào `innerHTML` ngoài policy sanitization.
- [ ] JSON nhúng trong `<script>` đã được HTML-script-safe encoded.
- [ ] Chuỗi `</script>` không còn literal trong serialized script data.
- [ ] Với Jinja2, `tojson` dùng đúng context, không đặt bừa vào double-quoted HTML attribute.
- [ ] JSON trong `data-*` attribute có HTML attribute escaping **sau JSON serialization**.
- [ ] Không dùng HTML entity escaping làm thay thế JSON escaping.
- [ ] Không pre-escape data rồi `JSON.stringify` khiến double encoding.
- [ ] Không double stringify khi framework đã tự serialize object.
- [ ] Không tạo JSONP endpoint mới nếu không có yêu cầu/đánh giá bảo mật.
- [ ] PHP script embedding dùng HEX flags hoặc helper tương đương.
- [ ] Với Go, nhận biết default EscapeHTML và nguy cơ tắt nó khi nhúng HTML.
- [ ] Với .NET, tránh dùng UnsafeRelaxedJsonEscaping cho HTML embedding ngoài policy.
- [ ] Với Java/Jackson, biết JSON output mặc định không tương đương HTML-safe script serializer.
- [ ] Với Python, biết `ensure_ascii=True` không tự escape `<`.
- [ ] Unicode U+2028/U+2029 được xem xét khi nhúng JS source/toolchains cũ.
- [ ] Cần giữ large integer/decimal precision theo API contract.
- [ ] Non-finite numbers/BigInt/cycles/undefined có error/mapping policy rõ.
- [ ] Date/time có timezone và serialization contract rõ.
- [ ] Duplicate JSON keys có policy thống nhất ở parser/consumer.
- [ ] JSON canonicalization/signatures dùng chuẩn riêng, không chỉ gọi encoder tùy ý.
- [ ] JSON-LD/data blocks được kiểm thử HTML parser boundaries.
- [ ] API error response cũng dùng structured JSON serializer.
- [ ] Serialization error không gây partial output hoặc lộ stack/raw input.
- [ ] Response size/pagination/streaming limits được áp theo nghiệp vụ.
- [ ] Có unit tests round-trip quote/backslash/CR/LF/control chars/Unicode.
- [ ] Có tests HTML-safe output giữ data và không chứa literal script end-tag.
- [ ] Có DOM integration test cho SSR/data-block/HTML attribute.
- [ ] Có tests unauthorized users/tenants không nhận dữ liệu.
- [ ] Có tests JSON parsing và MIME headers trên framework production.
- [ ] Có regression tests khi đổi runtime, template engine hoặc JSON serializer settings.

## 68. Liên hệ với các nhóm injection khác

JSON encoder là một kỹ thuật **output encoding theo grammar JSON**, nằm trong defense-in-depth của module Injection Prevention:

| Nhóm | Interpreter/sink | Phòng vệ trực tiếp |
|---|---|---|
| **JSON structure injection** | JSON parser | Standard JSON serializer; không raw concatenation |
| **XSS/HTML injection** | Browser HTML/DOM parser | Contextual HTML/attribute/script escaping, safe DOM APIs |
| **SSTI/template injection** | Template source interpreter | Template source tin cậy, truyền context data |
| **SQL injection** | SQL parser | Parameterized queries, identifier allowlist |
| **NoSQL injection** | Query operator grammar | Typed DSL, server-owned operators |
| **OS command injection** | Shell parser | Fixed executable và argv, không ghép shell |
| **Argument injection** | CLI argument parser | Operand/flag grammar, `--` khi phù hợp |
| **LDAP/XPath injection** | LDAP/XML query parsers | Variable binding/escaping theo grammar |
| **CSS/URL injection** | CSS/URL parsers | CSS style policy, URL scheme/origin allowlist |
| **Headers/CRLF injection** | HTTP/email headers | Structured header serializers, control validation |
| **CSV formula injection** | Spreadsheet formula interpreter | Formula-safe CSV export policy |
| **Regex ReDoS** | Regex engine | Bounded regex/inputs, simple grammar |
| **Deserialization DoS** | JSON/YAML/XML parsers | Bytes/depth/nodes/time/resource budgets |
| **Prompt injection** | LLM/tool workflow | Untrusted data separation và tool authorization |
| **BOLA/mass assignment** | Business persistence | Response/request DTO allowlist, per-resource permissions |

Một giá trị bắt nguồn từ JSON có thể đi qua **nhiều parsers theo thứ tự**:

```text
JSON API -> JSON parser -> template -> HTML parser -> DOM
```

Tại mỗi bước, phải đảm bảo nó vẫn là **dữ liệu** trong grammar tương ứng. JSON encoding ở bước đầu không tạo “tấm vé miễn trừ injection” cho các bước sau.

## 69. Tổng kết

**JSON encoder** là công cụ chuyển giá trị dữ liệu thành JSON text đúng grammar. Nó xử lý quotes, backslashes, control characters, Unicode và cấu trúc nested, thay vì để lập trình viên tự nối strings tạo JSON.

Năm nguyên tắc quan trọng:

1. **Serialize JSON bằng thư viện chuẩn.** Dùng `JSON.stringify`, `json.dumps`, `res.json`, `jsonify`, Jackson, `encoding/json`, `System.Text.Json` hoặc `json_encode` theo môi trường.
2. **Phân biệt JSON API với JSON trong HTML.** Body `application/json` đi trực tiếp đến JSON parser; JSON trong `<script>` đi qua HTML tokenizer trước. Escape `<` thành `\u003c` hoặc dùng helper HTML-safe đúng context.
3. **Không dùng một encoder cho mọi sink.** HTML text, attribute, JavaScript, URL, CSS, SQL, shell và HTTP headers có grammar riêng.
4. **Giữ dữ liệu đúng type và đúng quyền.** JSON serializer không bảo đảm authorization, schema validation, field allowlist, numeric precision hoặc resource limits.
5. **Kiểm thử cả cú pháp và ranh giới parser.** JSON round-trip phải đúng; SSR HTML không được bị `</script>` kết thúc sớm; DOM không được parse data thành markup; API không làm lộ fields khác tenant.

Một implementation tốt theo chuỗi: **validate schema và quyền → dựng response DTO → serialize JSON → encode theo sink tiếp theo (nếu có) → đưa dữ liệu vào safe parser/DOM API → regression tests**.

Mục tiêu là giữ **dữ liệu không tin cậy ở vai trò giá trị**, không để một chuỗi tên file, lời nhắn hay object field bất ngờ trở thành cú pháp JSON, HTML hoặc JavaScript. **JSON encoder làm tốt công việc của nó khi được đặt đúng ngữ cảnh; an toàn toàn hệ thống đến từ việc tôn trọng mọi ranh giới parser đi tiếp sau đó.**


