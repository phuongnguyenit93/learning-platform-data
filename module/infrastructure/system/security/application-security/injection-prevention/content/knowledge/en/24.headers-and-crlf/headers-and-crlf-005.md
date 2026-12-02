# Header encoding: mã hóa và kiểm soát dữ liệu trong HTTP headers

> **Chương:** Header và CRLF  
> **Bài học:** Header encoding  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **HTTP header encoding** theo đúng **ngữ nghĩa từng field**, khác với HTML escaping, URL percent encoding và email/MIME header encoding.
2. Phân biệt **header name**, **header value**, **field-specific grammar**, **message framing** và **CRLF**; xác định đường đi source → header sink → HTTP client/proxy/browser.
3. Hiểu vì sao đưa `\r`/`\n` từ nguồn ngoài vào field value có thể tạo **header injection/HTTP response splitting** trên những hệ thống hoặc lớp trung gian xử lý sai.
4. Thiết kế các phòng vệ **reject control characters**, **allowlist/typed values**, **dùng API của framework** và **serialize theo field** thay vì dựa vào một hàm "escape mọi header".
5. Xử lý an toàn những trường hợp đặc biệt: `Content-Disposition` với tên file Unicode, `Location`, `Set-Cookie`, `Content-Type`, `Link`, `Cache-Control`, `CSP` và `CORS`.
6. Nhận biết khác biệt giữa **HTTP/1.x** và **HTTP/2/3**, các lớp proxy/gateway, log forging, email header injection và response splitting.
7. Viết unit, integration, HTTP wire/proxy và browser tests, kể cả ca negative test với CR, LF, CRLF, phần trăm mã hóa, Unicode, thông số trùng và header size limits.

## 1. Header encoding là gì?

Trong HTTP, **header fields** chứa metadata điều khiển cách client, server, proxy và browser xử lý một request/response. Một field có **tên** và **giá trị**; chẳng hạn:

```http
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store
Location: /dashboard
Content-Disposition: attachment; filename="report.txt"
```

**Header encoding** trong phát triển ứng dụng không có nghĩa "đưa mọi string qua HTML escape". Nó là việc bảo đảm **dữ liệu được chuyển thành biểu diễn hợp lệ và an toàn cho đúng HTTP field**, không thể thay đổi framing hoặc ngữ nghĩa ngoài hợp đồng.

Ví dụ khác nhau:

- `Content-Type` nên được tạo từ **MIME type đã duyệt** và các parameters hợp lệ.
- `Location` là **URI reference** với chính sách đích, không phải text tự do.
- `Content-Disposition` cần xử lý **quoted parameters** và tên file Unicode; có cú pháp `filename*` tương ứng chuẩn liên quan.
- `Set-Cookie` có grammar cookie riêng, thuộc tính bảo mật và cách phát nhiều field khác với header thông thường.
- `Cache-Control`/`CSP` có **directives**; ký tự như dấu chấm phẩy/phẩy có thể điều khiển cấu trúc mà không cần CRLF.

Mục tiêu là **tách dữ liệu không tin cậy khỏi cú pháp và quyền điều khiển của HTTP**, tương tự prepared statement trong SQL hoặc context-aware output encoding trong HTML, nhưng áp dụng theo parser HTTP và từng field.

## 2. Vì sao CRLF quan trọng với HTTP headers?

Trong biểu diễn **HTTP/1.x** truyền thống, dòng header thường có dạng:

```text
Field-Name: field-value\r\n
```

Một chuỗi **CRLF** gồm:

- **CR** (carriage return): `\r`, byte `0x0D`.
- **LF** (line feed): `\n`, byte `0x0A`.

Các dòng header kết thúc bằng CRLF; một dòng trống phân tách header section khỏi message body. Sơ đồ:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Cache-Control: no-store\r\n
\r\n
Nội dung body
```

Nếu một hệ thống cho dữ liệu chưa tin cậy **thoát khỏi giới hạn field value** rồi được dùng như delimiter dòng, HTTP client/proxy có thể nhìn thấy **cấu trúc message khác với ý định của ứng dụng**.

**Không phải cứ có hai ký tự dấu gạch chéo ngược `\` và `r` là có CRLF.** Trong code, chuỗi `"\\r\\n"` chứa các ký tự hiển thị, còn chuỗi `"\r\n"` thường biểu diễn hai ký tự điều khiển. Test phải phân biệt **giá trị runtime** với cách nó được viết trong source.

## 3. Cơ chế lỗi: từ dữ liệu tới header field

```text
HTTP request / database / proxy header
                 |
                 v
        Ứng dụng nhận string
                 |
                 | format/concat/decode
                 v
   setHeader("X-Notice", rawUserValue)
                 |
                 v
        HTTP library / gateway
                 |
    +------------+--------------+
    |                           |
    v                           v
Reject/serialize          Serializer không đúng
theo field grammar        hoặc lớp trung gian lỗi
    |                           |
    v                           v
Header được giữ           CR/LF có thể trở thành
đúng ranh giới            delimiter ngoài ý định
    |                           |
    +-------------+-------------+
                  |
                  v
     Browser / proxy / cache / HTTP client
```

Một rủi ro phát sinh khi:

1. **Source**: giá trị có thể bị caller hoặc nguồn ít tin cậy thay đổi.
2. **Transformation**: ứng dụng decode URL, chuẩn hóa chuỗi, ghép text hoặc chuyển mã.
3. **Sink**: giá trị được gửi vào API tạo HTTP field, tự xây response bytes hoặc đi qua proxy.
4. **Interpreter**: HTTP parser/client/proxy diễn giải các ký tự theo **framing và grammar**.
5. **Hậu quả**: field bị sửa, thêm field ngoài ý định, response body bị sai ranh giới hoặc cache/browser xử lý khác.

Nhiều HTTP libraries hiện đại **từ chối CR/LF trong header value**. Đây là một lớp bảo vệ quan trọng, nhưng không cho phép ứng dụng **bỏ qua semantic validation** hoặc giả định mọi proxy/framework phiên bản đều có cùng hành vi.

## 4. Header injection, response splitting và request smuggling khác nhau

| Thuật ngữ | Trọng tâm | Quan hệ với encoding |
|---|---|---|
| **Header injection** | Dữ liệu có thể thay đổi một hoặc nhiều HTTP fields ngoài ý định | Ngăn data trở thành field syntax |
| **HTTP response splitting** | Dữ liệu can thiệp ranh giới header/body hoặc tạo phần response mới trong stack lỗi | CRLF/framing là yếu tố then chốt ở H1 |
| **HTTP request smuggling** | Những parser/proxy hiểu **message boundaries** khác nhau, thường do framing ambiguity | Không đồng nhất với header value injection |
| **Log injection/forging** | Dữ liệu chứa xuống dòng/tokens làm sai cấu trúc bản ghi log | Cùng nguồn ký tự điều khiển, sink là logger |
| **Open redirect** | Caller có thể chọn destination ngoài policy qua `Location` hoặc navigation API | Có thể xảy ra **không cần CRLF** |
| **Cookie injection** | Dữ liệu ảnh hưởng `Set-Cookie` theo grammar hoặc chèn field | Cookie API + kiểm soát cấu trúc |

**Header injection không luôn đồng nghĩa response splitting.** Một giá trị hợp lệ ở cấp HTTP framing vẫn có thể **thay đổi ngữ nghĩa** của một field khi ứng dụng ghép nó sai grammar.

**Request smuggling** có threat model khác: hai bên trong chuỗi xử lý request bất đồng về framing. Việc reject CR/LF trong user-generated fields là tốt nhưng **không tự chứng minh** toàn hệ thống an toàn trước request smuggling.

## 5. Minh họa CRLF với marker vô hại

Giả sử một hệ thống cũ tự dựng response bằng string:

```javascript
// Anti-pattern minh họa: KHÔNG tự tạo HTTP response bytes như vậy.
const headerLine = "X-Search-Term: " + searchTerm + "\r\n";
```

Nếu `searchTerm` chứa **CRLF thực**, đoạn text tổng hợp có thể mang hình dạng:

```text
X-Search-Term: demo\r\n
X-Demo-Marker: unexpected\r\n
```

Ở đây, `X-Demo-Marker` chỉ là **tên marker dùng để hiểu cơ chế**, không phải chỉ dẫn thay cookie, truy cập file hoặc gây tác động thật.

Đặc điểm quan trọng:

- Rủi ro phát sinh khi **serializer ở sink cho phép** ký tự điều khiển vượt khỏi field value.
- Một runtime/framework được duy trì có thể **throw/reject** trước khi response được gửi.
- Nếu chương trình tự gọi API socket hoặc có gateway/proxy normalize sai, hành vi có thể khác.
- Một thông báo lỗi "invalid character in header" là bằng chứng **một lớp chặn hoạt động ở đường đó**, không chứng minh các header sink khác đều an toàn.
- Không gửi chuỗi thử nghiệm tới website không được phép; unit test trên pure function hoặc local fixture là đủ để kiểm tra phần lớn quy tắc.

**Bài học không phải tìm cách chèn thêm field.** Đó là phải bảo đảm caller chỉ được cung cấp **giá trị hợp lệ đã được giới hạn**, còn HTTP framing thuộc về thư viện/protocol stack đáng tin.

## 6. Header name và field value có các quy tắc khác nhau

Một header field gồm **field name** và **field value**. Chúng không cùng syntax:

| Thành phần | Ví dụ | Hướng kiểm soát |
|---|---|---|
| Field name | `X-Request-Id` | Server chọn **tên hằng hoặc allowlist**, không nhận arbitrary name |
| Field value dạng token | `private`, `no-store` | Validate enum/token theo field |
| Field value dạng quoted parameter | `filename="report.txt"` | Serializer hiểu quote/escape theo field grammar |
| Field value dạng URI | `/dashboard` | URL parser + origin/route policy |
| Structured list/dictionary | Một số HTTP structured fields | Builder/serializer theo chuẩn liên quan |
| Multiple field instances | `Set-Cookie` nhiều lần | Dùng framework API chuyên biệt, không ghép dòng |

Tên HTTP field phải tuân **token grammar** trong tiêu chuẩn HTTP; trên thực tế dùng tên **ASCII chuẩn và cố định** là đơn giản nhất. Không cho request gửi tên field để tự tạo `Set-Cookie`, `Location` hay `Content-Security-Policy`.

Đối với value, một số field cho phép text rộng hơn, một số yêu cầu token, numeric, URI, quoted-string hoặc structured syntax. **Không có bộ "các ký tự được phép" duy nhất chính xác cho mọi field**.

## 7. Reject CR/LF là bước cần thiết, không phải toàn bộ giải pháp

Khi ứng dụng thật sự cần một field chứa text ngắn do caller cung cấp, nên kiểm tra:

- Giá trị đúng **kiểu**.
- Độ dài/số byte phù hợp.
- Không chứa CR (`\r`), LF (`\n`), NUL (`\0`) hoặc control characters ngoài policy.
- Giá trị có đúng **ngữ nghĩa field**: token, enum, số, URL, filename, quoted parameter...
- Không chứa separator có quyền tạo grammar ngoài ý định, nếu field đó không cho chúng.
- Không có khác biệt normalize/encode trước và sau validation.

Có thể tạo một helper **chỉ dành cho custom ASCII token**:

```javascript
function safeAsciiHeaderToken(value) {
  if (typeof value !== "string" ||
      value.length < 1 || value.length > 64 ||
      /[^A-Za-z0-9_-]/.test(value)) {
    throw new Error("Invalid header token");
  }
  return value;
}
```

Helper này thích hợp cho một field ứng dụng có contract như `X-View-Mode: compact`. Nó **không** phải encoder cho tên file Unicode, URL, CSP hoặc cookie, và không nên được nới thành "allow mọi byte không có CRLF".

**Ưu tiên validate theo contract** thay vì "sanitize" các control chars bằng replace rồi chấp nhận chuỗi đã thay đổi: chuỗi kết quả có thể khác ý định người dùng và tạo lỗi nghiệp vụ.

## 8. CR, LF đơn lẻ và các control characters khác

Không chỉ thử `"\r\n"`. Một số hệ thống có thể xử lý không nhất quán:

- CR đơn lẻ `\r`.
- LF đơn lẻ `\n`.
- CRLF `\r\n`.
- Các tổ hợp lặp hoặc bị tách qua nhiều bước.
- NUL `\x00`.
- TAB `\t` và các C0 control khác.
- DEL `\x7F`.
- Các escape sequences percent encoded trong request.
- Control characters phát sinh sau **URL decoding** hoặc một phép chuyển mã.

HTTP field-value grammar ở một số ngữ cảnh cho phép **HTAB (horizontal tab)**, nhưng **một ứng dụng không cần tab vẫn có thể và nên từ chối** nó theo contract hẹp.

Các ký tự Unicode như line separator `U+2028` hoặc paragraph separator `U+2029` không phải **CR/LF wire bytes** của HTTP/1.x. Chúng có thể ảnh hưởng các **sinks khác** như JavaScript/logging sau khi chuyển đổi; không nên gọi mọi Unicode newline là "HTTP CRLF". Kiểm thử cần bám vào serializer/parser thực tế.

## 9. HTTP/2 và HTTP/3 không dùng dòng CRLF như HTTP/1.x

Ở **HTTP/2**, header fields được truyền trong các cấu trúc frame đã mã hóa (HPACK); **HTTP/3** dùng cơ chế tương ứng trên QUIC (QPACK). Header names/values được biểu diễn dưới dạng trường, không phải chuỗi dòng `Name: value\r\n` trên đường truyền như HTTP/1.x.

Điều đó **không làm header injection biến mất**:

1. Ứng dụng vẫn tạo **header values** với grammar riêng.
2. HTTP/2/3 có yêu cầu về **field validity**; các ký tự điều khiển sai không trở thành hợp lệ chỉ vì thay framing.
3. Reverse proxy/gateway có thể **chuyển đổi H2/H3 ↔ H1**, làm xuất hiện parser/serializer khác.
4. Một field như `Location` vẫn có thể bị **open redirect** nếu đích không được kiểm tra, bất kể HTTP version.
5. Cookie/CSP/Cache-Control vẫn có thể bị thay đổi ngữ nghĩa do ghép field value sai.

Đừng thử "phòng vệ" bằng cách chỉ chặn chuỗi literal `"\r\n"` ở phần kết nối H1 rồi cho phép cùng dữ liệu đi qua H2. Áp policy tại **application boundary** và xác minh behavior sau proxy.

## 10. Quy trình encode đúng: grammar trước, serializer sau

Một quy trình triển khai tốt:

```text
Input không tin cậy
        |
        v
Parse request/đọc dữ liệu
        |
        v
Schema + type + authorization
        |
        v
Field-specific construction
  - enum / typed value / URL policy
  - filename / cookie / CSP builder
        |
        v
HTTP framework header API
        |
        v
Reverse proxy / H1-H2-H3 serializer
        |
        v
Client/browser
```

Lý tưởng là **dữ liệu không quyết định cú pháp field**. Ví dụ server chọn `Cache-Control: no-store` từ enum chính sách chứ không nhận `cacheDirective` từ request.

Nếu field phải chứa một phần text/filename do người dùng đưa vào, dùng **serializer được thiết kế cho grammar của field đó**, cùng kiểm tra path/filename/URL trước khi serialize.

**Không tự lắp một header line bằng `"Field: " + value + "\r\n"`.** Để thư viện HTTP tạo framing; nghiệp vụ chỉ tạo typed field values hợp lệ.

## 11. HTTP header encoding khác HTML output encoding

HTML parser hiểu các entities như `&lt;`, `&amp;`; HTTP header parser **không có quy tắc chung** "giải mã HTML entities trong mọi field".

Ví dụ:

```text
Input: A&B <C>
HTML text output: A&amp;B &lt;C&gt;
HTTP X-Demo-Token: không có lý do dùng chuỗi HTML entities này
```

Nếu đem `escapeHtml(input)` đặt vào header:

- Nó không chứng minh CR/LF bị reject hoặc đã được xử lý theo chuẩn HTTP.
- Nó có thể làm sai tên file, URL hoặc semantics của value.
- Browser/client không tự chuyển `&amp;` thành `&` trong mọi header field.

**HTML output encoding là phòng vệ cho browser HTML/JS/DOM context**, không phải một header encoding API. Ngược lại, một giá trị header đã được serialize đúng vẫn cần HTML escaping nếu được hiển thị lại trong một trang web.

## 12. HTTP header encoding khác URL percent encoding

URL có grammar riêng: scheme, authority, path, query và fragment. `encodeURIComponent` thường dùng để mã hóa **một thành phần URL**, không dùng để "chống CRLF cho mọi header".

Ví dụ:

```javascript
const q = encodeURIComponent("Báo cáo & tổng hợp");
const path = "/search?q=" + q;
```

Đây là thao tác dựng URL query component, **không phải cách chuẩn bị một HTTP field tùy ý**.

Một lỗi thường gặp:

```text
raw query có %0D%0A
        |
        v
HTTP request parser decode thành CR/LF
        |
        v
Ứng dụng validate raw URL ban đầu thay vì value thực
        |
        v
Giá trị decoded được chuyển vào header API
```

Kết quả phụ thuộc framework/proxy và thứ tự decode. Vì thế:

- Kiểm tra **giá trị thực được đưa vào sink**, không chỉ raw URL string.
- Không tự decode nhiều lần rồi dùng một biểu diễn khác lúc ghi.
- Với `Location`, kiểm tra **đích URI sau parse**, không chỉ dấu CRLF.
- Với `Content-Disposition filename*`, percent encoding có **cú pháp chuyên biệt**; không được suy từ URL query encoding chung.

**Percent encoding chỉ có nghĩa khi field grammar định nghĩa nó.** Giá trị `%0D%0A` có thể là ba ký tự phần trăm/chữ số trên wire của một field, nhưng có thể trở thành CR/LF nếu ứng dụng hoặc thành phần downstream decode sai thời điểm.

## 13. Header encoding khác email/MIME header encoding

Email message headers và HTTP headers đều có các khái niệm dòng/fields, nhưng **không dùng chung toàn bộ grammar**.

Trong email/MIME, những cơ chế như **RFC 2047 encoded-word** có thể được dùng để biểu diễn text non-ASCII trong những trường hợp được phép (ví dụ một số mail headers).

Trong HTTP, **không được lấy `=?UTF-8?...?=` rồi gắn vào mọi field** và cho rằng browser/client sẽ giải mã đúng. Ví dụ tên file tải xuống có cơ chế chuẩn riêng qua `Content-Disposition` và `filename*` theo RFC liên quan.

Bảng phân biệt:

| Ngữ cảnh | Chuỗi cần biểu diễn | Cách tiếp cận |
|---|---|---|
| HTML text | Tên hiển thị | Contextual HTML escaping |
| URL query | Giá trị query | Percent-encode URL component |
| HTTP `Content-Disposition` | Tên file Unicode | Filename validation + RFC 8187-style `filename*` |
| HTTP `Location` | Đích chuyển trang | URL parser + route/origin allowlist |
| HTTP custom token | ID/enum | Allowlist token ASCII |
| Email subject | Subject Unicode | Email/MIME library hỗ trợ RFC phù hợp |
| SQL query | Giá trị tham số | Bind/prepared statement |

Một **email header injection** có thể chứa CRLF nhằm thêm các mail fields, nhưng cơ chế RFC/serializer khác HTTP; dùng **mail library và recipient APIs** chuyên dụng, không lấy helper HTTP header rồi áp cho SMTP.

## 14. Không có "escapeHeader()" đúng cho tất cả các field

Giả sử developer tự viết:

```javascript
function escapeHeader(value) {
  return String(value)
    .replace(/\r/g, "")
    .replace(/\n/g, "");
}
```

Dù đã loại hai control chars, hàm này vẫn có vấn đề:

- Ép object/array thành string có thể tạo giá trị ngoài contract.
- Xóa CR/LF âm thầm làm thay đổi dữ liệu thay vì báo lỗi.
- Không hạn chế size, NUL hoặc controls khác.
- Không kiểm tra `Location` có scheme/origin an toàn không.
- Không kiểm tra `Content-Type`, `CSP` hoặc `Cache-Control` directives.
- Không serialize quoted filename hoặc Unicode đúng chuẩn.
- Không làm đúng `Set-Cookie`, nơi có nhiều thuộc tính và field-instance semantics riêng.

Cách đúng hơn: **mỗi field có một constructor/policy riêng**. Khi dữ liệu không hợp lệ, trả lỗi có kiểm soát hoặc chọn một **giá trị hằng mặc định do server quyết định**, không đoán ý caller qua replace.

## 15. Content-Disposition: vì sao filename khó hơn một token?

Một HTTP response tải file có thể dùng:

```http
Content-Disposition: attachment; filename="report.txt"
```

`Content-Disposition` có grammar gồm **disposition type** và các **parameters**. `filename` là parameter phổ biến, thường dùng dạng quoted-string. Tên file có thể chứa:

- Khoảng trắng.
- Dấu nháy/ký tự đặc biệt có ý nghĩa trong quoted-string.
- Ký tự tiếng Việt/Unicode.
- Dấu chấm hoặc phần mở rộng.
- Dấu gạch chéo hoặc backslash mang ý nghĩa path ở hệ điều hành.
- Control characters nếu input bị lỗi hoặc cố ý không hợp lệ.

Không nên:

```javascript
// Không an toàn: tự nối tên file vào quoted-string.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + userFilename + '"'
);
```

Một tên file chứa `"` có thể làm đổi cấu trúc parameter; CR/LF có thể bị thư viện chặn nhưng ứng dụng vẫn thiếu **field-specific validation**.

Giải pháp thường là **không nhận path do user cung cấp**, chỉ nhận tên hiển thị hợp lệ rồi dùng API của framework hỗ trợ `Content-Disposition`. Với Unicode, cân nhắc `filename*` và fallback ASCII.

## 16. RFC 6266 và RFC 8187: filename và filename*

Một cách biểu diễn tên file Unicode trong `Content-Disposition`:

```http
Content-Disposition: attachment; filename="download.txt"; filename*=UTF-8''B%C3%A1o%20c%C3%A1o.txt
```

Ý nghĩa:

- `attachment`: đề xuất nội dung được tải xuống, thay vì hiển thị inline, tùy client.
- `filename="download.txt"`: fallback ASCII cho client không xử lý parameter mở rộng.
- `filename*=UTF-8''...`: extended parameter gồm charset, language tùy chọn và value bytes percent-encoded theo **cú pháp của RFC 8187**, thường dùng UTF-8.
- Trong ví dụ, `B%C3%A1o%20c%C3%A1o.txt` tương ứng "Báo cáo.txt".

Những vấn đề cần nhớ:

1. `filename*` không phải một **URL absolute**; percent encoding nằm trong **header parameter grammar**.
2. RFC 6266 mô tả `Content-Disposition` trong HTTP; RFC 8187 quy định dạng extended parameter tương ứng.
3. Không sinh nhiều parameter trùng tên theo cách mơ hồ; các client có thể xử lý khác nhau.
4. Không cho filename trở thành **path**: client nên coi nó như tên file gợi ý, còn server phải validate trước.
5. Client/browser có thể thay đổi/sanitize tên file vì chính sách OS. Không dùng response filename làm quyền ghi file server.
6. Không bắt user download một extension nguy hiểm chỉ vì họ gửi tên tùy ý; server quyết định media type và extension dựa vào nội dung/chức năng.
7. Kiểm thử browser thật, đặc biệt khi phục vụ người dùng nhiều ngôn ngữ.

**Đừng nhầm `filename*` với MIME RFC 2047 encoded-word**. Đây là các cơ chế khác nhau.

## 17. Node.js: tạo Content-Disposition cho tiêu đề Unicode

Ví dụ một helper chuyên dụng cho endpoint chỉ tải **file văn bản `.txt`**:

```javascript
function safeReportTitle(input) {
  if (typeof input !== "string") {
    throw new TypeError("Report title must be a string");
  }

  const title = input.normalize("NFC");

  // Chỉ cho phép chữ, số, dấu kết hợp, khoảng trắng,
  // dấu gạch dưới/gạch ngang; không nhận path hoặc controls.
  const characters = Array.from(title);
  if (characters.length < 1 || characters.length > 80 ||
      !/^[\p{L}\p{N}]/u.test(title) ||
      /[^\p{L}\p{N}\p{M} _-]/u.test(title)) {
    throw new Error("Invalid report title");
  }

  return title;
}

function encodeRfc8187Value(input) {
  return encodeURIComponent(input).replace(
    /['()*]/g,
    ch => "%" + ch.charCodeAt(0).toString(16).toUpperCase()
  );
}

function reportDisposition(rawTitle) {
  const title = safeReportTitle(rawTitle);
  const filename = title + ".txt";

  return "attachment; filename=\"download.txt\"; filename*=UTF-8''" +
    encodeRfc8187Value(filename);
}
```

Vì sao ví dụ này có giới hạn rõ?

- Filename **không phải raw path**; extension `.txt` được gán từ chức năng.
- Regex chỉ cho một tập tên tiêu đề hẹp. Đối với nghiệp vụ cần dấu câu/phần mở rộng khác, thiết kế policy riêng.
- Kiểm tra bằng **negated character class trên toàn chuỗi** và giới hạn code points giúp không phụ thuộc dấu `$` của regex JavaScript, vốn có thể khớp ngay trước newline ở cuối input. Cần **từ chối cả `"a\n"` lẫn `"a\r"`**, không chỉ newline nằm giữa chuỗi.
- `normalize("NFC")` chủ yếu bảo toàn/ngắn gọn biểu diễn Unicode; nó **không thay thế** kiểm tra control/path.
- `encodeURIComponent` mã hóa UTF-8; bước thay thế thêm `['()*]` nhằm phù hợp tập ký tự được phép trong extended parameter hơn.
- `encodeURIComponent` có thể ném lỗi với malformed Unicode; chỉ nhận chuỗi đã qua kiểm tra/định dạng hợp lệ.
- Fallback `download.txt` là ASCII constant, không phải bản cắt/sanitize tùy tiện của title.
- HTTP library vẫn là thành phần thực hiện **header serialization**.
- Đây là một **helper dành riêng Content-Disposition**, không áp dụng cho `Location` hay các header khác.

Có thể dùng thư viện chuyên tạo Content-Disposition thay vì tự triển khai extended parameter; ưu tiên thư viện/framework được duy trì và kiểm thử behavior trên phiên bản thực tế.

## 18. Express: dùng helper rồi setHeader theo đúng field

Một endpoint demo:

```javascript
app.get("/reports/example", (req, res) => {
  const rawTitle = req.query.title ?? "Bao cao";

  let disposition;

  try {
    disposition = reportDisposition(rawTitle);
  } catch {
    return res.status(400).json({
      error: { code: "INVALID_REPORT_TITLE" }
    });
  }

  res.setHeader("Content-Type", "text/plain; charset=utf-8");
  res.setHeader("Content-Disposition", disposition);
  res.setHeader("Cache-Control", "no-store");

  return res.status(200).send("Nội dung báo cáo mẫu.\n");
});
```

Trong ứng dụng thật, report body phải được tạo/ủy quyền theo user/tenant và không chứa secret ngoài scope. Đoạn code chỉ minh họa header construction, không đại diện cho cả hệ thống report.

**Không đưa exception message hoặc raw input vào response header khác khi helper từ chối**. Nếu header builder reject vì CRLF, xử lý lỗi với mã chung trong body JSON, không phản chiếu raw title vào `X-Error-Message`.

Node HTTP server ở các phiên bản được hỗ trợ thường kiểm tra giá trị header và có thể throw khi có control chars. **Ứng dụng vẫn phải kiểm tra ngữ nghĩa** và không dựa vào việc một framework tình cờ reject mọi payload.

## 19. Python/Flask: dùng send_file thay vì tự lắp header

Flask/Werkzeug hỗ trợ API cho response tải file. Ví dụ xuất file text nhỏ từ memory:

```python
from io import BytesIO
import re
import unicodedata

from flask import Flask, abort, request, send_file

app = Flask(__name__)

def validated_filename_title(raw):
    if not isinstance(raw, str):
        abort(400)

    title = unicodedata.normalize("NFC", raw)

    if not re.fullmatch(r"[\w-]{1,60}", title):
        abort(400)

    return title + ".txt"

@app.get("/reports/example")
def example_report():
    title = request.args.get("title", "report")
    name = validated_filename_title(title)

    return send_file(
        BytesIO("Dữ liệu mẫu\n".encode("utf-8")),
        mimetype="text/plain",
        as_attachment=True,
        download_name=name,
        max_age=0
    )
```

Giải thích:

- `download_name` là API của framework để xử lý filename/content disposition phù hợp với khả năng thư viện; không tự nối `filename="..."`.
- Validator ở đây **cố ý hẹp**: chỉ ký tự word/`-`, độ dài tối đa 60 và extension do server định.
- `\w` của Python phụ thuộc Unicode semantics và **không tự mô tả một allowlist filename dùng cho mọi OS**; policy sản phẩm phải được thiết kế phù hợp.
- Không dùng `download_name` làm đường dẫn filesystem; trong ví dụ nguồn bytes được tạo trong memory.
- Nếu dùng file thật, server phải chọn file bằng ID/authorization và đường dẫn đã được kiểm soát.
- Framework behavior đối với Unicode/fallback/header cần test với phiên bản Werkzeug được deploy.

Một chuỗi tên file hợp lệ không cho phép caller tải bất kỳ file nào. **Filename presentation** và **file authorization/path handling** là các quyền khác nhau.

## 20. Java/Spring: ContentDisposition builder và kiểm soát dữ liệu

Spring cung cấp các API mô hình hóa `Content-Disposition` thay vì ghép string raw. Ví dụ controller trả nội dung mẫu:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

public ResponseEntity<byte[]> downloadReport(String title) {
    if (title == null || !title.matches("[A-Za-z0-9_-]{1,50}")) {
        throw new IllegalArgumentException("Invalid title");
    }

    String filename = title + ".txt";

    ContentDisposition disposition =
        ContentDisposition.attachment()
            .filename(filename, StandardCharsets.UTF_8)
            .build();

    byte[] body = "Example\n".getBytes(StandardCharsets.UTF_8);

    return ResponseEntity.ok()
        .contentType(MediaType.TEXT_PLAIN)
        .header(
            HttpHeaders.CONTENT_DISPOSITION,
            disposition.toString()
        )
        .body(body);
}
```

Lưu ý:

- Ví dụ giới hạn ASCII nên không cần thể hiện toàn bộ xử lý Unicode. `filename(..., UTF_8)` minh họa API typed của Spring; cách serialize chính xác tùy phiên bản.
- Khi cần tên tiếng Việt, validate Unicode riêng, test `Content-Disposition` output và behavior browser theo Spring version.
- `ContentDisposition` không thay file/path authorization.
- Nếu response chứa file nguy hiểm/active content, cần chính sách media type, download behavior và quyền truy cập riêng.
- Với các header khác, dùng builder/API tương ứng, không lấy `ContentDisposition` làm encoder chung.

**Nếu framework đã có serializer cho một header, thường nên ưu tiên nó** hơn là tự cài đặt quote/percent encoding nhiều lần trong dự án.

## 21. Location: URL policy quan trọng hơn escaping

`Location` thường xuất hiện trong redirect responses:

```http
HTTP/1.1 303 See Other
Location: /dashboard
```

Nếu ứng dụng cho input chọn nguyên `Location`:

```javascript
// Anti-pattern: raw target từ query quyết định redirect.
app.get("/continue", (req, res) => {
  res.redirect(req.query.next);
});
```

thì có thể tạo **open redirect**, ngay cả khi framework đã reject CR/LF và header hoàn toàn hợp lệ về cú pháp.

Cách tốt hơn là nhận **route ID**:

```javascript
const NEXT_ROUTES = new Map([
  ["home", "/home"],
  ["orders", "/orders"],
  ["profile", "/account/profile"]
]);

app.get("/continue", (req, res) => {
  const choice = req.query.to ?? "home";

  if (typeof choice !== "string") {
    return res.sendStatus(400);
  }

  const destination = NEXT_ROUTES.get(choice);

  if (!destination) {
    return res.sendStatus(400);
  }

  return res.redirect(303, destination);
});
```

Nếu nghiệp vụ bắt buộc nhận URL, phải **parse URL, allowlist scheme/origin/path**, xử lý protocol-relative `//host`, userinfo, port, normalization và redirect chain. **Không dùng `encodeURIComponent(next)` để thay URL validation** vì nó có thể chỉ biến URL ngoài policy thành một chuỗi khác.

Một giá trị `Location` đúng field grammar vẫn có thể sai **ngữ nghĩa bảo mật**.

## 22. Set-Cookie: dùng cookie API, không ghép user string

`Set-Cookie` có grammar riêng:

```http
Set-Cookie: session=opaque; Secure; HttpOnly; SameSite=Lax; Path=/
```

Các thuộc tính như `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` và `Max-Age` có ý nghĩa bảo mật. Không nên tạo cookie từ raw request:

```javascript
// Anti-pattern: raw value và attributes từ input.
res.setHeader("Set-Cookie", "session=" + rawValue);
```

Các vấn đề ngoài CRLF:

- Cookie value phải được encode/serialize theo **cookie grammar**.
- Cookie name, domain, path, SameSite và expiry không nên do người dùng quyết định tự do.
- Một cookie có thể là secret/token; không đưa nó vào URL/log/header phụ.
- Các cookie khác nhau được gửi qua **nhiều field `Set-Cookie`**, không nên tự ghép chung thành một comma-separated string như một số list fields.
- Một giá trị có dấu `;` có thể thay **cookie attribute interpretation** nếu được ghép raw, kể cả không có xuống dòng.
- Cookie prefix như `__Host-` có các điều kiện riêng mà browser áp dụng; phải cấu hình đúng theo tiêu chuẩn.

Ví dụ Express sử dụng API chuyên dụng:

```javascript
res.cookie("session", sessionToken, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/",
  maxAge: 15 * 60 * 1000
});
```

Đoạn này chỉ minh họa cách set cookie. `sessionToken` phải do **authentication system đáng tin** tạo, không lấy từ raw input. Cần cấu hình HTTPS, session management, CSRF protections và chính sách cookie theo ứng dụng.

## 23. Multiple headers và field combination

HTTP có một số quy tắc gộp field values; tuy nhiên **không phải mọi field đều có thể ghép bằng dấu phẩy**.

Ví dụ:

```http
Set-Cookie: a=one; Path=/
Set-Cookie: b=two; Path=/
```

Không được tự chuyển thành:

```text
Set-Cookie: a=one; Path=/, b=two; Path=/
```

với giả định browser sẽ hiểu như hai cookie độc lập. Đây là một ngoại lệ quan trọng trong HTTP field handling.

Tương tự:

- Một header list như `Vary` có semantics riêng.
- Các HTTP structured fields có grammar riêng.
- Một số proxy/framework có thể **normalize, combine hoặc drop** fields theo các quy tắc khác nhau.
- Duplicate `Content-Length`, `Transfer-Encoding` hoặc các field framing cần xử lý đúng HTTP implementation, không phải ứng dụng tự quyết bằng string concat.

**Header serialization an toàn cần bảo toàn cả số lượng fields và thứ tự/grammar khi có ý nghĩa**, không chỉ xóa xuống dòng.

## 24. Content-Type: chỉ định bằng constant hoặc MIME type được duyệt

`Content-Type` quyết định cách client diễn giải body:

```http
Content-Type: application/json; charset=utf-8
```

Với API chỉ trả JSON, dùng framework API tương ứng:

```javascript
res.type("json").json({ message: userMessage });
```

Thay vì:

```javascript
// Anti-pattern: client tự chọn MIME type cho response nội bộ.
res.setHeader("Content-Type", req.query.contentType);
res.send(userMessage);
```

Tác hại không chỉ ở CRLF. Nếu client có thể chọn `text/html` cho body chứa dữ liệu ngoài, browser có thể parse nó như HTML; đây là **content-type confusion** và có thể liên quan XSS tùy context.

Phòng vệ:

- Server xác định MIME type theo **chức năng và loại nội dung thực**.
- Cho phép enum hạn chế khi nghiệp vụ thực sự hỗ trợ nhiều định dạng.
- Thêm `X-Content-Type-Options: nosniff` khi thích hợp để giảm một số MIME sniffing risks.
- Không dùng `nosniff` thay contextual output encoding nếu body là HTML.
- Không đưa raw content-type từ file metadata/upload vào response mà không mapping/validation.

**Một header an toàn về CRLF vẫn có thể làm body được browser xử lý bằng parser sai.**

## 25. Cache-Control và Vary: tránh dữ liệu đổi chính sách cache

`Cache-Control` ảnh hưởng việc lưu và tái sử dụng response, ví dụ:

```http
Cache-Control: no-store
```

Nếu một endpoint cần no-store cho dữ liệu nhạy cảm, không cho input quyết định:

```text
Cache-Control: public, max-age=31536000
```

thông qua một chuỗi request tùy ý. Không cần CRLF để gây hại nếu developer ghép các **cache directives** sai grammar.

Mẫu tốt: ánh xạ từ **business policy** sang header constants:

```javascript
function applyCachePolicy(res, classification) {
  if (classification === "sensitive") {
    res.setHeader("Cache-Control", "no-store");
    return;
  }

  if (classification === "public-asset") {
    res.setHeader("Cache-Control", "public, max-age=3600");
    return;
  }

  throw new Error("Unsupported cache classification");
}
```

`classification` nên do server xác định dựa trên nội dung/authorization, không phải một flag raw mà caller có thể tự nâng quyền.

Với `Vary`, kiểm tra caching theo `Origin`, language hoặc request headers thực tế. Cấu hình cache ở proxy/CDN phải nhất quán; code chỉ set header chưa chắc đủ nếu upstream/downstream rewrite.

## 26. CSP là một field chứa ngôn ngữ directive riêng

`Content-Security-Policy` (CSP) chứa các directives:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'
```

Các ký tự như `;`, space và tokens có vai trò cấu trúc. Một anti-pattern:

```javascript
// Anti-pattern: origin từ query được ghép vào CSP source list.
res.setHeader(
  "Content-Security-Policy",
  "script-src 'self' " + req.query.extraSource
);
```

Ngay cả nếu `extraSource` không chứa CRLF, caller có thể ảnh hưởng **chính sách được áp dụng** theo grammar CSP. Không có hàm generic HTML/URL escape nào thay việc **chọn nguồn script một cách đáng tin**.

Giải pháp:

- CSP là **server-owned policy**; review theo threat model.
- Chỉ cho phép origins/directives từ cấu hình tin cậy.
- Với per-request nonce, tạo nonce từ cryptographically secure randomness theo workflow, không lấy từ client.
- Dùng thư viện/middleware CSP phù hợp và kiểm thử **HTTP header thật**.
- Kiểm tra behavior sau proxy, CDN và nhiều response paths.
- Đừng dùng `'unsafe-inline'` để "chữa lỗi" khi một component bị chặn mà chưa hiểu nguồn lỗi.

CSP giảm tác động một số XSS nhưng **không thay output encoding và không ngăn mọi HTML injection**.

## 27. CORS: Access-Control-Allow-Origin không phải chỗ echo bừa

`Access-Control-Allow-Origin` (ACAO) là header có quyền ảnh hưởng browser cross-origin access. Một lỗi thường gặp:

```javascript
// Cần review: phản chiếu mọi Origin mà không có policy.
res.setHeader(
  "Access-Control-Allow-Origin",
  req.headers.origin || "*"
);
```

Không có CRLF vẫn có thể sai vì browser áp **CORS trust policy** theo field này. Nếu còn `Access-Control-Allow-Credentials: true`, việc phản chiếu origin tùy ý có thể đặc biệt nguy hiểm tùy cách API xác thực và xử lý dữ liệu.

Mẫu tốt: allowlist origin được parse/xác định chính xác theo chính sách; không so sánh raw substring:

```javascript
const TRUSTED_ORIGINS = new Set([
  "https://portal.example.test",
  "https://admin.example.test"
]);

function applyCors(res, origin) {
  if (typeof origin !== "string" ||
      !TRUSTED_ORIGINS.has(origin)) {
    return;
  }

  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Vary", "Origin");
}
```

Đây là ví dụ nhỏ; hệ thống thật cần xử lý existing `Vary` values, preflight, allowed methods/headers, credentials, null origin và subdomains theo business policy.

**Header encoding không thay CORS authorization**; chính sách CORS phải được kiểm soát bằng typed allowlist.

## 28. Link và Refresh: header values chứa URL

Một số headers có thể mang URL, ví dụ:

```http
Link: </assets/app.css>; rel=preload; as=style
```

`Link` có grammar riêng cho URI references và parameters. Không nên ghép raw user string vào:

```javascript
res.setHeader("Link", "<" + req.query.href + ">; rel=preload");
```

Bên cạnh CRLF, các ký tự delimiter như `>` và `;` hoặc URLs ngoài policy có thể làm thay đổi cấu trúc hoặc khiến client tải tài nguyên khác.

Đối với `Refresh`, behavior thực tế khác nhau giữa client; nếu ứng dụng dùng field này để điều hướng, phải kiểm tra đích tương tự `Location`, không cho arbitrary URL.

Phòng vệ:

- Dùng **asset IDs/route IDs** rồi dựng URL từ cấu hình trusted.
- Không để client chọn URLs phát sinh preloads/requests có quyền.
- Serialize parameters theo grammar đúng của header.
- Nếu không cần header động, dùng constants.
- Đối với link trong HTML, áp URL policy và contextual attribute encoding riêng.

## 29. Authentication và Security headers cần được tạo từ phía server

Các headers như `Authorization`, `WWW-Authenticate`, `Strict-Transport-Security`, `X-Frame-Options` hoặc `Referrer-Policy` có semantics nhạy cảm.

Một số ví dụ:

- `Authorization` là request field chứa credential scheme/parameters; token phải được xử lý bằng auth library và tuyệt đối không echo thành response.
- `WWW-Authenticate` là challenge; realm/parameters có grammar riêng, không dùng raw username hoặc request data làm challenge text.
- `Strict-Transport-Security` nên được cấu hình bởi deployment/security policy, không theo query của caller.
- `X-Frame-Options` hoặc CSP `frame-ancestors` là browser security policy, không biến thành tùy chọn tự do.
- `Referrer-Policy` kiểm soát thông tin referrer, nên dùng enum được duyệt.

**Đúng header encoding không đồng nghĩa đúng security policy.** Một response với `Strict-Transport-Security` hợp lệ nhưng `max-age=0` do client chọn sẽ là rủi ro logic nếu ứng dụng cho phép giá trị đó.

## 30. X-Forwarded-* và Host: nguy cơ tin sai nguồn

Ở ứng dụng sau reverse proxy, các trường như:

```text
Host
Forwarded
X-Forwarded-Host
X-Forwarded-Proto
X-Forwarded-For
```

có thể được dùng để dựng absolute URLs, audit IP, redirect hoặc các links trong email.

Cần tránh:

- Tin raw `X-Forwarded-Host` từ bất kỳ request internet nào.
- Dùng giá trị `Host` do client gửi để tạo password-reset links mà không có host allowlist.
- Bật trust proxy quá rộng khiến attacker kiểm soát scheme/host/IP được app tin.
- Ghép forwarded headers trực tiếp vào `Location`, `Link` hoặc CSP.
- Ghi log request headers raw không có escaping/size limits.

Thiết kế:

1. Dùng **public base URL constant** khi có thể.
2. Chỉ tin forwarded headers do **proxy được cấu hình đúng** tạo hoặc chuẩn hóa.
3. Kiểm tra `Host` theo allowlist tại edge/app.
4. Giữ logic URL validation ở chỗ sử dụng.
5. Test path bypass proxy, nhiều proxy hops và header duplicates.

**Host header poisoning có thể gây redirect poisoning hoặc link poisoning mà không cần CRLF**, nên header encoding chỉ là một lớp bảo vệ.

## 31. Unicode và mã hóa byte trong HTTP header fields

Nhiều người nghĩ "HTTP headers luôn là UTF-8 strings". Cách hiểu đó **quá đơn giản**:

- HTTP/1.x truyền một dạng field value gồm các octets tuân grammar; các octet ngoài ASCII có xử lý/khả năng tương tác tùy field và implementation.
- Các HTTP fields khác nhau có cách biểu diễn Unicode riêng; không có quy tắc chung tự động dùng UTF-8 trực tiếp cho mọi field.
- Một thư viện có thể giới hạn header values ở Latin-1/ASCII, reject Unicode hoặc serialize theo cách riêng.
- HTTP/2/3 chuyển field blocks theo representation của protocol; **field semantics vẫn do HTTP field definition quy định**.
- Các ký tự nhìn giống nhau có thể có Unicode normalization khác nhau.

Đối với tên file tiếng Việt, dùng một **field-specific encoding** như `filename*=UTF-8''...` hoặc framework serializer tương ứng.

Đối với custom field dạng machine-readable ID, thường tốt nhất là **ASCII token/UUID**, không đưa display name Unicode vào HTTP header nếu không có yêu cầu rõ. Display name nên nằm trong body JSON/HTML với encoding đúng định dạng đó.

**Không tự coi byte-level acceptance là semantic validity**. Một chuỗi có thể qua HTTP parser nhưng client không hiểu cùng nghĩa.

## 32. Quoted-string: escaping quote không đủ chống CRLF

Một số field parameters dùng quoted-string:

```text
parameter="value"
```

Có thể cần escape quote `"` hoặc backslash theo grammar của field. Tuy nhiên:

- Escaping dấu nháy **không xử lý CR/LF**.
- Reject CR/LF **không xử lý việc đóng quoted parameter hoặc thêm separator `;`** nếu concatenation sai.
- Mỗi field definition có những ràng buộc khác nhau.
- Một URL trong quotes vẫn cần **URL allowlist**.
- Một filename trong quotes vẫn cần **filename/path policy** và Unicode encoding phù hợp.
- Một số clients có behavior khác nhau với backslashes hoặc percent sequences, nên phải test interoperability.

Ví dụ sai:

```javascript
const value = rawName.replace(/"/g, '\\"');
// Không đủ: chỉ escape quote, còn CR/LF, path,
// length, Unicode và header grammar chưa được kiểm soát.
```

**Ưu tiên serializer chuyên biệt** thay vì sửa tuần tự một vài ký tự.

## 33. Structured Fields: typed syntax vẫn cần validation

Một số HTTP fields mới sử dụng **Structured Field Values** (ví dụ nhóm quy tắc của RFC 8941), với syntax cho items, lists và dictionaries.

Cơ chế này giúp ứng dụng **truyền dữ liệu có kiểu**, giảm lỗi khi tự ghép:

```text
token
integer
boolean
string
list
dictionary
```

Tuy vậy:

1. Không phải mọi HTTP field đều sử dụng structured fields.
2. Không được áp một encoder structured fields lên `Set-Cookie` hoặc `Content-Disposition` chỉ vì chúng cũng có tham số.
3. Vẫn cần **business validation và authorization**: một boolean/số hợp lệ không có nghĩa caller có quyền thay chính sách.
4. Library/parser/serializer phải tuân chuẩn, xử lý limits và duplicates đúng.
5. Test cả dữ liệu đúng và không hợp lệ theo field definition.

**Parser có cấu trúc** tốt hơn nối string, nhưng chính sách của ứng dụng vẫn quyết định field nào được tạo và giá trị nào được phép.

## 34. Log injection: CRLF không chỉ nguy hiểm trong HTTP wire

Một header từ request như `User-Agent`, `Referer` hoặc `X-Forwarded-For` có thể được ghi vào audit/log:

```javascript
// Cần review nếu logger in raw theo kiểu một dòng text.
logger.info("agent=" + req.headers["user-agent"]);
```

Nếu giá trị chứa newline hoặc text gây hiểu nhầm, một hệ thống log text có thể bị **giả mạo dòng log**, làm sai điều tra sự cố hoặc dashboard.

Phòng vệ:

- Structured logging với một field dữ liệu rõ, không ghép raw log lines.
- Escape/encode control characters trong log sink phù hợp.
- Truncate/limit kích thước trước khi log.
- Không ghi `Authorization`, cookie/session secrets, reset tokens hoặc thông tin nhạy cảm.
- Nếu log được hiển thị trong browser, dùng `textContent`/HTML output encoding.
- Nếu log gửi vào search/query system, giữ data/query separation ở sink đó.

**Không dùng một helper "remove CRLF" chung cho HTTP và log** nếu yêu cầu khác nhau. Trong HTTP header value thường nên reject; trong log, có thể cần **ghi lại biểu diễn escape rõ ràng** để phục vụ điều tra mà không cho dữ liệu tạo dòng giả.

## 35. Response splitting qua proxy và normalization layers

Một ứng dụng có thể tưởng đã kiểm tra đúng ở controller nhưng response còn đi qua nhiều thành phần:

```text
Application logic
       |
       v
HTTP framework header API
       |
       v
Reverse proxy / ingress
       |
       v
CDN / cache / WAF
       |
       v
HTTP/1.x, H2 hoặc H3 client
```

Những điểm cần xem:

- Proxy tự thêm/xóa/ghi đè `Location`, `Set-Cookie` hoặc security headers.
- H2/H3 sang H1 reserialization và field validity.
- Duplicate fields bị combine hoặc xử lý khác.
- Content-Length/Transfer-Encoding framing được HTTP stack xử lý.
- Percent decoding/normalization có thể xảy ra ở gateway trước app.
- Cache có thể lưu response theo key không đúng tenant/cookie/Origin.
- Header size limits và truncation khác giữa các hop.

Một unit test `safeHeaderValue()` là cần thiết, nhưng **chưa đủ** khi thực tế header được thêm hoặc viết lại ở proxy/edge. Phải có integration tests trên deployment path đại diện.

**Không tự viết HTTP framing bằng string concatenation** ở app/proxy plugin nếu có API protocol/headers đã được triển khai đúng chuẩn.

## 36. HTTP request headers có thể bị injection theo hai cách

Từ phía server, request headers có hai nguồn rủi ro khác nhau:

1. **Wire/proxy parsing issue**: một request không hợp lệ khiến các thành phần HTTP hiểu khác nhau. Đây là lỗi protocol parser/framing, có thể liên quan request smuggling.
2. **Application trust issue**: ứng dụng nhận một header hợp lệ nhưng **dùng nó như dữ liệu đáng tin** ở sink khác: `Host` thành reset link, `User-Agent` thành HTML, `X-Forwarded-*` thành audit identity.

Ví dụ:

```text
Untrusted request header "X-Display-Name"
             |
             v
App đọc req.headers
             |
             v
Trả HTML error page: "<p>" + header + "</p>"
             |
             v
Reflected XSS/HTML injection nếu không encode
```

Dù HTTP parser đã reject CR/LF, **HTML sink vẫn cần output encoding**, và browser URL sink vẫn cần URL policy.

Đây là nguyên tắc xuyên suốt module injection: **một dữ liệu an toàn cho parser A không tự an toàn cho parser B**.

## 37. Header size, performance và quotas

Một field value có thể hợp lệ về ký tự nhưng vẫn quá lớn. Hệ thống cần giới hạn:

- Độ dài **từng field** theo use case.
- Số lượng header fields.
- Tổng kích thước request/response header section.
- Số cookie và kích thước cookie.
- Số lượng redirects/chains nếu tạo Location liên tiếp.
- Số lượng custom metadata fields.
- Độ dài filename/URI/CSP policy nếu có thể phát sinh động.
- Memory/CPU được dùng để parse/serialize header values.
- Các limits ở reverse proxy, CDN và upstream/downstream services.

Một số server/proxy có giới hạn mặc định riêng, nhưng ứng dụng nên có **business limits** rõ cho dữ liệu mà nó chủ động đặt vào headers.

Ví dụ với report title, giới hạn 80 code points và fixed extension phù hợp hơn nhận nguyên document title vài chục KB để nhét vào Content-Disposition.

Nếu header bị reject/truncate ở proxy, client behavior có thể không nhất quán; cần test lỗi và không dựa vào truncation như security control.

## 38. Hệ thống cache và response splitting: tại sao tác động có thể lan rộng?

Một response bị sai field boundaries có thể ảnh hưởng không chỉ người đang gọi:

- Shared cache/CDN có thể lưu các responses theo **cache key**.
- Header như `Cache-Control` hoặc `Vary` quyết định cách content được chia sẻ.
- Một response chứa `Set-Cookie` hoặc `Location` không đúng có thể tác động đến client khác nếu đi qua cache lỗi.
- Một số HTTP intermediaries có các rules khác với application server.
- Một trang error/redirect có thể bị cache ngoài mong đợi nếu policy không nhất quán.

Đây là lý do mức rủi ro cần đánh giá theo **đường truyền qua proxy/cache**, chứ không chỉ việc một payload làm app trả thêm field ở môi trường test.

**Không kết luận có cache poisoning** chỉ vì một request từng tạo được marker trong response. Cần hiểu cache key, caching eligibility, controls và khả năng ảnh hưởng giữa người dùng.

Phòng vệ vẫn là **không cho input thay header semantics**, cấu hình cache/security headers theo policy và kiểm thử các đường public/private tương ứng.

## 39. Unit test Node.js: validate token và filename encoding

Giả định helper ở phần 7 và 17 được export từ module riêng:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("custom header token only accepts an approved alphabet", () => {
  assert.equal(safeAsciiHeaderToken("compact"), "compact");
  assert.equal(safeAsciiHeaderToken("request_42"), "request_42");

  for (const bad of [
    "hello world", "a;b", "a\r\nX-Marker: demo",
    "a\r", "a\n", "a\0b", "Đà Nẵng", "",
    null, [], {}, "x".repeat(65)
  ]) {
    assert.throws(() => safeAsciiHeaderToken(bad));
  }
});

test("Unicode filename is expressed using filename-star", () => {
  const actual = reportDisposition("Báo cáo");

  assert.match(actual, /^attachment; filename="download\.txt"; /);
  assert.ok(actual.includes("filename*=UTF-8''"));
  assert.ok(actual.includes("B%C3%A1o%20c%C3%A1o.txt"));
});

test("header filename policy rejects path and controls", () => {
  for (const bad of [
    "../secret", "a/b", "a\\b", "a\r\nb",
    "a\nb", "a\n", "a\r", "a\0b", "", "x".repeat(100)
  ]) {
    assert.throws(() => reportDisposition(bad));
  }
});
```

Điểm kiểm thử:

- Chỉ dùng chuỗi marker vô hại, không dựng server thật có quyền cao.
- Với tên file Unicode, kiểm tra **field-specific encoding** chứ không chỉ thấy tiếng Việt trong raw header string.
- Với invalid input, oracle là **throw/reject**, không phải replace và tiếp tục.
- Test riêng fallback ASCII và extension server-owned.
- Test trên phiên bản runtime/library thực tế vì Unicode/parser behavior có thể đổi theo phiên bản.

Những test này xác nhận **helpers**, chưa chứng minh mọi controller thực sự dùng đúng helper.

## 40. Property-based test: chặn control characters đúng contract

Một property-based test có thể sinh nhiều biến thể:

```text
Candidate = arbitrary Unicode string có giới hạn độ dài

Nếu input được chấp nhận là custom ASCII token:
  - Chỉ có [A-Za-z0-9_-]
  - Độ dài thuộc [1, 64]
  - Không có CR, LF, NUL, TAB, DEL
  - Cấu trúc field không thể thay đổi

Nếu input bị từ chối:
  - Không ghi response header động
  - Không có fallback sang concatenation raw
  - Không lộ raw input vào error headers
```

Dữ liệu test nên bao gồm:

- `\r`, `\n`, `\r\n` và lặp lại.
- `\u0000`, `\u001F`, `\u007F`.
- Spaces, tabs và Unicode.
- `%0D%0A` và biến thể case.
- Dấu `"`, `;`, `,`, `=` có vai trò grammar trong một số headers.
- Sai kiểu: number, list, object, null.
- Empty string và chuỗi quá dài.
- Encoding/normalization khác nhau.
- Một số text có dấu tiếng Việt để kiểm tra field nào **hỗ trợ Unicode đúng chuẩn**.

**Không áp chính sách ASCII token lên mọi header** rồi coi hệ thống an toàn hơn. Policy và property phải tương ứng **kiểu của field đang test**.

## 41. Integration test: quan sát HTTP headers thực, không follow redirect

Một ứng dụng có endpoint `GET /reports/example` có thể được kiểm thử bằng **Supertest** trong Node:

```javascript
const request = require("supertest");
const assert = require("node:assert/strict");

// Giả định app đã có route và các helper phía trên.
async function testDownload() {
  const ok = await request(app)
    .get("/reports/example")
    .query({ title: "Báo cáo" });

  assert.equal(ok.status, 200);
  assert.match(
    ok.headers["content-disposition"],
    /filename\*=UTF-8''/
  );

  const rejected = await request(app)
    .get("/reports/example")
    .query({ title: "a\r\nX-Marker: demo" });

  assert.equal(rejected.status, 400);
  assert.equal(rejected.headers["x-marker"], undefined);
}

testDownload();
```

Ví dụ minh họa, cần chạy dưới test runner thích hợp, tạo `app` và bắt lỗi promise/async theo project. Nó không thực hiện exploit; mục tiêu là chứng minh API **không để dữ liệu thay field structure**.

Ngoài framework test:

1. Quan sát **raw headers sau proxy** và response protocol thực tế.
2. Kiểm tra mỗi field xuất hiện đúng số lần và đúng value.
3. Kiểm tra H1/H2/H3 deployment paths nếu ứng dụng dùng nhiều protocol.
4. Không chỉ nhìn body hoặc status code.
5. Kiểm tra error responses và redirects.
6. Đối chiếu behavior khi request có decoded control chars và khi có literal percent sequences.
7. Không tự follow Location tới một external URL trong test harness.
8. Chặn external network ở local/staging nếu có negative URL tests.

## 42. Flask pytest: tên file hợp lệ và không hợp lệ

Với route ở phần 19:

```python
import pytest

def test_filename_unicode_support(app):
    client = app.test_client()
    response = client.get(
        "/reports/example",
        query_string={"title": "Baocao"}
    )

    assert response.status_code == 200
    disposition = response.headers["Content-Disposition"]

    assert "attachment" in disposition.lower()
    assert "Baocao" in disposition

@pytest.mark.parametrize("title", [
    "a\r\nX-Marker: demo",
    "a\nb",
    "a\rb",
    "../secrets",
    "a\\b",
    "a/b",
    "",
    "x" * 100
])
def test_invalid_filename_is_rejected(app, title):
    client = app.test_client()
    response = client.get(
        "/reports/example",
        query_string={"title": title}
    )

    assert response.status_code == 400
    assert "X-Marker" not in response.headers
```

Fixture `app` phải được project cung cấp; không mặc định ví dụ là module chạy độc lập. Trường hợp "Baocao" dùng ASCII để kiểm tra happy path. Bài test **Unicode thực** phải thêm filename tiếng Việt phù hợp với validator của sản phẩm, có thể cần điều chỉnh regex vì `\w` không có cùng tập ký tự như mọi title.

Kiểm tra cả `Content-Disposition` **trên wire** và hành vi filename trong browser nếu đây là tính năng download quan trọng.

## 43. Browser test: HTTP headers và tác động thực tế

E2E browser tests hữu ích với:

- `Location`: browser có thật sự đi tới đúng origin/route?
- `Content-Disposition`: browser đề xuất filename nào?
- `Set-Cookie`: thuộc tính cookie và trạng thái phiên hoạt động ra sao?
- `CSP`: browser enforce policy hay chỉ báo lỗi?
- `Content-Type`/`nosniff`: body được browser xử lý theo loại nào?
- `CORS`: preflight/actual requests và credentials theo policy nào?

Ví dụ Playwright TypeScript chỉ đọc response headers của một endpoint local:

```typescript
import { test, expect } from "@playwright/test";

test("download header is built by the server", async ({ request }) => {
  const response = await request.get(
    "http://127.0.0.1:3000/reports/example?title=report"
  );

  expect(response.status()).toBe(200);

  const disposition = response.headers()["content-disposition"];
  expect(disposition).toContain("attachment;");
  expect(disposition).toContain("filename*=");
});
```

Đối với download UI, có thể dùng `page.waitForEvent("download")` và kiểm tra `suggestedFilename()`. Browser có thể tự sanitize tên file theo OS; expected result phải phản ánh behavior mục tiêu, không giả định mọi browser hiển thị y hệt bytes ở header.

**Test chỉ chạy trên local/staging được phép.** Không cần điều hướng tới bất kỳ domain thật nào để xác nhận server không phát header ngoài policy.

## 44. Kiểm thử sau reverse proxy và chuẩn hóa nhiều tầng

Một bộ integration test mạnh nên có các tình huống:

| Tầng | Test | Kỳ vọng |
|---|---|---|
| HTTP request parser | Query có control chars sau URL decode | App từ chối hoặc xử lý đúng schema |
| Application | Custom token có CR/LF | Reject trước khi tạo response header động |
| HTTP library | Header value không hợp lệ | Không phát field ngoài ý định |
| Reverse proxy | H1 response từ app | Header framing đúng sau proxy |
| HTTP/2/3 gateway | Header values và field rules | Không có parser mismatch |
| CDN/cache | Response cho user riêng | Không có cache mixing/poisoning |
| Browser | Content-Disposition UTF-8 | Filename được hiển thị/tải theo contract |
| CORS | Origin ngoài allowlist | Không được cấp đọc dữ liệu ngoài ý định |
| Login redirect | Return target ngoài policy | Không có external Location |
| Error handling | Invalid header input | Không lộ raw input/stack trace vào field/body HTML |
| Log dashboard | Value có newline/markup | Không tạo dòng giả hoặc HTML XSS |
| Upgrade runtime | HTTP library/framework version mới | Regression tests giữ đúng behavior |

**Thực tế không nên gửi raw malformed HTTP requests hoặc payload cạn tài nguyên lên production**. Những test ở mức wire/proxy cần môi trường có kiểm soát và dataset giới hạn.

## 45. False positive và false negative trong header injection testing

### False positive

Một test thấy chuỗi `X-Marker: demo` trong response **body** rồi kết luận đã chèn một response header. Đây là suy luận sai. Cần kiểm tra **parsed header map** hoặc raw HTTP framing, không chỉ text tìm thấy trong body.

Các nhầm lẫn khác:

- Framework log thông báo exception chứa ký hiệu CRLF ở dạng escaped.
- Một header line nằm trong một **ví dụ HTML/code block** của trang.
- Browser DevTools hiển thị một value đã được decoded/normalized theo UI.
- Test harness tự thêm `X-Marker` vào request/response.

### False negative

Một test chỉ dùng `"\r\n"` không thấy field mới, nhưng:

- Hệ thống có **semantic header injection** qua `;`, `,` hoặc URI grammar.
- Controller khác tự ghép headers không qua helper.
- Header bị sửa ở proxy hoặc CDN sau application.
- Input được **decode thêm một lần** ở downstream.
- Header API chặn CRLF nhưng `Location` vẫn open redirect.
- Test chỉ chạy HTTP/2 trong khi một đường HTTP/1.x khác bị lỗi.
- Lỗi chỉ xuất hiện ở file download/login/error handling, không phải endpoint được thử.

Kết luận đúng phải dựa vào **source → sink → serializer → field semantics → client/proxy behavior**.

## 46. Case study: tải báo cáo có tên do người dùng đặt

### 46.1. Bối cảnh

Một ứng dụng cho phép người dùng lưu tên báo cáo bằng tiếng Việt và tải file text. Phiên bản đầu tiên tự dựng:

```javascript
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + report.title + '.txt"'
);
```

`report.title` có thể đến từ database và được người dùng sửa trước đó.

### 46.2. Phân tích vấn đề

1. Một giá trị trong DB **không tự đáng tin** với HTTP header grammar.
2. Quoted parameter được ghép raw, chưa kiểm tra `"`, controls, path hoặc filename length.
3. Unicode chưa có cách serialize ổn định cho các browser/client.
4. Nếu HTTP framework reject invalid chars, endpoint có thể ném lỗi thay vì trả file — vẫn là vấn đề availability/UX.
5. Nếu một tầng khác tự serialize headers, lỗi framing có thể có tác động khác.
6. File download có thể chứa thông tin nhạy cảm; `Cache-Control` và authorization cần được kiểm soát riêng.

### 46.3. Thiết kế cải thiện

```text
Report title trong DB
        |
        v
Server kiểm tra owner/tenant và report access
        |
        v
Title validation + Unicode NFC
        |
        v
Server quyết định extension/content type
        |
        v
Content-Disposition builder:
  fallback filename="download.txt"
  filename*=UTF-8''...
        |
        v
Framework HTTP header serialization
        |
        v
Browser download
```

Nếu report title không hợp lệ theo policy, có thể dùng một **tên mặc định constant do server quyết định** hoặc trả lỗi rõ ràng; không silently strip mọi character và không lấy giá trị raw làm path.

### 46.4. Test hồi quy

| Test | Kỳ vọng |
|---|---|
| `Baocao` | File được tải với tên hợp lệ |
| `Báo cáo` | `filename*` hợp lệ, browser hiển thị Unicode theo hỗ trợ |
| `a"b` | Reject hoặc xử lý qua policy chuyên dụng, không phá parameter |
| `a\r\nb` | Reject, không tạo field mới |
| `a\nb` / `a\rb` | Reject |
| `../secret` hoặc backslash path | Reject theo filename policy |
| Title dài vượt quota | Reject/fallback theo contract |
| Duplicate response fields | Không phát field ngoài thiết kế |
| Download của tenant khác | 403/404 theo authorization, không xuất file |
| Error response | Không có raw title trong HTML/header không encode |
| H1/H2 sau proxy | Header hợp lệ và nhất quán |
| Browser nhiều nền tảng | Filename hợp lý, không lộ đường dẫn |

### 46.5. Bài học

**Đúng SQL parameterization khi lưu title không đảm bảo đúng HTTP header encoding lúc tải file.** Mỗi lần dữ liệu đi qua parser mới, phải áp **field-specific serialization**, validation và kiểm soát quyền tại nơi sử dụng.

## 47. Những hiểu nhầm thường gặp

### "Đã xóa CRLF thì header nào cũng an toàn"

Không. `Location` còn URL policy, `CSP` còn directive grammar, `Set-Cookie` còn cookie attributes, `Content-Disposition` còn quote/Unicode/path và `Cache-Control` còn caching semantics.

### "HTML escape là cách encode headers"

Không. HTML entities thuộc HTML parser. Header fields cần grammar/serializer riêng.

### "Percent encoding toàn bộ string là đủ"

Không. Percent encoding có nghĩa theo URL/extended parameter grammar cụ thể. Nó không xác minh một destination hay thay đổi quyền.

### "HTTP/2 không dùng CRLF nên không có header injection"

Không. Field validity, semantic injection và proxy conversion vẫn cần đánh giá. H1/H2/H3 có wire representation khác nhau nhưng application header policy vẫn quan trọng.

### "Node/Spring/Flask tự chặn newline nên không cần validation"

Không. Runtime có thể reject control chars nhưng vẫn nhận những giá trị **hợp lệ về byte, sai về ngữ nghĩa**; đồng thời code có thể dùng proxy/low-level library khác.

### "Tên file tải xuống chỉ là giao diện, không liên quan security"

Không. `Content-Disposition` cần serialization đúng, filename policy, extension/media type và không được biến filename thành filesystem path ngoài ý định.

### "Set-Cookie có thể gộp như header list thường"

Không. Nhiều `Set-Cookie` field cần giữ semantics riêng, không gộp bằng dấu phẩy như một số list fields.

### "Đã lưu dữ liệu bằng prepared statement thì an toàn cho header"

Không. Dữ liệu lưu từ user vẫn chưa đáng tin đối với HTTP serializer; kiểm soát lại tại sink.

### "Một marker trong response chứng minh response splitting"

Không. Phải quan sát marker như **field thực trên wire hoặc parsed header map**, không phải text trong body/log.

### "Tắt network giúp tránh header injection"

Không. Header injection chủ yếu là trust boundary **data → HTTP metadata**, không cần network ngoài đích của ứng dụng. Network policy chỉ là lớp giảm tác động khác.

### "Log injection và header injection cùng một cách sửa"

Không hoàn toàn. Header value thường reject controls; log có thể cần structured escaping để bảo toàn dấu vết mà không cho chúng tạo log lines giả.

## 48. Quy trình review codebase

1. **Inventory header sinks**: `setHeader`, `res.set`, `addHeader`, cookie APIs, redirect APIs, response builders, reverse proxy rules.
2. **Inventory sources**: query/path/body, upload filename, database, queue, API integrations, HTTP request headers, logs và agent/tool output.
3. **Xác định field names** có do code/allowlist chọn không.
4. **Gắn field-specific contract**: enum, URI, cookie, filename, CSP, Content-Type, integer, structured list...
5. **Loại raw concatenation** của header line/value, thay bằng typed builders hoặc framework APIs.
6. **Reject controls** và giới hạn kích thước tại ngay đường đưa vào field.
7. **Kiểm tra URL policies** cho Location, Link, Refresh, Host-derived URLs và CSP sources.
8. **Kiểm tra Cookie/CORS/cache/security policies**, không để caller tự cấp quyền.
9. **Kiểm tra Content-Disposition** với Unicode, quote, path, extension và browser compatibility.
10. **Kiểm tra status/method/body semantics** khi redirect, không chuyển sensitive POST body ngoài ý định.
11. **Đánh giá các bước decode/normalize**, đảm bảo validate giá trị thực đưa vào sink.
12. **Đánh giá H1/H2/H3 và proxy/CDN behavior**, nhất là rewrites và duplicated fields.
13. **Thêm unit/integration/browser regression tests**, theo field và flow thực.
14. **Kiểm tra error paths** không phản chiếu raw input vào header, HTML, log hoặc email.
15. **Đo resource limits**, headers quá lớn, số cookie, số redirects và concurrency.
16. **Review khi nâng framework/runtime/proxy**, không suy mọi default giữ nguyên.

Đối với code review tự động, tìm chuỗi `setHeader`/`Content-Disposition`/`Location` chỉ là bước đầu; cần **taint analysis từ source tới value thực**, kể cả helper trông có tên "safe".

## 49. Checklist triển khai Header encoding

- [ ] Đã phân biệt **header name**, **field-value syntax** và **wire framing**.
- [ ] Không tự ghép `Field: value\r\n` bằng string để tạo HTTP response.
- [ ] Tên header được code/allowlist quyết định; không do caller tự chọn tùy ý.
- [ ] Dữ liệu trước khi set header được kiểm tra **kiểu, độ dài, controls và semantics**.
- [ ] Reject CR, LF, NUL và các controls ngoài policy; không chỉ tìm chuỗi hiển thị `"\\r\\n"`.
- [ ] Không dùng HTML escape hoặc URL encoding như "header sanitizer" chung.
- [ ] Không xóa newline âm thầm rồi tiếp tục với dữ liệu ngoài contract.
- [ ] Header token/enum được validate bằng grammar/allowlist rõ.
- [ ] `Content-Disposition` dùng builder/serializer hỗ trợ quoted filename, Unicode và `filename*`.
- [ ] Không để filename trở thành filesystem path hoặc quyết định extension nguy hiểm.
- [ ] `Location` nhận route ID/đích cấu hình, hoặc URI sau khi parse và kiểm tra origin/path.
- [ ] `Set-Cookie` dùng cookie API với `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain` policy.
- [ ] Không tự ghép nhiều `Set-Cookie` thành một comma-separated field.
- [ ] `Content-Type` được server xác định và dùng `nosniff` khi thích hợp.
- [ ] `Cache-Control`/`Vary` được xác định bởi chính sách cache và quyền dữ liệu.
- [ ] CSP directives và CORS allowed origins không bị request ghi đè ngoài policy.
- [ ] Header `Link` và URL-bearing fields được dựng từ trusted URLs hoặc allowlist.
- [ ] Không tin `Host`/`X-Forwarded-*` từ client mà chưa có proxy trust policy.
- [ ] Không đặt credentials/tokens/raw PII vào response headers hoặc logs ngoài yêu cầu.
- [ ] HTTP/1.x và HTTP/2/3/proxy conversion được kiểm thử với field validity thực.
- [ ] Có giới hạn tổng header size, field length, số fields và cookie count.
- [ ] Unit tests bao gồm CR, LF, CRLF, NUL, controls, Unicode, quote, semicolon và sai kiểu.
- [ ] Integration tests kiểm tra exact headers/status và không có field ngoài ý định.
- [ ] Browser tests xác minh filename, cookie, CSP, CORS và redirect theo chức năng.
- [ ] Error responses không in raw input vào HTML/header và không lộ parser exception.
- [ ] Log viewer xử lý escaped/structured input để tránh log forging và HTML XSS.
- [ ] Có regression tests khi thay HTTP library, reverse proxy/CDN hoặc cấu hình protocol.
- [ ] Những thay đổi security/cache/cookie policies phải được review như thay đổi quyền.

## 50. Liên hệ các nhóm injection khác

Header encoding là một ví dụ về việc **dữ liệu không tin cậy bị interpreter hoặc grammar nhận làm cú pháp điều khiển**. Kỹ thuật phòng vệ phải đúng ngữ cảnh:

| Nhóm | Sink/parser | Phòng vệ trọng tâm |
|---|---|---|
| **Header/CRLF injection** | HTTP field framing và field grammar | Reject controls, typed fields, header serializers |
| **Open redirect** | `Location`/navigation URL | Route ID, URL parse, origin/path allowlist |
| **XSS / HTML injection** | Browser HTML/JS/DOM | Contextual output encoding, safe DOM APIs |
| **SQL injection** | Database SQL parser | Prepared statements, bind values |
| **NoSQL injection** | Filter/update operators | Schema/DSL allowlist |
| **OS command injection** | Shell command parser | Không ghép shell, dùng executable/argv |
| **Argument injection** | CLI option grammar | Allowlist options, validate operands |
| **LDAP injection** | LDAP filter/DN grammar | Filter arguments, DN builder |
| **XPath/XQuery injection** | XML expression evaluator | Variable binding, query templates |
| **Template injection/SSTI** | Server template engine | Template source tin cậy, context data |
| **XML/XXE** | XML entity/DTD processor | Reject DTD/external entities, resource limits |
| **Prompt injection** | LLM/agent/tool orchestration | Source separation, tool schema, authorization |

Một request string có thể đi qua **URL parser**, **HTTP header serializer**, **browser HTML parser** và **application logs** trong cùng flow. Mỗi parser có **rules/permissions khác nhau**. Đúng ở một sink không tự đảm bảo an toàn ở sink tiếp theo.

## 51. Tổng kết

**Header encoding** trong ứng dụng web là việc giữ ranh giới rõ ràng giữa **HTTP metadata do ứng dụng kiểm soát** và **dữ liệu chưa tin cậy**. CR/LF đặc biệt quan trọng đối với cách trình bày header lines trong HTTP/1.x và những hệ thống có thể serialize không đúng; nhưng chỉ chặn CRLF **không đủ** nếu field value vẫn cho phép caller thay đổi ngữ nghĩa của cookie, redirect, CSP, CORS hoặc cache policy.

Thứ tự phòng vệ nên là: **định nghĩa hợp đồng cho từng field → validate kiểu/kích thước/control chars → dựng giá trị theo grammar bằng API chuyên dụng → để HTTP framework serialize → kiểm tra qua proxy/client thực tế**. Với tên file Unicode, dùng cơ chế `Content-Disposition`/`filename*` đúng chuẩn; với Location dùng URL/route policy; với Set-Cookie dùng cookie API.

Kiểm thử cần chứng minh **không có field ngoài ý định, không có đổi quyền/caching/navigation ngoài policy, giá trị hợp lệ vẫn được xử lý đúng và lỗi bị từ chối an toàn**. Đó là cách xử lý Header encoding như một phần của phòng ngừa injection theo ngữ cảnh, không phải như một phép thay thế ký tự đơn lẻ.
