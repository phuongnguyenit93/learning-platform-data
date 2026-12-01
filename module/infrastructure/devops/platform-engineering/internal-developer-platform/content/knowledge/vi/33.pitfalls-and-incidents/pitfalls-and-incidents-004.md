# API báo tiếp nhận thành công nhưng tài nguyên không được tạo hoặc chưa sẵn sàng

> **Chương:** Sai lầm và sự cố  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template, self-service API, policy guardrails và golden paths. Nhiều API provisioning hoạt động bất đồng bộ: API nhận request, xếp operation vào queue, worker gọi cloud/Kubernetes/database provider rồi chờ controller hội tụ. HTTP 200/202 hoặc một job được enqueue chỉ chứng minh một bước của quy trình đã xảy ra. Developer cần biết operation đang ở đâu, resource đã tồn tại chưa, điều kiện nào chưa đạt và khi nào có thể sử dụng an toàn.

## 1. Dấu hiệu: API trả 202 nhưng resource không xuất hiện

Developer gửi yêu cầu tạo database qua IDP. API trả `202 Accepted` cùng thông báo “Request submitted successfully”. Portal hiển thị dấu xanh. Nhưng vài phút sau, database chưa xuất hiện trong provider console, connection endpoint không tồn tại và service không thể deploy.

Những biểu hiện thường gặp:

- API trả 200/202 nhưng không có operation ID để theo dõi.
- Portal coi request accepted là resource created.
- Queue nhận message nhưng worker không xử lý.
- Worker gọi provider thành công nhưng resource vẫn ở trạng thái Pending/Creating.
- Provider trả Accepted nhưng controller chưa reconcile.
- Resource đã tạo nhưng chưa attach network, encryption hoặc identity.
- Resource tồn tại nhưng health/readiness check chưa đạt.
- Timeout khiến client submit lại và tạo resource trùng.
- UI không phân biệt lỗi validation, approval pending, quota, provider failure và eventual consistency.
- Developer phải kiểm tra nhiều console hoặc mở ticket để hỏi trạng thái.

Vấn đề cốt lõi là API contract không phân biệt **request acceptance, operation progress, provider result và resource readiness**. Người dùng nhận được một tín hiệu thành công quá sớm và không có bằng chứng để biết bước tiếp theo.

## 2. Phân biệt Accepted, Created, Configured, Healthy và Ready

Các trạng thái này mô tả những sự kiện khác nhau. Dùng một chữ “Success” cho tất cả sẽ tạo kỳ vọng sai.

| Trạng thái | Ý nghĩa | Evidence cần có |
|---|---|---|
| Accepted | API đã xác thực/validate cơ bản và nhận request | Request/operation ID được tạo |
| Queued | Operation đã được lưu bền vững và chờ worker | Queue/outbox reference |
| SubmittedToProvider | Provider đã nhận yêu cầu | Provider request/job ID |
| Created | Resource tồn tại trong provider | Stable resource ID và provider observation |
| Configured | Thuộc tính bắt buộc đã được áp dụng | Config readback hoặc controller condition |
| Healthy | Health check hiện tại đạt | Health observation có timestamp |
| Ready | Toàn bộ postconditions của capability đạt | Readiness evidence và dependency checks |
| Failed/Partial | Có bước lỗi hoặc side effect một phần | Error, completed steps và recovery plan |

### HTTP 202 không phải cam kết hoàn tất

HTTP 202 biểu thị request đã được chấp nhận để xử lý. Nó không nói rằng provider đã tạo resource hoặc resource có thể dùng. Client phải nhận được operation reference và có cách xem trạng thái sau đó.

### HTTP 200 cũng không tự chứng minh readiness

Một API đồng bộ có thể trả 200 sau khi hoàn thành logic của chính endpoint. Nếu endpoint chỉ enqueue job hoặc ghi desired state, status code không thể đại diện cho trạng thái provider cuối cùng.

## 3. Vì sao provisioning thường bất đồng bộ?

Tạo tài nguyên trong cloud hoặc cluster có thể mất vài giây tới nhiều phút, phụ thuộc quota, controller, network, encryption, policy và các dependency khác.

### Các nguyên nhân kỹ thuật

- Provider API trả operation/job ID và xử lý ở background.
- Kubernetes operator/controller cần nhiều reconciliation loops.
- DNS, certificate, private endpoint hoặc IAM propagation có độ trễ.
- Database phải allocate storage, replicate và apply configuration.
- Approval hoặc quota review cần con người/hệ thống khác.
- Workflow gồm nhiều provider actions không thể thực hiện trong một transaction.
- Rate limit và capacity buộc worker phải chờ.
- Provider response có thể timeout trong khi side effect vẫn đang diễn ra.

### Kiến trúc điển hình

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant A as IDP API
    participant O as Operation Store
    participant Q as Queue
    participant W as Worker
    participant P as Provider
    participant R as Readiness Observer
    D->>A: POST create request
    A->>O: Persist operation
    A->>Q: Publish operation reference
    A-->>D: 202 + operation ID
    Q->>W: Deliver work
    W->>P: Create resource
    P-->>W: Accepted + provider job ID
    W->>O: Update provider submission
    R->>P: Observe resource/conditions
    P-->>R: Creating / Configuring / Ready
    R->>O: Update verified conditions
    D->>A: GET operation
    A-->>D: Current state + next action
~~~

API trả lời nhanh để developer không phải giữ kết nối lâu. Operation store, queue, worker và observer chịu trách nhiệm theo dõi phần việc còn lại.

## 4. API contract phải trả operation reference có thể theo dõi

Một endpoint tạo resource nên trả request/operation ID ổn định, trạng thái ban đầu và cách truy vấn tiến độ.

### Response tham khảo

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-271
Retry-After: 3
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-271",
  "status": "QUEUED",
  "submittedAt": "2026-12-01T10:00:00Z",
  "statusUrl": "/v1/operations/op-271",
  "resourceRef": "database://billing/invoice-api/staging/orders",
  "message": "Request accepted for asynchronous provisioning."
}
~~~

### Contract cần quy định

- Operation ID và resource reference có stable identity.
- Idempotency key và behavior khi client retry.
- Status URL hoặc event subscription.
- State enum và transition semantics.
- Expected polling interval/Retry-After nếu dùng polling.
- Error code, retryability và next action.
- Timeout/deadline và expiration policy.
- Authorization để xem operation/resource.
- Correlation ID và support reference.
- Versioning và compatibility.

`statusUrl` phải được bảo vệ bằng authorization và trả trạng thái thật từ operation store. Không trả link tới provider console như cách thay thế operation tracking, vì developer có thể không có quyền truy cập provider và provider state không giải thích workflow tổng thể.

## 5. Operation và resource là hai thực thể khác nhau

Operation mô tả một lần yêu cầu thực hiện công việc. Resource là thực thể được tạo hoặc thay đổi. Chúng có quan hệ nhưng không có cùng lifecycle.

### Một operation có thể

- Tạo một resource.
- Tạo nhiều resource và access bindings.
- Cập nhật resource hiện có.
- Thất bại trước khi có resource.
- Tạo resource nhưng thất bại ở bước cấu hình.
- Hoàn tất nhưng resource sau đó bị degraded/deleted.
- Được retry hoặc tiếp tục qua nhiều execution attempts.

### Resource có thể tồn tại ngoài operation ban đầu

Resource có thể được cập nhật, import, drift hoặc xóa bởi actor khác. Vì vậy operation `Succeeded` tại thời điểm T không có nghĩa resource vẫn `Ready` tại thời điểm T+1.

### Quan hệ nên lưu

| Operation field | Resource field |
|---|---|
| operationId | resourceId |
| operationType | resourceType |
| requester/owner | resource owner |
| submittedAt/completedAt | createdAt/observedAt |
| desired plan/version | observed generation/version |
| step attempts | current conditions |
| provider request IDs | provider resource ID |
| final operation outcome | current lifecycle/health |

Không dùng trạng thái operation cũ làm trạng thái runtime hiện tại của resource.

## 6. State machine cho operation và step

Một operation tổng hợp nhiều step. Mỗi step cần state riêng để operator biết công việc dừng ở đâu.

### Operation state tham khảo

~~~mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Validating
    Validating --> Rejected
    Validating --> AwaitingApproval
    Validating --> Queued
    AwaitingApproval --> Queued: Approved
    AwaitingApproval --> Cancelled: Rejected or expired
    Queued --> Running
    Running --> WaitingProvider
    WaitingProvider --> Running
    Running --> Verifying
    Verifying --> Succeeded
    Verifying --> RecoveryRequired
    Running --> Failed
    Running --> Partial
    RecoveryRequired --> Running: Resume
    Partial --> RecoveryRequired
    Queued --> Cancelled
    Succeeded --> [*]
    Rejected --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

### Step state

Step có thể là Pending, ReadyToRun, Claimed, Running, Submitted, Waiting, Succeeded, RetryableFailure, PermanentFailure, Skipped hoặc Compensating.

### Transition phải có guard

- Chỉ worker có lease hợp lệ được claim/complete step.
- Client không thể tự set operation Succeeded/Ready.
- Verifier phải cung cấp evidence trước khi step chuyển Verified.
- Retry chỉ áp dụng khi error classification cho phép.
- Step phụ thuộc chỉ chạy khi preconditions đạt.
- Mỗi transition tăng state version và phát audit event.

## 7. Provider Accepted khác với provider resource Ready

Nhiều provider API trả Accepted hoặc job reference trước khi resource tồn tại. Một số provider tạo resource object ở trạng thái Creating rồi mới cấu hình network, backup hoặc replication.

### Provider semantics cần biết

- API call synchronous hay asynchronous.
- Request ID/job ID và cách poll status.
- Resource ID có ngay hay chỉ sau completion.
- Status enum và terminal states.
- Event/webhook delivery guarantee.
- Retry/idempotency support.
- Eventual consistency window.
- Delete/cancel semantics.
- Rate limit/quota và retry-after behavior.

### Adapter phải chuẩn hóa semantics

IDP không nên để mỗi provider adapter tự diễn giải `success`. Adapter chuyển provider-specific response thành các condition chuẩn: Submitted, Creating, Configuring, Ready, Degraded, Failed hoặc Deleted, đồng thời giữ raw provider reference cho operator.

### Không giả định status enum giống nhau

`ACTIVE`, `AVAILABLE`, `RUNNING`, `SUCCEEDED` có thể mang semantics khác nhau giữa provider. Adapter cần contract mapping và contract tests. Không map mọi terminal provider state thành Ready nếu postconditions còn thiếu.

## 8. Readiness phải được xác định bằng postconditions

Resource xuất hiện trong inventory chưa chắc service có thể dùng. Readiness phải dựa trên điều kiện cần cho capability cụ thể.

### Ví dụ database Ready

- Instance tồn tại với stable provider ID.
- Engine/version và storage profile đúng.
- Encryption at rest đã bật.
- Private endpoint/network attachment đã cấu hình.
- Firewall/security group giới hạn đúng nguồn.
- Backup policy đã áp dụng.
- Workload access binding đúng scope.
- Credential/identity path hoạt động.
- Health/connection check thành công.
- Owner, tags và lifecycle metadata đã đồng bộ.

### Condition record

Một condition nên có type, status, reason, message an toàn, observedAt, source, generation và evidence reference. Ví dụ `NetworkAttached=True` và `BackupConfigured=True`; `Ready=True` chỉ khi tất cả required conditions đạt.

### Readiness theo capability profile

Database dev, staging và production có thể có điều kiện khác nhau. Profile xác định required conditions, freshness và verification method. Không dùng một checklist chung cho mọi resource tier.

## 9. Desired state, provider state và runtime health

Một request có thể tạo desired state trước khi provider hội tụ. Cần tách các khái niệm để UI không báo Ready quá sớm.

- **Desired:** điều người dùng/platform yêu cầu.
- **Submitted:** yêu cầu đã gửi provider.
- **Observed:** provider/controller đã quan sát resource.
- **Configured:** thuộc tính bắt buộc đã được áp dụng.
- **Healthy:** health check mới nhất đạt.
- **Ready:** capability postconditions đã đạt.
- **Drifted:** observed state khác desired state.
- **Degraded:** resource tồn tại nhưng một hoặc nhiều condition không đạt.

### Không cập nhật desired theo observed một cách mù quáng

Nếu provider từ chối encryption setting, không sửa desired thành `encryption=false` để làm hai bên trùng nhau. Giữ desired, ghi drift/failure và yêu cầu remediation hoặc policy exception hợp lệ.

### Freshness của health

Health observation cần timestamp và TTL. Một resource có health xanh từ hôm qua không thể được hiển thị như đang healthy nếu observer đã ngừng hoạt động. Khi health stale, hiển thị Unknown/Stale thay vì Ready.

## 10. Portal phải trình bày tiến độ và next action

Developer không cần xem raw provider logs, nhưng cần biết operation đã đến bước nào và ai đang giữ việc.

### Operation detail

- Current state và thời gian ở state đó.
- Timeline step, attempt và dependency.
- Resource references đã được tạo.
- Approval đang chờ ai hoặc điều kiện nào chưa đạt.
- Provider submission/observation ở mức an toàn.
- Error code, retryability và next action.
- Owner/on-call của workflow và capability.
- Last updated và freshness của observation.
- Link tới runbook/support khi cần.

### Ngôn ngữ trạng thái

Thay vì “Success” chung chung, dùng:
- “Đã nhận yêu cầu; đang chờ worker.”
- “Provider đã nhận; resource đang được tạo.”
- “Resource đã tạo; đang cấu hình private endpoint.”
- “Đang chờ approval production.”
- “Quota không đủ; platform capacity team đang xử lý.”
- “Resource đã sẵn sàng; health check xác minh lúc …”

UI phải phân biệt request accepted với resource usable và cung cấp hành động tiếp theo phù hợp.

## 11. Idempotency: submit lại không được tạo tài nguyên trùng

Client có thể timeout sau khi API đã lưu operation nhưng trước khi nhận response. Developer bấm Submit lần nữa. Nếu server không có idempotency, cùng một ý định có thể tạo hai database hoặc hai namespace.

### Idempotency key

Client gửi một key duy nhất cho một ý định nghiệp vụ. API lưu key cùng principal/tenant, request fingerprint và operation ID.

| Tình huống | Hành vi |
|---|---|
| Key mới | Tạo operation |
| Cùng key, cùng request | Trả lại operation đã có |
| Cùng key, request khác | Reject conflict |
| Key hết retention window | Theo contract; không âm thầm giả định request cũ chưa từng xảy ra |
| Retry sau timeout | Resolve operation hiện có |
| Worker retry provider call | Dùng provider idempotency token nếu hỗ trợ |

### Scope key

Key nên được scope theo tenant, caller và endpoint/operation type để tránh collision hoặc replay giữa principal khác nhau. Request fingerprint phải canonicalize các field có ý nghĩa; không hash field biến động như timestamp client hoặc request trace.

### Idempotency xuyên provider boundary

API idempotency chỉ ngăn duplicate operation ở IDP. Worker còn cần idempotency cho provider call, deterministic resource naming hoặc lookup-before-create. Nếu provider không hỗ trợ idempotency, adapter phải reconcile trước khi gửi create lần nữa.

## 12. Timeout không chứng minh provider đã thất bại

Timeout có thể xảy ra ở client, gateway, worker, provider hoặc observer. Mỗi timeout có semantics khác nhau.

### Các loại timeout

- Client timeout: client ngừng chờ response; server có thể đã nhận request.
- API timeout: API không biết transaction persist/enqueue đã hoàn tất chưa.
- Queue visibility timeout: message được redeliver khi worker chưa ack.
- Worker timeout: process dừng nhưng provider operation có thể tiếp tục.
- Provider request timeout: response mất nhưng side effect có thể đã xảy ra.
- Observation timeout: resource chưa xuất hiện hoặc provider API chưa nhất quán.

### Xử lý an toàn

1. Ghi request/operation ID trước khi bắt đầu side effect.
2. Dùng bounded timeout theo từng step và provider contract.
3. Khi provider timeout, tra request/job/resource bằng idempotency reference.
4. Nếu chưa rõ kết quả, chuyển Unknown/Reconciling thay vì tạo mới.
5. Chỉ retry sau khi xác định retry safety.
6. Expose last attempt, timeout class và next action trong operation.

### Không retry mọi timeout

Một timeout sau lệnh create có thể là outcome unknown. Retry ngay có thể tạo duplicate. Đối với action destructive hoặc non-idempotent, cần lookup/reconcile hoặc manual review trước.

## 13. Queue và outbox: request phải được lưu bền vững trước khi trả Accepted

Một lỗi thường gặp là API trả 202 sau khi gửi message vào queue nhưng operation record chưa được commit, hoặc ngược lại operation được tạo nhưng message không được publish.

### Transactional outbox

Nếu operation store và outbox cùng datastore, ghi operation và outbox event trong một transaction. Publisher gửi event và đánh dấu delivered sau broker acknowledgement. Consumer xử lý at-least-once với deduplication.

### Acceptance boundary

API chỉ trả Accepted khi:
- Request đã validate theo contract.
- Authorization/approval preconditions đã được xác định.
- Operation record được persist.
- Queue/outbox intent được persist cùng transaction hoặc cơ chế tương đương.
- Client nhận được stable operation ID.

Nếu broker tạm lỗi nhưng outbox đã ghi bền vững, publisher có thể retry. Nếu không thể bảo đảm durable acceptance, trả lỗi phù hợp để client không hiểu nhầm request đã được nhận.

### Dead-letter queue

Message vượt retry policy được chuyển DLQ kèm operation/step reference, failure class và attempt history. DLQ phải có owner, alert và replay procedure; không để message biến mất khỏi workflow.

## 14. Worker lease, concurrency và duplicate delivery

Queue có thể giao cùng message nhiều lần. Worker có thể crash giữa lúc provider side effect đã xảy ra và lúc operation store được cập nhật.

### Claim bằng lease

Worker claim step với lease/visibility timeout, execution ID và state version. Chỉ worker giữ lease hợp lệ mới được cập nhật step. Lease hết hạn cho phép worker khác tiếp tục sau khi reconcile side effect trước.

### Fencing và optimistic concurrency

Dùng monotonically increasing lease token hoặc state version để worker cũ không ghi đè kết quả worker mới. Mọi update cần compare-and-swap hoặc conditional write theo version.

### Không giả định queue exactly-once

Thiết kế theo at-least-once delivery:
- Stable event ID.
- Idempotent consumer.
- Per-operation/step state guard.
- Provider idempotency token.
- Lease/heartbeat và fencing.
- Duplicate delivery metrics.
- Recovery cho worker crash.

### Giới hạn concurrency

Giới hạn theo provider account, region, tenant, resource class và quota. Không cho một đợt onboarding tạo hàng nghìn resource đồng thời làm cạn quota hoặc rate limit của các service khác.

## 15. Error classification và retry policy

Retry policy phải dựa trên nguyên nhân và semantics của action, không chỉ dựa vào HTTP status.

| Nhóm lỗi | Ví dụ | Hành vi |
|---|---|---|
| Validation | Input sai, profile không tồn tại | Permanent failure; yêu cầu sửa request |
| Authorization | Actor/grant không hợp lệ | Deny/hold; không retry tự động |
| Approval pending | Chờ reviewer | Wait; không retry provider |
| Quota/capacity | Hết quota hoặc capacity | Wait/remediate; retry có điều kiện |
| Rate limit | 429/provider throttling | Backoff theo Retry-After và jitter |
| Transient network | Connection reset/5xx tạm thời | Retry nếu action idempotent |
| Provider conflict | Resource name đã tồn tại | Lookup và reconcile |
| Unknown outcome | Timeout sau side effect | Reconcile trước retry |
| Permanent provider error | Region/profile không hỗ trợ | Stop và hướng dẫn thay đổi |
| Verification failure | Postcondition chưa đạt | Retry observer hoặc recovery theo condition |

### Exponential backoff có jitter

Backoff giảm tải khi provider đang lỗi. Jitter tránh nhiều worker retry cùng thời điểm. Cần có maximum attempts, total deadline, retry budget và circuit breaker. Không retry vô hạn một lỗi cấu hình sai.

### Retry-After và provider guidance

Tôn trọng retry-after khi provider cung cấp. Nếu provider có polling interval riêng, adapter cần tuân theo để tránh API polling quá dày và làm tăng throttling.

## 16. Quota, capacity và approval là trạng thái workflow

Resource chưa được tạo có thể do quota, budget hoặc approval chứ không phải lỗi provider. UI phải nói đúng nguyên nhân và route tới owner có thể xử lý.

### Phân biệt các trường hợp

- Quota hard limit: provider từ chối; cần tăng quota hoặc chọn profile khác.
- Capacity transient: region/zone tạm hết capacity; có thể retry hoặc chọn placement hợp lệ.
- Budget guardrail: policy giữ operation để review cost.
- Approval pending: cần người có authority.
- Policy denied: request không được phép.
- Provider outage: dependency không sẵn sàng.
- Platform capacity: worker pool hoặc broker nội bộ quá tải.

### Không tự chuyển sang cấu hình yếu hơn

Nếu production database không đủ quota, không tự tạo instance nhỏ hơn, public endpoint hoặc backup thấp hơn để hoàn tất nhanh. Thay đổi profile/plan phải được người có authority chấp thuận và policy re-evaluate.

### Capacity workflow

Operation cần owner, requested capacity, target region/profile, quota request reference, expiry và next action. Khi quota được cấp, revalidate request/plan trước khi resume.

## 17. Partial failure: resource đã tạo nhưng capability chưa hoàn tất

Một workflow có thể tạo database nhưng lỗi khi attach network hoặc cấu hình backup. Developer cần biết resource đã tồn tại và liệu có thể sử dụng hay không.

### Ví dụ step outcomes

| Step | Outcome | Ý nghĩa |
|---|---|---|
| Create database | Succeeded | Instance tồn tại |
| Enable encryption | Succeeded | Encryption được xác minh |
| Attach private endpoint | Failed | Chưa được phép dùng theo profile |
| Configure backup | Pending | Readiness chưa đạt |
| Create access binding | NotStarted | Runtime chưa có quyền |

Operation nên ở Partial hoặc RecoveryRequired. Resource có thể ở Configuring/Degraded và không được publish connection details cho workload nếu policy yêu cầu private access/backup trước.

### Recovery options

- Resume từ step thất bại sau khi remediation.
- Retry step nếu action idempotent.
- Reconcile provider state trước khi lặp.
- Compensation resource riêng của operation nếu không thể tiếp tục.
- Escalate manual recovery nếu side effect không thể tự động đảo ngược.

### Giữ lại evidence

Lưu completed step outputs, resource ID, provider request IDs, failed condition, retry history và owner. Không yêu cầu developer submit request mới để tái tạo toàn bộ workflow.

## 18. Cancellation và compensation

Client có thể muốn hủy operation khi chờ quá lâu. Hủy operation không có nghĩa provider resource đã tự biến mất.

### Cancellation semantics

- Trước khi worker claim: có thể hủy an toàn.
- Khi worker đang chạy: gửi cancel signal và kiểm tra step hỗ trợ cancellation.
- Sau provider submission: dùng provider cancel API nếu có; nếu không phải chờ/đối chiếu.
- Sau khi resource tạo: cần cleanup workflow riêng có authorization.
- Với shared resource: không tự xóa.
- Khi đã có data: cần retention/backup/approval trước destructive cleanup.

### State rõ ràng

Dùng Cancelling, Cancelled, CancelRequested hoặc CleanupRequired tùy semantics. Không chuyển Cancelled chỉ vì client gửi DELETE operation. Ghi các resource còn tồn tại và action cần xử lý.

### Compensation không phải rollback transaction

Compensation là action mới, có thể thất bại và cần audit/authorization riêng. Ví dụ xóa namespace sau khi tạo repo không có nghĩa repo cũng bị xóa; cleanup phải xét ownership và dependency.

## 19. Reconciliation khi provider outcome chưa rõ

Reconciliation giải quyết trường hợp provider request timeout, event mất hoặc worker crash sau side effect.

### Reconcile loop

1. Đọc operation/step và provider request reference.
2. Query provider theo job ID, idempotency token hoặc deterministic resource reference.
3. Xác định resource có tồn tại không.
4. Đọc observed generation, conditions và configuration.
5. So sánh với desired plan và step postconditions.
6. Phân loại NotSubmitted, InProgress, Succeeded, Partial, Failed hoặc Unknown.
7. Update operation bằng state version guard.
8. Resume/retry/recover theo error classification.
9. Ghi audit event và notification.
10. Đưa conflict không giải quyết được tới operator.

### Không kết luận NotFound quá sớm

Provider inventory có thể eventual consistent. Một lần query không thấy resource chưa chắc resource không tồn tại. Dùng provider contract, retry window, request reference và lookup có backoff. Khi hết deadline vẫn không rõ, chuyển Unknown/ManualReview.

### Reconciliation phải độc lập với worker

Worker có thể crash hoặc queue bị hỏng. Một reconciler định kỳ nên tìm operation stale, lease expired, provider jobs chưa terminal và resources không khớp desired state.

## 20. Dependency readiness và thứ tự thực thi

Resource có thể được tạo thành công nhưng chưa sẵn sàng vì dependency khác chưa hoàn tất. Readiness phải xét cả resource và quan hệ giữa các resource.

### Ví dụ dependency chain

~~~mermaid
flowchart TD
    N["Private network Ready"] --> DB["Database Created"]
    DB --> E["Encryption and backup configured"]
    E --> A["Access binding created"]
    A --> C["Connection check"]
    C --> R["Database Ready"]
    ID["Workload identity Ready"] --> A
    R --> S["Service deployable"]
~~~

### Dependency contract

Mỗi dependency cần stable reference, required condition, freshness TTL, owner và timeout. Nếu database Ready nhưng workload identity chưa Ready, capability “application can connect” vẫn chưa Ready.

### Không chờ một status chung

Một resource có thể có nhiều conditions độc lập. UI hiển thị condition chưa đạt và dependency owner. Orchestrator chỉ chạy downstream step khi preconditions được xác minh, không dựa trên một badge tổng quát.

## 21. Sự cố 1: API trả Accepted nhưng queue không có message

### Triệu chứng

Developer nhận operation ID và portal hiển thị Queued. Operation không tiến triển; không có worker attempt, queue depth vẫn bằng 0 và không có provider request ID.

### Nguyên nhân gốc

- Operation record được commit nhưng queue publish thất bại.
- API trả 202 trước khi lưu operation/outbox bền vững.
- Publisher bị crash sau broker ack nhưng trước khi đánh dấu outbox delivered.
- Consumer subscription sai hoặc worker pool không hoạt động.
- Dead-letter queue không có alert/owner.

### Khôi phục

1. Tìm operation và outbox event theo operation ID.
2. Kiểm tra publisher lag, broker acknowledgement và consumer subscription.
3. Nếu outbox chưa delivered, publish lại cùng event ID.
4. Nếu message đã vào DLQ, phân loại lỗi trước khi replay.
5. Xác minh worker claim step và state version.
6. Cập nhật operation timeline và thông báo requester.

### Phòng ngừa

Persist operation và outbox intent trước acceptance. Dùng idempotent publisher/consumer, queue lag alert, DLQ owner và reconciler tìm operation bị kẹt ở Queued quá SLA.

## 22. Sự cố 2: provider đã tạo resource nhưng worker timeout và retry tạo bản trùng

### Triệu chứng

Worker gọi provider create database. Request timeout trước khi response về. Worker retry với request mới, provider tạo thêm instance thứ hai. Catalog chỉ tham chiếu một instance và chi phí tăng.

### Nguyên nhân gốc

- Provider timeout bị coi là definitive failure.
- Không dùng idempotency token/deterministic resource name.
- Worker không lookup provider trước retry.
- Operation không lưu provider request ID hoặc desired resource key.
- Queue redelivery tạo execution song song.

### Khôi phục

- Dừng retry và concurrency cho operation.
- Query provider theo request ID, tags và deterministic name.
- Xác định resource canonical và owner/consumer.
- Đánh giá data/traffic trước khi cleanup duplicate.
- Xóa resource dư theo destructive approval và retention policy.
- Cập nhật resource mapping và ghi cost/incident evidence.

### Phòng ngừa

Unknown outcome phải chuyển Reconciling. Retry create chỉ sau lookup và khi action idempotent. Gắn operation/resource tags để tìm side effect chưa được ghi vào catalog.

## 23. Sự cố 3: database tồn tại nhưng service vẫn không kết nối được

### Triệu chứng

Provider console cho thấy database Available. API IDP báo Success. Ứng dụng deploy xong nhưng connection timeout vì private endpoint chưa attach, firewall chưa cho phép workload hoặc identity binding chưa có.

### Nguyên nhân gốc

- Adapter map provider Available thành Ready.
- Readiness chỉ kiểm tra resource existence.
- Dependency graph thiếu network/identity/access binding.
- Portal công bố connection endpoint trước khi security conditions đạt.
- Không có end-to-end connection test.

### Khôi phục

1. Đặt capability state là Configuring/Degraded, ngừng downstream release nếu cần.
2. Kiểm tra network attachment, DNS, route, firewall và workload identity.
3. Reconcile các access binding và credential.
4. Chạy connection test từ workload identity/environment thực.
5. Chỉ chuyển Ready khi tất cả required conditions đạt.
6. Cập nhật readiness profile và adapter contract.

### Phòng ngừa

Readiness theo capability phải kiểm tra cả resource và consumer path. Provider Available chỉ là một condition; connection check và policy conditions là evidence riêng.

## 24. Sự cố 4: quota thiếu nhưng portal báo lỗi chung và developer submit liên tục

### Triệu chứng

Provider từ chối tạo cluster/database vì quota. Portal chỉ hiện “Provisioning failed”. Developer thử lại nhiều lần và tạo nhiều operation đang chờ, gây thêm tải và khó kiểm soát capacity.

### Nguyên nhân gốc

- Adapter không chuẩn hóa quota/capacity error.
- Không route request tới quota owner.
- Retry policy áp dụng cho permanent/quota failure.
- UI không hiển thị next action hoặc retry eligibility.
- Không có rate limit/idempotency ở client/API.

### Khôi phục

- Phân loại error code thành QuotaExceeded/CapacityUnavailable.
- Dừng retry tự động với lỗi quota hard.
- Gộp duplicate requests theo idempotency/business key.
- Route quota request tới platform capacity owner.
- Khi quota được cấp, revalidate plan và resume operation.
- Cập nhật requester về profile/region hợp lệ nếu có.

### Phòng ngừa

Error contract phải phân biệt quota, transient capacity, throttling và policy denial. Dashboard theo dõi quota headroom, blocked operations và queue age.

## 25. Sự cố 5: portal hiển thị Ready dù readiness observer đã ngừng cập nhật

### Triệu chứng

Một resource vẫn có badge xanh trong portal dù observer đã lỗi từ nhiều giờ. Provider resource bị degraded và health check không còn chạy.

### Nguyên nhân gốc

- UI giữ last-known Ready không kèm observedAt.
- Observer pipeline lỗi nhưng không có freshness alert.
- Operation success bị dùng làm runtime status lâu dài.
- Không có Unknown/Stale state.
- Readiness conditions không có TTL.

### Khôi phục

1. Đánh dấu observation là Stale/Unknown khi quá freshness window.
2. Khôi phục observer và kiểm tra provider/health sources.
3. Reconcile current resource state.
4. Cập nhật portal/API và thông báo owner nếu trạng thái degraded.
5. Kiểm tra workflow nào đã dựa trên stale Ready.
6. Đánh giá impact và mở incident nếu production action bị ảnh hưởng.

### Phòng ngừa

Readiness là observation có timestamp, source và TTL. Observer heartbeat, sync lag và stale condition cần SLO/alert. Last-known-good phải được trình bày rõ là dữ liệu cũ.

## 26. Runbook xử lý operation không tiến triển

### Triage theo operation ID

1. Xác nhận operation tồn tại, requester/tenant và current state.
2. Xác định state age, deadline và step đầu tiên chưa hoàn tất.
3. Kiểm tra outbox, queue, worker lease và attempt history.
4. Tìm provider request/job/resource reference.
5. Xác minh provider state trực tiếp nếu outcome chưa rõ.
6. Phân loại lỗi: validation, approval, quota, queue, worker, provider, verification.
7. Kiểm tra idempotency và duplicate side effects trước retry.
8. Chọn wait, retry, resume, reconcile, compensate hoặc manual recovery.
9. Gán owner/ETA và thông báo requester.
10. Xác minh postconditions và cập nhật resource catalog.
11. Kiểm tra các operation phụ thuộc.
12. Đóng incident sau khi operation/resource state nhất quán.

### Câu hỏi bắt buộc trước retry

- Side effect có thể đã xảy ra chưa?
- Provider có idempotency token hoặc request lookup không?
- Resource có tồn tại dưới tên/reference khác không?
- Action có destructive hoặc non-idempotent không?
- Có approval/credential còn hiệu lực không?
- Dependency và quota đã sẵn sàng chưa?
- Retry có thể tạo chi phí hoặc ảnh hưởng consumer khác không?

Nếu chưa trả lời được, reconcile trước khi retry.

## 27. Kiểm thử API asynchronous và provisioning

Test cần chứng minh acceptance durable, operation tracking đúng, provider outcome được xác minh và retry không tạo duplicate.

### Ma trận API/operation

| Case | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| O01 | POST hợp lệ | 202 + operation ID + status URL |
| O02 | Operation persist lỗi | Không trả Accepted |
| O03 | Outbox publish chậm | Operation vẫn theo dõi được |
| O04 | Cùng idempotency key/request | Trả cùng operation |
| O05 | Cùng key/request khác | Conflict |
| O06 | Client timeout rồi retry | Không tạo operation/resource trùng |
| O07 | Unauthorized status lookup | Không lộ operation của tenant khác |
| O08 | State transition không hợp lệ | Bị reject và audit |

### Ma trận worker/provider/readiness

| Case | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| P01 | Duplicate queue delivery | Một logical side effect |
| P02 | Worker crash sau provider create | Reconciler tìm resource |
| P03 | Provider timeout outcome unknown | Lookup trước retry |
| P04 | Provider trả Accepted | Operation ở WaitingProvider |
| P05 | Resource Created nhưng config thiếu | Không Ready |
| P06 | Provider status enum unknown | Không map thành Ready |
| P07 | Quota hard failure | Stop retry, route owner |
| P08 | Rate limit 429 | Backoff/jitter theo provider |
| P09 | Readiness observer stale | Unknown/Stale |
| P10 | Network/identity dependency chưa Ready | Downstream step không chạy |
| P11 | Cancel sau provider submission | State phản ánh cancellation/cleanup thực |
| P12 | Partial resource creation | RecoveryRequired và giữ resource refs |
| P13 | Duplicate resource tồn tại | Conflict/reconcile, không tạo thêm |
| P14 | Provider delete ngoài operation | Resource status được cập nhật |
| P15 | Cross-tenant resource reference | Authorization deny |
| P16 | Ready condition hết TTL | Reverification trước action nhạy cảm |

### End-to-end test

Trong sandbox provider, gửi create request, nhận operation ID, kiểm tra outbox/queue, chạy worker, quan sát provider job, verify resource/config/network/access, xác nhận Ready, sau đó thử duplicate request và provider drift. Test phải chứng minh portal không báo Ready trước khi postconditions đạt.

## 28. Metrics và SLO cho asynchronous provisioning

Đừng đo thành công bằng tỷ lệ HTTP 202. Đo toàn bộ thời gian từ acceptance tới resource Ready và khả năng xử lý operation lỗi.

| Metric | Cách đo | Ý nghĩa |
|---|---|---|
| Acceptance durability | Accepted operations có durable operation/outbox | Request không bị mất |
| Time to first worker | Accepted tới worker claim | Queue/worker health |
| Queue age p95 | Tuổi message chưa xử lý | Backlog |
| Provider submission latency | Worker call tới provider ack | Adapter/provider performance |
| Provisioning duration p50/p95 | Accepted tới provider Created | Tốc độ tạo |
| Time to Ready p50/p95 | Accepted tới verified Ready | Thời gian nhận giá trị |
| First-attempt success | Operation Ready không retry | Chất lượng workflow |
| Retry/duplicate rate | Attempts và duplicate side effects | Idempotency |
| Unknown outcome count | Provider outcome chưa xác định | Reconciliation gap |
| Partial failure backlog | Operation Partial/RecoveryRequired theo age | Recovery toil |
| Readiness verification latency | Created tới Ready | Configuration/dependency bottleneck |
| False Ready rate | Portal Ready nhưng postcondition fail | Độ tin cậy trạng thái |
| Queue/DLQ backlog | Message age/count | Delivery health |
| Quota blocked duration | Thời gian operation chờ quota | Capacity planning |
| Manual recovery rate | Operation cần operator can thiệp | Automation gap |

### SLO cần phân tầng

Đặt mục tiêu riêng cho acceptance durability, queue dispatch, provider provisioning và readiness theo resource profile. Không cam kết mọi database Ready trong một thời gian nếu provider quota/region không được kiểm soát. Công bố percentile, exclusions và dependency limitations.

### Alert theo triệu chứng

Alert khi operation Queued quá lâu, worker lease stale, DLQ tăng, provider outcome Unknown quá deadline, false Ready xuất hiện, readiness observer stale hoặc RecoveryRequired backlog vượt ngưỡng. Alert cần owner/runbook và correlation reference.

## 29. Lộ trình cải thiện API provisioning

### Giai đoạn A — Sửa semantics và visibility

- Tách Accepted khỏi Created/Ready trong API/UI.
- Thêm operation ID, status endpoint và timeline.
- Chuẩn hóa operation/resource references và error codes.
- Hiển thị last updated, owner và next action.
- Đo baseline queue age và time-to-ready.

**Đầu ra:** Developer theo dõi được request sau khi API trả response.

### Giai đoạn B — Bảo đảm durable execution

- Persist operation và transactional outbox.
- Dùng idempotency key và provider request reference.
- Thêm worker lease, fencing và concurrency limits.
- Phân loại retryable/permanent/unknown outcomes.
- Thêm DLQ, backoff, jitter và queue alerts.

**Đầu ra:** Request không mất và retry không tạo side effect trùng.

### Giai đoạn C — Readiness và recovery

- Chuẩn hóa provider status mapping.
- Định nghĩa postconditions theo capability profile.
- Tách desired/observed/health/Ready.
- Thêm observer và periodic reconciler.
- Xử lý partial failure, cancellation và compensation.
- Diễn tập provider timeout, quota và worker crash.

**Đầu ra:** Ready dựa trên evidence và operation có recovery path.

### Giai đoạn D — Productize và cải tiến

- Đặt SLO cho queue, provisioning và time-to-ready.
- Tích hợp quota/capacity workflow và approval.
- Mở rộng metrics, audit, dashboard và runbooks.
- Tối ưu theo bottleneck và developer feedback.
- Version API/adapter contracts và migration.

**Đầu ra:** Provisioning trở thành capability có thể tin cậy và vận hành.

## 30. Checklist nghiệm thu: API accepted không bị nhầm với resource Ready

- [ ] API contract giải thích rõ HTTP 200/202 và semantics acceptance.
- [ ] Accepted chỉ trả khi operation/outbox intent đã được persist bền vững.
- [ ] Response có operation ID, status URL, correlation ID và resource reference khi biết.
- [ ] Operation và resource có identity/lifecycle riêng.
- [ ] State machine có Submitted, Queued, Running, WaitingProvider, Verifying, Succeeded, Partial, Failed và RecoveryRequired.
- [ ] Client không thể tự chuyển operation sang Ready/Succeeded.
- [ ] Provider-specific Accepted/Creating/Available/Failed được map theo contract.
- [ ] Unknown provider outcome được reconcile trước retry.
- [ ] Resource Created, Configured, Healthy và Ready được phân biệt.
- [ ] Readiness conditions có source, observedAt, generation và evidence.
- [ ] Readiness profile phù hợp dev/staging/production và capability tier.
- [ ] Desired state tách khỏi observed state và runtime health.
- [ ] Health/readiness có freshness TTL và stale behavior.
- [ ] Idempotency key scope theo tenant/caller/operation và request fingerprint.
- [ ] Provider calls dùng idempotency token hoặc lookup-before-create.
- [ ] Timeout được phân loại theo client/API/queue/worker/provider/observer.
- [ ] Queue/outbox có durable delivery, deduplication và DLQ owner.
- [ ] Worker claim có lease, heartbeat, fencing và state version guard.
- [ ] Retry có classification, backoff, jitter, maximum attempts và total deadline.
- [ ] Quota/capacity/approval là workflow state có owner và next action.
- [ ] Không tự giảm profile/security settings để vượt quota.
- [ ] Partial failure lưu resource refs và recovery checkpoint.
- [ ] Cancellation không tuyên bố hoàn tất khi provider side effect còn tồn tại.
- [ ] Compensation có authorization và kiểm tra shared resource.
- [ ] Reconciler tìm operation stale, unknown provider outcomes và orphan resources.
- [ ] Dependency readiness được xác minh trước downstream step.
- [ ] Portal hiển thị timeline, state age, owner, error và next action.
- [ ] Metrics đo acceptance durability, queue age, time-to-ready, false Ready và recovery.
- [ ] Tests bao gồm duplicate, timeout, worker crash, quota, provider lag, partial failure và stale observer.
- [ ] Có runbook cho stuck operation, unknown outcome, duplicate resource và readiness failure.

### Kết luận

**API báo tiếp nhận thành công nhưng tài nguyên không được tạo hoặc chưa sẵn sàng** thường xuất phát từ việc đồng nhất acceptance với completion. Trong một IDP bất đồng bộ, request có thể đã được lưu, queue đã nhận message hoặc provider đã trả Accepted trong khi resource vẫn chưa tồn tại, chưa cấu hình xong hoặc chưa đáp ứng điều kiện sử dụng.

Một thiết kế đáng tin cậy cần **operation reference, durable queue/outbox, idempotency, worker lease, provider status mapping, retry classification, partial-failure recovery, desired/observed separation, readiness postconditions, reconciliation và time-to-ready SLO**. Khi API nói rõ request đang ở bước nào và chỉ công bố Ready sau khi có evidence, developer có thể tự phục vụ mà vẫn biết chính xác tài nguyên đã được tạo, cấu hình và xác minh tới đâu.



