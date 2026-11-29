# Phân biệt quyền ở namespace với quyền toàn cụm

## 1. Bài toán: một ClusterRole có nhất thiết là quyền toàn cụm?

Một đội ứng dụng muốn cho một Pod quan sát trạng thái các Deployment và Pod trong namespace `payments`, nhưng không được xem workload của `finance` hoặc tài nguyên cấp cụm như Node. Một người đề nghị: “Dùng `ClusterRole/view` là xong; chỉ cần viết `RoleBinding` trong namespace `payments`.” Người khác phản đối: “Đã là ClusterRole thì chắc chắn thấy toàn cụm.”

Phản đối đó **không chính xác**. Trong Kubernetes RBAC, cần phân biệt hai quyết định độc lập:

1. **Role hay ClusterRole**: tập các quy tắc về tài nguyên và hành động **được định nghĩa ở đâu**.
2. **RoleBinding hay ClusterRoleBinding**: **quyền được cấp ở phạm vi nào** và cho chủ thể nào.

Một **RoleBinding trong namespace** có thể trỏ đến một **ClusterRole**, nhưng chỉ cấp những quyền áp dụng được **trong namespace của RoleBinding**. Ngược lại, **ClusterRoleBinding** tới ClusterRole có thể cấp quyền đối với resource namespaced **ở mọi namespace** và resource **cluster-scoped**, theo các rules thực tế trong ClusterRole.

Nếu không hiểu khác biệt này, bạn dễ cấp nhầm quyền rộng cho ServiceAccount của ứng dụng, hoặc không hiểu vì sao `kubectl get pods -n payments` chạy được còn `kubectl get pods -A` bị `Forbidden`.

Bài thuộc chương **Phân quyền RBAC** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nó liên hệ với Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC, autoscaling, giám sát và thực hành triển khai/khắc phục sự cố workload an toàn theo nguyên tắc trạng thái mong muốn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt bốn đối tượng **Role, ClusterRole, RoleBinding, ClusterRoleBinding** và ranh giới phạm vi của từng loại.
2. Nhận diện resource **namespaced** và **cluster-scoped**; không nhầm `Namespace` object với các resource **bên trong** namespace.
3. Giải thích vì sao `RoleBinding → ClusterRole` không tự cấp quyền trên toàn cluster.
4. Hiểu sự khác nhau giữa `get/list/watch` theo namespace, `kubectl get ... -A` và truy vấn API ở phạm vi cluster.
5. Đọc `subjects`, `roleRef`, `apiGroups`, `resources`, `verbs`, `resourceNames` và subresources.
6. Kiểm tra RBAC bằng `kubectl auth can-i` mà không lẫn quyền của người vận hành với quyền của ServiceAccount.
7. Thiết kế quyền tối thiểu khi ứng dụng cần xem Pod/ConfigMap trong một hoặc nhiều namespace.
8. Thực hành cấp quyền bằng RoleBinding trong một namespace, đối chiếu HTTP 200/403 ở namespace khác và API cấp cluster.
9. Dùng ClusterRole chuẩn `view` thông qua **RoleBinding**, nhận diện phạm vi thật mà không tự tạo ClusterRoleBinding.
10. Phân tích sai sót quyền quá rộng, khả năng leo quyền gián tiếp, audit và quy trình rollback.

> **Giới hạn an toàn:** Không sửa `ClusterRoleBinding` hoặc role hệ thống trên cluster dùng chung. Không cấp `cluster-admin`, không gán quyền `secrets` cho app thử nghiệm và không dùng impersonation nếu chưa được cấp quyền. Lab tạo resource chỉ trong hai namespace riêng: `rbac-scope-lab` và `rbac-scope-peer`. Nếu không có quyền tạo namespace/RoleBinding, chỉ làm lab đọc và phân tích YAML, **không dùng production làm nơi thử**.

## 2. Luồng xác thực – phân quyền trong Kubernetes API

### 2.1. Identity khác authorization

Khi `kubectl` hoặc Pod gọi Kubernetes API:

```mermaid
flowchart LR
    CLIENT["User / ServiceAccount"] --> AUTHN["Authentication: nhận diện principal"]
    AUTHN --> AUTHZ["Authorization: RBAC / webhook / cơ chế khác"]
    AUTHZ --> ADM["Admission: validation/mutation nếu áp dụng"]
    ADM --> API["API operation"]
    AUTHN -. "không có credential hợp lệ" .-> E401["401 Unauthorized"]
    AUTHZ -. "không có quyền" .-> E403["403 Forbidden"]
```

- **Authentication** trả lời: ai đang yêu cầu? Ví dụ `system:serviceaccount:rbac-scope-lab:reader`.
- **Authorization** trả lời: principal đó có được thực hiện `get` một `configmap` trong `rbac-scope-lab` hay `list` mọi `pods` trên toàn cluster?
- **Admission** có thể tiếp tục kiểm tra một request ghi được phép ở tầng authorization, ví dụ Pod security, policy, quota hoặc validation.
- **RBAC** không phải policy truy cập HTTP ứng dụng, firewall, IAM cloud hay Kubernetes NetworkPolicy.

Trong phạm vi RBAC, **không có allow rule** thì quyền không được cấp. Kubernetes RBAC chuẩn có dạng **allow-only**, không có một “deny rule ưu tiên cao” trong Role để phủ định quyền đã được bind ở nơi khác.

### 2.2. RBAC nhìn thấy “yêu cầu” như thế nào?

Có thể hình dung một yêu cầu được đánh giá theo các thành phần:

```text
Principal:  system:serviceaccount:rbac-scope-lab:reader
API group:  ""                        (core API)
Resource:   configmaps
Subresource: nếu có, ví dụ pods/log
Verb:       get
Namespace:  rbac-scope-lab
Name:       lab-config

Kết quả:    allow / deny, xét hợp tất cả các grant có hiệu lực
```

Một lệnh tương tự nhưng đổi `Namespace: rbac-scope-peer` là **một yêu cầu khác**. Việc có quyền `get configmaps` trong namespace A không tự cho quyền `get configmaps` trong namespace B.

### 2.3. Permissions là hợp của các allow rules

Giả sử SA được cấp:

- RoleBinding A trong `payments` cho `get pods`.
- RoleBinding B trong `payments` cho `get configmaps`.
- ClusterRoleBinding C cho `list namespaces`.

SA được phép các hành động **hợp** của A, B và C theo phạm vi tương ứng. Không có rule “deny pods” để phủ định `get pods` đã được cấp ở Binding A.

Vì vậy khi điều tra “SA có quyền ngoài dự kiến”, phải xem **tất cả bindings có hiệu lực**, kể cả bindings theo nhóm và ClusterRoleBindings, không chỉ một RoleBinding trong manifest ứng dụng.

## 3. Resource namespaced và cluster-scoped

### 3.1. Resource có namespace

Ví dụ resource **namespaced** thường gặp:

| API resource | Ví dụ | Cách truy vấn |
| --- | --- | --- |
| `pods` | Pod chạy ứng dụng | `kubectl get pods -n payments` |
| `deployments.apps` | Deployment | `kubectl get deployment -n payments` |
| `services` | Service ClusterIP | `kubectl get service -n payments` |
| `configmaps` | ConfigMap | `kubectl get configmap -n payments` |
| `secrets` | Secret | `kubectl get secret -n payments` |
| `jobs.batch` / `cronjobs.batch` | Batch workloads | `kubectl get jobs -n payments` |
| `horizontalpodautoscalers.autoscaling` | HPA | `kubectl get hpa -n payments` |
| `persistentvolumeclaims` | PVC | `kubectl get pvc -n payments` |
| `roles.rbac.authorization.k8s.io` | Role | `kubectl get roles -n payments` |
| `rolebindings.rbac.authorization.k8s.io` | RoleBinding | `kubectl get rolebindings -n payments` |
| `serviceaccounts` | ServiceAccount | `kubectl get sa -n payments` |

Một namespaced resource thuộc về **một namespace cụ thể**. Các object như RoleBinding cũng namespaced; chúng không “bay” sang namespace khác chỉ vì `subjects` trỏ một ServiceAccount khác namespace.

### 3.2. Resource cấp cluster

Ví dụ **cluster-scoped** thường gặp:

| API resource | Vì sao cần quyền cấp cluster? |
| --- | --- |
| `namespaces` | Đối tượng Namespace không nằm bên trong một namespace nào |
| `nodes` | Node thuộc toàn cluster |
| `persistentvolumes` | PV không nằm trong namespace của PVC dù được claim tham chiếu |
| `storageclasses.storage.k8s.io` | StorageClass dùng chung |
| `clusterroles.rbac.authorization.k8s.io` | Định nghĩa quy tắc RBAC cấp cluster |
| `clusterrolebindings.rbac.authorization.k8s.io` | Binding cấp cluster |
| `customresourcedefinitions.apiextensions.k8s.io` | CRD định nghĩa API cluster |
| `apiservices.apiregistration.k8s.io` | Đăng ký APIService |
| `priorityclasses.scheduling.k8s.io` | PriorityClass dùng chung |
| `csidrivers.storage.k8s.io` | Driver CSI được nhận diện ở phạm vi cluster |

**Điểm dễ nhầm:** `Namespace` là resource **cluster-scoped**; những Pod/ConfigMap/RoleBinding **bên trong** namespace lại là namespaced resources. `kubectl get namespace payments` không giống `kubectl get pods -n payments` về quyền yêu cầu.

### 3.3. Tra scope thay vì đoán tên

Trên cluster cho phép xem API discovery:

```bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl api-resources -o wide
```

Lệnh cho biết resource có phải namespaced không, kind/API group và các verb hỗ trợ tùy API discovery. Với CustomResource, scope do CRD định nghĩa nên không thể chỉ đoán dựa vào tên. Nếu không được quyền discovery đầy đủ, hỏi đội nền tảng hoặc xem API schema được duyệt.

### 3.4. Tên Resource và API group phải khớp

Trong RBAC, `resources` thường dùng **tên API resource dạng số nhiều**, ví dụ `pods`, `deployments`, `persistentvolumeclaims`; `apiGroups` cần đúng group:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods", "configmaps"]
    verbs: ["get", "list"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list"]
```

Core group sử dụng `""`. Không ghi `apiGroups: ["v1"]` cho Pod vì `v1` là **API version**, không phải group.

## 4. Bốn đối tượng RBAC và vai trò thực tế

### 4.1. Bảng so sánh chính

| Object | Bản thân object thuộc phạm vi | Chức năng | Điều **không** thể suy ra |
| --- | --- | --- | --- |
| `Role` | Một namespace | Định nghĩa allow rules dùng cho namespace | Không thể dùng RoleBinding để cấp quyền cho Node cluster-scoped |
| `ClusterRole` | Cluster | Định nghĩa tập allow rules tái sử dụng, có thể chứa namespaced/cluster-scoped/non-resource URL | **Không tự cấp** quyền cho bất kỳ principal nào |
| `RoleBinding` | Một namespace | Gắn Role hoặc ClusterRole vào subject, hiệu lực trên namespaced resources của **namespace binding** | Không cấp quyền trên namespace khác hoặc resource cấp cluster |
| `ClusterRoleBinding` | Cluster | Gắn **ClusterRole** vào subject trong phạm vi cluster | Không tự có quyền nếu ClusterRole rules không cho phép |

Hai loại Role và ClusterRole chỉ **mô tả permissions**. Quyền thực sự được cấp thông qua **Binding**.

### 4.2. Sơ đồ quyền hiệu lực

```mermaid
flowchart TD
    SA["ServiceAccount: team-a/reader"]
    RB["RoleBinding: team-a"]
    ROLE["Role: team-a/one-configmap"]
    CR["ClusterRole: view"]
    CB["ClusterRoleBinding"]
    CROLE["ClusterRole: nodes-readonly"]
    SA --> RB
    RB --> ROLE
    RB -. "có thể trỏ thay Role" .-> CR
    SA -. "nếu được gán" .-> CB
    CB --> CROLE
    RB --> NSEFF["Quyền resources namespaced: chỉ team-a"]
    CB --> CLEFF["Quyền theo ClusterRole: cluster-level"]
```

Trong lab, ta sẽ tạo một RoleBinding tới Role riêng và một RoleBinding tới ClusterRole `view` của hệ thống để nhìn sự khác biệt; **không tạo ClusterRoleBinding**.

### 4.3. Role cho quyền chỉ đọc ConfigMap

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-lab-config
  namespace: rbac-scope-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-config"]
    verbs: ["get"]
```

Đây là allow rule chỉ dành cho ConfigMap **tên `lab-config`** trong namespace `rbac-scope-lab` khi được bind bằng RoleBinding tại đó. Định nghĩa Role **chưa đủ**; cần Binding tới subject cụ thể.

### 4.4. ClusterRole đọc Pod dùng cho nhiều namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: sample-read-pods
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

Manifest này chỉ để đọc; **không áp dụng vào lab** vì là resource cấp cluster. ClusterRole có thể tái sử dụng bằng các RoleBinding trong nhiều namespace:

- `RoleBinding` ở `payments` → quyền đọc Pod ở `payments`.
- Một RoleBinding **khác** ở `finance` → quyền đọc Pod ở `finance`.
- `ClusterRoleBinding` → quyền đọc Pod trên phạm vi cluster, theo đúng rule trên.

Không có binding nào thì ClusterRole vẫn chỉ là một định nghĩa chưa được cấp.

## 5. RoleBinding tới Role: quyền trong đúng namespace

### 5.1. Ví dụ ServiceAccount và RoleBinding

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: rbac-scope-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-config-reader
  namespace: rbac-scope-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: rbac-scope-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-lab-config
```

Trong ví dụ này:

- Subject là SA `rbac-scope-lab/config-reader`.
- `roleRef.kind: Role` tham chiếu Role **cùng namespace với RoleBinding**.
- RoleBinding cấp quyền tương ứng **trong `rbac-scope-lab`**.
- Không tự cấp quyền GET ConfigMap cùng tên ở `rbac-scope-peer`.
- Không tự cấp quyền đọc resource `namespaces` hoặc `nodes` cấp cluster.

### 5.2. Vì sao RoleBinding không nằm ở namespace của subject?

Một RoleBinding là namespaced object, nên nó có phạm vi do `metadata.namespace` quyết định. Subject ServiceAccount có thể ở namespace khác:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-remote-reader
  namespace: finance
subjects:
  - kind: ServiceAccount
    name: reports-reader
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: finance-report-read
```

Ví dụ trên **không dùng cho lab**; Role `finance-report-read` phải tồn tại trong namespace `finance`. Nếu được áp, quyền của Role được cấp **trong finance** cho SA **nằm tại payments**. Đây là mô hình cross-namespace **authorization** có thể hợp lệ, nhưng cần review kỹ dữ liệu/tenant.

**Không nhầm** với `Pod.spec.serviceAccountName`: một Pod trong `payments` không thể chỉ định một SA bằng tên namespace khác để chạy dưới SA `finance`.

### 5.3. Tạo Role mà không có Binding

Một Role không có RoleBinding/ClusterRoleBinding tương ứng không tự cấp quyền cho bất kỳ SA nào. Do đó khi API trả 403, kiểm tra đồng thời:

1. Role có rule đúng chưa?
2. RoleBinding có tồn tại ở **namespace mục tiêu**?
3. `subjects` trỏ đúng SA/user/group?
4. `roleRef` trỏ đúng Role?
5. Có rule khác hoặc authorization plugin nào tác động không?

## 6. RoleBinding tới ClusterRole vẫn **chỉ hiệu lực trong namespace binding**

### 6.1. Manifest thường gặp

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: namespace-viewer
  namespace: rbac-scope-lab
subjects:
  - kind: ServiceAccount
    name: namespace-viewer
    namespace: rbac-scope-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: view
```

Ở đây `roleRef.kind: ClusterRole` chỉ nghĩa Binding tham chiếu tới một tập rule có phạm vi định nghĩa **cluster**. Nhưng vì object là **RoleBinding** tại `rbac-scope-lab`, quyền trên **namespaced resources** vẫn chỉ nằm tại namespace đó.

Ví dụ với `ClusterRole/view` mặc định:

| Request | Kết quả kỳ vọng cho SA `namespace-viewer` chỉ có binding trên | Giải thích |
| --- | --- | --- |
| `list pods -n rbac-scope-lab` | **Allowed** | `view` có quyền xem Pod và Binding nằm tại namespace này |
| `get configmaps -n rbac-scope-lab` | **Allowed** | `view` thông thường có quyền xem ConfigMap |
| `list pods -n rbac-scope-peer` | **Forbidden** | Không có RoleBinding ở peer namespace |
| `list pods -A` | **Forbidden** | Truy vấn list Pod ở **cluster scope**, một RoleBinding không đủ |
| `list namespaces` | **Forbidden** | Resource `namespaces` cluster-scoped |
| `get secrets -n rbac-scope-lab` | **Forbidden** | `view` mặc định **không** cho đọc Secret |

Các giá trị trên giả định cluster dùng RBAC thông thường, built-in `view` chưa bị mở rộng và subject không nhận grant khác. Nếu kết quả khác, kiểm tra **effective permissions**, không kết luận ngay Kubernetes đang vi phạm scope.

### 6.2. RoleBinding không cấp quyền cluster-scoped rule của ClusterRole

Giả sử một ClusterRole vừa có:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list"]
```

Khi RoleBinding trong `payments` trỏ ClusterRole này:

- Quyền `get/list pods` có thể được cấp tại `payments`.
- Quyền `get/list nodes` **không được cấp thông qua RoleBinding đó** vì Node là cluster-scoped.

Đây là khác biệt then chốt: **ClusterRole chứa cluster-scoped rules không khiến RoleBinding trở thành ClusterRoleBinding**.

### 6.3. Tái sử dụng ClusterRole giữa nhiều namespace

Một tổ chức có ClusterRole chung `read-workload-status` rồi tạo:

```text
ClusterRole read-workload-status
  ├─ RoleBinding in namespace payments -> SA payments/monitor
  ├─ RoleBinding in namespace finance  -> SA finance/auditor
  └─ RoleBinding in namespace search   -> SA search/operator
```

Ba Binding cho phép **tái sử dụng cùng định nghĩa** mà không phải cấp access toàn cluster. Không nhất thiết phải tạo bản sao Role giống hệt ở mỗi namespace.

Tuy nhiên, khi ClusterRole chung thay đổi thêm verbs/resources, **mọi namespace đang bind nó** có thể hưởng thêm quyền. Vì vậy thay đổi ClusterRole dùng chung cũng cần change review và kiểm kê các bindings chịu ảnh hưởng.

## 7. ClusterRoleBinding tới ClusterRole: có thể cấp quyền toàn cụm

### 7.1. Ví dụ chỉ đọc Node (không áp dụng)

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: fleet-node-reader
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: fleet-node-reader-binding
subjects:
  - kind: ServiceAccount
    name: inventory
    namespace: platform
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: fleet-node-reader
```

Đây là **mẫu phân tích quyền, không chạy lab** vì tạo ClusterRole/ClusterRoleBinding là thay đổi cấp cluster. Nếu được cấp, SA `platform/inventory` có thể đọc Nodes của toàn cluster theo rule.

ClusterRoleBinding **không được dùng để trỏ tới Role namespaced**. `roleRef.kind` của nó phải là `ClusterRole`.

### 7.2. ClusterRoleBinding không tự có `cluster-admin`

Một ClusterRoleBinding tới `fleet-node-reader` ở trên chỉ cấp `get/list/watch nodes`. Nó **không** cấp xóa Pod hoặc đọc tất cả Secret vì ClusterRole không chứa các rules ấy.

Quy mô quyền phụ thuộc **tập rules**, không chỉ loại Binding. Tuy nhiên vì phạm vi toàn cluster, một grant tưởng chừng chỉ đọc có thể lộ topology, địa chỉ node, labels và metadata cần kiểm soát.

### 7.3. ClusterRoleBinding cho namespace resources cũng mở trên mọi namespace

Nếu ClusterRole chỉ có `get/list pods`, một ClusterRoleBinding tới ClusterRole đó có thể cho SA:

```text
get/list pods trong namespace payments
get/list pods trong namespace finance
get/list pods trong namespace search
list pods across all namespaces (/api/v1/pods)
```

Một RoleBinding tới **cùng ClusterRole** chỉ cấp cho namespace chứa RoleBinding. Vì thế khi cấp quyền quản một app duy nhất, chọn RoleBinding là thiết kế ít quyền hơn.

### 7.4. Có thể cấp quyền rộng cho một nhóm mà không cần từng ServiceAccount

Một ClusterRoleBinding có `subjects: [{kind: Group, name: system:serviceaccounts}]` sẽ tác động tới nhóm bao gồm **các ServiceAccount trong cluster**. Đây là loại grant rất rộng dù không liệt kê từng Pod.

Ví dụ khác là `system:authenticated`, gồm nhiều principal đã xác thực. Không tự gắn quyền dữ liệu nhạy cảm cho nhóm này; audit từng ClusterRoleBinding và ý nghĩa nhóm trước khi thay.

## 8. Cấu trúc RBAC rules và chi tiết dễ bỏ sót

### 8.1. `apiGroups`

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list"]
  - apiGroups: ["apps"]
    resources: ["deployments", "statefulsets"]
    verbs: ["get", "list"]
  - apiGroups: ["batch"]
    resources: ["jobs", "cronjobs"]
    verbs: ["get", "list"]
  - apiGroups: ["autoscaling"]
    resources: ["horizontalpodautoscalers"]
    verbs: ["get", "list"]
```

Đây là trích đoạn `rules`. Không ghi `apiGroups: ["v1"]` để đọc Pod. Với CRD cần group và resource thực như API discovery trả về.

### 8.2. `verbs` là thao tác API, không phải lệnh kubectl theo tên

| Verb | Tác động điển hình | Lưu ý |
| --- | --- | --- |
| `get` | Đọc **một** object theo tên | Không tự cho `list` |
| `list` | Liệt kê object trong scope | Không tự cho `watch` |
| `watch` | Theo dõi thay đổi qua API | Có thể cung cấp thông tin liên tục |
| `create` | Tạo object | Có thể nguy hiểm với Pod/RoleBinding/TokenRequest |
| `update` | Thay object hoặc subresource theo HTTP PUT | Cần quyền đúng subresource nếu request dùng nó |
| `patch` | Thay một phần object | `kubectl rollout restart` thường cần patch Deployment |
| `delete` | Xóa một object | Không tự cấp `deletecollection` |
| `deletecollection` | Xóa tập object theo API | Nguy hiểm nếu scope/selector sai |

Trong thực tế một câu lệnh kubectl có thể cần nhiều quyền: ví dụ `kubectl apply` tạo hoặc patch/update; `kubectl logs` cần quyền `get pods/log` chứ không chỉ `get pods`; `kubectl exec` dùng subresource `pods/exec` với verb tùy client/protocol, thường cần `create`.

### 8.3. Subresources là quyền riêng

```yaml
# Trích đoạn trong Role.rules, ví dụ chỉ cho đọc log Pod
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

`get pods` không tự cho `get pods/log`; tương tự `pods/exec`, `pods/portforward`, `deployments/scale` và `deployments/status` là các subresource có thể cần verb riêng.

**Cẩn trọng:** Quyền `pods/exec` hoặc `pods/portforward` có thể tạo đường truy cập dữ liệu/credentials bên trong workload, vượt quá mức an toàn của một quyền “quan sát”. Không thêm chỉ vì developer muốn debug cho tiện.

### 8.4. `resourceNames` và giới hạn verb

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-config"]
    verbs: ["get"]
```

Quyền này giới hạn `get` đúng tên ConfigMap. Với `list/watch`, hiệu lực `resourceNames` đòi request sử dụng field selector tương thích `metadata.name`; vì vậy **không** tự cho rằng có `list` thông thường chỉ vì Role có `resourceNames`. Lab dùng `get` để đơn giản và rõ ràng.

Với `create`, server chưa biết tên object theo cách tương thích trước khi authorization nên `resourceNames` không phải công cụ chung để hạn chế create theo tên. Dùng admission policy/thiết kế khác để hạn chế create nếu cần.

### 8.5. Non-resource URLs

Một ClusterRole có thể cấp quyền cho các URL không phải resource thông qua `nonResourceURLs`, ví dụ endpoint trạng thái API:

```yaml
# Trích đoạn ClusterRole.rules, không áp dụng
rules:
  - nonResourceURLs:
      - /healthz
      - /readyz
    verbs: ["get"]
```

Đây là quyền ở **non-resource request scope**, không gắn với namespace. Một RoleBinding namespaced không cấp non-resource URL permission theo cách ClusterRoleBinding. Một số endpoint discovery/health có thể đã được Kubernetes cấp quyền sẵn cho principal hoặc nhóm theo cấu hình cluster; cần đánh giá hiệu lực quyền thực tế.

## 9. `kubectl get -n` và `-A` là hai phạm vi authorization khác nhau

### 9.1. API URL làm rõ scope

```text
GET /api/v1/namespaces/payments/pods
    -> list pods trong namespace payments

GET /api/v1/namespaces/finance/pods
    -> list pods trong namespace finance

GET /api/v1/pods
    -> list pods ở phạm vi cluster (all namespaces)

GET /api/v1/namespaces
    -> list Namespace objects, bản thân là cluster-scoped

GET /api/v1/nodes
    -> list Node objects, cluster-scoped
```

Nếu SA được RoleBinding grant `list pods` trong `payments`:

- `kubectl get pods -n payments` có thể thành công.
- `kubectl get pods -n finance` có thể `Forbidden`.
- `kubectl get pods -A` có thể `Forbidden` vì đó là **truy vấn cluster-wide**, không phải client tự ghép các lệnh list từng namespace.
- `kubectl get namespaces` có thể `Forbidden` vì cần quyền trên resource `namespaces`.

Ngay cả khi SA có RoleBinding trong **nhiều** namespace, nó vẫn không nhất thiết có quyền một request `list pods` ở cluster scope. Nó có thể list từng namespace mà mình được cấp, rồi tổng hợp ở **client**, nhưng điều này khác quyền `get pods -A`.

### 9.2. Bảng ánh xạ lệnh sang quyền

| Lệnh | Resource và verb chính | Phạm vi |
| --- | --- | --- |
| `kubectl get pod x -n payments` | `get pods` | `payments` |
| `kubectl get pods -n payments` | `list pods` | `payments` |
| `kubectl get pods -A` | `list pods` | Cluster scope |
| `kubectl get namespace payments` | `get namespaces` | Cluster scope |
| `kubectl get nodes` | `list nodes` | Cluster scope |
| `kubectl get pvc -n payments` | `list persistentvolumeclaims` | `payments` |
| `kubectl get pv` | `list persistentvolumes` | Cluster scope |
| `kubectl logs pod/x -n payments` | `get pods/log` (có thể cần Pod metadata tùy client) | `payments` |
| `kubectl rollout restart deployment/x -n payments` | `patch deployments` | `payments` |
| `kubectl scale deployment/x -n payments` | `update deployments/scale` hoặc tương ứng API/client | `payments` |

Một số lệnh cần quyền discovery/get bổ sung và khác giữa client/server version. Khi gặp `Forbidden`, đọc **resource, subresource, verb, namespace trong lỗi thực** thay vì đoán từ chữ trong lệnh.

### 9.3. Default namespace của kubeconfig không thay đổi RBAC

`kubectl config set-context --current --namespace=payments` chỉ thay **namespace mặc định mà client gửi trong request**. Nó **không** cấp thêm quyền.

Tương tự `kubectl -n finance ...` chỉ thay nơi yêu cầu API được gửi. Nếu principal chưa có Binding ở `finance`, đổi flag `-n` không vượt được authorization.

## 10. ServiceAccount, User, Group và RoleBinding subject

### 10.1. Các loại subject

```yaml
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: rbac-scope-lab
  - kind: User
    name: team.lead@example.invalid
    apiGroup: rbac.authorization.k8s.io
  - kind: Group
    name: project-observers
    apiGroup: rbac.authorization.k8s.io
```

Đây là **đoạn mẫu**, không dùng để apply. Với ServiceAccount subject cần đúng namespace; User/Group là danh tính do hệ thống authentication cung cấp, **không phải tài nguyên User/Group Kubernetes có thể `kubectl create user` trực tiếp**.

### 10.2. ServiceAccount identity

Một SA `config-reader` ở `rbac-scope-lab` được nhận diện:

```text
system:serviceaccount:rbac-scope-lab:config-reader
```

Các nhóm có thể bao gồm:

```text
system:serviceaccounts
system:serviceaccounts:rbac-scope-lab
system:authenticated
```

Binding tới `system:serviceaccounts` có thể tác động nhiều hơn rất nhiều so với Binding tới một SA cụ thể. Đặc biệt nguy hiểm khi đặt ở ClusterRoleBinding và ClusterRole có rules rộng.

### 10.3. Namespace trong `subjects` không quyết định scope

Với RoleBinding:

```yaml
metadata:
  namespace: finance
subjects:
  - kind: ServiceAccount
    name: importer
    namespace: payments
roleRef:
  kind: ClusterRole
  name: view
  apiGroup: rbac.authorization.k8s.io
```

Quyền `view` trên namespaced resources (nếu granted) nằm ở **finance**, dù subject sống ở `payments`. Không đảo logic này khi kiểm tra access.

### 10.4. Authentication và RBAC authorization không thay thế nhau

Token SA hợp lệ nhưng thiếu quyền → thường HTTP 403. Token thiếu/hết hạn/sai audience → có thể HTTP 401. API timeout hoặc TLS lỗi → cần kiểm tra network/CA, không kết luận Role sai.

Một token hợp lệ của SA có quyền thấp không thể tự biến thành cluster-admin chỉ nhờ đặt `namespace=default` hay đổi Host header. Tuy nhiên quyền tạo Pod/exec hay quản một ServiceAccount mạnh có thể là đường leo quyền gián tiếp, cần review thêm bên ngoài “đọc list/get” thông thường.

## 11. Built-in ClusterRoles và giới hạn khi dùng `view`, `edit`, `admin`

### 11.1. Vai trò chuẩn

| ClusterRole thường có | Mục đích khái quát | Cảnh báo |
| --- | --- | --- |
| `view` | Xem nhiều resource namespaced, thường không có quyền đọc Secrets hoặc sửa workload | Scope do Binding; có thể bị mở rộng qua aggregation |
| `edit` | Thay nhiều resource namespaced | Có khả năng đọc Secret và sửa Pod; rất rộng cho ứng dụng |
| `admin` | Quản lý nhiều resource namespaced và một số quyền RBAC trong namespace | Không đồng nghĩa cluster-admin; vẫn chịu escalation checks |
| `cluster-admin` | Quyền rất rộng trên resources/non-resource URLs | Không dùng cho ứng dụng thông thường hoặc lab |

Các ClusterRole mặc định là **tập rules có thật cần xem trên cluster cụ thể**. Kubernetes/administrators có thể mở rộng bằng CRDs và aggregation; không giả định bảng này là hợp đồng bất biến cho mọi version.

### 11.2. RoleBinding tới `view` phù hợp cho quan sát namespace

Đối với một đội chỉ cần xem workload trong `payments`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-observers
  namespace: payments
subjects:
  - kind: Group
    name: payments-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: view
  apiGroup: rbac.authorization.k8s.io
```

Binding này không có quyền đọc Pod ở `finance` hay list Nodes chỉ vì ClusterRole được đặt tên `view`. Tuy vậy, `view` thường rộng hơn nhu cầu của **một ứng dụng chỉ đọc ConfigMap theo tên**, nên app nên dùng Role hẹp.

### 11.3. Aggregated ClusterRoles có thể thay đổi

Một ClusterRole có `aggregationRule` có thể tổng hợp rules từ các ClusterRole khác theo labels. Hệ thống `view`/`edit`/`admin` có thể được mở rộng để xem CustomResource của một operator.

Hệ quả:

- RoleBinding tới `view` có thể nhận thêm quyền xem CRD namespaced khi cluster thay đổi.
- Review phải xét **rules đã tổng hợp hiện tại**, không chỉ một manifest gốc.
- Không trực tiếp sửa built-in ClusterRole `view` để “chữa quyền” một namespace; ảnh hưởng mọi bindings đang dùng role đó.

### 11.4. Vì sao không cấp `edit` để debug?

`edit` thường có thể thay Pod/Deployment, đọc Secrets theo rules mặc định và tạo đường tận dụng credentials của ServiceAccounts trong namespace. Dù chỉ gắn bằng RoleBinding, nó vẫn có rủi ro bảo mật đáng kể **trong namespace đó**.

Nếu người dùng cần log, cấp `get pods/log`; nếu cần `get pods`, cấp đúng get/list tùy nhu cầu. `edit` không phải quyền “debug nhẹ”.

## 12. Kiểm chứng quyền bằng `kubectl auth can-i`

### 12.1. Phân biệt principal hiện tại

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s auth can-i get pods -n rbac-scope-lab
kubectl --context=kind-lab-k8s auth can-i list pods -n rbac-scope-lab
kubectl --context=kind-lab-k8s auth can-i list nodes
kubectl --context=kind-lab-k8s auth can-i list pods --all-namespaces
```

**Không có `--as`**, các lệnh trên kiểm tra quyền của **user/credential đang dùng trong kubeconfig**. Nếu user đó là admin, mọi lệnh có thể trả `yes` dù ServiceAccount của Pod không có quyền nào.

### 12.2. Impersonation khi người dùng được cấp quyền

Người có quyền `impersonate` phù hợp có thể yêu cầu API kiểm tra như một principal khác:

```bash
# Chỉ chạy nếu tổ chức đã cấp quyền impersonate tương ứng.
kubectl --context=kind-lab-k8s auth can-i get \
  configmap/lab-config -n rbac-scope-lab \
  --as=system:serviceaccount:rbac-scope-lab:config-reader

kubectl --context=kind-lab-k8s auth can-i get \
  configmap/peer-config -n rbac-scope-peer \
  --as=system:serviceaccount:rbac-scope-lab:config-reader

kubectl --context=kind-lab-k8s auth can-i list nodes \
  --as=system:serviceaccount:rbac-scope-lab:config-reader
```

Nếu `Forbidden` do thiếu impersonation, **không tự cấp quyền impersonate/cluster-admin**. Cần phân biệt lỗi người kiểm tra **không được impersonate** với kết quả authorization của subject định kiểm tra.

### 12.3. Nuance: nhóm khi impersonate

Khi dùng `--as=system:serviceaccount:...`, các **nhóm** của SA thật có thể không tự được đưa vào request impersonated giống hệt khi token SA xác thực. Nếu quyền được cấp qua nhóm `system:serviceaccounts:<namespace>` hoặc `system:authenticated`, kết quả có thể khác so với Pod dùng token thật.

Muốn mô phỏng nhóm chính xác có thể cần `--as-group` tương ứng **và quyền impersonate cả các group đó**, không phải ai cũng được phép. Vì vậy test với **token trong Pod thật** của lab có thể cho bằng chứng xác thực/phân quyền gần thực tế hơn, không yêu cầu rộng quyền impersonation.

### 12.4. `auth can-i --list` có giới hạn

`kubectl auth can-i --list -n payments` có thể cung cấp danh sách các quyền hiệu lực theo cơ chế SubjectAccessReview/SelfSubjectRulesReview, nhưng không phải lời cam kết đầy đủ trong mọi hệ authorization, đặc biệt khi rules phụ thuộc các điều kiện ngoại vi.

Đừng chụp một bảng `can-i --list` rồi tuyên bố mọi hoạt động chắc chắn được phép; với access nhạy cảm, kiểm tra request cụ thể ở đúng verb/resource/name/namespace và audit bindings.

## 13. Lab A — Phân loại resource và binding hiện có (chỉ đọc)

Lab A **không tạo/xóa resource**. Dùng cluster dev/lab đã được phép, thay context `kind-lab-k8s` bằng context thật.

### 13.1. Preflight

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s api-resources --namespaced=true
kubectl --context=kind-lab-k8s api-resources --namespaced=false
```

Chọn hai resource namespaced như `pods`, `configmaps` và hai cluster-scoped như `nodes`, `namespaces`. Viết ra URL API hoặc lệnh tương ứng.

### 13.2. Đọc một RoleBinding được phép

```bash
kubectl --context=kind-lab-k8s -n APP_NAMESPACE get rolebindings
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get rolebinding BINDING_NAME -o yaml
```

Thay `APP_NAMESPACE`, `BINDING_NAME` bằng dữ liệu thật. Trả lời:

1. Binding **thuộc namespace nào**?
2. `subjects` gồm User, Group hay ServiceAccount?
3. `roleRef.kind` là Role hay ClusterRole?
4. Nếu ClusterRole, Binding có cấp rights ngoài namespace không?
5. Role/ClusterRole thực có rules nào? Có `pods/log` hoặc `secrets` không?

Không tự sửa Binding của team khác khi phát hiện quyền rộng; báo owner/platform theo quy trình.

### 13.3. Đọc ClusterRoleBinding nếu được cấp quyền

```bash
kubectl --context=kind-lab-k8s get clusterrolebindings
kubectl --context=kind-lab-k8s \
  get clusterrolebinding APPROVED_BINDING -o yaml
```

Nếu RBAC không cho đọc cluster-wide, dừng phần này. Một user có thể được quyền đọc RoleBinding trong namespace nhưng không được list ClusterRoleBindings — đó là **một minh họa chính xác của scope**.

### 13.4. Bảng phân tích

| Object đọc được | Namespace | `roleRef.kind` | Subject | Phạm vi rights theo Binding |
| --- | --- | --- | --- | --- |
| RoleBinding A | `payments` | Role | SA A | `payments` |
| RoleBinding B | `payments` | ClusterRole | Group B | `payments` (với namespaced resources) |
| ClusterRoleBinding C | Không có namespace | ClusterRole | SA C | Cluster theo rules |
| ClusterRole D | Không có namespace | Không áp dụng | Chưa bind | **Không tự có rights** |

**Hoàn thành Lab A** khi có thể giải thích vì sao RoleBinding tham chiếu ClusterRole không tự biến thành quyền toàn cụm.

## 14. Lab B — Hai namespace, một ServiceAccount và kiểm chứng HTTP 200/403

Lab B tạo tài nguyên có kiểm soát chỉ trong `rbac-scope-lab` và `rbac-scope-peer`. Không tạo ClusterRole/ClusterRoleBinding, không dùng Secret nhạy cảm, không cần quyền sửa Node hoặc namespace production.

### 14.1. Điều kiện an toàn

- Cluster **dev/lab** có API server reachable từ các Pod, CNI/DNS hoạt động.
- Có quyền tạo **hai namespace riêng** và các object ServiceAccount, Role/RoleBinding, ConfigMap, Pod trong namespace lab.
- Có thể pull `python:3.12-alpine`; quota đủ cho một Pod nhỏ.
- Không có policy mở rộng làm `default`/mọi SA được quyền quá rộng, hoặc đã xác định cách diễn giải kết quả bất thường.
- Không dùng các namespace này nếu đã tồn tại từ trước và có owner khác.

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s auth can-i create namespaces
kubectl --context=kind-lab-k8s get namespace rbac-scope-lab
kubectl --context=kind-lab-k8s get namespace rbac-scope-peer
```

Hai lệnh `get namespace` kỳ vọng `NotFound` **trước khi tạo**; nếu tên đã tồn tại, **dừng và kiểm tra ownership**. `NotFound` không phải lỗi gây mất an toàn trong preflight này.

### 14.2. Tạo namespaces

```bash
kubectl --context=kind-lab-k8s create namespace rbac-scope-lab
kubectl --context=kind-lab-k8s create namespace rbac-scope-peer
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  auth can-i create roles.rbac.authorization.k8s.io
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  auth can-i create rolebindings.rbac.authorization.k8s.io
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  auth can-i create serviceaccounts
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  auth can-i create pods
```

Nếu không có quyền thao tác, không cố nâng quyền; chỉ tiếp tục lab đọc. Namespace `rbac-scope-peer` được dùng **làm đối chứng khác namespace**, không có RoleBinding cấp cho reader.

### 14.3. ConfigMap ở cả hai namespace

Lưu `rbac-scope-configmaps.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-config
  namespace: rbac-scope-lab
data:
  mode: "safe-read"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: peer-config
  namespace: rbac-scope-peer
data:
  mode: "peer-should-not-be-readable"
```

Các ConfigMap chỉ có dữ liệu giả, không chứa thông tin nhạy cảm. Tạo chúng giúp test có **hai object thật** thay vì trỏ tới object không tồn tại.

### 14.4. Tạo SA, Role và RoleBinding

Lưu `rbac-scope-reader.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: rbac-scope-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-lab-config
  namespace: rbac-scope-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-config-reader
  namespace: rbac-scope-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: rbac-scope-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-lab-config
```

Áp dụng với server dry-run trước:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-configmaps.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-configmaps.yaml
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-reader.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-reader.yaml

kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get serviceaccount config-reader
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get role read-lab-config -o yaml
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get rolebinding bind-config-reader -o yaml
```

Nếu RoleBinding create bị Kubernetes từ chối vì **RBAC privilege escalation prevention**, không lách bằng cluster-admin; kiểm tra quyền tự có và policy tổ chức. Người được phép tạo RoleBinding không mặc nhiên có thể bind **bất kỳ** quyền nào mình chưa sở hữu.

### 14.5. Một script kiểm tra API, không in token

Lưu `rbac-scope-check-script.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rbac-scope-check-script
  namespace: rbac-scope-lab
data:
  check.py: |
    import os
    import ssl
    import sys
    from pathlib import Path
    from urllib.error import HTTPError
    from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener

    root = Path("/var/run/secrets/kubernetes.io/serviceaccount")
    token = (root / "token").read_text(encoding="utf-8").strip()
    tls_context = ssl.create_default_context(cafile=str(root / "ca.crt"))
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=tls_context))
    base = "https://kubernetes.default.svc"
    mode = os.environ["CHECK_MODE"]

    own_config = "/api/v1/namespaces/rbac-scope-lab/configmaps/lab-config"
    peer_config = "/api/v1/namespaces/rbac-scope-peer/configmaps/peer-config"
    own_pods = "/api/v1/namespaces/rbac-scope-lab/pods"
    peer_pods = "/api/v1/namespaces/rbac-scope-peer/pods"
    all_namespaces = "/api/v1/namespaces"
    all_pods = "/api/v1/pods"
    own_secrets = "/api/v1/namespaces/rbac-scope-lab/secrets"

    tests = {
        "reader": [
            ("own configured ConfigMap", own_config, 200),
            ("peer ConfigMap", peer_config, 403),
            ("list own Pods", own_pods, 403),
            ("list Namespaces", all_namespaces, 403),
        ],
        "default": [
            ("own configured ConfigMap", own_config, 403),
            ("peer ConfigMap", peer_config, 403),
            ("list Namespaces", all_namespaces, 403),
        ],
        "viewer": [
            ("list own Pods", own_pods, 200),
            ("list peer Pods", peer_pods, 403),
            ("list all Pods", all_pods, 403),
            ("list Namespaces", all_namespaces, 403),
            ("list own Secrets", own_secrets, 403),
        ],
    }

    if mode not in tests:
        print("Unknown test mode")
        sys.exit(2)

    passed = True
    for label, path, expected in tests[mode]:
        request = Request(base + path, headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        })
        try:
            with opener.open(request, timeout=10) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
        except Exception as error:
            print("Transport/client error:", type(error).__name__)
            sys.exit(2)
        print(label + ": HTTP " + str(status)
              + " (expected " + str(expected) + ")")
        if status != expected:
            passed = False
    print("RBAC_SCOPE_TEST=" + ("PASS" if passed else "FAIL"))
    sys.exit(0 if passed else 1)
```

Script đọc token **chỉ trong bộ nhớ của container** rồi gọi API server qua HTTPS với CA được mount; nó không in token, Authorization header, danh sách Pod/Secret hoặc nội dung ConfigMap. `ProxyHandler({})` tránh chuyển request đến API nội bộ qua HTTP proxy từ environment.

**Chú ý:** HTTP 403 có ý nghĩa khi Pod thật sự chạy và token/HTTPS hoạt động. Nếu tất cả test trả 401/timeout, nguyên nhân có thể ở token audience, DNS, API Service hoặc NetworkPolicy; kết quả **chưa** chứng minh phạm vi RBAC.

### 14.6. Hai Pod dùng reader và default ServiceAccount

Lưu `rbac-scope-test-pods.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: reader-check
  namespace: rbac-scope-lab
  labels:
    lesson: rbac-scope
    identity: reader
spec:
  serviceAccountName: config-reader
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: checker
      image: python:3.12-alpine
      command: ["python", "/opt/check/check.py"]
      env:
        - name: CHECK_MODE
          value: "reader"
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: code
          mountPath: /opt/check
          readOnly: true
  volumes:
    - name: code
      configMap:
        name: rbac-scope-check-script
---
apiVersion: v1
kind: Pod
metadata:
  name: default-check
  namespace: rbac-scope-lab
  labels:
    lesson: rbac-scope
    identity: default
spec:
  # Không khai báo serviceAccountName -> dùng SA default của namespace.
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: checker
      image: python:3.12-alpine
      command: ["python", "/opt/check/check.py"]
      env:
        - name: CHECK_MODE
          value: "default"
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: code
          mountPath: /opt/check
          readOnly: true
  volumes:
    - name: code
      configMap:
        name: rbac-scope-check-script
```

Áp dụng:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-check-script.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-check-script.yaml

kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-test-pods.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-test-pods.yaml

kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pods -o wide
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod reader-check \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod default-check \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

Chờ hai Pod đạt `Succeeded` hoặc `Failed` rồi đọc logs; nếu còn `Pending/ContainerCreating`, xem Pod Events/image pull thay vì quy cho RBAC:

```bash
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod reader-check default-check

kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  logs pod/reader-check -c checker
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  logs pod/default-check -c checker

kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod reader-check \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod default-check \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
```

### 14.7. Kết quả mong đợi và cách kết luận

| Test từ Pod | `reader-check` | `default-check` | Ý nghĩa |
| --- | --- | --- | --- |
| GET `lab-config` trong `rbac-scope-lab` | **200** | **403** | Chỉ reader có grant namespaced đúng tên |
| GET `peer-config` trong `rbac-scope-peer` | **403** | **403** | Không có Binding tại namespace peer |
| LIST Pods trong `rbac-scope-lab` | **403** | Không thử | Reader chỉ được GET một ConfigMap |
| LIST Namespace objects | **403** | **403** | Đây là resource cluster-scoped |
| Script exit code | `0` nếu tất cả expected | `0` nếu tất cả expected | Mỗi Pod kiểm chứng identity riêng |

Nếu `reader-check` có HTTP 200 ở peer, cần kiểm tra RoleBinding/ClusterRoleBinding khác, nhóm SA hoặc authorization plugin. Nếu default-check nhận HTTP 200 ở own config, namespace không còn “sạch” theo giả định lab — phải điều tra quyền, **không** xem kết quả khác với lý thuyết là bug tự thân của RBAC.

**Bằng chứng cần lưu:** Pod `serviceAccountName`, Role/RoleBinding YAML, request path/verb, HTTP status và exit code. Không lưu token.

## 15. Lab C — RoleBinding tới ClusterRole `view` vẫn không có quyền toàn cụm

Lab C được thực hiện **sau Lab B** trong `rbac-scope-lab`. Nó **không sửa ClusterRole `view`** và không tạo ClusterRoleBinding; chỉ tạo một SA và RoleBinding **namespaced**.

### 15.1. Kiểm tra built-in `view` trước

Nếu được cấp quyền đọc ClusterRole:

```bash
kubectl --context=kind-lab-k8s get clusterrole view -o yaml
```

Xác minh class `view` có `list pods` trên namespaced resources nhưng **không cấp list secrets**, và đã hiểu role có thể được aggregation controller mở rộng. Nếu cluster đã tùy biến `view` quá rộng hoặc không cho inspect, **bỏ qua Lab C**; không tự dùng built-in role mà chưa đánh giá.

### 15.2. Tạo SA và RoleBinding tham chiếu `view`

Lưu `rbac-scope-viewer.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: namespace-viewer
  namespace: rbac-scope-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-namespace-viewer
  namespace: rbac-scope-lab
subjects:
  - kind: ServiceAccount
    name: namespace-viewer
    namespace: rbac-scope-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: view
```

**Điểm cần quan sát:** `roleRef.kind: ClusterRole` nhưng `kind` ở resource cấp quyền là `RoleBinding`. Vì vậy privilege scope vẫn là namespace của Binding. Nếu Kubernetes không cho người dùng bind một ClusterRole mà họ không sở hữu đủ quyền (privilege escalation prevention), dừng; không nâng quyền để ép lab pass.

### 15.3. Tạo Pod kiểm tra cùng script

Lưu `rbac-scope-viewer-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: viewer-check
  namespace: rbac-scope-lab
  labels:
    lesson: rbac-scope
    identity: viewer
spec:
  serviceAccountName: namespace-viewer
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: checker
      image: python:3.12-alpine
      command: ["python", "/opt/check/check.py"]
      env:
        - name: CHECK_MODE
          value: "viewer"
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: code
          mountPath: /opt/check
          readOnly: true
  volumes:
    - name: code
      configMap:
        name: rbac-scope-check-script
```

Áp dụng khi các checks trước đều đạt:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-viewer.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-viewer.yaml
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-viewer-pod.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-viewer-pod.yaml

kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod viewer-check -o wide
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  logs pod/viewer-check -c checker
```

Đọc logs sau khi Pod chạy xong; nếu chưa có log hoặc Pod Pending, xem `describe pod`.

### 15.4. Kết quả mong đợi

```text
list own Pods: HTTP 200 (expected 200)
list peer Pods: HTTP 403 (expected 403)
list all Pods: HTTP 403 (expected 403)
list Namespaces: HTTP 403 (expected 403)
list own Secrets: HTTP 403 (expected 403)
RBAC_SCOPE_TEST=PASS
```

Bảng diễn giải:

| Điều được kiểm chứng | Cấp quyền thực tế |
| --- | --- |
| LIST Pod trong namespace của Binding | `view` qua RoleBinding cấp quyền namespaced ở đó |
| LIST Pod namespace khác | Không được cấp |
| LIST Pod toàn cluster | Không được cấp chỉ bằng RoleBinding |
| LIST Namespace objects | Cluster-scoped, không được cấp chỉ bằng RoleBinding |
| LIST Secrets ngay cả trong namespace Binding | `view` mặc định không cấp đọc Secrets |

**Không dùng sự thành công của `list own pods` làm bằng chứng `viewer` có quyền toàn cụm.** Chính negative controls sang peer và cluster-scope là trọng tâm của Lab C.

## 16. Xử lý lỗi RBAC theo phạm vi và phòng tránh leo quyền

### 16.1. Lỗi `Forbidden` chứa thông tin quan trọng

Một lỗi API minh họa:

```text
pods is forbidden:
User "system:serviceaccount:payments:reader"
cannot list resource "pods" in API group ""
in the namespace "finance"
```

Đọc theo thứ tự:

1. **User** đang xác thực là principal nào?
2. `verb` là `list` hay `get`?
3. Resource và API group là gì?
4. Namespace đích là `finance` hay quyền cluster-scoped?
5. Binding cấp quyền cho principal đó nằm ở đâu?
6. Rule có resource/subresource/verb khớp không?

Không chữa bằng cách tạo ClusterRoleBinding `cluster-admin`. Có thể chỉ thiếu một RoleBinding ở namespace `finance` nếu ứng dụng **thực sự** được phê duyệt xem dữ liệu đó.

### 16.2. Bảng tình huống

| Triệu chứng | Nguyên nhân có thể | Hướng giải quyết |
| --- | --- | --- |
| `get pods -n payments` OK, `-n finance` 403 | Binding chỉ ở payments | Xác minh nhu cầu; nếu cần, tạo Binding riêng tại finance |
| `get pods -n payments` OK, `get pods -A` 403 | Cluster-wide list không được RoleBinding grant | Dùng query từng namespace được phép hoặc xin quyền cluster-wide đã review |
| `get namespace payments` 403 | `namespaces` là cluster-scoped | Cần ClusterRoleBinding có rule phù hợp nếu thực sự cần |
| `get pv` 403, `get pvc -n payments` OK | PV cluster-scoped, PVC namespaced | Phân biệt API scope và cấp quyền tương ứng |
| Role có đúng rule nhưng Pod 403 | RoleBinding thiếu/sai subject/sai namespace | Kiểm tra RoleBinding metadata/roleRef |
| RoleBinding tới `view` nhưng `get secrets` 403 | `view` mặc định không cho Secrets | Không mở Secrets nếu ứng dụng chỉ cần quan sát |
| `get pods` OK nhưng `kubectl logs` 403 | Chưa có `get pods/log` | Cấp subresource đúng nhu cầu |
| `kubectl exec` 403 | Chưa có `pods/exec` với verb tương ứng | Review rủi ro; không cấp tùy tiện |
| `kubectl rollout restart` 403 | Thiếu `patch deployments` | Cân nhắc quyền release operator, không cho app runtime |
| `kubectl scale` 403 | Thiếu quyền `deployments/scale` phù hợp | Cấp cho HPA/controller/release principal thích hợp |
| `get nodes` 403 dù có RoleBinding tới ClusterRole | Node cluster-scoped | RoleBinding không cấp cluster-scoped permission |
| `get secrets` 200 bất ngờ | Binding khác, nhóm hoặc role tùy biến | Audit effective grants, ưu tiên thu hẹp |
| `auth can-i` báo yes, Pod lại 403 | Đang kiểm tra kubeconfig human principal | Impersonate khi được phép hoặc test trong Pod |
| `auth can-i --as` khác Pod thực | Nhóm/impersonation hoặc token context khác | Xem group grants, actual token authn |
| Tạo RoleBinding bị 403 | Privilege escalation prevention / bind permissions | Review quy trình cấp RBAC, không lách |
| Xóa RoleBinding mà SA vẫn có quyền | Có RoleBinding/ClusterRoleBinding khác | Inventory toàn bộ grants, nhóm |
| Pod token lỗi HTTP 401 | Authentication/audience/rotation | Không quy vội là RBAC |
| API timeout/TLS failed | DNS, NetworkPolicy, CA hoặc API server | Khoanh vùng network/TLS trước |
| Truy cập CRD 403 | API group/resource khác với core | Kiểm tra `kubectl api-resources` và rule group |

### 16.3. Quyền `escalate`, `bind` và chống tự nâng quyền

Kubernetes kiểm tra việc tạo/sửa Role/ClusterRole và tạo Binding để hạn chế người dùng tự cấp quyền vượt mức họ hiện có nếu không được cho phép qua các cơ chế `escalate` hoặc `bind` tương ứng.

Ví dụ, có quyền `create rolebindings` **không mặc nhiên** có quyền bind `cluster-admin` cho chính mình. Tương tự, có quyền `update roles` không tự cho phép thêm các verbs mình không có.

Tuy nhiên, **không nên coi các kiểm tra này là phòng vệ duy nhất**. Quyền tạo/sửa Pod/Deployment, sử dụng ServiceAccount có quyền mạnh, xem Secrets hoặc exec vào container có token có thể tạo những con đường leo quyền gián tiếp. RBAC design phải xét **khả năng lạm dụng workload**, không chỉ động tác tạo RoleBinding.

### 16.4. `roleRef` trong Binding không được đổi tùy tiện

Trong Kubernetes, `roleRef` của RoleBinding/ClusterRoleBinding là **immutable**. Muốn chuyển một Binding từ Role A sang Role B thông thường phải xóa và tạo lại Binding theo quy trình thay đổi, hoặc tạo Binding mới được kiểm soát.

Đừng patch roleRef trên production và kỳ vọng sửa thành công trong một lượt. Thay một Binding có thể làm gián đoạn quyền của nhiều clients; cần kiểm kê principals, apply plan, monitoring và rollback.

### 16.5. Non-resource URL và API discovery

Một principal có thể được quyền truy vấn một số API discovery endpoints hoặc `/healthz` do các ClusterRoleBindings hệ thống. Điều đó **không** có nghĩa principal đọc được Nodes/Secrets. Khi audit `kubectl get --raw`, phân biệt non-resource URLs với resource request `/api/v1/namespaces/...`.

## 17. Thiết kế quyền tối thiểu và quản trị RBAC

### 17.1. Quy trình từ yêu cầu nghiệp vụ tới grant

Một runbook trước khi cấp quyền:

1. Ghi **principal**: User/Group/ServiceAccount chính xác, namespace của SA nếu có.
2. Liệt kê **API actions thực sự cần**: group, resource, subresource, verb, name.
3. Xác định **resource scope** bằng API discovery: namespaced hay cluster-scoped?
4. Nếu chỉ cần một namespace, ưu tiên **Role + RoleBinding** hoặc **ClusterRole được review + RoleBinding**.
5. Nếu nhiều namespace cụ thể, cân nhắc **RoleBindings riêng ở từng namespace**.
6. Chỉ dùng **ClusterRoleBinding** nếu thật sự cần cluster-scoped resources hoặc thao tác across all namespaces.
7. Tránh `verbs: ["*"]`, `resources: ["*"]`, cấp quyền Secrets, `pods/exec` hoặc role mutation trừ khi có lý do rõ.
8. Kiểm tra rights qua `can-i` với principal đúng khi được phép, rồi với request thật từ Pod/test identity.
9. Audit Group/ClusterRoleBindings bổ sung và xem những permissions không mong muốn.
10. Rollout qua GitOps/change review; giám sát `403`, incident, owner và rollback.

### 17.2. Khi một ứng dụng cần hai namespace

Nếu một collector chỉ được xem Pod tại `payments` và `finance`, có hai cách phổ biến:

- **Một ClusterRole** với `get/list/watch pods`, **hai RoleBinding** tại payments và finance trỏ cùng SA nguồn.
- Hai Role tương đương, một ở mỗi namespace và RoleBinding tương ứng.

Không nhất thiết cần ClusterRoleBinding. Cấp ClusterRoleBinding sẽ mở quyền trên **mọi namespace** nếu role có `list pods`, rộng hơn nhu cầu hai namespace.

### 17.3. Khi thật sự cần resource cấp cluster

Một platform operator cần xem trạng thái Nodes/StorageClasses có thể cần ClusterRole và **ClusterRoleBinding** với các rules chỉ đọc tương ứng. Cần tách nhiệm vụ:

- Application SA đọc ConfigMap của chính app: RoleBinding namespaced.
- Platform monitor đọc Nodes: ClusterRoleBinding chỉ đọc Node.
- Controller tạo/sửa cluster-scoped resource: ClusterRoleBinding ghi quyền rất nhạy cảm, cần hardening và review riêng.

Không cấp quyền toàn cụm cho một application Pod chỉ vì chạy ở namespace `kube-system`; namespace đó **không tự làm principal có quyền cluster-admin**.

### 17.4. Rủi ro của wildcard và wildcard subresource

```yaml
# Anti-pattern: không áp dụng
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

Rule rất rộng, còn có thể mở rộng tương lai khi CRD/API mới được cài. Không dùng để chữa một lỗi `Forbidden` nhất thời.

Ngay cả `resources: ["pods/*"]` hoặc `pods/exec` nếu được quyền cũng có rủi ro lớn hơn `get pods`. Dùng tên subresource chính xác, chỉ những verb mà nghiệp vụ thực cần.

### 17.5. Audit và phát hiện sai phạm vi

Một hệ kiểm tra an toàn nên cảnh báo:

- ClusterRoleBinding mới cho `system:serviceaccounts`, `system:authenticated` hoặc `cluster-admin`.
- RoleBindings trỏ ClusterRole có quyền rộng `edit/admin` cho app SA không thuộc owner.
- Bổ sung `secrets`, `pods/exec`, `serviceaccounts/token`, `roles/clusterroles` hoặc wildcard verbs.
- Thay đổi aggregated ClusterRole khiến các RoleBinding đang dùng có rights mới.
- Quyền mới vượt namespace mà workload thực cần.
- Bất thường audit API gọi `list secrets`, `get nodes` hoặc `list pods -A` từ SA ứng dụng.

Audit RBAC phải đi cùng inventory SA, Pod template, admission, token rotation và NetworkPolicy. RBAC không tự chặn một ứng dụng gọi dịch vụ HTTP bên ngoài.

## 18. Cleanup lab và tình huống tự đánh giá

### 18.1. Cleanup theo ownership

Trước khi xóa tài nguyên:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pods,serviceaccounts,configmaps,roles,rolebindings
kubectl --context=kind-lab-k8s -n rbac-scope-peer \
  get configmaps,pods,roles,rolebindings
kubectl --context=kind-lab-k8s get namespace rbac-scope-lab
kubectl --context=kind-lab-k8s get namespace rbac-scope-peer
```

**Chỉ khi cả hai namespace được tạo riêng cho bài, không có dữ liệu/workload của người khác và có quyền xóa**:

```bash
kubectl --context=kind-lab-k8s delete namespace rbac-scope-lab
kubectl --context=kind-lab-k8s delete namespace rbac-scope-peer
```

Xóa namespace sẽ yêu cầu xóa **mọi resource namespaced** bên trong, không chỉ các object bài tạo. Nếu bất kỳ namespace nào đã dùng chung, **không xóa namespace đó**; chỉ xóa resource đã xác minh owner bằng kế hoạch cụ thể. Không xóa ClusterRole `view`, ClusterRoleBindings, RBAC hệ thống hoặc SA `default`.

### 18.2. Bài tập 1 — Chọn loại Binding

Ứng dụng `payments/reader` cần `list pods` trong `payments`, nhưng không cần namespace khác. Nên dùng RoleBinding hay ClusterRoleBinding? Có thể tái sử dụng ClusterRole `view` không, và rủi ro quyền rộng hơn mục tiêu là gì?

### 18.3. Bài tập 2 — ClusterRole không tự là cluster-wide grant

Một ClusterRole có rule `list pods`. Team A tạo RoleBinding ở `search` tới ClusterRole đó. Team B nói SA sẽ đọc được mọi namespace. Hãy giải thích sai lầm bằng mô hình Role/Binding và một ví dụ API URL.

### 18.4. Bài tập 3 — Resource scope

Trong danh sách `pods`, `deployments.apps`, `persistentvolumes`, `persistentvolumeclaims`, `nodes`, `namespaces`, `storageclasses` và `roles`, hãy phân loại namespaced/cluster-scoped. Vì sao `kubectl get ns payments` cần quyền khác với `kubectl get pods -n payments`?

### 18.5. Bài tập 4 — `-n` khác `-A`

SA có `list pods` tại `payments` và `finance` qua hai RoleBindings. `kubectl get pods -n payments` và `-n finance` đều được. Có chắc `kubectl get pods -A` được không? Nêu sự khác biệt giữa một cluster-wide request và client tổng hợp từng namespace.

### 18.6. Bài tập 5 — Cross-namespace subject

Một SA `payments/reports-reader` được RoleBinding tại `finance` trỏ ClusterRole `view`. Quyền cấp áp vào namespace nào? Pod ở `payments` có cần đổi `serviceAccountName` sang `finance` không?

### 18.7. Bài tập 6 — Quyền đọc logs

Một Role có `get pods` nhưng `kubectl logs` trả 403. Cần subresource và verb nào? `pods/exec` có phải lựa chọn thay thế an toàn chỉ để đọc logs không?

### 18.8. Bài tập 7 — Quyền trên Secrets

Một application team muốn dùng built-in `edit` “để sửa deployment và xem logs”. Hãy phân tích nguy cơ quyền Secrets, Pod modification và token của ServiceAccounts. Thiết kế Role thay thế tối thiểu cho tác vụ họ thực sự cần.

### 18.9. Bài tập 8 — Nhầm User và ServiceAccount

`kubectl auth can-i get secrets -n payments` trả yes với kubeconfig của admin, nhưng Pod `payments/api` nhận 403. Vì sao không mâu thuẫn? Cách dùng impersonation có những yêu cầu/góc khuất về groups nào?

### 18.10. Bài tập 9 — RoleBinding tới ClusterRole có rule Nodes

Một ClusterRole có `list pods` và `list nodes`. RoleBinding tại `apps` trỏ đến nó. Với một SA chỉ có Binding đó, yêu cầu nào có thể được cho phép? Vì sao không thể dùng RoleBinding để cấp `list nodes`?

### 18.11. Bài tập 10 — Quản lý hai namespace

Một monitor chỉ cần `get/list pods` ở `payments` và `fraud`, không được đọc namespace khác. Đề xuất một ClusterRole tái sử dụng và hai RoleBindings thay vì ClusterRoleBinding. Làm sao kiểm tra negative test ở namespace thứ ba?

### 18.12. Bài tập 11 — Privilege escalation

Một developer có `create rolebindings` trong namespace nhưng không sở hữu `cluster-admin`. Họ cố bind ClusterRole `cluster-admin` cho SA của mình và bị từ chối. Giải thích cơ chế `bind/escalate` ở cấp khái niệm và rủi ro leo quyền gián tiếp qua `pods/exec`/Secrets.

### 18.13. Bài tập 12 — Quyền GET theo tên

Role có `resourceNames: ["lab-config"]` và `verbs: ["get"]`. Dự đoán quyền GET `lab-config`, GET `other-config`, LIST ConfigMaps, WATCH ConfigMaps và GET `lab-config` ở namespace khác. Những verb nào không được suy từ `get`?

### 18.14. Bài tập 13 — Audit RoleBindings rộng

Một ClusterRoleBinding trỏ `system:serviceaccounts`, role có `get/list secrets`. Phân tích chủ thể bị ảnh hưởng, dữ liệu có nguy cơ, cách inventory quyền và kế hoạch thu hẹp an toàn không làm gián đoạn controllers hợp lệ.

### 18.15. Bài tập 14 — Thiết kế runbook sản xuất

Ứng dụng `inventory` báo `Forbidden` khi `list pods -A` sau khi team chỉ cấp RoleBinding tới `view` trong namespace `inventory`. Viết runbook với context, SA identity, API scope, Role/ClusterRole/Binding, nhu cầu thực, `auth can-i`, positive/negative tests, monitoring và rollback. Không tự đề xuất ClusterRoleBinding `cluster-admin`.

## 19. Tổng kết và tài liệu tham khảo

- **Role** là tập rule trong một namespace; **ClusterRole** là tập rule định nghĩa cấp cluster, có thể mô tả quyền namespaced/cluster-scoped/non-resource URL.
- **RoleBinding** cấp quyền cho namespaced resources **trong namespace của Binding**, dù `roleRef` là Role hay ClusterRole.
- **ClusterRoleBinding** cấp quyền theo ClusterRole trên phạm vi cluster, có thể bao gồm tất cả namespace và cluster-scoped resources.
- **Một ClusterRole không tự cấp quyền.** Phải có Binding đến chủ thể; loại Binding quyết định phạm vi grant.
- **`pods`, `configmaps`, `deployments`, `PVC` thường namespaced; `nodes`, `namespaces`, `PV`, `StorageClass` cluster-scoped.** Dùng API discovery để xác minh resource cụ thể.
- **`kubectl get pods -n A` không giống `kubectl get pods -A`.** RoleBinding ở A không tự cho list Pod toàn cụm.
- **`get` không tự suy ra `list/watch`; `pods/log`, `pods/exec`, `deployments/scale` là subresources** có thể cần verb riêng.
- **`view`/`edit`/`admin` là ClusterRoles có sẵn**, nhưng scope vẫn phụ thuộc Binding; `view` mặc định không đọc Secrets, `edit` thường rộng hơn nhu cầu ứng dụng.
- **RBAC là allow-only và cộng gộp**. Quyền bất ngờ có thể đến từ RoleBinding khác, ClusterRoleBinding theo SA/group hoặc quyền built-in.
- **`auth can-i` không có `--as` kiểm tra quyền của kubeconfig hiện tại**. Impersonation cần quyền riêng và phải xét group context; Pod test dùng token thật có giá trị bổ sung.
- **Không cấp cluster-admin để chữa một Forbidden**. Phân tích principal, verb, resource, namespace và grant cần thiết; xét privilege-escalation protections.
- **Vận hành an toàn:** namespace lab riêng, không sửa RBAC cấp cluster, kiểm chứng allow/deny đúng scope, thay đổi qua nguồn sự thật và cleanup theo ownership.

### Tài liệu chính thức

- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/)
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — Organizing Cluster Access Using kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/)
- [Kubernetes — API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)
- [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)
- [Kubernetes — Impersonation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#user-impersonation)
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)
