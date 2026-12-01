# Injection attempt alert: thiết kế cảnh báo phát hiện nỗ lực injection có thể hành động được

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **injection attempt**, **tín hiệu đáng ngờ**, **request bị chặn**, **lỗ hổng có thể khai thác**, **khai thác thành công** và **sự cố đã được xác nhận**.
2. Xác định telemetry nên thu ở **trust boundary** nào: edge/WAF, API gateway, application validation, template engine, query/command builder, database, worker và các hệ thống AI có tool access.
3. Thiết kế event cấu trúc với trường **signal type, rule, confidence, severity, outcome, route, principal, tenant, correlation ID** mà không ghi lại secrets hoặc payload nhạy cảm.
4. Xây dựng quy tắc cảnh báo theo **độ tin cậy, tần suất, hành vi theo chuỗi, mục tiêu nhạy cảm, quyền và mức độ ảnh hưởng**; cân bằng độ nhạy, false positives và alert fatigue.
5. Phân biệt nhu cầu giám sát SQLi, NoSQL/operator injection, OS command, LDAP/XPath, SSTI, XSS, XXE, header/CRLF, path traversal và prompt injection.
6. Kết hợp tín hiệu **WAF, application, DB, egress và identity** để nâng chất lượng phát hiện, nhưng không biến phát hiện thành biện pháp phòng ngừa duy nhất.
7. Viết detection rules/queries có kiểm soát cardinality, chi phí xử lý, rate và cửa sổ thời gian; biết giới hạn của threshold so với baseline.
8. Vận hành quy trình **triage → xác minh → containment → remediation → hồi phục → retrospective**, có định nghĩa thời điểm escalation và ownership.
9. Kiểm thử pipeline cảnh báo bằng traffic tổng hợp, attack simulations được phép và kiểm tra end-to-end từ event tới notification.
10. Đo coverage, false-positive rate, missed events, detection latency, notification delivery và hiệu quả remediation bằng dữ liệu có thể kiểm toán.

Bài **Injection attempt alert** thuộc chương **Monitoring** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tập trung vào injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hay cú pháp thực thi; các trường hợp gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng phương pháp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Ở đây, trọng tâm không phải viết thêm một cơ chế escape mà là **phát hiện, đánh giá, cảnh báo và phản ứng** khi có dấu hiệu ranh giới dữ liệu/cú pháp bị tấn công.

## 1. Cảnh báo injection attempt là gì?

Một **injection attempt alert** là thông báo có thể hành động được, được tạo từ **một hoặc nhiều tín hiệu** cho thấy ai đó hoặc một luồng tự động có thể đang cố đưa dữ liệu vào vị trí được diễn giải như cú pháp, lệnh hoặc chỉ thị có tác dụng ngoài quyền.

Ví dụ ứng dụng có endpoint tìm kiếm:

~~~text
GET /api/products?search=...
~~~

Một request có giá trị tìm kiếm bất thường không tự chứng minh SQL injection. Có thể là tên sản phẩm hợp lệ, lỗi client, fuzz test được phép hoặc một hành vi probing. Nếu WAF gắn cờ, ứng dụng từ chối vì schema, và DB ghi lỗi parser tương quan cùng request, **độ tin cậy tăng**, nhưng vẫn phải xác minh trước khi tuyên bố hệ thống bị khai thác.

### Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Có được kết luận “đã bị compromise”? |
|---|---|---|
| **Suspicious input** | Giá trị có đặc tính bất thường | Không |
| **Injection attempt signal** | Rule/sensor phát hiện một mẫu có thể liên quan injection | Không |
| **Blocked request** | Một lớp kiểm soát từ chối request hoặc hành động | Không, kể cả khi action được ghi “blocked” |
| **Injection attempt alert** | Tín hiệu/correlation vượt điều kiện thông báo | Không tự động |
| **Confirmed vulnerability** | Đã có bằng chứng dữ liệu vượt ranh giới cú pháp nguy hiểm | Không nhất thiết đã có compromise |
| **Confirmed exploitation** | Có bằng chứng exploit gây hiệu ứng trái phép | Có thể là sự cố, đánh giá theo tác động |
| **Security incident** | Sự kiện được quy trình ứng cứu phân loại là sự cố | Dựa bằng chứng, phạm vi và policy tổ chức |

**Nguyên tắc cốt lõi:** alert là **dữ kiện hỗ trợ điều tra**, không phải bản án. Việc một mẫu giống payload injection có mặt trong logs không chứng minh nó được thực thi; ngược lại, không có alert không chứng minh mọi ranh giới an toàn.

## 2. Vì sao cần monitoring nếu đã parameterize và output-encode?

Kiểm soát phòng ngừa vẫn là tuyến chính: SQL bind parameters, command arguments có cấu trúc, schema validation, output encoding, safe DOM sinks, policy authorization. Monitoring đóng vai trò bổ sung:

- Phát hiện **thăm dò** vào endpoint nhạy cảm trước khi có sự cố.
- Phát hiện **kiểm soát bảo vệ bị bypass** hoặc regression sau deploy.
- Phát hiện **biểu hiện phía sau** như lỗi query parser, truy cập bất thường, egress hoặc workload tăng.
- Ghi nhận **attempt bị chặn** để đội ứng cứu thấy mức độ bị nhắm mục tiêu.
- Hỗ trợ đánh giá **đường đi request, scope tenant, principal, rule version** khi điều tra.
- Đo tính hiệu quả của WAF/rules/sanitizer và giảm nhiễu qua feedback.

Monitoring **không** sửa được lỗi nối dữ liệu vào SQL string, `innerHTML`, shell command hay prompt điều khiển tool. Nếu ứng dụng phụ thuộc cảnh báo để ngăn exploit, một request thành công trước khi nhân viên xem alert vẫn có thể gây hậu quả.

## 3. Cảnh báo phải gắn với mục tiêu vận hành

Một đội nhỏ không thể xử lý mọi request có dấu nháy hoặc từ khóa giống SQL. Trước khi viết rule, xác định:

1. **Asset nào cần bảo vệ?** Billing, login, admin, PII search, file export, AI tool executor, secrets?
2. **Threat boundary nào?** HTTP → SQL, JSON → NoSQL, input → OS command, template → HTML/JS, untrusted document → LLM tool instructions?
3. **Tín hiệu khả dụng?** WAF actions, application rejection reasons, DB exception codes, query builder guard failures, egress events?
4. **Khả năng hành động?** Chặn IP/session, bảo vệ principal, rollback release, isolate worker, kiểm truy vấn cụ thể, tăng rate limit?
5. **Mức độ phản ứng mong muốn?** Event lưu để phân tích, ticket vào giờ hành chính, cảnh báo trực on-call, hay incident escalation?

Một alert tốt trả lời được: **điều gì đáng lo, xảy ra ở đâu, tại sao được gắn cờ, ảnh hưởng có thể là gì, ai cần làm gì tiếp và bằng chứng dẫn tới kết luận**.

## 4. Kiến trúc detection pipeline

~~~mermaid
flowchart TD
    A["Edge/WAF + API gateway"] --> E["Event ingestion"]
    B["Application validation / authz"] --> E
    C["Parser/DB/worker errors"] --> E
    D["Identity/egress/AI tool controls"] --> E
    E --> F["Schema validation + privacy minimization"]
    F --> G["Deduplicate + normalize + enrich"]
    G --> H["Rules + aggregation + correlation"]
    H --> I{"Severity + confidence + dedup"}
    I -->|Low| J["Searchable security telemetry"]
    I -->|Medium| K["Ticket / analyst queue"]
    I -->|High| L["On-call notification"]
    L --> M["Triage + scope + containment"]
    K --> M
    M --> N["Outcome feedback / tuning"]
    N --> H
~~~

Các telemetry sources không nhất thiết phải gửi raw payload. Một sensor tại application boundary có thể gửi `rule_id`, `sink_kind`, `validation_reason` và **metadata đã giới hạn** để correlation hoạt động mà ít xâm phạm riêng tư hơn.

## 5. Trust boundary và vị trí đặt sensor

| Lớp | Điều có thể quan sát | Hạn chế |
|---|---|---|
| CDN/WAF | Request path, HTTP metadata, rule match, action | Không thấy đầy đủ body sau các transforms/app semantics |
| API gateway | Route, authentication state, rate/size rejects | Không biết parser đích nếu không có context |
| Application validator | Schema/type failures, rejected field, policy | Input lỗi có thể là bug client hoặc fuzz test |
| SQL/ORM boundary | Bind usage telemetry, query exception class, duration | Raw SQL/error logs có thể lộ schema và dữ liệu |
| NoSQL/search backend | Operator/query parse errors, denial, scan/load | Không có đủ user context nếu thiếu trace |
| Template/HTML renderer | Unsafe sink guard, sanitizer rejects | Không phải mọi XSS đều tạo error |
| Worker/OS execution | Rejected args, process spawn policy, exit/timeout | Một lỗi process không nhất thiết là injection |
| Network egress/DNS | Kết nối tới destination ngoài expected policy | Cần phân biệt legitimate integration |
| LLM/tool gateway | Prompt-policy conflict, tool proposal denied, tool authorization | Prompt injection có tín hiệu không chắc chắn; không coi model classifier là bằng chứng |

**Đặt sensor ở nhiều chỗ nhưng không thu mọi thứ.** Mỗi lớp cần mục đích, schema và retention rõ. Một số boundary (ví dụ SQL parameterization) nên dùng **design-time tests và instrumentation có cấu trúc**, không phải log raw statements chứa customer data.

## 6. Tín hiệu không đồng nghĩa attack

Ví dụ các text hợp lệ có thể chứa:

~~~text
O'Neil
SELECT * FROM projects (ghi chú kỹ thuật)
<script> trong tài liệu đào tạo
{{ customer.name }} trong tài liệu template
../../ trong một hướng dẫn về file paths
~~~

Một WAF regex thô có thể gắn cờ các giá trị đó. Nếu một ứng dụng tài liệu kỹ thuật, editor, search hay learning platform thường xuyên chứa code snippets, việc gắn cờ mọi chữ `SELECT`, `<script>` hoặc dấu `'` sẽ có **false-positive rate rất cao**.

### Bằng chứng mạnh hơn đơn thuần là payload pattern

- Input bất thường xuất hiện tại **endpoint có nguy cơ** và trường dữ liệu mà syntax injection có thể xảy ra.
- Application phát hiện **attempt vượt một allowlist đã xác định** hoặc trộn raw data vào cấu trúc query bị cấm.
- Cùng `trace_id` có **SQL/NoSQL/parser error** liên quan, đặc biệt sau thay đổi input hoặc deploy.
- Nhiều biến thể gửi liên tiếp tới cùng route, host hoặc tenant cùng pattern response.
- Có **hành động trái quyền** hoặc downstream side effect phù hợp với hypothesis.

Thực hiện **correlation và scoping** trước khi tạo alert ưu tiên cao; đừng chỉ nhìn một chuỗi ký tự.

## 7. Khung phân loại tín hiệu theo injection family

| Family | Signals có ích | Điều không nên suy ra |
|---|---|---|
| SQL injection | DB syntax errors tăng theo route, prohibited dynamic SQL builder, WAF match + DB anomaly | Chỉ có quote không phải SQLi |
| NoSQL injection | Typed filter rejects, operators ngoài schema, query shape anomaly | Một JSON object bất kỳ không phải NoSQLi |
| OS command / argument injection | Command policy reject, shell usage ở code path nhạy cảm, CLI exit/usage anomaly | CLI exit code không chứng minh command injection |
| LDAP/XPath | Filter/query parse failures, validation mismatch, authorization anomaly | Regex trúng dấu ngoặc chưa đủ |
| SSTI/expression | Template parse/evaluate failures theo user-controlled content, dynamic template source use | Tên biến `{{...}}` trong tài liệu có thể hợp lệ |
| XSS/HTML injection | WAF matches, unsafe DOM sink telemetry, sanitizer reject, CSP violation | Payload bị lưu không chứng minh đã thực thi |
| XXE/XML | DOCTYPE/entity policy reject, external entity resolution attempted/blocked, unusual egress | XML parse error có thể là dữ liệu lỗi |
| CRLF/header | Header builder reject, response header anomaly, newline validation failure | Newline trong bình luận có thể hợp lệ |
| Path/file | Path/asset ID validation, suspicious normalization, unauthorized lookup | `..` trong docs chưa phải exploit |
| GraphQL/JSON | Parser/validation/complexity rejects, operator/field anomalies | Một query phức tạp chưa chắc injection |
| Prompt injection | Untrusted-content instruction attempts, tool policy denial, unexpected tool-action proposals | “Ignore previous” trong quote không chứng minh LLM đã nghe theo |

Bảng là **khung detection**, không phải hướng dẫn xác định chắc chắn tấn công. Sensor cần được hiệu chỉnh cho endpoint, schema, parser và loại dữ liệu thực tế.

## 8. Phân biệt các kết quả của một attempt

Một request có thể:

1. Bị WAF từ chối **trước ứng dụng**.
2. Đi qua WAF nhưng bị application schema từ chối.
3. Qua validation, đến query builder, nhưng bị **guard** chặn.
4. Đến DB như một **bound value** và không thay đổi query grammar.
5. Đến DB qua raw string concatenation và tạo parser error.
6. Trở thành cú pháp có tác dụng, nhưng vẫn bị authorization/data constraints chặn.
7. Thành công gây đọc/ghi/execute ngoài quyền.

Alert nên mô tả **observed outcome** như `blocked_at_waf`, `rejected_by_schema`, `parser_error`, `allowed`, `unknown`, kèm mức độ tin cậy. Không gộp toàn bộ thành một nhãn `compromised`. Nếu một sensor báo `blocked`, điều đó chỉ nói về **hành động của sensor ấy**; phải xem các đường khác hoặc retry events để biết rộng hơn.

## 9. Sự kiện cấu trúc tối thiểu

Ví dụ một event JSON cho một signal, **không chứa raw payload**:

~~~json
{
  "timestamp": "2026-11-30T08:00:00Z",
  "event_type": "security.injection_signal",
  "schema_version": 1,
  "service": "customer-api",
  "environment": "production",
  "route_template": "/api/customers/{id}/search",
  "method": "POST",
  "sink_kind": "sql_query",
  "signal_type": "query_parser_error_correlated",
  "rule_id": "INJ-SQL-014",
  "rule_version": 3,
  "confidence": "medium",
  "sensor_outcome": "observed",
  "response_status": 400,
  "request_id": "req-7c28",
  "trace_id": "trace-f10a",
  "principal_pseudonym": "user-hmac-ref",
  "tenant_pseudonym": "tenant-hmac-ref",
  "source_network_class": "external",
  "release": "customer-api-2026.11.30",
  "redaction_profile": "security-minimal-v2"
}
~~~

Đây là **schema tham khảo**, không phải một sự kiện có thật. `principal_pseudonym` phải được tạo từ phương án pseudonymization có quyền quản trị khóa/thời hạn retention phù hợp; đừng coi chuỗi hash thông thường là vô danh tuyệt đối.

### Vì sao chọn route template?

Ghi `/api/customers/{id}/search` thay vì nguyên raw URL gồm tên khách, token, email hoặc ID giúp:

- Giảm PII trong logs/metrics.
- Giảm cardinality.
- Aggregation ổn định qua nhiều IDs.
- Phân tích được endpoint nào bị nhắm mục tiêu.

Nếu cần raw request để điều tra được phép, phải có **quy trình forensic collection riêng, có quyền truy cập/retention/redaction nghiêm ngặt**, chứ không để tất cả debug logs tự sao chép bodies vào SIEM.

## 10. Trường bắt buộc, tùy chọn và tính nhất quán của event

| Nhóm | Trường gợi ý | Chú ý |
|---|---|---|
| Identity | event ID, timestamp, producer/service, environment | Timestamp UTC và clock sync |
| Request context | request ID, trace ID, route template, method | Không dùng raw path làm metric label |
| Actor | principal/tenant pseudonym, auth state, source class | Cấm giả định X-Forwarded-For không đáng tin |
| Detection | signal type, rule ID/version, policy ID/version | Machine-readable và bounded values |
| Location | sink kind, operation name, field category | Không ghi raw field contents |
| Outcome | blocked/rejected/observed/allowed/unknown | Tránh “prevented” nếu không chắc |
| Severity inputs | confidence, asset criticality, endpoint sensitivity | Severity của incident có thể khác severity event |
| Runtime | release, deployment region, status, error category | Không lấy stacktrace làm dimension |
| Privacy | redaction profile, sampling/retention class | Payload và secrets phải được loại |
| Correlation | trace/span IDs, dedup key, correlation window | Đảm bảo format/version ổn định |

Chỉ các trường hữu ích mới được thu; schema càng lớn không tự tốt hơn. Với các nhóm optional, xác định rõ `null`, missing và `unknown` khác nhau thế nào để không khiến rule diễn giải sai.

## 11. Event là dữ liệu không tin cậy: log injection và an toàn của monitoring

Hệ thống theo dõi cũng có **input và output sinks**. Một attacker có thể cố gửi nội dung làm:

- Vỡ record logs qua ký tự xuống dòng nếu logs được nối thủ công.
- Tạo chuỗi giống lệnh, HTML hoặc JSON khiến dashboard SOC diễn giải sai.
- Gây rất nhiều log entries, labels hoặc tags làm **tăng chi phí** storage/index.
- Đẩy secrets/tokens vào một event rồi chờ chúng bị copy qua chat, ticket hoặc alert email.
- Làm quy tắc alert chạy regex rất tốn CPU trên dữ liệu dài nếu detector không giới hạn input.

### Logger đúng nguyên tắc

~~~javascript
// Logger được giả định hỗ trợ structured fields.
securityLogger.warn({
  event_type: "security.injection_signal",
  rule_id: "INJ-VAL-001",
  route_template: "/api/search",
  field_category: "search_parameter",
  signal_type: "unexpected_input_shape",
  request_id: req.id
});
~~~

Không nên:

~~~javascript
// SAI: raw payload và chuỗi gắn trực tiếp vào log.
console.warn(
  "Attack from " + req.ip + ": " + req.body.search
);
~~~

Structured logging **không mặc nhiên xóa PII**. Trước khi log, phải chọn fields, giới hạn length, tránh raw request body, dùng trusted JSON serialization và đảm bảo UI hiển thị log bằng safe text sinks. Event bus và SIEM ingestion phải áp dụng size quotas để log flooding không trở thành DoS thứ cấp.

## 12. Định danh nguồn: principal, IP, session, tenant và proxy trust

Một cảnh báo có thể tổng hợp theo:

- `principal_pseudonym`: user hoặc API key đã xác thực.
- `tenant_pseudonym`: scope của tài khoản tổ chức.
- `session_pseudonym`: phiên đã xác thực nếu hợp lệ.
- `source_ip` hoặc network bucket nếu chính sách privacy cho phép.
- `route_template`, `service`, `rule_id` và `sink_kind`.

**Không một định danh nào hoàn hảo.** NAT/proxy/VPN có nhiều users chung IP; attacker có thể chuyển IP hoặc tạo account mới; tenant hợp lệ có thể có load testing được phép.

### Cảnh giác header do client kiểm soát

Một API không nên tự lấy:

~~~javascript
// SAI nếu không có trusted proxy configuration.
const source = req.headers["x-forwarded-for"];
~~~

rồi xem đó là IP đã xác minh. Header có thể do client tự gửi. Ingress phải cấu hình **trusted proxies** và chính sách parsing proxy chain. Không hiển thị raw IP trong alert hàng loạt nếu không cần; với điều tra chính thức, lưu trong hệ thống giới hạn quyền và retention thích hợp.

## 13. Trace/request correlation giữa WAF, ứng dụng và database

Để phân biệt cùng một request bị WAF chặn với request đã tới DB, cần liên kết sự kiện:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge/WAF
    participant A as Application
    participant D as Database
    participant S as Security pipeline
    C->>E: POST /api/search
    E->>S: WAF rule signal + edge request ID
    E->>A: Request được cho qua
    A->>S: Validation result + request/trace ID
    A->>D: Parameterized query
    D-->>A: Query result/error category
    A->>S: DB category + trace ID
    S->>S: Correlate events in time window
~~~

Nếu WAF **chặn** request thì bình thường sẽ không có event từ application cho cùng request; điều này không phải lỗi logging. Nếu WAF cho qua thì có thể có nhiều events cùng trace. Cần xác định `edge_request_id` và `app_request_id` được ánh xạ như thế nào.

### Bảo đảm ID không thành nguồn injection

Request ID từ upstream/client phải được kiểm **format/length** hoặc được server tạo lại; không tin `X-Request-ID` tùy ý để làm path, query, metric label hoặc command argument.

### Khi DB không có trace ID

Nhiều DB drivers không gắn sẵn request ID vào error. Application có thể ghi một event **được rút gọn** khi bắt DB exception, gắn `trace_id` đang hoạt động và phân loại bằng **mã lỗi/class**, không nhét raw query hoặc customer text vào log.

## 14. Data minimization và bảo vệ bằng chứng

Một attempt có thể chứa passwords, emails, access tokens, cookie values, số tài khoản hoặc dữ liệu nhạy cảm trong body. Nếu log toàn bộ để “dễ điều tra”, security monitoring trở thành **kho dữ liệu rủi ro cao**.

### Mặc định nên log

| Nên giữ | Tránh mặc định |
|---|---|
| Rule/signal ID/version | Raw HTTP body, raw passwords |
| Route template, method, service | Full URL có query secrets |
| Auth state, pseudonymous IDs | Session tokens, API keys, cookies |
| Field category/schema error | Raw field content |
| Size bucket/length bucket | Original payload liên tục |
| HTTP status class, error category | Full stack trace/query text |
| Block/allow decision | Raw HTML, prompt hoặc model context nhạy cảm |
| Trace ID, bounded correlation key | Infinite-cardinality labels |

### Khi thật sự cần forensic payload

Có thể thiết kế một **controlled escalation workflow**: chỉ các nhân sự được phân quyền mới thu đúng request/slice dữ liệu cần thiết theo quy định; dữ liệu được mã hóa, giới hạn retention, audit access và có redaction. Không cho rule tự động đăng payload thô lên các kênh chat/ticket rộng.

**Hash không đồng nghĩa ẩn danh.** Hash một payload ít entropy có thể bị đoán bằng dictionary; nếu dùng fingerprint để correlation, cân nhắc HMAC với khóa được bảo vệ và retention/rotation rõ, đồng thời không dùng HMAC fingerprint làm nguồn kết luận khai thác.

## 15. Quyền truy cập vào SIEM, dashboards và notification channels

Alert metadata có thể tiết lộ endpoint nội bộ, route nhạy cảm, IP, user/tenant associations hoặc tình trạng hệ thống. Áp dụng:

1. **RBAC/ABAC** cho SIEM, log index và saved searches.
2. Tách quyền analyst, on-call, incident commander và audit.
3. Không gửi đầy đủ event vào email/chat công khai; notification chỉ gồm summary + liên kết đến công cụ có auth.
4. Có retention policy và deletion/hold process theo quy định.
5. Mã hóa khi truyền và khi lưu; audit truy cập log nhạy cảm.
6. Không đẩy event payload vào LLM tóm tắt tự động mà thiếu policy dữ liệu.
7. Bảo vệ secret của SIEM collector, webhook receivers và paging integration.

Một quy tắc detection tốt nhưng notification bị lộ secrets sẽ gây một vấn đề an toàn mới, độc lập với injection ban đầu.

## 16. Mức tin cậy, mức nghiêm trọng và mức ưu tiên không phải một

Ba khái niệm:

- **Confidence:** tín hiệu có khả năng đại diện một attempt thật đến đâu? Regex trên dấu nháy thường thấp; một guard chặn raw query structure change có thể cao hơn.
- **Severity/impact potential:** nếu thành công, asset có thể bị ảnh hưởng nặng tới đâu? Export PII khác một trang giới thiệu công khai.
- **Priority:** đội vận hành nên phản ứng khi nào, có xét blast radius, số lượng, tình trạng bảo vệ và khả năng escalation.

| Tình huống | Confidence | Potential impact | Hướng xử lý |
|---|---|---|---|
| Một WAF signature match trong blog post kỹ thuật | Thấp | Thấp | Lưu thống kê |
| Nhiều schema rejects trên admin export từ cùng account | Trung bình | Cao | Ticket ưu tiên, triage actor |
| Unsafe query-builder guard chặn raw structure change | Cao | Cao | Báo security owner |
| DB permission anomaly trùng request đáng ngờ và data volume bất thường | Cao hơn sau correlation | Rất cao | Điều tra khẩn cấp/incident process |
| Prompt detector cảnh báo câu được trích dẫn trong tài liệu | Thấp | Tùy tool exposure | Chưa kết luận, review context |

Đây là **ví dụ định tính**. Không biến mọi trường hợp cùng điểm số thành kết luận khai thác tự động. Event và alert phải ghi **lý do/đường dẫn bằng chứng quan sát được**.

## 17. Một mô hình scoring có thể giải thích

Có thể bắt đầu với scoring tuyến tính **minh họa**:

~~~text
priority_score =
  signal_strength
  + repeat_behavior_bonus
  + sensitive_asset_bonus
  + correlated_downstream_anomaly_bonus
  - known_benign_context_adjustment
~~~

| Thành phần | Điểm minh họa |
|---|---:|
| Một WAF signature match đơn độc | +1 |
| Schema reject ở endpoint nhạy cảm | +2 |
| Nhiều biến thể lặp trong 5 phút | +2 |
| Endpoint xử lý PII hoặc privileged tool | +3 |
| Downstream parser anomaly trùng trace | +4 |
| Traffic từ test environment đã được xác minh | -3 |

Ngưỡng minh họa:

~~~text
0–2: lưu để phân tích
3–5: hàng đợi analyst
6–8: security investigation
>=9: cân nhắc on-call escalation
~~~

Điểm số chỉ giúp **triage**, không chứng minh compromise. Thử với dữ liệu có nhãn benign/suspicious/confirmed của chính hệ thống. Một tín hiệu thực sự critical có thể cần escalation bất kể tổng điểm; ngược lại scanner nội bộ được ủy quyền cần suppression có kiểm toán.

## 18. Rule một event và rule theo chuỗi

**Single-event rule** thích hợp khi tín hiệu mạnh và tác động tiềm năng cao:

- Query-builder guard phát hiện user input đi vào dynamic SQL structure không cho phép.
- Tool-action authorization layer chặn yêu cầu truy xuất secret ngoài quyền.
- OS process policy phát hiện executable ngoài allowlist ở một service nhạy cảm.

**Sequence/aggregation rule** phù hợp khi từng event riêng lẻ rất nhiễu:

- Nhiều input schema rejects ở cùng endpoint.
- Nhiều WAF signatures/field variations liên tục từ một actor.
- Parse/validation errors tăng đột biến sau deployment.
- Một chuỗi probing, sau đó xuất hiện DB error, abnormal rows hoặc egress.

### Cảnh giác với traffic hợp lệ

Một release frontend có bug có thể tạo hàng nghìn JSON requests sai kiểu: đây là **reliability issue**, không nhất thiết attack. Correlation nên xét:

- Lỗi xuất hiện ngay sau deploy trên mọi clients hay tập trung vào vài accounts?
- Có cùng `client_version`, route hoặc user agent?
- Có bất thường authz, endpoint nhạy cảm, resource load, egress hoặc data access không?
- Có dấu hiệu input variability/search across paths điển hình của probing không?

Tách **security signal** khỏi **application health signal** khi bằng chứng chưa đủ.

## 19. Ngưỡng cố định, baseline và tỷ lệ bất thường

Một rule đơn giản:

~~~text
20+ security.injection_signal events
for same principal + route + signal category
within 5 minutes
=> create an investigation alert.
~~~

Ngưỡng trên chỉ là **ví dụ**, không phải industry standard. Threshold dễ hiểu nhưng có thể bỏ qua nguồn gửi chậm (*low-and-slow*) hoặc tạo nhiều false positives trên service rất lớn.

Theo dõi:

- Signal count/rate trên tổng requests.
- Schema reject rate theo route/client version, trước và sau deploy.
- Proportion `blocked`, `allowed`, `unknown`.
- DB/parser error rates gắn release và route.
- Phân bố theo principal/tenant tier khi bảo đảm privacy.
- Tỷ lệ events trùng sensor/trace để tránh đếm quá mức.

**Tỷ lệ với mẫu số quá nhỏ dễ gây nhầm:** 1 lỗi/2 requests là 50%, không tương đương 5.000 lỗi/10.000 requests. Dùng minimum-volume guard, rolling windows, so sánh cùng giờ/ngày và kiến thức nghiệp vụ.

Để phát hiện *low-and-slow*, dùng cửa sổ dài hơn hoặc aggregated state; không giữ payload thô không thời hạn chỉ để làm baseline.

## 20. Deduplication, grouping và tránh alert storms

Một request có thể tạo nhiều events:

~~~text
Request
 -> edge WAF rule match
 -> app schema reject
 -> security policy reject
 -> structured error event
~~~

Để tránh bốn notifications cho cùng attempt:

1. **Event-level idempotency:** event ID và loại bỏ duplicate delivery từ bus.
2. **Request-level correlation:** gom nhiều sensor signals theo trusted request/trace IDs.
3. **Alert-level grouping:** gộp theo service, route, rule family, actor và time window.
4. **Suppression có TTL:** tránh notification storm nhưng vẫn đếm số occurrences và mức độ tăng.
5. **Re-escalation:** nếu hậu quả chuyển từ blocked sang possible impact, không để suppression cũ che giấu.
6. **Backpressure:** bounded ingestion queues, rate limits và dropped-events metrics.

Ví dụ dedup key:

~~~text
environment | service | rule_family | route_template
            | actor_bucket | window_start
~~~

Không dùng raw query string, raw payload hoặc user-declared IP làm key đáng tin. Không gộp những incidents khác nhau chỉ vì cùng endpoint: cần giới hạn window và giữ khả năng tách theo actor/threat scenario.

## 21. Event contract: enum, schema version và độ dài trường

Nếu mọi service tự viết một string `"SQL injection detected"`, hệ thống khó tổng hợp, dịch nghĩa và đánh giá rule. Hãy có một event contract machine-readable với:

~~~yaml
event_type: security.injection_signal
schema_version: 1
required:
  - event_id
  - timestamp
  - service
  - environment
  - route_template
  - signal_type
  - rule_id
  - sensor_outcome
  - confidence
allowed_sink_kinds:
  - sql_query
  - nosql_filter
  - os_command
  - html_dom
  - url_navigation
  - xml_parser
  - template_expression
  - llm_tool_boundary
  - unknown
allowed_outcomes:
  - blocked
  - rejected
  - observed
  - allowed
  - unknown
~~~

Đây là **phác thảo contract YAML**, không phải JSON Schema hoặc cấu hình mặc định của SIEM. Một schema thực cần quy định các trường, kiểu dữ liệu, maximum length, strict enums, version compatibility, timestamps và chính sách loại bỏ fields thừa.

### Cấm high-cardinality labels

`route_template` phải đến từ **router metadata được biết trước**, không lấy `req.originalUrl` nếu URL chứa IDs/query. Rule names, sink categories và outcomes nên là **enum/bounded dimensions**. Không sử dụng raw stack traces, session IDs hay input strings làm Prometheus labels.

## 22. Node.js: helper phát security event có giới hạn và pseudonym

Ví dụ service có `securityLogger` với structured logs, và principal đã được xác thực. Có thể tạo một helper chỉ nhận **trusted metadata**, không nhận payload:

~~~javascript
import crypto from "node:crypto";

const SINKS = new Set([
  "sql_query", "nosql_filter", "os_command",
  "html_dom", "url_navigation", "xml_parser",
  "template_expression", "llm_tool_boundary", "unknown"
]);
const OUTCOMES = new Set([
  "blocked", "rejected", "observed", "allowed", "unknown"
]);
const CONFIDENCE = new Set(["low", "medium", "high"]);

function pseudonymize(value, key) {
  if (value === undefined || value === null) return null;
  // key được quản lý bởi secret manager, KHÔNG hard-code.
  return crypto
    .createHmac("sha256", key)
    .update(String(value), "utf8")
    .digest("hex")
    .slice(0, 24);
}

function securitySignal(ctx, signal) {
  if (!SINKS.has(signal.sinkKind) ||
      !OUTCOMES.has(signal.outcome) ||
      !CONFIDENCE.has(signal.confidence) ||
      !/^INJ-[A-Z0-9-]{3,40}$/.test(signal.ruleId)) {
    throw new TypeError("Invalid security event metadata");
  }

  // routeTemplate do server router xác định, không từ req.originalUrl.
  if (typeof ctx.routeTemplate !== "string" ||
      ctx.routeTemplate.length > 128) {
    throw new TypeError("Missing trusted route template");
  }

  return Object.freeze({
    event_id: crypto.randomUUID(),
    timestamp: new Date().toISOString(),
    event_type: "security.injection_signal",
    schema_version: 1,
    service: ctx.service,
    environment: ctx.environment,
    route_template: ctx.routeTemplate,
    request_id: ctx.requestId,
    trace_id: ctx.traceId,
    sink_kind: signal.sinkKind,
    rule_id: signal.ruleId,
    signal_type: signal.signalType,
    sensor_outcome: signal.outcome,
    confidence: signal.confidence,
    principal_pseudonym: pseudonymize(ctx.principalId, ctx.hmacKey),
    tenant_pseudonym: pseudonymize(ctx.tenantId, ctx.hmacKey)
  });
}

function recordSecuritySignal(ctx, signal, securityLogger) {
  const event = securitySignal(ctx, signal);
  securityLogger.warn(event);
  return event.event_id;
}
~~~

**Giới hạn của ví dụ:** đây là **helper minh họa**, chưa phải thư viện production-complete. `ctx.service`, `ctx.environment`, `requestId`, `traceId` và `signalType` phải được **type/length/allowlist validate ở event ingestion**, hoặc validate bổ sung trong helper nếu nhận từ lớp không đáng tin. `ctx.hmacKey` phải là bytes đủ entropy từ secret manager; khóa trống/undefined phải bị cấm tại bootstrap. Không dùng pseudonym như security principal để cấp quyền, vì nó chỉ phục vụ correlation.

### Gọi ở boundary có lý do rõ

~~~javascript
// Một schema validator đã xác định số token vượt giới hạn.
recordSecuritySignal({
  service: "customer-api",
  environment: "production",
  routeTemplate: "/api/search",
  principalId: req.auth?.userId,
  tenantId: req.auth?.tenantId,
  requestId: req.id,
  traceId: req.traceId,
  hmacKey: securityHmacKey
}, {
  sinkKind: "unknown",
  ruleId: "INJ-VAL-001",
  signalType: "unexpected_input_shape",
  outcome: "rejected",
  confidence: "low"
}, securityLogger);
~~~

Giá trị sai kiểu không đồng nghĩa injection; vì thế `confidence: "low"` là phù hợp cho event đơn lẻ. Chỉ phát event theo **policy có chủ đích** (ví dụ field đặc biệt, repeated anomaly hoặc suspicious structure), không phát security alert cho mọi lỗi validation thông thường.

## 23. SQL injection: tín hiệu tại application và database

### Đâu là dấu hiệu có giá trị?

- Một code path vốn dùng parameter binding nhưng đột nhiên tạo **dynamic SQL source** từ input.
- SQL syntax errors tăng đột biến ở route mà không có thay đổi migration rõ ràng.
- DB query shape hoặc permission usage đổi bất thường sau input về sort/filter.
- Query failures/traces tương quan với nhiều requests có input variations.
- Bất thường **rows returned, error rates, latency, scan volume** trong những operations quan trọng.

### Không log raw SQL chứa dữ liệu bí mật

~~~javascript
try {
  return await db.query(
    "SELECT id FROM invoices " +
    "WHERE tenant_id = $1 AND number = $2",
    [ctx.auth.tenantId, input.invoiceNumber]
  );
} catch (error) {
  const category = classifyDbError(error); // Mã lỗi allowlisted.
  metrics.dbErrors.inc({
    service: "billing-api",
    operation: "lookup-invoice",
    category
  });
  // Log category + trace ID, KHÔNG log SQL params.
  throw new Error("Database operation failed");
}
~~~

`classifyDbError` và `metrics.dbErrors.inc` là **interfaces giả định**. Dữ liệu `error.message` có thể chứa SQL fragments/values/paths; không truyền nguyên vào event hoặc response. Error classifier phải có category `unknown` fallback và được kiểm với driver/version.

**Đặc biệt:** DB syntax error là **tín hiệu hỗ trợ**, không phải bằng chứng SQLi. Một ứng dụng parameterized vẫn có thể gặp lỗi syntax do query code hoặc deploy. Ngược lại, SQL injection thành công có thể không sinh bất kỳ syntax error nào.

## 24. SQLi rule: correlation giữa lỗi parser và request context

Một detection hypothesis:

~~~text
Tăng mạnh DB parser error category trong operation "customer-search",
cùng route/app release, kèm các WAF/schema signals từ một actor,
trong một cửa sổ thời gian ngắn.
~~~

Các bước xác minh:

1. Kiểm lỗi xuất hiện với **một actor** hay mọi clients của release mới.
2. Kiểm query builder và prepared statement usage ở operation đó.
3. Correlate `trace_id`, error category và WAF rule IDs.
4. Kiểm data-access scope: tenant/role có bị ảnh hưởng không?
5. Xem metrics DB rows/latency/CPU/egress trong thời gian tương ứng.
6. Nếu có dấu hiệu impact, nâng severity và thực hiện incident process.

**Không suy diễn từ regex:** một chuỗi `SELECT` trong field mô tả của learning platform có thể hoàn toàn hợp lệ. Từ khóa này chỉ có giá trị khi xác định nó có cơ hội **đi vào SQL grammar** thay vì bind value.

## 25. XSS/HTML injection: theo dõi unsafe sinks và CSP

### Tín hiệu gần boundary

- Template engine hoặc HTML sanitizer từ chối một **HTML fragment** ngoài allowlist.
- Client instrumentation phát hiện một legacy path gọi `innerHTML` với data đáng lẽ là plain text (instrumentation có giới hạn để tránh thu data).
- CSP báo một script/resource violation khi policy được áp dụng đúng.
- Stored content ở một view có markup structure bất ngờ sau thay đổi renderer.
- Các request lặp lại chứa markup-like values tới field vốn chỉ là enum/ID.

### CSP violation reports không đồng nghĩa exploit

CSP reports có thể đến từ browser extensions, blocked third-party scripts, policy misconfiguration hoặc hành vi hợp lệ của client/browser. Khi triển khai CSP reporting:

1. Chỉ thu **metadata phù hợp**, không mặc định thu toàn URL, referrer và script sample chứa PII.
2. Áp dụng endpoint rate/size limits, vì reports cũng là input không tin cậy.
3. Group theo `effective-directive`, policy version, route template, browser family khi cần.
4. Xác minh behavior trên browser hỗ trợ; đừng chỉ dựa vào raw report count.
5. Không copy `script-sample` vào alert/chat công khai.

Một report có thể là bằng chứng một hành động **bị chính sách chặn**, nhưng không chứng minh nguyên nhân là user injection và không đảm bảo mọi XSS đã bị ngăn.

## 26. NoSQL, GraphQL và JSON: phát hiện khác biệt giữa data và query structure

Một endpoint nhận typed JSON filters có thể bị thử bằng một object không đúng schema:

~~~json
{
  "filter": {
    "status": {
      "$ne": "approved"
    }
  }
}
~~~

Đây là **fixture phòng vệ** cho một API mà `status` phải là enum string. Không phải mọi object có key bắt đầu `$` đều là một cuộc tấn công: trong một tài liệu NoSQL hoặc DSL hợp lệ, chúng có thể chỉ là văn bản. Nhưng tại API field được định nghĩa là **string enum**, object mang operator nên bị từ chối.

### Đặt sensor đúng nơi

~~~javascript
const ALLOWED_STATUSES = new Set([
  "draft", "approved", "archived"
]);

function parseStatusFilter(raw) {
  if (typeof raw !== "string" ||
      !ALLOWED_STATUSES.has(raw)) {
    throw new TypeError("Invalid status");
  }
  return raw;
}

// Trong request handler đã có authentication:
try {
  status = parseStatusFilter(req.body?.filter?.status);
} catch {
  // Normal validation reject; event security tùy policy/correlation.
  return res.status(400).json({ error: "INVALID_FILTER" });
}
~~~

Với GraphQL, các signals có thể gồm **unknown fields**, rejected operations, query complexity/alias limits, unauthorized object/field access hoặc persisted-operation registry misses. Chúng phản ánh **query abuse hoặc policy violations**, không phải tất cả đều là injection. Hãy gắn `signal_type` chính xác thay vì gom tất cả vào `nosql_injection`.

### Khi cần correlation

Một client bình thường có thể gửi field sai sau khi API đổi schema. Nếu cùng account liên tục thử nhiều variants của JSON operators rồi gọi một endpoint nhạy cảm, cần review. Rule nên kết hợp **typed-schema rejects + actor repetition + sensitivity**, không chỉ kiểm chuỗi ký tự `"$ne"`.

## 27. OS command/argument injection: giám sát policy trước process spawn

Một process runner có thể được thiết kế chỉ chạy binary cố định với bounded argv. Khi một request cố chọn executable, flag hoặc path không nằm trong allowlist, application có thể ghi:

~~~json
{
  "event_type": "security.injection_signal",
  "service": "media-worker",
  "sink_kind": "os_command",
  "signal_type": "disallowed_executable_or_flag",
  "rule_id": "INJ-OS-003",
  "sensor_outcome": "blocked",
  "confidence": "high",
  "operation": "media-conversion"
}
~~~

Đây là event minh họa. Tín hiệu có độ tin cậy về **policy violation**; chưa chứng minh attacker đã thực thi command. Nếu runner dùng `spawn(..., {shell:false})`, vẫn phải phân tích **argument injection vào CLI riêng** (một path string bắt đầu bằng `-` có thể được tool hiểu là option nếu không có argument boundary/semantic controls).

### Downstream telemetry hữu ích

- Process spawn policy rejects theo executable/operation class.
- CLI parser/usage errors tăng sau requests ở route liên quan.
- Bất thường process count/duration/CPU/output bytes.
- Network egress ngoài policy từ worker.
- Filesystem access denials, sandbox violation.

Không log **nguyên argument values hoặc file paths chứa customer data**. Không lấy nội dung stdout/stderr của tool chạy với dữ liệu untrusted làm alert text trực tiếp; output đó cũng là một source chưa tin cậy.

## 28. LDAP, XPath, template và expression injections

Các họ injection này có những parser riêng:

| Boundary | Tín hiệu theo context | Nơi phòng ngừa chính |
|---|---|---|
| LDAP filter | Rejected filter-structure change, parser error, auth lookup anomaly | Filter parameter/escaping đúng thư viện và fixed query structure |
| XPath/XQuery | Invalid query errors hoặc dynamic syntax construction violation | Variables/binding và allowlist |
| Template engine | Raw user template compiled/rejected, expression parse exception | Không compile user content như template nếu không chủ đích |
| Expression language | Forbidden property/method access, sandbox policy reject | Allowlist expression language và capability restriction |

Ví dụ một trường `customerName` vô tình được nối vào XPath expression có thể tạo errors, nhưng chỉ nhìn error code không cho biết có injection hay không. Để detection đáng tin, **gắn telemetry từ điểm query/template được tạo**, nơi biết input đã được truyền làm **value** hay **source syntax**.

### Cảnh giác nội dung đào tạo/code

Một learning platform có thể chứa nhiều ví dụ `{{ customer.name }}`, `$ne`, `//user` hoặc câu lệnh SQL ngay trong tài liệu. Không chạy signature rule toàn cục trên nội dung này rồi tự động chặn người học. Endpoint chỉ lưu/plain-render tài liệu cần detection khác endpoint cho phép **thực thi template expressions**.

## 29. XML/XXE và external resource signals

Ở XML parser boundary, chính sách phòng ngừa thường phải kiểm soát DTD/external entity resolution và giới hạn tài nguyên. Monitoring có thể thu:

- Parser policy từ chối `DOCTYPE` hoặc external entity khi endpoint không cho phép.
- Lỗi entity expansion/size limit.
- Attempt outbound fetch từ XML processing service đến destination không thuộc policy.
- Filesystem/network access denied trong sandbox parser.
- Parser CPU/memory/time budget violations.

Một XML document có `DOCTYPE` không tự khẳng định XXE exploit; một số workflows XML hợp pháp có DTD. Alert severity phụ thuộc **endpoint contract**, quyền, parser config và downstream effects.

**Không dùng outbound URL raw trong alert**, vì URL có thể chứa query secrets. Nếu cần xác định destination, dùng đã phê duyệt network class/domain category và forensic link có quyền.

## 30. Prompt injection: monitoring tại untrusted-content → tool boundary

Prompt injection khác SQLi ở chỗ một đoạn **ngôn ngữ tự nhiên** từ user, web page, file, email, search result hoặc tool output có thể cố thao túng model để bỏ qua chỉ thị đáng tin, truy xuất thông tin riêng tư hoặc sử dụng tools ngoài mục đích. Dấu hiệu ngôn ngữ không tạo thành một grammar deterministic như SQL parser.

### Tín hiệu có ý nghĩa

1. Untrusted document/tool output có nội dung mang yêu cầu **thay đổi vai trò/quyền** hoặc gửi dữ liệu tới nơi không được phép.
2. Tool gateway ghi nhận **đề xuất action** không nằm trong user authorization hoặc agent task scope.
3. LLM được cấp tool nhưng cố truy xuất resource khác tenant/project mà không có capability.
4. Output bị đưa vào một executor khác (shell/SQL/HTTP) nhưng policy chặn thao tác không được duyệt.
5. Chuỗi events: model tiếp nhận untrusted text → đề xuất tool action bất thường → tool-denied event.

### Chỗ nên phát alert

**Tool/action authorization boundary** thường cung cấp tín hiệu có thể kiểm chứng hơn một **prompt classifier** đơn lẻ:

~~~json
{
  "event_type": "security.injection_signal",
  "service": "assistant-tool-gateway",
  "sink_kind": "llm_tool_boundary",
  "signal_type": "tool_action_outside_authorized_scope",
  "rule_id": "INJ-LLM-006",
  "sensor_outcome": "blocked",
  "confidence": "high",
  "tool_category": "document_export",
  "tenant_scope": "mismatch"
}
~~~

Event này chứng minh **policy chặn một action vượt quyền**; nó không tự chứng minh untrusted document là nguyên nhân. Cần xem trace/provenance theo quyền và policy dữ liệu để xác định có prompt injection hay chỉ là model/tool workflow error.

### Không log toàn bộ prompts, conversations hoặc documents

Prompt/tool contexts có thể chứa thông tin cá nhân, secrets, code hoặc tài liệu khách hàng. Ưu tiên ghi `document_origin_type`, `tool_category`, `policy_id`, `decision`, `principal/tenant pseudonym`, `trace_id`, giới hạn retention. Nếu cần review nội dung cho forensics, dùng quy trình có phân quyền thay vì copy raw prompt vào SOC chat.

### Lưu ý về false positives

Một tài liệu dạy về prompt injection có thể chứa câu chỉ thị đáng ngờ **như một trích dẫn**. Detector dựa vào keywords không thể phân biệt đáng tin từ nguồn/semantics đầy đủ. Không tự khóa account chỉ dựa trên score của prompt classifier; kết hợp tool-authority decision và human review theo mức rủi ro.

## 31. SQL/SIEM detection query theo actor, route và cửa sổ

Giả sử sự kiện đã được chuẩn hóa vào bảng `security_injection_events` gồm:

~~~sql
CREATE TABLE security_injection_events (
    event_id TEXT PRIMARY KEY,
    observed_at TIMESTAMPTZ NOT NULL,
    environment TEXT NOT NULL,
    service TEXT NOT NULL,
    route_template TEXT NOT NULL,
    actor_bucket TEXT NOT NULL,
    request_id TEXT NOT NULL,
    rule_family TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    sensor_outcome TEXT NOT NULL
);
~~~

Bảng **minh họa data model của event store**, không gợi ý dùng relational DB làm hệ thống SIEM production nếu throughput/retention không phù hợp. `actor_bucket` là pseudonymous correlation dimension đã được xử lý tại ingestion, không phải ID user thô.

Một truy vấn phát hiện nhiều requests khác nhau bị gắn tín hiệu trong 5 phút:

~~~sql
SELECT
    service,
    route_template,
    actor_bucket,
    COUNT(DISTINCT request_id) AS distinct_requests
FROM security_injection_events
WHERE observed_at >= NOW() - INTERVAL '5 minutes'
  AND environment = 'production'
  AND rule_family IN ('sql', 'nosql', 'command', 'template')
GROUP BY service, route_template, actor_bucket
HAVING COUNT(DISTINCT request_id) >= 20;
~~~

**Ý nghĩa:**

- Đếm **distinct request IDs**, tránh một request có nhiều sensor events bị đếm nhiều lần.
- Group theo route template và actor, tránh trộn endpoints/users.
- Threshold 20/5 phút là **ví dụ**; cần tuning bằng baseline và traffic thật.
- Chưa kết luận compromise; output chỉ là **candidates** để enrichment/triage.

### Giới hạn quan trọng

Nếu nhiều requests không có `request_id` đáng tin, `COUNT(DISTINCT request_id)` có thể bỏ sót. Phải định nghĩa fallback ID được collector tạo; không im lặng coi `null` là một request. Nếu nhiều services dùng request ID không unique toàn cục, cần key bao gồm producer/trace scope. Nếu events đến muộn, dùng **event time + allowed lateness** hoặc ingestion-time policy rõ và test window behavior.

## 32. Dùng Prometheus metric cho detection rates, không làm nơi chứa payload

Ví dụ application tăng một **counter**:

~~~text
security_injection_signals_total{
  service="customer-api",
  route_template="/api/search",
  signal_type="unexpected_input_shape",
  outcome="rejected",
  environment="production"
} 238
~~~

Trong Prometheus, **counter không nên ghi payload, user ID, trace ID hay raw URL vào labels**. Mỗi dimension mới tăng số series theo phép nhân của các cardinalities; nếu route bị gắn raw IDs, memory/storage có thể tăng không kiểm soát.

### PromQL alert candidate

~~~promql
sum by (service, route_template) (
  increase(
    security_injection_signals_total{
      environment="production",
      signal_type="query_parser_error_correlated"
    }[5m]
  )
) >= 20
~~~

Quy tắc phát hiện tăng 20 signals trong cửa sổ 5 phút theo service/route. **Nó không nhóm actor** vì actor pseudonyms không nên xuất hiện như metric labels vô hạn; dùng event store/SIEM để correlation theo actor.

### Dùng minimum volume guard cho tỷ lệ

~~~promql
(
  sum by (service, route_template) (
    increase(security_injection_signals_total{
      environment="production",
      signal_type="unexpected_input_shape"
    }[5m])
  )
  /
  clamp_min(
    sum by (service, route_template) (
      increase(http_requests_total{
        environment="production"
      }[5m])
    ),
    1
  )
) > 0.1
and
sum by (service, route_template) (
  increase(http_requests_total{
    environment="production"
  }[5m])
) >= 100
~~~

Đây là **PromQL ví dụ** giả định metric names và labels như mô tả. Tỉ lệ 10% và ít nhất 100 requests chỉ mang tính minh họa. Cần xác minh labels trên hai metrics **thực sự cùng scope và cardinality**; nếu rule chỉ tính subset requests (như POST), mẫu số phải khớp subset đó. Cần cẩn thận với **counter resets, scrape gaps, stale series** và traffic có ít events.

## 33. Rule alert dạng cấu hình (vendor-neutral)

Không phải mọi SIEM dùng YAML giống nhau. Một cấu hình logic có thể biểu diễn:

~~~yaml
id: INJ-AGG-001
description: Repeated injection-related signals by actor and route
enabled: true
source_event_type: security.injection_signal
filters:
  environment: production
  signal_type:
    - query_parser_error_correlated
    - disallowed_executable_or_flag
window:
  length_minutes: 5
  time_basis: observed_at
  allowed_lateness_seconds: 60
group_by:
  - service
  - route_template
  - actor_bucket
count:
  distinct_field: request_id
  minimum: 10
actions:
  notify: analyst_queue
  dedup_minutes: 15
  include_raw_payload: false
~~~

**Đây là pseudoconfig, không phải Sigma, Elasticsearch, Splunk hay Alertmanager syntax.** Khi triển khai phải chuyển sang rule language của provider và test semantics thật (window closures, missing fields, duplicate events, late-arriving data).

### Rule cần metadata quản trị

- Owner/team, runbook link, môi trường, asset scope.
- Rule ID/version, ngày bắt đầu, reviewer, lý do threshold.
- Mẫu positive/negative test, expected alert volume.
- Expected data sources và health checks cho source.
- Suppression policy và trường hợp phải override.
- Quy trình rollback nếu rule gây flood hoặc chặn nhầm.

Đừng deploy một detection rule không có người chịu trách nhiệm triage; alert không ai xử lý sẽ nhanh chóng thành nhiễu.

## 34. Ví dụ aggregation streaming: rule có ngữ nghĩa rõ

Nếu phải tự triển khai một detector nhỏ, cần tách **event → alert candidate** và **candidate → notification**. Một ví dụ thuật toán trong Python:

~~~python
from collections import defaultdict
from datetime import datetime, timezone, timedelta

WINDOW = timedelta(minutes=5)
MIN_DISTINCT = 5  # Chỉ là threshold minh họa.


def detect_recent_burst(events, now=None):
    """
    events: list of trusted normalized dicts.
    This example is batch evaluation for educational use;
    not a complete streaming window processor.
    """
    now = now or datetime.now(timezone.utc)
    groups = defaultdict(set)

    for event in events:
        if event.get("event_type") != "security.injection_signal":
            continue
        if event.get("environment") != "production":
            continue

        observed_at = event.get("observed_at")
        if not isinstance(observed_at, datetime):
            continue
        if observed_at.tzinfo is None:
            continue
        if not now - WINDOW <= observed_at <= now:
            continue

        request_id = event.get("request_id")
        actor = event.get("actor_bucket")
        route = event.get("route_template")
        service = event.get("service")
        if not all(isinstance(x, str) and x for x in (
            request_id, actor, route, service
        )):
            continue

        key = (service, route, actor)
        groups[key].add(request_id)

    return [
        {
            "service": service,
            "route_template": route,
            "actor_bucket": actor,
            "distinct_request_count": len(requests)
        }
        for (service, route, actor), requests in groups.items()
        if len(requests) >= MIN_DISTINCT
    ]
~~~

Đoạn này cố ý **không lưu payload**, đếm unique request IDs và chỉ tạo alert candidates. Nó không phân biệt rule families/severity; bản production cần filter theo trust boundaries, source health, privacy, memory bounds và event lateness. Trong streaming implementation thật có thể dùng bounded queue/window state, nhưng phải bảo đảm cleanup và giới hạn bộ nhớ.

### Những thứ production stream processor cần thêm

1. **Event ID idempotency:** không double count sau retry.
2. **Clock skew/late events:** event time, ingestion time và watermark rõ.
3. **Bounded memory:** TTL state, max actors/groups, cardinality quotas.
4. **Ordering:** xử lý events đến sai thứ tự trong cửa sổ.
5. **Horizontal scaling:** actor group partitioning và consistent checkpoint.
6. **Alert dedup:** không phát lại notification mỗi lần batch được đánh giá.
7. **Backpressure/failure modes:** đo dropped events, retry queues.
8. **Data privacy:** lưu pseudonyms và rule metadata, không raw bodies.

Một tự viết detector không có những kiểm soát này dễ tự trở thành nguồn **DoS và false alerts** khi traffic bất thường tăng mạnh.

## 35. Chiến lược suppression: giảm nhiễu mà không che mất sự cố

Ví dụ suppression hợp lệ:

- Một rule mới đang chạy **shadow mode** và tạo hàng nghìn notifications từ traffic test được xác minh.
- Một QA scanner được phép trong time window và environment đã khai báo.
- Một release có bug làm schema rejects tăng trên mọi clients nhưng chưa có evidence of injection.

Nhưng suppression phải có:

1. **Chủ sở hữu và lý do rõ ràng**.
2. **Thời hạn/TTL**, không tắt vô hạn.
3. **Scope hẹp** theo environment, source/route, rule, principal group khi phù hợp.
4. **Audit** ai bật/tắt và các event nào vẫn được ghi.
5. **Escalation override** nếu có tín hiệu hậu quả mạnh như privilege abuse/egress.
6. **Review sau hết hạn** và đo noise reduction.

Không nên cấu hình “bỏ qua mọi payload giống SQL” cho một ứng dụng tài liệu kỹ thuật rồi tắt luôn cảnh báo từ DB query builder. Điều nên làm là tune **WAF keyword heuristic ở endpoint lưu tài liệu**, trong khi vẫn giữ **application/DB boundary rules** có bằng chứng mạnh.

## 36. Alert notification: đủ để hành động nhưng không lộ payload

Một notification không cần chứa nguyên request body, SQL statement hoặc prompt. Mẫu:

~~~text
[P2][Potential injection probing]
Service: billing-api / production
Route: POST /api/invoices/search
Rule: INJ-AGG-001 v3 | confidence: medium
Window: 5 minutes | distinct requests: 27
Outcome: 25 rejected; 2 observed
Context: one pseudonymous principal, one tenant
Related signals: schema reject + DB parser category
Owner: Application Security / Billing on-call
Next step: Open triage runbook and correlated trace dashboard
Evidence: https://security.example.test/alerts/ALERT-ID
~~~

Liên kết chỉ là ví dụ; một URL production cần có **access control** và không nhúng bearer token vào query. Nội dung thông báo có thể thêm **dấu hiệu ảnh hưởng**, trạng thái triage và mức độ khẩn nếu có chứng cứ.

### Những điều không đưa trực tiếp vào notification

- Raw HTTP bodies, cookies, API keys hoặc Authorization headers.
- Full database queries/parameters, customer addresses, file contents.
- Raw LLM prompts/documents hoặc tool results chứa secrets.
- Unbounded stack traces/response error bodies.
- Raw user input làm title hoặc Markdown/HTML fragment chưa escape.

Kênh chat/email/page cũng là một **output sink**; dùng bộ serializer và access policy tương ứng để tránh log/Markdown/HTML injection thứ cấp.

## 37. Severity matrix và mô hình escalation

Một mô hình **tham khảo**, không phải cam kết SLA:

| Mức | Đặc điểm | Gợi ý tuyến xử lý |
|---|---|---|
| Informational | Heuristic đơn lẻ, thường benign, không có impact | Dashboard/trend, không page |
| Low | Repeated validation/WAF signals nhưng route ít nhạy cảm | Analyst queue theo lịch |
| Medium | Tập trung vào asset nhạy cảm hoặc correlation có ý nghĩa | Security owner review |
| High | Guard ở execution boundary bị chạm, có downstream anomaly hoặc risk impact rõ | On-call investigation sớm |
| Critical | Bằng chứng exploit thành công, dữ liệu trái quyền, command execution hoặc exfiltration | Incident response ngay theo policy |

Đây là **khung ví dụ**. Mức High/Critical phải theo định nghĩa của tổ chức, không dựa đơn thuần số lần match. Một notification “Critical: SQLi succeeded” cần có **bằng chứng xác nhận**, không được tự nâng chỉ từ 100 WAF signatures.

### Điều kiện escalation nổi bật

- Input liên quan với **unauthorized data access** hoặc thay đổi quyền.
- Query/command thực thi ngoài approved structure.
- Egress tới destination ngoài policy hoặc data volume bất thường.
- Privileged endpoint/credential bị ảnh hưởng.
- Detection rules/bảo vệ bị tắt hoặc regression sau deploy.
- Ảnh hưởng nhiều tenants hoặc làm gián đoạn dịch vụ.

Nếu chứng cứ còn yếu nhưng asset cực kỳ nhạy cảm, có thể nâng **ưu tiên điều tra** mà vẫn giữ nhãn `confidence=low/medium` và tránh tuyên bố exploit đã xảy ra.

## 38. Runbook triage cho analyst

Một alert có ích phải có runbook. Quy trình đề xuất:

1. **Xác minh event:** rule, source health, schema, timestamp, environment, route và confidence; có phải test được phép hoặc traffic sau deploy?
2. **Tạo timeline:** request IDs/traces, edge WAF action, app validation outcome, DB/worker/egress correlated events.
3. **Xác định trust boundary:** input thực sự có cơ hội trở thành SQL/OS/HTML/LLM tool instruction không, hay chỉ là văn bản hợp lệ?
4. **Phạm vi actor:** một principal/session/tenant, một network bucket hay nhiều nguồn; đừng tin raw forwarded IP.
5. **Đánh giá tác động:** có data read/write bất thường, access denial, permission change, process spawn, egress, CPU/memory spike?
6. **Kiểm source/release:** query builder có parameterization? renderer có `innerHTML`? recent deploy có thay parser/policy?
7. **Phân loại:** benign, false positive, suspicious attempt blocked, possible vulnerability, confirmed exploitation, hoặc insufficient evidence.
8. **Hành động phù hợp:** điều chỉnh rule, escalation, containment được phép, tạo engineering issue và theo dõi remediation.
9. **Ghi bằng chứng và hạn chế:** event IDs, trace links có quyền, khung thời gian, giả thuyết, confidence, người xác minh.
10. **Đóng vòng phản hồi:** cập nhật rule tuning, threat model và regression tests.

### Không chạy lại payload không rõ nguồn trên production

Việc thử gửi lại request đáng ngờ có thể làm tái diễn side effects hoặc gây quá tải. Nếu cần tái hiện, dùng **môi trường cô lập và dữ liệu thử**, có permission phù hợp, không copy raw secrets từ logs sang ticket. Khi chưa đủ chứng cứ, giữ nhãn `unconfirmed`.

## 39. Containment và giảm thiểu rủi ro khi có dấu hiệu mạnh

Tùy quyền vận hành và quy trình change management, các biện pháp có thể gồm:

- Tăng rate limits/cost budgets cho endpoint đang bị lạm dụng.
- Tạm vô hiệu hóa một **tính năng cụ thể** có query builder nguy hiểm, không tắt cả hệ thống nếu không cần.
- Chặn một API key/session đã được xác minh, theo scope/thời hạn rõ ràng.
- Rollback một release vừa làm bypass validation/sanitizer.
- Tắt tool capability hoặc egress path bị lợi dụng trong AI/worker.
- Chuyển parser sang safe mode/config có external entity disabled theo contract.
- Rà soát credential exposure/rotation nếu có bằng chứng secret bị lộ.

**Cảnh báo không đồng nghĩa quyền tự động chặn tài khoản.** Những hành động gây gián đoạn hoặc ảnh hưởng khách hàng cần policy, approver, audit log, TTL và rollback. Với risk rất cao có thể có runbook cho auto-containment đã được duyệt từ trước, nhưng nó phải sử dụng evidence đáng tin, không chỉ keyword regex.

### Không làm giảm độ phủ khi khắc phục

Nếu bật một WAF rule mới, hãy vẫn giữ telemetry tại application/DB để phát hiện bypass. Nếu tạm giảm false positives bằng suppression, đảm bảo signals quan trọng như unauthorized tool execution hoặc data exfiltration **vẫn được cảnh báo**.

## 40. Engineering remediation và regression tests

Sau triage, remediation phải hướng vào **trust boundary**, không chỉ “thêm chữ vào WAF blacklist”:

| Nguy cơ | Sửa gốc | Telemetry sau sửa |
|---|---|---|
| SQLi | Prepared queries, allowlist dynamic identifiers | Guard rejects/DB error trends, query tests |
| NoSQL operator | Typed DTO + server-owned filters | Filter validation category |
| OS injection | Fixed executable, argv, option and path policy | Command guard rejects |
| SSTI | Không compile user text thành template | Template compile source policy |
| XSS | Text sinks, contextual encoding, rich HTML sanitizer | CSP/sanitizer/DOM instrumentation |
| XXE | Disable external entities/DTD theo contract, resource limits | XML parser rejects/egress controls |
| Prompt injection tool abuse | Tool authorization, provenance, sandbox, scoped capabilities | Tool action denies/approved actions |

Một lần sửa nên đi kèm:

1. **Unit test** chứng minh input là value, không thay query/HTML/command structure.
2. **Integration test** để đảm bảo side effects ngoài quyền không xảy ra.
3. **Security event test** xác minh signal/alert đúng nhưng không lộ payload.
4. **Canary/staging** để phát hiện compatibility và false positive impact.
5. **Baseline monitoring** sau deployment.

Nếu chỉ tắt logging để “hết alarm”, hệ thống sẽ mất khả năng quan sát mà chưa chắc giảm nguy cơ thật.

## 41. Health monitoring cho chính detection pipeline

Một detector không gửi alert có thể là:

- Traffic thực sự không có attempt.
- Events đã bị drop vì collector lỗi, queue full hoặc schema mismatch.
- Rule bị vô hiệu hóa hoặc thay đổi filter sai.
- Index/time partition không còn nhận dữ liệu.
- Pager/webhook notification bị lỗi xác thực.
- Timestamps lệch khiến events nằm ngoài detection window.
- Kênh on-call không có người trực hoặc thông báo bị mute quá rộng.

**Không có cảnh báo không phải bằng chứng pipeline khỏe.** Cần giám sát chính hệ thống giám sát:

| Health metric | Ý nghĩa |
|---|---|
| `security_events_received_total` | Collector nhận bao nhiêu events |
| `security_events_valid_total` | Bao nhiêu events đạt schema |
| `security_events_rejected_total` | Event bị loại vì schema/size |
| `security_events_dropped_total` | Backpressure/quota drops |
| `security_event_ingest_delay_seconds` | Độ trễ producer tới collector |
| `security_rule_evaluations_total` | Rules có được chạy không |
| `security_rule_evaluation_errors_total` | Rule parser/execution failures |
| `security_alert_candidates_total` | Tạo bao nhiêu alert candidates |
| `security_notifications_attempted_total` | Số notification được thử gửi |
| `security_notifications_failed_total` | Số gửi thất bại |
| `security_notifications_delivered_total` | Số được provider xác nhận delivery theo semantics có sẵn |
| `security_suppression_active` | Có suppression đang bật và scope nào |

Số liệu `delivered` không chứng minh con người đã **đọc hoặc xử lý**. Dùng ticket state/acknowledgement metrics riêng khi có.

### Canary/heartbeat

Một event canary định kỳ có thể đi từ producer test → ingestion → rule → notification **trong môi trường/namespace riêng** để chứng minh đường truyền. Cần tránh canary tự tạo incident thật hoặc làm nhiễu metrics production; dùng account/service canary đã được cấp phép, và test được người trực biết trước.

## 42. Đo chất lượng detection: precision, recall và latency

Không thể đánh giá một rule chỉ bằng “phát được nhiều alerts”. Cần tập hợp những sự kiện có **ground truth** hoặc nhãn review đáng tin.

| Chỉ số | Diễn giải | Lưu ý |
|---|---|---|
| **Precision** | Alerts đúng / tổng alerts được đánh giá | Cần định nghĩa “đúng”: attempt vs exploitation |
| **Recall** | Attempts/sự cố được phát hiện / tổng attempts/sự cố đã biết | Không thấy toàn bộ tấn công trong thực tế |
| **False-positive rate** | Benign events bị gắn cờ / tổng benign events được đánh giá | Khác tỷ lệ false alerts trong analyst queue |
| **Missed detection** | Cases bị bỏ qua trong test/retrospective | Không thể suy ra chỉ từ zero alerts |
| **Time to detect** | Từ một mốc sự kiện đến khi rule nhận diện | Phải nêu mốc bắt đầu |
| **Time to notify** | Từ detect đến notification delivery | Không đồng nghĩa analyst acknowledged |
| **Time to triage** | Từ notification đến có phân loại ban đầu | Đo năng lực vận hành |
| **Time to contain** | Từ incident được xác định đến containment | Có thể là bước sau nhiều xác minh |
| **Alert volume** | Số alerts/đơn vị thời gian | Theo team/priority và baseline |
| **Coverage** | Bao nhiêu critical sinks có relevant sensor/tests | Cần kiểm inventory của sinks |

### Ví dụ tính precision

Nếu analyst review 100 alerts trong tuần và xác nhận **30 alerts đúng là suspicious attempts**, precision trên **tập alerts được review và định nghĩa đó** là 30%. Không được nói hệ thống có recall 30% chỉ từ phép tính này: recall cần biết **bao nhiêu attempts đã xảy ra nhưng không được phát hiện**.

Ground truth có thể thu từ security regression suites, traffic mô phỏng được phép, xác minh incident, investigation labels hoặc replay kiểm soát. Cần chú ý bias: chỉ review alerts severity cao sẽ không đại diện mọi alerts.

## 43. Node.js unit tests: event không chứa raw payload

Giả sử `securitySignal` ở mục 22 được export. Test bằng `node:test`:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

const HMAC_KEY = Buffer.from(
  "test-only-secret-key-do-not-use-in-production",
  "utf8"
);

function validCtx() {
  return {
    service: "billing-api",
    environment: "test",
    routeTemplate: "/api/invoices/search",
    requestId: "req-test-1",
    traceId: "trace-test-1",
    principalId: "test-user-42",
    tenantId: "test-tenant-7",
    hmacKey: HMAC_KEY
  };
}

function validSignal() {
  return {
    sinkKind: "sql_query",
    ruleId: "INJ-SQL-014",
    signalType: "query_parser_error_correlated",
    outcome: "observed",
    confidence: "medium"
  };
}

test("event has bounded categories and pseudonymous IDs", () => {
  const event = securitySignal(validCtx(), validSignal());

  assert.equal(event.event_type, "security.injection_signal");
  assert.equal(event.rule_id, "INJ-SQL-014");
  assert.equal(event.sensor_outcome, "observed");
  assert.match(event.event_id, /^[a-f0-9-]{36}$/i);
  assert.equal(event.route_template, "/api/invoices/search");
  assert.notEqual(event.principal_pseudonym, "test-user-42");
  assert.notEqual(event.tenant_pseudonym, "test-tenant-7");
  assert.equal(Object.isFrozen(event), true);
});

test("invalid sink/outcome/rule cannot be logged as valid metadata", () => {
  const badSignals = [
    { ...validSignal(), sinkKind: "arbitrary" },
    { ...validSignal(), outcome: "compromised" },
    { ...validSignal(), confidence: "certain" },
    { ...validSignal(), ruleId: "../path" }
  ];
  for (const signal of badSignals) {
    assert.throws(() => securitySignal(validCtx(), signal));
  }
});

test("raw field content is not part of output event schema", () => {
  const signal = validSignal();
  signal.payload = "do-not-store-this-secret";
  const event = securitySignal(validCtx(), signal);
  const serialized = JSON.stringify(event);
  assert.equal(serialized.includes("do-not-store-this-secret"), false);
  assert.equal(Object.hasOwn(event, "payload"), false);
});
~~~

Test cuối **chỉ** chứng minh helper hiện không copy `signal.payload` vào event; không đảm bảo toàn bộ ingestion pipeline không có nhánh log raw body khác. Cần rà logs tại middleware/WAF và kiểm dưới tải bằng test request fixtures.

### Bổ sung production validation

Các fields đến từ `ctx` hoặc `signal` còn phải có maximum length/type/enum; helper ví dụ chưa kiểm đầy đủ `signalType`, `requestId`, `traceId`, `service`, `environment`. Khi copy vào code thật, hoàn thiện schema validation và **không để caller tự truyền payload qua một trường metadata không giới hạn**.

## 44. Python unit tests: aggregation và dedup request

Với `detect_recent_burst` ở mục 34, một test dùng cùng timestamp để tránh phụ thuộc thời gian thực:

~~~python
import unittest
from datetime import datetime, timezone, timedelta


def make_event(now, request_id, actor="actor-A"):
    return {
        "event_type": "security.injection_signal",
        "environment": "production",
        "observed_at": now,
        "request_id": request_id,
        "actor_bucket": actor,
        "route_template": "/api/search",
        "service": "customer-api",
    }


class DetectorTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 30, tzinfo=timezone.utc)

    def test_burst_counts_distinct_requests(self):
        events = [
            make_event(self.now, "r1"),
            make_event(self.now, "r1"),  # Duplicate sensor event.
            make_event(self.now, "r2"),
            make_event(self.now, "r3"),
            make_event(self.now, "r4"),
            make_event(self.now, "r5"),
        ]
        result = detect_recent_burst(events, self.now)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["distinct_request_count"], 5)

    def test_separate_actors_do_not_combine(self):
        events = [
            make_event(self.now, f"a{i}", "actor-A")
            for i in range(3)
        ] + [
            make_event(self.now, f"b{i}", "actor-B")
            for i in range(3)
        ]
        self.assertEqual(detect_recent_burst(events, self.now), [])

    def test_events_outside_window_are_not_counted(self):
        old = self.now - timedelta(minutes=10)
        events = [
            make_event(old, f"r{i}") for i in range(5)
        ]
        self.assertEqual(detect_recent_burst(events, self.now), [])

    def test_non_production_events_are_ignored(self):
        events = [make_event(self.now, f"r{i}") for i in range(5)]
        for event in events:
            event["environment"] = "test"
        self.assertEqual(detect_recent_burst(events, self.now), [])


if __name__ == "__main__":
    unittest.main()
~~~

**Giới hạn tests:** thuật toán ví dụ đếm **unique request IDs trong một lần batch**. Production cần kiểm event ID retries, allowed lateness, window boundaries, TTL, memory bounds, alert suppression và behavior khi actor ID missing. Không nên lấy một batch test thành bằng chứng detector streaming có thể vận hành vô hạn.

## 45. Tính đúng của rule: properties cần kiểm thử

Ngoài vài fixtures cố định, hãy kiểm các **invariants**:

1. **Dedup invariance:** thêm một event trùng `event_id` không tăng distinct request count.
2. **Permutation invariance:** hoán đổi thứ tự nhận events không đổi kết quả đã đóng window.
3. **Privacy invariance:** notification không chứa raw payload, email, cookie, access token.
4. **Window monotonicity có điều kiện:** thêm một request hợp lệ vào cùng window không làm count giảm; lưu ý suppression chỉ tác động notification, không giảm count.
5. **Actor isolation:** một tenant/principal không bị gộp vào alert của actor khác nếu key đúng.
6. **Route isolation:** events ở endpoint unrelated không được cộng để đạt threshold của một route.
7. **Outcome semantics:** `blocked` khác `observed`; không biến `observed` thành `compromised`.
8. **Fail closed on invalid event schema:** reject/quarantine bad events nhưng vẫn đo dropped/rejected counts.
9. **Backpressure:** khi event volume tăng, hệ thống áp resource quotas và báo pipeline unhealthy, không sập im lặng.
10. **Version stability:** rule v2 có thể coexist/replay hợp lý với event schema v1/v2 theo compatibility policy.

### Một ví dụ property-based test ý tưởng

~~~text
Given: N normalized events with distinct request IDs
When: duplicate any event K times
Then: distinct_request_count stays N
And: notification dedup still sends <= one notification
     for the same alert key/window, unless severity escalates.
~~~

Kiểm những invariants này trên rule engine/SIEM thật, không chỉ ở helper giả lập. Với out-of-order delivery, cần chỉ rõ khi nào window được đóng để test kết quả ổn định.

## 46. Integration test từ trust boundary đến cảnh báo

Một unit test cho `securitySignal` chưa chứng minh một request thật tới ứng dụng sẽ sinh event rồi được SIEM nhận. Một kiểm thử end-to-end nên đi qua:

~~~mermaid
flowchart LR
    A["Test request"] --> B["WAF/gateway"]
    B --> C["App schema/guard"]
    C --> D["Event collector"]
    D --> E["Rule engine"]
    E --> F["Alert store"]
    F --> G["Test notification sink"]
    G --> H["Assertions: no secrets, correlation, timing"]
~~~

### Chuỗi kiểm thử gợi ý

1. Chuẩn bị **test environment**, sample accounts, tenant scope, và một rule có threshold nhỏ riêng cho test.
2. Gửi một request hợp lệ có ký tự đặc biệt được phép và xác nhận **không tạo alert mức cao**.
3. Gửi request sai **schema hợp đồng** và xác nhận application reject trước DB/worker side effects.
4. Xác minh event có `route_template`, `rule_id`, `request_id`, outcome, confidence đúng.
5. Xác minh SIEM ingestion ghi event đúng schema, không có raw body hoặc credential.
6. Gửi đủ **N distinct test requests** trong cửa sổ để threshold đạt.
7. Kiểm một alert candidate được tạo, notification được gửi tới **test sink**, không tới on-call thật.
8. Lặp event/request IDs để xác minh dedup.
9. Tạo một event ngoài window để kiểm time filtering.
10. Xác minh suppression TTL và re-escalation theo policy.
11. Ngắt tạm test notification receiver và kiểm retry/failure metrics.
12. Đóng test bằng cleanup, restore config và lưu kết quả test có thể audit.

Không cần tạo payload phá hoại hoặc thực hiện khai thác để kiểm một rule dựa trên **schema rejection**. Với bài kiểm thử bypass/exploitation thực sự, phải có thẩm quyền và môi trường cô lập theo quy trình security testing của tổ chức.

### Phân biệt testing detection và testing prevention

Một request bị chặn nhưng có alert cho thấy **phòng ngừa + monitoring** cùng hoạt động ở ca đó. Nó **không chứng minh** mọi biến thể đều bị chặn. Để chứng minh SQL parameterization, XSS output encoding, OS argv safety cần unit/integration tests của code path tương ứng bên cạnh alert pipeline tests.

## 47. Traffic mô phỏng được phép và false-positive test corpus

Nên duy trì một test corpus gồm **positive và negative examples** theo context:

| Test class | Nội dung | Kết quả mong đợi |
|---|---|---|
| Negative text | Tên `O'Neil` trong form | Không phát high-risk injection alert |
| Negative documentation | Đoạn SQL/HTML trong bài học | Không đánh đồng code snippet với exploit |
| Negative search | Tìm kiếm dấu ngoặc/dấu `<` | Kết quả đúng, không parser change |
| Negative Markdown | Bài viết trích dẫn template `{{...}}` | Không bị gắn SSTI high confidence |
| Positive schema | JSON operator object vào field enum string | Schema reject có telemetry đúng |
| Positive command policy | Non-allowlisted tool flag ở test runner | Process policy reject |
| Positive URL policy | Unsafe scheme trong profile URL | URL validator reject |
| Positive rich HTML policy | Disallowed element trong rich HTML | Sanitizer reject/remove theo contract |
| Positive XML policy | External entity request bị policy từ chối trong fixture | Event đúng, không egress ngoài policy |
| Positive LLM tool policy | Tool action vượt tenant scope trong mock | Tool gateway deny + event, không có side effect |
| Positive aggregator | N distinct events cùng actor/route | Tạo đúng 1 alert candidate theo rule |
| Negative aggregator | Events từ nhiều actors/route khác nhau | Không gộp sai |

Không phải mọi positive **policy reject** là một attempt thật. Trong test corpus, “positive” có nghĩa **rule/sensor phải phát hiện tín hiệu này**, còn ground-truth classification cần thêm bối cảnh.

### False-positive corpus cũng là regression suite

Khi đội security tune WAF/rules, các ví dụ bình thường như tên chứa apostrophe và code snippets phải tiếp tục hoạt động. Nếu một rule mới phá UX của learning platform hoặc docs editor, cần cải thiện context-awareness, không cấm mọi ký tự đặc biệt ở ingress.

## 48. Threat modeling để quyết định detection coverage

Kiểm kê:

~~~text
Source: API search term
  -> typed validator
  -> SQL bound parameter
  -> tenant-scoped result
  -> JSON response
  -> DOM text
~~~

Nếu ứng dụng có path khác:

~~~text
Source: report template name
  -> database
  -> scheduled worker
  -> dynamic template compile
  -> HTML email
~~~

thì second path có **template execution boundary** cần prevention và telemetry, dù ít được gọi hơn.

### Tạo coverage map

| Sensitive sink | Prevention control | Monitoring source | Alert/runbook owner |
|---|---|---|---|
| DB query builders | Bound parameters, ID allowlists | Guard rejects, DB errors/cost | Data platform + AppSec |
| CLI worker | Fixed argv, sandbox, file authz | Process policy denies, egress | Infrastructure security |
| Rich HTML renderer | Sanitizer, safe DOM | Sanitizer rejects, CSP reports | Frontend security |
| XML import | External entities disabled/resource caps | Parser rejects, sandbox/egress | Integration owner |
| LLM tool executor | Tool authz/scope, human confirmation | Tool policy denies | AI platform + Security |
| Export API | Tenant authz, pagination/quotas | Authz denials, unusual rows/bytes | Product backend |

Coverage không chỉ là “có WAF hay không”. Một endpoint trong private network hoặc worker có thể không đi qua WAF nhưng vẫn là **trust boundary** quan trọng.

## 49. Ma trận kiểm thử cảnh báo injection attempt

Giả định hệ thống có structured events, correlation, dedup, analyst queue và các sensors được ghi rõ. Mỗi kỳ vọng phải kiểm theo **contract và environment cụ thể**, không dùng các ngưỡng ở đây như chuẩn chung.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| IA-01 | Một HTTP request bình thường | Không tạo injection alert |
| IA-02 | Tên có dấu apostrophe trong field text | Không mặc định gắn SQLi |
| IA-03 | Document lưu ví dụ `SELECT` | Không tự xem là exploit |
| IA-04 | Document chứa literal `<script>` | Không tự xem là XSS execution |
| IA-05 | Một WAF match đơn lẻ | Signal low confidence, không tuyên bố compromise |
| IA-06 | WAF block trước app | Outcome `blocked`, không đòi DB trace |
| IA-07 | App schema reject | Outcome `rejected`, không DB side effect |
| IA-08 | Query builder guard reject | Event chỉ ra sink/operation và rule, không raw query |
| IA-09 | SQL parser error đơn lẻ | Cần triage, không auto high severity |
| IA-10 | WAF + correlated DB error | Độ ưu tiên tăng tùy context |
| IA-11 | SQL bound value chứa ký tự đặc biệt | Không đổi query grammar |
| IA-12 | Nỗi lo SQLi nhưng DB dùng bind parameters | Telemetry ghi đúng boundary không suy diễn |
| IA-13 | JSON operator object vào enum string | Validator reject, event policy phù hợp |
| IA-14 | JSON object hợp lệ theo business schema | Không gắn NoSQLi vì ký tự trong text |
| IA-15 | GraphQL unknown field | Validation event riêng, không mặc định injection |
| IA-16 | GraphQL alias/cost vượt budget | Query abuse signal, không gán SQLi |
| IA-17 | OS command flag bị deny | Guard event, no process spawn |
| IA-18 | CLI exit lỗi sau input hợp lệ | Reliability triage trước khi kết luận injection |
| IA-19 | Shell không được dùng ở code path cố định | Prevention tests bảo đảm, monitoring nhận regression |
| IA-20 | LDAP filter error | Ghi parser category, không raw directory data |
| IA-21 | XPath expression error | Review dynamic expression source |
| IA-22 | Template compile từ user content | Policy reject + review nếu route không cho |
| IA-23 | Bài học chứa literal `{{name}}` | Không gắn SSTI high confidence |
| IA-24 | XML DTD policy reject | Event theo XML parser boundary |
| IA-25 | XML parser có outbound fetch ngoài policy | Egress anomaly correlated |
| IA-26 | XSS-like markup trong plain text field | Safe rendering; signal tùy endpoint policy |
| IA-27 | Rich HTML sanitizer loại handler | Event với bounded category, không raw HTML |
| IA-28 | CSP violation do browser extension | False-positive review |
| IA-29 | CSP violation do unsafe inline script | Browser evidence, kiểm root cause |
| IA-30 | Stored content → unsafe DOM sink | DOM/renderer regression test phát hiện |
| IA-31 | CRLF trong header filename | Header serializer reject, metadata event |
| IA-32 | Path traversal string vào file-ID endpoint | Schema reject và không filesystem access |
| IA-33 | Prompt classifier match trong trích dẫn tài liệu | Low confidence, không auto account lock |
| IA-34 | LLM đề xuất tool ngoài tenant scope | Tool policy deny + event |
| IA-35 | LLM tool deny không do untrusted document | Không khẳng định prompt injection |
| IA-36 | Raw prompt chứa PII | Không đưa payload vào SIEM |
| IA-37 | Raw password/token trong request | Không copy secret vào event |
| IA-38 | Payload chứa newline | Structured log vẫn một event |
| IA-39 | Payload chứa HTML-looking string | SOC UI dùng safe text sink |
| IA-40 | Header `X-Forwarded-For` giả mạo | Chỉ trusted proxy chain có giá trị |
| IA-41 | Một request sinh ba sensor events | Distinct request count = 1 |
| IA-42 | Event bus gửi duplicate event ID | Không double count |
| IA-43 | 20 distinct requests cùng actor/route trong 5 phút | Rule candidate theo configured threshold |
| IA-44 | 10 requests actor A, 10 actor B | Không gộp thành 20 nếu rule group actor |
| IA-45 | Cùng actor trên hai route khác nhau | Không gộp nếu group route |
| IA-46 | Event nằm ngoài cửa sổ | Không tính vào window |
| IA-47 | Event đến muộn trong allowed lateness | Rule xử lý đúng watermark policy |
| IA-48 | Event không có request ID | Reject/quarantine hoặc fallback rõ, không âm thầm cộng |
| IA-49 | Request ID từ client quá dài | Reject/replace với server ID |
| IA-50 | Raw URL có customer query | Metrics dùng route template, không raw path/query |
| IA-51 | Fingerprint từ payload ít entropy | Privacy review, không coi hash là anonymous |
| IA-52 | Tenant-specific burst | Gắn đúng tenant pseudonym, không lộ PII |
| IA-53 | Release mới gây lỗi schema trên mọi clients | Phân loại quality issue/false-positive context |
| IA-54 | Scanner test được phép | Suppression TTL có audit |
| IA-55 | Suppression đang bật nhưng có egress anomaly high risk | Override escalation theo policy |
| IA-56 | 1 endpoint có 1 lỗi/2 requests | Minimum-volume guard tránh alert vì tỷ lệ alone |
| IA-57 | Low-and-slow request attempts | Cửa sổ dài/behavior baseline tùy policy |
| IA-58 | Prompt tool denied từ privileged workflow | Alert owner và quyền được xác minh |
| IA-59 | Collector không nhận events | Health monitoring phát hiện |
| IA-60 | SIEM rule crash | Evaluation failure metric + alert |
| IA-61 | Notification webhook token hết hạn | Delivery failure + retry + health alert |
| IA-62 | Alert đã được ack nhưng không triage | Theo dõi ack/triage state |
| IA-63 | Alert chứa raw body trong chat message | Privacy test thất bại |
| IA-64 | Alert link không có authz | Security defect ở monitoring UI |
| IA-65 | Test canary đi đủ pipeline | Event→rule→test notification PASS |
| IA-66 | Canary không thấy alert | Pipeline health incident, không suy zero attacks |
| IA-67 | WAF rule mới làm false positives tăng | Detection tuning có regression tests |
| IA-68 | DB result volume tăng sau request bất thường | Correlation và impact triage |
| IA-69 | Confirmed unauthorized data access | Escalate incident theo policy |
| IA-70 | Fix SQLi đã deploy | Regression test + signal/error baseline |
| IA-71 | Fix XSS đã deploy | DOM/E2E + CSP trend kiểm lại |
| IA-72 | Rule config đổi threshold | Audit version/owner và canary test |
| IA-73 | Một alert có nhiều diễn giải | Giữ confidence/evidence rõ, không khẳng định vô căn cứ |
| IA-74 | Privacy retention đến hạn | Dữ liệu SIEM được xử lý theo policy |
| IA-75 | Hệ thống quá tải bởi events nhiều cardinality | Backpressure + dropped metrics, bounded labels |

### Ý nghĩa của ma trận

Các tình huống bao trùm **prevention outcome, detection confidence, event correctness, privacy, correlation, response và telemetry health**. Không chỉ kiểm “có alert” mà còn kiểm **không có alert sai**, actor isolation, quyền truy cập và kết quả thực tế tại sink.

## 50. Checklist code review và vận hành Injection attempt alert

### A. Threat model và nguồn dữ liệu

1. Có inventory những **critical injection sinks** trong hệ thống chưa?
2. Mỗi sink có prevention control, sensor và owner không?
3. WAF/API/app/DB/worker/egress/tool gateway có thể tạo events thế nào?
4. Có phân biệt attack signal với parser error, validation failure và legitimate user text không?
5. Có những endpoints cố ý nhận SQL/HTML/Markdown/code examples cần false-positive exceptions không?
6. Có giám sát đường đi stored data, queue, webhook và third-party integrations không?
7. Có xác định nơi request bị chặn: edge, app, query builder, sandbox, tool gateway không?
8. Có tránh khẳng định exploit đã thành công chỉ từ dấu `'`, `<` hoặc keyword match không?

### B. Event schema

9. `event_type` và `schema_version` có được định nghĩa rõ không?
10. `rule_id`, `rule_version`, `signal_type`, `sink_kind`, outcome có bounded enums không?
11. Có ghi confidence và lý do mức ưu tiên không?
12. Có `request_id`/`trace_id` đáng tin để correlation không?
13. Có route template thay vì raw URL trong các metrics/events cần tổng hợp không?
14. Principal/tenant identifiers có pseudonymization và access policy không?
15. Có xử lý source IP qua trusted proxy chain thay vì header do client khai không?
16. Có quy định timestamp UTC, event time/ingestion time và clock skew không?
17. Có giới hạn length, format và trường thừa ở collector không?
18. Có event ID idempotency để chống duplicate delivery không?

### C. Privacy và tamper resistance

19. Logs có mặc định tránh raw bodies, query params, cookies, auth tokens, passwords không?
20. DB error classifier có tránh raw SQL/parameters/stack traces không?
21. CSP reports và LLM/tool events có bị giới hạn thông tin nhạy cảm không?
22. Có HMAC/fingerprint policy với key rotation và retention rõ không?
23. Có bảo đảm hash không bị mô tả sai là dữ liệu vô danh không?
24. Có sử dụng structured logger/serializer cho log, tránh CRLF injection không?
25. SOC UI hiển thị event fields như text, không biến chúng thành HTML/Markdown nguy hiểm không?
26. Alert webhook/chat/email có giới hạn thông tin, không raw payload không?
27. SIEM indexes, dashboards và forensic evidence có RBAC/audit/retention không?
28. Có bảo vệ credentials của collector/webhook và đường truyền sự kiện không?

### D. Detection quality và correlation

29. Rule sử dụng **context của endpoint/field/sink**, không chỉ một regex chung không?
30. Có phân biệt confidence, impact potential và priority không?
31. Có event family rõ thay vì gắn `sql_injection` cho mọi error không?
32. Có correlation WAF + app + DB/egress theo trace khi khả thi không?
33. Khi WAF đã chặn, có tránh kỳ vọng application/DB trace cho cùng request không?
34. Rule aggregation có đếm distinct requests chứ không sensor events không?
35. Grouping có tách actor, route, service và time window phù hợp không?
36. Có xử lý null/missing actor IDs mà không gộp sai không?
37. Có xét baseline, minimum traffic volume và release version không?
38. Có khả năng phát hiện low-and-slow khi asset cần không?
39. Có allowed lateness, dedup, state TTL và memory quotas không?
40. Rule có test negative corpus cho code snippets, tên chứa quote và dữ liệu bình thường không?
41. Có suppression TTL, audit và re-escalation override không?
42. Có phân biệt auto-containment đã duyệt với hành động chặn tùy tiện không?

### E. Pipeline health và khả năng ứng cứu

43. Có metrics ingest received/valid/rejected/dropped/delay không?
44. Có metrics rule evaluations/errors và notification failure không?
45. Có canary chứng minh event→rule→notification path hoạt động không?
46. Có alert owner, team mapping và runbook link cho mỗi rule không?
47. Có tiêu chí triage/incident escalation dựa trên bằng chứng không?
48. Có timeline dùng request/trace IDs thay vì copy raw payload không?
49. Có quy trình kiểm quyền tenant, unauthorized data access, process/egress impact không?
50. Có containment approval, scope, TTL và rollback không?
51. Có quy trình đóng alert, gắn nhãn false positive/confirmed và feedback tuning không?
52. Có regression tests cho prevention gốc, không chỉ WAF signature không?

### F. Kiểm thử, đo lường và thay đổi rule

53. Event schema helper có unit tests cho enum, type/length và no-raw-payload không?
54. Rule có test duplicate events, distinct requests, actor/route separation và window boundaries không?
55. E2E có đi qua test WAF/app/collector/rule/test notification sink không?
56. Có kiểm late events và clock skew theo pipeline thật không?
57. Có tests cho alert delivery failure, retry, dedup và suppression expiration không?
58. Positive/negative traffic có được chạy ở môi trường được cấp phép không?
59. Có đo precision, false positives và latency với ground truth tương ứng không?
60. Có đánh giá coverage của critical sinks chứ không chỉ tổng số alerts không?
61. Mỗi rule change có version, reviewer, canary và rollback plan không?
62. Có kiểm dữ liệu output khi report/alert được đưa sang chat, tickets hoặc LLM summarizer không?

**Checklist không phải bằng chứng bảo mật nếu chỉ đánh dấu “có”.** Người review cần kiểm **đường đi dữ liệu thực**, semantics của WAF/DB/template/LLM tool, và kết quả thử nghiệm trong môi trường được hỗ trợ.

## 51. Bài tập tình huống: nhiều nguồn cảnh báo tại hệ thống SaaS đa tenant

Một SaaS quản lý hóa đơn, tài liệu và trợ lý AI có các thành phần:

- Edge/WAF và API gateway.
- `billing-api` truy vấn PostgreSQL.
- `document-api` lưu rich text và tạo HTML preview.
- `report-worker` xuất file CSV/PDF bằng chương trình ngoài.
- `assistant-tool-gateway` cung cấp công cụ tìm tài liệu và xuất báo cáo.
- Một SIEM nhận structured events, một analyst queue và on-call.

Một ngày, hệ thống ghi nhận:

| Mốc | Sự kiện được quan sát | Không được vội kết luận |
|---|---|---|
| T1 | WAF match nhiều chữ `SELECT` trong endpoint ghi chú kỹ thuật | Chưa đủ bằng chứng SQLi |
| T2 | Một actor gửi nhiều request sai schema tới `/api/invoices/search` | Có thể là probing hoặc client lỗi |
| T3 | App log tăng `query_parser_error` trên `billing-api` sau deploy | Có thể là regression, cần trace |
| T4 | Một report job bị command-policy reject vì option ngoài allowlist | Attempt/policy violation đã chặn |
| T5 | AI assistant đề xuất export report ngoài tenant scope, tool gateway deny | Tool policy chặn; nguyên nhân chưa chắc prompt injection |
| T6 | DB latency, rows scanned và egress vẫn trong baseline | Chưa thấy dấu hiệu impact qua metrics này |

### Cách xử lý sai

~~~text
WAF keyword = "attack" => critical incident
Copy all request bodies to a public security chat
Block every IP appearing in the past 5 minutes
Turn off parser error logging to stop notifications
Mark "resolved" because WAF blocked some requests
~~~

Đây là chuỗi hành động sai vì **nhầm signal với exploit**, làm lộ dữ liệu, chặn nhầm users/NAT và khiến visibility biến mất.

### Xây event contract

Các services phát events có schema:

~~~json
{
  "event_type": "security.injection_signal",
  "schema_version": 1,
  "service": "billing-api",
  "route_template": "/api/invoices/search",
  "sink_kind": "sql_query",
  "signal_type": "query_parser_error_correlated",
  "rule_id": "INJ-SQL-014",
  "rule_version": 3,
  "sensor_outcome": "observed",
  "confidence": "medium",
  "request_id": "req-a8f2",
  "trace_id": "trace-f1",
  "principal_pseudonym": "actor-b0",
  "tenant_pseudonym": "tenant-z2"
}
~~~

Đây là event minh họa, không chứa raw SQL, invoice IDs hay customer data. Trong production cần bổ sung timestamp, environment, trusted service IDs, event ID và privacy metadata theo schema đầy đủ ở các mục trước.

### Tạo ba classes alert

**Class A – Low confidence WAF/docs**: WAF matches đến từ trang ghi chú kỹ thuật thường chứa SQL/HTML examples. Lưu aggregated counts, không page. Dùng test corpus code snippets để bảo đảm rule không gây false positives tràn lan.

**Class B – Billing investigation**: Nếu schema rejects và DB parser errors cùng route/trace, rule aggregation tạo investigation candidate, xem release, principal/tenant và query builder. Kiểm `billing-api` có thực sự dùng prepared statements và tenant scope không. Nếu lỗi rộng khắp ngay sau deployment, cần xem cả regression giả thuyết.

**Class C – Sensitive policy guard**: OS runner từ chối flag không hợp lệ hoặc tool gateway từ chối export vượt tenant scope, event có **confidence cao về guard violation**. Ưu tiên đánh giá nguồn request, khả năng bypass và side effects; vẫn không tự tuyên bố command execution/prompt injection thành công.

### Runbook điều tra Billing

1. Xác định thời gian T2–T3 và cách đồng bộ clock giữa edge/app/DB.
2. So sánh các parser errors với cùng `trace_id`, route template và release.
3. Kiểm SQL builder: `invoiceNumber` đi qua bind parameter hay concat?
4. Kiểm sort/filter dynamic identifiers có exact allowlist không.
5. Kiểm request actor là account khách hàng, integration, automation hay test.
6. Kiểm rows/latency/DB permissions, data exfiltration/effects có bất thường không.
7. Nếu có lỗ hổng, tách **confirmed vulnerability** khỏi **confirmed exploitation** trong báo cáo.
8. Nếu deployment bug, rollback/fix và tune rule để tránh false positive, nhưng không tắt mọi DB anomaly monitoring.
9. Ghi investigation outcome, evidence IDs và follow-up regression tests.

### Runbook cho AI/tool gateway

1. Xác nhận tool action vượt authorization đã **bị chặn trước khi chạy**.
2. Xem provenance categories của untrusted document/tool output, không công khai raw content.
3. Kiểm user task scope và model/tool configuration; có thể là agent planning error, tool schema confusion hoặc prompt injection.
4. Test lại với một **mock tool** và tài liệu giả lập được phép trong staging.
5. Bảo đảm tool authorization luôn độc lập với LLM prompt text và user-provided document.
6. Nếu phát hiện nguyên nhân từ untrusted content, thêm defense-in-depth provenance/prompt controls nhưng không bỏ gateway deny.

### Xây detection logic

~~~text
Input: normalized events with trusted route, actor, trace, signal types
Filter: production, valid schema, relevant operations
Correlate: distinct requests + rule families + known asset criticality
Deduplicate: multiple sensors for same trace/request
Classify: confidence ≠ severity ≠ priority
Notify: analyst queue or on-call depending impact evidence
Store: minimal metadata, trace links with authorization
Feedback: triage result tunes thresholds, test corpus and prevention
~~~

### Bộ test cho bài tập

1. Một WAF match ở bài viết kỹ thuật không tạo alert critical.
2. Mười WAF matches từ một request chỉ tính một distinct request.
3. Mỗi actor/tenant riêng có grouping key đúng.
4. WAF block trước app không bắt buộc có DB trace.
5. App parser error và WAF event cùng trace được correlation đúng.
6. Parser errors tăng sau deploy trên nhiều clients được xem xét như regression hypothesis.
7. OS policy denied event không chứa raw filename hoặc command text.
8. AI tool policy denied event không chứa raw prompts/documents hoặc secrets.
9. SIEM notify chỉ tới kênh có quyền, không để raw payload trong notification.
10. Collector/notification outage phải có health alerts.
11. Request bị reject không được gọi DB/process/tool ngoài quyền.
12. Nếu có bằng chứng data access trái tenant, incident escalation override suppression thông thường.
13. Sau fix, unit/integration tests cho parameterization và authz phải pass.
14. End-to-end canary test chứng minh route→event→rule→test notification hoạt động.
15. Rule threshold thay đổi phải có owner/reviewer/version và rollback.

### Tiêu chí đánh giá

Một lời giải **đạt** khi nêu đúng **tín hiệu nào đã quan sát, điều gì chỉ là giả thuyết, mức tin cậy ra sao, route/tenant/actor nào liên quan, bằng chứng impact có hay không**, đồng thời có kế hoạch triage/privacy/correlation và remediation ở trust boundary. Không đạt nếu chỉ tìm ký tự giống SQL rồi page Critical, hoặc chỉ tắt rules cho hết ồn mà không sửa root cause.

## 52. Câu hỏi tự kiểm tra

1. Injection attempt signal khác confirmed exploitation và confirmed incident ở đâu?
2. Vì sao một WAF signature match không phải bằng chứng SQLi thành công?
3. Một request có thể bị chặn ở những ranh giới nào?
4. Vì sao `blocked` của một sensor không chứng minh mọi hậu quả đã được ngăn?
5. Monitoring có thay SQL parameterization, safe DOM sinks hay tool authorization không?
6. Những thông tin nào cần có để một alert có thể hành động được?
7. Vì sao route template tốt hơn raw URL trong metric labels?
8. `request_id` và `trace_id` hỗ trợ correlation như thế nào?
9. Khi WAF chặn request trước application, có cần mong thấy DB event không?
10. Vì sao `X-Forwarded-For` có thể bị giả mạo nếu proxy chưa được cấu hình tin cậy?
11. Một event tối thiểu cần ghi các trường nào để bảo đảm schema bền vững?
12. `confidence`, `impact severity` và `operational priority` khác nhau ra sao?
13. Vì sao không nên coi `NaN`/SQL quote/`<script>` trong một tài liệu kỹ thuật là attack chắc chắn?
14. Những trường nào không nên log từ request body hoặc database error?
15. Hash một payload có tự khiến nó trở thành anonymous data không?
16. HMAC-based pseudonym cần quản lý khóa và retention thế nào?
17. Vì sao một security notification chứa raw HTML/Markdown từ user cũng có thể nguy hiểm?
18. Những loại sensor nào giúp phát hiện SQL injection ở gần query-builder boundary?
19. Vì sao DB syntax error có thể là bug deploy chứ không phải injection?
20. Query parameter binding có tự tạo một injection alert khi input chứa dấu quote không?
21. Đối với NoSQL operators, vì sao typed schema reject có thể là tín hiệu hơn việc thấy một JSON object?
22. GraphQL complexity/alias rejects có tự là SQL injection signals không?
23. Process policy deny khác bằng chứng OS command execution ở điểm nào?
24. Một command runner dùng argv có thể còn gặp argument injection ra sao?
25. XML `DOCTYPE` xuất hiện có đủ để kết luận XXE exploit không?
26. Sanitizer reject trong rich HTML có chứng minh XSS đã chạy không?
27. CSP violation report có thể có false positives từ đâu?
28. Prompt injection detector dựa trên keyword có giới hạn gì?
29. Vì sao tool-action authorization denials thường là tín hiệu mạnh hơn raw prompt classifier score?
30. Tool gateway deny có đủ chứng minh một tài liệu đã gây prompt injection không?
31. Khi nào dùng single-event high-confidence rule và khi nào dùng aggregation?
32. Vì sao phải đếm **distinct request IDs** thay vì tổng sensor events?
33. Tại sao một burst từ hai actors không nhất thiết được gộp thành một actor alert?
34. Ngưỡng cố định có những false-positive/false-negative nào?
35. Minimum-volume guard giúp gì khi tính error rate?
36. “Low-and-slow” probes yêu cầu detector bổ sung những gì?
37. Một rule suppression có cần TTL, owner, audit và re-escalation không?
38. Vì sao high-impact anomaly phải có thể override suppression thông thường?
39. Event schema version và rule version phục vụ những thay đổi nào?
40. Tại sao event time/ingestion time và allowed lateness có thể làm đổi alert count?
41. Cách xử lý một event thiếu `request_id` đáng tin?
42. Vì sao metric labels không nên chứa actor IDs, payload hoặc raw URL?
43. PromQL rule theo 5 phút có tự cho biết actor liên quan không?
44. SIEM SQL rule có thể bị ảnh hưởng gì bởi dữ liệu đến muộn?
45. Một detector streaming cần những giới hạn bộ nhớ/state nào?
46. Khi notification đã gửi thành công, có được suy nhân viên đã đọc alert không?
47. Những metrics nào phản ánh pipeline ingestion và notification đang khỏe?
48. Zero alerts có thể phản ánh vấn đề gì ngoài việc không có tấn công?
49. Canary end-to-end khác unit test của một helper như thế nào?
50. Precision và recall khác nhau; tại sao không suy recall từ số alert đúng?
51. Vì sao ground truth detection phải có cả benign cases và authorized simulations?
52. Những bước quan trọng trong triage runbook là gì?
53. Khi chưa có impact evidence, có nên gọi một incident `confirmed exploitation` không?
54. Khi nào cần containment, và vì sao không nên tự chặn mọi IP theo một signature?
55. Nếu xác nhận một SQL injection flaw, remediation nên thay đổi ở đâu?
56. Tại sao tắt logging không phải cách khắc phục false positives bền vững?
57. Sau khi deploy fix, cần kiểm những tests nào ngoài alert volume?
58. Có thể bảo vệ thông tin khách hàng trong SIEM bằng những lớp nào?
59. Nếu một service đã có WAF, có cần giám sát worker/process/AI tool boundaries không?
60. Làm thế nào một bài postmortem giúp nâng chất lượng rule, privacy và prevention cùng lúc?

## Kết luận

**Injection attempt alert** không phải cơ chế đoán rằng một chuỗi “giống payload” chắc chắn đã khai thác thành công. Đây là hệ thống **quan sát và phản ứng dựa trên bằng chứng**: thu những tín hiệu phù hợp ở edge, application, parser/query builder, database, worker và tool-action boundaries; chuẩn hóa event thành schema có version; giữ **outcome, confidence, context, actor/tenant scope, request/trace IDs**; phân tích tần suất, chuỗi hành vi và tác động; sau đó mới tạo thông báo có người nhận và runbook rõ.

Một pipeline đáng tin phải coi **log/event cũng là dữ liệu không tin cậy**: không thu raw payload/secrets khi không cần, giới hạn kích thước và cardinality, dùng structured logging, pseudonymization có quản trị, RBAC/retention, notification không lộ PII và kiểm health của collector/rule/delivery. Các rules cần cả **positive và negative tests**, kiểm dedup, actor isolation, time windows, late events, false positives, suppression/TTL, canary và end-to-end delivery. Với SQLi, XSS, XML, OS command hoặc prompt injection, **tín hiệu policy reject** không tự là bằng chứng exploit; hãy truy vết tới trust boundary và side effects trước khi phân loại sự cố.

Sau cùng, **monitoring bổ sung nhưng không thay phòng ngừa**. Dùng SQL parameterization, query structure allowlists, argument separation, output encoding/sanitization, disabled dangerous XML features và scoped tool authorization để bảo vệ trực tiếp; dùng cảnh báo để phát hiện regression, probing và dấu hiệu bypass rồi cải thiện ứng dụng. Chất lượng một hệ thống Injection attempt alert được đo bằng **khả năng tìm đúng điều quan trọng, phản ứng an toàn, không làm lộ dữ liệu và liên tục cải thiện những ranh giới đang được bảo vệ**, chứ không phải số lượng notification gửi đi.
