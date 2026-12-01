# API logging minimization

Trong chương **API và message** thuộc module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **API logging minimization** là việc thiết kế, thực thi và kiểm chứng để hệ thống chỉ **tạo, truyền, lưu và chia sẻ thông tin log thực sự cần thiết** phục vụ vận hành, bảo mật và trách nhiệm giải trình, thay vì ghi lại nguyên request, response, header, message hoặc dữ liệu nghiệp vụ. Trọng tâm không chỉ là “log ít dòng hơn” mà là **giảm đúng trường, đúng độ hạt, đúng thời gian, đúng nơi nhận và đúng quyền truy cập** trong toàn bộ vòng đời.

Một API giao hàng nhận thông tin người nhận, địa chỉ, số điện thoại, ghi chú giao hàng và token xác thực. Khi có lỗi, developer có thể muốn ghi “request body để debug”. Nhưng chỉ một lệnh log toàn JSON cũng có thể khiến dữ liệu cá nhân và credentials chảy vào **container stdout, sidecar, API gateway, log collector, SaaS observability, SIEM, bản sao lưu, ticket hỗ trợ hoặc môi trường phát triển**. Dù sau đó log backend chỉ giữ 1% mẫu hoặc dashboard che số điện thoại, các byte raw vẫn có thể đã vượt ranh giới tin cậy và xuất hiện trong các bản sao.

Bài học gắn trực tiếp với mô tả module: **phân loại dữ liệu từ kiểm kê và nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, masking, giảm thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong suốt vòng đời**. Ví dụ về chính sách, nhãn, thời hạn và code là minh họa kỹ thuật; không thay yêu cầu pháp lý, lịch retention, cấu hình cloud/SaaS hay phân tích rủi ro được phê duyệt trong từng tổ chức.

> **Nguyên tắc chủ đạo:** **Không tạo raw log không cần thiết → chỉ ghi các field được duyệt → chuẩn hóa/giới hạn giá trị trước khi serialize → hạn chế nơi nhận và quyền truy cập → đặt retention, xóa và giám sát drift.** Sampling, hashing, redaction trong pipeline và dashboard masking chỉ là các lớp bổ sung, **không hợp thức hóa việc đã thu thập dữ liệu trái mục đích**. Đối với security audit cần ghi đủ theo chính sách, phải có pipeline có độ tin cậy và schema tối thiểu riêng, không được loại ngẫu nhiên như debug log.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mục tiêu của API logging minimization trên **gateway, reverse proxy, service mesh, application, middleware, HTTP client, broker, consumer và monitoring**.
2. Phân biệt **application diagnostics, request access log, performance trace, security audit, business record, metrics và incident evidence**.
3. Phân loại trường có nguy cơ: **Authorization/Cookie headers, credentials, OTP, raw body, URL query/path, PII, payment, free text, file attachments, JWT claims, tracing baggage và AI prompts**.
4. Thiết kế **log schema theo allowlist**, với field name/type, purpose, classification, provenance, maximum length, cardinality và TTL.
5. So sánh **không ghi tại nguồn, projection, normalization, truncation, redaction, masking, tokenization, hashing, aggregation, sampling, rate limiting và retention**.
6. Xây dựng logging an toàn trong **Java/Spring Boot/SLF4J**, dùng DTO/enum, MDC, servlet filter, exception handler và controlled audit.
7. Xác định sự khác nhau giữa **raw URL và route template**, giữa traceId và user ID, và cách tránh log injection/high-cardinality.
8. Hiểu rủi ro từ **WAF/gateway, APM agents, OpenTelemetry instrumentation/collector, request/response capture, client retry, Kafka/DLQ, debug mode và vendor exporters**.
9. Thiết kế **metadata-only observability**, privacy-first error categories, metrics và structured logs.
10. Áp dụng **retention/deletion/hold, backup, vendor sharing, exports, support attachments, restoration và replay gates**.
11. Xây dựng **YAML policy, JSON log event, SQL truy vấn vận hành, pseudocode, sơ đồ Mermaid và automated tests với synthetic canaries**.
12. Đánh giá **logging coverage, field-policy drift, raw payload leakage, high-cardinality, audit completeness, incident response và operational trade-offs**.

## 2. Tại sao log API đặc biệt nhạy cảm?

API là nơi dữ liệu vượt các ranh giới: client → gateway → ứng dụng → service downstream → broker → vendor. Đôi khi log xuất hiện **trước** authentication/validation, khi hệ thống chưa thể tin body/header hay biết người gọi có quyền gì.

| Nguồn log | Ví dụ mong muốn | Trường nguy hiểm dễ lọt |
|---|---|---|
| API gateway access log | Route, status, latency | Full URL, raw headers, IP, query |
| WAF/security inspection | Rule ID, action, risk category | Matched request body và token |
| Application controller | Operation outcome | JSON request/response DTO |
| Exception logger | Error code, dependency state | Raw exception message/stack chứa SQL values |
| HTTP client/retry | Target service, status, attempts | Authorization header, partner credentials |
| Database/ORM logger | Query category, duration | SQL bind parameters, raw statement |
| APM/distributed traces | Span route, latency | Attributes, URL query, baggage, prompts |
| Message producer/consumer | Event type, processing outcome | Full event body/headers |
| Load balancer/service mesh | Method, route, code | URLs, client certificates/identifiers |
| AI tool/RAG telemetry | Operation category, token counts | Raw prompt, retrieved documents, tool output |
| Support/incident report | CaseRef, symptom, resolution | Screenshots, curl command và downloaded payload |
| Test/CI log | Test category, assertion result | Production-like fixture có credentials |

### 2.1. Một trường nhạy cảm có thể lặp rất nhiều lần

Số điện thoại trong một request có thể xuất hiện ở ingress log, exception log, trace span, DLQ payload và alert email. **Copy count** tăng dù mỗi nơi giữ thời gian ngắn.

### 2.2. Log thường có quyền xem rộng hơn dữ liệu gốc

Operations hoặc external monitoring vendor có thể xem log nhiều dịch vụ, trong khi database gốc có row-level security. Ghi raw data làm vô hiệu hóa phần nào access boundaries ở nguồn.

### 2.3. Cần biết bản nào đã đi ra

Một collector drop event sau khi nhận không có nghĩa ứng dụng chưa tạo log, queue chưa ghi xuống disk hoặc SaaS chưa nhận dữ liệu. Đánh giá trust boundary trước/sau mọi pipeline stage.

## 3. Phân biệt các loại signal trước khi áp dụng chính sách

| Signal | Mục đích | Độ đầy đủ cần đánh giá | Không nên tự dùng |
|---|---|---|---|
| **Diagnostic application log** | Debug availability/performance | Có thể bounded/sampled theo policy | Lưu raw business entity |
| **HTTP access log** | Lưu lượng, latency, lỗi | Method/route/status/counters đủ cho nhiều tác vụ | Full URLs và bodies |
| **Distributed trace** | Tìm dependency và bottleneck | Sampling theo observability design | Credential/PII trong attributes |
| **Metric** | SLI/SLO và capacity | Aggregate counters/histograms | Customer ID làm label |
| **Security audit** | Ghi actor/action/decision được yêu cầu | Các sự kiện bắt buộc có coverage/integrity | Sampling ngẫu nhiên không kiểm soát |
| **Business record** | Bằng chứng giao dịch nghiệp vụ | Theo record-family schedule | Chuyển vào logger tự do |
| **Incident evidence** | Điều tra một sự cố được duyệt | Scoped, có retention/hold | Paste full trace vào ticket rộng |
| **Debug capture tạm** | Chẩn đoán lỗi cụ thể | Time-bound, approved fields | Bật raw capture 100% vô thời hạn |

### 3.1. Không đồng nhất log debug với audit bắt buộc

Thay đổi permission hoặc truy cập dữ liệu Restricted có thể cần audit có cấu trúc và đầy đủ theo policy. **Giảm log** là giảm **dữ liệu thừa trong từng audit event**, không phải bỏ những event bắt buộc.

### 3.2. Security không phải lý do giữ raw mãi

Audit vẫn cần purpose, data minimization, access control, retention, hold và deletion/disposal đúng pháp lý/policy; không mặc định tất cả thông tin “phục vụ an ninh” được giữ vô thời hạn.

### 3.3. Khi nào được sample?

Diagnostic logs và trace có thể được sampling/rate-limiting sau khi đã field-minimized. Không dùng một sampling probability để thay hệ thống security audit hoặc metrics/alerts cần total counts.

## 4. Câu hỏi thiết kế trước khi thêm một log

Mỗi điểm ghi log phải trả lời:

1. Vấn đề nghiệp vụ/vận hành nào cần giải đáp?
2. Signal nào phù hợp: counter, histogram, structured event, trace hay audit?
3. Cần biết **loại operation** hay **giá trị chi tiết của request**?
4. Field nào là tối thiểu cho câu hỏi? Có thể dùng route template/status/error code?
5. Trường có thể chứa PII, secrets, proprietary data hoặc untrusted text không?
6. Ai tạo, xem, export và vận chuyển log qua hệ thống/vendor nào?
7. Có data subject, tenant và legal purpose/recipient restrictions nào?
8. TTL/retention bắt đầu từ thời điểm nào? Có hold/exception không?
9. Có log tương đương ở gateway/mesh/downstream khiến dữ liệu bị nhân bản?
10. Có thể test một cách tự động rằng **field cấm không xuất hiện**?
11. Nếu thiếu signal đó, cách phát hiện lỗi hoặc audit thay thế là gì?
12. Khi bật incident mode, policy nào được giữ nguyên bất kể sampling rate?

### 4.1. Ưu tiên thiết kế từ câu hỏi thay vì từ object

Muốn đo API latency, chỉ cần duration_ms, route template và status category; không cần ghi object Order hoặc số điện thoại. Muốn xác định lỗi business rule, có thể cần error.category và contractVersion, không cần raw input.

### 4.2. Giới hạn dữ liệu cả khi error

“Log nhiều hơn khi lỗi” là phản xạ dễ gây lộ dữ liệu: payload sai format có thể chứa secret, malformed JWT hoặc file upload. Error path phải cùng chính sách omission và có test riêng.

## 5. Phân loại trường trong request, response và headers

| Trường/nguồn | Rủi ro | Đề xuất đầu ra theo purpose vận hành |
|---|---|---|
| Authorization header | Bearer credential | **Không ghi**; chỉ auth outcome/code |
| Cookie/Set-Cookie | Session và personal data | Không ghi; session decision category nếu cần |
| API key/client secret | Truy cập dịch vụ | Không ghi; opaque credentialRef trong kho quyền hẹp khi thật cần |
| JWT raw string/claims | Token và thuộc tính cá nhân | Không ghi JWT; dùng verified actorRef có scope |
| Raw password/OTP | Authentication secret | Không ghi cả success/failure |
| Full HTTP body | PII, free text, payment, documents | Không ghi; payload size/schema category khi cần |
| Response body | Raw business data | Không ghi; result category/size |
| URL query | Email/phone/search/API key | Route template và approved query-key category |
| URL path literal | IDs, usernames, tokens | Route template, không raw path |
| Source IP | Có thể là personal data | Giảm độ hạt/giữ có policy hoặc kênh security scoped |
| User-agent | Fingerprinting/untrusted text | Bounded client family/category |
| Host/Referer/Origin | Có thể chứa sensitive URLs | Origin category/allowlisted host |
| X-Forwarded-* | Untrusted spoofed values | Chỉ từ trusted proxy, không log raw |
| File multipart | Tài liệu/hình/identity proof | Content type/size/category, không bytes |
| SQL query + bind values | Personal data/secrets | Sanitized query name/error category |
| Exception message | Có thể echo input | Safe code/class/category, không raw text |
| Trace baggage | Lan truyền rộng | Allowlisted non-sensitive metadata |
| Prompt/retrieval/tool output | Personal/proprietary context | Operation category, token count/latency |
| Event key/header/body | Linkability/data copies | Approved eventType/schemaVersion/partition category |
| Credential rotation events | Security-sensitive | Audit minimal metadata, không raw secret |

### 5.1. Field allowlist ở mỗi điểm tạo log

Blacklists gồm password, phone, token không chắc đủ vì trường mới/encoding khác có thể lọt. Ưu tiên **chỉ tạo fields được duyệt** và từ chối unknown properties trong structured log API.

### 5.2. “Không trực tiếp định danh” vẫn có thể nhạy cảm

orderRef, IP, tenantRef, traceId, geolocation coarse hoặc combination route/time có thể liên kết tới cá nhân. Không mặc định Anonymous nếu đã thay email bằng opaque ID.

### 5.3. Free text và uploads

supportNote, chat input hoặc exception text có thể chứa bất kỳ loại dữ liệu nào. Chỉ áp regex “xóa phone” không bảo đảm loại được documents, tokens, ảnh, encoded secrets, Unicode và text khác.

## 6. Data minimization khác masking, sampling và retention thế nào?

| Kỹ thuật | Hạn chế điều gì? | Điều nó không chứng minh |
|---|---|---|
| Không tạo raw log ở nguồn | Ngăn trường không cần xuất hiện ngay | Mọi thư viện bên cạnh cũng không log |
| Projection/allowlist | Chỉ chọn field được phép | Field còn lại không có linkability |
| Normalization/enum | Biến input tùy ý thành category hữu hạn | Category không có inference risk |
| Truncation | Giảm chiều dài dữ liệu | Đầu chuỗi không chứa token/PII |
| Redaction | Loại/thay raw value | Chưa từng có raw ở upstream |
| Masking | Che một phần giá trị | Dữ liệu không còn định danh |
| Tokenization | Thay value bằng token | Không thể join/đảo ngược qua lookup |
| Hash | Tạo digest | Không thể brute-force/linkability |
| Sampling | Giữ một phần events | Event giữ lại được phép chứa raw |
| Rate limiting | Chặn volume/overload | Có mẫu đại diện hoặc audit đầy đủ |
| Aggregation | Giữ tổng/counters | Không suy ngược nhóm nhỏ |
| Retention | Giảm thời gian giữ | Không thu dữ liệu thừa ban đầu |
| Deletion | Xử lý records/copies hết quyền | Bản ngoài quyền kiểm soát tự biến mất |
| Access control | Giới hạn người được xem | Raw log thừa được hợp thức hóa |

### 6.1. “Chúng tôi sampling 1%” không phải privacy exemption

Nếu mỗi sampled log vẫn chứa access token, nguy cơ vẫn có ở mỗi mẫu. Sampling làm giảm lượng records, **không hạ nhãn** và không biến logging trái purpose thành hợp lệ.

### 6.2. Thứ tự xử lý rất quan trọng

Field omission ở producer trước serialize là tốt nhất. Nếu application gửi raw log đến collector rồi collector scrub, dữ liệu đã vượt ranh giới service; nếu collector của vendor bên ngoài, external sharing có thể đã xảy ra.

### 6.3. Redaction phải chấp nhận fail

Một sanitizer có thể không nhận diện encoding/multipart/nested JSON, hoặc log xảy ra trước sanitizer. Kết hợp source omission, allowlist, contract tests, network egress review và monitoring canaries.

## 7. Lược đồ structured log tối thiểu

Một structured event hữu ích phải có các **trường cố định và giá trị giới hạn**, thay vì chuỗi tự do chứa toàn nội dung request.

| Field | Kiểu/giá trị | Mục đích | Ghi chú |
|---|---|---|---|
| timestamp | ISO 8601 UTC | Timeline | Clock skew có thể xảy ra |
| event_type | Bounded enum | Phân loại signal | Không dựa trên user input |
| service_name | Controlled name | Xác định producer | Không chứa tenant name raw |
| environment | Approved enum | Phân vùng vận hành | Không log secret config |
| route_template | Template | HTTP aggregation | Không full URL/path |
| method | Known HTTP enum | Operation | Không arbitrary string |
| status_code | Integer | Outcome | Không echo body |
| duration_ms | Nonnegative number | Latency | Theo định nghĩa measurement |
| error_category | Safe enum/null | Chẩn đoán | Không raw exception |
| request_ref | Random opaque ref | Correlation | TTL và access phù hợp |
| trace_ref | Trace ID controlled | Correlation | Không là authorization |
| policy_version | Controlled ref | Explainability | Không chứa raw policy text |
| outcome | Bounded enum | Success/Denied/Error | Không business payload |
| tenant_scope_category | Optional bounded category | Aggregate monitoring | Không mặc định raw tenant ID |

### 7.1. Định danh một yêu cầu không đồng nghĩa định danh người dùng

request_ref hoặc traceId ngẫu nhiên giúp correlation mà không cần phone/email/customerRef. Nhưng nếu link tới record của cá nhân trong hệ thống khác, nó vẫn cần controls phù hợp.

### 7.2. Cardinality và log costs

route_template cố định như /orders/{orderRef}/status tạo ít giá trị hơn /orders/12345/status. Dùng raw URL có thể tạo hàng triệu dimensions, chi phí và một chỉ mục dữ liệu cá nhân.

### 7.3. Trường bổ sung phải qua review

Một dev không được tự thêm responsePayload, userEmail hoặc internalCustomerId vào schema chỉ vì “debug tiện”. Dùng field registry có owner/classification/purpose và automated tests.

## 8. JSON minh họa một API access event an toàn

~~~json
{
  "timestamp": "2026-11-30T09:15:00Z",
  "event_type": "HTTP_REQUEST_COMPLETED",
  "service_name": "order-api",
  "environment": "production",
  "method": "GET",
  "route_template": "/v1/orders/{orderRef}/status",
  "status_code": 200,
  "duration_ms": 37,
  "outcome": "SUCCESS",
  "error_category": null,
  "request_ref": "req-opaque-7x8y",
  "trace_ref": "trace-random-reference",
  "policy_version": "LOG-CONTRACT-V3"
}
~~~

Event này không chứa order number cụ thể, raw URL, body, user email, số điện thoại, auth headers hoặc SQL. Một hệ thống thật phải chọn chuẩn correlation IDs phù hợp và không giả định mọi giá trị “opaque” đều public.

### 8.1. Không nên lưu một object chung chứa mọi metadata

Một trường arbitraryAttributes có thể làm hỏng allowlist. Nếu hỗ trợ extension, phải có schema/owner/purpose và giới hạn riêng, không serializing raw maps.

### 8.2. Semantic categories cần rõ

HTTP 200 có thể trả lỗi nghiệp vụ không phù hợp nếu API contract thiết kế sai; event_type/outcome phải được định nghĩa theo approved service contract, không tự coi 200 đồng nghĩa business success.

### 8.3. Error request cũng dùng một schema

Nếu status_code=500, vẫn không thêm raw exception message. Có thể dùng error_category như DEPENDENCY_TIMEOUT, VALIDATION_REJECTED hoặc INTERNAL_ERROR tùy đã duyệt.

## 9. Data-flow map: API request sinh log ở đâu?

~~~mermaid
flowchart TD
    A["Client/mobile/partner"] --> B["CDN, WAF and API Gateway"]
    B --> C["Ingress/service mesh"]
    C --> D["Spring Boot controller"]
    D --> E["Business service / DB / HTTP client"]
    E --> F["Message producer / outbox"]
    F --> G["Broker + consumers + DLQ"]
    B -. "access/security events" .-> H["Telemetry pipelines"]
    C -. "proxy logs" .-> H
    D -. "structured application logs" .-> H
    E -. "APM and dependency spans" .-> H
    G -. "consumer outcome logs" .-> H
    H --> I["Collectors, queues, exporters"]
    I --> J["Controlled observability storage"]
    J --> K["Dashboards, alerts, exports and backups"]
    L["Classification + purpose + field allowlist"] --> B
    L --> D
    L --> G
    L --> I
    M["Independent required security audit"] --> N["Audit backend with integrity controls"]
~~~

### 9.1. Ghi một lần tại app chưa chắc chỉ có một bản

Gateway, sidecar và SDK có thể thu một phần thông tin tương tự. Kiểm kê producers, processors, exporters và recipients để tránh nhân bản dữ liệu không cần.

### 9.2. Mỗi bước có trust boundary

App → in-process logger → stdout/file → node agent → regional collector → SaaS vendor → ticket là nhiều ranh giới. Cần xác định raw data đã xuất hiện trước hay sau sanitizer.

### 9.3. Audit riêng không có nghĩa log mọi payload

Audit theo chính sách có thể cần actorRef/action/resourceRef/decision, nhưng không cần password, token hoặc full customer object. Audit pipeline cần access, retention và completeness controls riêng.

## 10. URL và query string: lỗi phổ biến nhất của access log

Một URL như /users/alice@example.invalid/orders?token=abc có cả identifiers và credential. Nhiều access log mặc định ghi nguyên request target.

### 10.1. Ghi route template, không raw URL

Nên ghi /users/{userRef}/orders, method và status code. Với route chưa match, dùng UNMATCHED_ROUTE hoặc category bounded, không fallback ghi request.getRequestURI().

### 10.2. Query keys cũng có thể rò

Một hệ thống search có key như medicalCondition hoặc privateFilter: chỉ tên key đã tiết lộ ngữ cảnh. Nếu mục đích thực sự cần biết filter category, dùng approved categories và không ghi query values.

### 10.3. Fragments không được gửi trong HTTP request thông thường

Không dựa vào URL fragment để mang thông tin bảo mật; browser thường không truyền fragment tới server. Nhưng client-side analytics hoặc error reporting vẫn có thể capture browser URL đầy đủ — kiểm tra SDK phía client riêng.

### 10.4. Redirect và Referer

Referer hoặc Location header có thể chứa session tokens, query params hoặc confidential IDs. Không log full redirect target; dùng destination category và approved host nếu cần.

### 10.5. Route cardinality

Nếu framework không expose matched route template, định nghĩa stable operation ID trong controller; đừng cố thay các digit bằng regex đơn giản vì path có nhiều cấu trúc/secret khác.

## 11. Request/response body capture: mặc định không ghi

### 11.1. Body là vùng rủi ro cao nhất

Một JSON document có thể chứa contact, payment, free text, uploaded file metadata hoặc nested objects. Body logging trước validation có thể giữ payload malicious/untrusted với field names không dự đoán được.

### 11.2. Đừng bật ContentCachingRequestWrapper chỉ để log raw

Trong Spring MVC, wrapper caching body có thể phục vụ use case cụ thể, nhưng nếu dùng để lưu/print body trong filter thì tạo thêm raw copy trong memory/log. Tránh dùng chỉ cho debug mặc định.

### 11.3. Multipart và binary

Không log file contents, PDF/image base64 hoặc attachments. Nếu cần operational data, dùng approved content type category, byte size, validation outcome và opaque uploadRef.

### 11.4. Error response body

Một HTTP 4xx/5xx có thể phản chiếu input, validation errors hay raw exception. Cần safe error contract và logger chỉ ghi code/category, không serialize ErrorResponse nguyên văn nếu có raw.

### 11.5. Thứ tự middleware

Một request logging middleware chạy trước authentication có thể ghi Authorization header dù controller/DTO đúng. Kiểm tra mọi auto-logger và framework config, không chỉ các dòng logger.info do developer viết.

## 12. Headers, cookies, JWT và trace baggage

### 12.1. Authorization và credentials

Không log Authorization, Proxy-Authorization, Cookie, Set-Cookie, X-API-Key, client secrets hay raw JWT. Khái niệm “chỉ log 8 ký tự đầu” cũng có thể rò khi token ngắn hoặc kết hợp với nguồn khác; không làm mặc định.

### 12.2. IP và forwarded headers

Client IP có thể thuộc personal data và bị spoof qua X-Forwarded-For nếu proxy không được cấu hình tin cậy. Với operational monitoring, xem coarse location/rate category thay vì raw IP khi đủ mục đích; security audit có thể có phạm vi khác được duyệt.

### 12.3. Trace context

traceparent/tracestate và baggage hữu ích cho distributed tracing, nhưng không phải chứng cứ quyền hoặc kho chứa user PII. Không đặt email/phone/address/access token trong baggage rồi truyền qua nhiều services.

### 12.4. JWT claims

Verified subject/audience có thể cần cho audit, nhưng không log toàn decoded claims. Một trường actorRef có thể được giữ trong security audit theo authorization/retention riêng, không tự thêm vào mọi debug event.

### 12.5. Headers mới

Một SDK/vendor nâng cấp có thể auto capture headers chưa review. Policy nên deny-by-default hoặc allowlist và có schema diff tests; blacklist một vài tên phổ biến không đủ.

## 13. Exception handling, validation và error codes

### 13.1. Không log exception.getMessage() mù quáng

Một exception message có thể chứa full SQL query, bind values, invalid JSON, hostname có credentials hoặc raw request value. Với errors từ bên thứ ba, nguồn text còn không đáng tin.

### 13.2. Safe error taxonomy

Định nghĩa danh mục bounded: INVALID_INPUT, AUTH_REQUIRED, ACCESS_DENIED, RATE_LIMITED, DEPENDENCY_TIMEOUT, UPSTREAM_UNAVAILABLE, CONFLICT, INTERNAL_ERROR. Tránh đưa raw business values vào enum string.

### 13.3. Phân biệt stack trace

Stack traces có thể hữu ích trong điều tra nhưng có đường gián tiếp rò tên tài nguyên/SQL/body qua message/causes. Với debug logs cần scoped exception class/stack capture policy và quyền hẹp; không mặc định log throwable toàn phần ở mọi error.

### 13.4. Validation errors

Không ghi "phone must match pattern; got +84..." hoặc object rejected. Ghi fieldRef thuộc allowlist, validationCode, requestRef và status. Đừng echo offending value vào response hay audit.

### 13.5. Error event và audit event

Đối với access denied, một security audit có thể cần actorRef, action, targetResourceRef và decisionRef. Một diagnostic event khác chỉ cần AUTHZ_DENIED count/route. Không trộn để tiện dùng dashboard.

## 14. Java/Spring Boot và SLF4J: ghi category, không ghi object

Lỗi phổ biến là truyền nguyên request hoặc entity vào logger. Khi data model thêm trường nhạy cảm, developer không cần sửa logging statement mà dữ liệu vẫn có thể lọt vào logs.

~~~java
// KHÔNG NÊN: rawRequest / rawResponse có thể chứa PII.
log.info("request={}", rawRequest);
log.error("order={} response={}", orderId, rawResponse);
log.debug("headers={}", headers);
~~~

### 14.1. Thay bằng event có enum giới hạn

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public final class SafeOrderLogger {
    private static final Logger log =
        LoggerFactory.getLogger(SafeOrderLogger.class);

    public enum Operation {
        ORDER_STATUS_LOOKUP, DELIVERY_STATUS_UPDATE
    }

    public enum Outcome {
        SUCCESS, NOT_FOUND, DENIED, VALIDATION_ERROR, FAILED
    }

    public void record(
        Operation operation,
        Outcome outcome,
        long durationMs
    ) {
        log.info(
            "api_operation_completed operation={} outcome={} duration_ms={}",
            operation.name(),
            outcome.name(),
            Math.max(0, durationMs)
        );
    }
}
~~~

### 14.2. Parameterized logging không phải sanitizer

Placeholder của SLF4J giúp trì hoãn string formatting khi log level disabled, **không tự loại PII** nếu argument là raw object. Chỉ truyền giá trị đã allowlist.

### 14.3. Không gắn phân loại nhạy cảm với log level

DEBUG không được phép giữ secret chỉ vì không bật thường xuyên. ERROR cũng không cấp quyền ghi full request body. Field classification, purpose và retention độc lập severity.

### 14.4. Không ghi cả object để phục vụ incident

Một incident có thể cần thông tin cụ thể nhưng dùng controlled caseRef, query có quyền và evidence storage theo scope. Không đặt toàn ORM entity vào production stdout.

## 15. Spring Boot MVC: access log filter không đọc raw request

Một servlet filter có thể ghi method, route template, status và latency. Ví dụ chỉ phù hợp **Spring MVC Servlet**, không phải WebFlux. Bộ lọc không đọc body, headers, remote IP, query string hay raw URI.

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Set;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

@Component
public final class MinimalApiAccessLogFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(MinimalApiAccessLogFilter.class);

    private static final Set<String> ALLOWED_ROUTES = Set.of(
        "/v1/orders/{orderRef}/status",
        "/v1/deliveries/{deliveryRef}"
    );

    private static final Set<String> ALLOWED_METHODS = Set.of(
        "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"
    );

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {
        long startedAt = System.nanoTime();
        String generatedRequestRef = UUID.randomUUID().toString();

        MDC.put("request_ref", generatedRequestRef);
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsed = Math.max(0L, System.nanoTime() - startedAt);
            long durationMs = elapsed / 1_000_000L;

            Object matched = request.getAttribute(
                HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE
            );

            String route = matched instanceof String pattern
                && ALLOWED_ROUTES.contains(pattern)
                ? pattern
                : "UNMATCHED_OR_UNAPPROVED_ROUTE";

            String rawMethod = request.getMethod();
            String method = ALLOWED_METHODS.contains(rawMethod)
                ? rawMethod
                : "OTHER_METHOD";

            log.info(
                "http_completed method={} route={} status_code={} duration_ms={}",
                method,
                route,
                response.getStatus(),
                durationMs
            );

            MDC.remove("request_ref");
        }
    }
}
~~~

### 15.1. Route chưa match thì không fallback raw path

Một 404, security filter reject hoặc lỗi sớm có thể chưa có HandlerMapping attribute. Dùng category UNMATCHED, không ghi request.getRequestURI() chứa IDs/tokens.

### 15.2. Status/duration có thể chưa là kết quả cuối

Trong async Servlet processing hoặc exception chưa resolve, filter finally có thể chạy trước khi response cuối hoàn tất. Production cần hook đúng lifecycle, đảm bảo một event/request và kiểm thử async/error dispatch.

### 15.3. MDC cần cleanup

Servlet thread tái sử dụng khiến MDC cũ có thể lộ sang request khác nếu không remove. Chỉ xóa key do filter quản lý; với Reactor/WebFlux không mặc định dùng thread-local MDC, mà dùng context propagation theo framework thực.

### 15.4. Client-supplied correlation

Không ghi tùy ý request ID/header từ client; nếu lấy upstream ID, chỉ tin nguồn/proxy có xác thực, kiểm tra format, length và ký tự điều khiển. Random ID không phải quyền truy cập hay dữ liệu vô danh tuyệt đối khi có mapping.

### 15.5. Logger khác vẫn có thể ghi raw

Filter chỉ giải quyết một điểm. Spring Security, embedded container, server access logger, API gateway, WAF, APM agent hoặc HTTP client độc lập có thể đang ghi body/URL.

## 16. Spring Boot: error handler dùng mã lỗi an toàn

Một exception có thể chứa raw SQL, input hoặc token trong getMessage()/stacktrace. Handler nên trả safe code/correlationRef và ghi category giới hạn. Đoạn sau minh họa đường lỗi không dự kiến, không phải cách xử lý toàn bộ 4xx/5xx của production.

~~~java
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

public record SafeProblem(String code, String correlationRef) {}

@RestControllerAdvice
public final class SafeApiExceptionAdvice {
    private static final Logger log =
        LoggerFactory.getLogger(SafeApiExceptionAdvice.class);

    @ExceptionHandler(Exception.class)
    public ResponseEntity<SafeProblem> unexpected(Exception exception) {
        String errorRef = UUID.randomUUID().toString();

        // Không log exception.getMessage(), raw stack trace hay body.
        log.error(
            "api_failure category={} error_ref={}",
            "INTERNAL_ERROR",
            errorRef
        );

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(new SafeProblem("INTERNAL_ERROR", errorRef));
    }
}
~~~

### 16.1. Không làm mất semantics của lỗi

Production cần handlers riêng cho authentication, authorization, validation, resource not found và business conflict. Không nên để một handler tổng quát biến tất cả 4xx thành 500 hoặc che mất security audit bắt buộc.

### 16.2. Stack traces theo policy, không vô điều kiện

Một stack trace có thể giúp debug nhưng cũng chứa raw exception message, SQL literals và filesystem paths. Nếu phải capture, dùng kênh điều tra có access/retention hẹp và sanitizer đã kiểm chứng.

### 16.3. Default framework errors

Lỗi parse JSON, filter reject, 404 hoặc security exceptions có thể đi qua handler khác. Cần integration tests cả những error paths trước controller.

### 16.4. CorrelationRef không chứa input

Không dùng email, phone hay raw URL để tạo errorRef. Một ID ngẫu nhiên vẫn có thể linkable khi được tra với case, vì vậy lookup của nó cần quyền.

## 17. WebFlux, async và distributed context

### 17.1. Thread-local không tự theo request reactive

Reactor pipelines có thể nhảy threads; MDC thread-local không đi theo mọi continuation. Dùng Reactor Context/observability integration được hỗ trợ bởi version framework, với fields allowlisted.

### 17.2. Servlet async cũng cần hook hoàn thành

Một filter được gọi một lần nhưng request chạy async có thể hoàn thành sau; status/duration đo ở filter finally chưa chắc là kết quả cuối. Thử async dispatch, exception dispatch, duplicate logging và context leaks.

### 17.3. Correlation qua microservices

traceRef/requestRef có thể truyền qua gateway và broker, nhưng không làm permission token. Không truyền phone, address, session token hay customer profile trong tracing baggage.

### 17.4. Thread pool reuse và cross-tenant

Nếu MDC bị giữ qua nhiệm vụ kế tiếp, log tenant A có thể bị gắn identity tenant B. Test cleanup/isolation; không lưu raw tenant/customer data trong MDC theo mặc định.

## 18. HTTP clients và downstream retries

Một API có thể không log request body của chính nó nhưng client interceptor lại ghi raw request/response khi gọi provider thanh toán hay CRM.

### 18.1. Các điểm phải rà

- Feign/HTTP wire logging levels.
- Apache HttpClient/OkHttp/Reactor Netty debug output.
- Vendor SDK automatic request tracing.
- Proxy/service mesh outbound access logs.
- Retry interceptors, error diagnostics và exception causes.
- HTTP test fixtures, mock server recordings và cURL dumps.

### 18.2. Ghi operation category thay endpoint/payload

Có thể ghi provider_category, operation enum, HTTP status family, attempts và duration. Không ghi full target URL nếu query có key/secret, không ghi Authorization hoặc response body có PII.

### 18.3. Retry và idempotency

Log retry attempt/error category và opaque operationRef, không copy body vào DLQ hay ghi toàn payload. Consumer có thể cần idempotency/ordering, nhưng đó không phải lý do đưa raw identity làm log key.

### 18.4. External APM là recipient

Nếu outbound HTTP capture đi sang SaaS observability, xét approved provider, region, subprocessor, access và retention. TLS không tự cấp quyền gửi toàn request body.

## 19. Database/ORM: SQL và bind parameters

Một API có thể không ghi raw JSON nhưng Hibernate/JDBC/DB profiler lại ghi SQL literals hoặc parameter values.

### 19.1. Lỗi thường gặp

Debug mode bật bind parameter logging để tìm query sai, vô tình ghi phone, address, payment reference hoặc token vào container stdout/CI logs.

### 19.2. Tối thiểu hóa

- Không bật bind parameter logging trong production cho luồng nhạy cảm.
- Chỉ giữ queryRef/category, elapsedMs, affectedRows và safe DB error code nếu cần.
- Tránh log entity.toString() hoặc query result rows.
- Rà ORM/database logger categories và behavior khi nâng phiên bản.
- Không log raw SQLException message nếu nó chứa statement/value.
- Dùng dữ liệu synthetic cho debug query logic.

### 19.3. Không thay chống injection và authorization

Minimize SQL logs không thay prepared statements, bind params, tenant predicates, database row security và safe transaction behavior. Mỗi control có vai trò riêng.

### 19.4. Query metadata cũng có thể nhạy cảm

Tên bảng và full SQL có thể tiết lộ dữ liệu nội bộ. Ưu tiên approved query templateRef thay literal query text trong log diện rộng.

## 20. API gateway, ingress, service mesh và WAF

### 20.1. Gateway có thể ghi trước controller

Một request đến CDN/WAF/gateway có thể được log ngay cả khi bị từ chối do thiếu authentication. Nếu gateway format mặc định ghi raw URL/query/headers, sửa Spring Boot logger không giải quyết được.

### 20.2. Format theo purpose

Cho request monitoring thường chỉ cần verified route/category, method, status, latency, bounded error reason và safe correlation ID. Một số security use cases cần IP hoặc WAF evidence riêng, phải có purpose/ACL/retention cụ thể.

### 20.3. WAF sampled request bodies

WAF/edge security có thể capture sample của request bị rule match. Một sample vẫn có thể chứa secret/PII. Cấu hình field/URI/body exclusions hoặc suppression tại nguồn nếu hỗ trợ và kiểm tra actual provider exports.

### 20.4. Load balancer defaults

Nhiều access log formats có raw request line. Cần đọc provider-specific settings, log format và khả năng custom suppression, không giả định service mesh log chỉ status code.

### 20.5. Region/recipient

Gateway ở region A nhưng logs chuyển cloud monitoring/SaaS ở region B là luồng xử lý riêng, cần ghi data map, recipient, access, retention và review sharing.

## 21. OpenTelemetry/APM: span attributes, exception và collector

### 21.1. Auto-instrumentation phải được kiểm tra

APM/OTel SDK có thể thu HTTP target, query string, DB statement, messaging destination, gRPC metadata, error message và trace baggage. Khi dependency nâng version, semantic attributes/config mặc định có thể thay. Không mặc định “standard tracing” = “không chứa dữ liệu nhạy cảm”.

### 21.2. Chỉ cho phép attributes an toàn

Một span có thể có service.name, approved http.route, status_code, duration và error.category. Không thêm phone, raw URL, user email, Authorization hoặc toàn payload vì “trace sẽ bị sampled”.

### 21.3. recordException có thể chứa raw message

Trong nhiều tracing stacks, exception event bao gồm exception type/message/stacktrace; với raw message không kiểm soát, exporter có thể gửi PII hoặc credentials. Chọn safe category và kiểm tra span attributes thực, không chỉ application logs.

### 21.4. Collector redaction và trust boundary

Một collector có thể remove/redact attributes trước export, nhưng receiver đã nhận dữ liệu. Nếu receiver thuộc vendor hoặc region khác, dữ liệu có thể đã vượt boundary trước khi bị drop. Ưu tiên omit tại SDK/source.

### 21.5. Sampling không thay minimization

Head/tail sampling chủ yếu kiểm soát volume/diagnostic coverage. Tail sampler còn phải buffer spans trước khi quyết định; 1% được giữ không làm raw data trở thành hợp lệ trong 1% ấy.

### 21.6. Metrics không chứa identity labels

Dùng route template, bounded method/status/error category; không dùng phone/email/orderRef, IP hay full path làm metric labels vì cardinality, chi phí và inference risk.

## 22. Messaging: producer, consumer, outbox, DLQ và replay logs

### 22.1. Event metadata trước event body

Ghi eventType, schemaVersion, outcome, attempt, elapsedMs, consumerRef và opaque eventRef. Không log toàn DeliveryEvent/OrderEntity chứa contact khi producer phát hoặc consumer thất bại.

### 22.2. Broker key/headers cũng là dữ liệu

Không dùng phone/email làm partition key hoặc correlation key. Kafka headers, trace baggage, DLQ metadata và broker audit có thể bị logging và retention độc lập.

### 22.3. Outbox và DLQ là bản sao

Nếu outbox chứa raw payload, nó nằm trong DB/WAL/backup; nếu DLQ chứa body có PII, operator có thể xem mà không có quyền nguồn. Tối thiểu hóa event payload từ thiết kế, sau đó áp TTL/hold/ACL cho outbox/DLQ.

### 22.4. Error logs của consumer

Khi deserialization fail, không ghi raw bytes hoặc string toàn message. Ghi errorCategory=SCHEMA_INVALID, schemaVersion nếu parse an toàn, eventRef nếu verified và payload size trong giới hạn.

### 22.5. Replay có thể hồi sinh dữ liệu

Nếu source đã xóa/sửa record, replay events lịch sử có thể tái tạo raw record trong cache/index. Consumer phải xét deletion/correction/tombstone registry hiện hành; log replay success không chứng minh compliance.

### 22.6. Broker security audit độc lập

Grant/revoke topic ACL hoặc đổi retention có thể là sự kiện cần audit. Không đưa security audit vào debug sampling hay cùng quota khiến mất bằng chứng.

## 23. Log injection và giá trị do client kiểm soát

Một field được phép về tên chưa chắc an toàn nếu chứa free text từ client.

### 23.1. Injection vào text logs

Một request có newline, carriage return hoặc ANSI escape sequences có thể phá dòng log và làm giả record admin. Structured serialization cùng giới hạn length/type tốt hơn nối raw strings.

### 23.2. Category hữu hạn thay input

Không log nguyên User-Agent hoặc error message để làm metric dimension. Mapping thành client_family=APPROVED_CATEGORY hoặc error_category=VALIDATION_REJECTED giúp kiểm soát cardinality và nội dung.

### 23.3. Truncation không thay sanitizer

Cắt 100 ký tự đầu raw URL/body vẫn có thể giữ token hoặc phone ở đầu. Chỉ dùng truncate để giới hạn **field đã được phép ghi**.

### 23.4. Hash không tự vô danh

SHA-256 của email/phone vẫn có thể bị brute-force hoặc liên kết. Nếu có purpose chính đáng về correlation, dùng controlled pseudonymization/keyed mapping và đánh giá linkability; không đưa key/secret vào logs.

### 23.5. Escaping và JSON

Khi một trường free text đã được duyệt, serialize bằng library chuẩn, không tự ghép JSON để tránh control chars gây parse mismatch. Việc escape không làm PII được phép ghi.

## 24. Audit bắt buộc: đầy đủ sự kiện, tối thiểu trường

### 24.1. Tách pipeline

Diagnostic logs có thể sample/drop khi quá tải theo design. Security audit bắt buộc phải có coverage/durability theo chính sách, không phụ thuộc trace sampled flag hoặc log level DEBUG.

### 24.2. Audit event tối thiểu

| Field | Mục đích |
|---|---|
| audit_event_ref | Idempotency và tham chiếu |
| occurred_at | Timeline |
| verified_actor_ref | Attribution scoped |
| tenant_scope_ref | Resource scope |
| action | READ_SENSITIVE, GRANT, DELETE... |
| resource_ref | Target đã kiểm soát |
| decision | ALLOW, DENY, FAILED |
| purpose_ref | Approved purpose |
| policy_version | Explainability |
| correlation_ref | Link với diagnostic event |
| evidence_ref | Controlled evidence store |

Không cần ghi raw password, OTP, bearer token, request body hoặc full customer contact.

### 24.3. Coverage và completeness có nghĩa vụ riêng

Không sample chưa chắc không mất audit khi queue đầy, exporter outage hoặc storage fail. Đo gaps, retry/durability, tamper controls và retention; có operational decision khi audit pipeline không khả dụng theo threat model.

### 24.4. Không gộp audit vào diagnostic vì tiện truy vấn

Đội vận hành có thể thấy status/error categories nhưng không tự được quyền xem actor-level sensitive audit. Tách access/retention/consumer để tránh privilege creep.

### 24.5. Audit không bảo đảm quyền thu thập vô hạn

Quy định nào áp dụng phụ thuộc context. Giữ đủ những sự kiện cần, nhưng fields/copies phải tối thiểu, retention/hold và deletion được quản lý.

## 25. Data contract và schema version cho log event

Log nên được coi là **data product có contract**, không phải chuỗi vô định.

### 25.1. Contract tối thiểu gồm

- Event name/version, owner, intended consumers.
- Allowed field paths + types/enum/range/maximum length.
- Classification, purpose, approved recipient/location.
- Source/trust-level của field, normalization rules.
- Retention schedule reference và deletion/copy rules.
- Access profiles, tenant segregation và evidence policy.
- Unknown fields fail/review; policy change approval.
- Contract test expectations và production drift monitoring.

### 25.2. Yêu cầu khi thêm field

Một field optional rawCustomerEmail có thể tương thích JSON schema nhưng **không privacy-compatible**. Producer/consumer và data owner phải review, không chỉ registry báo backward-compatible.

### 25.3. Ngữ nghĩa quan trọng như kiểu dữ liệu

duration_ms không nên đổi sang seconds mà giữ tên; error_category không dùng raw exception subclass từ vendor nếu tên class có dynamic values. Cần schema version + semantic tests.

### 25.4. Thu hồi field và bản cũ

Xóa field khỏi code hôm nay không xóa nó khỏi log backend, long-term index, dashboard export, support ticket hoặc backup; có lifecycle/disposition theo policy.

## 26. YAML policy-as-code cho API logging minimization

Đây là **schema minh họa để review**, không phải cấu hình có sẵn của Spring Boot, Logback, OpenTelemetry Collector hay cloud provider. Runtime enforcement và vendor-specific mapping phải được xây/kiểm chứng riêng.

~~~yaml
policy_id: API-LOG-MINIMIZATION-EXAMPLE
version: 3
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
lesson: API logging minimization

governance:
  producer_owner_role: api_platform_owner
  data_steward_role: data_protection_steward
  security_reviewer_role: application_security
  privacy_review: when_applicable
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  classification_ref: TRUSTED_DATA_CATALOG
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE

diagnostic_log:
  event_type: HTTP_REQUEST_COMPLETED
  allowed_fields:
    - timestamp
    - event_type
    - service_name
    - environment
    - method
    - route_template
    - status_code
    - duration_ms
    - outcome
    - error_category
    - request_ref
    - trace_ref
    - policy_version
  forbidden_fields:
    - raw_url
    - query_string
    - raw_path
    - authorization_header
    - cookie_header
    - api_key
    - full_jwt
    - password
    - otp
    - raw_request_body
    - raw_response_body
    - phone
    - full_address
    - payment_credential
    - raw_support_note
    - raw_exception_message
    - sql_bind_values
    - raw_prompt
  unknown_fields: REJECT_AND_REVIEW
  value_rules:
    route_template: approved_route_enum_or_unmatched
    method: bounded_http_method
    error_category: bounded_enum
    request_ref: server_generated_opaque
    duration_ms: nonnegative_integer
  default_body_capture: prohibited
  default_headers_capture: prohibited
  auto_instrumentation_review: required

required_audit:
  separate_pipeline: true
  sampled_randomly: false
  allowed_fields_ref: APPROVED_AUDIT_SCHEMA
  measure_delivery_gaps: true
  integrity_controls: approved_platform_baseline

messaging:
  producer_debug_body: prohibited
  consumer_debug_body: prohibited
  retry_error_category_only: true
  outbox_and_dlq_copy_inventory: required
  replay_obeys_current_deletion_policy: true

controls:
  source_field_omission: required
  deny_unreviewed_schema_extension: true
  tenant_isolation_in_backends: required
  export_and_external_recipient_review: required
  exception_message_capture: controlled_only
  route_and_status_dimensions: bounded
  synthetic_secret_canary_tests: required
  incident_higher_volume_never_enables_raw_payloads: true

lifecycle:
  diagnostic_log_schedule_ref: APPROVED_DIAGNOSTIC_LOG_RETENTION
  audit_schedule_ref: APPROVED_SECURITY_AUDIT_RETENTION
  collector_spool_schedule_ref: APPROVED_TELEMETRY_BUFFER_TTL
  backups_and_exports: included_in_copy_inventory
  active_legal_hold: scoped_and_verified
  deletion_and_restore_gate: required_when_applicable

monitoring:
  - forbidden_field_violations
  - unclassified_or_new_attributes
  - gateway_and_apm_source_drift
  - logger_config_changes
  - raw_payload_canary_findings
  - collector_exporter_drop_or_delay
  - audit_completeness
  - high_cardinality
  - retention_expired_not_disposed
  - unexpected_external_recipient
  - incident_mode_duration

review_triggers:
  - new_api_field_or_header
  - new_framework_or_apm_version
  - debug_mode_change
  - new_saas_exporter_or_region
  - new_partner_or_event_consumer
  - data_label_or_purpose_change
  - retention_or_deletion_event
  - privacy_or_security_incident
~~~

### 26.1. Unknown field không mặc định an toàn

Nếu instrumentation mới sinh raw HTTP body attribute, contract không được cho qua chỉ vì chưa có trong policy. Cần suppress/review tại source và test production-like flow.

### 26.2. “Không sample audit” phải đi kèm độ tin cậy

Một audit pipeline tách biệt nhưng exporter mất events do queue full vẫn không đạt tính đầy đủ. Có monitoring, alerts và failure handling được phê duyệt.

### 26.3. TTL chỉ là tham chiếu

Mỗi loại log có record family/purpose/hold khác nhau. Ví dụ không tự đặt một con số retention universal, và không coi nhãn Confidential cho ra TTL tự động.

## 27. JSON Schema cho log event có allowlist

Schema giúp producer/collector/CI phát hiện field ngoài hợp đồng. Đây là JSON Schema 2020-12 minh họa; production cần test parser, handling of format keyword và runtime serializer.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "MinimalApiAccessEvent",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "timestamp",
    "event_type",
    "service_name",
    "route_template",
    "status_code",
    "duration_ms",
    "outcome"
  ],
  "properties": {
    "timestamp": {"type": "string", "format": "date-time"},
    "event_type": {
      "type": "string",
      "const": "HTTP_REQUEST_COMPLETED"
    },
    "service_name": {
      "type": "string",
      "enum": ["order-api", "delivery-api", "partner-gateway"]
    },
    "environment": {
      "type": "string",
      "enum": ["development", "staging", "production"]
    },
    "method": {
      "type": "string",
      "enum": ["GET", "POST", "PUT", "PATCH", "DELETE", "OTHER_METHOD"]
    },
    "route_template": {
      "type": "string",
      "enum": [
        "/v1/orders/{orderRef}/status",
        "/v1/deliveries/{deliveryRef}",
        "UNMATCHED_OR_UNAPPROVED_ROUTE"
      ]
    },
    "status_code": {
      "type": "integer",
      "minimum": 100,
      "maximum": 599
    },
    "duration_ms": {
      "type": "integer",
      "minimum": 0
    },
    "outcome": {
      "type": "string",
      "enum": ["SUCCESS", "DENIED", "FAILED", "UNKNOWN"]
    },
    "error_category": {
      "type": ["string", "null"],
      "enum": [
        "INVALID_INPUT",
        "ACCESS_DENIED",
        "DEPENDENCY_TIMEOUT",
        "INTERNAL_ERROR",
        null
      ]
    },
    "request_ref": {
      "type": "string",
      "maxLength": 128
    },
    "trace_ref": {
      "type": "string",
      "maxLength": 128
    },
    "policy_version": {
      "type": "string",
      "maxLength": 40
    }
  }
}
~~~

### 27.1. Format cần validator đúng chế độ

Keyword format có thể được thực thi khác nhau tùy JSON Schema validator và cấu hình. Test thực tế timestamps/length/unknown fields chứ không chỉ tin tài liệu.

### 27.2. Enum cần quản lý khi phát triển service

Bổ sung route mới phải update contract, review purpose và field/endpoint security, rồi migrate producer/consumers. Không chuyển sang free text chỉ để tránh CI fail.

### 27.3. Schema không thay authorization

Một event đúng cấu trúc có thể thuộc tenant không đúng hoặc bị xuất sang recipient sai. Cần end-to-end policy và backend query grants riêng.

## 28. SQL: log store tối thiểu và retention-aware

DDL sau **mang tính minh họa** theo PostgreSQL, không dùng để lưu toàn bộ request payload. Trong production, schema, tenant isolation, indexes, partitioning, encryption, access, audit và retention phải phù hợp provider/scale.

~~~sql
CREATE TABLE governed_api_diagnostic_events (
    event_ref          TEXT PRIMARY KEY,
    occurred_at        TIMESTAMPTZ NOT NULL,
    service_name       TEXT NOT NULL,
    environment        TEXT NOT NULL,
    method_category    TEXT NOT NULL,
    route_template     TEXT NOT NULL,
    http_status_code   INTEGER NOT NULL,
    duration_ms        BIGINT NOT NULL,
    outcome_category   TEXT NOT NULL,
    error_category     TEXT,
    correlation_ref    TEXT,
    policy_version_ref TEXT NOT NULL,
    retention_rule_ref TEXT NOT NULL,
    CHECK (http_status_code BETWEEN 100 AND 599),
    CHECK (duration_ms >= 0)
);

CREATE TABLE governed_log_delivery_health (
    observed_at       TIMESTAMPTZ NOT NULL,
    service_name      TEXT NOT NULL,
    event_family      TEXT NOT NULL,
    accepted_count    BIGINT NOT NULL,
    exported_count    BIGINT NOT NULL,
    dropped_by_policy BIGINT NOT NULL,
    dropped_by_error  BIGINT NOT NULL
);
~~~

### 28.1. Đừng lưu raw JSON object cột data vô giới hạn

Nếu có JSONB arbitraryAttributes, schema mới có thể tự đưa PII vào log store. Prefer columns/profiles hoặc validated bounded JSONB với strict allowlist.

### 28.2. Correlation_ref cũng là metadata có thể linkable

Không mở truy vấn arbitrary correlation_ref cho mọi analyst. Nếu dùng cùng ID với customer record trong hệ thống khác, có risk suy luận.

### 28.3. Retention rule không tự xóa

Cột retention_rule_ref chỉ tham chiếu schedule. Cần verified deletion jobs, holds, partitions/archives/backups và restore policies; không tuyên bố dữ liệu hết hạn tự biến mất.

### 28.4. Dropped_by_policy khác dropped_by_error

Policy drop có chủ đích cho diagnostic; exporter drop do overload là gap quan sát. Đối với mandatory audit, cần completeness metrics riêng và alert phù hợp.

## 29. SQL: dashboard theo route template và error category

~~~sql
SELECT
    service_name,
    route_template,
    http_status_code / 100 AS status_family,
    COUNT(*) AS retained_diagnostic_events,
    AVG(duration_ms) AS avg_retained_duration_ms
FROM governed_api_diagnostic_events
WHERE occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY
    service_name,
    route_template,
    http_status_code / 100
ORDER BY
    service_name,
    route_template,
    status_family;
~~~

### 29.1. Không diễn giải sample count là request count thật

Nếu log diagnostic đã sampling, COUNT(*) chỉ là **events được giữ**, không phải toàn bộ requests. Dùng full metrics counters/verified population hoặc probability weighting có assumptions khi cần SLO. AVG trên biased samples cũng có thể lệch.

### 29.2. Không nhóm theo raw identifiers

Không group by customerEmail, phone, orderRef hoặc full URI để tạo dashboard; vừa tăng cardinality, vừa lộ thông tin người dùng.

### 29.3. Tra cứu security event riêng

Một audit query theo actorRef/resourceRef phải có quyền, purpose và retention khác với dashboard route latency. Không trộn cả hai nguồn cho tiện truy vấn.

## 30. Điều kiện cần trước khi ghi IP, user/tenant reference hoặc recordRef

Một số điều tra bảo mật có thể cần xác định actor hoặc nguồn truy cập, nhưng không có nghĩa ghi mọi thông tin này trong tất cả API logs.

### 30.1. Data owner và purpose trước

Phân biệt operational diagnostics, fraud/security analysis và mandatory audit. Chọn trường nhỏ nhất để trả câu hỏi, không ghi raw identifier nếu aggregated/risk category đủ.

### 30.2. Access và storage separation

Nếu security audit cần verifiedActorRef, giữ trong kênh có quyền/retention thích hợp, không tự thêm actorRef vào dashboard log mọi request. Client IP có thể cần handling theo chính sách địa phương.

### 30.3. Không lấy giá trị do client khai

Một header user-id hoặc tenant-id do client gửi không thể thay verified authentication. Nếu log, nó có thể còn bị attacker thao túng/log-injection.

### 30.4. Pseudonymization có điều kiện

Một deterministic identifier cho mỗi người vẫn tạo lịch sử hành vi dài. Xem risk, rotation, retention, key custody và scope thay vì gắn nhãn anonymous.

## 31. SIEM, observability SaaS và external recipients

### 31.1. Vendor receipt có thể xảy ra trước sanitizer

Nếu collector SaaS đã nhận log raw rồi vendor pipeline mới redaction, dữ liệu đã được chuyển cho recipient. Đặt allowlist/suppression trước egress và kiểm tra ingress/buffer copies.

### 31.2. Query và export permissions

Ops role có thể xem aggregate metrics nhưng không tự có quyền export all logs. Thiết kế RBAC/ABAC/tenant compartments và audit quyền truy cập log backends.

### 31.3. Saved dashboards, alerts, emails

Một alert template có raw exception/message có thể gửi sang email/pager/chat; đây là bản sao mới. Use safe category, count và correlationRef với access-controlled detail.

### 31.4. Provider/subprocessor/region

Khi đổi exporter hoặc thêm SaaS alerting provider, đánh giá purpose, region, subcontractors, data access và retention. Không tự xem đây là thay đổi vận hành vô hại.

### 31.5. Unknown copies

Nếu một analyst tải raw log CSV ra local, backend deletion không tự xóa local file. Copy ledger, endpoint policy và incident follow-up cần nêu limits.

## 32. Retention, backups và deletion cho log đã tạo

### 32.1. Mỗi record family có schedule

Diagnostic API logs, mandatory security audit, incident evidence, gateway WAF events, collector spools và DLQ có thể có retention khác nhau. Không lấy classification label tự suy ra số ngày.

### 32.2. Backup/replica là dữ liệu trong scope

Xóa search index entry không tự xóa bản trong object archive, backup snapshot, cache, SIEM export hoặc service provider. Data map và per-copy evidence cần được cập nhật.

### 32.3. Legal hold scoped

Một vụ điều tra có thể cần giữ một phần log trong scope; không tự giữ mọi raw log vô hạn. Hold hạn chế disposition, không cấp quyền đọc rộng.

### 32.4. Khi có deletion/correction request

Nếu log chứa linkable personal data, cần case review với approved authority, tìm copies theo lineage/correlation có quyền, xử lý data subject rights và retention exceptions, ghi actual outcomes và unknown. Không tạo index raw phone mới chỉ để dễ tìm.

### 32.5. Restore và replay

Khi phục hồi log archive hoặc replay DLQ, áp access/retention/deletion state hiện hành trước serving. Không hồi sinh data hết quyền chỉ vì backup lịch sử còn.

### 32.6. Hủy raw logging ở nguồn không xử lý bản cũ

Khi sửa code, vẫn cần kiểm tra old exports/alerts/monitoring indexes, backed-up logs và tickets. Bằng chứng remediation gồm source change và lifecycle của dữ liệu đã lọt trước đó.

## 33. Incident mode và temporary diagnostics có kiểm soát

### 33.1. Nhu cầu thực

Khi API lỗi hiếm, đội vận hành có thể muốn bật DEBUG/TRACE hoặc raw request capture. Thay vì mở toàn cục, chọn exact operation, safe fields, protected environment và limited window.

### 33.2. Quy trình

1. Tạo incidentRef, data owner/security approval nếu cần.
2. Xác định triệu chứng và thông tin tối thiểu thực sự cần.
3. Chọn safe error categories, timings, dependency refs, counters/traces.
4. Xác minh source allowlist và APM/gateway policies còn hiệu lực.
5. Time-box sampling increase, set quota/buffer/export limits.
6. Không tự bật raw body/header/SQL bind/AI prompt capture.
7. Kiểm tra provider/region/recipient và access.
8. Monitor high-cardinality, unexpected fields và secret canaries.
9. Kết thúc window đúng hạn, rollback config, verify.
10. Cleanup extra exports/buffers/tickets theo retention/hold.

### 33.3. Tăng sampling không phải nâng quyền ghi raw

Có thể giữ nhiều trace đã được sanitize để debug. Không dùng incident flag làm lý do bỏ validation hoặc capture credentials.

### 33.4. Debug tạm cũng phải có vòng đời

Một notebook chứa log excerpt có thể trở thành copy lâu dài; subject to access, retention, deletion và purpose giống các bản khác.

## 34. Test data, synthetic canaries và môi trường phát triển

### 34.1. Không dùng production secrets để thử logger

Test với fake phone, fake token, fake address, fake JWT-like string và synthetic document markers được thiết kế không có giá trị thật. Đánh giá cả encoded/nested input mà không tạo bản sao raw production.

### 34.2. Test fixture là data asset

Một snapshot production DB được copy sang dev/test có thể chứa PII dù đặt tên sample. Trước khi chạy logging tests, dùng synthetic/approved sanitized data và TTL cho test artifacts.

### 34.3. Synthetic canary có giới hạn

Canary phát hiện secret-like marker trong downstream logs nhưng không chứng minh mọi PII đều được loại. Kết hợp field allowlists, config review, data-flow mapping và runtime tests.

### 34.4. CI output và test reports

Test failure có thể in request/response object, fixture bodies hoặc exception messages. Cấu hình test reporter/stack trace, artifact uploads và permissions để không tạo rò mới khi test privacy.

### 34.5. Không biến logging off thành pass ảo

Một hệ thống không ghi diagnostic log nào có thể qua test “không có PII”, nhưng mất observability và audit coverage. Cần positive tests chứng minh safe fields và mandatory audit vẫn được ghi.

## 35. Truy cập logs: RBAC, ABAC, tenant scope và field-level views

Khi logs đã lưu, quyền truy vấn và export là lớp bảo vệ tiếp theo. Một log đã tối thiểu hóa vẫn có thể chứa các metadata liên kết được với cá nhân hoặc bí mật kiến trúc.

### 35.1. Các vai trò cần tách

| Actor | Nhu cầu hợp lý | Không tự có quyền |
|---|---|---|
| Application developer | Thống kê lỗi/route và safe eventRef | Download toàn raw logs |
| SRE/on-call | Metrics, traces đã sanitize, incident dashboards | Đọc mọi audit identity |
| Security analyst | Scoped security audit và incident indicators | Export data mọi tenant |
| Data owner/steward | Xem field policy và contract drift | Ghi raw payload từ nhiều dịch vụ |
| Privacy/compliance reviewer | Evidence của processing/deletion | Ghi hoặc đọc mọi business row |
| Auditor | Read-only evidence được phân quyền | Sửa/xóa log hoặc policy |
| Support agent | Case-specific safe metadata | Raw log/PII mọi khách |
| External vendor | Scoped telemetry theo hợp đồng | Blanket access toàn hệ thống |

### 35.2. RBAC chưa đủ nếu scope thiếu

Một user thuộc role ObservabilityViewer vẫn cần tenant/project/compartment scope. Đối với nhãn Confidential/Restricted, cân nhắc ABAC/field filtering, data masking có thẩm quyền và export controls.

### 35.3. Saved queries và links

Một dashboard có link query chứa raw email, phone hoặc tokens làm lộ qua browser history, chat, audit hay logs của hệ thống khác. Sử dụng bounded filter references; reauthorize khi mở details.

### 35.4. Exports như một data-sharing action

Quyền xem chart không tự cho phép export tất cả log lines. Gắn export action, recipient, purpose, expiry và audit/copy ledger. Không chia sẻ CSV raw với mọi thành viên incident channel.

### 35.5. Cross-tenant isolation

Một hệ thống log tập trung có thể chứa events của nhiều tenants. Kiểm tra query API/backend resource scope, không chỉ ẩn filter trong UI. Negative tests chứng minh viewer A không truy cập metadata của tenant B.

## 36. Lấy mẫu và giới hạn lượng log một cách trung thực

### 36.1. Khi sampling có ích

Với hàng triệu HTTP 2xx requests, có thể giữ một tỷ lệ access diagnostics đã sanitized, còn aggregate request/error counters đo đầy đủ theo SLI contract. Sampling giảm volume, CPU, network và cost.

### 36.2. Error-biased samples

Nếu giữ 100% error logs và 1% success logs, tỉ lệ lỗi trong retained log stream sẽ cao hơn thực. Không dùng count(error logs)/count(all logs) để tính error rate hệ thống.

### 36.3. Rare events miss probability

Với n sự kiện hiếm độc lập và Bernoulli sampling p:

\[
P(\text{không giữ sự kiện nào})=(1-p)^n
\]

Một rate nhỏ có thể bỏ hết rare errors. Audit bắt buộc hoặc các metrics quan trọng không nên phụ thuộc may rủi ở debug sampler.

### 36.4. Adaptive sampling và drift

Nếu sampling probability đổi theo traffic, ghi policy version/effective p/time window ở dạng metadata an toàn. Dashboard phải phân biệt retained diagnostic events, estimated counts và verified full metrics.

### 36.5. Rate limiting không đảm bảo mẫu đại diện

Một limiter 100 logs/giây có thể giữ toàn events đầu giây và bỏ đoạn error burst sau đó. Cần theo dõi dropped_by_policy, dropped_by_overload và retained coverage theo mục đích.

### 36.6. Tài nguyên và privacy

Khi queue quá tải, không bật raw request capture để bù số log mất. Giảm dữ liệu ngay tại nguồn, đo buffer pressure và duy trì audit channel đủ bền vững.

## 37. Threat model cho API logging minimization

### 37.1. Những tình huống cần xem xét

- **Secrets in headers:** reverse proxy hoặc SDK ghi Authorization/Cookie.
- **PII in full URLs:** path/query chứa phone, email hoặc customerRef.
- **Raw body leak:** debug filter/wire logging lưu payload, kể cả multipart.
- **Exception leakage:** invalid input bị echo vào error/stack.
- **Log injection:** attacker chèn newlines để tạo record giả.
- **Cross-tenant correlation:** MDC/session context nhầm request.
- **Telemetry vendor egress:** raw attrs qua SaaS/region ngoài scope.
- **High-cardinality identifiers:** metric labels thành index hành vi người dùng.
- **Replay/retention drift:** DLQ/archive giữ hoặc hồi sinh dữ liệu cũ.
- **Misconfigured sampling:** có sample raw dù policy cấm.
- **Audit loss:** security events bị drop chung với debug quota.
- **Incident overcapture:** đội ops bật DEBUG/TRACE toàn service không thời hạn.
- **Log query exfiltration:** viewer/exporter đọc dữ liệu trái purpose.
- **CI/test artifact leak:** test fail in sample request chứa credential.
- **Prompt/tool leakage:** AI span lưu prompt/context/retrieval results.
- **Privilege to change policies:** actor bật raw logging qua config/feature flag.
- **Data-poisoning of observability:** untrusted text sửa parse/metrics.
- **Deletion false completion:** dashboard hide row nhưng backup/export vẫn còn.

### 37.2. Defense in depth

- Không thu field cấm ở producer.
- Bounded structured events.
- Trusted classification/purpose metadata.
- Gateway/SDK/collector config review.
- Runtime schema checks + synthetic canaries.
- Role/tenant/purpose query grants.
- Retention/backup/delete/restore policies.
- Separate audit completeness monitoring.
- Incident response và rollback ownership.

### 37.3. Không overclaim khi có sanitizer

Một sanitizer regex có thể thất bại với nested payload, encoding, Unicode, binary files, custom headers và attacker-crafted text. Ghi coverage/false negatives và ưu tiên omission, không hứa “100% không có PII” khi chỉ test vài patterns.

## 38. Ownership và trách nhiệm phê duyệt log schema

| Vai trò | Quyết định | Bằng chứng |
|---|---|---|
| API product/service owner | Log phục vụ operation nào? | Purpose + event contract |
| Data owner | Field nào cần, nhãn và nghĩa vụ? | Field approval/label version |
| Platform/observability owner | Collection/export/storage và cost? | Pipeline/recipient inventory |
| Security reviewer | Log injection, secrets, audit và access? | Threat model + negative tests |
| Privacy/legal reviewer khi áp dụng | Purpose/recipient/retention hợp lệ? | Approved processing obligations |
| SRE/on-call | Debug usefulness, SLO/counters? | Coverage, incident runbook |
| Event/broker owner | Message/DLQ/replay copies? | Topic/consumer/retention controls |
| Vendor/partner sponsor | External telemetry recipients? | Contract/scope/expiry |
| Auditor | Chứng minh controls được vận hành? | Immutable/scoped evidence |
| Data deletion operator | Disposal per-copy, hold và restore? | Actual outcome evidence |

### 38.1. Reviewer phải nhìn chính xác dữ liệu

Phê duyệt “log order info” quá mơ hồ. Cần exact field paths, types/categories, classification, raw/masked representation và nơi lưu.

### 38.2. Separation of duties

Một engineer không tự phê duyệt trường Restricted để ghi log diện rộng, tự cấp quyền xem backend và tự xác nhận cleanup. Với exceptions rủi ro cao cần reviewer độc lập.

### 38.3. Policy ownership lâu dài

Khi service chuyển team, owner của log contract, gateway config, vendor exporters và retention jobs phải chuyển theo. Không để deprecated API version tự bật raw logs vì không ai duy trì.

## 39. Change management: khi nào phải review lại logging?

### 39.1. Những trigger điển hình

- New HTTP API/route/header/body field.
- New event schema, topic, consumer hoặc webhook.
- ORM entity thêm field nhạy cảm.
- SDK/APM/gateway/WAF/framework version upgrade.
- New vendor/collector region or new SIEM exporter.
- New exception category/error response behavior.
- New AI tool/RAG/provider integration.
- Change to log levels, sampler/feature flags.
- New data classification, purpose or recipient.
- Retention/hold/deletion policy change.
- Security/privacy incident hoặc synthetic canary finding.
- Backup/restore/CI log artifact changes.
- New access grants to log query/export.

### 39.2. Diff trên fields, không chỉ code

Một PR sửa một annotation serializer có thể làm raw field xuất hiện; một YAML collector change cũng có thể bật HTTP header capture. Contract diff phải xét schema field set, transform, egress boundary, classification và retention.

### 39.3. Compatible không có nghĩa được chia sẻ

Một field mới optional trong JSON log có thể không làm parser hỏng nhưng mở rộng dữ liệu cho mọi consumers cũ. Data owner/recipient review vẫn bắt buộc.

### 39.4. Decommission source không tự xóa copies

Tắt logger hoặc xóa pipeline không xử lý old log indexes, support tickets, exports và backup snapshots. Change plan cần data disposition và evidence.

## 40. CI/CD gates cho API logging minimization

~~~mermaid
flowchart TD
    A["API/SDK/config or log schema change"] --> B["Inventory fields, sources and recipients"]
    B --> C["Data classification and purpose review"]
    C --> D["Static forbidden field and logger checks"]
    D --> E["Unit tests for enum/route/schema"]
    E --> F["Integration synthetic request tests"]
    F --> G["Inspect app/gateway/APM/broker outputs"]
    G --> H["Sensitive canary + log injection tests"]
    H --> I["Security audit positive coverage tests"]
    I --> J{"Policy/contract gates pass?"}
    J -->|No| K["Block or approved limited exception"]
    J -->|Yes| L["Staged rollout + runtime drift detection"]
    L --> M["Retention/export/backups monitoring"]
~~~

### 40.1. Static scanning hữu ích nhưng không đủ

Grep tìm log(request) không bắt được dynamic reflection, HTTP wire logging, ORM binding logger hay APM vendor. Kết hợp runtime output inspection ở production-like configuration.

### 40.2. Negative và positive tests

Không chỉ kiểm rằng phone/token không xuất hiện; cần chứng minh service vẫn có route/status/error category để điều tra, và mandatory audit events được ghi với completeness phù hợp.

### 40.3. Không log test failures raw

CI runner hay test framework có thể in request body khi assertion fail. Dùng safe summaries và synthetic samples; hạn quyền/tạo TTL cho CI artifacts.

### 40.4. Kiểm tra theo từng phiên bản

Spring Boot, Logback, Jackson, OpenTelemetry, gateway provider và collector có default behavior khác. Chạy tests trên actual dependency/config versions; không suy từ ví dụ công khai.

### 40.5. Runtime drift sau deploy

Một deploy có thể đi qua gateway config khác staging. Dùng synthetic probes có payload marker giả, inspect all approved sinks, monitor unknown attributes và emergency rollback.

## 41. Java/JUnit: kiểm tra log event không chứa giá trị giả nhạy cảm

Ví dụ unit test cho logger ở mục 14 với **Logback** (một implementation của SLF4J). Nó minh họa cách inspect formatted messages trong unit test; production cần integration tests thêm gateway, APM, audit và broker outputs.

~~~java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

public class SafeOrderLoggerTest {
    @Test
    void outputContainsOnlyApprovedCategories() {
        Logger backingLogger = (Logger) LoggerFactory.getLogger(
            SafeOrderLogger.class
        );

        ListAppender<ILoggingEvent> events = new ListAppender<>();
        events.start();
        backingLogger.addAppender(events);
        try {
            new SafeOrderLogger().record(
                SafeOrderLogger.Operation.ORDER_STATUS_LOOKUP,
                SafeOrderLogger.Outcome.DENIED,
                42
            );

            List<String> messages = events.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .toList();

            assertTrue(messages.stream().anyMatch(
                value -> value.contains("ORDER_STATUS_LOOKUP")
                    && value.contains("DENIED")
            ));

            String joined = String.join("\n", messages);
            assertFalse(joined.contains("test-secret-canary"));
            assertFalse(joined.contains("fake.person@example.invalid"));
            assertFalse(joined.contains("raw_request_body"));
        } finally {
            backingLogger.detachAppender(events);
            events.stop();
        }
    }
}
~~~

### 41.1. Test này chỉ chứng minh trường hợp được thử

Vì logger được gọi với enums, canaries không thực sự đi qua đường HTTP. Bài test minh họa log schema không cần raw input; một **integration test** phải gửi fake raw phone/token qua API và kiểm tra output của mọi collector đã được kết nối.

### 41.2. Cấu hình test logger có thể khác production

Test cần scope logback appender, test isolation, logging levels và thread safety. Code mẫu giả định Logback là backend, SLF4J version/config phù hợp; nếu dự án dùng backend khác, dùng capture adapter tương ứng.

### 41.3. Không để test framework in captured secrets

Chỉ dùng synthetic canaries; không test bằng production credentials. Nếu test thất bại, report chỉ nên có safe marker và category.

## 42. E2E test: synthetic PII qua mọi lớp

Một bài test xuyên hệ thống có thể gửi request giả đến API với secret-like marker ở header, body, URL query, invalid JSON và downstream event, rồi truy tìm marker trong các log sinks **mà test được quyền xem**.

### 42.1. Thiết lập

- Môi trường biệt lập có ứng dụng, gateway, APM, broker/consumer và log exporters tương ứng.
- Fake phone/email/token values độc nhất cho từng test.
- Safe test accounts/tenant không chứa production identity.
- Spec các fields được phép xuất và mandatory audit events.
- Connector access đủ để scan all intended sinks; nếu thiếu thì UNKNOWN, không PASS giả.

### 42.2. Test matrix tối thiểu

1. Happy-path GET/POST không ghi body/headers/path raw.
2. Authentication failure với fake Bearer token không làm token lộ.
3. Validation failure với fake email/phone không echo raw values.
4. URL có query marker không xuất trong gateway/CDN logs.
5. Downstream HTTP 5xx không làm provider response body chảy vào logs.
6. ORM error không ghi bind parameters/SQL literals.
7. Event parse failure không dump full payload vào DLQ logs.
8. APM span không chứa baggage/exception message nhạy cảm.
9. Metrics labels chỉ gồm bounded categories.
10. Authorized security audit event vẫn được ghi theo approved schema.
11. Log injection markers không tạo record giả.
12. Collector/vendor export và buffers không chứa forbidden markers.
13. CI/report artifacts không chứa fake secrets ngoài test-control scope.

### 42.3. Test output cần có phạm vi

Báo scan coverage, sinks, connector versions, observed field schema, allowlist violations, audit counts và unknown. Không suy “không thấy marker” = “mọi dữ liệu cá nhân đều không thể bị log”.

### 42.4. Test chi phí/thời gian vẫn nên thực tế

Không cần OCR hình ảnh hoặc dump binary file để chứng minh field omission. Dùng synthetic descriptors và canary markers được phê duyệt; nếu nguồn là PDF/upload, kiểm tra metadata-only logging và bản copy policies.

## 43. Monitoring, quality metrics và dashboard vận hành

Một chính sách log minimization tốt cần vừa **không ghi trường cấm** vừa **đủ tín hiệu** cho SLO, security audit và troubleshooting.

| Metric/KPI | Câu hỏi cần trả lời |
|---|---|
| % API operations có approved log contract | Contract coverage |
| % fields đã classification/purpose review | Metadata governance |
| Forbidden field violations | Có trường raw không được phép? |
| Unknown attributes sau nâng SDK | Schema/config drift |
| Raw body capture enabled count | Nguồn thu thập nhạy cảm |
| Gateway/APM source configuration drift | Có lớp nào bỏ qua allowlist? |
| Log injection/invalid parse count | Input text có phá parser? |
| High-cardinality dimension violations | Labels có raw identifier? |
| Synthetic secret canary findings | Rò từ endpoint tới sink nào? |
| Collector buffering/retry queue age | Raw copies sống bao lâu? |
| Policy-sampled events vs overload-dropped | Drop chủ động hay mất dữ liệu? |
| Full request/error metrics coverage | SLI có đáng tin? |
| Mandatory security audit coverage | Có thiếu sự kiện bắt buộc? |
| Log exporter/vendor/region drift | Recipient nào nhận dữ liệu? |
| Expired-not-deleted logs/copies | Retention enforcement |
| Open/pending deletion/hold findings | Lifecycle backlog |
| Unreviewed debug/TRACE windows | Temporary diagnostics có rollback? |
| Cross-tenant log query violations | Query isolation |
| Privileged log export/downloads | Secondary copies |
| Time from leak detection to source fix | Incident response effectiveness |
| Time to verify past copy remediation | Actual cleanup |
| Missing connector/API scan coverage | Độ tin cậy kiểm chứng |

### 43.1. Không dùng “số log đã giảm” làm chứng nhận privacy

Một pipeline giảm bytes 90% vẫn có thể lộ token trong 10% còn lại. Tách **volume, security effectiveness, audit completeness và retained data quality** thành chỉ số riêng.

### 43.2. Không biến dashboard thành log leak khác

Một metric có raw email/phone/orderRef trong label tạo index dữ liệu cá nhân. Dashboard rộng nên hiển thị categories/aggregates, drill-down có quyền.

### 43.3. Phân biệt compliance và observation coverage

Nếu canary scanner không thể đọc vendor export hoặc collector spool, ghi UNKNOWN/NOT_OBSERVED, không đổi thành PASS. “Không phát hiện” chỉ có nghĩa trong những sinks và time windows đã kiểm.

### 43.4. Log không có dữ liệu cá nhân nhưng không đủ diagnostic

Dữ liệu quá ít có thể khiến không phát hiện outage. Mục tiêu là **tối thiểu nhưng đủ**, dùng status/route/error categories, full aggregate metrics và approved audit, không chuyển sang raw payload khi thiếu thông tin.

## 44. Incident runbook: raw token hoặc PII xuất hiện trong API logs

### 44.1. Dấu hiệu khởi phát

Một synthetic canary hoặc DLP detector phát hiện Authorization token, recipientPhone hoặc supportNote trong gateway logs hoặc APM traces. Incident phải xác định **data đã đi qua đâu**, không chỉ vị trí detector thấy.

### 44.2. Quy trình xử lý theo bước

1. **Xác minh finding:** Kênh, trường, category, eventRef, timestamp, scope, detector confidence. Không paste raw token/PII sang group chat.
2. **Contain source:** Tắt hoặc hạn chế chính xác raw body/header/exception capture trong phạm vi được duyệt; bảo đảm mandatory audit không mất coverage.
3. **Bảo vệ credentials:** Nếu có credential thật bị lộ, đánh giá revoke/rotate theo credential authority và incident process, không in token để đối chiếu trong ticket.
4. **Map data flow:** App logger, ingress, WAF, sidecar, APM, collector, SIEM, dashboards, exports, alert emails, provider region, backups.
5. **Xác định field/classification/purpose:** Đối chiếu data inventory, operation, tenant/record scope, affected subjects, obligations.
6. **Đánh giá evidence có quyền:** Lưu metadata-only incident evidence; nếu cần giữ raw làm chứng cứ, dùng kho riêng có hold/TTL/ACL theo case.
7. **Tìm bản phát sinh:** Log store/index, cold tier, retry spool, DLQ, archived files, tickets và local downloads, xác định actual copies có thể kiểm.
8. **Khắc phục dữ liệu đã tồn tại:** Xóa/restrict/mask/reindex theo quyền và retention/hold; gửi vendor/recipient requests khi phù hợp.
9. **Kiểm tra actual deletion:** Provider reported status khác verified outcome. Ghi Pending/Held/Unknown và không tuyên bố tất cả copies đã xóa khi thiếu chứng cứ.
10. **Sửa source instrumentation:** Thay serialize object bằng allowlist, sửa gateway/APM/ORM config; thêm tests theo đúng leak path.
11. **Chạy regression:** Synthetic canaries ở happy path và error path, verify backend/collector/export; kiểm tra security audit đầy đủ.
12. **Postmortem:** Root cause, policy/version drift, data sharing scope, impact, cleanup evidence, owner và prevention milestones.

### 44.3. Không dùng incident mode để làm mọi thứ tệ hơn

Khi đã có rò, không bật DEBUG 100% với raw body để tìm thêm thông tin. Sử dụng controlled metadata/counters và một investigation workflow có thẩm quyền.

### 44.4. Đừng xóa evidence đang hold hợp lệ

Một số records có nghĩa vụ giữ cho incident/forensic case. Tách bản làm chứng cứ scoped khỏi log vận hành diện rộng, kiểm tra legal hold trước disposition.

### 44.5. Giới hạn kết luận

Có thể nói “source-side capture đã bị vô hiệu hóa, vendor index trong scope được xác minh đã xóa”. Không được khẳng định “không ai từng truy cập” hoặc “mọi external device đã xóa” khi logs/recipient attestations không đủ.

## 45. Case study: giảm log trong hệ thống giao hàng Spring Boot

### 45.1. Kiến trúc giả lập

Order Service (Spring Boot), Payment Adapter, Delivery Service, API Gateway, WAF, PostgreSQL, Kafka, consumer, Data Warehouse, Support SaaS, APM vendor và SIEM. Dữ liệu nguồn:

~~~text
Order:
  orderRef              INTERNAL / linkable
  tenantRef             INTERNAL / scope
  status                INTERNAL
  estimatedDeliveryAt   INTERNAL
  recipientPhone        CONFIDENTIAL
  shippingAddress       CONFIDENTIAL
  supportNote           UNKNOWN_UNSTRUCTURED
  paymentCredentialRef  RESTRICTED
  externalPartnerRef    CONTROLLED_RECIPIENT
~~~

Nhãn chỉ minh họa cho học tập; policy thực cần đánh giá ở cấp field/tenant/purpose.

### 45.2. Thiết kế ban đầu

- Gateway ghi raw request line, Authorization header và X-Forwarded-For.
- Controller log.info toàn OrderRequest khi POST lỗi.
- Spring HTTP client debug capture raw payment provider response.
- ORM logger ghi bind parameters trong production.
- APM span recordException có full message chứa SQL/phone.
- Kafka consumer dump message body khi deserialization fail.
- Tail sampler của vendor chỉ giữ 5%, team nghĩ đã tối thiểu hóa.
- SIEM export weekly CSV cho mọi ops users.
- Support tickets chứa curl command với raw access token.
- Log retention chưa có data map cho DLQ, backup và object versions.

### 45.3. Rủi ro

| Điểm sai | Tác động | Biện pháp |
|---|---|---|
| Gateway raw URL/headers | Credential/identifier egress | Log format allowlist, source exclusion |
| Controller raw request | Contact/address trong stdout | DTO/enum safe logger |
| Payment client wire logs | Credential, financial metadata | Disable raw client tracing |
| ORM bind logs | Phone/payment values | QueryRef + duration, no values |
| APM raw exception | Span leakage tới vendor | Safe category, early instrumentation |
| Kafka full payload logging | PII vào DLQ/support | Event metadata, schema validation |
| Sampling 5% làm “miễn trừ” | 5% vẫn nhạy cảm | Field omission trước sampling |
| SIEM export diện rộng | Secondary copies | Access/export policy và copy ledger |
| Ticket có curl token | Credential compromise | Metadata-only evidence, rotation |
| Không quản lý backups | Old raw logs tồn lâu | Retention/hold/deletion gates |

### 45.4. Thiết kế cải tiến

1. Data owner và platform phê duyệt log contract HTTP_REQUEST_COMPLETED và DELIVERY_EVENT_PROCESSED.
2. Gateway ghi route template, method, status, duration và error categories; không raw URL/body/token.
3. Spring Boot ghi safe enum Operation/Outcome, generated requestRef; không serialize OrderEntity.
4. Error handler trả code/correlationRef, không echo raw input hoặc throwable chứa PII.
5. HTTP client/ORM/APM cấu hình no payload, no bind value, no raw exception message.
6. Kafka consumer ghi eventType/schemaVersion/outcome/attempt; không dump body khi fail.
7. Metrics counters/histograms theo route/status để tính SLI độc lập diagnostic sample.
8. Mandatory security audit có schema/pipeline riêng, bounded fields, monitoring delivery gaps.
9. Collector/OTel/SIEM chỉ nhận schema approved; exporter/regions/recipient đã được review.
10. Access vào log query có tenant/purpose/role và export permission riêng.
11. Data lifecycle cho log store, alert copies, DLQ/outbox, vendor tiers và backups.
12. Synthetic canary tests chạy qua API error paths, gateway và APM trước mỗi rollout.
13. Incident mode tăng sample rate có time window mà không mở raw payload capture.
14. Khi phát hiện vi phạm cũ, track per-copy actual remediation, không chỉ thay code.

### 45.5. Luồng mới

~~~mermaid
flowchart LR
    A["Client request with business payload"] --> B["Gateway: route/status only"]
    B --> C["Spring Boot: auth + minimal DTO"]
    C --> D["Business DB/service"]
    D --> E["Event with approved fields"]
    E --> F["Broker and authorized consumers"]
    B -. "safe gateway event" .-> G["Approved structured telemetry"]
    C -. "safe enum event" .-> G
    F -. "safe processing outcome" .-> G
    G --> H["Controlled collector and backend"]
    H --> I["Scoped dashboards and export"]
    J["Full aggregate metrics"] --> K["SLI/SLO monitoring"]
    L["Required security audit"] --> M["Separate durable audit sink"]
    N["Data labels + purpose + retention"] --> C
    N --> E
    N --> H
~~~

### 45.6. Kết quả đánh giá

- Trong những output được test, không thấy synthetic phone/token canaries ở logs/gateway/APM/DB tracing.
- API vẫn có operation/status/error categories, route latency và metrics đủ phân tích.
- Các audit bắt buộc theo policy vẫn có coverage được theo dõi.
- Log access/export được thu hẹp và copy inventory có owner/retention.
- Các raw log copies lịch sử có trạng thái Verified/Pending/Held/Unknown riêng.

### 45.7. Không tuyên bố vượt bằng chứng

Không có canary trong một trace không chứng minh không có bất kỳ loại PII nào trên mọi request. Vendor deletion request accepted không chứng minh physical erasure ngay; các bản local hoặc external chưa quan sát phải nêu rõ.

## 46. Ma trận kiểm thử API logging minimization

| Trường hợp | Kết quả mong đợi |
|---|---|
| HTTP GET bình thường | Safe method/route/status/duration |
| API path chứa raw customer ID | Chỉ log route template |
| Query chứa fake phone/token | Không xuất ở gateway/app/APM |
| Header Authorization | Không log raw |
| Cookie/Set-Cookie | Không log raw |
| X-Forwarded-For do client giả | Không tự coi là trusted identity |
| User-Agent chứa newline | Không log raw/inject fake record |
| Referrer có token | Không log full URL |
| Request body có fake phone/address | Không capture |
| Response có raw PII | Không capture body |
| File multipart upload | Log size/type category, no file bytes |
| Invalid JSON chứa fake token | Safe validation category |
| Unknown field trong request | Không xuất log dưới dạng raw |
| Spring controller exception | No raw message/stack trong default log |
| Framework error trước controller | Safe default error path |
| 404 không có matched route | Category UNMATCHED, no raw URI |
| 500 sau filter exception | Xác định status/duration coverage |
| Async servlet completion | Một event với đúng final status nếu thiết kế |
| Reactor thread switch | MDC/context không bị leak |
| Reused thread tenant A → tenant B | Không có MDC stale |
| Client-supplied correlation ID inject newline | Reject/normalize |
| Safe logger enum | Expected operation/outcome |
| Logger placeholder với raw entity | Test phát hiện forbidden field |
| ORM bind parameter logging bật | Fail privacy gate |
| DB exception có SQL values | Safe error category |
| HTTP client wire debug bật | Fail privacy gate |
| WAF sampled request có PII | Source suppression/exception review |
| API gateway full URL default | Config drift finding |
| APM span exception message chứa token | Fail canary |
| Trace baggage chứa email | Fail schema |
| Collector redacts sau external receiver | Boundary risk finding |
| Tail sampling 1% còn raw phone | Fail privacy, dù volume thấp |
| Metric label chứa orderRef | Cardinality/PII failure |
| Structured JSON field ngoài schema | Reject/review |
| Log injection ký tự CRLF | Không tạo dòng giả |
| Log value chứa ANSI escapes | Escaped/bounded hoặc không ghi |
| Hash phone coi Anonymous | Risk review fail |
| Kafka consumer dump payload | Fail |
| Kafka key chứa phone | Fail |
| DLQ retention không có schedule | Lifecycle finding |
| DLQ replay record deleted | Restore/replay gate |
| Security audit bị diagnostic sampling | Fail completeness |
| Security audit thiếu token/raw body | Pass minimal fields |
| Audit queue full | Gap metrics/alert, xử lý theo policy |
| SIEM viewer khác tenant query logs | Denied |
| Ops Viewer export raw logs | Denied nếu không có action |
| Saved dashboard link chứa email | Privacy finding |
| Alert email gửi raw exception | Fail |
| Vendor exporter region mới | Recipient review |
| CI test failures in fake tokens | Safe report only |
| Scanner bị 403 | UNKNOWN, không PASS |
| Log output trống hoàn toàn | Kiểm tra positive observability/audit |
| Hết TTL ở index nhưng backup còn | Không tuyên bố toàn bộ đã xóa |
| Legal hold trên một log subset | Scoped hold handling |
| Partner download copy chưa xử lý | Pending external copy |
| Incident mode raw capture 100% | Fail guardrail |
| Incident mode tăng sanitized traces | Time-bound/approved |
| Log policy tăng field sau SDK upgrade | Contract drift gate |
| Correlation lookup thiếu quyền | Denied |
| Client retry làm log trùng | Bounded eventRef/dedupe understanding |
| SLI tính theo retained error-biased logs | Invalid inference |
| Credentials bị ghi vào support ticket | Incident/rotation/copy review |
| Backup restore logs đã disposed | Restore/deletion gate |
| CI test dùng production customer data | Fail test-data policy |
| Vendor reported deletion nhưng chưa verify | Pending/recipient-reported |

### 46.1. Kiểm thử âm và dương

Không ghi raw data là cần, nhưng hệ thống vẫn phải đo latency, status, error categories và bảo đảm audit bắt buộc. Test chỉ “không có bất kỳ log nào” không đáp ứng observability hay accountability.

### 46.2. Kiểm tra nhiều lớp

Một Spring unit test không kiểm tra gateway format, WAF sample, telemetry vendor hoặc Kafka DLQ. E2E test cần kiểm tra những sinks được phê duyệt và báo nơi chưa có observation.

### 46.3. Nguồn dữ liệu test

Chỉ dùng synthetic phone/email/token và dữ liệu giả được duyệt. Test fail không được tự dump raw request/response làm artifact.

## 47. Anti-patterns và cách sửa

| Anti-pattern | Hậu quả | Hướng sửa |
|---|---|---|
| Log raw HttpServletRequest | Body/header/URI lộ | Allowlisted schema |
| Log JSON entity “để debug” | Field mới tự vào logs | Operation DTO/enum |
| Hide body ở dashboard | Backend vẫn có raw | Omit tại nguồn |
| Redact chỉ ở vendor | Raw đã đến recipient | Suppress trước egress |
| Sampling 1% là đủ privacy | Samples vẫn lộ PII | Field minimization |
| Truncate raw body | Secret đầu chuỗi còn | Không capture body |
| Hash phone/email và gọi Anonymous | Brute-force/linkability | Risk/controlled tokenization |
| Log raw URL cho 404 | IDs/query bị lộ | UNMATCHED route category |
| Log X-Forwarded-For như identity tin cậy | Spoof/PII | Trusted proxy rules |
| MDC chứa user email | Leak qua logs/threads | Random requestRef, cleanup |
| Throwable nguyên vẹn ở mọi ERROR | Message/SQL/payload leak | Safe code + scoped diagnostics |
| SQL bind logger bật mặc định | PII trong console | Disable raw binds |
| Client wire logging cho payment | Secrets/provider body | Minimal operation telemetry |
| Kafka consumer log full event | DLQ/PII copies | EventRef/error category |
| Log body trước authorization | Untrusted PII collection | Metadata only |
| Bỏ audit vì cần log ít | Mất accountability | Separate minimal audit |
| Audit chứa full request body | Overcollection | Approved audit schema |
| HTTP 200 = business success | Sai metrics | Explicit outcome semantics |
| Metric label dùng raw order ID | Cardinality/identity index | Route/status/category |
| Không kiểm tra gateway/WAF | Source leak tồn tại | End-to-end map |
| Unknown field auto chấp nhận | Schema drift rò | Deny/review extension |
| CI scan không thấy PII = 100% sạch | Blind spots | Coverage/unknown reporting |
| Dùng prod tokens để test | Tạo leak | Synthetic canaries |
| Tăng DEBUG vô thời hạn | Raw overcapture/retention | Time-boxed policy |
| Incident export raw logs vào chat | Secondary copy không kiểm soát | EvidenceRefs/secure case |
| Delete search index = toàn bộ đã xóa | Backups/exports còn | Copy inventory/verification |
| Một TTL cho mọi signals | Sai purpose/holds | Per-family schedule |
| SIEM role Viewer cho mọi tenant | Cross-tenant leakage | RBAC/ABAC/tenant separation |
| Config IaC bật lại raw capture | Regression | Desired-state controls |
| Truy vấn SIEM theo raw phone | New identity index | Controlled lookups/refs |
| Bỏ error logs khi sampling | Miss rare incident | Metrics + priority diagnostics |

## 48. Bài tập tình huống

### A — GET status nhưng access log ghi phone ở query

**Câu hỏi:** Có thể giữ nguyên và rút ngắn TTL không?

**Gợi ý:** TTL giảm lifetime nhưng không loại overcollection. Đổi API/client usage và log route template, không query values.

### B — Spring Boot log.error với raw exception

Exception từ PostgreSQL chứa SQL bind value là fake phone.

**Câu hỏi:** Đổi level ERROR sang DEBUG có đủ?

**Gợi ý:** Không. Lỗi vẫn có thể xuất khi debug bật; dùng error category an toàn và xử lý raw traces trong scope.

### C — Gateway WAF giữ 1% payloads

**Câu hỏi:** Có còn vấn đề privacy?

**Gợi ý:** Có. Mẫu chứa PII đã đi qua WAF/collector; xem source suppression, recipient và backup.

### D — Kafka consumer deserialize fail

Consumer ghi toàn JSON event vào log cho developer.

**Câu hỏi:** Cách giữ diagnostic value?

**Gợi ý:** Ghi eventType/schemaVersion/controlled eventRef, bounded parse error category, retry state; không raw payload.

### E — Log metrics có customerRef label

**Câu hỏi:** Tại sao không chỉ là chi phí cardinality?

**Gợi ý:** Metric backend thành index hành vi cá nhân; giảm label scope, dùng approved aggregate categories.

### F — Audit truy cập Restricted bị trace sampling bỏ

**Câu hỏi:** Có thể chấp nhận?

**Gợi ý:** Không nếu chính sách cần đầy đủ; tách audit minimal fields và durable pipeline.

### G — APM vendor đã nhận raw phone rồi mới redaction

**Câu hỏi:** Có thể coi dữ liệu chưa chia sẻ?

**Gợi ý:** Không. Raw đã vượt boundary; source/edge omission và xử lý provider copies.

### H — Mobile app lưu JSON offline

Server đã xóa log body và từ chối export raw.

**Câu hỏi:** Đã kiểm soát mọi copy?

**Gợi ý:** Chưa. Mobile cache/download có lifecycle và quyền riêng; phối hợp consumer contract và deletion propagation.

### I — JWT được log dạng 8 ký tự đầu

**Câu hỏi:** Có nên cho phép mặc định?

**Gợi ý:** Không. Tránh log token; dùng verified credentialRef trong audit scoped nếu thực sự cần.

### J — Incident mode tăng trace sampling từ 5% lên 100%

**Câu hỏi:** Khi nào chấp nhận?

**Gợi ý:** Chỉ với attributes đã sanitize, quota/TTL/time window và approval phù hợp; không bật raw body.

### K — Scanner logs mất quyền

CI báo zero violations.

**Câu hỏi:** Có phải PASS?

**Gợi ý:** Không. UNKNOWN_COVERAGE; sửa connector và báo phạm vi chưa test.

### L — Support ticket có curl gồm Authorization

**Câu hỏi:** Sửa log tại app có xử lý ticket cũ?

**Gợi ý:** Không. Credential response/rotation và ticket copy remediation theo incident workflow.

### M — 0 error logs trong 24 giờ

Collector outage kéo dài, dashboard nói service không có lỗi.

**Câu hỏi:** Sai gì?

**Gợi ý:** Missing signal không phải zero errors; dùng independent full counters và exporter health.

### N — Logback ListAppender unit test PASS

Nhưng gateway ghi raw URLs.

**Câu hỏi:** Vì sao unit test không đủ?

**Gợi ý:** Nó chỉ kiểm logger trong một process; E2E cần gateway/WAF/APM/export sinks.

### O — Người dùng yêu cầu xóa và source row bị xóa

Một DLQ message cũ vẫn chứa contact.

**Câu hỏi:** Cần làm gì?

**Gợi ý:** Kiểm tra scope/hold/retention, downstream copies, DLQ cleanup/replay gate, actual evidence.

### P — API route mới được deploy

Pattern chưa có trong allowlist, filter ghi UNMATCHED.

**Câu hỏi:** Nên fallback log raw URL?

**Gợi ý:** Không. Cập nhật approved route contract/test; tạm giữ UNMATCHED category và cảnh báo drift.

## 49. Checklist triển khai API logging minimization

### 49.1. Kiểm kê và thiết kế

- [ ] Có map gateway, WAF, mesh, app, DB, client, APM, broker, exporter và logs backups.
- [ ] Có owner, purpose, classification và recipient cho từng log signal.
- [ ] Diagnostic khác mandatory security audit và business records.
- [ ] Có per-field allowlist với type, bounded values và max length.
- [ ] Không raw request/response body, headers, Authorization, Cookie hoặc query values mặc định.
- [ ] Không log raw URL/path; dùng route template/operation ID.
- [ ] Không log raw exception messages/SQL binds/provider response.
- [ ] Không dùng personal identifiers làm metric labels/correlation IDs.
- [ ] Unknown fields/new framework attributes được deny/review.

### 49.2. Java/Spring Boot và messaging

- [ ] Logger gọi enum/safe category, không serialize entity hoặc DTO nhạy cảm.
- [ ] Servlet/WebFlux request lifecycle và MDC/context cleanup đúng.
- [ ] 404/unmatched/error paths không fallback raw URI/body.
- [ ] Error handler có safe problem codes và correlationRef.
- [ ] HTTP client/wire logging/ORM bind logs được rà theo version.
- [ ] Auto-instrumentation spans/exception events được kiểm tra.
- [ ] Kafka/outbox/DLQ logging chỉ có metadata tối thiểu.
- [ ] Replay tuân current deletion/correction/hold policy.
- [ ] Required audit độc lập khỏi diagnostic sampler.

### 49.3. Truyền, lưu và truy cập

- [ ] Sanitization/omission ở trước external trust boundary.
- [ ] Collector queues, disk spool và retry copies có size/TTL/ACL phù hợp.
- [ ] SIEM/SaaS/provider/region/partner được ghi nhận trong data map.
- [ ] Log backends có RBAC/ABAC/tenant/compartment scopes.
- [ ] Export/download là action được phân quyền và audit.
- [ ] Alerts, dashboards, saved queries và tickets không có raw PII/secrets.
- [ ] Retention schedules cho diagnostic/audit/incident/buffers/DLQ được duyệt.
- [ ] Backup/immutable object versions và restores được xử lý theo policy.
- [ ] Holds scoped, không tự cấp quyền đọc rộng.
- [ ] Deletion outcomes Verified/Pending/Held/Unknown được phân biệt.

### 49.4. Kiểm thử, giám sát và incident

- [ ] Log schema/JSON fields tests có strict allowlist.
- [ ] Synthetic secret/PII canaries đi qua error và happy paths.
- [ ] Test gateway, WAF, APM, client, ORM, broker và collector sinks.
- [ ] Test CRLF/Unicode/ANSI log injection và value limits.
- [ ] Test missing routes, async context, reused threads/cross-tenant.
- [ ] Test positive observability và mandatory audit coverage.
- [ ] Theo dõi raw capture config drift qua CI/CD/IaC.
- [ ] Theo dõi unknown scan coverage, exporter loss, backlog và retention drift.
- [ ] Incident high-sampling không bypass field omission.
- [ ] Có runbook source fix, credential handling, copy inventory, cleanup.
- [ ] Không dùng production PII/tokens trong test artifacts.
- [ ] Chỉ báo kết quả trong phạm vi đã kiểm chứng; không tuyên bố universal absence.

---

**Điểm cần ghi nhớ:** **API logging minimization** là bảo đảm log phục vụ đúng mục đích bằng **trường tối thiểu, giá trị giới hạn, nơi nhận có quyền, thời hạn giữ và vòng đời bản sao rõ ràng**. Hãy **bỏ raw body, query, credentials, exception values và PII ngay tại điểm tạo log**, không đợi collector, dashboard hoặc sampling xử lý. Ghi **route template, status, latency, safe error categories và opaque correlation refs** thường đủ cho nhiều nhiệm vụ vận hành; security audit bắt buộc phải có schema và độ đầy đủ được quản trị riêng. Spring Boot, gateway, WAF, HTTP clients, ORM, APM, broker, DLQ, SIEM, exports và AI/tool telemetry đều là những nguồn/copy phải rà. **Sửa nguồn không tự xóa bản log cũ; quyền truy cập, retention, deletion, hold và restore gates cần có actual evidence.** Kết quả kiểm chứng chỉ có giá trị trong những paths/sinks đã quan sát, với trạng thái Unknown/Pending được ghi trung thực.




