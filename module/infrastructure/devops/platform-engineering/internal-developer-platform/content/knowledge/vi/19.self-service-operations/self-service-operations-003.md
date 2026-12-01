# Cho phép xem log, chạy chẩn đoán và kiểm tra phụ thuộc theo quyền

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Sau khi service đi vào hoạt động, developer cần tự tìm hiểu lỗi, xem log, kiểm tra trạng thái và xác định phụ thuộc nào đang gặp vấn đề. Nếu mọi thao tác đều phải chuyển qua ticket cho nhóm vận hành, thời gian xử lý kéo dài và nhóm nền tảng trở thành điểm nghẽn.

Self-service operations cho phép người dùng thực hiện các thao tác vận hành đã được nền tảng chuẩn hóa trong phạm vi quyền của họ. Người dùng có thể xem log của service được giao, chạy các diagnostic check đã định nghĩa và kiểm tra trạng thái database, queue, DNS hoặc dịch vụ phụ thuộc. Những khả năng này cần bảo vệ dữ liệu, cô lập tenant, giới hạn hành động và ghi audit. Quyền xem log không đồng nghĩa với quyền đọc mọi log của cluster; quyền chạy chẩn đoán cũng không đồng nghĩa với quyền thực thi lệnh tùy ý trên production.

## 1. Mục tiêu và phạm vi self-service operations

Self-service operations hướng tới việc giúp developer trả lời nhanh các câu hỏi vận hành phổ biến:

- Service có đang chạy và nhận traffic không?
- Request lỗi bắt đầu từ thời điểm nào và ảnh hưởng endpoint nào?
- Log nào liên quan đến request hoặc correlation ID đang điều tra?
- Database, cache, queue hoặc API phụ thuộc có thể truy cập được không?
- DNS, TLS, authentication và network path có hoạt động đúng không?
- Một deployment hoặc cấu hình gần đây có liên quan đến sự cố không?
- Người dùng có thể tự khắc phục theo runbook nào, hay cần escalation tới operator?

Một nền tảng có thể cung cấp ba nhóm năng lực:

| Năng lực | Mục đích | Ví dụ |
|---|---|---|
| Log exploration | Tìm và xem sự kiện liên quan đến service | Lọc theo thời gian, severity, environment, trace ID |
| Diagnostic actions | Chạy kiểm tra đã được định nghĩa và giới hạn | Health check, DNS lookup, TLS validation, connectivity check |
| Dependency inspection | Xem trạng thái và quan hệ của dịch vụ phụ thuộc | Database availability, queue lag, cache reachability, upstream health |

Năng lực nên được cung cấp theo service, môi trường, resource scope và vai trò. Developer chỉ cần thấy dữ liệu đủ để điều tra service mình phụ trách; operator hoặc SRE có thể có quyền rộng hơn khi xử lý incident.

## 2. Thiết kế quyền truy cập theo principal, resource và action

Quyền self-service operations cần được kiểm tra ở backend mỗi lần truy vấn hoặc thực thi. Một quyết định authorization thường xét bốn thành phần:

- **Principal:** người dùng hoặc workload identity đang yêu cầu.
- **Resource:** service, environment, namespace, dependency hoặc log stream.
- **Action:** xem log, xem metadata, chạy diagnostic, xem kết quả hoặc thực hiện remediation.
- **Context:** team owner, incident, môi trường, thời gian, mức nhạy cảm và trạng thái phê duyệt.

RBAC (Role-Based Access Control) có thể xác định vai trò như developer, service owner, on-call engineer, SRE hoặc platform operator. ABAC (Attribute-Based Access Control) bổ sung điều kiện theo thuộc tính của service, environment và request.

### Ví dụ vai trò và quyền

| Vai trò | Xem log service | Chạy diagnostic read-only | Xem dependency metadata | Remediation production |
|---|---|---|---|---|
| Developer | Service thuộc team, theo môi trường được phép | Các check chuẩn trong scope | Dependency của service được giao | Không mặc định |
| Service owner | Service sở hữu và log liên quan | Các check chuẩn và check owner được cấp | Quan hệ dependency và trạng thái liên quan | Theo policy và approval |
| On-call engineer | Service trong lịch trực hoặc incident scope | Check mở rộng theo runbook | Dependency cần cho incident | Có thể được cấp quyền tạm thời |
| SRE | Phạm vi hệ thống được phân công | Diagnostic cấp nền tảng | Dependency liên service | Theo quyền vận hành |
| Platform operator | Theo phạm vi vận hành | Check nền tảng và provider | Metadata vận hành | Theo change/incident process |

Bảng này là mô hình tham khảo. Một người có thể giữ nhiều vai trò, nhưng mỗi role cần scope rõ ràng. Ví dụ, `service-owner` của `orders-api` không mặc nhiên được xem log của `payments-api` dù hai service cùng chạy trong một cluster.

### Scope theo service và environment

Một quyền nên gắn với định danh ổn định thay vì chỉ dựa vào tên hiển thị. Scope có thể gồm:

- `serviceId`: service được quản lý trong catalog.
- `environment`: development, staging hoặc production.
- `resourceId`: namespace, workload, database hoặc queue cụ thể.
- `dataClass`: mức phân loại dữ liệu có thể xuất hiện trong log.
- `action`: `logs.read`, `diagnostics.run`, `dependencies.read` hoặc `remediation.execute`.

Backend cần kiểm tra cả quan hệ ownership và quyền thực tế tại thời điểm truy vấn. Không nên tin `serviceId` hoặc `teamId` do client gửi lên mà không đối chiếu với catalog và identity provider.

### Ví dụ policy minh họa

```text
ALLOW logs.read
  IF principal is member of resource.ownerTeam
  AND resource.serviceId is within principal.assignedServices
  AND resource.environment in principal.allowedEnvironments
  AND resource.dataClass <= principal.maxDataClass

ALLOW diagnostics.run
  IF principal has role service-operator
  AND diagnostic.id in diagnostic.allowlist
  AND diagnostic.serviceId is within principal.assignedServices
  AND diagnostic.mode == "read-only"

DENY remediation.execute
  IF resource.environment == "production"
  AND request.approval.status != "approved"
```

Đây là pseudo-policy để giải thích ý tưởng, không phải cú pháp của một policy engine cụ thể. Triển khai thực tế cần default-deny, test cả allow và deny, đồng thời xử lý quyền khẩn cấp theo quy trình riêng.

## 3. Cung cấp log an toàn và hữu ích

Log giúp developer hiểu ứng dụng đã làm gì và lỗi xuất hiện ở đâu. Tuy nhiên, log có thể chứa token, session identifier, dữ liệu cá nhân, payload nghiệp vụ hoặc thông tin hạ tầng. Self-service log viewer cần cân bằng khả năng điều tra với nguyên tắc bảo vệ dữ liệu.

### Chọn phạm vi log

Người dùng nên bắt đầu từ service và environment cụ thể. Log query có thể hỗ trợ các bộ lọc:

- Khoảng thời gian bắt đầu/kết thúc.
- Severity hoặc level.
- Service, workload, pod hoặc instance.
- Namespace và environment.
- Trace ID, request ID hoặc correlation ID.
- Component hoặc logger.
- Mã lỗi đã chuẩn hóa.

Không nên mặc định trả về log toàn cluster. Query cần giới hạn thời gian, số dòng, kích thước kết quả và phạm vi tài nguyên. Nếu cần tìm kiếm liên service, backend phải xác thực quyền riêng trên từng service hoặc dùng một incident scope được phê duyệt.

### Redaction và phân loại dữ liệu

Trước khi log được hiển thị, hệ thống cần áp dụng chính sách bảo vệ dữ liệu:

- Loại bỏ hoặc che token, password, API key, private key và cookie.
- Không ghi secret thô vào log ngay từ ứng dụng nếu có thể tránh.
- Che hoặc loại bỏ dữ liệu cá nhân và payload nhạy cảm theo data classification.
- Giới hạn quyền xem field hoặc log stream có mức nhạy cảm cao.
- Không trả stack trace hoặc internal endpoint vượt quá phạm vi người dùng được phép.
- Áp dụng retention và deletion theo policy của tổ chức.

Redaction ở giao diện không đủ nếu API vẫn trả raw log cho client. Cần áp dụng tại pipeline ingest hoặc query service, và bảo vệ cả export, download, API response lẫn log của chính hệ thống truy vấn. Khi cần dữ liệu nhạy cảm để điều tra, quyền truy cập phải được cấp riêng, có thời hạn và có audit.

### Không cho phép query tùy ý không giới hạn

Log explorer có thể hỗ trợ ngôn ngữ truy vấn, nhưng cần giới hạn nguồn dữ liệu và chi phí thực thi. Có thể cung cấp query builder hoặc tập cú pháp được kiểm soát, giới hạn thời gian và cardinality, đồng thời chặn truy vấn vượt phạm vi quyền. Không nên cho người dùng truyền tên index hoặc tenant bất kỳ để bỏ qua resource scope.

### Ví dụ API truy vấn log

```http
GET /v1/services/svc-orders/environments/production/logs
    ?from=2026-12-01T09:00:00Z
    &to=2026-12-01T09:15:00Z
    &level=error
    &limit=100
Authorization: Bearer <access-token>
```

Response có thể gồm timestamp, severity, message đã redacted, trace ID và metadata an toàn. API cần trả pagination cursor thay vì cho phép lấy một tập kết quả không giới hạn. Token chỉ có quyền trên service/environment phù hợp; backend cần xác minh quyền trước khi chạy query.

## 4. Chạy diagnostic actions theo allowlist

Diagnostic action là một thao tác kiểm tra được định nghĩa trước, có input schema, quyền cần thiết, timeout, output schema và mức ảnh hưởng. Ví dụ:

- Kiểm tra health/readiness endpoint.
- Resolve DNS và kiểm tra record.
- Xác minh TLS certificate và hostname.
- Kiểm tra kết nối tới database hoặc cache mà không đọc dữ liệu nghiệp vụ.
- Kiểm tra queue/topic tồn tại và trạng thái consumer lag.
- Kiểm tra endpoint upstream và thời gian phản hồi.
- Kiểm tra cấu hình runtime hoặc resource quota.
- Kiểm tra dependency graph và trạng thái provider.

Nền tảng nên cung cấp catalog diagnostic đã được review thay vì cho phép người dùng nhập shell command tùy ý trên pod hoặc node production.

### Định nghĩa một diagnostic action

Một action nên khai báo:

- ID, version, mô tả và owner.
- Loại resource và environment hỗ trợ.
- Role/scope được phép gọi.
- Input schema và validation.
- Execution identity và network scope.
- Timeout, rate limit và concurrency limit.
- Mode: read-only hay có side effect.
- Output schema, redaction và mức nhạy cảm.
- Correlation ID, audit event và runbook liên quan.

Ví dụ cấu trúc:

```yaml
diagnostic:
  id: database-connectivity
  version: 1.2.0
  owner: platform-operations
  description: Kiểm tra kết nối tới database được khai báo cho service
  scope:
    resourceType: database-reference
    environments: [development, staging, production]
  mode: read-only
  timeoutSeconds: 10
  rateLimit:
    requestsPerMinute: 6
  permissions:
    - diagnostics.run
  inputs:
    databaseRef:
      type: resource-reference
      required: true
  outputs:
    - connectivityStatus
    - latencyMs
    - errorCategory
```

Đây là ví dụ mô hình hóa. Diagnostic thực tế cần xác định rõ nó kiểm tra điều gì, có tạo connection hay tải dữ liệu không, và output nào có thể được hiển thị cho developer. Kết quả `connectivityStatus: healthy` không chứng minh database query nghiệp vụ luôn thành công.

### Không biến diagnostic thành remote shell

Cho phép chạy lệnh tùy ý trên production có thể dẫn đến đọc secret, truy cập dữ liệu, thay đổi file, cài công cụ hoặc làm cạn tài nguyên. Nếu cần shell hoặc debug session, đó là năng lực đặc biệt với quy trình cấp quyền, thời hạn, audit, container/namespace scope và kiểm soát lệnh riêng. Không nên gộp nó vào nút “Run diagnostics”.

## 5. Kiểm tra phụ thuộc và dependency health

Ứng dụng thường phụ thuộc vào database, cache, queue, object storage, API nội bộ và dịch vụ bên ngoài. Một endpoint của ứng dụng có thể lỗi dù chính workload vẫn healthy vì một dependency không sẵn sàng.

IDP nên biểu diễn dependency trong catalog hoặc service graph và cung cấp các check có thể trả lời:

- Dependency có tồn tại và đúng resource reference không?
- Endpoint có resolve được DNS không?
- TLS certificate còn hiệu lực và hostname có khớp không?
- Kết nối mạng có thành công trong phạm vi được phép không?
- Authentication có hoạt động với workload identity của service không?
- Service phụ trợ có healthy hoặc đang degraded không?
- Queue lag, connection pool hoặc error rate có vượt ngưỡng không?
- Phiên bản client/protocol có nằm trong support matrix không?

### Kiểm tra theo từng lớp

| Lớp | Kiểm tra | Điều kết quả có thể kết luận |
|---|---|---|
| Discovery | DNS lookup, service discovery | Tên dịch vụ có được phân giải theo góc nhìn của probe không |
| Network | TCP connect, route hoặc network policy result | Có thể mở kết nối tới đích trong phạm vi probe không |
| Transport security | TLS handshake, certificate expiry, hostname | Kênh TLS có thiết lập được và certificate có hợp lệ không |
| Authentication | Token acquisition hoặc auth handshake an toàn | Identity được dùng bởi probe có xác thực được không |
| Protocol | Health API hoặc protocol ping | Endpoint có phản hồi theo giao thức được kiểm tra không |
| Application | Synthetic transaction đã được phê duyệt | Một luồng nghiệp vụ thử nghiệm có hoàn tất không |
| Performance | Latency, timeout, queue lag, pool saturation | Có tín hiệu suy giảm theo ngưỡng đo hay không |

Mỗi lớp kiểm tra chỉ cung cấp bằng chứng trong phạm vi của nó. Ví dụ, TCP connect thành công không có nghĩa ứng dụng có quyền query database; TLS hợp lệ không chứng minh dependency đang xử lý request đúng.

### Dependency graph và tác động lan truyền

Dependency graph có thể hiển thị service phụ thuộc trực tiếp và gián tiếp, cùng trạng thái gần nhất. Khi `orders-api` gặp lỗi, developer có thể xem `orders-db`, `pricing-api` và `events-broker` có dấu hiệu bất thường không.

Tuy nhiên, không nên hiển thị mọi metadata của dependency cho mọi người. Một service có thể phụ thuộc vào hệ thống nhạy cảm hoặc của team khác. UI cần lọc theo quyền và chỉ hiển thị thông tin tối thiểu cần thiết, ví dụ tên dịch vụ, trạng thái tổng quát, owner contact được phép công khai và liên kết yêu cầu hỗ trợ.

### Freshness của kết quả

Trạng thái dependency cần kèm thời điểm kiểm tra và nguồn. Một kết quả `healthy` từ 30 phút trước không thể đại diện cho trạng thái hiện tại. Giao diện nên hiển thị `checkedAt`, probe version và thời gian hết hạn của kết quả; nếu dữ liệu quá cũ hoặc provider không truy cập được, hiển thị `unknown` thay vì suy ra healthy.

## 6. Diagnostic trong production cần an toàn và ít tác động

Diagnostic production có thể tạo tải hoặc thay đổi trạng thái nếu thiết kế không cẩn thận. Ngay cả thao tác đọc cũng có thể tiêu thụ connection, CPU, I/O hoặc gọi một endpoint có side effect.

Các biện pháp bảo vệ gồm:

- Ưu tiên check read-only và synthetic request có dữ liệu thử nghiệm.
- Giới hạn timeout, payload, concurrency và tần suất chạy.
- Chạy từ probe identity có quyền tối thiểu.
- Giới hạn network egress tới dependency cần kiểm tra.
- Không in secret hoặc payload nghiệp vụ ra output.
- Không chạy check nặng vào giờ cao điểm nếu có thể ảnh hưởng service.
- Có circuit breaker khi dependency đang quá tải.
- Ghi audit và correlation ID cho mỗi lần chạy.
- Công bố mức ảnh hưởng và điều kiện sử dụng trước khi thực thi.

Nếu diagnostic có thể restart pod, flush cache, replay message, rotate secret hoặc thay đổi resource, nó không còn là read-only check. Cần chuyển sang remediation workflow với precondition, approval, execution plan, rollback/compensation và quyền riêng.

## 7. Phân biệt chẩn đoán, remediation và thao tác thay đổi

Giao diện self-service cần phân biệt rõ ba nhóm hành động:

| Nhóm | Ví dụ | Kiểm soát |
|---|---|---|
| Observe | Xem log, metric, trace, dependency state | Quyền đọc theo resource/data scope, redaction và audit |
| Diagnose | DNS check, TLS check, connectivity probe, health test | Allowlist, input schema, timeout, read-only identity và rate limit |
| Remediate | Restart, scale, rollback, rotate secret, replay job | Authorization tăng cường, preview, approval khi cần, audit và postcondition |

Nút hoặc API không nên dùng từ “diagnose” cho thao tác có side effect. Tên action phải mô tả đúng điều sẽ xảy ra và phạm vi ảnh hưởng.

### Ví dụ remediation có kiểm soát

Nếu developer phát hiện một deployment staging bị unhealthy, họ có thể được phép yêu cầu restart theo runbook. Workflow cần xác minh service/environment, kiểm tra rollout status, áp dụng giới hạn số lần và ghi lại kết quả. Với production, restart có thể cần quyền on-call hoặc approval theo policy.

Không nên cung cấp một nút “Fix automatically” không mô tả hành động. Người dùng cần xem resource, action, điều kiện, tác động và cách theo dõi trước khi xác nhận.

## 8. Audit, privacy và retention

Self-service operations cần ghi lại cả việc truy cập dữ liệu lẫn thực thi diagnostic. Audit event tối thiểu nên có:

- Actor và role/identity đã được dùng.
- Service, environment và resource scope.
- Action, diagnostic ID/version hoặc query reference.
- Thời điểm bắt đầu/kết thúc và correlation ID.
- Kết quả, error category và số lượng bản ghi trả về.
- Approval/incident reference nếu có.
- Chính sách redaction và data classification áp dụng.

Không nhất thiết lưu nguyên văn mọi truy vấn nếu truy vấn có thể chứa dữ liệu nhạy cảm. Có thể lưu query fingerprint, filter đã chuẩn hóa và metadata cần thiết. Log của audit service cần được bảo vệ khỏi sửa/xóa trái phép và có retention phù hợp.

### Bảo vệ dữ liệu log

Chính sách log cần xác định:

- Data classification của từng stream hoặc field.
- Ai được đọc, export và chia sẻ.
- Retention và deletion schedule.
- Redaction ở ingest/query/export.
- Cách xử lý legal hold hoặc incident investigation nếu có.
- Cách truy cập dữ liệu nhạy cảm theo thời hạn và approval.

Không nên dùng một retention dài cho mọi log. Log debug có thể được giữ ngắn hơn audit/security event. Dữ liệu cần lưu lâu phải có mục đích và quyền truy cập tương ứng.

## 9. API và trải nghiệm người dùng

API nên tách endpoint quan sát, diagnostic và remediation. Ví dụ:

```http
GET /v1/services/svc-orders/environments/staging/logs?level=error&limit=100
GET /v1/services/svc-orders/dependencies
POST /v1/services/svc-orders/diagnostics/database-connectivity/runs
GET /v1/diagnostic-runs/diag-72a1
```

Request chạy diagnostic có thể chứa resource reference và input đã được schema kiểm tra. Response ban đầu nên trả run ID và trạng thái bất đồng bộ nếu probe mất thời gian:

```json
{
  "runId": "diag-72a1",
  "serviceId": "svc-orders",
  "diagnostic": "database-connectivity@1.2.0",
  "status": "RUNNING",
  "statusUrl": "/v1/diagnostic-runs/diag-72a1",
  "correlationId": "corr-1f20"
}
```

Kết quả hoàn tất có thể trả trạng thái, latency, error category, `checkedAt`, probe location và runbook link. Không trả connection string, token, raw query hoặc dữ liệu database.

### UI cần hiển thị điều gì?

- Service và environment đang được điều tra.
- Khoảng thời gian log và bộ lọc hiện tại.
- Mức quyền và giới hạn dữ liệu đang áp dụng.
- Diagnostic action, mô tả, tác động và timeout.
- Trạng thái chạy, thời điểm kiểm tra và kết quả.
- Dependency graph với trạng thái và freshness.
- Correlation ID để chuyển cho operator khi cần.
- Runbook, owner contact và đường escalation.

Kết quả `unknown`, `stale` hoặc `not authorized` cần được phân biệt với `unhealthy`. Không có quyền xem dữ liệu không có nghĩa dependency đang lỗi; không lấy được trạng thái cũng không chứng minh dependency khỏe.

## 10. Ví dụ luồng tự điều tra lỗi service

Giả sử `orders-api` trên production có tỷ lệ lỗi tăng. Developer được cấp quyền đọc log service và chạy diagnostic read-only trong phạm vi service.

1. Developer mở service trong catalog; backend xác minh họ thuộc team owner và được phép xem log production đã redacted.
2. Developer chọn khoảng thời gian có lỗi và lọc theo severity `error`.
3. Log viewer trả các sự kiện có trace ID và correlation ID; field nhạy cảm đã được che.
4. Developer mở dependency view để xem trạng thái database, pricing API và message broker.
5. Developer chạy `database-connectivity` và `upstream-health` từ catalog diagnostic.
6. Kết quả cho thấy kết nối database thành công nhưng latency cao; upstream pricing API đang degraded.
7. UI hiển thị thời điểm kiểm tra, probe location và runbook phù hợp; không tự động restart hoặc thay đổi production.
8. Developer đính kèm correlation ID và kết quả diagnostic vào incident/ticket để on-call tiếp tục xử lý.

Luồng này giúp developer thu thập bằng chứng trước khi escalation, giảm trao đổi qua lại và không trao quyền thay đổi production ngoài phạm vi được cấp.

## 11. Kiến trúc triển khai self-service operations

Một kiến trúc tham khảo gồm:

```mermaid
flowchart TD
    USER["Developer / Service owner"] --> PORTAL["Developer Portal / CLI"]
    PORTAL --> API["Operations API"]
    API --> AUTH["Identity + RBAC/ABAC + Policy"]
    AUTH -->|Allowed| ROUTER["Scope-aware operations router"]
    AUTH -->|Denied| DENY["Deny + audit"]
    ROUTER --> LOGS["Log query service"]
    ROUTER --> DIAG["Diagnostic runner"]
    ROUTER --> DEPS["Dependency graph / health adapter"]
    LOGS --> REDACT["Filter + redact + paginate"]
    DIAG --> SANDBOX["Allowlisted read-only probes"]
    DEPS --> PROVIDERS["Service / DB / Queue / DNS adapters"]
    REDACT --> RESULT["Scoped result"]
    SANDBOX --> RESULT
    PROVIDERS --> RESULT
    RESULT --> AUDIT["Audit + correlation + metrics"]
    RESULT --> PORTAL
```

Operations router cần truyền scope đã xác thực tới các adapter; không để adapter tin vào resource ID do client tự khai báo. Diagnostic runner nên chạy trong môi trường cô lập, với identity và network policy giới hạn. Log query service cần áp dụng redaction và tenant isolation trước khi trả kết quả.

## 12. Quản lý catalog diagnostic và runbook

Diagnostic action cần có vòng đời giống template hoặc workflow:

- Owner chịu trách nhiệm.
- Version và compatibility với runtime/provider.
- Input/output schema.
- Permission và resource scope.
- Timeout, retry và rate limit.
- Test trong môi trường cô lập.
- Tài liệu, runbook và giới hạn đã biết.
- Deprecation và thông báo khi thay đổi.

Runbook nên mô tả dấu hiệu, cách đọc kết quả, điều kiện escalation và remediation được phép. Một diagnostic chỉ nên được phát hành khi output đủ rõ để người dùng không hiểu nhầm. Ví dụ, “TCP connect successful” cần nói rõ probe chạy từ đâu và không xác nhận authentication hoặc query nghiệp vụ.

### Kiểm thử trước khi phát hành

Các test nên bao gồm:

- Input hợp lệ và không hợp lệ.
- Principal có quyền và không có quyền.
- Truy cập chéo service/team/environment.
- Redaction với token, PII và payload nhạy cảm.
- Timeout, rate limit và provider unavailable.
- Output schema và error mapping.
- Diagnostic không tạo side effect ngoài khai báo.
- Audit event được ghi kể cả khi action bị từ chối.
- Log query pagination và giới hạn kết quả.

## 13. Đo lường chất lượng self-service operations

Nhóm nền tảng cần đo khả năng giúp developer tự điều tra mà không tạo rủi ro dữ liệu hoặc tăng tải vận hành.

| Chỉ số | Ý nghĩa |
|---|---|
| Self-service investigation rate | Tỷ lệ lần điều tra hoàn tất với log/diagnostic mà không cần operator thao tác trực tiếp |
| Time to first useful signal | Thời gian từ lúc mở điều tra đến khi có log hoặc check hữu ích đầu tiên |
| Diagnostic success rate | Tỷ lệ diagnostic hoàn tất với kết quả hợp lệ |
| Permission denial rate | Số lần bị từ chối theo action/scope, giúp phát hiện policy khó hiểu hoặc truy cập sai |
| Redaction finding count | Số sự kiện nhạy cảm bị phát hiện trong kiểm tra log/output |
| Diagnostic timeout rate | Tỷ lệ probe vượt timeout hoặc không hoàn tất |
| Dependency visibility coverage | Tỷ lệ dependency quan trọng có trạng thái và owner được liên kết |
| Stale dependency result rate | Tỷ lệ trạng thái dependency đã quá thời hạn freshness |
| Escalation with evidence rate | Tỷ lệ escalation có correlation ID, log context và kết quả diagnostic hữu ích |
| Audit coverage | Tỷ lệ truy cập và diagnostic có audit record đầy đủ |

Không nên tối ưu số lượt diagnostic bằng cách khuyến khích chạy check liên tục. Tần suất cần được giới hạn và metric nên phản ánh thời gian tìm được tín hiệu hữu ích, độ chính xác và tác động lên hệ thống.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Cho developer xem log toàn cluster | Lộ dữ liệu giữa team và service | Scope theo service, environment và data classification |
| Chỉ redaction ở frontend | Raw log vẫn có thể lộ qua API/export | Redaction ở ingest/query/export và bảo vệ response |
| Cho chạy shell command tùy ý như diagnostic | Có thể đọc secret hoặc thay đổi production | Allowlist action có schema, timeout và identity riêng |
| Coi TCP connect thành công là dependency healthy | Bỏ sót lỗi authentication hoặc application protocol | Kiểm tra theo nhiều lớp và mô tả giới hạn kết quả |
| Hiển thị trạng thái dependency không có timestamp | Người dùng tin dữ liệu cũ là hiện trạng | Hiển thị freshness, probe source và `checkedAt` |
| Gộp diagnose và remediate | Thao tác thay đổi xảy ra mà người dùng không nhận biết | Tách Observe, Diagnose và Remediate |
| Cho query log không giới hạn | Tăng chi phí và gây tải hệ thống logging | Time range, result limit, pagination và rate limit |
| Không audit truy cập log | Không truy vết được việc xem dữ liệu nhạy cảm | Audit cả query, export và diagnostic run |
| Không giới hạn diagnostic production | Probe có thể gây tải hoặc làm gián đoạn service | Timeout, concurrency, circuit breaker và read-only scope |
| Không có owner cho diagnostic | Check lỗi thời hoặc output gây hiểu nhầm | Owner, version, test và deprecation lifecycle |

## Câu hỏi tự kiểm tra

1. Self-service operations cần cung cấp những năng lực nào để developer tự điều tra lỗi?
2. Vì sao quyền xem log phải được giới hạn theo service, environment và data classification?
3. RBAC và ABAC được kết hợp như thế nào để kiểm soát log query và diagnostic action?
4. Redaction cần được áp dụng ở những lớp nào để tránh lộ dữ liệu qua API hoặc export?
5. Một diagnostic action cần khai báo những thuộc tính nào trước khi được đưa vào catalog?
6. Vì sao allowlist diagnostic an toàn hơn cho phép chạy shell command tùy ý trên production?
7. TCP, TLS, authentication, protocol và application checks chứng minh những điều gì khác nhau?
8. Làm thế nào để dependency graph hiển thị hữu ích mà không tiết lộ metadata ngoài quyền?
9. Vì sao kết quả dependency cần timestamp và freshness state?
10. Khi nào một thao tác phải được phân loại là remediation và cần approval riêng?
11. Metric nào cho biết self-service giúp rút ngắn điều tra mà vẫn bảo vệ dữ liệu và hệ thống?

Self-service operations có giá trị khi developer nhìn thấy đủ bằng chứng để tự hiểu tình trạng service và dependency, trong khi dữ liệu và hành động vẫn nằm trong phạm vi quyền được cấp. Khi log được giới hạn và redacted, diagnostic được allowlist, dependency check có freshness rõ ràng và mọi truy cập được audit, IDP có thể giảm thời gian điều tra mà vẫn bảo vệ production và ranh giới giữa các team.
