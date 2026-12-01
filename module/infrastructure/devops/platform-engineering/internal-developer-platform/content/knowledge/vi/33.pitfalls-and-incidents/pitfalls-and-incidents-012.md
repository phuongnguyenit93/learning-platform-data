# Chẩn đoán theo yêu cầu, danh tính, công việc và trạng thái nhà cung cấp

## 1. Vì sao cần chẩn đoán theo nhiều lớp?

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). Một hành động tưởng như đơn giản, chẳng hạn tạo service mới, có thể đi qua portal, API, identity provider, policy engine, workflow orchestrator, source control, CI/CD, IaC, cloud/Kubernetes, secret manager và service catalog.

Khi hành động thất bại, thông báo trên giao diện thường chỉ là triệu chứng cuối cùng. Lỗi có thể xuất phát từ request sai, actor không có quyền, workflow bị kẹt hoặc provider không thực hiện đúng. Nếu chỉ retry toàn bộ task, hệ thống có thể tạo repository/resource trùng, lặp approval, cấp credential nhiều lần hoặc làm trạng thái catalog lệch khỏi thực tế.

Bài này sử dụng bốn trục chẩn đoán:

1. **Request — Yêu cầu:** người dùng yêu cầu điều gì, với input, target, environment và approval nào?
2. **Identity — Danh tính:** ai khởi tạo, token/identity nào được dùng, quyền được đánh giá ở đâu?
3. **Workflow — Công việc:** operation đang ở bước nào, state có bền vững không, retry/idempotency/compensation ra sao?
4. **Provider — Nhà cung cấp:** hệ thống downstream có nhận request, tạo resource, throttling, timeout hoặc trả trạng thái nào?

Mục tiêu là xác định lớp gây lỗi, chứng minh bằng evidence, khôi phục an toàn và cập nhật dữ liệu/trạng thái sau khi xử lý. Chẩn đoán phải bảo vệ production, credential và dữ liệu của các team khác.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân loại sự cố IDP theo request, identity, workflow và provider.
- Thu thập operation ID, correlation ID, audit, event và provider references.
- Phân biệt lỗi đầu vào, lỗi xác thực, lỗi phân quyền và lỗi downstream.
- Chẩn đoán workflow stuck, duplicate, partial failure và state drift.
- Kiểm tra provider API, quota, rate limit, health và resource state thực tế.
- Quyết định khi nào retry, reconcile, compensate, cancel hoặc escalate.
- Sử dụng runbook và incident communication có kiểm soát.
- Rút kinh nghiệm và giảm khả năng tái diễn.

## 2. Mô hình bốn lớp để triage

### 2.1. Request

Request là ý định có cấu trúc của người dùng hoặc automation. Cần biết actor muốn tạo/thay đổi/xóa resource nào, trong account/project/environment nào, theo template/policy/version nào và có approval nào.

Các lỗi thường gặp:

- Input thiếu hoặc sai định dạng.
- Template version không còn được hỗ trợ.
- Owner/team hoặc environment không hợp lệ.
- Target resource không tồn tại.
- Request trùng hoặc idempotency key bị dùng sai.
- Policy yêu cầu approval nhưng request chưa có.

### 2.2. Identity

Identity trả lời ai đang yêu cầu và request được thực thi dưới quyền nào. Phải phân biệt requester identity, platform service identity, connector identity và workload identity.

Các lỗi thường gặp:

- Token hết hạn, sai issuer/audience hoặc signature.
- Group/team mapping stale.
- Requester không có quyền trên target.
- Backend dùng sai service account.
- Connector credential hết hạn hoặc thiếu scope.
- Quyền bị thu hồi nhưng cache chưa cập nhật.

### 2.3. Workflow

Workflow điều phối nhiều bước và giữ trạng thái operation. Cần xác định step nào đã chạy, side effect nào đã xảy ra và bước tiếp theo là gì.

Các lỗi thường gặp:

- Operation không rời trạng thái accepted/queued.
- Worker crash hoặc lease hết hạn.
- Retry tạo duplicate side effect.
- Callback/webhook không tới.
- Workflow state và provider state không đồng nhất.
- Compensation không chạy hoặc cleanup chưa hoàn tất.

### 2.4. Provider

Provider là hệ thống thực thi hoặc system of record downstream như SCM, CI/CD, cloud API, Kubernetes, IAM, secret manager, PKI hay observability platform.

Các lỗi thường gặp:

- Provider outage hoặc API latency.
- HTTP 429/quota exhaustion.
- 401/403 do credential hoặc permission.
- 404 do sai account/region/namespace/resource reference.
- Provider nhận request nhưng response timeout.
- Resource được tạo một phần hoặc drift khỏi desired state.

### 2.5. Sơ đồ triage

~~~mermaid
flowchart TD
    A[Developer reports failure] --> B[Capture operation and correlation IDs]
    B --> C{Request valid and approved?}
    C -- No --> R[Correct request or approval]
    C -- Yes --> D{Actor and execution identity authorized?}
    D -- No --> I[Resolve identity or permission]
    D -- Yes --> E{Workflow state progressing?}
    E -- No --> W[Inspect worker, queue, state and retries]
    E -- Yes --> F{Provider accepted and actual state correct?}
    F -- No --> P[Inspect provider API, quota and resource state]
    F -- Yes --> G[Reconcile catalog and verify outcome]
    R --> H[Verify and close]
    I --> H
    W --> H
    P --> H
    G --> H
~~~

Đây là thứ tự điều tra gợi ý, không phải quy tắc tuyệt đối. Nếu có dấu hiệu security incident, resource deletion ngoài ý muốn hoặc credential exposure, ưu tiên containment và quy trình incident response của tổ chức.

## 3. Quy trình phản ứng ban đầu

### 3.1. Xác nhận impact

Trước khi sửa, xác định:

- Một developer hay nhiều team bị ảnh hưởng?
- Một operation hay toàn bộ workflow type?
- Một provider/account/region hay nhiều nơi?
- Chỉ portal/UI lỗi hay API và automation cũng lỗi?
- Có ảnh hưởng production workload không?
- Có resource/credential bị tạo, sửa hoặc xóa ngoài ý muốn không?
- Có dấu hiệu unauthorized access hoặc secret exposure không?

Không suy severity chỉ từ nội dung thông báo lỗi. Cùng một lỗi 403 có thể chỉ ảnh hưởng một request hoặc chặn toàn bộ production deployment.

### 3.2. Ghi nhận incident context

Thu thập tối thiểu:

- Thời điểm bắt đầu và timezone.
- Người báo cáo/team/service/environment.
- Action và target resource.
- Operation ID và correlation/trace ID.
- Request ID của portal/API.
- Template/workflow/plugin version.
- Error code/message đã redact.
- Provider/account/region/namespace liên quan.
- Các thay đổi gần đây.

Không yêu cầu developer gửi access token, secret value, private key hoặc file cấu hình chứa credential.

### 3.3. Xác định phạm vi

So sánh một request thất bại với:

- Request tương tự đã thành công gần thời điểm đó.
- Request cùng team nhưng target khác.
- Request team khác dùng cùng provider.
- Request cùng provider nhưng action khác.
- Workflow khác không phụ thuộc thành phần nghi ngờ.

So sánh giúp phân biệt lỗi theo actor, target, workflow type hay provider.

### 3.4. Bảo toàn bằng chứng

- Giữ operation/audit/event references.
- Export log/trace đã redact.
- Ghi provider request IDs.
- Chụp snapshot trạng thái resource nếu cần.
- Không xóa operation hoặc resource trước khi xác định side effects.
- Ghi mọi thao tác remediation.

### 3.5. Tránh retry mù

Trước khi retry, trả lời:

1. Request đã được provider nhận chưa?
2. Side effect đã xảy ra chưa?
3. Operation có idempotency key không?
4. State hiện tại đã được reconcile chưa?
5. Retry có thể tạo duplicate hoặc xóa dữ liệu không?

Nếu chưa biết, ưu tiên đọc trạng thái và reconcile. Không chạy lại thao tác destructive chỉ vì UI báo timeout.

## 4. Evidence chain và correlation

Chẩn đoán đáng tin cần nối request từ portal tới provider và quay lại catalog.

### 4.1. Các ID cần phân biệt

| ID | Mục đích |
| --- | --- |
| Request ID | Một lần gọi HTTP/API |
| Operation ID | Một workflow/lifecycle operation bền vững |
| Correlation ID | Nối nhiều request/step thuộc cùng một hành trình |
| Trace ID | Nối spans trong distributed tracing |
| Event ID | Nhận diện một event cụ thể |
| Provider request ID | Tra cứu request trong hệ thống downstream |
| Resource ID | Nhận diện resource thực tế |
| Idempotency key | Nhận diện request logic lặp |

Không giả định các ID này giống nhau. Một operation có thể phát sinh nhiều request, event và provider request IDs.

### 4.2. Evidence chain

~~~mermaid
flowchart LR
    U[User action] --> Q[Request/API]
    Q --> A[Auth and policy decision]
    A --> O[Operation/workflow]
    O --> S[Step and connector]
    S --> P[Provider request]
    P --> R[Actual resource state]
    R --> C[Catalog/status projection]
~~~

### 4.3. Trường cần có trong log/trace

- Timestamp UTC và event time.
- Request/operation/correlation/trace ID.
- Actor identity reference.
- Service/team/environment.
- Workflow type/version và step.
- Plugin/connector name/version.
- Provider name/account/region.
- Result/status/error code.
- Retry count và idempotency reference.
- Resource reference.

Ghi actor/reference đủ để truy vết nhưng không ghi raw token hoặc secret.

### 4.4. Log, metric, trace và audit khác nhau

- **Logs:** sự kiện chi tiết, thông điệp và lỗi theo thời gian.
- **Metrics:** xu hướng, tỷ lệ, latency, queue age và saturation.
- **Traces:** đường đi của request qua các thành phần.
- **Audit:** ai đã làm gì, trên target nào, theo policy/approval nào và kết quả ra sao.

Audit cần integrity và retention theo policy. Không dùng log debug thay cho audit trail.

### 4.5. Khi thiếu correlation ID

Tạm nối bằng timestamp, actor pseudonym, target, request path và provider request ID. Ghi rõ độ tin cậy của phép nối; tránh kết luận chắc chắn nếu có nhiều operation cùng thời điểm. Sau incident, bổ sung correlation propagation vào connector hoặc workflow.

## 5. Chẩn đoán lớp request

### 5.1. Đọc request như một hợp đồng

Kiểm tra:

- Action/type.
- Actor/requester reference.
- Target resource và namespace.
- Owner/team.
- Environment/account/region.
- Template/module version.
- Input parameters.
- Policy/approval reference.
- Idempotency key.
- Requested timestamp.

Đối chiếu request với schema/API version và golden path hiện hành.

### 5.2. Validation failure

Triệu chứng:

- API trả 400/422.
- Scaffolder task dừng ở bước validate.
- Field bị đánh dấu invalid.
- Policy evaluation không chạy vì input chưa hợp lệ.

Chẩn đoán:

1. Lấy sanitized request payload.
2. Kiểm schema version và required fields.
3. Kiểm enum, format, length và naming rules.
4. Kiểm reference tới owner/template/environment.
5. So sánh với request thành công cùng version.
6. Xác định lỗi ở client validation hay server validation.

Khắc phục:

- Sửa input hoặc template parameter mapping.
- Cập nhật docs/error message.
- Không bỏ validation để làm request chạy qua.

### 5.3. Stale template hoặc unsupported version

Triệu chứng:

- Template không tìm thấy.
- Action không tồn tại.
- Generated repository thiếu file hoặc cấu hình lỗi.
- Backend không hỗ trợ API/action version.

Kiểm tra template ID/version, plugin/action version, source location và compatibility matrix. Nếu template bị deprecate, dùng version được hỗ trợ hoặc chạy migration theo quy trình.

### 5.4. Target/environment mismatch

Triệu chứng:

- Resource được tạo sai account/region/namespace.
- Policy từ chối vì environment không hợp lệ.
- Developer thấy resource ở portal nhưng không thấy trong console dự kiến.

Kiểm tra target reference xuyên request, workflow input, connector configuration và provider response. Đừng suy ra target chỉ từ display name.

### 5.5. Approval chưa hoàn tất

Triệu chứng:

- Operation ở waiting_approval.
- Request đã được nhận nhưng chưa provision.
- Developer nghĩ workflow bị treo.

Kiểm approval policy, approver group, expiry, pending task và notification delivery. Nếu approval bị từ chối hoặc hết hạn, không sửa state thủ công để ép chạy; tạo request mới theo policy nếu cần.

### 5.6. Duplicate request

Triệu chứng:

- Nhiều operation cho cùng một intent.
- Repository/resource trùng.
- Developer bấm submit nhiều lần do UI chậm.

Kiểm idempotency key, request fingerprint, client retry và server deduplication. Đối chiếu side effects trước khi xóa duplicate; resource có thể đã được tham chiếu bởi workload khác.

## 6. Chẩn đoán lớp identity

Identity failure cần phân biệt authentication, authorization, identity mapping và execution identity.

### 6.1. Bốn loại identity

1. **Requester identity:** người hoặc automation khởi tạo request.
2. **Platform service identity:** service account chạy control plane/workflow.
3. **Connector/provider identity:** credential dùng gọi SCM, cloud, CI/CD hoặc API downstream.
4. **Workload identity:** identity của ứng dụng đang chạy.

Không thay thế loại này bằng loại khác để “sửa nhanh”. Ví dụ cấp cloud admin cho requester hoặc dùng workload identity của service để chạy platform workflow có thể tạo privilege escalation.

### 6.2. Authentication failure

Các dấu hiệu:

- 401 Unauthorized.
- Invalid issuer/audience/signature.
- Token expired/not yet valid.
- OIDC callback/session failure.
- mTLS certificate expired hoặc trust chain không hợp lệ.

Kiểm:

- Issuer và audience.
- Clock skew.
- Token expiry và key rotation.
- Redirect/callback configuration.
- Certificate chain và trust store.
- Identity provider health.

Không yêu cầu user gửi token thô. Dùng token metadata an toàn hoặc identity provider logs.

### 6.3. Authorization failure

403 thường cho biết caller đã được xác thực nhưng không được phép thực hiện action. Tuy nhiên, provider có thể dùng 403 cho nhiều lý do khác nhau.

Kiểm:

- Subject/actor.
- Group/team membership.
- Resource owner.
- Action và environment.
- Role/policy version.
- Approval state.
- Provider-side IAM policy.
- Permission cache/propagation delay.

Không giải quyết 403 bằng cách cấp admin rộng. Xác định đúng permission tối thiểu cần có.

### 6.4. Group/owner mapping stale

Triệu chứng:

- User vừa được thêm vào team nhưng portal vẫn deny.
- Catalog hiển thị owner cũ.
- User đã rời team nhưng vẫn có quyền.
- Nested group mapping không đúng.

Kiểm nguồn directory, sync interval, group resolver, catalog entity và authorization cache. Sau khi sync, kiểm cả positive lẫn negative access để tránh quyền cũ còn hiệu lực.

### 6.5. Connector credential failure

Triệu chứng:

- Requester có quyền nhưng SCM/cloud API trả 401/403.
- Nhiều workflow cùng provider thất bại.
- Credential rotation gần đây.

Kiểm service identity, token audience/scope, secret reference/version, expiry, rotation và provider audit. Thử credential qua quy trình kiểm soát, không copy secret vào terminal output hoặc chat.

### 6.6. Confused deputy và privilege escalation

Nếu backend dùng credential quyền rộng, kẻ gọi API có thể khiến platform thực hiện action vượt quyền của mình. Kiểm:

- Actor context có được propagate không?
- Authorization có kiểm tra target/action/environment không?
- Connector có scope theo team/account/resource không?
- Plugin có thể gọi admin endpoint không?
- Input có thể thay đổi owner/target ngoài quyền không?

### 6.7. Break-glass identity

Break-glass chỉ dùng theo quy trình emergency:

- Lý do và incident ID.
- Approver hoặc dual control nếu policy yêu cầu.
- Thời hạn ngắn.
- Scope cụ thể.
- Audit đầy đủ.
- Revoke/rotate sau sử dụng.

Không dùng break-glass làm credential vận hành thường xuyên.

## 7. Chẩn đoán lớp workflow

Workflow cần được xem như state machine bền vững. Trước khi can thiệp, xác định state hiện tại, side effects và quyền sở hữu operation.

### 7.1. State model

Ví dụ:

accepted → validating → waiting_approval → queued → running → succeeded

Các trạng thái kết thúc hoặc cần xử lý:

rejected, failed, cancelled, partial, reconciling, timed_out.

Tên state thực tế tùy engine; điều quan trọng là state transitions được định nghĩa và không suy diễn từ UI.

### 7.2. Operation stuck

Triệu chứng:

- Operation ở queued/running quá lâu.
- Không có log step mới.
- Queue age tăng.
- Worker không nhận task.

Kiểm:

- Queue depth và consumer count.
- Worker health, leases và heartbeat.
- Concurrency limits.
- Dead-letter queue.
- Scheduler/lock state.
- Dependency outage.
- Workflow version.

Không xóa operation record để giải phóng queue. Tìm nguyên nhân worker/lease trước.

### 7.3. Step timeout

Phân biệt:

- Timeout trước khi request tới provider.
- Timeout khi provider đang xử lý.
- Provider đã thực hiện nhưng response không về.
- Client timeout nhưng workflow vẫn tiếp tục.

Lấy provider request ID và kiểm trạng thái resource thực tế trước khi retry.

### 7.4. Retry storm

Triệu chứng:

- Tăng đột biến request tới provider.
- HTTP 429/5xx.
- Queue backlog và workflow duration tăng.
- Nhiều operation retry cùng một connector.

Kiểm retry policy, exponential backoff, jitter, retry budget, circuit breaker và provider Retry-After. Tạm giảm concurrency hoặc pause loại workflow theo runbook; không xóa queue tùy tiện.

### 7.5. Duplicate side effects

Nguyên nhân:

- Thiếu idempotency.
- Retry sau timeout không kiểm tra provider state.
- Event duplicate.
- Worker lease/lock không được xử lý đúng.
- Client gửi request nhiều lần.

Đối chiếu idempotency key, operation ID, provider resource IDs và event IDs. Xác định resource nào canonical và có consumer nào đã tham chiếu trước khi cleanup.

### 7.6. Partial failure

Ví dụ repository tạo thành công, nhưng namespace provision thất bại. Workflow phải ghi rõ:

- Step đã hoàn thành.
- Step thất bại.
- Side effect tồn tại.
- Compensation nào đã thử.
- Resource còn lại.
- Next action và owner.

Không hiển thị failed như thể không có side effect nào xảy ra.

### 7.7. Compensation và rollback

Compensation là hành động bù để xử lý side effect đã xảy ra; không phải lúc nào cũng đảo ngược được trạng thái trước đó. Trước khi chạy:

- Xác định tài nguyên đã được dùng chưa.
- Kiểm dependency/shared ownership.
- Kiểm data loss risk.
- Xác định rollback có thể thực hiện hay cần forward recovery.
- Ghi approval và audit nếu destructive.

### 7.8. Workflow version mismatch

Operation có thể được tạo bằng workflow definition cũ nhưng worker đang chạy version mới. Kiểm version pinning, serialized state compatibility, plugin/action versions và migration policy. Không deploy workflow breaking change giữa lúc operation cũ còn chạy nếu chưa có compatibility strategy.

### 7.9. Callback/webhook missing

Kiểm:

- Provider webhook delivery history.
- Signature validation.
- Endpoint reachability.
- Retry/replay behavior.
- Event ID deduplication.
- Consumer lag.
- Dead-letter queue.

Nếu callback mất, reconcile từ provider API thay vì tự đặt state thành succeeded.

## 8. Chẩn đoán lớp provider

Provider là nơi xác minh trạng thái thực tế của action. Workflow status và portal status không thay thế provider resource state.

### 8.1. Phân loại response

| Response/triệu chứng | Hướng kiểm tra |
| --- | --- |
| 400/422 | Payload/schema/provider validation |
| 401 | Credential, issuer, audience, expiry |
| 403 | IAM scope, resource policy, org policy |
| 404 | Account/region/namespace/resource reference |
| 409 | Conflict, duplicate, resource already exists |
| 429 | Quota/rate limit, retry-after |
| 5xx | Provider incident, transient failure |
| Timeout | Unknown outcome; kiểm resource state |

Mapping status code khác nhau theo provider; đọc error code/body đã redact và provider documentation.

### 8.2. Provider health

Kiểm:

- Status page/health endpoint.
- API latency và error rate.
- Regional/zone impact.
- Service quota.
- Maintenance window.
- Network/DNS/TLS connectivity.
- Authentication service health.

Không quy lỗi provider chỉ vì một API call thất bại. So sánh các request khác và provider-side evidence.

### 8.3. Quota và rate limits

Kiểm:

- Account/project/region quota.
- Per-user/per-API rate limit.
- Resource limits.
- Concurrent operation limits.
- Provider Retry-After.
- Usage burst gần đây.

Khắc phục có thể là queue/backoff, giảm concurrency hoặc xin quota qua quy trình. Không retry nhanh hơn khi provider đang throttling.

### 8.4. Resource state thực tế

Tra cứu bằng provider reference:

- Resource có tồn tại không?
- Đang ở state nào?
- Có owner/tag/labels đúng không?
- Có drift hoặc partial configuration không?
- Có bị xóa/đổi bởi actor khác không?
- Có dependency/shared consumer không?

Đối chiếu desired state, workflow state và actual state trước khi reconcile.

### 8.5. Provider eventual consistency

Provider có thể nhận create request nhưng resource chưa xuất hiện ngay ở list/query API. Cần biết consistency window, operation status endpoint và retry semantics. Không kết luận resource không tồn tại chỉ vì query ngay lập tức trả 404.

### 8.6. Provider API deprecation/change

Triệu chứng:

- Connector đột ngột trả schema/error mới.
- Một số region/API version thất bại.
- Auth flow thay đổi.

Kiểm release/deprecation notice, connector version, API version và contract tests. Pin/upgrade theo quy trình, không hot patch undocumented behavior mà thiếu regression tests.

### 8.7. Multi-provider failure

Nếu nhiều workflow khác nhau cùng thất bại với một provider, nghi ngờ provider/credential/connector shared. Nếu chỉ một workflow fail, nghi request, permission hoặc workflow definition riêng. Dùng scope comparison để thu hẹp.

## 9. Đối chiếu trạng thái giữa các lớp

Một operation có thể đồng thời có nhiều trạng thái: workflow đang running, provider resource đã tạo, catalog vẫn pending. Cần xác định state nào là authoritative cho từng domain.

### 9.1. Ba trạng thái cần đối chiếu

- **Workflow state:** operation/step đã chạy tới đâu.
- **Provider state:** resource/action thực tế ở downstream.
- **Catalog projection:** thông tin hiển thị cho developer.

### 9.2. Ma trận state mismatch

| Workflow | Provider | Catalog | Diễn giải có thể có |
| --- | --- | --- | --- |
| Running | Absent | Pending | Provider chưa nhận hoặc request đang chờ |
| Running | Created | Pending | Provider thành công, callback/reconcile chưa xong |
| Failed | Created | Failed | Side effect tồn tại sau failure |
| Succeeded | Absent | Ready | State sai, resource bị xóa hoặc verify yếu |
| Succeeded | Created | Stale | Catalog projection chậm |
| Unknown | Created | Unknown | Response timeout, cần reconcile |

Không dùng bảng này thay cho provider-specific semantics; đây là gợi ý đặt câu hỏi.

### 9.3. Reconciliation

Reconciliation so sánh desired state với actual state và cập nhật operation/catalog theo evidence. Cần:

- Resource identity/reference.
- Desired generation/version.
- Provider query.
- Drift policy.
- Conflict handling.
- Audit record.
- Safe retry/repair.

### 9.4. Catalog không phải nguồn trạng thái duy nhất

Catalog có thể cache/project status để hiển thị nhanh. Khi có incident, truy vấn source of truth của provider/workflow. Sau khi xử lý, cập nhật projection và kiểm freshness.

### 9.5. Không sửa trạng thái bằng tay để che lỗi

Đổi catalog entity thành ready hoặc workflow thành succeeded khi chưa có provider evidence sẽ làm mất khả năng điều tra và có thể khiến developer tin resource đã sẵn sàng.

## 10. Decision tree theo triệu chứng

Decision tree giúp người trực xác định bước tiếp theo. Đây là hướng dẫn điều tra, không thay thế policy hoặc runbook chuyên biệt.

### 10.1. API trả 400/422

1. Lấy request ID và sanitized payload.
2. Kiểm schema/API version.
3. Kiểm required fields, type, enum và reference.
4. Kiểm template parameter mapping.
5. Xác minh server-side validation.
6. Sửa input hoặc template; chạy request mới sau khi xác nhận không có side effect.

### 10.2. API trả 401

1. Xác định caller là user, platform service hay connector.
2. Kiểm issuer, audience, expiry, signature và clock skew.
3. Kiểm key rotation/certificate trust.
4. Đối chiếu identity provider và provider audit.
5. Làm mới credential theo quy trình; không cấp quyền rộng để né lỗi.

### 10.3. API trả 403

1. Xác định action và target cụ thể.
2. Kiểm actor/group/owner mapping.
3. Kiểm policy version và approval.
4. Kiểm execution/connector identity.
5. Kiểm provider-side IAM/resource policy.
6. Chỉ cấp đúng permission tối thiểu nếu request hợp lệ.

### 10.4. Operation queued/running quá lâu

1. Kiểm operation age và last state transition.
2. Kiểm queue age/depth và worker health.
3. Kiểm lease, lock, concurrency và dead-letter queue.
4. Kiểm step cuối và dependency.
5. Kiểm provider request/resource state.
6. Reconcile trước khi retry.

### 10.5. Operation failed nhưng resource tồn tại

1. Giữ operation và resource evidence.
2. Kiểm provider state và owner.
3. Kiểm step nào thất bại sau side effect.
4. Kiểm catalog consumer/dependency.
5. Chọn forward recovery hoặc compensation.
6. Chỉ cleanup sau khi xác minh resource không được sử dụng.

### 10.6. Nhiều workflow cùng thất bại

So sánh shared dependencies:

- Một connector/plugin version?
- Một service identity/credential?
- Một provider account/region?
- Một policy release?
- Một workflow engine/queue?
- Một network path/DNS/TLS?

Nếu lỗi tập trung ở một shared dependency, điều tra theo phạm vi rộng hơn một request.

## 11. Ma trận triệu chứng, lớp nghi ngờ và evidence

| Triệu chứng | Lớp nghi ngờ đầu tiên | Evidence cần lấy |
| --- | --- | --- |
| 400/422 ngay khi submit | Request | Sanitized payload, schema, validation error |
| 401 trên mọi action | Identity | Issuer/audience/expiry, IdP logs |
| 403 chỉ với một target | Identity/request | Actor, owner, policy, target |
| 403 với nhiều workflow cùng provider | Provider identity | Connector credential/scope, provider audit |
| Waiting approval lâu | Request/workflow | Approval policy, approver queue, expiry |
| Queued không tiến triển | Workflow | Queue age, worker health, lease |
| Running nhưng không có step log | Workflow | Worker heartbeat, trace, scheduler |
| Timeout không rõ kết quả | Workflow/provider | Provider request ID, actual resource state |
| 429 tăng đột biến | Provider/workflow | Quota, Retry-After, retry rate |
| Resource trùng | Request/workflow | Idempotency key, provider IDs, duplicate events |
| Resource tồn tại nhưng task failed | Workflow/provider | Step history, side effects, provider state |
| Catalog stale | Provider/catalog | Source timestamp, ingestion lag, reconcile |
| Plugin lỗi sau upgrade | Workflow/provider integration | Plugin/core/API versions, compatibility tests |
| Secret marker xuất hiện trong log | Security incident | Log references, task/trace IDs, access audit |

## 12. Khắc phục an toàn: retry, reconcile, compensate, cancel

Chọn hành động theo trạng thái thực tế. Những thao tác này không thể thay thế nhau.

### 12.1. Retry

Chỉ retry khi:

- Lỗi được phân loại là transient hoặc retryable.
- Request có idempotency semantics rõ.
- Provider state đã được kiểm tra hoặc API bảo đảm deduplication.
- Retry budget chưa vượt ngưỡng.
- Không có side effect chưa biết.

Không retry tự động với lỗi validation, authorization, quota kéo dài hoặc destructive operation có outcome chưa rõ.

### 12.2. Reconcile

Dùng khi workflow/provider/catalog có thể lệch trạng thái:

1. Đọc desired state và generation.
2. Tra cứu actual provider state.
3. Xác định resource identity và owner.
4. Kiểm drift/conflict.
5. Chọn update projection, resume operation hoặc repair.
6. Ghi audit và evidence.

Reconcile là lựa chọn ưu tiên khi provider đã nhận request nhưng response/callback bị mất.

### 12.3. Compensate

Dùng khi một phần workflow đã tạo side effect và cần hành động bù. Trước khi chạy, kiểm shared dependencies, resource usage, data retention và approval. Không xóa resource chỉ vì nó được tạo bởi operation đã fail.

### 12.4. Cancel

Cancel ngăn các bước tiếp theo hoặc yêu cầu workflow dừng. Nó không đảm bảo side effects đã xảy ra sẽ tự biến mất. Sau cancel, vẫn cần kiểm provider state và cleanup.

### 12.5. Resume

Resume operation chỉ khi engine hỗ trợ resume semantics và state đã được xác minh. Không sửa database workflow hoặc chuyển state thủ công để vượt qua bước bị lỗi nếu không có quy trình được hỗ trợ.

### 12.6. Disable/contain

Khi có plugin/connector compromise hoặc retry storm:

- Tạm disable extension hoặc workflow theo runbook.
- Revoke credential/identity bị ảnh hưởng.
- Giới hạn egress/concurrency.
- Giữ evidence.
- Đánh giá operation đang chạy và resource hiện hữu.
- Thông báo owner và incident commander.

Containment cần giảm impact mà không phá trạng thái cần phục hồi.

## 13. Runbook 1: tạo service thất bại

### 13.1. Trigger

Developer submit template/scaffolder task nhưng không có repository, catalog entity hoặc provisioning hoàn tất.

### 13.2. Triage

1. Lấy task ID, operation ID, request/correlation ID.
2. Kiểm template ID/version và input validation.
3. Kiểm requester identity và group/owner mapping.
4. Kiểm task step cuối cùng đã hoàn tất.
5. Kiểm repository ở SCM.
6. Kiểm provisioning operation/provider state.
7. Kiểm catalog entity và ingestion status.

### 13.3. Remediation

- Input sai: sửa request/template parameter.
- SCM auth lỗi: sửa connector identity theo scope.
- Provision timeout: tra cứu provider state rồi reconcile.
- Catalog ingestion lỗi: xử lý provider/processor và refresh an toàn.
- Partial success: giữ resource hợp lệ, resume hoặc compensate theo workflow contract.

### 13.4. Verify

- Repository đúng owner/project.
- Resource ở đúng account/region/namespace.
- Secret binding không lộ value.
- Catalog có owner và references chính xác.
- Operation state phản ánh kết quả thật.

## 14. Runbook 2: provisioning timeout hoặc resource trùng

### 14.1. Trigger

Workflow timeout sau khi gọi cloud/Kubernetes/IaC provider; developer retry và phát hiện nhiều resource cùng mục đích.

### 14.2. Triage

- Thu operation ID, idempotency key và provider request ID.
- Kiểm request đã được provider nhận hay chưa.
- Query resource theo immutable ID/tag/operation reference.
- Kiểm owner, creation time và dependency.
- So sánh workflow desired state với provider actual state.

### 14.3. Remediation

- Nếu resource đã được tạo đúng: reconcile workflow/catalog.
- Nếu resource chưa tạo và provider xác nhận request không còn xử lý: retry theo idempotency policy.
- Nếu có duplicate: xác định canonical resource, consumer/dependency và owner trước khi cleanup.
- Nếu provider state unknown: chờ consistency window hoặc escalate provider; không tạo request mới liên tục.

### 14.4. Verify

- Chỉ còn resource cần thiết.
- Owner/tags/policy đúng.
- Workflow có trạng thái cuối.
- Catalog được cập nhật.
- Audit giữ lại cả create và remediation.

## 15. Runbook 3: 401/403 từ provider

### 15.1. Trigger

Request được nhận bởi IDP nhưng connector nhận 401/403 khi gọi SCM, cloud, CI/CD hoặc secret manager.

### 15.2. Triage

1. Phân biệt requester identity với connector identity.
2. Lấy provider request ID và error code đã redact.
3. Kiểm credential reference/version/expiry.
4. Kiểm token issuer/audience/scope hoặc certificate trust.
5. Kiểm provider IAM/resource policy.
6. Xác định thay đổi gần đây: rotation, group change, policy release.

### 15.3. Remediation

- Rotate/reissue connector credential qua secret manager.
- Cập nhật scope tối thiểu.
- Sửa mapping account/project/namespace.
- Làm mới cache theo cơ chế được hỗ trợ.
- Nếu permission change cần approval, thực hiện qua quy trình.

### 15.4. Verify

- Connector identity chỉ có quyền cần thiết.
- Request được phép hoàn thành.
- Request ngoài scope vẫn bị deny.
- Audit và credential rotation evidence đầy đủ.

## 16. Runbook 4: workflow stuck hoặc retry storm

### 16.1. Trigger

Operation queue age tăng, worker không xử lý kịp hoặc connector tạo nhiều retry tới provider.

### 16.2. Triage

- Xác định workflow type/version bị ảnh hưởng.
- Kiểm queue depth, age, concurrency và worker heartbeat.
- Kiểm provider error/429/5xx và Retry-After.
- Kiểm retry/backoff configuration.
- Kiểm dead-letter queue và poison messages.
- Kiểm một operation hay toàn bộ cohort.

### 16.3. Containment

- Giảm concurrency hoặc pause workflow type theo runbook.
- Mở circuit breaker nếu policy cho phép.
- Ngăn retry nhanh với provider đang throttling.
- Giữ operation và message evidence.
- Thông báo owner của provider/connector.

### 16.4. Recovery

- Khôi phục dependency/credential.
- Điều chỉnh retry budget/backoff.
- Requeue message theo cơ chế hỗ trợ.
- Xử lý dead-letter sau khi hiểu payload.
- Reconcile các operation có outcome unknown.

### 16.5. Verify

- Queue age giảm ổn định.
- Error/throttle rate về ngưỡng.
- Operation không duplicate side effects.
- Dead-letter backlog có owner.
- Alert và dashboard phản ánh phục hồi.

## 17. Runbook 5: catalog stale hoặc ownership sai

### 17.1. Trigger

Developer thấy owner, deployment status, dependency hoặc resource state không còn đúng.

### 17.2. Triage

- Xác định field bị sai.
- Tìm source of truth và source reference.
- Kiểm last refresh/source timestamp.
- Kiểm provider/processor errors.
- Kiểm entity identity, duplicate và rename.
- Xác định field có bị nhiều producer ghi không.

### 17.3. Remediation

- Sửa dữ liệu tại source of truth.
- Chạy refresh/reconcile theo cơ chế hỗ trợ.
- Xử lý duplicate/orphan theo lifecycle policy.
- Chỉnh ownership mapping và group sync.
- Không sửa cache/catalog thủ công nếu source sẽ ghi đè lại.

### 17.4. Verify

- Field đúng nguồn và owner.
- Freshness đạt threshold.
- Relationship không trỏ entity sai.
- Permission-aware visibility vẫn đúng.
- Stale/unknown state được xử lý.

## 18. Runbook 6: nghi ngờ lộ secret hoặc unauthorized action

### 18.1. Trigger

Secret marker/token xuất hiện trong logs/task output; resource bị thay đổi bởi actor không rõ; plugin/connector có hành vi ngoài scope.

### 18.2. Ưu tiên containment

- Kích hoạt incident response/security escalation.
- Hạn chế truy cập log/artifact có dữ liệu nhạy cảm.
- Revoke/rotate credential theo quy trình.
- Disable plugin/connector hoặc workflow bị ảnh hưởng nếu cần.
- Giữ audit, trace và artifact reference.
- Xác định blast radius và các resource/tenant bị tác động.

### 18.3. Điều tra

- Actor, identity và permission decision.
- Secret reference/version và nơi được sử dụng.
- Log sinks, traces, task history, artifacts và retention copies.
- Plugin/connector version và dependency.
- Provider audit events.
- Thời điểm bắt đầu/kết thúc exposure.

### 18.4. Verify và phục hồi

- Credential cũ không còn hợp lệ.
- Credential mới được cấp theo scope tối thiểu.
- Output/log đã được xử lý theo security policy.
- Unauthorized access đã được containment.
- Plugin/connector được review trước khi enable lại.
- Incident owner phê duyệt closure.

Không tự ý xóa log/audit cần cho điều tra. Việc xử lý bản sao chứa secret phải theo quy trình bảo mật và retention của tổ chức.

## 19. Incident severity, ownership và communication

Chẩn đoán kỹ thuật cần đi cùng điều phối incident. Người dùng cần biết impact, workaround an toàn và thời điểm cập nhật tiếp theo.

### 19.1. Đánh giá severity

Các yếu tố:

- Số developer/team/service bị ảnh hưởng.
- Mức độ quan trọng của workflow.
- Production impact.
- Security/data exposure.
- Resource corruption hoặc unintended deletion.
- Thời gian gián đoạn và khả năng workaround.
- Blast radius của shared identity/provider.

Severity model cụ thể do tổ chức quy định. Không gán severity chỉ dựa trên HTTP status code.

### 19.2. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Điều phối, severity, quyết định ưu tiên và communication |
| Technical lead | Hướng dẫn điều tra kỹ thuật và remediation |
| Platform owner | Portal/API/workflow/catalog |
| Identity/security owner | IAM, credential, policy và containment |
| Provider owner | Cloud/SCM/CI/CD/secret manager |
| Scribe | Timeline, decisions, evidence và action log |
| Communications owner | Cập nhật developer/stakeholder |

Một người có thể kiêm nhiều vai trò trong incident nhỏ, nhưng phải rõ ai có quyền quyết định destructive remediation.

### 19.3. Communication update

Một bản cập nhật nên có:

- Impact đang biết.
- Workflow/provider bị ảnh hưởng.
- Thời điểm bắt đầu.
- Workaround an toàn nếu có.
- Việc đang điều tra.
- Rủi ro/side effects cần tránh.
- Thời điểm cập nhật tiếp theo.

Không công bố token, secret, internal endpoint nhạy cảm hoặc thông tin cá nhân trong channel rộng.

### 19.4. Developer-facing status

Portal có thể hiển thị incident banner hoặc status message. Nội dung nên nói rõ:

- Journey nào bị ảnh hưởng.
- Request mới có nên tiếp tục không.
- Operation đang chạy có cần chờ không.
- Có workaround được phê duyệt không.
- Nơi nhận hỗ trợ.

Không khuyến khích developer retry hàng loạt khi provider đang throttling hoặc workflow chưa được reconcile.

### 19.5. Escalation

Escalate khi:

- Security incident hoặc credential exposure.
- Production data/resource bị ảnh hưởng.
- Provider outage/quota cần provider owner.
- Operation state không thể phục hồi an toàn.
- Blast radius chưa rõ.
- Incident vượt SLO hoặc response window.

## 20. Thực hành đọc log, metric và trace

### 20.1. Bắt đầu từ một operation

Chọn một operation thất bại và lần theo:

1. Request nhận lúc nào?
2. Actor và policy decision là gì?
3. Workflow bắt đầu lúc nào?
4. Step cuối cùng thành công là gì?
5. Connector gọi provider nào?
6. Provider trả request ID/error gì?
7. Resource thực tế đang ở trạng thái nào?
8. Catalog đã cập nhật chưa?

### 20.2. Metric để xác định phạm vi

- Request rate và error rate theo endpoint.
- 401/403 theo identity/provider.
- Workflow queue age và duration.
- Retry count theo connector.
- Provider 429/5xx rate.
- Catalog ingestion lag.
- Plugin error rate.
- Secret scan findings.

Metric labels cần cardinality hợp lý. Không dùng token, user email hoặc secret reference nhạy cảm làm label.

### 20.3. Trace để tìm boundary lỗi

Trace nên có span cho request, policy evaluation, workflow step, connector call và provider response. Khi trace thiếu span, kiểm propagation headers và async context propagation.

### 20.4. Audit để xác minh actor/action

Audit cần cho biết:

- Actor/requester.
- Effective execution identity.
- Action/target.
- Approval/policy decision.
- Timestamp.
- Result.
- Correlation/operation reference.

Không dùng application log thay thế audit khi cần chứng minh ai đã thực hiện action.

### 20.5. Ví dụ cách diễn giải

Giả sử:

- API trả 202 và operation ID đã được tạo.
- Policy decision là allow.
- Workflow gọi cloud connector.
- Connector nhận 429 và retry.
- Provider resource chưa xuất hiện.
- Catalog đang pending.

Kết luận hợp lý là request và authorization đã qua, workflow đang bị provider throttling; cần backoff/queue và theo dõi provider state. Không nên yêu cầu developer sửa request hoặc cấp thêm quyền.

## 21. Tình huống thực tế A: request tạo service thất bại do owner không hợp lệ

### 21.1. Bối cảnh

Developer chọn template API, nhập owner là một group đã bị đổi tên. Portal hiển thị lỗi khi tạo catalog entity; chưa có repository hoặc resource.

### 21.2. Điều tra

- Request payload chứa owner reference cũ.
- Validation báo entity reference không tồn tại.
- Workflow chưa gọi SCM hoặc provider.
- Không có side effect downstream.

### 21.3. Nguyên nhân

Group rename chưa được phản ánh trong template options/catalog identity mapping. Đây là request/metadata issue, không phải provider outage.

### 21.4. Khắc phục

- Cập nhật group mapping/source of truth.
- Sửa template dynamic options.
- Validate owner reference ở server.
- Thêm test cho group rename/deprovision.

### 21.5. Verify

Developer tạo lại request với owner hợp lệ; catalog entity trỏ đúng group; không tạo duplicate operation/resource.

## 22. Tình huống thực tế B: connector credential hết hạn

### 22.1. Bối cảnh

Nhiều team không thể tạo repository mới. Portal login bình thường; request được chấp nhận nhưng SCM API trả 401.

### 22.2. Điều tra

- Requester identity hợp lệ.
- Platform policy decision allow.
- Workflow dừng tại SCM connector.
- Provider audit cho thấy service credential hết hạn.
- Các thao tác đọc catalog không bị ảnh hưởng.

### 22.3. Nguyên nhân

Connector credential không được rotation đúng hạn hoặc secret reference vẫn trỏ version cũ.

### 22.4. Khắc phục

- Reissue/rotate credential theo quy trình.
- Cập nhật secret reference/version.
- Kiểm scopes chỉ gồm thao tác cần thiết.
- Chạy test read/write trong sandbox.
- Reconcile các operation fail để tránh tạo repository duplicate.

### 22.5. Bài học

Theo dõi credential expiry, rotation success và connector health. Tách requester identity khỏi connector identity giúp xác định đúng nơi lỗi.

## 23. Tình huống thực tế C: workflow timeout nhưng resource đã được tạo

### 23.1. Bối cảnh

Developer yêu cầu tạo namespace. Provider nhận request và tạo resource, nhưng connector timeout trước khi nhận response. Workflow đánh dấu failed; developer submit lại và tạo một namespace thứ hai.

### 23.2. Điều tra

- Hai operation có request intent giống nhau.
- Provider audit cho thấy request đầu tiên thành công.
- Operation đầu thiếu provider response.
- Request thứ hai không dùng idempotency key chung.
- Catalog có hai resource references.

### 23.3. Nguyên nhân

Timeout được diễn giải như thất bại chắc chắn. Workflow không query provider state trước retry và API không deduplicate logical request.

### 23.4. Khắc phục

- Chọn resource canonical theo owner/operation intent.
- Kiểm tra workload/dependency có đang dùng resource nào.
- Chỉ cleanup duplicate sau approval và evidence.
- Reconcile operation đầu và catalog.
- Bổ sung idempotency key và provider lookup/reconciliation.

### 23.5. Bài học

Timeout là unknown outcome cho tới khi provider state được xác minh. Retry cần semantics idempotent.

## 24. Tình huống thực tế D: provider throttling gây retry storm

### 24.1. Bối cảnh

Sau một đợt onboarding, nhiều workflow cùng tạo cloud resources. Provider trả 429; workflow retry liên tục khiến queue tăng và các task khác cũng chậm.

### 24.2. Điều tra

- Provider error rate 429 tăng theo account/region.
- Queue age và retry count tăng.
- Một số request vẫn thành công khi được gửi chậm hơn.
- Không có dấu hiệu request validation hoặc auth failure.

### 24.3. Nguyên nhân

Concurrency vượt quota; retry policy không tôn trọng Retry-After và thiếu retry budget.

### 24.4. Khắc phục

- Giảm concurrency theo provider/account.
- Backoff có jitter và tôn trọng Retry-After.
- Tách queue theo provider hoặc workload class.
- Xin quota theo quy trình nếu cần.
- Theo dõi backlog và drain có kiểm soát.

### 24.5. Bài học

Rate limiting là một phần của thiết kế workflow, không chỉ là lỗi provider. Cần capacity planning và load test theo burst.

## 25. Tình huống thực tế E: catalog báo Ready dù deployment đã thất bại

### 25.1. Bối cảnh

Developer thấy service Ready trong catalog nhưng deployment mới nhất thất bại. SRE mở service page và cho rằng workload vẫn hoạt động.

### 25.2. Điều tra

- Catalog status được cập nhật từ event cũ.
- Consumer không kiểm sequence/version.
- Event DeploymentFailed đến trước DeploymentSucceeded cũ do retry/out-of-order.
- Catalog projection ghi đè status mới bằng event cũ.

### 25.3. Nguyên nhân

Event consumer không xử lý ordering/version và catalog không reconcile với CI/CD source of truth.

### 25.4. Khắc phục

- Dùng deployment generation/sequence.
- Bỏ qua event stale.
- Reconcile với CI/CD API.
- Hiển thị timestamp/source của status.
- Thêm test duplicate/out-of-order event.

### 25.5. Bài học

Catalog là projection cho developer. Status phải có freshness/provenance và được đối soát với hệ thống authoritative.

## 26. Tình huống thực tế F: plugin bị compromise hoặc vượt quyền

### 26.1. Bối cảnh

Sau khi cài plugin mới, audit cho thấy plugin gọi API ngoài scope được phê duyệt. Plugin dùng một credential chung có quyền rộng.

### 26.2. Điều tra

- Plugin ID/version và artifact digest.
- Publisher/release provenance.
- Manifest permission so với runtime calls.
- Network egress và identity usage.
- Provider audit events.
- Resource/team bị truy cập.

### 26.3. Containment

- Disable plugin theo emergency runbook.
- Revoke credential bị ảnh hưởng.
- Đánh giá resource/data access.
- Giữ logs/audit/artifact references.
- Thông báo security incident owner.

### 26.4. Recovery

- Thay credential dùng chung bằng identity riêng có scope.
- Review dependency/source/build pipeline.
- Kiểm plugin trong sandbox.
- Chỉ enable lại sau security approval.
- Theo dõi hành vi sau khi phục hồi.

### 26.5. Bài học

Plugin là code có thể tạo side effects. Cần provenance, least privilege, isolation, egress controls và emergency disable.

## 27. Post-incident review và corrective actions

Mục tiêu của post-incident review là hiểu điều kiện hệ thống cho phép sự cố xảy ra và giảm khả năng tái diễn. Tránh chỉ ghi “developer thao tác sai” hoặc “provider lỗi” nếu có thể cải thiện validation, retry, visibility hoặc recovery.

### 27.1. Timeline

Ghi:

- First symptom.
- Detection/alert.
- Incident declared.
- Triage findings.
- Containment.
- Recovery.
- Service restored.
- Follow-up verification.

### 27.2. Câu hỏi review

- Request nào kích hoạt sự cố?
- Identity/permission nào được dùng?
- Workflow state và side effects ra sao?
- Provider state thực tế là gì?
- Vì sao alert/detection không sớm hơn?
- Developer nhận thông tin gì?
- Runbook có giúp ích không?
- Retry/reconcile/compensation có an toàn không?
- Có thay đổi gần đây nào liên quan?
- Hệ thống thiếu guardrail hoặc evidence nào?

### 27.3. Corrective actions

Phân loại:

- **Prevent:** validation, policy, idempotency, quota.
- **Detect:** metrics, alerts, audit, freshness checks.
- **Contain:** disable plugin, circuit breaker, credential revoke.
- **Recover:** reconcile, compensation, retry/resume.
- **Learn:** docs, training, runbook, architecture change.

### 27.4. Action item quality

Mỗi action item cần:

- Mô tả thay đổi cụ thể.
- Owner.
- Priority/risk.
- Due date.
- Acceptance evidence.
- Dependency.
- Trạng thái theo dõi.

“Cẩn thận hơn” hoặc “monitor tốt hơn” không phải action item có thể nghiệm thu.

### 27.5. Blameless nhưng có trách nhiệm

Review tập trung vào quyết định, tín hiệu, thiết kế và điều kiện làm việc. Blameless không có nghĩa bỏ qua trách nhiệm sửa hệ thống; owner và deadline vẫn cần rõ.

## 28. Metrics cho chẩn đoán và vận hành IDP

Metrics nên giúp phát hiện sớm, khoanh vùng và đo chất lượng phục hồi.

### 28.1. Request metrics

- Request validation failure rate.
- Duplicate submission rate.
- Approval waiting time.
- Request rejection reason.
- Template/version failure count.

### 28.2. Identity metrics

- Authentication failure rate.
- Authorization deny rate theo action/resource class.
- Connector credential expiry/rotation status.
- Group sync lag.
- Permission cache propagation delay.
- Break-glass usage.

### 28.3. Workflow metrics

- Queue depth/age.
- Operation duration.
- Step failure/retry count.
- Timeout/partial failure rate.
- Reconciliation success rate.
- Dead-letter queue size.
- Duplicate side-effect incidents.

### 28.4. Provider metrics

- API latency/error/throttle rate.
- Quota utilization.
- Provider operation completion time.
- Resource drift.
- Credential failures.
- Regional availability.

### 28.5. Recovery metrics

- Mean time to detect (MTTD).
- Mean time to acknowledge (MTTA).
- Mean time to restore (MTTR).
- Time to identify failing layer.
- Percentage of incidents with correlation IDs.
- Reopened incidents.
- Repeat incident rate.

### 28.6. Guardrails

- Secret leakage findings.
- Unauthorized action attempts.
- Resource cleanup failures.
- Orphaned resources.
- Audit gaps.
- Stale catalog status.

Không tối ưu MTTR bằng cách đóng incident trước khi provider state và catalog đã được xác minh.

## 29. Câu hỏi tự kiểm tra

1. Vì sao một lỗi trên portal có thể xuất phát từ nhiều lớp?
2. Bốn trục request, identity, workflow và provider khác nhau thế nào?
3. Request ID, operation ID, correlation ID và provider request ID dùng ra sao?
4. Vì sao cần phân biệt requester identity với connector identity?
5. 401 và 403 thường gợi ý những hướng điều tra nào?
6. Vì sao không nên giải quyết 403 bằng admin credential?
7. Workflow stuck cần kiểm queue, worker và lease thế nào?
8. Timeout có luôn có nghĩa provider không thực hiện action không?
9. Idempotency giúp giảm duplicate side effects ra sao?
10. Partial failure cần hiển thị và xử lý thế nào?
11. Khi nào retry, reconcile, compensate, cancel hoặc resume?
12. Vì sao catalog status không thay thế provider state?
13. HTTP 429 cần xử lý retry/backoff thế nào?
14. Event out-of-order có thể làm catalog sai ra sao?
15. Khi nào cần containment và security escalation?
16. Incident commander, technical lead và scribe có vai trò gì?
17. Post-incident action item cần những thuộc tính nào?
18. Metrics nào giúp phát hiện retry storm?
19. Làm thế nào xác minh incident đã phục hồi hoàn toàn?
20. Làm sao giảm repeat incidents qua design và runbook?

## 30. Checklist nghiệm thu quy trình chẩn đoán

### 30.1. Request

- [ ] Action, target, owner, environment và input được xác minh.
- [ ] Template/API/workflow version được ghi.
- [ ] Approval và policy decision được kiểm.
- [ ] Idempotency/duplicate request được xem xét.
- [ ] Side effects trước retry được xác minh.

### 30.2. Identity

- [ ] Requester identity được xác định.
- [ ] Platform service identity được xác định.
- [ ] Connector/provider identity được xác định.
- [ ] Workload identity được phân biệt.
- [ ] Authentication và authorization được kiểm riêng.
- [ ] Group/owner mapping và cache freshness được kiểm.
- [ ] Credential scope/expiry/rotation được kiểm.

### 30.3. Workflow

- [ ] Operation ID và state transitions được truy vết.
- [ ] Step cuối cùng thành công được xác định.
- [ ] Queue/worker/lease/dead-letter được kiểm.
- [ ] Retry/idempotency/timeout semantics được xem xét.
- [ ] Partial side effects và compensation được xác định.
- [ ] Callback/event/reconciliation được kiểm.

### 30.4. Provider

- [ ] Provider request ID/error code được thu.
- [ ] Health, quota, rate limit và region được kiểm.
- [ ] Actual resource state được xác minh.
- [ ] Provider eventual consistency được tính đến.
- [ ] Desired/workflow/provider state được đối chiếu.
- [ ] Provider owner được liên hệ khi cần.

### 30.5. Recovery và closure

- [ ] Retry/reconcile/compensate/cancel được chọn có lý do.
- [ ] Destructive action có owner/approval phù hợp.
- [ ] Không còn duplicate/orphan resource ngoài dự kiến.
- [ ] Credential/permission đã được khôi phục an toàn.
- [ ] Catalog projection và freshness được xác minh.
- [ ] Developer nhận được trạng thái và next action.
- [ ] Evidence và audit được lưu theo policy.
- [ ] Corrective actions có owner và acceptance criteria.

## 31. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chẩn đoán sự cố hiệu quả bắt đầu từ một operation cụ thể và lần theo bốn lớp: request, identity, workflow và provider. Request cho biết ý định và input; identity xác định actor cùng quyền thực thi; workflow cho thấy state và side effects; provider xác nhận điều gì đã thực sự xảy ra. Correlation IDs, audit, traces, operation history và resource references nối các lớp thành một evidence chain.

Khôi phục cần dựa trên trạng thái thực tế. Retry chỉ phù hợp khi biết outcome và có idempotency; reconcile dùng để đối chiếu desired/actual state; compensation xử lý side effects đã xảy ra; cancel không tự động rollback. Khi có credential exposure hoặc unauthorized action, ưu tiên containment và security incident response. Sau khi khôi phục, xác minh cả provider resource, workflow state và catalog projection.

**Một quy trình chẩn đoán tốt không dừng ở việc làm cho thông báo lỗi biến mất. Nó chứng minh nguyên nhân, khôi phục trạng thái đúng, bảo toàn audit và tạo corrective actions để sự cố khó tái diễn.**
