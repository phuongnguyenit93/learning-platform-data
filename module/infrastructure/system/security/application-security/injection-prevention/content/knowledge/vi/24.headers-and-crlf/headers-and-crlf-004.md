# Header value validation — kiểm soát giá trị HTTP header trước CRLF và header injection

> **Chương:** Header và CRLF  
> **Bài học:** Header value validation  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **tên header**, **giá trị header**, **HTTP message framing**, và ranh giới dữ liệu–cú pháp dẫn tới **CRLF injection / HTTP response splitting**.
2. Hiểu vì sao **CR** (`\r`, U+000D) và **LF** (`\n`, U+000A) trong header value là rủi ro cú pháp, nhưng chặn CR/LF **không đủ** để bảo vệ mọi loại header.
3. Thiết kế **validation theo từng header**: kiểm tra kiểu, ký tự điều khiển, chiều dài, cấu trúc chuẩn, enum, URL/origin, cookie và dữ liệu filename.
4. Dùng **API header có cấu trúc** của framework thay vì nối chuỗi phản hồi HTTP hoặc tự viết escaping cho mọi ngữ cảnh.
5. Nhận diện nguồn dữ liệu ít tin cậy từ request, database, queue, upstream service, proxy và log; biết vì sao dữ liệu đã lưu vẫn cần kiểm tra tại sink.
6. Triển khai ví dụ với **Node.js/Express, Python/Starlette, Java Servlet, Go net/http, ASP.NET Core**.
7. Phân biệt kiểm tra header value với **HTTP request smuggling, HTTP/2 header rules, open redirect, cache poisoning, CORS, CSP và email header injection**.
8. Viết unit và integration test xác nhận giá trị ngoài hợp đồng bị từ chối, header không bị tách/thay, response đúng semantics và thông tin nhạy cảm không rò rỉ.

## 1. Header value là gì?

HTTP message chứa các **header fields** mô tả metadata của request hoặc response.

Ví dụ minh họa một HTTP/1.1 response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store
X-Request-Id: req-481

Báo cáo đã sẵn sàng.
```

Một field gồm:

- **Field name:** `Content-Type`, `Cache-Control`, `X-Request-Id`.
- **Dấu phân cách:** dấu hai chấm `:` ở cú pháp HTTP/1.1.
- **Field value:** `text/plain; charset=utf-8`, `no-store`, `req-481`.
- **Message framing:** kết thúc mỗi dòng header và ranh giới headers–body do HTTP protocol quy định.

Mỗi header value được giải thích theo **ngữ nghĩa riêng**: `Location` chứa URI reference; `Set-Cookie` mang cookie attributes; `Content-Disposition` có parameters; `Access-Control-Allow-Origin` có origin; `Content-Security-Policy` là chính sách về nguồn tài nguyên.

Vì vậy, **một chuỗi hợp lệ về mặt ký tự chưa chắc hợp lệ về mặt header semantics**.

## 2. CRLF trong HTTP/1.1: dữ liệu có thể thành cú pháp protocol

Trong mô hình HTTP/1.1, chuỗi byte `CRLF` kết thúc một dòng. Một dòng trống tiếp theo ngăn cách header section và message body.

```text
Header-Name: header-value\r\n
Other-Header: another-value\r\n
\r\n
body
```

Nếu ứng dụng/stack **tạo raw HTTP bytes bằng cách nối input** mà không kiểm tra, các ký tự điều khiển có thể làm parser ở phía nhận coi **một phần giá trị** là **header mới** hoặc phần sau ranh giới body.

Ví dụ anti-pattern:

```javascript
// PSEUDOCODE KHÔNG AN TOÀN: không được tự xây HTTP response
// bằng cách nối chuỗi untrusted vào header lines.
const responseBytes =
  "HTTP/1.1 200 OK\r\n" +
  "X-Display-Name: " + userDisplayName + "\r\n" +
  "Content-Type: text/plain\r\n\r\n" +
  "OK";
```

Nếu `userDisplayName` chứa CR/LF, cấu trúc wire message có thể không còn như developer dự định. Trong các framework hiện đại, API server thường **từ chối newline trong header values**, nhưng không thể giả định mọi proxy/legacy component hay code tạo protocol thủ công có cùng mức bảo vệ.

### Thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **CRLF injection** | Ký tự xuống dòng không tin cậy bị sử dụng để thay đổi cấu trúc protocol/text format |
| **HTTP response splitting** | Response có thể bị diễn giải như nhiều phần/header/body ngoài ý định |
| **HTTP header injection** | Ghi hoặc thay đổi header ngoài quyền, qua CRLF hoặc lỗi xử lý khác |
| **Log injection/forging** | CR/LF làm giả dòng/sự kiện log |
| **Email header injection** | CR/LF trong MIME/mail headers; sink khác với HTTP |
| **HTTP request smuggling** | Không thống nhất cách nhiều hop phân định request; không đồng nhất với CRLF trong app header |

**Đây là rủi ro tại ranh giới cú pháp**, không phải mọi trường hợp có dấu xuống dòng trong text đều là lỗ hổng. Newline có thể là dữ liệu hợp lệ trong **body** hoặc text area; nhưng nó **không thuộc contract của một header value text đơn dòng**.

## 3. Source → transformation → header sink

```mermaid
flowchart TD
    A[URL / form / JSON / DB / proxy / job] --> B[Untrusted value]
    B --> C[Decode / normalize / format / map]
    C --> D{Header value được tạo thế nào?}
    D -->|Nối raw HTTP lines| E[CRLF có thể đổi message framing]
    D -->|Header API + schema| F[Giá trị đã kiểm tra]
    F --> G[Header-specific policy]
    G --> H[Framework serialization]
    H --> I[Proxy / browser / client nhận response]
    E --> J[Injection / cache / response confusion]
```

Một vài nguồn hay bị đánh giá thấp:

- `filename` tải xuống lấy từ tên file đã lưu.
- `next`, `returnTo` hoặc `redirectUrl` từ URL/query.
- Display name, title, locale và custom label lấy từ database.
- `Origin`, `Host`, `Referer`, `X-Forwarded-*` từ request/proxy.
- Metadata nhận từ đối tác, webhook, queue, message broker.
- `X-Correlation-Id` do client cung cấp.
- Cấu hình quản trị được nhập ở CMS hoặc dashboard.
- Giá trị do AI tool hay automation đề xuất.

**Đã lưu trong database không đồng nghĩa được cấp quyền ghi header.** Input có thể vô hại trong JSON/body nhưng nguy hiểm khi worker dùng lại làm header value.

## 4. Header names và header values là hai vấn đề khác nhau

Một số API cho phép ứng dụng đặt cả **tên** lẫn **giá trị** header:

```javascript
res.setHeader(headerName, headerValue);
```

Với tên, HTTP field name sử dụng cú pháp **token**, không phải arbitrary Unicode/string. Với giá trị, còn phải kiểm tra field-specific grammar.

**Khuyến nghị:**

- **Tên header** là hằng số hoặc key thuộc registry do server quản lý.
- **Giá trị** được validate theo semantics của tên đó.
- Không cho client chọn raw `headerName` để ghi tùy ý các header đặc quyền như `Set-Cookie`, `Location`, `Content-Security-Policy` hoặc `Content-Length`.
- Không tự thêm prefix `X-` rồi cho rằng tên đó an toàn: có thể tạo conflicts, metadata bẩn hoặc bề mặt proxy-specific behavior.
- Không cho client ghi header hop-by-hop hoặc các header điều khiển message framing.

### Tên cố định tốt hơn tên từ input

```javascript
// Đúng: tên được app chọn; giá trị có policy.
res.setHeader("X-Report-Label", validatedLabel);

// Không nên: client quyết định tên lẫn giá trị.
res.setHeader(req.body.headerName, req.body.headerValue);
```

Một generic API “đặt header bất kỳ” cần xem như chức năng đặc quyền, với allowlist và policy theo field, không phải một tiện ích vô hại.

## 5. Syntax validity khác semantic validity

Hãy xét ba header values:

```text
X-Request-Id: req-481
Location: https://external.example.test/
Access-Control-Allow-Origin: *
```

Cả ba có thể là giá trị một dòng, không chứa CR/LF. Nhưng:

- `req-481` có thuộc định dạng request ID và kích thước mong muốn không?
- URL chuyển hướng có được phép đưa user ra ngoài origin không?
- `*` có phù hợp chính sách CORS của response đó không, đặc biệt khi dùng credentials?

**Header value validation gồm hai tầng:**

1. **Cú pháp giao thức:** kiểu, độ dài, không có CR/LF/điều khiển cấm, serialization đúng.
2. **Ngữ nghĩa theo field:** kiểu cấu trúc (URI, token list, parameter, date, cookie, origin), phạm vi cho phép và tác động nghiệp vụ.

Không dừng ở “framework không ném exception khi set header”. Framework có thể chấp nhận một URL hoàn toàn ngoài business policy hoặc một CORS origin quá rộng.

## 6. Ký tự nào cần kiểm tra?

HTTP field values có syntax quy định bởi các RFC HTTP tương ứng. Ở mức HTTP/1.1, có các nhóm như **visible ASCII**, dấu cách, một số ngữ cảnh cho tab và octet mở rộng; nhưng **không được tùy tiện chứa raw CR/LF làm delimiter của field**. HTTP/2 và HTTP/3 có encoding/framing khác, đồng thời áp các giới hạn field hợp lệ.

Với một **custom one-line application label**, bạn có thể chọn chính sách **nghiêm hơn giao thức**:

- Chỉ ký tự ASCII có thể in trong khoảng `0x20–0x7E`.
- Không CR, LF, NUL, DEL hoặc control characters.
- Có giới hạn độ dài, ví dụ tối đa 120 ký tự.
- Không cho line separators hoặc dạng Unicode mơ hồ.
- Có grammar nghiệp vụ riêng, ví dụ `[A-Za-z0-9._-]` nếu thực sự là ID.
- Không tự chuyển Unicode tùy ý thành Latin-1 hay encode nhiều lần.

### Ví dụ regex chỉ cho request ID

```text
^req-[A-Za-z0-9_-]{1,64}$
```

Đây là **allowlist định dạng của một field cụ thể**, không phải regex tổng quát có thể dùng cho `Content-Disposition` hoặc `Location`.

### Vì sao nghiêm ngặt hơn chuẩn có thể hợp lý?

HTTP có thể cho phép một số byte/ký tự trong field value nhưng business **không cần**. Một ID chỉ nên là một token ổn định; việc cho phép tab, emoji hoặc chuỗi chưa mã hóa chỉ làm tăng khác biệt parser/log/encoding. Tuy nhiên, đừng vô tình áp ASCII-only cho một field cần tiêu chuẩn mã hóa quốc tế riêng: khi đó phải dùng **serializer đúng chuẩn của field**.

## 7. CR, LF và các control characters khác

| Giá trị trong chuỗi ứng dụng | Ý nghĩa | Với one-line header value |
| --- | --- | --- |
| `\r` (U+000D) | Carriage return | Từ chối |
| `\n` (U+000A) | Line feed | Từ chối |
| `\r\n` | Kết hợp kết thúc dòng HTTP/1.1 | Từ chối |
| `\0` (U+0000) | NUL | Từ chối |
| `\t` (U+0009) | Horizontal tab | Thường từ chối theo profile strict của app |
| Các C0 controls | Ký tự điều khiển khác | Từ chối với label/token |
| U+007F | DEL | Từ chối |
| U+2028/U+2029 | Unicode line/paragraph separators | Không phải raw CRLF, nhưng nên cân nhắc chặn trong field text hẹp |
| Visible ASCII | Ký tự in được | Có thể chấp nhận theo grammar field |

**Không đánh đồng Unicode U+2028 với byte CRLF của HTTP.** Những ký tự này có tác động riêng khi đi qua JavaScript, JSON, log hoặc các lớp xử lý Unicode. Profile ứng dụng có thể chặn để tránh nhập nhằng, nhưng lý do kỹ thuật khác với HTTP/1.1 line termination.

**Một số framework từ chối newline khi set header;** một số thành phần có thể sanitize hoặc bỏ header lỗi. Đừng dựa vào việc lặng lẽ sửa vì input sai vẫn có thể qua các thành phần khác.

## 8. Reject, không “strip CRLF rồi dùng tiếp”

Anti-pattern:

```javascript
// Không nên: thay nội dung người dùng và tiếp tục
// như thể dữ liệu gốc hợp lệ.
const cleaned = untrusted.replace(/[\r\n]/g, "");
res.setHeader("X-Report-Label", cleaned);
```

Vấn đề của chiến lược strip:

1. Biến input sai thành một giá trị **khác** mà business không xét duyệt.
2. Có thể gây nhầm định danh, chữ ký, cache key hoặc audit.
3. Không xử lý semantics riêng của `Location`, `Set-Cookie` hay `Content-Disposition`.
4. Dễ che một attempt injection trong telemetry.
5. Tạo khác biệt giữa service nhận raw input và service nhận sanitized string.

**Ưu tiên fail closed:** Nếu header value không thuộc contract, trả lỗi input hoặc sử dụng **một giá trị server-owned mặc định** được thiết kế rõ. Không sử dụng chuỗi đã lọc cho chức năng nhạy cảm nếu người dùng cần biết dữ liệu của họ không hợp lệ.

### Exception hợp lệ: chuẩn hóa có đặc tả

Có thể có business rule chủ đích như trim khoảng trắng đầu/cuối cho display label. Nếu chuẩn hóa, phải:

- Xác định rõ trước/sau validation.
- Không sửa âm thầm các ký tự điều khiển nguy hiểm.
- Không tạo ra khả năng một verifier và một consumer hiểu **khác nhau**.
- Kiểm tra lại canonical value trước sink.

**Reject control characters** thường dễ review hơn “strip rồi gửi” ở HTTP headers.

## 9. Không có một hàm “escapeHeader()” cho mọi trường

Một số người viết:

```javascript
function escapeHeader(value) {
  return encodeURIComponent(value);
}
```

Nhưng URL percent encoding không phải **header field serialization** chung. Nó có thể biến `Content-Disposition` filename thành chuỗi khác, làm sai `Location`, tạo invalid `Set-Cookie` hoặc che lỗi CORS.

Ngược lại:

```javascript
function escapeHeader(value) {
  return value.replaceAll("\n", "%0A");
}
```

cũng không đảm bảo an toàn: nó chỉ thay một ký tự, vẫn còn CR, encoding chồng và các lỗi semantics khác.

**Phương pháp đúng là field-specific:**

| Field | Hướng tiếp cận |
| --- | --- |
| `X-Request-Id` | Token grammar nghiêm ngặt hoặc server-generated ID |
| `Location` | Route key, validated URL parser và origin policy |
| `Content-Disposition` | Builder chuẩn cho disposition + filename parameters |
| `Set-Cookie` | Cookie API có cấu trúc; flags và policy |
| `Content-Type` | Enum/constant cho media type và charset |
| `Access-Control-Allow-Origin` | Origin parser + allowlist và credentials policy |
| `Content-Security-Policy` | Chính sách do server sở hữu, dynamic nonce được tạo an toàn |
| `Cache-Control` | Chọn policy constant theo loại dữ liệu |
| `WWW-Authenticate` | Auth framework/builder, không raw string từ client |

**Đừng dùng URL encoding thay CRLF validation và đừng dùng HTML encoding cho raw HTTP headers.** Encode theo ngữ cảnh đúng, và thường nên **không nhận raw header value từ client**.

## 10. Header values từ URL, database và proxy vẫn không tin cậy

Một client có thể gửi:

```json
{
  "reportLabel": "Báo cáo tháng 11"
}
```

Trong response body JSON, chuỗi này là dữ liệu bình thường. Nhưng nếu dùng làm `X-Report-Label`, cần xác định **có nên gửi trường Unicode bằng custom header hay không**, cấu trúc mã hóa nào được chấp nhận và liệu framework/client xử lý thống nhất.

Một tên file đã lưu trong database cũng có thể được đặt vào `Content-Disposition` nhiều tháng sau. Không thể bỏ validation chỉ vì nguồn gần nhất là DB.

Một proxy có thể đưa `X-Forwarded-Host` hoặc `Forwarded` vào request. Những giá trị đó **không mặc nhiên đáng tin** khi request có thể đến trực tiếp từ Internet hoặc proxy configuration không chặn headers giả mạo.

**Nguồn tin cậy về identity/origin** thường là ngữ cảnh đã được middleware hoặc trusted proxy thiết lập, không phải một string header tự do do client gửi.

## 11. Cách thiết kế header value theo loại dữ liệu

Trước khi code, hãy xác định cho mỗi field:

1. **Ai tạo giá trị?** Server, người dùng, đối tác hay proxy?
2. **Business có cần đưa nó vào header?** Có thể dùng JSON body hoặc ID thay thế?
3. **Kiểu đúng là gì?** Token, URL, media type, cookie, filename, origin, date?
4. **Ký tự/tập giá trị hợp lệ?** Enum, ASCII token, percent-encoded parameter, URL parser?
5. **Giới hạn kích thước?** Bao nhiêu ký tự/byte và tại sao?
6. **Có side effect?** Redirect, cache policy, cookie mutation, CORS, tải file?
7. **Có dữ liệu nhạy cảm?** Token, user ID, filename riêng hoặc URL có chữ ký?
8. **Thành phần nào serialize?** Framework, reverse proxy, CDN hay code raw protocol?
9. **Có hop trung gian?** HTTP/1.1 ↔ HTTP/2, CDN, load balancer?
10. **Test nào xác nhận output thực tế?** Unit + integration ở edge/proxy.

Một tài liệu API/contract ngắn cho từng header được công bố sẽ giúp reviewer không phải đoán policy từ regex nằm rải rác trong code.

## 12. Node.js: core HTTP API và kiểm tra giá trị

Trong Node.js, `http.ServerResponse.setHeader` cung cấp API đặt header. Runtime kiểm tra những tên/giá trị không hợp lệ, bao gồm CR/LF trong những phiên bản hiện đại.

Tuy vậy, ứng dụng nên validate **trước** khi gọi để có error handling, giới hạn business và test nhất quán.

```javascript
import http from "node:http";

const REQUEST_ID = /^req-[A-Za-z0-9_-]{1,64}$/;

function validateRequestId(value) {
  if (typeof value !== "string" || !REQUEST_ID.test(value)) {
    throw new TypeError("Request ID không hợp lệ");
  }
  return value;
}

const server = http.createServer((req, res) => {
  // Trong ứng dụng thật, thường nên tạo ID tin cậy ở middleware.
  const requestId = "req-481";

  res.setHeader("X-Request-Id", validateRequestId(requestId));
  res.setHeader("Content-Type", "text/plain; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.statusCode = 200;
  res.end("OK");
});
```

**Tại sao regex ở đây có ích?** Vì `X-Request-Id` có contract dạng token. Nó **không** là validator cho mọi header hoặc một cách encoding filename.

### Nếu header value bị từ chối?

```javascript
try {
  const safeId = validateRequestId(untrustedRequestId);
  res.setHeader("X-Request-Id", safeId);
} catch {
  // Hoặc tạo một ID server-owned, hoặc trả lỗi rõ ràng.
  // Không strip CRLF rồi tiếp tục sử dụng raw value.
  res.statusCode = 400;
  res.end("Invalid request metadata");
}
```

Đây là minh họa. Trong code sản xuất, cần quyết định nguồn ID có phải caller-controlled hay server-generated, tránh gửi response hai lần, và không đưa raw exception ra client.

**Một header field đúng cú pháp có thể vẫn sai policy**: chẳng hạn `Cache-Control: public` trên dữ liệu riêng tư hoặc `Location` trỏ host ngoài quyền.

## 13. Express: đặt header bằng API, không tự nối raw HTTP

Express cung cấp `res.set`/`res.header` và các API cấp cao hơn.

```javascript
import express from "express";
import crypto from "node:crypto";

const app = express();

app.get("/health", (req, res) => {
  const requestId = "req-" + crypto.randomUUID();

  res.set("X-Request-Id", requestId);
  res.set("Cache-Control", "no-store");
  res.type("text").send("OK");
});
```

Ở đây `requestId` được server tạo; chúng ta không cần cho client viết một header tùy ý.

### Cảnh báo với helper wrapper

Một wrapper tự viết như:

```javascript
// KHÔNG AN TOÀN về policy, dù framework có thể chặn newline.
function echoHeader(req, res) {
  res.set(req.query.name, req.query.value);
}
```

cho client điều khiển **tên** và **nội dung** của header. Dù Node chặn ký tự điều khiển, client vẫn có thể yêu cầu những header hợp lệ về cú pháp nhưng gây sai nghiệp vụ.

**Chính sách tốt hơn:** endpoint định nghĩa rõ header nào được trả, giá trị lấy từ đâu, enum/typed builder nào áp dụng. Framework là lớp cưỡng chế syntax cuối, không thay authorization và semantics.

## 14. Python/Starlette: validate trước khi gán header

Với Starlette hoặc framework ASGI có API response headers:

```python
import re
from starlette.responses import PlainTextResponse

REQUEST_ID_PATTERN = re.compile(r"req-[A-Za-z0-9_-]{1,64}\Z")

def validate_request_id(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Request ID sai kiểu")
    if REQUEST_ID_PATTERN.fullmatch(value) is None:
        raise ValueError("Request ID không hợp lệ")
    return value

def build_response(request_id: str):
    safe_id = validate_request_id(request_id)

    response = PlainTextResponse("OK", status_code=200)
    response.headers["X-Request-Id"] = safe_id
    response.headers["Cache-Control"] = "no-store"
    return response
```

Khi trả filename hoặc URL, không dùng validator ID này. Starlette và các server ASGI có những quy tắc encoding/validation khác nhau; **không dựa vào exception của server cuối** như chính sách đầu tiên.

### Một header ASCII-only là một hợp đồng có chủ đích

`X-Request-Id` ở ví dụ chỉ chứa ASCII token. Nếu ứng dụng cần hiển thị **tên người dùng Unicode**, tốt hơn đặt tên vào **body JSON/HTML được encode theo sink**, thay vì cố gán raw Unicode vào custom HTTP header.

Nếu thực sự cần truyền tham số filename quốc tế hoặc metadata HTTP có cú pháp riêng, dùng RFC/framework formatter phù hợp; không tự đổi Unicode thành bytes một cách tùy tiện.

## 15. Java Servlet: field name cố định, value có schema

Ví dụ với Jakarta Servlet:

```java
import jakarta.servlet.http.HttpServletResponse;
import java.util.regex.Pattern;

public final class ResponseMetadata {
    private static final Pattern REQUEST_ID =
        Pattern.compile("req-[A-Za-z0-9_-]{1,64}");

    public static void addRequestId(
            HttpServletResponse response,
            String requestId) {
        if (requestId == null ||
                !REQUEST_ID.matcher(requestId).matches()) {
            throw new IllegalArgumentException("Request ID không hợp lệ");
        }

        response.setHeader("X-Request-Id", requestId);
        response.setHeader("Cache-Control", "no-store");
    }
}
```

Một servlet container hiện đại thường kiểm tra/sanitize những header values không hợp lệ ở tầng ghi wire, nhưng cách phản ứng có thể khác theo container và version. Đừng bỏ qua validation ở ứng dụng hoặc test trên một container rồi suy rộng sang tất cả.

**Nếu server hỗ trợ HTTP/2**, container có thể chuyển field names thành lowercase theo yêu cầu protocol. Code không nên dựa vào cách viết hoa–thường của header name để xác định danh tính field.

Đối với `Content-Disposition`, `Set-Cookie` hoặc security headers, ưu tiên **framework builders** và constants thay vì gán raw values từ input.

## 16. Go net/http: Header.Set và typed values

Go cung cấp `http.Header` với `Set`, `Add` và các API cấp cao như `http.SetCookie`.

```go
package api

import (
    "net/http"
    "regexp"
)

var requestIdPattern =
    regexp.MustCompile("^req-[A-Za-z0-9_-]{1,64}$")

func writeStatus(w http.ResponseWriter, requestID string) {
    if !requestIdPattern.MatchString(requestID) {
        http.Error(w, "Invalid request metadata", http.StatusBadRequest)
        return
    }

    w.Header().Set("X-Request-Id", requestID)
    w.Header().Set("Cache-Control", "no-store")
    w.Header().Set("Content-Type", "text/plain; charset=utf-8")
    w.WriteHeader(http.StatusOK)
    _, _ = w.Write([]byte("OK"))
}
```

**Không nên** chỉ nghĩ rằng `Header.Set` sẽ thay bạn kiểm tra mọi semantics. Ngay cả khi `net/http` có kiểm soát header serialization, các giá trị như URL redirect, CORS origin hoặc cookie attributes vẫn cần chính sách riêng.

### Tránh `Header.Add` trên header có semantics đặc biệt

`Add` có thể tạo nhiều giá trị cho cùng một field. Một số header chấp nhận kết hợp dạng list, nhưng **không phải mọi header đều được phép gộp bằng dấu phẩy**. Đặc biệt, `Set-Cookie` có quy tắc nhiều field line riêng. Chọn API có cấu trúc theo field và không tự gộp các header values không rõ semantics.

## 17. ASP.NET Core: cấu trúc và phân quyền

Một ví dụ minimal API C# đặt custom header token:

```csharp
using System.Text.RegularExpressions;

var app = WebApplication.Create(args);

app.MapGet("/status", (HttpContext context) =>
{
    string requestId = "req-481";

    if (!Regex.IsMatch(
            requestId,
            @"\Areq-[A-Za-z0-9_-]{1,64}\z",
            RegexOptions.CultureInvariant))
    {
        return Results.BadRequest("Invalid request metadata");
    }

    context.Response.Headers["X-Request-Id"] = requestId;
    context.Response.Headers["Cache-Control"] = "no-store";

    return Results.Text("OK");
});

app.Run();
```

Đây là ví dụ validation trước khi gán. Với một ứng dụng thật, cần dùng middleware tạo/truyền request ID an toàn, bảo đảm không bị client spoof khi nó được dùng để tương quan log, trace hoặc điều tra sự cố.

Các typed APIs liên quan tới cookie, redirect, file responses và CSP middleware thường thích hợp hơn tự gán chuỗi. **ASPNET/HTTP server có thể từ chối newline ở tầng serialization**, nhưng không nên để semantics phụ thuộc vào hành vi ngầm của framework.

## 18. Content-Disposition: filename không phải một chuỗi header tự do

`Content-Disposition` thường được dùng để thông báo nội dung inline hoặc attachment, và có tham số `filename`.

```http
Content-Disposition: attachment; filename="report-2026.csv"
```

Một anti-pattern:

```javascript
// KHÔNG AN TOÀN: filename được ghép vào cú pháp của header.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + untrustedFilename + '"'
);
```

Ngoài CR/LF, `filename` có thể chứa dấu nháy, backslash, semicolon, ký tự Unicode, path separators hoặc tên file không phù hợp. Không thể giải quyết bằng cách chặn `\n` rồi nối chuỗi.

### Hướng đúng

1. Tên file dùng cho tải xuống phải do server xây hoặc được validate theo **filename policy**.
2. Không dùng raw đường dẫn do client cung cấp làm tên file và đường dẫn filesystem cùng lúc.
3. Dùng **API Content-Disposition formatter** của framework, có hỗ trợ quote/escaping và `filename*` khi cần.
4. Giới hạn chiều dài, ký tự điều khiển và những tên file/extension không được phép.
5. Tên file hiển thị không phải quyền truy cập file: server vẫn phải kiểm tra authorization.
6. Gửi `Content-Type` và `X-Content-Type-Options: nosniff` theo loại dữ liệu/chính sách.

Ví dụ Express với API framework:

```javascript
function sendCsvReport(res, csvBuffer) {
  // Tên do server sở hữu, không lấy raw input.
  res.attachment("report-2026.csv");
  res.set("Cache-Control", "private, no-store");
  res.send(csvBuffer);
}
```

`res.attachment` sử dụng logic xử lý disposition của framework thay vì tự viết chuỗi header. Nếu tên file đến từ user, phải dùng quy trình sanitize/validate **filename** trước, và không dùng nó làm filesystem path.

## 19. Content-Disposition quốc tế hóa: filename và filename*

Một tên file Unicode có thể cần cơ chế parameter encoding phù hợp với HTTP, ví dụ `filename*` theo các RFC liên quan.

Mẫu khái niệm:

```http
Content-Disposition: attachment; filename="report.csv"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.csv
```

Đây là ví dụ định dạng của một header, **không phải khuyến nghị tự nối phần `filename*` bằng code ứng dụng**. Hãy dùng formatter được kiểm thử và phù hợp với framework.

Các vấn đề khác với filename:

- Dấu nháy và backslash trong quoted-string.
- Ký tự CR/LF/control.
- Unicode normalization, chiều dài bytes khác chiều dài ký tự.
- Dấu slash/backslash, path segments và tên thiết bị đặc biệt tùy OS.
- Spoofing extension, dấu chấm cuối, ký tự điều khiển hiển thị.
- Khác biệt cách browser chọn `filename` và `filename*`.

**Không encode cả giá trị `Content-Disposition` bằng `encodeURIComponent`**. Nếu cần UTF-8 trong filename, dùng đúng cơ chế parameter encoding, không biến toàn bộ header thành URL-encoded text.

## 20. Location: không có CRLF vẫn có thể open redirect

Header `Location` thường xuất hiện khi server chuyển hướng:

```http
HTTP/1.1 302 Found
Location: /account
```

Nếu client điều khiển raw `next`:

```javascript
// KHÔNG NÊN: URL đúng một dòng vẫn có thể dẫn ra site lạ.
app.get("/go", (req, res) => {
  res.redirect(req.query.next);
});
```

Một URL HTTPS tới website khác có thể **hợp lệ về cú pháp** và **không chứa CRLF**, nhưng vẫn tạo open redirect/phishing.

### Route key an toàn hơn URL tự do

```javascript
const REDIRECTS = new Map([
  ["home", "/"],
  ["dashboard", "/dashboard"],
  ["reports", "/reports"]
]);

function redirectByKey(res, key) {
  if (typeof key !== "string" || !REDIRECTS.has(key)) {
    throw new TypeError("Redirect không được hỗ trợ");
  }
  res.redirect(303, REDIRECTS.get(key));
}
```

Trong code production, chỉ dùng route key đã được ứng dụng định nghĩa. Người dùng vẫn phải có quyền vào route/tài nguyên cụ thể; redirect hợp lệ không cấp quyền truy cập.

### Nếu cho phép URL động

Phải dùng URL parser rồi kiểm tra **scheme, origin/hostname, port, credentials, destination path và business policy** theo nhu cầu. Không dùng `startsWith("https://trusted.example")`, vì hostname giả hoặc userinfo có thể làm prefix matching sai.

## 21. Kiểm tra URL redirect phải theo sink và origin

Ví dụ redirect nội bộ trong Node.js:

```javascript
function parseInternalRedirect(raw, appOrigin) {
  if (typeof raw !== "string" ||
      raw.length < 1 ||
      raw.length > 2048 ||
      raw !== raw.trim() ||
      /[\u0000-\u001F\u007F]/.test(raw)) {
    throw new TypeError("URL không hợp lệ");
  }

  const base = new URL(appOrigin);
  if (base.protocol !== "https:") {
    throw new TypeError("Base origin sai cấu hình");
  }

  const dest = new URL(raw, base.origin);
  if (
    dest.protocol !== "https:" ||
    dest.origin !== base.origin ||
    dest.username ||
    dest.password
  ) {
    throw new TypeError("Redirect ngoài chính sách");
  }
  return dest.pathname + dest.search + dest.hash;
}
```

Lợi ích:

- CR/LF/control bị từ chối trước khi parse.
- Không có scheme lạ như `javascript:`.
- `//evil.example` thành URL ngoài origin và bị từ chối.
- Dùng origin comparison, không dùng prefix match.
- Kết quả trả về là relative reference từ parser.

**Giới hạn:** Đường dẫn cùng origin vẫn có thể trỏ tới resource ngoài quyền. Với redirect hậu đăng nhập, thường nên map key sang routes cố định; nếu giữ path động, cần tránh các con đường proxy/backend normalize khác nhau dẫn tới path traversal hoặc redirect lồng.

Một `Location` an toàn trước CRLF **không mặc nhiên an toàn trước open redirect**.

## 22. Set-Cookie: không ghép cookie attributes bằng raw input

`Set-Cookie` có syntax và security semantics riêng. Tên/value, expiry, path, domain, `Secure`, `HttpOnly`, `SameSite` và prefix cookie đều cần xem xét.

Anti-pattern:

```javascript
// KHÔNG NÊN: ghép user input vào header Set-Cookie.
res.setHeader(
  "Set-Cookie",
  "session=" + untrustedValue + "; Path=/"
);
```

Vấn đề không chỉ CRLF. Một value ngoài grammar có thể làm parser/cookie API hiểu sai; `Domain` hoặc `Path` ngoài chính sách có thể mở phạm vi cookie; không có `Secure`/`HttpOnly` hoặc SameSite phù hợp có thể ảnh hưởng bảo vệ session.

### Dùng API cookie có cấu trúc

```javascript
// Express API minh họa. sessionToken phải được server tạo
// và quản lý bằng cơ chế phiên an toàn; không dùng raw input.
res.cookie("__Host-session", sessionToken, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/",
  // Không đặt domain với cookie __Host-.
  maxAge: 15 * 60 * 1000
});
```

Đây là **ví dụ policy**, không phải đề xuất dùng đúng TTL/SameSite cho mọi sản phẩm. Cookie `__Host-` phải thỏa các ràng buộc về `Secure`, `Path=/` và không có `Domain`; cần test khi triển khai thực.

Không cho client tự quyết định `Domain`, `Secure`, `HttpOnly`, `SameSite` hoặc tên cookie session. Khi cần tùy chỉnh cookie nghiệp vụ, field nào được phép phải là **enum/policy riêng**, không raw `Set-Cookie` string.

## 23. CORS: origin được phép, không phải header text tùy ý

`Access-Control-Allow-Origin` là một HTTP response header ảnh hưởng đến quyền trình duyệt cho phép JavaScript ở origin khác đọc response.

Một lỗi semantics:

```javascript
// KHÔNG NÊN phản chiếu mọi Origin.
res.set("Access-Control-Allow-Origin", req.get("Origin") ?? "*");
res.set("Access-Control-Allow-Credentials", "true");
```

Dù một `Origin` chỉ chứa ký tự hợp lệ và không có CR/LF, việc phản chiếu tùy ý làm **CORS policy quá rộng**. Kết hợp wildcard `*` với credentials cũng không phải cấu hình CORS credentialed request hợp lệ theo chính sách trình duyệt.

### Allowlist origin chính xác

```javascript
const ALLOWED_ORIGINS = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

function applyCorsPolicy(req, res) {
  const origin = req.get("Origin");
  res.vary("Origin");

  if (typeof origin !== "string" || !ALLOWED_ORIGINS.has(origin)) {
    // Không xuất Access-Control-Allow-Origin cho nguồn ngoài policy.
    return;
  }

  res.set("Access-Control-Allow-Origin", origin);
  res.set("Access-Control-Allow-Credentials", "true");
}
```

**Điểm quan trọng:**

- `Origin` hợp lệ thường là **scheme + host + optional port**, không có path/query/fragment.
- So sánh **chuỗi origin chính xác được duyệt** là một lựa chọn an toàn cho tập origin nhỏ do server quản lý; không dùng `endsWith("example.test")` hoặc match substring.
- `null` origin có những trường hợp dùng riêng và không được tự cho phép chỉ vì là một chuỗi.
- `Access-Control-Allow-Credentials` chỉ dùng khi thực sự cần credentialed cross-origin requests.
- Với preflight, còn cần policy `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers` theo nhu cầu, không tự phản chiếu mọi method/header từ client.
- Cần cấu hình `Vary: Origin` phù hợp cho shared caches khi response có policy phụ thuộc origin.

**CORS không phải authentication/authorization**. API vẫn phải xác minh principal, quyền đối tượng, CSRF và những hành động thay đổi state. Một client không phải trình duyệt có thể gửi request mà không bị cơ chế CORS của browser hạn chế.

## 24. Content-Security-Policy: không nhận policy raw từ người dùng

`Content-Security-Policy` (CSP) cho phép ứng dụng công bố chính sách nguồn script, style, frame, kết nối và các giới hạn khác.

Ví dụ policy minh họa:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

Một lỗi thiết kế là cho người dùng tự viết raw CSP header hoặc nối input chưa được kiểm tra vào các directive như `script-src`.

```javascript
// KHÔNG NÊN: raw CSP directive do client quyết định.
res.set("Content-Security-Policy", req.query.csp);
```

Ngay cả khi chuỗi không chứa CR/LF, user có thể cố tình nới chính sách. Đó là **policy injection**, không nhất thiết là response splitting.

### CSP server-owned và nonce có cấu trúc

```javascript
import crypto from "node:crypto";

function applyCsp(res) {
  const nonce = crypto.randomBytes(16).toString("base64");

  const directives = [
    "default-src 'self'",
    "script-src 'self' 'nonce-" + nonce + "'",
    "object-src 'none'",
    "base-uri 'none'",
    "frame-ancestors 'none'"
  ];

  res.set("Content-Security-Policy", directives.join("; "));
  return nonce;
}
```

Mã minh họa phải được tích hợp sao cho nonce **được tạo mới cho từng response** và dùng đúng ở các script được cho phép. Việc `script-src` hoạt động còn phụ thuộc cách ứng dụng dựng HTML và các directive khác; không được copy nguyên một policy mẫu làm cấu hình production nếu chưa review.

**Header value validation của CSP** phải bảo vệ **cả cú pháp lẫn quyền quyết định policy**. Dùng constant/directive builder của ứng dụng; không coi việc chặn newline là đủ.

## 25. Cache-Control và Vary: header syntax không thay cache policy

Những response chứa dữ liệu riêng hoặc thông tin nhạy cảm thường cần cấu hình cache phù hợp:

```http
Cache-Control: private, no-store
```

Trong khi tài nguyên tĩnh public có thể dùng chính sách caching dài hơn. Nếu client được phép chọn:

```javascript
// KHÔNG NÊN: client quyết định khả năng cache của response.
res.set("Cache-Control", req.query.cachePolicy);
```

họ có thể làm dữ liệu riêng được cache theo cách không phù hợp, dù header không chứa ký tự điều khiển.

### Ánh xạ loại response sang policy hằng số

```javascript
const CACHE_POLICIES = Object.freeze({
  privateData: "private, no-store",
  publicAsset: "public, max-age=300"
});

function applyCachePolicy(res, kind) {
  if (!Object.prototype.hasOwnProperty.call(CACHE_POLICIES, kind)) {
    throw new TypeError("Cache policy không được hỗ trợ");
  }

  res.set("Cache-Control", CACHE_POLICIES[kind]);
}
```

**Cần phân biệt:** Đây là allowlist giá trị đã được duyệt. Tuy nhiên `kind` không được lấy từ client nếu người gọi có thể tự tuyên bố tài nguyên riêng là `publicAsset`. Server quyết định phân loại dữ liệu và tính chất cache.

### `Vary`

Nếu phản hồi thay đổi theo `Origin`, `Accept-Encoding`, ngôn ngữ hoặc các request headers khác, shared caches cần hiểu chiều biến thiên tương ứng. Đặt sai `Vary` có thể gây cache confusion hoặc lộ phản hồi của principal khác.

**Không cho client quyết định raw `Vary`**. Hãy để middleware/framework và cache policy của server xây headers nhất quán; kiểm thử tại CDN/reverse proxy nếu có.

## 26. Content-Type, charset và X-Content-Type-Options

Một field `Content-Type` có thể ảnh hưởng cách trình duyệt hoặc client diễn giải body:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
```

Không nên cho client quyết định bất kỳ media type nào:

```javascript
// KHÔNG NÊN: caller tự chọn cách browser diễn giải response.
res.set("Content-Type", req.query.contentType);
res.send(body);
```

Thay bằng:

```javascript
const CONTENT_TYPES = new Map([
  ["json", "application/json; charset=utf-8"],
  ["text", "text/plain; charset=utf-8"],
  ["csv", "text/csv; charset=utf-8"]
]);

function applyContentType(res, format) {
  const mediaType = CONTENT_TYPES.get(format);
  if (!mediaType) {
    throw new TypeError("Response format không được hỗ trợ");
  }

  res.set("Content-Type", mediaType);
  res.set("X-Content-Type-Options", "nosniff");
}
```

**Lưu ý:** Content type phải khớp **body thực tế**. Nếu chuyển dữ liệu không tin cậy thành HTML, phải xử lý HTML encoding/sanitization theo sink; việc gán đúng `Content-Type` không tự làm dữ liệu HTML an toàn.

`nosniff` là lớp bảo vệ hữu ích trong những ngữ cảnh trình duyệt hỗ trợ, nhưng không thay parser/data validation hoặc việc tránh chèn script/markup ở body.

## 27. Header values trong outbound HTTP requests

Header injection cũng có thể xảy ra ở **client HTTP phía backend**, không chỉ ở server responses.

Ví dụ:

```javascript
// KHÔNG NÊN nhận raw headers object từ user.
await fetch(partnerUrl, {
  headers: req.body.headers
});
```

Ngay cả khi thư viện Fetch từ chối CR/LF, user có thể yêu cầu gửi `Authorization`, `Host` hoặc các headers không thuộc nghiệp vụ, hoặc cố gây sai nghĩa request.

### Chỉ gửi những field được công bố

```javascript
function parseClientTag(value) {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9_-]{1,40}$/.test(value)) {
    throw new TypeError("Client tag không hợp lệ");
  }
  return value;
}

async function requestApprovedPartner(url, rawTag) {
  const clientTag = parseClientTag(rawTag);

  const response = await fetch(url, {
    method: "GET",
    headers: {
      "Accept": "application/json",
      "X-Client-Tag": clientTag
    },
    redirect: "error"
  });

  return response;
}
```

**Giới hạn:** Mã này chỉ minh họa header schema. Tham số `url` cần được tạo/kiểm tra riêng theo **SSRF policy** (scheme, host, DNS/IP, egress, redirect, timeout). Không xem ví dụ là HTTP client hoàn chỉnh.

Các giá trị credentials nên được server quản lý bằng credential store, không nhận tự do từ request và không vô tình forward sang host bên ngoài khi có redirect.

## 28. Host, Forwarded và X-Forwarded-* không phải metadata đáng tin mặc định

Một ứng dụng sau reverse proxy có thể đọc:

```text
Host
Forwarded
X-Forwarded-Host
X-Forwarded-Proto
X-Forwarded-For
```

Những header này ảnh hưởng đến việc dựng absolute URL, nhận diện scheme/host, client IP hoặc redirect destination. Nếu tin raw input từ Internet, ứng dụng có thể tạo link sai host, redirect ngoài ý định hoặc gán identity/network zone không chính xác.

### Mô hình đúng

1. Định nghĩa **trusted proxy hops** tại hạ tầng và framework.
2. Proxy phía ngoài phải **xóa/ghi lại** những forwarding headers có thể bị client giả mạo.
3. Ứng dụng chỉ tin thông tin forwarded khi request đến từ đường proxy được xác thực.
4. Dùng cấu hình `PUBLIC_BASE_URL` hoặc host allowlist do server quản lý để tạo link nhạy cảm.
5. Không dùng raw `Host`/`X-Forwarded-Host` làm `Location` hoặc URL reset-password nếu chưa xác nhận.
6. Đừng suy “có `X-Forwarded-Proto: https`” đồng nghĩa kết nối thực sự qua TLS hoặc đáng tin.
7. Tách chính sách **source identity** khỏi header value syntax.

**Host header injection** nhiều khi không cần CRLF: chỉ cần ứng dụng chấp nhận hostname hợp lệ nhưng **ngoài tập host sở hữu**, sau đó dùng nó để dựng link email hoặc redirect.

## 29. Connection, Transfer-Encoding, Content-Length: không phải header cho user cấu hình

Một số header ảnh hưởng trực tiếp tới message framing hoặc hop-by-hop behavior:

```text
Content-Length
Transfer-Encoding
Connection
TE
Upgrade
Trailer
Host / :authority
```

Không nên công bố một API cho client ghi tùy ý những field này. Các framework HTTP server thường tự quản lý chúng dựa trên message body và protocol version.

**HTTP request smuggling** thường phát sinh khi các hop (proxy và backend) không thống nhất về ranh giới request, ví dụ xử lý `Content-Length`/`Transfer-Encoding` khác nhau. Đây là rủi ro liên quan tới header parsing nhưng **không đồng nhất** với việc một ứng dụng đưa newline vào một custom response header.

Các biện pháp ở cấp hệ thống:

- Dùng HTTP stack và proxy được cập nhật.
- Từ chối message framing mâu thuẫn/sai chuẩn theo tiêu chuẩn áp dụng.
- Không cho application code hoặc caller tùy ý ghi transport-level headers.
- Kiểm thử đường request qua các hop HTTP/1.1–HTTP/2 hoặc reverse proxy.
- Giữ chính sách parse/normalization nhất quán giữa edge và backend.
- Theo dõi các advisory/protocol fixes phù hợp với deployment.

**Chặn CRLF trong một value không phải giải pháp đầy đủ cho HTTP request smuggling.** Phải xử lý ở HTTP parser, proxy và giao thức end-to-end.

## 30. HTTP/1.1, HTTP/2 và HTTP/3 khác cách biểu diễn header

Trong HTTP/1.1, các header field lines được diễn giải từ **textual message syntax**, với `CRLF` là một phần quan trọng của framing. Do đó raw CRLF injection nguy hiểm khi code ghi byte-level HTTP response.

Trong HTTP/2 và HTTP/3, headers được biểu diễn ở dạng **field blocks** trong giao thức có framing/encoding riêng, không phải từng dòng CRLF của HTTP/1.1. Tuy nhiên:

- HTTP/2 có các quy tắc field names và values hợp lệ, bao gồm yêu cầu tên field thường là lowercase và cấm những ký tự điều khiển nhất định trong values.
- Một số field hop-by-hop vốn thuộc HTTP/1.1 không được xuất hiện theo cách tương tự ở HTTP/2.
- `:method`, `:scheme`, `:authority`, `:path` là **pseudo-header fields** đặc thù HTTP/2; application code không nên cho input tự tạo tùy ý chúng.
- HTTP/3 có quy tắc field tương ứng trong môi trường framing riêng.
- Khi proxy chuyển HTTP/2/3 thành HTTP/1.1, **translation/normalization** vẫn là ranh giới bảo mật quan trọng.

**Không kết luận “HTTP/2 thì không còn header injection”.** Một value có thể sai semantics, chứa ký tự bị cấm, làm khác biệt cách các hop xử lý, hoặc nới chính sách như CORS/CSP/cookie dù không có literal CRLF line splitting.

Thực hành: luôn dùng API HTTP framework, validator theo field và integration tests trên **đúng protocol chain** của deployment.

## 31. Obs-fold, whitespace và parser disagreement

Trong các phiên bản HTTP cũ, có khái niệm **obsolete line folding (obs-fold)**: dòng tiếp theo bắt đầu bằng whitespace có thể được xem như phần tiếp nối của field value. Các chuẩn hiện đại không khuyến nghị sinh obs-fold và quy định cách recipient xử lý trường hợp này.

Vì sao quan trọng?

- Một component cũ có thể chấp nhận các dòng folded theo cách khác component mới.
- Proxy có thể normalize whitespace trước khi chuyển tiếp.
- Việc tự strip hoặc thay newline bằng space có thể tạo khác biệt giữa verifier và consumer.
- Header merging với dấu phẩy có thể đúng với field dạng list nhưng sai với field khác.

**Đối với header value do ứng dụng tạo**, đừng nhận CR/LF rồi trông cậy HTTP recipient “fold” hoặc normalize chúng. Hãy dùng **one-line field serialization** đúng chuẩn và từ chối input ngoài hợp đồng.

Không dùng regex chỉ kiểm tra `\r\n` nếu policy yêu cầu từ chối cả `\r` và `\n` đứng riêng; chuỗi có thể đi qua các parser/proxy xử lý không giống nhau.

## 32. Unicode, normalization và header field encoding

Ví dụ người dùng nhập tên:

```text
Báo cáo tháng Mười Một
```

Giá trị này có thể phù hợp trong JSON body hoặc giao diện HTML. Nhưng việc chèn raw Unicode vào một header value phụ thuộc encoding, giao thức, framework và **grammar riêng của field**.

Những sai lầm:

- Giả định UTF-8 string luôn được gửi nguyên vẹn trong mọi HTTP/1.1 header field.
- Tự ép Unicode thành Latin-1 rồi bỏ ký tự lỗi.
- Percent-encode **cả** giá trị header thay vì một parameter cần encoding.
- Đếm ký tự thay vì bytes khi giới hạn kích thước mà quên định dạng mã hóa.
- Dùng Unicode normalization như cơ chế thay CRLF validation.
- Đưa một tên file Unicode thành raw `filename="..."` mà không dùng builder đúng chuẩn.

### Hướng đúng theo loại giá trị

| Dữ liệu | Kênh tốt hơn |
| --- | --- |
| Text hiển thị Unicode | JSON body / HTML đã encode |
| Mã request/trace | ASCII token do server tạo |
| Filename tải xuống | Content-Disposition formatter theo RFC |
| URL redirect | URL parser + policy; serialize URL chuẩn |
| Cookie session | Typed cookie API và token do server tạo |
| CORS origin | Exact allowlist canonical origin |
| Diagnostic metadata | Cấu trúc log/trace an toàn thay vì custom header tự do |

**Không thể xem việc Unicode string có thể tạo thành bytes hợp lệ là bảo đảm về semantics hoặc bảo mật.** Một header có syntax hợp lệ vẫn phải tuân theo chính sách nghiệp vụ.

## 33. Percent decoding: %0d%0a không giống raw CRLF tại mọi bước

URL query string có thể chứa percent-encoded characters. Ví dụ `%0D` và `%0A` biểu diễn CR và LF khi được percent-decode theo cơ chế URI/form parsing phù hợp.

Một đường xử lý:

```text
Raw query bytes
   ↓
URL / form decoder
   ↓
Application string có thể chứa CR/LF
   ↓
Header value sink
```

**Nguyên tắc:** Validate **giá trị mà sink thực sự nhận**, sau các bước decode/normalization theo hợp đồng. Không chỉ regex trên raw URL rồi cho rằng dạng percent-encoded không thể trở thành newline sau đó.

Ngược lại, không nên “decode đến khi không còn %” một cách không kiểm soát, vì các parser/layers có thể có các cách hiểu khác nhau.

### Ví dụ kiểm tra sau URLSearchParams

```javascript
const params = new URLSearchParams("?label=good%0D%0Abad");
const value = params.get("label");

// Value đã được decode thành chuỗi có control characters.
if (typeof value !== "string" || /[\r\n]/.test(value)) {
  throw new TypeError("Header label không hợp lệ");
}
```

Với identifier, còn tốt hơn là dùng **format allowlist** ngay từ đầu. Kiểm tra tại sink vẫn nên tồn tại ngay cả khi có validation lúc nhận request, vì dữ liệu có thể được load qua đường khác.

## 34. Length limits và header size DoS

Ngay cả header value không chứa ký tự điều khiển cũng có thể quá lớn.

Hậu quả tiềm năng:

- HTTP server/proxy/CDN từ chối request/response vì header section vượt giới hạn.
- Tiêu tốn memory hoặc CPU khi serialize/parse headers.
- Log hoặc trace ghi giá trị rất dài.
- Cache key/metadata quá lớn hoặc nhiều header values.
- Client/library có behavior không tương thích.
- Header values được lặp nhiều lần trong HTTP/2/3 field blocks.

**Giới hạn phải theo field:**

| Field | Giới hạn thiết kế minh họa |
| --- | --- |
| Request/correlation ID | 1–64 ký tự token sau prefix |
| X-Report-Label | Tối đa 120 printable ASCII chars, nếu thực sự cần |
| Redirect URL | Tối đa 2 KiB, cộng scheme/origin/path policy |
| Filename | Giới hạn số ký tự/bytes theo môi trường và formatter |
| CSP | Cấu hình constant; dynamic nonce có độ dài cố định |
| CORS origin | Tập allowlist cố định, không phải chuỗi tự do |
| Cookie | Token có độ dài/format cụ thể, cùng browser constraints |

Các giới hạn trong bảng chỉ là **ví dụ thiết kế**, không phải con số bắt buộc từ HTTP RFC. Chọn theo nhu cầu thực, proxy/provider limits và client compatibility.

## 35. Email header injection là sink khác với HTTP header injection

Một ứng dụng gửi email có thể tạo `To`, `Cc`, `Bcc`, `Subject` và MIME headers. Newline không tin cậy trong các trường này có thể dẫn đến **email header injection** nếu code tự dựng raw message.

```python
# KHÔNG NÊN: tự nối raw email headers với subject từ user.
raw_email = "Subject: " + user_subject + "\r\n\r\n" + body
```

Dù cùng cơ chế CR/LF gây thay đổi cấu trúc dòng, MIME email có **grammar, encoding và libraries riêng**. Không thể dùng một hàm validate HTTP header chung để xử lý mọi trường email.

Hướng đúng:

- Dùng thư viện MIME/email message builder.
- Kiểm tra email addresses bằng parser/schema phù hợp.
- Không cho subject/recipient input tự tạo raw header lines.
- Không cho client tự đặt các fields như `Bcc` hoặc `Reply-To` nếu tính năng không cho phép.
- Mã hóa Unicode subject qua thư viện chuẩn.
- Test newline và multiple recipients ở môi trường email test, không gửi thư thật.

**Bài học chung:** Mỗi protocol có parser và serialization boundary riêng; CRLF injection phải được ngăn ở đúng sink chứ không bằng một hàm escape toàn năng.

## 36. Logging và observability: newline có thể giả mạo sự kiện

Ứng dụng có thể quyết định log raw header values để debug:

```javascript
// Không nên ghi thẳng dữ liệu user vào log text không kiểm soát.
logger.info("Client-Tag: " + req.get("X-Client-Tag"));
```

Nếu log format là text theo dòng và không escape ký tự điều khiển, input có thể làm giả log lines hoặc khiến công cụ phân tích log hiểu sai sự kiện.

**Một giá trị không được đưa tới HTTP response header vẫn có thể nguy hiểm ở log sink.**

Khuyến nghị:

- Dùng **structured logging** với serializer đúng kiểu.
- Không log cookie, bearer tokens, signed URLs hoặc PII ngoài mục đích.
- Nếu cần log một custom identifier, validate format trước.
- Encode/control-escape line breaks và ký tự điều khiển ở **log sink**, không thay thế header validation.
- Ghi request ID/trace ID do server sở hữu.
- Không đưa nguyên parser exception hoặc header section vào public error response.
- Thiết kế retention/access control cho log và tracing.

Phân biệt hai việc: **từ chối value ngoài hợp đồng ở HTTP header** và **escape data khi ghi log**. Cả hai đều cần chính sách riêng.

## 37. Fail closed và xử lý lỗi không tạo header injection lần hai

Một số code bắt lỗi rồi phản chiếu input sai ra response header:

```javascript
// KHÔNG NÊN:
try {
  res.setHeader("X-Client-Label", untrustedLabel);
} catch (error) {
  res.setHeader("X-Error-Value", untrustedLabel);
}
```

Như vậy một lỗi validation có thể được chuyển sang **sink header khác**.

Đường lỗi đúng:

1. Parse input và validate theo field **trước khi ghi header**.
2. Nếu giá trị không hợp lệ, trả lỗi với **message hằng số** và status phù hợp.
3. Không đưa raw value vào header lỗi, location, cookie hoặc HTML response.
4. Ghi structured event an toàn, chỉ những metadata cần thiết.
5. Nếu API bắt buộc trả default, dùng **server-owned safe constant**.
6. Không gọi `res.writeHead`/`send` trước khi validation hoàn tất nếu có nguy cơ response đã bắt đầu gửi.

Ví dụ:

```javascript
function safeLabelOrError(raw) {
  if (typeof raw !== "string" ||
      !/^[A-Za-z0-9 _.-]{1,120}$/.test(raw)) {
    return { ok: false, error: "INVALID_LABEL" };
  }
  return { ok: true, value: raw };
}
```

Các dòng này là ví dụ contract ASCII cho custom header. Khi cần Unicode text, dùng body hoặc field-specific serializer thay vì nới regex tùy tiện.

## 38. Vitest: kiểm tra CR/LF, control chars và token format

Với `validateRequestId` ở mục 12:

```javascript
import { describe, it, expect } from "vitest";

describe("validateRequestId", () => {
  it("chấp nhận ID đúng format", () => {
    expect(validateRequestId("req-481")).toBe("req-481");
    expect(validateRequestId("req-A_b-9")).toBe("req-A_b-9");
  });

  it.each([
    "req-ok\r\nX-Injected: marker",
    "req-ok\nnext",
    "req-ok\rnext",
    "req-\0id",
    "req-a\tb",
    "req-\u007f",
    "req-",
    "req-a".repeat(100),
    { id: "req-481" },
    null
  ])("từ chối giá trị ngoài hợp đồng: %s", (value) => {
    expect(() => validateRequestId(value)).toThrow();
  });

  it("không tự strip newline để tạo một ID khác", () => {
    expect(() => validateRequestId("req-ab\ncd")).toThrow();
  });
});
```

**Kiểm thử kiểu dữ liệu quan trọng:** Không tự gọi `String(value)` trên object/array rồi dùng kết quả làm header, vì contract yêu cầu string token.

### Test Node built-in header API như một lớp khác

```javascript
import { validateHeaderValue } from "node:http";
import { strict as assert } from "node:assert";

assert.throws(() => {
  validateHeaderValue("X-Report-Label", "valid\r\ninvalid");
});
```

Node cung cấp kiểm tra theo syntax của HTTP stack; unit test này **không thay** các test semantic của `Location`, `Set-Cookie` hoặc CORS.

**Chú ý:** Nếu test dùng Node/http version khác production, kết quả không đảm bảo behavior chính xác của mọi deployment. Thử cả qua reverse proxy khi có nhiều hops.

## 39. Pytest: kiểm tra token trên Starlette response

Với `validate_request_id` ở mục 14:

```python
import pytest

@pytest.mark.parametrize("request_id", [
    "req-ok\r\nX-Fake: value",
    "req-ok\nnext",
    "req-ok\rnext",
    "req-\x00",
    "req-a\tb",
    "req-",
    "req-" + "x" * 100,
    None,
    481,
    {"id": "req-481"},
])
def test_request_id_rejected(request_id):
    with pytest.raises(ValueError):
        validate_request_id(request_id)

def test_request_id_accepted():
    assert validate_request_id("req-481") == "req-481"

def test_response_has_exact_safe_header():
    response = build_response("req-481")
    assert response.headers["X-Request-Id"] == "req-481"
    assert response.headers["Cache-Control"] == "no-store"
```

Đây là unit test cho validation/response object, **không phải wire-format test**. Nó không tự chứng minh frontend/proxy/CDN không sửa headers hoặc có behavior lỗi với duplicated fields.

### Không chỉ test CRLF

Một `Location` có URL host ngoài policy sẽ không bị test `validate_request_id` bắt, vì đó là trường hợp **ngữ nghĩa của redirect**. Mỗi header phải có bộ test phù hợp.

## 40. Go httptest: header đúng một giá trị, input sai bị chặn

Với `writeStatus` ở mục 16:

```go
package api

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestWriteStatusAccepted(t *testing.T) {
    rec := httptest.NewRecorder()
    writeStatus(rec, "req-481")

    resp := rec.Result()
    defer resp.Body.Close()

    if resp.StatusCode != http.StatusOK {
        t.Fatalf("status = %d", resp.StatusCode)
    }
    if got := resp.Header.Get("X-Request-Id"); got != "req-481" {
        t.Fatalf("unexpected request ID: %q", got)
    }
}

func TestWriteStatusRejectsNewline(t *testing.T) {
    rec := httptest.NewRecorder()
    writeStatus(rec, "req-ok\r\nX-Fake: marker")

    resp := rec.Result()
    defer resp.Body.Close()

    if resp.StatusCode != http.StatusBadRequest {
        t.Fatalf("status = %d", resp.StatusCode)
    }
    if resp.Header.Get("X-Request-Id") != "" {
        t.Fatal("rejected value must not appear in response header")
    }
    if resp.Header.Get("X-Fake") != "" {
        t.Fatal("unexpected header appeared")
    }
}
```

**Giới hạn:** `httptest.ResponseRecorder` là công cụ tốt cho logic handler, nhưng không thay **test trên TCP/HTTP protocol chain**, đặc biệt khi có reverse proxy hoặc HTTP/2 downgrade.

## 41. Java/.NET: kiểm thử policy và container thật

### Java JUnit (phác họa)

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletResponse;

class ResponseMetadataTest {
    @Test
    void rejectsControlCharacters() {
        MockHttpServletResponse response = new MockHttpServletResponse();

        assertThrows(
            IllegalArgumentException.class,
            () -> ResponseMetadata.addRequestId(
                response, "req-ok\r\nX-Fake: marker"
            )
        );

        assertNull(response.getHeader("X-Request-Id"));
    }

    @Test
    void allowsValidRequestId() {
        MockHttpServletResponse response = new MockHttpServletResponse();
        ResponseMetadata.addRequestId(response, "req-481");

        assertEquals("req-481", response.getHeader("X-Request-Id"));
    }
}
```

Ví dụ này cần dependency Spring Test cho `MockHttpServletResponse` và class ở mục 15. Nó kiểm tra **policy ở helper**, chưa kiểm tra Tomcat/Jetty/Undertow và HTTP wire behavior.

### .NET xUnit (phác họa)

```csharp
using System.Text.RegularExpressions;
using Xunit;

public class HeaderPolicyTests
{
    private static bool IsValidRequestId(string? id) =>
        id is not null &&
        Regex.IsMatch(
            id,
            @"\Areq-[A-Za-z0-9_-]{1,64}\z",
            RegexOptions.CultureInvariant);

    [Theory]
    [InlineData("req-ok\r\nX-Fake: marker")]
    [InlineData("req-ok\nnext")]
    [InlineData("req-ok\rnext")]
    [InlineData("req-")]
    public void RejectsInvalidIds(string input)
    {
        Assert.False(IsValidRequestId(input));
    }

    [Fact]
    public void AllowsValidId()
    {
        Assert.True(IsValidRequestId("req-481"));
    }
}
```

Cả hai bộ test cần bổ sung integration test qua framework/server thật để xác minh response status/headers, duplicated values và lỗi khi gặp ký tự ngoài hợp đồng.

## 42. Integration tests: xác minh behavior của cả protocol chain

Một triển khai thực tế có thể có đường đi:

```text
Browser / client
     ↓
CDN / WAF / API gateway
     ↓
HTTP/2 hoặc HTTP/3 edge
     ↓
Reverse proxy → HTTP/1.1 backend
     ↓
Application framework
     ↓
Middleware/response headers
```

Ở các hop này có thể khác nhau về:

- Cách validate/normalize header names/values.
- Kích thước header tối đa.
- Cách xử lý duplicate fields và obs-fold.
- Cách chuyển đổi HTTP/2 pseudo-headers sang HTTP/1.1 fields.
- CORS/redirect/cache header rewriting.
- Cookie aggregation hoặc caching behavior.
- Error response và logging.

### Bộ test integration tối thiểu

1. Gửi một giá trị field hợp lệ và xác minh header được trả đúng.
2. Gửi input chứa CR/LF qua **đường API chính thức** (URL encoded nếu API nhận qua query) và xác nhận bị từ chối trước khi tới header sink.
3. Kiểm tra không xuất hiện marker header giả, không thay status/body ngoài ý định.
4. Kiểm tra invalid header value không được chuyển sang error header mới.
5. Test `Location`: route hợp lệ được cho, external URL bị từ chối.
6. Test `Content-Disposition`: filename có quote/Unicode được builder format đúng; không thể tạo field mới.
7. Test `Set-Cookie`: tên/value/flags/Domain/Path thuộc policy.
8. Test CORS: origin được phép/không phép, credentialed request và `Vary`.
9. Test CSP: policy được server tạo, nonce không tái sử dụng ngoài thiết kế.
10. Test private data: cache behavior không lộ qua shared cache.
11. Test HTTP/1.1, HTTP/2 và downgrade path đang dùng.
12. Test các middleware/error handlers, không chỉ endpoint thành công.

**Không cần thực hiện tấn công gây hại** để đo kiểm. Sử dụng dữ liệu marker giả, môi trường test được cấp quyền, xác nhận protocol responses và side effects tại các fixture cô lập.

## 43. Ma trận kiểm thử Header value validation

| Input/tình huống | Field/sink | Kỳ vọng |
| --- | --- | --- |
| `req-481` | `X-Request-Id` | Chấp nhận |
| `req-ok\r\nX-Fake: marker` | Custom header | Từ chối |
| `req-ok\nnext` | Custom header | Từ chối |
| `req-ok\rnext` | Custom header | Từ chối |
| NUL/tab/control | Custom token | Từ chối theo strict profile |
| ID dài hơn giới hạn | Custom token | Từ chối |
| Array/object thay string | Custom token | Từ chối kiểu |
| Unicode display name | Custom ASCII header | Từ chối hoặc chuyển vào body |
| Filename chứa quotes/Unicode | `Content-Disposition` | Formatter xử lý theo chuẩn |
| Filename chứa CR/LF | `Content-Disposition` | Từ chối hoặc không dùng raw value |
| URL same-origin đúng | `Location` | Chấp nhận theo policy |
| URL HTTP(S) host lạ | `Location` | Từ chối dù không có CRLF |
| URL scheme lạ | `Location` | Từ chối |
| `Origin` trong allowlist | CORS | Chỉ origin đó được phép |
| `Origin` ngoài allowlist | CORS | Không phản chiếu |
| CORS credentials với wildcard | CORS | Không cấu hình sai |
| Dynamic CSP từ client | CSP | Không cho raw policy |
| Public caching cho private response | Cache-Control | Từ chối theo phân loại server |
| Cookie flag/Domain từ client | Set-Cookie | Không để client tự quyết |
| `Content-Type` ngoài enum | Response type | Từ chối |
| Raw `X-Forwarded-Host` từ internet | Proxy context | Không tin nếu chưa qua trusted proxy |
| Nhiều `Set-Cookie` | Cookie serializer | Không gộp sai |
| Mâu thuẫn CL/TE trong request | HTTP framing | Edge/backend phải xử lý nhất quán |
| HTTP/2 field sai quy tắc | Protocol | Từ chối theo HTTP stack |
| Header phản hồi lỗi | Error handler | Không phản chiếu raw invalid value |
| Header lớn hoặc nhiều lần | Resource limit | Bị giới hạn |
| Database stored label có newline | Worker response | Validate lại tại sink |
| CDN/proxy rewrite | End-to-end test | Không tạo semantics ngoài ý định |
| Log chứa giá trị xuống dòng | Logging | Structured/escaped; không giả mạo sự kiện |

**Mỗi dòng cần test riêng ở đúng cấp độ.** Một regex chặn CR/LF không thể chứng minh CORS, redirect, cache hoặc proxy policies là an toàn.

## 44. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Chỉ chặn `\r\n` là đủ.” | Cần chặn CR hoặc LF riêng và validate grammar theo field. |
| “Framework chặn newline thì mọi header đều an toàn.” | Syntax khác CORS, redirect, cookie, cache semantics. |
| “Header value là string nên không thể injection.” | Raw protocol/parsers có thể diễn giải control chars hoặc header-specific grammar. |
| “Strip newline rồi tiếp tục là xử lý an toàn.” | Có thể đổi giá trị, che lỗi và tạo parser discrepancies. |
| “Dùng `encodeURIComponent` cho mọi header.” | URL encoding không phải serialization chung của HTTP fields. |
| “HTML escaping xử lý CRLF header injection.” | HTML và HTTP header có grammar khác nhau. |
| “Content-Disposition chỉ cần nối filename.” | Cần quoting/encoding và filename policy. |
| “`Location` không chứa CRLF thì không có open redirect.” | URL host/scheme/route vẫn cần kiểm tra. |
| “Header `Origin` có cú pháp hợp lệ thì cho CORS.” | Origin phải thuộc allowlist, không reflect tùy ý. |
| “CSP user nhập được miễn không có newline.” | Người dùng có thể nới CSP dù field syntactically valid. |
| “`Cache-Control` từ client là vô hại.” | Có thể phá chính sách dữ liệu riêng. |
| “`Set-Cookie` chỉ là key=value.” | Còn flags, domain/path, expiry, browser policy. |
| “`Host` và `X-Forwarded-*` đáng tin vì đi qua proxy.” | Chỉ tin khi proxy path được quản lý, loại bỏ spoofed headers. |
| “HTTP/2 không có CRLF nên không còn header injection.” | Còn field validity, proxy downgrade và semantics. |
| “Chặn CRLF trong ứng dụng giải quyết request smuggling.” | Smuggling liên quan parser/framing giữa các HTTP hops. |
| “Dữ liệu DB đã đáng tin hơn request.” | Nó có thể trở thành second-order header injection khi dùng lại. |
| “Log nguyên header để tiện debug không có rủi ro.” | Có thể lộ token hoặc tạo log forging. |
| “Một unit test đủ chứng minh behavior qua CDN/proxy.” | Cần integration test với stack thật. |

## 45. Tình huống tổng hợp: dịch vụ xuất báo cáo đa tenant

Một ứng dụng cung cấp chức năng tải báo cáo CSV/PDF, dùng redirect sau khi xử lý, đặt correlation ID, cookie và CORS cho dashboard.

### Các dữ liệu đầu vào

```json
{
  "reportId": "report-481",
  "format": "csv",
  "returnTo": "dashboard",
  "displayName": "Báo cáo tháng 11"
}
```

### Thiết kế phòng vệ

1. **Authentication:** xác định principal, tenant và quyền xuất báo cáo.
2. **Input schema:** `reportId` có grammar riêng, `format` là enum `csv/pdf`, `returnTo` là key thuộc redirect allowlist.
3. **Server request ID:** middleware tạo token dạng `req-...`, không tin raw client ID cho security decisions.
4. **File generation:** server lấy dữ liệu đúng tenant; có giới hạn kích thước, số dòng và CSV formula-injection policy riêng khi cần.
5. **Content-Type:** chọn từ mapping do server sở hữu.
6. **Content-Disposition:** dùng framework formatter với filename đã qua policy; không ghép `displayName` raw vào header.
7. **Cache-Control:** response chứa dữ liệu riêng dùng `private, no-store` theo chính sách.
8. **Redirect:** server dùng `returnTo` map sang path đã duyệt, không nhận raw `next` URL.
9. **Cookies:** dùng typed API với `Secure`, `HttpOnly`, `SameSite` và scope phù hợp.
10. **CORS:** chỉ dashboard origins được phê duyệt; `Vary: Origin` phù hợp.
11. **CSP:** static directives và dynamic nonce do server tạo.
12. **Proxy:** trusted proxy configuration; không dùng Host/Forwarded raw để tạo link.
13. **Audit:** ghi operation, request ID, tenant, kết quả; không log signed download URLs hoặc raw data.
14. **Tests:** CRLF/control values, filename Unicode, URL ngoại, CORS origin lạ, cache leak, HTTP/2→HTTP/1.1 proxy path.

```mermaid
flowchart LR
    A[Request / DB / background job] --> B[Schema + tenant AuthZ]
    B --> C[Server-owned values / field-specific builders]
    C --> D{Header type}
    D -->|File| E[Content-Disposition formatter]
    D -->|Redirect| F[Route key → Location]
    D -->|Cookie| G[Typed cookie API]
    D -->|CORS/CSP/cache| H[Policy constants]
    E --> I[Framework HTTP serializer]
    F --> I
    G --> I
    H --> I
    I --> J[Reverse proxy / browser + tests]
```

**Kết quả mong muốn:** Dữ liệu nhập của người dùng chỉ chọn những tham số nghiệp vụ được phép. Nó không thể tự quyết định header name, delimiter, redirect đích, cookie flags hay security policy mà service gửi đi.

## 46. Checklist review Header value validation

- [ ] Đã inventory mọi header sinks ở HTTP response, outbound HTTP client, proxy/middleware và background jobs?
- [ ] Có phân biệt **header name** và **header value**? Tên có cố định hoặc thuộc allowlist?
- [ ] Input nào từ query, form, JSON, DB, queue hoặc upstream được dùng làm header value?
- [ ] Mỗi header có **hợp đồng kiểu/grammar/length/semantics** riêng?
- [ ] One-line custom values có chặn CR, LF, NUL và controls theo profile?
- [ ] Có tránh việc chỉ tìm `\r\n` mà bỏ sót CR/LF đứng riêng?
- [ ] Có tránh âm thầm strip newline rồi dùng giá trị khác?
- [ ] Có validate giá trị **sau các bước decode/normalization cần thiết** trước sink?
- [ ] Có dùng HTTP framework API thay vì nối raw response lines?
- [ ] Khi framework không hỗ trợ giá trị/cấu hình bảo mật, có fail closed?
- [ ] Có tránh dùng URL/HTML encoding như cách escape mọi header?
- [ ] `X-Request-Id`/correlation IDs có format server-owned, không dùng cho auth decisions chỉ vì client gửi?
- [ ] `Content-Disposition` có formatter và filename policy (quotes, Unicode, extension, length)?
- [ ] `Location` dùng route key/same-origin/trusted host validation, tránh open redirect?
- [ ] `Set-Cookie` dùng typed API, flags/Domain/Path/expiry do server kiểm soát?
- [ ] CORS origin có exact allowlist, credentials policy và `Vary`?
- [ ] CSP có policy do server quản lý, nonce đúng vòng đời, không raw user directive?
- [ ] Cache-Control/Content-Type có được chọn theo phân loại dữ liệu từ server?
- [ ] Có `X-Content-Type-Options` và output encoding đúng sink khi thích hợp?
- [ ] Outbound HTTP headers có allowlist, không để client gửi arbitrary Authorization/Host/Forwarded?
- [ ] Trusted proxy xử lý `Host`/`Forwarded`/`X-Forwarded-*` theo topology xác thực?
- [ ] Transport-level headers như CL/TE/Connection có do HTTP stack sở hữu?
- [ ] Có regression cho HTTP/1.1, HTTP/2, HTTP/3 và proxy downgrade/normalization đang sử dụng?
- [ ] Có giới hạn kích thước/số lượng headers ở framework/gateway?
- [ ] Error handlers có tránh phản chiếu invalid header values sang header/body mới?
- [ ] Log/APM có che credentials, cookies, signed URLs và escape controls?
- [ ] Có test invalid values chứa CR/LF riêng, Unicode, NULL, tabs, length và sai kiểu?
- [ ] Có test semantics của Location, CORS, CSP, Cookie, Cache-Control và Content-Disposition?
- [ ] Có kiểm tra sự khác nhau giữa unit mocks và wire behavior của server/proxy thật?
- [ ] Nếu input chứa dữ liệu riêng hoặc ảnh hưởng tài nguyên tenant khác, backend đã kiểm tra authorization trước khi xuất thông tin?

## 47. Ghi nhớ

**Header value validation** là việc bảo đảm mỗi giá trị được gửi trong HTTP header **đúng cú pháp giao thức, không thể phá ranh giới field/message và đúng ngữ nghĩa của chính header đó**. Đối với custom one-line values, hãy kiểm tra kiểu, độ dài, chặn CR/LF/controls và áp allowlist grammar nghiêm ngặt khi có thể.

Nhưng **chặn CR/LF không đủ**: `Location` phải tránh open redirect; `Content-Disposition` cần formatter và filename policy; `Set-Cookie` cần typed API và flags; CORS phải có origin allowlist; CSP/Cache-Control/Content-Type phải do server quyết định. Tên header, các header framing/hop-by-hop và trusted proxy metadata không được giao cho client cấu hình tự do.

**Quy trình ưu tiên:** **source không tin cậy → validate đúng field → chọn builder/constant có cấu trúc → dùng HTTP framework serializer → kiểm thử wire behavior qua proxy và phiên bản thực tế**. Tránh nối chuỗi HTTP raw, sửa thầm CRLF, encode sai ngữ cảnh và tin rằng dữ liệu từ DB hay proxy tự đáng tin.

**Bất biến quan trọng:** Người dùng có thể cung cấp **giá trị dữ liệu theo hợp đồng**, nhưng không được quyết định **cú pháp phân định HTTP message, các header đặc quyền, quyền truy cập hoặc chính sách bảo mật** mà server và trình duyệt sẽ áp dụng.


