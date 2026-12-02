# Web server header handling: xử lý HTTP header an toàn trước injection

## 1. Web server header handling là gì?

**Web server header handling** là toàn bộ quá trình máy chủ, reverse proxy, load balancer, framework và middleware **nhận, phân tích, chuẩn hóa, xác thực, sử dụng và tạo HTTP headers**. Headers không chỉ là metadata “đi kèm” request: chúng có thể ảnh hưởng tới cách xác định host, protocol, địa chỉ client, authentication, cache, redirect, CORS, nội dung được parse, độ dài body và phạm vi áp dụng chính sách bảo mật.

Ví dụ một HTTP/1.1 request thông thường:

~~~http
GET /reports/rpt_84ae HTTP/1.1
Host: reports.example.test
Accept: application/json
Authorization: Bearer TEST_ONLY_TOKEN
X-Request-ID: demo-123

~~~

Những giá trị như `Host`, `Authorization` và `X-Request-ID` **không tự trở nên đáng tin chỉ vì chúng nằm ở header**. Client có thể tự gửi hầu hết request headers; proxy có thể thêm, ghi đè hoặc hợp nhất chúng; framework có thể chuẩn hóa cách đọc; và ứng dụng có thể vô tình đưa giá trị header sang ngôn ngữ khác như HTML, SQL, shell, log hoặc response header.

Trong bối cảnh chống injection, câu hỏi cốt lõi là:

> **Dữ liệu header đến từ ai, được tầng nào diễn giải, và nó có được phép điều khiển cú pháp hay quyết định bảo mật ở tầng tiếp theo không?**

Bài **“Web server header handling”** thuộc chương **“Framework operations”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tập trung vào lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Ở đây trọng tâm là **ranh giới header** giữa client, web server, proxy, framework và downstream sinks.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt request headers, response headers, hop-by-hop headers và metadata do proxy cấp.
2. Hiểu việc normalize tên header, parse giá trị, duplicate fields và khác biệt HTTP/1.1–HTTP/2–HTTP/3.
3. Nhận diện CRLF/header injection và response splitting ở nơi tạo response.
4. Thiết lập trust boundary rõ cho `Host`, `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Forwarded-For`.
5. Xử lý hop-by-hop semantics và request framing ambiguity như `Content-Length`/`Transfer-Encoding` theo nguyên tắc loại bỏ sai khác parser.
6. Không dùng raw header làm nguồn quyền cho tenant, redirect, cache key, authentication hoặc log.
7. Thiết kế CORS, cache, cookie, CSP và security headers như **chính sách server-owned**.
8. Viết handler và unit/integration tests cho Node.js/Express, Python/FastAPI, Go và Java/Spring.
9. Triển khai kiểm thử qua reverse proxy hoặc gateway thật, thay vì chỉ unit test ở controller.
10. Lập checklist review tập trung vào data flow, bảo vệ downstream sinks và regression sau thay đổi framework/proxy.

## 2. Header đi qua những tầng nào?

~~~mermaid
flowchart TD
    A["Client gửi bytes / HTTP fields"] --> B["CDN / Load balancer / WAF"]
    B --> C["Reverse proxy / API gateway"]
    C --> D["Web server HTTP parser"]
    D --> E["Framework request object"]
    E --> F["Middleware: auth, tracing, tenant, CORS"]
    F --> G["Application handler"]
    G --> H["DB / service / HTML / redirect / log"]
    G --> I["Response headers"]
    I --> J["Proxy / CDN / browser"]
    K["Trust policy"] -. "Rewrite forwarded metadata" .-> C
    K -. "Reject ambiguous framing" .-> D
    K -. "No raw header in code/SQL/HTML" .-> H
    K -. "Validate response values" .-> I
~~~

Một giá trị có thể đổi hình thức qua nhiều lớp:

- Client gửi nhiều header cùng tên; proxy hợp nhất thành một giá trị hoặc giữ nhiều entries.
- Header names thường được so sánh **không phân biệt chữ hoa/chữ thường** theo HTTP semantics.
- Framework có thể chọn bản đầu tiên, cuối cùng, nối bằng dấu phẩy hoặc cung cấp một danh sách.
- Gateway có thể tạo `X-Forwarded-For`, nhưng cũng có thể giữ giá trị client đã gửi nếu cấu hình không đúng.
- HTTP/2 dùng pseudo-headers và không dùng text-line parsing như HTTP/1.1.
- Response có thể bị CDN/browser cache theo các fields khác với ứng dụng.

**Một đoạn code “đọc header đúng” trong framework không chứng minh toàn bộ chuỗi đã an toàn.** Cần xác định **tầng nào là authority** cho từng giá trị được dùng trong quyết định bảo mật.

### 2.1. Những giả định nguy hiểm

- “Chỉ proxy mới có thể gửi `X-Forwarded-For`.”
- “`Host` là domain của server nên tin được.”
- “`X-Request-ID` đã tồn tại nên có thể copy nguyên sang log/response.”
- “Framework đã parse header, giá trị có thể dùng thẳng trong HTML/SQL.”
- “Tên header đổi chữ hoa/thường sẽ là hai header khác nhau.”
- “Request tới controller là HTTP/2 nên không có nguy cơ sai khác HTTP/1 parser ở ingress.”

Mỗi giả định cần được kiểm với **cấu hình thực tế** và chain proxies, không chỉ dựa trên tên header.

## 3. Phân biệt cú pháp HTTP và giá trị ứng dụng

HTTP fields bao gồm **field name** và **field value**. Ở HTTP/1.1, một header được biểu diễn bằng một dòng giao thức; đối với HTTP/2/3, fields được truyền theo frame/compression format với các ràng buộc khác.

Ví dụ:

~~~http
Accept-Language: vi-VN,vi;q=0.9
X-Request-ID: req_ab12
If-None-Match: "v5"
~~~

Các thành phần này cần được xử lý đúng:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| HTTP parser | Dòng/frame có đúng giao thức? | CR/LF, field name, kích thước |
| Field semantics | Giá trị có grammar riêng không? | `Accept-Language`, `If-Match` |
| Application contract | Ứng dụng có cho giá trị này không? | Supported locale enum |
| Trust origin | Ai thật sự cấp giá trị? | Gateway-generated correlation |
| Authorization | Actor có quyền chọn hành vi không? | Tenant/report access |
| Output context | Giá trị có được đưa sang HTML/SQL/log? | Contextual encoding |

**Header value là dữ liệu đầu vào theo field semantics.** Một chuỗi hợp lệ về cú pháp HTTP vẫn có thể không hợp lệ để dùng làm tên tenant, redirect URI hoặc SQL identifier.

### 3.1. Không đánh đồng “HTTP-valid” với “business-valid”

Một `X-Tenant-ID` gồm các ký tự hợp lệ trong HTTP không chứng minh actor có quyền trên tenant đó. Một `Host` có cú pháp hostname hợp lệ không chứng minh hostname thuộc danh sách công bố. Một `Origin` hợp lệ không chứng minh browser được phép đọc response.

### 3.2. Không “sanitize tất cả” bằng một hàm chung

Với `Accept-Language`, cần parser theo grammar và mapping sang locale cho phép; với `Location`, cần trusted URL construction và allowlist; với `Set-Cookie`, dùng API cookie builder; với `Authorization`, dùng authentication middleware có token validation. **HTML escaping không phải header parser**, và “xóa dấu xuống dòng” không đủ để giải quyết mọi sai khác giữa proxies.

## 4. Request header và response header có trust model khác nhau

**Request headers** là input từ client/những upstream intermediaries; dữ liệu do client gửi thường là **untrusted**. **Response headers** do server/proxy tạo là output, nhưng giá trị có thể chứa data client nếu application copy raw values.

Ví dụ nguy hiểm:

~~~javascript
// ANTI-PATTERN: raw query được đưa vào header Location.
res.setHeader("Location", req.query.next);
res.statusCode = 302;
res.end();
~~~

Rủi ro không chỉ là CRLF. `next` có thể là URL ngoài không được phép (open redirect), có thể vượt giới hạn length/encoding hoặc mang dữ liệu bất hợp lệ. Tốt hơn: ánh xạ user action sang **server-defined paths** hoặc parse/check scheme, origin và URL contract.

### 4.1. Request-side injection

- Client làm sai framing của request.
- Client giả headers của proxy.
- Header được dùng để tạo SQL/NoSQL filter.
- Header trở thành shell/argument/template/log data.
- Host/Origin/Forwarded ảnh hưởng quyết định CORS, redirect, cookie, tenant.

### 4.2. Response-side injection

- Raw value bị nối vào response header line.
- `Location`, `Content-Disposition`, `Set-Cookie` hoặc `Link` nhận input không được kiểm.
- Cache policy biến response riêng thành public cache.
- CORS phản chiếu `Origin` mà không kiểm allowlist.
- CSP được xây bằng string từ input làm sai ngữ pháp hoặc nới chính sách.
- Headers bị proxy overwrite sai hoặc không có trên response lỗi.

### 4.3. Lỗi xuất hiện trước controller

Nếu HTTP parser/gateway từ chối request từ đầu, ứng dụng không có cơ hội tự trả error envelope. Test phải kiểm **server/proxy error response** cũng không rò stack, internal hostname, version metadata quan trọng hoặc raw header value.

## 5. Header names không phân biệt chữ hoa/thường

Trong HTTP, field names có **case-insensitive semantics**. Các cách viết sau cùng chỉ một field name theo logic giao thức:

~~~http
Host: reports.example.test
host: reports.example.test
HOST: reports.example.test
~~~

Điều đó **không có nghĩa** nên cho nhiều `Host` fields trong cùng request. Duplicate handling và validity có quy tắc riêng; với field đơn trị có khả năng ảnh hưởng routing/security, request có nhiều giá trị mâu thuẫn phải bị từ chối theo policy.

### 5.1. Không dùng case để bypass rule

Anti-pattern:

~~~javascript
// Không nên dùng raw header keys với so sánh phân biệt case
// để quyết định quyền hoặc áp đặt security policy.
if (rawHeaders["X-Admin"] === "true") {
  enableAdminMode();
}
~~~

Đúng hơn: **không cấp quyền từ header do client tự chọn**. Nếu một service dùng metadata nội bộ thì phải được gateway cấp ở kênh trusted, xác thực và làm sạch headers client-supplied có tên trùng.

### 5.2. Tên header không phải arbitrary string

Field names có grammar “token” theo chuẩn HTTP. Không cho input từ client quyết định tên response header tùy ý nếu business không cần; sử dụng **tập tên header cố định** và API server để validate syntax. Đừng tự ghép raw header text bằng string.

### 5.3. Test bằng nhiều cách viết

Một test suite nên kiểm các biến thể case cho `Authorization`, `Host`, `Origin`, `X-Forwarded-For` và custom headers đã xác định. Kỳ vọng không được thay đổi quyền/cách xử lý chỉ vì chữ hoa/thường khác nhau.

## 6. Duplicate header fields và cách hợp nhất

Một số field được thiết kế để chứa danh sách values có thể kết hợp, nhưng **không phải mọi field đều có thể nối bằng dấu phẩy**. Một số fields mang semantics đặc biệt, nổi bật là `Set-Cookie` trong response.

Ví dụ có hai giá trị:

~~~http
X-Example: alpha
X-Example: beta
~~~

Không nên tự khẳng định framework sẽ đọc thành `alpha,beta`, giá trị đầu tiên hay cuối cùng. Hành vi tùy HTTP parser, phiên bản runtime, reverse proxy và API truy cập headers.

### 6.1. Nhóm cần chính sách explicit

| Field | Vấn đề khi duplicate/ambiguous | Hướng kiểm |
| --- | --- | --- |
| `Host` | Routing/virtual host confusion | Từ chối ambiguity theo protocol |
| `Content-Length` | Framing mismatch | Reject inconsistent/invalid framing |
| `Transfer-Encoding` | Message body boundaries | Parser chuẩn hóa/từ chối malformed |
| `Authorization` | Auth interpretation mismatch | Không chấp nhận nhiều credential sources mâu thuẫn |
| `Cookie` | Duplicate names/order interpretation | Cookie parser/auth policy nhất quán |
| `Forwarded`/`X-Forwarded-*` | Chuỗi proxy identity | Trusted ingress rewrites |
| `Origin` | CORS/security decisions | Parse expected single origin theo contract |
| `Set-Cookie` | Multiple response fields, không comma-fold tùy tiện | Framework cookie API |
| `Vary` | Cache key selection | Server-owned cache contract |

### 6.2. Đừng gọi `split(",")` trên mọi header

Giá trị header có grammar với quoted strings, parameters hoặc danh sách không áp dụng cho mọi field. Một parser thủ công tách dấu phẩy có thể phá semantics, đặc biệt khi dấu phẩy xuất hiện trong quoted values. Dùng **thư viện parser theo đúng field** hoặc contract đơn giản tự giới hạn (ví dụ chỉ một fixed enum).

### 6.3. Test ở đúng tầng

Một unit test nhận object `{"authorization":"x"}` không thể mô phỏng duplicate raw headers đã bị parser gộp. Để kiểm ambiguity, dùng **HTTP-level tests qua proxy/web server được cho phép**, không chỉ object mock.

### 6.4. Vấn đề không chỉ response bị lỗi

Nếu proxy và backend chọn giá trị khác nhau, request có thể **được gateway cho phép** nhưng backend hiểu thành target/identity khác. Mục tiêu là một interpretation thống nhất hoặc **reject ambiguity**.

## 7. HTTP/1.1, HTTP/2, HTTP/3: cùng ý nghĩa, khác wire format

HTTP/1.1 sử dụng textual lines và dấu kết thúc header section. HTTP/2/HTTP/3 mã hóa header fields bằng cơ chế tương ứng, có **pseudo-headers** như `:method`, `:scheme`, `:authority`, `:path` cho requests.

### 7.1. Vì sao vẫn cần quan tâm request smuggling?

Nhiều hệ thống có chuỗi:

~~~text
Client HTTP/2
  -> CDN terminates HTTP/2
  -> Reverse proxy converts to HTTP/1.1
  -> Backend HTTP/1.1 parser
~~~

Nếu hai lớp **khác nhau về cách xác định body length hoặc field boundaries**, có thể xuất hiện request framing ambiguity. Bảo đảm “browser dùng HTTP/2” không loại rủi ro ở **downgrade/translation layer**.

### 7.2. Pseudo-headers không phải client-defined app headers

HTTP/2/3 có quy tắc về pseudo-header ordering, singleton semantics, lowercase field names và những fields bị cấm. Application/framework thường trình bày thông tin tương đương như scheme/host/path, nhưng reviewer cần biết **tầng nào đã xác thực tính hợp lệ của pseudo-headers**.

### 7.3. Không chuyển raw HTTP/2 fields thành HTTP/1 text bằng cách tự nối

Một gateway tự dựng HTTP/1.1 request line/headers từ untrusted fields có thể làm sai parsing hoặc cho ký tự điều khiển vượt ranh giới. Dùng HTTP protocol stack được duy trì và tuân thủ quy tắc chuyển đổi; test end-to-end qua deployment stack.

## 8. Header injection và CRLF

Trong HTTP/1.1, `CR` (carriage return, `\r`) và `LF` (line feed, `\n`) có vai trò phân cách trong framing. Nếu ứng dụng cho raw string chứa control characters trở thành **text của header line**, nó có thể tạo hiện tượng “header injection” hoặc “response splitting”.

Ví dụ minh họa ý tưởng **không an toàn**:

~~~python
# ANTI-PATTERN: tự ghép HTTP header lines bằng raw input.
raw_http = "HTTP/1.1 302 Found\r\n"
raw_http += "Location: " + user_value + "\r\n"
raw_http += "\r\n"
~~~

Một attacker có thể làm thay đổi cấu trúc response nếu `user_value` được phép chứa HTTP line delimiters tại điểm tạo raw bytes. Trong framework hiện đại, setter API thường có kiểm tra ký tự không hợp lệ; **không dựa vào kiểm tra này như biện pháp duy nhất** nếu còn proxies/legacy code hoặc tự xây text response.

### 8.1. Phòng vệ đúng thứ tự

1. **Không tự tạo raw HTTP header lines**.
2. Dùng framework response API để đặt tên/value header.
3. Chỉ dùng header name cố định do code chọn.
4. Kiểm field-specific semantics: URL/path, filename, request ID, locale.
5. Từ chối CR/LF/other control chars nếu field contract không cho.
6. Không copy raw exception/header vào response.
7. Test thực tế trên reverse proxy và runtime version đang dùng.

### 8.2. “Xóa CR/LF” chỉ là phòng vệ bổ sung

Việc loại CR/LF có thể làm mất dữ liệu, che một input sai hoặc không xử lý open redirect/cache poisoning. Nếu một field cần opaque ID hoặc trusted URL, **parse/reject theo contract** thay vì “sửa input cho chạy”.

### 8.3. Request parsing và response creation là hai boundary

Một server HTTP parser có thể reject CR/LF trong incoming fields, nhưng ứng dụng vẫn có thể chứa newline trong **query, body, database record hoặc upstream error** rồi đưa vào response header. Test cả **đường tạo response**, không chỉ malformed incoming headers.

## 9. Các response headers dễ nhận dữ liệu không tin cậy

| Header | Dữ liệu thường bị đưa vào | Risk cần review |
| --- | --- | --- |
| `Location` | Redirect path, next URL, Host | Header injection, open redirect, host poisoning |
| `Content-Disposition` | Download filename | CRLF, filename parameter/encoding, path confusion |
| `Set-Cookie` | Session/user-provided value | Cookie syntax, injection, thiếu attributes |
| `Link` | Upstream URL, pagination | URL origin/scheme, parsing |
| `Refresh` | Redirect delay/URL | Bypass redirect policy, browser behavior |
| `Access-Control-Allow-Origin` | Request Origin | CORS reflection/cache contamination |
| `Content-Security-Policy` | Dynamic script sources/nonces | Nới policy, sai syntax |
| `Cache-Control` | User-chosen policy | Cache dữ liệu riêng, public cache |
| `ETag` | Raw metadata | Syntax, cache key identity |
| `X-Request-ID` | Incoming trace ID | Log/header injection, correlation spoofing |
| `X-RateLimit-*` | Quota data | Leak internal quota/tenant info |
| Custom diagnostics | Error text/stack | Rò internal details |

### 9.1. Không dùng file path làm download filename

Một tên file trong `Content-Disposition` là **metadata trình bày**, không phải quyền truy cập path. Resolve file từ authorized asset ID, dùng framework API tạo filename parameter đúng encoding/escaping; tránh phản chiếu raw storage path.

### 9.2. URL header có nhiều rủi ro khác CRLF

Một URL có thể hợp cú pháp và không chứa newline nhưng vẫn trỏ đến origin không cho phép hoặc dùng scheme không phù hợp. Test redirect allowlist, canonical URL handling, relative path semantics và token leakage riêng.

### 9.3. Cookie nên qua cookie API

Không ghép `Set-Cookie` raw string từ user input. Dùng framework cookie builder và cấu hình `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, expiration đúng context. **Không coi cookie attributes là thay thế session/authentication validation.**

## 10. Host header: đầu vào có thể điều khiển routing và URL

`Host` trong HTTP/1.1 và authority metadata tương đương trong HTTP/2/3 giúp server xác định target authority. Client có thể chọn giá trị này khi gửi request; việc một request đến đúng IP/load balancer **không chứng minh Host hợp lệ đối với ứng dụng**.

### 10.1. Các đường rủi ro

- Sinh email password-reset có absolute link dựa trên raw `Host`.
- Chọn tenant theo hostname mà không có allowlist/domain ownership.
- Tạo redirect `https://<raw-host>/...`.
- Sinh canonical URL/sitemap từ request mà không kiểm host.
- Cache key ở CDN dựa trên host khác với backend.
- Proxy route dựa trên một authority, backend dùng authority khác.
- Sinh OAuth/SAML callback URL sai vì host được client kiểm soát.

### 10.2. Trusted public origin

Nhiều ứng dụng có thể xác định `PUBLIC_ORIGIN` (ví dụ `https://reports.example.test`) từ **deployment config được bảo vệ**. Với multi-domain/tenant custom domains, lookup hostname chỉ được chấp nhận khi domain đã được **xác minh sở hữu và map tới tenant đúng**, chứ không lấy raw Host làm tenant ID hoặc public URL tùy ý.

### 10.3. Test matrix Host

- Known first-party hostname → route đúng.
- Unknown hostname → reject trước khi sinh links.
- Host đúng cú pháp nhưng không thuộc tenant → deny.
- Host viết hoa/thường khác nhau → canonical hóa theo URL/host semantics.
- Host có port ngoài policy → reject/canonicalize đúng.
- Host và forwarded host mâu thuẫn → dùng trusted ingress policy, không tùy tiện chọn.
- Host chứa input sai grammar → reject ở HTTP parser/application gateway.
- Password-reset email luôn dùng allowlisted canonical origin.

### 10.4. Không dùng raw Host làm authorization

Một actor có quyền tenant A không tự có quyền tenant B khi thay `Host`; domain routing và authorization trên resource phải **cùng thống nhất tenant context**. Test cross-tenant khác với host-format validation.

## 11. Forwarded headers: client IP, scheme, host và proxy chain

Reverse proxies thường cấp metadata về request ban đầu bằng các fields như `Forwarded` hoặc các convention `X-Forwarded-*`. Những fields này **chỉ đáng tin khi đến từ proxy được xác minh và được normalize theo policy**.

Ví dụ topology:

~~~text
Internet client
    -> Trusted CDN
    -> Trusted API gateway
    -> Internal app server
~~~

### 11.1. Các field thường gặp

- `Forwarded`: field theo chuẩn, có parameters như `for`/`proto`/`host` với grammar riêng.
- `X-Forwarded-For`: chuỗi các địa chỉ, convention nhiều lớp.
- `X-Forwarded-Proto`: scheme phía client/edge, ví dụ HTTPS.
- `X-Forwarded-Host`: host phía client/edge.
- `X-Real-IP`: convention của một số proxy.

Chúng **không có cùng grammar**; không viết parser chung kiểu tách chuỗi theo dấu phẩy rồi chọn phần tử đầu tiên cho mọi field.

### 11.2. Trusted proxy list không phải một boolean toàn cục tùy tiện

Chính sách nên định nghĩa chính xác **dải mạng hoặc danh tính proxy được phép**, thứ tự trusted hops, cách xử lý multiple values và trường hợp direct-to-backend access. Không bật “trust all proxies” trên một service có thể nhận request trực tiếp từ internet.

### 11.3. Gateway phải xử lý client-supplied forwarding metadata

Tại trust boundary, edge/gateway nên **loại bỏ hoặc thay thế những forwarded headers không được tin** trước khi chèn metadata đáng tin theo topology. Nếu cứ append vào một giá trị do client tự gửi mà backend lại chọn nhầm phần tử, rate limiting hoặc logging identity có thể sai.

### 11.4. Hệ quả bảo mật

- Bypass IP-based allowlist/rate limiting.
- Sai redirect HTTPS hoặc thiếu secure cookie decision.
- Sinh absolute URL từ forwarded host giả.
- Lộ hoặc lẫn tenant routing.
- Sai attribution logs/audit.
- Đặt cache key theo host/scheme sai.
- Authentication callback URL sai.

### 11.5. Kiểm “direct access” độc lập

Nếu app server được thiết kế chỉ nhận gateway, cần network ACL/mTLS/service identity để chặn direct requests. **Framework trust-proxy setting không phải firewall**; phải test cả app qua proxy lẫn attempt trực tiếp trong test network cô lập.


## 12. Thiết kế policy cho forwarding metadata

Một lỗi thường gặp là xây business logic trực tiếp trên `X-Forwarded-For` hoặc `X-Forwarded-Proto` như thể chúng là kết quả xác thực.

~~~javascript
// ANTI-PATTERN: không xác minh nguồn metadata.
const clientIp = req.headers["x-forwarded-for"]?.split(",")[0];
const scheme = req.headers["x-forwarded-proto"] || "http";
~~~

Việc lấy phần tử đầu tiên không có ý nghĩa an toàn chung; hành vi đúng phụ thuộc danh sách các proxy tin cậy, thứ tự hops và cách ingress loại bỏ giá trị client tự chèn.

### 12.1. Chính sách nên được thiết kế từ network topology

Ví dụ mô hình được quản trị:

~~~text
[Internet]
   |
   v
[CDN đã xác thực]
   |
   v
[Gateway - chỉ nhận từ CDN]
   |  Xóa forwarding metadata từ bên ngoài
   |  Ghi lại client source theo protocol được quản trị
   v
[App - chỉ nhận gateway qua mạng nội bộ]
   |
   +-- Ứng dụng dùng actor identity từ auth middleware
   +-- IP metadata chỉ phục vụ telemetry/rate policy khi đủ tin cậy
~~~

Trong thực tế, trusted client IP có thể cần thuật toán theo **danh sách proxy tin cậy từ phải sang trái hoặc cơ chế được framework hỗ trợ**, không tự chọn một phần tử cố định mà bỏ qua topology.

### 12.2. Không dùng IP làm yếu tố quyền duy nhất

Dù IP đã được xác nhận chính xác, nó không thay user authentication và authorization. NAT, shared network, VPN, IPv6 và proxies khiến IP mang ý nghĩa khác với danh tính người dùng; có thể dùng cho abuse controls theo threat model, không mặc định cấp quyền đọc dữ liệu.

### 12.3. Khi nào có thể tin `Forwarded`?

Chỉ sau khi ingress được cấu hình rõ: caller là proxy trusted, các giá trị trước đó đã được xử lý theo policy, số hops/format phù hợp, direct app access bị kiểm soát. `Forwarded` là một **field được chuẩn hóa về cú pháp**, không phải chữ ký xác thực của proxy.

### 12.4. Unit tests và deployment tests

| Kịch bản | Kỳ vọng |
| --- | --- |
| Header forwarding do client gửi tới public edge | Edge ghi đè/bỏ theo policy |
| Request qua trusted proxy | App nhận metadata từ trusted hop |
| Request trực tiếp tới app từ nguồn ngoài | Không vào được app hoặc không được tin forwarded values |
| Header chain malformed | Reject hoặc đánh dấu unknown, không dùng cho quyền |
| Số hops khác topology | Không chọn bừa IP đầu tiên |
| `proto=https` do client tự gửi vào HTTP | Không nâng mức secure giả tạo |
| `host` mâu thuẫn với allowlist | Không sinh redirect từ host lạ |
| IPv6/ports/quoted `Forwarded` | Parse theo grammar, không chỉ split tùy tiện |

**Bằng chứng quan trọng** là test qua đúng proxy/web server phiên bản đang deploy; unit test giả `req.headers` không chứng minh ingress đã strip header.

## 13. Correlation ID, tracing và header spoofing

`X-Request-ID`, `traceparent` và custom trace fields có ích cho observability. Nhưng **correlation metadata chưa phải authorization token** và caller có thể tự cung cấp nhiều values.

### 13.1. Nguyên tắc

- Phân biệt **client-supplied hint** và **server-generated trace ID**.
- Dùng thư viện tracing tuân thủ định dạng và bounds của protocol đang dùng.
- Không tin client-provided `traceparent` như bằng chứng actor hoặc quyền.
- Giới hạn chiều dài, ký tự và số lượng tracing/baggage fields.
- Không lấy ID thô làm metric label cardinality cao hoặc key của thao tác có quyền.
- Không phản chiếu arbitrary header values vào response/log mà chưa có policy.
- Không ghi secrets, PII hoặc raw Authorization/Cookie trong diagnostics.

### 13.2. Ví dụ tạo opaque server ID

~~~python
from uuid import uuid4

def issue_request_id() -> str:
    return "req_" + uuid4().hex
~~~

Tại ingress, hệ thống có thể tạo ID mới hoặc công nhận ID của trusted upstream khi **nguồn và format được xác minh**. Phân biệt ID dùng để nối traces và ID dùng để lookup private support data; cả hai không cấp quyền.

### 13.3. Log injection từ header

~~~python
# ANTI-PATTERN: đưa user input thẳng vào log line tự ghép.
logger.info("client_request_id=" + incoming_request_id)
~~~

Nếu input chứa newline/control characters ở một path hoặc format khác, nó có thể làm sai bản ghi audit. Dùng structured logging, field-size limits, redaction, safe serializers và server ID; cũng không ghi raw `Authorization`, `Cookie` hoặc `Set-Cookie`.

### 13.4. Tracing baggage có thể chứa PII

Một số tracing systems cho phép baggage đi xuyên các services. Đừng copy arbitrary client baggage sang internal traces hoặc response; cần allowlist key, size, privacy controls và tenant isolation.

## 14. HTTP message framing và request smuggling: ranh giới parser

**HTTP request smuggling** có thể xuất hiện khi hai thành phần liên tiếp **không đồng ý về ranh giới giữa các requests**, đặc biệt trong những chains chuyển đổi protocol hoặc diễn giải body framing khác nhau.

Các khái niệm cần hiểu:

- `Content-Length` mô tả độ dài message content trong những tình huống protocol cho phép.
- `Transfer-Encoding` trong HTTP/1.1 mô tả coding/transfer framing theo quy tắc riêng.
- Các tổ hợp **mâu thuẫn hoặc malformed** phải được xử lý nhất quán theo chuẩn, thay vì một tầng tin `Content-Length` còn tầng khác diễn giải `Transfer-Encoding`.
- Trong HTTP/2/3, framing theo frames có quy tắc riêng; translation sang HTTP/1.1 có thể tạo risk nếu implementation không chuẩn.
- Một request smuggling issue không cần lộ stack hoặc có injection SQL; nó xuất phát từ **sai khác HTTP parsers**.

### 14.1. Không tự viết message parser

Một web service hiện đại nên dùng HTTP stack được duy trì, cập nhật bản vá, reject malformed requests và normalize bằng gateway được kiểm soát. Không tự xây request forwarding bằng `split("\r\n")`/string concatenation, đặc biệt ở ingress có nhiều tenants.

### 14.2. Test mục tiêu là **không có parser disagreement**

Một chuỗi proxy/backend phải thống nhất một trong hai:

1. Request được parse theo **cùng interpretation** ở mọi lớp; hoặc
2. Request ambiguous/malformed bị **reject trước khi forward**.

Không cần gửi request smuggling payload tới production để kiểm chính sách. Dùng bộ kiểm thử được ủy quyền trong môi trường staging cô lập, synthetic requests và công cụ giao thức được kiểm soát.

### 14.3. Các nhóm kiểm nên có

| Nhóm | Mục tiêu |
| --- | --- |
| `Content-Length` sai kiểu/giá trị | Bị reject theo HTTP parser contract |
| Duplicate/mismatched length indicators | Không chấp nhận framing mâu thuẫn |
| `Transfer-Encoding` malformed | Reject/handle theo protocol |
| Tổ hợp framing conflict | Không khác biệt giữa edge/backend |
| HTTP/2 → HTTP/1.1 translation | Không tạo framing không hợp lệ |
| Request trailers/upgrade | Không chuyển sai boundaries |
| Oversized headers/body | Resource limit có hiệu lực ở ingress |
| Keep-alive/pipelining | Không trộn response giữa requests |

### 14.4. Header limit và timeout là lớp bảo vệ bổ sung

Header count/size limits, request line limits, header-read timeout, body-size quotas, concurrent connections limits và upstream timeouts giúp giảm DoS nhưng **không thay sửa parser disagreement**. Quá nhiều header fields hợp cú pháp vẫn có thể làm tốn CPU/memory.

### 14.5. Không đo “đã ngăn smuggling” bằng HTTP 400 đơn lẻ

Nếu edge trả 400 sau khi backend đã nhận một phần bytes hoặc đã xử lý request tiếp theo, hệ thống vẫn có vấn đề. Integration test nên quan sát downstream requests, connection state và server logs qua **fixture vô hại**, không chỉ status ngoài cùng.

## 15. Hop-by-hop headers và proxy forwarding

HTTP có cơ chế chỉ định những fields áp dụng cho **một connection hop**, khác với end-to-end metadata. `Connection` có thể mang tên những fields không được forward như end-to-end fields; các fields liên quan upgrade/transfer semantics cũng cần xử lý đặc biệt.

### 15.1. Vì sao đây là trust boundary?

Nếu một proxy **không loại bỏ đúng** những connection-specific fields khi forward, một client có thể ảnh hưởng việc backend có nhận hoặc bị loại một header mà backend dùng để xác thực hay không. Rủi ro phụ thuộc cách gateway/backend thực hiện field handling.

### 15.2. Không forward raw header object không chọn lọc

~~~javascript
// ANTI-PATTERN trong proxy tự viết:
upstreamRequest.headers = req.headers;
~~~

Không chỉ vậy: code sau có thể không thực sự chạy tùy HTTP client API, nhưng **ý định copy toàn bộ** là thiết kế nguy hiểm. Proxy nên có **allowlist end-to-end fields hoặc policy chuẩn**, remove connection-specific fields, synthesize trusted forwarding metadata và tránh duplicate/ambiguous fields.

### 15.3. Hop-by-hop và `Connection`

Thực hiện theo protocol library/proxy chuẩn; không tự duy trì một chuỗi tên header thiếu chính xác rồi áp cho mọi HTTP version. Với HTTP/2, connection-specific fields có các hạn chế nghiêm ngặt hơn; translation phải tuân theo protocol.

### 15.4. Trường hợp `Upgrade`/WebSocket

WebSocket handshake/HTTP upgrade có quy tắc riêng. Proxy phải chỉ upgrade trên các routes/protocols được cho phép, giữ authentication/Origin policies và resource limits. Không suy rằng một header `Upgrade` từ client tự cấp quyền chuyển connection mode.

### 15.5. Test qua proxy thật

- Dữ liệu `Connection` từ client không xóa được auth header mà backend cần.
- Không duplicate `Authorization`/`Host` mâu thuẫn ở backend.
- Upgrade chỉ ở endpoint hỗ trợ.
- Hop-specific fields không lọt thành metadata application.
- HTTP/2 translation không tự tạo header bị cấm.

## 16. `Content-Type`, `Accept` và lựa chọn parser

`Content-Type` và `Accept` là input ảnh hưởng cách ứng dụng **chọn định dạng đầu vào/đầu ra**. Một route chỉ nên nhận media types mà nó thực sự hỗ trợ; không để một field bất kỳ làm hệ thống tự chuyển sang parser có quyền rộng hơn.

### 16.1. Content-Type không chứng minh content hợp lệ

~~~http
Content-Type: application/json
~~~

Body vẫn có thể malformed hoặc chứa JSON object sai schema. Middleware/parser phải validate syntax và resource limits; domain layer phải validate shape/authorization. Đừng dùng `Content-Type` thay actual validation.

### 16.2. Media type phải được parse, không so bằng substring

~~~javascript
// ANTI-PATTERN:
if (req.headers["content-type"]?.includes("json")) {
  // Dùng parser JSON.
}
~~~

Media type có type/subtype/parameters và có thể có nhiều biến thể/cách viết. Sử dụng framework/content-type parser được hỗ trợ; nếu ứng dụng chỉ chấp nhận `application/json` và charset cụ thể, test chính xác contract ấy.

### 16.3. XML, YAML và template có behavior riêng

- XML parser có thể xử lý DTD/external entities nếu không harden.
- Unsafe YAML loaders có thể dựng object không an toàn.
- Multipart/form-data có file parts và size limits riêng.
- JSON parsing không ngăn object bị đưa thành NoSQL query sau đó.
- HTML/text output cần contextual encoding.

Header `Content-Type` chỉ chọn parser; **phòng vệ injection nằm ở parser và downstream sink**.

### 16.4. Accept/content negotiation phải có fallback an toàn

Một client gửi `Accept: text/html` không nên khiến API error handler đột ngột render template có raw user content. Test cả success, validation error và unexpected error responses theo media negotiation contract.

### 16.5. `Content-Encoding` và decompression

Body có thể được nén. Ingress cần giới hạn **compressed bytes, decompressed size/ratio, time/memory** và tránh giải nén nhiều lần không kiểm soát giữa proxy/backend. Một body nhỏ trên wire vẫn có thể tiêu tốn tài nguyên lớn sau decompress.

## 17. Origin, CORS và preflight

CORS là chính sách cho browser quyết định trang ở origin khác có thể **đọc** response hay không; nó **không phải cơ chế authentication hoặc authorization** của API.

### 17.1. `Origin` là input từ request

Không phản chiếu `Origin` vô điều kiện:

~~~javascript
// ANTI-PATTERN: phản chiếu origin mà không policy.
res.setHeader(
  "Access-Control-Allow-Origin",
  req.headers.origin || "*"
);
res.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Một cấu hình an toàn phải ánh xạ origins được phép sang header response theo policy. Nếu cho credentials, `Access-Control-Allow-Origin` phải là **origin cụ thể hợp lệ**, không wildcard. Quy tắc CORS còn phụ thuộc browser và preflight.

### 17.2. Định nghĩa allowlist theo origin, không substring

Origin gồm scheme, host và port; so sánh trên **parsed origin** đã chuẩn hóa theo URL semantics. Không dùng `endsWith("example.com")` nếu có thể chấp nhận domain không thuộc kiểm soát; không tin `Origin: null` trừ khi policy có use case cụ thể đã review.

### 17.3. `Vary: Origin` khi response thay đổi theo request Origin

Nếu server chọn `Access-Control-Allow-Origin` khác nhau theo `Origin`, cache thường cần chính sách `Vary: Origin` thích hợp để tránh phân phối response headers sai giữa origins. Nhưng `Vary` **không tự thay** xác thực/ủy quyền hoặc cache-control cho dữ liệu riêng.

### 17.4. Preflight không chứng minh user có quyền

OPTIONS preflight có thể hợp CORS nhưng mutation thực tế vẫn cần token/session/CSRF defenses tùy authentication model, resource authorization và rate limits.

### 17.5. Test matrix CORS

| Input | Kỳ vọng |
| --- | --- |
| Known origin | Specific allowed-origin theo config |
| Unknown origin | Không cấp quyền đọc theo CORS |
| Origin có domain lookalike | Không match allowlist |
| Origin khác scheme/port | Theo exact origin policy |
| `null` origin | Reject trừ khi explicitly allowed |
| Credentials mode | Không wildcard allow-origin |
| Response lỗi 4xx/5xx | CORS/error contract không bypass |
| Cache với origins khác nhau | Không cross-origin header contamination |

## 18. Cache-related headers và dữ liệu nhiều tenant

HTTP caching có thể làm response được lưu/tái sử dụng ở browser, CDN hoặc shared proxy. Một lỗi cache key/`Vary`/`Cache-Control` có thể biến **header manipulation** thành data leakage giữa actors/tenants.

### 18.1. Không cho client quyết định cache policy

~~~javascript
// ANTI-PATTERN:
res.setHeader("Cache-Control", req.query.cache_policy);
~~~

Server phải chọn policy theo **data classification và authentication context**:

- Private user/account responses: cân nhắc `Cache-Control: private` hoặc `no-store` theo độ nhạy và yêu cầu sản phẩm.
- Public immutable assets: có thể dùng shared cache với versioned URLs.
- Responses thay đổi theo `Origin`, locale hoặc content negotiation: xác định `Vary`/cache key đúng.
- Authenticated API responses: cấu hình CDN rõ ràng, không để một route public cache nhầm PII.

### 18.2. Cache key phải phản ánh semantics

Nếu backend chọn tenant theo `Host` hoặc header khác mà CDN không đưa vào cache key, response của tenant A có thể bị cấp cho tenant B. Không giải quyết chỉ bằng “chuẩn hóa Host”; cần xác định **nguồn tenant đáng tin, cache partitioning và authorization**.

### 18.3. `Vary` không phải chỗ đặt toàn bộ input

Tạo `Vary` từ danh sách field names mà server hỗ trợ; không ghép raw request header values thành `Vary`. Chọn quá nhiều fields có thể gây cache fragmentation hoặc abuse.

### 18.4. Test cache theo actor/tenant

- Hai tenants khác nhau yêu cầu cùng path.
- Request có `Authorization` khác nhau.
- Host/canonical origin khác nhau.
- CORS Origin khác nhau.
- `Accept-Encoding`/`Accept-Language` khác nhau nếu response variation thật.
- Error/redirect/cookie responses có cache policy rõ.
- Shared CDN không cấp response private cho actor khác.

### 18.5. Header spoofing có thể thành cache poisoning

Nếu application dùng raw `X-Forwarded-Host` để sinh absolute links trong body nhưng CDN cache không phân biệt field đó, một request sai có thể làm thay nội dung được cache cho người khác. Chống bằng **trusted forwarding policy và cache key/response consistency**, không chỉ filter ký tự.

## 19. Cookie, session và authentication headers

### 19.1. Request `Cookie` là dữ liệu chưa tin cậy

Client có thể sửa/tạo cookie; server phải xác minh session/token theo cơ chế auth, không cho cookie plain-text như `is_admin=true` trở thành quyền. Cookie parsing, duplicate names và path/domain scoping cần được kiểm theo framework.

### 19.2. Response `Set-Cookie` phải qua API chuyên dụng

Dùng framework cookie builder để set name/value/attributes. Không ghép raw string chứa user input vào `Set-Cookie`, đặc biệt khi session value được lưu hoặc forward qua proxies.

### 19.3. Cookie attributes thường cần review

| Attribute | Ý nghĩa chính |
| --- | --- |
| `Secure` | Chỉ gửi cookie qua secure transport theo browser semantics |
| `HttpOnly` | Hạn chế truy cập từ JavaScript |
| `SameSite` | Chính sách cross-site cookie delivery |
| `Path` | Phạm vi path của cookie |
| `Domain` | Phạm vi domain/subdomains |
| `Max-Age`/`Expires` | Lifetime |
| Cookie name prefixes | Có thể áp thêm constraints trong browsers hỗ trợ |

Không có attribute đơn lẻ nào thay **authN/authZ, token rotation hoặc CSRF protection**.

### 19.4. Authorization header không phải SQL/filter value

`Authorization` phải được phân tích theo authentication scheme có hỗ trợ, validate credential và map ra **trusted actor context**. Không gửi raw token vào query string, logs, response headers hoặc metric tags.

### 19.5. Các đường gây nhầm lẫn

- Request có nhiều `Authorization` fields.
- Token cũng tồn tại trong cookie và header với identities khác nhau.
- Proxy xóa/ghi đè `Authorization` không đúng.
- `X-User-ID` do client gửi bị backend tin.
- Cache response có `Set-Cookie` hoặc PII ngoài policy.

Thiết kế một **credential precedence policy** rõ ràng và tests cho conflict; nếu không hỗ trợ nhiều authentication schemes, reject ambiguity thay vì tùy tiện chọn.

## 20. CSP và các security response headers

Một tập security headers thường được cấu hình **tại framework/gateway**:

| Header | Ý nghĩa |
| --- | --- |
| `Content-Security-Policy` | Hạn chế nguồn và cách tải/chạy nội dung theo browser |
| `X-Content-Type-Options: nosniff` | Hạn chế MIME sniffing theo browser |
| `Strict-Transport-Security` | HSTS cho HTTPS theo phạm vi |
| `Referrer-Policy` | Chính sách thông tin referrer |
| `Permissions-Policy` | Hạn chế một số browser capabilities |
| `Cross-Origin-Opener-Policy` | Điều chỉnh browsing context isolation |
| `Cross-Origin-Resource-Policy` | Điều khiển cross-origin resource embedding theo browser |
| `Cross-Origin-Embedder-Policy` | Cấu hình cross-origin isolation/resource behavior |

### 20.1. CSP là defense in depth cho XSS

CSP giúp giới hạn một số hành vi ngay cả khi có injection vào HTML/JS; nhưng **không thay contextual output encoding**. Không tạo `script-src` hay `connect-src` từ raw request host/origin, vì user có thể khiến policy nới ngoài ý định.

### 20.2. Nonce phải tạo ở server

Nếu dùng CSP nonce, nonce phải có entropy phù hợp, sinh cho response theo policy và được đồng bộ với trusted template/script tags. Không nhận nonce trực tiếp từ request header rồi cấp quyền bằng CSP.

### 20.3. HSTS phải dựa vào deployment topology

Ứng dụng đứng sau TLS-terminating proxy có thể thấy connection backend là HTTP. Đừng tự quyết có bật HSTS hay secure cookies chỉ vì `X-Forwarded-Proto` client gửi; dùng trusted edge metadata và cấu hình HTTPS deployment đúng.

### 20.4. Security headers có trên error response không?

Framework handler có thể set headers ở success path nhưng bỏ qua parser/gateway error pages, redirect hoặc static file path. Test các routes và status code quan trọng, đặc biệt khi lỗi được tạo **trước ứng dụng**.

### 20.5. Không xem security headers là công cụ “chữa” query/command injection

CSP/HSTS/cookie attributes không làm SQL concatenation hoặc shell command string trở nên an toàn. Mỗi injection sink cần bảo vệ đúng grammar và quyền thực thi.

## 21. Authorization, identity và custom internal headers

Một microservice có thể nhận metadata như `X-Authenticated-User` hoặc `X-Tenant-ID` từ gateway. Nếu backend có thể được gọi trực tiếp hoặc gateway không strip client-supplied values, những fields này có thể trở thành **kênh giả danh**.

### 21.1. Định nghĩa authority của identity

~~~mermaid
flowchart TD
    A["Untrusted external request"] --> B["Gateway authN"]
    B --> C["Trusted actor/tenant claims"]
    C --> D["Authenticated service-to-service channel"]
    D --> E["Backend reconstructs trusted context"]
    E --> F["Resource authorization"]
    G["Client X-User-ID / X-Tenant-ID"] -. "Not authority" .-> B
~~~

Một mô hình tốt có thể dùng token được ký hoặc mTLS kết hợp metadata nội bộ, với issuer/audience/expiry/trust policy được xác minh. **Tên header tự thân không phải chứng thực**.

### 21.2. Bảo vệ direct backend

- Network ACL/firewall chỉ cho ingress hợp lệ.
- mTLS/service identity khi phù hợp.
- Gateway strip/rewrite identity headers từ client.
- Backend verify trusted identity context.
- Không trust arbitrary client-provided headers chỉ vì deployment bình thường có proxy.

### 21.3. Tenant routing không tương đương tenant authorization

Dù gateway chọn tenant từ custom domain, backend vẫn cần đối chiếu actor membership/role, resource owner và row/query scope. Test chuyển Host/`X-Tenant-ID` không cấp quyền ngoài tenant.

### 21.4. Các API nhận user-defined header names

Nếu sản phẩm là webhook proxy hoặc API gateway cho tenant định nghĩa header outbound, cần allowlist names, cấm headers nhạy cảm (ví dụ hop-by-hop, auth/internal routing), field-value controls và ownership/egress policies. Không cho tenant overwrite internal auth/trace headers.

## 22. Error handling và headers

Một request không hợp lệ có thể gây lỗi ở HTTP parser, gateway, auth middleware, body parser, controller hoặc downstream service. Nơi tạo lỗi quyết định response shape và headers.

### 22.1. Public response mẫu

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Yêu cầu không hợp lệ.",
    "request_id": "req_a1b2"
  }
}
~~~

`request_id` phải do server hoặc trusted proxy tạo/validate; không copy arbitrary client value. Body public không chứa raw header object, token, cookie, stack hoặc internal hostname.

### 22.2. Những dữ liệu không nên echo trong lỗi

- `Authorization` hoặc cookies.
- Full `Host`/`Forwarded` chains khi chứa details nhạy cảm.
- User-supplied `X-Request-ID` chưa kiểm.
- Raw body hoặc URL chứa secret query parameters.
- Parser error stack/internal service names.
- Full `Set-Cookie`, session IDs, HTTP client configuration.
- Header bytes control characters hoặc giá trị quá dài.

### 22.3. 4xx/5xx không chứng minh no-side-effects

Một app có thể tạo DB job hoặc gọi upstream trước khi phát hiện invalid header (nhất là khi header được dùng muộn). Test invalid input phải assert **không có privileged effects trái phép**; với error sau commit, cần idempotency/unknown-outcome policy.

### 22.4. Proxy-generated errors có thể khác application errors

Reverse proxy có thể trả 400/413/431/502/503/504 trước khi request tới app. Đừng hứa mọi lỗi có cùng JSON envelope nếu không kiểm soát tầng đó; thay vào đó, test **public-safe content, response headers và client behavior** đúng contract từng layer.

### 22.5. Cache policy trên errors

Không cache errors chứa thông tin account/token/scope nếu không có chính sách rõ; error redirects và 3xx/4xx caching cũng cần review. `Cache-Control: no-store` là lựa chọn thích hợp cho nhiều responses nhạy cảm nhưng không nên áp máy móc lên mọi static public response.


## 23. Node.js/Express: boundary handling trong ứng dụng

Express có `trust proxy` cho phép diễn giải một số thuộc tính client IP/hostname/protocol dựa trên forwarding metadata. Cấu hình này chỉ hợp lý khi có **trusted network topology**.

### 23.1. Anti-pattern

~~~javascript
// Nếu app có thể nhận request trực tiếp, đây là cấu hình nguy hiểm.
app.set("trust proxy", true);

// Đừng sinh security-sensitive URL từ request hostname/protocol
// khi nguồn forwarding headers chưa được chứng thực.
const base = req.protocol + "://" + req.hostname;
~~~

Một `Host`/`X-Forwarded-Host` được gửi tới đúng IP của server không tự chứng minh nó thuộc domain được cấp phép.

### 23.2. Canonical origin, fixed redirect và server request ID

~~~javascript
import express from "express";
import { randomUUID } from "node:crypto";

const app = express();
const PUBLIC_ORIGIN = "https://reports.example.test";
const DESTINATIONS = Object.freeze({
  home: "/",
  reports: "/reports",
});

app.disable("x-powered-by");
// Chỉ dùng false ở ví dụ app không cần trusted proxy metadata.
app.set("trust proxy", false);
app.use(express.json({ limit: "64kb" }));

app.use((_req, res, next) => {
  res.locals.requestId = "req_" + randomUUID();
  res.setHeader("X-Request-ID", res.locals.requestId);
  res.setHeader("X-Content-Type-Options", "nosniff");
  next();
});

app.get("/go", (req, res) => {
  const code = req.query.destination;
  if (typeof code !== "string" ||
      !Object.hasOwn(DESTINATIONS, code)) {
    return res.status(400).json({
      error: {
        code: "INVALID_DESTINATION",
        request_id: res.locals.requestId,
      },
    });
  }
  return res.redirect(303, DESTINATIONS[code]);
});

app.get("/public-origin", (_req, res) => {
  res.json({ origin: PUBLIC_ORIGIN });
});
~~~

Đây là demo, không phải production application: chưa có authentication, CORS, CSP, rate limiting, trusted ingress/host allowlist và error handling toàn tuyến. `PUBLIC_ORIGIN` phải đến từ deployment config được xác minh; trong multi-domain SaaS cần domain registry và tenant ownership checks.

### 23.3. Không dùng raw header để điều khiển sink

`req.get("X-Report-Format")` phải qua enum, không tự thành CLI option. `req.get("X-Tenant-ID")` không cấp quyền tenant. `req.get("X-Request-ID")` chỉ là client data nếu chưa được ingress kiểm.

## 24. Node HTTP response API và CRLF

Node có `res.setHeader` và `res.writeHead` để tạo response fields; runtime hiện đại có thể từ chối ký tự header không hợp lệ. Tuy nhiên **một `Location` hợp cú pháp vẫn có thể là open redirect**, và một raw user-provided `Cache-Control` vẫn có thể làm lộ dữ liệu private.

~~~javascript
import http from "node:http";

const ROUTES = new Map([
  ["home", "/"],
  ["reports", "/reports"],
]);

function chooseRedirect(key) {
  if (typeof key !== "string" || !ROUTES.has(key)) {
    throw new Error("INVALID_DESTINATION");
  }
  return ROUTES.get(key);
}

const server = http.createServer((_req, res) => {
  res.setHeader("Content-Type", "text/plain; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.statusCode = 200;
  res.end("OK");
});
~~~

### 24.1. Không fallback sang socket write

Nếu `setHeader` ném lỗi khi nhận CR/LF, không cố “sửa” bằng cách dùng `res.socket.write` để tự ghép HTTP header lines; điều đó có thể tái tạo response splitting.

### 24.2. Raw header APIs là công cụ chẩn đoán

Một số Node HTTP APIs cho phép nhìn dữ liệu raw headers hoặc normalized headers. Chúng có thể hữu ích để debug duplicate field semantics, nhưng không nên tự chế authentication/Host logic tách rời core parser.

### 24.3. Domain semantics vẫn bắt buộc

Kiểm origin, filename, cookie value, enum và redirect target riêng; HTTP-valid chưa phải business-valid.

## 25. Python FastAPI/ASGI: Host validation

ASGI server parse HTTP trước khi FastAPI thấy request. Middleware của ứng dụng không kiểm tất cả malformed framing bị từ chối ở ingress.

~~~python
from uuid import uuid4
from fastapi import FastAPI, Request
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI(debug=False)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["reports.example.test"],
)

@app.middleware("http")
async def request_id(request: Request, call_next):
    request.state.request_id = "req_" + uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response

@app.get("/health")
async def health(request: Request):
    return {
        "status": "ok",
        "request_id": request.state.request_id,
    }
~~~

### 25.1. Ý nghĩa và giới hạn

- `TrustedHostMiddleware` kiểm Host theo application policy, không cấp quyền tenant/resource.
- Nếu server/proxy đã chọn host sai do forwarded settings, cần sửa ingress trust boundary.
- Một middleware có thể reject request trước khi request-ID middleware chạy.
- Parser/gateway errors có thể xuất hiện trước FastAPI và cần security policy riêng.
- ASGI `scope` có raw byte-pair headers; convenience interface không luôn đủ để chứng minh duplicate handling.

### 25.2. Trusted proxy phải được cấu hình ở ASGI server/deployment

Nếu dùng Uvicorn hoặc ASGI server khác phía sau gateway, chỉ chấp nhận forwarding metadata từ đúng trusted source/hops. Kiểm trực tiếp tới origin, proxy rewrite và host/canonical URL behavior trên runtime thật; không bật “proxy enabled” rồi giả định an toàn.

## 26. Go net/http: Host và giới hạn ingress

Trong Go HTTP server, `Request.Host` mang request authority theo semantics riêng; `Header.Get("Host")` không phải nguồn chính cần dùng mặc định khi routing ở server.

~~~go
package main

import (
    "encoding/json"
    "net/http"
    "time"
)

const expectedHost = "reports.example.test"

func handler(w http.ResponseWriter, r *http.Request) {
    if r.Host != expectedHost {
        http.Error(w, "Invalid host", http.StatusBadRequest)
        return
    }

    w.Header().Set("X-Content-Type-Options", "nosniff")
    w.Header().Set("Cache-Control", "no-store")

    if r.URL.Path == "/go" {
        routes := map[string]string{
            "home": "/", "reports": "/reports",
        }
        target, ok := routes[
            r.URL.Query().Get("destination")
        ]
        if !ok {
            http.Error(w, "Invalid destination",
                http.StatusBadRequest)
            return
        }
        http.Redirect(w, r, target, http.StatusSeeOther)
        return
    }

    w.Header().Set("Content-Type", "application/json")
    _ = json.NewEncoder(w).Encode(map[string]string{
        "status": "ok",
    })
}

func main() {
    srv := &http.Server{
        Addr: ":8080",
        Handler: http.HandlerFunc(handler),
        ReadHeaderTimeout: 5 * time.Second,
        MaxHeaderBytes: 1 << 20,
    }
    _ = srv.ListenAndServe()
}
~~~

### 26.1. Exact Host là policy một miền

So sánh exact trong ví dụ giả định một hostname không port. Production có thể cần canonicalization case, IDNA, ports, SNI/Host consistency và domain ownership; đừng dùng substring suffix match.

### 26.2. Parser limits không thay auth

`ReadHeaderTimeout`/`MaxHeaderBytes` giảm DoS, chưa có body cap, TLS, lifecycle, connection/write timeouts, tenant policy hoặc proxy trust. Dùng `http.SetCookie` thay ghép `Set-Cookie` raw. Đặt response headers trước khi ghi body/status.

## 27. Java Spring: fixed redirects và forwarding controls

Spring/Servlet container có cấu hình riêng cho forwarded fields, CORS, auth, routing và HTTP parser. Không sinh redirect từ raw `request.getHeader("Host")`.

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
public class RedirectController {
    @GetMapping("/go")
    public ResponseEntity<Void> go(
        @RequestParam String destination
    ) {
        URI target;
        if ("home".equals(destination)) {
            target = URI.create("/");
        } else if ("reports".equals(destination)) {
            target = URI.create("/reports");
        } else {
            return ResponseEntity.badRequest().build();
        }
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(target)
            .build();
    }
}
~~~

### 27.1. ForwardedHeaderFilter và trust policy

Spring có cơ chế xử lý hoặc loại bỏ forwarded headers; chọn strategy theo gateway topology và runtime version. Tránh container và filter cùng diễn giải metadata theo hai rules mâu thuẫn. Nếu không tin forwarding headers, chọn phương án loại bỏ chúng; nếu tin, chặn direct backend access và xác minh proxy identity.

### 27.2. Servlet container phải được kiểm riêng

Tomcat, Jetty hoặc Undertow có header size/count limits, duplicate handling và strictness riêng. Unit test Spring controller không chứng minh HTTP/1 framing đã được normalize an toàn.

## 28. Reverse proxy Nginx: minh họa single-host

Một ingress có thể **đặt lại metadata** thay vì forward giá trị client-supplied. Cấu hình minh họa chưa đầy đủ cho deployment:

~~~nginx
server {
    listen 443 ssl;
    server_name reports.example.test;

    location / {
        proxy_pass http://internal_reports;

        proxy_set_header Host reports.example.test;
        proxy_set_header X-Forwarded-Host reports.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

### 28.1. Nguồn IP khi đứng sau CDN

`$remote_addr` có thể là proxy/CDN hop thay vì client. Nếu cần client IP, cấu hình real-IP trust sources, strip/normalize `X-Forwarded-For` phù hợp; không dùng raw `$http_x_forwarded_for` làm authority.

### 28.2. Host cố định không phù hợp mọi kiến trúc

Multi-domain SaaS cần trusted domain registry, ownership và tenant authorization. Không chuyển sang raw `$http_x_forwarded_host` để hỗ trợ nhiều host.

### 28.3. Những phần bị lược bỏ

Cần TLS cert/key, default server cho unknown Host, body/header limits, connection timeouts, auth/ACL/mTLS, proxy error pages, rate limits, upstream health, WebSocket upgrades khi cần và logging/redaction. Không copy-paste như full production config.

## 29. Ingress identity: proxy, mTLS và custom internal headers

~~~mermaid
flowchart TD
    A["External client request"] --> B["Edge checks Host/framing"]
    B --> C["Strip/replace internal metadata"]
    C --> D["Authenticated service channel"]
    D --> E["Backend actor identity context"]
    E --> F["Resource/tenant authorization"]
    G["Client X-User-ID"] -. "Not authority" .-> C
~~~

### 29.1. Các nguyên tắc

1. Public edge kiểm host và HTTP parsing/framing.
2. Edge strip/rewrite internal identity/forwarding metadata.
3. Backend chỉ nhận trusted ingress qua ACL, mTLS hoặc auth.
4. Backend verify service/actor context và authorization.
5. Application không cấp quyền từ header name tự đặt.
6. Logs phân biệt client metadata và trusted context.
7. CORS/cache/tenant decisions thống nhất với ingress config.

### 29.2. SNI và Host khác nhau

TLS SNI chủ yếu hỗ trợ TLS routing; HTTP authority là metadata request. Chúng có thể khác trong những proxy topology, nên cần routing consistency policy; không dùng một trong hai làm user authentication.

### 29.3. CDN làm thay đổi ranh giới

CDN có thể đổi protocol version, Host/Forwarded và cache keys. Sau khi thêm CDN phải kiểm lại host/proxy trust, cache partition, secure scheme, origins và direct origin restrictions.

## 30. Unit tests không thay server/proxy integration tests

Một test chỉ tạo mock object:

~~~javascript
const fake = { headers: { host: "reports.example.test" } };
~~~

không mô phỏng raw duplicate headers, malformed HTTP/1 lines hay HTTP/2 pseudo-header handling.

| Tầng | Chứng minh |
| --- | --- |
| Pure helper unit | Enum, URL, filename, origin policy |
| Framework integration | Middleware, route, error/headers |
| HTTP server integration | Server parser, limits |
| Reverse-proxy integration | Forwarding, framing, Host authority |
| Browser integration | CORS, cookies, CSP, redirects |
| Resource tests | Bounded large headers/slow connections |

### 30.1. Cẩn trọng “test xanh giả”

Mock `req.ip` không chứng minh proxy chọn IP thật. Unit test `chooseRedirect` không chứng minh route thật dùng helper. Object map không kiểm được HTTP duplicate fields.

### 30.2. Test malformed protocol chỉ ở môi trường được phép

Những kiểm thử request smuggling/framing có thể ảnh hưởng connection state. Chỉ chạy isolated staging/CI với synthetic endpoints, bounded requests và downstream observer; không probe hệ thống production hoặc bên thứ ba.


## 31. Ma trận kiểm thử bảo mật header handling

Một ma trận regression phải gắn **input class**, **expected policy** và **side effects cần quan sát**, không chỉ HTTP status.

| Scenario | Expected | Negative assertions |
| --- | --- | --- |
| Request với Host hợp lệ | Route đúng tenant/domain | Không lộ data tenant khác |
| Unknown Host | Reject/route default an toàn | Không phát reset/redirect link dùng host lạ |
| Host có port ngoài policy | Reject/canonicalize theo contract | Không bypass domain allowlist |
| Forwarded Host do client giả | Bị strip hoặc bỏ qua | Không thay public origin |
| Forwarded Proto tự gắn HTTPS | Không được tin ngoài ingress | Không nâng trust/sai cookie |
| Forwarded For giả IP | Không dùng làm actor identity | Không bypass ACL/rate policy |
| Duplicate Authorization | Reject ambiguity theo protocol | Không chọn credential tùy ý |
| Cookie names trùng | Parser/auth policy rõ | Không nhầm session actor |
| Origin ngoài allowlist | Không cấp CORS read access | Không allow credentials tùy tiện |
| Origin sai scheme/port | Không match exact origin | Không cache response CORS sai |
| Invalid locale header | Default/reject theo contract | Không dynamic template/SQL |
| Invalid Content-Type | Controlled unsupported-media | Không chọn unsafe parser |
| Malformed/oversized headers | Ingress reject/limit | Không process/job |
| CRLF trong response field source | Reject/safe header API | Không thêm response field trái ý |
| External redirect URL | Reject nếu policy chỉ local | Không gửi token sang origin khác |
| Content-Disposition filename lạ | Safe filename serializer | Không lộ storage path |
| Dynamic CSP nguồn client | Fixed security policy | Không nới script origins |
| Cache private data | Private/no-store theo policy | Không cross-user cache |
| Conflicting framing indicators | Reject trước backend | Không request boundary mismatch |
| HTTP/2 downgrade | Canonical protocol translation | Không backend diễn giải khác |
| Proxy `Connection` manipulation | Hop-by-hop policy | Không mất header auth nội bộ |
| Error trước controller | Public-safe error | Không stack/token/proxy details |
| Request ID từ client rất dài | Replace/reject bounded | Không log/metric overload |
| Tenant header client-supplied | Not authority | Không cross-tenant write |
| Stored header value vào HTML | Output encoded | Không DOM execution |
| WebSocket Upgrade sai route | Reject | Không bypass auth/rate |
| Backend direct access | ACL/mTLS policy | Không trust forwarded metadata |
| CDN cache key thay đổi | Tenant-safe key | Không cache poisoning |

### 31.1. Đừng kỳ vọng mọi status code giống nhau

Một request malformed ở HTTP parser có thể bị đóng connection hoặc trả status ở edge, khác với validation error trong controller. Test phải theo **hợp đồng tầng xử lý**, không ép tất cả về JSON 422.

### 31.2. Assert trạng thái sau response

Với mutation có quyền, invalid header không được gây DB write, queue event, webhook, email hoặc file publish. Nhưng một lỗi sau commit có thể có unknown outcome; cần test idempotency và reconciliation riêng.

### 31.3. Header tests phải dùng dữ liệu giả

Không đưa tokens/session IDs thật vào CI. Dùng synthetic values như `TEST_TOKEN_DO_NOT_USE`, `tenant_test_a`, `tenant_test_b` và fake hostnames dưới `.test`.

## 32. Supertest: kiểm Express response/redirect contract

Giả định `app` từ mục 23 được export từ module, tests có thể kiểm route thông thường:

~~~javascript
import request from "supertest";
import { strict as assert } from "node:assert";
import { app } from "./app.js";

describe("header policy", () => {
  it("uses fixed redirect mapping", async () => {
    const response = await request(app)
      .get("/go")
      .query({ destination: "reports" });

    assert.equal(response.status, 303);
    assert.equal(response.headers.location, "/reports");
  });

  it("rejects unknown redirect destination", async () => {
    const response = await request(app)
      .get("/go")
      .query({ destination: "external" });

    assert.equal(response.status, 400);
    assert.equal(
      response.body.error.code,
      "INVALID_DESTINATION"
    );
    assert.equal(response.headers.location, undefined);
  });

  it("ignores spoofed request id on response", async () => {
    const response = await request(app)
      .get("/public-origin")
      .set("X-Request-ID", "ATTACKER_CONTROLLED");

    assert.notEqual(
      response.headers["x-request-id"],
      "ATTACKER_CONTROLLED"
    );
    assert.match(
      response.headers["x-request-id"],
      /^req_/
    );
  });

  it("does not use X-Forwarded-Host as origin", async () => {
    const response = await request(app)
      .get("/public-origin")
      .set("X-Forwarded-Host", "fake.example.test")
      .set("X-Forwarded-Proto", "http");

    assert.equal(response.status, 200);
    assert.equal(
      response.body.origin,
      "https://reports.example.test"
    );
  });
});
~~~

### 32.1. Chưa phải protocol-level test

`Supertest` gọi Express/HTTP server theo phương pháp test; nó hữu ích cho route/middleware behavior, nhưng **không thay** raw HTTP duplicate/framing tests qua proxy. Đoạn `app` ở mục 23 cần export tương ứng, và test runner/module syntax phải được cấu hình đúng phiên bản dự án.

### 32.2. Tránh gửi CRLF trực tiếp bằng HTTP client không hỗ trợ

Client runtime có thể từ chối raw CRLF trước khi request tới server. Khi muốn test response setter với invalid values, dùng **pure helper/service unit test** và separate protocol harness trong sandbox; một exception từ test client không phải bằng chứng backend đã reject.

### 32.3. Test thực tế cần kiểm Host policy riêng

Mẫu Express chỉ có fixed origin và `trust proxy=false`, **chưa có Host allowlist middleware**. Nếu deployment cần reject unknown Hosts, phải cấu hình ở ingress/application và bổ sung integration test; không claim bốn tests trên đã chứng minh điều đó.

## 33. FastAPI TestClient: Host và correlation ID

Sử dụng app ở mục 25, đặt `base_url` phù hợp hostname được cho phép:

~~~python
from fastapi.testclient import TestClient
from app import app

client = TestClient(
    app,
    base_url="https://reports.example.test",
)

def test_allowed_host_gets_normal_response():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_unknown_host_is_rejected():
    response = client.get(
        "/health",
        headers={"Host": "unknown.example.test"},
    )

    assert response.status_code == 400


def test_client_request_id_not_reflected():
    response = client.get(
        "/health",
        headers={"X-Request-ID": "FAKE_CLIENT_TRACE"},
    )

    assert response.status_code == 200
    assert response.headers["x-request-id"] != (
        "FAKE_CLIENT_TRACE"
    )
    assert response.headers["x-request-id"].startswith(
        "req_"
    )


def test_forwarded_host_does_not_change_public_host_policy():
    response = client.get(
        "/health",
        headers={
            "X-Forwarded-Host": "unknown.example.test",
            "X-Forwarded-Proto": "http",
        },
    )

    # Ví dụ app không dùng forwarded host để thay Host.
    assert response.status_code == 200
~~~

### 33.1. Một middleware có thể trả lỗi trước request-ID middleware

`TrustedHostMiddleware` có thể tạo response 400 mà không đi qua phần middleware gắn request ID theo thứ tự triển khai. Không thêm assertion `X-Request-ID` vào mọi 400 trừ khi ingress/error policy đã đảm bảo điều đó.

### 33.2. TestClient không mô phỏng mạng proxy

Các tests này chỉ kiểm ASGI/Starlette app behavior. Cần test network ingress riêng cho trusted client IP, H2-to-H1 conversion, direct-to-backend ACL và header normalization.

### 33.3. Kiểm media type/bounds

Nếu route thực sự nhận JSON/XML/multipart body, thêm test malformed parser input, oversized bodies và MIME mismatch để chứng minh parser selection/budgets; route `/health` không có trách nhiệm đó.

## 34. Go httptest: unknown Host không bypass bằng forwarded metadata

Giả định function `handler` từ mục 26 nằm trong cùng package:

~~~go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestKnownHost(t *testing.T) {
    req := httptest.NewRequest(
        http.MethodGet,
        "http://reports.example.test/",
        nil,
    )
    rec := httptest.NewRecorder()

    handler(rec, req)

    if rec.Code != http.StatusOK {
        t.Fatalf("status=%d", rec.Code)
    }
}

func TestUnknownHostRejected(t *testing.T) {
    req := httptest.NewRequest(
        http.MethodGet,
        "http://reports.example.test/",
        nil,
    )
    req.Host = "unknown.example.test"
    req.Header.Set(
        "X-Forwarded-Host",
        "reports.example.test",
    )

    rec := httptest.NewRecorder()
    handler(rec, req)

    if rec.Code != http.StatusBadRequest {
        t.Fatalf("status=%d", rec.Code)
    }
}

func TestOnlyKnownRedirect(t *testing.T) {
    req := httptest.NewRequest(
        http.MethodGet,
        "http://reports.example.test/go?destination=reports",
        nil,
    )
    rec := httptest.NewRecorder()

    handler(rec, req)

    if rec.Code != http.StatusSeeOther {
        t.Fatalf("status=%d", rec.Code)
    }
    if got := rec.Header().Get("Location"); got != "/reports" {
        t.Fatalf("location=%q", got)
    }
}
~~~

### 34.1. Đây là handler test, không phải raw parser test

`httptest.NewRequest` tạo một `Request` object đã được dựng, không kiểm được malformed header framing. Để kiểm server parser, chạy `httptest.NewServer` hoặc dedicated network harness; để kiểm proxy, chạy request qua proxy thử nghiệm thực sự.

### 34.2. Exact Host policy có thể không phù hợp đa-domain

Nếu deployment cho custom domains/ports, đừng nhân rộng bài test exact hostname thành allowlist sai. Từ domain registry cần sinh test data cho valid/invalid/ownership trường hợp thực.

## 35. Regression cho CRLF và header-to-sink

Nên tách hai lớp:

**Response serialization:** framework có từ chối raw newline/control chars trong header values không?

**Business header policy:** ứng dụng có từ chối hoặc xử lý đúng `Location`, `Content-Disposition`, `Set-Cookie`, `X-Request-ID`, cache/CORS/redirect URLs không?

### 35.1. Unit test cho field-specific validation

Ví dụ một helper chỉ cho code redirect thuộc enum:

~~~python
DESTINATIONS = {
    "home": "/",
    "reports": "/reports",
}

class InvalidDestination(ValueError):
    pass

def safe_redirect_destination(value):
    if type(value) is not str:
        raise InvalidDestination("INVALID_TYPE")
    if value not in DESTINATIONS:
        raise InvalidDestination("INVALID_DESTINATION")
    return DESTINATIONS[value]
~~~

Unit tests:

~~~python
import pytest

@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("home", "/"),
        ("reports", "/reports"),
    ],
)
def test_known_redirects(value, expected):
    assert safe_redirect_destination(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "http://unknown.example.test/",
        "//unknown.example.test/",
        "",
        "reports extra",
        "reports\nOTHER",
        ["reports"],
        None,
    ],
)
def test_bad_redirect_input_rejected(value):
    with pytest.raises(InvalidDestination):
        safe_redirect_destination(value)
~~~

### 35.2. Test này chứng minh gì?

Nó chứng minh một **fixed mapping helper** không cho arbitrary Location value. Nó chưa chứng minh framework handler thật sự gọi helper; integration tests cần assert `Location` response không bao giờ dùng raw user input.

### 35.3. Không dùng CRLF test để chứng minh chống open redirect toàn bộ

Một absolute URL không chứa newline vẫn có thể là redirect ra ngoài chính sách. Một filename chứa safe ASCII vẫn có thể lộ filesystem path. Mỗi field cần **semantic tests** của nó.

### 35.4. Header-derived data đi đến HTML/SQL/log cần tests riêng

Một `User-Agent` hoặc `Referer` là text data; nếu được ghi SQL thì bind value, nếu hiện trong admin dashboard thì dùng text binding/contextual encoding, nếu ghi log thì structured serializer/redaction. Header parsing thành công không biến nó thành trusted HTML/SQL syntax.

## 36. Proxy/gateway integration: assertions quan sát được

Thực hiện trong **test environment được ủy quyền**, với gateway và backend có log/mock observer để ghi nhận request sau normalization.

### 36.1. Các bước

1. Khởi tạo ingress chain như production với domain/tenant test.
2. Gửi request chuẩn để xác minh đường đi bình thường.
3. Gửi các forwarded headers do client tự khai báo với **giá trị giả**.
4. Ghi backend-observed Host, scheme, client IP metadata và actor context.
5. So sánh với policy: chỉ trust đúng hop, không dùng raw client fields.
6. Thử các nhóm duplicate/malformed framing bằng công cụ test protocol được kiểm soát.
7. Xác minh ambiguous requests bị reject ở ingress và **không có backend side effects**.
8. Kiểm error response, CDN cache, CORS và trace IDs đúng contract.
9. Kiểm direct origin access bị chặn hoặc không tin forwarded metadata.

### 36.2. Quan sát tốt nhất

- Backend saw exactly one intended request hoặc zero khi ingress reject.
- No unauthorized identity/tenant change.
- No unexpected route/host/scheme shift.
- No duplicated jobs, writes hoặc stream events.
- No raw secret/header leak qua public body/logging.
- No cache cross-tenant contamination.

### 36.3. Tránh kết luận từ một status code

Một 400 từ edge không đảm bảo backend chưa nhận bytes bất thường. Ngược lại, một 200 từ endpoint kiểm thử không chứng minh mọi hop nhất quán nếu test không kiểm actual forwarding metadata.

### 36.4. Không tự tạo request-smuggling proof trên production

Những request có thể gây parser disagreement, giữ kết nối bất thường hoặc tác động request khác. Dùng staging cô lập, synthetic traffic, bounded tests, owner authorization và cleanup.

## 37. Property-based và fuzz testing cho header policy

Header values có thể có nhiều kiểu/độ dài/ký tự; property-based tests giúp bắt edge cases.

### 37.1. Properties của header validator

- Mọi value hợp lệ theo field-specific grammar được chấp nhận và có normalized output ổn định.
- Mọi value ngoài allowlist bị từ chối có kiểm soát.
- Không accept CR/LF/control characters cho field vốn chỉ nhận token/enum.
- Không có normalized output chứa newline nếu dùng làm header value.
- Normalization idempotence khi contract yêu cầu.
- Invalid request không gọi privileged handler.
- Tên/giá trị header bị giới hạn length/cost.
- Không có cách viết case khác làm đổi authentication semantics.

### 37.2. Inputs sinh ngẫu nhiên

- ASCII letters/digits/separators trong token grammar.
- Unicode, combining marks, bidirectional controls.
- Empty, very long, repeated delimiters.
- Different header name cases.
- Quoted values và semicolons/commas tùy field.
- Object/array/null nếu validator nhận runtime values, không chỉ bytes.
- Malformed URLs, ports, numeric fields.
- Duplicate raw fields — chỉ ở **protocol-level harness**, không object map.

### 37.3. Giới hạn resource khi fuzzing

Không gửi gigabytes headers hoặc một request vô hạn tới CI/production. Đặt input-size caps, timeouts, memory/connection quotas, process isolation và synthetic data. Khi generator tìm counterexample, giữ thành deterministic regression fixture.

### 37.4. Snapshot testing không đủ

Một snapshot raw response headers có thể thay đổi do framework update; nhưng nếu tự update snapshot mà không review, có thể hợp thức hóa mất CSP/cache/cookie attributes hoặc nới CORS. Kết hợp **schema/policy assertions** với snapshot, và review thay đổi có chủ đích.


## 38. Case study: Host poisoning và cache confusion trong SaaS nhiều tenant

Giả sử một nền tảng quản lý tài sản cho nhiều tenant triển khai:

~~~text
Browser/mobile
  -> CDN
  -> API gateway
  -> Web app
  -> Authentication/email workers
  -> Database + object storage
~~~

Tenant có thể dùng custom domain sau khi đã **xác minh quyền sở hữu**. App tạo email reset password, xem hóa đơn và tải báo cáo. Các headers như `Host`, `X-Forwarded-Host`, `Origin`, `X-Tenant-ID` và `X-Request-ID` xuất hiện xuyên hệ thống, nhưng **không field nào tự chứng minh actor hoặc tenant**.

### 38.1. Code ban đầu có rủi ro

~~~javascript
// ANTI-PATTERN: ví dụ minh họa nhiều lỗi cùng lúc.
async function sendResetEmail(req, res) {
  const host =
    req.headers["x-forwarded-host"] ||
    req.headers.host;

  const resetUrl =
    "https://" + host + "/reset?token=" + token;

  await email.send({
    to: req.body.email,
    link: resetUrl,
  });

  res.setHeader(
    "X-Request-ID",
    req.headers["x-request-id"]
  );
  res.json({ ok: true });
}
~~~

Các rủi ro:

1. `X-Forwarded-Host` có thể do client tự gửi nếu gateway không strip/rewrite.
2. Password-reset link dùng hostname chưa được xác minh.
3. Reset token có thể bị lộ khi absolute URL trỏ đến origin ngoài ý định.
4. Raw request ID được copy vào response header và có thể gây log/tracing spoofing.
5. Email address, tenant và account ownership chưa được validate/authorize.
6. Rate limiting có thể phụ thuộc client IP metadata bị giả.
7. App có thể tạo email job trước khi phát hiện invalid host.
8. Cache có thể chia sẻ response chứa dữ liệu private giữa actors/tenants.
9. Errors có thể echo raw host, token, cookie hoặc internal stack.
10. Custom domain routing có thể mâu thuẫn với authentication scope.

### 38.2. Thiết kế lại trust boundaries

~~~mermaid
flowchart TD
    A["Untrusted request"] --> B["CDN: TLS/authority/framing"]
    B --> C["Gateway: normalize forwarding metadata"]
    C --> D["Verified domain registry"]
    D --> E["Tenant + actor authorization"]
    E --> F["Account/rate/abuse policy"]
    F --> G["Canonical reset origin"]
    G --> H["Idempotent email outbox"]
    H --> I["Email worker"]
    J["Client Host/X-Forwarded-Host"] -. "No authority" .-> C
    K["Raw X-Request-ID"] -. "Server-generated correlation" .-> F
    D -->|Unknown host| L["Safe rejection + no job"]
~~~

Thay vì ghép `Host` vào reset URL, server chọn **first-party origin cố định** hoặc origin của domain đã được xác minh và gắn đúng tenant. Reset token phải được tạo và quản lý theo auth policy (one-time, expiry, rate limit và không log raw token). Worker chỉ gửi đến recipient/account đã được xác minh.

### 38.3. Các chính sách tách biệt

- **Host:** chỉ host/domain thuộc registry được quản trị.
- **Forwarded metadata:** gateway strip/rewrite; backend chỉ tin trusted hop.
- **Actor/tenant:** auth context, không lấy `X-Tenant-ID` raw.
- **CORS:** exact origin allowlist, không vô điều kiện phản chiếu Origin.
- **Cache:** partition theo tenant/actor và response class; không cache private data sai.
- **Error:** code/message cố định, không echo raw headers/tokens.
- **Tracing:** ID do server/trusted proxy cấp, length/charset bounds.
- **Email:** không phát job khi invalid host/actor, có idempotency.
- **Routing:** public domain registry phải nhất quán ở CDN/gateway/backend.

### 38.4. Regression matrix

| Kịch bản | Expected |
| --- | --- |
| First-party host hợp lệ | Canonical first-party URL |
| Unknown Host | Reject, zero email jobs |
| Custom domain verified cho tenant A | Dùng tenant A origin theo policy |
| Tenant B Host với actor A | Không cấp quyền tenant B |
| Client spoof forwarded host/proto | Gateway bỏ/ghi đè, link không đổi |
| Client spoof forwarded client IP | Không bypass abuse policy |
| Host case/port khác nhau | Canonicalize/reject nhất quán |
| Origin ngoài allowlist | Không cấp CORS read access |
| Auth header và cookie mâu thuẫn | Reject/chọn theo precedence contract |
| Raw tenant header | Không trở thành actor authority |
| Long/invalid request ID | Tạo/trusted ID mới, bounded |
| Malformed framing | Edge reject, zero backend jobs |
| 502 gateway error | Public-safe error page/headers |
| Email worker retry | Không gửi trùng ngoài idempotency policy |
| CDN cache across tenants | Không cross-tenant response reuse |
| Direct backend access | Bị chặn hoặc không tin forwarded |
| Framework/proxy upgrade | Regression suite chạy lại |

### 38.5. Đừng chỉ kiểm email body

Một link đúng hostname nhưng rate limiter vẫn đọc spoofed IP hoặc CDN vẫn cache nhầm response là **chưa đạt**. Test nên bao phủ actor/tenant, forwarded metadata, output URL, cache policy, DB/outbox state, logs và response headers.

## 39. Field-specific policy thay vì “sanitize mọi header”

Một helper chung xóa vài ký tự thường không đủ. Nên định nghĩa **typed policy** cho mỗi việc sử dụng header:

| Mục đích | Nguồn | Bảo vệ |
| --- | --- | --- |
| Ngôn ngữ UI | `Accept-Language` | Parser + supported locale mapping |
| Post-login redirect | Route/query/referer | Fixed destinations hoặc verified URL policy |
| Download filename | Record metadata | Content-Disposition builder, safe name |
| Correlation | `X-Request-ID` | Trusted provenance, bounds |
| Client IP | `Forwarded`/`X-Forwarded-For` | Trusted chain |
| Public links | Host/forwarded host | Canonical origin/domain registry |
| Tenant scope | Custom header | Trusted actor context + authorization |
| CORS | `Origin` | Parsed exact origin allowlist |
| Cache | Actor/data classification | Server-owned Cache-Control/Vary |
| Authentication | `Authorization`/`Cookie` | Auth middleware, conflict policy |
| Browser security | CSP/HSTS/cookie attributes | Deployment-owned settings |
| Body parsing | `Content-Type`/encoding | Allowlisted parsers + limits |
| Export format | Custom format header | Enum → fixed renderer/argv |
| Query/filter | Custom query header | Typed DSL, parameterization |
| Error metadata | Exceptions/upstream headers | Fixed public code + redacted logs |

### 39.1. Ví dụ: locale enum không trở thành template path

~~~python
SUPPORTED_LOCALES = {
    "vi": "vi",
    "vi-VN": "vi",
    "en": "en",
    "en-US": "en",
}

def canonical_locale(value):
    # Đây là helper cho một locale code đơn lẻ,
    # KHÔNG phải parser của nguyên Accept-Language field.
    if type(value) is not str:
        raise ValueError("INVALID_LOCALE")
    return SUPPORTED_LOCALES.get(value, "vi")
~~~

`Accept-Language` thật có danh sách/quality factors; parse bằng parser đúng field rồi map sang supported locales. Không dùng raw locale string tạo đường dẫn `templates/{lang}/...` hay dynamic class loader.

### 39.2. Ví dụ: filename khác file path

Một `Content-Disposition` filename nên là **display metadata**; đường dẫn file để đọc phải được xác định bằng authorized server-managed asset ID. Dùng framework API để serialize `filename`/`filename*` đúng grammar và encoding, không tự nối raw filename, URL-encode đại trà hoặc đọc file theo tên từ client.

### 39.3. CORS, cache và middleware ordering liên quan nhau

Nếu server cấp `Access-Control-Allow-Origin` theo allowed Origin, cân nhắc `Vary: Origin`/cache key tương ứng; nếu data private, thêm cache partition/no-store phù hợp. Nếu CORS middleware chỉ chạy sau controller, error responses có thể thiếu headers, gây client failures. Test **chain thực**, kể cả 4xx/5xx và preflight.

### 39.4. Khi có middleware mới

Thêm tracing, i18n, compression, proxy forwarding hoặc auth middleware có thể đổi cách diễn giải header và thứ tự parse/auth. Hãy tạo tests cho **quyết định cuối cùng của từng lớp** và cập nhật trust policy khi topology thay đổi.

## 40. Những ngộ nhận thường gặp

**“Header chỉ là metadata nên đáng tin.”** Sai. Client có thể gửi phần lớn request headers.

**“Tên header khác chữ hoa/thường là field khác.”** Sai. HTTP field names có case-insensitive semantics.

**“Mọi duplicate header đều được nối bằng dấu phẩy.”** Sai. Tuỳ field/protocol/parser; `Set-Cookie` response có semantics đặc biệt.

**“Host trỏ đúng IP backend nên là domain hợp lệ.”** Sai. Client có thể chọn hostname gửi tới IP đó.

**“X-Forwarded-For chắc chắn do proxy tạo.”** Không nếu ingress không strip/rewrite.

**“Lấy IP đầu tiên trong X-Forwarded-For luôn đúng.”** Không. Phụ thuộc trusted proxy chain.

**“Bật trust-proxy=true luôn an toàn hơn.”** Không. Nếu nguồn không đáng tin, dễ spoofing.

**“X-Request-ID từ client là actor identity.”** Không. Chỉ là tracing hint nếu chưa được xác minh.

**“HTTPS nghĩa không có Host header poisoning.”** Sai. TLS và HTTP authority là những lớp khác nhau.

**“HTTP/2 không có request smuggling.”** Không thể kết luận nếu gateway translate xuống HTTP/1.1 và parsers khác nhau.

**“Chỉ cần tăng MaxHeaderBytes để chữa smuggling.”** Sai. Limits không sửa parser disagreement.

**“Một 400 từ edge chứng minh backend chưa nhận gì.”** Không. Cần downstream observation.

**“Xóa CRLF ngăn toàn bộ header injection.”** Không. Open redirect, CORS, cache và identity confusion còn tồn tại.

**“setHeader không lỗi nghĩa Location an toàn.”** Không. URL có thể hợp syntax nhưng ngoài allowlist.

**“Origin hợp lệ thì nên echo ACAO.”** Không. Cần exact origin policy.

**“CORS thay thế authentication.”** Không. CORS là browser read policy.

**“Vary: Origin đủ để chống cross-tenant data leak.”** Không. Cần cache key, actor auth, data classification.

**“Có CSP thì không cần output encoding.”** Không. CSP là defense in depth, không sửa SQL/HTML injection gốc.

**“HSTS có thể phụ thuộc X-Forwarded-Proto chưa kiểm.”** Không. Scheme phải đến từ trusted deployment/ingress.

**“Set-Cookie chỉ cần random value.”** Không. Attributes, scope, TTL và security semantics vẫn quan trọng.

**“Client X-Tenant-ID cấp quyền tenant.”** Không. Identity đến từ trusted auth context.

**“Proxy cứ copy mọi header là đơn giản nhất.”** Nguy hiểm với hop-by-hop và internal identity headers.

**“Header đã parse thì safe để nối SQL/HTML/log.”** Sai. Vẫn cần binding/encoding/structured serialization.

**“Content-Type JSON nghĩa body hợp schema.”** Không. Cần parse + validate.

**“Body limit tự ngăn decompression bomb.”** Không nếu đặt sai giai đoạn hoặc không bound decompressed size/ratio.

**“Một TestClient test đủ xác minh Nginx/CDN.”** Không. Cần proxy integration.

**“Response 422 nghĩa không có DB side effects.”** Không. Có thể ghi dữ liệu trước validation.

**“Thêm CDN không thay threat model.”** Sai. Caching, Host, protocol translation và forwarding đều có thể đổi.

**“Mọi lỗi có một JSON envelope dù edge tạo 400.”** Không mặc định; error response contract phụ thuộc tầng tạo lỗi.


## 41. Checklist code review — Web server header handling

Checklist dưới đây giúp reviewer xác minh **lưu lượng, quyền và data flow** thay vì chỉ tìm CRLF trong một vài request.

### 41.1. HTTP parser, protocol và reverse proxy

1. Có inventory rõ **client → CDN → gateway → web server → app** không?
2. Có biết phiên bản/runtime của từng HTTP parser trong chain không?
3. Có HTTP/2/3 → HTTP/1.1 translation ở đâu không?
4. Có giới hạn header count/bytes/request-line length không?
5. Có header-read timeout, connection/request quotas không?
6. Có chính sách reject malformed request headers ở ingress không?
7. Có test duplicate `Host`, `Authorization` và conflicting length indicators?
8. Có thống nhất `Content-Length`/`Transfer-Encoding` framing theo chuẩn?
9. Có reject hoặc normalize framing ambiguities **trước backend**?
10. Có kiểm hop-by-hop fields và `Connection` handling khi proxy forward?
11. Có WebSocket/Upgrade route policy và authN/authZ riêng?
12. Có kiểm HTTP/2 pseudo-header rules qua proxy?
13. Có test connection reuse/pipelining trên server được phép không?
14. Có chặn direct-to-origin khi app chỉ dành cho trusted gateway?
15. Có quan sát backend thực sự thấy gì sau proxy normalization?
16. Có cơ chế cập nhật/sửa HTTP stack khi có security advisories?
17. Có test error pages của CDN/gateway, không chỉ controller?
18. Có phân biệt controls ở gateway với controls ở application?

### 41.2. Trust, routing và danh tính

19. `Host`/authority có được allowlist hoặc map qua verified domain registry?
20. Có kiểm host cases, ports, IDNA và unknown domains theo deployment?
21. Có kiểm Host/SNI/forwarded-host consistency nếu route cần?
22. Các links có tính bảo mật dùng canonical trusted origin?
23. Không sinh password reset/OAuth callback từ raw Host/`X-Forwarded-Host`?
24. Có định nghĩa nguồn và thứ tự trusted proxy hops?
25. Gateway có strip/rewrite client-supplied internal/forwarding headers?
26. Có tránh `trust proxy=true` thiếu topology-aware controls?
27. Có xử lý `Forwarded` theo grammar thay split tùy tiện?
28. Có chọn client IP bằng policy phù hợp proxy chain?
29. Có không dùng IP một mình làm user authorization?
30. `X-User-ID`/`X-Tenant-ID` có bị coi là untrusted nếu từ client?
31. Backend có service authentication/mTLS/network ACL thích hợp?
32. Actor/tenant/resource authorization có độc lập với hostname?
33. Có test bypass Host/forwarded-header theo multi-tenant boundary?
34. Auth headers/cookies duplicate hoặc mâu thuẫn có policy rõ?
35. Có chống trust “username”/role từ arbitrary header?
36. Có logs/audit phân biệt client metadata và trusted context?

### 41.3. Header values, output sinks và security policy

37. Code có dùng framework response header APIs, không tự ghép raw lines?
38. Header names có cố định hoặc được allowlist theo field contract?
39. Có kiểm CRLF/control chars/length trong custom response values?
40. Redirect target có fixed mapping hoặc allowlisted parsed origin/path?
41. `Content-Disposition` dùng safe filename builder, không raw storage path?
42. `Set-Cookie` dùng cookie API và Secure/HttpOnly/SameSite phù hợp?
43. Session/token có không bị echo ra response/log/cache?
44. `Content-Type` được parse theo media grammar, không substring check?
45. Body parser có loại MIME, encoding và resource budgets thích hợp?
46. Có giới hạn decompressed size/ratio/time nếu dùng compression?
47. `Accept-Language` chỉ map sang supported locales, không dynamic template path?
48. `Origin` được so với origin allowlist có scheme/host/port?
49. Credentialed CORS có không dùng wildcard allow-origin?
50. `Vary`/cache key có đúng khi response thay đổi theo Origin/locale?
51. Cache-Control có do server chọn theo data sensitivity/auth context?
52. CDN có partition cache đúng actor/tenant/domain?
53. CSP do server điều khiển, nonce có provenance/entropy phù hợp?
54. HSTS/HTTPS/cookie security không dựa vào client-spoofed proto?
55. Security headers có mặt trên error/redirect/static paths cần thiết?
56. Header text đi vào SQL/NoSQL có parameter/typed binding?
57. Header text đi vào shell/template/HTML/JS/CSV/log có context protection?
58. Có giới hạn custom upstream metadata và cấm arbitrary internal header overrides?
59. Có chuẩn hóa error metadata thay raw exception/header dump?
60. Correlation IDs/tracing baggage có provenance, size/redaction policies?

### 41.4. Testing, deployment và vận hành

61. Có unit tests cho enum, redirect, locale, filename và origin helpers?
62. Có tests cho uppercase/lowercase field names theo HTTP semantics?
63. Có tests với raw duplicate headers ở HTTP/server layer?
64. Có tests với Host spoof, forwarded host/proto/client IP?
65. Có proxy integration tests trên topology/version thật?
66. Có backend observer xác nhận **không xử lý request ambiguous**?
67. Có CORS/cookie/CSP/cache browser/integration tests?
68. Có test invalid header không gây DB/queue/email/file side effects?
69. Có test public errors không lộ tokens, raw headers, stack hoặc path?
70. Có test rate/abuse policy không bị giả client IP bypass?
71. Có fake tenants kiểm cross-tenant data/cache partition?
72. Có resource/timeout tests bounded và không fuzz production?
73. Có review Snapshot diff thay vì auto-update expected?
74. Có dùng synthetic fixtures, không real tokens/PII trong CI?
75. Có kiểm middleware ordering và response headers trên 4xx/5xx?
76. Có security regression sau thay CDN/proxy/HTTP server/framework?
77. Có owner và documented policy cho từng trusted header?
78. Có tái kiểm domain ownership/custom domain onboarding nếu thay routing?
79. Có monitoring thông báo các rejected malformed/proxy-mismatch events mà không log raw secrets?
80. Có review và fix root cause ở parser/proxy thay vì chỉ mask response?

**Tiêu chí kết luận:** một câu “đã có WAF”, “framework tự chặn CRLF” hoặc “dùng HTTPS” **không phải bằng chứng đủ**. Với mỗi ranh giới quan trọng, cần chỉ ra source, parser, trusted metadata policy, sink, test và runtime đã xác minh.

## 42. Bài tập thực hành

### Bài 1 — Vẽ trust boundary

Hệ thống có browser → CDN → Nginx → Express → worker.

**Yêu cầu:** ghi các headers xuất hiện ở mỗi hop, tầng nào có quyền cấp trusted client IP/scheme/host, và cơ chế không cho client giả `X-User-ID`.

### Bài 2 — Host header poisoning

Một API tạo email reset password bằng `req.headers.host`.

**Yêu cầu:** thay bằng canonical first-party origin/verified custom domain registry và test unknown Host không làm gửi email.

### Bài 3 — Trust proxy

Express bật `app.set("trust proxy", true)` nhưng backend vẫn có thể nhận direct request.

**Yêu cầu:** nêu rủi ro, cách chọn trusted hops, ACL/mTLS và integration tests chứng minh forwarding metadata không bị spoof.

### Bài 4 — `X-Forwarded-For` chain

Client gửi một chuỗi `X-Forwarded-For` trước khi request vào CDN và gateway.

**Yêu cầu:** mô tả vì sao không luôn lấy phần tử đầu tiên và xây policy từ topology, không dùng một IP cố định làm quyền truy cập.

### Bài 5 — CRLF response splitting

Một ứng dụng tự ghép `Location` vào raw HTTP text.

**Yêu cầu:** chuyển sang framework response API, allowlisted destinations, test control chars và open redirect riêng.

### Bài 6 — Duplicate Authorization

Gateway và backend xử lý các duplicate `Authorization` fields khác nhau.

**Yêu cầu:** xác định ambiguity, chọn reject policy, viết raw HTTP/ingress test và phân biệt với controller unit test.

### Bài 7 — `Content-Length`/`Transfer-Encoding` conflict

Một HTTP/1.1 proxy/back-end có khả năng diễn giải message framing khác nhau.

**Yêu cầu:** mô tả invariant “reject ambiguity hoặc parse thống nhất”, thiết kế lab test có observer, không gửi malformed probes tới production.

### Bài 8 — HTTP/2 → HTTP/1.1

Ứng dụng chạy sau một CDN chuyển HTTP/2 thành HTTP/1.1.

**Yêu cầu:** xác định những semantics cần thống nhất khi translation: pseudo-headers, authority, connection-specific fields và framing.

### Bài 9 — Header size budgets

Một service có thể nhận rất nhiều custom headers và `X-Request-ID` dài hàng nghìn ký tự.

**Yêu cầu:** thiết kế count/byte/time limits ở ingress và field-specific bounds ở application, test không gây log/metric overload.

### Bài 10 — Correlation ID

Client gửi `X-Request-ID` giả, lẫn control characters.

**Yêu cầu:** tạo opaque server ID hoặc chỉ tin upstream đã xác minh, test body/headers/logs không reflect raw value.

### Bài 11 — CORS reflection

Ứng dụng trả `Access-Control-Allow-Origin` bằng raw `Origin`, đồng thời bật credentials.

**Yêu cầu:** thiết kế exact origin allowlist, `Vary` policy và tests unknown origin/port/scheme/`null`.

### Bài 12 — Cache nhiều tenant

CDN cache `GET /reports` nhưng backend chọn tenant theo `Host` và actor.

**Yêu cầu:** thiết kế cache key/Cache-Control/tenant partitioning, test hai tenants không nhận chéo data.

### Bài 13 — Cookie attributes

Một endpoint tự ghép `Set-Cookie` từ request data và thiếu `HttpOnly`.

**Yêu cầu:** chuyển sang framework builder, chọn attributes và viết integration tests cho response thành công/lỗi.

### Bài 14 — Content-Disposition

Người dùng đặt tên báo cáo có dấu nháy, Unicode và tên đường dẫn.

**Yêu cầu:** phân biệt file storage path và display filename, dùng header serializer đúng encoding, test không CRLF/path leak.

### Bài 15 — Content-Type parser selection

Code dùng `contentType.includes("json")` rồi xử lý body bằng parser không giới hạn.

**Yêu cầu:** dùng media type parser, strict DTO và body/decompression bounds, test malformed Content-Type/body.

### Bài 16 — Security headers trên lỗi

Framework trả JSON error có CSP và no-store; Nginx trả HTML 502 không có các headers tương ứng.

**Yêu cầu:** thiết kế proxy error policy, kiểm content-type, cache, no stack/internal hostname và request tracing.

### Bài 17 — Go Host validation

Dựa vào `net/http`, viết `httptest` chứng minh Host lạ bị reject dù `X-Forwarded-Host` có giá trị được cho phép.

**Yêu cầu:** nêu giới hạn của test handler-level khi muốn chứng minh raw parser behavior.

### Bài 18 — Spring ForwardedHeaderFilter

Ứng dụng vừa dùng container forwarded settings vừa cài filter, có thể nhận direct traffic.

**Yêu cầu:** lập strategy theo trusted proxy, xác định mode remove-only/processing thích hợp và test host/proto/client IP.

### Bài 19 — Stored header value vào log/HTML

`User-Agent` hoặc `Referer` được lưu vào DB rồi hiển thị ở admin dashboard.

**Yêu cầu:** test SQL value binding, structured logging, length/redaction và DOM text encoding; không chỉ dựa HTTP parser.

### Bài 20 — Full multi-tenant regression

Một SaaS dùng custom domains, CDN, cookie sessions, reset-email worker và API report download.

**Yêu cầu:** xây bảng test cho Host/X-Forwarded-*/Origin/Cookie/Authorization/cache/CSP/error/framing, chỉ rõ unit vs framework/proxy/browser tests và assertions không cross-tenant side effects.

## 43. Tổng kết

**Web server header handling** là vấn đề về **HTTP parsing, trust boundaries và cách header data được diễn giải ở từng tầng**, không chỉ là việc loại `\r`/`\n`. Request headers thường do client điều khiển; forwarding metadata chỉ đáng tin sau khi đi qua **proxy được xác minh**; `Host` không tự là canonical public origin; và duplicate/framing behavior cần thống nhất giữa CDN, gateway, web server và framework.

Các lớp bảo vệ phải theo đúng chức năng: HTTP stack/proxy xử lý **protocol validity, framing, hop-by-hop fields, limits và translation**; framework xử lý **media type, body parsing, Host policy, CORS và header APIs**; application dùng **typed values, server-owned URL/cache/security policies, actor/tenant authorization và contextual escaping**; transport/deployment áp **TLS, network ACL/mTLS, trusted proxy chain và egress controls**.

Một bộ kiểm thử đáng tin cần cả **unit validation**, **framework integration**, **raw HTTP server tests**, **reverse-proxy staging tests** và **browser/cache behavior tests**. Không thể chứng minh chống request smuggling bằng một mock header object; không thể chứng minh chống Host poisoning chỉ bằng một 400; không thể kết luận không rò dữ liệu nếu không kiểm downstream side effects và cache partitioning. Những tình huống malformed protocol phải được kiểm trong môi trường được ủy quyền, cô lập và có giới hạn tài nguyên.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, nguyên tắc xuyên suốt là: **header từ nguồn chưa tin cậy vẫn là dữ liệu. Không cho nó tự biến thành authority, cú pháp HTTP, URL/redirect, cache policy, SQL/OS/template/HTML syntax hoặc quyền thực thi ở các ranh giới phía sau**.
