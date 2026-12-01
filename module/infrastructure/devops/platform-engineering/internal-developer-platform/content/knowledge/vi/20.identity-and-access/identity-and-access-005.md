# Phân biệt quyền của người yêu cầu với danh tính hệ thống thực thi

> **Chương:** Danh tính và quyền  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template, self-service API và các lộ trình chuẩn. Nền tảng kiểm soát quyền, chính sách bảo vệ, vòng đời tài nguyên và trải nghiệm nhà phát triển.

## 1. Bài toán: developer được yêu cầu, nhưng ai thực sự tạo tài nguyên?

Developer của team **billing** vào portal của IDP, chọn template cho `invoice-api` rồi yêu cầu tạo một object storage private trong môi trường staging. API xác nhận người đó được phép tạo resource thuộc team và quota còn đủ. Sau khi plan được duyệt theo chính sách, một **worker IaC** dùng quyền nhà cung cấp cloud để tạo bucket, thiết lập encryption, chặn public access và gắn workload identity.

Cả hệ thống đang có **nhiều danh tính, nhiều kiểu quyền**:

- **Người yêu cầu (requester):** có quyền đề nghị một capability cho service và môi trường cụ thể.
- **Người duyệt (approver), nếu có:** có quyền chấp thuận *một kế hoạch thay đổi cụ thể*.
- **Control plane/orchestrator:** có quyền điều phối workflow, đọc operation và điều kiện policy.
- **Worker/executor:** có danh tính kỹ thuật để chạy một operation đã được chấp thuận.
- **Ứng dụng được cấp tài nguyên (runtime workload):** có quyền sử dụng bucket sau khi cấp phát.
- **Provider identity:** credential/role trên cloud, cluster hoặc dịch vụ đích mà executor sử dụng trong phạm vi thời gian và hành động giới hạn.

**Quyền của requester không phải credential để thi hành thao tác cloud. Credential của executor cũng không chứng minh requester được phép thực hiện thao tác đó.**

Nếu nhầm hai lớp này, một lỗi thường xảy ra: bất cứ người dùng nào đã đăng nhập vào portal đều có thể yêu cầu worker có quyền admin xóa tài nguyên, vì worker chỉ nhìn thấy tên công việc trong queue mà không biết chủ thể, target và chính sách có thật sự cho phép không.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Tách **request authority**, **approval authority**, **execution authority** và **runtime usage authority**.
2. Giải thích khác biệt giữa service account, workload identity, access token của developer và provider credentials.
3. Thiết kế chuỗi authorization từ portal/CLI tới operation store, queue, worker, credential broker và cloud.
4. Dùng một operation đã kiểm chứng để giới hạn quyền thực thi; tránh confused deputy, impersonation sai và leo thang đặc quyền.
5. Kiểm soát plan digest, target, tenant/environment, thời hạn, idempotency và revalidation trước apply.
6. Phân biệt tình huống cần **on-behalf-of delegation** với tình huống nên dùng **service identity thực thi được ủy quyền**.
7. Xây audit chứng minh *ai yêu cầu, ai phê duyệt, hệ thống nào thi hành và resource cuối cùng ra sao*.
8. Kiểm thử các đường tấn công qua queue, worker, role, cross-tenant và quyền đã bị thu hồi.

## 2. Bốn loại quyền phải được mô hình hóa độc lập

| Loại quyền | Chủ thể điển hình | Đối tượng/hành động | Điều **không** tự suy ra |
|---|---|---|---|
| **Quyền yêu cầu** | Developer hoặc CI principal | `resource.provision.request` trên một service/environment | Quyền đăng nhập cloud console hoặc create mọi resource |
| **Quyền phê duyệt** | Service owner, data/security reviewer | Chấp thuận một operation/plan đúng scope | Quyền trực tiếp apply, sửa plan hoặc bỏ retention |
| **Quyền thực thi** | Platform worker/IaC runner | Gọi API backend theo approved operation | Quyền đề nghị/duyệt mọi thao tác, đọc dữ liệu ứng dụng |
| **Quyền sử dụng tài nguyên** | Application workload | Đọc/ghi object, truy cập DB schema hoặc queue | Quyền sửa hạ tầng, thay IAM, xóa resource |

**Bất biến:** Không loại quyền nào mặc nhiên bao hàm loại khác. Một developer có role `service-maintainer` chỉ trên staging không được hưởng quyền production của worker. Một worker có quyền tạo bucket cũng không được tự quyết định tạo bucket nào. Ứng dụng có quyền ghi object vào bucket không được thay bucket policy để trở thành public.

### Ví dụ hai request cùng loại resource

Người dùng A là maintainer của `invoice-api/staging`; người dùng B là maintainer của `payments-api/production`. Cả hai dùng cùng endpoint `POST /v1/resource-requests`. Worker ở cuối pipeline có thể dùng chung implementation adapter, nhưng **quyết định cho phép** phải khác về principal, service, environment, data class, quota và approval.

Không thể rút gọn thành “backend worker đã được phép chạy Terraform, nên mọi request tới nó đều hợp lệ”.

### Tách danh tính không có nghĩa nhân đôi người dùng

Developer vẫn chỉ cần đăng nhập SSO tổ chức một lần. Việc tách quyền xảy ra ở control plane: user gọi self-service API, platform đánh giá policy rồi giao thao tác có kiểm soát cho executor. Không yêu cầu người dùng giữ cloud access keys để làm việc theo golden path.

## 3. Principal, actor, subject và các quan hệ cần phân biệt

Thuật ngữ “identity của job” dễ gây nhầm vì một job có thể có nhiều chủ thể liên quan:

- **Authenticated principal:** danh tính đã được chứng minh tại điểm nhận request. Ví dụ `user://org/u-73` hoặc `workload://ci/repo-184`.
- **Requester:** chủ thể đã gửi yêu cầu có ngữ nghĩa sản phẩm. Phải được gắn từ principal đã xác minh, không từ body do client tự khai.
- **Beneficiary/resource owner:** service/team chịu trách nhiệm cho tài nguyên, có thể khác người đề nghị và khác người dùng runtime.
- **Approver:** principal có entitlement để duyệt plan/risk tier.
- **Orchestrator:** thành phần quản lý state machine của operation.
- **Executor/worker:** service principal thực sự chạy thao tác.
- **Backend assumed role/credential:** danh tính cloud/Kubernetes/managed service được worker dùng.
- **Runtime principal:** workload được cấp quyền sử dụng resource khi đã Ready.

### Chuỗi identity trong một operation

~~~mermaid
flowchart TD
    HUMAN["Human SSO principal"] -->|request + target| API["Platform API"]
    API --> AUTHZ["Verify user role + service ownership"]
    AUTHZ --> OP["Operation store: trusted intent"]
    REVIEWER["Approver principal"] -->|approve exact plan| OP
    OP --> QUEUE["Queue: operation ID"]
    QUEUE --> WORKER["Worker service principal"]
    WORKER --> BROKER["Credential broker / federation"]
    BROKER --> ROLE["Scoped provider role"]
    ROLE --> INFRA["Cloud resource"]
    APP["Runtime workload principal"] --> BIND["Resource access policy"]
    BIND --> INFRA
    WORKER --> AUDIT["Execution evidence"]
    API --> AUDIT
    OP --> AUDIT
~~~

Sơ đồ thể hiện các **trust boundaries**, không yêu cầu tách từng hộp thành một microservice. Quan trọng là hệ thống có thể chứng minh **tại sao** worker được phép dùng credential kỹ thuật để thi hành một action cụ thể.

### Stable identifier và provenance

Đừng dùng email làm khóa chính của audit hoặc permission: email có thể đổi hoặc được tái sử dụng. Đối với user OIDC, mapping từ issuer + subject đã kiểm chứng tới internal principal ID phù hợp hơn. Với CI, trust có thể dựa trên issuer, repository/project, ref, environment và runner attestation đã được xác thực.

Một `serviceRef` trong request **không phải bằng chứng người gọi chính là service**. Nó là định danh của tài nguyên/đơn vị sở hữu cần được giải quyết và phân quyền.

## 4. Các nguồn sự thật và điểm quyết định

| Nguồn | Nó xác minh gì? | Không thay thế được |
|---|---|---|
| **Organization IdP** | Authentication của nhân viên, SSO, MFA signal khi có | Authorization xóa database cụ thể |
| **Directory/team registry** | Membership và trạng thái nhân viên | Provider credential của runner |
| **Service catalog + ownership authority** | Service/team owner, quan hệ với resource | User token, approval đã ký |
| **Authorization service/PDP** | Role, scope, quan hệ và điều kiện cấp quyền | Quá trình thực thi backend |
| **Policy engine** | Quota, data class, retention, network, region, change risk | Chủ thể đã đăng nhập là ai |
| **Operation/approval store** | Intent, plan digest, approvals, state/revision | Trạng thái resource cloud hiện tại |
| **Credential broker** | Executor được cấp credential nào, TTL/scope | Quyền requester trên service |
| **Provider/resource observer** | Actual state và các điều kiện đã đạt | Lời hứa trong product contract |
| **Audit store** | Lịch sử principal/decision/execution | Quyết định thời gian thực |

Từ bản đồ này, có thể đặt **Policy Enforcement Point (PEP)** ở API và trước khi worker thực thi, dùng **Policy Decision Point (PDP)** và dữ liệu có provenance rõ ràng. Quyền nền tảng chỉ có ý nghĩa nếu tất cả write paths thực sự đi qua các điểm enforcement.

### Hai câu hỏi tách biệt ở các PEP

**Tại API:** “Principal A được phép yêu cầu thay resource R theo capability C và environment E không?”

**Tại worker:** “Worker W có quyền thực hiện operation O, đã được authorized/approved cho exact target R và plan P, trong state/policy hiện hành không?”

Không phải worker cố “đăng nhập thay user” và dùng user token để gọi Terraform. Worker dùng danh tính riêng, nhưng phải bị ràng buộc bởi kết quả authorization của workflow.

## 5. Ranh giới SSO và quyền cloud: vì sao không nên chuyển token người dùng tới runner

Một thiết kế hấp dẫn nhưng nguy hiểm là:

~~~text
Developer SSO access token
    -> Portal
    -> API
    -> Queue
    -> Terraform runner
    -> Cloud API
~~~

Thiết kế trên dễ tạo các rủi ro:

1. **Sai audience:** token cấp cho platform API không tự hợp lệ với cloud backend.
2. **Độ nhạy cảm của token:** access/refresh token của người dùng có thể bị copy vào queue, logs, dead-letter queue, plan artifact hoặc worker filesystem.
3. **Token hết hạn:** job chạy hàng giờ có thể hết phiên dù request ban đầu đã được chấp thuận.
4. **Tài khoản cá nhân trở thành dependency của vận hành:** nhân viên nghỉ việc khiến pipeline dừng hoặc để lại quyền khó thu hồi.
5. **Không đủ quyền cloud:** developer không nên được cấp admin để Terraform chạy.
6. **Khó audit đúng:** cloud logs ghi user login/role không đủ thông tin về plan, approval và worker.
7. **Confused deputy:** runner có thể dùng credential mạnh hơn token nhưng thiếu policy ràng buộc hành động.

**Mô hình khuyến nghị:** Human token dùng để chứng minh **quyền yêu cầu tới platform API**. Sau authorization và approval, worker nhận một **trusted operation reference**; credential broker cấp **executor credentials riêng** cho operation/backend phù hợp.

### Khi nào cần on-behalf-of?

Một vài nghiệp vụ yêu cầu thực sự ủy quyền danh tính người dùng tới **downstream API** để giữ quyền theo dữ liệu của người đó, ví dụ đọc một tài liệu mà chính người đó có quyền trên hệ thống ngoài. Khi ấy có thể dùng **delegated authorization/token exchange** theo tiêu chuẩn và hỗ trợ của hệ thống đích, với audience/scope/subject/actor rõ.

Nhưng **on-behalf-of không mặc định thích hợp cho IaC provisioning**:

- IaC operation thường chạy bất đồng bộ, có approval và có thể kéo dài hơn phiên human.
- Provider credentials cần quyền kỹ thuật, không giống quyền self-service của user.
- Một operation có thể do CI request, data owner approve, worker khác execute.

Nếu cần delegation thật, không tự chuyển tiếp access token dành cho API A sang API B; phải sử dụng flow được hỗ trợ, thực thi least privilege và ghi cả **subject** lẫn **actor** theo ngữ nghĩa của token/ủy quyền đó. Không được tự gắn claim `act_as=user` trong JSON để thay bằng chứng tin cậy.

## 6. Thiết kế API: human permission phải kiểm tra đúng resource và action

Một request self-service có thể đơn giản:

~~~http
POST /v1/services/invoice-api/environments/staging/resources
Authorization: Bearer <token-danh-cho-platform-api>
Content-Type: application/json

{
  "capability": "object-storage/private-standard",
  "requestedName": "invoice-documents",
  "retentionDays": 90
}
~~~

Token là placeholder. Backend API cần:

1. **AuthN:** issuer, audience, signature, lifetime và token purpose; ánh xạ thành internal principal.
2. **Active principal:** user chưa bị disabled, thuộc tenant đúng.
3. **Target resolution:** lấy `serviceRef` và `environmentRef` thật từ inventory/catalog có authority, không tin tên tùy ý.
4. **AuthZ:** principal có quyền `resource.provision.request` trên service/environment và capability tương ứng.
5. **Action policy:** quota, cost/risk, data class, network, region, encryption, retention.
6. **Plan:** nếu tạo preview, phân loại tác động và bảo vệ artifact.
7. **Approval:** nếu cần, lưu workflow ràng buộc exact plan; chưa được execute.
8. **Operation store:** ghi intent và trạng thái trusted trước khi enqueue.
9. **Audit:** lưu requester/decision/policy version/target mà không lưu token.
10. **Response:** trả operationRef, phase và lý do, không hứa tài nguyên đã Ready trước observation.

### Phòng chống BOLA/IDOR

Người thuộc team billing không thể đổi `serviceRef` trong URL thành `payments-api` rồi cấp resource ở tenant khác. Kiểm tra quyền phải **gắn với từng resource** — không chỉ role `developer` toàn cục hoặc việc resource ID khó đoán.

Với request migration/connection binding có **source và destination**, API phải xác minh những target đó theo chính sách, không chỉ service ở URL.

### Mẫu quyết định có ngữ nghĩa rõ

~~~text
AUTHN = ValidHumanPrincipal(user://org/u-73)
AUTHZ = AllowRequest(
    action=resource.provision.request,
    target=environment://billing/invoice-api/staging
)
POLICY = AllowToPlan(
    capability=object-storage/private-standard
)
EXECUTION = NotYetAuthorized
~~~

Kết quả `AllowRequest` không phải quyền worker execute. Một security baseline có thể chặn apply dù user đúng role.

## 7. Operation là “cầu nối” được kiểm soát giữa request và execution

Nếu API đưa nguyên user request vào queue, worker có thể bị lừa bởi field `approved: true` hoặc thay `resourceId`. Thay vào đó, API tạo **operation có nguồn gốc tin cậy**, chứa ý định được ràng buộc và các reference có kiểm soát.

### Operation contract minh họa

~~~yaml
apiVersion: platform.example.org/v1
kind: PlatformOperation
metadata:
  operationId: op-invoice-storage-271
  tenantRef: tenant://company
  generation: 3
spec:
  requestedBy: user://org/u-73
  requestSource: developer-portal
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/staging
  requestedAction: resource.provision.request
  targetLogicalRef: storage://billing/invoice-api/staging/documents
  capabilityRef: object-storage/private-standard@v1
  desiredRevision: "git:example-abc123"
  idempotencyKeyRef: keyref://op-invoice-storage-271
status:
  phase: Eligible
  authorization:
    decisionRef: authz://decision-271
    policyVersion: "v5"
    checkedAt: "2026-12-01T08:05:00Z"
  plan:
    planRef: plan://restricted/op-invoice-storage-271
    digest: "sha256:illustrative-only"
    stateGeneration: 42
  approval:
    phase: NotRequired
  execution:
    leaseVersion: 0
    executorRef: null
  conditions:
    ResourceReady: Unknown
~~~

Đây là **schema giả định**, không phải API tiêu chuẩn hay dữ liệu của tổ chức cụ thể. Các giá trị như thời gian, revision và digest chỉ minh họa.

### Ý định phải bất biến hoặc có revision được kiểm soát

Các trường sau không được đổi âm thầm sau khi plan/approval: requester, service/resource target, tenant/environment, action, capability/version, desired revision, implementation/module version, plan digest, state context.

Những trường trạng thái như `phase`, `leaseVersion`, `observedConditions` có thể đổi thông qua **state machine có quyền**, không phải do client tự PATCH. Nếu người dùng muốn thay instance class hoặc target, cần revision/plan mới và policy re-evaluation theo hợp đồng.

### Operation ID không phải bearer secret

Nếu ai có `operationId` cũng gọi được endpoint execution, đó chỉ là đổi tên một lỗ hổng. Worker phải có service identity và entitlement nhận loại operation phù hợp; operation còn phải ở phase được phép, version hiện tại và đúng tenant.

## 8. Kiểm tra ở worker: quyền hệ thống không phải quyền cho mọi job

Worker có thể có credential cloud và job queue, nhưng **service credential chỉ chứng minh nó là worker**. Muốn thực thi, nó phải được **ủy quyền cho operation cụ thể**.

### Checklist pre-execution

1. Xác thực danh tính worker với operation store, queue hoặc orchestrator.
2. Kiểm tra worker được phép xử lý tenant/capability/backend tương ứng.
3. Load operation từ nguồn được bảo vệ, không tin raw queue payload.
4. Atomic claim trên operation ở trạng thái Eligible và generation đúng.
5. Kiểm tra approval, plan digest, policy/identity/resource preconditions.
6. Revalidate requester quyền hoặc delegation theo chính sách khi có thay đổi.
7. Kiểm tra state generation, lock, destructive impacts và owner/consumer hiện tại.
8. Yêu cầu broker cấp quyền backend hẹp gắn operation và thời hạn.
9. Apply đúng kế hoạch, ghi checkpoints và kết quả provider.
10. Observe/verify các conditions đã cam kết trước khi công bố Ready.

~~~text
execute(worker, operationId, expectedGeneration):
    verifyServiceIdentity(worker)
    op = trustedStore.get(operationId)

    require(worker.allowedTenant(op.tenantRef))
    require(worker.allowedCapability(op.capabilityRef))
    require(op.phase == "Eligible")
    require(op.generation == expectedGeneration)
    claim = trustedStore.claimAtomically(op, worker.identity)

    requireCurrentAuthzAndPolicy(op)
    requireValidApprovalsBoundToExactPlan(op)
    requirePlanStateRevisionAndLockValid(op)

    grant = broker.issueShortLivedScopedCredential(
        worker=worker.identity,
        operationId=op.id,
        target=op.targetLogicalRef,
        actions=op.approvedPlanActions
    )
    result = adapter.applyExactApprovedPlan(op.planRef, grant)
    persistCheckpointsAndAudit(result)
    verifyObservedConditions(op)
~~~

Đây là pseudocode. Một implementation thật phải xử lý timeout, provider idempotency, credential expiry và partial failure. **Không dùng “job đến từ queue nội bộ” làm bằng chứng độc lập rằng requester có quyền**.

### Hai điểm enforcement không thay thế nhau

- **API PEP** chống người dùng không có quyền yêu cầu, kể cả khi bypass UI.
- **Worker PEP/broker** chống replay, queue injection, stale privilege, plan substitution và operation không được phép.

Cloud IAM/backend policies bổ sung một lớp hạn chế blast radius nếu API hoặc worker có bug.

## 9. Hệ thống cấp credential ngắn hạn phải ràng buộc operation

Một hệ thống thực thi thường cần quyền cao hơn user để provision resource. Đưa một long-lived organization-admin key vào worker container là lựa chọn dễ triển khai nhưng có **blast radius** lớn.

### Cách thiết kế credential broker

~~~mermaid
sequenceDiagram
    participant W as Platform Worker
    participant O as Operation Store
    participant P as Policy/Authorization
    participant B as Credential Broker
    participant I as Identity Federation/STS
    participant C as Cloud/Cluster API
    W->>O: Claim op-271, attest worker identity
    O-->>W: Trusted intent + plan refs
    W->>P: Pre-apply revalidation
    P-->>W: Eligible execution context
    W->>B: Request credential for exact op/target
    B->>O: Verify phase, lease, plan digest, tenant
    B->>P: Verify policy/allowed backend scope
    B->>I: Exchange trusted workload assertion / assume scoped role
    I-->>B: Short-lived provider credential
    B-->>W: Scoped grant / credential reference
    W->>C: Apply approved plan
    C-->>W: Provider operation outcome
    W->>O: Persist evidence + observed status
~~~

Broker và STS có thể kết hợp hoặc do provider trực tiếp cung cấp. Điều không thay đổi là **credential grant dựa trên operation đáng tin**, không dựa vào trường `requestedRole: admin` do client cung cấp.

### Tính chất của grant lý tưởng

| Thuộc tính | Mục đích |
|---|---|
| **Issuer/attestation** | Chứng minh worker đang chạy trong trust domain được phép |
| **Audience/backend** | Credential dùng đúng API/role đích |
| **Tenant/account/project** | Không chạy nhầm tài nguyên tổ chức khác |
| **Operation ID + plan digest** | Gắn quyền với một thay đổi được duyệt |
| **Allowed actions** | Không cho thao tác ngoài plan |
| **Resource/namespace scope** | Giảm phạm vi resource có thể tác động |
| **Short TTL** | Giới hạn thời gian dùng credential nếu bị lộ |
| **Revocation/control** | Dừng cấp mới khi operation bị hủy/thu hồi |
| **Audit session metadata** | Nối provider action với operation/executor |
| **Rotation/recovery** | Hỗ trợ job dài và thay identity mà không lưu key vĩnh viễn |

Không phải cloud provider nào cho phép ràng buộc IAM trực tiếp tới một operation ID hoặc một resource mới chưa tồn tại. Khi hạn chế backend không cho thực thi policy đủ tinh, cần tách account/project, role theo capability, namespace, managed policy, controller-side constraints và kiểm soát bổ sung — **không tuyên bố đã đạt quyền tối thiểu chỉ vì có một role tên “scoped”**.

### Ranh giới quan trọng

Credential broker có thể phát credential **đủ quyền về kỹ thuật** để một adapter triển khai plan, nhưng nó không phải PDP quyết định quyền requester. Nó phải kiểm tra/tiêu thụ bằng chứng quyết định hiện hành từ control plane trước khi phát.

## 10. Những mẫu thực thi: Terraform, Kubernetes và managed API

Cách áp quyền kỹ thuật khác nhau giữa backend; hợp đồng của IDP vẫn phải nhất quán về **request authorization, execution authorization và observed state**.

### Terraform/OpenTofu

Worker được phép chạy `plan/apply` trên root module/state được sở hữu bởi một scope đã khai báo. Các rủi ro:

- State backend có thể chứa bí mật hoặc thông tin nhạy cảm; quyền đọc/ghi state phải phân tách.
- State lock xử lý concurrency, **không** xác thực requester.
- Runner có thể nhận biến từ client; không nên cho raw module source, arbitrary provider credentials hoặc state path.
- Saved plan cần bảo vệ, gắn digest, module/plugin version và state generation.
- Quyền cloud account quá rộng có thể tạo/sửa/xóa resource nằm ngoài approved capability nếu module hoặc inputs bị thao túng.
- Một apply thành công chưa chứng minh workload access/backup/private conditions đã hiệu lực.

### Kubernetes controller/operator

Một controller chạy bằng Kubernetes service account có thể reconcile tài nguyên theo desired state. **Kubernetes RBAC cho controller** phải hạn chế kinds/namespaces/verbs khi khả thi. Việc requester được phép tạo một Custom Resource trong namespace không tự chứng minh họ được phép:

- Gắn cluster-wide role.
- Chọn secret của namespace khác.
- Tạo resource có external resource ID/tenant không tương ứng.
- Truy cập cloud provider credentials của operator.

Admission/mutating/validating policies và reconciler phải kiểm tra trust boundary. Đặc biệt, **một controller có quyền cluster-wide có thể bị biến thành confused deputy** nếu chấp nhận arbitrary target refs từ untrusted custom resources.

### Managed service API

Một managed API có thể trả `202 Accepted` và provision bất đồng bộ. API token của worker có thể truy cập account/project có hạn; cần:

- Idempotency key/provider request token nếu dịch vụ hỗ trợ.
- Read-after-write/reconcile khi timeout không rõ.
- Permission cho async polling/verification tách khỏi delete permission.
- Xuất actual operation/status, không coi HTTP 202 là Ready.
- Phân loại lỗi quota, network, policy và provider khác nhau.

### So sánh

| Backend | Identity executor | Kiểm soát concurrency | Đầu ra cần verify |
|---|---|---|---|
| Terraform/OpenTofu | Scoped provider role + state backend identity | Platform queue + backend state lock | State/resource actual conditions |
| Kubernetes | Controller service account + external workload identity khi cần | ResourceVersion/reconciliation, leader/claim, platform operation | CR/status, workload ready, access policies |
| Managed API | Scoped API/service principal | Idempotency/ETag/operation token tùy API | Async state, policy và connectivity |
| On-prem operator | Service identity + vault-issued credentials | Queue/lease + operator reconciliation | Inventory, data protection, health |

**Không chuẩn hóa sự khác biệt bằng cách nói mọi backend có transaction hoặc rollback tự động.** Một workflow nhiều provider có thể hoàn tất một phần và cần runbook thay vì tự xóa dữ liệu.

## 11. Danh tính thực thi với state backend, key và secrets

Ngay cả khi runner chỉ được apply một plan, nó thường phải đọc/write **IaC state**, truy cập provider credentials, secret references và artifacts. Đây là các quyền khác nhau và cần ranh giới riêng.

| Asset | Quyền cần xem xét | Hậu quả nếu cấp quá rộng |
|---|---|---|
| **IaC remote state** | Read/write/lock đúng workspace, versioning và encryption | Lộ secret, sửa state của team khác |
| **Provider credential/role** | Assume/exchange theo tenant/capability/environment | Xóa resource ngoài scope |
| **Plan artifact** | Planner/approver/runner truy cập theo nhiệm vụ | Lộ diff, credential nhạy cảm, plan substitution |
| **Secret store** | Đọc những secret refs cần cho operation | Trộm API keys, database passwords |
| **Encryption key/KMS** | Use/decrypt và grant theo resource/context | Truy cập dữ liệu không phù hợp |
| **Catalog inventory** | Đọc quan hệ owner, ghi observed updates | Giả resource owner/Ready |
| **Audit/log sink** | Append events, chống sửa/xóa tùy ý | Che giấu hành động |
| **Queue/DLQ** | Read đúng topic, ack/quarantine | Injection/replay hoặc lộ payload |

**Một worker không nên có quyền đọc mọi state backend của toàn công ty** chỉ vì nó là “provisioner chung”. Nếu có shared runner, cần identity partition, access broker và workspace scoping. Một job độc hại không được chọn tùy ý đường state `production/other-team.tfstate`.

### Secrets và output references

Cung cấp output như endpoint, secretRef hoặc connectionRef có kiểm soát qua catalog/API. **Không trả raw provider credentials hoặc database password** như “kết quả cấp phát” cho tất cả người từng xem service. Quyền xem output metadata và quyền lấy secret value là những permission riêng.

### Temporary filesystem và log leakage

Một runner có thể lưu plan/state tạm trên disk, dump environment variables hoặc ghi HTTP Authorization header khi debug. Cần sandbox isolation, cleanup, log redaction, retention và access controls; tránh lưu tokens dài hạn trong container image, Git repo hoặc message queue.

## 12. Luồng operation từ yêu cầu tới kiểm chứng sau thực thi

Một quy trình end-to-end gồm nhiều điểm quyết định và nhiều danh tính:

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Authenticated: Verify requester
    Authenticated --> AuthorizedRequest: Check service/resource permissions
    Authenticated --> Rejected: Invalid principal
    AuthorizedRequest --> Planning: Validate capability and policy
    AuthorizedRequest --> Rejected: AuthZ denied
    Planning --> PolicyBlocked: Hard guardrail
    Planning --> AwaitingApproval: Review required
    Planning --> Eligible: Low-risk auto-allow
    AwaitingApproval --> Eligible: Exact plan approved
    AwaitingApproval --> Rejected: Approval denied/expired
    Eligible --> Claimed: Worker identity + atomic lease
    Claimed --> PreApplyCheck: Current authz/policy/plan
    PreApplyCheck --> Planning: Plan/state stale
    PreApplyCheck --> Rejected: Authorization revoked
    PreApplyCheck --> Executing: Grant scoped provider identity
    Executing --> Verifying: Backend completed/accepted
    Executing --> RecoveryRequired: Partial or unknown result
    Verifying --> Ready: Observed conditions satisfied
    Verifying --> RecoveryRequired: Missing conditions
    Ready --> [*]
    Rejected --> [*]
    PolicyBlocked --> [*]
~~~

Đây là state machine minh họa; một IDP có thể chọn phase names khác. Dù tên trạng thái nào, **request accepted không có nghĩa execution authorized**, **execution authorized không có nghĩa backend Ready**.

### Kiểm tra theo từng giai đoạn

| Giai đoạn | Principal/identity dùng | Câu hỏi bắt buộc |
|---|---|---|
| Request/admission | Human/CI | Có quyền đề nghị trên service, target, environment? |
| Planning | Trusted planner service | Plan đúng contract và safe assumptions? |
| Approval | Human reviewer | Reviewer có entitlement đúng action/plan, không self-approve trái policy? |
| Queue/claim | Worker service identity | Worker được phép claim đúng tenant/capability/operation? |
| Pre-apply | Current requester/delegation evidence + worker | Context/approval/plan/policy còn hợp lệ? |
| Apply | Short-lived provider identity | Chỉ thay resource/actions đã duyệt? |
| Verification | Observer/controller identity | Resource đạt encryption, private, backup, access conditions? |
| Catalog update | Inventory sync identity | Trạng thái là kết quả quan sát có provenance, không do client tự khai? |

Không nên giữ Terraform state lock trong suốt thời gian chờ người duyệt. Sử dụng operation queue và pre-apply state/version verification; state lock dùng khi thao tác backend phù hợp semantics của nó.

## 13. Phê duyệt thay đổi không phải “cho worker toàn quyền”

Đối với thay đổi production hoặc thao tác nguy hiểm, policy có thể yêu cầu người khác phê duyệt. Quyền **approve** phải riêng với quyền **request**, **execute** và **use resource**.

### Ví dụ ba chủ thể trong một yêu cầu xóa

- **Requester:** maintainer của invoice-api, có `resource.delete.request` đối với database do service sở hữu.
- **Data approver:** người chịu trách nhiệm dữ liệu, được phép xem plan và đánh giá retention/backup; không cần cloud admin.
- **Executor:** worker có quyền cloud/API xóa resource sau khi operation hợp lệ; không tự xác nhận approval.

~~~mermaid
sequenceDiagram
    participant D as Developer requester
    participant A as Platform API
    participant P as Planner/Policy
    participant R as Authorized reviewer
    participant O as Operation store
    participant W as Worker
    participant C as Cloud provider
    D->>A: Request delete(resourceRef)
    A->>P: Check requester role, owner, data policy
    P-->>A: Plan P1 + approval required
    A->>O: Persist trusted intent and digest P1
    R->>A: Approve operation P1
    A->>A: Authenticate reviewer, AuthZ and SoD
    A->>O: Record approval bound to digest and target
    O-->>W: Eligible operation notification
    W->>O: Claim and revalidate operation
    W->>C: Execute exact approved deletion with scoped role
    C-->>W: Provider outcome
    W->>O: Store verification and audit
~~~

**Một nút Approve chỉ xuất hiện với reviewer trong UI không đủ.** Approval API phải xác minh reviewer entitlement trên đúng scope, ngăn self-approval khi separation of duties yêu cầu và không tin `approvedBy`/`approved=true` trong request do requester tạo.

### Approval cần ràng buộc điều gì?

| Trường | Lý do |
|---|---|
| `requesterRef` | Ai khởi xướng, cho phép đối chiếu trách nhiệm |
| `reviewerRef` | Ai phê duyệt và có quyền nào lúc phê duyệt |
| `resourceRef` và environment | Ngăn dùng approval của staging cho prod |
| `action` và impact class | Phân biệt create/update/delete/replace |
| `planDigest` và desiredRevision | Không thi hành plan khác |
| `policyVersion`/risk tier | Biết quy tắc nào được xem xét |
| `expiresAt` | Tránh plan tồn tại vô hạn |
| `separationOfDutiesEvidence` | Chứng minh người duyệt độc lập nếu cần |
| `observedPreconditions` | Retention, backup, legal hold, quota và state |

**Duyệt một plan không có nghĩa được bỏ mọi hard guardrail.** Nếu resource đang trong legal hold, reviewer thông thường không được cấp quyền bỏ retention chỉ bằng một click. Ngoại lệ nếu có phải qua quy trình/authority riêng và được audit.

### Khi người duyệt mất quyền trước apply

Policy phải xác định approval vẫn có giá trị hay cần kiểm tra lại nếu reviewer đã rời team hoặc account bị disabled. Không có quy tắc duy nhất cho mọi tổ chức; điều quan trọng là **quy định rõ và kiểm chứng trước thực thi**, đặc biệt với thao tác destructive.

## 14. CI/GitOps: requester có thể là workflow, không phải một nhân viên

Một golden path có thể cho phép triển khai bằng PR merge. Pipeline do hệ thống CI kích hoạt, không có browser session hoặc thao tác login của developer tại thời điểm job chạy.

### Bốn nguồn danh tính cần phân biệt

| Vai trò | Ví dụ | Bằng chứng cần |
|---|---|---|
| Code author | Người tạo commit/PR | Source control commit/PR metadata đã xác thực theo integration |
| Change approver | Reviewer của PR/deployment gate | Quy trình phê duyệt riêng, quyền và thời điểm |
| Pipeline requester | CI workload principal | Federated token/attestation đúng repo, branch, environment |
| Platform executor | IaC/deployment runner | Operation authorization và scoped backend credential |

Một commit author không tự trở thành principal có quyền deploy. Một bot có quyền gọi API cho staging không tự có quyền production. Việc PR được merge không chứng minh data owner đã chấp thuận xóa database nếu deployment plan có destructive changes.

### Workload identity federation

Một luồng hợp lý:

1. CI runner lấy một workload assertion từ nguồn tổ chức tin cậy.
2. Platform API/broker kiểm tra issuer, audience, subject, repository/project, ref, workflow, environment và những thuộc tính được hỗ trợ.
3. Control plane ánh xạ principal tới quyền `deployment.request` trên service/environment đúng.
4. Plan và policy chạy trên revision/artifact đã cố định.
5. Approval nếu cần được kiểm tra riêng.
6. Worker thực thi với identity hạ tầng riêng, không dùng PAT của người viết commit.

~~~yaml
# Trust policy minh họa, không phải cú pháp native của CI hoặc provider
apiVersion: platform.example.org/v1
kind: AutomationRequestPolicy
metadata:
  name: invoice-api-deploy
spec:
  allowedIssuers: ["https://ci.example.org"]
  allowedSubjects:
    - "repo:team-billing/invoice-api:environment:staging"
  audience: platform-api
  permissions:
    - action: deployment.request
      scope: environment://billing/invoice-api/staging
  disallow:
    - production-direct-execution
  require:
    - approved-artifact-reference
~~~

**Không tin tên repository/branch trong JSON do một caller tùy ý gửi**. Broker phải kiểm tra chúng nằm trong identity token/attestation được phát bởi CI đáng tin và có semantics đã cấu hình. Cần chống việc forks, pull requests không tin cậy hoặc reusable workflow được dùng để lấy quyền production.

### Không gắn CI vào tài khoản nhân viên

Một pipeline dùng personal access token của một kỹ sư có thể tiếp tục sau khi kỹ sư chuyển nhóm hoặc bị vô hiệu hóa, hoặc ngược lại dừng deployment lúc họ nghỉ việc. Hãy dùng automation principal có owner team, scope, credential lifecycle, audit và process thu hồi độc lập.

## 15. Quyền sử dụng tài nguyên của ứng dụng là một tầng khác

Sau khi worker tạo database, cần cho `invoice-api` kết nối bằng workload identity. **Quyền của developer để yêu cầu database** không giống **quyền runtime để đọc/ghi dữ liệu**.

### Ví dụ quyền cụ thể

| Principal | Permission | Phạm vi |
|---|---|---|
| `user://org/u-73` | `resource.provision.request` | staging của invoice-api |
| `worker://platform/db-provisioner` | `operation.execute` | approved DB operations trong tenant cho phép |
| `cloud-role://provisioner/staging` | Tạo DB, cấu hình IAM, backup theo policy | Resource/account scope phù hợp |
| `workload://billing/invoice-api/staging` | Kết nối DB, đọc/ghi schema được chỉ định | Một database và schema tương ứng |
| `user://org/data-approver-5` | `operation.approve` | data-bearing operations theo policy |

**Không dùng cùng một service account để vừa tạo database, vừa làm ứng dụng chạy production.** Provisioning credentials thường có quyền thay cấu hình mạnh hơn những gì workload cần khi vận hành.

### Identity binding qua catalog không tự sinh quyền

Service catalog có thể ghi:

~~~yaml
serviceRef: service://billing/invoice-api
environment: staging
dependencies:
  - resourceRef: database://billing/invoice-api/staging/invoices
    accessProfile: read-write-app
~~~

Đây là metadata/desired binding minh họa. Nó không phải bằng chứng process đang chạy là invoice-api và cũng không phải IAM policy đã effective. **Identity controller** cần kiểm tra nguồn runtime principal, scope, data owner policy, tạo access binding và quan sát kết quả thực tế.

Một trường `serviceRef` hoặc `accessProfile` có thể được yêu cầu từ template nhưng **không cho client tự chọn workload khác** để lấy quyền đọc dữ liệu của họ.

### Tách connectionRef và secret

Portal có thể trả connection reference/endpoint/secretRef; chỉ component có permission phù hợp mới được resolve secret hoặc credential. Quyền xem service catalog không đủ để lấy database password, encryption key hay raw Terraform state.

## 16. Tài nguyên dùng chung: requester của một service không trở thành owner của target

Một application có thể dùng shared queue, network hoặc database do team nền tảng khác sở hữu.

Ví dụ team billing muốn cho `invoice-api` đọc dữ liệu từ `customer-profile-db` thuộc team data-platform.

### Hai mặt của authorization

1. **Source service:** người yêu cầu được phép sửa dependency/access requirements của invoice-api không?
2. **Target shared resource:** data-platform có cho phép binding read-only tới database không, dưới điều kiện data classification, residency và consumer policy?

~~~mermaid
flowchart LR
    BILLING["Team billing"] -->|owns| SERVICE["invoice-api"]
    DATA["Team data-platform"] -->|owns| DB["customer-profile-db"]
    REQUESTER["Billing developer"] -->|requests access for| SERVICE
    SERVICE -->|consumer relationship| DB
    POLICY["Data owner authorization"] -->|allows binding only| ACCESS["Runtime access grant"]
    ACCESS --> DB
    WORKER["Identity binding controller"] -->|applies approved grant| ACCESS
~~~

Worker có thể có quyền kỹ thuật tạo IAM binding, nhưng **không tự cấp quyền bằng cách tin rằng requester sở hữu source service**. Target owner/policy vẫn phải cho phép. Một consumer được phép remove connection binding của mình không có quyền xóa shared DB còn nhiều consumer.

### Một API cần kiểm tra nested target

~~~json
{
  "sourceServiceRef": "service://billing/invoice-api",
  "targetResourceRef": "database://data-platform/customer-profile-db",
  "accessProfile": "read-only",
  "ownerTeam": "billing"
}
~~~

Trường `ownerTeam` do requester điền không có thẩm quyền. API phải resolve cả source/target trong registry có provenance. Worker kiểm tra **operation/approval hợp lệ cho đúng target** trước khi dùng credential tạo binding.

## 17. Multi-tenant và không gian quyền của executor

Một IDP có thể phục vụ nhiều business unit, account, region hoặc tenant. Một worker dùng chung cho tất cả không được trở thành cầu nối vượt ranh giới.

### Ba phạm vi phải khớp

- **Principal scope:** requester thuộc tenant nào, được quyền gửi yêu cầu trên resource nào?
- **Operation scope:** target/capability/environment/tenant và plan nào đã được xác minh?
- **Executor scope:** worker/role/cloud account nào được phép thực thi đúng operation đó?

Nếu requester thuộc tenant A, operation nhắm resource tenant B chỉ hợp lệ qua một workflow cross-tenant có thẩm quyền rõ. Nếu không, phải bị từ chối ở API và worker/broker; không chỉ ẩn resource ở portal.

### Một số lỗi dễ mắc

| Lỗi | Hậu quả | Kiểm soát |
|---|---|---|
| Group mapping theo tên `developers` | Role tenant B bị cấp cho principal tenant A | Group ID + issuer/tenant |
| Worker chọn `accountId` từ request | Ghi resource sang production account khác | Trusted account mapping |
| Một admin key cho nhiều tenant | Bug worker tác động rộng | Separate roles/accounts, scoped broker |
| State key có thể chọn tùy ý | Đọc/sửa state team khác | State workspace ownership + backend RBAC |
| Owner được xác định bằng string prefix | Nhầm `billing` và `billing-legacy` | Stable resource graph, typed identity |
| Queue message lộ tenant target | Worker trái quyền claim được job | Queue ACL, claim policy, tenant-scoped workers |
| Data logs chung không phân quyền | Lộ policy/plan/credentials tenant khác | Audit/log ACL, redaction, partition |

### Khi phải dùng worker chung

Một shared worker pool có thể tiết kiệm chi phí nếu workload isolation được thực hiện nghiêm ngặt: service identity có role giới hạn, operation claim xét tenant/capability, credential được phát theo job, sandbox và ephemeral filesystem, không dùng chung credential dài hạn, resource inventory và logs phân quyền. Một lựa chọn khác là pool/workers riêng theo environment hoặc risk tier.

**Không đánh đổi tenant isolation chỉ vì tất cả queue messages trông giống nhau.**

## 18. Thay đổi quyền khi operation còn đang chờ

Một operation tạo từ portal có thể chờ nhiều giờ trong trạng thái AwaitingApproval, Queued hoặc WaitingForLock. Trong thời gian đó:

- Requester nghỉ việc/chuyển team hoặc bị rút role.
- Service đổi owner.
- Approver bị rút entitlement.
- Quy tắc security đổi.
- Resource phát sinh retention/legal hold.
- Plan trở nên stale vì state đổi.
- Worker bị rotate sang identity/capability mới.

### Phân biệt authorization ban đầu và quyền thực thi hiện hành

**AuthZ tại request time** trả lời “người này có quyền gửi yêu cầu lúc T0 không?”; nó là bằng chứng lịch sử. **Pre-apply authorization** trả lời “operation này có còn được phép thi hành lúc T1 theo policy không?”

Quyết định có thể phụ thuộc loại hành động:

| Operation | Khi requester đổi team | Ví dụ chính sách |
|---|---|---|
| Preview không side effect | Có thể hết hạn và yêu cầu login lại | TTL/visibility |
| Create staging chưa chạy | Có thể hủy hoặc chuyển cho owner mới | Reauthorize owner/service |
| Deployment đã được release owner duyệt | Có thể tiếp tục nếu approval độc lập còn hợp lệ | Approved delegation |
| Delete database production | Thường cần kiểm tra lại chặt | Owner, data policy, plan, approver |
| Scheduled recovery qua incident | Phụ thuộc incident grant và operator role | Time-bounded emergency process |
| Long-running data migration | Không tự rollback khi requester nghỉ | Chuyển operational ownership có audit |

**Không có quy tắc phổ quát rằng mọi job phải hủy nếu requester mất quyền**, cũng không được coi approval ban đầu là quyền vĩnh viễn. Policy phải định nghĩa trường hợp *quyền của user* và trường hợp *ủy quyền đã chuyển thành một workflow có owner độc lập*, với điểm revalidation cụ thể.

### TOCTOU: time of check khác time of use

~~~text
09:00  Requester có role billing maintainer; tạo plan.
09:03  Plan P1 được approve bởi reviewer hợp lệ.
09:06  Service ownership đổi sang team payments.
09:08  Worker claim operation cũ.
09:09  Worker nhận diện owner/policy/plan context đã thay đổi.
09:10  Tùy policy: Reauthorize / Replan / Block / Transfer owner.
~~~

Không sửa plan rồi âm thầm apply với approval cũ. Một request có thể cần preview/approval lại; worker phải công bố reason và trạng thái có thể phục hồi.

## 19. Identity rotation, TTL và thu hồi quyền backend

Quyền thực thi không thể an toàn nếu phụ thuộc credential vô thời hạn. Nhưng các operation dài cũng không nên bị phá giữa chừng vì hết token mà không có cơ chế tiếp tục.

### Quy trình credential phù hợp

1. Worker khởi chạy với service identity do runtime được tin cậy phát hành.
2. Khi nhận đúng operation, nó yêu cầu scoped provider grant.
3. Broker kiểm tra lease, operation phase, target, plan và policy.
4. Credential có TTL phù hợp; key/token không ghi vào logs, queue hay catalog.
5. Nếu operation dài hơn TTL, renewal/token exchange phải được kiểm tra lại theo workflow.
6. Khi operation hủy hoặc bị thu hồi, **ngừng cấp credential mới** và thu hồi credential cũ nếu backend hỗ trợ.
7. Nếu không thể thu hồi token đã phát tức thì, cần TTL ngắn, limit scope và theo dõi side effects còn có thể xảy ra.
8. Sau apply, credential hết hạn hoặc bị hủy theo khả năng backend, runner sandbox được dọn.

### Những giới hạn cần hiểu

- Xóa một role binding trong IDP không tự thu hồi **mọi cloud session token đã phát**.
- Disable nhân viên trong IdP không nhất thiết hủy một operation đã được ủy quyền theo chính sách độc lập.
- Rotate secret của runner không tự sửa audit về actor của các operation cũ.
- Revocation có thể phải kết hợp token expiry, provider session controls, broker denylist và operation cancellation.
- Không nhất thiết credential nào cũng hỗ trợ resource-level condition/operation ID; cần công bố và giảm blast radius bằng cách khác.

### Khi credential hết hạn giữa apply

Worker cần nhận diện lỗi credential riêng với authorization denial. Nếu provider đã tạo một phần resource trước khi token hết hạn, không dùng “permission denied” để kết luận chưa có thay đổi. Cần query actual state bằng observe identity phù hợp, ghi checkpoint và recovery plan.

## 20. Quyền khẩn cấp và break-glass không được biến executor thành admin vĩnh viễn

Trong sự cố mất IdP hoặc nền tảng provisioning bị kẹt, operator có thể cần khôi phục bằng quyền đặc biệt. Cơ chế này nên **tách khỏi quyền thông thường của developer**.

### Một emergency operation có kiểm soát

~~~yaml
apiVersion: platform.example.org/v1
kind: EmergencyOperation
metadata:
  operationId: emergency-op-19
spec:
  incidentRef: incident://platform/INC-019
  requestedBy: user://org/oncall-12
  authorizedBy: user://org/incident-manager-3
  targetRef: state://billing/invoice-api/production
  allowedActions:
    - state.inspect
    - operation.recover
  validUntil: "2026-12-01T11:00:00Z"
  reason: Restore provisioning after verified runner crash
status:
  phase: Approved
  executionIdentityRef: worker://platform/recovery-runner
~~~

Đây là ví dụ minh họa. Field `authorizedBy` phải đến từ approval workflow đáng tin cậy, không từ user request tự khai. Một emergency grant nên có:

- Owner và incident ID, lý do kinh doanh/kỹ thuật.
- Principal/operator được xác minh, step-up khi policy yêu cầu.
- Quyền hẹp, scope cụ thể và thời hạn.
- Independent approval hoặc dual control nếu mức rủi ro cần.
- Audit, alert và post-incident review.
- Thu hồi credential/grant sau incident và đối soát side effects.

Một thao tác `force-unlock` IaC phải chứng minh writer cũ không còn chạy. Một quyền emergency không được âm thầm cho phép `destroy` database chứa dữ liệu chỉ để dọn state.

### IdP outage và automation

Nếu IdP nhân viên lỗi, workload runtime đã chạy không nên tự động mất quyền truy cập DB nếu nó dùng identity runtime độc lập đúng thiết kế. Platform operations cần phương án khôi phục theo chính sách tổ chức, không tắt xác thực service-to-service hay hard guardrails cho cả hệ thống.

## 21. Audit đầy đủ: requester khác executor nhưng cùng một chuỗi trách nhiệm

Một sự kiện provider ghi “cloud role platform-provisioner tạo bucket X” là **bằng chứng ai gọi cloud API**, nhưng chưa trả lời ai đã yêu cầu, ai duyệt và vì sao.

### Chuỗi audit chuẩn

~~~text
authenticatedPrincipalRef + authnEventRef
  -> requestId + requestedAction + serviceRef + environmentRef
  -> requesterAuthorizationDecisionRef + policyVersion
  -> planRef + planDigest + risk/impact summary
  -> reviewerRef + approvalRef + approval policy/version
  -> operationId + queueEventId + workerClaimVersion
  -> executorServiceRef + providerRoleSessionRef
  -> providerOperationRef + actual resource IDs
  -> observedConditions + final catalog inventory
~~~

### Những trường cần tách

| Trường | Trả lời câu hỏi |
|---|---|
| `requestedBy` | Ai khởi xướng workflow? |
| `requestSource` | Portal/CLI/CI/GitOps nào gửi yêu cầu? |
| `approvedBy` | Ai và quyền nào đã phê duyệt? |
| `authorizedForExecutionBy` | Quyết định/engine nào xác nhận operation eligible? |
| `executedBy` | Worker/service principal nào chạy? |
| `assumedRole/credentialRef` | Provider identity nào được dùng? |
| `targetRef` | Resource logic nào được tác động? |
| `planDigest` | Diff nào đã được chấp thuận? |
| `observedOutcome` | Backend đã tạo/sửa/xóa gì, điều kiện nào đạt? |
| `recoveryOwner` | Nếu thất bại, đội nào chịu trách nhiệm tiếp tục? |

Không dùng mỗi field `actor=user-73` cho toàn bộ chuỗi vì sẽ che đi worker/broker có quyền thật. Ngược lại, chỉ ghi `actor=terraform-runner` khiến không truy được lý do nghiệp vụ.

### Bảo vệ audit và dữ liệu cá nhân

Audit không nên chứa raw access tokens, refresh tokens, session cookies, passwords, Terraform state, secrets hoặc thông tin nhạy cảm ngoài nhu cầu điều tra. Sử dụng opaque references, correlation IDs và quyền xem audit theo nhiệm vụ. Thời hạn lưu, bảo vệ và xóa dữ liệu cá nhân theo chính sách và luật áp dụng.

**Audit không phải bằng chứng “không thể chối bỏ” tuyệt đối** nếu nguồn sự kiện hoặc storage có thể bị người có quyền sửa. Cần access controls, append/tamper-evident mechanisms và đối soát với provider logs ở mức rủi ro phù hợp.

## 22. Partial failure, retry và compensation vẫn phải được ủy quyền

Một operation có thể thất bại sau khi đã gây side effects. Ví dụ worker tạo database, mở private endpoint nhưng crash trước khi cập nhật inventory. Queue giao lại job; nếu worker đơn giản chạy lại toàn bộ, nó có thể tạo hai database hoặc mở sai network.

### Quy tắc retry an toàn

1. Job/operation ID ổn định và idempotency key do control plane phát.
2. Worker claim một operation version hợp lệ, tránh hai worker apply cùng lúc.
3. Query provider để phân biệt chưa tạo, đã tạo một phần và đã hoàn tất.
4. Revalidate quyền/policy/plan/lease cho bước còn lại.
5. Không tự sửa target/plan chỉ để retry thành công.
6. Ghi checkpoints và actual physical resource IDs.
7. Nếu kết quả còn Unknown, chuyển `RecoveryRequired` và đưa runbook/owner rõ.
8. Hạn chế retry count, có DLQ/quarantine với ACL và payload tối thiểu.

~~~mermaid
flowchart TD
    E["Worker receives operation"] --> CLAIM{"Atomic claim eligible?"}
    CLAIM -->|No| STOP["Skip / inspect"]
    CLAIM -->|Yes| CHECK["Pre-apply authorization and plan integrity"]
    CHECK -->|Fail| BLOCK["Blocked or replan"]
    CHECK -->|Pass| OBS["Observe provider and checkpoints"]
    OBS --> DONE{"Already applied?"}
    DONE -->|Yes| VERIFY["Verify and record outcome"]
    DONE -->|No| APPLY["Apply remaining approved actions"]
    APPLY --> VERIFY
    APPLY -->|Unknown/partial| RECOVERY["RecoveryRequired + owner runbook"]
    VERIFY -->|Conditions met| READY["Ready"]
    VERIFY -->|Unmet| RECOVERY
~~~

Một operation nhiều provider không phải giao dịch ACID; compensation có thể có destructive side effect. **Quyền bù/rollback phải được đánh giá theo tài nguyên và dữ liệu hiện tại**, không mặc định worker được xóa bất cứ thứ gì mới tạo trong workflow để “khôi phục sạch”.

### Phân biệt các lỗi

| Lỗi | Nguyên nhân thực | Không nên xử lý bằng |
|---|---|---|
| `REQUESTER_NOT_AUTHORIZED` | Human/CI thiếu entitlement trên target | Cấp runner admin |
| `WORKER_NOT_AUTHORIZED` | Worker sai tenant/capability/operation | Bỏ check broker |
| `PLAN_STALE` | State/desired revision đổi | Dùng approval cũ cho plan mới |
| `CREDENTIAL_EXPIRED` | Provider session quá hạn | Dùng key dài hạn không giới hạn |
| `PROVIDER_QUOTA` | Backend hết quota | Đổi region trái residency |
| `EXECUTION_UNKNOWN` | Timeout sau side effect | Retry create không đối soát |
| `VERIFICATION_FAILED` | Resource chưa đáp ứng conditions | Báo Ready vì API trả 200/202 |
| `POLICY_RETENTION_DENY` | Data chưa đủ điều kiện delete | Force destroy bằng emergency role |

Việc phân loại đúng giúp API/CLI hiển thị đường khắc phục phù hợp và giúp platform team đo trải nghiệm thật, thay vì coi mọi vấn đề là login hoặc IAM bug.

## 23. Threat model: điều gì xảy ra nếu quyền requester và executor bị trộn?

Khi đánh giá kiến trúc IDP, câu hỏi không chỉ là “người dùng có được đăng nhập không?”, mà là “kẻ tấn công có thể khiến một hệ thống có đặc quyền **thi hành một việc mà người đó không được phép yêu cầu** hay không?”

| Rủi ro | Kịch bản | Kiểm soát |
|---|---|---|
| **Confused deputy** | API cho phép requester chọn raw cloud resource ID; worker admin làm theo | Per-resource AuthZ, trusted operation, scoped role |
| **Principal spoofing** | Client gửi `requestedBy=platform-admin` | Derive principal từ token/session đã xác minh |
| **Owner spoofing** | Template sửa `ownerTeam=security` để lấy quyền | Verified ownership relation/transfer |
| **Provider role injection** | Request chứa `cloudRole=organization-admin` | Broker cho phép role theo capability/operation, không theo client |
| **Token substitution** | Human ID token được gửi tới cloud API | Validate token audience/type, service identity exchange đúng |
| **Replay/cancel bypass** | Queue gửi lại job bị Cancelled | State machine, operation generation và atomic claim |
| **Approval forgery** | User tự điền `approvedBy` | Approval service có AuthN, AuthZ, SoD |
| **Plan substitution** | Duyệt DB staging nhưng chạy DB prod | Digest + exact target + state revision + recheck |
| **Stale privilege** | User chuyển team khi job đang chờ | Pre-apply reauthorization/delegation policy |
| **Credential theft** | Long-lived admin key ở worker image/logs | Workload federation, short TTL, secret isolation |
| **Cross-tenant execution** | Worker A nhận job tenant B | Tenant-scoped claim, provider account partition |
| **Service account overreach** | Worker provisioner đọc dữ liệu production | Separate executor versus runtime/data roles |
| **CI trust confusion** | PR từ fork tự giả branch main | Verify CI issuer, subject, repo/ref/environment |
| **On-behalf-of misuse** | Access token của API A forwarded tới API B | Audience-specific exchange/delegation |
| **IaC state privilege escalation** | Client chọn path state của team khác | State ownership, backend RBAC, fixed mapping |
| **Hard guardrail bypass** | Reviewer click Approve dù legal hold chưa hết | Policy deny độc lập với approval |
| **Partial failure cleanup** | Worker rollback bằng cách xóa data đã có ghi mới | Compensation policy và recovery review |
| **Log-based leakage** | Queue lưu refresh token hoặc cloud key | Redaction, log ACL và data minimization |
| **Insufficient provenance** | Cloud audit chỉ thấy shared role, không có operation ID | Correlated requester/approver/executor/provider evidence |

### Ba phép thử kiến trúc quan trọng

**Thử 1:** Một người chỉ có quyền staging gửi một request với target production ở path, body hoặc nested field. Cả API và worker phải từ chối trước khi provider có side effect.

**Thử 2:** Attacker có thể publish message vào queue nhưng không có quyền tạo operation hợp lệ. Worker phải từ chối job giả hoặc replay, dù message có `operationId` trông hợp lệ.

**Thử 3:** Worker mất một credential và xin lại. Broker phải kiểm chứng **operation còn được phép** chứ không cấp credential mới chỉ vì worker service account hợp lệ.

Đừng chỉ hỏi “có auth middleware không?”. Hãy kiểm chứng **bảo vệ tất cả đường từ request tới cloud side effects**.

## 24. Lộ trình triển khai identity separation trên một IDP có sẵn

Một nền tảng ban đầu có thể cho portal chạy Terraform trực tiếp bằng một cloud admin key. Việc tách danh tính cần được thực hiện từng bước để tránh làm gián đoạn developer và resource đang chạy.

### Giai đoạn A — Kiểm kê đường thực thi

- Liệt kê portal, CLI, CI/GitOps, webhook, admin tools, manual scripts và internal APIs.
- Xác định từng source principal, target resource scope, cloud roles và secret stores.
- Tìm các trường client-controlled như `role`, `accountId`, `resourceId`, `approvedBy`.
- Kiểm kê IaC state backends, lock/workspaces, module versions và owners.
- Ghi rõ endpoint nào có **side effects**, kể cả create test resource và rollback.
- Tìm những job chạy bằng personal access token hoặc shared admin credential.

**Đầu ra:** Ma trận principal–action–resource–executor và danh sách đường bypass cần chặn.

### Giai đoạn B — Định nghĩa product permissions và operation contract

- Tách quyền `request`, `approve`, `execute`, `runtime access`.
- Chuẩn hóa resourceRefs, service ownership và environment scope.
- Định nghĩa operation ID, immutable intent, plan digest, policy version, approval refs và status.
- Cho queue chỉ mang operation reference, không raw command/secret.
- Bảo vệ operation store fields bằng server-side ownership/authorization.
- Tách quyền xem plan/state/secret khỏi quyền xem catalog.

**Đầu ra:** API contract và state machine có test cho các trường hợp sai role/scope.

### Giai đoạn C — Worker identity và scoped credentials

- Định danh worker bằng workload authentication tin cậy thay vì khóa dùng chung.
- Chia worker pools hoặc role scopes theo risk tier/tenant/capability khi cần.
- Xây credential broker/STS integration hoặc secret issuance có hạn dùng phù hợp.
- Chuyển từ shared long-lived cloud admin key sang roles/capabilities hẹp.
- Bổ sung atomic claim, idempotency, pre-apply revalidation và provider observed verification.
- Chạy shadow/dual validation khi phù hợp, nhưng không dùng shadow result để cho phép side effects chưa được review.

**Đầu ra:** Worker không thể tạo/sửa/xóa ngoài approved operation ngay cả nếu user gửi request trực tiếp.

### Giai đoạn D — Vận hành và thu hồi

- Thiết lập metrics về request authorization, worker claim, credential issuance và denied operations.
- Kết nối audit từ requester tới provider action.
- Diễn tập role revocation, worker credential rotation, IdP outage và partial failure.
- Kiểm tra emergency operation không phá hard guardrails.
- Review IAM effective permissions và privilege creep theo chu kỳ.
- Công bố runbook và hướng xin quyền cho developer.

**Đầu ra:** Năng lực được vận hành như sản phẩm, không chỉ là thay một token.

### Thay đổi cần đặc biệt cẩn thận

Nếu đổi role cloud của worker, một số resource hiện có có thể vẫn cần permission cũ để update/delete hoặc đọc state. Không thu hồi credential một cách mù quáng khiến platform mất khả năng vận hành. Trước cutover, test import/read/plan/modify/delete trong sandbox, bảo đảm break-glass có kiểm soát và đường rollback rõ.

## 25. Ma trận kiểm thử quyền của người yêu cầu tại API

Kiểm thử API phải chứng minh **những gì được và không được tạo thành operation**, không chỉ việc nút có hiển thị trong portal.

| Case | Requester | Action/target | Kết quả kỳ vọng |
|---|---|---|---|
| A01 | Không có token | Create storage staging | Unauthenticated; không enqueue |
| A02 | Token sai issuer/audience | Request production DB | Reject; không tạo operation đặc quyền |
| A03 | User team billing | Create storage billing staging | AllowRequest nếu policy hợp lệ |
| A04 | User team billing | Create resource team analytics | Deny/hide target |
| A05 | Maintainer staging | Delete billing production DB | Deny hoặc chỉ request theo role; không execute |
| A06 | Billing viewer | GET raw Terraform state | Deny sensitive artifact |
| A07 | Caller sửa `ownerTeam` trong body | Claim service owner mới | Không cấp quyền |
| A08 | Caller gửi `approved=true` | Production delete | Không coi là approval |
| A09 | Human access token dành cho ứng dụng khác | Platform API request | Wrong-audience reject |
| A10 | Developer xin resource ngoài quota | Valid request permissions | Policy block hoặc quota workflow |
| A11 | Developer xin bucket public cho financial data | Role requester hợp lệ | Hard guardrail deny |
| A12 | Source service maintainer | Access shared database | Cần policy của target owner |
| A13 | Caller thay nested targetRef | Binding sang resource tenant khác | Deny nested target |
| A14 | Approver không đúng scope | Approve production plan | Approval denied |
| A15 | Requester tự approve | Protected delete của mình | SoD deny khi policy yêu cầu |
| A16 | User deactivated nhưng session còn | Request mới | Rejected theo active status |
| A17 | User có quyền xem plan | GET secret value | Chỉ được khi có entitlement riêng |
| A18 | CI identity sai repo/ref | Deploy production | Deny theo trust và release policy |
| A19 | User đúng role | Cập nhật resource còn legal hold | Guardrail block phù hợp hành động |
| A20 | User retry cùng idempotency key | Create staging | Trả operation hiện có, không tạo trùng |

### Ví dụ test bỏ qua UI

~~~text
test "staging user cannot drive privileged executor into prod":
    principal = validUser(role="staging-maintainer", team="billing")
    token = issueApiTestToken(principal)
    target = inventory.testResource("billing", "production", "orders-db")

    response = http.DELETE("/v1/resources/" + target.id, token)

    assert response.isDeniedOrRequestOnly()
    assert operationStore.noEligibleDeletion(target.ref)
    assert providerSpy.noDeleteCall(target.providerRef)

test "user cannot grant self approval with payload fields":
    response = api.requestProductionDelete(
        validRequester,
        body={resourceRef: target.ref, approved: true,
              approvedBy: "security-admin"}
    )

    assert not operationStore.hasTrustedApprovalFromRequestBody(response)
    assert providerSpy.noDeleteCall(target.providerRef)
~~~

Pseudocode ở đây giả định test harness với providerSpy; không phải code chạy độc lập. **Kiểm tra không có side effect** vì một API có thể trả 403 nhưng đã enqueue trước khi kiểm tra quyền, làm worker chạy phía sau.

## 26. Ma trận kiểm thử danh tính và quyền thực thi của worker

Một API có AuthZ tốt vẫn không an toàn nếu worker có thể bị lừa bằng message giả, claim sai tenant hoặc apply plan khác.

| Case | Worker/operation condition | Hành vi đúng |
|---|---|---|
| W01 | Worker không có service identity hợp lệ | Reject claim và broker request |
| W02 | Worker của capability storage cố chạy DB operation | Reject capability mismatch |
| W03 | Worker tenant A đọc operation tenant B | Reject cross-tenant |
| W04 | Operation ID không tồn tại | Không gọi provider; quarantine theo policy |
| W05 | Operation AwaitingApproval | Không apply |
| W06 | Operation Cancelled | Không replay dù queue gửi Ready event cũ |
| W07 | Operation Succeeded | Duplicate message không apply lần nữa |
| W08 | Message generation cũ | Detect stale/version mismatch |
| W09 | Approval plan P1 nhưng op có P2 | Reject plan substitution |
| W10 | Desired revision thay đổi sau approval | Replan/reapprove theo policy |
| W11 | Requester chuyển team trước apply | Reauthorize hoặc xác minh approved delegation |
| W12 | Resource đổi owner/data class | Re-evaluate policy/preconditions |
| W13 | Worker xin admin role ngoài operation scope | Credential broker deny |
| W14 | Credential hết hạn giữa apply | Reconcile state, refresh nếu hợp lệ |
| W15 | Cloud API timeout sau create | Detect existing resource, idempotent recovery |
| W16 | Two workers claim cùng operation | Một atomic claim hợp lệ, không double apply |
| W17 | Hard guardrail mới được ban hành | Không apply trái policy hiện hành |
| W18 | Worker đổi target physical resource | Broker/provider guardrails chặn |
| W19 | Rollback muốn xóa data có ghi mới | Compensation policy block/review |
| W20 | Provider trả HTTP 202 | Chưa Ready trước observed verification |
| W21 | DLQ chứa message độc hại | Không phát tán secrets; bounded retry/alert |
| W22 | Worker bị compromise/khóa cũ lộ | Rotate/revoke, hạn blast radius, audit đầy đủ |

### Test concurrency và provider-side effect

~~~text
parallel(
    workerA.consume({operationId: "op-271", generation: 3}),
    workerB.consume({operationId: "op-271", generation: 3})
)

assert operationStore.claimCount("op-271") == 1
assert providerSpy.noUnauthorizedResourceChanges()
assert operationStore.hasRecoveryOrTerminalStatus()
~~~

Không nên hứa exactly-once chỉ vì queue có atomic claim. Distributed systems có timeout/crash sau side effect; **idempotency và reconciliation** phải bao gồm backend state.

### Thử nghiệm an toàn

Dùng sandbox resources, identity fixtures và fake provider cho negative tests; không tạo dữ liệu sản xuất hay thực hiện destroy production để thử quyền. Đối với quyền provider trong sandbox, kiểm tra thông số hành động/account/resource mà credential thật cho phép, không chỉ tên role trong code.

## 27. Tình huống xuyên suốt: một yêu cầu cấp database production

Giả sử tổ chức có:

- Team billing sở hữu `service://billing/invoice-api`.
- Developer An có quyền `resource.provision.request` trên service, kể cả gửi yêu cầu production nhưng không được tự execute.
- Data owner Bình có quyền approve production database plan theo policy.
- Worker `db-provisioner` được phép xử lý operations cho capability relational database trên một số tenant.
- Runtime workload `invoice-api/prod` cần read/write vào database sau khi cấp phát.
- Provider hỗ trợ một managed database service với backup/identity integration phù hợp profile đã kiểm chứng.

### Bước 1 — Human request

An đăng nhập SSO và yêu cầu database:

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceRequest
metadata:
  name: invoice-ledger
spec:
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/production
  capabilityRef: relational-database/production-standard@v1
  requirements:
    privateConnectivity: true
    backupProfile: production
    dataClass: financial
~~~

API xác thực An rồi kiểm tra role trên đúng service. Sau đó plan và action policy xác định thay đổi cần approval; operation ở trạng thái AwaitingApproval. **Chưa có cloud DB nào được tạo chỉ vì An có session.**

### Bước 2 — Independent approval

Bình đăng nhập bằng danh tính riêng, được xác minh role data approver, đọc plan/diff, backup, network, cost và risk; approval gắn digest/target. An không được gửi `approvedBy: Binh` qua API để thay event thật.

### Bước 3 — Worker nhận việc

Queue gửi `operationId`. Worker dùng **service identity của chính nó** để claim operation và kiểm tra: role/capability/tenant, approval, policy, plan và state revision. Nó không có user SSO token của An, cũng không cần mượn session của Bình.

### Bước 4 — Credential và apply

Broker cấp scoped provider identity cho worker, trong account/region phù hợp, TTL hữu hạn. Worker áp plan đã duyệt, theo dõi provider operation và lưu kết quả. Cloud audit có thể ghi provider role session; platform audit nối nó với operation và hai human principals.

### Bước 5 — Runtime binding và readiness

Identity controller gắn workload `invoice-api/prod` với DB access profile. Application principal chỉ được kết nối/read/write phần cần thiết; không có quyền create/delete database. IDP đánh dấu Ready khi database, network, backup và access binding đã được quan sát đạt điều kiện.

### Bước 6 — An chuyển team trước khi apply

Nếu An chuyển từ billing sang analytics sau khi Bình duyệt nhưng trước khi worker claim, control plane phải xác định theo policy:

- Cancel/reapprove do requester mất entitlement?
- Hay operation được đội billing tiếp nhận bởi service owner có thẩm quyền, còn approval vẫn hợp lệ?
- Plan có thay đổi vì owner/identity/new policy không?

Không được bỏ bước này và dùng authz decision cũ như giấy phép vĩnh viễn.

### Bảng kết quả

| Principal | Có thể làm | Không tự được làm |
|---|---|---|
| An | Đề nghị DB trên service theo scope lúc request | Tự cloud apply hoặc tự approve |
| Bình | Duyệt exact DB plan với entitlement hợp lệ | Dùng quyền duyệt để đọc mọi DB data |
| Worker | Claim/apply một operation đã được ủy quyền | Tự thay DB target hoặc bypass approval |
| Cloud scoped role | Thực hiện backend API cần thiết trong scope | Hành động tùy ý ngoài grant |
| Invoice-api workload | Kết nối và thao tác dữ liệu theo profile | Quản trị DB instance hoặc network |
| Catalog/observer | Phản ánh verified status | Tự tạo quyền dựa trên nhãn owner chưa xác minh |

**Điểm mấu chốt:** Có thể truy vết một resource từ *lý do nghiệp vụ* tới *identity đã thực thi*, nhưng quyền ở mỗi tầng vẫn bị giới hạn và kiểm soát độc lập.

## 28. Bài tập thiết kế: sửa pipeline dùng chung cloud admin token

Một IDP cũ có cách triển khai:

~~~text
POST /platform/create-resource
    user = decodeJwt(request.header.Authorization).email
    if user.endsWith("@company.example"):
        queue.send(request.body)

worker:
    job = queue.receive()
    cloudAdminKey = readGlobalSecret("prod-cloud-admin")
    cloud.createResource(job.accountId, job.resourceType, job.parameters)
~~~

### Nhiệm vụ

1. Chỉ ra ít nhất sáu lỗ hổng/trust boundary thiếu: token validation, resource ownership, tenant/account selection, queue trust, admin credentials, policy, audit, plan.
2. Định nghĩa permission `resource.provision.request` theo service/environment, tách khỏi execute permission.
3. Thiết kế operation schema với immutable intent, plan digest, generation, approval refs và observed state.
4. Chuyển queue message thành operation reference; ngăn user publish job giả.
5. Thiết kế worker authentication và atomic claim theo tenant/capability.
6. Đề xuất cách cấp short-lived provider identity theo target/backend.
7. Nếu provider không hỗ trợ resource-level role, cần tách account/project hoặc phạm vi nào?
8. Thiết kế check ngay trước apply khi requester đã bị rút role.
9. Chỉ ra cách CI requester khác human requester.
10. Thiết kế audit fields lưu requester/approver/worker/cloud session mà không lưu token.
11. Xử lý worker crash sau create và duplicate queue message mà không tạo resource thứ hai.
12. Viết negative tests chứng minh đổi accountId/target hoặc `approved=true` không tạo side effect.

### Hướng lời giải

**API:** dùng thư viện xác minh JWT/access token đúng issuer, audience, signature và expiry; map stable principal; resolve service/environment/account từ inventory có provenance; kiểm tra role và action policy; lập plan; ghi operation đáng tin.

**Operation:** chứa targetRef và implementation do platform chọn, không dùng raw cloud account do client tùy ý truyền. Approval là event độc lập gắn digest/target/expiry, không phải boolean client.

**Queue/worker:** chỉ truyền operation ID/generation; worker nhận service identity, load operation, atomic claim, pre-apply revalidation và lấy scoped credential từ broker. Các quyền cloud không được phát trực tiếp cho requester.

**Sau apply:** observe provider, cập nhật inventory/catalog và audit. Nếu outcome không rõ, đánh dấu RecoveryRequired và reconcile trước khi retry.

**Kiểm thử:** dùng fake provider hoặc sandbox, assert caller không hợp lệ không tạo eligible operation và provider không nhận lệnh. Đặc biệt kiểm thử user team A cố chọn account/target team B, replay event bị hủy và worker dùng expired/wrong-tenant identity.

## 29. Đo hiệu quả tách quyền và trải nghiệm developer

Tách principal/credential tốt có thể giảm rủi ro nhưng nếu workflow phức tạp không giải thích được thì developer sẽ tìm đường bypass qua cloud console. Cần đo cả bảo mật lẫn tốc độ tự phục vụ.

| Chỉ số | Diễn giải | Tín hiệu cần điều tra |
|---|---|---|
| **Authorized request completion** | Tỷ lệ yêu cầu hợp lệ được phục vụ qua golden path | Người dùng bị buộc xin cloud admin ngoài luồng |
| **Time to authorized execution** | Từ request hợp lệ đến operation Eligible | Role/approval bottleneck |
| **Worker claim latency p95** | Thời gian từ Eligible tới worker claim | Queue/pool congestion |
| **Pre-apply reauthorization failures** | Operation bị chặn do role/owner/policy đổi | Quyền stale hoặc plan chờ quá lâu |
| **Credential issuance success/latency** | Broker/STS phát grant đúng lúc | Identity federation outage |
| **Overprivileged executor findings** | Provider role có quyền rộng hơn operation cần | Giảm blast radius |
| **Cross-tenant attempts blocked** | Claim/request/grant bị từ chối sai tenant | Mapping hoặc misuse |
| **Job replay/duplicate rate** | Message lặp, stale generation | Idempotency/reliability |
| **Unattributed cloud actions** | Provider activity không nối được operation | Audit gap, out-of-band changes |
| **Credential age/rotation coverage** | Phần credential dài hạn được loại bỏ/rotate | Debt về long-lived secrets |
| **Revocation propagation** | Từ mất quyền đến PEP/broker từ chối grant mới | Quá trễ gây stale privilege |
| **RecoveryRequired rate/time** | Tỷ lệ partial operations và thời gian reconcile | Backend failure handling |
| **Verified readiness latency** | Từ apply tới observed conditions Ready | Chất lượng adapter/policy |
| **Developer access support tickets** | Ticket vì role, approval, credential lỗi | UX và contract chưa rõ |

Mục tiêu cụ thể phải dựa trên dữ liệu tổ chức. Một tỷ lệ `credential issuance denied` tăng có thể là tin tốt nếu broker chặn lệnh ngoài scope; cần phân tích theo reason code, không mặc định tối ưu bằng cách giảm kiểm tra.

### Phân đoạn để không che giấu lỗi

Phân tích metrics theo capability, provider/backend, environment, tenant, identity type (human/CI/worker), risk tier và team owner khi được phép. Một tỷ lệ request success tổng thể cao có thể che việc mọi job production phải dùng admin credential vì thiếu broker role phù hợp.

**Không dùng số lần người dùng đăng nhập thành công làm KPI duy nhất cho identity design**. Điều cần chứng minh là **quyền yêu cầu đúng, quyền thực thi tối thiểu, resource an toàn và trải nghiệm tự phục vụ đủ tốt**.

## 30. Checklist nghiệm thu: requester và executor có quyền khác nhau

- [ ] Định nghĩa tường minh request, approve, execute và runtime access như các permissions riêng.
- [ ] API lấy requester từ AuthN đã kiểm chứng, không tin `requestedBy` do client tự điền.
- [ ] Human/CI token được xác minh đúng issuer, audience, signature, type và lifetime.
- [ ] Internal principal ID ổn định; email không phải khóa quyền/audit duy nhất.
- [ ] Service catalog ownership và team membership được resolve từ nguồn có thẩm quyền.
- [ ] Requester được phân quyền trên đúng action, resourceRef, tenant, service và environment.
- [ ] Nested/source/target refs đều được kiểm tra nếu thao tác tác động nhiều resource.
- [ ] Action policy xét quota, data class, region, network, backup, retention và destructive risk.
- [ ] Không cho client tự gán accountId, providerRole, approvedBy hoặc execution phase để nâng quyền.
- [ ] Approval event có reviewer AuthN/AuthZ, plan digest, scope, TTL và SoD khi policy yêu cầu.
- [ ] Operation store chứa immutable intent và state machine được bảo vệ bởi server-side authorization.
- [ ] Queue chỉ truyền operation reference/generation tối thiểu, không raw token, secret, plan hoặc command.
- [ ] Worker có service identity và quyền claim theo tenant/capability/operation.
- [ ] Atomic claim, lease, version và idempotency chống duplicate/replay/out-of-order.
- [ ] Worker không lấy quyền thực thi từ chính queue payload không đáng tin.
- [ ] Revalidation trước apply xử lý requester deactivation, owner transfer, policy/plan/state changes.
- [ ] Policy xác định khi nào workflow được chuyển trách nhiệm độc lập khỏi requester ban đầu.
- [ ] Credential broker cấp grant dựa trên trusted operation và entitlement hiện hành.
- [ ] Provider credentials được giới hạn theo role/account/project/resource/TTL khi backend hỗ trợ.
- [ ] Các giới hạn IAM backend được công bố và giảm rủi ro bằng isolation/guardrails bổ sung.
- [ ] Không dùng human SSO access token như cloud admin credential của worker.
- [ ] Automation CI/GitOps có workload principal riêng, trust issuer/repo/ref/environment.
- [ ] Không dùng PAT của nhân viên làm credential nền tảng mặc định cho production pipelines.
- [ ] Runtime workload principal được cấp access binding riêng và không có provisioning admin quyền.
- [ ] Shared resource consumer không tự trở thành owner/administrator của target.
- [ ] Remote IaC state, plan, secrets, queue, logs và audit có ACL/retention/secret handling riêng.
- [ ] Backend 202 hoặc Terraform apply success không được coi là resource Ready trước verification.
- [ ] Partial failures có reconciliation, safe retry và compensation được authorize khi destructive.
- [ ] Emergency operations có incident, independent authority, scope, TTL, alert và audit.
- [ ] Logs nối requestedBy, approvedBy, executedBy, provider role và actual observed outcome.
- [ ] API tests xác nhận không có side effects khi requester không đủ quyền.
- [ ] Worker tests bao gồm wrong tenant, forged job, replay, stale plan, role revoke và credential overreach.
- [ ] Có metrics về overprivileged roles, credential lifecycle, authorization, recovery và DX.
- [ ] Developer được thông báo lý do thiếu quyền và đường xin access, không buộc bypass qua cloud console.

### Kết luận

**Phân biệt quyền của người yêu cầu với danh tính hệ thống thực thi** là một nguyên tắc kiến trúc của Internal Developer Platform, không chỉ là cách đặt tên role. Người dùng có quyền yêu cầu một thay đổi **không nhất thiết có quyền cloud để thực hiện**; worker có quyền cloud **không vì thế được tự ý chấp thuận yêu cầu**; workload sau khi cấp phát **không được kế thừa quyền provisioning**.

Một IDP an toàn cần **xác thực requester đúng ngữ cảnh, kiểm tra quyền theo service/resource, duy trì operation intent được bảo vệ, gắn approval với exact plan, xác thực worker riêng, cấp credential backend ngắn hạn và giới hạn, kiểm tra lại trước apply, quan sát kết quả và audit đầy đủ các actor**. Khi đó, developer vẫn có trải nghiệm self-service qua catalog, template và golden path, trong khi quyền lực kỹ thuật của hệ thống được giới hạn vào những thao tác thực sự được ủy quyền.



