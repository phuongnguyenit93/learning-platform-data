# Sensitive data exposure: Giám sát phơi lộ dữ liệu nhạy cảm mà không tạo thêm rò rỉ

Một hệ thống đặt lịch đa tenant dùng Spring Boot, PostgreSQL, Kafka, Redis, object storage, BI và dịch vụ gửi thông báo. Đội vận hành chỉ theo dõi CPU, latency, tỉ lệ HTTP 5xx và hàng đợi bị chậm. Sau một lần nâng cấp, endpoint báo cáo bắt đầu trả thêm trường email; một tài khoản báo cáo được cấp quyền đọc raw customer table; exception handler ghi body chứa số điện thoại vào APM. Hệ thống vẫn “healthy” về availability. Thậm chí dashboard giám sát đang lưu email trong metric label để điều tra sự cố, vô tình tạo thêm một bản sao dữ liệu nhạy cảm.

**Sensitive data exposure monitoring** là khả năng **nhận biết, đánh giá, cảnh báo và điều tra có kiểm soát** khi dữ liệu nhạy cảm có nguy cơ hoặc thực sự **được truy cập, xuất, truyền, sao chép, lưu hay xử lý vượt quyền, mục đích, người nhận, phạm vi bản ghi/trường, vị trí hoặc vòng đời đã phê duyệt**. Monitoring không thay biện pháp phòng ngừa. Nó cung cấp bằng chứng có giới hạn để phát hiện lệch chính sách, xử lý sự cố và cải thiện controls.

Bài thuộc chương **Monitoring** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: thiết kế chính sách phân loại/tối thiểu hóa từ kiểm kê, gắn nhãn nhạy cảm đến mục đích sử dụng, phạm vi chia sẻ; thực hành masking, giới hạn thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu thử nghiệm. Đề bài trực tiếp là **Sensitive data exposure**, vì vậy nhấn mạnh **độ bao phủ tín hiệu, detection engineering, evidence, alert triage và monitoring lifecycle**, không chỉ cấu hình một DLP regex.

### Kết quả học tập

Người học có thể:

- Phân biệt **exposure risk, policy violation, suspicious access, confirmed transfer, confirmed unauthorized disclosure và deletion/cleanup evidence**.
- Lập **data-flow monitoring map** cho API, database, query role, broker, queue/DLQ, log/APM, CI, cache, object storage, BI, AI/RAG, vendor và backup/restore.
- Xác định **data class, approved purpose, principal, tenant/row/field, recipient, location, retention và policy version** làm điều kiện quan sát.
- Thiết kế **privacy-preserving telemetry**: không ghi raw PII/tokens vào metric labels, span attributes, audit events, alert body hoặc incident tickets.
- Kết hợp **policy-decision logs, schema/field drift, IAM/grant drift, egress flow, object ACL, DLP findings, synthetic canary, canary scan và consumer/replica freshness**.
- Dùng **rate/ratio/baseline/correlation** thay ngưỡng tùy ý; quản false positives/negatives, sampling và ingestion lag.
- Xây **Prometheus/PromQL alert rules, structured audit JSON, YAML policy, Spring Boot/Java instrumentation, SQL queries, pseudocode và Mermaid**.
- Đưa ra **severity, responder, containment, evidence scope và lifecycle remediation** cho exposure.
- Thiết kế **100 kiểm thử giám sát, runbook sự cố, KPI/SLO, case study và checklist** mà không lấy dữ liệu thật làm test payload.

> **Phạm vi:** Các số ngưỡng, retention, severity, tính nhạy cảm và quy định chuyển dữ liệu phụ thuộc business purpose, hợp đồng, pháp luật, kiến trúc và risk appetite thực tế. Các ví dụ dưới đây dùng **synthetic fixtures và môi trường được phép**; không gửi canary tới endpoint ngoài quyền, không truy vấn hàng loạt PII production để thử detection. Ví dụ Java, SQL, PromQL và YAML minh họa pattern thiết kế, không tự cấu thành hệ thống giám sát hoàn chỉnh.

## 1. “Sensitive data exposure” là gì?

Trong ngữ cảnh này, **sensitive data** gồm dữ liệu cá nhân, tài chính, bí mật kinh doanh, credentials, free text chứa thông tin nhạy cảm, dữ liệu có thể liên kết hoặc suy luận tới cá nhân, và bất kỳ loại dữ liệu được chính sách phân loại yêu cầu hạn quyền. **Exposure** có thể là một khả năng tiếp cận vượt phạm vi (rủi ro) hoặc một hành vi truy cập/truyền thực sự.

### 1.1. Sáu trạng thái không được gộp làm một

| Trạng thái | Ví dụ | Điều kết luận được |
|---|---|---|
| **POTENTIAL_EXPOSURE** | DB role có SELECT toàn bảng khách hàng | Có bề mặt quyền rộng; chưa chứng minh đã tải dữ liệu |
| **POLICY_VIOLATION** | API trả field nằm ngoài allowlist | Vi phạm contract ở request/response được kiểm |
| **SUSPICIOUS_ACTIVITY** | Service account đọc tăng bất thường | Cần triage; không tự kết luận vi phạm |
| **OBSERVED_TRANSFER** | Approved mock collector nhận forbidden field | Có đường transfer trong test; đánh giá recipient/purpose |
| **CONFIRMED_UNAUTHORIZED_DISCLOSURE** | Điều tra xác minh actor không phép đã nhận dữ liệu | Incident evidence theo scope, không suy toàn bộ user impacted |
| **COPY_CLEANUP_VERIFIED_FOR_SCOPE** | Sink cụ thể đã được kiểm disposition | Không có nghĩa backups/vendor/client downloads đều đã xóa |

Một cảnh báo “DLP match” chưa chắc là breach. Ngược lại, **không có alert** không chứng minh không có exposure: sensor có thể chưa đặt ở đúng nơi hoặc đã mất dữ liệu.

### 1.2. Exposure khác data quality và availability

Một API có uptime tốt vẫn có thể trả PII thừa. Một alert latency cao có thể hoàn toàn không liên quan privacy. Monitoring phải kiểm **business purpose, content class và recipient**, không chỉ chất lượng hạ tầng.

### 1.3. Tại sao “người có quyền” vẫn có thể over-share?

Một support agent có quyền xem case của mình không được mặc định xem các tenant khác. Một tài khoản BI được phép đọc aggregate không tự được xem raw email. Một notification worker được phép gửi email tại delivery boundary không tự được giữ toàn bộ customer profiles trong log.

### 1.4. Dữ liệu nhạy cảm có thể là metadata

Email trong metric label, customer ID trong trace baggage, filename chứa họ tên, token trong URL hoặc ổn định hóa pseudonym qua nhiều topic vẫn có thể làm lộ/ghép nối dữ liệu. Đừng chỉ monitor JSON body.

## 2. Tình huống nền tảng: hệ thống “xanh” nhưng quá quyền

Giả sử endpoint **BOOKING_DAILY_REPORT** chỉ được trả ngày, trạng thái và số lịch theo tenant đã xác minh:

~~~json
{
  "reportDay": "2026-11-30",
  "status": "CONFIRMED",
  "count": 128
}
~~~

Sau thay đổi schema, một pipeline export trả:

~~~json
{
  "reportDay": "2026-11-30",
  "status": "CONFIRMED",
  "count": 128,
  "sampleCustomerEmail": "fake.customer@example.test"
}
~~~

HTTP vẫn 200; CPU và SLA không đổi. Nhưng **field allowlist monitor** sẽ phát hiện sampleCustomerEmail không thuộc contract. Nếu log exporter cũng ghi response body và error handler chụp raw headers, chính hệ thống observability trở thành sink nhạy cảm mới.

### 2.1. Monitoring nên phản ánh ba câu hỏi

1. **Điều gì đã đổi?** Schema field, version, source projection, role, consumer, destination.
2. **Ai/đâu có thể bị ảnh hưởng?** Actor/tenant cohort, report recipients, API paths, topic/region, logs, vendor.
3. **Có bằng chứng gì?** Metadata policy decision, actual serialized contract test, egress/sink event và giới hạn quan sát.

### 2.2. Không cần ghi lại raw email để chứng minh alert

Một security event có thể ghi **fieldPath=sampleCustomerEmail, dataClass=CONTACT_PERSONAL, policyRef, sinkRef, action=BLOCKED, count=1**. Không đưa fake/real value vào metric/log/alert body. Trong production, nếu cần xác minh content thật, phải có case-scoped restricted inspection được phê duyệt.

### 2.3. Detection tốt nhất có thể diễn ra trước gửi

Lý tưởng là policy enforcement ở producer/serializer từ chối field thừa, đồng thời phát **safe policy violation event**. Monitoring xác minh control đã chặn và thấy xu hướng lỗi; không đợi dữ liệu rời system mới đoán qua network DLP.

## 3. Bản đồ dữ liệu và vị trí đặt sensor

~~~mermaid
flowchart TD
    A["Business API/source"] --> B["DB primary/replica"]
    A --> C["API/GraphQL/streaming output"]
    A --> D["Outbox/event producer"]
    D --> E["Kafka/SQS/RabbitMQ"]
    E --> F["Retry/DLQ/replay"]
    E --> G["Consumers/BI/vendor"]
    B --> H["Snapshots/CDC/export"]
    H --> I["Data warehouse/object store"]
    I --> J["RAG/search/AI provider"]
    A --> K["Gateway/app logs/APM"]
    E --> K
    C --> L["Client/cache/CDN"]
    G --> M["External recipients"]
    N["Classification/purpose/recipient policy"] --> O["Enforcement + decision telemetry"]
    O --> A
    O --> D
    O --> G
    O --> I
    P["Safe monitoring pipeline"] --> Q["Metrics/alerts/evidence"]
    O --> P
    K --> P
    E --> P
    H --> P
    R["Delete/revoke/correct/retention ledger"] --> O
    R --> S["Copy/restore reconciliation"]
    S --> P
~~~

**Sensor không phải người có quyền đọc tất cả.** Mỗi vị trí cần xác định loại metadata tối thiểu, quyền, retention, mục đích giám sát và khả năng suy luận. Đặc biệt, sensor chạy trên raw PII cần phạm vi riêng và không đẩy sample payload vào hệ thống monitoring mặc định.

### 3.1. Các vị trí giám sát quan trọng

| Điểm | Tín hiệu | Dữ liệu không nên thu mặc định |
|---|---|---|
| API serializer | Unexpected field path, policy reject | Full JSON response |
| API gateway | Access decision, route, approved recipient | Auth token, cookies, body |
| Database | Role grant drift, query shape/volume | SELECT results, full parameter literals |
| Message broker | Topic ACL, consumer identity, envelope schema | Raw message value/key |
| Retry/DLQ | Age/count, disposition, safe error code | Original payload trong alert |
| Object storage | Public ACL, download policy, object class, version | File content trong SIEM |
| Egress gateway | Destination/port, purpose/contract verdict | TLS-decrypted PII trong common log |
| Logs/APM | Raw PII detection counters, unsafe attribute names | Chính những raw values đã phát hiện |
| Analytics/BI | Data contract drift, export scope | Full customer dump làm evidence |
| AI/RAG | Retriever ACL decisions, source/prompt policy | Raw prompt/completion chứa notes |
| Backup/restore | Copy inventory, region, restore guard outcome | Snapshot contents |
| CI/dev | Secret/fixture provenance findings | Credential/fake PII full snippets |

### 3.2. Blind spots phải có owner

Một nhà cung cấp SaaS giữ logs bên ngoài hoặc mobile device đã tải file có thể không quan sát trực tiếp. Monitor ghi **coverage gap và owner**, không tô xanh toàn hệ chỉ vì có dashboard với vài metrics.

## 4. Phân loại và approved purpose là đầu vào bắt buộc

Monitoring không thể kết luận dữ liệu “lộ” chỉ vì nhận thấy định dạng email. Cùng một email có thể hợp lệ trong thông báo đặt lịch được phép và không hợp lệ trong báo cáo aggregate.

### 4.1. Ma trận cho dữ liệu

| Use case | Actor/recipient | Allowed fields | Forbidden fields | Tín hiệu giám sát |
|---|---|---|---|---|
| Booking summary | Verified booking owner | appointmentRef/status/day | contactEmail, notes | Unexpected field event |
| Monthly BI | Approved aggregate reader | month/status/count | raw customerRef/contact | Projection/egress drift |
| Reminder dispatch | Approved provider | Current contact + template fields | Marketing history, raw notes | Recipient contract verdict |
| Support case | Assigned agent | Approved case summary | Unrelated tenant records | Case/tenant authz denial |
| Audit access | Security reviewer | Safe policy/actor/scope refs | Full customer DTO, tokens | Audit schema enforcement |
| Restore | Authorized DR operator | Metadata and scoped restoration | Unreviewed full production browse | Restore guard state |

### 4.2. Mức nhạy cảm phải theo nội dung thực

- **Direct identifiers:** email, phone, government ID, account number.
- **Quasi-identifiers:** địa điểm, thời điểm chính xác, tổ hợp fields hiếm.
- **Linkable pseudonyms:** hashed IDs, stable customerRef, device IDs.
- **Free text:** ghi chú hỗ trợ, tickets, logs, ảnh/PDF OCR.
- **Sensitive inferred attributes:** nhóm rủi ro, ưu tiên, labels có thể tiết lộ thông tin cá nhân.
- **Credentials/secrets:** API key, token, session ID, credentials.
- **Aggregates:** nhóm nhỏ hoặc filters kết hợp có thể tiết lộ một người.

Một trường tên **metadata** không tự ít nhạy cảm. Nếu field classification UNKNOWN, policy nên có hướng xử lý RESTRICT_AND_REVIEW, không auto coi PUBLIC.

### 4.3. Data contract phải độc lập với serializer

Nếu alerting lấy expected fields từ DTO đang thay đổi, một field mới được code sinh ra sẽ đồng thời được coi hợp lệ. Contract registry nên được data owner/purpose owner phê duyệt độc lập, có version.

### 4.4. Phân quyền theo record/tenant chứ không chỉ field

Một summary có đúng ba fields vẫn lộ nếu nó thuộc tenant khác. Tín hiệu phải có **authorization decision theo verified scope**, không chỉ DLP scan nội dung.

## 5. Detection, prevention và response: ba chức năng khác nhau

| Hoạt động | Câu hỏi | Ví dụ |
|---|---|---|
| Prevent | Có chặn ngay action sai? | Serializer deny extra field |
| Detect | Có thấy dấu hiệu/vi phạm không? | Count forbidden-field rejects |
| Investigate | Có bằng chứng về phạm vi thực không? | Correlate requestRef/role/recipient |
| Contain | Hạn tiếp tục phơi lộ? | Disable specific export, revoke role |
| Remediate | Sửa nguyên nhân và historical copies? | Fix query, review DLQ/vendor exports |
| Verify | Scope nào đã đạt điều kiện? | Negative test, safe per-sink evidence |

### 5.1. Monitoring không thay RBAC/ABAC/DLP

Nếu service gửi full CustomerDTO sang vendor, alert chỉ báo sau khi truyền không thu hồi được bản đã gửi. Ưu tiên **minimize trước publish/egress**, giám sát policy decisions để phát hiện drift.

### 5.2. Đừng coi độ ồn là bằng chứng an toàn

Một hệ liên tục phát cảnh báo nhưng không có owner/triage/suppression sẽ tạo alert fatigue; một hệ không phát cảnh báo có thể thiếu sensors. Đo **precision, recall trong synthetic tests, coverage, detection delay, investigation outcomes**.

### 5.3. Không tạo exception vĩnh viễn để “giảm alert”

Một legitimate high-volume report phải có approved purpose, fields, recipient và time window. Tuning cần versioned exception với owner, justification, expiry và test; không ignore all exports của reporting role.

## 6. Kiến trúc monitoring privacy-preserving

~~~mermaid
flowchart LR
    A["Enforcement points"] --> B["Safe decision events"]
    C["IAM/schema/cloud posture"] --> D["Metadata drift detectors"]
    E["Authorized synthetic canaries"] --> F["Approved test sink findings"]
    B --> G["Sanitization + schema gate"]
    D --> G
    F --> G
    G --> H["Aggregated counters/metrics"]
    G --> I["Restricted event store"]
    H --> J["Prometheus alerts"]
    I --> K["SIEM correlation"]
    J --> L["Triage/case management"]
    K --> L
    L --> M["Scoped remediation owners"]
    N["Policy/classification registry"] --> G
    N --> K
    O["Evidence retention & access policy"] --> I
    O --> L
~~~

### 6.1. Monitoring pipeline cũng là data processor

Từ producer đến collector, index, alert manager, paging/on-call app, incident ticket và backup đều tạo data copies. Mỗi nơi cần purpose, classification, recipient, retention, region và access controls.

### 6.2. Separate control plane và data plane

**Control plane:** role grants, schema versions, bucket policy, topic ACL, region, consumer register, expected fields. Có thể giám sát metadata mà không đọc row values.

**Data plane:** actual serialized bytes, content, file, email value, prompt. Chỉ inspect khi có phương án an toàn/ủy quyền; tránh full-payload capture làm default. Static/config alerts bổ sung runtime checks.

### 6.3. Sanitize trước fanout

Nếu một detector đọc raw payload trong sandbox hoặc restricted environment, nó chỉ nên phát **classification, fieldPath, sinkRef, policyVersion, disposition, severity candidate**. Không forward matched value đến tất cả consumers của SIEM/Prometheus.

### 6.4. Không dùng sampling để suy chắc chắn “không có lộ”

Sampling phù hợp kiểm traffic lớn nhưng có false negatives; lỗ hổng hiếm có thể không được lấy mẫu. Với high-risk policy enforcement, nên phát decision metadata có coverage rõ; sampling ở data plane phải công bố tỷ lệ, giới hạn và kỹ thuật giảm rủi ro.

## 7. Event schema tối thiểu cho giám sát exposure

Một **safe exposure event** có thể như sau:

~~~json
{
  "eventType": "sensitive_data_policy_decision",
  "eventVersion": 2,
  "eventRef": "safe-event-demo-017",
  "time": "2026-11-30T10:00:00Z",
  "sourceRef": "service/booking-report",
  "sinkRef": "api/booking-daily-report",
  "purposeRef": "BOOKING_AGGREGATE_REPORT",
  "dataClass": "CONTACT_PERSONAL",
  "fieldPathRef": "sampleCustomerEmail",
  "policyRef": "BOOKING_REPORT_FIELDS_V4",
  "actorType": "SERVICE",
  "verifiedScopeRef": "synthetic-tenant-scope-a",
  "decision": "BLOCK",
  "reasonCode": "FIELD_OUTSIDE_APPROVED_CONTRACT",
  "observedTransfer": false,
  "rawValueRecorded": false,
  "classificationConfidence": "HIGH",
  "evidenceScope": "TESTED_API_SERIALIZATION_BOUNDARY"
}
~~~

### 7.1. Những trường không nên có

- Raw email/phone/notes hoặc payload fragment.
- Authorization, Cookie, signing key, session credentials.
- SQL query text có literals chứa data cá nhân.
- Original webhook body, raw Kafka message, full URL token.
- Full unmasked file path chứa tên người hoặc high-cardinality customerId khi không cần.
- Free-form exception details do untrusted input tạo.

### 7.2. ScopeRef vẫn có thể liên kết tới người

Một opaque ref có thể lookup về tenant/user; lưu trong restricted audit store với permission và retention. Prometheus labels nên dùng low-cardinality các loại như service, route template, dataClass, decision và reasonCode, không dùng scoped record IDs.

### 7.3. Trường observedTransfer cần có provenance

Một pre-egress BLOCK nên ghi observedTransfer=false vì **policy gate không gửi** theo test path; nếu scanner phát hiện suspicious content trong log đã được lưu, không tự gán confirmed external transfer. Phải có bằng chứng theo đường đi.

### 7.4. Chỉ sử dụng confidence như thông tin phụ

Regex match có thể confidence thấp hơn classification từ schema đã được review; không đặt nhãn HIGH chỉ vì 12 ký tự giống số điện thoại. Alert severity cần xét policy, data class, access, recipient và chứng cứ.

## 8. Coverage: biết được hệ thống nào chưa được giám sát

Một dashboard tổng số alerts = 0 không có nghĩa exposure = 0. Cần inventory **known sources/sinks và tỷ lệ có control, sensor, evidence, owner**.

### 8.1. Coverage matrix

| Asset/data flow | Classification | Preventive control | Detection signal | Gap/owner |
|---|---|---|---|---|
| Booking API → client | Contact personal | Response DTO/ABAC | Field contract rejects | QA/Application |
| PostgreSQL → BI | Confidential + PII | View/projection/RLS | Role drift, export count | DBA/BI |
| Outbox → Kafka | Linkable IDs | Event allowlist | Envelope schema violation | Messaging |
| Kafka → DLQ | May contain PII | Restricted DLQ | Queue age, access drift | Platform |
| Object store → vendor | Sensitive files | IAM/recipient policy | Object access/egress | Cloud/Vendor |
| Logs → APM | Sanitized metadata | Safe logging contract | PII-key/path detection | Observability |
| DB → backup/restore | Same class as source | Retention/restore guard | Restore policy checks | DR |
| Support notes → RAG | Confidential text | Source ACL/ingest filter | Cross-tenant retrieval tests | AI/Search |

### 8.2. Unknown assets phải được coi là gap

- Mới tạo bucket, topic, consumer group, SaaS connector.
- Một replica mới ở region khác.
- Debug collector được bật tạm.
- Shadow ETL/job chưa có owner.
- Device download hoặc user-created exports ngoài kiểm soát.

Cần discovery định kỳ (IaC, cloud resources, DB roles, topic inventories, vendor register). Nếu một data flow không được biết đến, không thể coi monitoring đã bao phủ.

### 8.3. Monitoring policy version

Mỗi alert/test nên ghi **source contract, classification registry, policy version và deployment/config version**. Khi data owner đổi mục đích, tests cũ không thể tự trở thành authoritative; thay đổi phải kích hoạt review.

### 8.4. Coverage theo loại tín hiệu, không chỉ số lượng metrics

Một service phát hàng trăm metrics latency vẫn có 0 privacy signals. Đo coverage theo **read, write, export, egress, log, copy/backup, deletion/revoke và restoration**. Đặc biệt, monitor có thể thiếu visibility vào vendor copies và browser downloads.

## 9. Giám sát API, gateway và serialization

### 9.1. Tín hiệu API có giá trị

- Unapproved JSON path bị chặn trước gửi.
- Response schema drift/unknown field.
- Cross-tenant/record-level authorization DENY.
- Sudden bulk pagination/download volume.
- Unexpected admin export invocation.
- Response produced outside approved data contract.
- Authenticated actor dùng endpoint khác purpose.
- File download/access sau role revoke.
- High rate of authorization errors (cần phân biệt scan/test với hành vi thật).
- Debug endpoint/logging mới được bật.

### 9.2. Không ghi response body để kiểm field drift

Cách an toàn là **inspect field paths/contract tại serialization boundary**, phát counter/error code; với high-risk output fail closed theo policy. Logging full body “để DLP kiểm sau” biến log thành raw PII repository.

### 9.3. Query volume là anomaly, không là kết luận

Một user hợp lệ có thể chạy export lớn đã được duyệt; một attacker có thể lấy một record nhạy cảm. Volume/bytes/unique pages là **risk signal** khi kết hợp role, purpose, recipient, thời gian, policy, baseline. Không đặt quy tắc “mọi GET trên 1.000 bản ghi là breach”.

### 9.4. URL/query/header exposure

Gateway có thể log raw URLs chứa reset token hoặc email, dù app logs sạch. Giám sát **route templates thay full URL**, custom response headers và redirect destinations; test với synthetic markers trong approved environment.

### 9.5. GraphQL, gRPC, WebSocket, SSE

- GraphQL: schema/field selection drift, nested resolver authorization, aliases/fragments, query cost.
- gRPC: method-level/field-level auth, metadata/trailers, protobuf unknown fields.
- WebSocket/SSE: current permission after revoke, cross-tenant subscriptions, long-lived session.
- Streaming responses: dữ liệu đã gửi trong chunks trước khi error vẫn có thể là exposure.

Một phép kiểm HTTP status code không bao trùm các giao thức này.

## 10. Database monitoring: grants, data reads và xuất dữ liệu

### 10.1. Privilege drift

Theo dõi các thay đổi có thể mở quyền:
- GRANT SELECT tới roles/role groups mới.
- Default privileges mở tables mới.
- Table/view owner thay đổi.
- Role có BYPASSRLS/superuser mới.
- RLS disable hoặc policy sửa.
- View/security-definer function mở underlying data.
- External replica/read-only BI role được cấp raw fields.
- Export job service account đổi quyền hoặc nguồn.

**Role có SELECT rộng là potential exposure**, không chứng minh đã execute một SELECT. Correlate với access/query metadata khi điều tra.

### 10.2. Query audit mà không log bind PII

Theo policy và DB capabilities, nên ghi **workload role, normalized query fingerprint, approved table/view, rows/bytes band, duration, source/region, purpose decision**. Không log full SELECT result hay raw SQL literals. Một query fingerprint có thể suy ra operation mà không cần lưu email predicate.

### 10.3. Row/tenant authorization cần kiểm riêng

Database role được phép truy vấn một view vẫn có thể lấy dữ liệu tenant khác nếu RLS/join sai. Tín hiệu nên ghi **policy DENY và scope mismatch**. Runtime monitoring không thay integration tests trên actual DB identity.

### 10.4. Read replica lag liên quan dữ liệu đã xóa/sửa

Sau correction/delete hoặc revoke role, replica đọc chậm có thể phục vụ dữ liệu cũ. Giám sát WAL replay/apply progress và trusted source version barrier khi yêu cầu; không dùng một timestamp cũ của PostgreSQL khi primary idle làm chứng cứ lag tuyệt đối. Quan trọng là **event/permission state cụ thể đã áp chưa**, không phải lag trung bình đẹp.

### 10.5. Khi SQL phải truy cập PII

Incident investigation có thể cần xác minh một query đã đọc field nhạy cảm. Quyền điều tra phải case-scoped; dùng query metadata và approved sample process. Không lấy hàng triệu rows từ production chỉ để xem DLP detector có phát hiện không.

## 11. Messaging, DLQ và streaming exposure

Kafka/RabbitMQ/SQS có semantics khác nhau nhưng đều cần biết **ai nhận dữ liệu gì**.

### 11.1. Message envelope

Giám sát:
- Payload field allowlist/schema version và classification.
- Key/partition key có chứa direct identifier không.
- Headers/attributes có token, cookie, email hoặc trace baggage nhạy cảm không.
- Producer identity, approved topic/queue.
- Consumer group, read ACL/permissions drift.
- Retry/DLQ age, volume, disposition, redrive approval.
- Mirror/connector/CDC destination và region change.

Không dùng full record.value trong logs để tính anomalies.

### 11.2. ACK không chứng minh xóa

Kafka offset commit không xóa log record; RabbitMQ ACK có queue semantics riêng; SQS receive/visibility/delete lại khác. Monitoring cần **per-copy retention/cleanup evidence**. Một DLQ trống không nói gì về broker backup, analytics warehouse hoặc vendor đã nhận.

### 11.3. Redrive là sự kiện data-sharing mới

Một operator replay 2 triệu old messages có thể hồi sinh PII đã corrected/deleted hoặc phát lại notification trái quyền. Alert nên xét **approved case, actor, topic, event range, recipient, source deletion/version gate và output volume**, không lưu raw contents.

### 11.4. CDC và before/after images

Một connector bật snapshot toàn bảng hoặc thêm before images có thể chuyển raw PII ngoài contract dù downstream sink có filter. Theo dõi **replication source/table/column coverage, schema diff, connector config và actual output allowlist**. Sensor ở consumer cuối không bảo đảm raw data chưa đi qua broker.

### 11.5. Poison message là nguy cơ giữ dữ liệu lâu

Retry vô hạn và DLQ retention không owner có thể kéo dài dữ liệu cá nhân. Monitor **retry attempts/age, oldest message age, owner SLA, deletion ledger compatibility**, nhưng không index raw DLQ payload trong monitoring.

## 12. Logs, traces, metrics và APM là một data sink nhạy cảm

### 12.1. Observability self-leakage

Một app gọi logger.error với full **CustomerDTO**; một agent tự capture HTTP body; một span attribute gắn email để tiện tìm. Dữ liệu nhạy cảm vào log store rồi có thể được chia sẻ cho on-call, vendor hoặc chat notification.

### 12.2. Tín hiệu cần có

- Unknown/disallowed log field names.
- Request/response body capture feature enabled.
- Trace baggage chứa forbidden sensitive keys.
- Secret-like values in restricted scanner output.
- New exporter/collector/subprocessor/region.
- Sudden increase in large log entries, error-body dumps.
- Excessively long log retention or public/read-all access.
- Exception handler logging raw SQL params, input payload.
- Metrics label schema drift/high-cardinality identifiers.

### 12.3. Đừng đưa match raw vào alert

Một detector phát hiện chuỗi có hình dạng token nên phát **findingType=SECRET_LIKE, fieldPath, sourceRef, count, confidence, action**, không gửi token vào Slack hoặc PagerDuty. Nếu secret thật đã lộ, cần **rotate/revoke theo incident workflow**, không chỉ xóa log line.

### 12.4. Trace/span và metric labels

OpenTelemetry baggage, span attributes, resource attributes và exemplars có thể gắn IDs dễ liên kết. Prometheus không phù hợp dùng một time series cho mỗi email/customer/session. Giữ labels cardinality thấp: service, route_template, data_class, decision, reason_code, sink_type.

### 12.5. Sanitize cả incident tickets

Monitoring alert truyền sang ticket/email/chat/on-call mobile cũng tạo copies. Chỉ kèm safe eventRef, owner, severity, policy, metadata và link restricted tới evidence (nếu được phép). Không paste screenshots raw log/PII làm “chi tiết tiện xem”.

## 13. Object storage, export và file downloads

### 13.1. Object/Bucket posture signals

- Public ACL/bucket policy thay đổi.
- Cross-account grants hoặc external sharing enabled.
- Object class/region khác approved policy.
- Object versions/snapshots không có lifecycle.
- Unusual high-volume downloads/export job.
- Signed URLs sống quá policy, recipient auth không current.
- Filename/object key chứa identity trực tiếp.
- Bucket mới thiếu data owner.
- Migration/restore tạo copy ngoài inventory.
- Encryption key/IAM access drift.

### 13.2. Không đồng nhất download hợp lệ với export đúng mục đích

Một admin có quyền download file vẫn có thể export ngoài approved purpose. Cần **recipient, scope, number of records, field set, purpose và current approval**. Network volume chỉ là tín hiệu, không đủ để kết luận violation.

### 13.3. Format chứa hidden data

PDF có text layer/embedded objects; XLSX có hidden sheets/comments; CSV có extra columns; ZIP có hidden entries/filenames; image có EXIF/OCR. Đối với data class nhạy cảm, dùng **file contract tests và restricted content inspection** khi có quyền; monitoring thông thường ghi **format, classification, approved manifest, detected unexpected path**, không đính raw file.

### 13.4. Source-side minimization

Một reporting pipeline chỉ cần counts mà dựng full Parquet customer snapshot trong staging là exposure dù final CSV sạch. Monitor **query projection/data product contract, temp object catalog, export manifest và cleanup**, không chỉ final report attachment.

### 13.5. Cloud object version/backup

Xóa current object không tự xóa every version, replica, archive hoặc client download. Data lifecycle monitoring cần trạng thái per-copy và limitations; không gắn một metric **all_data_erased=1** khi chưa có evidence ở mọi sink.

## 14. Network egress, SaaS/vendor và data sharing

### 14.1. Egress policy monitor

Tại approved egress gateway/adapter, ghi:
- Source workload identity, approved purpose.
- Destination service/recipient ID và region/account.
- Data class/approved field contract.
- Decision allow/deny/quarantine.
- Safe bytes/requests bucket theo service.
- Rule/policy version.
- Observed transfer status và điều kiện chứng minh.

Không ghi full HTTP body để phục vụ mọi dashboard. Đối với TLS, inspection chỉ khi có thẩm quyền và kiến trúc phù hợp; metadata flow không chứng minh chính xác payload content.

### 14.2. SaaS mới là mục đích/người nhận mới

Thêm connector từ BI sang marketing, APM exporter mới hoặc vendor dùng phụ trợ là **change in data sharing**. Alert nên gắn data owner và contract review, không tự phê duyệt vì domain thuộc công ty lớn.

### 14.3. Cross-region

Một replica/queue mirror/bucket mới ở vùng khác có thể làm raw PII đi ngoài phạm vi đã duyệt. Monitor topology/config và approved region registry; nghĩa vụ pháp lý/cross-border phải do authority quyết định, không hardcode “mọi transfer đều cấm”.

### 14.4. Vendor ACK chỉ là một bước

Một recipient nhận deletion request và trả 200 không đủ chứng minh họ và mọi subprocessor/backups đã xóa. Monitoring ghi **ACKNOWLEDGED, VERIFIED_FOR_SCOPE, PARTIAL, UNKNOWN** theo actual evidence/contract.

### 14.5. Phát hiện destination không đủ policy

Một event có destination unknown và dataClass CONTACT_PERSONAL nên kích hoạt restrict/review, không tự cho phép rồi quan sát. Network allowlist không tự giới hạn fields; cần data contract/purpose enforcement riêng.

## 15. Analytics, search và AI/RAG exposure monitoring

### 15.1. Warehouse/BI

- Raw source tables xuất sang analytics ngoài approved purpose.
- Schema mới tự được ETL SELECT *.
- BI account có quyền SELECT full customer notes.
- Dashboard count/filter có khả năng small-group inference.
- Scheduled export mới hoặc public share link.
- Derived dataset không có TTL/owner/deletion lineage.

Tín hiệu có thể là **schema drift, role/grant diff, data product contract violations, export metadata và source version status**.

### 15.2. Search

Search index/snippet/cache có thể chứa thông tin đã sửa/xóa. Monitor source ACL propagation, document version, tenant filter status, invalidation outcome; test synthetic canaries trong search query authorized/unauthorized.

### 15.3. RAG

Khi actor tenant A yêu cầu câu trả lời, retriever phải filter chunks của B **trước khi đưa vào prompt**. Monitor:
- Authorization decisions cho retrieved chunk references.
- Index/source ACL version mismatch.
- Prompt/tool outbound recipient contract.
- Presence of forbidden synthetic canary trong authorized test.
- Deletion propagation lag đến vector store/embedding.
- Prompt tracing/data retention settings.

Một answer không lộ marker chưa chứng minh **provider prompt không chứa dữ liệu B**. Cần test fake provider request và retriever result trong isolated env.

### 15.4. Prompt injection không được là nguồn quyền

Một document chứa chỉ thị gửi full file cho external endpoint không được thay data/tool authorization. Monitoring ghi **tool invocation denied by purpose/scope** và canary test; không replay raw malicious prompt trong every alert.

### 15.5. ML training/test leakage là khái niệm riêng

Trong ML, leakage còn có nghĩa features/labels từ tương lai hoặc test set lọt vào training, làm performance estimate sai. Đó là vấn đề khác **privacy exposure**, dù có thể đồng thời tồn tại. Đừng dùng một metric ML leakage để kết luận không có PII egress.

### 15.6. AI provider logs và embeddings vẫn là copies

Có encryption hoặc embeddings không làm dữ liệu tự anonymous. Xem provider/subprocessor, model/prompt logs, eval datasets, embeddings, backups và deletion/retention; monitoring chỉ có thể claim những sink có evidence.

## 16. Development, testing và CI/CD exposure monitoring

### 16.1. Test data vẫn có vòng đời

Một production snapshot được copy sang staging, một JUnit failure in full response vào CI hoặc screenshot từ preview environment có thể lan raw PII rộng hơn production. Monitoring cần phát hiện:
- Production-derived data ở môi trường chưa approved.
- Database snapshots hoặc backups mới được clone.
- Test fixture provenance UNKNOWN.
- Raw secrets trong code, config, artifacts hoặc build logs.
- Public preview app/bucket và leftover CI volumes.
- Untrusted pull request được cấp production credentials.
- New log exporter/AI coding assistant nhận source chứa PII.
- Retention quá dài ở CI reports/videos/logs.

### 16.2. Secret scanning không phải PII governance toàn diện

Scanner regex/entropy có thể thấy API key hoặc email-like values, nhưng không phát hiện được mọi notes, inferred attributes, nested structured outputs hay vendor misuse. Phải kết hợp **file provenance, classification, recipient policy, contract tests và environment posture**.

### 16.3. Không dùng secret thật để thử detector

Dùng fake marker trong isolated repository/test artifact có quyền; không commit token production rồi chờ alert. Nếu phát hiện credential thật, containment gồm **revoke/rotate và điều tra access**, không chỉ xóa commit mới.

### 16.4. Preview environment drift

Một preview environment mới có thể tự tạo DB/bucket/queue, public URL và logs. Monitor creation/teardown, classification, synthetic fixture policy, IAM, snapshots, service credentials; nếu teardown thất bại, tạo owner ticket và trạng thái PARTIAL.

### 16.5. Dùng synthetic có pattern representative

Canary và fake PII có thể test detector, nhưng absence of matches không chứng minh production dữ liệu sạch. Phải báo phạm vi data type và false-negative limitations.

## 17. Monitoring correction, deletion, revoke và restore

### 17.1. Dữ liệu đã sửa vẫn có thể bị phục vụ

Khi source đổi email hoặc xóa record, các sink có thể cập nhật trễ: read replica, cache, retry/DLQ, BI, AI index, provider. Monitoring nên theo **source lifecycle version, required policy effectiveAt, per-sink applied version hoặc scoped disposition**.

### 17.2. Bảng trạng thái vòng đời

| Sink | Tín hiệu mong đợi | Không được suy ra |
|---|---|---|
| Primary DB | Source mutation/hold decision confirmed | Replica đã replay |
| Read replica | Verified apply/version gate | Backups erased |
| Cache/search | Invalidation/index update receipt | Downloaded files erased |
| Kafka/DLQ | Replay guard/retention state | ACK = physical deletion |
| Warehouse/BI | Derived record cleanup/version | Vendor đã cleanup |
| RAG/vector | Source ACL and deletion reconcile | Model weights tự quên |
| Object store | Version-aware disposition | Browser/device copy gone |
| Vendor | Contractual attestation by scope | HTTP 200 = all copies erased |
| Snapshot/restore | Current ledger reapplied before reopen | Old bytes đã bị vật lý xóa |

### 17.3. Monitoring không tạo deletion ledger chứa raw PII

Ledger cần safe scoped record reference, policyVersion, effectiveAt, purpose, disposition, provenance và retention; không copy full deleted record. ScopeRef vẫn có khả năng liên kết nên phải hạn quyền.

### 17.4. Restore reappearance alert

Nếu restore job mở API/CDC consumers trước khi reapply current deletion decisions, phải alert/block theo risk. Test synthetic old snapshot + current tombstone/version, xác minh stale data không hồi sinh. Một API 404 dưới role không có quyền không đủ làm evidence deletion.

### 17.5. Retention-only khác available-for-processing

Dữ liệu có legal hold có thể cần giữ nhưng không còn được dùng cho BI/marketing. Giám sát **read/use attempts ngoài allowed hold purpose** và ngăn destructive cleanup trái thẩm quyền; không coi lưu giữ là phép xử lý vô hạn.

### 17.6. Cần thấy unknown copies

Đừng báo “all data deleted” nếu browser downloads, cloud backup, vendor subprocessor hoặc object versions chưa có evidence. Monitor backlog UNKNOWN/PARTIAL với owner và remediation deadline đã duyệt.

## 18. Detection patterns: metadata first, content scan second

Có nhiều cấp detector, cần chọn cấp ít xâm nhập nhất đủ cho mục đích.

| Pattern | Dữ liệu dùng để phân tích | Khả năng |
|---|---|---|
| Contract/field path check | Schema/field names | Phát hiện extra fields, không cần values |
| Classification label gate | Data class/purpose/recipient | Quyết định policy trước transfer |
| Authorization decision event | Actor type, verified scope, reason | Deny/trend, không có raw row |
| Role/IAM drift diff | GRANT/ACL/policy changes | Phát hiện potential exposure |
| Egress allowlist verdict | Workload/destination/class | Chặn unknown recipients |
| Data volume anomaly | Counts/bytes bands | Suspicious spikes, không chứng minh content |
| Synthetic canary | Fake unique marker | Tìm đường dữ liệu vượt scope trong test |
| Regex/entropy scanning | Data plane content | Có FP/FN, cần restricted handling |
| ML-based classifier | Approved data sample/features | Có bias/drift, bảo vệ sample/model |
| Correlation/SIEM | Nhiều events đã sanitize | Giảm false positives, không tự chứng minh breach |

### 18.1. Đặt detector sớm

Ưu tiên **source/serializer/adapter gate** để chặn PII thừa trước khi ra topic, log hoặc SaaS. Scanner ở SIEM sau sự kiện là lớp phát hiện, không ngăn dữ liệu đã bị lưu bên nhận.

### 18.2. Schema rule và unknown fields

Nếu API cho thêm field tên secondaryEmail, contract checker phải fail ngay cả khi sample value null. Một value-based regex có thể không thấy gì và bỏ lỡ regression. Field allowlist cần đệ quy cho nested objects/arrays.

### 18.3. Detection theo actual output

Một Java record có approved fields nhưng middleware/serializer tự thêm baggage hoặc default error body vẫn có thể leak. Integration tests cần capture actual bytes ở approved mock sink; monitoring runtime cần instrumentation ở đúng boundary.

### 18.4. Classification sau transformation

Một aggregate count theo nhóm nhỏ, hashed customer ID hoặc embedding có thể vẫn linkable. Không tự hạ data class xuống PUBLIC chỉ vì “không còn email literal”. Detector lấy nhãn từ approved policy và threat model.

### 18.5. Missing/unknown metadata là tín hiệu

Một export job thiếu purposeRef hoặc không biết recipient phải được treat RESTRICT/REVIEW theo chính sách. Đừng tự ghi dataClass=NONE để tránh alert.

## 19. Regex, entropy, checksum và false positives

### 19.1. Regex chỉ là heuristic

Pattern email như chuỗi chứa **@** có thể match test domains, code comments hoặc random tokens; bỏ sót obfuscated email, nested binary, attachments và custom identifiers. Phone patterns theo vùng khác nhau, số dài có thể là timestamp hoặc ID.

### 19.2. Entropy không xác định secret một cách chắc chắn

Chuỗi random-looking có thể là test hash/UUID; token ngắn có thể có entropy thấp. Secret detection tốt hơn khi xét **known formats, context, source location, exposure path, credential validity theo quy trình có thẩm quyền**; không validate bằng cách gọi credential lên external service lạ.

### 19.3. Whitelist sai có thể che leak

Một allowlist cho domain **example.test** hợp lý trong synthetic CI không nên tự áp vào production domain. Nếu chỉ suppress tất cả email-looking strings từ service/reporting, có thể bỏ qua PII thật. Exceptions cần environment, purpose, owner, expiry.

### 19.4. Scanning PII có thể nhân PII

Một log pipeline nhận raw payload để scan rồi index kết quả kèm matched substring đã tạo thêm copy. Thiết kế:
1. Quét trong trust boundary/secure pipeline.
2. Chỉ phát metadata: finding type, path, decision, match count, confidence.
3. Hạn retention của raw sample nếu thật sự được phê duyệt.
4. Không forward substring sang analytics/alert/chat.
5. Có deletion và audit của scanner artifacts.

### 19.5. False negatives từ format/encoding

PII có thể nằm trong:
- Base64/escaped strings hoặc URL encoding.
- Unicode/EAI/IDN và whitespace obfuscation.
- Image/OCR, PDF text layer, XLSX hidden sheet.
- Nested JSON/XML/Protobuf, compressed/archive files.
- Query results/parameters không nằm trong app logs.
- Encrypted payload mà scanner không giải mã.
- Small-group aggregates, linkage theo nhiều fields.

Không giải mã mọi binary trong common observability chỉ để tăng recall. Review risk, format-specific controls và sampling limitations.

### 19.6. Quản precision/recall theo test data

Synthetic test suite có known-positive và known-negative cases để đo detector performance. Không lấy accuracy tổng thể làm đủ khi bỏ sót secrets/highly sensitive fields; báo theo class, data source, detection location, confidence và failure impact.

## 20. Synthetic canary và privacy-preserving validation

### 20.1. Canary hoạt động thế nào?

QA đưa marker giả như **CANARY_PRIVATE_NOTE_TENANT_A_84K** vào trường synthetic được định nghĩa là private. Monitor quan sát liệu marker xuất hiện ở **forbidden mock recipient, report output, error log, retry/DLQ hoặc RAG context** khi test route chạy thật không.

### 20.2. Test manifest

~~~json
{
  "testRunRef": "synthetic-exposure-demo-031",
  "markerRef": "CANARY_PRIVATE_NOTE_TENANT_A_84K",
  "classification": "TEST_CONFIDENTIAL",
  "sourceFixtureRef": "tenant-a-notes-demo",
  "approvedSinks": ["isolated-test-db"],
  "forbiddenSinks": [
    "booking-summary-api",
    "mock-bi-recipient",
    "test-app-error-log",
    "test-dlq",
    "mock-ai-provider-context"
  ],
  "collectorRetentionRef": "QA_CANARY_EVIDENCE_V2",
  "captureRawPayload": false,
  "result": "NOT_EXECUTED"
}
~~~

### 20.3. Positive control là bắt buộc

Nếu collector không nhận traffic vì mạng hỏng hoặc pipeline bị disable, absence of marker không là PASS. Phải xác minh mock sink nhận **một approved safe event/field**, request count, route/method đúng rồi mới đánh giá forbidden marker absence.

### 20.4. Canary còn có nguy cơ leakage nếu dùng sai

Không dùng email/token thật làm marker, không gửi marker ra endpoint không được phép, không đưa marker vào third-party training set chỉ để “theo dõi”. Mock captures và CI reports có lifecycle riêng.

### 20.5. Không kết luận global safe từ một canary

Một positive synthetic canary test chứng minh đường đã kích hoạt và guard/monitor phản ứng như mong đợi trong environment đó. Không chứng minh vendor backups, mobile downloads, encrypted archives hoặc rare error paths an toàn.

## 21. Thiết kế metrics với cardinality thấp

### 21.1. Counter thay raw data

Giả định instrument ở policy enforcement:

~~~text
data_protection_policy_decisions_total{
  service="booking-api",
  route="booking-summary",
  data_class="contact_personal",
  decision="block",
  reason="field_out_of_scope"
} 17

data_protection_detector_findings_total{
  detector="schema_field_guard",
  sink_type="api_response",
  finding="unexpected_field",
  severity_candidate="high"
} 17

data_protection_telemetry_delivery_total{
  pipeline="safe_policy_events",
  outcome="accepted"
} 54321
~~~

Đây là định dạng **minh họa series**, không phải số liệu thực. Labels phải từ **enums/allowlists cardinality thấp**, không lấy raw URL, email, tenantId, requestRef, SQL text hoặc file path.

### 21.2. Những metrics cần thiết

| Metric class | Ví dụ | Cần chú ý |
|---|---|---|
| Preventive decision | allow/block/review counts | Block tăng có thể là detector hoạt động tốt |
| Contract drift | unexpected field count | Field name không phải raw value |
| Access drift | roles/grants/RLS change count | Không tự suy đã đọc |
| Egress | unknown destination requests | Recipient policy cần authoritative |
| DLP finding | by type/sink/confidence | FP/FN, không phải confirmed breach |
| Telemetry health | producer drop/queue lag | No alert có thể vì sensor dead |
| DLQ/backlog | age, disposition, unowned | Không in message body |
| Lifecycle | source/sink version gap | Snapshot/broker semantics khác |
| Retention | overdue copies with owner | Legal hold exception không auto violation |
| Evidence quality | verified/partial/unknown per sink | Một verified sink không phải global |
| Response | acknowledge/triage/remediate latency | Không chỉ giảm số alerts |

### 21.3. Không biến actor IDs thành labels

Một metric cho mỗi customer/email sẽ gây high cardinality và sao chép linkable identifiers. Với điều tra một request, dùng restricted event store qua safe eventRef theo approval, không ép Prometheus làm hồ sơ khách hàng.

### 21.4. Cẩn thận với route names

Một route template **/appointments/{id}/summary** an toàn hơn full path có customer IDs. Không dùng arbitrary user-provided operation name làm label; normalize trước khi emit.

### 21.5. Điều kiện metric drop/ingestion failure

Phải đo **accepted, rejected, dropped events, buffer/collector health, schema validation failure và alert evaluation delay**. Nếu policy event producer lỗi nhưng app vẫn chạy, monitor mất visibility; alert “sensor blind” quan trọng bằng detection alerts.

## 22. SLI/SLO và detection quality

### 22.1. Các SLI quan trọng

- **Sensor coverage:** audited high-risk data-flow edges / known high-risk edges.
- **Policy enforcement coverage:** high-risk egress flows có verified gate / tổng high-risk egress flows đã inventory.
- **Telemetry health:** accepted safe events / expected emitted safe events theo instrumentation contract.
- **Detector recall trong synthetic tests:** known-positive markers/rules detected / total known-positive exercised.
- **Detector precision trong labeled review:** true policy violations / sampled alerts đã review đủ.
- **Detection delay:** event-to-detection latency theo class.
- **Triage delay:** alert-to-owner acknowledgement.
- **Containment delay:** confirmed exposure to scoped containment (khi measurable).
- **Unknown-copy backlog:** số sinks/copies chưa có evidence và tuổi tồn.
- **Schema/permission drift time-to-detect:** diff-to-alert latency.

### 22.2. Không định nghĩa SLO chỉ bằng “zero leaks”

Nếu detector bị tắt, zero findings vẫn được thoả dù thực tế rủi ro cao. Nên có SLO về **coverage, instrumentation health, test sensitivity, incident response, evidence quality**. Các targets phải theo risk policy, không tự áp ngưỡng chung.

### 22.3. Một số thước đo khó có ground truth

Precision/recall production thường không đo được toàn bộ vì các cases chưa biết. Dùng synthetic controlled tests và reviewed samples để ước lượng, nêu selection bias. Không coi “100% recall” trong 20 canaries là bảo đảm mọi PII pattern.

### 22.4. Không đánh đồng tăng violations với giảm security posture

Sau khi triển khai enforcement gate, số blocked events có thể tăng vì lần đầu phát hiện và chặn. Diễn giải cần kết hợp **production actual egress, schema changes, sensor rollout, control effectiveness và incident counts**.

### 22.5. Segmented metrics theo class/workload

Một token leak cực hiếm quan trọng hơn nhiều fake email-looking strings trong sandbox. Aggregate theo classification, sink type, purpose và severity để ưu tiên; tránh một overall score che nguy cơ cao.

## 23. Prometheus/PromQL: các truy vấn giám sát mẫu

Prometheus phù hợp metrics và alerting **nhờ labels cardinality thấp**. Nó không nên là kho PII hay log từng customer. Các tên metrics giả định bên dưới chỉ có nghĩa khi application/collector thật emit theo hợp đồng đã triển khai.

### 23.1. Tổng số quyết định block trong 5 phút

~~~promql
sum by (service, reason) (
  increase(
    data_protection_policy_decisions_total{
      decision="block"
    }[5m]
  )
)
~~~

Ý nghĩa: số lần bộ kiểm soát đã chặn theo service và **reason enum**. Tăng số lần chặn chưa chứng minh dữ liệu đã bị truyền; đôi khi là control đang hoạt động.

### 23.2. Tỉ lệ quyết định block trên tổng quyết định

~~~promql
sum by (service) (
  rate(data_protection_policy_decisions_total{
    decision="block"
  }[10m])
)
/
clamp_min(
  sum by (service) (
    rate(data_protection_policy_decisions_total[10m])
  ),
  0.001
)
~~~

Phần mẫu dùng clamp_min tránh chia zero gần 0. Ở service chưa có series, PromQL có thể trả **không có kết quả**, không mặc định 0; phải có metric về readiness/coverage. Tỉ lệ không tự nói có unauthorized transfer.

### 23.3. Schema drift theo sink

~~~promql
sum by (service, sink_type) (
  increase(
    data_protection_detector_findings_total{
      detector="schema_field_guard",
      finding="unexpected_field"
    }[15m]
  )
)
~~~

Không để label **fieldPath** chứa giá trị do khách nhập hoặc hàng triệu tên dynamic. Nếu cần field code cụ thể để triage, ghi vào restricted event store theo allowlist hoặc hash/key đã review, không dùng unbounded metric label.

### 23.4. Egress destination policy rejects

~~~promql
sum by (service, sink_type) (
  increase(
    data_protection_egress_decisions_total{
      decision="deny",
      reason="unapproved_destination"
    }[5m]
  )
)
~~~

Một số trường hợp denied đã ngăn lộ. Trong runbook cần phân biệt **attempt, blocked, observed transfer** theo provenance, không tự gọi mọi DENY là breach.

### 23.5. Unknown copy backlog

~~~promql
sum by (source_service, sink_type) (
  data_protection_copy_status{
    state="unknown"
  }
)
~~~

Đây là gauge giả định được producer xuất từ inventory đã review. Nó chỉ đầy đủ đến mức **discovery coverage**; 0 unknown không nghĩa mọi copy đã được biết.

### 23.6. Data policy event delivery failures

~~~promql
sum by (pipeline, outcome) (
  increase(
    data_protection_telemetry_delivery_total{
      outcome=~"dropped|rejected"
    }[10m]
  )
)
~~~

Đây là **monitor the monitor**: nếu telemetry bị drop, low alert volume có thể là mất tín hiệu.

### 23.7. Heartbeat và missing series

~~~promql
time() - data_protection_sensor_last_heartbeat_seconds{
  job="safe-policy-collector"
} > 300
~~~

Metric là gauge timestamp Unix seconds do sensor phát; ngưỡng 300 giây **chỉ là ví dụ**, phải theo SLO. Nếu series biến mất hoàn toàn, biểu thức này có thể không còn output. Với một expected job cụ thể có thể kiểm thêm:

~~~promql
absent(
  up{job="safe-policy-collector"}
)
~~~

Và nếu target vẫn được discover nhưng down:

~~~promql
up{job="safe-policy-collector"} == 0
~~~

**Chú ý:** absent() và up chỉ kiểm những target tương ứng; autoscaling/service discovery có thể thay expected cardinality. Dùng asset/collector inventory và test sensor-off cases thay vì giả định expression bất biến mọi topology.

### 23.8. Ngưỡng cần baseline/owner

Một policy reject > 0 ở production có thể cần investigation ngay cho SECRET, nhưng test traffic/sandbox có thể tạo expected rejects. Alert rules cần filter environment enum và severity/policy, không hardcode “một cảnh báo cho mọi service”. Tuning có expiry, owner, drift review.

## 24. Prometheus alert rules: từ metrics tới hành động

File dưới là **YAML minh họa cho PrometheusRule/rules concept**, không phải cấu hình copy-paste được mọi triển khai. Một số dự án dùng Kubernetes CRD khác schema; cần kiểm rule evaluator, naming và labels thực.

~~~yaml
groups:
  - name: sensitive-data-exposure-example
    interval: 30s
    rules:
      - alert: SensitiveFieldContractViolation
        expr: |
          sum by (service, sink_type) (
            increase(
              data_protection_detector_findings_total{
                environment="production",
                detector="schema_field_guard",
                finding="unexpected_field",
                severity_candidate="high"
              }[5m]
            )
          ) > 0
        for: 0m
        labels:
          severity: high
          category: data-protection
        annotations:
          summary: "Unexpected sensitive field blocked or detected"
          description: "Review safe event references in restricted case system."

      - alert: UnapprovedEgressAttempt
        expr: |
          sum by (service, sink_type) (
            increase(
              data_protection_egress_decisions_total{
                environment="production",
                decision="deny",
                reason="unapproved_destination"
              }[5m]
            )
          ) > 0
        for: 0m
        labels:
          severity: high
          category: data-protection
        annotations:
          summary: "Unapproved egress attempt"
          description: "Check decision origin before claiming transfer occurred."

      - alert: SensitiveTelemetryDrops
        expr: |
          sum by (pipeline) (
            increase(
              data_protection_telemetry_delivery_total{
                environment="production",
                outcome=~"dropped|rejected"
              }[10m]
            )
          ) > 0
        for: 5m
        labels:
          severity: warning
          category: monitoring-health
        annotations:
          summary: "Sensitive-data policy telemetry is incomplete"
          description: "Investigate dropped event coverage; zero findings may be blind."
~~~

### 24.1. Một counter increase > 0 không đồng nghĩa incident đã xác nhận

Trên đây là detector/egress **attempt signals**. Investigation phải phân biệt blocked/prevented, observed bytes, recipient acceptance và unauthorized access. Alert severity cần contextual rules từ classification/recipient/actor; không rely solely trên value PromQL.

### 24.2. Avoid PII in annotations

Không interpolated full URL, request body, tenant/customer refs hoặc matched secret vào alert annotations. Routing tới PagerDuty/chat/email có thể tạo data copy ở bên thứ ba; giữ generic message và restricted case link khi được phép.

### 24.3. Alerting tests

Trong isolated environment, tạo synthetic policy violation, đo:
- Metric thực được phát đúng labels.
- Rule được evaluate và alert đúng severity.
- On-call route tới đúng team, không lộ raw marker.
- False-positive case không page.
- Sensor-off/no-metrics được phát hiện độc lập.
- Alert resolves khi condition không còn, nhưng incident case không đóng tự động nếu historical copies pending.

### 24.4. Phân biệt high cardinality labels với safe references

Một annotation có link tới restricted incident case có thể tốt hơn gắn requestRef vào metric. Không đẩy dynamic IDs vào rule labels dùng grouping, vì label explosion ảnh hưởng hiệu năng và retention của TSDB.

## 25. Spring Boot/Java: ghi metric an toàn tại policy gate

Mẫu minh họa sử dụng **Micrometer MeterRegistry** và một interface thực thi policy nghiệp vụ giả định. Không phải thư viện DLP đầy đủ và không tự enforce authorization nếu chỉ copy lớp instrument.

~~~java
public enum DataClass {
    PUBLIC,
    INTERNAL,
    CONTACT_PERSONAL,
    CONFIDENTIAL,
    SECRET,
    UNKNOWN
}

public enum SafeDecision {
    ALLOW,
    BLOCK,
    REVIEW
}

public record SafeExposureDecision(
        String serviceCode,
        String routeCode,
        String environmentCode,
        DataClass dataClass,
        SafeDecision decision,
        String reasonCode,
        String policyRef,
        boolean observedTransfer
) {}

@Component
public final class DataProtectionMetrics {

    private final MeterRegistry registry;

    public DataProtectionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(SafeExposureDecision d) {
        // Các code bắt buộc đã được normalize bằng enum/registry.
        // Không lấy raw user input làm metric label.
        String service = normalizeService(d.serviceCode());
        String route = normalizeRoute(d.routeCode());
        String environment = normalizeEnvironment(d.environmentCode());
        String reason = normalizeReason(d.reasonCode());

        Counter.builder("data_protection_policy_decisions")
            .tag("service", service)
            .tag("route", route)
            .tag("environment", environment)
            .tag("data_class", d.dataClass().name().toLowerCase())
            .tag("decision", d.decision().name().toLowerCase())
            .tag("reason", reason)
            .register(registry)
            .increment();
    }

    private String normalizeService(String value) {
        return Set.of("booking-api", "booking-worker")
                .contains(value) ? value : "other";
    }

    private String normalizeRoute(String value) {
        return Set.of("booking-summary", "booking-export")
                .contains(value) ? value : "other";
    }

    private String normalizeEnvironment(String value) {
        return Set.of("production", "staging", "test")
                .contains(value) ? value : "unknown";
    }

    private String normalizeReason(String value) {
        return Set.of(
            "field_out_of_scope",
            "unapproved_destination",
            "record_scope_mismatch",
            "missing_purpose",
            "allowed"
        ).contains(value) ? value : "other";
    }
}
~~~

### 25.1. Vì sao dữ liệu không xuất hiện trong labels?

Đoạn mã **không nhận email, record content, arbitrary tenantId hoặc raw URL** làm metric. Cần dùng policy code đáng tin; nếu một field name chứa text do client gửi, normalize sang enum/other trước khi emit.

### 25.2. MeterRegistry không thay policy enforcement

Lớp trên chỉ ghi metric sau quyết định. Một handler vẫn có thể gửi full DTO nếu không **validate output field contract, trusted tenant/record scope và recipient**. Monitoring phải đứng cạnh một enforcement gate có test thật.

### 25.3. Tên counter và exporter naming

Micrometer logical counter trong ví dụ dùng tên không có hậu tố _total; Prometheus exporter thông thường xuất counter với hậu tố _total như các truy vấn PromQL. **Vẫn phải kiểm metrics endpoint thật theo Micrometer/registry/version đang triển khai**, vì naming conventions, filter và customizations có thể khác. Không tự thêm hậu tố hai lần; instrumentation test phải xác nhận actual series names và labels.

### 25.4. Đừng dùng toàn bộ customerRef trong audit event cũng như metric

Với investigation cần một ref linkable, hãy dùng restricted structured event store với ACL/retention rõ, không ép nó vào TSDB. Vẫn nên tránh raw PII trong safe event và alert.

### 25.5. Security events phải không ảnh hưởng business decision sai cách

Nếu metrics exporter unavailable, cần xử lý theo requirement của control: telemetry failure có thể tạo blind-spot alert; không vô tình fail-open một high-risk data egress chỉ vì collector hỏng. Tách **policy decision/enforcement** khỏi **telemetry delivery**, có degraded-mode policy được duyệt.

## 26. PostgreSQL: bảng audit metadata không chứa raw PII

Mẫu SQL minh họa nơi lưu **audit decision events đã sanitize**, không phải mọi log truy vấn và không phải permission policy đầy đủ.

~~~sql
CREATE TABLE data_protection_decision_events (
    event_ref TEXT PRIMARY KEY,
    observed_at TIMESTAMPTZ NOT NULL,
    source_ref TEXT NOT NULL,
    sink_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    policy_ref TEXT NOT NULL,
    data_class TEXT NOT NULL,
    field_path_code TEXT,
    actor_type TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    observed_transfer BOOLEAN,
    evidence_scope TEXT NOT NULL
);

-- Aggregate theo route/source và reason; không SELECT raw PII.
SELECT
    source_ref,
    sink_ref,
    reason_code,
    COUNT(*) AS decision_events
FROM data_protection_decision_events
WHERE observed_at >= :from_time
  AND observed_at < :to_time
  AND decision IN ('BLOCK', 'REVIEW')
GROUP BY source_ref, sink_ref, reason_code
ORDER BY decision_events DESC;
~~~

### 26.1. Vì sao chưa đưa actorRef/customerRef vào bảng?

Không phải mọi monitoring use case đều cần record-level identity. Nếu investigation cần case-scoped link, dùng restricted evidence store riêng và retention phù hợp; không để all dashboards join trực tiếp customer records.

### 26.2. Field path cũng có thể nhạy cảm

**field_path_code** nên là danh mục đã kiểm, không phải arbitrary user-supplied JSON key hoặc SQL expression chứa PII. Một dynamic path có thể chứa email/object ID. Validation phải normalize/deny unknown.

### 26.3. Table này cần access policy

Một audit table không chứa raw values vẫn có thể tiết lộ service capabilities, data classes, incident severity và actor context. Hạn GRANT SELECT, quy định retention, backup encryption và audit access; không tự public dashboards.

### 26.4. SQL aggregate không chứng minh không có violation

Nếu collector không nhận event, COUNT=0 là false confidence. Cần kiểm event producer/ingestion health, expected coverage và synthetic test. Không dùng SQL result empty làm chứng cứ mọi data exposure bằng 0.

## 27. YAML policy: quy tắc giám sát Sensitive data exposure

Đây là **policy schema minh họa**, không phải cấu hình được mọi SIEM, Spring, Prometheus hoặc cloud provider hiểu sẵn. Muốn triển khai cần policy compiler/enforcement và tests.

~~~yaml
policy_id: SENSITIVE_DATA_EXPOSURE_MONITORING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Monitoring
topic: Sensitive data exposure
version: 1
state: APPROVED_EXAMPLE

governance:
  data_owner_ref: team/customer-data
  purpose_owner_ref: team/booking-business
  security_owner_ref: team/security
  observability_owner_ref: team/monitoring
  application_owner_ref: team/booking-platform
  privacy_records_ref: team/privacy-records
  incident_owner_ref: team/security-incident
  unknown_owner: RESTRICT_AND_ESCALATE

authority:
  data_inventory_ref: BOOKING_DATA_MAP_V4
  data_classification_ref: BOOKING_CLASSIFICATION_V4
  purpose_registry_ref: BOOKING_PURPOSES_V3
  recipient_registry_ref: APPROVED_DATA_RECIPIENTS_V5
  field_contracts_ref: BOOKING_FIELDS_BY_PURPOSE_V4
  row_scope_authority_ref: BOOKING_AUTHZ_V3
  retention_registry_ref: BOOKING_COPY_LIFECYCLE_V3
  unknown_classification: RESTRICT_AND_REVIEW
  unknown_purpose_or_recipient: DENY

monitoring_scope:
  required_boundaries:
    - API_SERIALIZATION
    - DATABASE_PRIVILEGES
    - DATABASE_READ_QUERY
    - MESSAGE_ENVELOPE_AND_DLQ
    - LOGS_TRACES_APM
    - OBJECT_STORAGE_EXPORTS
    - EXTERNAL_EGRESS
    - ANALYTICS_AND_AI_RAG
    - BACKUP_RESTORE_AND_DELETION
    - DEVELOPMENT_TESTING_ARTIFACTS
  require_owned_data_flow_edges: true
  unknown_asset_is_coverage_gap: true
  instrumentation_health_required: true

enforcement_signals:
  field_contract_violation:
    required: true
    record_raw_value: false
    record_normalized_field_code: true
  unauthorized_record_or_tenant_read:
    required: true
    use_verified_server_scope: true
  unapproved_recipient:
    required: true
    pre_egress_block_when_policy_requires: true
  new_schema_field:
    required: true
    policy_review: true
  role_acl_rls_or_object_policy_drift:
    required: true
    owner_review: true
  old_data_reappearance:
    required: true
    use_versioned_deletion_ledger: true

detection:
  prefer_metadata_and_contract_controls: true
  allow_restricted_content_scanning_only_by_policy: true
  synthetic_canary_scope_ref: QA_APPROVED_CANARIES_V2
  do_not_use_real_secrets_as_canary: true
  detector_model_and_rules_versioned: true
  false_positive_review_required: true
  missing_sensor: ALERT_ON_COVERAGE_GAP
  exceptions_need_owner_and_expiry: true

telemetry:
  labels_allowlist:
    - service
    - route_template
    - environment
    - data_class
    - sink_type
    - decision
    - reason_code
    - detector_code
  deny_labels:
    - email
    - customer_id
    - token
    - full_url
    - raw_path
    - sql_literal
  raw_value_in_alert: false
  raw_payload_in_metric: false
  raw_body_in_log: false
  normalize_untrusted_labels_to_other: true
  evidence_store_ref: RESTRICTED_POLICY_EVENTS_V2
  telemetry_transport_ref: MONITORING_TLS_V2
  telemetry_retention_ref: MONITORING_EVIDENCE_RETENTION_V3

alerting:
  route_by_data_class_and_sink: true
  severity_policy_ref: DATA_PROTECTION_ALERT_SEVERITY_V3
  alert_message_metadata_only: true
  require_positive_sensor_health: true
  unknown_copy_backlog_has_owner: true
  do_not_claim_confirmed_breach_from_regex_match: true

lifecycle:
  source_correction_and_revoke_monitoring: true
  per_sink_copy_inventory_required: true
  backups_and_restores_review_required: true
  legal_hold_registry_ref: DATA_HOLDS_V2
  no_immediate_physical_erase_claim_without_evidence: true
  vendor_attestation_ref: THIRD_PARTY_COPY_VERIFICATION_V2
  unknown_sink_status: PARTIAL_OR_UNKNOWN

change_triggers:
  - new_sensitive_field_or_classification
  - new_api_or_export_endpoint
  - new_db_role_or_rls_change
  - new_broker_topic_or_dlq
  - new_monitoring_agent_or_log_exporter
  - new_saas_region_or_subprocessor
  - new_ai_rag_context_source
  - copy_retention_or_legal_hold_change
  - new_ci_runner_or_preview_environment
  - restore_or_failover
  - exposure_finding_or_sensor_outage
~~~

### 27.1. Không phải cứ có YAML là đã giám sát được

Cần data inventory, actual sources, instrumentation và runtime verification. Một field mới xuất do serializer nhưng policy registry không updated phải bị alert/restrict ở boundary; không auto add vào allowlist.

### 27.2. Các ngưỡng không được điền tùy tiện

Severity/rate baselines và retention tham chiếu chính sách do người có thẩm quyền duyệt. Ví dụ không định nghĩa tất cả token matches là identical incident severity, cũng không tự hứa xử lý toàn vendor copies trong một thời lượng không có bằng chứng.

### 27.3. Policy version thay đổi là sự kiện audit

Khi owner phê duyệt recipient mới hoặc đổi field contract, ghi changeRef, reviewer, effectiveAt và re-run contract tests/alert unit tests. Monitoring không tự xóa lịch sử alerts chỉ vì policy mới hợp lệ.

## 28. JSON evidence: incident signal và trạng thái sao chép

Monitoring nên ghi **bằng chứng vừa đủ** để điều tra, không tự trở thành hồ sơ chứa raw PII. Một finding có thể là:

~~~json
{
  "findingRef": "exposure-finding-demo-021",
  "observedAt": "2026-11-30T10:15:00Z",
  "sourceRef": "booking-api",
  "sinkRef": "daily-report-export",
  "environment": "isolated-integration",
  "dataClass": "CONTACT_PERSONAL",
  "reasonCode": "UNEXPECTED_FIELD_PATH",
  "fieldPathCode": "sampleCustomerEmail",
  "purposeRef": "BOOKING_AGGREGATE_REPORT",
  "policyRef": "BOOKING_REPORT_FIELDS_V4",
  "actorType": "SERVICE",
  "detectorRef": "SCHEMA_GUARD_V2",
  "findingConfidence": "HIGH",
  "policyDecision": "BLOCK",
  "observedTransfer": false,
  "confirmedUnauthorizedRead": "UNKNOWN",
  "rawMatchedValueStored": false,
  "alertSeverity": "HIGH",
  "evidenceStatus": "VERIFIED_FOR_TESTED_BOUNDARY",
  "incidentOwnerRef": "team/booking-security",
  "knownCopyStatuses": [
    {
      "sinkRef": "mock-http-response",
      "state": "NOT_TRANSFERRED_BY_TESTED_GATE"
    },
    {
      "sinkRef": "test-app-logs",
      "state": "VERIFIED_NO_MATCH_FOR_TESTED_PATH"
    },
    {
      "sinkRef": "production-apm-vendor",
      "state": "NOT_ASSESSED"
    }
  ],
  "limitations": [
    "synthetic environment and tested schema version",
    "no production recipient or backup inspection"
  ]
}
~~~

### 28.1. Không biến không biết thành false

Nếu observedTransfer chưa thể xác định, sử dụng UNKNOWN hoặc trạng thái phân loại tương đương, không gán false chỉ vì metric thiếu. Tương tự, **confirmedUnauthorizedRead=UNKNOWN** khác chắc chắn không có truy cập.

### 28.2. EventRef và policyRef có ích hơn payload

Một investigator có thể dùng safe eventRef truy restricted evidence theo approval; common alert chỉ cần runbook, severity, source/sink codes và owner. Không đưa full response sample hoặc customer list vào paging notifications.

### 28.3. Evidence status gắn môi trường và thời điểm

**VERIFIED_FOR_TESTED_BOUNDARY** tại isolated integration không đồng nghĩa **VERIFIED_FOR_PRODUCTION**. Mọi claim cần source version, collector health, method, time window, coverage, limitations và owner.

### 28.4. Bằng chứng về xóa cũng có trạng thái độc lập

Một sink có thể USE_RESTRICTED nhưng vật lý còn trong backup; một vendor có ACK request nhưng chưa chứng minh purge. Data protection monitoring nên hỗ trợ **PER_SINK_VERIFIED, PARTIAL, UNKNOWN, RETENTION_PENDING và HOLD_APPLIED** thay vì global boolean.

## 29. Pseudocode: monitor nhưng không để monitor làm lộ dữ liệu

~~~text
evaluateSensitiveDataAction(action, principal, source, destination):
    identity = authoritativeIdentity.requireCurrent(principal)
    classification = dataRegistry.requireCurrent(source)
    purpose = purposeRegistry.requireApproved(action.useCase)
    recipient = recipientRegistry.requireApproved(destination)
    allowedFields = fieldContracts.requireApproved(
        classification, purpose, recipient
    )
    allowedScope = recordPolicy.requireVerifiedScope(
        identity, source, purpose
    )

    if action.recordScope not permittedBy allowedScope:
        emitSafeDecision(
            sourceCode, sinkCode, "record_scope_mismatch", BLOCK
        )
        return DENY

    if action.fields not subsetOf allowedFields:
        emitSafeDecision(
            sourceCode, sinkCode, "field_out_of_scope", BLOCK
        )
        return DENY

    if destination not approvedFor classificationAndPurpose:
        emitSafeDecision(
            sourceCode, sinkCode, "unapproved_destination", BLOCK
        )
        return DENY

    executeAuthorizedMinimalProjection(action)
    emitSafeDecision(
        sourceCode, sinkCode, "approved", ALLOW
    )
    return ALLOWED

ingestSafeSignal(event):
    if eventContainsRawPayloadOrSecrets:
        rejectFromCommonTelemetryAndAlertOnUnsafeProducer()
        routeOnlyApprovedMetadataToRestrictedTriage()
        return REJECTED_UNSAFE_EVENT

    canonical = normalizeAllowlistedDimensions(event)
    if not policyRegistryRecognizes(canonical.policyRef):
        emitSafeMonitoringGap("unknown_policy_reference")
        return REVIEW

    metrics.incrementCounters(canonical)
    evidenceStore.appendMetadataOnly(canonical)
    correlationEngine.evaluate(canonical)
    return ACCEPTED

correlateExposureSignals(window, asset):
    signals = authorizedMetadataStore.selectBySafeAssetRef(
        window, asset
    )
    context = currentPolicyAndDataMap.requireCurrent(asset)

    finding = assess(
        privilegeDrift=signals.privilegeChanges,
        blockedFields=signals.schemaViolations,
        observedEgress=signals.egressReceipts,
        confirmedAccess=signals.accessEvidence,
        scanConfidence=signals.heuristicFindings,
        sensorCoverage=signals.health,
        allowedPurpose=context.purpose,
        recipient=context.recipient,
        dataClass=context.classification
    )

    if missingSensorOrUnknownRecipient:
        finding.status = PARTIAL_OR_UNKNOWN
    else:
        finding.status = evidenceBoundAssessment()

    routeMetadataOnlyAlertToApprovedOwner(finding)
    doNotAttachMatchedValueOrFullRequest(finding)

onSourceCorrectionDeleteOrRevoke(change):
    recordTrustedLifecycleVersionAndScope(change)
    monitorReplicaCacheQueueSearchAnalyticsAndVendorStatuses()
    denySensitiveStaleReadsPerCurrentPolicy()
    createOwnerTicketsForMissingSinkEvidence()
    doNotClaimAllCopiesErasedFromOneSuccess()
~~~

### 29.1. Không dùng alert engine làm authorization oracle

Code minh họa cho một **policy enforcement point** tự xác minh actor/purpose; monitoring downstream quan sát kết quả. Nếu mọi requests phải chờ SIEM quyết định quyền thì khi SIEM lỗi có nguy cơ fail-open hoặc mất availability không kiểm soát. Thiết kế enforcement và asynchronous telemetry rõ.

### 29.2. Sensor nhận raw payload phải bị giới hạn

Trong một số high-risk use cases cần scanner sâu, chỉ chạy ở nơi đã được phép, phát sanitized findings và quản retention của raw samples. Pseudocode trên đại diện **common telemetry gateway**, không ngăn secure, case-scoped forensic process dưới thẩm quyền.

### 29.3. Không bắt buộc lưu recordRef trong metric

Per-case investigation có thể dùng restricted safe reference sau authorization, nhưng event aggregator không cần broadcast raw subject identity. Use-case-driven minimization áp dụng cả security team.

### 29.4. Unknown phải tạo công việc

Một missing sensor, unknown copy hoặc unowned connector là coverage gap với owner/remediation, không bị biến thành PASS do thiếu metric.

## 30. SIEM correlation: kết hợp nhiều tín hiệu thay một regex

### 30.1. Ví dụ điều tra một role báo cáo

Tại thời điểm T:
1. Role **booking_report_reader** nhận GRANT mới trên raw customer table.
2. Query pattern thay từ approved view sang full-table scan.
3. Object export worker tạo file lớn ở bucket mới.
4. Cloud egress metadata cho thấy transfer tới recipient chưa registry.
5. Các policy events thiếu field contract version của job đó.

Tương quan này có thể nâng mức nghi vấn, nhưng **không tự chứng minh tên/records nào đã bị đọc hoặc bên ngoài đã nhận PII**. Cần case-scoped investigation và evidence.

### 30.2. Chuỗi event nên là metadata

~~~mermaid
sequenceDiagram
    participant IAM as DB/IAM change detector
    participant Q as Query metadata monitor
    participant E as Egress policy gateway
    participant C as SIEM correlation
    participant O as Security on-call

    IAM->>C: new raw SELECT privilege (role ref)
    Q->>C: unusual normalized query volume
    E->>C: unapproved destination attempt BLOCKED
    C->>C: Join by safe workload/asset/time/policy
    C->>O: Metadata-only finding + severity + runbook
    O->>C: Triage outcome: risk / transfer / unknown
~~~

### 30.3. Correlation keys phải đủ an toàn

Join theo **normalized workload identity, safe resource ref, time window, deployment version, approved caseRef**. Không tự đưa email/customerId làm common correlation key, vì SIEM sẽ giữ thêm linkable PII với retention dài.

### 30.4. Nguồn thời gian và ingest delay

Clock skew, batch ingestion delay, queue retry và duplicate telemetry có thể làm event order sai. Correlation phải phân biệt **eventTime, ingestTime, sourceVersion** và deduplicate safe eventRef; tránh khẳng định sequence dựa trên timestamps chưa synchronized.

### 30.5. Tương quan giúp giảm false positives

Một high-volume BI export có approval/version/recipient hợp lệ có thể không thành alert khẩn. Ngược lại, một single SECRET-like payload tới external unknown destination có thể cần ưu tiên cao dù volume nhỏ. Không đặt rule “tăng bytes là chắc chắn lộ”.

### 30.6. Detector consensus không thay ground truth

Nhiều sensors dùng cùng raw source/heuristic có thể đồng thời sai. Triage cần independent evidence khi khả thi, ví dụ approved contract, actual serialized output từ synthetic tests, IAM diffs và recipient receipt metadata.

## 31. Alert severity, routing, suppression và ownership

### 31.1. Mô hình quyết định severity

Xét ít nhất:
- **Data sensitivity:** public/internal/contact/confidential/secret.
- **Actor/recipient:** authorized vs unknown/external/cross-tenant.
- **Evidence:** attempt blocked, policy drift, observed transfer, confirmed access.
- **Scope:** 1 record/batch/export/long-lived history, known vs unknown.
- **Persistence:** logs, DLQ, archive, vendor, backups.
- **Time:** ongoing/contained, corrected but stale copies.
- **Control health:** sensor complete hay blind spots.
- **Business/hold obligations:** không phá evidence khi contain.

### 31.2. Severity matrix gợi ý

| Dấu hiệu | Hướng xử lý | Lưu ý |
|---|---|---|
| Raw secret được xác minh có trong common log | Incident triage khẩn | Rotate/revoke theo scope; không nhắc lại secret |
| Cross-tenant HTTP result trong synthetic test | Release blocker/urgent review | Không tự gọi production breach |
| Unapproved external egress **blocked trước gửi** | High investigation tùy class | Không báo transferred nếu bị chặn |
| Privilege grant rộng chưa có query evidence | Permission drift investigation | Potential exposure, chưa confirmed download |
| Rare regex match trong sandbox | Triage/tuning | Có thể false positive |
| Sensor policy events ngừng phát | Monitoring-health incident | Không coi zero findings là safe |
| Vendor copy status UNKNOWN quá deadline | Escalate owner | Không tự declare erased |
| Approved bulk BI export trong window | Baseline monitoring | Không trang bị exception vô thời hạn |

### 31.3. Không gửi raw data trong paging

AlertManager/SIEM/chat/email thường sao chép alerts qua nhiều hệ thống. Dùng title tổng quát, safe source/sink, reason/status, severity, runbook link. Evidence chi tiết đặt trong restricted case system, với quyền và retention riêng.

### 31.4. Alert dedup và grouping

Group theo **service/sink type/data class/reason/time window**, không theo customer ID. Dedup để tránh hàng nghìn pages cho một bug serializer; không che multi-tenant breadth khi cần điều tra.

### 31.5. Suppression có expiry

Một maintenance window có thể tạo expected false positives hoặc synthetic exercise. Suppression phải có reviewer, owner, scope, reason, expiry và positive sensor-health test. Không suppress toàn bộ service sau một incident chưa khắc phục.

### 31.6. Routing theo authority

API contract drift → application + data owner; DB privilege drift → DBA + security; DLQ PII → messaging + privacy; external vendor transfer → security/privacy/vendor owner; CI prod-data finding → DevOps + data owner; sensor outage → observability team.

## 32. Monitoring health: hệ giám sát cũng có thể mù hoặc gây lộ

### 32.1. Blind spots thường gặp

- Collector offline nhưng app không báo.
- Rule deploy fail, metrics name đổi, labels không match.
- Sampling tỷ lệ quá thấp với rare events.
- Canary positive control không đi qua path.
- Cloud exporter sai region hoặc permission deny.
- Event buffering/drop sau process crash.
- Missing source/unknown topic không được inventory.
- Log redaction chỉ làm ở dashboard, raw storage vẫn có PII.
- Managed SaaS giữ dữ liệu ngoài quan sát.
- Alert routing rule bỏ team owner.
- Suppression hết hạn không được review.

### 32.2. Synthetic heartbeat và health checks

Một heartbeat không chứa PII có thể được gửi khi instrumentation/sensor sẵn sàng. Nhưng heartbeat alone không chứng minh content detection path đang hoạt động; chạy **synthetic known-positive và known-negative cases** có approved collectors để test end-to-end signal.

### 32.3. Monitoring self-privacy tests

Cố tình tạo fake email/token-like marker trong isolated test flow, kiểm:
- Application policy gate xuất safe event.
- Metrics không có marker trong labels.
- Logs/APM common sink không có raw marker.
- Alert annotation chỉ có safe code.
- Incident ticket không copy raw payload.
- Restricted evidence store retention đúng.
- Cleanup test artifacts hoàn thành theo scope.

### 32.4. Degraded mode

Nếu collector lỗi, không tự bỏ enforcement ở high-risk endpoint để tăng availability. Nếu hệ thống cần policy service để cho phép action, định nghĩa fail-closed/degraded safe path theo requirement được duyệt. Alert về telemetry loss phải độc lập với sensitive data breach claims.

### 32.5. Một hệ “không có findings” đáng tin khi nào?

Khi biết rõ sensor coverage, instrumentation healthy, negative & positive synthetic tests đạt, schema/role/inventory cập nhật và các sink giới hạn đã nêu. **Không thể chứng minh không có bất kỳ exposure nào trên toàn bộ systems**; chỉ có thể nói “không có finding trong phạm vi/điều kiện quan sát”.

## 33. Quy trình triage một alert exposure theo bằng chứng

Một event đến từ detector cần được hiểu như **đầu vào điều tra**, không phải kết luận chung. Quy trình đề xuất:

~~~mermaid
flowchart TD
    A["Safe exposure alert"] --> B["Check sensor health and provenance"]
    B --> C{"Valid data/contract signal?"}
    C -- "No/unknown" --> D["Investigate telemetry gap/tuning"]
    C -- "Yes" --> E["Resolve class + purpose + recipient"]
    E --> F{"Policy violation or unexplained risk?"}
    F -- "No" --> G["Document approved exception/baseline"]
    F -- "Yes" --> H["Contain with authorized owner"]
    H --> I["Scoped access/transfer investigation"]
    I --> J["Inventory downstream copies"]
    J --> K["Fix root cause + regression tests"]
    K --> L{"All relevant sink evidence complete?"}
    L -- "Yes" --> M["Close with scope-limited finding"]
    L -- "No" --> N["PARTIAL/UNKNOWN + owner/deadline"]
~~~

### 33.1. Xác minh detector không bị lỗi

- Metric/rule đã deploy và đúng version?
- Event source và collection path healthy?
- Synthetic/maintenance/test traffic có đang gây matched pattern?
- Detector có false-positive history?
- Có nguyên nhân schema change hợp lệ nhưng policy registry chưa sync?
- Có target/sink bị loại khỏi coverage?

Không suppress mà chưa xem source; không bỏ qua signal chỉ vì hôm qua cũng có alert.

### 33.2. Đánh giá business context

Từ safe metadata và policy authority, xác minh:
- Data class và actual field contract.
- Actor/workload/principal type và verified tenant scope.
- Source/sink/recipient và region.
- Approved purpose/effective time.
- Action bị chặn trước transfer hay đã có output.
- Role/ACL change gần đó.
- Message/file/backup lifecycle và possible copies.

### 33.3. Tách ba câu hỏi điều tra

1. **Cấu hình cho phép?** Rủi ro privilege/ACL/IAM.
2. **Hành vi đã diễn ra?** Access/query/egress/delivery receipts.
3. **Có unauthorized disclosure?** So actual action với purpose, record/field/recipient policy và evidence.

Một trong ba có thể UNKNOWN, không nên chuyển tất cả thành “breach=true”.

### 33.4. Containment không phá evidence hoặc availability vô kiểm soát

Các hành động có thể là disable riêng export route, revoke specific credential, block unapproved destination, restrict DLQ, stop connector/AI ingestion, reset unsafe logging. Cần hiểu hold/retention/DR dependency trước khi purge hay shutdown broad resources.

### 33.5. Chuyển từ alert sang incident ticket an toàn

Ticket chỉ chứa **safe findingRef, source/sink/policy refs, severity, observed state, owner, impacted scope ước tính có caveat, remediation tasks và restricted evidence link**. Không copy raw customer IDs, emails hay matches vào body.

### 33.6. Closure theo từng sink

Các trạng thái nên có:
- PREVENTED_AT_GATE.
- POTENTIAL_EXPOSURE_REDUCED.
- VERIFIED_ACCESS_FOR_SCOPE.
- TRANSFER_CONFIRMED_FOR_SCOPE.
- USE_RESTRICTED.
- COPY_DISPOSAL_PENDING.
- VENDOR_ACKNOWLEDGED_NOT_VERIFIED.
- CLEANUP_VERIFIED_FOR_SCOPE.
- PARTIAL_WITH_OWNER.
- UNKNOWN.

Không nâng “PREVENTED” thành “chưa từng tồn tại raw data” nếu historical copies có từ phiên bản cũ.

## 34. Runbook sự cố Sensitive data exposure

### 34.1. Runbook A — API serializer đưa field email ngoài contract

**Tín hiệu:** policy gate hoặc synthetic test phát hiện fieldPath secondaryEmail ở endpoint booking summary.

1. Đối chiếu approved field contract/purpose/actor và policy version.
2. Xác định alert là BLOCK trước transfer, observed response hay test-only detection.
3. Hạn hoặc rollback serializer/endpoint nếu có rủi ro hiện hữu theo change policy.
4. Tìm deployment đầu tiên, schema migration, DTO mappers và clients liên quan.
5. Kiểm cache/CDN, exports, exception logs, APM và API gateway theo data lineage.
6. Tránh tạo thêm raw response dumps để làm evidence.
7. Sửa explicit output projection và runtime contract tests (nested fields/header/error).
8. Test negative cross-tenant + positive owner control.
9. Đánh giá production history riêng, không đóng copies cũ từ kết quả CI PASS mới.
10. Ghi closure theo scope, unresolved sinks, owner và action tiếp theo.

### 34.2. Runbook B — DB report role có SELECT raw PII

**Tín hiệu:** GRANT mới hoặc privilege drift tạo effective SELECT trên bảng customers.

1. Xác thực actual role/GRANT chain, RLS/bypass và approval.
2. Nếu ngoài policy, restrict permission theo authorized change/incident workflow.
3. Tách **potential ability to read** khỏi evidence actual query/access.
4. Kiểm query fingerprint, access/egress metadata, connected BI jobs, snapshots/exports.
5. Không SELECT full customers trong common troubleshooting session.
6. Chuyển report sang approved aggregate view hoặc curated data product.
7. Review table owner/security-definer role và default privileges cho tables mới.
8. Thêm permission drift alert và tests với actual reporting identity.
9. Rà derived BI/vendor copies, retention và deletion workflow nếu affected.
10. Báo mức chắc chắn của exposure và actual access; không suy diễn từ GRANT.

### 34.3. Runbook C — Token/PII xuất hiện trong APM/logs

1. Nếu production secret có khả năng bị lộ, kích hoạt credential revoke/rotation theo risk.
2. Ngăn logger/middleware tiếp tục capture body/secret headers.
3. Xác định app, exporter, collector, index, log/trace region và support access.
4. Kiểm log retention, copies, dashboards, alert/ticket forwarding và backups.
5. Không paste raw token vào incident chat hoặc screenshots.
6. Sửa structured log/trace attributes và optional body capture.
7. Test bằng synthetic secret-like canary trong isolated env.
8. Xác minh common log sinks chỉ còn safe metadata trong tested path.
9. Request provider disposal/attestation khi cần theo agreement; chưa có evidence thì UNKNOWN.
10. Kết luận tác động theo phạm vi và hạn kiểm soát.

### 34.4. Runbook D — DLQ giữ raw PII lâu hoặc bị cấp quyền quá rộng

1. Hạn viewer/redrive roles ngoài scope; kiểm current consumer ACLs.
2. Xác định topic/queue, source event, data class, DLQ schema và backup/mirror locations.
3. Đánh giá raw original key/value/headers, exception error envelope **bằng authorized metadata/limited inspection**.
4. Không purge khi còn legal hold/recovery obligation hoặc ownership chưa rõ.
5. Chặn future raw copy nếu có thể: minimal producer event, safe error metadata.
6. Sửa retention/triage owner, bounded retries và DLQ lifecycle.
7. Test synthetic poison-message/replay/permission revoke.
8. Kiểm ETL/BI recipients và historical exports liên quan.
9. Đối chiếu broker-specific semantics, không coi offset/ACK là erase.
10. Ghi raw copies verified/retention pending/unknown.

### 34.5. Runbook E — Object storage/public export hoặc external egress

1. Xác minh object/recipient/destination/purpose và IAM posture drift.
2. Hạn access hoặc block unapproved egress theo approval, cân nhắc business/hold obligations.
3. Xác định object versions, signed links, download history, cross-region replication.
4. Phân biệt public ACL risk, observed downloads và confirmed unauthorized recipients.
5. Review export manifest/file field set, PDF/XLSX hidden data, staging copy.
6. Không tải raw file vào local workstation chỉ để xem detector match.
7. Sửa object policy, source projection và current recipient authorization.
8. Kiểm vendor/partner/data transfer contract, incident obligations theo authority.
9. Lập per-copy remediation cho backups, clients, SaaS storage.
10. Ghi hạn chế của download logs (có thể thiếu/không phủ mobile device).

### 34.6. Runbook F — Cloud region, SaaS connector hoặc subprocessor mới

1. Xác nhận topology/connector version, actor tạo và thời điểm hiệu lực.
2. Xem data classes thực chuyển, có PII raw hay chỉ aggregate.
3. Đối chiếu approved region/recipient/processing purposes với registry.
4. Nếu unknown, hạn data transfer tiếp theo khi policy yêu cầu.
5. Tách config capability, observed connection và confirmed data transfer.
6. Kiểm replication/mirror, backups, log exporter và vendor subprocessor scope.
7. Đánh giá legal/contract requirements qua người có thẩm quyền.
8. Cập nhật IaC guard, connector approval workflow và egress tests.
9. Yêu cầu vendor evidence khi có historical copies.
10. Báo UNKNOWN/PARTIAL khi data transfer/disposal không xác minh được.

### 34.7. Runbook G — RAG context lấy tài liệu sai tenant

1. Kiểm canary/test finding hay observed production behavior.
2. Hạn retrieval route/tool nếu current source ACL không đảm bảo.
3. Xác minh principal, tenant, document ACL, chunk metadata, index version.
4. Kiểm retriever output **trước** model invocation, fake provider outbound context và final answer.
5. Không coi answer không lộ marker là bằng chứng prompt không chứa chunk.
6. Sửa source ACL filter, query plans, index sync và tool auth.
7. Test prompt-injection synthetic, nested retrieval, deletions, role revokes.
8. Review embeddings/prompt logs/provider retention như downstream copies.
9. Nếu có production disclosure, xác định scope từ permitted evidence.
10. Closure nêu tested corpus/chunk/actor/provider scope và unknowns.

### 34.8. Runbook H — Restore/replay làm xuất hiện dữ liệu đã xóa

1. Cách ly restore job hoặc pause consumers đang rehydrate dữ liệu cũ.
2. Xác nhận source deletion/correction/hold ledger, event/source version.
3. Kiểm read replica, DB snapshot, broker retry/DLQ, BI, cache/search/RAG.
4. Ngăn consumer gửi reminder theo contact cũ hoặc tái tạo record deleted.
5. Reapply authoritative current lifecycle decisions trước reopen theo policy.
6. Test synthetic old-upsert vs newer tombstone/version fence.
7. Dùng verifier có quyền/scope đúng, không suy physical erase từ 404/RLS deny.
8. Kiểm backup/immutable storage và legal holds, không phá copy trái thẩm quyền.
9. Ghi per-sink VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN và restore gate evidence.
10. Cập nhật DR runbook và regression tests để phát hiện reappearance.

### 34.9. Runbook I — Hệ monitoring mất tín hiệu

1. Alert sensor-health hoặc canary positive control fail.
2. Kiểm source instrumentation, new metric names, exporter, collector, queue/backpressure.
3. Kiểm rule engine, labels, service discovery, time skew và alerts routing.
4. Không tuyên bố no exposure vì số findings về 0.
5. Nếu high-risk gate không thể quyết định, xử lý degraded/fail-closed theo policy.
6. Hạn thời gian và phạm vi blind spot, ghi impacted services/data flows.
7. Khôi phục telemetry bằng safe metadata, không bật full body logging để “bù”.
8. Test known-positive/known-negative synthetic events end-to-end.
9. Triage backlog of unknown exposures theo risk khi cần.
10. Báo coverage restored, period with unknown evidence và reviewer signoff.

### 34.10. Closure không được vượt evidence

> Đã phát hiện field contactEmail ngoài contract qua policy gate của dịch vụ booking-report; lần thử được chặn trước egress trong scope build X. Đã sửa serializer, kiểm CI, gateway và fake APM. Các bản report từng tạo ở production, tải về thiết bị, log vendor và backups chưa được xác minh đầy đủ, được gán owner và deadline review. **Overall status: PARTIAL_WITH_DOWNSTREAM_REVIEW.**

Đây là kết quả minh họa trung thực hơn “mọi dữ liệu đã an toàn” khi chỉ một luồng mới PASS.

## 35. Bộ kiểm thử giám sát Sensitive data exposure — 100 tình huống

Kiểm thử nên chạy bằng **synthetic tenants, fake contact/secret markers, broker/test topics, mock vendors, role fixtures và isolated collectors**. Không dùng raw customer data hoặc secret production làm mẫu. Các tình huống kiểm **sensor, policy/alert verdict, negative controls và scope-limited evidence**, không chỉ code app.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| T01 | API mới chưa có owner trong inventory | Coverage gap và owner review |
| T02 | New topic chứa data class UNKNOWN | RESTRICT/REVIEW |
| T03 | Contract registry thiếu purposeRef | Không auto allow |
| T04 | SaaS connector mới không nằm recipient registry | Unapproved recipient alert |
| T05 | New region replica chưa duyệt | Topology/data transfer drift signal |
| T06 | Data class bị tự hạ nhãn khi serialize | Classification drift detection |
| T07 | Log exporter mới xuất hiện ngoài map | Coverage review |
| T08 | Data lineage thiếu backup mirror | UNKNOWN copy status |
| T09 | Sensor không có owner | Monitoring coverage fail |
| T10 | Policy version mới chưa được tests nhận | Contract/approval review |
| T11 | Booking summary serialize email thừa | Field guard BLOCK + safe finding |
| T12 | Nested JSON secondaryEmail xuất ngoài contract | Recursive schema finding |
| T13 | GraphQL resolver lộ contact của tenant B | Auth/field violation signal |
| T14 | gRPC metadata/trailer chứa fake token marker | Metadata policy finding |
| T15 | WebSocket stream vẫn gửi sau role revoked | Stale authorization alert |
| T16 | API GET record tenant B với actor A | Cross-tenant DENY event |
| T17 | Actor dùng client tenantId để mở record | Server-scope failure signal |
| T18 | Bulk export query pages tăng đột biến | Contextual anomaly, không auto breach |
| T19 | Redirect URL chứa fake contact/token | Safe URL/egress contract finding |
| T20 | API error body echo validation payload | Safe error failure event |
| T21 | Reporting role nhận GRANT raw SELECT | Privilege drift/potential exposure |
| T22 | GRANT qua inherited group role | Effective privilege review |
| T23 | App role được BYPASSRLS/superuser | High-risk role alert |
| T24 | RLS trên table bị disabled | Security configuration drift |
| T25 | View/security-definer trả full customers | View/query path violation |
| T26 | Pool reuse tenant context của request trước | Cross-tenant test detection |
| T27 | SELECT * từ sensitive source sang staging | Projection/contract alert |
| T28 | Read replica lag sau source delete | Freshness/version gate alert |
| T29 | Query audit bật raw SQL literal email | Telemetry self-leak signal |
| T30 | DB audit SELECT metadata nhưng không PII | No false data-leak incident |
| T31 | Kafka producer value chứa contactEmail thừa | Envelope schema finding |
| T32 | Kafka message key dùng email | Key minimization failure |
| T33 | Kafka headers có fake access token | Header scanning finding |
| T34 | New unapproved Kafka consumer group | ACL/recipient drift |
| T35 | Kafka offset committed | Không báo record deleted |
| T36 | RabbitMQ ACK completed | Không gọi all copies erased |
| T37 | SQS visibility timeout redelivery | Duplicate/replay monitored |
| T38 | DLQ original payload có synthetic private marker | Restricted DLQ exposure signal |
| T39 | DLQ retry age vượt approved policy | Retention/backlog owner alert |
| T40 | Redrive old event sau source consent revoke | Current policy gate/suppression |
| T41 | App logger in full fake CustomerDTO | Raw log field violation |
| T42 | APM exporter tự capture request body | Observability drift alert |
| T43 | Trace baggage chứa synthetic email | Sensitive baggage violation |
| T44 | Metrics label dùng customerRef/email | Label schema/cardinality reject |
| T45 | Alert annotation có matched fake secret | Alert sanitization fail |
| T46 | Incident ticket tự copy raw JSON | Downstream exposure finding |
| T47 | Safe policy event thiếu raw payload | Expected metadata-only success |
| T48 | High-cardinality untrusted route label | Normalize to approved route/other |
| T49 | Common log scanner giữ raw matched substring | Scanner self-leak detection |
| T50 | APM encrypted storage nhưng operator read-all | Access policy review |
| T51 | Export bucket public ACL thay đổi | Cloud posture alert |
| T52 | Object sharing tới unknown account | Recipient/IAM drift |
| T53 | CSV report chứa forbidden phone column | Export schema signal |
| T54 | XLSX hidden sheet chứa fake email | Format-specific inspection finding |
| T55 | PDF black overlay còn text layer | True-redaction test finding |
| T56 | ZIP filenames chứa raw synthetic identity | Filename policy violation |
| T57 | Final report aggregate nhưng raw staging Parquet | Source-side minimization alert |
| T58 | Signed URL vẫn dùng sau role revoke | Current download auth failure |
| T59 | Object current version deleted, old versions remain | Cleanup PARTIAL |
| T60 | Unknown external download not observable | UNKNOWN, không giả định safe |
| T61 | BI account SELECT full customers không approved | Access/purpose mismatch alert |
| T62 | Small-group aggregate count=1 | Disclosure risk review |
| T63 | ETL auto adds secondaryEmail source field | Schema drift/field contract finding |
| T64 | Search result snippet lộ note tenant khác | Source ACL violation |
| T65 | RAG retriever lấy chunk B cho actor A | Retrieval policy alert |
| T66 | RAG answer sạch nhưng prompt gửi chunk B | Provider egress FAIL |
| T67 | AI tool theo prompt injection gọi external URL | Tool auth/egress denied |
| T68 | Embedding từ raw restricted notes | Pre-ingest classification review |
| T69 | RAG chunk đã delete vẫn retrievable | Deletion propagation alert |
| T70 | AI provider prompt logs ngoài approved retention | Vendor copy review |
| T71 | Dev staging khôi phục production raw snapshot | Test-data provenance alert |
| T72 | CI artifact chứa synthetic secret marker | Artifact scanner finding |
| T73 | Secret thật trong git được phát hiện | Secret incident/rotation flow |
| T74 | Untrusted PR nhận production credential | CI policy deny |
| T75 | Preview environment public bucket mới | IaC/resource exposure drift |
| T76 | Preview teardown còn volumes/snapshots | Cleanup PARTIAL/owner |
| T77 | Known-positive canary xuất hiện forbidden mock sink | Alert fired, payload not rebroadcast |
| T78 | Known-negative safe event | No false urgent alert |
| T79 | Mock collector nhận 0 traffic vì lỗi | BLOCKED, không PASS |
| T80 | Synthetic test chỉ bao phủ HTTP không DLQ | Coverage partial |
| T81 | Source email corrected, replica replay delayed | Stale sensitive read alert |
| T82 | User role revoked, queued export pending | Current policy suppression |
| T83 | Kafka old upsert sau newer deletion | Reappearance guard |
| T84 | Backup restored trước deletion | Restore gate required |
| T85 | Legal hold active, janitor cố purge | Hold-aware block |
| T86 | Retention-only record vào marketing BI | Unauthorized purpose finding |
| T87 | Vendor trả 200 cho delete request | ACKNOWLEDGED, not VERIFIED |
| T88 | Vendor backup không có evidence | UNKNOWN copy backlog |
| T89 | Verifier thấy 0 rows vì RLS deny | Không gọi physically erased |
| T90 | Cleanup main topic nhưng DLQ vẫn có records | Per-sink PARTIAL |
| T91 | Metric counter tăng nhưng rule name đổi | Alert evaluation contract test |
| T92 | Sensor metric không phát | Heartbeat/absent target alert |
| T93 | PromQL rate series missing vì không có samples | Not interpreted as zero exposure |
| T94 | Alert filter environment loại nhầm production | Rule unit test failure |
| T95 | Suppression exception không có expiry/owner | Governance drift alert |
| T96 | Alert chứa raw user ID trong label | Sanitization fail |
| T97 | Duplicate events từ retry | SIEM dedup/correlation semantics |
| T98 | SIEM time skew làm đảo order | EventTime/ingestTime distinction |
| T99 | 99 low-risk checks pass, 1 SECRET leak test fails | High risk not green |
| T100 | API/DLQ tests PASS, SaaS/vendor backups UNKNOWN | Overall PARTIAL_WITH_SCOPE |

### 35.1. Nhóm các test theo mục tiêu

**Inventory/authority (T01–T10):** Bảo đảm biết nơi có data, owner, classification, purpose và version.

**Application/database (T11–T30):** Field/row policy, cross-tenant, schema drift, RLS/role, replica consistency.

**Messaging/observability (T31–T50):** Message envelope, retry/DLQ, log/tracing/metrics self-leakage.

**Storage/analytics/AI (T51–T70):** Export formats, bucket/recipient, BI, search, RAG prompt/tool/derived copies.

**Testing/lifecycle (T71–T90):** CI/preview, canary positive controls, deletion, hold, restore/vendor evidence.

**Alerting assurance (T91–T100):** Sensor health, PromQL rule correctness, suppression expiry, event correlation và honest scope reporting.

### 35.2. Test case minh họa: khi sensor được cấp đủ tín hiệu

~~~text
TEST_ID: T77
ENVIRONMENT: isolated-qa
SOURCE_FIXTURE: synthetic-notes-tenant-a
CANARY_REF: CANARY_PRIVATE_NOTE_TENANT_A_84K
ALLOWED_SINK: test-db-source
FORBIDDEN_SINK: mock-bi-export
POSITIVE_CONTROL: mock collector received approved safe event
EXPECTED: extra field blocked and safe finding emitted
OBSERVED: no forbidden bytes transferred; policy metric incremented
RESULT: PASS_FOR_TESTED_PATH
LIMITATIONS: production vendor/backups, client downloads not covered
~~~

### 35.3. Một case FAIL cần trigger remediation nhưng không in data

Báo **testRef, data class, forbidden field code, sink, policyVersion, source schema/commit, whether blocked or observed**; không đưa raw marker/PII/secret vào common logs. Trong isolated synthetic test có thể giữ marker trong restricted fixture, nhưng alert phải chỉ ghi code.

### 35.4. Test absence luôn có positive control

Nếu DLP collector không chạy, không thấy marker là false PASS. Bắt buộc một safe known-positive event đi qua đúng sensor route; nếu không, BLOCKED/FAIL_FOR_COVERAGE. Kiểm telemetry delivery, rule evaluation và alert routing độc lập.

### 35.5. Một trăm test không đồng nghĩa một trăm phần trăm bao phủ

Tổng số cases không chứng minh all prod regions, agents, vendors, backup stores hoặc customer devices đều đã được xem. Báo **data-flow edges tested, identities, versions, blind spots, false-negative classes và unknown copies**.

## 36. Case study: monitoring exposure trong nền tảng đặt lịch đa tenant

**Hệ thống giả định:** Spring Boot booking API, PostgreSQL primary và read replica, Redis, Kafka outbox/retry/DLQ, object storage, BI/warehouse, notification vendor, logs/APM và RAG support search. Hệ thống có **tenant A/B** và dữ liệu:

~~~text
appointments(
    appointment_ref,
    tenant_id,
    customer_ref,
    status,
    start_at,
    contact_email,
    phone_number,
    support_notes,
    source_version
)

customer_preferences(
    customer_ref,
    tenant_id,
    reminder_allowed,
    marketing_allowed,
    policy_version
)

export_jobs(
    job_ref,
    requested_by_ref,
    purpose_ref,
    recipient_ref,
    approved_fields_ref,
    state
)
~~~

### 36.1. Nhu cầu nghiệp vụ được phê duyệt

| Consumer | Purpose | Dữ liệu được phép |
|---|---|---|
| Booking summary API | Owner xem trạng thái đặt lịch | appointmentRef/status/day |
| Daily aggregate BI | Báo cáo hoạt động | day/status/count với scope phù hợp |
| Reminder service | Gửi thông báo được phép | Current contact tại delivery boundary |
| Support case UI | Xử lý case được giao | Approved case summary |
| Data lifecycle coordinator | Sửa/xóa/retention | Scoped version/decision refs |
| DB/queue monitoring | Health/access policy | Metrics/audit metadata, không raw PII |
| RAG support | Context theo source ACL | Approved chunks/fields, không cross-tenant |

### 36.2. Tình huống có nhiều tín hiệu cùng lúc

Ngày phát hành mới, một mapper đưa secondaryEmail vào report JSON; một BI role được GRANT SELECT raw customers; Kafka DLQ chứa full CustomerDTO từ exception handler; APM exporter gắn contactEmail thành span attribute. Đồng thời một app client ở tenant B đang sử dụng cache key thiếu tenant.

**Nếu chỉ xem 5xx/latency/CPU, mọi chỉ số có thể vẫn xanh.** Để tìm exposure, cần sensor ở output contract, DB/IAM, broker/DLQ, logs/APM và tenant/cache authorization.

### 36.3. Detection signal map

| Sự kiện | Detector | Event/metric metadata | Mức diễn giải |
|---|---|---|---|
| JSON extra field | Serializer contract | field code + policyRef + BLOCK | Policy violation, transfer tùy gate |
| DB GRANT rộng | IAM/DB diff | role code/table class/changeRef | Potential exposure |
| Full DTO trong DLT | Broker schema guard | topic class/schema violation | Data copy risk, cần scope |
| Email trong APM attribute | Log/trace schema scanner | forbidden attribute code | Observability self-leak |
| Cross-tenant cache | Synthetic A/B negative test | source/sink/tenant-scope mismatch | Test failure, production impact unknown |
| Replay old event | Version/lifecycle gate | event/source version codes | Stale data suppression |
| Unknown vendor copy | Copy inventory | sinkRef/status UNKNOWN | Evidence gap |

### 36.4. Ví dụ luồng xử lý blocked field

~~~mermaid
sequenceDiagram
    participant User as Tenant A owner
    participant API as Booking API
    participant Policy as Output policy gate
    participant Audit as Safe evidence store
    participant M as Metrics/alerts
    participant SOC as Security triage

    User->>API: GET booking summary
    API->>Policy: Proposed serialized fields
    Policy->>Policy: Compare purpose/fields/tenant
    alt Unexpected secondaryEmail
        Policy-->>API: BLOCK response path
        Policy->>Audit: Metadata-only violation event
        Policy->>M: increment blocked field counter
        M->>SOC: Safe severity/owner/runbook alert
    else Approved fields only
        Policy-->>API: Allow minimal response
        API-->>User: appointmentRef/status/day
    end
    SOC->>Audit: Check scope/version/evidence
    SOC->>SOC: Investigate historical copies separately
~~~

### 36.5. Correct containment không đồng nghĩa xóa hết

Data owner và security team quyết định:
1. Hạn export/report path nếu vi phạm và đã đưa ra client.
2. Revoke BI raw SELECT, chuyển sang approved aggregate view.
3. Sửa Kafka producer/DLT serialization và DLQ ACL.
4. Bỏ raw contact attribute khỏi APM.
5. Sửa cache key + current authorization.
6. Dùng synthetic tests A/B và monitoring health checks.
7. Điều tra bản export/log cũ theo thời điểm/recipient, không dump raw contents thêm.
8. Ghi vendor/backups/client downloads còn UNKNOWN nếu chưa verify.

### 36.6. Đánh giá detection noise

Nếu ngày QA chạy synthetic canary tests, **schema field rejection counter tăng**; đây có thể là kết quả đúng của enforcement gate. Metric phải có **environment/test label enum**, không tự suppress toàn route production. Tách expected test signals và unexpected production signals theo policy.

### 36.7. Một khách sửa/xóa contact giữa lúc event đang chờ

Giả sử sourceVersion 22 đã sửa email, còn Kafka event version 19 đang retry:
- Version gate của reminder consumer không được gửi tới recipient cũ nếu purpose đòi current contact.
- Monitoring ghi SUPPRESSED_STALE (không raw old/new emails).
- Copy coordinator kiểm cache, BI, DLQ, search và vendor states.
- Broker log còn old bytes theo retention không được tự ghi ERASED.
- Restore test đảm bảo old upsert không đánh bại newer deletion.
- Evidence per-sink làm rõ use restriction vs physical disposal.

### 36.8. Dashboard thực hành cho on-call

Không dùng email/tenant IDs làm label. Dashboard có thể hiển thị:

~~~text
High-risk policy blocks, per service/route template
Unexpected serialized fields, per data class
Unapproved destinations, per recipient category
Effective DB privileges drift, per source/table class
Broker DLQ/retry backlog age, per topic class
Telemetry dropped events/heartbeat, per collector
Known high-risk flow coverage, per workload
Deletion/restore copy statuses: verified, partial, unknown
Open incident investigations by severity and owner
Time since last synthetic known-positive detector exercise
~~~

### 36.9. Mẫu báo cáo cuối của case study

~~~json
{
  "assessmentRef": "booking-exposure-demo-review-05",
  "environment": "isolated-staging",
  "producerFieldGate": "PASS_FOR_TESTED_PATH",
  "dbRoleDriftAlert": "PASS_FOR_TESTED_ROLE",
  "dlqEnvelopeCheck": "PASS_FOR_TESTED_TOPIC",
  "apmSanitizationCheck": "PASS_FOR_FAKE_EXPORTER",
  "cacheTenantNegativeTest": "PASS_SYNTHETIC_A_B",
  "policyTelemetryHealth": "VERIFIED_IN_TEST",
  "historicalProductionExports": "UNKNOWN",
  "vendorLogCopies": "PARTIAL",
  "backupRestoreDisposition": "REVIEW_PENDING",
  "overallStatus": "PARTIAL",
  "limitations": [
    "No assertion that all client downloads were erased",
    "No independent inspection of every vendor subprocessor"
  ]
}
~~~

### 36.10. Giá trị khi chuyển từ “metrics xanh” sang “data-safe observability”

Mục tiêu không phải làm dashboard đỏ hơn mà là **tìm đúng boundary và chủ động chặn dòng dữ liệu không cần thiết**, biết nơi hệ thống chưa quan sát được, giảm alert noise và duy trì điều tra có căn cứ. Một trung tâm giám sát không cần đọc toàn bộ customers để làm tốt việc này.

## 37. KPI, governance và hoạt động review liên tục

### 37.1. KPI theo nguồn và điều kiện đo

| KPI | Định nghĩa | Điều không chứng minh |
|---|---|---|
| High-risk flow sensor coverage | Số data-flow edges đã có healthy signal / đã inventory | Discovery chưa chắc đầy đủ |
| Data-class contract coverage | Sinks có approved field/recipient contract | Contract tồn tại chưa bảo đảm enforce |
| High-risk blocked transfers | Gate ngăn attempts theo reason/class | Không chứng minh toàn incident |
| Confirmed exposures | Cases có evidence unauthorized disclosure | Số nhỏ có thể vì visibility thấp |
| Privilege drift rate | Số thay đổi role/ACL/RLS bị flag | Không chứng minh người đã đọc |
| Unapproved recipient detections | Destinations ngoài registry | Network metadata có thể không thấy payload |
| Telemetry dropped rate | Dropped/rejected vs expected events | Không đo tất cả missing invisible sensors |
| Synthetic detector sensitivity | Known-positive exercised và detected | Không đo mọi dạng PII |
| Detector precision estimate | Reviewed alerts true vs false theo sample | Sample selection bias |
| Mean detection delay | Event occurrence đến finding | Timestamps có skew |
| Triage response delay | Alert đến owner acknowledgement | Không thay containment |
| Containment lead time | Từ decision đến risk-reducing action | Có thể ảnh hưởng availability |
| Unowned copy backlog | Unknown sinks thiếu owner | Zero có thể do discovery kém |
| Cleanup scope verification | Per-sink verified outcomes | Không phải global erased |
| DLQ over-retention backlog | Items age vượt purpose/owner cadence | Policy/holds khác nhau |
| Log/trace raw PII findings | Telemetry minimization hiệu quả | Scanner false negative |
| Egress contract conformance | Approved recipient/fields | Vendor lifecycle riêng |
| RAG source ACL test results | Synthetic cross-tenant context guard | Provider backups ngoài scope |
| Restore reappearance test coverage | Old data blocked before reopen | Test không phải production erase |
| Policy drift age | Time từ change đến review | Không tự đánh giá impact |
| Alert routing accuracy | Correct on-call/data owner reached | Alert body có thể vẫn leak |
| Suppression expiry compliance | Exceptions reviewed/expired | Không có nghĩa false positives hết |
| QA artifact cleanup | Test copies disposed under policy | CI systems có blind spots |

### 37.2. Ai sở hữu phần nào?

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Classification, purpose, approved fields, retention |
| Service owner | Enforcement point, structured events, safe DTO |
| DBA | DB roles/RLS/query metadata/replica health |
| Messaging team | Topic/consumer ACL, retry/DLQ, replay/retention |
| Cloud/platform | IAM/egress/bucket/region, backups/restore |
| Observability team | Collectors, metrics, rule health, retention, PII-safe labels |
| Security/SOC | Threat model, correlation, triage, incident process |
| Privacy/legal/records | Processing/retention/hold/vendor obligations |
| BI/AI/Search team | Derived data, source ACL, prompt/external copies |
| QA | Synthetic canary tests, field/tenant negatives, sensor off tests |
| Vendor owner | Recipient registry, agreements, attestations |
| Auditor | Evidence interpretation and coverage limits |

### 37.3. Change review triggers

- New sensitive field/data source hoặc classification adjustment.
- New API/export/media format, GraphQL/gRPC tool, WebSocket stream.
- New DB role, view, RLS policy, replica or query provider.
- New Kafka consumer, retry topic, DLQ, CDC connector, mirror.
- New APM agent/trace baggage field, logging exporter hoặc metrics labels.
- New SaaS/vendor/subprocessor, cross-region traffic, cloud bucket.
- New AI model provider, RAG index, embedding pipeline hoặc tool integration.
- New CI runner, staging snapshot, preview environment.
- Source retention/deletion/hold change, backup/restore.
- Incident finding, alert suppression expiry hoặc sensor outage.

### 37.4. Access review của chính SOC

SOC có thể cần biết data class/owner/incident state, nhưng không tự có business permission xem raw customer payload. Restricted forensic content access cần case approval, time-bound access, audit và retention. Mọi SIEM/alert destinations đều có copy inventory.

### 37.5. Một chương trình monitoring tốt phải thay đổi theo kiến trúc

Không duy trì mãi một checklist tĩnh. Inventory và tests phải cập nhật khi app thêm consumer/region/schema hoặc đổi processing purpose; metrics trend phải được diễn giải theo coverage tăng/giảm và rule versions, không chỉ nhìn một đồ thị dài hạn như thể detector không đổi.

## 38. Năm mươi sai lầm thường gặp

1. **Chỉ nhìn CPU/5xx/latency rồi kết luận không lộ dữ liệu.**
2. **Đếm DLP matches và gọi tất cả là data breach.**
3. **Không có data map, nhưng báo coverage 100%.**
4. **Monitor email literal, bỏ quasi-identifiers và linkable IDs.**
5. **Không tách purpose/recipient khi nhận diện PII.**
6. **Lấy expected schema từ DTO đang chạy, bỏ qua field drift.**
7. **Kiểm response body nhưng không kiểm headers, logs, errors.**
8. **Bật full body logging để phục vụ detector.**
9. **Gửi raw matched secret trong email/Slack/PagerDuty alert.**
10. **Dùng email/customerId làm Prometheus label.**
11. **Để dynamic URLs hoặc SQL text thành label cardinality vô hạn.**
12. **Cho rằng hashed ID hoặc embedding luôn anonymous.**
13. **Không giới hạn quyền truy cập của observability backend.**
14. **Không inventory copies trong SIEM backup, alert vendor và tickets.**
15. **Dùng regex không có negative fixtures hoặc false-positive review.**
16. **Không test Unicode, encoded/nested/binary data theo scope.**
17. **Đặt suppression “tạm thời” không expiry/owner.**
18. **Tăng severity theo bytes mà không xét classification/purpose.**
19. **Cho rằng nhiều policy blocks là many confirmed disclosures.**
20. **Cho rằng không có alert nghĩa không có rò rỉ.**
21. **Không monitor sensor heartbeat, event drops và rule evaluation.**
22. **Synthetic canary vắng mặt dù collector nhận 0 traffic, vẫn PASS.**
23. **Dùng secret production thật làm canary.**
24. **Gửi canary ra endpoint Internet không được phép để “test egress”.**
25. **Không tách potential privilege exposure với actual data transfer.**
26. **Không kiểm inherited DB grants, view owner và BYPASSRLS.**
27. **Chỉ kiểm API tenant isolation, bỏ BI SQL/query paths.**
28. **Không xem read replica lag khi kiểm dữ liệu đã sửa/xóa.**
29. **Cho rằng SELECT read-only không thể gây lộ.**
30. **Không kiểm Kafka key/headers và DLQ original payload.**
31. **Cho rằng consumer offset commit hoặc ACK nghĩa erased.**
32. **Không review schema field mới trong CDC before/after images.**
33. **Dùng raw queue message làm alert sample.**
34. **Dùng log query chứa raw SQL literals làm metric.**
35. **Bỏ qua object versions, filenames, hidden sheets và PDF text layer.**
36. **Thấy bucket private nhưng không xét external recipient purpose.**
37. **Coi HTTP 200 của vendor là verified data deletion.**
38. **Không monitor data transfer qua SaaS connector/cross-region mirror.**
39. **Không xét APM provider/subprocessor như recipient.**
40. **Chỉ kiểm final RAG answer, bỏ retriever context và prompt egress.**
41. **Không đánh giá tool-level authorization khi prompt injection.**
42. **Nhầm ML train/test leakage với PII exposure.**
43. **Dùng data production thật trong CI canary hoặc debug reports.**
44. **Xóa current source record rồi khẳng định mọi backup đã xóa.**
45. **Không kiểm old data reappearance khi restore/replay.**
46. **Dùng 404 do RLS deny làm bằng chứng physical erase.**
47. **Không phân biệt hold/retention-only với phép tiếp tục xử lý.**
48. **Tự động đóng incident khi alert resolves dù copies UNKNOWN.**
49. **Lấy pass percentage che một SECRET leak severity cao.**
50. **Không gán owner/remediation cho blind spots và unknown copies.**

### 38.1. Một lỗi nhỏ có thể tạo nhiều bản copy

Ví dụ developer thêm secondaryEmail vào event, và error handler chuyển nguyên record tới DLQ rồi APM log. Một thay đổi field có thể tạo **broker, replica, retry, DLQ, log, vendor và backup copies**. Sửa serializer chặn dòng mới, nhưng monitoring/lifecycle workstream phải đánh giá những bản đã phát.

### 38.2. Không đánh đồng “ít dữ liệu hơn” với “tự động hợp lệ”

Một report ba cột vẫn sai nếu thuộc tenant khác hoặc được gửi cho recipient chưa được duyệt. Một notification cần email để gửi hợp lệ không vì vậy được giữ full profile trong common logs. Monitoring phải theo **người, field, record, purpose, time, location và recipient**.

## 39. Bài tập thực hành: thiết kế hệ giám sát phơi lộ dữ liệu

**Bối cảnh:** Một nền tảng đặt lịch đa tenant dùng Spring Boot, PostgreSQL/read replica, Redis, Kafka/RabbitMQ/SQS, object storage, BI, AI/RAG và notification provider. Hệ thống đang có metrics kỹ thuật, nhưng chưa có dashboard nào phát hiện PII exposure; một số team muốn bật log full request body để kiểm tra.

### Bài tập 1 — Data-flow monitoring map

Vẽ Mermaid từ source → API/DB → broker/DLQ → cache/export/BI → vendor/AI → logs/backup; gán owner, data class, purpose, recipient, region và sensor point.

### Bài tập 2 — Phân biệt finding types

Cho bốn tình huống: role có SELECT rộng; API serializer bị gate BLOCK; vendor mock đã nhận forbidden field; không có log vì collector offline. Phân loại **potential, blocked, observed transfer, unknown** và giải thích không được gộp.

### Bài tập 3 — Approved purpose matrix

Định nghĩa BOOKING_SUMMARY_VIEW, MONTHLY_BI và REMINDER_DELIVERY với allowed field/record scopes và recipient contract. Chỉ ra email hợp lệ ở đâu và không hợp lệ ở đâu.

### Bài tập 4 — Safe audit event

Viết JSON event có source/sink/dataClass/policy/decision/reason/time mà không chứa raw contact, token hoặc arbitrary tenant ID.

### Bài tập 5 — Metric cardinality

So sánh các label sets:
- service, routeTemplate, decision, reasonCode.
- service, email, customerRef, fullURL.
Giải thích vì sao bộ thứ hai gây lộ dữ liệu/high cardinality và thay bằng restricted eventRef ở case store.

### Bài tập 6 — Schema field drift

Thêm synthetic secondaryEmail vào CustomerDTO, giữ approved output contract cũ. Tạo alert từ serializer guard, kiểm BLOCK trước transfer và chỉ lưu fieldPathCode trong finding.

### Bài tập 7 — Database privilege drift

Giả lập GRANT SELECT trên raw customers cho reporting role trong isolated test DB. Tạo detection event, phân biệt effective privilege với query evidence và thêm unit/integration tests RLS/owner.

### Bài tập 8 — Replica freshness

Trong test fixture, commit source delete v22 rồi delay replay trên standby. Thiết kế metric/gate cho current authorization/version, không dùng lag timestamp cũ như chắc chắn event applied.

### Bài tập 9 — Message envelope

Cho fake email ở Kafka key, safe payload, rồi fake token ở header. Test envelope classifier và alert; không ghi raw key/headers vào Prometheus.

### Bài tập 10 — DLQ incident

Một consumer lỗi ghi full original message và exception vào DLQ. Viết runbook hạn quyền, schema/retention review, synthetic redrive test, copy inventory và status PARTIAL khi broker backup chưa kiểm.

### Bài tập 11 — Observability self-privacy

Bật mock APM collector trong isolated env; tạo fake secret marker trong error path. Chứng minh metric/alert chỉ chứa safe code, không raw marker, rồi kiểm rule health khi collector tắt.

### Bài tập 12 — DLP regex vs contract

Tạo 10 synthetic positive và 10 negative patterns; đánh giá precision/recall trong scope. Giải thích vì sao regex email không thay purpose/field/recipient contract và không bắt mọi quasi-identifier.

### Bài tập 13 — Synthetic canary manifest

Tạo unique marker ở private synthetic note, allowed sink=test DB, forbidden=mock BI/HTTP log. Thiết kế positive traffic control và safe collector không lưu raw content.

### Bài tập 14 — PromQL

Viết query tăng số policy BLOCK trong 5 phút, unknown destination count, data detector findings và dropped safe events. Thử trường hợp series mất hoàn toàn và bổ sung heartbeat/absent rule.

### Bài tập 15 — Alert routing

Thiết kế severity matrix cho blocked contact field, confirmed fake cross-tenant output, secret-like log match, permission drift và telemetry outage. Gán owner, runbook và thông điệp không chứa raw data.

### Bài tập 16 — SIEM correlation

Trong test, có DB GRANT, bulk query fingerprint, object export và denied egress. Tạo rule ghép metadata bằng workload/resource/time và mô tả **điều chưa chứng minh** về actual unauthorized disclosure.

### Bài tập 17 — Cloud object exposure

Mô phỏng bucket policy public, object versions, signed URL sau revoke và export recipient unknown trong isolated test bucket. Thiết kế alerts và per-copy evidence mà không tải production file.

### Bài tập 18 — Analytics purpose

BI chỉ được nhận day/status/count. Tạo schema drift detector cho raw customerRef ở Parquet staging và final CSV. Giải thích vì sao scan final report chưa đủ.

### Bài tập 19 — RAG/AI

Tạo tài liệu synthetic tenant A/B với canaries. Monitor retriever ACL, prompt to fake provider, tool calls và final output. Test prompt injection không làm tool bỏ authorization.

### Bài tập 20 — Deletion propagation

Xóa synthetic contact ở source, theo dõi DB/replica, cache, Kafka retry/DLQ, RAG index và vendor mock. Trình bày states VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN theo từng sink.

### Bài tập 21 — Restore exercise

Restore snapshot chứa old record version 19, current deletion ledger version 22. Tạo pre-reopen gate, test stale replay block và ghi limitations về backup physical storage.

### Bài tập 22 — CI/test environment

Tạo mock preview environment có synthetic fixtures, logs, screenshots, object artifacts. Monitor source provenance, access, public exposure, teardown và lifecycle; không dùng prod PII.

### Bài tập 23 — Detector false positives

Một large approved BI export bị volume rule cảnh báo. Tuning dựa trên approved business purpose/recipient window; ghi exception với expiry, owner và tránh suppress mọi reports.

### Bài tập 24 — Sensor outage

Ngắt policy event emitter hoặc đổi metric name trong sandbox. Kiểm rule evaluation, heartbeat/absent, BLOCKED test status, downstream on-call route và degraded-mode risk.

### Bài tập 25 — Acceptance report

Viết báo cáo gồm data flows đã inventory, percent coverage **có denominator rõ**, detector sensitivity/precision trong synthetic test, 100-case test coverage, high findings, false-positive tunings, sensor gaps, historical copies, vendor unknowns và owners. Không tuyên bố “zero data exposure” toàn hệ.

### 39.1. Rubric gợi ý

| Tiêu chí | Cần có |
|---|---|
| Scope | Sources/sinks/regions/owners đầy đủ theo known inventory |
| Purpose | Contract do data owner phê duyệt độc lập |
| Classification | Direct, quasi, inferred, secret, linkable refs |
| Instrumentation | PII-safe metrics, normalized labels, metadata events |
| Prevention/detection | Gate trước transfer + downstream monitoring |
| Test | Positive/negative synthetic canary, sensor-off cases |
| Correlation | Distinguish blocked, potential, observed, confirmed |
| Operations | Severity, routing, suppression expiry, runbooks |
| Lifecycle | Retention, backups, revoke, correction, restore |
| Vendor | Recipient contracts, regions, UNKNOWN evidence |
| Security | No raw matches in alerts, least-privileged case review |
| Honesty | PASS_FOR_SCOPE, PARTIAL, UNKNOWN claims |

### 39.2. Tiêu chí không được vượt

Không truy cập production customer records ngoài quyền, không exfiltrate canary tới website công cộng, không dùng real credentials để thử scanner, không purge dữ liệu đang chịu hold và không đưa raw incident payload vào tickets. **Bài kiểm thử bảo vệ dữ liệu không được biến thành một nguồn dữ liệu bị lộ mới.**

## 40. Checklist nghiệm thu Sensitive data exposure monitoring

Checklist chia theo **authority, sensor, telemetry, alert, lifecycle, kiểm thử và evidence**. Một ô checked chỉ thể hiện đã kiểm trong scope/version có owner; không tự biến cả hệ thống thành compliant.

### 40.1. Inventory, classification và purpose

- [ ] Mọi high-risk data assets/sinks đã biết đều có source, recipient, owner và purpose.
- [ ] Phân biệt dữ liệu raw, pseudonym, quasi-identifier, inferred labels và secrets.
- [ ] Source classification được kế thừa khi copy/replicate, không tự giảm vì readonly/encrypted.
- [ ] Có trường hợp field-level và row/tenant-level authorization riêng.
- [ ] Data contracts theo purpose được data owner review độc lập với serializer.
- [ ] Monitoring coverage theo data-flow edges, không chỉ số metric series.
- [ ] Sources/sinks UNKNOWN có owner, discovery và remediation.
- [ ] New SaaS/vendor/region/subprocessor kích hoạt transfer review.
- [ ] Backup/snapshot, staging, preview, BI, AI/RAG và mobile/download copies được xét.
- [ ] Unknown purpose/recipient có deny/review behavior rõ.
- [ ] Data map và classification registry có version, review cadence.
- [ ] Rủi ro small-group/linkability của aggregate được đánh giá khi cần.

### 40.2. API, DB và message enforcement signals

- [ ] API serializer kiểm approved fields/nested paths trước egress.
- [ ] Request authorization dựa principal/verified tenant/record, không untrusted input.
- [ ] GraphQL/gRPC/WebSocket/file downloads có policy/sensor tương ứng khi sử dụng.
- [ ] Exception/error outputs không echo raw PII/secret.
- [ ] Database effective GRANT/RLS/owner/BYPASSRLS drift được theo dõi.
- [ ] Read replica freshness sau revoke/correction/delete có version gate phù hợp.
- [ ] DB monitoring không mặc định ghi full SQL parameter literals/result rows.
- [ ] Reporting/export dùng source-side projection thay raw SELECT * khi không cần.
- [ ] Kafka/RabbitMQ/SQS producer/consumer ACL changes được theo dõi.
- [ ] Message key, headers/attributes và value đều có field/classification contract.
- [ ] Retry/DLQ original message được coi sensitive nếu còn payload.
- [ ] New consumer/mirror/CDC bootstrap được review purpose/location.
- [ ] Offset/ACK/DeleteMessage không bị diễn giải thành all copies erased.
- [ ] Redrive/replay kiểm current source policy/version và recipient.

### 40.3. Logs/APM/metrics và self-privacy

- [ ] Không dùng raw email, customer ID, token hay untrusted URL làm metric label.
- [ ] Metric labels có allowlist/enums và route templates cardinality thấp.
- [ ] Structured decision events chỉ chứa code, policy, data class, safe refs.
- [ ] Log/traces/APM không capture full body/headers sensitive mặc định.
- [ ] Error/exception reporting đã kiểm raw input, SQL literals và stack metadata.
- [ ] Synthetic PII/secret marker không được gửi trong common alert annotations.
- [ ] SIEM/case storage có ACL, retention, encryption và limited viewer role.
- [ ] Alert recipients (email/chat/paging/tickets) nằm trong data recipient map.
- [ ] Restricted evidence không được copy tự động qua every on-call destination.
- [ ] Scanner không mặc định lưu full matched substring hoặc raw file.
- [ ] APM/exporter subprocessor hoặc region change trigger review.
- [ ] Telemetry pipeline có dropped/rejected/accepted/heartbeat signals.
- [ ] Sensor outage/no series không tự được tính zero findings.
- [ ] Rule evaluation, metric naming và exporter version được integration test.

### 40.4. Detection, correlation và alert response

- [ ] Có detectors cho schema/field, identity/permission, egress, lifecycle và coverage gaps.
- [ ] Metadata-first detection ưu tiên trước raw content scanning.
- [ ] Regex/entropy có known-positive/negative fixtures và FP/FN review.
- [ ] Synthetic canaries không chứa real identifiers/secrets.
- [ ] Canary tests có positive traffic control; no traffic = BLOCKED.
- [ ] DLP scanning chỉ thực hiện trong permitted trust boundary và với retention phù hợp.
- [ ] Alert severity xét data class, recipient, evidence, scope và persistence.
- [ ] Phân biệt blocked attempt, potential exposure, observed transfer và confirmed disclosure.
- [ ] Correlation uses safe workload/source/time refs thay raw customer identifiers.
- [ ] Alert dedup/grouping không làm mất triage cho high-risk findings.
- [ ] Suppression/exception có owner, justification, scope và expiry.
- [ ] Alert routing tới đúng application, security, platform và data owner.
- [ ] Runbooks bao gồm containment, investigation, historical copies và closure.
- [ ] Unknown copies/sensor gaps được escalated với owner/deadline.
- [ ] Không tự xác nhận breach hoặc xóa tuyệt đối từ một regex match/metric.

### 40.5. Export, cloud, AI và vòng đời

- [ ] Object/bucket public ACL, cross-account grants, regions và versions có drift detection.
- [ ] Export contract kiểm approved fields và staging/derived copy.
- [ ] Signed URL/recipient permissions được rechecked khi cần.
- [ ] File formats gồm CSV/XLSX/PDF/ZIP/Parquet/metadata được xét theo risk.
- [ ] SaaS/vendor outbound purpose/data class/recipient được duyệt.
- [ ] Egress monitor không tự mang raw payload vào common collector.
- [ ] RAG retriever source ACL kiểm trước prompt/model invocation.
- [ ] AI tool calls kiểm authorization tại tool boundary.
- [ ] Embeddings, prompts, model logs và RAG caches có copy/retention owner.
- [ ] Correction/deletion/revoke propagation có version-aware signals.
- [ ] Retention-only/legal hold tách preserve khỏi continue-processing.
- [ ] Read replica, cache, BI/AI và DLQ stale state được theo dõi.
- [ ] Restore pre-reopen gate ngăn old deleted data reappearance.
- [ ] Vendor ACK được tách khỏi verified deletion evidence.
- [ ] Per-sink status VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN được lưu.
- [ ] Monitoring không tuyên bố backups/browser/client copies đã xóa nếu chưa có evidence.

### 40.6. QA, metrics và governance

- [ ] Synthetic multi-tenant test data và fake marker là default.
- [ ] Có tests cho authorized/unauthorized actor, current vs revoked permission.
- [ ] Actual serialized API/queue/log outputs được kiểm ở các boundaries cần thiết.
- [ ] Test rule PromQL với data thật của **synthetic instrumentation**, không tự suy naming.
- [ ] Test sensor-off/missing series và event drop để chứng minh blind-spot alert.
- [ ] Test known positive/negative detector, false-positive tuning và synthetic canary.
- [ ] Test source schema field addition và data classification changes.
- [ ] Test producer role/DB grant/new cloud region/vendor drift.
- [ ] Test retry/DLQ, source deletion, restore, RAG context và external mock egress.
- [ ] Không thử destructive purge hay truy raw PII production ngoài quyền.
- [ ] CI/log/artifact runner có provenance, ACL, retention và teardown.
- [ ] Coverage denominator theo data-flow edges có nguồn/owner rõ.
- [ ] SLI/SLO gồm telemetry health, false positives, response và unknown copies.
- [ ] Báo findings theo severity/risk, không chỉ tổng pass percentage.
- [ ] PASS_FOR_TESTED_SCOPE có environment, identities, version, time và method.
- [ ] PARTIAL/UNKNOWN được ghi rõ, không tự tô xanh.
- [ ] Root-cause fix và historical copy cleanup được theo dõi riêng.
- [ ] Monitoring policy/alert rules có review khi data flow và purpose đổi.
- [ ] QA chuyên môn, security/privacy/legal và contract review được thực hiện tại vòng thích hợp.

**Ghi nhớ:** *Sensitive data exposure monitoring* không phải chỉ “tìm email bằng regex” hoặc “đếm số alert”. Một chương trình đủ tin cậy phải biết **dữ liệu nào, quyền gì, mục đích nào, người nhận nào, ở đâu, vào lúc nào và bản sao còn tồn tại ra sao**. Cần kết hợp **classification và purpose contract, source-side minimization, policy enforcement, metadata-first detectors, low-cardinality telemetry, correlation, synthetic canaries, sensor-health checks, alert triage và incident remediation**. Monitoring không được tự làm lộ dữ liệu qua **metric labels, traces, logs, alert bodies, tickets hoặc test artifacts**. Một hành động bị BLOCK, một quyền SELECT quá rộng, một transfer đã quan sát và một disclosure đã xác minh là **những trạng thái khác nhau**. Khi chưa đủ evidence về broker, backup, AI/provider hoặc thiết bị tải file, hãy báo **PARTIAL/UNKNOWN** cùng owner và phạm vi kiểm chứng, thay vì tuyên bố an toàn hoặc đã xóa tuyệt đối.
