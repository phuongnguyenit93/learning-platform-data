# Mask PII trong log

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **PII (Personally Identifiable Information)** và dữ liệu có thể định danh trực tiếp/gián tiếp; hiểu tại sao **log, trace, metric, crash dump và audit event** cũng là tài sản dữ liệu có phân loại, purpose, quyền và retention riêng.
- Phân biệt **không ghi từ đầu (data minimization), omission, redaction, masking, tokenization, pseudonymization, keyed fingerprint và anonymization**, cùng mức rủi ro còn lại của từng cách.
- Thiết kế **logging contract có allowlist**, chọn event, field, kiểu dữ liệu, precision, reason code, correlation ID, thời hạn lưu và recipient thay vì ghi toàn bộ object/request.
- Nhận diện đường rò PII và secrets qua HTTP headers, query/path, body, SQL bind variables, ORM, stack trace, exception message, MDC, trace attributes, baggage, metrics labels, APM, message broker, SDK, proxy, collector và CI logs.
- Đặt **điểm kiểm soát sớm nhất khả thi** trong ứng dụng, bổ sung redaction tại formatter/collector/exporter như defense in depth; không nhầm một regex cuối pipeline với giải pháp bảo đảm mọi PII đã biến mất.
- Lập kế hoạch theo **data inventory, classification, purpose, actor, subject, tenant, action, source version, destination, backup và retention** trong mô-đun bảo vệ dữ liệu.
- Viết ví dụ **Java/Spring Boot, SLF4J, Python, JSON Schema, YAML policy, OpenTelemetry-style pipeline** nhằm log metadata an toàn, không ghi raw payload hoặc token.
- Thiết kế **audit event có thể kiểm chứng** nhưng không tạo thêm bản sao raw của dữ liệu đang cần xóa; phân biệt operational/debug logs với security audit/evidence.
- Kiểm thử bằng **synthetic canary, contract tests, negative tests và cross-sink search**, xử lý false positive/false negative và schema drift.
- Ứng phó đúng khi log đã chứa PII: containment, truy tìm bản sao, hạn chế truy cập, rotation secrets khi cần, retention/hold review, cleanup và báo kết quả có phạm vi.

Bài thuộc chương **Logging và telemetry** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng đến phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, purpose và sharing scope tới masking, hạn chế thu thập, retention, xóa, bảo vệ log, bản sao và dữ liệu test trong toàn bộ vòng đời. **Mask PII trong log** không chỉ là thay vài chữ số bằng dấu sao; đó là thiết kế một chuỗi thu thập–biến đổi–lưu–chuyển–đọc–hết hạn sao cho telemetry **đủ giúp vận hành**, nhưng không trở thành **kho hồ sơ khách hàng thứ hai**.

## 1. Vì sao log là bề mặt rò dữ liệu?

Trong một ứng dụng, log thường đi qua nhiều nơi:

1. Developer ghi `log.debug("request={}", request)`.
2. Framework/HTTP client ghi URL, headers, body khi debug.
3. Application runtime ghi stack trace và exception message.
4. Container đưa stdout/stderr tới logging agent.
5. Agent gom, parse, thêm metadata và buffer trên disk.
6. Collector chuyển tới log platform, APM/SIEM, SaaS hoặc data lake.
7. Index/search/alert/ticket/dashboard tiếp tục tạo bản sao.
8. Hệ lưu trữ log có snapshot, replica, cold archive và backup.
9. Export từ incident hoặc download CSV tạo bản ở thiết bị người xem.
10. Retention engine dọn ở từng hệ theo cơ chế khác nhau.

**Một lần ghi raw email, giấy tờ hoặc token ở bước 1 có thể tạo nhiều bản khó thu hồi về sau.** Trong khi database nghiệp vụ có field-level access và row-level policy, kho log thường được nhiều nhóm vận hành truy cập và có công cụ search/export rất mạnh.

### Ví dụ sự cố

Ứng dụng xác minh danh tính chỉ cần báo lý do OCR lỗi. Developer ghi:

```text
ERROR OCR failed; request={
  "caseRef":"CASE-DEMO-104",
  "name":"Nguyen Van A",
  "email":"demo.user@example.test",
  "identityDocumentImage":"<BASE64_DOCUMENT_PLACEHOLDER>"
}
```

Dữ liệu ví dụ là tổng hợp. Nhưng trong production, nếu request thực được dump, cả ảnh giấy tờ có thể xuất hiện ở console, collector, alert và backup.

Một event vận hành hữu ích hơn:

```json
{
  "event": "ocr_processing_failed",
  "caseRef": "CASE-DEMO-104",
  "jobRef": "JOB-DEMO-104",
  "failureStage": "PROVIDER_RESPONSE",
  "reasonCode": "OCR_TIMEOUT",
  "retryable": true,
  "durationMs": 1240
}
```

Ngay cả `caseRef` là opaque ID vẫn có thể liên kết tới chủ thể; cần scope, quyền, purpose và retention, không tự coi là anonymous.

## 2. PII và dữ liệu nhạy cảm trong telemetry

**PII** là thông tin có thể xác định hoặc liên kết đến một cá nhân trực tiếp hoặc gián tiếp, tùy ngữ cảnh và quy định áp dụng.

| Loại | Ví dụ dữ liệu | Vì sao cần review trong log? |
| --- | --- | --- |
| Định danh trực tiếp | Tên, email, số điện thoại, số giấy tờ | Có thể nhận diện người |
| Định danh gián tiếp | IP, device ID, account ref, location, session ID | Có thể liên kết theo tập dữ liệu/độ chi tiết |
| Dữ liệu tài chính | Số tài khoản, thông tin thanh toán, giao dịch | Lộ giao dịch/người sở hữu |
| Dữ liệu xác minh | Ảnh giấy tờ, OCR text, face image, signature | Rất khó thu hồi sau khi ghi |
| Dữ liệu hành vi | URL, lịch sử tìm kiếm, lịch hẹn, thao tác | Có thể phản ánh hoạt động cá nhân |
| Dữ liệu sức khỏe/nhạy cảm khác | Chẩn đoán, ghi chú, thuộc tính cá nhân | Rủi ro tăng theo bối cảnh |
| Biến liên kết | Customer ID, stable hash, order ID, tenant-case refs | Ghép nối để tái định danh |
| Free text | Nội dung ticket, user comment, AI prompt | Có thể chứa bất kỳ PII nào |
| File/metadata | Filename, EXIF, request path, object key | Có thể nhúng tên/email/ID |
| Secret (không nhất thiết là PII) | Password, API key, session cookie, bearer token, private key | Có thể cấp quyền truy cập dữ liệu |

**PII masking và secret redaction có mục tiêu giao nhau nhưng không đồng nhất.** Một token không phải thông tin cá nhân trong mọi bối cảnh vẫn phải **không được ghi vào log** vì có khả năng xác thực. Với secrets, ưu tiên **omit hoặc redact toàn bộ**, không dùng last-four masking như với số điện thoại.

### Classification tại nguồn

Dùng một hệ nhãn như `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` theo chính sách tổ chức, thêm data category và purpose khi cần. Nhãn phải truyền tới các bản dẫn xuất: trace attributes, log event, log archive, alert, test data và provider copies. Không hạ phân loại chỉ vì data được đổi từ JSON sang text.

## 3. “Mask” khác “Redact” và “Không ghi”

| Kỹ thuật | Ví dụ | Đặc điểm |
| --- | --- | --- |
| **Omit** | Không có field `email` trong event | An toàn và ít dữ liệu nhất nếu field không cần |
| **Redact toàn phần** | `email: "[REDACTED]"` | Biết có field nhưng không lộ giá trị |
| **Mask một phần** | `phone: "***-***-12"` | Vẫn lộ một phần; dùng chỉ khi có purpose |
| **Tokenize** | `subjectRef: "SUBJ-7QK"` | Dữ liệu có thể tra ngược trong vault |
| **Pseudonymize** | Thay identity bằng ID liên kết | Vẫn có khả năng tái định danh |
| **Keyed fingerprint** | HMAC theo key/namespace có kiểm soát | Phục vụ correlation khi thật cần, vẫn có rủi ro liên kết |
| **Aggregate** | `affectedRecordsCount: 12` | Giảm độ chi tiết; vẫn xét small groups |
| **Generalize** | `ipRegion: "region-1"` | Giảm precision, còn khả năng suy luận |
| **Anonymize** | Chuyển đổi đạt tiêu chí ẩn danh theo bối cảnh | Không tự đạt chỉ vì masking/hash |
| **Encrypt** | Mã hóa log tại rest/in transit | Người được giải mã vẫn thấy raw; không thay minimization |

### Quy tắc ưu tiên

**Không ghi → ghi metadata/aggregate → redaction toàn phần → tokenization scoped → masking một phần nếu thực sự cần và được duyệt.**

Không nên viết hàm “anonymize email” nhưng thực chất chỉ thay `j***@domain.com`; địa chỉ còn phần domain, khả năng đoán và liên kết. Kể cả `[REDACTED]` trong output không chứng minh bản raw chưa từng đi qua logger/queue/collector trước đó.

## 4. Mục đích log phải được xác định trước

Các mục đích thường gặp:

- **Vận hành:** phát hiện timeout, retry, lỗi dependency, latency.
- **Bảo mật:** theo dõi login failures, denied actions, privilege changes.
- **Kiểm toán:** chứng minh ai thực hiện action nào trong scope nào và kết quả.
- **Khả năng phục hồi:** phân tích backlog, storage, job state và restore.
- **Chất lượng sản phẩm:** đánh giá tần suất lỗi theo loại.
- **Điều tra có căn cứ:** tập bằng chứng hạn chế, có owner và retention riêng.

Một câu hỏi thực tế: **“Để biết dịch vụ có bị timeout, tại sao phải log họ tên, email và ảnh giấy tờ?”** Nếu không có câu trả lời gắn với tác vụ, bỏ những field đó.

### Ma trận nhu cầu

| Mục đích | Metadata có ích | Dữ liệu thường không cần |
| --- | --- | --- |
| OCR timeout | jobRef, providerCode, duration, retry, stage | OCR text, ảnh, số giấy tờ |
| Authorization deny | actorRef, action, tenantRef, policyVersion, reasonCode | Full user profile, password |
| API validation | endpoint template, fieldName allowlisted, errorCode | Rejected request body, giá trị field |
| Payment callback failure | paymentRef, eventCode, provider status | PAN, full bank account, cardholder data |
| Search error | indexRef, query type, latency, count | Raw search query nếu có PII |
| AI tool failure | toolName, callRef, token count, errorCode | Full prompt, tool input/output |
| Deletion job | assetRef, targetRef, scope, revision, state | Raw data đang cần xóa |
| Performance metrics | latency, endpoint route template, status class | User ID/email làm metric label |

**Khi mục đích thay đổi, logging contract phải được review**, không tự tái sử dụng trace raw để analytics hoặc train AI.

## 5. Chuỗi log/telemetry end-to-end

```mermaid
flowchart TD
  REQ["HTTP / queue / event / user input"] --> APP["App + framework + SDK"]
  APP --> SAFE["Data minimization: typed structured event"]
  SAFE --> LOG["Logger / formatter / stdout"]
  LOG --> AG["Agent / sidecar / node buffer"]
  AG --> COL["Collector: schema, redaction, filtering"]
  COL --> BUS["Transport / retry / DLQ / vendor exporter"]
  BUS --> HOT["Log index / SIEM / APM"]
  HOT --> AL["Alerts, tickets, search, dashboards"]
  HOT --> COLD["Cold archive, snapshot, backups"]
  AL --> EXP["Exports / downloaded evidence"]
  APP -. "Traces, exceptions, MDC" .-> AG
  APP -. "Metrics, profiling, crash dumps" .-> COL
  COLD --> LIFE["Retention, deletion, restore controls"]
  EXP --> LIFE
```

Một logger có thể đi thẳng ra remote APM, không qua collector chuẩn. Một SDK có thể tự ghi diagnostic logs. Một host có thể lưu local rotating files trước khi ship. **Không có một điểm lọc nào chắc chắn bao phủ mọi sink**.

### Ranh giới trách nhiệm

| Lớp | Trách nhiệm |
| --- | --- |
| Application owner | Không tạo raw logs, chọn typed events |
| Framework/SDK owner | Cấu hình logging, exception, HTTP capture |
| Collector owner | Defense in depth, schema, redaction, routing |
| Logging platform owner | Index/access/retention/export controls |
| Security/privacy | Risk policy, incident, exception và evidence |
| SRE | Reliability, buffering, monitoring, backpressure |
| Vendor/processor owner | Contract, destination, retention, deletion |
| Data owner | Purpose, classification, field allowance |

## 6. Cách data đi vào log ngoài `log.info`

Những nguồn âm thầm:

- HTTP access log chứa query string và dynamic URL path.
- Proxy/load balancer/WAF ingress ghi headers, user-agent, referrer.
- Full request/response logging của interceptor, servlet filter, API gateway.
- Exceptions từ validation, parser, ORM, remote SDK chứa raw values.
- HTTP client debug/wiretap của SDK hoặc retry library.
- SQL parameter logging, JDBC/ORM trace.
- Queue consumer dump toàn event/DLQ.
- Error tracker tự thu breadcrumbs, user context, HTTP body.
- OpenTelemetry trace attributes, span events, baggage.
- MDC/ThreadContext đặt email/user ID và bị reuse giữa threads.
- Metrics tag/label gắn request path chứa ID, raw query, user.
- Profiler, heap dump, crash/diagnostic bundle.
- Cache/log of auth tokens, cookies, signed URLs.
- File paths/object keys chứa tên hoặc ID.
- CI/test logs, snapshots, artifact uploads.
- Browser/client-side telemetry trước khi gửi tới backend.

**Ghi trong business logger an toàn chưa chắc telemetry toàn hệ thống đã an toàn.** Phải lập inventory cả đường phát tự động.

## 7. HTTP URL và query string là nguồn PII phổ biến

Ví dụ URL không nên đưa nguyên vào access log:

```text
GET /users/demo.user@example.test/tickets?phone=000-000-0123&token=FAKE_TOKEN
```

Ngay cả khi body bị mask, URL vẫn có thể đi qua:

- Web server access logs.
- Reverse proxy, CDN và WAF logs.
- Tracing attributes `url.full` hoặc `http.target` tùy instrumentation/version.
- Browser history/referrer.
- HTTP client diagnostic logs.
- Monitoring dashboards và alert descriptions.

### Giải pháp

1. Thiết kế API tránh đặt secrets/PII trong query/path.
2. Ghi **route template**: `/users/{userRef}/tickets`, không full path với giá trị.
3. Chỉ cho phép query parameter names được duyệt; không log values mặc định.
4. Với các query cần tính toán, log **count/type/duration**, không raw search text.
5. Không log signed URLs đầy đủ vì query thường chứa credential.
6. Kiểm platform, proxy, client instrumentation riêng biệt.
7. Với legacy URLs, cấu hình scrub **trước khi logger/agent lưu raw nếu có thể**, hạn chế log nguồn không sửa được và lên kế hoạch cải tiến API.

### Cẩn trọng về route template

Một route template cũng phải được lấy từ router/mapping đáng tin, không lấy trực tiếp từ client. Nếu một hệ ghi raw path trước khi thư viện mapping route chạy, đổi tên field sau đó **không xóa bản đã ghi**.

## 8. HTTP headers, cookies và authentication material

Một số headers có rủi ro cao:

| Header/dữ liệu | Hành vi |
| --- | --- |
| `Authorization: Bearer ...` | Omit hoàn toàn, không mask last characters |
| `Cookie` / `Set-Cookie` | Omit; session material có thể cấp quyền |
| API keys / custom auth headers | Omit/deny-by-default |
| `X-Forwarded-For` và remote IP | Log ở mức được duyệt, xem IP là linkable |
| `User-Agent` | Có thể fingerprint device; hạn chế precision/retention |
| `Referer` | Có thể chứa query/PII/token, bỏ hoặc scrub |
| `Traceparent` | Có thể phục vụ correlation; xác minh nguồn và chống untrusted context |
| `Baggage` | Không cho user-supplied PII/secrets lan vào telemetry |
| `Content-Disposition` | Filename có thể chứa tên/ID |
| Custom subject headers | Resolve/transform theo backend, không log raw |

### Nguyên tắc

Không bao giờ dùng `log.info("headers={}", headers)` cho toàn bộ headers. Dùng allowlist nhỏ các **header name và value đã được xác minh** khi thật cần. Một proxy có thể ghi body/headers độc lập với app; hãy rà tất cả nơi nhận.

## 9. Request/response body và payload debug

Các anti-pattern thường gặp:

```java
log.debug("Create profile: {}", requestDto);
log.info("External OCR response: {}", responseBody);
log.error("Validation failed for payload {}", rawJson);
```

Nếu object có Lombok/generated `toString()`, Jackson serializer hoặc debugger auto-capture, toàn bộ field có thể vào log dù developer chỉ log một object.

### Thay bằng event allowlist

```json
{
  "eventType": "profile_create_rejected",
  "requestRef": "REQ-DEMO-104",
  "routeTemplate": "/v1/profiles",
  "failureCategory": "VALIDATION",
  "invalidFieldRefs": ["contact_email"],
  "httpStatus": 400
}
```

`invalidFieldRefs` phải lấy từ enum/schema được duyệt. Không ghi `rejectedValue`, `rawBody` hoặc stack message do client/SDK tạo.

### Đối với body thật sự cần trong incident

Một trường hợp hiếm có thể cần mẫu payload cho điều tra. Khi đó phải theo **restricted evidence workflow** với authorization, scope, justification, expiry, access audit và bảo vệ cao hơn; đừng bật debug raw trên toàn traffic. Khả năng cần điều tra không làm raw logging mặc định hợp lệ.

## 10. Exception message và stack trace không luôn vô hại

Ví dụ nguy hiểm:

```text
ValidationException:
  Invalid account 'demo.user@example.test'
SQL constraint violation on user_phone='000-000-0123'
HTTP 400 response: {"identityNumber":"SYNTHETIC-ID-123"}
```

Chỉ cần gọi `log.error("Failed: {}", ex.getMessage())` đã có thể ghi raw values. Stack trace thường không tự chứa toàn bộ input, nhưng exception message, nested causes, suppressed exceptions, local context và error-tracker enrichment có thể chứa.

### Quy tắc

- Tách **reason code đã kiểm soát** khỏi exception text không tin cậy.
- Dùng exception mapping ở boundary để phát event đúng category.
- Không đưa `Throwable` vào logger chung nếu class exception có thể chứa raw values và pipeline chưa được kiểm.
- Nếu cần stack để debug, dùng kênh riêng có **review, redaction trước capture, quyền và retention hạn chế**, đồng thời đánh giá message của cause chain.
- Không dùng raw exception message làm metric label hay alert title.
- Kiểm SDK retry/error handlers, bởi lỗi HTTP thường chứa response body.
- Không đưa request/query/body vào exception tự xây chỉ để “dễ tìm lỗi”.

### Lỗi “redact ở alert”

Một alert chỉ gửi `[REDACTED]` có thể vẫn được tạo từ **raw exception trong source log**. Cần kiểm từ điểm sinh event, không chỉ message cuối.

## 11. Structured logging và schema allowlist

**Structured logging** nghĩa là tạo event có fields được định nghĩa trước, thay vì nối text tự do. Tuy nhiên JSON có cấu trúc **không mặc nhiên an toàn**; `{"body": fullRequest}` vẫn là rò.

### Contract mẫu

```json
{
  "eventType": "case_access_denied",
  "schemaVersion": 1,
  "requestRef": "REQ-DEMO-108",
  "caseRef": "CASE-DEMO-104",
  "tenantRef": "TENANT-DEMO-A",
  "actorRef": "ACTOR-DEMO-08",
  "action": "read_masked_status",
  "policyRef": "CASE-AUTHZ-V2",
  "reasonCode": "NO_CASE_ASSIGNMENT",
  "outcome": "DENY"
}
```

Giá trị actor/tenant/case refs vẫn có thể nhạy cảm và phải resolve từ nguồn đáng tin. Schema nên giới hạn:

- Field names và field types.
- Allowed values/enums cho event/reason codes.
- Maximum string length.
- Safe formatting của IDs.
- Không có arbitrary object/blob/stack/errorText.
- Ngữ nghĩa `timestamp`, `requestRef`, `sourceRevision`.
- Schema version và owner.
- Quyền truy cập và retention của event category.

### Không cho arbitrary key-value map

Một API logging kiểu `logEvent("x", mapOfEverything)` rất dễ bị thêm `email`, `password` hoặc JSON lồng không review. Nên dùng **typed event constructors, sealed classes, allowlisted DTOs** hoặc schema validation có fail-safe.

## 12. Những trường an toàn tương đối cho log vận hành

| Nhóm | Ví dụ | Điều kiện |
| --- | --- | --- |
| Event code | `db_timeout`, `ocr_failed` | Enum controlled |
| Service metadata | `serviceName`, `component`, `buildVersion` | Tránh thông tin bí mật trong build metadata |
| Route | `/v1/cases/{caseRef}` | Template, không raw URI |
| Result | `statusClass=5xx` | Không raw response |
| Timing | `durationMs=1200` | Không kèm payload |
| Count | `attempts=2`, `itemCount=10` | Xem disclosure khi nhóm rất nhỏ |
| Error code | `PROVIDER_TIMEOUT` | Không free-text/exception raw |
| Operation ref | `jobRef=JOB-DEMO-104` | Opaque scoped ref |
| Policy ref | `case-authz-v2` | Có owner và version |
| Target ref | `search-index-1` | Giới hạn topology metadata |
| Tenant ref | `TENANT-DEMO-A` | Ràng quyền đọc |
| Correlation | `traceId`, `requestId` | Không tự gắn user email |
| Schema version | `logSchemaVersion=1` | Giúp kiểm drift |

**“An toàn tương đối”**: các fields này vẫn có thể liên kết hành vi cá nhân hoặc tiết lộ kiến trúc. Không đưa toàn bộ tới dashboard công khai chỉ vì không chứa họ tên.

## 13. Correlation ID không nên là user ID

Log cần nối các sự kiện thuộc một request/workflow để debug; nhưng không nhất thiết phải gắn một ID ổn định xuyên mọi sản phẩm/tenant và thời gian.

### Ưu tiên

- `requestRef` ngẫu nhiên hoặc opaque và hữu hạn theo request.
- `traceId` cho một distributed trace theo tiêu chuẩn/hệ thống đã kiểm.
- `jobRef` cho batch/event workflow.
- `assetRef` chỉ khi cần và có quyền, mapping giữ riêng.
- Phân vùng và ACL theo tenant để tránh người xem liên kết dữ liệu xuyên tenant.
- Rotate/expire mapping khi không còn purpose.

### Không dùng

- Email làm request ID.
- Số giấy tờ làm traceId.
- Hash SHA-256 của email rồi coi là anonymous.
- Số điện thoại cắt dấu làm session key.
- Một stable user key public trong tất cả observability vendors.

Ngay cả **HMAC dùng khóa bí mật** vẫn là dạng dữ liệu có khả năng liên kết trong phạm vi key; phải quản trị key/namespace/retention và không dùng thay cho omission khi không cần correlation.

## 14. Masking một phần và nguy cơ suy luận

Một số dashboard hỗ trợ khách hàng có thể cần hiển thị “4 số cuối” để nhận diện một kênh hoặc xác nhận thao tác. Điều đó **không mặc nhiên cho phép log các chữ số còn lại**.

### Cân nhắc

| Phương pháp | Dữ liệu còn lộ | Nguy cơ |
| --- | --- | --- |
| `n***@example.com` | Ký tự đầu, domain | Dễ đoán khi tập nhỏ |
| `***-***-1234` | 4 số cuối | Liên kết giữa nhiều logs/case |
| `IP /24 prefix` | Mạng gần đúng | Có thể chỉ ra tổ chức/vị trí |
| `dobYear=1990` | Năm sinh | Quasi-identifier khi kết hợp |
| `phonePresent=true` | Có/không | Ít rủi ro hơn nhưng vẫn linkable |
| `contactChannel=EMAIL` | Loại kênh | Đáp ứng nhiều use case mà không cần email |
| `contactRef=opaque` | ID tra mapping | Quyền và thời hạn mapping quyết định rủi ro |

### Masking không đồng nghĩa anonymization

Dữ liệu sau mask có thể vẫn được nối tới người qua caseRef, IP, time, tenant hoặc những bản ghi khác. Cần xem **tổ hợp** fields, không chỉ mỗi email có dấu sao.

## 15. Tokenization, HMAC và pseudonymization

Đôi khi vận hành cần theo dõi một thực thể qua nhiều events mà không ghi raw identifier. Các lựa chọn:

1. **Opaque scoped ID:** server phát một ID theo request/case/workflow, mapping nằm trong hệ có quyền.
2. **Tokenization vault:** thay giá trị bằng token, chỉ dịch vụ đủ quyền mới detokenize.
3. **HMAC có key:** tạo fingerprint ổn định trong scope đã duyệt, không thể đảo dễ nếu không có key, nhưng còn rủi ro linkage.
4. **Aggregation:** chỉ cần số lượng hoặc phân nhóm nếu không cần identity.
5. **Session-limited correlation:** ID thay đổi theo khoảng thời gian/tác vụ.

### Vì sao không hash trần PII?

`SHA256(email)`, `SHA256(phone)` hoặc checksum số giấy tờ thuộc miền giá trị dễ đoán có thể bị thử từ dictionary; cùng hash còn liên kết giữa các dataset. Hash không tự tạo dữ liệu anonymous. Đừng dùng hashing để hợp thức hóa việc thu thập một giá trị **không cần**.

### Yêu cầu khi dùng HMAC

- Key lưu trong KMS/secret manager, không ghi key vào log/config công khai.
- Quy định scope theo tenant/purpose và vòng đời key.
- Không dùng một global key cho mọi vendor nếu không cần.
- Không log raw value trước khi băm.
- Tránh đưa output fingerprint vào metrics label cardinality cao.
- Rotation thay đổi correlation; phải có chiến lược migration/review.
- Khi key bị lộ, đánh giá khả năng brute force/linkage và ứng phó.

## 16. Các đường telemetry ngoài log: traces và span attributes

**Distributed tracing** có thể ghi:

- Span name chứa raw URL.
- Attributes về HTTP request/response.
- Database statement/parameters.
- Exception message và stack trace.
- Messaging payload, topic, key, queue fields.
- RPC method và metadata.
- Baggage từ client/SDK, truyền qua service boundaries.
- User/tenant tags do developer gắn.
- AI provider/tool span chứa prompt, retrieved chunks, response content.

### Rule cho tracing

- Dùng route template và method, status/duration.
- Bỏ headers/body/secrets theo mặc định.
- Không đặt `user.email` hoặc raw query vào attributes.
- Dùng `db.operation.name` hoặc query template, không bind values.
- Tắt/giới hạn SDK-specific content capture cho prompts/tool calls.
- Hạn chế baggage vì nó đi qua nhiều service và có thể xuất ở logs.
- Test cả auto-instrumentation và manual spans.
- Kiểm collector/exporter và vendor ingest settings.
- Có khả năng lọc/restrict khi source library thay đổi attribute names.

### Không hứa một cấu hình cover mọi phiên bản

Tên semantic conventions và option instrumentation của OpenTelemetry có thể thay đổi theo bản thư viện. Ví dụ trong bài dùng **ý tưởng kiến trúc**, không coi khóa cấu hình minh họa là mặc định chính thức cho mọi SDK/collector. Kiểm phiên bản thực tế khi áp dụng.

## 17. Metrics labels và high-cardinality PII

Một anti-pattern:

```text
http_request_duration_seconds{
  route="/users/demo.user@example.test",
  user_id="customer-12345",
  phone="000-000-0123"
} 0.321
```

Ngoài lộ PII, labels theo người dùng còn gây **cardinality explosion**, tốn memory/storage và giảm độ ổn định metric backend.

### Thay thế

```text
http_request_duration_seconds{
  route="/users/{userRef}",
  method="GET",
  status_class="2xx",
  service="account-api"
} 0.321
```

Các label nên đến từ **allowlisted low-cardinality dimensions**, không phải client input. Đối với use case phân tích từng account, dùng audit/event store có quyền, không gắn stable identifier vào mọi time-series.

### Cardinality cũng là tín hiệu bảo mật

Nếu số chuỗi metrics tăng bất thường sau khi release, có thể một dynamic URI/identifier mới đã lọt vào label. Theo dõi churn/cardinality giúp phát hiện schema drift, nhưng không tự xác minh không có PII.

## 18. MDC, ThreadContext và baggage

**Mapped Diagnostic Context (MDC)** có ích để gắn `requestRef`/`traceId` vào mọi log trong luồng thực thi. Tuy nhiên:

- Developer dễ đặt `email` hoặc `documentId` vào context.
- Thread pool có thể reuse thread nếu context không clear đúng.
- Async tasks có thể copy context ngoài phạm vi hoặc bỏ mất correlation.
- Error handler có thể log toàn bộ MDC.
- Trace baggage có thể đi qua service/recipient không dự kiến.
- Context tự sinh từ HTTP headers không được tin là authoritative identity.

### Mẫu nguyên tắc

1. Allowlist keys, chỉ `requestRef`, `traceId`, `routeTemplate` và refs đã review khi cần.
2. Resolve identity từ server/authn, không mù quáng tin user-supplied baggage.
3. Dùng scope/try-finally để clear MDC.
4. Với async/reactive systems, dùng context propagation phù hợp framework, không assume thread-local luôn đúng.
5. Không thêm mọi metadata security vào context nếu downstream exporter không đủ quyền.
6. Test concurrency, thread reuse, error paths và delayed callbacks.

Một MDC đã được clear sau request không xóa bản sao cũ tại log collector; đó chỉ là vệ sinh runtime.

## 19. Framework/SDK logging và debug switch

Không chỉ developer tạo logs. Một số cấu hình debug/wire logging có thể capture body và headers. Những nơi cần kiểm:

| Nơi | Điểm rủi ro |
| --- | --- |
| HTTP server access logger | Raw URL/query, headers |
| Servlet filter/request wrapper | Body cached, response copy |
| Spring MVC exception resolver | Validation errors, values |
| WebClient/HTTP client wiretap | Full payload/header trên outbound |
| ORM/JDBC debug | SQL bind values, raw where params |
| Messaging SDK | Message keys/values, retry/DLQ |
| Auth library | Tokens, cookies, claims |
| Cloud SDK | Signed URL và request metadata |
| AI SDK/tracing agent | Prompt, tool result, response |
| Error tracking SDK | User context, breadcrumbs, attachments |
| APM auto-instrumentation | Span attributes, db statement, http target |
| Proxy/WAF/CDN | URLs, headers và request/response capture |

### Nguyên tắc thay đổi cấu hình

- Kiểm defaults trong môi trường thực và theo phiên bản.
- Không bật global `TRACE`/wiretap trên production chỉ để tìm một lỗi.
- Có workflow **time-bounded, scoped, approved** khi thực sự cần diagnostic sâu.
- Tránh raw capture ngay cả trong chế độ debug; thu event code/synthetic reproducer nếu được.
- Review log destination/vendor, retention và quyền trước khi bật.
- Sau khi tắt phải đối soát copies đã sinh, không mặc định raw data tự biến mất.

## 20. Nên đặt redaction ở đâu trong pipeline?

Mục tiêu tốt nhất là **raw PII không đi vào pipeline telemetry**. Trong thực tế cần nhiều lớp:

```mermaid
flowchart LR
  A["Dữ liệu nghiệp vụ"] --> B["App: event allowlist, omit raw"]
  B --> C["Logger/formatter: controlled schema"]
  C --> D["Agent: filter local buffer"]
  D --> E["Collector: validate/scrub/drop"]
  E --> F["Export gateway: route + contract"]
  F --> G["SIEM / APM / log SaaS"]
  G --> H["Alerts / tickets / backups"]
  P["Policy + classification + purpose"] --> B
  P --> E
  P --> F
  T["Synthetic tests / violation monitor"] -.-> B
  T -.-> E
  T -.-> H
```

### Defense in depth theo điểm chặn

| Điểm | Ưu thế | Giới hạn |
| --- | --- | --- |
| Application event builder | Có context field/purpose; loại raw trước khi serialize | Không bao phủ SDK tự phát logs |
| Logger wrapper/appender | Áp chuẩn cho developer logs | Logger bên thứ ba hoặc side-channel có thể bypass |
| Host/sidecar agent | Thấy stdout, file stream | Raw đã nằm trong stdout/local disk/buffer |
| Collector | Có thể lọc nhiều nguồn theo schema | Không thấy dòng đi thẳng tới vendor khác |
| Egress gateway | Hạn destination và output format | Có thể không phân tích được payload mã hóa |
| SIEM/vendor ingest | Chặn/giảm dữ liệu trước index theo khả năng | Raw có thể đã đi tới provider |
| Dashboard/export | Ngăn hiển thị/tiếp tục chia sẻ | Không xóa source raw |
| Retention/deletion job | Giảm tồn tại trong thời gian dài | Khó loại chọn lọc khỏi immutable backup |

**Không dùng collector redaction để biện minh cho việc ứng dụng chủ động ghi raw.** Bản raw có thể tồn tại ở terminal, node buffer, dead-letter queue hoặc vendor khác trước khi lọc.

## 21. Regex masking: hữu ích nhưng không đủ

Regex có thể phát hiện những pattern tương đối ổn định như email hoặc số điện thoại theo format đã biết. Nhưng:

- Số điện thoại ở nhiều quốc gia có nhiều cách viết, tiền tố, dấu cách.
- Email có Unicode, quoted local part, case, encoding và hình thức lạ.
- Giá trị định danh có thể là URL-encoded, Base64, JSON-escaped hoặc bị tách nhiều đoạn.
- Ảnh/scan, PDF, OCR kém chất lượng hoặc audio không phải text đơn giản.
- Free text có PII gián tiếp không khớp regex.
- Pattern có thể match nhầm ID synthetic, version, số ticket.
- Log đa dòng/truncated input có thể chia một token thành nhiều phần.
- Redaction trên **chuỗi đã format** làm mất field context; bỏ sót hoặc che sai.
- Regex phức tạp có thể có hiệu năng kém hoặc ReDoS nếu áp lên dữ liệu không tin cậy.
- Values ngắn/entropy thấp không có pattern rõ.
- Log producer có thể gửi trước khi regex ở collector chạy.

### Quy tắc

**Regex ở lớp cuối là safety net**, không phải nguồn quyết định danh sách field được phép. Ưu tiên structured fields với **schema/category** và chỉ cho phép fields an toàn đi ra.

### Detector có hai kiểu lỗi

| Lỗi | Ví dụ | Cách ứng phó |
| --- | --- | --- |
| False positive | Synthetic ticket `CASE-100-020` trông như ID | Review theo field/category, không tắt DLP toàn hệ |
| False negative | Email ở dạng URL encoded hoặc embedded PDF text | Kiểm source context, không tin “không match = an toàn” |

Một rule được tuning để giảm false positive phải **có owner, version, test, scope và rollback**. Không tạo `ALLOW_ALL` cho toàn bộ một service vì một fixture bị chặn.

## 22. Thứ tự parse, classify, transform và serialize

Một cách xử lý structured event an toàn hơn:

1. **Resolve event type** từ enum/call site đã kiểm soát.
2. **Select allowed fields** từ policy/schema tương ứng purpose.
3. **Validate source và field categories** (PII, secret, metadata).
4. **Normalize đúng định dạng đã biết** khi cần, tránh tự decode recursive vô hạn.
5. **Omit hoặc transform** theo rule của từng field trước khi serialize.
6. **Validate types, maxLength, nested depth và output size**.
7. **Serialize thành structured JSON** theo schema version.
8. **Apply collector scrub/fallback detection** ở lớp sau.
9. **Route** theo tenant/classification/recipient đã duyệt.
10. **Verify** không xuất raw ở stdout, collector, vendor, alert và backup trong tests.

### Parse raw message rồi mask có nhược điểm

Ví dụ:

```text
Raw: "Failed to read account demo.user@example.test (token=abc...)"
Regex-mask: "Failed to read account [EMAIL] (token=abc...)"
```

Email được che nhưng token còn. Nếu token đổi format/label, detector cũng có thể bỏ. Thay thế:

```json
{
  "eventType": "account_lookup_failed",
  "reasonCode": "DEPENDENCY_UNAVAILABLE",
  "retryable": true,
  "requestRef": "REQ-DEMO-107"
}
```

**Lý tưởng là không bao giờ cần parse lại free text chứa raw business data**.

## 23. Policy YAML cho Mask PII trong log

Mẫu sau diễn tả **ý định thiết kế**, không phải cấu hình trực tiếp của Logback, OpenTelemetry Collector, SIEM hoặc cloud provider.

```yaml
pii_logging_policy:
  policy_id: LOG-PII-MINIMIZATION-V1
  state: DRAFT_FOR_REVIEW
  owner_role: privacy-and-observability-owner
  service_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  processing_activity_ref: ACT-APPLICATION-OBSERVABILITY

  objectives:
    - operational_diagnostics
    - approved_security_audit
    - reliability_monitoring

  defaults:
    record_request_body: false
    record_response_body: false
    record_authorization_header: false
    record_cookies: false
    record_raw_query_values: false
    record_database_bind_values: false
    record_ai_prompt_and_tool_payload: false
    record_exception_message_untrusted: false
    allow_arbitrary_key_value_fields: false
    unknown_field_action: DROP_AND_COUNT_METADATA

  classification:
    source_labels_required_for_restricted_assets: true
    direct_identifiers: omit
    secrets: omit
    free_text: omit_by_default
    opaque_ids: allow_only_if_purpose_approved
    masked_values_not_assumed_anonymous: true

  event_contracts:
    - event_type: ocr_processing_failed
      schema_version: 1
      allowed_fields:
        - eventType
        - schemaVersion
        - requestRef
        - jobRef
        - reasonCode
        - retryable
        - durationMs
      forbidden_fields:
        - rawOcrText
        - imageBase64
        - email
        - token
        - requestBody

    - event_type: case_access_denied
      schema_version: 1
      allowed_fields:
        - eventType
        - schemaVersion
        - requestRef
        - tenantRef
        - actorRef
        - policyRef
        - reasonCode
      resource_scope_required: true

  transport:
    require_approved_destinations: true
    forbid_unknown_exporters: true
    enforce_encryption_in_transit: true
    local_agent_buffer_retention_ref: LOG-BUFFER-RETENTION
    collector_schema_validation_required: true
    collector_scrub_as_defense_in_depth: true

  access:
    operational_view: aggregate_and_scoped_metadata
    restricted_evidence_view: approved_case_only
    bulk_export_requires_approval: true
    cross_tenant_query: forbidden

  lifecycle:
    hot_retention_policy_ref: OPERATIONAL-LOG-RETENTION
    cold_retention_policy_ref: LOG-ARCHIVE-RETENTION
    backup_retention_policy_ref: LOG-BACKUP-RETENTION
    deletion_and_hold_review_required: true
    vendor_and_processor_copy_review_required: true

  verification:
    synthetic_canary_tests: required
    direct_sdk_bypass_tests: required
    cross_sink_search: required
    detect_unknown_fields: required
    monitor_schema_drift: required

  governance:
    reviewer_role: privacy-security-sre
    approval_ref: null
    last_test_ref: null
```

### Diễn giải các dòng quan trọng

- `unknown_field_action: DROP_AND_COUNT_METADATA` là logic mong muốn **khi có event schema**, không hàm ý mọi logging platform hiểu dòng đó.
- `opaque_ids` vẫn có thể liên kết đến subject. Chỉ ghi khi thật cần, scope và quyền hợp lệ.
- `collector_scrub_as_defense_in_depth`: lớp này không thay minimization trong app.
- `hot/cold/backup` cần retention tách biệt; không được suy rằng xóa hot index là đã xóa cold archive.
- `approval_ref: null`: policy mẫu chưa được duyệt để chạy production.

## 24. JSON Schema chặn arbitrary raw field

Schema ví dụ cho event OCR lỗi:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OcrFailureLogEventV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventType",
    "schemaVersion",
    "requestRef",
    "jobRef",
    "reasonCode",
    "retryable"
  ],
  "properties": {
    "eventType": {"const": "ocr_processing_failed"},
    "schemaVersion": {"const": 1},
    "requestRef": {"type": "string", "maxLength": 80},
    "jobRef": {"type": "string", "maxLength": 80},
    "reasonCode": {
      "enum": ["OCR_TIMEOUT", "BAD_PROVIDER_RESPONSE", "RATE_LIMIT"]
    },
    "retryable": {"type": "boolean"},
    "durationMs": {"type": "integer", "minimum": 0}
  }
}
```

### Những giới hạn

- `additionalProperties: false` **chỉ có tác dụng khi validator thật chạy**.
- `requestRef` và `jobRef` có thể bị client cố tình nhét email hoặc PII; cần backend-generated IDs hoặc kiểm format.
- Schema không tự bảo vệ logs từ thư viện khác, println, SQL debugging hoặc tracing.
- Khi validation fail, **không log toàn bộ rejected event**. Chỉ ghi schemaVersion, producerRef đã tin cậy, reasonCode và field name từ allowlist.
- Schema chưa xác thực liệu event này thuộc tenant, subject hoặc purpose được phép; cần authorization và processing scope ở nguồn.
- JSON Schema nói “allowed fields”, nhưng việc chỉ xây DTO an toàn **trước khi serialize** thường tốt hơn việc serialize full entity rồi lọc.

## 25. Java/Spring Boot: thay `toString()` bằng event DTO

Ví dụ nguy hiểm:

```java
// Anti-pattern: có thể serialise email, phone, image, token.
log.debug("profile request={}", request);
log.info("OCR response={}", providerResponse);
log.error("failed for user={}", userEntity);
```

Một record chứa đúng dữ liệu vận hành:

```java
package example.logging;

public record OcrFailureEvent(
    String eventType,
    int schemaVersion,
    String requestRef,
    String jobRef,
    String reasonCode,
    boolean retryable,
    long durationMs
) {
    public static OcrFailureEvent timeout(
        String requestRef, String jobRef, long durationMs
    ) {
        return new OcrFailureEvent(
            "ocr_processing_failed",
            1,
            requestRef,
            jobRef,
            "OCR_TIMEOUT",
            true,
            durationMs
        );
    }
}
```

Trong ứng dụng dùng SLF4J, có thể log các trường cụ thể:

```java
package example.logging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OcrJobLogger {
    private static final Logger LOG =
        LoggerFactory.getLogger(OcrJobLogger.class);

    public void recordTimeout(OcrFailureEvent event) {
        // Chỉ truyền fields đã được allowlist và xác minh nguồn.
        LOG.warn(
            "event={} schema={} requestRef={} jobRef={} " +
            "reason={} retryable={} durationMs={}",
            event.eventType(),
            event.schemaVersion(),
            event.requestRef(),
            event.jobRef(),
            event.reasonCode(),
            event.retryable(),
            event.durationMs()
        );
    }
}
```

**Giới hạn:** `requestRef`/`jobRef` trong ví dụ phải là giá trị được hệ thống tạo hoặc xác minh, không phải chuỗi người dùng gửi tự do. Để có structured JSON thực sự, cần cấu hình formatter/provider có field contract phù hợp; một câu SLF4J parameterized theo dạng text như trên **không tự trở thành JSON**.

### Không gọi `log.info("{}", event)` vô điều kiện

Record có `toString()` sinh tự động. Nếu sau này developer thêm field `rawOcrText` vào record, log toàn object sẽ bắt đầu leak mà compiler không cảnh báo. Log **explicit fields** hoặc dùng structured event builder với schema cố định, contract tests và code review.

## 26. Java: exception mapping không lộ raw input

Một controller/service có thể bắt lỗi từ provider. Không tin exception message vì SDK có thể đính response body, URL, query hoặc header.

```java
package example.logging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class ProviderFailureObserver {
    private static final Logger LOG =
        LoggerFactory.getLogger(ProviderFailureObserver.class);

    public void onFailure(
        String generatedJobRef,
        long elapsedMs,
        Throwable ignoredRawProviderError
    ) {
        // Không serialize Throwable/message/cause mặc định.
        LOG.warn(
            "event=provider_request_failed jobRef={} reasonCode={} elapsedMs={}",
            generatedJobRef,
            "UPSTREAM_ERROR",
            elapsedMs
        );
    }
}
```

### Không phủ nhận nhu cầu điều tra

Trong một số incident, một trace có stack sau khi kiểm soát nội dung sẽ hữu ích. Giải pháp là **kênh restricted có scope và TTL**, chọn exceptions an toàn hoặc tái hiện bằng synthetic data. Tránh ghi full `Throwable` vào mọi sink production trước khi biết message/cause của SDK có chứa raw.

### Validation errors trong Spring

Không ghi `BindingResult`/`FieldError.getRejectedValue()` vào logs. Chỉ lấy tên trường từ một allowlist và **error code** đã định nghĩa. Ví dụ `validation_failed field=contact_email rule=FORMAT` hữu ích hơn raw email sai định dạng.

## 27. Python: typed/allowlisted logging event

Python `logging` cũng có thể ghi PII nếu dùng `f-string` trên object hoặc `exc_info` tùy ngữ cảnh. Ví dụ sau minh họa **chọn field và validate event**, không xử lý mọi loại log framework.

```python
import json
from typing import Any

ALLOWED_FIELDS = frozenset({
    "eventType",
    "schemaVersion",
    "requestRef",
    "jobRef",
    "reasonCode",
    "retryable",
    "durationMs",
})

ALLOWED_REASON_CODES = {
    "OCR_TIMEOUT",
    "BAD_PROVIDER_RESPONSE",
    "RATE_LIMIT",
}

def safe_event(event: dict[str, Any]) -> str:
    # Fail closed: không tự cho field mới đi vào log.
    extras = set(event) - ALLOWED_FIELDS
    if extras:
        raise ValueError("UNKNOWN_EVENT_FIELDS")

    if event.get("eventType") != "ocr_processing_failed":
        raise ValueError("UNKNOWN_EVENT_TYPE")
    if event.get("schemaVersion") != 1:
        raise ValueError("INVALID_SCHEMA_VERSION")
    if event.get("reasonCode") not in ALLOWED_REASON_CODES:
        raise ValueError("INVALID_REASON_CODE")

    # Ví dụ đơn giản: production cần validate refs, types,
    # field length, identity ownership và recipient policy.
    return json.dumps(
        {key: event[key] for key in sorted(event)},
        ensure_ascii=False,
        separators=(",", ":"),
    )

synthetic = {
    "eventType": "ocr_processing_failed",
    "schemaVersion": 1,
    "requestRef": "REQ-DEMO-104",
    "jobRef": "JOB-DEMO-104",
    "reasonCode": "OCR_TIMEOUT",
    "retryable": True,
    "durationMs": 1240,
}

assert "demo.user@example.test" not in safe_event(synthetic)
assert "imageBase64" not in safe_event(synthetic)
```

### Đừng log lỗi validate bằng cách dump input

```python
try:
    safe_event({"eventType": "ocr_processing_failed",
                "rawOcrText": "SYNTHETIC_IDENTITY_CANARY"})
except ValueError as error:
    # Chỉ in reason code cố định, KHÔNG in cả input event.
    print("log_contract_violation:", str(error))
```

Hàm này vẫn **không phải security boundary toàn diện**: caller có thể đưa PII vào `requestRef` hoặc tự gọi logger khác. Production cần validate giá trị, enforce interface, kiểm sinks và quyền. Với Python, chú ý cả `logging.exception(...)` vì thường gắn traceback/exception chain.

## 28. OpenTelemetry Collector: layer lọc có giới hạn

Một collector có thể thực hiện filtering, attribute removal/transformation hoặc routing. Cần dùng cấu hình **đúng phiên bản collector/distribution** và test từng pipeline logs/traces/metrics.

### Pseudoconfiguration mô tả ý định

```yaml
# SƠ ĐỒ MINH HỌA; KHÔNG PHẢI CẤU HÌNH OTEL COLLECTOR CHẠY TRỰC TIẾP.
telemetry_policy_pipeline:
  receivers:
    - application_structured_events
    - framework_traces
    - approved_metrics

  processors_in_order:
    - authenticate_source_and_tag_owner
    - validate_event_schema
    - drop_disallowed_fields
    - remove_auth_headers_and_cookies
    - sanitize_untrusted_exception_attributes
    - normalize_route_template
    - limit_attribute_lengths_and_cardinality
    - route_by_classification_and_purpose

  exporters:
    - approved_operational_log_sink
    - approved_restricted_audit_sink

  exception_handling:
    unknown_schema: quarantine_metadata_only
    unknown_exporter: deny
    raw_payload_in_error_log: forbidden
```

**Không copy khối YAML này vào file collector production.** Để triển khai thực, phải chọn processors/OTTL expressions và semantic attributes được hỗ trợ bởi phiên bản đang dùng, kiểm thứ tự xử lý và xác minh agent/exporter khác không bypass. Đặc biệt, collector chỉ nhìn thấy những gì đi qua nó; **đã có raw ở stdout/local buffer thì filter tại collector không thể xóa thời điểm rò đó**.

### Các đường cần test riêng

- Logs generated by application.
- Logs generated by framework/agent.
- Traces và span events.
- Metrics resource/attribute labels.
- OTLP retry queue/WAL/persistent storage.
- Telemetry vendor auto-capture.
- Error/failure paths khi collector processor crash.
- Network egress từ SDK chạy trực tiếp sang vendor.

## 29. Redaction ở formatter/appender và giới hạn kỹ thuật

Một logback formatter có thể filter field types theo config. Nhưng nếu log message ban đầu là chuỗi free-text `"password=secret"` thì schema allowlist không còn đủ context.

### Rủi ro

- Regex replace trên raw text là fallback, dễ thiếu format và mất hiệu năng.
- Masker có thể thao tác sau khi async queue đã ghi raw.
- Stack trace hoặc MDC được formatter thêm sau phase scrub.
- Một appender log raw sang file trước khi appender remote mask.
- Trường thông tin bị trộn trong nested JSON/list, parser sai.
- Sanitizer fail nhưng appender tiếp tục forward raw.
- Khác biệt giữa debug, warning, error appenders.
- Bypass bởi `System.out.println`, native libraries, sidecar.
- Logging exception trong chính sanitizer lại chứa raw data.

### Nguyên tắc fail-safe

Nếu một event không thể được bảo đảm đúng contract và phân loại, **đừng forward raw tới sink thông thường**. Có thể drop event, ghi counter/metadata-only violation và mở review, tùy mức ưu tiên và nghĩa vụ audit. Đối với security audit bắt buộc, thiết kế một đường ghi **schema-controlled, durable** ngay từ nguồn thay vì dựa vào raw fallback.

## 30. Sanitizer bị lỗi thì hệ thống nên làm gì?

Không có một hành vi áp dụng cho mọi loại log:

| Event | Khi sanitizer/collector lỗi | Yêu cầu |
| --- | --- | --- |
| Debug info | Drop thay vì dump raw | Count và monitor |
| App operations | Giữ event code tối thiểu nếu có | Không log raw payload |
| Access decision/security audit | Durable schema-controlled path hoặc fail theo chính sách rủi ro | Không bỏ chứng cứ quan trọng im lặng |
| Incident evidence | Restricted storage có approval và access controls | Không phát tán chung |
| Metrics | Chỉ giữ low-cardinality allowed labels | Không tạo labels từ input |
| Vendor OTLP export | Retry/backoff có bounded buffer và retention | Không gửi raw vào DLQ khác |
| Unknown event schema | Reject/quarantine metadata-only | Không serialize toàn event vào lỗi |

### Trade-off quan trọng

Không được tuyên bố mọi log đều có thể drop vô điều kiện: một số sự kiện bảo mật bắt buộc phải giữ để phát hiện/điều tra. Cách giải quyết là **thiết kế event security đúng field từ đầu**, không dùng full raw data để “bảo đảm audit”.

Nếu collector chết, cần biết app có fallback sang file raw, stdout raw hoặc vendor direct hay không. Failure-mode tests quan trọng ngang happy-path.

## 31. Log pipelines: local buffers, retry, queues và DLQ

Log có thể tồn tại ở nhiều lớp trước khi tới hệ search:

- stdout/stderr và container runtime log.
- Rotating files trên host.
- Filebeat/Fluent Bit/collector local buffer.
- OTLP exporter retry/persistent queue.
- Kafka topics, log ingestion broker, dead-letter queues.
- HTTP proxy/reverse proxy transient logs.
- Index shards, replicas và query caches.
- Cold object archive.
- APM vendor ingestion và retention.
- Alert email, chat bot, issue tracker.
- Backup/snapshot của chính các thành phần đó.

### Điều kiện quan trọng

- Nếu app không ghi raw, rủi ro ở các tầng sau giảm đáng kể.
- Nếu một raw log đã đi vào local disk, chỉ filter ở cloud index là **quá muộn để nói nó chưa được lưu**.
- Retry queue/DLQ có thể giữ **bản nội dung trước khi redact** tùy thứ tự xử lý.
- Khi sửa collector rule, phải đánh giá **bản cũ đang buffer** có còn raw không.
- Có TTL/owner/access/retention cho transient log buffers.
- Không dùng untrusted message body làm partition key, message key hoặc log filename.
- Replaying old messages vào sink mới cần kiểm lại policy, không làm PII xuất hiện.
- Schema validator fail không được gửi toàn rejected payload vào một “error topic” rộng quyền.

## 32. SIEM, APM, alert, ticket và dashboard là recipient

Khi log platform phát cảnh báo, dữ liệu lại có đường chia sẻ mới.

### Một event có thể lan ra

```mermaid
flowchart TD
  APP["Application log"] --> COL["Collector"]
  COL --> SIEM["SIEM/APM"]
  SIEM --> AL["Alert rules"]
  AL --> EMAIL["Email / chat"]
  AL --> ISSUE["Incident ticket"]
  SIEM --> DASH["Search / dashboard"]
  DASH --> CSV["CSV/PDF export"]
  SIEM --> ARCH["Archive / backup"]
  EMAIL --> RECIP["External recipients"]
  ISSUE --> RECIP
  CSV --> RECIP
  ARCH --> REST["Restore/test"]
```

### Chính sách sharing cho telemetry

- Mọi destination/processor phải được duyệt theo purpose.
- Không đính full raw log trong alert mặc định.
- Alert templates chỉ dùng allowlisted reason codes, counts và refs.
- Ticket descriptions không copy request bodies hoặc screenshots chứa PII ngoài scope.
- Search index permissions nên có tenant/project segmentation.
- Bulk export có entitlement và approval khác quyền view.
- Dashboard screenshots có thể chứa linkable IDs; quản trị need-to-know.
- Log provider và subcontractors có retention/deletion/backup terms.
- Thu hồi dashboard permission không tự xóa CSV đã tải hoặc email đã gửi.

**Log đã mask trước khi nhập SIEM vẫn có thể chứa metadata nhạy cảm.** DLP và access control vẫn cần tại đích.

## 33. Retention và xóa log đã mask

Một event masked **không mặc nhiên được giữ mãi mãi**. Cần phân biệt:

| Tài sản | Retention cần xem |
| --- | --- |
| Application hot logs | Mục đích xử lý lỗi gần đây |
| Long-term audit | Nghĩa vụ kiểm toán, least-privilege |
| Security incident evidence | Case-specific scope và hold |
| APM traces | Debug/reliability, thường cần ít hơn raw business history |
| Metrics | Aggregate/label cardinality, disclosure risk |
| Local agent buffers | Temporary TTL, disk cleanup |
| DLQ/retry logs | Failure recovery và privacy controls |
| SIEM cold archive | Vùng lưu, người đọc, thời hạn |
| Vendor SaaS copies | Contract và subprocessor |
| Backup của logs | Retention lock/restore reconciliation |
| Incident ticket/alert | Bản sao metadata/payload, quyền và expiry |

### Xóa hot index không xóa mọi bản

Log đã đi qua email alert, ticket, cold archive, vendor backup và test clone thì phải review từng target. Không thể suy từ `DELETE index` rằng mọi bản của raw PII đã biến mất.

### Audit logs có thể cần căn cứ giữ riêng

Không tự xóa chứng cứ bảo mật đang có nghĩa vụ giữ để “xử lý PII” nếu chưa được review. Giải pháp là **thu thập audit đúng metadata từ đầu**, restrict access, hạn lưu hợp lệ và xử lý bản raw lỗi theo quy trình có thẩm quyền.

## 34. Backup/restore của telemetry và recontamination

Nếu source logs đã được scrub trong hot index nhưng backup cũ chứa raw, restore có thể **đưa PII trở lại**. Điều này tương tự dữ liệu nghiệp vụ.

### Restore runbook

1. Xác định backup/snapshot/log archive và classification.
2. Restore trong môi trường cách ly.
3. Áp current retention/deletion/hold decisions phù hợp.
4. Không mở search/alert/export/analytics ngay khi data được restore.
5. Dò raw canaries/test patterns và known incident scope có quyền.
6. Reprocess/redact hoặc quarantine nội dung không còn được phép.
7. Apply tenant ACL, approved recipients và policy version.
8. Chỉ release khi verification/evidence phù hợp.
9. Dọn restore-test clones, local buffers và artifacts theo TTL.

### Không tái ingest raw từ DLQ

Một replay job có thể lấy raw logs từ dead-letter queue và gửi vào SIEM mới, **bỏ qua sanitizer hiện hành**. Re-evaluate event schema và redaction at re-ingest, đồng thời không dựa vào việc body đã được scrub trước đây nếu pipeline version khác.

## 35. PII trong dữ liệu test và phát triển

Một dev có thể copy production profile để tái hiện bug và ghi console log, làm PII xuất hiện ở:

- Terminal history, IDE logs.
- CI pipeline output và test report artifacts.
- Screenshot, support chat, issue tracker.
- Container volumes, local DB snapshots.
- APM staging workspace.
- Error tracking project.
- Synthetic replay service bị cấu hình sai recipient.

### Ưu tiên theo thứ tự

1. Dùng synthetic fixtures có format/edge-case phù hợp.
2. Dùng fake emails domain `example.test`, fake token, fake identity placeholder.
3. Tạo test scenarios cho Unicode, malformed JSON, arrays, nested objects.
4. Không đưa real secret hoặc ID production vào snapshot để “test masker”.
5. Nếu có exception được duyệt cần production-derived data, hạn scope, transformation, access, retention và vendor.
6. Dọn artifacts/local logs của test environment, không coi “test” là nơi miễn privacy.
7. Kiểm CI logging và auto-upload test results lên SaaS.

**Synthetic fixture chứa chuỗi trông giống PII** là hợp lý để test detector, nhưng phải xác định rõ không phải thông tin người thật; không dùng ảnh giấy tờ thật.

## 36. Logging policy theo data category và mục đích

Một policy chung “mask tất cả số” thường gây false positives, mất thông tin và vẫn rò dữ liệu phi cấu trúc.

| Category | Mục đích log thông thường | Hành vi tham khảo |
| --- | --- | --- |
| Email/phone | Hiếm khi cần raw | Omit; chỉ ghi channel/opaque ref |
| Họ tên, địa chỉ | Không cần để đo timeout | Omit |
| Identity document, OCR | Tuyệt đối không log raw mặc định | Omit và kiểm SDK |
| Password/token/cookie/key | Không có mục đích debug chính đáng trong log chung | Omit/redact toàn phần |
| IP/device ID | Có thể cần security/rate-limit | Hạn precision, quyền/retention |
| Customer/case ID | Có thể cần correlation | Scoped opaque refs, IAM |
| API route | Cần aggregation | Route template, không dynamic values |
| Query/search text | Có thể chứa nhạy cảm | Log search type/count, không raw |
| SQL | Cần performance analysis | Operation/template; không bind values |
| AI prompt/response | Có thể chứa raw user/processor data | Không capture mặc định; restricted workflow |
| Exception | Cần reason/stage | Code + bounded metadata |
| Amount/transaction | Có thể là business confidential | Aggregate/category theo use case |
| Aggregated metrics | Hữu ích vận hành | Tránh small-group leakage |
| Audit decision | Cần accountability | Actor/action/resource/policy/outcome theo scope |

Phải xác định **bên nhận, purpose, field scope và retention** cho từng event category, không chỉ một flag `mask=true`.

## 37. Operational logs và security audit logs không giống nhau

| Đặc điểm | Operational logs | Security/audit evidence |
| --- | --- | --- |
| Mục đích | Debug, reliability, performance | Accountability, điều tra và kiểm soát quyền |
| Tần suất | Có thể cao, noisy | Chọn sự kiện có ý nghĩa |
| Field set | Error code, duration, route, jobRef | Actor/action/resource/tenant/policy/outcome |
| Raw payload | Không cần trong phần lớn trường hợp | Cũng không mặc định cần |
| Integrity | Cần để debug | Thường cần provenance/tamper evidence cao hơn |
| Retention | Theo nhu cầu vận hành | Theo purpose/nghĩa vụ riêng |
| Quyền đọc | SRE/dev theo scope | Security/privacy/audit theo thẩm quyền |
| Deletion review | Bản log hết hạn | Nghĩa vụ evidence/hold có thể khác |
| False positive risk | Có thể drop debug event | Không được âm thầm bỏ sự kiện bắt buộc |

### Một audit log an toàn ví dụ

```json
{
  "eventType": "restricted_document_access_denied",
  "eventRef": "AUDIT-DEMO-103",
  "actorRef": "ACTOR-DEMO-08",
  "resourceRef": "DOC-DEMO-104",
  "tenantRef": "TENANT-DEMO-A",
  "action": "read_document",
  "policyRef": "DOC-ACCESS-V3",
  "reasonCode": "UNASSIGNED_CASE",
  "outcome": "DENY",
  "occurredAt": "2026-11-30T10:35:00+07:00"
}
```

Event này có thể giúp kiểm toán, nhưng các refs vẫn có khả năng linkable. **Không log nội dung tài liệu bị từ chối** hoặc credential trong audit. Tính toàn vẹn, thời gian và retention còn phải được thiết kế theo mục tiêu cụ thể.

## 38. Quy trình ứng phó khi phát hiện PII trong log

Phát hiện PII hoặc secret trong telemetry là một **sự kiện về dữ liệu và quyền truy cập**, không chỉ là lỗi format. Mục tiêu là **ngăn ghi mới, hạn chế phát tán, đánh giá phạm vi, xử lý bản sao và tránh tạo thêm raw copies khi điều tra**.

### Runbook đề xuất

1. **Xác nhận có rò:** loại dữ liệu, nguồn, log stream, event/schema version, thời điểm, classification và use case.
2. **Khoanh vùng:** service/build, request path, SDK/collector config, event count, tenants, recipients và time window.
3. **Chặn ghi mới:** sửa logger/contract, tắt diagnostic mode hoặc vô hiệu exporter chưa duyệt theo cơ chế an toàn.
4. **Hạn chế quyền:** log index, dashboard, alerts, tickets, local buffers, exports và vendor copy.
5. **Xử lý secret có khả năng cấp quyền:** phối hợp credential owner để revoke/rotate và đánh giá hoạt động sử dụng trái phép; không coi masking sau sự cố là đã vô hiệu token.
6. **Tìm bản sao:** stdout/files, collector buffers, queues/DLQ, SIEM hot/cold, APM, emails, ticket attachments, backups và test datasets.
7. **Bảo vệ chứng cứ hợp lệ:** metadata tối thiểu; restricted evidence có approval/hold khi cần, không copy raw log sang kênh chung.
8. **Quyết định xử lý từng target:** remove, redact, quarantine, restrict, retention expiry, processor notification, backup lifecycle — theo căn cứ.
9. **Xác minh:** kết quả mỗi target, phương pháp, time/ID, recipients chưa ACK và những bản không kiểm được.
10. **Đánh giá notification:** phối hợp security/privacy/legal theo dữ liệu, hợp đồng và quy định áp dụng; không tự gán thời hạn pháp lý mặc định.
11. **Regression test:** synthetic canary tại app/SDK/collector/alert/backup/restore, cả error paths.
12. **Hậu kiểm:** root cause, policy drift, ownership, metrics, lessons learned và cập nhật inventory.

### Không đưa PII vào ticket về PII

Một ticket ghi “đã phát hiện email của người X, ảnh giấy tờ Y, bearer token Z” kèm full screenshot/logs có thể **mở rộng phạm vi sự cố**. Ticket thông thường chỉ nên ghi incidentRef, serviceRef, dataCategory, severity, bounded time range và restricted evidenceRef.

### Trạng thái xử lý có thể phân biệt

| State | Ý nghĩa |
| --- | --- |
| `DETECTED` | Có tín hiệu rò, chưa xác minh toàn scope |
| `CONFIRMED` | Đã xác minh class/source |
| `NEW_LEAK_STOPPED` | Producer/pipeline không còn phát raw theo checks |
| `HOT_INDEX_REMEDIATED` | Hot index xử lý theo policy |
| `DERIVED_COPIES_PENDING` | Alert/ticket/export có thể còn |
| `PROCESSOR_ACK_PENDING` | Vendor chưa xác nhận xử lý |
| `BACKUP_CONTROLLED_PENDING_EXPIRY` | Backup còn dưới lifecycle được duyệt |
| `CLOSED_WITH_SCOPE` | Có đủ bằng chứng theo tiêu chí đóng, hạn chế rõ |

**`NEW_LEAK_STOPPED` không có nghĩa raw log cũ đã được xóa**, và `CLOSED_WITH_SCOPE` không được diễn đạt thành đã xóa mọi bản vật lý khi còn pending được phép.

## 39. Phát hiện sớm leakage và schema drift

Masking chỉ được duy trì nếu có kiểm soát khi hệ thống thay đổi.

### Những điểm cần giám sát

- Event type mới không có logging contract.
- Field mới xuất hiện sau release.
- Chuỗi log không parse được JSON hoặc vượt maxLength.
- Structured event bị fallback thành raw `toString()`.
- Framework auto-instrumentation thay đổi semantic attribute names.
- Log level debug/wiretap bật ở production.
- New vendor exporter hoặc destination không có approval.
- Regex detector match loại dữ liệu mới.
- Tỷ lệ PII canary/secret canary xuất ở sink không được phép.
- Metric cardinality tăng do labels từ dynamic values.
- Collector validation failures hoặc quarantine growth.
- Unknown source/instrumentation library emit logs.
- Incident alerts chứa raw PII.
- Local buffer/restore clone quá hạn.

### Sơ đồ phát hiện và khắc phục

```mermaid
flowchart TD
  PRODUCE["Release / event producer change"] --> CONTRACT["Schema + classification contract tests"]
  CONTRACT --> SINK["Synthetic pipeline checks tại từng sink"]
  SINK --> FIND{"Có raw/unknown fields?"}
  FIND -- "Có" --> BLOCK["Block/quarantine metadata-only + owner triage"]
  BLOCK --> FIX["Sửa nguồn, SDK, collector và contract"]
  FIX --> CONTRACT
  FIND -- "Không" --> OBS["Deploy có guardrails và metrics"]
  OBS --> DRIFT{"Schema drift / incident / raw canary?"}
  DRIFT -- "Có" --> BLOCK
  DRIFT -- "Không" --> REVIEW["Periodic access, retention, processor review"]
  REVIEW --> OBS
```

Không phải mọi detector match là incident thật; cần xác minh bối cảnh và không dùng raw log search dưới quyền rộng. Đồng thời, **detector không báo** cũng không bảo đảm mọi source, format và copy đều an toàn.

## 40. Bài kiểm thử chức năng và negative testing

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Ghi event OCR timeout từ DTO an toàn | Chỉ enum/references/duration được xuất |
| DTO được thêm `rawOcrText` | Schema/contract test fail, field bị loại |
| `requestRef` chứa email thay ID hệ thống | Validator reject/normalize không lộ raw |
| User nhập email trong dynamic path | Access log ghi route template |
| Query string có token | Không ghi full URL/query values |
| `Authorization` header | Không xuất token ở bất kỳ sink nào |
| `Cookie`, `Set-Cookie` | Omit hoàn toàn |
| `Referer` chứa signed URL | Không ghi nguyên value |
| Exception message chứa email | Log reasonCode, không raw exception |
| Error tracker tự thu request body | Tắt/kiểm scrub trước ingestion |
| ORM SQL bind logging được bật | Test fail, loại raw parameters |
| HTTP client wire logging | Không capture body/header chưa duyệt |
| AI SDK prompt chứa PII | Prompt/tool args không đi tới logs/traces |
| Trace baggage do client đặt email | Bị loại/không truyền tiếp |
| MDC từ request trước còn ở thread sau | Test fail, context được clear/scope đúng |
| Metrics label chứa `userId` | Không export, kiểm cardinality |
| Logger tự in object `toString()` | Code/contract test phát hiện |
| Collector nhận JSON unknown field | Drop/quarantine metadata-only |
| Invalid JSON có raw payload | Không log nguyên rejected input |
| Regex bỏ sót email encoded | Source allowlist vẫn ngăn raw |
| Regex false positive trên synthetic ticket | Tuning scoped, không allow-all |
| Collector crash | App/agent không fallback raw ra sink khác |
| Async buffer lưu raw trước scrub | Test fail ở local/queue sink |
| Direct SDK export bypass collector | Bị discovery/egress review phát hiện |
| APM alert copy event vào ticket | Chỉ metadata/refs được truyền |
| Search export theo actor không có quyền | Deny bulk export |
| SIEM của tenant A truy vấn B | Authorization chặn, không lộ existence |
| Hot index xóa raw nhưng cold còn | Pending reconciliation, không all-cleared |
| Backup restore reimport raw logs | Quarantine + policy/ledger/re-scrub |
| Log file local quá TTL | Cleanup/alert |
| DLP rule output chứa giá trị match | Test fail, alert không giữ raw |
| Token đã bị log trước khi redaction | Secret rotation/revoke review |
| Audit event thiếu policy version | Contract test fail hoặc review |
| Audit event dump rejected document | Test fail |
| Producer và collector schema lệch | Versioned compatibility/reject/alert |
| Unmanaged CI runner upload logs | Test fail; destination/retention review |
| Incident reviewer export restricted evidence | Chỉ theo scope/approval, có audit |
| Vendor ACK không bao phủ backup | Giữ trạng thái pending |
| New release thay HTTP instrumentation | Canary regression trên semantic attrs |

### Nhóm kiểm thử

1. **Unit:** event builder, field/category allowlists, bounded refs.
2. **Integration:** Spring/SDK/framework logger, HTTP/DB/AI client.
3. **Pipeline:** stdout, node agent, collector, retry/DLQ, exporter.
4. **Cross-sink:** index, APM/SIEM, ticket/email, cold archive, backup.
5. **Security:** secret omissions, authz, tenant isolation, export control.
6. **Lifecycle:** retention, deletion, vendor, backup restore.
7. **Failure:** malformed event, collector outage, storage full, duplicate/replay.

Một unit test kiểm `maskEmail()` **không chứng minh toàn hệ logging an toàn**.

## 41. Synthetic canary: kiểm từ nguồn đến sink

Dữ liệu giả dùng để kiểm đường rò:

```json
{
  "caseRef": "CASE-TEST-104",
  "email": "synthetic-log-user@example.test",
  "phone": "000-000-0123",
  "documentText": "SYNTHETIC_PII_CANARY_7V2",
  "token": "FAKE_TOKEN_CANARY_7V2",
  "requestRef": "REQ-TEST-104",
  "classification": "RESTRICTED_TEST"
}
```

**Không dùng email, token hoặc giấy tờ production thật trong canary.** Với số điện thoại giả, phải đảm bảo số liệu đã được tổ chức xác định là synthetic và không định tuyến cuộc gọi thực; mẫu `000-000-0123` ở đây không phải số liên hệ thực.

### Quy trình canary

1. Tạo test asset với nhãn `RESTRICTED_TEST` và test tenant.
2. Gửi synthetic request qua các đường HTTP/queue/SDK có kiểm soát.
3. Gây lỗi validation, timeout, exception, retry, queue DLQ.
4. Thu log sinks test ở **stdout, agent buffers, collector, SIEM, APM, alert, ticket, archive**.
5. Tìm chuỗi canary cả dạng raw, escaped, encoded hoặc truncated có liên quan.
6. Kiểm không có raw ở các nơi bị cấm; chỉ đúng fields metadata allowlisted.
7. Kiểm schema drift với new field và nested JSON.
8. Test collector outage và replay của các event trước policy change.
9. Test restore log archive từ snapshot cũ.
10. Ghi producer version, policy version, sink coverage, run ID, kết quả và giới hạn.

### Assertions mẫu

```text
GIVEN source OCR exception chứa SYNTHETIC_PII_CANARY_7V2
WHEN app ghi operational log và trace
THEN chỉ xuất reasonCode + jobRef + durationMs
 AND không có canary trong stdout, agent buffer và SIEM

GIVEN request có Authorization: Bearer FAKE_TOKEN_CANARY_7V2
WHEN server/SDK auto-instrumentation chạy
THEN token không xuất trong headers, exception, span, logs, alerts

GIVEN collector nhận unknown field 'documentText'
WHEN schema validation fail
THEN raw documentText không được gửi tới DLQ/alert
 AND chỉ metadata về vi phạm được ghi

GIVEN log cũ từ backup có raw canary
WHEN replay/reindex vào hệ mới
THEN không phục vụ search/export trước quarantine/reprocessing
 AND trạng thái cleanup có evidence

GIVEN user của tenant A truy vấn log refs tenant B
WHEN SIEM gateway kiểm authorization
THEN DENY và không lộ nội dung hoặc existence ngoài scope
```

### Đừng tự kết luận quá mức

Không tìm thấy canary có thể do **coverage chưa đủ, test generator không đi đúng đường, sink offline, retention quá ngắn hoặc detector tìm sai định dạng**. Ghi PASS chỉ cho những đường/phiên bản đã kiểm, ghi UNKNOWN khi không quan sát được.

## 42. Metrics theo dõi chất lượng masking

| Chỉ số | Ý nghĩa |
| --- | --- |
| `logging_contract_coverage` | Bao nhiêu event types có schema/owner? |
| `schema_unknown_field_count` | Producer thêm field không được duyệt |
| `raw_sensitive_canary_findings` | Kênh nào phát hiện synthetic raw? |
| `suspected_pii_detection_events` | Detector match cần review |
| `confirmed_pii_log_incidents` | Sự cố được xác nhận |
| `false_positive_review_rate` | Tỷ lệ detector nhầm |
| `false_negative_findings` | Rò qua đường không được detector bao phủ |
| `http_raw_url_attribute_findings` | Route/URL capture sai |
| `unapproved_log_exporters` | Kênh telemetry chưa duyệt |
| `log_validation_rejections` | Event không đạt contract |
| `metadata_only_quarantine_growth` | Vi phạm chưa xử lý |
| `telemetry_local_buffer_overdue` | Local files/queues giữ quá hạn |
| `metric_cardinality_by_label` | Dimension động, nguy cơ PII |
| `raw_content_in_alerts_or_tickets` | Bản sao ngoài SIEM |
| `restricted_evidence_access_anomalies` | Đọc/export evidence trái scope |
| `log_retention_overdue` | Hot/cold/backup giữ quá hạn |
| `processor_deletion_ack_pending` | Vendor chưa xác nhận |
| `backup_restore_recontamination` | Raw đã xóa xuất hiện lại sau restore |
| `logging_sanitizer_cpu_latency` | Hiệu năng của pipeline |
| `required_audit_event_delivery` | Có mất evidence bắt buộc khi lỗi sanitizer? |
| `legitimate_debug_resolution_rate` | Team vận hành vẫn chẩn đoán được lỗi? |

**Số lần redact cao không tự chứng minh an toàn.** Có thể chính vì app liên tục phát raw nên collector phải che nhiều. KPI cần thúc đẩy **giảm raw ở nguồn, coverage và hiệu quả tác vụ hợp lệ**, không thưởng cho việc tạo nhiều dữ liệu để detector bắt.

## 43. Hiệu năng, sampling và chi phí

Telemetry tốt cần đủ thông tin quan sát mà không làm ảnh hưởng ứng dụng.

### Rủi ro kỹ thuật

- Regex quá phức tạp trên log dài có thể tăng CPU/latency và ReDoS.
- Parse/serialize một JSON khổng lồ làm phát sinh memory pressure.
- Formatter tạo nhiều allocations và GC.
- Redaction sau khi string đã tạo vẫn có raw trong memory/async buffers.
- Thêm high-cardinality labels tăng chi phí metrics.
- Collector backpressure có thể làm queue, disk hoặc dropped logs.
- Sampling không bảo đảm PII bị loại khỏi các events được giữ.
- Staging data được cache khi xử lý rule.
- Logging quá nhiều events gây noise, dễ che sự kiện bảo mật quan trọng.

### Thiết kế phù hợp

1. Omit dữ liệu ngay khi xây event; giảm volume từ nguồn.
2. Dùng typed fields và bounded values thay parse lại free text.
3. Đặt size/depth/count limits cho event JSON.
4. Dùng safe pattern/detector libraries được review, bench với input ác ý.
5. Tách các loại logs theo purpose/classification và retention.
6. Xác định hành vi khi collector overload: drop debug, giữ audit schema-controlled theo yêu cầu.
7. Theo dõi CPU/memory/latency/quarantine/buffer backlog.
8. Đừng chọn sampling như một cơ chế masking; sample raw vẫn là raw.
9. Đánh giá downstream index/storage/egress cost và quyền.
10. Kiểm performance regression trong các ca Unicode, long string, nested maps và multiline exceptions.

## 44. Roles, review và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Quyết định fields cần cho purpose, nhãn nhạy cảm |
| **Application engineer** | Event allowlist, safe DTO, exception handling |
| **Platform/observability team** | Logger configuration, agent, collector, exporter, index |
| **Security** | Secrets, access, DLP detection, incident |
| **Privacy/governance** | PII minimization, processor/retention review |
| **SRE** | Reliability, error recovery, safe debugging |
| **Vendor/processor owner** | Destination, contract, retention/ACK, subprocessors |
| **Audit** | Integrity/evidence requirements và quyền |
| **Developer/tester** | Synthetic fixtures, negative/integration tests |
| **Retention owner** | Hot/cold/backup lifecycle, legal hold scope |

### Change control

Một PR thêm `log.debug("response={}", response)` không chỉ là một thay đổi độ chi tiết của telemetry. Nếu chứa PII, nó mở **một processing activity/copy path mới**. Do đó các thay đổi về logging schemas, HTTP capture, AI instrumentation và SIEM export cần review theo classification, data-flow và purpose.

## 45. Governance: quyền đọc, chia sẻ và retention

Một log đã được mask vẫn có thể có `actorRef`, `caseRef`, time, region và endpoint; tổ hợp có thể suy ra hành vi cá nhân.

### Những kiểm soát cần có

- Phân quyền theo **tenant, project, incident và purpose**, không chỉ “developer”.
- Audit truy cập restricted logs và bulk exports.
- Masked operational dashboards khác restricted incident evidence.
- Không tự cấp quyền log viewer toàn công ty cho mọi support agent.
- Alert/ticket/email có recipient được duyệt.
- Data residency/processor contract cho SIEM/APM SaaS.
- Retention hot, cold, queue, backup và local buffer độc lập.
- Khi source deletion/reclassification, xem các log/derived records có còn purpose và copy obligations không.
- Legal hold có owner/scope và review định kỳ; không là lệnh giữ mọi logs vô hạn.
- Khả năng xóa/giảm dữ liệu trong audit history phải cân nhắc nhu cầu chứng cứ hợp lệ.
- Sự kiện `revoke access` không tự xóa exports đã tải hoặc forwarded alerts.

**Giữ bằng chứng audit và tối thiểu hóa PII không mâu thuẫn nếu thiết kế đúng field và mục đích ngay từ đầu**; vấn đề xuất hiện khi full raw business payload được đóng gói thành “audit”.

## 46. Lộ trình triển khai kiểm soát log PII

### Giai đoạn A — Inventory và đánh giá hiện trạng

1. Liệt kê service, framework, SDK, APM, SIEM, proxies, mobile/frontend telemetry.
2. Map sinks, agents, local buffers, queues, alerts, archives, vendors và backups.
3. Gắn source data categories, classification, processing purpose và owner.
4. Tìm nơi có raw logging ở HTTP, exceptions, SQL, AI, logs/trace/metrics.
5. Rà quyền đọc/export, data residency, retention và contract.
6. Xác định top risk events và hợp đồng cần sửa ngay.

### Giai đoạn B — Data minimization trước logging

7. Định nghĩa event catalog và allowlisted field schemas.
8. Sửa ứng dụng để ghi **reason code, route template, count/duration, scoped refs**.
9. Tắt full body/header/prompt/SQL bind logging không cần.
10. Kiểm exception mapping, MDC/baggage và metric labels.
11. Chuẩn hóa SDK/framework config theo version thực.
12. Thiết kế strict fallback khi event unknown hoặc sanitizer fail.
13. Giữ audit events theo contract và quyền riêng.

### Giai đoạn C — Defense in depth

14. Áp validation/redaction ở logger/agent/collector khi phù hợp.
15. Chặn unapproved exporters và direct SDK egress.
16. Cấu hình SIEM/APM access, search, bulk export và alert templates.
17. Đặt lifecycle/retention cho buffers, logs, cold archive, vendor và backup.
18. Bảo vệ processor contract và incident evidence.
19. Tối ưu throughput, sampling và cardinality mà không giảm kiểm soát.

### Giai đoạn D — Test và vận hành

20. Chạy synthetic canary end-to-end qua error paths và distributed sinks.
21. Kiểm collector outage, retry, DLQ, restore, policy drift.
22. Đặt monitoring/alert cho raw findings, unknown fields, diagnostic mode.
23. Review incident copies đã tồn tại, xoay secrets nếu cần.
24. Rollout theo service và rủi ro; hỗ trợ developer debug qua đường hợp lệ.
25. Định kỳ rà khi thêm field, route, vendor, AI tool, framework hoặc metric label.

### Đừng chỉ dùng “log masker library”

Một library chỉ nhìn thấy các log đi qua nó; không kiểm framework wiretap, OTel exporter, proxy, local buffer, native crash dump hoặc vendor alerts. **Phải thiết kế kiểm soát theo data-flow thực tế**.

## 47. Những lỗi thiết kế thường gặp

1. **Chỉ regex email**, bỏ phone, free text, ảnh, secret.
2. **Serialize full request rồi redact**, raw đã có trong queue/buffer.
3. **Gắn `masked=true` rồi coi anonymous**.
4. **Mask một phần secret**, để lộ bearer token có thể dùng.
5. **Hash email bằng SHA-256 rồi gọi anonymous**.
6. **Dùng stable user ID làm metrics label**, tăng cardinality và rủi ro.
7. **Log raw URL**, query chứa email, token, signed URL.
8. **Log toàn headers**, có Authorization và Cookie.
9. **Cho framework tự capture body** dù business logger không ghi.
10. **Ghi mọi DTO bằng `toString()`**, field mới làm lộ data.
11. **Log exception message** chứa rejected value/response.
12. **Log SQLException/ORM bind parameters**, lộ tài khoản/PII.
13. **AI tracing ghi prompt/chunks/tool results**, vượt purpose.
14. **Baggage/MDC chứa email** rồi phát sang service khác.
15. **Không clear MDC sau thread reuse**, trộn user/request contexts.
16. **Collector redact nhưng stdout/local disk còn raw**.
17. **Một SDK export trực tiếp**, bypass collector policy.
18. **Sampling được coi là redaction**.
19. **Log level DEBUG toàn production** kéo dài không expiry.
20. **Regex được coi bao phủ mọi ngôn ngữ/format**, bỏ false negatives.
21. **Tắt detector vì false positive**, không review theo scope.
22. **Regex quá tốn CPU**, làm collector rớt log bảo mật.
23. **Schema validation fail rồi log nguyên rejected JSON**.
24. **Unknown fields được pass-through**, schema mở ngầm.
25. **Dùng client input làm eventType/reasonCode tùy ý**.
26. **Resource ID chứa raw email và được coi opaque**.
27. **Dùng untrusted trace headers làm authenticated actor identity**.
28. **Không rà HTTP client wire logs**, chỉ server logs.
29. **Alert/ticket đính full raw log**, phát tán thêm bản.
30. **SIEM search có quyền quá rộng**, lộ cross-tenant records.
31. **Log đã mask nên giữ mãi**, bỏ retention.
32. **Chỉ xóa hot index**, bỏ cold archive/backup/vendor.
33. **Restore log backup cũ rồi mở query**, raw hồi sinh.
34. **Replay raw DLQ sau policy mới**, tái rò.
35. **Incident copy raw vào báo cáo chung**, mở rộng sự cố.
36. **Token lộ nhưng chỉ xóa log**, không đánh giá revoke/rotate.
37. **Không quản lý processor/subprocessor**, không biết copies ở đâu.
38. **Không phân biệt operational vs audit logs**, một chính sách cho tất cả.
39. **Xóa chứng cứ đang hold tùy tiện**, mất tính toàn vẹn.
40. **Không đo canary ở local buffers**, chỉ SIEM index.
41. **Dùng dữ liệu người thật để test masker**, tự tạo rủi ro.
42. **Không test long/nested/encoded payload**, bỏ bypass paths.
43. **Không kiểm metric cardinality**, labels chứa user refs.
44. **Không version event contract**, release thêm fields không được duyệt.
45. **Báo không có leak vì detector im lặng**, thiếu coverage.
46. **Đặt redaction sau external exporter**, data đã vượt trust boundary.
47. **Ghi signature/hash của low entropy identity rồi coi không PII**.
48. **Không giới hạn bulk log exports**, viewer thành người phát tán.
49. **Không có owner cho violation**, alert tồn tại vô hạn.
50. **Tuyên bố đã xóa mọi raw log khi còn backup/recipient pending**.

## 48. Bài thực hành tổng hợp: Mask PII trên nền tảng hỗ trợ và xác minh

Một nền tảng có:

- **A — Customer profile:** tên, email, phone, accountRef.
- **B — Support ticket:** nội dung người dùng, tenant, caseRef, assignment.
- **C — Identity image:** ảnh giấy tờ restricted.
- **D — OCR text:** text trích từ C.
- **E — Verification status:** trạng thái cần cho workflow khác.
- **F — API gateway:** access logs, headers, URLs.
- **G — Application service:** SLF4J logs, exceptions và MDC.
- **H — Tracing/APM:** HTTP/DB spans, AI tool calls, metrics.
- **I — Collector:** log parser, scrubber, retry queue.
- **J — SIEM:** index, alert, dashboard, evidence export.
- **K — Archive/backup:** log cold storage, snapshots, restore.
- **L — External processors:** OCR/AI vendor, error tracking provider.
- **M — Development/test:** CI logs, staging and restore clones.
- **N — Governance:** classification, purpose, retention, holds, logging policy.

### Sự kiện

1. API `POST /verification` nhận ảnh C và OCR D.
2. Developer thêm `log.info("request={}", dto)` khiến email và imageBase64 xuất ở G.
3. F ghi URL với `?email=...&token=...`.
4. H chứa span attribute `user.email` và raw AI prompt.
5. I filter email regex nhưng raw vẫn có ở node buffer, DLQ và provider direct exporter.
6. J alert đính nguyên log row vào email cho nhóm lớn.
7. Một dashboard dùng `userId` làm metric label gây cardinality tăng.
8. K lưu cold archive và backup của raw log trước khi rule được sửa.
9. L giữ request/response logs với retention riêng.
10. M dùng production-derived snapshot để test masker.
11. Sau khi sửa logger, team thông báo “đã xóa toàn bộ PII trong log”.
12. Dữ liệu nguồn C/D bị xóa theo retention và backup restore có nguy cơ đưa raw logs trở lại.

### Nhiệm vụ thực hành

1. Vẽ **data flow A–N**, xác định source, recipients, classification và trust boundaries.
2. Thiết kế **event catalog và schema allowlist** cho OCR timeout, validation fail, authz deny và deletion job.
3. Chọn **fields thực sự cần** cho mỗi event; nêu field phải omit/redact.
4. Thiết kế Spring Boot logging không serialize full DTO, Throwable hoặc SQL bind values.
5. Đề xuất **HTTP route template logging** thay raw query/URL.
6. Xác định trace/span, MDC và metric labels cần đổi.
7. Chọn collector safety net và giới hạn của regex/OTel.
8. Thiết kế **log retention hot/cold/backup/vendor** cùng owner và xử lý legal hold.
9. Lập incident response cho raw đã xuất ở G, F, H, I, J, K, L.
10. Lập ít nhất **ba test dương, tám test âm, hai test restore/processor và một synthetic canary**.
11. Xây schema violation metrics và phương án không làm mất audit event bắt buộc.
12. Viết báo cáo kiểm chứng không nói “mọi bản đã xóa” khi backup/processor chưa có bằng chứng.

### Hướng giải tham khảo

| Thành phần | Sửa ở đâu? | Bằng chứng/Kết quả |
| --- | --- | --- |
| G log full DTO | App logger/typed event | Chỉ jobRef, reasonCode, duration |
| F raw URL/query | API design + proxy/access log config | Route template; secrets không vào URL/log |
| H `user.email` + prompt | Instrumentation/span allowlist | Không raw email/prompt/tool payload |
| I regex có bỏ sót | App allowlist + collector safety net | Cross-sink canary tests |
| I queue chứa raw | Buffer lifecycle/processor order | Xử lý bản đang tồn tại |
| J alert full row | Alert template/recipient | Metadata-only notification |
| J metric label user ID | Low-cardinality schema | Không stable user labels |
| K cold/backup | Retention/incident review + restore gate | Bản còn pending được ghi |
| L provider logs | Contract, delete notification, ACK | Không coi API receipt là all-copies-erased |
| M production-derived data | Synthetic fixtures/approval & TTL | Không sao raw production tùy tiện |
| N logging governance | Policy/schema/version/owner | Review có bằng chứng |

**Ba test dương:** OCR timeout có đủ reasonCode/jobRef/duration để debug; authz deny có actorRef/tenantRef/policyRef đúng quyền; deletion job có state/target metadata mà không giữ ảnh C/D.

**Tám test âm:** DTO có imageBase64; URL query có token; Cookie header vào proxy; exception message có rejected phone; SDK HTTP wiretap body; AI prompt trong span; MDC leak giữa threads; raw JSON bị đưa vào DLQ; alert full row ra email; processor direct exporter bypass collector; backup restore reinsert old log; CI artifact chứa document canary.

**Processor test:** vendor chỉ trả received/accepted không được ghi all-copies-purged. **Restore test:** cold snapshot có raw D không được mở query/export trước review và policy reconciliation. **Canary test:** `SYNTHETIC_PII_CANARY_7V2` và `FAKE_TOKEN_CANARY_7V2` không được xuất ở các sink bị cấm.

### Báo cáo mẫu

```text
Scope: OCR verification telemetry, source revisions and sinks reviewed.
Policy: LOG-PII-MINIMIZATION-V1 (example).

Verified:
- Application operational event now emits only allowlisted metadata.
- HTTP access log test uses route templates.
- Selected trace and metric attributes passed synthetic tests.

Pending / not verified:
- Old local agent buffers and DLQ.
- SIEM historical alert/email copies.
- Cold archive and backup snapshots.
- OCR/error-tracking processor retained copies.
- Test artifacts from prior production-derived snapshot.

Conclusion: NEW_RAW_LOGGING_PREVENTED_WITH_TESTED_SCOPE.
Historical copy reconciliation remains PENDING.
No basis yet for ALL_LOG_COPIES_PURGED.
```

Đây là **báo cáo minh họa**, không phải kết quả kiểm toán thực tế.

## 49. Câu hỏi tự kiểm tra

1. Mask địa chỉ email trong dashboard có chứng minh raw email không từng vào stdout không?
2. JSON structured log tự động ngăn field `rawOcrText` hay không?
3. Một regex email có thể phát hiện mọi thông tin cá nhân và secret không?
4. Hash SHA-256 của phone có tự làm số điện thoại anonymous không?
5. Có thể gắn raw user ID/email làm metric label vì đã mã hóa đường truyền không?
6. `Bearer` token có nên chỉ che bốn ký tự đầu để debug không?
7. Event `OCR_TIMEOUT` kèm duration/jobRef có thể đủ để vận hành trong nhiều tình huống không?
8. Auto-instrumentation và SDK có thể tạo logs/traces mà business logger không phát không?
9. Baggage/MDC có thể gây lộ identity qua service boundaries không?
10. Một collector scrub có tự xóa raw đã tồn tại ở node buffer không?
11. Khi schema violation, có nên ghi nguyên event để review không?
12. Một log đã mask có còn cần access control, retention và data classification không?
13. Một alert chứa full raw log có tạo copy/recipient mới không?
14. Xóa SIEM index có tự xóa cold archive, ticket và processor logs không?
15. Backup restore có thể làm raw đã xử lý tái xuất không?
16. Synthetic canary test có giá trị nhưng không chứng minh tuyệt đối mọi đường chưa kiểm không?
17. Một audit event có thể ghi policy decision mà không giữ denied document content không?
18. Khi phát hiện leaked credential, chỉ redaction log là đủ xử lý không?
19. Nếu collector outage, có cần định nghĩa hành vi fail-safe cho audit/debug không?
20. Có nên công bố `ALL_COPIES_DELETED` khi vendor và backup còn pending không?

**Đáp án:** Câu 1–6, 10, 11, 14, 18 và 20 là **không**; các câu 7–9, 12, 13, 15–17 và 19 là **có**. Điều cốt lõi: **giảm dữ liệu ngay ở nguồn**, kiểm từng sink/bản sao và báo đúng mức độ chắc chắn.

## Ghi nhớ

**Mask PII trong log là một bài toán thiết kế data minimization và observability end-to-end**, không chỉ là regex thay email bằng dấu sao. Hãy bắt đầu từ **inventory, classification, processing purpose, event schema allowlist và quyền/retention**, rồi để ứng dụng phát **event code, duration, route template, scoped references và reasonCode** thay vì request/response body, raw exception, SQL parameters, token, OCR text hoặc AI prompts. Bổ sung **formatter/collector/egress filtering** như phòng vệ nhiều lớp, nhưng không coi chúng là bằng chứng raw chưa từng xuất ở stdout, SDK, agent buffer hoặc vendor direct exporter. Kiểm **logs, traces, metrics, MDC/baggage, errors, alerts, SIEM/APM, retry/DLQ, cold archive, backup, processor và test clones**, dùng **synthetic canary cùng negative tests** để phát hiện leakage và schema drift. **Masking/pseudonymization không tự là anonymization; log đã mask vẫn cần least privilege và retention có căn cứ**. Khi đã lộ PII/secret, **ngăn ghi mới, hạn chế quyền, xử lý từng bản sao và quay vòng credential nếu cần**, phân biệt `REQUESTED`/`VERIFIED`/`PENDING` và báo kết quả đúng scope. Mục tiêu là **telemetry đủ cho vận hành và kiểm toán, nhưng không lưu hoặc phát tán dữ liệu cá nhân vượt mục đích và thời hạn đã được duyệt**.
