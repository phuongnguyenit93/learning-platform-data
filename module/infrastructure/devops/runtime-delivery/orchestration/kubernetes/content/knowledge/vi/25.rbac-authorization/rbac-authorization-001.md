# Role, ClusterRole, RoleBinding và ClusterRoleBinding

## 1. Vì sao cần phân biệt “định nghĩa quyền” với “cấp quyền”?

Một ứng dụng trong namespace `orders` cần gọi Kubernetes API để đọc danh sách Pod của chính nó. Người vận hành muốn cấp `get/list/watch pods`, nhưng **không** cho ứng dụng đọc Secret, sửa Deployment, chạy lệnh trong Pod hoặc nhìn thấy Pod ở namespace khác. Đây là bài toán **Role-Based Access Control (RBAC)**: kiểm soát ai được thực hiện thao tác nào đối với tài nguyên Kubernetes API, ở phạm vi nào.

Kubernetes có bốn resource RBAC cốt lõi, dễ bị nhầm vì tên gần giống:

1. **`Role`:** khai báo các quy tắc quyền, gắn với **một namespace**.
2. **`ClusterRole`:** khai báo các quy tắc quyền ở **phạm vi toàn cluster**; có thể được sử dụng cho resource cluster-scoped hoặc tái sử dụng cho resource namespaced.
3. **`RoleBinding`:** gắn một Role **hoặc ClusterRole** với user/group/ServiceAccount, nhưng đối với quyền trên tài nguyên namespaced thì **chỉ có hiệu lực trong namespace của RoleBinding**.
4. **`ClusterRoleBinding`:** gắn một **ClusterRole** với user/group/ServiceAccount ở phạm vi **toàn cluster** tương ứng với các rule được cấp.

**Phân biệt nền tảng:** `Role` và `ClusterRole` **mô tả quy tắc**; `RoleBinding` và `ClusterRoleBinding` **cấp quy tắc cho danh tính**. Chỉ tạo một Role mà chưa có binding không cấp quyền cho bất kỳ user nào. Chỉ tạo một binding tham chiếu sai Role cũng không tạo ra quyền như mong muốn.

Ví dụ dễ nhớ:

```text
Namespace: orders

ServiceAccount orders/pod-reader
             │ subject
             ▼
RoleBinding orders/read-pods
             │ roleRef
             ▼
Role orders/pods-read-only
             │ rules
             ▼
    get/list/watch core/pods
    CHỈ trong namespace orders
```

Bài học thuộc chương **Phân quyền RBAC** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu chung là nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích chính xác scope của bốn loại object và sự khác nhau giữa role definition và role assignment.
- Chọn `RoleBinding → Role`, `RoleBinding → ClusterRole` hoặc `ClusterRoleBinding → ClusterRole` tùy nhu cầu.
- Đọc `rules.apiGroups`, `resources`, `verbs`, `resourceNames`, `nonResourceURLs` và `subjects`.
- Phân biệt quyền `pods` với `pods/log`, `pods/exec` và `deployments/scale`.
- Phát hiện binding mở quyền chéo namespace/toàn cluster ngoài dự kiến, kể cả các binding qua group.
- Giải thích RBAC là mô hình **cộng dồn quyền cho phép**, không có quy tắc deny chuẩn để ghi đè allow.
- Thực hành lab trong hai namespace với ServiceAccount chỉ đọc Pod, sau đó tùy chọn thử ClusterRole/ClusterRoleBinding **trên cluster lab riêng được phê duyệt**.
- Kiểm tra quyền và xử lý 403 Forbidden mà không tự cấp cluster-admin hoặc làm lộ ServiceAccount token.

## 2. RBAC nằm ở đâu trong luồng API?

Một client, chẳng hạn `kubectl` hoặc ứng dụng trong Pod, gửi request HTTPS đến `kube-apiserver`. API server xác thực credential và xác định `username` cùng `groups`, rồi áp dụng authorization. RBAC là một authorizer phổ biến trong quá trình đó.

```mermaid
flowchart TD
    C["kubectl / Pod / controller"] --> A["kube-apiserver: authentication"]
    A --> I["UserInfo: username, groups, extras"]
    I --> Q{"Authorization"}
    R["Role hoặc ClusterRole: rules"] --> B["RoleBinding / ClusterRoleBinding"]
    B --> Q
    Q -->|"Không được cho phép"| D["403 Forbidden"]
    Q -->|"Được cho phép"| AD["Admission nếu operation áp dụng"]
    AD -->|"Object vi phạm policy"| REJ["Bị admission từ chối"]
    AD -->|"Hợp lệ"| API["API processing / persistence"]
    API --> K["Controller reconciliation"]
```

**Authentication không phải authorization.** ServiceAccount token hợp lệ giúp API server nhận biết danh tính workload, nhưng không tự cấp quyền đọc Secret. **Authorization cũng không phải admission:** có quyền tạo Pod chưa chắc được tạo Pod privileged trong namespace bị Pod Security Admission bảo vệ.

RBAC điều khiển **Kubernetes API requests**. Nó không tự kiểm soát mọi HTTP request của người dùng tới ứng dụng qua Service/Ingress/Gateway, không thay thế NetworkPolicy, TLS của ứng dụng hay cơ chế xác thực trong backend.

### 2.1. Những thành phần của một phép kiểm tra quyền

Khi client gọi API, authorizer có thể xét:

| Thuộc tính | Ví dụ | Tác dụng |
| --- | --- | --- |
| Danh tính | `system:serviceaccount:orders:pod-reader` | Chủ thể được xác thực |
| Groups | `system:serviceaccounts:orders` | Có thể nhận quyền thông qua binding cho group |
| Verb | `get`, `list`, `watch`, `create`, `patch`... | Hành động cần được cho phép |
| API group | `""` (core), `apps`, `batch` | Tránh nhầm Pod với Deployment |
| Resource | `pods`, `secrets`, `deployments` | Loại tài nguyên |
| Subresource | `pods/log`, `pods/exec`, `deployments/scale` | Cần rule phù hợp riêng |
| Namespace | `orders` | Scope khi resource namespaced |
| Resource name | `api-123` | Có thể dùng để giới hạn một số thao tác |
| Non-resource URL | `/healthz`, `/metrics` | Một nhóm quyền khác với Kubernetes resource |

Một RoleBinding cho `list pods` trong `orders` không trả lời “có quyền đọc Pod ở `payments` không?”; đó là một request khác vì **namespace là thuộc tính authorization**.

## 3. Bốn object và phạm vi tác động

### 3.1. Bảng phân biệt nhanh

| Resource | Bản thân object có namespace? | Chứa `rules`? | Chứa `subjects` và `roleRef`? | Phạm vi cấp quyền |
| --- | --- | --- | --- | --- |
| **Role** | **Có** | **Có** | Không | Tài nguyên namespaced trong namespace của Role |
| **ClusterRole** | **Không** | **Có** | Không | Định nghĩa dùng cho cluster-scoped resources, namespaced resources hoặc non-resource URLs |
| **RoleBinding** | **Có** | Không | **Có** | Quyền namespaced trong **namespace của binding** |
| **ClusterRoleBinding** | **Không** | Không | **Có** | Quyền ClusterRole được áp dụng trên **toàn cluster** theo các rule |

**Một ClusterRole không tự động cấp quyền toàn cluster.** Điều quyết định scope hiệu lực là **loại binding**. Ví dụ ClusterRole có rule đọc Pod được RoleBinding trong `orders` tham chiếu vẫn chỉ cấp quyền đọc Pod **trong `orders`**.

### 3.2. Ma trận các mối quan hệ hợp lệ

| Binding | `roleRef.kind` hợp lệ | Ý nghĩa |
| --- | --- | --- |
| RoleBinding `orders/read-local` | `Role` | Dùng Role thuộc chính namespace `orders` |
| RoleBinding `orders/read-shared` | `ClusterRole` | Dùng rules của ClusterRole nhưng cấp quyền cho resources namespaced **chỉ trong orders** |
| ClusterRoleBinding `read-global` | `ClusterRole` | Cấp rules của ClusterRole ở phạm vi toàn cluster |
| ClusterRoleBinding | `Role` | **Không hợp lệ** |

Không có cách dùng một `RoleBinding` ở namespace A để trỏ tới một **Role thuộc namespace B**. `roleRef` không có trường `namespace` để thực hiện việc đó. Nếu muốn tái sử dụng rules ở nhiều namespace, dùng một **ClusterRole**, rồi tạo **RoleBinding riêng** ở từng namespace cần cấp.

### 3.3. Sơ đồ ba cách cấp quyền

```mermaid
flowchart LR
    S1["SA orders/reader"] --> RB1["RoleBinding orders/rb1"]
    RB1 --> R1["Role orders/read-pods"]
    S2["SA orders/reader"] --> RB2["RoleBinding payments/rb2"]
    RB2 --> CR1["ClusterRole read-pods-template"]
    S3["SA orders/reader"] --> CRB["ClusterRoleBinding global"]
    CRB --> CR2["ClusterRole read-pods-template"]
    R1 --> O["Pods trong orders"]
    CR1 --> P["Pods trong payments"]
    CR2 --> ALL["Pods trong mọi namespace"]
```

Sơ đồ thể hiện **hiệu lực khi những resource đó tồn tại và authorizer áp dụng đúng**. Mỗi nhánh là một lựa chọn riêng; đây không phải khuyến nghị cấp cả ba binding cho một ServiceAccount thật.

## 4. Role: định nghĩa quyền giới hạn trong một namespace

Một `Role` luôn tồn tại trong một namespace. Ví dụ, ứng dụng trong `orders` chỉ cần xem Pod:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

Phân tích:

- `apiGroups: [""]` chọn **core API group** — nơi có Pod, Service, Secret, ConfigMap.
- `resources: ["pods"]` chỉ Pod, **không phải mọi loại workload**.
- `verbs: ["get", "list", "watch"]` cho đọc một Pod, liệt kê và theo dõi biến đổi.
- `metadata.namespace: orders` giới hạn scope object Role.
- Chưa có RoleBinding nên **chưa có subject nào nhận quyền** chỉ nhờ resource này.

### 4.1. Role có thể cho nhiều API group/resource

Ví dụ Role dành cho một automation vận hành được quan sát Deployment và Service trong một namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-read-only
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
```

Phân biệt `apiGroups: [""]` với `apiGroups: ["apps"]`. Không thêm `secrets` chỉ vì chúng cùng core API group: **API group không phải toàn bộ phạm vi tài nguyên được phép**.

### 4.2. Quyền log và exec không đi cùng quyền Pod

Ví dụ chỉ cho xem log:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

`pods/log` là **subresource** khác với `pods`. Nếu muốn `kubectl exec`, cần phân tích quyền trên `pods/exec` (thường verb `create` theo giao thức/client đang dùng) — đó là quyền nhạy cảm vì cho phép thực thi mã trong container. Không thêm `pods/exec` hay `verbs: ["*"]` cho người chỉ cần quan sát logs.

| Mục đích | Resource/subresource | Verb thường gặp |
| --- | --- | --- |
| `kubectl get pod NAME` | `pods` | `get` |
| `kubectl get pods` | `pods` | `list` |
| `kubectl get pods -w` | `pods` | `list`/`watch` tùy request |
| `kubectl logs POD` | `pods/log` | `get` |
| `kubectl exec POD -- ...` | `pods/exec` | Thường `create`; tùy client/protocol có khác biệt |
| `kubectl port-forward POD` | `pods/portforward` | Quyền subresource, thường `create` |
| `kubectl scale deployment NAME` | `deployments/scale` | `get`/`update` hoặc `patch` theo thao tác |
| `kubectl delete pod NAME` | `pods` | `delete` |

HTTP GET không luôn tương đương `get` trong RBAC: `GET` collection Pod được kiểm tra như `list`; `watch` là thao tác riêng. Đọc error message thực tế khi tool/client sử dụng subresource hoặc giao thức khác.

### 4.3. `resourceNames` giới hạn được gì?

Role có thể giới hạn một số hành động cho object được đặt tên:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get", "update", "patch"]
```

Rule này hữu ích cho controller chỉ cần đọc/sửa **ConfigMap `app-settings`**. Nhưng có các giới hạn quan trọng:

- `resourceNames` **không thể bảo đảm hạn chế hành vi `create` theo tên**, vì request tạo resource thông thường chưa có resource name như một thuộc tính authorization để so.
- Với `list`/`watch` khi có `resourceNames`, client phải sử dụng **field selector `metadata.name` phù hợp** để authorization có thể kiểm tra tên; `kubectl get configmaps` không có field selector không được mặc nhiên cho phép.
- `resourceNames` không biến tài nguyên thành immutable và không thay thế admission validation.
- Với resources tên động như Pod sinh từ Deployment, dùng `resourceNames` cứng có thể không thực tế.

Ví dụ yêu cầu đọc ConfigMap cụ thể:

```bash
kubectl --context LAB_CONTEXT -n orders get configmap app-settings
```

Không viết một Role `resourceNames: ["*"]` rồi nghĩ đây là giới hạn tên; wildcard có ý nghĩa khác và phải tránh khi chưa cần.

## 5. ClusterRole: bộ quy tắc có phạm vi toàn cluster, nhưng không tự cấp quyền

`ClusterRole` là object **cluster-scoped**, vì vậy `metadata` của nó **không có namespace**. Nó có ba nhóm mục đích phổ biến:

1. Cấp quyền với **resource cluster-scoped** như `nodes`, `namespaces`, `persistentvolumes` hoặc `clusterroles` khi được ClusterRoleBinding gắn.
2. Định nghĩa quyền đối với **resource namespaced** như `pods`, có thể được cấp tại **một namespace** bằng RoleBinding hoặc **mọi namespace** bằng ClusterRoleBinding.
3. Định nghĩa quyền **non-resource URLs** như `/healthz` hoặc `/metrics` theo RBAC khi được binding thích hợp ở scope cluster.

### 5.1. ClusterRole đọc Pod dùng lại được

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: workload-pod-reader
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

Đây là một **định nghĩa rules**, chưa có chủ thể được cấp quyền. Nó có thể được sử dụng theo hai cách:

```text
ClusterRole workload-pod-reader
        ├── RoleBinding trong namespace orders
        │      → chỉ get/list/watch Pod của orders
        ├── RoleBinding trong namespace payments
        │      → chỉ get/list/watch Pod của payments
        └── ClusterRoleBinding
               → get/list/watch Pod ở mọi namespace
```

**Không tạo ClusterRoleBinding chỉ vì một service cần cùng quyền trong hai namespace.** Hai RoleBinding giới hạn theo namespace có blast radius nhỏ hơn.

### 5.2. ClusterRole dành cho resource cluster-scoped

Ví dụ chỉ đọc tên namespace cụ thể:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: inspect-lab-namespace
rules:
  - apiGroups: [""]
    resources: ["namespaces"]
    resourceNames: ["rbac-a-lab"]
    verbs: ["get"]
```

`namespaces` là resource cluster-scoped, nên **RoleBinding ở namespace không cấp được quyền đọc Namespace object** từ ClusterRole này theo cách scope namespaced. Để cấp quyền thực sự cho hành động `get namespace/rbac-a-lab`, cần **ClusterRoleBinding** phù hợp, hoặc một cơ chế authorization khác của tổ chức.

Vì namespace metadata đôi khi tiết lộ thông tin kiến trúc/tenant, chỉ cấp quyền get đúng tên cần thiết; **không mặc định cấp `list namespaces` toàn cluster cho mọi workload**.

### 5.3. Non-resource URLs

Một ClusterRole cũng có thể chứa:

```yaml
rules:
  - nonResourceURLs: ["/healthz"]
    verbs: ["get"]
```

Đoạn này **chỉ là trích đoạn rules**, không phải manifest độc lập. Đây là quyền đối với URL không gắn với Kubernetes resource, khác `resources: ["pods"]`. Quyền non-resource URLs có ý nghĩa ở cấp cluster; **RoleBinding namespace không phải cách cấp quyền này**. Cluster/API server có thể có những quyền discovery/health mặc định khác, cần kiểm tra bằng authorizer thực tế.

### 5.4. ClusterRole aggregation

Kubernetes hỗ trợ **ClusterRole aggregation** bằng `aggregationRule`: controller có thể hợp nhất rules từ những ClusterRole có label khớp selector vào một aggregated ClusterRole. Một số vai trò người dùng mặc định như `admin`, `edit`, `view` được mở rộng bằng cơ chế aggregation trong hệ thống thông thường.

Ví dụ về mặt cấu trúc:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: illustrative-aggregated-observer
aggregationRule:
  clusterRoleSelectors:
    - matchLabels:
        rbac.example.test/aggregate-to-observer: "true"
rules: []
```

Đây là **mẫu minh họa, không apply vào cluster thật**. Aggregation controller quản lý rules của aggregated role. **Không gắn nhãn `rbac.authorization.k8s.io/aggregate-to-edit/view/admin` tùy tiện** vào một ClusterRole có quyền nhạy cảm: điều đó có thể làm quyền mặc định của nhiều subject tăng ngoài dự kiến.

### 5.5. Các ClusterRole mặc định và auto-reconciliation

Kubernetes thường tạo một số ClusterRole/ClusterRoleBinding mặc định, ví dụ cho discovery hoặc system controllers, và có cơ chế tự bổ sung/reconcile quyền mặc định trong một số trường hợp. Các ClusterRole có tiền tố `system:` thường phục vụ control plane.

**Không sửa/xóa những role/binding hệ thống** để chạy lab hoặc “làm gọn” RBAC. Những thay đổi đó có thể phá scheduler, kubelet, controller hoặc API discovery; một số quyền còn được tự reconcile khi kube-apiserver khởi động. Với quyền mặc định như `view`/`edit`, cần đọc rõ rules thực tế ở phiên bản cluster trước khi bind — chúng có thể rộng hơn nhu cầu workload.

## 6. RoleBinding: cấp Role hoặc ClusterRole trong một namespace

### 6.1. Bind Role cho ServiceAccount cùng namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-binding
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

Đọc từng phần:

- `metadata.namespace: orders`: **nơi quyền namespaced được cấp**.
- `subjects[]`: người hoặc workload nhận quyền. ServiceAccount định danh bằng **name và namespace**.
- `roleRef.kind: Role` và `roleRef.name: pod-observer`: Role ở **cùng namespace orders**.
- `roleRef.apiGroup: rbac.authorization.k8s.io`: API group của RBAC role reference.

Ví dụ RoleBinding không tự tạo ServiceAccount `pod-reader` hoặc Role `pod-observer` nếu chúng chưa tồn tại. Cần tạo/kiểm tra các resource liên quan theo đúng quyền, namespace và lifecycle.

### 6.2. Bind ClusterRole trong namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: shared-reader-for-payments
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: workload-pod-reader
```

Đây là pattern hợp lệ: **RoleBinding ở `payments`** tham chiếu **ClusterRole cluster-scoped**, đồng thời subject là **ServiceAccount nằm ở `orders`**. Hiệu lực của các quyền namespaced trong ClusterRole **chỉ trong namespace payments**.

Điều này không khiến ServiceAccount chuyển namespace hoặc tự động có quyền tạo Pod mới. Nó chỉ cho phép các API request mà rules của ClusterRole và scope của RoleBinding đáp ứng.

### 6.3. Subject có thể là User, Group, ServiceAccount

Ví dụ RoleBinding với user/group do hệ thống xác thực bên ngoài cung cấp:

```yaml
subjects:
  - kind: User
    name: alice@example.test
    apiGroup: rbac.authorization.k8s.io
  - kind: Group
    name: team-observers
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: pod-reader
    namespace: orders
```

Đây chỉ là **đoạn `subjects` minh họa**. Các tên user/group phải **khớp chính xác identity mà kube-apiserver nhận từ authenticator**, không nhất thiết trùng alias trong kubeconfig. Kubernetes không có một resource `User` chuẩn để tạo user tương tự ServiceAccount.

Đối với subject ServiceAccount, `apiGroup` có thể bỏ trống/không khai báo theo API; đối với User/Group, dùng `rbac.authorization.k8s.io`. Sai `kind`, namespace hoặc group name có thể làm binding tồn tại nhưng **không tác dụng lên danh tính mong muốn**.

### 6.4. `roleRef` bất biến sau khi tạo binding

Một điểm vận hành quan trọng: `roleRef` của RoleBinding/ClusterRoleBinding **không được đổi trực tiếp** sau khi tạo. Nếu binding ban đầu trỏ `Role/pod-observer` rồi muốn chuyển sang `ClusterRole/workload-pod-reader`, API thường từ chối cập nhật trường này.

Cần review và **xóa/tạo lại đúng binding** theo change control nếu thực sự muốn thay roleRef; cách làm này có thể gây khoảng gián đoạn quyền. `subjects` có thể được sửa theo quyền RBAC phù hợp, nhưng một lần thay đổi subjects cũng có thể cấp/thu hồi quyền cho danh tính khác. Không thử cách thay roleRef trên RBAC production khi chưa có kế hoạch.

## 7. ClusterRoleBinding: quyền trên phạm vi cluster và nguy cơ blast radius

`ClusterRoleBinding` là resource cluster-scoped. Nó tham chiếu **ClusterRole** và cấp quyền theo các rules của ClusterRole ở **mọi namespace phù hợp**, cũng như đối với cluster-scoped resources hoặc non-resource URLs được rule bao phủ.

Ví dụ:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: all-namespaces-pod-reader
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: workload-pod-reader
```

**KHÔNG apply ví dụ này trong môi trường nhiều namespace hoặc production chỉ để học.** Nếu ClusterRole `workload-pod-reader` cho `get/list/watch pods`, ClusterRoleBinding này cấp cho ServiceAccount `orders/pod-reader` khả năng quan sát Pod **trong mọi namespace**, có thể tiết lộ workload metadata/topology và thông tin nhạy cảm trong Pod spec.

### 7.1. Cùng ClusterRole, hai binding có thể khác quyền đến mức nào?

| Cấu hình | Request `list pods` ở `orders` | Ở `payments` | Ở namespace mới khác |
| --- | --- | --- | --- |
| RoleBinding tại `orders` → ClusterRole pod reader | **Cho phép** | Không do binding này | Không do binding này |
| Hai RoleBinding tại `orders` và `payments` → cùng ClusterRole | **Cho phép** | **Cho phép** | Không do hai binding này |
| ClusterRoleBinding → cùng ClusterRole | **Cho phép** | **Cho phép** | **Cho phép** |

Các dòng giả định **không có binding/authorizer khác** cấp thêm quyền và subject/roleRef đều hợp lệ. Bảng minh họa hiệu lực của **những binding đang xét**, không phải bảo đảm kết quả cho toàn bộ cluster.

### 7.2. Khi nào cần ClusterRoleBinding?

Chỉ cân nhắc khi một thành phần có nhu cầu xác thực hợp lý về **quyền cluster-wide**, ví dụ:

- Một controller quan sát resource namespaced ở **mọi namespace**, nhưng vẫn nên giới hạn verb/resource.
- Một thành phần cần đọc resource **cluster-scoped** như `nodes` hoặc tên các Namespace cụ thể.
- Cơ chế API discovery/health hay operator hạ tầng có quyền non-resource URL theo cấu hình được duyệt.

Phải có owner, giới hạn verbs/resources, audit, quy trình rotation credential, review định kỳ và khả năng thu hồi. **Tránh bind nhóm rộng** như `system:authenticated` hoặc `system:serviceaccounts` tới một ClusterRole có quyền nhạy cảm.

### 7.3. Không nhầm ClusterRoleBinding với quyền admin Kubernetes

ClusterRoleBinding không luôn là cluster-admin. **Mức quyền thật** là tập rules của ClusterRole được tham chiếu. Một ClusterRoleBinding chỉ cấp `get namespaces` cho hai resourceNames lab là **hẹp hơn rất nhiều** so với ClusterRoleBinding trỏ `cluster-admin`.

Ngược lại, một RoleBinding trong một namespace trỏ ClusterRole `edit` cũng có thể rất mạnh trong namespace đó. **Scope và rules phải được kiểm tra cùng nhau**, không suy độ nguy hiểm chỉ từ tên loại resource.

## 8. RBAC rules: allow-only, cộng dồn, wildcard, subresource và đặc quyền

### 8.1. RBAC không có quy tắc deny để ghi đè allow

Kubernetes RBAC tiêu chuẩn là **tập allow rules**. Nếu một ServiceAccount nhận quyền `get pods` từ binding A và `list secrets` từ binding B, binding C với Role rỗng hoặc chỉ đọc ConfigMap **không thu hồi** được quyền `list secrets`.

Mô hình đơn giản:

\[
\text{Quyền hiệu dụng từ RBAC}
=\bigcup_{\text{binding phù hợp}}\text{rules của role được tham chiếu}.
\]

Kết quả authorization toàn cluster còn có thể chịu tác động của các authorizer khác nếu được cấu hình. Đừng giả định một policy RBAC deny tồn tại chỉ vì `kubectl auth can-i` trả `no`.

### 8.2. Wildcard là bề mặt tấn công mở rộng

So sánh:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

với:

```yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

Mẫu thứ hai mở rộng rất lớn, bao gồm các tài nguyên/subresources mà nhóm thiết kế có thể chưa liệt kê hoặc những loại tài nguyên mới xuất hiện sau khi cài CRD. **Không dùng wildcard để sửa một lỗi 403 cụ thể**. Hãy đọc chính xác `verb`, `apiGroup` và `resource` bị thiếu rồi cấp đúng nhu cầu.

### 8.3. Quyền đối với Secret và workload là những quyền nhạy cảm

`get/list/watch secrets` cho phép truy cập dữ liệu Secret có thể chứa credential. Base64 trong `Secret.data` **không phải mã hóa bảo mật**.

Ngoài ra, quyền **tạo/sửa Pod hoặc Deployment** có thể cho phép một người chạy process dùng ServiceAccount hoặc mount Secret trong cùng namespace, dẫn tới truy cập gián tiếp dữ liệu. Vì vậy rà soát một chủ thể không có `get secrets` là **chưa đủ** để kết luận nó không thể đạt được quyền đọc dữ liệu nhạy cảm bằng đường khác.

Quyền `pods/exec`, `pods/attach`, `pods/portforward` cũng cần được xét riêng vì chúng có thể cho truy cập process/network đang vận hành.

### 8.4. `bind`, `escalate` và phòng chống tự nâng quyền

Kubernetes RBAC có các kiểm tra nhằm hạn chế **privilege escalation** qua việc tạo/sửa Role hoặc binding:

- Khi tạo/sửa Role/ClusterRole có rules vượt quyền mình đang sở hữu, người thao tác thường bị chặn trừ khi đáp ứng điều kiện và có quyền `escalate` thích hợp.
- Khi tạo binding tới một role mà mình không được phép cấp, thường cần đáp ứng kiểm tra quyền hiện có hoặc có quyền `bind` trên role đó.

Những verb **`bind`, `escalate`** rất nhạy cảm; chúng **không phải** quyền debug thông thường. Một người có `create rolebindings` **không tự động được phép bind `cluster-admin` cho chính mình**. Ngược lại, đã có `bind` quá rộng thì có thể tạo đường nâng quyền nghiêm trọng.

Vì vậy hãy cấp quyền quản lý RBAC có phân vai, quản trị thay đổi qua GitOps/review và không tạo RoleBinding tùy ý tới role quyền cao khi chỉ cần đọc Pod.

### 8.5. `impersonate` cũng là quyền đặc biệt

`kubectl --as=USER` hoặc `--as-group=GROUP` gửi yêu cầu **impersonation** đến API server. Danh tính hiện tại phải được **cho phép impersonate** subject/group đó. Không tự tạo quyền `impersonate users/groups/serviceaccounts` rộng cho lab.

`kubectl auth can-i --as=...` có thể hữu ích cho quản trị viên đã được cấp impersonation, nhưng **không phải cách kiểm tra quyền ServiceAccount không cần credential** cho người dùng bình thường. Lab phía dưới dùng **Pod thật** chạy dưới ServiceAccount cần kiểm tra.

### 8.6. Những quyền dễ thiếu khi troubleshooting

| Mục đích | Resource và API group | Lưu ý |
| --- | --- | --- |
| Xem Pod | Core `pods` | `get`/`list` |
| Xem logs | Core `pods/log` | `get` riêng |
| Chạy exec | Core `pods/exec` | Thường `create`, rất nhạy cảm |
| Xem Events | Core `events` hoặc group `events.k8s.io` | Cần kiểm tra phiên bản/API group thực |
| Quan sát Deployment | `apps/deployments` | Không thuộc core group |
| Scale Deployment | `apps/deployments/scale` | Subresource riêng |
| Đọc Secret | Core `secrets` | Cần review data exposure |
| Xem Node | Core `nodes` | Cluster-scoped, nên cấp qua ClusterRoleBinding phù hợp |
| Xem ConfigMap | Core `configmaps` | `resourceNames` có thể giới hạn get |
| Truy cập CRD | Group riêng của custom resource | Role rules phải ghi đúng API group/plural resource |

Chỉ dùng quyền đủ phục vụ thao tác nghiệp vụ. **Không có lý do mặc định cấp `*` khi chỉ một subresource bị từ chối**.

## 9. Cách lựa chọn bốn resource cho từng tình huống

### 9.1. Ma trận quyết định

| Nhu cầu | Định nghĩa rules | Cách cấp | Lý do |
| --- | --- | --- | --- |
| Pod của app chỉ đọc Pod trong `orders` | Role ở `orders` | RoleBinding ở `orders` | Hẹp nhất theo namespace |
| Nhiều team có bộ quyền read-only giống nhau, mỗi team namespace riêng | ClusterRole chung | RoleBinding **mỗi namespace** | Tái sử dụng rules, không mở toàn cluster |
| ServiceAccount A cần đọc Pod ở namespace B | Role ở B hoặc ClusterRole chung | RoleBinding ở **B**, subject SA ở **A** | Namespace của binding quyết định scope |
| Controller thực sự cần list Pods ở **mọi namespace** | ClusterRole | ClusterRoleBinding | Đây là quyền cross-namespace rộng; cần review |
| Component cần `get nodes` | ClusterRole | ClusterRoleBinding | `nodes` là cluster-scoped |
| Người dùng cần đọc log của một namespace | Role hoặc ClusterRole | RoleBinding namespace đó | Cấp `pods/log` cụ thể, không cấp exec |
| Team muốn “deny” một người đã được bind role rộng | Không tạo Role deny | **Thu hồi/sửa binding cho phép đang có** | RBAC không hỗ trợ deny ưu tiên |
| Tự động tạo Pod bị PSA từ chối | Không giải quyết bằng RBAC | Sửa Pod/admission policy phù hợp | Authorization và admission khác nhau |

### 9.2. Một binding có thể cấp quyền cho nhiều subjects

Ví dụ RoleBinding:

```yaml
subjects:
  - kind: Group
    name: team-orders-observers
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: pod-reader
    namespace: orders
```

Cả group và ServiceAccount có thể nhận **cùng tập rules** qua binding đó. Nếu một subject không còn cần quyền, cần chỉnh/xóa đúng binding và kiểm tra **những binding khác cũng có thể cấp quyền tương tự**.

### 9.3. Vì sao nhóm mặc định cần được quản trị?

Một ServiceAccount thường thuộc các nhóm dạng `system:serviceaccounts` và `system:serviceaccounts:<namespace>`; một người đã xác thực thường thuộc `system:authenticated` theo cơ chế thông dụng. Binding ClusterRole quyền rộng vào những nhóm này có thể **cấp quyền cho rất nhiều workload/người dùng** chứ không chỉ một service.

Đối với shared cluster, ưu tiên binding subject cụ thể, namespace hẹp, namespaced RoleBinding và kiểm tra audit. Hãy đọc các binding có sẵn trước khi cho rằng một ServiceAccount mới chắc chắn chưa có quyền nào.

## 10. Lab phần A: Role + RoleBinding trong namespace cô lập

### 10.1. Mục tiêu và giới hạn an toàn

Chúng ta tạo **hai namespace**: `rbac-a-lab` và `rbac-b-lab`. Một ServiceAccount `rbac-a-lab/pod-reader` được cấp `get/list/watch pods` **chỉ trong A**. Một Pod Python dùng projected ServiceAccount token gửi API requests qua HTTPS **xác minh CA** và chỉ ghi **HTTP status**, không ghi token hoặc response body.

**Bộ câu hỏi kiểm chứng ban đầu:**

| Yêu cầu của Pod `pod-reader` | Kết quả kỳ vọng |
| --- | --- |
| `list pods` trong `rbac-a-lab` | **200** |
| `list pods` trong `rbac-b-lab` | **403** |
| `list secrets` trong `rbac-a-lab` | **403** |
| `get namespace/rbac-a-lab` | **403** |
| `list namespaces` toàn cluster | **403** |

Các kết quả 403 kỳ vọng giả định **không có binding/authorizer khác** cấp quyền rộng cho ServiceAccount mới. Nếu gặp 200 bất ngờ, không in response body; phải điều tra binding mặc định/chính sách cluster trước khi coi lab PASS.

**Chỉ thực hiện trên cluster lab được phép.** Namespace `rbac-a-lab` và `rbac-b-lab` phải được tạo riêng; nếu đã có của người khác, chọn tên mới và thay nhất quán trong manifest, URL và lệnh. Không chạy lab này trên môi trường production hoặc dùng ServiceAccount production.

### 10.2. Preflight

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace rbac-a-lab
kubectl --context LAB_CONTEXT get namespace rbac-b-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
```

`LAB_CONTEXT` là placeholder phải thay bằng context thật. `NotFound` từ hai lệnh get namespace là bình thường nếu chúng chưa tồn tại.

Quyền tối thiểu của người vận hành lab thường bao gồm tạo namespace và ServiceAccount, Role, RoleBinding, Pod tại scope lab. Các lệnh `auth can-i` sau khi namespace được tạo giúp kiểm tra quyền này. **Không cấp cluster-admin chỉ để kiểm tra phép phân quyền**, hoặc chỉnh ClusterRole/ClusterRoleBinding hệ thống.

### 10.3. Manifest tối thiểu nhưng kiểm thử thật

Lưu thành `rbac-basic-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: rbac-a-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Namespace
metadata:
  name: rbac-b-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-reader
  namespace: rbac-a-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: local-pod-reader
  namespace: rbac-a-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: grant-local-pod-reader
  namespace: rbac-a-lab
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: rbac-a-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: local-pod-reader
---
apiVersion: v1
kind: Pod
metadata:
  name: rbac-api-probe
  namespace: rbac-a-lab
  labels:
    app: rbac-api-probe
spec:
  serviceAccountName: pod-reader
  automountServiceAccountToken: true
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: python:3.12-alpine
      command: ["python", "-u", "-c"]
      args:
        - |
          import ssl
          import time
          from pathlib import Path
          from urllib import request, error

          api = "https://kubernetes.default.svc"
          root = Path("/var/run/secrets/kubernetes.io/serviceaccount")
          ctx = ssl.create_default_context(cafile=str(root / "ca.crt"))
          paths = [
              ("pods-A", "/api/v1/namespaces/rbac-a-lab/pods"),
              ("pods-B", "/api/v1/namespaces/rbac-b-lab/pods"),
              ("secrets-A", "/api/v1/namespaces/rbac-a-lab/secrets"),
              ("namespace-A", "/api/v1/namespaces/rbac-a-lab"),
              ("namespaces-list", "/api/v1/namespaces"),
          ]
          while True:
              token = (root / "token").read_text(encoding="utf-8").strip()
              for label, path in paths:
                  req = request.Request(
                      api + path,
                      headers={"Authorization": "Bearer " + token},
                      method="GET",
                  )
                  try:
                      with request.urlopen(req, context=ctx, timeout=5) as resp:
                          print(label + ": HTTP " + str(resp.status), flush=True)
                  except error.HTTPError as exc:
                      print(label + ": HTTP " + str(exc.code), flush=True)
                  except Exception as exc:
                      print(label + ": transport/TLS " +
                            type(exc).__name__, flush=True)
              print("---", flush=True)
              time.sleep(20)
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 150m
          memory: 160Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Thiết kế bảo mật của lab:**

- ServiceAccount mặc định không automount token; **chỉ Pod probe** bật automount vì cần gọi Kubernetes API.
- Token được đọc lại từ projected volume mỗi vòng để phù hợp với cơ chế rotation; **không được in**, không có Secret body nào được đọc ra logs.
- `ssl.create_default_context(cafile=...)` kiểm tra certificate API server, không bỏ TLS verification.
- Pod chạy non-root, drop capabilities, `seccompProfile: RuntimeDefault` và root filesystem chỉ đọc. Có CPU/memory request/limit nhỏ, không tạo NodePort/LoadBalancer/Ingress.
- Python chỉ thực hiện HTTP GET và **không ghi hoặc hiển thị response body**, kể cả khi một request được phép ngoài ý muốn.
- Nếu cluster có NetworkPolicy chặn egress đến `kubernetes.default.svc`/DNS, sẽ có lỗi transport thay vì 403; phải xác minh đường mạng, không tự nới RBAC để sửa lỗi mạng.

### 10.4. Apply và quan sát

```bash
kubectl --context LAB_CONTEXT apply -f rbac-basic-lab.yaml
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  get serviceaccounts,roles,rolebindings,pods
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  describe role local-pod-reader
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  describe rolebinding grant-local-pod-reader
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  wait --for=condition=Ready pod/rbac-api-probe --timeout=180s
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  logs pod/rbac-api-probe -c probe --tail=30
```

Kỳ vọng một chu kỳ log:

```text
pods-A: HTTP 200
pods-B: HTTP 403
secrets-A: HTTP 403
namespace-A: HTTP 403
namespaces-list: HTTP 403
---
```

**Giải thích:** RoleBinding ở A cấp cho ServiceAccount quyền `list pods` trong A, nên API trả 200. Dù Pod probe đang chạy ở A, việc gửi request sang B vẫn là **một phép phân quyền khác** và bị từ chối nếu chưa có binding ở B.

Nếu Pod trả 403 khi gọi `pods-A`, kiểm tra token/RoleBinding/subject và các authorizer. Nếu Pod trả 200 khi gọi `secrets-A`, **dừng và điều tra** vì quyền đọc Secret nằm ngoài thiết kế. Không sử dụng response body cho mục đích test.

## 11. Lab phần B: dùng ClusterRole qua RoleBinding mà không mở toàn cluster

Phần này **tùy chọn**, chỉ chạy trên **cluster thử nghiệm riêng mà bạn được phép tạo ClusterRole**, không trên cluster dùng chung. Nó minh họa trường hợp một ClusterRole có rules chung, còn **RoleBinding đặt scope**.

### 11.1. Manifest bổ sung

Lưu thành `rbac-reuse-clusterrole-lab.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: rbac-lab-shared-pod-reader
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: rbac-lab-b-pod-reader
  namespace: rbac-b-lab
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: rbac-a-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: rbac-lab-shared-pod-reader
```

Khi đã xác minh quyền tạo ClusterRole chỉ trên cluster lab riêng:

```bash
kubectl --context LAB_CONTEXT apply -f rbac-reuse-clusterrole-lab.yaml
kubectl --context LAB_CONTEXT get clusterrole rbac-lab-shared-pod-reader -o yaml
kubectl --context LAB_CONTEXT -n rbac-b-lab \
  describe rolebinding rbac-lab-b-pod-reader
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  logs pod/rbac-api-probe -c probe --tail=30
```

Kỳ vọng sau khi vòng Python probe tiếp theo chạy:

| Request | Trước RoleBinding ở B | Sau RoleBinding ở B |
| --- | --- | --- |
| `pods-A` | 200 | **200** |
| `pods-B` | 403 | **200** |
| `secrets-A` | 403 | **403** |
| `namespace-A` | 403 | **403** |
| `namespaces-list` | 403 | **403** |

Điểm quan trọng: **ClusterRole là cluster-scoped nhưng RoleBinding chỉ cấp quyền Pod ở B**. Không cần ClusterRoleBinding để cho một ServiceAccount đọc Pod ở **hai namespace cụ thể**: có thể có RoleBinding tại từng namespace.

Nếu namespace B có admission policy riêng, đọc API Pod collection thường vẫn là phép authorization, không tự bypass admission hoặc NetworkPolicy.

### 11.2. Vì sao không nên “thử nhanh” bằng ClusterRoleBinding?

Nếu thay RoleBinding B bằng một ClusterRoleBinding trỏ `rbac-lab-shared-pod-reader`, ServiceAccount A có thể được `list pods` **ở toàn cluster**, không chỉ B. Trên cluster nhiều tenant, hành động này có thể tiết lộ metadata ở namespace không liên quan. **Không dùng kiểu cấp quyền rộng làm cách nhanh nhất để sửa 403**.

## 12. Lab phần C: ClusterRoleBinding hẹp cho resource cluster-scoped

Chỉ chạy phần này khi bạn đang ở **cluster lab riêng, bỏ đi được**, có quyền tạo/xóa ClusterRole và ClusterRoleBinding, và người quản trị cho phép thử quyền cluster-scoped. Không áp dụng manifest này trên cluster production hoặc cluster được chia sẻ.

### 12.1. Manifest giới hạn `get` đúng hai Namespace

Lưu thành `rbac-clusterrolebinding-lab.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: rbac-lab-namespaces-get
rules:
  - apiGroups: [""]
    resources: ["namespaces"]
    resourceNames: ["rbac-a-lab", "rbac-b-lab"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: rbac-lab-namespaces-get-binding
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: rbac-a-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: rbac-lab-namespaces-get
```

**Giới hạn của manifest:**

- ClusterRole có `resourceNames` đúng hai Namespace thuộc lab và chỉ verb `get`.
- ClusterRoleBinding cho **một ServiceAccount cụ thể**, không bind nhóm toàn cluster.
- Vì `namespaces` là cluster-scoped resource, cấp quyền này qua ClusterRoleBinding là phù hợp.
- Không có `list namespaces`, không có `get secrets`, không có quyền tạo/sửa Namespace.

Áp dụng **chỉ trong cluster lab riêng**:

```bash
kubectl --context LAB_CONTEXT apply -f rbac-clusterrolebinding-lab.yaml
kubectl --context LAB_CONTEXT get clusterrole rbac-lab-namespaces-get -o yaml
kubectl --context LAB_CONTEXT get clusterrolebinding \
  rbac-lab-namespaces-get-binding -o yaml
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  logs pod/rbac-api-probe -c probe --tail=30
```

Kỳ vọng sau chu kỳ probe tiếp theo:

```text
pods-A: HTTP 200
pods-B: HTTP 200
secrets-A: HTTP 403
namespace-A: HTTP 200
namespaces-list: HTTP 403
```

Kết quả `namespace-A=200` chứng minh ClusterRoleBinding cho phép `get` tên cụ thể. `namespaces-list=403` chứng minh **`get` không thay `list`**, và `resourceNames` không ngầm cấp khả năng liệt kê tất cả namespace. Nếu bạn bỏ qua phần B, `pods-B` sẽ vẫn 403; điều đó không liên quan tới ClusterRoleBinding của phần C.

**Không dùng `kubectl --as` để giả lập** ServiceAccount khi thiếu quyền impersonate. Kết quả từ Pod probe thực sự mang ServiceAccount cho thấy hiệu lực sau khi token được xác thực, RBAC được đánh giá và các authorizer khác không cấp ngoài dự kiến.

### 12.2. Bảng tổng hợp ba phase

| API request từ SA A | Phase A: RoleBinding A | Phase B: thêm RoleBinding B → ClusterRole | Phase C: thêm ClusterRoleBinding hẹp |
| --- | --- | --- | --- |
| `list pods` A | 200 | 200 | 200 |
| `list pods` B | 403 | 200 | 200 |
| `list secrets` A | 403 | 403 | 403 |
| `get namespace` A | 403 | 403 | 200 |
| `list namespaces` | 403 | 403 | 403 |

Kết quả giả định lab không có binding khác và API server triển khai RBAC/ServiceAccount theo các cấu hình phổ biến; do các policy của cluster có thể khác, **test thực tế phải được đối chiếu với binding hiện có**.

## 13. Cleanup có kiểm soát

### 13.1. Thu hồi quyền cluster-scoped **trước**

Nếu đã thực hiện phần C, **chỉ trên cluster lab riêng và chỉ nếu resource đúng do bạn tạo**:

```bash
kubectl --context LAB_CONTEXT get clusterrolebinding \
  rbac-lab-namespaces-get-binding -o yaml
kubectl --context LAB_CONTEXT delete clusterrolebinding \
  rbac-lab-namespaces-get-binding
kubectl --context LAB_CONTEXT delete clusterrole rbac-lab-namespaces-get
```

Nếu đã thực hiện phần B:

```bash
kubectl --context LAB_CONTEXT -n rbac-b-lab \
  delete rolebinding rbac-lab-b-pod-reader
kubectl --context LAB_CONTEXT delete clusterrole rbac-lab-shared-pod-reader
```

**Không xóa role/clusterrole có tên gần giống** hoặc resource không do lab tạo; xác minh rõ tên, owner/change record và scope. Xóa một ClusterRole có thể ảnh hưởng các RoleBinding/ClusterRoleBinding khác đang tham chiếu nó; trong lab riêng, hãy chắc chắn nó không được tái sử dụng bởi workload khác.

### 13.2. Xóa namespace và resource namespaced

Chỉ xóa hai namespace `rbac-a-lab` và `rbac-b-lab` nếu **chúng được tạo riêng cho bài học và không chứa resource của người khác**:

```bash
kubectl --context LAB_CONTEXT get namespaces rbac-a-lab rbac-b-lab
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  get serviceaccounts,roles,rolebindings,pods
kubectl --context LAB_CONTEXT -n rbac-b-lab \
  get serviceaccounts,roles,rolebindings,pods
kubectl --context LAB_CONTEXT delete namespaces \
  rbac-a-lab rbac-b-lab --wait=false
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/rbac-a-lab --timeout=180s
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/rbac-b-lab --timeout=180s
```

Nếu namespace dùng chung, **không xóa Namespace**. Chỉ xóa Pod `rbac-api-probe`, RoleBinding `grant-local-pod-reader`, Role `local-pod-reader` và ServiceAccount `pod-reader` của lab, cùng những RoleBinding bạn đã tự tạo ở B, sau khi xác minh.

### 13.3. Xác minh không còn quyền ngoài ý muốn

Nếu từng tạo ClusterRoleBinding, kiểm tra nó đã bị xóa:

```bash
kubectl --context LAB_CONTEXT get clusterrolebinding \
  rbac-lab-namespaces-get-binding
kubectl --context LAB_CONTEXT get clusterrole rbac-lab-namespaces-get
```

`NotFound` là kết quả bình thường sau cleanup. **Không tự xóa ClusterRoleBinding hệ thống** hoặc một binding do người khác quản lý để “cải thiện bảo mật” khi chưa được phê duyệt; đó là một thay đổi khác cần owner và change control riêng.

## 14. Runbook: phân tích lỗi 403 và quyền bất ngờ

### 14.1. Đọc đúng resource, verb và namespace

Ví dụ lỗi:

```text
Error from server (Forbidden): pods is forbidden:
User "system:serviceaccount:orders:pod-reader"
cannot list resource "pods" in API group "" in the namespace "payments"
```

Thông tin tối thiểu cần ghi:

- **Danh tính**: `system:serviceaccount:orders:pod-reader`.
- **Verb**: `list`.
- **API group/resource**: core `pods`.
- **Namespace của request**: `payments`.
- **Scope cần cấp nếu nghiệp vụ hợp lệ**: RoleBinding trong `payments` tới Role ở payments hoặc ClusterRole phù hợp.

**Không sửa RoleBinding ở `orders` rồi mong nó cấp quyền trong `payments`**. Và không chuyển thẳng sang ClusterRoleBinding nếu chỉ cần quyền một namespace khác.

### 14.2. Các lệnh kiểm tra ít tác động

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  get roles,rolebindings
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  describe rolebinding LAB_ROLEBINDING
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  describe role LAB_ROLE
kubectl --context LAB_CONTEXT get clusterroles
kubectl --context LAB_CONTEXT get clusterrolebindings
kubectl --context LAB_CONTEXT auth can-i list pods -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i get pods/log -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i list secrets -n LAB_NAMESPACE
```

**Chú ý:** các lệnh `auth can-i` kiểm tra credential **trong kubeconfig hiện tại**, không tự động kiểm tra quyền của ServiceAccount mà bạn đang debug. Để đánh giá SA, có thể dùng workload thực hoặc cơ chế impersonation **khi đã được ủy quyền**. Đừng tạo bearer token dài hạn hoặc in token ra ticket để kiểm tra.

Khi kiểm tra một quyền bất ngờ, liệt kê những RoleBinding/ClusterRoleBinding liên quan tới **user, group hoặc ServiceAccount** chứ không chỉ binding có tên tương tự workload. Subject có thể nhận quyền qua group mặc định hoặc custom group.

### 14.3. Chẩn đoán theo lớp

| Triệu chứng | Nguyên nhân khả dĩ | Bước tiếp theo |
| --- | --- | --- |
| `401 Unauthorized` / token invalid | Authentication, token expiry/audience/issuer hoặc TLS | Xem kubeconfig/ServiceAccount token projection, không nới RBAC |
| `403 cannot list pods` | Chưa có binding phù hợp verb/namespace/resource | Đọc exact error, Role/Binding và nhóm của subject |
| `403 get pods/log` nhưng `get pods` được | Thiếu subresource `pods/log` | Cấp đúng `get pods/log` nếu nghiệp vụ cần |
| Binding hiện diện nhưng quyền vẫn 403 | Subject namespace sai, roleRef sai, verb/API group sai, binding nằm namespace khác | Đối chiếu bốn cấu phần và UserInfo |
| `kubectl auth can-i` trả yes nhưng Pod bị 403 | Đang kiểm tra credential **khác** hoặc scope khác | So kubeconfig vs Pod ServiceAccount và namespace |
| SA mới đọc được Secret dù Role chỉ có pods | Binding khác qua SA/group hoặc authorizer khác | Audit và kiểm tra mọi role bindings hiệu lực; không in Secret |
| `create rolebinding` bị cấm dù có verb create | Escalation check/`bind` policy hoặc authz khác | Kiểm tra quyền grant role, không cấp `bind` rộng |
| `update clusterrole` bị từ chối | Đang cố cấp rules vượt quyền; `escalate` checks | Review quy trình phân quyền, không tự nâng quyền |
| `kubectl --as` bị 403 | Thiếu quyền impersonate | Không cấp impersonate chỉ để debug |
| Pod tạo được nhưng PSA từ chối privileged | Admission, không phải RBAC | Sửa Pod spec và policy đúng quy trình |
| Đọc Pod được nhưng app HTTP 503 | Data plane/Service/Pod Ready, không phải Kubernetes API RBAC | Kiểm tra EndpointSlice, readiness, networking |
| ClusterRoleBinding được xóa nhưng quyền vẫn có | Có binding khác/authorizer khác hoặc cache/propagation | Liệt kê binding và kiểm tra audit, đợi hội tụ |

### 14.4. Đừng chẩn đoán chỉ bằng tên resource

Một `ClusterRole` tên `read-only` vẫn có thể chứa `get secrets` hoặc `create pods/exec`. Một Role tên `admin` có thể chỉ có `get configmaps`. **Tên không phải bằng chứng quyền** — chỉ có `rules` và hiệu lực của binding mới xác định quyền.

Kiểm tra:

```bash
kubectl --context LAB_CONTEXT get clusterrole LAB_CLUSTERROLE -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  get rolebinding LAB_ROLEBINDING -o yaml
```

Không dán toàn bộ output từ cluster production chứa namespace/subject nhạy cảm vào nguồn công khai. Giới hạn thông tin ở mức cần thiết cho ticket được kiểm soát.

## 15. Thiết kế RBAC theo nguyên tắc quyền tối thiểu

### 15.1. Bắt đầu từ hành động nghiệp vụ

Thay vì bắt đầu bằng “service này cần quyền admin”, hãy liệt kê những API request mà nó thực sự gửi:

```text
Workload: pod-status-observer
Identity: ServiceAccount monitoring/pod-observer
Needed:
  - list/watch core/pods trong namespace orders
  - get core/pods một số trường hợp
Not needed:
  - get/list secrets
  - create pods/exec
  - patch deployments
  - create rolebindings
  - access mọi namespace
```

Sau đó chọn:

1. `Role` nếu quyền chỉ dành riêng một namespace.
2. `ClusterRole` nếu cần tái sử dụng rules hoặc làm việc với cluster-scoped resource.
3. `RoleBinding` cho từng namespace được phép.
4. Chỉ dùng `ClusterRoleBinding` khi thật sự cần quyền toàn cluster hoặc quyền cluster-scoped.

### 15.2. Tách quyền đọc, vận hành và quản trị

Ví dụ mô hình phân vai:

- **Observer:** `get/list/watch` Pod, Deployment, Service và Events; không Secret/exec theo mặc định.
- **Deployer:** tạo/sửa Deployment/Service/ConfigMap trong namespace được sở hữu; vẫn cần review Secret, ServiceAccount và quyền Pod.
- **Troubleshooter:** có thể cần `pods/log` và `pods/exec` cho scope hẹp; cần audit và thời hạn cấp quyền.
- **RBAC administrator:** thay Role/Binding theo change control; `bind/escalate/impersonate` phải được quản trị đặc biệt.
- **Cluster platform controller:** chỉ có ClusterRoleBinding cho resource/verb thật sự cần hoạt động ở cấp cluster.

Các vai trò trên là **mô hình tổ chức**, không phải tên Kubernetes Role mặc định mà cluster nào cũng có.

### 15.3. ServiceAccount token và tác động khi bị đánh cắp

Một ServiceAccount thường biểu diễn danh tính workload với username dạng `system:serviceaccount:<namespace>:<name>`. Token bị lộ sẽ cho người nắm token sử dụng quyền hiệu dụng của ServiceAccount trong giới hạn credential và các kiểm soát liên quan.

Giảm rủi ro bằng:

- Dùng ServiceAccount riêng cho mỗi workload/nhóm nghiệp vụ khi phù hợp.
- Đặt `automountServiceAccountToken: false` nếu Pod không cần Kubernetes API.
- Dùng projected/bound token có thời hạn/audience thích hợp; không lưu token tĩnh trong Git.
- Tránh ClusterRoleBinding và wildcard không cần thiết.
- Kiểm soát quyền tạo/sửa Pod, việc chọn `serviceAccountName` và khả năng mount Secret.
- Dùng admission, Pod Security, NetworkPolicy, audit và bảo vệ dữ liệu như những lớp bổ sung.

**RBAC không thể thay thế xác thực của ứng dụng** hoặc bảo đảm một Pod đã chạy bên dưới không bị khai thác. Nó giới hạn những gì một credential có thể yêu cầu từ Kubernetes API.

### 15.4. GitOps, review và rollback

Quản lý Role/Binding dưới dạng YAML được version-control:

1. Review thay đổi `rules`, `subjects`, `roleRef` và namespace/cluster scope.
2. Dùng tên resource rõ nghĩa, owner và mô tả mục đích cấp quyền.
3. Kiểm tra RBAC bằng positive và negative tests ở môi trường lab/staging.
4. Theo dõi audit: ai đã tạo/sửa binding, subject nào được cấp, có grant ngoài dự kiến không?
5. Hạn chế roleRef changes vì field bất biến; có phương án xóa/tạo lại với thời gian gián đoạn được chấp nhận.
6. Khi thu hồi quyền, tìm **mọi binding** đang cấp quyền đó; không chỉ xóa một Role “ít quyền”.
7. Cảnh giác khi cluster cập nhật CRDs và aggregated ClusterRoles: quyền có thể mở rộng theo resources/rules mới nếu dùng wildcard hoặc aggregation.

### 15.5. RBAC không thay thế admission và data-plane policies

| Câu hỏi an toàn | Cơ chế chính |
| --- | --- |
| User/ServiceAccount có được `list secrets`? | Authentication + Kubernetes API authorization (RBAC/authorizer) |
| Pod được phép chạy privileged không? | Pod Security Admission/validating policies/webhooks |
| Pod A có thể kết nối Pod B qua TCP/8080? | NetworkPolicy và CNI dataplane nếu hỗ trợ |
| User HTTP có được thanh toán đơn hàng? | Authentication/authorization của ứng dụng hoặc API gateway |
| Secret có được mã hóa khi lưu ở etcd? | Encryption at rest và secret management |
| Ai đã cấp ClusterRoleBinding? | Kubernetes audit và quy trình quản trị thay đổi |

Lỗi 403 ở Kubernetes API là một câu hỏi khác với HTTP 403 của ứng dụng. Đừng thay RoleBinding để “chữa” một `403` do JWT/authorization của API gateway trả.

## 16. Câu hỏi tự kiểm tra và tổng kết

1. **`Role` có phạm vi nào?** Namespaced; rules áp dụng cho quyền namespaced trong namespace của Role khi được binding phù hợp cấp.
2. **`ClusterRole` có nghĩa ai cũng có quyền toàn cluster chưa?** Chưa. Nó chỉ định nghĩa rules; cần binding cấp cho subject.
3. **`RoleBinding` trỏ được những loại role nào?** `Role` hoặc `ClusterRole`.
4. **`ClusterRoleBinding` trỏ `Role` được không?** Không; chỉ trỏ `ClusterRole`.
5. **RoleBinding ở namespace B bind ClusterRole đọc Pod sẽ cấp quyền ở đâu?** Đối với Pod namespaced, chỉ ở B.
6. **RoleBinding ở B có thể có subject ServiceAccount nằm namespace A không?** Có; subject ghi đúng namespace/name.
7. **RoleBinding ở A có thể trỏ Role nằm namespace B không?** Không; `Role` được tham chiếu phải cùng namespace với RoleBinding.
8. **Muốn đọc Pod ở hai namespace cụ thể, có nhất thiết cần ClusterRoleBinding không?** Không; dùng RoleBinding ở từng namespace, có thể tái sử dụng một ClusterRole.
9. **Muốn `get nodes` (cluster-scoped), thường dùng binding nào?** ClusterRoleBinding tới ClusterRole có rule phù hợp.
10. **Khi nào ClusterRoleBinding dễ gây over-permission?** Khi nó cấp quyền namespaced rộng cho mọi namespace hoặc bind group lớn/role wildcard.
11. **Một Role chưa được RoleBinding tham chiếu có tự cấp quyền không?** Không.
12. **`apiGroups: [""]` là gì?** Core API group, ví dụ Pods, Services, ConfigMaps, Secrets.
13. **`pods` và `pods/log` có cùng permission không?** Không; subresource cần rule riêng.
14. **`kubectl exec` được `get pods` cho phép luôn không?** Không; `pods/exec` khác `pods`.
15. **`verbs: ["*"]` có phù hợp mặc định với observer không?** Không; mở rộng quyền quá mức.
16. **Có thể tạo Role “deny secrets” để ghi đè một binding `list secrets` cũ không?** Không; Kubernetes RBAC tiêu chuẩn chỉ có allow và quyền cộng dồn.
17. **`resourceNames` giới hạn `list`/`watch` như thế nào?** Cần request có field selector `metadata.name` phù hợp, không mặc định cho list toàn collection.
18. **`resourceNames` có dùng để giới hạn tên được tạo bởi verb `create` an toàn không?** Không; cần admission/policy phù hợp.
19. **`roleRef` của một RoleBinding có thể patch từ Role sang ClusterRole không?** Không; field này bất biến, cần xóa/tạo lại theo kế hoạch.
20. **Tại sao subject kiểu ServiceAccount phải có namespace?** Vì ServiceAccount là danh tính namespaced; tên trùng nhau giữa namespace là các danh tính khác nhau.
21. **Nếu Pod của SA A đọc Pods ở A được nhưng B bị 403 thì RoleBinding A lỗi không?** Không; đây là scope đúng. Cần RoleBinding B nếu nghiệp vụ thực yêu cầu.
22. **Một SA có Role đọc Pod mà vẫn đọc Secret được: cần điều tra gì?** Binding khác qua user/group/SA hoặc authorizer khác, không in Secret body.
23. **Có `create rolebindings` là có thể tự bind `cluster-admin` không?** Không mặc định; RBAC có kiểm tra chống escalation, quyền `bind` là đặc biệt.
24. **Verb `escalate` và `impersonate` có nên cấp rộng để debug không?** Không; đều có thể tạo nguy cơ đặc quyền lớn.
25. **`ClusterRole` aggregation có thể làm quyền thay đổi thế nào?** Aggregation controller tổng hợp rules từ các ClusterRoles có label phù hợp; gắn nhãn sai có thể mở rộng quyền ngoài ý muốn.
26. **Trong lab phần C, ClusterRoleBinding `get namespaces` hai tên có cấp `list namespaces` không?** Không; verb `get` và `resourceNames` hẹp không đồng nghĩa `list`.
27. **`kubectl auth can-i` kiểm tra quyền của danh tính nào?** Thường credential kubeconfig hiện tại; không tự kiểm tra ServiceAccount khác nếu không có impersonation hợp lệ.
28. **Có RBAC cho phép tạo Pod, PodSecurity chặn privileged: sửa lớp nào?** Admission/Pod spec, không cấp thêm RBAC.
29. **Tại sao không cấp quyền `get/list secrets` rộng cho controller chỉ cần ConfigMap?** Secret chứa credential nhạy cảm, nguyên tắc least privilege.
30. **Làm sao chứng minh một binding là an toàn?** Xem rules/scope/subjects, rà soát các binding khác, test cả requests được phép và bị từ chối, kiểm tra audit.

### Checklist trước khi merge một thay đổi RBAC

| Câu hỏi | Tiêu chí cần xác minh |
| --- | --- |
| **Workload/user nào cần quyền?** | Username/group/ServiceAccount thật đã được xác thực, namespace chính xác |
| **Chính xác verb nào?** | `get`, `list`, `watch`, `create`, `patch`, `update`... được phân biệt |
| **API group/resource/subresource nào?** | Không nhầm `pods` với `pods/log`/`pods/exec`, hoặc core với `apps` |
| **Role hay ClusterRole?** | Role nếu local; ClusterRole nếu cần tái sử dụng, cluster-scoped hoặc non-resource |
| **RoleBinding hay ClusterRoleBinding?** | Ưu tiên RoleBinding khi chỉ cần một số namespace |
| **Subject và roleRef đúng không?** | `kind`, `name`, `namespace`, API group, roleRef target tồn tại |
| **Có quyền wildcard hoặc nhạy cảm?** | `secrets`, `pods/exec`, `bind`, `escalate`, `impersonate`, `*` được review |
| **Có binding khác cấp quyền không?** | Rà soát RoleBinding/ClusterRoleBinding theo SA/user/groups |
| **Có namespace/tenant khác bị ảnh hưởng?** | Kiểm tra blast radius của ClusterRoleBinding và aggregate roles |
| **Có test negative?** | `list secrets`/`pods-B` bị từ chối khi đúng ý định, không đọc response body |
| **Có đổi bất biến `roleRef` không?** | Kế hoạch delete/recreate/rollback thay vì patch field cấm |
| **Có audit/source-of-truth?** | GitOps review, owner/change ticket, audit và phương án thu hồi |

### Ghi nhớ

- **`Role` và `ClusterRole` định nghĩa quyền; `RoleBinding` và `ClusterRoleBinding` cấp quyền cho danh tính.**
- **RoleBinding quyết định scope namespace** của quyền namespaced ngay cả khi tham chiếu ClusterRole; **ClusterRoleBinding mở hiệu lực theo rules ra toàn cluster**.
- **ClusterRole có thể được RoleBinding dùng lại**, vì vậy không cần ClusterRoleBinding chỉ để đọc Pod ở hai namespace.
- **Subject ServiceAccount có namespace riêng, độc lập namespace của binding**; hai giá trị này cần được đọc chính xác.
- **RBAC là allow-only và cộng dồn**; muốn thu hồi phải xử lý binding/rules đang cho phép, không thể viết Role deny.
- **Subresources và verbs có ý nghĩa**: `pods/log`, `pods/exec`, `deployments/scale` không tự theo quyền đọc/sửa resource cha.
- **`resourceNames`, `roleRef`, `bind`, `escalate` và `impersonate` có những giới hạn/rủi ro đặc biệt** cần được hiểu trước khi cấp.
- **Quyền API không đồng nghĩa quyền mạng hoặc admission**; áp dụng least privilege, audit và bảo vệ ServiceAccount token.
- **Chỉ dùng ClusterRoleBinding trong lab riêng có quyền rõ ràng**; không sửa role/binding hệ thống hoặc cấp cluster-admin để thử nhanh một bài học.

Khi thiết kế RBAC cho Kubernetes, hãy bắt đầu bằng ba câu hỏi: **“Ai là subject?”, “Cần verb/resource nào?”, “Quyền phải có hiệu lực ở namespace nào?”**. Từ đó chọn đúng **Role/ClusterRole để định nghĩa** và **RoleBinding/ClusterRoleBinding để cấp**, rồi kiểm chứng bằng cả thao tác được phép và thao tác phải bị từ chối. Cách làm này giữ ranh giới phân quyền rõ ràng, giảm blast radius và giúp triển khai, giám sát, khắc phục sự cố workload an toàn.
