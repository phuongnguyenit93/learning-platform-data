# CRLF injection: Khi dữ liệu xuống dòng bị hiểu thành cú pháp header hoặc bản ghi

## 1. CRLF injection là gì?

**CRLF injection** là một dạng injection xảy ra khi dữ liệu không đáng tin cậy chứa **Carriage Return (CR)** hoặc **Line Feed (LF)** được đưa vào một ngữ cảnh mà các ký tự này đóng vai trò **dấu phân cách dòng, trường header hoặc bản ghi**. Nếu dữ liệu đi qua một parser hoặc serializer không bảo vệ đúng ranh giới, chuỗi người dùng cung cấp có thể bị hiểu như **cú pháp của giao thức**, thay vì chỉ là một giá trị.

Hai ký tự quan trọng:

- **CR** là `\r`, mã Unicode `U+000D`, byte `0x0D`.
- **LF** là `\n`, mã Unicode `U+000A`, byte `0x0A`.
- **CRLF** là cặp `\r\n`, bytes `0D 0A`, thường phân cách các dòng trong những giao thức văn bản.

Ví dụ: một ứng dụng muốn đưa tên hiển thị vào header:

```text
X-Display-Name: Lan
```

Nếu code tự tạo HTTP header bằng cách ghép chuỗi và cho phép tên hiển thị là:

```text
Lan\r\nX-Demo-Marker: inserted
```

thì một bộ xử lý HTTP/1.x sai an toàn có thể nhìn thấy **hai dòng header**:

```http
X-Display-Name: Lan
X-Demo-Marker: inserted
```

`X-Demo-Marker` chỉ là header giả dùng để minh họa trong môi trường test. Ý nghĩa bảo mật không phụ thuộc tên header, mà phụ thuộc việc **giá trị dữ liệu chi phối cấu trúc header**.

Trong HTTP, lỗi này có thể được gọi là **HTTP header injection**; nếu làm sai ranh giới giữa header/body hoặc nhiều response, có thể dẫn đến **HTTP response splitting** trong những điều kiện phù hợp. Ngoài HTTP, việc chèn xuống dòng còn có thể ảnh hưởng **email headers, log records và những giao thức văn bản khác**.

**Không phải mọi chuỗi `%0D%0A` đều tạo lỗ hổng.** Phần lớn web frameworks hiện đại có cơ chế bảo vệ khi thiết lập header. Cần đánh giá chính xác **source → decode → API tạo header → proxy → client** trước khi xác định exploitability.

Bài thuộc chương **Header và CRLF** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module giới thiệu các lỗ hổng khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi ở SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các kỹ thuật phòng vệ gồm tham số hóa, output encoding, kiểm thử và kiểm soát theo ngữ cảnh. Ở đây, **sink** là bộ phân tích header/bản ghi và các tầng serialization, không phải SQL parser hay HTML parser.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Mô tả ý nghĩa của CR, LF và CRLF trong HTTP/1.x, log và email.
2. Phân biệt CRLF injection, HTTP header injection, response splitting, open redirect, request smuggling và log forging.
3. Nhận diện dữ liệu có CRLF sau URL decode, JSON decode, import dữ liệu hoặc truy xuất database.
4. Dùng **header APIs**, redirect/cookie/download builders và logger serializers thay cho ghép raw text protocol.
5. Áp dụng **validation theo field**, tránh biến dữ liệu người dùng thành header name, redirect target hoặc filename parameter ngoài ý định.
6. Kiểm tra ảnh hưởng của proxy, cache, HTTP/2/3 translation, email sender và worker bất đồng bộ.
7. Thiết kế unit/integration tests cho dữ liệu hợp lệ, CR/LF riêng lẻ, CRLF, percent-encoded values và các trường hợp phát sinh ở sink thứ hai.
8. Kết hợp kiểm soát CRLF với authorization, giới hạn tài nguyên, secret hygiene và output encoding.

## 2. HTTP/1.x phân cách header bằng CRLF như thế nào?

Một response HTTP/1.1 đơn giản có cấu trúc:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
X-Request-ID: req-42\r\n
Content-Length: 2\r\n
\r\n
OK
```

Trong biểu diễn trên, mỗi `\r\n` là hai bytes phân cách dòng. Một **dòng CRLF trống** đánh dấu kết thúc phần header và bắt đầu body. Bản hiển thị bằng chữ thường thấy:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
X-Request-ID: req-42
Content-Length: 2

OK
```

Khối mã thứ hai chỉ để con người đọc; nội dung trên wire không được hiểu là có thể tùy ý dùng LF đơn thay CRLF.

Nếu chương trình tạo response bằng **raw string concatenation**:

```javascript
// KHÔNG AN TOÀN: ví dụ mô tả anti-pattern.
const responseText =
  "HTTP/1.1 200 OK\r\n" +
  "X-Label: " + rawLabel + "\r\n" +
  "Content-Type: text/plain\r\n\r\n" +
  "OK";

// Không viết responseText trực tiếp vào raw socket.
```

thì `rawLabel` nằm ở vị trí mà ký tự `\r\n` có thể trở thành dấu phân cách của giao thức. **Dữ liệu bị nâng thành cú pháp** — bản chất chung của injection.

### 2.1. Mô hình ranh giới tin cậy

```mermaid
flowchart TD
    A["HTTP request / DB / queue / webhook"] --> B["Parser giải mã giá trị"]
    B --> C["Service chọn giá trị response"]
    C --> D{"Cách tạo header?"}
    D -->|"Ghép raw protocol"| E["CRLF có thể bị hiểu thành delimiter"]
    D -->|"Typed header API và field policy"| F["Giữ giá trị đúng vai trò dữ liệu"]
    E --> G["Proxy/cache/client nhận response"]
    F --> G
    G --> H["Header/body/cookie/redirect/log"]
```

Một hệ thống bảo vệ tốt cần xác định **điểm dữ liệu được chuyển vào header value**, và **API hoặc chính sách nào bảo đảm nó không thể đổi cấu trúc header**.

## 3. Thuật ngữ: cùng một dấu xuống dòng nhưng tác động khác nhau

| Khái niệm | Điều bị điều khiển | Điểm cần phân biệt |
| --- | --- | --- |
| **CRLF injection** | Dấu phân cách dòng hoặc bản ghi của giao thức | Khái niệm chung theo parser |
| **HTTP header injection** | Cấu trúc hoặc ngữ nghĩa header HTTP | Không nhất thiết tách được toàn bộ response |
| **HTTP response splitting** | Ranh giới header/body hoặc response | Phụ thuộc serializer, proxy và connection |
| **Log forging** | Dòng/bản ghi log | Có thể không ảnh hưởng HTTP response |
| **Email header injection** | Header của thông điệp email | Tuân RFC 5322/MIME, khác HTTP |
| **Open redirect** | Đích điều hướng | Có thể xảy ra mà không cần CR/LF |
| **HTTP request smuggling** | Ranh giới HTTP request qua nhiều hop | Thường liên quan framing/parser disagreement |
| **XSS** | HTML/JavaScript/DOM sink | Không đồng nhất với việc thêm HTTP header |
| **BOLA/IDOR** | Quyền truy cập đối tượng | Giá trị header đúng cú pháp không tạo authorization |

Ví dụ, một `Location` được thiết lập bằng API an toàn vẫn có thể trỏ tới website phishing ngoài chính sách. Đó là **lỗi redirect policy**; không cần CRLF injection. Ngược lại, một tên file chứa newline có thể gây lỗi header serialization dù nó không phải một URL.

## 4. Các hậu quả có thể có

### 4.1. Thêm hoặc làm sai header fields

Một giá trị chứa CRLF có thể làm bộ xử lý HTTP/1.x dễ tổn thương coi phần sau là một header mới. Header đó có thể ảnh hưởng caching, điều hướng, cookie hoặc cách diễn giải response.

Mức ảnh hưởng thực tế tùy **header được tạo tại vị trí nào, có bị overwrite không, middleware có kiểm tra không, proxy có normalize không**, và client xử lý duplicate/malformed fields thế nào.

### 4.2. Response splitting

Nếu một đoạn input khiến parser hiểu sai **điểm kết thúc header** hoặc phân ranh giới nhiều responses, hành vi có thể nghiêm trọng hơn chèn một field thông thường. Nhưng không thể kết luận response splitting chỉ từ việc giá trị chứa `\r\n`.

Cần chứng minh:
- Chuỗi đó thực sự đi vào wire hoặc parser downstream mà không bị từ chối.
- Nó làm thay đổi ranh giới message trong đúng phiên bản HTTP.
- Các bên liên quan hiểu message sai theo một cách có tác động bảo mật.
- Kết quả vượt ra ngoài hành vi hợp lệ của framework/ứng dụng.

### 4.3. Cache poisoning và thông tin sai người nhận

Nếu response metadata bị hiểu sai và cache lưu một response dưới key hoặc chính sách không chính xác, thông tin có thể bị phục vụ cho người khác. Đây là tình huống **cần điều kiện cache thực sự**, không phải hậu quả tất yếu của mọi CRLF injection.

### 4.4. Log forging

Một chuỗi input chứa newline được viết nguyên vào log dạng dòng có thể làm một sự kiện hiển thị như nhiều record. Nó khiến việc điều tra, cảnh báo hoặc parser logs hiểu sai dữ liệu.

### 4.5. Email header injection

Nếu mailer ghép `Subject`, `To` hoặc `Cc` bằng raw string, dữ liệu xuống dòng có thể tạo trường email ngoài dự kiến. Các mail libraries hiện đại thường cung cấp builders an toàn hơn, nhưng quyền **chọn người nhận** vẫn là chính sách nghiệp vụ riêng.

## 5. Nguồn dữ liệu có CRLF

Input không nhất thiết phải có hai bytes CRLF ở dạng nhìn thấy. Giá trị có thể đi qua các bước giải mã:

- Query parameter hoặc form value.
- JSON string với `\r`, `\n` hoặc `\u000d`, `\u000a`.
- Multipart upload filename.
- Request header do client/proxy gửi.
- Dữ liệu từ CRM/CMS, database, queue, webhook.
- Tên file, username, custom message, URL chuyển hướng.
- Dữ liệu import CSV/XML.
- Tool result hoặc model-generated text không đáng tin.
- Một bản ghi được lưu bằng SQL parameterization rồi về sau dùng làm header.

Ví dụ query URL:

```text
?label=Lan%0D%0AX-Demo-Marker%3A%20inserted
```

Framework query parser có thể decode `%0D%0A` thành ký tự CR + LF trong chuỗi `label`. Nếu ứng dụng kiểm tra **raw URL** trước decode rồi dùng **giá trị đã decode** để dựng header, validation đã chạy trên **một biểu diễn không tương đương**.

### 5.1. Dạng double encoding

```text
%0D%0A       -- sau percent-decoding -> CRLF
%250D%250A   -- sau một lần decode -> %0D%0A
             -- sau lần decode tiếp -> CRLF
```

Điều này không có nghĩa phải “decode liên tục cho đến khi hết ký tự percent”. Ngược lại, cần định nghĩa **mỗi tầng decode cái gì** và tránh một consumer phía sau giải mã lại một giá trị đã được validate theo hợp đồng khác.

### 5.2. JSON escape và ký tự thực

Trong JSON source, `"Lan\u000d\u000aNext"` là một biểu diễn hợp lệ cho chuỗi có CR và LF sau parse. Sau khi JSON parser chạy, validator phải xem **ký tự runtime thật**, không chỉ quét raw JSON bytes tìm `\r\n`.

### 5.3. Unicode và ký tự hiển thị tương tự newline

Một số Unicode characters có tác động xuống dòng/điều hướng hiển thị ở log hoặc UI, nhưng **không mặc nhiên tương đương CRLF bytes đối với HTTP parser**. Hãy xác định normalization/encoding theo format và parser thực tế; không suy đoán rằng mọi Unicode line separator đều gây HTTP header splitting.

## 6. HTTP/1.x khác HTTP/2 và HTTP/3

HTTP/1.x biểu diễn header fields thành những dòng văn bản có CRLF. HTTP/2 và HTTP/3 sử dụng **framing và biểu diễn header khác**, không truyền nguyên raw lines của HTTP/1.x trên wire.

Hệ quả:

1. Một mẫu “chèn CRLF thành một dòng HTTP/1.1” không thể coi là tương đương trên HTTP/2/3.
2. Tên/giá trị header vẫn có **quy tắc hợp lệ** ở các protocol hiện đại.
3. CDN hoặc reverse proxy có thể **chuyển HTTP/2/3 ở frontend sang HTTP/1.1 ở backend**.
4. Một thư viện ứng dụng có thể dựng text protocol/email/log ngoài HTTP.
5. Việc chuyển đổi protocol hoặc các parser khác nhau có thể tạo lỗi riêng cần test end-to-end.

Vì vậy, câu trả lời “frontend dùng HTTP/2 nên CRLF injection không thể xảy ra ở đâu nữa” là quá rộng. Cũng không nên báo cáo “HTTP/2 response splitting” chỉ vì request có `%0D%0A`: phải chứng minh **parser và tác động thực tế**.

### 6.1. Không nhầm với request smuggling

Request smuggling thường liên quan **sự bất đồng giữa các HTTP components về ranh giới message**, như cách diễn giải `Content-Length`, `Transfer-Encoding` hoặc chuyển đổi HTTP versions. CRLF có thể liên quan cú pháp header, nhưng **không đủ để mô tả hoặc chứng minh request smuggling**.

## 7. Quy tắc đầu tiên: không tự ghép raw HTTP header string

Anti-pattern:

```python
# KHÔNG NÊN: dựng protocol text bằng dữ liệu không tin cậy.
raw = (
    "HTTP/1.1 200 OK\r\n"
    "X-User-Label: " + display_name + "\r\n"
    "Content-Type: text/plain\r\n\r\n"
    "OK"
)
```

Ngay cả nếu có một hàm `escape`, code này vẫn buộc người phát triển tự bảo đảm rất nhiều quy tắc serialization, byte encoding, line termination, header names và framing.

**Ưu tiên framework response/header APIs**, ví dụ `res.setHeader` (Node.js), `HttpResponse` (Django), `HttpServletResponse.setHeader` (Java), `Response.Headers` (ASP.NET Core) hoặc `http.ResponseWriter.Header()` (Go).

Framework hiện đại thường có **header grammar checks**, nhưng chúng không thay thế:
- Validation field-specific.
- Authorization.
- URL/redirect policy.
- Cookie attributes và session policy.
- Filename handling.
- Log/email/queue safety.
- Giới hạn kích thước và tài nguyên.
- Kiểm tra proxy translation.

### 7.1. Header name phải do server quyết định

Không làm:

```javascript
// KHÔNG NÊN: client được chọn toàn bộ tên và giá trị headers.
for (const [name, value] of Object.entries(req.body.headers)) {
  res.setHeader(name, value);
}
```

Dù tên/giá trị đúng cú pháp, client vẫn có thể yêu cầu thay đổi `Cache-Control`, `Location`, `Content-Type`, CORS hoặc cookies theo cách ứng dụng không cho phép. Đây là **logic header injection** mà không cần CRLF.

Hãy đặt **header names cố định** trong code hoặc dùng allowlist tường minh cho đúng tính năng.

## 8. Validation theo từng header, không có một sanitizer chung

Một hàm kiểu:

```javascript
function removeNewlines(text) {
  return String(text).replace(/[\r\n]/g, "");
}
```

có thể khiến hai input khác nhau cùng thành một giá trị, che lỗi dữ liệu và **không xác nhận semantics còn hợp lệ**. Với ID, URL, token, filename hoặc chữ ký, việc xóa ký tự tự động có thể làm thay đổi ý nghĩa.

Nên ưu tiên **reject** giá trị không hợp đồng hơn là cố sửa nó.

| Header hoặc trường | Giá trị ứng dụng thực sự cần | Cách bảo vệ |
| --- | --- | --- |
| `X-Request-ID` | Một ID ASCII, ngắn | Regex/typed validator hoặc server-generated ID |
| `Location` | URL theo chính sách redirect | Parse URL, allowlist origin/path, redirect API |
| `Set-Cookie` | Cookie name/value và attributes có kiểu | Cookie API, policy attributes |
| `Content-Disposition` | Attachment và filename | Download/Content-Disposition builder |
| `Content-Type` | Media type do server chọn | Enum/allowlist, không lấy tự do từ client |
| `Cache-Control` | Policy cache của server | Cấu hình cố định theo route |
| `Access-Control-Allow-Origin` | Origin theo CORS policy | Check origin đáng tin, không reflect tùy ý |
| `X-Debug-Label` | Metadata rất hẹp, nếu thật cần | Không đưa raw user comment làm header |
| `Server-Timing` | Metrics theo cú pháp riêng | Builder/values có kiểu, không đưa text tự do |

### 8.1. Request ID

Một pattern `^[A-Za-z0-9_-]{1,64}$` phù hợp để minh họa request ID. Không cần cho ID chứa dấu cách, emoji, newline, JSON hoặc URL.

Nếu ID chỉ phục vụ tracing, **server tự sinh** là một lựa chọn đơn giản. Nếu nhận ID từ client, không dùng nó làm proof of identity hoặc authorization.

### 8.2. Location

`Location` có nghĩa URL, nên ngoài chặn CRLF còn cần:
- Chỉ chấp nhận scheme hợp lệ.
- Chính sách same-origin/host/path theo chức năng.
- Từ chối network-path reference `//other.example` nếu chỉ cho redirect nội bộ.
- Kiểm tra URI sau parser normalization.
- Không dùng `startsWith("https://trusted.example")` để xác thực host.
- Không dùng raw URL string từ client làm `Location` nếu không có policy.

**Open redirect có thể xảy ra hoàn toàn không cần CRLF.**

### 8.3. Set-Cookie

Cookie có cú pháp riêng và nhiều thuộc tính có ý nghĩa an ninh như `Secure`, `HttpOnly`, `SameSite`, `Path` và `Domain`. Không viết chuỗi `"Set-Cookie: name=" + rawValue`. Dùng cookie APIs, tên cố định, values được mã hóa theo quy tắc thư viện và options do server quyết định.

Không cho client tự chọn tên của cookie authentication hoặc attributes quan trọng.

### 8.4. Content-Disposition

Tên file tải xuống có thể chứa dấu nháy, ký tự Unicode, CR/LF, dấu phân cách đường dẫn hoặc ký tự không hợp header. Không nội suy filename vào raw string:

```text
Content-Disposition: attachment; filename="<raw-filename>"
```

Dùng **file response API** hoặc `Content-Disposition` builder hỗ trợ các tham số `filename`/`filename*` khi phù hợp, kiểm tra ký tự điều khiển và tên tải xuống. Tên file **hiển thị** khác với **storage path**. Dùng metadata do server cấp và kiểm tra quyền file trước khi stream.

### 8.5. Content-Type/CORS/Cache-Control

Đây là những field ảnh hưởng đến browser behavior, quyền hoặc caching. Chúng phải được **server lựa chọn theo chính sách**, không phải bản sao của một tham số người dùng dù tham số đó không chứa CRLF.

## 9. Node.js/Express: validation ID và header APIs

Ví dụ route nhận một request ID và phản hồi nó:

```javascript
import express from "express";

const app = express();

function parseRequestId(value) {
  if (
    typeof value !== "string" ||
    !/^[A-Za-z0-9_-]{1,64}$/.test(value)
  ) {
    throw new TypeError("Invalid request ID");
  }
  return value;
}

app.get("/status", (req, res) => {
  let id;
  try {
    id = parseRequestId(req.get("X-Request-ID"));
  } catch {
    return res.status(400).json({ error: "Invalid request ID" });
  }

  res.setHeader("X-Request-ID", id);
  res.type("text/plain");
  return res.send("OK");
});
```

Ý nghĩa:

1. Tên header do code sở hữu.
2. Giá trị là một ID ngắn, không thể chứa CR/LF.
3. `res.setHeader` chịu trách nhiệm serialization.
4. Response body được phát qua API của framework.
5. ID không được xem là bằng chứng người gọi đã được xác thực.

**Node.js hiện đại thường từ chối các giá trị header có CR/LF không hợp lệ**, chẳng hạn có thể ném lỗi như `ERR_INVALID_CHAR` khi set header. Đây là lớp bảo vệ tốt, nhưng không nên dựa riêng vào exception để quyết định URL policy, owner authorization hoặc điều kiện nghiệp vụ.

### 9.1. Không nuốt lỗi invalid header rồi chạy tiếp

```javascript
// KHÔNG NÊN.
try {
  res.setHeader("X-Label", rawUserLabel);
} catch {
  // ignored
}
```

Một request có header không hợp lệ nên nhận lỗi rõ ràng theo hợp đồng hoặc fallback do server tạo **trước khi commit response**. Không ghi lại nguyên raw multiline input trong log lỗi.

### 9.2. Redirect nội bộ qua parser và allowlist

```javascript
const APP_ORIGIN = "https://app.example.com";

function approvedReturnPath(input) {
  if (
    typeof input !== "string" ||
    input.length > 1024 ||
    /[\r\n]/.test(input)
  ) {
    throw new TypeError("Invalid return URL");
  }

  let url;
  try {
    url = new URL(input, APP_ORIGIN);
  } catch {
    throw new TypeError("Invalid URL");
  }

  const paths = new Set([
    "/dashboard",
    "/profile",
    "/orders",
  ]);

  if (
    url.origin !== APP_ORIGIN ||
    !paths.has(url.pathname)
  ) {
    throw new TypeError("Redirect not allowed");
  }

  return url.pathname + url.search + url.hash;
}

app.get("/complete", (req, res) => {
  let target;
  try {
    target = approvedReturnPath(req.query.next ?? "/dashboard");
  } catch {
    return res.status(400).send("Invalid target");
  }

  return res.redirect(303, target);
});
```

Lưu ý: URL parser có thể chuẩn hóa một số ký tự trong raw input. Nếu hợp đồng yêu cầu từ chối **bất kỳ CR/LF literal nào**, phải kiểm tra chúng trên giá trị đã query-decoded **trước khi parse URL**, như ví dụ. Nếu input đi qua middleware có decode khác, vẫn phải kiểm tra ở ranh giới cuối.

Đây là chính sách redirect rất hẹp; production cần kiểm tra cả route đích, authorization và các bước redirect tiếp theo.

## 10. Python/Django: header assignment và file responses

Django cung cấp `HttpResponse` để thiết lập headers, và các phiên bản hiện đại có cơ chế từ chối newline trong header values, thường qua `BadHeaderError`. Không vì vậy mà đưa mọi string chưa tin cậy thẳng vào header.

```python
import re
from django.http import HttpResponse, HttpResponseBadRequest

ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

def status_view(request):
    candidate = request.headers.get("X-Request-ID", "")

    if type(candidate) is not str or ID.fullmatch(candidate) is None:
        return HttpResponseBadRequest("Invalid request ID")

    response = HttpResponse(
        "OK",
        content_type="text/plain; charset=utf-8",
    )
    response["X-Request-ID"] = candidate
    return response
```

`response["X-Request-ID"]` đi qua header API. Regex kiểm tra contract ID, không phải cấu hình sanitizer chung.

### 10.1. Download filename

Để tải file, nên dùng `FileResponse` thay vì tự viết `Content-Disposition`:

```python
from django.http import FileResponse, Http404

def download_report(request, report_id):
    # Hàm nghiệp vụ minh họa phải kiểm tra tenant/owner/action.
    report = lookup_authorized_report(request.user, report_id)
    if report is None:
        raise Http404()

    source = open(report.storage_path, "rb")
    return FileResponse(
        source,
        as_attachment=True,
        filename=report.download_name,
    )
```

Dùng `filename` do repository/server cấp theo policy. **Không dùng filename làm storage path** và không dùng `as_attachment=True` để thay authorization.

### 10.2. Negative test Django

```python
import pytest
from django.http import HttpResponse
from django.core.exceptions import BadHeaderError

def test_newline_is_not_accepted_in_response_header():
    response = HttpResponse("OK")
    with pytest.raises(BadHeaderError):
        response["X-Demo"] = "hello\r\nX-Other: injected"
```

Test này phụ thuộc phiên bản/framework thực tế; nó kiểm chứng **một đường header assignment**, không đủ để xác minh custom raw sockets hoặc proxy.

## 11. Java Servlet và Spring: API response có kiểu

Ví dụ Jakarta Servlet:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.regex.Pattern;

public final class StatusHandler {
    private static final Pattern REQUEST_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    public void handle(
        HttpServletRequest request,
        HttpServletResponse response
    ) throws IOException {
        String value = request.getHeader("X-Request-ID");

        if (value == null || !REQUEST_ID.matcher(value).matches()) {
            response.sendError(400, "Invalid request ID");
            return;
        }

        response.setHeader("X-Request-ID", value);
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().write("OK");
    }
}
```

Không ghép `"X-Request-ID: " + rawValue + "\r\n"`. Không giả định mọi servlet container/phiên bản hành xử giống nhau khi gặp invalid values; hãy kiểm tra adapter thật.

Với Spring MVC, `ContentDisposition` builder phù hợp hơn việc tự escape filename:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;

ContentDisposition disposition =
    ContentDisposition.attachment()
        .filename(approvedFileName, StandardCharsets.UTF_8)
        .build();

HttpHeaders headers = new HttpHeaders();
headers.setContentDisposition(disposition);
```

`approvedFileName` phải qua chính sách tên và nguồn dữ liệu; builder không xác minh user có quyền xem file. Khi cần hỗ trợ Unicode filename và những phiên bản Spring khác nhau, cần test khả năng serialize/compatibility thực tế.

## 12. ASP.NET Core và Go: cùng nguyên tắc, API khác nhau

### 12.1. ASP.NET Core

```csharp
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Http;

static IResult StatusEndpoint(HttpContext context)
{
    string id = context.Request.Headers["X-Request-ID"].ToString();

    if (!Regex.IsMatch(id, @"\A[A-Za-z0-9_-]{1,64}\z"))
    {
        return Results.BadRequest("Invalid request ID");
    }

    context.Response.Headers["X-Request-ID"] = id;
    return Results.Text("OK", "text/plain");
}
```

Nếu input header có nhiều values, chuyển `StringValues` sang string có thể tạo representation đặc biệt; hãy từ chối multiple values nếu contract yêu cầu đúng một ID. Với redirect, cookie, file response, ưu tiên helpers do ASP.NET Core cung cấp và kiểm tra chính sách riêng.

### 12.2. Go `net/http`

```go
package handlers

import (
    "fmt"
    "net/http"
    "regexp"
)

var requestID = regexp.MustCompile("^[A-Za-z0-9_-]{1,64}$")

func Status(w http.ResponseWriter, r *http.Request) {
    value := r.Header.Get("X-Request-ID")
    if !requestID.MatchString(value) {
        http.Error(w, "Invalid request ID", http.StatusBadRequest)
        return
    }

    w.Header().Set("X-Request-ID", value)
    w.Header().Set("Content-Type", "text/plain; charset=utf-8")
    w.WriteHeader(http.StatusOK)
    _, _ = fmt.Fprint(w, "OK")
}
```

Đoạn code dùng `Header.Set` chứ không tự viết HTTP status/header lines. Với Go, vẫn cần test behavior của `net/http` khi gặp invalid header values và cách middleware/proxy dùng chúng. Để thiết lập cookie, dùng `http.SetCookie` với `http.Cookie`; redirect dùng `http.Redirect` sau URL policy.

**Tất cả ví dụ đều có phạm vi:** cách validation ID không có nghĩa có thể dùng lại cho URL, cookie, filename hoặc MIME type.

## 13. Email header injection

Các header của email, ví dụ `From`, `To`, `Cc`, `Subject`, cũng có cấu trúc dòng. Tự nối raw email message là một anti-pattern:

```python
# KHÔNG NÊN: raw email message từ input.
raw = (
    "From: noreply@example.com\r\n"
    "To: " + recipient + "\r\n"
    "Subject: " + subject + "\r\n\r\n"
    "Email body"
)
```

Cách an toàn hơn dùng thư viện email có cấu trúc:

```python
from email.message import EmailMessage

def build_confirmation(verified_recipient: str, subject: str):
    if (
        type(subject) is not str or
        len(subject) > 160 or
        "\r" in subject or
        "\n" in subject
    ):
        raise ValueError("Invalid subject")

    if (
        type(verified_recipient) is not str or
        "\r" in verified_recipient or
        "\n" in verified_recipient
    ):
        raise ValueError("Invalid recipient")

    message = EmailMessage()
    message["From"] = "noreply@example.com"
    message["To"] = verified_recipient
    message["Subject"] = subject
    message.set_content("Order confirmed.")
    return message
```

`verified_recipient` phải được **xác thực và cấp quyền nhận thông tin** ở service layer. Không chỉ dựa vào việc địa chỉ không chứa CRLF mà gửi dữ liệu tài chính cho một hộp thư tùy ý.

Không dùng chung một phép HTML escaping để tạo RFC 5322 header; MIME/email serializers có quy tắc riêng.

## 14. Log injection / log forging

Một hệ thống audit có thể ghi:

```text
2026-11-30T00:00:00Z level=WARN event=login_failed user=alice
```

Nếu logger nối raw user input vào dòng, CR/LF từ input có thể hiển thị thành một dòng khác. Tác động có thể là làm giả thứ tự sự kiện, làm parser SIEM hiểu nhầm trường hoặc gây log amplification.

### 14.1. Structured logging

Ưu tiên logger/handler serialize theo một định dạng cấu trúc như JSON, với **ký tự điều khiển được escape trong string values**:

```python
import json
import logging

logger = logging.getLogger(__name__)

def log_rejected_login(event_id: str, user_agent: str):
    record = {
        "event": "login_rejected",
        "event_id": event_id,
        "user_agent": user_agent[:512],
    }
    logger.warning(
        "%s",
        json.dumps(
            record,
            ensure_ascii=True,
            separators=(",", ":"),
        ),
    )
```

`json.dumps` giúp newline trong `user_agent` được biểu diễn như dữ liệu JSON. Cần xác minh **toàn pipeline logging**: formatter, collector, SIEM, truncation, metadata fields và secret redaction.

Structured logging **không tự bảo vệ thông tin nhạy cảm**: không log session tokens, cookies, API keys hoặc nội dung yêu cầu riêng tư không cần thiết.

### 14.2. Một text sink cũ chỉ chấp nhận một dòng

Nếu hệ thống thực sự cần single-line log values, có thể hiển thị control characters dưới dạng escape notation:

```python
def single_line(value: str, max_chars: int = 256) -> str:
    if type(value) is not str:
        raise TypeError("Text required")

    out = []
    for char in value[:max_chars]:
        if char == "\r":
            out.append("\\r")
        elif char == "\n":
            out.append("\\n")
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            out.append("?")
        else:
            out.append(char)
    return "".join(out)
```

Đây là một **serializer cho log display**, không phải hàm làm an toàn mọi HTTP header, email, URL hay SQL query. Cần xét thêm Unicode bidi/line separators nếu hệ thống log viewer có nguy cơ hiển thị đánh lừa.

## 15. URL encoding, HTML encoding và header encoding là ba việc khác nhau

Không dùng `encodeURIComponent` cho một HTTP header value bất kỳ rồi tuyên bố an toàn. Hàm này dành cho **một thành phần URL**, không phải grammar của `Set-Cookie`, `Content-Disposition` hay `X-Request-ID`.

Tương tự:
- **HTML escaping** bảo vệ khi giá trị đi vào HTML source.
- **URL component percent-encoding** giữ dấu `&`/`?`/`#` trong dữ liệu URL.
- **Header builders/field validation** giữ giá trị trong grammar HTTP header.
- **JSON encoding** giữ dữ liệu trong JSON string.
- **Email MIME encoding** xử lý header/body của thông điệp email.
- **Log serializer** giữ ranh giới bản ghi.

**Dữ liệu đã an toàn cho một sink vẫn có thể nguy hiểm với sink tiếp theo.** Một field đã HTML-escape không thể tự được xem như request ID hợp lệ; một URL đã encode đúng không chứng minh nó thuộc origin được phép.

## 16. Header values với ký tự điều khiển và backward compatibility

HTTP field value có quy tắc cú pháp riêng; CR/LF không phải dữ liệu tùy ý được chấp nhận ở vị trí giá trị. Legacy HTTP từng có một số dạng **folded header lines (obs-fold)**, nhưng việc hỗ trợ tương thích không phải lý do cho client đưa multiline values vào một field.

Không xây chính sách kiểu:
- “Cho CRLF nếu theo sau là space hoặc tab.”
- “Chỉ cấm `\r\n` nhưng cho LF đơn.”
- “Chỉ cấm `%0d%0a` trong raw request URI.”
- “Nếu invalid thì cắt bỏ newline rồi cố gửi header.”
- “Thêm dấu nháy quanh input sẽ sửa được HTTP grammar.”

Nên định nghĩa **schema ngắn và rõ**. Với field bắt buộc là ID, chỉ nhận ID. Với filename/URL, dùng serializer chuyên biệt.

### 16.1. Kiểm soát kích thước headers

Một giá trị có thể không chứa CRLF nhưng vẫn dài hàng megabyte hoặc tạo nhiều duplicate fields, dẫn tới lỗi ở proxy, RAM/log tăng và DoS. Tùy endpoint:
- Giới hạn request header count/byte size.
- Giới hạn response metadata/filename/redirect URL.
- Không reflect headers không cần thiết.
- Giới hạn số lượng cookies.
- Phân biệt HTTP header errors với lỗi nghiệp vụ trong telemetry.
- Thiết lập quota/throttle cho request gây lỗi liên tục.

**Chặn CRLF chỉ là một phần của header security và availability.**

## 17. Second-order CRLF injection: dữ liệu đã lưu vẫn chưa an toàn

Ví dụ:

```text
Bước 1: Người dùng tạo tên báo cáo trong form.
Bước 2: Backend lưu bằng prepared statement trong database.
Bước 3: Worker nền đọc tên báo cáo.
Bước 4: Worker tạo file download hoặc email từ tên đó.
Bước 5: Tên được đưa vào Content-Disposition/Subject/log.
```

Việc lưu bằng SQL parameterization ngăn SQL injection ở bước 2, **không biến giá trị tên báo cáo thành một HTTP/email header hợp lệ** ở bước 5.

Bảo vệ:
- Định nghĩa schema metadata ở nơi nhập dữ liệu.
- Không giả định dữ liệu từ DB/queue/CMS tự trở nên trusted.
- Áp dụng validation/serialization **ở sink sau cùng**.
- Sử dụng một builder nhất quán trong mọi web/worker endpoints.
- Có test filename, Unicode, newline và nguồn cũ.
- Kiểm tra đường preview/email/PDF/render khác nhau có serializer riêng.
- Không log toàn bộ input khi bị từ chối.

## 18. Proxy/CDN, cache và chuyển đổi giao thức

Một response thường đi qua:

```mermaid
flowchart LR
    A["Client"] --> B["CDN/WAF"]
    B --> C["Reverse proxy"]
    C --> D["Application server"]
    D --> E["Header builder"]
    E --> C
    C --> B
    B --> A
    F["Log/APM"] --- C
    F --- D
```

Cần trả lời:
1. Client dùng HTTP/1.1, HTTP/2 hay HTTP/3?
2. CDN/proxy dùng phiên bản gì khi gọi backend?
3. Header names/values có bị chuyển encoding hoặc normalize?
4. Proxy có chấp nhận, gộp hay từ chối duplicate/malformed fields?
5. Application có tạo file/redirect/cookie qua API đúng không?
6. CDN có cache response chứa dữ liệu riêng hoặc `Set-Cookie` không?
7. Log có lưu raw values từ client hoặc response không?
8. Nếu middleware thay đổi header sau validation, policy có còn đúng không?

Một test chỉ chạy local framework không thể chứng minh an toàn trên toàn tuyến production. Đồng thời không nên khẳng định mọi reverse proxy luôn có thể bị response splitting; phải kiểm tra hành vi thực tế.

## 19. CRLF injection không thay thế kiểm tra quyền

Một request ID hợp lệ không chứng minh user đã được xác thực. Một URL `/orders/O-123` hợp lệ không cho phép đọc đơn hàng đó. Một filename có header escaping đúng không cho phép tải file của tenant khác.

Cần **subject/action/resource/tenant authorization**:
- Ai có quyền yêu cầu download?
- File nào thuộc user/tenant?
- Ai được nhận email?
- Ai có quyền đặt redirect target hoặc thay cookie?
- Dữ liệu nào được phép cache?
- Cookie/session có những thuộc tính bảo mật gì?
- Có secret nào bị đưa vào URL/header/log không cần thiết?

Một lỗi header injection được sửa nhưng chức năng vẫn gửi dữ liệu riêng cho sai người nhận là **chưa an toàn về tổng thể**.

## 20. Kiểm thử: unit tests cho value schema

### 20.1. Node.js

```javascript
import test from "node:test";
import assert from "node:assert/strict";

function parseRequestId(value) {
  if (
    typeof value !== "string" ||
    !/^[A-Za-z0-9_-]{1,64}$/.test(value)
  ) {
    throw new TypeError("Invalid request ID");
  }
  return value;
}

test("accepted IDs", () => {
  assert.equal(parseRequestId("req-42"), "req-42");
  assert.equal(parseRequestId("abc_123"), "abc_123");
});

test("rejects newline and non-ID syntax", () => {
  const bad = [
    "req\r\nX-Demo: added",
    "req\nnext",
    "req\rnext",
    "req%0D%0AX-Demo",
    "",
    "with space",
    "a".repeat(65),
    null,
    ["req-42"],
  ];
  for (const value of bad) {
    assert.throws(() => parseRequestId(value), TypeError);
  }
});
```

Test này bảo vệ hợp đồng **một loại header value**. Nó chưa chứng minh `Location` hoặc `Content-Disposition` cũng an toàn: mỗi header cần tests theo grammar riêng.

### 20.2. Django

```python
import re
import pytest

ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

def is_valid_request_id(value):
    return (
        type(value) is str and
        ID_PATTERN.fullmatch(value) is not None
    )

@pytest.mark.parametrize("value", [
    "req\r\nX-Demo: added",
    "req\nnext",
    "req\rnext",
    "req%0D%0A",
    "a" * 65,
    "",
    None,
])
def test_invalid_request_ids(value):
    assert not is_valid_request_id(value)
```

### 20.3. Django header guard

```python
import pytest
from django.http import HttpResponse
from django.core.exceptions import BadHeaderError

def test_header_api_rejects_crlf():
    response = HttpResponse("OK")
    with pytest.raises(BadHeaderError):
        response["X-Demo"] = "hello\r\nX-Other: added"
```

Những lỗi cụ thể có thể khác theo framework/version; test cần xác minh **trên phiên bản triển khai**. Nếu framework luôn từ chối mọi header và test chỉ bắt exception chung, có thể bỏ sót việc cấu hình hỏng; phải có cả **positive test** với giá trị hợp lệ.

## 21. Ma trận kiểm thử theo điểm sử dụng

| Tình huống | Ranh giới | Kỳ vọng |
| --- | --- | --- |
| ID ASCII ngắn | Custom header | Một field với giá trị đúng |
| ID có CRLF | Header value | Bị từ chối |
| ID có LF đơn | Header value | Bị từ chối |
| ID có CR đơn | Header value | Bị từ chối |
| Query có `%0D%0A` | URL parser → header | Không tạo field khác |
| Query có `%250D%250A` | Multi-stage decoding | Không đổi semantics qua decode lặp |
| JSON escape `\u000d\u000a` | JSON parser → header | Từ chối trên runtime value |
| Input có Unicode line separator | Log/HTTP output | Policy riêng theo parser |
| Dữ liệu từ DB có newline | Second-order use | Áp dụng cùng validation |
| Filename có newline | Content-Disposition | Builder xử lý/từ chối |
| Filename Unicode | Content-Disposition | Mã hóa tương thích header |
| Filename có path separator | Download | Không ảnh hưởng storage path |
| `next=/dashboard` | Redirect | Được phép |
| `next=//outside.example` | Redirect | Từ chối với same-origin policy |
| `next=javascript:...` | Redirect | Từ chối |
| Client tự chọn header name | Header map | Không cấp phép nếu ngoài allowlist |
| Cookie value có delimiter lạ | Cookie API | Không ghép raw `Set-Cookie` |
| HTTP/1.1 local | Serializer | Không thêm header/body ngoài dự kiến |
| HTTP/2 frontend, HTTP/1.1 backend | Proxy translation | Semantics nhất quán |
| Header duplicate | Proxy/framework | Hợp đồng rõ ràng |
| Header quá dài | Availability | Giới hạn size |
| User-Agent có CRLF | Audit log | Không tạo bản ghi giả |
| Email subject có newline | Email API | Từ chối |
| File thuộc tenant khác | Authorization | Không stream file |
| Response có cache | CDN/cache | Không trả dữ liệu sai principal |
| Library/proxy nâng cấp | Regression | Test end-to-end chạy lại |

Test **response output** phải kiểm tra tên, số lượng, giá trị headers và semantics; không assert “không tồn tại `\r\n` trong toàn bộ HTTP/1.1 response” vì CRLF là delimiter hợp lệ của response thật.

## 22. Integration tests: kiểm tra toàn tuyến thay vì chỉ kiểm tra regex

Với một endpoint thực, nên test theo thứ tự:

1. **Positive:** request bình thường trả status, body và headers như dự kiến.
2. **Negative:** giá trị đã URL-decode có CR, LF hoặc CRLF bị từ chối hoặc không phản hồi ở header.
3. **Header count:** không có field `X-Demo-Marker` ngoài ý định.
4. **Boundary:** content body và response framing không bị thay đổi.
5. **Redirect:** Location chỉ có destination hợp lệ; không có open redirect.
6. **Download:** Content-Disposition chuẩn với filename Unicode/quotes/newlines và không lộ storage path.
7. **Cookie:** không có cookie không mong muốn; attributes đúng policy.
8. **Proxy:** kiểm tra HTTP/1.1, HTTP/2/3 route, CDN/gateway/proxy translation thật.
9. **Logs:** raw multiline input không tạo event giả trong collector/SIEM.
10. **Email:** subject/recipient không thể được ghép thành header ngoài ý định.
11. **Second-order:** giá trị từ database/queue vẫn đi qua header builder.
12. **Authorization:** dữ liệu của tenant khác không được phục vụ dù headers hoàn toàn hợp lệ.
13. **Quota:** header size, response size, rate limit và số lượng request lỗi không gây DoS.
14. **Regression:** chạy lại sau khi thay server, HTTP client, proxy, logger, mail library.

Chỉ dùng dữ liệu giả trong môi trường được phép. Các case kiểm thử CRLF không yêu cầu truy cập tài liệu riêng tư hoặc làm rối một cache production.

## 23. Tình huống tổng hợp: hệ thống tải báo cáo

Một dashboard có API:

```text
GET /reports/R-42/download
```

Người dùng có thể đặt tên hiển thị cho báo cáo. Ứng dụng cần trả file CSV với `Content-Disposition` và ghi log truy cập.

**Thiết kế có rủi ro:**

```javascript
// Pseudocode sai: tên report và dữ liệu redirect bị nối raw.
const headers =
  "Content-Disposition: attachment; filename=\"" +
  report.displayName + "\"\r\n" +
  "Location: " + req.query.returnTo + "\r\n";

rawSocket.write(headers);
```

Lỗi:
- Filename trở thành một phần raw header grammar.
- Không có encoding cho tên Unicode hoặc dấu nháy.
- `returnTo` có thể tùy ý đổi đích redirect.
- Response tải file không nhất thiết phải có Location.
- Có thể thiếu kiểm tra quyền report và thư mục storage.
- Log report name có thể chứa newline từ DB.

**Thiết kế phù hợp:**

```mermaid
flowchart TD
    A["GET /reports/{id}/download"] --> B["Authenticate principal"]
    B --> C["Lookup report + tenant/ACL"]
    C --> D{"Được download?"}
    D -->|"Không"| E["403/404 theo policy"]
    D -->|"Có"| F["Chọn storage key nội bộ"]
    F --> G["Tên tải về có schema/fallback"]
    G --> H["Framework file response API"]
    H --> I["Header hợp lệ + file stream"]
    B --> J["Audit event với ID server tạo"]
    J --> K["Structured log không có CRLF records giả"]
```

Các bước:
1. Xác thực và kiểm tra quyền download.
2. Tra storage path từ repository; không lấy raw file path từ query.
3. Xác định MIME từ loại file được phép, không từ tên user.
4. Chọn download filename theo policy hoặc tên do server cấp.
5. Dùng file response/Content-Disposition builder.
6. Không ghép raw headers, không cho input chọn header names.
7. Nếu UI cần quay lại, xử lý redirect ở route riêng với origin/path allowlist.
8. Ghi audit theo cấu trúc; không log raw multiline metadata.
9. Không để cache phục vụ file riêng cho người khác.
10. Test CR/LF, Unicode, quotes, path separator, storage ownership và proxy.

**CRLF injection chỉ là một ranh giới.** Nếu file response đã đúng cú pháp nhưng user vẫn tải được báo cáo của người khác thì authorization vẫn lỗi.

## 24. Những anti-pattern và phương án thay thế

| Anti-pattern | Vì sao sai? | Thay bằng |
| --- | --- | --- |
| Tự nối raw HTTP response | CRLF được hiểu như protocol delimiter | Framework header/response APIs |
| Xóa newline rồi chấp nhận mọi string | Thay đổi giá trị, thiếu semantics | Reject + field-specific schema |
| Chỉ tìm `%0D%0A` ở raw request | Có decode ở tầng khác | Validate parsed value trước sink |
| Decode URL nhiều lần tùy tiện | Có thể thay đổi ý nghĩa sau check | Pipeline parse/validate/serialize thống nhất |
| HTML-escape header value | Dùng encoder sai ngữ cảnh | Header-specific builder |
| `encodeURIComponent` cho mọi header | URL encoding không giải quyết cookie/header grammar | Typed header API |
| Tự ghép `Set-Cookie` | Cookie grammar có attributes | Cookie builder |
| Tự ghép filename vào Content-Disposition | Quotes/Unicode/CRLF phức tạp | File response builder |
| `Location` bằng raw URL client | Open redirect | URL parser + origin/path policy |
| Client quyết định tên headers | Hợp lệ về syntax vẫn có thể sai quyền | Header-name allowlist |
| Log trực tiếp raw User-Agent | Multiline log forging | Structured/single-line logging |
| Tự nối RFC 5322 email | Email có cấu trúc dòng riêng | EmailMessage/MIME builder |
| Chỉ test backend local | Proxy có parser riêng | End-to-end integration |
| Nghĩ HTTP/2 loại mọi nguy cơ header | Gateway có thể dịch HTTP versions | Test translation/consumer |
| Coi CRLF là request smuggling tự động | Smuggling cần framing disagreement | Phân biệt threat models |
| Reflect secret trong header/log | Encoding không phải bảo mật bí mật | Data minimization |
| Header value hợp lệ nên bỏ authz | Cú pháp không cấp quyền | Subject/action/resource ACL |

## 25. Checklist code review

Khi review một luồng có header, email hoặc log:

1. **Source:** giá trị đến từ query, JSON, request header, upload, DB, queue hay bên thứ ba?
2. **Decode:** validation chạy trên chuỗi cuối cùng sau parse/normalization chưa?
3. **CR/LF:** có kiểm soát `\r`, `\n` và control characters ngoài schema?
4. **Header names:** có cố định hoặc allowlist?
5. **Header values:** có kiểu, length, charset và semantics riêng?
6. **Raw protocol:** có code tự nối HTTP/1.x lines, SMTP headers hoặc custom text protocol?
7. **API:** đã dùng setHeader, cookie builder, redirect API, file response builder?
8. **Location:** URL được parse và xét scheme/origin/path?
9. **Cookie:** các attributes được server quyết định?
10. **Content-Disposition:** filename, Unicode, quotes, path separators được xử lý?
11. **Duplicate fields:** framework/proxy xử lý thế nào?
12. **HTTP versions:** có HTTP/2/3→HTTP/1.1 translation hoặc reverse proxy khác?
13. **Logs:** có structured serializer và kiểm soát raw line breaks?
14. **Email:** có ngăn multiline Subject/To/Cc/From và recipient authorization?
15. **Second-order:** dữ liệu từ DB/queue có được validate tại nơi sử dụng?
16. **Authorization:** ID và file/route đúng cú pháp có được kiểm tra owner/tenant/role?
17. **Secret hygiene:** có đưa session/API token hoặc thông tin riêng vào header/log?
18. **Limits:** số lượng/kích thước header và request quota đã rõ?
19. **Testing:** positive/negative tests trên server và proxy thực?
20. **Upgrades:** có regression tests khi cập nhật framework/logger/mailer/proxy?

Không dừng ở câu hỏi “đã xóa newline chưa?”. Cần trả lời **giá trị này thuộc field nào, parser nào xử lý tiếp và ai có quyền tác động tới nó**.

## 26. Câu hỏi tự đánh giá

1. CR, LF và CRLF tương ứng với những bytes nào?
2. HTTP/1.x dùng CRLF làm delimiter ở đâu?
3. `%0D%0A` có thể thành CRLF thật sau bước nào?
4. Vì sao kiểm tra raw query trước decode có thể sai?
5. Header injection khác response splitting thế nào?
6. Vì sao HTTP/2 không dùng raw CRLF headers nhưng vẫn cần test proxy translation?
7. `Location` không có CRLF vẫn có thể mắc lỗi nào?
8. Vì sao Content-Disposition filename cần builder riêng?
9. Tên file tải xuống khác storage path ở điểm nào?
10. Tại sao một request ID cần regex chặt thay vì xóa CRLF?
11. Vì sao cookie và CORS không được do client chọn dù header syntax hợp lệ?
12. Log multiline có thể gây khó khăn gì cho audit?
13. Structured logging có tự che token/secret không?
14. Vì sao XML/SQL/HTML đã escape không khiến dữ liệu tự an toàn cho HTTP headers?
15. Header values có thể gây DoS thế nào dù không chứa CRLF?
16. Một HTTP response hợp lệ có CRLF, vậy kiểm thử “không có CRLF ở response” sai ở đâu?
17. Stored report name có thể gây CRLF injection lúc download như thế nào?
18. CRLF injection có luôn đồng nghĩa request smuggling không?
19. Trong route download, kiểm tra owner/tenant liên quan gì tới header safety?
20. Những tầng nào cần kiểm thử ngoài web framework?

## 27. Tổng kết

**CRLF injection** xuất hiện khi ký tự xuống dòng do nguồn không tin cậy cung cấp trở thành **dấu phân cách dòng, trường header hoặc bản ghi** trong parser phía sau. Trong HTTP/1.x, nó có thể gây header injection, và trong những điều kiện cụ thể có thể dẫn tới response splitting. Cùng nguyên lý dữ liệu bị hiểu thành cú pháp có thể ảnh hưởng **email headers và logs**, dù mỗi định dạng có quy tắc khác nhau.

Phòng vệ cốt lõi gồm **không tự tạo raw protocol strings**, dùng **header/redirect/cookie/download/email APIs**, từ chối values ngoài **schema theo từng field**, kiểm tra ở **ranh giới sau khi dữ liệu được decode**, và test đúng parser/framework/proxy trên tuyến production. Không dùng HTML escaping hay URL encoding làm bộ mã hóa header chung.

Cuối cùng, **header syntax đúng không thay thế authorization**. Một filename hợp lệ vẫn có thể thuộc tài liệu người dùng không được phép tải, một redirect URL hợp lệ vẫn có thể trỏ sai origin, và một request ID đúng regex không chứng minh danh tính. Phải kết hợp quyền dữ liệu, cache policy, output encoding và log hygiene.

Câu hỏi quan trọng nhất khi review: **“Có nơi nào dữ liệu người dùng chứa CR/LF sẽ được hiểu thành *ranh giới header hoặc bản ghi* thay vì giữ nguyên vai trò *giá trị*, và API cùng validation nào cưỡng chế ranh giới đó?”**
