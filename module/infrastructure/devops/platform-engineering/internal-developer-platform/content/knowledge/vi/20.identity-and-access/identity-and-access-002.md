# Ánh xạ người dùng, nhóm và vai trò với tài nguyên nền tảng

> **Chương:** Danh tính và quyền  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Xây dựng Internal Developer Platform (IDP) như sản phẩm nội bộ để lập trình viên dùng service catalog, template, self-service API và các lộ trình chuẩn nhằm tạo dịch vụ, cấp phát hạ tầng, triển khai và vận hành. Platform team chịu trách nhiệm cho cơ chế phân quyền, bảo vệ tài nguyên và đo trải nghiệm phát triển.

## 1. Từ đăng nhập thành công đến đúng quyền trên từng tài nguyên

Một developer vừa đăng nhập developer portal bằng tài khoản doanh nghiệp. Họ thấy dịch vụ `invoice-api` trong service catalog và muốn tạo database cho môi trường staging. Đồng nghiệp cùng team muốn xem log triển khai. Một nhân viên platform muốn sửa template chung. Một reviewer muốn phê duyệt thay đổi xóa dữ liệu production.

Tất cả đều đã xác thực qua SSO, nhưng **những quyền cần có hoàn toàn khác nhau**. Việc một người xuất hiện trong nhóm `engineering` không có nghĩa họ được cấp hạ tầng ở mọi cloud account. Việc một người là owner của một service cũng không mặc nhiên cho phép họ đọc raw Terraform state, lấy secret hoặc tự xóa database đang chứa dữ liệu.

Vấn đề của bài này là thiết kế một cơ chế ánh xạ có thể kiểm chứng:

**Danh tính đã xác thực → nhóm/tổ chức → quan hệ sở hữu → vai trò được cấp → phạm vi tài nguyên → quyết định cho từng hành động.**

Nếu mapping quá đơn giản (ví dụ “nhóm developers có cloud admin”), nền tảng có thể bị leo thang đặc quyền. Nếu mapping quá phức tạp, mọi thao tác tự phục vụ lại trở thành ticket thủ công và trải nghiệm developer thất bại.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt user principal, directory group, team trong catalog, role, permission, role binding và resource scope.
2. Thiết kế RBAC phối hợp ABAC và quan hệ ownership cho service, environment, capability, operation và resource.
3. Xây đường quyết định authorization có nguồn dữ liệu đáng tin, xử lý scope inheritance, deny, approval và ngoại lệ.
4. Ánh xạ quyền người dùng tới platform API mà không trao trực tiếp cloud admin credentials.
5. Duy trì mapping khi người dùng vào công ty, chuyển team, nghỉ việc; khi service đổi owner và environment bị thu hồi.
6. Kiểm soát access review, quyền tạm, separation of duties, audit và stale membership.
7. Viết contract/policy tests cho quyền theo user–group–role–resource và giải thích denial dễ hiểu.

## 2. Sáu đối tượng cốt lõi của mô hình phân quyền

Những từ “user”, “team”, “group” và “role” thường bị dùng thay nhau. Một IDP cần khái niệm và nguồn sự thật rõ ràng.

| Đối tượng | Ý nghĩa | Ví dụ minh họa | Nguồn thông tin |
|---|---|---|---|
| **Principal** | Chủ thể được xác thực có thể gửi yêu cầu | `user://company/u-73` | Identity mapping từ IdP tổ chức |
| **Directory group** | Tập thành viên theo hệ thống danh tính của tổ chức | `group://directory/team-billing-dev` | IdP/directory/SCIM được ủy quyền |
| **Platform team** | Nhóm sở hữu sản phẩm, service hoặc năng lực nền tảng | `team://billing` | Team registry/catalog đã xác minh |
| **Role** | Tập quyền có ngữ nghĩa trong sản phẩm | `service-maintainer` | Platform authorization policy |
| **Role binding** | Quan hệ cấp role cho principal/group với một scope | User u-73 là maintainer của invoice-api/staging | Authorization store được kiểm soát |
| **Resource** | Đối tượng mà quyền có thể áp dụng | `service://billing/invoice-api`, `storage://...` | Catalog và resource inventory đáng tin |

Một **permission** là hành động được phép, ví dụ `service.read`, `environment.update`, `resource.provision`, `deployment.rollback`, `secret.reference.read` hoặc `resource.delete`. Một **role** gom một số permission; một **role binding** chỉ rõ role áp dụng ở *phạm vi nào*.

Ví dụ `service-maintainer` ở service A không nhất thiết có quyền trên service B. `environment-operator` ở staging không đương nhiên là production operator, dù cùng một người.

### Nhóm trong directory không phải team trong catalog

Tổ chức có thể có directory group `grp-billing-eng` với 30 người. Service catalog có team `billing` sở hữu ba service. Mối quan hệ giữa chúng phải được khai báo và xác minh. Một người thuộc directory group không tự thành owner của tất cả service nếu team ownership và policy không quy định như vậy.

Một team có thể gồm nhiều group: developer, on-call SRE, reviewer; mỗi group có quyền khác nhau. Ngược lại, một group đặc biệt như `platform-oncall` có thể được cấp quyền xử lý nhiều service trong một thời hạn theo lịch trực. Không đồng nhất membership với một vai trò toàn cục.

### Role là “gói permission”, không phải định danh

Principal `user://company/u-73` tồn tại xuyên việc đổi vai trò. Role `resource-approver` là quyền công việc có thể cấp/rút. Nếu một người thôi làm reviewer, audit vẫn phải biết chính họ đã phê duyệt operation trước đó, nhưng role hiện tại không nên còn hiệu lực.

## 3. Tài nguyên nền tảng và phạm vi authorization

Một lộ trình chuẩn của IDP có các đối tượng khác nhau với mức độ rủi ro khác nhau:

~~~mermaid
flowchart TB
    ORG["Organization / tenant"] --> TEAM["Team: billing"]
    TEAM --> SERVICE["Service: invoice-api"]
    SERVICE --> DEV["Environment: dev"]
    SERVICE --> STG["Environment: staging"]
    SERVICE --> PROD["Environment: production"]
    STG --> RES1["Resource: object storage"]
    PROD --> RES2["Resource: managed database"]
    PROD --> DEPLOY["Deployment"]
    SERVICE --> REPO["Repository / template reference"]
    OP["Platform operation"] -->|targets| RES2
    OWNER["Resource owner"] -->|governs| RES2
~~~

Đây là **cấu trúc quan hệ minh họa**, không phải cây quyền đương nhiên. Việc service thuộc một team không chứng minh mọi permission trên environment con được kế thừa, đặc biệt với dữ liệu production hoặc shared resource.

### Những scope điển hình

| Scope | Ví dụ | Khi sử dụng |
|---|---|---|
| Organization/tenant | `org://company-a` | View catalog cơ bản, policy organization-wide |
| Platform domain | `domain://shared-network` | Operator vận hành gateway/template dùng chung |
| Team | `team://billing` | Quản lý danh sách service hoặc quota nhóm |
| Service | `service://billing/invoice-api` | Xem, sửa metadata, triển khai ứng dụng |
| Environment | `environment://billing/invoice-api/staging` | Provision, scale, rollback trong một môi trường |
| Resource | `database://billing/invoice-api/prod/orders` | Read status, request backup, delete theo policy |
| Capability | `capability://managed-database/production` | Ai được yêu cầu loại tài nguyên đặc thù |
| Operation | `operation://op-2981` | Ai được xem plan, duyệt hoặc hủy tác vụ |

**Scope và resource ownership không phải cùng một thứ.** Quyền `resource.provision` trên staging service A không suy ra quyền `iam.admin` ở cloud account. Một resource dùng chung do team platform sở hữu có thể được service A tiêu thụ nhưng team A không có quyền xóa resource đó.

### Hạn chế quyền kế thừa

Một số hệ thống cho phép role binding ở team scope kế thừa xuống các service. Đây là thiết kế hợp lệ **nếu chính sách định nghĩa rõ permission nào được kế thừa**. Ví dụ:

- `catalog.read` có thể kế thừa từ tổ chức cho những entry công khai nội bộ.
- `environment.provision.dev` có thể kế thừa từ team tới môi trường dev nếu owner đã xác minh.
- `resource.delete.production-data` có thể **không kế thừa** và đòi approval cùng entitlement riêng.
- `secret.value.read` thường là hành động đặc quyền cần scope cụ thể, không tự được cấp vì là maintainer.

Đừng triển khai inheritance bằng cách so chuỗi URI prefix; người có scope `billing` không nên có quyền vô tình trên `billing-legacy` do tên giống nhau.

## 4. RBAC, ABAC và ReBAC phối hợp thay vì chọn một cực đoan

### RBAC: dễ giải thích, có thể bùng nổ vai trò

**Role-Based Access Control (RBAC)** định nghĩa các role với permission. Ưu điểm là người dùng hiểu được “service viewer”, “maintainer”, “reviewer”; dễ audit và tái sử dụng.

Nhược điểm: nếu cần role riêng cho từng team, environment, cloud provider và resource type, số role có thể tăng quá nhanh. Một role `admin` toàn cục cũng dễ trở thành đường tắt gây rủi ro.

### ABAC: dựa vào thuộc tính và ngữ cảnh

**Attribute-Based Access Control (ABAC)** dùng các thuộc tính đã được xác minh của principal, resource, action và environment:

- Principal: active status, team membership, employment type, MFA/step-up freshness.
- Resource: owner team, environment, data classification, capability, region, lifecycle status.
- Action: read, provision, update, approve, delete, restore.
- Context: change window, emergency reason, quota, policy version, source device/session nếu cần.

ABAC tránh tạo nhiều role hẹp nhưng có nguy cơ thành các rule khó kiểm chứng nếu attribute provenance và thứ tự evaluation không rõ.

### ReBAC: quyết định theo quan hệ trong đồ thị

**Relationship-Based Access Control (ReBAC)** xét các cạnh đã xác thực như:

- User là member của team.
- Team owns service.
- Service has environment.
- Workload consumes shared database.
- Principal delegated-review-for một operation với scope và thời hạn rõ.

ReBAC phù hợp với service catalog, nhưng **catalog chứa metadata chưa đủ là authorization database đáng tin cậy**. Cạnh ownership hoặc delegation ảnh hưởng quyền phải được tạo/đổi qua workflow được kiểm soát.

### Mô hình phối hợp

Một quyết định có thể diễn đạt bằng quy tắc:

> Cho phép user cập nhật compute staging nếu user active, có role `environment-maintainer` tại service/environment phù hợp, team của user thực sự sở hữu service, profile nằm trong quota và thay đổi không vi phạm policy; nếu tác động tới dữ liệu nhạy cảm hoặc phá hủy, chuyển sang ApprovalRequired.

Đây là phối hợp **RBAC (role)** + **ReBAC (owner)** + **ABAC (environment, data class, quota, risk)**. Các lớp này giải quyết những bài toán khác nhau, không cần chọn một rồi bỏ phần còn lại.

## 5. Thiết kế danh mục role theo công việc, không theo API cloud

Các role nên mô tả nhiệm vụ của người sử dụng IDP. Ví dụ sau là **role catalog minh họa**:

| Role sản phẩm | Permissions tiêu biểu | Scope phù hợp | Không mặc định bao gồm |
|---|---|---|---|
| `catalog-viewer` | Đọc metadata/service đã được phép | Org/team | Secrets, raw provider config |
| `service-developer` | Tạo service từ template, xem environment | Team/service | Prod delete, cloud admin |
| `environment-maintainer` | Preview, update/scale/rollback cấu hình ứng dụng | Service/environment | IAM policy tùy ý |
| `infrastructure-requester` | Yêu cầu resource từ approved capabilities | Service/environment | Apply ngoài policy/quota |
| `production-deployer` | Gửi deploy qua pipeline approved | Prod service | Tự duyệt policy exception |
| `resource-owner` | Quản lý vòng đời resource được sở hữu theo policy | Resource/service | Tự phá retention/legal hold |
| `change-approver` | Duyệt plan trong phạm vi được giao | Capability/env/operation | Quyền tự execute hoặc tự cấp admin |
| `platform-operator` | Vận hành provisioner, xử lý sự cố có audit | Platform domain | Mọi dữ liệu nghiệp vụ |
| `security-auditor` | Xem audit/policy evidence đúng scope | Org/tenant | Thực hiện thay đổi cloud |
| `emergency-operator` | Quyền đặc biệt tạm thời theo incident | Resource/environment + TTL | Quyền admin vĩnh viễn |

**Danh sách trên không phải role chuẩn ngành.** Đội platform nên điều chỉnh theo mô hình trách nhiệm và các capability thực tế. Một permission có thể được nhiều role sử dụng, nhưng phải có **tên và ngữ nghĩa nhất quán** ở portal, API, CLI và policy tests.

### Tránh role bùng nổ

Thay vì tạo role `billing-staging-database-editor`, `billing-prod-database-editor`, `payments-staging-database-editor`, hãy sử dụng:

- Role chung `resource-editor`.
- Binding tại service/environment/resource scope.
- Điều kiện ABAC về data classification, provider, lifecycle và approval.
- Các entitlement đặc biệt chỉ khi có lý do và độ hiếm thực tế.

Một role có ít permission nhưng được bind ở scope quá rộng vẫn nguy hiểm. **Đánh giá quyền thực tế = role permissions × scope × điều kiện × quan hệ.**

## 6. Role binding là hợp đồng có chủ thể, scope và vòng đời

Ví dụ mô hình nội bộ, **không phải định dạng chuẩn của Kubernetes hoặc một sản phẩm IAM cụ thể**:

~~~yaml
apiVersion: platform.example.org/v1
kind: PlatformRoleBinding
metadata:
  bindingRef: binding://billing/invoice-api/staging-maintainers
spec:
  subject:
    type: group
    ref: group://directory/billing-developers
    issuerRef: directory://company
  roleRef: role://platform/environment-maintainer/v2
  scope:
    resourceRef: environment://billing/invoice-api/staging
  conditions:
    subjectMustBeActive: true
    requireVerifiedServiceOwnership: true
    maxDataClassification: internal
  lifecycle:
    source: team-onboarding-policy
    validUntil: null
status:
  phase: Active
  lastVerifiedAt: "2026-12-01T08:00:00Z"
~~~

Mô hình này có một vài chủ ý:

1. **Subject** dùng stable group ID có issuer, không chỉ tên hiển thị.
2. **RoleRef** có version/nguồn được kiểm soát, không nhận raw IAM policy tùy ý.
3. **Scope** trỏ tới stable environment resourceRef được giải quyết qua registry đáng tin.
4. **Conditions** ràng buộc dữ liệu và trạng thái user, không trao quyền tất cả resource chỉ vì membership.
5. **Lifecycle** chỉ ra quyền phát sinh từ đâu và khi nào phải đánh giá lại.
6. **Status** có bằng chứng xác minh; việc lưu record không chứng minh downstream policy đã áp dụng.

### Binding cho một người và cho một nhóm

Binding group giúp onboarding nhanh nhưng quyền thực tế phụ thuộc membership trong directory. Binding trực tiếp user có thể dùng với ngoại lệ hẹp, ví dụ reviewer độc lập cho một operation, nhưng nếu dùng tràn lan dễ tạo quyền bị quên khi người đó đổi team.

**Chính sách mặc định nên ưu tiên nhóm/role theo công việc và binding có scope**, kết hợp entitlement trực tiếp có thời hạn khi thực sự cần.

### Deny và approve không phải permission

Một role có `resource.delete` không đồng nghĩa delete sẽ luôn Allowed. Resource có retention hoặc legal hold có thể bị Denied bất kể role. Một kế hoạch thay network production có thể trả ApprovalRequired dù requester có quyền gửi yêu cầu.

## 7. Luồng quyết định: từ principal đã xác thực đến policy gate

Một quyết định authorization cần sử dụng nhiều nguồn dữ liệu; không nên được thực hiện bởi một câu `if (email.endsWith("@company")) allow`.

~~~mermaid
sequenceDiagram
    participant User as Developer/CLI
    participant API as Platform API
    participant ID as Identity Registry
    participant DIR as Group/Team Authority
    participant INV as Catalog/Resource Inventory
    participant PDP as Policy Decision Point
    participant OPS as Operation Engine
    User->>API: Action + target resourceRef
    API->>API: Verify session/token issuer, audience, expiry
    API->>ID: Resolve stable principalRef + active status
    ID-->>API: PrincipalRef + provenance
    API->>DIR: Resolve fresh verified memberships
    DIR-->>API: Groups/teams, version, freshness
    API->>INV: Resolve resource owner, env, data class
    INV-->>API: Verified resource attributes
    API->>PDP: Principal + action + resource + context
    PDP-->>API: Allow / Deny / ApprovalRequired + reason
    API->>OPS: Create operation only if request authorized
    OPS-->>API: OperationRef / status
    API-->>User: Result + permitted explanation
~~~

Các thành phần có thể nằm cùng một service hoặc tách thành các hệ thống; sơ đồ mô tả **trách nhiệm và trust boundaries**, không bắt buộc một microservice cho mỗi hộp.

### Các bước nên có

1. **Authentication:** API chỉ chấp nhận principal được IdP tổ chức/nguồn token tin cậy xác thực cho đúng audience.
2. **Identity mapping:** ánh xạ issuer+subject hoặc identity tương ứng thành stable internal principal, kiểm tra active.
3. **Membership:** lấy nhóm/team đã xác minh và đủ mới cho hành động.
4. **Resource resolution:** lấy đúng resource từ IDP inventory/catalog authority; xác minh tenant, owner và scope.
5. **Role bindings:** liệt kê binding phù hợp và phạm vi kế thừa đúng policy.
6. **Policy evaluation:** xét environment, data class, quota, approval, legal hold và các phủ định bắt buộc.
7. **Decision:** trả quyết định cụ thể cùng reason code, policy version, evidence freshness.
8. **Enforcement:** server chặn hành động Deny; chỉ thực hiện approved operation đúng điều kiện.
9. **Audit:** ghi principal, target, decision, policy version và execution identity (không ghi secret).
10. **Revalidation:** các hành động nguy hiểm được kiểm tra lại trước apply khi context có thể đổi.

**Không để frontend quyết định cuối cùng.** Portal ẩn nút Delete chỉ cải thiện UX; API/runner vẫn phải kiểm tra quyền khi request được gửi trực tiếp.

## 8. Policy Decision Point và Policy Enforcement Point

Nên phân biệt:

- **PDP (Policy Decision Point):** thành phần đánh giá chính sách, trả Allow/Deny/ApprovalRequired và lý do theo ngữ cảnh.
- **PEP (Policy Enforcement Point):** điểm thực thi quyết định, thường tại platform API, gateway, operation orchestrator hoặc runner.
- **PIP (Policy Information Point):** nguồn thuộc tính cần thiết như directory, service catalog ownership, resource inventory và quota.
- **PAP (Policy Administration Point):** nơi chính sách/role definitions được quản lý, review và version hóa.

Nếu PDP đưa ra Deny nhưng runner vẫn nhận raw `terraform apply` từ một đường không qua PEP, hệ thống đã có **authorization bypass**. Cần bảo vệ tất cả write paths, kể cả CLI, GitOps, internal API và emergency tools.

### Pseudocode quyết định

~~~text
authorize(principal, action, target, requestContext):
    assert verifyIdentity(principal)
    if not principal.active:
        return DENY("PRINCIPAL_INACTIVE")

    resource = inventory.getVerified(target)
    if resource is missing or resource.tenant != principal.allowedTenant:
        return DENY("RESOURCE_NOT_ACCESSIBLE")

    memberships = directory.getVerifiedMemberships(principal)
    if memberships.isStaleFor(action):
        return DENY("IDENTITY_ATTRIBUTES_STALE")

    bindings = authorizationStore.findEffectiveBindings(
        principal, memberships, resource
    )

    allowedByRole = bindings.any(
        binding -> binding.role.grants(action)
                   and binding.scopeMatches(resource)
                   and binding.conditionsSatisfied(requestContext)
    )
    if not allowedByRole:
        return DENY("ROLE_OR_SCOPE_MISSING")

    guardrails = policy.evaluateMandatoryRules(
        principal, action, resource, requestContext
    )
    if guardrails.deny:
        return DENY(guardrails.reason)

    if guardrails.approvalRequired:
        return APPROVAL_REQUIRED(guardrails.approvalPolicy)

    return ALLOW("AUTHORIZED")
~~~

Pseudocode có tính giáo dục; trong triển khai thật cần quy định **thứ tự deny/allow, missing data, exception, cache, scope resolution và concurrency**. Mã trả về dùng cho client không được làm lộ resource mà requester thậm chí không có quyền biết sự tồn tại.

### Deny-overrides cho guardrails bắt buộc

Một nguyên tắc thực dụng: quyền từ role không thể ghi đè những guardrail như legal hold, data residency, access boundary hoặc policy cấm xóa production database. Điều đó không có nghĩa mọi chính sách đều phải dùng cùng một thuật toán kết hợp; phải định nghĩa rõ **priority, conflict resolution và audit**.

## 9. Phân quyền theo môi trường: dev, staging và production

Cùng một service có thể tồn tại trong nhiều environment với yêu cầu và rủi ro khác nhau.

| Action | Dev | Staging | Production |
|---|---|---|---|
| Xem metadata môi trường | Theo team/catalog | Theo team/catalog | Theo quyền tương ứng |
| Tạo compute profile chuẩn | Có thể auto-apply | Theo quota/policy | Có thể yêu cầu approval |
| Thay image/rollback | Developer role được phép | Maintainer được phép | Release/deploy role, change policy |
| Tạo managed database | Theo capability quota | Theo chính sách team | Approval và data policy |
| Thay network exposure | Guardrail | Guardrail chặt hơn | Review bảo mật/owner |
| Đọc secrets | Không mặc định | Không mặc định | Quyền đặc thù, audit |
| Xóa object storage có dữ liệu | Preflight/retention | Preflight/retention | Data owner approval + retention |
| Force-unlock IaC state | Operator có runbook | Operator có runbook | Operator đặc quyền, incident control |

Bảng là **chính sách mẫu**, không phải luật phổ quát. Điểm cốt lõi là một vai trò `maintainer` không tự tạo quyền vô hạn cho mọi môi trường.

### Không dùng “prod” trong tên làm bằng chứng

Một chuỗi `invoice-api-prod` không phải nguồn thông tin môi trường đủ tin cậy. Resource cần environmentRef và inventory metadata được IDP tạo/quản lý có version; không dựa vào tên do client nhập hoặc tag có thể sửa.

### Hành động áp dụng theo logic sản phẩm

Nếu user được phép tạo staging database qua IDP, backend có thể dùng credential IaC runner đúng cloud account/namespace. User **không vì thế nhận trực tiếp** IAM role cho phép create/delete mọi database của account. Đây là ranh giới bảo vệ quan trọng giữa **product authorization** và **cloud execution authority**.

## 10. Service ownership và nhóm: một quan hệ có quy trình

Một IDP thường có service catalog ghi `owner: team-billing`. Nếu trường đó nằm trong tệp YAML của repository và mọi contributor có thể sửa, dùng nó làm nguồn duy nhất để cấp quyền admin có thể tạo lỗ hổng.

### Quy trình thay đổi owner an toàn

1. Request chuyển owner được gửi từ người có quyền trên service.
2. Xác minh team nguồn, team đích và quyền của requester.
3. Team đích hoặc người có thẩm quyền chấp nhận trách nhiệm.
4. Cập nhật owner relationship trong registry/catalog qua workflow có audit.
5. Đánh giá lại role bindings và rights trên service/environment/resources.
6. Xử lý quyền người dùng, automation pipeline và access bindings không còn phù hợp.
7. Cập nhật cost center, runbook, on-call và approval routing.
8. Ghi lịch sử transfer để phục vụ điều tra.
9. Verify quyền của team cũ được thu hồi theo policy; quyền team mới đúng scope.
10. Đối soát resources có retention và những consumer khác.

**Đổi owner không tự động chuyển cloud account, region hoặc dữ liệu.** Nếu cần migration, đó là một operation riêng với plan và policy.

### Quan hệ ownership không giống consumer

Team A có thể quản lý database dùng chung; service của team B có access grant để đọc một schema. Team B là **consumer**, không phải owner của database. Không suy ra họ được backup/restore/delete database chỉ vì đã dùng nó.

### Một user có nhiều quan hệ

Một người có thể là developer ở billing, reviewer độc lập ở security và on-call platform trong phiên trực. Quyền hiệu lực là tập các role bindings **có scope và điều kiện**; không nên lấy “role cao nhất” rồi áp cho toàn bộ tài nguyên.

## 11. Từ user/group role tới cloud IAM và runtime identity

Một câu hỏi trọng yếu: **“Nếu developer có role provisioner trong IDP, ai thực sự gọi cloud API?”**

Trong một golden path, thường không cấp cloud admin credential cho từng developer. Thay vào đó:

1. Developer xác thực SSO, được map sang principal.
2. Platform API kiểm tra role/scope và yêu cầu capability.
3. Operation engine tạo plan, kiểm tra quota/policy, yêu cầu approval nếu cần.
4. Một **IaC runner identity** nhận quyền backend trong đúng phạm vi operation.
5. Resource được tạo và gắn stable resourceRef, owner, environment.
6. Một **runtime workload identity** riêng được bind với resource theo permission profile.
7. Inventory và catalog cập nhật trạng thái sau khi kiểm chứng.

~~~mermaid
flowchart TB
    USER["Human user principal"] -->|request + authorization| API["Platform API"]
    API --> POLICY["RBAC + ABAC + resource ownership"]
    POLICY --> OP["Approved operation"]
    OP --> RUNNER["Scoped IaC runner identity"]
    RUNNER --> CLOUD["Cloud resource / Kubernetes"]
    SERVICE["Service workload"] --> WID["Runtime workload principal"]
    WID --> BINDING["Resource access binding"]
    BINDING --> CLOUD
    OP --> AUDIT["Requester / approver / executor audit"]
~~~

**Ba loại quyền tách biệt**:

- **Human request permission:** user được quyền *yêu cầu* thao tác trên resource qua IDP.
- **Automation execution permission:** runner có quyền kỹ thuật thực hiện thao tác đã được phê duyệt.
- **Runtime access permission:** workload được quyền đọc/ghi resource khi ứng dụng chạy.

Nếu gộp cả ba thành một IAM role, có thể vô tình trao cho developer quyền đọc dữ liệu ứng dụng hoặc cho ứng dụng quyền quản lý network/account.

### Không ánh xạ 1:1 mọi platform role sang cloud role

Một role `service-maintainer` có thể gồm các thao tác trải trên nhiều cloud providers, nhưng cloud IAM của từng provider khác nhau. Mapping nên diễn ra trong adapter/control plane và bảo đảm least privilege. Một số permission cấp nền tảng không có tương đương cloud trực tiếp, ví dụ phê duyệt plan hoặc xem service catalog.

Không dùng quyền admin cloud như “role chung” vì một số provider thiếu primitive tương đương. Nếu quyền chi tiết chưa hỗ trợ ở backend, platform phải thu hẹp capability hoặc yêu cầu quy trình có kiểm soát.

## 12. Phê duyệt, tách nhiệm vụ và quyền tạm thời

Việc có role `resource-editor` chưa đủ cho các thay đổi tác động dữ liệu hoặc bảo mật. Cần một lớp **approval policy** độc lập.

### Các tình huống cần cân nhắc

| Tình huống | Ai có thể gửi request? | Ai phê duyệt? | Bảo vệ bổ sung |
|---|---|---|---|
| Scale staging theo quota | Maintainer phù hợp | Có thể auto-allow | SLO và quota |
| Mở public ingress | Role được phép đề nghị | Network/security reviewer theo policy | Exposure analysis |
| Thay DB production tier | Service/data owner theo policy | Independent approver nếu cần | Backup, downtime, preview |
| Xóa data-bearing storage | Resource owner theo policy | Data owner + quy trình retention | Legal hold và restore evidence |
| Force-unlock state | Platform operator | Incident/break-glass authority | Xác minh writer đã dừng |
| Đổi owner service | Current owner/đơn vị ủy quyền | New owner acceptance | Quyền cũ/new role reconciliation |
| Cấp emergency role | Operator hợp lệ | Incident manager/security theo policy | TTL, alert, hậu kiểm |

**Separation of duties (SoD)** có thể yêu cầu người yêu cầu không tự phê duyệt một thay đổi nhạy cảm. Không phải tất cả hệ thống đều cần hai người duyệt mọi thao tác; cần đánh giá rủi ro, loại tài nguyên và quy định tổ chức.

### Quyền tạm và Just-in-Time elevation

Thay vì một tài khoản có quyền cao mãi mãi, có thể dùng **entitlement theo thời hạn**:

~~~yaml
apiVersion: platform.example.org/v1
kind: TemporaryRoleGrant
metadata:
  grantId: grant-incident-184
spec:
  principalRef: user://company/u-73
  roleRef: role://platform/emergency-operator
  scopeRef: environment://billing/invoice-api/production
  reason: INC-2026-014
  approvedBy: user://company/u-41
  validFrom: "2026-12-01T10:00:00Z"
  validUntil: "2026-12-01T11:00:00Z"
  constraints:
    allowedActions: [operation.inspect, operation.recover]
status:
  phase: Active
~~~

Lưu ý: đây là **mẫu contract giả định**; trường `approvedBy` không được phép do requester tự điền để giả phê duyệt. Nó phải do approval workflow đã xác minh tạo ra, có audit và điều kiện chống tự phê duyệt.

Khi hết hạn, PDP/PEP phải từ chối hành động mới; revoke upstream/downstream quyền còn tồn tại theo cơ chế hỗ trợ. **TTL trên record không tự thu hồi IAM token đã phát** nếu backend không kiểm tra lại quyền hoặc không có expiration phù hợp.

## 13. Group membership mới nhất quan trọng hơn tên nhóm

Nguồn danh tính có thể thay đổi khi người dùng vào công ty, chuyển team hoặc nghỉ việc. Nếu IDP cache group membership quá lâu, một người đã rời team vẫn có thể thay đổi resource cũ.

### Hai kiểu mapping

**Group claim trong token:** nhận membership tại thời điểm token được phát, tiện để xử lý nhanh nhưng có thể stale. Một số IdP giới hạn số group trong token hoặc đưa ra chỉ báo overage; không được suy ra mọi nhóm đều có mặt.

**Directory/SCIM synchronized membership:** đồng bộ danh sách user-group từ nguồn tổ chức; có thể cập nhật gần thời gian thực nhưng cũng có độ trễ, event mất hoặc conflict. Cần freshness, version và resync.

### Chọn chính sách freshness theo rủi ro

| Hành động | Có thể dùng dữ liệu nào? | Khi thiếu dữ liệu |
|---|---|---|
| Đọc catalog ít nhạy cảm | Session + quyền đọc cache được phép | Phản hồi đúng phạm vi, thông báo hạn chế |
| Xem preview staging | Membership cache có TTL/nguồn rõ | Không mở rộng quyền; thử xác minh lại |
| Apply change production | Membership/role đủ mới, approval phù hợp | Chặn/ReviewRequired khi chưa xác minh được |
| Xóa database data-bearing | Verified entitlement + owner/retention/approval | Fail safe, không destroy |
| Xem/đọc secret | Entitlement và session yêu cầu phù hợp | Không tiết lộ secret |
| Emergency recovery | JIT grant có thời hạn và audit riêng | Không bypass bằng group name tự khai |

Các ngưỡng thời gian là **quyết định sản phẩm và security**, không có TTL duy nhất phù hợp mọi tổ chức. Cần thiết kế cho eventual consistency và khả năng phục hồi khi directory tạm lỗi.

### Joiner, mover, leaver

- **Joiner:** user active được map theo stable identity, nhận role tối thiểu từ group/team được chứng thực.
- **Mover:** membership cũ bị rút, role bindings theo team không còn hiệu lực; owner/service approvers được đánh giá lại.
- **Leaver:** tài khoản bị disabled; ngăn operation mới, xử lý sessions/approvals đang chờ, thu hồi grants và chuyển owner automation nếu cần.

**Đăng nhập SSO thành công không chứng minh membership và quyền hiện tại**. Platform API cần kiểm tra authorization theo ngữ cảnh ở thời điểm sử dụng, đặc biệt trước apply.

## 14. Ánh xạ role và quyền vào service catalog, template và golden path

Service catalog giúp developer tìm dịch vụ và biết owner, nhưng **cơ chế catalog editor** không phải authorization engine cho các thao tác cấp phát. Tại mỗi điểm tiếp xúc phải xác định role được kiểm tra ở đâu.

### Quyền đọc, quyền tạo và quyền quản trị là ba hành động khác nhau

Một user có thể xem template `web-api` nhưng không được tạo service mới trong namespace của team khác. Họ có thể tạo repository dịch vụ trong team mình nhưng không được tự gán owner là team platform hoặc tự thay approval policy.

| Điểm tiếp xúc | Quyền cần kiểm tra | Nguồn dữ liệu bổ sung |
|---|---|---|
| Xem catalog entry | `catalog.entity.read` | Visibility, team/tenant, data classification |
| Tạo service từ template | `service.create`, `template.instantiate` | Namespace/team owner, template maturity |
| Sửa metadata service | `service.metadata.update` | Verified owner, field ownership |
| Gán owner mới | `service.ownership.transfer` | Current/new owner, acceptance workflow |
| Mở self-service environment | `environment.create` | ServiceRef, quota, capability và environment |
| Yêu cầu storage/network | `resource.request` | Capability policy, data class, region |
| Chạy deployment pipeline | `deployment.request` hoặc role tương ứng | Repository/ref, environment, release policy |
| Xem logs hoặc plan | `operation.read` / `plan.preview.read` | Operation target và dữ liệu nhạy cảm |
| Duyệt plan | `operation.approve` | Approval scope, separation of duties |
| Xóa database | `resource.delete.request` | Resource owner, retention, risk, data owner |

Một số chức năng hiển thị cần **filter theo permission** để người dùng không bị ngập bởi tài nguyên không liên quan. Nhưng việc ẩn button hoặc ẩn entry không thay thế authorization tại API.

### Template không được tự cấp quyền

Khi tạo service từ template, file khai báo có thể chứa `owner: team://billing`. Platform phải xác nhận requester được phép tạo service cho team đó; không chấp nhận giá trị do user tự đổi từ form hoặc commit để lấy quyền trên namespace của nhóm khác.

Tương tự, một template có thể định nghĩa các **role yêu cầu** để triển khai nhưng không được trực tiếp phát hành IAM administrator credentials. Nếu template cần workload identity, yêu cầu đi qua identity controller và binding policy.

### Quyền thay template chung

Người dùng có thể chạy template version đã được phê duyệt nhưng không có quyền sửa mã template dùng cho hàng trăm team. Các permission như `template.publish` và `template.approve` cần scope, review, version và pipeline integrity riêng.

## 15. Quyền trên tài nguyên cụ thể và các resource dùng chung

Một service có thể sở hữu storage của chính nó, đồng thời truy cập shared database do team dữ liệu sở hữu. Hai mối quan hệ có ý nghĩa khác nhau:

- **Owner** chịu trách nhiệm vòng đời resource, chi phí, policy và support.
- **Consumer** có quyền sử dụng một capability hoặc permission profile đã được cấp.
- **Approver** được phép ra quyết định cho một loại thao tác theo scope.
- **Operator** thực thi, quan sát hoặc phục hồi resource theo nhiệm vụ được giao.

Ví dụ:

~~~mermaid
flowchart LR
    DBTEAM["Team: data-platform"] -->|owns| DB["Shared database"]
    BILLING["Team: billing"] -->|owns| APP["invoice-api"]
    APP -->|consumes| DB
    USER["Billing developer"] -->|member-of| BILLING
    ROLE["Role: service-maintainer"] -->|bound to| APP
    USER --> ROLE
    BIND["Runtime access binding"] -->|authorizes read| DB
    APP --> BIND
~~~

**Role `service-maintainer` trên invoice-api không tự tạo quyền `resource.delete` đối với shared database.** Developer có thể xin một access binding được data owner chấp thuận nhưng không được coi database thuộc sở hữu của mình.

### Những hành động cần phân biệt

| Operation | Quyền source service | Quyền target shared resource |
|---|---|---|
| Xin kết nối read-only | `service.dependency.request` | Policy/owner target cho phép binding |
| Xem connectionRef | `service.connection.read` | Trả reference đã được phép; không phát raw secret |
| Tăng quota database dùng chung | Quyền đề nghị hoặc ticket | Shared resource operator/owner approval |
| Thu hồi binding của chính service | `service.dependency.remove` | Kiểm tra scope và vòng đời binding |
| Xóa database shared | Không suy từ consumer role | Resource owner + data policy + approval |
| Chuyển owner database | Permission transfer theo policy | Owner nguồn/đích và audit |

Đối với một resource đang có nhiều consumer, việc một consumer bị xóa nên chủ yếu thu hồi **binding của consumer ấy**, không xóa toàn bộ resource. Quyết định cuối phụ thuộc dependency graph, retention và owner policy.

### Tránh confused deputy

Nếu platform runner có quyền cloud rộng và cho phép user truyền tùy ý resource ID, kẻ tấn công có thể yêu cầu controller cấp quyền vào resource của team khác. **Trước khi runner dùng quyền đặc biệt**, PEP phải xác minh source principal, target resource owner, action, permission profile và tenant/environment.

Đây là lý do permission ở cấp nền tảng thường mang ngữ nghĩa “được yêu cầu năng lực X qua policy”, không phải “có cloud admin API”.

## 16. Multi-tenant, nhóm trùng tên và ranh giới tổ chức

Nếu nền tảng phục vụ nhiều business unit, đối tác hoặc tổ chức con, các tenant có thể có group mang tên giống nhau. Nhóm `developers` ở tenant A không được nhầm với nhóm `developers` ở tenant B.

### Nguyên tắc identity namespacing

- User từ OIDC/SAML được map bằng **issuer/tenant + stable subject**, không chỉ email.
- Directory group được định danh bằng **group ID ổn định + source/tenant**, không chỉ display name.
- Role binding scope chứa resourceRef có namespace/tenant rõ ràng.
- Một principal không được tùy ý đổi trường `tenantId` trong request để truy cập tenant khác.
- Shared platform operator role phải có allowlist domain/tenant, TTL và approval phù hợp.
- Tài nguyên cloud account/cluster cũng phải gắn tenant scope ở inventory, không suy từ tên.

Một lỗi phổ biến là thiết kế lookup `groups.findByName("platform-admins")` mà không phân biệt nguồn. Nếu tenant bên ngoài tạo group cùng tên, hệ thống có thể vô tình cấp quyền quá cao.

### Hợp đồng từ chối phù hợp

Không phải mọi resource đều được phép lộ sự tồn tại. Với một resource thuộc tenant khác, API có thể trả mã lỗi không tiết lộ chi tiết, ví dụ `RESOURCE_NOT_ACCESSIBLE`. Cần bảo đảm UX vẫn hữu ích cho resource mà requester có quyền biết và xin cấp quyền.

**Không đưa danh sách tất cả team, resource IDs hoặc policy bindings qua một endpoint admin dùng chung cho mọi người** chỉ vì thông tin đó giúp frontend render nhanh.

## 17. Thiết kế API giải thích quyết định authorization

Khi request bị từ chối, thông báo “Forbidden” không đủ giúp developer tự khắc phục. Tuy nhiên, lý do quá chi tiết có thể làm lộ thông tin của resource không được phép xem. Cần cân bằng **giải thích và tối thiểu hóa thông tin**.

### Mẫu response minh họa

~~~http
POST /v1/services/invoice-api/environments/production/resources
Authorization: Bearer <access-token-for-platform-api>
Content-Type: application/json

{
  "capability": "managed-database",
  "profile": "production-standard"
}
~~~

~~~json
{
  "code": "APPROVAL_REQUIRED",
  "decisionId": "authz-dec-491",
  "requestId": "req-2026-114",
  "resourceRef": "service://billing/invoice-api",
  "action": "resource.request",
  "scope": "production",
  "reason": "Production database requests require data-owner approval",
  "nextAction": "request-approval",
  "policyRef": "policy://platform/production-database/v3"
}
~~~

Đây là **API giả định**, không phải endpoint đang tồn tại. Token ở ví dụ là placeholder; API thật cần xác minh issuer, signature, audience, token type và expiry trước khi đánh giá quyền.

### Phân biệt status và mã quyết định

| Kết quả | Tình huống | Phản hồi gợi ý |
|---|---|---|
| **Unauthenticated** | Không có phiên/token hợp lệ | HTTP 401 và hướng login; không tiết lộ danh tính |
| **Unauthorized for action** | Đã login nhưng thiếu role/scope | HTTP 403 với reason phù hợp quyền xem |
| **Approval required** | Có quyền đề nghị nhưng chưa có approval | Workflow/operation status và đường request approval |
| **Resource not accessible** | Không có quyền biết target tồn tại | 403/404 theo disclosure policy, không liệt kê owner |
| **Identity data stale** | Không xác minh được membership quan trọng | Tạm chặn action rủi ro và hướng refresh/support |
| **Policy conflict** | Role có quyền nhưng retention/guardrail cấm | Deny và nêu precondition an toàn |
| **Rate/quota exceeded** | Request hợp lệ nhưng vượt hạn mức | Không đánh đồng với login failure |

Chọn HTTP status cụ thể tùy API contract; **quan trọng nhất là phân biệt authentication, authorization, approval và policy validation**, giúp hỗ trợ và đo chỉ số chính xác.

### API nhất quán với UI/CLI

Portal, CLI và GitOps nên hiểu cùng decision codes. Nếu portal báo “cần phê duyệt” nhưng CLI trả “permission denied” không có đường xử lý, developer sẽ tìm cách bypass qua cloud console.

## 18. Cache, sự kiện thay đổi và tính nhất quán của quyền

Một PDP có thể phải đọc user status, group memberships, role bindings, service ownership và policy version. Gọi mọi nguồn trên từng request có thể gây độ trễ; cache vô thời hạn lại làm quyền bị thu hồi chậm.

### Các loại dữ liệu có đặc tính khác nhau

| Dữ liệu | Cần tươi khi nào? | Cơ chế cân nhắc |
|---|---|---|
| User active/disabled | Đặc biệt quan trọng cho action privileged | Deprovisioning event + xác minh theo rủi ro |
| Group membership | Khi team/role mới đổi hoặc action nhạy cảm | SCIM sync, short TTL, direct lookup khi cần |
| Role bindings | Khi grant/revoke và scope có rủi ro | Versioned store + invalidation events |
| Service ownership | Khi chuyển owner hoặc service lifecycle đổi | Registry revision và catalog reconcile |
| Resource attributes | Trước apply/delete khi data class/trạng thái đổi | Inventory snapshot + observed state |
| Policy definitions | Khi có rollout hoặc rollback policy | Policy version/digest trong decision |
| Approval state | Ngay trước hành động đã duyệt | Revalidation plan digest và approver status |

### Trường hợp stale privilege

1. User u-73 đang thuộc group billing.
2. Họ chuyển sang team analytics; directory gỡ membership.
3. Portal session vẫn còn; role claim trong access token cũ chưa hết hạn.
4. User gửi request xóa một resource billing.
5. Nếu API tin token cũ không kiểm tra entitlement hiện tại, quyền cũ có thể bị lạm dụng.

Để ngăn, high-risk actions phải kiểm tra trạng thái user và membership/role đủ mới. Nếu policy phụ thuộc token đã phát, cần TTL, revocation/introspection hoặc một authorization source có khả năng từ chối quyền đã rút.

**Thay membership trong directory không nhất thiết thu hồi tức thì mọi token hoặc cloud credential đã phát**. Phải công bố propagation delay và kiểm tra đường revocation cuối thực sự ở PEP/runner.

### Time-of-check/time-of-use (TOCTOU)

User có quyền khi tạo plan nhưng bị rút role trước apply. Một service được chuyển owner trong thời gian approval. Cần gắn authorization decision với request/plan/state context và **revalidate ngay trước execution**.

Một decision cache không được dùng vô hạn chỉ vì request ID không đổi. Với thao tác phá hủy, quyền và dữ liệu liên quan có thể thay đổi trong khi operation chờ.

## 19. Luồng xin quyền và self-service access request

Một IDP tốt không khiến developer phải biết tên group nội bộ để xin quyền. Họ nên thấy **hành động cần làm**, **scope**, **vì sao cần quyền**, **ai có thẩm quyền duyệt** và **thời hạn quyền**.

### Access request contract

~~~yaml
apiVersion: platform.example.org/v1
kind: AccessRequest
metadata:
  requestId: access-req-1042
spec:
  requesterRef: user://company/u-73
  requestedRoleRef: role://platform/environment-maintainer/v2
  targetScopeRef: environment://billing/invoice-api/staging
  reason: Ho tro xu ly su co trien khai
  requestedDuration: PT4H
status:
  phase: AwaitingOwnerApproval
  approverPolicyRef: policy://platform/access-grant/v3
  createdAt: "2026-12-01T08:00:00Z"
~~~

Đây là **mô hình minh họa**, không phải schema IAM có sẵn. `requesterRef` phải được lấy/đối chiếu với phiên xác thực, không tin người gửi điền ID của người khác. `requestedDuration` là đề nghị; hệ thống có thể giới hạn nhỏ hơn và yêu cầu step-up phù hợp.

### Đường đi có kiểm soát

1. User chọn service/resource/action cần làm, không nhập raw cloud role.
2. API kiểm tra requester active, target hợp lệ và quyền gửi request.
3. PDP xác định role tối thiểu, scope và điều kiện cần có.
4. Access approval routing tìm owner/approver từ nguồn đáng tin.
5. Người duyệt xác nhận scope, business reason, thời hạn và rủi ro.
6. Authorization store tạo grant/binding có provenance và expiration.
7. Decision cache/PEP được cập nhật hoặc invalidated phù hợp.
8. User thử lại action; API kiểm tra quyền hiệu lực.
9. Khi hết hạn, user rời team hoặc request bị thu hồi, binding không còn hợp lệ.
10. Audit ghi ai yêu cầu, ai phê duyệt, quyền nào được cấp và lúc nào bị thu hồi.

### Không cấp quyền rộng chỉ vì ít ticket

Nếu một user thường xuyên cần deploy staging của một service, có thể cấp vai trò service-specific dài hạn theo group. Nếu họ chỉ cần sửa production một lần trong incident, **JIT access có TTL** có thể phù hợp hơn một group cloud admin vĩnh viễn.

Cơ chế access request nên có deadline, trạng thái và đường hỗ trợ rõ, nhưng không bypass các policy bắt buộc như data residency/retention.

## 20. Access review, recertification và loại bỏ privilege creep

Quyền có xu hướng tăng dần khi người dùng đổi dự án, team có thêm service và các ngoại lệ khẩn cấp không được thu hồi. Đây là **privilege creep**.

### Những đối tượng cần rà soát

- Platform-wide roles và quyền emergency/break-glass.
- Role bindings trực tiếp user thay vì theo group.
- Production resource owners và data approvers.
- Cross-team access tới shared database/network.
- Service ownership được chuyển nhưng grants cũ chưa thu hồi.
- CI/automation identities và quyền cloud thực thi.
- Inactive users, contractors và temporary grants quá hạn.
- Quyền xem raw state, plan, secret và audit dữ liệu nhạy cảm.

### Một chu kỳ recertification

~~~mermaid
flowchart TD
    A["Schedule access review"] --> B["Inventory principals, role bindings, scopes"]
    B --> C["Verify owners + current membership"]
    C --> D["Classify privileged / stale / shared"]
    D --> E["Send scope-aware review to owner"]
    E --> F{"Decision"}
    F -->|Keep| G["Confirm business need + review date"]
    F -->|Reduce| H["Narrow permissions or scope"]
    F -->|Revoke| I["Remove grant + invalidate cache"]
    G --> J["Audit evidence + next review"]
    H --> J
    I --> J
~~~

Một bảng rà soát chỉ liệt kê “user thuộc group engineering” chưa đủ. Reviewer cần thấy **quyền hiệu lực trên resource và môi trường nào**, nguồn grant, người đã cấp, last used nếu có, risk class và giới hạn dữ liệu.

### Tìm quyền dư thừa

Một người có role `environment-maintainer` từ team binding và đồng thời có direct role `platform-operator` trên cả tổ chức. Việc rút một binding nhỏ có thể **không giảm quyền hiệu lực** nếu role rộng còn tồn tại. Audit cần tính **effective permissions** sau khi kết hợp role và scope, không chỉ đếm số binding.

**Last-used data không chứng minh quyền có thể xóa an toàn** nếu có nhiệm vụ dự phòng hoặc on-call. Nó là tín hiệu review, kết hợp business owner và operational need.

## 21. Policy-as-code, version và kiểm soát thay đổi role

Định nghĩa permission/role/policy chính là một phần **security configuration của control plane**. Không nên sửa trực tiếp production policy bằng một file chưa review hoặc cho mọi repository tùy ý publish role.

### Một mô hình policy giả định

~~~yaml
apiVersion: platform.example.org/v1
kind: PlatformRole
metadata:
  name: environment-maintainer
  version: "v2"
spec:
  permissions:
    - environment.read
    - environment.preview
    - deployment.request
    - compute.update
  constraints:
    scopes:
      - environment
    excludes:
      - resource.delete.production-data
      - iam.policy.write
      - secret.value.read
~~~

Ví dụ chỉ biểu diễn ý nghĩa role. Không phải vì thêm `excludes` mà một engine bất kỳ tự hỗ trợ deny-overrides; implementation phải định nghĩa cách kết hợp với các binding và policy khác.

### Quy trình thay policy

1. Định nghĩa permission và scope, mô tả impact của thay đổi.
2. Lấy snapshot/policy version hiện tại để đối chiếu.
3. Chạy unit tests, property-based tests hoặc kiểm thử các trường hợp quan trọng.
4. Dùng **shadow evaluation** trên một tập requests nếu phù hợp để xem policy mới sẽ cho/không cho ai.
5. Review bởi người có thẩm quyền, đặc biệt với quyền rộng hoặc tài nguyên production.
6. Triển khai theo version, canary và cơ chế rollback nếu có thể.
7. Ghi log policy version/digest dùng cho mỗi quyết định.
8. Kiểm tra role bindings có được mở rộng bất ngờ sau thay đổi không.
9. Công bố tác động cho owner/developer và đường sửa quyền.
10. Hậu kiểm nếu denial rate hoặc quyền hiệu lực thay đổi bất thường.

### Khi policy version thay đổi giữa plan và apply

Một change plan được duyệt dưới policy v2 nhưng trước apply security cập nhật v3 chặn public access. **Không vì plan đã duyệt mà áp dụng trái policy bắt buộc mới.** Tác vụ phải được đánh giá lại trong ngữ cảnh chính sách có hiệu lực; nếu plan cần thay đổi, approval tương ứng phải được xem xét.

### Nguyên tắc mặc định

- Default deny khi thiếu entitlement cần thiết.
- Phân tách quyền gửi yêu cầu, phê duyệt và thực thi.
- Không cho client tự tạo role definition hoặc override scope.
- Kiểm tra nguồn của attributes và version policy.
- Ngăn inheritance không chủ đích qua tên/path.
- Có kiểm thử phủ định (*negative authorization tests*), không chỉ kiểm tra user hợp lệ được phép.

## 22. Audit, provenance và khả năng giải thích quyền hiệu lực

Một người nói “Tại sao tôi được phép tạo database staging nhưng không được xóa object storage production?” Hệ thống cần một câu trả lời có cơ sở và không làm lộ thông tin ngoài quyền.

### Những thông tin nên ghi nhận

| Trường audit | Ý nghĩa |
|---|---|
| `principalRef` | Stable internal identity đã xác thực |
| `identitySource` | Issuer/tenant hoặc workload identity source |
| `action` | Permission đã yêu cầu, không chỉ HTTP endpoint |
| `resourceRef` | Stable target và scope đã được xác minh |
| `roleBindingRefs` | Những grants nào đóng góp vào quyết định |
| `membershipVersion` | Bằng chứng group/team và độ mới của dữ liệu |
| `policyVersion` | Quy tắc đã được áp dụng |
| `decision` / `reasonCode` | Allow, Deny, ApprovalRequired và lý do |
| `requestId` / `operationRef` | Correlation với plan/apply/approval |
| `approverRef` | Người có thẩm quyền duyệt và thời điểm |
| `executorRef` | Runner/automation identity thực thi |
| `observedOutcome` | Backend có thực hiện thành công không |
| `time` | Thời điểm quyết định và trạng thái credential |

Log không nên chứa raw ID/access tokens, secret values, full Terraform state hoặc attributes nhạy cảm vượt mục đích điều tra. Audit records cần **authorization riêng** để người dùng không tự xem lịch sử toàn bộ resource của team khác.

### Nguồn quyền (provenance)

Khi một user có quyền, hệ thống cần biết nó đến từ đâu: SCIM group sync, team membership được duyệt, role binding trực tiếp, JIT grant hay emergency workflow. Nếu quyền bị cấp sai, việc **xóa đúng nguồn grant** sẽ tốt hơn sửa tay từng UI state.

### Tách quyết định và kết quả thực thi

Một decision `Allow` không chứng minh cloud apply đã thành công. Một operation thất bại vì quota cũng không phải authorization denial. Audit cần nối từ principal → policy → operation → runner → provider → catalog, giữ các trạng thái riêng để phân tích đúng nguyên nhân.

## 23. Mô hình đe dọa đối với user/group/role mapping

Một authorization model có thể bị tấn công qua việc giả metadata, group sync, ownership và các đường thực thi không đi qua API chính.

| Rủi ro | Kịch bản | Biện pháp trọng yếu |
|---|---|---|
| **Group spoofing** | User gửi `groups: ["admins"]` trong payload | Bỏ qua client group; lấy từ directory/IdP có trust |
| **Role escalation** | User sửa role binding hoặc policy trong repo | Role store/PAP có quyền và review độc lập |
| **Service owner spoofing** | PR thay `owner: platform-admins` | Verify transfer và owner acceptance |
| **Cross-tenant collision** | Group tên giống nhau ở tenant khác | Stable issuer+group ID, tenant scope |
| **Privilege inheritance bug** | Role ở team scope áp dụng nhầm prod delete | Explicit inheritance rules + tests |
| **Stale membership** | User chuyển team nhưng session cũ còn quyền | Freshness, revocation và revalidation |
| **Self-approval** | Người yêu cầu tự ghi approvedBy | Approval workflow gắn identity thật, SoD |
| **Confused deputy** | Platform runner có IAM rộng tạo resource cho team khác | Authorize target trước khi dùng runner |
| **Direct provider bypass** | User gọi cloud API ngoài IDP, sửa resource | Cloud IAM least privilege, drift detection |
| **Shared resource takeover** | Consumer tự xóa resource owner khác | Phân biệt consumer với owner, target policy |
| **Secret leakage** | Vai trò viewer được xem raw state/secrets | Tách metadata và sensitive data permissions |
| **TOCTOU** | Role bị rút khi operation đang chờ | Revalidate trước apply |
| **Emergency grant abuse** | JIT role không hết hạn ở backend | TTL, revocation, access review, alert |
| **SCIM compromise** | Connector giả nhóm operator | Scoped credentials, audit, changes validation |
| **Cache poisoning** | Cached policy/membership từ nguồn sai | Trust provenance, version, invalidation |
| **IDOR** | Client đổi resource ID trong API path | Per-resource authorization sau resolution |

### Một bất biến bảo mật quan trọng

**Không cấp quyền dựa riêng trên dữ liệu do principal đang yêu cầu có thể tự kiểm soát.** Điều này áp dụng cho tên team, owner labels, role claims, environment names, metadata resource và trạng thái approval. Mọi thuộc tính ảnh hưởng quyết định phải có nguồn được tin, tính mới phù hợp và kiểm soát sửa đổi.

### Trường hợp group claim trong token hợp lệ

Ngay cả khi claim được ký bởi IdP đáng tin, nó vẫn có thể cũ và thiếu thông tin. Đối với high-risk change, cần kiểm tra trạng thái active/membership phù hợp và policy hiện tại. Không đồng nhất “chữ ký đúng” với “quyền chưa bị thu hồi”.

## 24. Kiểm thử quyền: từ policy unit tests tới tình huống end-to-end

Để kiểm chứng mapping đúng, cần test cả **allow cases** lẫn **deny cases**, thay đổi membership theo thời gian và các tác vụ sau approval.

### Ma trận tình huống

| Case | User / role / scope | Target | Expected |
|---|---|---|---|
| A | Billing developer, maintainer staging | Compute staging billing | Allow nếu quota/policy đạt |
| B | Billing developer, maintainer staging | Compute production billing | Deny/ApprovalRequired theo policy; không tự Allow |
| C | Analytics developer, không có billing binding | Storage billing | Deny |
| D | Billing member, catalog viewer | Service metadata được phép | Allow read-only |
| E | Catalog viewer | Terraform state chứa secrets | Deny |
| F | Billing service maintainer | Shared database của data-platform | Không có quyền delete |
| G | Shared DB consumer | Binding của chính service mình | Chỉ request/revoke theo owner policy |
| H | Authorized change requester | Self-approve protected deletion | Deny theo SoD |
| I | Approver hợp lệ, plan digest cũ | Plan đã thay thế | Reject stale approval |
| J | User đã chuyển khỏi billing | Apply còn chờ cho billing | Revalidate; không dùng role cũ |
| K | User disabled ở directory | Yêu cầu mới bất kỳ | Deny action, xử lý session |
| L | Temporary grant hết TTL | Operation recovery | Deny sau expiration |
| M | Group ID trùng display name khác tenant | Resource tenant gốc | Deny cross-tenant |
| N | SCIM membership data thiếu hoặc stale | Delete production DB | Fail-safe / ReviewRequired |
| O | User cố sửa owner field trong template | Tạo service ở team khác | Reject ownership spoof |
| P | CI token đúng repo nhưng sai branch/env | Prod deployment | Deny theo workload policy |
| Q | IaC runner execute plan không có approved operation | Cloud write | Chặn ở broker/runner controls |
| R | Platform operator đúng domain | Force-unlock bị kẹt | Chỉ với incident/runbook constraints |
| S | Team owner đổi sang team mới | Existing bindings/team rights | Thu hồi/cập nhật đúng scope |
| T | Multiple roles cùng lúc | Resource high-risk | Deny guardrail vẫn thắng allow phù hợp policy |

### Phân tầng kiểm thử

1. **Schema/contract:** role definition, permission names, resourceRef, issuer/group identity, grant TTL.
2. **Unit policy tests:** allow/deny/approval theo bảng, priority rules và inheritance.
3. **Relationship graph tests:** ownership, consumer, team transfer, alias và cross-tenant.
4. **Integration tests:** IdP/SCIM, catalog/inventory, PDP/PEP, runner với sandbox resources.
5. **Negative security tests:** group spoofing, IDOR, direct API, forged approval, stale plan.
6. **Lifecycle tests:** joiner/mover/leaver, deprovision, JIT expiry, team transfer, resource retention.
7. **Failure-injection:** directory outage, cache invalidation miss, duplicate/late SCIM event, provider timeout.
8. **End-to-end:** user qua portal/CLI xin resource, reviewer duyệt, runner apply; quyền được kiểm tra lại sau thay đổi ngữ cảnh.

Không thử xóa dữ liệu production thật để kiểm chứng permission. Dùng sandbox resource, test principals và policy fixtures có thể phục hồi.

### Kiểm thử bất biến qua property-based approach

Ngoài các case tĩnh, có thể kiểm tra những mệnh đề:

- Một user không có binding hợp lệ trên tenant B **không được** quản lý tài nguyên tenant B.
- Không có role/service ownership nào cho phép bypass legal hold.
- Khi một grant được revoke và không còn nguồn quyền nào khác, permission tương ứng phải mất hiệu lực trong cửa sổ cam kết.
- Việc đổi display name của group không làm quyền mất/đổi nếu group ID không đổi.
- Khi một người được chuyển team, role theo team cũ không áp dụng chỉ vì token cũ còn claim.
- User có quyền đọc catalog không có quyền đọc secret value trừ khi có entitlement riêng.
- Một shared resource không bị delete bởi consumer role nếu không có owner authorization theo policy.

Đây là **bất biến thiết kế**, cần hiện thực trong chính sách và kiểm thử theo hệ thống thật.

## 25. Developer experience: khám phá quyền mà không biết nội bộ IAM

Người dùng thường đặt câu hỏi rất thực tế: “Tôi được làm gì với service này?”, “Tại sao nút Create bị khóa?”, “Ai có quyền duyệt?” và “Tôi có cần ticket không?”.

### Trải nghiệm gợi ý trên trang service

> **invoice-api — Quyền của bạn**  
> Bạn có thể: xem dịch vụ, tạo preview, update compute staging theo quota.  
> Bạn cần phê duyệt để: tạo database production hoặc thay ingress security profile.  
> Bạn không có quyền: xóa storage production hoặc truy cập secrets.  
> **Nguồn quyền:** role environment-maintainer trên staging do team billing quản lý.  
> **Hành động:** Xem chính sách, yêu cầu quyền có scope hoặc liên hệ owner.

Nguồn quyền cần được trình bày đủ để người dùng hiểu, nhưng không nên tiết lộ chính sách nhạy cảm, membership của người khác hoặc sự tồn tại của resource không được phép xem.

### API hiệu lực quyền minh họa

~~~http
GET /v1/services/invoice-api/my-permissions?environment=staging

HTTP/1.1 200 OK
Content-Type: application/json

{
  "serviceRef": "service://billing/invoice-api",
  "environmentRef": "environment://billing/invoice-api/staging",
  "permissions": {
    "catalog.read": "allow",
    "environment.preview": "allow",
    "compute.update": "allow",
    "resource.delete.production-data": "deny"
  },
  "evaluatedAt": "2026-12-01T08:20:00Z",
  "policyVersion": "v3"
}
~~~

Đây là **ví dụ endpoint và response**, không phải API đang tồn tại. Một phép kiểm tra `my-permissions` giúp giao diện nhưng **không thay thế authorization khi mutation xảy ra**: thông tin có thể hết hạn ngay sau đó.

### Các lỗi nên có đường khắc phục

| Reason code | Thông điệp thích hợp |
|---|---|
| `ROLE_OR_SCOPE_MISSING` | “Bạn chưa có quyền cho tác vụ này trên môi trường đã chọn; gửi yêu cầu tới owner.” |
| `APPROVAL_REQUIRED` | “Hành động cần review; xem bản preview và gửi approval request.” |
| `IDENTITY_ATTRIBUTES_STALE` | “Chưa kiểm chứng được nhóm/quyền hiện tại; thử lại hoặc liên hệ hỗ trợ.” |
| `RESOURCE_NOT_ACCESSIBLE` | “Bạn không thể truy cập tài nguyên này trong phạm vi hiện tại.” |
| `POLICY_RETENTION_BLOCK` | “Dữ liệu chưa đủ điều kiện thu hồi; xem chính sách và thời điểm đánh giá lại.” |
| `QUOTA_EXCEEDED` | “Yêu cầu vượt hạn mức; xem quota của team hoặc xin tăng qua workflow.” |

Không khuyến khích developer dùng cloud console trực tiếp để vượt qua role gate; cần cải thiện self-service access request và phân quyền đúng nhu cầu.

## 26. Đo chất lượng phân quyền và sức khỏe sản phẩm

Một cơ chế phân quyền tốt vừa hạn chế thao tác trái quyền vừa không tạo ma sát thừa cho developer.

| Chỉ số | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Time to authorized action** | Từ khi user có nhu cầu hợp lệ tới khi được phép thực hiện | Đo ma sát tự phục vụ |
| **Access request cycle time** | Thời gian từ request tới grant/deny có lý do | Tìm bottleneck owner/approval |
| **Authorization denial breakdown** | Tỷ lệ thiếu role, sai scope, policy block, stale attributes | Phân biệt lỗi UX và guardrail |
| **Privilege review coverage** | Tỷ lệ role bindings đặc quyền được review theo lịch | Giảm privilege creep |
| **Grant expiry/revocation latency** | Từ quyết định thu hồi đến khi PEP từ chối action | Đánh giá propagation/TTL |
| **Stale membership incidents** | Sự cố quyền cũ tồn tại sau group/team change | Cải thiện SCIM và cache |
| **Unowned resource/role binding count** | Grants hoặc tài nguyên thiếu owner hợp lệ | Cải thiện governance |
| **Self-approval attempts blocked** | Hành vi bị chặn theo SoD | Đánh giá enforcement và đào tạo |
| **Policy decision latency p50/p95** | Thời gian PDP/PEP trả kết quả | Tìm cache và directory bottleneck |
| **Effective-permission mismatch** | Chênh giữa policy kỳ vọng và runtime/cloud rights | Phát hiện confused deputy/mapping lỗi |
| **Break-glass grants by cause** | Số và lý do dùng quyền khẩn cấp | Tìm thiếu sót trong golden path |
| **Developer satisfaction** | Dễ hiểu quyền, denial và đường yêu cầu access | Chất lượng trải nghiệm nội bộ |

### Đọc số liệu đúng nghĩa

Tăng số quyết định Deny **không tự động là hệ thống kém**: có thể guardrail đã chặn một loạt yêu cầu nguy hiểm. Ngược lại, tỷ lệ Allow 100% có thể do mô hình quyền quá rộng. Phải kết hợp **security outcomes, quyền hiệu lực, số yêu cầu hợp lệ được hoàn thành, hỗ trợ và phản hồi người dùng**.

Ví dụ mục tiêu nội bộ có thể là “95% access requests hợp lệ vào staging được xử lý trong khoảng thời gian SLO đã công bố”. Mức thời gian cụ thể phải dựa trên quyền, owner, workflow và risk tier; không coi mọi yêu cầu production data delete như staging compute permission.

### Cảnh báo quan trọng

- User/group mới nhận role platform-wide privilege.
- Grant trực tiếp user không có owner hoặc không có hạn dùng.
- Access request được auto-approved trái separation-of-duties.
- Chênh lệch lớn giữa group membership directory và authorization cache.
- JIT role hết TTL nhưng quyền cloud tương ứng còn hiệu lực.
- Nhiều action Deny/Allow bất thường cùng principal hoặc resource.
- Sửa owner hàng loạt hoặc thay role definitions không qua review.
- Service đã archive nhưng role bindings hoặc automation grants còn hoạt động.

Giữ báo động theo mức rủi ro và bối cảnh; không đưa danh sách người dùng đặc quyền lên dashboard developer công khai.

## 27. Bài tập tình huống: người chuyển team, database dùng chung và approval đang chờ

Một công ty có các đối tượng:

- **Nhân viên:** user-73, trước đây thuộc directory group billing-developers; vừa chuyển sang analytics.
- **Team billing:** owner của `service://billing/invoice-api`.
- **Team data-platform:** owner của `database://shared/customer-profile`.
- **Role cũ:** `environment-maintainer` trên invoice-api/staging, được cấp qua group billing.
- **Request 1:** update compute staging, đã tạo plan nhưng chưa apply.
- **Request 2:** xin access read-only của invoice-api tới database dùng chung.
- **Request 3:** xóa object storage production của billing, cần data owner approval.
- **Automation:** CI workflow của invoice-api sử dụng workload federation tách khỏi user-73.

Directory đã cập nhật membership, nhưng portal session của user-73 vẫn active. Catalog chưa đồng bộ kịp thông tin team mới. Một manager đề xuất “tạm cho user-73 role platform-admin vì đang xử lý gấp”.

### Nhiệm vụ

1. Principal, directory group, team, role binding và target resource khác nhau thế nào?
2. Vì sao user-73 có thể vẫn đăng nhập SSO nhưng không còn quyền trên invoice-api?
3. Có thể dùng group claim của token cũ để áp dụng Request 1 không?
4. Request 2 cần kiểm tra owner của source service và owner của shared database ra sao?
5. Request 3 có được cho phép chỉ vì user từng là maintainer staging không?
6. Nếu Request 1 đã được duyệt trước khi user chuyển team, quyền/plan cần revalidate thế nào?
7. CI workflow có nhất thiết dừng theo tài khoản user-73 không?
8. Vì sao cấp role platform-admin rộng là lựa chọn nguy hiểm?
9. Nếu thực sự cần xử lý khẩn cấp, một JIT grant tối thiểu có điều kiện gì?
10. Cần audit trường nào để điều tra đầy đủ mà không lưu secrets?
11. Developer portal nên thông báo denial và cách xin lại quyền như thế nào?
12. Những test nào chứng minh quyền cũ không còn hiệu lực, kể cả khi session/token chưa hết hạn?

### Hướng lời giải

**Danh tính và quyền:** SSO xác thực user-73 là một principal hợp lệ, nhưng directory/team membership quyết định role theo scope; khi user chuyển sang analytics, role từ billing group không còn là entitlement hợp lệ. High-risk actions phải kiểm tra dữ liệu quyền đủ mới, không áp dụng claim cũ vô hạn.

**Request 1:** Plan compute staging có thể vẫn tồn tại, nhưng trước apply cần revalidate requester rights hoặc chuyển quyền xử lý sang owner được ủy quyền theo policy. Việc dùng một approval cũ sau thay đổi ngữ cảnh phải được xử lý theo policy cụ thể, không tự động giữ nguyên hoặc hủy tất cả nếu không có quy tắc.

**Request 2:** Một access binding read-only không chỉ phụ thuộc team billing. Nó cần authorization của source service để xin quyền và điều kiện/đồng ý từ data-platform đối với target shared database; mapping runtime principal và permission profile cần được xác minh.

**Request 3:** Role staging không kế thừa quyền xóa production. Dù có role resource-owner production, retention và data owner approval vẫn có thể chặn. User không được tự phê duyệt request nhạy cảm khi policy cấm.

**Automation:** CI workload identity độc lập với danh tính nhân viên; việc user-73 đổi team không tự dừng workload, nhưng quyền quản lý pipeline/repository của người đó và owner automation cần được đối soát.

**JIT:** Nếu có incident hợp lệ, cấp role hẹp trên một environment/action, thời hạn ngắn, approver độc lập, audit, MFA/step-up nếu yêu cầu và revocation khi hết hạn; không cấp cloud-admin toàn tổ chức để tránh ticket.

**Kiểm thử:** Sau membership change, backend API từ chối update không được ủy quyền ngay cả khi portal hiển thị nút cũ. Đồng thời kiểm tra cross-team shared resource, stale approval, group collision, SCIM outage và revoke của runner/automation quyền.

## 28. Checklist nghiệm thu cho ánh xạ user, group, role và resource

- [ ] Mỗi principal có stable internal identity từ issuer+subject hoặc nguồn xác thực được tin cậy.
- [ ] Directory group, platform team, role và role binding được phân biệt rõ và có nguồn thẩm quyền.
- [ ] Group IDs được namespaced theo tenant/issuer; không map quyền dựa duy nhất vào display name.
- [ ] Role definitions mô tả permission của sản phẩm, không phải raw cloud IAM admin mặc định.
- [ ] Role bindings luôn có subject, roleRef, scope, provenance và lifecycle.
- [ ] ResourceRefs có stable identity, owner và environment xác thực qua registry/inventory.
- [ ] Scope inheritance được mô tả rõ, không suy từ string prefix hoặc tên resource.
- [ ] RBAC, ABAC và ownership relations được kết hợp nhất quán cho từng action.
- [ ] Guardrails bắt buộc có thể chặn dù role cấp permission cơ bản.
- [ ] PEP bảo vệ tất cả mutation paths: portal, API, CLI, GitOps và operation runner.
- [ ] Service catalog metadata không được dùng như nguồn authorization duy nhất nếu client sửa được.
- [ ] Template không tự cấp role hoặc owner mà không xác minh team/namespace.
- [ ] Consumer của shared resource không mặc nhiên có quyền quản lý/xóa resource đó.
- [ ] Human request permission, automation execution permission và runtime access permission tách nhau.
- [ ] Cloud/provider credentials của runner ngắn hạn và đúng scope; developer không nhận admin IAM theo role IDP.
- [ ] Production/environment/data class được xét khi quyết định, không chỉ membership.
- [ ] Quy trình approve và execute có tách nhiệm vụ khi policy yêu cầu.
- [ ] JIT/emergency grants có owner, lý do, scope, TTL, alert, audit và revocation.
- [ ] SCIM/directory group changes được đồng bộ, có freshness/version và đường resync.
- [ ] Joiner/mover/leaver và transfer owner đánh giá lại role bindings và quyền hiệu lực.
- [ ] High-risk action không tiếp tục với membership stale/approval đã lỗi thời.
- [ ] API trả mã phân biệt Unauthenticated, Forbidden, ApprovalRequired và PolicyBlocked.
- [ ] Access request/recertification giúp developer xin quyền hẹp thay vì ticket admin.
- [ ] Policy definitions được version hóa, review và có regression/negative authorization tests.
- [ ] Audit ghi principal, action, resource, binding, policy, decision, operation và executor.
- [ ] Raw secrets, token, cloud IAM credentials và Terraform state không bị lộ qua catalog/denial logs.
- [ ] Kiểm thử bao quát group spoofing, IDOR, cross-tenant, stale membership, SoD và confused deputy.
- [ ] Có metrics về entitlement freshness, time-to-access, privilege review, revocation và DX.
- [ ] Owner platform công bố runbook khi directory hoặc PDP/PEP lỗi; không fail-open quyền đặc quyền.

### Kết luận

**Ánh xạ người dùng, nhóm và vai trò với tài nguyên nền tảng** là cơ chế chuyển danh tính tổ chức thành các quyền tự phục vụ **đúng người, đúng hành động, đúng service/environment/resource và đúng thời điểm**. SSO xác thực người dùng; directory cho biết membership; service catalog mô tả ownership; còn authorization engine phải kết hợp những tín hiệu đã được chứng thực với role bindings, phạm vi, điều kiện và chính sách bảo vệ.

Một Internal Developer Platform được vận hành như sản phẩm cần **role catalog dễ hiểu, scope chính xác, quyền theo quan hệ sở hữu, quy trình xin và thu hồi quyền, kiểm tra trước execution, tách danh tính người dùng khỏi runner/workload, audit và kiểm thử phủ định**. Khi đó developer có thể tự tạo dịch vụ, cấp tài nguyên và triển khai theo golden path mà không phải nhận đặc quyền cloud rộng hoặc phụ thuộc vào những ticket thủ công khó kiểm soát.
