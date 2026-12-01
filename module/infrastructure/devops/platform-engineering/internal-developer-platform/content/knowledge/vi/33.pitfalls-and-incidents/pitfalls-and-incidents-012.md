# Chẩn đoán theo yêu cầu, danh tính, công việc và trạng thái nhà cung cấp

Trong Internal Developer Platform (IDP), một thao tác tạo service, cấp database, dựng namespace hoặc triển khai workload thường đi qua nhiều thành phần. Developer gửi yêu cầu từ portal hoặc CLI; hệ thống xác thực danh tính và quyền; policy engine đánh giá guardrail; workflow engine tạo job; worker gọi API của cloud provider hoặc runtime platform; sau đó IDP đồng bộ kết quả về service catalog và hiển thị trạng thái cho người dùng.

Khi thao tác thất bại, thông báo như “Provisioning failed” chỉ cho biết kết quả cuối cùng mà giao diện nhìn thấy. Nó chưa chỉ ra request bị từ chối ngay từ đầu, identity thiếu quyền, job không được worker nhận, provider trả lỗi, hay tài nguyên đã tạo thành công nhưng bước đồng bộ trạng thái bị lỗi. Chẩn đoán hiệu quả phải lần theo toàn bộ chuỗi và dùng bằng chứng ở từng ranh giới.

Bài học này trình bày cách điều tra theo bốn lớp: **request**, **identity**, **job/workflow** và **provider state**. Mục tiêu là giúp developer và platform operator xác định đúng lớp gây lỗi, giữ nguyên bằng chứng, chọn hành động khôi phục an toàn và tránh tạo tài nguyên trùng khi retry.

## 1. Mô hình chẩn đoán xuyên suốt

Một yêu cầu self-service thường đi qua luồng sau:

~~~mermaid
flowchart LR
    U[Developer / CLI] --> G[Portal / API Gateway]
    G --> R[Request validation]
    R --> I[Identity and authorization]
    I --> P[Policy decision]
    P --> W[Workflow / job queue]
    W --> X[Worker / adapter]
    X --> C[Cloud or runtime provider]
    C --> S[Provider resource state]
    S --> D[Reconciliation / catalog update]
    D --> V[Portal status and output]
~~~

Mỗi thành phần trả lời một câu hỏi khác nhau:

| Lớp | Câu hỏi cần trả lời | Bằng chứng chính |
|---|---|---|
| Request | IDP đã nhận đúng yêu cầu và tạo operation chưa? | Request ID, payload đã chuẩn hóa, validation result, API response |
| Identity | Ai thực hiện và principal đó có quyền với resource/scope này không? | Subject, tenant, claims, role binding, authorization decision |
| Job/workflow | Công việc đã được lập lịch, worker nhận và thực thi đến bước nào? | Job ID, workflow run ID, queue state, attempt, step history |
| Provider state | Provider đã nhận lệnh và tài nguyên hiện ở trạng thái nào? | Provider operation ID, resource ID, provider status, audit event |
| Reconciliation | IDP đã phản ánh đúng trạng thái provider chưa? | Sync cursor, reconciliation run, catalog record, last observed time |

Không suy luận trạng thái của một lớp từ trạng thái của lớp khác. API trả HTTP 202 chỉ chứng minh request đã được chấp nhận để xử lý bất đồng bộ; nó không chứng minh job đã chạy hoặc tài nguyên đã được tạo. Job chuyển sang Succeeded cũng chưa chắc catalog đã được cập nhật nếu bước đồng bộ nằm sau worker.

### 1.1. Phân biệt trạng thái request, job và resource

Một thao tác có thể có ba state machine độc lập:

- Request: Received → Validated → Accepted hoặc Rejected.
- Job: Queued → Running → WaitingForProvider → Succeeded, Failed, Cancelled hoặc TimedOut.
- Resource: Absent → Creating → Active, Degraded, Deleting hoặc Deleted.

Các state này liên hệ với nhau nhưng không nhất thiết chuyển cùng thời điểm. Ví dụ, request có thể Accepted, job đang WaitingForProvider, còn resource chưa xuất hiện trong catalog. Đây có thể là trạng thái bình thường trong lúc provider xử lý.

### 1.2. Xác định nguồn sự thật theo lớp

- IDP API là nguồn sự thật cho request record và validation result.
- Identity provider cùng policy decision log là nguồn xác minh subject, claims và quyết định quyền.
- Workflow engine là nguồn sự thật cho trạng thái job, step và retry attempt.
- Provider API/audit log là nguồn xác minh operation và resource phía hạ tầng.
- Catalog/reconciliation service là nguồn hiển thị trạng thái đã đồng bộ cho developer.

Catalog có thể trễ hơn provider. Log worker có thể thiếu thông tin về provider nếu adapter không ghi correlation ID. Khi có mâu thuẫn, so sánh timestamp và identifier tại từng hệ thống thay vì chọn một dashboard làm nguồn duy nhất.

### 1.3. Triệu chứng không phải nguyên nhân

| Triệu chứng nhìn thấy | Các khả năng cần kiểm tra |
|---|---|
| Nút Create báo lỗi ngay | Request validation, authentication, authorization, policy |
| Request Accepted nhưng không tiến triển | Queue, scheduler, worker capacity, workflow lock |
| Job Failed | Step cụ thể, adapter, dependency, timeout, provider response |
| Provider có resource nhưng portal báo Pending | Callback, polling, reconciliation, catalog write |
| Resource tạo rồi biến mất | Lifecycle controller, cleanup policy, TTL, drift remediation |
| Retry tạo resource thứ hai | Idempotency key, provider request token, duplicate job |
| Chỉ một team gặp lỗi | Team binding, quota, scope, configuration hoặc tenant mapping |
| Nhiều team cùng gặp lỗi | Shared identity, policy service, queue, provider region hoặc platform outage |

## 2. Bắt đầu từ request record

Request là điểm vào có thể xác định chính xác thao tác mà developer đã yêu cầu. Trước khi kiểm tra worker hoặc provider, xác nhận IDP có nhận được yêu cầu và lưu record hay không.

### 2.1. Thu thập request identifiers

Các identifier thường gặp:

- Request ID: định danh lần gửi yêu cầu qua API.
- Operation ID: định danh thao tác nghiệp vụ kéo dài, có thể sống qua nhiều lần polling.
- Correlation ID: nối log giữa các service trong cùng một luồng.
- Trace ID: nối các span trong distributed tracing.
- Idempotency key: nhận diện các lần gửi lại cùng một ý định để tránh thực thi trùng.
- Actor/subject ID: định danh principal thực hiện.
- Resource intent ID: định danh tài nguyên đích trước khi provider cấp resource ID.

Tên trường tùy implementation. Service catalog và support documentation cần nói rõ identifier nào developer có thể nhìn thấy và cách tra cứu.

Không dùng request ID thay cho resource ID. Request có thể tạo nhiều resource; một resource có thể được cập nhật qua nhiều operation. Cần giữ quan hệ parent-child giữa các identifier.

### 2.2. Xác nhận request đã tới API

Kiểm tra:
1. Timestamp và timezone của lần gửi.
2. Endpoint, method và API version.
3. HTTP status và response body đã được redaction.
4. Request ID/operation ID có được trả về không.
5. Payload có được validate và normalize không.
6. Request có bị từ chối trước khi tạo operation không.
7. Có duplicate submission hoặc idempotency conflict không.

Nếu không có request record và gateway access log cũng không có entry, kiểm tra client, DNS, network, proxy và API endpoint. Nếu gateway có request nhưng application không có record, kiểm tra routing, authentication middleware, rate limit và service availability.

### 2.3. Phân biệt lỗi đồng bộ và bất đồng bộ

| Kết quả API | Ý nghĩa thường gặp | Bước tiếp theo |
|---|---|---|
| 2xx với resource representation | Thao tác đồng bộ đã trả representation; vẫn cần xác minh resource state | Đọc resource và trạng thái thực tế |
| 202 Accepted | Request được nhận để xử lý sau | Lấy operation ID và theo dõi job |
| 400 Bad Request | Payload, schema hoặc field không hợp lệ | Đọc field-level validation error |
| 401 Unauthorized | Thiếu hoặc không hợp lệ credential | Kiểm tra authentication/session/token |
| 403 Forbidden | Principal đã được nhận diện nhưng không được phép hoặc bị policy chặn | Kiểm tra authorization/policy decision |
| 404 Not Found | Endpoint, resource, scope hoặc identifier không tồn tại/không nhìn thấy | Xác minh API version, tenant và scope |
| 409 Conflict | Resource hoặc operation đang ở trạng thái xung đột | Kiểm tra existing operation/resource và idempotency |
| 422 Unprocessable Entity | Dữ liệu đúng cú pháp nhưng không đáp ứng quy tắc nghiệp vụ | Kiểm tra constraint và policy explanation |
| 429 Too Many Requests | Rate limit/quota ở API layer | Đọc Retry-After và giới hạn áp dụng |
| 5xx | API hoặc dependency gặp lỗi | Dùng request ID để tra server/dependency logs |

HTTP status chỉ là tín hiệu ban đầu. Một số API dùng 200 để trả operation state Failed; cần đọc schema response thay vì chỉ dựa vào status code.

### 2.4. Đọc payload đã chuẩn hóa

Portal có thể gửi biểu mẫu, nhưng API thường chuyển thành một intent chuẩn hóa. Kiểm tra các field có ý nghĩa:
- Resource type và plan/tier.
- Environment, region và account/project scope.
- Owner team, service identifier và cost center.
- Requested size, quota class và network profile.
- Template/version hoặc platform capability version.
- Policy inputs và approval reference.
- Desired name, tags, labels và lifecycle settings.

So sánh payload đã chuẩn hóa với ý định người dùng. Một default sai, mapping environment sai hoặc region bị thay đổi có thể khiến provider trả lỗi dù form nhìn hợp lệ.

Không đưa raw payload chứa secret, token hoặc dữ liệu cá nhân vào ticket/log thông thường. Dùng bản đã redaction và lưu evidence nhạy cảm trong kho được kiểm soát.

### 2.5. Kiểm tra idempotency và duplicate submission

Developer có thể nhấn Create nhiều lần vì portal chưa phản hồi. CLI hoặc client cũng có thể retry khi gặp timeout. Hãy xác định:
- Các request có cùng idempotency key không?
- IDP có trả lại operation cũ hay tạo operation mới?
- Idempotency key được lưu trong bao lâu?
- Key có gắn với actor, endpoint và payload hash không?
- Nếu cùng key nhưng payload khác, API trả conflict hay ghi đè?
- Provider adapter có dùng client request token tương ứng không?

Không gửi lại request tạo resource chỉ vì portal đang Pending. Trước tiên tra operation ID và provider state để xác định lần thực thi trước đã tạo tài nguyên hay chưa.


## 3. Chẩn đoán danh tính và quyền truy cập

Identity lỗi thường xuất hiện ở bước đầu, nhưng có thể xảy ra cả khi worker gọi provider. Cần phân biệt người dùng được xác thực với principal được ủy quyền và credential mà worker sử dụng.

### 3.1. Authentication, authorization và policy decision

- Authentication trả lời: principal là ai và credential có hợp lệ không?
- Authorization trả lời: principal có quyền thực hiện action trên resource/scope này không?
- Policy decision trả lời: action có đáp ứng các guardrail, constraint và điều kiện tổ chức không?
- Delegation trả lời: service/worker được phép hành động thay principal trong phạm vi nào?

Một token hợp lệ không tự động cấp quyền tạo resource. Một role có quyền Create cũng có thể bị policy từ chối do environment, region, data classification, quota hoặc approval requirement.

### 3.2. Kiểm tra principal context

Thu thập các trường không nhạy cảm:
- Subject/principal ID.
- Issuer và audience.
- Tenant/organization.
- Team/group membership.
- Role và permission binding.
- Environment/resource scope.
- Token issue/expiry time.
- Authentication method và session context.
- Delegation/impersonation context nếu có.

Không yêu cầu developer gửi access token hoặc refresh token. Nếu cần xác minh token, dùng introspection hoặc identity logs trong công cụ nội bộ có quyền phù hợp.

### 3.3. Phân biệt user identity và workload identity

Luồng provisioning có thể sử dụng hai principal:
1. User principal để xác định ai yêu cầu và quyền nghiệp vụ.
2. Workload/service principal để worker gọi provider API.

Cần kiểm tra mapping giữa hai identity:
- User có được phép yêu cầu loại resource không?
- Operation có ghi lại actor gốc không?
- Worker sử dụng service principal đúng environment/tenant không?
- Credential của worker có đúng scope và chưa hết hạn không?
- Provider audit log có ghi đúng delegated actor hoặc service principal không?
- Secret rotation có được cập nhật tới worker đang chạy không?

Không dùng credential cá nhân của developer làm credential dài hạn cho worker. Điều đó làm mất khả năng audit, khó thu hồi và khiến quyền của platform phụ thuộc vòng đời tài khoản cá nhân.

### 3.4. Đọc authorization và policy decision log

Một decision record hữu ích nên cho biết:
- Decision: Allow, Deny hoặc NotApplicable.
- Subject và action.
- Resource/scope.
- Policy/rule ID và version.
- Input attributes được sử dụng.
- Reason code hoặc explanation.
- Timestamp.
- Decision ID/correlation ID.

Ví dụ:

~~~json
{
  "decisionId": "dec-7f31",
  "decision": "Deny",
  "subject": "user:team-42",
  "action": "database.create",
  "resource": "environment:production",
  "policy": {
    "id": "production-resource-approval",
    "version": "12"
  },
  "reason": "APPROVAL_REQUIRED",
  "correlationId": "corr-91ac"
}
~~~

Đây là ví dụ minh họa. Decision log phải tránh lưu credential hoặc dữ liệu nhạy cảm không cần thiết.

### 3.5. Lỗi identity thường gặp

| Triệu chứng | Khả năng | Cách xác minh |
|---|---|---|
| 401 ngay khi gửi | Token hết hạn, sai audience/issuer, session revoked | Identity provider log, token metadata |
| 403 với một team | Thiếu team membership hoặc role binding | Group sync, RBAC binding, effective permissions |
| User thấy service nhưng không tạo được | Catalog visibility khác provisioning permission | Kiểm tra read permission và create action riêng |
| Một environment bị từ chối | Scope hoặc environment policy | Decision ID, policy version và input attributes |
| Worker bị provider từ chối | Workload identity thiếu role hoặc sai tenant | Provider audit log và service principal binding |
| Lỗi bắt đầu sau rotation | Worker vẫn dùng credential cũ hoặc secret version không đồng bộ | Secret version, mount/cache, refresh behavior |
| Chỉ một region thất bại | Role assignment hoặc trust relationship khác region/account | Provider identity scope và regional configuration |

### 3.6. Quy trình xác minh quyền an toàn

1. Lấy subject ID từ request record.
2. Xác định action và resource scope.
3. Đọc decision record đúng timestamp.
4. Kiểm tra policy version và attribute inputs.
5. So sánh effective permission với role/group binding.
6. Nếu worker gọi provider, kiểm tra workload identity riêng.
7. Chỉ thay đổi binding hoặc policy qua quy trình có audit.
8. Gửi lại một request kiểm chứng sau khi quyền được sửa.

Không khắc phục 403 bằng cách cấp Owner/Administrator tạm thời cho toàn team. Hãy sửa đúng binding, scope hoặc policy input gây từ chối.


## 4. Chẩn đoán job và workflow bất đồng bộ

Sau khi request được chấp nhận, IDP thường tạo job hoặc workflow để thực hiện các bước dài hạn. Job có thể chờ queue, đợi worker, gọi nhiều provider API, chờ approval hoặc retry theo backoff. Trạng thái Pending kéo dài cần được phân tích theo step và thời gian, không chỉ nhìn một cột status.

### 4.1. Theo dõi job lifecycle

Một job có thể đi qua các trạng thái:
- Queued: đã tạo nhưng chưa được worker nhận.
- Scheduled: đã được đưa vào lịch chạy.
- Running: worker đang xử lý.
- WaitingForApproval: đang chờ người có thẩm quyền.
- WaitingForProvider: provider đang xử lý operation bất đồng bộ.
- Retrying: bước thất bại tạm thời và được lên lịch thử lại.
- Succeeded: workflow đạt điều kiện hoàn tất.
- Failed: workflow kết thúc với lỗi không thể tự khôi phục.
- Cancelled: bị hủy bởi actor hoặc policy.
- TimedOut: vượt thời hạn cho phép.

Tên trạng thái khác nhau giữa các engine. Điều quan trọng là xác định trạng thái hiện tại, trạng thái trước đó, timestamp chuyển trạng thái và step đang giữ công việc.

### 4.2. Tách queue delay khỏi execution time

Thời gian hoàn tất có thể gồm:

\[
T_{total}=T_{queue}+T_{worker-start}+T_{execution}+T_{provider}+T_{reconcile}
\]

- Queue delay: thời gian từ khi job được enqueue tới khi được claim.
- Worker start delay: thời gian từ khi claim tới khi thực thi step đầu.
- Execution time: thời gian worker xử lý logic và gọi adapter.
- Provider time: thời gian provider xử lý operation.
- Reconciliation time: thời gian IDP xác minh và cập nhật catalog.

Nếu queue delay tăng, tăng timeout provider sẽ không giải quyết nguyên nhân. Nếu provider operation đã hoàn tất nhưng reconciliation chậm, restart worker có thể tạo thêm side effect.

### 4.3. Kiểm tra queue và scheduler

Với job ở Queued/Scheduled quá lâu, kiểm tra:
- Queue depth và oldest message age.
- Consumer/worker availability.
- Worker concurrency và saturation.
- Scheduler lag và dispatch error.
- Partition/tenant fairness.
- Dead-letter queue.
- Message visibility timeout và lease expiration.
- Queue routing key và capability subscription.
- Rate limit ở worker hoặc adapter.

Một queue depth thấp không bảo đảm không có job bị kẹt. Có thể một partition hoặc tenant bị starvation trong khi các partition khác vẫn chạy bình thường.

### 4.4. Kiểm tra worker và step history

Với job ở Running hoặc Retrying:
- Worker ID, version và deployment.
- Step name và attempt number.
- Start/end timestamp.
- Input/output đã redaction.
- Error class, error code và retry classification.
- External call latency.
- Lock/lease ownership.
- Heartbeat và last progress timestamp.
- Worker termination, OOM hoặc node eviction.
- Secret/config version mà worker đã tải.

Nếu heartbeat cũ nhưng job vẫn Running, xác định lease có hết hạn không và engine có cơ chế reclaim hay không. Không xóa lock hoặc sửa database state thủ công khi chưa hiểu tính idempotent của step.

### 4.5. Retry, backoff và retry storm

Retry phù hợp với lỗi tạm thời như throttling, network reset hoặc provider 5xx có thể phục hồi. Retry không phù hợp với lỗi schema, authorization deny, policy deny hoặc resource conflict chưa được xử lý.

Một chiến lược retry nên có:
- Phân loại retryable và non-retryable error.
- Exponential backoff.
- Jitter để tránh nhiều worker retry cùng lúc.
- Maximum attempts và maximum elapsed time.
- Retry budget theo provider/tenant.
- Dead-letter hoặc terminal state.
- Idempotency cho side effect.
- Alert khi retry rate tăng bất thường.

Không retry ngay lập tức vô hạn khi provider trả 429 hoặc 503. Làm vậy có thể khuếch đại outage và khiến các request khác bị throttling.

### 4.6. Job chờ approval hoặc dependency

Nếu job ở WaitingForApproval, kiểm tra approver group, approval request ID, expiry và notification delivery. Nếu job ở WaitingForProvider, cần provider operation ID và polling schedule. Nếu chờ dependency nội bộ, ghi rõ dependency name, owner và trạng thái.

Một job chờ có chủ đích phải có timeout, người chịu trách nhiệm và đường escalation. Không để job Pending vô thời hạn mà không có next action.

### 4.7. Hủy job và xử lý compensation

Cancel job không nhất thiết hủy được thao tác đã gửi tới provider. Khi workflow đã tạo resource hoặc gửi external request, cần biết:
- Provider operation có hỗ trợ cancellation không?
- Resource đã được tạo một phần chưa?
- Có cleanup/compensation step không?
- Cleanup có thể gây mất dữ liệu không?
- Job có ghi rõ side effect đã thực hiện không?
- Reconciliation có tiếp tục sau cancellation không?

Nếu provider không hỗ trợ cancel, job có thể chuyển sang CancelRequested rồi chờ operation kết thúc hoặc chạy compensation. UI cần mô tả trạng thái thực tế, tránh báo Cancelled ngay khi mới nhận lệnh hủy.

### 4.8. Ma trận lỗi job thường gặp

| Triệu chứng | Nguyên nhân có thể | Bằng chứng nên lấy |
|---|---|---|
| Queued lâu | Worker thiếu, scheduler lag, partition starvation | Queue age, consumer lag, scheduler metrics |
| Running nhưng không có progress | Worker deadlock, step timeout, lease issue | Heartbeat, worker log, step history |
| Retrying liên tục | Retry classification sai, provider throttling, transient dependency | Error code, attempt timeline, Retry-After |
| Failed ở một step | Validation, adapter mapping, provider response | Step input/output, sanitized exception |
| WaitingForApproval vô hạn | Approver mapping, notification hoặc expiry lỗi | Approval record, group membership, event |
| Job Succeeded nhưng portal Pending | Catalog update/reconciliation lỗi | Job output, catalog event, sync log |
| Cancelled nhưng resource vẫn tồn tại | External operation không cancel được hoặc cleanup chưa chạy | Provider operation/resource state, compensation log |

## 5. Chẩn đoán trạng thái phía provider

Provider là nguồn thực thi cuối cùng cho nhiều thao tác hạ tầng. IDP có thể gửi lệnh thành công nhưng provider xử lý bất đồng bộ, từ chối ở một bước sau hoặc tạo tài nguyên một phần. Vì vậy cần tra provider operation và resource state trước khi quyết định retry, cancel hay cleanup.

### 5.1. Phân biệt provider operation và resource

Provider operation mô tả một hành động như Create, Update, Attach, Deploy hoặc Delete. Resource là đối tượng được tạo hoặc thay đổi. Một operation có thể:
- Chưa được provider nhận.
- Được nhận và đang xử lý.
- Hoàn tất thành công.
- Thất bại trước khi tạo resource.
- Thất bại sau khi tạo một phần resource.
- Hoàn tất nhưng trả về warning hoặc trạng thái degraded.
- Bị hủy hoặc hết hạn nếu provider hỗ trợ.

Resource state có thể tiếp tục thay đổi sau operation. Ví dụ, API trả operation Succeeded khi resource được tạo, nhưng resource cần thêm thời gian để chuyển từ Creating sang Active hoặc Ready.

### 5.2. Lấy provider identifiers

Thu thập:
- Provider operation ID hoặc async task ID.
- Provider resource ID.
- Account, subscription, project hoặc tenant.
- Region/zone.
- Resource type và API version.
- Client request token/idempotency token.
- Provider request/correlation ID.
- Timestamp submit, accepted, completed và last observed.
- Provider status/error code.

Provider resource ID thường chỉ có sau khi tạo. Trước thời điểm đó, lưu resource intent ID và operation ID để truy vết.

### 5.3. Kiểm tra trạng thái operation

| Provider operation state | Ý nghĩa | Cách xử lý chẩn đoán |
|---|---|---|
| NotFound | Provider không tìm thấy operation theo ID/scope | Xác minh account, region, endpoint và ID đã lưu |
| Accepted/Queued | Provider đã nhận nhưng chưa bắt đầu | Kiểm tra provider queue/status và thời gian chờ |
| Running/InProgress | Provider đang thực thi | Poll theo backoff, kiểm tra progress/event |
| Succeeded/Completed | Operation hoàn tất | Đọc resource state và verify postcondition |
| Failed | Provider kết thúc với lỗi | Đọc error code, substatus và audit event |
| CancelRequested | Đã yêu cầu hủy, chưa chắc đã dừng | Theo dõi cho tới Cancelled/Completed/Failed |
| Cancelled | Provider xác nhận hủy | Kiểm tra resource/partial side effect |
| TimedOut/Unknown | IDP không xác định được kết quả cuối | Tra provider operation/resource trước khi retry |

Không diễn giải timeout phía IDP thành provider failure. Timeout chỉ có nghĩa client không nhận được kết quả trong khoảng chờ đã định.

### 5.4. Xác minh resource state

Khi provider báo operation hoàn tất:
1. Đọc resource bằng provider resource ID trong đúng account/project và region.
2. Kiểm tra state thực tế: Creating, Provisioning, Active, Failed, Degraded, Deleting hoặc Deleted.
3. Kiểm tra desired configuration và các thuộc tính quan trọng.
4. Kiểm tra tag/label, owner, network, encryption và policy metadata.
5. Đọc provider event/audit để xác định ai hoặc controller nào thay đổi resource gần nhất.
6. So sánh timestamp với job completion và catalog update.

Không chỉ kiểm tra resource tồn tại. Một database có thể tồn tại nhưng chưa reachable, chưa gắn subnet, chưa hoàn tất encryption setup hoặc chưa được cấp credential.

### 5.5. Lỗi provider thường gặp

| Error class | Ví dụ | Hướng điều tra |
|---|---|---|
| Authentication/authorization | Invalid credential, access denied | Workload identity, role, trust, token audience |
| Quota/capacity | QuotaExceeded, InsufficientCapacity | Quota scope, region capacity, resource family |
| Validation | InvalidParameter, UnsupportedConfiguration | Adapter mapping, provider API version, allowed values |
| Conflict | AlreadyExists, OperationInProgress, ResourceLocked | Existing resource, concurrent operation, lock owner |
| Throttling | TooManyRequests, RateLimited | Retry-After, concurrency, provider quota |
| Transient dependency | 5xx, service unavailable, network reset | Provider health, retry budget, backoff |
| Dependency not ready | Network, IAM, key vault, image unavailable | Dependency resource state and ordering |
| Policy/compliance | Region prohibited, SKU denied, tag required | Provider policy event and IDP policy inputs |
| Unknown outcome | Client timeout after submit | Operation ID, resource query, audit event |

### 5.6. Provider throttling và capacity

Throttling có thể áp dụng theo account, region, API operation, resource type hoặc principal. Kiểm tra:
- HTTP status và provider-specific error code.
- Retry-After hoặc rate-limit reset.
- Request rate theo tenant/account/region.
- Worker concurrency và parallelism.
- Các workflow khác đang dùng cùng quota.
- Provider service health/advisory.
- Capacity theo SKU, zone hoặc resource family.

Giảm concurrency có thể giúp phục hồi khi provider throttle. Không tăng retry rate để thử cho qua. Nếu quota đã cạn, cần thay đổi quota hoặc resource profile theo quy trình, không lặp request.

### 5.7. Provider operation timeout và unknown outcome

Nếu worker timeout sau khi gửi Create:
- Giữ nguyên operation ID và client request token.
- Query operation status bằng identifier provider trả về.
- Nếu không có operation ID, query resource theo deterministic name/tag/intent metadata và đọc audit log.
- Xác định provider đã tạo resource chưa.
- Kiểm tra có request nào khác cùng intent đang chạy không.
- Chỉ retry khi đã xác nhận operation trước không tạo side effect hoặc provider hỗ trợ idempotent retry.

Đây là tình huống nguy hiểm nhất để retry mù: client nghĩ request thất bại trong khi provider đã thực hiện xong.

## 6. Reconciliation giữa provider và IDP

Reconciliation đồng bộ trạng thái thực tế từ provider về catalog, operation record và giao diện. Khi provider và IDP khác nhau, developer có thể thấy Pending, Failed hoặc Active không đúng với tài nguyên thật.

### 6.1. Những lý do gây lệch trạng thái

- Provider callback/webhook bị mất hoặc gửi trùng.
- Polling job bị trễ hoặc hết retry budget.
- Worker xử lý event nhưng catalog write thất bại.
- Event đến sai thứ tự.
- Provider eventual consistency khiến resource chưa xuất hiện ngay sau Create.
- Catalog cache chưa refresh.
- Resource bị thay đổi ngoài IDP.
- Provider API trả partial state hoặc warning.
- Mapping provider status sang IDP status không đầy đủ.
- Reconciliation cursor/checkpoint bị lùi hoặc bỏ qua event.

### 6.2. Kiểm tra luồng đồng bộ

Theo dõi:
1. Provider operation completion timestamp.
2. Callback/webhook delivery ID và retry count.
3. Event consumer offset hoặc queue message ID.
4. Reconciliation run ID.
5. Last successful sync timestamp.
6. Catalog entity/resource ID.
7. Mapping version và state transition result.
8. Dead-letter event hoặc validation failure.

Nếu provider resource đã Active nhưng catalog vẫn Pending, xác định event có đến reconciliation service không. Nếu event đã đến nhưng bị từ chối, đọc validation/mapping error. Nếu catalog đã cập nhật nhưng portal vẫn cũ, kiểm tra cache, query filter và client refresh.

### 6.3. Eventual consistency và thời gian chờ hợp lý

Một số provider cần thời gian để resource xuất hiện trong list API hoặc để trạng thái chuyển Ready. Cần biết:
- Consistency behavior của API cụ thể.
- Polling interval và maximum wait.
- Resource lookup key ổn định.
- Điều kiện terminal success.
- Thời điểm chuyển sang Unknown/TimedOut.
- Khi nào tạo alert hoặc reconciliation task.

Không dùng một sleep cố định cho mọi provider. Poll theo backoff có giới hạn, quan sát provider status và dừng khi đạt terminal state hoặc vượt deadline.

### 6.4. Reconciliation và drift

Reconciliation có thể phát hiện resource bị thay đổi ngoài IDP:
- Owner/tag bị sửa.
- Network/security group bị thay đổi.
- SKU/size bị đổi.
- Resource bị xóa trực tiếp ở provider.
- Lifecycle policy hoặc TTL bị thay đổi.
- Resource được tạo ngoài catalog.

Xác định desired state và authoritative owner trước khi sửa drift. Nếu IDP quản lý field đó, có thể cần revert hoặc mở change request. Nếu field do consumer sở hữu, không tự động ghi đè.

### 6.5. Không sửa catalog để che provider failure

Không cập nhật catalog thành Active chỉ để portal hết Pending khi provider chưa xác nhận resource Ready. Catalog phải phản ánh trạng thái quan sát được và thời điểm quan sát. Nếu cần trạng thái tạm như Unknown hoặc SyncDelayed, hiển thị rõ để developer hiểu giới hạn dữ liệu.


## 7. Tương quan log, trace và audit event

Một chuỗi chẩn đoán đáng tin cần nối được sự kiện ở gateway, identity, policy, workflow, worker, provider và catalog. Nếu mỗi thành phần sinh identifier riêng nhưng không lưu quan hệ, điều tra sẽ tốn thời gian và dễ kết luận sai.

### 7.1. Correlation map

Một operation record nên liên kết tối thiểu:

~~~yaml
request:
  requestId: req-82d1
  operationId: op-4ac9
  correlationId: corr-91ac
  traceId: 8b9c1a
  actorId: user-42
  teamId: team-commerce
workflow:
  jobId: job-1208
  runId: run-771
  attempt: 2
provider:
  accountRef: account-prod-a
  operationId: provider-op-554
  resourceId: resource-db-981
catalog:
  entityRef: component:default/orders-db
  reconciliationRunId: reconcile-300
~~~

Ví dụ chỉ minh họa quan hệ giữa identifier. Không đưa credential hoặc account secret vào correlation map.

### 7.2. Timestamp và clock skew

Ghi timestamp theo UTC trong log máy và giữ local timezone khi hiển thị cho người dùng. Khi so sánh hai hệ thống:
- Kiểm tra NTP/clock synchronization.
- Phân biệt event time và ingestion time.
- Ghi timezone/offset của timestamp từ client.
- Không giả định thứ tự log ingestion là thứ tự thực thi.
- Dùng trace span hoặc sequence number nếu đồng hồ không đồng bộ.

Nếu provider ghi event lúc 10:05:01Z nhưng collector nhận lúc 10:05:20Z, 19 giây chênh có thể là ingestion delay, không phải operation kéo dài thêm.

### 7.3. Nội dung log hữu ích

Log tại mỗi boundary nên có:
- Timestamp.
- Service/component và version.
- Request/operation/correlation/trace ID.
- Actor/service principal ID phù hợp.
- Action/resource type/scope.
- State trước và sau.
- Step/attempt.
- Result/error class/code.
- Latency và retry delay.
- Provider operation/resource ID khi có.
- Decision ID/policy version khi liên quan.

Log không nên chứa password, bearer token, private key, secret value, raw connection string hoặc payload nhạy cảm. Dùng structured logging và redaction tại nguồn.

### 7.4. Trace và audit phục vụ hai mục tiêu khác nhau

Distributed trace cho thấy request đi qua thành phần nào, latency và lỗi ở span nào. Audit log cho biết ai thực hiện hành động gì, trên resource nào, vào thời điểm nào và bằng credential/principal nào. Trace không thay audit, và audit không thay trace.

Với hành động tạo/xóa resource production, cần cả trace để chẩn đoán latency và audit để chứng minh quyền, actor, approval và side effect.

## 8. Runbook chẩn đoán theo thứ tự

Runbook giúp người điều tra đi từ evidence rẻ và ít rủi ro tới các thao tác sâu hơn. Không cần truy cập mọi hệ thống ngay từ đầu; hãy xác định ranh giới cuối cùng đã hoàn tất và bước tiếp theo chưa có bằng chứng.

### Bước 1 — Ghi nhận triệu chứng và phạm vi

Thu thập:
- Developer/team/service bị ảnh hưởng.
- Capability và resource type.
- Environment, account/project và region.
- Thời điểm bắt đầu, timezone và tần suất.
- Một request ID hoặc operation ID đại diện.
- Expected behavior và actual behavior.
- Workaround đang có.
- Có team/service khác gặp cùng lỗi không.

Không yêu cầu developer gửi token, password hoặc secret. Không để nhiều người thử lại Create liên tục trong lúc đang điều tra.

### Bước 2 — Tra request record

- Xác định request đã tới API chưa.
- Đọc API status và validation result.
- Lấy request ID, operation ID và correlation ID.
- Kiểm tra payload đã chuẩn hóa.
- Kiểm tra idempotency key và duplicate operation.
- Xác định request Rejected hay Accepted.

Nếu request bị Rejected, điều tra validation, identity hoặc policy. Chưa cần kiểm tra provider vì thao tác có thể chưa tới worker.

### Bước 3 — Tra identity và policy

- Xác định actor/subject.
- Đọc authentication context.
- Đọc authorization/policy decision.
- Kiểm tra role, team membership, scope và approval.
- Nếu worker gọi provider, kiểm tra workload identity riêng.
- So sánh policy version và secret/credential version với thời điểm lỗi.

Nếu decision là Deny, sửa đúng binding hoặc input có vấn đề. Không bypass policy bằng quyền rộng.

### Bước 4 — Tra job/workflow

Nếu request Accepted:
- Lấy job ID/workflow run ID.
- Xác định state hiện tại và last transition.
- Đọc step history và attempt.
- So sánh queue delay, worker start và execution time.
- Kiểm tra heartbeat, lease, retry, dead-letter và dependency wait.
- Xác định provider operation ID đã được tạo chưa.

Nếu job chưa được worker nhận, tập trung queue/scheduler. Nếu worker đã gửi lệnh provider, chuyển sang bước 5.

### Bước 5 — Tra provider operation và resource

- Tìm operation bằng provider operation ID.
- Xác minh account/project, region và resource type.
- Đọc provider state, error code và audit event.
- Nếu operation ID không có, tìm theo resource intent, client token, name/tag và thời gian.
- Xác định side effect đã xảy ra chưa.
- Kiểm tra quota, capacity, throttling, policy và dependency.

Không retry Create cho tới khi đã xác định trạng thái của lần submit trước.

### Bước 6 — Kiểm tra reconciliation và catalog

Nếu provider resource đã đúng:
- Kiểm tra callback/polling.
- Kiểm tra reconciliation run và consumer lag.
- Kiểm tra state mapping và catalog write.
- Kiểm tra cache và portal query.
- Đối chiếu last observed time với provider event time.

Nếu provider chưa Ready, tiếp tục theo dõi provider operation. Nếu provider Ready nhưng catalog chưa cập nhật, xử lý sync/reconciliation.

### Bước 7 — Chọn action có kiểm soát

Chỉ sau khi xác định lớp gây lỗi, chọn một trong các hướng:
- Sửa request input rồi tạo operation mới theo policy.
- Cập nhật identity binding hoặc approval.
- Khôi phục queue/worker hoặc sửa workflow step.
- Điều chỉnh concurrency/backoff theo provider quota.
- Tiếp tục poll provider operation.
- Chạy reconciliation có kiểm soát.
- Chạy compensation/cleanup nếu xác nhận an toàn.
- Escalate provider hoặc platform owner.

### Bước 8 — Xác minh và đóng điều tra

- Xác minh resource state bằng provider API.
- Xác minh catalog state và developer journey.
- Đảm bảo không có duplicate resource/operation.
- Kiểm tra queue/retry backlog đã ổn định.
- Lưu timeline, evidence và action đã thực hiện.
- Thông báo kết quả và workaround.
- Tạo follow-up nếu có lỗi thiết kế hoặc observability gap.


## 9. Cây quyết định xác định lớp gây lỗi

~~~mermaid
flowchart TD
    A[Developer báo thao tác thất bại] --> B{Có request record?}
    B -->|No| C[Kiểm tra client, gateway, network và API]
    B -->|Yes| D{Request Accepted?}
    D -->|No| E{Authentication/authorization/policy?}
    E -->|Yes| F[Kiểm tra identity và policy decision]
    E -->|No| G[Kiểm tra schema, validation và conflict]
    D -->|Yes| H{Có job/workflow?}
    H -->|No| I[Kiểm tra enqueue, scheduler và event dispatch]
    H -->|Yes| J{Job đã gửi provider operation?}
    J -->|No| K[Kiểm tra queue, worker, approval và step history]
    J -->|Yes| L{Provider operation hoàn tất?}
    L -->|No| M[Kiểm tra provider status, error, quota và retry]
    L -->|Yes| N{Provider resource đúng trạng thái?}
    N -->|No| O[Kiểm tra resource lifecycle và dependency]
    N -->|Yes| P{Catalog đã đồng bộ?}
    P -->|No| Q[Kiểm tra callback, polling và reconciliation]
    P -->|Yes| R[Kiểm tra portal cache, query và display]
~~~

Cây quyết định là hướng dẫn định tuyến điều tra. Một incident có thể có nhiều nguyên nhân liên tiếp, ví dụ policy mapping sai khiến job không được tạo, sau đó portal cũng không hiển thị lý do từ chối rõ ràng.

## 10. Quy tắc retry, replay và cleanup an toàn

Các thao tác provisioning thường có side effect. Retry hoặc replay sai thời điểm có thể tạo tài nguyên trùng, xóa nhầm resource hoặc phá vỡ quan hệ ownership.

### 10.1. Trước khi retry

Xác minh:
- Operation cũ đã ở terminal state chưa?
- Provider có nhận request trước đó không?
- Resource có tồn tại theo ID/name/tag/intent không?
- Idempotency key có còn hiệu lực không?
- Client request token có được tái sử dụng đúng không?
- Retry có thể tạo side effect thứ hai không?
- Có concurrent operation đang chạy không?

Nếu outcome chưa rõ, giữ trạng thái Unknown và tiếp tục tra provider. Unknown không đồng nghĩa Failed.

### 10.2. Phân loại hành động

| Hành động | Khi phù hợp | Điều kiện trước khi thực hiện |
|---|---|---|
| Retry same operation | Lỗi transient và operation có tính idempotent | Dùng cùng idempotency/client token theo contract |
| Create new operation | Request input đã sửa hoặc operation cũ terminal mà không có side effect | Kiểm tra duplicate và desired state |
| Replay workflow step | Step có replay semantics rõ và đã biết side effect | Có checkpoint, idempotency và approval phù hợp |
| Reconcile | Provider state đã rõ nhưng IDP/catalog lệch | Có mapping và source-of-truth xác định |
| Cancel | Provider/engine hỗ trợ cancel và side effect có thể kiểm soát | Biết operation state và cancellation semantics |
| Compensate/cleanup | Resource một phần phải được thu hồi theo plan | Xác nhận owner, data impact và dependency |
| Manual repair | Chỉ khi runbook/authority cho phép | Change record, audit và verification |

### 10.3. Không sửa trạng thái trực tiếp trong database

Sửa job state hoặc catalog row thủ công có thể bỏ qua event, audit, lease và invariant của workflow engine. Nếu cần repair:
- Dùng supported administrative API hoặc repair command.
- Ghi change/incident reference.
- Xác định state transition hợp lệ.
- Kiểm tra side effect và idempotency.
- Ghi actor và timestamp.
- Xác minh reconciliation sau repair.

### 10.4. Không xóa resource khi chưa xác minh ownership

Một resource provider có thể được dùng chung hoặc đã được consumer tiếp nhận. Trước cleanup:
- Xác định resource ID và owner.
- Kiểm tra tag/label/intent ID.
- Kiểm tra dependency và attachment.
- Xác định có data hay traffic đang sử dụng không.
- Kiểm tra lifecycle policy và retention.
- Yêu cầu approval nếu production hoặc dữ liệu quan trọng.
- Lưu snapshot/evidence cần thiết.
- Dùng cleanup plan có thể audit.

### 10.5. Bảo toàn evidence

Trước restart worker, purge queue, rotate secret hoặc delete resource, lưu:
- Request/job/operation identifiers.
- Relevant log/trace range.
- State transition timeline.
- Provider error/audit event.
- Worker version và configuration version.
- Policy/role decision.
- Screenshot hoặc sanitized response nếu cần.

Không giữ dữ liệu nhạy cảm lâu hơn retention policy. Evidence cần đủ để điều tra và audit, đồng thời tuân thủ quyền truy cập và data classification.

## 11. Ví dụ điều tra: portal báo Pending nhưng database đã tạo

Một team gửi yêu cầu tạo database production. Portal trả 202 Accepted và hiển thị Pending trong 20 phút. Developer không biết có nên nhấn Create lại hay không.

### 11.1. Request

Request record cho thấy:
- Request ID có tồn tại.
- Operation ID đã được tạo.
- Request state là Accepted.
- Payload đã chuẩn hóa đúng environment, region và plan.
- Idempotency key đã gắn với operation hiện tại.

Kết luận: request đã được IDP nhận. Chưa có lý do tạo request mới.

### 11.2. Identity

Authorization decision là Allow. Worker service principal có quyền gọi provider API trong account/region tương ứng. Không có policy denial hoặc approval đang chờ.

Kết luận: identity không phải lớp gây lỗi.

### 11.3. Job/workflow

Workflow run đã Succeeded. Step CreateDatabase có provider operation ID. Step cuối UpdateCatalog được ghi nhận Failed vì lỗi kết nối tới catalog service sau khi provider operation hoàn tất.

Kết luận: workflow có side effect ở provider. Không replay toàn bộ workflow hoặc gửi lại CreateDatabase.

### 11.4. Provider state

Provider operation là Succeeded. Resource ID tồn tại và database đang ở trạng thái Ready. Provider audit event xác nhận resource được tạo bởi workload identity của IDP.

Kết luận: hạ tầng đã được tạo. Lỗi nằm ở reconciliation/catalog update.

### 11.5. Khôi phục

Platform operator:
1. Giữ nguyên resource ID và operation ID.
2. Kiểm tra catalog entity có tồn tại nhưng stale hay không.
3. Chạy reconciliation cho đúng resource/operation theo supported repair path.
4. Xác minh owner, tags, region và connection metadata đã đồng bộ.
5. Xác minh portal chuyển sang Ready.
6. Ghi incident note và tạo action sửa catalog dependency.

Developer không gửi lại Create. Sau reconciliation, IDP hiển thị resource đã sẵn sàng mà không tạo thêm database.

## 12. Ví dụ điều tra: request bị từ chối do workload identity

Một team tạo bucket ở staging thành công nhưng production thất bại. Request IDP được Accepted, job bắt đầu và worker gọi provider. Provider trả AccessDenied.

Các bước điều tra:
1. So sánh workload identity được chọn cho staging và production.
2. Xác nhận production worker dùng đúng tenant/account.
3. Đọc provider audit event theo provider request ID.
4. Xác định principal thiếu role trên scope bucket production.
5. Kiểm tra role assignment và trust relationship theo environment.
6. Yêu cầu owner của identity/provider binding cấp đúng quyền tối thiểu.
7. Chạy một operation kiểm chứng sau khi binding có hiệu lực.
8. Xác minh audit event ghi đúng principal và resource.

Không dùng credential cá nhân hoặc cấp quyền Owner toàn account để vượt lỗi. Lỗi nằm ở workload identity mapping/binding, không phải quyền của user trên portal.

## 13. Ví dụ điều tra: job Queued kéo dài

Nhiều request tạo namespace ở một region đều Accepted nhưng không bắt đầu. Các request ở region khác vẫn thành công.

Bằng chứng cho thấy:
- Queue tổng thể không quá tải.
- Partition của region bị ảnh hưởng có oldest message age tăng.
- Worker subscription của region không hoạt động sau một lần deploy.
- Job không có provider operation ID vì chưa được worker nhận.

Hướng khôi phục:
1. Xác nhận queue routing key và subscription.
2. Kiểm tra worker deployment/health theo region.
3. Khôi phục consumer đã dừng theo runbook.
4. Kiểm tra lease và duplicate delivery.
5. Cho phép queue drain theo concurrency giới hạn.
6. Theo dõi queue age, job start latency và provider rate.
7. Xác minh một canary operation trước khi mở lại toàn bộ lưu lượng.

Không tăng provider retry vì request chưa hề tới provider. Không xóa queue message để làm giảm backlog nếu chưa có kế hoạch xử lý các job bị ảnh hưởng.
