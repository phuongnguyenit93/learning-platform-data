# Bổ sung audit và observability

Một hệ thống legacy có thể hoạt động ổn định nhiều năm nhưng khi xảy ra sự cố, đội vận hành không trả lời được những câu hỏi quan trọng: **ai đã đổi quyền của người dùng**, **request nào tạo giao dịch**, **dữ liệu của tenant nào bị đọc hoặc xuất**, **thao tác đã thật sự commit chưa**, **điểm nào trên chuỗi xử lý bị lỗi** và **có bao nhiêu hành động bị từ chối**. Việc chỉ bổ sung vài dòng log không đủ để tạo khả năng điều tra đáng tin cậy. Ngược lại, thêm một hệ thống audit đồng bộ không được thiết kế tốt có thể làm chậm ứng dụng cũ, mất event khi collector lỗi hoặc vô tình đưa thông tin nhạy cảm vào log.

**Bổ sung audit và observability** trong quá trình cải tiến hệ thống legacy là việc tạo ra **bằng chứng hành động bảo mật có ngữ nghĩa rõ ràng** và **khả năng quan sát trạng thái vận hành** mà vẫn duy trì hành vi nghiệp vụ, ranh giới tin cậy, đặc quyền tối thiểu và khả năng phục hồi. Cách làm phải có lộ trình kiểm soát rủi ro, chứ không chỉ thay đổi công cụ logging.

Bài thuộc chương **Legacy refactoring** trong module **Security Design – Secure Design Principles**. Mục tiêu xuyên suốt là vận dụng nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, **xác định ranh giới tin cậy**, **giảm bề mặt tấn công** và **đánh giá quyết định kiến trúc trước khi triển khai**.

> Audit giúp chứng minh một sự kiện có ý nghĩa bảo mật đã được yêu cầu, bị từ chối hoặc thực sự xảy ra. Observability giúp hiểu trạng thái, độ trễ, lỗi và xu hướng của toàn hệ thống. Hai năng lực hỗ trợ nhau nhưng **không thay thế nhau**.

Ví dụ xuyên suốt: nền tảng học trực tuyến cũ gồm ứng dụng web monolith, cơ sở dữ liệu quan hệ, một số cron job, queue mới bổ sung và tích hợp email. Ứng dụng có nhiều tenant và nhiều vai trò. Hiện tại chỉ có log dạng chuỗi, thiếu actor ID, request ID và sự khác biệt giữa “đã nhấn nút”, “được phép” và “đã commit”. Nhóm cần bổ sung audit và telemetry theo từng bước, tránh thay đổi đồng thời toàn bộ hệ thống.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **audit event**, **application log**, **metric**, **trace** và **security alert** theo mục đích, độ tin cậy và vòng đời.
2. Lập danh mục những hành động nghiệp vụ, tài sản và ranh giới tin cậy cần có bằng chứng.
3. Thiết kế schema audit có actor, executor, tenant, action, resource, decision, outcome, policy version và correlation.
4. Xác định **điểm ghi audit đúng ngữ nghĩa**, đặc biệt khi request thất bại, transaction rollback hoặc tác vụ bất đồng bộ.
5. Bổ sung instrumentation ít xâm lấn bằng middleware, adapter, điểm commit, transactional outbox hoặc cơ chế đối soát thích hợp.
6. Đánh giá giới hạn của database trigger, CDC, log parsing và dual-write trong hệ thống cũ.
7. Bảo vệ telemetry trước rò rỉ dữ liệu cá nhân, secret, giả mạo, sửa, xóa và truy cập trái quyền.
8. Thiết kế hành vi fail-safe khi audit collector, message broker hoặc metrics backend không sẵn sàng.
9. Xây dựng kiểm thử negative, end-to-end, fault injection và reconciliation để kiểm tra tính đầy đủ của audit.
10. Triển khai từng giai đoạn với baseline, canary, compatibility, rollback và các chỉ số kiểm chứng được.

## 2. Vì sao hệ thống legacy thường thiếu bằng chứng?

Hệ thống cũ thường phát triển theo yêu cầu tính năng trước mắt. Trong giai đoạn đầu, một câu log “Updated user 42” có thể đủ để debug. Khi sản phẩm có nhiều tenant, công việc chạy nền, tích hợp bên thứ ba và yêu cầu an ninh cao hơn, câu log đó không còn trả lời được **ai khởi tạo**, **quyền nào được sử dụng**, **tài nguyên thuộc ai**, **thay đổi đã commit chưa** hay **có phát sinh truy cập trái phép không**.

Các nguồn khó khăn điển hình:

- Logic phân quyền nằm rải rác trong controller, service và stored procedure.
- Người vận hành có thể sửa dữ liệu trực tiếp bằng script, không qua UI.
- Session hoặc user ID được lưu trong biến toàn cục, khó truyền qua worker.
- Hệ thống dùng một DB account cho nhiều chức năng nên audit DB chỉ thấy cùng một principal.
- Cron job thay đổi dữ liệu nhưng không có người khởi tạo trực tiếp.
- Một request thực hiện nhiều transaction hoặc gọi provider sau khi response.
- Log không cấu trúc, thiếu correlation ID và chứa raw request payload.
- Collector chỉ ghi khi ứng dụng hoạt động, mất hoàn toàn trong crash.
- Không có retention và quyền truy vấn riêng cho audit.
- Triển khai thay đổi đồng loạt dễ làm vỡ những đường xử lý ít người biết.

Vấn đề không chỉ là thiếu dashboard. **Giới hạn quan sát** khiến người thiết kế không biết kiểm soát có thực sự vận hành đúng hay đang âm thầm bị bỏ qua.

## 3. Phân biệt audit, log, metric, trace và alert

| Loại | Câu hỏi chủ đạo | Ví dụ | Giới hạn cần nhớ |
|---|---|---|---|
| **Audit event** | Ai yêu cầu hoặc thực hiện hành động nào; kết quả nào? | Vai trò admin của user bị đổi | Event có thể thiếu nếu producer không ghi |
| **Application log** | Code chạy qua nhánh nào, lỗi gì? | DB timeout ở Export Service | Log không tự chứng minh transaction commit |
| **Metric** | Tần suất, độ trễ, mức tiêu thụ tài nguyên thế nào? | Số authz.denied/min | Metric tổng hợp không cho biết toàn bộ actor |
| **Trace** | Request đi qua service và span nào? | Web → API → Worker → Storage | Trace ID không phải bằng chứng identity |
| **Security alert** | Tín hiệu nào vượt điều kiện cần điều tra? | Export chéo tenant tăng đột biến | Alert không thay thế access control |
| **Health signal** | Component và đường xử lý còn hoạt động? | Queue consumer lag cao | Process alive không chứng minh audit đầy đủ |
| **Reconciliation result** | Các nguồn có thẩm quyền có nhất quán? | Export committed nhưng thiếu audit event | Cần chọn nguồn ground truth rõ |

### 3.1. Audit không phải mọi log

Dòng DEBUG về một hàm được gọi không nhất thiết là hành động nghiệp vụ. Ngược lại, thay đổi quyền, tạo token, tải dữ liệu nhạy cảm hoặc sử dụng break-glass là hành động cần audit dù ứng dụng không có lỗi.

Audit cần **event type và semantics có kiểm soát**, không phụ thuộc câu chữ của developer. “Không tìm thấy lỗi trong log” không thể suy ra “không có hành động trái phép”.

### 3.2. Observability không đồng nghĩa ghi tất cả

Thu thập toàn bộ body, token, header và database record có thể tạo một kho dữ liệu nhạy cảm mới, đồng thời tăng chi phí và rủi ro bảo mật. Thiết kế tốt ưu tiên **tín hiệu đủ để kiểm chứng và điều tra**, với classification, redaction, access control và retention rõ ràng.

## 4. Bắt đầu từ tài sản và câu hỏi cần trả lời

Trước khi chọn thư viện ghi log hoặc nhà cung cấp telemetry, lập danh sách **tài sản, hành động quan trọng và câu hỏi điều tra**.

| Asset | Hành động cần quan sát | Câu hỏi điều tra |
|---|---|---|
| User identity | Login, logout, password reset, session revoke | Ai xác thực, kết quả gì, phiên nào? |
| Role/permission | Grant, revoke, privilege escalation | Ai duyệt và ai thực hiện đổi quyền? |
| Dữ liệu học viên | Read/export/update/delete | Ai xem hoặc xuất dữ liệu tenant nào? |
| Tenant configuration | Create/update/delete, transfer ownership | Cấu hình nào đổi và vì sao? |
| API key/secret | Issue, rotate, revoke, access | Principal nào sử dụng hoặc thay key? |
| Job/queue | Enqueue, execute, retry, cancel | Lệnh có được phép và đã commit chưa? |
| Object export | Create, download, expire, revoke | File nào được cấp link và tải bởi ai? |
| IAM/policy | Policy/config change | Kiểm soát nào đã thay đổi? |
| CI/CD artifact | Build, approve, deploy, rollback | Phiên bản nào đang chạy và ai cho phép? |
| Audit pipeline | Event emitted/ingested, gap detected | Có mất tín hiệu trong thời gian sự cố? |
| Backup/restore | Backup, restore, key access | Ai thực hiện và dữ liệu sau restore đúng không? |

**Không bắt đầu bằng “log mọi thao tác”.** Hãy xác định những trường hợp có hệ quả bảo mật, nghĩa vụ nghiệp vụ hoặc nhu cầu điều tra đáng kể.

### 4.1. Các hành động nên ưu tiên trong legacy

Trong giai đoạn đầu, thường ưu tiên các **thao tác đặc quyền và dữ liệu nhạy cảm**: đổi role, thay policy, xuất dữ liệu, reset credential, đăng nhập thất bại đáng chú ý, truy cập hỗ trợ khách hàng, chuyển tenant, sử dụng break-glass và thay đổi cấu hình an ninh.

Không cần dành ngân sách audit tương tự cho mọi lần tải ảnh public. Tuy nhiên, nhu cầu riêng có thể yêu cầu ghi một số hành động đọc; việc lựa chọn phải dựa vào phân loại dữ liệu, rủi ro và yêu cầu của tổ chức.

## 5. Xác định trust boundary và nguồn danh tính

Một hệ thống legacy có thể có một ứng dụng lớn nhưng vẫn chứa nhiều boundary: client → web, web → stored procedure, cron → DB, support portal → admin API, ứng dụng → email provider, ứng dụng → audit collector.

~~~mermaid
flowchart LR
    U[Người học/Admin] --> W[Legacy Web Monolith]
    S[Support Agent] --> W
    W --> P[Legacy AuthZ Logic]
    W --> D[(Primary DB)]
    W --> Q[(Job Queue)]
    Q --> J[Background Job Worker]
    J --> D
    J --> O[(Export Storage)]
    W --> E[Email Provider]
    W --> A[(Audit Outbox)]
    J --> A
    A --> C[Audit Collector]
    W --> T[Logs/Metrics/Traces]
    J --> T
    C --> R[Audit Store / Detection]
    T --> M[Observability Backend]
~~~

### 5.1. Một request có nhiều danh tính

- **Initiator:** người hoặc automation khởi tạo hành động.
- **Authenticated principal:** danh tính được xác minh tại boundary.
- **Executor:** workload/service thực hiện tại thời điểm cụ thể.
- **Delegated actor:** quan hệ làm thay theo grant được kiểm chứng.
- **Subject:** người hoặc tài nguyên chịu tác động.
- **Tenant:** phạm vi sở hữu dữ liệu và chính sách.
- **Reviewer/approver:** chủ thể phê duyệt khi yêu cầu quy trình hai người.

Một worker dùng service account để chạy job không có nghĩa actor của tất cả audit event đều là “system”. Ngược lại, không nên ghi user ID do client tự nhập làm initiator đã xác minh.

### 5.2. Nguồn có thẩm quyền

Audit chỉ đáng tin trong phạm vi thông tin có nguồn rõ: session đã xác thực, workload identity, verified token claims, command store có provenance, policy decision và transaction committed. **Correlation ID, trace ID hoặc request header do client tự cấp không được dùng làm chứng cứ phân quyền.**

### 5.3. Phân loại trust của trường dữ liệu

| Trường | Nguồn nên dùng | Không nên tự tin |
|---|---|---|
| initiator_id | Verified session/delegation | request body user_id |
| executor_id | Workload identity | service name tự khai không xác minh |
| tenant_id | Authorized resource context | URL/path chưa kiểm chứng |
| action | Business command đã chuẩn hóa | Free-text client action |
| authorization | PDP/PEP decision | Boolean UI trả về |
| resource_id | Resource đã resolve | ID đầu vào nếu có thể đổi owner |
| outcome | Commit/result authority | HTTP status đơn lẻ |
| event_time | Nguồn phát có semantics | Đồng hồ client |
| correlation_id | Định danh tracing | Bằng chứng actor/transaction |

## 6. Thiết kế danh mục audit event trước khi cài instrumentation

**Event catalog** là hợp đồng thống nhất giữa code, audit store, dashboard và đội điều tra.

| Event type minh họa | Khi nào được ghi | Outcome |
|---|---|---|
| auth.login.attempted | Có yêu cầu đăng nhập | attempted |
| auth.login.succeeded | Xác thực phiên thành công | succeeded |
| auth.login.denied | Bị từ chối | denied |
| role.change.requested | Đề xuất đổi role | requested |
| role.change.denied | Quyết định phân quyền từ chối | denied |
| role.change.committed | Transaction đổi role đã commit | committed |
| report.export.requested | User gửi yêu cầu tạo report | requested |
| report.export.accepted | Command đã được ghi bền vững | accepted |
| report.export.completed | Kết quả export đạt contract | completed |
| report.export.failed | Export không hoàn tất | failed |
| report.download.denied | Không có quyền tải | denied |
| report.download.completed | Có ground truth thao tác tải theo semantics | completed |
| api_key.rotated | Bản ghi key rotation đã commit | committed |
| security_policy.changed | Policy/cấu hình bảo mật đã thay đổi | committed |
| break_glass.access.used | Quyền khẩn cấp được sử dụng | committed/denied |
| audit.pipeline.gap_detected | Đối soát tìm thấy thiếu dữ liệu | detected |

### 6.1. Đừng gộp requested với committed

Một nút “Lưu” được nhấn không chứng minh database đã cập nhật. API trả 202 chỉ cho biết đã tiếp nhận theo semantics được định nghĩa, không chứng minh background worker đã hoàn tất. Một email được xếp vào hàng đợi không chứng minh người nhận đã nhận.

Mỗi event phải có **điểm phát và tiêu chuẩn chuyển trạng thái**. Nếu không biết sự kiện nào chứng minh commit, auditor có thể hiểu sai toàn bộ chuỗi.

### 6.2. Phân biệt denied và failed

- **Denied:** hành động không được phép theo policy hoặc điều kiện bảo mật.
- **Failed:** hệ thống lỗi trong khi xử lý hành động có thể hợp lệ.
- **Cancelled:** yêu cầu bị hủy trước hoặc trong thực thi.
- **Unknown:** chưa có bằng chứng kết quả cuối, ví dụ timeout sau external side effect.
- **Committed/completed:** có chứng cứ theo ngữ nghĩa đã định.

Không dùng “error” duy nhất cho mọi trường hợp; nếu cùng loại event, ít nhất phải có outcome và reason category chuẩn hóa.

## 7. Thiết kế schema audit có cấu trúc

Mỗi event cần có đủ ngữ cảnh nhưng không chứa dữ liệu ngoài mục đích.

~~~json
{
  "schema_version": 2,
  "event_id": "evt-demo-00042",
  "event_type": "role.change.committed",
  "occurred_at": "2026-12-03T05:20:00Z",
  "recorded_at": "2026-12-03T05:20:01Z",
  "producer": {
    "service": "legacy-admin-app",
    "workload_identity": "workload/admin-web",
    "environment": "staging"
  },
  "initiator": {
    "principal_type": "human",
    "principal_id": "synthetic-admin-A",
    "tenant_id": "tenant-A"
  },
  "executor": {
    "principal_type": "workload",
    "principal_id": "workload/admin-web"
  },
  "action": "role.grant",
  "resource": {
    "type": "tenant_user_role",
    "id": "synthetic-user-31",
    "tenant_id": "tenant-A"
  },
  "decision": {
    "outcome": "allow",
    "policy_id": "tenant-role-management",
    "policy_version": "p17"
  },
  "outcome": "committed",
  "transaction_ref": "tx-01823",
  "request_id": "req-demo-091",
  "correlation_id": "corr-demo-44",
  "reason_code": "APPROVED_ROLE_CHANGE",
  "change_summary": {
    "old_role_class": "viewer",
    "new_role_class": "report_manager"
  }
}
~~~

Đây là bản ghi **minh họa**, không phải dữ liệu thực hay chuẩn bắt buộc cho mọi hệ thống. Một số trường có thể được thay bằng reference tới kho bảo mật có quyền chặt hơn.

### 7.1. Trường nền tảng

| Nhóm | Mục đích |
|---|---|
| event_id, type, schema_version | Phân biệt sự kiện và tiến hóa schema |
| occurred_at, recorded_at | Phân biệt thời điểm xảy ra/ghi nhận |
| producer, environment, source | Xác định nguồn phát |
| initiator, executor, delegation | Không làm mất actor gốc trong background job |
| action, resource, tenant | Biết hành động trên đối tượng nào |
| decision, policy_version | Truy ngược quyết định phân quyền |
| outcome, reason_code | Phân biệt deny, fail, commit |
| command_id / transaction_ref | Đối soát với state có thẩm quyền |
| request_id, correlation_id | Liên kết toàn luồng |
| data_classification | Giới hạn xử lý, truy vấn, retention |
| evidence_ref | Trỏ tới bằng chứng bổ sung, không cần chứa toàn bộ dữ liệu |

### 7.2. Tên trường và enum ổn định

Một event tên UpdateUser rất mơ hồ: đổi tên, đổi email, cấp admin role hay thu hồi tài khoản? Nên có taxonomy từ domain/action/outcome hoặc cấu trúc tương đương. Dùng phiên bản schema, cách xử lý enum lạ và contract compatibility rõ ràng.

### 7.3. Timestamps không tự cho thứ tự tuyệt đối

Trong hệ phân tán, clock drift và queue delay làm occurred_at khác recorded_at. Khi cần ordering mạnh, phải dựa vào transaction ID, sequence/version của nguồn có thẩm quyền hoặc causal relation; không suy kết quả chỉ từ timestamp.

## 8. Ghi actor và executor khi cải tiến code legacy

Ứng dụng cũ thường gọi trực tiếp repository qua nhiều lớp và sử dụng session toàn cục. Một bước refactor an toàn là đưa **request security context** vào điểm chấp nhận request rồi truyền xuống boundary có trách nhiệm.

### 8.1. Ví dụ context tối thiểu

~~~text
VerifiedSecurityContext {
    initiator_id
    initiator_type
    verified_tenant_id
    session_or_workflow_ref
    delegated_grant_ref_if_any
    workload_executor_id
    request_id
    correlation_id
    authenticated_at
}
~~~

Context này phải được tạo từ nguồn đã xác minh, không deserialize nguyên object gửi lên từ client rồi coi đã tin cậy.

### 8.2. Không sử dụng thread-local bừa bãi trong async

Thread-local hoặc biến global dễ mất context khi chuyển task giữa thread, queue hoặc callback. Với job nền, cần một **command record có verified initiator** và truyền ref tới command đó, không tự khôi phục actor bằng cách đọc body tự do.

### 8.3. Không dùng service credential thay quyền người khởi tạo

Một legacy worker dùng DB account rộng không được biến tất cả request của người dùng thành hành động hợp lệ. Audit nên ghi cả initiator lẫn executor; authorization tại API/worker cần kiểm tra resource/tenant theo contract.

### 8.4. Khi thật sự không biết actor

Với các bản ghi lịch sử hoặc thay đổi trực tiếp trong DB không có source, ghi actor_status=unknown và nguồn phát hiện phù hợp. **Không bịa actor=admin hoặc actor=system** để có event đẹp. Đó là khoảng trống cần xử lý bằng chuyển đổi quy trình và điểm chặn truy cập.

## 9. Đặt điểm phát audit ở nơi có ý nghĩa nghiệp vụ

### 9.1. Audit tại request boundary

Các yêu cầu bị từ chối do authentication/authorization cần ghi ở nơi đưa ra quyết định. Bản ghi DENIED có thể được tạo ngay tại Policy Enforcement Point. Tránh ghi payload nhạy cảm hoặc toàn bộ token chỉ để hỗ trợ điều tra.

### 9.2. Audit tại transaction commit

Với thay đổi dữ liệu, event COMMITTED phải phản ánh transaction đã commit. Ghi audit completed trước khi DB commit có thể tạo chứng cứ sai; ghi sau commit bằng lời gọi network đơn lẻ có thể bị mất khi process crash.

### 9.3. Audit tại hành động bên ngoài

Với file export, email và provider, tách:
- requested/accepted;
- started;
- committed locally;
- provider accepted;
- provider completed nếu có bằng chứng;
- failed/unknown;
- compensation/revocation.

Một lời gọi HTTP thành công chưa chắc là kết quả nghiệp vụ cuối ở phía provider.

### 9.4. Audit cho việc đọc dữ liệu

Không phải mọi SELECT đều cần event theo từng row. Với đọc dữ liệu nhạy cảm hoặc export, có thể cần audit ở **action boundary** gồm actor, dataset/resource, scope và outcome. Đừng dựa độc quyền vào database access log nếu DB chỉ thấy một service account dùng chung.

## 10. Transactional outbox cho thay đổi có commit

Khi audit event có ý nghĩa bền vững cần gắn với cập nhật dữ liệu, một cách thường dùng là **transactional outbox**: ghi domain change và bản ghi event vào cùng transaction của một database hỗ trợ giao dịch.

~~~mermaid
sequenceDiagram
    participant U as Admin
    participant A as Legacy App
    participant D as Transactional DB
    participant R as Outbox Relay
    participant C as Audit Collector
    U->>A: Grant role
    A->>A: Verify identity and authorization
    A->>D: BEGIN
    A->>D: UPDATE role
    A->>D: INSERT audit outbox event
    A->>D: COMMIT
    A-->>U: Committed
    R->>D: Read pending outbox
    D-->>R: Event
    R->>C: Deliver with event ID
    C-->>R: Acknowledge
    R->>D: Mark delivered / checkpoint
~~~

### 10.1. Điều outbox có thể đảm bảo

Khi cùng trong một transaction, bản ghi nghiệp vụ và outbox có thể **cùng commit hoặc cùng rollback** theo semantics của database. Điều này giảm nguy cơ “thay đổi đã xảy ra nhưng chưa hề tạo event cần gửi”.

Tuy nhiên, outbox **không tự bảo đảm exactly-once delivery**, không ngăn toàn bộ producer bỏ ghi event và không chứng minh collector đã nhận. Relay có thể gửi trùng; consumer phải idempotent theo event_id và cần reconciliation.

### 10.2. Pseudocode minh họa

~~~text
function grantTenantRole(request, verifiedContext):
    resource = loadTenantUser(request.userId, verifiedContext.tenantId)
    decision = authorize(
        verifiedContext.initiator,
        "role.grant",
        resource,
        request.newRole
    )

    if decision != ALLOW:
        emitSecurityDecision("role.change.denied", verifiedContext, resource)
        return DENIED

    beginDatabaseTransaction()
    try:
        oldRole = loadRoleForUpdate(resource)
        updateRole(resource, request.newRole)

        event = buildMinimalAuditEvent(
            eventType="role.change.committed",
            initiator=verifiedContext.initiator,
            executor=verifiedContext.workload,
            resource=resource,
            oldRole=oldRole,
            newRole=request.newRole,
            policyDecision=decision,
            outcome="committed"
        )
        insertAuditOutbox(event)
        commitDatabaseTransaction()
        return SUCCESS
    catch error:
        rollbackDatabaseTransaction()
        recordOperationalFailureWithoutSecrets(error, verifiedContext)
        return SAFE_FAILURE
~~~

Pseudocode này minh họa vị trí kiểm tra và ghi event. Trong thực tế cần xử lý đồng thời, DB isolation, command idempotency, resource ownership, migration và cách ghi lỗi bảo mật khi transaction không thể commit.

### 10.3. Nếu hệ thống legacy không thể đổi transaction dễ dàng

Có thể bắt đầu bằng outbox cho những thao tác quan trọng đã có một transaction ổn định, sau đó mở rộng dần. Đừng sửa tất cả code DB trong một pull request. Nếu có stored procedure hoặc nhiều DB, cần xác định ranh giới commit và khả năng đối soát riêng thay vì tuyên bố một outbox local đảm bảo nguyên tử cho tất cả.

## 11. Khi không thể dùng outbox: đánh giá phương án thay thế

Legacy có thể dùng nhiều database, không cho sửa schema hoặc không có điểm ghi nghiệp vụ tập trung. Không có một giải pháp luôn đúng.

| Phương án | Lợi ích | Giới hạn/rủi ro |
|---|---|---|
| Middleware request/response | Ít thay code, có request context | Không chứng minh DB commit hoặc actor của cron |
| Service-layer audit adapter | Có business semantics và actor | Bỏ sót đường đi vòng qua service |
| Transactional outbox | Đồng bộ với commit trong một DB | Cần thay đổi transaction/schema, relay |
| DB trigger | Thấy nhiều thay đổi trực tiếp | Có thể không biết verified initiator/purpose |
| Change Data Capture (CDC) | Phát hiện thay đổi theo DB log | Thường chỉ biết row change, không biết ý nghĩa nghiệp vụ |
| Database access audit | Thấy principal/query DB | Không thấy user khi app dùng một account chung |
| Proxy/gateway telemetry | Có traffic và latency, ít xâm lấn | Không biết domain outcome của async job |
| Log parsing từ chuỗi cũ | Khởi đầu nhanh cho baseline | Dễ vỡ theo format, thiếu semantics, không đáng tin làm audit duy nhất |
| Scheduled reconciliation | Tìm gap và drift | Phát hiện muộn, cần nguồn có thẩm quyền |

### 11.1. DB trigger không tự biết người dùng thật

Trigger thường thấy DB account của ứng dụng. Nếu nhiều người dùng chung account đó, không thể tự suy ai đã thực hiện. Có thể truyền session context đã xác minh từ app nhưng cần bảo vệ khỏi sửa giả và xử lý connection pooling đúng. Tránh dùng một trường do client tự khai làm principal audit.

### 11.2. CDC cần enrichment cẩn trọng

CDC có thể phát hiện thay đổi role trong DB, nhưng **không tự biết thay đổi đó đã được phê duyệt hay chưa**. Event CDC có thể dùng để đối soát với business audit, phát hiện đường sửa trực tiếp, nhưng không thay thế mọi bằng chứng về authorization decision.

### 11.3. Dual-write dễ tạo khoảng trống

Nếu code UPDATE DB rồi gọi Audit API ngoài transaction, crash giữa hai bước có thể mất audit. Nếu gọi Audit API trước khi UPDATE, event có thể ghi “đã đổi” dù UPDATE rollback. Nếu buộc dùng dual-write tạm thời, cần ghi rõ rủi ro, áp dụng retry bền vững, reconciliation và lộ trình nâng cấp.

## 12. Structured logging: bước cải tiến ít xâm lấn

Structured log giúp truy vấn thay vì chỉ tìm kiếm một chuỗi tự do. Từng record nên có:

- timestamp theo quy ước và timezone rõ;
- severity có ngữ nghĩa nhất quán;
- service, instance, environment và version;
- operation, request/command ID;
- correlation/trace ID;
- error category và dependency;
- outcome và độ trễ;
- tenant classification hoặc mã tham chiếu nếu được phép;
- không có secret hoặc dữ liệu cá nhân dư thừa.

~~~json
{
  "timestamp": "2026-12-03T05:21:15Z",
  "severity": "ERROR",
  "service": "legacy-report-exporter",
  "environment": "staging",
  "operation": "report.export",
  "request_id": "req-demo-130",
  "command_id": "cmd-demo-022",
  "correlation_id": "corr-demo-88",
  "dependency": "object-storage",
  "error_category": "STORAGE_TIMEOUT",
  "retryable": true,
  "outcome": "pending_reconciliation",
  "duration_ms": 2500
}
~~~

### 12.1. Không log nguyên exception object theo mặc định

Một exception có thể chứa connection string, request body, token hoặc raw SQL. Sử dụng safe exception mapping và allowlist field; khi cần stack trace cho debug, lưu ở kênh có quyền và thời hạn phù hợp.

### 12.2. Log levels có ý nghĩa

- DEBUG: chi tiết phục vụ điều tra phát triển, không mặc định bật ở production.
- INFO: mốc vận hành đã chọn, không thay audit.
- WARN: bất thường chưa chắc thất bại.
- ERROR: lỗi cần xử lý; phải biết có retry hay không.
- SECURITY event: event type và semantics riêng, không phụ thuộc chỉ level WARN/ERROR.

Các từ khóa có thể khác công cụ; điều quan trọng là taxonomy và tác dụng của từng mức ghi.

## 13. Metrics: đo trạng thái bảo mật và vận hành

Legacy thường mới có CPU và memory. Để hỗ trợ xác minh security design, cần metrics cho **decision, throughput, errors, saturation và lag**.

### 13.1. Nhóm metrics đề xuất

| Nhóm | Metric minh họa | Câu hỏi |
|---|---|---|
| Authentication | authn_attempts_total theo outcome | Tỷ lệ thất bại biến động thế nào? |
| Authorization | authz_decisions_total theo action/outcome | Có nhiều DENY bất thường? |
| API | request_duration_seconds | Có endpoint chậm đột biến? |
| Queue | consumer_lag_seconds, dead_letter_total | Job có mắc kẹt? |
| Export | export_jobs_total theo final outcome | Có completed giả hoặc failed tăng? |
| Audit | audit_outbox_pending, audit_ingestion_lag | Event có được chuyển đi? |
| Audit completeness | audit_reconciliation_gaps_total | Nguồn nào thiếu event? |
| Storage | forbidden_object_access_total | Có truy cập sai scope? |
| Credentials | credential_rotation_failures_total | Key có đang hết hạn không? |
| Config | security_policy_change_total | Policy có đổi ngoài dự kiến? |
| Recovery | restore_verification_failures_total | Bản sao có khôi phục an toàn? |

### 13.2. Tránh nhãn có cardinality quá cao

Không dùng user_id, email, request_id, token, raw URL hoặc object_id làm metric label trực tiếp trên hệ thống timeseries chung; số lượng series có thể bùng nổ và làm lộ dữ liệu. Dùng nhãn bounded như service, operation, policy decision category, environment và error type; lưu correlation chi tiết ở log/trace/audit có kiểm soát.

### 13.3. Metrics không chứng minh đầy đủ event

Một counter authz_denied tăng không chứng minh tất cả access denial đều được ghi. Cần so sánh với nguồn có thẩm quyền và test producer thực, không chỉ nhìn dashboard.

## 14. Distributed tracing trong ứng dụng cũ

Trace mô tả cách một request đi qua nhiều span; hữu ích khi legacy đang tách dần monolith thành service, worker và integration.

### 14.1. Bắt đầu từ entry point và dependency

Trước tiên tạo trace span ở:
- HTTP ingress hoặc job scheduler;
- authentication/authorization evaluation;
- database operation có mức độ chi tiết an toàn;
- external API/queue producer;
- worker consumer;
- object storage;
- thao tác ghi audit/outbox theo ngữ nghĩa.

Thay vì bao phủ mọi function, ưu tiên những điểm có **trust boundary hoặc latency lớn**.

### 14.2. Trace context không phải security context

Trace ID hoặc baggage do client cung cấp có thể bị thao túng. Không dùng chúng để quyết định user identity hay quyền. Khi propagate trace context sang service khác, cần có giới hạn kích thước, allowed fields và phân biệt rõ verified security context.

### 14.3. Async propagation

Một request HTTP đã trả lời nhưng worker có thể thực thi sau vài phút. Gắn command ID và causal link giữa producer span và consumer span. Đừng giả định toàn bộ job phải nằm trong một request span kéo dài hay dùng cùng session/token đã hết hạn.

### 14.4. Sampling và audit

Trace có thể được sample để quản lý chi phí; **audit event quan trọng không được phụ thuộc vào trace sampling**. Nếu tracing chỉ lấy 1% luồng, không thể dùng trace như bằng chứng duy nhất cho thay đổi quyền.

## 15. Correlation, causality và thời gian

Để ghép bức tranh từ hệ thống legacy, cần ít nhất ba loại quan hệ:

1. **Request correlation:** các log/span của cùng một request.
2. **Command causation:** một event/job được tạo bởi lệnh hoặc transaction nào.
3. **Business identity:** actor, action, resource, tenant và kết quả.

### 15.1. Không trộn các ID

| ID | Mục đích | Có chứng minh quyền? |
|---|---|---|
| request_id | Theo dõi một request | Không |
| trace_id | Kết nối các span | Không |
| command_id | Phân biệt một lệnh nghiệp vụ | Không, trừ khi liên kết record có thẩm quyền |
| event_id | Dedup và tra cứu event | Không tự chứng minh tính đúng |
| transaction_ref | Đối soát commit | Chỉ trong phạm vi nguồn có thẩm quyền |
| principal_id | Tham chiếu danh tính | Cần verified source |
| tenant_id | Phạm vi dữ liệu | Cần authorization/ownership check |
| policy_version | Policy được đánh giá | Không tự cho biết outcome nếu thiếu decision |

### 15.2. Đồng hồ không đồng bộ

Mỗi thành phần có thể dùng clock khác nhau; occurred_at và ingested_at có thể lệch do queue lag. Để điều tra một role bị revoke rồi được dùng lại, có thể cần policy version hoặc monotonic sequence, không chỉ so sánh timestamp.

### 15.3. Event ordering và duplicate

Audit collector có thể nhận event theo thứ tự khác thứ tự phát. Không ép mọi stream thành một tổng thứ tự giả bằng thời điểm ingest. Phân biệt attempt với committed result; dùng event_id và sequence/causal reference để loại duplicate có kiểm soát.

## 16. Bảo vệ audit khỏi sửa, xóa và truy cập trái phép

Một hệ thống có audit nhưng cùng người vận hành có thể đổi role, xóa log và tắt detector mà không để lại dấu vết thì vẫn có khoảng trống lớn.

### 16.1. Least privilege cho audit

- Producer chỉ được ghi event theo scope, không được đọc/xóa toàn bộ.
- Reader theo vai trò và nhu cầu điều tra; giới hạn tenant, dữ liệu và purpose.
- Administrator của ứng dụng không mặc định có quyền xóa audit.
- Retention và thay đổi cấu hình audit cần quyền tách biệt cùng event riêng.
- Secret/signing key, bucket policy và collector credentials có owner và rotation.
- Các audit query nhạy cảm của investigator cũng có thể cần audit theo chính sách.

### 16.2. Append-only và tamper evidence

Append-only storage, immutable retention policy hoặc hash chain có thể làm khó việc sửa record đã lưu; integrity và authenticity cần được thiết kế theo trust model. **Hash chain không chứng minh event bị bỏ trước khi ghi đã từng tồn tại.** Cần kiểm tra tính đầy đủ từ nguồn bên ngoài audit store.

### 16.3. Chống giả mạo producer

Audit collector cần xác thực workload/producer identity, validation event schema, giới hạn nguồn có thể gửi loại event, rate limit và event_id dedup. Việc nhận event có chữ ký từ một producer bị compromise vẫn không bảo đảm nội dung nghiệp vụ đúng; cần đối soát với nguồn transaction và control plane.

### 16.4. Chính audit store cũng là tài sản nhạy cảm

Audit có thể chứa tên người dùng, IP, role, resource, tenant ID và lịch sử hoạt động. Kiểm soát truy cập, mã hóa, retention, locality, sao lưu và quyền xóa theo chính sách cần được review như với mọi dữ liệu nhạy cảm khác.

## 17. Dữ liệu nhạy cảm và privacy trong telemetry

Tăng khả năng quan sát không được làm tăng bề mặt tấn công không cần thiết.

### 17.1. Phân loại trước khi ghi

| Loại dữ liệu | Có nên đưa vào log/audit? | Cách xem xét |
|---|---|---|
| Event type, outcome, error code | Thường cần | Chuẩn hóa enum |
| Correlation/command ID | Thường hữu ích | Không dùng làm quyền |
| Tenant/resource reference | Có điều kiện | Scope, pseudonymization khi phù hợp |
| Full HTTP body | Thường không | Chỉ allowlist field an toàn |
| Access/refresh token | Không | Tuyệt đối không ghi plaintext |
| Password, API key, private key | Không | Chỉ key reference và rotation event |
| Email/phone | Hạn chế | Dùng reference hoặc masking nếu phù hợp |
| Billing/personal record raw | Tránh nếu không có cơ sở rõ | Data minimization, restricted evidence |
| Security decision/policy version | Có ích | Không tiết lộ policy internals ra client |
| Client IP/device | Tùy mục đích và chính sách | Classification, retention, access controls |
| Stack trace/SQL parameters | Cẩn trọng | Safe exception mapping/redaction |

### 17.2. Redaction theo allowlist

Cách làm an toàn hơn là định nghĩa trường cho phép trong schema telemetry. Regex xóa một số password có thể bỏ sót token với tên khác. Dùng **structured fields**, không serialize nguyên user object hoặc exception.

### 17.3. Kiểm thử rò rỉ bằng marker

Trong môi trường thử, đưa synthetic secret và PII marker vào request, kích hoạt lỗi parsing, DB timeout, policy DENY và exception. Kiểm tra response, logs, traces, metric labels, audit store, crash dump và external observability sink. Không dùng dữ liệu hoặc credential production làm fixture.

### 17.4. Retention và xóa dữ liệu

Log debug có vòng đời khác audit record. Không gom mọi dữ liệu vào retention dài nhất vì tiện vận hành. Các bản sao, backup và nhà cung cấp SaaS cần được mô tả trong data lifecycle; chính sách lưu giữ và quyền liên quan phải phù hợp ngữ cảnh.

## 18. Fail-safe khi audit pipeline không sẵn sàng

Đây là điểm thiết kế quan trọng: **không có một đáp án fail-open/fail-closed cho toàn bộ hệ thống**, nhưng mọi hành động phải có hành vi lỗi được phê duyệt.

### 18.1. Phân loại theo độ nhạy của hành động

| Hành động | Khi collector lỗi | Hướng kiểm soát |
|---|---|---|
| Thay admin role | Cần durable evidence hoặc giữ chờ theo chính sách | Outbox trong transaction |
| Xuất dữ liệu nhạy cảm | Không báo completed khi evidence bắt buộc chưa đạt | Durable state + gap alert |
| Xem catalog public | Có thể tiếp tục với telemetry suy giảm | Không ảnh hưởng security controls cần thiết |
| Tải dữ liệu riêng tư | Vẫn thực hiện AuthZ đúng | Không bypass vì log failure |
| Gửi marketing tùy chọn | Theo purpose/consent policy | Không dùng audit outage để bypass |
| Đăng nhập/refresh | Không cho phép token sai | Identity enforcement độc lập |
| Break-glass | Cần audit/compensating control được thiết kế | Quyền hẹp, thời hạn và review |

### 18.2. Không coi fire-and-forget là audit bền vững

Gọi sendEvent() rồi bỏ qua lỗi có thể làm mất bằng chứng quan trọng. Nếu dùng buffer, cần xác định độ bền, giới hạn dung lượng, overflow, retry, dead-letter, retention và khả năng phát hiện mất dữ liệu.

### 18.3. Một số lựa chọn thiết kế

- Transactional outbox khi domain change có transaction phù hợp.
- Durable local queue với giới hạn và drain/retry khi được phép.
- Hold operation nhạy cảm nếu không thể bảo đảm bằng chứng bắt buộc.
- Cho tiếp tục chức năng rủi ro thấp nhưng đánh dấu telemetry degraded.
- Independent reconciliation để tìm khoảng trống.
- Alert thiếu heartbeat, lag cao và sai lệch giữa transaction với audit.

### 18.4. Đừng tự tạo quyền mới để “sửa log”

Nếu collector lỗi vì permission denied, ứng dụng không nên dùng credential root hoặc chuyển audit sang bucket public. Một lỗi telemetry không được làm suy yếu đặc quyền tối thiểu.

## 19. Bảo đảm thứ tự phát, gửi lại và idempotency

Sự kiện audit có thể được phát nhiều lần khi retry; hệ thống không nên đếm nhầm duplicate thành hai lần đổi role.

### 19.1. Các ID và trạng thái

- **event_id:** một logical event, ổn định qua redelivery.
- **attempt_id:** mỗi lần gửi tới collector.
- **command_id:** lệnh nghiệp vụ gây ra sự kiện.
- **aggregate_id + version:** hỗ trợ thứ tự theo tài nguyên.
- **outbox_status/sequence:** nguồn tiếp tục sau restart.
- **collector_ack:** xác nhận theo semantics của sink, không tự là domain commit.

### 19.2. At-least-once delivery và dedup

Relay có thể gửi event thành công rồi crash trước khi ghi delivered; sau khởi động gửi lại cùng event. Sink cần xử lý duplicate dựa trên event_id hoặc unique key thích hợp. Đồng thời phát hiện **event_id trùng nhưng payload khác** như tín hiệu bất thường, không âm thầm ghi đè.

### 19.3. Không tự hợp nhất hai hành động hợp lệ

Hai lần user thay role thật có thể có cùng nội dung nhưng là hai business commands khác nhau. Dedup theo payload bằng nhau có thể làm mất lịch sử. Cần ID nguồn có thẩm quyền và semantics phân biệt command/attempt/event.

## 20. Reconciliation: kiểm chứng tính đầy đủ

Một kho audit có thể giữ nguyên mọi record đã nhận nhưng vẫn thiếu sự kiện mà producer không tạo hoặc relay chưa chuyển. **Đối soát với nguồn có thẩm quyền** là kiểm soát bổ sung quan trọng.

### 20.1. Ví dụ đối soát quyền

Nếu role table có version/transaction lịch sử, mỗi transaction đổi role cần một audit event committed tương ứng theo policy. Nếu auditor chỉ nhận event “role.change.requested” mà không có “committed”, phải xác minh transaction có thực sự hoàn tất hay không.

### 20.2. Ví dụ pseudocode

~~~text
for each committedRoleChange in authoritativeRoleChanges:
    audit = auditStore.find(
        eventType="role.change.committed",
        transactionRef=committedRoleChange.transactionRef
    )
    if audit is missing after allowedIngestionLag:
        reportAuditGap(committedRoleChange.transactionRef)

for each committedAuditEvent in auditStore:
    transaction = authoritativeDatabase.find(event.transactionRef)
    if transaction is missing or transaction.didNotCommit:
        reportOutcomeMismatch(event.eventId)
~~~

Thực tế có thể không có change history để đối soát hoàn hảo. Khi đó cần ghi rõ **phần nào được chứng minh**, có thể dùng CDC/transaction log, snapshot diff, command store hoặc một điểm viết lại đã được kiểm soát.

### 20.3. Lag và detection budget

Không phát alert false positive cho mọi event chưa đến ngay lập tức; dùng observation window dựa vào retry/ingestion budget và xác định deadline. Tuy nhiên, không kéo deadline dài vô hạn khiến sự kiện mất không bao giờ được phát hiện.

### 20.4. Một event không có commit chưa hẳn là gian lận

Có thể producer phát requested nhưng transaction bị rollback. Catalog phải định nghĩa outcome và nguồn expected đúng để đối soát không gắn nhãn sai. Mục tiêu là **nhất quán theo ngữ nghĩa**, không chỉ số lượng record bằng nhau.

## 21. Đưa audit vào legacy web monolith

### 21.1. Bước ít rủi ro: ingress instrumentation

Bổ sung middleware ghi request ID, authenticated principal reference, route/action category, latency và outcome ở mức HTTP, với redaction. Middleware này giúp quan sát nhưng **không chứng minh business commit**.

### 21.2. Bước có giá trị: business command wrapper

Khi một action nhạy cảm chạy qua nhiều controller, gom decision và mutation vào một interface/application service có contract, thay vì thêm audit call rời rạc ở mọi nơi. Ví dụ ChangeTenantRoleService phải:

1. Nhận verified security context.
2. Resolve resource và tenant.
3. Kiểm tra AuthZ.
4. Thực hiện transaction.
5. Ghi outbox event cùng transaction.
6. Trả outcome và correlation.
7. Có test deny và rollback.

### 21.3. Đường vòng vẫn có thể tồn tại

Stored procedure, cron, admin SQL và old API có thể sửa cùng bảng mà không qua wrapper. Cần **inventory writers**: những entry points nào còn tạo thay đổi? Dùng DB access/CDC để phát hiện đường còn thiếu, dần đóng quyền ghi trực tiếp hoặc bổ sung kiểm soát tương ứng.

### 21.4. Không “big bang rewrite”

Bổ sung audit cho một nhóm high-risk actions trước, chứng minh semantics, migration/rollback và overhead, rồi mở rộng. Một rewrite lớn cùng lúc có thể làm mất cả tính đúng nghiệp vụ lẫn khả năng điều tra khi sự cố xảy ra.

## 22. Cron job và worker của hệ thống cũ

Cron có thể tự đổi dữ liệu mà không có human initiator trong cùng thời điểm.

### 22.1. Diễn giải initiator hợp lệ

Nếu job theo lịch, initiator_type có thể là scheduled_automation với owner, schedule definition, deployment version và service principal; **không bịa một người dùng** làm initiator. Nếu job chạy theo lệnh user được tạo từ trước, giữ verified initiator và command provenance.

### 22.2. Job state machine

| State | Ý nghĩa | Audit có thể cần |
|---|---|---|
| requested | Có lệnh được tạo | command requested |
| accepted | Lệnh được ghi bền vững | command accepted |
| running | Worker bắt đầu | attempt started |
| committed | Tác dụng đã commit | business committed |
| retrying | Lỗi tạm thời, đang thử lại | attempt failed/next retry |
| denied | AuthZ/guard từ chối | denied |
| cancelled | Lệnh bị hủy | cancellation outcome |
| failed | Không hoàn tất theo contract | failed |
| unknown | Cần đối soát | reconciliation required |

### 22.3. Không coi queue ack là domain success

Queue ack chứng minh message đã được broker xử lý theo protocol, không chứng minh file đã tạo, role đã thay đổi hoặc provider đã hoàn tất. Event completed phải gắn với domain outcome có nguồn authority.

## 23. Audit truy cập dữ liệu và export

Tính năng export là nơi dễ lộ dữ liệu nhưng nhiều legacy chỉ log “download succeeded”.

### 23.1. Các điểm cần ghi

1. User/requester đã yêu cầu resource nào?
2. Policy AuthZ quyết định allow/deny ở tenant nào?
3. Job export được chấp nhận hay bị từ chối?
4. Worker nào thực hiện và với verified command nào?
5. Những data classes/field groups nào được xuất?
6. Object được tạo trong scope nào và retention ra sao?
7. Link/grant được phát cho principal nào?
8. Download có được authorize ở điểm tải không?
9. Object/link bị expire, revoke hoặc xóa lúc nào?
10. Audit có thể đối soát với command/object state không?

### 23.2. Không ghi toàn bộ dữ liệu vào audit

Ghi resource reference, data classification, số lượng bản ghi khi phù hợp, schema version, field category, object reference/hash hoặc lineage metadata; tránh sao chép nguyên bảng học viên vào audit. Audit là **bằng chứng về hành động**, không phải kho thứ hai của dữ liệu xuất.

### 23.3. Signed URL

Một signed URL có thể là capability độc lập với session. Audit “đã phát URL” khác “đã tải file”; khi URL chia sẻ cho người khác, actor thực tế có thể không xác định nếu không có download gateway. Khi yêu cầu truy vết cao, cân nhắc kiến trúc download kiểm tra quyền ở điểm truy cập thay vì giả định URL không thể bị chuyển tiếp.

## 24. Audit thay đổi quyền và hành động hỗ trợ khách hàng

Các hành động đặc quyền cần mức chứng cứ cao hơn log vận hành thông thường.

### 24.1. Role change

Một bản ghi nên đủ truy lại:
- actor được xác minh;
- target user, tenant và role;
- loại hành động grant/revoke;
- decision và policy version;
- approval/delegation nếu cần;
- transaction ref và outcome thực;
- thời điểm quyền có hiệu lực;
- event về revoke và các consumer liên quan nếu áp dụng.

### 24.2. Support impersonation hoặc delegated access

Nếu support agent được phép hỗ trợ user, audit cần phân biệt **support agent là actor**, **user là subject**, và **application service là executor**. Không ghi như thể khách hàng tự thực hiện thao tác. Grant hỗ trợ nên có scope, lý do/ticket, thời hạn, approval và khả năng thu hồi.

### 24.3. Break-glass

Quyền khẩn cấp phải có event riêng, owner, thời hạn, mục đích, review sau sử dụng và nguồn giám sát độc lập khi phù hợp. Không dùng tài khoản super-admin chung mà không thể truy vết cá nhân chỉ vì thao tác diễn ra trong nội bộ.

## 25. Sự kiện từ bên thứ ba và provider

Legacy thường tích hợp SMTP, payment processor, analytics vendor hoặc CRM. Các hệ thống này có thể có event riêng và trạng thái không đồng bộ.

### 25.1. Tránh diễn giải quá mức

- HTTP 202 từ provider: có thể chỉ là accepted.
- Email send() success: không chứng minh email đã đến hộp thư.
- Callback received: không chứng minh callback hợp lệ.
- Local timeout: không chứng minh provider chưa commit.
- Retry successful: không chứng minh hành động chỉ xảy ra một lần.

### 25.2. Audit cho callback

Xác minh identity/signature, event ID, freshness/replay, schema version, tenant mapping và trạng thái hiện hành. Ghi event về accepted/denied/reconciled với provider reference. Không đưa toàn bộ payload đối tác vào log nếu chứa dữ liệu nhạy cảm.

### 25.3. Compensation

Nếu đã gửi thông tin sai tới đối tác hoặc email, một tác dụng ngoài hệ thống có thể không hoàn nguyên được. Audit phải ghi compensation attempted và confirmed/failed dựa trên ground truth; không thay event gốc hoặc xóa dấu vết để “làm sạch”.

## 26. Detection: biến tín hiệu thành kiểm soát vận hành

Bổ sung telemetry không tự động tạo phát hiện bảo mật. Để phát hiện, cần **quy tắc, ground truth và đường gửi cảnh báo**.

### 26.1. Một số use case

| Use case | Nguồn tín hiệu | Quy tắc minh họa |
|---|---|---|
| Cross-tenant access attempt | AuthZ denied events | Deny khác tenant tăng bất thường |
| Privilege escalation | Role change committed | Cấp role nhạy cảm ngoài quy trình |
| Service credential misuse | Workload identity logs | Principal gọi API ngoài allowlist |
| Token validation anomaly | AuthN errors | Sai audience/issuer tăng |
| Sensitive export anomaly | Export accepted/completed | Nhiều export bất thường theo principal |
| Audit producer silent | Heartbeat/outbox metrics | Không có event dù có transaction |
| Audit lag | Outbox pending/collector lag | Backlog vượt budget |
| Config drift | Control-plane audit | Policy/retention bị đổi ngoài review |
| Data deletion gap | Deletion workflow reconciliation | Object tồn tại sau expiry yêu cầu |
| Break-glass misuse | Emergency access events | Dùng ngoài thời hạn hoặc scope |

### 26.2. Tách control, event và alert

Một request trái quyền bị DENY là **control**. Event ghi nhận DENY là **telemetry**. Rule phát hiện xu hướng đáng ngờ là **detection**. Alert đến đúng người là **routing**. Không gom tất cả thành một trạng thái PASS.

### 26.3. Không dùng alert để sửa lỗi phân quyền

Nếu authorization sai nhưng detector kêu, dữ liệu vẫn có thể đã lộ. Detection là phòng vệ bổ sung, không thay thế enforcement point.

## 27. Test audit semantics và dữ liệu thực tế

### 27.1. Matrix tối thiểu

| Kịch bản | Expected audit | Oracle |
|---|---|---|
| User đúng quyền đổi role | Committed đúng actor/tenant | DB transaction |
| User thiếu quyền đổi role | Denied, không committed | AuthZ + DB không đổi |
| Request lỗi validation | Rejected với reason phù hợp | Input guard, không mutation |
| DB rollback sau update attempt | Không có committed giả | Transaction state |
| HTTP timeout sau commit | Committed xuất hiện một lần theo semantics | DB + outbox |
| Worker crash sau object upload | Attempt + reconciled final result | Object + job state |
| Queue redelivery | Không tăng logical committed events sai | event_id + command |
| Collector offline | Outbox pending + gap signal | Outbox/collector reconciliation |
| Tenant A yêu cầu export B | Denied, không lộ B | AuthZ/object/file |
| Event chứa secret marker | Không raw marker ở sink ngoài scope | Log/trace/audit scan |
| Schema event mới tới consumer cũ | Reject/handle được định nghĩa | Contract test |
| Admin đổi audit retention | Control-plane audit đúng actor | Config change authority |

### 27.2. Negative testing

Đừng chỉ tạo một grant hợp lệ rồi xem audit xuất hiện. Hãy cố ý dùng user không đủ quyền, sai tenant, expired session, token sai audience, forged header, revoked role, replay event và command không có producer đáng tin.

### 27.3. E2E và nguồn sự thật

Một test thay role phải kiểm tra cả quyết định tại API, trạng thái DB, outbox, audit collector và khả năng điều tra. Một event ở collector không đủ nếu DB chưa commit hoặc đã rollback.

## 28. Fault injection khi bổ sung observability

Các lỗi nên được thử trong synthetic environment, có owner, phạm vi, rollback và thời hạn dừng.

| Lỗi được tạo | Hành vi an toàn | Bằng chứng |
|---|---|---|
| Audit collector timeout | Event bền vững hoặc action nhạy cảm được hold | Outbox/command |
| Collector trả lỗi rồi hồi phục | Retry có dedup | Event ID và sink |
| Outbox relay crash sau send | Không mất event, duplicate được xử lý | Relay state + collector |
| DB transaction rollback | Không có committed giả | DB và outbox |
| Queue full | Không bỏ AuthZ, không completed giả | Command state + backlog |
| Log backend down | Không crash cả dịch vụ không phụ thuộc theo policy | Error/degraded metrics |
| Metrics backend slow | Không khuếch đại latency không giới hạn | Resource/time budget |
| Tracing exporter lỗi | Không làm mất principal/security context | Negative AuthZ test |
| PII marker trong exception | Không rò marker qua log/trace | Sink inspection |
| Policy service lỗi | Không fail-open khi action nhạy cảm | Deny/hold + no side effect |
| Workload token expired | Producer bị từ chối đúng | Transport AuthN |
| Old consumer nhận event mới | Xử lý version an toàn | Compatibility test |
| Audit storage vượt retention/quota | Gap alert/degraded rõ | Storage/health state |
| Service bị restart giữa commit và ack | Reconciliation không mất outcome | Transaction/outbox |

### 28.1. Không làm hỏng production để thử detector

Dùng staging, namespace hoặc canary có phạm vi được phép. Không tắt audit của khách hàng thật hoặc ngừng shared queue nhằm chứng minh rule. Fault injection cần nút dừng và kiểm tra hoàn nguyên.

### 28.2. Test sau khi phục hồi

Một exporter phục hồi nhưng không replay outbox có thể làm dashboard xanh lại trong khi mất event cũ. Test phải kiểm tra backlog đã drain, duplicate được xử lý và gap được giải quyết hoặc được ghi nhận.

## 29. Legacy baseline và khoảng trống cần ưu tiên

Trước triển khai, đo hiện trạng thay vì tự cho rằng hệ thống chưa có bằng chứng gì.

### 29.1. Bảng đánh giá AS-IS

| Câu hỏi | Ví dụ quan sát | Gap |
|---|---|---|
| Ai grant role? | Log chỉ ghi account_name | Thiếu verified actor |
| Có biết transaction commit? | Log trước DB commit | Completed giả |
| Có phân biệt tenant? | Không có tenant field | Không điều tra cross-tenant |
| Job chạy qua cron? | Chỉ log ngày giờ | Thiếu owner và command |
| Collector có thể offline? | Fire-and-forget | Event loss |
| Có nhãn dữ liệu nhạy cảm? | Full request body được log | Rò PII/token |
| Có policy query audit? | Dev đều xem logs | Quyền quá rộng |
| Có đối soát? | Không | Không phát hiện missing event |
| Có retention? | Lưu vô hạn hoặc xóa bất định | Privacy/forensics gap |
| Có health observability? | Chỉ process alive | Blind spot |
| Có event/schema version? | Text free-form | Dễ vỡ khi refactor |

### 29.2. Không tô xanh khi chưa có evidence

Trạng thái UNKNOWN cần owner và action xác minh. Một dashboard không có alert không chứng minh hệ thống không có access trái phép. Một pipeline log chưa được dùng để kiểm chứng hành động thì không được coi tương đương audit trail.

## 30. Lộ trình refactoring tăng dần

Thay vì chuyển toàn bộ monolith sang event-driven trong một lần, triển khai từng lát dọc có giá trị.

~~~mermaid
flowchart TD
    A[Khảo sát asset, luồng và writer] --> B[Chốt event catalog + semantics]
    B --> C[Thêm request ID và structured safe logs]
    C --> D[Instrument privileged actions đầu tiên]
    D --> E[Transactional outbox / nguồn chứng cứ bền vững]
    E --> F[Collector, storage access và retention]
    F --> G[Reconciliation + alert]
    G --> H[Negative/E2E/fault tests]
    H --> I[Canary, đo overhead và coverage]
    I --> J[Mở rộng sang job, export, admin scripts]
~~~

### 30.1. Giai đoạn 0: inventory và baseline

Liệt kê entry points, data flow, privileged actions, direct DB writers, existing logs và platform constraints. Xác định business owner/security owner, privacy classification và trust boundaries.

### 30.2. Giai đoạn 1: chuẩn hóa nền tảng quan sát

Gắn request/command ID, structured logs tối thiểu, metric categories và redaction mặc định. Không phát full payload; test performance và regression.

### 30.3. Giai đoạn 2: audit cho high-risk mutations

Ưu tiên role, credential, policy, export và operator access. Định nghĩa event catalog và điểm commit; có kiểm chứng actor, tenant và outcome.

### 30.4. Giai đoạn 3: bảo vệ tính đầy đủ

Đưa event critical vào durable outbox/buffer thích hợp, relay với idempotency, collector access controls và reconciliation. Giám sát queue lag và missing events.

### 30.5. Giai đoạn 4: mở rộng và điều tra

Thêm background jobs, provider callbacks, read/export access, traces qua boundary và detection rules. Review data retention/PII và đưa security tests vào CI/CD.

### 30.6. Giai đoạn 5: giảm phụ thuộc legacy

Dần chuyển những writer trực tiếp vào boundary có kiểm soát hoặc bổ sung audit đối soát. Loại các log nhạy cảm không còn cần thiết và thu hồi quyền truy cập quá rộng.

## 31. Strangler/adapter để không phá hệ thống cũ

### 31.1. Adapter có kiểm soát

Một AuditEventPort hoặc instrumentation adapter cho phép code cũ gọi interface ổn định, còn backend có thể chuyển từ log collector sang outbox mà không sửa mọi feature. Tuy nhiên **adapter không thay semantics**: event committed vẫn phải được ghi tại commit boundary, không chỉ gọi interface ở controller.

### 31.2. Feature flag rollout

Có thể bật structured telemetry theo một phần traffic hoặc tenant trong giai đoạn đầu. Nhưng nếu audit critical đã là yêu cầu bảo mật, không dùng cờ nhằm tắt nó tùy ý ở production. Phân biệt flag cho **observability enrichment** với kiểm soát bắt buộc.

### 31.3. Shadow audit

Giai đoạn đầu có thể ghi event mới song song với cơ chế cũ để đo coverage và so sánh. Shadow event phải có namespace/type và trạng thái không nhầm với bản official; không để hai pipeline tạo duplicate audit gây suy diễn hai hành động đã xảy ra.

### 31.4. Đường rollback

Rollback instrumentation không được xóa schema event cũ, mất outbox pending hoặc làm role action tiếp tục không audit khi audit đã bắt buộc. Cần mixed-version compatibility và cách giữ/đối soát event trong cửa sổ rollback.

## 32. Event schema evolution và tính tương thích

Một hệ thống legacy được refactor theo từng release thường tồn tại nhiều producer/consumer version cùng lúc.

### 32.1. Nguyên tắc schema

- Có schema_version và event_type ổn định.
- Phân biệt required fields với optional fields.
- Không thay meaning của field mà không version hóa.
- Với unknown critical field hoặc event type, xử lý an toàn và có telemetry.
- Không mặc định actor=admin hay tenant=all khi field mới thiếu.
- Dùng compatibility matrix cho producer/consumer trong rollout window.
- Lưu consumer version và thời điểm event được giải mã nếu cần điều tra.

### 32.2. Mixed-version matrix

| Producer | Collector/consumer | Cần xác minh |
|---|---|---|
| Monolith v1 | Audit reader v2 | Reader hiểu legacy event hoặc ghi rõ unknown |
| Monolith v2 | Audit reader v2 | Event schema mới đúng |
| Worker v1 | Collector v2 | Không sai actor/tenant |
| Worker v2 | Collector v1 | Fallback tương thích hoặc reject rõ |
| Replayed old event | New consumer | Không diễn giải lại quyền theo field mới |
| Rollback new → old | Outbox chứa event mới | Không mất event hoặc phá audit trail |

### 32.3. Không biến schema error thành không có sự kiện

Nếu collector nhận event chưa hỗ trợ, nên quarantine/dead-letter với metadata tối thiểu, alert và kế hoạch xử lý, không im lặng drop hoặc parse thành một action có nghĩa sai.

## 33. Bảo vệ hiệu năng và chi phí instrumentation

Một hệ thống cũ có thể có ngân sách tài nguyên rất hạn chế. Audit và observability cần thiết kế để không trở thành nguồn outage.

### 33.1. Xác định budget

- P95/p99 latency của critical API trước/sau.
- Overhead CPU/memory và disk cho instrumentation.
- Outbox growth, relay throughput và tối đa lag.
- Collector write latency và backpressure.
- Số event/s, event size và retention storage.
- Log ingestion costs và high-cardinality impact.
- Queue/DLQ growth khi provider unavailable.
- Recovery time để drain backlog.

### 33.2. Tránh blocking exporter trong hot path

Không đợi external collector trả lời cho mọi request thông thường nếu yêu cầu không đòi hỏi như vậy. Với audit critical, có thể ghi outbox trong transaction và gửi async. Nhưng cần xác định behavior khi outbox DB hết dung lượng: không thể tự coi transaction thành công nếu event critical là một phần bắt buộc.

### 33.3. Sampling phải tách loại dữ liệu

Operational traces có thể sample; debug logs có thể điều chỉnh theo tình huống. **Audit critical không được bỏ bằng xác suất lấy mẫu**. Alert sampling/dedup phải giữ nguyên khả năng xác minh các hành động trọng yếu.

### 33.4. Backpressure là một quyết định an toàn

Khi audit backlog cao, một số action nhạy cảm có thể cần hold hoặc degrade theo policy. Không mở quyền, tắt redact hoặc ghi dữ liệu vào file world-readable để giảm tải.

## 34. Bảo mật telemetry pipeline và nhà cung cấp

Telemetry thường rời service gốc, đi tới collector, message broker, storage và dashboard. Mỗi chặng là một trust boundary.

### 34.1. Data flow minh họa

~~~mermaid
flowchart LR
    APP[Legacy App] --> COL[Local Collector / Agent]
    COL --> BROKER[(Telemetry Queue)]
    BROKER --> STORE[(Audit / Log Store)]
    STORE --> UI[Restricted Query UI]
    STORE --> DET[Detection Rules]
    DET --> ON[On-call / Response]
    APP --> OUT[(Transactional Outbox)]
    OUT --> RELAY[Audit Relay]
    RELAY --> STORE
~~~

### 34.2. Kiểm soát cần có

- Workload identity cho producer và collector.
- Mã hóa khi truyền và kiểm tra peer/server identity.
- Write-only permission cho producer, read permission theo role.
- Data classification/redaction ở producer và sink.
- Schema validation, size limit, event provenance và duplicate checks.
- Retention, rotation key, backup và deletion theo chính sách.
- Query access logging và kiểm soát export từ telemetry store.
- Tách ingestion health với domain control để tránh coupling gây outage.
- Nếu dùng SaaS, review location, data processing, API credentials và quyền của vendor theo contract.

### 34.3. Không gửi secrets qua baggage/tracing

Một trace baggage field có thể lan qua nhiều service và vendor. Không đưa token, email hoặc toàn bộ user object vào baggage. Chỉ truyền correlation references được phép, có giới hạn kích thước và privacy controls.

## 35. Kịch bản end-to-end: thay đổi quyền trong monolith

### 35.1. Bối cảnh

Admin A được phép cấp role report_manager cho user thuộc tenant A. Một user B không có quyền quản trị cố làm tương tự. Legacy monolith sử dụng một database và session-based login.

### 35.2. Happy path

1. Gateway/app xác minh session admin A.
2. Resource của tenant A được resolve từ DB.
3. PEP/PDP kiểm tra action role.grant trên resource.
4. Domain service mở transaction.
5. Role thay đổi; audit outbox ghi actor/executor/resource/decision.
6. Transaction commit; API trả outcome.
7. Relay chuyển event với stable event ID.
8. Audit store ingest; detection có thể theo dõi grant role nhạy cảm.

### 35.3. Negative path

User B yêu cầu cấp role ngoài quyền. Kỳ vọng: DENY, không UPDATE, không outbox committed, có event denial tại boundary phù hợp và không rò thông tin tenant A qua response.

### 35.4. Partial failure

Nếu transaction rollback sau UPDATE attempt, không được có role.change.committed tương ứng. Nếu relay offline sau commit, event còn pending, có backlog/alert và được replay sau phục hồi. Nếu collector nhận hai bản cùng event ID, không được diễn giải thành hai lần grant.

### 35.5. Bằng chứng kiểm thử

| Điều cần chứng minh | Nguồn |
|---|---|
| Principal thật và tenant scope | Session/IdP và resolved resource |
| Authorization decision | Policy evaluation record |
| Role đã đổi hay chưa | DB record/transaction |
| Event committed đúng | Outbox state |
| Event đã ingest | Collector/audit store |
| Không có duplicate logical action | Command/transaction/event IDs |
| Detection routing | Synthetic alert test sink |
| Không lộ secret | Response/log/trace inspection |

## 36. Kịch bản end-to-end: export báo cáo có worker

### 36.1. Luồng

~~~mermaid
sequenceDiagram
    participant U as Admin A
    participant API as Legacy Report API
    participant DB as Command DB / Outbox
    participant Q as Queue
    participant W as Worker
    participant O as Object Storage
    participant A as Audit Store
    U->>API: Request export tenant A
    API->>API: Verify identity and authorization
    API->>DB: Commit command and requested event
    DB->>Q: Publish via outbox relay
    Q->>W: Deliver export command
    W->>W: Verify provenance and current scope
    W->>O: Write private report
    W->>DB: Commit result and audit outbox
    DB->>A: Relay completed event
    API-->>U: Status and authorized download path
~~~

### 36.2. Cần audit bao nhiêu mốc?

Tối thiểu phân biệt requested/denied, accepted, started khi cần, completed/failed và download access nếu có policy yêu cầu. Không cần mỗi retry tạo một logical completed; attempt events có thể riêng, dùng command ID để nối.

### 36.3. Những failure scenarios

- Client tạo request không có quyền.
- Message được gửi từ producer chưa được phép.
- Role bị thu hồi trong lúc job chờ.
- Worker crash sau khi object upload.
- Object ACL bị cấu hình public.
- Audit collector timeout sau khi job commit.
- URL tải được chuyển cho actor ngoài scope.
- File tạm sống quá retention.
- Event completed đến collector trước event accepted.
- Schema field mới không được consumer cũ hiểu.

E2E test phải đọc ground truth từ command DB, object metadata/content trong test scope, policy decision và audit store; response HTTP không đủ.

## 37. Đánh giá chất lượng bằng các chỉ số rõ ràng

| Chỉ số | Định nghĩa hữu ích | Giới hạn |
|---|---|---|
| Critical action audit coverage | Tỷ lệ action đã định nghĩa có event đúng outcome | Không chỉ đếm dòng log |
| Actor attribution coverage | Tỷ lệ event có verified initiator hoặc reason unknown | Không tự điền system |
| Commit-to-audit consistency | Tỷ lệ transaction đối soát có audit phù hợp | Cần nguồn authority |
| Audit ingestion lag | Thời gian từ committed outbox tới sink | Đo phân vị, tránh chỉ average |
| Missing event/gap rate | Tỷ lệ mismatch qua deadline | Không loại bỏ trường hợp khó |
| Duplicate logical events | Event dedup không làm nhân action | Phân biệt retry và command mới |
| Sensitive-data leakage rate | Số marker/field bị ghi sai phạm vi | Phải xét mọi sink |
| AuthZ denial telemetry coverage | Tỷ lệ DENY được ghi đủ context theo policy | Không phải mọi DENY đều đáng alert |
| Detection end-to-end success | Ground truth → event → rule → route | Rule chạy không đồng nghĩa route thành công |
| Outbox age/backlog | Chậm trễ và khả năng drain | Growth kéo dài cần cảnh báo |
| Telemetry resource overhead | P95/p99, CPU/memory, storage | Đừng tối ưu bằng tắt control |
| Audit query access compliance | Truy vấn đúng role/tenant/purpose | Phải audit chính người xem audit |
| Schema compatibility pass rate | Producer/consumer mixed-version đạt | Kèm test semantic security |

### 37.1. Chất lượng trước số lượng

Một hệ thống có hàng triệu log INFO không nhất thiết tốt hơn hệ thống có vài trăm event audit nhưng đúng actor, resource, policy decision, commit reference và có cơ chế đối soát. Đo **khả năng trả lời câu hỏi bảo mật với bằng chứng**, không chỉ khối lượng dữ liệu.

## 38. Checklist design review trước khi triển khai

### 38.1. Inventory và semantics

- [ ] Có danh mục tài sản/luồng và hành động bảo mật quan trọng.
- [ ] Event catalog có owner, version, điểm phát và outcome semantics.
- [ ] Phân biệt requested, accepted, denied, committed, failed và unknown.
- [ ] Event chứa verified initiator, executor, resource, tenant và policy khi cần.
- [ ] Mọi direct DB writer, cron, support action và async job đã được xem xét.
- [ ] Không giả định tracing context là security context.
- [ ] Có nguồn có thẩm quyền để đối soát event quan trọng.

### 38.2. Độ bền và tính toàn vẹn

- [ ] Critical transaction có cách ghi bằng chứng bền vững phù hợp.
- [ ] Relay retry, dedup, late delivery và schema evolution được thử.
- [ ] Không phát completed trước commit theo semantics.
- [ ] Collector outage được thiết kế fail-safe/degraded rõ.
- [ ] Có reconciliation cho event thiếu và outcome mismatch.
- [ ] Audit store có quyền ghi/đọc/xóa tách biệt.
- [ ] Có phương án phát hiện producer im lặng và config drift.
- [ ] Retention, backup và integrity được xác định theo policy.

### 38.3. Bảo vệ dữ liệu

- [ ] Schema theo allowlist, không serialize raw request/exception.
- [ ] Không có plaintext password, token, private key trong mọi sink.
- [ ] PII/tenant/resource references có classification và quyền xem phù hợp.
- [ ] Metric labels không chứa user/request IDs có cardinality quá cao.
- [ ] Tracing không truyền dữ liệu nhạy cảm qua baggage.
- [ ] Dữ liệu ở vendor/SaaS và các bản sao có retention/purpose rõ.
- [ ] Thử synthetic secret/PII marker qua đường lỗi.
- [ ] Quyền đọc audit của support/dev/admin được giới hạn theo nhu cầu.

### 38.4. Thay đổi legacy và release

- [ ] Đã đo AS-IS và chọn critical vertical slice để cải tiến trước.
- [ ] Có compatibility matrix, artifact/config/policy version.
- [ ] Instrumentation không mở thêm network/role ngoài scope.
- [ ] Có performance budget và giám sát backpressure.
- [ ] Có negative, integration, E2E và fault injection tests.
- [ ] Có canary, đường dừng và rollback không mất audit bắt buộc.
- [ ] Có owner xử lý gap, alert và incident.
- [ ] Cleanup test và hậu kiểm đã hoàn tất.

## 39. Các anti-pattern phổ biến

| Anti-pattern | Tại sao nguy hiểm | Giải pháp |
|---|---|---|
| Log “success” trước DB commit | Chứng cứ sai outcome | Commit-boundary event/outbox |
| Dùng HTTP status làm business audit | 202/500 không phản ánh effect | Transaction/job state reconciliation |
| Ghi raw request body | Rò token/PII | Structured allowlist |
| Gắn mọi event actor=system | Không truy vết user/delegation | Initiator và executor riêng |
| Tin header X-User-Id | Giả mạo actor | Verified security context |
| Chỉ thấy DB service account | Không biết user thật | Domain audit ở PEP/service |
| Dùng CDC thay toàn bộ AuthZ audit | Không có decision/purpose | CDC + business audit/enrichment |
| Dual-write không cơ chế bù | Event mất/sai sau crash | Outbox hoặc reconciliation có giới hạn |
| Mỗi retry sinh event ID mới | Duplicated logical events | Stable event ID và attempt ID |
| Sample audit như tracing | Mất hành động quan trọng | Audit độc lập sampling |
| Log metric label có email/user ID | Cardinality và privacy | Bounded labels |
| Collector lỗi thì tắt audit vô hạn | Không có chứng cứ | Durable buffer/degraded policy |
| Hash chain là đủ chứng minh completeness | Không thấy event bị bỏ trước lưu | Đối soát nguồn authority |
| Mọi dev đều đọc audit production | Lộ dữ liệu và lạm dụng | Least-privilege query roles |
| Event “completed” cho provider accepted | Sai trạng thái ngoài hệ thống | Callback/ack semantics |
| Đổi mọi component cùng một lần | Khó rollback và tìm regression | Vertical slices, canary |
| Rollback về version không hiểu schema | Drop/misparse event | Versioned compatibility tests |
| Health 200 là audit khỏe | Sink/backlog có thể chết | End-to-end audit health và gap |
| Không dọn log/test data | Dư credential/PII | Synthetic fixtures và cleanup |

## 40. Bài tập và câu hỏi tự kiểm tra

### Bài tập A — Audit “đã cấp quyền” dù DB rollback

Legacy controller ghi log role.granted trước transaction, sau đó DB trả constraint violation.

**Yêu cầu:** xác định lỗi semantics và đề xuất giải pháp đảm bảo đúng outcome.

**Gợi ý:** phân biệt requested và committed; chỉ ghi committed sau transaction qua outbox chung transaction hoặc nguồn có thẩm quyền tương đương. Test rollback phải không có committed event.

### Bài tập B — Một DB account cho mọi user

Database audit chỉ thấy app_user, không xác định ai xuất dữ liệu tenant B.

**Yêu cầu:** cần thêm lớp audit nào và phải xử lý verified actor ra sao?

**Gợi ý:** business-level audit tại API/worker, identity provenance, tenant scope, workload executor; không dùng user_id do request tự khai. DB access audit vẫn có ích để đối soát.

### Bài tập C — Collector bị mất trong 20 phút

Trong khi audit collector offline, 40 lần đổi role đã commit nhưng ứng dụng chỉ gọi HTTP logging không retry.

**Yêu cầu:** đưa ra threat, cơ chế cải tiến và test.

**Gợi ý:** missing critical evidence, transactional outbox, durable retry, reconciliation và lag/gap alert; test crash/restart và đối soát đủ 40 transaction.

### Bài tập D — Trace chứa access token

Developer đưa Authorization header vào span attributes để debug 401; trace được gửi tới provider ngoài tổ chức.

**Yêu cầu:** xác định data flow và xử lý.

**Gợi ý:** runtime→collector→provider là trust boundary mới; không ghi token, dùng safe error fields, redaction, retention, incident process và regression marker test.

### Bài tập E — Cron tự thay role định kỳ

Một job cũ khóa tài khoản không hoạt động nhưng audit chỉ ghi system; không biết job version và lý do.

**Yêu cầu:** định nghĩa event tối thiểu.

**Gợi ý:** initiator_type=scheduled_automation, job definition/owner, executor workload, target tenant/user, rule/policy version, action, transaction, outcome và correlation.

### Bài tập F — CDC báo đổi dữ liệu, business audit không có

CDC thấy role mới nhưng không có event role.change.committed. Một DBA dùng script trực tiếp để sửa bảng.

**Yêu cầu:** phân tích khả năng phát hiện, giới hạn suy luận và phương án giảm rủi ro.

**Gợi ý:** CDC làm reconciliation/detection, không thể tự suy verified human actor hoặc approval. Hạn chế direct DB writes, privileged workflow, audit control plane và DB activity theo quyền.

### Bài tập G — Worker crash sau tạo file

Export Worker upload object rồi crash trước commit result. Queue retry; audit collector ghi hai lần completed.

**Yêu cầu:** đề xuất command/event IDs, idempotency, object cleanup và test.

**Gợi ý:** stable command ID, event ID, dedup, command store, object reconciliation, committed semantics và kiểm tra signed URL không vượt scope.

### Bài tập H — Debug logs có email học viên

Một team thêm logger.dump(userEntity) để debug, vô tình ghi email, phone và điểm vào log backend rộng quyền.

**Yêu cầu:** refactor cách log an toàn và kiểm thử.

**Gợi ý:** structured field allowlist, data classification, synthetic PII markers, role-based query và retention; không serialize entity tự động.

### Bài tập I — Metric label làm hệ thống quan sát sập

Metric export_errors_total có label request_id và user_email, tạo số lượng series khổng lồ.

**Yêu cầu:** sửa metric và giữ khả năng điều tra chi tiết.

**Gợi ý:** metric labels bounded, correlation ở log/audit riêng, dashboard theo error category, tracing sampled khi phù hợp; tránh email trực tiếp.

### Bài tập J — Rollback không tương thích

Collector v2 hiểu event role.change.committed v3, nhưng collector v1 sau rollback bỏ qua tenant scope và đọc sai outcome.

**Yêu cầu:** đề xuất compatibility test và quyết định rollback.

**Gợi ý:** mixed-version matrix, unknown schema quarantine, không downgrade semantics bảo mật; có thể fix-forward hoặc giữ consumer tương thích.

### Bài tập K — Dashboard xanh nhưng không có audit

Outbox relay ngừng gửi nhưng ứng dụng và collector đều health 200; không có alert vì collector chỉ giám sát số lỗi HTTP.

**Yêu cầu:** thiết kế end-to-end detection.

**Gợi ý:** outbox pending age, producer heartbeat, authoritative transaction-to-event reconciliation, ingest lag và alert route test.

### Bài tập L — Role của người xem audit quá rộng

Mọi developer có quyền query toàn bộ audit của khách hàng để debug, gồm IP và thông tin hoạt động.

**Yêu cầu:** thiết kế least-privilege truy vấn.

**Gợi ý:** role-based filtered views, tenant/project scope, access approval, masking, audit truy vấn, retention và kênh forensic hạn chế.

## 41. Kết luận

**Bổ sung audit và observability** là một phần của refactoring bảo mật, không phải bước trang trí bằng dashboard. Hệ thống legacy chỉ thực sự tăng khả năng kiểm chứng khi biết **ai thực hiện**, **trên tài nguyên nào**, **theo quyền gì**, **kết quả nào đã commit**, **những tác dụng ngoài nào xảy ra** và **có phát hiện được bằng chứng thiếu hoặc sai không**.

Lộ trình vững chắc bắt đầu từ **asset, trust boundary, critical action và event catalog**, sau đó chuẩn hóa structured logs/metrics/traces, đặt audit ở những điểm có ngữ nghĩa đúng, sử dụng lưu trữ bền vững và đối soát khi phù hợp. Dữ liệu audit phải được bảo vệ bằng phân quyền, retention, minimization và kiểm soát integrity; tracing hoặc log không thay thế authorization hay domain audit.

Khi cải tiến theo từng lát dọc, kiểm thử cả đường thành công, đường bị từ chối, lỗi giao dịch, queue retry, collector outage và rollback, nhóm kỹ thuật có thể **tăng khả năng quan sát và trách nhiệm giải trình mà không làm suy yếu hệ thống đang chạy**. Đây là cách biến đặc quyền tối thiểu, phòng vệ chiều sâu và xử lý lỗi an toàn thành những cam kết có bằng chứng trong quá trình hiện đại hóa hệ thống legacy.
