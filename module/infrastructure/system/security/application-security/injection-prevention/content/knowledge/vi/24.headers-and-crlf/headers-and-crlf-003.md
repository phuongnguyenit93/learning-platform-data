# Response splitting: ngăn dữ liệu không tin cậy chia tách phản hồi HTTP

## 1. Response splitting là gì?

**HTTP response splitting** là một dạng injection ở ranh giới **dữ liệu ứng dụng → cấu trúc phản hồi HTTP**. Lỗ hổng xuất hiện khi một chuỗi không đáng tin được đưa vào vùng định dạng phản hồi, đặc biệt là **tên hoặc giá trị HTTP header**, và các ký tự điều khiển trong chuỗi đó bị một thành phần xử lý như **dấu phân cách giao thức** thay vì dữ liệu thông thường.

Trong HTTP/1.x, các dòng trạng thái và header được biểu diễn bằng các dòng văn bản, kết thúc theo quy tắc **CRLF**:

- **CR** — carriage return, byte `0x0D`, thường ký hiệu `\r`.
- **LF** — line feed, byte `0x0A`, thường ký hiệu `\n`.
- **CRLF** — chuỗi hai byte `\r\n`.
- Một dòng trống `\r\n\r\n` đánh dấu kết thúc phần header và bắt đầu phần body trong biểu diễn HTTP/1.x.

Nếu ứng dụng ghép raw input vào response header rồi một tầng giao thức xử lý `\r\n` như dấu xuống dòng, người gửi có thể làm xuất hiện một **header khác ngoài ý định**. Nếu phần đầu/body hoặc ranh giới phản hồi còn bị diễn giải sai, đây có thể trở thành **response splitting** theo nghĩa chặt hơn.

Ví dụ mô hình, chỉ dùng một giá trị thử nghiệm vô hại:

~~~text
Ứng dụng dự định:
  X-Preview: <user_value>

Giá trị do client cung cấp (viết bằng escape notation):
  ok\r\nX-Demo: injected

Nếu ứng dụng nối raw và transport chấp nhận các dấu xuống dòng:
  X-Preview: ok
  X-Demo: injected
~~~

Tại ví dụ này, **header `X-Demo` không được code server cố ý tạo**. Đây là minh họa *header injection*. Mức độ tiến tới response splitting đầy đủ phụ thuộc **HTTP version, thư viện gửi response, reverse proxy, cache và cách xử lý message framing**; không được kết luận chỉ từ một dấu xuống dòng rằng attacker luôn tạo được phản hồi HTTP thứ hai.

**Hướng phòng vệ:** không tự lắp chuỗi phản hồi HTTP từ dữ liệu ngoài; dùng API header của framework, xác định **header name** cố định, validate **giá trị theo contract** và từ chối CR/LF/control characters khi không hợp lệ. Với các header có cú pháp riêng như `Location`, `Set-Cookie`, `Content-Disposition`, phải dùng builder/encoder theo **ngữ nghĩa của từng header**, không một hàm escape chung.

Bài **“Response splitting”** thuộc chương **“Header và CRLF”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu các lỗ hổng injection khi dữ liệu ngoài bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Ở đây, interpreter chính là **bộ dựng và phân tích thông điệp HTTP**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt CR, LF, CRLF và vai trò của chúng trong HTTP/1.x.
2. Phân biệt **header injection**, **response splitting**, **cache poisoning** và **request smuggling**.
3. Xác định các nguồn untrusted data thường đi vào `Location`, `Content-Disposition`, custom headers và `Set-Cookie`.
4. Hiểu vì sao các API/framework HTTP hiện đại thường từ chối newline trong header nhưng vẫn cần validation nghiệp vụ.
5. Thiết kế header name/value theo allowlist, dùng API/builders và encoding đúng context.
6. Đánh giá hệ thống có HTTP/2, HTTP/3, proxy, CDN và downgrade sang HTTP/1.
7. Viết test an toàn cho CRLF, URL decoding, Unicode, cookie, filename, redirect và cache policy.

## 2. Cấu trúc một phản hồi HTTP/1.1

HTTP/1.1 có thể được minh họa dưới dạng các dòng ký tự:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store
X-Request-Id: req_123

Hello
~~~

Trong biểu diễn trên, **mỗi dòng phần header kết thúc bằng CRLF**, còn dòng trống giữa các header và body tương ứng với `\r\n\r\n`. Ví dụ trình bày trong code block không cho thấy trực tiếp bytes CR/LF; chúng được hiểu theo format giao thức.

Những yếu tố quan trọng:

- **Status line** và HTTP headers có cú pháp được định nghĩa bởi giao thức.
- Header field có **name** và **value** với quy tắc riêng.
- Một ứng dụng có thể chọn thêm một số headers, nhưng không nên cho dữ liệu client quyết định cấu trúc framing.
- Phần body có thể là JSON, HTML, nhị phân hoặc stream, với encoding và message framing tương ứng.
- Client, reverse proxy, web server và CDN có thể tham gia vào chuỗi xử lý một response.

### 2.1. Tại sao CRLF quan trọng?

Trong một đoạn text thông thường, xuống dòng chỉ là dữ liệu. Nhưng nếu parser HTTP/1.x sử dụng chuỗi ấy để xác định **điểm kết thúc một header**, dữ liệu đã chuyển vai trò thành **delimiter của giao thức**.

Đây là cùng nguyên tắc với các dạng injection khác:

| Ngữ cảnh | Cấu trúc điều khiển | Biện pháp chính |
| --- | --- | --- |
| SQL | Query syntax / operators | Parameter binding |
| OS command | Shell grammar / argv options | API trực tiếp, argv, option policy |
| LDAP/XPath | Filter/expression grammar | Binding hoặc escaping đúng context |
| HTML | Tags/attributes/script contexts | Contextual output encoding |
| Template/EL | Expression/template source | Mẫu tin cậy, variables |
| **HTTP response** | Header lines / message framing | Header APIs, field validation, không ghép raw protocol |

### 2.2. CRLF khác LF đơn lẻ

HTTP/1.x xác định CRLF là dấu kết thúc dòng trong biểu diễn chuẩn. Một số server/parser lịch sử hoặc đường trung gian có thể xử lý LF đơn lẻ khác nhau. Vì vậy, **không chỉ từ chối đúng cặp `\r\n`** mà vẫn để `\r` hoặc `\n` riêng lẻ đi qua.

Đối với một custom header chỉ chứa request ID dạng ASCII, không có lý do để chấp nhận bất kỳ control character nào. Việc từ chối cả CR và LF riêng lẻ là quyết định đơn giản, dễ test.

## 3. Header injection và response splitting: quan hệ nhưng không đồng nhất

Hai thuật ngữ thường xuất hiện cùng nhau, nhưng nên phân biệt chính xác:

**Header injection** xảy ra khi input khiến ứng dụng hoặc một thành phần HTTP tạo/diễn giải thêm header hoặc thay đổi giá trị header ngoài ý định.

**Response splitting** là tình huống nghiêm trọng hơn hoặc cách gọi bao quát lịch sử khi input khiến **ranh giới giữa các phần của phản hồi HTTP** bị nhầm lẫn, có thể dẫn tới việc một bên nhận giải mã như nhiều phản hồi hoặc gắn nội dung phản hồi không đúng với request. Tính khả thi phụ thuộc vào khả năng framing của các thành phần liên quan.

Một chuỗi chứa newline trong `X-Preview` có thể gây lỗi validation, bị framework từ chối, hoặc trong một implementation yếu, tạo thêm một header. **Không phải mọi sự kiện như vậy đều chứng minh có thể tạo một response HTTP thứ hai**.

### 3.1. Các tác động có thể có

Tùy cấu hình và sink, các hệ quả có thể gồm:

1. **Header ngoài ý định:** thay đổi những trường lẽ ra chỉ do server quyết định.
2. **Cache behavior sai:** một cache trung gian có thể hiểu metadata hoặc response boundaries khác với origin server.
3. **Content-type confusion:** trình duyệt/công cụ downstream có thể xử lý body theo loại nội dung không đúng, tùy khả năng sửa header.
4. **Cookie interference:** một số header có thể ảnh hưởng cách trình duyệt lưu cookie nếu được tiêm thành công.
5. **Redirect manipulation:** đường `Location` có thể bị làm sai cấu trúc hoặc nội dung; bản thân open redirect cũng là rủi ro riêng.
6. **Response body confusion:** một thành phần có thể gắn nội dung ngoài ý định vào phản hồi được nhận.
7. **Log/header spoofing:** metadata do ứng dụng hoặc proxy tin tưởng có thể bị đánh lừa.
8. **Stored/second-order injection:** một giá trị được lưu trong DB an toàn, nhưng về sau bị đưa vào HTTP header không an toàn.

**Không mặc định các tác động trên đều xảy ra.** Chúng còn phụ thuộc vào thư viện, HTTP version, proxy topology, caching, browser và cách thông điệp được serialize.

## 4. Những nơi đầu vào thường đi vào HTTP headers

| Header hoặc thành phần | Nguồn input thường gặp | Rủi ro cần kiểm tra |
| --- | --- | --- |
| `Location` | `next`, `return_url`, đường dẫn callback | CRLF injection, open redirect, URL parser mismatch |
| `Content-Disposition` | Tên file tải xuống, tên báo cáo | Header injection, filename ambiguity, path/name policy |
| `Set-Cookie` | Session value, cookie name, domain/path | Header grammar, cookie scope, security attributes |
| `X-Request-Id` / trace header | Request-provided correlation ID | Header spoofing, CRLF/control chars, log injection |
| `Content-Type` | Format do client chọn | MIME confusion, content sniffing, output-context mismatch |
| `Cache-Control` / `Vary` | User preference hoặc backend policy | Shared-cache misconfiguration, cross-user leakage |
| `Access-Control-Allow-Origin` | Request `Origin` | CORS policy, không phản chiếu tùy tiện |
| `Link` | Pagination URL, preload, canonical URL | Link header grammar và URL policy |
| `Refresh` | URL/timer do user chọn | Điều hướng ngoài ý định |
| `Content-Security-Policy` | Template/preset chính sách | Mất bảo vệ nếu user được quyết định policy |
| Custom response headers | Tên, nhãn, text nhập từ người dùng | Dữ liệu ngoài bị dùng ở sink không phù hợp |

Không phải header nào cũng cần hoặc nên chứa user input. Nếu ứng dụng chỉ muốn gửi một lời nhắn do người dùng nhập, **JSON response body** thường là nơi phù hợp hơn một custom header. Headers dùng cho **protocol metadata**, không phải kho text tự do.

## 5. Trust boundary từ request tới response

~~~mermaid
flowchart TD
    A["Request / DB / queue / webhook"] --> B["Untrusted data"]
    B --> C["Schema validation + authorization"]
    C --> D{"Giá trị đi vào đâu?"}
    D --> E["JSON/HTML response body"]
    D --> F["HTTP response header"]
    E --> G["Output encoding theo body sink"]
    F --> H["Header-specific builder<br/>và typed policy"]
    H --> I["Framework response API"]
    I --> J["HTTP server serialization"]
    J --> K["Proxy / CDN / cache"]
    K --> L["Browser / client HTTP parser"]
    M["Raw string concatenation vào header block"] -. "Không dùng" .-> J
    N["HTTP/1, HTTP/2, HTTP/3<br/>và downgrade"] -.-> J
~~~

**Quy tắc review:** dữ liệu có thể là string hợp lệ trong JSON, database hoặc log nhưng **không hợp lệ làm HTTP header value**. Sự an toàn trong một sink không tự được chuyển tiếp sang sink khác.

### 5.1. Nguồn “đã lưu trong database” vẫn chưa đáng tin

Ví dụ ứng dụng lưu tên file tải xuống từ một CSV import bằng SQL parameter binding. Dữ liệu không thể phá query SQL nhờ prepared statement, nhưng về sau được lấy ra và dùng ở `Content-Disposition`. Lúc này phải kiểm tra **header grammar và filename policy** như dữ liệu mới ở một sink mới.

### 5.2. Header từ upstream cũng cần threat model

Một API gateway có thể gửi `X-Request-Id` hoặc `X-Forwarded-*` đến ứng dụng. Nếu header đó có thể do client giả mạo, không được mặc định tin giá trị. Cần có **trusted-proxy configuration**, quy tắc overwrite/hủy header do client đưa và kiểm tra ở ứng dụng khi giá trị đi vào output.

## 6. Cơ chế lỗi: ghép raw string thay vì tạo header có cấu trúc

Ví dụ pseudocode cho một HTTP server tự viết:

~~~python
# PSEUDOCODE KHÔNG AN TOÀN; không chạy trong production.
value = request.query["ref"]

raw_response = (
    "HTTP/1.1 200 OK\r\n"
    "Content-Type: text/plain\r\n"
    "X-Preview: " + value + "\r\n"
    "\r\n"
    "Ready"
)

socket.sendall(raw_response.encode("utf-8"))
~~~

Đoạn này tự ghép **protocol syntax** bằng string. Nếu `value` chứa CR/LF, chuỗi đó có thể thay đổi cách bộ nhận parse các dòng header. Đây là hình thái lỗi dễ nhận diện, nhưng đa số ứng dụng hiện đại **không cần và không nên tự xây raw HTTP response**.

Thay vì viết socket-level headers:

~~~javascript
// Hướng tốt hơn: dùng HTTP API của runtime.
res.setHeader("X-Preview", validatedPreview);
res.end("Ready");
~~~

Tuy vậy, **gọi `setHeader` không phải thay validation nghiệp vụ**. Runtime có thể từ chối các ký tự không hợp lệ, nhưng giá trị hợp lệ về cú pháp có thể vẫn vi phạm policy của ứng dụng. Ví dụ một `Location` khác origin có thể hợp lệ về header grammar nhưng tạo **open redirect**.

### 6.1. Không nên tự “sửa” CRLF bằng một chuỗi replace tùy tiện

~~~python
# KHÔNG NÊN coi đây là bản sửa đầy đủ.
safe = raw.replace("\r\n", "")
~~~

Cách này không giải quyết CR hoặc LF đứng riêng, những biến đổi ở tầng sau, header-specific syntax hoặc việc thay đổi dữ liệu mà caller không biết. Nó còn có thể khiến hai giá trị khác nhau trở thành một, gây collision ở token/ID.

Nếu contract không cho xuống dòng, **từ chối input**. Nếu nghiệp vụ cần text nhiều dòng, hãy đưa text vào **response body** đúng content type hoặc encode theo một format chuyên biệt được thỏa thuận rõ ràng, không ép text nhiều dòng thành một header value tùy ý.

## 7. HTTP/2 và HTTP/3: không dùng dòng CRLF như HTTP/1.x

Điểm cần nói chính xác: **HTTP/2** truyền headers qua cơ chế binary framing/header compression, còn **HTTP/3** sử dụng HTTP semantics trên QUIC với định dạng framing riêng. Chúng **không serialize header block như các dòng văn bản CRLF của HTTP/1.1 trên đường truyền**.

Tuy nhiên, điều đó không có nghĩa các dịch vụ chạy HTTP/2/3 **không bao giờ bị header injection/response splitting**:

- Một gateway có thể nhận HTTP/2 rồi chuyển thành HTTP/1.1 tới backend.
- CDN, reverse proxy, edge function và application server có thể có cách normalize header value khác nhau.
- Một framework có thể xây response theo API headers rồi serializer ở hop cuối chuyển thành HTTP/1.x.
- Kiểu dữ liệu và các ký tự trong HTTP header vẫn phải tuân thủ HTTP field grammar, kể cả khi transport không có CRLF text framing.
- Các parser/client có thể khác nhau ở việc chấp nhận hoặc từ chối headers sai chuẩn.

**Không suy luận rằng HTTP/2 tự miễn nhiễm với injection**, nhưng cũng không khẳng định payload CRLF sẽ tự động chia frame HTTP/2 thành hai phản hồi.

### 7.1. Rủi ro tại điểm chuyển giao thức

~~~mermaid
flowchart LR
    A["Client HTTP/2 hoặc HTTP/3"] --> B["CDN / edge proxy"]
    B --> C["HTTP/1.1 upstream"]
    C --> D["Ứng dụng backend"]
    D --> C
    C --> B
    B --> A
~~~

Trong kiến trúc như vậy, cần kiểm tra **toàn bộ đường serialize/parse** của phản hồi. Kiểm thử chỉ gọi trực tiếp backend trên localhost có thể không phản ánh cách proxy production xử lý response fields.

## 8. Phòng vệ lớp 1: tên header cố định, không nhận từ client

Một header name là **cấu trúc protocol**, không phải nơi phù hợp để đặt text user. Đừng viết:

~~~javascript
// ANTI-PATTERN: client tự chọn tên header.
res.setHeader(req.query.headerName, req.query.headerValue);
~~~

Ngay cả khi runtime từ chối một số tên sai cú pháp, client vẫn có thể chọn một **tên header hợp lệ nhưng nhạy cảm về ngữ nghĩa**, như header ảnh hưởng cache, security policy hoặc redirect.

Nên:

~~~javascript
// Header name do code server quyết định.
res.setHeader("X-Request-Reference", safeReferenceId);
~~~

Nếu nghiệp vụ thật sự cho client chọn một loại metadata, hãy dùng enum:

~~~javascript
const HEADER_PRESETS = Object.freeze({
  trace: "X-Request-Reference",
  batch: "X-Batch-Reference",
});

function chooseCustomHeader(kind) {
  if (typeof kind !== "string" ||
      !Object.prototype.hasOwnProperty.call(HEADER_PRESETS, kind)) {
    throw new Error("Unsupported header kind");
  }
  return HEADER_PRESETS[kind];
}
~~~

**Lưu ý:** một allowlist như trên chỉ phù hợp cho **custom metadata headers** đã được thiết kế. Không cho người dùng chọn `Set-Cookie`, `Content-Length`, `Transfer-Encoding`, `Access-Control-Allow-Origin`, `Content-Security-Policy` hoặc các security-sensitive fields chỉ vì chúng có tên hợp lệ.

## 9. Phòng vệ lớp 2: validate header value theo schema

Một giá trị như request reference thường chỉ cần ASCII slug:

~~~javascript
function validateReferenceId(value) {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(value)) {
    throw new Error("Invalid reference ID");
  }
  return value;
}
~~~

Quy tắc này tự loại CR/LF, dấu cách, NUL, dấu nháy và các ký tự khác không thuộc ID contract. Nó **tốt hơn** một validator “có thể chứa bất cứ thứ gì trừ CRLF” nếu field thực ra chỉ là một mã tham chiếu.

### 9.1. Nếu field thực sự cần text rộng hơn?

Đối với custom header có giá trị text dài, cần xác định:

- Header ấy được định nghĩa theo RFC/contract nào?
- Có phải **structured field** hay header có tham số/nhiều giá trị?
- Dấu cách và Unicode có được wire format cho phép như một giá trị chưa encode?
- Thư viện có API serialize phù hợp không?
- Có hạn chế số bytes để tránh header quá lớn không?
- Text này có thật sự cần nằm trong header không?

Một chính sách ứng dụng bảo thủ có thể từ chối **CR, LF, NUL và các ASCII controls**; có thể từ chối toàn bộ C0 controls và DEL, bao gồm tab nếu field không cần. Nhưng **không coi đó là encoder vạn năng** để đưa Unicode hoặc cú pháp tùy ý vào mọi loại header.

### 9.2. Không chỉ tìm đúng substring CRLF

~~~javascript
// KHÔNG ĐỦ: CR hoặc LF riêng lẻ có thể bị bỏ sót.
if (value.includes("\r\n")) {
  throw new Error("Invalid");
}
~~~

Chính sách tốt cho một custom ID là **allowlist ký tự**. Với một field cho text, kiểm tra CR và LF riêng biệt và xác định cách encode/serialize dựa trên định nghĩa header.

### 9.3. Header size giới hạn

Ngay cả giá trị không có CRLF cũng có thể rất dài. Reverse proxy, server và HTTP clients có **giới hạn kích thước headers** khác nhau. Nếu đưa một ghi chú 50 KB vào header, ứng dụng có thể gặp lỗi 431/502, mất tính sẵn sàng hoặc tăng tài nguyên.

Đừng dùng response header cho **text body dài**. Áp giới hạn bytes phù hợp với API, không chỉ số ký tự Unicode.

## 10. Node.js: dùng setHeader và validation hợp đồng

Ví dụ endpoint với Node.js HTTP API:

~~~javascript
import http from "node:http";

function validateReferenceId(value) {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(value)) {
    throw new Error("Invalid reference ID");
  }
  return value;
}

const server = http.createServer((req, res) => {
  const requestUrl = new URL(req.url, "http://localhost");
  const input = requestUrl.searchParams.get("ref");

  let ref;
  try {
    ref = validateReferenceId(input);
  } catch {
    res.writeHead(400, {"Content-Type": "text/plain; charset=utf-8"});
    res.end("Invalid reference");
    return;
  }

  res.statusCode = 200;
  res.setHeader("Content-Type", "text/plain; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Request-Reference", ref);
  res.end("Ready");
});

// Trong ứng dụng thật, server lifecycle do process/host quản lý.
~~~

**Điểm an toàn:**

1. Tên custom header là literal do ứng dụng định nghĩa.
2. `ref` được kiểm tra đúng schema trước khi đi vào header.
3. Sử dụng API của HTTP runtime, không tự ghép raw CRLF lines.
4. Lỗi validation trả status 400, không echo raw input vào một header khác.
5. `Cache-Control` do code quyết định chứ không do client chọn.

**Node.js hiện đại thường kiểm tra tên và giá trị header** trong các API của nó và có thể ném lỗi đối với ký tự sai chuẩn. Đây là **lớp bảo vệ bổ sung**; không nên dựa vào giả định mọi proxy/runtime và API khác cũng hành xử giống vậy.

### 10.1. Điều gì xảy ra khi có một query parameter chứa CRLF?

Trong unit/integration test, một giá trị như `"ok\r\nX-Demo: one"` phải bị validator từ chối trước `setHeader`. Nếu runtime cũng sẽ chặn ký tự ấy, tốt; nhưng **ứng dụng không nên để RuntimeError/TypeError lộ thành HTTP 500** nếu contract có thể phát hiện trước và trả lỗi có kiểm soát.

### 10.2. Không đưa toàn bộ request headers vào response

Một số code debug phản chiếu nguyên `req.headers` hoặc `Origin` vào response để dễ quan sát. Điều này dễ tạo:

- Lộ thông tin nhạy cảm.
- CORS policy sai.
- Header duplication hoặc response metadata không được phê duyệt.
- Phụ thuộc vào cách proxy xử lý trường client-controlled.

Chỉ trả những metadata thật sự cần, theo một allowlist có kiểm tra kiểu và quyền.

## 11. Python Flask/Werkzeug: header API và xử lý lỗi

Trong Flask, bạn thường tạo response qua `make_response` hoặc `jsonify` và đặt header qua API thư viện:

~~~python
from flask import Flask, make_response, request

app = Flask(__name__)

def validate_reference_id(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Invalid reference ID")
    if not (1 <= len(value) <= 64):
        raise ValueError("Invalid reference ID")
    if not value.isascii():
        raise ValueError("Invalid reference ID")
    if not all(ch.isalnum() or ch in "_-" for ch in value):
        raise ValueError("Invalid reference ID")
    return value

@app.get("/preview")
def preview():
    try:
        ref = validate_reference_id(request.args.get("ref"))
    except ValueError:
        return {"error": "invalid reference"}, 400

    response = make_response({"result": "ready"})
    response.headers["X-Request-Reference"] = ref
    response.headers["Cache-Control"] = "no-store"
    return response
~~~

Framework và WSGI server thường có các lớp kiểm tra HTTP header field grammar; **không tự xây response block** rồi trả qua socket. Đoạn code cũng không chuyển một giá trị không hợp lệ sang body mà không xác định Content-Type: error response là JSON do Flask quản lý.

### 11.1. Một validator tự viết không phải header parser tổng quát

Hàm ở trên chỉ định nghĩa **schema của reference ID**. Không sử dụng nó cho `Content-Disposition`, cookies, `Location`, `Link` hoặc những header có ngữ pháp khác. Với những trường đó, hãy dùng API phù hợp với từng semantics.

### 11.2. Exception handling ở framework

Nếu thư viện chủ động từ chối newline khi đặt header, ứng dụng nên xem đó là **tín hiệu cần sửa đường đi dữ liệu**, không bắt exception rồi xóa ký tự và thử lại. Trong production, có thể chuyển validation failure thành 400 và log metadata an toàn, tránh trả stack trace hoặc chuỗi input raw.

## 12. Header Location: kiểm soát URL và redirect riêng

`Location` thường xuất hiện khi server trả redirect:

~~~http
HTTP/1.1 302 Found
Location: /dashboard
~~~

Nếu `next` hoặc `return_to` do user gửi được đưa thẳng vào header, có **hai loại vấn đề khác nhau**:

1. **CRLF/header injection:** giá trị làm thay đổi cấu trúc header khi được serialize sai.
2. **Open redirect:** URL hợp lệ về cú pháp nhưng trỏ đến đích không thuộc chính sách, ví dụ website ngoài không được cho phép.

### 12.1. Thiết kế tốt: chọn route bằng key

Client:

~~~json
{"return_to": "orders"}
~~~

Server:

~~~python
from flask import redirect, url_for

ROUTES = {
    "home": "home_page",
    "orders": "order_list",
    "profile": "profile_page",
}

def return_redirect(key: object):
    endpoint = ROUTES.get(key) if type(key) is str else None
    if endpoint is None:
        endpoint = ROUTES["home"]

    # Không ghép raw query URL vào Location.
    return redirect(url_for(endpoint), code=303)
~~~

Ví dụ giả định các endpoints trên thực sự được đăng ký trong Flask. Cần kiểm tra role/authorization ở endpoints đích và cả lúc chọn luồng điều hướng khi nghiệp vụ yêu cầu.

### 12.2. Nếu phải nhận URL tuyệt đối

Hãy dùng URL parser và **allowlist scheme/origin/path** theo operation. Không chỉ cấm chuỗi `javascript:` bằng một denylist. Một URL có thể chứa userinfo hoặc hostname giả, và có thể bị normalize khác giữa các tầng.

**URL validation và header encoding là hai kiểm soát độc lập.** Một URL HTTPS đã hợp lệ về host vẫn không nên chứa ký tự CR/LF raw; một header được serialize an toàn vẫn có thể chứa open redirect ngoài chính sách.

## 13. Content-Disposition: filename không phải header source

Một endpoint tải file thường cần header:

~~~http
Content-Disposition: attachment; filename="report.csv"
~~~

Nếu client kiểm soát tên file và code tự nối:

~~~python
# ANTI-PATTERN: tự lắp Content-Disposition từ tên không tin cậy.
response.headers["Content-Disposition"] = (
    'attachment; filename="' + user_filename + '"'
)
~~~

thì có ít nhất ba vấn đề:

1. **Header injection:** newline hoặc ký tự điều khiển có thể bị đưa tới header serializer.
2. **Parameter grammar:** dấu nháy, dấu chấm phẩy, dấu gạch chéo hoặc Unicode có thể cần xử lý đúng quy tắc `Content-Disposition`.
3. **Filename safety:** tên tải xuống có thể gây nhầm lẫn hoặc bị dùng sai trong các bước lưu/ghi file, độc lập với response splitting.

### 13.1. Dùng API download có sẵn

Trong Flask, nên dùng `send_file` hoặc `send_from_directory` đúng contract; tên tải xuống được truyền qua tham số chuyên biệt:

~~~python
from flask import send_file

def download_authorized_report(actor, report_id, repository):
    # Interface nghiệp vụ minh họa.
    report = repository.require_authorized_report(actor, report_id)

    return send_file(
        report.server_managed_path,
        as_attachment=True,
        download_name="report.csv",
        mimetype="text/csv",
    )
~~~

Đoạn code chỉ là ví dụ: cần bảo đảm đường dẫn file do server quản lý, asset thật đã được authorize, và filename được định nghĩa hợp lệ. Với filename do người dùng chọn, phải validate **basename, độ dài, ký tự điều khiển, path separators, extension** rồi truyền vào API thư viện hỗ trợ header formatting.

### 13.2. Unicode filename và RFC formatting

Tên file không phải lúc nào cũng ASCII. Những thư viện có thể sử dụng các dạng quoting hoặc encoding phù hợp với `Content-Disposition`, bao gồm cú pháp mở rộng `filename*` theo chuẩn liên quan. Không tự “URL-encode toàn bộ header” bằng `quote` hoặc `encodeURIComponent`; các hàm đó không tự biến một header field phức hợp thành hợp lệ.

**Không dùng HTML escaping** như `&quot;` để xử lý Content-Disposition: header value không phải HTML markup.

## 14. Java Spring: dùng builder cho Content-Disposition

Với Spring, dùng API có cấu trúc thay vì tự tạo một chuỗi `Content-Disposition` từ raw filename.

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

public class DownloadHeaderExample {

    public static ResponseEntity<String> response(String filename) {
        if (filename == null ||
            !filename.matches("[A-Za-z0-9._-]{1,100}") ||
            filename.equals(".") || filename.equals("..")) {
            throw new IllegalArgumentException("Invalid filename");
        }

        ContentDisposition disposition =
            ContentDisposition.attachment()
                .filename(filename, StandardCharsets.UTF_8)
                .build();

        return ResponseEntity.ok()
            .header(HttpHeaders.CONTENT_DISPOSITION,
                    disposition.toString())
            .body("Demo content");
    }
}
~~~

**Lưu ý:**

- Đây là ví dụ để hiểu cách sử dụng builder; hành vi serialize chi tiết phụ thuộc phiên bản Spring.
- Trong ứng dụng thật, `ResponseEntity<String>` chỉ phù hợp với body text minh họa. Với file nhị phân, sử dụng `Resource`, streaming và Content-Type thích hợp.
- Regex ASCII là **một chính sách filename giới hạn của ví dụ**, không phải quy định cho mọi tên file trong tiếng Việt.
- Filename và quyền đọc tài nguyên là hai thứ khác nhau. Một filename an toàn về cú pháp không chứng minh caller được tải file.

### 14.1. Header builder không thay security policy

Nếu caller chọn tên report để export, cần xác định extension/MIME tương ứng với dữ liệu thật, không cho giả danh định dạng nguy hiểm. Builder bảo vệ cú pháp header; **nội dung, quyền và mục đích** vẫn phải do ứng dụng kiểm soát.

## 15. Set-Cookie: dùng cookie API thay raw header string

`Set-Cookie` có ngữ pháp riêng, với các thuộc tính như `Path`, `Domain`, `Secure`, `HttpOnly` và `SameSite`. Đừng để client gửi cả một raw cookie header rồi đưa trực tiếp vào response.

~~~javascript
// KHÔNG NÊN: input ngoài quyết định toàn bộ Set-Cookie field.
res.setHeader("Set-Cookie", req.query.cookie);
~~~

Trong Express, dùng API cookie với **tên cookie cố định** và giá trị token do server tạo:

~~~javascript
function issueSessionCookie(res, sessionId) {
  // sessionId phải đến từ session manager tin cậy.
  res.cookie("__Host-session", sessionId, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
  });
}
~~~

Ví dụ này dành cho origin HTTPS có hỗ trợ prefix `__Host-`; không đặt `Domain` khi dùng prefix này. Cần cấu hình TLS/proxy tin cậy, session rotation, expiry, CSRF defenses và authentication theo ứng dụng thật.

### 15.1. Không coi cookie encoding là xác thực

Ngay cả khi framework encode cookie value hợp lệ, một giá trị session không có chữ ký/bảo mật hoặc do client tự chọn vẫn có thể tạo lỗi phiên làm việc. **Cookie serialization** và **session integrity** là hai ranh giới khác nhau.

### 15.2. Nhiều Set-Cookie fields

`Set-Cookie` thường cần được phát dưới dạng nhiều field riêng khi có nhiều cookie, chứ không gộp tùy tiện thành một chuỗi phân cách dấu phẩy. Hãy để cookie API/framework xử lý quy tắc này; không tự thao tác CRLF để thêm cookie thứ hai.

## 16. Các headers có ngữ nghĩa đặc biệt không nên nhận raw input

### 16.1. Content-Type

Không cho user chọn bất kỳ MIME string nào rồi thêm trực tiếp vào `Content-Type`. Nếu endpoint hỗ trợ JSON hoặc CSV, nhận enum:

~~~javascript
const EXPORT_CONTENT_TYPES = Object.freeze({
  json: "application/json; charset=utf-8",
  csv: "text/csv; charset=utf-8",
});

function contentTypeFor(format) {
  if (typeof format !== "string" ||
      !Object.prototype.hasOwnProperty.call(
        EXPORT_CONTENT_TYPES, format
      )) {
    throw new Error("Unsupported format");
  }
  return EXPORT_CONTENT_TYPES[format];
}
~~~

Giá trị MIME được server chọn và phải khớp với **body thực tế**, không chỉ dùng để tránh CRLF.

### 16.2. Cache-Control và Vary

Không cho client quyết định raw `Cache-Control` hoặc `Vary` theo một chuỗi tự do. Cache policy ảnh hưởng việc phản hồi có thể được lưu/chia sẻ giữa user. Với dữ liệu nhạy cảm, chính sách caching phải được server quyết định dựa trên authentication, loại tài nguyên và CDN config.

`Vary` cũng là header có ảnh hưởng tới cache key. Một lỗi cache configuration có thể gây **leak dữ liệu người dùng** dù không có response splitting.

### 16.3. CORS headers

Không tự động phản chiếu mọi `Origin` vào `Access-Control-Allow-Origin`. CORS cần **origin allowlist**, kiểm soát credentials và nhất quán ở proxy/cache. Dù runtime ngăn newline, một CORS policy quá rộng vẫn là lỗi độc lập.

### 16.4. Content-Security-Policy

CSP là security header. Không cho request hoặc một bản ghi CMS ít quyền quyết định toàn bộ policy string rồi trả về browser. Chọn từ những **policy templates do server phê duyệt**, có nonce/hash đúng cách nếu ứng dụng yêu cầu.

### 16.5. Content-Length, Transfer-Encoding và hop-by-hop fields

Các field ảnh hưởng **message framing/connection** cần do HTTP server/runtime quản lý. Không để input bên ngoài thay đổi chúng. Khi proxy chuyển đổi HTTP versions hoặc streaming, tự thao tác những fields này có thể gây parser disagreement.

**Response splitting và request smuggling có thể cùng liên quan message framing, nhưng là hai lớp lỗi và các đường xử lý khác nhau.**

## 17. Input decoding: kiểm tra giá trị cuối cùng được sử dụng

Một dữ liệu có thể trải qua nhiều bước:

~~~text
Raw HTTP request bytes
  -> URL percent-decoding
  -> Query parser / form parser
  -> JSON parsing / Unicode handling
  -> Business normalization
  -> Header value validation
  -> Framework response API
  -> HTTP serialization
~~~

Ví dụ chuỗi `%0D%0A` là cách percent-encode CRLF trong một số URL contexts. Nếu framework giải mã thành CR/LF trước khi ứng dụng đọc `request.args`, validator phải kiểm tra **giá trị đã parse** chứ không chỉ raw URL ban đầu.

### 17.1. Không kiểm trước rồi decode tiếp

Sai về thứ tự:

~~~text
1. Reject literal "\r\n" trong raw query string.
2. Decode percent escapes ở một helper khác.
3. Đưa kết quả đã decode vào response header.
~~~

Nếu value được biến đổi sau validation, kiểm tra trước có thể không áp dụng cho **giá trị thật đi tới sink**. Hãy normalize/decode **theo một contract rõ ràng**, sau đó validate đúng value được sử dụng. Tránh double-decoding hoặc nhiều tầng xử lý không nhất quán.

### 17.2. Unicode và ký tự xuống dòng

Ngoài ASCII CR/LF, text có thể chứa những Unicode line separators như U+2028/U+2029. Trong giao thức HTTP/1.x, chúng **không tự tương đương CRLF bytes**; tác động tùy encoding/parser. Tuy nhiên, nếu dữ liệu được chuyển qua một thành phần normalize/convert line endings hoặc ghi log rồi đọc lại, chúng có thể có ý nghĩa khác.

Chính sách thực tế nên xác định **wire representation và header field grammar**, không chặn Unicode tùy tiện bằng một denylist thiếu căn cứ. Với custom ID như `X-Request-Reference`, tốt nhất là dùng ASCII allowlist rõ ràng.

### 17.3. Không HTML-escape CRLF

`html.escape` hoặc encoder HTML attribute chỉ dành cho **HTML output**. HTTP headers không được HTML parser giải mã như HTML; thay ký tự bằng `&amp;` hay `&quot;` không phải giải pháp header injection. Cũng không URL-encode nguyên một header field rồi giả định trình duyệt hiểu đúng.

## 18. Header folding cũ và parser không nhất quán

Một số format/header parsers lịch sử từng chấp nhận **line folding** (obs-fold), tức dòng tiếp theo bắt đầu bằng whitespace có thể được xem như phần tiếp của value. Các HTTP specs hiện đại hạn chế hoặc loại bỏ cách sử dụng obs-fold trong thông điệp mới; những parser có thể xử lý các dạng cũ khác nhau.

Điều này quan trọng vì:

- Một bộ phận có thể **từ chối** header có xuống dòng.
- Một bộ phận có thể **normalize** thành space.
- Một parser yếu có thể hiểu thành field mới.
- Proxy và backend có thể đưa ra cách hiểu không giống nhau.

**Không tự implement “tự cho phép CRLF nếu sau đó có space”** nhằm hỗ trợ dữ liệu người dùng. Đối với ứng dụng hiện đại, sử dụng header APIs và từ chối line breaks không phù hợp với field contract là hướng đơn giản hơn.

## 19. Response splitting và cache poisoning

Một số hệ thống có **shared cache**, ví dụ reverse proxy hoặc CDN. Khi cache và origin khác nhau trong cách hiểu headers, response boundaries hoặc cache keys, hệ quả có thể là một cached response không tương ứng với request hoặc user như mong đợi.

### 19.1. Mô hình nguy cơ

~~~text
Client request
     |
     v
Edge cache / reverse proxy
     |
     v
Backend tạo response có header phụ thuộc input
     |
     v
Proxy nhận, parse và quyết định có cache hay không
     |
     v
Client nhận response đã cache
~~~

Nếu input điều khiển header response và một thành phần chấp nhận/hiểu nó theo cách ngoài ý định, cache có thể bị ảnh hưởng. Nhưng **không phải mọi header injection đều tạo cache poisoning**. Phải xét:

- Cache key có gồm URL, host, method, query, headers nào?
- Phản hồi có được phép cache không?
- Có dữ liệu theo phiên/tenant không?
- Proxy có normalize/reject header lạ không?
- HTTP version/framing có thống nhất không?
- Browser/client có chấp nhận response ấy không?

### 19.2. Phòng vệ bổ sung

- Không để input quyết định `Cache-Control`, `Vary` hay raw response framing.
- Với dữ liệu riêng tư, dùng cache policy phù hợp như `private`/`no-store` khi cần.
- Kiểm thử qua **đúng proxy/CDN config** trên môi trường test.
- Cấu hình cache keys chính xác và không lưu response của user A cho user B.
- Thường xuyên cập nhật HTTP servers/proxies và sửa những parser discrepancies đã biết.

## 20. Phân biệt response splitting, request smuggling và log injection

Ba vấn đề cùng có thể liên quan dấu phân cách/định dạng thông điệp nhưng **không đồng nhất**.

| Vấn đề | Ranh giới chính | Ví dụ mô hình |
| --- | --- | --- |
| **Response splitting** | Cấu trúc phản hồi HTTP | Untrusted value ảnh hưởng header/response framing |
| **HTTP request smuggling** | Parser của các hop hiểu request framing khác nhau | Front-end và back-end bất đồng về ranh giới request |
| **Log injection / log forging** | Dữ liệu đi vào log format | Raw newline tạo dòng log giả |
| **Header injection** | Tên/giá trị header | Input làm xuất hiện field ngoài ý định |
| **Open redirect** | URL ở `Location` | URL hợp lệ nhưng dẫn ra ngoài chính sách |
| **Reflected XSS** | HTML/JS output | Input bị browser hiểu như markup/script |

Có thể có **nhiều lỗi trên cùng một data flow**, nhưng mỗi sink yêu cầu kiểm soát riêng. Ví dụ, việc ngăn newline trong `Location` không ngăn một open redirect HTTPS tới host sai; việc encode HTML trong body không ngăn header response splitting.

### 20.1. Logs cũng phải được xử lý

Nếu log toàn bộ input có CRLF dưới dạng raw text, người gửi có thể làm nhiễu nhật ký. Nên dùng structured logging, escape control characters khi render log, gắn request ID do server kiểm soát và giới hạn độ dài. Việc này bổ sung khả năng điều tra; không phải thay thế header validation.

## 21. Unit test: reject CR/LF và input ngoài contract

Với một custom header chứa request reference ID, test có thể dùng Node.js test runner, **không cần tạo một response HTTP lỗi thật**.

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function validateReferenceId(value) {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(value)) {
    throw new Error("Invalid reference ID");
  }
  return value;
}

test("accepts a valid ASCII reference", () => {
  assert.equal(validateReferenceId("req_2026-11"), "req_2026-11");
});

test("rejects CRLF-shaped header input", () => {
  assert.throws(() => validateReferenceId(
    "req123\r\nX-Demo: one"
  ));
});

test("rejects lone CR and lone LF", () => {
  assert.throws(() => validateReferenceId("req123\r"));
  assert.throws(() => validateReferenceId("req123\n"));
});

test("rejects control characters and whitespace", () => {
  assert.throws(() => validateReferenceId("req\u0000one"));
  assert.throws(() => validateReferenceId("req\tone"));
  assert.throws(() => validateReferenceId("req one"));
});

test("rejects non-string, empty and oversized values", () => {
  for (const input of [
    null, 42, [], {}, "", "a".repeat(65)
  ]) {
    assert.throws(() => validateReferenceId(input));
  }
});
~~~

Những assertions này xác nhận **schema của reference ID**. Chúng không tự chứng minh rằng `Location`, `Set-Cookie` hoặc `Content-Disposition` của ứng dụng được xây đúng.

### 21.1. Vì sao test cả CR và LF riêng?

Một implementation chỉ kiểm tra cặp `\r\n` có thể bỏ qua LF riêng lẻ. Parser hoặc proxy tiếp theo có thể xử lý giá trị khác với runtime hiện tại. Khi một field không cần control characters, tốt nhất là từ chối tất cả giá trị ngoài allowlist ngay tại boundary.

### 21.2. Không “chữa” lỗi test bằng cách xóa ký tự

Một test mong đợi từ chối là kiểm tra **API contract**. Nếu sửa hàm thành `value.replace(...)`, test có thể vẫn chạy nhưng làm sai semantics, mất khả năng phát hiện input bất thường và tạo collision.

## 22. Integration test Flask: một đầu vào không được tạo header mới

Ví dụ dùng Flask test client với endpoint `/preview` ở mục 11:

~~~python
def test_valid_reference_header(app):
    client = app.test_client()
    response = client.get(
        "/preview",
        query_string={"ref": "req_123"},
    )
    assert response.status_code == 200
    assert response.headers["X-Request-Reference"] == "req_123"

def test_crlf_is_rejected_before_header_creation(app):
    client = app.test_client()
    response = client.get(
        "/preview",
        query_string={"ref": "req\r\nX-Demo: one"},
    )

    assert response.status_code == 400
    assert "X-Demo" not in response.headers
    assert "X-Request-Reference" not in response.headers

def test_lone_line_breaks_are_rejected(app):
    client = app.test_client()
    for value in ("req\nextra", "req\rextra"):
        response = client.get(
            "/preview",
            query_string={"ref": value},
        )
        assert response.status_code == 400
~~~

`app` trong test là fixture pytest cung cấp Flask app, hoặc có thể import từ module được triển khai; đây là **mẫu test cần tích hợp**, không phải lệnh test đã chạy ở phạm vi soạn bài.

Test này kiểm tra:

- Invalid input bị từ chối trước khi tạo custom header.
- Header giả vô hại không xuất hiện trong response.
- Mã lỗi có kiểm soát.
- CR/LF riêng lẻ cũng bị từ chối.

### 22.1. Test endpoint thật, không chỉ helper

Một unit test cho `validate_reference_id` có thể pass nhưng một endpoint khác vẫn dùng `request.args["name"]` trực tiếp trong `Location` hay `Content-Disposition`. Nên lập danh sách **mọi response header sinks** trong sản phẩm và test nơi input thực sự đi qua.

## 23. Kiểm thử qua reverse proxy và HTTP versions

Một bài test chỉ gọi Flask/Node server trực tiếp chưa chắc quan sát đúng behavior production. Hệ thống thực có thể có:

- Client kết nối HTTP/2 hoặc HTTP/3 với CDN.
- CDN chuyển thành HTTP/1.1 tới load balancer.
- Load balancer chuyển tới web server/application.
- Application trả headers qua framework.
- Proxy thêm/bớt headers trước khi gửi client.

### 23.1. Ma trận kiểm thử end-to-end

| Tình huống | Cần xác minh |
| --- | --- |
| Input chứa `\r\n` | Được reject, không tạo header ngoài dự kiến |
| Input chỉ chứa `\r` | Reject theo schema |
| Input chỉ chứa `\n` | Reject theo schema |
| Input `%0D%0A` ở query | Decode/validation nhất quán, không xuất hiện header thêm |
| Unicode/line separator | Xử lý theo contract, không normalize bất ngờ |
| Filename chứa quote/semicolon | Content-Disposition builder không tạo parameter ngoài ý định |
| `Location` nhận route key lạ | Không redirect tới URL ngoài allowlist |
| Cookie chứa dữ liệu bất thường | Cookie API từ chối/encode đúng và không hạ bảo vệ |
| Header ID rất dài | Validation sớm, không tạo 431/502 bất ngờ |
| Browser ↔ CDN HTTP/2 | Không có header sai hoặc response confusion |
| CDN ↔ upstream HTTP/1.1 | Serialization không cho CRLF đi vào header block |
| Shared cache | Không cache response riêng tư của tenant khác |
| Header duplicate | Chính sách cache/security không bị thay đổi ngoài ý định |
| Header fallback/exception | Không làm lộ stack trace hay raw input |
| Proxy upgrades | Regression tests vẫn pass sau thay đổi HTTP stack |

### 23.2. Quan sát ở đâu?

Khi kiểm thử trong môi trường được phép, quan sát bằng:

- Framework response object, headers và status.
- Raw HTTP response ở **môi trường test** nếu cần xác minh HTTP/1.x serialization.
- Proxy/CDN logs đã được sanitize và không chứa secrets.
- Cache hit/miss và policy cho nội dung riêng tư.
- Browser/client nhận đúng Content-Type và body.

Không cần thử tạo một phản hồi phá hoại hoặc tấn công cache thật; các input CRLF vô hại và assertions về tập headers đã đủ cho regression test của cơ chế phòng vệ.

## 24. Case study: tải báo cáo CSV và chuyển hướng sau export

Một ứng dụng nhiều tenant cho phép tải CSV. Client gửi:

~~~json
{
  "report_id": "rpt_123",
  "download_name": "sales-2026.csv",
  "return_to": "reports"
}
~~~

### 24.1. Thiết kế lỗi

Backend:

~~~python
# ANTI-PATTERN: nhiều giá trị từ client tham gia protocol metadata.
response.headers["Content-Disposition"] = (
    'attachment; filename="' + data["download_name"] + '"'
)
response.headers["X-Report-Reference"] = data["report_id"]

# Một endpoint khác:
response.headers["Location"] = data["return_to"]
~~~

Vấn đề có thể gồm:

- `download_name` được nối raw vào header có cú pháp tham số riêng.
- `report_id` chưa được validate có thể chứa newline hoặc giá trị ngoài schema.
- `return_to` có thể không phải URL/route hợp lệ.
- Nếu báo cáo được truy xuất bằng `report_id` mà không xác minh tenant, có thể là **broken object-level authorization**.
- Nếu response có nội dung riêng tư nhưng bị cache sai, có thể lộ dữ liệu giữa các user.

### 24.2. Thiết kế an toàn hơn

1. **Xác thực actor và tenant** từ phiên được bảo vệ.
2. **Tra cứu report** theo ID và quyền actor; không chấp nhận arbitrary file path.
3. **Chọn tên tải xuống** từ metadata tin cậy hoặc validate basename nghiêm ngặt.
4. **Dùng download API/framework** để xây Content-Disposition đúng grammar.
5. **Chọn redirect từ enum** `reports`, `home`; không nhận raw URL nếu không cần.
6. **Header names và cache policy** cố định do code quản lý.
7. **Kiểm tra output CSV riêng** (công thức spreadsheet, cell escaping, dữ liệu nhạy cảm).
8. **Giới hạn tài nguyên** khi xuất báo cáo; ghi log tối thiểu.
9. **Test** CRLF, quote, Unicode filename, cross-tenant và cache.

### 24.3. Mô hình mã mức ứng dụng

~~~python
def export_report(actor, report_id, repository):
    # Interface giả định, bắt buộc check quyền/tenant.
    report = repository.require_authorized(actor, report_id)

    # Tên file lựa chọn bởi server; framework xử lý header format.
    return send_file(
        report.server_managed_csv_path,
        as_attachment=True,
        download_name="report.csv",
        mimetype="text/csv",
        max_age=0,
    )
~~~

`send_file` là API Flask minh họa. Cần kiểm soát nguồn file, cache/proxy policy, response headers, streaming, content encoding và quyền ở từng hệ thống thật. Không suy ra `max_age=0` luôn tương đương `Cache-Control: no-store`; nếu dữ liệu cần chống lưu cache, hãy **cấu hình cache directives phù hợp** một cách tường minh.

## 25. Những ngộ nhận thường gặp

**“Chỉ cần escape HTML là tránh được response splitting.”** Không. HTTP header parser không phải HTML parser; cần header API và field-specific validation.

**“Thay `\r\n` bằng chuỗi rỗng là đủ.”** Không. Có thể có CR/LF riêng lẻ, nhiều lớp decoding và header-specific semantics. Nếu schema không cho control chars, từ chối.

**“Dùng framework setHeader là 100% an toàn.”** Framework có thể ngăn newline, nhưng header value hợp lệ vẫn có thể tạo open redirect, CORS sai, cache leak hoặc Content-Disposition semantics không mong muốn.

**“HTTP/2 không dùng CRLF nên không thể có header injection.”** Không đúng. Header semantics vẫn có ràng buộc, và có thể có proxy downgrade sang HTTP/1.1 hoặc các parser differences.

**“Gửi được header `X-Demo` là chắc chắn có thể tạo hai phản hồi.”** Không. Đó là dấu hiệu header injection, chưa đủ chứng minh response splitting ở mức message framing.

**“Giá trị đến từ DB thì đã được kiểm soát.”** Không. Dữ liệu đã lưu vẫn có thể không đáng tin khi đi vào HTTP header sink.

**“`Location` hợp lệ vì đã encode dấu xuống dòng.”** Không. Vẫn phải ngăn open redirect hoặc điều hướng sai origin/path.

**“Đã sanitize filename theo HTML nên dùng được trong Content-Disposition.”** Không. Định dạng filename trong header là grammar khác HTML; dùng builder chuyên biệt.

**“Header name chỉ là text.”** Không. Header name là cấu trúc giao thức và có thể ảnh hưởng quyền/security/cache. Đặt tên literal theo code.

**“Vì cookie value đã encode nên session đã an toàn.”** Không. Cần token integrity, HttpOnly, Secure, SameSite, expiry và auth/CSRF policies riêng.

**“CSP giúp tránh mọi lỗi CRLF.”** CSP là một header bảo vệ tài nguyên thực thi ở browser, không thay serialization/validation các HTTP response headers.

**“Lỗi chỉ xảy ra với input trực tiếp từ request.”** Không. Input có thể đến qua DB, queue, webhook, log, CSV import, upstream proxy hoặc AI-generated text.

**“Test browser nhìn thấy body đúng nghĩa là response header an toàn.”** Chưa đủ. Cần kiểm response headers, status, cache/proxy behavior và framing khi có nhiều HTTP hops.

## 26. Checklist code review

1. Có nguồn dữ liệu ngoài nào được dùng trong **HTTP header name/value**, status, Location hoặc Content-Disposition?
2. Có nơi nào tự tạo **raw HTTP response text** hoặc nối header lines bằng `\r\n`?
3. Tên header có hoàn toàn do server kiểm soát hoặc thuộc allowlist rất hạn chế không?
4. Mỗi value có **schema theo nghiệp vụ/header grammar** và giới hạn độ dài/bytes không?
5. Có từ chối CR, LF, NUL và những controls không được phép cho field không?
6. Validation có chạy **sau mọi decode/normalize cần thiết**, trên đúng value cuối cùng?
7. Có “strip/replace newline để sửa” thay vì reject không?
8. Framework/runtime có kiểm tra header validity và những lỗi validation được xử lý có kiểm soát không?
9. `Location` có dùng route enum/URL builder và policy chống open redirect?
10. `Content-Disposition` có dùng download API/builder, filename/basename policy và authorization?
11. `Set-Cookie` có dùng cookie API, tên literal, session integrity và security attributes?
12. `Content-Type` có phản ánh body thật và được chọn từ enum đã phê duyệt?
13. `Cache-Control`/`Vary` có do server quyết định theo loại dữ liệu/tenant không?
14. CORS/CSP/security headers có bị input ngoài hoặc proxy headers chi phối không?
15. Có hệ thống HTTP/2/HTTP/3, proxy/CDN chuyển sang HTTP/1.1 cần test không?
16. Trình tự header normalization ở app server, reverse proxy và cache có nhất quán?
17. Shared cache có thể lưu phản hồi private hoặc cache theo key thiếu tenant/user không?
18. Có test `\r\n`, lone CR/LF, URL encoded newlines, quotes, Unicode và oversized values?
19. Có quan sát thực tế response headers và không chỉ so sánh body string?
20. Log/errors có escape control chars và tránh lộ raw token/secret không?
21. Khi dữ liệu đi tiếp sang HTML, CSV, shell, SQL hoặc AI tool, có kiểm tra theo sink mới không?

## 27. Bài tập thực hành

### Bài 1 — Xác định trust boundary

~~~python
response.headers["X-Preview"] = request.args["message"]
~~~

**Yêu cầu:** xác định nguồn input và sink; giải thích vì sao một ghi chú nhiều dòng không nên nằm trong custom header. Đề xuất dùng JSON body hoặc một mã tham chiếu được validate.

### Bài 2 — Header injection hay response splitting?

Một test đưa chuỗi `"ok\r\nX-Demo: one"` vào một header value. Công cụ quan sát thấy header `X-Demo` mới ở một server giả lập cũ.

**Yêu cầu:** nêu điều gì đã được chứng minh và điều gì **chưa** được chứng minh về khả năng tạo phản hồi thứ hai/cache poisoning. Xác định các lớp HTTP/proxy cần kiểm thử thêm.

### Bài 3 — Redirect an toàn

Một endpoint nhận `return_to` để chuyển người dùng sau khi đăng nhập.

**Yêu cầu:** thiết kế allowlist `home`/`orders`/`profile`, dùng URL builder để tạo `Location` và giải thích vì sao ngăn CRLF không sửa mọi open redirect.

### Bài 4 — Tải file Unicode

Một ứng dụng hỗ trợ tên file Unicode do người dùng đặt.

**Yêu cầu:** dùng Content-Disposition builder/download API, xác định chính sách basename, extension, giới hạn độ dài và cách encode filename đúng header grammar. Vì sao HTML escaping không phải giải pháp?

### Bài 5 — Reverse proxy và shared cache

Một CDN nhận HTTP/2 từ client, giao tiếp HTTP/1.1 với backend và cache báo cáo.

**Yêu cầu:** lập ma trận test CRLF/headers, kiểm tra `Cache-Control`/`Vary` và chính sách tenant, đồng thời phân biệt response splitting với lỗi cache key độc lập.

### Bài 6 — Dữ liệu lưu trong database

Một CSV import đưa `display_name` vào DB bằng prepared SQL. Endpoint sau đó đọc `display_name` và gắn vào `X-Display-Name`.

**Yêu cầu:** giải thích vì sao prepared SQL không bảo vệ sink HTTP header; thiết kế lại luồng nếu tên người dùng có xuống dòng hoặc Unicode và không cần nằm trong protocol metadata.

## 28. Tổng kết

**Response splitting** xuất hiện khi dữ liệu ngoài làm thay đổi cách một thành phần hiểu **ranh giới hoặc cấu trúc phản hồi HTTP**, thường bắt nguồn từ việc đưa CR/LF vào HTTP header trong một implementation hoặc chuỗi proxy không xử lý đúng. Cần phân biệt **header injection** với việc thực sự chia ranh giới thành nhiều phản hồi, đồng thời xem xét cả HTTP/1.x và HTTP/2/3 cùng các điểm chuyển giao thức.

Phòng vệ cốt lõi là **không tự ghép raw HTTP header text**, sử dụng response APIs đã được duy trì, giữ header names cố định, validate values theo **contract của từng field**, từ chối newline/control characters ngoài chính sách, và dùng **URL/cookie/download builders** cho `Location`, `Set-Cookie`, `Content-Disposition`. Bên cạnh đó phải kiểm soát cache, CORS/CSP, quyền tài nguyên, log và những lớp proxy/CDN tham gia đường truyền.

Giống các chủ đề injection khác trong module, một chuỗi an toàn trong SQL hoặc JSON **không tự an toàn** khi trở thành HTTP header. Ranh giới quan trọng nhất vẫn là: **dữ liệu không tin cậy không được biến thành cú pháp giao thức hoặc chỉ dẫn cho các interpreter khác; mỗi sink phải có schema, encoder/API và authorization phù hợp**.
