# Áp dụng đặc quyền tối thiểu cho triển khai, quan sát và vận hành

Trong một cluster Kubernetes, nhiều nhóm cùng làm việc với workload: pipeline phát hành ứng dụng, kỹ sư theo dõi tình trạng dịch vụ, người trực vận hành xử lý sự cố và quản trị viên bảo trì node. Nếu tất cả dùng chung một tài khoản có quyền `cluster-admin`, một thao tác nhầm hoặc credential bị lộ có thể ảnh hưởng toàn bộ cluster.

Nguyên tắc **đặc quyền tối thiểu (least privilege)** yêu cầu mỗi danh tính chỉ nhận đúng quyền cần cho nhiệm vụ, trong đúng namespace và trong khoảng thời gian cần thiết. Quyền triển khai, quyền quan sát và quyền vận hành cần được phân tách; quyền đọc log không đồng nghĩa quyền chạy lệnh trong container, và quyền cập nhật Deployment không đồng nghĩa quyền quản trị node.

## 1. Danh tính và quyền trong Kubernetes

Kubernetes xác thực một request trước, sau đó quyết định danh tính đó có được phép thực hiện hành động trên tài nguyên hay không.

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Authentication | Xác định request đến từ ai | OIDC user, client certificate, ServiceAccount token |
| Authorization | Quyết định danh tính được phép làm gì | RBAC cho phép `get` Deployment trong namespace `commerce` |
| Admission control | Kiểm tra hoặc điều chỉnh object sau bước xác thực và phân quyền, trước khi lưu | Từ chối Pod chạy privileged hoặc mount host filesystem không được phép |
| Audit | Ghi lại ai đã gửi request nào và kết quả | Audit event cho thao tác `patch` Deployment hoặc đọc Secret |

Kubernetes không có API object `User` để quản lý tài khoản người dùng thông thường. Danh tính người dùng thường đến từ cơ chế xác thực được cấu hình ở API server, ví dụ OIDC hoặc chứng chỉ client. Nhóm (group) có thể được identity provider gửi trong thông tin xác thực. ServiceAccount là danh tính do Kubernetes quản lý, thường dành cho Pod hoặc automation.

**RBAC (Role-Based Access Control)** gắn quyền với user, group hoặc ServiceAccount thông qua RoleBinding hoặc ClusterRoleBinding. RBAC trả lời câu hỏi “ai được gọi API nào trên tài nguyên nào”; nó không tự giới hạn mọi trường trong Pod spec và cũng không thay thế NetworkPolicy hay chính sách admission.

## 2. Role, ClusterRole và binding

Kubernetes RBAC có bốn đối tượng chính:

| Đối tượng | Phạm vi và mục đích |
| --- | --- |
| `Role` | Định nghĩa quyền trên tài nguyên namespaced trong một namespace |
| `ClusterRole` | Định nghĩa quyền có thể áp dụng ở phạm vi cluster hoặc được tái sử dụng trong namespace qua RoleBinding |
| `RoleBinding` | Gắn Role hoặc ClusterRole cho subject trong một namespace; nếu tham chiếu ClusterRole, quyền vẫn chỉ áp dụng trong namespace của binding đối với tài nguyên namespaced |
| `ClusterRoleBinding` | Gắn ClusterRole cho subject trên phạm vi cluster theo các quyền được khai báo |

Một rule RBAC thường gồm:

- `apiGroups`: nhóm API, ví dụ `""` cho core API, `apps`, `batch`, `networking.k8s.io`.
- `resources`: loại tài nguyên, ví dụ `deployments`, `pods`, `secrets`, `pods/log`.
- `verbs`: hành động API, ví dụ `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`.
- `resourceNames`: giới hạn một số thao tác trên tài nguyên có tên cụ thể khi API và verb hỗ trợ.

Các verb không đồng nghĩa với lệnh CLI. Ví dụ, `kubectl get pods` thường cần `list`, còn xem một Pod cụ thể có thể cần `get`. Theo dõi thay đổi liên tục thường cần `watch`. Cập nhật object có thể dùng `patch` hoặc `update` tùy client.

### Phạm vi namespaced và cluster-scoped

Deployment, Pod, Service, Secret, ConfigMap, Job và RoleBinding là tài nguyên namespaced. Node, Namespace, PersistentVolume, StorageClass và ClusterRoleBinding là tài nguyên cluster-scoped.

RoleBinding trong namespace `commerce` không cấp quyền thao tác Node hoặc PersistentVolume. Muốn cấp quyền lên tài nguyên cluster-scoped phải dùng ClusterRoleBinding hoặc cơ chế phù hợp với API. Đây là một lý do nên dùng RoleBinding khi nhiệm vụ chỉ cần thao tác trong một namespace.

### Tránh wildcard và quyền quá rộng

Rule như `resources: ["*"]` và `verbs: ["*"]` rất khó kiểm soát. Khi API mới được cài hoặc tài nguyên mới xuất hiện, wildcard có thể tự mở rộng phạm vi quyền. Hãy liệt kê rõ nhóm API, resource và verb cần dùng.

Đặc biệt cẩn trọng với `secrets`, `pods/exec`, `pods/attach`, `pods/portforward`, `nodes/proxy`, `impersonate`, `bind` và `escalate`. Các quyền này có thể mở ra khả năng đọc bí mật, điều khiển tiến trình hoặc cấp quyền vượt khỏi nhiệm vụ ban đầu.

## 3. Tách ba nhóm nhiệm vụ

Một mô hình thực tế có thể chia danh tính theo ba mục tiêu:

| Vai trò | Nhiệm vụ | Quyền thường cần | Quyền nên tách riêng |
| --- | --- | --- | --- |
| Deployer | Tạo và cập nhật workload của ứng dụng | Đọc và cập nhật Deployment; đọc trạng thái ReplicaSet, Pod và Event để theo dõi rollout | Đọc Secret, exec vào Pod, sửa Node, cấp Role/RoleBinding |
| Observer | Theo dõi trạng thái, log, metric và sự kiện | `get/list/watch` trên workload, Pod, Service, Event; đọc `pods/log` nếu cần; đọc metric API | Sửa/xóa workload, đọc Secret, exec vào container |
| Operator | Thực hiện thao tác vận hành đã được phê duyệt | Chỉ các thao tác cụ thể như scale, restart rollout, eviction hoặc bảo trì node theo quy trình | `cluster-admin`, quyền đọc mọi Secret, quyền thay đổi RBAC tùy tiện |

Một người có thể đảm nhiệm nhiều vai trò, nhưng nên nhận quyền qua các nhóm hoặc danh tính riêng để thao tác nhạy cảm có thể được cấp tạm thời và audit. Ví dụ, kỹ sư trực có thể luôn có quyền quan sát nhưng chỉ nhận quyền node maintenance khi thực hiện cửa sổ bảo trì.

## 4. Ví dụ: quyền triển khai trong một namespace

Pipeline phát hành ứng dụng `orders` trong namespace `commerce` cần cập nhật Deployment và đọc trạng thái rollout. Nó không cần quyền sửa Node, đọc Secret hay quản trị RBAC.

Ví dụ Role và RoleBinding gắn với group do identity provider cung cấp:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-deployer
  namespace: commerce
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-deployer-binding
  namespace: commerce
subjects:
  - kind: Group
    name: platform-orders-deployers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-deployer
```

Tên group phải khớp chính xác claim group do API server nhận từ identity provider. Không tạo một group giả định rồi kỳ vọng Kubernetes tự đồng bộ người dùng.

Role này cho phép tạo hoặc sửa Deployment trong namespace. Quyền này có tác động đáng kể: người có thể sửa Pod template có thể thay image, command, volume mount hoặc ServiceAccount mà Pod sử dụng. Do đó, Role hẹp vẫn cần kết hợp namespace isolation, admission policy và quy trình review image/template. RBAC không thể tự giới hạn rằng deployer chỉ được đổi trường `image`.

Nếu pipeline chỉ cập nhật Deployment đã tồn tại, có thể bỏ `create`; nếu chỉ triển khai một số tên workload và API/client hỗ trợ `resourceNames` cho các thao tác đó, cân nhắc giới hạn theo tên. Lưu ý `resourceNames` không áp dụng được cho mọi thao tác tạo object và `list/watch` chỉ hoạt động với resourceNames khi request có field selector phù hợp.

## 5. Ví dụ: quyền quan sát mà không cho phép thay đổi

Observer cần xem Deployment, Pod, Service, Event và log để xác định tình trạng ứng dụng. Quyền đọc log là subresource `pods/log`, không cần quyền `pods/exec`.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-observer
  namespace: commerce
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "services", "events", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-observer-binding
  namespace: commerce
subjects:
  - kind: Group
    name: platform-orders-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-observer
```

Nếu observer cần `kubectl top pods`, cần thêm quyền đọc tài nguyên `pods` trong API group `metrics.k8s.io` (và metrics-server phải được cài, hoạt động). Nếu cần xem metric node, `nodes` trong API group `metrics.k8s.io` là tài nguyên cluster-scoped, nên cần ClusterRole cùng ClusterRoleBinding riêng; RoleBinding namespaced không cấp quyền đó. Quyền đọc metric node không đồng nghĩa quyền sửa Node trong core API group.

Log có thể chứa dữ liệu nhạy cảm như token, email, thông tin người dùng hoặc payload request. Vì vậy, quyền đọc `pods/log` cũng cần được xem là quyền truy cập dữ liệu, không phải quyền vô hại. Hãy kiểm soát việc log ứng dụng và giới hạn observer vào đúng namespace.

Không cấp `pods/exec` chỉ để người dùng “xem log”. Exec cho phép chạy lệnh bên trong container và có thể truy cập file, credential hoặc dữ liệu mà ứng dụng được phép đọc.

## 6. Quyền vận hành: scale, restart và bảo trì

“Vận hành” bao gồm nhiều hành động có mức rủi ro khác nhau. Nên tách từng thao tác thành quyền cụ thể thay vì cấp một role quản trị rộng.

| Thao tác | API/resource thường liên quan | Lưu ý |
| --- | --- | --- |
| Scale Deployment | `deployments/scale` trong API group `apps` | Có thể thay đổi tải, chi phí và số replica |
| Restart rollout | `patch` Deployment | Thường cập nhật annotation của Pod template để kích hoạt rollout |
| Xem rollout | `get/list/watch` Deployment và ReplicaSet | Không cần quyền sửa workload |
| Xóa Pod để xử lý sự cố | `delete` Pod | Controller có thể tạo Pod thay thế; cần hiểu tác động lên stateful workload |
| Drain node | Đọc Pod/PDB, gọi `pods/eviction`, cordon/uncordon qua Node | Cần quyền cluster-scoped và phải tôn trọng PodDisruptionBudget |
| Thay đổi RBAC | Tạo/sửa Role, RoleBinding hoặc ClusterRoleBinding | Chỉ nhóm quản trị danh tính được cấp |

### Tách quyền scale

Nếu người vận hành chỉ được phép scale một Deployment, có thể dùng quyền trên subresource `deployments/scale`. Ví dụ:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-scaler
  namespace: commerce
rules:
  - apiGroups: ["apps"]
    resources: ["deployments/scale"]
    verbs: ["get", "update", "patch"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["orders"]
    verbs: ["get"]
```

Subresource `scale` giúp giới hạn mục tiêu thao tác tốt hơn so với quyền patch toàn bộ Deployment, nhưng cần kiểm tra hành vi của client và phiên bản API. Nếu người dùng được phép patch toàn bộ Deployment, họ có thể thay đổi nhiều trường Pod template ngoài số replica.

### Bảo trì node là quyền cấp cluster

Node là tài nguyên cluster-scoped. Cordon/uncordon thường cập nhật trường scheduling của Node; drain cần liệt kê Pod trên node và gửi eviction request để tôn trọng PDB. Một ClusterRole dành cho node maintenance có thể cần `get/list/watch/patch` trên `nodes`, quyền đọc Pod/PDB và `create` trên `pods/eviction` theo quy trình cụ thể.

Không nên gộp quyền này vào Role của deployer hoặc observer. Drain node có thể gây gián đoạn nhiều workload, và quyền patch Node có thể ảnh hưởng toàn cluster. Quy trình bảo trì cần kiểm tra capacity còn lại, PDB, DaemonSet, Pod local storage và thời gian hoàn tất trước khi thực hiện.

## 7. ServiceAccount dành cho workload và automation

Pod có thể chạy dưới một ServiceAccount. Nếu không khai báo, Pod dùng ServiceAccount `default` của namespace. Nên tạo ServiceAccount riêng cho từng workload hoặc controller có nhu cầu API rõ ràng, thay vì dùng chung tài khoản mặc định.

Ví dụ tạo ServiceAccount cho ứng dụng không cần gọi Kubernetes API:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-runtime
  namespace: commerce
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: commerce
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      serviceAccountName: orders-runtime
      automountServiceAccountToken: false
      containers:
        - name: orders
          image: example.com/commerce/orders:1.0
```

Nếu workload cần gọi Kubernetes API, chỉ cấp Role/RoleBinding với đúng tài nguyên và verb. Dùng projected ServiceAccount token có thời hạn và audience phù hợp; kubelet quản lý việc làm mới token được project. Tránh tạo token dài hạn trong Secret hoặc chia sẻ token giữa nhiều ứng dụng.

Một pipeline bên ngoài cluster có thể dùng OIDC federation hoặc danh tính ngắn hạn do nền tảng cấp. Nếu pipeline chạy bên trong cluster, hãy dùng ServiceAccount riêng và giới hạn quyền theo namespace. Không nhúng kubeconfig admin hoặc ServiceAccount token vào image.

## 8. Rủi ro leo thang đặc quyền qua quyền triển khai

Quyền tạo Pod hoặc cập nhật Pod template có thể mạnh hơn vẻ bề ngoài. Người có quyền tạo workload trong namespace có thể cấu hình Pod để:

- Chạy dưới ServiceAccount khác có quyền cao hơn trong cùng namespace.
- Mount Secret mà Pod spec có thể tham chiếu.
- Dùng `hostPath`, host namespace hoặc container privileged nếu admission policy cho phép.
- Chạy image hoặc command tùy ý để đọc dữ liệu mà Pod được phép truy cập.
- Dùng quyền truy cập node hoặc workload khác thông qua cấu hình không an toàn.

Vì vậy, chỉ giới hạn quyền RBAC vào `deployments` vẫn chưa đủ nếu deployer có thể tùy ý tạo Pod template. Cần phối hợp các lớp bảo vệ:

1. **Namespace boundary:** tách môi trường và nhóm ứng dụng; không đặt workload có quyền cao trong namespace mà nhiều nhóm có thể tạo Pod.
2. **ServiceAccount riêng:** không gắn quyền quản trị cho ServiceAccount chạy ứng dụng; tắt automount token khi không cần API.
3. **Pod Security Admission:** dùng mức `restricted` hoặc mức phù hợp để chặn privileged, host namespace và cấu hình nguy hiểm.
4. **Admission policy:** dùng ValidatingAdmissionPolicy hoặc policy engine như Gatekeeper/Kyverno để giới hạn registry, image, ServiceAccount, volume, hostPath, capability và trường Pod spec theo chuẩn tổ chức.
5. **Secret isolation:** không đặt Secret nhạy cảm trong namespace mà deployer không đáng tin cậy có thể tạo Pod tùy ý; giới hạn quyền đọc Secret và bảo vệ node.
6. **Image governance:** dùng registry tin cậy, image digest hoặc quy trình ký/xác minh image; kiểm tra nguồn cung cấp phần mềm.

RBAC quyết định ai được tạo hoặc cập nhật object; admission policy kiểm tra nội dung object được phép chạy. Hai lớp bổ sung cho nhau.

## 9. Tách quyền theo namespace và môi trường

Namespace giúp tổ chức tài nguyên và áp dụng RoleBinding theo phạm vi. Một nhóm phát hành `commerce` không cần quyền cập nhật `payments` hoặc `production` nếu nhiệm vụ chỉ giới hạn trong môi trường staging.

Một mô hình phân tách có thể như sau:

| Namespace | Deployer | Observer | Operator |
| --- | --- | --- | --- |
| `commerce-dev` | Cập nhật workload dev | Đọc workload và log dev | Scale/restart theo quy trình dev |
| `commerce-staging` | Cập nhật workload staging | Đọc workload và log staging | Thao tác staging được phê duyệt |
| `commerce-prod` | Pipeline production riêng hoặc nhóm phát hành được phê duyệt | Đọc trạng thái/log theo quyền | Thao tác production cấp tạm thời |

Không nên bind cùng một group rộng vào mọi namespace nếu trách nhiệm khác nhau. Quyền production nên có quy trình phê duyệt, thời hạn và audit rõ ràng.

Namespace không phải ranh giới cô lập tuyệt đối. Người có quyền tạo Pod trong namespace có thể tiếp cận tài nguyên namespace đó qua Pod spec nếu không có admission control phù hợp. Các thành phần cluster-scoped, node và network cũng có thể tạo đường truy cập xuyên namespace.

## 10. Quyền đọc log, exec và dữ liệu nhạy cảm

Các thao tác có vẻ gần nhau nhưng mức tác động khác nhau:

| Quyền | Khả năng | Mức độ nhạy cảm |
| --- | --- | --- |
| `get/list/watch pods` | Xem metadata, trạng thái và một số trường Pod spec | Có thể lộ image, tên Secret tham chiếu, node, label và thông tin vận hành |
| `get pods/log` | Đọc log container | Có thể lộ dữ liệu người dùng, token hoặc payload nếu ứng dụng log sai cách |
| `create pods/exec` | Chạy lệnh trong container | Có thể đọc filesystem, process environment và credential mà container truy cập được |
| `create pods/portforward` | Tạo đường chuyển tiếp cổng tới Pod | Có thể truy cập endpoint nội bộ mà không đi qua điểm vào thông thường |
| `get/list/watch secrets` | Đọc dữ liệu Secret | Trực tiếp làm lộ credential, private key hoặc token |
| `patch nodes` | Thay đổi cấu hình Node | Có thể ảnh hưởng scheduling và trạng thái toàn cluster |

Chỉ cấp exec hoặc port-forward khi nhiệm vụ thực sự cần và có thể audit. Nếu cần debug, ưu tiên quy trình break-glass có thời hạn, lý do, người phê duyệt và ghi nhận session. Không cấp quyền đọc toàn bộ Secret chỉ để khắc phục một lỗi ứng dụng.

## 11. Kiểm tra quyền trước khi cấp

`kubectl auth can-i` giúp xác minh một danh tính có được phép thực hiện hành động cụ thể hay không. Ví dụ:

```bash
# Kiểm tra quyền cập nhật Deployment trong namespace
kubectl auth can-i patch deployments.apps -n commerce \
  --as=alice@example.com

# Kiểm tra quyền đọc Secret
kubectl auth can-i get secret/orders-db-credentials -n commerce \
  --as=system:serviceaccount:commerce:orders-runtime

# Kiểm tra quyền exec
kubectl auth can-i create pods/exec -n commerce \
  --as=alice@example.com

# Liệt kê quyền hiệu lực của danh tính đang dùng trong namespace
kubectl auth can-i --list -n commerce
```

Impersonation qua `--as` chỉ hoạt động khi người chạy có quyền impersonate danh tính đó. Không cấp quyền impersonate rộng cho người dùng thông thường vì nó có thể cho phép họ kiểm tra hoặc sử dụng quyền của người khác.

Sau khi thay đổi RoleBinding, kiểm tra cả quyền được phép và quyền phải bị từ chối. Ví dụ deployer có thể patch Deployment trong `commerce`, nhưng phải bị từ chối khi đọc Secret, exec vào Pod hoặc patch Node. Kiểm thử negative permission giúp phát hiện cấp quyền dư.

## 12. Audit, rà soát và quyền khẩn cấp

RBAC cần được rà soát thường xuyên vì quyền có thể tích lũy theo thời gian qua nhiều RoleBinding và group membership. Một quy trình quản trị nên có:

- **Inventory:** liệt kê Role, ClusterRole, RoleBinding, ClusterRoleBinding và ServiceAccount có quyền nhạy cảm.
- **Review định kỳ:** xác nhận người dùng, group và workload vẫn cần quyền đã cấp; gỡ binding không còn sử dụng.
- **Audit policy:** ghi nhận thao tác nhạy cảm như đọc Secret, exec, thay đổi RBAC, patch Node và thay đổi workload production.
- **Credential hygiene:** dùng token ngắn hạn, thu hồi credential cũ và không chia sẻ kubeconfig.
- **Break-glass:** tài khoản khẩn cấp được bảo vệ riêng, chỉ dùng khi cần, có phê duyệt và hậu kiểm.
- **Separation of duties:** người phê duyệt quyền không nhất thiết là người tự cấp quyền cho chính mình; pipeline build không mặc nhiên có quyền production.

Audit log nên đủ thông tin để truy vết user/group, verb, resource, namespace, thời điểm và kết quả. Tránh ghi dữ liệu Secret hoặc payload nhạy cảm vào log. Bảo vệ log audit khỏi bị sửa hoặc xóa bởi chính danh tính đang được giám sát.

## 13. Chẩn đoán lỗi RBAC

Khi API trả `Forbidden`, hãy kiểm tra danh tính thực tế, namespace, API group, resource, subresource và verb. Một Role đúng nhưng RoleBinding sai namespace hoặc subject không khớp cũng không cấp quyền như mong đợi.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Pipeline không patch được Deployment | Thiếu verb `patch`, sai API group hoặc RoleBinding không khớp group | `kubectl auth can-i patch deployments.apps -n commerce --as=<identity>` |
| Observer xem Pod được nhưng không đọc log | Thiếu quyền trên subresource `pods/log` | Kiểm tra rule `resources: ["pods/log"]`, verb `get` |
| Người dùng xem log được nhưng exec bị từ chối | Không có quyền `create` trên `pods/exec` | Đây có thể là hành vi mong muốn của observer; chỉ cấp khi có nhu cầu vận hành |
| ServiceAccount không đọc được một Secret | Sai namespace, RoleBinding hoặc resourceName; thiếu `get` | Kiểm tra ServiceAccount subject và `kubectl auth can-i` |
| RoleBinding tham chiếu ClusterRole nhưng vẫn không sửa Node được | RoleBinding chỉ giới hạn quyền namespaced; Node là cluster-scoped | Dùng quy trình ClusterRole/ClusterRoleBinding riêng nếu thực sự cần |
| Pod được tạo nhưng chạy với ServiceAccount không mong muốn | Deployer có thể sửa Pod template hoặc admission chưa giới hạn | Kiểm tra `serviceAccountName`, RoleBinding và admission policy |
| Người dùng có quyền vượt dự kiến | Group membership rộng, wildcard, binding thừa hoặc ClusterRoleBinding | Kiểm kê binding, group claim và `kubectl auth can-i --list` |

Các lệnh rà soát:

```bash
kubectl get roles,rolebindings -n commerce
kubectl get clusterroles,clusterrolebindings
kubectl describe role orders-deployer -n commerce
kubectl describe rolebinding orders-deployer-binding -n commerce
kubectl auth can-i --list -n commerce
```

Khi rà soát, kiểm tra cả quyền kế thừa từ ClusterRoleBinding và group claim do identity provider cấp. Chỉ đọc Role trong namespace là chưa đủ để biết toàn bộ quyền hiệu lực của một người dùng.

## 14. Những nhầm lẫn thường gặp

- **RoleBinding tham chiếu ClusterRole sẽ cấp quyền toàn cluster:** không đúng. RoleBinding áp dụng quyền namespaced trong namespace của binding đối với tài nguyên namespaced.
- **Observer chỉ cần `get pods` là đọc được log:** không đúng. Log là subresource `pods/log` và cần quyền tương ứng.
- **Đọc log và exec là cùng một quyền:** không đúng. Exec cho phép chạy lệnh bên trong container và có mức rủi ro cao hơn.
- **Deployer chỉ có quyền patch Deployment nên không thể làm việc khác:** không đúng. Họ có thể thay Pod template, ServiceAccount, volume hoặc image nếu admission policy không giới hạn.
- **Namespace tự động là ranh giới bảo mật:** không đúng. Pod có thể truy cập tài nguyên trong namespace theo quyền và cấu hình được phép; node và quyền cluster-scoped vẫn cần bảo vệ.
- **ServiceAccount mặc định phù hợp cho mọi Pod:** không đúng. Nên dùng danh tính riêng và tắt token mount nếu workload không cần API.
- **Có thể dùng wildcard để đơn giản hóa RBAC:** không an toàn vì quyền có thể mở rộng khi API mới xuất hiện.
- **Cấp `cluster-admin` tạm thời là cách nhanh và vô hại:** không đúng. Quyền này có thể thay đổi mọi tài nguyên và đọc dữ liệu nhạy cảm trên cluster.
- **RBAC thay thế admission policy:** không đúng. RBAC quyết định ai được gửi request; admission kiểm tra nội dung object được phép lưu và chạy.

## Tự kiểm tra

**Tình huống 1:** Một pipeline chỉ triển khai ứng dụng `orders` trong namespace `commerce`. Những quyền nào nên có để cập nhật Deployment và theo dõi rollout? Những quyền nào không cần cấp?

**Tình huống 2:** Một kỹ sư cần xem trạng thái Pod và đọc log để điều tra lỗi, nhưng không được chạy lệnh trong container. Hãy xác định resource, subresource và verb phù hợp.

**Tình huống 3:** Deployer có quyền patch Deployment. Vì sao quyền này vẫn có thể dẫn tới truy cập Secret hoặc ServiceAccount có quyền cao hơn? Những lớp bảo vệ bổ sung nào cần áp dụng?

**Tình huống 4:** Một operator cần drain node. Vì sao không nên cấp quyền này bằng Role namespaced và những phạm vi tài nguyên nào cần xem xét?

**Tình huống 5:** `kubectl auth can-i get secrets -n commerce` trả về `yes`. Điều đó có ý nghĩa gì và vì sao cần kiểm tra thêm quyền theo resource name, group membership và binding?

Gợi ý trả lời:

1. Cấp `get/list/watch/create/update/patch` trên Deployment nếu pipeline cần tạo và cập nhật; quyền đọc ReplicaSet, Pod và Event để theo dõi rollout. Không cấp đọc Secret, exec, sửa Node, thay đổi RBAC hoặc cluster-admin nếu không có yêu cầu riêng.
2. Cấp `get/list/watch` trên Pod và workload cần quan sát; cấp `get` trên `pods/log`. Không cấp `create` trên `pods/exec`, `pods/attach` hoặc `pods/portforward`.
3. Patch Pod template có thể đổi ServiceAccount, mount Secret hoặc cấu hình container tùy ý. Cần tách namespace, ServiceAccount runtime quyền thấp, Pod Security Admission, admission policy giới hạn image/volume/serviceAccount và kiểm soát Secret.
4. Node là tài nguyên cluster-scoped. Drain thường cần đọc Node/Pod/PDB, cập nhật Node để cordon và gọi `pods/eviction`; quyền này có ảnh hưởng nhiều namespace nên phải dùng ClusterRole hẹp, quy trình phê duyệt và audit.
5. Danh tính hiện tại có quyền đọc Secret trong namespace theo authorization evaluation. Cần xác định quyền đến từ RoleBinding hay ClusterRoleBinding, group nào được gán và có thể giới hạn bằng resourceNames/namespace ra sao. Nếu workload không cần đọc Secret, nên loại quyền đó.

Đặc quyền tối thiểu là cách phân chia quyền theo nhiệm vụ và phạm vi cụ thể. Deployer thay đổi workload, observer đọc trạng thái và log, operator thực hiện thao tác vận hành được phê duyệt; ServiceAccount dành riêng cho workload. RBAC cần đi cùng admission policy, namespace boundary, audit và rà soát định kỳ để quyền cấp cho một nhóm không trở thành đường truy cập vượt phạm vi.
