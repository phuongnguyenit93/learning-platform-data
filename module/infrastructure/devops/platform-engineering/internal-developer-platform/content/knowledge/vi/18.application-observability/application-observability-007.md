# Quản lý dữ liệu nhạy cảm, thời hạn lưu giữ và chi phí quan sát

Một đội phát triển tạo dịch vụ **billing-api** qua golden path của Internal Developer Platform (IDP). Template tự cấu hình structured logs, metrics và distributed traces; dashboard được đăng ký trong service catalog; Collector chuyển telemetry về backend chung. Vài tuần sau, hóa đơn observability tăng nhanh vì mỗi request sinh nhiều log và spans, một metric label chứa mã khách hàng tạo hàng triệu time series, còn một bản log debug vô tình ghi access token. Đội vận hành cần vừa giảm chi phí, vừa xử lý rủi ro dữ liệu đã được lưu và các bản sao có thể đã xuất hiện ở nhiều nơi.

Tình huống này cho thấy observability không chỉ là bài toán **thu thập càng nhiều dữ liệu càng tốt**. Một nền tảng tốt phải quyết định dữ liệu nào thực sự cần thu, được phép sử dụng cho mục đích nào, ai có thể truy cập, lưu bao lâu, xóa hoặc cô lập ra sao và chi phí được kiểm soát bởi ai. Nếu chỉ tập trung vào backend dashboard, đội phát triển có thể vô tình tạo ra kho dữ liệu nhạy cảm đắt đỏ mà không cải thiện khả năng điều tra.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Service catalog quản lý service identity và owner; template/golden paths cung cấp instrumentation; self-service API và policy kiểm soát hành động; Platform Team vận hành pipeline quan sát. Vì vậy, **quản trị dữ liệu và chi phí phải được đóng gói trong telemetry profiles và platform guardrails**, để developer nhận được dữ liệu đủ dùng ngay từ đầu mà không phải tự thiết kế toàn bộ retention, redaction và budget.

Bài học này trình bày phân loại và tối thiểu hóa dữ liệu, bảo vệ secret/PII, vòng đời retention, xóa và legal hold, mô hình chi phí logs/metrics/traces, cardinality, sampling, query, quota, showback/chargeback và kiểm thử. Các tên trường, thời hạn, số liệu, YAML, SQL và lệnh dưới đây là **ví dụ thiết kế**, không phải chính sách pháp lý hay cấu hình production mặc định. Tổ chức cần đối chiếu nghĩa vụ dữ liệu, hợp đồng, backend và quy định nội bộ trước khi áp dụng.

## 1. Quản trị observability có bốn mục tiêu đồng thời

Một telemetry platform cần đạt bốn mục tiêu có thể xung đột nếu không được thiết kế rõ:

1. **Có ích cho vận hành:** đủ tín hiệu để phát hiện sự cố, hiểu tác động và tìm nguyên nhân.
2. **Bảo vệ dữ liệu:** không thu thập hoặc phát tán thông tin nhạy cảm vượt mục đích cần thiết.
3. **Lưu giữ đúng vòng đời:** dữ liệu còn hữu ích trong thời hạn cần thiết, hết hạn được xử lý có kiểm soát và không giữ vô hạn vì tiện.
4. **Chi phí bền vững:** ingest, storage, query, retention và vận hành có budget/owner, không gây bất ngờ cho service team.

| Quyết định | Nếu quá ít | Nếu quá nhiều |
|---|---|---|
| Thu thập | Thiếu bằng chứng điều tra | Lộ dữ liệu, tăng ingest và noise |
| Chi tiết | Không biết lỗi ở bước nào | Cardinality, payload và chi phí tăng |
| Retention | Không đủ cửa sổ điều tra | Lưu dữ liệu lâu hơn mục đích |
| Truy cập | On-call không thể debug | Dữ liệu lan sang nhóm không cần |
| Sampling | Bỏ lỡ lỗi hiếm | Traces/telemetry tăng mạnh |
| Dashboard/query | Khó tìm vấn đề | Query nặng, backend quá tải |
| Export | Khó chia sẻ bằng chứng hợp lệ | Bản sao nằm ngoài kiểm soát |

**Không có một con số retention hoặc sampling đúng cho mọi loại dữ liệu.** Cần phân loại theo mục đích, sensitivity, nghĩa vụ, service criticality, chi phí và khả năng khôi phục.

## 2. Bắt đầu bằng data inventory và phân loại dữ liệu

Trước khi định nghĩa TTL, hãy biết nền tảng đang thu những loại dữ liệu nào, từ nguồn nào, chứa trường gì, ai sử dụng và bản sao đi đâu.

### 2.1. Data inventory tối thiểu

| Thuộc tính inventory | Câu hỏi |
|---|---|
| Signal/data class | Logs, metrics, traces, profiles, audit, RUM, support bundle hay dump? |
| Producer | Application SDK, node agent, gateway, browser SDK, cloud provider? |
| Purpose | Troubleshooting, SLO, security detection, billing, audit hay product analytics? |
| Resource scope | Tenant, service, environment, workload, region? |
| Field schema | Có user ID, IP, email, token, query, request body hoặc free text không? |
| Sensitivity | Public/internal/confidential/restricted theo phân loại tổ chức? |
| Recipients | Developer, on-call, platform, security, support, vendor? |
| Storage/replicas | Index, object store, cache, archive, backup, export? |
| Retention | TTL active/archive, legal hold, backup expiry? |
| Owner | Ai chịu trách nhiệm nội dung và ai vận hành pipeline? |
| Cost dimensions | Bytes, events, series, spans, query compute, export? |
| Deletion path | Hết hạn, xóa theo yêu cầu, quarantine, purge replicas? |

Inventory nên là một phần của **telemetry profile/service catalog**, không phải bảng tính riêng mà không ai cập nhật sau khi template thay đổi.

### 2.2. Phân loại ví dụ

Tên nhãn tùy tổ chức. Một mô hình minh họa:

| Class | Ví dụ | Mức bảo vệ gợi ý |
|---|---|---|
| Operational summary | CPU, request rate tổng hợp, SLO status | Chia sẻ theo tenant/service policy |
| Internal diagnostic | Error code, route template, service version, trace ID | Service/environment scoped, access audit khi cần |
| Confidential operational | IP, account reference, raw query, stack context | Field-level access, redaction, retention chặt |
| Restricted secret-bearing | Token, password, private key, cookie, heap dump | Không thu thập mặc định; quarantine nếu phát hiện |
| Security/audit evidence | Privilege change, access decision, approval event | Hệ thống/retention riêng, integrity controls |
| Personal data | Email, user identifier, browser/session events | Purpose limitation, minimization, access/deletion policy |

Một bản ghi có thể chứa nhiều class. Khi đó, **mức bảo vệ của bản ghi không thấp hơn trường nhạy cảm nhất chưa được loại bỏ**. Không được gắn nhãn “internal” cho cả dòng log chỉ vì phần lớn fields là operational.

## 3. Data minimization: không thu thập thứ không cần

Biện pháp hiệu quả nhất để giảm rủi ro và chi phí thường là **không phát dữ liệu ngay từ nguồn**.

### 3.1. Thiết kế log theo allowlist

Ví dụ một log lỗi phù hợp:

~~~json
{
  "timestamp": "2026-12-01T09:20:30.125Z",
  "severity": "ERROR",
  "service.name": "billing-api",
  "deployment.environment.name": "production",
  "message": "payment_authorization_failed",
  "error.code": "PAYMENT_GATEWAY_TIMEOUT",
  "http.route": "/invoices/{invoiceId}/pay",
  "http.response.status_code": 504,
  "trace_id": "4c7a1d94a71b4b3097157ca6d946aa31"
}
~~~

Ví dụ này giữ service, môi trường, route template, mã lỗi và trace correlation. Nó **không cần** ghi raw request body, số thẻ, email, authorization header hay token.

### 3.2. Tránh log những trường sau nếu không có mục đích và phê duyệt cụ thể

- Password, access/refresh token, API key, private key, cookie, session secret.
- Authorization headers, connection strings có credentials.
- Raw request/response body; đặc biệt payment, health, identity và form submissions.
- SQL bind values, query text có literal nhạy cảm hoặc tên bảng/schema không cần thiết.
- Email, phone, địa chỉ, customer ID, payment ID và thông tin tài khoản.
- URL/query string đầy đủ có thể chứa access token hoặc PII.
- Environment variables, process arguments hoặc config dump chứa secret.
- Baggage và custom span attributes được nhận từ client không tin cậy.

Nếu cần liên kết một sự kiện tới một thực thể nghiệp vụ, hãy ưu tiên **mã tham chiếu giả danh (pseudonymous reference)** hoặc correlation ID được quản lý, và bảo đảm ánh xạ ngược nằm trong hệ thống có quyền riêng. Pseudonymization **không tự làm dữ liệu vô danh**; nếu vẫn có thể liên kết về một cá nhân, chính sách dữ liệu tương ứng vẫn có thể áp dụng.

### 3.3. Dùng mã lỗi hữu hạn thay cho thông điệp tự do

Không nên phát message kiểu “Payment failed for customer john@example.com with card details”. Thay bằng **PAYMENT_GATEWAY_TIMEOUT** và các trường kỹ thuật hữu hạn. Điều này giúp:

- Dễ tổng hợp metrics và dashboard.
- Tránh tạo cardinality từ error text.
- Dễ định nghĩa alert/runbook theo reason code.
- Giảm nguy cơ PII/secret xuất hiện trong index, chat hoặc export.

Thông tin chi tiết chỉ nên được lấy từ nguồn nghiệp vụ được phân quyền khi thật sự cần; không sao chép nó vào telemetry chỉ để thuận tiện.

## 4. Bảo vệ theo từng signal: logs, metrics, traces và profiles

### 4.1. Logs

Logs có nội dung tự do và thường dễ vô tình chứa thông tin nhạy cảm nhất.

- Dùng structured logging và allowlist fields.
- Chuẩn hóa route template thay raw URL.
- Không log request/response body mặc định.
- Không log credentials hoặc full headers.
- Có mức log production hợp lý; debug override cần thời hạn và quyền.
- Tách security/audit logs khỏi application logs nếu yêu cầu integrity/access khác.
- Redact tại nguồn và kiểm tra thêm ở ingest; không dựa hoàn toàn vào regex.
- Hạn chế log mỗi request thành nhiều event trùng nếu metrics/traces đã đủ.

### 4.2. Metrics

Metrics thường tổng hợp hơn nhưng vẫn có thể tiết lộ thông tin qua label.

- Không dùng user ID, request ID, trace ID, payment ID hoặc raw URL làm labels.
- Chỉ cho phép dimensions hữu hạn: service, environment, route template, method, status class, bounded outcome.
- Giới hạn số route/error/job type được phát.
- Tránh label có free-form exception message hoặc tenant input tùy ý.
- Không gắn PII vào exemplars hoặc metadata liên kết nếu policy không cho phép.
- Kiểm soát cardinality và số active series theo service/team.

### 4.3. Distributed traces

Traces có thể nối qua nhiều dịch vụ và mang attributes từ client/dependencies.

- Không đưa request/response body, credentials, PII vào span attributes.
- Tránh ghi raw SQL/bind values.
- Không dùng baggage để truyền token, email hoặc customer details.
- Kiểm soát propagation ở trust boundary; trace context không là authorization context.
- Sampling không phải biện pháp bảo vệ dữ liệu: trace được sample vẫn có thể chứa secret.
- Cross-service trace viewer cần quyền theo từng service/tenant hoặc partial/redacted view.

### 4.4. Profiles, dumps và diagnostic bundles

CPU profile, thread dump, heap dump, core dump và support bundle có thể chứa tên class, đường dẫn, stack, object memory, environment values hoặc credential. Đây là dữ liệu nhạy cảm hơn log thông thường.

- Không bật collection mặc định cho mọi service.
- Yêu cầu operation/role riêng, mục đích và resource scope.
- Ưu tiên profile đã scrub và thời lượng ngắn.
- Heap/core dump cần storage cách ly, mã hóa, access audit, TTL ngắn theo policy.
- Bundle chỉ thu các file allowlist; không zip toàn bộ filesystem/namespace.
- Cần xác định ai được download, ai được xử lý và khi nào artifact bị xóa.

## 5. Bảo vệ nhiều lớp: source → ingest → storage → query → export

Không một regex processor nào có thể biến mọi log sai thành an toàn. Thiết kế phải có defense in depth.

~~~mermaid
flowchart TD
    A["Application / SDK / browser / agent"] --> B["Source minimization + structured schema"]
    B --> C["Collector / telemetry gateway"]
    C --> D["Trusted workload and tenant mapping"]
    D --> E["Validation / redaction / quarantine / quota"]
    E --> F["Tenant and sensitivity scoped storage"]
    F --> G["Authenticated query API + policy enforcement"]
    G --> H["Field projection / row scope / query budget"]
    H --> I["Portal / CLI / dashboard"]
    F --> J["Retention / archive / deletion lifecycle"]
    J --> K["Replica, backup, export and legal-hold handling"]
    E --> L["Leak and cost monitoring"]
~~~

### 5.1. Ở nguồn phát

Ứng dụng cần logger/SDK chuẩn từ template, không khuyến khích mỗi đội tự viết formatter và exporter. Hãy có:

- Schema linting hoặc logging helper có allowlist.
- Test fixture với fake secrets/PII.
- Safe exception formatter.
- Route templating và bounded error codes.
- SDK instrumentation config được pin version.
- Hướng dẫn debug có TTL và quyền.

### 5.2. Ở Collector/ingest

Collector/gateway có thể:

- Xác thực workload identity.
- Đối chiếu service, tenant, environment với deployment/catalog mapping đáng tin.
- Giới hạn payload, rate và kích thước attributes.
- Drop hoặc transform các field bị cấm theo policy.
- Route theo tenant/data class.
- Quarantine record có identity mismatch hoặc secret detection.
- Phát metrics về dropped/rejected/late records và pipeline health.

**Không giả định Collector có thể hiểu toàn bộ ngữ nghĩa nghiệp vụ**. Nếu ứng dụng ghi một email trong free-text message, regex có thể bỏ sót hoặc false-positive. Giải pháp ưu tiên là không tạo message đó ngay từ nguồn.

### 5.3. Ở storage và query

- Encryption at rest/in transit theo kiến trúc.
- Tách tenant/data class khi cần.
- RBAC/ABAC và object-level scope ở backend.
- Field-level projection trước khi trả response.
- Query limit, time range, row/byte budget.
- Không cho client truy cập backend bằng credential rộng.
- Cache có scope theo principal/policy hoặc dùng no-store cho dữ liệu nhạy cảm.
- Export là operation riêng, có TTL và audit.

### 5.4. Ở downstream

Notification, ticket, chat, email, screenshot, clipboard, notebook và export đều là **bản sao dữ liệu**. Cần tránh gửi raw logs/trace payload vào kênh có audience rộng. Link nên yêu cầu xác thực; không nhúng token vào URL. Support bundle cần manifest, scan, approval nếu policy yêu cầu và artifact lifecycle.

## 6. Redaction, masking, hashing và tokenization khác nhau

Các kỹ thuật này không tương đương và không thể thay thế tùy tiện.

| Kỹ thuật | Hành vi | Hạn chế |
|---|---|---|
| Drop | Loại hẳn field/event | Mất khả năng điều tra field đó |
| Mask | Thay một phần, ví dụ email thành j***@example.com | Vẫn có thể nhận diện nếu tập nhỏ |
| Redact | Thay giá trị bằng marker [REDACTED] | Regex không bảo đảm phát hiện hết |
| Hash | Băm giá trị để so sánh | Hash không salt có thể dò ngược từ không gian nhỏ |
| Keyed HMAC | Tạo pseudonymous stable token với secret key | Có thể liên kết sự kiện; cần quản lý key và rotation |
| Tokenization | Thay giá trị bằng token có mapping trong vault | Cần bảo vệ vault và access path |
| Aggregation | Chỉ lưu thống kê tổng hợp | Có thể mất chi tiết hoặc lộ nhóm nhỏ nếu không giới hạn |

### 6.1. Chọn theo mục đích

- Nếu không cần trường, **drop** là lựa chọn đơn giản nhất.
- Nếu chỉ cần nhận biết mẫu lỗi, dùng reason code hoặc bucket.
- Nếu cần liên kết cùng một thực thể qua nhiều sự kiện, cân nhắc HMAC/tokenization được quản lý, không dùng hash trần cho email/phone.
- Nếu cần hiển thị một phần cho support, masking phải đánh giá nguy cơ re-identification.
- Với nhóm dữ liệu nhỏ, aggregation có thể vẫn tiết lộ cá nhân; áp dụng threshold/suppression khi phù hợp.

Pseudonymized data vẫn có thể là dữ liệu nhạy cảm nếu tổ chức hoặc bên khác có khả năng tái nhận dạng. **Không tuyên bố “đã anonymize” chỉ vì đã hash một ID**.

## 7. Quản lý secret và sự cố lộ dữ liệu trong telemetry

### 7.1. Secret detection không thay thế source prevention

Có thể phát hiện một số mẫu token/key ở ingest, nhưng:

- Token có nhiều định dạng, entropy và prefix khác nhau.
- Secret có thể bị encode, chia nhỏ hoặc nằm trong exception/message.
- False positive có thể làm mất dữ liệu hữu ích.
- Secret detector không hiểu hết PII hoặc dữ liệu nghiệp vụ.

Do đó cần **secret scanning trong code/config**, logger allowlist, SDK safe instrumentation và synthetic leak tests; ingest detector là lớp bổ sung.

### 7.2. Khi phát hiện secret trong log

Quy trình tham khảo:

1. **Contain:** quarantine/hạn chế truy cập bản ghi hoặc index bị ảnh hưởng theo khả năng.
2. **Rotate/revoke:** thu hồi credential đã lộ; không chờ xóa log xong.
3. **Scope:** tìm các bản sao ở index, replica, cache, export, alert, ticket, backup và downstream.
4. **Assess:** xác định thời gian, actor có thể truy cập, mục đích và tác động.
5. **Purge/redact:** thực hiện theo policy và backend capability; xác minh kết quả.
6. **Audit/report:** ghi incident bằng metadata tối thiểu, không copy secret vào ticket.
7. **Prevent recurrence:** sửa nguồn phát, template, tests và detection rules.

**Xóa một record khỏi index chính không đảm bảo mọi bản sao đã biến mất.** Snapshot, object archive, backup, export và cache có thể có vòng đời riêng.

### 7.3. Không đưa secret vào ví dụ hoặc tài liệu vận hành

Dùng fake token không có giá trị thật trong test. Không paste token thật vào chat, issue hoặc runbook. Nếu cần xác nhận một secret cụ thể đã bị lộ, dùng incident process và secure channel được tổ chức quy định.

## 8. Retention là chính sách theo mục đích và data class

Retention trả lời: dữ liệu được giữ ở đâu, ở dạng nào, trong bao lâu và khi nào được chuyển/xóa? Không nên dùng một TTL chung cho metrics, logs, traces, audit và heap dump.

| Loại dữ liệu | Mục đích thường gặp | Cách thiết kế retention |
|---|---|---|
| High-resolution metrics | Triage gần thời gian thực | TTL ngắn hơn; rollup/aggregation cho xu hướng dài |
| Aggregated metrics/SLO | Capacity, reliability trend | Có thể giữ dài hơn ở độ phân giải thấp, theo policy |
| Application logs | Debug, support, incident investigation | Theo sensitivity, environment, volume và nhu cầu |
| Distributed traces | Điều tra request cụ thể | Theo sampling, criticality và storage budget |
| Security/audit events | Điều tra truy cập/hành động, compliance | Chính sách riêng, integrity và retention theo nghĩa vụ |
| RUM/browser events | Hiểu trải nghiệm client | Data minimization, consent/purpose, retention phù hợp |
| Profiles/heap dumps | Điều tra chuyên sâu | Tạm thời, hạn chế truy cập và TTL nghiêm ngặt |
| Diagnostic exports | Hỗ trợ incident | TTL artifact, owner, audit download |
| Support bundles | Hỗ trợ có phạm vi | Manifest, approval, secure storage và deletion |

Thời hạn thực tế phải được xác định từ mục đích, nghĩa vụ hợp đồng/pháp lý, rủi ro, chi phí và khả năng kỹ thuật. Bảng không quy định một số ngày áp dụng cho mọi tổ chức.

### 8.1. Active, warm, archive và delete

Một lifecycle minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> INGESTED
    INGESTED --> ACTIVE: searchable hot storage
    ACTIVE --> WARM: lower-cost query tier
    WARM --> ARCHIVED: restricted retrieval
    ACTIVE --> EXPIRED: retention deadline
    WARM --> EXPIRED: retention deadline
    ARCHIVED --> EXPIRED: archive deadline
    EXPIRED --> PURGE_PENDING: deletion workflow
    PURGE_PENDING --> PURGED: replicas and artifacts handled
    ACTIVE --> LEGAL_HOLD: authorized hold
    WARM --> LEGAL_HOLD: authorized hold
    LEGAL_HOLD --> ACTIVE: hold released and policy reevaluated
    LEGAL_HOLD --> PURGE_PENDING: retention expired after release
~~~

Tên tier tùy backend. Không phải hệ thống nào cũng có warm/archive hoặc chuyển tier tự động; cần công bố query delay, restore cost, access policy và cách tính TTL.

### 8.2. TTL bắt đầu từ thời điểm nào?

Có nhiều lựa chọn:

- Event time do ứng dụng ghi.
- Ingest time khi backend nhận.
- Time hệ thống xử lý hoặc archive.
- Thời điểm resource bị decommission.

Nếu app clock sai hoặc event tới muộn, dùng event time trực tiếp để xóa có thể làm dữ liệu biến mất quá sớm hoặc giữ quá lâu. Cần **quy tắc authoritative timestamp**, xử lý late-arriving records và giới hạn tương lai/quá khứ bất thường.

Với ephemeral preview, lifecycle resource có TTL riêng; telemetry của preview có thể cần thời gian ngắn để hỗ trợ debug sau khi môi trường bị xóa. **Xóa workload không tự động xóa đúng mọi bản sao telemetry**, và hết TTL preview cũng không nên xóa telemetry production của logical service.

## 9. Legal hold, deletion và backup: mô tả chính xác giới hạn

Có thể có yêu cầu giữ một tập dữ liệu vì điều tra, kiểm toán hoặc nghĩa vụ hợp lệ. **Legal hold** phải là đối tượng được quản lý, không phải sửa TTL thủ công không có audit.

### 9.1. Metadata của một hold

~~~yaml
# Pseudoconfiguration, không phải policy pháp lý.
retentionHold:
  id: hold_inc_1042
  purposeRef: incident-or-case-reference
  approvedBy: authorized-data-governance-role
  resourceScope:
    tenantId: org-retail-01
    catalogEntityId: svc_billing_01
    dataClasses:
      - restricted-audit-event
      - selected-application-log
    timeRange:
      from: "2026-12-01T08:00:00Z"
      to: "2026-12-01T12:00:00Z"
  createdAt: "2026-12-01T13:00:00Z"
  reviewAt: "2026-12-15T00:00:00Z"
  state: ACTIVE
  accessPolicy: restricted-investigation-readers
~~~

Hold phải có phạm vi, lý do, người có thẩm quyền, ngày review và cơ chế release. Không được tạo hold vô thời hạn vì “có thể cần sau này”.

### 9.2. Quy trình xóa

1. Xác định dataset, tenant, data class và các bản sao liên quan.
2. Kiểm tra hold/retention obligation có hiệu lực.
3. Tạo deletion request với requester, purpose và scope.
4. Thực hiện xóa/crypto-erasure theo capability được xác nhận.
5. Xử lý index, replica, cache, export artifact và backup theo lifecycle riêng.
6. Ghi audit kết quả, phần chưa thể xóa và mốc hết hạn bản sao.
7. Kiểm thử rằng query không còn trả record sau khi deletion có hiệu lực.

**Không tuyên bố xóa vật lý tức thời mọi backup** nếu hệ thống dùng immutable snapshots hoặc backup rotation. Cần nói rõ dữ liệu đã bị chặn truy cập ở production index hay đã hết khỏi tất cả backup theo lịch.

### 9.3. Xóa và audit

Access/deletion audit có thể có retention khác với application telemetry. Khi xóa một log nhạy cảm, vẫn có thể cần giữ **bằng chứng tối thiểu về sự kiện xử lý xóa** mà không lưu lại giá trị đã bị xóa. Cần tránh tạo audit record chứa lại raw PII/secret.

## 10. Data residency, tenant isolation và vùng lưu trữ

Khi telemetry từ nhiều service/tenant đi vào backend chung, phải xác định nơi dữ liệu được ingest, lưu, replicate, query và export.

- Gắn tenant/resource identity từ workload/deployment mapping đáng tin.
- Định tuyến tới storage/index đúng tenant hoặc data class.
- Kiểm soát cross-region replication và archive.
- Mã hóa khi truyền và lưu theo kiến trúc; quản lý key/rotation.
- Hạn chế support/export đi qua vùng lưu không được phép.
- Kiểm tra data residency của vendor/backend và subprocessor khi dùng dịch vụ bên ngoài.
- Không xem region của compute là bằng chứng region của telemetry storage.

**Tách index theo tenant** giảm một phần blast radius nhưng không thay thế authorization theo service/environment/field. Ngược lại, filter query theo tenant mà tất cả dữ liệu nằm chung một index cũng cần backend enforcement đáng tin, không chỉ filter do client truyền.

## 11. Mô hình chi phí observability: không chỉ giá ingest

Chi phí tổng thể có thể đến từ nhiều phần:

\[
C_{total} = C_{ingest} + C_{storage} + C_{query} + C_{export} + C_{compute} + C_{operations}
\]

Đây là mô hình khái niệm. Đơn vị tính thực tế tùy vendor/backend và cách nền tảng phân bổ chi phí.

| Thành phần | Yếu tố làm tăng | Cách kiểm soát |
|---|---|---|
| Ingest logs | Nhiều dòng, log lặp, payload lớn, DEBUG production | Structured logs, sampling có mục đích, drop noise |
| Metrics | Active series, label cardinality, scrape frequency | Label allowlist, aggregation, series budget |
| Traces | Spans/request, sampling rate, attribute size | Head/tail sampling, span limits, instrumentation scope |
| Storage | Retention, replicas, index size, hot tier | TTL theo data class, rollups, archive policy |
| Query | Time range lớn, high-cardinality group-by, regex scan | Query budget, recording rules, top-N, cache có kiểm soát |
| Export | Download/support bundles, egress, duplicate copies | Permission, size/TTL, artifact policy |
| Collector/gateway | CPU, memory, queue, network, HA replicas | Capacity plan, batching, resource limits |
| Operations | On-call, maintenance, upgrades, incidents | Standard profiles, automation, lifecycle ownership |

Tối ưu một thành phần có thể chuyển chi phí sang nơi khác. Ví dụ nén giảm storage bytes nhưng tăng CPU; sampling giảm ingest nhưng có thể tăng thời gian điều tra; archive giảm hot storage nhưng tăng restore latency và egress.

## 12. Cardinality là nguồn chi phí và rủi ro chất lượng dữ liệu

Một metric time series được định danh bởi metric name và tập label values. Nếu thêm dimension có nhiều giá trị, số series có thể tăng theo tích số của cardinality từng label.

Ví dụ giả định:

- 20 service.
- 3 environment.
- 8 route templates.
- 5 status classes.
- 4 method values.

Số combination tối đa đơn giản hóa:

\[
20 \times 3 \times 8 \times 5 \times 4 = 96{,}000
\]

Nếu thêm customerId với 100.000 giá trị, upper-bound lý thuyết tăng rất lớn; số thực tế phụ thuộc combination xuất hiện và backend. Không nên đưa dimension đó vào metrics chỉ để tìm một request cá thể.

### 12.1. Labels nên có tập giá trị hữu hạn

| Dimension | Mặc định | Lý do |
|---|---|---|
| service.name/catalog ID | Có, từ nguồn tin cậy | Định danh dịch vụ |
| environment | Có | Phân tách dev/staging/production |
| http.method | Có, allowlist | Tập hữu hạn |
| http.route | Có, route template | Tránh raw path IDs |
| status_class | Có | Tập nhỏ |
| error.code | Có điều kiện, taxonomy bounded | Hỗ trợ phân loại lỗi |
| region/cluster | Theo use case | Phân tích vị trí |
| pod.name | Chỉ drill-down cần thiết | Pod churn tạo series |
| userId/requestId/traceId | Không | Cardinality cao và có thể nhạy cảm |
| Raw URL/query/SQL | Không | Free-form, rủi ro nội dung |

### 12.2. Cardinality budget và enforcement

Một telemetry profile có thể định nghĩa:

~~~yaml
# Policy minh họa; ngưỡng phải dựa trên backend và budget thực tế.
metricsPolicy:
  profile: http-service-v2
  allowedLabels:
    - catalog_entity_id
    - environment
    - route
    - method
    - status_class
  forbiddenLabels:
    - user_id
    - request_id
    - trace_id
    - raw_url
    - email
  route:
    source: normalized-route-template
    maxDistinctValuesPerService: 300
  seriesBudget:
    warningAt: 70
    criticalAt: 90
    actionAtCritical: quarantine-new-dimensions-and-notify-owner
~~~

Các giá trị warning/critical trong ví dụ là **phần trăm của budget giả định**, không phải ngưỡng chuẩn. Cần xác định budget theo khả năng backend, query patterns và giá trị tín hiệu. Khi vượt budget, không tự xóa mọi series quan trọng; nên phát finding, ngăn dimension mới nguy hiểm, giữ metrics cốt lõi và hướng dẫn owner sửa instrumentation.

### 12.3. Kiểm tra cardinality trước production

- Contract test xác nhận label names và allowed values.
- Test synthetic route có ID động để bảo đảm route template được sử dụng.
- Theo dõi active series và churn theo service/profile.
- Phát hiện label có entropy/tập giá trị tăng bất thường.
- Có owner và remediation guidance.
- Giới hạn regex/group-by ở query layer để tránh biến một label hợp lệ thành query rất nặng.

## 13. Sampling traces và logs: cân bằng điều tra với ngân sách

Sampling có thể giảm dữ liệu nhưng phải hiểu chính xác **điểm ra quyết định và tín hiệu nào bị bỏ**.

### 13.1. Head sampling

Quyết định ở đầu trace, thường theo tỷ lệ hoặc rule đơn giản. Ưu điểm là giảm spans sớm; hạn chế là có thể bỏ lỡ request hiếm nhưng lỗi/chậm vì chưa biết kết quả cuối.

### 13.2. Tail sampling

Quyết định sau khi Collector/processor đã quan sát đủ spans của trace. Có thể giữ trace lỗi/chậm và bỏ trace bình thường theo policy, nhưng cần buffer, routing và capacity phù hợp; spans của cùng trace phải tới nơi có thể ra quyết định nhất quán.

### 13.3. Kết hợp policy

Ví dụ profile khái niệm:

~~~yaml
tracingPolicy:
  default:
    headSampler: parentbased_traceidratio
    ratioByEnvironment:
      dev: 1.0
      staging: 0.5
      production: 0.05
  tailRules:
    retain:
      - status: ERROR
      - latencyAboveMs: 1500
      - serviceCriticality: tier-1
    fallback: bounded-probabilistic
  safeguards:
    maxSpansPerTrace: 500
    maxAttributeBytes: 4096
    maxTraceDurationSeconds: 120
    dropSensitiveAttributes: true
~~~

Các tỷ lệ và giới hạn là **giả định để minh họa**, không phải khuyến nghị production. Tail rules không thể giữ một trace đã bị head sampler loại bỏ trước khi tới tail sampler. Giới hạn thời gian trace cũng phải xét workflow bất đồng bộ; không kéo dài span vô hạn chỉ vì job chờ nhiều giờ.

### 13.4. Sampling không phải privacy control

- Secret trong span vẫn có thể bị lưu nếu span được chọn.
- Traces bị sample có thể vẫn chứa PII.
- Không sample access audit hoặc bằng chứng cần bảo đảm chỉ vì traces đang được sample.
- Logs có thể dùng sampling theo event class, nhưng không được làm mất các security events bắt buộc.
- Dashboard phải phân biệt “không tìm thấy trace” với “không có request”.

## 14. Log volume và retention: chọn tín hiệu thay vì tăng verbosity

Một dịch vụ phát 1.000 request/s, mỗi request 4 log lines, mỗi line trung bình 1 KB, tạo khoảng:

\[
1{,}000 \times 4 \times 1{,}024 = 4{,}096{,}000 \text{ bytes/s}
\]

Tức khoảng 4 MB/s trước compression và indexing overhead. Nếu giữ 24 giờ, dữ liệu thô xấp xỉ 354 GB theo phép tính đơn giản. **Đây chỉ là minh họa**: thực tế phụ thuộc encoding, compression, replication, indexing, metadata, traffic profile và backend billing unit.

### 14.1. Các cách giảm log volume mà vẫn giữ giá trị

- Bỏ log thành công lặp lại nếu metrics/traces đã thể hiện rate và latency.
- Dùng summary/aggregation theo cửa sổ thay vì ghi mọi event.
- Giảm payload và stack trace trùng.
- Chọn log level theo môi trường; DEBUG production có TTL/approval.
- Sampling cho event lặp có kiểm soát; giữ lỗi hiếm và security event theo policy.
- Dùng reason code hữu hạn.
- Hạn chế retry log lặp trong vòng lặp nhanh.
- Chỉ ghi một điểm log chủ đạo cho exception đã xử lý, tránh duplicate qua nhiều layer.

Không drop log quan trọng chỉ vì budget gần hết. Cần phân loại event critical, fallback hoặc cảnh báo pipeline degraded.

### 14.2. Log retention theo profile

Ví dụ ma trận minh họa, tổ chức phải tự phê duyệt thời hạn:

| Profile/data class | Hot search | Archive | Điều kiện |
|---|---|---|---|
| Dev debug logs | Ngắn | Không hoặc rất ngắn | Không chứa secret/PII |
| Staging application logs | Ngắn-vừa | Theo nhu cầu kiểm thử | Có TTL và sample data |
| Production operational logs | Theo nhu cầu incident | Theo policy | Field filtering và access audit |
| Security/audit logs | Policy riêng | Có thể dài hơn theo nghĩa vụ | Integrity, restricted access |
| Heap/core dump | Tạm thời, rất hạn chế | Không mặc định | Incident-specific approval |
| Preview logs | Theo lifecycle preview | Chỉ khi cần review | Không làm ảnh hưởng production |

Không lấy bảng này làm retention schedule pháp lý. Cần xác định chính xác start time, archive, backup, legal hold, deletion, region và owner.

## 15. Metrics retention: rollup để giữ xu hướng mà giảm chi phí

Metrics thường có giá trị ở nhiều độ phân giải:

- High-resolution samples phục vụ triage ngắn hạn.
- Rollups theo phút/giờ/ngày phục vụ reliability và capacity trend.
- SLO/error budget records phục vụ báo cáo mục tiêu trong cửa sổ đã chọn.

Ví dụ một chiến lược khái niệm:

~~~text
Raw high-resolution metrics
    -> retain for short operational window
    -> aggregate into 1m/5m rollups
    -> keep selected service-level trends longer
    -> expire raw series under retention policy
~~~

Rollup cần bảo toàn **ngữ nghĩa**. Với latency, không thể lấy trung bình của p95 theo pod để tạo p95 toàn service. Hãy giữ histogram buckets/sufficient statistics hoặc cách tổng hợp backend hỗ trợ. Với counter, cần xử lý reset và gaps; với gauge, cần xác định last/max/average phù hợp mục đích.

### 15.1. SLO data khác raw metrics

Có thể cần giữ **SLO calculation results** lâu hơn raw high-resolution metrics để review reliability. Nhưng cần lưu version của SLI definition, exclusions, objective và calculation method; nếu định nghĩa thay đổi, báo cáo lịch sử phải biết đang dùng version nào.

Không lưu riêng một con số “99,9%” không có denominator, time window và data source rồi gọi đó là bằng chứng chất lượng.

## 16. Query cost và dashboard design

Một dashboard có 50 panels, refresh mỗi 5 giây, mỗi panel quét 30 ngày và group-by pod/route/version có thể làm query compute trở thành chi phí đáng kể.

### 16.1. Quy tắc dashboard/query

- Time range mặc định phù hợp tác vụ: triage ngắn hạn, trend dài hạn riêng.
- Refresh interval có giới hạn, tránh polling quá dày.
- Overview chỉ dùng dimensions cần quyết định.
- Dùng top-N cho routes/errors thay vì vẽ mọi series.
- Recording rules/rollups cho SLI và query thường dùng.
- Giới hạn lookback, concurrency và bytes scanned theo role/profile.
- Phân biệt query timeout, backend unavailable và no data.
- Cache chỉ khi policy/tenant/actor scope được bảo đảm.
- Dashboard extensions phải chịu query budget giống base profile.

### 16.2. Query budget có thể là một phần của policy

~~~yaml
queryPolicy:
  default:
    maxLookbackHours: 24
    maxSeries: 5000
    maxRows: 1000
    maxConcurrentQueriesPerPrincipal: 5
    timeoutSeconds: 20
  privilegedInvestigation:
    requires: incident-scoped-grant
    maxLookbackHours: 2
    maxRows: 5000
    audit: required
  export:
    separatePermission: true
    maxBytes: 104857600
    artifactTtlHours: 24
~~~

Các số liệu chỉ là giả định; cần benchmark backend và workload thực tế. Một query bị giới hạn phải có thông báo rõ và gợi ý drill-down/rollup, không âm thầm trả kết quả một phần nhưng giả vờ đầy đủ.

## 17. Cost attribution: showback, chargeback và ownership

Để service team có động lực quản lý telemetry, cần biết **ai đang tiêu thụ gì và vì sao**. Nhưng phân bổ chi phí không nên biến thành cơ chế phạt khi một team bị ảnh hưởng bởi lỗi platform.

### 17.1. Showback trước, chargeback khi dữ liệu đủ tin cậy

- **Showback:** báo cáo tiêu thụ theo service/team để owner nhìn thấy và tối ưu.
- **Chargeback:** phân bổ chi phí vào budget/cost center theo quy tắc đã thống nhất.
- **Shared platform cost:** phần hạ tầng dùng chung có thể được phân bổ theo driver minh bạch, không gán toàn bộ cho một service.
- **Unattributed cost:** hiển thị riêng để sửa metadata/routing, không tự gán tùy tiện cho Platform Team.

### 17.2. Driver phân bổ chi phí

| Thành phần | Driver gợi ý | Cẩn trọng |
|---|---|---|
| Log ingest/storage | Bytes/event volume theo tenant/service | Compression và index overhead |
| Metrics | Active series/samples, retention tier | Cardinality có thể do template chung |
| Traces | Spans/bytes sau sampling, retention | Sampling policy khác nhau |
| Query | Query compute/bytes scanned/actor scope | Một incident có thể làm query tăng hợp lý |
| Export | Egress/artifact bytes | Hạn chế dữ liệu nhạy cảm |
| Collector | CPU/memory/egress theo pool | Shared overhead và HA |
| Support/operations | Số lượng dịch vụ, criticality hoặc workload | Tránh phân bổ theo metric khó đo |

### 17.3. Ví dụ bảng showback

~~~text
Reporting period: 2026-11 (illustrative)

Service             Logs GB    Active series    Trace spans M    Query units
billing-api         120        18,000           42               3,200
invoice-worker       55         6,500           18                 900
catalog-api          20         2,100            7                 600
Unattributed         12         1,800            4                 400
Shared collector     -          -                -               shared
~~~

Bảng này là số liệu giả định. Cần cung cấp đơn vị, cách đo, mức confidence và phân bổ shared costs. **Không dùng số showback để kết luận team làm việc kém**; dữ liệu phải phục vụ capacity, chất lượng telemetry và lựa chọn trade-off.

### 17.4. Khi nào chargeback không công bằng?

- Collector duplication do Platform Team cấu hình.
- Metric cardinality tăng do SDK/template mặc định phát nhãn không phù hợp.
- Incident lớn làm log/query volume tăng để xử lý sự cố.
- Shared service phát telemetry cho nhiều tenant nhưng mapping attribution chưa đúng.
- Retention policy pháp lý bắt buộc giữ dữ liệu lâu hơn.

Nên có cơ chế **cost dispute và platform-caused adjustment**, cùng lịch sử thay đổi profile/owner.

## 18. Budget, quota và guardrail theo telemetry profile

IDP có thể cấp một **telemetry budget mặc định** theo workload tier, thay vì mọi service được ingest vô hạn.

### 18.1. Thành phần budget

- Logs bytes/day và event rate.
- Metrics active series, samples/s và cardinality.
- Traces spans/s, sampled bytes và attribute size.
- Query concurrency, lookback và bytes scanned.
- Export bytes, artifact count và TTL.
- Collector CPU/memory và network egress.
- Retention tier/hot storage allocation.

Budget cần **phân biệt baseline và burst**. Một incident thật có thể tạo spike hợp lệ; hệ thống không nên silently drop mọi bằng chứng quan trọng khi budget vừa chạm ngưỡng.

### 18.2. Hành vi khi vượt budget

| Mức | Hành động gợi ý |
|---|---|
| Warning | Thông báo owner, dashboard cost breakdown, đề xuất giảm noise |
| Near limit | Giảm verbosity tùy policy, áp sampling/aggregation có công bố |
| Critical | Chặn dimension/extension mới gây cardinality, yêu cầu owner remediation |
| Hard safety limit | Throttle/quarantine phần vượt giới hạn theo policy, cảnh báo rõ mất telemetry |
| Recovery | Owner sửa instrumentation/profile; kiểm tra data quality và khôi phục |

Không drop **security/audit events bắt buộc** theo cùng một quota với debug logs. Phải có lớp bảo vệ riêng và quy trình khi audit pipeline không khả dụng.

### 18.3. Hợp đồng telemetry profile minh họa

~~~yaml
telemetryProfile:
  id: http-service-v2
  version: 2
  dataPolicy:
    logs:
      format: structured-json
      allowFields:
        - timestamp
        - severity
        - service.name
        - deployment.environment.name
        - error.code
        - http.route
        - trace_id
      denyFields:
        - authorization
        - cookie
        - password
        - access_token
        - request_body
      productionDebugOverride:
        requires: time-bounded-approval
    metrics:
      allowedLabels: [catalog_entity_id, environment, route, method, status_class]
      forbiddenLabels: [user_id, request_id, trace_id, raw_url]
      cardinalityBudgetRef: budget/http-service-default
    traces:
      sensitiveAttributes: drop
      samplingProfileRef: sampling/http-production
      maxAttributeBytes: 4096
  retention:
    logsPolicyRef: retention/production-operational-logs
    metricsPolicyRef: retention/service-metrics
    tracesPolicyRef: retention/production-traces
  access:
    policyRef: observability/service-scope-v3
    exportPermission: separate
  cost:
    budgetRef: telemetry/http-service-tier-2
    owner: serviceCatalog.ownerTeamId
~~~

Đây là **pseudo-schema**. Các trường như denyFields hoặc productionDebugOverride chỉ có tác dụng khi generator/collector/backend thực thi và test; YAML tự nó không lọc dữ liệu.

## 19. Kiểm thử retention và deletion như một phần vận hành

Không đủ nếu chỉ cấu hình TTL rồi tin rằng backend sẽ xóa đúng. Cần kiểm thử vòng đời từ ingest đến replica/export.

### 19.1. Ma trận retention

| Tình huống | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Record mới ingest | TTL tính theo timestamp policy đã định nghĩa | Metadata/expiry |
| Event tới muộn | Xử lý late-arrival đúng | Không xóa quá sớm |
| Resource preview hết TTL | Workload và telemetry theo lifecycle riêng | Catalog/lifecycle |
| Log hết hot retention | Chuyển archive hoặc expire đúng profile | Tier state/query behavior |
| Metrics rollup | Raw data expire, aggregate còn theo policy | Rollup integrity |
| Trace sampled | Retention không bị nhầm với audit | Data class policy |
| Legal hold được cấp | Dữ liệu scope được giữ, audit đầy đủ | Hold record |
| Legal hold được release | Retention được tính lại theo policy | Release event |
| Deletion request | Record bị loại khỏi query theo thời hạn cam kết | Query after deletion |
| Replica/index | Bản sao xử lý theo lifecycle | Replica deletion evidence |
| Backup | Hết theo lịch backup hoặc crypto-erasure đã xác định | Backup policy/report |
| Export artifact | Hết TTL/revoked, không tải được | Artifact access test |
| Cache | Không trả dữ liệu đã hết quyền/hết retention | Cache invalidation |
| Audit event | Giữ theo policy riêng, không giữ lại secret đã xóa | Audit schema review |

### 19.2. Kiểm thử deletion có giới hạn trung thực

Một deletion test nên ghi rõ **phạm vi được xác minh**: query index chính, replicas, object archive, cache, export và backup. Nếu backup bất biến chỉ được xóa khi vòng quay kết thúc, kết quả cần nói rõ mốc đó; không báo “purged everywhere” khi chỉ xóa primary index.

## 20. Kiểm thử bảo vệ dữ liệu và chi phí

### 20.1. Privacy/security tests

1. Gửi fake token trong request fixture; xác minh logger không ghi raw header.
2. Gửi email/phone giả; kiểm tra schema và redaction/projection.
3. Gửi SQL query có bind value nhạy cảm; xác minh span không chứa literal.
4. Gửi baggage bất thường; kiểm tra allowlist/size/trust boundary.
5. App tự khai tenant/service khác; gateway chặn hoặc quarantine.
6. Actor ngoài service truy cập logs/traces; backend từ chối.
7. Trace qua nhiều service; partial/redacted view không lộ span ngoài scope.
8. JIT grant hết hạn/revoke; query mới bị từ chối.
9. Export với role chỉ có search; bị chặn.
10. Support bundle không chứa env secrets hoặc file ngoài manifest.
11. Access audit không lưu raw query/secret.
12. Notification/chat chỉ có summary và authenticated links.
13. RUM event không thu form values/session secrets.
14. Cache không trả response đã được actor khác xem.

### 20.2. Cost/quality tests

1. Route có ID động vẫn phát route template.
2. Metric label bị cấm như customerId làm contract test fail.
3. Cardinality vượt budget tạo finding và cảnh báo.
4. Retry loop không phát log vô hạn.
5. Debug override tự hết hạn.
6. Sampling giữ lỗi/chậm theo profile và giới hạn spans/attributes.
7. Collector queue/memory limiter không tạo drop im lặng.
8. Dashboard query quá rộng bị giới hạn và báo rõ.
9. Query cache giữ tenant/authorization scope.
10. Rollup histogram giữ semantics; không average p95.
11. Ingest volume bất thường có owner attribution.
12. Shared platform cost được phân bổ minh bạch.

### 20.3. Kiểm thử qua service catalog

Từ trang service, developer có thể xem budget, retention profile, data class, link dashboard và hướng dẫn debug. Kiểm tra rằng:

- Người dùng nhìn thấy policy đang áp dụng và owner chịu trách nhiệm.
- Link log/trace mở đúng environment và role.
- Người dùng không thể sửa URL để đọc tenant/service khác.
- Khi profile version đổi, dashboard và exporter vẫn tương thích.
- Khi budget vượt ngưỡng, người dùng thấy lý do và remediation có thể thực hiện.
- Khi dữ liệu hết hạn, UI không mô tả nhầm là service không phát telemetry.

## 21. Incident: secret lọt vào production logs và chi phí tăng đột biến

Giả sử sau một release, billing-api ghi header xác thực trong exception context và đồng thời metric label customerId làm active series tăng mạnh.

### 21.1. Ưu tiên ứng phó

1. **Ngăn tiếp tục phát:** rollback logging change/disable unsafe instrumentation bằng workflow có quyền.
2. **Hạn chế truy cập:** quarantine index/partition liên quan nếu có thể mà không làm mất bằng chứng cần thiết.
3. **Rotate secret:** thu hồi credential đã lộ theo quy trình.
4. **Điều tra bản sao:** tìm index, replica, cache, alert, ticket, export, backup.
5. **Đánh giá access:** ai có thể đọc/export trong khoảng thời gian đó; dùng access audit.
6. **Giảm cardinality:** loại label nguy hiểm, kiểm tra series churn và dashboard query.
7. **Purge/redact:** theo policy/backend, ghi rõ phần chưa thể xóa ngay.
8. **Xác minh phục hồi:** leak tests, cardinality budget, SLI và pipeline health.
9. **Cập nhật profile:** logger/SDK lint, policy, template và regression tests.
10. **Review:** ghi nhận thời gian phát hiện, containment, scope và việc cần cải thiện.

### 21.2. Không để tối ưu chi phí che sự cố dữ liệu

Khi chi phí tăng, không nên xóa index ngay mà chưa hiểu **dữ liệu có chứa secret cần xử lý theo incident hay không**. Ngược lại, không giữ mọi bản sao vô hạn chỉ vì “bằng chứng có thể hữu ích”. Cần phối hợp data owner, security/privacy, platform operator và incident commander theo quy trình.

## 22. Đo hiệu quả quản trị dữ liệu và chi phí

| Chỉ số | Câu hỏi |
|---|---|
| % telemetry profiles có data classification và owner | Ai chịu trách nhiệm dữ liệu? |
| % logs/traces qua schema/secret checks | Source/ingest controls có hoạt động? |
| Số secret/PII leak findings theo data class | Có lỗi nguồn lặp lại không? |
| Mean time to contain telemetry leak | Có thể cô lập và rotate nhanh không? |
| % datasets có retention/expiry được xác định | Có dữ liệu lưu vô thời hạn? |
| % deletion requests hoàn thành theo SLA | Lifecycle có vận hành được? |
| % legal holds có owner/review date | Hold có bị bỏ quên? |
| Active series và series churn theo service | Cardinality có được kiểm soát? |
| Logs GB/day, spans/s và bytes/trace | Volume đang tăng ở đâu? |
| Query cost/latency và timeout | Dashboard có bền vững? |
| Cost per service/profile hoặc per useful signal | Chi phí có gắn với giá trị? |
| % cost unattributed | Metadata/routing có thiếu? |
| Budget breach và remediation time | Owner có biết cách xử lý? |
| % export artifacts hết hạn đúng hạn | Bản sao ngoài backend có lifecycle? |
| Developer time-to-diagnosis | Giảm dữ liệu có làm mất khả năng debug? |

Không tối ưu riêng **cost per GB**. Một hệ thống rất rẻ nhưng không giữ được error traces, không phát hiện secret hoặc khiến on-call không thể debug là hệ thống thất bại.

## 23. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Log mọi request/body để “đủ dữ liệu” | PII/secret và ingest cost tăng | Allowlist, reason code, trace correlation |
| Dùng regex redaction làm control duy nhất | Secret format lạ bị lọt | Ngăn ở nguồn + ingest + query |
| Hash email rồi gọi anonymous | Có thể re-identify/link | Đánh giá pseudonymization và key management |
| Một TTL cho mọi signal | Giữ quá lâu hoặc thiếu bằng chứng | Retention theo data class/purpose |
| Chỉ xóa primary index | Replica/export/backup còn dữ liệu | Lifecycle và deletion verification |
| Legal hold không có review | Giữ dữ liệu vô thời hạn | Scope, approver, review/release |
| Dùng trace sampling để bảo vệ PII | Trace được sample vẫn có PII | Data minimization trước sampling |
| Metric labels chứa user/request IDs | Cardinality và privacy risk | Bounded dimensions |
| Chỉ đo ingest bytes | Bỏ qua query/compute/export/ops cost | Cost model đầy đủ |
| Throttle tất cả telemetry khi budget chạm | Mất tín hiệu quan trọng | Priority/data-class aware controls |
| Gắn toàn bộ cost cho service phát log | Không công bằng khi platform misconfig | Attribution và shared-cost model |
| Archive nhưng không nói query delay | Người dùng tưởng dữ liệu mất | Tier semantics và restore guidance |
| Export link không hết hạn | Bản sao tồn tại ngoài retention | Artifact TTL, revoke, audit |
| Heap dump dùng chung role logs.read | Lộ dữ liệu bộ nhớ | Privileged diagnostic operation riêng |
| Dashboard cache không xét actor | Cross-tenant leakage | No-store hoặc authorization-aware cache |
| Cost budget không có owner | Không ai remediation | Catalog owner và showback |
| Rollup bằng average percentile | SLI/trend sai | Aggregate histogram đúng ngữ nghĩa |
| Chỉ có warning nhưng không có hành động | Noise, budget vượt lâu dài | Threshold, owner, remediation path |

## 24. Checklist trước khi phát hành telemetry profile

Trước khi một template/golden path mới được cung cấp cho developer, hãy xác nhận:

1. **Purpose:** từng signal phục vụ quyết định vận hành nào?
2. **Inventory:** producer, schema, field, tenant, recipients và downstream copies đã được ghi nhận chưa?
3. **Classification:** dữ liệu operational, confidential, restricted, personal và audit có được phân loại?
4. **Minimization:** có field/body/headers nào không cần thu thập?
5. **Source safety:** logger, SDK, RUM và exception handler có allowlist và test leak?
6. **Ingest trust:** workload identity, tenant/service mapping, quarantine và quota có đúng?
7. **Query protection:** backend authz, projection, export và cache có cùng scope?
8. **Retention:** TTL theo signal/data class, timestamp, archive và backup có được công bố?
9. **Deletion/hold:** có quy trình xóa, legal hold, release và xác minh bản sao?
10. **Residency:** ingest, storage, replication, query và export có ở vùng được phép?
11. **Cost model:** logs, metrics, traces, query, storage, export, Collector và operations đã tính?
12. **Cardinality:** label allowlist, series budget và enforcement có hoạt động?
13. **Sampling:** trace/log policy có giữ tín hiệu cần thiết mà không được coi là privacy control?
14. **Budget:** warning, throttle, critical action và exception có owner?
15. **Attribution:** showback/chargeback có minh bạch và xử lý shared/platform-caused cost?
16. **Lifecycle:** profile version, migration, rollback và decommission có rõ?
17. **Evidence:** test có chứng minh retention, deletion, redaction, access và cost controls?
18. **DX:** developer có thể biết dữ liệu nào có, lưu bao lâu, cần quyền gì và cách giảm chi phí?

### Bài tập thực hành: quản trị telemetry cho golden path billing

IDP cung cấp billing-api và invoice-worker ở staging/production, thêm preview environment cho mỗi pull request. Một đợt release tạo ba vấn đề: logs tăng gấp bốn lần, metrics active series tăng vì customerId, và một exception chứa chuỗi giống token nhưng chưa rõ có phải secret thật hay không.

Hãy thiết kế phương án:

**A — Data classification:** lập inventory cho logs, metrics, traces, RUM, profiles và audit; xác định trường nào phải drop, mask, HMAC hoặc giữ với quyền riêng.

**B — Retention:** đề xuất lifecycle riêng cho staging logs, production logs, raw metrics, SLO rollups, traces, security audit, heap dump và export artifacts. Ghi rõ timestamp basis, archive, backup và legal hold.

**C — Cost analysis:** tính rough volume theo request rate × log lines/request × average bytes; ước tính active series từ label dimensions; chỉ ra query/retention/export/Collector cost chưa nằm trong ingest.

**D — Guardrails:** viết telemetry profile YAML có allowlist/denylist, retention refs, series budget, trace sampling profile, query budget và owner; phân biệt pseudo-schema với cấu hình thực thi.

**E — Incident response:** thiết kế containment/rotation/scope/purge cho token nghi bị lộ; không tuyên bố mọi backup đã xóa nếu chưa xác minh.

**F — Fair attribution:** phân bổ showback cho service, worker, preview và shared collector; xử lý phần chi phí do template/platform tạo ra.

**G — Validation:** lập ít nhất mười hai test cho secret leakage, PII, metric cardinality, trace sampling, retention expiry, legal hold/release, deletion replicas, export TTL, cross-tenant query, cache, query quota và budget breach.

Đầu ra cần có một **data inventory**, một **retention matrix**, một **cost model**, một **telemetry profile**, một **deletion/incident flow** và một **test matrix**. Đánh giá thành công khi developer có đủ dữ liệu để điều tra nhưng biết rõ **được thu gì, ai xem được, giữ đến khi nào và tín hiệu nào đang tiêu thụ ngân sách**.

**Quản lý dữ liệu nhạy cảm, thời hạn lưu giữ và chi phí quan sát là một năng lực nền tảng của IDP, không phải công việc dọn dẹp sau khi backend đã phình to.** Khi golden paths tối thiểu hóa dữ liệu ngay từ nguồn, policy bảo vệ ở ingest/query, retention và deletion có lifecycle rõ, còn budget gắn với owner và giá trị vận hành, Platform Team có thể duy trì observability hữu ích, an toàn và bền vững ở quy mô lớn.
