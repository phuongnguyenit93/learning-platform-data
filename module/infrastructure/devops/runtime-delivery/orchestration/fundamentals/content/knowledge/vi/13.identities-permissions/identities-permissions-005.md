# Tách quyền sử dụng API khỏi quyền truy cập máy chủ hoặc tiến trình

## Một workload có nhiều lớp danh tính và quyền

Trong Kubernetes, một ứng dụng có thể đồng thời tương tác với Kubernetes API, đọc file cấu hình trong container, kết nối database và chạy trên một node cụ thể. Mỗi hành động đi qua một lớp kiểm soát quyền khác nhau. Một ServiceAccount có quyền đọc Pod qua API không tự làm tiến trình chạy với quyền root trong container; ngược lại, một tiến trình chạy bằng UID 0 trong container cũng không tự có quyền gọi Kubernetes API để đọc Secret hoặc xóa Deployment.

Để thiết kế bảo mật đúng, cần phân biệt ít nhất ba phạm vi:

1. **Quyền sử dụng Kubernetes API:** ai được xác thực và được phép đọc, tạo, sửa hoặc xóa tài nguyên trong API server.
2. **Quyền của tiến trình trong container:** tiến trình chạy bằng UID/GID nào, được đọc/ghi file nào, có Linux capabilities nào và bị giới hạn syscall ra sao.
3. **Quyền truy cập node hoặc máy chủ:** workload có thể nhìn thấy hoặc tác động đến tài nguyên của host ở mức nào; ai được đăng nhập và quản trị hệ điều hành node.

Các phạm vi này có thể liên quan nhưng không thay thế nhau. Kubernetes RBAC kiểm soát thao tác trên tài nguyên API. Linux kernel kiểm soát quyền của tiến trình đối với file, process, device và syscall. Quyền đăng nhập node thường được quản lý qua hệ thống IAM, SSH, tài khoản hệ điều hành và quy trình quản trị hạ tầng. Mạng, admission policy và cơ chế cô lập container tạo thêm các lớp bảo vệ.

## Quyền sử dụng Kubernetes API

Khi một client gửi request đến Kubernetes API server, hệ thống xử lý theo một chuỗi kiểm soát khái quát:

1. **Authentication (xác thực):** xác định danh tính của caller từ chứng thư client, bearer token, OIDC hoặc cơ chế được cluster cấu hình.
2. **Authorization (phân quyền):** kiểm tra danh tính đó có được phép thực hiện verb trên resource, namespace và phạm vi cụ thể hay không.
3. **Admission control:** áp dụng các chính sách hoặc thay đổi hợp lệ đối với request sau khi đã xác thực và được phân quyền, trước khi lưu đối tượng.
4. **Xử lý API:** API server kiểm tra schema, validation và lưu thay đổi nếu request hợp lệ.

Ví dụ, người vận hành chạy `kubectl get pods -n production`. `kubectl` sử dụng credential từ kubeconfig hoặc cơ chế xác thực được cấu hình để gửi request. API server xác định user và group, sau đó kiểm tra quyền `get` trên resource `pods` trong namespace `production`. Nếu thiếu quyền, request bị từ chối dù người dùng có thể đăng nhập vào máy chạy `kubectl`.

### User, group và ServiceAccount

Kubernetes có thể xác thực nhiều loại danh tính:

- **User:** thường đại diện cho con người hoặc hệ thống bên ngoài, được xác thực qua chứng thư, OIDC hoặc nhà cung cấp danh tính tích hợp.
- **Group:** tập hợp danh tính do cơ chế xác thực cung cấp; RBAC có thể cấp quyền cho group để quản lý nhiều user cùng lúc.
- **ServiceAccount (SA):** danh tính dành cho workload hoặc tiến trình chạy trong cluster khi cần gọi Kubernetes API.

ServiceAccount là đối tượng namespaced. Ví dụ `report-reader` trong namespace `analytics` có danh tính đầy đủ theo dạng `system:serviceaccount:analytics:report-reader`. Khi Pod khai báo `serviceAccountName: report-reader`, các request API từ workload có thể được xác thực dưới danh tính này nếu Pod được cấp credential tương ứng.

ServiceAccount không phải tài khoản Linux trong container. Nó không quyết định `id` trong shell trả về UID nào, không tự cấp quyền đọc file trên volume và không làm container trở thành root. Ngược lại, UID/GID của tiến trình cũng không quyết định danh tính API mà API server nhìn thấy; API server nhận credential của request, thường là token của ServiceAccount hoặc credential khác do ứng dụng chủ động sử dụng.

## RBAC kiểm soát hành động trên tài nguyên API

Role-Based Access Control (RBAC) là cơ chế authorization phổ biến trong Kubernetes. RBAC ghép danh tính với tập quyền thông qua các đối tượng:

- **Role:** định nghĩa quyền trong một namespace.
- **ClusterRole:** định nghĩa quyền có thể dùng ở phạm vi cluster hoặc được tham chiếu trong namespace.
- **RoleBinding:** gắn Role hoặc ClusterRole với user, group hoặc ServiceAccount trong một namespace.
- **ClusterRoleBinding:** gắn ClusterRole với subject ở phạm vi toàn cluster.

Một rule RBAC mô tả các API group, resource, verb và tùy chọn `resourceNames`. Ví dụ, workload chỉ cần đọc danh sách Pod trong namespace của nó có thể được cấp `get`, `list` và `watch` trên resource `pods`.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: analytics
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: analytics
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-pod-observer
  namespace: analytics
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: analytics
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

RoleBinding trên chỉ cấp quyền trong namespace `analytics`. ServiceAccount không có quyền sửa Deployment, đọc Secret hoặc truy cập Pod ở namespace khác chỉ vì nó có thể đọc Pod trong namespace này. Nếu workload cần xem tài nguyên ở nhiều namespace, phải thiết kế quyền rõ ràng, ví dụ dùng ClusterRole kết hợp với các RoleBinding tại từng namespace khi phù hợp.

### Verb không phải quyền Linux

Các verb thường gặp gồm:

| Verb | Ý nghĩa trên API |
|---|---|
| `get` | Đọc một đối tượng theo tên |
| `list` | Liệt kê đối tượng trong phạm vi được cấp |
| `watch` | Theo dõi thay đổi của đối tượng |
| `create` | Tạo đối tượng mới |
| `update` | Thay thế/cập nhật đối tượng |
| `patch` | Cập nhật một phần đối tượng |
| `delete` | Xóa đối tượng |
| `deletecollection` | Xóa một tập đối tượng, nếu API resource hỗ trợ |
| `bind`, `escalate`, `impersonate` | Các quyền đặc biệt liên quan đến gắn role, nâng quyền hoặc giả danh |

Quyền `get pods` cho phép đọc đối tượng Pod qua API. Nó không cho phép mở shell vào container. Quyền truy cập shell thường đi qua subresource `pods/exec`; quyền xem log đi qua `pods/log`. Tương tự, đọc Secret qua API là quyền trên resource `secrets`, còn tiến trình đọc file Secret được mount trong container là truy cập filesystem ở runtime.

```bash
# Kiểm tra quyền của danh tính hiện tại
kubectl auth can-i get pods -n analytics
kubectl auth can-i list pods -n analytics
kubectl auth can-i get secrets -n analytics

# Kiểm tra quyền truy cập subresource exec
kubectl auth can-i create pods/exec -n analytics

# Kiểm tra quyền xem log
kubectl auth can-i get pods/log -n analytics
```

Lệnh `kubectl auth can-i` kiểm tra quyền API theo danh tính mà client đang dùng. Nó không kiểm tra UID/GID của container, quyền đọc file trên node, NetworkPolicy hoặc quyền đăng nhập SSH vào node.

### RoleBinding và ClusterRoleBinding khác nhau ở phạm vi

RoleBinding luôn cấp quyền trong namespace nơi RoleBinding tồn tại, kể cả khi nó tham chiếu một ClusterRole. ClusterRoleBinding cấp quyền của ClusterRole ở phạm vi cluster. Vì vậy, một ClusterRole chỉ mô tả tập rule; phạm vi thực tế phụ thuộc binding sử dụng nó.

Ví dụ, một ClusterRole chỉ đọc Pod có thể được bind riêng vào các namespace cần thiết bằng RoleBinding. Cách này giúp tái sử dụng rule mà vẫn giới hạn phạm vi truy cập. Nếu dùng ClusterRoleBinding, danh tính được cấp quyền đọc Pod ở mọi namespace mà rule áp dụng.

Không nên cấp `cluster-admin` cho ứng dụng chỉ để xử lý một lỗi quyền nhỏ. Hãy xác định chính xác API group, resource, verb và namespace cần thiết, rồi cấp đúng phần quyền tối thiểu.

## ServiceAccount token và việc workload gọi API

Pod có thể nhận credential của ServiceAccount để gọi Kubernetes API. Trong các phiên bản Kubernetes hiện đại, token thường được cung cấp qua projected volume và có thời hạn, được kubelet làm mới theo cơ chế TokenRequest. Token không nên được xem như mật khẩu tĩnh tồn tại vô hạn.

Nếu ứng dụng không cần gọi Kubernetes API, nên tắt việc tự động mount token:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: web-runtime
  namespace: production
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      serviceAccountName: web-runtime
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/web:2.4.0
          ports:
            - name: http
              containerPort: 8080
```

Khi tắt automount ở ServiceAccount hoặc Pod, token mặc định không được tự động mount vào Pod. Ứng dụng vẫn có thể dùng một credential khác nếu được cấu hình riêng; việc tắt automount không tự chặn mọi đường mạng đến API server. NetworkPolicy hoặc firewall có thể bổ sung kiểm soát kết nối mạng.

Nếu workload thực sự cần gọi API, hãy tạo ServiceAccount riêng và chỉ cấp quyền cần thiết qua Role/RoleBinding. Ví dụ Deployment dùng `report-reader` ở trên có thể khai báo:

```yaml
spec:
  serviceAccountName: report-reader
  containers:
    - name: reporter
      image: registry.example.com/reporter:1.2.0
```

Nếu không đặt `automountServiceAccountToken: false` ở ServiceAccount hoặc Pod, token được mount tự động theo cấu hình mặc định của cluster. Ứng dụng có thể dùng token và CA bundle trong projected volume để xác thực TLS và gọi API. Nếu cần token cho một audience hoặc thời hạn cụ thể, có thể dùng projected service account token với cấu hình phù hợp; không nên sao chép token ra log hoặc đưa vào image.

## Quyền của tiến trình bên trong container

Sau khi container được khởi chạy, Linux kernel kiểm tra quyền của tiến trình dựa trên UID, GID, supplementary groups, file permissions, capabilities và các cơ chế bảo vệ khác. Những thuộc tính này không được điều khiển bởi Kubernetes RBAC.

Ví dụ, một tiến trình chạy bằng UID 10001 có thể chỉ đọc được file thuộc nhóm hoặc quyền phù hợp. Nếu file cấu hình trong image chỉ cho root đọc, ứng dụng chạy non-root có thể thất bại khi khởi động. Đây là lỗi filesystem permission, không phải lỗi thiếu quyền `get` trên Kubernetes API.

Kubernetes cho phép khai báo security context ở cấp Pod và container:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-worker
  namespace: production
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.com/worker:1.5.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir: {}
```

Trong ví dụ, tiến trình chạy bằng UID/GID 10001, root filesystem ở chế độ chỉ đọc và toàn bộ Linux capabilities mặc định bị loại bỏ. Ứng dụng chỉ ghi vào volume `/work` được khai báo riêng. `RuntimeDefault` yêu cầu runtime áp dụng seccomp profile mặc định của nó. Image phải hỗ trợ chạy non-root và thư mục ứng dụng cần quyền phù hợp; nếu không, container có thể khởi động thất bại.

### UID, GID và quyền trên volume

- `runAsUser` đặt UID của tiến trình trong container.
- `runAsGroup` đặt primary GID.
- `supplementalGroups` bổ sung nhóm cho tiến trình.
- `fsGroup` có thể giúp cấp quyền nhóm cho volume được mount theo cách mà volume plugin hỗ trợ; việc thay đổi owner hoặc permission cụ thể phụ thuộc loại volume và CSI driver.
- `readOnlyRootFilesystem` ngăn tiến trình ghi vào root filesystem của container; cần mount volume riêng cho thư mục cần ghi.

Nếu ứng dụng cần ghi vào `/var/lib/app`, hãy tạo volume và mount đúng vị trí thay vì chạy toàn bộ container bằng root. Với volume hiện có, kiểm tra owner, group và mode của thư mục để xác định `runAsUser`, `runAsGroup` hoặc `fsGroup` cần thiết. Không nên dùng `chmod 777` như cách sửa mặc định vì nó mở quyền rộng cho mọi user.

### Linux capabilities và privilege escalation

Linux capabilities chia nhỏ một số quyền vốn gắn với root truyền thống. Ví dụ `NET_BIND_SERVICE` cho phép bind cổng đặc quyền; `SYS_ADMIN` bao gồm nhiều thao tác nhạy cảm. Container không cần hầu hết capability mặc định cho ứng dụng web thông thường. Có thể drop toàn bộ rồi chỉ bổ sung capability cụ thể nếu có lý do kỹ thuật rõ ràng.

`allowPrivilegeEscalation: false` ngăn tiến trình trong container nâng quyền qua một số cơ chế như setuid hoặc file capabilities; trường này không thay thế việc chạy non-root và drop capability. `privileged: true` tạo container có quyền rộng hơn đáng kể đối với host và thường cần được coi là ngoại lệ có kiểm soát.

## Quyền truy cập node và máy chủ

Container chạy trên node nhưng được cô lập bằng các cơ chế như Linux namespaces, cgroups, capabilities, seccomp và Linux Security Modules (ví dụ AppArmor hoặc SELinux tùy hệ thống). Mức cô lập thực tế phụ thuộc cấu hình runtime, kernel, CNI/CSI và các quyền được cấp cho Pod.

Một container chạy UID 0 không mặc nhiên đồng nghĩa có quyền root trên host. Tuy nhiên, cấu hình làm giảm ranh giới cô lập có thể mở đường truy cập tài nguyên node. Các thiết lập cần xem xét kỹ gồm:

- `privileged: true`: cấp quyền rộng cho container và có thể cho phép truy cập thiết bị hoặc thao tác kernel nhạy cảm.
- `hostPath`: mount một đường dẫn từ filesystem node vào container; mount đường dẫn nhạy cảm như `/`, `/etc`, `/var/lib/kubelet` hoặc socket runtime có thể làm lộ dữ liệu hoặc cho phép tác động đến host.
- `hostPID: true`: cho phép Pod chia sẻ PID namespace với host, làm lộ tiến trình node và có thể tăng khả năng can thiệp tùy quyền khác.
- `hostNetwork: true`: dùng network namespace của node, thay đổi ranh giới mạng và cách áp dụng một số chính sách mạng.
- `hostIPC: true`: chia sẻ IPC namespace với host.
- Device mount và capability nhạy cảm: có thể cho phép truy cập thiết bị hoặc thao tác kernel ngoài nhu cầu ứng dụng.

Các quyền này không phải cách thay thế cho quyền API. Một Pod không có quyền `get secrets` vẫn có thể gây rủi ro nếu người tạo Pod được phép mount Secret vào container; một container không có ServiceAccount token vẫn có thể gây ảnh hưởng đến host nếu được chạy privileged hoặc mount socket quản trị. Cần kiểm soát cả RBAC lẫn admission policy và security context.

Quyền đăng nhập node qua SSH, console hoặc công cụ quản trị cloud được quản lý ở lớp hạ tầng. Kubernetes Role không cấp quyền SSH vào máy chủ. Ngược lại, quyền đăng nhập node không tự cấp quyền quản trị Kubernetes API, dù người có quyền root trên node có thể tác động đến kubelet, container runtime hoặc dữ liệu cục bộ tùy cấu hình. Tổ chức cần quản lý riêng danh tính người vận hành node, khóa SSH, IAM, audit và quy trình break-glass.

## Pod creation và exec có thể mở rộng quyền gián tiếp

Khi đánh giá RBAC, không chỉ nhìn các quyền đọc tài nguyên. Một danh tính có thể không có `get secrets` nhưng vẫn có quyền tạo Pod trong namespace. Nếu admission policy cho phép, người đó có thể tạo Pod tham chiếu Secret và chạy tiến trình để đọc dữ liệu được mount. Tương tự, quyền tạo Pod có thể cho phép chọn ServiceAccount có quyền API cao hơn, dùng hostPath hoặc yêu cầu cấu hình privileged nếu không có chính sách chặn.

Vì vậy, quyền `create` trên `pods`, `deployments`, `jobs` hoặc các workload controller có thể mang rủi ro cao hơn vẻ bề ngoài. Cần đánh giá khả năng người dùng điều khiển Pod template, chọn ServiceAccount, mount Secret, mount volume nhạy cảm và khai báo security context. Pod Security Admission với mức `restricted` hoặc admission policy tương đương có thể giới hạn các cấu hình nguy hiểm; chính sách cần được áp dụng phù hợp với namespace và ngoại lệ được phê duyệt.

Quyền `create` trên subresource `pods/exec` cho phép thực thi lệnh trong container. Người có quyền này có thể đọc file mà tiến trình container được phép đọc, sử dụng credential đã mount và tương tác với ứng dụng. Quyền exec không tự cấp quyền root hoặc quyền truy cập host, nhưng có thể làm lộ dữ liệu ứng dụng hoặc token ServiceAccount trong container. Chỉ cấp quyền exec cho nhóm cần hỗ trợ vận hành và ghi nhận hoạt động theo chính sách audit.

Quyền `get/list/watch` trên Secret cũng cần thận trọng: dữ liệu Secret được trả về qua API có thể chứa credential. Ngoài ra, người có quyền tạo hoặc cập nhật Pod có thể gián tiếp sử dụng Secret qua volume hoặc environment variable mà không cần trực tiếp đọc đối tượng Secret qua API. Đây là lý do RBAC và admission control phải được thiết kế cùng nhau.

## Bảng phân biệt các lớp quyền

| Câu hỏi | Cơ chế kiểm soát chính | Ví dụ kiểm tra |
|---|---|---|
| Ai được đọc Deployment trong namespace? | Authentication và Kubernetes RBAC | `kubectl auth can-i get deployments -n production` |
| Workload được gọi API để liệt kê Pod không? | ServiceAccount token và RBAC | `kubectl auth can-i list pods --as=system:serviceaccount:analytics:report-reader -n analytics` |
| Tiến trình chạy bằng UID/GID nào? | Container securityContext và image | `kubectl exec ... -- id` |
| Tiến trình có đọc được file cấu hình không? | Unix file mode, owner/group, mount và LSM | `kubectl exec ... -- ls -l /path` |
| Container có quyền syscall hoặc capability nào? | Capabilities, seccomp, AppArmor/SELinux | Kiểm tra Pod securityContext và runtime policy |
| Pod có thể mount đường dẫn host hoặc chạy privileged không? | RBAC cho phép tạo Pod, admission policy và Pod security context | Kiểm tra Pod spec, Pod Security Admission và policy |
| Ai được SSH vào node? | IAM, SSH certificate/key, OS account và audit | Kiểm tra quy trình quản trị node của nền tảng |
| Pod có kết nối được database không? | NetworkPolicy, firewall, TLS và quyền database | Kiểm tra route, policy và xác thực ở database |

Các lệnh kiểm tra API không thay thế kiểm tra tiến trình hoặc node. Ngược lại, `id` bên trong container không cho biết ServiceAccount có quyền `list pods` hay không.

## Ví dụ kết hợp quyền API tối thiểu và quyền tiến trình hạn chế

Một worker chỉ cần đọc ConfigMap để lấy danh sách cấu hình, không cần sửa tài nguyên và không cần quyền trên node. Có thể cấp Role chỉ đọc ConfigMap trong namespace `analytics`, gắn với ServiceAccount riêng và chạy container non-root:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: analytics
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: analytics
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: analytics
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: analytics
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: configmap-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-sync
  namespace: analytics
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-sync
  template:
    metadata:
      labels:
        app: config-sync
    spec:
      serviceAccountName: config-reader
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: sync
          image: registry.example.com/config-sync:1.0.0
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir: {}
```

Trong ví dụ này, ServiceAccount xác định danh tính khi worker gọi API; Role/RoleBinding giới hạn API quyền đọc ConfigMap trong namespace `analytics`; securityContext giới hạn quyền Linux của tiến trình. Không có quyền đọc Secret, sửa Deployment, truy cập namespace khác hoặc dùng hostPath. Nếu worker không cần gọi API sau khi khởi động, có thể chuyển cấu hình sang mount ConfigMap và tắt automount token để loại bỏ credential API khỏi Pod.

## Quy trình chẩn đoán lỗi quyền

Khi workload nhận `Forbidden`, `Permission denied` hoặc không truy cập được tài nguyên, trước hết xác định lớp gây lỗi:

1. **Lỗi API `401 Unauthorized`:** kiểm tra credential, token hết hạn, issuer/audience, kubeconfig hoặc cấu hình xác thực.
2. **Lỗi API `403 Forbidden`:** xác định user/ServiceAccount mà API server nhận được, namespace, verb, resource và RBAC binding.
3. **Lỗi filesystem `Permission denied`:** kiểm tra UID/GID, owner, mode, `fsGroup`, mount path, read-only filesystem và LSM.
4. **Lỗi kết nối:** kiểm tra NetworkPolicy, firewall, DNS, route, TLS và quyền xác thực của dịch vụ đích.
5. **Lỗi liên quan host/device:** kiểm tra hostPath, device, capability, privileged mode, seccomp và chính sách admission.

Các lệnh sau giúp quan sát cấu hình và danh tính:

```bash
# Xem ServiceAccount và binding liên quan
kubectl get serviceaccount -n analytics
kubectl get role,rolebinding -n analytics

# Kiểm tra quyền API của ServiceAccount
kubectl auth can-i list configmaps --as=system:serviceaccount:analytics:config-reader -n analytics
kubectl auth can-i get secrets --as=system:serviceaccount:analytics:config-reader -n analytics

# Xem ServiceAccount và securityContext của Pod
kubectl get pod -n analytics -l app=config-sync -o yaml

# Kiểm tra UID/GID và quyền file bên trong container
kubectl exec -n analytics deploy/config-sync -- id
kubectl exec -n analytics deploy/config-sync -- ls -ld /tmp
```

Lệnh impersonation với `--as` cần người chạy có quyền `impersonate` tương ứng. Nếu không có quyền này, hãy kiểm tra bằng danh tính hiện tại hoặc nhờ quản trị viên thực hiện phép thử. Việc `kubectl auth can-i` trả về `yes` chỉ xác nhận authorization theo request được mô phỏng; nó không chứng minh Pod thực tế có token hợp lệ, có kết nối mạng đến API server hoặc ứng dụng đang dùng đúng ServiceAccount.

## Các nguyên tắc thiết kế quyền

- **Tách ServiceAccount theo workload:** mỗi ứng dụng hoặc nhóm chức năng nên có danh tính riêng, tránh dùng chung default ServiceAccount với quyền rộng.
- **Không mount token nếu không cần:** đặt `automountServiceAccountToken: false` ở Pod hoặc ServiceAccount khi ứng dụng không gọi Kubernetes API.
- **Cấp RBAC tối thiểu:** chỉ cấp verb, resource, API group và namespace cần thiết; tránh `cluster-admin`, wildcard `*` và ClusterRoleBinding rộng.
- **Đánh giá quyền tạo workload:** quyền tạo Pod/Deployment/Job có thể gián tiếp cho phép dùng Secret, ServiceAccount hoặc cấu hình host nhạy cảm nếu admission không hạn chế.
- **Chạy non-root:** đặt UID/GID cụ thể, `runAsNonRoot`, drop capabilities và tắt privilege escalation nếu ứng dụng hỗ trợ.
- **Giới hạn filesystem:** dùng root filesystem read-only, mount volume ghi được ở đúng vị trí và cấp quyền file theo nhóm cần thiết.
- **Giới hạn host access:** tránh privileged, hostPath nhạy cảm, hostPID, hostIPC và hostNetwork nếu không có yêu cầu rõ ràng.
- **Áp dụng admission policy:** dùng Pod Security Admission hoặc chính sách tương đương để ngăn workload vượt mức quyền được cho phép.
- **Quản lý node riêng biệt:** giới hạn quyền SSH/IAM, audit thao tác quản trị và bảo vệ kubelet/container runtime.
- **Kiểm tra định kỳ:** rà soát RoleBinding, ClusterRoleBinding, ServiceAccount token, quyền exec và các workload có securityContext đặc biệt.

## Tình huống tổng hợp

Giả sử nhóm phát triển yêu cầu một worker đọc danh sách Pod để đồng bộ metadata, nhưng không cần quản lý node. Thiết kế phù hợp là tạo ServiceAccount riêng, Role chỉ có `get/list/watch` trên Pod trong namespace của ứng dụng và RoleBinding tương ứng. Worker dùng token projected để gọi API, chạy non-root với filesystem hạn chế và không mount host path.

Nếu worker báo `Forbidden`, kiểm tra RBAC và ServiceAccount trước. Nếu API trả `Forbidden` đã được xử lý nhưng worker báo không đọc được `/var/lib/app/config.json`, kiểm tra UID/GID và quyền file. Nếu worker kết nối được API nhưng không kết nối được database, kiểm tra NetworkPolicy, DNS, TLS và credential database. Mỗi lỗi thuộc một lớp quyền khác nhau nên cần bằng chứng đúng lớp.

Nếu người dùng có quyền tạo Pod trong namespace, cần kiểm tra thêm admission policy: người đó có thể chọn ServiceAccount khác, mount Secret hoặc yêu cầu hostPath hay không? Giới hạn RBAC ở mức đọc Pod không đủ nếu quyền tạo workload cho phép tạo một Pod có cấu hình nguy hiểm. Tương tự, cấp quyền `pods/exec` cho người không cần hỗ trợ runtime có thể làm lộ dữ liệu mà tiến trình được phép đọc.

Tách quyền API khỏi quyền tiến trình và máy chủ giúp giảm phạm vi ảnh hưởng khi một credential hoặc container bị xâm nhập. Thiết kế tốt xác định rõ danh tính nào gọi API, tiến trình chạy với UID/GID nào, nó cần đọc/ghi tài nguyên gì và có thể tiếp cận phần nào của node. Khi RBAC, securityContext, admission policy, NetworkPolicy và quản trị node được phối hợp, workload có thể thực hiện đúng chức năng với quyền vừa đủ.
