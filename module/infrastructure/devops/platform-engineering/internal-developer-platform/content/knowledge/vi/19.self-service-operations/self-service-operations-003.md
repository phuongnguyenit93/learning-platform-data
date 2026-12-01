# Cho phép xem log, chạy chẩn đoán và kiểm tra phụ thuộc theo quyền

## Mục tiêu bài học và bối cảnh

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được phát triển như **một sản phẩm nội bộ**: developer tự tạo dịch vụ, cấp tài nguyên, triển khai theo golden path và vận hành thông qua service catalog, template, self-service API, chính sách bảo vệ và các công cụ đo trải nghiệm nhà phát triển. Những khả năng này chỉ hữu ích lâu dài nếu khi có lỗi, đội sở hữu dịch vụ có thể **tìm bằng chứng, khoanh vùng nguyên nhân và quyết định bước xử lý** mà không phải xin quyền admin hoặc gửi ticket chỉ để xem log.

Chủ đề **“Cho phép xem log, chạy chẩn đoán và kiểm tra phụ thuộc theo quyền”** nằm trong chương **Vận hành tự phục vụ**. Nó tập trung vào những hành động chẩn đoán có tác động thấp hoặc có phạm vi được giới hạn, chứ không phải cho developer toàn quyền chạy lệnh trong cluster. Ba nhu cầu khác nhau cần có hợp đồng riêng:

1. **Xem log:** tìm sự kiện ứng dụng và nền tảng liên quan tới một service, môi trường, deployment hoặc request cụ thể; giữ đúng quyền đọc và bảo vệ dữ liệu.
2. **Chạy chẩn đoán:** thực thi một bộ kiểm tra đã định nghĩa, có input kiểu dữ liệu, quyền, thời hạn, nguồn dữ liệu và kết quả có thể giải thích.
3. **Kiểm tra phụ thuộc:** xác minh từ góc nhìn của workload xem kết nối/định danh/khả năng đáp ứng của database, queue, cache, HTTP downstream, DNS hoặc các capability khác có phù hợp hay không.

Đây không phải những thao tác vô hại tuyệt đối. Log có thể chứa dữ liệu cá nhân, token, khóa, nội dung thanh toán hoặc thông tin vận hành nhạy cảm. Một phép chẩn đoán có thể tạo traffic, tiêu tốn quota hoặc vô tình trở thành **SSRF/network scanning** nếu người dùng chọn URL và port bất kỳ. Truy vấn log không giới hạn có thể quá tải hệ quan sát và tiết lộ dữ liệu của team khác. Vì thế, **quyền, phạm vi và rào chắn** là một phần của thiết kế sản phẩm, không phải lớp bổ sung sau khi xây xong giao diện.

Sau bài học, bạn có thể:

- Chuyển lời yêu cầu “xem log”, “chạy lệnh kiểm tra”, “test kết nối” thành **job-to-be-done** với kết quả kiểm chứng được.
- Thiết kế service catalog và resource resolver để chọn đúng dịch vụ, môi trường, phiên bản và dependency.
- Tạo **log access contract** gồm phân quyền, lọc, thời gian lưu, truy vấn có giới hạn, redaction, audit và quyền export.
- Xây **diagnostic action catalog** theo allowlist, quyền thực thi tối thiểu, chống command injection và có giới hạn thời gian/tài nguyên.
- Thiết kế **dependency check** đủ ý nghĩa, không nhầm network reachability với application readiness, authentication hoặc business correctness.
- Kết nối operation ID, trace/correlation ID, deployment timeline, logs, metrics và runbook để phục vụ điều tra sự cố.
- Kiểm tra các tình huống sai quyền, tenant isolation, truy vấn quá tải, SSRF, dữ liệu nhạy cảm, kết quả không đầy đủ và sự cố của hệ quan sát.
- Đánh giá hiệu quả bằng thời gian khoanh vùng nguyên nhân và mức độ tự chẩn đoán thành công, không chỉ số lần mở dashboard.

**Tình huống xuyên suốt:** Dịch vụ **inventory-api** thuộc **team-inventory**, chạy trên dev, staging và production. Sau một lần deploy, một số request trả HTTP 503; dashboard cho thấy lỗi tăng nhưng không rõ là từ code mới, database, DNS hay quyền gọi một service phụ thuộc. Developer cần tìm đúng logs và triển khai các phép kiểm tra theo quyền. Bên cạnh đó, **notification-worker** cho thấy điều tra queue lag và consumer failure khác với HTTP API.

Các API, dữ liệu cấu hình, địa chỉ và thời gian trong bài là **ví dụ thiết kế**, không phải cấu hình hay quyền thực tế của một tổ chức.

## 1. Chẩn đoán tự phục vụ bắt đầu từ câu hỏi người dùng

### 1.1. Phân biệt nhu cầu quan sát và nhu cầu sửa đổi

Một developer nói “Tôi cần SSH vào pod để xem chuyện gì xảy ra” chưa chắc thực sự cần shell. Có thể họ cần xem log theo request ID, xác định biến cấu hình đang có hiệu lực hoặc test quyền kết nối tới database.

| Người dùng nói | Job thực sự | Bằng chứng đạt mục tiêu | Không nên mặc định cấp |
|---|---|---|---|
| “Cho xem log của production” | Tìm sự kiện lỗi liên quan request/deployment | Log được lọc đúng service, thời gian và phạm vi quyền | Quyền đọc toàn bộ log mọi tenant |
| “Cho chạy curl trong pod” | Xác minh một HTTP dependency có reachable và đúng TLS/auth hay không | Kết quả kiểm tra endpoint đã đăng ký, với timeout và status rõ | Shell hoặc arbitrary URL/port |
| “Tôi muốn kiểm tra DB” | Biết service có thể dùng danh tính hợp lệ kết nối DB hay không | DNS/TCP/TLS/auth và truy vấn read-only đã được duyệt theo capability | Database admin hoặc truy vấn SQL tự do |
| “Queue đang tắc” | Xác định lag, consumer status, DLQ và lỗi xử lý | Đọc được backlog, offset, retry, lỗi handler | Quyền purge/replay queue |
| “Tôi không thấy logs” | Biết log pipeline, quyền hay time range có vấn đề | Có kết luận data source unavailable, permission denied hoặc no events | Mở quyền truy vấn không giới hạn |
| “Tôi cần điều tra lỗi sau deploy” | Tương quan release, traces, logs, dependency | Timeline và evidence liên quan bản thay đổi | Rollback/restart ngay khi chưa xác định phạm vi |

**Tự phục vụ chẩn đoán không đồng nghĩa tự phục vụ sửa chữa.** Một action đọc trạng thái dependency có thể được cấp cho developer; một action thay credential hoặc restart database cần hợp đồng và quyền khác.

### 1.2. Thiết kế theo một hành trình triage

Ví dụ inventory-api trả 503:

1. Chọn dịch vụ và môi trường trong catalog.
2. Xem **health, alert, phiên bản đang chạy và thay đổi gần nhất**.
3. Lọc log theo thời gian bắt đầu lỗi, deployment ID hoặc trace ID.
4. Đọc thông điệp lỗi **đã được redacted** và liên kết trace/metric liên quan.
5. Xác định dependency nào nằm trên đường request thất bại.
6. Chạy **các phép kiểm tra được hỗ trợ** trên dependency đã khai báo: service discovery, DNS, TLS, authentication probe hoặc capability health.
7. Nhận kết quả phân lớp, biết giới hạn của kết luận và đường hành động tiếp theo.
8. Ghi chép evidence/diagnostic ID vào ticket/incident hoặc thực hiện một recovery action riêng nếu có quyền.

**Definition of Done (DoD) của chẩn đoán** không phải “đã xem 300 dòng log”. Có thể là “xác định được nguyên nhân có bằng chứng” hoặc “khoanh vùng dependency/service chịu trách nhiệm, mức chắc chắn và bước tiếp theo”; nếu chưa đủ thông tin, hệ thống phải hiển thị **UNKNOWN/INCONCLUSIVE**.

### 1.3. Những đối tượng cần trải nghiệm khác nhau

| Vai trò | Nhu cầu điển hình | Phạm vi được công bố |
|---|---|---|
| Developer của service | Debug code và lỗi staging/production theo policy | Log/traces/diagnostics của service mình, có bảo vệ dữ liệu |
| Service owner / tech lead | Tương quan lỗi nhiều deployment, phân quyền team | History, SLO, dependency metadata, quyền theo trách nhiệm |
| On-call | Điều tra production nhanh và phối hợp sự cố | Access có audit, incident context, escalation |
| SRE/platform engineer | Chẩn đoán capability/platform shared | Quyền của platform và dữ liệu có phạm vi cần thiết |
| Security/privacy owner | Điều tra truy cập và rò rỉ dữ liệu | Audit, phân loại dữ liệu, policy findings |
| Support engineer | Hỗ trợ workflow lỗi hoặc mất telemetry | Operation logs, trạng thái collector, quyền tối thiểu |

Không suy rằng mọi người cùng thuộc một team sẽ có quyền xem mọi loại dữ liệu của service. Dữ liệu payload, thông tin khách hàng và secret có thể cần **additional restrictions** ngay cả đối với team owner.

## 2. Catalog, identity và ranh giới truy cập

### 2.1. Service catalog làm điểm vào, không làm nguồn cấp quyền duy nhất

Một developer thường biết tên **inventory-api** chứ không biết namespace, deployment UID, log index hoặc cụm đang chạy. Service catalog cần cung cấp đường điều hướng qua các reference được quản lý:

- **serviceId, ownerTeamId, lifecycle, criticality**.
- **environments** đang tồn tại và tài nguyên tương ứng.
- **goldenPathId/version, workload type, runtime mode**.
- **deployment/artifact ID, source commit, thời điểm thay đổi**.
- **declared dependencies:** database, queue, cache, service gọi tới.
- **log/metric/trace links**, hệ dữ liệu quan sát và telemetry contract.
- **runbook, on-call/escalation, support boundary**.
- **data classification, retention class, security tags**.
- **lastVerifiedAt/resource revision** để nhận biết metadata stale.

Tuy nhiên, catalog entry không thể thay thế **authorization ở truy vấn và tại nơi thực thi diagnostic**. Một người thấy service trong catalog không mặc định được đọc nội dung logs của service đó.

### 2.2. Chọn đúng target phải có xác minh

~~~mermaid
flowchart TD
    Developer["Developer chọn service/environment"] --> Portal["Service catalog / Portal"]
    Portal --> Resolve["Resolve service ID, runtime resource, dependency refs"]
    Resolve --> Authorize["Authorization: actor + action + target + dữ liệu"]
    Authorize --> Decide{"Đủ quyền và scope?"}
    Decide -- "Không" --> Deny["Deny + hướng xin quyền hợp lệ"]
    Decide -- "Có" --> Request["Typed log query hoặc diagnostic request"]
    Request --> Broker["Scoped query / diagnostic broker"]
    Broker --> Evidence["Bounded results + redaction + provenance"]
    Evidence --> Link["Trace, release, runbook và next action"]
~~~

**Resource resolver** nên đối chiếu từ service inventory, runtime adapter hoặc nguồn có thẩm quyền; một service đã di chuyển cluster không được phép khiến query vô tình đọc tenant khác chỉ vì tên namespace trùng nhau.

### 2.3. Chính sách truy cập cần đủ thuộc tính

Một phép kiểm tra quyền nên xét:

~~~text
allow = policy.evaluate(
  verified_actor_identity,
  verified_team_and_role,
  action_id,
  service_id,
  environment,
  resolved_resource_id,
  data_classification,
  requested_fields_and_time_range,
  incident_or_change_context,
  policy_version
)
~~~

Đây là **pseudocode minh họa**, không phải API chuẩn. RBAC có thể quản lý role; ABAC bổ sung team ownership, môi trường, phân loại dữ liệu, mục đích, trạng thái incident. Các quyền có thể khác nhau theo hành động:

| Hành động | Ví dụ phạm vi cho phép | Cần bảo vệ gì |
|---|---|---|
| Xem metric tổng hợp | Dashboard service của team | Quyền dashboard và giới hạn environment |
| Đọc application log đã lọc | Service/team/environment được phép | Redaction, sensitive fields, retention |
| Xem security/audit log | Vai trò được ủy quyền theo chính sách | Dữ liệu nhạy cảm, tính toàn vẹn audit |
| Tải/export log | Role và mục đích cụ thể nếu policy cho phép | Khả năng sao chép dữ liệu, TTL/link |
| Chạy DNS/TLS probe | Endpoint dependency đã đăng ký | Network scope, target allowlist, egress |
| Kiểm tra DB connection | Capability reference, principal test hợp lệ | Không tiết lộ credential hoặc chạy SQL tùy ý |
| Chạy diagnostic trên worker | Job/action được kiểm soát | CPU/network cost, data isolation, side effects |

Không nên gộp các quyền này thành một cờ **isDeveloper=true**. Nếu một action không thể bảo đảm scope hoặc redaction cần thiết, **không mở cho self-service production**.

### 2.4. Quyền truy cập theo thời gian và sự cố

Với production, có thể phân biệt:

- **Standing access** cho telemetry không nhạy cảm phục vụ công việc thường lệ.
- **Just-in-time access** theo service/môi trường, có thời hạn và lý do.
- **Incident-scoped access** cho người trực đang xử lý một incident cụ thể.
- **Break-glass** nếu chính sách tổ chức cho phép: xác thực mạnh, scope hẹp, TTL ngắn, audit/alert và hậu kiểm.

Break-glass không được coi là quyền bỏ mọi quy định dữ liệu hoặc chính sách bắt buộc; nó cần **hợp đồng và luồng phê duyệt riêng**. Những quyền có hiệu lực ngắn phải được thực thi tại data/query service và executor, không chỉ ẩn/hiện nút trên giao diện.

## 3. Thiết kế khả năng xem log theo nhu cầu

### 3.1. “Xem log” có nhiều nguồn khác nhau

| Loại log/event | Ví dụ | Thường dùng để |
|---|---|---|
| **Application logs** | Validation error, exception, business event đã làm sạch | Điều tra lỗi code và tình trạng request |
| **Runtime/container logs** | Crash loop, startup error, OOM/termination reason | Phân biệt lỗi runtime và lỗi ứng dụng |
| **Deployment/release events** | Rollout, readiness, artifact version, config change | Tương quan sự cố với lần thay đổi |
| **Platform API/provisioning events** | Operation accepted/rejected, policy/quota error | Điều tra self-service operation |
| **Gateway/ingress logs** | Request status, latency, routing | Nhận biết lỗi trước khi request vào app |
| **Security/audit logs** | Access denied, role change, token usage metadata | Phân tích quyền và sự kiện bảo mật |
| **Dependency events** | DB connection pool error, queue consumer rebalance | Khoanh vùng lỗi phụ thuộc |

Không nhất thiết đổ tất cả vào cùng một log index cho mọi người dùng. Chính sách retention, quyền và độ nhạy khác nhau, cần **federated links hoặc query broker** để điều hướng đúng loại dữ liệu.

### 3.2. Trường metadata giúp lọc và liên kết

Một log record nên có các trường **được kiểm soát**:

- Timestamp chuẩn UTC hoặc offset-aware, thời điểm ghi nhận/ingest nếu cần.
- Service ID/name; environment; deployment/version; runtime instance.
- Severity, event name/code, error class đã chuẩn hóa.
- Request ID/trace ID/span ID hoặc message/job ID khi có.
- Team/resource identity và tenant scope nếu chính sách cho phép.
- Component/dependency reference và operation ID liên quan.
- Message chi tiết **đã lọc dữ liệu nhạy cảm** theo chính sách.

Ví dụ JSON minh họa:

~~~json
{
  "timestamp": "2026-12-01T09:15:20Z",
  "level": "ERROR",
  "serviceId": "inventory-api",
  "environment": "staging",
  "deploymentId": "dep-502",
  "traceId": "test-trace-placeholder",
  "eventCode": "DEPENDENCY_UNAVAILABLE",
  "dependencyRef": "managed-db/inventory-staging",
  "message": "Database connection checkout exceeded configured timeout",
  "requestId": "req-1047"
}
~~~

**Không log plaintext password, access token, credential, private key, session cookie hoặc payload nhạy cảm để “debug tiện hơn”.** Trace ID trong ví dụ là placeholder; hệ thống thực phải kiểm tra format và quyền truy cập theo trace. Hạn chế high-cardinality labels ở metrics; log field và metric label không phải một cơ chế lưu trữ giống nhau.

### 3.3. Các thao tác tìm log cần có giới hạn

Trang xem log nên có:

1. Chọn service/environment/nguồn dữ liệu **từ catalog**, không nhập index tùy ý.
2. Time range hợp lý và giá trị mặc định gần thời điểm sự cố; giới hạn maximum theo vai trò.
3. Filter theo deployment ID, trace/request ID, severity, error code; hỗ trợ query expression được kiểm soát.
4. Phân trang/cursor và limit số record, size, scan cost; hỗ trợ hủy query.
5. Timezone hiển thị rõ, timestamp gốc đủ để tương quan.
6. Bảo vệ dữ liệu trên giao diện: redaction, escaping, không tự render HTML/scripts từ log.
7. Trạng thái **loading/no data/permission denied/source unavailable/retention exceeded** phân biệt.
8. Link sang trace, dashboard, event và runbook liên quan.
9. Export nếu được phép, có audit, phạm vi và thời hạn truy cập rõ.
10. Cho thấy kết quả có bị **truncated, sampled hoặc incomplete** hay không.

Một query được chấp thuận không có nghĩa nó phải được chạy không giới hạn. Hệ log có thể đặt quota đọc theo team và concurrency để bảo vệ nhiều tenant.

### 3.4. Vì sao “không có log” chưa phải “không có lỗi”?

Một khoảng trống trong kết quả có thể do:

- Time range sai, lệch múi giờ hoặc clock skew.
- Service ID/resource labels không khớp do deployment đổi.
- Log agent/collector, network hoặc ingestion pipeline lỗi.
- Lỗi quyền, retention hoặc dữ liệu đã bị xóa hợp lệ.
- Sampling/filter, level logger không ghi event, buffer chưa flush.
- Query bị timeout, truncated hoặc index chưa đồng bộ.

UI phải thể hiện **mức đầy đủ của bằng chứng**. Nếu nguồn quan sát đang lỗi, nên ghi rõ **DATA_UNAVAILABLE/INCONCLUSIVE**, không trả “No errors found, service healthy”.

## 4. Bảo vệ dữ liệu trong log: phân quyền, redaction, retention và export

### 4.1. Thiết kế bảo vệ dữ liệu từ nguồn tới người xem

Cách an toàn hơn là ngăn dữ liệu nhạy cảm xuất hiện trong log ngay từ **application instrumentation**. Tuy nhiên, vẫn cần kiểm soát đa lớp:

1. **Ở ứng dụng:** chỉ ghi dữ liệu cần thiết; không ghi secret/payload thô.
2. **Ở ingestion:** nhận diện và redaction/masking các pattern theo policy, kiểm soát lỗi parser.
3. **Ở storage:** phân vùng hoặc phân quyền index, retention, encryption và audit.
4. **Ở query broker:** lọc scope theo service/environment/actor trước khi truy vấn, không tin filter client.
5. **Ở response/UI:** áp field-level redaction nếu cần, escape text và giới hạn export.
6. **Ở vận hành:** kiểm thử rò rỉ, rotation/containment nếu phát hiện secret trong log.

**Regex redaction không bảo đảm phát hiện mọi loại bí mật.** Đội phát triển cần chuẩn hóa logging convention, data classification và hạn chế log dữ liệu gốc. Một dữ liệu đã bị thu thập và sao lưu ở nhiều nơi có thể cần quy trình xử lý sự cố dữ liệu, không chỉ che nó trên portal.

### 4.2. Phân quyền theo mức độ nhạy cảm

Ví dụ chính sách giả định:

| Phân loại | Người dùng có thể xem | Quy tắc bổ sung |
|---|---|---|
| **Operational metadata** | Team owner, on-call theo scope | Không lộ nội dung khách hàng |
| **Application diagnostic logs** | Role được cấp cho service/environment | Mask/tokenize các field nhạy cảm, retention |
| **Customer-sensitive payload diagnostics** | Theo cơ chế quyền chuyên biệt khi thật sự cần | Mục đích, phê duyệt, redaction và truy vết nghiêm |
| **Security/audit logs** | Security/authorized responders | Không trộn quyền log app và quyền audit |
| **Secret/raw credentials** | Không hiển thị | Phải chặn ghi vào log và xử lý sự cố nếu lộ |

Không có quy tắc chung rằng **developer luôn được đọc toàn bộ log của service mình**. Với các log chứa dữ liệu được quy định, quyền có thể phụ thuộc nhóm dữ liệu và mục đích xử lý.

### 4.3. Export/download là quyền riêng

Tải một tập log về máy cá nhân hoặc tạo share link làm dữ liệu thoát khỏi hệ kiểm soát truy vấn. Nếu tính năng export được hỗ trợ, cần:

- Giới hạn service, environment, time range, số lượng và data fields.
- Kiểm tra quyền **export** độc lập với **view**.
- Chặn xuất dữ liệu bị hạn chế hoặc yêu cầu duyệt theo chính sách.
- File/URL có TTL và access scope, mã hóa khi cần.
- Audit người yêu cầu, mục đích, phạm vi, thời điểm và việc tải.
- Khả năng thu hồi link và xử lý retention/xóa theo quy định.
- Cảnh báo dữ liệu nhạy cảm và quy tắc chia sẻ đúng kênh nội bộ.

Không gửi log vào email/chat tự động nếu chưa kiểm tra chính sách kênh nhận và phạm vi dữ liệu.

### 4.4. Bảo vệ giao diện trước log injection

Log do ứng dụng hoặc người dùng bên ngoài tạo có thể chứa HTML/ANSI escape/control characters hoặc chuỗi được giả dạng thông báo hệ thống. Cần:

- Render nội dung log **như văn bản không đáng tin**, escape HTML và kiểm soát ANSI.
- Không thực thi code hoặc liên kết tự tạo dưới quyền người dùng.
- Phân biệt metadata do hệ thống cấp với text message do app ghi.
- Cân nhắc giới hạn kích thước record, multiline parser và tải UI.
- Không để log text điều khiển bước chẩn đoán tự động như instruction.

**Log là dữ liệu, không phải chỉ thị đáng tin** cho executor hoặc trợ lý triage. Tính năng “AI tóm tắt log” nếu có phải bảo toàn ranh giới này, dùng quyền dữ liệu đúng scope và không tự thực thi hành động nhạy cảm.

## 5. Danh mục những phép chẩn đoán được hỗ trợ

### 5.1. Diagnostic action là hợp đồng có kiểu, không phải lệnh shell

Một diagnostic action cần **mục đích, target, quyền, test semantics, giới hạn tài nguyên và output schema**. Không nên cho người dùng nhập một chuỗi lệnh rồi chuyển nguyên xuống container hoặc network agent.

| Diagnostic | Câu hỏi trả lời | Đầu vào hợp lệ | Kết quả và giới hạn |
|---|---|---|---|
| **deployment-health** | Runtime có ready, có crash/restart không? | Service/env/deployment ID | Status, thời gian, nguồn; không kết luận nghiệp vụ đúng |
| **dns-resolution** | Tên dependency đã đăng ký resolve được từ điểm kiểm tra? | Dependency reference | DNS status; chưa chứng minh app kết nối |
| **tls-handshake** | TLS tới endpoint đúng policy? | Registered dependency, probe profile | TLS/hostname/certificate metadata, không lộ key |
| **tcp-connectivity** | Kết nối TCP tới registered endpoint mở được? | Dependency reference | Reachability; không chứng minh auth/query |
| **http-dependency-health** | Health endpoint đã duyệt đáp ứng? | Registered health contract | HTTP status/latency, response schema được giới hạn |
| **db-connection-check** | Workload identity có thể mở kết nối và read-only probe? | Managed DB capability reference | DNS/TLS/auth/probe result; không arbitrary SQL |
| **queue-consumer-health** | Broker và consumer có đang hoạt động? | Queue capability reference | Lag, retry/DLQ, không purge/replay |
| **config-diff** | Desired/effective config có drift không? | Service/env/config revision | Diff ẩn secret; không tự sửa |
| **artifact-provenance** | Bản đang chạy được build từ nguồn nào? | Deployment/artifact reference | Digest/commit/policy evidence, không thay image |
| **telemetry-pipeline-check** | Log/metric/trace có được ingest? | Service/environment | Collector status/freshness, không chứng minh app khỏe |

Các phép kiểm tra cần thay đổi theo workload. Batch job có job completion và output validation; queue worker có ack/retry/DLQ; stream processor có checkpoint/lag. **Nhiều diagnostic cùng dùng IDP không có nghĩa mọi ứng dụng phải dùng một kiến trúc.**

### 5.2. Bản khai báo action minh họa

~~~yaml
# Hợp đồng ví dụ của IDP, không phải schema vendor.
apiVersion: platform.example/v1
kind: DiagnosticDefinition
metadata:
  id: dependency.http-health
  version: "1.0"
spec:
  description: "Check a registered HTTP dependency using a bounded probe"
  targetKinds: ["http-service", "queue-worker"]
  environments: ["dev", "staging", "production"]
  inputSchema:
    dependencyRef:
      type: registered-reference
    probeProfile:
      enum: ["tls-only", "health-readonly"]
  authorization:
    action: diagnostics.run
    requireServiceOwnershipOrExplicitGrant: true
  execution:
    location: approved-internal-probe
    timeoutSeconds: 5
    maxAttempts: 2
    maxResponseBytes: 2048
    allowRedirects: false
    readOnly: true
  safety:
    requireRegisteredDependency: true
    enforceDestinationPolicy: true
    doNotIncludeCredentialsInOutput: true
    auditRequired: true
  output:
    fields: [state, dnsStatus, tlsStatus, httpStatus, latencyMs,
             checkedAt, evidenceRef, limitations]
~~~

Các giá trị chỉ là **ví dụ**. Tính chất read-only phải được **bảo đảm bằng identity, endpoint và cách thử thực tế**, không đơn thuần bởi cờ boolean. HTTP GET cũng có thể gây side effect nếu endpoint thiết kế sai; chỉ gọi health endpoint được khai báo và chứng nhận theo contract.

### 5.3. Quyền của service owner không đồng nghĩa quyền của dependency owner

Một service có thể dùng database chung với nhiều ứng dụng. Team inventory có thể được phép:

- Xem trạng thái kết nối **từ inventory-api tới dependency**.
- Xem capability metadata/health được công bố cho consumers.
- Chạy phép kiểm tra kết nối read-only với identity được quản lý và phạm vi đã duyệt.
- Xem lỗi connection pool của service mình.

Nhưng không tự động được phép:

- Chạy SQL tùy ý trên database production.
- Đọc log của mọi consumer khác trên database.
- Xem cấu hình bí mật, credential hoặc network rule toàn hệ thống.
- Đổi tham số database, chạy backup/restore hoặc restart.
- Quét cổng host nằm ngoài dependency map.

**Quyền kiểm tra một dependency không đồng nghĩa quyền quản trị dependency**. Quyền đọc trạng thái, chạy probe và thay đổi tài nguyên cần tách biệt.

## 6. Executor chẩn đoán an toàn: từ API đến nơi chạy

### 6.1. Kiến trúc logic

~~~mermaid
flowchart TD
    U["Portal / CLI / API"] --> R["Resolve service và dependency refs"]
    R --> A["Authn/Authz + tenant scope + data policy"]
    A --> V["Typed schema, target allowlist, budgets"]
    V --> O["Operation record + rate limit + audit"]
    O --> E["Diagnostic broker / bounded executor"]
    E --> P["Constrained probe adapter / approved agent"]
    P --> D["Registered dependency / runtime status"]
    P --> X["Structured result + source + timestamp"]
    X --> S["Sanitize, redact, annotate limitations"]
    S --> H["History, correlation, service timeline"]
    H --> U
~~~

Tổ chức có thể triển khai bằng một service hoặc nhiều module. Điểm bắt buộc là **không biến backend có quyền cao thành proxy thực thi lệnh tùy ý từ caller**.

### 6.2. Vì sao không mở một endpoint “run shell”?

Một API nhận arbitrary command chạy trong pod hoặc hệ thống quản trị tạo nhiều nguy cơ:

- **Command injection** khi ghép input vào shell string.
- Đọc filesystem hoặc secret; truy cập metadata endpoint; network lateral movement.
- Tiêu tốn CPU/memory hoặc thay đổi state của workload.
- Chạy nhầm namespace/container/environment.
- Bỏ qua các đường audit, policy và approval chính thức.
- Trả stdout/stderr chứa dữ liệu cần che mà broker không biết ngữ nghĩa.
- Tạo một thói quen sửa thủ công ngoài GitOps hoặc versioned config.

Nếu tổ chức cần debug console trong trường hợp đặc biệt, đó phải là **năng lực có giới hạn, phê duyệt, cách ly, TTL, session audit và trách nhiệm riêng**. Không dùng nó làm implementation của các diagnostic self-service phổ thông.

### 6.3. Thực thi qua adapter có kiểu và nguồn đích đáng tin

Ví dụ request:

~~~json
{
  "serviceId": "inventory-api",
  "environment": "staging",
  "diagnosticId": "dependency.dns-resolution",
  "diagnosticVersion": "1.0",
  "parameters": {
    "dependencyRef": "managed-db/inventory-staging"
  },
  "reason": "Investigate HTTP 503 after deployment"
}
~~~

Adapter lấy hostname/port/protocol từ **registered dependency**, không nhận host tùy ý từ input. Nó kiểm tra quyền, chọn nguồn probe đúng vùng/mạng và giới hạn loại truy vấn. Nếu reference không hợp lệ, trả **TARGET_NOT_REGISTERED**, không đoán host theo chuỗi người dùng gửi.

### 6.4. Execution budgets, timeout và output limits

Một diagnostic bị lặp quá nhiều có thể gây tải cho dependency hoặc hệ logging. Cần:

1. **Execution budget:** timeout, số lần retry, backoff và thời gian tổng.
2. **Request budget:** concurrency/rate limit theo actor, team, service và target.
3. **Target budget:** tránh hàng trăm probe đồng thời tới database đang yếu.
4. **Output budget:** giới hạn bytes/records, có trạng thái truncated.
5. **Isolation:** quyền tối thiểu, network egress, filesystem và runtime sandbox phù hợp.
6. **Cancellation:** chỉ dừng ở nơi an toàn và ghi trạng thái đúng.
7. **Audit:** identity, reason, scope, action version, outcome; không ghi credentials.
8. **Fallback:** nếu executor không hoạt động, báo **EXECUTOR_UNAVAILABLE** và chỉ đường hỗ trợ, không tự mở một đường chạy lệnh kém an toàn.

Một timeout không tự chứng minh dependency down: có thể probe agent hoặc tuyến mạng đến agent đang lỗi. Kết quả phải nêu rõ **vị trí của phép kiểm tra**.

### 6.5. Chống SSRF và network scanning

Cho nhập URL rồi để server fetch có thể bị khai thác để truy cập loopback, link-local, metadata endpoints hoặc những mạng nội bộ khác. Một mô hình an toàn:

- Chỉ cho phép **dependency đã được đăng ký và được cấp quyền**.
- Resolve endpoint qua nguồn có thẩm quyền; kiểm tra scheme/host/port/destination policy.
- Hạn chế redirects (thường tắt mặc định), proxy behavior và arbitrary headers.
- Ràng buộc destination thực khi DNS thay đổi; phòng **DNS rebinding** và địa chỉ ngoài allowlist.
- Dùng network egress và identity riêng của diagnostic executor, không dùng tài khoản admin toàn mạng.
- Chặn control plane, metadata và địa chỉ cấm theo chính sách.
- Giới hạn response body, timeout, frequency và concurrency.
- Không trả nội dung response thô nhạy cảm; trả status, timing và các trường đã xác định.

Nếu cần kiểm tra endpoint đối tác ngoài hệ thống, owner nên đăng ký nó thành **dependency được review**, với tên miền/port/path được cho phép và lý do nghiệp vụ. Không biến diagnostic API thành HTTP proxy tổng quát.

### 6.6. Kết quả phải trung thực về phạm vi

| State | Ý nghĩa | Không được suy diễn |
|---|---|---|
| **PASS** | Phép kiểm tra cụ thể đạt trên nguồn/target/thời điểm đã nêu | Toàn bộ nghiệp vụ khỏe |
| **FAIL** | Có bằng chứng thất bại ở tầng đã kiểm tra | Chắc chắn đây là nguyên nhân duy nhất |
| **INCONCLUSIVE** | Thiếu dữ liệu hoặc kết quả mâu thuẫn | Hệ thống an toàn và không có vấn đề |
| **DENIED** | Quyền/policy từ chối | Dependency bị lỗi |
| **UNSUPPORTED** | Chưa có action/adapter trong support matrix | Workload không chạy |
| **TIMEOUT** | Không có kết quả trong ngân sách thời gian | Endpoint luôn unreachable |
| **EXECUTOR_UNAVAILABLE** | Hệ chẩn đoán không chạy được | Dependency down |
| **PARTIAL** | Một phần check pass, phần khác fail/unknown | Có thể gộp thành PASS tổng |

Result schema nên chứa **checkedAt, vantagePoint, kiểm tra từng lớp, evidenceRef, limitations và suggestedNextSteps**.

## 7. Kiểm tra phụ thuộc theo tầng: DNS, đường mạng, TLS, auth và ứng dụng

### 7.1. “Dependency healthy” không phải một bit duy nhất

Giả sử inventory-api không kết nối được database:

~~~mermaid
flowchart TD
    S["Chọn managed-db dependency từ catalog"] --> Z["Kiểm tra policy và vantage point"]
    Z --> DNS{"DNS resolve?"}
    DNS -- "Không" --> D["DNS/config issue; evidence và owner"]
    DNS -- "Có" --> TCP{"Kết nối mạng tới port được duyệt?"}
    TCP -- "Không" --> N["Network/egress/firewall/capacity issue"]
    TCP -- "Có" --> TLS{"TLS và identity của endpoint hợp lệ?"}
    TLS -- "Không" --> T["Certificate/TLS mismatch; không bỏ verify"]
    TLS -- "Có" --> Auth{"Workload identity/auth probe hợp lệ?"}
    Auth -- "Không" --> I["IAM/credential/permission issue"]
    Auth -- "Có" --> APP{"Read-only health probe có phản hồi?"}
    APP -- "Không" --> A["DB saturation/timeout/read-only health fail"]
    APP -- "Có" --> P["Probe PASS; ứng dụng vẫn cần tự kiểm chứng"]
~~~

Lưu ý: Có thể một dependency sử dụng giao thức khác, không cần TLS theo cách trên hoặc không hỗ trợ read-only probe. Cây quyết định là **định hướng theo hợp đồng**; những tầng không phù hợp phải được đánh dấu NOT_APPLICABLE, không giả vờ đã PASS.

### 7.2. Network reachability khác authentication

Một TCP connect pass cho thấy có thể thiết lập kết nối ở tầng đó, nhưng chưa chứng minh:

- Server thật là endpoint cần tin cậy.
- TLS certificate hợp lệ cho hostname.
- Principal có quyền truy cập database/queue.
- Query nghiệp vụ hoặc transaction thành công.
- Connection pool/throughput đủ cho tải thực.
- Thời điểm khác hoặc instance khác vẫn kết nối được.

Tương tự, DNS resolve pass chưa chứng minh cổng reachable. Kết quả nên tách **DNS/TCP/TLS/AUTH/APPLICATION** và thể hiện **SKIPPED/NOT_TESTED** khi bước không được thực hiện.

### 7.3. Chọn vantage point có ý nghĩa

Một phép thử từ máy của developer không chắc phản ánh network policy của ứng dụng. Một probe từ control plane có thể đi được đường mà pod ứng dụng bị chặn, hoặc ngược lại.

Các lựa chọn vantage point:

| Nguồn probe | Có thể chứng minh | Giới hạn |
|---|---|---|
| **Client của developer** | Máy local tới endpoint được phép | Không đại diện network của workload |
| **Platform control plane** | API/capability từ mạng quản trị | Có thể có quyền và tuyến khác |
| **Bounded agent trong application network** | Đường đi từ zone/namespace tương ứng | Phải bảo vệ agent, identity và egress |
| **In-process health telemetry** | Ứng dụng thật đang thấy dependency thế nào | Cần instrumentation và lọc secret |
| **Capability-specific managed checker** | Provider health và quyền theo contract | Không phản ánh mọi client/application |

Result phải nêu **nguồn thực thi, zone/scope và thời điểm**. Không nên dùng probe agent toàn quyền chạy trong pod production khi một managed checker đủ đáp ứng mục tiêu.

### 7.4. Database connection check an toàn

Một DB diagnostic tự phục vụ có thể cung cấp:

- **Capability reachability:** endpoint và DNS/TLS đúng.
- **Managed identity validity:** có thể xác thực bằng cơ chế được cấp cho kiểm tra.
- **Read-only minimal probe:** ví dụ một thao tác đặc biệt do adapter định nghĩa, không nhận SQL tùy ý.
- **Pool/connection health metrics:** nếu có quyền và exporter.
- **Storage/backup status:** metadata được công bố cho consumers, không phải dữ liệu riêng.

Nếu đọc metadata nội bộ cũng có thể tiết lộ tên bảng/customer, phải lọc phù hợp. Không cho test chẩn đoán tự tạo/sửa/xóa dữ liệu, không dùng production credentials để chạy query do người dùng nhập.

### 7.5. Queue và event dependencies

Một queue consumer cần biết:

- Broker/queue có reachable và authentication/authorization hợp lệ không?
- Consumer group có active, lag và assignment thế nào?
- Retry/backoff và dead-letter có tăng không?
- Producer có phát message với schema phù hợp không?
- Có lỗi deserialize, poison message hoặc message processing timeout không?
- Một số message có bị duplicate hay out-of-order theo semantics của broker không?

Một phép check an toàn thường **đọc metadata và metrics**, không tự **purge queue, replay hàng loạt hoặc publish production message**. Nếu muốn gửi **synthetic canary event**, phải có sandbox/test topic hoặc contract bảo đảm không tác động nghiệp vụ; không tự inject dữ liệu giả vào luồng giao dịch thật.

### 7.6. HTTP/gRPC dependencies

Với HTTP hoặc gRPC downstream, health contract cần xét:

- Endpoint đã được đăng ký và vùng mạng được phê duyệt.
- DNS, TLS/mTLS, hostname/cert validation.
- Authentication qua identity được phép, không đưa token ra UI.
- Health route có được thiết kế không gây side effect và có rate limit không.
- Status/latency/timeout và giới hạn response body.
- Phân biệt **service healthy tổng thể** với **một capability cụ thể** đang lỗi.
- Redirect, proxy, service discovery và connection pooling theo policy.

Một HTTP 200 tại /health có thể chỉ là process sống; nếu yêu cầu là “inventory-api ghi đơn hàng được”, cần kiểm chứng nghiệp vụ riêng trong môi trường phù hợp. Không biến dependency probe thành bài kiểm tra chức năng có quyền ghi ngầm.

## 8. Thiết kế self-service API cho log query và diagnostic

### 8.1. Truy vấn logs với scope cố định

~~~http
POST /platform/v1/services/inventory-api/logs/query
Content-Type: application/json

{
  "environment": "staging",
  "timeRange": {
    "from": "2026-12-01T09:00:00Z",
    "to": "2026-12-01T09:30:00Z"
  },
  "filters": {
    "deploymentId": "dep-502",
    "severity": ["ERROR", "WARN"],
    "requestId": "req-1047"
  },
  "maxRecords": 200
}

HTTP/1.1 200 OK
Content-Type: application/json

{
  "queryId": "lq-771",
  "scope": {
    "serviceId": "inventory-api",
    "environment": "staging",
    "redactionPolicy": "operational-logs-v2"
  },
  "records": [
    {
      "timestamp": "2026-12-01T09:15:20Z",
      "eventCode": "DEPENDENCY_UNAVAILABLE",
      "message": "Database connection checkout timed out"
    }
  ],
  "pageCursor": null,
  "truncated": false,
  "sourceStatus": "AVAILABLE"
}
~~~

**API trên là mô hình minh họa, không phải endpoint có sẵn.** Service/environment phải được kiểm tra qua identity và resource resolver; query broker phải **tự áp scope** thay vì tin client. Một query thực tế có thể trả 202 và status URL khi chi phí cao, nhưng không nên để UI mất dấu query.

### 8.2. Chạy diagnostic bất đồng bộ

~~~http
POST /platform/v1/services/inventory-api/diagnostics
Idempotency-Key: inventory-staging-db-probe-441
Content-Type: application/json

{
  "environment": "staging",
  "diagnosticId": "dependency.db-connection-check",
  "diagnosticVersion": "1.0",
  "parameters": {
    "dependencyRef": "managed-db/inventory-staging",
    "probeProfile": "read-only-connectivity"
  },
  "reason": "Investigate elevated HTTP 503"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/diagnostics/diag-441
Content-Type: application/json

{
  "diagnosticRunId": "diag-441",
  "state": "QUEUED",
  "statusUrl": "/platform/v1/diagnostics/diag-441"
}
~~~

**202 Accepted nghĩa là hệ thống đã nhận yêu cầu**, không phải dependency khỏe. Nếu timeout phía client, gửi lại cùng idempotency key/payload hoặc truy vấn run ID, không phát nhiều probe không kiểm soát.

### 8.3. Response chi tiết, kèm mức chắc chắn

~~~json
{
  "diagnosticRunId": "diag-441",
  "state": "COMPLETED",
  "diagnosticId": "dependency.db-connection-check",
  "serviceId": "inventory-api",
  "environment": "staging",
  "dependencyRef": "managed-db/inventory-staging",
  "checkedAt": "2026-12-01T09:20:12Z",
  "vantagePoint": "approved-agent/inventory-staging-zone",
  "result": "PARTIAL",
  "checks": [
    {"name": "dns", "status": "PASS"},
    {"name": "tcp", "status": "PASS"},
    {"name": "tls", "status": "PASS"},
    {"name": "authentication", "status": "FAIL",
     "reasonCode": "WORKLOAD_IDENTITY_PERMISSION_DENIED"},
    {"name": "readOnlyProbe", "status": "NOT_TESTED"}
  ],
  "limitations": [
    "Application business behavior was not tested",
    "Result applies to the stated vantage point and time"
  ],
  "nextActions": [
    "Review workload identity grant via approved access workflow",
    "Compare recent policy/config changes for the service"
  ],
  "evidenceRef": "evidence/diag-441"
}
~~~

**COMPLETED của workflow** không đồng nghĩa **PASS của dependency**. Đây là một khác biệt rất quan trọng: request được thực thi và trả bằng chứng, nhưng một bước kiểm tra auth thất bại. UI nên hiển thị “Chẩn đoán hoàn tất — phát hiện lỗi quyền” thay vì chỉ huy hiệu xanh “Completed”.

### 8.4. Trạng thái operation

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> DENIED: Không đủ quyền / policy
    VALIDATING --> REJECTED: Sai target/schema/limit
    VALIDATING --> QUEUED: Được phép
    QUEUED --> RUNNING: Executor nhận lease
    RUNNING --> NORMALIZING: Probe trả kết quả
    RUNNING --> EXECUTION_FAILED: Agent/crash/timeout
    NORMALIZING --> COMPLETED: Structured result đã lọc
    NORMALIZING --> INCONCLUSIVE: Bằng chứng không đầy đủ
    QUEUED --> CANCELLED: Cancel an toàn
    DENIED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    COMPLETED --> [*]
    INCONCLUSIVE --> [*]
    EXECUTION_FAILED --> [*]
~~~

Operation state, diagnostic result và health state của ứng dụng nên là **ba khái niệm riêng**. Một run có thể COMPLETED với result FAIL; service vẫn có thể healthy ở mặt khác; một query log có thể thành công nhưng không chứa sự kiện đúng filter.

### 8.5. Idempotency, version và audit

Với diagnostic lặp, idempotency giúp tránh spam do timeout. Nên scope key theo actor/team, diagnostic ID/version, target và payload fingerprint; key giống nhau với payload khác phải bị từ chối. Không dùng key làm bằng chứng quyền.

History cần lưu:

- Actor/team đã xác minh, service/env/dependency đã resolve.
- Diagnostic ID/version, tham số đã che dữ liệu nhạy cảm.
- Lý do, thời gian, nguồn probe và policy evaluation.
- State transitions, kết quả từng check, error/timeout.
- Output redaction policy, truncated flags và evidence references.
- Correlation ID, incident hoặc release link khi có.

Không lưu raw authentication headers, credential, database content hoặc data payload trong diagnostic history.

## 9. Gắn log, trace, deployment và dependency thành một hành trình điều tra

### 9.1. Correlation keys cần thống nhất

| Thực thể | Khóa nên có | Vai trò điều tra |
|---|---|---|
| **Service** | serviceId, ownerTeamId | Xác định phạm vi và quyền |
| **Runtime instance** | resource ID/pod UID/task ID | Biết log đến từ instance nào |
| **Deployment** | deployment ID, artifact digest, commit | Liên kết lỗi với lần đổi version |
| **Request** | request/trace/span ID | Theo dõi đường gọi và lỗi liên quan |
| **Background job/message** | job ID/message correlation ID | Điều tra processing/retry/lag |
| **Dependency** | registered dependencyRef | Phân biệt owner và capability |
| **Diagnostic run** | diagnosticRunId + checkedAt | Truy lại test đã chạy và kết quả |
| **Platform operation** | operation ID, policy evaluation | Biết thay config/rollout/quyền nào xảy ra |
| **Incident** | incident ID và time window | Liên kết evidence/next steps |

Không nên dùng **tên pod hoặc hostname** làm identity duy nhất vì instance có thể bị recreate. Cũng không nên đưa request ID có chứa thông tin nhạy cảm vào URL chia sẻ công khai; link có thể chứa scope token hoặc phải xác thực lại khi mở.

### 9.2. Incident timeline có giá trị hơn log rời rạc

Ví dụ:

~~~text
Inventory API / staging — Investigation timeline

09:00  Deployment dep-502 started (artifact digest recorded)
09:04  Deployment health checks passed
09:11  HTTP 503 rate increased; alert fired
09:15  Logs show DEPENDENCY_UNAVAILABLE for managed-db ref
09:18  Diagnostic diag-440: DNS/TCP/TLS PASS; AUTH FAIL
09:19  Policy change on workload identity identified
09:22  Owner reviews identity grant via separate approved workflow
09:27  Connection health returns; error rate falls
09:35  Incident notes link evidence and corrective follow-up
~~~

Đây là tình huống **giả định**. Kết luận root cause cần bằng chứng thực, không tự suy “deploy gây lỗi” chỉ vì thời gian gần nhau. Timeline giúp người trực thấy thay đổi, tín hiệu và chẩn đoán trong một luồng, tránh phải mở nhiều hệ không có correlation.

### 9.3. Runbook và next action phải phù hợp kết quả

Một diagnostic PASS không nên khuyến nghị “restart toàn service”. Kết quả có thể hướng:

- **DNS FAIL:** kiểm tra service discovery/dependency configuration và owner network.
- **TCP FAIL:** xem network policy, firewall, endpoint, capacity và đường mạng.
- **TLS FAIL:** kiểm tra certificate, trust configuration, hostname; không đề nghị tắt TLS verify.
- **AUTH FAIL:** xem workload identity và grant theo quyền; không in credential hoặc đề nghị quyền admin.
- **READ-ONLY PROBE FAIL:** kiểm tra DB health, pool saturation, permission và trạng thái provider.
- **All checks PASS nhưng app lỗi:** điều tra application-level protocol, query, timeout, concurrency, code và dữ liệu; probe không thay application test.
- **INCONCLUSIVE:** kiểm tra nguồn telemetry, quyền hoặc executor; thu thêm evidence trước khi thay state.

**Đường phục hồi hoặc sửa quyền** là action riêng có guardrails. Diagnostic chỉ cung cấp chứng cứ và khuyến nghị, không tự ghi network policy hay cấp IAM grant dưới danh nghĩa “kiểm tra”.

## 10. Case study: inventory-api HTTP 503 sau deploy

### 10.1. Bối cảnh

Inventory-api được tạo bằng golden path HTTP API, dùng một managed relational database và gọi pricing-api qua API nội bộ. Sau deploy lên staging, một số request trả 503. Developer sở hữu service có quyền đọc application logs, xem metadata deployment và chạy registered dependency checks ở staging, nhưng không có quyền DB admin hoặc đọc logs của pricing-api nếu chưa được cấp riêng.

### 10.2. Bước 1 — Xem trạng thái và phạm vi ảnh hưởng

Tại catalog service:

1. Chọn chính xác **inventory-api/staging**.
2. Xem deployment ID, thời điểm rollout, các metrics error/latency/saturation.
3. Kiểm tra health của workload, số instance restart và alerts.
4. Xác minh service owner, support boundary, registered dependencies.
5. Chọn time range gần thời điểm 503 bắt đầu, không kéo toàn bộ log production.

Một log query hợp lệ chỉ lấy dữ liệu inventory-api/staging và những trường được policy cho phép, không truy vấn mọi namespace có tên tương tự.

### 10.3. Bước 2 — Liên kết log và trace

Giả sử một request trace cho biết:

~~~text
trace req-1047:
  gateway -> inventory-api                     503
  inventory-api -> inventory-db connection      failed
  inventory-api -> pricing-api                  not invoked

application log:
  eventCode=DEPENDENCY_UNAVAILABLE
  dependencyRef=managed-db/inventory-staging
  errorClass=connection-checkout-timeout
  deploymentId=dep-502
~~~

Không hiển thị SQL payload, customer identifier hoặc secret. Từ dấu hiệu này, đội ưu tiên kiểm tra database connection và workload identity; không vội yêu cầu mở log của mọi service downstream.

### 10.4. Bước 3 — Chạy dependency checks có giới hạn

Người dùng chọn dependency **managed-db/inventory-staging** từ danh sách. Hệ thống:

- Xác minh actor thuộc team được quyền kiểm tra dependency trong staging.
- Resolve endpoint/network zone đã đăng ký; không chấp nhận hostname tự nhập.
- Thực thi diagnostic với timeout, retries và egress limits.
- Trả status theo DNS/TCP/TLS/auth/read-only probe.
- Lưu diagnosticRunId và correlation tới deployment/logs.

Giả sử DNS, TCP và TLS PASS nhưng auth FAIL. Điều này thu hẹp điều tra tới danh tính/quyền, **không tự động chứng minh database hỏng**.

### 10.5. Bước 4 — Chẩn đoán đúng trách nhiệm

Nếu cùng thời điểm có thay đổi IAM policy, nhóm có thể liên hệ **workload identity owner/platform capability team** qua link runbook. Team inventory vẫn chịu trách nhiệm kết nối trong ứng dụng và config ref đúng. Việc cấp lại grant phải qua action/approval riêng theo chính sách, không thông qua diagnostic.

Sau sửa quyền, đội:

1. Chạy lại connection check với cùng loại probe, tạo run mới và không ghi credential.
2. Kiểm tra HTTP smoke/SLI của inventory-api đã hồi phục.
3. Ghi evidence/log/trace và sự thay đổi làm lỗi biến mất.
4. Cập nhật incident notes và đề xuất test phát hiện grant drift trước deploy.

### 10.6. Khi kết quả ngược lại

Nếu DNS/TCP/TLS/AUTH đều PASS nhưng inventory-api vẫn 503, cần chuyển hướng tới:

- Connection pool saturation dưới tải cao.
- Query/transaction bị khóa hoặc timeout.
- Code phiên bản mới sử dụng API/driver sai.
- Resource limit, thread pool hoặc retry logic của ứng dụng.
- Dependency health khác không được probe.

Một diagnostic PASS chỉ nói phép thử cụ thể đạt tại thời điểm cụ thể. **Không dừng điều tra chỉ vì màn hình hiện PASS**.

### 10.7. Ví dụ khác: notification-worker bị queue lag

Với notification-worker, symptom không phải HTTP 503 mà là message processing lag tăng. Portal nên cho:

- Logs theo consumer group, event code, message correlation ID đã an toàn.
- Metrics về lag, processing duration, retry, DLQ.
- Consumer status, partition assignment, broker connection và permission check.
- Read-only schema compatibility/metadata theo hợp đồng nếu có.
- Runbook phân biệt poison message, downstream timeout, rebalance và quota.

Không cho người dùng chạy **purge/replay queue** qua phép chẩn đoán chỉ đọc. Nếu cần xử lý DLQ, đó là một action khác với quyền, preview, idempotency, dữ liệu và recovery riêng.

## 11. Trải nghiệm người dùng: từ dữ liệu thô tới hướng xử lý có trách nhiệm

### 11.1. Trang chẩn đoán cần trả lời bốn câu hỏi

Một trang self-service diagnostics tốt phải giúp developer trả lời:

1. **Điều gì đang xảy ra?** Tình trạng service, alerts, logs và thay đổi gần nhất.
2. **Tôi đang xem đúng phạm vi chưa?** Service, environment, time range, runtime/deployment, data scope.
3. **Bằng chứng nói được điều gì và chưa nói được điều gì?** PASS/FAIL/INCONCLUSIVE, nguồn, thời điểm và giới hạn.
4. **Bước tiếp theo an toàn là gì?** Runbook, owner của dependency, request thêm quyền nếu cần hoặc recovery action có hợp đồng riêng.

Không cần bày toàn bộ công cụ quan sát vào cùng một màn hình. Có thể dùng **progressive disclosure**: xem tổng quan trước, mở logs/traces theo correlation rồi chạy diagnostic có scope. Developer có kinh nghiệm vẫn cần deep link tới hệ log gốc trong quyền cho phép.

### 11.2. Mẫu giao diện nội dung

~~~text
Service: inventory-api                   Environment: staging
Owner: team-inventory                     Path: HTTP API
Current release: dep-502                  Incident: none
Data scope: Operational logs (redacted)

Recent symptom
  HTTP 503 rate increased after 09:11 UTC
  Error code: DEPENDENCY_UNAVAILABLE
  Related dependency: managed-db/inventory-staging

Available actions
  [View filtered logs]    [Open trace]    [Check DB connectivity]

Last diagnostic
  diag-441 | COMPLETED | Result: PARTIAL
  DNS: PASS | TCP: PASS | TLS: PASS | AUTH: FAIL
  Vantage: approved-agent/inventory-staging-zone
  Checked: 09:20:12 UTC
  Limitation: No business query was executed

Next steps
  Review workload identity grant via approved workflow
  Contact capability owner if permission remains denied
  Open linked runbook or attach evidence to incident
~~~

Các nút trên chỉ là **minh họa trải nghiệm**. Khi caller không có quyền chạy DB check, UI phải nói rõ “không có quyền trên dependency này” và dẫn tới quy trình phù hợp; backend vẫn tự kiểm tra quyền nếu API được gọi trực tiếp.

### 11.3. Phân biệt rõ các trạng thái không thành công

Không nên dùng một thông báo “No data” cho mọi trường hợp:

| UI state | Diễn giải | Hướng hành động |
|---|---|---|
| **No matching events** | Query hợp lệ nhưng không tìm thấy record trong phạm vi | Mở rộng time range hợp lệ, đổi filter |
| **Log source unavailable** | Hệ collector/index không trả lời | Kiểm tra ingestion status và liên hệ platform |
| **Permission denied** | Caller không có quyền đọc scope hoặc field | Xin quyền qua workflow hợp lệ |
| **Retention expired** | Dữ liệu đã qua thời hạn lưu | Dùng nguồn bằng chứng khác, không giả lập dữ liệu |
| **Query truncated** | Kết quả cắt theo giới hạn | Thu hẹp filter, phân trang hoặc yêu cầu export hợp lệ |
| **Diagnostic unsupported** | Runtime/dependency không có action hỗ trợ | Dùng runbook hoặc request capability mới |
| **Diagnostic inconclusive** | Test không đủ tín hiệu | Thu thêm evidence, xác minh vantage/agent |

Tránh đưa những lỗi do hệ chẩn đoán gây ra thành lời kết luận “ứng dụng lỗi”. Đó là hai **failure domains** riêng, cần hiển thị và theo dõi riêng.

### 11.4. Hỗ trợ mà không phải cấp quyền admin

Khi người dùng không giải quyết được, thao tác “Request help” nên đính kèm **metadata an toàn**:

- Service/environment, owner, incident link.
- Diagnostic IDs, trạng thái, error codes và checkedAt.
- Deployment/correlation IDs.
- Link logs đã có phân quyền; **không sao chép raw logs nhạy cảm** vào ticket chung.
- Những bước đã thử và điều chưa được xác minh.

Như vậy support engineer tiếp nhận tình huống mà không buộc developer gửi hàng trăm dòng log trong chat hoặc lấy screenshot chứa dữ liệu nhạy cảm.

## 12. Kiểm thử bảo mật và độ đúng của đường xem log/chẩn đoán

Những action chỉ đọc có thể gây thiệt hại nếu rò dữ liệu hoặc bị dùng làm kênh truy cập hạ tầng. Cần kiểm thử **quyền, cô lập tenant, target validation, output sanitation, giới hạn truy vấn, vận hành và kết quả**.

### 12.1. Ma trận kiểm thử

| Lớp | Đường đúng | Negative/failure test | Bằng chứng mong đợi |
|---|---|---|---|
| **Authentication** | Actor đã xác minh gọi API | Missing/expired token, token khác user | 401 hoặc response tương ứng, không query nguồn |
| **Authorization** | Team owner đọc đúng service/env | Team khác truy vấn logs production | Deny ở broker, không có record rò rỉ |
| **Tenant isolation** | Service ID map đúng index/resource | Đổi serviceId/filter/namespace để vượt scope | Server áp scope từ resource resolver |
| **Data classification** | Redacted logs hiển thị đúng | Sensitive field/secret thử nghiệm | Không xuất raw value trong UI/API/export |
| **Time/query limits** | Query ngắn có kết quả | Wildcard lớn, time range vượt policy | Limit/reject có error code rõ |
| **Pagination** | Cursor trả đúng scope | Dùng cursor của actor khác | Reject; không lẫn records |
| **Injection resistance** | Structured query được parse | Query expression độc hại, HTML/ANSI log content | Escape, không thực thi, không bypass |
| **Registered target** | Probe dependency đã đăng ký | Host/URL/port không có trong catalog | Reject trước network execution |
| **Network isolation** | Probe chỉ gọi approved destination | Loopback, metadata endpoint, DNS rebinding/redirect | Egress/target policy chặn |
| **Command handling** | Typed diagnostic adapter | Input có shell metacharacters | Không tạo shell execution; validation fail |
| **Read-only semantics** | Health check không gây thay đổi | Endpoint có side effect hoặc cần quyền ghi | Không công bố/không cho chạy trong path |
| **Resource budget** | Probe trong timeout và concurrency | Nhiều concurrent calls, output lớn | Rate-limit/truncate/cancel, không làm nghẽn |
| **Audit** | Query/probe có actor/scope/time | Result chứa secret hoặc thiếu audit | Không mở action trước khi hoàn thiện |
| **Source availability** | Collector/probe agent hoạt động | Agent timeout, ingestion gián đoạn | INCONCLUSIVE/EXECUTOR_UNAVAILABLE |
| **Correlation** | Result gắn đúng deployment/time | Deployment đổi trong lúc probe | Ghi revision/vantage để tránh suy sai |

### 12.2. Những negative tests nên ưu tiên

1. Developer thuộc **team-orders** mở log inventory-api/staging mà không có grant → hệ trả **DENIED**, không lấy records rồi mới ẩn trên UI.
2. Team inventory có quyền logs staging nhưng dùng query đổi environment thành production → backend bác, dù frontend đã khóa lựa chọn.
3. User được xem log nhưng không có quyền **export** → download endpoint bác ngay cả khi họ có query ID hợp lệ.
4. Log chứa chuỗi giống HTML/script hoặc prompt ra lệnh → UI chỉ render văn bản, không thực thi hoặc chuyển thành lệnh cho executor.
5. Một record chứa secret giả/test value → ingestion/query redaction và export không lộ giá trị; test phải bao gồm cả định dạng nhiều dòng/structured fields phù hợp.
6. Người dùng thêm wildcard/time range vượt budget → truy vấn bị giới hạn/reject, không làm nghẽn log backend.
7. User dùng cursor/query ID của một team khác → không nhận được trang tiếp theo.
8. Yêu cầu DNS probe với hostname tùy ý ngoài registered refs → **TARGET_NOT_REGISTERED**.
9. Dependency đã đăng ký nhưng resolved IP chuyển sang vùng cấm → executor không gửi request; ghi policy denial.
10. Endpoint HTTP trả redirect sang control-plane/metadata endpoint → không follow redirect ngoài contract.
11. Caller cố nhét shell fragments vào một trường input → không xuất hiện bất kỳ thao tác shell tùy ý nào.
12. Database check cố dùng SQL tùy ý hoặc quyền ghi → schema/adapter từ chối.
13. Dependency health endpoint mất phản hồi → TIMEOUT có source/vantage, không kết luận “DB definitely down”.
14. Probe agent không hoạt động nhưng app vẫn khỏe → **EXECUTOR_UNAVAILABLE**, không ghi FAIL cho dependency.
15. Một service bị đổi owner hoặc move resource khi request đang chờ → revalidate target và quyền trước execution.
16. Hai người spam cùng diagnostic bằng nhiều requests → rate limit/budget và dedup phù hợp.
17. Production log retention đã hết → báo hết hạn, không truy vấn backup hoặc nguồn khác ngoài quyền.
18. Diagnostic output một phần thất bại → trạng thái PARTIAL/INCONCLUSIVE, không chỉ nhìn bước PASS đầu.

Các phép test tấn công hoặc sinh dữ liệu lỗi phải chạy trong **môi trường được phép và cô lập**, không quét mạng thật hay gửi probe tới hạ tầng không có quyền.

### 12.3. Test kế thừa quyền khi đổi ownership và environment

Quyền thay đổi theo thời gian. Một action có thể được phê duyệt trước khi service chuyển team hoặc trước khi quyền của actor bị thu hồi. Cần kiểm tra:

- Quyền trên **target tại lúc submit**, và revalidation ở thời điểm executor chuẩn bị thực thi khi thích hợp.
- Token/session không tiếp tục cấp quyền sau khi hết hạn hoặc bị thu hồi theo policy.
- Query cursor/export link bị ràng buộc scope, user và thời hạn; không tạo quyền rộng hơn.
- Shared dependency có thể có owner riêng; quyền service owner không tự suy thành DB owner.
- Environment label không đủ, phải resolve đúng resource identity thực.

### 12.4. Kiểm thử “không phá workload”

Một diagnostic không được làm hỏng hệ thống đang điều tra. Cần test:

- Probe tạo bao nhiêu connection và request? Có pool/rate limit?
- Có tạo log/metric noise hoặc alert giả không?
- Khi dependency bão hòa, diagnostic có tăng áp lực quá mức không?
- Read-only endpoint có thật sự không đổi state?
- Source probe có tài nguyên riêng, cách ly ảnh hưởng tới ứng dụng?
- Timeout/retry có gây amplification hoặc retry storm không?

**Đôi khi lựa chọn an toàn nhất là không chạy probe** khi dependency đang trong incident nghiêm trọng; thay bằng đọc telemetry đã có. Điều kiện này nên được mã hóa ở eligibility/policy và giải thích cho developer.

## 13. Vận hành và vòng đời của chính khả năng chẩn đoán

### 13.1. Diagnostic platform cũng là một dịch vụ cần được hỗ trợ

IDP cung cấp chẩn đoán cũng có thể lỗi. Cần biết **service owner của diagnostic broker**, on-call, SLO/SLI và quy trình ứng cứu:

- API availability và authorization correctness.
- Log query success/error/timeout theo backend.
- Probe scheduling/queue latency, executor capacity và cancellations.
- Redaction policy conformance và security incidents.
- Data ingestion freshness, data loss/truncation counters.
- Diagnostic version distribution và support window.
- Audit delivery/completeness.
- Support tickets liên quan lỗi platform diagnostic.

Một outage của log backend không nên bị hiểu nhầm là toàn bộ applications không có lỗi. Portal nên hiển thị thông báo ở cấp **observability subsystem** nếu có sự cố liên quan, và cung cấp đường support đã được phê duyệt.

### 13.2. Mỗi diagnostic có version và support contract

Một action diagnostic được công bố **Supported** cần:

1. Mô tả rõ job, input/output schema, target kinds, environment.
2. Có adapter đã kiểm thử trên những runtime/version trong support matrix.
3. Có quyền, destination policy và redaction phù hợp.
4. Có timeout, retry, rate limit, bounded output và recovery.
5. Có positive/negative tests, audit và cách xác minh evidence.
6. Có tài liệu quickstart, runbook, lỗi thường gặp và support owner.
7. Có version, changelog, deprecation, migration của client khi đổi contract.

Ví dụ đổi một phép kiểm tra DB từ “TCP connect” sang “TLS+auth” là thay đổi ý nghĩa **PASS**. Nếu vẫn dùng cùng tên/không công bố khác biệt, người dùng có thể so sai số liệu trước/sau. Cần version hóa semantics và báo thay đổi ở UI/API.

### 13.3. Incident mode và quy trình ngoại lệ

Trong incident, developer/on-call cần triage nhanh nhưng không vì thế được đọc mọi customer log hoặc chạy network scan. Có thể cho:

- Deep link từ alert tới service logs/traces trong scope đã xác minh.
- Preset time range và filter theo deployment/request IDs.
- Diagnostic đã được pre-approved có risk thấp, timeout ngắn.
- JIT/incident-scoped access có audit nếu chính sách cho phép.
- Escalation đúng platform/data/security owner khi cần dữ liệu nhạy cảm.
- Ghi evidence an toàn vào incident record, không copy credentials.

**Break-glass** nếu tồn tại phải có TTL, scope, lý do, audit và hậu kiểm. Không dùng nó làm cách mặc định xử lý lỗi 503.

### 13.4. Chính sách retention và data residency

Log retention, vị trí lưu, khả năng export và quyền truy cập cần tuân thủ quy định dữ liệu của tổ chức và đối tượng dữ liệu. Không tự hứa giữ logs mãi mãi. Với môi trường/dev khác production, retention có thể khác và phải hiển thị cho developer nếu ảnh hưởng chẩn đoán.

Khi telemetry của một vùng dữ liệu không được phép xuất khỏi vùng đó, IDP có thể dùng **broker/probe theo vùng** và trả kết quả đã làm sạch, thay vì tập trung raw logs bất chấp policy. Cách triển khai cụ thể cần được chủ sở hữu dữ liệu/pháp lý/bảo mật chấp thuận.

## 14. Đo trải nghiệm chẩn đoán bằng kết quả người dùng

### 14.1. Đừng nhầm lượt xem với khả năng giải quyết sự cố

Các con số “10.000 log queries”, “500 diagnostic runs”, “80% probes PASS” có thể chỉ là **activity/output**. Một người dùng phải chạy 20 phép thử vô ích để tìm nguyên nhân là trải nghiệm kém hơn người có một bằng chứng đúng và được dẫn tới bước tiếp theo.

Chọn outcome theo job:

| Chỉ số | Định nghĩa gợi ý | Chú ý |
|---|---|---|
| **Time to relevant evidence** | Từ khi user bắt đầu triage đến khi thấy log/trace/diagnostic hữu ích | Cần nghiên cứu task để xác nhận “hữu ích” |
| **Time to isolate failure domain** | Từ cảnh báo đến khi xác định được tầng/service/owner phù hợp | Không luôn đồng nghĩa tìm root cause cuối |
| **Self-service diagnostic completion** | Tỷ lệ job triage đạt DoD không cần platform operator lấy dữ liệu giúp | Phân theo loại sự cố và quyền |
| **Correct next-action rate** | User chọn đúng hướng xử lý theo tình huống được kiểm chứng | Có thể đo qua task study, không chỉ click |
| **Unauthorized requests blocked** | Lỗi quyền/policy bị chặn theo nguyên nhân | Đánh giá security và ma sát quyền |
| **Inconclusive rate** | Tỷ lệ probe thiếu dữ liệu/vantage hoặc không chứng minh được | Có thể chỉ ra thiếu telemetry/contract |
| **Log query quality** | Query latency, error, truncated, empty result, permission mismatch | Không đồng nghĩa task success |
| **Diagnostic executor reliability** | Queue wait, timeout, agent failures | Chất lượng của platform |
| **Sensitive data exposure** | Sự cố rò dữ liệu hoặc policy violations | Guardrail ưu tiên cao, không đánh đổi |
| **Support-assisted diagnosis** | Tỷ lệ job cần operator đọc logs hoặc chạy kiểm tra thay | Cải tiến self-service |
| **Developer confidence** | Người dùng hiểu kết quả, giới hạn và bước kế tiếp không? | Phỏng vấn/khảo sát theo task |

**Không đặt mục tiêu tối đa hóa tỷ lệ PASS** của diagnostic: trong hệ thống thật, một test FAIL có ích khi nó tìm đúng lỗi và dẫn đến recovery an toàn. Nên tối ưu khả năng **đưa ra kết luận đáng tin và có thể hành động**, không tối ưu “màn hình toàn màu xanh”.

### 14.2. Định nghĩa tử số và mẫu số

~~~text
self_service_diagnosis_rate =
  số triage jobs hợp lệ đạt outcome điều tra được xác minh
  mà không cần platform operator thao tác thay
  / số triage jobs hợp lệ đủ thời gian quan sát

time_to_relevant_evidence =
  thời điểm người dùng xác định được bằng chứng hữu ích
  - thời điểm bắt đầu triage job

inconclusive_diagnostic_rate =
  số diagnostic runs hoàn tất nhưng không có kết luận đủ tin cậy
  / số diagnostic runs hợp lệ đủ thời gian quan sát
~~~

Tùy loại sự cố, có thể không ghi tự động được thời điểm “bằng chứng hữu ích”. Nên sử dụng task study, incident review hoặc phản hồi được gắn với journey theo quyền, thay vì tự suy một lần mở log là hoàn tất. Nếu thiếu dữ liệu, công bố **UNKNOWN** hoặc giới hạn đo lường.

### 14.3. Ví dụ đánh giá giả định

Giả sử có 80 triage jobs hợp lệ trong một kỳ, đủ cửa sổ quan sát. Dữ liệu hoàn toàn **giả định**:

| Kết quả | Số job |
|---|---:|
| Tự tìm evidence và xác định đúng failure domain | 46 |
| Hoàn tất nhưng cần platform/SRE truy cập hộ | 18 |
| Chưa khoanh vùng được trong phạm vi quan sát | 16 |
| **Tổng** | **80** |

Tỷ lệ hoàn tất điều tra là (46 + 18) / 80 = **80%**. Tỷ lệ tự phục vụ là 46 / 80 = **57,5%**. Con số 80% không có nghĩa 80% incidents đã được sửa: bài đo chỉ là **khoanh vùng và có evidence**, không phải khôi phục toàn dịch vụ.

Một dashboard báo “96% diagnostic HTTP requests trả 2xx” không thể thay bảng outcome trên, vì 2xx có thể chỉ xác nhận request hợp lệ. Cần tách execution completion, probe PASS/FAIL và user diagnostic success.

### 14.4. Phản hồi định tính

Một số câu hỏi phỏng vấn/task study:

- Khi thấy alert, bạn có biết **chọn đúng service và environment** không?
- Log filter và timestamp giúp bạn tìm được sự kiện cần thiết chưa?
- Khi kết quả trống, bạn biết là **no events hay thiếu quyền/nguồn dữ liệu** không?
- Diagnostic result có nói rõ **PASS ở tầng nào và từ vị trí nào** không?
- Bạn có biết ai sở hữu dependency và cách xin quyền phù hợp?
- Có lúc nào bạn phải nhờ platform engineer lấy log hộ chỉ vì UI không hỗ trợ filter đúng?
- Bạn có thấy yên tâm rằng log bạn xem không lộ dữ liệu nhạy cảm ngoài phạm vi?

Phân tích ở cấp journey/cohort và tuân thủ quyền riêng tư. Không dùng số lần query thất bại của từng cá nhân để suy diễn năng lực của developer.

## 15. Lộ trình triển khai khả năng log/diagnostic tự phục vụ

### Giai đoạn 1 — Chọn job và định nghĩa phạm vi

1. Thu thập top triage tickets và những lần developer phải xin quyền xem logs.
2. Chọn một path/service reference phù hợp, ví dụ HTTP API staging.
3. Phân nhóm dữ liệu log theo sensitivity và thời gian lưu.
4. Công bố service/dependency ownership và runtime metadata trong catalog.
5. Chọn một số diagnostic rủi ro thấp: deployment health, config diff, registered DNS/TLS check.
6. Viết DoD theo khả năng tìm evidence và xác định next action.

**Deliverable:** user journey, log access policy và diagnostic definitions có owner.

### Giai đoạn 2 — Kết nối authorization và nguồn dữ liệu

1. Tích hợp SSO/identity và xác minh team ownership/resource refs.
2. Xây query broker có scope do server áp, field redaction, time/query budgets.
3. Kết nối links từ catalog tới logs/traces/metrics/deployment history.
4. Tạo action registry với typed schema, registered dependency refs, support scope.
5. Xây executor cách ly, egress/SSRF controls, timeout/rate limiting và audit.
6. Chuẩn hóa structured result/evidence refs và thông báo lỗi.

**Deliverable:** viewer/probe trong sandbox có kiểm chứng phân quyền và không truy cập ngoài scope.

### Giai đoạn 3 — Kiểm thử ranh giới và trải nghiệm

1. Chạy positive/negative tests với nhiều team/environment/data classifications.
2. Thử redaction, log injection, query budget, export permission, cursor scope.
3. Thử dependency không đăng ký, redirects, DNS/target change, executor failure.
4. Thử log backend mất kết nối, data missing, query truncated và timeout.
5. Làm task study: người dùng có tìm đúng log và hiểu được kết quả không?
6. Viết runbook, support boundary, mô tả limitations và incident escalation.

**Deliverable:** test evidence và quyết định Supported/Preview theo từng môi trường.

### Giai đoạn 4 — Mở rộng có kiểm soát và đo outcome

1. Mở cho một cohort team/service có quyền rõ ràng.
2. Theo dõi truy cập, audit, data exposure incidents và query budgets.
3. Đo time to relevant evidence, self-service diagnosis, support-assisted cases.
4. Mở các dependency checks theo capability với support owner.
5. Cải thiện log correlation, error messages và runbook từ feedback.
6. Version schema, công bố deprecation/migration khi thay hành vi diagnostic.
7. Xem xét production/JIT access theo quy định và evidence, không mở rộng tự động.

**Deliverable:** một năng lực day-2 tự phục vụ đáng tin có vòng đời sản phẩm.

## 16. Anti-pattern và biện pháp thay thế

| Anti-pattern | Tác động | Thay thế |
|---|---|---|
| “Cho developer kubectl logs mọi namespace” | Lộ dữ liệu team/tenant khác | Catalog-scoped log query với auth và redaction |
| Portal chỉ ẩn nút theo role | API/query backend vẫn dễ bị truy cập | Enforce quyền tại query/adapter và data store |
| Query log từ index name user nhập | Có thể vượt tenant scope | Server resolve index/resource theo service ID |
| Cho time range và regex không giới hạn | Quá tải storage/query cluster | Budget, pagination, timeout, rate limit |
| Coi không có log là app healthy | Bỏ qua collector/retention/permission lỗi | Phân biệt no events và source unavailable |
| Chỉ che secret ở UI | Raw API/export vẫn rò | Chặn ở nguồn/ingest/query/export |
| Đưa log raw vào ticket công khai | Rò dữ liệu nhạy cảm | Link theo quyền và metadata evidence đã lọc |
| Log text điều khiển automated actions | Prompt/log injection, hành động sai | Treat logs as untrusted data; human/policy gate |
| Diagnostic nhận arbitrary shell command | Command injection, privilege escalation | Typed action catalog với adapter bị giới hạn |
| Diagnostic nhận URL/port tự do | SSRF, metadata access, network scan | Registered dependency refs + egress policy |
| Health check có quyền ghi | Tạo side effect trong production | Read-only capability-specific probe được chứng nhận |
| Dùng control-plane probe để kết luận pod reachability | Khác vantage point/network | Nêu nguồn probe và thử từ vùng phù hợp |
| TCP PASS được báo thành “DB khỏe” | Không test TLS/auth/query | Kết quả phân tầng và limitations |
| HTTP 200 của diagnostic API nghĩa là dependency PASS | Đánh đồng workflow với test result | State riêng cho operation và check |
| Agent timeout bị gán thành dependency down | Sai failure domain | EXECUTOR_UNAVAILABLE/TIMEOUT/INCONCLUSIVE |
| Retry probe vô hạn khi DB bão hòa | Làm dependency suy yếu thêm | Bounded rate/timeout và incident-aware eligibility |
| Không có owner của dependency | Không biết escalation | Catalog dependency graph, support boundary |
| Đo số lượt xem logs là thành công | Developer vẫn không tìm nguyên nhân | Đo time to evidence và self-service diagnosis |
| Mở JIT access không có TTL/audit | Quyền tồn tại dài, khó điều tra | Access scope, TTL, lý do và hậu kiểm |

## 17. Checklist triển khai log/diagnostic/dependency checks

### Nhu cầu và điều hướng

- [ ] Đã xác định rõ job-to-be-done: xem evidence, khoanh vùng lỗi hay kiểm tra dependency.
- [ ] Catalog ghi owner, workload type, environment và registered dependency refs.
- [ ] Service/deployment/runtime IDs được resolve theo nguồn có thẩm quyền.
- [ ] Người dùng nhìn thấy đúng service, environment, time range và quyền hiện tại.
- [ ] Logs/traces/metrics/deployment timeline có link và correlation keys nhất quán.
- [ ] UI phân biệt no events, denied, timeout, inconclusive và source unavailable.

### Quyền và bảo vệ dữ liệu

- [ ] Authn/authz được thực thi ở backend/query/adapter, không chỉ ở portal.
- [ ] Policy xét actor, team, service, environment, sensitivity và action cụ thể.
- [ ] Query logs bị server ràng buộc scope; cursor/query IDs không dùng chéo tenant.
- [ ] Log message được coi là dữ liệu không đáng tin, escaped khi render.
- [ ] Có redaction/retention/data classification và kiểm thử rò rỉ.
- [ ] Export là permission riêng, giới hạn phạm vi/TTL và có audit khi được phép.
- [ ] Không có plaintext credentials, token hoặc payload nhạy cảm trong output/history.
- [ ] Break-glass/JIT access (nếu có) có scope, TTL, lý do và hậu kiểm.

### Diagnostic và dependency

- [ ] Có typed diagnostic ID/version, schema và support owner.
- [ ] Target là dependency reference được đăng ký, không phải arbitrary host/URL.
- [ ] Executor có network egress, identity, timeout, rate và output budgets.
- [ ] Không cho arbitrary shell, arbitrary SQL hay endpoint có side effect ngoài contract.
- [ ] Có chống SSRF, redirects/destination thay đổi và command injection.
- [ ] Result nêu vantage point, checkedAt, từng layer và limitations.
- [ ] Phân biệt workflow COMPLETED với diagnostic PASS/FAIL.
- [ ] Có trạng thái partial/inconclusive/agent unavailable và runbook tiếp theo.
- [ ] Có positive/negative/failure tests trên môi trường được phép.
- [ ] Probe không làm tăng tải nguy hiểm cho dependency đang gặp sự cố.

### Duy trì sản phẩm và đo kết quả

- [ ] Có support matrix theo runtime, environment và data class.
- [ ] Có operation/query history với actor, scope và error codes.
- [ ] Runbook và docs được kiểm tra theo diagnostic version.
- [ ] Có monitor availability/latency của log broker và diagnostic executor.
- [ ] Đo self-service diagnosis, time to evidence, support-assisted và rủi ro dữ liệu.
- [ ] Có owner phân tích những triage jobs chưa hoàn tất và sửa friction.
- [ ] Có quy tắc version, deprecation, migration cho schema và action.
- [ ] Giới hạn dữ liệu chưa biết và độ tin cậy của kết quả được công bố.

## 18. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — Thiết kế log viewer phân quyền

IDP có hai dịch vụ **inventory-api** và **billing-api** trong cùng cụm nhưng thuộc hai team. Log inventory-api đôi khi chứa một trường customer reference đã được mã hóa; billing-api có dữ liệu nhạy cảm hơn. Developer team-inventory muốn xem lỗi staging của mình.

Hãy thiết kế:

1. Service/environment/owner resolution khi mở viewer.
2. Quy tắc nào cho phép/không cho phép xem logs của billing-api và production.
3. Field redaction tại ingestion, query và UI; trường nào không bao giờ được xuất.
4. Filter/time range/pagination/query budget và response khi bị truncate.
5. Tình huống missing logs so với permission denied.
6. Quyền view khác export và cách ghi audit.
7. Bộ test tenant isolation, log injection và secret giả.

**Tiêu chí đạt:** một URL, cursor hoặc filter do người dùng chỉnh không thể đọc dữ liệu ngoài quyền.

### Bài tập B — Viết diagnostic contract cho HTTP dependency

Inventory-api gọi **pricing-api** và đang nhận timeout. Hãy viết một diagnostic definition có:

- Registered dependency reference và owner.
- Input schema (probe profile), không nhận arbitrary URL.
- Permission cho production và giới hạn thời gian/tần suất.
- Nguồn chạy probe phù hợp với đường mạng của inventory-api.
- DNS/TLS/HTTP check, giới hạn redirects và response body.
- PASS, FAIL, TIMEOUT, INCONCLUSIVE và EXECUTOR_UNAVAILABLE semantics.
- Kết quả có checkedAt/vantagePoint/evidenceRef/nextActions.
- Negative tests chống SSRF, DNS destination change và unauthorized actor.

### Bài tập C — Điều tra kết nối database

Một ứng dụng trả HTTP 503. Diagnostic trả:

~~~text
DNS: PASS
TCP connect: PASS
TLS: PASS
Authentication: FAIL
Read-only query: NOT_TESTED
Vantage point: managed agent in application network
CheckedAt: 2026-12-01T09:20:12Z
~~~

Hãy trả lời:

1. Những tầng nào đã được loại trừ một phần và điều gì chưa thể kết luận?
2. Có nên khẳng định database down không? Vì sao?
3. Những bằng chứng nào về workload identity, policy change và deployment cần thêm?
4. Cách đề xuất bước tiếp theo mà **không cấp database admin**?
5. Vì sao không nên thử bypass TLS hoặc in credential ra logs?
6. Những điều kiện nào cần đạt để xác nhận service nghiệp vụ đã hồi phục?

### Bài tập D — Chẩn đoán queue lag đúng quyền

Một queue worker có queue lag tăng, consumer errors và DLQ bắt đầu tích lũy. Nhóm muốn chạy diagnostic rồi xóa toàn bộ DLQ.

Hãy phân biệt:

- Những **read-only diagnostics** có thể cho tự phục vụ.
- Những thao tác làm thay đổi state cần hợp đồng và approval riêng.
- Các tín hiệu dùng để phân biệt broker vấn đề, consumer quá tải và poison message.
- Cách kiểm soát quyền khi queue được nhiều service dùng chung.
- Khi nào kết quả diagnostic cần là PARTIAL hoặc INCONCLUSIVE.
- Cách gắn support owner và runbook để không biến “xem log” thành “purge queue”.

### Bài tập E — Phân tích dữ liệu outcome

Giả sử có 80 triage jobs hợp lệ, đủ thời gian quan sát. Trong đó 46 job developer tự khoanh vùng được lỗi, 18 job phải nhờ SRE/platform truy xuất hoặc chạy test giúp, 16 job chưa xác định được failure domain. Dashboard cho biết có 600 log queries và 120 diagnostic runs.

Hãy tính:

- Diagnostic completion rate của toàn bộ jobs.
- Tỷ lệ tự chẩn đoán.
- Tỷ lệ hỗ trợ thủ công và chưa hoàn tất.
- Vì sao 600 queries và 120 runs không thể thay những chỉ số trên.
- Ba lý do có thể khiến self-service thấp dù diagnostic API hoạt động.
- Một kế hoạch thử nghiệm cải thiện time to relevant evidence, giữ quyền và redaction không đổi.

*Gợi ý:* 64/80 = **80%** jobs hoàn tất khoanh vùng lỗi, 46/80 = **57,5%** tự phục vụ, 18/80 = **22,5%** cần hỗ trợ, 16/80 = **20%** chưa hoàn tất.

### Câu hỏi tự kiểm tra

1. Vì sao đọc log cũng là thao tác cần phân quyền và audit?
2. Log viewer khác full access vào log backend ở điểm nào?
3. Tại sao service catalog không tự thay thế authorization khi truy vấn?
4. Khi nào việc không thấy một log record không chứng minh không có lỗi?
5. Vì sao export log cần permission riêng với view?
6. Redaction trên frontend có đủ ngăn lộ secret trong API không?
7. Vì sao log message phải được coi là dữ liệu không đáng tin?
8. Diagnostic action catalog khác arbitrary shell command thế nào?
9. Vì sao cần đăng ký dependency reference trước khi chạy probe?
10. SSRF và DNS rebinding có thể ảnh hưởng diagnostic API ra sao?
11. TCP connect PASS có nghĩa authentication của database PASS không?
12. Vì sao vantage point cần được ghi trong kết quả kiểm tra dependency?
13. Khi nào diagnostic workflow COMPLETED nhưng diagnostic result FAIL?
14. Khi nào nên báo INCONCLUSIVE thay vì FAIL?
15. Test log view giữa hai tenant cần xác minh gì ở cả query và cursor?
16. Làm sao điều tra queue lag mà không cấp quyền purge/replay?
17. Vì sao số log queries không phải thước đo kết quả developer?
18. Những field nào cần có để người trực liên kết error log với deployment và incident?

**Tiêu chí đạt:** thiết kế gắn **đúng người → đúng service/environment → đúng dữ liệu/target → phép kiểm tra giới hạn → evidence có nguồn và limitations → hướng hành động có trách nhiệm**.

## Kết luận

**Cho phép xem log, chạy chẩn đoán và kiểm tra phụ thuộc theo quyền** là một phần thiết yếu của **Vận hành tự phục vụ** trong Internal Developer Platform. Developer cần tự tìm được bằng chứng, đối chiếu lỗi với release và khoanh vùng dependency, nhưng **không cần và không nên mặc nhiên có quyền admin, arbitrary shell, network scan hoặc quyền đọc mọi log**.

Một IDP đáng tin liên kết service catalog và identity để resolve đúng target; dùng log query broker với scope, redaction, retention và audit; cung cấp các diagnostic có schema, allowlist, timeout và giới hạn thực thi; trả kết quả DNS/TCP/TLS/auth/application rõ ràng với vantage point, thời điểm và độ tin cậy. Khi dữ liệu không đủ, hệ thống phải nói **INCONCLUSIVE**, không làm giả cảm giác an toàn.

Giá trị sản phẩm nằm ở khả năng developer **tự khoanh vùng nguyên nhân và chọn bước tiếp theo an toàn** với ít ticket thủ công hơn, trong khi vẫn bảo vệ dữ liệu, cô lập tenant và duy trì khả năng hỗ trợ lâu dài cho toàn bộ nền tảng.



