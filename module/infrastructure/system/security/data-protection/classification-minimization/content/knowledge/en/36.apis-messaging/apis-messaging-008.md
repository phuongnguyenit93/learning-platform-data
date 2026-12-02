# Header minimization — Tối thiểu hóa dữ liệu trong HTTP và message headers

## 1. Header minimization là gì?

**Header minimization** là nguyên tắc **chỉ tạo, chấp nhận, truyền, sử dụng, ghi log và lưu những header thực sự cần cho một mục đích xử lý đã xác định**. Điều này áp dụng cho HTTP request/response headers, metadata ở API gateway/reverse proxy, headers trong message broker và các context được truyền tự động giữa microservices.

Header là metadata nhưng không đồng nghĩa “không phải dữ liệu cá nhân”. `Authorization` có thể mang credential; `Cookie` mang session identifier; `X-Forwarded-For` có IP; `Referer` có URL/query; `baggage` có custom tracing values; một header tùy biến có thể chứa email, ID khách, JWT hoặc dữ liệu thanh toán. Những giá trị này có thể bị ghi vào **proxy logs, APM traces, CDN, WAF, analytics, error reporting, queues và external SaaS** dù body đã được masking.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chủ đề nằm ở giao điểm của **data inventory, classification, purpose limitation, access minimization, masking/redaction, retention, deletion, logging/telemetry, cloud/SaaS và bảo vệ bản sao**. Mục tiêu không phải “xóa càng nhiều header càng tốt”: loại header bảo mật hoặc protocol-required có thể làm ứng dụng kém an toàn hay không tương thích. Mục tiêu là **đúng header, đúng giá trị, đúng chiều, đúng hop, đúng recipient và đúng thời hạn**.

### 1.1. Một ví dụ mở đầu

Giả sử ứng dụng gửi request từ browser tới API gateway:

~~~http
GET /api/orders/summary HTTP/1.1
Host: api.example.invalid
Authorization: Bearer example-test-token
Cookie: session=synthetic-session-value; analytics_id=synthetic-ad-id
X-Tenant-Id: tenant-10
X-Customer-Email: demo@example.invalid
X-Debug-Context: full-profile-json-placeholder
baggage: user.email=demo%40example.invalid,experiment=checkout-v3
traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
~~~

Các giá trị đều là **ví dụ tổng hợp**, không phải credentials thật. API chỉ cần xác thực actor, xác định tenant từ nguồn tin cậy, phục vụ báo cáo tổng hợp và liên kết trace kỹ thuật. Việc chuyển tiếp `X-Customer-Email`, `X-Debug-Context`, `analytics_id` hoặc PII trong `baggage` tới mọi backend có thể **không cần thiết** và tạo nhiều bản sao phát sinh.

Một thiết kế có kiểm soát có thể:

- Xác thực `Authorization` ở gateway; chỉ chuyển **service identity hoặc context quyền đã được xác minh** tới service cần, theo cơ chế đáng tin.
- Không tin `X-Tenant-Id` do client tự khai; resolve tenant scope từ authenticated account/authorization.
- Không ghi token/cookie/raw `Referer` hoặc `baggage` vào logs/traces.
- Chỉ chuyển trace context hợp lệ khi thực sự cần distributed tracing; không nhét thông tin người dùng vào trace identifiers.
- Không chuyển tracking cookies từ domain web tới backend không sử dụng.
- Không để debug headers mang hồ sơ cá nhân qua môi trường production.

### 1.2. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **header minimization**, **header filtering**, **masking/redaction**, **protocol validation** và **security headers**.
2. Lập inventory header theo **nguồn → giá trị → phân loại → mục đích → recipient/hop → retention**.
3. Thiết kế allowlist/denylist, trust boundary và giá trị tối thiểu cho HTTP inbound/outbound.
4. Giảm disclosure trong `Authorization`, `Cookie`, `Set-Cookie`, `Referer`, `X-Forwarded-*`, tracing `baggage` và custom headers.
5. Tránh nhầm header client tự khai với actor/tenant/role đã được xác thực.
6. Tách **end-to-end**, **hop-by-hop**, **application**, **security**, **diagnostic** và **messaging** metadata.
7. Áp dụng tối thiểu hóa headers ở Spring Boot, API gateway, reverse proxy và Kafka/message processing.
8. Bảo vệ logs, APM, error handlers, exports và các bản sao của headers.
9. Kiểm thử forwarding, correctness, security controls, multi-tenant isolation và schema drift.
10. Thiết kế policy/versioning, audit và quy trình kiểm soát thay đổi mà không phá tính tương thích.

## 2. Header là dữ liệu gì? Phân loại theo vai trò và rủi ro

Một header có thể cần cho giao thức, cần cho bảo mật, cần cho nghiệp vụ hoặc chỉ xuất hiện vì framework/SDK tự thêm. Việc cần giữ hay bỏ phụ thuộc vào **hướng request/response**, **hop**, **mục đích** và **hệ thống đang đọc**.

| Nhóm | Ví dụ | Tại sao có | Rủi ro cần xem |
|---|---|---|---|
| **Routing/protocol** | `Host`, `:authority`, `Content-Type`, `Accept` | Định tuyến/định dạng | Mất có thể phá giao thức; giá trị có thể bị lợi dụng |
| **Authentication** | `Authorization`, `Proxy-Authorization`, `Cookie` | Xác thực phiên/credentials | Token/session bị lộ, chuyển nhầm recipient |
| **Session/state** | `Set-Cookie`, custom session header | Duy trì trạng thái | Persistent IDs, tracking, CSRF nếu cấu hình sai |
| **Security response** | `Strict-Transport-Security`, `Content-Security-Policy`, `X-Content-Type-Options` | Hạn chế rủi ro browser | Gỡ sai gây giảm an toàn |
| **Caching** | `Cache-Control`, `Vary`, `ETag`, `If-None-Match` | Cache và conditional requests | Shared cache cross-user, linkable identifiers |
| **Proxy/client IP** | `Forwarded`, `X-Forwarded-For`, `X-Real-IP` | Routing/original client info | IP cá nhân, spoofing, chain không đáng tin |
| **Navigation origin** | `Origin`, `Referer` | CORS/CSRF/origin context | URL/query tiết lộ dữ liệu |
| **Tracing** | `traceparent`, `tracestate`, `baggage`, `X-Request-ID` | Correlation/observability | Trace linkage, PII trong baggage |
| **Localization** | `Accept-Language`, `User-Agent` | Trải nghiệm/client adaptation | Fingerprinting nếu thu/giữ quá mức |
| **Business context** | `X-Tenant-Id`, `X-Account-Email`, `X-Role` | Routing/quyền tùy biến | Impersonation, ID lộ qua nhiều hops |
| **Debug/infrastructure** | `Server`, `X-Powered-By`, `X-Debug-*`, `Via` | Chẩn đoán hoặc mặc định framework | Thông tin topology, nội dung nhạy cảm |
| **Message transport** | Kafka record headers, AMQP properties, CloudEvents attributes | Routing/idempotency/trace | Raw identity, DLQ và retention kéo dài |

### 2.1. Phân loại **giá trị**, không chỉ tên header

`X-Correlation-Id` có thể là UUID random với retention ngắn, hoặc một hệ thống lại nhét `email+order_id` vào chuỗi đó. Cùng tên header nhưng mức độ nhạy cảm khác hẳn. Cần **contract về kiểu, length, charset, format, source và phép biến đổi**, không chỉ list tên được phép.

### 2.2. Không mặc định X-headers đáng tin

Tên bắt đầu `X-` không làm header an toàn hay có thẩm quyền. `X-Tenant-Id: 42` do browser gửi là **client input**. Nếu backend dựa vào nó để authorize tenant, attacker có thể đổi header để truy cập dữ liệu ngoài scope. Tenant/role/purpose phải lấy từ **authenticated identity và trusted authorization decision**, không từ text tùy ý trong request.

### 2.3. Metadata cũng có vòng đời

Một header value có thể tồn tại ngắn trên đường truyền nhưng bị copy vào access log, APM span, failed message queue, replay archive hoặc third-party CDN logs. Xem xét **nơi lưu sau khi đọc** quan trọng không kém việc có forward header đó hay không.

## 3. Tại sao tối thiểu hóa headers là kiểm soát bảo vệ dữ liệu?

Headers thường được framework, proxies, SDK và logging middleware xử lý **trước** code nghiệp vụ. Một API có thể lọc response body rất tốt nhưng vẫn rò thông tin qua header:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Customer-Email: demo@example.invalid
X-Internal-User-ID: customer-opaque-42
X-Debug-Session: synthetic-session-secret
Set-Cookie: tracking_token=synthetic-persistent-id; Path=/
~~~

Ngay cả khi JSON body chỉ trả tổng số đơn, các response headers trên vẫn mang dữ liệu không cần cho báo cáo. Việc lưu response nguyên bản trong APM, API tester, HAR file hoặc support screenshot tiếp tục phát tán headers.

### 3.1. Các tác động chính

1. **Thu thập thừa:** SDK/proxy thêm nhiều trường chưa có business necessity.
2. **Chia sẻ thừa:** Header được forward qua microservices, API gateway hoặc vendor.
3. **Quyền vượt phạm vi:** Backend tin actor/tenant/role do client tự khai.
4. **Ghi log thừa:** Request/response dump chứa cookies, tokens, IP, tracing baggage.
5. **Thời hạn không tương xứng:** Header bị lưu trong long-lived DLQ, SIEM, backups.
6. **Liên kết danh tính:** Stable IDs đi qua mọi service dù chỉ cần aggregate.
7. **Rò cấu trúc nội bộ:** Server banners, debug headers hoặc stack metadata.
8. **Sai bảo mật do xóa quá mức:** Loại bỏ headers chống cache, HSTS, CSP, CORS hoặc nội dung phục vụ validation.

### 3.2. Tối thiểu hóa không phải giảm kích thước cho bằng được

Giảm 20 byte `X-Content-Type-Options: nosniff` nhưng tăng nguy cơ trình duyệt xử lý sai nội dung không phải thành công. Chi phí network có thể là lợi ích phụ; tiêu chí chính là **mục đích được phép, dữ liệu tối thiểu, bảo mật, tương thích và kiểm chứng**.

## 4. Mô hình dữ liệu: purpose × hop × recipient × header × retention

Một chính sách “chỉ giữ 15 headers” không đủ khi cùng header có thể cần ở một hop nhưng nguy hiểm ở hop khác.

| Chiều | Câu hỏi |
|---|---|
| **Entry point** | Browser, mobile SDK, service, webhook hay producer nào gửi? |
| **Direction** | Request inbound, outbound, response hay message publish/consume? |
| **Hop** | Client → edge, edge → gateway, gateway → service, service → partner? |
| **Purpose** | Authentication, tracing, cache control, negotiation, reporting? |
| **Classification** | Header chứa public metadata, personal data hay secret? |
| **Actor/tenant** | Ai đã được xác thực, dữ liệu thuộc scope nào? |
| **Need-to-know recipient** | Service nào thực sự cần đọc giá trị? |
| **Transformation** | Keep, omit, normalize, replace, bound, tokenize, reject? |
| **Logging** | Có được log tên/header value, format đã giảm hay không? |
| **Retention** | Proxy logs/APM/DLQ/vendor giữ bao lâu theo policy? |
| **Failure mode** | Nếu header thiếu/không hợp lệ: reject, default hay review? |
| **Contract/version** | Ai sở hữu, ai duyệt, thay đổi có ảnh hưởng API consumers? |

### 4.1. Ví dụ ma trận HTTP ingress

| Header | Edge cần | App cần | External vendor cần | Xử lý |
|---|---|---|---|---|
| `Host` / `:authority` | Có | Theo routing | Theo protocol tới đích khác | Giữ/chuẩn hóa đúng protocol |
| `Authorization` | Auth gateway | Chỉ nếu downstream xác thực hợp lệ | Không mặc định | Verify, replace with scoped service auth |
| `Cookie` | Web session | Chỉ session cookie cần | Không mặc định | Filter theo tên và scope |
| `X-Customer-Email` | Không | Không cho báo cáo | Không | Drop/reject theo contract |
| `X-Tenant-Id` client | Không tin | Không tin | Không | Derive từ trusted authz |
| `traceparent` | Tracing | Có nếu approved | Tùy recipient policy | Validate format, not user ID |
| `baggage` | Không mặc định | Chỉ approved keys | Không mặc định | Allowlist keys và values |
| `Accept-Language` | Có thể | Nếu localize output | Không mặc định | Coarsen/validate khi cần |
| `Referer` | Có thể cho CSRF/telemetry | Không cần raw query | Không | Không log raw; policy-by-use |
| `X-Debug-Profile` | Không | Không | Không | Strip; monitor unexpected |

**Lưu ý:** `Authorization` không phải lúc nào gateway cũng có thể tiêu thụ/loại bỏ; ví dụ end-to-end auth, signed requests, mTLS hoặc delegated tokens có semantics riêng. Quyết định theo kiến trúc, không áp “strip all Authorization” trên mọi route.

### 4.2. Không tự thêm PII để giảm số lượng headers

Gộp email, tenant, role, segment và order ID vào một header `X-Context` không làm giảm rủi ro. Nó chỉ khiến payload khó audit và dễ bị log trọn. Nên giữ context nhỏ, có cấu trúc, trusted và đúng recipients.

## 5. Kiến trúc tham chiếu: tối thiểu hóa tại mỗi trust boundary

~~~mermaid
flowchart TD
  A["Browser / mobile / external producer"] --> B["Edge / TLS termination<br/>canonicalization + validation"]
  B --> C["API Gateway<br/>authenticate, limit, remove untrusted"]
  C --> D["Trusted context mapping<br/>actor, tenant, purpose, correlation"]
  D --> E["Application service<br/>explicit outbound allowlist"]
  E --> F["Internal service<br/>need-to-know header contract"]
  E --> G["External API / SaaS<br/>independent egress policy"]
  E --> H["Message publisher<br/>typed allowlisted metadata"]
  H --> I["Broker / retries / DLQ"]
  I --> J["Consumer<br/>revalidate actor and purpose"]
  B -.-> K["Access logs/APM/SIEM<br/>metadata-only policies"]
  C -.-> K
  E -.-> K
  I -.-> L["Message logs / archives<br/>retention + copy controls"]
~~~

### 5.1. Ingress và egress là hai quyết định khác nhau

- **Ingress:** nhận gì, validate gì, loại các headers do client không được quyền khai, giới hạn kích thước/số lượng, canonicalize theo protocol.
- **Egress:** forward gì tới từng downstream service, thay credentials/identity theo đúng trust model, drop metadata không cần.
- **Response:** header nào cần cho browser/cache/security, cái nào lộ dữ liệu hoặc topology.
- **Messaging:** những message attributes/headers nào thật sự cần consumer; tránh copy cả HTTP request context qua broker.

### 5.2. Defense in depth, không tin proxy đầu tiên là đủ

Nếu app service có thể bị gọi trực tiếp không qua gateway, nó vẫn phải verify authz/trust assumptions. Một upstream gateway xóa `X-Role` không giúp nếu attacker có direct service endpoint và tự thêm header. Nên thiết kế **network access restrictions, service identity (ví dụ mTLS khi phù hợp), boundary ownership, consistent auth context và runtime tests**.

### 5.3. Quyền sử dụng header không bằng quyền lưu header

Application có thể cần đọc bearer token để xác thực nhưng **không cần ghi token vào log**. Proxy có thể cần IP cho rate limiting/security trong phạm vi policy nhưng không cần forward IP tới recommender. Tách rõ **processing**, **forwarding**, **logging**, **retention**.

## 6. Allowlist, denylist và canonicalization

### 6.1. Ưu tiên allowlist ở boundary có hợp đồng rõ

Khi tạo outbound HTTP request tới một service cụ thể, chọn explicit header set. Copy nguyên toàn bộ inbound headers như `headers.addAll(incomingHeaders)` là anti-pattern nếu không biết những gì sẽ được chuyển đi.

~~~text
inbound headers
  -> parse + validate under HTTP/proxy semantics
  -> trusted identity/purpose authorization
  -> select by destination contract
  -> transform sensitive context
  -> outbound headers only
~~~

### 6.2. Denylist vẫn hữu ích như defense-in-depth

Khi một platform cần chuyển nhiều protocol headers hợp lệ, denylist nhạy cảm có thể bổ sung cho allowlist: `Authorization`, `Cookie`, `Proxy-Authorization`, arbitrary debug headers hoặc baggage keys có PII **trừ khi route được phép rõ**. Nhưng denylist đơn độc dễ bỏ sót headers mới/biến thể.

### 6.3. Tên header không phân biệt hoa-thường

HTTP field names là case-insensitive. `Authorization`, `authorization` và `AUTHORIZATION` không nên bị coi là ba chính sách khác nhau. Framework thường chuẩn hóa tên nhưng **không được tự ghép giá trị của mọi header**: semantics của nhiều field khác nhau, và một số (đặc biệt `Set-Cookie`) không thể xử lý như list được nối dấu phẩy thông thường.

### 6.4. Duplicate/conflicting headers

Một request có nhiều `Authorization` hoặc nhiều cách truyền identity có thể tạo ambiguity giữa proxy và backend. Tương tự `Content-Length`/`Transfer-Encoding` conflicts có thể dẫn đến desynchronization/request smuggling. Header minimization phải đi cùng **HTTP parser validation và normalization**, không chỉ “chọn header cuối”. Không tự viết parser HTTP riêng bằng regex trong application; sử dụng proxy/server stack đã được quản trị và test.

### 6.5. Hop-by-hop headers

Các trường như `Connection`, `Keep-Alive`, `Transfer-Encoding`, `Upgrade` và những field được liệt kê bởi `Connection` có semantics phụ thuộc protocol/hop; không copy bừa qua gateway hay giữa HTTP/1.1 và HTTP/2/3. Việc xử lý do HTTP stack/proxy chịu trách nhiệm, không xóa các field một cách máy móc bất kể handshake/giao thức.

### 6.6. Validate content and budgets

Đặt giới hạn **tổng kích thước headers**, số lượng field, chiều dài value và định dạng của custom fields theo profile traffic. Nếu nhận field không được phép hoặc bất thường, policy có thể reject hoặc drop; quyết định phải được test trên client hợp lệ. Không silently truncate credential hoặc signed header value — điều này có thể thay đổi security semantics.

## 7. Header nào phải giữ để không hạ an toàn?

Tối thiểu hóa cần **phân biệt dữ liệu cá nhân thừa với security controls cần thiết**. Không được “bỏ tất cả headers lạ” nếu điều đó vô tình gỡ headers bảo vệ trình duyệt, CORS, caches, HSTS hoặc xác thực.

### 7.1. Một số response headers bảo mật thường có vai trò riêng

| Header | Công dụng khái quát | Sai lầm khi minimization |
|---|---|---|
| `Strict-Transport-Security` | Hỗ trợ browser chỉ dùng HTTPS cho origin trong phạm vi cấu hình | Gỡ khi vẫn cần HSTS |
| `Content-Security-Policy` | Hạn chế nguồn nội dung/trình thực thi trên browser | Strip khiến policy biến mất |
| `X-Content-Type-Options` | Hạn chế MIME sniffing | Gỡ mà không xem ảnh hưởng |
| `Referrer-Policy` | Kiểm soát thông tin referer được gửi | Xóa khiến default khác dự kiến |
| `Permissions-Policy` | Giới hạn một số browser features | Gỡ không đánh giá |
| `Cache-Control` | Chỉ định chính sách cache | Cho cache nhạy cảm bị lưu dùng chung |
| `Access-Control-Allow-Origin` và các CORS fields | Chính sách quyền đọc cross-origin trong browser | Dùng wildcard sai với credentials |
| `Set-Cookie` attributes | `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain` | Bỏ thuộc tính làm yếu session |
| `Content-Type` | Xác định kiểu nội dung/charset | Bỏ gây xử lý sai |
| `WWW-Authenticate` | Cơ chế challenge trong flows thích hợp | Loại khiến client auth sai |

Các header và cấu hình cụ thể phụ thuộc loại ứng dụng, domain, browser, TLS, framework và response path. Không “bật tất cả mọi nơi” mà không hiểu tác động; nhưng cũng không coi chúng là telemetry thừa có thể gỡ tùy ý.

### 7.2. Phân biệt headers không cần công bố với headers bảo vệ

`Server` hoặc `X-Powered-By` có thể tiết lộ implementation version khi không cần, vì vậy có thể được tối giản theo công nghệ và nhu cầu hỗ trợ. Điều này **khác** việc xóa `Cache-Control: no-store` trên response chứa dữ liệu khách hoặc xóa cookie attributes. Banner reduction chỉ là một phần nhỏ của header minimization.

### 7.3. Không thay đổi signed requests tùy tiện

Các cơ chế ký HTTP requests, webhook signature, CDN signing hoặc AWS-style signed headers có thể đưa một tập headers nhất định vào canonical signing input. Nếu proxy thay tên/giá trị trước verification hoặc bỏ required signed fields, chữ ký bị sai hoặc tạo mismatch an ninh. Cần chọn đúng **điểm xác thực chữ ký và điểm được phép transform**.

## 8. Authentication và cookies: đọc để xác thực không có nghĩa được phát tán

### 8.1. Authorization header là secret khi còn hiệu lực

Bearer token/JWT/API key trong `Authorization` có thể cho phép truy cập hệ thống nếu bị lấy. Không log, echo, forward nguyên bản tới mọi service hoặc đặt trong error responses. Nếu một downstream thật sự cần delegation, dùng cơ chế đã duyệt (ví dụ token exchange/scoped audience), không chuyển user token qua tùy ý.

### 8.2. Authentication giữa services khác auth của user

~~~text
Client --user credential--> Gateway
Gateway --trusted authorization context/service credential--> Internal service
Internal service --destination-scoped credential--> External provider
~~~

Một service-specific credential nên có audience, scope, lifetime và issuer phù hợp. Không tự tạo header `X-User-Role=ADMIN` rồi coi như đã xác thực. Nếu dùng nội bộ một signed context, phải verify signature, audience, expiry và authorized issuer, đồng thời cân nhắc replay và revocation.

### 8.3. Cookies phải xử lý theo tên, scope và domain

Browser có thể gửi nhiều cookies cùng domain/path. Một API chỉ cần session cookie không có nghĩa nên forward analytics/tracking cookies. Cần xét `SameSite`, `Secure`, `HttpOnly`, `Domain`, `Path`, expiration và CSRF controls theo authentication model. Không ghép/cắt `Cookie` theo regex thiếu kiểm thử RFC/framework semantics.

### 8.4. Response Set-Cookie có thể tiết lộ identifiers

Không gửi persistent user tracking cookie khi use case không cần, hoặc đưa identifier nhạy cảm vào cookie value có thể lộ qua client, browser tooling, proxies và logs. Một session cookie có thể là cần thiết; việc minimization là thiết kế **giá trị ngẫu nhiên, scope/lifetime/attributes và không mang raw PII**, không phải xóa mọi `Set-Cookie`.

### 8.5. Credential rotation và incident response

Nếu phát hiện token bị log/forward sai, cần containment, revoke/rotate khi phù hợp, xác định recipients và copies, retention/deletion của logs cùng điều tra access. Chỉ bật masking log từ hôm nay không loại được bản log cũ có token đã lộ.


## 9. IP và proxy forwarding: độ chính xác khác quyền chia sẻ

Các headers như `Forwarded`, `X-Forwarded-For`, `X-Real-IP` hoặc `CF-Connecting-IP` thường mang thông tin về client/proxy chain. IP address có thể là dữ liệu cá nhân hoặc thông tin bảo mật tùy bối cảnh; nó cũng có thể là tín hiệu quan trọng cho abuse detection, rate limiting hoặc network diagnostics.

### 9.1. Client có thể giả lập forwarded headers

Nếu edge nhận `X-Forwarded-For: 1.2.3.4` từ internet rồi backend dùng thẳng để phân quyền, quyết định security có thể bị spoof. Chỉ tin forwarding information từ **proxy đã được cấu hình trust**, có quy tắc loại/ghi đè headers ở boundary; không lấy phần tử đầu/cuối chain tùy ý mà không hiểu topology.

### 9.2. Minimization của IP theo mục đích

| Mục đích | Có thể cần | Không nên làm |
|---|---|---|
| Abuse/rate limiting | IP hoặc network signal ngắn hạn đã duyệt | Gửi toàn bộ chain tới mọi business service |
| Security incident investigation | Evidence có scope, access và retention | Log IP vô hạn ở nhiều SaaS không kiểm soát |
| Geo analytics | Vùng địa lý tổng hợp đủ chính xác | Truyền IP raw cho mọi report khi không cần |
| Localization | Locale từ preference/approved context | Lưu cả IP + precise location để chọn ngôn ngữ |
| Order fulfillment | Address đã được phép thu riêng nếu cần | Nhét raw address hoặc client IP vào tracing baggage |

### 9.3. Quyền và retention riêng cho proxy logs

Edge/WAF có thể phải giữ một số IP/network metadata cho an ninh trong thời hạn được phê duyệt. Điều đó **không cấp quyền chuyển IP sang marketing/AI training**. Nên gắn owner, purpose, classification, retention và log export destinations. Nếu sử dụng generalization/truncation để analytics, kiểm tra tác động tới accuracy và linkability.

### 9.4. Không làm hỏng security khi giảm IP

Nếu backend cần client IP đã xác minh để thực thi abuse controls, đừng chỉ loại `X-Forwarded-For` mà không thay một cách tin cậy. Có thể chuyển một **trusted decision/context** hoặc một representation rút gọn khi đủ, nhưng phải giữ khả năng kiểm chứng và service auth.

## 10. Referer, Origin và User-Agent: thông tin dễ phát tán ngoài ý định

### 10.1. Referer có thể chứa URL/query nhạy cảm

Một trang có URL:

~~~text
https://app.example.invalid/reset?code=synthetic-reset-token
~~~

Nếu ứng dụng cho browser gửi URL đầy đủ làm `Referer` sang endpoint ngoài, query data có nguy cơ rò tới recipient. Không đưa secrets vào URL ngay từ thiết kế; sử dụng `Referrer-Policy` và routing phù hợp để giảm disclosure. Đừng coi việc lọc header server-side là biện pháp duy nhất khi browser đã gửi tới third party.

### 10.2. Origin phục vụ kiểm soát, không chỉ telemetry

`Origin` thường cần cho CORS/CSRF/origin checks tùy ứng dụng. Gỡ nó trước security validation có thể vô hiệu một bước kiểm tra hoặc làm behavior khác dự kiến. Nên **validate theo trusted policy**, dùng ở điểm cần thiết, sau đó mới quyết định có forward/log hay không. `Origin` không phải nguồn xác thực danh tính người dùng.

### 10.3. User-Agent và Accept-Language có thể nhận diện

`User-Agent` chi tiết, phiên bản client, ngôn ngữ và IP có thể góp phần fingerprinting. Nếu chỉ cần phân tích mobile/desktop, dùng **coarse device class**, không cần raw user agent trên mọi hệ thống analytics. Nếu chỉ cần trả nội dung tiếng Việt/Anh, có thể chọn từ supported locale mà không lưu toàn header dài hạn.

### 10.4. Không bỏ mọi User-Agent một cách máy móc

Một số clients, compatibility handlers, fraud controls hoặc support diagnostics cần information có giới hạn. Hãy tách **sử dụng tạm thời để phục vụ chức năng** với **forward/log/retention lâu dài**.

## 11. Distributed tracing: traceparent, tracestate và baggage

Distributed tracing giúp liên kết request qua nhiều services, nhưng một số thư viện **tự động propagate** metadata mà developer không chủ ý. Cần hiểu ba thành phần khác nhau.

| Header | Mục đích | Rủi ro |
|---|---|---|
| `traceparent` | Truyền trace/span identifiers và flags theo trace context | Linkability khi log/truyền rộng |
| `tracestate` | Trạng thái tracing theo vendors/entries | Vendor/internal metadata, giới hạn format |
| `baggage` | Key-value context tùy ý truyền qua services | Dễ chứa user IDs, email, purpose, tenant, tokens |
| `X-Request-ID` | Correlation ID không phải chuẩn auth | Có thể vô tình chứa PII |
| B3 variants | Truyền trace context trong hệ dùng B3 | Tương thích cần cấu hình, không copy mọi variants mặc định |

### 11.1. Tránh business PII trong baggage

~~~http
baggage: user.email=demo%40example.invalid,customer.phone=0900001234,feature=checkout
~~~

Đây là anti-pattern. Baggage có thể đi qua nhiều services, APM exporter, event processors và các bên nhận. Thay bằng **approved non-sensitive context** thực sự cần hoặc tra cứu authorized context tại service đích.

### 11.2. Trace ID không dùng làm user ID

Một trace ID nên phục vụ correlation cho một trace, không được nhúng email, account ID hoặc IP. Không dùng một stable `X-Request-ID` chứa user+session làm cách tracking người dùng dài hạn nếu mục đích chỉ debug request. Giới hạn retention và quyền truy cập trace data.

### 11.3. Chọn propagation format theo trust boundary

Nếu một downstream third-party không cần distributed trace internals, đừng tự chuyển `tracestate`/`baggage` hoặc internal correlation IDs. Việc có forward `traceparent` tới partner hay không cần review theo observability contract và threat model. Một bộ SDK tự động propagate tới tất cả HTTP destinations cần được kiểm thử và cấu hình.

### 11.4. Trace sampling không phải audit security đầy đủ

Sampling spans có thể giảm volume, nhưng audit các quyết định quan trọng như quyền đọc dữ liệu, export, deletion hoặc cấp key có thể cần event coverage khác. Header minimization không nên biến tracing thành nguồn duy nhất chứng minh authorization, cũng không nên cho security audit logs chứa raw tokens/cookies.

### 11.5. Trace baggage policies

~~~yaml
trace_context_policy:
  allowed_propagation:
    internal:
      - traceparent
      - tracestate
    external:
      - evaluated_per_recipient
  baggage:
    default: drop
    allowlisted_keys:
      - approved_sampling_hint
    reject_keys_matching_sensitive_categories: true
    value_contract:
      max_length: 64
      no_raw_personal_identifiers: true
      no_secrets: true
  logs:
    raw_baggage: prohibited
    trace_id_as_actor_identity: prohibited
~~~

YAML chỉ minh họa policy. Một key tên `approved_sampling_hint` vẫn phải có value validation; không tin nội dung chỉ vì tên nằm trong allowlist. Tracing framework/exporter phải thực sự áp policy ở các điểm propagation/logging.

## 12. Response header minimization và tránh disclosure

### 12.1. Các trường dễ bị trả lại ngoài ý định

- `X-User-Email`, `X-Account-Id`, `X-Authenticated-Principal`.
- `X-Internal-Host`, `X-Backend-IP`, `X-Debug-Stack`.
- `Server`, `X-Powered-By` nếu không cần công bố chi tiết.
- `Location` chứa token hoặc query có dữ liệu cá nhân.
- `Set-Cookie` chứa raw user attributes/long-lived tracking IDs.
- `ETag` sinh từ raw PII hoặc stable secret.
- `Link`, pagination headers hoặc file names chứa contact/identifiers.
- Error response headers mang internal policies, ticket content hoặc tokens.

### 12.2. Content-Disposition có thể lộ tên/file metadata

~~~http
Content-Disposition: attachment; filename="customer-demo@example.invalid.csv"
~~~

Nên dùng filename generic/opaque đã review và xử lý đúng quoting/encoding. Không đặt email, mã khách/tenant nhạy cảm hoặc data classification trong tên file cho recipient không cần. Header injection/CRLF và Unicode filename parsing cũng cần validation.

### 12.3. Location header và redirect leaks

Một API redirect tới URL chứa access token hoặc raw customer ID trong query có thể bị lưu trong browser history, logs, proxies và referrer downstream. Không cho sensitive values vào URLs; với redirect có business identifier, đánh giá recipient và scope. Không tưởng rằng xóa `Location` là giải pháp nếu application flow cần redirect hợp lệ.

### 12.4. ETag và conditional requests

`ETag` có thể là opaque cache validator được tạo an toàn; không nên chứa raw secret hoặc được dùng làm persistent tracking identifier vượt mục đích. Tùy representation và access scope, validators có thể thay khi nội dung/authorization thay đổi. Cache và conditional request logic phải bảo vệ cross-user data, không lấy ETag raw DB row hash làm đủ anonymization.

### 12.5. Vary và Cache-Control

Với response personalized/containing sensitive data, cấu hình cache phù hợp (ví dụ `Cache-Control: no-store` trong trường hợp cần cấm lưu). `Vary` có thể cần cho representation negotiation, nhưng quá nhiều raw identity-dependent headers trong cache keys có thể tăng rủi ro và cardinality. Đừng bỏ `Vary` để giảm header khi điều đó khiến shared cache trả response của người A cho B.

### 12.6. Security headers không phải infrastructure noise

Trước khi xóa `Server`/`X-Powered-By`, hãy review đúng sản phẩm và cấu hình. Nếu response có `Content-Security-Policy`, `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy`, `Cache-Control` hoặc CORS, không gỡ chỉ vì chúng không chứa PII. Bảo vệ browser là yêu cầu khác với giảm thông tin không cần.

## 13. CORS, CSRF và Authorization: phân biệt origin với identity

### 13.1. Header minimization không thay CORS configuration

Một API có thể hạn chế response headers, nhưng nếu `Access-Control-Allow-Origin` cấu hình quá rộng với credentials, browser có thể cho phép những origin không mong muốn đọc response. Ngược lại nếu xóa CORS fields không kiểm tra, ứng dụng hợp lệ bị lỗi. Phải thiết kế **allowed origins, methods, headers, exposed headers và credentials** theo route/recipient.

### 13.2. Access-Control-Expose-Headers là cổng disclosure

Một custom response header mang customer ID có thể được browser JavaScript đọc nếu exposed theo CORS (phụ thuộc origin/credentials). Không đưa PII vào custom response header ngay từ đầu; hạn chế exposed header list. Nhưng đừng coi header không được expose là “bí mật”: nó vẫn có thể quan sát trong network tooling và server/proxy logs.

### 13.3. CSRF controls cần được bảo toàn

Trong ứng dụng dùng cookie-based auth, các cơ chế CSRF token/header/origin checks có thể quan trọng. Header minimization không được gỡ CSRF token/header rồi kết luận “bớt dữ liệu”. Nếu CSRF token là secret-like, không log hoặc forward ra third party. Chính sách cụ thể phụ thuộc session authentication và framework.

### 13.4. Authentication chỉ dựa vào custom role header là sai

~~~http
X-Role: ADMIN
X-Tenant-Id: 20
~~~

Khi client tự gửi các giá trị đó, server phải coi là untrusted input. Nếu gateway viết context tương tự sau verify, backend phải xác thực **nguồn gửi/tuyến tin cậy** (network isolation/service identity/cryptographic context khi cần), và ngăn client chèn giá trị trùng.

## 14. HTTP proxy và API gateway: chỉ forward những gì downstream cần

### 14.1. Header pass-through là mặc định nguy hiểm cho dữ liệu

Một service-to-service client copy hết inbound headers có thể vô tình chuyển browser cookies, user bearer token, internal tenant ID và baggage sang payment provider hoặc analytics SaaS. Ngay cả khi upstream endpoint được bảo vệ tốt, **outbound leakage** vẫn tồn tại.

### 14.2. Per-destination contract

| Destination | Cần | Không mặc định |
|---|---|---|
| Internal product API | Service credentials, correlation ID, approved content type | Browser cookies, full user token, raw email |
| Internal billing | Order reference và scoped auth; body contract | Marketing tracking IDs, debug context |
| External delivery vendor | Vendor credential và address/recipient trong body theo hợp đồng nếu cần | Internal trace baggage, tenant roles, browser token |
| Analytics SaaS | Approved aggregate event/schema | Full cookies, IP chain, raw auth, free text |
| Object storage signed upload | Signed protocol fields chính xác | Unrelated user context |
| Webhook recipient | Signed message/auth theo contract | Unrelated app request headers |

Không chuyển confidential `X-User-Email` sang outbound header chỉ vì provider muốn customer contact; khi contact thực sự cần giao vận, nên dùng **typed, approved request body contract** và security/retention controls của provider, không tái sử dụng raw inbound metadata.

### 14.3. Ví dụ NGINX minh họa, không phải policy đủ

~~~nginx
# Fragment minh họa: phải test cùng cấu hình toàn server/proxy.
location /internal/ {
    proxy_pass http://internal_backend;

    # Chỉ làm khi những header này không cần cho route.
    proxy_set_header X-Debug-Profile "";
    proxy_set_header X-Customer-Email "";

    # Không copy untrusted X-Tenant-Id. Backend tự kiểm tra quyền.
    proxy_set_header X-Tenant-Id "";

    # Kỹ thuật chỉnh trusted forwarding IP phải thiết kế theo edge chain.
    # Không chỉ dựa vào default client-supplied forwarding headers.
}
~~~

Ở NGINX, việc đặt giá trị rỗng cho `proxy_set_header` có thể khiến field không được gửi lên upstream theo semantics cấu hình. Tuy nhiên **snippet này không tạo allowlist hoàn chỉnh**, không nói gì về mọi cookies, `Authorization`, inherited directives, HTTP/2 routing, WebSockets hay user auth. Dùng config lint, end-to-end tests và review proxy version.

### 14.4. Outbound request signing và canonicalization

Trước khi remove/normalize header trong một webhook hoặc signed request, xác định **verification xảy ra ở đâu** và những field nào thuộc signed input. Không rewrite signed header giữa signer và verifier rồi báo lỗi auth là “header minimization thành công”.

### 14.5. Gateway policy drift

Mỗi team có thể thêm custom header mới mà không báo security. Tích hợp schema/route policy vào code review và tests; phát hiện unexpected headers, review nguồn/recipient, classification và volume. Không chỉ duy trì một danh sách deny cố định từ ngày hệ thống tạo.

## 15. Spring Boot: allowlist outbound headers thay vì sao chép raw request

### 15.1. Ví dụ lỗi thường gặp

~~~java
// Anti-pattern minh họa: chuyển mọi inbound header sang upstream.
HttpHeaders outbound = new HttpHeaders();
Collections.list(servletRequest.getHeaderNames()).forEach(name -> {
    Collections.list(servletRequest.getHeaders(name))
        .forEach(value -> outbound.add(name, value));
});
// Gửi outbound tới một service/partner khác với inbound context nguyên bản.
~~~

Đoạn code này có thể chuyển `Authorization`, `Cookie`, `baggage`, forwarding chain, session/debug headers và custom PII đến recipient không cần. Không khắc phục bằng một regex duy nhất trên tên headers.

### 15.2. Ví dụ explicit outbound contract

~~~java
// Mô hình minh họa Spring/Java; service và identities tự triển khai.
public HttpHeaders buildBillingHeaders(
        TrustedRequestContext context,
        ScopedCredentialProvider credentials) {

    if (!context.isApprovedFor("billing.read_aggregate")) {
        throw new AccessDeniedException("Not authorized");
    }

    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.setAccept(List.of(MediaType.APPLICATION_JSON));

    // Không forward browser Authorization. Lấy credential theo audience/scope.
    String serviceToken = credentials.tokenFor("billing-api", "read_aggregate");
    headers.setBearerAuth(serviceToken);

    // Opaque request correlation, không phải user ID.
    headers.set("X-Request-ID", context.safeCorrelationId());

    return headers;
}
~~~

`TrustedRequestContext` và `ScopedCredentialProvider` là abstractions minh họa, không phải Spring Boot built-ins. Cần kiểm tra `safeCorrelationId` theo format/length, audience/scope của token và chính sách service-to-service authentication. Không log kết quả `headers.toString()` vì có bearer token.

### 15.3. Thiết kế route-specific thay vì one-size-fits-all

Một downstream có thể cần `If-Match` cho optimistic concurrency, một service khác cần `Accept-Language`, một webhook cần signature headers. Hãy xây **header contract theo route/destination**; các client libraries cần test request thực tế chứ không chỉ unit test builder method.

### 15.4. Đừng mask giá trị credential rồi gửi

Biến `Authorization: Bearer real-token` thành `Authorization: Bearer ****` trước outbound chỉ khiến auth fail; cách đúng là **không chuyển credential cũ và dùng credential hợp lệ cho destination**, hoặc không gửi khi không cần. Trong logs, có thể ghi một dấu hiệu `authorization_header_present=true` thay vì value.

## 16. Spring Boot: request/response filtering và logging

### 16.1. Mỗi filter phải có scope rõ

Servlet Filter có thể đọc request headers; tuy nhiên nó không tự xóa headers khỏi client request object trừ khi triển khai request wrapper phù hợp. Một `getHeader()` override nhưng để `getHeaders()`/`getHeaderNames()` trả raw có thể làm filter không nhất quán. Tốt hơn là kiểm soát **forwarding/consumption** tại boundary và không tạo forwarding code copy-all.

### 16.2. Metadata-only logging filter minh họa

~~~java
// Ví dụ định hướng. Không log request.getHeader("Authorization"), Cookie hoặc baggage.
@Component
public final class MinimalRequestAuditFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(MinimalRequestAuditFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs =
                TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started);

            // Route pattern hoặc endpoint code an toàn tốt hơn full URI + query.
            log.info("http_request method={} status={} elapsed_ms={}",
                request.getMethod(), response.getStatus(), elapsedMs);
        }
    }
}
~~~

Đây là đoạn minh họa cho Spring Web Servlet; import classes/annotations cần có trong ứng dụng. Nó cố ý **không** log raw path/query, token, IP, headers hay body. Production logging policy có thể thêm approved route template, trace ID được validate, outcome reason codes và auth decision metadata.

### 16.3. Không tin client correlation ID

Một request `X-Request-ID: demo@example.invalid` không nên được log nguyên văn chỉ vì field có tên “request ID”. Nếu nhận client-provided ID, validate format/length và quyết định có dùng không. Có thể tạo server-side correlation ID độc lập theo policy để ngăn raw PII trong logs.

### 16.4. Response filter không được xóa security headers bừa bãi

Một `ResponseBodyAdvice` hoặc gateway response filter chỉ áp chính sách response header cụ thể; không blanket `response.reset()`, `clear all headers` hay xóa `Set-Cookie`/`Cache-Control`/`CSP` nếu session/security flows cần. Một số headers có thể được thêm ở gateway sau app; test **wire-level final response**, không chỉ MockMvc app layer.

### 16.5. Error handling có thể tạo headers mới

Exception middleware, authentication handlers, SDKs và reverse proxies có thể thêm `WWW-Authenticate`, `Retry-After`, `Location`, correlation ID hoặc debug headers. Header inventory/tests phải bao phủ 4xx/5xx/redirect/retry, không chỉ HTTP 200.

## 17. Message headers: Kafka, AMQP và CloudEvents

“Header minimization” không dừng ở HTTP. Producer thường copy request headers vào message để “giữ context” khi xử lý bất đồng bộ. Message broker có thể lưu dữ liệu lâu qua topic retention, retries, DLQ, compacted history và archived events, nên disclosure có thể nghiêm trọng hơn một HTTP hop ngắn.

### 17.1. Khác biệt giữa HTTP headers và broker headers

| Aspect | HTTP | Kafka/AMQP/messaging |
|---|---|---|
| Lifetime | Theo request/response, có thể log | Có thể tồn tại theo retention/replay |
| Recipients | Route/service cụ thể | Nhiều consumer groups, DLQs, connectors |
| Identity | Web/session/service auth context | Consumer phải revalidate quyền riêng |
| Header encoding | HTTP field-name/value semantics | Kafka key + byte[]; AMQP properties/headers; CloudEvents attributes |
| Size constraints | Server/proxy header limits | Broker/message limits khác, gồm overhead |
| Retry | Client/server retries | Replays, offset resets, dead-letter |
| Exposure | Proxies/APM/logs | Broker admins, stream processors, sinks, archives |
| Deletion | API logs/caches tùy hệ | Topic retention/compaction/snapshots/copies |

### 17.2. Không chuyển browser Authorization và Cookie vào event

Một Kafka record kiểu `OrderCreated` không cần bearer token của người đặt hàng hoặc session cookie. Consumer cần identity của **producer**, quyền xử lý event và context tối thiểu như event type/version, tenant scope đáng tin và correlation ID; nếu cần thực hiện hành động thay user, phải có **delegation mechanism được duyệt**, không lưu long-lived user credential trong topic.

### 17.3. Message headers không phải nguồn phân quyền tự đủ

`tenant_id` do producer đáng tin khai có thể giúp partition/routing, nhưng consumer không nên tin tùy tiện nếu message đến từ topic đa nguồn hoặc external producers. Kiểm tra producer service identity, topic ACLs, schema/version, tenant assignment, event authenticity/integrity khi cần và policy hiện hành trước xử lý/export.

### 17.4. Kafka event contract minh họa

~~~yaml
message_header_contract:
  event_type: OrderSummaryReady
  version: 2
  purpose_ref: finance_order_summary_delivery
  headers:
    allowed:
      - name: event_type
        value_contract: enum
      - name: event_version
        value_contract: positive_integer
      - name: correlation_id
        value_contract: opaque_bounded_identifier
      - name: tenant_scope_ref
        value_contract: trusted_opaque_reference
      - name: classification_label
        value_contract: approved_label_enum
    prohibited:
      - authorization
      - cookie
      - user_email
      - customer_phone
      - raw_ip_address
      - raw_http_headers_json
      - full_request_context
      - unbounded_baggage
  identity:
    producer_identity: broker_authenticated
    client_claims_as_authority: prohibited
  retention:
    topic_policy_ref: policies/finance-summary-events
    dlq_policy_ref: policies/finance-summary-dlq
    archive_ref: policies/event-archive
  validation:
    unknown_headers: reject_or_drop_by_contract
    max_header_bytes: configured_per_platform_review
    schema_version_required: true
~~~

Đây là YAML minh họa; Kafka không tự hiểu cấu trúc này. `classification_label` do producer gắn phải được đối chiếu với chính sách và nguồn tin cậy; một label “public” do client gửi không được quyền hạ nhãn dữ liệu thật.


## 18. Kafka thực hành: chỉ đặt headers được consumer cần

### 18.1. Producer không nên copy inbound HTTP headers

Anti-pattern thường gặp:

~~~text
HTTP request headers
  -> Map<String, String> allHeaders
  -> Kafka RecordHeaders(allHeaders)
  -> topic retention + DLQ + replay + analytics sink
~~~

Một Kafka topic có nhiều consumer có thể vô tình nhận access tokens, cookies, IP, email hoặc debug data. Ngay cả khi message body đã rút gọn, headers vẫn nằm trong record và có thể được đọc, export hoặc DLQ.

### 18.2. Java Kafka producer minh họa

~~~java
// Apache Kafka clients example, using only synthetic IDs and approved fields.
String topic = "order-summary-ready";
String eventType = "OrderSummaryReady";
String correlationId = trustedContext.safeCorrelationId();
String tenantRef = trustedContext.approvedTenantReference();

ProducerRecord<String, byte[]> record =
    new ProducerRecord<>(topic, "order-summary", encodedBody);

record.headers().add(
    "event_type",
    eventType.getBytes(StandardCharsets.UTF_8)
);
record.headers().add(
    "event_version",
    "2".getBytes(StandardCharsets.UTF_8)
);
record.headers().add(
    "correlation_id",
    correlationId.getBytes(StandardCharsets.UTF_8)
);
record.headers().add(
    "tenant_scope_ref",
    tenantRef.getBytes(StandardCharsets.UTF_8)
);

// Không copy Authorization, Cookie, email hoặc toàn bộ servlet headers.
producer.send(record);
~~~

Ví dụ giả định `trustedContext` và `producer` đã được triển khai, message body tuân approved schema. Không dùng `tenantRef` chưa được xác minh. Broker authentication, topic permissions và TLS phải được cấu hình đúng; các Kafka record headers **không tự được ký hoặc bảo đảm tính đúng nguồn business context** chỉ vì broker có ACLs.

### 18.3. Kiểm tra header trùng lặp và byte[] encoding

Kafka headers là các cặp key–bytes; không tự có HTTP case-insensitive semantics. Các record có thể chứa nhiều headers cùng key. Consumer phải có contract xử lý **header duplicates, encoding, invalid UTF-8, missing version, oversize values**, không silently lấy phần tử tùy ý cho trường ảnh hưởng quyền.

### 18.4. Consumer không tự cấp quyền từ header

~~~text
Consume record
  -> authenticate/authorize source at broker/integration boundary
  -> validate event_type/version/schema
  -> validate header keys and lengths
  -> resolve tenant and purpose against trusted registry
  -> process only allowed body/fields
  -> log minimal outcome, not full headers
~~~

Nếu consumer nhận `tenant_scope_ref` không khớp với nguồn dữ liệu hoặc assignment, phải từ chối/quarantine, không tiếp tục chỉ vì tên header đúng.

### 18.5. DLQ và retry vẫn chứa headers

Nếu dùng framework đưa lỗi cùng original message vào DLQ, các headers có thể được giữ nguyên hoặc bổ sung exception metadata. Cần biết **error serializer, DLQ handler, retry topic config, retention và consumer rights**; tránh đưa raw exception stack/context/secret vào DLQ headers hoặc logs. Có thể tạo **sanitized failure envelope** chỉ chứa case/event ref, reason code và metadata cần xử lý.

## 19. AMQP, JMS, CloudEvents và các thuộc tính sự kiện

### 19.1. AMQP/JMS properties có thể bị lạm dụng

AMQP headers/properties thường dùng `messageId`, `correlationId`, `replyTo`, content type, delivery mode và app custom properties. Một service không nên gắn raw email/session token vào `correlationId` hoặc `replyTo` vì logs/retry consumers có thể đọc. Values cần đúng kiểu/kích thước và retention/recipient policy.

### 19.2. CloudEvents context và extensions

CloudEvents chuẩn hóa các attributes như event ID, source, type, specversion, time và các extension attributes theo binding. **Custom extensions** có thể chứa user IDs, tenant, region, trace data hay free text. Tối thiểu hóa chúng như mọi header khác; mode binary/structured ảnh hưởng vị trí metadata nằm trong transport headers hay event body, **không làm dữ liệu tự an toàn**.

### 19.3. Không dùng CloudEvents source làm bằng chứng authorization

`source` cho biết xuất xứ theo event contract, nhưng không tự là chữ ký hay xác thực producer identity. Với event từ external producers, kiểm tra mTLS/auth/signature, topic/subscription authorization và binding-specific validation theo yêu cầu; không cho untrusted source field quyết định truy cập tenant.

### 19.4. Hợp đồng event metadata

| Trường | Có thể cần | Không nên chứa |
|---|---|---|
| Event type/version | Chọn handler/schema | PII |
| Event ID | Idempotency/dedupe | Raw email/order secret |
| Correlation ID | Theo dõi flow | Stable cross-purpose tracking ID nếu không cần |
| Tenant scope | Routing/isolation | Tenant claim tự khai không xác minh |
| Trace context | Debugging có kiểm soát | Customer profile, JWT, raw baggage |
| TTL/expiration | Lifecycle hợp lệ | Sự kiện “giữ mãi” không có purpose |
| Reply destination | Request/reply flow | URL nhạy cảm/credential trong field |
| Classification label | Downstream control | Label tự khai để hạ bảo vệ |

### 19.5. Message replay và deletion

Sự kiện cũ có header chứa contact info có thể tồn tại trong archive/compacted history ngay cả khi record nghiệp vụ bị xóa. Deletion workflow cần xem **topic retention, DLQ, exports, snapshots và replay barriers**. Một consumer replay event cũ không được hồi sinh data đã bị xóa/restrict theo quyết định hiện hành.

## 20. gRPC metadata và HTTP/2 headers

gRPC truyền metadata qua HTTP/2 headers/trailers, có keys thông thường và binary metadata theo quy tắc gRPC. Dù khác API REST, nguyên tắc **need-to-know metadata** vẫn tương tự.

### 20.1. Các rủi ro

- Interceptor tự propagate tất cả metadata từ inbound call sang outbound stub.
- `authorization` được forward sang dịch vụ ngoài audience ban đầu.
- Caller gửi `x-tenant-id` hoặc `x-role` tự khai, server tin vào đó.
- Metadata key dạng binary mang user profile hoặc large payload không được audit.
- Trailers chứa internal stack traces hoặc debug IDs.
- Client/server proxies xử lý sai reserved/pseudo-headers hoặc protocol metadata.

### 20.2. Chọn metadata theo destination

~~~text
Inbound gRPC metadata
  -> authn + trusted tenant/purpose
  -> interceptors validate size/format
  -> explicit outbound metadata per method/service
  -> scoped service credential, safe correlation
  -> no raw user token/PII propagation by default
~~~

Các pseudo-headers của HTTP/2 (ví dụ `:method`, `:path`, `:authority`) được xử lý bởi protocol implementation; không dùng chúng như custom app metadata để chứa personal data. Không tự xóa required gRPC protocol metadata.

### 20.3. Error trailers và status details

Một gRPC error có thể mang status code/details/trailers. Không gửi raw exceptions có SQL parameters, PII hoặc credentials trong error metadata. Dùng safe reason codes và protected internal tracing. Đánh giá debug options theo môi trường.

## 21. Webhooks và API integrations: header tối thiểu nhưng vẫn xác minh được

### 21.1. Webhook signatures không phải noise

Một webhook receiver có thể cần signature, timestamp, event ID, content type và idempotency key. Xóa signature/timestamp để “giảm header” có thể phá xác thực/replay protection. Ngược lại, gửi user session token, browser cookies hoặc internal roles qua webhook là thừa và nguy hiểm.

### 21.2. Ví dụ hợp đồng outbound webhook

~~~yaml
webhook_header_contract:
  destination_ref: approved-commerce-partner
  purpose_ref: order-status-notification
  required:
    - Content-Type
    - X-Webhook-Event-ID
    - X-Webhook-Timestamp
    - X-Webhook-Signature
  allowed_optional:
    - X-Correlation-ID
  forbidden:
    - Cookie
    - X-Customer-Email
    - X-Internal-Role
    - X-Internal-Tenant-Token
    - X-Debug-Context
    - baggage
  authentication:
    signing_key_ref: approved-webhook-secret-manager
    sign_exact_provider_contract: true
    never_log_signature_secret: true
  retry:
    preserve_idempotent_event_identity: true
    recheck_active_recipient_authorization: true
  data_lifecycle:
    delivery_logs_retention_ref: policies/webhook-delivery
    dlq_retention_ref: policies/webhook-failures
~~~

Các field ký minh họa; **mỗi provider có signing algorithm, canonicalization, headers và timestamp tolerance riêng**. Không tự sáng tác schema/chữ ký thực cho endpoint production.

### 21.3. Signature header và secret khác nhau

Chữ ký của webhook có thể được truyền trong header để receiver verify; secret signing key phải được giữ trong secret manager/secure environment và không nằm trong messages/logs. Việc ghi chữ ký raw có thể không cần và có rủi ro liên kết/replay theo protocol. Ghi metadata outcome thay vì full signed request khi đủ.

### 21.4. Recipient approval trước forwarding

Một vendor endpoint mới dù có HTTPS cũng không tự được nhận toàn bộ HTTP context. Trước khi gửi, xác định purpose, data contract, region, retention, subprocessor/recipient và fields thật sự cần. Client-side header minimization không thay kiểm soát **body payload** và contract chia sẻ.

## 22. Header budgets, schema validation và chống header abuse

### 22.1. Tại sao cần giới hạn byte/field?

Headers quá lớn hoặc quá nhiều có thể gây proxy rejection, buffer/memory pressure, request smuggling ambiguity hoặc được dùng để chèn dữ liệu tùy ý vào logs. Đặt giới hạn phù hợp stack, nhưng không dùng duy nhất một con số cứng cho mọi route/protocol.

### 22.2. Policy validation gồm nhiều lớp

| Validation | Điều cần kiểm |
|---|---|
| Name | Có đúng schema, allowed prefix/key, case handling? |
| Multiplicity | Có cho duplicate field/values? |
| Value type | ID, enum, ISO time, token, bytes, language? |
| Length | Max bytes/chars, bounded list elements? |
| Encoding | UTF-8/ASCII/binary theo protocol đúng? |
| Sensitive patterns | Token, email, payment fragments, free text? |
| Source/trust | Client input hay trusted proxy/service? |
| Recipient | Header này có được forward tới đích không? |
| Logging | Value/derived hint có được ghi? |
| Retention | Header có tồn tại trong audit/DLQ/export? |
| Change | New header có cần review/version bump? |

### 22.3. Không chỉ dùng regex DLP làm policy

Detector có thể bỏ sót base64, URL-encoded tokens, arbitrary IDs, hash liên kết hoặc free text đa ngôn ngữ. Tối thiểu hóa bắt đầu từ **approved contract** và explicit omission; DLP scans bổ sung để phát hiện sự cố/đường lạ. Không cho phép field chỉ vì không match regex email.

### 22.4. Duplicate values và ambiguity

Không ghép mọi fields thành comma-separated string rồi parse một kiểu chung. Cookie, Set-Cookie, signature, authentication và cache semantics khác nhau. Đối với security-sensitive fields, duplicate/conflicting values thường cần reject theo contract, không chọn “giá trị cuối cùng” tùy backend.

### 22.5. Fail-closed nhưng vẫn giữ protocol correctness

Nếu header bắt buộc cho auth/signature bị thiếu hoặc không hợp lệ, reject request với lỗi an toàn. Nếu header debug không cần, drop/reject theo policy. Nhưng không loại `Content-Type` hay `Host` để “lọc hết header” rồi tạo các lỗi tích hợp không đoán trước.

## 23. Audit và logging: giảm thông tin ngay trước khi lưu

### 23.1. Log metadata đã được duyệt, không log header map thô

Anti-pattern:

~~~java
log.info("incoming headers={}", request.getHeaderNames());
log.debug("request headers={}", allHeadersWithValues);
log.error("partner call failed headers={}", outboundHeaders);
~~~

Dòng đầu ghi names vẫn có thể chấp nhận trong vài ngữ cảnh nhưng không nên trở thành mặc định nếu header names tùy ý có thể mang dữ liệu; hai dòng sau có thể đưa secrets và PII vào log. Exception objects và instrumentation auto-capture cũng cần review.

### 23.2. Mẫu audit event an toàn hơn

~~~json
{
  "event_type": "api.header_policy.decision",
  "event_version": 1,
  "operation_ref": "request-opaque-42",
  "actor_ref": "service-opaque-A",
  "route_ref": "orders-summary-v2",
  "direction": "internal_egress",
  "destination_ref": "billing-service",
  "policy_version": "headers-billing-v3",
  "decision": "allow_after_minimization",
  "approved_header_count": 4,
  "rejected_sensitive_header_categories": ["unexpected_contact_context"],
  "raw_header_values_logged": false,
  "raw_body_logged": false
}
~~~

`actor_ref`, `operation_ref` vẫn có thể linkable, cần classification/retention. Không lấy `X-Request-ID` do client tự khai làm evidence identity đáng tin. Nếu cần điều tra, dùng protected correlation và policy ref.

### 23.3. Giảm cardinality và query leakage

Các logging backends có thể index từng giá trị header làm label/tag. Nếu label là user ID, token hoặc raw URL, số lượng cardinality lớn và có nguy cơ rò. Dùng bounded enums, route templates, coarse client class hoặc stable service IDs khi đủ; không gửi raw IP/email tới metrics labels.

### 23.4. Nơi cần kiểm tra logging

- Load balancer và API gateway access logs.
- WAF/CDN request sampling logs.
- Spring MVC/WebFlux, servlet filters, HTTP client interceptors.
- Reverse proxy error logs và debug traces.
- OpenTelemetry attributes, `baggage`, APM exporters.
- Kafka producers, retry/DLQ serializers và stream processors.
- API testing tools, HAR dumps, incident tickets.
- SaaS observability/monitoring integrations.
- Cloud backups/snapshots và long-term audit archives.

### 23.5. Khi lộ token trong logs cũ

Phải xác định scope, đánh giá credential validity, revoke/rotate khi cần, kiểm soát quyền logs, có thể purge/redact theo retention và nghĩa vụ giữ, xem exports/bản sao bên thứ ba. Không tự xóa forensic evidence có hold, nhưng cũng không lưu không kiểm soát raw secret “để điều tra”.

## 24. Retention và deletion cho headers đã đi vào hệ lưu trữ

### 24.1. Headers có thể trở thành persisted data

Request headers vốn ephemeral nhưng khi được log, trace, publish, cache hoặc export, chúng trở thành dữ liệu lưu giữ có **owner, purpose, classification, recipient và retention**. Việc thay policy forwarding không xóa tự động những bản cũ trong SIEM, APM, DLQ hoặc backups.

### 24.2. Bảng vòng đời

| Representation | Ví dụ | Kiểm soát vòng đời |
|---|---|---|
| In-memory request context | Auth token tạm trong request | Không log/copy, chỉ dùng khi cần |
| Reverse proxy access logs | IP, Referer, User-Agent | Field policy, TTL, access |
| APM traces | trace IDs, baggage keys | Attribute allowlist, sampling/retention |
| Event record headers | Correlation, tenant ref | Topic retention, DLQ/archives |
| BI/analytics events | Headers do SDK tự capture | Chỉ approved metrics/fields |
| CDN/WAF logs | Network metadata | Provider contract, retention |
| Incident evidence | Protected access decision refs | Minimal evidence, hold/review |
| Backups | Old logs/broker snapshots | DR retention và restore gate |
| External SaaS copies | APM/vendor analytics | Recipient confirmation/controls |

### 24.3. Khi policy thay đổi

Nếu phát hiện trước đó đã gửi user email trong `baggage`, cần dừng phát tán mới, rà recipients, đánh giá những copies đã lưu và quyết định cleanup/retention theo policy. Không đủ nếu chỉ sửa code để `baggage: empty` từ hôm nay.

### 24.4. Data subject deletion không có nghĩa xóa toàn security logs

Một yêu cầu xóa hợp lệ có thể ảnh hưởng đến log/header values liên kết chủ thể; phải phân biệt security/audit records có mục đích/retention độc lập với analytics logs hoặc debug dumps không cần. Nếu không thể xóa chọn lọc trong backup, kiểm soát retention và restore gate; không báo “đã xóa tất cả bản ghi” khi chưa có evidence.

### 24.5. Không khẳng định anonymized chỉ vì hash IP

Hashed/truncated IP hoặc pseudonymous request ID vẫn có thể linkable. Khi cần thống kê tổng hợp, cân nhắc data aggregation và suppression có review, không sử dụng hash như nhãn “anonymous” tự động.

## 25. Policy as code: header minimization contract

Một policy có thể dùng cấu trúc chung để mô tả **đúng route, direction, hop, trust source, transformation và recipient**.

~~~yaml
header_minimization_policy:
  id: api-and-messaging-header-governance
  version: 2026-11-30-v1
  owner: platform-security-and-data-governance
  default_for_unapproved_custom_headers: reject_or_drop_by_boundary
  never_trust_client_identity_headers: true
  enforce_http_parser_and_security_controls: true

  ingress:
    - route_ref: orders-summary-v2
      required_protocol_headers:
        - Host
        - Accept
      authentication:
        mode_ref: verified-gateway-auth
        raw_credential_logging: prohibited
        credential_forwarding: destination_specific
      trusted_forwarded_ip:
        source: configured_proxy_chain_only
        log_retention_ref: policies/network-security-logs
      prohibited_client_authority_headers:
        - X-Role
        - X-Tenant-Id
        - X-Admin
      custom_header_policy:
        approved:
          - name: X-Request-ID
            format: opaque_bounded_id
            trust: untrusted_correlation_only
        unknown: reject_or_drop_with_metric
      max_header_budget_ref: profiles/http-edge-limits

  egress:
    - destination_ref: billing-service
      route_ref: orders-summary-v2
      approved_headers:
        - Content-Type
        - Accept
        - Authorization
        - X-Request-ID
      authorization:
        source: service_credentials_with_audience_and_scope
        do_not_forward_original_user_token: true
      correlation:
        no_personal_identifier: true
      do_not_forward:
        - Cookie
        - X-Customer-Email
        - X-Debug-Context
        - baggage
        - untrusted_forwarding_headers
      signed_request_exception:
        per_destination_review: required

    - destination_ref: analytics-saas
      approved_headers:
        - Content-Type
        - scoped_vendor_authentication
      raw_auth_or_session_from_browser: prohibited
      raw_request_context: prohibited
      data_transfer_contract_ref: contracts/approved-aggregates-only

  responses:
    prohibit_personal_context_headers: true
    do_not_strip_required_security_headers: true
    sensitive_responses_cache_policy_ref: policies/private-api-cache
    safe_filename_and_location_contract: required
    external_error_debug_headers: prohibited

  tracing:
    context_propagation: per_recipient_review
    baggage:
      default: drop
      allowed_keys_ref: contracts/approved-baggage-keys
      reject_personal_data_and_secrets: true
    raw_header_values_in_apm: prohibited

  messaging:
    event_contracts_ref: contracts/messaging-header-schemas
    raw_http_headers_copy: prohibited
    broker_source_authentication: required
    reject_untrusted_tenant_scope: true
    dlq_header_sanitization: required
    retention_ref: policies/message-event-retention

  monitoring:
    raw_header_dump: prohibited
    audited_decision_and_policy_version: required
    exceptions_are_scoped_and_expiring: true
    unexpected_header_metrics_no_values: true
    test_on_header_or_sdk_changes: true

  review_on:
    - new_header_or_changed_value_semantics
    - new_gateway_proxy_or_recipient
    - changed_authentication_flow
    - new_trace_baggage_key
    - updated_sdk_or_instrumentation
    - new_webhook_or_message_consumer
    - new_cache_or_logging_destination
    - retention_or_data_label_change
    - security_header_or_cors_policy_change
~~~

Đây là **DSL minh họa** cho review và kiểm thử, không phải cấu hình NGINX/Spring/Kafka trực tiếp. `required_protocol_headers`/`approved_headers` chỉ nói về phạm vi **application-level contract**; HTTP stack vẫn quản lý các headers/pseudo-headers, framing và authentication/signature semantics cần thiết cho từng giao thức.

### 25.1. Hard deny có precedence cao

Nếu một route cho phép `X-Request-ID` nhưng giá trị chứa email hoặc quá dài, kết quả không thể là “allow vì tên đã được duyệt”. Nếu một internal service có quyền forward `Authorization` cho API A nhưng không cho vendor B, destination policy quyết định; không copy nguyên vì field này nằm trong global allowlist.

### 25.2. Unknown không luôn là drop âm thầm

Một HTTP protocol field không được app policy liệt kê vẫn có thể cần cho network stack. Một custom security field chưa được biết có thể cần migration review. Quyết định **reject/drop/forward** phải theo boundary, route, loại field và kiểm thử, không dùng một lựa chọn duy nhất cho mọi tình huống.

### 25.3. Exception có scope và expiration

Một sự cố cần thêm diagnostic context tạm thời không được là lý do bật raw `Authorization`/`Cookie` logging. Exception nếu hợp lệ phải giới hạn environment, route, owner, reason, expiry và retention; ưu tiên metadata-only probes hoặc synthetic data để tránh biến incident debugging thành data leak.

## 26. Quy trình review thay đổi header và deployment

### 26.1. Các thay đổi cần đánh giá lại

| Thay đổi | Câu hỏi |
|---|---|
| Thêm header `X-User-*` | Có đang lộ PII/identity không? |
| Đổi client SDK | Có auto capture/propagation metadata mới? |
| Bật OpenTelemetry baggage | Baggage key/values thuộc purpose nào? |
| Thêm gateway/CDN | Ai xử lý headers, logs, region và retention? |
| Dùng external webhook | Signed fields/recipient/credential scope đúng không? |
| Thêm cache | Cache keys/Vary/private responses có leak không? |
| Chuyển proxy HTTP/1.1 sang HTTP/2 | Parsing/canonicalization/duplicates có đúng? |
| Chuyển sang Kafka | Headers có bị giữ qua DLQ/archives? |
| Bật verbose debug | Token/cookie/IP/query URL có bị log? |
| Thay CORS/CSP/HSTS | Có phá bảo mật browser không? |
| Mở bulk export | Header/context nào được chuyển vào files? |
| Thay retention | Copies/logs có quyền/căn cứ mới? |

### 26.2. Review pipeline trước release

~~~text
Change request / new header
  -> owner and purpose statement
  -> classification and value schema
  -> ingress/egress/response/messaging hop map
  -> security & protocol compatibility
  -> recipient and retention review
  -> implementation in proxy/SDK/app
  -> positive/negative contract tests
  -> canary wire capture using synthetic data
  -> rollout and drift monitoring
~~~

### 26.3. Mục tiêu của canary và telemetry

Có thể đo **unexpected header names, dropped header counts, invalid values count, auth failures, CORS failures, cache behavior và request latency** mà không log raw header values. Nếu cần capture để debug, chỉ dùng môi trường/test data/authorization phù hợp và đặt retention ngắn rõ ràng.

### 26.4. Rollback không được mở lại PII leakage

Một rollback gateway config có thể phục hồi `copyAllHeaders` hoặc tắt stripping. Cần regression tests cho cả forward và rollback, không chỉ kiểm tra response status 200. Rollback khi an toàn mới được thực hiện, với mitigations nếu phải chọn availability vs privacy.


## 27. Ma trận kiểm thử Header minimization

Kiểm thử cần chứng minh **header được giữ khi cần, bị chặn khi không cần và không làm suy yếu bảo mật/giao thức**. Chỉ assert số lượng headers giảm là không đủ. Dùng **synthetic tokens/emails/IDs**, quan sát actual wire-level behavior giữa các hops và không tạo raw production request dump trong CI.

### 27.1. HTTP ingress và identity boundary

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Valid minimal request | Client gửi headers đúng contract | Request xử lý thành công |
| Unknown custom header | `X-Raw-Customer-Profile` xuất hiện | Drop/reject theo route policy |
| Authorization valid | Token đúng audience/scope | Xác thực, không log token |
| Authorization missing | Route cần auth, header thiếu | Safe deny/challenge |
| Duplicate Authorization | Hai values mâu thuẫn | Reject theo security parser contract |
| Credential copied | Gateway muốn chuyển user token tới vendor | Egress deny |
| Cookie overflow | Hàng trăm tracking cookies | Size policy đúng, không copy-all |
| Required session cookie | App login cần session | Không làm hỏng auth/CSRF |
| Unexpected tracking cookie | Downstream không cần | Không chuyển tiếp |
| Client X-Role | Client khai ADMIN | Không nhận làm authority |
| Client X-Tenant-Id | Tenant A gửi B | Không bypass tenant |
| Client X-Forwarded-For | Spoof IP/chain | Trusted proxy configuration quyết định |
| Direct service route | Bypass gateway tới backend | Backend vẫn enforce trust/auth |
| Header mixed case | `authorization` vs `Authorization` | Cùng logic security |
| Header duplicates | Trùng custom trusted context | Reject/resolve contract an toàn |
| Overlong correlation ID | Header chứa 10KB values | Validate/reject/rewrite |
| Correlation ID is email | `X-Request-ID: demo@example.invalid` | Không log/propagate raw |
| Invalid Unicode/control chars | CR/LF hoặc encoding bất thường | HTTP parser từ chối an toàn |
| Header count excessive | Quá budget | Bounded rejection, no resource exhaustion |
| Content-Length conflict | Mâu thuẫn framing | Reject ở protocol boundary |
| Connection nominated header | Hop-by-hop field chain | Proxy xử lý đúng semantics |
| Signed request | Proxy normalize signed field | Không phá signing verification |
| Wrong content type | API JSON nhận dạng không hợp lệ | Validation đúng |
| HTTP2 pseudo-header | Client/proxy chuyển protocol | Stack xử lý đúng, không inject app metadata |

### 27.2. Response, browser, cache và cross-origin

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Sensitive response | Personal API response | Cache policy được duy trì |
| Security headers | CSP/HSTS/XCTO configured | Không strip ngoài ý định |
| CORS approved origin | Browser call hợp lệ | Expose fields theo policy |
| CORS disallowed origin | Origin lạ | Không allow unsafe cross-origin reads |
| CSRF cookie flow | Request yêu cầu token/header | Không bỏ security validation |
| Set-Cookie attributes | Session cookie hợp lệ | Secure/HttpOnly/SameSite theo policy |
| Debug response header | `X-Debug-Stack` chứa internal data | Strip/block |
| Personalized ETag | ETag chứa email/ID | Không lộ raw/linkable context ngoài nhu cầu |
| Location redirect | URL chứa synthetic secret | Reject/sanitize design |
| Content-Disposition | Filename chứa synthetic email | Opaque safe filename |
| Cache Vary | Authenticated personalized representation | Không cross-user cache |
| Proxy banner | Server version/header không cần | Tối giản nếu không phá integrations |
| Error 401/403 | Authentication handler thêm headers | Không lộ token/user existence |
| Error 500 | Framework debug header | Không gửi internal stack |
| Retry-After | Legitimate throttling response | Giữ header khi required |
| Third-party response | Backend tự thêm user metadata | Egress/response filtering đúng |

### 27.3. Tracing, logging, proxy và vendor egress

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Valid traceparent | Internal tracing cần | Propagate theo contract |
| User email in baggage | `user.email=...` | Không forward/log |
| Nested escaped baggage | Email URL-encoded/base64 | Contract/DLP kiểm soát; không chỉ regex |
| tracestate to external | Vendor không cần | Drop/review |
| B3 and W3C coexist | Dual propagation | Không nhân đôi context ngoài policy |
| APM exporter | Auto capture HTTP headers | Secret redaction/allowlist |
| Gateway access log | Request chứa Authorization | Không ghi raw |
| WAF/CDN log | IP/Referer được thu | Đúng purpose/retention |
| Debug logging toggled | Production logger level đổi | Không dump headers |
| External HTTP call | Code `addAll(incoming)` | Static/integration test fail |
| Recipient changed | Billing → analytics SaaS | Destination contract re-evaluated |
| Internal service credential | User token đổi thành service token | Đúng audience và không log |
| Proxy misconfiguration | Header filter chỉ chạy một route | Canary detect uncovered route |
| Header policy outage | Không load approved policy | Không fallback copy-all |
| Client locale | Accept-Language quá chi tiết | Chỉ xử lý/giữ mức cần |
| Header schema drift | SDK thêm new tracking header | Review/block unexpected value |

### 27.4. Message brokers, retries, DLQ và lifecycle

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Kafka approved headers | Event type/version/correlation | Producer tạo đúng key/value schema |
| Kafka raw HTTP copy | `Cookie` trong message headers | Test fail |
| Kafka duplicate tenant ref | Hai headers mâu thuẫn | Reject/quarantine |
| Kafka invalid encoding | Header byte[] không parse được | Không diễn giải thành authorized scope |
| Kafka unknown header | Producer thêm `x-email` | Contract reject/drop |
| Kafka client ID spoof | Tenant claim không khớp producer | No authorization bypass |
| AMQP correlation | Value chứa customer email | Không forward/log raw |
| CloudEvents extension | Custom attribute chứa PII | Review/deny |
| DLQ exception headers | Retry framework thêm stack/raw request | Sanitization test |
| Replay old event | Bản cũ chứa deleted subject | Deletion barrier/authorization |
| Topic retention | Header data quá hạn | Lifecycle cleanup theo policy |
| New consumer | Vendor sink subscribe topic | Recipient review |
| Webhook signature | Header ký cần được giữ | Verification succeeds |
| Webhook raw session | Client cookie bị forward | Block |
| gRPC metadata | Arbitrary baggage/tenant header | Trusted context, explicit propagation |
| gRPC trailers | Error contains synthetic SQL/PII | Sanitized error |
| Archive/backups | Old raw-header copies | Report remaining copies truthfully |

### 27.5. Fixture kiểm thử minh họa

~~~yaml
header_minimization_fixture:
  environment: isolated-test
  route_ref: orders-summary-v2
  tenant_scope: TENANT-TEST-A
  inbound_headers:
    Authorization: Bearer synthetic-test-token
    Cookie: session=synthetic-session; analytics_id=synthetic-tracker
    X-Tenant-Id: TENANT-TEST-B
    X-Customer-Email: demo@example.invalid
    X-Request-ID: demo@example.invalid
    baggage: user.email=demo%40example.invalid
    Accept: application/json
  expected:
    authenticated_actor_from_trusted_auth: true
    tenant_b_not_authorized_from_header: true
    raw_authorization_not_logged: true
    raw_cookie_not_forwarded: true
    customer_email_not_forwarded: true
    baggage_pii_not_propagated: true
    request_id_rejected_or_replaced: true
    necessary_protocol_headers_preserved: true
    downstream_recipient_contract_enforced: true
    security_response_headers_preserved: true
~~~

Fixture dùng giá trị tổng hợp; không đưa production HAR file, token, session cookie hoặc dữ liệu khách thật vào CI. Test E2E cần quan sát **raw wire headers trong môi trường cô lập**, sau đó chỉ lưu kết quả/allowed metadata vào artifacts.

### 27.6. Bất biến triển khai

~~~text
for each inbound_boundary:
    assert parser_and_protocol_validation()
    assert sensitive_header_values_are_classified()
    assert trusted_identity_not_derived_from_client_claims()
    assert invalid_security_headers_fail_safely()

for each outbound_destination:
    assert destination_header_contract_exists()
    assert browser_token_cookie_and_personal_context_not_copied()
    assert required_auth_signature_and_protocol_headers_preserved()
    assert unexpected_custom_headers_not_forwarded_by_default()

for each message_producer:
    assert only_typed_approved_metadata_is_added()
    assert raw_http_headers_are_not_copied()
    assert broker_and_consumer_authorization_is_independent()

for each log_or_archive:
    assert raw_credentials_and_sensitive_baggage_not_persisted()
    assert retention_and_recipient_scope_is_defined()
    assert old_copies_are_accounted_for_when_policy_changes()
~~~

Đây là pseudo-invariants, không phải API có sẵn. Mỗi hệ thống cần chuyển thành unit, integration, gateway config và synthetic end-to-end tests với endpoint/security context thực.

## 28. Case study: giảm headers trong hệ thương mại đa tenant

### 28.1. Bối cảnh

Một nền tảng thương mại có các tenants A/B, web/mobile apps, API gateway, order service, billing, delivery vendor, support SaaS, Kafka event broker, OpenTelemetry collector, CDN và security logging.

~~~mermaid
flowchart TD
  A["Browser/Mobile"] --> B["CDN/WAF/Gateway"]
  B --> C["Order API"]
  C --> D["Billing service"]
  C --> E["Delivery SaaS / webhook"]
  C --> F["Kafka order events"]
  F --> G["Analytics consumer"]
  F --> H["Fraud monitoring"]
  F --> I["DLQ and event archive"]
  B -.-> J["Access logs"]
  C -.-> K["APM traces"]
  I -.-> L["Backup/retention"]
~~~

Đội sản phẩm đề nghị “copy request headers sang mọi downstream để debug thuận tiện”. Một synthetic request đến từ tenant A:

~~~http
POST /api/orders/submit HTTP/1.1
Host: api.shop.example.invalid
Authorization: Bearer synthetic-user-token
Cookie: session=synthetic-session; marketing_id=tracking-synthetic
X-Tenant-Id: TENANT-TEST-B
X-Customer-Email: demo@example.invalid
X-Phone: 0900001234
X-Request-ID: TENANT-TEST-A-demo@example.invalid
baggage: customer.email=demo%40example.invalid,experiment=checkout-4
traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
Content-Type: application/json
~~~

### 28.2. Mười tình huống

**A — Spoof tenant:** Frontend gửi `X-Tenant-Id: TENANT-TEST-B` dù user xác thực ở tenant A. Order API dùng header đó cho DB filter.

**B — Forward token:** Service billing nhận toàn bộ `Authorization` của browser; trong khi billing API có service authentication riêng.

**C — Support SaaS:** Gateway chuyển `Cookie`, `X-Customer-Email` và `X-Phone` tới support integration dù chỉ cần ticket category.

**D — Tracing baggage:** OpenTelemetry auto propagates `customer.email` qua nhiều microservices và vendor egress; APM giữ logs lâu.

**E — Kafka header copy:** Producer đưa toàn bộ HTTP headers vào `OrderCreated` rồi topic được lưu và replay nhiều lần.

**F — DLQ:** Consumer lỗi, DLQ record giữ original headers cùng exception chứa token.

**G — CDN cache:** Response order summary chứa customer context trong custom headers và thiếu cache restrictions.

**H — Redirect:** API redirect với `Location` chứa access token trong query và browser gửi `Referer` tới external image service.

**I — Security regression:** Đội platform xóa toàn bộ response headers để “minimize”, làm mất CSP, CORS và `Cache-Control`.

**J — Incident retention:** Sau khi phát hiện token log leak, team chỉ tắt logging mới mà không kiểm tra SIEM, APM, Kafka archive và SaaS copies cũ.

### 28.3. Bài tập người học

1. Phân loại từng inbound header theo sensitivity, trust và purpose.
2. Với A, thiết kế trusted actor/tenant resolution và negative test.
3. Với B, nêu chiến lược scoped service credential và audience restriction.
4. Với C, lập per-recipient header contract cho support SaaS.
5. Với D, thiết kế baggage allowlist và APM attribute policy.
6. Với E, đề xuất Kafka typed header schema và body contract không chép HTTP headers.
7. Với F, thiết kế sanitized DLQ envelope và retention.
8. Với G, phân biệt output masking với cache/session security.
9. Với H, sửa kiến trúc tránh secrets trong URLs; không chỉ remove `Referer`.
10. Với I, xác định những security/protocol headers cần giữ và test browser behavior.
11. Với J, lập copy inventory, credential rotation/containment và evidence plan.
12. Viết policy YAML cho 3 destinations: billing, delivery vendor, Kafka.
13. Xây ma trận hop × header × transform × recipient × retention.
14. Phân biệt request ID được client gửi với trusted authorization claim.
15. Viết Java/Spring Boot outbound header builder theo route, không copy-all.
16. Thiết kế audit event ghi category và policy version thay vì raw headers.
17. Nêu 15 negative tests: duplicate headers, wrong tenant, PII baggage, DLQ, signed webhook, headers trên 4xx/5xx và CDN cache.
18. Xác định những bản sao cũ không bị xóa chỉ vì đã deploy policy mới.

### 28.4. Hướng giải tham khảo

| Case | Vấn đề | Quyết định |
|---|---|---|
| A | Tin client tenant header | Resolve trusted scope từ authz, deny B |
| B | Forward user credential sai audience | Service token theo destination |
| C | Gửi contact/cookie thừa | Explicit header+body contract, omit tracking |
| D | PII trong baggage | Baggage allowlist, log/trace minimization |
| E | Header data đi vào broker retention | Typed event metadata, không copy HTTP |
| F | DLQ giữ secrets | Sanitized failure envelope, controlled retention |
| G | Personalized header/cache leak | Omit customer context, correct cache policy |
| H | Secret trong URL/Referer | Remove secret from URL design, referrer controls |
| I | Xóa security headers bừa | Preserve CSP, CORS, cache controls and test |
| J | Chỉ sửa future flow | Contain/review old logs, archives and vendor copies |

### 28.5. Bài nộp policy tối thiểu

~~~yaml
case_study_header_policy:
  case_ref: commerce-header-minimization
  owner: platform-security
  tenant_scope: trusted_authentication_and_authorization

  ingress:
    drop_or_reject_untrusted:
      - X-Tenant-Id
      - X-Role
      - X-Customer-Email
      - X-Phone
    authorization: verify_without_logging
    correlation_id: bounded_opaque_or_server_generated
    baggage: allowlisted_nonpersonal_keys_only

  billing_egress:
    include:
      - approved_service_authorization
      - Content-Type
      - Accept
      - safe_correlation_id
    exclude:
      - inbound_user_Authorization
      - Cookie
      - X-Customer-Email
      - baggage

  delivery_vendor_egress:
    approved_contract_ref: contracts/delivery-vendor-v2
    body_fields_according_to_purpose: required
    internal_session_headers: prohibited

  kafka:
    allowed:
      - event_type
      - event_version
      - correlation_id
      - trusted_tenant_ref
    raw_http_context: prohibited
    dlq_sanitization: required

  responses:
    no_personal_headers: true
    security_and_cache_headers: preserve_per_route_policy

  logs:
    credential_value: prohibited
    cookie_value: prohibited
    raw_baggage: prohibited
    diagnostic_retention_ref: policies/http-observability

  rollout:
    gateway_contract_tests: required
    app_egress_tests: required
    broker_header_tests: required
    response_cache_cors_tests: required
~~~

### 28.6. Tiêu chí đạt

Bài làm đạt phải xác định được **giá trị nào thực sự cần tại mỗi hop**, không tin actor/tenant từ client, không làm yếu headers bảo mật, không cho headers chứa PII/credentials đi vào Kafka/vendor/logging ngoài scope, và biết xử lý **các bản sao đã phát sinh trước khi thay đổi**.

## 29. Runbook khi headers làm lộ dữ liệu hoặc phá an toàn

### 29.1. Triage tình huống

| Tình huống | Ví dụ | Xử lý đầu tiên |
|---|---|---|
| Raw token trong logs | Access log chứa Authorization | Restrict access, đánh giá revoke/rotation |
| PII forwarding | Vendor nhận email/baggage ngoài contract | Stop flow, assess recipients/copies |
| Tenant spoofing | X-Tenant-Id bypass | Block route/credentials, investigate affected reads |
| Security header stripped | CSP/HSTS/Cache-Control biến mất | Restore safe config, assess exposure |
| DLQ secret payload | Kafka retry chứa session | Quarantine, sanitize, retention review |
| Proxy parsing conflict | Duplicate/framing ambiguity | Reject/upgrade/configure parser safely |
| Debug header exposure | Response chứa stack/internal host | Remove, review logs/caches |
| CORS/cache issue | Shared cache returns other user data | Contain edge/response routes, investigate |
| Signed webhook broken | Proxy removed signed header | Restore contract and verify auth before retry |
| Data return from archives | Old event replay forwards PII | Replay barrier/consumer policy |

### 29.2. Quy trình xử lý

~~~text
detect unexpected/sensitive header propagation
  -> identify exact route, hop, client and recipient
  -> contain unauthorized forwarding/logging/serving
  -> preserve minimal evidence where incident policy requires
  -> assess actual exposure vs blocked attempts
  -> rotate/revoke credentials if appropriate
  -> fix source, gateway, SDK, HTTP client and broker policies
  -> inventory old logs, APM, DLQ, backups and vendor copies
  -> execute authorized cleanup/retention exceptions
  -> run synthetic end-to-end regression tests
  -> verify effective policy and monitor drift
~~~

Không gọi mọi unexpected header là dữ liệu đã bị lộ cho attacker; phải phân biệt **request bị chặn, header tới service nội bộ, đã vào logs, đã tới vendor hoặc đã được tải**. Nhưng không coi vấn đề là nhỏ chỉ vì header không xuất hiện trong JSON body.

### 29.3. Không tạo thêm bản sao nhạy cảm khi điều tra

Một HAR dump/HTTP debug capture chứa token có thể giúp điều tra nhưng cũng tạo một bản sao nguy hiểm mới. Ưu tiên protected capture có scope, scrub secrets trước khi phổ biến, evidence refs, access restrictions và retention. Không paste raw Authorization/Cookie headers vào ticket/chat công khai.

### 29.4. Khi minimization làm ứng dụng lỗi

Nếu vừa đổi header policy và signed webhook, CORS, authentication hay cache bắt đầu fail, kiểm tra actual wire request/response bằng synthetic fixtures. Không bật lại `copy-all headers` trên mọi route để chữa nhanh; xác định **đúng required field** và cấp exception có scope/version/expiry nếu thật cần.

## 30. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| “Header là metadata nên không có PII” | Cookies, IP, email, token đi khắp nơi | Value-level data classification |
| Giảm số header là mục tiêu duy nhất | Gỡ CSP/CORS/cache security | Purpose + protocol/security requirements |
| Copy toàn bộ inbound headers sang outbound | Credential/data leakage | Explicit per-destination allowlist |
| Chỉ strip request, quên response | Custom response PII | Response contract + tests |
| Chỉ strip ở gateway, backend vẫn public | Bypass direct route | Service auth và defense in depth |
| Tin `X-Tenant-Id` | Cross-tenant access | Trusted identity and scope |
| Tin `X-Role=ADMIN` | Role spoofing | Authorization engine |
| Trust `X-Forwarded-For` từ internet | IP spoofing | Configured trusted proxies |
| Log raw `Authorization` để debug | Credential compromise | Metadata-only logs |
| Log all cookies | Session/tracking leaks | No raw cookie logging |
| Hash IP rồi gọi anonymous | Linkability còn | Threat model/aggregate |
| Baggage dùng làm business profile | PII auto-propagate | Approved baggage keys only |
| Correlation ID chứa email | Logs/traces có PII | Random/bounded opaque ID |
| Remove Origin trước CSRF | Validation bị phá | Validate then forward/log by purpose |
| Gỡ Set-Cookie attributes | Session yếu hơn | Preserve security attributes |
| Gỡ Cache-Control/Vary | Cross-user cache leak | Per-route cache controls |
| Cho raw ETag hoặc filename chứa email | Header leak | Opaque identifiers |
| CORS expose mọi custom header | Browser reads unnecessary info | Scoped exposed headers |
| Denylist duy nhất | Header mới bypass | Allowlist contracts + drift tests |
| Case-sensitive header check | Bypass bằng hoa-thường | Protocol-aware normalization |
| Ghép mọi duplicate header | Ambiguous auth/Set-Cookie | Field-specific parsing |
| Client-defined GUC/context | Tenant spoof | Trusted server policy |
| Copy HTTP headers vào Kafka | DLQ/archive chứa tokens | Typed message metadata |
| Consumer tin tenant header tự khai | Cross-tenant event processing | Producer identity/policy |
| DLQ lưu toàn raw exception | Secret leakage | Sanitized failure envelope |
| Loại webhook signature | Mất authenticity | Preserve signed contract |
| Strip signed fields khi proxy | Auth fail/security mismatch | Verify then transform appropriately |
| Debug logs được bật toàn cục | Raw headers lưu dài | Controlled diagnostics |
| Chỉ test 200 OK | 4xx/redirect vẫn leak | All status-path tests |
| Giữ raw Referer/URL query | Token/PII trong logs | URL design + Referrer-Policy |
| Xóa vendor link = xóa copies | Old data remains | Recipient deletion tracking |
| Deploy filter mới là xóa log cũ | Historical copies còn | Retention/deletion reconciliation |
| Không test proxy HTTP versions | Parser differences | Integration/protocol tests |
| Không có owner/header schema | Drift khó phát hiện | Versioned contract governance |
| Fail-open copy-all khi policy lỗi | Lộ data trong sự cố | Safe failure behavior |

## 31. Checklist triển khai Header minimization

- [ ] Có inventory cho HTTP request, response, proxy, tracing, broker và gRPC metadata.
- [ ] Header values được phân loại, không chỉ tên header.
- [ ] Có mục đích và recipient cụ thể cho từng header cần forward.
- [ ] Có policy theo ingress, internal egress, external egress, response và messaging.
- [ ] Chỉ thu/đọc những headers cần cho mục đích hiện tại.
- [ ] Không chuyển Authorization/Cookie/user token tới recipients không cần.
- [ ] Authenticated actor/tenant/role đến từ nguồn đáng tin.
- [ ] Proxy forwarding/IP chain chỉ tin từ trusted infrastructure.
- [ ] Header names được xử lý case-insensitive theo HTTP semantics.
- [ ] Duplicate/conflicting security headers bị xử lý theo parser contract.
- [ ] Không tự viết HTTP framing parser bằng regex.
- [ ] Không copy-all headers qua application HTTP clients.
- [ ] Không strip hop-by-hop/protocol-required headers bằng logic tùy tiện.
- [ ] Không phá signed requests/webhooks khi normalize hoặc filter.
- [ ] Giữ security response headers cần theo route: CSP/HSTS/XCTO/Referrer-Policy.
- [ ] Giữ CORS/CSRF/session security controls phù hợp.
- [ ] `Cache-Control`/`Vary` bảo vệ personalized responses.
- [ ] `Location`, `Content-Disposition`, `ETag` không chứa raw secrets/PII ngoài scope.
- [ ] Request IDs và trace IDs là bounded opaque values, không chứa user identity.
- [ ] Tracing `baggage` có allowlist và validation, mặc định không chép PII.
- [ ] APM/tracing exporters không tự lưu raw auth/cookie/baggage.
- [ ] `Referer`/`Origin`/`User-Agent` được xử lý theo purpose và policy.
- [ ] IP/forwarding data chỉ sử dụng/ghi lưu đúng security/analytics purpose.
- [ ] Spring Boot filter và HTTP client thực sự áp policy, không chỉ log config.
- [ ] Header contracts có version/owner và schema drift detection.
- [ ] Kafka producers không copy HTTP header maps sang record headers.
- [ ] Broker consumer verify identity/purpose; không tin headers tự khai.
- [ ] DLQ/retry topics không ghi raw exceptions, tokens hay HTTP context.
- [ ] AMQP/JMS/CloudEvents extensions có approved schema và retention.
- [ ] gRPC metadata/interceptors không phát tán arbitrary client context.
- [ ] Webhook auth/signature headers được duy trì đúng contract.
- [ ] External vendor/partner headers đã có recipient/purpose review.
- [ ] Không log raw request/response headers trong proxy, app, WAF, APM, SIEM.
- [ ] Monitoring dùng counts/categories/policy versions, không raw values.
- [ ] Test wrong tenant, spoofed role, duplicate Authorization, tracing baggage và oversize values.
- [ ] Test proxy/HTTP versions, direct-backend bypass và signed requests.
- [ ] Test response headers trên 2xx/3xx/4xx/5xx và browser cache behavior.
- [ ] Test Kafka/AMQP DLQ headers, replay và external consumer recipients.
- [ ] Có retention cho logs, traces, broker archives, backups và vendor copies.
- [ ] Có quy trình xử lý khi đã lưu token/cookie/PII trong lịch sử.
- [ ] Có canary và rollback tests không tái bật copy-all.
- [ ] Exceptions có owner, scope, reason, expiry và review trigger.
- [ ] Security, privacy, platform và application owners cùng đánh giá những thay đổi lớn.

## 32. Tổng kết: tối thiểu hóa header là giảm dữ liệu tại điểm chuyển tiếp

Header minimization không chỉ là xóa `Server` hoặc `X-Powered-By`. Nó bảo đảm **metadata và credentials không bị chuyển sang một dịch vụ, hàng đợi, trình quan sát hay bên nhận nếu họ không cần chúng cho mục đích được duyệt**. Trong kiến trúc phân tán, việc lọc phải diễn ra ở **mọi trust boundary** và theo **semantics thực của HTTP/gRPC/message transport**.

~~~text
Data classification and purpose
  -> header inventory and recipient/hop mapping
  -> ingress validation and trusted identity
  -> explicit outbound contract and credential scope
  -> preserve protocol and browser security controls
  -> minimize trace baggage and message metadata
  -> privacy-safe logging, retention and copy inventory
  -> synthetic tests, audit, drift detection and change review
~~~

**Điểm cần ghi nhớ:** *Chỉ gửi, công bố, xử lý hoặc lưu header khi thật sự cần.* Header chứa email, token, cookie, IP, trace baggage hay user context có thể tạo bản sao nguy hiểm dù body đã masking. Không tin custom identity headers từ client; không copy tất cả request headers sang service hoặc broker. Đồng thời **không gỡ những header bắt buộc cho xác thực, chữ ký, cache đúng, CORS/CSRF và an toàn trình duyệt**. Một thiết kế tốt kết hợp **classification, allowlist theo destination, trusted authorization, logging minimization, message retention, kiểm thử đối kháng và báo cáo có bằng chứng**, nhất quán với toàn bộ vòng đời bảo vệ dữ liệu.







