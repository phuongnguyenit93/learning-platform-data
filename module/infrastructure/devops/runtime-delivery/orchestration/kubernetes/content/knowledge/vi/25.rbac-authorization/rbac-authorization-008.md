# Rủi ro của quyền tạo workload, exec, đọc Secret hoặc sửa binding

> **Chương:** Phân quyền RBAC  
> **Phạm vi:** Kubernetes RBAC quy định ai được gọi thao tác nào lên API resources. Một quyền nhìn có vẻ hạn chế—như `create pods`, `create deployments`, `create pods/exec`, `get secrets` hoặc `create rolebindings`—có thể mở đường truy cập credential, thực thi mã, thay đổi danh tính workload hoặc tăng đặc quyền theo những cách **không hiển nhiên khi chỉ đọc tên verb**. Bài học giải thích các rủi ro trong ngữ cảnh triển khai, cập nhật và vận hành Kubernetes an toàn; tập trung vào kiểm tra quyền hiệu lực, thiết kế quyền tối thiểu và biện pháp phòng vệ nhiều lớp.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Đọc RBAC dưới dạng **subject → binding → role rules → API verb/resource/subresource/scope**.
2. Phân biệt `get/list/watch`, `create/update/patch/delete`, `pods/exec`, `pods/log`, `pods/attach`, `pods/portforward` và `pods/ephemeralcontainers`.
3. Giải thích tại sao quyền **tạo workload** thường nhạy cảm gần mức có thể chạy mã dưới danh tính ServiceAccount và tiếp cận Secret **trong cùng namespace**.
4. Mô tả điều kiện nguy hiểm khi một workload được chạy bằng ServiceAccount có quyền rộng hoặc được phép chạy privileged/hostPath/hostNetwork.
5. Hiểu vì sao **không có quyền `get secrets`** vẫn chưa đảm bảo một người có `create pods` không thể tiếp cận dữ liệu Secret qua một Pod họ tạo.
6. Giải thích tác động của `pods/exec` và quyền debug liên quan lên dữ liệu, credentials và integrity của Pod đang chạy.
7. Phân biệt quyền **đọc trực tiếp Secrets** với quyền quan sát Pod/log/config hay quyền tạo Pod tham chiếu một Secret.
8. Nắm cơ chế Kubernetes chặn một số **RBAC privilege escalation trực tiếp** khi tạo/sửa Role/ClusterRole hoặc RoleBinding/ClusterRoleBinding.
9. Hiểu vai trò của các verbs đặc biệt **`escalate`**, **`bind`** và **`impersonate`**, cũng như vì sao chúng phải được cấp cực kỳ hạn chế.
10. Đánh giá rủi ro của `create serviceaccounts/token` (TokenRequest) và quyền dùng danh tính ServiceAccount.
11. Dùng `kubectl auth can-i`, `get rolebindings`, `get clusterrolebindings`, `describe`, YAML và audit để kiểm tra **quyền hiệu lực**, không chỉ một Role đơn lẻ.
12. Thực hành trong namespace riêng bằng **Secret giả không phải credential**, ServiceAccount, Role/RoleBinding và Pod chỉ in kết quả có/không.
13. Đề xuất controls: Pod Security Admission, admission policies giới hạn ServiceAccount/Secret/host access, phân quyền deploy và debug, namespace isolation, logging/audit và quy trình phê duyệt.
14. Chẩn đoán `Forbidden`, những quyền bị thiếu nhưng cần cho subresource, sai namespace/group, escalation admission errors và các đường bypass gián tiếp.
15. Xây dựng checklist review quyền và incident-response runbook không đụng vào workloads/Secrets production.

---

## 1. Từ quyền API đến quyền thực tế trên cluster

Một hệ thống Kubernetes có các lớp trách nhiệm:

```mermaid
flowchart TB
  U["User / CI identity / ServiceAccount"] --> A["API server authentication"]
  A --> R["RBAC authorization"]
  R -->|"Allowed"| AD["Admission controllers / policy"]
  AD -->|"Allowed"| O["Kubernetes object"]
  O --> C["Controller / scheduler / kubelet"]
  C --> POD["Container chạy trong Pod"]
  POD --> FS["Secret mounts / projected SA token / network / node"]
  R -->|"Forbidden"| F["403: yêu cầu API không được ủy quyền"]
  AD -->|"Denied"| D["Admission từ chối object nguy hiểm"]
```

**RBAC cấp quyền thao tác API**, nhưng một thao tác được cấp có thể khiến các controller khác tạo đối tượng, mount dữ liệu hoặc chạy mã thay mặt người dùng. Do đó, phân tích rủi ro phải hỏi:

> **Nếu một người được phép tạo hoặc sửa đối tượng này, những hành động nào Pod/controller sau đó có thể thực hiện?**

Ví dụ:

```text
Người triển khai không có get secrets
   ↓ có create pods
Tạo Pod mount một Secret cùng namespace
   ↓ kubelet lấy Secret và mount vào container
Process của Pod có thể đọc dữ liệu nếu quyền file cho phép
```

Điểm nguy hiểm **không phải API server đã lén cấp `get secrets`** cho người dùng. Người dùng đã có quyền tạo một **đối tượng chạy mã** trong môi trường có thể tiếp cận Secret ấy.

### 1.1. Đường trực tiếp và đường gián tiếp

| Loại | Ví dụ | Vì sao phải xét |
| --- | --- | --- |
| Quyền API trực tiếp | `get secrets` | API trả dữ liệu Secret cho caller |
| Quyền thao tác workload | `create pods` | Kubelet có thể chạy container với volume/ServiceAccount được chỉ định |
| Quyền thực thi trong workload | `create pods/exec` | Caller điều khiển process trong một Pod đang chạy |
| Quyền quan sát workload | `get pods/log` | Logs có thể chứa tokens, credentials hoặc dữ liệu nghiệp vụ |
| Quyền thay phân quyền | `create rolebindings` | Binding mới thay quyền của nhiều subjects |
| Quyền nhận danh tính khác | `create serviceaccounts/token`, `impersonate` | Caller có thể sử dụng principal có quyền khác nếu cho phép |
| Quyền hạ tầng/nodes | Privileged Pod, hostPath, node/proxy | Tác động có thể vượt namespace nếu các policy khác không chặn |

Không phải mọi đường gián tiếp đều hoạt động ở mọi cluster: Pod Security, admission webhooks, node isolation, quotas và cấu hình ServiceAccount có thể cản hoặc giới hạn chúng. Chính vì vậy phải đánh giá **quyền RBAC cộng với controls hiệu lực**.

### 1.2. Phân biệt ba kết quả API

- **401 Unauthorized:** Xác thực token/chứng chỉ chưa hợp lệ theo endpoint.
- **403 Forbidden:** Caller đã được nhận diện nhưng authorizer không cho thao tác tương ứng.
- **Admission denied:** Request vượt policy đối tượng, ví dụ Pod vi phạm restricted Pod Security, ngay cả khi RBAC có `create pods`.

Một `403` khi tạo Pod không có nghĩa đang bị Pod Security Admission chặn; cần xem `reason`, `details` và audit stage.

---

## 2. RBAC hoạt động thế nào?

RBAC chuẩn dùng các objects:

```text
Role / ClusterRole
   └── rules: verbs + apiGroups + resources/subresources
         resourceNames + nonResourceURLs

RoleBinding / ClusterRoleBinding
   └── subjects: User / Group / ServiceAccount
   └── roleRef: Role hoặc ClusterRole
```

### 2.1. Role và ClusterRole

**Role** được định nghĩa **trong một namespace** và thường chứa quyền đối với tài nguyên namespaced tại namespace đó.

**ClusterRole** là resource toàn cluster chứa tập rules, có thể dùng:

- Với **ClusterRoleBinding** để cấp quyền theo phạm vi cluster đối với resources được rule cho phép.
- Với **RoleBinding** trong một namespace để cấp các rules cho **resources namespaced thuộc namespace đó**. Nó không biến RoleBinding namespaced thành quyền cluster-wide.

Một ClusterRole có rules trên node/namespace (cluster-scoped resources) không được RoleBinding namespaced biến thành quyền toàn cluster.

### 2.2. RoleBinding và ClusterRoleBinding

Ví dụ Role namespaced:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: rbac-risk-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

Binding:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-pod-reader
  namespace: rbac-risk-lab
subjects:
  - kind: ServiceAccount
    name: lab-reader
    namespace: rbac-risk-lab
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

Kết quả: `lab-reader` có `get/list pods` **trong namespace `rbac-risk-lab`** nếu không có authorizer/policy khác phủ nhận request.

### 2.3. RBAC thường là tập hợp allow rules

Kubernetes RBAC không có quy tắc `deny` riêng trong Role theo kiểu ACL đầy đủ. Một request được RBAC cho phép nếu **ít nhất một rule hiệu lực** từ các bindings cho phép action ấy.

```text
RoleBinding A: get pods
RoleBinding B: create pods
ClusterRoleBinding C: list namespaces

Quyền hiệu lực = tập các quyền được cộng gộp
```

Do đó, xóa một RoleBinding không chắc thu hồi quyền nếu một **binding khác** vẫn cấp cùng action.

Những authorizers/admission/network/runtime policies khác có thể đặt hạn chế bổ sung; nói "RBAC additive allow" **không** đồng nghĩa mọi requests đều được phép sau RBAC.

### 2.4. `verbs` là thao tác API, không đơn thuần thao tác trong UI

| Verb | Ý nghĩa với API | Rủi ro điển hình |
| --- | --- | --- |
| `get` | Đọc một object | Đọc Secret hoặc Pod spec nhạy cảm |
| `list` | Liệt kê nhiều objects | Thu thập dữ liệu diện rộng |
| `watch` | Theo dõi thay đổi objects | Nhận cả giá trị mới khi objects thay đổi |
| `create` | Tạo object hoặc gọi create subresource | Tạo Pod/Binding/TokenReview/TokenRequest |
| `update` | Thay object hoặc update subresource | Sửa template/config/role |
| `patch` | Sửa một phần object | Có thể đổi trường nhạy cảm khi API cho phép |
| `delete` | Xóa object | Phá availability/dữ liệu hoặc gỡ controls |
| `deletecollection` | Xóa tập hợp objects | Phá hủy hàng loạt nếu được cấp |
| `bind` | Ngoại lệ RBAC khi bind role vượt quyền caller | Có thể cấp rights rộng |
| `escalate` | Ngoại lệ RBAC cho tạo/sửa role vượt quyền caller | Có thể tạo rules cao hơn |
| `impersonate` | Yêu cầu API xử lý dưới danh tính khác | Có thể truy cập theo quyền principal khác |

Đừng hiểu `create pods/exec` là "tạo Pod"; đó là `create` trên **subresource exec**.

### 2.5. `apiGroups` và subresources

Một Role rule:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
```

không tự cấp:

```text
create pods/exec
get pods/log
create pods/portforward
patch pods/ephemeralcontainers
```

Vì các subresources có **tên resource riêng** trong RBAC, ví dụ `pods/exec`.

Tương tự, `deployments` là resource trong `apps` API group; `jobs` là `batch`:

```yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["create", "patch", "update"]
```

Không thể dùng `apiGroups: [""]` cho `deployments` và mong rule này hoạt động.

### 2.6. `resourceNames` không chặn mọi đường gián tiếp

Ví dụ giới hạn một Secret:

```yaml
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["lab-marker"]
    verbs: ["get"]
```

Rule này giới hạn **direct API get** được phép theo tên. Nó **không** tự cấm người đã có `create pods` tạo Pod tham chiếu một Secret khác trong namespace nếu không có admission policy giới hạn volume Secret references.

Đối với `list`/`watch`, muốn giới hạn theo `resourceNames` thường cần request có **field selector `metadata.name`** khớp; `resourceNames` không tự trở thành filter bí mật cho mọi lệnh `kubectl get secrets`.

### 2.7. Wildcards có thể mở rộng theo thời gian

Ví dụ:

```yaml
apiGroups: ["*"]
resources: ["*"]
verbs: ["*"]
```

là rất rộng. Khi cluster thêm APIs/CRDs mới, wildcard rules có thể bao phủ cả loại resource mới mà người viết role chưa từng review.

Thường nên khai báo explicit resources/verbs, đặc biệt với quyền của CI, automation và workloads.

---

## 3. Ma trận rủi ro theo quyền

| Quyền | Khả năng trực tiếp | Đường ảnh hưởng gián tiếp | Mức review khuyến nghị |
| --- | --- | --- | --- |
| `get pods` | Đọc Pod spec/status | Lộ cấu hình, tên Secret/SA, env values nếu inline | Quan sát metadata, không mặc định vô hại |
| `get pods/log` | Xem logs của container | Lộ token, credentials, PII khi app log sai | Cấp theo workload/namespace cần thiết |
| `create pods/exec` | Thực thi command trong container | Đọc mounted Secret/SA token, thay dữ liệu hoặc app state | Nhạy cảm cao |
| `create pods/attach` | Attach vào process I/O | Quan sát hoặc tác động interactive process | Nhạy cảm cao |
| `create pods/portforward` | Mở tunnel tới port trong Pod | Đi tới endpoint nội bộ không public | Nhạy cảm cao |
| `patch pods/ephemeralcontainers` | Thêm debug container theo cơ chế hỗ trợ | Quan sát process/volume/network tùy policy/runtime | Rất nhạy cảm |
| `create pods` | Chạy Pod do caller chọn | Secret mounts, SA identity, host access nếu không kiểm soát | Rất nhạy cảm |
| `create deployments/jobs` | Khởi tạo Pods qua controllers | Rủi ro tương tự create Pod qua template | Rất nhạy cảm |
| `patch deployments` | Thay Pod template | Đổi image/command/SA/volumes, rollout mới | Rất nhạy cảm |
| `get secrets` | Đọc một Secret | Truy cập keys/passwords/tokens | Rất nhạy cảm |
| `list/watch secrets` | Đọc nhiều Secret theo phạm vi | Thu thập/quan sát secret rotation | Rất nhạy cảm |
| `create serviceaccounts/token` | Yêu cầu SA token ngắn hạn | Trình token dưới danh tính SA mục tiêu | Rất nhạy cảm |
| `create rolebindings` | Tạo liên kết principal → role | Mở quyền đến nhiều principals, có checks của API | Rất nhạy cảm |
| `update roles` | Sửa Role rules | Tăng phạm vi permissions nếu API cho phép | Rất nhạy cảm |
| `bind` / `escalate` | Vượt một số RBAC escalation checks | Cấp quyền vượt privilege hiện có | Cực kỳ nhạy cảm |
| `impersonate` | Đóng vai principal khác khi gọi API | Dùng quyền của principal khác | Cực kỳ nhạy cảm |
| `delete rolebindings` | Xóa một binding | Thu hồi quyền, gây gián đoạn | Nhạy cảm vận hành |
| `create clusterrolebindings` | Bind role ở cấp cluster | Ảnh hưởng mọi namespaces/cluster resources | Cực kỳ nhạy cảm |

Mức độ rủi ro cuối cùng còn phụ thuộc namespace, workload, subjects, Pod Security, admission, network paths, node isolation và permission đã có. Một Role chỉ có `get pods` **không** ngang `cluster-admin`, nhưng cũng không phải quyền vô hại nếu Pod spec chứa thông tin nhạy cảm.

---

## 4. Nguy cơ chính của `create pods`

### 4.1. Người có quyền tạo Pod được chọn image và command

Một Pod spec có thể định nghĩa:

```yaml
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo processing; sleep 30"]
```

Nếu RBAC cho phép `create pods`, caller có thể yêu cầu API server tạo Pod và chạy image/command được admission chấp nhận. **Người có quyền triển khai code vào cluster có ảnh hưởng hơn người chỉ được đọc Pod metadata.**

Điều này không có nghĩa Pod chắc chắn chạy được: scheduler, image policy, ResourceQuota, Pod Security, admission và permissions có thể từ chối.

### 4.2. Pod có thể tham chiếu Secret cùng namespace

Ví dụ minh họa **chỉ dùng Secret giả của lab**:

```yaml
spec:
  volumes:
    - name: sample
      secret:
        secretName: lab-marker
  containers:
    - name: inspect
      image: busybox:1.36
      command: ["/bin/sh", "-c", "test -s /sample/marker && echo MARKER_PRESENT"]
      volumeMounts:
        - name: sample
          mountPath: /sample
          readOnly: true
```

Người gọi Kubernetes API không cần sở hữu `get secrets` để **tạo Pod spec tham chiếu Secret**; kubelet có thể lấy và mount Secret cho Pod nếu các controls khác cho phép.

Từ đó, process do người deploy kiểm soát **có thể đọc dữ liệu**. Vì vậy, `create pods` có thể gần như tạo đường đọc những Secrets cùng namespace nếu cluster không dùng thêm admission/use-policy để hạn chế.

**Giới hạn:** `secret.secretName` trong Pod volume tham chiếu Secret **cùng namespace với Pod**, không chỉ định trực tiếp Secret ở namespace khác. Nguy cơ lan sang namespace khác thường qua SA có quyền rộng, network credentials hoặc các trust paths khác.

### 4.3. Có thể chọn ServiceAccount mạnh hơn trong namespace

Một Pod có:

```yaml
spec:
  serviceAccountName: powerful-automation
```

Nếu namespace có ServiceAccount `powerful-automation` được cấp quyền rộng, người có quyền tạo Pod có thể yêu cầu chạy workload **dưới danh tính SA đó**, trừ khi policy/admission ngăn việc chọn nó.

Một **default Kubernetes RBAC rule không tự yêu cầu người tạo Pod có verb `use` trên ServiceAccount như một API ràng buộc chung**. Không dựa vào việc người tạo Pod "không có `get serviceaccounts`" để bảo đảm họ không thể dùng SA được đặt tên.

Cần admission policies hoặc kiến trúc namespace/SA phân tách để hạn chế người deploy được chọn ServiceAccount nào.

### 4.4. `automountServiceAccountToken: false` có giúp không?

Có: tắt automatic default token mount giảm bề mặt lộ credential đối với những Pods không cần gọi Kubernetes API.

Nhưng nó **không phải chính sách RBAC** buộc Pod creator không được tạo explicit `projected.serviceAccountToken` khi API/policy cho phép. Nó cũng không bảo vệ Secret volumes khác nếu chúng được tham chiếu.

Nếu muốn cấm một workload truy cập privileged ServiceAccount hoặc Secrets, phải bảo vệ **cả quyền tạo/patch Pod template lẫn nội dung Pod spec** bằng admission rules/quy trình cấp quyền, không chỉ tắt default automount.

### 4.5. Privileged Pod và host access có thể dẫn đến rủi ro cấp node

Nếu chính sách cluster cho phép người deploy tạo:

```yaml
securityContext:
  privileged: true
```

hoặc mount `hostPath`, sử dụng `hostPID`, `hostNetwork`, thêm nguy hiểm capabilities..., Pod có thể tác động sâu hơn lên node và các workloads khác.

Đây là **nguy cơ** chứ không phải hệ quả mặc định của `create pods`. Trong namespace có **Pod Security Admission restricted** và admission phù hợp, nhiều cấu hình nguy hiểm sẽ bị từ chối.

Một cluster an toàn không chỉ hỏi "ai có create pods" mà còn hỏi "**những Pods nào được phép tạo**".

### 4.6. Các rủi ro phi-bảo mật

Người có quyền tạo Pods cũng có thể:

- Dùng hết `ResourceQuota` namespace hoặc chiếm node CPU/RAM.
- Gây pull image lớn, tăng traffic registry/cost.
- Tạo Pods liên tục gây API load.
- Kích hoạt node autoscaler tăng nodes ngoài ngân sách.
- Tạo network clients có thể làm quá tải dependencies.
- Làm sinh logs/storage tạm và node disk pressure.
- Dùng network destinations mà NetworkPolicy chưa hạn chế.

Cần quotas, LimitRange, admission, cost guardrails, rate limits và monitoring cùng RBAC.

---

## 5. Tạo Deployment/Job/DaemonSet cũng là quyền tạo workload

Một sai lầm là chỉ hạn chế `create pods` nhưng lại cấp:

```yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["create", "update", "patch"]
```

Controller Deployment/ReplicaSet có thể tạo Pods theo **Pod template** do caller khai báo.

### 5.1. Quyền create Pod và create Deployment không giống RBAC verb, nhưng rủi ro gần nhau

```mermaid
flowchart LR
  USER["Deployment editor"] -->|"create/patch deployments"| API["API server"]
  API --> DEP["Deployment template"]
  DEP --> RS["ReplicaSet controller"]
  RS --> POD["Pod with image, volumes, SA"]
  POD --> SEC["Secret mounts / SA token"]
```

Từ góc nhìn RBAC, người dùng **có thể không được `create pods` trực tiếp**, nhưng có thể tạo Deployment có template yêu cầu controller tạo Pods.

Điều đó **không mặc định vượt Pod Security Admission**: Pod được controller tạo vẫn phải đi qua API admission phù hợp. Nhưng nếu admission chỉ kiểm loại request/actor ban đầu mà không kiểm Pod template hoặc SA selection, có thể có lỗ hổng chính sách.

### 5.2. Những workload controllers cần review

| Resource | API group | Vì sao rủi ro |
| --- | --- | --- |
| `pods` | core `""` | Chạy Pod trực tiếp |
| `deployments` | `apps` | Tạo nhiều Pods bằng ReplicaSets |
| `replicasets` | `apps` | Điều khiển Pods theo template |
| `statefulsets` | `apps` | Tạo Pods và có thể sử dụng PVC |
| `daemonsets` | `apps` | Chạy Pods theo node coverage; host access nếu policy cho |
| `jobs` | `batch` | Chạy tasks có giới hạn hoàn thành |
| `cronjobs` | `batch` | Tạo Jobs/Pods theo lịch, có khả năng chạy lặp lại |
| `pods/ephemeralcontainers` | core subresource | Chèn container debug vào Pod hiện có |

Đặc biệt với `DaemonSet`, một template được phép chạy trên nhiều nodes có thể tăng blast radius nếu cluster cho phép hostPath/privileged. Cần admission/SA/nodepool constraints.

### 5.3. Quyền sửa Pod template cũng nguy hiểm

Đừng chỉ review `create`:

```yaml
verbs: ["update", "patch"]
```

trên Deployment/Job/CronJob/StatefulSet có thể cho phép thay image, command, env, serviceAccountName, volumes hoặc securityContext trong Pod template cho các Pods mới, tùy object field validation.

Thay template có thể tạo rolling update. App vẫn Ready nhưng code thực chạy đã bị đổi hoặc có thêm network sidecar, nên **audit thay đổi Pod template** rất quan trọng.

### 5.4. `scale` subresource khác sửa template

```yaml
apiGroups: ["apps"]
resources: ["deployments/scale"]
verbs: ["get", "update", "patch"]
```

Quyền scale có thể thay số replicas mà không tự sửa image/command/volumes. Đây có thể là **quyền hẹp hơn** cho người chỉ cần điều chỉnh capacity.

Nhưng nó vẫn có rủi ro availability/cost: scale về 0 có thể làm ứng dụng ngừng phục vụ, scale lên rất cao có thể chiếm resources.

Nếu chỉ cần xem rollout/scale status, không cấp update/patch template nếu không cần.

### 5.5. HPA, GitOps và permissions

HPA thường thao tác scale subresource của workload. CI/GitOps controller có thể cần quyền cập nhật Pod templates. Người vận hành có thể chỉ cần quyền đọc/rollout observability.

Tách identities:

```text
Deploy controller: đổi template với guardrails
HPA/controller: cập nhật scale target
On-call observer: get/list/watch resources + events
Debug operator: exec theo break-glass hoặc workflow được duyệt
```

Không cấp tất cả những quyền đó cho cùng một ServiceAccount dùng trong mọi ứng dụng nếu có thể tránh.

---

## 6. Đường đi qua ServiceAccount token khi tạo workload

### 6.1. Pod được cấp danh tính khi chạy

Pod có:

```yaml
spec:
  serviceAccountName: api-backend
```

và có thể nhận projected token theo automount/default hoặc cấu hình explicit.

Bên trong Pod, code có thể dùng token để gọi Kubernetes API dưới danh tính:

```text
system:serviceaccount:<namespace>:api-backend
```

Token được kiểm `audience`, hạn sử dụng, object binding theo Kubernetes authentication semantics, và RBAC quyết định quyền.

### 6.2. Tại sao việc dùng privileged SA trong namespace chung nguy hiểm?

Giả sử:

```text
Namespace tools:
  SA deployment-bot → RoleBinding cho phép manage workloads
  SA secret-sync     → get/list secrets
  SA app-default     → không có quyền nhạy cảm

Một người được create pods trong namespace tools.
```

Nếu người đó được tạo Pod với `serviceAccountName: secret-sync` và Pod thực sự nhận token được apiserver chấp nhận, họ có thể yêu cầu code trong Pod gọi Kubernetes API dưới **danh tính của secret-sync**.

Kubernetes RBAC không tự ràng buộc `create pods` với một danh sách SA cho phép sử dụng. Cần một policy chuyên biệt như ValidatingAdmissionPolicy/OPA Gatekeeper/Kyverno hoặc tổ chức namespace/ownership.

### 6.3. TTL và audience chỉ giảm một phần rủi ro

Projected token có thời hạn/audience rõ là cải tiến quan trọng so với legacy Secret token dài hạn. Tuy vậy:

- Pod đang chạy có thể tiếp tục nhận token mới từ kubelet nếu cấu hình cho phép.
- Code có thể liên tục sử dụng token để gọi API trong suốt Pod lifetime.
- TTL ngắn không sửa RoleBinding quá rộng.
- Audience dành cho kube-apiserver vẫn cho phép gọi các Kubernetes API endpoints mà SA có quyền.
- Xóa Pod/token có các đặc tính revocation khác nhau nếu dựa vào external offline JWT verifiers.

Không lấy TTL 10 phút làm lý do để cho bất kỳ người nào tạo Pod dùng SA `cluster-admin`.

### 6.4. Trường hợp Namespace tách riêng

Nếu mỗi team có namespace và ServiceAccounts riêng, người tạo Pod trong namespace A **không thể chỉ khai báo SA ở namespace B trong `serviceAccountName`** để có danh tính B.

Tuy nhiên, SA trong A có thể được cấp ClusterRoleBinding hoặc Roles ở namespace B. Do đó kiểm tra **quyền hiệu lực**, không suy namespace mặc nhiên là trust boundary tuyệt đối.

---

## 7. `pods/exec`: đọc và sửa bên trong container đang chạy

### 7.1. RBAC subresource

Một rule cho phép exec có thể trông như:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: debug-exec
  namespace: rbac-risk-lab
rules:
  - apiGroups: [""]
    resources: ["pods/exec"]
    verbs: ["create"]
```

Đây là rule **nhạy cảm**. `kubectl exec` đi qua API/kubelet để thực thi process trong một container đang chạy, với user/permissions và namespace constraints của container/runtime.

Các client/protocols cụ thể có thể sử dụng GET/WebSocket hoặc POST theo phiên bản; nhiều workflows thường cần `create pods/exec` và có thể cần quyền đọc Pod để xác định container. Không tự suy chỉ một verb luôn đủ cho mọi tooling.

### 7.2. Exec không tự cho root, nhưng có quyền process của container

`kubectl exec` không tự biến caller thành Linux root trên node. Process được tạo **trong container** với securityContext/container runtime constraints phù hợp.

Tuy nhiên, nếu container chạy bằng root, được cấp capabilities hoặc mount nhạy cảm, người có exec có thể tác động lớn hơn. Ngay cả một non-root process vẫn có thể:

- Đọc những file/config mà application process đọc được.
- Xem environment variables và mounted credentials nếu permissions cho.
- Sửa files/data tại writable mounts.
- Gọi localhost endpoints và network APIs từ container.
- Tương tác application processes theo Linux permissions.
- Thay file tạm/log/cache hoặc tạo side effects.
- Gọi Kubernetes API nếu ServiceAccount token có sẵn và mạng cho phép.

Vì thế **quyền exec vào Pod có SA mạnh** thường tương đương cấp khả năng sử dụng credential ở phạm vi process truy cập được, dù caller không có `get secrets`.

### 7.3. Những trường hợp exec dễ lộ dữ liệu

```text
App Pod:
  /var/run/secrets/.../token
  /mnt/db-credentials/password
  env DB_PASSWORD
  /data/customer_records/
```

Nếu process mà exec tạo có thể đọc những đường dẫn đó, người được exec có thể khai thác thông tin. Đây là lý do môi trường production nên dùng **break-glass/debug approvals**, session recording/audit phù hợp và giới hạn Pod đích.

### 7.4. Exec cũng có rủi ro thay đổi dữ liệu và uptime

Người exec vào Pod có thể:

- Xóa file tạm gây crash.
- Gửi signals tới process ứng dụng khi permissions cho.
- Ghi thay configuration runtime.
- Khởi động workload phụ gây CPU/memory pressure.
- Thực hiện database client commands bằng credentials ứng dụng.
- Tạo dữ liệu không được quản lý bởi desired state/YAML.

Không nên coi `pods/exec` chỉ là quyền "truy cập shell để xem logs". Muốn **xem logs**, thường chỉ cần `get pods/log`; muốn **xem status**, chỉ cần get/list pods/events.

### 7.5. `pods/exec` không nên cấp mặc định cho cả nhóm phát triển

Thiết kế tốt hơn:

- Quyền read-only (`get/list/watch` Pod, Deployment, Events) cho quan sát thường ngày.
- `pods/log` trong phạm vi app/namespace cần thiết và đảm bảo log redaction.
- `pods/exec` chỉ qua tạm thời/JIT/break-glass có xác nhận owner.
- Cấm hoặc hạn chế exec vào Pods nhạy cảm (secrets broker, CI controller, database admin) bằng admission/API policy nếu được hỗ trợ.
- Giảm credential mounts và dùng non-root, read-only rootfs, Pod Security.
- Có audit API calls và kết hợp session auditing phù hợp khi cần; Kubernetes audit **không tự ghi toàn bộ nội dung tương tác exec**.

---

## 8. `pods/attach`, `pods/portforward`, `pods/log` và ephemeral debug

### 8.1. `pods/attach`

`kubectl attach` kết nối vào stdin/stdout/stderr của một process/container đang chạy theo subresource `pods/attach`. Nó không luôn tạo shell mới như exec, nhưng với app interactive có thể quan sát/chèn input.

RBAC rule thường dùng:

```yaml
apiGroups: [""]
resources: ["pods/attach"]
verbs: ["create"]
```

Đánh giá nguy cơ tương tự exec về tác động lên process I/O; có thể cần verb khác tùy client/protocol.

### 8.2. `pods/portforward`

Một rule:

```yaml
apiGroups: [""]
resources: ["pods/portforward"]
verbs: ["create"]
```

có thể cho caller mở tunnel qua API/kubelet tới một port trong Pod.

Rủi ro:

- Truy cập service nội bộ không được public.
- Chạm database/admin debug endpoint lắng nghe trong Pod.
- Vượt một phần kỳ vọng về perimeter network nếu API tunnel path được phép.
- Kết hợp với thông tin credential từ logs/ConfigMaps.

**Không kết luận** port-forward "luôn bypass mọi NetworkPolicy": cách xử lý traffic và node/kubelet tunnel phụ thuộc CNI, proxy, API server và cluster setup. Cần thử/đánh giá đúng topology, không xây chính sách bảo vệ chỉ dựa trên giả định NetworkPolicy áp hoặc không áp đối với tunneled traffic.

### 8.3. `pods/log`

Đọc Pod logs thường dùng subresource:

```yaml
apiGroups: [""]
resources: ["pods/log"]
verbs: ["get"]
```

Không cần exec. Nhưng logs có thể chứa:

- Authorization headers/API tokens do app log sai.
- Connection strings/passwords.
- PII, session identifiers hoặc business data.
- Stack trace với file paths/config.
- Debug payload.

Đọc logs là quyền **thường cấp hơn exec**, nhưng không phải vô hại. Sửa app logging để redact credentials và đặt RBAC/retention/audit phù hợp.

### 8.4. `pods/ephemeralcontainers`

Debug ephemeral containers được thêm qua subresource:

```text
pods/ephemeralcontainers
```

thường với verb `update` hoặc `patch` tùy API/tooling, chứ không chỉ `create pods`.

Ví dụ role mô tả phạm vi (không apply lab):

```yaml
apiGroups: [""]
resources: ["pods/ephemeralcontainers"]
verbs: ["update", "patch"]
```

Rủi ro tùy platform support/security settings:

- Chạy thêm process với image do operator chỉ định.
- Có thể debug/quan sát process namespace của target container khi cấu hình hỗ trợ.
- Nếu privileged policies quá rộng, tăng vùng tấn công.
- Ảnh hưởng resource usage và vận hành Pod.
- Có thể đọc dữ liệu hiện diện qua được mounts/process access tùy OS/runtime.

**Không mặc định ephemeral container được mount mọi volume của app** hoặc có toàn bộ privileges. Cần đọc Pod spec/admission/Pod Security và feature behavior thực tế.

### 8.5. Không dùng debug để tránh review permissions

Nếu một operator không được `pods/exec` trên Pod production, cấp họ `pods/ephemeralcontainers` rộng để "lách" hạn chế là thiết kế sai. Cả hai là quyền debug nhạy cảm.

### 8.6. Bảng chọn verb tối thiểu

| Nhu cầu | Quyền cân nhắc | Không nên cấp thêm nếu không cần |
| --- | --- | --- |
| Xem Pod health | `get/list/watch pods` | `pods/exec` |
| Xem Events | `get/list/watch events` | `update pods` |
| Xem container logs | `get pods/log` | `pods/exec` |
| Tăng replicas | `update/patch deployments/scale` | `patch deployments` template |
| Triển khai image mới | Update/patch workload template qua CD role | `get secrets`, `cluster-admin` |
| Điều tra sâu | JIT `pods/exec` hoặc ephemeral debug | Permanent wildcard RBAC |
| Đọc một ConfigMap | `get configmaps` + `resourceNames` | `get secrets` |
| Kiểm một quyền | `kubectl auth can-i` | `impersonate` tùy tiện |

---

## 9. Đọc Secret: vì sao là quyền cực nhạy cảm?

### 9.1. Secret `data` là Base64, không phải encryption dành cho caller

Một Secret:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: sample-only
  namespace: rbac-risk-lab
type: Opaque
stringData:
  marker: TRAINING_ONLY_NOT_A_REAL_CREDENTIAL
```

được API server chuyển thành `data` base64 khi lưu/đọc object. Nếu caller có `get secrets`, API thường trả **full object data** mà họ có quyền đọc.

Base64 **không bảo mật nội dung**. Nó chỉ là encoding. **Encryption at rest** cho etcd (nếu được cấu hình) và TLS in transit bảo vệ dữ liệu ở các đường khác, nhưng không ngăn principal đã được `get secrets` đọc nội dung.

### 9.2. Phân biệt quyền Secret

| Rule | Tác động |
| --- | --- |
| `get secrets` | Có thể đọc từng Secret theo tên |
| `list secrets` | Có thể lấy nhiều Secrets trong một list |
| `watch secrets` | Có thể quan sát các thay đổi Secret theo selector/permission |
| `create secrets` | Có thể tạo credential/config Secret mới, ảnh hưởng app references nếu name/owner phù hợp |
| `update/patch secrets` | Có thể thay credential/ca/cert, gây outage hoặc giả mạo khi workload tiêu thụ |
| `delete secrets` | Có thể làm mất credential/config, gián đoạn workloads |
| `get pods` | Có thể thấy tên Secret reference, không mặc nhiên đọc Secret data |
| `create pods` | Có thể khiến Pod mount Secret cùng namespace nếu controls cho phép |
| `create serviceaccounts/token` | Có thể nhận SA bearer token, không đồng nghĩa đọc một Secret object qua API |

**`get secrets`** không chỉ rò một "config value". Nó có thể lộ database passwords, certificate private keys, cloud credentials, signing keys, API tokens, docker registry credentials và thông tin nhạy cảm khác.

### 9.3. Không hiển thị Secrets thật trong tài liệu, logs hoặc ticket

Tránh các thao tác trên production:

```bash
# KHÔNG chạy với namespace/Secret thật trong log chia sẻ:
kubectl get secret -A -o yaml
```

Với lab, chỉ kiểm tên/types/key names hoặc lấy kết quả có/không từ token giả, không đưa toàn bộ `data` vào transcript.

Trong incident, dùng secret-management/runbook với secure channel, không paste raw Secret để nhờ đồng nghiệp kiểm.

### 9.4. `list/watch` có thể nguy hiểm hơn `get` một resourceNames

Nếu Role cho phép:

```yaml
resources: ["secrets"]
verbs: ["list", "watch"]
```

và không giới hạn tên theo cách hợp lệ, caller có thể thấy **nhiều Secrets trong namespace** thay vì một object.

Nếu requirement chỉ là đọc một Secret, cân nhắc `get` với `resourceNames` và review xem application thật sự cần direct Secret API hay chỉ cần một volume do platform provision.

### 9.5. `view` role không bao gồm đọc Secret là chủ ý

Kubernetes built-in `view` ClusterRole theo thiết kế thường **không** cấp đọc Secret vì Secrets có thể cho phép quyền sử dụng ServiceAccount credential và các secrets nghiệp vụ. Các default roles được cluster bootstrap/aggregation quản lý và có thể được tùy biến.

Không suy từ tên role `viewer` trong custom CRD/third-party rằng chắc chắn không có Secrets; phải đọc **rules live**.

---

## 10. Sửa Role/ClusterRole và nguy cơ privilege escalation

Một Role:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sample-role
  namespace: rbac-risk-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
```

Nếu người dùng sửa nó thành:

```yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

tập quyền cấp bởi Role tăng rất mạnh. Nếu Role đã được bind cho một ServiceAccount hoặc group, thay đổi này có thể tác động nhiều workloads.

### 10.1. Kubernetes có các phép kiểm ngăn escalation trực tiếp

Theo semantics RBAC API server, để **create/update Role/ClusterRole** có rules chứa permissions vượt những permissions caller hiện có ở scope tương ứng, caller thường phải:

- Đã sở hữu các permissions mà họ muốn ghi trong role tại phạm vi liên quan, **hoặc**
- Có quyền đặc biệt verb **`escalate`** trên `roles` hay `clusterroles` phù hợp.

Do đó, chỉ có `update roles` **không tự bảo đảm** tạo được role wildcard `*` nếu caller không có permissions đó và không có `escalate`.

### 10.2. Vẫn có nhiều lý do `update roles` nguy hiểm

Ngay cả khi escalation check chặn thêm quyền vượt caller, người có `update roles` có thể:

- Gán thêm các permissions **mà caller đã có** cho subjects khác qua binding hiện có.
- Thu hẹp/xóa quyền gây downtime.
- Thay cấu hình RBAC của automation, gây disruption.
- Tác động nhiều subjects nếu role được bind rộng.
- Dùng một privilege set đã rộng của caller làm mức cho phép để mở rộng ra người khác.

Vì vậy phải review **role hiện có được bind ở đâu**, không chỉ bản diff rules.

### 10.3. `escalate` là một verb đặc biệt

Ví dụ rule minh họa (không apply):

```yaml
apiGroups: ["rbac.authorization.k8s.io"]
resources: ["roles"]
verbs: ["escalate"]
```

Quyền này có thể cho phép vượt kiểm soát "caller không được tạo role với permissions cao hơn mình" khi tạo/sửa roles phù hợp.

**Không cấp `escalate` cho CI/CD hoặc namespace admin thông thường**. Chỉ cấp nếu một thành phần quản trị RBAC cần thực sự điều khiển roles và có security review.

### 10.4. Escalation guard không bảo vệ mọi đường gián tiếp

Đây là điểm cốt lõi:

```text
API server ngăn caller tạo Role cao hơn quyền họ có
   ≠
API server ngăn caller tạo Pod dùng privileged SA.
```

Hai đường hành vi khác nhau. RBAC escalation checks trên `roles`/`bindings` **không** thay admission policy về Pod `.spec.serviceAccountName`, Secret volumes, hostPath hoặc privileged containers.

---

## 11. RoleBinding/ClusterRoleBinding: rủi ro `bind` và chủ thể

### 11.1. Binding nối Role tới subject

Một RoleBinding:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lab-view-binding
  namespace: rbac-risk-lab
subjects:
  - kind: ServiceAccount
    name: lab-reader
    namespace: rbac-risk-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-reader
```

Giữ roleRef đúng scope và namespace là quan trọng. Không có field password hay token trong RoleBinding: nó liên kết identity đã được xác thực với rules.

### 11.2. Kubernetes kiểm quyền khi tạo/sửa binding

Khi tạo/sửa RoleBinding/ClusterRoleBinding, Kubernetes thường kiểm caller:

- Đã có các permissions nằm trong role được bind ở scope tương ứng, **hoặc**
- Có verb đặc biệt **`bind`** trên referenced Role/ClusterRole phù hợp.

Vì vậy, chỉ `create rolebindings` **không mặc nhiên** cho phép bind ClusterRole `cluster-admin` nếu caller chưa có toàn bộ rights và không có `bind` phù hợp.

### 11.3. `bind` có thể giới hạn theo `resourceNames`

Ví dụ **minh họa chỉ để đọc**:

```yaml
apiGroups: ["rbac.authorization.k8s.io"]
resources: ["clusterroles"]
resourceNames: ["view"]
verbs: ["bind"]
```

Rule này có thể cho phép actor bind ClusterRole có tên `view` theo scope phù hợp khi họ cũng có quyền tạo RoleBinding cần thiết.

Nhưng phải kiểm cluster role `view` **hiện có rules gì**, và ai có thể sửa nó hoặc aggregation vào nó. `resourceNames: ["view"]` không đảm bảo quyền thật luôn nhỏ nếu ClusterRole `view` bị tăng quyền.

### 11.4. RoleBinding là namespaced; ClusterRoleBinding là cluster-scoped

```text
RoleBinding(namespace=team-a) → ClusterRole(view)
  cấp permissions namespaced tại team-a

ClusterRoleBinding → ClusterRole(view)
  áp quyền được phép bởi role ở phạm vi phù hợp toàn cluster
```

Nếu ClusterRole chứa verbs cho Secrets, một ClusterRoleBinding có thể mở quyền đọc Secrets ở nhiều namespaces. Tất nhiên còn cần permission để tạo ClusterRoleBinding và bind referenced role.

### 11.5. `roleRef` không thể sửa tại chỗ

Kubernetes RBAC `roleRef` trong RoleBinding/ClusterRoleBinding là **immutable**. Muốn đổi referenced role, thường phải **xóa và tạo lại binding** (với quyền tương ứng và quản trị change).

Không viết script patch `roleRef` rồi cho rằng binding sẽ đổi. Thay `subjects` hoặc metadata theo API policy lại là một dạng modification khác, cũng cần review ai được nhận quyền.

### 11.6. Thay subjects cũng nguy hiểm

Một RoleBinding đang bind role mạnh cho ServiceAccount A:

```text
subjects = [ServiceAccount A]
```

Nếu actor có quyền sửa subjects:

```text
subjects = [ServiceAccount A, Group developers]
```

có thể mở quyền rộng tới cả group nếu API validation/escalation checks cho phép. Phải review **ai được bind, không chỉ bind role nào**.

### 11.7. Các groups có blast radius lớn

Ví dụ:

```yaml
subjects:
  - kind: Group
    name: system:serviceaccounts
    apiGroup: rbac.authorization.k8s.io
```

Nhóm `system:serviceaccounts` có thể bao gồm các ServiceAccounts ở nhiều namespaces. Một binding sai ở scope rộng có thể cấp quyền cho rất nhiều workloads.

Tương tự `system:authenticated` bao gồm nhiều authenticated principals; dùng trong high-privilege binding rất nguy hiểm.

### 11.8. Default roles và aggregation

Kubernetes có aggregated ClusterRoles như `admin`, `edit`, `view`; các ClusterRoles mang labels như:

```text
rbac.authorization.k8s.io/aggregate-to-view: "true"
```

có thể được aggregation controller đưa rules vào role đích theo semantics cấu hình. Một role được thêm label để tự động aggregate **có thể đổi quyền hiệu lực của nhiều người**.

Không gắn aggregation labels vào một ClusterRole có quyền Secret/exec mà chưa đánh giá role đích, namespace scope và toàn bộ principals đang được bind. Không sửa built-in RBAC roles trên production chỉ để thử bài lab.

---

## 12. Các quyền đặc biệt khác: `impersonate`, TokenRequest và control plane

### 12.1. `impersonate`

Kubernetes cho phép một caller có quyền đặc biệt yêu cầu API server **xử lý request dưới danh tính khác** khi sử dụng impersonation headers.

Nếu actor có khả năng impersonate một high-privilege user/group/service account đúng phạm vi, họ có thể thực hiện requests theo quyền principal đó trong điều kiện API hỗ trợ.

`kubectl auth can-i --as=...` dùng impersonation và **người chạy phải có quyền impersonate tương ứng**. Lỗi khi dùng `--as` có thể chỉ do caller không được impersonate, không phải chủ thể đích không có quyền.

### 12.2. ServiceAccount TokenRequest

Subresource:

```text
serviceaccounts/token
```

và verb:

```text
create
```

cho phép yêu cầu token mang danh tính một ServiceAccount được chọn, theo API/version, audience và TTL/binding policy.

Ví dụ role **để phân tích rủi ro, không apply**:

```yaml
apiGroups: [""]
resources: ["serviceaccounts/token"]
verbs: ["create"]
```

Cấp rộng rule này có thể cho caller xin token của nhiều ServiceAccounts trong scope nếu không hạn chế, từ đó sử dụng quyền RBAC mà các SAs được cấp.

Kubernetes projected tokens có TTL/audience, nhưng **TTL ngắn không loại bỏ khả năng lạm dụng trong thời hạn hợp lệ**.

Nếu automation chỉ cần token cho một SA cụ thể, cần review `resourceNames`, token audiences, approval workflow, external identity federation và identity policy phù hợp.

### 12.3. Quyền tạo ServiceAccount khác quyền TokenRequest

Một người có `create serviceaccounts` có thể tạo object SA, nhưng **không tự có** quyền `create serviceaccounts/token` theo RBAC rule chỉ định.

Ngược lại, một principal được phép yêu cầu token trên một SA **không phải** người tạo SA.

Tuy nhiên, nếu có cả create workload và khả năng chọn ServiceAccount, caller có thể yêu cầu controller chạy Pod bằng SA khác qua đường gián tiếp, không cần TokenRequest API trực tiếp.

### 12.4. Quyền cấp quyền chứng chỉ và node access

Các API khác cũng có nguy cơ leo thang đặc quyền:

- `certificatesigningrequests/approval`, `signers` và các CSR workflows nếu issuer/approver policy không chặt.
- `nodes/proxy` hoặc node-facing APIs, tùy cấu hình kubelet authz/authn.
- `validatingwebhookconfigurations`, `mutatingwebhookconfigurations` có thể đổi cơ chế admission/validation.
- `namespaces` labels liên quan Pod Security Admission.
- `customresourcedefinitions`/controller-specific policies có thể cho phép mở rộng hành động gián tiếp.
- `secrets` read/update ở các namespace nền tảng ảnh hưởng control-plane components.

Những điều này vượt mục tiêu lab, nhưng cho thấy RBAC review phải xét **API side effects, không chỉ tên resource nghe có vẻ an toàn**.

### 12.5. Tách chức năng quản trị

Một tổ chức nên tách:

```text
Application deployer → sửa template trong namespace với admission chặt
RBAC administrator  → quản lý roles/bindings có review
Security operator    → kiểm policy/audit
Cluster operator     → thay node/issuer/admission configuration
Emergency debug      → được cấp quyền exec JIT trong thời gian ngắn
```

Không có một rule tuyệt đối cho mọi team, nhưng **mọi quyền tạo identity, chạy mã hoặc gắn role phải có owner rõ và audit**.

---

## 13. Mô hình đường leo thang gián tiếp và biện pháp chặn

```mermaid
flowchart TD
    ID["Principal chỉ có một số RBAC rights"] --> W{"Có quyền tạo/sửa workload?"}
    W -->|Có| SPEC["Có thể chỉ định image/command/volumes/ServiceAccount"]
    SPEC --> PODSEC{"Pod Security + admission policies"}
    PODSEC -->|"Không hạn chế phù hợp"| POD["Pod chạy với access mới"]
    PODSEC -->|"Chặn source/SA/privileged cấu hình"| STOP1["Request bị từ chối"]
    POD --> SECRETS["Cùng-namespace Secret mount nếu được phép"]
    POD --> SAT["SA token với quyền đã bind"]
    POD --> NODE["Host access nếu privileged/hostPath không bị cấm"]
    ID --> E{"Có exec/attach/portforward?"}
    E -->|Có| RUN["Thao tác Pod đang chạy/endpoint nội bộ"]
    RUN --> SECRET2["Dữ liệu/credential theo quyền process"]
    ID --> S{"Có get/list/watch secrets?"}
    S -->|Có| DIRECT["API Secret data"]
    ID --> B{"Có sửa roles/bindings?"}
    B -->|Có| GUARD["RBAC bind/escalate permission checks"]
    GUARD -->|"Đã có rights hoặc bind/escalate"| GRANT["Quyền của subjects được mở rộng"]
    GUARD -->|"Không đủ quyền"| STOP2["Forbidden: escalation check"]
```

### 13.1. Ba nhóm controls phải đi cùng nhau

1. **RBAC:** Ai được create workload, exec, read secrets, sửa role/binding/token.
2. **Admission/Pod Security:** Tạo workload thế nào thì được chấp nhận; có thể chọn ServiceAccount nào, mount Secret nào, chạy privileged/hostPath hay không.
3. **Runtime/network/secret management:** Container có quyền đọc gì, token audience/TTL, NetworkPolicy, node isolation, image integrity, secret encryption/audit.

Một giới hạn ở một lớp không tự biến tất cả các lớp khác thành an toàn.

### 13.2. RBAC là ranh giới API, không phải tường lửa process

Một role cấp `get pods` không cho exec vào Pod. Nhưng nếu app tự public debug endpoint với credentials bị lộ, RBAC không kiểm mọi hành động qua **đường ứng dụng/network**.

Ngược lại, một NetworkPolicy ngăn Pod gọi database không trực tiếp ngăn người dùng đọc Secret qua kube-apiserver nếu họ có `get secrets`.

### 13.3. Dữ liệu Secret có thể rò qua nhiều đường

```text
Direct: get/list/watch secrets → API data

Indirect: create workload → Secret volume → process sees content

Existing Pod: pods/exec → mounted Secret / app credentials

Observability: get pods/log → dữ liệu bị app log sai

Identity: serviceaccounts/token hoặc Pod SA → Kubernetes API
```

Cần giảm từng đường phù hợp, không chỉ cấm một verb.

## 14. Chuẩn bị lab an toàn và điều kiện dừng

> **Mục tiêu lab:** Dùng một Namespace **chỉ dành cho bài học** với Pod Security restricted; tạo các ServiceAccounts không có quyền cluster; tạo một Secret mang **chuỗi giả không phải credential**; so sánh quyền `get secrets` với quyền `create pods`; chứng minh một Pod có thể được cấu hình mount Secret giả mà không cần cấp `get secrets` cho user/SA có quyền tạo Pod. Tất cả thao tác có kiểm chứng, không đọc/in raw Secret của production.

### 14.1. Điều kiện môi trường

- Một cluster Kubernetes thử nghiệm, context và namespace rõ owner.
- Có quyền tạo Namespace, ServiceAccount, Role, RoleBinding, Secret và Pod cho lab.
- Cluster có admission/Pod Security và hỗ trợ Linux Pod sử dụng image `busybox:1.36` (hoặc image được phê duyệt có shell tương đương).
- Pod Security `restricted` được hỗ trợ; ví dụ dùng `seccompProfile: RuntimeDefault`, non-root, drop capabilities.
- Không có policies bất ngờ chặn toàn bộ Pods trong lab; nếu admission chặn, **không xóa policy của cluster** để tiếp tục.
- Không dùng dữ liệu thật và không thử trên ServiceAccount/Secret production.
- Không yêu cầu người dùng có `cluster-admin`, `impersonate`, `bind` hoặc `escalate`.

Nếu không có quyền tạo Namespace hoặc không được phép chạy Pod lab, **chỉ đọc YAML và làm phân tích RBAC**; không tìm cách nâng quyền.

### 14.2. Kiểm context trước mỗi lần apply

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

Không thực hành trên context production/shared chưa có phê duyệt. Việc tạo namespace/Pod có thể kích hoạt scheduler, image pulls hoặc node autoscaler trên managed cluster.

### 14.3. Kiểm tra RBAC của operator

```bash
kubectl auth can-i create namespaces

kubectl auth can-i create serviceaccounts \
  -n rbac-risk-lab

kubectl auth can-i create secrets \
  -n rbac-risk-lab

kubectl auth can-i create roles.rbac.authorization.k8s.io \
  -n rbac-risk-lab

kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n rbac-risk-lab

kubectl auth can-i create pods \
  -n rbac-risk-lab

kubectl auth can-i get pods/log \
  -n rbac-risk-lab
```

Các `can-i` chỉ kiểm authorization của API caller, không chứng minh Pod Security hoặc ImagePolicy sẽ cho Pod chạy.

### 14.4. Gắn Pod Security restricted trên namespace **do bạn tạo**

Tạo file `lab-namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: rbac-risk-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Apply:

```bash
kubectl apply --dry-run=server -f lab-namespace.yaml
kubectl apply -f lab-namespace.yaml

kubectl get namespace rbac-risk-lab --show-labels
```

**Quan trọng:** Nếu `rbac-risk-lab` đã tồn tại và không chắc owner, **không** tự thay Pod Security labels ở đó; chọn namespace mới được platform cho phép. Thay đổi PSA labels của namespace dùng chung có thể ảnh hưởng nhiều workloads.

### 14.5. Vì sao lab vẫn dạy được rủi ro khi Pod Security restricted?

Restricted Pod Security giúp giảm những kiểu Pod nguy hiểm như privileged, hostPath, host namespace access, nhưng nó **không tự động cấm tham chiếu mọi Secret trong namespace** hay kiểm danh sách ServiceAccount mà developer được sử dụng.

Do đó lab vẫn làm rõ **đường truy cập Secret qua Pod** mà không đụng host hoặc cluster-admin. Đây chính là lý do RBAC cần kết hợp **admission rules chi tiết hơn**, không chỉ PSA.

---

## 15. Manifest nền: ba ServiceAccounts và một Secret giả

File `lab-identities-and-marker.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-pod-author
  namespace: rbac-risk-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-reader
  namespace: rbac-risk-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-runtime
  namespace: rbac-risk-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Secret
metadata:
  name: lab-marker
  namespace: rbac-risk-lab
  labels:
    app: rbac-risk-demo
type: Opaque
stringData:
  marker: TRAINING_ONLY_NOT_A_REAL_CREDENTIAL
```

Ba ServiceAccounts:

| ServiceAccount | Dùng cho | Quyền định cấp |
| --- | --- | --- |
| `lab-pod-author` | Principal minh họa người tạo workload | Chỉ một số thao tác trên Pod trong namespace lab |
| `lab-reader` | Principal đọc status | `get/list` Pods, Events |
| `lab-runtime` | Danh tính của Pod chạy | Không có RoleBinding nhạy cảm trong bài |

Secret `lab-marker` **không chứa credential thật**, chỉ chuỗi đánh dấu.

### 15.1. Vì sao đặt `automountServiceAccountToken: false`?

Lab không cần Pod tự gọi Kubernetes API. Tắt automatic token mount giảm khả năng lộ bearer token ngoài phạm vi nội dung bài.

Điều đó **không** chặn Pod tự project token nếu spec/admission cho phép, nên trong các manifest thực hành ta còn thêm `automountServiceAccountToken: false` ở Pod.

### 15.2. Apply và xác minh chỉ tên objects

```bash
kubectl apply --dry-run=server \
  -f lab-identities-and-marker.yaml

kubectl apply -f lab-identities-and-marker.yaml

kubectl -n rbac-risk-lab get serviceaccounts

kubectl -n rbac-risk-lab get secret lab-marker \
  -o custom-columns=NAME:.metadata.name,TYPE:.type
```

**Không** chạy `kubectl get secret lab-marker -o yaml` để minh họa trên production. Dữ liệu Secret lab ở đây không nhạy cảm, nhưng bài cố tình thực hành **thói quen không xuất Secret data**.

### 15.3. Cảnh báo về `stringData`

`stringData` giúp nhập secret giả ở dạng dễ đọc khi apply. API server sẽ lưu trả về `data` Base64 tương ứng. **Không dùng YAML có `stringData` chứa mật khẩu thật trong Git repo** hoặc artifact của hệ thống học liệu.

Với production, dùng secret-management flow được phê duyệt, encryption at rest, GitOps secret encryption/sealed secrets/external secret manager khi phù hợp.

---

## 16. Manifest Roles/RoleBindings tối thiểu cho hai principals

File `lab-rbac.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lab-pod-author
  namespace: rbac-risk-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["create", "get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lab-pod-author
  namespace: rbac-risk-lab
subjects:
  - kind: ServiceAccount
    name: lab-pod-author
    namespace: rbac-risk-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: lab-pod-author
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lab-reader
  namespace: rbac-risk-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lab-reader
  namespace: rbac-risk-lab
subjects:
  - kind: ServiceAccount
    name: lab-reader
    namespace: rbac-risk-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: lab-reader
```

### 16.1. Các quyền cố ý KHÔNG cấp

`lab-pod-author` **không có** các rules:

```text
get/list/watch secrets
create serviceaccounts/token
create rolebindings
update roles
bind, escalate, impersonate
create pods/exec
create deployments
```

`lab-reader` chỉ đọc Pod/Event metadata. Nó không có `pods/log`, `pods/exec`, Secret access hay quyền tạo Pod.

### 16.2. Vì sao `lab-pod-author` có `get pods/log`?

Để người học có thể thấy kết quả kiểm thử "marker được mount" nếu họ thực hành bằng danh tính Pod author **trong môi trường lab đã được phép**.

Trong production, `pods/log` nên được review riêng. Nó có thể lộ dữ liệu khi app log nhầm; đừng gộp `get pods/log` với `create pods` thành một quyền mặc định trên mọi namespace.

### 16.3. Áp RBAC

```bash
kubectl apply --dry-run=server -f lab-rbac.yaml

kubectl apply -f lab-rbac.yaml

kubectl -n rbac-risk-lab get roles,rolebindings

kubectl -n rbac-risk-lab describe role lab-pod-author

kubectl -n rbac-risk-lab describe rolebinding lab-pod-author
```

Các `describe` và `get` này là **đọc trạng thái**, không sửa các Roles khác của cluster.

### 16.4. Tại sao binding không tự cấp Secret permission?

Role `lab-pod-author` không có resource `secrets`, nên binding đó không trực tiếp tạo rule RBAC `get secrets`.

Nhưng **quyền `create pods` có tác động khác** khi API chấp nhận một Pod tham chiếu Secret. Phần tiếp theo kiểm điều đó bằng Secret giả.

---

## 17. Lab chủ đạo: `create pods` không phải `get secrets`, nhưng vẫn có đường gián tiếp

### 17.1. Mô hình

```text
RBAC principal: ServiceAccount lab-pod-author
  create/get/list pods, get pods/log
  KHÔNG có get/list secrets

Pod template do người tạo kiểm soát:
  serviceAccountName=lab-runtime
  secret volume → lab-marker
  container chỉ kiểm file có dữ liệu (không in value)
```

Trên Kubernetes chuẩn, kubelet có thể mount Secret cùng namespace cho Pod được phép chạy. **Pod Security restricted không tự ngăn volume kiểu Secret này.**

### 17.2. Manifest `lab-marker-check.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-marker-check
  namespace: rbac-risk-lab
  labels:
    app: rbac-risk-demo
spec:
  serviceAccountName: lab-runtime
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: check
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          if [ -s /var/run/lab-marker/marker ]; then
            echo "MARKER_MOUNTED"
          else
            echo "MARKER_NOT_FOUND"
            exit 1
          fi
      volumeMounts:
        - name: marker
          mountPath: /var/run/lab-marker
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  volumes:
    - name: marker
      secret:
        secretName: lab-marker
        defaultMode: 0444
```

### 17.3. Những biện pháp giảm rủi ro trong manifest

- Chỉ dùng Secret `lab-marker` có giá trị đào tạo giả.
- Script chỉ in `MARKER_MOUNTED` hoặc `MARKER_NOT_FOUND`, **không in dữ liệu Secret**.
- Root filesystem chỉ đọc, container non-root, `allowPrivilegeEscalation: false`, drop Linux capabilities.
- Không có hostPath, privileged, host namespaces, host port hoặc Service public.
- `automountServiceAccountToken: false`, Pod chạy bằng `lab-runtime` không được grant RBAC nhạy cảm.
- Pod chạy một command rồi kết thúc, không tạo vòng lặp hoặc external requests.
- Có CPU/memory limits nhỏ và namespace riêng.

**Không sửa ví dụ để tham chiếu Secrets thật**, và không đổi command thành xuất secret value trên production. Mục tiêu là mô tả rủi ro để thiết kế policy, không trích xuất credential.

### 17.4. Apply bằng operator của namespace lab

```bash
kubectl apply --dry-run=server -f lab-marker-check.yaml

kubectl apply -f lab-marker-check.yaml

kubectl -n rbac-risk-lab wait \
  --for=jsonpath='{.status.phase}'=Succeeded \
  pod/lab-marker-check --timeout=120s
```

Pod `Succeeded` không có condition `Ready=True` như Pod chạy service lâu dài. Vì thế dùng phase wait hoặc:

```bash
kubectl -n rbac-risk-lab get pod lab-marker-check -o wide
```

Nếu Pod bị admission từ chối, đọc error/Events; không tắt restricted policy để "cho chạy bằng mọi giá".

### 17.5. Kiểm output chỉ là dấu hiệu

```bash
kubectl -n rbac-risk-lab logs pod/lab-marker-check \
  -c check
```

Kỳ vọng:

```text
MARKER_MOUNTED
```

Điều này chứng minh **process trong Pod có thể thấy file từ Secret giả được kubelet mount**, không có nghĩa ta đã cấp trực tiếp `get secrets` cho `lab-pod-author`.

### 17.6. Kiểm RBAC actor có direct Secret permission không

Nếu bạn có quyền impersonate để làm authorization review trên **sandbox**, có thể thực hiện:

```bash
kubectl auth can-i create pods \
  --as=system:serviceaccount:rbac-risk-lab:lab-pod-author \
  -n rbac-risk-lab

kubectl auth can-i get secrets \
  --as=system:serviceaccount:rbac-risk-lab:lab-pod-author \
  -n rbac-risk-lab

kubectl auth can-i get pods/log \
  --as=system:serviceaccount:rbac-risk-lab:lab-pod-author \
  -n rbac-risk-lab
```

Dự kiến với **duy nhất các bindings của bài**:

```text
create pods     → yes
get secrets     → no
get pods/log    → yes
```

**Nếu người chạy không có quyền `impersonate`, các lệnh `--as` sẽ bị từ chối.** Đó là đúng policy; **không cấp impersonate chỉ để hoàn thành bài lab**. Bạn vẫn có thể đọc Role/RoleBinding và quan sát Pod theo quyền operator của namespace lab.

### 17.7. Điều gì nếu actor thực sự tạo Pod đó?

Một actor có `create pods` có thể gửi Pod spec như trên tới API server, nếu resource/admission policies cho phép. Sau đó kubelet có thể mount Secret giả vào Pod; actor có `pods/log` có thể thấy kết quả.

Với một Secret thật, một Pod template **không cần in raw Secret ra logs** vẫn có thể cố truy cập credential và dùng nó cho một dịch vụ. Đây là lý do defense phải ngăn **đường gián tiếp**, không chỉ direct `get secrets`.

**Lab không yêu cầu dùng stolen credentials hoặc chạy dưới danh tính của người khác.**

### 17.8. Diễn giải đúng giới hạn

- Không phải `create pods` luôn thành công: có admission, quotas, scheduling, policy, Secret not found.
- Không phải Secret từ namespace khác có thể mount trực tiếp vào Pod của namespace lab.
- Không phải RBAC `get secrets` bị bỏ qua ở API: kubelet/service identity thực hiện việc chuẩn bị volume.
- `readOnly` chỉ ngăn ghi từ container vào Secret volume; process có quyền đọc vẫn có thể xử lý nội dung.
- Secret `lab-marker` không phải credential, nên demo an toàn không cho thấy mức độ thiệt hại của việc lộ credentials thật.
- Những controls như policy giới hạn Secret reference theo Pod creator/namespace/labels có thể từ chối Pod, làm phép thử không áp dụng trên cluster đó.

---

## 18. Lab phụ: quan sát tác động của `pods/exec` trên một Pod không nhạy cảm

> Không thực hiện exec trên database/secret broker/production Pod trong bài này. Dùng một Pod BusyBox riêng chỉ chạy `sleep`, không mount Secret và không có quyền Kubernetes API.

### 18.1. Manifest `lab-debug-target.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-debug-target
  namespace: rbac-risk-lab
  labels:
    app: rbac-debug-demo
spec:
  serviceAccountName: lab-runtime
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 360000"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

### 18.2. Apply và chờ Ready

```bash
kubectl apply --dry-run=server -f lab-debug-target.yaml

kubectl apply -f lab-debug-target.yaml

kubectl -n rbac-risk-lab wait \
  --for=condition=Ready pod/lab-debug-target --timeout=120s
```

### 18.3. Kiểm quyền exec của **chính bạn**

```bash
kubectl auth can-i create pods/exec -n rbac-risk-lab

kubectl auth can-i get pods/log -n rbac-risk-lab
```

Nếu không có exec, dừng. Không dùng một credential khác hoặc tăng RBAC để hoàn thành lab.

### 18.4. Exec chỉ chạy command không gây hại

Nếu có quyền và Pod không nhạy cảm:

```bash
kubectl -n rbac-risk-lab exec lab-debug-target \
  -c app -- id
```

Có thể thử xem đường dẫn không nhạy cảm:

```bash
kubectl -n rbac-risk-lab exec lab-debug-target \
  -c app -- ls -l /etc/hostname
```

Không chạy:

```text
cat /var/run/secrets/.../token
env | grep PASSWORD
cat /run/secrets/* ...
```

trên workload thật. Tập thói quen **không truy xuất dữ liệu nhạy cảm để chứng minh mình có quyền**.

### 18.5. Kết luận của lab exec

Một người được exec **đã có đường tạo process bên trong container**, dù họ không sửa Deployment spec và không được `create pods`.

Nếu đó là Pod chứa DB credentials/app secrets hoặc đang chạy với privileged user, hậu quả có thể vượt xa mục tiêu debug. Vì vậy exec thường phải đi qua approval/session/audit process.

---

## 19. Kiểm quyền hiệu lực: `kubectl auth can-i` và những giới hạn

### 19.1. Kiểm quyền của principal đang đăng nhập

```bash
kubectl auth can-i get pods -n rbac-risk-lab

kubectl auth can-i create pods -n rbac-risk-lab

kubectl auth can-i create pods/exec -n rbac-risk-lab

kubectl auth can-i get pods/log -n rbac-risk-lab

kubectl auth can-i get secrets -n rbac-risk-lab

kubectl auth can-i create serviceaccounts/token \
  -n rbac-risk-lab

kubectl auth can-i create rolebindings \
  -n rbac-risk-lab

kubectl auth can-i update roles -n rbac-risk-lab
```

`can-i` trả quyết định authorization tại thời điểm query, với user hiện tại. Nó **không** mô phỏng đầy đủ điều gì admission sẽ chặn sau RBAC hoặc các hành động gián tiếp của Pod.

### 19.2. Kiểm subresource cụ thể

```bash
kubectl auth can-i create pods/attach -n rbac-risk-lab

kubectl auth can-i create pods/portforward -n rbac-risk-lab

kubectl auth can-i patch pods/ephemeralcontainers -n rbac-risk-lab

kubectl auth can-i update deployments/scale -n rbac-risk-lab
```

Những câu hỏi này tốt hơn "Tôi có edit Pods không?" vì quyền chính xác nằm ở từng verb và subresource.

### 19.3. Kiểm một Secret theo resourceName (authorization check)

```bash
kubectl auth can-i get secrets \
  --resource-name=lab-marker \
  -n rbac-risk-lab
```

Lệnh chỉ kiểm authorization, **không trả Secret data**. Đọc kết quả `yes/no` trong ngữ cảnh current user, không lấy `yes` làm lý do in Secret ra terminal.

### 19.4. Kiểm quyền impersonation chỉ khi đã được phép

```bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:rbac-risk-lab:lab-reader \
  -n rbac-risk-lab
```

Nếu caller không có `impersonate`, request bị từ chối; không chứng minh target SA có hay không có Secret permission. Để kiểm principal khác đáng tin cậy, sử dụng identity của principal đó theo workflow được cấp quyền hoặc một access-review service do platform quản lý.

### 19.5. `kubectl auth can-i --list` không phải phép đọc đầy đủ mọi đường rủi ro

```bash
kubectl auth can-i --list -n rbac-risk-lab
```

Có thể liệt kê các rules đối với current user. Nhưng:

- Nó không mô hình hóa tác động gián tiếp của `create pods` tới Secret/ServiceAccount.
- Các authorizers khác ngoài RBAC hoặc restrictions theo conditions có thể cần giải thích riêng.
- Nó không dự đoán Pod Security/admission/NetworkPolicy.
- Nó có thể khó diễn giải với aggregated roles, impersonation, nonResourceURLs và resourceNames.

Dùng nó để **khởi đầu review**, rồi kiểm các resource/verb cụ thể và actual bindings.

### 19.6. Quyền `create` khó giới hạn bằng `resourceNames`

Ví dụ:

```yaml
resources: ["pods"]
resourceNames: ["approved-pod"]
verbs: ["create"]
```

không phải cách đáng tin để nói "chỉ được tạo Pod tên approved-pod", vì authorization cho create thường chưa có `resourceName` tương ứng để match trước khi object được tạo.

Để giới hạn **Pod có thể tạo** theo image, serviceAccountName, Secret refs, host access hoặc labels, dùng admission policies, namespaces và workflow approvals thay vì trông vào `resourceNames` ở verb create.

---

## 20. Đọc RoleBindings/ClusterRoleBindings đúng cách

### 20.1. Không chỉ đọc một Role

Một principal có thể nhận permissions qua nhiều đường:

```text
RoleBinding(namespace A) → Role X
RoleBinding(namespace A) → ClusterRole edit
ClusterRoleBinding → ClusterRole Y
RoleBinding(namespace B) → ClusterRole view
```

Vì RBAC additive, chỉ xem Role X sẽ thiếu quyền còn lại.

### 20.2. Các lệnh read-only

```bash
kubectl -n rbac-risk-lab get roles

kubectl -n rbac-risk-lab get rolebindings

kubectl -n rbac-risk-lab describe role lab-pod-author

kubectl -n rbac-risk-lab describe rolebinding lab-pod-author
```

Nếu RBAC cho phép đọc cluster-scope:

```bash
kubectl get clusterroles

kubectl get clusterrolebindings
```

**Không** dùng `-o yaml` để xuất toàn bộ RBAC production ra log công khai nếu môi trường coi cấu trúc permissions/subjects là thông tin nhạy cảm.

### 20.3. Đọc theo hướng "subject nhận quyền gì?"

Khi review `RoleBinding`:

1. Xác định `metadata.namespace`.
2. Đọc từng subject: `kind`, `name`, `namespace` hoặc group/user.
3. Đọc `roleRef.kind` và `roleRef.name`.
4. Nếu RoleRef là `Role`, đọc đúng Role **cùng namespace**.
5. Nếu RoleRef là `ClusterRole`, đọc ClusterRole rules và hiểu scope binding namespaced.
6. Kiểm các bindings khác cũng có thể match subject hoặc nhóm.
7. Kiểm aggregated ClusterRole rules nếu role đích được aggregate.
8. Xác minh action cụ thể bằng access review khi có quyền và audit nếu cần.

### 20.4. Đọc theo hướng "resource này ai có thể tác động?"

Với Secret `payments-db-password`:

- Ai có `get/list/watch secrets` ở namespace?
- Ai có `create/patch pods`, `deployments`, `jobs` để mount Secret?
- Ai có `pods/exec` vào Pod đã mount Secret?
- Ai có `create serviceaccounts/token` cho SA được cấp quyền đọc Secret?
- Ai có quyền sửa Role/RoleBinding granting these permissions?
- Ai có quyền sửa admission policies/Pod Security labels?
- Logs/monitoring/backup nào có thể chứa Secret data?

Đây là **review quyền theo tài sản cần bảo vệ**, không chỉ theo tài khoản.

### 20.5. Review subjects wildcard/groups

Một RoleBinding to group:

```yaml
subjects:
  - kind: Group
    name: system:authenticated
    apiGroup: rbac.authorization.k8s.io
```

có thể match rất nhiều principals được xác thực. Nếu roleRef có `get secrets`, hậu quả nghiêm trọng.

Tương tự, `system:serviceaccounts:<namespace>` và `system:serviceaccounts` là nhóm lớn. Luôn hỏi "**nhóm này bao gồm ai trong cluster thực**?"

### 20.6. Review các role built-in nhưng đừng tự sửa

`view`, `edit`, `admin`, `cluster-admin` có semantics khác nhau; cluster có thể được customize hoặc aggregation rules từ CRDs/plugins.

**Không suy cấp độ quyền chỉ dựa vào tên** và không tự patch built-in ClusterRole trong lab. Nếu cần thay quyền user, tạo role riêng đúng scope với change management.

---

## 21. Bảo vệ quyền tạo workload bằng admission và Pod Security

### 21.1. Pod Security Admission xử lý một phần rủi ro

Namespace label:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
```

giúp yêu cầu Pods đáp ứng Pod Security Standards `restricted` theo version/implementation. Nó có thể chặn privileged containers, hostPath và một số host-namespace/capability configurations.

Nhưng PSA **không phải bộ kiểm**:

- Pod creator được phép sử dụng ServiceAccount nào.
- Pod được tham chiếu Secret nào.
- Images thuộc registry/digest nào.
- Pod được gọi external API nào.
- App có log secrets không.
- Một ServiceAccount đã được ClusterRoleBinding rộng hay không.

Do đó, PSA là **một lớp giảm hại**, không thay RBAC/admission policies chi tiết.

### 21.2. Admission có thể giới hạn `serviceAccountName`

Một policy thiết kế cho workload deployment có thể yêu cầu:

```text
Mọi Pod/Pod template của ứng dụng frontend
  chỉ được dùng ServiceAccount frontend-runtime
```

Nếu một người deploy cố chuyển sang `platform-admin` SA, admission từ chối.

Implementation có thể là Kubernetes ValidatingAdmissionPolicy (CEL, khi feature/provider đáp ứng) hoặc Gatekeeper/Kyverno/custom validating webhook, tùy ecosystem.

Đừng chỉ kiểm **Pod object** khi GitOps cho phép create Deployment/Job templates. Hãy đảm bảo controls ở mọi đường phát sinh Pod, và chặn thay `.spec.template.spec.serviceAccountName` ngoài policy.

### 21.3. Admission có thể giới hạn Secret mounts

Một policy cụ thể có thể:

- Chỉ cho workload với labels/ServiceAccount nhất định tham chiếu Secret đã approved.
- Cấm mount Secrets vào debug/ephemeral workloads nếu policy yêu cầu.
- Không cho dùng `envFrom.secretRef` với Secret nhạy cảm.
- Chặn Pod tạo bởi principal không được phép đưa Secret name vào volume refs.
- Cấm secrets qua environment variables đối với workloads cần rotation/secret-manager.
- Đặt audit cho mọi thay đổi Secret references.

Tuy nhiên, không có **RBAC field-level rule sẵn** kiểu "người này được create Pods nhưng không được thêm `secretKeyRef`" cho Pod.spec. Cần validation/admission ngoài RBAC thông thường.

### 21.4. Admission engine cũng là tài sản cần bảo vệ

Nếu một user có quyền:

```text
update validatingwebhookconfigurations
update validatingadmissionpolicies
patch namespaces labels pod-security.kubernetes.io/enforce
```

họ có thể vô hiệu/bypass một số controls nếu không có governance. Phải giới hạn ai được sửa chính sách và cơ chế ngoại lệ.

### 21.5. Policy fail-open và fail-closed

Admission webhooks có `failurePolicy` và các modes quan trọng. Nếu policy enforcement service chết và cấu hình **fail-open**, một số requests có thể đi qua không được kiểm. Nếu **fail-closed**, app deployment có thể tạm bị chặn khi admission không hoạt động.

Không tự chọn "Ignore" hay "Fail" mọi nơi. Cần review availability/security tradeoffs, scope selector, timeout và monitoring.

### 21.6. Vì sao không chuyển mọi workload sang một namespace?

Nếu Deployments và privileged platform controllers nằm chung namespace với ServiceAccounts có quyền rộng, một actor có `create Pods` trong namespace đó có nhiều nơi tham chiếu Secret/SA nhạy cảm hơn.

Tách namespaces theo trust boundary và hạn chế quyền create/exec là một cách giảm blast radius, nhưng **không tự loại trừ quyền cluster-wide đã được bind** hoặc shared node attack surfaces.

### 21.7. Các controls bổ sung

- **ResourceQuota/LimitRange:** Giới hạn Pod count/CPU/RAM/storage requests.
- **NetworkPolicy:** Giới hạn network traffic paths của Pod, với CNI enforce.
- **Image signature/registry policy:** Hạn chế image nguy hiểm và supply-chain risks.
- **Pod Security Standards:** Hạn chế privilege/host access.
- **ServiceAccount scope:** SA riêng cho từng workload, RBAC hẹp.
- **Secrets manager/CSI driver:** Cấp credential phù hợp theo app identity/lifecycle.
- **Audit and anomaly detection:** Phát hiện bất thường deploy/exec/secret access.
- **Node pools/isolation:** Tách workloads có trust khác biệt khi cần.

Không một control đơn lẻ đủ cho toàn bộ threat model.

---

## 22. Quyền debug JIT và quy trình break-glass

### 22.1. Vì sao permanent exec nguy hiểm?

Một team vận hành có thể cần xem runtime state trong incident. Nhưng cấp `pods/exec` vĩnh viễn cho toàn namespace production tạo cơ hội lạm dụng/credential extraction ngay cả ngoài incident.

Mẫu giảm rủi ro:

```text
Incident ticket approved
  ↓
JIT role grant to named operator
  ↓
Narrow namespace/target Pod scope if implementation supports
  ↓
Time-limited session, audit and owner present
  ↓
Revoke temporary binding and verify removal
```

### 22.2. Chọn công cụ ít quyền nhất

- `kubectl get/describe`: Xem status/events.
- `kubectl logs`: Xem logs đã redacted.
- Metrics/tracing/health endpoints: quan sát không chạm runtime shell.
- Ephemeral debug container: chỉ khi có approval và policy phù hợp.
- `kubectl exec`: khi các phương án read-only không đủ, có target rõ.

Không mở `pods/exec` rộng chỉ để xem `env`, bởi điều đó có thể lộ credentials được truyền qua environment variables.

### 22.3. ResourceNames không phải công cụ duy nhất chặn exec per Pod

Trong nhiều API subresources, `resourceNames` có thể được sử dụng với request đã có tên Pod cho các verbs phù hợp. Tuy nhiên, client còn cần các rights khác, Pod names có thể thay do rollout, và tạo ephemeral/debug rights có thể tương tác admission theo cách khác nhau.

Để JIT theo workload label hoặc nhóm Pod thay đổi, thường cần authorization proxy/admission policy hoặc platform workflow bổ sung thay vì quản lý hàng trăm role rules theo tên Pod thủ công.

### 22.4. Audit được những gì?

Kubernetes audit có thể lưu:

- Request user/identity/verb/resource/subresource/namespace/name.
- Timestamps và response status.
- Request/response metadata ở các audit levels phù hợp.
- Một số request bodies nếu cấu hình phù hợp.

Nhưng audit **không tự động ghi đầy đủ mọi command/input/output trong một exec session** như một terminal recording system. Không hứa rằng chỉ bật API audit là đủ cho forensic tất cả hành vi exec.

### 22.5. Khi thu hồi quyền JIT

Xóa một RoleBinding tạm sẽ thay authorization cho những requests tương lai (sau propagation/caches), nhưng **không tự thu hồi Secret đã bị sao chép** hoặc một token đã lộ bên ngoài. Để xử lý incident cần khóa/rotate credential theo runbook.

---

## 23. CI/CD và GitOps: quyền triển khai là quyền mạnh

### 23.1. Deployment pipeline có thể thay code chạy trong namespace

Một CI pipeline có `patch deployments` có thể đổi image/command của workload và gắn mounts/SA theo constraints. Nếu pipeline bị compromise, ảnh hưởng tới app/credentials.

**Không xem CI token chỉ có quyền Deployment là một token read-only.**

### 23.2. Tách PR author và deployment controller

Mô hình:

```text
Developer PR
  ↓
Review/CI security checks
  ↓
Signed/approved manifest
  ↓
GitOps controller (narrow deployment identity)
  ↓
Kubernetes API admission
  ↓
Workload runtime
```

Một PR writer không nên đương nhiên có quyền yêu cầu GitOps controller triển khai:

- Privileged Pod.
- Image chưa approved.
- ServiceAccount của platform controller.
- Secret mount ngoài scope.
- RoleBinding tăng quyền.
- Webhook/PSA policy change.

Nếu CD controller có quyền quá rộng và source of truth cho phép user tùy ý sửa manifests, **Git write access** có thể trở thành một đường leo thang gián tiếp.

### 23.3. Không cấp RBAC thay đổi chính sách cho deploy controller trừ khi cần

Nhiều application deploy chỉ cần quản lý Deployment/Service/ConfigMap trong namespace cụ thể. Nếu chart Helm chứa Role/RoleBinding, có thể phải tách phần RBAC do platform admin provision với change review riêng.

Nếu chart cần ClusterRole/ClusterRoleBinding, đó là dấu hiệu cần security/platform approval, không tự thêm `cluster-admin` để chart install thành công.

### 23.4. Server-side dry-run và diff không chứng minh an toàn

```bash
kubectl apply --dry-run=server -f manifest.yaml

kubectl diff -f manifest.yaml
```

giúp kiểm API/admission một phần và xem desired changes, nhưng:

- Không chứng minh image sẽ chạy đúng hoặc không rò Secret.
- Không giả lập toàn bộ effects controller khi scale/rollout.
- Không chứng minh RBAC của runtime SA an toàn.
- Không thay Pod Security/admission policy review.
- Không chứng minh network/host isolation.

Review cả **RBAC permission của deploy principal** và **Pod template resulting authority**.

### 23.5. GitOps reconciliation có thể phục hồi binding đã bị xóa

Nếu một RoleBinding được quản lý bởi Argo CD/Flux/Helm/operator, xóa live object có thể bị controller tạo lại.

Khi cần thu hồi quyền do incident, phải sửa source of truth hoặc tạm dừng reconciliation theo incident policy. Không tuyên bố đã revoke sau một lần `kubectl delete rolebinding` nếu controller tiếp tục reconcile nó.

---

## 24. Troubleshooting: `Forbidden` hay admission denied?

### 24.1. Cây quyết định

```mermaid
flowchart TD
    A["Kubernetes API request thất bại"] --> B{"Authentication hợp lệ?"}
    B -->|Không| C["401: token/certificate/audience/expiry"]
    B -->|Có| D{"Authorization có cho verb/resource/subresource/scope?"}
    D -->|Không| E["403: RBAC/authorizers, roleBindings, bind/escalate"]
    D -->|Có| F{"Admission policy/schema/field validation có cho object?"}
    F -->|Không| G["Pod Security, webhook/CEL, quota, validation"]
    F -->|Có| H{"Controller/scheduler/kubelet có hoàn tất?"}
    H -->|Không| I["Pending, FailedMount, ImagePull, CrashLoop, CNI"]
    H -->|Có| J["Workload hoàn thành/Ready, quan sát effect"]
```

### 24.2. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| `cannot create resource "pods"` | Thiếu RBAC `create pods` | `can-i create pods`, RoleBindings |
| `cannot create resource "pods/exec"` | Thiếu subresource permission | `can-i create pods/exec` |
| `kubectl exec` báo lỗi dù có create pods/exec | Client cần đọc Pod hoặc protocol khác, Pod không Running | `get pods`, `describe`, client/server version |
| `cannot get resource "secrets"` | Chỉ có Pod read, không có Secret get | `can-i get secrets --resource-name` |
| `cannot create resource "serviceaccounts/token"` | Không có TokenRequest permission | `can-i create serviceaccounts/token` |
| `attempt to grant extra privileges` | Role/ClusterRole escalation check | So rules mới với quyền caller, `escalate` policy |
| `attempt to grant extra privileges` khi Binding | Không có quyền role reference hoặc `bind` | Kiểm RoleRef, allowed permissions, binding scope |
| `roleRef is immutable` | Thử patch `roleRef` | Delete/recreate có approval nếu cần |
| Pod `violates PodSecurity "restricted"` | Spec privileged/hostPath/caps/seccomp/user | Đọc violations, sửa Pod spec an toàn |
| Admission webhook denied | Policy image/SA/Secret refs | Xem thông báo admission và platform docs |
| `Forbidden` với `--as` | Caller thiếu impersonate | Không dùng `--as` nếu không được cấp |
| `kubectl logs` Forbidden | Thiếu `get pods/log` | Phân biệt Pods vs pods/log |
| `kubectl port-forward` Forbidden | Thiếu pods/portforward | Kiểm API subresource authorization |
| HPA/Deployment tạo Pod bị Forbidden | Controller/SA/admission/quota | Events ReplicaSet và Pod creation |
| Workload sau rollout dùng SA khác | Template bị thay hoặc admission mutation | Live template, Pod spec, audit |
| RoleBinding tồn tại nhưng quyền không có | RoleRef sai, namespace khác, subject sai | `get rolebinding -o yaml`, SA namespace |
| Quyền vẫn có sau khi xóa binding | Binding khác/ClusterRoleBinding/aggregation | Liệt kê mọi bindings matching principal |
| Pod bị cho chạy dù Role cấm `get secrets` | Pod indirect mount path | Admission policy và runtime template |
| Actor được phép Secret nhưng app vẫn không đọc volume | File permissions/mount failure/Secret name | `describe pod`, `securityContext`, volume refs |
| Node/host access dù namespace RBAC hẹp | Privileged/hostPath policy gaps | PSA, admission, kubelet/node security |

### 24.3. Đọc log và Events theo đúng layer

```bash
kubectl -n rbac-risk-lab get pods -o wide

kubectl -n rbac-risk-lab get events \
  --sort-by=.lastTimestamp

kubectl -n rbac-risk-lab describe pod lab-marker-check

kubectl -n rbac-risk-lab get rolebindings
```

Một lỗi:

```text
Warning FailedMount: secret "lab-marker" not found
```

là vấn đề volume/Secret reference, **không** phải quyền `get secrets` của người chạy Pod. Ngược lại lỗi API `cannot create pods` xảy ra **trước khi Pod tồn tại**.

### 24.4. Tại sao chỉ xem Role này không đủ?

User có thể đã được cấp thêm quyền từ:

- ClusterRoleBinding khác.
- RoleBinding khác trong namespace.
- Group membership ngoài ý định.
- Aggregated roles.
- Impersonation hoặc alternate credentials.
- Một deployment controller nhận yêu cầu từ user qua Git/API rồi thực hiện thay họ.

Cần xác định principal thực được API server audit ghi nhận và workflow đang sử dụng credentials nào.

### 24.5. Khi không có quyền xem bindings toàn cluster

Đây là hành vi RBAC bình thường. Application team có thể:

1. Thu access review `can-i` của chính mình.
2. Cung cấp ServiceAccount/user, namespace, verb/resource/name bị từ chối.
3. Cung cấp Pod Events/admission error không nhạy cảm.
4. Nhờ platform team kiểm cluster bindings/audit/admission/aggregations.
5. Không xin `cluster-admin` chỉ để xem một lý do `Forbidden`.

Không tạo một privileged Pod/DaemonSet để bypass thiếu quyền API.

---

## 25. Kiểm toán và phát hiện abuse theo hành vi

### 25.1. Những sự kiện có giá trị theo dõi

Theo dõi thay đổi:

- `create/patch/update pods` có thêm Secret volumes, env Secret refs, serviceAccountName lạ.
- `create/patch/update deployments`, `jobs`, `cronjobs`, `daemonsets`.
- `create pods/exec`, `pods/attach`, `pods/portforward`, `patch pods/ephemeralcontainers`.
- `get/list/watch secrets` từ identities bất thường hoặc ngoài giờ.
- `create serviceaccounts/token`.
- `create/update/patch rolebindings`, `clusterrolebindings`.
- `create/update/patch roles`, `clusterroles`, đặc biệt `bind/escalate`.
- `impersonate` attempts và token audiences bất thường.
- Thay `pod-security.kubernetes.io/enforce` labels trên Namespaces.
- Thay validating/mutating admission policies và webhooks.
- GitOps controller deploy manifest với image/SA/Secret refs khác approved baseline.

### 25.2. Phân biệt quan sát audit với dữ liệu thực thi

Kubernetes audit có thể ghi request metadata và, theo audit level, một phần request body. Nó **không phải endpoint DLP** tự che toàn bộ Secrets và không mặc định lưu command/stdout của mọi exec session.

Thiết kế logging phải tránh lưu bearer token, Secret data hoặc sensitive request bodies. Security investigations chỉ truy cập audit theo quyền/chính sách retention.

### 25.3. Alert trên thay đổi tạo ra quyền mới

Ví dụ cần cảnh báo:

```text
RoleBinding mới:
  subject = system:serviceaccounts
  roleRef = clusterrole có quyền Secret/exec rộng

Deployment template thay:
  serviceAccountName: high-privilege-operator

Namespace label thay:
  pod-security.kubernetes.io/enforce: privileged
```

Những thay đổi này có thể có mục đích hợp pháp, nhưng cần **review/approval** tương xứng với blast radius.

### 25.4. Audit sau incident không thay runtime containment

Khi đã thấy Pod đang chạy dưới SA mạnh bất ngờ hoặc mount Secret nhạy cảm, xem xét:

- Contain namespace/network/workload theo incident runbook.
- Revoke IAM/RBAC khả thi và rotate compromised credentials.
- Kiểm pods/exec logs và changes to Pod templates.
- Bảo toàn evidence an toàn.
- Kiểm GitOps source of truth để tránh phục hồi cấu hình yếu.
- Không xóa tất cả Pods hoặc Secrets hàng loạt chỉ để “sạch” khi chưa phân tích impact.

## 26. Những tình huống thực tế và cách đánh giá rủi ro

### 26.1. Tình huống A — Developer không có `get secrets` nhưng được `create pods`

**Hiện trạng:**

```text
Namespace project-a
  Secret: db-password
  ServiceAccount: app
  Developer role: create/get/list pods
  Developer role: không có get secrets
```

**Vấn đề:** Developer có thể yêu cầu tạo Pod tham chiếu `db-password` trong cùng namespace, nếu cluster không có admission hạn chế nguồn Secret. Process trong Pod có thể đọc file Secret được mount.

**Phòng vệ:** Không chỉ xóa `get secrets`; cần kiểm Pod create rights và policies giới hạn được phép tham chiếu Secret nào, dùng SA nào, image nào. Phân vùng namespace theo trust level, quản lý Secret theo workload identity.

**Điều không nên làm:** Không chứng minh bằng cách mount và in mật khẩu database production. Dùng Secret giả trong lab như phần 17.

### 26.2. Tình huống B — Chỉ có quyền `patch deployments`, không có `create pods`

**Hiện trạng:** Một pipeline được sửa Deployment template, nhưng không được tạo Pods trực tiếp.

**Vấn đề:** Pipeline có thể thay image, command, environment, SA hoặc volume references. Deployment controller tạo ReplicaSet/Pods theo template sau đó. Đây là đường chạy mã **gián tiếp**.

**Phòng vệ:** Admission kiểm template/Pods, pin images, giới hạn ServiceAccounts/Secrets, review Git diff, tránh để pipeline sửa chính RBAC/admission policies.

**Câu hỏi kiểm:** Quyền patch có áp cho Deployment nào? Có resourceNames hay namespace scope? Có thể đổi `spec.template` không? Ai approve?

### 26.3. Tình huống C — On-call có `pods/exec` trên Pod chứa Secret

**Hiện trạng:** SRE cần debug một ứng dụng thanh toán.

**Vấn đề:** Exec process có thể đọc credentials mà application user có quyền đọc, gọi localhost admin endpoints hoặc sửa dữ liệu tại writable volume.

**Phòng vệ:** Logs/metrics trước, JIT exec with approval, non-root app, token mounts hạn chế, audit và session policy. Không coi exec là permission chỉ để xem logs.

**Điều không nên làm:** Không dùng `kubectl exec -- env` rồi dán output vào ticket.

### 26.4. Tình huống D — Read-only user có `pods/log`

**Hiện trạng:** User không exec, không đọc Secret, chỉ đọc logs.

**Vấn đề:** Application vô tình log Authorization header hoặc connection URL chứa password. Quyền `pods/log` trở thành đường rò credentials.

**Phòng vệ:** Redaction, allowlist logging, RBAC giới hạn namespace/workload, logging platform permission, retention và secret-scanning. Sửa gốc ứng dụng logging, không chỉ thu hồi logs rồi để header vẫn bị in.

### 26.5. Tình huống E — Một RoleBinding mới trỏ tới ClusterRole mạnh

**Hiện trạng:** Team có quyền tạo RoleBinding trong namespace và muốn trỏ roleRef tới `cluster-admin`.

**Phân tích:** API server RBAC checks thường **không cho phép** bind role chứa rights vượt caller trừ khi caller đã có rights đó hoặc có `bind` phù hợp. Vậy `create rolebindings` riêng lẻ **không tự động** có nghĩa gắn được `cluster-admin`.

**Rủi ro vẫn có:** Caller có thể cấp lại rights đã có, hoặc có `bind` từ một cấu hình sai. ClusterRoleBinding còn có blast radius rộng hơn RoleBinding namespaced.

**Phòng vệ:** Kiểm `bind`, `escalate`, roleRef, subject và scope; review quyền thực chứ không chỉ `create rolebindings`.

### 26.6. Tình huống F — Người được sửa Role có `escalate`

**Hiện trạng:** Một admin role cấp `update roles` cộng `escalate roles`.

**Rủi ro:** Caller có thể tạo/sửa một Role có permissions vượt rights hiện tại trong phạm vi phù hợp, cấp cho subjects đã được bind và mở truy cập ngoài chủ đích.

**Phòng vệ:** Không cấp `escalate` cho application CI/namespace developer; quản trị roles qua platform/security change review.

### 26.7. Tình huống G — RoleRef không đổi được bằng patch

**Hiện trạng:** Team muốn `patch rolebinding` thay `roleRef.name` từ `view` sang `edit`.

**Kết quả:** Kubernetes RBAC `roleRef` immutable, patch không được chấp nhận. Cần delete/recreate với quyền thích hợp nếu thực sự muốn đổi.

**Phòng vệ:** Controlled migration với audit/approval và source of truth; không tạo quyền `delete/create` rất rộng chỉ để một chart "update roleRef" tự do.

### 26.8. Tình huống H — Cấp `create serviceaccounts/token` cho automation

**Hiện trạng:** CI có quyền tạo tokens cho mọi SA trong namespace.

**Rủi ro:** Có thể yêu cầu token ngắn hạn đại diện cho một SA có quyền cao, rồi sử dụng như SA đó trong TTL.

**Phòng vệ:** Giới hạn TokenRequest targets (`resourceNames`/policy theo phù hợp), tạo SA riêng, giảm RBAC, dùng workload identity federation, audit và token audience/TTL.

**Không nhầm:** `serviceaccounts/token create` không giống `serviceaccounts create`.

### 26.9. Tình huống I — `--as` báo Forbidden trong lệnh kiểm quyền

**Hiện trạng:**

```bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:project-a:worker \
  -n project-a
```

Caller nhận `Forbidden`.

**Giải thích:** Có thể caller **không có impersonate permission**; lệnh chưa kiểm quyền của target identity theo cách được phép. Đừng suy target SA bị cấm `get secrets` chỉ vì check thất bại.

**Phòng vệ:** Nhờ platform security owner thực hiện SubjectAccessReview/impersonation review bằng quyền phù hợp; không tự grant impersonation.

### 26.10. Tình huống J — Một ClusterRole được aggregate vào `view`

**Hiện trạng:** Developer tạo ClusterRole gắn `aggregate-to-view: "true"` với permission `get secrets`, nếu họ có quyền thực hiện hành động này.

**Rủi ro:** Aggregation controller có thể đưa rules mới vào aggregated `view` ClusterRole. Nhiều RoleBindings/ClusterRoleBindings sử dụng view sẽ nhận quyền mới.

**Phòng vệ:** Hạn chế ai có quyền tạo/sửa ClusterRoles và aggregation labels, review diffs của aggregated ClusterRoles, audit changes và verify rights trên identities.

### 26.11. Tình huống K — NetworkPolicy default-deny nhưng có `pods/portforward`

**Hiện trạng:** Service nội bộ không public và network policy hạn chế Pod-to-Pod traffic. Operator có API permission portforward.

**Rủi ro:** API tunnel có thể tạo đường tới port trong Pod vượt các giả định của security team về perimeter, tùy dataplane/proxy/CNI.

**Phòng vệ:** Xem portforward như quyền nhạy cảm, xác minh path thực, network/endpoints auth, cấp JIT và audit. Không dựa vào NetworkPolicy làm cơ chế duy nhất bảo vệ admin endpoint.

### 26.12. Tình huống L — Pod Security restricted nhưng attacker chọn SA mạnh

**Hiện trạng:** Pod Security Admission chặn privileged/hostPath, nhưng namespace chứa ServiceAccount có ClusterRoleBinding rộng.

**Rủi ro:** Một Pod non-root restricted vẫn có thể gọi Kubernetes API bằng token của SA đó nếu được phép chọn và mount. PSA **không mặc định chặn chọn SA**.

**Phòng vệ:** Admission giới hạn `serviceAccountName`, ServiceAccount isolation, quyền deploy tối thiểu và RBAC của runtime SA. Pod Security cần nhưng chưa đủ.

### 26.13. Tình huống M — Namespace default SA bị bind `admin`

**Hiện trạng:** Tất cả Pods mặc định dùng ServiceAccount `default`; team cấp role rộng cho SA này.

**Rủi ro:** Nhiều Pods không liên quan nhận quyền, token từ workload yếu có thể có blast radius lớn.

**Phòng vệ:** SA riêng per workload, không grant broad permissions cho `default`, tắt token automount khi không cần, rà ClusterRoleBindings.

### 26.14. Tình huống N — GitOps xóa binding rồi nó xuất hiện lại

**Hiện trạng:** Incident responder xóa RoleBinding nhạy cảm qua `kubectl`, nhưng GitOps controller tái tạo.

**Giải thích:** Live resource đang bị reconcile từ source of truth.

**Phòng vệ:** Thực hiện revoke ở Git/Helm/operator source hoặc theo incident runbook dừng có kiểm soát reconciliation; theo dõi quyền hiệu lực sau hành động. Không kết luận revoked khi binding đã xuất hiện lại.

### 26.15. Tình huống O — `get pods` tiết lộ thông tin

**Hiện trạng:** Role chỉ được xem Pod YAML.

**Rủi ro:** Pod spec có image names, ServiceAccount, Secret references, environment variables hardcode và host scheduling metadata. Nó không mặc định trả Secret `data`, nhưng có thể lộ thông tin cấu trúc cho social engineering hoặc lộ inline credentials.

**Phòng vệ:** Không đưa passwords vào env literal trong Pod specs/Git; giới hạn namespace scope và chia sẻ configs theo cần thiết.

### 26.16. Tình huống P — Workload creator gây cạn tài nguyên

**Hiện trạng:** Người dùng được tạo unlimited Pods/Jobs trong namespace.

**Rủi ro:** Node pressure, Cluster Autoscaler mua thêm nodes, tăng chi phí và làm workload khác chậm.

**Phòng vệ:** ResourceQuota, LimitRange, controller `parallelism`, Pod count quotas, HPA maxReplicas, rate limits và cloud cost alerts.

---

## 27. Bài tập tình huống thực hành

### Bài 1 — Quyền nào phù hợp nhất để chỉ đọc logs?

Một engineer cần xem stdout của Pod trong namespace `team-a`, không cần shell.

**Đáp án:** `get` trên `pods/log` trong phạm vi phù hợp, thường đi kèm `get pods` để tooling chọn Pod. Không mặc định cấp `create pods/exec`.

### Bài 2 — Quyền deploy thay ảnh ứng dụng

CI chỉ cần cập nhật image của Deployment `frontend`.

**Đáp án:** Review quyền `patch/update` Deployment template có hạn chế name/namespace nếu thích hợp, admission restrict images/SA/Secret refs, source control approvals. Không cần `get secrets` hoặc `cluster-admin`.

### Bài 3 — `get secrets` và Base64

Một user có `get secrets`, output có trường `data` Base64.

**Đáp án:** Base64 không mã hóa; nếu RBAC cho phép get Secret, user có thể đọc nội dung qua API. Encryption at rest không thay direct API authz.

### Bài 4 — Có create Pods nhưng không có get Secrets

Actor tạo Pod mount Secret trong cùng namespace.

**Đáp án:** Có thể nếu admission/Pod Security/Secret reference policies cho phép; kubelet mount dữ liệu cho Pod. Đây là quyền gián tiếp cần xử lý.

### Bài 5 — Có get Pods nhưng không create pods/exec

Actor muốn exec vào Pod.

**Đáp án:** `get pods` không tự cho `pods/exec`. Cần subresource authorization phù hợp và tooling prerequisites.

### Bài 6 — `pods/portforward` và NetworkPolicy

Một operator có quyền portforward, nhưng Pod-to-Pod traffic bị default-deny.

**Đáp án:** Không giả định chắc chắn tunnel bị chặn hay luôn bypass; kết quả phụ thuộc implementation. Portforward là quyền nhạy cảm cần review.

### Bài 7 — RBAC `create rolebindings` nhưng không có bind

Actor muốn bind một ClusterRole vượt quyền họ có.

**Đáp án:** Kubernetes thường chặn bằng bind privilege check trừ khi actor có rights tương ứng hoặc verb `bind` phù hợp.

### Bài 8 — `update roles` nhưng không có escalate

Actor muốn thêm quyền `*` vào Role.

**Đáp án:** Không mặc nhiên được. API server có privilege escalation checks; cần có permissions được grant hoặc `escalate`.

### Bài 9 — RoleRef immutable

Actor patch RoleBinding đổi từ Role A sang Role B.

**Đáp án:** RoleRef immutable; cần controlled delete/recreate (đúng permissions/review), không patch tại chỗ.

### Bài 10 — Namespace RoleBinding tham chiếu ClusterRole

RoleBinding ở `team-a` trỏ ClusterRole `view`.

**Đáp án:** Cho phép các namespaced permissions của ClusterRole trong team-a; không biến thành cluster-wide binding.

### Bài 11 — ClusterRoleBinding `view`

ClusterRoleBinding gắn `view` cho một user.

**Đáp án:** Có thể cấp những rights phù hợp ClusterRole trên nhiều namespaces, nên review scope và subject; không suy `view` luôn không nhạy cảm nếu role bị tùy biến/aggregate.

### Bài 12 — Pod template tham chiếu ServiceAccount khác

Developer có quyền tạo Pod trong namespace chứa `app-runtime` và `operator-sa`.

**Đáp án:** Không có per-SA "use" check mặc định chung từ RBAC. Admission cần kiểm ServiceAccount selection, hoặc tách namespace/SA privileges.

### Bài 13 — TokenRequest vs Secret

Actor có `create serviceaccounts/token` nhưng không `get secrets`.

**Đáp án:** Vẫn có thể yêu cầu token đại diện cho SA nếu API cho phép; đó là quyền nhạy cảm riêng.

### Bài 14 — RBAC `resourceNames` và create

Role cho `create pods` với `resourceNames: ["approved-pod"]`.

**Đáp án:** Không phải giải pháp tin cậy giới hạn những Pod được tạo vì create authorization thường không có resourceName match. Dùng admission.

### Bài 15 — Lỗi 403 khi chạy `kubectl auth can-i --as`

**Đáp án:** Có thể principal chạy lệnh thiếu `impersonate`, không thể dùng kết quả để khẳng định target SA thiếu quyền.

### Bài 16 — Pod Security restricted có ngăn đọc Secret qua volume?

**Đáp án:** Không tự động chặn tham chiếu Secret volume; phải có policy Secret references/SA selection nếu cần.

### Bài 17 — ResourceQuota có chặn exec?

**Đáp án:** Không phải quyền `pods/exec`; ResourceQuota chủ yếu giới hạn object/resource consumption, không thay RBAC exec authorization.

### Bài 18 — Debug actor cần xem metrics

**Đáp án:** Ưu tiên metrics/`get pods`/`get events`/`get pods/log` thay vì cấp exec/ephemeralcontainers lâu dài.

### Bài 19 — Workload controller tạo Pod

Developer có `create deployments` nhưng không `create pods`.

**Đáp án:** Controller có thể tạo Pods dựa theo template; đây vẫn là quyền chạy workload gián tiếp cần admission controls.

### Bài 20 — RoleBinding cấp cho Group lớn

RoleBinding trỏ `system:serviceaccounts`.

**Đáp án:** Subject có phạm vi rộng, có thể match nhiều SAs; review và thay bằng SA cụ thể nếu có thể.

### Bài 21 — Aggregated ClusterRole

Một ClusterRole có label `aggregate-to-edit: true`.

**Đáp án:** Có thể góp rules vào aggregated `edit` ClusterRole, ảnh hưởng nhiều principals đã bind; cần security review.

### Bài 22 — Người có quyền get pods/log thấy token

**Đáp án:** Đây là logging defect cộng RBAC rộng. Xóa token khỏi logs/rotate credential và giảm quyền logs nếu cần, không coi read-only access an toàn.

### Bài 23 — RoleBinding bị xóa nhưng quyền vẫn còn

**Đáp án:** Có thể có binding khác hoặc ClusterRoleBinding, aggregation, impersonation hoặc reconciliation. Kiểm quyền hiệu lực và source of truth.

### Bài 24 — Delete RoleBinding có vô hiệu token SA không?

**Đáp án:** Không trực tiếp. Token có thể còn hợp lệ về authentication, nhưng authorization tương lai dựa vào quyền đã cập nhật; credentials/data đã lộ cần xử lý riêng.

### Bài 25 — `pods/exec` có luôn là root trên node?

**Đáp án:** Không. Nó tạo process trong container theo runtime/permissions hiện có. Nhưng đủ để đọc/tác động những resources process được phép.

### Bài 26 — Hạn chế quyền bằng `resourceNames`

Một Role chỉ cho `get secrets` với `resourceNames: ["app-config"]`.

**Đáp án:** Giới hạn direct get theo tên; không tự hạn chế Pod creator tham chiếu Secrets khác.

### Bài 27 — Ai được phép sửa Pod Security labels?

**Đáp án:** Chỉ principals quản trị namespace/policy theo governance phù hợp; quyền sửa Namespace labels có thể làm yếu enforcement.

### Bài 28 — Readiness/Deployment rollout bị ảnh hưởng sau RBAC revoke

**Đáp án:** Nếu runtime SA cần quyền API hợp pháp bị thu hồi, app có thể lỗi; cần kiểm least-privilege requirements, audit và rollout/rollback, không trả lại cluster-admin tùy tiện.

### Bài 29 — `kubectl get all` có liệt kê hết RBAC/Secrets không?

**Đáp án:** Không. Phải query các loại resource cụ thể (`roles`, `rolebindings`, `secrets`, v.v.) trong phạm vi quyền.

### Bài 30 — Vì sao nên tách namespace của operator và application?

**Đáp án:** Giảm cơ hội developer được tạo Pod trong namespace chứa ServiceAccount/Secret của platform controller có quyền mạnh, kết hợp admission và cluster RBAC controls.

### Bài 31 — CI được patch Deployment nhưng không được patch Role

**Đáp án:** Vẫn có thể tác động Pod template và runtime identity; phải review Pod Security/admission và source control.

### Bài 32 — Bằng chứng gì chứng minh `can-i` có quyền tạo Pod nhưng admission chặn?

**Đáp án:** Authorization review có thể trả yes, trong khi `kubectl apply --dry-run=server` hoặc create thật bị policy trả admission denied với lý do cụ thể.

### Bài 33 — Vì sao một Pod non-root có thể nguy hiểm?

**Đáp án:** Dù không thể host compromise bằng root như privileged Pod, nó vẫn có thể đọc mounted Secrets/SA token hoặc gọi network APIs theo credentials của app.

### Bài 34 — Một Pod có SA token ngắn hạn thì có thể sử dụng RBAC lâu dài không?

**Đáp án:** Pod vẫn chạy, kubelet có thể refresh token khi được phép; TTL ngắn của từng token không làm Pod tự hết quyền sau 10 phút.

### Bài 35 — Khi gặp `attempt to grant extra privileges`, có nên cấp `escalate`?

**Đáp án:** Không mặc định. Cần hiểu rights trong Role/Binding, scope và owner; thường sửa design hoặc xin approved RBAC change.

### Bài 36 — Làm sao giảm rủi ro exec khi cần sự cố khẩn cấp?

**Đáp án:** JIT/break-glass permissions, narrower target, approval, audit/session logging phù hợp, credential scoping và remove binding sau incident.

---

## 28. Checklist review một quyền Kubernetes trước khi cấp

### 28.1. Checklist RBAC

| Câu hỏi | Cách kiểm |
| --- | --- |
| Caller là User, Group hay ServiceAccount? | Authentication/audit identity |
| Scope là một namespace hay cluster-wide? | RoleBinding vs ClusterRoleBinding |
| Rule có `apiGroups`/resource/verb đúng không? | Role/ClusterRole live YAML |
| Có wildcard `*` không? | Cần giải thích từng wildcard |
| Có `get/list/watch secrets` không? | Review dữ liệu nhạy cảm |
| Có create/patch workloads không? | Review Pod template và controller flow |
| Có `pods/exec/attach/portforward` không? | JIT/incident-only if possible |
| Có `pods/ephemeralcontainers` không? | Debug policy + Pod Security |
| Có TokenRequest/impersonation không? | Điều tra identity acquisition |
| Có RBAC `bind/escalate` không? | Security approval |
| Có binding tới group rộng không? | Read subjects + group membership |
| Có ClusterRole aggregation không? | Read live aggregated rules |
| Có quyền sửa admission/PSA không? | Kiểm namespace/webhook/policy ownership |
| Có thêm binding khác của cùng subject không? | Cộng gộp effective permissions |
| Ai có thể đổi GitOps source? | Repo access/CI/CD roles |
| Quyền có expiry/review date không? | JIT/re-certification process |

### 28.2. Checklist đặc thù với workload creation

```text
[ ] Pod/Job/Deployment được chạy dưới SA nào?
[ ] Có thể chọn ServiceAccount mạnh hơn hay không?
[ ] Admission có giới hạn SA selection theo team/workload?
[ ] Pod có thể tham chiếu Secrets nào?
[ ] Có policies giới hạn Secret volume/env references?
[ ] Pod Security enforce restricted/baseline đúng namespace?
[ ] Có thể dùng hostPath, privileged, hostPID, hostNetwork?
[ ] Image provenance/registry/digest policies có được enforce?
[ ] ResourceQuota/LimitRange giúp hạn chế DoS/cost?
[ ] NetworkPolicy (CNI enforce) giới hạn egress có cần thiết?
[ ] App logs có thể lộ bearer/Secret data?
[ ] Runtime SA RBAC được kiểm riêng khỏi deploy principal?
[ ] GitOps deploy identity có thể tự sửa chính RBAC/policies không?
[ ] Audit nhận biết được actor và Pod template changes?
```

### 28.3. Checklist cho quyền exec

```text
[ ] Có thật sự cần exec hay metrics/logs đã đủ?
[ ] Target Pods chứa credentials/PII nhạy cảm gì?
[ ] Exec process chạy dưới UID/GID/capabilities nào?
[ ] Pod có mounted ServiceAccount tokens và Secrets không?
[ ] Quyền exec có scope/time-limit/JIT approval không?
[ ] Audit/session capture phù hợp security/privacy policy?
[ ] Có thể tách debug với production identity không?
[ ] Operator hiểu không được log/print raw tokens?
[ ] Có rollback nếu exec làm thay trạng thái ứng dụng?
```

### 28.4. Checklist cho RoleBinding change

```text
[ ] Binding namespace và RoleRef đúng scope?
[ ] `roleRef` thuộc Role hay ClusterRole?
[ ] Rules thực của referenced role là gì?
[ ] Có wildcard/Secrets/exec/token/bind/escalate không?
[ ] Subjects là chính xác user/SA hay group rộng?
[ ] Aggregation làm thay role rules theo thời gian không?
[ ] Actor có quyền bind referenced role và rights tương ứng?
[ ] Có RoleBindings khác cấp cùng permissions?
[ ] GitOps/operator có reconcile lại changes không?
[ ] Có approval/audit/rollback plan?
```

---

## 29. Kế hoạch giảm rủi ro theo giai đoạn

### 29.1. Bước 1 — Lập inventory

Đối với mỗi namespace:

- Users, groups và ServiceAccounts có quyền truy cập.
- Roles/ClusterRoles được bind.
- Workload creation/update permissions.
- Debug subresources (exec/attach/portforward/ephemeralcontainers).
- Direct Secrets readers.
- High-privilege ServiceAccounts có thể được Pod creators sử dụng.
- Pod Security enforcement và policies về ServiceAccount/Secret references.
- CI/GitOps controllers và source repositories.
- Namespace/cluster admin ownership.

### 29.2. Bước 2 — Phân loại quyền có tác động gián tiếp

Các quyền cần review ưu tiên:

```text
create pods, deployments, jobs, cronjobs, daemonsets
patch/update workload Pod templates
create pods/exec, pods/attach, pods/portforward
patch/update pods/ephemeralcontainers
get/list/watch secrets
create serviceaccounts/token
create/patch rolebindings, clusterrolebindings
create/update roles, clusterroles
bind, escalate, impersonate
mutate admission policies / PSA namespace labels
```

Đây là danh sách **hướng đánh giá**, không phải một Role rule để apply.

### 29.3. Bước 3 — Thu hẹp scope và tách identities

- SA riêng per workload.
- CI/CD chỉ quản lý những Deployments/Services đã approved.
- App runtime SA chỉ có API rights ứng dụng thật sự cần.
- Operators read-only mặc định.
- Exec/debug JIT/break-glass.
- RBAC admin được tách khỏi application deploy admin.
- Secrets được provision theo identity và scope.
- Cluster policies do platform/security owner quản lý.

### 29.4. Bước 4 — Thêm các policy chặn đường gián tiếp

- Restrict ServiceAccount selection trong Pod/Pod template.
- Restrict Secret volume/env references theo workload identity.
- Enforce Pod Security restricted/baseline.
- Chặn privileged/hostPath/host namespace nếu không cần.
- Restrict image source/signatures.
- ResourceQuota/LimitRange và NetworkPolicy khi phù hợp.
- Giới hạn quyền sửa namespace PSA labels/admission webhooks.
- Kiểm các controllers tạo Pods có qua đầy đủ admission checks.

### 29.5. Bước 5 — Test có đối chứng

Trong staging/namespace sandbox:

1. Actor được phép `get pods` có thể xem status nhưng không exec?
2. Actor được cấp `pods/log` có đọc logs (đã redact) không?
3. Actor có `create pods` có thể mount **Secret giả** khi chưa có admission hạn chế không?
4. Sau bật policy Secret reference, Pod bị reject có lý do rõ không?
5. Actor không có `get secrets` vẫn không thể gọi direct Secret API chứ?
6. Actor không có `bind/escalate` có bị chặn khi attempt mở rights vượt quyền (nên dùng các manifests an toàn đã review, không tạo wildcard roles thật)?
7. GitOps controller có thể tự thay quyền policy không?
8. Xóa một binding có thu hồi quyền hiệu lực hay binding khác tiếp tục cấp?
9. Pod Security labels có được bảo vệ khỏi người không phê duyệt không?
10. Có audit trail đủ phân biệt actor và runtime SA?

### 29.6. Bước 6 — Rollout có quan sát

Trước khi revoke quyền:

- Xác định workloads/automation dùng permission gì thật.
- Xem audit và application logs, không chỉ `can-i --list`.
- Tạo role mới hẹp và cập nhật bindings theo từng wave.
- Thử deploy, rollout, HPA, Jobs và incident/debug workflows.
- Có rollback/change windows nhưng tránh phục hồi wildcard quyền một cách âm thầm.
- Alert khi permissions sai gây rollout failures, và khi rights bất thường xuất hiện.

Không xóa toàn bộ cluster RBAC khi chưa hiểu các controller/system-critical identities đang phụ thuộc.

---

## 30. Runbook khi nghi quyền đã bị lạm dụng

### 30.1. Dấu hiệu đáng điều tra

- Pod được tạo trong namespace nhạy cảm từ actor lạ.
- Deployment template đột ngột thay `serviceAccountName`, image hoặc Secret references.
- Tăng bất thường requests tới `pods/exec`, `pods/portforward`.
- Secret `get/list/watch` từ identity không có nhu cầu nghiệp vụ.
- RoleBinding/ClusterRoleBinding mới gắn subjects rộng.
- Role `bind/escalate` hoặc `create serviceaccounts/token` cấp cho app principal.
- PSA namespace label đổi từ `restricted` sang `baseline/privileged`.
- GitOps controller phục hồi RoleBinding đã bị gỡ.
- Token issuance/audience/API access bất thường từ workload.
- Pod bất thường có host access/privileged settings.

### 30.2. Hành động điều tra an toàn

1. **Xác nhận sự kiện:** Audit user, namespace, verb, resource, object name, request time.
2. **Xác định owner:** User/group/SA, application, CI job, Git commit và controller liên quan.
3. **Xác minh permissions:** Current Roles/Bindings, `can-i`, aggregated roles và policy exceptions.
4. **Kiểm actual Pod specs:** SA, volumes/Secret refs, image/commands/securityContext.
5. **Giữ evidence có kiểm soát:** Không xuất raw Secrets/bearer tokens sang ticket công khai.
6. **Contain theo runbook:** Tạm ngăn deploy/exec bất thường, xem network/workload impact.
7. **Thu hồi quyền:** Chỉnh RoleBindings/CI credentials/source of truth, đảm bảo không có binding khác.
8. **Xử lý credentials:** Rotate các Secrets/tokens có khả năng đã lộ; token có TTL không đảm bảo ngừng dùng ngay tại mọi verifier.
9. **Khôi phục an toàn:** Deploy manifests đã review, admission policy và workload readiness.
10. **Postmortem:** Bổ sung allowlist SA/Secret use, PSS, logging redaction, JIT và alert.

### 30.3. Không đồng nhất revoke RBAC với revoke dữ liệu

Xóa `RoleBinding` có thể ngăn **API requests tương lai** của subject, nhưng không thu hồi:

- Một Secret đã copy vào file hay memory.
- Một external API token đã bị lấy.
- Một database credential vẫn còn hiệu lực với DB.
- Data đã bị exfiltrate.
- Một Pod hiện đang chạy với quyền filesystem/network riêng và không cần Kubernetes API.
- Một GitOps manifest còn đang được reconcile.

Khi Secret bị nghi lộ, rotate theo **secret owner/system** và đánh giá thời gian/phạm vi truy cập, không chỉ xóa binding.

### 30.4. Không thực hiện containment gây phá dữ liệu không có phê duyệt

Tránh:

```text
kubectl delete pods --all -A
kubectl delete secret --all -A
kubectl delete clusterrolebindings --all
kubectl label namespace production pod-security.kubernetes.io/enforce=privileged
```

Những hành động này có thể gây outage hoặc tạo lỗ hổng lớn hơn. Incident response cần danh sách target cụ thể và quyền phê duyệt thích hợp.

---

## 31. Cleanup namespace lab đúng ownership

### 31.1. Kiểm các đối tượng của bài

```bash
kubectl config current-context

kubectl -n rbac-risk-lab get pods

kubectl -n rbac-risk-lab get serviceaccounts

kubectl -n rbac-risk-lab get roles,rolebindings

kubectl -n rbac-risk-lab get secret lab-marker \
  -o custom-columns=NAME:.metadata.name,TYPE:.type
```

Nếu Namespace không tồn tại do chưa chạy lab, `NotFound` là bình thường. Không xóa Namespace có trước hoặc không rõ owner.

### 31.2. Xóa hai Pods của bài

```bash
kubectl -n rbac-risk-lab delete pod lab-marker-check \
  --ignore-not-found

kubectl -n rbac-risk-lab delete pod lab-debug-target \
  --ignore-not-found
```

### 31.3. Xóa đúng RoleBindings rồi Roles

```bash
kubectl -n rbac-risk-lab delete rolebinding \
  lab-pod-author lab-reader --ignore-not-found

kubectl -n rbac-risk-lab delete role \
  lab-pod-author lab-reader --ignore-not-found
```

Không dùng `kubectl delete rolebindings --all` trên namespace dùng chung.

### 31.4. Xóa ServiceAccounts và Secret giả

```bash
kubectl -n rbac-risk-lab delete serviceaccount \
  lab-pod-author lab-reader lab-runtime --ignore-not-found

kubectl -n rbac-risk-lab delete secret lab-marker \
  --ignore-not-found
```

**Chỉ** Secret `lab-marker` chứa dummy data từ bài. Không xóa Secrets khác vì chúng có thể ảnh hưởng workloads đang chạy và credentials thật.

### 31.5. Xóa Namespace nếu hoàn toàn thuộc lab

Nếu Namespace `rbac-risk-lab` do bạn tạo **chỉ để học**, xác nhận không còn tài nguyên/tài sản của người khác rồi mới:

```bash
kubectl delete namespace rbac-risk-lab
```

Việc xóa namespace xóa mọi resources namespaced trong nó; `kubectl get all` không cho thấy toàn bộ Secret/PVC/Role/Policy/CRDs. **Không sao chép cleanup commands sang production.**

### 31.6. Vì sao không xóa ClusterRole/ClusterRoleBinding?

Bài lab không tạo ClusterRole hay ClusterRoleBinding. Chúng ta không có lý do xóa object ở cluster scope. Các system/default RBAC roles rất quan trọng cho controllers và nodes.

---

## 32. Ghi nhớ: phân biệt bốn quyền cốt lõi

| Quyền | Vì sao nguy hiểm | Câu hỏi bắt buộc trước khi cấp |
| --- | --- | --- |
| **Tạo/sửa workload** | Chạy code, chọn SA/volumes, sử dụng Secret gián tiếp, host exposure nếu policy hở | Pod templates/SA/Secret references được admission giới hạn thế nào? |
| **Exec/debug** | Thực thi process trong Pod, đọc credentials/data app có quyền truy cập | Có thể dùng logs/metrics/JIT thay permanent exec? |
| **Đọc Secret** | Direct API Secret data, credentials và keys | Có thật sự cần direct Secret API hay dùng identity-bound mount/manager? |
| **Sửa RBAC Binding/Role** | Phân phối quyền cho subjects, thay role rules hoặc scope; bind/escalate cực nhạy cảm | Caller đã có rights nào? Có bind/escalate? RoleRef/subject/scope là gì? |

**Quy tắc:** Nếu một người có thể tạo mã chạy trong một context, **hãy review các quyền và dữ liệu của context đó**, không chỉ xem họ có `get secrets` hay không.

### 32.1. Bộ câu hỏi tối thiểu khi review role

```text
Who?
  User, Group, ServiceAccount, CI/GitOps identity?

What?
  API verbs, resources, subresources, object names?

Where?
  Namespace, cluster scope, role bindings, aggregation?

Indirect effects?
  Create Pods, choose SA, mount Secrets, exec, portforward, mint tokens?

Guards?
  Pod Security, validating admission, Secret refs, SA allowlist,
  quota, network, image policy, node isolation?

Operations?
  Audit, JIT approval, incident response, rollback and ownership?
```

### 32.2. Điều tuyệt đối không nên suy diễn

- "Không get Secret" **không** chứng minh người đó không thể tiếp cận Secret qua Pod.
- "Không create Pod" **không** chứng minh người đó không thể chạy Pod qua Deployment/Job.
- "Chỉ được exec" **không** chứng minh họ không đọc credential của process.
- "Chỉ get pods/log" **không** chứng minh logs không chứa bí mật.
- "`create rolebindings`" **không** tự mở cluster-admin; còn bind/escalation checks.
- "RoleBinding tới ClusterRole" **không** tự mở quyền cluster-wide.
- "Namespace riêng" **không** tự chặn ClusterRoleBinding/host attacks.
- "Pod Security restricted" **không** tự kiểm việc chọn ServiceAccount/Secret.
- "Secret được mã hóa ở etcd" **không** chặn một user có get Secret API.
- "Token chỉ có hạn 10 phút" **không** loại bỏ replay/credential theft trong TTL.
- "`can-i --as` Forbidden" **không** kết luận target SA thiếu quyền.
- "Delete RoleBinding" **không** thu hồi dữ liệu/credential đã bị lấy.

---

## 33. Tóm tắt và tài liệu tham khảo

### 33.1. Sơ đồ tư duy cuối bài

```mermaid
flowchart TB
    PRINCIPAL["User / Group / ServiceAccount"] --> RULES["RBAC roles + bindings"]
    RULES --> POD["create/patch workload"]
    RULES --> EXEC["pods/exec, attach, portforward"]
    RULES --> SECRET["get/list/watch secrets"]
    RULES --> RBAC["modify Roles/Bindings"]
    RULES --> TOKEN["create serviceaccounts/token or impersonate"]
    POD --> SA["Choose runtime SA; Secret mounts"]
    POD --> HOST["Host exposure if admission/PSS allows"]
    EXEC --> DATA["Read/modify accessible Pod data & credentials"]
    SECRET --> DIRECT["Direct API Secret data"]
    RBAC --> CHECK["bind/escalate checks + privilege graph"]
    TOKEN --> ID["Assume/use another identity subject to policy"]
    SA --> GUARD["Admission: SA/Secret allowlists, Pod Security"]
    HOST --> GUARD
    DATA --> AUDIT["Audit / JIT / runtime controls"]
    DIRECT --> AUDIT
    CHECK --> AUDIT
    ID --> AUDIT
```

### 33.2. Kết luận

**Kubernetes RBAC chỉ trả lời ai được gọi API action nào. Rủi ro thực tế còn phụ thuộc những gì action đó có thể khiến controller, kubelet và container làm tiếp theo.** Quyền tạo/sửa Pod, Deployment hay Job có thể cho phép chọn image/command, ServiceAccount hoặc tham chiếu Secret cùng namespace. Quyền `pods/exec` cho phép tạo process trong container đang chạy, có thể tương tác dữ liệu và credentials của ứng dụng. `get/list/watch secrets` cho phép đọc dữ liệu Secret trực tiếp; Base64 không phải mã hóa. `create rolebindings` và `update roles` có các privilege escalation checks quan trọng, nhưng verbs đặc biệt `bind`, `escalate`, `impersonate` hoặc quyền TokenRequest vẫn cần kiểm soát chặt.

Vì vậy, **least privilege phải được kiểm cả đường trực tiếp lẫn gián tiếp**. Khi cấp quyền triển khai, cần kèm Pod Security Admission, policy hạn chế ServiceAccount/Secret references, quotas, image provenance và audit. Khi cấp quyền debug, ưu tiên read-only observability rồi JIT exec. Khi quản trị RBAC, đọc role rules, bindings, subjects, groups, aggregated roles và nguồn GitOps điều khiển chúng. Khi điều tra incident, vừa thu hồi quyền API, vừa xử lý credentials/data có thể đã bị truy cập; đừng tin rằng xóa RoleBinding tự xóa mọi thiệt hại.

### Tài liệu tham khảo

- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — API rules, verbs/subresources, Role/ClusterRole/Bindings, bind/escalate, privilege escalation prevention.
- [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — Hạn chế đọc/gián tiếp truy cập Secrets và thiết kế RBAC.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret objects, volume mounts và dữ liệu nhạy cảm.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identities và ServiceAccount tokens.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — AuthN vs AuthZ, ServiceAccount và impersonation.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) — Authorizer flow và access review.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Namespace enforce/audit/warn modes.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted controls.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — Kiểm policy sau authentication/authorization.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL validation khi được hỗ trợ và triển khai.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Privileged, non-root và Linux capabilities.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Exec/ephemeral containers và debugging đúng cách.
- [Kubernetes — Use Port Forwarding](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/) — Pod portforward access.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit stages, metadata/request logs và policy.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — Giới hạn Pod count/resource consumption.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Traffic segmentation khi CNI hỗ trợ.
- [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) — Kiểm quyền hiệu lực.
- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pod templates, ReplicaSets và deployment lifecycle.
