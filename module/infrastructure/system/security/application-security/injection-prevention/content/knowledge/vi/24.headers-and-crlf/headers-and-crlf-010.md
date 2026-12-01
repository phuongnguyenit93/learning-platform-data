# Proxy normalization: Đồng nhất cách hiểu HTTP header để phòng CRLF injection và sai lệch bảo mật

## 1. Tổng quan

**Proxy normalization** là việc **định nghĩa, kiểm soát và kiểm chứng cách các proxy trung gian diễn giải, chuẩn hóa hoặc chuyển tiếp HTTP request/response** trước khi dữ liệu đến ứng dụng hoặc client. Trong hệ thống hiện đại, một request có thể đi qua **CDN, WAF, API gateway, load balancer, reverse proxy, service mesh và application server**. Mỗi thành phần có một HTTP parser, chính sách header, cách xử lý encoding và quy tắc route riêng.

Các thành phần có thể đều “tuân thủ HTTP” ở một mức độ nhất định nhưng vẫn **hiểu khác nhau đối với đầu vào mơ hồ hoặc không hợp lệ**. Nếu WAF thấy một request khác với request mà backend sử dụng để xác thực, hoặc proxy và application server phân định ranh giới request khác nhau, kẻ tấn công có thể tìm cách làm **bypass policy, trộn nội dung request, gây cache poisoning hoặc điều khiển header không mong muốn**.

Trong chương **Header và CRLF**, proxy normalization còn liên quan trực tiếp đến **CRLF injection**: ký tự carriage return `\r` (CR, U+000D) và line feed `\n` (LF, U+000A) có vai trò phân tách dòng trong cú pháp HTTP/1.x. Một giá trị chưa tin cậy không được phép tự trở thành **dòng header mới** hoặc thay đổi ranh giới phần header/body.

Bài thuộc module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; phạm vi gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng phòng vệ qua tham số hóa, output encoding, kiểm thử và cấu hình theo ngữ cảnh. Ở đây, đối tượng interpreter là **HTTP parser và chuỗi proxy/backend**, không phải SQL interpreter.

**Thông điệp trọng tâm:** Không phải “chuẩn hóa mọi thứ càng nhiều càng tốt”, mà là **chỉ chấp nhận thông điệp HTTP có nghĩa rõ ràng, tạo một biểu diễn nhất quán ở biên tin cậy, không tin header do client tự nhận là của proxy, và từ chối input mơ hồ trước khi chuyển tiếp**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao các tầng proxy, WAF, router và backend có thể hiểu khác nhau về một request.
2. Phân biệt **parsing, validation, canonicalization, normalization và forwarding**.
3. Nhận diện các rủi ro liên quan đến CRLF, duplicate headers, whitespace, obsolete line folding, `Host` và framing.
4. Hiểu khái niệm **HTTP request smuggling/desynchronization** mà không cần thực hiện khai thác.
5. Xây chính sách cho `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host` dựa trên ranh giới proxy đáng tin.
6. Phân tích chênh lệch HTTP/1.1 với HTTP/2/HTTP/3, đặc biệt khi có protocol downgrade.
7. Định nghĩa invariant giữa **edge → backend** cho route, authentication, cache key, URL và header.
8. Thiết kế kiểm thử khác biệt parser, các luồng lỗi và quan sát production an toàn.

## 2. Proxy normalization gồm những gì?

Một HTTP reverse proxy thường thực hiện nhiều hoạt động khác nhau; không nên gọi tất cả là “sanitize” rồi coi như đã an toàn.

| Hoạt động | Ý nghĩa | Ví dụ | Rủi ro nếu hiểu sai |
| --- | --- | --- | --- |
| **Parsing** | Biến bytes/frames thành message, header fields và body. | Đọc `Host`, `Content-Length`. | Hai parser phân định message khác nhau. |
| **Validation** | Kiểm tra syntax, field constraints và quy tắc giao thức. | Từ chối field name sai syntax. | Input mơ hồ vượt qua một tầng nhưng bị hiểu lại ở tầng khác. |
| **Normalization** | Đưa cách biểu diễn tương đương về một dạng thống nhất **khi được phép**. | Lowercase tên header cho lookup; chuẩn hóa URL theo hợp đồng. | Tự sửa request lỗi có thể thay ý nghĩa hoặc tạo canonicalization mismatch. |
| **Canonicalization** | Tạo biểu diễn chuẩn phục vụ so sánh/ký/tính cache key. | Canonical request để kiểm chữ ký. | Signer và verifier canonicalize khác nhau. |
| **Forwarding** | Tạo request mới tới backend, kiểm soát headers. | Ghi đè `X-Forwarded-Proto` do edge biết. | Header client giả mạo được chuyển tiếp như metadata đáng tin. |
| **Authorization** | Quyết định actor có quyền với path/resource/action không. | Kiểm tra tenant và scope. | Header đã normalize không tự cấp quyền. |
| **Output encoding** | Giữ dữ liệu không phá cú pháp response header/body. | API đặt `Location` thay raw HTTP string. | CR/LF từ dữ liệu bị xem như header mới. |

### 2.1. Normalization đúng không phải "thấy gì cũng sửa"

Hai dạng header có thể khác chữ hoa/thường nhưng cùng tên về mặt HTTP:

~~~http
X-Request-ID: abc123
x-request-id: abc123
~~~

HTTP field names **case-insensitive**. Tuy nhiên, một request chứa **hai trường `X-Request-ID` cùng lúc** lại có vấn đề khác với một trường duy nhất: ứng dụng cần quyết định **có cho phép lặp hay không**.

Một proxy không nên tùy tiện chọn bản đầu/bản cuối hoặc nối các giá trị nếu hợp đồng của trường không cho phép. **Giữ tính không mơ hồ quan trọng hơn sửa mọi request thành dạng có vẻ đúng.**

### 2.2. Normalization không được đổi authorization mà không ai nhận biết

Nếu proxy so khớp `/admin` nhưng backend sau khi decode/route hiểu một path khác, thì edge và backend không kiểm tra **cùng resource**. Nếu cache dùng một authority còn app dùng authority khác, cache key và nội dung trả về có thể lệch tenant.

Một chính sách tốt phải chỉ rõ **biểu diễn nào là nguồn sự thật** ở mỗi ranh giới: request target, hostname, identity, client IP, protocol và message body length.

## 3. Chuỗi proxy và các trust boundaries

Một kiến trúc ví dụ:

~~~mermaid
flowchart TD
    C["Client / Internet"] --> E["CDN / edge proxy"]
    E --> W["WAF / API gateway"]
    W --> L["Load balancer / reverse proxy"]
    L --> B["Application server"]
    B --> S["Business service / database"]
    E -. "Quyết định framing và normalize" .-> R1["Edge policy"]
    W -. "Kiểm tra route và request" .-> R2["WAF policy"]
    L -. "Tạo proxy metadata đáng tin" .-> R3["Proxy trust policy"]
    B -. "Authn, authz và input validation" .-> R4["Application policy"]
~~~

Có ít nhất bốn đường tin cậy:

- **Client → edge:** mọi request field và request target đều có thể do người gửi tác động; chỉ dữ liệu thực tế từ kết nối/TLS ở edge mới có thể được dùng làm metadata kết nối.
- **Edge → gateway/WAF:** phải xác định edge có được phép thay header nào, có xác nhận nó thực sự là upstream tin cậy không.
- **Proxy → application:** application chỉ tin những metadata proxy được **proxy đáng tin ghi đè**, không tin tên header tự nó.
- **Application → downstream:** những field đã qua proxy vẫn là dữ liệu nghiệp vụ cần schema, quyền, encoding hoặc parameter binding đúng sink.

### 3.1. Bất biến hệ thống cần có

~~~text
For every accepted request:

  edge.method        == backend.method
  edge.authority     == backend.authorized_authority
  edge.route         == backend.authorized_route
  edge.body_boundary == backend.body_boundary
  edge.policy_input  represents the same request as backend_input

  proxy_metadata is set only by trusted proxy hops
  response_headers are produced by safe header APIs
~~~

Đây là **pseudocode về tính nhất quán**, không phải một giao thức hoặc thuật toán HTTP. Nếu một trường hợp đầu vào không cho phép đảm bảo bất biến, lựa chọn an toàn là **từ chối request**, không đoán xem backend có thể hiểu thế nào.

### 3.2. Một chuỗi có bao nhiêu parser?

Số tầng thực tế có thể lớn hơn sơ đồ: TLS terminator, CDN cache, proxy protocol handler, service mesh sidecar, framework middleware và web server runtime có parser riêng. Khi đánh giá lỗi, cần xem **topology và đúng phiên bản triển khai**, không dựa vào một giả định “Nginx/Envoy/Node luôn làm X”.

## 4. CRLF và cú pháp HTTP/1.x

Trong HTTP/1.1 dạng văn bản, header fields được trình bày thành các dòng, ngăn bởi cặp bytes **CRLF**. Dòng trống ngăn vùng header với message body.

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Cache-Control: no-store

Hello
~~~

Trong minh họa, các dòng hiển thị được tách bằng CRLF ở wire format; Markdown không thể hiện trực tiếp bytes `0D 0A`.

### 4.1. CRLF injection là gì?

Nếu ứng dụng xây response raw string bằng cách nối một giá trị chưa tin cậy:

~~~javascript
// MÃ MẪU NGUY HIỂM, KHÔNG SỬ DỤNG:
const responseText =
  "HTTP/1.1 302 Found\r\n" +
  "Location: " + userProvidedDestination + "\r\n" +
  "Content-Length: 0\r\n\r\n";
~~~

thì một input chứa **ký tự CR/LF thực** có thể làm parser nhận thêm dòng mới. Hệ quả phụ thuộc nơi ghi bytes và parser/connection: **HTTP response splitting, header injection, cache poisoning hoặc luồng response bị diễn giải sai**.

**Phòng vệ:** không tự nối raw HTTP headers; dùng API framework/server phát sinh header có kiểm tra giá trị, đồng thời validate URL và data contract của từng trường.

### 4.2. Percent encoding không phải CRLF ở mọi tầng

Chuỗi text:

~~~text
%0d%0a
~~~

khác với **bytes CR LF thực**. Nếu xuất hiện trong URL query, nó có thể được giải mã thành CR/LF bởi một URL parser hoặc framework **trước khi** giá trị được đưa vào response header.

Đối với giá trị từ query:

~~~text
raw query bytes -> URL decoding -> string -> header API
~~~

Nếu kiểm tra string **trước decode** nhưng dùng giá trị **sau decode** để tạo header, hai bước đang nhìn hai biểu diễn khác nhau. Cần **parse theo giao thức một lần, rồi validate giá trị cuối cùng cho sink**. Không áp một phép decode lặp không được hợp đồng quy định.

### 4.3. Không phải mọi chuỗi có hai ký tự “\r\n” là ký tự điều khiển

Trong code/document, chuỗi literal `\r\n` có thể được viết để minh họa hai byte điều khiển. Nếu input thực sự chứa bốn ký tự backslash, r, backslash, n thì đó **không phải** CRLF ở wire. Nguy cơ chỉ xuất hiện nếu một tầng diễn giải hoặc giải mã nó thành control characters và truyền chúng tới sink cho phép cú pháp dòng.

### 4.4. HTTP/2 và HTTP/3 không dùng dòng header CRLF giống HTTP/1.1

HTTP/2/HTTP/3 truyền headers dưới dạng **frames và header field blocks**, không phải request line + các dòng CRLF như HTTP/1.x. Nhưng nếu một gateway **chuyển H2/H3 thành H1** hoặc truyền field values sang một API tạo H1 bytes, vấn đề về **ký tự điều khiển và khác biệt biểu diễn** vẫn phải được kiểm soát.

Không nên chỉ nghĩ “đã dùng H2 là không còn header injection”, nhất là khi backend vẫn dùng H1.

## 5. HTTP field-name, field-value và whitespace

HTTP có grammar cho field names và field values. Một proxy phải kiểm tra syntax **theo đúng phiên bản protocol** ở điểm nhận request.

### 5.1. Field name là ASCII token, so khớp không phân biệt chữ hoa

Ví dụ:

~~~http
X-Trace-Id: a1
x-trace-id: b2
~~~

Hai dòng này có **cùng field name** nếu xét theo case-insensitive lookup. Một parser không được coi chúng là hai loại header khác nhau chỉ vì casing; nhưng phải áp **duplicate field policy** cho cả hai value.

Tên field chứa whitespace, colon không đúng vị trí hoặc ký tự không thuộc grammar token phải bị xử lý theo quy tắc protocol. Không tự chuyển mọi ký tự Unicode, dấu cách hay underscore thành một tên hợp lệ bằng phép thay thế tùy ý.

### 5.2. Whitespace trước dấu colon

Ví dụ dạng cần từ chối trong HTTP/1.1 request:

~~~http
Host : app.example.test
~~~

Whitespace giữa tên field và dấu colon không phù hợp với cú pháp request header field. Một server/proxy nhận request kiểu này phải xử lý theo quy tắc HTTP; **không chấp nhận việc WAF coi đây là header khác còn backend lại cắt khoảng trắng và dùng như `Host`**.

Chính sách an toàn cho edge thường là **reject malformed fields**, không tự “sửa” để qua tầng sau với ý nghĩa mới.

### 5.3. Optional whitespace trong value

HTTP cho phép OWS (optional whitespace) quanh một số thành phần trong field representation. Nhưng **trimming một cách đồng loạt** có thể không phù hợp với mọi trường, đặc biệt khi ứng dụng dùng signature, cookie hoặc field mà whitespace có ý nghĩa.

Nên tách:

- **Cú pháp giao thức:** parser làm đúng quy tắc HTTP.
- **Hợp đồng field cụ thể:** ứng dụng quyết định có chấp nhận whitespace hay không.
- **Canonicalization cho signature/cache:** signer và verifier dùng cùng quy tắc đã định nghĩa.

Không dùng `value.trim()` như một "bộ lọc header injection" tổng quát; nó không thay CR/LF validation và có thể che dữ liệu bất thường.

### 5.4. Obsolete line folding (obs-fold)

Một số dạng HTTP/1.x cũ cho phép continuation lines bắt đầu bằng SP hoặc HTAB (obs-fold). Quy tắc hiện đại **không cho sender tạo obs-fold** trong HTTP messages theo cách truyền thống; server/proxy phải xử lý đầu vào như quy định bởi HTTP semantics/framing, có thể từ chối hoặc chuyển thành khoảng trắng trong những tình huống cụ thể.

Đối với proxy bảo mật, nên **từ chối request chứa obs-fold/ambiguous folding** thay vì cho nhiều backend tự quyết định. Tránh trường hợp WAF nhìn một value, backend ghép thành một value khác, hoặc một tầng tưởng continuation là field mới.

## 6. Duplicate headers: không có một quy tắc gộp cho tất cả

Không phải mọi header lặp đều có cùng ngữ nghĩa. Một số field dùng list syntax hoặc nhiều instance phù hợp; một số field được thiết kế như singleton; một số field cần xử lý đặc biệt.

| Trường | Rủi ro nếu lặp mơ hồ | Quyết định chính sách gợi ý |
| --- | --- | --- |
| `Host` (HTTP/1.1) | Chọn virtual host/cache key khác nhau. | **Từ chối** request thiếu hoặc nhiều Host trái quy tắc H1. |
| `Content-Length` | Framing khác nhau giữa proxy/backend. | **Từ chối ambiguity**; policy nghiêm ngặt thường reject duplicate. |
| `Transfer-Encoding` | Framing mismatch với Content-Length/hops. | Enforce protocol framing rules và reject ambiguity. |
| `Authorization` | Tầng xác thực đọc một credential, backend dùng credential khác. | Chỉ chấp nhận đúng cấu trúc hợp đồng; reject duplicate. |
| `X-Forwarded-For` | Danh sách hop bị client giả mạo. | Không tin từ client; proxy quản lý chain theo trusted hops. |
| `X-Forwarded-Proto` | App nghĩ kết nối HTTPS dù edge nhìn HTTP. | Edge ghi đè từ connection metadata đáng tin. |
| `Cookie` | Duplicate names/order có thể gây mismatch session. | Parse theo cookie contract; reject ambiguity cho auth-sensitive values. |
| `Set-Cookie` (response) | Nhiều cookie có ý nghĩa riêng. | **Không gộp bằng dấu phẩy** thành một trường chung. |
| `Cache-Control` | Các directives có thể kết hợp theo HTTP grammar. | Normalize theo protocol, xử lý conflicts rõ ràng. |

### 6.1. "Giữ first value" và "giữ last value" đều có thể nguy hiểm

Ví dụ request có hai `Authorization`:

~~~http
Authorization: Bearer token-a
authorization: Bearer token-b
~~~

Một tầng có thể lấy giá trị đầu và tầng khác lấy giá trị cuối. Nếu một tầng cấp quyền còn tầng khác chọn account/context khác, điều này tạo **authentication/authorization discrepancy**. Chính sách an toàn cho trường nhận diện actor là **từ chối request mơ hồ** thay vì tùy tiện lấy first/last.

**Không dùng các giá trị token thật trong fixture kiểm thử.**

### 6.2. Gộp bằng dấu phẩy không phải giải pháp tổng quát

Theo HTTP field semantics, một số header có list syntax và có thể combine khi quy tắc cho phép. Nhưng **`Set-Cookie` không được gộp kiểu danh sách thông thường** và một số singleton headers phải reject duplicates.

Dù một trường có list syntax, proxy và backend vẫn cần áp **cùng parser/normalization contract**. Không tự động gọi `headers.join(",")` rồi tuyên bố đã canonicalize mọi header.

### 6.3. Header-case normalization cần diễn ra trước duplicate checking

Nếu code tự kiểm tra tên trường bằng so sánh case-sensitive, `X-Role` và `x-role` có thể được coi là khác nhau. HTTP field names là case-insensitive; do đó, các security checks phải kiểm tra **canonical field names** theo HTTP parser và duplicate policy.

## 7. CRLF normalization và response splitting qua nhiều tầng

Một request có thể được decode ở edge, format lại ở gateway và cuối cùng đưa đến response `Location` hoặc `Content-Disposition`.

~~~mermaid
flowchart TD
    A["Client gửi URL/query/header value"] --> B["Proxy HTTP parser"]
    B --> C["URL parser hoặc middleware decode"]
    C --> D["Application tạo response header"]
    D --> E{"Header API kiểm tra CR/LF và contract?"}
    E -->|"Không"| F["Dữ liệu có thể bị diễn giải thành cú pháp header"]
    E -->|"Có"| G["Trả header field hợp lệ, không tự tạo raw lines"]
    F --> H["Response splitting / cache poisoning (tùy stack)"]
~~~

### 7.1. Không dùng cách "xóa CRLF rồi giữ nguyên tất cả"

Ví dụ anti-pattern:

~~~javascript
// KHÔNG KHUYẾN NGHỊ: che input lỗi và vẫn tạo giá trị mới.
const destination = raw.replace(/\r|\n/g, "");
response.setHeader("Location", destination);
~~~

Điều này có thể biến URL lỗi thành **một destination khác** hoặc làm mất dấu hiệu tấn công. Nếu không có use case hợp lệ cho control chars trong field, hãy **từ chối dữ liệu**, không tự sửa với ngữ nghĩa khó đoán.

### 7.2. API header và validation theo field

Một API như `response.setHeader(name, value)` của runtime hiện đại thường có kiểm tra field name/value để ngăn ký tự CRLF nguy hiểm. Nhưng điều đó **không thay** validation riêng: `Location` phải là URL hợp lệ theo policy, `Content-Disposition` có filename syntax đúng, `Cache-Control` không bị client quyết định tùy ý, và `Set-Cookie` cần công cụ cookie serialization phù hợp.

### 7.3. CRLF trong HTTP request headers

Proxy cần từ chối mọi request có field syntax không hợp lệ hoặc cố đưa raw newline vào một value theo những quy tắc parser hiện hành. Nếu nhiều hop diễn giải line boundary không giống nhau, một giá trị có thể trở thành **một field khác** hoặc một request boundary khác.

Không nên tự chèn đoạn raw HTTP request từ untrusted input rồi trông chờ proxy "normalize hộ"; mỗi hop phải xử lý đúng grammar và reject ambiguity.

## 8. HTTP message framing: Content-Length và Transfer-Encoding

Một trong những vấn đề nghiêm trọng nhất giữa các proxy là **hai HTTP parsers không đồng ý về ranh giới message body**. Đây là nền tảng của một số loại **HTTP request smuggling/desynchronization**.

### 8.1. Hai cơ chế framing trong HTTP/1.1

Trong HTTP/1.1, một số request có body length dựa trên **`Content-Length`**, trong khi `Transfer-Encoding: chunked` dùng cấu trúc chunked transfer coding.

Nếu một front-end và một back-end xử lý `Content-Length`, `Transfer-Encoding` hoặc một message sai chuẩn **không nhất quán**, có thể xảy ra lệch vị trí kết thúc request. Một phần bytes từ request này có thể bị một tầng coi là **request kế tiếp**, trong khi tầng khác coi là body của request hiện tại.

### 8.2. Không cần một payload khai thác để hiểu rủi ro

~~~text
Client bytes
    |
    v
Front-end parser: request A có độ dài X
    |
    v
Back-end parser: request A có độ dài Y
    |
    v
Nếu X != Y:
  ranh giới request không còn đồng bộ
~~~

Đây là **mô hình khái niệm**, không phải một request để gửi tới hệ thống khác. Trong kiểm thử phòng vệ, ưu tiên fixtures cô lập và xác minh edge **từ chối các header framing mơ hồ**.

### 8.3. Những quyết định an toàn

- Reject malformed/multiple `Content-Length` hoặc request có framing ambiguity theo chính sách nghiêm ngặt.
- Không chấp nhận đồng thời `Transfer-Encoding` và `Content-Length` ở request chưa tin cậy bằng cách “để backend tự chọn”. Theo HTTP/1.1 semantics, `Transfer-Encoding` có precedence trong những trường hợp nhất định, nhưng sự kết hợp vẫn là dấu hiệu bất thường cần xử lý theo quy tắc chống request smuggling; **reject sớm** là chính sách edge hợp lý.
- Chỉ cho các transfer codings và thứ tự hợp lệ theo protocol; không bỏ qua value lạ rồi chuyển tiếp.
- Không chuyển tiếp một message đã parse sai hoặc partially repaired.
- Hạn chế request-body size, timeout và connection reuse theo security/availability policy.
- Kiểm thử **cả front-end và back-end** khi nâng cấp parser/proxy.

### 8.4. Content-Length đôi không nên được tùy tiện collapse

Một số đặc tả cho phép recipient xử lý một số duplicate Content-Length giống nhau theo cách xác định. Nhưng nếu mục tiêu là **an toàn của edge proxy**, chọn **reject duplicate framing fields** giúp tránh nhiều mismatch. Quan trọng là **mọi tầng chia sẻ cùng policy** và không có parser leniency mở đường ranh giới khác nhau.

## 9. HTTP/2, HTTP/3 và protocol downgrade

HTTP/2 dùng header field blocks và **pseudo-headers** như `:method`, `:scheme`, `:authority` và `:path`. HTTP/3 có cơ chế tương tự trên QUIC. Quy tắc về field names, connection-specific fields và framing khác HTTP/1.1.

### 9.1. Đổi H2/H3 sang H1 không phải phép chuyển chuỗi thuần túy

Một gateway có thể nhận H2 ở edge và chuyển request sang H1 cho application server:

~~~text
Client HTTP/2 headers + DATA frames
           |
           v
Gateway parses H2 semantics
           |
           v
Gateway generates HTTP/1.1 request bytes
           |
           v
Backend parses H1 semantics
~~~

Gateway phải xây **request H1 hợp lệ với một authority, một body boundary và những field semantics rõ ràng**. Không “copy gần như nguyên” các field không được phép hoặc pseudo-headers như text raw.

### 9.2. Những điểm khác biệt đáng review

| Chủ đề | HTTP/1.1 | HTTP/2 / HTTP/3 | Rủi ro khi gateway chuyển đổi |
| --- | --- | --- | --- |
| Header representation | Dòng field dùng CRLF | Header blocks/frames | Newline/control chars không được xuất thành H1 headers. |
| Authority | `Host` header | `:authority` pseudo-header, kèm quy tắc Host phù hợp | Backend chọn hostname khác edge. |
| Message body | Content-Length/Transfer-Encoding framing | DATA framing và quy tắc content length | Gateway sinh H1 framing mâu thuẫn. |
| Connection-specific fields | Một số hop-by-hop semantics | Connection-specific fields bị cấm trong H2/H3 | Proxy chuyển tiếp field không hợp lệ. |
| Transfer encoding | `Transfer-Encoding` với HTTP/1.1 rules | H2/H3 không cho `Transfer-Encoding` theo kiểu H1; `TE` bị giới hạn theo protocol | Mismatch khi hạ cấp. |
| Field name casing | Case-insensitive | Lowercase requirement ở H2/H3 | Validator và backend xử lý khác nhau. |

### 9.3. Không tin "H2 ở trước là backend chắc chắn được bảo vệ"

Ngay cả khi edge nhận H2/H3 chuẩn, quá trình downgrade có thể tạo message H1 sai nếu gateway có bug hoặc cấu hình khác biệt. Cần test **từng cặp protocol/hop** được triển khai, không chỉ test một đường client → edge. Ngược lại, không nên khẳng định mọi gateway downgrade đều có lỗ hổng: vấn đề là **nội dung mơ hồ hoặc cách chuyển đổi không nhất quán**.

## 10. Host, :authority và virtual-host routing

Header `Host` trong HTTP/1.1 và pseudo-header `:authority` trong HTTP/2/3 xác định thông tin authority mục tiêu theo quy tắc giao thức. Chúng ảnh hưởng đến **routing, tenant selection, absolute URL generation, cookie domain policy, cache key và kiểm soát truy cập**.

### 10.1. Host là input client, không phải hằng số của ứng dụng

Ví dụ anti-pattern:

~~~javascript
// KHÔNG NÊN: Host có thể đến từ request bên ngoài.
const resetUrl = "https://" + req.headers.host + "/reset/" + token;
~~~

Nếu server đưa Host chưa được kiểm soát vào email reset mật khẩu hoặc redirect, có thể xảy ra **Host header injection / link poisoning**. Nếu proxy route theo một hostname còn app tạo URL theo hostname khác, tính nhất quán bị phá vỡ.

**Giải pháp:** dùng **public origin được cấu hình đáng tin** của ứng dụng và kiểm tra request authority tại edge; không dùng raw Host làm nguồn xây URL nhạy cảm.

### 10.2. Chính sách authority

- Tại edge, chỉ chấp nhận host/authority phù hợp với virtual hosts phục vụ.
- Từ chối host thiếu, duplicate, sai cú pháp hoặc conflict với `:authority` theo protocol rules.
- Normalize hostname/port theo URL/HTTP parser chuẩn; kiểm tra **exact origin/host allowlist**, không regex `includes`.
- Nếu reverse proxy ghi đè `Host` để gửi backend, backend cần biết **public origin đáng tin** từ config hoặc proxy metadata được xác thực.
- Nếu hệ thống multi-tenant dùng hostname để xác định tenant, **tenant mapping và quyền** phải được áp tại backend; không chỉ dựa vào text host.
- Dùng `Host` hoặc `:authority` cho routing không có nghĩa URL trong `X-Forwarded-Host` tự đáng tin.

### 10.3. Host và forwarded host là hai kênh khác nhau

`X-Forwarded-Host` thường mô tả host mà client đã gửi trước proxy. Nếu client được phép đặt header này và app tin nó hơn Host/authority thực tế của edge, app có thể dùng **giá trị giả** để xây liên kết hoặc chọn tenant.

**Chỉ tin forwarded host khi proxy tin cậy chủ động ghi đè bằng giá trị đã kiểm tra**, và backend không có đường truy cập trực tiếp bypass proxy.

## 11. Forwarded và X-Forwarded-* là metadata có nguồn gốc, không phải bằng chứng tự thân

Một proxy có thể thêm metadata cho backend:

- `Forwarded` (header chuẩn hóa bởi RFC cho một số thông tin hop).
- `X-Forwarded-For`: danh sách địa chỉ IP qua các hop.
- `X-Forwarded-Proto`: giao thức mà proxy tin cậy quan sát.
- `X-Forwarded-Host`: hostname ở phía trước một proxy.
- `X-Real-IP`: tên header phổ biến do các hệ thống tự định.
- `X-Original-URL` / `X-Rewrite-URL`: các header không chuẩn có thể được một số middleware dùng làm routing override.

**Tên header không chứng minh người gửi là proxy.** Client Internet có thể gửi các trường cùng tên nếu edge không chủ động loại bỏ/ghi đè.

### 11.1. Spoofed client IP

~~~http
X-Forwarded-For: 203.0.113.99
~~~

Đây chỉ là ví dụ text giá trị `X-Forwarded-For`, không chứng minh IP 203.0.113.99 là client thật. Nếu backend đọc thẳng header để quyết định rate limits, IP allowlist hoặc audit attribution mà không biết trusted hops, một caller có thể tự nhận địa chỉ khác.

### 11.2. Chuỗi nhiều hop cần quy tắc giải quyết rõ

~~~text
Client -> Trusted Proxy A -> Trusted Proxy B -> Backend
~~~

Một chuỗi XFF có thể chứa nhiều địa chỉ; cách xác định "địa chỉ client" phải bắt đầu từ **địa chỉ peer thực tế của kết nối cuối**, xác nhận từng proxy hop trong **trusted proxy CIDRs hoặc danh sách cụ thể**, rồi đi ngược theo một thuật toán đã định. Không mặc định **phần tử đầu tiên** luôn là client nếu client có thể gửi XFF ban đầu.

### 11.3. Ghi đè metadata tại biên tin cậy

Ở **internet-facing edge đầu tiên**, nếu không có upstream trusted proxy trước nó:

1. Bỏ qua/remove mọi forwarded metadata do client cung cấp.
2. Sinh `X-Forwarded-For` từ remote peer address quan sát được.
3. Sinh `X-Forwarded-Proto` từ trạng thái TLS/kết nối thực.
4. Sinh forwarded host từ host đã validate.
5. Truyền qua kết nối/backend mà chỉ proxy đáng tin được quyền truy cập.

Nếu có **CDN hoặc load balancer tin cậy ở trước**, edge nội bộ phải cấu hình danh sách trusted peers và cơ chế nhận original client IP theo **hợp đồng với upstream**. Không dùng một cấu hình giả định "mọi X-Forwarded-For đều tin" cho mọi kiến trúc.

### 11.4. Path-override headers đặc biệt nguy hiểm

Một số framework hoặc rewrite middleware có thể hiểu `X-Original-URL`, `X-Rewrite-URL` hoặc header tương tự để chọn route thay vì request target thực tế. Nếu WAF/edge kiểm tra path chuẩn còn backend tin path override do client gửi, authorization có thể bị bỏ qua.

Vì vậy:

- Không bật routing override ngoài yêu cầu nghiệp vụ.
- Strip untrusted path override headers tại edge.
- WAF và backend phải dùng **cùng canonical route identity**.
- Không dùng user-controlled headers để tự động chọn API handler khác mà không có allowlist/authz.

## 12. Path, query và percent-decoding: cùng URL nhưng có thể thành hai route

Proxy thường kiểm tra **request target** để route hoặc thực thi ACL, còn backend/framework có thể có router riêng. Các tầng có thể khác nhau ở:

- Percent-encoded characters và số lần decode.
- Dot segments (`.`, `..`) và path normalization.
- Repeated slashes, trailing slash và case-sensitivity.
- Semicolon/path parameters hoặc matrix parameters tùy framework.
- UTF-8 decoding, malformed percent sequences hoặc Unicode normalization.
- Query parameter duplicates, empty value và delimiter interpretation.
- Absolute-form vs origin-form request target ở những HTTP contexts phù hợp.

### 12.1. Không "decode liên tục đến khi hết %"

Ví dụ ký tự đã percent-encode trong URL có thể trở thành dấu slash hoặc dot sau decode. Một proxy có thể route bằng raw path, còn backend route bằng decoded path. Nếu cả hai dùng logic không giống nhau, một path được edge xem là công khai có thể được backend hiểu là **tài nguyên được bảo vệ**.

**Quy tắc:** định nghĩa parser và canonicalization contract cho từng hop, và **từ chối biểu diễn mơ hồ**. Không tự decode lặp cho đến khi "không đổi nữa".

### 12.2. Query values là data, không phải raw headers

Nếu query chứa một đoạn text giống CRLF hoặc một tên header, nó vẫn phải là **giá trị query**. Rủi ro phát sinh nếu ứng dụng lấy giá trị sau decode rồi đưa vào `Location`, `Set-Cookie` hoặc một response header khác mà không validate.

### 12.3. Routing authorization phải theo đúng route backend thực thi

Nếu edge chặn `/admin` nhưng backend giải mã/normalize một input khác thành `/admin`, tầng bảo vệ đã kiểm tra sai target. Kiến trúc tốt nên:

- Dùng **router/auth middleware ở backend** kiểm tra trên đối tượng resource thật;
- Đồng nhất route representation được truyền qua hops;
- Từ chối path mơ hồ thay vì phụ thuộc edge regex một mình;
- Test acceptance/rejection ở cả proxy và backend.

## 13. Header name collisions: hyphen, underscore và môi trường CGI/WSGI

Một số reverse proxy/framework có cách chuyển HTTP header names thành **biến môi trường hoặc object keys**. Ví dụ những runtime theo CGI-like convention có thể biến dấu gạch nối thành underscore và thêm prefix.

Nếu một tầng phân biệt hai field names nhưng tầng khác **map chúng về cùng tên**, có thể xảy ra **header collision**.

### 13.1. Ví dụ ý niệm

~~~text
External header: X-Auth-Token
External header: X_Auth_Token

Layer A: xem là hai tên khác nhau
Layer B: có thể map cả hai thành HTTP_X_AUTH_TOKEN
~~~

Điều này phụ thuộc stack cụ thể; **không khẳng định mọi parser đều đồng nhất hyphen và underscore**. Nhưng nếu backend đọc biến `HTTP_X_AUTH_TOKEN` cho quyền, edge phải đảm bảo **không có alias khác do client gửi** vượt qua filter.

### 13.2. Chính sách chống collision

1. Chọn canonical set các field names mà ứng dụng cho phép.
2. Reject tên field không hợp lệ và những dạng alias mà backend có thể nhập nhằng.
3. Không tin auth/identity headers do client tự gửi; edge xóa/ghi đè đúng cách.
4. Kiểm tra mapping từ HTTP headers qua gateway, WSGI/CGI/servlet/Node framework trong đúng phiên bản.
5. Test các biến thể case, underscore và duplicate field names trên đường đi thực tế.

Đặc biệt với tên như `X-User-ID`, `X-Role` hoặc `X-Authenticated-User`, một collision có thể ảnh hưởng **identity context**; không nên dùng header mang identity trừ khi chỉ có trusted proxy cấp và backend được bảo vệ khỏi truy cập trực tiếp.

## 14. Cache poisoning: cache key phải đồng nhất với nội dung được tạo

Một cache ở CDN/proxy thường lưu response dựa trên **cache key** gồm authority, path, query và các biến thể header được cấu hình. Backend có thể tạo nội dung theo những giá trị khác. Nếu một giá trị **có ảnh hưởng response nhưng không có trong cache key và không được kiểm soát**, nội dung có thể bị dùng lại sai phạm vi.

~~~text
CDN cache key:     https://app.example.test/products/42
Backend response:  nội dung được xây thêm từ X-Forwarded-Host
                  do client gửi
Result:            cache key không đại diện đúng nội dung
~~~

Đây là **mô hình sai lệch**, không có nghĩa mọi cấu hình CDN mắc lỗi. Tác động tùy cách cache response, phân quyền, tenant mapping và việc backend có thật sự sử dụng field đó hay không.

### 14.1. Phòng vệ

- Tại entry point, không cho header `X-Forwarded-Host` do client tự khai ảnh hưởng canonical host/tenant.
- Cache key phải phân biệt những biến thể mà response thực sự phụ thuộc; quản lý `Vary` phù hợp.
- Với dữ liệu cá nhân, dùng cache policy như `private` hoặc `no-store` theo mức nhạy cảm.
- Thử hai user/tenant và các hostname khác nhau; xác nhận **không có cross-tenant cache mix-up**.
- Thay đổi quy tắc URL normalization/cache key cần regression tests: path/slash/query sau rewrite có còn đại diện đúng cùng một resource?

### 14.2. Normalization có thể thay cache semantics

Một cập nhật ở CDN có thể bắt đầu gộp hai URL do canonicalize query/path, trong khi app vẫn xử lý hai URL khác nhau. Khi đó **cache key collision** có thể xảy ra ngay cả khi parser không hề có CRLF. Cache normalization và business routing phải dùng **cùng hợp đồng**.

## 15. Header identity, authentication và authorization

Một số hệ thống sử dụng gateway xác thực người dùng rồi truyền identity tới backend bằng headers nội bộ như `X-Authenticated-User` hoặc `X-Tenant-ID`.

### 15.1. Khi nào header identity có thể được tin?

1. Gateway đã xác thực actor bằng cơ chế chuẩn được duyệt.
2. Backend chỉ nhận request từ gateway tin cậy, không cho client Internet truy cập cổng backend trực tiếp.
3. Gateway xóa incoming identity headers do client gửi **trước khi tạo header của mình**.
4. Không tồn tại alias/collision khiến backend đọc nhầm tên header.
5. Backend kiểm tra quyền **actor + tenant + resource + action** ở nghiệp vụ.
6. Audit phân biệt identity đã xác thực và dữ liệu gợi ý từ request.

~~~text
Internet client: X-Authenticated-User: admin
        |
        v
Gateway: strip client identity -> authenticate actor
        |
        v
Gateway-owned identity -> protected backend
        |
        v
Backend verifies tenant/resource authorization
~~~

Nếu gateway chuyển tiếp header do client gửi rồi backend coi đó là SSO identity, đây là **trust-boundary violation**, không cần CRLF để xảy ra.

### 15.2. Client IP và rate limiting

`X-Forwarded-For` không tự chứng minh IP. Rate limiter phải dùng peer IP/trusted proxy chain hoặc principal đáng tin; đừng đọc thẳng **phần tử đầu tiên** trong chuỗi XFF. NAT, CDN, VPN và IPv6 privacy addresses cũng khiến IP không phải identity duy nhất của người dùng.

## 16. Thiết kế strict entry-point policy

Tại edge, chính sách phòng vệ nên ưu tiên **từ chối request sai/không rõ nghĩa** thay vì đoán cách sửa rồi forward.

| Thành phần | Điều nên yêu cầu |
| --- | --- |
| HTTP parser | Reject malformed request line, field names/values và invalid header syntax. |
| Duplicate fields | Chính sách theo từng field; reject ambiguous Host, Authorization, framing. |
| Framing | Reject `Content-Length`/`Transfer-Encoding` ambiguity trước khi tới backend. |
| Resource bounds | Header bytes/count/length, body bytes, timeouts, concurrency limits. |
| Authority | Xác nhận host/origin trong allowlist; conflict giữa Host/:authority bị xử lý theo protocol. |
| Proxy metadata | Strip/overwrite fields do proxy sở hữu trên trusted connection. |
| Routing | Edge và backend hiểu cùng canonical target; không cho path override từ client. |
| Deployment | Chỉ proxy đáng tin được chạm backend qua network ACL/mTLS theo threat model. |
| Observability | Ghi loại lỗi/số lượng nhưng không log token, cookie hoặc toàn bộ request. |

### 16.1. Topology trực tiếp và nhiều proxy khác nhau

~~~text
A. Client -> Nginx edge -> Backend
B. Client -> CDN -> Load balancer -> Nginx -> Backend
~~~

Ở A, Nginx quan sát trực tiếp client peer. Ở B, địa chỉ peer mà Nginx thấy có thể là load balancer; chỉ đọc client IP từ forwarded metadata **nếu hop trước đã được xác thực theo cấu hình đáng tin**. Một cấu hình hardening cho A **không thể sao chép mù quáng sang B**.

## 17. Ví dụ Nginx: ghi đè metadata tại direct TLS edge

Đoạn dưới chỉ **minh họa một server có public origin cố định**, giả định Nginx trực tiếp nhận HTTPS từ Internet và backend ở mạng riêng. Nó **không phải cấu hình production hoàn chỉnh**; TLS certificate, upstream, default-server, parser/framing policies và giới hạn tài nguyên còn cần được cấu hình riêng.

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    location / {
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;

        # Direct edge: dùng peer address quan sát được.
        proxy_set_header X-Forwarded-For $remote_addr;

        # Loại metadata không cần chuyển tiếp đến backend.
        proxy_set_header Forwarded "";
        proxy_set_header X-Original-URL "";
        proxy_set_header X-Rewrite-URL "";

        proxy_pass http://app_backend;
    }
}
~~~

**Điểm cần chú ý:**

- `app_backend` phải được định nghĩa trong trusted deployment và **không có đường public bypass**.
- `Host`/`X-Forwarded-Host` cố định chỉ phù hợp **một public hostname**. Multi-tenant/custom domain phải dùng mapping đã validate.
- Nếu Nginx đứng sau CDN, `$remote_addr` có thể là IP CDN; phải thiết lập real-client-IP/trusted-hop policy riêng.
- Hành vi của `proxy_set_header ... ""` và các directive khác cần xác minh theo phiên bản Nginx.
- Đoạn config không tự chứng minh Nginx/backend đồng bộ ở H2→H1 downgrade, duplicate Host hay malformed framing; test riêng các đường đó.

### 17.1. Cẩn trọng với cách nối chuỗi XFF

~~~nginx
# Không sao chép trực tiếp vào internet edge nếu backend
# sẽ tin phần tử XFF đầu tiên bất kể nguồn:
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

`$proxy_add_x_forwarded_for` có use case hợp lệ trong các chain được thiết kế đúng. Rủi ro là **proxy nối vào header client có thể giả mạo** trong khi backend không phân biệt trusted/untrusted hops. Không đánh giá an toàn chỉ từ một dòng config, phải đánh giá **cả topology + resolver của backend**.

## 18. Ví dụ Node.js: tạo redirect header từ URL contract

Backend có thể nhận `returnTo` từ query sau login. Nó không nên dùng raw value để xây `Location` hoặc dựng absolute URL từ raw `Host`/`X-Forwarded-Host`.

~~~javascript
const PUBLIC_ORIGIN = "https://app.example.test";
const ALLOWED_ROUTES = new Set(["/", "/account", "/orders"]);

function parseReturnPath(raw) {
  if (typeof raw !== "string" ||
      raw.length === 0 ||
      raw.length > 1024) {
    throw new TypeError("Invalid return path");
  }

  // Reject controls before URL parsing: WHATWG URL parsers can
  // remove/normalize tabs or newline characters in some inputs.
  if (/[\u0000-\u001F\u007F]/.test(raw)) {
    throw new TypeError("Control characters are not allowed");
  }

  let url;
  try {
    url = new URL(raw, PUBLIC_ORIGIN);
  } catch {
    throw new TypeError("Malformed URL");
  }

  if (url.origin !== PUBLIC_ORIGIN ||
      !ALLOWED_ROUTES.has(url.pathname) ||
      url.username !== "" ||
      url.password !== "") {
    throw new TypeError("Disallowed return destination");
  }

  return url.pathname + url.search + url.hash;
}

function redirectAfterLogin(res, requestedReturnPath) {
  const location = parseReturnPath(requestedReturnPath);

  res.statusCode = 303;
  res.setHeader("Location", location);
  res.setHeader("Cache-Control", "no-store");
  res.end();
}
~~~

Ở ví dụ:

- `PUBLIC_ORIGIN` là **config đáng tin**, không phải incoming Host.
- URL parser kiểm tra scheme/origin/route; caller xử lý lỗi thành 4xx, không fallback raw.
- `setHeader` của HTTP runtime tạo header, không tự nối raw `HTTP/1.1 ...\r\n` bytes.
- Nếu query chứa CRLF đã được URL decode, nó không thể trở thành một route hợp lệ trong allowlist và runtime cũng cần kiểm tra field value.
- Trang đích vẫn phải validate query/hash của riêng nó và kiểm tra quyền.

**Quan trọng:** Code này chạy **sau khi HTTP parser nhận request**. Nó **không giải quyết** request smuggling hoặc duplicate-header mismatch giữa proxy và Node; cần bảo vệ ngay ở edge.

### 18.1. Header response phải có serializer theo loại field

Một tên file download cần `Content-Disposition` với `filename`/`filename*` encoding đúng; cookie cần API tạo `Set-Cookie`; `Location` cần policy URL. Không tạo tất cả từ phép nối:

~~~javascript
// KHÔNG NÊN: field value chưa được kiểm tra theo grammar.
res.setHeader(
  "Content-Disposition",
  "attachment; filename=" + filenameFromUser
);
~~~

Dùng serializer Content-Disposition đã được kiểm chứng, kiểm soát basename/length/control chars, và không cho filename được dùng làm đường dẫn filesystem không kiểm tra. Runtime chặn CRLF **không tự chứng minh** field syntax hoặc filename hợp lệ.

## 19. Response headers và ownership

Response đi qua proxy theo chiều ngược lại. CDN, gateway và app có thể cùng thêm hoặc thay các header bảo mật.

| Response header | Owner/contract cần có | Rủi ro nếu mơ hồ |
| --- | --- | --- |
| `Location` | Redirect policy, scheme/origin/path validation | Response splitting, Host poisoning, open redirect. |
| `Set-Cookie` | Cookie API, domain/path/SameSite/flags | Sai cú pháp, mất cookies khi proxy gộp nhiều dòng. |
| `Content-Disposition` | Filename serializer, length/charset policy | Header injection, filename confusion. |
| `Content-Type` | Server handler/MIME allowlist | Response được browser diễn giải khác dự kiến. |
| `Cache-Control` | Data classification/caching owner | Response riêng tư vào public cache. |
| `Access-Control-Allow-Origin` | CORS policy | Phản chiếu Origin không kiểm soát với credentials. |
| `Content-Security-Policy` | Security policy do tổ chức quản lý | Duplicate/conflicting policies, mở rộng quyền script sai. |
| `Strict-Transport-Security` | HTTPS deployment owner | Policy không nhất quán qua hosts/proxies. |
| `X-Request-ID` | Trusted tracing owner | Raw client value làm log forging/correlation sai. |

### 19.1. Set-Cookie không phải field có thể tùy tiện combine

Một response có thể cần **nhiều instance `Set-Cookie`**. Không gộp chúng thành một comma-separated header như list-valued field thông thường. Sử dụng cookie serializer đúng phiên bản HTTP/runtime và giữ các attributes như `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` theo policy.

### 19.2. CORS không phải authentication

`Origin` là thông tin do browser gửi trong những ngữ cảnh nhất định; non-browser clients có thể gửi giá trị tùy ý. Kiểm tra CORS không thay xác thực/authorization. Không phản chiếu mọi Origin kèm `Access-Control-Allow-Credentials: true` nếu không có allowlist và risk model tương ứng.

### 19.3. Tránh nhiều tầng tự quyết cùng policy

Nếu CDN, reverse proxy và app đều sửa `Cache-Control` hoặc CSP mà không có ownership rõ ràng, response cuối cùng có thể khác mong đợi. Phải xác nhận **field cuối cùng mà browser/client nhận**, không chỉ config của một tầng.

## 20. Chữ ký HTTP và canonical request

Một số API ký request bằng HMAC/signature. Khi đó **canonicalization** là một phần của giao thức bảo mật: bên ký và bên xác minh phải thống nhất cách biểu diễn method, path, query, authority, selected headers và payload.

~~~text
Signer canonicalization:    representation A
Proxy rewrite/normalization
Verifier canonicalization:  representation B

Nếu A != B:
  signature có thể thất bại hoặc tạo policy mismatch
~~~

### 20.1. Không tạo thuật toán "trim mọi header" để xác minh chữ ký

- Dùng **canonicalization spec đúng giao thức** và phiên bản, không tự đặt luật global.
- Định nghĩa chính xác **những field được ký**, cách xử lý duplicates và whitespace.
- Không silently mutate signed request components sau bước xác minh nếu backend dùng ngữ nghĩa khác.
- Nếu bắt buộc rewrite, quy trình ký/verify phải biết rõ rewrite boundary hoặc có bước ký lại ở trusted hop theo thiết kế.
- Reject ambiguity ở những trường chứa credential, authority hoặc signature.
- Test ký/verify với request hợp lệ, malformed và qua từng hop/protocol.

**Normalization có thể làm mất dữ liệu:** một số signed fields có ngữ nghĩa byte-level; xóa SP/HTAB tùy tiện có thể đổi chữ ký. Chọn parser và canonicalization theo **giao thức cụ thể**, không dùng một sanitizer cho mọi header.

## 21. CDN, WAF và backend phải kiểm tra cùng route identity

WAF có thể áp rule theo path/Host sau normalization của nó; backend router có thể hiểu khác nếu decode, rewrite hoặc path-override header không cùng chính sách.

~~~text
Edge/WAF path:      /public/<encoded-segment>
Backend route:      /private/<resource>  (sau biến đổi khác)

Edge checks public; backend executes protected handler.
~~~

Đây là **mô hình rủi ro**, không khẳng định một input cụ thể bypass được một sản phẩm WAF.

### 21.1. Bất biến cần kiểm tra

- Edge và backend thống nhất **canonical method, authority và route identity**.
- Nếu gateway làm authz, kiểm tra trên cùng target backend sẽ sử dụng.
- Strip `X-Original-URL`/`X-Rewrite-URL` hoặc route-override fields từ client nếu backend không chủ đích hỗ trợ chúng.
- Nếu rewrite hợp lệ, ghi rõ chính sách trước/sau rewrite và test cả hai.
- Backend luôn thực hiện **authorization trực tiếp trên actor, resource và action**.

### 21.2. WAF là lớp bổ sung

WAF không thể thay schema validation hoặc parameterized APIs trong SQL, HTML, shell, LDAP và XPath. Nó cũng không tự sửa parser mismatch nếu chính WAF và backend dùng grammar/decoding khác nhau. Normalization phải được thiết kế **trên toàn đường đi**, không riêng ở WAF.

## 22. Header ownership matrix: ai được quyết định field nào?

Một tài liệu quan trọng khi triển khai proxy normalization là **bảng sở hữu header ở từng hop**, thay vì một lời khuyên chung chung “strip hết header lạ”.

| Header/nhóm | Khả năng nguồn Internet gửi | Edge/gateway phải làm gì? | Backend có thể tin điều gì? |
| --- | --- | --- | --- |
| `Host` / `:authority` | Có theo protocol | Parse, xác nhận host và vhost, từ chối mơ hồ | Authority đã được edge kiểm tra theo topology. |
| `Content-Length` / `Transfer-Encoding` | Có theo framing rules | Reject invalid/ambiguous framing; xây request downstream hợp lệ | Framing từ trusted upstream parser. |
| `Authorization` | Có nếu API dùng bearer/basic token | Chuyển tiếp/verify theo thiết kế, reject ambiguous duplicates | Credential đã được auth subsystem xác minh. |
| `Forwarded`, `X-Forwarded-*` | Có thể giả mạo ở mức syntax | Strip/overwrite từ kết nối và trusted hops | Metadata có provenance từ trusted proxy. |
| `X-Authenticated-User` | Có thể gửi giả | Strip trước khi thêm identity đã xác thực | Identity từ gateway đã xác minh, không phải raw user text. |
| `X-Original-URL` / `X-Rewrite-URL` | Có thể gửi giả | Reject/strip khi không có use case | Không dùng để bypass canonical router. |
| `Cookie` | Có | Không tự sinh identity ngoài policy auth | Cookie/session được parser/auth layer kiểm chứng. |
| `Origin` | Có thể gửi; non-browser có thể giả | Forward theo CORS policy | CORS hint, không phải actor identity. |
| `Accept-Language`/`Accept-Encoding` | Có | Parse đúng semantics, giới hạn variants nếu cần | Dùng cho content negotiation, cache key phù hợp. |
| `Traceparent`/`X-Request-ID` | Có thể gửi | Validate format/length; ghi ID server nếu cần | Tracing metadata, không phải proof of quyền. |
| Response `Set-Cookie` | Response do app phát | Forward multiple instances đúng protocol | Client nhận đúng cookie policy. |

### 22.1. Quy tắc tránh chồng quyền

1. Mỗi field security-sensitive có **một owner** rõ.
2. Tầng trước chỉ được **ghi đè** những metadata mà tầng đó có khả năng quan sát hoặc xác thực thật.
3. Tầng sau phải biết **metadata đã đi qua hop nào** và có được phép tin không.
4. Có test cho field giả từ client cùng tên với field gateway sở hữu.
5. Không dùng thông tin metadata để bỏ qua **business authorization**.
6. Khi đổi topology, cập nhật bảng owner trước khi sửa code hoặc cấu hình proxy.

## 23. Observability: đo bất thường mà không log dữ liệu nhạy cảm

Parser discrepancy thường bộc lộ dưới một đường HTTP version, một header lạ hoặc một endpoint cũ ít được test. Monitoring cần quan sát **tầng ra quyết định**, không chỉ status cuối.

### 23.1. Những tín hiệu nên thu thập

- Request bị reject vì malformed field name/value, CRLF/obs-fold hoặc nhiều singleton headers.
- Framing ambiguity, invalid `Content-Length`/`Transfer-Encoding`, connection resets/timeout.
- Host/authority sai hoặc không thuộc virtual-host allowlist.
- Mismatch giữa edge route ID và backend route ID khi có telemetry an toàn.
- Header do client giả làm identity/forwarded metadata bị strip.
- Cache variants không nhất quán hoặc response chứa dữ liệu private được public cache xử lý.
- Error-rate spike sau khi cập nhật proxy, CDN, H2/H3 hoặc application runtime.
- Response header conflicts/duplicates ở client-observed layer.

### 23.2. Log phải có data minimization

~~~json
{
  "requestId": "req-example-100",
  "edgeProtocol": "h2",
  "backendProtocol": "http/1.1",
  "decision": "reject",
  "reasonCode": "AMBIGUOUS_HEADER",
  "routeId": "orders",
  "trustedProxyHop": true
}
~~~

Đây là log event minh họa. Không mặc định log raw `Authorization`, `Cookie`, session tokens, API keys hoặc toàn bộ XML/JSON/body. Nếu cần fingerprint một value để điều tra, cân nhắc hashing có scope và chính sách dữ liệu phù hợp. Lỗi trả về client không nên lộ proxy topology hoặc parser stack trace.

### 23.3. Log forging cũng liên quan CRLF

Nếu `X-Request-ID` do client gửi được nối trực tiếp vào log format có dòng mới, dữ liệu chứa CR/LF có thể tạo log entries giả hoặc phá correlation. Dùng **structured logging**, giới hạn giá trị tracing headers và không đưa raw control chars vào log. Đây là ranh giới **dữ liệu → log syntax**, độc lập với response splitting.

## 24. Quy trình triển khai một proxy-normalization policy

### Bước 1 — Vẽ topology và protocol paths

Ghi rõ client có thể dùng HTTP/1.1, H2, H3 tới đâu; CDN/WAF/LB có protocol downgrade không; backend có đường public bypass hoặc sidecar khác không.

### Bước 2 — Định nghĩa strict accepted-message profile

Thống nhất:

- HTTP field-name/value grammar và malformed request rejection.
- Host/authority rules.
- Duplicate singleton fields và list-valued field semantics.
- Framing rules cho `Content-Length`/`Transfer-Encoding`.
- Header/body size và timeout/concurrency limits.
- Methods, request targets và URL decoding/normalization policy.
- Những proxy-owned, identity-owned và app-owned headers.

### Bước 3 — Chọn nguồn sự thật theo ranh giới

- **Public origin** từ config/authority được edge xác nhận.
- **Client IP** từ trusted proxy chain đã xác thực.
- **Actor** từ auth subsystem/gateway identity được chứng minh.
- **Route identity** từ một canonical routing contract.
- **Body boundary** từ protocol parser nhất quán với hop downstream.
- **Cache key** từ chính xác những biến ảnh hưởng nội dung có thể cache.

### Bước 4 — Reject ambiguity trước khi forward

Các request malformed hoặc có hai cách diễn giải an ninh khác nhau nên bị từ chối ở edge, không được "sửa" rồi chờ backend quyết định. Đặc biệt quan trọng với framing, Host, Authorization và path overrides.

### Bước 5 — Tái tạo proxy metadata

Strip incoming forwarded/identity fields, sinh từ kết nối và authentication thực. Chặn truy cập trực tiếp backend ngoài trusted proxy path. Nếu có nhiều hops, thiết kế danh sách trusted proxies và proof of provenance.

### Bước 6 — Validate và authorize trong application

Application vẫn phải kiểm tra input fields, actor, tenant, resource, action và dùng đúng serializer/parameter binding tại output sink. Một proxy đã normalize không làm request body hoặc query đáng tin.

### Bước 7 — Test positive + negative trên topology thật

Đánh giá cả request hợp lệ lẫn malformed/ambiguous trong lab; quan sát **edge decision và backend nhận gì**, không chỉ HTTP response code. Test các đường H1/H2/H3 thực sự có trong production.

### Bước 8 — Rollout/rollback có kiểm soát

Theo dõi parser-related rejects, compatibility failures và request rates. Không rollback về config có ambiguity chỉ để làm legacy client hoạt động; ưu tiên sửa client hoặc giới hạn compatibility với policy đã đánh giá.

## 25. Ma trận kiểm thử proxy normalization

Các kiểm thử sau nên thực hiện trong **môi trường staging/lab được phép** với dữ liệu giả. Mục đích là xác minh **bất biến và hành vi từ chối**, không cần triển khai một chuỗi khai thác trên dịch vụ thật.

| Nhóm | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| Field-name case | Cùng tên, đổi chữ hoa/thường | Lookup coi cùng field, duplicates xử lý đúng. |
| Duplicate Host | H1 request có nhiều Host | Reject, không route tùy first/last. |
| Host/:authority mismatch | Protocol chuyển đổi authority có conflict | Reject hoặc xử lý nhất quán theo protocol policy. |
| Whitespace sai | SP trước colon trong H1 request | Reject malformed input. |
| obs-fold | Header continuation kiểu cũ | Strict edge reject, không đưa value mơ hồ cho backend. |
| Invalid field name | Ký tự ngoài token grammar | Không tự normalize thành một security-sensitive field khác. |
| Embedded CR/LF | Value không hợp lệ chứa control characters | Reject tại parser/sink phù hợp, không tạo field mới. |
| Encoded CRLF | Query được URL parser decode trước header sink | Value bị từ chối ở header contract sau decode. |
| Duplicate Authorization | Hai credentials cùng tên khác case | Reject trước khi authz, không chọn first/last tùy tầng. |
| Duplicate Content-Length | Nhiều body length declarations | Strict edge reject. |
| CL/TE ambiguity | Framing indicators mâu thuẫn | Không được backend nhận một message khác nghĩa. |
| Invalid Transfer-Encoding | Coding không được hỗ trợ/sai thứ tự | Reject trước backend. |
| H2→H1 | H2 message hợp lệ được downgrade | Backend nhận method/authority/body tương đương. |
| H2 forbidden fields | Connection-specific fields/invalid H2 semantics | Reject/handle theo protocol, không copy thành H1 raw. |
| XFF spoof | Client tự khai IP trong XFF | Edge không tin và backend nhận client IP từ trusted chain. |
| X-Forwarded-Proto spoof | Client tự khai HTTPS | App không dùng spoofed value làm proof of TLS. |
| Identity spoof | Client tự gửi `X-Authenticated-User` | Gateway strip, backend không tin identity giả. |
| Path override | Client gửi `X-Original-URL` | Backend route không thay đổi trái policy. |
| Header alias collision | Hyphen/underscore và case variants | Runtime không hiểu nhầm auth headers. |
| Encoded path | Edge và app decode khác nhau | Reject ambiguity hoặc route/authz tương đương. |
| Query duplicates | Một tham số lặp ở route nhạy cảm | Hợp đồng duplicate được kiểm tra giống nhau. |
| Cache variance | Nội dung phụ thuộc input không có trong cache key | Không poison hoặc trộn tenant. |
| Host-generated URL | Reset email/redirect có raw Host/XFH | Public origin từ config, không bị thay đổi. |
| Response splitting | Data đưa vào Location/filename | Header API từ chối controls, không sinh extra header. |
| Multiple Set-Cookie | Response tạo nhiều cookie | Không bị combine sai semantics. |
| Signed request | Proxy rewrite headers/path có chữ ký | Signer/verifier thống nhất hoặc reject. |
| Resource limits | Quá header/body size hoặc timeout | Reject sớm, không cạn RAM/CPU. |
| Direct backend | Public client thử đi vòng proxy | Không có đường bypass trusted metadata policy. |
| Cross-tenant | Header/host khác tenant actor | Authorization backend từ chối. |

### 25.1. Cần hai lớp assertion

**Proxy parser tests:** request malformed/ambiguous bị chặn, backend không nhận một request được hiểu khác.

**Business security tests:** request hợp lệ nhưng không có quyền vẫn bị backend từ chối, kể cả khi proxy đã đi qua.

Một HTTP 400 từ edge không tự chứng minh app không có bypass; cần quan sát **backend handler, route ID, message body boundary và side effects** trong môi trường kiểm thử.

### 25.2. Test harness có thể tự sửa request

Một số HTTP clients tự normalize header names/values, không cho gửi malformed bytes. Đó là điều tốt cho client thông thường, nhưng khi kiểm thử **parser behavior**, cần harness/lab phù hợp với protocol đang test. Không sử dụng môi trường production hoặc dịch vụ bên ngoài để gửi các raw framing cases.

### 25.3. Positive tests cũng quan trọng

Một thay đổi proxy cần tiếp tục chấp nhận những thông điệp đúng chuẩn:

- Field name có casing khác nhưng không lặp singleton.
- Header list hợp lệ theo grammar của field.
- Response có nhiều `Set-Cookie` được giữ nguyên.
- Signed requests hợp lệ vẫn verify.
- Path và query hợp lệ được route nhất quán qua mọi hop.
- Request body Unicode hợp lệ không bị áp nhầm HTTP header field-name rules.

## 26. Unit test: hợp đồng giá trị response header trong JavaScript

Một helper ở application boundary có thể từ chối control characters trước khi gọi API tạo response header. Ví dụ này **bổ trợ** cho edge parser, không sửa request smuggling.

~~~javascript
function validateHeaderText(value) {
  if (typeof value !== "string" || value.length > 2048) {
    throw new TypeError("Invalid header value");
  }
  if (/[\u0000-\u001F\u007F]/.test(value)) {
    // Chính sách nghiêm ngặt cho các field của ứng dụng này.
    throw new TypeError("Control characters are forbidden");
  }
  return value;
}

function safeReturnLocation(raw) {
  // parseReturnPath được định nghĩa ở phần 18.
  const path = parseReturnPath(raw);
  return validateHeaderText(path);
}
~~~

**Lưu ý:** Header grammar có những trường hợp cho phép HTAB trong field value theo đúng protocol, nhưng **hàm ứng dụng này cố ý chặt hơn cho một trường redirect nội bộ**. Không biến regex trên thành parser HTTP tổng quát hay áp cho mọi header.

### 26.1. Test kiểm tra control characters bị từ chối

~~~javascript
function expectPolicyError(fn) {
  let rejected = false;
  try {
    fn();
  } catch (error) {
    rejected = error instanceof TypeError ||
               error instanceof RangeError;
  }
  if (!rejected) {
    throw new Error("Expected policy rejection");
  }
}

function testRedirectValue() {
  if (safeReturnLocation("/account") !== "/account") {
    throw new Error("Expected allowed route");
  }

  expectPolicyError(() =>
    validateHeaderText("ok\r\nextra-line")
  );
  expectPolicyError(() =>
    validateHeaderText("ok\nextra-line")
  );
  expectPolicyError(() =>
    validateHeaderText("ok\u0000null")
  );
  expectPolicyError(() =>
    safeReturnLocation("https://other.example.test/")
  );
}
~~~

### 26.2. Test phải mô phỏng tầng decode thực tế

String text `%0d%0a` không chứa CR/LF byte ngay khi được đọc dưới dạng raw string. Nhưng URL parser có thể decode thành control characters trước khi app dùng làm header:

~~~javascript
function testDecodedQueryBoundary() {
  const query = new URLSearchParams(
    "returnTo=%2Faccount%0D%0A"
  );
  const decoded = query.get("returnTo");

  expectPolicyError(() => safeReturnLocation(decoded));
}
~~~

Bài test này kiểm tra **đúng dữ liệu sau parse tại sink**. Không dựa vào regex tìm raw substring `%0d%0a`, cũng không decode lặp nhiều lần ngoài hợp đồng. Với request-parser discrepancy còn phải test ở **edge/backend integration layer**.

## 27. Case study: đa tenant chọn nội dung theo hostname

Giả sử một SaaS có:

~~~text
tenant-a.example.test
tenant-b.example.test
~~~

CDN cache theo `Host`/`:authority` mà nó nhận, backend có thể dùng `X-Forwarded-Host` để xác định tenant hoặc tạo absolute URLs.

### 27.1. Sai lệch có thể xảy ra

~~~text
Client-supplied Host/X-Forwarded-Host
        |
        v
CDN cache key uses tenant-a host
        |
        v
Backend trusts spoofed forwarded host for tenant-b
        |
        v
Backend content and cache key describe different tenants
~~~

Đây là **mô hình cần phòng vệ**, không phải khẳng định mọi CDN hoặc framework có hành vi như vậy. Hậu quả phụ thuộc authz, cấu hình cache và response data.

### 27.2. Thiết kế nhất quán

1. Edge xác nhận hostname trong danh sách domain đã đăng ký.
2. Canonical tenant mapping chỉ dùng authority/metadata đã được xác minh.
3. Gateway ghi đè hoặc loại bỏ untrusted XFH.
4. Backend xác nhận actor có quyền với tenant/resource.
5. Cache key phân biệt đúng host/tenant và không public-cache dữ liệu riêng tư.
6. Reset links/redirects sinh từ public origin tin cậy.
7. Test cross-tenant host/header variations và đảm bảo không có data leakage.

### 27.3. Chỉ dấu nên theo dõi

Tỷ lệ invalid Host, host mismatch, trusted metadata failures, cache key collisions, tenant ID mapping mismatch và redirect origin sai. Event logs chỉ nên ghi thông tin cần thiết, tránh lộ PII/token.

## 28. Vận hành và migration: sửa proxy không làm hỏng client hợp lệ

Việc tăng độ nghiêm ngặt của HTTP parser có thể làm các client cũ đang gửi malformed headers bị từ chối. Cách xử lý:

1. Thống kê những kiểu request bị reject dựa trên reason code, không lấy raw token/header dumps.
2. Phân biệt client hợp lệ nhưng sai chuẩn với request đáng ngờ.
3. Phối hợp sửa client theo protocol được hỗ trợ.
4. Thử strict policy trên staging/nhóm lưu lượng được chọn với test tương thích.
5. Enforce tại edge; không để một đường bypass cho cùng loại malformed request.
6. Đánh giá rollback theo security invariant, không tự bật lại một parser leniency nguy hiểm.
7. Kiểm thử sau mỗi lần nâng cấp CDN, service mesh, proxy, Node/Java/.NET runtime hoặc H2/H3 stack.

Một bản cập nhật reverse proxy có thể thay đổi duplicate-header handling, URL decoding, body framing hoặc header size limits ngay cả khi ứng dụng backend không sửa mã. Vì vậy, **infrastructure update cũng cần regression tests bảo mật**.

## 29. Những ngộ nhận thường gặp

**“Normalize nghĩa là lowercase và trim mọi header.”** Không. Header value semantics, duplicates, framing, signed fields và cache keys cần quy tắc riêng.

**“Một header trùng tên nhưng khác case là hai headers khác nhau.”** Không. HTTP field names case-insensitive; cần duplicate policy sau canonical lookup.

**“Có thể combine mọi duplicate field bằng dấu phẩy.”** Không. `Set-Cookie` đặc biệt; singleton/framing/auth fields thường cần reject ambiguity.

**“Chọn first/last Authorization là đủ.”** Không. Nhiều hop có thể chọn khác nhau; nên từ chối identity ambiguity.

**“HTTP/2 đã loại CRLF nên không thể bị desynchronization.”** Không. Gateway downgrade H2/H3 sang H1 vẫn có thể tạo mismatch.

**“Chặn từ khóa Transfer-Encoding bằng regex là hết request smuggling.”** Không. Cần parser/framing policy theo protocol/hop và reject ambiguous messages.

**“Content-Length lặp giống nhau là an toàn cho mọi stack.”** Không chắc. Strict edge policy có thể reject duplicates để tránh parser differential.

**“X-Forwarded-For là IP thật của client.”** Không mặc định. Client có thể tự đặt header; cần trusted-hop proof.

**“trust proxy=true phù hợp mọi môi trường.”** Không. Trusted proxy list quá rộng hoặc backend truy cập trực tiếp có thể làm header giả được tin.

**“Host có trong request nghĩa là domain đã được xác thực.”** Không. Host do client có thể ảnh hưởng; phải validate vhost/authority và dùng public origin cấu hình.

**“WAF block /admin thì backend không thể route đến đó.”** Có thể sai nếu decoding, rewrites hoặc path override khác nhau. Backend vẫn phải tự authorize.

**“Trim whitespace sẽ chống CRLF.”** Không. Trimming không thay parse validation và có thể đổi dữ liệu có chữ ký.

**“%0D%0A luôn là CRLF thực.”** Không. Nó chỉ thành control characters sau bước decode phù hợp.

**“Xóa CR và LF trong input là đủ.”** Không. Việc sửa có thể đổi ý nghĩa URL/header; thường nên reject theo contract.

**“Runtime setHeader chặn CRLF thì Location chắc chắn an toàn.”** Không. URL còn phải qua scheme/origin/path và authorization policy.

**“CSP, CORS và cache headers do nhiều tầng đặt thêm càng nhiều càng tốt.”** Không. Các tầng có thể tạo duplicate/conflicting policies; phải có header ownership.

**“HTTPS và CDN làm mọi forwarded headers đáng tin.”** Không. Tính đáng tin dựa vào peer đã xác thực và metadata được tạo/ghi đè đúng.

**“Một response 400 là bằng chứng không có parser discrepancy.”** Không. Cần quan sát edge decision, backend delivery, request boundaries và side effects trong lab.

## 30. Checklist trước khi merge

1. **Topology:** Đã vẽ CDN/WAF/gateway/LB/proxy/mesh/backend?
2. **Protocol path:** Có H1/H2/H3, downgrade nào và đã test?
3. **Syntax:** Malformed field names, CRLF/obs-fold, whitespace bị reject?
4. **Duplicates:** Host, Authorization, Cookie, framing và Set-Cookie có policy riêng?
5. **Framing:** Ambiguous `Content-Length`/`Transfer-Encoding` bị chặn?
6. **Connection safety:** Proxy và backend có thống nhất request body boundary?
7. **Authority:** Host/:authority được validate theo vhost/tenant/public origin?
8. **Routing:** Path/query normalization nhất quán, không double decode?
9. **Overrides:** Untrusted path override headers bị strip/reject?
10. **Proxy metadata:** `Forwarded`/`X-Forwarded-*` chỉ tin trusted peers?
11. **Client IP:** Không tin raw XFF first element cho rate limits/allowlist?
12. **Identity:** Gateway-owned auth headers được ghi đè và backend cách ly?
13. **Header aliases:** Hyphen/underscore và case collisions đã được kiểm thử?
14. **Response:** Không tự nối raw HTTP header lines?
15. **CRLF:** Giá trị sau URL decode được kiểm tra trước response header sink?
16. **Location:** Redirect scheme/origin/path có allowlist?
17. **Cookie:** Nhiều Set-Cookie giữ nguyên semantics và flags?
18. **CORS/CSP:** Có owner, không duplicate/conflicting policies?
19. **Cache:** Keys/variants/tenant/data classification nhất quán?
20. **Signatures:** Canonical request signer/verifier thống nhất?
21. **Quotas:** Header/body count/size, CPU/timeouts được giới hạn?
22. **Tests:** Positive/negative parser tests trên từng protocol hop?
23. **Observability:** Có reason code/request ID mà không ghi secrets?
24. **Dependencies:** Proxy/parser/runtime versions và regression khi nâng cấp?
25. **Authorization:** Backend kiểm actor/tenant/resource/action?
26. **Failure behavior:** Malformed requests fail closed, không tự repair sai nghĩa?
27. **Ownership:** Có bảng chủ sở hữu mọi security-sensitive header?

## 31. Câu hỏi ôn tập

**Câu 1.** Tại sao proxy normalization không phải việc trim mọi header values?

**Trả lời:** Header fields có grammar/semantics khác nhau; trimming có thể đổi signed data, che input bất thường và không xử lý duplicate/framing. Cần parser và policy theo từng field.

**Câu 2.** WAF kiểm tra path công khai, backend sau decode route tới path được bảo vệ. Vấn đề là gì?

**Trả lời:** Đây là parser/canonicalization discrepancy. Phải đồng nhất canonical route identity hoặc reject ambiguity, đồng thời backend thực thi authorization trực tiếp.

**Câu 3.** Vì sao hai `Authorization` chỉ khác chữ hoa/thường nên bị từ chối?

**Trả lời:** Field name case-insensitive; hai tầng có thể chọn value đầu/cuối khác nhau. Identity ambiguity phải được xử lý nhất quán, thường reject.

**Câu 4.** `X-Forwarded-For` có luôn là client IP thật không?

**Trả lời:** Không. Nó có thể do client gửi. Cần xác định trusted proxy chain từ peer kết nối và trusted hops.

**Câu 5.** Backend dùng HTTP/1.1 còn edge dùng H2, còn cần test request boundaries không?

**Trả lời:** Có. Gateway phải chuyển H2 framing/headers sang H1 nhất quán; downgrade là một trust boundary riêng.

**Câu 6.** Vì sao không dùng raw Host để dựng password reset link?

**Trả lời:** Host có thể do request bên ngoài điều khiển. Public origin nên là cấu hình đáng tin và authority phải được validate ở edge.

**Câu 7.** Có được combine `Set-Cookie` bằng dấu phẩy không?

**Trả lời:** Không. `Set-Cookie` cần được giữ dưới nhiều instances theo semantics riêng; không xử lý như list-valued field thông thường.

**Câu 8.** API `res.setHeader("Location", value)` chống CRLF có đủ không?

**Trả lời:** Không. `Location` vẫn cần URL/route allowlist và quyền nghiệp vụ; API chỉ giải quyết một phần syntax boundary.

**Câu 9.** Test thấy edge trả 400 đã đủ chứng minh backend an toàn chưa?

**Trả lời:** Chưa. Cần xác minh backend có nhận request không, nhận cùng method/authority/body boundary không và không có side effects.

**Câu 10.** Tại sao nâng cấp reverse proxy cần test dù app không đổi?

**Trả lời:** Thay parser leniency, H2 downgrade, duplicate handling hoặc URL normalization có thể làm thay đổi hợp đồng giữa các hops.

## 32. Ghi nhớ

**Proxy normalization là cách bảo đảm các HTTP parser và thành phần bảo mật trong chuỗi CDN/WAF/proxy/backend cùng hiểu một request theo một nghĩa được phép.** Các điểm nhạy cảm gồm CRLF/obs-fold, duplicate fields, framing `Content-Length`/`Transfer-Encoding`, `Host`/`:authority`, forwarded metadata, URL decoding, cache keys và protocol downgrade H2/H3→H1.

**Phòng vệ không phải sửa mọi đầu vào cho có vẻ hợp lệ, mà là parse đúng giao thức, reject malformed/ambiguous requests, ghi đè proxy-owned metadata tại trust boundary và kiểm soát header ownership.** Application vẫn phải kiểm tra authorization, dùng header APIs/serializers đúng context và bảo vệ downstream interpreters. Kiểm thử cần quan sát **edge kiểm tra điều gì và backend thật sự xử lý điều gì**, không chỉ response status. Đây là nguyên tắc xuyên suốt module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **không cho nguồn dữ liệu ít tin cậy tự quyết định cú pháp HTTP, ranh giới request, identity hoặc quyền của hệ thống**.
