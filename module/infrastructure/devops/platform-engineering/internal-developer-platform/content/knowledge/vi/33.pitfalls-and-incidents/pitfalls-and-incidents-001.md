# Nền tảng tập hợp nhiều liên kết nhưng người dùng vẫn phải tự phối hợp mọi bước

> **Chương:** Sai lầm và sự cố  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template, self-service API, policy guardrails và các golden paths. Một portal có nhiều link tới Git, CI/CD, cloud, Kubernetes, secrets và tài liệu chưa đủ để trở thành IDP. Giá trị của nền tảng nằm ở việc điều phối hành trình từ ý định của developer tới kết quả có thể sử dụng, có kiểm soát và có thể vận hành.

## 1. Dấu hiệu: portal đẹp nhưng developer vẫn phải tự làm project management

Một developer muốn tạo service mới. Portal có link tới template repository, tài liệu tạo namespace, form xin database, hướng dẫn cấu hình secret, trang CI/CD, biểu mẫu firewall và trang đăng ký monitoring. Mỗi link đều mở đúng hệ thống. Nhưng developer vẫn phải:

- Đọc nhiều tài liệu để hiểu thứ tự thao tác.
- Tự tạo ticket cho từng team.
- Tự biết cần database, network, DNS, secret và monitoring nào.
- Theo dõi từng ticket qua Slack, email hoặc bảng tính.
- Nhắc team khác khi một dependency bị chậm.
- Sao chép ID/resource name từ hệ thống này sang hệ thống khác.
- Tự kiểm tra quyền, môi trường và cấu hình bảo mật.
- Ghép kết quả từ nhiều màn hình để biết service đã sẵn sàng chưa.
- Tự tìm người xử lý khi một bước thất bại giữa chừng.

Portal có thể giúp khám phá công cụ, nhưng công việc điều phối vẫn nằm trên vai developer. Thời gian chờ, lỗi nhập liệu, thiếu dependency và trách nhiệm không rõ khiến self-service chỉ là tự phục vụ phần form.

**Một IDP phải biến ý định thành workflow có trạng thái và kết quả**, thay vì chỉ biến một danh sách bookmark thành giao diện thống nhất.

## 2. Phân biệt link portal, developer portal và Internal Developer Platform

Các khái niệm này có thể cùng tồn tại, nhưng mức độ trách nhiệm khác nhau.

| Loại | Khả năng chính | Điều người dùng vẫn phải tự làm |
|---|---|---|
| Link portal | Tập hợp link, tài liệu, dashboard | Chọn công cụ, quyết định thứ tự và phối hợp |
| Developer portal | Catalog, docs, ownership, search, discovery | Có thể vẫn phải mở ticket và gọi nhiều hệ thống |
| Self-service frontend | Form/API cho một số tác vụ | Tự nối nhiều tác vụ và theo dõi trạng thái tổng |
| IDP workflow | Điều phối capability, policy, dependency và lifecycle | Chỉ xử lý quyết định/ngoại lệ cần con người |
| Productized platform | Workflow có owner, SLO, feedback, support và roadmap | Developer dùng golden path, platform team vận hành sản phẩm |

### Portal vẫn có giá trị

Portal là cửa vào quan trọng: giúp tìm service, xem owner, đọc tài liệu, khám phá template, xem health và mở workflow. Vấn đề xuất hiện khi tổ chức kỳ vọng portal tự tạo ra self-service chỉ bằng cách liên kết các công cụ hiện có.

### IDP cần có hành vi sản phẩm

Một IDP cung cấp API/contract ổn định, workflow state, orchestration, policy evaluation, access binding, provider adapters, reconciliation, error handling và observability. Portal là trải nghiệm người dùng của các capability đó.

## 3. Hành trình developer cần được nhìn từ đầu đến cuối

Hãy mô tả công việc theo outcome, không theo danh sách hệ thống mà platform team đang sở hữu.

Ví dụ: "Tạo một API service production-ready" thường bao gồm:

1. Chọn loại service và owner team.
2. Khởi tạo repository từ template đúng chuẩn.
3. Tạo CI pipeline và build artifact.
4. Đăng ký service catalog và metadata.
5. Cấp namespace/runtime environment.
6. Cấp database, network và secret/access binding nếu cần.
7. Thiết lập deployment và promotion path.
8. Cấu hình logs, metrics, traces và alerts.
9. Xác minh security, policy và readiness.
10. Bàn giao service với owner, runbook và lifecycle.

### Journey map

| Giai đoạn | Developer muốn biết | Platform cần cung cấp |
|---|---|---|
| Discover | Tôi nên dùng loại service nào? | Catalog, examples, template phù hợp |
| Configure | Tôi cần cung cấp thông tin gì? | Form/schema có validation và defaults |
| Provision | Những dependency nào được tạo? | Orchestration và progress |
| Deploy | Build/deploy đã sẵn sàng chưa? | Pipeline, environment và promotion |
| Verify | Service đã usable chưa? | Readiness, policy và dependency checks |
| Operate | Khi lỗi liên hệ ai? | Ownership, dashboards, alerts, runbook |
| Change/Retire | Cập nhật hoặc xóa service ra sao? | Lifecycle workflow và dependency-aware cleanup |

### Đo hành trình, không chỉ đo lượt click

Một portal có thể có nhiều page views nhưng developer vẫn mất nhiều ngày để có service đầu tiên. Hãy đo time-to-first-success, số lần chuyển công cụ, số ticket thủ công, số lần nhập lại dữ liệu và tỷ lệ hoàn tất golden path.

## 4. Vì sao link portal không giải quyết được coordination cost?

Các nguyên nhân thường xuất hiện cùng nhau:

- **Không có workflow owner:** mỗi team chỉ sở hữu hệ thống của mình; không ai chịu trách nhiệm outcome đầu-cuối.
- **Không có shared contract:** các form dùng tên field, ID, environment và trạng thái khác nhau.
- **Dependency ẩn:** developer phải biết thứ tự tạo network, database, identity và runtime.
- **Ownership mơ hồ:** không rõ ai approve, ai thực thi, ai xử lý lỗi.
- **State phân mảnh:** mỗi hệ thống có status riêng, không có operation tổng hợp.
- **Policy tách khỏi workflow:** developer phải xin quyền ở một nơi và tạo resource ở nơi khác.
- **Thiếu idempotency:** submit lại vì timeout có thể tạo resource trùng.
- **Thiếu reconciliation:** portal không biết provider đã hoàn thành hay request chỉ được nhận.
- **Thông báo không theo ngữ cảnh:** email/Slack không gắn operation, resource hoặc bước đang chờ.
- **Không có product feedback loop:** platform team tối ưu số công cụ tích hợp, không tối ưu công việc developer.

### Câu hỏi chẩn đoán

Nếu một developer cần hỏi "bây giờ tôi phải làm gì tiếp theo?" sau mỗi bước, platform chưa sở hữu đủ workflow. Nếu platform team không thể trả lời operation đang ở trạng thái nào, ai đang giữ việc và điều kiện nào còn thiếu, hệ thống thiếu control plane cho journey đó.

## 5. Service catalog phải là nguồn ngữ cảnh, không chỉ là danh bạ

Catalog hữu ích khi chứa dữ liệu để workflow ra quyết định. Một danh sách tên service và link repository không đủ.

### Metadata cần có

| Nhóm | Thuộc tính ví dụ | Dùng cho |
|---|---|---|
| Identity | service ID, canonical name, system/domain | Liên kết các hệ thống |
| Ownership | team, technical owner, on-call, escalation | Route approval và support |
| Lifecycle | status, tier, environment, retirement date | Policy và cleanup |
| Runtime | language, framework, deployment model | Chọn template/golden path |
| Dependencies | database, queue, API, network, secrets | Orchestration và impact |
| Compliance | data classification, criticality, residency | Guardrails và approval |
| Operations | SLO, dashboards, runbooks, alerts | Handoff và incident response |
| Provisioning | resource references, operation refs, template version | Reconcile trạng thái |

### Catalog cần có contract về dữ liệu

Mỗi field phải có owner, schema, validation, allowed values và semantics. Ví dụ `ownerTeam` phải là reference tới team registry, không phải free-text; `environment` phải dùng enum thống nhất; `serviceId` không đổi khi display name thay đổi.

### Catalog và provider state

Catalog lưu desired metadata và references; provider inventory/observer cung cấp observed state. Không để catalog tự tuyên bố database Ready chỉ vì request đã được gửi. Cần ghi rõ nguồn, timestamp và condition đã xác minh.

## 6. Golden path là workflow hoàn chỉnh có thể tùy biến trong guardrails

Golden path không chỉ là template repository. Nó là con đường đã được platform team thiết kế để đưa developer tới một outcome tốt với quyết định mặc định hợp lý.

### Một golden path nên bao gồm

- Template source và version.
- Input schema, defaults và validation.
- Repository/project initialization.
- CI/build/test/publish.
- Catalog registration và ownership.
- Provisioning dependencies.
- Identity/access binding.
- Deployment và environment promotion.
- Security/policy checks.
- Observability, alerting và runbook.
- Lifecycle update, rollback và retirement.

### Golden path không có nghĩa ép mọi service giống nhau

Cho phép lựa chọn có kiểm soát: runtime type, data tier, region, availability tier hoặc database profile. Platform đưa ra defaults và guardrails; các ngoại lệ có workflow, owner và expiry.

### Versioning và compatibility

Template thay đổi cần version, changelog, migration guidance và support window. Service đã tạo từ template cũ không nên bị thay đổi ngầm. Catalog phải ghi template version để platform biết service đang theo contract nào.

## 7. Workflow orchestration: một yêu cầu, nhiều bước, một operation có trạng thái

Khi developer yêu cầu tạo service, platform tạo một operation có ID và theo dõi các bước phụ thuộc.

### Ví dụ workflow

~~~mermaid
flowchart TD
    R["Developer request"] --> V["Validate inputs and ownership"]
    V --> D["Evaluate policy and approvals"]
    D --> G["Create operation and grant"]
    G --> S["Initialize repository"]
    S --> N["Provision namespace/network"]
    N --> DB["Provision database"]
    DB --> CI["Configure CI/CD and deployment"]
    CI --> O["Configure observability"]
    O --> Q["Verify readiness and catalog"]
    Q --> READY["Ready"]
    D -->|Denied / approval needed| WAIT["Blocked / AwaitingApproval"]
    N -->|Failure| REC["Recovery / retry"]
    DB -->|Failure| REC
    CI -->|Failure| REC
    REC --> Q
~~~

### Orchestrator chịu trách nhiệm

- Validate request và tạo operation.
- Resolve dependencies và thứ tự thực thi.
- Gọi capability adapters qua contract.
- Lưu trạng thái, step attempts và outputs có kiểm soát.
- Enforce policy, approval và grant.
- Retry idempotent hoặc chuyển sang recovery.
- Phát progress events và notifications.
- Reconcile provider state và xác minh postconditions.
- Hủy/compensate khi policy cho phép.
- Trả kết quả cuối cùng và hướng dẫn bước tiếp theo.

### Không nhúng logic provider vào portal

Portal gửi high-level request tới API. Orchestrator chọn adapter và execution profile. Provider-specific logic nằm trong adapter, giúp UI không phải hiểu mọi API và workflow có thể được gọi từ CLI/API/portal.

## 8. Ownership đầu-cuối và mô hình trách nhiệm

Coordination thất bại khi mỗi team cho rằng phần việc của mình đã hoàn tất sau khi API trả success. Cần xác định owner cho journey và từng capability.

| Vai trò | Trách nhiệm |
|---|---|
| Platform product owner | Outcome, roadmap, prioritization và developer feedback |
| Workflow owner | End-to-end operation, SLO, dependencies và recovery |
| Capability owner | Contract, adapter, policy và provider integration |
| Service owner | Business/runtime ownership và acceptance |
| Security/policy owner | Guardrails, risk tiers, approval requirements |
| Operations/on-call | Incident, escalation và recovery |
| Developer requester | Cung cấp input, lựa chọn và xác nhận ownership |

### Một operation có một accountable owner

Các team có thể thực hiện nhiều step, nhưng workflow cần một owner chịu trách nhiệm khi operation bị kẹt. Owner đó không nhất thiết tự sửa provider; họ điều phối incident và giữ developer được cập nhật.

### Handoff phải rõ ràng

Khi một step chuyển sang team/provider khác, operation ghi owner, nextAction, dueAt, dependency và reason. Không dựa vào việc developer tự nhắn Slack để nhắc người nhận.

## 9. Dependency graph: platform tự biết thứ tự và tác động

Provisioning một service có thể phụ thuộc vào network, identity, database, secrets, DNS, CI và observability. Nếu developer phải tự hiểu đồ thị đó, platform chưa productize dependency.

### Ví dụ dependency graph

~~~mermaid
flowchart LR
    TEAM["Owner team"] --> REPO["Repository"]
    TEAM --> ID["Workload identity"]
    REPO --> PIPE["CI pipeline"]
    ID --> DB["Database access binding"]
    NET["Private network"] --> DB
    DB --> SECRET["Secret/reference binding"]
    PIPE --> DEPLOY["Deployment"]
    SECRET --> DEPLOY
    NET --> DEPLOY
    DEPLOY --> OBS["Logs, metrics, alerts"]
    OBS --> READY["Service Ready"]
~~~

### Dependency contract

Mỗi dependency cần:
- Reference/identity ổn định.
- Preconditions và postconditions.
- Owner và support route.
- Version/capability requirements.
- Timeout, retry và idempotency behavior.
- Failure/compensation semantics.
- Observed state và evidence.

### Phát hiện vòng phụ thuộc

Catalog và workflow validator cần phát hiện cycle, dependency thiếu owner hoặc dependency đã retired. Không bắt đầu side effect nếu graph không hợp lệ hoặc target không thuộc đúng tenant/service.

## 10. Policy và approval phải nằm trong journey

Developer không nên phải gửi form xin quyền ở một hệ thống rồi quay lại portal để tiếp tục, trong khi portal không biết approval đã hoàn tất.

### Policy-aware request

1. Developer chọn high-level intent như `create-service` hoặc `bind-database`.
2. API resolve actor, team, service, tenant và environment.
3. Policy đánh giá capability, risk tier, data classification và ownership.
4. Nếu cần approval, operation chuyển `AwaitingApproval` và route tới đúng reviewer.
5. Khi approve, grant được tạo với action/resource/TTL cụ thể.
6. Orchestrator thực thi step được phép và revalidate trước privileged action.
7. Audit nối requester, reviewer, decision, grant, adapter và provider result.

### Không biến approval thành một checkbox

Approval cần reviewer có authority, scope rõ và thời hạn. Approver phải xem được target, side effects, risk và rollback. Nếu target/plan thay đổi sau approval, yêu cầu đánh giá lại theo policy.

### Developer nhìn thấy điều gì?

Portal nên hiển thị trạng thái chờ, ai/nhóm nào cần hành động, lý do ở mức có thể công khai, SLA dự kiến nếu có dữ liệu và cách tiếp tục. Không hiển thị policy internals hoặc dữ liệu nhạy cảm.

## 11. Self-service API phải mô tả intent và contract, không chỉ proxy link

Một form portal gọi thẳng năm API của provider thường chỉ chuyển coordination từ người dùng sang frontend. API IDP cần nhận intent nghiệp vụ và tạo operation có thể theo dõi.

### Ví dụ request

~~~json
{
  "service": {
    "name": "invoice-api",
    "ownerTeam": "team://billing",
    "template": "golden-path://http-service/v3"
  },
  "environment": "staging",
  "capabilities": [
    {"type": "database", "profile": "managed-postgres-private"},
    {"type": "observability", "profile": "service-default"}
  ]
}
~~~

Request không bắt developer tự gửi cloud account ID, subnet ID, role ARN hay secret path nếu các giá trị đó phải được resolve từ catalog/policy. API xác thực caller, validate schema, resolve ownership và trả operation reference.

### API contract cần xác định

- Input schema, defaults, validation và compatibility.
- Stable service/resource/operation references.
- Idempotency key và duplicate request behavior.
- Authorization, approval và obligations.
- Synchronous validation so với asynchronous execution.
- Operation status/progress/event interface.
- Error codes, retryability và next action.
- Versioning, deprecation và migration.
- Ownership, support và SLO.

HTTP 202 chỉ cho biết request được nhận để xử lý. Client cần operation ID để poll/subscribe progress; platform cần status rõ như AwaitingApproval, Provisioning, RecoveryRequired hoặc Ready.

## 12. Operation state machine là nguồn trạng thái tổng hợp

Mỗi self-service journey nên có operation record. Các step có trạng thái riêng nhưng operation tổng hợp cần phản ánh dependency và điều kiện hoàn tất.

### State model tham khảo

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
    Running --> WaitingDependency
    WaitingDependency --> Running
    Running --> RecoveryRequired
    RecoveryRequired --> Running: Retry/repair
    Running --> Verifying
    Verifying --> Ready
    Verifying --> RecoveryRequired
    Queued --> Cancelled
    Running --> Cancelling
    Cancelling --> Cancelled
    Ready --> [*]
    Rejected --> [*]
    Cancelled --> [*]
~~~

### Operation record

Một record nên lưu:
- Operation ID, type, schema version và idempotency key.
- Requester, owner team, service và target references.
- Current state, state version và timestamps.
- Step graph, dependency, attempt và step outputs có kiểm soát.
- Approval/grant/policy references.
- Worker lease, execution profile và credential session references.
- Error/reason code, retryability và next action.
- Observed state, verification conditions và completion evidence.

Không cho client tự set Ready hoặc Succeeded. Chỉ orchestrator/verified observer được chuyển state theo transition hợp lệ. Mọi transition ghi actor/producer, prior version, next version, reason và event reference.

## 13. Điều phối dependency: chạy song song có kiểm soát

Một số step độc lập có thể chạy song song; một số phải tuần tự. Nếu portal yêu cầu developer tự chờ và bấm nút tiếp theo, orchestration chưa hoàn chỉnh.

| Loại | Ví dụ | Hành vi |
|---|---|---|
| Hard dependency | Network endpoint trước DB private attach | Phải hoàn tất trước |
| Soft dependency | Dashboard sau khi service đã deploy | Có thể chạy song song hoặc sau |
| Approval dependency | Production reviewer | Chờ người có thẩm quyền |
| External dependency | Quota/provider availability | Retry hoặc chuyển blocked |
| Optional capability | Distributed tracing | Cho phép bỏ qua theo profile |
| Shared dependency | Namespace/network dùng chung | Resolve ownership và reuse an toàn |

### Parallelism và concurrency

- Chỉ chạy song song các step không vi phạm dependency.
- Giới hạn concurrency theo provider/account/tenant để tránh quota exhaustion.
- Dùng lock/lease cho resource cần serialize.
- Không giữ lock lâu khi chờ approval hoặc người dùng.
- Phân biệt resource shared với resource riêng của operation.
- Đặt timeout cho từng step và deadline tổng operation.
- Có backpressure khi provider hoặc worker pool quá tải.

Nếu service owner thêm capability khi operation đang chạy, không tự ý sửa graph đã được duyệt. Tạo change/replan event, tính lại policy và approval cho phần thay đổi; giữ snapshot graph cũ để audit.

## 14. Human-in-the-loop phải là một bước workflow chính thức

Không thể tự động hóa mọi quyết định. Approval, chọn profile đặc biệt, xác nhận ownership và xử lý exception là các bước có người tham gia. Nhưng chúng vẫn phải được biểu diễn trong operation.

### Human task cần có

- Task ID và operation reference.
- Assignee hoặc reviewer group.
- Authority/eligibility criteria.
- Context: target, diff, risk, side effects và rollback.
- Deadline, expiry và escalation.
- Approve/reject/request changes actions.
- Reason/comment và evidence.
- State transition và audit trail.

Email/Slack có thể thông báo và mở deep link tới task. Quyết định cần được ghi trong hệ thống nguồn có authorization và audit. Một reply "OK" trong chat không nên tự động trở thành approval nếu chưa có integration đáng tin và policy cho phép.

Nếu reviewer vắng mặt hoặc task hết hạn, workflow phải có fallback owner/escalation. Không tự approve chỉ vì quá SLA. Nếu người duyệt mất quyền hoặc chuyển team, revalidate eligibility và route lại.

## 15. Partial failure: workflow phải biết tiếp tục, bù trừ hay dừng

Một workflow nhiều provider không phải transaction ACID. Repository có thể đã tạo, namespace thành công, database thất bại và CI pipeline chưa chạy.

### Ba chiến lược

- **Retry:** dùng khi lỗi tạm thời và action idempotent.
- **Compensation:** đảo side effect đã thực hiện khi có thể và được policy cho phép.
- **Recovery:** giữ resource hợp lệ, giao owner xử lý và tiếp tục từ checkpoint sau khi sửa lỗi.

Xóa toàn bộ resource vì một step sau thất bại có thể gây mất dữ liệu hoặc ảnh hưởng consumer khác. Compensation phải biết resource thuộc operation hay shared; có owner, dependency graph và destructive approval khi cần.

| Step | Kết quả | Xử lý |
|---|---|---|
| Repository | Created | Giữ lại |
| Namespace | Ready | Giữ nếu owner/service đã đăng ký |
| Private network | Ready | Kiểm tra shared consumer |
| Database | Quota exceeded | Retry sau quota remediation |
| CI/CD | Not started | Chờ database hoặc workflow policy |
| Catalog | Provisioning | Không đánh dấu Ready |

Operation chuyển RecoveryRequired hoặc WaitingDependency với next action rõ. Developer không cần tạo lại service từ đầu.

## 16. Reconciliation: xác nhận trạng thái provider thay vì tin response

API provider có thể trả Accepted, Queued hoặc timeout sau khi side effect đã xảy ra. Nếu platform chỉ lưu response tức thời, trạng thái tổng hợp dễ sai.

- Desired state đến từ request, catalog, policy và approved plan.
- Observed state đến từ provider API, inventory, controller status hoặc health checks.
- Reconciliation so sánh hai phía và phát hiện drift.
- Observer chỉ cập nhật condition mà nó có thẩm quyền xác minh.

### Ví dụ điều kiện Ready

Một service có thể chỉ Ready khi:
- Repository và protected CI pipeline tồn tại.
- Runtime resource đang healthy.
- Database private endpoint hoạt động.
- Workload identity và access binding đúng scope.
- Secret reference đã bind, không cần lộ secret value.
- Security/network policies đạt.
- Logs/metrics/alerts có thể quan sát.
- Catalog có owner và runbook.

Created là provider đã tạo resource. Configured là các thuộc tính đã được thiết lập. Healthy là health check đạt. Ready là toàn bộ postconditions của golden path đã được xác minh. Các condition này cần được hiển thị riêng để developer hiểu còn thiếu gì.

## 17. Error model: lỗi phải cho biết ai cần làm gì tiếp theo

Thông báo "Something went wrong" khiến developer quay lại ticket/chat. Error model của IDP cần phân loại nguyên nhân và next action.

| Nhóm lỗi | Ví dụ | Next action |
|---|---|---|
| Input validation | Tên service trùng, owner không hợp lệ | Sửa field và submit lại |
| Authorization | Không có quyền tạo production resource | Request access hoặc chọn staging |
| Approval | Chưa có reviewer/approval | Chờ hoặc escalate theo policy |
| Quota/capacity | Provider hết quota | Platform owner xử lý quota |
| Dependency | Network chưa Ready | Xem step và owner dependency |
| Provider transient | Rate limit, timeout | Retry có backoff |
| Provider permanent | Region/profile không hỗ trợ | Chọn profile khác hoặc platform change |
| Policy violation | Public ingress bị cấm | Sửa intent hoặc tạo exception |
| Partial failure | Một số resource đã tạo | Theo dõi recovery, không tạo lại |
| Verification failure | Resource chưa đạt postcondition | Xem condition chưa đạt và owner |

Một lỗi nên có code ổn định, category, retryable flag, affected step/resource, correlation ID, safe message, owner/next action và support reference. Stack trace/provider raw payload chỉ dành cho operator có quyền.

Nếu provider quota, adapter bug hoặc catalog mapping lỗi, portal phải chỉ rõ platform team chịu trách nhiệm. Developer không nên được yêu cầu sửa một cấu hình hạ tầng mà họ không sở hữu.

## 18. Ownership và support phải xuất hiện ngay trong operation

Khi operation bị kẹt, người dùng cần biết ai đang giữ việc và cách escalation. Link tới trang team không đủ nếu không xác định đúng owner cho step lỗi.

- Workflow owner chịu trách nhiệm outcome.
- Step/capability owner chịu trách nhiệm adapter/provider integration.
- Resource owner chịu trách nhiệm tài nguyên đã tạo.
- Requester chịu trách nhiệm intent/input và lựa chọn.
- Approver chịu trách nhiệm quyết định trong scope được giao.
- On-call chịu trách nhiệm incident theo support model.

Mỗi handoff nên ghi current owner, next owner, reason, action required, due time, operation state và evidence. Hệ thống thông báo người nhận, theo dõi acknowledgement và escalation nếu không có phản hồi.

Developer sở hữu service không có nghĩa phải tự xử lý lỗi provider, quota hay adapter. Catalog cần phân biệt service owner với platform capability owner để route đúng.

## 19. Observability của workflow: nhìn được toàn hành trình

Một dashboard chỉ có uptime của portal không cho biết self-service có hoạt động. Cần quan sát operation và từng step xuyên qua provider.

### Các lớp telemetry

- **Metrics:** throughput, latency, queue age, success/failure, retry, approval wait.
- **Logs:** structured events có operation/step/attempt references.
- **Traces:** quan hệ API, orchestrator, adapter và provider call.
- **Events:** state transitions, approvals, grant changes và verification.
- **User feedback:** rating, support ticket, abandonment và time-to-success.

Theo dõi số operation theo state/age, step chậm hoặc fail, queue wait, provider latency, approval wait, retry/duplicate rate, RecoveryRequired backlog, Ready verification latency và tỷ lệ hoàn tất không cần manual intervention.

Portal request ID, operation ID, step ID, attempt ID, provider request ID và service ID cần liên kết. Không đưa secret/token vào logs/traces; dùng reference và redaction.

## 20. Guardrails và security không được biến thành checklist ngoài workflow

Một portal có link tới security checklist vẫn buộc developer tự hiểu và tự chứng minh mọi điều kiện. Policy nên được thực thi ở điểm tạo operation, cấp credential và thực hiện provider action.

### Guardrails có thể tự động hóa

- Owner team và environment eligibility.
- Resource profile/region/data classification.
- Network exposure và ingress policy.
- Encryption, backup, retention và tagging.
- Workload identity và secret/access binding.
- Image provenance, vulnerability threshold và deployment checks.
- Production approval và separation of duties.
- Quota, cost limits và destructive action confirmation.

Policy engine trả Allow/Deny/ApprovalRequired cùng obligations. Orchestrator lưu policy version, enforce obligations và revalidate trước side effect. Nếu plan, target hoặc principal thay đổi, decision cũ không mặc nhiên còn hợp lệ.

Portal nên giải thích guardrail theo ngôn ngữ hành động: "Chọn private database profile" hoặc "Yêu cầu owner team approve production access". Không chỉ hiện mã policy hoặc lỗi 403 không có hướng xử lý.

## 21. Sự cố 1: portal tạo repository nhưng service không thể deploy

### Triệu chứng

Developer chọn template, portal báo thành công và repository được tạo. Nhưng pipeline thiếu environment, workload identity chưa được cấp, namespace chưa tồn tại và service catalog chưa có owner. Developer phải mở bốn ticket khác nhau.

### Nguyên nhân gốc

- Portal chỉ gọi template service.
- Không có workflow contract nối repository, CI, identity, namespace và catalog.
- Template chỉ sinh code, không sinh operation plan.
- Các team không có một owner chịu trách nhiệm outcome.
- Portal hiển thị thành công theo response của bước đầu tiên.

### Xử lý sự cố

1. Xác định repository và operation/request ban đầu.
2. Kiểm tra các capability đã chạy và dependency chưa có.
3. Gắn resource đã tạo vào operation để tránh tạo trùng.
4. Resolve owner team và environment từ catalog.
5. Tiếp tục workflow từ step đầu tiên chưa hoàn tất.
6. Nếu thiếu approval hoặc policy, chuyển operation sang trạng thái chờ.
7. Chỉ hiển thị Ready sau khi deployment và postconditions được verify.

### Phòng ngừa tái diễn

Template phải là một phần của golden path có version; operation phải bao gồm repository, CI, runtime, identity, catalog và verification. Portal hiển thị progress theo step và một trạng thái tổng hợp.

## 22. Sự cố 2: một dependency thất bại khiến developer tạo lại toàn bộ service

### Triệu chứng

Repository, namespace và network đã tạo. Database provider trả quota exceeded. Developer quay lại portal và submit lại từ đầu. Hệ thống tạo repository thứ hai, namespace trùng và thêm một yêu cầu network.

### Nguyên nhân gốc

- API không hỗ trợ idempotency key.
- Operation không lưu step result và resource reference.
- Retry được triển khai ở UI thay vì orchestrator.
- Không phân biệt transient failure với permanent failure.
- Không có recovery state và checkpoint.

### Cách khôi phục

- Giữ operation cũ và đánh dấu step database là retryable.
- Kiểm tra provider đã tạo database một phần hay chưa.
- Reuse resource đã tạo dựa trên stable reference và ownership.
- Retry sau khi quota được xử lý, dùng cùng idempotency context.
- Chỉ chạy lại step downstream khi dependency đã Ready.
- Nếu resource cần cleanup, kiểm tra shared consumers và destructive policy trước.

### Bài học

Retry là hành vi của workflow engine. Developer có thể bấm Retry, nhưng platform quyết định step nào được chạy lại và bảo đảm side effect không bị nhân đôi.

## 23. Sự cố 3: operation bị kẹt ở AwaitingApproval và không ai biết ai phải duyệt

### Triệu chứng

Một request production xuất hiện trạng thái pending nhiều ngày. Developer gửi email và chat cho nhiều nhóm. Team security cho rằng service owner phải duyệt; service owner không thấy task; portal không có thông tin assignee.

### Nguyên nhân gốc

- Approval policy chỉ trả về một boolean hoặc tên group.
- Không có reviewer resolution theo service ownership/risk tier.
- Human task không có assignee, deadline hoặc escalation.
- Notification không gắn operation và deep link.
- Approver mất quyền hoặc chuyển team nhưng task không được revalidate.

### Cách xử lý

1. Lấy operation và approval requirement.
2. Xác định policy version, target và reviewer eligibility.
3. Resolve reviewer từ ownership registry có thẩm quyền.
4. Reassign task nếu reviewer cũ không còn hợp lệ.
5. Thông báo người nhận và owner workflow.
6. Ghi approval/rejection trong hệ thống có audit.
7. Revalidate policy nếu target, plan hoặc requester thay đổi.

### Phòng ngừa

Approval là workflow step có state và SLA. Quá hạn phải escalation hoặc expire theo policy; không tự approve để làm đẹp metric.

## 24. Tìm nút thắt bằng value stream mapping

Trước khi xây thêm adapter, hãy đo hành trình thực tế và xác định thời gian chờ, thao tác thủ công và vòng lặp.

### Ví dụ value stream

| Bước | Thời gian thao tác | Thời gian chờ | Ma sát thường gặp |
|---|---:|---:|---|
| Chọn template | 10 phút | 0 | Không rõ template phù hợp |
| Tạo repository | 5 phút | 2 giờ | Ticket tới Git admin |
| Cấp namespace | 10 phút | 1 ngày | Team platform xử lý thủ công |
| Database/network | 20 phút | 3 ngày | Hai ticket không biết dependency |
| CI/CD | 30 phút | 1 ngày | Developer copy cấu hình |
| Security review | 15 phút | 2 ngày | Thiếu metadata và evidence |
| Monitoring | 20 phút | 1 ngày | Đăng ký riêng |
| Verification | 20 phút | 4 giờ | Không có trạng thái tổng |

Bảng chỉ là ví dụ minh họa; hãy đo bằng timestamp và quan sát người dùng trong môi trường thực tế.

### Phân loại thời gian

- Touch time: thời gian người hoặc hệ thống thực sự làm việc.
- Wait time: thời gian chờ người, approval, queue hoặc provider.
- Rework time: thời gian sửa lỗi, nhập lại hoặc chạy lại.
- Handoff time: thời gian chuyển việc giữa team.
- Discovery time: thời gian tìm tài liệu, owner và công cụ.

### Ưu tiên theo tác động

Tối ưu bước có wait time lớn, volume cao, lỗi lặp lại hoặc tạo nhiều context switching. Không tự động hóa một bước hiếm gặp trước khi giải quyết bottleneck ảnh hưởng phần lớn developer.

## 25. Runbook cho operation bị kẹt

Runbook nên bắt đầu từ operation ID và giúp operator biết step, owner, dependency, side effect và next action.

### Trình tự triage

1. Mở operation timeline và xác định state/age.
2. Tìm step đầu tiên chưa đạt postcondition.
3. Xác định lỗi validation, authorization, approval, queue, adapter hay provider.
4. Kiểm tra dependency và ownership của resource.
5. Đọc provider request ID và observed state để biết side effect đã xảy ra chưa.
6. Chọn retry, wait, reassign, compensate hoặc recovery theo policy.
7. Cập nhật owner và ETA cho developer.
8. Sau khi sửa, reconcile các resource và step phụ thuộc.
9. Đóng incident khi operation đạt Ready hoặc có disposition cuối cùng.

### Không retry theo cảm tính

Trước khi retry, xác minh idempotency và provider state. Nếu không rõ side effect đã xảy ra chưa, chuyển sang reconcile. Retry một lệnh create không idempotent có thể tạo resource trùng hoặc tăng chi phí.

### Runbook metadata

Mỗi capability cần owner, dashboard, alert, known failure modes, retry guidance, rollback/compensation limits, provider support contacts và escalation path.

## 26. Lộ trình chuyển từ link portal sang workflow IDP

Không cần thay toàn bộ hệ thống cùng lúc. Hãy chọn một developer journey có volume cao, pain rõ và provider APIs đủ khả năng tích hợp.

### Giai đoạn A — Khám phá và baseline

- Phỏng vấn developer, service owner và platform capability teams.
- Theo dõi journey hiện tại từ request tới service usable.
- Đo wait time, touch time, handoff, rework và ticket volume.
- Lập inventory tool, API, data source, owner và provider limitations.
- Xác định golden path đầu tiên và definition of Ready.

**Đầu ra:** Journey map, baseline metrics, owner map và scope pilot.

### Giai đoạn B — Chuẩn hóa contract và catalog

- Định nghĩa service ID, team reference, environment, resource reference và operation ID.
- Chuẩn hóa input schema, capability profiles và error codes.
- Xác định catalog ownership, lifecycle và dependency metadata.
- Định nghĩa approval/policy integration và audit references.
- Viết API/adapter contracts và compatibility rules.

**Đầu ra:** Shared data model và contract có owner.

### Giai đoạn C — Orchestrate một golden path

- Tạo operation API và state machine.
- Kết nối repository, CI, runtime, network/database và observability theo nhu cầu.
- Tích hợp approval, credential broker và policy guardrails.
- Thêm idempotency, retry, recovery và reconciliation.
- Hiển thị progress, error owner và next action trong portal.
- Diễn tập partial failure và provider outage.

**Đầu ra:** Một journey self-service có thể hoàn tất và vận hành đầu-cuối.

### Giai đoạn D — Productize và mở rộng

- Đặt SLO cho operation success, latency và recovery.
- Thu feedback sau khi developer hoàn tất journey.
- Cải thiện bottleneck theo data, không theo số lượng tích hợp.
- Version golden paths, migration và deprecation.
- Mở rộng capability khi có owner, support và contract rõ.
- Review adoption, toil và exception định kỳ.

**Đầu ra:** IDP có roadmap, product ownership và cải tiến liên tục.

## 27. Developer experience: giảm việc phải nhớ và phối hợp

Một IDP tốt giảm cognitive load. Developer nói mình muốn tạo loại service nào, cung cấp thông tin cần thiết và nhận tiến độ/kết quả có thể hiểu.

### Trải nghiệm nên có

- Catalog giúp chọn đúng loại service và profile.
- Defaults an toàn, form ngắn và validation gần nơi nhập.
- Một operation ID xuyên suốt mọi step.
- Progress thể hiện step đang chạy, đang chờ ai và lý do.
- Error message chỉ rõ người chịu trách nhiệm và next action.
- Retry/recovery không bắt đầu lại từ đầu.
- Link tới resource/dashboard/runbook được gắn với service.
- Ownership và support route hiển thị ngay trong context.
- CLI/API/portal dùng chung workflow contract.
- Feedback được thu sau journey và chuyển thành backlog có owner.

### Không che giấu quyết định cần con người

Nếu cần chọn data classification, approve production hoặc xác nhận destructive action, portal phải giải thích tại sao cần quyết định và ai có authority. Mục tiêu là giảm phối hợp thủ công, không loại bỏ judgment cần thiết.

### Accessibility và consistency

Giữ tên trạng thái nhất quán giữa portal, CLI và notification. Hỗ trợ keyboard/screen reader, deep link ổn định, thời gian chờ có thông báo và không phụ thuộc màu sắc để truyền trạng thái.

## 28. Metrics: đo outcome và coordination cost

Đừng lấy số link, số tích hợp hoặc số form làm thước đo thành công. Đo developer có hoàn thành công việc và platform có giảm coordination hay không.

| Metric | Cách đo | Ý nghĩa |
|---|---|---|
| Time to first usable service | Từ request tới Ready được verify | Tốc độ nhận giá trị |
| Golden path completion rate | Operation Ready / operation hợp lệ | Khả năng hoàn tất |
| Manual handoffs per journey | Số lần cần người ngoài workflow can thiệp | Coordination cost |
| Ticket volume per service | Ticket thủ công để tạo/đổi service | Toil còn lại |
| Context switches | Số tool/team cần developer tự chuyển | Cognitive load |
| Wait time by step | Timestamp chờ theo dependency | Bottleneck |
| First-pass success | Journey hoàn tất không rework | Chất lượng defaults/contracts |
| Recovery time | Từ failure tới resume/Ready | Khả năng phục hồi |
| Approval lead time | Từ approval request tới decision | Hiệu quả human workflow |
| Policy exception rate | Tỷ lệ journey cần override | Chất lượng golden path/guardrails |
| Orphan operation count | Operation không có owner hoặc stale | Vấn đề orchestration |
| Developer satisfaction | Feedback theo journey/task | Cảm nhận người dùng |
| Platform toil | Giờ vận hành thủ công của platform team | Khả năng mở rộng |

### Phân đoạn số liệu

Phân tích theo loại service, team, environment, capability và template version. Trung bình toàn platform có thể che một golden path đang gây lỗi cho nhóm developer cụ thể.

### Tránh tối ưu sai

- Tăng completion bằng cách đánh dấu Ready sớm sẽ làm giảm độ tin cậy.
- Giảm approval time bằng cách bỏ review không phù hợp sẽ tăng risk.
- Giảm ticket bằng cách bắt developer tự xử lý sẽ chuyển toil chứ không loại bỏ.
- Tăng adoption bằng cách ép mọi service vào template không phù hợp sẽ làm tăng workaround.

## 29. Các anti-pattern và dấu hiệu trưởng thành

| Anti-pattern | Dấu hiệu | Cách chuyển đổi |
|---|---|---|
| Link farm | Developer tự mở nhiều hệ thống | Xây journey orchestration |
| Form wrapper | Một form gọi một provider API | Nhận intent và tạo operation |
| Human glue | Slack/email điều phối từng step | Workflow task, owner và escalation |
| Status giả | Request accepted được hiển thị Ready | Reconcile observed state |
| Giant portal | UI chứa logic của mọi provider | API/orchestrator/adapters tách trách nhiệm |
| Template-only | Có repo nhưng thiếu runtime/ops | Golden path từ create tới operate |
| Ticket automation | Ticket được tạo tự động nhưng vẫn chờ thủ công mọi bước | Tự động hóa capability và approval đúng chỗ |
| Hidden coupling | Step dùng tên/ID không có contract | Stable references và schema |
| Retry button only | User phải submit lại từ đầu | Idempotent step retry/recovery |
| No owner | Operation kẹt không ai chịu trách nhiệm | Workflow/capability owner |
| Metrics vanity | Đếm page view và link click | Đo time-to-success và coordination cost |
| One-size-fits-all | Mọi service bị ép cùng profile | Golden paths theo archetype và exception có kiểm soát |

### Maturity progression

1. **Discoverability:** catalog và tài liệu giúp tìm đúng công cụ.
2. **Repeatability:** template/defaults chuẩn hóa một phần công việc.
3. **Self-service capability:** API thực hiện được tác vụ độc lập.
4. **Orchestrated journey:** nhiều capability được điều phối qua operation.
5. **Productized platform:** có owner, SLO, support, feedback, lifecycle và roadmap.
6. **Continuous improvement:** metrics và user research liên tục cải thiện outcome.

Các mức này là lộ trình tham khảo, không phải chứng nhận. Một platform có thể orchestration tốt ở một journey và mới ở mức discoverability ở journey khác.

## 30. Checklist nghiệm thu: developer không còn phải tự điều phối từng bước

- [ ] Có journey map từ ý định tới service usable và lifecycle.
- [ ] Phân biệt rõ link portal, developer portal, self-service frontend và IDP workflow.
- [ ] Mỗi golden path có outcome, owner, support model và definition of Ready.
- [ ] Service catalog có stable IDs, owner/team, lifecycle, dependency và operational metadata.
- [ ] Input schema, defaults, validation và capability profiles được version.
- [ ] Self-service API nhận high-level intent và trả operation reference.
- [ ] Portal, CLI và API dùng chung workflow contract.
- [ ] Orchestrator quản lý dependency graph, step attempts và operation state.
- [ ] State transition có guard; client không thể tự set Ready.
- [ ] Policy/approval nằm trong journey và có reviewer, expiry, revalidation.
- [ ] Human task có assignee, deadline, escalation, context và audit.
- [ ] Mỗi step có capability owner, pre/postconditions, timeout và error contract.
- [ ] Dependency có stable reference, ownership và shared-resource semantics.
- [ ] Retry idempotent; partial failure có checkpoint và recovery path.
- [ ] Compensation không xóa shared resource hoặc gây side effect ngoài ý muốn.
- [ ] Reconciliation so sánh desired và observed state.
- [ ] Created, Configured, Healthy và Ready được phân biệt.
- [ ] Error message có reason, retryability, owner và next action.
- [ ] Developer biết operation đang chờ ai và cách escalation.
- [ ] Correlation nối request, operation, step, attempt và provider request.
- [ ] Dashboard theo dõi queue, approval, failure, recovery và Ready latency.
- [ ] Security guardrails được enforce trong API/orchestrator/provider boundary.
- [ ] Credential/secret không nằm trong portal form, queue hoặc logs.
- [ ] Có runbook cho operation stuck, provider outage và partial failure.
- [ ] Có một workflow owner chịu trách nhiệm outcome đầu-cuối.
- [ ] Template/golden path có version, migration và deprecation policy.
- [ ] Metrics đo time-to-first-success, handoff, ticket, rework và satisfaction.
- [ ] Developer feedback được đưa vào backlog có owner và priority.
- [ ] Có roadmap chuyển đổi từ link portal theo các journey có tác động cao.
- [ ] Chỉ công bố Ready khi postconditions và evidence đã được xác minh.

### Kết luận

**Nền tảng tập hợp nhiều liên kết nhưng người dùng vẫn phải tự phối hợp mọi bước** là dấu hiệu IDP mới giải quyết discovery, chưa giải quyết self-service journey. Developer vẫn phải hiểu dependency, mở ticket, tìm approver, theo dõi nhiều trạng thái và tự xử lý partial failure. Portal có thể là cửa vào tốt, nhưng coordination cần được chuyển thành workflow có contract, owner và state rõ ràng.

Một IDP thực sự hữu ích kết hợp **service catalog giàu ngữ cảnh, golden paths có version, API theo intent, orchestration, dependency graph, policy/approval, operation state machine, idempotent recovery, reconciliation, observability và product metrics**. Khi platform chịu trách nhiệm điều phối từ request tới Ready, developer tập trung vào sản phẩm của họ; platform team có thể đo, hỗ trợ và cải tiến toàn bộ trải nghiệm thay vì chỉ duy trì một tập hợp link.




