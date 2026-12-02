# Kubernetes RBAC — Phân quyền truy cập tài nguyên trong Kubernetes

> **Chương:** Cloud và infrastructure  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nắm nền tảng phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**; phân biệt xác thực với quyết định cấp quyền; thực hành RBAC, quyền cấp đối tượng và tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

Kubernetes quản lý workload, cấu hình và tài nguyên hạ tầng thông qua Kubernetes API server. Một người có thể đăng nhập được vào cluster nhưng không được phép đọc Secret, sửa Deployment hoặc chạy lệnh trong container. **Kubernetes RBAC (Role-Based Access Control)** là cơ chế authorization dựa trên vai trò: các rule mô tả những hành động được phép trên tài nguyên API, sau đó binding gắn vai trò với user, group hoặc ServiceAccount.

Ví dụ: nhóm triển khai chỉ cần xem trạng thái Deployment trong namespace `payments`. Nếu cấp `cluster-admin` để họ chạy `kubectl get deployments`, họ có thể nhận quyền rộng hơn nhiều, như đọc Secret, tạo Pod, thay đổi RBAC hoặc tác động tới namespace khác. Một Role chỉ cấp `get`, `list`, `watch` trên `deployments` trong `payments` sẽ phù hợp hơn.

Bài học trình bày cách đọc và thiết kế RBAC, hiểu phạm vi namespace/cluster, cấp quyền cho ServiceAccount, nhận diện các đường leo thang đặc quyền và kiểm thử quyền thực tế bằng Kubernetes API.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt authentication, authorization và admission control trong luồng xử lý request của Kubernetes API server.
2. Giải thích cấu trúc RBAC rule gồm `apiGroups`, `resources`, `verbs`, `resourceNames` và non-resource URLs.
3. Phân biệt `Role`, `ClusterRole`, `RoleBinding` và `ClusterRoleBinding`.
4. Thiết kế quyền tối thiểu cho user, group và ServiceAccount theo đúng namespace và tác vụ.
5. Nhận diện rủi ro từ wildcard, quyền đọc Secret, tạo Pod, `pods/exec`, impersonation, `bind`, `escalate` và `cluster-admin`.
6. Kiểm tra quyền hiệu lực, phát hiện quyền thừa và xây dựng quy trình review, audit, thu hồi và kiểm thử RBAC.

## 2. Kubernetes xử lý authentication và authorization như thế nào?

Khi client gửi request đến Kubernetes API server, hệ thống cần xác định **ai đang gọi** và **request đó có được phép hay không**. Một cách nhìn khái quát:

```text
kubectl / controller / application
        |
        v
Kubernetes API Server
        |
        +--> Authentication
        |      Xác minh credential và tạo user identity
        |
        +--> Authorization
        |      RBAC / Node / Webhook / authorizer khác
        |
        +--> Admission Control
        |      Kiểm tra hoặc biến đổi request khi phù hợp
        |
        v
Persistence / API response
```

- **Authentication:** xác minh credential và tạo thông tin chủ thể như username, UID, groups và extra attributes. Ví dụ một ServiceAccount được nhận diện theo namespace và tên.
- **Authorization:** quyết định chủ thể có được thực hiện verb trên resource hoặc API endpoint trong phạm vi request hay không. RBAC là một authorizer phổ biến.
- **Admission control:** kiểm tra hoặc thay đổi một request đã qua authorization nhưng trước khi được lưu. Admission có thể kiểm tra nội dung object, image registry, security context hoặc policy triển khai.

Ba bước có vai trò khác nhau. Một Pod bị admission policy từ chối không có nghĩa RBAC sai; ngược lại, RBAC cho phép tạo Pod không có nghĩa object đó đáp ứng các chính sách admission.

### 2.1. RBAC là authorization, không phải authentication

Một kubeconfig có thể xác thực thành công bằng client certificate, token hoặc cơ chế credential khác. Sau đó API server lấy user identity và áp dụng các authorizer đã cấu hình. **Có credential hợp lệ không đồng nghĩa có quyền quản trị cluster.**

Ví dụ:

- User `alice` được xác thực thành công.
- Alice thuộc group `team-readers`.
- RoleBinding gắn `team-readers` với Role `deployment-reader` trong namespace `payments`.
- Alice được phép đọc Deployment trong `payments`, nhưng không mặc nhiên được đọc Secret hoặc thao tác Deployment ở namespace `finance`.

### 2.2. RBAC và mô hình subject–action–resource–context

| Thành phần phân quyền | Trong Kubernetes | Ví dụ |
|---|---|---|
| **Subject** | User, group hoặc ServiceAccount | `system:serviceaccount:payments:reporter` |
| **Action** | Verb của API | `get`, `list`, `watch`, `patch` |
| **Resource** | API resource và subresource | `deployments`, `pods/log`, `pods/exec` |
| **Context/scope** | API group, namespace, resource name và request attributes được authorizer hỗ trợ | RoleBinding giới hạn ở `payments` |

Kubernetes RBAC tập trung vào subject, verb, API group, resource và phạm vi binding. RBAC rule **không phải một ABAC policy tổng quát**: nó không tự biểu diễn điều kiện tùy ý như “chỉ từ IP công ty”, “chỉ sau MFA trong 5 phút” hoặc “chỉ khi ticket được phê duyệt”. Những yêu cầu đó cần được xử lý ở lớp phù hợp như identity/gateway, admission policy hoặc webhook authorizer được thiết kế và vận hành an toàn.

## 3. Cấu trúc một RBAC rule

Một rule Kubernetes RBAC thường dùng các trường:

```yaml
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
```

- `apiGroups`: API group chứa resource. API group lõi được viết là chuỗi rỗng `""`, không phải `"core"`.
- `resources`: tên resource, có thể gồm subresource theo dạng `resource/subresource`.
- `verbs`: hành động API được phép.
- `resourceNames`: tùy chọn, giới hạn một số thao tác vào tên tài nguyên cụ thể.
- `nonResourceURLs`: dùng cho endpoint không phải resource, thường xuất hiện trong ClusterRole, ví dụ một số đường dẫn API health/metrics nếu cấu hình authorizer cho phép.

### 3.1. API groups và resources

| Resource | API group | Resource name |
|---|---|---|
| Pods, Services, Secrets, ConfigMaps | `""` | `pods`, `services`, `secrets`, `configmaps` |
| Deployments, ReplicaSets | `apps` | `deployments`, `replicasets` |
| Jobs, CronJobs | `batch` | `jobs`, `cronjobs` |
| Ingresses | `networking.k8s.io` | `ingresses` |
| Roles, RoleBindings | `rbac.authorization.k8s.io` | `roles`, `rolebindings` |
| Custom resources | API group do CRD khai báo | Ví dụ `widgets.example.com` là group, `widgets` là resource |

Tên resource thường dùng dạng số nhiều, chữ thường. Cần tra API discovery hoặc tài liệu API của cluster cụ thể khi dùng CRD và API version riêng; không suy đoán group từ tên kind.

### 3.2. Verbs

Các verb phổ biến gồm:

| Verb | Ý nghĩa khái quát | Ví dụ thao tác |
|---|---|---|
| `get` | Đọc một resource theo tên | `kubectl get deployment web` |
| `list` | Liệt kê collection | `kubectl get deployments` |
| `watch` | Theo dõi thay đổi | Controller watch Pod |
| `create` | Tạo resource | Tạo Deployment hoặc Pod |
| `update` | Thay thế/cập nhật resource theo API | `kubectl replace` |
| `patch` | Cập nhật một phần | `kubectl patch deployment` |
| `delete` | Xóa resource | `kubectl delete pod` |
| `deletecollection` | Xóa collection nếu endpoint hỗ trợ | Xóa nhiều resource |
| `bind` | Gắn role/clusterrole cho subject trong các điều kiện RBAC liên quan | Tạo RoleBinding |
| `escalate` | Tạo/sửa role có quyền vượt quyền hiện tại trong điều kiện đặc biệt | Nâng quyền qua Role |
| `impersonate` | Giả danh user/group/ServiceAccount hoặc một số identity attributes | Gọi API với identity khác |

`bind`, `escalate` và `impersonate` là các quyền nhạy cảm cần review kỹ. Không cấp chúng như một phần tiện ích của quyền đọc/triển khai thông thường.

**Lưu ý:** quyền `get`, `list`, `watch` trên một resource thường có thể cho phép đọc dữ liệu nhạy cảm của resource đó. Ví dụ đọc Secret là đọc nội dung Secret, không chỉ xem tên. Vì vậy, không cấp quyền đọc `secrets` nếu công việc không thực sự cần.

### 3.3. Subresources

Một số thao tác API được biểu diễn bằng subresource:

| Resource/subresource | Ý nghĩa/rủi ro |
|---|---|
| `pods/log` | Đọc log container; log có thể chứa dữ liệu nhạy cảm |
| `pods/exec` | Thực thi lệnh trong container; có thể truy cập dữ liệu và credential của workload |
| `pods/attach` | Gắn vào tiến trình container |
| `pods/portforward` | Tạo đường chuyển tiếp tới port của Pod |
| `deployments/scale` | Thay đổi số replica |
| `deployments/status` | Truy cập/cập nhật status tùy verb và API |
| `certificatesigningrequests/approval` | Phê duyệt certificate signing request, có tác động đặc quyền cao |

Đừng nhầm `pods` với `pods/exec`: quyền đọc Pod không tự động có nghĩa được chạy lệnh trong container. Tuy nhiên, quyền tạo Pod hoặc sửa workload có thể tạo ra **đường gián tiếp** tới dữ liệu và credential, nên cần đánh giá theo threat model.

### 3.4. resourceNames có giới hạn

Ví dụ rule giới hạn đọc một ConfigMap tên `app-config`:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-config"]
    verbs: ["get"]
```

Cần lưu ý:

- `resourceNames` giới hạn theo tên resource, không phải theo owner, label, field hoặc tenant logic tùy ý.
- Đối với `list` và `watch`, client cần gửi field selector phù hợp `metadata.name` để rule resourceNames có thể khớp; một quyền list collection không có selector tương ứng có thể không hoạt động như mong muốn.
- `create` không thể được giới hạn theo `resourceNames` theo cách tương tự vì tên object không nằm trong URL của request create tại thời điểm authorization.
- Tên resource không phải ID toàn cục trong mọi API; cần xét namespace và loại resource.

Hãy kiểm thử bằng request thật hoặc `kubectl auth can-i`, không chỉ đọc YAML và giả định rule hoạt động đúng.

### 3.5. Rule RBAC có tính cộng dồn

Các rule RBAC là **allow rules** và được cộng dồn: nếu một rule phù hợp với subject, verb, resource và scope thì RBAC authorizer trả về allow. Nếu không rule nào khớp, RBAC authorizer không đưa ra quyền cho request; nó không tạo một explicit deny rule. Vì vậy, thêm một Role chỉ chứa các quyền được phép không thể “ghi đè” một ClusterRoleBinding rộng đã cấp trước đó.

Muốn thu hồi quyền, cần tìm và sửa/xóa binding hoặc rule đã cấp quyền, rồi xác minh lại quyền hiệu lực. Nếu API server cấu hình nhiều authorizer, kết quả tổng thể còn phụ thuộc chuỗi authorizer và phản hồi allow/deny/no opinion của từng authorizer; không suy luận rằng một RBAC rule hẹp sẽ phủ định quyền được một authorizer khác cho phép.

## 4. Role và ClusterRole

Kubernetes có hai loại role chính:

- **Role:** định nghĩa rule trong một namespace. Nó không cấp quyền ngoài namespace đó.
- **ClusterRole:** định nghĩa rule ở phạm vi cluster; có thể bao gồm resource namespaced hoặc cluster-scoped, tùy cách binding sử dụng.

Role chỉ là **bộ quy tắc**. Nó không tự cấp quyền cho bất kỳ ai cho tới khi được gắn qua binding.

### 4.1. Role cho nhóm đọc Deployment

Ví dụ một nhóm chỉ cần quan sát Deployment trong namespace `payments`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-reader
  namespace: payments
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
```

Role này không cho phép sửa Deployment, đọc Secret hoặc truy cập namespace khác. Nếu nhóm cần xem Pod để đối chiếu trạng thái, hãy bổ sung đúng resource/verb cần thiết sau khi đánh giá; đừng thêm `resources: ["*"]` và `verbs: ["*"]` chỉ để tránh lỗi lệnh.

### 4.2. ClusterRole cho quyền đọc một số resource namespaced

ClusterRole có thể định nghĩa tập quyền dùng lại:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: workload-observer
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

Khi được gắn bằng **RoleBinding** trong namespace, các quyền trên resource namespaced chỉ có hiệu lực trong namespace đó. Khi gắn bằng **ClusterRoleBinding**, quyền trên các resource namespaced áp dụng trên toàn bộ namespace. Cùng một ClusterRole vì thế có thể có phạm vi rất khác tùy binding.

### 4.3. Quyền cluster-scoped

Một số resource như `nodes`, `persistentvolumes` hoặc `clusterroles` là cluster-scoped. Role trong namespace không cấp quyền trên những resource này. Muốn gán quyền phù hợp, cần ClusterRole và binding có phạm vi tương ứng.

Ngay cả khi RoleBinding tham chiếu một ClusterRole, nó cũng chỉ cấp các quyền trên **resource namespaced** trong namespace của RoleBinding; nó không cấp quyền trên resource cluster-scoped như `nodes`. Với resource cluster-scoped, cần binding có phạm vi cluster và phải review tác động toàn cluster.

Không dùng ClusterRoleBinding chỉ vì RoleBinding “không hoạt động”. Trước hết xác định resource là namespaced hay cluster-scoped và phạm vi người dùng thực sự cần.

## 5. RoleBinding và ClusterRoleBinding

Binding gắn một Role/ClusterRole với một hoặc nhiều subject.

| Binding | Có thể tham chiếu | Phạm vi quyền |
|---|---|---|
| **RoleBinding** | Role trong cùng namespace hoặc ClusterRole | Quyền được giới hạn trong namespace của RoleBinding đối với resource namespaced |
| **ClusterRoleBinding** | ClusterRole | Áp dụng ở phạm vi cluster theo rule của ClusterRole |

### 5.1. Gắn Role với group

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deployment-readers
  namespace: payments
subjects:
  - kind: Group
    name: team-readers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: deployment-reader
  apiGroup: rbac.authorization.k8s.io
```

Group `team-readers` phải là group identity mà authentication layer thực sự cung cấp. Tên group trong RoleBinding không tự tạo group hoặc xác thực thành viên. Nếu IdP đổi group mapping nhưng Kubernetes vẫn nhận group cũ, quyền hiệu lực có thể khác dự kiến.

### 5.2. Dùng ClusterRole nhưng giới hạn bằng RoleBinding

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observers-in-payments
  namespace: payments
subjects:
  - kind: Group
    name: platform-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: workload-observer
  apiGroup: rbac.authorization.k8s.io
```

Đây là pattern hữu ích để tái sử dụng một bộ rule nhưng cấp ở phạm vi namespace cụ thể. Nếu tạo ClusterRoleBinding cho cùng group, các quyền trên deployments, replicasets và pods sẽ áp dụng rộng hơn trên cluster.

### 5.3. Gắn quyền toàn cluster cần lý do rõ

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: cluster-observers
subjects:
  - kind: Group
    name: cluster-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: workload-observer
  apiGroup: rbac.authorization.k8s.io
```

Manifest này chỉ minh họa cấu trúc. Trước khi áp dụng, cần xác nhận group thực tế, phạm vi quan sát toàn cluster và dữ liệu mà `get/list/watch` tiết lộ. Quyền đọc Pod trên mọi namespace có thể lộ environment variables, command arguments, image, volume mounts hoặc metadata nhạy cảm tùy workload.

## 6. ServiceAccount và workload identity

**ServiceAccount** là danh tính cho tiến trình chạy trong Pod hoặc workload cần gọi Kubernetes API. Nó không phải user account dùng cho con người. Một ServiceAccount có thể được cấp RoleBinding riêng theo namespace và nhiệm vụ.

Ví dụ tạo ServiceAccount cho controller chỉ quan sát Deployment trong namespace `payments`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: deployment-reporter
  namespace: payments
automountServiceAccountToken: false
```

Nếu workload thực sự cần gọi Kubernetes API, cấu hình Pod có thể bật mount token phù hợp hoặc chọn cấu hình automount theo nhu cầu. Việc tắt automount ở ServiceAccount là một biện pháp giảm credential exposure; không có nghĩa workload sẽ tự động có credential khác.

RoleBinding gắn quyền:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: reporter-can-read-deployments
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: deployment-reporter
    namespace: payments
roleRef:
  kind: Role
  name: deployment-reader
  apiGroup: rbac.authorization.k8s.io
```

Trong thực tế, subject ServiceAccount có username theo dạng:

```text
system:serviceaccount:<namespace>:<serviceaccount-name>
```

Các group mặc định có thể gồm `system:serviceaccounts`, `system:serviceaccounts:<namespace>` và `system:authenticated` tùy identity. Cẩn trọng khi binding một group rộng: cấp quyền cho toàn bộ ServiceAccount có thể bao gồm workload không dự kiến.

### 6.1. Token của ServiceAccount

Kubernetes hiện đại thường sử dụng projected, bound ServiceAccount tokens với thời hạn và audience phù hợp thay cho việc dựa vào token Secret dài hạn được tạo tự động như các phiên bản cũ. Cần dùng cơ chế token được cluster hỗ trợ, không sao chép token vào image, Git, log hoặc ConfigMap.

Các nguyên tắc:

- Chỉ mount token vào Pod thực sự cần gọi API server.
- Đặt audience và thời hạn theo luồng sử dụng.
- Không chia sẻ một ServiceAccount đặc quyền cho nhiều workload không liên quan.
- Tách ServiceAccount theo namespace và nhiệm vụ.
- Không cấp quyền `get/list` Secret để “lấy token”; quản lý credential theo cơ chế phù hợp.
- Khi workload bị xâm nhập, xem xét quyền RBAC của ServiceAccount như một phần blast radius.

### 6.2. Default ServiceAccount không phải tài khoản dùng chung vô hại

Mỗi namespace có ServiceAccount `default`. Pod không chỉ định ServiceAccount thường sử dụng danh tính này. Nếu `default` được binding với quyền rộng, mọi workload vô tình dùng danh tính đó có thể thừa hưởng quyền.

Hãy kiểm tra ServiceAccount thực tế trong Pod spec, binding liên quan và token mount. Tạo ServiceAccount riêng cho từng ứng dụng/controller giúp giảm phạm vi ảnh hưởng và dễ audit.

## 7. Những quyền RBAC dễ dẫn tới leo thang đặc quyền

RBAC có thể cho phép một subject thao tác trên workload rồi **gián tiếp** đạt được quyền lớn hơn, ngay cả khi subject không có `cluster-admin` trực tiếp.

| Quyền | Tại sao nhạy cảm |
|---|---|
| `get/list/watch secrets` | Đọc credential, token, key và cấu hình nhạy cảm |
| `create pods` | Có thể tạo workload với ServiceAccount, volume hoặc cấu hình không được phép nếu không có kiểm soát khác |
| `update/patch deployments` | Có thể thay image, command, volume, ServiceAccount hoặc workload config |
| `pods/exec` | Chạy lệnh trong container, có thể lấy dữ liệu/credential mà container truy cập được |
| `create rolebindings` | Có thể gắn quyền đã được phép bind, tùy ràng buộc RBAC |
| `bind` | Cho phép binding một role/clusterrole trong các điều kiện đặc quyền tương ứng |
| `escalate` | Cho phép tạo/sửa role có quyền vượt quyền hiện tại |
| `impersonate` | Có thể gọi API dưới danh tính user/group/service account khác |
| `create serviceaccounts/token` | Yêu cầu token cho ServiceAccount nếu API và chính sách cho phép |
| `approve certificatesigningrequests` | Có thể cấp/chấp thuận credential có tác động rộng |
| `cluster-admin` | Quyền quản trị gần như toàn cluster, có thể phá vỡ hầu hết ranh giới RBAC |

### 7.1. Tạo Pod có thể tạo đường tới quyền của ServiceAccount

Một subject có quyền tạo Pod trong namespace có thể cố chỉ định một ServiceAccount khác trong Pod spec. Nếu ServiceAccount đó có quyền cao, workload mới có thể nhận token và dùng quyền của nó, tùy cấu hình token, admission và các kiểm soát bổ sung. Vì vậy, **quyền create pods không chỉ là quyền tạo một object vô hại**.

Để giảm rủi ro:

- Hạn chế ai được tạo/sửa workload trong namespace nhạy cảm.
- Dùng admission policy để giới hạn ServiceAccount, host namespaces, privileged containers, hostPath, capabilities, image provenance và các trường nguy hiểm theo yêu cầu.
- Tắt automount token ở workload không cần Kubernetes API.
- Tránh ServiceAccount đặc quyền dùng chung.
- Kiểm soát quyền `patch/update` trên Deployments, DaemonSets, StatefulSets và Jobs.
- Kiểm tra quyền tạo Pod qua controller gián tiếp, không chỉ endpoint `pods`.

### 7.2. Quyền đọc Secret và quyền thực thi trong container

`get` Secret có thể đọc nội dung credential. `pods/exec` có thể cho phép tương tác với một workload có quyền truy cập Secret hoặc service credential, ngay cả khi caller không trực tiếp có quyền đọc Secret API. Quyền đọc log cũng có thể lộ token hoặc thông tin nhạy cảm nếu ứng dụng ghi chúng vào log.

Không nên coi các quyền này là “read-only nên ít rủi ro”. Hãy đánh giá **dữ liệu và khả năng tác động thực tế** mà quyền tạo ra.

### 7.3. bind, escalate và impersonate

- `bind` liên quan đến việc gắn Role/ClusterRole. Kubernetes có kiểm tra chống cấp role vượt quyền trong nhiều trường hợp; quyền `bind` có thể cho phép vượt qua kiểm tra đó trong phạm vi được cấp.
- `escalate` liên quan đến tạo/sửa Role hoặc ClusterRole chứa quyền mà người gọi không sở hữu; đây là quyền đặc biệt nguy hiểm.
- `impersonate` cho phép gửi request dưới danh tính khác. Nếu subject có thể impersonate user thuộc group quản trị, họ có thể thừa hưởng quyền của danh tính đó trong quá trình authorization.

Hãy cấp các quyền này chỉ cho quy trình quản trị được kiểm soát chặt, có review và audit. Không dùng chúng như cách “sửa lỗi kubectl apply bị forbidden”.

## 8. Wildcards, aggregation và default roles

### 8.1. Wildcards

Ví dụ:

```yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

Wildcard có thể bao phủ resource, API group hoặc verb được thêm trong tương lai. Khi cluster cài thêm CRD hoặc API extension, một rule wildcard có thể mở rộng quyền mà người viết ban đầu không lường trước.

Nguyên tắc:

- Liệt kê API group, resource và verb cụ thể.
- Tránh `resources: ["*"]` và `verbs: ["*"]` cho service account ứng dụng.
- Không cấp `apiGroups: ["*"]` nếu chỉ cần `apps` hoặc `batch`.
- Review wildcard như một quyết định quyền đặc biệt, có owner và lý do.
- Kiểm tra hiệu lực sau khi cài CRD hoặc nâng cấp cluster.

### 8.2. ClusterRole aggregation

Một số ClusterRole có thể tổng hợp rule từ ClusterRole khác thông qua label selector và trường `aggregationRule`. Đây là cơ chế hữu ích để mở rộng vai trò tích hợp, nhưng label của role nguồn có thể làm thay đổi quyền tổng hợp.

Khi review aggregation:

- Xác định role nào được chọn bởi selector.
- Kiểm tra ai có thể tạo/sửa ClusterRole và label tương ứng.
- Theo dõi quyền thực tế sau khi aggregation controller cập nhật.
- Không giả định role tổng hợp chỉ có các quyền ban đầu.
- Test lại sau khi cài extension hoặc thay đổi label.

### 8.3. Default roles và auto-reconciliation

Kubernetes cung cấp một số ClusterRole/ClusterRoleBinding mặc định, bao gồm các role hệ thống như `cluster-admin`, `admin`, `edit`, `view` và role dành cho thành phần hệ thống. Một số đối tượng RBAC mặc định được API server tự đồng bộ (auto-reconciliation) khi khởi động.

Không tùy tiện sửa hoặc xóa role hệ thống để giảm quyền mà không hiểu cơ chế khôi phục. Tạo role tùy chỉnh cho nhu cầu của tổ chức, review binding thực tế và xác minh quyền hiệu lực. Role `view` cũng cần được hiểu theo dữ liệu có thể đọc; đừng giả định mọi quyền xem đều vô hại.

## 9. RBAC không thay thế các lớp bảo vệ khác

Kubernetes RBAC quyết định **ai có thể gọi hành động nào trên API resource**, nhưng không giải quyết mọi thuộc tính bảo mật của object.

| Nhu cầu | Lớp kiểm soát phù hợp |
|---|---|
| User/group/ServiceAccount được gọi API nào | Authentication + RBAC/authorizer |
| Pod chỉ được dùng image từ registry tin cậy | Admission policy / image verification |
| Container không chạy privileged | Pod Security Admission hoặc policy tương ứng |
| Không cho workload dùng hostPath cụ thể | Admission policy |
| Giới hạn CPU/memory | ResourceQuota và LimitRange |
| Network giữa Pod | NetworkPolicy và CNI hỗ trợ |
| Secret được mã hóa khi lưu | Encryption at rest và quản lý key |
| Điều kiện theo thời gian, IP, MFA hoặc ticket | Identity/gateway, webhook authorizer hoặc policy layer phù hợp |
| Quyền trên object trong ứng dụng chạy trong cluster | Authorization của ứng dụng, không chỉ Kubernetes RBAC |

### 9.1. Namespace không tự động là ranh giới an ninh hoàn chỉnh

Namespace hữu ích để tổ chức và giới hạn nhiều tài nguyên namespaced. Nhưng nó không thay thế các kiểm soát về node, network, storage, cluster-scoped resource hoặc khả năng tạo workload đặc quyền. Nếu hai nhóm được xem là không tin cậy lẫn nhau ở mức cao, cần đánh giá cả Pod isolation, node boundary, network policy, storage và cấu hình cluster; không dựa duy nhất vào RoleBinding.

### 9.2. Quyền Kubernetes và quyền trong ứng dụng

Một user có quyền `get pods` không đồng nghĩa được đọc dữ liệu nghiệp vụ trong ứng dụng; ngược lại, người dùng ứng dụng có thể có quyền xem đơn hàng mà không có quyền truy cập Kubernetes API. Hai miền quyền có thể liên quan nhưng phải được quản lý riêng.

## 10. Quy trình thiết kế RBAC theo least privilege

Một cách thiết kế thực tế:

1. **Xác định nhiệm vụ:** mô tả công việc cụ thể như xem Deployment, theo dõi Pod, triển khai release, xử lý log hoặc vận hành node. Tránh bắt đầu bằng câu “nhóm này cần quyền admin”.
2. **Liệt kê API resource và verb:** dùng audit/API discovery và quan sát lệnh thật để xác định request cần thiết. Một thao tác rollout status không nhất thiết cần quyền update mọi resource.
3. **Chọn phạm vi:** Role + RoleBinding cho một namespace; ClusterRole + RoleBinding để tái sử dụng rule trong namespace; ClusterRole + ClusterRoleBinding khi thật sự cần quyền toàn cluster hoặc resource cluster-scoped.
4. **Tách danh tính:** dùng group cho nhóm user và ServiceAccount riêng cho từng workload/controller. Tránh cấp quyền cho group rộng nếu không có lý do được duyệt.
5. **Viết manifest cụ thể:** liệt kê API group, resource, verb và resourceNames khi phù hợp. Tránh wildcard và quyền đọc Secret nếu nhiệm vụ không cần.
6. **Kiểm tra hiệu lực:** dùng `kubectl auth can-i`, kiểm tra binding và SubjectAccessReview/SelfSubjectAccessReview trong bối cảnh phù hợp. Xác minh cả allow lẫn deny.
7. **Review đường leo thang:** kiểm tra khả năng tạo Pod dùng ServiceAccount mạnh, sửa workload, đọc Secret, exec vào container, tạo binding, impersonate hoặc sửa policy.
8. **Theo dõi và thu hồi:** audit thay đổi Role/ClusterRole/Binding, rà soát subject và quyền không còn cần, xóa binding dư và kiểm tra workload sau thu hồi.

## 11. Kiểm tra quyền bằng kubectl và Kubernetes API

### 11.1. kubectl auth can-i

Ví dụ kiểm tra user hiện tại có đọc Deployment trong namespace `payments` không:

```bash
kubectl auth can-i get deployments.apps -n payments
kubectl auth can-i patch deployments.apps -n payments
kubectl auth can-i get secrets -n payments
kubectl auth can-i get pods --all-namespaces
```

Có thể kiểm tra một subject khác bằng impersonation nếu người chạy **đã có quyền impersonate phù hợp** và môi trường cho phép:

```bash
kubectl auth can-i get deployments.apps -n payments \
  --as=alice \
  --as-group=team-readers

kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n payments \
  --as=alice \
  --as-group=team-readers
```

Không cấp `impersonate` chỉ để người dùng bất kỳ chạy các lệnh này. Trong CI, nên dùng một danh tính kiểm thử được quản lý và quyền impersonation giới hạn nếu thật sự cần. Không chạy test dưới tài khoản `cluster-admin` rồi suy ra user thường cũng có quyền tương tự.

### 11.2. Kiểm tra danh sách quyền

```bash
kubectl auth can-i --list -n payments
kubectl get role,rolebinding -n payments
kubectl get clusterrole,clusterrolebinding
kubectl get serviceaccounts -n payments
```

`kubectl auth can-i --list` là một góc nhìn hữu ích về quyền, nhưng kết quả có thể phụ thuộc authorizer và khả năng truy vấn của phiên bản/cấu hình cluster. Đừng coi nó là báo cáo đầy đủ thay cho audit và phân tích policy.

### 11.3. SubjectAccessReview và SelfSubjectAccessReview

Kubernetes API có các kiểu review quyền:

- **SelfSubjectAccessReview:** chủ thể hỏi về quyền của chính request hiện tại.
- **SubjectAccessReview:** đánh giá quyền của một subject được chỉ định; việc tạo loại review này cần quyền tương ứng.
- **LocalSubjectAccessReview:** đánh giá subject trong namespace cụ thể.

Các API này hữu ích cho công cụ quản trị hoặc controller cần hỏi authorizer. Kết quả chỉ phản ánh decision của cấu hình authorizer tại thời điểm đánh giá; nó không tự kiểm tra toàn bộ business logic hoặc field-level policy trong ứng dụng.

## 12. Ma trận kiểm thử Kubernetes RBAC

Bộ test nên có cả **positive control** và negative test. Một user không có quyền tạo Pod bị từ chối chưa chứng minh hệ thống đã giới hạn quyền đọc Secret hoặc impersonate.

Giả định namespace `payments` có group `team-readers`, ServiceAccount `deployment-reporter` và user `alice`.

| Ca thử | Request | Kỳ vọng |
|---|---|---|
| Đọc Deployment trong namespace được cấp | `get deployments -n payments` | Allow |
| Đọc Deployment ngoài namespace | `get deployments -n finance` | Deny nếu chỉ RoleBinding ở payments |
| Sửa Deployment | `patch deployments -n payments` | Deny với reader |
| Đọc Secret | `get secrets -n payments` | Deny nếu không được cấp |
| Xem Pod log | `get pods/log -n payments` | Deny nếu không có quyền subresource |
| Exec vào Pod | `create pods/exec -n payments` | Deny nếu không được cấp |
| Liệt kê Pod toàn cluster | `list pods --all-namespaces` | Deny với binding namespace |
| Tạo RoleBinding | `create rolebindings -n payments` | Deny với reader |
| Gán role vượt quyền | `bind` role đặc quyền | Deny nếu không được cấp và không đáp ứng điều kiện RBAC |
| Tạo role vượt quyền | `escalate` | Deny nếu không có quyền đặc biệt |
| Impersonate admin | `impersonate users/groups` | Deny nếu không được cấp |
| ServiceAccount đọc Deployment | Request từ reporter SA | Allow trong namespace được cấp |
| ServiceAccount đọc Secret | Request từ reporter SA | Deny |
| ServiceAccount gọi namespace khác | Request ở finance | Deny |
| Wildcard sau khi thêm CRD | API resource mới | Không có quyền bất ngờ nếu rule cụ thể |
| Thu hồi RoleBinding | Lặp request sau khi xóa binding | Deny sau khi thay đổi có hiệu lực |
| Default SA | Pod không chỉ định SA | Không thừa hưởng quyền đặc biệt |
| RoleBinding tới ClusterRole | Cùng ClusterRole, namespace payments | Chỉ phạm vi namespace cho resource namespaced |
| ClusterRoleBinding | Cùng ClusterRole, binding toàn cluster | Đúng phạm vi đã review, không vô tình mở rộng |

### 12.1. Kiểm thử với ServiceAccount

Ví dụ dùng `kubectl auth can-i` cho ServiceAccount:

```bash
kubectl auth can-i get deployments.apps \
  --as=system:serviceaccount:payments:deployment-reporter \
  -n payments

kubectl auth can-i get secrets \
  --as=system:serviceaccount:payments:deployment-reporter \
  -n payments

kubectl auth can-i list pods \
  --as=system:serviceaccount:payments:deployment-reporter \
  --all-namespaces
```

Các lệnh impersonation chỉ chạy được khi caller có quyền impersonate identity đó. Chúng là kiểm tra authorization, không tạo hoặc cấp token cho ServiceAccount.

### 12.2. Kiểm tra hành vi thực tế

`can-i` kiểm tra authorization decision cho một dạng request, nhưng chưa chứng minh toàn bộ ứng dụng/controller dùng đúng identity hoặc không có đường khác. Nên có test integration chạy dưới kubeconfig/ServiceAccount thật của workload trong namespace kiểm thử:

- Controller đọc Deployment thành công.
- Controller bị từ chối khi đọc Secret hoặc namespace ngoài phạm vi.
- Workload không cần API không có token mount.
- Không có Pod hoặc RoleBinding được tạo khi request bị từ chối.
- Audit log ghi nhận thay đổi RBAC và request nhạy cảm.
- Sau khi thu hồi binding, controller không tiếp tục dùng quyền cũ ngoài giới hạn nhất quán đã định.

## 13. Audit, policy review và quản lý vòng đời quyền

Kubernetes audit logging ghi nhận request tới API server theo policy audit được cấu hình. Với RBAC, cần chú ý các hành động:

- Tạo/sửa/xóa Role và ClusterRole.
- Tạo/sửa/xóa RoleBinding và ClusterRoleBinding.
- Thay đổi ServiceAccount, token request và cấu hình workload.
- Đọc Secret, exec/attach/port-forward và các subresource nhạy cảm.
- Sử dụng impersonation và các thao tác phê duyệt certificate.
- Thay đổi namespace, admission policy hoặc CRD làm thay đổi bề mặt quyền.

Một sự kiện audit hữu ích nên giúp xác định user/group/ServiceAccount, verb, resource/subresource, namespace, tên object, response code, thời điểm và nguồn request theo cấu hình log. Tránh đưa nội dung Secret hoặc credential vào log; cần lựa chọn audit level phù hợp vì log request body của resource nhạy cảm có thể tự tạo rò rỉ.

### 13.1. Rà soát quyền định kỳ

Một checklist thực tế:

1. Subject nào đang được gắn `cluster-admin` hoặc role tương đương?
2. Có RoleBinding nào tham chiếu ClusterRole nhưng được tạo ở quá nhiều namespace?
3. Có wildcard, `bind`, `escalate`, `impersonate`, quyền đọc Secret hoặc `pods/exec` không có owner?
4. ServiceAccount nào không còn workload sử dụng nhưng vẫn có binding?
5. Có group rộng như `system:authenticated` hoặc toàn bộ ServiceAccount nhận quyền nhạy cảm không?
6. Có role tùy chỉnh nào thừa quyền so với nhiệm vụ thực tế?
7. Default ServiceAccount hoặc token automount có đang mở rộng blast radius?
8. Các role/CRD/admission policy mới có làm thay đổi quyền hiệu lực không?
9. Quyền bị thu hồi đã được phản ánh trong các workload, controller và credential liên quan chưa?

### 13.2. Thay đổi RBAC cần review như code

Lưu manifest trong Git và review diff giúp truy vết ai đã thay đổi quyền. Pull request RBAC nên nêu:

- Nhiệm vụ nghiệp vụ cần quyền.
- Subject/group/ServiceAccount nhận quyền.
- API groups, resources, verbs và namespace.
- Lý do cần mỗi quyền nhạy cảm.
- Các quyền bị từ chối kỳ vọng và kết quả `kubectl auth can-i`.
- Đánh giá escalation qua Pod, Secret, exec, binding và impersonation.
- Người phê duyệt, kế hoạch rollout và rollback.

Không chỉ review YAML riêng lẻ: **binding mới có thể biến một ClusterRole cũ thành quyền rộng hơn cho một group mới**. Cần xem cả rule lẫn mọi subject đang được gắn vào nó.

## 14. Những lỗi cấu hình thường gặp

| Lỗi | Tác động | Cách sửa |
|---|---|---|
| Dùng `ClusterRoleBinding` thay cho RoleBinding | Mở quyền namespaced ra toàn cluster | Dùng RoleBinding nếu chỉ cần namespace |
| Cấp `cluster-admin` để chạy một lệnh | Đặc quyền quá rộng | Tạo Role/ClusterRole tối thiểu |
| Dùng wildcard resource/verb | Quyền tự mở rộng khi API mới xuất hiện | Liệt kê cụ thể |
| Gắn quyền cho `system:authenticated` | Mọi identity đã xác thực có thể nhận quyền | Gắn group/user/service account cụ thể |
| Cho toàn bộ ServiceAccount quyền đọc Secret | Lộ credential trên nhiều workload | Tách ServiceAccount và quyền tối thiểu |
| Cho quyền tạo Pod mà không xem xét admission | Có thể dùng workload để tiếp cận credential/quyền khác | Giới hạn workload và admission |
| Cấp `pods/exec` rộng | Truy cập shell và dữ liệu trong container | Cấp theo nhiệm vụ, namespace, audit |
| Cấp `bind`/`escalate`/`impersonate` tùy tiện | Tự nâng quyền hoặc giả danh | Quy trình đặc quyền có kiểm soát |
| Cho rằng RoleBinding giới hạn resource cluster-scoped | Nhầm phạm vi quyền | Xác định scope của resource và binding |
| Cho rằng `resourceNames` giới hạn create | Tạo rule không có tác dụng như mong đợi | Hiểu giới hạn của verb và API request |
| Chỉ xem manifest, không kiểm tra quyền hiệu lực | Bỏ sót group mapping và binding khác | Kiểm tra `can-i`, audit và integration |
| Dùng default SA cho mọi workload | Tăng blast radius | Tạo ServiceAccount riêng |
| Bỏ qua quyền gián tiếp qua workload | Escalation qua token/Secret/mount | Threat model cả đường Pod và controller |

## 15. Bài thực hành: thiết kế RBAC cho ứng dụng báo cáo

**Bối cảnh:** cluster có namespace `payments` và `finance`. Ứng dụng báo cáo chạy bằng ServiceAccount `deployment-reporter` trong `payments`, chỉ cần theo dõi Deployment và Pod để hiển thị trạng thái. Nhóm vận hành cần xem log của một số Pod theo quy trình riêng. Tenant admin của ứng dụng không phải Kubernetes cluster admin.

**Yêu cầu:**

1. Tạo ServiceAccount riêng cho reporter và Role/RoleBinding chỉ cho phép `get/list/watch` Deployment trong `payments`.
2. Xác định có cần quyền đọc Pod hay không; nếu cần, giải thích dữ liệu metadata có thể lộ và giới hạn phạm vi.
3. Viết test `can-i` chứng minh reporter đọc Deployment trong `payments` nhưng không sửa Deployment, đọc Secret, exec vào Pod hoặc truy cập namespace `finance`.
4. Đề xuất role riêng cho nhóm vận hành xem `pods/log`, chỉ cấp cho namespace và group cần thiết.
5. Phân tích vì sao quyền `create pods`, `patch deployments`, `get secrets`, `bind`, `escalate` và `impersonate` có thể dẫn đến escalation.
6. Kiểm tra các ClusterRoleBinding và group rộng; nêu cách phát hiện ServiceAccount không còn sử dụng nhưng vẫn có quyền.
7. Mô tả kiểm soát admission để ngăn reporter workload dùng ServiceAccount đặc quyền hoặc chạy container privileged nếu không được duyệt.
8. Lập audit/review plan cho thay đổi Role, ClusterRole, RoleBinding và ClusterRoleBinding.
9. Xác định cách thu hồi binding, xác minh quyền mới và kiểm tra token/workload không còn sử dụng quyền đã mất.

**Tiêu chí hoàn thành:** reporter thực hiện đúng tác vụ trong namespace `payments`; không đọc Secret, không sửa workload, không thực thi lệnh trong Pod và không truy cập namespace `finance`. Mọi quyền bổ sung đều có owner, lý do, test allow/deny và audit.

## 16. Những nguyên tắc cần nhớ

1. **Authentication xác minh danh tính; Kubernetes RBAC quyết định quyền trên API resource và verb.**
2. **Role định nghĩa rule, binding gắn rule với subject**; RoleBinding giới hạn phạm vi namespace, còn ClusterRoleBinding có thể mở quyền rộng toàn cluster.
3. **Least privilege cần chỉ rõ API group, resource, subresource và verb**; tránh wildcard và `cluster-admin` nếu nhiệm vụ không đòi hỏi.
4. **ServiceAccount là workload identity**; tách theo ứng dụng/nhiệm vụ, hạn chế token mount và không cấp quyền thừa cho default account.
5. **Quyền tạo/sửa workload, đọc Secret, exec, bind, escalate và impersonate có thể tạo đường leo thang đặc quyền**, cần threat model và kiểm thử riêng.
6. **RBAC không thay thế admission, NetworkPolicy, Pod security hoặc authorization nghiệp vụ của ứng dụng**; mỗi lớp giải quyết một loại ranh giới.
7. **Kiểm tra quyền hiệu lực bằng can-i, API review, integration test và audit**, không chỉ đọc YAML; rà soát và thu hồi binding theo vòng đời workload.

