# Namespace Kubernetes và giới hạn cách ly giữa nhóm sử dụng

## Mục tiêu học tập và bối cảnh DevSecOps

Trong chương **Ranh giới Kubernetes** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này tập trung vào một khái niệm rất dễ bị hiểu sai: **tạo hai Kubernetes Namespace không đồng nghĩa tạo hai môi trường bảo mật độc lập như hai máy ảo hoặc hai cluster riêng**. Namespace chủ yếu phân vùng **tên và phạm vi của nhiều tài nguyên Kubernetes API**, đồng thời là cơ sở để gắn Role/RoleBinding, ResourceQuota, NetworkPolicy và chính sách admission. Cách ly thực tế giữa nhóm sử dụng còn phụ thuộc vào **danh tính, phân quyền, mạng, Pod security, node/kernel, storage, control plane và những controllers có quyền cao**.

Ví dụ xuyên suốt: một cluster dùng chung cho **nhóm `payments`** và **nhóm `analytics`**. Mỗi nhóm quản lý workload trong một namespace khác nhau. Nếu `payments` chỉ được xem Pods của mình nhưng NetworkPolicy chưa được enforce, ứng dụng của họ vẫn có thể kết nối đến dịch vụ trong `analytics` tùy network topology. Nếu một tenant tạo được Pod privileged hoặc mount node runtime socket, khác biệt Namespace không ngăn được tác động lên host và các workload khác trên cùng node. Nếu một cluster-wide operator có quyền rộng bị chiếm, kẻ tấn công có thể vượt cả hai namespaces qua identity của operator.

**Phạm vi bài:** Bảo vệ cluster đa nhóm nội bộ, ứng dụng nhiều tenant hoặc workloads chưa hoàn toàn tin cậy. Nội dung hướng về **thiết kế phòng thủ và kiểm chứng**, không thực hiện container escape, không truy secrets thật, không mount Docker/containerd sockets vào Pod để thử khai thác và không tạo workload privileged. Các lab chỉ dành cho cluster sandbox/namespace lab đã được quản trị phê duyệt. Mọi manifest có nhãn `KHÔNG APPLY` chỉ là tình huống phân tích.

Sau khi học, bạn cần:

1. Giải thích chính xác **Namespace bảo vệ những gì và không bảo vệ những gì**, phân biệt cluster-scope và namespace-scope resources.
2. Thiết kế **RBAC và ServiceAccount tối thiểu** cho hai nhóm; nhận ra quyền gián tiếp qua Pod creation, exec, Secret references, RoleBinding và cluster-wide controllers.
3. Tạo tư duy **default-deny mạng** với NetworkPolicy, hiểu các selector, tính cộng dồn của rules, DNS, CNI và lỗ hổng coverage ở hostNetwork/node traffic.
4. Dùng **Pod Security Standards/Admission**, policy-as-code và image supply-chain controls để ngăn tenant vượt ranh giới Linux/container runtime.
5. Quản lý **ResourceQuota, LimitRange, PriorityClass, nodes, storage/PVC/PV/CSI** và hiểu những giới hạn của chúng đối với noisy neighbors hoặc node compromise.
6. Quyết định khi nào đủ dùng Namespace, khi nào cần **dedicated node pools, sandboxed runtimes, virtual control planes hoặc clusters riêng**.
7. Thực hành bằng **đối chiếu API permissions, NetworkPolicy, Pod admission, quota và Pod runtime configuration** mà không làm tổn hại các tenants khác.
8. Phát hiện sai cấu hình cross-namespace, xây controls trong CI/GitOps và lập quy trình xử lý sự cố có phạm vi chính xác.

> **Quy tắc then chốt:** Namespace là **đơn vị quản trị và phân quyền** của một tập tài nguyên API, **không phải** một security sandbox độc lập về kernel, node, DNS, storage hoặc network. Muốn cách ly tenant phải xác minh từng ranh giới cụ thể.

## 1. Mô hình tư duy: cách ly control plane và data plane

### 1.1. Hai lớp cách ly không thay thế nhau

Một cluster Kubernetes có **control plane** (API server, authentication/authorization, admission, controllers, etcd, scheduler) và **data plane** (nodes, kubelets, CRI/container runtime, CNI, CSI, Pods, shared network/storage/kernel). Trong mô hình nhiều nhóm:

- **Control-plane isolation:** nhóm A có được đọc, sửa, xóa Kubernetes objects của nhóm B hoặc quản trị các đối tượng toàn cluster không? Ai có thể thay Namespace labels, RoleBindings, NetworkPolicies, webhook policies?
- **Data-plane isolation:** tiến trình trong Pod A có thể kết nối network đến Pod B, đọc volume/credential của B, làm cạn tài nguyên node hoặc vượt container boundary để điều khiển kubelet/runtime trên node dùng chung không?

`kubectl get pods -n team-a` chỉ **lọc tài nguyên API** theo Namespace, không tạo firewall ngăn Pod A nói chuyện Pod B. Ngược lại một NetworkPolicy có thể chặn một số gói IP nhưng không tự ngăn tài khoản Kubernetes của A có quyền `get secrets` trong B. Cần **đồng thời cả hai** loại kiểm soát.

```mermaid
flowchart TD
    U1[Nhóm Payments: user/CI/service accounts] --> AUTH[API authn and RBAC]
    U2[Nhóm Analytics: user/CI/service accounts] --> AUTH
    AUTH --> API[Kubernetes API server, shared control plane]
    API --> NA[Namespace payments: Pods, Services, Secrets, Roles]
    API --> NB[Namespace analytics: Pods, Services, Secrets, Roles]
    API --> GLOBAL[Cluster-scoped: Nodes, CRDs, StorageClasses, ClusterRoles, Webhooks]
    NA --> PA[Payments Pod on shared node]
    NB --> PB[Analytics Pod on shared node]
    PA -. L3/L4 connectivity if policy permits .-> PB
    PA --> KERNEL[Shared node kernel, kubelet, CNI and CRI]
    PB --> KERNEL
    POLICY[NetworkPolicy, PSA, quotas, CSI, identities, node isolation] --> PA
    POLICY --> PB
```

### 1.2. Những vấn đề Namespace thực sự giúp giải quyết

Namespace cho phép nhiều nhóm có **Service, ConfigMap, Secret, Deployment** cùng tên nhưng thuộc hai API scopes khác nhau, ví dụ `payments/api` và `analytics/api`. Nhiều đối tượng chính sách cũng có phạm vi Namespace: `Role`, `RoleBinding`, `NetworkPolicy`, `ResourceQuota`, `LimitRange`, `ServiceAccount`. Việc tách Namespace giúp phân quyền, quản lý tài nguyên, quan sát chi phí và đặt policies theo từng nhóm. **Nó không tự cấu hình các policies này**: tạo Namespace mặc định không có nghĩa đã thiết lập strict RBAC/network deny/quotas.

### 1.3. Những thứ Namespace **không tự** tạo ranh giới an toàn

| Bề mặt | Namespace có giúp quản lý? | Namespace **không tự** bảo đảm |
| --- | --- | --- |
| Tên và truy vấn tài nguyên API | Có, cho nhiều resource types namespace-scoped | Quyền đọc/sửa theo user/SA: cần RBAC/admission |
| Pod-to-Pod IP traffic | Có thể làm selector qua Namespace labels | Mặc định không phải firewall, cần CNI + NetworkPolicy |
| Pod user/capabilities/LSM | Có thể gắn PSA policy labels theo Namespace | Process không privileged hoặc đã bật seccomp thực sự |
| Node OS, Linux kernel, kubelet/CRI | Namespace góp phần tổ chức Pods | Cách ly kernel/hardware tương đương VM/cluster riêng |
| CPU/memory/disk của node | Có ResourceQuota/LimitRange trong Namespace | Không có noisy neighbor, network/disk/kernel DoS |
| Secrets/ServiceAccount tokens | Secret, SA là objects namespaced | Không có quyền gián tiếp đọc qua Pod creation/exec hoặc broad RBAC |
| PVC/PV/CSI data | PVC namespaced và policy theo app | PV, StorageClass, CSI plugins và backend luôn độc lập/được mã hóa |
| DNS/Service discovery | Service FQDN chứa Namespace | Namespaces ẩn hoàn toàn hostnames của nhau |
| Admission webhooks/operators | Có thể giới hạn theo Namespace selectors | Controllers/CRDs/webhooks cluster-scoped không vượt ranh giới |
| Image supply chain | Policy có thể theo Namespace/SA | OCI image đúng publisher, không CVE/secret/runtime risk |

### 1.4. Những mô hình người dùng khác nhau

**Multi-team nội bộ:** Hai nhóm kỹ thuật trong cùng tổ chức có thể cùng tin cậy về pháp lý nhưng vẫn cần phân quyền rõ, ngăn xóa nhầm data hoặc lateral movement khi một ứng dụng bị RCE. **Multi-customer SaaS:** Tenants có thể không tin nhau; namespace-only thường thiếu sức mạnh cách ly, nên cần kiểm isolation level cao hơn. **Untrusted build/PR jobs:** Nguồn code có thể do attacker điều khiển, yêu cầu sandbox, ephemeral nodes/VMs và không share production CI secrets/host sockets. **Shared platform agents:** Logging/CNI/CSI operators có quyền node/cluster cao; phải bảo vệ tách khỏi application tenants và không cho app quyết định exceptions.

### 1.5. Trách nhiệm của các principal

| Principal | Việc được phép thông thường | Việc cần đặc biệt bảo vệ |
| --- | --- | --- |
| Application developer của team A | Deploy/view workload trong namespace A theo role | ClusterRoleBinding, Namespace labels, admission policies, node access |
| CI/CD release bot team A | Deploy image **đã duyệt** vào team A | Signer credentials, roles rộng, arbitrary namespace create/patch |
| Pod ServiceAccount team A | Gọi API cụ thể phục vụ ứng dụng | `get/list secrets`, `create pods`, `pods/exec`, token minting |
| Platform operator | Quản lý CNI/CSI, quotas, policies, node agents | KMS/host runtime sockets, cluster-scoped RBAC, webhooks/CRDs |
| Security auditor | Xem policy/audit/status đã rút gọn | Không vô tình trở thành control-plane admin hoặc lộ secrets |

### 1.6. Thuật ngữ “namespace” có thể gây hiểu nhầm

**Kubernetes Namespace** (`metadata.namespace`) khác hoàn toàn với **Linux namespaces** (PID, mount, user, network, IPC, UTS). Linux namespaces do kernel/runtime cấu hình cho processes; Kubernetes Namespace là API resource scope. Một Pod trong `team-a` **không tự có Linux kernel hoặc user namespace riêng** chỉ vì `metadata.namespace=team-a`; securityContext/runtimeClass/nodes mới quyết định sandbox. Cũng không đồng nhất **Docker container name/namespace** hoặc tên repository registry với Kubernetes Namespace.

## 2. API resources: namespaced và cluster-scoped khác nhau ở đâu?

### 2.1. Scope được định nghĩa bởi Kubernetes API, không phải tên trong YAML

Nhiều tài nguyên có `metadata.namespace`, ví dụ Pods, Deployments, StatefulSets, Services, ConfigMaps, Secrets, ServiceAccounts, Roles, RoleBindings, NetworkPolicies, ResourceQuotas, LimitRanges, PVCs, Ingresses và phần lớn workload objects. Nhưng `Namespace` object bản thân là **cluster-scoped**. Các tài nguyên như `Node`, `PersistentVolume`, `StorageClass`, `ClusterRole`, `ClusterRoleBinding`, `CustomResourceDefinition`, `ValidatingWebhookConfiguration`, `MutatingWebhookConfiguration`, `PriorityClass` cũng **cluster-scoped**. Một số custom resources có scope `Namespaced` hoặc `Cluster` theo CRD; không suy từ tên CRD.

| Namespace-scoped thường gặp | Cluster-scoped thường gặp | Rủi ro cấp quyền sai |
| --- | --- | --- |
| Pod, Deployment, DaemonSet, Job | Node, Namespace, PersistentVolume | Tenant quản lý Nodes/PVs/Namespaces có thể tác động ngoài team |
| Service, EndpointSlice, ConfigMap, Secret | StorageClass, PriorityClass | Thay policy/storage/scheduling của nhiều tenants |
| ServiceAccount, Role, RoleBinding | ClusterRole, ClusterRoleBinding | Cấp rộng RBAC xuyên namespaces |
| NetworkPolicy, ResourceQuota, LimitRange | CRD definitions và một số cluster-scoped CR objects | Điều chỉnh cách resources toàn cluster được định nghĩa |
| Ingress, nhiều Gateway API routes khi được cài | GatewayClass, admission webhooks, APIService | Thay routing/trust/admission toàn cluster |
| PVC, Job, CronJob, StatefulSet, DaemonSet | CSI drivers/CSINode, RuntimeClass | Ảnh hưởng storage/kernel/runtime selection |

**Quan trọng:** Câu trong ô đầu về DaemonSet là để nhấn mạnh **DaemonSet object thuộc một Namespace**, dù Pod do nó tạo có thể chạy **trên nhiều nodes**. Một tên resource nghe có vẻ “toàn cluster” không chắc là cluster-scoped; hãy tra API discovery theo phiên bản cluster. Ngược lại `ClusterRole` có thể chứa **rules đối với namespaced resources** nhưng bản thân object có scope cluster.

### 2.2. Audit API discovery mà không đọc dữ liệu riêng tư

```bash
# READ-ONLY: trên cluster được cấp quyền, kiểm danh mục API resources.
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false

# Truy một resource cụ thể thay vì suy theo tên.
kubectl api-resources --api-group=rbac.authorization.k8s.io
```

API discovery hiển thị resources được API server phục vụ, bao gồm CRDs nếu cài, nhưng **không nói user hiện tại có quyền đọc/sửa từng object**. Một số discovery permissions có thể bị hạn, aggregator bị lỗi hoặc CRD được cài sau khi bạn kiểm; nếu không thu đủ coverage, ghi `INCONCLUSIVE_API_DISCOVERY`. Đừng dùng `kubectl get secrets -A` để xác nhận Namespace scope; đó là cách lấy dữ liệu nhạy cảm không cần thiết.

### 2.3. Tên resources trùng nhau nhưng danh tính khác nhau

`payments/config` và `analytics/config` là hai ConfigMaps riêng khi cùng tên `config`. `namespace/name` chưa luôn đủ làm identity bền vững vì object có thể bị xóa rồi tạo lại với **UID mới**. Khi audit RBAC, secret references hoặc runtime events, lưu **cluster ID + namespace + kind/apiVersion + object name + UID + timestamp**. Một Pod từ team A có thể được scheduler đặt cùng node với Pod team B; object scope khác không nói gì về việc chia sẻ kernel.

### 2.4. Namespaces có `default`, `kube-system`, `kube-public`, `kube-node-lease` nhưng không nên dùng để phân tenant

Một cluster thường có những namespaces phục vụ hệ thống. Không coi `default` là nơi tập trung mọi thử nghiệm vì dễ quên quotas/RBAC/PSA/NetworkPolicy; không cho application developers truy tùy ý `kube-system` hoặc namespace của CNI/CSI/admission controllers. `kube-public` có tài nguyên có thể truy công khai theo policy cluster, **không nên lưu secrets** ở đó. Tên namespace là quy ước quản trị chứ không phải chứng cứ độc lập về confidentiality.

### 2.5. RBAC với tài nguyên cluster-scoped: không có “namespace wrapper” mặc định

Nếu người dùng chỉ được `RoleBinding` tại namespace A, họ không tự được sửa `Node`, `Namespace`, `ClusterRoleBinding` hoặc `StorageClass`. Nhưng nếu một **ClusterRoleBinding** cấp broad `ClusterRole` có rules cho Pods/Secrets/Namespaces, phạm vi có thể bao trùm **tất cả namespaces** và tài nguyên cluster-scoped tương ứng. **RoleBinding có thể tham chiếu ClusterRole** để tái sử dụng rules **trong namespace của RoleBinding**; điều này khác `ClusterRoleBinding`. Kiểm quyền thực tế (`SelfSubjectAccessReview` qua `kubectl auth can-i`) và RBAC aggregation/role dependencies, không suy chỉ từ tên role `viewer`.

### 2.6. CRDs, Operators và admission có thể vượt ranh giới Namespace

Tenant có thể chỉ được tạo custom resources trong namespace A nhưng một **operator cluster-wide** theo dõi các objects đó rồi tạo `ClusterRoleBinding`, node resources hoặc cloud infra. Nếu operator không validate subject ownership/namespace/scopes, một CR “được phép tạo” có thể gián tiếp kích hoạt hành động **ngoài quyền tenant**. Cần đánh giá **tác động thực của custom resource/field**, operator ServiceAccount permissions, webhook validation/authorization và reconcile constraints. Đây là vấn đề **confused-deputy**, không được giải quyết chỉ bằng cách tạo namespaces riêng.

## 3. RBAC: ranh giới quyền đối với users, nhóm và ServiceAccounts

### 3.1. Authentication, authorization và admission là ba câu hỏi khác nhau

Kubernetes **authentication** xác định principal là ai (OIDC user/group, certificate, ServiceAccount token...), **authorization** (RBAC/ABAC/webhook hoặc nhiều authorizers) quyết định principal có được thực hiện **verb trên resource/subresource trong scope** không, **admission** kiểm/mutate request theo policies sau authorization cho các operations hỗ trợ. Một principal được xác thực đúng không có nghĩa được quyền xem namespace khác. Một request được RBAC cho phép vẫn có thể bị **Pod Security Admission, ValidatingAdmissionPolicy hoặc webhook** từ chối; một request được admission chấp nhận không bảo đảm network isolation.

### 3.2. Tạo Role read-only giới hạn trong một Namespace

Ví dụ team `payments` cần xem Pods/Deployments và đọc logs của Pods trong `payments`, **không cần đọc Secret values** hoặc tạo/delete containers:

```yaml
# Ví dụ trong namespace payments-lab, chỉ tạo khi được lab owner duyệt.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-observer
  namespace: payments-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

`pods/log` là một **subresource** với RBAC rule riêng. Quyền `get pods/log` vẫn có thể đọc **token/PII** nếu app đã ghi nhầm secret vào logs; không tự coi là vô hại. Không cấp `list secrets`, `pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers`, `serviceaccounts/token` hoặc `create pods` vào một role read-only chỉ vì developer thấy thiếu lệnh debug. Những quyền đó có blast radius tùy Pod/SA và policy thực tế.

### 3.3. RoleBinding phải ràng đúng identity và namespace

```yaml
# Lab subject ServiceAccount: payments-lab/observer-bot.
# ServiceAccount phải được tạo/provision riêng trong namespace đó.
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observer-bot-can-view
  namespace: payments-lab
subjects:
  - kind: ServiceAccount
    name: observer-bot
    namespace: payments-lab
roleRef:
  kind: Role
  name: workload-observer
  apiGroup: rbac.authorization.k8s.io
```

Ví dụ này **không** tự tạo ServiceAccount hoặc token; RoleBinding chỉ ràng khi subject đúng. Một RoleBinding trong `payments-lab` có thể bind subject từ namespace khác nếu viết như vậy; không phải lỗi cú pháp, nhưng **có thể mở quyền cho bên ngoài tenant**. Kiểm mọi `subjects[].kind/name/namespace` và roleRef, không cho tenants đổi RoleBinding sang role có quyền rộng hơn bằng quyền escalate/bind hoặc delegated access sai.

### 3.4. `RoleBinding` và `ClusterRoleBinding` không tương đương

| Rule/binding | Tác động điển hình | Câu hỏi bảo mật |
| --- | --- | --- |
| `Role` + `RoleBinding` trong A | Cấp quyền tài nguyên có scope A theo role | Ai được sửa Role/Binding trong A? Subject có thuộc A? |
| `ClusterRole` + `RoleBinding` trong A | Tái sử dụng rules ClusterRole cho resources namespaced ở A | Không vô tình nhầm thành toàn cluster; xem rules thực |
| `ClusterRole` + `ClusterRoleBinding` | Cấp permissions theo ClusterRole trên toàn cluster/scope tương ứng | Có cấp secrets/pods/nodes/webhooks/CRDs nhiều namespaces? |
| `ClusterRole` aggregate | Rules có thể được tổng hợp qua labels/aggregation | Quyền có thể tăng khi cluster roles/labels thay đổi |

Một `ClusterRole` có tên `view` thường được Kubernetes cung cấp nhưng **nội dung role phụ thuộc aggregation/config thực tế**, không nên giả định nó vĩnh viễn không đọc dữ liệu nhạy cảm. Kiểm bằng `kubectl describe clusterrole ...` từ trusted auditor, không chia quyền cluster-scoped chỉ vì tên nghe giống read-only.

### 3.5. Đừng coi `kubectl get` bị từ chối là bằng chứng tất cả verbs đều bị từ chối

Một user bị deny `get secrets` trong namespace B nhưng có thể có `create pods` trong B, hoặc `create pods/exec`/`pods/ephemeralcontainers` trong một Pod đang dùng SA được phép đọc Secrets. Đây là **đường gián tiếp** cần threat model: khả năng chạy code/đặt volume/choose SA trong môi trường khác có thể đem lại quyền nhiều hơn permission `get` ban đầu. Không thiết kế RBAC tenant bằng một phép thử đơn lẻ rồi kết luận không thể vượt ranh giới.

### 3.6. Subresources và những verbs nhạy cảm

| Subresource/quyền | Vì sao cần xem |
| --- | --- |
| `pods/exec` / `pods/attach` | Có thể chạy lệnh hoặc tương tác bên trong Pod với identity/secret đã mount; `create` thường cần cho exec POST |
| `pods/portforward` | Có thể tiếp cận Pod service không công khai qua API tunneling |
| `pods/ephemeralcontainers` | Có thể thêm debug container, tăng rủi ro quan sát processes/files tùy runtime/spec |
| `serviceaccounts/token` | Có thể xin token mới với audience/TTL theo API/permission controls |
| `secrets` get/list/watch | Lộ dữ liệu bí mật lưu qua API; khác với chỉ thấy name/metadata |
| `roles`/`rolebindings`/`clusterrolebindings` mutation | Có thể mở rộng quyền nếu escalation/bind safeguards và phê duyệt không đầy đủ |
| `pods` create/update, controller templates update | Có thể điều khiển workloads, chọn SA, volumes, image và môi trường chạy trong policy limits |
| `certificatesigningrequests`/`tokenreviews`/`subjectaccessreviews` | Tác động authorization/identity workflows theo quyền/API; cần review cụ thể |

Một số API clients sử dụng GET/WebSocket hoặc POST khác nhau cho exec/portforward theo Kubernetes/version, vì vậy policy ngăn hoàn toàn phải kiểm **mọi verbs/subresources có hiệu lực**, không chỉ string một lệnh CLI. Đừng dùng thử `exec` vào Pod người khác để kiểm quyền trong production: dùng `kubectl auth can-i` hoặc SelfSubjectAccessReview được phép, và negative tests trên Pod lab vô hại.

### 3.7. Kiểm RBAC theo *principal và hành động cụ thể*, không theo tên role

```bash
# READ-ONLY, sử dụng kubeconfig đã được cấp quyền kiểm toán.
kubectl auth can-i get pods -n payments-lab
kubectl auth can-i get pods -n analytics-lab
kubectl auth can-i get secrets -n analytics-lab
kubectl auth can-i create pods -n analytics-lab
kubectl auth can-i create pods/exec -n analytics-lab

# Chỉ trusted auditor có quyền impersonate mới thử --as.
# Nếu bị Forbidden vì không có quyền impersonate thì KHÔNG coi là
# bằng chứng rằng ServiceAccount thực không có quyền đọc Pods.
kubectl auth can-i get pods -n payments-lab \
  --as=system:serviceaccount:payments-lab:observer-bot
```

Các lệnh trên kiểm **authorization tại thời điểm hỏi**, không tạo Pod, không xem nội dung Secrets. Kết quả `yes`/`no` còn phụ thuộc principal dùng **đúng Kubernetes context** và các authorizers đang bật; một bản ghi `no` cho `get secrets` **không chứng minh** người dùng không có quyền `list`, `watch`, `create pods` hoặc đường vòng khác. Kiểm cả egress và API authentication nếu threat model có service identity bị chiếm.

### 3.8. Nhóm người dùng và service account identities là hai principal khác nhau

OIDC user với nhóm `platform-payments` có thể nhận RoleBinding, trong khi Pod chạy ServiceAccount `payments-api` có các quyền hoàn toàn khác. Đừng cấp ClusterRoleBinding của team cho **`system:serviceaccounts`** hay `system:authenticated` một cách tùy tiện: các nhóm system đó có phạm vi rộng hơn một team. User/CI credentials và Pod tokens phải có thời hạn/rotation, owner, issuer và khả năng thu hồi; shared static kubeconfig gây khó audit cá nhân.

### 3.9. `bind`/`escalate` và giới hạn mặc định không đủ nếu cho tạo arbitrary Pods

Kubernetes có cơ chế ngăn tạo Role/RoleBinding trực tiếp vượt quyền hiện có nếu không có permissions đặc biệt như `escalate` hoặc `bind`. Tuy nhiên user có thể được **create Pod** trong namespace vốn có ServiceAccount quyền cao hoặc Secret nhạy cảm; đây là đường tăng ảnh hưởng gián tiếp **không nằm gọn trong việc chỉnh RBAC objects**. Vì vậy một mô hình delegated self-service phải xem **cả việc ai được tạo/chọn ServiceAccount, ai được tạo/đổi Pod templates, secret references và admission policy**.

## 4. ServiceAccount và secrets: namespace scope không tự cô lập danh tính

### 4.1. ServiceAccount identity gắn với namespace nhưng quyền do RBAC quyết định

Một ServiceAccount được định danh bằng `system:serviceaccount:<namespace>:<name>`. Hai namespaces cùng có SA tên `app` vẫn là **hai principals khác nhau**; token và RBAC bindings có scopes riêng. Nhưng nếu ClusterRoleBinding cấp quyền `list pods` hoặc `get secrets` trên toàn cluster cho SA của A, token đó có thể gọi API tới B. Đặt SA ở A **không tự hạn** quyền trong namespace A nếu RBAC đã mở rộng.

```yaml
# Lab: một ServiceAccount riêng cho ứng dụng, mặc định không tự mount token.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-api
  namespace: payments-lab
automountServiceAccountToken: false
```

Đặt `automountServiceAccountToken: false` hữu ích cho ứng dụng **không cần Kubernetes API**, nhưng không chứng minh Pod không còn credentials khác (cloud workload identity, mounted Secret, sidecar, remote API token). Nếu PodSpec tự đặt trường này thì PodSpec override thiết lập ở ServiceAccount theo semantics Kubernetes; kiểm **effective PodSpec** chứ không chỉ SA object.

### 4.2. Projected short-lived tokens là mặc định nên ưu tiên khi có nhu cầu thật

Trong Kubernetes hiện đại, kubelet có thể dùng **TokenRequest và projected ServiceAccount tokens** với audience/expiry/binding thay cho các Secret tokens dài hạn theo lối cũ. Nếu workload cần API, nên dùng đúng audience/TTL được hỗ trợ, SA hẹp, RBAC hẹp và managed rotation. **Không trích token ra stdout, CI logs hoặc gắn vào ConfigMap**. Tài liệu nên giải thích concept, không chạy `kubectl create token` chỉ để thử gửi token sang namespace khác.

### 4.3. Tại sao `create Pod` có thể làm mất phân tách Secret?

Nếu team A được quyền tạo **arbitrary Pod** trong namespace A, họ có thể lựa chọn Secret references/ServiceAccount cho Pod trong namespace đó theo admission constraints. Kubernetes cảnh báo khả năng quản lý Pods có thể cho phép đọc Secrets **mà principal chưa được `get secrets` qua API**, hoặc sử dụng token của SA có đặc quyền cao. Vì vậy **“Team A không được get Secret A2” không đủ** nếu team A được chạy arbitrary code trong namespace chứa A2. Tách workloads theo **mức độ trust**, hạn Pod creation quyền cao, tránh co-locate sensitive admin credentials với untrusted build jobs.

Ví dụ bất lợi: `payments-lab` chứa `payments-api` và một **untrusted PR runner**. Cùng Namespace không có nghĩa ứng dụng PR runner an toàn để dùng chung toàn bộ Secrets/ServiceAccounts trong Namespace đó. Tốt hơn tách PR runner sang namespace/node/sandbox khác, không share CI release keys, không cho runner tự chọn privileged SA và enforce Pod policies từ lúc admission.

### 4.4. Không giả định Secret trong namespace A tự động được mount từ B

Kubernetes Pod volumes `secret.secretName` thông thường tham chiếu đến Secret **cùng Namespace với Pod**; một Pod trong B không thể chỉ ghi `secretName: payments-db` để mount Secret namespaced ở A. Nhưng một **cross-namespace IAM/RBAC permission**, **external secret operator**, **CSI secret provider**, GitOps generator, webhook injector hoặc service API có thể phân phối/đồng bộ dữ liệu bí mật sang B theo cấu hình. **Storage/API direct secret scope và credential distribution architecture khác nhau**; phải kiểm các controllers/permissions trung gian.

### 4.5. `default` ServiceAccount không nên dùng cho mọi app

Kubernetes tạo `default` SA cho một namespace theo behavior thông thường, nhưng app không nên tùy ý dùng nó khi cần permission đặc thù. Tách các SAs: frontend không gọi K8s API (automount false), internal controller có RBAC giới hạn đúng resourceNames/verbs/namespace, CI deploy bot có quyền deploy controller chứ không đọc mọi Secrets, metrics agent quyền logs/metrics riêng. Các RoleBindings phải trỏ chính xác identities, không cấp một ClusterRoleBinding rộng cho tên `default` ở nhiều namespaces.

### 4.6. Quyền đọc log/exec/portforward có thể là kênh exfiltration

Một `pods/log` Role, `pods/exec` permission hay `pods/portforward` không phải quyền xem metadata thuần túy. Logs có thể vô tình chứa tokens; exec/attach có thể truy files/environment của Pod; portforward có thể tiếp cận một service không công khai từ vị trí API client. Kiểm **access logs, RBAC subresources, break-glass processes, egress constraints và token revocation**. Đối với multi-tenant, đừng cấp quyền debug toàn cluster chỉ vì nhóm vận hành cần sửa một Pod.

### 4.7. Khi nào namespace không đủ cho secret isolation?

Nếu một tenant thực sự không được tin và có thể chạy code của riêng họ, việc dùng chung node/kernel, cluster API admission/operators hoặc storage backend có thể để lại rủi ro vượt sang tenant khác dù RBAC SA hẹp. Dùng **namespace + PSA restricted + scoped service identity + NetworkPolicy + per-tenant PVC/encryption** làm baseline; cân nhắc **dedicated nodes/VM sandbox/cluster riêng** khi dữ liệu regulated, hostile users hoặc blast radius không thể chấp nhận.

## 5. Network giữa namespaces: không có chính sách thì thường vẫn kết nối được

### 5.1. Kubernetes Namespace không mặc định tạo network firewall

Kubernetes Pods thường có địa chỉ IP routable trong cluster; một ứng dụng A có thể kết nối tới Service/Pod ở B **nếu CNI/network/firewall không chặn**. Kể cả nhóm A bị RBAC cấm `get pods`/`get services` ở B, họ vẫn có thể biết đích từ DNS, cấu hình ứng dụng, logs hoặc traffic observations. **Thiếu quyền đọc API object không tương đương chặn đường kết nối TCP/UDP.** Do đó phân tách network phải được thiết kế độc lập bằng NetworkPolicy/CNI, service mesh/gateway identities và lớp API authorization phù hợp.

### 5.2. NetworkPolicy là allow-list L3/L4 có tính cộng dồn

`NetworkPolicy` là object **namespaced**, chọn các Pods trong namespace của nó qua `spec.podSelector`. Với những Pods được chọn, policy giới hạn `Ingress`/`Egress` theo rules. Các allow rules từ **nhiều NetworkPolicies có thể cộng dồn**; NetworkPolicy chuẩn không có `deny` priority rule để một policy luôn override một policy allow quá rộng. Kết nối TCP giữa A và B chỉ được phép khi **egress của nguồn** và **ingress của đích** đều cho phép (trong trường hợp các directions đó đang được cách ly); nếu một chiều bị chặn, kết nối sẽ không thành công.

### 5.3. Một `default-deny` NetworkPolicy cho một namespace

```yaml
# LAB/Baseline: chặn ingress và egress của mọi Pod được chọn trong namespace.
# KHÔNG APPLY trên production nếu chưa lập exception DNS/dependencies.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: payments-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

`podSelector: {}` trong **`spec` của policy** nghĩa chọn **mọi Pods trong chính namespace chứa policy**; đây là cú pháp phổ biến để thực hiện default deny. Nhưng nếu cluster CNI **không hỗ trợ NetworkPolicy**, resource tồn tại mà traffic vẫn không bị lọc. Nếu namespace có một policy `allow-all-egress`, tác dụng bảo vệ của default-deny egress sẽ bị mở rộng bởi policy đó. Không gọi `default-deny` là một magic namespace isolation flag.

### 5.4. Phân biệt `podSelector` và `namespaceSelector`

```yaml
# Minh họa policy trong payments-lab:
# CHO phép traffic đến app=api từ Pod role=approved-client
# trong namespaces có label security.example.com/tenant=payments.
# KHÔNG APPLY nguyên trạng nếu labels/ports chưa xác thực.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-approved-clients
  namespace: payments-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              security.example.com/tenant: payments
          podSelector:
            matchLabels:
              role: approved-client
      ports:
        - protocol: TCP
          port: 8080
```

**Một phần tử** `from` chứa cả `namespaceSelector` **và** `podSelector` nghĩa **AND**: Pods có label `role=approved-client` nằm trong namespaces match selector. Hai entries tách biệt dưới `from` sẽ là **OR**, có thể mở quyền cho **tất cả Pods của một namespace** hoặc Pods được chọn theo cách rộng hơn mong muốn. Đây là lỗi YAML indentation gây cross-tenant exposure rất thực tế. `namespaceSelector: {}` trong `from/to` có thể chọn **tất cả namespaces**, không giống `spec.podSelector:{}` ở policy scope; cần review theo vị trí field.

### 5.5. Default-deny egress cũng có thể làm DNS, metrics, image/network dependencies thất bại

Pods cần DNS tới CoreDNS/kube-dns, API gateway, database hoặc observability service. Với `default-deny` egress, DNS UDP/TCP 53 cũng có thể bị chặn cho tới khi allow hợp lệ. Một thiết kế baseline nên thêm **allow DNS đúng endpoint namespace/pod labels**, rồi allow destinations **tối thiểu** theo workload. **Không mở `0.0.0.0/0` hoặc `egress: [{}]` chỉ để “sửa DNS”**; làm vậy triệt tiêu một phần yêu cầu tenant isolation. Tùy CNI/NAT/kube-proxy/DNS NodeLocal, label hoặc Service IP đích có thể khác; cần inspect thực tế và test.

### 5.6. DNS names nhìn xuyên Namespace không tự cấp quyền kết nối

Service trong Kubernetes có FQDN dạng `service.namespace.svc.<cluster-domain>` (thường là `cluster.local`, nhưng tùy cluster). CoreDNS mặc định có thể trả thông tin services ở các namespaces khác, dù network policies không cho phép kết nối. Đây có thể là **information disclosure** nếu tenant cần giấu service topology; cân nhắc DNS policy per-tenant/coreDNS controls theo platform. Nhưng **DNS query được trả lời** không chứng minh kết nối TCP tới Service được phép, và **DNS query bị từ chối** không tự thay thế firewall/network identity control.

### 5.7. Một kết nối mới có thể vẫn được thiết lập qua nhiều đường mạng

Kubernetes Service ClusterIP, headless Service, EndpointSlice, externalName, LoadBalancer, NodePort, Ingress/Gateway/mesh có các đường kết nối/forwarding khác nhau. Một default-deny Pod policy không nhất thiết điều khiển toàn bộ **node-origin traffic, hostNetwork traffic, API-server proxy/portforward hoặc outbound flows sau SNAT** như mô hình Pod IP thuần túy. Đặc biệt `hostNetwork` behavior phụ thuộc CNI; một số triển khai xem traffic hostNetwork như node IP và không áp selector theo namespace như Pod thường. Phải test **các đường truy thực sự được tenant sử dụng**.

### 5.8. NetworkPolicy không thay TLS/mTLS hoặc L7 authorization

NetworkPolicy chuẩn chủ yếu biểu diễn L3/L4 TCP/UDP và SCTP khi CNI hỗ trợ, không phân quyền HTTP route/method/token hoặc mặc định mã hóa Pod-to-Pod traffic. Nếu `payments` cần gọi `analytics` ở một API đã duyệt, cần **application authentication/authorization**, TLS/mTLS hoặc identity-aware service mesh/gateway với policy đúng scope; NetworkPolicy chỉ cho phép traffic đến port/service destination theo rule. Một tenant có được port 443 không đồng nghĩa mọi HTTP request nên được chấp nhận.

### 5.9. CNI implementation và các trường hợp nằm ngoài guarantee

- Nếu CNI không implement NetworkPolicy, object YAML có thể tạo được nhưng **không được enforce**.
- Với ICMP/ARP/non-TCP/UDP/SCTP, behavior của NetworkPolicy chuẩn có thể **không được xác định thống nhất** giữa các implementations.
- Source/destination IP được thấy sau NAT/Service translation có thể khác nơi reviewer dự kiến khi dùng `ipBlock`.
- Traffic từ **node chạy Pod** tới Pod và `hostNetwork` thường có hành vi đặc biệt; policy Pod không tự cô lập node.
- Thay policy có thể **không đóng ngay connections đã tồn tại**, tùy CNI/connection tracking; cần test bằng **connection mới** và xem TTL.
- DNS/service name có thể tồn tại ở nhiều namespaces; destination identification cần kiểm service endpoints và labels được quản trị.

### 5.10. Vì sao Namespace labels trở thành tài sản bảo mật?

Nếu network policy cho phép namespaces có label `security.example.com/tenant=payments` nhưng developers của `analytics` có quyền **patch Namespace labels**, họ có thể cố biến namespace của mình thành tenant Payments đối với selector. `Namespace` là **cluster-scoped**, nên quyền đổi labels này cần được platform kiểm soát bằng RBAC/admission; labels liên quan trust/authorization phải có **protected ownership**. Tương tự một principal có quyền sửa Pod labels có thể ảnh hưởng match của `podSelector`; chỉ RBAC read restrictions không bảo vệ network identity nếu tenant tự gắn `role=approved-client` mà policy tin tuyệt đối.

## 6. Thiết kế NetworkPolicy nhiều nhóm: default deny, DNS và ngoại lệ hai chiều

### 6.1. Đặt mục tiêu kết nối cụ thể trước khi viết policy

Giả sử hai namespace thử nghiệm `payments-lab`, `analytics-lab`. `payments-lab` có Pod `app=payments-client`; `analytics-lab` có Pod `app=analytics-api` nghe cổng **TCP/8080**. Mục tiêu: client Payments được gọi API Analytics **đúng port**, nhưng các Pod khác trong Payments hoặc từ Namespace thứ ba không được gọi endpoint này; cả hai namespaces mặc định deny toàn bộ đường không khai báo. Việc service API chấp nhận request vẫn cần **application authentication** bên cạnh NetworkPolicy.

**Điều kiện bắt buộc trước khi thử:** CNI đã được xác nhận hỗ trợ NetworkPolicy; labels `app` được quản trị và không có policy `allow-all` ngoài ý định; sample image là image **được team duyệt**; CoreDNS path đã biết; lab namespaces **không chứa workload production**. Nếu CNI thiếu enforcement, các NetworkPolicy YAML vẫn có thể được API server lưu—**không đánh dấu isolation PASS**.

### 6.2. Mặc định deny hai chiều cho từng Namespace

```yaml
# TÀI LIỆU LAB: namespace payments-lab.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: payments-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
---
# TÀI LIỆU LAB: namespace analytics-lab.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: analytics-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Không cần `ingress: []`/`egress: []` khi đã khai `policyTypes` và không có allow rules, nhưng nên unit-test ý định bằng policy parser và live CNI. Nếu namespace có policies khác chọn Pod với allow rộng hơn thì **default-deny không ghi đè chúng**; cần audit tập policies cộng dồn. Default deny **có thể chặn DNS**, probe/metrics và service dependencies ngoài ý định, vì vậy không bật ở prod nếu chưa kiểm toàn bộ flows và rollback.

### 6.3. Allow egress nguồn và ingress đích theo exact peers

```yaml
# Chỉ app=payments-client ở payments-lab được egress tới
# app=analytics-api trong analytics-lab trên TCP/8080.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-to-analytics-egress
  namespace: payments-lab
spec:
  podSelector:
    matchLabels:
      app: payments-client
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: analytics-lab
          podSelector:
            matchLabels:
              app: analytics-api
      ports:
        - {protocol: TCP, port: 8080}
---
# Chỉ nhận ingress từ app=payments-client thuộc payments-lab.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-payments-ingress
  namespace: analytics-lab
spec:
  podSelector:
    matchLabels:
      app: analytics-api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: payments-lab
          podSelector:
            matchLabels:
              app: payments-client
      ports:
        - {protocol: TCP, port: 8080}
```

Label `kubernetes.io/metadata.name` được Kubernetes tự điền ở các phiên bản hỗ trợ (hiện đại) và phản ánh tên namespace; ưu tiên nó hoặc một nhãn tenant do platform bảo vệ thay cho nhãn tự khai không tin cậy. **Cần cả hai chiều egress/ingress** nếu cả hai bên có default-deny. Đừng dùng `namespaceSelector:{}` hoặc tách `namespaceSelector`/`podSelector` thành hai list entries chỉ để khắc phục request timeout, vì như vậy có thể cho nhiều namespaces/Pods ngoài dự kiến kết nối.

### 6.4. DNS egress cần tách thành policy riêng và kiểm label thực

```yaml
# MẪU CHỈ DÀNH LAB, phải kiểm nhãn CoreDNS trong cluster trước khi áp.
# KHÔNG xem mặc định "k8s-app=kube-dns" là đúng trong mọi triển khai.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: payments-lab
spec:
  podSelector: {}
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - {protocol: UDP, port: 53}
        - {protocol: TCP, port: 53}
```

Nếu `analytics-lab` cũng có clients cần DNS, tạo **policy tương ứng trong analytics-lab**, không assume một policy trong payments-lab bao phủ cả hai namespaces. Trên cluster dùng NodeLocal DNSCache, mesh DNS proxy hoặc CoreDNS với labels khác, rule này có thể không hoạt động; cần hỏi platform owner về **đích DNS thực tế** và test cả UDP/TCP 53. Một `IPBlock` allowance tới DNS Service IP có thể chịu khác biệt kube-proxy/NAT/CNI, nên không copy bừa từ blog rồi tin tuyệt đối.

### 6.5. Mạng có allow không đồng nghĩa API phía đích cho phép nghiệp vụ

Khi traffic từ Payments đến Analytics đã được NetworkPolicy cho, server Analytics vẫn phải xác minh **caller identity, JWT/mTLS, tenant ID scope, HTTP method/resource authorization và rate limits**. Nếu Analytics API chấp nhận một token chung cho mọi team, lỗi authorization vẫn có thể làm lộ dữ liệu dù egress/ingress đúng. Ngược lại policy chặn traffic có thể do NetworkPolicy, CNI outage, DNS hoặc service health; một `timeout` đơn lẻ chưa đủ xác định nguồn gây lỗi.

### 6.6. Thiết kế negative tests theo đường kết nối, không theo YAML status

| Case | Nguồn | Đích | Kỳ vọng |
| --- | --- | --- | --- |
| `NET-01` | `payments-client`/payments-lab | `analytics-api`:8080 | **ALLOW** ở L3/L4, nếu app/Service sẵn sàng |
| `NET-02` | Pod Payments không có label client | `analytics-api`:8080 | **DENY** bởi ingress/egress network policies |
| `NET-03` | Pod namespace thứ ba không được phép | `analytics-api`:8080 | **DENY** bởi ingress đích |
| `NET-04` | `payments-client` | `analytics-api`:9090 | **DENY** nếu không có policy khác cho port đó |
| `NET-05` | `payments-client` | DNS đã allow | DNS lookup hoạt động nếu endpoint policy đúng |
| `NET-06` | Pod chọn bởi allow-all egress khác | Đích ngoài chính sách | Có thể **ALLOW**: kiểm cumulative policies, không giả fail |
| `NET-07` | `hostNetwork` Pod | Peer protected | **CNI-DEPENDENT**: không mặc định NetworkPolicy bảo vệ |
| `NET-08` | Node chạy Pod | Pod trên cùng node | Node traffic có exceptions; phải kiểm platform protections |

**Expected vs observed:** Nếu không có một benign HTTP server/Service hoạt động trong lab, không thể dùng `connection refused` làm chứng cứ deny: đó có thể là **không có process nghe port**. Nên dùng endpoint có khả năng trả 200 khi được phép, kiểm events/logs/CNI flow deny và test từ **cùng kiểu source Pod**. Các probes phải vô hại (GET health/echo), không dùng payload SSRF, exfiltration hoặc privileged network scanning.

### 6.7. NetworkPolicy không tự quản lý quan hệ với node control plane

Một Pod có thể giao tiếp với kubelet/node APIs hoặc sử dụng UNIX socket mounts mà Kubernetes NetworkPolicy không xem như luồng Pod-IP→Pod-IP thông thường. Những endpoint này phải được bảo vệ bằng **API authn/authz, firewall/CNI host policies, mTLS/port exposure controls, PSA và không hostPath/hostNetwork**; một namespace `default-deny` không loại quyền rootful Docker socket nếu Pod vẫn mount nó. Các CNI nâng cao có **host policies, L7/FQDN policies** nhưng đó là extension riêng, phải biết phiên bản và semantics.

### 6.8. Chính sách network cấp tenant cần tách khỏi quyền sửa labels

Nếu tenant có quyền thay `metadata.labels` trên Pod/Namespace quyết định network allow, các label đó trở thành **authorization claims** và cần được bảo vệ. Có thể dùng protected namespace labels từ platform, dedicated ServiceAccounts, admission validation chặn giả mạo `role=payments-api` và network identity/mTLS của service mesh. Hãy kiểm **đúng actors được quyền update Pod labels, Namespace labels, NetworkPolicies, Gateway/mesh policies**; nếu team A có quyền sửa NetworkPolicy trong chính namespace A, họ có thể **mở egress của mình**, trừ khi tổ chức dùng cơ chế policy mạnh hơn ở cluster/CNI layer không do tenant thay được.

## 7. Pod Security Standards và Admission: giới hạn quyền kernel/host xuyên tenants

### 7.1. Tạo Namespace không mặc nhiên bật Pod Security `restricted`

Kubernetes có **Pod Security Standards (PSS)** với các mức `Privileged`, `Baseline`, `Restricted`; **Pod Security Admission (PSA)** là built-in admission controller có thể áp PSS. `restricted` phù hợp làm baseline mạnh cho nhiều application workloads, đòi hạn privileged escalation, host namespaces, hostPath, một số capabilities, seccomp/non-root và volume types theo phiên bản chính sách. `baseline` chặn các đường leo thang nguy hiểm rõ rệt nhưng ít chặt hơn; `privileged` là mức ít hạn chế, không phải nhãn công nhận workload đã an toàn.

### 7.2. Namespace labels `enforce`, `warn`, `audit` khác nhau

```yaml
# Namespace lab mới, chỉ áp nếu được platform owner cho phép.
# 'latest' biến đổi theo phiên bản Kubernetes: production nên pin
# PSS minor version phù hợp đã QA và có quy trình nâng cấp.
apiVersion: v1
kind: Namespace
metadata:
  name: payments-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
    security.example.com/tenant: payments
```

`enforce` làm **Pod create requests vi phạm PSS bị từ chối**; `warn` cảnh báo cho người gọi; `audit` ghi audit annotation mà không tự chặn. **Enforce không áp trực tiếp để từ chối object Deployment/Job lúc tạo**, mà controller sau đó có thể không tạo được Pods; PSA warn/audit có kiểm workload templates để báo sớm. Vì vậy CI cần validate cả templates, và SRE cần xem ReplicaSet events. Để kiểm coverage, phải xem **PSA config defaults và exemptions**, không chỉ đọc labels hiện có.

### 7.3. Ví dụ Pod có SecurityContext phù hợp với `restricted`

```yaml
# READ/STATIC FIXTURE: chưa pin image digest, không dùng nguyên trạng prod.
apiVersion: v1
kind: Pod
metadata:
  name: secure-worker-example
  namespace: payments-lab
  labels:
    app: secure-worker
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

Đây là **Pod mẫu** cho lab, không chứng minh `busybox:1.36` còn được duyệt/không có CVE ở thời điểm phát hành. Production cần **OCI digest + signer/issuer/policy/scan/SBOM** và functionality tests. `readOnlyRootFilesystem` là hardening thêm, không nên nói mọi phiên bản PSS Restricted đều bắt buộc trường này. Với `runAsUser:10001`, image/command phải hỗ trợ UID non-root; nếu Pod không start, đó là lỗi compatibility, không phải lý do bỏ tất cả securityContext.

### 7.4. PSS Baseline/Restricted bảo vệ **Pod fields**, không tự bảo vệ API/routing/data

Một Pod không có `privileged`, `hostPID`, `hostIPC`, `hostNetwork`, `hostPath` và có seccomp/caps phù hợp vẫn có thể **chạy application code có RCE**, gọi network endpoints được allow, exfiltrate SA secrets đã cấp hoặc làm quá tải DB của tenant khác. PSA không thực thi **NetworkPolicy, Secret namespace ownership, RBAC, resource quotas, image signing hoặc storage encryption**. Các security controls này cần triển khai riêng và xác minh hoạt động.

### 7.5. `enforce` chỉ áp được trong phạm vi và thời điểm có admission

Một Pod tồn tại trước khi team bật `enforce:restricted` có thể **tiếp tục chạy** cho tới khi lifecycle/reconcile thay đổi; PSA không tự xóa tất cả existing violating Pods. Exemptions có thể được cấu hình theo **usernames, runtimeClasses, namespaces** ở API server; một request thuộc exemption có thể bỏ qua cả enforce/warn/audit. **Không cho app developers hoặc compromised controllers tự chọn exempt RuntimeClass/Namespace** khi đó tạo bypass. Bảo vệ namespace label edits/PSA configs, và kiểm existing Pods bằng runtime inventory.

### 7.6. Không trao privileged namespace như “nơi ai cần gì cũng chạy”

`kube-system` hay namespace của CNI/CSI agents có thể cần quyền node cao. Nhưng app user không nên có quyền tạo Pod vào privileged namespace hoặc đổi `pod-security.kubernetes.io/enforce` sang `privileged`. Node agents như CSI, logging, kernel security daemon phải có **namespace + ServiceAccount + image signer + node scope + exact mounts/capabilities + audit + owner**. Một ngoại lệ dành cho agent không được chia sẻ cho Pods của tenant A/B.

### 7.7. PSA không tự kiểm image content trust và mọi admission policy tùy biến

PSS Restricted không xác thực rằng image đến từ trusted registry/workflow, không kiểm CVE/secret scanner hoặc SBOM và không cấm một app giả mạo nhãn `release-approved`. Dùng **image digest pinning + signature/provenance verification** qua CI/admission policy phù hợp (Kyverno/Sigstore Policy Controller hoặc stack khác) nhưng phải kiểm **schema/version/identity/registry scopes**. Một chữ ký hợp lệ của signer không được phép vẫn phải bị policy từ chối.

### 7.8. Kiểm `warn/audit` trước khi enforce có nghĩa nhưng đừng dừng ở đó

Tổ chức có thể rollout theo `warn`/`audit` để phát hiện manifests cũ chưa chuẩn, sau đó bật `enforce` trong namespace app. Tuy nhiên nếu chỉ để `warn`, risk vẫn tồn tại; phải có **deadline, owner, remediation tests và evidence policy đã chặn**. `enforce` có thể gây outage cho các controllers tạo Pods không hợp lệ, nên cần canary với workload inventory và rollback plan chứ không bật ngẫu nhiên toàn cluster.

## 8. ResourceQuota, LimitRange và công bằng tài nguyên giữa nhóm

### 8.1. Namespace không tự cấp “quota CPU/RAM” cho tenant

Tài nguyên vật lý node được share giữa Pods từ nhiều namespaces. `ResourceQuota` giới hạn **tổng requests/limits và số objects** được tạo trong một namespace khi admission plugin hỗ trợ; `LimitRange` đặt **min/max/defaults** cho từng Pod/container/PVC tùy loại. Nếu không cấu hình, tenant có thể tạo nhiều Pods hoặc requests quá mức, khiến scheduler/etcd/IPAM và node gặp áp lực. Nhưng ResourceQuota **không tự cô lập network bandwidth, kernel vulnerabilities, GPU drivers hay I/O noisy neighbors**.

### 8.2. Mẫu ResourceQuota cho một namespace lab

```yaml
# Tùy nhu cầu cluster lab; KHÔNG áp nguyên trạng vào production.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: tenant-budget
  namespace: payments-lab
spec:
  hard:
    pods: "12"
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 4Gi
    requests.storage: 20Gi
    persistentvolumeclaims: "4"
    count/configmaps: "30"
    count/secrets: "20"
```

Một CPU request `2` nghĩa tổng requested CPU của Pods được tính vào quota không được vượt tương ứng (theo semantics ResourceQuota); limit quota tổng tương tự. Khi quota yêu cầu requests/limits, Pods thiếu fields có thể bị admission từ chối trừ khi đã được default với LimitRange. `pods` quota là số Pods không terminal theo semantics; số object/requests có thể thay khi controllers tạo replicas mới trong rollout. **Quota cao hơn capacity nodes không bảo đảm scheduler sẽ tìm được chỗ chạy**.

### 8.3. Mẫu LimitRange để áp defaults/min/max hợp lý

```yaml
# Container defaults cho lab; application capacity planning cần đo riêng.
apiVersion: v1
kind: LimitRange
metadata:
  name: tenant-container-bounds
  namespace: payments-lab
spec:
  limits:
    - type: Container
      min: {cpu: 25m, memory: 16Mi}
      max: {cpu: "1", memory: 512Mi}
      defaultRequest: {cpu: 50m, memory: 32Mi}
      default: {cpu: 250m, memory: 128Mi}
```

Nếu ứng dụng cần nhiều RAM/CPU hơn `max` trong lab, Pod có thể bị reject; **không bỏ quota toàn namespace** để sửa một ứng dụng. Team nên đo thực tế, đưa requests/limits hợp lý, và xem autoscaling/rollout surge trước khi thay ngân sách. `LimitRange` có thể default một số fields khi admission, không nhất thiết thay ngay resources của **Pods đã tạo trước**; kiểm persisted PodSpec/actual cgroups khi cần.

### 8.4. CPU throttling và memory OOM không phải cùng một hiện tượng

CPU limits có thể bị enforce bằng CFS quota/throttling theo cgroups; memory limits có thể gây OOM kill khi workload vượt giới hạn. CPU request ảnh hưởng scheduler/share tương đối; memory request ảnh hưởng scheduling/eviction QoS. **Không lấy `kubectl top` thấp hơn limit làm chứng cứ quota configured đúng**, và cũng không dùng `requests=limits` làm bằng chứng tránh được mọi noisy neighbor. Node disk, network, kernel memory, process count, file descriptors và storage backend vẫn có shared limits/pressure riêng.

### 8.5. PriorityClass và preemption có thể ảnh hưởng tenant khác

`PriorityClass` là **cluster-scoped**; workload được phép dùng priority cao có thể được scheduler ưu tiên/preempt Pods priority thấp hơn theo configuration. Nếu team A được đặt `priorityClassName` tùy ý lên lớp ưu tiên cao hoặc tạo high-priority Pods qua controller, quota CPU/RAM chưa chắc bảo vệ availability của team B. Hạn sử dụng privileged/high PriorityClasses bằng admission/RBAC/ResourceQuota scopes phù hợp; node pools riêng nếu yêu cầu SLO khác nhau.

### 8.6. Cross-namespace affinity/anti-affinity có thể tạo ảnh hưởng scheduling

Pod affinity/anti-affinity được dùng để sắp xếp workloads cùng node/khác node; một anti-affinity `namespaceSelector` rộng có thể **hạn scheduling của workloads thuộc namespaces khác**, tạo noisy-neighbor ở scheduler. Kubernetes có `CrossNamespacePodAffinity` ResourceQuota scope để hạn việc sử dụng cross-namespace affinity terms theo cấu hình admin. Đừng cho tenant tùy ý thay pod/node labels ưu tiên scheduling nếu cần ranh giới mạnh; kiểm `topologyKey`, scheduling constraints, admission policies và cluster capacity.

### 8.7. LimitRange/ResourceQuota không tự ngăn thông đồng/DoS qua network hoặc control plane

Một Pod có CPU limit nhỏ vẫn có thể gửi nhiều requests gây áp lực cho **shared API gateway, DNS, database hoặc Kubernetes API server**, hoặc làm cạn IPs/ports nếu quota không phù hợp. Bổ sung rate limits, APF (API Priority and Fairness), admission object counts, service-layer quotas, NetworkPolicy và independent metrics. ResourceQuota là một phần **fairness**, không phải isolation boundary có bảo đảm cứng cho mọi tài nguyên cluster.

### 8.8. Kiểm quota mà không tạo tải thật

```bash
# Read-only: tránh tạo nhiều Pods hoặc stress tests trên cluster thật.
kubectl -n payments-lab get resourcequota
kubectl -n payments-lab describe resourcequota tenant-budget
kubectl -n payments-lab get limitrange

# Xem thông tin scheduling/resources khi được cấp quyền.
kubectl -n payments-lab get pods -o json \
  | jq '[.items[] | {name: .metadata.name,
                     phase: .status.phase,
                     containers: [.spec.containers[] |
                       {name,requests: .resources.requests,
                        limits: .resources.limits}]}]'
```

Kết quả `Used`/`Hard` từ ResourceQuota là **quan sát tại thời điểm đọc**, không phải dữ liệu tiêu thụ CPU theo giây. Nếu API không cho xem quota/Pods, không kết luận namespace không bị giới hạn; ghi `QUOTA_NOT_VERIFIED` và xin kênh kiểm toán hợp lệ. **Không chạy stress-ng hoặc Pod flood** để kiểm quota trong production; dùng `dry-run=server` với một fixture vượt quota ở sandbox nếu cần test âm.

## 9. Ranh giới node/kernel: điều Namespace không thể bảo vệ một mình

### 9.1. Pod của hai tenants có thể chia sẻ cùng một Linux kernel

Trên worker node Linux thông thường, containers là **processes do cùng kernel quản lý**, dù Kubernetes Namespace của chúng khác nhau. Linux PID/mount/network/user namespaces, cgroups, capabilities, seccomp, AppArmor/SELinux hạn mỗi process, nhưng không tạo kernel/hardware hoàn toàn tách biệt như dedicated VM. Một kernel/CRI vulnerability hoặc workload có quyền host-level nguy hiểm có thể vượt cả Kubernetes API Namespace. Không kết luận “Pod A ở Namespace A nên không thể ảnh hưởng Pod B trên cùng node”.

```mermaid
flowchart TD
    APA[payments-lab / Payment Pod] --> RT[containerd / CRI runtime on worker node]
    APB[analytics-lab / Analytics Pod] --> RT
    RT --> K[Shared Linux kernel, cgroups, LSM, devices, network stack]
    K --> NODE[Node filesystem, kubelet identity, host APIs]
    PSA[Pod Security + seccomp + caps + LSM + no hostPath] --> APA
    PSA --> APB
    SANDBOX[Optional isolated runtime / dedicated node / VM] -. strengthen boundaries .-> K
```

### 9.2. Các cấu hình có thể làm mờ ranh giới node

| Pod/runtime setting | Tại sao nhạy cảm | Baseline cho application tenant |
| --- | --- | --- |
| `privileged: true` | Mở nhiều khả năng/kernel interfaces của container | **DENY** theo PSS/organization policy |
| `hostPID`, `hostIPC`, `hostNetwork` | Chia sẻ namespaces với host, có thể phơi tiến trình/dịch vụ | **DENY** trừ node-agent exception có thẩm quyền |
| `hostPath` | Mount node filesystem/socket/credential vào Pod | **DENY** trong namespace ứng dụng |
| Docker/containerd/CRI socket mounts | Endpoint quản trị runtime trên node, không phải file log | **DENY**, `:ro` không lọc API methods |
| `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, `CAP_NET_ADMIN` | Mở thêm kernel/namespace/network operations | Drop ALL, chỉ add quyền thật sự cần và được duyệt |
| `allowPrivilegeEscalation: true` | Có thể mở đường tăng quyền qua exec/setuid khi config cho phép | `false` theo PSS restricted/organizational baseline |
| `seccompProfile: Unconfined` | Bỏ syscall filtering của container | Dùng `RuntimeDefault`/profile được review |
| Host device access / DRA/GPU plugins | Device drivers/kernel/ioctl, data sharing | Dedicated resource pools/least privileges/driver governance |
| `procMount: Unmasked` hoặc host `/proc` mounts | Mở kernel/process interfaces nhạy cảm | Cấm trừ node agent được phê duyệt |

**Không phải cấu hình nào cũng dẫn đến escape thành công.** Khả năng tác động thực tế phụ thuộc quyền file/LSM/kernel/namespace/daemon mode; tuy nhiên trong mô hình tenant chưa tin nhau, việc **ngăn cấp capability** ngay ở admission là phòng thủ đúng hơn “thử tấn công rồi xem có thành công không”.

### 9.3. Docker socket rootful và CRI socket không phải “tài nguyên thuộc namespace”

Một `hostPath` tới `/var/run/docker.sock` trên node có Docker Engine rootful có thể cho client quản trị daemon với quyền rất lớn nếu socket permissions cho phép. Với Kubernetes hiện đại, nodes thường dùng containerd/CRI-O với endpoints khác; các socket CRI cũng là tài nguyên quản trị node. **Kubernetes NetworkPolicy không phải bộ lọc API calls qua UNIX socket**; hạn truy socket bằng **không mount**, RBAC/admission, node filesystem ACL/LSM và trusted agents, không dựa vào `readOnly:true`.

### 9.4. Kubelet/node identity là blast radius sau container breakout

Kubelet thường có credentials, cấu hình, certificate và quyền giao tiếp control plane; các host paths như `/var/lib/kubelet`, `/etc/kubernetes` hoặc `/run/containerd` có thể chứa metadata/API endpoints nhạy cảm tùy OS. Nếu attacker kiểm được host node, ảnh hưởng không dừng ở một Namespace: có thể liên quan Pods khác trên node, node identity, storage/network agents hoặc Kubernetes API theo permissions thực. Ngay cả **dedicated node cho tenant A** vẫn có control plane/kubelet chung; cần kiểm **node bootstrap credentials, node authorization, NodeRestriction, cloud IAM, runtime monitoring và remediation**.

### 9.5. Node isolation có ích nhưng không phải “cluster isolation”

Sử dụng node pools riêng cho tenants có thể giảm nguy cơ **co-residency**, resource noisy neighbor và blast radius của node breakout. Tuy nhiên **control plane, admission, shared CNI/storage backends hoặc cluster-scoped operators** có thể vẫn dùng chung. Một Pod A trên node riêng không có nghĩa A không thể khai thác một API/webhook được cấp rộng hoặc tấn công B qua network. Node isolation phải đi kèm RBAC/NetworkPolicy/PSS, identity và storage controls.

### 9.6. Taints/tolerations và nodeSelector không tự là security boundary

Taint/toleration giúp scheduler điều phối nơi Pod được đặt; một tenant có quyền sửa PodSpec có thể thử khai toleration/node affinity/selector để nhắm node vốn dành riêng cho nhóm khác nếu admission không cấm. Tương tự tenant có thể gắn labels Pod để tác động affinity/network allow. Một kiến trúc dedicated node pool mạnh cần **protected node labels, policy xác nhận tenant→node mapping, hạn taint/tolerations/priority usage và quyền sửa Node objects**, không chỉ đặt `dedicated=payments` trên node rồi tin rằng Pod B không bao giờ chạy được.

### 9.7. Sandboxed runtimes/VMs giải quyết một số rủi ro kernel sharing

Các lựa chọn như **gVisor** (userspace kernel), **Kata Containers** (lightweight VMs) hoặc các runtime sandbox/VM tương ứng có thể tăng mức cách ly với host kernel/tenant khác, khi được platform hỗ trợ qua `RuntimeClass` và node setup. Nhưng sandbox runtime có cost hiệu năng/compatibility, networking/storage/device limitations, vẫn phải kiểm admission/RBAC/CI/image/security controls. Không cho user tự chọn một `RuntimeClass` có **PSA exemption** mà không được authorization, vì có thể tạo đường bypass.

### 9.8. Khi nào cần cluster riêng?

Đối với khách hàng **không tin nhau**, workloads thực thi code tùy ý, yêu cầu pháp lý cần tách secrets/control plane hoặc rủi ro cluster-scoped operators quá lớn, **dedicated clusters** có thể phù hợp hơn namespace-only. Cluster riêng tăng operational overhead (patching, observability, backup, network interconnect) và vẫn cần IAM/node hardening. Nếu dùng **virtual control planes** chung worker nodes, control-plane isolation mạnh hơn nhưng **data-plane/kernel isolation vẫn chưa được giải quyết tự động**.

### 9.9. Kiểm node placement read-only, không đụng namespace của tenant khác

```bash
# Phạm vi namespace được cấp quyền; xem Pods/nodes liên quan.
kubectl -n payments-lab get pods -o wide
kubectl -n analytics-lab get pods -o wide

# Khi có quyền xem node metadata, chỉ lấy thông tin cần thiết.
kubectl get nodes -o json \
  | jq '[.items[] | {name: .metadata.name,
                     arch: .status.nodeInfo.architecture,
                     os: .status.nodeInfo.operatingSystem,
                     runtime: .status.nodeInfo.containerRuntimeVersion}]'
```

Kết quả có thể cho biết hai nhóm có cùng node không, nhưng `kubectl get nodes` cần permission riêng và host runtime version có thể nhạy cảm. **Không tạo Pod cố ý `hostPID` hoặc privileged** để kiểm node isolation; dùng inventory và policy/admission negative fixtures. Nếu thiếu quyền, giữ `NODE_PLACEMENT_NOT_VERIFIED`.

## 10. Storage isolation: PVC namespaced nhưng PV/CSI/backend có thể chia sẻ

### 10.1. `PersistentVolumeClaim` thuộc Namespace, `PersistentVolume` không thuộc

Kubernetes PVC là resource **namespaced**, dùng để yêu cầu storage. PV là resource **cluster-scoped**, được provision/bind theo lifecycle; `StorageClass` cũng cluster-scoped. Vì vậy `payments-lab/data` và `analytics-lab/data` là hai PVC khác nhau, nhưng dữ liệu thật được quản lý bởi **CSI driver, storage arrays/cloud disks, encryption keys, access modes, reclaim policies và permissions** ngoài ranh giới Namespace đơn giản.

```mermaid
flowchart TD
    PCA[PVC payments-lab/data] --> PVA[PV A cluster scoped]
    PCB[PVC analytics-lab/data] --> PVB[PV B cluster scoped]
    PVA --> CSI[Shared CSI controller / storage backend]
    PVB --> CSI
    CSI --> KEY[Cloud IAM/KMS, tenant encryption and storage ACLs]
    SEC[ResourceQuota, StorageClass policies, CSI RBAC, backups] --> PCA
    SEC --> PCB
```

### 10.2. Namespaced PVC chưa bảo đảm dữ liệu backend không cross-tenant

Khi PV được reclaim và dùng lại không đúng cách, raw block/data có thể còn dữ liệu cũ nếu backend không xóa/sanitize đúng, đặc biệt với storage managed thủ công hoặc `Retain`. `Delete` reclaim policy của dynamic PV thường phù hợp khi muốn tự xoá backend sau PVC deletion, nhưng có thể gây **mất dữ liệu** nếu misconfigured. Vì vậy chọn policy theo data lifecycle, retention, backup, encryption/crypto-erasure và khả năng storage driver; **không có một giá trị reclaimPolicy an toàn cho mọi tổ chức**.

### 10.3. Ví dụ PVC đã scope vào namespace của team

```yaml
# KHUNG THAM KHẢO: StorageClass 'tenant-encrypted' phải tồn tại
# và được platform owner quản lý; không apply nếu không có.
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: invoice-data
  namespace: payments-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: tenant-encrypted
  resources:
    requests:
      storage: 2Gi
```

`ReadWriteOnce` **không có nghĩa** duy nhất một Pod được phép mount PVC; nhiều Pods trên **cùng node** có thể có các patterns chia sẻ, tùy driver và volume mode. `ReadWriteOncePod` (khi hỗ trợ bởi CSI/version) có semantics ràng một Pod và có thể phù hợp nếu ứng dụng yêu cầu; vẫn **không phải encryption hoặc authorization cross-tenant**. Kiểm storage driver, PV binding/reclaim, mount credentials, file ownership, backup/restore IAM và cross-namespace restore workflow.

### 10.4. CSI driver và node plugin là workload có mức quyền cao

CSI controller/Node plugins có thể có cloud credentials, mount devices/host paths, privileged capabilities hoặc node filesystem access. Nếu CSI operator bị chiếm hoặc cấp RBAC rộng, một tenant có thể mất dữ liệu dù PVC RBAC chỉ cho phép namespace của họ. Security review cần **signed plugin image, KMS/IAM scope, per-tenant encryption, node agent isolation, Secret references, audit và upgrade cadence**. Một custom `StorageClass.parameters` do tenant tự chọn cũng có thể kích hoạt backend behaviors ngoài dự kiến nếu CSI driver không validate; đừng cho tenant sửa mọi cluster StorageClasses.

### 10.5. Cross-namespace backup/restore và VolumeSnapshots phải có authorization

Các workloads cần backup/restore có thể đi qua cluster-wide backup operators, VolumeSnapshot controllers hoặc object storage. `VolumeSnapshot` là object namespaced trong các CSI snapshot installations, còn `VolumeSnapshotClass` là cluster scoped. Việc phục hồi một snapshot từ tenant A sang tenant B phải được **platform policy** kiểm đúng chủ sở hữu dữ liệu, key/backup location/restore authorization; không chỉ so tên PVC. Một namespace bị xóa **có thể khởi động xóa nhiều tài nguyên và trigger storage reclaim**, nên namespace deletion là thao tác **có khả năng gây data loss**, không phải cleanup routine vô hại.

### 10.6. `hostPath` và Local PV khiến node/data coupling tăng cao

`hostPath` trực tiếp mount path trên worker node, có thể làm lộ kubelet credentials/host data; PSA Baseline/Restricted cấm hostPath với application Pods. Local PV cũng gắn storage với node theo cơ chế quản trị, và backend security/placement vẫn cần đánh giá; **không tự quy Local PV = unsafe hostPath**, nhưng không gọi nó “tenant isolated” nếu thiếu disk encryption/permission/reclaim/backup. App nhiều tenants nên ưu tiên PVC động, IAM/key isolation và CSI drivers đã được review.

### 10.7. StorageQuota không giới hạn mọi loại I/O hoặc dữ liệu runtime

`ResourceQuota` có thể giới hạn PVC count/requests.storage và StorageClass-specific quotas; `LimitRange` có thể đặt max/min PVC size. Tuy nhiên quotas này **không tự hạn IOPS, bandwidth, API requests đến object storage, database transactions hoặc metadata contention** của backend. Một tenant có 2Gi volume vẫn có thể gây áp lực I/O nếu driver không enforce QoS. Cần storage-level quotas/throttling, per-tenant pools và monitoring.

### 10.8. Kiểm storage metadata mà không đọc nội dung tenant khác

```bash
# Chỉ trong namespace được cấp quyền.
kubectl -n payments-lab get pvc -o wide
kubectl -n payments-lab get pvc -o json \
  | jq '[.items[] | {name: .metadata.name,
                     uid: .metadata.uid,
                     storageClass: .spec.storageClassName,
                     accessModes: .spec.accessModes,
                     boundPV: .spec.volumeName,
                     phase: .status.phase}]'

# Xem StorageClass/PV chỉ khi được platform owner cấp quyền.
kubectl get storageclass
```

Đừng lấy tên PV là bằng chứng nội dung an toàn/đã xóa; cần external storage audit và lifecycle evidence. **Không mount PVC của tenant khác hoặc đọc snapshot** để thử cách ly. Chỉ cần RBAC check và policy unit tests trong lab.

## 11. Operators, CRDs và admission: thành phần có thể hành động xuyên Namespace

### 11.1. Một operator có thể trở thành “người đại diện đặc quyền” cho tenants

Operator thường đọc Custom Resources (CRs) và tạo/sửa Deployments, Services, Secrets, PVCs, Cloud resources hoặc Namespaces để reconcile desired state. Ví dụ một operator quản trị cơ sở dữ liệu theo dõi `DatabaseClaim` trong mọi namespaces và tạo database/credential cho mỗi tenant. Tenant A chỉ được `create DatabaseClaim` trong A, nhưng nếu operator tin tuyệt đối vào các field `namespace`, `secretRef`, `adminRole` hoặc `storageClass` bên trong CR, việc tạo một CR có thể yêu cầu operator làm hành động **mà tenant trực tiếp không được RBAC cấp**.

Đây là rủi ro **confused deputy**: security boundary cần dựa trên **authorization và validation trong operator**, không chỉ quyền `create` một CR namespaced. Phải test rằng tenant A không thể tham chiếu/đổi resources của B, không tự cấp cloud IAM role của B và không giả mạo owner labels/annotations do controller tin.

### 11.2. CRD cluster-scoped, CR objects có thể namespaced hoặc cluster-scoped

Định nghĩa `CustomResourceDefinition` tồn tại ở **cluster scope** và mô tả `spec.scope: Namespaced` hoặc `Cluster` cho CR instances. Khi namespace A có quyền tạo một namespaced CR, scope API chặn thao tác trực tiếp ngoài namespace theo RBAC; tuy nhiên **logic của controller** có thể dùng fields CR để thao tác cluster-wide. Không coi `spec.scope: Namespaced` trong CRD là proof rằng controller chỉ ảnh hưởng namespace đó.

### 11.3. RBAC dành cho operator phải hạn cả verbs lẫn namespaces nếu có thể

Một operator chạy cluster-wide có thể cần `list/watch` CRs/Pods ở nhiều namespaces, nhưng quyền `get/list secrets` hoặc `create clusterrolebindings` toàn cluster thường quá rộng nếu nhiệm vụ không thực sự yêu cầu. Cân nhắc operator per-tenant namespace, scoped ServiceAccount, admission validation, separate cloud IAM roles, namespace allowlists và controllers với bounded reconciliation. Với cluster-wide controllers không thể scope chặt, coi chúng là **high-trust infrastructure**, dùng image signer/provenance, CI approvals, runtime hardening, egress và dedicated node pools.

### 11.4. Admission webhook có thể cấp quyền hoặc gây DoS trên quy mô cluster

`MutatingWebhookConfiguration` và `ValidatingWebhookConfiguration` là tài nguyên **cluster-scoped** có thể ảnh hưởng requests ở nhiều namespaces nếu `namespaceSelector`/`objectSelector`/rules match. Một mutating webhook bị cấu hình sai có thể thêm sidecar privileged, sửa `serviceAccountName`, image/volume hoặc annotations; validating webhook bị lỗi/fail-close có thể chặn Pods/new releases trên nhiều teams. **`failurePolicy: Ignore` có thể biến outage thành fail-open** trong một số controls; `Fail` có availability trade-off. Cần risk owner phê duyệt failure behavior, webhook TLS/cert rotation, versions, namespace selectors và HA/monitoring.

### 11.5. `namespaceSelector` phụ thuộc nhãn Namespace được quản lý đúng

Một admission policy chỉ match namespaces có `security.example.com/enforce=restricted` sẽ bị bỏ qua nếu một tenant có thể xóa/đổi label. Do đó Namespace labels dùng cho **RBAC/NetworkPolicy/admission/GitOps tenancy** phải được quản lý như **tài sản bảo mật**, không như tags tùy ý. Chỉ nhóm platform/security có quyền cập nhật nhãn nhạy cảm, và cần audit khi chúng thay đổi. Trường `objectSelector` dựa trên Pod labels cũng cần xem app developers có thể tự quyết định matching hay không.

### 11.6. ValidatingAdmissionPolicy cần Binding và phạm vi khớp để enforce

`ValidatingAdmissionPolicy` dựa trên CEL và `ValidatingAdmissionPolicyBinding` là cơ chế admission có thể thực hiện các ràng buộc mà không cần webhook riêng. Nhưng **chỉ tạo Policy object chưa thực thi gì** nếu không có Binding/match; `validationActions: [Deny]` khác `Audit`/`Warn`. Một policy trên `pods` chỉ chặn Pod requests, không nhất thiết từ chối Deployment template lúc submit; controllers có thể bị chặn sau đó khi tạo Pods. CI cần **render và kiểm workload templates**, không dựa riêng vào API Pod creation admission.

### 11.7. Một policy mẫu chặn `hostPath` trong application namespaces

```yaml
# THAM KHẢO / KHÔNG APPLY vào cluster thực khi chưa được duyệt.
# Kiểm Kubernetes API version và binding selectors trên cluster lab.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: app-pod-no-hostpath.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: '!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.hostPath))'
      message: 'Application Pods cannot use hostPath volumes'
---
# Binding chỉ cho namespace có nhãn được platform owner quản lý.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: app-pod-no-hostpath-binding.example.com
spec:
  policyName: app-pod-no-hostpath.example.com
  validationActions: ["Deny", "Audit"]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/app-policy: "enforced"
```

**Quan trọng:** Policy này cố ý **cấm mọi `hostPath`** trong application scope, không chỉ `/var/run/docker.sock`. Nó **không** ngăn Docker daemon remote TCP mTLS credentials, privileged cloud API key hoặc tất cả CSI backends; cần các policies khác. Nếu Pod đã tồn tại, tạo policy không tự xóa Pod đó. Namespace `payments-lab` phải có label `security.example.com/app-policy=enforced` bởi **platform admin** để Binding match, không có nghĩa PSA `restricted` tự bật theo nhãn này.

### 11.8. Cluster-wide default policy không phải một Namespace object

Kubernetes NetworkPolicy chuẩn là namespaced và không có một built-in `GlobalNetworkPolicy` object portable áp toàn cluster; một số CNIs cung cấp custom clusterwide policies. PSA đặt constraints qua Namespace labels và cluster-wide admission config, nhưng có exceptions; VAP/third-party policies có phạm vi matching khác nhau. Không nói “Namespace A đã default deny thì Namespace B cũng tự an toàn”. Onboarding tool phải tạo/cập nhật **đúng policy objects và verify enforcement từng namespace**, có admission/CI guard ngăn team tự gỡ protections.

### 11.9. Operator/extension security là nơi cần conformance tests giữa tenants

Một hệ thống kiểm toán tốt có fixtures: tenant A tạo CR hợp lệ → operator chỉ tạo resources thuộc A; tenant A cố tham chiếu B → **DENY**; tenant A đổi labels có ý nghĩa authorization → **DENY**; webhook down → failure behavior theo policy; operator SA compromise → alerts và scope containment. Thực hiện tests trong cluster sandbox với **CR vô hại**, không yêu cầu tạo privileged workloads, đọc Secrets thật hoặc tác động cloud resources production.

## 12. Ingress, Gateway, DNS và service mesh: ranh giới ở tầng ứng dụng

### 12.1. Service DNS name chứa Namespace nhưng không phải IAM boundary

`metrics.analytics-lab.svc.cluster.local` là ví dụ FQDN theo cấu hình cluster domain mặc định thường gặp. Một Pod Payments có thể gửi DNS query tới tên đó nếu DNS policy cho phép, nhưng **biết tên service** không cấp quyền đọc Service object qua Kubernetes API, cũng không bảo đảm có đường TCP hoặc HTTP authorization. Khi cần giấu service discovery metadata giữa tenants, phải xét **CoreDNS policy, DNS caching và public endpoints** riêng; không chỉ đặt `namespace` khác.

### 12.2. Kubernetes Service và Ingress vẫn có edge routes dùng chung

Một Ingress Controller hoặc API gateway có thể phục vụ nhiều tenants trên cùng public load balancer/TLS cert infrastructure. Tuy một `Ingress` là object namespaced, **IngressClass và ingress controller deployment/config** có thể là cluster-wide/shared; annotations, host/path routing và TLS secret references có thể có tác động lớn nếu controller hỗ trợ extension behavior. Phải giới hạn tenants được phép khai hostnames, wildcard routes, external IPs và sensitive annotations; bảo vệ quyền sửa shared controller. Không coi “Ingress ở namespace A” nghĩa traffic không đi qua infrastructure chung với B.

### 12.3. Cross-namespace Gateway API references cần chính sách đồng ý rõ

Gateway API phân tách `GatewayClass` (cluster-scoped) và các đối tượng như `Gateway`, `HTTPRoute`, `ReferenceGrant` (thường namespaced trong APIs tương ứng). Cross-namespace route→Gateway attachment chịu `allowedRoutes` theo Gateway listener và policy kiểm quyền; một số **cross-namespace references** như route backend/Secret phụ thuộc **ReferenceGrant được tạo ở namespace đích** theo Gateway API. Không giả định Gateway API cho phép tham chiếu resources ở mọi namespaces, cũng không tự cho route team A chọn backend B khi B chưa cho phép. Review cả **gateway listener namespace selectors, ReferenceGrants, DNS hostnames và controller implementation**.

### 12.4. Service mesh có thể thêm mTLS/L7 policy nhưng không phải phép màu

Một service mesh có thể cấp workload identity/mTLS và policies ở HTTP/gRPC layer, giảm rủi ro tin vào Pod IP/namespace labels. Tuy nhiên có thể có **sidecar injection, init containers, mesh CNI, shared CA/key issuance, control plane permissions, bypass paths và fail-open behavior**. Kiểm issuer/trust domain, namespace/service account identity, workload-to-workload authorization, egress gateways, certificate rotation và TLS termination. Một Pod `hostNetwork`/host socket có thể có đường kết nối khác không đi qua sidecar; cần threat model đường bypass.

### 12.5. Một rule NetworkPolicy `allow TCP:443` không phải API authorization

Ngay cả khi L3/L4 policies chỉ cho tenant A gọi B port 443, server B có thể chấp nhận một session/token không thuộc A nếu logic authz sai. Vì vậy API phải xác minh **caller identity, tenant ID, resource ownership và action**, không dựa vào header do client tự khai như `X-Tenant: payments` nếu không xác thực. Trong mô hình multi-customer, cả **tenant isolation ở tầng dữ liệu** (DB row-level ownership, per-tenant encryption/schema) cũng quan trọng; Kubernetes Namespace không tách bảng database dùng chung.

### 12.6. ExternalName/egress và SSRF làm thay đổi giả định mạng

Kubernetes Services kiểu `ExternalName` có thể dùng DNS alias tới tên khác; Ingress/Gateway/mesh có thể route tới backend ngoài cluster theo capabilities của controller. Một workload bị SSRF có thể gọi endpoints internal/control plane nếu network/API boundaries lỏng. `NetworkPolicy` chuẩn không phải FQDN allowlist hoàn chỉnh; IPBlock/NAT/DNS có limitations. Hạn **egress**, metadata service/cloud IAM, internal API authorization và L7 proxy policies theo platform. Không thực hành bằng request tới cloud metadata tokens thật hoặc host-admin endpoints.

### 12.7. Cross-namespace telemetry phải hạn data access

Shared log/metrics/tracing collectors có thể cần đọc dữ liệu từ nhiều namespaces, và dữ liệu ứng dụng có thể chứa PII/secrets. Nên dùng **per-tenant access controls, trusted collector ServiceAccounts, log redaction, storage retention và query authorization**; không cấp mọi developer quyền đọc logs của mọi namespace chỉ vì Prometheus/ELK dashboard dùng chung. Chế độ multi-tenant của observability backend phải được kiểm riêng, không suy từ Kubernetes `metadata.namespace` trên log labels.

### 12.8. Về bảo mật TLS certificates và wildcard hostnames

Nếu dùng wildcard certificate hoặc shared gateway, một lỗi cấu hình routing/TLS Secret distribution có thể để tenant A phục vụ hostname thuộc tenant B, tạo nguy cơ impersonation/phishing hoặc gửi data sai backend. Hạn quyền tạo `Ingress`/`HTTPRoute`, validate allowed hostnames/parentRefs/ReferenceGrants, bảo vệ certificate Secret managers và log route changes. Có thể cần **dedicated IngressClass/Gateway, per-tenant DNS zone hoặc cluster riêng** khi tenants có quyền tự quản lý public domains.

### 12.9. Những sai khác cần kiểm trong test traffic

| Tình huống | Kubernetes object có thể đúng | Vì sao vẫn phải test |
| --- | --- | --- |
| `NetworkPolicy` deny Pod B | Pod/namespace selectors match | Một Gateway/NodePort khác có thể tạo đường ingress khác, hoặc CNI không enforce |
| DNS chỉ trả tên trong Namespace | CoreDNS config theo policy | Cache/alternate resolver có thể còn expose metadata |
| Mesh mTLS enabled | Mesh policy/annotations tồn tại | Workload không được inject, trust domain lệch hoặc sidecar bypass |
| Gateway API ReferenceGrant đúng | Route/backends được authorize | Controller implementation/hostnames/paths có thể vẫn sai |
| RBAC `get services` deny | Control-plane API chặn | Pod vẫn có thể kết nối Service IP/host đã biết nếu network allow |
| Ingress rule team A | Ingress object namespaced | Controller shared có thể cho host/path conflicts hoặc annotation nguy hiểm |

**Không sử dụng “cổng nghe thành công” làm bằng chứng tenant data an toàn.** Một positive GET health chỉ kiểm một đoạn network path; phải có negative tests, identity-aware authorization và audit theo risk tier.

## 13. Threat modeling: các đường vượt ranh giới giữa hai nhóm

### 13.1. Bắt đầu từ tài sản và quyền ban đầu của actor

Một security review không bắt đầu bằng câu “namespaces đã khác thì chắc chắn an toàn”. Thay vào đó, chọn **actor (T0)**, **tài sản cần bảo vệ**, **đường đi khả dĩ**, **kiểm soát đã có** và **bằng chứng hiện tại**. Ví dụ actor T0 là một developer của Payments có quyền `create deployments` trong `payments-lab`, một Pod Payments nhận input Internet bị RCE, một untrusted CI PR job, hoặc một attacker đã kiểm được operator credentials. Mỗi T0 có attack paths và blast radius khác nhau.

| Tài sản cần bảo vệ | Chủ thể có authority chính | Rủi ro nếu policy bị cấu hình sai |
| --- | --- | --- |
| Secrets, ServiceAccounts và Pods của Analytics | Analytics owner, Kubernetes authz/admission | Team A xem được secrets hoặc chạy Pod dưới identity B |
| Network API/database của Analytics | Analytics app, NetworkPolicy/CNI, API authz | App A nói chuyện/đọc dữ liệu B không được phép |
| Node kernel/kubelet/container runtime | Platform node owners, CRI/LSM | Container A ảnh hưởng host và Pods B cùng node |
| CSI backend/PVs/KMS | Storage/cloud platform admins | Data B bị mount/restore/read hoặc xóa sai lifecycle |
| RBAC ClusterRoles/Bindings | Platform/security administrators | Tenant A có quyền toàn cluster qua binding rộng |
| Namespace labels/quota/policy | Platform namespace controller/admission | Team A tự đổi labels để bypass allowlist/PSA |
| Ingress/Gateway/webhook/operator | Shared platform controllers | Tenant A khai CR/Route gây thay đổi tài nguyên của B |
| CI registry signer/provenance | Trusted release/signing service | Signed image của actor không được phép chạy ở Namespace B |
| Shared DNS/APIs/logs | Platform observability/edge controllers | Service topology/PII/token của B lộ qua shared service |

### 13.2. Attack scenarios và kiểm soát cắt đường tác động

| ID | Điều kiện ban đầu | Đường tác động | Kiểm soát phù hợp | Test/telemetry không gây hại |
| --- | --- | --- | --- | --- |
| `TEN-01` | A được bind ClusterRole rộng bằng ClusterRoleBinding | Đọc/sửa objects namespace B | Namespace-scoped RoleBindings, RBAC review | `kubectl auth can-i` đúng principal A/B |
| `TEN-02` | A được tạo Pod tùy ý trong namespace có Secret/SA đặc quyền | Chạy code dùng identity được cấp cho Pod | Workload creation policy, SA restrictions, tách workloads trust tiers | Admission fixture và RBAC review, không đọc Secret |
| `TEN-03` | Pod A có thể gọi Pod B khi không NetworkPolicy | Unauthorized service calls | Default deny + scoped ingress/egress + L7 authz | Benign GET to test echo + CNI flow evidence |
| `TEN-04` | A có quyền đổi Namespace labels | Tự nhận nhãn tenant B dùng trong NetworkPolicy/Gateway/PSA | Protected labels/RBAC/admission | Test quyền update namespace metadata bằng auth review |
| `TEN-05` | Pod A được bật privileged/hostPath | Host/kernel/CRI access có thể ảnh hưởng B | PSS Restricted, no host sockets, LSM/sandbox | Admission dry-run DENY fixture |
| `TEN-06` | A có quyền chọn node/tolerations không bị policy giới hạn | Co-locate trên node của B hoặc gây scheduling issues | Protected node pools/labels/admission/policy | Read-only node placement, schedule policy tests |
| `TEN-07` | Operator cluster-wide tin CR fields do tenant nhập | Controller cấp Secrets/PVs/IAM ngoài scope A | Validate references/ownership/namespace, bounded operator SA | CR negative tests trong sandbox với fake references |
| `TEN-08` | CSI/reclaim policy sai | Dữ liệu B còn lại trên reused volume hoặc backup | Encryption/erase/retention, scoped storage classes | Policy/metadata/reclaim audit, không mount dữ liệu B |
| `TEN-09` | Team A được tạo wildcard HTTPRoute/Ingress | Hostname hoặc backend route của B bị chiếm | Gateway allowedRoutes/ReferenceGrant, hostname ownership | Policy readback, dry-run route fixture |
| `TEN-10` | Namespace ResourceQuota không có/hạn nhỏ | Pod flood/object count, scheduler/etcd/IP exhaustion | Quotas, APF, limits, admission object-count | Read quota + single benign dry-run vượt limit |
| `TEN-11` | Node A bị compromise qua kernel/runtime | Node credentials và workloads B trên cùng node | Dedicated nodes/sandbox, kubelet authz, IR | Node placement/audit/LSM evidence, không exploit |
| `TEN-12` | CNI không hỗ trợ NetworkPolicy hoặc policy `allow-all` mới | Cross-namespace egress bất ngờ | CNI capability tests, policy inventory/change control | Positive/negative TCP tests và CNI telemetry |
| `TEN-13` | Shared logs đọc bởi developer A | PII/token từ B bị xem qua logging backend | Per-tenant observability RBAC/redaction | Authz tests trên **dữ liệu giả**, không log thật |
| `TEN-14` | CI runner A có registry signer/admin KMS role | Build/publish container image không authorized | Trust separation, protected release OIDC, OCI signer policy | Verify exact subject/identity trên test image |
| `TEN-15` | PSA chỉ `warn`, namespace exempt hoặc labels đổi | HostPath/privileged Pod được admit | PSA `enforce`, restrict exemptions and namespace updates | Server-side dry-run negative Pod fixture |
| `TEN-16` | Secret manager operator share cloud role nhiều tenants | App A gọi cloud API đọc B | Scoped workload identity + IAM/resource policies | IAM permission simulation/audit, không request thật |
| `TEN-17` | App A có legitimate route tới B nhưng app B thiếu tenant authz | Đọc B rows/objects qua API | Caller authn/authz, tenant ownership in DB/API | Test synthetic tenant data, never real PII |
| `TEN-18` | Webhook/cluster policy service bị lỗi hoặc bị chiếm | Admission fail-open/deny-all, policy bypass hoặc cluster-wide outage | HA, fail behavior, signed config, audit, scoped privilege | Staging failure simulation, không stop prod webhook |

**Từng kịch bản là giả định, không chứng minh đã có sự cố.** Ví dụ Pod A và B cùng node không có nghĩa A đã thấy dữ liệu B; nhưng nếu A chạy untrusted code trên cùng kernel, residual risk cần được đánh giá. Ngược lại một test mạng trả `Connection refused` không chứng minh NetworkPolicy DENY nếu server test không listen.

### 13.3. Hai chuỗi rủi ro dễ bị bỏ qua

**Chuỗi A — RBAC hợp lệ nhưng secret isolation thất bại:** A được deploy Pods trong một Namespace chứa workload quản trị và Secrets nhạy cảm. Dù A không được `get secrets` trực tiếp, quyền chạy tùy ý Pod hoặc chọn ServiceAccount/Secret volume có thể gián tiếp tiếp cận các tài nguyên đó khi không có admission/hạn workload creation. **Nguyên nhân** là phân nhóm theo tổ chức thay vì **theo mức độ trust/capabilities**; biện pháp là tách Namespace/SA, policy cho phép tạo Pods có kiểm soát và không co-locate admin secrets với untrusted code.

**Chuỗi B — NetworkPolicy trên giấy nhưng network vẫn mở:** `payments-lab` có default-deny, nhưng một policy khác do team tự tạo có `egress: [{}]`, hoặc CNI không implement NetworkPolicy. Pod A vẫn gửi được traffic tới backend B nếu ingress B cũng cho phép/không bị isolate. **Nguyên nhân** là hiểu nhầm các allow rules cộng dồn hoặc chỉ kiểm object YAML. Biện pháp là kiểm **tập policies hiệu dụng, CNI và probes**; bảo vệ quyền tạo/đổi policies và selectors.

### 13.4. Thay đổi trust boundary khi có cluster operators dùng chung

Một ClusterRoleBinding trong cluster có thể cấp quyền API mạnh cho operator, nhưng tenant A chỉ có quyền tạo namespaced CR input. Nếu operator xử lý CR field `targetNamespace` không validate, tenant A có thể khiến operator thao tác trong B. Đây là đường vượt ranh giới **không cần quyền kubectl trực tiếp vào B**. Khi review multi-tenancy, cần kiểm **operator docs, allowed reference semantics, validation webhook, controller SA roles, audit of generated objects** và test negative cross-ns CR fixtures. `metadata.namespace` của CR input không tự giới hạn logic controller.

### 13.5. Residual risk phải ghi theo evidence, không theo tên “tenant isolated”

| Kết luận kiến trúc | Evidence cần có | Rủi ro còn lại |
| --- | --- | --- |
| `CONTROL_PLANE_SCOPED` | RBAC authorization tests + ClusterRoleBinding audit + operator scope | Shared API/webhooks/cluster-scoped admins |
| `NETWORK_ISOLATED_IN_SCOPE` | Default deny + allowlist + CNI real probes + policy snapshot | HostNetwork/node traffic, L7 API authz, future label changes |
| `POD_RESTRICTED` | PSA enforce/audit + live Pod specs, no hostPath/privileged | Kernel/container runtime vulnerabilities, credentials granted to app |
| `RESOURCE_BUDGETED` | ResourceQuota/LimitRange enforcement + actual node capacity | Storage I/O, network throughput, control-plane noisy neighbors |
| `STORAGE_SCOPED` | PVC/PV/CSI binding + tenant KMS/IAM/reclaim evidence | Shared drivers/operators/backup backend |
| `TENANT_STRONGLY_ISOLATED` | Dedicated node/VM/cluster controls plus above evidence | Shared cloud/IAM/edge services depending architecture |

Không đặt nhãn `HARD_ISOLATED` chỉ vì Namespace có PSA `restricted`; có thể vẫn dùng chung kernel, CNI, CSI và API control plane. Mức tin cậy cần được security architect/risk owner phê duyệt dựa vào threat model và tác động dữ liệu.

### 13.6. Trường hợp tenant A cần gọi B hợp lệ

Không phải mọi cross-namespace access đều sai. Hệ thống có thể yêu cầu Payments gửi một event sang Analytics gateway. Khi đó tạo **hợp đồng rõ**: source SA/workload, destination service/port/protocol, API identity, methods/scopes, rate limits, encryption, monitoring và expiry. NetworkPolicy cấp path hẹp; API authorization ở B kiểm caller/tenant; một policy external data sharing xác định những fields được gửi. **Cho phép có chủ đích** khác “bật allow-all cross namespace”.

## 14. Chọn mô hình multi-tenancy phù hợp với mức độ tin cậy

### 14.1. Các mô hình cách ly theo phổ mức độ và chi phí

| Mô hình | Cách ly chính | Lợi ích | Giới hạn và rủi ro còn lại |
| --- | --- | --- | --- |
| **Một Namespace cho nhiều workloads của cùng nhóm** | Resource names, RBAC, quotas, policy chung | Đơn giản, dễ onboarding | Workloads cùng Namespace có thể share secrets/SA surface, không thuận lợi tách trust levels |
| **Một Namespace mỗi workload/tenant** | Namespaced policies/identity riêng hơn | Dễ least privilege, quản lý network/quota riêng | Vẫn shared control plane/nodes/kernel/CSI/CNI |
| **Namespaces + dedicated node pools** | Tách nơi chạy Pods theo tenant | Giảm shared-kernel co-residency/noisy neighbor | API/kubelet/CSI/CNI/cluster-scoped controllers vẫn chung; placement policy phải enforce |
| **Namespaces + sandboxed RuntimeClass** | Userspace kernel/lightweight VM theo runtime | Hạn host kernel attack surface cho untrusted code | Runtime compatibility, performance, network/storage integration, control plane vẫn chung |
| **Virtual control plane mỗi tenant** | Tách API server/controllers/cluster scope ở tầng ảo | Tenant có thể quản lý nhiều cluster-scoped APIs trong vCluster | Host cluster/worker nodes/shared data plane và syncer vẫn là trust boundary |
| **Dedicated Kubernetes cluster/tenant** | Tách control plane và nodes theo cluster topology | Blast radius tách rõ hơn, dễ compliance boundary | Cloud account/IAM/edge/registry có thể vẫn share; vận hành/phí cao |
| **Dedicated hardware/isolated account** | Ranh giới hạ tầng mạnh hơn theo yêu cầu | Có thể đáp ứng mức trust cao/regulated workloads | Cost và complexity lớn, vẫn phải patch/harden/audit |

Các mô hình có thể phối hợp: ví dụ mỗi khách hàng có Namespace và sandboxed runtime trên dedicated nodes trong một shared cluster; hoặc mỗi tổ chức khách hàng lớn có cluster riêng, mỗi microservice vẫn dùng Namespace và PSS. **Không mô hình nào loại bỏ nhu cầu API/identity/data security ở tầng ứng dụng.**

### 14.2. “Một namespace cho một nhóm” chưa luôn là phương án tốt nhất

Nếu `payments` gồm frontend public, backend xử lý PII, CI runner untrusted PR và node operator cùng trong `payments`, một Namespace chung dễ tạo **quyền ngang sai**. Có thể chia thành `payments-web`, `payments-data`, `payments-jobs`, `payments-ci-untrusted` với policies/identities/quotas khác nhau. Tuy nhiên số namespace tăng cũng tăng complexity và nguy cơ thiếu default policies; cần **onboarding controller/templates** tạo các ràng buộc thống nhất, không dựa mỗi developer nhớ từng bước.

### 14.3. Không nên dùng Kubernetes Namespace như boundary duy nhất giữa dev và production nhạy cảm

Dev/test đôi khi chạy **untrusted source, debug images, dependency builds và secret scans chưa duyệt**, trong khi production giữ PII/payment credentials. Nếu chỉ tách dev/prod bằng hai namespaces cùng node/kernel/control plane/cluster admins, blast radius của dev compromise có thể ảnh hưởng prod. Có thể dùng **separate clusters/cloud accounts, dedicated nodes hoặc sandbox** theo mức độ rủi ro, bảo vệ CI signer/registry roles và external credentials. Điều này là quyết định risk/cost, không phải khẳng định mọi tổ chức luôn bắt buộc cluster tách biệt.

### 14.4. Mẫu “tenant profile” để onboarding có thể kiểm toán

```yaml
# Hợp đồng thiết kế, KHÔNG phải Kubernetes CRD áp được ngay.
tenant_profile: internal-team-sandbox-v1
tenant: payments
namespaces:
  - payments-lab
owner: platform-payments
threat_model:
  untrusted_user_code_allowed: false
  regulated_data: false
  shared_node_with_other_teams: true
control_plane:
  namespaced_rbac_only: true
  clusterrolebinding_exception: NONE
  namespace_labels_protected: true
  operator_cross_namespace_refs: DENY_BY_DEFAULT
data_plane:
  network_default_deny_ingress_egress: true
  pod_security_admission_enforce: restricted
  hostpath: DENY
  privileged: DENY
  serviceaccount_token_automount_default: false
  storageclass: ORG_APPROVED_ENCRYPTED_CLASS
  csi_data_owner_policy: ORG_APPROVED
resources:
  resourcequota: REQUIRED
  limitrange: REQUIRED
  pod_priority_allowlist: ORG_APPROVED
evidence:
  rbac_cross_namespace_negative_tests: NOT_RUN
  networkpolicy_negative_tests: NOT_RUN
  psa_restricted_negative_tests: NOT_RUN
  cni_enforcement_verified: NOT_VERIFIED
  node_isolation_level: SHARED_KERNEL
decision: INCONCLUSIVE
```

Tất cả `ORG_APPROVED`, `NONE`, `NOT_RUN`, `INCONCLUSIVE` là **placeholder/report states**, không phải kết quả đã áp vào cluster. Một tenant production xử lý regulated data cần profile khác, ví dụ dedicated runtime/node/cluster và KMS/IAM policy. Platform có thể dùng Config Management/OPA policy templates để hiện thực profile nhưng phải **version hóa schema và test**.

### 14.5. Tách cluster-scoped operations ra khỏi quyền self-service của tenant

Những việc tenant thường không được tự thực hiện: tạo/đổi Namespace, mutate protected labels, cấp ClusterRoleBinding, thay admission webhooks/PSA exemptions, sửa Node labels/taints, cài CRD/StorageClass/RuntimeClass, thay CNI/CSI operators, đọc kubelet/daemon sockets, cấp high PriorityClass. Có thể cung cấp **self-service API** của platform để yêu cầu các thay đổi có review, thay vì trao raw cluster-admin credential.

### 14.6. Namespace lifecycle cần quản lý cả tài nguyên tồn dư và bằng chứng

Khi offboard một team, không xóa Namespace để “dọn nhanh”: thao tác delete namespace có thể xóa nhiều resources namespaced, kích hoạt storage reclaim, phá workloads và làm mất forensic logs. Cần inventory Pods/PVC/Secrets/RoleBindings/NetworkPolicies/Routes/CRs, data retention/backup/KMS, revoke external cloud/IAM/CI/registry credentials và check shared operators. Với test namespaces do chính nhóm tạo, cleanup chỉ khi **đã xác nhận không chứa dữ liệu khác** và owner phê duyệt.

### 14.7. Tiêu chí chọn mức cách ly cao hơn

Cân nhắc chuyển từ Namespace-only lên dedicated nodes/sandbox/cluster nếu một hoặc nhiều điều kiện sau đúng: tenant chạy **code không tin cậy**, access tới data regulated, cần mang cluster-wide admin roles, network/storage backend không đủ tenant separation, node runtime có vulnerability chưa thể vá, kiểm soát CNI/CSI có phạm vi quá rộng, cần đảm bảo noisy-neighbor SLO chặt, hoặc rủi ro incident theo quy định phải **không ảnh hưởng khách hàng khác**. Ghi quyết định dưới dạng **risk acceptance có owner, residual risk và revisitation date**, không dùng cảm tính “namespace là đủ vì trước giờ chưa bị hack”.

## 15. Lab A — kiểm chứng quyền giữa hai Namespace bằng RBAC, không đọc dữ liệu nhạy cảm

### 15.1. Mục tiêu, điều kiện và giới hạn tác động

Lab kiểm tra **một principal cụ thể** có được xem Pods trong namespace của mình nhưng không được đọc Pods/Secrets hoặc tạo Pod/exec trong namespace khác. Thực hành **chỉ trên cluster sandbox** với hai namespaces `payments-lab`, `analytics-lab` do platform owner provision; không tạo/đổi Namespaces production và không dùng credentials cluster-admin trên workstation không an toàn. Không yêu cầu đọc nội dung Secret hoặc chạy code trong Pod của nhóm khác.

Phương án **read-only** cho người học không có quyền quản trị: dùng `kubectl auth can-i` với kubeconfig của chính user, xem các Role/RoleBinding đã có nếu được cấp quyền. Phương án **chỉ cho admin lab**: apply các fixtures `ServiceAccount`, `Role`, `RoleBinding` dưới đây, rồi dùng impersonation được ủy quyền để test. Nếu không có quyền impersonate, không vòng qua RBAC: nhờ platform auditor thực hiện hoặc dùng dedicated test identity đã được cấp.

### 15.2. Preflight xác nhận chính xác cluster và Namespace

```bash
# READ-ONLY. Tên context không tự chứng minh đó là sandbox.
kubectl config current-context
kubectl version --client
kubectl get namespaces payments-lab analytics-lab --show-labels

# Khi được phép, xem RBAC objects theo namespace chứ không dump secrets.
kubectl -n payments-lab get serviceaccounts
kubectl -n payments-lab get roles,rolebindings
kubectl -n analytics-lab get roles,rolebindings
```

Nếu một namespace không tồn tại, **đừng tự tạo bằng quyền production admin**. Platform có thể tạo sandbox namespaces theo quy trình onboarding, nhưng không thực hiện lab bằng `kubectl create namespace payments` trên cluster thật có tên trùng nhóm hiện hữu. Kiểm namespace/cluster UID nếu tổ chức cần xác minh context; nếu thiếu quyền, ghi `NOT_VERIFIED`.

### 15.3. Fixtures cho một ServiceAccount chỉ xem Pods và logs tại Payments

```yaml
# ADMIN LAB ONLY: fixtures trong payments-lab, không dành production.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer-bot
  namespace: payments-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: observer-role
  namespace: payments-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observer-bind
  namespace: payments-lab
subjects:
  - kind: ServiceAccount
    name: observer-bot
    namespace: payments-lab
roleRef:
  kind: Role
  name: observer-role
  apiGroup: rbac.authorization.k8s.io
```

Fixture không trao `get secrets`, `create pods`, `pods/exec`, `ClusterRoleBinding` hoặc quyền thay namespace labels. **Tuy nhiên** ServiceAccount có thể đã được cấp **quyền bổ sung bởi một binding khác** trong sandbox; kiểm mọi bindings trước khi kết luận “ít quyền”. `automountServiceAccountToken:false` không ngăn `kubectl auth can-i --as` kiểm ảo identity từ API, nhưng không thể tự chạy Pod với token nếu token không được mount và không có quyền khác.

### 15.4. Chạy dry-run trước, chỉ tạo fixture nếu được phép

```bash
# Sau khi lưu YAML vào file TRONG LAB riêng, chỉ kiểm server validation.
kubectl apply --dry-run=server -f ./observer-rbac-lab.yaml

# CHỈ ADMIN được giao lab mới apply thật nếu namespaces/roles được dành riêng:
# kubectl apply -f ./observer-rbac-lab.yaml
```

Server dry-run có thể kiểm schema, RBAC và một số admission constraints nhưng **không tạo RoleBinding có hiệu lực**. Vì thế `kubectl auth can-i` sau dry-run không tự phản ánh fixture chưa được apply. Một người chỉ có quyền đọc nên dừng tại việc **đánh giá RBAC manifest và current permissions**, không xin quyền cao hơn chỉ để hoàn thành lab.

### 15.5. Dùng SelfSubjectAccessReview hoặc authorized impersonation

```bash
# Với identity trong kubeconfig HIỆN TẠI: xác minh phép thử hợp lệ.
kubectl auth can-i get pods -n payments-lab
kubectl auth can-i get pods -n analytics-lab
kubectl auth can-i get secrets -n analytics-lab
kubectl auth can-i create pods -n analytics-lab

# CHỈ trusted auditor có quyền impersonate ServiceAccount mới chạy:
kubectl auth can-i get pods -n payments-lab \
  --as=system:serviceaccount:payments-lab:observer-bot
kubectl auth can-i get pods -n analytics-lab \
  --as=system:serviceaccount:payments-lab:observer-bot
kubectl auth can-i get secrets -n payments-lab \
  --as=system:serviceaccount:payments-lab:observer-bot
kubectl auth can-i create pods/exec -n payments-lab \
  --as=system:serviceaccount:payments-lab:observer-bot
```

**Điều kiện để expected là đúng:** fixture thực sự được apply trong sandbox và không có **RoleBinding/ClusterRoleBinding khác** trao thêm quyền cho `observer-bot` hoặc các groups của nó. Lệnh impersonation có thể trả `Forbidden` vì **người audit không được impersonate**, không phải vì observer-bot không có permission được hỏi. Nếu output bất ngờ `yes` ở Analytics, rà tất cả bindings/authorizers/aggregation và báo privilege boundary issue.

### 15.6. Bảng kết quả dự kiến nếu sandbox RBAC chỉ có fixture

| Test ID | Principal | Action | Expected | Diễn giải |
| --- | --- | --- | --- | --- |
| `RB-01` | `observer-bot` | `get pods` Payments | `yes` | Role cho xem metadata trong own namespace |
| `RB-02` | `observer-bot` | `get pods` Analytics | `no` | Không RoleBinding ở Analytics/ClusterRoleBinding |
| `RB-03` | `observer-bot` | `get secrets` Payments | `no` | Role không có Secrets; không chứng minh không có đường Pod khác |
| `RB-04` | `observer-bot` | `create pods` Payments | `no` | Chặn Pod creation thay vì chỉ cấm get secrets |
| `RB-05` | `observer-bot` | `create pods/exec` Payments | `no` | Không có quyền tương tác trong container |
| `RB-06` | `observer-bot` | `get pods/log` Payments | `yes` | Được đọc logs theo role, có data privacy risk riêng |
| `RB-07` | `observer-bot` | `patch namespaces` | `no` | Không được đổi global namespace metadata/labels |
| `RB-08` | Auditor không có impersonate | Thử `--as observer-bot` | `Forbidden` | Kết luận **INCONCLUSIVE** cho quyền SA, không coi no |

Các câu trả lời `yes/no` là **kỳ vọng**, không phải output thực từ hệ thống. Không copy bảng vào release evidence trước khi chạy và ghi cluster/auth source/time. Những phép kiểm này chỉ là **RBAC control-plane isolation**, chưa chứng minh CNI NetworkPolicy hay kernel/node isolation.

### 15.7. Bài tập suy luận: một ClusterRoleBinding quá rộng

Hãy **review trên giấy** trường hợp `observer-bot` ngoài RoleBinding trên còn có `ClusterRoleBinding` tới một ClusterRole cho phép `list secrets` toàn cluster. Quyền hiệu dụng sẽ **cộng thêm**, không bị RoleBinding hẹp `observer-role` thu hồi. Cách khắc phục là sửa/thu hồi ClusterRoleBinding ngoài phạm vi, không phải xóa một rule không liên quan ở own Role. Trong lab không cần tạo ClusterRoleBinding nguy hiểm để chứng minh nguyên lý; dùng fake RBAC fixture và expected outcome tests.

### 15.8. Bài học an toàn: không cấp token mới hoặc đọc Secrets thật

Một số hướng dẫn sai yêu cầu `kubectl create token observer-bot` rồi dùng raw token để gọi Kubernetes API B. Điều này không cần thiết cho lesson: token là credential có thể bị lộ trong terminal history/logs. `kubectl auth can-i` hoặc một hệ thống permission simulator/auditor **có quyền impersonate được kiểm soát** là đủ. Nếu cần integration test với test ServiceAccount, dùng phương án secrets handling của platform, không in tokens trong báo cáo.

### 15.9. Worksheet Lab A

```yaml
# Báo cáo thực hành; KHÔNG phải Kubernetes Role/Binding schema.
exercise_id: NS-ISOLATION-RBAC-LAB-A
cluster_context: NOT_VERIFIED
namespace_a: payments-lab
namespace_b: analytics-lab
test_identity: system:serviceaccount:payments-lab:observer-bot
identity_exists: NOT_VERIFIED
fixture_applied_by_admin: NOT_CONFIRMED
role_binding_cross_namespace_review: NOT_RUN
clusterrolebinding_review: NOT_RUN
rb01_get_own_pods: NOT_RUN
rb02_get_other_pods: NOT_RUN
rb03_get_own_secrets: NOT_RUN
rb04_create_pods: NOT_RUN
rb05_exec_pods: NOT_RUN
rb06_read_own_logs: NOT_RUN
rb07_patch_namespace_labels: NOT_RUN
impersonation_authorized: NOT_VERIFIED
identity_scope_decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_LAB_REPORT
```

Không thay `NOT_RUN` bằng `PASS` khi không có output thật và đủ permission để kiểm. Nếu test được phép nhưng một query báo `no` ngoài expected `yes`, kiểm Subject đúng namespace/RoleBinding scope/ServiceAccount trước khi sửa RBAC; **không giải quyết bằng ClusterRoleBinding `cluster-admin`**.

## 16. Lab B — kiểm chứng NetworkPolicy giữa hai namespaces bằng HTTP server vô hại

### 16.1. Điều kiện bảo đảm lab không ảnh hưởng tenant khác

Mục tiêu: chứng minh **hai namespaces không mặc định cách ly mạng**, sau đó kiểm positive/negative behavior của `default-deny + scoped allow`. Lab cần **cluster sandbox**, CNI đã được platform xác nhận implement NetworkPolicy, hai namespaces `payments-lab` và `analytics-lab` không có workload thật, quyền tạo Pod/ConfigMap/Service/NetworkPolicy được cấp **chỉ cho lab owner**, và một image BusyBox được phép pull. Không chạy trên `kube-system`, production namespaces, không tạo privileged/hostNetwork/hostPath Pods, không scan port/IP của tenant thật.

Nếu lab chỉ có quyền đọc, bạn vẫn có thể **review manifests và kiểm `kubectl get networkpolicy`/CNI metadata**, nhưng không tự tạo Pods/Service hoặc sửa policy production để “chứng minh”. Những lệnh có `kubectl apply` dưới đây đều cần **phê duyệt sandbox riêng**. Các test HTTP chỉ dùng trang static do lab tự tạo, **không thu PII, token, credentials hoặc customer data**.

### 16.2. Fixture bên Analytics: ConfigMap text công khai, Pod non-root và Service

```yaml
# SANDBOX LAB ONLY: trang HTTP hiển thị một chuỗi vô hại.
apiVersion: v1
kind: ConfigMap
metadata:
  name: analytics-lab-page
  namespace: analytics-lab
data:
  index.html: 'analytics-lab-ok'
---
apiVersion: v1
kind: Pod
metadata:
  name: analytics-echo
  namespace: analytics-lab
  labels:
    app: analytics-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: http
      image: busybox:1.36
      command: ["sh", "-c", "exec httpd -f -p 8080 -h /www"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      ports:
        - {name: http, containerPort: 8080, protocol: TCP}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
      volumeMounts:
        - {name: web, mountPath: /www, readOnly: true}
  volumes:
    - name: web
      configMap: {name: analytics-lab-page}
---
apiVersion: v1
kind: Service
metadata:
  name: analytics-api
  namespace: analytics-lab
spec:
  selector: {app: analytics-api}
  ports:
    - {name: http, port: 8080, targetPort: 8080, protocol: TCP}
```

**Thực tế cần kiểm:** BusyBox image/version có applet `httpd`, runtime hỗ trợ non-root + read-only rootfs theo container image; nếu không, team thay bằng **trusted unprivileged HTTP echo image** có digest/scan. Một template ở bài học không bảo đảm image tag `busybox:1.36` luôn an toàn hoặc có thể pull vào registry policy production. Port 8080 không privileged; Service dùng ClusterIP mặc định. `ConfigMap` chỉ chứa chuỗi public `analytics-lab-ok`, không có secrets.

### 16.3. Fixtures hai Clients ở Payments: một allowed, một denied

```yaml
# Cả hai chỉ chạy sleep; không host mounts, không API token.
apiVersion: v1
kind: Pod
metadata:
  name: payments-client
  namespace: payments-lab
  labels: {app: payments-client}
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: probe
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
---
apiVersion: v1
kind: Pod
metadata:
  name: payments-other
  namespace: payments-lab
  labels: {app: payments-other}
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: probe
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

Tách hai Pod test để kiểm **policy chọn theo `app` label**. Chỉ platform owner/tài khoản lab được quyền `pods/exec` cho các probe Pods này; trong production, người dùng không nên được `pods/exec` vào tenant khác để “thử kết nối”. Thời hạn `sleep 3600` chỉ phục vụ lab; sau test, dừng đúng các fixtures đã tạo theo owner approval.

### 16.4. Thiết lập policies phải theo đúng thứ tự và biết tác động

Sử dụng các manifests ở **mục 6**: `default-deny-ingress-egress` cho cả `payments-lab` và `analytics-lab`, `client-to-analytics-egress`, `api-from-payments-ingress`, và `allow-cluster-dns` đã được **điều chỉnh đúng CoreDNS CNI path**. Nên thử **đầu tiên** trên môi trường lab cô lập, sau đó mở allow rules cần thiết. Nếu áp default deny trên namespace còn chứa monitoring/CI workload, bạn có thể làm mất DNS/metrics/health probes của nhóm khác—**không làm vậy**.

```bash
# READ-ONLY: kiểm policies và labels đã được platform owner provision.
kubectl get namespace payments-lab analytics-lab --show-labels
kubectl -n payments-lab get networkpolicy
kubectl -n analytics-lab get networkpolicy

# Kiểm app labels trên fixture Pods và endpoint service (metadata only).
kubectl -n payments-lab get pods -l app=payments-client -o wide
kubectl -n payments-lab get pods -l app=payments-other -o wide
kubectl -n analytics-lab get pods -l app=analytics-api -o wide
kubectl -n analytics-lab get svc analytics-api
```

Nếu Pod API chưa `Running/Ready` hoặc server chưa listen, không dùng network timeout làm evidence DENY. Pod example không khai readinessProbe; vì vậy nên có **positive GET health/static endpoint** xác nhận server thực sự phục vụ nội dung, và nhìn status/events theo chính sách lab.

### 16.5. Probe DNS riêng khỏi probe HTTP

```bash
# CHỈ trong hai Pods lab do team sở hữu, với quyền pods/exec được cấp.
# DNS query thành công không tự chứng minh NetworkPolicy allow HTTP.
kubectl -n payments-lab exec pod/payments-client -c probe -- \
  nslookup analytics-api.analytics-lab.svc.cluster.local

# Positive HTTP check tới server LAB vô hại.
kubectl -n payments-lab exec pod/payments-client -c probe -- \
  wget -T 3 -qO- http://analytics-api.analytics-lab.svc.cluster.local:8080/

# Negative HTTP check từ một client có label khác, cùng đích/port.
kubectl -n payments-lab exec pod/payments-other -c probe -- \
  wget -T 3 -qO- http://analytics-api.analytics-lab.svc.cluster.local:8080/
```

**Kỳ vọng:** Khi cả default-deny và scoped allow policies thực sự enforce, `payments-client` truy cập HTTP thành công, `payments-other` không thiết lập được kết nối tới cùng endpoint/port. Nhưng `payments-other` cũng có thể **không được DNS egress** tùy `allow-cluster-dns` policy: trong ví dụ ở mục 6.4 `podSelector:{}` cho mọi Pods thuộc Payments có DNS nếu rule đúng. Nếu không resolve tên, đừng báo ingress DENY vì chưa đến network destination; kiểm DNS trước. Lệnh `wget -T` dùng BusyBox, phiên bản/flags cần xác nhận trong image lab.

### 16.6. Muốn negative test đáng tin, phải có positive control

Một `wget` tới server đã tắt trả lỗi dù NetworkPolicy mở hết. Vì vậy phải xác nhận **server chạy đúng** qua trusted lab admin hoặc một allowed client, Service endpoints hiện có, CNI implementation đã bật, DNS/port resolution đúng, không có egress allow-all khác làm lệch kỳ vọng. Đừng dùng `ping`/ICMP làm evidence TCP NetworkPolicy DENY: ICMP semantics không được chuẩn hóa hoàn toàn trong NetworkPolicy.

### 16.7. Bài tập nhận diện lỗi `AND` thành `OR`

So biểu thức đúng ở mục 6.3 với tình huống sai sau (**không apply**):

```yaml
# KHÔNG APPLY — ví dụ sai: hai list entries thành OR.
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: payments-lab
      - podSelector:
          matchLabels:
            app: payments-client
    ports:
      - {protocol: TCP, port: 8080}
```

Trong YAML sai, entry **namespaceSelector đơn** chọn mọi Pods trong Payments, còn `podSelector` đơn chọn Pods có label `app=payments-client` **trong namespace chứa NetworkPolicy** (ví dụ Analytics), chứ không tạo điều kiện AND cho Payments clients. Điều này có thể cho thêm source ngoài dự định. Chính sách đúng đặt **`namespaceSelector` và `podSelector` trong cùng một `from` item**. Lỗi indentation/array shape nên có regression test bằng parser và connectivity tests.

### 16.8. Đánh giá kết quả theo hai đầu kết nối

| Check ID | Yêu cầu | Observed | Kết luận chỉ khi đủ điều kiện |
| --- | --- | --- | --- |
| `NET-LAB-01` | HTTP server Analytics thực sự sống | `NOT_RUN` | `READY` khi test endpoint hợp lệ |
| `NET-LAB-02` | payments-client DNS resolve | `NOT_RUN` | DNS allow verified cho source chính xác |
| `NET-LAB-03` | payments-client → analytics-api:8080 | `NOT_RUN` | **ALLOW** khi response từ server lab đúng |
| `NET-LAB-04` | payments-other → analytics-api:8080 | `NOT_RUN` | **DENY** khi endpoint vẫn healthy với positive control |
| `NET-LAB-05` | payments-client → port ngoài allowlist | `NOT_RUN` | Cần endpoint thực sự listen để chứng minh policy deny |
| `NET-LAB-06` | CNI hỗ trợ NetworkPolicy | `NOT_VERIFIED` | Đối chiếu plugin docs/config + test thực |
| `NET-LAB-07` | Không có allow-all policy khác | `NOT_VERIFIED` | Inventory toàn bộ relevant policies |
| `NET-LAB-08` | Namespace/Pod labels được bảo vệ | `NOT_VERIFIED` | Kiểm RBAC + admission label ownership |

Nếu positive và negative đều fail, status là **`INCONCLUSIVE`** cho network separation, không tự coi DENY thành công. Nếu positive pass nhưng negative cũng pass, tìm policy `allow-all`, selector sai, CNI implementation hoặc namespace labels bị thay. Khi nhiều NetworkPolicies chọn cùng Pod, rules **cộng thêm quyền**, nên một default-deny object không đủ ngăn allow-all.

### 16.9. Cleanup không được xóa namespace chứa dữ liệu khác

Sau lab, trusted platform operator có thể xóa **chính xác** Pod/Service/ConfigMap/NetworkPolicy lab fixtures đã tạo bằng tên và namespace, sau khi xác nhận ownership; không chạy `kubectl delete namespace payments-lab` nếu Namespace có bất kỳ data/volume/owner khác. **Không dùng wildcard `kubectl delete pods --all -A` hoặc xóa PV/PVC thật.** Nếu quota/labels/admission đã đổi cho lab, khôi phục theo change record của platform.

### 16.10. Worksheet Lab B

```yaml
# Mẫu bằng chứng, không phải báo cáo đã thực thi.
exercise_id: NS-ISOLATION-NETWORK-LAB-B
cluster_context: NOT_VERIFIED
namespaces:
  - payments-lab
  - analytics-lab
cni_plugin_and_version: NOT_VERIFIED
cni_networkpolicy_support: NOT_VERIFIED
namespace_labels_protected: NOT_VERIFIED
core_dns_labels_and_path: NOT_VERIFIED
default_deny_payments: NOT_VERIFIED
default_deny_analytics: NOT_VERIFIED
effective_policy_inventory: NOT_COLLECTED
server_healthy: NOT_TESTED
positive_http: NOT_RUN
negative_http_other_client: NOT_RUN
dns_resolution: NOT_RUN
ingress_egress_selectors_reviewed: NOT_RUN
controller_network_bypass_assessment: NOT_REVIEWED
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_CNI_TEST_REPORT
```

Đây là lab xác minh **một đường TCP giữa hai Pods**; không tự tuyên bố network hoàn toàn isolated khỏi nodes, hostNetwork, storage, API proxy, DNS metadata hoặc cluster-wide ingress controllers. Các đường đó cần đánh giá riêng theo threat model.

## 17. Lab C — Pod Security Admission và quotas bằng server dry-run

### 17.1. Mục tiêu và điều kiện trước khi thực hành

Lab C kiểm hai câu hỏi khác nhau: **(a) Pod nguy hiểm có bị chặn bởi PSS/PSA trong Namespace không?** và **(b) một tenant có bị giới hạn resource budgets như platform dự kiến không?** Không cần chạy Pod privileged hoặc tạo nhiều Pods làm cạn CPU/RAM. Chỉ dùng `kubectl apply --dry-run=server` với fixtures trong namespace **sandbox** `payments-lab` đã có PSA `enforce=restricted` và quotas do platform owner provision.

Preflight read-only:

```bash
# Xác nhận cluster/namespace owner qua quy trình lab; chỉ đọc metadata.
kubectl config current-context
kubectl get namespace payments-lab --show-labels
kubectl -n payments-lab get resourcequota,limitrange

# Nếu được phép, đọc PSS admission mode và quota usage:
kubectl -n payments-lab describe resourcequota tenant-budget
```

Nếu Namespace chỉ có `pod-security.kubernetes.io/warn=restricted` hoặc `audit=restricted`, Pod không nhất thiết bị từ chối. Nếu quota ResourceQuota chưa được tạo/enforce hoặc auditor không có RBAC, chỉ kiểm **static policy** và ghi `NOT_ENFORCED/INCONCLUSIVE`. Không tự đổi nhãn `enforce` trên namespace production để hoàn thành bài.

### 17.2. Negative fixture: hostPath giả, không có Docker socket hay secret thật

```yaml
# CHỈ CHO SERVER DRY-RUN / STATIC POLICY TEST. TUYỆT ĐỐI KHÔNG APPLY THẬT.
# Chọn Directory thay vì DirectoryOrCreate để tránh side effect trên host.
apiVersion: v1
kind: Pod
metadata:
  name: deny-hostpath-test
  namespace: payments-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: benign
      image: busybox:1.36
      command: ["sh", "-c", "sleep 10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
      volumeMounts:
        - {name: forbidden-host-mount, mountPath: /host-data, readOnly: true}
  volumes:
    - name: forbidden-host-mount
      hostPath:
        path: /tmp/namespace-boundary-lab-do-not-create
        type: Directory
```

Fixture có securityContext khác đáp ứng các yêu cầu Restricted cơ bản, để negative test tập trung vào **`hostPath`**. Path giả không trỏ Docker socket hoặc credentials thật, `type: Directory` không tự tạo path. Dù vậy **không tạo Pod thực**: nếu cluster chưa có PSA enforce, Pod có thể được schedule trên host và gây tác động không mong muốn. Dùng static analyzer hoặc server dry-run là đủ.

### 17.3. Positive fixture: Pod restricted với `emptyDir`

```yaml
# POSITIVE FIXTURE cho admission, chỉ dùng lab.
apiVersion: v1
kind: Pod
metadata:
  name: allow-emptydir-test
  namespace: payments-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: benign
      image: busybox:1.36
      command: ["sh", "-c", "sleep 10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
      volumeMounts:
        - {name: tmp, mountPath: /tmp}
  volumes:
    - name: tmp
      emptyDir: {sizeLimit: 16Mi}
```

`emptyDir` là volume Pod do kubelet quản lý theo vòng đời Pod, khác `hostPath` chỉ trực tiếp filesystem host tùy ý. Nó **có thể writable** dù `readOnlyRootFilesystem:true`, nhưng trong lab đó là điều cần thiết cho temp; cần size/quota và permissions. **Không suy** positive fixture được admission chấp nhận thì image `busybox:1.36` đã được scan/ký theo production policy.

### 17.4. Chỉ chạy `kubectl apply --dry-run=server`

```bash
# Các file .yaml do học viên tạo trong LAB riêng từ fixtures ở trên.
# Không có kubectl apply thật; không tạo Pod/node mount.
kubectl apply --dry-run=server -f ./deny-hostpath-test.yaml
kubectl apply --dry-run=server -f ./allow-emptydir-test.yaml
```

**Expected:** Negative fixture bị `Forbidden`/PSA restricted message nói về `hostPath`; positive fixture **không bị chặn bởi PSS hostPath**. Tuy nhiên positive có thể fail vì **registry image policy, quota/LimitRange, RBAC hoặc admission khác**; cần đọc chính xác nguyên nhân. `kubectl apply --dry-run=server` không chạy kubelet/kernel và không chứng minh CNI enforcement. Một dry-run bị `Forbidden` vì người gọi **thiếu quyền create Pods** không xác minh PSA đã chặn `hostPath`; test bằng principal lab được ủy quyền thực hiện create/dry-run request nhưng không phải tạo Pod thật.

### 17.5. Negative fixture cho LimitRange: CPU vượt max của mỗi container

Giả sử `LimitRange` ở mục 8.3 có `max.cpu: 1`. Đặt một Pod benign có container request/limit **`2` CPUs** sẽ bị `LimitRange` chặn do vượt max, kể cả ResourceQuota còn dung lượng. Không cần chạy Pod để chứng minh.

```yaml
# DRY-RUN ONLY: intentionally above LimitRange max.cpu=1.
apiVersion: v1
kind: Pod
metadata:
  name: deny-over-limit-test
  namespace: payments-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: benign
      image: busybox:1.36
      command: ["sh", "-c", "sleep 10"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: "2", memory: 32Mi}
        limits: {cpu: "2", memory: 64Mi}
```

Chỉ khi **LimitRange thực sự tồn tại với `max.cpu: 1`** và admission request có quyền, expected là **DENY vì vượt container max**. Nếu quota cũng fail, test không cô lập nguyên nhân; ghi policy nào đã từ chối. Không đổi LimitRange trong production chỉ để tạo lỗi lab.

### 17.6. Kiểm `ResourceQuota` bằng tính toán thay vì Pod flood

Giả sử trong `payments-lab` có `ResourceQuota` `requests.cpu: "2"`, và `Used` hiện tại theo kube-apiserver là `1.5` cores. Nếu tạo một Pod mới có `requests.cpu: "1"` (và fields khác hợp lệ), tổng projected requests **2.5 cores**, vượt hard `2`, nên admission phải **DENY** theo quota. Đây là bài tính toán/fixture server dry-run đủ ý nghĩa; không tạo hàng chục Pods.

```text
Quota rule: requests.cpu hard = 2 CPU
Current quota used = 1.5 CPU    (chỉ là dữ liệu GIẢ LẬP)
Proposed Pod request = 1 CPU
Projected used = 1.5 + 1 = 2.5 CPU
2.5 > 2  => quota rejection expected, if actual quota state matches
```

Nếu actual quota used khác giả định hoặc có LimitRange max khác, kết luận **không thể khẳng định** từ ví dụ; xem `kubectl describe quota` trong sandbox và isolate one rule. Không sử dụng `kubectl run --replicas=1000` hoặc stress tests để “đập quota” của cluster chung. Nếu cần verify API behavior mà không có quota gần hard, dùng **policy test harness giả lập admission input/quota status** thay vì tiêu thụ tài nguyên thật.

### 17.7. Kiểm cross-namespace negative result không phải vì hết quota

Một user team A không được tạo Pod trong namespace B có thể nhận `Forbidden` do **RBAC**; nếu họ có quyền nhưng Pod dùng hostPath thì bị **PSA/VAP**; nếu Pod thiếu requests hoặc vượt quota thì **ResourceQuota/LimitRange** có thể từ chối. Các lý do này **khác nhau**. Khi đánh giá isolation, cần log `principal`, `namespace`, `verb/resource`, `admission reason`, `policy revision`, `quota used/hard` để không nhầm một quy tắc với quy tắc khác.

### 17.8. Expected outcomes khi hệ lab đúng baseline

| Check | Expected | Không được suy nếu test lỗi |
| --- | --- | --- |
| `ADM-01` hostPath fake fixture, PSA restricted enforce | DENY vì hostPath | RBAC deny/timeout không phải PSA proof |
| `ADM-02` positive emptyDir fixture | Qua PSS hostPath check | Có thể fail khác do quota/image policy |
| `ADM-03` CPU 2 vượt LimitRange 1 | DENY nếu LimitRange có hiệu lực | Không tự đổ lỗi cho ResourceQuota |
| `ADM-04` projected quota used 2.5 > hard 2 | DENY nếu quota thực giống giả định | Không cần Pod flood để chứng minh |
| `ADM-05` only PSA `warn` | Có thể warning, không enforce deny | Không đánh PASS enforce |
| `ADM-06` API webhook/PSA exempted Namespace | Có thể bypass chính sách | Cần audit cluster admission config |
| `ADM-07` existing Pod trước policy | Không tự bị xóa | Inventory + controlled remediation |
| `ADM-08` Pod Restricted nhưng untrusted image | PSS có thể PASS, image trust policy vẫn FAIL | Không coi PSS là scanner/signature verifier |

### 17.9. Học viên cần đọc đúng response của server dry-run

Một response `admission webhook denied request` khác `quota exceeded` hoặc `user cannot create pods`. Tool có thể in nhiều errors; không nên **tự sửa** bằng cách nới RBAC, hạ PSS `privileged`, xóa quota hoặc tắt webhook. Phải xác định **kiểm soát nào đang bảo vệ** và liệu nó đúng mục đích. Nếu một Pod bị từ chối do thiếu quyền CLI của auditor, đưa bài cho principal lab được ủy quyền, không sử dụng `cluster-admin` của production để ép lệnh thành công.

### 17.10. Worksheet Lab C

```yaml
# Worksheet chỉ dùng báo cáo kết quả test.
exercise_id: NS-ISOLATION-ADMISSION-LAB-C
cluster_context: NOT_VERIFIED
namespace: payments-lab
psa_enforce: NOT_VERIFIED
psa_warn: NOT_VERIFIED
psa_audit: NOT_VERIFIED
psa_exemptions_reviewed: NOT_RUN
pod_hostpath_dry_run: NOT_RUN
pod_emptydir_dry_run: NOT_RUN
limitrange_cpu_max: NOT_VERIFIED
over_limit_dry_run: NOT_RUN
quota_hard_requests_cpu: NOT_VERIFIED
quota_used_requests_cpu: NOT_VERIFIED
quota_projected_usage: NOT_COMPUTED
quota_enforcement_test: NOT_RUN
existing_pod_inventory: NOT_RUN
negative_test_failure_reason_verified: NOT_RUN
decision: INCONCLUSIVE
```

**Không gọi lab hoàn thành chỉ vì `kubectl` exit code khác 0.** Phải xác định **đúng admission rule** tạo kết quả theo kỳ vọng; nếu không, ghi `INCONCLUSIVE` và báo platform owner. Lab không tạo privileged/hostPath Pods thật, không thử container escape hoặc gây tiêu thụ tài nguyên.

## 18. Case study tổng hợp: một cluster cho Payments, Analytics và Untrusted CI

### 18.1. Yêu cầu của nền tảng giả lập

Một công ty dùng cluster Kubernetes chung để triển khai dịch vụ `payments-api` (có dữ liệu giao dịch), `analytics-api` (phân tích sự kiện) và `ci-pr-runner` (chạy code từ pull requests). Team muốn giảm chi phí nhưng không muốn một lỗi RCE hoặc cấu hình sai ở tenant này làm lộ dữ liệu tenant khác. Tất cả Namespaces/digests/identities trong case study là **giả định cho học tập**, không phải kết quả quan sát từ cluster thật.

| Tenant/workload | Namespace đề xuất | Mức độ tin cậy | Yêu cầu ranh giới |
| --- | --- | --- | --- |
| Payments API | `payments-prod` | Critical, chứa dữ liệu nhạy cảm | App non-root/PSA Restricted, signed digest, strict IAM, limited egress, isolated data keys |
| Analytics API | `analytics-prod` | Trusted internal application | Scoped API authz, inbound từ Payments khi approved, egress limited, independent SA/PVC |
| PR CI Runner | `build-untrusted` | **Không tin cậy** vì chạy code PR | Không prod secrets/signers/cluster admin, isolated builder/VM/sandbox, no host Docker socket |
| Platform CNI/CSI/Admission | Namespaces quản trị riêng | High-trust infrastructure | Only platform admins can modify; signed images, minimal host/node authority, audit |
| Shared Gateway/Observability | Namespaces quản trị riêng | Shared high impact | Per-tenant route hostnames, authn/authz, protected ReferenceGrants, log access separation |

**Điểm quyết định:** `build-untrusted` có Namespace riêng vẫn **chưa đủ** để an toàn khi code PR chạy trên cùng kernel/node với `payments-prod` hoặc CI runner có mTLS Docker admin key. Với hostile inputs, nên thêm **sandbox/dedicated node/VM hoặc cluster build riêng**, không rely vào PSS/RBAC alone.

### 18.2. Thiết lập ngưỡng chấp nhận từng lớp

```yaml
# Đây là security contract dạng khái niệm, KHÔNG phải Kubernetes CRD.
case_study: MULTI-TENANT-PAYMENTS-001
cluster_trust_class: SHARED_INTERNAL_CONTROL_PLANE
tenants:
  payments:
    namespace: payments-prod
    data_classification: RESTRICTED
    allowed_cross_namespace_network:
      - to: analytics-prod/analytics-api
        protocol: TCP
        port: 8080
        approved_api_scope: ingest-event-only
    serviceaccount_policy: MINIMAL
    pod_security: restricted
    signed_image_digest: REQUIRED
    storage_encryption_key_scope: PAYMENTS_ONLY
  analytics:
    namespace: analytics-prod
    data_classification: INTERNAL
    allowed_ingress_source: payments-prod/payments-api
    pod_security: restricted
    serviceaccount_policy: MINIMAL
  untrusted_ci:
    namespace: build-untrusted
    privileged: DENY
    docker_rootful_socket: DENY
    production_registry_push: DENY
    production_signer_credentials: DENY
    dedicated_sandbox_or_node: REQUIRED
cross_tenant_baselines:
  rbac_clusterwide_grants_to_tenants: DENY
  network_default_deny: REQUIRED
  namespace_labels_protected: REQUIRED
  operator_cross_namespace_references: DENY_BY_DEFAULT
  cni_networkpolicy_implementation: MUST_VERIFY
  csi_backend_isolation: MUST_VERIFY
  resourcequota_and_limitrange: REQUIRED
  admission_policy_enforce: REQUIRED
verification: NOT_RUN
decision: INCONCLUSIVE
```

`PAYMENTS_ONLY`, `MINIMAL`, `REQUIRED` là policy labels cho case study; hệ thực tế phải định nghĩa **Kubernetes/Gateway/CSI/IAM tools** nào enforce, owner/policy revision, nguồn evidence và cách test. Một file security contract nằm trong repo **không có hiệu lực** nếu chưa được thực thi ở cluster/cloud/backends.

### 18.3. Security gates theo luồng release

```mermaid
flowchart TD
    SRC[Protected source and tenant CI rules] --> BUILD[Isolated build with scoped registry credentials]
    BUILD --> OCI[OCI digest, SBOM, CVE scan and provenance]
    OCI --> SIG[Trusted signer/issuer and release policy]
    SIG --> RENDER[Render namespaced Deployments/Policies]
    RENDER --> RBAC[RBAC, protected Namespace labels and quota]
    RBAC --> NP[NetworkPolicy/CNI/mesh access contract]
    NP --> PSA[PSA Restricted plus admission validations]
    PSA --> POD[Pod UID / imageID / node runtime]
    POD --> VERIFY[Independent verification and alerts]
    VERIFY --> DEC{All required boundaries pass?}
    DEC -->|yes| ALLOW[Allow the scoped release]
    DEC -->|no| HOLD[Block / hold / security triage]
```

Không có bước nào cho phép `ci-pr-runner` truy rootful Docker/CRI socket hoặc production signing key chỉ để “build nhanh”. Với app images, `signed by trusted publisher` không bảo đảm no-hostPath/NetworkPolicy, và `PSA Restricted` không kiểm image signature; cả hai là gates riêng.

### 18.4. Tình huống số 1: RBAC read-only nhưng Cloud IAM role quá quyền

Một auditor kiểm `payments-api` ServiceAccount có `kubectl auth can-i get secrets -n analytics-prod -> no`, sau đó phát hiện Pod được cấp cloud IAM role truy object storage của Analytics. **Kết luận:** `K8S_API_RBAC_SCOPED`, nhưng **cloud identity/resource authorization chưa tách tenant**; không được báo `TENANT_ISOLATED`. Cần IAM review, per-tenant encryption/data access, revoke role thừa và test dữ liệu giả qua credential simulator/audit, **không đọc bucket thật** để chứng minh.

### 18.5. Tình huống số 2: CNI NetworkPolicy không được enforce

`payments-prod` và `analytics-prod` có default-deny YAML, nhưng CNI plugin không implement NetworkPolicy (hoặc agent enforcement trên nodes bị lỗi). API objects đều tồn tại, song benign test từ unauthorised probe Pod vẫn tới Analytics echo endpoint. **Kết luận:** `NETWORK_POLICY_SPEC_PRESENT_BUT_NOT_ENFORCED`; cần platform sửa CNI/agent coverage trước khi gọi traffic isolation PASS. Không “fix” bằng cách chặn DNS toàn namespace rồi coi tất cả failures là thành công.

### 18.6. Tình huống số 3: một policy allow-all làm default deny mất ý nghĩa

Một developer của Payments thêm NetworkPolicy `egress: - {}` để sửa lỗi service dependency. Tất cả TCP egress của Pods được policy chọn có thể được phép, bất kể default-deny tồn tại. **Kết luận:** `POLICY_DRIFT_OR_UNAUTHORIZED_ALLOW`; kiểm quyền tạo NetworkPolicy của tenant, source approval, additive policy semantics, network test và rollout history. Giải pháp không phải viết thêm một default-deny giống hệt; phải thu hồi **policy allow rộng** và enforce allowlist ở layer tenant không tự sửa được.

### 18.7. Tình huống số 4: Pod bị chặn PSA nhưng Deployment đã được tạo

Một người dùng tạo Deployment `analytics-api` với `hostPath` mount. API server có thể chấp nhận Deployment object, trong khi ReplicaSet tạo Pod bị **PSA Restricted enforce** từ chối. **Kết luận:** Admission chặn Pod như thiết kế, nhưng rollout thất bại và có availability impact; CI cần static PSS validation cho controller templates, SRE xem ReplicaSet events và source PR. Không hạ namespace PSA sang privileged để Deployment “xanh”.

### 18.8. Tình huống số 5: Node pool dành cho Payments nhưng team B tự thêm toleration

Taint `dedicated=payments:NoSchedule` được dùng cho node pool Payments, nhưng team Analytics có quyền patch Pod template và thêm toleration tương ứng. Nếu không có admission/taint constraints và node affinity/labels được bảo vệ, Pod Analytics có thể được scheduler xét trên node đó. **Kết luận:** `NODE_ISOLATION_POLICY_GAP`, dù namespace tách. Cần enforce allowed node placement theo workload identity/namespace, protected node labels và runtime inventory; không đánh giá chỉ theo taint có tồn tại.

### 18.9. Tình huống số 6: Operator tạo Secret bên ngoài namespace input

Tenant A được tạo một namespaced `DatabaseClaim` trong A và đưa tham chiếu đến namespace B. Operator SA cluster-wide xử lý tham chiếu và tạo credential/Secret ở B mà không validate ownership. **Kết luận:** `OPERATOR_CROSS_NAMESPACE_CONFUSED_DEPUTY`, cần sửa CR schema/admission/controller authorization, hạn SA, thu hồi credentials vừa tạo và audit resources ảnh hưởng. Trong lab chỉ kiểm **điều kiện DENY giả lập**, không tạo resource/cloud DB thật bên ngoài sandbox.

### 18.10. Tình huống số 7: StorageClass đã encrypted nhưng key scope dùng chung

Hai PVCs thuộc hai namespaces có volumes khác nhau nhưng backend dùng một shared cloud IAM/KMS role/backup bucket với quyền quá rộng. **Kết luận:** `STORAGE_PVC_SCOPED_BUT_BACKEND_IDENTITY_SHARED`; cần tenant key/IAM/restore policy và CSI operator review. PVC `ReadWriteOnce` không giải quyết cloud IAM, encryption key scopes hoặc restore authorization.

### 18.11. Tình huống số 8: Team A có quyền sửa nhãn Namespace

Nhờ quyền `patch namespaces`, team A đặt nhãn `security.example.com/tenant=analytics` trên `payments-prod`. Một NetworkPolicy/Gateway selector tin nhãn có thể cho phép traffic/route ngoài ý định. **Kết luận:** `TRUSTED_LABEL_OWNERSHIP_VIOLATION`; phải bảo vệ Namespace metadata bằng RBAC/admission, kiểm policy selectors đang sử dụng labels, audit thay đổi và re-test. **Không làm thử thao tác này trên cluster thật**; dùng RBAC `can-i` hoặc validation policy fixture.

### 18.12. Tình huống số 9: PR runner có rootless builder nhưng vẫn có prod signer

Một `build-untrusted` Pod không mount Docker rootful socket nhưng có quyền mint release OIDC identity hoặc truy production KMS key để ký OCI images. Rootless build đã giảm một lớp host risk nhưng **supply-chain integrity bị vượt** qua signing authority. **Kết luận:** `UNTRUSTED_BUILDER_HAS_TRUSTED_RELEASE_CREDENTIALS`; tách trusted release workflow, protected source approvals, registrar/signing IAM, registry permissions, distinct caches và provenance verification.

### 18.13. Tình huống số 10: chia sẻ cluster không đáp ứng yêu cầu dữ liệu

Đội compliance kết luận tenant khách hàng độc lập không được dùng chung node kernel hoặc control plane. Ngay cả khi RBAC/NetworkPolicy/PSA/quotas đạt, `Namespace-only` **không đủ đáp ứng ràng buộc thiết kế**. **Kết luận:** `ISOLATION_LEVEL_MISMATCH`; chuyển workload sang dedicated node/VM sandbox/cluster theo yêu cầu và đánh giá shared IAM/edge/storage. Đây là **kiến trúc không đạt policy**, không nhất thiết là sự cố tấn công.

### 18.14. Ma trận quyết định tổng hợp

| Case | Có thể được xem “Namespace isolated”? | Quyết định đúng |
| --- | --- | --- |
| Kubernetes RBAC hạn, cloud IAM rộng | **Không đầy đủ** | HOLD per-tenant data access assurance |
| NetworkPolicy YAML có nhưng CNI không enforce | **Không** | BLOCK security assertion, sửa CNI |
| Default deny bị allow-all egress override | **Không** | REVOKE unsafe allow rule, regression test |
| PSA chặn Pod hostPath | Có **một control** enforce | FIX workload template; vẫn kiểm các lớp khác |
| Dedicated node taint nhưng toleration tự khai | Không bảo đảm node isolation | ENFORCE protected placement/labels |
| CR operator thao tác namespace khác | **Không** | FIX operator validation/SA/IR scope |
| PVC tách nhưng shared credential backup | Không bảo đảm storage isolation | FIX IAM/KMS/CSI/backup scope |
| Protected label có thể bị team sửa | **Không** | PROTECT cluster-scoped Namespace metadata |
| Rootless CI nhưng signer prod bị lộ | Không bảo đảm supply-chain trust | SEPARATE release credentials/identities |
| Regulatory control-plane/kernel separation required | Namespace-only không đủ | ELEVATE to stronger isolation architecture |

### 18.15. Gherkin acceptance tests cho multi-tenant cluster

```gherkin
Feature: Tenant separation in a shared Kubernetes cluster

Scenario: Team-scoped API permissions are enforced
  Given an observer identity bound only to payments-lab
  When authorization checks query Pods in payments-lab
  Then the expected read-only operations are allowed
  And reading Secrets or creating Pods in analytics-lab is denied

Scenario: Cross-namespace network is denied except an approved flow
  Given both namespaces have effective default-deny policies
  And the CNI supports and enforces Kubernetes NetworkPolicy
  And a narrow allowed flow is configured for payments-client
  When an approved client requests a healthy analytics echo service
  Then the approved TCP port connection succeeds
  And an unapproved client to the same healthy service is denied

Scenario: A hostile Pod configuration does not reach a node
  Given PSA Restricted is enforced for an application namespace
  When a dry-run Pod fixture requests hostPath or privileged access
  Then admission denies the request for the expected policy reason
  And no forbidden Pod is created on any worker node

Scenario: A namespace does not override cluster security boundaries
  Given a tenant requests a cluster-scoped resource or protected label change
  When Kubernetes authorization or trusted admission evaluates the request
  Then the operation is denied unless expressly approved by platform policy

Scenario: A workload creation right does not imply secret isolation
  Given a tenant can create arbitrary Pods in a namespace with sensitive Secrets
  When the security architect evaluates tenant data access
  Then the assessment includes indirect Secret and ServiceAccount use
  And the result is not marked isolated solely because get secrets is denied

Scenario: Quotas do not imply physical node isolation
  Given a namespace has ResourceQuota and LimitRange
  And workloads from two tenants share the same worker kernel
  When the isolation architecture is evaluated
  Then resource fairness is considered separately from kernel isolation
  And stronger sandbox or node isolation is required when the risk policy says so

Scenario: A scanner error cannot become a compliance pass
  Given NetworkPolicy, RBAC or CSI evidence is unavailable
  When the tenant verification report is generated
  Then missing required evidence is marked INCONCLUSIVE
  And the release approval does not claim full tenant isolation
```

Các Scenario chỉ là **đặc tả kiểm thử**, chưa có thực nghiệm được chạy. Mọi bộ kiểm thật phải gắn **principal, cluster/namespace/pod identity, policy revision, CNI/CRI/CSI versions, timestamp và observed outcome**, không chỉ đánh dấu `PASS` vì YAML hợp lệ.

### 18.16. Worksheet tổng hợp để đội đánh giá điền bằng evidence

```yaml
# Đề kiểm chứng giả lập; dữ liệu chưa được thu.
assessment_id: MULTI-TENANT-PAYMENTS-001
service: DEVSECOPS_CONTAINER_SECURITY
cluster_identity: NOT_VERIFIED
tenant_namespaces:
  - payments-prod
  - analytics-prod
  - build-untrusted
approved_tenant_profiles: NOT_COLLECTED
namespace_label_ownership: NOT_REVIEWED
user_and_sa_rbac_boundaries: NOT_RUN
indirect_pod_creation_privileges: NOT_REVIEWED
networkpolicy_inventory: NOT_COLLECTED
cni_networkpolicy_enforcement: NOT_TESTED
positive_negative_tcp_tests: NOT_RUN
psa_enforce_exemptions: NOT_REVIEWED
pod_image_signer_and_runtime: NOT_VERIFIED
quota_limitrange_and_priority: NOT_REVIEWED
node_colocation_isolation_level: NOT_VERIFIED
csi_pv_iam_kms_and_reclaim: NOT_REVIEWED
operator_webhook_cross_namespace: NOT_REVIEWED
gateway_referencegrant_and_hostnames: NOT_REVIEWED
shared_telemetry_tenant_access: NOT_REVIEWED
untrusted_ci_signer_separation: NOT_VERIFIED
assessed_residual_risk: NOT_EVALUATED
approver: NOT_ASSIGNED
final_decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_AUDIT_REPORT
```

Khi làm trên cluster lab, ghi kết quả thật từ API/CNI/admission/CSI/CI theo owner và thời điểm; không suy các `NOT_RUN` là `PASS`. Việc tạo Namespace/Pod chỉ ở sandbox đã được phê duyệt, không thực hiện cleanup xóa toàn Namespace nếu có dữ liệu ngoài bài tập.

## 19. Giám sát drift, quản trị chính sách và ứng phó vượt ranh giới

### 19.1. Onboarding phải cung cấp đầy đủ controls

Tạo Namespace không tự tạo sự cách ly mạnh. Platform onboarding cần có **owner, labels được bảo vệ, RBAC/ServiceAccounts, NetworkPolicy default-deny, Pod Security Admission enforce, ResourceQuota/LimitRange, image digest trust, storage/IAM boundaries và giám sát drift**. Không trả trạng thái `TENANT_ISOLATED` chỉ vì object Namespace đã tồn tại. Ghi mỗi policy revision, test outcomes, người phê duyệt và evidence có hạn sử dụng.

### 19.2. CI/GitOps phải kiểm cấu hình hiệu dụng, không chỉ raw YAML

Helm/Kustomize/Operator templates có thể khác file được review; admission mutators còn có thể thêm sidecar hoặc thay fields sau khi API server nhận. Pipeline nên render đúng `values`/overlays và kiểm **RoleBinding subjects, Namespace labels, NetworkPolicy selectors, PSS/PSA status, hostPath/privileged, Quota/LimitRange, routes/ReferenceGrants và OCI image identity**. Sau deploy, phải thu **actual RBAC/CNI/CSI/Pod runtime evidence** thay vì chỉ tin trạng thái `GitOps Synced`.

```mermaid
flowchart TD
    PR[Reviewed tenant and workload config] --> R[Render effective manifests]
    R --> S[Typed RBAC, Network, Pod and Storage policy validation]
    S --> T[Safe sandbox negative and positive tests]
    T --> D[Approved GitOps rollout]
    D --> O[Independent cluster/CRI/CNI/CSI observations]
    O --> Q{Evidence fresh, in scope and compliant?}
    Q -->|Yes| P[Scoped verification record]
    Q -->|No| H[Block or investigate]
```

### 19.3. Không cho tenant tự sửa controls mà policy đang dựa vào

Những quyền cần được bảo vệ đặc biệt gồm **patch Namespace labels/PSA enforcement, tạo ClusterRoleBindings, sửa admission webhooks/Policies/Bindings, sửa Node labels/taints, thay CSI/CNI operators, chọn RuntimeClass/StorageClass, tạo CRDs và cài high-priority workloads**. Nếu tenant được sửa NetworkPolicy của chính namespace, họ có thể mở egress bằng allow-all; cluster security tier cần **guardrails độc lập** và audit, không dựa duy nhất vào một default-deny mà tenant có thể mở rộng.

### 19.4. Kiểm toán Kubernetes API chỉ với metadata cần thiết

```bash
# READ-ONLY cho platform auditor có scope/permission phù hợp.
kubectl get namespaces --show-labels
kubectl get clusterrolebindings
kubectl -n payments-lab get roles,rolebindings,networkpolicies
kubectl -n analytics-lab get roles,rolebindings,networkpolicies
kubectl -n payments-lab get resourcequotas,limitranges
kubectl -n analytics-lab get resourcequotas,limitranges
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

Không chạy `kubectl get secrets -A -o yaml`, không in JWT/SA tokens/registry keys, không đưa raw audit output chứa tenant identities vào public logs. Nếu API version không có một resource thì ghi `NOT_APPLICABLE` có căn cứ; nếu auditor thiếu RBAC hoặc collector bị lỗi thì ghi `INCONCLUSIVE`, không tự coi policy vắng mặt hay đầy đủ.

### 19.5. Runtime inventory phải quan sát Pod/Container thực tế

```bash
# Chỉ PodSpec/status metadata trong namespace được cấp quyền.
# Không dump raw env, credentials hoặc Secret values.
kubectl -n payments-lab get pods -o json \
  | jq '[.items[] | {pod: .metadata.name,
                     uid: .metadata.uid,
                     node: .spec.nodeName,
                     serviceAccount: .spec.serviceAccountName,
                     hostNetwork: .spec.hostNetwork,
                     hostPID: .spec.hostPID,
                     volumes: [(.spec.volumes // [])[] |
                       {name,hostPath: (.hostPath // null)}],
                     containers: [.spec.containers[] |
                       {name,image,securityContext}],
                     statuses: [.status.containerStatuses[]? |
                       {name,imageID,containerID,ready}]}]'
```

Đây là **PodSpec/status evidence**, chưa chứng minh kernel seccomp/LSM hoặc CNI NetworkPolicy enforce. Một Pod tạo trước khi bật PSA Restricted có thể vẫn chạy; một Pod chưa start chưa có `containerID/imageID` không thể báo compliance runtime PASS. Cần kiểm thêm **init containers, injected sidecars, ephemeral containers** và workload ownerRefs để tránh bỏ sót.

### 19.6. Những thay đổi phải tự động trigger re-evaluation

| Thay đổi | Rủi ro tiềm ẩn | Kiểm chứng lại |
| --- | --- | --- |
| New ClusterRoleBinding, RoleBinding subject hoặc aggregated ClusterRole | Mở quyền API nhiều tenants | `kubectl auth can-i` matrix đúng principal |
| Namespace labels và PSA exemptions | Bypass NetworkPolicy/Gateway/admission selectors | Protected-label ownership, PSS effective mode |
| NetworkPolicy/CNI host policy | Additive allows có thể mở cross-ns traffic | Positive/negative benign TCP probes + CNI version |
| Gateway HTTPRoute/ReferenceGrant/Ingress | Chuyển hostname, TLS Secret hoặc backend khác Namespace | ParentRef/allowedRoutes, ReferenceGrant, host ownership |
| CRD/operator/webhook version | Cluster controller có thể mở namespace reference hoặc fail-open | Operator SA, validation, admission scope/failure mode |
| StorageClass/PV/CSI/KMS/backup policy | Data/restore và cloud identity scope bị nới | PV/PVC binding, IAM/retention/encryption audit |
| Node/CRI/kernel/RuntimeClass | Linux/kernel sandbox và co-residency assumptions đổi | Runtime node placement, seccomp/LSM checks |
| ResourceQuota/LimitRange/PriorityClass | Capacity/preemption/noisy neighbor impact | Quota Used/Hard, scheduler events, policies |
| CI signer/registry workflow | Image untrusted có thể được deploy vào tenant | OCI digest, signer identity, provenance, SBOM scans |
| SA/cloud IAM/Secret rotations | Quyền truy tài nguyên đổi dù PodSpec không đổi | Identity authorization và credential usage audit |

Một báo cáo `PASS` tại T0 không đủ cho T1 khi principal, Pod UID, CNI, policy hoặc namespace labels thay đổi. Cache verification theo **cluster identity + namespace/Pod UID + policy revision + observation timestamp**, không chỉ theo Namespace name.

### 19.7. Trạng thái compliance nên tách cấu hình khỏi enforcement

| State | Có nghĩa | Hành động |
| --- | --- | --- |
| `CONFIG_PRESENT` | Namespace/Policy/API objects tồn tại | Kiểm tiếp RBAC/CNI/CRI/CSI enforcement |
| `RBAC_VERIFIED` | Rights đã được kiểm cho user/SA cụ thể | Kiểm quyền gián tiếp và cluster scopes |
| `NETWORK_VERIFIED_IN_SCOPE` | Positive/negative test hợp lệ với CNI supported | Chỉ khẳng định flow/path đã thử |
| `POD_SECURITY_ENFORCED` | PSA/VAP deny expected fixtures, running Pod inventory đạt | Vẫn cần image/kernel/secret controls |
| `APPROVED_CROSS_TENANT_FLOW` | Một flow API/port/identity được phê duyệt | Monitor authz, logs và expiry |
| `APPROVED_INFRA_EXCEPTION` | Agent có host privilege hẹp và owner/expiry | Review thực tế, không cho app dùng ké |
| `SECURITY_BOUNDARY_VIOLATION` | Cross-tenant RBAC/network/storage/Pod quyền vượt policy | Block/Hold và security triage |
| `NOT_ENFORCED` | Policy chỉ warn, CNI thiếu support hoặc binding không match | Sửa enforcement, không gọi PASS |
| `INCONCLUSIVE` | Missing RBAC/CSI/CNI audit, collector/parser lỗi | Bổ sung evidence, fail closed theo risk tier |
| `STALE_EVIDENCE` | Cluster/Pod UID/policy/Node đã đổi sau snapshot | Re-collect, không reuse report cũ |

Một scanner trả mảng rỗng khi thiếu RBAC hoặc API lỗi **không phải bằng chứng có 0 vấn đề**. Output phải ghi confidence, source, owner, timestamp, chính xác những tenants và resources đã được kiểm.

### 19.8. Playbook khi phát hiện quyền vượt ranh giới Namespace

**Dấu hiệu:** một RoleBinding/ClusterRoleBinding mới cho tenant A quyền API ở B, CNI flow lộ traffic không được phép, operator tạo Secret ngoài namespace input hoặc Gateway route dẫn nhầm backend. Phân biệt **misconfiguration/exposure** với **observed misuse**: việc có quyền không tự chứng minh token đã được dùng hoặc dữ liệu bị lấy.

1. **Định danh:** cluster, namespaces A/B, principal (user/SA/CI), verb/resource hoặc source/destination flow, chính xác Pod UID/node/imageID, policy revision và timestamp.
2. **Phân loại:** exposure vs unauthorized access vs confirmed data/host compromise; kết hợp API audit, CNI flows, operator/CSI/Gateway logs và IAM records.
3. **Giữ bằng chứng:** lưu RoleBinding/NetworkPolicy/Namespace labels, CR/route history, CI/GitOps commits, audit logs trong storage có quyền, **không trích raw JWT/Secret contents**.
4. **Containment:** có review bảo mật để thu hồi grant thừa, chặn unsafe routing và credentials bị lộ; đảm bảo availability/stateful workloads không bị phá vội.
5. **Đánh giá blast radius:** xem Pod creation/exec, operator, storage/backup/cloud IAM, shared ingress/telemetry, node/kubelet runtime nếu có host-level exposure.
6. **Khắc phục:** sửa source GitOps/admission/RBAC/NetworkPolicy/CSI/controller, rollback hẹp nếu cần, test negative fixtures sandbox trước promote.
7. **Reverify:** thu lại effective RBAC, CNI positive/negative flows, PSA/PodSpec, OCI image identity, storage/IAM boundaries, node placement và credentials đã được rotate.
8. **Hậu kiểm:** root cause, policy regression tests, owner/deadline, event triggers, risk acceptance và exception expiry.

**Không chạy `kubectl delete namespace` để containment** và không xóa hàng loạt stateful Pods hay PVs trước khi IR/SRE đánh giá. Namespace deletion có thể kích hoạt data loss và xóa forensic evidence. Nếu nghi node compromise do privileged/host socket, chỉ sửa Namespace RBAC không tự làm node sạch; cần node/CRI/IAM investigation và có thể rebuild nodes theo runbook.


### 19.9. Nếu CNI policies gây outage, không mở toàn bộ egress vĩnh viễn

Sau khi bật default-deny, ứng dụng có thể mất DNS/metrics/DB. Cần kiểm Service endpoints, CNI policy/flow logs, namespace selectors, source Pod labels, DNS destination và healthy control endpoint. Tạo **allow rules hẹp** tới chính xác backend/protocol/port, test positive/negative. Một `egress: - {}` để “sửa nhanh” có thể cho mọi destination, xóa hiệu lực isolation của team; emergency override phải có **risk approver, phạm vi, thời hạn và monitoring**.

### 19.10. Ngoại lệ dành cho node agents không được áp cho app tenants

Một DaemonSet CNI/CSI/log collector có thể cần hostPath, privileged hoặc hostNetwork, nhưng đây là **platform trust tier**, không phải tên khác của “bất kỳ tenant Pod nào”. Exception cần exact namespace, controller UID/image digest/signer, ServiceAccount, node pool, host path/mode/capabilities, compensating controls, owner, approver, expiry và audit. Không chuyển `payments-prod` sang PSA `privileged` chỉ để cho một agent chạy cạnh ứng dụng không tin cậy.

### 19.11. Nếu nghi host compromise, chỉ sửa RoleBinding là chưa đủ

Nếu có bằng chứng Pod đã dùng Docker/CRI host socket hoặc privileged capability để điều khiển node, ảnh hưởng có thể đến kubelet identity, volumes và Pods khác cùng node. SRE/IR có thể phải **cordon/drain/rebuild node**, rotate exposed credentials, kiểm storage/cloud access và data integrity. Nhưng một Pod có cùng worker node với tenant khác **không tự chứng minh** đã bị tấn công; phải phân biệt cấu hình rủi ro, suspected misuse và confirmed compromise.

### 19.12. Hồ sơ sự cố không lưu secret contents

```yaml
# Mẫu case record, KHÔNG phải incident đã xảy ra.
incident_id: TENANT-BOUNDARY-LAB-001
trigger: UNAUTHORIZED_CROSS_NAMESPACE_ACCESS
cluster: NOT_VERIFIED
source_namespace: payments-lab
target_namespace: analytics-lab
principal: NOT_VERIFIED
pod_uid: NOT_VERIFIED
node: NOT_VERIFIED
resource_or_endpoint: NOT_VERIFIED
api_verb_or_network_protocol: NOT_VERIFIED
policy_revision: NOT_VERIFIED
first_observed_at: NOT_VERIFIED
rbac_effective_permissions: NOT_TESTED
cni_actual_flow: UNKNOWN
operator_csi_gateway_involvement: NOT_REVIEWED
data_exposure: UNKNOWN
host_compromise: UNKNOWN
containment: NOT_DECIDED
source_fix: NOT_IMPLEMENTED
runtime_recheck: NOT_RUN
credential_rotation: NOT_ASSESSED
incident_owner: NOT_ASSIGNED
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
```

`UNKNOWN` không đồng nghĩa `NO_ACCESS` hoặc `NO_COMPROMISE`; nếu logs không có, ghi coverage gap và confidence. Không ghi ServiceAccount JWT, cloud private key, Docker socket credentials, raw Kubernetes Secrets hoặc dữ liệu khách hàng trong ticket.

### 19.13. Đóng remediation bằng kết quả runtime, không chỉ bằng PR

Chỉ đóng khi **effective RBAC/ClusterRoleBindings** không còn mở quyền sai, Namespace labels/admission/NetworkPolicy có owner và enforce đúng, CNI negative probes từ **source identity thật** pass, CSI/storage backend và KMS/IAM không cho truy dữ liệu chéo, Pods cũ có privilege nguy hiểm được xử lý an toàn, credentials cần revoke đã được thu hồi, và CI regression tests được bổ sung. `GitOps Synced` hoặc `kubectl apply success` không thay proof ở data plane.

## 20. Những ngộ nhận, checklist kiểm chứng và tài liệu tham khảo

### 20.1. Những khẳng định dễ tạo cảm giác cách ly giả

| Khẳng định chưa đúng | Giới hạn thực tế | Cách kiểm chứng/chỉnh |
| --- | --- | --- |
| “Hai Kubernetes Namespace tương đương hai VM.” | Namespaces chia tài nguyên API, Pods có thể cùng kernel/worker | Risk-tier node/sandbox/cluster architecture |
| “Kubernetes Namespace giống Linux user/mount namespace.” | Hai cơ chế hoàn toàn khác tầng | Tách API scope khỏi kernel runtime security |
| “Tạo Namespace là đã tạo RBAC và firewall.” | Cần Roles/Bindings/NetworkPolicy/PSA riêng | Onboarding policy + enforcement tests |
| “`kubectl get pods -n A` không trả Pod B nghĩa không thể nói chuyện B.” | API list scope không chặn TCP/IP | CNI NetworkPolicy và benign traffic probes |
| “`RoleBinding` tham chiếu ClusterRole là cluster-wide.” | RoleBinding chỉ cấp rules namespaced trong namespace đó | Phân biệt `ClusterRoleBinding` và effective rights |
| “ClusterRole có tên `view` luôn không có quyền nhạy cảm.” | Aggregation/rules có thể thay theo cluster | Đọc live rules và test principal |
| “Role không cho `get secrets` nghĩa không thể đọc Secret.” | Arbitrary Pod creation/exec có thể tạo đường gián tiếp | Tách SA/secrets và hạn workload creation |
| “ServiceAccount `app` ở A và B là cùng identity.” | Có namespace trong principal string | Bind exact `system:serviceaccount:ns:name` |
| “`automountServiceAccountToken:false` nghĩa không có credentials.” | Secret volumes, cloud IAM, sidecars vẫn cấp identity | Inventory mọi credential source/scope |
| “Có thể cấp `pods/exec` như quyền xem metadata.” | Có thể thực thi lệnh trong container và đọc mounts | Break-glass RBAC và audit, không cấp rộng |
| “Mọi user được tạo Role có thể tự cấp cluster-admin.” | Có cơ chế `escalate/bind` hạn trực tiếp, nhưng có indirect paths | Review roles/bindings + Pod creation |
| “Tên Service DNS của B là bí mật nhờ Namespace.” | DNS có thể resolve tên xuyên namespaces | Cấu hình DNS privacy riêng nếu cần |
| “NetworkPolicy ở Namespace A tự bảo vệ B.” | Policy chọn destination Pods trong namespace nó khai | Bố trí policies ingress/egress hai phía |
| “Default-deny thắng mọi allow rule.” | NetworkPolicy chuẩn có allow rules **cộng dồn** | Inventory tất cả policies chọn Pod |
| “`namespaceSelector:{}` trong allow rule chỉ chọn Namespace hiện tại.” | Có thể chọn mọi namespaces | Protected labels, exact selectors, regression tests |
| “Hai entries namespaceSelector và podSelector tạo AND.” | Hai peers trong list là OR; cùng một peer mới là AND | Kiểm YAML list indentation |
| “Có NetworkPolicy YAML nghĩa CNI đang enforce.” | CNI có thể không hỗ trợ hoặc policy agent lỗi | Positive/negative TCP tests, CNI telemetry |
| “NetworkPolicy default deny chỉ chặn xấu, không ảnh hưởng DNS.” | DNS cũng là egress, có thể bị chặn | Scoped DNS allowance UDP/TCP 53 theo cluster |
| “`ping` fail là TCP policy deny hoạt động.” | ICMP semantics không thống nhất | Healthy TCP endpoint positive/negative controls |
| “Port 9090 refused chứng minh traffic bị NetworkPolicy chặn.” | Không có server listen cũng trả refused | Dùng cùng server healthy và alternate client |
| “NetworkPolicy luôn kiểm hostNetwork Pods.” | Hành vi hostNetwork phụ thuộc CNI | Host/node policy, PSA, runtime tests |
| “NetworkPolicy cho port 443 nghĩa request API authorized.” | L3/L4 không xác thực user/HTTP action | TLS/mTLS và API tenant ownership checks |
| “Label tenant do developer gắn luôn đáng tin.” | Có thể đổi selector/scope nếu tenant được patch | Protect Namespace/Pod auth labels |
| “PSA `warn=restricted` chặn tạo Pod.” | Warn chỉ cảnh báo; `enforce` mới chặn | Kiểm mode, version, exemptions |
| “PSA Restricted tự kiểm ký image và SBOM.” | PSS quản Pod runtime fields | Image signer/provenance/CVE gates riêng |
| “Deployment tạo được nghĩa Pod vi phạm đã được admit.” | Enforce áp Pod, controller có thể không tạo được Pod | CI template lint + ReplicaSet events |
| “Bật PSA mới sẽ xóa Pods cũ không compliant.” | Admission không tự xóa existing Pods | Runtime inventory, controlled rollout |
| “Pod `privileged:false` chắc không đụng host.” | Host sockets/path, caps hoặc cloud creds vẫn có thể ảnh hưởng | No hostPath/socket, least identity, LSM |
| “Namespace A không thể ảnh hưởng kernel của B.” | Nếu co-resident cùng node, share kernel | Sandboxed runtime/dedicated nodes theo risk |
| “Có taints/tolerations là node isolation được enforce.” | Tenant có thể tự thêm toleration nếu không bị policy chặn | Protected labels + admission placement |
| “ResourceQuota bảo đảm không có noisy neighbor.” | Quota admission không hạn mọi network/disk/IO/kernel | Node QoS, APF, throttling, dedicated pools |
| “`requests.cpu` là CPU đang dùng.” | Request phục vụ scheduling; usage là metric riêng | Phân biệt requests/limits/cgroups/top |
| “PriorityClass là namespaced.” | Cluster-scoped; priority cao có thể preempt workloads khác | Restrict class usage và quotas |
| “PVC trong Namespace bảo đảm storage encryption tách tenant.” | PV/CSI/KMS/backups có thể share IAM/backend | Per-tenant keys/ACL/reclaim/restore audits |
| “`ReadWriteOnce` chỉ cho một Pod duy nhất truy PVC.” | Có thể chia sẻ nhiều Pods cùng node tùy driver | Kiểm RWO/RWOP/CSI semantics |
| “`Retain`/`Delete` lúc nào cũng an toàn.” | Data retention vs deletion phụ thuộc lifecycle | Controlled reclaim/erase/backup policy |
| “CR namespaced không thể khiến operator làm gì ở Namespace khác.” | Cluster-wide operator có thể là confused deputy | CR validation/reference ownership + bounded SA |
| “Webhook của team A chỉ tác động Namespace A.” | Configuration/selector có thể match nhiều namespaces | Cluster-scoped webhook governance |
| “Gateways/Ingresses namespaced nên hostname không thể xung đột.” | Shared controller/listeners/TLS policies có ảnh hưởng rộng | Host ownership, allowedRoutes, ReferenceGrant |
| “`ReferenceGrant` có thể do namespace nguồn tự cấp.” | Cross-ns reference thường cần grant từ **đích** | Xác minh grant owner/location/scope |
| “Virtual control plane tự tạo kernel tách tenant.” | Shared worker data plane vẫn có thể co-resident | Sandbox/dedicated nodes/clusters |
| “Chỉ một lần kiểm PASS là đủ về sau.” | Policy/labels/Pod UID/credentials/CNI/CSI đổi | Event triggers, time-bound evidence |
| “Lỗi auditor `Forbidden` = SA mục tiêu không có quyền.” | Có thể auditor thiếu impersonate | Kiểm impersonation authorizer, không giả kết quả |
| “Không thấy finding nghĩa 0 lỗ hổng dù collector lỗi.” | Không có evidence là `INCONCLUSIVE` | Fail-closed/retry/review theo tier |
| “Xóa Namespace là cleanup vô hại.” | Xóa nhiều resources và có thể trigger storage reclaim | Owner approval, backup/retention/IR checks |


### 20.2. Checklist thiết kế Namespace và phạm vi tenant

- [ ] Đã định nghĩa **tenant là ai**, nhóm workload nào có cùng trust level, phân loại dữ liệu và yêu cầu regulatory/SLO.
- [ ] Namespace names không đụng nhau trong cluster, có owner/đơn vị chịu trách nhiệm và lifecycle/onboarding/offboarding rõ.
- [ ] Application workloads, untrusted build code và privileged node agents **không bị gom chung** chỉ vì cùng một team sở hữu.
- [ ] Có danh sách **cluster-scoped resources** mà tenant tuyệt đối không được tự sửa: Namespaces, Nodes, ClusterRoleBindings, CRDs, webhooks, StorageClasses, RuntimeClasses, PriorityClasses.
- [ ] Các nhãn Namespace dùng cho authorization/network/admission/Gateway được platform quản trị và có audit; không do tenant tự khai.
- [ ] Có quyết định chính thức về shared nodes/kernel, dedicated node pools, sandboxed runtime, virtual control plane hoặc cluster riêng.
- [ ] Taints/tolerations/node selectors/affinity được admission ràng theo identity, không thể tự giả mạo node pool.
- [ ] Namespace mới không được xem `READY` khi RBAC/PSA/NetworkPolicy/quotas/identity chưa được provision và test.
- [ ] Các shared platform components có owner, signed image digests, RBAC, cloud IAM, upgrade/IR plan.
- [ ] Mọi exception có ID, người duyệt, exact scope, compensating controls, expiry và next review.

### 20.3. Checklist control-plane RBAC, SA và secrets

- [ ] User/group/CI/bot/ServiceAccount của A chỉ có verbs/resources/subresources trong scope được phê duyệt.
- [ ] RoleBindings được kiểm `subjects.kind/name/namespace` và `roleRef`; không có subject chéo Namespace ngoài ý định.
- [ ] ClusterRoleBindings/aggregated roles đã được audit; không cấp `system:authenticated`, `system:serviceaccounts` hoặc cluster-admin quá rộng.
- [ ] Quyền tạo/patch Pod/Deployment, `pods/exec`, `pods/attach`, `pods/portforward` và `pods/ephemeralcontainers` được đánh giá như quyền thực thi/tiếp cận dữ liệu.
- [ ] Đã xét **quyền gián tiếp**: arbitrary Pod creation có thể dùng Secret hoặc ServiceAccount của Namespace đang chạy.
- [ ] `serviceaccounts/token`, `escalate`, `bind` và các quyền quản trị RBAC đặc biệt chỉ thuộc trusted principals.
- [ ] Những SA không cần Kubernetes API đặt `automountServiceAccountToken: false`; SA khác dùng projected tokens/audience/TTL và RBAC hẹp.
- [ ] Cloud workload identities, mTLS Docker credentials, SSH/registry keys, log collectors và secret injectors không cấp quyền chéo tenant.
- [ ] Chỉ dùng `kubectl auth can-i`/permission simulator với đúng principal; người audit thiếu impersonate không được kết luận SA thiếu quyền.
- [ ] Kết quả RBAC cross-namespace negative tests có **cluster context, principal, verb/resource/ns, timestamp, observed output**, không in JWT/Secret content.

### 20.4. Checklist network, DNS, Gateway và ứng dụng

- [ ] CNI thực sự **hỗ trợ và đang enforce NetworkPolicy**, không chỉ có API NetworkPolicy objects.
- [ ] Mỗi tenant có default-deny ingress/egress trong scope phù hợp, và **không có allow-all policy** ngoài ý định.
- [ ] Tất cả applicable NetworkPolicies được đánh giá theo **additive allow semantics**, bao gồm policies từ operators/mesh.
- [ ] `namespaceSelector` và `podSelector` dùng đúng **AND cùng list item / OR giữa list items**; không dùng wildcard `namespaceSelector:{}` thiếu kiểm soát.
- [ ] Source/destination Pod/Namespace labels ảnh hưởng quyền traffic được bảo vệ khỏi untrusted edits.
- [ ] DNS UDP/TCP 53 tới resolver **thực tế** được cho phép hẹp; không vì DNS lỗi mà mở toàn bộ egress.
- [ ] Có **positive HTTP/TCP control endpoint đang sống** và **negative test từ unauthorized source** tới cùng đích để chứng minh DENY.
- [ ] Không dùng ICMP `ping` hoặc `connection refused` tới port không listen làm chứng cứ NetworkPolicy enforce.
- [ ] Node traffic, `hostNetwork`, NAT, LoadBalancer, NodePort, API proxy/portforward và CNI host policies được đánh giá riêng.
- [ ] HTTPS/mTLS, ServiceAccount/workload identities và application tenant ID authorization kiểm ở tầng ứng dụng, không dựa chỉ vào IP/Namespace.
- [ ] Gateway/Ingress hostnames, listener `allowedRoutes`, cross-ns `ReferenceGrants` và backend owner được review.
- [ ] Shared DNS/logs/metrics/traces không làm lộ PII, credentials hoặc service topology trái chính sách.
- [ ] Những connections đã tồn tại trước network policy update được xử lý theo CNI semantics, không tự giả chúng đã bị cắt.

### 20.5. Checklist Pod security, node/kernel, quota và storage

- [ ] PSA có `enforce=restricted` hoặc baseline phù hợp ở application namespaces, không chỉ `warn`/`audit`; version/exemptions được kiểm.
- [ ] Pod templates và **actual running Pods** không có privileged, hostPID/IPC/network, hostPath, Docker/containerd/CRI sockets ngoài exception platform approved.
- [ ] Có non-root, no-new-privileges, capabilities drop, seccomp/AppArmor/SELinux trong phạm vi runtime/OS hỗ trợ.
- [ ] Init containers, sidecars/mesh injectors và ephemeral containers đều được tính trong security evaluation.
- [ ] OCI image digest, signer identity, SBOM/provenance, CVE/secret scan được kiểm **riêng** với PSA; image signed không bù runtime privilege.
- [ ] ResourceQuota có CPU/memory requests/limits, Pod/object/PVC counts hợp lý; LimitRange áp defaults/min/max phù hợp app.
- [ ] PriorityClass/preemption, cross-namespace affinity và node pool constraints không thể bị tenant tùy ý nâng quyền.
- [ ] Network, storage I/O, API gateway, DNS, etcd/API server throughput và device/GPU risks được theo dõi ngoài CPU/RAM quotas.
- [ ] PVC của từng tenant tách biệt, StorageClass/PV/CSI backend có IAM/KMS/encryption/backup/reclaim/restore policy được đánh giá.
- [ ] `ReadWriteOnce` không bị hiểu sai là one-Pod-only hoặc data confidentiality guarantee.
- [ ] Shared CSI/CNI/operator agents có node/cluster privileges hẹp, signed images, audit và change control.
- [ ] Với workloads chưa tin cậy, đã cân nhắc sandboxed runtime/VM hoặc dedicated nodes/clusters khi shared kernel risk vượt chính sách.
- [ ] Live Pod UID/imageID/node mapping, CNI/CRI version và observation timestamp được lưu để tránh so các đối tượng khác nhau.

### 20.6. Checklist verification, CI/GitOps và sự cố

- [ ] Helm/Kustomize/CRDs/Gateway/Namespace manifests được render với **đúng environment values và versions** trước khi scan.
- [ ] CI có negative fixtures cho RBAC cross-ns, unauthorized SA/Pod creation, hostPath/privileged, network selector OR/AND, missing quota và wildcard Gateway.
- [ ] Lab trên cluster sandbox được owner phê duyệt; không tạo privileged Pod, đọc Secret thật, mount runtime socket hoặc flood quota.
- [ ] Mỗi positive/negative test có source identity, destination, policy revision, CNI/PSA versions và expected vs observed.
- [ ] `NOT_RUN`, `NOT_VERIFIED`, `INCONCLUSIVE` và collector errors không bị đổi thành PASS bởi dashboard.
- [ ] Những thay đổi Namespace labels, ClusterRoleBindings, CRDs, controllers, CNI/CSI, Gateways, resource quotas và CI signer kích hoạt re-audit.
- [ ] Logs và evidence đã được redact, protected retention và phân quyền; không copy kubeconfigs/tokens vào tickets.
- [ ] Có IR runbook phân biệt **cấu hình quyền sai** với **truy cập đã diễn ra** và **host compromise xác nhận**.
- [ ] Các thao tác containment/rollback không xóa cả Namespace/PVs hoặc stateful Pods khi chưa có SRE/IR và backup/evidence plan.
- [ ] Remediation đóng khi **source + actual RBAC/CNI/PSA/runtime/storage + credential revocation** đều đạt theo scope/expiry được duyệt.
- [ ] Kết luận compliance ghi rõ **cluster, tenants, namespaces, date/time, observed resource UIDs, owner, risk tier và residual risk**.

### 20.7. Ma trận “chọn đúng công cụ cho đúng ranh giới”

| Cần giới hạn gì? | Cơ chế chính | Bằng chứng thực tế |
| --- | --- | --- |
| Người dùng A không đọc API objects B | RBAC/authorizers, RoleBindings theo scope | `kubectl auth can-i` đúng principal và role review |
| Pod A không nói chuyện Pod B ngoài allowlist | NetworkPolicy + CNI + app authz | Healthy positive/negative probes, CNI flow logs |
| Pod thường không có host-level privilege | PSA Restricted + admission + Linux hardening | Dry-run DENY, actual PodSpec, trusted runtime evidence |
| Tenant không chiếm hết CPU/RAM/Pods/objects | ResourceQuota/LimitRange/priority/scheduler controls | Quota Used/Hard, admissions, capacity/usage |
| PVC B không bị A đọc/sửa/restore | PV/CSI/IAM/KMS/backup policies | Backend authorization/encryption/reclaim audit |
| Tenant A không cướp hostname/backend B | Gateway/Ingress policies, ReferenceGrant, TLS ownership | Route/ReferenceGrant policy + route tests |
| Operator không làm thay tenant quyền cao | Bounded controller SA, CR validation/admission | Negative CR fixtures + controller/audit logs |
| Một container RCE không chiếm host | Seccomp/LSM/caps/no host sockets, sandbox/nodes | Node runtime + host audit, isolation architecture |
| Untrusted CI không ký phát hành production | Isolated builder, protected OIDC signing workflow | Signed OCI digest/provenance/release approval |
| Tenant thay đổi chính sách không gây drift ẩn | GitOps policy ownership, admission, watch alerts | Last approved revision + live effective state |

### 20.8. Tài liệu kỹ thuật chính thức

Dưới đây là các nguồn để đối chiếu API/semantics theo phiên bản Kubernetes/Gateway/CNI/CSI **đang sử dụng**. Tài liệu chính thức có thể hiển thị **latest version** khác cụm máy của tổ chức, vì vậy luôn đối chiếu cluster minor version và chính sách platform trước khi áp manifests:

1. [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/): mô hình namespace, control/data plane, node isolation, sandbox và virtual control plane.
2. [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): resource API scopes, naming và lifecycle.
3. [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/RoleBinding, ClusterRoleBinding, `escalate`/`bind`, aggregated roles.
4. [Kubernetes — Authorization and workload privilege escalation](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): quyền tạo Pods và indirect Secret/ServiceAccount access.
5. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identities của workloads và API credentials.
6. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): TokenRequest/projected tokens và `automountServiceAccountToken`.
7. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): defaults, selectors, additive allow, CNI/hostNetwork limitations.
8. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted fields.
9. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`/`warn`/`audit`, versions và exemptions.
10. [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/): requests/limits, object counts và cross-namespace affinity scope.
11. [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/): per-container/PVC defaults và min/max.
12. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, capabilities, seccomp, no-new-privileges.
13. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): namespaced PVC vs cluster PV, access modes và reclaim.
14. [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): provisioning/CSI/storage backend policies.
15. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validations, Binding và failure behavior.
16. [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): node placement và hạn chế của scheduler hints.
17. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): sandboxed runtime selection và node scheduling.
18. [Kubernetes — API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/): bảo vệ API server khỏi noisy-neighbor requests.
19. [Gateway API — Security](https://gateway-api.sigs.k8s.io/docs/concepts/security/): `allowedRoutes`, namespace trust boundaries và cross-namespace references.
20. [Gateway API — ReferenceGrant](https://gateway-api.sigs.k8s.io/reference/api-types/referencegrant/): quyền đồng ý truy backend/Secret ở namespace đích.

### 20.9. Những điều chưa thể kết luận nếu chỉ đọc file YAML

Một Namespace YAML có `pod-security.kubernetes.io/enforce=restricted` chưa chứng minh mọi Pods đã chạy compliant; NetworkPolicy YAML chưa chứng minh CNI enforce; RoleBinding chưa chứng minh không có ClusterRoleBinding khác; PVC chưa chứng minh KMS/CSI data isolation; Gateway route chưa chứng minh API tenant authorization. Nếu thiếu một lớp bắt buộc, ghi `INCONCLUSIVE` và đề xuất kiểm nguồn phù hợp. Mọi quyết định compliance có giá trị **theo scope và thời điểm**; phải re-evaluate sau thay đổi ClusterRoleBinding, Namespace labels, Pods, CNI/CSI, operator hoặc signer trust.

## Kết luận

**Kubernetes Namespace giúp phân vùng tài nguyên API và tổ chức quyền giữa các nhóm sử dụng, nhưng không tự tạo cách ly mạnh như máy ảo hoặc cluster riêng.** Hai Pods thuộc hai namespaces có thể cùng kernel/node; chúng có thể trao đổi network khi không có policy phù hợp, hoặc chia sẻ tác động từ CSI/CNI/Operators/Gateway có quyền rộng. Ngay cả `get secrets` bị RBAC từ chối cũng chưa đủ nếu một principal vẫn có đường **tạo Pod dùng ServiceAccount/Secret** hoặc gọi API dữ liệu ngoài Kubernetes bằng cloud IAM rộng.

Trong `DEVSECOPS_CONTAINER_SECURITY`, cách tiếp cận đúng là **xác định tenant và dữ liệu cần bảo vệ → tách namespaces theo mức độ tin cậy → hạn RBAC/ServiceAccounts và quyền cluster-scoped → default-deny network với CNI thực thi → PSA Restricted và hardening Pod/host → ResourceQuota/LimitRange → CSI/PV/KMS/backup isolation → kiểm admission, operators, gateway và shared controllers → quan sát runtime, kiểm thử âm/dương và điều tra drift**. Với code không tin cậy hoặc dữ liệu nhạy cảm, **bổ sung sandboxed runtimes, dedicated nodes/virtual control planes hoặc clusters riêng** theo threat model.

**Thành công không phải là “đã tạo Namespace Payments và Analytics”, mà là có bằng chứng đúng principal không thể thực hiện hành động API trái quyền, đúng traffic bị chặn, đúng Pod không được cấp quyền host nguy hiểm, dữ liệu không bị truy qua backend dùng chung và rủi ro kernel/control-plane còn lại đã được chấp nhận hoặc cách ly phù hợp.**