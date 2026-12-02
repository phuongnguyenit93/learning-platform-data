# Thiết kế quyền tối thiểu và tránh wildcard rộng

Một nhóm vận hành Kubernetes muốn cấp cho ứng dụng quyền đọc trạng thái Pod để hiển thị dashboard. Để “tránh thiếu quyền khi triển khai”, kỹ sư tạo một `ClusterRole` với `apiGroups: ["*"]`, `resources: ["*"]` và `verbs: ["*"]`, rồi bind vào ServiceAccount của dashboard. Dashboard chạy được, nhưng ServiceAccount đó có thể có quyền đọc Secret, thay đổi workload, tác động các CRD và những tài nguyên mới được thêm vào cluster. Một yêu cầu rất hẹp — đọc thông tin Pod — đã bị biến thành quyền rộng gần như quản trị.

**Role-Based Access Control (RBAC)** trong Kubernetes là cơ chế **authorization** quyết định một danh tính đã được xác thực có được thực hiện một **verb** trên một **resource/subresource**, trong một **scope** nhất định hay không. RBAC của Kubernetes về cơ bản dựa trên **các rule cho phép được cộng dồn**; nó không có rule `deny` tường minh để thu hẹp một quyền đã được một Binding khác cấp.

Vì thế thiết kế **least privilege** không chỉ là viết một YAML với ít dòng. Cần biết **caller thực**, thao tác API thực, namespace và target resource, các RoleBindings/ClusterRoleBindings khác, đường leo thang quyền gián tiếp và cách permissions có thể tăng lên khi cluster cài thêm API/CRDs.

Bài thuộc chương **Phân quyền RBAC** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Module hướng tới khả năng triển khai và vận hành Kubernetes từ Pod, Deployment, Service tới networking, lưu trữ, scheduling, RBAC và autoscaling theo **trạng thái mong muốn**, kiểm soát thay đổi và khắc phục sự cố an toàn. Chủ đề trực tiếp ở đây là **“Thiết kế quyền tối thiểu và tránh wildcard rộng”**.

**Sau bài học, bạn có thể:**

1. Giải thích RBAC nằm ở đâu sau authentication và trước admission trong xử lý yêu cầu API.
2. Phân biệt `Role`, `ClusterRole`, `RoleBinding` và `ClusterRoleBinding`, kể cả ClusterRole được bind tại một namespace.
3. Đọc chính xác `apiGroups`, `resources`, subresources, `verbs`, `resourceNames` và `nonResourceURLs`.
4. Hiểu vì sao wildcard `"*"` gây rủi ro cho **cả API mới được bổ sung sau này**, không chỉ các resource hiện tại.
5. Phân loại các quyền nhạy cảm như `secrets`, `pods/exec`, `pods/ephemeralcontainers`, `serviceaccounts/token`, workload creation, `bind`, `escalate`, `impersonate` và ClusterRoleBindings.
6. Thiết kế ServiceAccount quyền hẹp, tách danh tính theo workload và tự động mount token chỉ khi thật sự cần.
7. Dùng `kubectl auth whoami`, `kubectl auth can-i`, SelfSubjectAccessReview và RBAC object inspection một cách an toàn.
8. Viết một bộ quyền mẫu phục vụ chỉ đọc Pod/Pod logs trong một namespace, không vô tình cấp quyền xem Secret hoặc chỉnh Deployment.
9. Thực hành trong namespace riêng, kiểm tra positive/negative access nếu được cấp quyền impersonation hợp lệ và cleanup có kiểm soát.
10. Đưa RBAC vào code review/GitOps, audit, vòng đời cấp quyền tạm thời và đánh giá permission drift.

> **Nguyên tắc chính:** **Quyền phải xuất phát từ nhu cầu API đã xác minh, giới hạn resource/verb/scope/identity và được kiểm thử cả trường hợp phải bị từ chối.** Không dùng wildcard để sửa lỗi thiếu quyền, không dùng ClusterRoleBinding thay RoleBinding chỉ vì “dễ chạy”.

## 1. Authentication, authorization và admission là ba việc khác nhau

~~~mermaid
flowchart LR
    C["kubectl / Pod / Controller"] --> TLS["HTTPS + xác minh API server"]
    TLS --> AN["Authentication: user, groups, ServiceAccount"]
    AN --> AZ["Authorization: RBAC và modes khác"]
    AZ --> AD["Admission: policy, mutation, validation"]
    AD --> OP["API operation / reconciliation"]
    AN -.->|"Sai token/cert"| E401["401 Unauthorized"]
    AZ -.->|"Thiếu quyền"| E403["403 Forbidden"]
    AD -.->|"Vi phạm admission"| DENY["Admission denied"]
~~~

Một request có token ServiceAccount hợp lệ có thể được API server nhận dạng:

~~~text
username: system:serviceaccount:team-a:pod-viewer
groups:
  - system:serviceaccounts
  - system:serviceaccounts:team-a
  - system:authenticated
~~~

**Authentication** trả lời “ai đang gọi?”. **Authorization** trả lời “danh tính này có được `get pods` trong namespace team-a không?”. Admission có thể từ chối tạo Pod do Pod Security Admission, quotas hoặc validating webhook **sau khi authorization cho phép**.

Ví dụ:

~~~text
401 Unauthorized:
  API server không xác thực thành công credential.

403 Forbidden:
  API server biết user nhưng không có quyền cần thiết.

Admission denied:
  User có thể có quyền create nhưng object không hợp lệ theo policy.
~~~

Kubernetes có thể cấu hình **nhiều authorization modes**, không chỉ RBAC (ví dụ Node authorizer hoặc webhook). RBAC là trọng tâm bài này; **một RoleBinding được viết đúng không loại bỏ** những giới hạn đến từ mode khác, admission hoặc cloud IAM.

### 1.1. RBAC cho phép, không có luật deny tường minh

Đối với phần RBAC, quyền của một identity là **hợp của các allow rules** mà các RoleBinding/ClusterRoleBinding áp dụng:

~~~text
Identity S
  ├─ RoleBinding A → get/list pods
  ├─ RoleBinding B → get pods/log
  └─ ClusterRoleBinding C → list deployments mọi namespace
       ↓
  Quyền thực tế gồm cả ba tập allow.
~~~

Không có thứ tự ưu tiên kiểu:

~~~text
Rule #1: deny secrets
Rule #2: allow *
=> deny secrets wins
~~~

Đây **không phải** mô hình RBAC Kubernetes. Nếu một Binding khác cấp quyền `get secrets`, tạo Role mới không cấp Secrets **không thu hồi quyền cũ**. Phải tìm và điều chỉnh đúng nguồn grant rộng, có thể là ClusterRoleBinding, group membership hay aggregated ClusterRole.

### 1.2. “Không có RBAC allow” chưa chắc là kết quả cuối của mọi cluster

Khi RBAC authorizer không cho phép, những authorization modes khác đã bật có thể có logic riêng tùy cấu hình/sequence; vì vậy khi audit cluster cần biết effective authorization chain. Trong nhiều cluster thông thường, RBAC missing permissions dẫn tới Forbidden; nhưng **không kết luận chỉ từ một Role** rằng caller chắc chắn thiếu mọi quyền.

## 2. Bốn RBAC API objects và phạm vi tác dụng

| Resource | Scope của object | Chứa rules hay references? | Công dụng |
| --- | --- | --- | --- |
| **Role** | Namespace | `rules[]` | Cấp quyền lên resources trong một namespace |
| **ClusterRole** | Cluster | `rules[]` hoặc aggregationRule | Quyền cho cluster-scoped resources, non-resource URLs hoặc dùng lại tại namespace |
| **RoleBinding** | Namespace | `subjects[]` + `roleRef` | Cấp Role hoặc ClusterRole **trong namespace của binding** |
| **ClusterRoleBinding** | Cluster | `subjects[]` + `roleRef` tới ClusterRole | Cấp quyền theo ClusterRole ở **phạm vi toàn cluster** phù hợp với resource scope |

### 2.1. Một Role cho xem Pods trong một namespace

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

Role này **chưa cấp quyền cho bất kỳ identity nào** cho tới khi có RoleBinding thích hợp. `apiGroups: [""]` nghĩa là **core API group**, nơi có `pods`, `services`, `secrets` và `configmaps`; không phải wildcard.

### 2.2. RoleBinding gắn quyền vào ServiceAccount

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-dashboard-read-pods
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: dashboard-reader
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
~~~

Ý nghĩa: ServiceAccount `dashboard-reader` ở namespace `team-a` được hưởng rules của Role `pod-observer` **tại namespace của RoleBinding là team-a**. RoleBinding **không tự tạo ServiceAccount**; đối tượng ServiceAccount cần được quản lý riêng.

### 2.3. Bind một ClusterRole vào namespace bằng RoleBinding

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: team-a-readonly
  namespace: team-a
subjects:
  - kind: Group
    name: idp:team-a-readers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: approved-pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Với **RoleBinding** trỏ ClusterRole, quyền **trên namespaced resources** của ClusterRole chỉ có hiệu lực trong **namespace team-a**. Đây là cơ chế tái sử dụng một template ClusterRole cho nhiều namespaces mà không cấp quyền toàn cluster.

Một RoleBinding **không biến quyền trên cluster-scoped resources** như `nodes` thành quyền “node trong namespace”, vì node không phải namespaced. Cũng không dùng RoleBinding để cấp non-resource URL access toàn cluster. Những quyền này thường cần ClusterRoleBinding và quy trình duyệt riêng.

### 2.4. ClusterRoleBinding có phạm vi rộng hơn nhiều

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: global-pod-observer
subjects:
  - kind: Group
    name: idp:platform-auditors
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: approved-pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Giả định ClusterRole chỉ cho `get/list/watch pods`, binding này cấp quyền **đọc Pods ở tất cả namespaces** cho group. Tính toàn cluster có thể cần cho platform observability nhưng **không mặc định thích hợp với dashboard của một nhóm**. Càng nhiều namespaces, thông tin người dùng/logs/workload topology có thể càng nhạy cảm.

### 2.5. Đọc scope theo resource, không theo tên object

Tên Role `read-only`, `developer` hoặc `monitoring` **không là security guarantee**. Một ClusterRole tên `read-only` vẫn có thể chứa `secrets` hoặc `pods/exec` nếu người viết thêm sai rule. Kiểm tra **`rules[]` của role được tham chiếu**, cả ClusterRole aggregation và những Bindings khác áp dụng cho identity.

## 3. Cấu trúc PolicyRule: apiGroups, resources, verbs, resourceNames

Một rule ví dụ:

~~~yaml
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
~~~

Nó cho đọc Deployment trong phạm vi Role/Binding; không cho sửa Deployment và cũng không cho đọc Secrets. Một permission là sự kết hợp của:

~~~text
identity + verb + API group + resource[/subresource]
         + scope (namespace / cluster) + resourceName (nếu có)
~~~

### 3.1. apiGroups: chuỗi rỗng khác dấu sao

| apiGroups | Áp dụng cho |
| --- | --- |
| `[""]` | Core group, ví dụ Pods, Services, Secrets, ConfigMaps |
| `["apps"]` | Deployments, StatefulSets, DaemonSets, ReplicaSets |
| `["batch"]` | Jobs, CronJobs |
| `["networking.k8s.io"]` | NetworkPolicies, Ingress, v.v. |
| `["rbac.authorization.k8s.io"]` | Roles, RoleBindings, ClusterRoles, ClusterRoleBindings |
| `["example.com"]` | Các CRDs thuộc API group `example.com` nếu được cài |
| `["*"]` | **Mọi API group**, bao gồm groups/CRDs thêm trong tương lai |

Nếu chỉ cần đọc Deployment, hãy khai báo `apiGroups: ["apps"]` thay vì `["*"]`. Sự phân biệt quan trọng: `[""]` không phải cách viết “trống nghĩa là tất cả”.

### 3.2. resources và subresources là những quyền riêng

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

`pods` và `pods/log` được kiểm riêng. Có quyền `get pods` **không tự mang nghĩa** có quyền đọc log. Đọc log có thể làm lộ credentials, dữ liệu khách hàng hoặc request body mà ứng dụng ghi ra, nên không tự cấp `pods/log` cho toàn bộ thành viên nhóm.

Một số subresources và tác động của chúng:

| Resource/subresource | Verb thường cần | Hệ quả |
| --- | --- | --- |
| `pods` | `get/list/watch` | Xem Pod spec, trạng thái và metadata |
| `pods/log` | `get` | Đọc application logs, có thể chứa dữ liệu nhạy cảm |
| `pods/exec` | Thường `create`; một số clients/transport còn có `get` | Thực thi lệnh bên trong container đang chạy |
| `pods/attach` | Theo client/protocol thường `create` hoặc `get` | Attach vào process/streams của container |
| `pods/portforward` | Tùy client/protocol | Mở kênh port-forward đến workload |
| `pods/ephemeralcontainers` | `update/patch` | Thêm ephemeral debug container vào Pod |
| `deployments/scale` | `get/update/patch` theo operation | Đọc/thay số replicas, ví dụ HPA |
| `deployments/status` | `get/update/patch` khi cần controller cập nhật status | Không đồng nghĩa quyền sửa toàn Deployment spec |
| `serviceaccounts/token` | `create` | Yêu cầu TokenRequest cho ServiceAccount; rất nhạy cảm |
| `certificatesigningrequests/approval` | Theo API và verb được sử dụng | Phê duyệt CSR, có thể ảnh hưởng cấp chứng chỉ |

**Verbs của kết nối streaming** có thể khác theo Kubernetes/client version và cơ chế transport (POST/GET, WebSocket/SPDY). Khi cấp quyền `pods/exec`, phải kiểm yêu cầu API thực và **không cấp cả `get/create pods/exec` một cách mặc định** nếu chỉ cần một đường sử dụng đã được kiểm chứng.

### 3.3. verbs là các thao tác cụ thể

RBAC verbs hay gặp:

~~~text
get, list, watch
create, update, patch, delete, deletecollection
~~~

`get` một object không đồng nghĩa `list` toàn namespace; `watch` có thể cung cấp luồng thay đổi liên tục. `patch` và `update` có thể sửa cấu hình hoặc mở đường đến các hành vi có đặc quyền. `deletecollection` có thể xóa nhiều đối tượng và đáng được review riêng.

`kubectl edit` thường dựa vào `get` rồi `update` hoặc `patch` tùy thao tác/client. `kubectl apply` có thể cần `get/create/patch` hoặc các verbs khác tùy chế độ; **lấy audit/API request thực làm căn cứ** thay vì cấp `verbs: ["*"]` để mọi lệnh của CLI đều chạy.

### 3.4. resourceNames có thể giới hạn object đã biết

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
~~~

Rule này chỉ cho `get` ConfigMap tên `app-settings`, không cho đọc tất cả ConfigMaps. `resourceNames` là công cụ hữu ích khi biết trước tên object và không muốn cấp khả năng liệt kê rộng.

Nhưng cần hiểu **giới hạn**:

- `create` thường **không thể giới hạn bằng resourceNames** theo ý định “chỉ tạo tên X”, vì authorization có thể xảy ra trước khi tên đối tượng được quyết định. `deletecollection` cũng không được ràng buộc bằng resourceNames.
- `list/watch` với `resourceNames` chỉ hợp lệ khi request có field selector phù hợp **`metadata.name`**. Nếu không, nó có thể bị từ chối; không kỳ vọng `kubectl get configmaps` list mọi object nhưng chỉ trả một object.
- `resourceNames` không phải cách lọc **labels**, không lọc contents của Secret/ConfigMap và không là row-level authorization.
- Một object có thể bị xóa/tạo lại cùng tên theo lifecycle; quyết định dựa trên tên không cố định UID của đối tượng suốt đời.

Ví dụ list tên cụ thể (nếu quyền và API operation phù hợp):

~~~bash
kubectl -n team-a get configmaps \
  --field-selector=metadata.name=app-settings
~~~

Không tự cấp `list` chỉ để `get` một ConfigMap. Nếu ứng dụng chỉ cần nội dung ConfigMap, cân nhắc mount ConfigMap theo cách phù hợp thay vì cho Pod quyền gọi Kubernetes API.

### 3.5. nonResourceURLs dành cho API endpoints không phải Kubernetes resources

Ví dụ một **ClusterRole** cho phép đọc health endpoint không phải resource:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: api-health-read
rules:
  - nonResourceURLs: ["/healthz"]
    verbs: ["get"]
~~~

Non-resource URLs như `/healthz`, `/livez`, `/readyz` thuộc phạm vi truy cập API endpoints; tùy phiên bản/cấu hình một số endpoints có thể đã được cho anonymous hoặc có chính sách khác. Không dùng wildcard `nonResourceURLs: ["*"]` chỉ để một lệnh kiểm tra health chạy được.

`nonResourceURLs` có hỗ trợ một số pattern với dấu `*` ở cuối path, nhưng nó không thay schema của resource rules; kiểm tra đường dẫn cụ thể và đặt trong ClusterRole khi cần, với ClusterRoleBinding được phê duyệt.

## 4. Wildcard: ngắn trong YAML nhưng rộng theo thời gian

Đây là **ví dụ cố ý nguy hiểm**, **không áp dụng**:

~~~yaml
# PHẢN VÍ DỤ — KHÔNG DÙNG TRÊN CLUSTER THẬT.
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
~~~

Nó có thể cấp toàn quyền trên nhiều API resources trong scope của Role/Binding, tùy những authorization constraints khác. Kể cả khi chỉ gắn qua RoleBinding vào một namespace, nó vẫn mở rộng đáng kể quyền lên tài nguyên namespaced trong namespace đó và các custom resources xuất hiện sau này.

### 4.1. Wildcard có ba trục độc lập

~~~yaml
# Chỉ một trục wildcard cũng cần được cân nhắc:
apiGroups: ["*"]             # tất cả API groups
resources: ["pods"]          # chỉ Pods (theo API group có resource này)
verbs: ["get", "list"]       # chỉ get/list
~~~

~~~yaml
apiGroups: [""]
resources: ["*"]            # mọi resource và các subresources khớp policy semantics
verbs: ["get"]
~~~

~~~yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["*"]                # bao gồm create/update/patch/delete...
~~~

**Rủi ro thay đổi theo tổ hợp**; wildcard trên API group không có nghĩa “cấp cluster-admin” ngay nếu resources/verbs hạn hẹp, nhưng nó làm ranh giới khó đọc và có thể mở quyền không chủ ý khi API mới có resource cùng tên. `resources: ["*"]` có thể bao gồm cả subresources; càng khó chứng minh không có đường leo thang.

### 4.2. CRD mới có thể tự nới quyền cũ

Ví dụ một ClusterRole của team ứng dụng khai báo:

~~~yaml
apiGroups: ["*"]
resources: ["*"]
verbs: ["get", "list", "watch"]
~~~

Hôm nay, team thấy chỉ đọc được các tài nguyên đã tồn tại. Sáu tháng sau, platform cài CRD `credentials.security.example.io` hoặc một CRD chứa connection strings, keys hoặc thông tin cấu hình nhạy cảm. Do wildcard, role có thể tự có quyền đọc resource **mới** mà không sửa YAML hoặc review thêm.

**Rủi ro quyền tăng theo thời gian** là lý do chính để tránh `"*"` ngay cả với verbs chỉ đọc. Kubernetes CRD objects không nhất thiết chứa Secret theo tên `secrets` nhưng vẫn có thể có dữ liệu nhạy cảm ở `spec` hoặc `status`.

### 4.3. Wildcard không phải cách tương thích phiên bản

“Không biết hôm sau có resource mới nào, cho `"*"` để khỏi sửa” là cách chuyển rủi ro từ triển khai sang bảo mật. Cách đúng:

1. Inventory API requests thực tế theo workload/test/audit.
2. Liệt kê chính xác apiGroups/resources/subresources/verbs.
3. Khi thêm feature hoặc nâng API version, review RBAC diff.
4. Dùng permission tests để phát hiện quyền mới chưa được duyệt.
5. Nếu buộc dùng wildcard cho một controller hệ thống có lý do chuyên biệt, ghi threat model, owner, scope, thời hạn và các guardrails bổ sung.

### 4.4. Đọc quyền có thể nhạy cảm

`get/list/watch` không mặc định vô hại:

- `get secrets` trả dữ liệu Secret qua Kubernetes API (data thường base64-encoded, không phải bí mật được mã hóa end-to-end cho caller).
- `get pods/log` có thể đọc bearer tokens, email hoặc kết quả truy vấn nhạy cảm nếu app log sai.
- `list pods` có thể tiết lộ image names, command-line arguments, environment variables không được đưa qua Secret, network endpoints và topology.
- `list customresources` có thể lộ thông tin infrastructure/passwords nếu CRD schema hoặc controller lưu sai.
- `watch` liên tục theo dõi các thay đổi metadata/config/data trong phạm vi được cấp.

Một vai trò `view` theo tên không đồng nghĩa được phép đọc mọi loại dữ liệu; hãy phân loại data exposure trước khi duyệt permissions.

## 5. RoleBinding không thay quyền cluster, ClusterRole không tự cấp quyền

Ba ví dụ cần phân biệt:

~~~text
Role [team-a] + RoleBinding [team-a]
  → grant resources trong team-a.

ClusterRole [cluster] + RoleBinding [team-a]
  → grant namespaced resources trong team-a.

ClusterRole [cluster] + ClusterRoleBinding [cluster]
  → grant cluster-wide (bao gồm mọi namespaces nếu resource là namespaced).
~~~

Nếu bạn dùng ClusterRole vì muốn **tái sử dụng rules** ở nhiều namespaces, **đừng mặc định cần ClusterRoleBinding**. Một ClusterRole có thể được bind bằng các RoleBindings riêng ở team-a, team-b, mỗi binding được review theo owner.

### 5.1. Tránh group rộng

Một RoleBinding:

~~~yaml
subjects:
  - kind: Group
    name: system:authenticated
    apiGroup: rbac.authorization.k8s.io
~~~

có thể ảnh hưởng **mọi caller đã được xác thực** (bao gồm người dùng/ServiceAccounts tùy scope). Chỉ dùng khi thực sự chấp nhận phạm vi ấy; không dùng `system:authenticated` để “tạm mở” mọi người xem dữ liệu nhóm.

Với IdP, phải kiểm group mapping thực tế, username/group prefixes, quyền thay đổi group membership và hoạt động offboarding. **Một Group trong RoleBinding không tự tạo user, group hoặc xác thực token**.

### 5.2. Subjects cross-namespace cần đọc kỹ

Một RoleBinding trong `team-a` có thể đặt subject là ServiceAccount `automation-runner` trong namespace `ops`. Khi ServiceAccount đó được xác thực, Binding có thể cấp quyền **trong team-a**:

~~~yaml
metadata:
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: automation-runner
    namespace: ops
roleRef:
  kind: Role
  name: pod-observer
  apiGroup: rbac.authorization.k8s.io
~~~

Điều này khác với việc phải di chuyển ServiceAccount vào team-a. **Scope của grant** đến từ namespace của RoleBinding; **identity của subject** đến từ namespace/name trong `subjects`. Một typo namespace ở đây có thể cấp quyền cho workload không dự kiến.

### 5.3. RoleRef không phải field thường xuyên sửa

`roleRef` của Binding là **immutable** theo Kubernetes API. Nếu cần đổi Role mà Binding trỏ đến, thường phải tạo Binding mới/xóa tạo lại theo quy trình có kiểm soát. Không sửa RoleBinding của production bằng lệnh patch ngẫu nhiên rồi kỳ vọng controller sẽ tự cập nhật `roleRef`.

## 6. Quyền nhạy cảm: không phải chỉ `verbs: ["*"]` mới nguy hiểm

Người thiết kế RBAC phải đánh giá **hệ quả thao tác**, không chỉ đếm số verbs. Một quyền `create` hoặc `patch` tưởng hẹp có thể trở thành quyền gián tiếp đọc credentials hoặc thay đổi workload.

### 6.1. Quyền đọc Secrets là truy cập dữ liệu nhạy cảm

~~~yaml
# PHẢN VÍ DỤ cho một dashboard chỉ cần xem Pod — KHÔNG ÁP DỤNG.
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list", "watch"]
~~~

`get secrets` có thể đọc nội dung một Secret, trong đó `data` thường được biểu diễn base64 trong Kubernetes API. **Base64 không phải mã hóa**. `list` hoặc `watch` có thể tiết lộ nhiều Secrets trong namespace; quyền này thường nhạy cảm hơn rất nhiều so với `get pods`.

Để giảm rủi ro:

- Ứng dụng chỉ cần Secret khi chạy? Ưu tiên mount Secret/CSI secret store/injection có kiểm soát thay vì cấp quyền list toàn bộ Secrets qua API.
- Chỉ cần Secret cụ thể qua API? Nếu thật sự cần, xem xét `resourceNames` với `get`, không cấp list/watch rộng.
- Bảo vệ read path bằng RBAC, admission/service identity, Secret encryption at rest, rotation và audit phù hợp.
- Không in Secret decode hoặc ServiceAccount token vào terminal/ticket để “kiểm tra” phân quyền.

### 6.2. Quyền tạo Pod có thể dẫn tới đọc Secret gián tiếp

**Cảnh báo:** Kubernetes RBAC thông thường **không kiểm riêng quyền `get secrets` của caller khi Pod mount một Secret cùng namespace**. Người có quyền tạo Pod có thể tạo Pod sử dụng một Secret đã tồn tại, rồi đọc dữ liệu Secret từ bên trong container nếu Pod được chạy đúng cấu hình và các guardrails khác không chặn.

~~~mermaid
flowchart TD
    USER["Caller có create pods"] --> POD["Tạo Pod mount Secret"]
    POD --> K["Kubelet lấy/mount Secret cho Pod"]
    K --> DATA["Process trong Pod có thể đọc secret material"]
    NOTE["Không cần caller có quyền get secrets trực tiếp"] -.-> POD
~~~

Điều này có nghĩa:

- Role cấp `create pods` **không tương đương** một Role chỉ đọc Pod.
- Quyền `create deployments`/`create jobs`/`patch deployments` cũng có thể dẫn đến việc tạo/chỉnh Pod template chạy theo một ServiceAccount hoặc mount Secrets, tùy admission và quyền liên quan.
- `PodSecurityAdmission` có thể hạn chế một số cấu hình container nguy hiểm, nhưng **không phải cơ chế tiêu chuẩn đầy đủ để giới hạn Pod được dùng ServiceAccount/Secret nào**. Với trust boundary mạnh cần admission policy/tenant isolation được thiết kế riêng.
- Nếu namespace có nhiều teams chưa cùng mức tin cậy, cùng namespace không tự tạo cách ly RBAC/Secrets đủ mạnh. Nên dùng namespace và policy boundary phù hợp.

**Không thực hành kỹ thuật đọc Secret qua Pod** trên dữ liệu thật. Đây là cảnh báo threat model để reviewer nhận ra đường vòng quyền API, không phải thao tác nên thử trên production.

### 6.3. Quyền tạo workload có thể sử dụng ServiceAccount mạnh hơn caller

Một actor được phép tạo/chỉnh Pod workload có thể chỉ định `spec.serviceAccountName` trỏ một ServiceAccount mạnh hơn trong namespace. Kubernetes RBAC cơ bản không buộc user phải có toàn bộ quyền của ServiceAccount mà Pod sẽ dùng. Nếu Pod được phép chạy, nó có thể nhận credential của ServiceAccount đó theo cấu hình và gọi API bằng identity workload.

~~~text
Caller: chỉ được create deployments trong namespace
   ↓
Deployment Pod template: serviceAccountName=privileged-operator
   ↓
Pod nhận/đọc credential theo cấu hình phù hợp
   ↓
Process có thể gọi Kubernetes API bằng quyền operator
~~~

**Rủi ro:** quyền tạo/chỉnh workload trong namespace chứa ServiceAccount có quyền cao có thể trở thành đường leo thang. Cần kiểm soát **ai có quyền tạo Pod/Deployment**, namespace boundaries, serviceAccount usage bằng admission policy thích hợp, hạn chế quyền của ServiceAccounts và tắt automatic token mount khi không cần API.

### 6.4. pods/exec, attach, portforward và ephemeralcontainers

Không cấp `pods/exec` chỉ vì một dashboard muốn “xem thông tin Pod”. Quyền này có thể cho phép chạy lệnh trong container, đọc mounted files/Secret material, gọi internal APIs hoặc ảnh hưởng dữ liệu ứng dụng nếu process user có quyền. `pods/attach` và `pods/portforward` cũng tạo các kênh tương tác khác với workload.

`pods/ephemeralcontainers` cho phép thêm container gỡ lỗi vào Pod qua subresource; đây không phải `pods/log`. Debug privileges, target process namespace và security context có thể làm tăng ảnh hưởng đáng kể. Quyền này nên có owner, thời hạn, audit và admission controls riêng.

### 6.5. serviceaccounts/token rất nhạy cảm

`serviceaccounts/token` là subresource của ServiceAccount, thường được dùng với verb `create` để thực hiện **TokenRequest**. Cấp quyền tạo token cho ServiceAccount khác có thể giúp caller lấy credential dùng danh tính ấy, tùy scope và những ràng buộc yêu cầu.

~~~yaml
# PHẢN VÍ DỤ — KHÔNG dùng cho tài khoản đọc Pod:
rules:
  - apiGroups: [""]
    resources: ["serviceaccounts/token"]
    verbs: ["create"]
~~~

Không cho `serviceaccounts/token` chỉ vì client cần `get serviceaccounts` metadata. Nếu có workflow cần mint tokens, hạn chế subject, phạm vi, thời hạn/audience và thiết kế security boundary theo khả năng API + admission; một rule RBAC rộng có thể trở thành quyền mint credentials cho nhiều ServiceAccounts.

### 6.6. Quyền sửa webhook/admission và CRD có thể phá hàng rào chính sách

Một actor có quyền sửa `validatingwebhookconfigurations`, `mutatingwebhookconfigurations`, CRDs, policy CRDs hoặc namespace labels có thể làm thay đổi enforcement của toàn cluster hoặc các admission rules. Các resource này thuộc API groups riêng, có thể bị lộ qua wildcard. Quyền `patch`/`update` ít dòng nhưng impact có thể **cluster-wide**.

Đặc biệt, sửa `networkpolicies`, Pod Security labels hoặc security policy custom resources có thể nới ranh giới network/Pod behavior dù RBAC rule chỉ đề cập đúng một loại object. Khi review, đánh giá **quyền thay đổi guardrail** khác với quyền sử dụng tài nguyên được guardrail bảo vệ.

## 7. Các verbs leo thang RBAC: bind, escalate, impersonate

Kubernetes có cơ chế **chặn leo thang thông qua RBAC role/binding management** trong nhiều trường hợp:

- Người tạo/sửa Role/ClusterRole thông thường phải đang sở hữu mọi quyền mà họ cố cấp (theo phạm vi phù hợp), trừ khi được cấp quyền đặc biệt `escalate`.
- Người tạo/sửa RoleBinding/ClusterRoleBinding thông thường cần có quyền tương ứng với những quyền được bind, trừ khi có quyền `bind` trên role mục tiêu.
- Việc giả danh users/groups/ServiceAccounts cần quyền `impersonate` theo API/subject được kiểm soát.

Đó là **bảo vệ quan trọng**, nhưng nó không xóa mọi đường leo thang gián tiếp qua Pod creation/Secret access hoặc các controller khác. Không xem sự tồn tại của RBAC escalation checks là lý do có thể cấp `create pods` hoặc `update deployments` bừa bãi.

### 7.1. escalate: tạo hoặc sửa vai trò cấp quyền cao hơn

~~~yaml
# PHẢN VÍ DỤ — quyền nhạy cảm, KHÔNG cấp cho app user:
rules:
  - apiGroups: ["rbac.authorization.k8s.io"]
    resources: ["clusterroles"]
    verbs: ["escalate"]
~~~

`escalate` giúp vượt một số kiểm tra cấm caller cấp quyền mà caller chưa có khi quản lý roles. Không nhầm `escalate` với `update`: RBAC coi đây là một quyền đặc biệt phải được xem xét kỹ và chỉ cấp theo nhu cầu platform control-plane cụ thể.

### 7.2. bind: gắn một role có quyền cao cho subject

~~~yaml
# MẪU MINH HỌA CƠ CHẾ PHÂN QUYỀN NHẠY CẢM — KHÔNG ÁP DỤNG.
rules:
  - apiGroups: ["rbac.authorization.k8s.io"]
    resources: ["clusterroles"]
    resourceNames: ["approved-specific-role"]
    verbs: ["bind"]
~~~

Ngay cả `bind` vào một role cụ thể cũng đòi hỏi review người/nhóm được phép tạo binding và phạm vi binding. `bind` không tự tạo RoleBinding; nhưng khi kết hợp với quyền tạo binding, actor có thể cấp role mục tiêu mà không cần sở hữu trước toàn bộ quyền role ấy theo kiểm tra thông thường.

### 7.3. impersonate: chạy yêu cầu như danh tính khác

~~~bash
# CHỈ KHI được cấp quyền impersonate và đã được phê duyệt:
kubectl auth can-i list pods -n team-a \
  --as=system:serviceaccount:team-a:pod-observer
~~~

Impersonation rất hữu ích cho kiểm toán nhưng cũng có thể leo thang quyền nếu áp dụng quá rộng. Có thể cần ràng buộc `resourceNames` hoặc phạm vi phù hợp để chỉ impersonate một identity được phê duyệt; hạn chế quyền trên groups, user extra fields, UIDs và ServiceAccounts theo khả năng API.

Một điểm kỹ thuật: khi dùng `--as=<username>`, bạn có thể **không tự động có toàn bộ group membership** của identity đó nếu không gửi thêm groups và có quyền impersonate tương ứng. Vì vậy negative/positive test phải biết Binding đang áp dụng theo **User**, **Group** hay **ServiceAccount** trực tiếp, không coi mọi kết quả `--as` là đại diện hoàn hảo cho mọi request thật.

### 7.4. Những đường nhạy cảm khác

Quyền duyệt CSR (ví dụ `certificatesigningrequests/approval` và các quy định signer tương ứng), sửa controller cấu hình hoặc tạo token cho ServiceAccount có thể mở ra danh tính mới. Không cần dùng `verbs: ["*"]` để trở nên nguy hiểm: **một verb cụ thể trên một resource nhạy cảm** cũng đủ gây ảnh hưởng lớn.

Trong GitOps review, phân loại quyền thành các nhóm: **read-only metadata**, **read potentially sensitive data**, **modify workload**, **execute/debug**, **manage identity/tokens**, **grant permissions**, **manage cluster guardrails**. Quy trình phê duyệt nên tăng mức kiểm tra theo khả năng thực tế, không theo số dòng rule.

## 8. Quyền mặc định và aggregated ClusterRoles: review cả quyền kế thừa

Kubernetes thường có các user-facing ClusterRoles như `view`, `edit` và `admin` cùng `cluster-admin`, nhưng phạm vi hiện tại phụ thuộc phiên bản, cluster add-ons và **aggregation**. Không chỉ nhìn tên rồi coi `view` vô hại hoặc `edit` tương đương “chỉ sửa Deployment”.

### 8.1. view, edit, admin không tương đương

Thông thường:

- `view` hướng tới đọc nhiều namespaced resources; mặc định không được phép đọc Secrets theo một số thiết kế của Kubernetes vì Secrets có thể chứa credential.
- `edit` cho sửa nhiều resources và có khả năng tác động tới Secrets/workload/serviceAccount usage, vì vậy **không mặc định là vai trò phù hợp cho developer chỉ cần deploy một image**.
- `admin` có thêm khả năng quản lý nhiều role/binding namespaced trong giới hạn RBAC policy.
- `cluster-admin` rộng trên cluster và cần quản lý như đặc quyền rất cao.

**Cần đọc rules thực tế**:

~~~bash
kubectl get clusterrole view -o yaml
kubectl get clusterrole edit -o yaml
kubectl get clusterrole admin -o yaml
kubectl get clusterrole cluster-admin -o yaml
~~~

Các lệnh có thể bị RBAC từ chối; nếu không có quyền, yêu cầu platform cung cấp bản trích **không chứa credential** hoặc kết quả permission review. Không tự xin `cluster-admin` để audit chính nó.

### 8.2. Aggregated ClusterRole tự đổi effective rules

Kubernetes hỗ trợ `ClusterRole.aggregationRule`: controller tổng hợp rules từ những ClusterRoles có labels phù hợp. Một add-on hoặc CRD installer có thể tạo role gắn nhãn:

~~~yaml
# Ví dụ NHÃN aggregation; KHÔNG phải RoleBinding.
metadata:
  labels:
    rbac.authorization.k8s.io/aggregate-to-view: "true"
~~~

Khi aggregate vào user-facing `view`, quyền có thể tăng theo các rules được chọn. Vì thế quyền mà một group hưởng thông qua `view` **có thể thay đổi sau khi cài add-on** dù RoleBinding và tên ClusterRole không đổi.

### 8.3. Không sửa thủ công rules của aggregated ClusterRole

Với ClusterRole có `aggregationRule`, các effective rules có thể được controller quản lý; sửa `rules[]` trực tiếp có thể bị ghi đè hoặc không phải nguồn trạng thái mong muốn. Muốn thay quyền aggregate cần kiểm source roles/labels và owner của addon, thay đổi qua quy trình có kế hoạch.

Khi audit:

~~~bash
kubectl get clusterrole view -o yaml
kubectl get clusterroles --show-labels
~~~

Tìm những roles có `rbac.authorization.k8s.io/aggregate-to-view`, `aggregate-to-edit`, `aggregate-to-admin` và xem **quyền đã thêm**. Không tự xóa role của add-on trong production chỉ vì rule trông rộng.

### 8.4. Default roles có thể được API server reconciled

Một số default ClusterRoles/ClusterRoleBindings do Kubernetes quản lý có thể được **auto-reconciled** khi API server khởi động, tùy annotations và phiên bản. Sửa/xóa thủ công những vai trò hệ thống có thể bị khôi phục hoặc làm hỏng controllers. Hãy tạo RBAC objects riêng có owner rõ ràng thay vì sửa trực tiếp `system:...` roles để “cắt quyền”.

## 9. Thiết kế least privilege bắt đầu từ thao tác API thực tế

Không bắt đầu bằng `ClusterRole edit` rồi thu hẹp dần khi gặp sự cố. Bắt đầu bằng mô hình:

~~~text
Ai?              ServiceAccount dashboard-reader
Làm gì?          Xem danh sách Pods, đọc chi tiết một Pod
Ở đâu?          Namespace team-a
API group?       Core (chuỗi rỗng)
Resource?        pods
Verbs?           get, list
Không cần?       secrets, pods/log, pods/exec, deployments/patch, cluster-scoped
Vòng đời?        Dashboard chạy liên tục; credential projected ngắn hạn
Owner?           Team vận hành dashboard
Validation?      2 positive tests + các negative tests
~~~

### 9.1. Phân rã nghiệp vụ thành verbs cụ thể

| Nhu cầu | apiGroup | resource | Verbs tối thiểu thường cần |
| --- | --- | --- | --- |
| Đọc trạng thái một Pod biết tên | `""` | `pods` | `get` |
| Liệt kê Pods trong namespace | `""` | `pods` | `list` |
| Theo dõi thay đổi Pod liên tục | `""` | `pods` | `watch`, thường kèm `list` |
| Xem logs của một Pod | `""` | `pods/log` | `get` |
| Xem Deployment | `apps` | `deployments` | `get/list` theo nhu cầu |
| Điều chỉnh replica count qua Scale | `apps` | `deployments/scale` | `get/update` hoặc `patch` theo API calls |
| Đọc một ConfigMap biết tên | `""` | `configmaps` + `resourceNames` | `get` |
| Cập nhật một ConfigMap | `""` | `configmaps` + `resourceNames` | `get/update` hoặc `patch` tùy client |
| Chạy `kubectl exec` | `""` | `pods/exec` | Thường `create`, tùy transport còn `get` |
| Cấp quyền RBAC cho nhóm | `rbac.authorization.k8s.io` | `rolebindings` | `create` và escalation checks theo scope |
| Đọc Nodes cluster | `""` | `nodes` | `get/list` bằng ClusterRoleBinding phù hợp |

Mỗi hành động phải được chứng minh bằng thao tác cần thiết, không cấp cả `list/watch/patch/delete` chỉ vì client sử dụng `kubectl`.

### 9.2. Tách read-only monitoring khỏi debug và deploy

~~~mermaid
flowchart TB
    TEAM["Nhóm vận hành"] --> VIEW["Identity quan sát: get/list/watch pods"]
    TEAM --> DEBUG["Identity debug có kiểm soát: get pods/log, exec nếu được duyệt"]
    TEAM --> DEPLOY["CI/CD identity: create/patch workload theo pipeline"]
    TEAM --> ADMIN["Break-glass: cấp quyền theo thời hạn và audit"]
~~~

Không dùng một kubeconfig/ServiceAccount `team-operator` có mọi quyền cho cả metrics dashboard, terminal debug, pipeline release và incident admin. **Tách identity** giúp thu hẹp blast radius khi token của một workload lộ và làm audit rõ nhiệm vụ.

### 9.3. Các quyền không thể giới hạn đủ chỉ bằng RBAC

RBAC giới hạn theo verbs/resources/namespaces/resourceNames, **không có field chuẩn để**:

- Chỉ cho `create Pod` nếu image thuộc registry X.
- Chỉ cho `patch Deployment` nếu không đổi `serviceAccountName`.
- Chỉ cho `create Pod` khi không mount Secret Y.
- Chỉ cho `update ConfigMap` một key cụ thể trong `data`.
- Chỉ cho `create Service` loại ClusterIP, không tạo LoadBalancer.
- Chỉ cho workload chạy khi không dùng `hostNetwork`/privileged hoặc hostPath.
- Chỉ cho đọc một phần field của object đã được quyền `get`.

Các nhu cầu ấy cần **admission controls** (Pod Security Admission, ValidatingAdmissionPolicy, admission webhooks/Gatekeeper/Kyverno theo platform), namespace isolation, workload identity, Secret management và policies của hệ thống liên quan. RBAC vẫn cần hẹp, nhưng **RBAC alone không phải field-level policy engine**.

### 9.4. Tài khoản đặc quyền phải có thời hạn và audit

Khi một kỹ sư cần quyền sửa CRD hoặc `pods/exec` để xử lý sự cố, đừng thêm quyền đó vĩnh viễn vào Role dùng ngày thường. Quy trình phù hợp có thể dùng role tạm, identity riêng, time-bound approval, ticket, audit và thu hồi sau incident. Kubernetes RBAC cơ bản **không có trường expiration cho RoleBinding**; chức năng JIT/time-bound phải do IAM/workflow/operator bên ngoài triển khai.

## 10. Thiết kế ServiceAccount và boundaries của workload

### 10.1. Một ServiceAccount cho một trust/permission boundary

Nếu cùng một namespace có:

~~~text
frontend  → chỉ cần gọi HTTP backend, KHÔNG cần Kubernetes API
observer  → cần list/watch Pods
deployer  → cần tạo/cập nhật Deployment trong scope cụ thể
~~~

thì không nên cho cả ba chạy theo `default` ServiceAccount với RBAC rộng. Thiết kế:

- `frontend-sa` không cấp quyền API cần thiết nào và `automountServiceAccountToken: false` nếu không cần token.
- `observer-sa` chỉ được `get/list/watch pods`.
- `deployer-sa` có permissions cụ thể cho release pipeline và không được dùng làm identity của app runtime.

### 10.2. Tắt auto-mount token khi workload không gọi API

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: frontend-sa
  namespace: team-a
automountServiceAccountToken: false
~~~

Pod có thể đặt:

~~~yaml
spec:
  serviceAccountName: frontend-sa
  automountServiceAccountToken: false
~~~

Điều này hạn chế credential API bị đưa mặc định vào container nếu app không cần. **Nó không thay authorization của ServiceAccount**: nếu Pod khác sử dụng identity ấy và nhận credential qua một nguồn được cho phép, quyền vẫn do RBAC/authorizer quyết định. Nếu app thật sự cần API, dùng projected short-lived ServiceAccount token và client library refresh phù hợp.

### 10.3. Không cấp group system:serviceaccounts quá rộng

RoleBinding:

~~~yaml
# PHẢN VÍ DỤ cần review nghiêm ngặt.
subjects:
  - kind: Group
    name: system:serviceaccounts
    apiGroup: rbac.authorization.k8s.io
~~~

có thể cấp quyền cho **ServiceAccounts ở mọi namespace** trong phạm vi binding. `system:serviceaccounts:team-a` hẹp hơn theo namespace, nhưng vẫn bao phủ mọi ServiceAccounts ở team-a. Nếu chỉ một Pod cần quyền, hãy bind **ServiceAccount name** cụ thể thay vì cả nhóm.

### 10.4. Kết hợp namespace isolation và quyền tạo workload

Namespace là đơn vị phân quyền quan trọng, nhưng **không phải máy ảo bảo mật tuyệt đối**. Nếu có nhiều tenants với mức tin cậy khác nhau trong cùng namespace, một actor được `create pods` có thể ảnh hưởng Secret/workload của tenant khác như đã phân tích ở mục 6.

Với multi-tenant cluster:

1. Phân tách namespaces theo team/trust boundary.
2. Hạn chế ai tạo/chỉnh workload trong namespace chứa Secrets và ServiceAccounts có đặc quyền.
3. Dùng ServiceAccounts riêng và RBAC least-privilege.
4. Áp admission policies cho Pod security, image provenance, allowed ServiceAccounts/Secrets khi cần.
5. Dùng NetworkPolicy giảm lateral movement; nhớ NetworkPolicy **không mã hóa dữ liệu hay kiểm Kubernetes RBAC**.
6. Kiểm soát namespace labels được dùng trong security policies, tránh tenant tự thay labels để được trust.

### 10.5. Quan hệ với Secret, imagePullSecrets và cloud IAM

Pod có thể cần `imagePullSecrets` để kéo image, hoặc CSI secrets để mount storage. Kubernetes RBAC không nhất thiết cấp container `get secrets` chỉ vì kubelet được phép fetch secrets cho Pod. Ngược lại, workload có cloud IAM identity từ federation có thể truy cập cloud API dù không có Kubernetes RoleBinding tương ứng.

Phân biệt:

| Quyền | Cơ chế |
| --- | --- |
| Workload gọi Kubernetes API `list pods` | Kubernetes RBAC |
| Kubelet kéo image từ private registry | Image pull auth/credential provider + cluster policy |
| Pod gọi S3/object store/cloud database | Cloud IAM/workload identity |
| Client ở namespace A kết nối Pod B:8080 | NetworkPolicy/CNI, khi được enforce |
| User gọi HTTP API `POST /refund` | App authentication + authorization |
| Container chạy privileged hoặc hostPath | Pod security admission và runtime/node policy |

Không dùng một IAM binding rộng để thay RoleBinding hẹp, và không dùng một RoleBinding để cho phép object store vốn được kiểm soát bởi cloud IAM.

## 11. RBAC kiểm toán được nhưng không nên dựa vào tên Role

### 11.1. Bắt đầu bằng identity thực

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i list pods -n team-a
kubectl auth can-i get secrets -n team-a
kubectl auth can-i create pods -n team-a
~~~

`kubectl auth whoami` dùng SelfSubjectReview trên clusters hỗ trợ; nếu API/version/quyền không hỗ trợ, nó có thể lỗi mà không có nghĩa credential bị vô hiệu. `can-i` dùng authorization review để hỏi caller **hiện tại** được làm một operation cụ thể hay không.

Đừng suy danh tính từ `kubeconfig.users[].name`: đây là bí danh cục bộ; API server nhận user/groups từ credential đã xác thực. Ví dụ user alias `read-only` có thể thực tế mang identity admin certificate nếu kubeconfig được cấu hình sai.

### 11.2. Hỏi quyền theo namespace, resource, subresource

~~~bash
# Một Pod được đọc?
kubectl auth can-i get pods -n team-a

# Logs được đọc?
kubectl auth can-i get pods --subresource=log -n team-a

# Có thể chạy exec? Verb minh họa phổ biến là create.
kubectl auth can-i create pods --subresource=exec -n team-a

# Có thể scale Deployment?
kubectl auth can-i patch deployments --subresource=scale -n team-a

# Có thể xem Nodes cluster-scoped?
kubectl auth can-i list nodes
~~~

`--subresource` availability phụ thuộc phiên bản `kubectl`; cú pháp ngắn như `pods/log` hoặc `deployments/scale` có thể tương đương trong nhiều clients:

~~~bash
kubectl auth can-i get pods/log -n team-a
kubectl auth can-i patch deployments/scale -n team-a
~~~

Nếu một client version không hỗ trợ syntax minh họa, dùng `kubectl auth can-i --help` và API docs đúng phiên bản, không tự suy rằng có wildcard permission.

### 11.3. `can-i --list` hữu ích nhưng không là security proof tuyệt đối

~~~bash
kubectl auth can-i --list -n team-a
~~~

Lệnh liệt kê các quyền mà authorization review có thể mô tả cho identity hiện tại; nó hữu ích khi audit ban đầu. Nhưng:

- Có thể không thể hiện đầy đủ logic của **webhook/external authorization** hoặc điều kiện runtime.
- Không đảm bảo admission sẽ chấp nhận object dù authorization cho phép.
- Không mô tả các đường gián tiếp như tạo Pod mount Secret hay dùng ServiceAccount mạnh.
- Không tự chứng minh cơ chế network/cloud IAM/application permissions.

Muốn đánh giá least privilege phải kết hợp **actual permissions tests**, RBAC object review, threat modeling và admission/cluster policies.

### 11.4. Đọc toàn bộ nguồn cấp quyền

~~~bash
kubectl -n team-a get roles,rolebindings
kubectl -n team-a describe rolebinding <BINDING_NAME>
kubectl -n team-a get role <ROLE_NAME> -o yaml
kubectl get clusterroles
kubectl get clusterrolebindings
~~~

Những lệnh cluster-scoped có thể cần quyền bổ sung; không xin `cluster-admin` chỉ để chạy chúng. Chủ sở hữu platform có thể cung cấp **báo cáo RBAC được phép** với các bindings chạm identity, RBAC aggregate roles, subject groups và quyền đã được cấp ở cấp cluster.

### 11.5. Kiểm subjects không chỉ kiểm tên serviceaccount

Một ServiceAccount có thể được cấp quyền qua:

~~~text
RoleBinding trực tiếp ServiceAccount
RoleBinding Group=system:serviceaccounts:<namespace>
RoleBinding Group=system:serviceaccounts
RoleBinding Group=system:authenticated
ClusterRoleBinding trực tiếp hoặc qua những groups đó
~~~

Đừng chỉ tìm chuỗi `serviceAccount.name` trong YAML và kết luận chưa có quyền. Effective permissions có thể đến từ **nhóm mặc định**, IdP groups hoặc ClusterRoleBindings không nằm trong namespace.

## 12. GitOps và quy trình review RBAC

### 12.1. RBAC là code cần diff, owner và approval

Mỗi thay đổi Role/Binding nên trả lời:

- **Actor:** subject nào, namespace nào, ai sở hữu danh tính?
- **Action:** verb gì, trên resource/subresource nào, API group nào?
- **Scope:** RoleBinding hay ClusterRoleBinding, namespace hay toàn cluster?
- **Data:** có đọc Secrets/logs hoặc metadata nhạy cảm không?
- **Escalation:** có `create pods`, `pods/exec`, `serviceaccounts/token`, `bind`, `escalate`, `impersonate` không?
- **Wildcard:** có wildcard ở API group, resource, verbs hoặc non-resource URLs không?
- **Existing grants:** có RoleBinding/ClusterRoleBinding khác đã cho quyền rộng hơn?
- **Lifecycle:** quyền cần vô hạn hay có thể cấp tạm và thu hồi?
- **Verification:** positive/negative access tests cụ thể là gì?

### 12.2. Quy tắc lint/review đề xuất

| Phát hiện trong PR | Hành động review |
| --- | --- |
| `verbs: ["*"]` | Yêu cầu tách thao tác cụ thể; chỉ ngoại lệ có lý do |
| `resources: ["*"]` | Liệt kê resources/subresources thực sự cần |
| `apiGroups: ["*"]` | Liệt kê groups, nhất là vì CRD future drift |
| `nonResourceURLs: ["*"]` | Giới hạn API path cần thiết |
| ClusterRoleBinding mới | Kiểm scope toàn cluster, owner và dữ liệu phơi bày |
| Subject là `system:authenticated` | Đánh giá tác động lên mọi identity |
| `get/list secrets` | Đánh giá credential access, thay bằng narrow get/mount nếu phù hợp |
| `pods/exec` hoặc `pods/ephemeralcontainers` | Phê duyệt debug/escalation riêng |
| `create/patch deployments/pods` | Kiểm khả năng chọn ServiceAccount, mount Secrets và admission |
| `bind/escalate/impersonate` | Security/platform approval và audit rõ ràng |
| `serviceaccounts/token` | Đánh giá nguy cơ mint identity credentials |
| Aggregation labels `aggregate-to-*` | Xem tác động đến default `view/edit/admin` |
| RoleRef thay đổi | Kiểm immutable behavior; triển khai binding mới/cleanup theo kế hoạch |

### 12.3. Viết test case ở cả hai chiều

Với `pod-metadata-reader`:

~~~text
ALLOW:
  get pods trong namespace lab
  list pods trong namespace lab

DENY:
  get/list secrets trong namespace lab
  create/patch/delete pods trong namespace lab
  create pods/exec hoặc patch pods/ephemeralcontainers
  get/list pods ở namespace khác
  list nodes cluster-scoped
  create serviceaccounts/token
  bind/escalate/impersonate
~~~

Trong cluster có grants toàn cục đã tồn tại, một negative test có thể không fail dù Role lab không cấp quyền. Khi đó cần **tìm grant bổ sung**, không tự kết luận test vô giá trị hay đổi Role hẹp thành rộng hơn. Test authority cần phản ánh **effective identity** trong cluster mục tiêu.

### 12.4. Tránh GitOps tự khôi phục quyền nguy hiểm

Nếu RBAC được quản lý bằng Argo CD/Flux/Helm hoặc operator, patch trực tiếp RoleBinding có thể bị controller khôi phục. Khi thu hồi quyền, sửa **nguồn trạng thái mong muốn**, lập kế hoạch sync/prune và kiểm tra owner; nếu cần emergency revoke, phối hợp platform/security để tạm chặn sync hoặc cập nhật nguồn song song.

Không dùng lệnh xóa ClusterRoleBinding diện rộng trên production để “reset quyền”: có thể cắt đường truy cập của controllers điều phối cluster.

## 13. Lab: tạo Role quyền tối thiểu và kiểm tra allow/deny thực tế

Lab chạy **chỉ trong namespace `rbac-least-priv-lab`** trên cluster thử nghiệm. Nó cấp cho ServiceAccount `pod-metadata-reader` đúng hai verbs `get`/`list` trên `pods` trong namespace; **không cấp wildcard**, không tạo ClusterRoleBinding, không cấp `get secrets` hoặc `pods/exec`.

Điểm đặc biệt: Pod client có một đoạn chương trình **chỉ in HTTP status codes** khi gọi Kubernetes API bằng projected ServiceAccount token; nó **không in token và không in JSON responses**, kể cả nếu API trả 200 trái kỳ vọng. Nhờ đó có thể minh họa enforcement thực tế mà không yêu cầu người học có `impersonate` permission.

### 13.1. Điều kiện trước lab

- Chỉ dùng cluster/namespace thử nghiệm được phê duyệt; có quyền tạo Namespace, ServiceAccount, Role, RoleBinding và Pods trong phạm vi lab.
- Service `kubernetes.default.svc` truy cập được từ Pod; API server có server certificate/CA phù hợp.
- Cluster cho phép Pod dùng projected ServiceAccount token mặc định và container image được phê duyệt có Python 3.
- Namespace không có policy hoặc admission ngoài ý muốn chặn Pod tới API server; nếu có, **không tự vô hiệu** chính sách tổ chức.
- Tài nguyên đủ cho hai Pods nhỏ; không có Secret/dữ liệu production trong namespace lab.

Kiểm context:

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl get nodes
~~~

Nếu không có quyền tạo namespaces, xin platform cấp một namespace riêng. Không dùng admin kubeconfig chia sẻ hoặc `--as=system:masters` để vượt quyền.

### 13.2. Tạo namespace

~~~bash
kubectl create namespace rbac-least-priv-lab
kubectl get namespace rbac-least-priv-lab
~~~

Nếu namespace đã tồn tại và có tài nguyên của người khác, **không apply hoặc xóa**. Chọn namespace thử nghiệm mới theo quy trình và sửa tất cả references bên dưới.

### 13.3. Manifest ServiceAccount, Role và RoleBinding hẹp

Lưu `rbac-policy-lab.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-metadata-reader
  namespace: rbac-least-priv-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: only-read-pods
  namespace: rbac-least-priv-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-metadata-reader-to-only-read-pods
  namespace: rbac-least-priv-lab
subjects:
  - kind: ServiceAccount
    name: pod-metadata-reader
    namespace: rbac-least-priv-lab
roleRef:
  kind: Role
  name: only-read-pods
  apiGroup: rbac.authorization.k8s.io
~~~

Đọc manifest theo từng dòng:

- ServiceAccount tồn tại trong namespace lab; tự động mount API token tắt theo mặc định.
- Role chỉ có **core API group `""`, resource `pods` và verbs `get/list`**.
- RoleBinding tham chiếu một ServiceAccount **cụ thể**, không phải nhóm `system:authenticated` hoặc mọi ServiceAccounts.
- Không có rule `secrets`, `pods/log`, `pods/exec`, `deployments`, `roles`, `serviceaccounts/token`, ``"*"` hay ClusterRoleBinding.

~~~bash
kubectl apply -f rbac-policy-lab.yaml
kubectl -n rbac-least-priv-lab get serviceaccounts,roles,rolebindings
kubectl -n rbac-least-priv-lab get role only-read-pods -o yaml
kubectl -n rbac-least-priv-lab get rolebinding \
  pod-metadata-reader-to-only-read-pods -o yaml
~~~

### 13.4. Pod không cần Kubernetes API: không tự mount token

Lưu `no-api.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-api-token
  namespace: rbac-least-priv-lab
spec:
  serviceAccountName: pod-metadata-reader
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl apply -f no-api.yaml
kubectl -n rbac-least-priv-lab wait \
  --for=condition=Ready pod/no-api-token --timeout=180s
kubectl -n rbac-least-priv-lab exec no-api-token -- \
  sh -c 'if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then echo "unexpected automatic token"; else echo "automatic token absent"; fi'
~~~

Kỳ vọng `automatic token absent`. Nếu admission/sidecar thêm một nguồn credential khác hoặc policy của cluster khác, đọc PodSpec volumes và tham khảo platform. **Không đồng nhất việc không mount token với việc ServiceAccount không có RBAC grant**: grant vẫn tồn tại, chỉ credential không được đưa tự động vào container này.

### 13.5. Client thử thật bằng projected token nhưng không in token

Để kiểm tra RBAC từ chính ServiceAccount, tạo Pod chạy một Python script nhỏ, chỉ gửi **GET** đến Kubernetes API và chỉ in **HTTP status code**. Đây là một kiểm thử **read-only**, không tạo/xóa resource hoặc in response body. Script đọc token từ file **trong process memory**, không đưa token thành shell argument, command-line option hay log.

Lưu `rbac-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rbac-client
  namespace: rbac-least-priv-lab
spec:
  restartPolicy: Never
  serviceAccountName: pod-metadata-reader
  # Pod này THỰC SỰ cần Kubernetes API, nên ghi đè mặc định của SA.
  automountServiceAccountToken: true
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: docker.io/library/python:3.12-alpine
      imagePullPolicy: IfNotPresent
      command: ["python", "-c"]
      args:
        - |
          import ssl
          import sys
          import urllib.error
          import urllib.request

          root = "/var/run/secrets/kubernetes.io/serviceaccount"
          with open(root + "/token", encoding="utf-8") as stream:
              token = stream.read().strip()
          with open(root + "/namespace", encoding="utf-8") as stream:
              namespace = stream.read().strip()
          tls = ssl.create_default_context(cafile=root + "/ca.crt")
          base = "https://kubernetes.default.svc"
          # Không tự lấy HTTP(S)_PROXY từ môi trường cho API token.
          opener = urllib.request.build_opener(
              urllib.request.ProxyHandler({}),
              urllib.request.HTTPSHandler(context=tls),
          )

          def status(path):
              request = urllib.request.Request(
                  base + path,
                  headers={"Authorization": "Bearer " + token},
                  method="GET",
              )
              try:
                  with opener.open(request, timeout=8) as response:
                      return response.status
              except urllib.error.HTTPError as err:
                  return err.code

          tests = [
              ("/api/v1/namespaces/" + namespace + "/pods", 200),
              ("/api/v1/namespaces/" + namespace + "/secrets", 403),
              ("/api/v1/nodes", 403),
          ]
          passed = True
          for path, expected in tests:
              actual = status(path)
              print("GET", path, "-> HTTP", actual,
                    "(expected", expected, ")")
              if actual != expected:
                  passed = False
          sys.exit(0 if passed else 1)
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

**Vì sao không in token?** Bearer token có thể được dùng lại bởi người nhận được. Script chỉ in path/HTTP code của ba requests và không đọc/in response body. Trong image/Pod runtime phù hợp, TLS xác minh certificate bằng `ca.crt` được project bởi Kubernetes. HTTP client cũng tắt tự động sử dụng proxy từ biến môi trường để không vô tình gửi bearer token qua proxy. Script không bypass TLS hoặc tắt certificate verification.

**Tại sao có `automountServiceAccountToken: true`?** ServiceAccount mặc định không tự mount token trong lab, nhưng **Pod rbac-client cần API** nên ghi đè ở PodSpec. Đây là ví dụ dùng credential có chủ đích; vẫn không cấp quyền API thêm ngoài RoleBinding đã có.

**Lưu ý về môi trường:** image Python có thể bị policy chặn hoặc quá nặng cho một node nhỏ; trong môi trường doanh nghiệp cần mirror image đã được phê duyệt và pin digest. Cluster có proxy/NetworkPolicy chặn truy cập `kubernetes.default.svc` có thể báo lỗi kết nối/TLS, không phải RBAC deny. Nếu máy chủ không hỗ trợ auto-injected ServiceAccount root CA/namespace theo cấu hình, cần xác minh admission/projected volume trước; không mở network hay tắt TLS chỉ để lab chạy.

### 13.6. Áp Pod test và xem kết quả

~~~bash
kubectl apply -f rbac-client.yaml
kubectl -n rbac-least-priv-lab get pod rbac-client -w
~~~

Pod test sẽ gọi API rồi **Completed** nếu cả ba status đúng; vì `restartPolicy: Never`, nó không lặp vô hạn. Dừng `get -w` bằng Ctrl+C sau khi Pod hoàn tất. Xem logs:

~~~bash
kubectl -n rbac-least-priv-lab logs pod/rbac-client
kubectl -n rbac-least-priv-lab describe pod rbac-client
~~~

Kỳ vọng **nếu không có grant khác ngoài lab**:

~~~text
GET /api/v1/namespaces/rbac-least-priv-lab/pods -> HTTP 200 (expected 200)
GET /api/v1/namespaces/rbac-least-priv-lab/secrets -> HTTP 403 (expected 403)
GET /api/v1/nodes -> HTTP 403 (expected 403)
~~~

- `200` cho Pods: ServiceAccount token được xác thực, RBAC cho phép `list pods`.
- `403` cho Secrets: token hợp lệ nhưng Role không có quyền `list secrets`.
- `403` cho Nodes: Role namespaced không cấp quyền `list nodes` cluster-scoped.

Nếu cả ba trả `401`, kiểm token projection, issuer/audience và kube-apiserver authentication. Nếu trả timeout/TLS error, kiểm network/CA path. Nếu Secrets hoặc Nodes trả `200` trái kỳ vọng, **dừng lab và kiểm tất cả ClusterRoleBindings/groups/authorizers**: có nguồn quyền khác ngoài Role lab. Không nên coi một kết quả ngoài kỳ vọng là “không vấn đề” chỉ vì Role của mình đã ít verbs.

### 13.7. Tùy chọn: kiểm bằng impersonation khi đã có quyền

Một administrator được phép dùng impersonation có thể kiểm tra cùng identity mà **không cần tạo token thủ công**:

~~~bash
# Chỉ dùng nếu caller được phê duyệt có impersonate permission.
kubectl auth can-i list pods -n rbac-least-priv-lab \
  --as=system:serviceaccount:rbac-least-priv-lab:pod-metadata-reader

kubectl auth can-i list secrets -n rbac-least-priv-lab \
  --as=system:serviceaccount:rbac-least-priv-lab:pod-metadata-reader
~~~

Kỳ vọng `yes` rồi `no` trong điều kiện lab sạch. Người không có impersonation permission có thể gặp Forbidden ngay tại việc impersonate. Đó là bảo vệ đúng; **không cần xin quyền impersonate để hoàn tất lab** vì đã có kiểm thử từ Pod ở mục 13.5.

### 13.8. Thử mở rộng nhu cầu mà không dùng wildcard

Giả sử dashboard sau đó cần **đọc logs của một Pod**, không sửa Role hiện tại thành `resources: ["*"]`. Đánh giá độ nhạy cảm của logs; nếu owner duyệt, có thể tạo một Role riêng và Binding phù hợp:

~~~yaml
# VÍ DỤ CHÍNH SÁCH BỔ SUNG, chưa được cấp cho lab theo mặc định.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: optional-pod-log-reader
  namespace: rbac-least-priv-lab
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Chỉ khi phê duyệt việc đọc log, tạo RoleBinding riêng cho identity cần đọc. Giữ tách biệt giúp audit truy ra **quyền log xuất phát từ mục đích riêng**, không làm quyền quan sát Pod tự tăng vĩnh viễn.

### 13.9. Dọn dẹp namespace lab

~~~bash
kubectl -n rbac-least-priv-lab get pods,serviceaccounts,roles,rolebindings
kubectl delete namespace rbac-least-priv-lab
~~~

**Chỉ xóa nếu namespace do bạn tạo cho bài học và không chứa dữ liệu/workload của người khác.** Xóa namespace xóa các objects namespaced trong đó; không tác động ClusterRoles/ClusterRoleBindings vì lab không tạo chúng. Một token đã bị rò rỉ cần quy trình revoke/expiry/audit, không được coi là đã thu hồi tuyệt đối chỉ vì Pod hoặc namespace biến mất.

## 14. Troubleshooting: xác định thiếu quyền hay quá rộng quyền

Một thông báo `Forbidden` là tín hiệu cần đọc **verb, resource, API group, subresource, namespace và user** chính xác. Không mở `verbs: ["*"]` để “thử nhanh” trên production.

### 14.1. Bắt đầu từ thông báo API server

Ví dụ:

~~~text
Error from server (Forbidden): pods is forbidden:
User "system:serviceaccount:payments:metrics-reader"
cannot list resource "pods" in API group ""
in the namespace "payments"
~~~

Phân rã:

| Dữ kiện | Giá trị | Câu hỏi tiếp |
| --- | --- | --- |
| User | `system:serviceaccount:payments:metrics-reader` | Pod có dùng đúng ServiceAccount? |
| Verb | `list` | Ứng dụng cần list thật hay chỉ get một Pod? |
| Resource | `pods` | Có nhầm `pods/log` hoặc `deployments`? |
| API group | `""` | Role có viết `[""]` cho core group? |
| Namespace | `payments` | RoleBinding có ở đúng namespace? |
| Kết quả | Forbidden | Authn thành công; kiểm authorization grants |

Nếu lỗi là `Unauthorized`, trước hết kiểm token/certificate/issuer/audience/expiry hoặc kubeconfig; RBAC không tự biến credential invalid thành identity authenticated.

### 14.2. Bảng nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `kubectl get pods` Forbidden | Thiếu `list pods` ở namespace tương ứng | Kiểm current user/groups, Role/Binding, namespace |
| `get pod x` được nhưng `get pods` không được | Có `get` nhưng không có `list` | Cấp `list` nếu thực sự cần tổng hợp, không mở `*` |
| `get pods` được nhưng `logs` Forbidden | Chưa có `get pods/log` | Review dữ liệu log, tạo rule riêng nếu được duyệt |
| `kubectl exec` Forbidden | Thiếu quyền `pods/exec` theo verb transport | Kiểm API verb thực, cấp debug time-bound nếu cần |
| `kubectl rollout`/`scale` lỗi | Chưa có `deployments`/`deployments/scale` verbs cần thiết | Dùng subresource riêng nếu workflow chỉ scale |
| `RoleBinding` tồn tại mà caller vẫn Forbidden | Subject khác namespace/name, roleRef sai, role chưa có | So sánh identity thực, subject, roleRef, rules |
| ClusterRole + RoleBinding không cấp `list nodes` | Node là cluster-scoped | Nếu thật sự cần, dùng ClusterRoleBinding có phê duyệt |
| `roleRef cannot be changed` | RoleRef immutable | Thay Binding theo quy trình create/delete được phê duyệt |
| Không tạo/sửa Role có rule mới được | Escalation protection kiểm quyền người quản lý role | Điều chỉnh bằng platform owner, không tự cấp `escalate` |
| Không tạo RoleBinding đến role mạnh | Bind protection hoặc thiếu quyền tạo binding | Review quyền thực, `bind` chỉ cho chủ thể được duyệt |
| `--as=...` Forbidden | Caller thiếu quyền impersonate | Không xin broad impersonate để test; dùng lab in-Pod |
| SA có Role hẹp nhưng `get secrets` vẫn OK | ClusterRoleBinding/group grants khác hoặc authorizer khác | Inventory effective permissions và revoke grant rộng |
| User có quyền đọc CRD mới mà không thay Binding | Role wildcard/aggregation tự mở rộng | Kiểm API group/resource wildcard và labels aggregation |
| `can-i --list` không giải thích hết access | Authorization webhook/admission/indirect capability | Kết hợp audit, effective test, API chain |
| `get secrets` bị deny nhưng actor đọc được Secret qua Pod | Actor có quyền create/patch Pod/workload và mount Secret | Xem indirect privilege, namespace/admission boundaries |
| App Pod gọi K8s API nhận 401 | Token projected không có hoặc sai audience/hết hạn | Kiểm ServiceAccount projection/refresh/authn, không vội cấp RBAC |
| Pod có token nhưng app không cần K8s API | Token auto-mount dư | Đặt `automountServiceAccountToken:false` và thu hẹp quyền |
| API thành công nhưng Pod bị reject | Admission/Pod Security/Quota deny sau RBAC | Đọc admission message; không mở RBAC vô nghĩa |
| CI/CD apply liên tục khôi phục Role cũ | GitOps/Helm/operator sở hữu RBAC | Sửa source-of-truth, kiểm reconcile/rollback |
| Người nghỉ việc vẫn truy cập được | Group/Token/Binding chưa revoke, credential còn hạn | IAM offboarding, mapping, RoleBindings, token revocation và audit |
| Group `system:authenticated` được bind rộng | RoleBinding/ClusterRoleBinding tới group mặc định | Thu hẹp subject theo danh tính thực và kiểm phạm vi ảnh hưởng |

### 14.3. Mẫu điều tra theo namespace

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i list pods -n <NAMESPACE>
kubectl auth can-i get secrets -n <NAMESPACE>
kubectl -n <NAMESPACE> get roles,rolebindings
kubectl -n <NAMESPACE> get serviceaccounts
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Lệnh `get events` đôi khi hữu ích nếu việc tạo workload bị admission/quota từ chối; RBAC denied cho caller có thể được ghi trong audit hơn là Kubernetes Event. Không mặc định “không có Event” nghĩa là không có lỗi authorization.

### 14.4. Đọc ClusterRoleBindings với owner, không tự xóa

Nếu `can-i` báo quyền **nhiều hơn Role lab**:

1. Tìm các ClusterRoleBindings gắn trực tiếp username/ServiceAccount hoặc groups của identity.
2. Tìm RoleBindings cùng namespace và các subject group rộng.
3. Nếu binding trỏ ClusterRole, đọc rules hiện tại và aggregationRule nếu có.
4. Kiểm authorizer modes khác RBAC và provider-managed grants nếu cluster sử dụng.
5. Lập báo cáo permission provenance: **quyền X đến từ Binding Y/Role Z**, owner và lý do.
6. Đề xuất thu hồi/chuyển scope sau khi đánh giá ảnh hưởng workloads, không xóa tài nguyên hệ thống ngẫu nhiên.

### 14.5. Không coi mọi `403` là do RBAC

Một số `403` đến từ admission webhooks, API proxy, cloud IAM hoặc application endpoint khác. Dựa vào **URL đang gọi và error message đầy đủ**:

- `Forbidden: User "..." cannot ... resource ...`: thường từ authorization.
- `admission webhook ... denied the request`: policy admission sau authorization.
- `AccessDenied` từ object storage: cloud IAM, không phải Kubernetes RBAC.
- HTTP 403 từ API đặt sau Ingress: application/Gateway auth, không phải kube-apiserver.

Không xử lý lỗi ứng dụng bằng việc cấp `cluster-admin` cho ServiceAccount: có thể mở một rủi ro mới mà chẳng sửa nguyên nhân.

## 15. Case study 1 — Dashboard được cấp wildcard rồi tự đọc CRD chứa credentials

**Bối cảnh:** team phát triển dashboard ban đầu chỉ đọc Pods. Để tránh phải sửa Role mỗi lần cập nhật, họ có ClusterRole:

~~~yaml
# CẤU HÌNH RỦI RO, KHÔNG ÁP DỤNG.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: dashboard-unrestricted-reader
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["get", "list", "watch"]
~~~

ClusterRole này được bind toàn cluster. Sau đó platform thêm CRD `DatabaseConnection` trong API group `database.example.io`. Custom resource chứa connection URL và một trường cấu hình nhạy cảm. Vì wildcard, dashboard ServiceAccount có thể có quyền đọc CRD **mà RBAC manifest chưa từng được sửa**.

### Đánh giá

Sai lầm nằm ở “quyền đọc thì an toàn” và “wildcard chỉ bao phủ các resources hiện tại”. Nếu một CRD lưu dữ liệu nhạy cảm, quyền `get/list` đủ để làm lộ dữ liệu.

Thiết kế thay thế:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: dashboard-pod-reader
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

Nếu dashboard chỉ phục vụ team-a, dùng **RoleBinding ở team-a** tới ClusterRole này, không dùng ClusterRoleBinding. Nếu cần multi-namespace, cấp ở từng namespace được duyệt hoặc thiết kế platform read-only audit identity với phạm vi rõ.

**Bài học:** wildcard trên read roles là **future privilege creep**; phải review khi API/CRD ecosystem thay đổi.

## 16. Case study 2 — Quyền deploy được hiểu nhầm là “không thể đọc Secret”

**Bối cảnh:** một developer không có `get secrets` nhưng được phép `create deployments` và `create pods` trong cùng namespace với ServiceAccount vận hành database. Team tin rằng Secrets được bảo vệ vì `kubectl get secrets` của developer trả Forbidden.

### Đường rủi ro

Quyền tạo Pod hoặc chỉnh Pod template có thể dẫn đến một Pod được tạo với Secret mount hoặc sử dụng ServiceAccount có quyền cao, nếu admission không hạn chế. Developer có thể tương tác với Pod được tạo theo các phương án mà các permissions khác cho phép hoặc khiến workload chủ động gửi dữ liệu tới một đích nào đó.

**Không cần thử truy xuất Secret thật** để xác nhận mô hình rủi ro; nguyên tắc RBAC/Pod security cho thấy thiếu `get secrets` không phải boundary hoàn chỉnh nếu cùng identity có quyền workload creation.

### Thiết kế phù hợp

- Đặt Secrets/serviceAccounts nhạy cảm trong namespace/trust boundary không dùng chung với untrusted workload creators.
- Hạn chế quyền deploy vào namespace production theo CI/CD identity có owner, review.
- Dùng admission policy để kiểm allowed ServiceAccount, Secret mounts, image/privilege constraints theo yêu cầu.
- Dùng short-lived tokens, Workload Identity và RBAC tối thiểu cho runtime ServiceAccounts.
- Kiểm deploy permissions cùng với `pods/exec`, `serviceaccounts/token` và khả năng sửa mutating webhooks.

**Bài học:** phân quyền tối thiểu phải đánh giá **quyền gián tiếp**, không chỉ câu hỏi “có get secrets hay không?”.

## 17. Case study 3 — Một RoleBinding cấp đúng quyền, nhưng `kubectl auth can-i` trả thêm quyền

**Bối cảnh:** một Role cho `list pods` trong namespace `reports` được bind vào ServiceAccount `reports-observer`. Reviewer viết negative test `can-i list secrets --as=...` và thấy `yes`.

Nhóm ban đầu nghi Role mới sai, nhưng Role chỉ có:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
~~~

### Điều tra

Khi rà ClusterRoleBindings, platform phát hiện một ClusterRoleBinding cũ cấp quyền rộng cho nhóm `system:serviceaccounts`. ServiceAccount được xác thực thực tế thuộc nhóm đó nên hưởng quyền qua Binding ngoài namespace. Role mới không gây ra `list secrets`, nhưng **cũng không có cách deny** quyền từ Binding cũ.

### Bài học

- Tính **hợp** của mọi allow grants quyết định quyền.
- Khi kiểm thử với `--as`, bảo đảm truyền/đánh giá groups phù hợp và quyền impersonate hợp lệ; trong trường hợp phức tạp, dùng in-Pod test bằng credential của chính ServiceAccount như lab.
- Thu hồi quyền đúng **nguồn grant rộng** có owner, không chỉnh Role hẹp thành cấu hình khác.
- Kiểm permissions định kỳ, nhất là khi nhóm hệ thống/IdP membership hoặc aggregated roles thay đổi.

## 18. Case study 4 — Developer được quyền sửa Role rồi bị chặn bởi escalation protection

**Bối cảnh:** một user có quyền tạo RoleBinding và update Role trong namespace lab. Họ thử bổ sung rule `get secrets` cho một Role, nhưng API server từ chối vì caller chưa có quyền tương ứng.

### Phân tích

Kubernetes có các cơ chế ngăn một người tự cấp quyền mạnh hơn quyền họ sở hữu thông qua việc tạo/sửa Roles hoặc Bindings, trừ khi có grants đặc biệt như `escalate`/`bind`. Đây là hành vi bảo vệ đúng.

**Cách xử lý đúng:**

1. Xác định nhu cầu `get secrets` có thực sự cần không; nhiều app chỉ cần mounted Secret, không cần API list/get.
2. Nếu cần, security/platform owner review phạm vi object/verb, chọn Role phù hợp hoặc `resourceNames` nếu có thể.
3. Đánh giá người có quyền sửa Role/Binding và quyền workload creation khác, không chỉ rules trực tiếp.
4. Không cấp `escalate` hay `bind` wildcard để bỏ qua lỗi.

**Bài học:** một lỗi `attempting to grant RBAC permissions not currently held` không phải dấu hiệu Kubernetes “bị hỏng”. Đó thường là thông báo rằng **đang vượt giới hạn cấp quyền** và cần người có thẩm quyền duyệt.

## 19. Case study 5 — CI/CD cần đổi image nhưng nhận quyền chỉnh mọi Secret

**Bối cảnh:** pipeline triển khai chỉ cần cập nhật `spec.template.spec.containers[].image` của Deployment `orders-api`. Role được cấp:

~~~yaml
# PHẢN VÍ DỤ — không nên cấp cho pipeline đơn nhiệm.
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["create", "update", "patch", "delete"]
~~~

Với wildcard, pipeline có thể sửa/xóa nhiều namespaced resources khác, tác động Secrets/ConfigMaps/ServiceAccounts/NetworkPolicies và custom resources. Ngay cả khi chỉ cấp `patch deployments`, **RBAC không tự giới hạn patch đến trường image**.

### Thiết kế thay thế

Nếu pipeline chỉ sửa một Deployment đã tồn tại và dùng API patch:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: patch-orders-deployment
  namespace: orders
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch"]
~~~

**Giới hạn của mẫu này:** người có quyền `patch` Deployment `orders-api` vẫn có thể patch **nhiều trường** của Deployment, không chỉ image. Nếu yêu cầu “chỉ cập nhật image X”, cần **admission policy, CI signing/provenance, field restrictions trong release workflow** hoặc cơ chế GitOps duyệt patch riêng.

Thêm guardrails:

- Dùng pipeline identity riêng, token ngắn hạn và release approvals.
- Không chạy pipeline với ServiceAccount runtime có quyền đọc dữ liệu.
- Kiểm soát allowed images, ServiceAccount names và volumes qua admission.
- Audit release diffs và định kỳ kiểm quyền theo workload.

**Bài học:** least privilege trong RBAC giới hạn resource/verb/name, **không tự giới hạn những field được sửa bên trong object**.

## 20. Runbook triển khai và duy trì RBAC quyền tối thiểu

### Bước 1 — Xác định actor và trust boundary

Người gọi là human user qua IdP, ServiceAccount của Pod, pipeline deploy, controller/operator hay node? Xác minh danh tính thật bằng authentication/`whoami`, không dựa vào tên context. Xác định namespace, nhóm ứng dụng, dữ liệu, ServiceAccounts mạnh và các controllers có liên quan.

### Bước 2 — Thu thập nhu cầu API từ workflow thực

Đọc yêu cầu feature và API calls qua test/audit được phê duyệt. Lập ma trận actor → verb → API group → resource/subresource → namespace/object name. Phân biệt `get` một object với `list/watch`, `pods` với `pods/log`, `deployments` với `deployments/scale`. Không bắt đầu bằng `verbs: ["*"]`.

### Bước 3 — Chọn scope hẹp nhất

Nếu actor chỉ cần resources trong namespace `orders`, tạo `Role` + `RoleBinding` trong `orders`. Nếu nhiều namespaces dùng chung rule, có thể dùng `ClusterRole` template nhưng **bind bằng các RoleBindings** ở namespaces được duyệt. Chỉ dùng ClusterRoleBinding khi quyền **thực sự cần ở cluster scope** và có review.

### Bước 4 — Tách quyền theo hành động và độ nhạy cảm

Giữ read-only metadata, logs, exec/debug, deployments modify, secret read, identity/token management và cluster guardrails thành các phân nhóm độc lập. Đừng cho một dashboard quyền CI/CD; đừng cho app runtime quyền thay RoleBindings.

### Bước 5 — Loại wildcard và kiểm tra subresources

Review từng `apiGroups`, `resources`, `verbs`. Đặc biệt tránh `["*"]` ở những trục có thể tự mở quyền với CRD mới. Chỉ định `resourceNames` khi đối tượng có tên cố định và API verb có thể được ràng buộc an toàn. Kiểm `nonResourceURLs` riêng nếu có.

### Bước 6 — Đánh giá indirect escalation

Kiểm actor có:

~~~text
get/list/watch secrets
create/patch pods hoặc deployments/jobs
pods/exec, pods/attach, pods/portforward
pods/ephemeralcontainers
serviceaccounts/token
create/update roles, rolebindings, clusterroles, clusterrolebindings
bind, escalate, impersonate
modify admission/CRD/namespace security labels
~~~

Không coi việc thiếu `get secrets` là đủ nếu actor có thể tạo Pod mount Secrets hoặc sử dụng một ServiceAccount có quyền cao.

### Bước 7 — Review toàn bộ grants và groups

Xem tất cả RoleBindings/ClusterRoleBindings áp dụng trực tiếp và qua groups. Kiểm `system:authenticated`, `system:serviceaccounts`, IdP groups, aggregated roles và default role updates. Nếu cluster có authorization webhook/managed IAM, xác minh thêm các nguồn grant liên quan.

### Bước 8 — Tạo manifest có owner và nguồn GitOps rõ

Mỗi Role/Binding cần tên rõ chức năng, scope đúng, chủ sở hữu, review, lý do tồn tại và test cases. Lưu dưới GitOps với code review, tránh patch trực tiếp ngoài ý định rồi để controller tự hoàn nguyên.

### Bước 9 — Kiểm thử cả được phép và bị cấm

Positive test: thao tác feature cần chạy được. Negative test: Secrets, exec, mutate, cluster nodes, token minting và role management phải bị chặn nếu không cần. Nếu dùng impersonation, phải có quyền hợp lệ và kiểm groups phù hợp; nếu không, dùng Pod test với chính credential của ServiceAccount theo mô hình **không in token** trong lab.

### Bước 10 — Rollout theo namespace/canary

Triển khai thay đổi ở staging/canary, theo dõi Forbidden/error rate, controller readiness, audit log và application SLO. Khi **thu hẹp một grant cũ**, xem consumers và hậu quả với các controllers/operator dùng ServiceAccount ấy. Không xóa toàn bộ ClusterRoleBindings làm phương án rollback.

### Bước 11 — Quản lý quyền đặc biệt theo thời hạn

Debug/impersonate/bind/escalate/admin privileges cần approval, session/audit và expiration theo IAM/workflow bên ngoài. RBAC object không có trường TTL chuẩn; nếu dùng automation để thu hồi, kiểm automation thực sự đã chạy.

### Bước 12 — Định kỳ đánh giá drift

Lên lịch rà soát khi có CRD mới, addon upgrade, team đổi quyền, user nghỉ việc, ServiceAccount không còn dùng, RoleBinding stale, default/aggregated ClusterRole thay đổi hoặc cluster nâng cấp. Quyền ít dòng hôm nay có thể rộng hơn sau sáu tháng nếu bạn dùng wildcard/aggregation mà không kiểm.

### 20.1. Các chỉ số quan sát

| Tín hiệu | Câu hỏi |
| --- | --- |
| Số Role/ClusterRole rules có `*` | Bao nhiêu grant dễ tăng quyền theo thời gian? |
| Số ClusterRoleBindings tới groups rộng | Có quyền cluster-wide không cần thiết? |
| Quyền `get/list secrets` theo actor | Ai có thể đọc sensitive resources? |
| Quyền `create/patch pods/deployments` | Ai có thể chạy workload dưới SA mạnh? |
| Quyền `bind/escalate/impersonate` | Ai có thể cấp hoặc mượn danh tính? |
| RoleBindings không còn chủ sở hữu | Có grants tồn tại sau project/offboarding? |
| Tỷ lệ API 403 do workload | Một quyền cần thiết đang thiếu hay client sai identity? |
| Audit của Role/Binding modifications | Ai vừa thay permission boundary? |
| Token/ServiceAccount usage | Workloads nào còn API token dù không gọi API? |
| Admission deny của workload | Có actor cố tạo Pod vượt security policy không? |

Không đánh giá “RBAC tốt” chỉ từ việc không có `403`. Một cluster cấp quá rộng có thể gần như **không có Forbidden errors** vì mọi thao tác đều được phép — đây không phải bằng chứng least privilege.

## 21. Câu hỏi tự kiểm tra

**1. Kubernetes RBAC có rule `deny` để ghi đè một RoleBinding khác không?**  
Không. RBAC cho các quyền allow cộng dồn; muốn thu hồi cần sửa nguồn grant tương ứng.

**2. Vai trò `Role` khác `ClusterRole` thế nào?**  
Role là namespaced và chứa rules dùng ở namespace; ClusterRole cluster-scoped, có thể dành cho cluster resources hoặc tái sử dụng rules qua RoleBinding ở một namespace.

**3. Một ClusterRole được bind bằng RoleBinding ở team-a có cấp quyền list Pods mọi namespace không?**  
Không. Với namespaced resources, quyền chỉ nằm trong namespace của RoleBinding team-a.

**4. Dùng ClusterRoleBinding cho một group đọc Pods sẽ tác động thế nào?**  
Nếu ClusterRole cho `list pods`, group có quyền tương ứng ở mọi namespace (trừ các hạn chế khác của authorization chain).

**5. `apiGroups: [""]` có đồng nghĩa tất cả API groups không?**  
Không. `""` là core API group; wildcard `"*"` mới là mọi API groups.

**6. Vì sao `verbs: ["*"]` nguy hiểm?**  
Nó có thể bao gồm update/patch/delete/create và các verbs nhạy cảm trên resources được chọn, không chỉ đọc.

**7. Một Role có `apiGroups:["*"], resources:["*"], verbs:["get","list"]` có an toàn vì chỉ đọc không?**  
Không mặc định. Nó có thể đọc Secrets, logs/custom resources và CRDs bổ sung sau này.

**8. Có quyền `get pods` thì tự được `get pods/log` không?**  
Không. Subresource `pods/log` là permission riêng.

**9. Tại sao `pods/exec` nhạy cảm?**  
Có thể chạy lệnh trong container, tác động runtime và đọc các mounted credentials/data tùy process permissions.

**10. `create pods` có thể gây rủi ro đọc Secret dù thiếu `get secrets` không?**  
Có. Người tạo Pod có thể cấu hình Pod mount Secret cùng namespace theo mô hình Kubernetes, trừ các guardrails bổ sung.

**11. Một caller có thể tạo Pod chạy với ServiceAccount mạnh hơn bản thân không?**  
Có thể nếu có quyền tạo/chỉnh workload và không có admission/policy giới hạn ServiceAccount usage; cần threat model riêng.

**12. `serviceaccounts/token` cần lưu ý điều gì?**  
Verb `create` trên subresource này có thể cho tạo TokenRequest để lấy credential cho ServiceAccount, rất nhạy cảm.

**13. `bind` và `escalate` có giống `create rolebindings` không?**  
Không. Đây là quyền đặc biệt liên quan bypass các kiểm tra escalation/binding; phải đánh giá riêng.

**14. `impersonate` được cấp rộng có thể dẫn tới chuyện gì?**  
Caller có thể yêu cầu thực thi dưới danh tính khác, mở đường leo thang nếu impersonate user/group đặc quyền.

**15. RoleBinding chỉ ghi subject ServiceAccount name, không namespace, có luôn đúng không?**  
ServiceAccount subject cần namespace phù hợp; nhập sai namespace có thể trỏ nhầm hoặc không match identity cần cấp.

**16. `resourceNames` có thể giới hạn mọi thao tác `create` bằng tên object không?**  
Không. `create` và `deletecollection` không được hạn chế bằng `resourceNames` như một hàng rào tên chuẩn.

**17. `list/watch` kết hợp `resourceNames` cần chú ý gì?**  
Request phải có field selector `metadata.name` phù hợp; nếu không có thể bị RBAC từ chối.

**18. Một Role có `get configmaps` và `resourceNames:["app-settings"]` cho phép đọc ConfigMap nào?**  
Chỉ `app-settings` nếu API request phù hợp và không có grant khác; không cho list toàn namespace.

**19. Default ClusterRole `view` có luôn giữ nguyên quyền sau khi cài CRD mới không?**  
Không. Aggregated ClusterRole có thể nhận thêm rules từ các roles gắn nhãn aggregation.

**20. Vì sao không nên sửa thủ công `rules[]` của ClusterRole có aggregationRule?**  
Controller có thể quản lý/ghi đè effective rules; phải sửa đúng nguồn aggregate/labels với owner.

**21. `kubectl auth can-i --list` có chứng minh mọi đường privilege escalation đều bị chặn không?**  
Không. Nó không đủ mô tả indirect capabilities như Pod creation, admission policies hoặc các authorizer khác.

**22. `kubectl auth whoami` cho biết tên user trong kubeconfig hay identity API server nhận?**  
Theo API SelfSubjectReview khi hỗ trợ, nó cho identity mà API server đã xác thực; alias trong kubeconfig không bắt buộc trùng.

**23. Có thể xem `403 Forbidden` là lý do tự động thêm `verbs:["*"]` không?**  
Không. Phải xác định verb/resource/subresource/API group và identity thực, rồi chỉ cấp quyền cần thiết sau review.

**24. RBAC có giới hạn một người chỉ thay field image của Deployment không?**  
Không ở mức field chuẩn. `patch deployments` có thể sửa những field khác; cần admission/release workflow restrictions.

**25. Về bảo mật, `get secrets` và `get pods` có độ nhạy giống nhau không?**  
Không. Secret data thường chứa credentials; nhưng Pod spec/logs vẫn có thể chứa thông tin nhạy cảm và cần review.

**26. Tạo ServiceAccount và Role đã đủ cấp quyền chưa?**  
Chưa. Cần RoleBinding/ClusterRoleBinding phù hợp trỏ Role/ClusterRole và subject.

**27. Vì sao nên tắt automountServiceAccountToken khi app không gọi Kubernetes API?**  
Để không tự đưa bearer credential vào container không cần, giảm blast radius khi app bị compromise.

**28. Một RoleBinding bị xóa nhưng SA vẫn `can-i list secrets=yes` có thể vì sao?**  
Có nguồn grant khác như ClusterRoleBinding tới SA hoặc các groups mặc định/IdP, hoặc authorizer khác.

**29. Tại sao RoleRef của RoleBinding cần kế hoạch khi thay đổi?**  
`roleRef` là immutable; thường phải thay Binding qua thao tác tạo/xóa theo workflow được duyệt.

**30. RBAC có cấp quyền truy cập database qua cloud IAM hoặc quyền HTTP business endpoint không?**  
Không. Đó là cloud IAM/application authorization, là các lớp khác.

**31. Có nên dùng nhóm `system:authenticated` cho quyền đọc Secret của namespace?**  
Không. Nó có thể bao trùm mọi authenticated identities và làm lộ credential.

**32. Khi can-i trả `no` cho Pod SA, có nên xóa Pod rồi thử lại ngay không?**  
Không cần mặc định. Kiểm RBAC bindings/identity/token/audience; Pod recreation không tự sửa authorization rule sai.

## 22. Checklist cuối bài và tài liệu tham khảo

| Câu hỏi review | Kết quả mong muốn |
| --- | --- |
| Identity nào thực sự gọi API? | Username/groups/ServiceAccount được xác minh |
| Workload có cần token Kubernetes API? | Nếu không, automount false |
| Quyền xuất phát từ đâu? | Role/ClusterRole + binding + mọi grants khác |
| Namespace nào? | RoleBinding theo đúng namespace dữ liệu |
| Có quyền toàn cluster cần thiết không? | ClusterRoleBinding chỉ cho chức năng thật sự cần |
| API groups có rõ ràng? | Liệt kê groups, dùng `""` cho core |
| Resources/subresources có cụ thể? | Không mặc định `resources:["*"]` |
| Verbs có vừa đủ? | Không mặc định `verbs:["*"]` |
| Có `resourceNames` khi phù hợp? | Chỉ dùng với verbs/rules hỗ trợ |
| Có wildcard ngầm sau upgrade/CRDs? | Audit role + aggregates sau thay đổi cluster |
| Có đọc Secrets/logs/CRDs nhạy cảm? | Phân loại dữ liệu, duyệt quyền riêng |
| Có tạo/chỉnh Pod hoặc Deployment? | Đánh giá Secret mount và ServiceAccount indirect escalation |
| Có `pods/exec`/debug subresources? | Quyền tạm, phê duyệt/audit |
| Có `serviceaccounts/token`? | Chỉ actor có nhu cầu TokenRequest được duyệt |
| Có `bind/escalate/impersonate`? | Review platform/security và scope hẹp |
| Có subject group quá rộng? | Tránh `system:authenticated`/`system:serviceaccounts` nếu không cần |
| Có Role/Binding trùng lặp hoặc stale? | Ghi owner, xóa sau review/impact |
| Có GitOps reconciliation? | Sửa source-of-truth, không bị controller ghi đè |
| Có test allow? | Feature yêu cầu vẫn hoạt động |
| Có test deny? | Secret/exec/mutate/cluster actions không được phép khi không cần |
| Có admission/network/cloud policy liên quan? | Defense-in-depth được kiểm tra riêng |
| Có quy trình credential rotation/offboarding? | Token ngắn hạn, owner và revoke theo cơ chế |
| Có cảnh báo permission drift? | Audit sau cài CRD/add-on và theo lịch |

Tài liệu chính thức để kiểm chứng theo **phiên bản Kubernetes, authentication/authorization mode và add-ons của cluster**:

- [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role/ClusterRole/Bindings, rules, wildcard, aggregated roles, privilege escalation prevention.
- [Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) — các authorization modes và API request decisions.
- [Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — danh tính users/groups/ServiceAccounts.
- [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity, projected tokens và quyền truy cập.
- [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — automount và token projection.
- [Using Authorization (kubectl auth can-i)](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) — kiểm quyền thực tế và impersonation.
- [API Access Control](https://kubernetes.io/docs/concepts/security/controlling-access/) — authentication, authorization và admission.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — giới hạn Pod security khác với RBAC.
- [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — ràng buộc object field/policy khi RBAC không đủ.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — phân đoạn network, không thay Kubernetes RBAC.
- [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — theo dõi API request identity, verb và authorization outcome.
- [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) — API groups/CRDs và vì sao wildcard role có thể mở rộng theo thời gian.

**Kết luận:** RBAC trong Kubernetes không có deny rules để bù cho những quyền đã cấp quá rộng. Thiết kế **least privilege** phải xuất phát từ **identity, verb, API group, resource/subresource, scope và nhu cầu nghiệp vụ thực**, sau đó kiểm tra **tất cả Bindings** và những đường **leo thang gián tiếp** qua Pods, Secrets, ServiceAccounts, token minting, debugging và RBAC management. `apiGroups: ["*"]`, `resources: ["*"]` và `verbs: ["*"]` có thể mở quyền không chủ ý cả **trong tương lai khi CRD mới xuất hiện**. Hãy ưu tiên RoleBinding trong namespace, ServiceAccount tách theo nhiệm vụ, credential ngắn hạn, admission/network guardrails phù hợp, kiểm thử allow/deny và audit liên tục. Khi cần mở rộng quyền, **thêm đúng permission còn thiếu sau review**, không chuyển sang wildcard để làm lỗi biến mất.






