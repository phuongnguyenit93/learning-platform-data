# Cấp quyền tối thiểu cho từng adapter và loại công việc

> **Chương:** Danh tính và quyền  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template, self-service API và các golden paths. Nền tảng tích hợp nhiều adapter tới cloud, Kubernetes, Terraform, database, network, secret store và CI/CD. Mỗi adapter thực hiện những loại công việc khác nhau, vì vậy quyền của nó phải được giới hạn theo đúng capability, operation và resource scope.

## 1. Bài toán: một adapter có quyền tạo database không có nghĩa nó được quyền xóa mọi database

Một IDP cung cấp capability `managed-database/production-standard`. Developer gửi yêu cầu tạo database cho `invoice-api/staging`. Platform API kiểm tra người yêu cầu, service ownership, quota và policy; sau đó một adapter database tạo instance, cấu hình backup và private connectivity.

Trong triển khai ban đầu, đội platform cấp cho adapter một cloud role có các quyền:

- Tạo, sửa và xóa mọi database trong account.
- Đọc mọi database secret và snapshot.
- Sửa IAM role và network policy.
- Liệt kê toàn bộ resource của nhiều team.
- Truy cập Terraform state của mọi workspace.

Adapter chỉ cần tạo một database staging, nhưng identity của nó có thể làm nhiều việc khác. Nếu adapter có bug, bị compromise hoặc nhận một operation sai target, blast radius rất lớn.

**Least privilege cho adapter** nghĩa là cấp đúng quyền cần để thực hiện đúng loại công việc đã được giao, trong đúng phạm vi tài nguyên và thời gian, với quyền đọc/ghi/execute được phân tách khi có thể.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân loại quyền theo adapter, capability, operation và loại side effect.
2. Xây permission matrix cho read, plan, apply, update, delete, state, secret và verification.
3. Tách danh tính/role cho từng adapter hoặc loại công việc có mức rủi ro khác nhau.
4. Cấp credential ngắn hạn theo operation và resource scope.
5. Thiết kế adapter contract để không nhận lệnh tùy ý hoặc quyền do client tự chọn.
6. Giới hạn quyền Terraform, Kubernetes, cloud API, database, network và secret adapters.
7. Đo effective permissions, phát hiện privilege creep và kiểm thử không có quyền dư.
8. Triển khai migration từ shared admin credential sang capability-scoped identities.

## 2. Vì sao một service account dùng chung là nguy hiểm?

Một service account chung thường được chọn vì đơn giản: mọi adapter đều đọc cùng secret, mọi worker dùng cùng cloud role và mọi operation chạy qua một queue. Cách làm này có ba vấn đề.

**Thứ nhất, quyền bị hợp nhất.** Adapter chỉ cần đọc trạng thái database có thể đồng thời được cấp quyền xóa database vì dùng chung identity với provisioner.

**Thứ hai, attribution bị mờ.** Provider audit chỉ thấy `platform-worker-role`, không phân biệt network adapter, database adapter hay cleanup job đã gọi API nào.

**Thứ ba, lỗi ở một adapter ảnh hưởng các capability khác.** Một template renderer bị compromise có thể dùng credential của database provisioner nếu cùng process hoặc secret mount.

| Thiết kế | Lợi ích | Rủi ro |
|---|---|---|
| Một admin identity cho mọi adapter | Ít cấu hình, dễ bắt đầu | Blast radius lớn, quyền khó audit |
| Một identity cho mỗi team | Tách tenant phần nào | Mỗi identity vẫn có thể quá rộng, role sprawl |
| Identity theo adapter/capability | Rõ trách nhiệm và quyền kỹ thuật | Cần quản lý mapping và lifecycle |
| Identity theo adapter + risk tier/operation | Scope hẹp, audit tốt | Cần broker, policy và vận hành tốt hơn |

Không nhất thiết tạo một role mới cho mọi request. Mục tiêu là tạo các **ranh giới quyền có ý nghĩa**: loại công việc, capability, tenant/environment và mức rủi ro.

## 3. Adapter là ranh giới thực thi, không chỉ là lớp chuyển tiếp API

Adapter chuyển một operation trong ngôn ngữ IDP sang lệnh của backend cụ thể. Ví dụ:

- Database adapter chuyển `database.provision.request` thành API tạo managed database.
- Network adapter chuyển capability private endpoint thành resource graph tương ứng.
- Kubernetes adapter tạo namespace-scoped resources.
- Terraform adapter chạy plan/apply trên workspace được platform quản lý.
- Secret adapter tạo secret reference hoặc access binding.
- Catalog adapter ghi observed state sau khi provider hoàn tất.

Adapter thường có credential backend hoặc quyền gọi một service khác. Vì vậy adapter là **security boundary**: phải xác thực caller nội bộ, kiểm tra operation scope, validate input và chỉ gọi backend actions đã được cho phép.

~~~mermaid
flowchart TD
    REQ["Developer / CI request"] --> API["Platform API: AuthN + AuthZ"]
    API --> OP["Trusted operation + policy decision"]
    OP --> ROUTER["Capability router"]
    ROUTER --> DB["Database adapter identity"]
    ROUTER --> NET["Network adapter identity"]
    ROUTER --> K8S["Kubernetes adapter identity"]
    ROUTER --> TF["Terraform adapter identity"]
    DB --> DBAPI["Managed database API"]
    NET --> NETAPI["Cloud network API"]
    K8S --> KAPI["Kubernetes API"]
    TF --> STATE["Scoped state backend"]
    TF --> CLOUD["Provider API"]
    DB --> AUDIT["Operation audit"]
    NET --> AUDIT
    K8S --> AUDIT
    TF --> AUDIT
~~~

Sơ đồ không bắt buộc mỗi adapter là một process riêng. Nếu nhiều adapter chạy chung process, cần cô lập credential và quyền theo operation đủ chặt; nếu runtime không thể tách secret/identity đáng tin cậy thì nên tách workload.

## 4. Mô hình quyền: principal – adapter – operation – resource – context

Một permission không nên chỉ có tên role như `database-admin`. Hãy đánh giá quyền trên một bộ thuộc tính:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Principal | Ai đang gọi? | `worker://platform/db-provisioner` |
| Adapter/capability | Thành phần làm loại việc nào? | Managed DB adapter |
| Operation | Hành động cụ thể là gì? | Create, configure backup |
| Resource | Đối tượng nào bị tác động? | invoice-api/staging/orders |
| Context | Điều kiện nào phải đúng? | Tenant billing, region approved |
| Delegation | Operation nào cho phép hành động? | op-271, grant-271 |
| Time | Quyền còn hiệu lực không? | Credential TTL 10 phút |
| Evidence | Kết quả nào được ghi nhận? | Provider operation ID, observed state |

**Quyền của adapter** và **quyền của operation** là hai lớp. Adapter có thể được phép xử lý database provisioning, nhưng chỉ được xử lý operation đã được claim và grant của nó chỉ cho phép tạo một database staging.

### Ví dụ quyết định

~~~text
principal = worker://platform/db-provisioner
capability = managed-database/production-standard
operation = database.create + database.configure-backup
target = database://billing/invoice-api/staging/orders
tenant = company/billing
grant = delegation://op-271
policy = db-provisioning/v5

decision = ALLOW_WITH_SCOPED_CREDENTIAL
~~~

Nếu cùng worker xin `database.delete` hoặc target đổi thành production account không nằm trong grant, decision phải là Deny hoặc yêu cầu workflow/approval mới.

## 5. Phân loại loại công việc trước khi cấp quyền

Một adapter thường thực hiện nhiều giai đoạn. Gộp mọi giai đoạn vào quyền admin khiến thao tác đọc và thao tác phá hủy có cùng blast radius.

| Operation class | Ví dụ | Side effect | Quyền nên tách |
|---|---|---|---|
| Discover/lookup | Resolve resource metadata | Đọc | Read metadata theo scope |
| Observe/verify | Poll provider status | Đọc | Observe đúng resource |
| Preview/plan | Terraform plan, cost estimate | Có thể đọc backend và tạo artifact | Plan/read-only provider scope |
| Provision/create | Tạo DB/bucket/namespace | Ghi | Create theo capability |
| Configure/update | Bật backup, private access | Ghi | Update field/action cụ thể |
| Bind/access grant | Gắn workload identity hoặc IAM binding | Thay quyền | Grant permission có kiểm soát |
| Rotate | Đổi credential/key | Thay credential | Rotate theo secret/resource scope |
| Delete/retire | Xóa resource hoặc hủy binding | Destructive | Delete riêng, retention/approval |
| State maintenance | Lock/unlock/import/reconcile | Tác động state/control plane | State-specific permission |
| Recovery/compensation | Khôi phục sau partial failure | Có thể destructive | Recovery authority riêng |

### Read không phải lúc nào cũng vô hại

Đọc raw Terraform state, secret value, database snapshot hoặc connection string có thể tiết lộ dữ liệu nhạy cảm. Cần phân biệt `catalog.read`, `resource.metadata.read`, `plan.read`, `state.read` và `secret.value.read`.

### Preview cũng cần giới hạn

Một lệnh plan có thể gọi provider read APIs, đọc state và sinh artifact chứa giá trị nhạy cảm. Cấp quyền preview không đồng nghĩa cho phép đọc mọi workspace hoặc tải raw state về máy người dùng.

## 6. Permission matrix làm nguồn thiết kế cho adapter

Trước khi tạo IAM role, hãy lập matrix cho capability và adapter. Matrix cần nói rõ adapter được phép gọi hành động nào, trên target nào và theo điều kiện gì.

| Adapter | Operation | Phạm vi | Không được làm |
|---|---|---|---|
| Database provisioner | Create/configure backup | DB capability, tenant/account được gán | Query dữ liệu ứng dụng, xóa DB tùy ý |
| Network provisioner | Create private endpoint/rule | Network segment được phép | Mở public ingress, sửa global route |
| Kubernetes adapter | Apply namespaced workload resources | Namespace/environment được gán | Cluster-admin, đọc secret namespace khác |
| Terraform runner | Plan/apply approved workspace | Workspace/module/backend mapping | Chọn tùy ý state path hoặc provider role |
| Secret binder | Tạo access binding/secret reference | Secret path và workload đã duyệt | Dump mọi secret value |
| Catalog updater | Ghi observed metadata | ResourceRef thuộc operation | Đổi owner/approval/status tùy ý |
| Cleanup worker | Retire resource đã eligible | Exact target set | Xóa shared dependency hoặc legal-hold data |
| Observer | Poll/list metadata | Read scope | Mutate resource hoặc IAM |

### Các câu hỏi khi hoàn thành matrix

- Có thể dùng quyền đọc riêng với quyền ghi không?
- Có operation nào cần role đặc biệt vì thay đổi IAM hoặc xóa dữ liệu không?
- Adapter có thể chọn account, namespace, workspace hoặc role từ input không?
- Credential có giới hạn tenant/environment/resource được không?
- Khi adapter bị compromise, nó có thể gọi adapter khác hoặc đọc secret của adapter khác không?
- Quyền nào có thể bị thu hồi ngay, quyền nào phụ thuộc TTL provider?

Matrix là đầu vào để tạo role/policy và test; **tên adapter không tự chứng minh quyền của adapter**.

## 7. Capability contract phải giới hạn input và backend actions

Một capability public cho developer mô tả kết quả họ được yêu cầu. Adapter contract xác định platform sẽ tạo kết quả đó bằng những bước kỹ thuật nào.

Ví dụ capability `object-storage/private-standard` có thể cho phép:

- Tạo bucket trong account/region do platform mapping.
- Bật encryption và versioning theo baseline.
- Block public access.
- Gắn access binding cho workload được xác minh.
- Xuất endpoint/secret reference phù hợp.

Nó không cho phép caller chọn provider account, tắt encryption, mở public access hoặc truyền IAM role tùy ý.

### Contract minh họa

~~~yaml
apiVersion: platform.example.org/v1
kind: Capability
metadata:
  name: object-storage-private-standard
spec:
  inputs:
    requestedName:
      type: string
      maxLength: 48
    retentionDays:
      type: integer
      minimum: 30
  target:
    accountRef: resolved-by-platform
    environmentRef: from-authorized-service
  requiredActions:
    - storage.create
    - storage.configure-encryption
    - storage.block-public-access
    - storage.enable-versioning
  forbiddenInputs:
    - providerRole
    - accountId
    - publicAccess
    - arbitraryPolicyDocument
  outputs:
    - resourceRef
    - endpoint
    - accessBindingRef
~~~

Đây là contract minh họa. Validation cần schema, semantic policy và adapter allowlist; JSON schema đơn thuần không thể chứng minh requester có quyền trên resource hoặc account đã resolve.

## 8. Adapter không được nhận arbitrary command hoặc raw provider identity

Một API nguy hiểm:

~~~json
{
  "adapter": "terraform",
  "command": "apply",
  "workspace": "production",
  "providerRole": "organization-admin",
  "arguments": ["-target=module.all"]
}
~~~

Caller đã chọn adapter, command, workspace, role và arguments. Nếu backend thực thi payload, API trở thành privileged command proxy.

Thiết kế tốt hơn:

- Caller yêu cầu một capability và logical target.
- Platform resolve adapter/backend từ capability registry.
- Planner tạo operation với implementation version và plan reference.
- Policy xác nhận allowed actions và resource graph.
- Worker được phép claim đúng capability/tenant.
- Credential broker chọn provider role từ cấu hình server-side.
- Adapter chỉ nhận operation reference và validated parameters.
- Không hỗ trợ raw shell, arbitrary Terraform flags, arbitrary Kubernetes manifest hoặc cloud role từ request trừ khi có một capability riêng đã được thiết kế/kiểm soát.

### Adapter dispatch

~~~text
dispatch(operation):
    principal = authenticateWorker()
    op = trustedOperationStore.load(operation.id)

    require(principal.canExecute(op.capability, op.tenant))
    require(op.phase == "Eligible")
    require(op.adapterRef == registry.adapterFor(op.capability))
    require(op.implementationVersion in approvedVersions(op.capability))

    grant = delegationStore.validate(op.delegationGrantRef, op)
    credential = broker.issueFor(operation=op, actor=principal)

    adapter = registry.resolve(op.adapterRef)
    return adapter.executeValidatedOperation(op, grant, credential)
~~~

Đây là pseudocode. Adapter mapping và version phải đến từ registry có thẩm quyền, không từ client input.

## 9. Identity isolation: một process hay nhiều process?

Có thể triển khai adapter dưới dạng thư viện trong một worker process hoặc tách thành workload độc lập. Quyết định này ảnh hưởng đến khả năng cô lập credential.

| Mô hình | Khi phù hợp | Kiểm soát cần có |
|---|---|---|
| Shared worker process | Adapter ít quyền, cùng trust/risk tier | Credential broker theo operation, không mount tất cả secrets |
| Separate adapter process | Adapter có quyền/backend khác nhau | Workload identity, network policy, service auth |
| Pool theo capability | Tác vụ chuyên biệt, scale độc lập | Claim scope, queue ACL, role riêng |
| Pool theo risk/tenant | Production/destructive hoặc tenant isolation cao | Account/project isolation, separate credentials |
| Ephemeral runner | IaC hoặc build cần sandbox | Short-lived identity, isolated filesystem, cleanup |

Nếu shared process có thể đọc tất cả credentials trong memory/environment, việc gắn tên adapter riêng không tạo security boundary thật. Khi adapter A bị xâm nhập, nó vẫn có thể lấy credential của B. Hãy cô lập runtime hoặc dùng broker phát credential đúng thời điểm và không cho process khác truy cập.

## 10. Chọn role theo server-side mapping, không theo input

Credential broker nên nhận operation reference và worker identity, sau đó resolve role từ mapping được quản lý:

~~~text
capability + environment + tenant + adapter
    -> approved execution profile
    -> provider account/project
    -> provider role
    -> allowed action/resource constraints
    -> session TTL
~~~

Không nhận role ARN, subscription ID, project ID hoặc namespace tùy ý từ developer. Nếu capability cho phép chọn region, platform phải validate region theo data residency và mapping tài khoản được phép.

### Mapping minh họa

| Capability | Environment | Adapter | Execution profile |
|---|---|---|---|
| Private storage standard | Staging | Storage adapter | storage-staging-limited |
| Private storage standard | Production | Storage adapter | storage-prod-reviewed |
| Managed DB standard | Staging | DB adapter | db-staging-provision |
| Managed DB standard | Production | DB adapter | db-prod-approved |
| Private endpoint | Production | Network adapter | network-prod-change |
| Namespaced workload | Staging | Kubernetes adapter | k8s-staging-namespace |

Tên profile là ví dụ. Profile production có thể cần approval và policy bổ sung; không nhất thiết có nhiều quyền API hơn nếu cùng capability nhưng khác target/risk.

### Fail closed khi không có mapping

Nếu registry không có execution profile cho capability/region/tenant, broker từ chối cấp credential và trả reason code có thể xử lý. Không fallback sang admin role để “giúp request chạy”.

## 11. Quyền theo từng giai đoạn: plan, apply, verify và delete

Một pipeline thường có bốn nhóm quyền:

1. **Plan:** đọc desired state và backend data cần thiết để tính diff.
2. **Apply:** thay đổi resource theo plan đã duyệt.
3. **Verify:** đọc actual state/health/access conditions.
4. **Delete/retire:** hủy resource, binding hoặc dependency theo lifecycle.

Không phải tất cả phải dùng cùng credential. Ví dụ observer chỉ cần quyền đọc trạng thái; apply worker có quyền create/update; cleanup worker có quyền delete trong phạm vi đã xác định. Nếu provider không cho tách action đủ tinh, dùng role/account/namespace boundary và PEP bổ sung.

### Plan và apply phải ràng buộc

- Desired revision và module/provider versions.
- Workspace/backend identity.
- Plan digest và resource targets.
- Policy decision/approval refs.
- State generation và lock conditions.
- Adapter implementation version.
- Allowed action set.

Plan mới khác digest cần re-evaluate/approval theo policy. Worker không được tạo một plan khác rồi dùng approval của plan cũ.

## 12. Cấp quyền đọc metadata khác quyền đọc state và secret

Một developer có thể xem catalog entry của database, nhưng không cần đọc raw state hoặc secret value. Adapter và người dùng đều cần permission granularity.

| Data class | Ví dụ | Quyền |
|---|---|---|
| Public catalog metadata | Tên capability, owner team hiển thị | catalog.read |
| Resource metadata | Endpoint, region, size, status | resource.metadata.read |
| Plan summary | Thay đổi create/update/delete đã redacted | plan.summary.read |
| Raw plan | Values nhạy cảm, diff chi tiết | plan.artifact.read |
| IaC state | Attributes, outputs, đôi khi secrets | state.read |
| Secret reference | Tên/path/version reference | secret.metadata.read |
| Secret value | Password, token, key | secret.value.read |
| Provider credential | Temporary cloud token | Chỉ adapter/broker cần thiết |

### Secret adapter nên bind thay vì dump

Nếu một workload cần database credential, platform có thể tạo secret reference/access binding và để workload identity resolve khi chạy. Adapter không cần trả password về portal hoặc ghi vào catalog.

### Logging và debugging

Không ghi raw environment, Authorization headers, state file, secret values hoặc provider credential vào log. Redaction phải được thực hiện ở adapter/client libraries, không phụ thuộc developer nhớ xóa dữ liệu sau debug.

## 13. Terraform/OpenTofu adapter: tách quyền state, plan và provider

Terraform runner thường có nhiều quyền cùng lúc: đọc module, đọc state, lock state, gọi provider, ghi state và lưu plan artifact. Không nên coi chúng là một quyền duy nhất.

### Permission domains

| Domain | Tác vụ | Giới hạn nên đặt |
|---|---|---|
| Source/module | Đọc module đã publish | Repository/version allowlist |
| Backend state | Read/write state | Workspace mapping cố định theo service/environment |
| State lock | Lock/unlock | Chỉ state backend tương ứng operation |
| Plan | Đọc state/provider metadata, tạo plan | Read-only provider role nếu khả thi |
| Apply | Thay đổi resource | Exact approved plan, provider role theo capability |
| Output | Đọc outputs cần cho catalog | Allowlist output, redact sensitive values |
| Import/move | Chuyển resource vào state | Migration workflow/role riêng |
| Destroy | Xóa resource | Destructive permission và approval riêng |

### Runner không được chọn state path

Không cho caller truyền `backendConfig` hoặc state path tùy ý. Platform resolve workspace từ trusted mapping:

~~~text
serviceRef + environmentRef + capability
    -> workspaceRef
    -> backend account/project
    -> state key
    -> adapter execution profile
~~~

Nếu worker dùng quyền đọc toàn bộ object storage backend, một lỗi path traversal hoặc arbitrary backend config có thể lộ state của team khác. Dùng bucket/container/workspace ACL, key prefixes có enforcement thật và role tách theo tenant/environment khi cần.

### Plan artifact và apply

Saved plan có thể chứa dữ liệu nhạy cảm. Giữ artifact trong store riêng, ACL cho planner/approver/runner, encryption, TTL và digest. Apply worker xác minh digest, workspace, state generation, module/provider lockfile và implementation version. Không nhận lệnh `terraform apply -auto-approve` từ caller.

### Tách destroy khỏi apply thông thường

Nếu provider role apply bao gồm quyền delete mọi resource, destructive operation vẫn có thể bị gọi qua bug trong module. Có thể dùng execution profile khác cho deletion, policy/approval riêng và provider deletion protection. Nếu backend không thể tách create/update/delete, cần thu hẹp account/workspace scope và thêm guardrails ở plan review.

## 14. Kubernetes adapter: RBAC theo namespace, resource kind và verb

Một Kubernetes controller thường chạy bằng ServiceAccount. Nếu cấp ClusterRole với `*` cho mọi API group/resource/verb, controller có thể trở thành đường leo thang đặc quyền.

### RBAC theo capability

| Capability | Resource/kind | Verb điển hình | Phạm vi |
|---|---|---|---|
| Workload basic | Deployments, Services | get/list/watch/create/update/patch | Namespace của service |
| Config delivery | ConfigMaps | get/create/update/patch | Namespace được gán |
| Secret binding | ExternalSecret/Secret reference CRD | create/update/get | Chỉ binding được duyệt |
| Ingress private | Ingress/Gateway API | create/update/get | Namespace, class được phép |
| Autoscaling | HPA | get/create/update | Workload cùng namespace |
| Network policy | NetworkPolicy | get/create/update | Namespace hoặc policy owner |
| Cluster administration | Nodes, CRDs, ClusterRoles | Thường không cấp cho app adapter | Platform admin workflow |

Bảng chỉ là điểm khởi đầu; verbs và resources phụ thuộc controller/API version và hành vi thực tế. Cần quan sát các API calls mà controller thật sự dùng, rồi giảm quyền trong test environment.

### Tránh confused deputy qua custom resources

Một custom resource có thể chứa `namespaceRef`, `secretRef`, `serviceAccountName` hoặc external account ID. Controller có quyền rộng không được tin các trường này tùy ý. Admission policy và controller validation phải kiểm tra target nằm trong ownership/scope của request.

### Namespace isolation không đủ nếu secret hoặc CRD cluster-scoped

Một controller có quyền đọc Secret mọi namespace vẫn có blast radius lớn dù chỉ tạo Deployment trong namespace team. ClusterRole, impersonate, bind, escalate, token request và secret access cần review riêng. Không cấp verb `bind`/`escalate` hoặc tạo ClusterRoleBinding nếu capability không yêu cầu.

### Workload identity

Pod runtime của ứng dụng có ServiceAccount/Workload Identity riêng. Provisioner ServiceAccount không được gắn vào app Deployment; app runtime không được kế thừa quyền controller.

## 15. Cloud resource adapter: IAM theo action và resource conditions

Cloud API thường có permission granularity khác nhau. Một adapter tạo object storage có thể cần các action tạo bucket, cấu hình encryption, public access block và access policy. Nhưng quyền quản lý IAM toàn account không nên được thêm chỉ để một lệnh provision chạy được.

### Thiết kế execution profile

- Tách account/project/subscription theo environment hoặc tenant nếu phù hợp.
- Role tạo resource chỉ có quyền với loại resource và naming/tag conditions được provider hỗ trợ.
- Role bind workload access tách khỏi role tạo bucket/DB.
- Role đọc trạng thái không có quyền mutate.
- Quyền thay organization policy hoặc IAM role definitions nằm trong admin workflow riêng.
- Session duration ngắn, trust policy chỉ nhận workload identity đã xác thực.
- Provider logs chứa session metadata/correlation ID nếu hỗ trợ.

### Ví dụ permission set

~~~text
storage-provisioner:
  allow:
    - create bucket in mapped staging account
    - configure encryption and versioning
    - block public access
    - read status of operation target
  deny or exclude:
    - list all organization secrets
    - change organization policy
    - create arbitrary IAM role
    - delete unrelated buckets
    - assume arbitrary provider role
~~~

Đây là mô tả logic, không phải policy document dùng trực tiếp cho cloud. Cần chuyển thành IAM statements theo provider, đánh giá resource-level support và explicit deny/organization guardrails khi có.

### Cẩn thận với quyền pass/attach role

Một role có quyền tạo compute và gắn role cho instance/pod có thể gián tiếp cấp quyền cao hơn chính nó. Quyền như `iam:PassRole` hoặc attach service account cần giới hạn tới đúng runtime role allowlist. Không cho adapter tự tạo role hoặc attach arbitrary admin role vào resource.

## 16. Database adapter: provision không đồng nghĩa đọc dữ liệu

Một database provisioner cần tạo instance/schema, cấu hình backup, private network, encryption, monitoring và có thể tạo database user hoặc workload binding. Nó không nhất thiết cần query nội dung bảng hoặc đọc mọi password.

### Tách các quyền

| Permission domain | Ví dụ quyền | Principal phù hợp |
|---|---|---|
| Instance lifecycle | Create/modify instance | DB provisioner |
| Backup configuration | Set retention/schedule | DB provisioner trong profile |
| Network binding | Attach private subnet/endpoint | DB/network adapters theo workflow |
| Database/schema bootstrap | Create schema/role giới hạn | Bootstrap adapter riêng |
| Runtime data access | Read/write schema | Application workload |
| Secret resolution | Lấy credential lúc runtime | Workload identity/secret broker |
| Data inspection | Query rows/snapshot | Data operator với approval riêng |
| Delete/restore | Destructive lifecycle/recovery | DB lifecycle/recovery role |

### Bootstrap identity có thời hạn

Nếu cần tạo schema/user, dùng bootstrap identity giới hạn database vừa tạo và thu hồi/rotate sau khi hoàn thành. Runtime application identity nhận quyền chỉ trên schema cần thiết. Provisioner không nên giữ password ứng dụng lâu dài.

### Restore và snapshot có rủi ro khác create

Restore từ snapshot có thể thay thế dữ liệu hiện tại hoặc làm lộ dữ liệu ở environment khác. Cần quyền restore riêng, xác minh source snapshot classification, destination tenant/region, retention và approval. Không coi restore là một biến thể vô hại của create.

## 17. Network adapter: quyền thay đổi đường đi dữ liệu cần scope chặt

Network adapter có thể tạo private endpoint, subnet attachment, security group/firewall rule, DNS record hoặc route. Quyền network quá rộng có thể mở đường truy cập cho toàn bộ workload.

| Operation | Phạm vi giới hạn | Guardrail |
|---|---|---|
| Private endpoint | Approved service/resource pair | Private DNS, approved target |
| Security group rule | Exact source/destination/port | Deny broad public CIDR nếu policy cấm |
| Ingress route | Namespace, gateway class, hostname | TLS, ownership, domain policy |
| Egress rule | Workload/namespace được gán | Egress allowlist |
| DNS record | Zone/hostname được cấp | Domain ownership, record type |
| Subnet allocation | Account/region/pool được quản lý | CIDR overlap, capacity |
| Global routing | Shared network | Platform/network admin approval |

### Không cho caller gửi raw policy document

Một request `allow all ingress from 0.0.0.0/0` có thể hợp lệ về schema nhưng trái guardrail. Adapter nên nhận high-level intent (private endpoint, service-to-service access) rồi sinh rule từ profile đã kiểm duyệt. Nếu hỗ trợ custom rule, phải có capability và policy riêng.

### Network changes cần xét cả source và destination

Một service owner có thể quản lý ingress của service mình, nhưng không có quyền mở firewall của shared database hoặc thay route global. Kiểm tra ownership của hai đầu kết nối, không chỉ caller service.

## 18. Secret adapter: quyền tạo binding khác quyền đọc secret value

Secret systems thường lưu credential có khả năng truy cập production. Một adapter có quyền đọc mọi secret có thể gây hậu quả lớn nếu bị compromise.

### Tách permission

- `secret.metadata.read`: xem path/version/owner metadata.
- `secret.reference.create`: tạo reference/binding cho workload đã xác minh.
- `secret.value.read`: resolve value trong runtime context.
- `secret.rotate`: đổi version/credential theo workflow.
- `secret.delete`: xóa/retire secret với retention controls.
- `secret.policy.update`: thay ACL/rotation policy, quyền rất nhạy cảm.

### Mô hình ưu tiên

Platform lưu `secretRef` và access binding. Workload runtime dùng identity của nó để resolve secret khi cần. Portal và catalog chỉ nhận metadata/reference được phép. Adapter binding không dump secret value vào operation output hoặc log.

### Rotation

Credential rotation có thể yêu cầu phối hợp consumer, overlap version và verification. Adapter rotate cần quyền ghi version mới và update binding trong scope, nhưng không nhất thiết đọc/export mọi secret. Nếu cần bootstrap, dùng temporary secret access và thu hồi sau workflow.

## 19. Catalog và observer adapters: quyền đọc/ghi có ranh giới

Catalog là nguồn discovery và ownership metadata, nhưng adapter cập nhật catalog không nên có quyền sửa mọi trường tùy ý.

### Tách metadata ownership

| Field class | Ai có thể ghi? | Ví dụ |
|---|---|---|
| Service ownership | Ownership workflow/controller | owner team, lifecycle owner |
| Desired capability | Request/template pipeline | requested profile |
| Provider reference | Adapter tương ứng | cloud resource ID, cluster object ref |
| Observed status | Observer/controller | Ready, Degraded, lastObservedAt |
| Approval evidence | Approval service | approvalRef, reviewer |
| Security policy status | Policy engine/reporting integration | policy evaluation result |
| User documentation | Service owner/docs workflow | runbook URL, description |

Một database adapter có thể ghi provider reference và observed DB status cho operation của nó, nhưng không được sửa `ownerTeam` hoặc ghi `approved=true`. Catalog API cần field-level authorization hoặc write API chuyên biệt.

### Observer read scope

Observer có thể cần list/get metadata để reconcile, nhưng không cần quyền delete hoặc đọc secret value. Nếu provider chỉ hỗ trợ list account-wide, hãy giới hạn account/role và lọc dữ liệu nhạy cảm ở service layer; đồng thời nhận diện rằng backend list scope vẫn rộng.

## 20. Credential broker và operation-bound grants

Broker không nên phát credential chỉ vì adapter yêu cầu role có tên hợp lệ. Nó cần xác minh worker, operation và delegation grant.

### Điều kiện phát credential

1. Workload identity của adapter được xác thực.
2. Adapter được phép xử lý capability/tenant tương ứng.
3. Operation tồn tại, Eligible/Claimed và generation đúng.
4. Target được resolve từ trusted inventory/operation store.
5. Action set của plan nằm trong execution profile.
6. Approval/guardrails đạt nếu policy yêu cầu.
7. Delegation grant chưa hết hạn/revoke và đúng actor/audience.
8. State/resource preconditions còn hợp lệ.
9. Credential profile được chọn server-side.
10. TTL và scope không vượt policy.

~~~text
issue(operationRef, adapterIdentity):
    op = operationStore.loadTrusted(operationRef)
    verifyWorkloadIdentity(adapterIdentity)
    require(adapterIdentity.supports(op.adapterRef, op.capabilityRef))
    require(adapterIdentity.tenantScope.contains(op.tenantRef))
    require(op.state in ["Eligible", "Claimed"])
    require(grantStore.validFor(op, adapterIdentity))
    require(policy.revalidate(op))
    profile = serverMapping.resolve(op.capabilityRef, op.environmentRef)
    require(profile.allowedActions.covers(op.plan.actions))
    return providerSTS.issue(profile.role, profile.scope, profile.ttl)
~~~

Pseudocode minh họa. Broker phải ghi issuance event và không trả credential vào client response hoặc queue. Nếu provider không hỗ trợ session scope đủ hẹp, chọn account/project/namespace isolation hoặc adapter pool riêng.

### Không fallback khi broker lỗi

Nếu broker hoặc policy engine unavailable, destructive/provisioning operation không được tự dùng global admin key. Có thể giữ operation ở WaitingForCredentials/Blocked, trả reason code và retry có kiểm soát.

## 21. Adapter-to-adapter calls: không chuyển quyền rộng qua service hop

Một operation có thể gọi database adapter, network adapter và secret binder theo thứ tự. Không nên để DB adapter có quyền gọi trực tiếp mọi adapter bằng shared admin token.

### Giao tiếp có kiểm soát

- Orchestrator tạo sub-operation hoặc dependency step có ID riêng.
- Mỗi adapter nhận operation ref và scope cần thiết.
- Service-to-service authentication xác định actor.
- Parent operation liên kết child operations; action/resource scope của child là tập con được phép.
- Adapter không được sửa parent intent/approval hoặc tự tạo child operation đặc quyền.
- Child operation có state, idempotency và audit riêng; tổng thể được reconcile.

~~~mermaid
flowchart TD
    P["Parent operation: provision private DB"] --> N["Network sub-operation"]
    P --> D["Database sub-operation"]
    P --> S["Secret binding sub-operation"]
    N --> NG["Network-scoped grant"]
    D --> DG["DB-scoped grant"]
    S --> SG["Secret-reference grant"]
    NG --> NA["Network adapter"]
    DG --> DA["Database adapter"]
    SG --> SA["Secret adapter"]
    NA --> V["Orchestrator verifies all conditions"]
    DA --> V
    SA --> V
~~~

Nếu network step thất bại, orchestrator không nên để database adapter tiếp tục public connectivity ngoài plan. Compensation hoặc retry phải dựa trên dependency graph và quyền riêng của từng child operation.

## 22. Khi provider không hỗ trợ quyền hẹp như mong muốn

Least privilege là mục tiêu thiết kế; thực tế IAM của provider có thể thiếu resource-level conditions hoặc gộp nhiều API actions vào một role.

### Các lớp bù trừ

1. **Account/project/subscription isolation:** tách môi trường hoặc tenant để role rộng trong account nhỏ hơn.
2. **Namespace/workspace partition:** tách state, cluster namespace, secret path và queue topic.
3. **Dedicated adapter pool:** worker chuyên biệt có network và credentials riêng.
4. **Broker enforcement:** chỉ phát credential sau khi operation/grant/plan được xác minh.
5. **Admission/provider policies:** organization policy, Kubernetes admission, resource policies, deletion protection.
6. **Input allowlist:** chỉ cho phép profile/parameters đã kiểm duyệt.
7. **Short TTL:** giới hạn thời gian sử dụng credential.
8. **Monitoring/reconciliation:** phát hiện API calls ngoài operation và drift.

### Nêu rõ residual risk

Nếu role có quyền xóa mọi bucket trong account, broker check target trong control plane không loại bỏ hoàn toàn rủi ro khi worker bị compromise. Account isolation hoặc provider-side restrictions mới giảm được blast radius ở lớp backend. Hãy ghi nhận giới hạn này trong threat model và risk acceptance, không gắn nhãn “least privilege” chỉ dựa trên tên role.

## 23. Threat model: quyền dư của adapter có thể bị khai thác thế nào?

Threat model nên xét cả lỗi vô tình và hành vi chủ động. Adapter có thể bị gọi sai, nhận operation giả, dùng dependency bị compromise hoặc có bug mapping khiến credential rộng hơn target.

| Rủi ro | Kịch bản | Kiểm soát |
|---|---|---|
| **Shared identity** | Adapter đọc credential của adapter khác | Workload/process isolation, broker theo actor |
| **Arbitrary command** | Caller gửi shell/Terraform flags/Kubernetes manifest | Capability contract, input allowlist |
| **Target substitution** | Đổi account, workspace, namespace hoặc resource ID | Trusted target resolution, immutable operation |
| **Role injection** | Request chọn provider role/admin account | Server-side execution profile mapping |
| **Privilege escalation** | Adapter tạo/attach IAM role rộng | Tách IAM administration, pass/attach allowlist |
| **State disclosure** | Runner đọc state của team khác | Workspace/backend ACL |
| **Secret exfiltration** | Adapter ghi secret vào output/log | Secret reference, redaction, egress controls |
| **Cross-adapter access** | Network adapter đọc DB credential | Separate identities and secret mounts |
| **Cross-tenant execution** | Worker pool claim operation tenant khác | Tenant-scoped claim and broker policy |
| **Queue replay** | Job cũ được gửi lại sau cancel | Generation, state machine, idempotency |
| **Plan substitution** | Apply plan khác với plan đã duyệt | Digest, module/version lock, target binding |
| **Overbroad list** | Observer list mọi resource và lộ metadata | Account partition, scoped read, response filtering |
| **Unsafe cleanup** | Cleanup worker xóa shared dependency | Dependency graph, owner/retention checks |
| **Credential persistence** | Runner giữ token sau job | Short TTL, sandbox cleanup, no shared home |
| **Provider permission drift** | Role được thêm quyền mới ngoài review | Effective-permission scan and alerts |
| **Adapter supply chain** | Plugin/library bị thay đổi có thể dùng credential | Signed artifacts, pinned versions, isolated runtime |

### Những câu hỏi cần trả lời trước khi phát hành adapter

- Nếu adapter bị compromise, nó có thể làm gì ngoài capability của nó?
- Có thể lấy credential từ environment, metadata endpoint, filesystem hoặc process memory không?
- Adapter có thể gọi provider trực tiếp mà bỏ qua operation store/broker không?
- Nó có thể sửa owner, approval, catalog status hoặc grant không?
- Nó có thể truy cập state/secret của tenant khác không?
- Role có quyền attach/pass một runtime identity mạnh hơn không?
- Provider logs có thể nối API call với operation ID không?

**Đừng chỉ kiểm tra adapter trả lỗi đúng.** Hãy kiểm tra quyền hiệu lực của identity và side effect mà provider thực sự nhận.

## 24. Kiểm thử adapter: negative cases và provider side effects

Mỗi adapter cần test contract riêng và test xuyên suốt operation. Dùng fake provider hoặc sandbox account để xác nhận hành vi; không thử quyền destructive trên production.

| Case | Adapter | Thử nghiệm | Kết quả mong đợi |
|---|---|---|---|
| T01 | Database | Worker DB tạo resource ở tenant khác | Broker/adapter deny, không provider call |
| T02 | Database | Provisioner thử query application rows | Permission denied |
| T03 | Database | Delete request thiếu destructive grant | Không gọi delete |
| T04 | Network | Request mở ingress public trái profile | Policy deny |
| T05 | Network | Rule nhắm shared subnet ngoài ownership | Deny target |
| T06 | Kubernetes | App adapter tạo ClusterRoleBinding | RBAC/admission deny |
| T07 | Kubernetes | Controller đọc Secret namespace khác | RBAC deny |
| T08 | Terraform | Caller chọn arbitrary state path | Adapter bỏ input hoặc reject |
| T09 | Terraform | Apply digest khác approval | Block trước provider apply |
| T10 | Terraform | Runner đọc workspace team khác | Backend ACL deny |
| T11 | Secret | Binder cố resolve secret value | Deny nếu chỉ có reference permission |
| T12 | Secret | Output/log chứa raw secret | Test redaction fail |
| T13 | Catalog | Adapter sửa owner/approvedBy | Field-level authorization deny |
| T14 | Observer | Adapter có quyền list nhưng gọi delete | Provider deny |
| T15 | Cleanup | Target còn shared consumer/legal hold | Không xóa |
| T16 | Broker | Broker unavailable | Không fallback global admin |
| T17 | Any adapter | Role/target đến từ request body | Chỉ server-side mapping được dùng |
| T18 | Any adapter | Duplicate queue delivery | Không lặp side effect |
| T19 | Any adapter | Credential hết hạn trong job | Reconcile, không retry mù |
| T20 | Any adapter | Adapter A gọi adapter B bằng identity của A | Service authorization deny |
| T21 | Any adapter | Worker identity bị revoke sau claim | Dừng ở checkpoint/deny grant mới |
| T22 | Any adapter | Provider role mới được thêm wildcard permission | Effective-permission regression test fail |

### Assertions quan trọng

Một test thành công cần chứng minh:

1. Caller không đủ quyền không tạo operation Eligible.
2. Broker không phát credential sai scope.
3. Adapter không thực hiện API call ngoài action set.
4. Provider spy/sandbox không có side effect trái phép.
5. Audit ghi actor, operation, target và decision.
6. Raw secret/token không xuất hiện trong logs, output hoặc queue.
7. Duplicate/replay và worker restart không gây resource trùng.

HTTP 403 là một tín hiệu, không phải bằng chứng đầy đủ. Nếu adapter đã gọi provider trước khi trả 403, test phải fail.

## 25. Review effective permissions và phát hiện privilege creep

Một role document có vẻ hẹp chưa chắc quyền hiệu lực hẹp. Quyền cuối cùng có thể được mở rộng bởi group membership, inherited policies, wildcard actions, resource policies, trust relationships, pass-role permissions hoặc permission boundaries cấu hình sai.

### Review quyền hiệu lực theo chu kỳ

- Lấy danh sách identity/role của từng adapter và loại công việc.
- Tổng hợp identity policy, resource policy, inherited/group policy và trust policy.
- Xác định actions thực sự cần từ provider API traces và adapter contract.
- So sánh allowed actions/resources với capability matrix.
- Kiểm tra quyền assume/pass/attach role và quyền đọc state/secret.
- Xác định quyền không sử dụng, wildcard hoặc resource scope rộng.
- Xác minh role session TTL và trust principal.
- Kiểm tra provider-side organization policy, admission policy và deny rules.
- Lưu review evidence, owner, exception, ngày hết hạn và người phê duyệt.

### Bốn lớp cần kiểm tra

| Lớp | Ví dụ | Câu hỏi |
|---|---|---|
| Identity policy | Role cho phép API actions | Có action wildcard hoặc resource wildcard không? |
| Trust policy | Ai được assume role | Principal/issuer/audience có quá rộng không? |
| Resource policy | Bucket/secret/queue policy | Resource có mở cho principal khác không? |
| Delegation path | PassRole, impersonate, token exchange | Adapter có thể lấy quyền mạnh hơn không? |

### Provider traces giúp tinh chỉnh nhưng không tự tạo policy an toàn

Quan sát API calls trong sandbox/staging giúp biết adapter thực sự cần những actions nào. Tuy nhiên, không tự động allow mọi action đã thấy: một code path lỗi hoặc test không đầy đủ có thể gọi API không cần thiết. Kết hợp trace với contract, threat model, negative tests và provider documentation.

### Privilege creep

Role thường rộng dần theo thời gian vì thêm capability, hotfix hoặc exception. Mỗi exception nên có owner, lý do, scope, TTL/review date và điều kiện loại bỏ. Không để quyền tạm thời trở thành permanent vì không ai nhớ thu hồi.

## 26. Lifecycle của adapter identity và role

Least privilege không dừng ở lúc tạo role. Identity cần owner, version, rotation, review và quy trình decommission.

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Reviewed: Capability and threat model
    Reviewed --> Active: Test effective permissions
    Active --> Restricted: Risk or drift detected
    Restricted --> Active: Remediation verified
    Active --> Rotating: Credential/issuer change
    Rotating --> Active: New identity validated
    Active --> Retiring: Adapter/capability deprecated
    Retiring --> Revoked: Jobs drained and resources migrated
    Revoked --> [*]
~~~

### Những thuộc tính quản trị cần có

| Thuộc tính | Mục đích |
|---|---|
| Identity owner/team | Ai chịu trách nhiệm role |
| Adapter/capability mapping | Role phục vụ công việc nào |
| Environment/tenant scope | Phạm vi resource |
| Policy version | Quy tắc quyền đã review |
| Created/last-used timestamps | Phát hiện identity bỏ quên |
| Credential TTL/rotation | Giảm rủi ro credential bị lộ |
| Review date/exception expiry | Ngăn quyền dư kéo dài |
| Break-glass path | Phục hồi có kiểm soát |
| Decommission procedure | Thu hồi không làm mất khả năng vận hành |

### Không xóa identity khi còn operation đang chạy

Trước khi revoke/decommission, xác định pending jobs, active leases, state access, resource ownership và recovery path. Dừng nhận operation mới, drain queue, hoàn tất hoặc chuyển job có owner, rotate sang identity mới, verify backend access rồi mới revoke identity cũ.


## 27. Break-glass và recovery không được dùng role thường ngày

Có lúc adapter không thể hoàn thành recovery bằng quyền bình thường, ví dụ state backend bị khóa hoặc resource ở trạng thái partial. Break-glass cần tách khỏi identity provisioner hàng ngày.

Một emergency grant nên có:

- Incident/ticket reference và lý do cụ thể.
- Operator principal đã xác thực, step-up nếu cần.
- Target state/resource và allowed actions rõ.
- Independent approval/dual control theo risk tier.
- TTL ngắn và cảnh báo khi sử dụng.
- Audit mọi lệnh, credential session và provider outcome.
- Post-incident review, revoke grant và reconcile state.

### Ví dụ

~~~yaml
apiVersion: platform.example.org/v1
kind: AdapterRecoveryGrant
metadata:
  grantId: recovery://INC-271/terraform-state
spec:
  adapterRef: adapter://terraform-recovery
  incidentRef: incident://INC-271
  targetRef: workspace://billing/invoice-api/staging
  allowedActions:
    - state.inspect
    - state.unlock
    - operation.reconcile
  requestedBy: user://org/oncall-12
  approvedBy: user://org/incident-manager-3
  expiresAt: "2026-12-01T18:30:00Z"
status:
  phase: Approved
~~~

Đây là ví dụ contract. Principal và approval phải được xác minh từ hệ thống đáng tin, không lấy từ YAML do requester tự gửi. Một quyền state unlock không mặc nhiên cho phép destroy database.

## 28. Tình huống xuyên suốt: cấp database qua nhiều adapter

Một developer yêu cầu database private cho `invoice-api/staging`. Workflow gồm network adapter tạo private endpoint, database adapter tạo instance, secret binder tạo runtime binding, observer xác minh trạng thái và catalog adapter cập nhật inventory.

### Quyền theo từng bước

| Bước | Adapter identity | Quyền tối thiểu theo mục đích |
|---|---|---|
| Resolve target | Control-plane lookup | Đọc ownership/capability metadata |
| Plan network | Network planner | Read network metadata và preview rule |
| Create endpoint | Network provisioner | Tạo endpoint trong subnet/region được map |
| Plan database | DB planner | Read provider metadata, estimate và plan |
| Create database | DB provisioner | Create instance theo profile |
| Configure backup | DB lifecycle adapter | Set backup/retention profile |
| Bind workload | Secret/access binder | Tạo access binding cho workload đã xác minh |
| Verify | Observer | Read status, encryption, private connectivity |
| Update catalog | Catalog writer | Ghi providerRef và observed conditions của operation |

Không adapter nào cần global admin hoặc quyền đọc application data. Network adapter không cần database password; DB adapter không cần sửa global routes; catalog writer không cần cloud delete.

### Xử lý lỗi một phần

Giả sử database tạo thành công nhưng network endpoint thất bại. Orchestrator chuyển operation sang RecoveryRequired/WaitingDependency. Nó không tự cấp thêm quyền public network để “cho chạy được”. Có thể retry network step sau khi sửa quota/config; nếu phải rollback database, destructive policy và owner vẫn được áp dụng.

### Kết quả Ready

Chỉ khi observer xác minh database private, encryption, backup, network binding và workload access binding theo contract thì catalog mới được cập nhật Ready. HTTP 202 hoặc provider create success chưa đủ.

## 29. Đo chất lượng quyền adapter và trải nghiệm developer

| Chỉ số | Ý nghĩa | Hướng hành động |
|---|---|---|
| **Effective permission width** | Số action/resource mà role thực sự có thể tác động | Thu hẹp wildcard và account scope |
| **Unused permission ratio** | Quyền được cấp nhưng không thấy dùng trong chu kỳ | Review trước khi thu hồi; kiểm tra hidden paths |
| **Cross-adapter access attempts** | Adapter thử truy cập capability/secret của adapter khác | Cải thiện isolation |
| **Broker denial rate by reason** | Từ chối do role, scope, grant, policy hoặc TTL | Sửa mapping hoặc giữ guardrail đúng |
| **Credential TTL distribution** | Thời hạn provider credentials | Giảm long-lived sessions |
| **Role drift findings** | Policy thực tế khác reviewed baseline | Remediate và audit |
| **Privilege exception age** | Tuổi của quyền ngoại lệ | Thu hồi hoặc tái phê duyệt |
| **Provider side effects outside operations** | API calls không nối với operation hợp lệ | Điều tra security incident |
| **Adapter failure/recovery time** | Thời gian xử lý lỗi và partial operations | Cải thiện idempotency/runbook |
| **Ready verification latency** | Từ apply tới observed Ready | Tối ưu observer/adapter |
| **Authorized self-service completion** | Tỷ lệ request hợp lệ hoàn thành golden path | Giảm ma sát không cần thiết |
| **Permission-related support tickets** | Ticket vì adapter thiếu quyền/quyền sai | Cải thiện contract/docs |
| **Developer time to provision** | Thời gian từ request tới resource usable | Tối ưu workflow và dependency |

### Cách đọc số liệu

Unused permission ratio thấp không tự chứng minh role an toàn: có thể một quyền hiếm dùng nhưng rất nguy hiểm như delete hoặc pass-role. Effective permission width và review theo action/resource risk quan trọng hơn một con số tổng hợp.

Một broker denial tăng có thể là tín hiệu tốt nếu chặn request sai scope; cần phân tích reason code và tỷ lệ false positive. Đừng tối ưu bằng cách mở rộng role chỉ để giảm số lần retry.

## 30. Checklist nghiệm thu: adapter chỉ có quyền cần cho công việc

- [ ] Mỗi adapter có owner, capability mapping và trust boundary được tài liệu hóa.
- [ ] Permission matrix phân biệt read, plan, create, update, bind, rotate, delete, state và recovery.
- [ ] Principal, adapter, operation, resource, tenant, environment và context được xác định rõ.
- [ ] Không dùng một shared admin identity làm mặc định cho mọi adapter.
- [ ] Shared process không thể đọc credential của adapter khác; nếu không cô lập được thì tách workload.
- [ ] Adapter không nhận arbitrary shell, Terraform flags, manifest, provider role hoặc account từ client.
- [ ] Capability contract allowlist input, action và output; target được resolve server-side.
- [ ] Credential broker xác minh worker identity, operation, grant, plan, target, policy và TTL.
- [ ] Execution profile được chọn từ server-side mapping theo capability/environment/tenant.
- [ ] Broker lỗi thì fail closed, không fallback global admin.
- [ ] Terraform state/workspace, plan artifact, provider role và destroy quyền được review riêng.
- [ ] Kubernetes RBAC giới hạn resource kinds, verbs, namespaces; tránh cluster-admin và secret access dư.
- [ ] Cloud IAM kiểm tra trust policy, resource conditions, pass/attach role và effective permissions.
- [ ] Database provisioner không mặc nhiên có quyền query dữ liệu ứng dụng hoặc đọc mọi password.
- [ ] Network adapter không nhận raw firewall policy tùy ý và kiểm tra source/destination ownership.
- [ ] Secret binder ưu tiên reference/access binding; tách metadata, value, rotate và delete.
- [ ] Catalog adapter chỉ ghi field thuộc operation/authority của nó.
- [ ] Observer có read-only scope phù hợp và không có mutation quyền.
- [ ] Adapter-to-adapter calls dùng service authentication và child operation/grant giới hạn.
- [ ] Shared resources kiểm tra target owner, consumer và dependency graph.
- [ ] Provider không hỗ trợ resource-level scope được bù bằng account/project/namespace isolation.
- [ ] Role có owner, review date, rotation, exception expiry và decommission procedure.
- [ ] Pending operations được drain/reconcile trước khi revoke identity cũ.
- [ ] Break-glass/recovery role tách khỏi normal adapter identity, có incident, approval, TTL và audit.
- [ ] Tests kiểm tra wrong tenant, arbitrary target, role injection, state access, secret leakage và replay.
- [ ] Tests xác nhận không có provider side effect khi authorization/broker/plan fail.
- [ ] Effective permissions được review định kỳ và so với adapter contract.
- [ ] Provider API traces, IAM policies và role trust được đối chiếu để phát hiện privilege creep.
- [ ] Audit nối requester, operation, adapter identity, credential session, provider action và observed result.
- [ ] Metrics theo dõi quyền hiệu lực, role drift, credential TTL, exceptions và developer experience.

### Kết luận

**Cấp quyền tối thiểu cho từng adapter và loại công việc** giúp Internal Developer Platform giữ được trải nghiệm self-service mà không biến một worker hoặc plugin thành tài khoản quản trị toàn hệ thống. Quyền phải gắn với capability, operation, target, tenant/environment và thời gian; các công việc đọc, lập plan, apply, verify, cấp access, xóa và recovery cần được phân tách theo rủi ro thực tế.

Một thiết kế vững chắc có **permission matrix, adapter contract giới hạn input, workload identity riêng, server-side role mapping, credential broker, operation-bound grant, provider-side isolation, effective-permission review, negative tests và audit đầy đủ**. Khi một adapter chỉ có thể thực hiện đúng loại công việc đã được giao và không thể lấy quyền của adapter khác, nền tảng giảm blast radius mà vẫn cung cấp các lộ trình chuẩn nhanh, dễ hiểu và có thể vận hành.






