# Dữ liệu nhạy cảm trong URL, trường HTTP, cookie và log

## Mục tiêu bài học

Sau khi hoàn thành bài học, bạn có thể:

1. Phân loại **dữ liệu nhạy cảm** trong hành trình HTTP request–response: mật khẩu, token, session ID, API key, thông tin cá nhân, dữ liệu tài chính và định danh nội bộ.
2. Phân biệt **URL scheme/host/path/query/fragment**, xác định phần nào được gửi trong HTTP request và phần nào có thể bị ghi trong lịch sử, log, analytics, redirect hoặc `Referer`.
3. Giải thích vì sao HTTPS bảo vệ byte HTTP trên **một chặng TLS** nhưng **không xóa dữ liệu** khỏi access log, proxy, CDN, browser history, cache hoặc application memory.
4. Dùng header `Authorization`, `Cookie`, `Set-Cookie` và các cơ chế xác thực đúng hợp đồng, không vô tình đưa credential vào URL hay thông tin chẩn đoán.
5. Cấu hình cookie với `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` và tuổi thọ phù hợp; hiểu giới hạn của từng thuộc tính.
6. Thiết kế **logging và tracing theo allowlist**: ghi thông tin cần vận hành nhưng tránh raw URL, credential, body, token, query, cookie và thông tin định danh không cần thiết.
7. Ngăn dữ liệu rò qua redirect, `Location`, `Referer`, caching, error responses, monitoring, APM, distributed tracing và các lớp proxy.
8. Viết ví dụ Java `HttpClient` và handler HTTP với kiểm soát URI, redirect và log an toàn; thực hành quan sát bằng `curl` mà không đưa secret thật vào terminal.
9. Xây threat model, phân công trách nhiệm giữ dữ liệu, đặt retention/access policy và kiểm thử các tình huống lộ lọt phổ biến.
10. Hiểu quan hệ giữa bảo mật HTTP với retry/idempotency, authentication/authorization, cache và các phiên bản giao thức.

Bài thuộc chương **Bảo mật HTTP**, module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module giải thích toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; đồng thời luyện phân tích cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa.

> **Nguyên tắc trung tâm:** Dữ liệu nhạy cảm không trở nên an toàn chỉ vì request là `https://` hoặc vì token nằm trong một header thay vì query. Cần kiểm soát **nơi dữ liệu được đặt**, **ai có thể đọc sau khi TLS kết thúc**, **nơi dữ liệu bị ghi lại**, **thời hạn tồn tại** và **quyền truy cập vào bản sao của nó**.

---

## 1. Tình huống mở đầu: “Đã có HTTPS, sao token vẫn lộ?”

Một ứng dụng gửi:

```http
GET /reports/2026?access_token=TOKEN_DEMO_NOT_REAL HTTP/1.1
Host: api.example.test
Accept: application/json
```

qua HTTPS hợp lệ. Dữ liệu trong path và query được mã hóa trên chặng TLS, nhưng access log ở gateway có thể ghi:

```text
2026-11-29 GET /reports/2026?access_token=TOKEN_DEMO_NOT_REAL 200
```

Sau đó log được chuyển vào hệ thống tìm kiếm chung, một nhân viên có quyền xem dashboard có thể nhìn thấy token, hoặc một ticket support sao chép cả dòng log.

Ở đây **TLS không bị phá**. Secret rò rỉ **sau khi request được giải mã tại một endpoint hợp lệ**.

### Chuỗi lan truyền rủi ro

```mermaid
flowchart LR
    C[Client] -- "HTTPS" --> G[API gateway]
    G --> L[Access log có raw URL]
    L --> A[Log aggregation]
    A --> D[Dashboard và alert]
    D --> T[Support ticket / ảnh chụp]
    G --> S[Application]
```

Một giá trị nhạy cảm có thể xuất hiện ở nhiều bản sao độc lập:

- Request mà client đã tạo.
- Browser history hoặc link được copy.
- Reverse proxy access log.
- Application request log.
- Tracing/APM.
- Error report hoặc support ticket.
- Hệ thống backup/retention.

**Bảo vệ phải bắt đầu từ thiết kế payload và logging**, không chỉ từ cấu hình TLS.

## 2. Thế nào là dữ liệu nhạy cảm?

“Nhạy cảm” phụ thuộc ngữ cảnh, quyền riêng tư, mô hình đe dọa và chính sách tổ chức.

| Nhóm | Ví dụ | Rủi ro chính |
| --- | --- | --- |
| **Bí mật xác thực** | Password, bearer token, refresh token, API key | Bị dùng để mạo danh |
| **Định danh phiên** | Session ID, cookie xác thực, CSRF token | Chiếm phiên hoặc phá quy trình bảo vệ |
| **Thông tin cá nhân** | Email, số điện thoại, địa chỉ, mã học viên | Rò riêng tư, liên kết định danh |
| **Thông tin tài chính** | Số tài khoản, dữ liệu thanh toán, giao dịch | Gian lận và rủi ro tuân thủ |
| **Thông tin sức khỏe/sinh trắc** | Hồ sơ bệnh án, dữ liệu y tế | Xâm phạm dữ liệu đặc biệt nhạy cảm |
| **Thông tin nội bộ** | Tenant ID, topology nội bộ, internal URL, khóa tích hợp | Mở rộng bề mặt tấn công |
| **Nội dung có bảo mật** | File bài nộp chưa công bố, tài liệu riêng, ảnh cá nhân | Lộ nội dung, vi phạm phân quyền |
| **Metadata liên kết danh tính** | IP, user agent, trace ID kèm user ID | Theo dõi, liên kết hoạt động |

### Không đồng nhất “có vẻ không bí mật” với “được phép log”

Một ID như `user-42` không phải password, nhưng khi gắn với:

```text
GET /mental-health-records/user-42
```

nó có thể tiết lộ thông tin rất nhạy cảm qua **đường dẫn**, kể cả không có body.

### Nguyên tắc tối thiểu hóa

Trước khi đưa một giá trị vào HTTP message hoặc log, hãy hỏi:

1. Giá trị này có cần thiết cho thao tác không?
2. Có thể thay bằng identifier ngẫu nhiên hoặc route template không?
3. Có cần lưu nó sau khi request kết thúc không?
4. Ai được quyền đọc?
5. Khi bị lộ, có thể thu hồi hoặc giảm quyền không?

## 3. Bản đồ những vị trí dễ chứa dữ liệu nhạy cảm

Một HTTP request có nhiều vị trí:

```http
POST /accounts/42/change-email?debug=false HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
Cookie: session=<redacted>; theme=dark
Content-Type: application/json
X-Request-ID: req-789

{"newEmail":"learner@example.test"}
```

| Vị trí | Dữ liệu có thể xuất hiện | Điều cần kiểm soát |
| --- | --- | --- |
| Scheme/authority | Hostname, port, userinfo URI | Đúng HTTPS và host được phép |
| Path | ID tài nguyên, đôi khi email/token | Route design, log redaction |
| Query | Filter, search term, token nếu thiết kế sai | Tránh secret; log/Referer policy |
| Header xác thực | Bearer, Basic, API key | TLS, không log/forward sai |
| `Cookie` | Session ID, preference, tracking ID | Secure/HttpOnly/SameSite/scope |
| Request body | Mật khẩu mới, PII, tài liệu | Không dump, validation/encryption |
| Response header | `Set-Cookie`, `Location`, debug headers | Không lộ secret, cache policy |
| Response body | Profile, invoice, error details | Authorization, không log bừa |
| Log/trace | Request metadata và value copy | Allowlist, retention, access |

Dữ liệu thường đi qua nhiều tầng, vì thế **một trường được coi là bảo mật trên mạng vẫn có thể bị lộ tại endpoint**.

## 4. Anatomy của URL: đâu là phần đi vào HTTP request?

Ví dụ:

```text
https://api.example.test:443/users/42?expand=progress#section-2
```

| Thành phần | Giá trị | Có trong HTTP request tới origin? |
| --- | --- | --- |
| Scheme | `https` | Quyết định kết nối/TLS; không tự là path |
| Authority | `api.example.test:443` | Dùng định tuyến, `Host`/`:authority` |
| Path | `/users/42` | Có |
| Query | `expand=progress` | Có |
| Fragment | `section-2` | **Không** được gửi trong request target HTTP |

### Fragment là trường hợp thường bị nhầm

`#section-2` do client/browser xử lý và **không được gửi như một phần request target đến server HTTP**.

Nhưng không nên coi fragment là một “kho bí mật an toàn”:

- JavaScript trong trang có thể đọc fragment qua URL/location.
- Browser history/bookmark có thể lưu URL có fragment.
- Client code/analytics có thể chủ động copy fragment sang request khác.
- Extension hoặc phần mềm trên thiết bị có thể truy cập.
- Fragment có thể xuất hiện khi người dùng copy link hoặc gửi ảnh màn hình.

Theo ngữ nghĩa HTTP, `Referer` thông thường không chứa fragment. Nhưng **secret trong fragment vẫn có thể bị client-side code làm lộ**.

## 5. HTTPS mã hóa path và query trên dây, nhưng không che khỏi mọi hệ thống

Một request HTTPS:

```http
GET /search?q=private-topic HTTP/1.1
Host: api.example.test
```

có HTTP request target nằm trong payload được TLS bảo vệ trên kết nối phù hợp. Người quan sát mạng ngoài thường không đọc được path/query chỉ từ packet mã hóa.

Tuy nhiên:

- TLS endpoint thấy path và query ở dạng rõ.
- Reverse proxy có thể ghi raw `request_uri`.
- Application framework có thể log request URL.
- Analytics có thể gửi `location.href`.
- Browser history ghi URL.
- Đường dẫn được chép vào email/chat/ticket.
- Link preview/shortener có thể xử lý URL theo cách riêng.
- `Referer` có thể gửi URL hoặc một phần URL tới đích điều hướng theo policy.

**HTTPS bảo vệ byte khi truyền giữa hai TLS peers; nó không biến URL thành dữ liệu chỉ tồn tại trong bộ nhớ của người dùng.**

## 6. Vì sao không đưa password, bearer token hoặc API key vào query?

Một mẫu nên tránh:

```text
https://api.example.test/export?api_key=SECRET_KEY
```

Vấn đề không chỉ là HTTPS:

1. URL có thể được lưu trong history.
2. Proxy/server access logs thường lưu request target.
3. Metrics labels hoặc tracing có thể lưu full URL.
4. Link được copy có thể phát tán secret.
5. Các cấu hình `Referer` có thể tiết lộ path/query tới trang khác.
6. Một số cache có thể lưu response theo URL.
7. Error message có thể nhắc lại request URI.
8. Secret tồn tại ở nhiều nơi khiến rotation/phản ứng sự cố khó hơn.

### Phương án ưu tiên

- Dùng cơ chế xác thực được API công bố, thường là `Authorization` với HTTPS.
- Nếu một ứng dụng cần signed URL có token trong query (ví dụ tải object), coi URL ấy là **bearer capability**, giảm quyền, thời hạn ngắn, giới hạn scope, bảo vệ log và quản trị việc chia sẻ.
- Không coi “token ở query” an toàn chỉ vì tên biến là `signature` hay `downloadId`.
- Không chuyển secret sang path rồi nghĩ nó sẽ không bị log.

## 7. Query, path và request body: không có vị trí nào miễn nhiễm tuyệt đối

Cùng một giá trị có thể được truyền qua:

```http
GET /users/learner%40example.test HTTP/1.1
Host: api.example.test
```

hoặc:

```http
GET /users?email=learner%40example.test HTTP/1.1
Host: api.example.test
```

hoặc:

```http
POST /users/search HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"email":"learner@example.test"}
```

### Lựa chọn tốt hơn là gì?

- Với hoạt động tra cứu, path/query có thể phù hợp semantics, nhưng **tránh đưa PII trực tiếp vào route** khi có lựa chọn tốt.
- Body `POST` có thể giảm một số rủi ro đặc trưng của URL, nhưng vẫn lộ nếu framework/APM ghi body.
- Tạo API không phải cứ đổi GET thành POST là bảo mật hơn: còn phải xem cache behavior, access control, idempotency, log và retry.
- URI parameter mang **opaque random resource ID** có thể giúp tránh biểu lộ dữ liệu, nhưng ID vẫn phải được authorization theo user/tenant.

### Tránh suy luận quá rộng

Một HTTP method không tự quy định dữ liệu có bị log hay không. Chính sách thu thập và xử lý dữ liệu ở **mọi tầng** mới quyết định.

## 8. `Referer`: vì sao một URL nhạy cảm có thể đi sang request khác?

Giả sử browser hiển thị:

```text
https://app.example.test/recover?token=RESET_TOKEN
```

Trang chứa liên kết ngoài. Khi người dùng điều hướng, browser có thể gửi header `Referer` tới đích theo referrer policy đang áp dụng.

### Referrer policy thay đổi lượng thông tin lộ

| Policy | Hành vi khái niệm |
| --- | --- |
| `no-referrer` | Không gửi `Referer` |
| `origin` | Chỉ gửi origin |
| `strict-origin` | Gửi origin khi mức an toàn cho phép |
| `strict-origin-when-cross-origin` | Có thể gửi full URL trong same-origin, origin khi cross-origin cùng mức an toàn, không gửi downgrade HTTPS→HTTP |
| `same-origin` | Không gửi cross-origin referrer |
| `unsafe-url` | Có thể gửi nhiều thành phần URL kể cả path/query trong những ngữ cảnh cho phép; không nên dùng cho trang nhạy cảm |

Nhiều browser hiện đại có mặc định gần với `strict-origin-when-cross-origin`, nhưng hành vi còn phụ thuộc browser, response policy, HTML attribute và môi trường. **Không dựa vào default để cho phép bí mật nằm trong query.**

### Fragment không nằm trong Referer HTTP thông thường

Trong quá trình sinh referrer, fragment và một số thông tin nhạy cảm như userinfo bị loại theo các quy tắc áp dụng. Tuy nhiên, client-side analytics tự gửi `location.href` có thể bỏ qua lớp bảo vệ referrer policy.

### Header nên cân nhắc

```http
Referrer-Policy: no-referrer
```

cho trang rất nhạy cảm, hoặc policy cân bằng theo mục đích. Đây là **lớp giảm rủi ro**, không phải lý do để đặt reset token dài hạn trong URL.

## 9. Signed URL và link một lần: chấp nhận rủi ro theo hợp đồng

Một số workflow cần một URL có khả năng cấp quyền hạn chế:

```text
https://downloads.example.test/object/abc
    ?signature=<opaque>
    &expires=<timestamp>
```

Ví dụ:

- Tải tệp từ object storage theo signed URL.
- Link xác nhận email hoặc đặt lại mật khẩu.
- Link truy cập một lần vào tài nguyên riêng.

### Điều kiện bảo vệ

1. Dùng HTTPS với certificate validation.
2. Scope tối thiểu: đối tượng và method được phép.
3. Thời hạn ngắn phù hợp.
4. Chống sử dụng lại khi workflow yêu cầu *single use*.
5. Không gắn quyền quá rộng vào URL.
6. Không log raw query hoặc chia sẻ link ngoài phạm vi.
7. Dùng `Referrer-Policy` chặt cho trang có token.
8. Tránh load third-party resources không cần thiết trên trang chứa token.
9. Chỉ hiển thị nội dung nhạy cảm sau khi kiểm tra thêm nếu threat model cần.
10. Có cơ chế thu hồi/rotation hoặc giảm quyền.

### Không có loại “signed URL mặc định an toàn”

Các nhà cung cấp khác nhau có quy tắc canonicalization, signature, expiry và quyền khác nhau. Một URL ký số có thể được chia sẻ lại trong thời gian còn hiệu lực; **chữ ký không ngăn người cầm URL sử dụng theo scope được cấp**.

## 10. Authorization header: đặt credential đúng nơi chưa đủ

Một API thường dùng:

```http
GET /profile HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
Accept: application/json
```

Nếu credential là bearer token, **ai nắm giữ token hợp lệ có thể được server nhận diện theo các điều kiện khác**. Vì thế:

- Chỉ gửi qua HTTPS đúng danh tính host.
- Scope token theo client/audience/permission.
- Có expiry/rotation/revocation phù hợp.
- Không log raw header.
- Không đưa token vào query hay `User-Agent`.
- Không forward tới hostname khác do redirect tùy tiện.
- Không đưa token vào lỗi, stack trace hoặc tracing attribute.

### Kiểm tra trước khi gửi

```text
scheme == https
host ∈ approvedHosts
TLS peer validated
authorizationHeader == expected audience/scope
redirect policy == explicit
logging policy == sanitized
```

Token ở `Authorization` vẫn là **plaintext tại TLS endpoint sau giải mã**. Cần bảo vệ ở server/gateway/log như một secret.

## 11. `Basic` không phải mã hóa mật khẩu

Một HTTP Basic credential có thể có dạng:

```http
Authorization: Basic <base64-username-colon-password>
```

**Base64 là encoding, không phải encryption.** Nếu ai đọc được header, việc giải mã username/password theo định dạng Basic không có độ khó mật mã.

### Khi dùng Basic

- Chỉ dùng theo hợp đồng và TLS được xác thực.
- Không in header ra log.
- Không cho credential vào URL userinfo.
- Không lặp vô hạn request có mật khẩu khi nhận `401`.
- Không đưa Basic credential tới một host mới mà chưa kiểm tra.
- Ưu tiên những cơ chế authentication phù hợp với ứng dụng và threat model.

### URI userinfo là rủi ro

```text
https://user:password@api.example.test/resource
```

Nên tránh. Một số công cụ, browser, history, error handling hoặc telemetry có thể xử lý userinfo ngoài ý muốn, và hỗ trợ tùy client. Sử dụng cấu hình authentication chính thức thay vì nhúng secret vào URL.

## 12. Các header nhạy cảm khác

| Header | Dữ liệu có thể nhạy cảm | Cách xử lý |
| --- | --- | --- |
| `Authorization` | Bearer/Basic/other credentials | Không log; giới hạn forwarding |
| `Proxy-Authorization` | Credential gửi tới proxy | Bảo vệ tại proxy; không gửi nhầm origin |
| `Cookie` | Session ID, tracking ID | Không dump giá trị |
| `Set-Cookie` | Session ID, flags | Log cờ policy nếu cần, không log giá trị |
| `X-API-Key` | API key theo hợp đồng riêng | Coi như secret |
| `X-Auth-Token` | Token custom | Coi như secret |
| `X-CSRF-Token` | CSRF defense token | Tránh ghi giá trị vào log |
| `X-Signature` | Chữ ký của request | Xem scope, replay policy và rủi ro lộ metadata |
| `Referer` | URL trước, có thể chứa query | Cân nhắc chỉ lưu origin hoặc loại bỏ |
| `User-Agent` | Client/device metadata | Có thể nhận diện/khơi lộ môi trường |
| `X-Forwarded-For` | Client IP hoặc chuỗi proxy | Quyền riêng tư + nguồn tin cậy |
| `Baggage` | Trace propagation attributes | Không đưa PII/token vào baggage |

### Trường hợp tên header do API tự đặt

Không có danh sách tên **bí mật duy nhất cho mọi hệ thống**. Một endpoint có thể dùng `X-Session-Secret` hoặc `X-Client-Token`. Logging nên ưu tiên **allowlist những trường được phép** hơn là chỉ blacklist vài tên quen thuộc.

## 13. Ngữ nghĩa HTTP/2 và HTTP/3 không làm header trở nên công khai hơn

HTTP/2 và HTTP/3 mã hóa/gom HTTP fields theo cách framing và header compression khác HTTP/1.1. Nhưng:

- `Authorization` vẫn là credential nhạy cảm.
- `Cookie` vẫn cần bảo vệ.
- `:path` có thể chứa query.
- `:authority` định danh target của HTTP request.
- Compression không phải encryption.
- Khi dùng HTTPS, TLS/QUIC bảo vệ dữ liệu trên hop tương ứng.

### Đừng dùng HPACK/QPACK làm lý do bỏ log redaction

Header compression chỉ giúp biểu diễn thông điệp hiệu quả; nó không thay đổi dữ liệu nào được phép lưu ở access log sau khi proxy/server giải mã.

### Metadata còn lộ ngoài TLS

IP, port, timing, kích thước traffic và một số DNS/SNI metadata có thể bị quan sát tùy cách triển khai. HSTS, TLS 1.3 và HTTP/3 **không thay thế** việc giảm dữ liệu nhạy cảm ở ứng dụng.

## 14. Cookie là gì và vì sao session cookie đặc biệt quan trọng?

Server có thể trả:

```http
HTTP/1.1 200 OK
Set-Cookie: session=<opaque-random>; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"signedIn":true}
```

Browser quản lý cookie theo các thuộc tính, sau đó có thể gửi:

```http
GET /profile HTTP/1.1
Host: app.example.test
Cookie: session=<opaque-random>
```

Nếu `session` là một **bearer session identifier**, ai chiếm được giá trị hợp lệ có thể mạo danh phiên theo chính sách server.

### Cookie không chỉ chứa preference

- Session ID.
- CSRF token trong một số thiết kế.
- Tùy chọn ngôn ngữ/giao diện.
- Identifier analytics.
- A/B test assignment.
- Dữ liệu ứng dụng mã hóa hoặc ký số theo contract.

**Không log toàn bộ `Cookie` chỉ vì phần lớn cookie có vẻ vô hại.**

## 15. `Secure`: cookie chỉ đi qua secure transport theo browser policy

Ví dụ:

```http
Set-Cookie: session=<opaque>; Path=/; Secure; HttpOnly
```

Thuộc tính `Secure` yêu cầu browser chỉ gửi cookie qua kênh được coi là bảo mật theo quy tắc cookie/user agent.

### Cần nhớ

- `Secure` giúp tránh cookie bị gửi qua HTTP cleartext trong điều kiện thông thường.
- HSTS **không thay thế** `Secure`.
- Browser có một số xử lý đặc biệt với `localhost`/môi trường phát triển; không suy từ đó ra production.
- `Secure` không ngăn script độc hại thực hiện các request từ một origin bị XSS.
- `Secure` không mã hóa giá trị cookie **khi nó được lưu** trong cookie jar.

### Hành động đúng

Đối với session cookie sản xuất, dùng HTTPS, `Secure`, session lifecycle và kiểm soát origin/domain. Không thử “chữa lỗi cookie không gửi” bằng cách bỏ `Secure` trên production.

## 16. `HttpOnly` và giới hạn của nó

```http
Set-Cookie: session=<opaque>; HttpOnly; Secure; Path=/
```

`HttpOnly` khiến các API JavaScript như `document.cookie` không đọc trực tiếp cookie ấy trong những browser tuân thủ.

### Nhưng không phải chống XSS tuyệt đối

Script độc hại chạy cùng origin vẫn có thể:

- Gửi request được browser đính cookie theo các chính sách liên quan.
- Đọc dữ liệu DOM mà script có quyền đọc.
- Lấy response API same-origin nếu không có ràng buộc bổ sung.
- Thay giao diện hoặc thao tác của người dùng.
- Exfiltrate dữ liệu khác mà script truy cập được.

Vì vậy `HttpOnly` giảm **nguy cơ lấy trộm chính giá trị session cookie qua JavaScript**, chứ không khiến XSS trở nên vô hại.

### Token trong local storage và cookie

Các lựa chọn lưu token trên browser có trade-off khác nhau về XSS, CSRF, vòng đời và cách gửi tự động. Không có một quy tắc “mọi token luôn phải vào localStorage” hay “mọi token vào cookie là hết rủi ro”. Chọn theo kiến trúc và threat model.

## 17. `SameSite`: giới hạn bối cảnh gửi cookie

Ba giá trị thường gặp:

| Thuộc tính | Ý nghĩa tổng quát | Lưu ý |
| --- | --- | --- |
| `SameSite=Strict` | Chặt hơn với các ngữ cảnh cross-site | Có thể ảnh hưởng điều hướng hợp lệ |
| `SameSite=Lax` | Hỗ trợ một số điều hướng top-level an toàn | Không thay CSRF defense hoàn chỉnh |
| `SameSite=None` | Cho phép những trường hợp cross-site phù hợp | Thường yêu cầu `Secure` trong browser hiện đại |

### “Site” không đồng nghĩa “origin”

Một origin gồm **scheme + host + port**. Khái niệm site trong cookie thường dựa trên scheme và registrable domain theo chính sách hiện đại; các subdomain có thể cùng site nhưng khác origin.

### SameSite không phải authorization

Nếu user A và user B dùng cùng ứng dụng, SameSite không ngăn user A truy cập URL của user B khi server thiếu object-level authorization.

### CSRF vẫn cần thiết?

Với action thay đổi trạng thái, có thể cần CSRF token, kiểm tra `Origin`/`Referer` phù hợp, safe method semantics và chính sách cookie. `SameSite` là một lớp giảm rủi ro trong defense in depth.

## 18. `Domain`, host-only cookie và phạm vi chia sẻ giữa subdomain

Ví dụ:

```http
Set-Cookie: session=<opaque>; Secure; HttpOnly; Path=/
```

Khi **không có `Domain`**, cookie thường là **host-only**, được gắn với host đã đặt.

Nếu dùng:

```http
Set-Cookie: session=<opaque>; Domain=example.test; Path=/; Secure; HttpOnly
```

cookie có thể được gửi tới những subdomain phù hợp theo quy tắc cookie.

### Rủi ro mở rộng phạm vi

- Nhiều subdomain có thể nhận session cookie không cần thiết.
- Một subdomain yếu có thể trở thành đường tấn công.
- Các đội sở hữu subdomain khác nhau có thể vô tình chia sẻ credential.
- Cookie name collision/shadowing có thể tạo hành vi khó đoán.

**Chỉ khai báo `Domain` khi cần chia sẻ cookie xuyên host thực sự.** Nếu không cần, ưu tiên host-only cookie để thu hẹp phạm vi.

### Không đặt `Domain` cho public suffix tùy ý

Trình duyệt áp các quy tắc từ chối cookie trên public suffix/miền không phù hợp. Không nghĩ một site có thể đặt `Domain=com` để nhận cookie toàn Internet.

## 19. `Path` không phải ranh giới bảo mật đủ mạnh

Cookie:

```http
Set-Cookie: session=<opaque>; Path=/admin; Secure; HttpOnly
```

sẽ áp các quy tắc gửi cookie theo path. Nhưng `Path` không nên được dùng như một **cơ chế tách quyền** giữa các ứng dụng không tin cậy trên cùng host.

### Vì sao?

- Nhiều endpoint cùng host có thể tương tác qua trình duyệt và shared origin.
- Script cùng origin có thể gây request vào path khác.
- Cookie scope và name collision có thể phức tạp.
- Server vẫn phải làm authentication/authorization.

**Nếu hai ứng dụng cần trust boundary khác nhau, hãy xem xét host/origin, token scope và chính sách ứng dụng riêng**, không chỉ gắn `Path=/admin`.

## 20. Cookie prefixes giảm lỗi cấu hình

Các prefix được browser hỗ trợ áp ràng buộc bổ sung.

### `__Secure-`

```http
Set-Cookie: __Secure-session=<opaque>; Secure; Path=/; HttpOnly
```

Prefix `__Secure-` yêu cầu điều kiện secure origin và thuộc tính `Secure` theo quy tắc browser hỗ trợ.

### `__Host-`

```http
Set-Cookie: __Host-session=<opaque>; Secure; HttpOnly; Path=/; SameSite=Lax
```

`__Host-` yêu cầu, theo quy tắc cookie prefix tương ứng:

- `Secure`.
- Được đặt từ secure origin.
- `Path=/`.
- **Không có `Domain`**.

Nhờ đó nó giúp giảm rủi ro mở rộng phạm vi cookie sang các host con ngoài ý muốn.

### Prefix không thay cơ chế khác

- Không tự mã hóa cookie value.
- Không xác thực user.
- Không ngăn XSS/CSRF.
- Không chứng minh server có authorization đúng.
- Không ngăn server hoặc proxy ghi `Set-Cookie` vào log.

## 21. Session ID nên là giá trị opaque và có vòng đời rõ ràng

Một session cookie tốt thường chứa một identifier khó đoán, không phải dữ liệu hồ sơ trực tiếp:

```text
session=<random-opaque-value>
```

Server lưu hoặc xác minh state theo một cơ chế được thiết kế an toàn.

### Tránh cookie chứa PII thô

```http
Set-Cookie: user_email=learner@example.test
```

Có thể lộ dữ liệu cá nhân tới những chặng/điểm lưu trữ cookie không cần thiết. Nếu ứng dụng cần preference không nhạy cảm, vẫn phải cân nhắc purpose và retention.

### Vòng đời

- Phát session ID mới ở thời điểm phù hợp (ví dụ sau đăng nhập/quyền thay đổi).
- Invalidate sau logout hoặc sự kiện an ninh.
- Đặt idle/absolute expiry theo chính sách.
- Chặn session fixation và token replay theo threat model.
- Có cơ chế thu hồi/rotation.
- Không log full session ID; nếu cần liên kết chẩn đoán, dùng một correlation reference riêng, không có khả năng xác thực.

## 22. JWT trong cookie/header: payload thường đọc được

Một JWT thông dụng theo compact JWS có các phần base64url:

```text
<encoded-header>.<encoded-payload>.<signature>
```

Nó có thể được **ký**, nhưng payload không mặc định được **mã hóa**.

### Ngộ nhận

```text
JWT dùng Base64URL nên người xem cookie không biết userId/email.
```

Sai. Nếu payload chứa PII, người có token thường có thể giải mã biểu diễn và đọc claims ngay cả khi không có signing key.

### Thiết kế đúng

- Chỉ đặt claims thật sự cần thiết.
- Không nhét password, API key hay dữ liệu bí mật vào claims đọc được.
- Xác minh chữ ký, issuer, audience, expiry và policy.
- Giới hạn độ tuổi, scope và kích thước.
- Nếu cần confidentiality payload, dùng cơ chế mã hóa phù hợp, nhưng vẫn phải xem logging/endpoint.
- Cookie/Authorization chứa JWT vẫn là credential, cần che giá trị khi log.

## 23. `Set-Cookie` trong response log cũng là một đường rò

Nhiều nhóm chỉ nghĩ đến request `Cookie` mà quên response `Set-Cookie`.

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque>; Secure; HttpOnly; Path=/
```

Nếu APM hoặc reverse proxy log **tất cả response headers**, session vừa cấp có thể xuất hiện trong log.

### Chỉ log metadata không chứa secret

Nếu cần kiểm tra cookie policy, có thể ghi:

```json
{
  "cookieName": "__Host-session",
  "secure": true,
  "httpOnly": true,
  "sameSite": "Lax",
  "hasDomain": false
}
```

Không ghi `Set-Cookie` nguyên văn. Với nhiều cookie, làm việc trên mô hình parser an toàn theo từng header field, tránh split đơn giản làm hỏng giá trị/thuộc tính.

### Nếu vẫn cần điều tra session

Dùng session record reference hoặc token fingerprint được tạo có kiểm soát và không có khả năng xác thực, hạn chế access/retention. **Không lưu SHA-256 của một password ngắn rồi coi là ẩn danh**, vì giá trị có entropy thấp có thể bị dò.

## 24. Header `Location` có thể làm lộ dữ liệu qua redirect

Ví dụ nên tránh:

```http
HTTP/1.1 302 Found
Location: https://external.example.test/finish?token=SECRET_TOKEN
```

Dù response ban đầu đi qua HTTPS:

- Browser sẽ điều hướng tới URL mới và có thể ghi history.
- Destination server nhận query token.
- Log của destination có thể ghi nguyên URL.
- Link có thể bị sao chép/chia sẻ.
- Nếu target không được tin cậy, credential có thể lộ.

### Redirect sang hostname khác

Client cần đánh giá:

1. Scheme của `Location` có phải HTTPS không?
2. Host có nằm trong danh sách tin cậy không?
3. Có cần gửi `Authorization`/`Cookie` sang đích mới không? **Mặc định không tự cấp quyền**.
4. Status `301`/`302`/`303` hay `307`/`308` có làm thay đổi method/body không?
5. URL có đưa sensitive parameters vào `Location` không?
6. Có giới hạn số redirect và deadline không?

### Không tự “giữ token bằng cách thêm vào URL mới”

Nếu cần duy trì authentication qua redirect, dùng flow được thiết kế chuyên biệt: audience/scoped credential, short-lived one-time code, PKCE/state khi áp dụng, hoặc giữ request tại cùng trust boundary; không tự nối bearer token vào query.

## 25. Authorization header trong redirect: nơi rất dễ vượt ranh giới tin cậy

Một client gửi:

```http
GET /download HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
```

Server trả:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://files.other-example.test/resource
```

Nếu client tự gửi lại `Authorization` nguyên vẹn sang host mới, **token của API cũ có thể tới một hệ thống không được phép nhận nó**.

### Quy tắc an toàn

- Xét lại **origin và audience** khi redirect.
- Không tin rằng target được ủy quyền chỉ vì URL do server ban đầu trả.
- Với `307`/`308`, body được giữ khi follow nên còn rủi ro gửi dữ liệu nhạy cảm.
- Không tự follow HTTPS→HTTP downgrade với credential/body nhạy cảm.
- Dùng allowlist rõ ràng hoặc redirect policy có kiểm soát.
- Test hành vi của HTTP client/SDK cụ thể; không giả định mọi thư viện xử lý giống nhau.

**Một server hợp lệ có thể bị khai thác open redirect.** Vì vậy cả client và server đều cần kiểm soát destination.

## 26. Request body và response body: dữ liệu không ở URL vẫn có thể bị lộ

Body thường chứa dữ liệu nhạy cảm:

```http
POST /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"email":"learner@example.test","phone":"+84000000000"}
```

Các rủi ro thường gặp:

- Debug middleware in raw JSON.
- APM capture request/response body.
- Error handler gửi lại input trong response.
- Upload multipart bị lưu tạm không có access control.
- Proxy buffer tệp xuống đĩa.
- Trace span attribute ghi payload.
- Test fixture lẫn credential production.
- Dead-letter queue chứa cả original message.
- Crash dump chứa body trong memory.

### “POST body không nằm trong history” là nhận xét chưa đủ

Body có thể ít xuất hiện trong browser URL history hơn query, nhưng **nhiều hệ thống ở backend có thể ghi nó**. Vì vậy vẫn cần data minimization, logging allowlist, encryption-at-rest theo threat model và kiểm soát retention.

## 27. Multipart/form-data và file upload

Một request:

```http
POST /attachments HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=EXAMPLE

--EXAMPLE
Content-Disposition: form-data; name="document"; filename="medical-record.pdf"
Content-Type: application/pdf

...binary content...
--EXAMPLE--
```

Đặc biệt chú ý:

- `filename` có thể tiết lộ loại hồ sơ.
- Metadata và tên field có thể nhạy cảm.
- Nội dung file thường rất nhạy cảm.
- Gateway có thể buffer body xuống storage tạm.
- Antivirus/scanning service có thể có thêm bản sao.
- Error logs có thể in tên file/part.
- Retention cần bao gồm storage tạm và quarantine.
- Không đưa raw multipart body vào structured logging.

### Ghi log phù hợp

```json
{
  "route": "POST /attachments",
  "contentType": "multipart/form-data",
  "sizeBucket": "1-10MB",
  "result": "accepted",
  "requestId": "req-123"
}
```

Cần cân nhắc cả metadata: size/content type và sự kiện upload đôi khi cũng là thông tin nhạy cảm tùy ngữ cảnh.

## 28. `Cache-Control` và nguy cơ lưu dữ liệu cá nhân

Một response hồ sơ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"email":"learner@example.test"}
```

### Hiểu đúng các chỉ thị

| Chỉ thị | Tác dụng khái niệm |
| --- | --- |
| `no-store` | Yêu cầu các cache tuân thủ không lưu request/response phù hợp |
| `private` | Chỉ cho private cache lưu; shared cache không được lưu response theo quy tắc |
| `no-cache` | Cho phép lưu nhưng phải revalidate trước khi sử dụng trong bối cảnh áp dụng |
| `max-age` | Điều khiển thời gian fresh của representation |
| `public` | Cho phép lưu trong shared cache trong những điều kiện phù hợp |

### `no-store` không phải lệnh xóa mọi bản sao

Nó không tự động xóa:

- Access logs.
- Application logs.
- Screenshot.
- APM traces.
- Browser memory.
- Database records.
- Files do code ứng dụng tự ghi.
- Bản sao đã được một hệ thống khác xử lý ngoài HTTP cache.

### Response có `Set-Cookie` hoặc `Authorization` cần đánh giá cache

HTTP caching có các quy tắc riêng cho response của request có `Authorization` và việc chia sẻ giữa caches. Không suy “có auth header nên mọi proxy không bao giờ cache”; cấu hình `Cache-Control`, Vary, CDN policy và personalization phải được kiểm tra thực tế.

## 29. `Vary` và cache key không thay thế kiểm tra quyền

Một API có thể trả dữ liệu theo ngôn ngữ:

```http
Vary: Accept-Language
```

Hoặc theo một request header khác theo hợp đồng.

### Rủi ro

Nếu shared cache dùng **khóa quá rộng** và trả response cá nhân hóa của user A cho user B, dữ liệu lộ dù cả hai dùng HTTPS.

### Những điều phải kiểm tra

- Response có cá nhân hóa không?
- Shared cache có được phép lưu không?
- Authenticated responses có policy đúng không?
- Cache key có phụ thuộc tenant/user khi được phép cache không?
- CDN có bỏ cookie/authorization khi tính cache key không?
- Có `Vary` phù hợp với representation negotiation không?
- Cache purge và invalidation có đi đúng scope không?

Không xem `Vary: Cookie` là phương án thay thế đơn giản cho `private`/`no-store` và authorization; một cookie string dài còn gây cardinality và side effect khó quản lý.

## 30. Access log: raw request URI là nguồn rò phổ biến

Một access log mặc định có thể ghi:

```text
203.0.113.7 - - [time] "GET /recover?token=RESET_TOKEN HTTP/1.1" 200
```

Trong hệ thống học tập, các path/query còn có thể chứa user ID, email, mã lớp, từ khóa tìm kiếm hoặc object ID.

### Logging tối thiểu, có cấu trúc

Thay vì:

```json
{
  "url": "/recover?token=RESET_TOKEN",
  "headers": "ALL_HEADERS",
  "body": "RAW_BODY"
}
```

hãy cân nhắc:

```json
{
  "method": "GET",
  "routeTemplate": "/recover",
  "status": 200,
  "durationMs": 27,
  "requestId": "req-123",
  "authPresent": false
}
```

### Ghi route template, không ghi path có PII

```text
GET /users/42/medical-records
```

có thể được ghi dưới dạng:

```text
GET /users/{userId}/medical-records
```

Nhưng ngay cả **tên route** có thể tiết lộ loại hoạt động nhạy cảm khi ghép với user ID; phải giới hạn quyền truy cập log.

## 31. Allowlist logging tốt hơn blacklist logging

Một blacklist có thể:

```text
redact Authorization
redact Cookie
redact Password
```

nhưng bỏ sót:

- `X-API-Key`.
- `X-Session-Token`.
- `X-Client-Secret`.
- `X-Forwarded-User`.
- Query `reset_code`.
- Header nội bộ không có tên quen thuộc.
- Token nằm trong một field JSON mới.

### Allowlist logging

Thay vì ghi mọi field rồi cố lọc, định nghĩa **chính xác trường nào được ghi**:

```text
Allowed:
    timestamp
    method
    routeTemplate
    status
    durationBucket
    traceId được tạo theo policy
    errorCode được chuẩn hóa
    requestSizeBucket

Not allowed by default:
    raw URL
    raw query
    arbitrary headers
    Cookie / Set-Cookie
    Authorization
    body
    multipart filename
    unvalidated baggage
    raw exception message
```

### Logging thực tế có thể cần dữ liệu thêm

Nếu điều tra gian lận hoặc audit cần trường cụ thể, dùng một pipeline chuyên biệt với justification, access/retention và redaction riêng. Không nới tất cả request logs chỉ vì một trường hợp hiếm cần điều tra.

## 32. Redaction, masking, tokenization và hashing khác nhau

| Kỹ thuật | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Redaction** | Loại bỏ giá trị nhạy cảm | Ví dụ `Authorization: [REDACTED]` |
| **Masking** | Che một phần | Có thể còn khả năng nhận diện |
| **Tokenization** | Thay bằng token tham chiếu quản trị riêng | Token map cũng phải được bảo vệ |
| **Hashing** | Hàm băm một chiều theo thuật toán | Không bảo đảm ẩn danh với input entropy thấp |
| **HMAC/pseudonymous ID** | Định danh có khóa để liên kết theo policy | Key/retention và khả năng liên kết vẫn cần quản trị |
| **Aggregation** | Chỉ lưu số liệu tổng hợp | Phải xem nhóm nhỏ/rare events có gây nhận diện không |

### Tại sao băm email trực tiếp chưa chắc an toàn?

Email thường có không gian đoán tương đối dễ. Một hash không có bí mật có thể bị kiểm tra bằng dictionary các email ứng viên.

### Tại sao chỉ che 4 ký tự cuối có thể không đủ?

Tùy loại dữ liệu, bốn ký tự cuối vẫn có thể dùng kết hợp với thông tin khác để nhận diện. Mức masking phù hợp phụ thuộc mục đích và threat model.

**“Không còn thấy plaintext” không đồng nghĩa dữ liệu đã được ẩn danh hoàn toàn.**

## 33. Redact tại nguồn, trước khi gửi tới log sink

Một kiến trúc log:

```mermaid
flowchart LR
    R[HTTP Request] --> A[Application]
    A --> F[Sanitize theo allowlist]
    F --> L[Structured log]
    L --> P[Collector]
    P --> D[Log storage/dashboard]
    A --> M[Metrics có nhãn giới hạn]
```

### Vì sao redact càng sớm càng tốt?

Nếu raw secret đã được ghi vào log agent rồi mới redact ở dashboard:

- Collector có thể đã lưu bản gốc.
- Bản gốc có thể đi qua queue.
- Trace export đã gửi ra ngoài.
- Backup của log chứa secret.
- Người có quyền vào tầng trước redaction vẫn đọc được.

### Trách nhiệm từng nơi

- **Client:** không log token/URL nhạy cảm và không nhúng secret vào URI.
- **Gateway:** không ghi raw query/headers.
- **Application:** log event fields đã chuẩn hóa.
- **Collector:** áp thêm defense-in-depth filters.
- **Storage/dashboard:** RBAC, audit, retention, encryption.
- **Support:** không chép raw traffic vào ticket.

Không nên dựa duy nhất vào một bộ lọc cuối pipeline.

## 34. Error response không được phản chiếu secret

Một ví dụ sai:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": "Invalid API key SECRET_KEY in /export?api_key=SECRET_KEY"
}
```

Response lỗi có thể bị:

- Client log.
- Gateway cache sai chính sách.
- User chụp màn hình.
- Support ticket ghi nguyên.
- Monitoring thu thập.

### Error response phù hợp hơn

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "instance": "/problems/req-123"
}
```

`instance` ở đây là một reference **không chứa credential**. Nếu cần thông tin nội bộ, lưu mã lỗi/request reference và dùng logging sanitizer để hỗ trợ truy vết.

### Không lộ chi tiết xác thực trong 401/403

Không nên gửi raw token, thông tin người dùng khác hoặc stack trace qua error body. Vẫn có thể dùng `WWW-Authenticate` theo giao thức, nhưng các giá trị chi tiết phải được xem xét để không tiết lộ secrets.

## 35. Logs, APM và distributed tracing: mỗi công cụ có thể sao chép dữ liệu

Một request đi qua:

```text
Browser -> CDN -> Gateway -> Service A -> Service B -> DB
                   |         |            |
                 logs      APM spans    tracing attributes
```

Các công cụ observability có thể thu:

- Full URL path/query.
- HTTP request/response headers.
- HTTP body.
- DB statement và parameters.
- `User-Agent`, IP, tenant ID.
- Exception message/stack.
- Tracing baggage.
- Message queue payload.

### Cách thiết kế an toàn

1. Không đính raw token hoặc email vào span name.
2. Dùng route template trong tên span, không dùng `/users/42`.
3. Chỉ thêm attributes đã đánh giá và redact.
4. Không truyền PII/credential trong `baggage`.
5. Không gắn user ID thô làm metric label khi không cần thiết.
6. Tránh độ lớn/cardinality không giới hạn từ query/path.
7. Giới hạn retention và quyền truy cập logs/traces riêng.
8. Kiểm tra collector/exporter khi đổi instrumentation library.

### Trace ID không phải session token

Trace ID giúp liên kết các bước chẩn đoán; **không dùng nó để cấp quyền truy cập dữ liệu** và không coi trace ID do client gửi là nguồn đáng tin cậy cho authorization.

## 36. HTTP request ID và correlation ID: hữu ích nhưng cần thiết kế

Một gateway có thể thêm:

```http
X-Request-ID: req-2f9a
```

Và log:

```json
{
  "requestId": "req-2f9a",
  "routeTemplate": "/users/{userId}",
  "status": 200
}
```

### Những nguyên tắc

- Correlation ID nên không chứa email, số điện thoại hoặc token.
- Nếu client gửi ID tự do, validate độ dài/format trước khi ghi.
- Không cho ID không tin cậy gây log injection hoặc oversize.
- Có thể tạo ID nội bộ mới ở trust boundary.
- Dùng `traceparent` theo tiêu chuẩn tracing khi phù hợp, nhưng không lấy giá trị làm bằng chứng danh tính user.
- Nếu cần liên kết tới user, dùng khóa tham chiếu đã được bảo vệ theo chính sách riêng.

### Không nhúng credential vào trace

```text
traceId = "user@example.test|BearerToken"
```

là anti-pattern: trace thường được chia sẻ rộng hơn dữ liệu authentication.

## 37. Log injection: dữ liệu không tin cậy có thể phá cấu trúc log

Một attacker có thể gửi query hoặc header chứa ký tự xuống dòng:

```text
GET /search?q=hello%0AFAKE_ADMIN_LOGIN
```

Nếu logger ghép chuỗi mà không encode đúng, output có thể trông như hai log entries riêng.

### Chống log injection

- Dùng structured logging có JSON encoding đúng.
- Không viết raw request line vào output không escape.
- Giới hạn chiều dài và loại ký tự cho các trường chẩn đoán.
- Không tin `User-Agent`, `Referer`, `X-Request-ID` do client gửi.
- Dùng route template thay raw path.
- Không dùng input của user để quyết định severity hoặc audit identity.

### Bảo mật không chỉ là che token

Log integrity quan trọng cho incident response. Kẻ tấn công gây giả log có thể che dấu hành vi hoặc đánh lừa vận hành ngay cả khi không lấy được secret.

## 38. Reverse proxy và CDN: ranh giới TLS termination

```mermaid
flowchart LR
    C[Client] -- "TLS 1" --> E[CDN/Edge]
    E -- "TLS 2 hoặc HTTP" --> G[Gateway]
    G -- "TLS 3 hoặc HTTP" --> A[App]
    E --> EL[Edge logs]
    G --> GL[Gateway logs]
    A --> AL[Application logs]
```

### Những điều cần hiểu

- TLS bảo vệ payload **trên mỗi hop có TLS đúng**.
- CDN/gateway khi terminate TLS có thể đọc full HTTP request.
- Edge access logs có thể lưu query, cookie, user agent.
- Service mesh/mTLS bảo vệ kết nối giữa workloads nhưng không tự xóa plaintext ở service.
- HTTP nội bộ không tự an toàn chỉ vì “trong VPC”.
- Nếu proxy log request body để debug, nó có thể tạo bản sao bí mật trước khi application kịp redact.

### Chính sách mỗi hop

| Hop/thành phần | Câu hỏi bảo mật |
| --- | --- |
| Client → Edge | Certificate đúng? URL/query có secret không? |
| Edge → Gateway | TLS và peer verification có phù hợp threat model không? |
| Gateway | Có lọc raw URI/header/body trước log không? |
| Application | Có redaction lỗi/stack và tenant authorization không? |
| Queue/DB | Payload được lưu trong bao lâu, ai đọc được? |
| Telemetry | Collector có nhận token hoặc body không? |

Hãy vẽ chính xác đường đi thay vì chỉ nói “request dùng HTTPS”.

## 39. `Forwarded` / `X-Forwarded-*` cũng có dữ liệu nhạy cảm

Một request qua proxy có thể chứa:

```http
Forwarded: for=203.0.113.7;proto=https;host=api.example.test
X-Forwarded-For: 203.0.113.7
X-Forwarded-Proto: https
```

`X-Forwarded-For` có thể chứa địa chỉ IP liên quan người dùng; IP có thể là dữ liệu cá nhân/định danh tùy ngữ cảnh.

### Hai bài toán tách biệt

1. **Trust:** Client ngoài Internet có thể tự đặt forwarded headers giả. Chỉ tin các giá trị do proxy tin cậy quản lý.
2. **Privacy:** Dù IP thật, không phải mọi dashboard/nhân viên đều cần xem địa chỉ IP đầy đủ và lưu vô hạn.

### Cách giảm rủi ro

- Strip/overwrite forwarded headers từ nguồn không tin cậy tại edge.
- Chỉ giữ những hop cần thiết.
- Hạn chế/quy định log IP theo mục đích, retention.
- Mask hoặc aggregate IP nếu không cần chính xác.
- Không dùng IP đơn độc làm bằng chứng xác thực user.
- Kiểm tra `X-Forwarded-Host`/scheme trong URL generation để tránh host-header injection và open redirect.

## 40. Retry, idempotency key và log có thể nhân bản dữ liệu nhạy cảm

Một request:

```http
POST /payments HTTP/1.1
Host: api.example.test
Idempotency-Key: payment-op-123
Authorization: Bearer <redacted>
Content-Type: application/json

{"amount":100000,"currency":"VND"}
```

Nếu client/gateway/service mỗi tầng retry, một logical operation có thể xuất hiện ở rất nhiều access logs/traces.

### Hai nguy cơ

- **Traffic/log amplification:** bản sao token/body/URI xuất hiện ở nhiều attempts và nhiều hệ thống.
- **Business effect duplication:** cùng `POST` có thể tạo giao dịch trùng nếu không có idempotency contract.

### Idempotency key có phải secret?

Thông thường key là **operation identifier**, không tự là credential. Tuy nhiên nó có thể cho biết quan hệ giữa các giao dịch hoặc chứa thông tin nhạy cảm nếu ứng dụng tạo key sai (email, số tiền, số tài khoản).

- Dùng key ngẫu nhiên/opaque, scoped và ổn định cho một logical operation.
- Không tạo key chứa PII.
- Hạn chế log nếu có thể liên kết danh tính.
- Không coi key là authorization token.
- Tuân TTL/fingerprint/server dedup.

## 41. Secret có thể rò từ môi trường phát triển và công cụ chẩn đoán

Các kênh ít được chú ý:

- `curl -v` in các request headers trong một số ngữ cảnh.
- `curl --trace` hoặc `--trace-ascii` ghi wire-level data chi tiết, có thể gồm token/body.
- Shell history lưu lệnh có secret literal.
- Process arguments/environment có thể bị lộ theo quyền trên máy.
- IDE HTTP client history và request collection.
- Browser DevTools Network export (HAR) có thể chứa headers/cookies/response bodies.
- HTTP proxy debugging tools lưu bản sao request.
- Screenshot/video bug report.
- CI logs in URL hoặc token.
- Exception message của SDK có kèm URI nguyên vẹn.

### Thực hành

- Dùng credential giả/demo trong tài liệu.
- Không chia sẻ raw HAR/trace mà chưa redact.
- Không copy full `Authorization` vào ticket.
- Dùng secret manager/credential store theo policy.
- Hạn chế command-line token literal.
- Dọn credential khỏi test fixtures/repository và rotate khi lộ.
- Không bật body logging trên production chỉ để debug nhanh mà không có kiểm soát.

## 42. Java `HttpClient`: chặn credential qua HTTP và redirect không rõ đích

Đoạn mã Java 11+ minh họa:

- Chỉ chấp nhận `https://` và host được phép.
- Không cho URI có userinfo.
- Không follow redirect tự động.
- Không in `Authorization`/request URI đầy đủ khi có lỗi.
- Log một route label đã kiểm soát thay raw query.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.Set;

public final class SafeHttpDataClient {
    private static final Set<String> ALLOWED_HOSTS =
        Set.of("api.example.test");

    private static final HttpClient CLIENT =
        HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    static void validateUri(URI uri) {
        String host = uri.getHost();
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || host == null
                || !ALLOWED_HOSTS.contains(
                    host.toLowerCase(Locale.ROOT))) {
            throw new IllegalArgumentException(
                "HTTPS target is not approved");
        }
        if (uri.getRawUserInfo() != null) {
            throw new IllegalArgumentException(
                "Do not put credentials in URI");
        }
        if (uri.getRawFragment() != null) {
            throw new IllegalArgumentException(
                "Fragment should not be used for API URI");
        }
    }

    static HttpResponse<String> getProfile(
            URI uri, String token)
            throws IOException, InterruptedException {
        validateUri(uri);

        if (token == null || token.isBlank()) {
            throw new IllegalArgumentException(
                "Missing API credential");
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + token)
            .GET()
            .build();

        try {
            HttpResponse<String> response = CLIENT.send(
                request, HttpResponse.BodyHandlers.ofString());

            // Chỉ in metadata được duyệt;
            // KHÔNG log response.body(), token, uri.toString().
            System.out.printf(
                "route=/profiles/me method=GET status=%d%n",
                response.statusCode());

            if (response.statusCode() >= 300
                    && response.statusCode() < 400) {
                throw new IOException(
                    "Redirect requires explicit review");
            }
            return response;
        } catch (IOException ex) {
            // Có thể gửi loại lỗi đã phân loại tới telemetry;
            // không dump ex.getMessage() nếu nó có thể chứa URI.
            System.err.println(
                "route=/profiles/me transportError=true");
            throw ex;
        }
    }

    public static void main(String[] args) throws Exception {
        String token = System.getenv("DEMO_API_TOKEN");
        if (token == null || token.isBlank()) {
            System.out.println(
                "Set a test-only credential for a real test endpoint");
            return;
        }

        URI uri = URI.create(
            "https://api.example.test/profiles/me");

        // api.example.test chỉ là host minh họa.
        // Không có server thật được giả định trong bài học.
        getProfile(uri, token);
    }
}
```

### Giới hạn của ví dụ

- Host allowlist và HTTPS scheme không thay TLS certificate validation; Java phải giữ peer verification bình thường.
- Code không có flow refresh token, HTTP status classification, retry budget hoặc CSRF context.
- Không log exception message để tránh lộ URI/headers từ exception của thư viện; trong production cần logger/sanitizer có mã lỗi chuẩn.
- Trả `HttpResponse<String>` về caller nghĩa body vẫn tồn tại trong ứng dụng; caller phải kiểm soát hiển thị/log và retention.
- Không tự follow redirect chỉ là một lựa chọn an toàn để minh họa; production có thể follow có kiểm soát theo hợp đồng.
- Không coi môi trường biến là secret store tuyệt đối; môi trường thực tế cần cơ chế quản lý credential phù hợp.

## 43. Java server: logging theo route template và mã lỗi

Ví dụ Java dùng `com.sun.net.httpserver.HttpServer` cho một **server minh họa local**. Mục tiêu là thể hiện **không log raw URI, query, Authorization, Cookie hoặc body**.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.Executors;

public final class SafeAccessLogDemo {
    static void handleProfile(HttpExchange exchange)
            throws IOException {
        String requestId = UUID.randomUUID().toString();
        String method = exchange.getRequestMethod();

        // Demo không thực hiện authentication thực.
        // Không triển khai endpoint public theo mẫu này.
        int status = "GET".equals(method) ? 200 : 405;

        String body = status == 200
            ? "{\"message\":\"test-only\"}"
            : "{\"error\":\"method_not_allowed\"}";

        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders()
            .set("Content-Type", "application/json; charset=utf-8");
        exchange.getResponseHeaders()
            .set("Cache-Control", "no-store");
        exchange.getResponseHeaders()
            .set("X-Request-ID", requestId);

        long started = System.nanoTime();

        try {
            exchange.sendResponseHeaders(status, bytes.length);
            try (var out = exchange.getResponseBody()) {
                out.write(bytes);
            }
        } finally {
            long elapsedMs =
                (System.nanoTime() - started) / 1_000_000L;

            // Route cố định được code xác định.
            // Tuyệt đối không chèn raw getRequestURI() hoặc
            // requestHeaders.getFirst("Authorization") vào log.
            System.out.printf(
                "requestId=%s route=/profiles/me method=%s"
                + " status=%d durationMs=%d%n",
                requestId,
                "GET".equals(method) ? "GET" : "OTHER",
                status,
                elapsedMs);
            exchange.close();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);

        server.createContext(
            "/profiles/me",
            SafeAccessLogDemo::handleProfile);
        server.setExecutor(Executors.newFixedThreadPool(2));
        server.start();

        System.out.println(
            "Local HTTP demo only, do not expose to Internet.");
    }
}
```

### Phạm vi an toàn

- Server demo chạy **HTTP trên loopback** cho mục đích code minh họa, không xử lý secret thật; production phải có HTTPS/mTLS, auth và access control phù hợp.
- `HttpServer.createContext` có routing đơn giản; cần bảo đảm không vô tình cho path không dự kiến dùng cùng handler trong code thật.
- `X-Request-ID` được tạo mới nội bộ; không dùng raw ID từ bên ngoài làm bằng chứng identity.
- Logger thật nên là structured logger, có giới hạn retention và quyền đọc.
- Phải bảo vệ cả exception logging trong framework/server stack, không chỉ dòng `System.out.printf` do ứng dụng viết.
- Đừng đọc hoặc dump body chỉ để debug.

## 44. `curl` và DevTools: kiểm tra mà không làm rò secret thật

Dùng endpoint giả lập `https://api.example.test` với chứng chỉ hợp lệ của môi trường test. Các lệnh bên dưới chỉ minh họa.

### 44.1. Xem HTTP response headers test

```bash
curl -I \
  https://api.example.test/health
```

`-I` gửi HEAD; server có thể trả behavior khác GET. Không dùng `-I` để suy cookie/body của mọi method.

### 44.2. Kiểm tra redirect mà không có credential

```bash
curl -i \
  --max-redirs 0 \
  https://api.example.test/redirect-test
```

Quan sát `Location` và đảm bảo không có token/query nhạy cảm.

### 44.3. Giới hạn scheme khi follow redirect

```bash
curl -v \
  --location \
  --proto '=https' \
  --proto-redir '=https' \
  --max-redirs 3 \
  https://api.example.test/public-test
```

Lệnh `-v` ở đây chỉ dành cho **public endpoint và dữ liệu test**. Nếu có bearer token hoặc cookie, verbose output có thể chứa header nhạy cảm.

### 44.4. Không dùng trace/verbose với secret thật

```bash
# Rủi ro nếu có secret:
# curl --trace-ascii /tmp/http-debug.txt \
#   -H 'Authorization: Bearer REAL_SECRET' \
#   https://api.example.test/private
```

Không in real token vào terminal, command history hoặc file trace. Nếu cần debug production, dùng telemetry đã redact/allowlist.

### 44.5. DevTools Network / HAR

Trong môi trường test:

- Kiểm tra URL query, `Authorization`, `Cookie`, `Set-Cookie`.
- Kiểm tra `Location` và `Referer` khi redirect.
- Kiểm tra `Cache-Control` cho response riêng tư.
- Kiểm tra JS analytics có gửi full `location.href` không.
- Trước khi chia sẻ HAR, sử dụng cơ chế **sanitize** được kiểm chứng; HAR có thể chứa body và credentials.

## 45. Threat model: dữ liệu nhạy cảm chạy qua nhiều ranh giới

Một hệ thống học tập giả định:

```mermaid
flowchart TD
    U[Browser / Mobile] --> E[Edge CDN]
    E --> G[API Gateway]
    G --> S[Learning Service]
    S --> DB[(Database)]
    E --> EL[(Edge logs)]
    G --> GL[(Gateway logs)]
    S --> AP[(APM / tracing)]
    S --> Q[(Queue)]
    GL --> LO[(Log analytics)]
    AP --> LO
```

### Tài sản

- Session cookie và access token.
- Bài nộp/điểm số của người học.
- Email/số điện thoại/hồ sơ.
- Dữ liệu thanh toán.
- Tài liệu riêng.
- Khóa tích hợp và endpoint nội bộ.

### Rủi ro theo vị trí

| Ranh giới | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| Client | Link, history, DevTools, local storage | Không đặt secret trong URL; bảo vệ credential |
| Browser → Edge | Nghe lén/MITM | HTTPS và certificate validation; HSTS khi phù hợp |
| Edge | Access log raw query/cookie | Allowlist, scrub, RBAC |
| Gateway | Redirect/forward secret sai host | Allowlist target, validate headers |
| App | Body/exception log và BOLA/IDOR | Authorization + logging sanitizer |
| Cache/CDN | Trả dữ liệu A cho B | `private`/`no-store`, cache key review |
| Queue/DB | Lưu payload quá lâu | Access, encryption, retention |
| APM/Tracing | Token/PII trong attributes | Semantic conventions an toàn, filters |
| Support | Copy HAR/screenshot | Secure workflow, redaction, TTL |

**Threat model cho phép chọn kiểm soát theo nơi dữ liệu thật sự xuất hiện**, thay vì dùng một câu “đã bật HTTPS”.

## 46. Chính sách lưu giữ, quyền truy cập và xử lý sự cố

Không phải chỉ “ẩn dữ liệu khi ghi” là xong. Các bản sao có thể tồn tại trong logs và backups lâu sau khi request kết thúc.

### Chính sách cần xác định

- Mục đích thu thập từng trường.
- Chủ sở hữu dữ liệu và hệ thống log.
- Thời hạn giữ.
- Danh sách vai trò có quyền xem/export.
- Cơ chế audit truy cập.
- Cơ chế giảm độ chính xác hoặc aggregate.
- Cách xóa/khôi phục và xử lý backup.
- Quy tắc hỗ trợ điều tra bảo mật.
- Quy trình phát hiện, phân loại và phản ứng khi credential lộ.

### Khi phát hiện token đã vào log

1. Đánh giá loại secret, quyền và phạm vi.
2. **Thu hồi/rotate credential** theo quy trình nếu cần.
3. Ngăn ghi thêm bằng cách sửa logging/source.
4. Hạn chế truy cập tới nơi đã chứa secret.
5. Xem ingestion/export/backup để xác định bản sao.
6. Theo dõi dấu hiệu token bị sử dụng bất thường.
7. Xử lý cleanup/retention theo chính sách và yêu cầu liên quan.
8. Ghi nhận incident và kiểm thử regression.

Không tuyên bố có thể “xóa hoàn toàn khỏi mọi backup ngay lập tức” khi hệ thống không hỗ trợ điều đó.

## 47. Ma trận 50 tình huống kiểm thử

| Ca | Tình huống | Điều cần xác minh |
| --- | --- | --- |
| T1 | Bearer token trong query | Thiết kế từ chối hoặc coi URL như capability được bảo vệ |
| T2 | API key trong path | Không log path raw; tránh thiết kế ấy |
| T3 | Fragment chứa token | Không gửi qua HTTP request target, nhưng không để JS/analytics phát tán |
| T4 | Full URL bị ghi vào access log | Sanitize theo route/query allowlist |
| T5 | Same-origin navigation trên URL có query nhạy cảm | Kiểm soát `Referer` |
| T6 | Cross-origin navigation | Referrer policy phù hợp, không đưa secret vào URL |
| T7 | `Referrer-Policy: no-referrer` | Không gửi Referer theo contract |
| T8 | Signed URL quá hạn | Từ chối truy cập |
| T9 | Signed URL bị copy sang người khác | Giới hạn scope/expiry/revocation |
| T10 | API gửi Basic qua HTTP | Chặn trước khi gửi |
| T11 | Header `Authorization` đi tới gateway | Không log raw value |
| T12 | `Proxy-Authorization` | Không gửi nhầm tới origin |
| T13 | Custom `X-API-Key` | Allowlist logger không ghi value |
| T14 | `Cookie` trên request | Không dump |
| T15 | `Set-Cookie` trên response | Không ghi session ID |
| T16 | Session cookie thiếu `Secure` | Phát hiện trong production |
| T17 | Cookie có `HttpOnly` | JS không đọc cookie qua document.cookie |
| T18 | XSS cùng origin có HttpOnly cookie | Vẫn kiểm thử các tác dụng XSS khác |
| T19 | `SameSite=None` | Có `Secure` và CSRF model phù hợp |
| T20 | Cookie `Domain` quá rộng | Không gửi credential tới host không cần |
| T21 | Cookie không có `Domain` | Host-only theo đúng policy |
| T22 | Cookie `Path=/admin` | Không coi Path là authorization boundary |
| T23 | `__Host-` cookie | Secure, Path=/, không Domain |
| T24 | JWT chứa email claim | Không nghĩ Base64URL là mã hóa |
| T25 | API trả `302 Location` kèm token | Không rò query token |
| T26 | Redirect tới host khác | Không forward bearer tự động |
| T27 | Redirect HTTPS→HTTP | Không gửi credential/body nhạy cảm |
| T28 | `307`/`308` với POST body | Kiểm tra replayability và destination |
| T29 | Response profile có `no-store` | Compliant cache không lưu; log vẫn được kiểm soát riêng |
| T30 | CDN cache của user A trả user B | Cache isolation/authorization đúng |
| T31 | `Vary` thiếu khi content negotiation | Không trộn representation |
| T32 | Body JSON chứa PII | Không capture raw trong logs/APM |
| T33 | Multipart filename nhạy cảm | Không log filename thô |
| T34 | File upload được proxy buffer | Temporary storage/retention bảo vệ |
| T35 | Error response phản chiếu token | Không có secret trong response |
| T36 | Exception message chứa raw URL | Sanitized error telemetry |
| T37 | Log collector nhận raw credential | Redact tại nguồn trước collector |
| T38 | Trace span name dùng `/users/42` | Dùng route template |
| T39 | `baggage` mang email/token | Chặn/sanitize |
| T40 | `X-Request-ID` do client gửi chứa newline | Không log injection |
| T41 | `X-Forwarded-For` chứa IP | Privacy/retention và proxy trust |
| T42 | Client spoof `X-Forwarded-Proto` | Trusted proxy strip/overwrite |
| T43 | HTTP/2 `:path` chứa secret | Không log pseudo-header raw |
| T44 | Retry storm nhiều tầng | Không tạo nhiều bản sao secret trong telemetry |
| T45 | `Idempotency-Key` chứa email | Yêu cầu opaque stable operation key |
| T46 | `curl -v` dùng token thật | Không phát tán trong terminal/ticket |
| T47 | HAR có cookies/Authorization | Sanitize trước chia sẻ |
| T48 | Support screenshot chứa raw URL | Không để token và PII trong URL |
| T49 | Credential lộ trong historical log | Incident rotation + xử lý bản sao |
| T50 | Log analytics RBAC quá rộng | Giới hạn vai trò, audit và retention |

### Các assertion ở nhiều tầng

```text
noSecretsInRequestTargets()
noRawAuthorizationOrCookiesInLogs()
noTokensInLocationOrErrorResponses()
noSensitiveUrlValuesInTracingAttributes()
allSensitiveResponsesHaveReviewedCachePolicy()
redirectsDoNotLeakCredentialsAcrossOrigins()
sessionCookiesHaveExpectedSecurityAttributes()
doesNotTreatJwtPayloadAsEncrypted()
rejectsHttpForCredentialBearingRequests()
logsContainRouteTemplatesNotRawIdentifiers()
logsAndTelemetryRespectRetentionAndAccessPolicy()
```

Các dòng trên là **giả mã mô tả mong đợi kiểm thử**, không phải API của một test framework.

## 48. Checklist code review bảo mật dữ liệu HTTP

### URL và request

- [ ] Không đưa password, access token, refresh token hoặc API key vào URL.
- [ ] Signed URL, nếu cần, có scope và expiry ngắn.
- [ ] Không đặt PII thô trong path nếu có thể dùng ID opaque.
- [ ] Fragment không được hiểu là kho bí mật.
- [ ] Client dùng HTTPS đúng host và TLS certificate validation.
- [ ] Redirect không chuyển credential sang host/scheme không được phép.
- [ ] `Referer` policy được chọn theo mức nhạy cảm của trang.
- [ ] Input/body được validate và không dump vào log.

### Header và cookie

- [ ] `Authorization`/`Proxy-Authorization`/API-key headers không được log.
- [ ] `Cookie` và `Set-Cookie` không được log nguyên văn.
- [ ] Session cookie dùng `Secure`/`HttpOnly`/`SameSite` theo threat model.
- [ ] `Domain`/`Path` được giới hạn và không dùng thay authorization.
- [ ] `__Host-`/`__Secure-` prefix được dùng đúng khi phù hợp.
- [ ] Session identifiers opaque, vòng đời ngắn và có revocation.
- [ ] JWT claims không chứa secret hoặc PII không cần thiết.
- [ ] Forwarded headers chỉ được tin từ proxy quản trị.

### Cache, log và tracing

- [ ] Response riêng tư có cache policy phù hợp.
- [ ] Không log raw query/path/header/body.
- [ ] Dùng route templates và fields allowlist.
- [ ] Error response/exception không phản chiếu secret.
- [ ] Metrics labels không chứa PII và không có cardinality vô hạn.
- [ ] Trace baggage/span attributes không chứa credential.
- [ ] Redaction thực hiện ở nguồn trước exporter/collector.
- [ ] Log storage có RBAC, audit, encryption và retention hợp lý.
- [ ] Quy trình chia sẻ HAR/support ticket có sanitization.
- [ ] Có bài test regression khi thêm SDK/proxy/APM mới.

## 49. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “HTTPS làm URL hoàn toàn bí mật.” | URL path/query trong TLS nhưng còn history/log/Referer/analytics |
| “Query không được mã hóa khi HTTPS.” | Query là một phần HTTP request target được bảo vệ trên TLS hop |
| “Fragment được gửi tới server theo HTTP.” | Fragment không nằm trong request target |
| “Đặt secret trong fragment là hoàn toàn an toàn.” | JS/history/analytics có thể đọc hoặc phát tán |
| “Chuyển token từ query sang path là an toàn.” | Path thường bị access log ghi |
| “POST body không bao giờ bị log.” | Middleware/APM/proxy có thể capture |
| “Authorization là header nên không thể rò.” | TLS endpoint/log có thể đọc |
| “Basic chỉ cần base64 là đủ.” | Base64 không mã hóa |
| “Session cookie có Secure nên không cần TLS validation.” | Phải xác thực đúng server |
| “HttpOnly giải quyết toàn bộ XSS.” | XSS vẫn có thể gây request/tác dụng khác |
| “SameSite tự giải quyết CSRF trong mọi tình huống.” | Cần threat model và CSRF defenses phù hợp |
| “Cookie Path ngăn truy cập trái phép.” | Path chỉ scope cookie, không phải authorization |
| “Cookie Domain rộng luôn tiện hơn.” | Mở rộng exposure tới subdomains |
| “JWT được ký thì payload bí mật.” | JWS payload base64url có thể đọc |
| “Set-Cookie là response nên log được.” | Nó có thể chứa session secret |
| “Referrer-Policy mặc định luôn không lộ query.” | Same-origin và browser settings có thể khác |
| “Signed URL không cần coi là bearer token.” | Người cầm URL có thể sử dụng trong scope/expiry |
| “HTTPS redirect có thể gửi token tới mọi host.” | Redirect crossing trust boundary cần review |
| “Cache-Control no-store xóa logs.” | Chỉ tác động tới compliant HTTP caches |
| “Vary thay authorization.” | Không |
| “Log có hash email là dữ liệu vô danh tuyệt đối.” | Hash entropy thấp có thể bị dò |
| “Blacklist ba tên header là đủ.” | Custom headers/fields dễ bị bỏ sót |
| “Che secret ở dashboard là đủ.” | Collector và log storage có thể đã lưu bản gốc |
| “Trace ID có thể dùng làm auth token.” | Không, ID chỉ phục vụ correlation |
| “Baggage thích hợp để mang token xuyên service.” | Baggage dễ lan sang nhiều hệ thống |
| “X-Forwarded-For luôn là IP thật.” | Header có thể bị giả nếu proxy không quản lý |
| “Log injection chỉ là vấn đề trình bày.” | Có thể ảnh hưởng điều tra/audit |
| “File upload chỉ có body, không có metadata nhạy cảm.” | Filename, content type và part metadata cũng có thể nhạy cảm |
| “Không có duplicate payment nghĩa retry không có rủi ro.” | Request/log có thể bị nhân bản |
| “Bảo mật kết thúc khi request nhận `200`.” | Bản sao có thể còn ở cache/log/backup |

## 50. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Vì sao request HTTPS có token trong query vẫn có rủi ro?

**Câu 2.** Path/query/fragment khác nhau thế nào về việc gửi tới HTTP origin?

**Câu 3.** Có thể coi fragment là nơi an toàn để lưu bearer token dài hạn không? Vì sao?

**Câu 4.** Vì sao chuyển password từ URL sang body không tự giải quyết vấn đề log?

**Câu 5.** `Referer` có thể gửi thông tin nào và `Referrer-Policy: no-referrer` giúp gì?

**Câu 6.** Một signed URL cần những ràng buộc nào để giảm rủi ro?

**Câu 7.** Vì sao `Authorization: Basic ...` không phải mã hóa mật khẩu?

**Câu 8.** Nêu bốn header ngoài `Authorization` có thể chứa dữ liệu nhạy cảm.

**Câu 9.** `Secure`, `HttpOnly` và `SameSite` giải quyết ba nhóm rủi ro nào?

**Câu 10.** Vì sao `HttpOnly` không làm XSS vô hại?

**Câu 11.** `Domain` và host-only cookie khác nhau thế nào về phạm vi gửi?

**Câu 12.** `Path=/admin` có đủ để tách quyền giữa hai ứng dụng không?

**Câu 13.** Cookie prefix `__Host-` đòi những điều kiện gì?

**Câu 14.** Vì sao một JWS JWT được ký vẫn có thể làm lộ email trong payload?

**Câu 15.** Log `Set-Cookie` có thể nguy hiểm như log `Cookie` không?

**Câu 16.** Khi redirect sang hostname mới, phải đánh giá điều gì trước khi chuyển token?

**Câu 17.** `307` và `308` liên quan thế nào đến body nhạy cảm?

**Câu 18.** Phân biệt `private`, `no-store`, `no-cache` trong HTTP caching.

**Câu 19.** `Cache-Control: no-store` có xóa access log và APM trace không?

**Câu 20.** Vì sao `Vary` không thay authorization trong shared cache?

**Câu 21.** Allowlist logging an toàn hơn blacklist ở điểm nào?

**Câu 22.** Tại sao hash thô email có thể vẫn cho phép nhận diện?

**Câu 23.** Vì sao cần redact trước log collector chứ không chỉ tại dashboard?

**Câu 24.** Một error response trả raw URL chứa token nguy hiểm như thế nào?

**Câu 25.** Vì sao không nên đưa PII hoặc bearer token vào tracing `baggage`?

**Câu 26.** `X-Request-ID` do client tự đặt cần kiểm tra điều gì?

**Câu 27.** Gateway và service đều dùng HTTPS/mTLS, vì sao APM vẫn có thể đọc token?

**Câu 28.** `curl -v`/`--trace-ascii` và HAR có thể gây lộ gì?

**Câu 29.** Một `POST /payments` bị retry nhiều tầng; nêu hai loại amplification cần phòng tránh.

**Câu 30.** Nêu sáu bước cơ bản khi phát hiện access token xuất hiện trong historical logs.

### Gợi ý trả lời

1. Vì URL có thể vào history, access logs, tracing, link sharing và referrer theo policy dù HTTP payload được TLS bảo vệ trên dây.
2. Path/query nằm trong request target; fragment không được gửi tới HTTP origin theo cách thông thường.
3. Không; script, history, extensions và analytics có thể đọc hoặc truyền lại.
4. Body vẫn có thể được middleware, APM, error handler hoặc proxy capture.
5. Referer chứa thông tin trang nguồn theo policy; `no-referrer` ngăn gửi header referrer.
6. HTTPS, scope tối thiểu, TTL ngắn, single-use khi cần, không log raw query, giảm chia sẻ, có revocation.
7. Basic chỉ mã hóa biểu diễn username/password bằng Base64, dễ giải mã.
8. Ví dụ `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, `X-CSRF-Token`, `Referer`.
9. Secure giới hạn gửi qua secure transport; HttpOnly hạn chế JS đọc; SameSite điều chỉnh gửi cookie cross-site.
10. Script XSS vẫn có thể thực hiện request và đọc dữ liệu mà script có quyền.
11. Không có Domain thường chỉ gửi cho host đặt; Domain phù hợp có thể tới subdomains.
12. Không; Path là scope cookie, còn quyền cần authz và ranh giới ứng dụng/origin.
13. Secure, secure origin, Path=/ và không có Domain theo quy tắc prefix.
14. JWS signature bảo vệ toàn vẹn/xác thực, không mặc định mã hóa payload base64url.
15. Có; `Set-Cookie` có thể chứa giá trị session vừa cấp.
16. Scheme, host allowlist, audience/scope, credential forwarding, TLS validation, method/body.
17. Chúng giữ method và body khi follow, nên có thể gửi lại dữ liệu tới target khác.
18. Private hạn chế shared cache; no-store yêu cầu không lưu; no-cache cho phép lưu nhưng yêu cầu revalidation theo ngữ nghĩa.
19. Không; no-store không phải cơ chế xóa logs/traces/backup.
20. Cache key không phải authorization; response cần phân vùng phù hợp và kiểm tra quyền.
21. Chỉ ghi những field được duyệt, không phụ thuộc biết hết tên secret mới.
22. Email có entropy/không gian đoán hữu hạn, hash có thể bị thử với dictionary.
23. Vì raw logs có thể đã được gửi/lưu qua exporter/collector trước khi dashboard che.
24. Client, support và cache/log ở nhiều tầng có thể sao chép token.
25. Baggage lan truyền xuyên dịch vụ và thường được telemetry ghi/forward.
26. Độ dài, ký tự, format, uniqueness/trust boundary, chống log injection và không dùng làm auth.
27. Từng TLS endpoint giải mã HTTP; APM instrument ở endpoint có thể capture plaintext.
28. Credentials, cookies, URL query, headers, body và response riêng tư.
29. Traffic/log amplification và duplicate business effects; cần retry budget, idempotency và data minimization.
30. Ví dụ: xác định secret/scope, rotate/revoke, sửa logging nguồn, giới hạn truy cập logs, điều tra các bản sao/export, giám sát misuse và cleanup theo policy.

## Ghi nhớ

- **HTTPS bảo vệ payload trong một kết nối TLS, không bảo vệ tự động browser history, URL được copy, gateway logs, APM, support tickets hay backup.**
- **Không đặt password, bearer token, API key vào path/query.** Signed URLs là trường hợp đặc biệt phải được coi như bearer capabilities có scope/expiry chặt.
- **Fragment không đi vào HTTP request target**, nhưng vẫn có thể bị JavaScript, history hoặc analytics làm lộ.
- **Authorization, Cookie và Set-Cookie đều có thể chứa credential**; không log nguyên văn. Basic dùng Base64, JWT JWS payload thường đọc được.
- **Cookie `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` và prefix giải quyết những rủi ro khác nhau**; không thay authentication/authorization, chống XSS/CSRF hay kiểm soát session lifecycle.
- **Redirect/Location và Referer tạo thêm đường truyền dữ liệu**; hạn chế đích, scheme, forwarding credential và thông tin trong URL.
- **`Cache-Control: no-store` không xóa logs.** Cache, tracing, log và storage có chính sách bảo vệ riêng.
- **Ghi log theo allowlist và route template**; redaction nên thực hiện tại nguồn trước khi exporter/collector nhận dữ liệu.
- **API gateway/CDN/TLS termination là những nơi có quyền nhìn thấy HTTP plaintext** và phải được đánh giá theo trust boundary.
- **Retry có thể nhân số bản sao secret trong telemetry**; idempotency bảo vệ nghiệp vụ nhưng không loại bỏ rủi ro lưu thông tin.
- **Logs/traces/HAR/terminal là tài sản nhạy cảm**, cần RBAC, audit, retention, encryption và quy trình xử lý khi secret lộ.

Khi đọc hoặc thiết kế một HTTP request, hãy theo dấu giá trị nhạy cảm **từ client → URL/header/cookie/body → TLS endpoint → gateway/service → cache/log/trace → support/backup**. Ở mỗi điểm, xác định **ai có thể đọc**, **vì sao cần lưu**, **lưu trong bao lâu** và **có cách tránh lưu giá trị gốc hay không**. Đó là cách bảo vệ dữ liệu nhạy cảm xuyên suốt hành trình HTTP request–response.
