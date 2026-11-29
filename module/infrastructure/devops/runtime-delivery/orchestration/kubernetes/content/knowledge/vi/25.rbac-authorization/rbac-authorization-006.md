# Kiểm tra quyền hiệu lực bằng kubectl auth can-i và cơ chế đánh giá truy cập

Khi một ứng dụng Kubernetes báo `Forbidden` lúc đọc ConfigMap, hoặc một pipeline CI không thể cập nhật Deployment, câu hỏi thường xuất hiện là: **“Tài khoản này thực sự được phép làm gì?”** Đọc một `Role` riêng lẻ không đủ để trả lời. Quyền có thể đến từ nhiều `RoleBinding`, `ClusterRoleBinding`, các `ClusterRole` được tổng hợp, hoặc từ cơ chế authorization khác mà API server đang sử dụng. Ngược lại, việc một quyền được cho phép cũng **không bảo đảm thao tác sẽ thành công**: admission, schema, quota, đối tượng không tồn tại, NetworkPolicy hoặc controller đều có thể khiến yêu cầu thất bại ở bước tiếp theo.

Lệnh **`kubectl auth can-i`** giúp gửi một câu hỏi authorization đến Kubernetes API server: *với danh tính và thuộc tính yêu cầu này, hành động có được cho phép tại thời điểm kiểm tra hay không?* Nó là công cụ quan trọng để kiểm chứng quyền **hiệu lực**, chẩn đoán lỗi `403 Forbidden`, review phạm vi ServiceAccount và thử quy tắc **least privilege** trước khi giao pipeline cho đội ứng dụng.

Bài học thuộc chương **Phân quyền RBAC** trong mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Theo phạm vi mô-đun, người học nắm cách Kubernetes điều phối Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, giám sát và khắc phục sự cố workload dựa trên **trạng thái mong muốn** và **vận hành an toàn**. Bài này tập trung vào **cơ chế đánh giá quyền API và cách kiểm tra quyền có phương pháp**, không phải cách tự nâng quyền khi gặp lỗi.

**Mục tiêu sau bài học:**

1. Phân biệt authentication, authorization, admission và kết quả xử lý API request.
2. Hiểu `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding` và cách RBAC cộng dồn các quyền cho phép.
3. Dùng `kubectl auth can-i` để kiểm tra đúng **verb, API group, resource, subresource, resource name, namespace** và non-resource URL.
4. Kiểm tra quyền của **danh tính hiện tại** và của **ServiceAccount** bằng impersonation **chỉ khi được ủy quyền**.
5. Biết giới hạn của `kubectl auth can-i --list`, `resourceNames`, các authorizer ngoài RBAC và kết quả kiểm tra tại một thời điểm.
6. Phân biệt các thao tác gần giống nhau: `get` khác `list`, `pods` khác `pods/log`, `create pods/exec` khác `get pods`, và `patch deployments` khác `update deployments/scale`.
7. Thực hành trên namespace sandbox với một ServiceAccount và một Role chỉ đọc; kiểm tra cả quyền được phép và quyền bị từ chối **mà không tạo token hoặc thực thi lệnh đặc quyền**.
8. Xây dựng runbook kiểm tra quyền thực tế, khắc phục lỗi `401`/`403` và quản lý RBAC bằng GitOps, audit, review.

## 1. Kubernetes xử lý một API request như thế nào?

Khi bạn chạy `kubectl get pods`, Kubernetes API server không chỉ “tìm một Role có chữ get”. Yêu cầu trải qua các lớp logic:

```mermaid
flowchart TD
    REQ["Client gửi HTTPS request tới API server"] --> AUTHN{"Authentication hợp lệ?"}
    AUTHN -- "Không" --> E401["401 hoặc từ chối xác thực"]
    AUTHN -- "Có" --> ID["User, groups, UID, extras"]
    ID --> AUTHZ{"Authorization: hành động được phép?"}
    AUTHZ -- "Không" --> E403["403 Forbidden"]
    AUTHZ -- "Có" --> ADMISSION{"Admission có áp dụng?"}
    ADMISSION -- "Bị từ chối" --> REJECT["Request bị từ chối sau authorization"]
    ADMISSION -- "Được phép / không áp dụng" --> VALID["Validation, storage và xử lý API"]
    VALID --> RESULT["Thành công hoặc lỗi tài nguyên/backend"]
```

Sơ đồ mang tính khái niệm. Thứ tự chi tiết các thành phần API server có thể phụ thuộc loại request, nhưng điểm cần nhớ là **quyền được phép chỉ là một điều kiện cần**, không phải bảo đảm yêu cầu sẽ hoàn tất.

### 1.1. Authentication: “Bạn là ai?”

Danh tính có thể đến từ:

- Credential trong `kubeconfig` của người vận hành, ví dụ client certificate hoặc cơ chế đăng nhập tổ chức.
- ServiceAccount token do workload dùng để gọi Kubernetes API.
- Một cơ chế xác thực khác mà cluster được cấu hình.

Kết quả authentication thường cung cấp **username** và **groups** cho authorization. Ví dụ identity ServiceAccount có dạng:

```text
system:serviceaccount:shop:deployment-reader
```

Trong đó `shop` là namespace và `deployment-reader` là tên ServiceAccount. Danh tính này không tự có quyền chỉ vì tên chứa `reader`.

### 1.2. Authorization: “Bạn được làm việc đó không?”

Authorization đánh giá một yêu cầu với các thuộc tính như:

```text
identity:      system:serviceaccount:shop:deployment-reader
verb:          get
API group:     apps
resource:      deployments
subresource:   (không có)
namespace:     shop
resource name: order-api
```

Một yêu cầu khác có `verb=patch` hoặc `resource=deployments/scale` có thể cho kết quả khác hoàn toàn. **Authorization xét yêu cầu cụ thể**, không phải nhãn “người này có quyền đọc Kubernetes”.

### 1.3. Admission và những lỗi xuất hiện sau authorization

Giả sử `kubectl auth can-i create pods -n shop` trả `yes`. Điều đó không bảo đảm bạn có thể tạo bất kỳ Pod nào:

- **Pod Security Admission** có thể từ chối Pod dùng `privileged` hoặc `hostPath` không phù hợp.
- ValidatingAdmissionPolicy/webhook có thể chặn image, label hoặc ServiceAccount trái chính sách.
- `ResourceQuota` có thể ngăn thêm CPU/memory/PVC.
- Manifest có thể sai schema hoặc sai immutable field.
- Scheduler có thể để Pod `Pending` vì thiếu node hoặc taints.
- Image pull, PVC mount, CNI hoặc readiness có thể thất bại sau khi Pod đã được tạo.

Lệnh `can-i` **không thực thi thao tác đích**, nên nó không kiểm chứng tất cả lớp trên.

### 1.4. Phân biệt ba nhóm lỗi phổ biến

| Dấu hiệu | Hướng điều tra đầu tiên |
| --- | --- |
| `401 Unauthorized` | Credential thiếu/không hợp lệ, token hết hạn, issuer/audience, kubeconfig |
| `403 Forbidden` | RBAC/authorizer, namespace, verb, API group, resource/subresource/name |
| `yes` từ `can-i` nhưng tạo resource thất bại | Admission, schema, quota, object state, backend, controller hoặc race |

Trong thực tế, một lỗi được trình bày không giống chính xác mã HTTP cũng có thể xuất hiện do proxy hoặc client library. Luôn đọc **message gốc** và ngữ cảnh request.

## 2. Bốn đối tượng RBAC cốt lõi

Kubernetes RBAC dùng bốn loại tài nguyên chính:

| Đối tượng | Phạm vi object | Mục đích |
| --- | --- | --- |
| `Role` | **Namespaced** | Tập rule cho resource trong một namespace |
| `ClusterRole` | **Cluster-scoped** | Tập rule có thể dùng ở cấp cluster hoặc tái sử dụng trong namespace |
| `RoleBinding` | **Namespaced** | Gán Role **hoặc ClusterRole** cho subjects trong **namespace của RoleBinding** |
| `ClusterRoleBinding` | **Cluster-scoped** | Gán ClusterRole ở phạm vi cluster theo quyền tương ứng |

### 2.1. Role chỉ mô tả quyền, không tự cấp quyền

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

Rule trên định nghĩa một tập hành động, nhưng **không ai tự được cấp** chỉ nhờ `Role` tồn tại. Phải có `RoleBinding` phù hợp mới gán rule cho người dùng/nhóm/ServiceAccount.

### 2.2. RoleBinding gán rule cho một subject

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-pod-observer
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: app-observer
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

Kết quả: ServiceAccount `shop/app-observer` có thể đọc danh sách và xem Pod **trong namespace `shop`**, tùy các cơ chế authorization khác và trạng thái request.

**`roleRef` của RoleBinding có thể trỏ tới ClusterRole**, nhưng quyền namespaced vẫn chỉ được gán trong namespace của RoleBinding. Đó là cách tái sử dụng một bộ rule chuẩn ở nhiều namespace mà không cấp quyền toàn cluster.

### 2.3. ClusterRoleBinding có phạm vi rộng hơn

Một `ClusterRoleBinding` tới ClusterRole có thể cấp quyền đối với resource ở **nhiều namespace** và/hoặc **resource cấp cluster**, tùy rules.

Ví dụ, ClusterRole cho phép `list pods`, khi được gán bởi ClusterRoleBinding, có thể cho phép `list pods --all-namespaces`. Nếu cùng ClusterRole được gán qua **RoleBinding trong `shop`**, nó không tự cấp quyền list pods ở `billing`.

**Không tạo ClusterRoleBinding để chữa lỗi thiếu quyền ở một namespace** khi RoleBinding là đủ. Đây là một nguyên nhân phổ biến gây vượt quyền trong hệ thống multi-tenant.

### 2.4. Subjects gồm User, Group, ServiceAccount

`RoleBinding.subjects` có thể tham chiếu:

- `User`: tên danh tính được hệ thống authentication đưa vào.
- `Group`: nhóm do authentication cung cấp.
- `ServiceAccount`: danh tính workload namespaced.

Một vài nhóm hệ thống cần nhận diện cẩn thận:

```text
system:authenticated
system:serviceaccounts
system:serviceaccounts:shop
```

Gán một ClusterRole rộng cho `system:authenticated` hoặc `system:serviceaccounts` có thể mở quyền tới **rất nhiều danh tính**. Không dùng chúng như nhóm “người dùng thử” khi chưa đánh giá blast radius.

## 3. Các thuộc tính quyền cần khớp khi dùng `can-i`

Để một kết quả kiểm tra có ý nghĩa, phải hỏi **đúng request** mà client thực tế gửi.

### 3.1. API group

| Resource | API group | Dạng thường dùng trong kiểm tra |
| --- | --- | --- |
| `pods`, `services`, `configmaps`, `secrets` | Core group `""` | `pods`, `secrets` |
| `deployments`, `statefulsets`, `daemonsets` | `apps` | `deployments.apps` |
| `jobs`, `cronjobs` | `batch` | `jobs.batch` |
| `networkpolicies` | `networking.k8s.io` | `networkpolicies.networking.k8s.io` |
| `roles`, `rolebindings` | `rbac.authorization.k8s.io` | `roles.rbac.authorization.k8s.io` |
| `horizontalpodautoscalers` | `autoscaling` | `horizontalpodautoscalers.autoscaling` |
| Custom resource | API group của CRD đã cài | `plural.group.example` |

**Không giả định mọi object đều thuộc core group `""`.** Khi không chắc resource nào được server hỗ trợ, dùng lệnh discovery chỉ đọc:

```bash
kubectl api-resources
kubectl api-resources --api-group=apps
kubectl api-versions
```

Discovery có thể bị giới hạn bởi quyền hoặc tình trạng API aggregation. Không đọc tài nguyên nhạy cảm chỉ để tìm schema; `kubectl explain` cũng hữu ích khi được phép.

### 3.2. Verb

RBAC `verbs` thường gồm:

```text
get, list, watch, create, update, patch, delete, deletecollection
```

Một số verb đặc biệt như `impersonate`, `bind`, `escalate` có vai trò riêng trong bảo mật quyền.

**Các verb không đồng nghĩa:**

- `get pods` với tên Pod là truy vấn một object; `list pods` là truy vấn một tập Pod.
- `watch pods` thường dùng theo dõi cập nhật liên tục; `get` không tự cấp `watch`.
- `patch deployments` khác `update deployments` về hành động API.
- `delete pods` khác `deletecollection pods`.
- `create pods` không tự cấp `create pods/exec`.

### 3.3. Resource và subresource

Kubernetes có những subresource mà RBAC đánh giá riêng, ví dụ:

```text
pods/log
pods/exec
pods/portforward
pods/status
deployments/scale
deployments/status
serviceaccounts/token
```

Một rule `resources: ["pods"]` **không tự cấp** quyền `pods/log`, `pods/exec` hoặc `pods/portforward`. Đây là yếu tố đặc biệt quan trọng khi thiết kế quyền hỗ trợ debugging.

### 3.4. Namespace và resource name

`namespace` là thuộc tính quyết định với namespaced resources. Ngoài ra, một rule RBAC có thể giới hạn `resourceNames` cụ thể:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
```

Rule này không có nghĩa được `get` mọi ConfigMap trong namespace. Phải xét **tên object** khi kiểm tra. Chi tiết giới hạn list/watch theo tên sẽ được phân tích ở mục 9.

### 3.5. Resource request và non-resource URL

Kubernetes API còn có đường dẫn **không gắn với Kubernetes resource** như một số endpoint discovery/health. RBAC cho chúng thông qua `nonResourceURLs`, ví dụ:

```yaml
rules:
  - nonResourceURLs:
      - /healthz
    verbs:
      - get
```

Đây là **mảnh rule ClusterRole**, không phải manifest hoàn chỉnh. Quyền non-resource URL thường có ý nghĩa ở cấp cluster, không được cấp bằng RoleBinding namespaced như một resource thông thường.

## 4. Cơ chế đánh giá RBAC: cộng dồn allow, không có deny rule chuẩn

Giả sử một ServiceAccount đồng thời được bind:

- Role A: `get/list pods` trong namespace `shop`.
- Role B: `get pods/log` trong namespace `shop`.
- ClusterRole C qua ClusterRoleBinding: `get namespaces` ở phạm vi cluster.

**Quyền RBAC hiệu lực là hợp (union) của các allow phù hợp** với subject, request và phạm vi binding. Việc quyền đến từ nhiều RoleBinding không tạo ra thứ tự ưu tiên “Role sau ghi đè Role trước”.

```mermaid
flowchart TD
    ID["Identity + groups"] --> B1["RoleBinding A: get/list pods trong shop"]
    ID --> B2["RoleBinding B: get pods/log trong shop"]
    ID --> B3["ClusterRoleBinding C: get namespaces"]
    B1 --> UNION["RBAC: hợp các rule allow khớp request"]
    B2 --> UNION
    B3 --> UNION
    UNION --> CHECK{"Có allow phù hợp?"}
    CHECK -- "Có" --> ALLOW["RBAC báo Allow"]
    CHECK -- "Không" --> NO["RBAC không có allow phù hợp"]
```

### 4.1. Không tồn tại một RBAC deny rule để phủ quyết allow

Trong RBAC chuẩn, bạn **không tạo Role với `verbs: ["deny"]`** để thu hồi quyền do một binding khác đã cấp.

Ví dụ:

```text
RoleBinding A → cho phép get secrets
RoleBinding B → chỉ cho phép get pods
```

RoleBinding B **không làm biến mất quyền `get secrets` của A**. Muốn giảm quyền, phải sửa/gỡ **nguồn allow quá rộng**, kiểm tra những binding khác, hoặc dùng cơ chế policy/authorization phù hợp với thiết kế.

### 4.2. Mặc định không được phép nếu không có authorization phù hợp

Khi RBAC không tìm thấy rule phù hợp, nó không tự phát minh allow. Trong cluster dùng RBAC làm authorizer chính, yêu cầu thường bị **từ chối mặc định** nếu không có authorizer nào cho phép.

Nhưng một cluster có thể cấu hình **nhiều authorizer**:

- `Node` authorizer kiểm tra những yêu cầu liên quan danh tính kubelet.
- `RBAC` authorizer xét rules/bindings.
- `Webhook` authorizer hỏi một dịch vụ policy ngoài.
- Các chế độ khác tùy cấu hình API server và phiên bản.

**Không được suy ra kết quả toàn bộ authorization chỉ bằng đọc RoleBinding**, vì những authorizer khác có thể tham gia.

### 4.3. Khi có nhiều authorizer, thứ tự cấu hình có ý nghĩa

Ở mô hình chain authorization của API server, các authorizer được gọi theo **thứ tự cấu hình**; kết quả **Allow** hoặc **Deny** có thể quyết định yêu cầu, còn **NoOpinion** cho phép tiếp tục tới authorizer sau. Nếu không có authorizer nào cho phép, yêu cầu bị từ chối.

Vì vậy:

- **RBAC nội bộ:** hợp các allow matching; **không có deny**.
- **Toàn API server:** không phải phép cộng đơn giản của mọi authorizer trong mọi cấu hình; có thể có explicit deny/decision theo thứ tự.

Khi `can-i` trả `yes` dù bạn không tìm thấy RoleBinding phù hợp, kiểm tra thêm authorizer/policy nền tảng thay vì kết luận lệnh sai.

### 4.4. ClusterRole aggregation làm tăng độ khó khi đọc YAML thủ công

Một ClusterRole có thể được **tổng hợp rule** qua `aggregationRule` và label selector; Kubernetes RBAC controller cập nhật `rules` của ClusterRole đó dựa trên các ClusterRole khác.

Điều đó có nghĩa:

- Một `ClusterRole` bạn đọc có thể chứa nhiều rule không nằm trong manifest ban đầu.
- Một ClusterRole tổng hợp như `view`/`edit` có thể được mở rộng bởi extension/CRD theo cơ chế aggregation phù hợp.
- Quyền hiệu lực có thể thay đổi khi cluster cài thêm tài nguyên/label hoặc cập nhật ClusterRole.

**`kubectl auth can-i` kiểm tra kết quả authorization tại thời điểm gọi**, còn review GitOps/RBAC inventory giúp hiểu **nguồn quyền** và lịch sử thay đổi.

## 5. `kubectl auth can-i`: cú pháp và cách sử dụng

Cú pháp tư duy:

```text
kubectl auth can-i <VERB> <RESOURCE> [--namespace=<NAMESPACE>] [OPTIONS]
```

Ví dụ (chỉ hỏi quyền, **không thao tác lên Pod**):

```bash
kubectl config current-context
kubectl auth can-i get pods -n shop
kubectl auth can-i list pods -n shop
kubectl auth can-i create deployments.apps -n shop
kubectl auth can-i delete namespaces
```

Kết quả thường là:

```text
yes
```

hoặc:

```text
no
```

Đây là **đầu ra có thể có**, không phải kết quả thực từ cluster của người học. Kết quả phụ thuộc danh tính của `kubectl`, ngữ cảnh kubeconfig, RBAC và các authorizer thực tế.

### 5.1. Luôn xác nhận kubeconfig context

```bash
kubectl config current-context
kubectl config view --minify
```

`kubectl config view --minify` giúp xem cluster/user/namespace đang chọn; tránh dùng `--raw` hoặc xuất cấu hình credential ra log/chat. Nếu context trỏ nhầm production, kết quả `can-i` có thể phản ánh quyền của người dùng production chứ không phải sandbox.

### 5.2. Namespace mặc định có thể làm sai kết luận

Hai lệnh sau **không đồng nghĩa**:

```bash
kubectl auth can-i get pods -n shop
kubectl auth can-i get pods -n billing
```

Nếu tài khoản chỉ được RoleBinding ở `shop`, lệnh thứ nhất có thể trả `yes` còn lệnh thứ hai `no`.

Không ghi `-n`, `kubectl` sẽ dùng namespace hiện tại trong kubeconfig hoặc default behavior của client. Vì vậy, khi chụp bằng chứng về RBAC, **ghi namespace tường minh** cho mọi namespaced resource.

### 5.3. Một request cấp cluster không có namespace đích

```bash
kubectl auth can-i get nodes
kubectl auth can-i list namespaces
kubectl auth can-i create clusterroles.rbac.authorization.k8s.io
```

`nodes`, `namespaces` và `clusterroles` là **cluster-scoped resources**. RoleBinding trong `shop` không tự cho phép thao tác cấp cluster.

### 5.4. Kiểm tra quyền trên tất cả namespace

```bash
kubectl auth can-i list pods --all-namespaces
```

Một tài khoản có `list pods` trong **mỗi namespace riêng lẻ** nhờ nhiều RoleBinding không nhất thiết được phép thực hiện **một API request list Pods toàn cluster**. Đó là request khác phạm vi và có thể cần quyền cluster-scoped theo authorization.

**`--all-namespaces` không phải lệnh lặp qua từng namespace rồi hợp kết quả**; hãy diễn giải nó như yêu cầu truy cập danh sách nhiều namespace theo semantics API.

### 5.5. Dùng `--quiet` trong kiểm tra tự động

```bash
if kubectl auth can-i get pods -n shop --quiet; then
  echo "current identity can get pods in shop"
else
  echo "not authorized, or permission check failed"
fi
```

`--quiet` hạn chế output và dùng exit status hữu ích cho script. Tuy nhiên một kiểm tra bị lỗi vì **không kết nối API server** hoặc API review bị từ chối **không nên được tự động diễn giải giống hệt một kết quả `no`**. CI/runbook nên ghi stderr và phân biệt lỗi hạ tầng với quyền bị deny.

## 6. Ma trận kiểm tra quyền thường dùng

Mỗi dòng dưới đây kiểm tra một **hành động API cụ thể**, không thực hiện tác vụ đó.

| Nhu cầu nghiệp vụ | Câu lệnh kiểm tra |
| --- | --- |
| Xem một Pod trong namespace | `kubectl auth can-i get pods -n shop` |
| Liệt kê Pod trong namespace | `kubectl auth can-i list pods -n shop` |
| Watch Pod changes | `kubectl auth can-i watch pods -n shop` |
| Đọc log của Pod | `kubectl auth can-i get pods/log -n shop` |
| Thực hiện exec vào container | `kubectl auth can-i create pods/exec -n shop` |
| Mở port-forward | `kubectl auth can-i create pods/portforward -n shop` |
| Xóa một Pod | `kubectl auth can-i delete pods -n shop` |
| Tạo Deployment | `kubectl auth can-i create deployments.apps -n shop` |
| Patch Deployment | `kubectl auth can-i patch deployments.apps -n shop` |
| Thay đổi scale subresource | `kubectl auth can-i update deployments.apps/scale -n shop` |
| Đọc trạng thái Deployment | `kubectl auth can-i get deployments.apps/status -n shop` |
| Tạo Job | `kubectl auth can-i create jobs.batch -n shop` |
| Đọc Secret | `kubectl auth can-i get secrets -n shop` |
| Liệt kê namespace | `kubectl auth can-i list namespaces` |
| Xem node | `kubectl auth can-i get nodes` |
| Đọc các NetworkPolicy | `kubectl auth can-i list networkpolicies.networking.k8s.io -n shop` |
| Tạo RoleBinding | `kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n shop` |

### 6.1. `get pods` không tự cho phép `kubectl logs`

RBAC:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

đủ cho một số thao tác đọc thông tin Pod, nhưng **không cấp** `get pods/log`:

```bash
kubectl auth can-i get pods -n shop
kubectl auth can-i get pods/log -n shop
```

Một người có thể **xem trạng thái Pod nhưng không xem log**; đây là chính sách hợp lý nếu log có dữ liệu cá nhân, token, thông tin nghiệp vụ hoặc event nhạy cảm.

### 6.2. `create pods/exec` là quyền nhạy cảm

```bash
kubectl auth can-i create pods/exec -n shop
```

Nếu có quyền exec vào Pod, principal có thể **chạy lệnh trong container** theo quyền process/container tương ứng và có thể tiếp cận dữ liệu mà container đang thấy. Vì vậy quyền exec thường **nhạy cảm hơn** quyền `get pods` hoặc `get pods/log`.

Không cấp `pods/exec` đại trà cho tài khoản “chỉ cần debug” khi có thể dùng logs, metrics, traces hoặc một công cụ quan sát ít đặc quyền hơn.

### 6.3. Subresource `scale` không đồng nghĩa patch Deployment spec

```bash
kubectl auth can-i update deployments.apps/scale -n shop
kubectl auth can-i patch deployments.apps -n shop
```

Hai lệnh hỏi về **hai API resource/subresource khác nhau**. Một Role có thể cho phép một controller/CI điều chỉnh số replica mà **không cấp quyền sửa image/env/volume** trong toàn bộ Deployment.

Tuy nhiên nếu cần chạy đúng lệnh `kubectl scale` hoặc dùng một client cụ thể, có thể cần thêm `get` trên target/subresource hoặc cách client đọc object trước khi update; phải xác định API calls mà tool thực hiện, không chỉ kiểm tra một verb.

### 6.4. `kubectl apply` không tương ứng duy nhất một verb

Một người được `patch deployments` nhưng không `create deployments` có thể cập nhật object tồn tại theo một số phương thức, nhưng **không nhất thiết tạo mới được**. `kubectl apply` client-side hoặc server-side có thể gửi những kiểu request khác nhau tùy tình trạng object và phương thức.

Khi thiết kế quyền cho pipeline:

1. Xem pipeline cần **tạo mới**, **patch**, **update**, **get** hay **delete**.
2. Kiểm tra từng verb liên quan trên đúng API group/resource.
3. Dùng staging và **server dry-run** nếu được hỗ trợ để kiểm tra admission/schema.
4. Không cấp `"*"` một cách mù quáng chỉ vì lệnh `apply` hiện lỗi `Forbidden`.

**Ký hiệu wildcard hợp lệ trong RBAC là `"*"`; tránh dùng wildcard trong Role production nếu biết chính xác các verb cần.**

## 7. Kiểm tra danh tính hiện tại và quyền của ServiceAccount

### 7.1. `can-i` mặc định kiểm tra chính người đang gọi

```bash
kubectl auth can-i get pods -n shop
```

Lệnh trên kiểm tra danh tính mà `kubectl` đang dùng trong kubeconfig, **không tự động kiểm tra ServiceAccount của Pod đang chạy**.

Nếu bạn là cluster administrator nhưng workload sử dụng `shop/order-runtime`, việc admin nhận `yes` không chứng minh ứng dụng có quyền đó.

### 7.2. Dùng impersonation khi được phép

Khi bạn có quyền được ủy quyền để impersonate ServiceAccount, có thể dùng:

```bash
kubectl auth can-i get pods -n shop \
  --as=system:serviceaccount:shop:order-runtime

kubectl auth can-i get secrets -n shop \
  --as=system:serviceaccount:shop:order-runtime
```

Đây là **authorization review**, không cần lấy token ServiceAccount ra khỏi Pod và không phải lệnh đọc Secret.

**Điều kiện quan trọng:** impersonation cũng là một quyền nhạy cảm của API server. Nếu người đang gọi không có quyền impersonate identity tương ứng, lệnh có thể thất bại với `Forbidden` **ở bước impersonation**. Không được diễn giải lỗi đó thành “ServiceAccount không có quyền get pods”. Phải nhờ người vận hành được phép kiểm tra hoặc dùng kênh audit đã duyệt.

### 7.3. Quyền phụ thuộc cả groups

Authorization có thể dựa trên **username và groups**. Ví dụ ServiceAccount thường liên quan các nhóm hệ thống của ServiceAccount và authenticated users:

```text
system:serviceaccounts
system:serviceaccounts:shop
system:authenticated
```

Khi impersonate một danh tính bằng `--as`, không được mặc định mọi nhóm/thuộc tính bổ sung được mô phỏng chính xác cho mọi cơ chế authentication. Nếu một RoleBinding/authorizer dựa trên group membership, người có thẩm quyền cần kiểm tra **ngữ cảnh impersonation và các nhóm được gửi/được suy ra**.

Ví dụ kỹ thuật khi được phép impersonate **cả user và group**:

```bash
kubectl auth can-i list pods -n shop \
  --as=system:serviceaccount:shop:order-runtime \
  --as-group=system:serviceaccounts \
  --as-group=system:serviceaccounts:shop \
  --as-group=system:authenticated
```

**Không thêm group để “xin cho được quyền” trong môi trường thật**. Mục đích của ví dụ là mô phỏng đúng identity của đối tượng kiểm tra theo quyền impersonation được cấp. `--as-group` yêu cầu quyền impersonate groups tương ứng; nếu không được phép, không thử vòng qua cơ chế bảo vệ.

### 7.4. Khi không có quyền impersonate

Các lựa chọn an toàn:

- Nhờ platform/SRE có quyền chạy `can-i --as` đúng subject và lưu kết quả trong ticket.
- Đọc Role/RoleBinding/ClusterRoleBinding mà bạn **được phép xem** để lập giả thuyết; ghi rõ đây chưa phải phép kiểm tra quyền hiệu lực đầy đủ.
- Dùng audit/logging của API server hoặc phép kiểm tra của CI đã được phê duyệt.
- Với workload đang chạy, xem lỗi `403` của chính ứng dụng, xác định username/verb/resource/namespace trong message mà không lộ credential.

**Không tạo long-lived token Secret, không dùng `kubectl create token` để gửi token qua chat, và không xin cluster-admin chỉ để chạy một bài test RBAC.**

## 8. `kubectl auth can-i --list` và giới hạn của danh sách quyền

```bash
kubectl auth can-i --list -n shop
```

Lệnh này cố gắng cung cấp một **bảng các rule được phép** cho danh tính hiện tại trong namespace được chọn. Output thường có các cột:

```text
Resources    Non-Resource URLs    Resource Names    Verbs
...          ...                  ...               ...
```

### 8.1. Nó không giống hàng loạt `can-i get/patch/delete`

- `can-i get pods` hỏi **một hành động cụ thể**.
- `can-i --list` yêu cầu server tổng hợp **các rule mà nó có thể xác định** cho identity/phạm vi đó.

Kubernetes có API **`SelfSubjectRulesReview`** hỗ trợ thu thập rule. Khả năng rule resolution **không luôn đầy đủ** khi có authorizer ngoài RBAC, các policy bên ngoài hoặc môi trường phức tạp; phản hồi có thể đánh dấu incomplete hoặc đưa ra cảnh báo.

### 8.2. Khi nào nên dùng `--list`?

- Khảo sát ban đầu một ServiceAccount/CI identity trong namespace sandbox.
- Xem có wildcard như `resources: ["*"]` hoặc `verbs: ["*"]` cần review.
- Ghi nhận phạm vi quyền trước/sau thay đổi RoleBinding.
- Tìm các resource/subresource đã được cấp quyền rộng hơn dự kiến.

### 8.3. Khi nào **không** nên kết luận từ `--list`?

- Khi muốn chắc chắn **một request cụ thể** được server cho phép: dùng `can-i <verb> <resource>` với thuộc tính phù hợp.
- Khi một webhook authorizer có logic dựa trên nội dung request mà rule listing không thể diễn tả đầy đủ.
- Khi kết quả `--list` báo incomplete/evaluation error.
- Khi quyền phụ thuộc resource name, subresource hoặc request đang nằm ở namespace khác.
- Khi quyền vừa thay đổi và controller/cache chưa hội tụ; cần thử lại sau một khoảng hợp lý.

**`--list` là công cụ inventory, không phải bằng chứng cuối cùng về mọi thao tác có thể xảy ra.**

## 9. Giới hạn `resourceNames` và cách kiểm tra đúng

Một policy least privilege có thể chỉ cho phép đọc **một ConfigMap**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get", "watch", "list"]
```

### 9.1. Kiểm tra `get` theo tên

```bash
kubectl auth can-i get configmaps \
  --resource-name=public-settings -n shop

kubectl auth can-i get configmaps \
  --resource-name=database-credentials -n shop
```

Nếu chỉ có rule trên, người được RoleBinding phù hợp có thể nhận `yes` cho `public-settings` và `no` cho resource name khác. **Phép kiểm tra này chỉ xét quyền, không kiểm tra object có tồn tại hay không.**

### 9.2. `list`/`watch` với `resourceNames` có yêu cầu đặc biệt

Kubernetes RBAC có thể giới hạn `list`/`watch` tới tên resource cụ thể, nhưng request thực phải có **field selector `metadata.name` khớp** với tên được cho phép.

Ví dụ request thực sự:

```bash
# Chỉ chạy khi được cấp quyền và object phù hợp
kubectl -n shop get configmaps \
  --field-selector=metadata.name=public-settings
```

Nếu chỉ có `resourceNames: ["public-settings"]`, một yêu cầu `list configmaps` **không có field selector** vẫn có thể bị từ chối. Đây không phải lỗi RoleBinding; server cần biết danh sách đang được giới hạn vào đúng tên.

**Cần phân biệt `can-i --resource-name` với lệnh client thật:** phép kiểm tra có tên có thể trả `yes`, nhưng client `kubectl get configmaps` gửi list toàn bộ không kèm field selector nên thất bại.

### 9.3. Không thể giới hạn `create` tùy ý bằng `resourceNames`

Đối với request `create`, tên object có thể chưa được xác định trước khi request được xử lý (ví dụ `generateName`), và cơ chế RBAC không dùng `resourceNames` để đặt điều kiện cho `create` theo cách bạn mong đợi. `deletecollection` cũng có những giới hạn tương ứng.

Nếu yêu cầu “CI chỉ được tạo Deployment có tên `order-api`”, cần cơ chế khác:

- Admission policy kiểm tra `metadata.name` và các trường liên quan.
- Pipeline/GitOps bảo vệ tên resource và source repository.
- Tách namespace và quyền tạo workload phù hợp.

**RBAC là kiểm soát các thuộc tính authorization chuẩn; nó không là ngôn ngữ điều kiện theo mọi field của manifest.**

### 9.4. Wildcard không phải matching theo prefix tên resource

`resources: ["deployments"]` cùng `resourceNames: ["order-*"]` **không định nghĩa một glob tên Deployment** theo ý nghĩa phổ thông. Không dùng wildcard/prefix trong `resourceNames` như cơ chế pattern matching trừ khi API cụ thể có quy tắc được tài liệu hóa phù hợp; trong RBAC thông thường cần tên chính xác.

## 10. Những subresource và hành vi có rủi ro cao

### 10.1. Log, exec, attach, port-forward

| Thao tác | Quyền cần quan tâm | Rủi ro |
| --- | --- | --- |
| Xem Pod metadata | `get pods` | Lộ metadata/config nhất định |
| Đọc logs | `get pods/log` | Log có thể chứa token, dữ liệu cá nhân |
| Exec vào container | `create pods/exec` trong các luồng thông dụng | Chạy lệnh với quyền process, tiếp cận filesystem/Secret |
| Attach vào process | `create pods/attach` trong các luồng thông dụng | Có thể tương tác với tiến trình |
| Port-forward | `create pods/portforward` trong các luồng thông dụng | Truy cập cổng nội bộ qua API tunnel |
| Đọc status Pod | `get pods/status` hoặc cách client truy vấn Pod | Quan sát trạng thái Pod |

Các thao tác streaming/upgrade có khác biệt kỹ thuật giữa các phiên bản client/server và transport, vì vậy **phải kiểm tra request thực tế** nếu `kubectl` hoặc SDK dùng một kiểu handshake/verb khác. Bảng phản ánh các quyền phổ biến, không phải tuyên bố mọi phiên bản dùng đúng một HTTP method.

### 10.2. `serviceaccounts/token` và token minting

`TokenRequest` dùng subresource:

```text
serviceaccounts/token
```

Quyền tạo token cho một ServiceAccount là **nhạy cảm** vì token có thể đại diện cho danh tính đó trong phạm vi audience/expiration phù hợp.

```bash
# CHỈ kiểm tra quyền; không phát hành token
kubectl auth can-i create serviceaccounts/token -n shop
```

**Không cấp quyền `create serviceaccounts/token` rộng cho developer hoặc pipeline không cần**, và không tạo token chỉ để kiểm tra RBAC trong bài học. Nếu cần thu hồi/giảm rủi ro, phải xét cả khả năng tạo Pod sử dụng ServiceAccount cùng quyền TokenRequest.

### 10.3. `bind`, `escalate` và `impersonate`

Đây là những verb liên quan đến khả năng **ủy quyền hoặc thay đổi chủ thể quyền**:

- `bind`: có thể liên quan quyền tạo binding tới Role/ClusterRole mà bình thường không được phép gán theo các kiểm soát anti-escalation.
- `escalate`: có thể liên quan khả năng tạo/sửa Role/ClusterRole mang rule vượt quyền hiện tại theo cơ chế RBAC escalation prevention.
- `impersonate`: cho phép gửi request mạo danh danh tính/nhóm được ủy quyền ở API server.

**Không cấp ba quyền này như “tiện ích debugging”**. Chúng có ý nghĩa bảo mật khác biệt và có thể tạo đường leo thang nếu thiết kế sai.

### 10.4. Có quyền tạo Pod không có nghĩa được quyền đọc mọi Secret trực tiếp

`kubectl auth can-i get secrets -n shop` có thể trả `no`, nhưng người dùng có quyền **tạo Pod tùy ý** trong namespace và được phép chọn ServiceAccount/volume có thể khiến kubelet **mount Secret vào Pod** theo khả năng và chính sách của cluster.

Vì vậy, một phép kiểm tra RBAC “không được get Secret” **không tự đảm bảo** người đó không thể gián tiếp truy cập dữ liệu Secret qua Pod. Đây là lý do thiết kế quyền cần xét:

- `create/patch pods` và controller Pod templates.
- `pods/exec`/`pods/attach`.
- `serviceAccountName`, token automount/projection và admission.
- Quyền mount PVC chứa dữ liệu, hostPath hoặc volume nhạy cảm.

RBAC phải đi cùng Pod Security, admission, namespace isolation và quản lý nguồn dữ liệu.

## 11. `SelfSubjectAccessReview` và `SubjectAccessReview` phía sau `can-i`

### 11.1. Câu hỏi authorization dưới dạng API object

Kubernetes cung cấp các API trong group `authorization.k8s.io`, trong đó:

- **`SelfSubjectAccessReview`:** danh tính hiện tại hỏi về quyền **của chính mình**.
- **`SubjectAccessReview`:** một chủ thể có quyền tương ứng có thể yêu cầu kiểm tra **một danh tính khác** theo user/groups/extra được cung cấp.
- **`SelfSubjectRulesReview`:** liệt kê rule mà hệ thống có thể xác định cho chính danh tính hiện tại trong namespace.

`kubectl auth can-i` sử dụng cơ chế authorization review của API server, nên nó **không phải chỉ tìm chuỗi text trong file RBAC cục bộ**.

### 11.2. Ví dụ `SelfSubjectAccessReview` không làm thay đổi Pod

Một object review minh họa:

```yaml
apiVersion: authorization.k8s.io/v1
kind: SelfSubjectAccessReview
spec:
  resourceAttributes:
    namespace: shop
    verb: get
    group: ""
    resource: pods
    name: order-api-abc123
```

Đối tượng này **hỏi quyền đọc Pod theo tên**, không đọc Pod đó. API server trả kết quả trong `status`, với các trường như:

```yaml
# Chỉ là ví dụ cấu trúc response, không phải output của cluster cụ thể.
status:
  allowed: true
  denied: false
  reason: "..."
  evaluationError: ""
```

`reason` và `evaluationError` có thể rỗng, và ý nghĩa phải được đọc theo response thực tế. **Không tự giả định `allowed: true` là kết quả từ server của bạn**.

### 11.3. Đánh giá theo request, không theo một Role riêng lẻ

Khi nhận SelfSubjectAccessReview/SubjectAccessReview, API server xét quyền của request với authorizers đã cấu hình; kết quả có thể phản ánh Role/ClusterRole bindings hoặc cơ chế authorization bổ sung.

Điều này giải thích vì sao:

- `can-i` giúp kiểm tra **kết quả authorization** tốt hơn việc chỉ nhìn một Role.
- `can-i` vẫn **không chỉ ra toàn bộ nguồn gốc quyền**, trừ khi lý do/message có thông tin phù hợp và hệ thống cho phép.
- Kết quả đúng ở thời điểm T có thể thay đổi khi RoleBinding, group membership, webhook policy hoặc cấu hình cluster thay đổi.

### 11.4. Quyền hỏi về người khác là quyền nhạy cảm

Không được tự tạo `SubjectAccessReview` với identity bất kỳ rồi mặc định server sẽ trả quyền của người khác. API này thường được **bảo vệ bằng authorization**, và quyền `impersonate` cũng được kiểm soát riêng.

Tài liệu/lab ưu tiên **SelfSubjectAccessReview** hoặc `can-i --as` qua operator được ủy quyền, không yêu cầu phát hành token của ServiceAccount để kiểm tra.

## 12. Lab an toàn: quyền đọc Pod của ServiceAccount

**Mục tiêu:** kiểm tra hiệu lực Role/RoleBinding trong một namespace riêng, không đọc token, không `exec` vào Pod người khác và không tạo ClusterRoleBinding.

Thực hành sẽ tạo:

1. Namespace `rbac-can-i-lab`.
2. ServiceAccount `readonly-observer` với `automountServiceAccountToken: false`.
3. Role `pod-readonly` chỉ có `get/list/watch pods`.
4. RoleBinding `bind-pod-readonly` chỉ gán cho ServiceAccount đó trong namespace lab.
5. Các lệnh `can-i` positive/negative, với impersonation **nếu người vận hành có quyền**.
6. Tùy chọn bổ sung một rule `get pods/log` để thấy khác biệt giữa resource và subresource.

**Giới hạn an toàn:** không tạo Pod dùng quyền cao, không tạo token và không gán `cluster-admin`. Nếu không có quyền impersonate, thực hiện phần manifest/read-only và nhờ operator được phép kiểm chứng; **đừng dùng cách vòng qua RBAC**.

### 12.1. Kiểm tra context và quyền ban đầu

```bash
kubectl config current-context
kubectl cluster-info

# Kiểm tra quyền của danh tính hiện tại, chưa tạo resource
kubectl auth can-i create namespaces
kubectl auth can-i create serviceaccounts -n default
kubectl auth can-i create roles.rbac.authorization.k8s.io -n default
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n default
```

Hai lệnh trên namespace `default` chỉ là **kiểm tra quyền**, không thay đổi namespace `default`. Nếu không có quyền tạo namespace sandbox, sử dụng một namespace học tập khác được cấp sẵn và đổi tên trong toàn bộ ví dụ. Không xin cluster-admin chỉ để chạy lab.

### 12.2. Tạo namespace được phép sở hữu

```bash
kubectl create namespace rbac-can-i-lab

kubectl auth can-i create serviceaccounts -n rbac-can-i-lab
kubectl auth can-i create roles.rbac.authorization.k8s.io -n rbac-can-i-lab
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n rbac-can-i-lab
kubectl auth can-i get rolebindings.rbac.authorization.k8s.io -n rbac-can-i-lab
```

**Nếu tên namespace đã tồn tại và không do bạn sở hữu, không ghi đè Role/RoleBinding ở đó**. Chọn tên lab riêng đã được duyệt hoặc dừng bước ghi.

### 12.3. Manifest `rbac-can-i-lab.yaml`

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: readonly-observer
  namespace: rbac-can-i-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-readonly
  namespace: rbac-can-i-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-pod-readonly
  namespace: rbac-can-i-lab
subjects:
  - kind: ServiceAccount
    name: readonly-observer
    namespace: rbac-can-i-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-readonly
```

**Giải thích bảo mật:**

- Role không có quyền tạo/sửa/xóa Pod.
- Role không có `pods/log`, `pods/exec`, `secrets` hoặc resource cấp cluster.
- RoleBinding không dùng Group `system:authenticated` hoặc ClusterRoleBinding.
- ServiceAccount không được tự mount token; lab **không cần khởi chạy một Pod** để xác minh rule RBAC.
- Đây là bộ đối tượng **namespaced**, phù hợp nguyên tắc ít quyền.

### 12.4. Dry-run và apply

```bash
kubectl -n rbac-can-i-lab apply --dry-run=server \
  -f rbac-can-i-lab.yaml

kubectl -n rbac-can-i-lab apply -f rbac-can-i-lab.yaml

kubectl -n rbac-can-i-lab get serviceaccounts
kubectl -n rbac-can-i-lab get roles.rbac.authorization.k8s.io
kubectl -n rbac-can-i-lab get rolebindings.rbac.authorization.k8s.io
```

`--dry-run=server` kiểm tra admission/schema/authorization cho chính thao tác apply mà **không lưu đối tượng đích** theo hỗ trợ Kubernetes. Nhưng nếu quyền không cho phép create/patch, dry-run cũng có thể bị từ chối. Đừng vượt quyền để làm bài.

### 12.5. Kiểm tra quyền của ServiceAccount bằng impersonation được duyệt

**Chỉ khi bạn có quyền `impersonate` danh tính thử nghiệm:**

```bash
kubectl auth can-i get pods -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

kubectl auth can-i list pods -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

kubectl auth can-i watch pods -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer
```

**Kỳ vọng:** cả ba phép kiểm tra là `yes` nếu RoleBinding đã hội tụ, người dùng được phép impersonate và không có authorizer/policy khác ngăn.

**Không cần có Pod nào trong namespace:** `can-i get pods` kiểm tra **quyền**, không kiểm tra Pod cụ thể tồn tại hay không.

### 12.6. Kiểm tra các quyền phải bị từ chối

```bash
# Không có rule đọc log
kubectl auth can-i get pods/log -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

# Không có rule exec vào container
kubectl auth can-i create pods/exec -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

# Không có rule đọc Secret
kubectl auth can-i get secrets -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

# Không có rule tạo Deployment
kubectl auth can-i create deployments.apps -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

# Không có quyền trong namespace khác
kubectl auth can-i list pods -n default \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

# Không có quyền đọc tài nguyên cluster-scoped
kubectl auth can-i get nodes \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer
```

**Kỳ vọng:** `no` cho các quyền trên **nếu ServiceAccount không được cấp thêm quyền khác bởi bindings/policy trong cluster**.

Nếu một lệnh trả `yes` ngoài dự đoán, **đừng xóa bừa ClusterRoleBinding**. Đọc những bindings được phép quan sát và báo platform kiểm tra quyền ambient của ServiceAccount. Nếu trả `Forbidden` do **impersonation không được phép**, đây là **bài test không thực hiện được với quyền hiện tại**, không phải kết quả `no` của ServiceAccount.

### 12.7. Phần tùy chọn: thêm quyền đọc log, không mở exec

Để minh họa quyền subresource độc lập, người sở hữu Role trong namespace lab có thể **sửa file `rbac-can-i-lab.yaml`** của bài theo đúng nguồn sự thật, thêm **rule thứ hai**:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

Đây là **mảnh Role.rules** sau thay đổi, không phải một manifest đầy đủ.

```bash
kubectl -n rbac-can-i-lab apply --dry-run=server \
  -f rbac-can-i-lab.yaml
kubectl -n rbac-can-i-lab apply -f rbac-can-i-lab.yaml

kubectl auth can-i get pods/log -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

kubectl auth can-i create pods/exec -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer
```

**Kỳ vọng:** `get pods/log` chuyển từ `no` sang `yes`, trong khi `create pods/exec` vẫn `no`. Điều đó minh họa cách cấp quyền **tối thiểu, đúng subresource**.

Khi nhiều authorizer/policy đang được áp dụng, kết quả có thể khác; lúc đó phải điều tra nguyên nhân thay vì giả định RBAC là cơ chế duy nhất.

### 12.8. Quan sát RoleBinding thay vì chỉ nhìn `yes`

```bash
kubectl -n rbac-can-i-lab get role pod-readonly -o yaml
kubectl -n rbac-can-i-lab get rolebinding bind-pod-readonly -o yaml
kubectl -n rbac-can-i-lab get serviceaccount readonly-observer -o yaml
```

Đọc ba yếu tố:

1. `Role.rules`: quyền thực sự được khai báo.
2. `RoleBinding.roleRef`: đang tham chiếu Role nào, ở đâu.
3. `RoleBinding.subjects`: identity ServiceAccount name/namespace có khớp không.

**Đừng kết luận chỉ từ `metadata.name`**. Một Role tên `admin` có thể có rules hẹp, hoặc Role tên `reader` có thể vô tình cho `get secrets`; luôn đọc nội dung.

### 12.9. Dọn dẹp đúng namespace

```bash
kubectl -n rbac-can-i-lab delete -f rbac-can-i-lab.yaml \
  --ignore-not-found
```

Chỉ xóa namespace nếu **chính bạn tạo và xác nhận không có tài nguyên của người khác**:

```bash
kubectl delete namespace rbac-can-i-lab
```

Nếu manifest Role đã được chỉnh, `kubectl delete -f` vẫn xóa các object cùng tên được chỉ ra trong file. Không dùng `kubectl delete clusterrolebinding --all` hoặc xóa tài nguyên namespace khác để dọn lab.

## 13. `can-i yes` nhưng thao tác thật vẫn thất bại: phân tích

### 13.1. Admission từ chối sau authorization

Ví dụ:

```text
kubectl auth can-i create pods -n shop → yes
kubectl apply -f privileged-pod.yaml → Forbidden by Pod Security Admission
```

Không có mâu thuẫn: authorization cho phép **create Pod**, nhưng admission từ chối **cấu hình Pod cụ thể**. Cách xử lý an toàn là sửa manifest để đáp ứng policy, không cấp thêm RoleBinding.

### 13.2. ResourceQuota hoặc LimitRange

```text
can-i create persistentvolumeclaims -n shop → yes
PVC request 1Ti → Exceeded quota hoặc storage class capacity
```

Đây có thể là quota/storage constraint chứ không phải RBAC. Kiểm tra quota và lỗi provisioning, không tăng quyền API.

### 13.3. Có quyền nhưng đối tượng không tồn tại

```text
can-i get pods --resource-name=missing-pod -n shop → yes
kubectl get pod missing-pod -n shop → NotFound
```

Kết quả `yes` chỉ có nghĩa server **sẽ cho phép loại request với thuộc tính đó** khi authorization được đánh giá. Nó **không xác nhận object tồn tại**.

### 13.4. Một lệnh `kubectl` có thể phát sinh nhiều request

Ví dụ `kubectl describe pod` có thể cần `get pod` và một số request bổ sung để lấy Events hoặc dữ liệu liên quan. Có `get pods` nhưng thiếu `list events` có thể khiến output thiếu thông tin hay một bước phụ báo lỗi.

Tương tự, `kubectl rollout status` có thể cần `get/list/watch` workload tùy client/version. **Đọc thông báo lỗi ghi rõ verb/resource/subresource nào bị cấm**; không gán tất cả cho một `get` duy nhất.

### 13.5. Quyền thay đổi giữa phép kiểm tra và yêu cầu thật

RoleBinding/ClusterRole có thể được cập nhật sau lúc `can-i` trả `yes`. Identity/group, webhook policy hoặc token cũng có thể thay đổi. Đây là khoảng cách **time-of-check/time-of-use**.

`can-i` không cấp một “giấy phép có giá trị 10 phút” để thực hiện thao tác. **Request thật luôn được xét quyền khi đến API server.**

### 13.6. NetworkPolicy và kết nối API

Một Pod có RBAC `get configmaps` nhưng NetworkPolicy egress chặn kết nối tới API server sẽ không gọi API thành công. Điều này khác `403` do authorization. Kiểm tra:

- DNS/API server endpoint và TLS.
- CNI/NetworkPolicy egress, Service NAT và node/network firewall.
- Pod có token hợp lệ/credential.
- RBAC trên danh tính thật khi request tới server.

Không dùng RoleBinding để chữa lỗi TCP timeout hoặc dùng allow-all NetworkPolicy để chữa lỗi `403`.

## 14. Troubleshooting các kết quả `can-i` thường gặp

| Triệu chứng | Khả năng | Cách xử lý đúng |
| --- | --- | --- |
| `can-i get pods` trả `no` | Thiếu RoleBinding/ClusterRoleBinding hoặc policy authorizer | Xác minh identity, namespace, RBAC rules/bindings |
| `can-i --as` báo `Forbidden` | Thiếu quyền impersonate target user/group | Nhờ operator được ủy quyền kiểm tra; không suy ra target bị deny |
| `can-i --list` có cảnh báo incomplete | Authorizer không tổng hợp đầy đủ rules | Kiểm tra từng request cụ thể; dùng audit/platform logs |
| `get pods=yes`, `get pods/log=no` | Subresource `pods/log` chưa được cấp | Cấp `get pods/log` khi thực sự cần và được duyệt |
| `list pods=no` nhưng `get pod=name=yes` | Rule chỉ cấp get hoặc resourceNames | Kiểm tra verb và field selector |
| `get configmap=name=yes`, list cả namespace bị cấm | `resourceNames` yêu cầu query đúng tên | Dùng get theo tên hoặc list với field-selector phù hợp |
| `get pods -n shop=yes`, `-n billing=no` | Binding chỉ trong namespace shop | Tạo RoleBinding đúng namespace nếu yêu cầu được duyệt |
| `get nodes=no` dù có RoleBinding nhiều namespace | Nodes là cluster-scoped | Chỉ cấp ClusterRoleBinding khi có nhu cầu đúng |
| `create deployment=yes` nhưng `patch deployment=no` | Create/patch là verb khác | Kiểm tra các API requests thực tế của pipeline |
| `update deployments/scale=no` nhưng patch Deployment=yes | Subresource scale được cấp riêng | Chọn quyền đúng thao tác scale |
| `get secrets=no` nhưng Pod vẫn đọc credential | Secret đã mount qua Pod do principal tạo được | Review quyền tạo Pod/SA/admission, không chỉ get secret |
| `can-i=yes` nhưng API trả `Forbidden` | Có thể admission deny hoặc thuộc tính request khác | So exact verb/resource/name/namespace và admission message |
| `can-i=yes` nhưng `NotFound` | Object không tồn tại | Tìm tên/namespace/GVK và trạng thái object |
| `can-i=yes` nhưng Pod Pending | Scheduling/quota/PVC/taints | Đọc Events, Pod conditions và node capacity |
| `can-i=no` dù bạn vừa tạo RoleBinding | Subject sai namespace/name, roleRef sai, delay | Đọc binding và thử lại sau hội tụ |
| `can-i=yes` dù không thấy RoleBinding | Binding khác, group membership, ClusterRole, authorizer ngoài RBAC | Platform audit, kiểm tra toàn bộ nguồn quyền |
| `kubectl get ...` trả 401 | Kubeconfig/token/issuer/audience/expiry | Kiểm tra authentication, không tạo cluster-admin binding |
| `kubectl get ...` timeout | API server/network/proxy/DNS | Khắc phục kết nối trước khi xét RBAC |
| Automation thất bại sau đổi group | Identity/group membership thay đổi | Kiểm tra authn source, impersonation groups, bindings |
| Một pipeline được `create pods` nhưng bị chặn bởi PSA | Pod spec không đạt baseline/restricted | Sửa workload manifest theo policy |
| CI chỉ cần đọc một ConfigMap nhưng được quyền `get secrets` | Role quá rộng hoặc dùng ClusterRole `edit/admin` | Tạo Role tối thiểu với resourceNames khi phù hợp |

### 14.1. Runbook theo thứ tự ưu tiên

**Bước 1 — Xác định request thất bại thực sự**

Ghi lại: thời điểm, danh tính/ngữ cảnh kubeconfig hoặc ServiceAccount, namespace, API group, resource/subresource, verb, resource name, mã lỗi và message đã loại bỏ thông tin nhạy cảm.

```text
Ví dụ chẩn đoán:
identity: system:serviceaccount:shop:deploy-bot
verb: patch
resource: deployments
group: apps
namespace: shop
name: order-api
error: Forbidden
```

**Bước 2 — Kiểm tra quyền cụ thể**

```bash
kubectl auth can-i patch deployments.apps \
  --resource-name=order-api -n shop
```

**Quan trọng:** lệnh này mặc định kiểm tra **kubeconfig user hiện tại**. Muốn kiểm tra `deploy-bot`, operator phải dùng impersonation đúng identity/groups và được cấp quyền phù hợp, không lấy kết quả của admin thay thế.

**Bước 3 — Đọc RBAC source of truth**

```bash
kubectl -n shop get rolebindings.rbac.authorization.k8s.io
kubectl -n shop get roles.rbac.authorization.k8s.io

# Chỉ khi được phép quan sát cấp cluster:
kubectl get clusterrolebindings.rbac.authorization.k8s.io
kubectl get clusterroles.rbac.authorization.k8s.io
```

Không dựa vào **tên Role** hay một binding duy nhất. Xem subjects, `roleRef`, rules, aggregation, group membership và policy khác nếu có.

**Bước 4 — Phân biệt lỗi RBAC với lỗi ngoài authorization**

- `can-i=no`: tìm nguồn quyền thiếu/từ chối.
- `can-i=yes` nhưng API `Forbidden`: so thuộc tính request, admission/policy và thời điểm.
- `401`: authentication/token.
- Timeout/TLS: kết nối/trust.
- NotFound/Conflict/Invalid/quota: đối tượng, state hoặc schema.

**Bước 5 — Sửa hẹp và kiểm chứng lại**

Sửa đúng Role/RoleBinding, namespace hoặc Pod spec theo quy trình GitOps; kiểm tra `can-i` positive và negative sau thay đổi; kiểm tra tác vụ thật trong staging. **Không dùng ClusterRoleBinding cluster-admin như cách khắc phục mặc định.**

## 15. Thiết kế RBAC và kiểm thử quyền theo nguyên tắc least privilege

### 15.1. Viết permission matrix trước YAML

Giả sử pipeline `shop/deploy-bot` chỉ:

- Đọc Deployment `order-api`.
- Patch Deployment `order-api` khi phát hành phiên bản.
- Xem Pod và rollout status phục vụ chẩn đoán.
- Không được đọc Secret, exec Pod, sửa RoleBinding, tạo Pod tùy ý hoặc xem namespace khác.

Ma trận đề xuất:

| Hành động | Cho phép? | Ghi chú |
| --- | --- | --- |
| `get deployments.apps order-api` | Có | Có thể giới hạn resourceNames |
| `patch deployments.apps order-api` | Có | Admission kiểm soát image/fields nếu cần |
| `get/list/watch pods` | Tùy yêu cầu pipeline | Đọc metadata, không tự cấp logs |
| `get pods/log` | Không mặc định | Cần phê duyệt nếu log nhạy cảm |
| `create pods/exec` | Không | Không thuộc triển khai CI thông thường |
| `get secrets` | Không | Không phải quyền cần thiết của deploy-bot |
| `create rolebindings` | Không | Ngăn tự thay đổi chính sách quyền |
| `patch deployments.apps -n billing` | Không | Khác namespace |
| `create namespaces` | Không | Không cần cluster-scoped quyền |

Để hạn chế patch Deployment chỉ một tên:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-api-deployer
  namespace: shop
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["order-api"]
    verbs: ["get", "patch"]
```

**Lưu ý:** `patch` trên Deployment còn có thể thay nhiều trường của object, không chỉ container image. Nếu chính sách yêu cầu chỉ được sửa `spec.template.spec.containers[].image`, cần **admission/GitOps policy** hoặc API workflow được thiết kế riêng. RBAC chuẩn không giới hạn tới field image.

### 15.2. Luôn viết negative tests

Một permission review chỉ kiểm tra:

```bash
kubectl auth can-i patch deployments.apps -n shop
```

và nhận `yes` là **chưa đủ**. Cũng cần kiểm tra:

```bash
kubectl auth can-i get secrets -n shop
kubectl auth can-i create pods/exec -n shop
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n shop
kubectl auth can-i patch deployments.apps -n billing
kubectl auth can-i get nodes
```

Khi kiểm tra quyền ServiceAccount của pipeline, phải thực hiện dưới danh tính/impersonation **đã được phê duyệt**, không phải tài khoản admin của người viết checklist.

### 15.3. Kiểm tra hành vi API thực, không chỉ tên lệnh

Một công cụ GitOps có thể cần `get`, `list`, `watch`, `patch` và `create` cho một nhóm resource; một `kubectl rollout status` có thể đòi quyền watch; `kubectl logs` cần `pods/log`.

Thiết kế quyền nên dựa trên:

1. API operations được client sử dụng.
2. Resource/subresource và scope chính xác.
3. Tên resource nào có thể giới hạn `resourceNames`.
4. Admission checks và policy security đã áp dụng.
5. Tests thực tế trên staging để phát hiện quyền thiếu hoặc quyền thừa.

### 15.4. GitOps, audit và thay đổi quyền có kiểm soát

Role/RoleBinding nên là manifest có owner, review, version history và quy trình rollback. Một thay đổi ở ClusterRole/ClusterRoleBinding có thể ảnh hưởng **nhiều namespace**, đặc biệt khi gán cho Group hoặc ServiceAccount dùng chung.

Nên:

- Review diff của **verbs, apiGroups, resources, resourceNames, nonResourceURLs**.
- Cảnh báo khi xuất hiện wildcard `*`, `secrets`, `pods/exec`, `serviceaccounts/token`, `bind`, `escalate` hoặc `impersonate`.
- Xem trước phạm vi subjects của bindings.
- Chạy positive/negative `can-i` tests khi có quyền impersonation phù hợp.
- Không ghi bearer token/kubeconfig secret vào CI artifacts.
- Theo dõi thay đổi RBAC bằng audit logs và kiểm tra quyền định kỳ.

## 16. Các tình huống vận hành và cách suy luận

### 16.1. Tình huống A — ServiceAccount đọc Pod được nhưng không xem logs

**Bối cảnh:** Operator dùng `shop/health-observer` chạy `kubectl get pods` thành công nhưng `kubectl logs` báo Forbidden.

**Phân tích:** Role có `get/list pods` nhưng thiếu `get pods/log`. Không cấp `pods/exec` hay `secrets` chỉ để sửa lỗi đọc logs.

**Bước kiểm tra:**

```bash
kubectl auth can-i get pods -n shop \
  --as=system:serviceaccount:shop:health-observer
kubectl auth can-i get pods/log -n shop \
  --as=system:serviceaccount:shop:health-observer
```

Chỉ chạy `--as` nếu có quyền impersonate. Sau phê duyệt, thêm `get pods/log` đúng namespace nếu log policy cho phép.

### 16.2. Tình huống B — CI có Role đọc Deployment nhưng không sửa được replica

**Bối cảnh:** pipeline `shop/release-bot` dùng API `deployments/scale` và nhận 403 dù Role có `patch deployments`.

**Phân tích:** subresource `scale` có rule authorization riêng. Kiểm tra client dùng `get`, `update` hay `patch` trên `deployments/scale`, rồi cấp đúng verb/subresource cần thiết.

**Không** mở `patch deployments` toàn cluster khi mục đích chỉ sửa scale một workload.

### 16.3. Tình huống C — `can-i yes` nhưng Pod bị từ chối

**Bối cảnh:** developer được `create pods` nhưng admission báo Pod Security `restricted` không cho mount `hostPath`.

**Phân tích:** RBAC cho tạo resource về mặt quyền, nhưng **manifest vi phạm admission**. Chuyển scratch sang `emptyDir` hoặc dùng PVC phù hợp, không thay quyền RBAC.

### 16.4. Tình huống D — App không được get Secret nhưng vẫn lộ Secret

**Bối cảnh:** một team không có `get secrets` nhưng có quyền tạo Pod tùy ý trong namespace chứa Secret nhạy cảm.

**Phân tích:** principal có thể sử dụng Pod spec để mount tài nguyên theo policy Kubernetes, từ đó gián tiếp tiếp cận dữ liệu. Đây là lỗ hổng của **mô hình phân quyền theo namespace và Pod creation**, không phải lỗi `can-i`.

**Hướng xử lý:** tách namespace/tenant, giới hạn quyền tạo/sửa Pod, dùng admission kiểm soát ServiceAccount/Secret/volume, audit và least privilege.

### 16.5. Tình huống E — `--as` trả Forbidden khi kiểm tra SA

**Bối cảnh:** developer muốn kiểm tra quyền của `shop/deploy-bot` bằng `kubectl auth can-i --as=...` nhưng nhận lỗi impersonation.

**Phân tích:** API server từ chối **hành động impersonate**, không cung cấp một kết quả authorization hợp lệ cho `deploy-bot`. 

**Hướng xử lý:** nhờ operator được ủy quyền xác minh, không tạo token hoặc cấp impersonation rộng cho cả team chỉ để làm một phép thử.

### 16.6. Tình huống F — RoleBinding ở hai namespace nhưng list all namespaces thất bại

**Bối cảnh:** người dùng có `list pods` ở `shop` và `billing`, nhưng `kubectl get pods -A` báo Forbidden.

**Phân tích:** hai API requests namespaced được cho phép không có nghĩa **một API request cluster-wide** được cho phép. Chỉ cấp ClusterRoleBinding nếu nghiệp vụ đòi hỏi và được phê duyệt, hoặc client liệt kê theo từng namespace được ủy quyền.

### 16.7. Tình huống G — Quyền biến mất sau khi đổi cluster context

**Bối cảnh:** một người chạy `can-i get deployments` trong cluster A được yes, sang cluster B lại no.

**Phân tích:** tên username/ServiceAccount giống nhau không bảo đảm RoleBindings, authorizers, group mappings hoặc kubeconfig credential giống nhau giữa các cluster.

**Hướng xử lý:** luôn lưu context, namespace, identity, timestamp và kết quả khi báo cáo quyền; không copy ClusterRoleBinding từ cluster A sang B mà không review security.

## 17. Checklist và câu hỏi tự kiểm tra

### 17.1. Checklist trước khi kết luận một principal “có quyền”

1. **Xác nhận context và server:** kubeconfig đang chọn đúng cluster hay chưa?
2. **Xác nhận identity:** người dùng hiện tại, ServiceAccount, groups và các impersonation attributes có đúng không?
3. **Ghi đúng namespace:** resource namespaced khác cluster-scoped, không suy từ namespace khác.
4. **Xác nhận verb:** `get/list/watch/create/patch/update/delete/deletecollection` không tương đương.
5. **Xác nhận API group:** core group, apps, batch, networking.k8s.io, custom CRD.
6. **Xác nhận resource/subresource:** `pods` khác `pods/log`, `pods/exec`, `deployments/scale`.
7. **Xác nhận resource name:** khi dùng `resourceNames`, kiểm tra name và field selector.
8. **Không đọc một Role rồi kết luận:** xét RoleBinding/ClusterRoleBinding và ClusterRole aggregation.
9. **Nhớ RBAC additive:** không có Role deny chuẩn để phủ quyết allow của binding khác.
10. **Nhớ authorizer ngoài RBAC:** `can-i` phản ánh server decision; nguồn quyền có thể không nằm trong một binding.
11. **Kiểm tra `--as` đúng quyền:** lỗi impersonate không phải kết quả no của subject.
12. **Dùng `--list` để inventory:** xem cảnh báo incomplete; kiểm tra từng hành động quan trọng.
13. **Không nhầm authorization và admission:** `can-i=yes` không bảo đảm manifest được chấp nhận.
14. **Không nhầm authorization với object existence:** yes không bảo đảm có object.
15. **Chú ý indirect privilege:** create Pod, exec, ServiceAccount token và Secret/PVC mounts.
16. **Test positive và negative:** kiểm tra quyền cần có và quyền **không được có**.
17. **Chạy test ở sandbox:** không dùng thử các thao tác phá hoại để kiểm tra RBAC production.
18. **Quản lý quyền bằng GitOps:** owner, approval, diff, audit và rollback.
19. **Quan sát lỗi đúng tầng:** 401 authn, 403 authorization/admission, timeout networking, Pending scheduler.
20. **Đánh giá lại theo thời gian:** RoleBindings, groups, CSI/CRD aggregation và webhook có thể thay đổi.

### 17.2. Câu hỏi tự kiểm tra

1. `kubectl auth can-i` trả lời câu hỏi gì, và vì sao nó không tự thực hiện thao tác đích?
2. Authentication khác authorization và admission thế nào?
3. Một `Role` có rules nhưng không có `RoleBinding` có tự cấp quyền cho user không?
4. `RoleBinding` có thể trỏ tới `ClusterRole` không? Nếu có thì quyền có tự mở ra mọi namespace không?
5. `ClusterRoleBinding` khác `RoleBinding` về phạm vi như thế nào?
6. RBAC có rule deny ưu tiên để hủy quyền do RoleBinding khác cấp không?
7. Nếu cluster dùng nhiều authorizer, vì sao chỉ đọc RBAC YAML có thể không giải thích hết kết quả authorization?
8. `get pods` và `list pods` có giống nhau không?
9. `get pods` có cấp `get pods/log` không?
10. `get pods/log` có cấp `create pods/exec` không?
11. Kiểm tra quyền patch một Deployment thuộc API group `apps` bằng lệnh nào?
12. Vì sao kiểm tra `get nodes` không cần namespace?
13. Một user có RoleBinding tại namespace `shop` có tự được `list pods --all-namespaces` không?
14. Nếu ServiceAccount có RoleBinding `get/list/watch pods`, `can-i create deployments` kỳ vọng ra sao?
15. Vì sao `can-i --as` có thể báo Forbidden mà chưa nói gì về quyền của subject đích?
16. Khi impersonate ServiceAccount, vì sao cần cẩn thận với groups?
17. `can-i --list` dựa trên cơ chế review nào và khi nào kết quả có thể incomplete?
18. `resourceNames: ["public-settings"]` giới hạn `get` như thế nào?
19. Vì sao `list configmaps` không kèm field selector có thể bị từ chối dù Role cho list với resourceNames?
20. Có thể dùng `resourceNames` làm pattern `order-*` để giới hạn Deployment theo prefix không?
21. `can-i create pods=yes` nhưng Pod bị Pod Security Admission từ chối có mâu thuẫn không?
22. `can-i get pod --resource-name=ghost=yes` có bảo đảm Pod `ghost` tồn tại không?
23. Khi `kubectl auth can-i get secrets=no`, vì sao vẫn phải kiểm soát quyền tạo Pod?
24. `create serviceaccounts/token` mang rủi ro gì?
25. Vì sao `bind`, `escalate` và `impersonate` là những quyền nhạy cảm?
26. HPA cần cập nhật `deployments/scale`; vì sao `patch deployments` có thể không đủ?
27. Một lệnh `kubectl describe pod` có thể cần những request API ngoài `get pod` nào?
28. Nếu `can-i=yes` lúc 10:00 nhưng request thật bị 403 lúc 10:05, những điều gì có thể thay đổi?
29. Nếu `can-i=yes` nhưng API request timeout, cần kiểm tra RBAC hay mạng trước?
30. Vì sao bài kiểm thử quyền phải có cả positive lẫn negative assertions?

**Gợi ý đáp án:** (1) Hỏi authorization decision cho request cụ thể; nó không thực thi action. (2) Authn chứng minh identity, authz xét quyền, admission kiểm tra/thay đổi object theo chính sách. (3) Không. (4) Có, nhưng RoleBinding chỉ cấp trong namespace của nó. (5) ClusterRoleBinding cấp ở phạm vi cluster theo rules. (6) Không, RBAC cộng dồn allow. (7) Node/Webhook/authorizer khác có thể tham gia và thứ tự quyết định. (8) Không, verb khác. (9) Không, `pods/log` là subresource riêng. (10) Không. (11) `kubectl auth can-i patch deployments.apps -n shop`, thêm `--resource-name` khi cần. (12) Node là cluster-scoped resource. (13) Không. (14) Thường no nếu không có quyền khác. (15) Caller thiếu quyền impersonate. (16) Group bindings có thể thay kết quả; mô phỏng identity đầy đủ cần được ủy quyền. (17) SelfSubjectRulesReview; kết quả có thể không đầy đủ với authorizer khác. (18) Chỉ tên `public-settings`. (19) Server cần `metadata.name` field selector khớp resourceNames. (20) Không, RBAC dùng resource name cụ thể. (21) Không; admission sau authorization. (22) Không, kiểm tra quyền khác kiểm tra tồn tại. (23) Principal tạo Pod có thể mount Secret gián tiếp theo policy. (24) Có thể tạo bearer token đại diện ServiceAccount. (25) Chúng có thể cấp/gán/thực hiện quyền thay danh tính và dẫn tới leo thang nếu bị lạm dụng. (26) Subresource `scale` có rule riêng. (27) Có thể cần Event list/get hoặc watch tùy lệnh/client. (28) RBAC/group/policy thay đổi, token/identity khác, hoặc request attributes không khớp. (29) Mạng/API connectivity/TLS trước. (30) Để vừa bảo đảm chức năng đủ quyền, vừa không mở quyền không cần thiết.

**Ghi nhớ:** **Quyền hiệu lực là kết quả đánh giá một request cụ thể tại API server, không chỉ là những dòng trong một Role.** Dùng `kubectl auth can-i` với **đúng danh tính, verb, API group, resource/subresource, namespace và resource name**; sử dụng impersonation **chỉ khi được ủy quyền**. Trong RBAC, các Role/ClusterRole được gán qua bindings tạo **hợp các quyền allow**, không có deny rule chuẩn; những authorizer khác và admission có thể ảnh hưởng kết quả cuối cùng. **`can-i=yes` không đồng nghĩa thao tác thực tế chắc chắn thành công**, và **`can-i --list` có thể không đầy đủ**. Hãy kiểm chứng cả quyền được phép và quyền bị cấm trong sandbox, kiểm soát quyền nhạy cảm như `secrets`, `pods/exec`, `serviceaccounts/token`, `bind` và `impersonate`, rồi quản trị RBAC bằng review, GitOps và audit.
