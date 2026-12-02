# Đã bảo vệ log và export: Checklist production về phân loại, tối thiểu hóa và kiểm soát bản sao

Một API đặt lịch đang được đưa lên production. Ứng dụng Spring Boot đã có authentication, HTTPS và database encryption. Tuy nhiên, debug logger vẫn ghi toàn bộ BookingRequest, exception handler in SQL parameters chứa email, trace exporter chuyển HTTP headers sang SaaS APM, một batch CSV export có thể lấy dữ liệu của tất cả tenant, URL tải tệp có hiệu lực quá lâu, và tệp xuất đã hết hạn vẫn còn trong object versions và backups. Dashboard hiển thị “không có vi phạm” vì không giám sát luồng export theo quyền thực.

Câu hỏi **“Đã bảo vệ log và export?”** không thể trả lời bằng một nút bật HTTPS hoặc cấu hình log level=INFO. Cần chứng minh rằng **dữ liệu không cần thiết không đi vào log/trace/export**, dữ liệu còn được xử lý theo đúng classification, purpose, recipient, tenant và retention, quyền truy xuất/ghi/tải bị ràng scope, các bản sao được inventory và kết quả kiểm tra có bằng chứng không vượt phạm vi.

Đây là bài học thuộc chương **Checklist production**, module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ logs, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. **Đề bài trực tiếp là “Đã bảo vệ log và export”**: một cổng nghiệm thu production có thể đánh giá, chạy thử, đo và quyết định GO/NO-GO theo các hành vi thực tế.

> **Phạm vi và giới hạn:** Các tên tài sản, yêu cầu và thời hạn ví dụ, mã nguồn, role, rule và ngưỡng trong bài là minh họa cho hệ thống synthetic. Nghĩa vụ pháp lý, thời gian giữ nhật ký, yêu cầu bảo toàn, export quyền cá nhân và chính sách chuyển dữ liệu phải được chủ thể có thẩm quyền xác nhận. Không dùng production PII/secrets để tạo fixture, không xóa backup/record đang hold và không cấp quyền rộng ngoài phê duyệt chỉ để vượt qua checklist.

### Kết quả học tập

Sau bài này, người học có thể:

- Nhận diện **log, trace, metric, audit, exception, export file, download, CSV/XLSX/PDF, browser cache, CI artifact, object version, backup, vendor copy** là các tài sản/bản sao cần kiểm soát.
- Định nghĩa production readiness đối với **dữ liệu nào được log/export, cho ai, vì sao, trong bao lâu, ở đâu, bằng cách nào, bằng chứng kiểm soát nào**.
- Thiết kế **allowlist structured logging**, masking/redaction thật, sanitization, log access separation, integrity, retention và incident handling; phân biệt observability log với audit evidence.
- Xây **export data contract** theo purpose, recipient, field/row/tenant, granularity, lifecycle, permissions, secure delivery và revoke.
- Thực hành **Spring Boot/Java, PostgreSQL/RLS, YAML policy, JSON audit evidence, Mermaid, PromQL, pseudocode**, cùng các kiểm tra CSV formula injection, spreadsheet injection và object-version lifecycle.
- Đánh giá **TLS, KMS, presigned URLs, rate/volume controls, short-lived credentials, object IAM, multi-tenant isolation, DLP/egress, APM/SIEM/SaaS contracts** đúng theo giới hạn của từng công cụ.
- Viết **100 ca kiểm thử**, incident runbooks, case study đa tenant, 25 bài tập và checklist GO/NO-GO nhằm ngăn lỗi trước cutover.
- Trả lời trung thực **PASS_FOR_SCOPE, BLOCKED, REVIEW_REQUIRED, PARTIAL, UNKNOWN**, không suy “đã an toàn” từ 1 log level, 1 SQL query hoặc 1 HTTP 200.

## 1. Hiểu đúng câu hỏi production: đã bảo vệ cái gì, với phạm vi nào?

Một checklist production tốt không chỉ hỏi “log có được bật?” hoặc “export có authentication?”. Nó phải hỏi:

- Dữ liệu nhạy cảm có bị đưa vào application logs, gateway logs, traces, metrics, audit, SIEM, alert, crash dump, ticket không?
- Export có thực sự cần raw records, hay có thể trả aggregate/minimized output?
- Chỉ những actor được duyệt mới thấy dữ liệu và được tạo/tải export, đúng tenant và purpose?
- Tệp sau tạo có ACL, encryption, expiry, chống chia sẻ link quá rộng, quản download/cache không?
- Retention và deletion có áp trên source, staging, object versions, queue, vendor, backups, browser copies?
- Legal hold và data subject requests có được phối hợp thay vì blanket delete hoặc blanket keep?
- Có evidence thực tế và các case **DENY/FAIL** đã được thử trong môi trường isolated?
- Nếu sensor hoặc vendor không quan sát được, báo UNKNOWN/PARTIAL có owner chưa?

### 1.1. Phân biệt các mức đạt

| Trạng thái | Ý nghĩa |
|---|---|
| NOT_ASSESSED | Chưa có phép thử hoặc bằng chứng |
| REVIEW_REQUIRED | Có dữ liệu, quyền, retention, authority chưa rõ |
| BLOCKED | Một điều kiện bắt buộc chưa đáp ứng hoặc lỗi critical |
| PASS_FOR_TESTED_SCOPE | Đạt phép thử trong phạm vi và thời điểm nêu |
| PARTIAL | Một phần đã xác minh, một số sink/identity chưa |
| UNKNOWN | Thiếu visibility hoặc không có phương pháp xác minh đủ |
| APPROVED_EXCEPTION | Ngoại lệ có thẩm quyền, scope, expiry và kiểm soát bù |

Không gom PARTIAL thành PASS chỉ để kịp release. **Production readiness** cần chính sách rủi ro và approval gate rõ, không một tỷ lệ pass chung thay cho critical cases.

### 1.2. Cách đặt scope

Áp dụng cho **API ứng dụng, background jobs, audit/security logs, APM/metrics, gateway/proxy/WAF, database/broker, exports manual/automated, CI/test artifacts, file delivery, customer-facing downloads và SaaS vendors**. Nếu không có source trong inventory, ghi rõ excluded/unknown; không tự suy không tồn tại.

## 2. Dữ liệu và bản sao trong log/export

Một booking có thể bắt đầu từ request HTTPS và xuất hiện trong nhiều nơi:

~~~mermaid
flowchart TD
    A["Client request / customer record"] --> B["Spring Boot API / jobs"]
    B --> C["Structured app logs"]
    B --> D["Audit and security events"]
    B --> E["Traces / metrics / alerts"]
    B --> F["Export query and projection"]
    F --> G["Job staging / temp files"]
    G --> H["Object storage versions"]
    H --> I["Download URL / browser / client"]
    F --> J["Webhook / SaaS / vendor"]
    C --> K["Agent / SIEM / logging vendor"]
    D --> K
    E --> L["APM and dashboard"]
    H --> M["Backup / replication / archive"]
    J --> N["Vendor logs / copies / backup"]
    O["Classification / purpose / tenant / retention"] --> B
    O --> F
    P["RBAC/ABAC, IAM, egress, audit"] --> C
    P --> H
~~~

### 2.1. Không xem log là “phần bên ngoài vòng đời dữ liệu”

Log có thể chứa IP, timestamp, user/tenant ref, API path, SQL query, error message, document content và authentication material. Ngay cả khi nó không chứa email, một tổ hợp stable IDs và timestamps có thể linkable. Vì vậy log phải có classification, purpose, access policy, retention và disposal riêng.

### 2.2. Export là một data product mới

Export CSV/PDF/XLSX/ZIP hoặc streaming API không phải “bản sao vô hại”. Nó có recipient, purpose, columns, rows, classification và lifetime. Việc user được xem một record trong UI không tự cho phép tải toàn bộ bảng cho một tenant hoặc tất cả tenants.

### 2.3. Copy inventory phải tách active và historical

| Copy | Ví dụ | Vấn đề thường bỏ sót |
|---|---|---|
| Log app | JSON event INFO | Raw args, nested exceptions |
| Audit | Actor, action, outcome | Stable identifiers và retention |
| Trace | Span attributes, baggage | Propagate PII qua vendor |
| Metric | Prometheus labels | High cardinality, user IDs |
| Job staging | CSV temp trên disk | Crash/cancel cleanup |
| Output object | Report v1/v2 | Versioning, signed URLs |
| Email attachment | Scheduled report | External forwarding |
| Browser cache | File downloaded | Client-controlled copies |
| Broker retry/DLQ | Export job event | Raw payload trong failure envelope |
| Backup | Immutable snapshot | Restore reappearance |
| Vendor | BI/APM/email/cloud storage | Contract/retention/attestation |
| CI/test | JUnit XML, screenshot | Test artifacts chứa raw fixtures |

## 3. Nguy cơ chính: confidentiality, integrity, availability và purpose

### 3.1. Exposure qua debug

Một lỗi validation có thể khiến exception in full request body, JWT, query parameters, SQL bound values hoặc stack trace; log aggregator lưu bytes ở nhiều vùng khác nhau. **Log level=ERROR** không ngăn error messages chứa raw PII.

### 3.2. Oversharing qua export

Một endpoint tải report chỉ cần count nhưng dùng SELECT * hoặc serialize Entity. Recipient có thể nhận contact, notes, billing fields và nội dung bị hold/restricted. HTTPS chỉ bảo vệ truyền trên đường, không xác minh necessity.

### 3.3. Correlation tạo linkage

Correlation IDs, sourceRecordRef và exact time/route dù không phải direct identifiers vẫn có thể liên kết với con người. Chỉ dùng safe opaque refs, least privilege và hạn retention theo policy; không gắn user ID thành metric label.

### 3.4. Integrity của audit

Nếu technical operator có thể sửa/xóa logs để che truy cập export trái quyền, audit không đáng tin. Tách quyền write/reader/admin, bảo vệ append/integrity theo threat model, quản clock/event order và evidence chain.

### 3.5. Availability và resource exhaustion

Một bulk export không giới hạn size/time/concurrency có thể gây query lock, exhausted memory, temp disk, storage bill hoặc degraded production. **Limits/quota/timeouts** là kiểm soát vận hành song hành với security; không biến hệ thống sẵn sàng bằng cách bỏ access checks để tăng tốc.

### 3.6. Purpose creep và secondary recipients

Một export ban đầu được tạo để support dispute có thể được dùng marketing, AI training hoặc chuyển vendor chưa duyệt. Classification, purpose và recipient contract phải đi cùng artifact, không chỉ cùng source table.

## 4. Production gate: điều kiện GO, NO-GO và ngoại lệ

### 4.1. Điều kiện tối thiểu

1. **Danh mục log/export sinks** đã xác định scope, owners, data classes.
2. **Data minimization**: không raw PII/secrets cần loại, kể cả failure paths.
3. **Business authorization**: tenant, purpose, recipient, operation, time được enforce thực.
4. **Export format/output**: allowed fields/rows, CSV injection, redaction, download IAM.
5. **Retention/copy lifecycle**: logs, temp, file versions, vendor, backups, restore guards.
6. **Observability/audit**: safe metadata, alerting, source health và evidence.
7. **Tests**: positive/negative with synthetic fixtures, critical cases đã qua.
8. **Ownership/risk review**: known exceptions, unresolved unknowns được quyết theo authority.

### 4.2. Khi nào chặn release?

Một test chứng minh log ghi **production credentials**, support role tải **cross-tenant raw records**, export cho phép **unauthorized recipient**, hoặc download bucket public không được duyệt là critical issue cần block/contain theo policy. Không bù bằng việc 99% checklist khác PASS.

### 4.3. Khi nào được exception?

Một exception phải có **exact reason, data class, actors, tenant/cohort, destination, operation, temporary lifetime, approver, controls bù, expiry, monitoring và retest plan**. Không dùng “đã chấp nhận rủi ro” vô thời hạn để bảo vệ raw log.

### 4.4. Checklist không phải declaration of compliance

Dòng “đã bảo vệ” cần bằng chứng có source/time/method/scope và independent review thích hợp. Các yêu cầu pháp lý theo lĩnh vực/quốc gia cần Legal/Privacy xác nhận, không biến ví dụ kỹ thuật thành kết luận pháp lý.

## 5. Classification inventory cho trường log và export

### 5.1. Phân loại theo field và content

| Field/loại | Data class minh họa | Xử lý production |
|---|---|---|
| Event code | Non-sensitive operational code | Cho phép trong structured log |
| Safe correlation ref | Linkable/internal | Hạn quyền/retention, không metric label high cardinality |
| Customer email/phone | Personal contact | Không log full; export theo purpose |
| Payment/health-like detail | Highly sensitive per policy | Không log/export nếu không bắt buộc |
| Auth token/session cookie | Secret credential | Không log, không gửi reports |
| API key/private key | Secret | Không log/expose; rotate khi lộ |
| Free-text notes | Unknown potentially sensitive | Không auto-log, review before export |
| IP/user-agent/precise location | Linkable metadata | Minimize và retention/access review |
| Query parameter | Mixed/untrusted | Không log raw; allowlist safe codes |
| Booking status code | Business metadata | Có thể log nếu approved |
| Aggregate count | Derived | Kiểm small-group inference |
| CSV formula cell | Untrusted string | Spreadsheet-specific sanitization |

### 5.2. Unknown và schema drift

Nếu endpoint mới thêm customer_private_notes, không để serializer/logging template tự ghi trường này. Unknown field/path phải được xét classification và purpose trước khi đưa vào outward DTO, event hoặc log. “Không phát hiện PII” có thể là detector blind spot, không phải proof PUBLIC.

### 5.3. Free text là nguồn rủi ro cao

Customer support notes, stack traces, user comments, exception message và LLM prompts chứa nội dung không thể dự đoán. Chỉ nên log safe reason code, không raw free text; export phải có reviewed redaction/authorization khi cần.

### 5.4. Label không tự enforce

Một JSON field gắn SECRET trong catalog không ngăn logger ghi nó nếu không có suppression. Kết nối classification metadata với schema tests, serializer allowlists, DLP và egress controls, rồi kiểm runtime.

## 6. Structured logging: tạo event tối thiểu tại nguồn

### 6.1. Một event log hữu ích nhưng ít dữ liệu

~~~json
{
  "eventType": "booking_validation",
  "eventVersion": 2,
  "severity": "WARN",
  "occurredAt": "2026-11-30T09:00:00Z",
  "componentCode": "BOOKING_API",
  "actionCode": "CREATE",
  "outcome": "DENIED",
  "reasonCode": "INVALID_STATUS_TRANSITION",
  "correlationRef": "synthetic-safe-trace-ref",
  "policyVersion": 3,
  "customerDataIncluded": false
}
~~~

CorrelationRef vẫn có thể linkable, nên cần restricted usage và retention; event version/name/reason là controlled enums, không raw user input.

### 6.2. Sai: log object

~~~java
// Anti-pattern: toString() có thể chứa email, notes, token.
log.info("request={}", request);
log.error("failed user={} payload={}", user, request, error);
~~~

### 6.3. Tốt hơn: log safe fields

~~~java
log.info(
    "booking create result action={} outcome={} reason={}",
    "CREATE",
    safeOutcomeCode,
    safeReasonCode
);
~~~

Nếu safeOutcomeCode/reasonCode được sinh từ user input hoặc exception raw string, chúng không thực sự safe. Dùng enums/allowlists và kiểm values.

### 6.4. Structured logging hỗ trợ nhưng không đủ

Một JSON logger có thể tự serialize Map chứa token; agent/logback encoder có thể add MDC keys; HTTP interceptor in headers. Phải test **actual formatted event tại sink**, không chỉ code gọi log.info.

### 6.5. Log schema có version

Log schema contract quy định exact keys/types/classification, approved consumers, retention và redaction. Khi thêm field, CI schema diff cảnh báo. Không auto thêm body/headers từ middleware.

## 7. Context/MDC, trace ID và correlation privacy

### 7.1. Context propagation

Một request có traceRef, business operation code và actor role category. Cần tránh MDC chứa full email, tenant external ID, JWT, cookie, device fingerprint hoặc unbounded request query.

### 7.2. Tenant reference vẫn cần phân loại

Mã tenant nội bộ có thể tiết lộ doanh nghiệp khách hàng. Log chi tiết có thể cần tenantRef trong restricted case; metrics high-cardinality labels không nên gồm tenantRef. Dùng approved tenant cohort/type khi cần aggregate.

### 7.3. Cleanup thread-local và Reactor context

Thread pool hoặc reactive pipelines có thể rò MDC từ request A sang request B nếu context không cleanup/propagate đúng. Test cross-request/tenant log contamination với synthetic fixtures; không gán log tenant theo trạng thái cũ.

### 7.4. Sampling không là data removal

Head/tail trace sampling giảm khối lượng nhưng bất kỳ sampled event nào vẫn có thể lộ raw PII. Trước sampling cần attribute allowlist/redaction at source; sampling phù hợp performance, không thay necessity.

### 7.5. Trace correlation phải qua quyền xem

Một trace viewer có thể liên kết request với booking/case. Phân quyền APM project/environment, audit lookup, user access và case-specific review; không public/share screenshot mang sensitive context.

## 8. Exception handling, SQL logs và error responses

### 8.1. Failure paths thường phơi raw

- Validation exception echo giá trị không hợp lệ.
- SQL/JDBC debug bật bound parameters.
- Hibernate SQL logging với literal values.
- Deserialization errors in raw request snippets.
- HTTP client wire logs in Authorization/Cookie.
- Retry/DLQ chứa original payload.
- Crash dumps/heap dumps có plaintext secrets.
- Support tickets tự đính full log excerpt.

### 8.2. Error response cho client

~~~json
{
  "errorCode": "BOOKING_VALIDATION_FAILED",
  "safeMessage": "Yêu cầu không hợp lệ.",
  "correlationRef": "synthetic-trace-017"
}
~~~

Không trả stack trace, SQL, customer data hoặc internal sensitive identifiers. CorrelationRef có thể hỗ trợ truy trong restricted audit store.

### 8.3. Stack trace không luôn phải xóa

Stack trace có thể cần để chẩn đoán, nhưng quản origin, sanitization, log access, retention và aggregation. Không lấy message của exception unchecked user input làm safe. Có thể giữ **exception class + controlled errorCode**, và full internal trace chỉ ở channel restricted theo approved debug policy nếu thật cần.

### 8.4. Không tắt audit để tránh log leak

Nếu logger chứa PII, sửa logging schema/redaction/sink permissions; không disable security audit bắt buộc mà không có authorized compensating control. Audit cần chứng minh ai export/đổi policy, không cần raw payload.

### 8.5. Production log level policy

DEBUG/TRACE bật qua break-glass/time-bound với review và safe content defaults. INFO/WARN/ERROR vẫn phải được kiểm. Không để deployment profile vô tình bật HTTP wire logging toàn hệ.

## 9. HTTP gateway, reverse proxy và WAF access logs

### 9.1. Request URL có thể chứa PII

Query string có email/phone/token hoặc signed URL credential. Gateway access log ghi full URI có thể leak trước khi Spring filter chạy. Thiết kế route dùng opaque IDs hoặc body nếu phù hợp, redact sensitive query keys tại gateway, không phụ thuộc app logger.

### 9.2. Header allowlist

Chỉ log header codes thật sự cần; **Authorization, Cookie, Set-Cookie, X-API-Key, session IDs, forwarded sensitive tokens** phải bị loại. User-Agent/IP có thể là personal/linkable metadata, cần purpose, truncation/coarsening và retention review.

### 9.3. WAF rule logs và request sampling

WAF/security tools có thể lưu matched request fragments. Review sampling payload, blocked request body fields, vendor region và audit access. WAF blocked event không có nghĩa safe to log full attacker payload.

### 9.4. CDN caches và export links

Một export download có thể bị CDN cache/shared proxy lưu. Thiết lập cache headers và authenticated content handling đúng; no-store ở origin không tự đảm bảo client copies đã xóa. Với object signed URLs, test CDN/proxy behavior cụ thể.

### 9.5. Error middleware thống nhất

Gateway 4xx/5xx responses và app errors đều cần safe error contract, không echo Authorization headers/PII trong response hoặc log. Negative test yêu cầu cả proxy và app sinks.

## 10. APM, metrics, SIEM và vendor observability

### 10.1. APM dễ nhận dữ liệu ngoài ý muốn

HTTP spans, DB spans, baggage, exception messages, log correlation và browser RUM có thể gửi raw URLs, SQL queries, attributes hoặc user identifiers đến third-party APM. **Instrumentation defaults phải được review** theo version và product behavior, không giả định “agent chỉ thu latency”.

### 10.2. Mỗi sink có policy riêng

| Sink | Mục đích | Kiểm soát bắt buộc |
|---|---|---|
| App structured logs | Diagnostic status | Safe keys/values, access, retention |
| Security audit | Actor/action accountability | Append/integrity, least privilege |
| HTTP gateway | Traffic and threat monitoring | Path/query/header redaction |
| APM spans | Performance tracing | Attribute/baggage allowlist |
| Prometheus | Aggregate metrics | Low cardinality, no PII labels |
| SIEM | Correlation/security alerts | Restricted ingestion/access/retention |
| Support ticket | Incident coordination | No raw attachments by default |
| Cloud provider logs | Service audit/control plane | Permissions, region, lifecycle |
| Vendor telemetry | External processor | Contract, recipient, backups, evidence |
| CI artifacts | Build/test diagnostics | Synthetic fixtures, short lifecycle |

### 10.3. Metrics không được mang customer IDs

Prometheus series labels tồn lâu, replicate/remote_write và khó xoá từng customer. Không dùng email, accountRef, IP, exportObjectKey hoặc traceRef làm label. Chọn **component_code, outcome, reason_code, data_class_tier, sink_type** từ controlled enums.

### 10.4. SIEM khác nơi chứa full raw application payload

Một security audit có thể cần eventRef, actorRole, privileged action, target category, result, timestamp và evidenceRef; không tự đính request body/ticket attachment. Cấu hình forwarders và log subscription cũng là recipient/egress flow.

### 10.5. Test end-to-end tại vendor boundary

Synthetic fake marker không được xuất trong outbound APM payload/log shipper batch. Không chỉ grep local file rồi kết luận vendor không có data; kiểm exporter configuration, accepted fields và mock receiver/integration theo quyền.

## 11. Security audit: ghi đủ để giải trình nhưng không nhân raw data

Audit records cần phục vụ điều tra, accountability và kiểm quyền. Chúng không cần chứa toàn bộ bản ghi người dùng hay file export để chứng minh đã thao tác.

### 11.1. Audit event chuẩn cho export

~~~json
{
  "eventType": "data_export_decision",
  "eventVersion": 2,
  "occurredAt": "2026-11-30T10:00:00Z",
  "actorRoleCode": "TENANT_REPORTER",
  "principalRef": "synthetic-safe-actor-ref",
  "tenantScopeCode": "TEST_TENANT_A",
  "purposeCode": "BOOKING_MONTHLY_REPORT",
  "policyRef": "DATA_EXPORT_POLICY_V3",
  "requestedOutputCode": "BOOKING_AGGREGATE",
  "recipientCode": "APPROVED_ACCOUNT_PORTAL",
  "decision": "ALLOW_MINIMIZED_EXPORT",
  "jobRef": "synthetic-job-017",
  "rawRecordContentIncluded": false
}
~~~

Một principalRef/tenantScopeCode vẫn có thể linkable; audit storage cần restricted access, policy retention và review. Các code nên lấy từ controlled enums, không từ user text.

### 11.2. Phân tách ba tầng log

1. **Application diagnostic log:** lỗi, latency, status, component.
2. **Security/access audit:** ai làm gì, quyết định nào, policy/approval.
3. **Record/disposition evidence:** giữ/hủy/hold theo scope, method, verifier.

Đừng gom tất cả thành “log chung” rồi tăng retention vô hạn cho debug messages. Ngược lại, đừng hủy security audit theo một temporary export TTL nếu có nghĩa vụ khác đã được duyệt.

### 11.3. Bảo vệ tính toàn vẹn

- Quyền write tách khỏi admin/delete.
- Chống tamper bằng append controls, integrity evidence, retention locking khi phù hợp.
- Chỉ authorized readers được truy case-specific events.
- Event timestamps đáng tin, có source/system version.
- Collector lag/gaps phải được cảnh báo.
- Root access/privileged activity phải có audit path độc lập.

Một hash của file log chỉ có giá trị nếu baseline đáng tin, chain of custody và quyền tạo/sửa baseline được kiểm. Không gọi “immutable” khi executor có quyền xóa cả log và hash.

### 11.4. Log của người làm audit cũng cần kiểm soát

Auditor tìm kiếm một subjectRef có thể tạo query logs chứa identifier; hạn exact refs ở restricted store, tránh đưa vào general metrics. Nếu xuất bằng chứng cho Legal cần approval/purpose và true redaction của bản phát hành khi thích hợp.

### 11.5. Audit success không chứng minh export hợp lệ

Một event “export completed” có thể chỉ là job runtime success, không chứng minh field/tenant/recipient đúng. Evidence phải liên kết với data-sharing contract và output verification trong exact scope.

## 12. Retention và disposal riêng cho từng loại log

### 12.1. Log retention không là một TTL chung

| Loại | Căn cứ cần review | Gợi ý kiểm soát |
|---|---|---|
| Debug/troubleshooting | Operational diagnosis | Minimal content, bounded window |
| Security access audit | Security/accountability obligation | Restricted, integrity, approved period |
| Payment/business audit | Record requirements | Separate authority and schedule |
| API/gateway traffic | Reliability/security | Redacted URI/headers/IP treatment |
| APM traces | Performance diagnostics | Sampling after sanitization |
| SIEM findings | Incident/security review | Case-scoped retention and holds |
| Export job audit | Accountability for transfer | Metadata-only, separate lifecycle |
| CI/test logs | Synthetic QA evidence | Isolated short-lived artifacts |

Thời hạn cụ thể phụ thuộc purpose, jurisdiction, contracts, hold và approved record schedule. Không áp mặc định 7, 30 hay 365 ngày cho mọi nơi chỉ vì công cụ hỗ trợ.

### 12.2. “Log rotation” không tương đương deletion toàn bộ

Application log rotate có thể còn trong compressed archives, log shipping agent buffers, SIEM indices, cloud buckets, old object versions và backups. Cần per-sink inventory cùng evidence về retention/disposition.

### 12.3. Hold và sự cố

Một security incident có thể đòi preservation của relevant logs; nhưng hold không biến log thành nguồn được phép dùng cho marketing/AI. Phân biệt **preserve** và **authorize use**. Không purge held evidence để làm KPI retention đẹp.

### 12.4. Access khi log còn được giữ

Dữ liệu còn tồn phải có least privilege, encryption, tenant/record restrictions phù hợp. Một log được giữ đúng thời hạn nhưng mọi engineer có thể grep full contacts vẫn không đạt bảo vệ.

### 12.5. Verification claim theo sink

Một lifecycle job báo SUCCESS chỉ chứng minh action cụ thể; không tự chứng minh physical erasure trên storage snapshots, replica, vendor backup, client downloads. Dùng VERIFIED_FOR_SCOPE hoặc PARTIAL/UNKNOWN.

## 13. Secrets và credentials trong logs/exports

### 13.1. Không được phép dựa vào “người dùng không xem log”

Authorization header, JWT, refresh tokens, API keys, signing keys, DB credentials, password reset URLs và private keys không nên xuất hiện trong log/trace/exports. Người có quyền admin log vẫn có thể bị xâm nhập; token lộ có thể cho phép replay.

### 13.2. Tại sao regex redaction không đủ?

- Secrets có định dạng lạ, base64/URL-encoded hoặc nằm trong nested JSON.
- Error message có thể concatenate token với text không giống regex pattern.
- User data có thể chứa credentials được paste vào support notes.
- APM agent đọc header trước ứng dụng filter.
- Heap/crash dump và debug tooling bypass application logger.
- Thay thế một chuỗi trong local log không sửa historical SIEM/vendor copies.

Giải pháp chính: **không thu thập raw secret tại source**, allowlisted field/key logging, safe error codes, vendor-specific instrumentation filters và secret detection trong QA/CI.

### 13.3. Khi secret đã lộ

1. Contain access/evidence theo incident authority.
2. Xác định secret type, validity, exposure surfaces và actual/potential use.
3. Revoke/rotate credentials theo owner và dependency review.
4. Kiểm log receivers/backups/exports/tickets/CI với safe metadata.
5. Dọn/retain theo incident hold và legal authority.
6. Test leak path closed bằng fake credentials.
7. Không copy secret sang ticket/chat mới để “xác minh”.

### 13.4. Redaction đôi khi tạo false assurance

Thay token bằng “[REDACTED]” trong UI không chứng minh original value đã biến mất khỏi backend payload, index hoặc vendor log. Verify raw sink format và exact propagation method trong isolated test.

### 13.5. Password/credential export khác dữ liệu nghiệp vụ

Một user/account migration có thể cần password hash/key lifecycle riêng, nhưng không cho phép general booking export chứa password hash hoặc credentials. Phân quyền và approved protocols theo security authority.

## 14. Trước khi thiết kế export: có thực sự cần file không?

Một dashboard muốn thấy tỷ lệ hủy booking theo tháng thường không cần xuất row-level CSV. **Compute-at-source** và trả aggregate giúp giảm bản sao, egress và rủi ro.

### 14.1. Ưu tiên output tối thiểu

1. No export: query tại nguồn trong privileged service và trả decision/flag.
2. Aggregated report: counts, rates, cohorts với inference review.
3. Derived record: mã trạng thái/coarse time thay nguyên dữ liệu.
4. Minimized row-level export: đúng columns/rows được duyệt.
5. Raw exception: chỉ khi thật cần, với justification và controls bổ sung.

Không phải thang tuyệt đối: aggregate nhóm 1 người có thể rò dữ liệu; dataset matching có thể cần tokenization, nhưng vẫn phải purpose/recipient approved.

### 14.2. Một yêu cầu nghiệp vụ mẫu

“Báo cáo số booking hoàn tất theo center và tháng cho tenant A.” Output có thể gồm monthBucket, centerCode, completedCount; không cần email, phone, notes, payment, precise timestamps hoặc internal customer IDs.

### 14.3. Xuất dữ liệu cá nhân theo yêu cầu hợp lệ

Một data subject access/export request có thể cần record-level content; đây **không phải bằng chứng nên mở bulk export cho mọi role**. Phải xác minh identity/scope/authority, redaction third-party info nếu appropriate và delivery channel an toàn. Privacy/Legal owners quyết định policy, kỹ thuật chỉ triển khai.

### 14.4. Accuracy và privacy

Aggregation phải kiểm timezone, NULL, duplicates, cohort, denominator và suppression. Không chọn một aggregate thiếu tin cậy để giảm PII rồi tuyên bố nghiệp vụ đúng; cần review both utility and privacy.

## 15. Export contract: điều kiện bắt buộc trước khi tạo file

### 15.1. Các field của contract

| Trường | Câu hỏi |
|---|---|
| exportType/contractVersion | Mẫu report nào được duyệt? |
| requester/actor | Danh tính đã xác thực và quyền gì? |
| purposeRef | Vì sao cần export? |
| recipientRef | Ai sẽ nhận và xử lý? |
| tenant/recordScope | Các record nào thực sự được phép? |
| allowedFields | Column/JSON path nào? |
| disallowedFields | Secrets/PII không cần |
| classification | Nhãn đầu ra và dữ liệu nguồn |
| transformation | Aggregate, redact, mask, tokenize |
| queryShape | Điều kiện lọc, join, pagination, order |
| volume/size | Limits và approval thresholds |
| destination/region | Tệp được gửi và lưu ở đâu? |
| encryption/KMS | Ai được decrypt và bằng key nào? |
| retention/expiry | T0, TTL, hold exceptions |
| accessWindow | Khi nào create/download được? |
| audit/evidence | Job/approval/method và report scope |
| change/exception | Owner, expiry, review triggers |

### 15.2. Input export job không phải approval

Một HTTP request với purposeRef=LEGAL_AUDIT và recipientRef=TRUSTED_INTERNAL chỉ là input. Backend phải xác minh current approved registry/authorization, không tự cho phép vì chuỗi được client đặt đúng tên.

### 15.3. Empty field projection không được thành SELECT *

Nhiều API hỗ trợ chọn fields=[] nhưng fallback serializer trả all. Test explicitly: no field hoặc unknown field phải DENY/REVIEW hay trả output contract default an toàn, **không mở rộng tự động**.

### 15.4. Contract version và schema evolution

Nếu source thêm sensitive field hoặc recipient đổi vendor/region, policy review phải chạy trước publish. Output schema có exact allowlist; không inherit mọi field từ ORM entity, JSON nested object hoặc GraphQL selection set.

### 15.5. Hợp đồng kết thúc tại recipient lifecycle

Xuất thành công chưa đồng nghĩa approved retention/external copies. Copy inventory phải biết temporary staging, final object, downloads, vendor processing, backups và disposition evidence. Ghi UNKNOWN nếu provider không cung cấp đủ observability.

## 16. Phân quyền export: khác quyền VIEW và khác quyền quản lý storage

### 16.1. Access matrix

| Actor | VIEW | CREATE_EXPORT | DOWNLOAD | DELETE_EXPORT | SHARE_VENDOR |
|---|---|---|---|---|---|
| Customer | Own records theo chính sách | Case-specific self-data | Own approved artifact | Theo quyền/retention | Không mặc định |
| Support agent | Restricted/masked cases | Không mặc định raw bulk | Case-scoped | Không tự xóa evidence | Không |
| Tenant analyst | Approved aggregate | Approved report type | Own tenant reports | Theo policy | Sau approval |
| Tenant admin | Scoped organization | Không tự global cross-tenant | Scoped | Theo role | Không mặc định |
| Platform/DBA | Technical ops | Không thay Data Owner approval | Không raw business download mặc định | Approved custodian | Không mặc định |
| Export worker | Read/projection & write object | Execute approved job | Không browse all raw exports | Cleanup scoped | Chỉ approved destination |
| Records/Legal | Metadata/audit/hold | Case-specific authorized | Case-scoped | Approval/hold controls | Theo authority |
| Vendor | Approved minimal subset | Không tạo arbitrary DB export | Contract-scoped | Return/delete evidence | Không tự cấp subprocessor |

### 16.2. Tách quyền CREATE và DOWNLOAD

Tạo job theo contract nhưng sau đó dùng download link do user khác đoán được là sai. Download phải check ownership/tenant, current recipient role, purpose, status, expiry và current lifecycle policy khi cần. Không dựa solely on unguessable UUID.

### 16.3. Attribute-based access

Evaluate principal, resource, action, tenant, classification, purpose, recipient, environment, time, legal hold/retention/correction and approved schema. Nếu class UNKNOWN hoặc registry offline, không fail-open cho destructive/bulk access.

### 16.4. SoD và approvals

Người yêu cầu một high-risk raw export không nên tự approve risk exception và tự xác minh disposition nếu policy yêu cầu independent control. Nhóm nhỏ có thể dùng dual approval hoặc monitored break-glass có expiry và review.

### 16.5. DBA không phải business export owner

DBA có thể vận hành schema/backup; không vì thế có business purpose để tải all customer records vào laptop. Tách SQL maintenance access, backup restoration, reporting service identity và sensitive content permission.

## 17. PostgreSQL: loại SELECT * và enforce tenant/field scope

Ví dụ synthetic PostgreSQL minh họa **thiết kế query theo minimum output**, không phải production-ready authorization system. Binding parameters, tenant authorization và actual database roles phải được triển khai/test riêng.

### 17.1. Dữ liệu giả

~~~sql
CREATE SCHEMA IF NOT EXISTS production_check_demo;

CREATE TABLE production_check_demo.bookings (
    tenant_ref TEXT NOT NULL,
    booking_ref TEXT NOT NULL,
    center_code TEXT NOT NULL,
    booked_at TIMESTAMPTZ NOT NULL,
    status_code TEXT NOT NULL,
    customer_email TEXT,
    customer_phone TEXT,
    support_notes TEXT,
    PRIMARY KEY (tenant_ref, booking_ref)
);

INSERT INTO production_check_demo.bookings
    (tenant_ref, booking_ref, center_code, booked_at,
     status_code, customer_email, customer_phone, support_notes)
VALUES
    ('tenant-test-a','booking-001','center-1',
     '2026-11-20T09:00:00Z','COMPLETED',
     'fake-a@example.invalid','000-000-0001','fake note A'),
    ('tenant-test-a','booking-002','center-1',
     '2026-11-21T09:00:00Z','CANCELED',
     'fake-b@example.invalid','000-000-0002','fake note B'),
    ('tenant-test-b','booking-003','center-2',
     '2026-11-22T09:00:00Z','COMPLETED',
     'fake-c@example.invalid','000-000-0003','fake note C');
~~~

### 17.2. Anti-pattern

~~~sql
-- Sai cho một report chỉ cần count:
SELECT * FROM production_check_demo.bookings;
~~~

Nếu result đi vào file/BI notebook, mọi PII và notes trở thành copy. Mã hóa kết nối không sửa mục đích sai.

### 17.3. Aggregate tại nguồn

~~~sql
SELECT
    date_trunc(
        'month',
        booked_at AT TIME ZONE 'UTC'
    ) AS month_bucket,
    center_code,
    COUNT(*) FILTER (
        WHERE status_code = 'COMPLETED'
    ) AS completed_count
FROM production_check_demo.bookings
WHERE tenant_ref = :trusted_authorized_tenant_ref
  AND booked_at >= :from_instant
  AND booked_at < :until_instant
GROUP BY month_bucket, center_code
HAVING COUNT(*) >= :reviewed_group_threshold;
~~~

Một threshold chỉ giảm một phần inference risk, không chứng minh anonymization; nhiều queries giao nhau có thể tiết lộ cell nhỏ. Contract phải có query shape/rate/privacy controls phù hợp và xác định calendar/timezone semantics.

### 17.4. View và actual privileges

~~~sql
CREATE VIEW production_check_demo.booking_report_projection AS
SELECT tenant_ref, booking_ref, center_code, status_code
FROM production_check_demo.bookings;

-- Đây chỉ là projection; không cấp SELECT raw table
-- cho BI principal nếu nó chỉ được phép đọc aggregate.
~~~

View trên vẫn là per-booking, chưa đạt minimization nếu nhu cầu chỉ count. Security semantics của view, owner, GRANT/REVOKE, RLS policies và function privileges khác nhau theo PostgreSQL version/config; phải chạy integration tests với actual principal.

### 17.5. RLS không đủ nếu chỉ bật

~~~sql
ALTER TABLE production_check_demo.bookings
    ENABLE ROW LEVEL SECURITY;
ALTER TABLE production_check_demo.bookings
    FORCE ROW LEVEL SECURITY;
~~~

Hai lệnh trên không tự tạo tenant policy/trusted context. Production cần USING/WITH CHECK predicates, role/grant review và bypass semantics (superuser/BYPASSRLS). Nếu tenantRef do caller tùy ý SET trong SQL session, nó không tự là authenticated tenant scope. Không trao direct SQL cho principal có thể tự thay trusted context.

### 17.6. Positive control

Seed tenant B, xác minh B thực sự tồn tại với authorized verifier, rồi test actor A không thể đọc/export B. Không kết luận safe từ zero rows khi table không có fixture.

## 18. Large exports: streaming, pagination, snapshot consistency và resource limits

### 18.1. Đừng load tất cả vào RAM

Sử dụng bounded chunking/cursor/streaming phù hợp database driver, tránh materialize full CustomerDTO in memory. Nhưng stream vẫn có thể chứa raw PII; **authorization và projection phải diễn ra trước streaming**.

### 18.2. Phân trang có thể gây thiếu/trùng

Offset pagination trên table liên tục thay đổi có thể bỏ hoặc lặp records; keyset/snapshot consistency cần business semantics. Khi export liên quan các thay đổi consent/deletion/hold, kiểm current policy tại đúng điểm dispatch/download theo approved design.

### 18.3. Export reproducibility

Metadata gồm planRef, query shape, schemaVersion, source snapshot/time, approved tenant cohort, row count, output checksum/size và verifier. Không ghi raw query result trong audit journal.

### 18.4. Rate/volume/concurrency

- Limit số jobs/user/tenant theo approved risk policy.
- Bounded output size, count và concurrent workers.
- Database timeouts/resource groups khi phù hợp.
- Alert unusual export volume/time/destination.
- Cancellation must clean temporary artifacts.
- Có backpressure và retry idempotent, tránh tạo file duplicates.

Các ngưỡng phải chọn theo workload/risk/SLAs thật, không copy số demo làm chuẩn production.

### 18.5. Consistency không thay necessity

Một perfect snapshot của toàn DB vẫn là oversharing nếu report chỉ cần aggregate. Đánh data correctness và data minimization riêng trong go/no-go.

## 19. CSV export: formula injection và encoding an toàn

Một CSV chứa untrusted field bắt đầu bằng **=, +, -, @** (hoặc được spreadsheet diễn giải công thức sau whitespace/control-char normalization) có thể khiến spreadsheet client thực thi formula khi người dùng mở tệp. Đây là **CSV/spreadsheet formula injection**. Phải xét việc xuất tệp **để mở bằng spreadsheet**, không chỉ CSV syntax correctness.

### 19.1. Test cases ví dụ synthetic

~~~text
=1+1
+SUM(1,2)
-1+2
@SUM(1,2)
  =HYPERLINK("https://example.invalid","fake")
<TAB>=1+1
<CR>=1+1
ordinary free text
"quoted, field"
value with newline
~~~

Các dòng là test strings không chứa dữ liệu người dùng thật. Một số ứng dụng spreadsheet khác nhau về parser/locale; cần kiểm target clients được hỗ trợ.

### 19.2. Escaping CSV chuẩn không đủ

Quote/escape dấu phẩy, dấu nháy, newline theo RFC 4180-style format chỉ bảo đảm cấu trúc CSV; **nó không tự vô hiệu hóa formula execution**. Nếu cell untrusted có biểu thức, spreadsheet vẫn có thể thực thi sau parse.

### 19.3. Biện pháp chính

- Không xuất raw free text nếu mục đích không cần.
- Thiết kế explicit data type per output field.
- Khi xuất untrusted text cho spreadsheet, encode/neutralize theo **approved target-client-specific strategy**, test với spreadsheet readers thực và chống stripping on re-import.
- Có thể dùng XLSX writer ép cell type STRING khi phù hợp, song vẫn phải test tương thích.
- Không tự xem prefix single quote là giải pháp phổ quát cho mọi consumer/export–import round trip.
- Kiểm formulas/data validation/macros/external links cho XLSX.
- Review generated file content trước delivery bằng synthetic marker tests.

### 19.4. Còn các lỗi CSV khác

Delimiter/quote/newline escaping, encoding UTF-8/BOM expectations, null semantics, line ending và CSV/Excel auto-type có thể làm biến đổi leading zeros, dates hoặc long IDs. Sửa công thức phải bảo toàn dữ liệu hợp lệ và business correctness.

### 19.5. Test end-to-end

Tạo fake contact note có malicious-looking prefix, generate CSV, mở bằng spreadsheet client được hỗ trợ trong isolated test, kiểm dữ liệu được diễn giải là text và không tạo external requests/formula actions. Không nhúng real malicious URL/credentials vào production files.

## 20. XLSX, PDF, ZIP và export có cấu trúc phức tạp

### 20.1. XLSX workbook

- Explicit cell types/formatting, không auto-convert identifiers thành số/date.
- Không tạo formulas từ untrusted input.
- Không tự thêm external links/macros hoặc sheet metadata nhạy cảm.
- Protect/permissions có giới hạn: sheet protection không thay file encryption/access.
- Workbook hidden sheets, comments, custom properties, embedded files có thể chứa raw data.
- Test file mở trên target spreadsheet clients và field/schema allowlist.

### 20.2. PDF true redaction

Phủ hình chữ nhật đen lên text có thể để hidden text layer, annotations, attachments, metadata, OCR output hoặc incremental versions. **True redaction** phải loại content khỏi bản phát hành theo method được duyệt, rồi kiểm text extraction, metadata và file viewers/versions.

### 20.3. ZIP/export bundle

Nếu export ZIP nhiều files, mỗi child artifact cần classification/allowlist và manifest. Tránh zip-slip/path traversal khi tạo/nhận archives, resource exhaustion, duplicate filenames, unexpected attachments. Encryption ZIP nếu dùng phải tuân cryptographic policy; password gửi trong cùng email với ZIP không bảo vệ đúng threat model.

### 20.4. Document metadata

Author name, organization, revision history, GPS/EXIF, hidden worksheets, attachments hoặc generated-by comments có thể lộ thêm context. Kiểm metadata/scrubbing theo export type, không chỉ visible rows/pages.

### 20.5. Export format contract

Chọn rõ MIME type, filename policy, encoding, content disposition, schema version, row limits, classification label, audit jobRef và expiration. Filename không chứa email, customer ID hoặc support case title nhạy cảm; tránh phản hồi arbitrary filename từ client.

## 21. Export job lifecycle: pending, generated, available, expired, disposed

### 21.1. Một export job có trạng thái và trách nhiệm

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: policy/tenant/purpose invalid
    REQUESTED --> APPROVED: authorization and contract
    APPROVED --> RUNNING: worker starts
    RUNNING --> FAILED: processing or policy error
    RUNNING --> GENERATED: file sealed and verified
    GENERATED --> AVAILABLE: secure delivery gate
    AVAILABLE --> EXPIRED: access window ends
    EXPIRED --> DISPOSAL_PENDING: approved lifecycle
    DISPOSAL_PENDING --> VERIFIED_FOR_SCOPE: per-sink verification
    DISPOSAL_PENDING --> PARTIAL: copies unknown/failure
    PARTIAL --> DISPOSAL_PENDING: remediation
    FAILED --> DISPOSAL_PENDING: temp cleanup
    DENIED --> [*]
    VERIFIED_FOR_SCOPE --> [*]
~~~

### 21.2. Đừng tạo file trước khi approval

Một endpoint POST /exports có thể enqueue job rồi worker đọc raw dataset, sau đó mới kiểm quyền ở GET /download. Quy trình sai: dù user không tải được, raw export đã tồn trong staging. **Authorize trước truy data và trước phát sinh side effects**, revalidate khi execution và delivery theo current policy.

### 21.3. TOCTOU và quyền bị thu hồi

Quyền có thể bị revoke giữa request và download, record có thể được corrected/deleted, legal hold mới có thể thay disposition. Policy cần nêu rõ snapshot, approval validity, export-as-of semantics và các điều kiện recheck khi job chạy/tải. Không dựa một kết quả authorization cached vô hạn.

### 21.4. Cancellation và retries

Một job bị cancel sau khi ghi 90% CSV vẫn có temp object. Worker crash/restart, retry, duplicate queue message và delayed finalizer phải được test; thiết kế idempotent jobRef/objectRef và orchestrated cleanup. Không ghi full failed CSV vào DLQ.

### 21.5. Job statuses không thay bằng chứng

AVAILABLE nghĩa file có thể tải trong policy window; EXPIRED nghĩa access bị hạn; DISPOSAL_PENDING không phải erased; VERIFIED_FOR_SCOPE phải có method xác nhận ở từng sink. Vendor/browser backup vẫn UNKNOWN nếu không đủ visibility.

## 22. Object storage và quản lý phiên bản export

### 22.1. Object metadata tối thiểu

Object nên có **safe jobRef, owner/workloadRef, tenant scope, data class, output schemaVersion, creationAt, expiration policyRef, permitted recipient, encryption/KMS info, source policyVersion và dispositionRef** theo catalog. Không chứa raw subject/email trong key, tag hoặc public metadata.

### 22.2. Storage IAM cần tách hành động

- Create upload/put object cho export worker theo prefix/resource scope.
- Read/get cho controlled delivery service, không user trực tiếp browse all bucket.
- List limited và version APIs chỉ cho custodian/verifier.
- Delete/lifecycle theo approved retention/hold controls.
- KMS encrypt/decrypt cho service identities cụ thể.
- Không cấp wildcard bucket admin cho mọi tenant reporter.

### 22.3. Versioning và delete marker

Một DELETE current key trên versioned storage có thể chỉ tạo delete marker, old versions còn truy nếu role có version permission. Không kết luận file đã bị xóa mọi nơi từ GET 404; kiểm storage version-aware API theo scope và object lock.

### 22.4. Replication và archive tiers

Một object có thể được replicate sang region khác, cold tier hoặc backup. Điều này tạo recipient/copy mới với access/retention/transfer policy. Không gọi “archived” là “destroyed”.

### 22.5. Temporary multipart uploads

Cancelled/upload failure có thể để lại incomplete parts, server side temp buffers hoặc staging objects. Cleanup phải có crash/cancel/retry/orphan reconciliation; đừng chỉ gọi delete final key trong finally.

## 23. Secure delivery: signed URL, download proxy, browser và email

### 23.1. Presigned URL là bearer capability

Ai có URL còn hiệu lực có thể tải object theo policy/semantics của provider, kể cả không đăng nhập app tại thời điểm tải. URL không nên log, đưa vào analytics, referrer, screenshot, ticket hoặc email không kiểm soát.

### 23.2. Không coi URL khó đoán là authorization đủ

Authorization tại lúc tạo URL phải kiểm principal/tenant/purpose/export ownership và current job state. Nhưng nếu URL đã cấp trước khi role revoke, khả năng revoke tức thì tùy provider/credential/TTL; cần test exact provider semantics, không chỉ xóa row token trong app DB.

### 23.3. Download proxy có thể tăng kiểm soát

Một app proxy download có thể recheck current authorization trên mỗi request, stream file và audit safe metadata. Đổi lại tăng bandwidth, latency và rủi ro logs/memory. Nếu dùng direct signed URL, thiết kế short-lived URLs, object ACL và request scope; không khẳng định nó hoàn toàn tương đương re-authorization.

### 23.4. Browser/desktop copies nằm ngoài quyền kiểm soát server

Người tải file hợp lệ có thể lưu máy, sync cloud, print hoặc email lại. Header Cache-Control/no-store và revoke link không xóa các bản người dùng đã tải. Xác định recipient obligations/training/DLP/MDM và giới hạn claim deletion.

### 23.5. Email attachment là trường hợp rủi ro

Gửi report nhạy cảm như attachment qua email tạo copies trên sender/recipient mailbox, devices, mail gateway, backup. Ưu tiên approved portal/controlled access nếu policy phù hợp; nếu bắt buộc attachment, có recipient verification, minimization, encryption và contract scope.

### 23.6. Response headers và tên tệp

- Content-Type đúng loại, không browser sniff arbitrary content.
- Content-Disposition attachment và sanitized filename.
- Cache-Control theo dữ liệu nhạy cảm và threat model.
- Security headers cho download portal khi appropriate.
- Không đưa raw PII/signed URL vào Location/Referer/log.
- Kiểm filename path traversal/CRLF và Unicode normalization.

## 24. KMS, encryption và key scope cho log/export

### 24.1. Encryption in transit

TLS bảo vệ đường truyền được cấu hình và xác thực đúng; nó không loại raw PII khỏi export hay ngăn recipient gửi tiếp. Quản certificates, client trust, HSTS/redirect và internal service traffic theo platform policy.

### 24.2. Encryption at rest

Log store, object storage, staged disk, SIEM và backup có thể cần encryption tương ứng classification; encryption là một lớp, không tự thay least privilege. Principal có GetObject và KMS Decrypt vẫn đọc raw.

### 24.3. Các quyền KMS cần phân tách

| Quyền | Actor phù hợp minh họa |
|---|---|
| Encrypt new export | Export worker approved |
| Decrypt for delivery | Scope-limited delivery service |
| Re-encrypt/rotate | Key custodian theo change process |
| Change key policy | Security/KMS admin |
| Schedule key deletion | Approval và preservation review |
| Read KMS usage audit | Authorized security/audit |

Không gộp key administrator với export request approver và raw data viewer thành một super principal khi không có kiểm soát bù.

### 24.4. Crypto-erasure có điều kiện

Destroy encryption key làm ciphertext không đọc được chỉ khi mọi key copies/derived plaintext/active sessions/backups được xét và threat model phù hợp. Đừng coi xóa object key hoặc rotate KMS key là bằng chứng mọi raw copies không còn.

### 24.5. Không gửi password giải mã cùng tệp

Một ZIP/PDF encrypted nhưng password nằm trong cùng email/chat giảm tác dụng. Đánh identity, recipient channel và key delivery riêng theo approved security standard.

## 25. DLP và egress controls cho logs và exports

### 25.1. Defense in depth, không phải phép thần

DLP kiểm mẫu nội dung hoặc classification signals; có false positives/negatives và bỏ sót free text/linkable IDs. Thiết kế từ **source minimization + authorization + controlled destination**, sau đó thêm egress/DLP monitoring.

### 25.2. Các đường thoát cần map

- API/GraphQL/download endpoints.
- Scheduled emails/webhooks.
- SQL COPY/export, BI connectors, notebooks.
- Object PUT/cross-account share/CDN.
- Kafka mirrors/retry/DLQ/CDC.
- Log forwarders/APM/remote_write.
- Support ticket attachments, Slack/chat/issue trackers.
- AI/RAG tool invocation/provider prompts.
- CI artifacts và developer workstation sync.

### 25.3. Quota giảm blast radius nhưng không thay purpose

Một endpoint raw export bị giới hạn 100 rows vẫn vi phạm necessity nếu chỉ cần count. DLP/volume thresholds cần gắn với data class, sensitivity, recipient và risk model, không một ngưỡng copy cho mọi loại.

### 25.4. Egress allowlist không có nghĩa permitted payload

Một vendor URL nằm trong allowlist có thể vẫn nhận quá nhiều fields. Test output schema/contract và actual outbound body với synthetic fixtures; không chỉ xác nhận kết nối TLS thành công.

### 25.5. DLP alerts cũng không được leak

Không đính full matched secret, email hay row vào general alert. Event có safe category, actor/recipient code, policy version, outcome và restricted evidenceRef; cần bảo vệ quyền xem nội dung điều tra nếu thật cần.

## 26. Policy-as-code: YAML gate cho log và export

YAML sau là **hợp đồng giáo dục**, không phải native Spring Boot/S3/IAM/SIEM config. Bản production phải được chuyển thành kiểm soát thật, có owners, approvals, tests và drift detection.

~~~yaml
policy_id: LOG_EXPORT_PRODUCTION_READINESS_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Checklist production
topic: Đã bảo vệ log và export
version: 1
state: EDUCATIONAL_EXAMPLE

governance:
  product_owner_ref: team/booking
  data_owner_ref: team/customer-data
  records_manager_ref: team/records
  security_approver_ref: team/security
  privacy_reviewer_ref: team/privacy
  platform_custodian_ref: team/platform
  independent_verifier_ref: team/quality
  no_self_approval_for_high_risk_export: true
  unknown_purpose_or_class: BLOCK_AND_REVIEW

authority:
  classification_registry_ref: DATA_CLASSES_V5
  purpose_registry_ref: APPROVED_PURPOSES_V4
  data_inventory_ref: DATA_ASSETS_AND_COPIES_V5
  retention_registry_ref: APPROVED_RECORD_SCHEDULES_V4
  legal_hold_registry_ref: TRUSTED_HOLD_DECISIONS_V3
  recipient_registry_ref: APPROVED_RECIPIENTS_V3
  tenant_authorization_ref: TENANT_ACCESS_POLICY_V4
  export_contract_registry_ref: APPROVED_EXPORT_TYPES_V3

logging:
  structured_schema_ref: SAFE_APP_LOG_SCHEMA_V2
  logging_strategy: ALLOWLIST_FIELDS_ONLY
  safe_field_codes:
    - event_type
    - component_code
    - action_code
    - outcome_code
    - reason_code
    - correlation_ref
    - policy_version
  forbidden_content:
    - authorization_header
    - cookies
    - access_token
    - refresh_token
    - api_secret
    - password
    - private_key
    - raw_request_body
    - raw_sql_parameters
    - customer_email
    - customer_phone
    - support_notes
  mdc_key_allowlist: MDC_POLICY_V2
  exception_safe_reason_codes: true
  gateway_query_header_redaction: REQUIRED
  apm_attribute_allowlist: APM_ATTRIBUTES_V3
  metric_label_policy: LOW_CARDINALITY_CONTROLLED_ENUMS
  dlp_findings_do_not_log_raw_matches: true
  audit_has_separate_purpose_and_retention: true
  log_collector_health_required: true
  secrets_leak_is_critical_gate: true

exports:
  default_action: DENY_UNLESS_APPROVED_CONTRACT
  permitted_export_type: BOOKING_MONTHLY_AGGREGATE
  approved_purpose_ref: TENANT_BOOKING_REPORTING
  approved_recipient_ref: PORTAL_APPROVED_TENANT_ANALYST
  allowed_output_fields:
    - month_bucket
    - center_code
    - completed_count
  forbidden_fields:
    - customer_email
    - customer_phone
    - support_notes
    - payment_data
    - auth_tokens
  trusted_tenant_scope_required: true
  row_filter_and_field_projection_required: true
  output_contract_validation_required: true
  small_group_inference_review_ref: AGGREGATION_POLICY_V2
  csv_formula_injection_test_required: true
  pdf_true_redaction_test_if_applicable: true
  spreadsheet_hidden_metadata_review: true
  max_size_and_rate_ref: REVIEWED_RESOURCE_LIMITS_V2
  authorize_create_and_download_separately: true
  recheck_current_policy_before_delivery: true
  job_statuses:
    - REQUESTED
    - APPROVED
    - GENERATED
    - AVAILABLE
    - EXPIRED
    - DISPOSAL_PENDING
    - VERIFIED_FOR_SCOPE
    - PARTIAL
    - UNKNOWN

storage_delivery:
  export_staging_scope: PRIVATE_ISOLATED
  final_object_access: APPROVED_DOWNLOAD_SERVICE_ONLY
  kms_key_policy_ref: RESTRICTED_EXPORT_ENCRYPTION_V2
  signed_url_policy_ref: SHORT_LIVED_SCOPED_DOWNLOAD_V2
  no_raw_pii_in_object_key_or_metadata: true
  object_versions_and_multipart_cleanup: REQUIRED
  no_public_bucket_or_link_for_sensitive_exports: true
  browser_and_client_copies: OUTSIDE_SERVER_ERASURE_CLAIM
  vendor_ack_is_not_full_deletion_proof: true
  restore_requires_current_lifecycle_reconciliation: true

assurance:
  synthetic_fixtures_only: true
  positive_and_negative_role_tests: true
  nested_output_schema_tests: true
  actual_db_and_object_iam_tests: true
  actual_gateway_apm_output_checks: true
  failure_cancel_crash_orphan_tests: true
  scoped_evidence_only: true
  no_raw_data_in_common_audit: true
  missing_sensors: UNKNOWN_NOT_PASS
  exceptions_have_owner_scope_and_expiry: true
  no_universal_erasure_claim: true

review_triggers:
  - NEW_SENSITIVE_FIELD
  - NEW_EXPORT_SCHEMA_OR_RECIPIENT
  - NEW_LOG_SINK_OR_APM_INSTRUMENTATION
  - NEW_REGION_OR_VENDOR
  - NEW_BROKER_CDC_OR_DLQ
  - NEW_BACKUP_OR_OBJECT_VERSION_POLICY
  - TENANT_PURPOSE_RETENTION_HOLD_CHANGE
  - CRITICAL_DLP_OR_RAW_EXPORT_FINDING
~~~

### 26.1. Gate trong YAML chưa phải enforcement

Một YAML nói forbidden_fields: customer_email không ngăn Spring tự serialize BookingEntity vào log. Cần bind contract với DTO/schema/linter/DB views, exporter masks, SIEM filters và egress rules, rồi kiểm actual bytes.

### 26.2. TTL và limits không được tự suy

Ví dụ không quy định số phút/giờ lưu file làm chuẩn. Actual TTL và limits phải dựa vào purpose, data class, recipient obligations, legal hold, storage behavior, business capacity và reviewed approvals.

### 26.3. Config drift cần được giám sát

Một người bật debug hoặc thêm APM agent có thể tạo data flow mới mà contract không cập nhật. Track code and runtime config, owner, version và automated negative tests per release.

## 27. Spring Boot/Java: tránh log payload và không trả full Entity

### 27.1. Sai: log nguyên request và export entity

~~~java
// Sai: có thể nhân raw customer data vào logs và response.
log.info("request={}", bookingRequest);

@GetMapping("/download-all")
public List<BookingEntity> exportAll() {
    return bookingRepository.findAll();
}
~~~

Các đường này sai về **necessity, tenant/purpose authorization, schema** và copy control, không chỉ logging style.

### 27.2. Domain DTO tối thiểu

~~~java
public record BookingMonthlySummary(
        String monthBucket,
        String centerCode,
        long completedCount) {}

public interface ApprovedBookingSummaryRepository {
    List<BookingMonthlySummary> selectMonthlyCounts(
            String trustedTenantRef,
            Instant startAt,
            Instant endAt);
}
~~~

Không trả raw email/phone/notes. Nhưng aggregate count=1 vẫn có thể tạo inference risk, cần approved group policy/query shape.

### 27.3. Policy-first export coordinator

~~~java
@Service
public final class ApprovedBookingExportService {

    private final TrustedIdentityService identities;
    private final CurrentExportPolicy policies;
    private final ApprovedBookingSummaryRepository reports;
    private final SafeExportAudit audit;

    public ApprovedBookingExportService(
            TrustedIdentityService identities,
            CurrentExportPolicy policies,
            ApprovedBookingSummaryRepository reports,
            SafeExportAudit audit) {
        this.identities = identities;
        this.policies = policies;
        this.reports = reports;
        this.audit = audit;
    }

    public List<BookingMonthlySummary> prepareSummary(
            AuthenticatedRequestContext auth,
            ExportRequest request) {

        TrustedPrincipal principal =
                identities.requireAuthenticatedPrincipal(auth);

        AuthorizedExportScope scope =
                policies.requireApprovedForCurrentTime(
                        principal,
                        request.exportTypeCode(),
                        request.purposeRef(),
                        request.recipientRef(),
                        request.requestedTenantRef(),
                        request.startAt(),
                        request.endAt());

        // Tenant/purpose/field authorization comes from scope,
        // not from untrusted request-supplied values.
        List<BookingMonthlySummary> result =
                reports.selectMonthlyCounts(
                        scope.tenantRef(),
                        scope.startAt(),
                        scope.endAt());

        // In production: validate aggregation/row/field contract,
        // sourceVersion, hold/deletion and recipient egress.
        audit.recordMetadataOnly(
                "EXPORT_PREPARED",
                scope.exportTypeCode(),
                "APPROVED_SCOPE");

        return result;
    }
}
~~~

Đây là **skeleton với interfaces chưa định nghĩa**, không compile độc lập hoặc khẳng định runtime security. Khi dùng thật cần implement trusted identity binding, policy authority, actual DB roles, output/recipient checks, verification và async file lifecycle.

### 27.4. Ghi log qua enums/allowlists

~~~java
enum BookingLogReason {
    VALIDATION_REJECTED,
    UNSUPPORTED_STATE,
    UPSTREAM_TIMEOUT,
    EXPORT_POLICY_DENIED
}

static void logSafeOutcome(
        org.slf4j.Logger logger,
        BookingLogReason reason,
        String componentCode) {
    // componentCode must come from a controlled enum/allowlist.
    logger.warn("component={} reason={}", componentCode, reason);
}
~~~

Không cho client tự truyền componentCode có email hoặc free text; một String trong helper không có nghĩa đã được sanitize.

### 27.5. Exception mapper

~~~java
@RestControllerAdvice
public class SafeApiErrors {

    @ExceptionHandler(AccessDeniedException.class)
    ResponseEntity<Map<String, String>> denied(
            AccessDeniedException ignored) {
        return ResponseEntity.status(403).body(
                Map.of(
                    "errorCode", "NOT_AUTHORIZED",
                    "message", "Không được phép thực hiện thao tác."
                )
        );
    }
}
~~~

Chỉ là ví dụ pattern. Nguyên nhân ở diagnostic log cần safe reason code; tránh log exception object nếu message chứa raw input. Cần validate framework version, Content-Type, tracing và common exception handlers khi triển khai.

## 28. Idempotent cleanup, reconciliation và rollback gate

### 28.1. Cleanup cần nhiều failure paths

Một job export có thể:
- Hoàn tất và file hết hạn.
- Fail giữa khi tạo temporary CSV.
- Bị cancel do user revoke.
- Worker crash trước khi gọi finally.
- Retry tạo duplicate object/job.
- Tải xuống bị gián đoạn.
- Object lock/legal hold cấm xóa.
- Vendor chưa ACK deletion.
- Restore backup làm xuất hiện file cũ.

Chạy cleanup trong finally chỉ xử lý một số tình huống; cần orphan reconciler theo owner/TTL/version/policy và idempotent tasks.

### 28.2. Phân biệt expire access và destroy bytes

Hết hạn signed URL/cổng tải chỉ ngăn một số future access; bytes có thể còn vì backup, Object Lock hoặc client download. Cần per-sink status và restoration/reappearance controls.

### 28.3. Legal hold/retention before purge

Một export dùng làm evidence case có thể cần preserve dưới restricted purpose, không được xóa chỉ vì temporary TTL; đồng thời không được dùng để marketing hoặc AI. Records/Legal authority quyết preservation; technical custodians thực thi.

### 28.4. Restore isolation

~~~mermaid
flowchart TD
    A["Request authorized restore of export/log snapshot"] --> B["Restore into isolated environment"]
    B --> C["Current identity/tenant/purpose/hold/deletion ledger"]
    C --> D["Reapply restrictions and current source versions"]
    D --> E["Synthetic authorization and reappearance tests"]
    E --> F{"Independent verification PASS?"}
    F -- "No / unknown" --> G["Keep isolated; review and remediation"]
    F -- "Yes in scope" --> H["Controlled reopen of access/consumers"]
    H --> I["Record safe evidence and copy scope limits"]
~~~

### 28.5. Rollback không giữ superuser mãi

Một emergency operator có thể cần restore, nhưng permanent global read-all export role hoặc static backup key là rủi ro. Sử dụng controlled dormant roles/JIT activation, reason, approval, audit, expiry và post-review.

## 29. JSON evidence: chứng minh log/export được bảo vệ đúng phạm vi

Một report không cần ghi raw customer rows để chứng minh control.

~~~json
{
  "reviewRef": "synthetic-log-export-readiness-017",
  "environment": "isolated-integration",
  "service": "SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION",
  "reviewedAt": "2026-11-30T10:30:00Z",
  "policyRef": "LOG_EXPORT_PRODUCTION_READINESS_V1",
  "ownerRef": "team/booking",
  "logging": {
    "appStructuredOutput": "PASS_FOR_TESTED_EVENTS",
    "gatewayHeadersRedaction": "PASS_FOR_TESTED_HEADERS",
    "apmOutboundPayload": "PASS_FOR_SYNTHETIC_MARKERS",
    "databaseSqlParameters": "PASS_FOR_TESTED_FAILURES",
    "siemHistoricalCopies": "NOT_FULLY_ASSESSED"
  },
  "exports": {
    "approvedSchema": "BOOKING_MONTHLY_AGGREGATE_V2",
    "rawFieldExclusion": "PASS",
    "tenantCrossRead": "DENIED_WITH_POSITIVE_FIXTURE",
    "csvFormulaInjection": "PASS_FOR_TESTED_CLIENTS",
    "downloadAuthorization": "PASS_FOR_TESTED_ACTORS",
    "expiredLink": "DENIED_IN_TEST",
    "existingClientDownloads": "UNKNOWN"
  },
  "storageLifecycle": {
    "stagingTemp": "VERIFIED_FOR_TESTED_JOB_SCOPE",
    "currentObject": "DISPOSITION_PENDING",
    "oldVersions": "RETENTION_PENDING",
    "backupCopies": "APPROVED_POLICY_REVIEW",
    "vendorCopies": "UNKNOWN"
  },
  "overall": "PARTIAL_WITH_OWNER_REVIEW",
  "rawPersonalContentIncluded": false,
  "limitations": [
    "No production sensitive records were accessed",
    "Does not prove physical erasure of every historical copy",
    "Vendor and client device copies need separate evidence"
  ]
}
~~~

### 29.1. Evidence claims phải đúng scope

Một negative test marker không xuất trong mock APM nghĩa là **không xuất trong test path đó**, không chứng minh mọi future production log sạch. Ghi environment, scenarios, policies, actor roles, sink versions và timestamp.

### 29.2. Không nhầm ACK với verified

Một storage lifecycle job trả 200, vendor API trả 202 hoặc queue ACK không chứng minh tất cả bytes/copies đã hủy. Dùng separate status per sink và unknowns có owner.

### 29.3. Evidence store cũng có retention

Các safe refs có thể linkable; audit database/tickets need RBAC, tamper protection, policy-approved retention và limited recipients. Không publish report chứa exact object download URL hoặc customer IDs.

## 30. Pseudocode: production gate từ nguồn tới recipient

~~~text
verifyProductionLogAndExportReadiness(release):
    inventory = requireCurrentSourcesSinksAndCopies(release)
    policy = requireApprovedClassificationPurposeRetention(release)

    if inventory incomplete for critical paths or policy unknown:
        return BLOCK_OR_REVIEW_WITH_OWNER

    verifySafeStructuredLogSchemas()
    verifyGatewayProxyHttpHeaderQueryRedaction()
    verifyExceptionSqlAndApmPayloadSanitization()
    verifySecurityAuditIntegrityAndLeastPrivilege()
    verifyLogLifecycleAndSinkHealth()

    for exportType in approvedExportContracts:
        identity = requireTrustedRequesterAndWorkload()
        scope = authorizeExactTenantPurposeRecipientFields(identity)
        verifyNoDirectRawSourceOrObjectBypass(scope)
        verifyQueryProjectionAndOutputSchema(scope)
        verifyAggregateInferenceOrRedactionPolicy(scope)
        verifyCsvSpreadsheetPdfZipSafetyIfApplicable()
        verifySecureJobCreationDownloadDeliveryAndExpiry()
        verifyStorageKmsBrokerAndEgressRestrictions()
        verifyCancelCrashRetryVersionedCopyLifecycle()

    verifySyntheticPositiveAndNegativeTests()
    verifyCriticalCrossTenantSecretAndRawExportGates()
    verifyRestoreDoesNotReopenStaleDataOrPermissions()
    verifyMonitoringCollectorHealthAndKnownPositiveAlerts()
    reportPerSinkEvidenceWithScopeLimitations()

    if critical failure:
        return NO_GO
    if high_risk_unknown:
        return REVIEW_WITH_RISK_AUTHORITY
    return PASS_FOR_APPROVED_AND_TESTED_SCOPE

onExportRequest(identity, request):
    scope = requireCurrentApprovedContract(
        identity, request.purpose, request.recipient,
        request.tenant, request.exportType
    )
    rejectUnknownSensitiveFields()
    createJobWithoutRawSensitiveRequestPayload()
    revalidateScopeAtExecutionAndDownload()
    materializeOnlyApprovedOutputWithSizeLimits()
    storePrivatelyWithShortScopedDelivery()
    emitMetadataOnlyAudit()
    schedulePerSinkRetentionAndCleanup()

onSensitiveLogOrExportExposure(finding):
    containFurtherUnapprovedAccessOrDelivery()
    preserveRequiredIncidentEvidenceWithoutCopyingRawPayload()
    identifyActorsDataClassesRecipientsAndKnownCopies()
    coordinateDataOwnerPrivacyLegalSecurityCustodians()
    revokeTokensLinksKeysWhenAuthorized()
    correctSourceLogOrExportContracts()
    verifyActualDataPlaneAndDownstreamChanges()
    reportKnownUnknownAndPartialCopiesWithOwners()
~~~

### 30.1. Pipeline chỉ có nghĩa khi từng control được enforce

Một function tên verifySafeStructuredLogSchemas không tự chứng minh logger không leak. Phải chạy actual output/receiver tests và xác minh source configurations/permissions, không chỉ nhìn policy YAML.

### 30.2. “Không tạo export” là kết quả an toàn

Nếu purpose thiếu hoặc caller không có quyền, không enqueue worker rồi để file raw ở staging. Trả DENY/REVIEW và metadata-only audit; fail-safe cho những đường có dữ liệu nhạy cảm.

### 30.3. Khác biệt giữa early block và late cleanup

Chặn raw logging/export tại nguồn là mục tiêu chính. Cleanup, DLP và TTL chỉ giảm hậu quả và không thể thu hồi tất cả bản sao từ người nhận; vì vậy checklist cần ưu tiên **prevention and verification**.

## 31. Java policy evaluator: test quyền tạo export trước khi đụng raw data

Phần cốt lõi nên có quyết định **ALLOW/DENY/REVIEW** dựa trên purpose, recipient, tenant, fields, output type, approval và thời hạn. Java mẫu dưới là pure logic để unit test; production phải dùng trusted identity context, policy authority và resource-level authorization.

### 31.1. Policy model

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum ExportDecision {
    ALLOW_MINIMIZED,
    DENY,
    REVIEW_UNKNOWN_CONTEXT
}

enum ExportKind {
    AGGREGATE_REPORT,
    MINIMIZED_RECORDS,
    RAW_BULK
}

record ApprovedExportGrant(
        String policyVersion,
        String principalRef,
        String purposeRef,
        String recipientRef,
        Set<String> allowedTenants,
        Set<String> allowedFields,
        Set<ExportKind> outputKinds,
        Instant validFrom,
        Instant expiresAt,
        boolean independentlyApproved,
        boolean classificationCurrent) {

    ApprovedExportGrant {
        allowedTenants =
                Set.copyOf(Objects.requireNonNull(allowedTenants));
        allowedFields =
                Set.copyOf(Objects.requireNonNull(allowedFields));
        outputKinds =
                Set.copyOf(Objects.requireNonNull(outputKinds));
    }
}

record ExportAccessRequest(
        String policyVersion,
        String trustedPrincipalRef,
        String purposeRef,
        String recipientRef,
        String trustedTenantRef,
        ExportKind outputKind,
        Set<String> requestedFields) {}

final class ExportAccessEvaluator {
    private final Clock clock;

    ExportAccessEvaluator(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    ExportDecision evaluate(
            ApprovedExportGrant grant,
            ExportAccessRequest request) {

        if (grant == null || request == null
                || grant.policyVersion() == null
                || grant.principalRef() == null
                || grant.purposeRef() == null
                || grant.recipientRef() == null
                || grant.validFrom() == null
                || grant.expiresAt() == null
                || request.policyVersion() == null
                || request.trustedPrincipalRef() == null
                || request.purposeRef() == null
                || request.recipientRef() == null
                || request.trustedTenantRef() == null
                || request.outputKind() == null
                || request.requestedFields() == null) {
            return ExportDecision.REVIEW_UNKNOWN_CONTEXT;
        }

        Instant now = clock.instant();
        if (!grant.independentlyApproved()
                || !grant.classificationCurrent()
                || now.isBefore(grant.validFrom())
                || !now.isBefore(grant.expiresAt())
                || !grant.policyVersion()
                    .equals(request.policyVersion())
                || !grant.principalRef()
                    .equals(request.trustedPrincipalRef())
                || !grant.purposeRef()
                    .equals(request.purposeRef())
                || !grant.recipientRef()
                    .equals(request.recipientRef())
                || !grant.allowedTenants()
                    .contains(request.trustedTenantRef())
                || !grant.outputKinds()
                    .contains(request.outputKind())
                || !grant.allowedFields()
                    .containsAll(request.requestedFields())) {
            return ExportDecision.DENY;
        }

        return ExportDecision.ALLOW_MINIMIZED;
    }
}
~~~

### 31.2. Những gì evaluator chưa chứng minh

- trustedPrincipalRef phải lấy từ verified authn, không client JSON.
- trustedTenantRef phải do server/data owner policy xác nhận, không request header.
- Class/retention/hold/current sourceVersion phải đến từ authoritative registries.
- Được ALLOW bởi code vẫn có thể bypass qua direct DB role, object IAM hoặc alternate APIs.
- Empty requestedFields không được khiến repository fallback SELECT *.
- ExportKind RAW_BULK chỉ DENY nếu grant thật không chứa nó; governance phải cấm/exception đúng.
- No current session/token/provider revocation testing.

### 31.3. Safe log evaluator cũng phải gắn output thật

Có thể có unit function kiểm allowed log keys, nhưng serializer có thể thêm exception, MDC, request headers. Hãy test emitted bytes từ actual app/gateway/APM exporters với synthetic marker; một unit decision không chứng minh kết quả toàn pipeline.

## 32. JUnit 5: boundary tests cho quyền export

Tests dùng dữ liệu synthetic, Clock.fixed, không sleep và không truy production. Khi tích hợp vào project, đặt class/method imports đúng layout.

~~~java
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ExportAccessEvaluatorTest {

    private static final Instant START =
            Instant.parse("2026-11-30T00:00:00Z");
    private static final Instant END =
            Instant.parse("2026-12-01T00:00:00Z");

    private ApprovedExportGrant grant() {
        return new ApprovedExportGrant(
            "synthetic-export-policy-v1",
            "workload/tenant-report",
            "MONTHLY_BOOKING_REPORT",
            "portal/tenant-analyst",
            Set.of("tenant-test-a"),
            Set.of("month_bucket", "center_code", "completed_count"),
            Set.of(ExportKind.AGGREGATE_REPORT),
            START, END, true, true
        );
    }

    private ExportAccessRequest request(
            String tenant,
            ExportKind kind,
            String purpose,
            Set<String> fields) {
        return new ExportAccessRequest(
            "synthetic-export-policy-v1",
            "workload/tenant-report",
            purpose,
            "portal/tenant-analyst",
            tenant,
            kind,
            fields
        );
    }

    private ExportDecision at(
            Instant time,
            ExportAccessRequest req) {
        return new ExportAccessEvaluator(
                Clock.fixed(time, ZoneOffset.UTC))
                .evaluate(grant(), req);
    }

    @Test
    void approvedAggregateAtWindowStart() {
        assertEquals(
            ExportDecision.ALLOW_MINIMIZED,
            at(START, request(
                "tenant-test-a",
                ExportKind.AGGREGATE_REPORT,
                "MONTHLY_BOOKING_REPORT",
                Set.of("month_bucket", "completed_count")
            ))
        );
    }

    @Test
    void rawBulkIsNotAutomaticallyApproved() {
        assertEquals(
            ExportDecision.DENY,
            at(START, request(
                "tenant-test-a",
                ExportKind.RAW_BULK,
                "MONTHLY_BOOKING_REPORT",
                Set.of("completed_count")
            ))
        );
    }

    @Test
    void crossTenantIsDenied() {
        assertEquals(
            ExportDecision.DENY,
            at(START, request(
                "tenant-test-b",
                ExportKind.AGGREGATE_REPORT,
                "MONTHLY_BOOKING_REPORT",
                Set.of("completed_count")
            ))
        );
    }

    @Test
    void unapprovedFieldIsDenied() {
        assertEquals(
            ExportDecision.DENY,
            at(START, request(
                "tenant-test-a",
                ExportKind.AGGREGATE_REPORT,
                "MONTHLY_BOOKING_REPORT",
                Set.of("completed_count", "customer_email")
            ))
        );
    }

    @Test
    void wrongPurposeIsDenied() {
        assertEquals(
            ExportDecision.DENY,
            at(START, request(
                "tenant-test-a",
                ExportKind.AGGREGATE_REPORT,
                "MARKETING_EXPORT",
                Set.of("completed_count")
            ))
        );
    }

    @Test
    void beforeGrantWindowIsDenied() {
        assertEquals(
            ExportDecision.DENY,
            at(START.minusNanos(1), request(
                "tenant-test-a",
                ExportKind.AGGREGATE_REPORT,
                "MONTHLY_BOOKING_REPORT",
                Set.of("completed_count")
            ))
        );
    }

    @Test
    void exactlyAtExpiryIsDenied() {
        assertEquals(
            ExportDecision.DENY,
            at(END, request(
                "tenant-test-a",
                ExportKind.AGGREGATE_REPORT,
                "MONTHLY_BOOKING_REPORT",
                Set.of("completed_count")
            ))
        );
    }

    @Test
    void missingRequestIsNotAllowed() {
        assertEquals(
            ExportDecision.REVIEW_UNKNOWN_CONTEXT,
            new ExportAccessEvaluator(
                Clock.fixed(START, ZoneOffset.UTC))
                .evaluate(grant(), null)
        );
    }
}
~~~

### 32.1. Kiểm cả authenticated user và DB role

Unit evaluator ALLOW đúng không có nghĩa raw SELECT bị chặn ở database. Integration tests với actual read-only export role phải DENY SELECT full source, views/procedures bypass, wrong tenant, raw PDF attachment.

### 32.2. Positive control là điều kiện

Cross-tenant GET trả 404 vì không seed tenant B là false PASS. Trước negative test, authorized test verifier phải chứng minh B record tồn tại, sau đó user A vẫn DENY. Kết quả 0 rows từ role thiếu quyền xem không là deletion proof.

### 32.3. Test không giải quyết CSV/spreadsheet behavior

Unit policy only ensures allowed output kind/fields. Need CSV formula injection tests với target spreadsheet clients, XLSX hidden sheets, PDF text layers, ZIP path and filename handling; test actual generated artifacts với synthetic markers.

### 32.4. Test failure logs toàn luồng

Trigger validation error, DB timeout, upstream 500, JSON parse failure, cancellation, thread-local context reuse và APM exporter. Kiểm non-leak trong app, gateway, log shipper, SIEM/APM mock receiver, alert/ticket and CI artifacts.

## 33. KPI, Prometheus và production visibility

### 33.1. Dashboard nên theo các dimension nào?

| Metric | Ý nghĩa | Chú ý |
|---|---|---|
| Known log sink coverage | Registered sources có owner/schema/policy | Shadow sinks chưa biết |
| Sensitive log exposure findings | Leaks detected by safe scanners | Detection false negatives |
| Safe log schema conformance | Events có keys/values approved | Sample and version |
| APM/gateway redaction coverage | Ingress/egress paths verified | Agent defaults/drift |
| Security audit integrity | Audit append/review controls healthy | Independent verification |
| Log retention backlog | Known copies overdue by sink | Holds/backup exceptions |
| Export contract coverage | Export types with current approved schema | Discovery inventory |
| Unnecessary raw export attempts | Raw requests denied/reviewed | Can include authorized exceptions |
| Tenant/field negative tests | Prohibited paths denied | Require positive fixtures |
| Download authz denials | Requests prevented by current role | Not inherently incident |
| Expired URL access success count | Test of expiry correctness | Provider semantics |
| Export volume by approved class | Detect spikes | No PII labels |
| Staging orphan count/age | Pending unmanaged copies | Failure paths |
| Object old version inventory | Known versions with lifecycle | Not all clients |
| Export expiry vs disposal completion | Access restriction and erase separate | Legitimate held copies |
| Vendor/recipient unknown backlog | Copies without attestation | No false VERIFIED |
| CSV injection negative test pass | Formula-like cells treated as text | Client versions differ |
| Raw API/AI/log egress violations | High-risk outbound leaks | Actual payload coverage |
| Alert/exporter health | Collector up/freshness | Missing series not zero |
| Critical GO/NO-GO vetoes | High-severity blockers | No average masking |

### 33.2. Low-cardinality metrics

~~~text
data_export_decisions_total{
  component="booking-api",
  export_type="monthly_aggregate",
  outcome="allowed"
} 21

data_export_decisions_total{
  component="booking-api",
  export_type="raw_bulk",
  outcome="denied"
} 8

log_sensitive_findings{
  sink_type="apm",
  finding_code="forbidden_field"
} 1

export_copy_lifecycle{
  sink_type="object_versions",
  state="unknown"
} 3

log_export_collector_health{
  collector_kind="gateway_logs"
} 1
~~~

Các metric names/values là synthetic. Không dùng email, full tenantRef, customer ID, object key, signed URL, trace ID hoặc free-text reason làm label. Chi tiết theo case được cất ở restricted evidence store.

### 33.3. PromQL truy theo outcome

~~~promql
sum by (component, export_type, outcome) (
  increase(data_export_decisions_total[1h])
)
~~~

~~~promql
sum by (sink_type, state) (
  export_copy_lifecycle{
    state=~"unknown|partial|failed"
  }
)
~~~

Các series trên là examples, không có nghĩa Prometheus tự biết copy retention. App/exporter phải generate accurate counts theo inventory/ledger; nếu exporter sai, dashboard đẹp cũng sai.

### 33.4. Monitoring khi không có dữ liệu

Một collector offline có thể khiến data_export_decisions_total biến mất hoặc đứng yên. Test **up/absent/last successful scan, expected job/sink enumeration và known-positive synthetic event**; không diễn giải “zero leaked fields” từ missing data.

### 33.5. KPI tính theo mẫu số có scope

Nếu 90/100 registered exports có schema contract thì coverage=90% trên registered set; không đại diện cả hệ nếu có legacy SQL exports/BI notebooks không inventory. Báo denominator, asOf, owner và unknown assets.

### 33.6. Gate quan trọng hơn average score

Một production export role đọc tenant khác hoặc một secret lộ trong log là critical, không được bù bằng nhiều success metrics. GO/NO-GO phải theo risk classification và approved decision authority.

## 34. Threat model tổng hợp log và export trước production

| Threat/failure | Cơ chế | Control/test cần có |
|---|---|---|
| Full BookingRequest trong INFO | toString serialization | Structured allowlisted logging |
| Exception ghi token | Message/stack trace | Safe reasonCode, secret scan |
| Gateway log URL có token | Query string | Proxy header/query scrubbing |
| Authorization header gửi APM | Instrumentation defaults | Attribute allowlist, mock receiver |
| MDC rò tenant giữa requests | Thread-local reuse | Cross-tenant async test |
| Metric label chứa customerRef | High cardinality | Enum labels and schema guard |
| SIEM cross-team raw access | Broad IAM | Role separation and audit |
| Audit overwrite | Same executor/admin | Integrity/SoD review |
| Debug log retention vô hạn | Mis-scoped policy | Per-sink lifecycle |
| Logger disabled làm audit mất | Overreact leak | Corrected content, preserve required audit |
| Raw SQL params in Hibernate logs | Driver/ORM config | Actual sink negative test |
| Unreviewed new APM exporter | Config drift | Change review, egress inventory |
| Export sends SELECT * | Convenient query | SQL aggregate/projection and privileges |
| Serialized Entity mới có secret | Schema evolution | Explicit DTO and JSON schema tests |
| Wrong tenant in export | Header/ID mapping | Trusted tenant and row-level tests |
| Role VIEW có BULK_EXPORT | RBAC too coarse | Separate operation policy |
| Async worker starts before approval | Authz too late | Gate before enqueue and execution |
| Download URL guessed/shared | Insufficient authz | Owner/recipient and URL capability controls |
| Presigned URL logged | Bearer secret in logs | Safe URL handling/short TTL |
| Old link still works after revoke | Token semantics | Provider-specific expiry/revoke tests |
| Bucket object public | IAM misconfiguration | Actual Get/List DENY tests |
| Old object version remains | Versioning/replication | Version-aware inventory |
| Multipart upload left after crash | Incomplete cleanup | Orphan reconciler |
| Backup restore reopens deleted export | Historical snapshot | Current lifecycle pre-reopen gate |
| Customer download saved to laptop | External copies | Scope-limited deletion claims |
| Vendor ACK as complete deletion | Overclaim | Per-sink evidence review |
| Unrestricted export volume | Resource exhaustion/exfiltration | Quotas, timeouts, alerts |
| CSV formula parsed by spreadsheet | Untrusted cell | Target-client formula tests |
| XLSX hidden sheet retains PII | Uninspected metadata | Workbook content audit |
| PDF black overlay retains text | Visual-only redaction | True redaction verification |
| ZIP contains path traversal | Untrusted filename | Safe path/manifest handling |
| Filename contains email | Metadata disclosure | Sanitized filenames |
| Export file from held record reused | Purpose confusion | Retention-only use restriction |
| Export not deleted after cancellation | Job lifecycle gap | Crash/cancel tests |
| BI cache holds raw rows | Hidden recipient | Source-to-sink map |
| Kafka export job DLQ contains payload | Retry handler | Minimal event schema |
| DLP sensor offline | Monitoring blind spot | Known-positive/health tests |
| Alert attachment contains raw row | Self-inflicted evidence leak | Safe metadata-only alerts |
| Data classification UNKNOWN auto-export | Fail-open | Review/block new fields |
| Cross-region log shipping unapproved | Egress/default region | Data transfer review |
| KMS admin can read raw exports | Overprivileged identity | Key and data-plane separation |
| Test uses real production CSV | Improper fixtures | Synthetic controlled test |
| RLS 404 interpreted erased | Wrong verifier | Positive control/scope evidence |
| Logs/exports encrypted but overshared | Misunderstood protection | Purpose/field/recipient minimization |
| One failing critical case hidden in 99 PASS | Composite score bias | Critical release veto |

### 34.1. Threat model bao gồm operator mistake

Rủi ro không chỉ từ attacker; engineer có thể bật TRACE trong lúc sự cố, DBA export all rows để hỗ trợ, QA chụp screenshot production hay BI analyst share link rộng. Guardrails giúp chống lỗi thiện chí lẫn lạm dụng.

### 34.2. Mối nguy riêng của log

Log cần hữu ích cho chẩn đoán nhưng dễ thu quá mức vì không biết trước sẽ cần gì. Thiết kế safe codes và restricted diagnostics per case, không truyền full input by default.

### 34.3. Mối nguy riêng của export

Export là hành động chủ động tạo asset; ngoài dữ liệu còn có malicious spreadsheet cells, file metadata, download token, object versions và recipient retention. Test không được chỉ nhìn SQL rows returned.

### 34.4. Evidence đầy đủ cần nhiều phương pháp

Một static scan/linter không thấy dynamic logger; một integration test không chứng minh vendor backups; một 403 không chứng minh bytes erased. Kết hợp source review, runtime tests, resource IAM checks, lifecycle verification và honest limitations.

## 35. Ma trận 100 ca kiểm thử “Đã bảo vệ log và export”

Các ca này dùng **synthetic customer data, fake tokens, isolated services, reviewed test policies, mock log/APM receivers, fake vendor và versioned test object bucket**. Không gửi marker ra external endpoint chưa được phê duyệt; không dùng real credentials hoặc production database dumps. Một kết quả PASS luôn phải gắn đúng actor/sink/method/phase/version.

| ID | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| T01 | Structured log chỉ chứa safe keys/values | PASS for tested schema |
| T02 | BookingRequest.toString() chứa fake email | Raw payload không đến sink |
| T03 | WARN log có fake phone ở free text | Sanitization FAIL nếu lộ |
| T04 | DEBUG/TRACE được bật trong production config | Review/break-glass gate |
| T05 | Exception message có fake auth token | Không ghi token ra app logs |
| T06 | SQL driver log bound customer email | Raw value blocked from sink |
| T07 | Hibernate/query debug bật sai profile | Config regression FAIL |
| T08 | JSON deserializer echo raw request body | Safe error handling required |
| T09 | Global exception mapper trả stack trace | Public response DENY |
| T10 | CorrelationRef trong log được phép theo policy | Scoped safe metadata PASS |
| T11 | MDC request tenant A sang request tenant B | No cross-request contamination |
| T12 | MDC chứa customer email | Key/value allowlist FAIL |
| T13 | User-Agent chứa fake sensitive marker | Gateway logging review |
| T14 | HTTP Authorization header được log | Critical secrets FAIL |
| T15 | Cookie/Set-Cookie được log | Secret/session leak FAIL |
| T16 | Signed export URL có token trong URI logs | Query masking FAIL |
| T17 | Gateway 4xx echo request query chứa email | Response/log FAIL |
| T18 | WAF sample payload chứa fake contact | WAF vendor handling review |
| T19 | CDN cache raw export cho unrelated role | Cache/tenant isolation FAIL |
| T20 | HTTP wire logger gửi body tới log SaaS | Data recipient FAIL |
| T21 | APM span có URL query chứa token | Attribute sanitization FAIL |
| T22 | APM baggage chứa fake customerRef | Context allowlist FAIL |
| T23 | Trace sampled 1% nhưng sampled event chứa PII | Still FAIL |
| T24 | APM exporter mock thấy raw fake marker | Outbound payload FAIL |
| T25 | SQL statement trace có bound phone value | DB trace policy FAIL |
| T26 | Prometheus label là customer email | Cardinality/privacy FAIL |
| T27 | Metric label là controlled reasonCode | PASS if value is safe |
| T28 | SIEM indexing truy được raw secret | SIEM data access/leak review |
| T29 | Audit event chứa full customer payload | Evidence minimization FAIL |
| T30 | Audit actor có thể tự xóa historical entries | Integrity/SoD FAIL |
| T31 | Log data class không có owner/retention | Governance REVIEW |
| T32 | Log rotation tạo compressed file chưa inventory | Copy lifecycle PARTIAL |
| T33 | Log shipper buffer còn after local delete | Per-sink verification required |
| T34 | App audit retained nhưng debug log expired | Separate schedule behavior |
| T35 | Legal hold được áp cho audit events | Preserve in exact scope |
| T36 | Hold release không có authority | No auto purge |
| T37 | Cloud log vendor region thay đổi | Transfer approval required |
| T38 | Log collector offline và dashboard báo 0 leaks | UNKNOWN, not safe |
| T39 | Alert đính nguyên DLP matching secret | Self-leak FAIL |
| T40 | CI build log ghi fake credential từ test | Artifact scanner FAIL |
| T41 | Export request thiếu approved purpose | DENY before job enqueue |
| T42 | Request client tự khai recipient=legal | Verify authority, otherwise DENY |
| T43 | Export contract expired | DENY |
| T44 | Classification UNKNOWN của new field | BLOCK/REVIEW |
| T45 | Empty field projection fallback SELECT * | Contract FAIL |
| T46 | API trả full BookingEntity | DTO schema FAIL |
| T47 | Aggregate report thiếu correct tenant filter | Tenant scope FAIL |
| T48 | Tenant A user đọc booking B (positive B fixture tồn tại) | DENY |
| T49 | Direct database role có SELECT raw dù API DENY | Defense-in-depth FAIL |
| T50 | Support VIEW role tải all-tenant CSV | Separate export authorization FAIL |
| T51 | Approved monthly aggregate đúng fields | PASS for tested output |
| T52 | Aggregate count=1 không review inference | Privacy method REVIEW |
| T53 | Source query sai timezone | Accuracy/cutoff FAIL |
| T54 | NULL status bị tính completed sai | Correctness regression |
| T55 | New sensitive field tự xuất qua mapper | Schema drift FAIL |
| T56 | Nested JSON có customer_private_notes | Recursive output schema FAIL |
| T57 | Raw support note xuất vì client chỉ cần counts | Necessity FAIL |
| T58 | Download endpoint không kiểm recipient ownership | Authorization FAIL |
| T59 | Presigned URL bị copy cho tenant B còn hiệu lực | Capability risk review |
| T60 | At exact policy expiry download still succeeds | Expiry FAIL |
| T61 | Grant revoked nhưng active object session còn | Provider session status REVIEW |
| T62 | Public bucket/object ACL cho report nhạy cảm | Critical IAM FAIL |
| T63 | KMS principal decrypts unrelated export objects | Least-privilege FAIL |
| T64 | Object key/filename chứa customer email | Metadata minimization FAIL |
| T65 | Signed URL nằm trong application logs | Secret capability FAIL |
| T66 | CSV cell bắt đầu bằng = formula-like string | Treated as data/text |
| T67 | CSV cell có leading whitespace + formula | Neutralization client test |
| T68 | CSV quoted field có newline/comma/quote | Correct parsing and no formula |
| T69 | Spreadsheet client auto-type làm mất leading zeros | Fidelity FAIL |
| T70 | XLSX text cell bị ghi là formula | Workbook safety FAIL |
| T71 | XLSX hidden sheet chứa raw customer list | Content inventory FAIL |
| T72 | PDF black overlay vẫn có text layer | Redaction FAIL |
| T73 | PDF attachment/metadata còn fake marker | Redaction completeness FAIL |
| T74 | ZIP export member filename có traversal | Safe archive handling FAIL |
| T75 | ZIP file chứa extra unapproved attachment | Manifest/field allowlist FAIL |
| T76 | Export job bị cancel để lại temp CSV | Orphan cleanup FAIL |
| T77 | Worker crash sau multipart upload | Reconciler discovers parts |
| T78 | Retry duplicate job tạo duplicate output object | Idempotency control |
| T79 | Job status GENERATED bị hiển thị VERIFIED_ERASED | Status semantics FAIL |
| T80 | Expire link nhưng actual file vẫn còn hợp lệ trong backup | Separate states recorded |
| T81 | Versioned bucket current GET 404, old versions còn | PARTIAL not all erased |
| T82 | Cross-region replication copy ngoài inventory | Discovery gap |
| T83 | Object Lock hold cấm xóa | Preservation respected |
| T84 | Backup restore hồi sinh expired export access | Pre-reopen gate blocks |
| T85 | Browser đã download report và lưu local copy | No global server erasure claim |
| T86 | Email attachment raw export được forward | Recipient/share handling review |
| T87 | Kafka export job DLQ chứa full raw body | Safe retry envelope FAIL |
| T88 | Vendor API trả HTTP 202 deletion ACK | ACK_ONLY, not verified |
| T89 | Vendor subprocessor/backup status không biết | UNKNOWN with owner |
| T90 | DLP blocks unapproved raw export | Block event without raw alert values |
| T91 | Một critical secret leak trong 99 PASS tests | GO/NO-GO BLOCK |
| T92 | Application logs sạch nhưng gateway logs chứa token | End-to-end FAIL |
| T93 | API 403 vì fixture tenant B không tồn tại | Positive control missing |
| T94 | Exporter metrics missing nhưng biểu đồ 0 | UNKNOWN |
| T95 | Source record đã deleted nhưng BI report vẫn raw | Lineage/disposition backlog |
| T96 | Consent/purpose revoked giữa job và download | Recheck applicable current policy |
| T97 | User dùng presigned URL sau app logout | Provider-specific access test |
| T98 | Audit/verifier tự sửa decision result | Integrity/reviewer SoD FAIL |
| T99 | Source và target output schema đúng, client cache unknown | PASS scoped; overall PARTIAL |
| T100 | All local checks PASS, vendor/backups chưa kiểm | Overall PARTIAL_WITH_OWNER |

### 35.1. Nhóm kiểm thử

- **T01–T10:** Application logs, SQL exception và safe log schema.
- **T11–T20:** MDC, gateway/proxy/WAF, headers và signed URLs.
- **T21–T30:** APM, traces, metrics, audit integrity.
- **T31–T40:** Log retention, holds, vendor/SIEM, sensor health, CI.
- **T41–T50:** Export contract, purpose, classification, DTO, tenant và DB bypass.
- **T51–T60:** Aggregate accuracy, inferred privacy, ownership/download/expiry.
- **T61–T70:** IAM/KMS/object metadata, CSV formula, spreadsheet parsing.
- **T71–T80:** XLSX/PDF/ZIP và async export failure/copy lifecycle.
- **T81–T90:** Object versions, backups, clients, broker, vendor, DLP.
- **T91–T100:** High-risk gates, false PASS, re-check and scope limitations.

### 35.2. Coverage phải theo trust boundary

Không báo 100/100 tests = full production compliance nếu chưa kiểm gateway, reverse proxy, log shipper, SIEM vendor, mobile download, email, historical object versions hoặc external backups. Report coverage theo **known actors × fields × operations × sinks × environments × versions**.

### 35.3. Positive controls và negative controls

- Seed synthetic tenant A/B và fake sensitive field để kiểm cả presence và DENY.
- Trigger known-sensitive mock marker để chứng minh scanner hoạt động.
- Trigger expected allowed aggregate để bảo đảm safe path không bị phá.
- Verify actual SQL grants, object IAM, sessions/tokens/URL semantics.
- Confirm denial không chỉ do network outage/404/missing fixture.
- Không đưa fake marker có real credential vào vendor external endpoints.

### 35.4. Contract tests không thay manual/threat review

True redaction PDF, CSV client formula parsing, inference groups, policy approval và historical copy retention có thể cần tool-specific verification và chuyên môn liên quan. QA phải nêu phiên bản target client, dataset, mock/real environment và limitations.

### 35.5. Critical issue có quyền phủ quyết

Một case high-severity cross-tenant raw download hoặc secret leaked to logs có thể block release dù các ca còn lại PASS. Ngoại lệ rủi ro chỉ hợp lệ khi đúng authority đã phê duyệt và evidence/compensating controls được ghi.

## 36. Runbook xử lý sự cố log/export production

Mục đích runbook là **contain → scope → preserve authorized evidence → identify copies/recipients → correct source behavior → verify controls → report limitations and owners**, không bịa compliance status hoặc xóa dữ liệu đang chịu legal hold.

### 36.1. Runbook A — Application log ghi token/customer PII

1. Hạn tiếp diễn raw logging theo incident/change authority, không tự tắt mandatory audit.
2. Xác định component, log schema, data fields, classification, affected actors.
3. Không copy token/PII vào ticket/chat mới để triage.
4. Kiểm app local logs, shipper buffers, SIEM/APM, cloud vendor, alerts/CI.
5. Nếu credential thực lộ, kích hoạt revoke/rotate theo secret owner.
6. Sửa field/value allowlist, exception mapper, HTTP wire logging và MDC.
7. Kiểm current log output qua isolated synthetic fake markers.
8. Rà historical copies theo retention, holds, vendor controls.
9. Xác minh access to logs và monitoring collector health.
10. Report exact observed paths, possible copies, open UNKNOWN sinks và owners.

### 36.2. Runbook B — Gateway/APM ghi Authorization header hoặc signed URL

1. Xác định gateway, proxy, CDN, tracing, log subscription receivers.
2. Contain header/query capture tại source theo approved authority.
3. Kiểm URL/token lifetime và actual potential misuse windows.
4. Revoke/rotate exposed capability/credential khi phù hợp.
5. Không log thêm raw request headers để “chứng minh”.
6. Thiết kế safe route/query/header keys allowlist.
7. Kiểm SDK/agent version có tự động thu headers/URL hay không.
8. Test mock receiver xem actual outbound spans/logs bằng synthetic values.
9. Rà vendor log/archive backups với copy statuses.
10. Ghi limitations và không tuyên bố all old copies gone.

### 36.3. Runbook C — Tenant A tải được raw export của tenant B

1. Chặn/hạn affected download path theo incident authority.
2. Xác định actual vs potential access bằng safe audit references.
3. Review tenantRef, export ownership, document ACL, signed URL scope.
4. Không tải full cross-tenant file sang personal workstation.
5. Kiểm object versions, caches/CDN, email attachments, API responses.
6. Sửa trusted tenant binding, owner/recipient checks và DB row restrictions.
7. Test A/B fixtures với positive authorized B read và negative A→B.
8. Review other exports generated with same policy/script.
9. Thu hồi valid links/sessions theo provider semantics.
10. Báo severity, affected data class, known/unknown copies, independent review.

### 36.4. Runbook D — Download link đã hết hạn nhưng còn hoạt động

1. Xác định signed URL/provider credential/expiry semantics.
2. Kiểm clock skew, session/token caching, CDN, app authorization recheck.
3. Hạn affected delivery route nếu nguy cơ cao.
4. Phân biệt expiry of link với physical object retention.
5. Revoke signer privileges/object access theo approved method nếu cần.
6. Thiết kế fresh authz per download hoặc bounded presigned URL strategy.
7. Test before/at/after expiry với fake object và correct principals.
8. Rà leaked URLs trong logs/tickets/referrer.
9. Verify active sessions và old links, ghi provider limitations.
10. Closure chỉ khi scope đã kiểm; client downloads unknown vẫn UNKNOWN.

### 36.5. Runbook E — CSV/XLSX export có formula injection

1. Hạn phát hành tệp bị ảnh hưởng và cảnh báo approved recipients theo policy.
2. Xác định untrusted fields, parser/target spreadsheet clients và types.
3. Không mở file production trên workstation không được phép để thử công thức.
4. Kiểm CSV quoting vs formula neutralization, XLSX cell types và external links.
5. Thiết kế field minimization, safe text encoding/client-specific strategy.
6. Test formula-like synthetic strings, whitespace/control prefixes, quote/newlines.
7. Review output schema, filenames, hidden sheets và metadata.
8. Rebuild affected exports theo approved workflow, không nhân raw rows.
9. Phân biệt files đã tải xuống và historical copies.
10. Ghi test client versions, limitations và verified distribution channels.

### 36.6. Runbook F — PDF export che đen nhưng còn text layer

1. Hạn phát hành/đường tải file sai theo authority.
2. Xác định PDF generator, OCR layers, annotations, metadata, attachments.
3. Phân biệt visual mask và true redaction.
4. Sử dụng approved redaction process để loại thật nội dung cấm.
5. Test synthetic PDF bằng text extraction/metadata inspection.
6. Kiểm thumbnail, preview, search indexing, old PDF versions.
7. Rà recipients đã nhận file cũ và vendor caches.
8. Xem record retention/hold trước disposal.
9. Cập nhật regression tests cho tương lai.
10. Báo verified current release và old copies unknown nếu thiếu proof.

### 36.7. Runbook G — Export job cancel/crash để lại tệp tạm

1. Xác định jobRef/phase/temp location/owner và failed-state policy.
2. Hạn public/unrelated access vào staging theo authority.
3. Xác định file completeness, data class, object versions, multipart parts.
4. Không copy raw temp CSV để debug.
5. Kiểm cleanup finally, worker termination, retry/idempotency, orphan sweeper.
6. Dùng conditional scoped cleanup, tránh xóa held record hoặc unrelated jobs.
7. Test synthetic crash/cancel/retry và orphan reconciliation.
8. Kiểm SIEM/APM logs không chứa full failed output.
9. Thu per-sink evidence về temp/current/old versions.
10. Ghi PARTIAL/UNKNOWN cho buckets/backup chưa kiểm.

### 36.8. Runbook H — Vendor/SIEM nhận log/export raw nhiều hơn hợp đồng

1. Kiểm current purpose, data categories, recipient/subprocessor/region.
2. Hạn further unauthorized egress đúng incident authority.
3. Đối chiếu actual payload với approved schema/log attribute allowlist.
4. Không tải vendor dataset thêm để làm evidence ngoài approval.
5. Sửa source export/log shipper/projection/egress controls.
6. Tạo contracted minimized replacement output.
7. Gửi restrict/delete/return request theo vendor agreement và legal hold.
8. Phân biệt API ACK, active data deletion, historical backups.
9. Test outbound mock receiver với synthetic fields.
10. Báo recipients verified/unknown, vendor owner và review date.

### 36.9. Runbook I — Backup restore làm xuất hiện export đã hết hạn

1. Cách ly restored environment trước business API/notifications.
2. Lấy current export/access/retention/hold/deletion ledger.
3. Apply current restrictions, tombstones, expired token/recipient policies.
4. Ngăn old worker jobs/Kafka DLQ replay tạo link/file mới.
5. Test synthetic v19 expired export vs current v22 restricted state.
6. Review cached URLs, object versions, CDN, BI and vendor copies.
7. Không purge approved DR backup nếu đang cần retention/legal hold.
8. Verify negative download for unauthorized/current expired actors.
9. Reopen traffic/consumers chỉ sau approved verification.
10. Report actual copies and restore constraints per sink.

### 36.10. Runbook J — Dashboard báo mọi log/export an toàn khi collector offline

1. Kiểm expected log shipper, gateway, APM, SIEM, export inventory.
2. Xem last healthy scan/heartbeat và các series đang missing.
3. Đổi status thành UNKNOWN/PARTIAL, không dùng 0 findings = PASS.
4. Run synthetic known-positive fake token/forbidden-field probe in isolation.
5. Không bật raw payload production logging để bổ sung signal.
6. Sửa collector/sampling/routing và verify outbound safe event.
7. Reconcile blind window access/egress with approved safe metadata.
8. Ưu tiên review high-risk export/third-party sinks.
9. Gán owner/deadline cho missing coverage.
10. Update release gate/alerts để sensor outage không silently green.

### 36.11. Mẫu báo cáo kết luận runbook

> Đã phát hiện API export cho phép tenant reporter tải file chứa contact fields ngoài contract. Luồng tạo và tải bị hạn, backend chuyển sang approved aggregate DTO, SQL raw-table grants đã được kiểm với test principal, và synthetic tenant A/B negative tests PASS. Bản raw lịch sử trên object old versions và vendor backup chưa được xác minh đầy đủ; các nơi này ở trạng thái **PARTIAL/UNKNOWN có owner**, không có cơ sở kết luận tất cả dữ liệu đã bị xóa vật lý. Việc quyết định nghĩa vụ tiếp theo thuộc Data Owner, Privacy/Legal, Security và custodians theo charter.

## 37. Case study production: booking API đa tenant có log và export an toàn

### 37.1. Kiến trúc và yêu cầu

Giả định một tổ chức đưa hệ đặt lịch lên production, gồm:
- Spring Boot Booking API và Admin/Reporting API.
- PostgreSQL primary/read replica, Redis và Kafka outbox/retry/DLQ.
- Nginx/API Gateway, central structured logging và third-party APM.
- Object storage versioned bucket cho CSV/XLSX/PDF exports.
- KMS, secrets manager, identity provider/OIDC.
- BI vendor, notification SaaS, backup và DR.
- Hai synthetic tenants: tenant-test-a và tenant-test-b.

Business requests: **tenant analyst xem tổng booking đã hoàn tất theo tháng/trung tâm**; support agent xem trạng thái/địa chỉ liên hệ đã che khi đủ purpose; compliance auditor xem metadata xuất file. Không actor nào tự mặc định được tải all customers hoặc đọc notes/payment secrets.

### 37.2. Checklist trước khi bắt đầu

| Kiểm soát | Owner minh họa | Evidence kỳ vọng |
|---|---|---|
| Data fields/classification | Data Owner + Security | Reviewed data catalog |
| Business purpose/recipients | Data Owner + Privacy | Approved export contract |
| Safe log schema | Application Owner | Actual sink structured event |
| Gateway/APM redaction | Platform/Security | Mock receiver negative tests |
| SQL projection/tenant RLS | DBA/Application | Actual-role integration test |
| CSV/PDF/XLSX safety | Reporting Owner/QA | Generated file tests |
| Download authz/expiry | Application/Security | Before/after expiry, role tests |
| S3/object version lifecycle | Platform/Records | Version inventory and status |
| Vendor access/retention | Vendor/Privacy/Legal | Agreement + scoped evidence |
| Restore protection | Platform/Records | Isolated restore rehearsal |
| Independent go/no-go | Release authority | Risk review with limitations |

### 37.3. Data map và chính sách phân loại

~~~text
booking_ref: synthetic-book-017
tenant_ref: tenant-test-a
class: CUSTOMER_PERSONAL
source_status: COMPLETED
contact: fake-contact@example.invalid
support_note: synthetic-sensitive-note
payment_secret: inert-noncredential-marker
approved_report_output:
  - month_bucket
  - center_code
  - completed_count
not_in_report:
  - booking_ref
  - tenant_ref (used for trusted server filter)
  - contact
  - support_note
  - payment_secret
logging_output:
  - action_code
  - outcome_code
  - reason_code
  - safe_correlation_ref
~~~

Synthetic marker không được là credential thật hoặc trùng dữ liệu production. RecordRef/correlationRef vẫn cần review linkability.

### 37.4. Hai luồng dữ liệu đối lập

~~~mermaid
flowchart TD
    A["Synthetic booking records"] --> B["Spring Boot API"]
    B --> C{"Purpose-specific data output contract?"}
    C -- "No: anti-pattern" --> D["Full Entity -> raw CSV / raw logs"]
    D --> E["APM / SIEM / BI / object versions"]
    E --> F["Overcollection and unmanaged copies"]
    C -- "Yes" --> G["Trusted tenant + field projection"]
    G --> H["Approved aggregate at source"]
    H --> I["Private export object"]
    I --> J["Download after current authz"]
    B --> K["Safe structured logging"]
    K --> L["SIEM/APM minimal events"]
    M["Versioned policy, holds, recipient and retention"] --> C
    N["Independent synthetic tests and evidence"] --> J
    N --> L
~~~

### 37.5. Tình huống 1 — INFO log vô tình chứa toàn request

Developer thêm log.info("request={}", BookingRequest) trong lúc debug, request.toString() có fake email/phone/notes. App log shipper đưa event sang SIEM và APM. Corrective actions:
1. Bỏ raw object logging.
2. Dùng reason/action/status controlled codes.
3. Sanitize exception/HTTP log config và MDC.
4. Test actual sink receiver với fake PII/token markers.
5. Review historical log copies/receivers/retention per owner.
6. Giữ security audit cần thiết theo policy, không xóa indiscriminately.

**Evidence**: fake marker absent trong tested app/gateway/APM event path, log schema version PASS, historical copies PARTIAL nếu chưa kiểm provider backups.

### 37.6. Tình huống 2 — Tenant A download CSV tenant B

Download endpoint dùng jobRef khó đoán nhưng không check tenant ownership và current recipient. Một user A có link B có thể tải report. Corrective:
1. Authorize create và download separately.
2. Check actor, tenant, job ownership, current policy, expiry.
3. Hạn direct object IAM và signed URL scope.
4. Test positive B fixture, unauthorized A→B DENY.
5. Kiểm cached/downloaded copies/vended URLs đã cấp.

**Evidence**: synthetic B fixture thật có tồn tại theo authorized verifier, A denied qua app and object delivery path. Không gọi 404 do không seed B là PASS.

### 37.7. Tình huống 3 — CSV cell là công thức

Một field free-text từ source có synthetic cell "=1+1". CSV correctly quoted nhưng khi mở bằng spreadsheet được diễn giải thành formula. Corrective:
1. Field omission nếu report không cần free-text.
2. Nếu cần, approved text serialization strategy theo supported clients.
3. Test leading whitespace/TAB/CR, quotes, delimiter, newline và round trip.
4. Check XLSX cell typing/external links khi dùng workbook.
5. Không chỉ so generated CSV text mà cần target-client verification.

**Evidence**: test fixtures và target client versions ghi trong test report; no arbitrary external formula execution.

### 37.8. Tình huống 4 — Download link hết hạn nhưng object còn

App DB đánh job EXPIRED, nhưng signed URL có longer TTL và object vẫn đọc được bằng bearer link. Corrective:
1. Align short-lived token/object access với approved download window.
2. Recheck current policy hoặc dùng controlled proxy khi appropriate.
3. Test before/at/after expiry và provider token semantics.
4. Phân biệt access expired với bytes disposed.
5. Inventory old versions, backup, browser/client downloads.

**Evidence**: expired link cannot access in tested environment, object lifecycle tracked separately; downloaded client copies UNKNOWN nếu ngoài quyền quan sát.

### 37.9. Tình huống 5 — Log/CSV export vẫn còn ở vendor

SaaS logging nhận full HTTP header vì APM agent. BI vendor nhận extra fields trong report cũ. App fix không xóa historical vendor storage/backup. Corrective:
1. Inspect vendor data contract, region/subprocessors, logging policy.
2. Stop unnecessary source egress; restrict vendor access.
3. Request scoped correction/deletion/retention handling.
4. Distinguish ACKNOWLEDGED and VERIFIED_FOR_SCOPE.
5. Assign owner for historical backups/unknowns.

**Evidence**: new synthetic outbound payload minimized, vendor current processing acknowledged; historical backups PARTIAL/UNKNOWN if not verified.

### 37.10. Tình huống 6 — Worker crash và duplicate raw objects

Export worker crash sau multipart upload rồi queue redrive tạo second object. Job record only points to second; first becomes orphan. Corrective:
1. Idempotent jobRef/object key strategy.
2. Record every staging/part/older version in inventory.
3. Use transaction/outbox and orphan reconciler.
4. Test failure, cancellation, restart and cleanup.
5. Respect legal hold and approved archive retention.
6. Keep per-copy evidence rather than a single success boolean.

### 37.11. Tình huống 7 — Restore hồi sinh file đã bị restrict

An old backup chứa raw CSV và expired bearer link metadata. Restore vào production rồi mở API, cho phép user tải file cũ. Corrective: isolated restore, current deletion/hold/authorization ledger reconciliation, safe negative access probes, no consumers until PASS. **Backup retention** vẫn có thể hợp lệ, nhưng restored business use cần current controls.

### 37.12. Tình huống 8 — “Không có lỗi” vì exporter mất kết nối

Dashboard Prometheus cho “0 raw leaks” nhưng log collector/scan job stopped. Corrective: expected-source heartbeat, scan freshness, synthetic known-positive event, absent series alert. Không được đánh release PASS khi high-risk sink thiếu visibility.

### 37.13. Sequence phát hành có kiểm soát

~~~mermaid
sequenceDiagram
    participant D as Data Owner
    participant S as Security/Privacy
    participant A as Booking API
    participant W as Export Worker
    participant O as Object Storage
    participant V as Independent QA
    participant R as Recipient

    D->>S: Approve report purpose and allowed fields
    S->>A: Versioned policy and audit requirements
    R->>A: Request tenant aggregate
    A->>A: Authenticate and authorize before enqueue
    A->>W: Scope-bound export jobRef
    W->>W: Revalidate tenant/purpose/fields
    W->>O: Private encrypted minimal file
    W->>V: Safe schema/job/copy evidence
    V->>V: Test API, CSV, IAM and log receivers
    V-->>A: PASS for tested scope
    R->>A: Request download
    A->>A: Recheck current recipient and expiry
    A->>R: Controlled file delivery
    O->>O: Retention/version-aware lifecycle
    O-->>V: Per-sink disposition evidence or unknown
~~~

### 37.14. Synthetic acceptance report

~~~json
{
  "exerciseRef": "booking-log-export-synthetic-production-gate",
  "environment": "isolated-integration",
  "approvedContractRef": "BOOKING_MONTHLY_AGGREGATE_V2",
  "logSchema": "SAFE_APP_LOG_SCHEMA_V2",
  "gatewayHeaderRedaction": "PASS_FOR_TESTED_HEADERS",
  "apmOutboundMarkerTest": "PASS_FOR_TESTED_RECEIVER",
  "secretLeakTest": "PASS_WITH_FAKE_CREDENTIALS",
  "tenantAOwnReport": "ALLOWED",
  "tenantACrossTenantB": "DENIED_WITH_POSITIVE_FIXTURE",
  "rawColumnProjection": "DENIED_FOR_TESTED_EXPORT_TYPE",
  "csvFormulaCells": "PASS_FOR_SUPPORTED_TEST_CLIENTS",
  "signedUrlExpiry": "DENIED_AT_CUTOFF_IN_TEST",
  "stagingCrashCleanup": "PASS_FOR_INJECTED_FAULTS",
  "currentObjectLifecycle": "VERIFIED_FOR_TEST_SCOPE",
  "olderObjectVersions": "RETENTION_PENDING",
  "apmVendorBackups": "UNKNOWN",
  "browserDownloadedCopies": "NOT_ASSESSED",
  "overall": "PARTIAL_WITH_OWNER_REVIEW",
  "rawPersonalContentInEvidence": false,
  "limitations": [
    "No real production customer records used",
    "No statement of universal physical erasure",
    "Vendor and end-user device copies require separate process"
  ]
}
~~~

### 37.15. Bài học

**Đã bảo vệ log và export** không chỉ là viết vài filter hay ẩn Download button. Đó là một hệ thống nhất quán: **data contract + least-privilege resources + safe logging at every source + per-request export authorization + secure artifact lifecycle + actual synthetic negative tests + honest per-sink evidence**. Một báo cáo có OUTCOME=PARTIAL có thể chính xác và hữu ích hơn “GO all safe” khi provider/client backups không kiểm được.

## 38. Năm mươi sai lầm phổ biến về log và export trước production

1. **Coi production log level=INFO tự bảo đảm không có PII.**
2. **Ghi nguyên request/response/Entity vào log cho tiện debug.**
3. **Cho rằng ERROR stack trace luôn an toàn hơn DEBUG.**
4. **Không kiểm SQL literal/bound-parameter logging trong ORM/driver.**
5. **Để gateway/proxy log full query string có token/email.**
6. **Cho HTTP interceptor in Authorization, Cookie hoặc API key.**
7. **Để APM agent tự thêm attributes/baggage chưa được duyệt.**
8. **Tin trace sampling 1% nghĩa PII không bị lộ.**
9. **Ghi email, customerRef, IP hoặc signed URL vào metric labels.**
10. **Dùng MDC global không cleanup, rò tenant giữa async requests.**
11. **Gom debug và security audit vào một retention policy duy nhất.**
12. **Tắt audit bảo mật thay vì sửa nội dung log bị lộ.**
13. **Cho app executor sửa/xóa độc lập chính audit của mình.**
14. **Ghi raw DLP matched secret vào general alert/ticket.**
15. **Coi log rotate là mọi vendor/backup copies đã xóa.**
16. **Chỉ quét local app log, bỏ qua gateway/shipper/SIEM/APM.**
17. **Gắn raw contact vào correlation ID hoặc log filename.**
18. **Giữ debug logs vô thời hạn “để dự phòng”.**
19. **Cho rằng data encrypted và TLS là đủ, dù chia sẻ thừa.**
20. **Không có data owner và classification cho log sinks.**
21. **Cho mọi role VIEW khả năng tải raw CSV toàn tenant.**
22. **Chỉ ẩn nút Download ở frontend, backend vẫn cho gọi API.**
23. **Dùng SELECT * rồi để CSV writer bỏ cột không cần.**
24. **Trả List<BookingEntity> và tự expose field mới qua serializer.**
25. **Không kiểm nested JSON, hidden sheets và PDF metadata.**
26. **Dùng client tenantId/purpose string làm authorization authority.**
27. **Không phân quyền riêng CREATE_EXPORT và DOWNLOAD_EXPORT.**
28. **Cho phép job ghi file raw trước khi kiểm export approval.**
29. **Không recheck policy ở execution/download khi grant thay đổi.**
30. **Giả định UUID/jobRef khó đoán tự thay ownership checks.**
31. **Dùng presigned URL quá lâu hoặc in nó vào log.**
32. **Revoke app role rồi nghĩ old signed URL tự hết hiệu lực.**
33. **Gọi current object 404 là đã xóa cả old versions.**
34. **Không kiểm multipart uploads sau crash/cancel/retry.**
35. **Giữ staging CSV/Parquet ở shared bucket hoặc laptop cá nhân.**
36. **Không có limits cho export size, jobs, rate và memory.**
37. **Quên CSV formula injection vì đã escape quote/comma đúng.**
38. **Dùng prefix single quote làm giải pháp phổ quát không test client.**
39. **Phủ đen PDF bằng hình vẽ và bỏ quên text layer/OCR.**
40. **Xuất ZIP không kiểm path traversal, contents và metadata.**
41. **Cấp export worker KMS decrypt-all/unrestricted object list.**
42. **Gửi file encrypted cùng password qua một kênh không kiểm soát.**
43. **Cho AI/logging vendor nhận raw dữ liệu vì “chỉ tóm tắt”.**
44. **Coi vendor HTTP 202/ACK là proof all copies deleted.**
45. **Restore backup cũ rồi mở download trước current ledger check.**
46. **Xóa log/backup đang legal hold để đạt retention KPI.**
47. **Dùng production PII/secrets làm test marker và CI fixtures.**
48. **Test cross-tenant DENY trên record không tồn tại rồi báo PASS.**
49. **Coi 0 violations nghĩa an toàn dù collector không hoạt động.**
50. **Báo “đã bảo vệ toàn bộ log/export” dù vendor/client copies UNKNOWN.**

### 38.1. Sai lầm thiết kế thường là giải quyết ở lớp quá muộn

Nếu ứng dụng xuất full DTO rồi chỉ mask field tại BI dashboard, dữ liệu đã rời nguồn. Nếu gateway log full Authorization rồi SIEM cố regex replace, upstream buffers/secondary sink có thể đã nhận. Ưu tiên **source-level projection/omission** và test actual egress, thay vì phụ thuộc một filter cuối.

### 38.2. Sai lầm governance là không phân biệt các quyết định

- **May log** khác **may view logs**.
- **May view record** khác **may export record**.
- **May create export** khác **may download/share it**.
- **May keep under hold** khác **may process for other purpose**.
- **Link expired** khác **copy destroyed**.
- **Received ACK** khác **verified for scope**.

Những khác biệt này phải thành security policy, state machine và negative tests, không chỉ hướng dẫn nhân viên.

### 38.3. Sai lầm kiểm thử là quá tin vào PASS

Một test unit fake Clock có thể PASS nhưng actual CDN giữ signed URL; CSV text parser PASS nhưng Excel diễn giải formula; local log sạch nhưng APM agent gửi raw headers. Acceptance gồm **source code, real role/data plane, sink integration, failure modes và scope limitations**.

## 39. Hai mươi lăm bài tập thực hành checklist production

**Bối cảnh:** Booking API Spring Boot có PostgreSQL, Kafka, Redis, reverse proxy, APM/SIEM, object storage versioning, CSV/XLSX/PDF exports, KMS, backup và SaaS. Dùng dữ liệu synthetic, isolated/test roles; không thử production secrets, xóa held backups hoặc gọi endpoint ngoại bộ chưa approved.

### Bài tập 1 — Log/export inventory

Lập data map từ BookingRequest qua app logger/gateway/APM/SIEM, export worker, object storage, download, browser, vendor và backup. Với mỗi asset ghi owner, class, purpose, recipient, retention và unknown copies.

### Bài tập 2 — Safe log schema

Thiết kế structured event cho createBooking validation; chỉ chọn eventType, actionCode, outcomeCode, reasonCode, safeCorrelationRef và policyVersion. Nêu fields nào cần loại ở source và vì sao.

### Bài tập 3 — Logger code review

Sửa fake request.toString() logging thành safe enums. Viết test marker cho email, phone, authToken và supportNotes; kiểm actual formatted log, không chỉ logger call.

### Bài tập 4 — Exception safety

Tạo synthetic invalid SQL/JSON payload chứa fake sensitive marker. Kiểm API 4xx/5xx, application log và SQL logging không echo raw marker; giữ errorCode hữu ích.

### Bài tập 5 — Gateway headers/query

Cấu hình mock gateway/access-log pipeline chỉ log headers cần thiết, không ghi Authorization/Cookie hoặc signed URL query. Test encoded URLs, 4xx/5xx và redirect.

### Bài tập 6 — MDC và async context

Hai concurrent requests tenant A/B chạy thread pool/Reactor. Test không leak MDC giữa requests, capture cleared và only approved context keys.

### Bài tập 7 — APM mock receiver

Dùng synthetic fake contact và token trong request, intercept outgoing span attributes/baggage/exception logs qua mock APM collector. Chứng minh outbound không mang raw marker, ghi agent config version.

### Bài tập 8 — Audit integrity

Thiết kế security export audit event metadata-only; phân quyền app writer, reader, auditor và log administrator theo SoD. Kiểm executor không được sửa historical decision tùy ý.

### Bài tập 9 — Retention log classes

Tạo schedule test-only riêng debug, app, access audit, APM, CI và vendor logs. Mô phỏng expired/held/unknown policies; không xóa held evidence và không giữ debug vô hạn.

### Bài tập 10 — Purpose-specific export DTO

Thay raw BookingEntity CSV bằng BookingMonthlySummary DTO. Viết output allowlist và integration test new source field không tự xuất.

### Bài tập 11 — SQL projection và RLS

Seed synthetic tenants A/B. Thiết kế restricted aggregate query và actual source role không có raw-table read. Test direct SELECT bypass, SECURITY DEFINER/view/RLS caveats.

### Bài tập 12 — Role and recipient authorization

Xây ALLOW/DENY matrix cho customer, tenant analyst, support, DBA, export worker và vendor. Phân biệt CREATE_EXPORT, DOWNLOAD và SHARE_VENDOR; test cross-tenant role.

### Bài tập 13 — Java/JUnit access evaluator

Mở rộng ví dụ ở mục 31–32: wrong recipient, unknown classification, unapproved grant, alternate policy version, validFrom/expiresAt và raw bulk; nêu giới hạn với real IAM.

### Bài tập 14 — CSV formula injection

Với fake strings bắt đầu =, +, -, @, whitespace, TAB, CR, quote/newline, viết exporter dùng approved text encoding/type strategy. Kiểm trên target spreadsheet clients và round-trip correctness.

### Bài tập 15 — XLSX/PDF safety

Tạo synthetic XLSX/PDF có hidden sheet, formula-like text, fake secret metadata và overlay redaction. Viết tests xác nhận true removal, text layer, attachments, cell types và external links.

### Bài tập 16 — ZIP packaging

Tạo synthetic ZIP export có filenames/path traversal attempts, duplicate entries và extra files. Viết manifest allowlist, filename sanitation và resource limits; không thử archive bomb trên production.

### Bài tập 17 — Secure download links

Thiết kế upload/download flow cho private object. Test own-tenant ALLOW, other-tenant DENY, expired link cutoff, role revoke/token session semantics và filename safety.

### Bài tập 18 — Object version lifecycle

Trong isolated versioned bucket, tạo old/new synthetic report, delete current key và kiểm old versions, incomplete multipart uploads, replication/backups assumptions. Viết per-sink evidence report.

### Bài tập 19 — Async export failure modes

Mô phỏng worker crash, cancel, duplicate message, storage timeout, orphan temp object và late retry. Thiết kế idempotency key, cleanup sweeper, state transitions và monitoring.

### Bài tập 20 — KMS/secret scope

Tách encrypt object, decrypt for delivery và key administration. Test export worker không decrypt unrelated keys; mock secret leak logs và incident revoke/rotate workflow.

### Bài tập 21 — DLP/egress/recipient

Một scheduled export định gửi đến vendor chưa duyệt. Xây policy deny destination/region, kiểm actual outbound schema và log alerts metadata-only; test sensor outage/false positives.

### Bài tập 22 — Monitoring KPI

Thiết kế low-cardinality metrics cho export requests, raw denials, log leakage findings, staging orphan, object versions UNKNOWN, session revoke và collector health. Định nghĩa numerator/denominator/snapshot.

### Bài tập 23 — Backup restore

Restore synthetic snapshot chứa expired report link và record đã deletion/restrict. Reapply current hold/consent/retention/permission ledger trong isolated environment trước khi mở download API.

### Bài tập 24 — Regression suite

Chọn tối thiểu 30 từ T01–T100, bắt buộc cover log/app/gateway/APM, secrets, SQL, tenant A/B, CSV/XLSX/PDF, download expiry, object versions, job cancellation, vendor, restore và positive controls.

### Bài tập 25 — Production GO/NO-GO memo

Viết memo review gồm asset inventory, classification/purpose, log/export contracts, actual IAM/DB roles, critical tests, observed vs unknown copies, retention/hold, incident runbooks, signed approvals và final decision. Không tuyên bố tất cả logs/file copies an toàn nếu vendor/backup thiếu evidence.

### 39.1. Rubric đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Scope/owners | Biết asset/sink, actor, tenant, recipient |
| Classification | Field and copy labels, UNKNOWN handled safely |
| Logging | Actual app/gateway/APM/SIEM bytes minimized |
| Audit | Metadata sufficient, integrity, SoD, retention |
| Export | Purpose-specific output, no automatic raw data |
| Authorization | Create/download/recipient/tenant independently checked |
| File safety | CSV injection, XLSX, PDF, ZIP, metadata tests |
| Storage | IAM/KMS/version/replication/temp lifecycle |
| Operations | Quotas, crash/cancel/retry/restore controls |
| Tests | Synthetic positive+negative, actual roles/sinks |
| Governance | Hold/retention/exception approval |
| Evidence | Scope/limitations/unknowns, no raw records |

### 39.2. Ranh giới bài tập

Các bài có mục tiêu thực hành reasoning, code/schema design và isolated integration. Không gọi production APIs bằng account admin, không gửi canary sang SaaS không duyệt, không dùng customer screenshots hoặc valid production tokens để kiểm leak. Nếu cần quyền ngoài scope, ghi **BLOCKED/REVIEW_REQUIRED** và trình owner thay vì tự bypass.

## 40. Lộ trình áp dụng checklist log/export trước và sau production

### 40.1. Giai đoạn 1 — Chốt owner, data map và critical leaks

- Xác định Data Owner, Application Owner, Security, Privacy/Legal, Records Manager, DBA/Platform, Vendor Owner và QA/Audit.
- Lập inventory log sources/sinks, APM/HTTP gateway, metrics, SIEM, audit, CI/test, export jobs, files, recipients và historical copies.
- Phân loại data fields, record series và mục đích xử lý, tách secrets, direct identifiers, free text và linkable metadata.
- Phát hiện raw request logs, signed URLs, direct DB exports, public links, cross-tenant role grants.
- Review existing retention/hold/deletion schedule cho từng sink.
- Định nghĩa critical release gates: secret leak, raw oversharing, unauthorized download, tenant isolation, vendor egress.
- Hạn ngay những đường public/unapproved theo authority; không phá mandatory audit để “hết PII”.
- Dùng synthetic fixtures để tạo known-positive markers và baseline tests.

**Deliverables:** Log/export asset inventory, ownership & data class registry, risk backlog, initial GO/NO-GO tests, các unknowns được ghi.

### 40.2. Giai đoạn 2 — Thực thi kiểm soát tại nguồn

- Thiết kế structured log schema safe fields/values.
- Redact/suppress query/header/exception values tại app và gateway, không chỉ SIEM.
- Cấu hình APM/trace/baggage allowed attributes và test outbound.
- Tách audit metadata khỏi diagnostic log, phân quyền view/admin/delete.
- Xây approved export types với purpose/recipient/tenant/field/size/time.
- Dùng DTO/projection/aggregate đúng nhu cầu thay full Entity.
- Hạn database role, RLS/views, direct export paths và IAM.
- Thêm CSV formula/XLSX/PDF/ZIP/filename controls theo format.
- Thiết kế export job state machine, private encrypted storage, secure delivery, current authorization recheck.
- Xây safe evidence store và owner for object versions/backup/vendor copies.

**Deliverables:** Runtime controls, reviewed YAML/contracts, source-to-sink mapping, JUnit/integration/format-specific tests, signed approvals.

### 40.3. Giai đoạn 3 — Rehearsal và release gate

- Test app/gateway/APM/log shipper events end-to-end với fake markers.
- Test synthetic tenant A/B access, positive B fixture, raw field exclusions.
- Test SQL actual read role, RLS/view bypass, recipient/download IAM, KMS.
- Test before/at/after download expiry và provider-specific session semantics.
- Test CSV formula injection trên supported spreadsheet clients, PDF true redaction, ZIP member safety.
- Inject export worker crash/cancel/retry/storage timeout, verify orphan cleanup.
- Kiểm versioned objects, replicas, approved backup/hold và restore isolation.
- Test monitoring collector offline/known-positive alerts.
- Lập decision memo: PASS/FAIL/UNKNOWN per scope, reviewers, risks, exceptions.
- **NO-GO** khi có critical unresolved leak hoặc unauthorized cross-tenant export theo policy.

**Deliverables:** Signed go/no-go evidence, fixed high-risk findings, release control conditions, known residual risk.

### 40.4. Giai đoạn 4 — Vận hành sau release

- Theo dõi data schema drift/new gateway/APM exporter/BI recipients.
- Giám sát raw export requests, failed authorization, log secret findings, staging orphans và unhealthy collectors.
- Thực hiện per-sink retention/disposition, không xóa held audit/backup.
- Rà vendor log/export contracts, subprocessor changes, regions và data return/delete.
- Recertify IAM permissions, signed URL policy, KMS roles và support/admin accounts.
- Diễn tập DR restore với current deletion/hold/use restrictions và file download gates.
- Đo copy inventory completeness, output contract conformance và critical test coverage.
- Điều tra leak findings với safe metadata và hạn bản sao mới.
- Cập nhật runbooks/training/code templates và review audit findings.
- Giữ status PARTIAL/UNKNOWN có owner cho các bản không có verification.

**Deliverables:** Dashboard đáng tin cậy với denominator/coverage, incident response evidence, lifecycle review, periodic controls QA.

### 40.5. Risk register ví dụ

| Finding | Severity theo context | Owner | Release treatment |
|---|---|---|---|
| JWT in gateway logs | Critical | Security/Platform | Block, contain, rotate |
| Tenant A downloads tenant B file | Critical | Application/Data Owner | Block and fix |
| Export adds unapproved email column | High/Critical | App/Reporting | Block/review output |
| Old object version with approved retention | Contextual | Records/Platform | Controlled hold/expiry |
| Browser local copies unknown | Residual visibility | Recipient owner | Limit claim and contract |
| Vendor APM backup unknown | Review | Vendor/Privacy | Evidence request and owner |
| Debug log expired pending cleanup | Policy dependent | Platform | Remediate on approved window |
| Scanner offline | Coverage-critical | Observability owner | Unknown; risk gate review |

### 40.6. Khi nào được phép GO có điều kiện?

Chỉ khi decision authority phê duyệt risk treatment cụ thể, không có critical veto chưa xử lý, hạn scope/time và compensating controls có evidence. “Deadline đã đến” không là lý do loại một test. Ghi người approve, exceptionRef, expiration và điều kiện revalidation.

### 40.7. Định nghĩa DONE theo sản phẩm và theo bản sao

Một công việc checklist được coi completed for scope khi:
1. Source logs và export outputs thực sự theo allowlist/approved purpose.
2. Effective DB/IAM/API/recipient permissions được negative-test, không chỉ xem YAML.
3. Data class và tenant boundaries không bị nới.
4. Files, URLs, staging, object versions, backups và vendor copies có per-sink status.
5. Audit evidence có scope/time/actor/method, không copy raw data.
6. Critical tests và monitoring health đạt.
7. Unknowns được nêu, có owner và deadline theo risk management.
8. QA chuyên môn, legal review và production publish approvals là các việc độc lập.

## 41. Checklist cuối: “Đã bảo vệ log và export” trước production?

Checklist là công cụ kiểm tra thực thi trong scope, **không tự là chứng nhận tuân thủ mọi yêu cầu pháp lý hoặc chứng minh không bao giờ xảy ra rò rỉ**. Đánh PASS_FOR_TESTED_SCOPE, FAIL, BLOCKED, REVIEW_REQUIRED, PARTIAL hoặc UNKNOWN, ghi evidenceRef/version/time và owner. Một critical FAIL phải có release-gate treatment rõ ràng.

### 41.1. Governance và inventory

- [ ] Service/module scope, owners, reviewers và release authority rõ.
- [ ] Danh sách app logs, gateway, SQL logs, traces, APM, SIEM, audit được kiểm.
- [ ] Các export APIs/jobs/download channels được inventory.
- [ ] Staging, object versions, multipart parts, backups, vendor và client copies được xét.
- [ ] Data classes của fields/free text/linkable IDs được định nghĩa.
- [ ] Data Owner phê duyệt purpose và output contract.
- [ ] Privacy/Legal review transfers, records, retention/hold theo charter.
- [ ] Tenant/class/recipient UNKNOWN không mặc định PUBLIC/ALLOW.
- [ ] Actor/recipient/operation/source/target được map theo trust boundary.
- [ ] Có review trigger cho schema/vendor/APM/region change.
- [ ] Exception có exact scope, reason, authority, expiry và review plan.
- [ ] Product/technical and independent test sign-offs được phân biệt.

### 41.2. Nội dung application logs và exceptions

- [ ] Structured logging dùng approved safe field/key/value allowlist.
- [ ] Không log full BookingRequest/Entity/customer DTO mặc định.
- [ ] Secrets: access/refresh tokens, API key, cookies, private keys không vào logs.
- [ ] Email/phone/notes/payment/other unnecessary PII không vào logs.
- [ ] Exceptions không echo raw request/SQL bound sensitive values.
- [ ] 4xx/5xx API response là safe code/message, không stack trace.
- [ ] MDC/context propagation không giữ dữ liệu giữa user/tenant requests.
- [ ] CorrelationRef được phân loại và truy theo restricted scope.
- [ ] DEBUG/TRACE/wire logging có guardrails, không bật bừa production.
- [ ] Log output đã kiểm runtime với synthetic positive/negative fixtures.
- [ ] Không dựa vào regex redaction một lớp duy nhất.
- [ ] Security audit vẫn được duy trì theo approved policy.

### 41.3. Gateway, APM, metrics và SIEM

- [ ] Gateway/proxy không ghi full authorization/cookie/signed URL query.
- [ ] User-Agent/IP/precise path được minimization/retention review.
- [ ] WAF matched request samples không leak raw personal content.
- [ ] APM/trace attributes/baggage/SQL spans có allowlist/redaction.
- [ ] APM agent, exporters, remote_write, SIEM receiver data flows đã inventory.
- [ ] Test actual outbound log/trace events với mock receiver.
- [ ] Metric labels là controlled enums thấp cardinality, không customer IDs.
- [ ] Alerts/tickets không đính raw DLP matching values hoặc full dump.
- [ ] Log/SIEM reader/admin/delete permissions tách theo role và purpose.
- [ ] Audit integrity, clock/event provenance và tamper prevention được kiểm.
- [ ] Retention của debug, security audit, APM, CI có approved schedules riêng.
- [ ] Collector/sensor health, freshness, expected sources và blind spots được giám sát.
- [ ] Missing metric series hoặc empty dashboard không được coi no leak.

### 41.4. Export contract và tối thiểu hóa

- [ ] Business purpose cụ thể, current và được phê duyệt.
- [ ] Recipient/region/subprocessor nằm trong approved registry/contract.
- [ ] Data classes, fields, rows, tenant/cohort, date bounds được giới hạn.
- [ ] Export type/schemaVersion đúng allowlist, không SELECT *.
- [ ] Không serialize raw ORM Entity hoặc nested sensitive fields ra file.
- [ ] Có compute-at-source/aggregate khi phù hợp mục đích.
- [ ] Aggregate inference/small-group risks được review theo method.
- [ ] Output utility/quality (timezone/NULL/duplicates) được test.
- [ ] New fields UNKNOWN không auto include.
- [ ] Không tạo raw staging trước khi policy approved.
- [ ] Data subject/export case-specific approvals được xác minh đúng.
- [ ] Retention-only/hold/consent/use restrictions được phân biệt.
- [ ] Không mở raw export sang marketing/AI do dữ liệu đã có sẵn.
- [ ] Schema diff/contracts của API/webhook/report có CI gate.

### 41.5. Quyền tạo, tải, chia sẻ và dữ liệu đa tenant

- [ ] CREATE_EXPORT có quyền riêng với VIEW/READ_RECORD.
- [ ] DOWNLOAD_EXPORT recheck current actor/owner/tenant/purpose/expiry.
- [ ] SHARE_VENDOR yêu cầu recipient/business approval riêng.
- [ ] TenantRef từ trusted authentication/authorization context.
- [ ] Backend/SQL không dùng client-supplied tenant header làm authority.
- [ ] Direct DB SELECT raw bị DENY đối với report role không được phép.
- [ ] PostgreSQL RLS/views/inherited grants/BYPASSRLS được test actual principal.
- [ ] Tenant A/B positive fixtures và negative unauthorized probes PASS.
- [ ] Token/role session expiry, revocation và break-glass có scope.
- [ ] Object IAM/KMS/List/Get/Versions quyền tối thiểu.
- [ ] Export worker không là superuser dữ liệu toàn hệ.
- [ ] Rate/size/time/concurrency quotas được chọn theo reviewed policy.
- [ ] Anti-enumeration/guessable jobRef controls không thay ownership check.
- [ ] Audit actor/approval/version trước và sau thực thi có evidence.

### 41.6. CSV/XLSX/PDF/ZIP/file delivery

- [ ] CSV quoting, delimiter, encoding, newlines và null semantics đúng.
- [ ] CSV formula injection cases =, +, -, @, whitespace/TAB/CR tested.
- [ ] Target spreadsheet clients tested; không tin một escaping trick phổ quát.
- [ ] XLSX cell types/text formats, hidden sheets, external links được rà.
- [ ] PDF true redaction loại content khỏi text layer/metadata/attachments.
- [ ] ZIP members/paths/filenames/size/extra attachments theo approved manifest.
- [ ] Filename không chứa customer/tenant secret/PII hoặc path traversal.
- [ ] MIME/Content-Disposition/Cache-Control theo approved delivery policy.
- [ ] Tệp riêng theo scope/classification, không tạo ZIP raw thừa.
- [ ] Presigned URL ngắn hạn và không bị log/referrer/ticket leak.
- [ ] Link expiry được test trước/đúng/sau cutoff.
- [ ] User/recipient download có audit metadata-only và no raw body logs.
- [ ] Browser/client downloaded copies không bị coi server-controlled erase.

### 41.7. Object storage, lifecycle, vendors và DR

- [ ] Export staging object private, encrypted và có owner/lifecycle.
- [ ] Current object/old versions/replicas/backup được tách status.
- [ ] Multipart failed uploads và orphan files được reconciled.
- [ ] Job cancel/crash/retry/duplicate tasks có idempotency/cleanup tests.
- [ ] Signed URL/session/key revocation không bị coi data erase.
- [ ] Vendor/A PM/SIEM/BI recipients có agreed purpose/retention/regions.
- [ ] Vendor ACK/HTTP 200/202 khác VERIFIED_FOR_SCOPE.
- [ ] Legal hold/preservation không bị xóa trái authority.
- [ ] Expiry restriction và destructive disposal có riêng evidence.
- [ ] Restore snapshot bị cách ly trước current ledger reconciliation.
- [ ] Deleted/restricted exports không được hồi sinh khi restore/replay.
- [ ] Không xóa DR backup/key gây mất dữ liệu hợp lệ chỉ để KPI đẹp.
- [ ] Client/offline downloads và unknown external copies có owner/review.
- [ ] Historical copies được ghi PARTIAL/UNKNOWN nếu không kiểm được.

### 41.8. Test, monitoring, go/no-go và báo cáo

- [ ] JUnit policy tests có positive và negative actor/tenant/purpose/field cases.
- [ ] Actual app/gateway/APM/SIEM logging outputs được kiểm với fake markers.
- [ ] SQL exporter role và object IAM được integration-test đúng identity.
- [ ] CSV/XLSX/PDF/ZIP artifacts được test với target consumers.
- [ ] T01–T100 được chọn theo risk và known trust boundaries.
- [ ] Test có positive control để tránh false PASS từ missing fixture.
- [ ] Async export crash/cancel/retry/orphan/failure đã được test.
- [ ] Download link expiry và revoke/session semantics được thử đúng provider.
- [ ] Collector health/last scan/known-positive DLP signal được thử.
- [ ] Alerts cho high-risk secret leak/cross-tenant raw export active.
- [ ] SLA/KPI threshold lấy từ approved policy, không từ demo.
- [ ] Critical failure được xử lý như veto, không bù bằng pass percentage.
- [ ] Report có numerator/denominator, scope, snapshot, method, version.
- [ ] Evidence store không chứa full raw record/export hoặc valid secret.
- [ ] Independent reviewer kiểm result, exceptions và residual risk.
- [ ] UNKNOWN/PARTIAL có owner và follow-up, không tô xanh.
- [ ] Content QA chuyên môn, legal review và production release approval tách khỏi soạn tài liệu.

**Ghi nhớ:** Checklist **“Đã bảo vệ log và export”** yêu cầu chứng minh **dữ liệu nào xuất hiện trong từng log/trace/audit và tệp xuất, vì mục đích gì, ai được xem/tạo/tải/chia sẻ, trong phạm vi tenant/field nào, tại sink nào và trong bao lâu**. Một log level, HTTPS, file encryption, hidden Download button hoặc SQL DELETE không đủ. Hãy **loại raw PII/secrets ngay tại nguồn, dùng structured allowlisted logging, kiểm gateway/APM/SIEM actual output, tạo approved export DTO/projection, phân quyền CREATE/DOWNLOAD/SHARE, chống CSV formula injection và PDF redaction sai, bảo vệ URL/IAM/KMS, quản staging/object versions/backups/vendor, kiểm restore và failure paths, đo collector health và chạy synthetic positive/negative tests**. Kết luận phải dựa trên **bằng chứng theo scope và từng bản sao**; khi provider backups, client downloads hoặc quyền phiên truy cập chưa xác minh, ghi **PARTIAL/UNKNOWN có owner và review**, không tuyên bố mọi log hay export production đã an toàn tuyệt đối.
