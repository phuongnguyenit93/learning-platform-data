# Tách tài nguyên, dữ liệu và quyền giữa các nhóm

## 1. Vì sao cách ly đa nhóm là một năng lực cốt lõi của IDP?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Khi chỉ có một nhóm thử nghiệm, nhiều thao tác có vẻ đơn giản: mọi người dùng cùng cluster, xem chung danh sách tài nguyên, sử dụng một CI runner và một service account quản trị. Khi IDP phục vụ hàng chục hoặc hàng trăm nhóm, thiết kế này trở thành nguồn rủi ro.

Ví dụ: developer của nhóm **checkout** tạo một PostgreSQL staging từ portal. Nhóm **fulfillment** cũng dùng IDP trên cùng Kubernetes cluster và cloud account. Các sai sót có thể xảy ra:

- Checkout nhìn thấy logs hoặc secret của fulfillment vì query API không lọc tenant.
- Một worker chạy bằng cloud admin credential có thể xóa database ngoài nhóm đã yêu cầu.
- Namespace Kubernetes được tách nhưng network policy không có, cho phép pod kết nối trực tiếp đến dịch vụ nội bộ của nhóm khác.
- Một CI job không tin cậy đọc được token triển khai production của nhóm khác.
- Các operation cùng dùng một hàng đợi; checkout chạy hàng nghìn preview làm fulfillment không deploy được.
- Terraform state của nhiều nhóm được lưu chung, khiến một module hoặc state lock ảnh hưởng nhiều resource.
- Service catalog liệt kê đúng owner, nhưng hành động xóa lại dựa vào ownerTeam do client tự nhập.
- Tài nguyên shared như message broker có một nhóm sở hữu, nhưng các nhóm tiêu thụ lại có quyền quản trị toàn cluster.

Vì vậy, trong chương **Chính sách đa nhóm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, câu hỏi không chỉ là “nhóm nào sở hữu dịch vụ?”, mà là **“một nhóm có thể đọc, sửa, làm nghẽn hoặc gây hại gì ngoài phạm vi được cấp?”**

Bài này tập trung vào ba loại tách biệt có liên quan nhưng không tương đương:

1. **Tách tài nguyên (resource isolation):** phạm vi compute, network, namespace, cloud account, IaC state, runner, quota và vòng đời của resource.
2. **Tách dữ liệu (data isolation):** phân vùng dữ liệu nghiệp vụ, catalog, operation, logs, secrets, object storage, cache và search index.
3. **Tách quyền (authorization/identity isolation):** ai có thể đọc, tạo, cập nhật, xóa, triển khai, duyệt hoặc vận hành resource trong tenant scope nào.

Mục đích là **ngăn truy cập trái quyền, giới hạn blast radius và giảm ảnh hưởng của noisy neighbor**, đồng thời giữ trải nghiệm tự phục vụ gọn và khả thi về chi phí.

> **Nguyên tắc:** Tên team, tenant ID, namespace, repository hay cloud account là **những lớp định danh và ranh giới khác nhau**. Không thể kết luận “đã cách ly” chỉ vì tài nguyên có một label tenant hoặc được đặt trong namespace riêng.

## 2. Bắt đầu bằng mục tiêu bảo vệ và mô hình đe dọa

Trước khi chọn Kubernetes cluster riêng hay database schema riêng, hãy xác định **tài sản, actor, khả năng bị lạm dụng và hậu quả**.

### 2.1. Những tài sản cần bảo vệ

| Tài sản | Ví dụ | Rủi ro khi vượt ranh giới |
| --- | --- | --- |
| Resource hạ tầng | DB, VPC, node pool, object bucket | Xóa/sửa ngoài quyền, tăng chi phí, downtime |
| Dữ liệu ứng dụng | Hồ sơ khách hàng, đơn hàng, giao dịch | Rò rỉ hoặc sửa dữ liệu giữa sản phẩm |
| Metadata IDP | Service owners, repo, dependency, resource IDs | Lộ topology nội bộ và thông tin tổ chức |
| Operation history | Ai tạo/xóa gì, approvals, partial outputs | Lộ activity, tái chạy job sai owner |
| Secrets và credentials | API key, workload token, DB password | Chiếm quyền resource của nhóm khác |
| CI/CD và IaC | Artifacts, deployment config, state | Supply-chain compromise, triển khai nhầm |
| Network và API | Service endpoints, management plane | Truy cập chéo, lateral movement |
| Năng lực dùng chung | Queue, workers, provider quota, registry | Noisy neighbor làm nhóm khác không hoạt động |
| Audit và billing | Approval, cost center, usage attribution | Không điều tra được và phân bổ sai chi phí |

### 2.2. Các actor trong threat model

- **Developer hợp lệ của một nhóm:** có thể vô tình hoặc cố ý gửi tenantId khác, gọi API trực tiếp thay vì portal.
- **CI bot/service account:** chạy tự động, có thể bị lạm dụng qua repository hoặc pull request không tin cậy.
- **IDP workflow worker:** có quyền kỹ thuật cao hơn developer để cấp tài nguyên nhưng phải hành động đúng scope.
- **Tenant admin:** quản lý một product/team nhưng không được tự nâng quyền cấp tổ chức.
- **Platform operator/SRE:** có thể hỗ trợ nhiều nhóm nhưng phải theo explicit grants và audit.
- **Provider/controller:** cloud API, Kubernetes, GitOps, IaC có mô hình IAM riêng.
- **External dependency:** dịch vụ SaaS/webhook có thể lỗi, gửi dữ liệu stale hoặc bị giả mạo.

Một trust boundary quan trọng là **điểm người dùng nhập tenantId, teamId, resourceId hoặc environment**. Các giá trị này chỉ là lựa chọn target; backend phải **xác thực quyền dựa vào nguồn có thẩm quyền**, không tin rằng client gửi đúng scope.

### 2.3. Ba trục bảo vệ

**Confidentiality:** người không có quyền không xem được dữ liệu của nhóm khác, kể cả qua search snippets, logs, metrics hay lỗi chi tiết.

**Integrity:** một request hoặc workflow của tenant A không thể sửa/xóa resource của tenant B; policy/quota và lifecycle không bị thay đổi ngoài quyền.

**Availability:** lỗi hoặc tải lớn của A không được chiếm hết tài nguyên khiến B ngừng hoạt động ngoài mức đã cam kết.

Ba trục có thể yêu cầu giải pháp khác nhau. Namespace RBAC có thể giúp integrity trên API Kubernetes, nhưng không tự ngăn A ăn hết cloud quota hoặc đọc thông tin qua một search index không lọc quyền.

## 3. Tenant context: điểm chung của mọi tầng

Một IDP đa nhóm cần một **tenant context đã được xác minh** đi xuyên từ API sang workflow, adapter và hệ quản trị tài nguyên.

### 3.1. Một mô hình context chuẩn hóa

~~~json
{
  "principal": {
    "id": "user-741",
    "kind": "human",
    "authenticatedBy": "company-identity"
  },
  "tenant": {
    "id": "tnt-checkout",
    "kind": "product",
    "organizationId": "org-retail"
  },
  "resource": {
    "logicalId": "tnt-checkout/checkout-api/staging/postgres",
    "ownerTeamId": "team-checkout-backend",
    "environment": "staging",
    "kind": "ManagedPostgres"
  },
  "action": "database.create",
  "contextVersion": "tenant-context-v3",
  "policyVersion": "tenant-guardrails-v7"
}
~~~

Đây là **ví dụ cấu trúc nội bộ**, không phải JWT hoặc API thực tế. Tenant ID nên là **định danh bền vững**, không gắn cứng vào tên hiển thị có thể đổi.

### 3.2. Cách tạo context đúng

1. Xác thực user hoặc workload bằng identity provider phù hợp.
2. Truy xuất membership, role grants và tổ chức/sản phẩm từ nguồn có thẩm quyền.
3. Nhận tenant/target do caller chọn **như yêu cầu**, không như chứng cứ quyền.
4. Kiểm tra quan hệ **principal → tenant → service/resource → action/environment**.
5. Áp policy, quota, approval và điều kiện bổ sung.
6. Ghi operation với **validated tenant context**, policy version và resource logical ID.
7. Khi worker chạy, dùng context đã lưu cùng cơ chế **recheck** thích hợp trước bước nhạy cảm.
8. Adapter phải kiểm tra tenant/account/resource binding trước khi gọi hệ đích.

### 3.3. Ngăn tenant context bị đánh tráo

Không cho client tùy ý sửa một header như X-Tenant-Id rồi dùng header đó làm bộ lọc database hoặc scope cloud credential. Nếu có header chọn tenant, nó cần được đối chiếu với token/ACL ở backend. Khi call giữa các service, identity và context cần được truyền **qua kênh đáng tin**, có audience, scope và chống giả mạo.

Nếu workflow nhận message từ queue có trường tenantId, queue message cũng **không tự nhiên đáng tin**. Worker nên tra operation đã được xác nhận từ source bền vững, kiểm tra trạng thái và binding, thay vì thực thi hoàn toàn theo payload sự kiện chưa kiểm chứng.

### 3.4. Phân biệt tenant của action và target resource

Một admin được grant quản lý hai product có thể gửi operation lên product checkout hoặc fulfillment. Vì vậy hệ thống không nên lấy “default tenant của user” làm scope của mọi request. Mỗi action phải xác định **tenant sở hữu target** và quyết định quyền theo đúng target ấy.

## 4. Bản đồ nhiều lớp của isolation

~~~mermaid
flowchart TB
    DevA["Developer team A"] --> API["IDP API + authenticated tenant context"]
    DevB["Developer team B"] --> API
    API --> Policy["Policy / AuthZ / quota reservation"]
    Policy --> Op["Operation store with tenant-scoped access"]
    Op --> Queues["Tenant-aware queue / scheduler"]
    Queues --> Workers["Workers with bounded provider identities"]
    Workers --> CloudA["Tenant A cloud account / resources"]
    Workers --> CloudB["Tenant B cloud account / resources"]
    Workers --> Cluster["Kubernetes cluster or cells"]
    subgraph Data["Data and secrets boundaries"]
        Dba["Tenant A data / secrets"]
        Dbb["Tenant B data / secrets"]
    end
    CloudA --> Dba
    CloudB --> Dbb
    Cluster --> NsA["Namespace A + RBAC + network/quotas"]
    Cluster --> NsB["Namespace B + RBAC + network/quotas"]
    NsA --> Dba
    NsB --> Dbb
    Audit["Audit, inventory, telemetry by verified tenant"] -.-> API
    Audit -.-> Workers
~~~

Sơ đồ chỉ minh họa phân lớp kiểm soát. Hai tenant có thể dùng chung cluster hoặc database nếu rủi ro cho phép và các cơ chế bảo vệ phù hợp. **Không phải cứ vẽ hai ô là hai failure domain độc lập**: chúng vẫn có thể dùng chung control plane, storage, cloud account quota hoặc credential.

### 4.1. Các tầng cần review

| Tầng | Kiểm soát trọng tâm | Sai sót tiêu biểu |
| --- | --- | --- |
| Portal/CLI/CI | Authenticated principal, không tin form | Ẩn nút nhưng backend vẫn cho phép |
| Self-service API | AuthZ tenant + target, schema, idempotency | IDOR qua operation/resource ID |
| Policy/quotas | Hierarchy, atomic reservation | Hai nhóm cùng vượt quota |
| Operation DB | Row/field security, audit | Truy vấn thiếu tenant filter |
| Queue/worker | Tenant scope, lease, fair scheduling | Worker xử lý job của tenant khác |
| IaC/cloud adapter | Account/workspace/IAM boundaries | Một token admin quản lý mọi tenant |
| Kubernetes/GitOps | RBAC, namespaces, admission, network policy | Namespace riêng nhưng pod truy cập chéo |
| Data stores | DB tenant partition/RLS, buckets, caches | Dữ liệu nhóm A xuất hiện trong B |
| Secrets | Paths, encryption, runtime identity | Token CI có thể đọc secret production |
| Observability/catalog | Field permissions, query scoping | Search và logs rò rỉ metadata |

## 5. Phân loại mức cô lập trước khi chọn công nghệ

Có thể sử dụng một thang cô lập từ **logic** đến **vật lý**.

| Cấp | Mô hình | Được gì? | Không tự có |
| --- | --- | --- | --- |
| L1 | Cùng hệ, tenantId trên bản ghi | Chi phí thấp; dễ chia sẻ | Phòng chống query bug, noisy neighbor |
| L2 | Policy + RBAC/ABAC + quota theo tenant | Quyền hành động và giới hạn nguồn lực | Data isolation ở DB/cluster nếu không thực thi |
| L3 | Namespace/schema/queue partition theo tenant | Thu hẹp phạm vi quản lý | Cluster/broker/DB chung vẫn là failure domain |
| L4 | Database, worker pool, cloud project hoặc account riêng | Tăng cô lập hiệu năng/quyền/billing | Shared IAM, DNS, control plane, rollout |
| L5 | Cluster/cell/region độc lập theo security tier | Giới hạn blast radius lớn | Lỗi global config, shared organization policy |
| L6 | Biên giới tổ chức/pháp lý riêng với governance chặt | Phù hợp yêu cầu đặc biệt | Chi phí/độ phức tạp cao, cross-boundary integration |

Đây là **khung so sánh nội bộ**, không phải chuẩn phân loại bắt buộc. Mức cao hơn không mặc nhiên “tốt hơn” nếu thiết kế IAM, dữ liệu và operation không đúng. Lựa chọn phải dựa trên:

- Độ nhạy dữ liệu và yêu cầu tuân thủ.
- Mức tự chủ, quy mô và đặc tính tải của các nhóm.
- Rủi ro xóa/sửa production, customer impact và legal boundary.
- Nhu cầu resource sharing.
- Chi phí vận hành, tốc độ onboarding và khả năng self-service.
- RTO/RPO, khả năng recovery và mục tiêu hạn chế blast radius.

Một IDP thực tế thường kết hợp nhiều mức: catalog đọc trên hạ tầng chung, staging namespace chia cluster, database production trong account riêng, và secret manager phân quyền theo workload.

## 6. Phân quyền hành động: RBAC, ABAC và quan hệ sở hữu

### 6.1. RBAC theo vai trò

Một tập vai trò cơ sở:

- **Viewer:** xem metadata và status được phép.
- **Developer:** tạo resource development/staging theo profile và quota.
- **Maintainer:** quản lý release/service cụ thể trong phạm vi.
- **Tenant administrator:** quản lý grants/quota nội bộ tenant dưới guardrail cấp trên.
- **Platform operator:** điều tra/vận hành các resource được phân công.
- **Approver:** phê duyệt action cụ thể, không tự động có quyền tạo hoặc đọc secrets.

**Role names chỉ là gợi ý.** Điều quan trọng là role phải gắn với **tenant, resource và action scope**, không phải global label áp cho mọi nơi.

### 6.2. ABAC và ReBAC bổ sung độ chính xác

**Attribute-Based Access Control (ABAC)** xét environment, profile, dữ liệu nhạy cảm, classification, expiry và approval. **Relationship-Based Access Control (ReBAC)** có thể diễn tả member-of-team, owns-service, operates-resource hoặc has-grant-to-tenant.

Ví dụ người dùng được tạo PostgreSQL staging khi:

- Là thành viên đã xác minh của team được grant vào tenant.
- Service target thuộc tenant được phép.
- Profile nằm trong allowlist của staging.
- Parent organization không cấm region/resource kind đó.
- Quota reservation còn chỗ.
- Không có deny hoặc incident freeze đang hiệu lực.

### 6.3. Quyết định chuẩn hóa

~~~json
{
  "input": {
    "principalId": "user-741",
    "tenantId": "tnt-checkout",
    "action": "database.create",
    "resourceId": "tnt-checkout/checkout-api/staging/postgres",
    "environment": "staging",
    "profile": "postgres-small"
  },
  "result": {
    "decision": "PERMIT",
    "policyVersion": "tenant-guardrails-v7",
    "reason": "OWNER_ROLE_PROFILE_ALLOWED",
    "obligations": ["RESERVE_QUOTA", "TAG_TENANT", "AUDIT_OPERATION"]
  }
}
~~~

Ví dụ trên không phải kết quả trực tiếp của policy engine nào. Trong triển khai thật, input subject/membership phải do backend xác minh, không nhận như một JSON tự khai từ browser.

### 6.4. Nơi áp policy

- **API ingress:** chống request trái tenant trước khi tạo operation.
- **Workflow step:** xác minh quyền/approval còn hợp lệ nếu job đợi lâu; kiểm tra resource bindings.
- **Adapter/provider IAM:** giới hạn kỹ thuật ngay tại cloud/Kubernetes/Git.
- **Read API:** kiểm tra quyền xem operation, resource links, logs và data.
- **Deletion:** kiểm tra retention, owner và destructive-action approval.

Một rule chỉ tồn tại trong portal frontend **không phải cơ chế bảo mật**. CI automation và CLI phải trải qua cùng ranh giới policy khi dùng self-service API.

## 7. Tránh confused deputy: worker có quyền cao không được làm hộ trái quyền

**Confused deputy** xảy ra khi thành phần có quyền cao bị một caller quyền thấp dẫn tới dùng quyền của nó trên đối tượng không được phép.

Ví dụ workflow worker có quyền tạo/xóa DB ở mọi cloud account. Caller từ tenant checkout gửi payload với externalResourceId của fulfillment; worker tin ID rồi xóa resource đó.

### 7.1. Các lớp kiểm soát

1. API xác minh quyền **actor → tenant → target**.
2. Operation lưu tenant context, resource logical ID và policy decision có integrity.
3. Worker truy xuất resource binding từ kho đáng tin, không nhận external ID tùy ý từ client như quyền xóa.
4. Provider adapter đối chiếu **account, region, owner, resource tags/binding**.
5. IAM role của worker giới hạn scope; production và staging nên tách biệt khi cần.
6. Action delete/change permission cần approval/retention rule và audit.
7. Nếu binding mâu thuẫn hoặc không xác minh được ownership, dừng an toàn để điều tra.

### 7.2. Ví dụ pseudocode kiểm tra trước khi delete

~~~ts
type DeleteRequest = {
  tenantId: string;
  logicalResourceId: string;
};

async function requestDelete(actor: VerifiedActor, input: DeleteRequest) {
  const resource = await resourceRegistry.get(input.logicalResourceId);

  if (!resource || resource.tenantId !== input.tenantId) {
    throw new NotFoundOrForbidden();
  }

  await policy.requirePermission(actor, "resource.delete", {
    tenantId: resource.tenantId,
    environment: resource.environment,
    resourceKind: resource.kind,
    dataClassification: resource.dataClassification
  });

  await deletionGuard.requireRetentionAndApproval(resource);

  return operationStore.createDeleteOperation({
    actorId: actor.id,
    tenantId: resource.tenantId,
    targetLogicalId: resource.logicalId,
    bindingVersion: resource.version
  });
}
~~~

Đây là **pseudocode**. Cần thêm transaction/concurrency guard để resource không đổi owner hoặc version ngay trước khi worker thực thi. Việc backend “không trả resource” không được xem là đủ nếu worker adapter vẫn có đường truy cập rộng không bị kiểm soát.

## 8. Cloud account/project và IAM isolation

### 8.1. Shared account và dedicated account

**Shared account:** nhiều tenant dùng chung project/account, phân quyền bằng IAM, tags và resource names. Tiết kiệm nhưng blast radius do quota, cấu hình hoặc credential chung có thể rộng.

**Dedicated account/project:** tenant hoặc environment có scope riêng, đơn giản hơn cho cloud quota, billing, audit và phân biệt IAM. Đổi lại phải quản lý số lượng account, network peering, baseline policy, cost và lifecycle.

Một chiến lược thực dụng:

- Development/staging không nhạy cảm có thể chia account với quota và role separation rõ.
- Production hoặc dữ liệu nhạy cảm có thể dùng account/project riêng theo product/organization.
- Accounts cần environment-specific permissions, tránh một automation principal có toàn quyền mọi tài khoản.
- Shared resources cấp tổ chức (network gateway, DNS, artifact registry) phải có owner và cross-account policy riêng.

### 8.2. IAM theo least privilege

Không nên triển khai một cloud administrator API key toàn quyền dưới tên IDP. Nên dùng workload identity/federation với credential ngắn hạn, scope theo:

- Provider account/project.
- Environment và resource type.
- Allowed regions.
- API actions create/read/update/delete cụ thể.
- Resource tags hoặc paths nếu IAM của provider hỗ trợ.
- Thời hạn và session attribution.

Adapter cấp DB staging không cần quyền xóa database production. GitOps controller trong một cluster không cần IAM của account khác nếu không có chức năng được phê duyệt.

### 8.3. Tagging và inventory

Mỗi resource nên có **tenant ID, service ID, environment, owner, cost center và operation ID** theo quy tắc provider/organization cho phép. Tags hỗ trợ inventory và chargeback nhưng **không phải bằng chứng quyền duy nhất** vì có thể bị sửa hoặc thiếu ở resource cũ.

Cần một **resource binding authority** ghi stable logical ID, provider account, external ID, owner và lifecycle. Khi tags và binding mâu thuẫn, dừng destructive actions để kiểm tra.

### 8.4. Cloud account là failure domain

Đặt tenant vào account riêng giúp hạn chế lỗi IAM/quota tại account đó, nhưng không loại bỏ sự cố dùng chung như global identity, DNS, organization policy hoặc cloud region. Cần đánh giá **common dependencies** thay vì khẳng định account-per-tenant bảo đảm hoàn toàn độc lập.

## 9. Kubernetes: namespace là một lớp, không phải lời hứa toàn bộ

### 9.1. Namespace isolation giải quyết gì?

Namespace có ích để phân chia:

- Kubernetes API resources trong scope.
- Role/RoleBinding và quyền đọc/sửa.
- ResourceQuota, LimitRange.
- NetworkPolicy nếu CNI hỗ trợ và đã bật thực thi.
- ServiceAccount và secret references.
- GitOps application ownership.
- Service discovery/name scoping.

Nhưng namespace **không phải một security boundary tuyệt đối** trong mọi cấu hình cluster. Các yếu tố còn lại gồm nodes, kernel, cluster-scoped resources, Admission Controller, API server, CSI/storage plugins, CNI, container runtime và privileged workloads.

### 9.2. RBAC ví dụ

~~~yaml
# Ví dụ minh họa Role chỉ cho phép đọc Deployment trong namespace.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-reader
  namespace: checkout-staging
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
~~~

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-deployment-reader
  namespace: checkout-staging
subjects:
  - kind: Group
    name: idp-checkout-readers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: deployment-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Đây là **ví dụ RBAC theo nhóm**. Nhóm idp-checkout-readers phải được map từ identity source đáng tin đến Kubernetes authn, và cần đánh giá cả ClusterRoleBindings khác có thể cấp quyền mạnh hơn. Một RoleBinding hạn chế **không thu hồi** quyền rộng đã được cấp ở nơi khác.

### 9.3. ResourceQuota/LimitRange

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: checkout-staging-quota
  namespace: checkout-staging
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "40"
~~~

Quota giúp giới hạn tổng yêu cầu resource nhưng cần kết hợp **LimitRange**, scheduling capacity, priority và monitoring. Nó không tự ngăn một ứng dụng dùng quá mức network/storage IOPS hoặc bão API vào external provider.

### 9.4. NetworkPolicy phải được thực thi và kiểm chứng

Một ví dụ policy chặn ingress/egress mặc định:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: checkout-staging
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Cần bổ sung **allow rules rõ ràng** cho DNS, ingress, egress đến dependencies, metrics và control endpoints cần thiết. Policy chỉ phát huy tác dụng khi CNI triển khai hỗ trợ thực thi NetworkPolicy; không thể chỉ apply YAML rồi coi mạng đã bị cô lập.

### 9.5. Privileged workload và control plane

- Chặn privileged containers, hostPath/hostNetwork không được phép, host namespace và các Linux capabilities không cần.
- Dùng Pod Security Admission hoặc policy engine phù hợp.
- Giới hạn service account tokens, image provenance và registry allowlist.
- Hạn chế tạo cluster-scoped resources, CRDs, webhooks và controller có quyền rộng.
- Cân nhắc node pools hoặc cluster riêng khi xử lý workloads không tin cậy hoặc yêu cầu isolation cao.
- Kiểm soát shared ingress, DNS, cert manager và storage classes.

Một tenant được phép chạy pod nhưng không nên có quyền sửa admission webhook ảnh hưởng toàn cluster.

## 10. GitOps và CI/CD: cô lập đường triển khai

GitOps và CI/CD có thể là đường nhanh nhất để tenant A tác động vào runtime của B nếu scopes không được thiết kế đúng.

### 10.1. GitOps ownership

Mỗi GitOps application/controller cần giới hạn:

- Repository/path/branch hoặc config source được phép.
- Kubernetes cluster và namespace đích.
- Resource kinds được quản lý.
- Service account/credentials để apply.
- Project/team ownership và approval trước khi merge.
- Những trường thuộc quyền quản lý của controller.

Một controller với quyền cluster-admin và một repository cho mọi tenant khiến một thay đổi cấu hình sai có blast radius rộng. Có thể dùng **project/tenant scoping**, namespace restrictions và phân tách controller/cluster khi cần. Không cho phép tenant chọn arbitrary target namespace hoặc cluster từ values file mà không được xét policy.

### 10.2. Pipeline/runner isolation

| Rủi ro | Kiểm soát |
| --- | --- |
| PR không tin cậy chạy trên runner có deploy token | Runner/trigger separation; token không cấp cho untrusted fork |
| Hai tenant dùng cùng workspace/cache | Ephemeral workspace, cache namespace/key và quyền filesystem |
| Artifact của A bị dùng cho B | Immutable digest, artifact provenance, release policy |
| CI job đọc secret nhiều environment | Secret scope theo repo/job/environment, workload identity |
| Pipeline gọi IaC sai account | Explicit target mapping, IAM condition, approval |
| Runner bị compromise có quyền production | Segregated runners/identities, short-lived credentials |
| Deploy trực tiếp tranh với GitOps | Một nguồn desired state/owner rõ, CD chỉ cập nhật nơi được duyệt |
| Shared build queue bị bão | Concurrency/rate limit và fair scheduling |

### 10.3. Source code không phải quyền triển khai

Một developer có thể có quyền push code trong repo nhưng không mặc nhiên được phép deploy production hoặc cấp database. CI/CD release gates và IDP policy cần **phân biệt quyền author, approve, deploy và administer**.

Nếu pipeline tự động deploy sau merge, repository protection, review và identity của pipeline phải được xem là một phần của authorization path.

## 11. IaC: state, workspace và module là biên giới bảo mật

**Infrastructure as Code (IaC)** quản lý nhiều tài nguyên bằng module, plan, apply và state. Nếu nhiều team dùng chung một state hoặc runner identity quá rộng, một kế hoạch thay đổi có thể ảnh hưởng resource ngoài scope.

### 11.1. Tách state đúng cách

Có thể phân vùng state theo **organization/product/environment/resource group** tùy ownership. Ví dụ:

| Scope | Ví dụ state/workspace | Ưu điểm | Lưu ý |
| --- | --- | --- | --- |
| Cấp platform/shared | core-network-prod | Quản trị infrastructure dùng chung | Cần approval và IAM mạnh |
| Product production | checkout-prod-db | Blast radius theo product | Số lượng state tăng |
| Product staging | checkout-staging | Hợp lý khi resource cùng vòng đời | Team cùng product có thể tranh lock |
| Service-specific | checkout-api-db | Giới hạn thay đổi theo service | Cần quản lý dependencies/cross-state outputs |
| Tenant sandbox | preview-checkout-* | Dễ cleanup theo TTL | Nhiều state nhỏ, chi phí vận hành |

Chỉ tách tên workspace **không bảo đảm** state backend, credentials và quyền apply đã được cô lập. State có thể chứa dữ liệu nhạy cảm: cần encryption, IAM, access audit, backup và kiểm soát outputs.

### 11.2. Plan trước apply, đặc biệt cho destructive changes

- Module/profile version được phê duyệt.
- State lock tránh apply tranh chấp.
- Plan diff được policy evaluation kiểm tra.
- Resource ownership và account/region scope rõ.
- Thay đổi có khả năng destroy/replace cần approval thích hợp.
- Run ID, state reference, external IDs gắn operation.
- Retry sau timeout phải đọc provider/state, không giả định chưa có side effect.

### 11.3. Shared module và common-mode failure

Một module chuẩn giúp golden path thống nhất, nhưng cập nhật lỗi có thể ảnh hưởng **mọi tenant** nếu tất cả gọi version trôi nổi. Nên pin module version vào operation, thử canary ở staging, kiểm tra plan và có rollback/version deprecation rõ.

## 12. Tách dữ liệu trong database: ba mô hình phổ biến

Ứng dụng nội bộ của IDP có thể lưu catalog metadata, operation records, resource bindings hoặc quota reservations trong cùng một database. Cần xác định **mức cách ly dữ liệu** riêng với việc dùng namespace/cloud account.

### 12.1. Shared database, shared schema và tenant_id

Mỗi bảng có tenant_id, backend áp tenant scoping ở mọi truy vấn; có thể dùng **Row-Level Security (RLS)** nếu database hỗ trợ.

**Ưu điểm:** vận hành đơn giản, tiết kiệm tài nguyên, migration tập trung, query cross-tenant được quản trị tương đối thuận.

**Rủi ro:** một query thiếu filter hoặc dùng role bypass RLS làm rò rỉ nhiều tenant; noisy neighbor cùng database; migration/backup ảnh hưởng tất cả; thiết kế unique keys và indexes phải theo tenant scope.

### 12.2. Shared database, schema per tenant

Mỗi tenant có schema riêng trong cùng DB instance.

**Ưu điểm:** tách namespace dữ liệu, một số quyền và migration riêng.

**Rủi ro:** quản lý số lượng schema/migration lớn; dùng sai search_path/connection có thể nhầm tenant; cùng DB server, memory/IO/backup; không được xem là security isolation đầy đủ nếu dùng chung privileged DB role.

### 12.3. Database per tenant

Mỗi tenant có DB/logical database riêng, có thể trong cùng server hoặc instance độc lập.

**Ưu điểm:** tách schema, migration/retention/backup và quyền truy cập rõ hơn; có thể scale/restore theo tenant nếu topology cho phép.

**Rủi ro:** chi phí kết nối, quản lý lifecycle/secrets, migration fleet-wide, điều phối query cross-tenant, số lượng DB lớn. Database khác nhau trên **cùng một server** vẫn chung failure domain compute/storage.

### 12.4. Ma trận chọn mô hình

| Tiêu chí | Shared schema + tenant_id | Schema per tenant | DB per tenant |
| --- | --- | --- | --- |
| Chi phí/độ phức tạp ban đầu | Thấp | Trung bình | Cao hơn |
| Tenant isolation ở schema | Logic/RLS | Tương đối rõ | Rõ hơn |
| Sai filter gây rò rỉ | Rủi ro lớn nếu thiếu enforcement | Rủi ro qua search_path/role | Rủi ro qua routing/credentials |
| Migration | Dễ tập trung | Theo schema | Theo DB fleet |
| Backup/restore tenant riêng | Khó hơn | Cần thiết kế | Có thể thuận lợi hơn |
| Noisy neighbor | Cao nếu không quota | Vẫn chung DB | Giảm nếu instance/resource độc lập |
| Cross-tenant analytics | Tương đối thuận | Cần liên kết | Cần ETL/analytics riêng |
| Khi phù hợp | Nhiều tenant nhỏ, guardrails tốt | Muốn separation logic theo tenant | Yêu cầu isolation cao hoặc vận hành riêng |

**Không có một mô hình mặc định phù hợp cho mọi dữ liệu.** Operation metadata có thể dùng shared schema/RLS, còn dữ liệu khách hàng production có thể thuộc các database khác với yêu cầu dữ liệu và quyền nghiêm ngặt hơn.

## 13. Ví dụ RLS với PostgreSQL: thêm tầng bảo vệ, không thay AuthZ

Ví dụ bảng operation sử dụng tenant_id:

~~~sql
-- SQL minh họa. Cần role/transaction/pool thiết kế đúng khi vận hành thực tế.
CREATE TABLE idp_operations (
    operation_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    action TEXT NOT NULL,
    target_resource_id TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_ops_tenant_created
    ON idp_operations (tenant_id, created_at DESC);

ALTER TABLE idp_operations ENABLE ROW LEVEL SECURITY;
ALTER TABLE idp_operations FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_select ON idp_operations
FOR SELECT
USING (tenant_id = current_setting('app.tenant_id', true));

CREATE POLICY tenant_insert ON idp_operations
FOR INSERT
WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

CREATE POLICY tenant_update ON idp_operations
FOR UPDATE
USING (tenant_id = current_setting('app.tenant_id', true))
WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

CREATE POLICY tenant_delete ON idp_operations
FOR DELETE
USING (tenant_id = current_setting('app.tenant_id', true));
~~~

### 13.1. Cách dùng context khi truy vấn

~~~sql
BEGIN;
-- Tenant value phải do backend xác minh trước, không lấy trực tiếp từ user input.
SELECT set_config('app.tenant_id', 'tnt-checkout', true);

SELECT operation_id, status
FROM idp_operations
ORDER BY created_at DESC
LIMIT 20;

COMMIT;
~~~

Trong PostgreSQL, tham số true ở set_config dùng **transaction-local setting**, hữu ích khi xử lý connection pooling. Tuy nhiên:

- Một app role có thể đặt được custom GUC; RLS như trên **không thay** AuthZ trong backend, vì chính backend phải xác minh tenant trước khi thiết lập context.
- Superuser, role có BYPASSRLS và một số đường đặc quyền có thể vượt RLS. Dùng **least-privilege DB role** cho application traffic.
- Với PgBouncer/pool, bảo đảm transaction-local context được đặt trong cùng transaction với query; không dựa vào session setting không được reset giữa tenants.
- Các policy SELECT/INSERT/UPDATE/DELETE cần được kiểm tra đầy đủ; tránh dùng cùng role cho migration/admin và serving API.
- Unique constraints, foreign keys, joins, materialized views và function security cần review để không xuất dữ liệu chéo.
- DB-wide operations/analytics phải đi qua identity/role được quản trị riêng và audit.

**Test bắt buộc:** đặt tenant A rồi thử đọc/sửa operation B qua API, qua queries có joins, pagination và bulk endpoints. Kỳ vọng không rò rỉ và không cập nhật được tài nguyên B.

### 13.2. Unique keys theo tenant

Đối với một tên service có thể lặp giữa tenants, uniqueness cần nằm trên (tenant_id, service_name) thay vì toàn cục. Tuy nhiên stable operation ID, resource logical ID và provider resource binding phải được thiết kế để **không va chạm** khi cùng tên được dùng ở account khác.

### 13.3. Tránh side-channel leakage

Ngay cả khi RLS chặn đọc rows, các endpoint có thể lộ sự tồn tại resource qua lỗi unique constraint, response timing hoặc tổng hợp count không lọc. Không phải mọi hệ cần che hoàn toàn existence, nhưng phải xác định **độ nhạy và policy** cho search, ID lookups và errors.

## 14. Ngoài database: object storage, search, cache và event bus

Một IDP có thể bảo vệ bảng SQL nhưng vẫn rò rỉ dữ liệu qua những kho phụ.

### 14.1. Object storage

- Bucket hoặc prefix theo tenant với quyền đọc/ghi được kiểm soát.
- Không suy ra quyền chỉ từ tên path người dùng yêu cầu.
- Signed URLs có expiry và scope nhỏ, không lưu dài trong catalog.
- Encryption/retention theo classification.
- Lifecycle cleanup dựa trên resource ownership, không quét xóa tùy ý toàn bucket.

### 14.2. Search index và service catalog

- Mỗi entity có tenantId/source ownership đã xác minh.
- Query API áp **row/field filtering**, kể cả autocomplete, facets, exports và snippets.
- Tách metadata có thể công bố với logs, external IDs và security policies nhạy cảm.
- Dữ liệu catalog là projection nên có freshness; không dùng cache stale để cho phép xóa production resource.
- Khi tenant chuyển owner hoặc bị archive, xử lý deindex/tombstones và retention.

### 14.3. Cache

**Cache key phải bao gồm tenant scope và những chiều phân quyền cần thiết**. Một cache key chỉ gồm serviceId hoặc path có thể trả response đã được lọc cho tenant A sang tenant B.

Ví dụ ý tưởng:

~~~text
Không an toàn:
  service:checkout-api:summary

Thận trọng hơn:
  service-summary:v3:tenant=tnt-checkout:service=checkout-api:visibility=viewer
~~~

**Không chỉ thêm tenantId là đủ** nếu nội dung còn thay đổi theo role, resource ACL, data classification hoặc permission revision. Có thể cache **raw non-sensitive canonical data** rồi lọc quyền khi trả, hoặc cache theo permission scope có invalidation rõ; chọn cách phù hợp.

### 14.4. Event bus và queue

- Event có tenantId và resource ID đã được ghi từ nguồn có thẩm quyền.
- Producer và consumer được quyền publish/subscribe theo topic/scope.
- Không để một tenant đọc dead-letter queue chứa payload của tenant khác.
- Dedup theo event ID/source version, tránh cross-tenant message replay.
- Schema registry, payload classification và retention rõ.
- Consumer không dùng tenantId trong message làm bằng chứng duy nhất để gọi provider.

## 15. Secrets và runtime identity: nơi dễ phá vỡ mọi ranh giới

Một secret có quyền quá rộng thường gây hậu quả lớn hơn thiếu filter trên catalog.

### 15.1. Các lớp secret

| Secret/identity | Dùng ở đâu | Cách tách |
| --- | --- | --- |
| User session token | Portal/CLI | Audience và expiry; không tái dùng để provision lâu |
| CI workload credential | Runner | Repo/job/environment binding |
| IDP worker identity | Workflow | Theo provider/account/action; short-lived |
| Cloud provider credential | Adapter | Role với resource scope tối thiểu |
| Kubernetes service account | Workload/controller | Namespace/cluster scope và bound token |
| DB runtime credentials | Application | Theo service/tenant/environment, rotation |
| Secret manager root/admin | Platform operation | Hạn chế mạnh, break-glass riêng |
| Webhook signing secret | Callback receiver | Theo integration và rotation |

### 15.2. Một service account dùng chung là common-mode risk

Nếu cùng token có quyền tạo DB staging, xóa DB production, sửa GitOps và đọc secrets cho mọi tenant, một compromise từ CI bot hoặc worker có thể lan rộng. Cần **split identities** theo chức năng và environment, giám sát token use, expiry và unexpected API calls.

### 15.3. Không lưu secret trong operation/catalog

Operation store và catalog chỉ nên lưu **secret reference**, không lưu DB password/API key trong workflow payload, build logs, query search index hoặc metrics. Service runtime lấy secret bằng **workload identity của chính nó**, không mượn quyền IDP provisioning worker.

### 15.4. Secret rotation và isolation

- Xác định owner và phạm vi của mỗi secret.
- Kiểm tra application readiness khi rotate.
- Có kế hoạch revoke khi developer rời team hoặc tenant bị suspend.
- Giữ độ trễ rotation/invalidation phù hợp yêu cầu.
- Không để secret manager outage tự động khiến toàn runtime mất quyền nếu có thể thiết kế cache/expiry an toàn và chính sách rõ.
- Không coi cached credential vô hạn là giải pháp availability.

## 16. Network isolation: không chỉ chặn Kubernetes API

Nếu các workload của team A và B nằm trong namespace khác nhau nhưng kết nối mạng tự do, một ứng dụng bị khai thác có thể gọi API hoặc database mà đáng lẽ không được phép.

### 16.1. Các lớp phòng vệ

- Kubernetes NetworkPolicy hoặc công cụ network policy CNI tương ứng.
- Service mesh authorization/mTLS khi phù hợp.
- VPC/subnet/security groups/firewalls theo environment và data classification.
- Private endpoints và hạn chế egress đến cloud management APIs.
- DNS policy, ingress routing, certificate và host ownership.
- Authentication/authorization ngay tại ứng dụng/API được gọi.
- Rate limit và L7 authorization với shared services.

**NetworkPolicy không thay AuthN/AuthZ của ứng dụng**. Một HTTP API dùng chung vẫn phải xác minh caller/tenant/permission ngay cả khi các pod ở private network.

### 16.2. Egress và SSRF

Nếu IDP cho phép người dùng cung cấp arbitrary URL cho webhook/registry/provider adapter, một tenant có thể lợi dụng worker quyền cao để gọi metadata endpoint hoặc endpoint nội bộ của tenant khác. Cần registry endpoint được cho phép, kiểm tra URL/redirect/DNS, giới hạn outbound egress và không gửi secret theo redirect tới host không tin cậy.

### 16.3. Kiểm thử mạng từ cả hai chiều

Không chỉ test rằng pod A gọi được service A. Còn phải chứng minh **A không gọi được B** tại những endpoints được coi là tách biệt, trong khi DNS, metrics, logging và các shared dependencies được phép vẫn hoạt động. Policy default deny mà không có allow rules đầy đủ có thể khiến golden path không thể deploy.

## 17. Operation, workflow và queue: bảo vệ dữ liệu lẫn khả năng phục vụ

IDP self-service API thường trả 202 với operation ID, sau đó workflow worker thực hiện create/update/delete ở cloud. Đây là nơi cần **tenant context được bảo toàn** cả về quyền và khả năng phục hồi.

### 17.1. Dữ liệu operation

Một operation cần lưu:

- Operation ID, tenant ID, actor, action và target logical resource ID.
- Verified owner/team/environment và policy/approval versions.
- Template version, resource profile, idempotency key scope.
- Quota reservation và resource binding version.
- Step state, attempts, checkpoints, external provider IDs.
- Error code, retryability, partial outputs và timestamps.
- Audit/correlation ID, không lưu secrets.

### 17.2. Một lỗi nghiêm trọng: IDOR qua operation ID

Giả sử GET /operations/op-123 chỉ cần biết ID và trả resource links. Developer tenant B đoán/nhặt được ID của tenant A rồi xem được database external ID và deployment logs.

**Giải pháp:** API đọc **operation thật để biết tenantId**, sau đó kiểm tra actor có quyền đọc nó và field nào được hiện. Không dùng ID “khó đoán” làm authorization. Tương tự với CANCEL, RESUME, RETRY và DELETE.

### 17.3. Workflow thực thi an toàn

~~~mermaid
sequenceDiagram
    actor User as Developer tenant A
    participant API as IDP API
    participant IAM as Identity / tenant policy
    participant Store as Operation + quota store
    participant Queue as Durable queue
    participant Worker as Tenant-scoped worker
    participant Provider as Scoped provider account
    participant Observe as Resource observer

    User->>API: Create DB in tenant A
    API->>IAM: Verify user and tenant ownership
    IAM-->>API: Permit + effective constraints
    API->>Store: Atomic quota reservation + operation
    Store-->>API: Operation ID
    API-->>User: 202 Accepted
    Store-->>Queue: Outbox event
    Queue->>Worker: Operation reference (may repeat)
    Worker->>Store: Load verified tenant/target + claim
    Worker->>Provider: Ensure by logical ID and scoped identity
    Provider-->>Worker: External ID or pending
    Worker->>Store: Checkpoint + binding
    Worker->>Observe: Verify resource state and owner
    Observe-->>Worker: Ready / degraded / unknown
    Worker->>Store: Update operation and quota lifecycle
    User->>API: GET operation status
    API->>IAM: Verify read permission on operation tenant
    IAM-->>API: Permit
    API-->>User: Authorized progress/result
~~~

### 17.4. Queue fairness và noisy neighbor

Một queue chung với worker pool vô hạn theo tenant có thể dẫn đến việc một nhóm chiếm mọi slot. Có thể áp:

- Per-tenant request rate limit.
- Per-tenant active operation cap.
- Weighted fair scheduling hoặc nhiều queues theo environment/tier.
- Worker concurrency cap theo provider/account.
- Queue age SLO theo tenant và class.
- Backpressure khi provider throttling.
- Reservation/TTL với cleanup không mất trạng thái.

Tách queue logic vẫn có thể chung broker/DB, nên cần đánh giá failure domain và capacity budgets.

## 18. Quota, chi phí và hạn chế tài nguyên chéo

### 18.1. Quota có thể nhiều cấp

Một organization có tổng quota, product tenant có quota con, team có quota nhỏ hơn. Khi tạo resource, cần **kiểm tra và giữ reservation nhất quán** ở các phạm vi liên quan.

~~~mermaid
flowchart TD
    Request["Create preview tenant A"] --> Auth["Verify actor, owner, environment"]
    Auth --> Org["Organization guardrails"]
    Org --> Product["Product tenant quota"]
    Product --> Team["Team quota + class limits"]
    Team --> Atomic["Atomic reservation / ledger"]
    Atomic -->|"Reserved"| Op["Persist operation + durable handoff"]
    Atomic -->|"Exceeded"| Deny["Quota exceeded + actionable reason"]
    Op --> Worker["Provision resource"]
    Worker --> Verified{"Ready / deleted / failed?"}
    Verified -->|"Ready"| Commit["Record active usage"]
    Verified -->|"Failed or cleanup"| Release["Reconcile reservation/usage"]
~~~

Ví dụ một tenant checkout có quota 10 preview, team backend tối đa 4, organization tối đa 40. **Một preview có thể chiếm một đơn vị ở mỗi scope** nhưng không bị đếm hai lần trong cùng scope chỉ vì có hai maintainers.

### 18.2. Reservation nguyên tử

Nếu có một slot cuối và hai request đồng thời, chỉ một request được reserve thành công. Dùng transaction/lock/compare-and-swap phù hợp. Nếu quota nằm ở nhiều hệ độc lập, cần một coordinator/escrow hoặc mô hình phân phối budget rõ ràng; hai HTTP calls tuần tự không tự tạo atomicity.

Nếu đã reserve quota nhưng operation commit thất bại, cần compensation hoặc TTL/reconciliation. Nếu đã tạo resource nhưng operation state thất lạc, không được giải phóng quota chỉ vì không thấy catalog entity; cần kiểm kê provider binding thực.

### 18.3. Cost attribution và quyền không phải một

Cost center của sản phẩm có thể trả chi phí resource chung, nhưng **quyền admin** vẫn thuộc owning tenant và nhóm vận hành được grant. Không lấy cost allocation làm bằng chứng sở hữu secret hoặc quyền xóa.

### 18.4. Cloud quota vs IDP quota

IDP có thể quản lý quota logic 10 database nhưng cloud account vẫn có quota 20 instance chung. Một tenant khác có thể tạo ngoài IDP nếu quyền provider không bị giới hạn, khiến cloud quota hết dù IDP ledger còn suất. Cần:

- Provider IAM kiểm soát đường tạo ngoài policy.
- Cloud inventory reconciliation.
- Giám sát capacity và quota thực.
- Chặn/giãn yêu cầu khi provider không đủ tài nguyên.
- Không tuyên bố 202 = resource Ready.

## 19. Shared resources: cho dùng chung có điều kiện mà không làm mất owner

Nền tảng cần tài nguyên chung như artifact registry, CI runners, Kafka cluster, ingress, DNS zone hoặc observability pipeline. **Tài nguyên shared không đồng nghĩa mọi tenant có quyền admin.**

### 19.1. Phân biệt owner, consumer và operator

Ví dụ Kafka cluster:

- Owning tenant: data-platform.
- Operating team: platform-streaming/SRE.
- Consumer tenants: checkout và fulfillment.
- Consumer grants: tạo topic theo prefix, quota, ACL và environment.
- Cost allocation: theo usage hoặc thỏa thuận ngân sách.
- Destructive actions: chỉ owning tenant/operator có quyền theo approval.

~~~yaml
# Mẫu contract chia sẻ resource, không phải Kubernetes CRD có sẵn.
resourceShare:
  resourceId: platform/kafka/staging
  owningTenantId: tnt-data-platform
  consumingTenantId: tnt-checkout
  allowedActions:
    - topic.create
    - topic.describe
    - topic.produce
  restrictions:
    topicPrefix: checkout-
    maxTopics: 15
    environment: staging
  approvedBy: platform-streaming-owner
  expiresAt: "2027-06-01T00:00:00Z"
~~~

### 19.2. Dependency không cấp quyền

Service checkout-api gọi fulfillment-api không chứng minh checkout được sửa deployment/secret/database của fulfillment. Service graph là thông tin **phụ thuộc kỹ thuật**; permission phải là **grant có scope được xác minh**.

### 19.3. Shared service phải ngăn tenant A gây hại B

- Tenant-aware API authentication.
- Logical quota và rate limit theo tenant.
- Data partition/ACL trong shared service.
- Isolation của naming/prefix và resource ownership.
- Audit caller + tenant + action.
- SLO và backpressure theo priority/capacity.
- Quy trình dùng chung và escalation khi một tenant vượt hạn mức.

Cần kiểm tra **shared-service failure domain**; một broker chung hỏng có thể ảnh hưởng mọi consumer dù tenant ACL hoàn hảo.

## 20. Audit, logs, metrics và traces: một mặt phẳng dữ liệu khác

Observability rất dễ bị bỏ quên trong tenant isolation vì đội platform xem logs/metrics là hạ tầng dùng chung. Nhưng logs có thể chứa endpoints, IDs, truy vấn, exception messages và đôi khi dữ liệu nghiệp vụ.

### 20.1. Log policy

- Mọi operation/action có correlation ID, validated tenant ID, service ID và environment.
- Không log raw access tokens, passwords, signed URLs, dữ liệu cá nhân không cần thiết.
- Redaction và retention theo classification.
- Query permissions theo tenant/resource, đặc biệt cho logs production.
- Lọc dữ liệu từ nguồn, không trả toàn bộ logs cho browser rồi ẩn bằng UI.
- Operator cross-tenant access phải có audit và reason.

### 20.2. Metrics/tracing

Có thể dùng tenantId **khi tập tenant hữu hạn và cardinality được quản lý**, nhưng tránh operationId, requestId hoặc externalResourceId làm metric labels có cardinality không giới hạn. Dùng trace/log để điều tra operation cụ thể.

Một dashboard “resource usage by tenant” cần kiểm tra:
- Người dùng có được xem chi phí/usage của nhóm khác không?
- Metrics có trễ hoặc sampling không?
- Query cross-tenant có được phân quyền?
- Data retention có khác theo loại environment không?

### 20.3. SLO isolation

| Chỉ số | Ý nghĩa |
| --- | --- |
| Cross-tenant authorization denials | Số request bị từ chối vì scope không hợp lệ |
| Confirmed cross-tenant access incidents | Vi phạm confidentiality/integrity thật |
| Tenant quota overrun | Bất biến quota có bị phá không |
| Tenant p95 submit-to-ready | Một nhóm có phải chờ lâu bất thường |
| Per-tenant queue oldest age | Noisy neighbor hoặc worker starvation |
| Shared provider 429 by tenant | Tải từ tenant nào làm provider throttling |
| Resource ownership completeness | Bao nhiêu resource chưa xác định tenant/owner |
| Secrets access anomalies | Principal đọc secret ngoài scope |
| Data read-model staleness | UI có báo dữ liệu nhầm/không mới |
| Tenant migration/cleanup backlog | Có resource mồ côi hoặc quyền cũ chưa thu hồi |

Đừng dùng số **403 tăng** làm bằng chứng duy nhất đã có tấn công: có thể policy rollout làm client cũ bị deny. Cần phân biệt denial hợp lệ, integration bug và sự cố bảo mật.

## 21. Vòng đời tài nguyên và xóa tenant: isolation phải tồn tại tới cuối

Khi tenant bị suspend, chuyển owner hoặc decommission, hệ thống không được chỉ xóa record catalog.

### 21.1. Suspend không đồng nghĩa destroy

Một tenant bị tạm dừng vì vượt quota hoặc đang điều tra bảo mật có thể:

- Không được tạo deployment/resource mới.
- Vẫn được đọc metadata và operation history theo policy.
- Runtime production vẫn chạy nếu không có quyết định dừng.
- Workflow đang thực thi cần pause/cancel/complete theo tình trạng side effect.
- Cleanup TTL cần tiếp tục hoặc chuyển sang operator path đã duyệt.
- Đường phục hồi quyền cần có approval/audit.

### 21.2. Decommission theo inventory

Trước khi xóa tenant, cần inventory:

1. Services, repositories, pipelines, deployments và environments.
2. Cloud account/project bindings, IaC states, provider resource IDs.
3. Database, bucket, backup, secret và network dependencies.
4. Shared resources do tenant sở hữu hoặc đang tiêu thụ.
5. Active operations, quota reservations, outstanding approvals.
6. Cost allocations, monitoring, alerts và on-call ownership.
7. Data retention và privacy/legal holds.
8. Cross-tenant grants và external credentials cần thu hồi.

**Không xóa tài nguyên có dữ liệu chỉ vì tenantId vắng mặt trong catalog**. Phải xác minh resource ownership và retention tại nguồn authoritative.

### 21.3. Chuyển tenant/ownership

Nếu checkout-api chuyển product tenant mới, các công việc không nhất thiết xảy ra đồng thời:

- Metadata và access grants chuyển owner.
- Git repo và CI/CD release permissions điều chỉnh.
- IaC state/cloud account/network/secret bindings có thể phải di chuyển.
- Provider billing/cost tags đổi.
- GitOps application scope đổi nếu cluster/namespace thay.
- Runtime data migration hoặc cutover có thể cần kế hoạch downtime.
- User/team membership được re-evaluate.
- Audit lịch sử tenant cũ vẫn cần truy vết đúng.

Thiết kế một **migration operation/state machine** với checkpoint và rollback/compensation. Không coi sửa mỗi field tenantId là đủ.

## 22. Failure modes và mức độ ảnh hưởng khi isolation không đầy đủ

| Lỗi | Ảnh hưởng | Cách phòng vệ |
| --- | --- | --- |
| Query API thiếu tenant filter | Lộ operation/catalog metadata tenant khác | Backend AuthZ + RLS/field filters + tests |
| Worker tin externalResourceId từ request | Xóa/sửa resource ngoài scope | Bindings từ authority, check account/owner |
| CI runner chung giữ token prod | Supply-chain compromise lan nhiều tenant | Segregated identities/runners/secrets |
| GitOps controller quyền quá rộng | Manifest sai tác động cluster khác | Application scope, namespace allowlist, least privilege |
| Secret manager path ACL sai | Tenant A đọc secret B | Path policies, workload identity, audit |
| Cache key thiếu tenant context | Trả dữ liệu A sang B | Tenant-aware keys/permission version hoặc late filtering |
| Search snippet/facet không lọc quyền | Tiết lộ tên resource nhạy | Row/field filtering ở query service |
| Namespace không có network isolation | Lateral movement qua pod network | CNI policy + app-level AuthZ |
| Tenant A flood queue chung | Tenant B không deploy được | Fair scheduling, concurrency/rate limits |
| Shared provider quota bị cạn | Nhiều tenant không cấp resource được | Capacity accounting, account/cell isolation |
| IaC state chung không có guardrails | Apply ảnh hưởng nhiều product | State partition + plan policy + IAM |
| Quota race condition | Resource vượt ngân sách | Atomic reservation + reconciliation |
| Ownership tag bị giả mạo | Cleanup/billing/rights sai | Authoritative resource bindings |
| Tenant đổi owner nhưng quyền cũ còn | Quyền truy cập vượt scope | Grant revocation, migration gates, audit |
| Webhook/event bị replay | Operation B nhận event của A hoặc lùi state | Verify source + target + revision + dedup |
| Shared admin script sửa toàn hệ | Blast radius rộng | Scope, canary, approval, break-glass audit |

### 22.1. “Read isolation” và “write isolation” phải test riêng

Một API có thể chặn GET của tenant B nhưng vẫn cho phép POST cập nhật bằng ID đoán được. Ngược lại, cloud IAM có thể chặn update nhưng logs/metrics vẫn lộ dữ liệu. **Confidentiality và integrity là hai tập test khác nhau**; cần kiểm chứng cả nơi đọc và nơi ghi.

### 22.2. Tấn công IDOR/BOLA

**Insecure Direct Object Reference / Broken Object Level Authorization** xuất hiện khi API tin rằng biết resource ID là đủ quyền. Ví dụ:

~~~http
GET /v1/operations/op-other-tenant HTTP/1.1
Authorization: Bearer <tenant-a-token>
~~~

Backend phải đọc resource owner từ nguồn có thẩm quyền, kiểm tra tenant grant và trả phản hồi theo chiến lược chống lộ thông tin. Không thể dựa vào ID khó đoán hoặc việc browser không hiện link.

## 23. Kiểm thử tự động tenant isolation

Đối với IDP nhiều nhóm, các acceptance tests chống truy cập chéo nên nằm trong pipeline và game days, không chỉ làm một lần trước khi ra mắt.

### 23.1. Ma trận principal × resource × action

| Principal | Resource checkout staging | Resource fulfillment staging | Checkout production | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Checkout developer | Create/read theo scope | Deny | Read có điều kiện, write theo approval | Chỉ quyền được grant |
| Fulfillment developer | Deny | Create/read theo scope | Deny | Không vượt product |
| Checkout CI bot | Preview create theo repo | Deny | Deny | Không dùng token CI để vào production |
| Shared SRE | Read/operate subset được grant | Read/operate subset được grant | Rollback theo approval và scope | Không mặc định đọc secrets |
| Tenant admin checkout | Manage grants/quota trong checkout | Deny | Không vượt org guardrail | Không tự nâng global quyền |
| Platform operator | Theo role hỗ trợ có audit | Theo role hỗ trợ có audit | Action nhạy có kiểm soát | Không dùng tài khoản admin chung cho mọi routine |

Cần test cả quyền **bị từ chối đúng** và tác vụ **được phép vẫn hoạt động**; nếu default deny chặn hết mọi người, security có vẻ tốt nhưng IDP không còn usable.

### 23.2. Bộ security acceptance tests

1. Tenant A gửi request với tenantId của B: bị từ chối và **không gọi provider**.
2. A đoán operation ID của B để đọc/cancel/retry: không có dữ liệu/side effect trái quyền.
3. A sửa externalResourceId sang DB của B: binding/owner check chặn.
4. Token bot staging gửi action production: deny ở IDP và provider IAM.
5. Worker mất tenant context: không thực thi bằng default global admin scope.
6. RLS query thiếu filter của tenant: không trả rows tenant khác.
7. Pg connection pool chuyển tenant: transaction-local context không lẫn.
8. Search autocomplete/facet/export có entity B: chỉ hiện dữ liệu được phép.
9. Cache sau khi A truy cập rồi B truy cập cùng key: không rò response.
10. Secret path tenant B không truy cập được từ workload identity A.
11. Pod A không truy cập endpoint được policy cấm của B, kể cả qua service/Pod IP.
12. Shared CI runner không để workspace/cache/artifact credential lọt giữa repos.
13. GitOps app tenant A không được apply vào namespace B/cluster production không thuộc scope.
14. IaC runner staging không được plan/apply/destroy resource production.
15. Queue message replay hoặc event tới muộn không sửa operation tenant khác.
16. Quota bị tranh slot cuối không cấp hai reservations cùng lúc.
17. Một tenant flood requests không làm nhóm khác mất SLO ngoài phạm vi đã cam kết.
18. Tenant bị suspend không tạo resource mới, nhưng read/runtime xử lý theo contract.
19. Chuyển owner service thu hồi quyền cũ đúng hạn và giữ audit lịch sử.
20. Cleanup orphan không xóa shared resource còn consumer phụ thuộc.
21. Logs/traces/metrics query theo tenant không lộ IDs và secrets nhạy cảm.
22. Break-glass có thể audit và thu hồi quyền sau kết thúc.

### 23.3. Test xuyên tầng

Một test chỉ gọi policy endpoint trả DENY là chưa đủ. Cần chứng minh **resource thật không bị thay đổi** sau một request bị từ chối, bằng cách đối chiếu provider inventory, Kubernetes conditions, operation store và audit.

Với RLS hoặc IAM, chạy test bằng **role/token tương tự production**, không dùng superuser/admin role vì kết quả không phản ánh quyền thực tế của ứng dụng.

## 24. Game day: một tenant tạo tải và yêu cầu trái scope

**Bối cảnh:** IDP đang phục vụ checkout và fulfillment trên shared cluster. Mỗi product có staging namespace, quota resource và nhóm worker logical riêng, nhưng cùng một queue broker và một cloud account. Nhóm platform muốn chứng minh rằng lỗi của checkout không gây ảnh hưởng fulfillment.

### 24.1. Giả thuyết

1. Một burst preview operations từ checkout không làm fulfillment vượt quá ngưỡng submit-to-ready cho phép.
2. Một request checkout cố sửa/external ID của fulfillment bị chặn ở API và provider layer.
3. Nếu worker pool checkout hỏng, các operation đã nhận vẫn có trạng thái bền vững và có thể resume không duplicate.
4. Logs và status API không lộ thông tin operation của tenant khác.

### 24.2. Phạm vi an toàn

- Dùng staging/sandbox account với resource profiles nhỏ và ngân sách giới hạn.
- Có tenant test identities, không dùng production customer data.
- Có giới hạn số operation, thời gian, provider API calls và chi phí.
- Có owner trực, kế hoạch hủy/recovery và telemetry sẵn.
- Dừng khi thấy production hoặc tenant ngoài phạm vi chịu tác động, access violation hoặc side effect không rõ.

### 24.3. Các bước

1. Tạo tenant checkout-test và fulfillment-test với roles, quota, resource bindings đúng.
2. Tạo một operation hợp lệ ở fulfillment để đo baseline.
3. Từ checkout-test, gửi burst create preview trong giới hạn mô phỏng, ghi queue age và worker concurrency.
4. Gửi thử một request đọc/cancel operation fulfillment bằng token checkout; kỳ vọng deny, không lộ output.
5. Gửi request create vượt quota và request có target namespace khác scope; kỳ vọng không có provider side effect.
6. Tạm dừng worker checkout, quan sát queue partition và fulfillment operation.
7. Khôi phục worker; xác nhận checkpoint/idempotency và một logical resource không có duplicate.
8. Đối chiếu cloud inventory, Kubernetes namespace, logs, metrics, cost labels và quota reservations.
9. Dọn resource test có kiểm chứng; ghi pass/fail và các điểm cần sửa.

### 24.4. Tiêu chí đạt

| Tiêu chí | Bằng chứng |
| --- | --- |
| Không cross-tenant read/write | API denial + provider state unchanged |
| Không vượt quota | Atomic ledger và resource inventory |
| Không duplicate resource | Logical/external ID mappings và provider inventory |
| Fulfillment vẫn đạt SLO trong burst | Per-tenant p95 queue wait và submit-to-ready |
| Worker recovery an toàn | Checkpoint/resume audit, không rerun toàn operation |
| Không lộ secret/log data | Security tests và telemetry access validation |
| Cleanup hoàn tất | Không còn test resources, reservation được release |

Một game day chỉ kiểm tra namespace RBAC chưa chứng minh data isolation ở operation DB và search index. Tương tự, chỉ kiểm tra policy API chưa chứng minh cloud IAM giới hạn quyền worker.

## 25. Bài tập kiến trúc: hai nhóm, một cluster và một tài nguyên shared

### 25.1. Bối cảnh

Công ty có hai product tenants:

- **Checkout (tnt-checkout):** team checkout-backend, checkout-web.
- **Fulfillment (tnt-fulfillment):** team fulfillment-api, logistics-data.

Họ dùng chung một IDP, catalog, CI/CD, workflow queue, Kubernetes staging cluster và observability platform. Mỗi product có namespace staging, nhưng database cloud hiện cùng account và IaC state. Một nhóm **data-platform** sở hữu Kafka cluster chung cho cả hai.

Yêu cầu:

- Developer được tạo service/database staging trong tenant đã grant.
- Checkout-web chỉ được xem health checkout-api, không được xóa database backend.
- Fulfillment không được đọc logs/secret/operation của Checkout.
- CI bot chỉ tạo preview cho repository của tenant mình, không có production role.
- Mỗi product tối đa tám preview, mỗi team tối đa ba; shared cluster có tổng cap.
- Kafka consumer được tạo topic theo prefix/quota riêng, không được xóa cluster.
- SRE có quyền hỗ trợ rollback một số service theo explicit grant và audit.
- Khi một tenant bị suspend, resource production đang chạy không bị xóa vô điều kiện.

### 25.2. Nhiệm vụ

1. Vẽ sơ đồ ranh giới identity, API, DB, queue, IaC, cloud IAM, GitOps, namespace và data stores.
2. Xác định **source of truth** cho membership, tenant grants, operation ownership, quota và cloud resource bindings.
3. Đề xuất mô hình RBAC/ABAC cho viewer, developer, maintainer, tenant-admin và shared-SRE.
4. Soạn API contract tạo DB với tenantId trong URL và giải thích vì sao phải xác minh lại.
5. Chọn database multi-tenancy cho operation store; mô tả RLS hoặc cách phân vùng tương đương và test chống leak.
6. Thiết kế cache/search read model không trả metadata tenant khác.
7. Chọn cách tách IaC state, runner identities và provider accounts để không xóa nhầm production.
8. Định nghĩa Kubernetes RBAC, Pod Security, resource quotas và network policies cần có.
9. Thiết kế quota reservation khi hai team cùng tranh slot cuối của product.
10. Viết resource-sharing grant cho Kafka với prefix/quota và expiration.
11. Lập ma trận thử nghiệm cross-tenant read/write và noisy-neighbor burst.
12. Đề xuất lộ trình migration từ shared admin key/state hiện tại sang boundaries chặt hơn mà không làm gián đoạn resource đang chạy.

### 25.3. Hướng giải tham khảo

**Tenant context:** API xác minh caller qua identity provider, tra membership và grants từ nguồn có thẩm quyền; mọi operation mang immutable tenant ID, target logical ID, policy version và quota reservation.

**Dữ liệu IDP:** shared operation DB có thể chấp nhận nếu query API kiểm tra AuthZ và DB role/RLS cô lập tenant, đồng thời logs/cache/search cũng kiểm tra scope. Nếu data classification/rủi ro cao hơn, cân nhắc DB per tenant.

**Kubernetes:** namespace riêng chỉ là khởi đầu; phải có RoleBindings theo đúng group/service account, ResourceQuota, LimitRange, NetworkPolicy được CNI thực thi, admission policy và GitOps namespace/cluster restrictions.

**IaC/cloud:** state và runner role theo product/environment hoặc resource group; production permission riêng, áp plan policy và ghi external resource bindings. Không dùng one global admin key cho mọi tenant.

**Quota:** ledger atomic reserve ở product và team, theo tổng cap của cluster/cloud nếu được quản trị như quota cấp trên. Provider resource inventory dùng reconcile usage.

**Kafka:** owner là data-platform, checkout/fulfillment chỉ có explicit grants theo topic namespace/ACL và quota; dependency không cấp quyền xóa cluster.

**Observability:** logs/metrics/status có tenant context đã xác minh; API chỉ trả dữ liệu được phép và có source freshness. CI bot không lấy secrets production từ runner/fork không tin cậy.

**Recovery:** khi worker timeout, tìm resource theo logical/external ID trước khi retry; khi xóa hoặc migrate phải kiểm tra ownership/retention. Game day xác minh cả quyền, dữ liệu và hiệu năng, không chỉ xem cấu hình tồn tại.

## 26. Checklist thiết kế isolation đa nhóm

Trước khi phát hành một golden path có thể tạo, sửa hoặc xóa tài nguyên, hãy rà soát:

1. **Tenant definition:** team/product/organization nào là đơn vị quản trị và có immutable ID?
2. **Threat model:** bảo vệ dữ liệu, tài nguyên, quyền và availability trước những actor nào?
3. **Authority:** membership, grants, owner, resource bindings và quota thuộc nguồn nào?
4. **Context:** backend xác minh tenant scope, không dùng header/tenantId từ client như bằng chứng?
5. **AuthN/AuthZ:** principal-to-tenant-to-resource-to-action có được kiểm tra ở read/write APIs?
6. **Policy:** parent guardrails, environment, profile và approval được áp nhất quán?
7. **Confused deputy:** worker có thể bị caller dẫn sang account/resource khác không?
8. **Provider IAM:** workload identity scoped, no shared global admin token cho routine actions?
9. **Cloud mapping:** account/project/region có tương thích rủi ro và data residency?
10. **Kubernetes:** RBAC, quotas, Pod Security, network policies và cluster-scoped rights đã review?
11. **CI/CD:** untrusted PR jobs, caches, secrets và runner pools tách đúng mức?
12. **GitOps:** source/path/namespace/cluster ownership không cho tenant apply chéo?
13. **IaC:** state, plan, apply identity và module version có giới hạn blast radius?
14. **Database:** schema/RLS/tenant filter và permission role không thể trả rows sai tenant?
15. **Other stores:** cache, index, object buckets, event bus và dead-letter queues có scoping?
16. **Secrets:** secret manager access, runtime identity, rotation và log redaction đúng scope?
17. **Network:** policies được thực thi, có kiểm thử cross-namespace/cross-service traffic?
18. **Queue:** tenant-level fair scheduling, backpressure và provider concurrency budgets?
19. **Quota:** atomic reservations đa cấp, cleanup và inventory reconciliation?
20. **Shared resource:** owner, consumer grants, quota/cost, expiry và deletion protection?
21. **Observability:** logs, traces, metrics và dashboards không lộ dữ liệu chéo?
22. **Lifecycle:** suspend, migrate, decommission và retention không xóa resource vô điều kiện?
23. **Testing:** có negative cross-tenant read/write cases và provider state verification?
24. **Game day:** đo blast radius của noisy neighbor và khôi phục không duplicate?
25. **DevEx:** isolation có quá nhiều bước xin quyền thủ công không, có lý do từ chối rõ?
26. **Governance:** thay đổi quyền global, policy hoặc module dùng chung có canary, audit và rollback?

## 27. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, tách tài nguyên, dữ liệu và quyền giữa các nhóm là nền tảng của **chính sách đa nhóm**. Một IDP đáng tin phải giúp lập trình viên tự tạo service, cấp tài nguyên và triển khai qua golden paths, nhưng không để sự thuận tiện của một nhóm trở thành quyền truy cập hoặc rủi ro vận hành của nhóm khác.

Một kiến trúc bảo vệ đúng không có “một lớp cách ly thần kỳ”. Nó cần kết hợp **tenant context được xác minh → RBAC/ABAC và quyền provider giới hạn → phân vùng resource/IaC/Kubernetes phù hợp → bảo vệ dữ liệu ở database, cache, search, logs và secrets → quota/queue fairness → audit, kiểm thử truy cập chéo và phục hồi có kiểm soát**.

Tách **owner team, product tenant, cost center và shared-resource consumer** giúp áp chính sách chính xác mà không cản trở hợp tác. Kết hợp guardrails nhiều tầng với self-service API, service catalog và workflow bền vững giúp đội platform quản trị an toàn, giới hạn blast radius và vẫn đo được trải nghiệm developer từ **yêu cầu tới tài nguyên Ready** — thay vì phải chọn giữa tốc độ và kiểm soát.
