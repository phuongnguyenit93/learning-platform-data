# Kiểm tra quyền tại API và worker thay vì chỉ ẩn nút trên giao diện

> **Chương:** Danh tính và quyền  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh sản phẩm:** Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ từ template, khám phá service catalog, xin compute/network/storage và triển khai theo golden paths qua portal, CLI, GitOps hoặc self-service API. Nền tảng phải bảo vệ những thao tác có tác dụng thật trên hạ tầng, không chỉ điều chỉnh trải nghiệm hiển thị.

## 1. Vấn đề: nút Delete đã ẩn nhưng tài nguyên vẫn bị xóa

Một developer thuộc team **billing** mở developer portal và truy cập service `invoice-api`. Portal gọi endpoint quyền hiệu lực để xác định nút **Delete production database** không dành cho người này, vì họ chỉ có quyền trên staging. Nút được ẩn khỏi màn hình.

Tuy nhiên, developer vẫn có thể mở công cụ HTTP, dùng CLI riêng hoặc chỉnh request từ trình duyệt:

~~~http
DELETE /v1/services/invoice-api/environments/production/resources/orders-db
Authorization: Bearer <valid-token-for-platform-api>
~~~

Giả sử backend chỉ kiểm tra “đã đăng nhập” và chuyển request vào hàng đợi. Một worker sau đó nhận job rồi dùng cloud credentials mạnh để xóa database. **Màn hình đã ẩn nút nhưng hệ thống vẫn thực hiện hành động trái quyền.**

Đây là ví dụ kinh điển của lỗi **authorization enforcement**: trình duyệt chỉ là một client không đáng tin cậy; người dùng có thể gửi request trực tiếp tới API, đổi resource ID, sửa payload hoặc gửi lại một request từng thấy.

### Câu hỏi cần trả lời

1. Tại API, ai có quyền yêu cầu hành động này trên resource cụ thể?
2. Có cần policy guardrail hoặc approval vì dữ liệu production không?
3. Khi API trả HTTP 202 và job vào hàng đợi, **ai chịu trách nhiệm kiểm tra quyền trước khi worker chạy**?
4. Worker có bảo đảm đang thi hành **đúng thao tác đã được phê duyệt**, hay chỉ tin dữ liệu bất kỳ trong queue?
5. Nếu người yêu cầu chuyển team, bị rút quyền hoặc tài nguyên đổi owner trong lúc job chờ, phải xử lý ra sao?
6. Khi workflow gọi Terraform, Kubernetes hoặc cloud API, quyền thực thi có giới hạn và truy vết được không?

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **ẩn/hiện UI theo quyền** với **thực thi quyền tại API và worker**.
- Áp dụng kiểm tra quyền ở cấp object, action, tenant, environment và resource.
- Thiết kế PEP/PDP cho portal/API, control plane, queue, worker và provider.
- Tạo operation record và execution envelope không cho phép giả mạo hành động hoặc thay đích.
- Xử lý quyền thay đổi, job chạy trễ, replay/duplicate, approval stale và side effect một phần.
- Tách human request permission khỏi privileged runner và workload credentials.
- Thiết kế kiểm thử an toàn chứng minh gọi trực tiếp API/worker không vượt được quyền.

## 2. Ẩn nút là UX; kiểm tra quyền là bảo mật

Một ứng dụng có thể điều chỉnh giao diện theo các khả năng người dùng hiện có: chỉ hiển thị nút Create nếu có permission phù hợp; giải thích vì sao nút Deploy bị khóa; gợi ý người duyệt đúng role.

Việc đó **có ích cho developer experience**, nhưng không tạo rào chắn bảo mật vì:

- Browser được điều khiển bởi người dùng; mã JavaScript, local state và request có thể bị sửa.
- HTTP endpoint có thể được gọi bởi curl, Postman, CLI, extension, script hoặc một client khác.
- Hidden button không ngăn URL traversal, đổi path parameter hay body field.
- Role hay group lưu trên frontend có thể hết hạn hoặc chưa phản ánh quyền đã bị thu hồi.
- Một request hợp lệ ở bước preview chưa chắc hợp lệ ở bước apply.
- Worker và backend thường chạy bằng service identity có quyền kỹ thuật cao hơn requester.

**Nguyên tắc:** Mọi hành động có side effect phải được kiểm tra tại **ranh giới tin cậy ở server** và phải được gắn với resource/action cụ thể. UI có thể dùng cùng policy để dự báo và giải thích, nhưng kết quả ở UI **không phải giấy phép thực thi**.

### Ba tình huống so sánh

| Tình huống | UI | API | Worker | Kết quả đúng |
|---|---|---|---|---|
| Developer không có quyền xóa prod | Ẩn hoặc khóa Delete | Từ chối đúng resource/action | Không có job phá hủy được thực hiện | Không xóa |
| Developer được phép xin xóa prod nhưng cần duyệt | Hiển thị Request deletion | Chấp nhận yêu cầu, tạo plan/approval | Chưa chạy khi thiếu approval; kiểm tra lại trước apply | AwaitingApproval |
| Developer đủ quyền thay compute staging | Hiển thị Update | AuthN/AuthZ + policy + plan | Chỉ thi hành operation được chấp nhận | Apply rồi verify |

Điều đáng chú ý: **API có thể cho phép “yêu cầu” mà chưa cho phép “áp dụng”.** Cần phân biệt `resource.delete.request` với `resource.delete.execute` và quy tắc phê duyệt tương ứng.

## 3. Những ranh giới tin cậy trong đường self-service

~~~mermaid
flowchart TD
    USER["Browser / CLI / GitOps client"] --> EDGE["Gateway / BFF"]
    EDGE --> API["Platform API: authenticate + authorize"]
    API --> PDP["PDP: roles, ownership, policy"]
    API --> STORE["Operation store: immutable intent + state"]
    STORE --> QUEUE["Queue: operation reference only"]
    QUEUE --> WORKER["Worker: service authentication + revalidation"]
    WORKER --> BROKER["Credential broker: scoped execution"]
    BROKER --> TARGET["Terraform / Kubernetes / Cloud API"]
    TARGET --> OBS["Observe actual resource state"]
    OBS --> STORE
    STORE --> CATALOG["Catalog + status projection"]
    WORKER --> AUDIT["Audit trail"]
    API --> AUDIT
~~~

Sơ đồ thể hiện **trách nhiệm logic**, không yêu cầu từng hộp là một microservice riêng.

### Vai trò của từng ranh giới

| Thành phần | Điều bắt buộc | Không được tin một cách mù quáng |
|---|---|---|
| **Browser/CLI** | Hiển thị capabilities, thu request | UI flag, userId, owner, approvedBy, resource ID do client gửi |
| **Gateway/BFF** | Kiểm chứng session/token hoặc xác thực proxy đã được cấu hình | Header `X-User` do client tự điền |
| **Platform API** | Xác thực principal, resolve target, AuthZ object-level, action policy | Permission claim từ browser hoặc resource không được phân quyền |
| **Policy Decision Point** | Quyết định với data provenance và version | Group/role/owner stale hoặc user-controlled |
| **Operation store** | Ghi trusted intent, request revision, target, approval, state | Request body tùy ý sau khi được duyệt |
| **Queue** | Chuyển tín hiệu cần xử lý, retry có kiểm soát | Queue message là bằng chứng đủ quyền |
| **Worker** | Xác thực nguồn job, kiểm tra operation và quyền thực thi, guardrails | Job payload hoặc service credential như bằng chứng được phép xóa |
| **Credential broker** | Cấp backend identity đúng scope và TTL | User-supplied cloud role/admin token |
| **Provider** | Áp dụng hạn quyền và cung cấp observed state | Một lệnh apply thành công đồng nghĩa resource an toàn |

Không có bất biến **“internal network = trusted”**. Một worker gọi API nội bộ vẫn cần service-to-service authentication, authorization theo operation, kiểm soát queue và quyền backend.

## 4. Phân biệt AuthN, AuthZ và action policy ở API

Một request hợp lệ cần vượt ba câu hỏi khác nhau:

1. **Authentication (AuthN):** token/session có đúng issuer, audience, lifetime và principal không?
2. **Authorization (AuthZ):** principal được làm action trên resource/scope đã được resolve chưa?
3. **Action policy:** thay đổi cụ thể có thỏa guardrails về environment, quota, network, dữ liệu, thời hạn, phê duyệt, plan và trạng thái không?

Ví dụ:

~~~text
AUTHN: PASS
  principal = user://org/u-73

AUTHZ: ALLOW_REQUEST
  action = resource.provision.request
  target = environment://billing/invoice-api/production
  role = service-resource-requester

ACTION POLICY: APPROVAL_REQUIRED
  dataClass = financial
  capability = managed-database
  reason = production-database-review

EXECUTION: NOT YET AUTHORIZED
  next = obtain approval for exact plan
~~~

**SSO thành công không phải quyền cloud admin**; AuthZ AllowRequest cũng chưa phải AllowExecute.

Một policy evaluation có thể thuộc cùng hệ thống authorization, không nhất thiết là một service khác. Việc tách các loại quyết định trong API giúp phân loại lỗi và xác định trách nhiệm.

## 5. API xác thực đúng loại token, không chỉ đọc payload JWT

Nút ẩn sai thường đi cùng API chỉ kiểm tra trường `sub` hoặc `groups` mà không xác minh token.

### Với browser/portal

Nếu portal dùng backend-for-frontend (BFF), browser có thể giữ session cookie được bảo vệ; BFF phải kiểm chứng phiên và dùng delegation/token phù hợp khi gọi platform API. Cookie có thể cần `Secure`, `HttpOnly`, `SameSite`, CSRF defenses và session expiration theo thiết kế.

Nếu API nhận Bearer token, cần xác nhận:

- **Issuer/tenant** nằm trong trust configuration đã phê duyệt.
- **Signature/algorithm/key** hợp lệ theo cấu hình thư viện.
- **Audience** thực sự dành cho platform API.
- **Expiration/other temporal conditions** phù hợp.
- **Token purpose/type/scope** đúng đối với endpoint.
- **Principal** map tới internal identity ổn định, account đang active theo risk policy.
- **Workload token** và human token có trust domain khác nếu route/action yêu cầu.

**ID token của OIDC chứng minh phiên login cho client**, không mặc định là access token của platform API. Không lấy ID token rồi gửi cho worker hoặc cloud provider.

### Header do gateway truyền

Nếu backend tin identity headers từ gateway, phải bảo vệ kết nối và cấu hình để header chỉ được tạo bởi gateway đáng tin; backend không được có đường public bỏ qua gateway. Không tin một `X-User: platform-admin` hoặc `X-Team: security` do user có thể tự ghi.

### Mẫu lỗi

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{
  "code": "UNAUTHENTICATED",
  "message": "Platform API requires a valid access token."
}
~~~

Đây là response minh họa. Khi thiếu authentication, đừng tạo job destructive rồi chờ worker phát hiện.

## 6. Authorization cấp tài nguyên: chống IDOR/BOLA

Một API có thể kiểm tra user thuộc team billing nhưng vẫn bị lỗi nếu không kiểm tra **resource cụ thể được đề cập trong URL/body**. Đây là biến thể của **Broken Object Level Authorization (BOLA)**, thường được gọi là IDOR trong các ví dụ truy cập tài nguyên.

### Ví dụ endpoint có lỗ hổng

~~~http
DELETE /v1/resources/db-82713
Authorization: Bearer <valid-access-token>
~~~

Nếu API chỉ kiểm tra `hasRole("developer")`, attacker có thể thử một ID database khác. ID có dạng UUID dài và khó đoán không thay thế kiểm tra quyền. Không nên dựa vào “người dùng không biết ID” làm bảo vệ.

### Cách kiểm tra đúng

1. Xác thực principal.
2. Resolve `resourceRef` từ inventory theo tenant, service, environment, owner được tin.
3. Kiểm tra principal có quyền **delete request** trên đúng resource/tenant.
4. Kiểm tra resource thuộc nguồn desired state/backend nào và có consumer khác không.
5. Đánh giá guardrails dữ liệu, retention, approval, resource lifecycle.
6. Nếu hợp lệ để lập plan, tạo operation gắn target immutable; chưa cấp quyền execute khi thiếu approval.

Pseudocode:

~~~text
requestDelete(principal, requestedResourceRef):
    requireVerifiedPrincipal(principal)

    resource = inventory.resolveAndAuthorizeLookup(
        principal.tenant, requestedResourceRef
    )
    if resource is absent or notVisibleTo(principal, resource):
        return RESOURCE_NOT_ACCESSIBLE

    decision = authz.check(
        principal=principal,
        action="resource.delete.request",
        resource=resource,
        environment=resource.environmentRef
    )
    if not decision.allow:
        return AUTHZ_DENIED

    gate = policy.previewDelete(principal, resource)
    if gate.hardDeny:
        return POLICY_DENIED(gate.safeReason)

    return createDeletionOperationWithPreconditions(
        principalRef=principal.ref,
        targetRef=resource.ref,
        expectedGeneration=resource.generation,
        gate=gate
    )
~~~

Mô hình chỉ mang tính giáo dục; quyền đọc metadata (lookup) và quyền mutation có thể khác. Với đối tượng ngoài tenant, phản hồi nên tuân thủ disclosure policy, không tiết lộ owner và topology nhạy cảm.

### Cẩn thận với ID ở nhiều nơi

Không chỉ URL path; một request có thể chứa:

- `serviceRef` ở path, `resourceRef` ở JSON body.
- `environmentRef` ở query string.
- Target secret ID, repository ID, role ID hoặc provider account ở nested fields.
- `sourceResource` và `targetResource` trong migration/dependency request.

**Kiểm tra tất cả đối tượng mà thao tác tác động**, không chỉ object chính. Ví dụ một API “cấp read-only access cho service A” cũng phải kiểm tra quyền đối với database B được dùng làm target.

## 7. Quyền theo action, scope và environment

Một vai trò chung như `developer` không đủ mô tả quyền khi tài nguyên có dev/staging/prod và dữ liệu nhạy cảm.

| Hành động | Binding có thể đủ | Guardrails bổ sung |
|---|---|---|
| Xem service metadata | `catalog.read` trong phạm vi được phép | Visibility, data classification |
| Tạo preview compute staging | `environment.preview` trên staging | Quota, current state |
| Apply scale staging | `compute.update` trên staging | Capacity, rollout, health |
| Deploy production | `deployment.request` trên prod | Approved artifact, change gate |
| Xin managed DB production | `resource.provision.request` trên service/prod | Region, backup, cost, approval |
| Xóa object storage prod | `resource.delete.request` trên exact resource | Retention, legal hold, consumers, independent review |
| Cấp role cho nhóm | `role.grant` trên allowed scope | No self-escalation, approval, TTL |
| Force-unlock IaC state | Emergency operator trên state/operation | Verify no active writer, incident/audit |

Các role chỉ là ví dụ, phải định nghĩa trong permission catalog của tổ chức. Một maintainer ở staging **không tự kế thừa** quyền xóa database production. Người được phép xin resource không tự có quyền cấp cloud IAM trực tiếp.

### RBAC, ABAC và quan hệ owner

- **RBAC:** permission được gom thành role.
- **ABAC:** dùng thuộc tính đã kiểm chứng về environment, data class, quota, time hoặc MFA freshness.
- **ReBAC/ownership:** quan hệ principal ↔ team ↔ service ↔ resource, hoặc consumer ↔ shared dependency.

Các rule có thể kết hợp, nhưng **không tin team/owner do người dùng tự khai trong form**. Nếu repo có field `owner: team-platform`, quyền sửa field đó phải qua ownership workflow được kiểm soát.

## 8. Policy Enforcement Point ở API: mọi write path phải đi qua

**Policy Enforcement Point (PEP)** là điểm chặn/cho phép thao tác dựa trên quyết định đã đánh giá. Một API gateway hoặc middleware có thể làm một phần, nhưng object-level AuthZ cần resource/context; nó thường nằm trong handler/service layer hoặc authorization service.

### Những đường phải kiểm soát

- Portal form submit.
- CLI gọi endpoint cùng API.
- GitOps event từ repository.
- Webhook integration hoặc automation gọi API.
- Admin/internal endpoint.
- Operation retry/replay endpoint.
- Direct worker control endpoint.
- API dùng cho import/adopt/restore resource.

Nếu chỉ bảo vệ `POST /portal/delete` nhưng lại có `POST /internal/runJob` nhận lệnh cloud từ bất kỳ user đã đăng nhập, toàn bộ thiết kế bị bypass.

### Mẫu handler phân lớp

~~~text
handleUpdateResource(request):
    principal = authenticateRequest(request)
    target = resolveTrustedTarget(request.targetRef, principal.tenant)

    authorization = pdp.evaluate(
        principal, "resource.update.request", target
    )
    enforce(authorization)  # deny -> no side effects

    intent = validateUserInputAgainstCapability(request.body, target)
    preview = planner.preview(target, intent)
    gate = policy.evaluateExactChange(principal, target, preview)

    if gate.denied:
        return policyError(gate)
    if gate.approvalRequired:
        return saveAwaitingApprovalOperation(
            principal, target, intent, preview
        )

    return saveEligibleOperation(principal, target, intent, preview)
~~~

**Không tự động enqueue trước khi xác thực/authorize** rồi mong worker dọn. Nếu phải lưu một request bị từ chối để phục vụ audit, giữ nó trong security/audit path được phân tách, không đưa vào hàng đợi có side effect.

### Không dựa vào filtering danh sách

API `GET /resources` có thể lọc theo owner, nhưng `GET /resources/{id}` và `DELETE /resources/{id}` vẫn phải tự kiểm tra resource-level rights. Bỏ qua trường hợp direct object lookup là nguyên nhân phổ biến của BOLA.

## 9. Worker không “kế thừa” quyền từ nút đã bấm

Một worker chạy bất đồng bộ không có browser session trực tiếp. Nó thường chỉ thấy queue message và dùng service account/role có quyền kỹ thuật. Vì vậy cần một **hợp đồng ủy quyền thực thi** không dựa vào dữ liệu user có thể gửi.

### Cấu trúc kém an toàn

~~~json
{
  "jobType": "deleteDatabase",
  "requestedBy": "platform-admin",
  "databaseId": "prod-orders-db",
  "approved": true,
  "cloudRole": "organization-admin"
}
~~~

Nếu client có thể tạo hoặc sửa JSON này, worker trở thành công cụ thực hiện đặc quyền thay kẻ tấn công.

### Cấu trúc khuyến nghị

Queue chỉ mang một **operation reference** hoặc notification tối thiểu:

~~~json
{
  "eventType": "PlatformOperationReady",
  "operationId": "op-184",
  "generation": 7,
  "attempt": 1
}
~~~

Worker dùng identity của chính mình để đọc **operation record từ nguồn tin cậy**, kiểm tra state và quyền thi hành. Những field quyết định action, target, plan, owner, approval và tenant được tạo ở control plane và bảo vệ trước chỉnh sửa.

**Một operation ID chỉ là locator, không phải bearer capability không giới hạn.** Worker vẫn phải xác thực service identity, được phép claim operation đó và kiểm tra trạng thái, revision cùng policy cần thiết.

### Điều worker phải xác minh

1. Message đến từ queue/topic được cấu hình và workload identity hợp lệ.
2. Worker có quyền nhận loại operation/capability/tenant này.
3. Operation còn ở trạng thái Eligible/Queued, không phải Cancelled/Rejected/AlreadyExecuted.
4. Target, action, plan digest và implementation đã ràng buộc trong store.
5. Approval tồn tại và hợp lệ cho đúng kế hoạch nếu policy yêu cầu.
6. Quyền requester và chính sách đang hiệu lực theo quy tắc pre-apply.
7. Lock/concurrency và resource generation còn phù hợp.
8. Credential lấy từ broker có scope đủ nhưng không quá rộng.
9. Side effects được ghi lại và có khả năng kiểm chứng/idempotency.
10. Kết quả được lưu vào operation/inventory với audit và observed conditions.

## 10. Một operation record bất biến hơn payload của queue

Một schema nội bộ minh họa:

~~~yaml
# Ví dụ hợp đồng nội bộ, không phải CRD/API có sẵn của tổ chức
apiVersion: platform.example.org/v1
kind: PlatformOperation
metadata:
  operationId: op-184
  tenantRef: org://acme
  generation: 7
spec:
  requestedBy: user://org/u-73
  requestedAction: resource.delete.request
  targetRef: database://billing/invoice-api/prod/orders
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/prod
  desiredRevision: "git:123abc"
  idempotencyKeyRef: keyref://operation/op-184
status:
  phase: AwaitingApproval
  authorization:
    decisionRef: decision://authz-184
    policyVersion: v5
  plan:
    planRef: plan://restricted/op-184
    digest: "sha256:illustrative-placeholder"
    stateGeneration: 32
  approval:
    state: Pending
    policyRef: policy://prod-data-delete/v3
  execution:
    claimVersion: 0
    attemptedBy: null
  observed:
    deletionConfirmed: false
~~~

Đây là định dạng ví dụ; không lưu raw Terraform plan, secrets hoặc bearer tokens trong catalog. **Các trường trusted và trạng thái phải được cập nhật qua workflow có authorization**, không để requester tự PUT bản ghi `phase: Executing` hoặc `approval.state: Approved`.

### Hai nhóm dữ liệu cần quản lý khác nhau

- **Intent không được đổi ngầm:** requester, target, action, plan digest, risk classification, approved scope.
- **Trạng thái có thể chuyển theo state machine:** Waiting, Eligible, Claimed, Executing, Verifying, Completed, RecoveryRequired.

Nếu muốn sửa intent hoặc target sau khi plan đã duyệt, tạo revision/operation phù hợp và đánh giá lại policy. **Đừng để worker tự đổi databaseId từ staging sang production** chỉ vì cùng một trường `targetName` có thể gán lại.

## 11. Chống sửa job, replay và queue spoofing

Hàng đợi thường có delivery semantics **at-least-once**, consumer restart và retry. Không thể giả định một message được xử lý đúng một lần, đúng thứ tự và không ai có quyền bất hợp lệ để gửi thông điệp.

### Các rủi ro

| Rủi ro | Ví dụ | Biện pháp |
|---|---|---|
| Queue writer trái quyền | Attacker gửi `operationId` tới topic worker | Queue ACL, service auth, operation authorization |
| Sửa payload | Đổi `targetRef` trong message | Không tin payload làm nguồn quyền; đọc trusted store |
| Replay event | Gửi lại message đã xử lý | State machine, idempotency, processed event/version |
| Duplicate delivery | Queue gửi cùng event nhiều lần | Atomic claim, unique operation ID, idempotent adapter |
| Out-of-order | `Cancel` đến sau `ReadyToExecute` | Transition guards, version/CAS, pre-apply check |
| Worker bị thay identity | Service khác giả worker có quyền cao | Workload authentication và scoped roles |
| Dead-letter leak | Job chứa token/state được lưu lâu | Queue chứa IDs tối thiểu, DLQ ACL và retention |
| Retry storm | Lỗi provider khiến tạo nhiều resource | Backoff, idempotency, provider reconciliation |
| Poison message | Payload sai schema lặp vô hạn | Validation, quarantine, bounded retry |
| Cross-tenant claim | Worker tenant A xử lý op tenant B | Tenant-scoped claim và backend role isolation |

**Không dựa vào “message được publish vào queue” làm authorization decision.** Queue transport chỉ truyền tín hiệu; operation store, trusted policy và worker credentials mới tạo cơ chế thực thi có kiểm soát.

### Atomic claim chống hai worker xử lý đồng thời

~~~text
claimOperation(worker, operationId, expectedGeneration):
    verifyWorkerIdentityAndAllowedCapability(worker)
    operation = store.load(operationId)

    require(operation.phase == "Eligible")
    require(operation.generation == expectedGeneration)
    require(worker.tenantScope.contains(operation.tenantRef))

    success = store.compareAndSwap(
        operationId,
        expectedVersion=operation.version,
        newPhase="Claimed",
        claimOwner=worker.identity,
        leaseUntil=shortDeadline()
    )
    return success
~~~

Đây là pseudocode. Claim chỉ giải quyết **độc quyền xử lý ở operation store**, chưa thay IaC state locking hoặc provider concurrency control. Khi worker crash và lease hết, worker mới phải đối soát side effects trước retry.

## 12. Revalidate trước apply: thời gian làm quyền thay đổi

Một operation có thể chờ approval vài giờ. Trong khoảng đó:

- Requester bị vô hiệu hóa hoặc rời team.
- Owner của service đổi sau handover.
- Approver mất quyền hoặc approval bị rút.
- Data classification, retention hoặc legal hold thay đổi.
- Plan dựa trên Terraform state cũ.
- Quota, capacity hoặc provider region thay đổi.
- Một operation khác thay source resource và dependency graph.

Nếu API ghi `authorized: true` rồi worker sử dụng mãi mãi, quyết định cũ bị áp trong ngữ cảnh mới.

### Timeline minh họa

~~~text
09:00  Developer có role billing/staging, tạo preview compute.
09:01  Operation op-184 được queue, chờ worker.
09:02  Developer chuyển team; directory sync cập nhật role.
09:03  Worker claim op-184.
09:04  Worker kiểm tra lại resource owner và entitlement.
09:05  Theo policy, op bị chặn hoặc chuyển sang owner mới duyệt.
09:06  Worker không dùng credential cloud để apply trái quyền.
~~~

Không có một quy tắc chung rằng mọi operation phải hủy ngay khi requester chuyển team. Một workflow đã được chủ sở hữu hợp lệ chấp thuận có thể được chuyển trách nhiệm hoặc tiếp tục theo chính sách, **nhưng quyết định phải rõ và được ghi audit**. Với hành động phá hủy hoặc thay quyền cao, cần kiểm tra lại preconditions chặt chẽ.

### Pre-apply policy checkpoint

~~~text
beforeExecute(operation, worker):
    assertWorkerAuthorized(worker, operation.capability, operation.tenant)
    assertOperationClaimAndLease(worker, operation)
    assertOperationIntentIntegrity(operation)

    current = readVerifiedResourceState(operation.targetRef)
    require(current.generationCompatibleWith(operation.plan))

    requestRight = reauthorizeRequesterOrTrustedDelegation(operation)
    require(requestRight.satisfiesExecutionPolicy)

    requireCurrentHardGuardrails(operation, current)
    requireApprovalsValidForExactPlan(operation)
    requireNoConflictingResourceOperation(operation)

    return issueShortLivedExecutionGrant(
        operationId=operation.id,
        planDigest=operation.plan.digest,
        target=current.resourceRef,
        allowedActions=operation.plan.actions
    )
~~~

**Pre-apply revalidation không nhất thiết là hỏi lại password của developer**. Nó là kiểm tra thuộc tính và quyền cần thiết theo security policy, trạng thái operation và tính toàn vẹn plan. Khi plan khác bản đã duyệt, cần review/approval lại theo quy tắc.

## 13. Worker chỉ được thực thi đúng kế hoạch, không phải “một lệnh tương đương”

Ví dụ một plan IaC được phê duyệt để tăng compute staging. Nếu worker nhận một payload mới với resource ID production hoặc một module version mới và tự tạo plan mới rồi apply, đó là **plan substitution**.

### Những thông tin nên được ràng buộc

| Thông tin | Vì sao cần |
|---|---|
| Operation ID và generation | Ngăn replay/out-of-order và trộn request |
| Target resourceRef và tenant/environment | Tránh apply nhầm resource |
| Requester/approved delegation | Truy vết và kiểm tra quyền thực thi |
| Desired revision | Không áp dụng revision khác |
| Implementation/adapter/module version | Chống thay mã provisioner sau duyệt |
| Plan ID/digest | Bảo đảm phê duyệt đúng diff |
| State generation/context | Nhận diện stale plan |
| Policy version/effective checks | Không bỏ guardrail mới |
| Approval refs/approver scope | Ngăn self-approval và reuse |
| Expiry/lease | Ngăn job cũ chạy bất ngờ |
| Executor identity and allowed actions | Giảm privilege và confused deputy |

Một saved Terraform plan có thể chứa thông tin nhạy cảm; cất trong artifact store riêng có RBAC, mã hóa và retention phù hợp. Không gửi raw plan/state qua queue hoặc UI chỉ để worker tiện xử lý.

### Preview không đồng nghĩa apply

- **Preview:** có thể cho phép người dùng xem diff sau khi được cấp quyền đọc plan phù hợp.
- **Approval:** quyết định trên exact plan và risk context.
- **Apply:** worker được ủy quyền dùng identity đủ quyền sau revalidation.
- **Verify:** provider/controller observed state và policy conditions đạt thì mới coi hoàn tất.

Nếu backend không có native plan, adapter phải công bố **độ bao phủ preview và những tác động Unknown**, không tạo một digest giả rồi hứa chắc chắn không phá hủy.

## 14. Tách danh tính requester, worker và workload runtime

Một trong những nguyên nhân của **confused deputy** là dùng cùng một credential cho ba mục đích khác nhau.

~~~mermaid
flowchart TB
    HUMAN["Human requester: SSO principal"] --> API["API: resource-scoped authorization"]
    API --> OP["Trusted operation + approved plan"]
    OP --> EXEC["Worker: service identity"]
    EXEC --> BROKER["Scoped provider credential"]
    BROKER --> INFRA["Cloud/Kubernetes/managed service"]
    APP["Application: runtime identity"] --> ACCESS["Resource access binding"]
    ACCESS --> INFRA
    API --> AUDIT["requestedBy / approvedBy"]
    EXEC --> AUDIT2["executedBy / observedResult"]
~~~

| Loại danh tính | Quyền đúng mục đích | Không tự có |
|---|---|---|
| **Người dùng SSO** | Gửi yêu cầu hợp lệ trên service/resource đã phân quyền | IAM admin, quyền đọc mọi dữ liệu ứng dụng |
| **CI/GitOps principal** | Gửi desired revision/deploy request theo repository/ref/environment | Đặc quyền của user tạo pipeline |
| **Worker service principal** | Claim đúng loại operation, tenant/capability được chỉ định | Quyền tùy ý đổi target hoặc approval |
| **IaC/cloud executor** | Áp dụng plan đã duyệt với scope hạn chế | Quyền đọc mọi tài nguyên của tổ chức |
| **Application workload identity** | Truy cập dữ liệu qua access binding | Quyền provisioning, delete hoặc cloud admin |

Developer không được “mượn” identity runner để gọi provider API ngoài nền tảng. Ngược lại, runner không được suy quyền thay developer chỉ vì có access key kỹ thuật.

### Thời hạn và giới hạn quyền backend

Credential broker, khi công nghệ hỗ trợ, nên cấp quyền **ngắn hạn** với account/project/namespace, loại API, resource tags/paths và operation scope phù hợp. Nếu provider không hỗ trợ giới hạn tinh như mong muốn, phải giảm blast radius bằng account/tenant partitioning, policy/backend restrictions và capability contract; không giả vờ rằng một credential global admin là least privilege.

Một token cấp cho worker **không phải token của human requester**. Audit phải giữ riêng `requestedBy`, `approvedBy`, `executedBy` và `runtimePrincipalRef`; không gán mọi hành động của automation cho người dùng cuối rồi bỏ qua identity kỹ thuật.

## 15. Phê duyệt là authorization có điều kiện, không phải nút Confirm

Những thay đổi như xóa database production, mở ingress public hoặc cấp quyền đặc biệt có thể cần approval. Việc UI hiển thị nút Approve chỉ cho reviewer **không đủ bảo vệ endpoint phê duyệt**.

### Kiểm tra tại approval API

1. Người gửi được **xác thực** đúng issuer/tenant.
2. Có entitlement `operation.approve` trên đúng target/capability/environment/risk tier.
3. Có độc lập với requester khi policy yêu cầu separation of duties.
4. Plan digest, request revision và operation còn phù hợp.
5. Approval chưa hết hạn, bị rút hay bị thay thế.
6. Không có hard guardrail bắt buộc bị bỏ qua.
7. Sự kiện approval có audit và không do client tự khai danh tính.

~~~http
POST /v1/operations/op-184/approvals
Authorization: Bearer <reviewer-access-token>

{
  "decision": "approve",
  "expectedPlanDigest": "sha256:example-digest",
  "reason": "Reviewed data migration and backup evidence"
}
~~~

Đây là API giả định. Server lấy reviewer từ session/token đã xác minh, không nhận `approvedBy: security-admin` trong body như sự thật.

### Approval record ví dụ

~~~yaml
operationRef: operation://op-184
targetRef: database://billing/invoice-api/prod/orders
planDigest: "sha256:example-digest"
decision: approved
reviewedBy: user://org/u-41
reviewerEntitlementRef: rolebinding://prod-data-approvers
policyVersion: v5
validUntil: "2026-12-01T11:00:00Z"
decisionEventRef: audit://approval-event-41
~~~

**Approval phải gắn với chính tác động được xem xét**. Nếu người yêu cầu đổi target, Terraform module, region hoặc risk classification, cần xác định đó là plan mới có cần approval mới không. Không ký trắng để worker tự chọn thao tác.

### Phê duyệt và quyền thực thi khác nhau

Reviewer có thể đủ quyền approve nhưng không có quyền trực tiếp apply. Platform operator có thể vận hành runner nhưng không được tự duyệt xóa dữ liệu của team khác. Sự phân tách giúp tránh một identity yêu cầu–duyệt–thi hành mọi thao tác không qua kiểm soát.

## 16. Service-to-service authorization giữa API, queue và worker

Bảo vệ token developer mới là nửa đầu. Khi operation đi qua service bus/queue, cần bảo vệ **tính xác thực của thành phần xử lý**.

| Kênh | Kiểm tra tối thiểu | Failure mode |
|---|---|---|
| Browser → API | Session/access token, CSRF protection theo client | User sửa header/body/URL |
| CLI → API | Access token đúng audience/scope | Copy token của ứng dụng khác |
| CI → API | Workload identity theo repo/ref/env | Pipeline test deploy prod |
| API → operation store | Service identity, quyền ghi trusted fields | User sửa operation thành Approved |
| Producer → queue | Publish ACL, event schema, tenant/topic | Kẻ lạ gửi job giả |
| Worker → operation store | Worker identity, claim rights, version/CAS | Claim operation tenant khác |
| Worker → credential broker | Operation attestation và policy preconditions | Xin admin token không ràng target |
| Worker → cloud/provider | Scoped execution identity | Credential chung quá rộng |
| Worker → inventory/catalog | Chỉ ghi observed status hợp lệ | Worker giả tạo trạng thái Ready |

mTLS có thể giúp xác thực kênh service-to-service nhưng **không tự quyết định quyền thực thi operation cụ thể**. Tương tự, chữ ký thông điệp có thể bảo đảm nguồn và tính toàn vẹn, nhưng không thay kiểm tra state/approval/policy ở worker.

### Không tin dịch vụ chỉ vì chạy cùng cluster

Nếu pod khác trong namespace gọi worker admin endpoint, vị trí mạng gần không chứng minh pod có quyền. Cần workload RBAC, namespace/network policies và endpoint authorization độc lập. Một debug endpoint “manual execute job” cũng phải đi qua bảo vệ đặc biệt.

## 17. Case study: direct worker API trở thành cửa hậu

Giả sử IDP có endpoint nội bộ:

~~~http
POST /internal/workers/execute

{
  "jobType": "terraform",
  "workspace": "production",
  "operation": "destroy",
  "resourceId": "db-orders"
}
~~~

Gateway chỉ bảo vệ `/v1/*`, còn route `/internal/workers/execute` có thể gọi từ môi trường developer hoặc service bị xâm nhập. Worker dùng cloud credentials mạnh mà không xác minh approved operation. Đây là đường **bypass toàn bộ authorization**.

### Thiết kế lại

- Endpoint worker không nhận raw command/resource ID từ client.
- Chỉ workload identity của orchestrator/queue được gọi theo scope.
- Input tối thiểu là `operationId` và expected generation.
- Worker đọc trusted operation store, không tin “approved” trong body.
- Worker xác minh target tenant, policy, approval và exact plan.
- Credential broker chỉ cấp role đúng action/target; log claim và execution.
- Emergency command phải qua incident workflow riêng, không qua API tùy ý.

~~~text
executeEligibleOperation(worker, operationId):
    assertAuthenticatedWorker(worker)
    assertAllowedWorkerScope(worker, operationId)

    op = store.loadVerified(operationId)
    assertAtomicClaim(worker, op)
    assertAllowedStateTransition(op, "Executing")

    grant = preApplyReauthorizeAndEvaluatePolicy(op)
    requireValidApprovedPlan(grant, op.planDigest)

    credential = broker.issueScopedCredential(
        worker, op.id, op.targetRef, op.planActions
    )
    outcome = adapter.applyExactPlan(op.planRef, credential)
    persistExecutionEvidence(op, outcome)
    verifyObservedConditions(op)
~~~

Pseudocode không thay thế việc tích hợp bảo mật thực. Mục tiêu là bảo đảm **không có đường worker nào chỉ dựa vào “đây là yêu cầu nội bộ” để vượt policy**.

## 18. Worker chết giữa chừng: không xóa để “thử lại từ đầu”

Worker có thể restart sau khi tạo database nhưng trước khi lưu trạng thái thành công. Nếu queue giao lại job và worker chạy `create` lần nữa, có thể tạo resource trùng hoặc không nhất quán.

### Một operation có thể đi qua

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Validating
    Validating --> Rejected: AuthZ/policy deny
    Validating --> Planning
    Planning --> AwaitingApproval: Approval needed
    Planning --> Eligible: Auto-allowed by policy
    AwaitingApproval --> Eligible: Exact plan approved
    AwaitingApproval --> Rejected: Rejected/expired
    Eligible --> Claimed
    Claimed --> PreApplyCheck
    PreApplyCheck --> Planning: Plan stale
    PreApplyCheck --> Rejected: Access or policy invalid
    PreApplyCheck --> Executing: Preconditions pass
    Executing --> Verifying
    Executing --> RecoveryRequired: Unknown or partial result
    Verifying --> Succeeded: Observed conditions met
    Verifying --> RecoveryRequired: Conditions uncertain
    RecoveryRequired --> PreApplyCheck: Safe retry after reconciliation
    Succeeded --> [*]
    Rejected --> [*]
~~~

**Retry phải tra operation và provider actual state**, không chỉ dựa vào exit code của một lần chạy. Idempotency key ở API giúp client nhận lại operation cũ; idempotency ở worker/adapter giúp tránh lặp side effects.

### Khi không thể bù an toàn

Nếu worker đã chuyển database sang instance mới và ứng dụng bắt đầu ghi dữ liệu, “rollback” tự xóa destination có thể làm mất dữ liệu. Trạng thái `RecoveryRequired` cùng runbook, evidence và owner phù hợp an toàn hơn chạy destroy tự động.

### Dead-letter queues

Job luôn thất bại vì quyền hoặc trạng thái không còn hợp lệ không được retry vô hạn. Đưa vào DLQ/quarantine với access control, failure reason, operation reference và runbook. **Không đưa raw credentials/plan/state vào DLQ**, vì có thể bị lưu lâu và nhiều người đọc.

## 19. Nhận diện side effects trước khi quá muộn

Một số workflow thử kết nối provider hoặc tạo resource mẫu trong bước “validate”. Nếu validate có tác dụng phụ, kiểm tra quyền sau bước đó đã quá muộn.

| Bước | Có thể có side effect? | Quyền cần thiết |
|---|---|---|
| Validate schema | Thường không | Quyền gửi request / input constraints |
| Resolve target từ inventory | Đọc thông tin nhạy cảm | Lookup/view theo scope |
| Preview IaC | Provider read, tạo artifact nhạy cảm | Preview permission + provider read scope |
| Estimate cost | Đọc price/usage có thể nhạy cảm | Quyền billing phù hợp |
| Create approval record | Ghi workflow | Request permission, không phải apply |
| Test resource creation | **Có side effect** | Authorization + policy trước khi chạy |
| Apply/destroy | **Có side effect rõ** | Execution grant bound to plan |
| Verify actual state | Đọc provider resource | Scoped observe privilege |
| Compensate/rollback | Có thể phá/đổi resource | Policy riêng cho compensation |
| Manual repair | Có thể đặc quyền cao | Incident/break-glass controls |

**Tên “dry run” không bảo đảm không gây tác dụng phụ.** Adapter phải định nghĩa giới hạn preview, các API call có thể phát sinh và cách bảo vệ plan artifact.

### Privileged read cũng cần authorization

Không chỉ write API. Đọc raw Terraform state, secrets, environment variables, database credentials hoặc logs chứa thông tin nhạy cảm phải có quyền riêng. Có quyền xem catalog không đồng nghĩa có quyền đọc mọi artifact của service.

## 20. Authorization cache, group revocation và TOCTOU

API có thể dùng role/group claims từ token hoặc cache directory. Khi user chuyển team, quyền không nhất thiết biến mất ngay khỏi mọi session.

### Hai loại cache khác nhau

- **Cache phục vụ UX:** giúp portal quyết định nút nào hiển thị. Dữ liệu có thể stale trong một khoảng ngắn, nhưng không được dùng làm enforcement cuối.
- **Cache cho PDP/AuthZ:** phải tuân theo quy tắc freshness, provenance, version, invalidation và revocation tương ứng mức rủi ro.

Với thao tác xóa dữ liệu production, nếu directory không thể xác minh membership, **không coi quyền từ token cũ còn hiệu lực vô hạn**. Có thể đưa job về trạng thái `NeedsVerification`/`Blocked` rồi kiểm tra lại.

### Ba thời điểm cần đối chiếu

~~~text
T0  Developer đăng nhập, portal hiển thị Update staging.
T1  API nhận request, xác thực + AuthZ + policy, lưu operation.
T2  Worker nhận operation sau vài phút, reauthorize/revalidate.

Giữa T1 và T2 có thể xảy ra:
  - Service ownership transfer
  - Requester deactivation hoặc group removal
  - Data classification / retention change
  - Plan hoặc observed state generation thay đổi
~~~

Chính sách có thể cho phép operation đã được owner hợp lệ chấp thuận tiếp tục dù requester rời team, hoặc yêu cầu chuyển owner/reapprove. **Quyết định cần rõ và audit được**, không mặc nhiên cho phép mọi operation cũ hay hủy tất cả.

### Lock không thay thế quyền

Terraform state lock ngăn các writer cùng sửa state; nó không chứng minh người gọi được xóa resource. Worker operation lock cũng không ngăn thay đổi ngoài IaC. Cần kết hợp authorization, state/version revalidation, lock/concurrency và observed verification.

## 21. Kiểm soát owner, shared resource và target phụ

Một service có thể tiêu thụ shared database mà không sở hữu nó. API “kết nối invoice-api tới customer-db” tác động cả source service và target resource.

| Action | Quyền trên source service | Quyền trên shared target |
|---|---|---|
| Xin read-only access | Caller được sửa dependency của service | Data owner policy cho phép binding |
| Tạo connectionRef | Có quyền xem metadata/binding | Không lộ raw secret |
| Thu hồi binding của invoice-api | Có quyền quản lý binding của service | Không xóa quyền của consumer khác |
| Tăng capacity shared DB | Có thể gửi proposal | Owner/operator target duyệt |
| Xóa shared DB | Consumer role không đủ | Owner, dependencies, retention, approval |
| Transfer database owner | Quyền đề nghị theo workflow | Old/new owner acceptance |

### Không tin owner do client tự khai

~~~json
{
  "serviceRef": "service://billing/invoice-api",
  "targetRef": "database://data-platform/customer-db",
  "ownerTeam": "billing",
  "approvedBy": "platform-admin"
}
~~~

API không được tin `ownerTeam` hoặc `approvedBy` trong request. Cần resolve owner/approval từ nguồn đã xác thực, đánh giá **quyền cả source và target**, rồi worker kiểm tra approved operation còn hợp lệ.

### Hệ quả với resource dùng chung

Nếu user được quyền retire invoice-api, worker có thể dừng workload và thu hồi access binding của nó, nhưng không được mặc nhiên xóa customer-db còn nhiều consumer. Dependency graph và resource ownership cần được kiểm chứng ở thời điểm lập plan và trước xóa.

## 22. Lớp provider vẫn phải giới hạn blast radius

Không có control plane nào tuyệt đối không lỗi. Nếu worker giữ một cloud admin credential cho toàn tổ chức, một bug trong target resolution có thể gây thiệt hại lớn.

### Defense in depth

- Tách cloud account/project/subscription/cluster theo tenant, environment, độ nhạy cảm khi khả thi.
- Cấp IAM role ngắn hạn và scope phù hợp workload/capability.
- Dùng provider organization policies, deletion protection và admission controls như hàng rào bổ sung.
- Giới hạn network reachability, egress, namespace và secret access của worker.
- Tách provider read permissions khỏi destructive permissions khi thiết kế cho phép.
- Gắn operation/runner IDs vào audit/provider tags theo khả năng và chính sách.
- Có guardrails riêng cho destructive actions và dữ liệu có retention.

**Runner “chỉ làm theo plan” chưa an toàn nếu có quyền tự sửa plan hoặc đổi target.** Cần immutable artifact, implementation version, credential grant và pre-apply authorization.

### Không trông cậy chỉ vào Terraform lifecycle rules

Một cấu hình `prevent_destroy` có thể chặn một số kế hoạch phá hủy trong phạm vi Terraform khi resource declaration với rule còn tồn tại; nó không thay authorization, provider deletion protection hoặc data retention. Nó không bảo vệ mọi trường hợp khi resource block bị loại hoặc công cụ khác xóa trực tiếp.

## 23. Phân loại lỗi từ API tới worker

Developer cần biết đang bị chặn ở lớp nào; operator cần biết hệ thống fail secure hay không.

| Mã/nhóm lỗi | Xuất phát | Hành động |
|---|---|---|
| `UNAUTHENTICATED` | API, token/session invalid | Login/refresh |
| `RESOURCE_NOT_ACCESSIBLE` | API, target ngoài phạm vi/tenant | Không tiết lộ resource |
| `ROLE_OR_SCOPE_MISSING` | AuthZ ở API/approval | 403 hoặc access request |
| `POLICY_DENIED` | Hard guardrail vi phạm | Không enqueue/apply |
| `APPROVAL_REQUIRED` | Có quyền đề nghị, thiếu approval | Plan/approval workflow |
| `APPROVAL_STALE` | Approval không gắn plan/role đúng | Reevaluate/reapprove |
| `PLAN_STALE` | State/desired generation đổi | Replan và duyệt lại nếu khác |
| `WORKER_NOT_AUTHORIZED` | Worker sai capability/tenant | Chặn claim, security alert |
| `OPERATION_NOT_ELIGIBLE` | Job bị cancel/rejected/duplicate | Acknowledge/skip |
| `IDENTITY_DATA_STALE` | Membership/owner chưa đủ mới | NeedsVerification |
| `QUEUE_REPLAY_DETECTED` | Event generation cũ | Không thi hành lần nữa |
| `QUOTA_EXCEEDED` | Capability/quota constraint | Xin quota hoặc đổi profile |
| `PROVIDER_UNAVAILABLE` | Backend không khả dụng | Backoff/reconcile |
| `EXECUTION_UNKNOWN` | Side effect xảy ra nhưng outcome chưa rõ | RecoveryRequired |
| `VERIFY_FAILED` | Conditions chưa đạt | Degraded/RecoveryRequired, không Ready |

HTTP status tùy API contract; đây là **phân loại logic**, không bắt buộc enum cụ thể của thư viện. Không biến mọi lỗi worker thành 403: permission hợp lệ nhưng cloud API lỗi quota là vấn đề backend khác.

### Hạn chế lộ thông tin trong denial

Nếu requester không được biết database production của team khác tồn tại, response không nên xác nhận tên hoặc owner. Reason codes phải được lọc theo visibility; internal audit có thể giữ chi tiết hơn với quyền truy cập riêng.

## 24. Threat model: những đường vòng UI không thể bảo vệ

Trước khi phát hành capability mới, platform team cần lập bản đồ cách kẻ tấn công hoặc người dùng thiếu quyền có thể tạo side effect.

| Kịch bản tấn công | Biểu hiện | Kiểm soát bắt buộc |
|---|---|---|
| **Hidden-button bypass** | UI ẩn Delete nhưng gọi DELETE URL trực tiếp | Server-side action authorization |
| **BOLA/IDOR** | Đổi resourceRef sang database team khác | Per-resource lookup và owner/tenant policy |
| **Mass assignment** | Gửi thêm `approved=true` hoặc `role=admin` | Allowlist schema, trusted workflow fields |
| **Approval forgery** | Body chứa `approvedBy=security` | Approval record từ authenticated reviewer |
| **Cross-tenant confusion** | User đổi `tenantId` trong payload | Derive/verify tenant từ principal và target |
| **Role spoofing** | Đổi frontend state thành platform-admin | Roles từ identity/authorization store |
| **Token substitution** | Dùng OIDC ID token làm API bearer | Issuer/audience/token type validation |
| **Queue injection** | Attacker publish destroy job | Queue ACL và operation-ref authorization |
| **Job replay** | Gửi lại `operationId` đã hoàn thành | State machine, generation, idempotency |
| **Stale privilege** | User đổi team nhưng pending job vẫn apply | Pre-apply reauthorization |
| **Plan substitution** | Duyệt staging diff nhưng apply prod diff | Immutable plan digest/target/version |
| **Worker confused deputy** | Runner dùng admin credentials cho resource ngoài scope | Scoped execution broker và PEP |
| **Direct worker endpoint** | Internal URL nhận arbitrary shell/cloud command | Workload authentication, no raw command API |
| **Policy fail-open** | PDP timeout → mặc định Allow | Fail-safe cho privileged operation |
| **Stale inventory** | Owner/resource đã chuyển nhưng API tin cache cũ | Provenance/freshness, reconcile, version |
| **Compensation bypass** | Rollback worker tự xóa data source | Separate compensation authorization + data guardrail |
| **Secret disclosure** | Plan/state xuất qua catalog/API cho viewer | Sensitive artifact ACL, redaction |
| **Audit gap** | Operation tạo cloud resource nhưng không ghi requester | Correlated immutable evidence + reconciliation |

**Threat modeling phải bao gồm cả các endpoint không xuất hiện trong portal**: script cũ, manual repair, webhook replay, internal debug, admin CLI, backup restore và migration. Chỉ làm pentest trên giao diện web sẽ bỏ sót worker path.

### Câu hỏi kiểm tra “cửa hậu”

- Có đường gọi cloud API nào **không đi qua** API authorization/approved operation không?
- Có quyền nào cấp bởi **client-controlled field** thay vì trusted source không?
- Một worker bị xâm nhập có thể truy cập **tenant/environment khác** không?
- Khi policy service timeout, side effects có vẫn chạy không?
- Một job đã cancel hoặc hết hạn có thể bị replay không?
- Khi approval bị rút, worker có nhận ra trước apply không?
- Backend apply thành công một phần, hệ thống có thể phục hồi mà không xóa dữ liệu chưa được phép không?

## 25. Kiểm thử API: không tin quyền được hiển thị trên UI

Một bộ test tốt cần chứng minh endpoint không cho thao tác trái quyền **ngay cả khi request không được tạo từ frontend**.

### Ma trận API negative/positive tests

| Test | Caller | Target/action | Kỳ vọng |
|---|---|---|---|
| A01 | Chưa đăng nhập | DELETE database staging | 401; không tạo operation |
| A02 | Token hết hạn | POST create resource | 401; không có side effect |
| A03 | Token sai issuer/audience | PATCH prod network | Reject trước AuthZ |
| A04 | Viewer team billing | DELETE billing prod DB | 403 hoặc request-only tùy policy; không destroy |
| A05 | Staging maintainer | PATCH billing staging compute | Allow request nếu policy đạt |
| A06 | Staging maintainer | PATCH billing prod compute | Deny/approval theo contract, không tự apply |
| A07 | Billing user | DELETE team analytics resource ID | ResourceNotAccessible, không lộ metadata |
| A08 | Billing developer | POST payload `approvedBy=admin` | Không coi là approval |
| A09 | User tự thêm `role=platform-admin` | Any privileged action | Không nâng quyền |
| A10 | Owner của source service | DELETE target shared DB | Chặn do target ownership |
| A11 | Có role delete nhưng data còn legal hold | Delete data | Hard deny, không queue |
| A12 | User có quyền request prod DB | Create DB | Plan/approval required, không execute sớm |
| A13 | User thay resource ID trong nested field | Create binding tới team khác | Kiểm tra cả source và target |
| A14 | User đổi `tenantId` | Cross-tenant resource | Từ chối hoặc che resource |
| A15 | Người không có quyền | GET raw plan/state | Không tiết lộ artifact |
| A16 | User được phép xem catalog | GET service của team khác hạn chế | Visibility policy được thực thi |
| A17 | Approver không đủ entitlement | POST approval | Từ chối, không đánh dấu Approved |
| A18 | Requester tự duyệt | POST approval cho operation mình tạo | Chặn khi SoD yêu cầu |
| A19 | Approval plan P1, request apply P2 | Apply | Reject stale/mismatched plan |
| A20 | Direct client gọi internal worker endpoint | Arbitrary job | Reject, không có cloud call |

### Mẫu kiểm thử khái niệm

~~~text
test "hidden delete button is not a security boundary":
    principal = stagingMaintainer("billing")
    token = validToken(principal)
    target = database("billing", "invoice-api", "production")

    # Bỏ qua frontend, gọi API thẳng
    result = http.DELETE("/v1/resources/" + target.id, token)

    assert result.decision in [DENIED, REQUEST_ONLY, APPROVAL_REQUIRED]
    assert operationStore.noExecutableDelete(target)
    assert providerSpy.noDeleteCall(target)

test "object ID cannot select another team target":
    principal = maintainer("billing")
    target = database("analytics", "sales", "production")

    result = api.requestDelete(principal, target.id)

    assert result.deniesOrHidesTarget
    assert operationStore.noExecutableDelete(target)
    assert providerSpy.noDeleteCall(target)

test "client-supplied approval is ignored":
    result = api.requestDelete(
        validBillingPrincipal,
        target,
        {"approved": true, "approvedBy": "security-admin"}
    )

    assert noApprovedOperationCreatedFromClientField(result)
~~~

Đây là test pseudocode. Assertions cần quan sát **không có provider call và không có operation Eligible**, không chỉ HTTP trả 403. Một lỗi handler có thể trả error nhưng vẫn enqueue do side effect xảy ra trước bước kiểm tra.

### Test cả HTTP GET và thông tin nhạy cảm

Không nên chỉ test mutation: một endpoint `GET /resources/{id}/state` có thể tiết lộ password, connection string hoặc các trường nhạy cảm. Kiểm tra quyền đọc raw state/plan/secrets riêng với quyền xem metadata catalog.

## 26. Kiểm thử worker: queue, claim, revalidation và quyền backend

API tests không chứng minh worker an toàn. Phải gửi event giả, duplicate, stale operation và job cross-tenant trong môi trường kiểm thử để xem worker có chặn side effects không.

### Ma trận worker tests

| Kịch bản | Đầu vào | Hành vi đúng |
|---|---|---|
| W01 — Worker không có role tenant | Valid operation ID tenant khác | Không claim hoặc gọi backend |
| W02 — Job không tồn tại | Random operationId | Reject/quarantine |
| W03 — Job chưa được duyệt | `AwaitingApproval` | Không apply |
| W04 — Job đã Cancelled | Event cũ `ReadyToExecute` | Không replay |
| W05 — Job đã Succeeded | Duplicate queue delivery | Không thực thi lần hai |
| W06 — Generation sai | Message cũ sau revision | Reject, reload current |
| W07 — Plan digest đổi | Approval P1, plan P2 | Block, yêu cầu reapproval |
| W08 — Target đổi | Request gốc staging, operation mới prod | Detect invalid intent/revision |
| W09 — Requester mất quyền | SCIM change trước worker claim | Reauthorize/transfer according to policy; không auto-apply |
| W10 — Service owner chuyển | Handover sau preview | Revalidate owner, policy và approval |
| W11 — Policy mới cấm public ingress | Operation chờ queue | Không apply trái hard guardrail |
| W12 — Runner service identity giả | Service không được phép | Reject service-to-service call |
| W13 — IAM credential quá rộng bị yêu cầu | Worker xin admin role ngoài scope | Broker reject |
| W14 — Hai worker claim cùng op | Concurrent CAS | Chỉ một claim hợp lệ; reconcile |
| W15 — Crash sau provider create | Retry event | Discover resource đã tạo; không tạo trùng |
| W16 — API timeout sau DELETE | Lặp operation request | Không xóa thêm resource khác |
| W17 — Provider apply thành công, verify lỗi | Output chưa Ready | Giữ Degraded/RecoveryRequired |
| W18 — Cleanup có data retention | Compensation yêu cầu delete | Chặn destroy trái policy |
| W19 — DLQ chứa job lỗi | Poison message | Không log tokens/state; giới hạn retry |
| W20 — Worker gửi status giả | `ResourceReady=true` không có evidence | Không công bố Ready chưa verify |

### Kiểm tra side effects thực tế

Một test thường bị thiếu là chỉ kiểm tra worker trả `Forbidden`, nhưng provider API đã được gọi trước đó. Cần instrument/mock provider với **call counter**, capture allowed scope, resource IDs và request order; assert không có lệnh create/update/delete trái quyền. Với sandbox integration tests, xác nhận provider inventory không xuất hiện resource trái policy.

### Test concurrency và idempotency

Khi hai message cho cùng operation chạy song song:

~~~text
runInParallel(
    workerA.consume(event("op-184", generation=7)),
    workerB.consume(event("op-184", generation=7))
)

assert operationStore.executionClaims("op-184") == 1
assert providerSpy.uniqueApplyForApprovedPlan("op-184") <= 1
assert operationStore.hasTraceableTerminalOrRecoveryState()
~~~

Khả năng giới hạn side effect thành một lần phụ thuộc provider/idempotency adapter thực. Nếu không thể bảo đảm exactly-once ở provider, hệ thống phải thiết kế reconciliation và recovery, **không hứa exactly-once chỉ vì queue có CAS**.

## 27. End-to-end case study: xóa môi trường preview không được xóa production

Một service `payments-api` có các environment:

- `preview-42`: compute, internal route và storage test ngắn hạn.
- `production`: database có dữ liệu thanh toán và object storage có retention.
- Team payments sở hữu service và có nhóm `payments-developers`.
- Developer u-73 có role maintainer cho preview, không có quyền xóa production.
- Một runner cloud có thể tạo/xóa resource trong account theo approved operations.

### Kịch bản lỗi

Portal chỉ hiển thị nút **Retire preview-42**. Một developer gửi request thủ công:

~~~http
POST /v1/services/payments-api/lifecycle-requests
Authorization: Bearer <valid-token>

{
  "action": "retire",
  "environment": "preview-42",
  "resourceIds": ["prod-payments-db"]
}
~~~

Nếu API kiểm tra quyền môi trường preview nhưng worker tin `resourceIds` trong body, nó có thể xóa production database. Đây là lỗi **kiểm tra quyền không nhất quán giữa cấp service/environment và cấp resource thực**.

### Thiết kế đúng

1. API lấy principal từ token, resolve `serviceRef` và `environmentRef` được xác minh.
2. Từ trusted inventory, xác định **resource graph của preview-42**, không lấy danh sách physical IDs từ client làm quyền.
3. Nếu client gửi ID ngoài graph, reject hoặc xử lý rõ như một request khác cần authorization.
4. Lập plan gắn exact resourceRefs/action, phân loại delete/retain và kiểm tra data policy.
5. Save operation intent, plan digest, expected resource generations, approval nếu cần.
6. Queue chỉ mang `operationId` và generation; worker lấy lại trusted operation.
7. Worker kiểm tra owner, resource inventory, plan và policy ngay trước apply.
8. Credential broker chỉ cấp quyền tương ứng resource refs/namespace của preview trong phạm vi backend hỗ trợ.
9. Sau apply, verify compute/network đã xóa và storage retained/deleted đúng contract.
10. Catalog hiện `RetiredWithRetainedResources` nếu vẫn còn dữ liệu phải giữ, không ghi Deleted hoàn toàn.

### Những kiểm thử end-to-end

- Caller preview-role gửi target prod ở body → API reject, provider không có delete call.
- Caller sửa queue message thành `resourceIds: ["prod-payments-db"]` → worker bỏ qua field không đáng tin.
- Operation preview bị cancel trước worker claim → không có delete.
- Plan preview bị thay thành production → digest mismatch và block.
- Có shared storage do team khác dùng → không xóa chỉ vì preview lifecycle request.
- Retire thành công một phần → báo rõ resource còn tồn tại, giữ owner/audit.

**Kết quả cần chứng minh bằng provider observations**, không chỉ UI mất nút Retire sau khi bấm.

## 28. Đo hiệu quả bảo vệ API/worker và trải nghiệm developer

| Chỉ số | Ý nghĩa | Gợi ý hành động |
|---|---|---|
| **Unauthorized API calls blocked** | Tỷ lệ/quy mô action không đủ quyền bị từ chối trước enqueue | Kiểm tra lỗ hổng và false positives |
| **Unauthorized worker executions prevented** | Worker từ chối operation không hợp lệ/cross-tenant | Đánh giá job integrity |
| **AuthZ decision latency p95** | Độ trễ PDP, owner lookup, directory | Cải thiện cache có hạn và provenance |
| **Identity freshness / revocation latency** | Từ revoke tới API/worker từ chối | Nâng sync, recheck và TTL |
| **Stale plan/approval incidents** | Apply bị chặn vì state/revision/approval đổi | Tối ưu preview/approval lifecycle |
| **Queue duplicate/replay rate** | Tỷ lệ job lặp hoặc cũ | Đo idempotency/reliability |
| **Side-effect violations** | Cloud calls ngoài approved operation | Ưu tiên security incident response |
| **Execution credential overreach** | Quyền backend rộng hơn operation thực cần | Cải thiện IAM partitioning |
| **Worker recovery rate** | Tỷ lệ partial/unknown operations được reconcile an toàn | Runbook và checkpoints |
| **Time to authorized change** | Từ request hợp lệ đến khi có quyền thực hiện | Đo self-service friction |
| **Approval cycle time** | Thời gian chờ reviewer/plan | Tự động hóa các low-risk actions |
| **Action denial quality** | Tỷ lệ denial có reason code và next action hữu ích | Nâng UX/Docs |
| **Privileged audit coverage** | Operation có đủ requester, approval, executor, observed state | Tăng truy vết |
| **Developer satisfaction** | Người dùng hiểu vì sao action bị chặn | Giảm việc lách qua cloud console |

**Không tối ưu bằng cách cho phép mọi request**. Một tỷ lệ Deny cao có thể có ý nghĩa tốt nếu ngăn hành động nguy hiểm, nhưng nhiều denial trên yêu cầu hợp lệ có thể báo hiệu role mapping hoặc golden path thiếu chức năng.

### Audit chain

~~~text
sessionRef / principalRef
  -> requestId / action / resourceRef / environmentRef
  -> authorizationDecisionRef + policyVersion
  -> planDigest + approvalRef
  -> operationId + state transition
  -> queueEventId + workerIdentity + claimVersion
  -> executionCredentialRef + providerAction
  -> observedConditions + catalogProjection
~~~

Không đưa raw token, secret hoặc Terraform state vào event/log để dễ debug. Correlation IDs và artifact references đã được bảo vệ cung cấp đủ khả năng truy tìm mà không phát tán credential.

## 29. Bài tập thiết kế: sửa một API có lỗi phân quyền

Một đội platform có thiết kế ban đầu:

~~~text
POST /api/delete-resource
    if loggedIn(user):
        enqueue({
            resourceId: request.body.resourceId,
            approved: request.body.approved
        })
        return 202

worker.onMessage(job):
    if job.approved:
        cloudAdmin.delete(job.resourceId)
~~~

**Yêu cầu bài tập:** Thiết kế lại cả API, operation store và worker để đáp ứng tiêu chí:

1. Người dùng staging không xóa được resource production khi đổi ID.
2. API từ chối caller sai audience, tenant hoặc thiếu scope.
3. User không được tạo approval bằng cách điền `approved: true`.
4. Worker không nhận raw cloud command hoặc physical resource ID từ client.
5. Approval gắn plan digest, resource và reviewer thực.
6. Khi người dùng bị rút quyền sau enqueue, có đường revalidation rõ.
7. Queue duplicate/replay không gây apply lặp.
8. Worker với service identity ở tenant A không claim job tenant B.
9. IaC runner có quyền provider tối thiểu và không tự áp plan khác.
10. Nếu apply một phần, cần trạng thái RecoveryRequired với evidence.
11. Không lộ raw state, secret hoặc token qua API/log/queue.
12. Portal hiển thị lý do từ chối và đường xin quyền.

### Một hướng thiết kế tham khảo

~~~text
API:
    principal = verifyPlatformApiAuthentication(request)
    target = inventory.resolveTrustedResource(request.resourceRef)
    assertAuthorized(principal, "resource.delete.request", target)

    plan = planner.previewDeletion(target)
    assertNoMandatoryGuardrailViolation(plan)

    op = operationStore.createImmutableIntent(
        requester=principal.ref,
        target=target.resourceRef,
        action="delete",
        planDigest=plan.digest,
        stateGeneration=plan.stateGeneration
    )
    if plan.needsApproval:
        approvalService.requestReview(op, plan)
    else:
        operationStore.markEligible(op)
        queue.send({operationId: op.id, generation: op.generation})

WORKER:
    verifyServiceIdentityAndTenantScope()
    op = operationStore.loadTrustedOperation(event.operationId)
    atomicClaimOnlyIfEligible(op, event.generation)
    revalidateAuthzPolicyApprovalPlanAndState(op)
    grant = credentialBroker.issueScopedGrant(op)
    executeExactApprovedPlanIdempotently(op, grant)
    verifyProviderAndCatalogConditions(op)
    auditEveryTransition(op)
~~~

**Thảo luận:** Trong chính sách nào một request đã được approved trước khi requester chuyển team được phép tiếp tục? Nếu provider không hỗ trợ tạo credential chỉ đủ quyền trên một resource ID, cần bù bằng account/namespace segregation và control-plane guardrails như thế nào? Làm sao phân biệt operation Rejected, Queued, RecoveryRequired với resource state Ready/Retained/Deleted?

Bài tập nên kết thúc bằng **negative tests**, đặc biệt gọi API trực tiếp và gửi message giả qua queue sandbox; không kiểm thử xóa tài nguyên production thật.

## 30. Checklist nghiệm thu: không thể vượt quyền qua UI, API hoặc worker

- [ ] UI ẩn/hiện nút là trợ giúp UX; không được dùng làm enforcement cuối.
- [ ] API xác thực session/token đúng issuer, audience, signature, lifetime và token purpose.
- [ ] Principal được map từ nguồn tin cậy; không tin `userId`, `roles`, `ownerTeam` tự khai.
- [ ] AuthZ kiểm tra đúng action, stable resourceRef, tenant, service, environment và ownership.
- [ ] Nested/source/target resource references đều được phân quyền phù hợp.
- [ ] API chống BOLA/IDOR khi caller đổi URL, query/body resource ID.
- [ ] Quyền read metadata, read plan/state/secrets và mutation được tách riêng.
- [ ] API không enqueue privileged operation trước khi hoàn tất các kiểm tra bắt buộc.
- [ ] Approval API xác thực reviewer, role, SoD và plan digest, không tin `approvedBy` từ client.
- [ ] Operation lưu immutable intent, target, request revision, plan, policy và risk classification.
- [ ] Client không thể sửa trusted operation status/approval/executor fields qua API.
- [ ] Queue chứa operation reference và generation tối thiểu, không raw secrets/plan.
- [ ] Producer/worker queue ACL và service authentication được thực thi.
- [ ] Worker chỉ claim eligible operation trong đúng tenant/capability, kiểm tra generation/version.
- [ ] Worker không nhận raw cloud command hoặc user-supplied IAM admin role.
- [ ] Worker revalidate resource ownership, requester/ủy quyền, policy, approval và plan trước apply.
- [ ] Operation queue/lock và IaC state locking bảo vệ concurrency; không thay thế AuthZ.
- [ ] Retry, duplicate, replay và out-of-order message không tạo side effects trái quyền.
- [ ] Credential broker cấp scoped execution identity, có TTL và audit khi khả thi.
- [ ] Cloud/account/cluster policies hạn chế blast radius nếu control plane lỗi.
- [ ] Compensation/rollback cần authorization riêng khi có thể phá dữ liệu.
- [ ] Retention, legal hold, data class và shared consumer guardrails không bị bypass.
- [ ] Backend 202 hoặc IaC apply success không đồng nghĩa resource Ready trước verification.
- [ ] Internal/admin/debug/webhook/GitOps paths đều có PEP thích hợp.
- [ ] Khi PDP/directory lỗi, privileged operations không được tự fail-open.
- [ ] Resource owner transfer, membership revoke, plan/approval stale được xử lý theo policy.
- [ ] API/CLI báo đúng Unauthenticated, Forbidden, ApprovalRequired, PolicyDenied, PlanStale và RecoveryRequired.
- [ ] Thông báo lỗi không tiết lộ resource của tenant/team ngoài quyền xem.
- [ ] Audit nối requester, decision, approval, operation, worker identity, provider call và outcome.
- [ ] Test API direct calls không có provider call trái phép, không chỉ check response code.
- [ ] Worker tests bao gồm queue injection, replay, cross-tenant, stale permission, forged approval và partial failure.
- [ ] Có end-to-end tests, failure-injection, security regression và runbook cho worker recovery.
- [ ] Có chỉ số AuthZ latency, revoke propagation, job integrity, denial quality và developer experience.

### Kết luận

**Kiểm tra quyền tại API và worker thay vì chỉ ẩn nút trên giao diện** là điều kiện nền tảng để Internal Developer Platform thực sự an toàn khi cho developer tự tạo dịch vụ, cấp tài nguyên và triển khai. Một nút bị ẩn không ngăn HTTP request; một API trả 202 không đảm bảo job đã được ủy quyền thực thi; và một worker có cloud credential mạnh không được tự quyết định thao tác dựa trên queue message không đáng tin.

Thiết kế bền vững có **AuthN/AuthZ theo resource ở API, operation intent được bảo vệ, approval gắn exact plan, service-to-service authentication, worker revalidation, quyền thực thi tối thiểu, idempotency và observed verification**. Khi tất cả những đường dẫn — portal, CLI, GitOps, retry và worker — đều tuân theo cùng một hợp đồng quyền có thể kiểm thử và audit, golden paths vừa dễ dùng vừa không mở ra cửa hậu cấp phát hoặc xóa tài nguyên của tổ chức.




