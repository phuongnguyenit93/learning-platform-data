# Khác biệt giữa namespace logic với ranh giới cách ly bảo mật hoàn chỉnh

## Mục tiêu học tập

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **Namespace và metadata**, bài này phân biệt hai ý thường bị đánh đồng:

1. **Namespace Kubernetes là phạm vi tổ chức logic của nhiều tài nguyên API.**
2. **Ranh giới cách ly bảo mật đầy đủ đòi hỏi nhiều lớp kiểm soát độc lập**, từ quyền truy cập API đến mạng, quyền của Pod, node, storage và control plane.

Sau bài học, bạn có thể giải thích namespace cung cấp và không cung cấp điều gì, thiết kế lớp bảo vệ bổ sung bằng RBAC, NetworkPolicy, Pod Security Admission và ResourceQuota, đồng thời chứng minh bằng một bài lab rằng hai namespace khác nhau vẫn có thể giao tiếp qua mạng.

> **Phạm vi:** Các thao tác minh họa dùng một cluster lab với `kubectl` đã cấu hình. Quyền và khả năng thực thi chính sách tùy RBAC, plugin mạng (CNI), admission configuration và hạ tầng của cluster. Không thử thay đổi chính sách namespace hoặc network trên production mà chưa đánh giá ảnh hưởng.

## 1. Kubernetes namespace thực sự là gì?

**Namespace** là một đối tượng Kubernetes dùng để tạo **phạm vi tên và quản trị** cho nhiều tài nguyên API. Ví dụ, namespace `team-a` và `team-b` đều có thể có Pod tên `web` vì hai Pod thuộc hai phạm vi tên khác nhau.

```bash
# Xem các namespace hiện có
kubectl get namespaces

# Liệt kê Pod trong một namespace
kubectl get pods -n team-a

# Liệt kê Pod từ mọi namespace mà danh tính có quyền xem
kubectl get pods --all-namespaces

# Xem tài nguyên API có namespace hay thuộc phạm vi cluster
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
```

Một số namespace thường gặp do Kubernetes sử dụng là `default`, `kube-system`, `kube-public` và `kube-node-lease`. Namespace mới tạo **không tự được cấp node riêng, mạng riêng, cluster API riêng hoặc kho etcd riêng**.

### 1.1. Tài nguyên namespaced và tài nguyên cluster-scoped

| Nhóm | Ví dụ | Phạm vi |
| --- | --- | --- |
| Namespaced | Pod, Deployment, ReplicaSet, Service, ConfigMap, Secret, ServiceAccount, Job, PVC | Thuộc một namespace cụ thể |
| Namespaced | Role, RoleBinding, NetworkPolicy, ResourceQuota, LimitRange | Có hiệu lực trong/phù hợp với phạm vi namespace và chức năng của từng API |
| Cluster-scoped | Node, Namespace, PersistentVolume, StorageClass, ClusterRole, ClusterRoleBinding | Không thuộc riêng namespace nào |
| Cluster-scoped | Một số tài nguyên cấu hình hạ tầng/API như CustomResourceDefinition | Ảnh hưởng đến toàn cluster hoặc một phần hạ tầng theo loại tài nguyên |

**Bản thân đối tượng Namespace là cluster-scoped.** Không có khái niệm namespace lồng trong namespace. Khi đọc `metadata.namespace` của Pod, bạn biết Pod nằm ở đâu về mặt API; trường này **không cho biết** Pod đang chạy trên node nào hoặc cách ly mạng ra sao.

Ví dụ hai Pod có tên giống nhau:

```text
team-a / Pod web  ── metadata.namespace: team-a
team-b / Pod web  ── metadata.namespace: team-b
```

Trong lệnh `kubectl`, tùy chọn `-n` chọn namespace mục tiêu; tùy chọn `--all-namespaces` mở rộng phạm vi truy vấn trong giới hạn quyền API. Việc đổi namespace mặc định trong kubeconfig chỉ thay đổi **đích mặc định của client**, không tạo thêm lớp bảo vệ truy cập.

### 1.2. Namespace Kubernetes không phải Linux namespace

Tên gọi dễ gây nhầm. **Linux namespace** là cơ chế của kernel dùng để cách ly những góc nhìn như process ID, mount, network namespace của tiến trình/container. **Kubernetes namespace** là khái niệm tổ chức **đối tượng API**, không trực tiếp tạo ra một network namespace Linux riêng cho mọi Pod cùng namespace Kubernetes.

Pod trên hai namespace Kubernetes có thể được scheduler đặt trên **cùng node**, chia sẻ kernel và một số thành phần runtime của node theo thiết kế; đường mạng giữa chúng do CNI và chính sách mạng chi phối. Không nên coi việc đổi `metadata.namespace` thành một “sandbox” bảo mật của hệ điều hành.

## 2. Namespace cung cấp gì và điều gì vẫn dùng chung?

| Thành phần | Namespace cung cấp | Namespace không tự bảo đảm |
| --- | --- | --- |
| **Tên và quản trị** | Phạm vi tên cho nhiều object; lọc danh sách, sự kiện, truy vấn và chính sách | Không tránh được lỗi tác động chéo nếu tài khoản có quyền trên nhiều namespace |
| **RBAC** | Nơi gắn `Role` và `RoleBinding` để giới hạn quyền đối với tài nguyên namespaced | Không tự cấp/thu hồi quyền theo ranh giới team; ClusterRoleBinding vẫn có thể cấp quyền rộng |
| **Mạng** | Nhãn namespace có thể được NetworkPolicy dùng để chọn nguồn/đích | Không mặc định chặn Pod ở namespace khác kết nối |
| **Lập lịch** | Có thể phân bổ quota hoặc chính sách cho workloads theo namespace | Không tạo node riêng, không buộc Pod mỗi namespace chạy trên node khác nhau |
| **Tài nguyên** | `ResourceQuota` và `LimitRange` giúp kiểm soát yêu cầu/giới hạn sử dụng | Không bảo đảm hiệu năng hay cô lập CPU/memory tuyệt đối giữa tenant trên cùng node |
| **Container** | Có thể cấu hình mức Pod Security Admission theo namespace | Không phải ranh giới kernel/VM; Pod đặc quyền có thể tạo rủi ro nghiêm trọng nếu được cho phép |
| **Storage** | PVC và nhiều tham chiếu Secret/ConfigMap nằm trong namespace | PV, CSI, backend lưu trữ và quyền của operator có thể dùng chung |
| **Control plane** | Nhiều controller quan sát và quản lý object theo phạm vi namespace | API server, etcd, scheduler và thành phần hệ thống thường dùng chung toàn cluster |

Hình dung một cluster có hai team:

```mermaid
flowchart TB
    API["API server + etcd + controllers của cùng cluster"]
    A["Namespace team-a\nPod A / Service A / Secret A"]
    B["Namespace team-b\nPod B / Service B / Secret B"]
    N["Node pool / kubelet / CRI / CNI dùng chung"]
    API --> A
    API --> B
    A --> N
    B --> N
    A <-.->|"Lưu lượng giữa Pod tùy CNI và chính sách"| B
```

**Kết luận của sơ đồ:** namespace là **đường phân nhóm API**; mức bảo vệ giữa hai nhóm phụ thuộc các lớp kiểm soát được áp dụng trên cùng hạ tầng.

## 3. Ba loại ranh giới cần phân biệt

Trong thiết kế multi-tenancy, thường cần trả lời ba câu hỏi riêng:

1. **Ranh giới quản trị:** Ai có quyền đọc, tạo, sửa hoặc xóa những tài nguyên nào qua Kubernetes API?
2. **Ranh giới lưu lượng:** Pod nào có thể kết nối tới Pod, Service, database hoặc endpoint nào?
3. **Ranh giới thực thi:** Nếu một workload có lỗi hoặc bị chiếm quyền, nó có thể tác động đến host, kernel, runtime, volume và workload của tenant khác đến đâu?

Namespace giúp định hình ranh giới thứ nhất nhưng không tự giải quyết trọn vẹn cả ba. Những lớp phòng vệ thường gặp:

| Ranh giới | Cơ chế chính | Ví dụ rủi ro nếu thiếu |
| --- | --- | --- |
| API | RBAC, danh tính ServiceAccount, admission, audit | Một tài khoản có thể đọc Secret hoặc xóa Deployment của team khác |
| Mạng | CNI thực thi NetworkPolicy, firewall, policy ở gateway, xác thực dịch vụ | Pod ở team-b truy cập HTTP nội bộ của team-a ngoài dự kiến |
| Pod | Pod Security Admission, admission policy, securityContext, seccomp, AppArmor/SELinux khi phù hợp | Pod chạy đặc quyền, mount host hoặc sử dụng host namespaces nguy hiểm |
| Tài nguyên | ResourceQuota, LimitRange, requests/limits, capacity planning | Một tenant chiếm quota hoặc làm cạn tài nguyên node dùng chung |
| Node/host | Node pools, taints/affinity, hardening OS/runtime, chính sách kubelet | Workload không tin cậy ảnh hưởng Pod khác trên cùng host |
| Dữ liệu | CSI/storage ACL, Secret RBAC, encryption, backup | Đọc nhầm dữ liệu hoặc gây lỗi volume của workload khác |
| Control plane | Tách cluster khi cần, giới hạn quyền quản trị, HA và giám sát | Sự cố hoặc chiếm quyền ở thành phần cluster chung ảnh hưởng mọi tenant |

**Một namespace không phải “máy ảo ảo hóa” hay “cluster con”.** Với các bên có cùng mức tin cậy, một cluster chia namespace và dùng các biện pháp trên có thể đáp ứng nhu cầu quản trị. Với tenant đối kháng hoặc dữ liệu có yêu cầu cách ly rất cao, cần đánh giá kiến trúc **cluster riêng** hay ranh giới hạ tầng mạnh hơn.

## 4. RBAC: ranh giới quyền trên Kubernetes API

Kubernetes dùng RBAC để xác định một danh tính có thể gọi những động từ API (`get`, `list`, `watch`, `create`, `update`, `patch`, `delete`...) trên loại tài nguyên nào.

- **Role:** tập quyền trong một namespace, dành cho tài nguyên phù hợp với phạm vi namespaced.
- **RoleBinding:** gắn quyền cho user/group/ServiceAccount trong namespace của RoleBinding. Có thể tham chiếu `Role` hoặc `ClusterRole`.
- **ClusterRole:** định nghĩa quyền ở phạm vi cluster, cũng có thể được dùng qua RoleBinding để cấp quyền phù hợp trong **một namespace**.
- **ClusterRoleBinding:** gắn `ClusterRole` với danh tính ở **phạm vi cluster**; có thể cho quyền trên nhiều namespace hoặc tài nguyên cluster-scoped tùy rules.

### 4.1. Minh họa Role chỉ đọc Pod

Giả sử ServiceAccount `observer` nằm ở `team-b`, còn đối tượng được cấp quyền đọc ở `team-a`. Điều này cho thấy **namespace của danh tính không tự quyết định phạm vi quyền**: một RoleBinding trong `team-a` hoàn toàn có thể trỏ đến ServiceAccount ở `team-b`.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer
  namespace: team-b
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-pod-reader
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: team-b
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-reader
```

Trong môi trường lab, lưu cấu hình thành `rbac-cross-ns.yaml` và áp dụng **sau khi cả hai namespace tồn tại**:

```bash
kubectl apply -f rbac-cross-ns.yaml

# Kiểm tra dưới danh tính ServiceAccount (yêu cầu người gọi có quyền impersonate)
kubectl auth can-i list pods -n team-a \
  --as=system:serviceaccount:team-b:observer

kubectl auth can-i list secrets -n team-a \
  --as=system:serviceaccount:team-b:observer
```

Trong lab chỉ có quyền từ ví dụ, kết quả kỳ vọng lần lượt là **yes** cho `list pods` và **no** cho `list secrets`. Nếu ServiceAccount có các binding khác, kết quả thực tế có thể rộng hơn: Kubernetes RBAC tổng hợp các quyền được cấp, không dùng luật deny tường minh để phủ định các quyền khác.

**Lưu ý:** Để dùng `--as`, danh tính đang gọi phải có quyền `impersonate`; nếu bị từ chối impersonation, không thể dựa vào kết quả đó để suy ra quyền của ServiceAccount.

### 4.2. Những giới hạn của RBAC

- RBAC bảo vệ **Kubernetes API**, không tự lọc kết nối TCP giữa hai Pod.
- Quyền `get/list/watch secrets` là quyền nhạy cảm; Secret trong namespace vẫn có thể bị đọc nếu danh tính được cấp quyền phù hợp.
- Người có quyền tạo hoặc chỉnh sửa Pod trong namespace có thể có các cách truy cập tới tài nguyên dùng bởi Pod, tùy ServiceAccount, volume và chính sách admission. Cần đánh giá toàn bộ quyền triển khai workload chứ không chỉ quyền `get secrets`.
- Token ServiceAccount và kubeconfig phải được bảo vệ. Với workload không cần gọi API, cân nhắc `automountServiceAccountToken: false`.
- Namespace không chặn ClusterRoleBinding cấp quyền rộng, controller/operator chạy trên nhiều namespace hoặc quyền quản trị hạ tầng.

Để xác minh:

```bash
kubectl auth can-i get pods -n team-a
kubectl auth can-i list secrets -n team-a
kubectl get rolebindings -n team-a
kubectl get clusterrolebindings
```

Không thử “sửa quyền cho chạy được” bằng cách cấp bừa `cluster-admin`. Thiết kế quyền tối thiểu cho từng nhóm, kiểm tra lại và có audit/giám sát thay đổi binding.

## 5. Mạng: namespace khác nhau **không mặc định chặn kết nối**

Trong mô hình mạng Kubernetes, Pod có địa chỉ IP và có thể giao tiếp với các Pod khác thông qua networking do CNI cung cấp. Việc một Pod ở `team-a` và Pod khác ở `team-b` **không tự tạo firewall** ngăn chúng giao tiếp.

Service thường chọn Pod backend **trong cùng namespace** qua `spec.selector`, nhưng client ở namespace khác vẫn có thể gọi Service theo DNS đầy đủ (nếu kết nối mạng/chính sách cho phép):

```text
web.team-a.svc.cluster.local
│   │      │   └─ domain của cluster, thường là cluster.local
│   │      └───── loại DNS Service
│   └──────────── namespace chứa Service
└──────────────── tên Service
```

Tên domain cluster có thể được tùy chỉnh, vì vậy `cluster.local` trong ví dụ không phải một giá trị cố định cho mọi cụm.

### 5.1. NetworkPolicy kiểm soát lưu lượng như thế nào?

`NetworkPolicy` là tài nguyên namespaced khai báo quy tắc lưu lượng vào (**Ingress**) hoặc ra (**Egress**) của những Pod được chọn bởi `spec.podSelector`. Nó có hiệu lực **khi CNI/dataplane thực tế hỗ trợ và thực thi NetworkPolicy**.

Những nguyên tắc quan trọng:

- Việc tạo namespace **không tự tạo NetworkPolicy mặc định** để chặn tất cả.
- Khi chưa bị cô lập theo một hướng bởi policy phù hợp, lưu lượng theo hướng đó mặc định được phép theo mô hình NetworkPolicy; mạng và firewall hạ tầng vẫn có thể áp dụng ràng buộc khác.
- Nhiều policy chọn cùng Pod tạo các **quyền cho phép cộng dồn**, không phải danh sách cho phép cuối cùng được ghi đè theo thứ tự manifest.
- `podSelector` chọn Pod trong **namespace của chính NetworkPolicy**; `namespaceSelector` chọn namespace qua **label namespace**, không phải tên Pod.
- Một kết nối thành công thường cần đáp ứng đồng thời chính sách **egress của Pod nguồn** và **ingress của Pod đích**.

Ví dụ policy chỉ chặn **ingress** của Pod có nhãn `app=web` ở `team-a`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-web-ingress
  namespace: team-a
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress: []
```

Policy này **không chặn egress** từ Pod `web` và không áp dụng cho Pod khác không khớp `app=web`. Muốn “default deny ingress cho mọi Pod của namespace”, dùng `podSelector: {}` trong policy ở namespace đó; muốn kiểm soát egress cần quy tắc `policyTypes: [Egress]` thích hợp. Không nên gọi một policy chỉ cấm ingress là “cách ly hoàn toàn namespace”.

### 5.2. Cho phép có chọn lọc theo nhãn namespace

Khi đã có chính sách chặn ingress, có thể mở lại **một luồng xác định**. Ví dụ cho Pod từ namespace có nhãn `security.example.com/web-client=allowed` truy cập TCP/80 của `app=web` ở `team-a`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-web-from-approved-namespace
  namespace: team-a
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              security.example.com/web-client: allowed
      ports:
        - protocol: TCP
          port: 80
```

**Ai được sửa nhãn namespace là một quyết định bảo mật.** Nếu người không đáng tin được đổi nhãn namespace thành `allowed`, họ có thể vô tình hoặc cố ý mở rộng tập nguồn được NetworkPolicy tin cậy. Bảo vệ quyền sửa Namespace và quy ước label bằng RBAC/admission.

NetworkPolicy cơ bản là bộ lọc theo Pod/namespace/IP/port, **không cung cấp xác thực người dùng ứng dụng, mTLS hay phân quyền HTTP endpoint**. Với dịch vụ nhạy cảm vẫn cần xác thực và cấp quyền ở tầng ứng dụng/gateway hoặc giải pháp khác.

## 6. Pod Security Admission: kiểm soát cấu hình Pod nguy hiểm

Namespace có thể gắn nhãn để chọn mức **Pod Security Standards** khi cluster sử dụng **Pod Security Admission (PSA)**.

Ba mức chính:

| Mức | Ý tưởng | Phù hợp với |
| --- | --- | --- |
| `privileged` | Gần như không đặt hạn chế theo chuẩn Pod Security | Thành phần hạ tầng đặc biệt được tin cậy và quản lý chặt |
| `baseline` | Chặn nhiều cấu hình nguy hiểm phổ biến nhưng chưa yêu cầu hardening nghiêm ngặt nhất | Workload có mức tương thích rộng |
| `restricted` | Hạn chế nghiêm ngặt hơn, hướng tới thực hành bảo mật Pod tốt | Workload có thể đáp ứng yêu cầu hardened |

Ba chế độ áp dụng chính sách:

- `enforce`: từ chối tạo/cập nhật Pod vi phạm các yêu cầu áp dụng ở admission.
- `warn`: trả cảnh báo cho người gửi yêu cầu.
- `audit`: ghi nhận thông tin phù hợp vào audit khi cấu hình audit hoạt động.

Ví dụ **cấu hình mức áp dụng**, không cần gắn vào namespace lab trước khi kiểm tra độ tương thích:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-a
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Trong môi trường vận hành nên **quyết định phiên bản chính sách** qua các nhãn `pod-security.kubernetes.io/*-version` theo phiên bản Kubernetes và kế hoạch nâng cấp đã kiểm thử. Tránh ngầm coi mức `restricted` sẽ cho chạy mọi image hoặc manifest cũ.

**PSA không phải ranh giới bảo mật hoàn chỉnh:** nó kiểm tra cấu hình Pod tại admission; không thay thế RBAC, CNI, runtime hardening, network policy, secret policy hoặc node isolation. Khi thay nhãn enforce cho namespace đã có Pod, các Pod đang chạy **không tự bị evict chỉ vì lần thay đổi đó**; việc tạo/sửa Pod tiếp theo sẽ chịu quy tắc admission thích hợp.

Đặc biệt lưu ý những cấu hình như container `privileged`, sử dụng `hostNetwork`, `hostPID`, `hostIPC`, mount `hostPath` hoặc cấp capabilities nguy hiểm. Các khả năng này cần được xét theo Pod Security Standards và nhu cầu workload cụ thể vì có thể làm suy yếu ranh giới với host.

## 7. ResourceQuota, LimitRange và cách ly tài nguyên

Hai object thường được gắn theo namespace:

- **ResourceQuota** giới hạn tổng lượng tài nguyên hoặc số object mà một namespace được phép yêu cầu/tạo. Khi vượt quota, admission có thể từ chối tài nguyên mới hoặc thay đổi làm vượt hạn mức.
- **LimitRange** đặt mặc định và/hoặc giới hạn tối thiểu/tối đa cho requests/limits của Pod hoặc container theo cấu hình.

Ví dụ trên namespace `team-a` (các con số chỉ để minh họa):

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-a
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "20"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: team-a
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
```

Quota và LimitRange giúp giảm rủi ro một team tạo quá nhiều Pod hoặc yêu cầu tài nguyên vô hạn. Tuy nhiên:

- **Quota là kiểm tra admission theo namespace**, không có nghĩa Kubernetes dự trữ sẵn đúng lượng CPU/RAM đó trên một nhóm node.
- Các Pod thuộc hai namespace vẫn có thể cùng chạy trên node; việc dùng chung CPU, I/O, network hoặc storage backend có thể ảnh hưởng lẫn nhau.
- Requests/limits, QoS, scheduler, eviction policies và capacity planning vẫn cần thiết để quản lý hiệu năng.
- Không phải mọi loại tài nguyên hay hành vi “noisy neighbor” đều được ResourceQuota kiểm soát; còn phải xét giới hạn thực tế của node, CNI, CSI và workload.

Với môi trường nhiều team, quota là **cơ chế quản trị năng lực**, còn cách ly thực thi/hiệu năng đòi hỏi nhiều biện pháp khác.

## 8. Secrets, ServiceAccount và storage: cùng namespace chưa đủ an toàn

### 8.1. Secret được đặt trong namespace, nhưng quyền đọc do RBAC quyết định

Một Pod dùng `env.valueFrom.secretKeyRef` hoặc volume Secret thông thường tham chiếu Secret **cùng namespace** qua tên. Điều đó hỗ trợ việc tổ chức tài nguyên nhưng **không đồng nghĩa** mọi người hoặc mọi Pod ở namespace khác đều bất khả xâm phạm dữ liệu:

- Người dùng hoặc ServiceAccount có quyền API phù hợp có thể đọc Secret ở namespace khác nếu có binding cấp quyền.
- Những actor có quyền tạo hoặc sửa workload/Pod trong namespace có thể có đường gián tiếp để sử dụng Secret qua Pod do họ triển khai, tùy các kiểm soát bổ sung.
- Operator/controller/CSI driver và một số thành phần hệ thống có thể cần quyền liên namespace.
- Kubernetes Secret không nên được xem là một kho bí mật mạnh chỉ nhờ được đặt trong namespace. Cần xét RBAC, encryption at rest, chính sách quản lý khóa và audit.

### 8.2. Storage có thể có thành phần cluster-scoped

PVC là namespaced, nhưng PV và StorageClass là cluster-scoped; backend lưu trữ thường được quản lý qua driver/controller dùng chung. Chọn đúng StorageClass, quyền trên backend, mã hóa, backup và chính sách thu hồi dữ liệu là những trách nhiệm **ngoài phạm vi Namespace**.

Đặc biệt, việc xóa namespace có thể xóa PVC và kéo theo hành vi xử lý PV/volume theo `reclaimPolicy`, CSI và backend. **Không dùng việc xóa namespace như một cách thử ranh giới bảo mật** khi có dữ liệu cần giữ.

### 8.3. Quyền của ServiceAccount không gắn với “team” một cách tự động

Danh tính ServiceAccount mang dạng `system:serviceaccount:<namespace>:<name>`; đây là thông tin định danh, **không phải bản thân quy tắc cho phép hoặc chặn**. Một RoleBinding ở namespace khác có thể cấp quyền cho danh tính đó như ví dụ phần RBAC.

Workload không cần Kubernetes API nên giảm bề mặt tấn công bằng cách tắt tự động mount token, giới hạn RBAC, tránh gắn kubeconfig admin vào Pod và giám sát việc tạo các binding quyền rộng.

## 9. Thực hành: hai namespace vẫn có thể giao tiếp

Thực hành này cung cấp **bằng chứng quan sát** cho giới hạn của namespace. Cần cluster lab, quyền tạo namespace/Deployment/Service/Pod/NetworkPolicy và CNI đang hoạt động. Mọi tài nguyên được tạo trong hai namespace dành riêng `team-a`, `team-b`; nếu các tên này đã có dữ liệu của người khác, hãy **đổi sang các tên namespace lab riêng của bạn** ở tất cả lệnh và manifest.

### Bước 1 — Tạo namespace và workload

```bash
kubectl create namespace team-a
kubectl create namespace team-b

# Web server trong team-a
kubectl create deployment web --image=nginx:1.27-alpine -n team-a
kubectl expose deployment web --name=web --port=80 --target-port=80 -n team-a
kubectl rollout status deployment/web -n team-a --timeout=120s

# Pod client trong team-b
kubectl run probe --image=busybox:1.36 --restart=Never \
  -n team-b --command -- sleep 3600
kubectl wait --for=condition=Ready pod/probe -n team-b --timeout=120s
```

Theo mặc định của `kubectl create deployment`, Pod do Deployment tạo có label `app=web`; xác nhận điều đó:

```bash
kubectl get pods -n team-a --show-labels
kubectl get svc -n team-a -o wide
kubectl get pods -n team-b -o wide
```

### Bước 2 — Gọi Service từ namespace khác

```bash
kubectl exec -n team-b probe -- nslookup web.team-a.svc.cluster.local
kubectl exec -n team-b probe -- \
  wget -qO- -T 3 http://web.team-a.svc.cluster.local
```

Nếu DNS, CNI và chính sách mạng hiện tại cho phép, lệnh `wget` sẽ trả nội dung trang NGINX. **Pod ở team-b đang truy cập Service của team-a** dù chúng ở hai namespace khác nhau.

Nếu thất bại ngay từ bước này, đừng kết luận Kubernetes mặc định cô lập namespace. Kiểm tra các NetworkPolicy đã có, cấu hình firewall/CNI, DNS cluster domain, Pod readiness và EndpointSlice trước khi tiếp tục.

### Bước 3 — Bổ sung NetworkPolicy chặn ingress

Lưu ví dụ `deny-web-ingress` ở mục 5.1 vào `deny-web-ingress.yaml`; kiểm tra namespace là `team-a` và selector `app=web` trước khi áp dụng:

```bash
kubectl apply -f deny-web-ingress.yaml
kubectl get networkpolicy -n team-a
kubectl describe networkpolicy deny-web-ingress -n team-a

# Thử kết nối từ client ở team-b
kubectl exec -n team-b probe -- \
  wget -qO- -T 3 http://web.team-a.svc.cluster.local
```

Trên cluster có CNI thực thi NetworkPolicy, kết nối HTTP mới từ `team-b` tới các Pod `app=web` sẽ **không được cho phép** bởi policy chặn ingress này, trừ khi có **NetworkPolicy khác** đồng thời cho phép luồng đó. Với CNI không enforce NetworkPolicy, API vẫn có thể chấp nhận YAML nhưng kết nối vẫn thành công.

Chính vì vậy, **phải kiểm chứng kết quả bằng traffic thật**. Lệnh `kubectl get networkpolicy` chỉ chứng minh object tồn tại trong API.

### Bước 4 — Cho phép team-b truy cập có kiểm soát

Gắn nhãn vào namespace lab `team-b`:

```bash
kubectl label namespace team-b security.example.com/web-client=allowed
```

Lưu ví dụ `allow-web-from-approved-namespace` ở mục 5.2 vào `allow-web-from-approved-namespace.yaml` rồi áp dụng:

```bash
kubectl apply -f allow-web-from-approved-namespace.yaml
kubectl get networkpolicy -n team-a
kubectl exec -n team-b probe -- \
  wget -qO- -T 3 http://web.team-a.svc.cluster.local
```

Nếu chỉ có các policy minh họa và CNI enforce đúng, lưu lượng TCP/80 từ Pod ở namespace đã gắn nhãn được phép trở lại. Bài lab làm rõ ba trạng thái:

| Bước | Điều kiện | Kỳ vọng về HTTP từ team-b sang team-a |
| --- | --- | --- |
| Ban đầu | Chưa có policy chặn luồng | Cho phép nếu network stack bình thường và không có chính sách ngoài ví dụ |
| Chặn | Policy `deny-web-ingress` chọn `app=web` | Bị chặn nếu CNI enforce và không policy khác cho phép |
| Mở có chọn lọc | Thêm policy cho phép namespace mang nhãn được duyệt | Được phép trên TCP/80 với nguồn khớp selector |

### Bước 5 — Kiểm tra phạm vi RBAC (tùy chọn)

Sử dụng manifest `rbac-cross-ns.yaml` ở mục 4 để quan sát ServiceAccount `team-b/observer` được cấp quyền đọc Pod ở `team-a`. Việc này là **thao tác riêng** với việc kết nối HTTP: thành công của `kubectl auth can-i` chứng minh quyền **API**, còn kết quả `wget` phụ thuộc chính sách **network**.

### Bước 6 — Dọn lab

Nếu bạn đã tạo riêng hai namespace và chắc chắn không có dữ liệu/tài nguyên khác cần giữ:

```bash
kubectl delete namespace team-a team-b
```

**Cảnh báo tác động:** Xóa namespace có thể xóa tất cả Pod, Service, Secret, PVC và object namespaced khác trong đó; dữ liệu volume có thể chịu tác động tùy storage reclaim policy. Không chạy lệnh trên namespace đang dùng chung. Nếu cần giữ namespace, hãy xóa riêng các Deployment, Pod, Service, Role/RoleBinding và NetworkPolicy do bài lab tạo.

## 10. Tình huống thiết kế nhiều team/tenant

### 10.1. Team cùng tổ chức, mức tin cậy tương đương

Hai nhóm triển khai ứng dụng nội bộ có cùng quy trình bảo mật. Chia namespace thường hữu ích để tách tên tài nguyên, RBAC theo team, quotas, policy mạng và chi phí. Vẫn cần bảo vệ control plane, node, Secret, CI/CD và hành vi cập nhật policy.

### 10.2. Team dùng chung cluster nhưng dữ liệu nhạy cảm khác nhau

Ngoài các kiểm soát trên, cần chuẩn hóa Pod Security Admission, chặn ingress/egress theo mặc định thích hợp, chính sách xác thực dịch vụ, encryption, admission, phân quyền người sửa label namespace và audit. Cân nhắc node pools riêng, quy tắc scheduling và storage backend phù hợp; **nodeSelector/taint đơn lẻ không phải hàng rào bảo mật cứng** khi danh tính được quyền sửa Pod/Node hoặc kubelet/runtime bị xâm phạm.

### 10.3. Tenant không tin cậy nhau hoặc workload có nguy cơ cao

Nếu tenant có động cơ tấn công tenant khác, cần **threat model** theo các lớp host/kernel, kubelet, CNI/CSI, API server, operator, secrets và quyền quản trị. Namespace cùng các policy có thể chưa đủ, ngay cả khi cấu hình đúng. Nên đánh giá cluster riêng hoặc giải pháp cách ly hạ tầng mạnh hơn; lựa chọn cụ thể phụ thuộc quy định dữ liệu, mức rủi ro và khả năng vận hành.

| Tình huống | Phương án khởi đầu có thể cân nhắc | Điều kiện để chấp nhận |
| --- | --- | --- |
| Dev/test cùng nhóm tin cậy | Chia namespace | RBAC cơ bản, quota, quản lý kubeconfig và cleanup rõ ràng |
| Nhiều team production cùng tổ chức | Namespace + RBAC + CNI NetworkPolicy + Pod Security Admission + quotas | Thử enforcement, giám sát, audit, bảo mật node và dữ liệu |
| Dữ liệu nhạy cảm hoặc tenant đối kháng | Cân nhắc tách cluster hoặc hạ tầng cách ly mạnh | Đánh giá threat model, quyền quản trị, shared services và quy trình ứng cứu |

Không có lựa chọn nào tự động loại bỏ tất cả rủi ro. Yêu cầu bảo mật phải được kiểm chứng từ **khả năng thực thi chính sách thực tế**, không chỉ từ sự tồn tại của object Namespace.

## 11. Những ngộ nhận phổ biến và cách xác minh

| Nhận định sai | Thực tế | Kiểm tra đầu tiên |
| --- | --- | --- |
| “Tạo hai namespace thì Pod không gọi nhau được” | Mạng Pod có thể kết nối xuyên namespace nếu được CNI/chính sách cho phép | Thử DNS/HTTP qua Service ở namespace khác, xem NetworkPolicy |
| “Service chỉ được client cùng namespace gọi” | Service selector chọn backend cùng namespace; client có thể gọi Service từ namespace khác | `web.team-a.svc.cluster.local` và các luật ingress/egress |
| “User ở team-b không thể đọc Pod team-a” | Quyền phụ thuộc RBAC, có thể cấp liên namespace | `kubectl auth can-i`, RoleBinding và ClusterRoleBinding |
| “Quy định Quota là đã cách ly CPU giữa hai team” | Quota giới hạn admission; node, kernel và các tài nguyên vật lý vẫn có thể dùng chung | `kubectl describe resourcequota`, requests/limits, node usage |
| “Label namespace là hàng rào bảo mật tự động” | Nhãn chỉ có tác dụng khi chính sách/controller sử dụng nó | NetworkPolicy selector, quyền sửa nhãn, bài test traffic |
| “NetworkPolicy tồn tại tức là traffic đã bị chặn” | Cần CNI enforce và luật phù hợp; có thể có policy khác cho phép | Tài liệu CNI, kiểm thử luồng traffic từ Pod |
| “Secret nằm trong namespace nên tuyệt đối kín” | RBAC, workload permissions, operator và storage protection mới quyết định quyền truy cập | Quyền đọc Secret, Secret mounting, encryption/audit |
| “PSA restricted biến Pod thành VM an toàn” | PSA kiểm tra cấu hình Pod lúc admission, không thay thế runtime/node isolation | Nhãn PSA, thực tế admission, node/CRI hardening |
| “Namespace bị xóa thì không còn dữ liệu” | PVC/PV/backend có chính sách thu hồi khác nhau | Kiểm tra PVC, PV, StorageClass và reclaim policy |

### Quy trình kiểm tra cho một namespace đang vận hành

Ưu tiên các thao tác **chỉ đọc**, trước khi thay đổi bất kỳ chính sách nào:

```bash
kubectl get namespace team-a --show-labels
kubectl describe namespace team-a

kubectl get role,rolebinding -n team-a
kubectl get networkpolicy -n team-a
kubectl get resourcequota,limitrange -n team-a

kubectl get pods,deployments,services -n team-a -o wide
kubectl get endpointslices -n team-a
kubectl auth can-i list pods -n team-a
kubectl auth can-i list secrets -n team-a
```

Diễn giải kết quả theo đúng tầng: `get namespace` phản ánh metadata; `get roles` phản ánh các object cấp quyền nhưng chưa nói hết quyền từ ClusterRoleBinding; `get networkpolicy` phản ánh cấu hình API nhưng chưa chứng minh enforcement; `kubectl get pods` cho thấy trạng thái ứng dụng nhưng không đánh giá đầy đủ bảo mật host và storage.

## 12. Checklist khi thiết kế namespace cho workload mới

- [ ] Xác định tenant, người sở hữu namespace, dữ liệu, yêu cầu truy cập và mức độ tin cậy của workload.
- [ ] Xác định ai được `get/list/watch/create/update/delete` các resource; rà soát RoleBinding **và** ClusterRoleBinding.
- [ ] Dùng ServiceAccount riêng với quyền tối thiểu; hạn chế tự động mount token khi workload không cần Kubernetes API.
- [ ] Kiểm tra CNI có enforce NetworkPolicy; định nghĩa chính sách ingress/egress phù hợp và kiểm thử bằng lưu lượng thực tế.
- [ ] Đặt nhãn Pod Security Admission phù hợp, thử manifest với chế độ `warn`/`audit` trước khi tăng mức `enforce` trên workload đang hoạt động.
- [ ] Áp dụng requests/limits, ResourceQuota và LimitRange; giám sát khả năng cấp phát node cũng như mức sử dụng thực tế.
- [ ] Xem xét shared node, kubelet, CRI, CSI, controller, API server và etcd trong threat model.
- [ ] Kiểm soát người được đổi labels namespace, policy, taints/affinity và cấu hình bảo mật node.
- [ ] Phân quyền Secret, storage backend, encryption và backup/khôi phục dữ liệu theo yêu cầu.
- [ ] Quy định quy trình tạo/xóa namespace, vòng đời PVC và thủ tục ứng cứu khi có lộ quyền hoặc tác động liên tenant.

## Câu hỏi tự kiểm tra

1. Hai Pod tên `web` thuộc hai namespace có bị coi là trùng tên trong Kubernetes API không?
2. Một Service trong `team-a` có thể được client trong `team-b` gọi qua DNS không? Điều kiện nào chi phối?
3. Vì sao RoleBinding ở `team-a` có thể cấp quyền cho ServiceAccount thuộc `team-b`?
4. Nếu đã có policy chặn ingress, thêm policy cho phép một số nguồn sẽ thay đổi tập traffic ra sao?
5. `ResourceQuota` có bảo đảm Pod của hai namespace chạy trên hai node khác nhau không?
6. PSA `enforce=restricted` có tự động tạo firewall, mã hóa Secret và cô lập Linux kernel cho namespace không?
7. Khi nào nên cân nhắc tách cluster thay vì chỉ chia namespace?
8. Vì sao không thể kết luận “network đã an toàn” chỉ sau `kubectl get networkpolicy`?

**Gợi ý:** (1) không, tên được phân biệt theo namespace và loại tài nguyên; (2) có thể, tùy CNI, NetworkPolicy, firewall và trạng thái Service/Pod; (3) binding gắn quyền theo danh tính được chỉ định và phạm vi nơi đặt RoleBinding; (4) các policy hợp lệ cộng dồn các luồng được cho phép; (5) không; (6) không; (7) khi threat model hoặc yêu cầu cách ly đòi hỏi ranh giới hạ tầng mạnh hơn; (8) cần xác nhận CNI enforce và thử luồng traffic.

## Tổng kết

**Namespace Kubernetes tổ chức tài nguyên API theo phạm vi logic; nó không tự tạo một ranh giới cách ly bảo mật hoàn chỉnh.** Hai namespace có thể dùng chung API server, etcd, scheduler, node, runtime, CNI và storage backend. Pod có thể giao tiếp xuyên namespace, và một danh tính có thể được cấp quyền API vượt phạm vi namespace nơi nó được tạo.

Thiết kế an toàn cần phối hợp **RBAC**, **NetworkPolicy được CNI thực thi**, **Pod Security Admission**, **ResourceQuota/LimitRange**, quản lý Secret/storage, bảo vệ host và control plane. Với tenant có mức tin cậy thấp hoặc yêu cầu dữ liệu đặc biệt, cần đánh giá ranh giới cluster/hạ tầng dựa trên threat model. Kiểm chứng từng lớp bằng quyền API thực tế, điều kiện Pod, lưu lượng mạng và thử nghiệm phục hồi giúp vận hành workload đúng nguyên tắc trạng thái mong muốn và an toàn.
