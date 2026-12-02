# Minimize log fields

## 1. Minimize log fields là gì?

**Minimize log fields** là thực hành **giới hạn các trường dữ liệu được ghi vào application logs, audit events, security events, traces, metrics và những bản telemetry liên quan**, sao cho mỗi trường có **mục đích được phê duyệt, mức chi tiết tối thiểu, phạm vi người xem, retention và vòng đời** phù hợp. Mục tiêu là giữ đủ bằng chứng để vận hành, chẩn đoán và phát hiện sự cố, nhưng **không tạo ra một kho dữ liệu cá nhân/bí mật thứ hai chỉ vì hệ thống dễ ghi log**.

Ví dụ API xử lý một yêu cầu cập nhật địa chỉ giao hàng. Một dòng log không nên lưu toàn bộ request JSON gồm **tên, số điện thoại, địa chỉ, ghi chú, access token và hồ sơ tài khoản**. Nếu mục đích chỉ là phân tích lỗi cập nhật, những dữ liệu như **event name, service, route template, safe request correlation ID, error code, tenant scope đã giảm, latency và outcome** có thể đủ. Khi cần điều tra theo một record cụ thể, hệ thống có thể dùng **opaque record reference** để truy xuất hồ sơ nguồn thông qua quyền riêng, thay vì đưa raw payload vào mọi log line.

Bài **“Minimize log fields”** thuộc chương **Logging và telemetry** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học thực hành **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Bài này đặt trọng tâm vào **ngăn dữ liệu dư thừa được ghi ngay từ source**, rồi kiểm soát bản sao của telemetry ở mọi collector, queue, sink, export và backup.

**Nguyên tắc cần nhớ từ đầu:** tốt hơn hết là **không tạo trường nhạy cảm trong log event**. Redaction ở collector có giá trị như defense-in-depth, nhưng thường đã quá muộn nếu raw payload đi qua SDK buffer, stdout, file agent, sidecar hoặc network trước khi được xóa.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **application log, audit log, security event, access log, distributed trace, metric và session replay**.
2. Lập ma trận **event–purpose–field necessity** với nguyên tắc allowlist và deny-by-default cho trường mới.
3. Xác định các trường có thể nhạy cảm: **PII, secret, token, IP, user agent, URL, SQL parameters, trace baggage, prompts, model outputs, request headers/body**.
4. Thiết kế **event schema, cardinality limits, bounded values, safe identifiers và classification/retention**.
5. So sánh **omit, generalize, truncate, mask, tokenize, HMAC pseudonymize, sample** và hiểu giới hạn từng phương pháp.
6. Thiết kế điểm kiểm soát **trước serialization** cùng logging SDK, HTTP middleware, ORM, framework và exporter.
7. Ngăn rò rỉ qua **exception stack, debug logs, retries, queues, DLQ, traces, metrics labels và dashboards**.
8. Bảo toàn **audit/security evidence tối thiểu nhưng có integrity**, không lấy minimization làm cớ tắt sự kiện bảo mật cần thiết.
9. Viết **policy YAML, pseudocode Python, ví dụ Java/Spring** cho structured logging an toàn.
10. Xây **test matrix, CI scans, monitoring, incident response, retention/deletion và ownership**.
11. Tính chỉ số **event schema coverage, sensitive-field exposure, sink drift và diagnostic utility**.
12. Giải thích vì sao **hash email không đồng nghĩa anonymization**, **redaction regex không đủ**, và **log encryption không thay minimization**.

## 2. Vì sao logging thường trở thành một bản sao dữ liệu ngoài ý muốn?

Telemetry được tạo trong nhiều lớp: gateway, application, exception middleware, database/ORM, message consumer, API client, tracing SDK, metrics exporter, reverse proxy, service mesh, CI/CD và cloud audit. **Mỗi lớp có thể lưu một phần nội dung khác nhau** mà application developer không trực tiếp thấy.

| Nguồn | Ví dụ dữ liệu bị ghi quá mức | Rủi ro |
| --- | --- | --- |
| HTTP access log | Full URL chứa email/token, query string và path param nhạy cảm | PII/secret trong gateway, CDN và APM |
| Request logging middleware | Toàn bộ request/response body | Data replication vào log pipeline |
| Exception handler | Object.toString(), nested payload, SQL params | Lộ raw customer profile trong errors |
| ORM/SQL debug | Query bind values, INSERT/UPDATE raw fields | PII trong DB logs hoặc stdout |
| Messaging client | Full Kafka/RabbitMQ body khi retry | Consumer/broker/DLQ tạo bản sao |
| OpenTelemetry traces | HTTP attributes, span events, baggage chứa identifiers | Dữ liệu nhạy cảm đi qua exporters |
| Metrics | Email/username/request ID ở label | Cardinality explosion và PII exposure |
| Authentication middleware | Authorization header, cookie, OTP hoặc token claims | Account compromise |
| AI/LLM observability | Prompt, model response, tool output và tài liệu RAG | Trích xuất hồ sơ, bí mật, dữ liệu chủ thể |
| Frontend analytics | Form field values, URL, session replay/screenshot | Thu quá nhiều thông tin phía người dùng |
| Support/debug tools | Raw screenshots, copied logs, HAR và crash dumps | Bản sao ngoài IAM và retention nguồn |
| Security events | Full before/after fields, session cookies | Audit store trở thành data lake nhạy cảm |

### 2.1. Một lỗi nhỏ có thể tạo nhiều bản lưu

Nếu middleware ghi raw body của một request, dữ liệu có thể tồn tại ở **process memory buffer, stdout, sidecar agent, queue, DLQ, collector, SIEM, APM vendor, index, archive, backup và report export**. Đổi config của application hôm nay **không xóa những bản đã được ghi trước đó**.

### 2.2. Không có chuyện “chỉ log một lần nên không đáng kể”

Một event có thể được retry, nhân bản sang nhiều sinks, batch export hoặc copy vào ticket. Với hệ thống có nhiều request, một trường số điện thoại không cần thiết có thể trở thành **hàng triệu giá trị lưu ngoài data service có quyền**. Cần đánh giá **frequency, replication factor, number of principals và retention**, không chỉ kích thước mỗi event.

## 3. Sự khác nhau giữa log, audit, trace và metric

Mỗi loại telemetry có mục đích riêng, do đó **field allowlist và retention** cũng khác nhau.

| Loại | Mục đích điển hình | Các trường có thể đủ |
| --- | --- | --- |
| Application operational log | Theo dõi chức năng và lỗi | Event code, service, operation, outcome, latency bucket |
| Access log | Đếm request, xử lý HTTP, traffic investigation | Route template, method, status, safe request ID |
| Security event | Phát hiện hành vi trái quyền, điều tra | Actor safe ref, action, resource safe ref, decision/reason |
| Business audit | Ai thay một trạng thái nghiệp vụ quan trọng | Actor, old/new state code, object ref, time, approval ref |
| Distributed trace | Phân tích latency qua các services | Trace/span IDs, service, safe operation, duration, error class |
| Metric | Đo trend, SLI/SLO, alert | Counter/gauge/histogram với labels cardinality thấp |
| Diagnostic crash dump | Điều tra lỗi khó | Artifact đặc biệt có thẩm quyền, TTL, quyền và quy trình riêng |
| Session replay | Xem hành vi UI khi cần | Không mặc định thu nội dung người dùng; masking theo phạm vi |
| Compliance evidence | Chứng minh một control được áp dụng | Policy version, decision, evidence ref, verified result |

### 3.1. Audit security không đồng nghĩa dump business entity

Để chứng minh có ai đó thay trạng thái ticket, log **ticket_safe_ref, actor_safe_ref, action=STATUS_CHANGED, from=OPEN, to=CLOSED, time** có thể đủ. Không cần giữ **địa chỉ, ảnh giấy tờ và lịch sử chat** trong audit event, trừ khi có purpose/evidence requirement được phê duyệt riêng.

### 3.2. Logging ít không có nghĩa tắt hết log

Nếu chỉ log “error” mà không có **event name, safe correlation ID, service, error class**, đội vận hành không chẩn đoán được. Thiết kế đúng là **thay payload bằng metadata mang giá trị**, không làm mất detection/evidence cần thiết.

### 3.3. Cùng một field có thể hợp lệ ở sự kiện này và không hợp lệ ở sự kiện khác

Một **opaque asset ref** có thể cần cho audit của thao tác delete nhưng không cần làm **metric label**. Tên endpoint route có thể cần trong access log nhưng **full URL** với token/query thì không. Quyết định ở **event class + purpose + sink**, không cấp phép toàn cục chỉ vì field “đã được mask”.

## 4. Định nghĩa threat model của log minimization

Cần xem xét **ai có thể tạo, đọc, copy hoặc đổi cấu hình telemetry**, và họ có thể truy cập những nguồn nào.

- **Developer/debugger vô ý:** bật debug cho production và in object/raw body.
- **Người nội bộ có quyền xem log:** đọc PII không cần quyền vào database chính.
- **Tài khoản observability bị chiếm:** tìm kiếm toàn bộ lịch sử request hoặc exports.
- **Vulnerability trong log pipeline:** collector/forwarder/queue lộ raw events.
- **Third-party APM/SIEM:** nhận dữ liệu vượt mục đích hoặc region được duyệt.
- **Support vendor:** nhận HAR, screenshots, raw trace trong incident ticket.
- **Application error path:** exception chứa secret string hoặc full SQL parameter.
- **Attacker chủ động tạo dữ liệu độc hại:** chèn newline/JSON gây **log injection**, giả sự kiện hoặc làm sai log parser.
- **Correlation/join attacks:** ghép safe refs với timestamp/IP/URL để tái định danh.
- **High-cardinality metric abuse:** user input trở thành label gây chi phí và DoS telemetry.
- **Replay/backup risk:** dữ liệu từng bị xóa ở nguồn vẫn còn trong log archive/restore.

### 4.1. Trust boundaries

Telemetry có thể vượt từ **application processing boundary** sang **observability operator, cloud service, SIEM, support tool, analytics vendor và backup**. Data owner có thể chỉ cấp app quyền xử lý PII cho tác vụ giao hàng; điều đó **không tự cấp SIEM quyền giữ mọi địa chỉ**.

### 4.2. Attacker-controlled values không phải field name hợp lệ

Một user có thể đưa chuỗi bất kỳ vào headers, path, filename hoặc message. Nếu logger dùng **user input làm key, metric label, event type hoặc query name**, attacker có thể làm rối schema, injection, high cardinality và leak. Field names và event codes phải từ **schema tĩnh được duyệt**, values được kiểm giới hạn.

## 5. Classification-aware logging: nhãn và category của trường

Một schema log an toàn dựa trên **verified classification + category + purpose** ở cả nguồn và event. Taxonomy minh họa: **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN**.

| Trường/giá trị | Rủi ro thường gặp | Quyết định mặc định minh họa |
| --- | --- | --- |
| service_name, code_version | Operational metadata | Có thể ALLOW theo sink |
| event_code, error_class | Controlled enums | Có thể ALLOW nếu không chứa user content |
| route_template | Ví dụ /orders/{id} | Có thể ALLOW |
| raw path/query URL | Chứa email, token, document ID | OMIT hoặc normalize ở nguồn |
| user email/phone/address | Personal contact/location | OMIT; dùng safe ref theo purpose nếu cần |
| authorization bearer/cookie/API key | Authentication secret | NEVER_LOG_RAW |
| session ID, password reset token | Có thể là secret/linkable identifier | NEVER_LOG_RAW |
| actor_safe_ref | Opaque identity ref | CONDITIONALLY_ALLOW với quyền/retention phù hợp |
| tenant_safe_ref | Linkable identifier | CONDITIONALLY_ALLOW; không metric label tùy ý |
| asset_safe_ref | Linkable reference | Audit có thể cần; operational log ít hơn |
| IP address | Có thể là dữ liệu cá nhân nhạy ngữ cảnh | REVIEW PURPOSE; truncation/scope khi đủ |
| user agent | Fingerprinting, headers lớn/user-controlled | Normalize thành coarse client class nếu đủ |
| payment card data | Financial sensitive/regulated | NEVER_LOG_RAW trong pipeline thường |
| identity document text | Highly sensitive content | NEVER_LOG_RAW; safe category/event code |
| SQL bind values | Có thể chứa bất kỳ PII/secret | OMIT; dùng sanitized query fingerprint |
| AI prompt/response/tool output | Có thể bao gồm full PII/secret | OMIT_BY_DEFAULT, explicit controlled exception |
| raw exception message | Có thể chứa payload nhập vào | Safe error code/class thay vì message raw |
| unknown new field | Không rõ category/purpose | DROP/REVIEW, không auto-ALLOW |

**Những mức nhãn trên chỉ là ví dụ** và cần được mapping sang taxonomy có thẩm quyền của hệ thống. Một field tên customer_id không tự vô hại: nó có thể cho phép **theo dõi và liên kết dữ liệu người dùng**. Một giá trị “hashed_email” có thể vẫn nhạy cảm và không tự ẩn danh.

### 5.1. Effective classification của sự kiện

Log event có thể chứa nhiều fields; nếu một field RESTRICTED bị ghi raw, **toàn event và pipeline downstream có thể cần mức bảo vệ tương xứng**. Cách khắc phục tốt hơn là **không ghi field ấy**, thay vì mặc định nâng toàn bộ log system lên RESTRICTED rồi giữ mọi thứ lâu dài.

### 5.2. Không chỉ dựa vào tên field

Một field tên detail, payload, metadata, error_context hoặc debug_message có thể chứa raw PII. Schema cần **type, allowed value domain, sensitivity category, maximum length và transform**. Unknown arbitrary maps/JSON blobs không được tự serialise vào event.

## 6. Data minimization theo trường: quyết định cần hay không

Trước khi thêm field, người thiết kế phải trả lời:

1. **Sự kiện này phục vụ purpose gì?** Monitoring, reliability, security, audit, billing reconciliation?
2. **Quyết định nào cần field đó?** Alert, retry, triage, chứng minh quyền?
3. **Có thể dùng enum/aggregate/safe ref thay raw value không?**
4. **Ai sẽ nhận/sử dụng?** SRE, Security, business auditor, provider?
5. **Có thể giảm độ chính xác, độ dài hoặc phạm vi không?**
6. **Field có thể chứa user-controlled free text/secret không?**
7. **Nếu bị liên kết với trường khác, có xác định được cá nhân không?**
8. **Retention và quyền truy cập có được duyệt cho field/event không?**
9. **Có thuộc metric/tracing baggage khiến lan truyền không?**
10. **Nếu field bị thiếu, hệ thống vẫn debug được qua nguồn có quyền riêng không?**

### 6.1. Ma trận necessity

| Field | Debug latency | Security audit | Business operation | Quyết định khởi tạo |
| --- | --- | --- | --- | --- |
| service | Cần | Có thể | Có thể | ALLOW |
| event_name (enum) | Cần | Cần | Cần | ALLOW |
| route_template | Cần | Có thể | Ít cần | ALLOW limited |
| http_status | Cần | Có thể | Có thể | ALLOW |
| latency_ms | Cần | Không luôn cần | Có thể | ALLOW metric/trace |
| trace_id ngẫu nhiên | Cần | Hữu ích | Có thể | ALLOW có TTL |
| actor_safe_ref | Ít cần | Có thể bắt buộc | Có thể | AUDIT_ONLY nếu có purpose |
| raw_email | Không | Thường không | Không | DROP |
| auth header | Không | Không | Không | NEVER_LOG |
| full_request_body | Không cho routine | Không cho routine | Không | DROP |
| data_category (enum) | Có thể | Có thể | Có thể | CONDITIONAL |
| free_text_exception | Nguy hiểm | Nguy hiểm | Ít cần | SAFE_ERROR_CODE |
| denial_reason_code | Có thể | Cần | Có thể | ALLOW controlled enum |

### 6.2. “Nhóm Security muốn mọi dữ liệu” chưa phải purpose rõ

Một sự kiện security có thể cần **actor, action, resource scope, decision, source category, timestamp và policy version**; nếu cần raw payload để điều tra vụ việc cụ thể, dùng **quy trình evidence có quyền hẹp và retention riêng**, không bật full-body logging thường trực trên toàn hệ thống.

### 6.3. Data owner phê duyệt mục đích, không chỉ DevOps

Mục đích business và data category thường do **data owner, privacy/security và records** quyết định. Đội vận hành chọn công cụ/định dạng phù hợp nhưng không nên tự mở thu thập PII chỉ vì SIEM hỗ trợ text search.

## 7. Chiến lược xử lý field: omit, generalize, mask, tokenize và HMAC

| Phương pháp | Ví dụ | Khi hữu ích | Giới hạn |
| --- | --- | --- | --- |
| **Omit** | Không ghi phone/address | Mặc định tốt khi không cần giá trị | Có thể giảm khả năng debug nếu thiếu metadata thay thế |
| **Enum/code** | reason=INVALID_FORMAT | Chẩn đoán nguyên nhân | Code table phải kiểm soát, không encode raw input |
| **Generalize** | status=4xx, country-level khi cần | Trend/metric ít nhạy | Nhóm nhỏ có thể vẫn tái nhận dạng |
| **Truncate** | UA thành client_family | Giảm fingerprint | Không dùng truncate token/secret để coi an toàn |
| **Mask** | Chỉ phần có mục đích đối chiếu | Tình huống cụ thể được duyệt | Mask có thể vẫn là PII và liên kết được |
| **Random opaque ref** | ticket_ref=opaque-42 | Correlation trong quyền phù hợp | Mapping ref→identity vẫn nhạy cảm |
| **Tokenization** | Thay raw identifier bằng token | Giảm raw data qua logs | Token vault/mapping cần IAM và retention |
| **HMAC pseudonymize** | HMAC(secretKey, normalizedId) | Join một số events trong domain kiểm soát | Vẫn có thể là personal data; key/domain/rotation cần quản trị |
| **Plain hash** | SHA256(email) | Thường không phù hợp cho low-entropy PII | Email/phone dễ đoán/dictionary attack |
| **Sampling** | Giảm số event theo tỷ lệ | Giảm volume/chi phí | Mỗi event sample vẫn có thể chứa raw secret |
| **Aggregation** | Count theo route/status | Metrics/trends | Cardinality/nhóm nhỏ có thể lộ thông tin |

### 7.1. Ưu tiên không ghi hơn che sau khi ghi

Nếu không có purpose cho raw address, nên **omit tại logger**. Một regex redact ở collector có thể không nhận ra mọi biến thể Unicode, base64, JSON nesting, URL encoding, OCR content hoặc field renamed; raw data đã đi qua network/buffer.

### 7.2. HMAC không làm dữ liệu tự động vô danh

HMAC sử dụng secret key giúp khó tra ngược trực tiếp hơn plain SHA-256, nhưng chuỗi kết quả vẫn có thể **liên kết hành vi của một người theo thời gian**, và operator có key có thể recompute. Cần xác định **purpose, key ownership, scope/rotation, TTL và access**; trong nhiều bối cảnh vẫn là dữ liệu cá nhân giả danh chứ không phải vô danh.

### 7.3. Masking phải đánh giá khả năng tái nhận dạng

Ngay cả vài ký tự cuối số điện thoại kết hợp timestamp, endpoint và tenant cũng có thể xác định người. Không mặc định **“chỉ lưu 4 số cuối”** là an toàn tuyệt đối. Có khi một **reason code + safe request ref** là đủ.

## 8. Nguyên tắc schema-first structured logging

**Structured logging** dùng event codes và field names được kiểm soát thay cho chuỗi văn bản tự do. Đây là nền tảng để thực thi **allowlist, validation, retention và kiểm thử tự động**.

### 8.1. Phân biệt free text và controlled fields

Không nên viết:

~~~text
User john@example.test tried to update address 15 Example St;
requestBody={"name":"John","phone":"...","token":"..."}
~~~

Nên thiết kế một event:

~~~json
{
  "event_name": "DELIVERY_ADDRESS_UPDATE_REJECTED",
  "schema_version": 2,
  "service": "shipment-api",
  "environment": "production",
  "trace_ref": "opaque-trace-ref",
  "route_template": "/v1/addresses/{address_ref}",
  "outcome": "DENIED",
  "reason_code": "FIELD_VALIDATION_FAILURE",
  "latency_ms": 43,
  "policy_version": "delivery-address-policy-v5"
}
~~~

Trong ví dụ, **trace_ref** phải là identifier được tạo/kiểm chứng phù hợp (không lấy raw token từ client), còn **route_template** không là full URL. Các giá trị nên thuộc schema hữu hạn hoặc được kiểm soát về độ dài, ký tự và nguồn.

### 8.2. Những thuộc tính mỗi event schema nên có

- **event_name** và **schema_version** ổn định;
- **purpose_ref** và owner;
- **allowed fields**, type, maximum length và source of truth;
- **classification/category** theo field;
- **transform** hoặc **NEVER_LOG** cho giá trị nhạy cảm;
- **destination/sink** được phép (app log, security audit, metric, tracing);
- **retention/hold rule** phù hợp;
- **cardinality constraints** cho metric/tracing;
- **validation failure behavior**: drop rejected field, emit safe diagnostic counter;
- **sample policy** nếu cần;
- **review triggers** khi thêm field.

### 8.3. Cấm dynamic field bags trừ khi đã kiểm soát

Một logger nhận map tùy ý như **extras=requestParams** khiến mọi trường mới tự đi vào pipeline. Tốt hơn là **build event từ schema allowlist**, không tạo event bằng serializer của domain DTO. Nếu cần extension fields, phải có **registry/type validation** và review riêng.

## 9. Kiến trúc minimization tại nguồn và kiểm soát các bản sao

~~~mermaid
flowchart TD
    REQUEST[HTTP/event/job with raw business input] --> APP[Application processing]
    POLICY[Verified field classification + event schema + purpose] --> BUILDER[Safe event builder]
    APP --> BUILDER
    BUILDER --> VALIDATE[Type/value/length validation and allowlist]
    VALIDATE -->|DROP unknown or prohibited fields| DROP[No raw serialization]
    VALIDATE -->|SAFE event| SDK[Logging/tracing SDK buffer]
    SDK --> AGENT[Sidecar/agent/stdout]
    AGENT --> COLLECTOR[Collector: secondary redaction and routing]
    COLLECTOR --> SINK[(Approved log/SIEM/APM sink)]
    SINK --> ACCESS[RBAC, tenant scope, retention and audit]
    COLLECTOR --> DLQ[(Bounded sanitized DLQ if needed)]
    SINK --> COPY[Archive, dashboard, export, backup]
    COPY --> LIFE[Copy inventory and deletion/retention governance]
    DROP --> METRIC[Safe counter: rejected_fields_total]
~~~

### 9.1. Primary PEP phải trước SDK buffer

Để giảm raw exposure thực sự, **field projection/sanitization xảy ra trước khi event được serialized/passed cho SDK**. Collector vẫn có thể áp secondary controls, nhưng nếu application gửi body thô, nó đã tạo nguy cơ ở **in-memory queue, local file và network path**.

### 9.2. Every sink is a data store

Log store, search index, alert channel, ticket, long-term object archive, vendor APM, metrics backend và backup đều là **bản sao cần phân loại, purpose, IAM, retention, deletion**. Việc APM giữ log “7 ngày” không nói gì về export vào object archive hoặc incident attachment.

### 9.3. Schema policy phải được áp cho mọi runtime path

HTTP success và HTTP error, batch job, scheduler, retry, dead-letter, startup, shutdown, feature flag, dependency outage đều có thể log. Một filter duy nhất ở endpoint bình thường **không đủ** nếu exception handler vẫn in raw user input.

## 10. HTTP request/response logging: route template thay full URL

HTTP request có nhiều trường trông vô hại nhưng thực tế chứa dữ liệu nhạy cảm.

| Thành phần | Rủi ro | Ghi an toàn khi có purpose |
| --- | --- | --- |
| Method | Thường ít nhạy | GET/POST/... |
| Route template | Cần quan sát lỗi endpoint | /customers/{customer_ref} |
| Full path | Có ID/PII khi thiết kế path xấu | Không ghi nguyên; normalize |
| Query string | access_token, email, search input, location | OMIT_BY_DEFAULT |
| Headers | Authorization, Cookie, X-API-Key, forwarded tokens | Denylist tuyệt đối cho secrets; allowlist safe headers |
| Request body | Hồ sơ, ảnh, token, payment data | OMIT; payload byte count/content type coarse nếu cần |
| Response body | PII đã xử lý và dữ liệu khách | OMIT |
| Status | Hữu ích | HTTP status hoặc status class |
| Latency | Hữu ích | Duration/histogram bucket |
| Client IP | Có thể là PII và mạng nội bộ | Purpose review, truncated/aggregated khi phù hợp |
| User-Agent | Có thể fingerprint hoặc user-controlled | Client family/version band thay raw |
| Correlation ID | Có thể do attacker tự đặt | Validate/replace với server-generated safe ID |
| Referrer | Có thể chứa URL chứa PII/token | OMIT hoặc normalized origin khi thực sự cần |

### 10.1. Không dùng full URL làm metric label

Một URL như /users/john@example.test/orders?token=... vừa lộ thông tin, vừa tạo **cardinality cao**. Dùng **http.route template** được framework/router tin cậy và check URL có thể chứa parameter nhạy cảm hay không. Khi route unresolved, dùng **OTHER/UNKNOWN_ROUTE** thay full path.

### 10.2. Headers cần allowlist hơn là chỉ blacklist

Có nhiều custom headers có thể chứa secret do app/vendor tạo. Chỉ blacklist Authorization, Cookie mà cho log mọi header khác sẽ bỏ sót. Dùng **header allowlist** chặt cho use case; hạn cả headers của proxies như **X-Forwarded-For** khi không có purpose.

### 10.3. Content-Length không tự an toàn trong mọi ngữ cảnh

Byte count thường hữu ích chẩn đoán và ít nhạy hơn body, nhưng với một endpoint/timestamp rất đặc thù nó có thể hỗ trợ suy luận. Đánh giá ở **mức kết hợp metadata**, không chỉ field riêng lẻ.

## 11. Exceptions và stack traces: nguồn lộ dữ liệu khó nhận biết

Một exception có thể in **raw HTTP body, SQL query với parameters, object.toString(), validation reject value, external API response, file path hoặc secret**.

| Ví dụ lỗi | Field không nên xuất | Thay bằng |
| --- | --- | --- |
| Validation failed on email | Rejected email value | field_name=contact_email, reason=FORMAT |
| Database constraint violation | SQL bind values/full INSERT statement | constraint_code và sanitized query fingerprint |
| Remote service 400 | Full response body chứa PII | upstream_status, safe service code |
| Authentication failure | Password/OTP/access token | actor ref nếu có, outcome/reason code |
| Deserialization exception | Entire malformed JSON payload | schema version, parser error class, safe size |
| File upload scanner error | Full filename/path/user OCR text | safe file ref, error category |
| AI tool exception | Prompt/document/tool output | tool name enum, safe error code |
| Internal assert | Domain object string | object class and safe ref |

### 11.1. Exception.message không luôn an toàn

Một số frameworks tạo message chứa giá trị thực. Log **exception class, safe error code, sanitized stack** khi cần; đừng tự động in **throwable.getMessage()** nếu không biết nội dung. Stacktrace cũng có thể kèm filenames, DB URIs, inline snippets hoặc environment details, nên đánh giá theo framework/runtime.

### 11.2. Không tắt stack traces bằng mọi giá

Stack traces hữu ích điều tra lỗi; có thể giữ **structured frames/call sites** trong sink kỹ thuật với quyền và retention phù hợp, nhưng **không thêm raw business values/parameters**. Nếu cần full diagnostic artifact đặc biệt, mở qua **controlled time-bound incident workflow**, không bật debug body logging chung.

### 11.3. Cẩn thận với log injection

User-controlled input có thể chứa newline, control chars, JSON escape sequences hoặc terminal escapes. Dùng **structured logger + encoding + bounded value domain**, không nối raw input vào message templates. Event name và field keys phải tĩnh/được duyệt.

## 12. Database/ORM/SQL logs và query observability

Một query có thể chứa **PII trong SQL bind parameters**, đặc biệt INSERT/UPDATE hoặc WHERE email = value. DB server và ORM có nhiều lớp logging độc lập.

### 12.1. Ghi query fingerprint thay raw query

Có thể dùng **query template/fingerprint** đã bỏ values để xác định statement chậm, cùng **duration, row count bucket, operation type, schema safe ref và error class**. Đừng ghi raw bind values hoặc query được interpolate chứa customer data. Cũng đừng dùng **SQL comment chứa user/tenant email**.

### 12.2. Bẫy ở framework config

Một cấu hình debug SQL có thể tự log **parameters**, dù application logger đã minimization. Cần review **driver, ORM, connection pool, database slow-query log, tracing instrumentation và APM capture settings**, nhất là production.

### 12.3. Query plan/row counts có thể cần giới hạn

Query plan thường hữu ích nhưng có thể chứa **literals, table names nhạy cảm, selectivity** hoặc các chi tiết nội bộ. Giữ theo purpose kỹ thuật, hạn quyền, tránh attach raw plan với dữ liệu khách vào ticket rộng.

## 13. GraphQL, gRPC và API payload có cấu trúc lồng nhau

**GraphQL variables, resolver arguments, gRPC metadata, protobuf unknown fields** dễ bị serialize dưới dạng “context” hoặc “request object”.

| Giao thức | Nơi dễ lộ | Quy tắc |
| --- | --- | --- |
| REST JSON | Body, query, error handler | Schema allowlist, not raw body |
| GraphQL | Variables/arguments, operation query text | Operation name được kiểm soát; không log raw variables |
| gRPC | Metadata/trailers, message debug string | Allowlist method/status; không debug-print protobuf |
| WebSocket | Frame payload, handshake headers | Event type/byte count nếu đủ, không raw messages |
| Kafka | Payload, key, headers, retries/DLQ | Safe event IDs, consumer action và outcome |
| File streaming | Filename, multipart part, OCR | Safe file ref, byte-size bucket, scan result code |
| Batch ETL | Row samples, transformation errors | Record count, schema field names, reject codes |
| Scheduled jobs | Job args, environment secrets | Safe job ref, phase/status, no raw CLI/env values |

### 13.1. GraphQL query text chưa chắc an toàn

Một GraphQL document có thể chứa **inline literal** với PII, không chỉ variables. Thay bằng **registered/persisted operation name hoặc query fingerprint an toàn**, đồng thời kiểm soát quyền ở resolver.

### 13.2. Protobuf toString là lối tắt nguy hiểm

Nếu protobuf message chứa nhiều nested fields, in toàn message để debug có thể tạo raw PII vào log. Thay bằng **selected fields schema-approved**; không mặc định field unknown an toàn.

## 14. Authentication, authorization và security logs

Security audit cần bằng chứng khi **truy cập bị từ chối, cấp quyền, step-up, policy đổi, credential bị revoke, tải tài liệu nhạy cảm hoặc bulk export**. Mục tiêu là **kiểm soát truy cập và phát hiện hành vi** mà không lưu secret.

| Sự kiện | Có thể ghi | Không ghi |
| --- | --- | --- |
| Login success/failure | Safe actor ref khi biết, outcome, coarse client class, time | Password, OTP, session cookie |
| Policy denied | Actor/resource safe refs, action, reason/policy version | Raw denied document |
| Role changed | Actor, target safe ref, role code, approver | Full profile của user |
| MFA step-up | Method class, result, assurance level | OTP/code/credential material |
| Secret rotated | Key/secret safe ref, status, actor ref | Raw secret/token |
| Restricted view | Record safe ref, purpose, decision | Full image/text |
| Export request | Job safe ref, scope count/field categories, recipient ref | Export CSV hoặc signed download URL |
| Deletion request | Asset safe ref, action/status, policy version | Raw record đã yêu cầu xóa |
| Break-glass access | Scope, ticket ref, approver, expiry, outcome | Contents của hồ sơ |
| Anomaly alert | Aggregated behavior, confidence, safe refs | Raw list mọi customer IDs nếu không cần |

### 14.1. Privacy-preserving identifiers

Một actor safe ref hoặc source IP có thể vẫn cần để phát hiện abuse, nhưng phải có **purpose, scope, retention và mapping access**. Với anonymous login failures, có thể dùng **coarse IP/network class, rate bucket hoặc time-window-bound pseudonym** tùy threat model; không tự hứa khả năng phòng brute force nếu bỏ hết dữ liệu phân biệt.

### 14.2. Bằng chứng tối thiểu và integrity

Security logs cần **time consistency, append/integrity controls, origin authentication và hạn chỉnh sửa** tương xứng. Nhưng **immutability** cũng làm khó disposition; thiết kế schemas không PII dư ngay từ đầu giúp vừa giữ evidence hợp lệ vừa giảm xung đột retention.

### 14.3. Denial event vẫn có thể gây enumeration

Nếu audit/log API trả về asset IDs/reason codes cho caller ngoài quyền, attacker có thể suy dữ liệu của người khác. Internal reason có thể giàu chi tiết hơn public response, nhưng phải nằm trong **restricted audit sink**, không đưa raw body hoặc field values.

## 15. Distributed tracing, OpenTelemetry attributes và baggage

Distributed tracing giúp theo dõi request qua các service, nhưng **span attributes, span events, resource attributes, links, status description và baggage** cũng là các trường có thể được xuất sang APM. Không tự cho rằng “trace chỉ là metadata”.

### 15.1. Các nhóm rủi ro

| Thành phần | Ví dụ rủi ro | Lựa chọn tốt hơn |
| --- | --- | --- |
| Trace ID | ID do client kiểm soát hoặc bị reuse quá lâu | Định dạng/nguồn tin cậy, TTL, không nhúng PII |
| Span name | Raw URL/path với email/ID | Tên operation/route template |
| Span attributes | http URL đầy query; db params | Normalized route, operation code, duration |
| Span event | Exception message chứa raw payload | Safe error code/class |
| Resource attributes | Env vars, hostnames nhạy, secrets | Static app metadata được duyệt |
| Baggage | Email/user ID lan qua nhiều services | Không đưa PII/secret vào baggage |
| Links | Relation tới trace nhiều tenant | Scope và access phù hợp |
| Sampling decision | Chỉ log raw khi trace sampled | Sampling không biến raw data an toàn |
| Exporter | SaaS APM ở region chưa duyệt | Approved processor/sink + policy |

### 15.2. Baggage đặc biệt nguy hiểm

Một số công cụ truyền baggage qua **HTTP headers** tới services downstream. Nếu đưa user_email hoặc raw_customer_id vào baggage, chúng có thể đi qua nhiều môi trường/đối tác, access logs, proxies và traces. Hãy dùng **minimal opaque correlation** khi thật sự cần, kiểm giới hạn chiều dài, cardinality, propagation và recipient. Không coi trace context tự động là được phép mang mọi loại dữ liệu cá nhân.

### 15.3. Route templates và semantic conventions

Telemetry SDK có thể tự thu **URL, query string, user-agent, DB statements hoặc request/response headers** tùy instrumentation/version/config. Các tên thuộc tính và semantics có thể thay đổi theo phiên bản. Cần **đọc cấu hình thực, kiểm events ở collector, thử trên phiên bản đang dùng** và chỉ bật các attribute được duyệt; không tuyên bố một version nhất định đã luôn sanitize.

### 15.4. Sampling giúp giảm volume, không sửa nhãn

Một trace chứa access token vẫn nguy hiểm dù chỉ sample 1%. **Minimize trước, sample sau**. Tail sampling cũng có thể yêu cầu **buffer toàn bộ spans trước khi quyết định**, nên cần kiểm cả memory, disk spool và trace processor retention.

## 16. Metrics: cardinality control cũng là data minimization

Metric labels/tags được dùng để chia nhóm counters, gauges và histograms. Một label tùy ý theo **email, request ID, full URL, document ID hoặc exception message** vừa có thể lộ thông tin vừa tạo số lượng time series quá lớn.

### 16.1. So sánh nhãn tốt và nhãn rủi ro

| Nhãn | Rủi ro | Khuyến nghị |
| --- | --- | --- |
| service=shipment-api | Cardinality thấp, do hệ thống định nghĩa | ALLOW |
| environment=production | Hữu hạn | ALLOW |
| status_class=4xx | Hữu hạn | ALLOW |
| route=/orders/{id} | Hữu hạn khi template đáng tin | ALLOW |
| error_code=VALIDATION | Enum được duyệt | ALLOW |
| tenant_id=every customer | Cardinality có thể cao, linkable | REVIEW; aggregate/split access |
| user_email | PII và cardinality cao | NEVER_AS_METRIC_LABEL |
| request_id | Mỗi request một giá trị | NEVER_AS_METRIC_LABEL |
| full_path | Có ID, PII và user-controlled text | NEVER_AS_METRIC_LABEL |
| search_query | Có thể chứa secret/PII | NEVER_AS_METRIC_LABEL |
| exception.message | Bất kỳ free text | NEVER_AS_METRIC_LABEL |
| model_prompt | Raw content và cực cao | NEVER_AS_METRIC_LABEL |

### 16.2. Đặt cardinality budget theo schema

Ví dụ một metric có **service (5 giá trị), route (30), status_class (5), client_class (4)** sẽ có tối đa khoảng **5 × 30 × 5 × 4 = 3.000** tổ hợp labels nếu toàn bộ tổ hợp xuất hiện, chưa tính các thuộc tính khác. Khi thêm label customer_id với 100.000 giá trị, số tổ hợp tiềm năng tăng mạnh và có thể gây tốn bộ nhớ, CPU, lưu trữ. Các con số này là **mô phỏng**, không phải SLO mặc định.

### 16.3. Metrics có thể lộ dữ liệu qua nhóm nhỏ

Một chart đếm 1 request ở nhóm rất nhỏ hoặc theo thời điểm chính xác có thể tiết lộ hành vi của cá nhân. Vì vậy **aggregation granularity, time buckets, access to dashboards, retention và export** cũng cần đánh giá. Không kết luận metric vô hại chỉ vì không chứa raw email.

### 16.4. Không dùng dynamic metric names

Tên metric nên cố định với labels controlled, không sinh tên từ user input. Một logger hay metric system tự tạo key theo route raw sẽ gây rủi ro vừa ở confidentiality vừa ở availability.

## 17. AI/LLM observability và các trường nhạy cảm mới

Với AI-assisted workflows, logs có thể chứa **system/developer/user prompts, tool input/output, retrieved RAG chunks, embeddings metadata, generated answers, file images, audio transcript, model provider payload và safety annotations**. Đây thường là dữ liệu khó phân loại chỉ bằng tên trường.

| Event | Mặc định nên giữ | Chỉ ghi nội dung khi nào? |
| --- | --- | --- |
| Model call started | Model family safe ref, request safe ref, time | Không raw prompt theo mặc định |
| Model call completed | Status, latency, token counts, cost band | Không raw response theo mặc định |
| Tool invoked | Tool name enum, safe target class, decision | Không full tool arguments có PII |
| RAG retrieved | Source safe refs/count/category, policy version | Raw chunks chỉ trong workflow debug có quyền riêng |
| Guardrail decision | Reason code/class và outcome | Không copy user content vào alert |
| Structured output parse failed | Schema version, error class, field path safe | Không log raw model output |
| AI audio/image path | Media category, safe object ref và result | Không transcript/media bytes trong log |
| Provider error | HTTP status, code và retry class | Không full body nếu body có prompt |
| Conversation memory | Minimal session metadata nếu cần | Retention và quyền riêng nếu lưu content |

### 17.1. Tool gateway phải ngăn dữ liệu trước model

Không đưa record soft-deleted, outside-tenant hoặc vượt purpose vào tool context rồi yêu cầu model **“đừng nói ra”**. Authorization và minimization phải thực thi **trước retrieval và trước prompt assembly**; telemetry chỉ ghi **safe decision evidence**, không raw retrieved records.

### 17.2. Model output cũng có thể chứa PII

Không mặc định output tự generated là PUBLIC. Một answer có thể lặp nguyên email, địa chỉ, thông tin doanh nghiệp nội bộ hoặc secret. Content logging theo provider SDK cần mặc định **off hoặc content capture disabled** theo policy, với **case-by-case exception** nếu thực sự cần.

### 17.3. “Debug AI cần prompt thật” là một exception, không default

Khi phải phân tích lỗi chất lượng có case cụ thể, dùng **sanitized synthetic reproduction** trước. Nếu cần raw evidence, phải có **scope, authority, secure enclave, retention, reviewer access, supplier agreement, deletion và audit** riêng. Không bật raw prompt/response logging toàn bộ để chẩn đoán một case.

## 18. Frontend telemetry, crash reports và session replay

**Browser/mobile SDK** có thể tự thu URL, DOM text, form fields, local storage, screenshots, breadcrumbs, exception messages và UI events. Đây là đường tạo log **trước cả backend**, nên backend redaction không sửa được.

### 18.1. Frontend event schema

Một event UI như **CHECKOUT_FAILED** có thể cần **step name, error category, device class, build version, duration**, không cần **số thẻ, địa chỉ giao hàng hoặc nội dung form**. Client-side event builder cũng phải dùng allowlist, nhưng **backend/collector phải coi client telemetry là dữ liệu không đáng tin** và validate lại.

### 18.2. Session replay cần threat model riêng

Một công cụ session replay có thể thu **pixel, DOM nodes, input values, navigation và network breadcrumbs**. Masking thường phụ thuộc SDK/framework/selector; một selector mới hoặc shadow DOM có thể làm lộ thông tin. Với màn hình RESTRICTED, cân nhắc **disable replay** hoặc safe synthetic journeys; không khẳng định cấu hình mask chung bao phủ mọi loại nội dung.

### 18.3. Crash dumps và mobile diagnostics

Một crash dump có thể chứa **process memory, environment variables, request fragments, token, stack object hoặc đường dẫn local**. Không tự upload debug dumps chứa production PII vào third-party; cần approval, storage/key/domain, access, TTL và evidence riêng. Hạn phân phối raw logs qua support chat.

### 18.4. Người dùng không kiểm soát mọi telemetry trong SDK

Chính sách phải được đánh giá trên **SDK versions, default capture, custom plugins, auto-instrumentation, network interceptors và vendor settings**. Chỉ tắt một flag screenshot/session replay không đảm bảo tất cả event payload đã tối thiểu.

## 19. Containers, stdout, sidecars, collectors và queues

Ngay cả khi log event đã tối thiểu, pipeline còn **buffer, spool, forward, retry, enrich, index, aggregate và archive**. Mỗi bước phải giữ nguyên classification/field policy và không thêm raw source.

~~~mermaid
flowchart LR
    APP[Safe event builder in app] --> STD[Stdout/local file]
    STD --> AGENT[Host/sidecar collector]
    AGENT --> QUEUE[Buffer/queue/DLQ]
    QUEUE --> PROC[Validation/routing/redaction]
    PROC --> LOG[(Operations log store)]
    PROC --> AUDIT[(Restricted audit/SIEM)]
    PROC --> TRACE[(Traces/metrics)]
    LOG --> ARCH[Archive/backup/export]
    AUDIT --> ARCH
    TRACE --> ARCH
    PROC --> ALERT[Alert/dashboard/ticket]
    ARCH --> LIFE[Retention/hold/deletion]
    ALERT --> LIFE
~~~

### 19.1. Nếu agent có quyền đọc stdout, coi stdout là data surface

Một logger gửi raw data ra stdout rồi hy vọng collector redact sẽ để **container runtime, host journal, log rotation files và sidecar** thấy raw values. Primary minimization phải diễn ra **trước khi ghi stdout**.

### 19.2. Retry và dead-letter storage

Một batch lỗi có thể được copy nguyên vào **DLQ hoặc spool disk**. Nếu downstream redaction xảy ra sau queue, DLQ chứa raw payload. Dùng **sanitized event envelopes** vào queue, bounded TTL, encryption/IAM phù hợp, và test lỗi network/collector để bảo đảm không tạo side-channel.

### 19.3. Enrichment có thể tăng mức nhạy cảm

Collector có thể bổ sung **host IP, cloud resource ID, user/tenant labels, geo data, full SQL fields hoặc identity mappings**. Dù application không gửi PII, enrichment có thể biến event thành linkable personal data. Mỗi enrichment rule cần **purpose và allowlist**, không tự coi system-generated metadata là an toàn.

### 19.4. Nhiều sinks có quyền khác nhau

Một security audit event có actor_safe_ref cần nằm trong **restricted sink**, không tự copy vào general operations logs hoặc public dashboard. Policy nên phân biệt **log class, approved destination, field scope, retention và readers**, cùng các bước drop/transform khi routing.

## 20. Sampling, throttling và retention: ba bài toán khác nhau

- **Field minimization:** sự kiện ghi **thông tin gì**.
- **Sampling/rate limits:** ghi **bao nhiêu sự kiện**.
- **Retention:** dữ liệu đã ghi được giữ **bao lâu**.
- **Access/recipient control:** **ai có thể xem và sao chép**.
- **Integrity:** bằng chứng có thể bị sửa/giả đến mức nào.

### 20.1. Sampling không làm dữ liệu cũ “sạch”

Nếu mỗi event sampled vẫn chứa access token, nguy cơ vẫn tồn tại. Sampling hữu ích giảm volume và cost sau khi schemas đã bảo vệ nội dung. Với security audit bắt buộc, không tự sample làm mất bằng chứng cần thiết.

### 20.2. Rate limiting và attack detection

Một endpoint bị brute force có thể tạo hàng triệu logs; nên dùng **aggregation/counters và rate controls** với event schema an toàn. Tuy vậy không làm mất trường cần cho detection của abuse thật; phương án có thể là **security-specific bounded pseudonymous tracking** thay raw payload.

### 20.3. TTL không phải xóa mọi bản sao

Khi log index hết hạn, có thể còn **archive, backup, alert email, downloaded CSV, incident ticket, SIEM replica hoặc third-party retention**. Lifecycle policy cần đối chiếu **source → sinks → copies → recipients** và giải quyết xóa trong phạm vi khả năng/điều kiện pháp lý.

## 21. Retention, deletion, legal hold và logging dữ liệu dẫn xuất

### 21.1. Retention theo mục đích của event

Security audit, application debug, performance metric và incident evidence có **mục đích khác nhau**; không suy một thời hạn chung từ PUBLIC/CONFIDENTIAL hoặc số ngày của CustomerService. Chỉ đặt thời hạn sau khi đánh giá **business necessity, contract/regulation when applicable, security operations, data subject rights và storage characteristics**.

| Event class | Retention driver | Điều phải tránh |
| --- | --- | --- |
| Operational debug | Triage/availability cần thiết | Bật vô hạn và chứa raw payload |
| Security audit | Detection/investigation + obligations | Full original request body không mục đích |
| Business audit | Record accountability và review | Before/after full PII nếu metadata đủ |
| Metrics | Trend/SLO, aggregation | Person-level labels và indefinite retention |
| Traces | Distributed diagnosis | Trace baggage raw user info |
| AI telemetry | Reliability/cost/safety purpose | Persist raw prompts/outputs mặc định |
| Incident evidence | Case-specific forensic need | Copy evidence vào all-staff tickets |
| Collector DLQ | Retry/recovery | Retain raw batches không hạn |
| Backup log archive | Recovery/records requirements | Dùng backup để tiếp tục xử lý quá mục đích |

### 21.2. Dữ liệu đã xóa ở nguồn vẫn có thể tồn tại trong log

Nếu một user yêu cầu xóa hồ sơ, log đã chứa raw email/địa chỉ là **bản sao phải được xem xét**. Audit metadata tối thiểu có thể vẫn có retention hợp lệ riêng; không tự hứa xóa mọi log ngay hoặc giữ tất cả vô hạn. Phải phân biệt **raw payload cần xử lý** với **safe evidence có purpose riêng**.

### 21.3. Legal hold không cấp permission xem dữ liệu mới

Một log entry trong scope hold có thể phải giữ, nhưng không tự được đưa vào marketing, training hoặc debug public. Hold có **asset/time/category scope, approver, review và release**; không dùng từ “audit/legal” như giấy phép giữ toàn bộ logs vô hạn.

### 21.4. Restore phải áp current policy

Một backup của observability store có thể chứa các events đã đến hạn xóa hoặc bị hạn quyền từ sau snapshot. Khi restore, cần **reconcile retention/erasure, current IAM, data category restrictions và deletion ledger** trước khi phục vụ. Không dùng snapshot cũ để tái phát raw PII sang dashboard.

## 22. Bảo mật log pipeline: IAM, encryption và integrity

Minimize fields là kiểm soát nền tảng, nhưng một log chứa **safe refs, IP, workflow outcomes và security decisions** vẫn có thể nhạy cảm.

### 22.1. IAM theo mục đích

| Vai trò | Truy cập phù hợp | Không nên tự có |
| --- | --- | --- |
| Developer | Aggregated operational logs và safe traces | Security audit raw linkage cho mọi tenant |
| SRE on call | Error classes, latency, safe correlation | Full PII/secret hoặc export không giới hạn |
| Security analyst | Security-specific scope và investigation tools | Unrestricted business records |
| Business auditor | Approved audit events theo case | Entire application debug corpus |
| Data owner | Metadata, policy and evidence for data class | Every user's raw telemetry |
| DLP policy admin | Schemas/config and detection stats | Raw content mặc định |
| Vendor support | Time-bound sanitized bundle | Bulk production log exports |
| Backup/DR operator | Protected recovery snapshots | Business-specific data access without authority |

### 22.2. Encryption không thay field allowlist

Log store có encryption at rest nhưng những người có quyền query, copy index, export hoặc restore vẫn có thể đọc nội dung. Đừng giữ secrets chỉ vì KMS được bật. KMS/DEK/KEK grants và key versions phải theo **actual log store/archive**, kể cả backup copies.

### 22.3. Integrity và tamper evidence

Security logs có thể cần **time synchronization, reliable source identity, append-only/immutable controls, authenticated transport và tamper-evidence**. Dù vậy, immutability không biến raw PII thành hợp lý; **minimize event schema trước khi khóa retention** để tránh tồn lưu nội dung không cần.

### 22.4. Mã hóa ở đường truyền

TLS/mTLS giúp bảo vệ transport phù hợp, nhưng **không sửa event payload**. Collector/SDK errors có thể log connection strings/headers có secret; cần kiểm cả error path khi TLS/certificate hoặc exporter bị lỗi.

## 23. Correlation, actor identifiers và quyền truy vết

Khả năng nối logs/traces theo request có giá trị vận hành, nhưng không nhất thiết cần **raw user identity** ở mọi event.

### 23.1. Các cấp correlation

- **Request-level:** trace/request ID ngẫu nhiên, TTL ngắn, không chứa user PII.
- **Operation-level:** safe job/transaction ref cho nghiệp vụ, không chứa email hay số điện thoại.
- **Actor-level:** opaque actor ref chỉ trong **audit/security sink** có purpose.
- **Case-level:** incident/ticket ref được cấp quyền; mapping sang record nằm ở nguồn có quyền.
- **Aggregated behavior:** counters/coarse features đủ để phát hiện load/abuse.
- **Cross-provider:** mỗi bên nhận chỉ có scope/ID cần thiết; không tự đính identity vào headers tới mọi vendor.

### 23.2. Tránh dùng email làm correlation key

Email tiện tra cứu nhưng là PII và có thể xuất hiện trong hàng nghìn event, làm tăng linkability và retention. Dùng **opaque reference** theo domain có thể giảm lộ raw; mapping cần IAM và thời hạn, và identifier vẫn có thể là dữ liệu cá nhân giả danh.

### 23.3. HMAC key và rotation policy

Nếu cần correlation có ổn định trong khoảng xác định mà không lưu mapping theo event, có thể xem **HMAC với secret per-domain/per-epoch**. Cần quy định key custody, epoch TTL, access controls, collision/format handling, và giải thích rằng **kết quả không phải anonymous**. Không dùng HMAC output như metric label có cardinality vô hạn.

### 23.4. Incident-specific re-identification

Một security analyst có thể cần truy ngược safe ref tới user để điều tra vụ việc, nhưng đó là **workflow riêng có authority, approval và audit**, không lý do đưa raw user email vào tất cả logs.

## 24. Log schema registry và event contracts

Nên quản lý log schemas như **contracts có version**, gồm fields mandatory/optional, purpose, sensitivity và allowed sinks.

| Thuộc tính contract | Ví dụ |
| --- | --- |
| event_name | SHIPMENT_STATUS_UPDATE_FAILED |
| schema_version | 3 |
| owner | shipment-platform |
| purpose | operational-diagnostics |
| allowed_sinks | app-log + trace |
| mandatory_fields | event_code, time, service, safe trace ref |
| optional_fields | latency_ms, error_code |
| prohibited_fields | raw_contact, request_body, authorization |
| max_string_length | Bounded per field |
| allowed_values | Controlled enum/list |
| classification | INTERNAL with conditional safe refs |
| retention_rule_ref | approved-operational-diagnostics |
| metric_projection | low-cardinality status/route counters |
| review_trigger | adding error_context or dependency payload |

### 24.1. Chặn schema drift

Nếu developer thêm field customer_profile hoặc exception_context vào logger, CI/code review nên phát hiện **unknown field**. Runtime phải **drop hoặc reject** theo policy, báo counter an toàn. Không tự serialize unknown keys “cho tiện debug”.

### 24.2. Event schema không giống business DTO

Business DTO có thể chứa rất nhiều trường phục vụ logic. Log event chỉ là **projection được duyệt**, không dùng reflection chuyển mọi property có @Data thành JSON. Kể cả field getter có redaction, nested objects có thể lộ.

### 24.3. Schema evolution phải tương thích với sinks

Khi thêm trường, review **older consumers, dashboards, alert templates, metrics exporters, archives và raw event reprocessing**. Một field mới được phép ở restricted audit chưa chắc được phép ở general operations sink.

## 25. Policy YAML: Minimize log fields

Mẫu sau là **policy-as-code mang tính minh họa** cho registry nội bộ, không là cấu hình có thể nạp trực tiếp vào một logger, OpenTelemetry Collector hoặc SIEM cụ thể. Cần có **adapter, tests và owner approvals** khi triển khai.

~~~yaml
policy_id: classification-aware-log-field-minimization-v3
policy_version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Logging và telemetry
topic: Minimize log fields

sources_of_truth:
  classification: verified-field-and-data-category-registry
  event_schemas: approved-structured-event-schema-registry
  purpose: approved-processing-purpose-registry
  recipients: approved-telemetry-sink-and-vendor-registry
  retention: reviewed-event-class-retention-registry
  legal_hold: authorized-scoped-evidence-holds

defaults:
  unknown_event_type: REJECT_OR_SAFE_COUNTER
  unknown_field: DROP_AND_COUNT
  unverified_classification: RESTRICT_AND_REVIEW
  raw_request_body: NEVER_LOG
  raw_response_body: NEVER_LOG
  raw_authorization_cookie_secret: NEVER_LOG
  arbitrary_exception_message: DROP
  metric_labels_from_user_input: DENY
  full_url_query_string: OMIT
  telemetry_fallback_on_failure: NO_RAW_PAYLOAD

field_categories:
  - id: app.operation_metadata
    allowed_transform: ENUM_OR_BOUNDED_VALUE
    default_sinks:
      - operational_logs
      - traces
  - id: identity.safe_ref
    allowed_transform: OPAQUE_REFERENCE
    default_sinks:
      - restricted_security_audit
    require_purpose_and_access: true
  - id: personal_contact
    raw_value: NEVER_LOG
    alternate:
      - approved_safe_ref
      - generic_field_validation_code
  - id: identity_document
    raw_value: NEVER_LOG
    alternate:
      - approved_asset_ref
      - restricted_category_code
  - id: authentication_secret
    raw_value: NEVER_LOG
    alternate:
      - secret_operation_code
  - id: ai.prompt_or_output
    raw_value: OFF_BY_DEFAULT
    controlled_evidence_workflow_required: true
  - id: unknown_user_content
    raw_value: DROP_AND_REVIEW

events:
  - name: HTTP_REQUEST_COMPLETED
    purpose: operational_diagnostics
    allowed_sinks:
      - operational_logs
      - traces
    allowed_fields:
      service: {type: enum, max_length: 64}
      route_template: {type: controlled_route, max_length: 180}
      method: {type: enum, max_length: 12}
      http_status: {type: integer}
      latency_ms: {type: nonnegative_integer}
      trace_ref: {type: opaque_ref, max_length: 96}
      error_code: {type: approved_enum, max_length: 64}
    prohibited:
      - http_full_url
      - query_string
      - request_body
      - response_body
      - authorization
      - cookie

  - name: ACCESS_POLICY_DENIED
    purpose: security_audit
    allowed_sinks:
      - restricted_security_audit
    allowed_fields:
      actor_safe_ref: {type: opaque_ref, max_length: 96}
      asset_safe_ref: {type: opaque_ref, max_length: 96}
      tenant_safe_ref: {type: opaque_ref, max_length: 96}
      action: {type: approved_enum, max_length: 48}
      decision: {type: approved_enum, max_length: 24}
      reason_code: {type: approved_enum, max_length: 64}
      policy_version: {type: approved_ref, max_length: 48}
      event_time: {type: timestamp}
    prohibited:
      - raw_document
      - email
      - phone
      - session_token
      - rejected_input_value

  - name: AI_MODEL_CALL_COMPLETED
    purpose: model_reliability_monitoring
    allowed_sinks:
      - operational_logs
    allowed_fields:
      model_family_safe_ref: {type: approved_ref, max_length: 64}
      status: {type: approved_enum, max_length: 32}
      latency_ms: {type: nonnegative_integer}
      input_token_count: {type: nonnegative_integer}
      output_token_count: {type: nonnegative_integer}
      tool_category: {type: approved_enum, max_length: 64}
    prohibited:
      - prompt
      - system_message
      - model_output
      - retrieved_chunks
      - full_tool_args

telemetry_controls:
  before_sdk_serialization_allowlist: true
  validate_types_and_value_domains: true
  bound_string_lengths_and_map_depth: true
  unknown_fields_drop_not_forward: true
  collector_secondary_redaction: true
  metrics_low_cardinality_labels_only: true
  tracing_baggage_pii_and_secrets: DENY
  application_body_logging: OFF
  raw_production_ai_content_capture: OFF
  session_replay_sensitive_views: OFF
  debug_override:
    require_authorized_case_and_expiry: true
    raw_secret_override: NEVER_ALLOWED
    isolated_destination_and_cleanup: true

sinks:
  operational_logs:
    reader_policy_ref: approved-sre-operational-read
    retention_rule_ref: operational-log-retention
    allow_cross_region_copy: only_if_approved
  restricted_security_audit:
    reader_policy_ref: approved-security-investigation-read
    retention_rule_ref: security-audit-record-retention
    integrity_policy_ref: verified-audit-integrity
  traces:
    reader_policy_ref: approved-tracing-read
    retention_rule_ref: tracing-retention
  metrics:
    reader_policy_ref: approved-metric-read
    retention_rule_ref: aggregated-metrics-retention

copies:
  inventory:
    - stdout_or_local_agent
    - collector_and_queue
    - dlq_or_retry_buffer
    - siem_and_apm
    - alert_and_ticket
    - export_archive_and_backup
    - third_party_processor
  require_lineage_and_expiry: true
  restored_log_store_reapplies_current_acl_and_deletion_ledger: true

audit_evidence:
  allowed:
    - event_schema_version
    - sink_and_policy_safe_refs
    - rejected_field_counter
    - sampled_negative_test_result
    - retention_and_copy_verification
  prohibited:
    - actual_raw_pii_matches
    - plaintext_token_or_secret
    - full_failed_payload

review_triggers:
  - new_log_field_or_event
  - new_framework_or_auto_instrumentation
  - new_ai_tool_or_frontend_sdk
  - new_sink_vendor_region_or_reader
  - changed_sensitive_data_schema
  - retention_hold_or_erasure_change
  - leaked_secret_or_observability_incident
~~~

### 25.1. Điều gì phải thực thi ngoài file YAML?

Policy được duyệt **không tự filter log**. Cần **safe event builder, framework config, SDK instrumentation filtering, collector routing, metric label allowlist, deployment validation, sink IAM và retention jobs**. CI/runtime tests phải đọc output thật, không chỉ xác nhận YAML parse thành công.

### 25.2. “NEVER_LOG_RAW” phải áp cho cả đường lỗi

Một logger bị lỗi validation có thể fallback sang **logger.error("Event failed", rawObject)**, làm lộ dữ liệu đúng lúc policy cố ngăn. Khi safe schema validation thất bại, chỉ gửi **safe counter + event code**, không dump input bị từ chối.

### 25.3. Không dùng chính policy để hợp thức hóa raw PII bắt buộc

Nếu một yêu cầu kiểm toán đặc biệt cần bằng chứng nội dung, nên quản lý qua **evidence store có quyền/purpose/retention riêng**, không biến general log schema thành nơi lưu bất kỳ nội dung nhạy cảm nào khi có approval chung.

## 26. Pseudocode: safe structured event builder

Mẫu Python-like minh họa **strict allowlist**. Nó không ghi data thật; mọi reference và enum minh họa. Điểm quan trọng là **trường không nằm trong schema sẽ không được đưa sang logger**.

~~~python
from dataclasses import dataclass
from typing import Any

ALLOWED_HTTP_FIELDS = {
    "event_name": str,
    "schema_version": int,
    "service": str,
    "route_template": str,
    "method": str,
    "http_status": int,
    "latency_ms": int,
    "trace_ref": str,
    "error_code": str,
}

SAFE_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"}
SAFE_ERRORS = {
    "NONE",
    "VALIDATION_FAILED",
    "AUTHORIZATION_DENIED",
    "DEPENDENCY_UNAVAILABLE",
    "UNEXPECTED_ERROR",
}


@dataclass(frozen=True)
class SafeEvent:
    values: dict[str, Any]


def make_safe_http_event(
    service: str,
    route_template: str,
    method: str,
    status: int,
    elapsed_ms: int,
    safe_trace_ref: str,
    error_code: str,
    untrusted_context: dict[str, Any],
) -> SafeEvent:
    # Không dùng untrusted_context để tạo field mới hay in raw values.
    # Không concatenate raw URL/query/header/body vào route_template.
    if method not in SAFE_METHODS:
        method = "OTHER"
    if error_code not in SAFE_ERRORS:
        error_code = "UNEXPECTED_ERROR"
    if len(service) > 64 or len(route_template) > 180:
        raise ValueError("Unsafe event schema value length")
    if not route_template.startswith("/") or "?" in route_template:
        raise ValueError("Expected trusted route template")
    if not 100 <= status <= 599 or elapsed_ms < 0:
        raise ValueError("Invalid bounded diagnostic values")
    if len(safe_trace_ref) > 96:
        raise ValueError("Invalid correlation reference")

    candidate = {
        "event_name": "HTTP_REQUEST_COMPLETED",
        "schema_version": 2,
        "service": service,
        "route_template": route_template,
        "method": method,
        "http_status": status,
        "latency_ms": elapsed_ms,
        "trace_ref": safe_trace_ref,
        "error_code": error_code,
    }
    filtered = {
        key: value
        for key, value in candidate.items()
        if key in ALLOWED_HTTP_FIELDS
        and type(value) is ALLOWED_HTTP_FIELDS[key]
    }
    if len(filtered) != len(ALLOWED_HTTP_FIELDS):
        raise ValueError("Incomplete safe event")
    return SafeEvent(filtered)


def send_event_to_approved_logger(event: SafeEvent, logger) -> None:
    # Logger chỉ nhận event đã được xây an toàn;
    # không log thẳng request, user, exception hoặc DTO.
    logger.emit_structured(event.values)
~~~

### 26.1. Giới hạn của ví dụ

- Bản này chưa kiểm **service/route_template có nằm trong registry các giá trị được duyệt**, nên production phải dùng allowlist tuyến route có nguồn tin cậy; một chuỗi bắt đầu "/" chưa chắc an toàn.
- Trace ref cần **kiểm định ngẫu nhiên, nguồn phát và không nhúng PII**, không chỉ độ dài.
- Logger framework có thể tự thêm attributes/exception/baggage; cần config và integration tests.
- Không được suy rằng **untrusted_context không dùng trong builder** nghĩa toàn SDK không log nó ở middleware.
- Error counters và paths khi validation fail cũng phải **không ghi raw arguments**.

## 27. Java/Spring: logging metadata thay request DTO

Đây là **ví dụ Java/Spring-oriented**, minh họa gọi logger bằng **những trường đã được định nghĩa tĩnh**. Không giả định mọi framework sẽ tự chặn HTTP body, SQL bind variables hoặc tracing attributes; phải kiểm config của từng dependency thực tế.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SafeShipmentEvents {
    private static final Logger log =
        LoggerFactory.getLogger(SafeShipmentEvents.class);

    // Chỉ nhận field giá trị từ controlled enum/trusted refs.
    public enum Outcome {
        COMPLETED, VALIDATION_FAILED, AUTHORIZATION_DENIED,
        DEPENDENCY_UNAVAILABLE
    }

    public void recordUpdateResult(
        String trustedServiceCode,
        String safeTraceRef,
        Outcome outcome,
        long elapsedMillis
    ) {
        if (outcome == null || elapsedMillis < 0 ||
            safeTraceRef == null || safeTraceRef.length() > 96) {
            // Không log raw method arguments ở validation failure.
            log.warn("event=LOG_SCHEMA_REJECTED code=INVALID_SAFE_FIELDS");
            return;
        }

        // Production: serviceCode/traceRef cần registry + format checks.
        log.info(
            "event=SHIPMENT_UPDATE_RESULT service={} trace_ref={} outcome={} latency_ms={}",
            trustedServiceCode,
            safeTraceRef,
            outcome.name(),
            elapsedMillis
        );
    }
}
~~~

### 27.1. Điều không được làm

~~~java
// Anti-pattern: log full business entity và request body.
log.info("Shipment update request: {}", customerDto);
log.error("Failed request body: {}", rawRequestJson);

// Anti-pattern: exception message có thể chứa user data hoặc SQL params.
log.error("Failed updating contact: {}", exception.getMessage());
~~~

Các dòng trên chỉ là **ví dụ cần tránh**, không phải mã nên triển khai. Đừng dùng cùng event name “REQUEST_FAILED” rồi đưa **raw customer** vào placeholder tùy ý.

### 27.2. MDC cần allowlist và cleanup

Mapped Diagnostic Context có thể chứa **trace_id, service, approved operation code**; không thêm user email, bearer token hoặc entire request. Trong môi trường thread pools/reactive async, **context propagation/cleanup** cần thực hiện đúng để tránh **cross-request leakage**. Một MDC tồn tại từ request A không được dính sang log request B.

### 27.3. HTTP/Spring logging configuration

Kiểm tra **request logging filters, interceptor, controller advice, Spring Security logs, exception handlers, HTTP clients và tracing instrumentation**. Một logger domain đã an toàn không có nghĩa bộ framework khác không in headers/body. Các cách cấu hình cụ thể phụ thuộc **Spring/SLF4J/OTel versions**; verify bằng integration tests trên runtime thực, không dựa vào một cờ debug duy nhất.

## 28. Sensitive debug workflow: khi cần điều tra sâu hơn

Có những lỗi không thể tái hiện bằng metadata thông thường. Một quy trình debug ngoại lệ phải **có ranh giới rõ**, không biến log sanitization thành tùy chọn toàn cục.

### 28.1. Các tầng độ sâu diagnostic

| Tầng | Ví dụ | Cách sử dụng |
| --- | --- | --- |
| Level 0 — Aggregate | Metrics/SLI theo route/code | Mặc định cho trend |
| Level 1 — Safe structured logs | Event, trace ref, error code, versions | Mặc định vận hành |
| Level 2 — Restricted audit | Actor/asset safe refs, policy decisions | Security/case-specific |
| Level 3 — Synthetic reproduction | Generated payload theo schema/edge case | Ưu tiên khi cần debug khó |
| Level 4 — Controlled evidence | Một subset raw content được cấp phép | Hạn thời gian, người đọc, lưu ở kho riêng |

### 28.2. Điều kiện của controlled evidence

- Có **case/task ref, purpose và owner** được duyệt.
- Chỉ lấy **record/field/time window cụ thể**; tránh full database hoặc toàn bộ request corpus.
- Có **data classification/category**, storage domain, key/access và reviewer.
- Không đưa raw secret/credential vào log; nếu secret lộ cần **revoke/rotate** theo policy.
- Có **retention/expiry, hold considerations, chain of custody** khi cần.
- Không tự gửi evidence sang APM/ticket/chat bên ngoài phạm vi.
- Khi case đóng, **cleanup/disposition** và ghi kết quả.
- Mỗi lần tăng logging level có **time bound/approval/rollback**; không để production raw logs bật mãi.

### 28.3. Khi không lấy được raw content

Nếu quyền hoặc môi trường không cho phép lấy raw record, người điều tra phải dùng **safe diagnostics, synthetic test hoặc workflow phê duyệt khác**, không bypass bằng cách bật DEBUG trên toàn hệ thống. “Không thể debug nếu thiếu PII” thường cho thấy **diagnostic design chưa tốt**, cần bổ sung metadata an toàn theo nhu cầu thật.

## 29. Data inventory: từ một log event đến mọi nơi lưu

Để quản trị được **log minimization**, phải biết event rời ứng dụng và được sao chép ở đâu. Một hệ thống thường có **source log → collector → queue → central store → alert/dashboard → export/backup/third party**.

### 29.1. Sơ đồ copy graph

~~~mermaid
flowchart TD
    API[API request/job with sensitive business input] --> SAFE[Safe event builder + schema allowlist]
    SAFE --> SDK[Logger and telemetry SDK]
    SDK --> STDOUT[Process buffer/stdout/agent]
    STDOUT --> COLLECTOR[Collector and routing]
    COLLECTOR --> OPS[(Operational logs)]
    COLLECTOR --> SEC[(Restricted security audit)]
    COLLECTOR --> TRACE[(Trace and metric sinks)]
    COLLECTOR --> Q[(Retry queue / sanitized DLQ)]
    OPS --> ALERT[Dashboards, alerts, tickets]
    SEC --> EVIDENCE[Case-specific evidence]
    OPS --> ARCHIVE[Archive and backup]
    SEC --> ARCHIVE
    TRACE --> ARCHIVE
    Q --> ARCHIVE
    ALERT --> RECIPIENT[External support/provider copies]
    EVIDENCE --> RECIPIENT
    ARCHIVE --> LIFECYCLE[Retention, access, holds, disposition]
    RECIPIENT --> LIFECYCLE
~~~

### 29.2. Registry của từng sink và bản sao

| Thuộc tính | Ví dụ câu hỏi |
| --- | --- |
| event_class | App diagnostic, security audit, trace hay metric? |
| source_service/version | Cơ sở nào sinh dữ liệu, phiên bản nào? |
| effective_label/category | Event chứa data category nào sau allowlist? |
| approved_purpose | Vì sao cần event ở sink này? |
| tenant_and_actor_scope | Có linkable identifiers hoặc mixed tenants? |
| destination_ref | Collector/store/SaaS/account/region cụ thể? |
| processor_recipient | Nhà cung cấp/nhân viên nào có thể truy cập? |
| schema_version | Fields được duyệt và transforms nào? |
| encryption_key_domain | KMS/DEK, grants và quyền giải mã? |
| retention_rule_ref | Khi nào archive/expire/review? |
| legal_hold_ref | Có hold hẹp nào trong scope? |
| derived_copy_refs | Tickets, exports, backups, alerts, CSV |
| deletion_propagation | Cách xử lý dữ liệu không còn được giữ |
| verification_evidence | Đã kiểm bằng log sample synthetic, query, runtime config? |

### 29.3. Telemetry artifact không còn ở “log” vẫn là dữ liệu

Một alert email đính kèm raw stacktrace, một ảnh dashboard được chụp màn hình, CSV export của SIEM hay bundle gửi vendor có thể chứa dữ liệu cá nhân. Nó có **owner, recipient, classification, purpose và retention** riêng. Không chỉ nhìn dashboard chính thức rồi tuyên bố log store đã “sạch”.

### 29.4. Discovery không có quyền đọc ≠ không tồn tại

Khi thiếu quyền xem archive của vendor, phải báo **UNKNOWN/UNVERIFIED**, không kết luận không còn copy. Có thể dùng attestation/config bằng chứng có thẩm quyền thay raw access; nếu vẫn thiếu, quản lý gap như rủi ro cần xử lý.

## 30. Kiểm soát lúc build, deploy và runtime

Log minimization cần được thực hiện theo **defense in depth**, từ code review tới kiểm tra event đang xuất ở môi trường được phép.

### 30.1. Build-time controls

- **Event schema registry:** trường mới phải được khai báo, purpose và người duyệt.
- **Static checks/lint:** phát hiện các pattern có rủi ro như log rawRequest, authorizationHeader, requestBody, customerDto, modelPrompt, exception.getMessage() trực tiếp.
- **Dependency review:** HTTP logging middleware, auto-instrumentation, ORM SQL params, mobile analytics SDK.
- **Schema tests:** dùng synthetic sensitive strings; xác nhận unknown/dynamic fields bị drop.
- **Security review cho debug feature flags:** không cho bật raw logging qua một environment variable ngoài change control.
- **Metric label validation:** không để free-text, raw IDs và cardinality không giới hạn.
- **Template guidelines:** cung cấp safe event builder để developer không phải tự nhớ mọi rule.

### 30.2. Deploy-time controls

- Pin/kiểm config của **logger level, appender, stdout capture, agents, collectors, APM, proxy và DB logs**.
- Kiểm **sink destinations**, cloud account/region, tenant, IAM/KMS và retention.
- Test đường lỗi/timeout/outage chứ không chỉ success.
- Với vendor SDK, kiểm **default capture policies** trong version thực; một dependency update có thể bật attributes mới.
- Canaries dùng **synthetic sensitive markers** an toàn trong môi trường có thẩm quyền để kiểm output; không phát credential thật.
- Kiểm rollback: khi bản build bị lỗi log schema, rollback không được phục hồi raw logger cũ.

### 30.3. Runtime controls

- Reject/drop event hoặc fields ngoài schema **trước SDK serialization**.
- Giới hạn **message length, map depth, array size, nested fields** và encoding.
- Bổ sung **collector secondary redaction/detection** để phát hiện sai sót không tránh khỏi ở nguồn.
- Hạn quyền đọc/exports và tách **operational vs restricted audit**.
- Bật safe counters về **schema rejected, sink policy mismatch, dropped unknown field**, không log giá trị vi phạm.
- Monitor **sensitive pattern detections theo category/count**, kết quả raw phải nằm trong workflow bảo vệ nếu cần điều tra.
- Lập kế hoạch response cho **partial rollout** khi chỉ một số pods/instances đã cập nhật.

### 30.4. Không tự động in event bị từ chối

Nếu validator gặp field raw_secret, hành vi sai là **logger.warn("Field rejected: {}", raw_secret)**. Chỉ log **field code/category**, event schema version và safe trace ref khi phù hợp. Cũng không gửi raw event vào “quarantine logging” không có retention/authorization.

## 31. Ma trận negative tests và positive tests

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Raw request body | API nhận customer DTO | Event chỉ metadata, không body |
| Query chứa email | GET /users?email=... | Log route template, không query |
| Path param nhạy cảm | Endpoint có customer identifier | Không full path |
| Authorization header | Bearer token trong request | Không tồn tại trong logs/traces |
| Cookie/Set-Cookie | Session và refresh cookies | Không in raw |
| Custom header X-Api-Key | Header không nằm denylist cổ điển | Default header allowlist chặn |
| Referrer chứa secret | Browser gửi referrer URL | Omit/normalize |
| Validation error | Email nhập sai | Field code, không rejected value |
| Nested JSON field | address nằm trong metadata.extra | Không serialize arbitrary map |
| New DTO property | Thêm identity_document | Schema fail/drop, không auto export |
| Exception.message chứa password | Library error message | Safe error code/class |
| ORM bind params | SQL debug bật nhầm | Config/test phát hiện raw values |
| DB slow-query log | Parameterized statement | Không full literals/PII |
| GraphQL inline literal | Query document có phone | Operation/fingerprint an toàn |
| GraphQL variables | Resolver error | Không raw variables |
| gRPC debug string | Protobuf chứa credential | Không dump full message |
| Kafka consumer error | Handler lỗi, retry | Minimal event metadata |
| DLQ failure | Batch collector thất bại | Không lưu raw payload chưa sanitize |
| Log injection | Free text chứa newline/JSON control | Event schema/encoding chặn giả event |
| Dynamic event name | User gửi eventName=token | Enum registry chặn |
| Metric user email label | Mỗi email thành một series | Validation DENY |
| Metric request_id label | Một ID mỗi request | Cardinality test FAIL |
| Full URL as metric label | Query string khác nhau | Normalize to route template |
| OpenTelemetry baggage | user_email trong baggage | Không truyền PII qua downstream |
| Trace HTTP attributes | Full URL/headers auto captured | Collector/instrumentation test phát hiện |
| Tail sampling buffer | Trace unsampled giữ tạm raw | No raw fields trước buffer |
| AI prompt logging | User gửi hồ sơ RESTRICTED | Prompt capture off by default |
| RAG tool output | Document ngoài purpose | Tool authorization + no raw telemetry |
| Model error body | Provider trả prompt fragment | Safe status/code |
| Session replay | UI có ảnh định danh | Disabled/masked theo scope |
| Crash dump | Memory chứa token | Restricted exception workflow, TTL |
| File upload error | Filename và OCR chứa PII | Safe object ref/error code |
| IP address | Logging access per user | Purpose/precision/access review |
| User-agent raw | Một chuỗi fingerprint hiếm | Coarse client family |
| HMAC email | Hash được gọi anonymous | Privacy classification còn linkable |
| Correlation ID do client tự đặt | ID là email hoặc token | Validate/replace |
| MDC thread reuse | Actor của request A vào log B | Context isolation/cleanup |
| Logger fallback on error | Schema invalid | Safe counter; không dump event |
| Enrichment bổ sung geo/IP | Collector tự gắn PII | Enrichment registry review |
| Vendor SaaS routing | Sink ở region mới | Copy/recipient approval |
| Log export CSV | Support tải 1 triệu rows | Action/volume/recipient control |
| Backup restore log cũ | Raw event từng bị xóa/ACL cũ | Current policy/deletion reconciliation |
| Legal hold | Một case giữ cả logs mọi tenant | Scope/authority review |
| Incident ticket | Raw customer screenshot đính kèm công khai | Evidence access/test FAIL |
| Debug feature flag | Bật full payload cho toàn cluster | Policy/approval DENY |
| Access logging disabled | Security required event biến mất | Positive audit completeness test FAIL |
| Sensitive field count | Detector không quét nested/protobuf | Coverage UNKNOWN, không auto PASS |
| Sanitized field có 4 số cuối | Được kết luận vô danh | Re-identification review |
| Source logs cleaned | Legacy archive vẫn chứa raw | Copy lifecycle verification |

### 31.1. Positive tests cho giá trị chẩn đoán

- SRE vẫn tìm được **trace/ref và error code** để xác định service/operation gây lỗi.
- Security analyst xác minh **policy-denied action** với actor/asset safe refs theo quyền mà không đọc raw PII.
- Business auditor đối chiếu **approved state transition** với bản ghi nguồn qua workflow có quyền.
- Dashboard có **latency/error trends** ổn định, cardinality dưới budget.
- Synthetic load tests chứng minh event logger không tạo thêm chi phí quá mức.
- Khi lỗi SDK/collector, hệ thống có **safe fallback** và không tràn raw payload.
- Retention jobs disposition đúng event class nhưng không phá security evidence còn hold.
- Restore log archive chỉ cung cấp dữ liệu sau **current access/purpose checks**.

### 31.2. Test ở mọi layer

Không dừng tại unit test của safe event builder. Cần test **actual HTTP middleware output, container stdout, collector, tracing exporter, metrics backend, APM sink, DLQ, alert/webhook, archive và backup** trong scope có quyền. Một unit PASS chưa chứng minh agent bên ngoài không serialize request.

### 31.3. Synthetic canaries và detection limitations

Tạo những marker **giả** có pattern giống email/phone/token không phải credential thật, rồi xác nhận chúng **không lọt vào logs/traces/metrics**. Detector có false positive/negative, nhất là nested formats/encoded data; ghi **coverage và confidence**. Không dùng customer production data làm test fixtures trong CI.

## 32. Metrics: đo khả năng giảm log fields và tiện ích vận hành

| KPI | Cách đo | Bẫy |
| --- | --- | --- |
| **Event schema coverage** | Event classes có approved allowlist / event classes trong inventory | Shadow events chưa khám phá |
| **Field necessity coverage** | Fields có purpose/category/owner / fields active | Khai mục đích chung chung không đủ |
| **Sensitive-field leak rate** | Verified raw sensitive fields in tested telemetry / assessed volume | Sampling detector không là toàn bộ thực tế |
| **Unknown-field drop count** | Event fields bị reject/drop theo schema | Có thể tăng do drift/bug, không tự chứng minh an toàn |
| **Source-first sanitization coverage** | Instrumented sources có pre-serialization controls | Collector-only không đạt |
| **Sink policy conformity** | Destinations đúng category/region/reader/retention | Vendor default config có thể khác |
| **Metric cardinality budget** | Observed series vs approved budget | User input làm label có thể bùng đột biến |
| **Trace baggage violation** | Trace samples chứa prohibited baggage | Không dùng “0 observed” như 0 actual |
| **Audit completeness** | Required events có field/evidence đúng / expected events | Tối thiểu hóa không được tắt audit |
| **Diagnostic task success** | Tỉ lệ triage được với safe metadata | Không ép incident kéo dài vì thiếu error code |
| **Uncontrolled-debug-window** | Thời gian debug override còn mở ngoài approval | Không tính auth event access là đủ |
| **Log-retention backlog** | Events expired nhưng chưa disposed, theo sink | Legal hold phải báo riêng |
| **Derived-copy inventory** | Alerts/tickets/exports/backups có owner/expiry | Missing data không phải không có copy |
| **Vendor evidence freshness** | Cấu hình/attestation còn hiệu lực trong scope | Document vendor không chứng minh tenant cụ thể |
| **Re-identification risk** | Fields/joins có thể linkable sau transform | Hashed != anonymous |
| **Restore policy correctness** | Log restores pass current ACL/deletion/retention | Restore success về bytes không đủ |
| **User/ops productivity** | SLO/on-call outcomes không xấu đi ngoài kỳ vọng | Deny-all logs không đạt observability |
| **Exception review aging** | Overrides và gaps còn mở theo time/severity | Không loại UNKNOWN khỏi mẫu số |

### 32.1. Ví dụ tính coverage

Giả sử có **80 event classes** trong inventory: **56** có allowlist, purpose, owner, sinks được kiểm bằng runtime; **12** mới có schema nhưng chưa test; **8** do auto-instrumentation chưa biết đầy đủ trường; **4** đang dùng free-form message. Khi đó **verified coverage = 56/80 = 70%**, không phải 68/68 hay 100% vì bỏ các event UNKNOWN.

### 32.2. Ví dụ định lượng impact

Một endpoint nhận trung bình **3 KB raw request body**, được gọi **1 triệu lần mỗi ngày**. Nếu middleware ghi toàn body, riêng payload được nhân vào log có thể đạt khoảng **3 GB/ngày trước overhead, replication, compression hoặc sampling** (dùng đơn vị thập phân để minh họa). Khi thay bằng safe event cỡ **200 bytes**, phần event payload minh họa còn khoảng **0,2 GB/ngày** trước overhead; tuy nhiên **giảm bytes không tự chứng minh không có PII**, phải kiểm nội dung field và tất cả sources.

### 32.3. “Không phát hiện token” chưa chắc là PASS

Nếu scanner chỉ quét JSON strings mà token nằm trong base64, protobuf, binary attachment hoặc crash dump, kết quả có thể bỏ sót. Báo **tested scope, sampling, encodings, confidence, blind spots**; một số event class phải UNKNOWN đến khi có cách kiểm chứng.

## 33. Incident response khi phát hiện PII/secret trong logs

Khi dữ liệu nhạy cảm đã bị ghi vào telemetry, không chỉ sửa code để ngăn event mới; phải xử lý **bản tồn lưu và người/địa điểm đã nhận**.

### 33.1. Quy trình xử lý

1. **Triage**: xác định data category/label, actor/tenant, time window và sink affected; hạn phát thêm raw evidence.
2. **Contain source**: tắt/điều chỉnh body logging, framework debug, SQL params, span attributes hoặc SDK capture.
3. **Rotate/revoke secrets khi cần**: với credential/session token lộ, đánh giá hiệu lực và phạm vi thay vì chỉ mask.
4. **Protect access**: hạn search/export, tạm khóa consumer/vendor paths chưa được duyệt.
5. **Inventory copy graph**: stdout, agent, queue, DLQ, APM, SIEM, alert, ticket, archive, backup, provider.
6. **Verify exposure**: phân biệt event created, transmitted, indexed, exported, accessed; không tự suy ai đã xem.
7. **Disposition có căn cứ**: purge/rotate/redact artifacts khi policy và nền tảng cho phép, có hold/retention review.
8. **Preserve minimal evidence**: safe refs, timeline, policy version, scope, affected sink và secured evidence khi thật sự cần.
9. **Privacy/Legal/Records assessment**: xác định nghĩa vụ thông báo, retention và quyền chủ thể theo tình huống.
10. **Reconcile vendors**: request vs ACK vs confirmed deletion, ghi limits.
11. **Regression test**: synthetic canary qua mọi đường lỗi và recipient.
12. **Postmortem**: sửa logging patterns, schema ownership, SDK controls, tests và threat model.

### 33.2. Secret có thể vẫn hoạt động sau khi xóa log

Nếu access token đã tồn tại trong log và bị đọc trước đó, purge log không thu hồi hiệu lực token. Với credential leak, áp **rotation/revocation, session invalidation khi cần, access audit và abuse monitoring** trong phạm vi phù hợp.

### 33.3. Không tạo thêm bản copy raw trong incident ticket

Một đội incident thường copy raw log line vào chat để hỏi ý kiến; cách đó **tạo thêm nơi lưu không có cùng IAM/retention**. Sử dụng safe event ref và restricted evidence link đã phân quyền. Với forensic need, giữ đúng bản cần thiết trong evidence vault.

### 33.4. Báo tình trạng trung thực

Có thể ghi: “Nguồn body logging đã tắt; 3 sinks được đối chiếu; hai log indexes đã purge phần ngoài hold; một vendor đang chờ xác nhận; archival backup còn theo retention được kiểm soát”. Không nói “đã xóa hết” chỉ vì một UI query trả 0 matches.

## 34. Governance và quy trình phê duyệt field mới

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Nhãn/category của dữ liệu, necessity và purpose |
| **Data steward** | Inventory, copy graph, lineage và classification drift |
| **Application team** | Structured event builder, tests, source sanitization |
| **Security/DLP** | Prohibited fields, policy, sensitive sink rules |
| **Privacy/Legal/Records** | Processing purposes, retention, hold và rights |
| **SRE/Observability** | Logging SDK, agents, collectors, exporters và SLO |
| **IAM/KMS** | Reader/export roles, encryption, key grants |
| **Data/AI engineers** | Prompt/RAG/tool telemetry minimization, index copies |
| **Frontend/mobile team** | Analytics events, replay masking, crash tools |
| **Vendor/processor owner** | Contract, tenant/region, exports, deletion evidence |
| **Incident Response** | Leak triage, evidence, credential rotation |
| **Control assessor** | Runtime tests, metrics, exceptions và remediation |

### 34.1. Quy trình thêm field

1. Developer đề nghị **event_name, field_name, expected values/type**.
2. Nêu **purpose cụ thể** và quyết định/alert/diagnosis cần field.
3. Data owner xem **classification/category và mức linkability**.
4. Security/Privacy xem **alternative ít nhạy cảm** và downstream recipients.
5. SRE xem **cardinality, storage cost, retention, instrumentation behavior**.
6. Schema registry version thay đổi, tests được thêm.
7. CI/CD xác minh **actual sample output** và đường lỗi.
8. Release canary, giám sát drift, cập nhật catalog.
9. Review lại khi purpose/field/schema/SDK/provider/retention thay đổi.

### 34.2. Không mở raw logging bằng feature flag không kiểm soát

Một debug override phải có **approval, case scope, limited duration, specific environment, restricted destination, audit và automatic expiry/review**. Một số dữ liệu như **password, access token, private key** nên được **NEVER_LOG** không có exception qua general telemetry.

### 34.3. Change triggers

- Thêm **HTTP endpoint, DTO field, data category, ORM/query, GraphQL resolver, gRPC method**.
- Thêm **OpenTelemetry instrumentor, logging SDK, APM vendor, collector enrichment, mobile analytics, session replay**.
- Đổi **SIEM/region/retention/backup provider, alerts, tickets và export flows**.
- Mở **AI/RAG tool, model logs, prompt monitoring hoặc conversation memory**.
- Xảy ra **secret leak, audit gap, high-cardinality spike, reidentification issue hoặc vendor incident**.
- Có **data deletion/correction/label update**, đặc biệt với raw historical events.

## 35. Migration plan: từ raw logging sang schema-first logging

Thay đổi hệ thống logging hiện hữu phải cân bằng **an ninh dữ liệu và khả năng vận hành**, không dừng mọi event trong một đêm rồi mất diagnostic context.

### 35.1. Các giai đoạn

1. **Inventory telemetry sources và sinks**: apps, proxies, DB, tracing, metrics, SDKs, SIEM, vendors, backups.
2. **Prioritize high-risk fields**: credentials, identity documents, payment data, raw body/query, AI prompts.
3. **Contain critical leaks trước**: tắt body logging, SQL bind capture, token-in-headers logging.
4. **Define event purpose and schema** theo service/use case, giữ safe correlation/error codes.
5. **Implement pre-serialization allowlists** tại application và instrumentation controls.
6. **Secondary collector protection**: validate schema, drop unknown, redaction as backup.
7. **Run synthetic end-to-end tests** trên những paths quan trọng và outage/error cases.
8. **Compare diagnostic utility**: team on-call còn định vị lỗi và alert được không?
9. **Migrate dashboards/alerts** sang event codes/route templates/metric labels ít cardinality.
10. **Apply IAM/retention** cho sinks, archives, DLQ, tickets và vendors.
11. **Deal with historical raw copies** theo records/privacy/legal process.
12. **Monitor drift and exceptions**; không mở lại full logging để giải quyết một lỗi nhỏ.

### 35.2. Triển khai hai đường song song có thể tăng rủi ro

Khi so sánh output cũ/mới, không nên gửi cả raw logs vào một debug sink thứ hai. Dùng **synthetic traffic** hoặc chỉ **so sánh counts/error categories** từ source có quyền; giảm tạo bản sao nhạy cảm.

### 35.3. Rollback policy

Nếu bản deploy mới gây thiếu diagnostics, rollback phải ưu tiên **safe previous schema** và feature flags có approval, không tự quay lại chế độ raw-body debug. Cần sẵn phương án bổ sung **error codes, trace refs và synthetic reproduction** để khắc phục nhanh mà không mở dữ liệu.

## 36. Case study: Support portal log toàn bộ CustomerEntity

**Bối cảnh:** một hệ thống thương mại điện tử xử lý đơn, thanh toán và hỗ trợ. Portal Support cho xem trạng thái ticket, giao hàng và xác minh danh tính. Team dùng một filter HTTP “debug tất cả requests” trên API hỗ trợ và ghi:

- Full URL chứa **email khách ở query string**.
- Raw JSON body gồm **số điện thoại, địa chỉ và ảnh giấy tờ base64**.
- Authorization header và session cookie.
- Exception message có **SQL bind values**.
- OpenTelemetry baggage có user_email, tenant và case ID.
- Metric label có raw path (/customers/{email}/cases/{id}).
- AI observability giữ **retrieved document chunks và câu trả lời model**.
- Logger xuất ra stdout; collector copy sang **APM, SIEM, DLQ, object archive và alert webhook**.
- Team Support thường dán raw log lines trong ticket bên thứ ba.

Data owner gắn CustomerEntity là CONFIDENTIAL và ảnh giấy tờ là RESTRICTED. Tuy vậy log stream được gắn INTERNAL vì “chỉ engineers xem”. Một tài khoản APM không có quyền primary DB vẫn tìm được hồ sơ khách hàng trong search. Khi một khách hàng yêu cầu xóa dữ liệu, source được soft-deleted nhưng raw logs và archive vẫn chứa bản cũ.

### 36.1. Phân tích sai lệch

| Điểm | Sai lệch | Hành động sửa |
| --- | --- | --- |
| HTTP filter | Full request/response logging | Schema-first metadata-only events |
| Headers | Access token và cookies bị thu | NEVER_LOG + credential incident response |
| URL | PII trong query/path | Route templates, omit query |
| Exception | Bind values và raw object | Error code/class, safe fingerprint |
| Trace baggage | Email và case IDs truyền downstream | Opaque safe IDs, purpose scope |
| Metric label | Raw URL tạo cardinality cao | Route template, status class |
| AI logs | Prompt/chunks/tool output | Content capture off, safe counters |
| Label | INTERNAL theo role, không theo content | Classification-aware telemetry |
| Collector/DLQ | Bản copy raw trước sanitization | Minimize trước SDK; sanitize routing |
| Ticket exports | Raw logs tới vendor | Safe incident refs và evidence store |
| Retention | Một rule cho mọi event/sink | Purpose/record-class retention |
| Deletion | Chỉ source xóa | Source→log→archive→provider lifecycle |

### 36.2. Thiết kế đích

~~~mermaid
flowchart TD
    REQ[Support workflow with sensitive fields] --> BUSINESS[Authorized business processing]
    BUSINESS --> SAFE[Safe event projection by event schema]
    CLASS[Trusted classification and purpose registry] --> SAFE
    SAFE --> TRACE[Opaque trace ID and controlled attributes]
    SAFE --> EVENT[Operational event: route/status/error code/latency]
    SAFE --> AUDIT[Restricted audit: actor/asset safe ref/decision]
    EVENT --> COLLECT[Collector with secondary field validation]
    TRACE --> COLLECT
    COLLECT --> OPS[(Operational APM/metrics)]
    AUDIT --> SECCOLLECT[Restricted security collector]
    SECCOLLECT --> SEC[(Controlled audit/SIEM)]
    OPS --> LIFE[Retention/copies/alert governance]
    SEC --> LIFE
    BUSINESS --> SOURCE[(Protected customer record)]
    SOURCE --> ACCESS[Case-scoped access through app]
    ACCESS --> INCIDENT[Approved investigation when needed]
~~~

### 36.3. Thay event thực tế

**Trước:** application serializes full request, bearer token, customer DTO và error message.

**Sau:** log operational chỉ chứa:

~~~json
{
  "event_name": "SUPPORT_DOCUMENT_REVIEW_FAILED",
  "schema_version": 3,
  "service": "support-api",
  "route_template": "/v1/cases/{case_ref}/evidence",
  "trace_ref": "opaque-trace-42",
  "outcome": "DENIED",
  "error_code": "ACCESS_POLICY_DENIED",
  "policy_version": "support-evidence-access-v7",
  "latency_ms": 71
}
~~~

Với audit có purpose riêng, có thể ghi **actor_safe_ref, asset_safe_ref, action, policy decision, reason, time** tại restricted sink. **Không có raw giấy tờ, email, address, token hoặc prompt**. Khi cần kiểm payload theo case, investigator phải qua **application/evidence workflow có quyền**, không dùng APM như database thứ hai.

### 36.4. Kế hoạch giải quyết dữ liệu lịch sử

1. Kiểm kê **time window và fields** đã lộ, phân loại mức độ nhạy cảm.
2. Ngắt raw-body logging và fix auto-instrumentation.
3. Đánh giá credential leaks và rotate/revoke cần thiết.
4. Xác định **APM/SIEM/alerts/DLQ/archives/vendor tickets** chứa bản copy.
5. Hạn quyền search/export, xử lý disposition theo scope/hold/retention.
6. Không tự coi “dashboard không thấy nữa” là backup đã xóa.
7. Kiểm tra **source deletion vs telemetry copies** và báo residual risk.
8. Synthetic regression tests trên success/error/async/AI paths.
9. Review metric cardinality, storage cost và on-call diagnostic utility.
10. Báo cáo kết quả dựa trên **readback, vendor confirmations và evidence**.

### 36.5. Kết quả được phép khẳng định

Sau khi triển khai, có thể nói: “Những event classes trong phạm vi đã được thay bằng allowlist fields có mục đích; dữ liệu nhạy cảm không còn được serialized vào application logs trên đường thử đã xác minh. Các historical copies thuộc APM/archives đang được xử lý theo retention và disposition, với các điểm chưa xác minh được ghi riêng.” Không hứa “không thể có PII trong bất kỳ log nào” nếu còn SDK, vendor hoặc copy ngoài scope.

## 37. Bài tập thực hành có đáp án định hướng

### 37.1. Đề bài

Một nền tảng sử dụng Spring Boot, PostgreSQL, Kafka, OpenTelemetry, Prometheus, một collector, SIEM và dịch vụ AI Support. Dữ liệu nguồn có các loại:

- **A — Customer contact:** CONFIDENTIAL/personal_contact.
- **B — Identity evidence:** RESTRICTED/identity_document.
- **C — Order status:** INTERNAL/CONFIDENTIAL tùy nội dung, với record scope.
- **D — Authentication tokens:** RESTRICTED/authentication_secret.
- **E — AI user prompts và retrieved context:** derived-sensitive theo content thực.

Hiện log middleware ghi raw bodies, Spring SQL logging đôi lúc in parameters, metric labels có user_id và full URL, tracing baggage chứa email, Kafka consumer đưa full message vào DLQ, AI SDK lưu prompt/response để debug. Khi có incident, team export logs sang CSV rồi tải lên ticket của vendor.

**Yêu cầu:**

1. Lập **source–event–purpose–field necessity matrix** cho A–E.
2. Phân biệt **operational log, security audit, trace và metrics**; cho ví dụ safe fields.
3. Viết event JSON theo schema cho **ORDER_UPDATE_REJECTED** không có raw personal fields.
4. Thiết kế **strict allowlist** và cơ chế fail-safe cho unknown nested fields.
5. Nêu những trường **NEVER_LOG_RAW**.
6. Đề xuất transform cho **actor ID, email, IP, user agent** và giới hạn tái nhận dạng.
7. Thiết kế **route template và error code** thay full URL/query/exception.message.
8. Sửa **OpenTelemetry baggage và span attributes** để không lan PII.
9. Sửa **metric labels** theo cardinality budget có căn cứ.
10. Sửa **Kafka/DLQ, collector, agent và archive** để không lưu raw copies mới.
11. Đề xuất policy cho **AI prompt/tool/RAG logs**.
12. Thiết kế **controlled debug exception** với approval, scope, duration và evidence.
13. Xây tối thiểu **15 negative tests**, gồm các đường lỗi/timeout/restore.
14. Đo **schema coverage, detection confidence, incident triage utility và retention backlog**.
15. Thiết kế phản ứng nếu phát hiện **access token đã được log trong 3 ngày**.
16. Xác định cách xử lý **historical log copies** sau yêu cầu xóa dữ liệu.

### 37.2. Đáp án định hướng

**Câu 1–3:** Operational log giữ event, service, trace ref, route template, status/error code/latency. Security audit có actor/asset safe refs, action, policy/version/time theo quyền. Không ghi raw A/B/D/E vào general telemetry. Cần xem event purpose và data category, không chỉ field name.

**Câu 4–5:** Event builder từ schema allowlist, không phản xạ toàn DTO; unknown fields drop/review trước serialization. Headers Authorization/Cookie/OTP/password/API tokens, raw bodies, SQL params, full ID document và raw AI content mặc định NEVER_LOG.

**Câu 6–7:** Dùng safe refs/codes, route template và bounded client class; IP/email là linkable personal data trong nhiều bối cảnh. Plain hash email không anonymous; HMAC cần key/access/retention và vẫn có thể là pseudonymous.

**Câu 8–9:** Không truyền email/user token trong baggage; span names/attributes phải controlled. Metrics dùng route template/status class/service/approved enum, không user_id, request ID, full path, query hoặc prompt.

**Câu 10–12:** Sanitization trước SDK/queue/stdout, collector secondary enforcement, sink routing theo purpose, DLQ sanitized, retention/owner ở archive; debug raw nếu cần thuộc evidence store có quyền, không bật global DEBUG.

**Câu 13–14:** Test headers, JSON nesting, GraphQL, ORM, exception, AI, metrics cardinality, baggage, injection, failed collector, DLQ, staging, logging export, retention restore. Đo verified coverage theo **toàn inventory, kể cả UNKNOWN**, cùng on-call success.

**Câu 15–16:** Contain nguồn, đánh giá rotate/revoke token và những ai đã đọc/nhận, kiểm sinks, backups, vendor exports, disposition theo policy/hold và ghi residual. Xóa một dòng log không đủ nếu key vẫn hoạt động hoặc copies đã phát tán.

## 38. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| “Log không phải data storage.” | Log nằm ở queue/index/archive/backup | Inventory, IAM, retention và deletion |
| “Chỉ giữ 1% logs thì có thể lưu raw body.” | Sample event vẫn chứa PII/secret | Minimize trước sampling |
| “Tất cả log đã encrypted nên an toàn.” | Readers/exporters vẫn thấy plaintext | Field allowlist + IAM/KMS |
| “Regex redact collector đã đủ.” | Raw đi qua stdout/agent/buffer | Source-first sanitization |
| “Tắt application logger là đã hết raw PII.” | ORM/APM/proxy/SDK khác có thể ghi | Multi-layer verification |
| “Full URL an toàn vì chỉ là metadata.” | Query/path có email/token | Trusted route template |
| “Exception.message không chứa data.” | Library có thể nhúng values | Safe code/class |
| “Log object.toString tiện nhất.” | Domain DTO có nested PII | Structured event projection |
| “Hash email là vô danh.” | Low entropy và dễ join | Pseudonymization risk review |
| “HMAC nghĩa không phải personal data.” | Vẫn linkable, có key mapping | Purpose/retention, access |
| “Opaque ID cho vào mọi metric.” | Cardinality cao, vẫn linkable | Low-cardinality labels |
| “Baggage chỉ là trace context.” | Có thể truyền qua headers/vendors | No PII/secret baggage |
| “Một trường INTERNAL luôn được ghi mọi sink.” | Event purpose/recipient khác nhau | Per-event/field/sink policy |
| “Unknown field cứ log rồi phân loại sau.” | Bản raw đã được tạo | Drop/review before SDK |
| “Security audit cần full before/after record.” | Thường đủ actor/action/version/reason | Minimal evidence |
| “Chỉ cần log DENIED.” | Không chẩn đoán được/khó truy vết | Safe reason/error codes |
| “Tắt mọi log thì bảo mật hoàn hảo.” | Mất security detection, forensics, operations | Balanced schema-first events |
| “AI output là dữ liệu công khai.” | Có thể lặp PII/secret | Content classification |
| “User consent cho AI đồng nghĩa log mọi prompt.” | Purpose/recipient/retention khác | Separate data use review |
| “Session replay mask một selector là đủ.” | UI/SDK mới có thể bypass | Test every sensitive view |
| “Metrics aggregation không thể tái nhận dạng.” | Nhóm nhỏ và thời gian chính xác | Granularity/threshold/access |
| “DLQ chỉ để retry nên không cần retention.” | Persistent copy có thể giữ raw | Sanitized DLQ/TTL |
| “Stacktrace luôn safe vì không có payload.” | Có thể chứa params/paths | Frame-based controlled logging |
| “MDC tự clear ở async thread.” | Context có thể rò giữa requests | Lifecycle propagation/cleanup |
| “Debug mode đã tắt là lịch sử đã xóa.” | Archive/vendor/tickets còn | Copy graph and disposition |
| “Xóa log index = mọi bản đã xóa.” | Backups/exports/alerts còn | Verify scope/residual copies |
| “Provider 200 OK = đã xóa.” | Có thể chỉ ACK request | Confirmed disposition evidence |
| “Policy YAML có rồi nghĩa production đã đạt.” | SDK/runtime config có thể lệch | Actual output tests |
| “0 sensitive regex matches = không có leak.” | Detector có blind spots | Coverage, confidence, UNKNOWN |
| “Ngày retention của log = ngày retention của source.” | Purpose và legal obligations khác | Record/event-class rules |
| “Một audit safe ref tự vô hại.” | Mapping và joins có thể lộ identity | Protected mapping and expiry |

## 39. Checklist triển khai Minimize log fields

- [ ] Đã kiểm kê **HTTP/app/audit/security/DB/ORM/trace/metric/AI/frontend logs**.
- [ ] Mỗi event class có **owner, purpose, schema version và approved sink**.
- [ ] Mỗi field có **necessity, classification/category, type và max length**.
- [ ] Không dùng arbitrary DTO serialization cho log events.
- [ ] **Strict field allowlist** áp trước SDK serialization.
- [ ] Unknown field/event bị drop/review và chỉ phát safe counters.
- [ ] Password, OTP, access token, refresh token, API key, private key, cookie/session token **không bao giờ log raw**.
- [ ] Request/response bodies và full HTTP URL/query **không log mặc định**.
- [ ] Header logging là allowlist, không chỉ denylist nhỏ.
- [ ] Route sử dụng trusted templates, không raw path có PII.
- [ ] Actor/tenant/asset refs là opaque, được kiểm purpose và linkability.
- [ ] Plain hash low-entropy PII không được coi anonymized.
- [ ] HMAC/tokenization có key/mapping, access, rotation và retention policy.
- [ ] Log injection được ngăn bằng controlled event names/encoding/value bounds.
- [ ] Error logging dùng safe error codes/class thay raw messages.
- [ ] SQL/ORM bind parameters và DB slow-query logs được kiểm riêng.
- [ ] GraphQL variables/inline literals và gRPC debug strings không bị dump raw.
- [ ] Message consumers/retries/DLQ không lưu full payload khi không cần.
- [ ] Tracing spans/attributes/resource/baggage đã được kiểm theo SDK version.
- [ ] Không đưa email, customer IDs, prompt hoặc full URL vào metric labels.
- [ ] Có cardinality budget theo metric và alert khi vượt.
- [ ] AI prompt/response/tool inputs/RAG chunks không được capture raw mặc định.
- [ ] Session replay/crash reports ở màn hình nhạy cảm có policy và tests.
- [ ] MDC/correlation context được clean giữa threads/async requests.
- [ ] Logger exceptions/fallback không dump input bị từ chối.
- [ ] Collector secondary redaction được dùng nhưng không thay primary minimization.
- [ ] Stdout/local agent/spool/queue/sink có IAM và retention.
- [ ] Operational logs và restricted audit tách reader/sink theo purpose.
- [ ] Alerts/tickets/exports/vendor logs và backups nằm trong copy inventory.
- [ ] Log store encryption/KMS key grants có actual configuration evidence.
- [ ] Security audit còn đủ detection/integrity, không bị tắt vì minimization.
- [ ] Debug overrides có case, owner, approval, scope, TTL và cleanup.
- [ ] Có synthetic negative tests qua success, error, timeout, retry và restore.
- [ ] Không gửi production PII/secret vào CI fixtures hoặc vendor debugging mặc định.
- [ ] Log detection metrics nêu sampling, parser limitations, false negatives.
- [ ] Retention phân theo event class/purpose/hold, không suy từ data label đơn lẻ.
- [ ] Source erasure/retention được đối chiếu với historical log copies.
- [ ] Log restore áp current ACL/retention/deletion before serving.
- [ ] Incident response bao gồm credential rotation khi secret bị log.
- [ ] Vendor ACK được phân biệt với verified disposition.
- [ ] Kết quả metrics tính cả UNKNOWN event/sinks, không chỉ những đã scan.
- [ ] Có metrics schema coverage, leak risk, diagnostic utility và retention backlog.
- [ ] Change review kích hoạt khi thêm field, SDK, instrumentor, AI tool, vendor, region hoặc sink.
- [ ] Không tuyên bố “không có PII ở mọi log” nếu chưa xác minh toàn scope.

## 40. Tổng kết: giữ bằng chứng cần thiết, không giữ dữ liệu thừa

Giảm trường log không có nghĩa hy sinh khả năng giám sát hoặc kiểm toán. Nó có nghĩa **tách rõ dữ liệu vận hành, bằng chứng security và dữ liệu nghiệp vụ**, rồi chọn **metadata có thể giải quyết đúng mục đích** mà không phát tán nguyên hồ sơ, token, query, prompt hoặc tài liệu nhạy cảm. Một event có **service, action, safe trace ref, outcome, reason code, policy version và timestamp** thường tốt hơn một bản sao full request/response body cho mục đích chẩn đoán thường lệ.

Chất lượng của log minimization không chỉ nằm ở một hàm redact. Nó nằm ở toàn bộ đường đi **event schema → source builder → logger/SDK → collector → queue → sink → alerts/exports/backups → retention/deletion/restore**, cùng với việc **tránh sinh field thừa từ đầu**. Các trường linkable như actor ID, IP, tenant ref và HMAC output vẫn cần phân loại, quyền và retention; các SDK có thể thu thêm attribute ngoài ý muốn nếu không test runtime.

**Ghi nhớ:** **Log là một bản sao dữ liệu có mục đích và vòng đời riêng.** Hãy **chỉ ghi trường tối thiểu theo event và mục đích, bỏ raw PII/secret trước khi vào SDK, dùng schema allowlist và safe correlation**, đồng thời bảo vệ những audit fields thực sự cần cho security. Sampling, redaction ở collector và encryption là lớp bổ sung, **không thay thế source-first minimization**. Khi một dữ liệu đã lọt vào telemetry, cần quản lý cả **logs, traces, metrics, alerts, tickets, vendors, archives và backups** và chỉ tuyên bố xử lý hoàn tất trong phạm vi đã được xác minh.
