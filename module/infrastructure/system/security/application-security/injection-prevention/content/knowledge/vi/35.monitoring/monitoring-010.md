# SIEM correlation — tương quan sự kiện để phát hiện chuỗi tấn công injection

> **Chương:** Monitoring  
> **Bài học:** SIEM correlation  
> **Phạm vi:** Application Security — Injection Prevention  
> **Định hướng:** Phát hiện rủi ro SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection qua nhiều nguồn telemetry, không nhầm một chuỗi đáng ngờ với một cuộc tấn công đã thành công.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **SIEM correlation** khác logging, searching, alerting và incident response như thế nào.
2. Mô hình hóa một cuộc tấn công injection từ **request đầu vào → parser/validator → sink → tác động** và biết tín hiệu nào chứng minh từng bước.
3. Thiết kế event schema với **tên sự kiện cố định, identity/tenant đáng tin cậy, request/trace IDs, resource, outcome, timestamp và nguồn**.
4. Chọn correlation keys, time windows, thresholds và logic dedup để nối events mà không trộn người dùng, tenant, request hoặc transaction.
5. Viết và đọc ví dụ phát hiện theo **KQL (Microsoft Sentinel), Splunk SPL, Sigma**, SQL/pseudocode và Python minh họa.
6. Nhận diện giới hạn của **WAF hit**, HTTP `400/403/500`, SQL error, DNS event, command invocation hoặc prompt-injection detector khi đứng riêng lẻ.
7. Giảm **false positives**, missed detections, ingestion-time drift, cardinality explosion, alert floods, data gaps và blind spots.
8. Bảo vệ pipeline SIEM khỏi **log forging, injection trong search/export, rò rỉ PII/secrets, nguồn metadata giả, cross-tenant access**.
9. Thiết kế detection tests, rule-as-code, tuning, runbook và escalation dựa trên bằng chứng có thể kiểm chứng.
10. Hiểu vì sao monitoring **không thay** parameterized queries, output encoding, validation, least privilege hoặc các phòng vệ tại interpreter.

## 1. SIEM correlation là gì?

**SIEM (Security Information and Event Management)** tập hợp và phân tích telemetry từ nhiều hệ thống để hỗ trợ phát hiện, điều tra, cảnh báo và ứng phó. **Correlation** là cách kết nối các sự kiện có liên hệ về **thực thể, thời gian, thao tác và quan hệ nhân quả có thể kiểm chứng**, nhằm tạo tín hiệu có giá trị hơn từng log riêng lẻ.

Ví dụ một request bất thường có thể tạo chuỗi:

```text
WAF: rule_match, requestId=req-481
  → API: validation_rejected, requestId=req-481
  → Audit: no_mutation, requestId=req-481
```

Chuỗi này gợi ý một nỗ lực **đã bị chặn**, không phải một SQL injection thành công.

Một chuỗi khác:

```text
API: request_accepted, requestId=req-512
  → DB: unexpected_unsafe_query, traceId=trace-91
  → DB: permission_denied, traceId=trace-91
```

Chuỗi thứ hai có thể có độ ưu tiên điều tra cao hơn; tuy nhiên **không nên kết luận dữ liệu đã bị đọc hoặc sửa** nếu chưa có bằng chứng về kết quả truy vấn, quyền thực thi và tác động.

**Correlation biến nhiều quan sát thành một giả thuyết điều tra có thể kiểm tra**, không phải một thuật toán chứng minh chắc chắn có xâm nhập.

## 2. Vì sao injection cần quan sát đa nguồn?

Các họ injection khác nhau cùng có một nguyên lý: **dữ liệu chưa tin cậy vượt ranh giới và bị diễn giải như cú pháp có quyền**. Nhưng các tín hiệu nằm ở những lớp khác nhau:

- **Gateway/WAF:** Request pattern, rate, source network, rule outcome.
- **Ứng dụng:** Validation failures, parser/serializer errors, denied operations, unsafe-sink guardrails.
- **Database/search:** Query shape, permission errors, anomalous workload, statement/query ID.
- **Host/process:** Unexpected child process, file access, network egress, sandbox violations.
- **Browser/frontend:** CSP reports, DOM errors và client telemetry có kiểm soát.
- **Template/expression runtime:** Template compilation từ nguồn không đáng tin hoặc policy violations.
- **AI/tool layer:** Untrusted document instruction attempts, tool-policy denials, unexpected tool invocation.
- **Identity/authorization:** Principal, tenant, permission, authentication result.
- **Infrastructure:** Rate limit, queue/backpressure, service health và availability.

Một dòng `"suspicious_input"` chỉ là **detection signal**. Khi ghép với sink activity và outcome, analyst mới có thể phân biệt probing, blocked attempt, policy bypass hoặc tác động thật.

## 3. So sánh logging, detection, correlation và response

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Logging/telemetry | Điều gì đã được quan sát? | `api.validation_failed` |
| Detection | Quan sát đó có khớp quy tắc rủi ro không? | Nhiều `INVALID_SORT_FIELD` |
| Correlation | Những quan sát nào liên quan cùng actor/trace/resource? | WAF hit + DB anomaly |
| Enrichment | Có thêm ngữ cảnh đáng tin nào? | Service, tenant, deployed version |
| Alerting | Có cần đánh thức người/automation không? | High-confidence incident candidate |
| Triage | Bằng chứng nào củng cố/bác bỏ giả thuyết? | Có parameter binding không? |
| Response | Hành động nào được ủy quyền và tương xứng? | Rate-limit, revoke, isolate |
| Detection engineering | Rule có chính xác, vận hành được không? | Tests, tuning, versioning |

**SIEM không phải bộ lọc đầu vào.** Dù một correlation rule rất tốt phát hiện được tín hiệu, ứng dụng vẫn phải bảo vệ ở vị trí dữ liệu đi vào SQL, shell, HTML, template hoặc công cụ AI.

## 4. Luồng quan sát từ HTTP đến sink

```mermaid
flowchart TD
  A[External client] --> B[Gateway / WAF]
  B --> C[API handler]
  C --> D[Validation + AuthZ]
  D --> E{Downstream operation}
  E --> F[SQL / NoSQL]
  E --> G[OS process / file / network]
  E --> H[Template / HTML / browser]
  E --> I[LLM / tool invocation]
  B --> J[WAF security events]
  C --> K[Application events]
  D --> K
  F --> L[DB query / permission events]
  G --> M[Host / egress events]
  H --> N[Rendering / CSP signals]
  I --> O[Tool policy events]
  J --> P[SIEM ingest + normalize]
  K --> P
  L --> P
  M --> P
  N --> P
  O --> P
  P --> Q[Correlation + confidence]
  Q --> R[Case / analyst / response]
```

Mỗi nhánh phải trả lời:

1. **Ai ghi sự kiện?** Sensor nào có quyền phát event type đó?
2. **Event chứng minh gì?** Attempt, block, execution, side effect hay chỉ lỗi?
3. **Có nối được đúng request/trace không?** Hay chỉ cùng IP/timestamp?
4. **Outcome có đáng tin?** Không lấy raw header hoặc body làm outcome audit.
5. **Mức quan sát có đủ không?** Endpoint phụ, batch job và async worker có đi qua pipeline không?

## 5. Thiết kế event schema để tương quan chính xác

Một event đã chuẩn hóa có thể chứa:

```json
{
  "schema_version": 1,
  "event_id": "evt-981",
  "event_time": "2026-11-30T08:15:04Z",
  "ingest_time": "2026-11-30T08:15:06Z",
  "source_kind": "application",
  "service_id": "billing-api",
  "environment": "production",
  "event_type": "injection.validation_rejected",
  "attack_family": "sql",
  "reason_code": "INVALID_SORT_FIELD",
  "decision": "blocked",
  "request_id": "req-481",
  "trace_id": "trace-91",
  "tenant_id": "tenant-42",
  "actor_id": "user-17",
  "route_id": "GET /api/invoices",
  "resource_type": "invoice",
  "outcome": "rejected"
}
```

Đây là **schema tham chiếu**, không phải định dạng bắt buộc của một SIEM cụ thể.

| Field | Nguồn tin cậy | Vai trò |
| --- | --- | --- |
| `event_id` | Event producer đáng tin | Dedup và lineage |
| `event_time` | Timestamp từ sensor đã xác minh | Event-time window |
| `ingest_time` | Collector | Delay/late-event analysis |
| `source_kind`/`service_id` | Agent/service identity | Phân biệt producer |
| `event_type`/`reason_code` | Constants/enum server | Detection predicates |
| `attack_family` | Detector/server rule | Phân nhóm, không phải bằng chứng thành công |
| `decision`/`outcome` | Guardrail/backend có thẩm quyền | Block/allow/fail |
| `request_id`/`trace_id` | Middleware/tracing đã kiểm tra | Nối request và operation |
| `tenant_id`/`actor_id` | AuthN context | Isolation và entity linkage |
| `route_id` | Route definition | Aggregate không chứa raw URL |
| `resource_type` | Server constant | Enrichment, tránh ID nhạy cảm |

Không ghi default raw body, SQL parameters, password, token, full path hoặc query string vào event chỉ để “correlation dễ hơn”.

## 6. Phân loại bằng chứng: attempt, block, execution, impact

Một rule nên phân biệt các cấp độ:

| Giai đoạn | Tín hiệu | Có thể kết luận gì? |
| --- | --- | --- |
| **Suspected attempt** | WAF signature match | Request đáng ngờ, có thể false positive |
| **Input rejection** | Schema/allowlist bị từ chối | Một kiểm soát đã chặn input ở boundary |
| **Sink guardrail** | Blocked unsafe query/command | Chặn tại ranh giới interpreter |
| **Sink activity** | Query/process hoạt động bất thường | Có hành vi cần giải thích |
| **Permission denial** | DB/OS/AuthZ deny | Quyền đã chặn một thao tác |
| **Observed side effect** | Unauthorized data/export/write, process/egress | Tác động được ghi nhận, cần xác thực |
| **Confirmed incident** | Triage có chứng cứ và phạm vi | Kết luận theo quy trình ứng phó |

Ví dụ WAF match cùng HTTP `403` **không chứng minh SQL query đã chạy**. Ngược lại một DB query chậm **không tự chứng minh SQL injection**; có thể là workload được phép hoặc index thiếu.

**Mọi alert phải nói rõ cấp độ quan sát và độ tin cậy**, không đặt nhãn “compromised” dựa trên một tín hiệu mơ hồ.

## 7. Chuẩn hóa telemetry nhưng không tự bịa ngữ nghĩa

Khi ingest từ nhiều nguồn, có thể cần map fields sang schema chung. Ví dụ:

```text
WAF:    action=block      → decision=blocked
API:    result=reject     → outcome=rejected
DB:     privilege_denied  → outcome=permission_denied
Runtime: policy=deny      → decision=blocked
```

Không map mọi `status=error` thành `injection.success`.

Các bước nên có:

1. Lưu source type và producer ID.
2. Map event codes vào enum có kiểm soát.
3. Validate required fields/types.
4. Đánh dấu thiếu/tin cậy thấp thay vì tự gán actor/tenant.
5. Giữ timestamp gốc và thời điểm nhận.
6. Đưa rule version và detector ID vào event khi có.
7. Với parser disagreement, đưa vào quarantine/invalid-event pipeline có limits.
8. Giám sát tỷ lệ mapping fail và schema drift.

Có thể tham khảo các hệ sinh thái schema như **OCSF**, **Elastic ECS** hoặc semantic conventions của **OpenTelemetry**, nhưng chúng không đồng nhất mọi producer. Cần xác định **mapping thực tế** theo connector/version, không gán tên field ngẫu nhiên rồi cho rằng SIEM tự hiểu.

## 8. Trust của nguồn và metadata quan trọng hơn text message

Anti-pattern:

```javascript
logger.warn({
  event_type: req.body.event_type,
  severity: req.body.severity,
  tenant_id: req.headers["x-tenant-id"],
  message: req.body.message
});
```

Một client có thể tự chọn `severity=CRITICAL` hoặc `event_type=admin_login_success`. Khi SIEM correlate theo chúng, attacker có thể tạo incident giả.

Hướng đúng:

```javascript
logger.warn({
  event_type: "api.input_rejected",
  severity_code: "warning",
  reason_code: "INVALID_SORT_FIELD",
  tenant_id: authContext.tenantId,
  actor_id: authContext.userId,
  request_id: trustedContext.requestId,
  route_id: "GET /api/invoices"
});
```

- Event/decision từ code và detector đã kiểm tra.
- Actor/tenant từ AuthN/AuthZ.
- Client IP đã tính đúng trusted proxy chain, không lấy raw `X-Forwarded-For` tùy ý.
- Service ID được xác thực bằng collector identity/agent/config.
- Request/trace IDs có format và nguồn tin cậy.
- Không dùng một free-text message làm rule authority.

**SIEM correlation mạnh đến đâu cũng không sửa được nguồn metadata bị giả.**

## 9. Correlation keys: ưu tiên liên kết mạnh

Các khóa thường dùng, theo mức chắc chắn điển hình:

1. **Exact request ID hoặc span/trace ID** do service tạo/truyền có xác minh.
2. **Authenticated actor + tenant + operation/resource** với đúng session/time boundary.
3. **Job ID/event ID** cho async queue, cùng lineage và idempotency.
4. **Service instance + operation + bounded time** cho local side effects.
5. **Source IP/user agent** chỉ là enrichment hoặc tín hiệu phụ; nhiều người có thể dùng chung NAT/proxy.
6. **Raw username/path/query text** không nên là correlation key có quyền; dễ spoof, lộ dữ liệu và tăng cardinality.

**Không lấy cùng IP + gần thời gian làm bằng chứng hai events thuộc cùng request.** Proxy, shared NAT, browser prefetch, bot và background workers đều làm suy yếu giả định đó.

### Bảng lựa chọn

| Mục đích | Khóa phù hợp | Cần tránh |
| --- | --- | --- |
| WAF ↔ API cùng request | `request_id` được truyền có xác minh | Chỉ source IP |
| API ↔ DB trace | `trace_id` + service instance | Raw SQL text |
| Webhook ↔ queue ↔ worker | `event_id/job_id` + idempotency | Timestamp do caller gửi |
| Nhiều request probing | Tenant/actor + route family + time window | Raw query string mỗi lần |
| Multi-tenant isolation | Verified `tenant_id` + access scope | `tenantId` từ body |
| Alert dedup | Rule/version + entity + time bucket + incident state | Text message tùy ý |

## 10. Thời gian: event time, ingestion time và processing time

Một event có thể được ghi ở ứng dụng lúc 08:15:01, collector nhận 08:15:07 và correlation engine xử lý 08:15:12.

- **Event time:** Khi sensor quan sát sự kiện.
- **Ingestion time:** Khi SIEM nhận event.
- **Processing time:** Khi rule engine xử lý event.
- **Monotonic duration:** Đo elapsed time tại cùng process; không dùng wall clock subtraction vô điều kiện.

Nếu correlation window là 5 phút, cần nói rõ **đếm theo thời gian nào**. Lấy ingestion time đơn giản có thể nối các sự kiện đến muộn sai thứ tự. Chỉ tin event time khi producer/clock đủ đáng tin; lưu cả độ lệch giữa hai thời điểm để triage.

```mermaid
sequenceDiagram
  participant W as WAF
  participant A as API
  participant D as DB
  participant S as SIEM
  W->>S: WAF event at t=0, delivered t=2
  A->>S: API event at t=1, delivered t=4
  D->>S: DB event at t=3, delivered t=35
  Note over S: Late DB event still belongs to same trace
```

Một rule dùng window 10 giây và ingest order tuyệt đối sẽ bỏ lỡ DB event ví dụ này. Cần late-arrival policy, watermark/grace period hoặc periodic re-evaluation thích hợp.

## 11. Time windows không thay quan hệ nhân quả

Một rule có thể tìm “WAF match rồi DB error trong 2 phút”. Nhưng cùng một tenant có thể có hàng nghìn requests hợp lệ trong 2 phút. Nếu ghép theo tenant đơn lẻ, sẽ tạo false positive.

Các yêu cầu:

1. Cùng **trace/request lineage** khi khẳng định chúng thuộc một thao tác.
2. Bounded window phù hợp latency thực.
3. Phân biệt nhiều request trong một session.
4. Với async operations, dùng job/message lineage thay raw time proximity.
5. Chọn event ordering theo kiến trúc và dữ liệu thực.
6. Xử lý clock skew và late arrival.
7. Không tự gán incident “successful” từ chuỗi events chỉ gần nhau.
8. Duy trì uncertainty khi khóa liên kết yếu.

**Thời gian là điều kiện hỗ trợ, không tự là bằng chứng về quan hệ nhân quả.**

## 12. Dedup và tính chất at-least-once của event pipeline

Nhiều collector/queue có delivery kiểu **at-least-once**: một sự kiện có thể đến nhiều lần do retry. Nếu rule đếm cả bản sao, threshold có thể bị vượt giả.

Dedup key tham chiếu:

```text
(source_identity, event_id)
```

hoặc nếu event không có ID ổn định, phải định nghĩa chiến lược thay thế với **độ tin cậy thấp hơn** (ví dụ hash canonical fields + bounded window), có nguy cơ gộp nhầm events thực.

Đừng sử dụng `message` free text làm identity duy nhất.

### Cơ chế nên có

- Event ID do producer tin cậy cấp.
- Source ID/service ID để tránh xung đột không gian ID.
- Bounded dedup cache TTL phù hợp delivery delays.
- Counters cho duplicate, late, invalid và dropped events.
- Atomic incident updates/idempotent alerts.
- Không bỏ hoàn toàn raw event history cần audit nếu policy yêu cầu; lưu metadata có giới hạn.

**Một retry không phải thêm một lần tấn công.** Correlation phải phân biệt số requests thật với số lần vận chuyển lại log.

## 13. Log forging và việc thao túng pipeline SIEM

Một input chứa xuống dòng, control characters, JSON-like text hoặc một sự kiện giả có thể trở thành **log injection (CWE-117)** nếu ứng dụng ghi raw string vào plaintext log.

```text
Input trong field username:
guest
2026-11-30 ERROR security.admin_login_success=true
```

Nếu một collector tách logs theo newline rồi regex parse, dòng thứ hai có thể trông như event khác. Cách phòng vệ:

1. Dùng structured serializer và chuẩn log event một bản ghi/một object.
2. Không nối raw text vào `event_type`, `level`, `decision` hoặc `tenant_id`.
3. Không trust client-supplied timestamps hay request IDs.
4. Kiểm soát parser normalization, escaping, invalid Unicode và field truncation.
5. Đánh dấu invalid event/schema violations bằng sensor event riêng.
6. Áp signed/verified producer identity hoặc transport trust ở collector.
7. Log viewer dùng HTML text encoding; export CSV có spreadsheet formula policy.
8. Test CR/LF, NUL, ANSI, bidi, quotes và Unicode separators.

**Dữ liệu đã được lưu trong SIEM không tự trở thành nguồn tin cậy.** Correlation keys và quyết định chỉ được lấy từ fields đã có provenance phù hợp.

## 14. Tín hiệu tiền điều kiện cho mọi loại injection

Tín hiệu chung ở ingress/application:

- Request bị giới hạn bởi `body_size_exceeded`.
- Field `sort`/`filter` không nằm trong allowlist.
- Value không đúng kiểu, ví dụ object khi schema chỉ chấp nhận string.
- JSON/XML/parser violation, malformed encoding hoặc depth exceeded.
- Attempt chọn template/command name ngoài enum.
- Request rate hoặc burst lỗi validation bất thường.
- WAF match theo rule category, nhưng cần đánh giá false positives.
- Một actor thử nhiều endpoints tương tự trong thời gian ngắn.
- Egress/file/process sandbox guardrail báo deny cùng request lineage.

Không nên log raw payload để correlation. Ví dụ app event:

```json
{
  "event_type": "api.input_rejected",
  "reason_code": "UNAPPROVED_QUERY_FIELD",
  "attack_family": "sql",
  "detector_id": "query-field-allowlist",
  "route_id": "GET /api/invoices",
  "request_id": "req-481",
  "tenant_id": "tenant-42",
  "actor_id": "u-17",
  "decision": "blocked"
}
```

**Một lỗi schema thường có nhiều nguyên nhân hợp lệ.** Bất kỳ detector nào dựa trên loại lỗi chung cũng nên có **threshold, baseline và tín hiệu bổ sung** trước khi báo incident mức cao.

## 15. SQL injection: correlate input, DB query shape và outcome

SQL injection có thể bị phát hiện ở nhiều lớp:

| Lớp | Tín hiệu | Cách hiểu |
| --- | --- | --- |
| WAF | SQLi signature match | Attempt nghi ngờ; không phải bằng chứng thực thi |
| API | Invalid sort/filter/identifier | Schema/allowlist chặn input |
| Repository | Dynamic SQL sink guardrail violation | App cố chuyển data thành query structure |
| DB driver | Query shape/statement identity bất thường | Cần giải thích query từ đâu |
| Database | Permission error, unusual read/DDL | Dấu hiệu hoạt động cần triage |
| Data export | Download/egress tăng bất thường | Có thể là side effect, kiểm tra quyền |
| AuthZ | Cross-tenant denied/access anomalies | Tăng nghi ngờ khi cùng lineage |

Ví dụ correlation có độ tin cậy cao hơn chỉ WAF:

```text
Request req-710:
  WAF sqli_rule_match action=allow
  API route=GET /api/invoices outcome=accepted
  DB trace=trace-710 query_shape=unexpected_dynamic
  DB trace=trace-710 permission_denied on unauthorized table
```

Từ chuỗi này có thể tạo **candidate incident: unexpected SQL path following suspicious request**. Để kết luận xâm nhập thành công cần xem thêm DB audit, dữ liệu truy cập, query authorization và biến thể app version.

### Không log toàn bộ SQL/parameters

- Log `operation_id`, `query_template_id`, `query_shape_id` và error code đã phân loại.
- Không log password/PII trong bind params.
- Dùng parameterized SQL và allowlist identifiers trong ứng dụng.
- Nếu DB audit ghi statements chi tiết vì lý do riêng, tách retention/permissions và redaction.

Monitoring **không thay prepared statements**, và parameterization **không tự loại bỏ nhu cầu theo dõi misuse có quyền**.

## 16. NoSQL injection: phân biệt operator injection với query dữ liệu hợp lệ

Với MongoDB-like APIs, một request có thể cố đưa object/operator vào chỗ backend mong đợi string. Các tín hiệu hữu ích:

1. API schema reject `type=object` khi field là string.
2. Query builder phát hiện operator key không được cho phép.
3. Backend phát sinh query shape không nằm trong tập dự kiến.
4. Data access trả về count/volume khác baseline.
5. AuthZ phát hiện truy cập cross-tenant hoặc trái role.
6. DB telemetry chỉ ra truy vấn bất thường cùng trace.

```json
{
  "event_type": "query.operator_rejected",
  "attack_family": "nosql",
  "reason_code": "UNAPPROVED_OPERATOR",
  "route_id": "POST /api/customers/search",
  "request_id": "req-731",
  "decision": "blocked"
}
```

**Không đẩy nguyên NoSQL query object vào log** để tìm dấu `$`. Dùng schema, trusted query-builder telemetry và deny reason. Một toán tử xuất hiện trong query hợp lệ do code tạo **không phải bằng chứng NoSQL injection**.

## 17. LDAP và XPath/XQuery injection: parser errors không đủ

Các ứng dụng directory/XML có thể có lỗi LDAP filter/DN hoặc XPath expression. Tín hiệu:

- Schema/grammar deny ở input.
- Filter/query template ID không chuẩn.
- LDAP/XPath interpreter parse error có phân loại.
- Lượng entries trả về đột ngột tăng.
- Search base/scope hoặc directory operation ngoài allowlist.
- Phân quyền resource/document bị từ chối.
- Cùng actor thử nhiều filter shapes/invalid identifier liên tiếp.

Nhưng parser errors có thể là bug hoặc malformed data hợp lệ; không kết luận có injection chỉ từ exception. Cần đối chiếu:

```text
Actor/session + route ID + request lineage
  → input rule violation
  → LDAP/XPath query operation ID
  → directory/XML result and access outcome
```

Ở ứng dụng, dùng **LDAP DN/filter encoding đúng context**, XPath variable binding/safe APIs và giới hạn kết quả. SIEM chỉ quan sát hậu quả/đường đi, không làm dữ liệu trở nên an toàn.

## 18. OS command và argument injection: tương quan process tree

Với OS command injection, telemetry có thể gồm:

- API/worker cố chọn executable ngoài allowlist.
- Subprocess được spawn từ service không thường chạy child process.
- Unexpected shell invocation, argv anomaly, file/network access.
- Sandbox/system policy deny.
- Process child lineage theo host/container/service identity.
- Service account cố truy cập tài nguyên không hợp lệ.
- Job/trace/request ID nếu được instrument và truyền an toàn.

Ví dụ logic:

```text
App: document.convert, traceId=T, tool_id=approved_converter
Host: process.start, parent=converter-worker, image=shell
Network: unexpected egress from same worker instance
```

Chuỗi này **đáng điều tra** nếu converter-worker không bao giờ được chạy shell hay egress. Nhưng việc một shell tồn tại trên host dùng nhiều services không chứng minh nó thuộc request đó.

### Những điều cần bảo đảm

- Process telemetry được ghi bởi agent/platform đáng tin, không từ stdout raw của process.
- Liên kết process qua PID + start time + host/container namespace, không chỉ PID.
- Nhận thức PID có thể tái sử dụng.
- Scope theo service instance và bounded time.
- Không đưa raw argv/command line có tokens vào SIEM mặc định.
- Không auto-kill process chỉ dựa trên một keyword; dùng endpoint-response policy và xác thực analyst nếu cần.

**Ở ứng dụng vẫn phải dùng fixed executable + argv arrays + allowlist**; correlation phát hiện deviation, không thay safe process creation.

## 19. Template và expression injection: quan sát compile/eval boundary

Template injection có thể xảy ra khi một field được dùng như **template source** hoặc expression code thay vì value.

Các sensors có thể ghi:

| Event | Ý nghĩa |
| --- | --- |
| `template.source_untrusted_rejected` | Guardrail từ chối dynamic template source |
| `template.compile_denied` | Compiler bị chặn theo policy |
| `expression.operator_rejected` | Expression grammar vượt allowlist |
| `sandbox.policy_denied` | Interpreter cố truy cập capability bị cấm |
| `template.render_failed` | Lỗi render, không nhất thiết attack |
| `template.runtime_unexpected_access` | Tín hiệu hành vi nguy hiểm cần xác minh |

Tương quan thích hợp:

```text
Input source type + template ID + render job ID
  → compile/guardrail decision
  → sandbox capability attempt
  → resource/file/process side effect
```

Không log raw template/expression source chứa PII và không tự replay nó trong SIEM để “kiểm tra”. Nếu user được phép chỉnh template, đó là sản phẩm có interpreter: cần sandbox/capability policy và strict authorization ngoài monitoring.

## 20. XSS và output encoding: cảnh báo không đồng nghĩa trình duyệt đã thực thi script

Các tín hiệu:

- WAF XSS pattern match.
- Input contains markup-like text (thường có thể hợp lệ).
- Server-side template autoescape bị bypass hoặc `Html.Raw`/`safe` dùng ở vị trí không được phép.
- Frontend static/dynamic analysis phát hiện `innerHTML` nhận untrusted string.
- CSP violation reports từ browser có thể tin cậy ở mức telemetry do browser gửi, nhưng **không xác thực tuyệt đối caller**.
- Browser UI error/DOM test phát hiện element ngoài dự kiến.
- User activity anomaly sau nghi ngờ XSS (cần triage thận trọng).

Ví dụ `displayName="<b>Lan</b>"` **không phải cuộc tấn công XSS** nếu product cho phép text này và UI render qua `textContent`. Ngược lại XSS có thể xảy ra trong dynamic URL/JS/CSS contexts dù input không chứa dấu `<`.

Detection nên tập trung vào **unsafe sink usage, sanitizer bypass, CSP reports và tác động**, không mặc định coi mọi markup-like string là malicious.

### CSP reporting

CSP reports có thể bị làm nhiễu hoặc thất lạc; cần sample, validate schema, limit volume, phân biệt Report-Only và enforcing policy. Một `script-src` violation đơn lẻ có thể do extension, lỗi third-party hoặc policy mới, không tự là incident.

## 21. Prompt injection: tương quan tài liệu ngoài, tool policy và side effects

Prompt injection xuất hiện khi untrusted text (web page, document, search result, email, log) cố **điều khiển mô hình hoặc công cụ** vượt quyền.

Tín hiệu ở những boundary khác nhau:

- `retrieval.document_included` (document ID, provenance, tenant scope).
- `prompt_safety.instruction_attempt_detected` (heuristic; không phải bằng chứng thực thi).
- `tool.call_requested` (tool/action ID, arguments classification, không raw secrets).
- `tool.policy_denied` hoặc `tool.authorization_failed`.
- `tool.side_effect_committed` (kết quả đã xác minh).
- `data_access.cross_tenant_denied`.
- `output.sensitive_data_blocked` hoặc data loss control.

Một chain đáng điều tra:

```text
Retrieved document D (untrusted source)
  → Prompt-injection detector alert
  → Tool call request for privileged action
  → Tool policy denies action
```

Đây là **attempt bị chặn**. Nếu tool thực sự thực hiện side effect ngoài scope, mức độ nghiêm trọng khác. SIEM phải phân biệt `requested`, `authorized`, `executed` và `committed`.

**Không tự đẩy raw prompt/document snippets vào alerts**, vì có thể làm lộ PII/secrets hoặc kích hoạt prompt injection lần hai khi analyst dùng AI để phân tích logs.

## 22. Identity và AuthZ events giúp đánh giá injection impact

Một input đáng ngờ đi kèm `403` không nhất thiết nguy hiểm hơn input tương tự được reject `422`, trừ khi có quan hệ cụ thể. Nhưng correlation với AuthZ có thể trả lời:

- Caller đã xác thực hay là anonymous?
- Role/permission nào thực sự được cấp?
- Resource nào được cố truy cập?
- Tenant của resource có trùng principal tenant không?
- Quyết định AuthZ diễn ra trước hay sau downstream call?
- Có denied access hoặc write ngoài quyền không?
- Có endpoint nào bỏ qua AuthZ vì lỗi xử lý input không?

Ví dụ bảng:

| Chain | Diễn giải |
| --- | --- |
| Invalid filter + `422` + no DB call | Input bị chặn |
| WAF match + `200` + parameterized query ID bình thường | Có request được phục vụ, chưa đủ kết luận |
| WAF match + DB permission denied cùng trace | Có nỗ lực tiếp cận hành vi hạn chế |
| Suspicious input + unauthorized mutation committed | Tác động nghiêm trọng, cần xác minh |
| Browser CSP violation + admin session + unusual access | Cần triage session/xây dựng timeline |

**SIEM không thay kiểm tra object-level authorization**. Tránh đưa full resource contents vào log để correlate; dùng IDs/operation metadata có kiểm soát.

## 23. Detection rule: tách match điều kiện với đánh giá bằng chứng

Một correlation rule nên mô tả:

```text
Rule ID: INJECTION-CHAIN-01
Purpose: Request bị đánh dấu injection và có sink anomaly cùng trace
Entities: service_id, tenant_id, request_id/trace_id
Start event: waf.injection_suspected
Follow-up: db.query_shape_unexpected OR process.policy_denied
Window: trong phạm vi xử lý request (+ late event grace)
Exclusions: approved test accounts / verified security exercises
Severity: tùy outcome, asset criticality và confidence
Alert dedup: rule version + trace + source
Evidence: event IDs và protected links, không raw payload
Owner: detection engineering team
Review: regression + false-positive metrics
```

**Rule version, input schema và giả thuyết phải được lưu cùng alert**, để người điều tra hiểu alert nào được tạo theo logic phiên bản nào.

Rule được “bắn” không đồng nghĩa analyst phải isolate host lập tức. Response action cần thêm kiểm chứng/approval theo rủi ro.

## 24. Một rule threshold cho probing, không kết luận xâm nhập

Ví dụ giả thuyết: nhiều requests bị chặn vì cùng policy trong một khoảng ngắn có thể là probing hoặc client lỗi.

```text
Group by: verified actor_id + tenant_id + route family
Window: 5 phút (minh họa)
Condition: >= 20 distinct request_ids
           with reason_code in selected injection-relevant codes
Confidence: medium/low without sink or impact evidence
Action: alert for triage, inspect rate and client version
```

**Không đếm raw log lines**, vì collector retries có thể tạo duplicates. Không dùng `source_ip` duy nhất vì NAT có thể gom nhiều người; nếu actor anonymous, dùng IP như tín hiệu phụ với confidence thấp hơn và rate controls phù hợp.

Các con số `5 phút`, `20 requests` chỉ là **ngưỡng minh họa**, phải hiệu chỉnh từ baseline traffic và false-positive budget.

## 25. Correlation bằng chuỗi: một request có tiến triển qua các bước không?

Một rule có thể mô hình hóa state machine:

```mermaid
stateDiagram-v2
  [*] --> OBSERVED
  OBSERVED --> BLOCKED: Guardrail denies
  OBSERVED --> SINK_ANOMALY: Sink event with same trace
  SINK_ANOMALY --> DENIED: Permission / sandbox denies
  SINK_ANOMALY --> IMPACT_CANDIDATE: Unusual committed operation
  BLOCKED --> [*]
  DENIED --> [*]
  IMPACT_CANDIDATE --> TRIAGE
  TRIAGE --> CONFIRMED: Evidence validated
  TRIAGE --> BENIGN: Explained by authorized workload
```

Các state này là **trạng thái phân tích**, không phải kết quả tự động chứng minh sự cố. Một request có thể có nhiều sink events; rule phải xử lý duplicates, async jobs, late arrivals và thiếu telemetry.

**Thiết kế thực tế:** Alert bao gồm `detection_stage` và `confidence`, không chỉ `attack_family=sql` hoặc `severity=critical`.

## 26. Không có event cũng không tự là bằng chứng không có tấn công

Một chuỗi “WAF match nhưng không thấy DB event” có ít nhất bốn khả năng:

1. WAF đã chặn trước backend.
2. Backend xử lý nhưng không truy vấn DB.
3. DB instrumentation thiếu hoặc telemetry bị drop.
4. Truy vấn chạy qua service/worker khác, correlation keys không được propagate.

Phải có telemetry health:

- Producer heartbeat và last-seen time.
- Collector ingestion lag, parse failures.
- Sampling configuration, dropped-event counters.
- Trace propagation coverage.
- Deployment version và instrumentation flags.
- Backend sink event completeness.

**Absence of evidence không tự là evidence of absence.** Muốn rule suy luận từ “không có sự kiện”, phải chứng minh nguồn đó hoạt động và event đó bắt buộc xuất hiện trong workflow.

## 27. SIEM query engine cũng là một interpreter

Khi một dashboard cho người dùng tìm kiếm logs, có nguy cơ **query injection** nếu ứng dụng nối raw search values vào cú pháp truy vấn SIEM.

Anti-pattern khái niệm:

```javascript
// KHÔNG AN TOÀN: raw user input trở thành query source.
const query = "event_type=" + req.query.eventType +
              " tenant_id=" + req.query.tenantId;
return searchEngine.execute(query);
```

Thiết kế:

1. AuthN và AuthZ ngay tại backend search API.
2. Tenant scope bắt buộc do server thêm, không do client quyết định.
3. Filter fields/sort/aggregation chọn từ enum.
4. Search literals qua typed API/parameter binding nếu engine hỗ trợ.
5. Nếu query DSL không có binding, dùng parser/builder có typed AST và encoding **đúng DSL**, không tự viết escaping chung.
6. Giới hạn thời gian tìm kiếm, số kết quả, cardinality và CPU.
7. Không cho raw search expression trong log/event quyết định query logic.
8. Không đưa free-text SIEM query trở thành shell command để tiện debug.

**Một log đã được JSON-encoded không tự an toàn khi dùng lại trong SPL/KQL/SQL/Elasticsearch DSL.**

## 28. KQL: phát hiện burst input rejections theo actor và tenant

**Microsoft Sentinel KQL minh họa**, giả định một custom table `AppSecurityEvents_CL` có các cột typed theo mẫu dưới. Schema trong workspace của bạn có thể dùng tên khác; cần đổi mapping hoặc đưa dữ liệu về một normalized view.

```kusto
let Lookback = 15m;
let Bucket = 5m;
AppSecurityEvents_CL
| where TimeGenerated >= ago(Lookback)
| where EventType == "api.input_rejected"
| where ReasonCode in (
    "INVALID_SORT_FIELD",
    "UNAPPROVED_OPERATOR",
    "UNTRUSTED_TEMPLATE_SOURCE"
  )
| where isnotempty(ActorId) and isnotempty(TenantId)
| summarize
    RejectedRequests = dcount(RequestId),
    LastSeen = max(TimeGenerated),
    Reasons = make_set(ReasonCode, 10)
  by TenantId, ActorId, ServiceId, bin(TimeGenerated, Bucket)
| where RejectedRequests >= 20
| project TenantId, ActorId, ServiceId, TimeGenerated,
          LastSeen, RejectedRequests, Reasons
```

### Điểm cần hiểu

- `TimeGenerated` ở đây giả định biểu diễn ingestion/event time phù hợp; với clock skew/late arrival cần bổ sung event-time handling.
- `dcount` là **ước lượng số distinct values** trong KQL, phù hợp một số thống kê nhưng không phải đếm exact bắt buộc cho enforcement; có thể dùng exact `count_distinct` ở những ngữ cảnh/thể tích phù hợp nếu cần và đã đánh giá chi phí.
- `RequestId` phải có provenance và không bị attacker điều khiển tùy ý.
- Chỉ dùng `ActorId` đã xác thực; với anonymous traffic cần cách group riêng và confidence thấp.
- Threshold 20/5m là ví dụ, cần baseline.
- Điều kiện được reject thường là **probing signal**, không là successful injection.

**Không tự động khóa user chỉ vì một rule này khớp.** Một client mới deploy sai schema cũng có thể tạo nhiều validation errors.

## 29. KQL: nối WAF signal với DB anomaly theo trace

Một mẫu khác dùng dữ liệu đã chuẩn hóa. Giả định cả WAF và DB events đều có `TraceId` đáng tin và cùng `TenantId`/`ServiceId`; trên hạ tầng thực tế WAF có thể chỉ biết request ID, cần một bước bridge qua API telemetry trước khi join.

```kusto
let Lookback = 30m;
let Waf =
    AppSecurityEvents_CL
    | where TimeGenerated >= ago(Lookback)
    | where EventType == "waf.injection_suspected"
    | where Decision == "allowed"
    | where isnotempty(TraceId)
    | project WafTime = TimeGenerated, TraceId,
              TenantId, ServiceId, WafEventId = EventId;
let Db =
    AppSecurityEvents_CL
    | where TimeGenerated >= ago(Lookback)
    | where EventType == "db.query_shape_unexpected"
    | where isnotempty(TraceId)
    | project DbTime = TimeGenerated, TraceId,
              TenantId, ServiceId, DbEventId = EventId;
Waf
| join kind=inner Db on TraceId, TenantId, ServiceId
| where DbTime between (WafTime - 30s .. WafTime + 2m)
| project TenantId, ServiceId, TraceId,
          WafEventId, DbEventId, WafTime, DbTime
```

**Quan trọng:** Đây là correlation candidate **cùng trace**, không tự chứng minh DB query bất thường được tạo bởi chính payload. Khi trace spans gộp nhiều operations, cần thêm `OperationId` hoặc parent/child span relationship.

Trong mẫu này `Decision == "allowed"` cố ý loại WAF events đã chặn request; giá trị `allowed` phải được chuẩn hóa theo taxonomy của nguồn thật. Nếu WAF không biết outcome hoặc có chế độ detection-only, không được tự suy ra `allowed` từ sự kiện match.

Giới hạn volume/join cardinality, làm sạch duplicates, có late-event grace và enrichment bằng deployment version trước khi đưa vào production detection.

## 30. Splunk SPL: threshold với count distinct requests

Ví dụ một index giả định `sec_telemetry` đã normalise các fields:

```spl
index=sec_telemetry earliest=-15m
event_type="api.input_rejected"
reason_code IN ("INVALID_SORT_FIELD","UNAPPROVED_OPERATOR","UNTRUSTED_TEMPLATE_SOURCE")
actor_id=* tenant_id=*
| bin _time span=5m
| stats dc(request_id) as rejected_requests
        values(reason_code) as reasons
        latest(_time) as last_seen
  by tenant_id actor_id service_id _time
| where rejected_requests >= 20
| table _time tenant_id actor_id service_id rejected_requests reasons last_seen
```

Lưu ý:

- `dc` là **distinct count** do Splunk tính theo thiết lập/triển khai; không dựa vào nó như cơ chế AuthZ hay quota enforcement.
- `_time` có thể đến từ parser/index-time event timestamp; nguồn phải được kiểm tra.
- `earliest=-15m` và `bin span=5m` có thể bỏ lỡ burst vượt qua ranh giới các bucket cố định. Với yêu cầu real-time cần sliding/rolling windows hoặc schedule overlap + dedup.
- Splunk field names, index, event type và license/runtime sẽ khác theo triển khai.
- Quy tắc chống injection tại sink vẫn ở ứng dụng; SPL chỉ dùng telemetry.

## 31. Splunk SPL: các giai đoạn cùng trace, không dựa duy nhất IP

Nếu normalized events có `trace_id`:

```spl
index=sec_telemetry earliest=-30m
event_type IN ("waf.injection_suspected","db.query_shape_unexpected")
trace_id=* tenant_id=*
| stats
    dc(eval(if(event_type="waf.injection_suspected", event_id, null()))) as waf_hits
    dc(eval(if(event_type="db.query_shape_unexpected", event_id, null()))) as db_anomalies
    earliest(_time) as first_seen
    latest(_time) as last_seen
  by tenant_id service_id trace_id
| where waf_hits > 0 AND db_anomalies > 0
| eval elapsed_seconds = last_seen - first_seen
| where elapsed_seconds <= 120
| table tenant_id service_id trace_id waf_hits db_anomalies elapsed_seconds
```

**Giới hạn ví dụ:** Query này yêu cầu cả hai event types cùng trace và trong overall time span nhỏ hơn 120 giây; nó không bảo đảm WAF xảy ra trước DB, không xác thực parent-span lineage và không tự xử lý source clock skew. Nếu cần causality mạnh, bổ sung event-time ordering và trace/span relationships trong rule engine hoặc enrichment.

Không gửi full SQL, raw URL hay request body trong alert; dùng `event_id` và privileged evidence links.

## 32. Sigma: một detector nguồn, correlation ở nền tảng SIEM

Sigma có thể biểu đạt quy tắc detection ở dạng YAML, sau đó được chuyển sang backend query phù hợp. Một **single-event rule** mang tính minh họa:

```yaml
title: Application Rejected Untrusted Query Field
id: 123e4567-e89b-42d3-a456-426614174000
status: experimental
description: Detects a server-side rejection of unapproved query fields.
logsource:
  category: application
  product: custom-api
detection:
  selection:
    event_type: api.input_rejected
    reason_code: INVALID_SORT_FIELD
  condition: selection
level: low
```

**Ví dụ cố ý không gán tag MITRE ATT&CK:** Chỉ một `INVALID_SORT_FIELD` chưa đủ căn cứ quy chiếu một tactic/technique cụ thể. Với rule production, chọn tags có cơ sở từ hành vi quan sát được và mapping đã được review.

Điểm quan trọng:

- Sigma rule ở đây nhận diện **một tín hiệu** chứ chưa correlate nhiều nguồn.
- Category/product/field mappings phụ thuộc Sigma pipeline/backend của dự án.
- Correlation rule có thể được triển khai ở SIEM native, hoặc theo phiên bản/spec Sigma hỗ trợ correlation, với validation riêng.
- Event `INVALID_SORT_FIELD` không đồng nghĩa malicious actor; severity thấp.
- Không đưa raw user text vào Sigma rule definitions/templated query strings.
- Test converter và query output trên schema thật trước khi release.

## 33. SQL để phân tích telemetry đã chuẩn hóa

Một bảng telemetry đọc-only có thể hỗ trợ phân tích với SQL chuẩn. Ví dụ PostgreSQL:

```sql
SELECT
  tenant_id,
  actor_id,
  service_id,
  date_bin(
    INTERVAL '5 minutes',
    event_time,
    TIMESTAMPTZ '2000-01-01 00:00:00+00'
  ) AS window_start,
  COUNT(DISTINCT request_id) AS rejected_requests
FROM security_events
WHERE event_time >= :window_start
  AND event_time < :window_end
  AND event_type = 'api.input_rejected'
  AND reason_code IN (
    'INVALID_SORT_FIELD',
    'UNAPPROVED_OPERATOR',
    'UNTRUSTED_TEMPLATE_SOURCE'
  )
  AND tenant_id = :authorized_tenant_id
GROUP BY tenant_id, actor_id, service_id, window_start
HAVING COUNT(DISTINCT request_id) >= :min_distinct_requests;
```

Chú ý:

- `date_bin` trong PostgreSQL 14+ là API cụ thể, không có ở mọi database.
- Placeholders `:...` là ký pháp khái niệm, phải dùng binding theo database driver/ORM.
- `:authorized_tenant_id` từ server identity, không phải body.
- Vì grouping theo fixed 5-minute bins, rule có thể miss burst nằm hai bên ranh giới; cần xét rolling window.
- `COUNT(DISTINCT request_id)` chỉ có nghĩa nếu ID đáng tin và đủ coverage.
- Tối ưu indexes/partitions và data retention, không scan vô hạn logs.

**SIEM query cũng cần phòng vệ query injection, AuthZ và giới hạn thời gian/tài nguyên**.

## 34. Python: correlator đơn giản có dedup và cùng trace

Ví dụ dưới là thuật toán học tập trên danh sách events đã normalize và **đã giới hạn kích thước**. Nó không phải streaming engine production.

```python
from collections import defaultdict
from datetime import datetime, timedelta, timezone

WINDOW = timedelta(minutes=2)
WAF_EVENT = "waf.injection_suspected"
DB_EVENT = "db.query_shape_unexpected"

def parse_time(value: str) -> datetime:
    # Fixture dùng ISO 8601 với Z hoặc timezone offset.
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("event_time must include timezone")
    return parsed.astimezone(timezone.utc)

def correlate(events: list[dict]) -> list[dict]:
    seen = set()
    groups = defaultdict(list)

    for event in events:
        source = event.get("source_id")
        event_id = event.get("event_id")
        trace_id = event.get("trace_id")
        tenant_id = event.get("tenant_id")
        service_id = event.get("service_id")
        event_type = event.get("event_type")
        occurred_at = event.get("event_time")

        if not all(
            isinstance(v, str) and v
            for v in (
                source, event_id, trace_id,
                tenant_id, service_id, event_type, occurred_at
            )
        ):
            continue

        key = (source, event_id)
        if key in seen:
            continue
        seen.add(key)

        if event_type not in (WAF_EVENT, DB_EVENT):
            continue

        try:
            ts = parse_time(occurred_at)
        except (ValueError, TypeError, OverflowError):
            continue

        group_key = (tenant_id, service_id, trace_id)
        groups[group_key].append((ts, event_type, event_id))

    candidates = []
    for (tenant, service, trace), records in groups.items():
        waf = [(t, eid) for t, typ, eid in records if typ == WAF_EVENT]
        db = [(t, eid) for t, typ, eid in records if typ == DB_EVENT]

        for waf_time, waf_id in waf:
            matches = [
                (db_time, db_id)
                for db_time, db_id in db
                if timedelta(0) <= db_time - waf_time <= WINDOW
            ]
            if matches:
                db_time, db_id = min(matches, key=lambda x: x[0])
                candidates.append({
                    "tenant_id": tenant,
                    "service_id": service,
                    "trace_id": trace,
                    "waf_event_id": waf_id,
                    "db_event_id": db_id,
                    "stage": "sink_anomaly_candidate",
                    "confidence": "needs_triage",
                })
    return candidates
```

### Hạn chế của ví dụ

- Memory dùng tỷ lệ với số events; production cần input quotas, state TTL và bounded caches.
- Nesting hai list có chi phí O(W × D) mỗi trace; production dùng ordered windows/index hoặc stream processor.
- Event-time chỉ đáng tin nếu sensor/clock đã xác minh; clock skew có thể tạo miss.
- Chưa có late arrivals, dedup của **alerts** và watermark.
- Chưa xác minh parent/child span relationships.
- Chưa xét WAF block outcomes: nếu WAF thật sự chặn thì DB event cùng trace có thể là unrelated/instrumentation bug.
- Input `tenant_id` phải đến từ normalized trusted context, không raw client.
- Không kết luận attack success, chỉ ghi candidate.

Điểm học tập là **khóa mạnh + bounded time + producer event ID** quan trọng hơn regex tìm hai message text gần nhau.

## 35. Event-time windows, grace period và re-evaluation

Giả sử:

```text
WAF event time:     10:00:00, nhận 10:00:02
API event time:     10:00:01, nhận 10:00:05
DB event time:      10:00:04, nhận 10:00:45
Rule window:        10 giây
```

Một streaming rule đóng window ngay ở `10:00:10` theo processing time có thể bỏ lỡ DB event.

Cần chọn:

1. **Allowed lateness/grace period** (ví dụ 60 giây, đo thực tế).
2. Watermark/cơ chế xác định event-time completeness.
3. Có thể update incident candidate khi late event đến.
4. Dedup alert khi rule được re-run.
5. Đo ingestion lag theo source/service.
6. Phân biệt event time của collector và producer khi source clock không đáng tin.
7. Không cho client gửi event timestamp tùy ý khiến rule nhìn “ngoài window”.

**Grace period lớn tăng khả năng bắt event muộn nhưng tăng state/memory và độ trễ alert.** Chọn theo SLO, rủi ro và telemetry reliability, không có một giá trị chung.

## 36. Baseline và mùa vụ giúp giảm false positives

Các hoạt động hợp lệ có thể trông đáng ngờ:

- Client deploy lỗi gửi `INVALID_SORT_FIELD` hàng loạt.
- Fuzzing/penetration test được cho phép.
- Data import dùng queries nặng hoặc pattern unusual.
- Scanner compliance tạo WAF hits liên tục.
- Một release mới đổi query template ID.
- SRE chạy maintenance hoặc approved migration.
- App lỗi DB làm nhiều `500` liên tiếp.
- Browser extension tạo CSP reports.

Tuning nên xét:

- Mỗi service và endpoint có traffic profile khác.
- Tenant size và role khác nhau.
- Business hours/batch windows.
- Version/build/deployment ID.
- Detector rule version và thay đổi cấu hình WAF.
- Distribution của accepted/blocked/error outcomes.
- Suppression do được phê duyệt và có thời hạn.
- Mức độ nhạy cảm của asset/resource.

**Không dùng machine learning score mà không giải thích**. Nếu có anomaly model, cần dữ liệu chuẩn, drift monitoring, fairness/false-positive review và cơ chế phản hồi từ analyst.

## 37. Confidence và severity là hai trục riêng

Một sự kiện có thể **high-confidence but low-impact** (một input bị chặn rõ ràng) hoặc **low-confidence but potentially high-impact** (anomalous DB access trên hệ thống nhạy cảm).

Một cách đánh giá minh họa:

| Tín hiệu | Confidence vào loại hành vi | Severity phụ thuộc |
| --- | --- | --- |
| WAF match đơn lẻ | Thấp/trung bình | Action, target, baseline |
| Schema reject rõ ràng | Cao về rejection, thấp về malicious intent | Tần suất, tài sản |
| WAF + DB anomaly cùng trace | Trung bình/cao | Outcome, service criticality |
| Sandbox deny process ngoài allowlist | Cao về policy violation | Privilege, side effects |
| Unauthorized cross-tenant write được xác minh | Cao | Quy mô tác động, dữ liệu |
| Prompt attempt + tool policy deny | Cao về block, tùy detector về intent | Tool capability |
| Confirmed data exfiltration | Cao khi có bằng chứng | Data sensitivity, amount |

Không cộng một cách máy móc “mỗi event = +10 điểm” rồi gọi critical, vì event sources có thể phụ thuộc nhau và duplicates. Nếu dùng score, định nghĩa provenance, trọng số, caps, override rules và kiểm thử.

## 38. Suppression và allowlist ngoại lệ phải có hạn sử dụng

Một nguồn false positives có thể là bài pentest được phép hoặc scanner an ninh nội bộ. Không nên suppress theo raw IP/user-agent string vô hạn.

Một bản exception quản lý tốt:

```text
exception_id: EXC-204
rule_id: INJECTION-CHAIN-01
scope: approved scanner service identity
environment: staging
owner: security-team
reason: authorized exercise
start: 2026-11-30
expires: 2026-12-02
approval_ref: internal change
```

Tính chất:

1. Scope nhỏ nhất có thể: rule, service, environment, actor.
2. Có owner/approver và ngày hết hạn.
3. Audit mọi thay đổi và lần exception được áp.
4. Không suppress toàn bộ tenant/service chỉ vì một false positive.
5. Tách suppression trong alerting với **việc vẫn lưu raw signal metadata** theo policy.
6. Không để attacker tự gửi header `X-Test-Mode` để vô hiệu rule.
7. Kiểm tra ngoại lệ sau mỗi release, rule update hoặc incident.

**Suppression giúp kiểm soát noise, nhưng cũng có thể trở thành blind spot nếu rộng hoặc tồn tại mãi.**

## 39. Dedup alerts và incident grouping khác dedup source events

Có thể có:

- Một source event được gửi hai lần do collector retry.
- Một rule match nhiều lần trên cùng trace khi late events đến.
- Nhiều correlated traces của cùng actor tạo một incident.
- Một incident đã mở cần được **update** thay vì tạo ticket mới.
- Một tấn công mới sau khi incident đóng cần tạo case mới.

Định nghĩa hai cấp:

```text
Event dedup:
  (source_id, event_id) trong retention/delay budget

Alert dedup:
  (rule_id, rule_version, entity_scope, trace_id/time_bucket)
  + incident lifecycle state
```

Nếu alert key chỉ chứa `tenant_id` trong một giờ, nhiều incidents khác nhau có thể bị gộp và mất thông tin. Nếu alert key chứa raw query string, cardinality sẽ rất lớn và lộ data.

### Không để threshold vượt vì duplicate delivery

Khi đếm “20 requests”, hãy tính **20 request IDs thực** đã xác minh, không phải 20 log entries từ retry. Nếu không có request ID, cân nhắc thống kê aggregate thấp tin cậy thay vì khẳng định số attempts exact.

## 40. Alert payload: đủ triage nhưng không chứa raw injection string

Alert nên có:

```json
{
  "alert_id": "alert-210",
  "rule_id": "INJECTION-CHAIN-01",
  "rule_version": 3,
  "stage": "sink_anomaly_candidate",
  "confidence": "medium",
  "severity": "high",
  "tenant_id": "tenant-42",
  "service_id": "billing-api",
  "trace_id": "trace-710",
  "first_seen": "2026-11-30T08:15:00Z",
  "last_seen": "2026-11-30T08:15:04Z",
  "event_ids": ["evt-701", "evt-705"],
  "decision": "needs_triage"
}
```

Không đưa:

- Request body, raw SQL, raw command line, auth headers.
- Full signed URL hoặc access token.
- PII trong summary field.
- HTML content để gửi ticket email mà không encode.
- Arbitrary free-text do attacker viết làm `title` của incident.

Nếu cần payload forensic, tham chiếu **restricted evidence ID** và chỉ hiển thị/download qua quyền đã xác minh, với TTL, size cap và audit access. Không copy raw payload vào chat/email/ticket mọi nơi.

## 41. Runbook điều tra một correlation alert

Một analyst có thể theo quy trình:

1. **Xác thực alert:** Rule ID/version, producer identities, confidence và sensor health.
2. **Tạo timeline:** Event time, ingest time, nhận định late events và clock skew.
3. **Kiểm tra khóa nối:** Cùng trace/request/job thật hay chỉ cùng IP/tenant?
4. **Xác định stage:** Attempt, blocked, sink anomaly, denied hay confirmed side effect?
5. **Xem ứng dụng:** Service version, route, validator/query-builder guardrails, deployment gần nhất.
6. **Xem sink:** DB operation ID, host process lineage, template/tool policy và outcome.
7. **Kiểm tra AuthZ:** Principal/tenant/resource scope được xác minh.
8. **Loại trừ hành vi hợp lệ:** Scanner được duyệt, batch jobs, test clients, schema deploy lỗi.
9. **Đánh giá tác động:** Có unauthorized read/write, egress, process hoặc privilege change thực không?
10. **Quyết định response:** Theo playbook, mức tin cậy, tính khẩn cấp và người có quyền.
11. **Giữ chứng cứ tối thiểu:** Event IDs, trace, hash/metadata, protected evidence link.
12. **Phản hồi detection engineering:** True positive/false positive/unknown, root cause và rule tuning.

**Không chạy lại raw query/template/command** từ logs để “xác nhận” ở production. Dùng read-only evidence, isolated reproduction hoặc test environment được phép.

## 42. Response automation phải giới hạn quyền

Một alert có thể kích hoạt:

- Tạo case/ticket và thông báo on-call.
- Rate-limit actor/route.
- Chuyển WAF rule sang enforce sau review.
- Tạm khóa token/session theo policy.
- Cô lập workload qua EDR/SOAR khi có bằng chứng phù hợp.
- Chặn egress hoặc tắt feature flag có kiểm soát.
- Yêu cầu human approval trước tác vụ phá hủy hoặc ảnh hưởng khách hàng.

**Không để raw event text quyết định tên script, SQL command, URL callback, IAM role hoặc host target.** Automation chỉ nhận typed arguments:

```json
{
  "action": "rate_limit_actor",
  "tenant_id": "tenant-42",
  "actor_id": "u-17",
  "duration_seconds": 900,
  "case_id": "case-88"
}
```

Trước khi thực hiện:

1. Validate schema/range và actor/resource existence.
2. AuthN/AuthZ cho service automation.
3. Kiểm tra tenant scope và action allowlist.
4. Có cooldown, max actions, retries/idempotency.
5. Có audit outcome, người phê duyệt khi cần.
6. Có rollback và fail-safe.
7. Không gửi raw secrets/payload vào tool arguments.

SIEM correlation là **nguồn đề xuất hành động**, không tự là thẩm quyền hành động.

## 43. Tính toàn vẹn và provenance của event evidence

Trong một incident, phải biết liệu event có thể bị giả, sửa hay mất.

Các cơ chế tùy threat model:

- Collector nhận logs qua authenticated transport/service identity.
- RBAC cho ingest/index/modify/delete.
- Append-only/immutable retention cho security audit quan trọng.
- Producer event IDs + sequence/offset khi có.
- Checksums, signatures/HMAC và trusted checkpoints cho evidence cần chống tamper.
- Backup/reconciliation và dropped-event telemetry.
- Audit mọi truy cập, export, purge và legal hold.
- Đồng bộ timestamp, ghi nhận ingestion lag và clock drift.

**Hash một log line không tự chứng minh event là thật.** Nếu nguồn sinh event giả, hash vẫn đúng cho dữ liệu giả. Nếu attacker sửa cả log và kho hash, integrity vẫn bị phá; cần trust anchor và quyền tách biệt.

Khi incident điều tra cross-service, giữ event ID/trace lineage, producer trust và mapping version, không chỉ ảnh chụp dashboard.

## 44. Quyền riêng tư và data minimization trong SIEM

Correlation thường không cần raw injection string. Phần lớn rule có thể dùng:

- Detector ID và reason code.
- Route/service ID.
- Authenticated actor/tenant (theo quyền).
- Request/trace/job ID.
- Object type hoặc resource ID đã được phân loại.
- Byte/latency/result-count buckets.
- Sink operation ID và outcome.
- Timestamps và deployment version.

Những thứ nên tránh log mặc định:

- Password, token, cookie, API key, signing secrets.
- Raw HTTP body hoặc full headers.
- Full URL có query chứa token/PII.
- SQL bind values, raw command arguments, XML/LDAP full filters.
- Uploaded document text và customer content.
- Prompt/retrieved text/tool outputs có secrets.
- Session recordings hoặc browser DOM dumps trừ khi có policy đặc biệt.

Nếu correlation cần fingerprint một giá trị nhạy cảm, cân nhắc server-generated opaque ID hoặc HMAC keyed digest theo chính sách; **hash thường với dữ liệu ít entropy không tự ẩn danh**.

### Retention khác nhau theo loại event

Security audit, debug logs, request traces, alert cases và forensic raw snapshots có thể có **mục đích/retention khác nhau**. Thiết kế dọn/xóa, access, backup và legal hold theo loại, không chọn “lưu toàn bộ SIEM mãi mãi”.

## 45. Multi-tenant isolation trong detection và truy vấn

Một SIEM hỗ trợ SaaS đa tenant cần tránh:

- Group events của tenant A và B vào cùng detection mà không có chủ ý.
- Để tenant admin tìm kiếm logs tenant khác.
- Lookup enrichment từ DB khác tenant.
- Alert ticket/email gửi tới nhầm người nhận.
- Case ID/signed evidence URL chia sẻ không đúng phạm vi.
- Correlation key chỉ có `actor_id` nếu ID không global unique.
- Cache dedup/correlation state thiếu tenant scope.
- Dashboard aggregate/count tiết lộ hoạt động khách khác.

Quy tắc:

```text
Correlation entity key:
  environment + trusted tenant_id + actor_id/service_id + trace_id

Query authorization:
  verified principal → allowed tenant/resource scope → query

Alert routing:
  owning service/tenant + severity + response policy
```

Không tin `tenantId` do user gửi trong body. Với security operations thật sự cross-tenant, dùng **tách role và purpose**, audit truy vấn đặc quyền; không bỏ tenant check tùy tiện.

## 46. Logging volume, cardinality và query resource limits

Một attacker có thể làm detector quá tải dù mọi event được encode đúng:

- Tạo nhiều unique query values làm index/cardinality tăng.
- Kích hoạt hàng nghìn WAF/parser errors mỗi giây.
- Đẩy collector queue vào backpressure và mất logs.
- Tạo rất nhiều `request_id` random từ header nếu hệ thống tin raw header.
- Kéo dài correlation state bằng event timestamps bất thường.
- Gây heavy joins/aggregates bằng broad lookback và high-cardinality keys.
- Flood alerts/tickets làm analyst không thể triage.

Phòng vệ:

1. Per-event byte cap và allowlist fields.
2. Low-cardinality event names/reason codes.
3. Rate/sampling cho high-volume low-severity events; audit-critical có policy riêng.
4. Bounded lookback, join keys và time windows.
5. Max unique keys/TTL cho correlation state.
6. Bounded queue, backpressure/failure policy và dropped-event metrics.
7. Query timeout/memory budget và scheduling.
8. Alert dedup, grouping, cooldown.
9. Multi-tenant quotas và cost attribution.
10. Tránh raw user text làm metric labels hoặc index property names.

**Correlation có thể trở thành một dạng resource amplification** nếu được triển khai không có ngân sách và giới hạn.

## 47. Tình trạng pipeline phải có monitoring riêng

Nếu mất telemetry, rule có thể trông “không có attack”. Giám sát chính SIEM pipeline bằng:

| Metric | Ý nghĩa |
| --- | --- |
| `events_ingested_total` theo source | Volume/coverage |
| `events_invalid_schema_total` | Mapping/producer drift |
| `events_dropped_total` | Data loss |
| `events_duplicate_total` | Retry/collector duplication |
| `ingestion_lag_seconds` | Late arrivals |
| `producer_last_seen_seconds` | Sensor heartbeat |
| `correlation_state_keys` | Cardinality/memory |
| `correlation_rule_eval_seconds` | Query latency |
| `rule_errors_total` | Rule runtime failure |
| `alerts_created_total` | Noise/coverage |
| `alerts_deduplicated_total` | Dedup effectiveness |
| `alerts_untriaged_age_seconds` | Operations backlog |
| `privacy_redaction_failures_total` | Secret leakage control |
| `cross_tenant_access_denied_total` | Query AuthZ enforcement |

Labels chỉ nên có service/source/rule/environment/tenant scope đã được phê duyệt, tránh full URL, request body, raw filename và user-provided text.

Đặt data-quality **SLO** theo nguồn quan trọng: freshness, completeness, valid schema rate và trace propagation coverage; cảnh báo khi SIEM mất khả năng quan sát.

## 48. Khi thiếu correlation keys, đừng bịa kết nối

Đôi khi WAF không có `trace_id`, DB audit không có `request_id`, async worker bị mất context.

Các hướng:

- Instrument gateway/app để sinh và propagate IDs an toàn.
- Dùng span links/message IDs qua queue để theo lineage.
- DB query telemetry có `operation_id`/`trace_id` qua tracing hooks khi platform hỗ trợ.
- Với host, liên hệ service instance/container + process start time + job ID.
- Khi không có khóa mạnh, tách **aggregate anomaly detection** và công bố confidence thấp.
- Không join qua raw client IP/user-agent rồi ghi “cùng request” như fact.
- Kiểm thử khả năng trace context bị attacker spoof hoặc tenant crossing.
- Có kế hoạch telemetry improvement theo mức ưu tiên.

**Telemetry gap là một sự thật cần hiển thị trong case**, không nên giấu bằng heuristic tạo cảm giác chắc chắn.

## 49. Thiết kế regression tests cho correlation rule

Một detection rule không thể chỉ được test bằng “input khớp → có alert”. Cần ít nhất bốn nhóm:

1. **True-positive simulation:** Chuỗi đúng điều kiện tạo candidate alert, event links đúng.
2. **False-positive controls:** Scanner được duyệt, client lỗi schema, workload hợp lệ, events khác trace không tạo high-confidence alert.
3. **Reliability:** Duplicates, late arrival, clock skew, missing fields và out-of-order delivery.
4. **Security/privacy:** Event spoofing, cross-tenant separation, secrets không vào alert, query/export/AuthZ không bị bypass.

Ví dụ test assertions:

```text
Given a verified WAF signal and DB anomaly with same trace/tenant
When events arrive within the configured event-time window
Then emit one candidate alert with both event IDs
And do not classify as confirmed compromise
And do not include raw payload or SQL parameters
```

Đồng thời:

```text
Given a WAF hit for trace A and DB anomaly for trace B
When actor/IP/time are similar
Then do NOT emit a same-request chain alert
```

**Cần test các trường hợp không được tạo alert** ít nhất nghiêm túc như các trường hợp được tạo alert.

## 50. Bộ synthetic events tối thiểu cho một chuỗi injection

Thay vì dùng payload tấn công thật, sử dụng **metadata giả**. Ví dụ JSONL fixtures sau đây gồm ba events:

```json
{"source_id":"edge-1","event_id":"waf-101","event_time":"2026-11-30T08:15:00Z","event_type":"waf.injection_suspected","tenant_id":"tenant-42","service_id":"billing-api","trace_id":"trace-A"}
```

```json
{"source_id":"api-1","event_id":"api-102","event_time":"2026-11-30T08:15:01Z","event_type":"api.input_rejected","tenant_id":"tenant-42","service_id":"billing-api","trace_id":"trace-A"}
```

```json
{"source_id":"db-1","event_id":"db-103","event_time":"2026-11-30T08:15:04Z","event_type":"db.query_shape_unexpected","tenant_id":"tenant-42","service_id":"billing-api","trace_id":"trace-A"}
```

**Chỉ để minh họa test:** Một event `api.input_rejected` nằm giữa WAF và DB anomaly có thể là dấu hiệu pipeline không nhất quán nếu nó thuộc **chính cùng operation** mà app đã abort trước DB; case cần kiểm tra span/job lineage. Không được gộp ba events vào thành “đã khai thác thành công” chỉ vì cùng trace.

Thiết kế fixture thực nên có cả trường hợp:

- Request bị chặn thật sự và không có sink event.
- Hai requests cùng trace (khi parent trace chứa nhiều spans) nhưng khác operation IDs.
- DB event thuộc operation khác dù timestamp gần.
- Collector duplicate một event ID.
- Event đến muộn nhưng event-time phù hợp.
- Thiếu trusted tenant/trace metadata.
- Tenant A/B dùng trùng trace ID nhưng được giữ tách biệt.

## 51. Pytest: kiểm thử correlator có/không có liên kết thực

Với hàm `correlate` ở mục 34, test bằng dữ liệu giả:

```python
# from detection.correlation import correlate

def ev(event_id, event_type, trace_id, tenant_id,
       when="2026-11-30T08:15:00Z", service="billing-api"):
    return {
        "source_id": "sensor-" + event_type.split(".")[0],
        "event_id": event_id,
        "event_type": event_type,
        "event_time": when,
        "trace_id": trace_id,
        "tenant_id": tenant_id,
        "service_id": service,
    }

WAF = "waf.injection_suspected"
DB = "db.query_shape_unexpected"

def test_same_trace_creates_candidate():
    events = [
        ev("w1", WAF, "trace-1", "tenant-A"),
        ev("d1", DB, "trace-1", "tenant-A",
           "2026-11-30T08:15:08Z"),
    ]
    matches = correlate(events)
    assert len(matches) == 1
    assert matches[0]["stage"] == "sink_anomaly_candidate"
    assert matches[0]["waf_event_id"] == "w1"
    assert matches[0]["db_event_id"] == "d1"

def test_different_trace_does_not_join():
    events = [
        ev("w2", WAF, "trace-A", "tenant-A"),
        ev("d2", DB, "trace-B", "tenant-A"),
    ]
    assert correlate(events) == []

def test_cross_tenant_same_trace_does_not_join():
    events = [
        ev("w3", WAF, "shared-trace", "tenant-A"),
        ev("d3", DB, "shared-trace", "tenant-B"),
    ]
    assert correlate(events) == []

def test_duplicate_event_id_not_counted_twice():
    waf = ev("w4", WAF, "trace-4", "tenant-A")
    db = ev("d4", DB, "trace-4", "tenant-A",
            "2026-11-30T08:15:05Z")
    assert len(correlate([waf, waf.copy(), db])) == 1

def test_outside_window_is_ignored():
    events = [
        ev("w5", WAF, "trace-5", "tenant-A"),
        ev("d5", DB, "trace-5", "tenant-A",
           "2026-11-30T08:20:00Z"),
    ]
    assert correlate(events) == []

def test_reversed_order_is_ignored():
    events = [
        ev("w6", WAF, "trace-6", "tenant-A",
           "2026-11-30T08:15:09Z"),
        ev("d6", DB, "trace-6", "tenant-A",
           "2026-11-30T08:15:01Z"),
    ]
    assert correlate(events) == []
```

**Các test này kiểm chứng thuật toán tham chiếu**, không kiểm chứng ingestion latency, sensor identity thực, WAF block semantics hoặc parent-child spans. Với production, thêm event-ordering và source-trust constraints khi mô hình nghiệp vụ yêu cầu.

## 52. Kiểm thử KQL/SPL/Sigma theo môi trường thật

Một detection query có thể hợp lệ cú pháp nhưng không có field mapping đúng. Quy trình test:

1. Tạo index/table test với synthetic events và schema version.
2. Xác nhận field types: timestamp, string, enum, array.
3. Chạy query và so kết quả với expected cases.
4. Kiểm tra `dcount`/`dc`/`count_distinct` semantics.
5. Kiểm tra fixed buckets vs sliding windows.
6. Gửi events đến muộn, duplicate event IDs và out-of-order.
7. Test missing/null trace IDs: không tự group tất cả vào một nhóm null.
8. Test cross-tenant separation ở SIEM query service.
9. Test lookback/runtime/memory trên dataset có quy mô thực tế nhưng bounded.
10. Test deployment/versioning/rollback của rule.
11. Với Sigma, test converter backend mapping, parser output và query semantic equivalence.
12. Đảm bảo secrets/PII không xuất hiện trong query errors, result previews hoặc dashboards.

**Không xem một YAML Sigma rule “compile thành công” là bằng chứng nó tương quan đúng nhiều nguồn**. Converter/schema/runtime và correlation stage cần được test độc lập.

## 53. Các negative tests dễ bị bỏ qua

| Dữ kiện | Kỳ vọng hợp lý |
| --- | --- |
| 1 WAF match, WAF block thành công | Không kết luận DB execution |
| 1 API validation error | Không kết luận malicious |
| 25 errors do client version mới bị sai | Có thể là incident về client/quality, không mặc định attack |
| WAF ở tenant A + DB ở tenant B | Không join |
| Cùng IP sau NAT, khác actor | Không kết luận cùng người |
| Cùng trace, hai operations riêng | Cần span/job ID để phân biệt |
| DB timeout trong maintenance | Không tự là SQLi |
| CSP Report-Only violation từ extension | Cần baseline/triage |
| Normal template render error | Không tự là SSTI |
| Tool policy denied request | Chứng minh block, không chứng minh tool đã chạy |
| DLQ duplicate delivery | Không tăng attack attempts count |
| Event đến sau watermark | Theo late-event/reconciliation policy |
| Missing tenant/trace | Không bịa field; hạ confidence |
| Scanner approved trong thời hạn | Suppress có audit, vẫn giữ coverage metadata |
| Scanner approved hết hạn | Rule hoạt động lại |
| Raw body có “CRITICAL” | Không thay severity |
| Raw input có `tenant_id` JSON | Không thay verified tenant |
| Logger bị mất nguồn DB telemetry | Alert pipeline health, không khẳng định không có attack |
| Một query SIEM không giới hạn | Reject/timeout theo query policy |

**Negative test về quyền riêng tư:** Kể cả khi rule match, alert không được mang raw password, bearer token, SQL bind value hoặc đoạn prompt chứa PII.

## 54. Case study 1: SQL injection probing qua gateway và DB

Một nền tảng nhận traffic tới API hóa đơn. Trong 10 phút, một account xác thực gửi hàng chục request với `sort` không hợp lệ.

Telemetry:

1. `api.input_rejected` tăng nhanh, cùng verified actor và route.
2. WAF ghi nhiều SQLi heuristic matches.
3. API `422` cho các request đó, không có DB operation tương ứng.
4. Một request khác của actor trả `200` và DB query template bình thường.

### Cách đánh giá

- **Có bằng chứng probing/invalid-client behavior**, chưa có bằng chứng SQL injection thực thi.
- Giữ riêng các request `422` khỏi request `200` nếu request IDs khác.
- Kiểm tra client version/approved scanner trước khi gắn intent malicious.
- Xem DB telemetry coverage; nếu không có, đánh dấu gap.
- Nếu actor tạo nhiều request vi phạm rate policy, rate-limit theo thiết kế đã duyệt.
- Không gửi raw query strings vào alert/ticket.
- Xác minh API vẫn parameterized/allowlist sort identifiers.

### Khi nào nâng cấp điều tra?

Nếu một request cùng trace có **unapproved dynamic query shape**, truy vấn trái quyền hoặc side effect bất thường, mở rộng scope sang DB audit, AuthZ và data access. Không tự coi số WAF hits là số lần truy cập trái phép.

**Kết luận case:** Correlation tốt giúp phân loại **blocked probing** và **possible sink compromise** thành hai tuyến điều tra khác nhau.

## 55. Case study 2: OS command injection candidate ở convert worker

Một dịch vụ chuyển đổi tài liệu có API upload, queue và container worker.

Telemetry:

```text
API request R: accepted, job_id=job-331
Queue: job-331 delivered to worker-7
Worker: approved_converter.started, job_id=job-331
Host: unexpected shell process spawned under worker-7
Egress: outbound connection outside worker policy
Worker: sandbox.policy_denied
```

### Những câu hỏi cần xác minh

- Process tree có chứng minh shell là child của đúng worker/container/job không?
- Worker chạy bao nhiêu jobs đồng thời? Có ghép nhầm không?
- Tool converter có quyền tạo shell/network trong workflow được phê duyệt không?
- Egress event do network sensor đáng tin báo hay do stdout text?
- Sandbox thật sự block hay chỉ audit mode?
- Có file read/write/network side effects đã xảy ra không?
- Input filename/options được truyền dưới dạng argv an toàn hay shell concatenation?
- Có security update/deployment nào làm thay đổi normal behavior?

Khi rule thấy process + egress bất thường cùng lineage, severity có thể cao, nhưng **response phải dựa trên evidence**. Cần giữ service/process IDs và protected telemetry, không lấy raw user filename làm shell command để replay.

## 56. Case study 3: prompt injection từ tài liệu được truy xuất

Một trợ lý nội bộ tổng hợp báo cáo dựa trên tài liệu từ kho chia sẻ. Tài liệu ngoài được truy xuất và có nội dung cố yêu cầu công cụ thực hiện hành động ngoài quyền.

Chuỗi sự kiện:

```text
retrieval.document_included: doc-481 (untrusted)
prompt_safety.instruction_attempt_detected: medium
tool.call_requested: export_sensitive_report
tool.policy_denied: role_not_permitted
assistant.response_completed: no side effect
```

**Diễn giải đúng:** Đây là candidate prompt-injection attempt và tool-policy block thành công; không chứng minh dữ liệu đã bị xuất.

Nếu tool log có `tool.side_effect_committed` ngoài scope quyền, cần xác minh transaction, recipient, data access, tenant và downstream delivery.

### Correlation keys phù hợp

- Conversation/run ID do orchestrator tin cậy tạo.
- Retrieved document ID + provenance và authorization scope.
- Tool call ID + action/decision/outcome.
- Backend resource/tenant scope, không lấy ngữ cảnh do tài liệu tự tuyên bố.
- Session identity và thời điểm thực thi.

Không dùng raw document prompt làm alert title, không đưa content đó vào AI incident summarizer dưới quyền cao để “hỏi mô hình có nguy hiểm không” mà thiếu trust boundary. **Prompt injection ở nguồn có thể tiếp tục ảnh hưởng khi nó được đưa vào công cụ phân tích sự cố.**

## 57. Đo chất lượng correlation rule, không chỉ số lượng alerts

Một rule phát ra nhiều alerts có thể đang hiệu quả hoặc đang gây nhiễu. Theo dõi:

| Chỉ số | Cách hiểu |
| --- | --- |
| **Precision (ước tính)** | Tỷ lệ alerts được analyst xác nhận là có giá trị |
| **Recall/coverage (ước tính)** | Các tình huống test/incident đã biết được phát hiện |
| **False-positive rate** | Cần tính mẫu/nền và cách phân loại rõ, không suy từ một số đếm |
| **Time-to-detect** | Từ evidence đầu đến alert, kể cả ingest delays |
| **Time-to-triage** | Từ alert đến đánh giá đầu tiên |
| **Mean time to acknowledge** | Alert có được tiếp nhận kịp không |
| **Alert backlog/age** | Số case chưa được xử lý trong SLO |
| **Event/trace completeness** | Có đủ sources/IDs để nối đúng không |
| **Rule query latency/cost** | SIEM rule có bền vững theo lưu lượng không |
| **Duplicate/suppressed alerts** | Có grouping hay suppression quá rộng không |
| **Detection gap** | Những sink/endpoint/tenant nào chưa có telemetry |
| **Privacy incidents** | Alerts/exports có lộ dữ liệu nhạy cảm không |

**Precision/recall trên real-world incidents thường không thể biết chính xác** vì không quan sát được mọi cuộc tấn công. Dùng synthetic exercises, purple-team simulations, incident postmortems và sampling có phương pháp; tránh gắn chỉ số giả chính xác.

Khi tuning, theo dõi cả **mức độ trễ và giá thành** của joins, storage, indexing, ticketing và response automation. Một rule quá đắt có thể buộc hệ thống drop events lúc cần nhất.

## 58. Các lỗi thiết kế SIEM correlation thường gặp

| Ngộ nhận/lỗi | Cách sửa |
| --- | --- |
| “Có WAF match là SQLi thành công.” | Phân biệt attempt, block, sink, side effect |
| “HTTP 500 sau request đáng ngờ chứng minh injection.” | Lỗi backend có rất nhiều nguyên nhân |
| “Cùng IP nghĩa cùng attacker/request.” | NAT/proxy/bots; dùng identity/trace mạnh |
| “Cùng tenant + 2 phút nghĩa cùng operation.” | Cần request/trace/job lineage |
| “Request ID do client gửi luôn đúng.” | Phân biệt trusted và untrusted correlation IDs |
| “Log JSON nên mọi field đáng tin.” | Serializer không xác minh provenance |
| “Một log bị retry ba lần là ba attempts.” | Event dedup trước threshold |
| “Không thấy DB event nghĩa DB không chạy.” | Xem coverage, drops, instrumentation |
| “Tất cả timestamps đều chính xác và đồng bộ.” | Xem source clock, ingest delay, late arrivals |
| “Fixed bucket giống sliding window.” | Test bursts qua ranh giới bucket |
| “Một Sigma rule chạy ở mọi SIEM không cần mapping.” | Test backend converter/schema/runtime |
| “Một query cùng trace chứng minh nhân quả.” | Thêm span/job operation relationship |
| “Severity và confidence là một.” | Tách độ chắc chắn và tác động |
| “Suppress một scanner vĩnh viễn là an toàn.” | Scope nhỏ, owner, expiry, audit |
| “SIEM có thể tự chạy shell để xử lý log.” | SOAR dùng typed action, AuthZ, approval |
| “Nên lưu raw injection payload vào mọi alert.” | Minimal metadata và protected evidence |
| “HTML viewer của SIEM không cần escaping.” | Stored XSS có thể tấn công analyst |
| “CSV export đã quote là không có formula risk.” | Spreadsheet formula policy riêng |
| “Log text là nguồn đáng tin cho AI agent.” | Prompt/tool trust boundary vẫn cần |
| “Một rule không fire nên hệ thống an toàn.” | Monitor nguồn và blind spots |
| “Rule fire càng nhiều thì detection càng tốt.” | Đánh giá precision, recall, latency và chi phí |
| “Monitoring sửa được lỗi SQL/OS/HTML injection.” | Safe APIs và prevention tại interpreter |

## 59. Checklist triển khai SIEM correlation cho injection prevention

### Nguồn dữ liệu và schema

- [ ] Đã xác định các **attack families và sinks** cần giám sát: SQL/NoSQL, OS, LDAP/XPath, template, XSS, prompt/tool?
- [ ] Có inventory đầy đủ gateway/WAF, app, auth, DB, host, egress, browser và tool telemetry?
- [ ] Mỗi nguồn có owner, producer identity, schema version và event coverage cụ thể?
- [ ] Event type, reason code, outcome/decision và severity là constants/enum do hệ thống sở hữu?
- [ ] Actor/tenant từ verified AuthN, không từ body/header tùy ý?
- [ ] Trace/request/job IDs được sinh/truyền an toàn, có format/size constraints?
- [ ] Event ID đủ ổn định để dedup delivery và đủ phân biệt source?
- [ ] Đã ghi event time, ingestion time và clock skew/latency khi cần?
- [ ] Có parser/schema validation, normalization và dead-letter policy có bounds?
- [ ] Không log default raw bodies, tokens, SQL bind params, full command lines hoặc prompt snippets?
- [ ] Sensor telemetry thể hiện được **attempt, block, sink execution và side effect** riêng?
- [ ] Đã phân biệt producer audit event với một text string trong stdout?

### Logic correlation và độ tin cậy

- [ ] Mỗi rule có giả thuyết, event types, keys, window, exclusions và stages rõ?
- [ ] Có ưu tiên same request/trace/span/job hơn correlation theo IP/time?
- [ ] Không join cross-tenant hoặc cross-environment ngoài chủ ý?
- [ ] Có time-window grace cho late arrivals và monitoring lag?
- [ ] Có dedup source events và dedup/group alerts riêng?
- [ ] Fixed buckets, sliding windows và scheduling có được test theo expected semantics?
- [ ] Rule không kết luận successful exploitation chỉ từ WAF/400/500/query error?
- [ ] Phân biệt confidence và severity theo evidence/asset/outcome?
- [ ] Không kết luận thiếu sink event là không có attack nếu telemetry không đầy đủ?
- [ ] Có baseline cho mỗi service/route/deployment và đánh giá client regressions?
- [ ] Exceptions/suppressions có scope, approval, expiry và audit?
- [ ] Có rule version, owner, changelog và rollback plan?
- [ ] KQL/SPL/Sigma field mappings đã test trên backend thực?
- [ ] Query language được dùng qua safe typed APIs/allowlists, không nhận raw source tùy ý?

### Quyền riêng tư và bảo mật SIEM

- [ ] Event/alert schemas dùng allowlist trước redaction?
- [ ] Không echo secrets/PII trong alerts, case summaries, tickets, dashboards?
- [ ] SIEM query/export có server-side tenant/role AuthZ?
- [ ] Log viewer dùng text encoding, không raw HTML từ untrusted log values?
- [ ] CSV/XLSX exports có spreadsheet formula-injection policy?
- [ ] Forensic raw evidence có restricted store, TTL, access audit và purpose?
- [ ] Collector ingest có authenticated transport/IAM, integrity controls khi cần?
- [ ] Sensitive read/export/purge/retention changes được phân quyền và audit?
- [ ] Metrics labels không dùng raw URL, prompt, file name hoặc untrusted text?
- [ ] Logs, alerts, traces, backups, tickets và DLQ có retention hợp lý?
- [ ] AI incident summarizer không coi log text là trusted instruction?
- [ ] SOAR actions validate typed args, AuthZ, cooldown, idempotency và approval?

### Kiểm thử, vận hành, cải tiến

- [ ] Có synthetic events cho blocked, sink anomaly và confirmed side effects?
- [ ] Có negative tests cho same IP/different trace và same trace/different tenant?
- [ ] Có tests duplicate delivery, out-of-order, late arrivals và clock skew?
- [ ] Có tests missing fields, spoofed event types, invalid schema và raw CR/LF?
- [ ] Có tests query/alert không lộ secrets và không cross-tenant?
- [ ] Có tests baseline/scanner suppression hết hạn đúng lúc?
- [ ] Có tests fixed-bucket boundary và sliding-window requirements?
- [ ] Có test disabled sensor/collector outage tạo health alert?
- [ ] Có load/latency/memory tests theo bounded dataset và quota?
- [ ] Có end-to-end E2E từ synthetic input đến event, rule, case và triage?
- [ ] Có quy trình triage feedback và đánh giá false positives/false negatives?
- [ ] Đã xác định người chịu trách nhiệm vận hành rule và lịch review?
- [ ] Có theo dõi dropped events, schema drift, ingest lag, alert fatigue và detection gaps?
- [ ] Incident response automation không chạy raw commands từ log/prompt text?
- [ ] Khi ứng dụng thêm một sink mới, đã cập nhật telemetry, rule và regression tests?

## 60. Ghi nhớ

**SIEM correlation** giúp ghép các tín hiệu injection rời rạc thành một giả thuyết bảo mật có thể kiểm chứng. Một dấu hiệu đáng ngờ ở WAF hoặc validator khác xa một side effect được ghi nhận ở database, process hoặc công cụ AI.

Mười nguyên tắc chính:

1. **Bắt đầu từ attack path:** Input → trust boundary → interpreter/sink → outcome/side effect.
2. **Thu thập có mục đích:** Tên sự kiện/metadata đáng tin, tránh raw injection payload và secrets.
3. **Khóa tương quan đủ mạnh:** Verified tenant/actor, request/trace/span/job IDs; IP và thời gian chỉ hỗ trợ.
4. **Hiểu đúng sự kiện:** Phân biệt suspicious, blocked, denied, executed, committed và confirmed.
5. **Tôn trọng thời gian và pipeline:** Event time, ingest lag, retries, duplicates, grace period, data gaps.
6. **Tuning có kiểm chứng:** Baselines, negative tests, false positives và exceptions có expiry.
7. **Tách confidence với severity:** Độ chắc chắn không giống quy mô tác động.
8. **Bảo vệ chính SIEM:** Chống log forging, query injection, stored XSS, CSV formula injection, PII leak và cross-tenant access.
9. **Response có quyền:** SOAR/tool actions không được cấp quyền từ raw event text; dùng typed APIs và approvals thích hợp.
10. **Monitoring không thay prevention:** Parameterized SQL, safe command APIs, output encoding, validation, sandbox và authorization vẫn bắt buộc.

**Bất biến quan trọng nhất:** **Chỉ những sự kiện có nguồn gốc, định danh và ngữ cảnh được xác minh mới được dùng để đưa ra kết luận tương quan có quyền. Dữ liệu chưa tin cậy—dù nằm trong HTTP request, DB, log, SIEM, tài liệu AI hay alert—không được tự trở thành cú pháp truy vấn, mã thực thi, danh tính có thẩm quyền hoặc chỉ thị điều khiển hệ thống.**











