# Cấp quyền theo hành động, loại tài nguyên và phạm vi quản lý

## Vì sao cần mô hình cấp quyền rõ ràng?

Trong một Kubernetes cluster, nhiều nhóm và thành phần cùng thao tác với API: quản trị viên quản lý node, pipeline triển khai workload, controller theo dõi tài nguyên, ứng dụng đọc cấu hình và nhân viên vận hành xem log. Nếu mọi identity đều có quyền rộng, một lỗi cấu hình hoặc credential bị lộ có thể ảnh hưởng tới toàn cluster. Nếu quyền quá hẹp hoặc cấp sai phạm vi, pipeline và workload lại không thực hiện được nhiệm vụ.

Kubernetes dùng Role-Based Access Control (RBAC) để quyết định một identity được thực hiện hành động nào trên loại tài nguyên nào và trong phạm vi nào. Một rule RBAC thường kết hợp:

- **Subject:** người dùng, nhóm hoặc ServiceAccount nhận quyền.
- **Verb:** hành động được phép như get, list, watch, create, update, patch hoặc delete.
- **API group và resource:** loại đối tượng mà hành động áp dụng, ví dụ deployments trong API group apps.
- **Scope:** namespace cụ thể hoặc toàn cluster, được xác định bởi loại binding.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, RBAC là nền tảng để cấp quyền tối thiểu cho pipeline, workload và người vận hành. Mục tiêu là mô tả chính xác công việc cần làm, giới hạn quyền theo tài nguyên và phạm vi, sau đó kiểm chứng bằng API authorization trước khi triển khai.

## 1. Authentication, authorization và admission là ba bước khác nhau

Khi một client gửi request tới Kubernetes API server, cần phân biệt ba câu hỏi:

| Cơ chế | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Client là ai? | Xác minh certificate, bearer token hoặc identity từ nhà cung cấp |
| Authorization | Identity đó được phép làm hành động này không? | ServiceAccount có quyền patch Deployment trong namespace store không? |
| Admission control | Request đã được xác thực và cấp quyền có đáp ứng policy để được chấp nhận không? | Pod có vi phạm Pod Security hoặc ResourceQuota không? |

RBAC là một cơ chế authorization. Nó không xác thực mật khẩu, không cấp token và không thay thế admission policy. Một request có thể xác thực thành công nhưng bị từ chối vì thiếu RBAC; cũng có thể vượt qua RBAC nhưng bị admission webhook hoặc policy từ chối.

Luồng khái quát:

~~~mermaid
flowchart TD
    C[Client gửi request] --> A[Authentication: xác định identity]
    A --> B{Identity hợp lệ?}
    B -- Không --> X[401 Unauthorized]
    B -- Có --> R[Authorization: RBAC và authorizer]
    R --> D{Được phép?}
    D -- Không --> F[403 Forbidden]
    D -- Có --> M[Admission control]
    M --> Q{Policy chấp nhận?}
    Q -- Không --> N[Request bị từ chối]
    Q -- Có --> P[API server xử lý và lưu thay đổi]
~~~

Khi chẩn đoán lỗi, cần đọc mã lỗi và message. 401 thường chỉ ra vấn đề xác thực; 403 thường cho biết identity đã được nhận diện nhưng không có quyền hoặc bị authorization policy từ chối. Admission rejection có thể trả thông tin chi tiết về policy, quota hoặc webhook.

## 2. Subject: cấp quyền cho đúng identity

RBAC gắn quyền với subject. Kubernetes hỗ trợ ba loại subject chính:

| Subject kind | Ý nghĩa | Ví dụ |
|---|---|---|
| User | Một người dùng hoặc identity người dùng do authenticator cung cấp | dev-thao hoặc identity từ OIDC |
| Group | Nhóm người dùng do authenticator cung cấp | platform-operators |
| ServiceAccount | Identity dành cho tiến trình chạy trong cluster | system:serviceaccount:store:catalog |

Kubernetes không có đối tượng User hoặc Group namespaced tương tự ServiceAccount. Danh tính user/group thường được cung cấp từ certificate, OIDC hoặc hệ thống authentication tích hợp. RBAC chỉ sử dụng tên và group mà authenticator đưa vào request.

ServiceAccount là đối tượng Kubernetes namespaced. Mỗi Pod có thể khai báo serviceAccountName để chạy dưới identity tương ứng. Nếu không chỉ định, Pod thường dùng ServiceAccount default của namespace. Không nên mặc định dùng default cho mọi ứng dụng nếu cần tách quyền theo workload.

Ví dụ tạo ServiceAccount riêng:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: store
automountServiceAccountToken: false
~~~

Đặt automountServiceAccountToken thành false khi ứng dụng không cần gọi Kubernetes API. Nếu workload cần xác thực với API server hoặc hệ thống bên ngoài thông qua workload identity, hãy cấu hình cơ chế token/identity phù hợp thay vì tắt một cách máy móc.

Trong các cluster Kubernetes hiện đại, token ServiceAccount thường được cấp theo dạng projected token ngắn hạn và có thể được kubelet làm mới. Token là credential: người có token có thể thực hiện những hành động được RBAC cho phép. Không đưa token vào Git, image, log hoặc chia sẻ giữa nhiều workload không liên quan.

## 3. Verb: xác định hành động được phép

Verb mô tả hành động mà subject được thực hiện trên resource. Các verb phổ biến:

| Verb | Ý nghĩa | Ví dụ vận hành |
|---|---|---|
| get | Đọc một đối tượng cụ thể | Xem chi tiết một Deployment |
| list | Liệt kê các đối tượng | Liệt kê Pod trong namespace |
| watch | Theo dõi thay đổi liên tục | Controller quan sát Pod thay đổi |
| create | Tạo đối tượng mới | Tạo Job hoặc ConfigMap |
| update | Ghi đè/cập nhật đối tượng qua thao tác update | Cập nhật toàn bộ object |
| patch | Cập nhật một phần object | Thay image hoặc annotation của Deployment |
| delete | Xóa một đối tượng | Xóa một Pod |
| deletecollection | Xóa một tập đối tượng nếu API/resource hỗ trợ | Xóa nhiều đối tượng theo collection |

Không phải mọi API resource đều hỗ trợ mọi verb. Cần cấp đúng hành động mà công cụ hoặc controller thực sự sử dụng. Ví dụ, pipeline chỉ thay image Deployment có thể cần get và patch deployments, cùng quyền theo dõi rollout; nó không nhất thiết cần quyền delete mọi Pod hoặc tạo Secret.

### Quyền đọc cũng có thể làm lộ dữ liệu

get, list và watch đều là quyền đọc. Đối với Secret, cấp list hoặc watch có thể làm lộ nhiều bí mật trong namespace, không chỉ một giá trị mà ứng dụng cần. Cần giới hạn phạm vi bằng resourceNames khi phù hợp và tránh cấp list/watch Secret nếu workload không cần.

Quyền get/list/watch trên Pod cũng có thể tiết lộ thông tin nhạy cảm như biến môi trường trong Pod spec, image, volume mount, tên Secret được tham chiếu và topology ứng dụng. Quyền đọc không phải lúc nào cũng vô hại.

### Một số verb đặc biệt

RBAC còn có thể kiểm soát những hành động đặc biệt như bind, escalate và impersonate:

- **bind:** cho phép tạo RoleBinding hoặc ClusterRoleBinding gắn role mà identity không có quyền cấp phát thông thường.
- **escalate:** cho phép tạo hoặc sửa Role/ClusterRole có quyền vượt quá quyền hiện tại của identity.
- **impersonate:** cho phép gửi request dưới danh tính user, group hoặc ServiceAccount khác.

Các quyền này có thể dẫn tới nâng quyền. Chỉ cấp cho nhóm quản trị đáng tin cậy và kiểm tra kỹ phạm vi resource/name tương ứng.

## 4. API group và resource: quyền áp dụng lên loại đối tượng nào?

Mỗi Kubernetes API resource thuộc một API group/version. Trong RBAC, apiGroups khai báo API group; resources khai báo tên resource. Phiên bản API thường không được ghi trong trường apiGroups của rule.

Một số ví dụ:

| Đối tượng | apiGroups | resources |
|---|---|---|
| Pod, Service, Secret, ConfigMap | chuỗi rỗng: core API group | pods, services, secrets, configmaps |
| Deployment, ReplicaSet, StatefulSet, DaemonSet | apps | deployments, replicasets, statefulsets, daemonsets |
| Job, CronJob | batch | jobs, cronjobs |
| Role, RoleBinding | rbac.authorization.k8s.io | roles, rolebindings |
| Ingress | networking.k8s.io | ingresses |
| PersistentVolumeClaim | chuỗi rỗng | persistentvolumeclaims |
| PersistentVolume, StorageClass | storage.k8s.io | persistentvolumes, storageclasses |

Core API group được biểu diễn bằng chuỗi rỗng, không phải chữ core. Ví dụ, quyền đọc Pod dùng apiGroups: [""], resources: ["pods"].

Tên resource thường dùng dạng số nhiều, chữ thường. Không dùng tên kind như Pod hoặc Deployment trong trường resources.

## 5. Subresource: giới hạn quyền ở thao tác chuyên biệt

Một số resource có subresource để tách quyền truy cập vào một phần chức năng. Trong RBAC, subresource được viết bằng dấu gạch chéo sau tên resource.

| Resource/subresource | Mục đích |
|---|---|
| pods/log | Đọc log của container trong Pod |
| pods/exec | Mở phiên thực thi lệnh trong container |
| pods/attach | Gắn phiên tương tác vào tiến trình container |
| pods/portforward | Chuyển tiếp cổng tới Pod |
| deployments/scale | Đọc hoặc thay đổi subresource scale của Deployment |
| deployments/status | Truy cập phần trạng thái Deployment theo API cho phép |
| pods/status | Truy cập phần trạng thái Pod |

Ví dụ, quyền get pods không tự động có nghĩa là được đọc log qua pods/log hoặc mở shell qua pods/exec. Nếu nhân viên hỗ trợ chỉ cần xem log, có thể cấp get trên pods và get trên pods/log theo nhu cầu; không cấp pods/exec nếu không cần vào container.

Quyền exec đặc biệt nhạy cảm vì người dùng có thể chạy lệnh bên trong container, đọc file được mount và truy cập credential mà ứng dụng sử dụng. Cần coi pods/exec, pods/attach và port-forward là quyền vận hành có tác động lớn.

## 6. Role và ClusterRole: mô tả tập quyền

Role và ClusterRole chứa các rule RBAC. Chúng mô tả quyền nhưng không tự cấp quyền cho ai; cần binding để gắn role với subject.

### Role: quyền trong một namespace

Role là đối tượng namespaced. Các rule trong Role áp dụng cho resource namespaced trong namespace chứa Role đó. Ví dụ:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-observer
  namespace: store
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Role này cho phép đọc Deployment, ReplicaSet, Pod và log trong namespace store. Nó không cho phép tạo, sửa hoặc xóa workload.

### ClusterRole: tập quyền có thể dùng ở phạm vi cluster hoặc namespace

ClusterRole là đối tượng cấp cluster, không thuộc namespace. Nó có thể mô tả quyền trên:

- Resource namespaced ở một hoặc nhiều namespace khi được gắn bằng RoleBinding.
- Resource namespaced trên toàn cluster khi được gắn bằng ClusterRoleBinding.
- Resource cluster-scoped như nodes, persistentvolumes hoặc namespaces khi được gắn bằng ClusterRoleBinding.
- Non-resource URL của API server như /healthz hoặc /metrics theo cấu hình và nhu cầu.

ClusterRole thuận tiện để tái sử dụng cùng một tập quyền cho nhiều namespace. Tuy nhiên, việc tạo ClusterRole không tự làm quyền có hiệu lực toàn cluster; phạm vi thực tế phụ thuộc loại binding.

### Non-resource URL

Một số endpoint của API server không phải Kubernetes resource, ví dụ /healthz hoặc /version. Rule cho non-resource URL dùng trường nonResourceURLs và các verb HTTP tương ứng như get. Loại rule này thường chỉ được đặt trong ClusterRole và chỉ có hiệu lực qua ClusterRoleBinding theo quy tắc API.

## 7. RoleBinding và ClusterRoleBinding: xác định phạm vi quyền

Binding liên kết subject với Role hoặc ClusterRole:

| Binding | Role được tham chiếu | Phạm vi quyền |
|---|---|---|
| RoleBinding | Role trong cùng namespace | Resource namespaced trong namespace của binding |
| RoleBinding | ClusterRole | Các quyền namespaced trong namespace của binding |
| ClusterRoleBinding | ClusterRole | Quyền của ClusterRole trên toàn cluster; bao gồm resource cluster-scoped được khai báo |

Một RoleBinding có thể tham chiếu ClusterRole để tái sử dụng rule mà vẫn giới hạn quyền trong namespace của binding. Ví dụ, cùng ClusterRole viewer có thể được gắn vào các nhóm khác nhau ở namespace dev và staging mà không cấp quyền tương ứng ở namespace production.

RoleBinding không biến quyền trên resource cluster-scoped thành quyền chỉ trong namespace. Nếu cần đọc nodes hoặc persistentvolumes, thông thường phải dùng ClusterRoleBinding với ClusterRole có rule tương ứng.

### Ví dụ RoleBinding cho ServiceAccount

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-observer-binding
  namespace: store
subjects:
  - kind: ServiceAccount
    name: catalog-reader
    namespace: store
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-observer
~~~

Binding này gắn Role catalog-observer cho ServiceAccount catalog-reader trong namespace store. RoleBinding có thể tham chiếu một Role trong cùng namespace hoặc một ClusterRole. roleRef là bất biến sau khi tạo; muốn đổi role được tham chiếu, cần xóa và tạo lại binding theo quy trình kiểm soát.

### Ví dụ ClusterRoleBinding

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: platform-readonly-binding
subjects:
  - kind: Group
    name: platform-readonly
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: view
~~~

Ví dụ dùng ClusterRole view có sẵn để cấp quyền đọc trên phạm vi cluster cho nhóm platform-readonly. Cần kiểm tra nội dung role có sẵn của cluster và chính sách tổ chức trước khi dùng. Các role dựng sẵn như view, edit và admin có phạm vi quyền khác nhau; không nên giả định tên role mô tả đầy đủ mọi quyền.

## 8. Giới hạn quyền bằng resourceNames

Trường resourceNames có thể giới hạn rule vào một hoặc nhiều tên đối tượng cụ thể đối với những verb hỗ trợ. Ví dụ, một workload chỉ cần đọc ConfigMap catalog-settings:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-catalog-settings
  namespace: store
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["catalog-settings"]
    verbs: ["get"]
~~~

Rule này chỉ cho phép get ConfigMap có tên catalog-settings trong namespace store. resourceNames không phải cơ chế lọc theo label và không thay thế namespace scope.

Có giới hạn quan trọng: quyền create không thể được giới hạn theo resourceNames theo cách tương tự vì tên đối tượng nằm trong request body và authorization không thể dùng rule đó để giới hạn tên tạo mới. Với list/watch, việc dùng resourceNames thường đòi hỏi client gửi field selector metadata.name tương ứng; nếu client không gửi selector phù hợp, request có thể bị từ chối. Cần kiểm thử hành vi của công cụ thực tế.

## 9. Thiết kế quyền theo công việc thực tế

Trước khi viết Role, hãy mô tả công việc bằng các câu hỏi:

1. Identity nào thực hiện thao tác: người vận hành, pipeline hay ServiceAccount?
2. Identity cần hành động nào: đọc, tạo, cập nhật, scale, xóa hay xem log?
3. Hành động áp dụng lên resource nào và subresource nào?
4. Resource nằm trong namespace nào hay có phạm vi cluster?
5. Có thể giới hạn bằng resourceNames không?
6. Quyền cần trong bao lâu và ai chịu trách nhiệm thu hồi?

Ví dụ các nhu cầu thường gặp:

| Vai trò | Quyền tối thiểu thường cần | Phạm vi cần cân nhắc |
|---|---|---|
| Người xem trạng thái ứng dụng | get/list/watch deployments, replicasets, pods và services | Namespace ứng dụng |
| Người hỗ trợ xem log | get pods và get pods/log | Namespace được phân công |
| Pipeline cập nhật image | get và patch deployments; đọc trạng thái rollout nếu công cụ cần | Namespace triển khai |
| Autoscaler hoặc controller | Quyền trên resource và subresource mà controller quản lý | Theo tài liệu của controller, tránh cấp rộng tùy tiện |
| Workload đọc cấu hình | Thường không cần API RBAC nếu ConfigMap/Secret được mount hoặc inject qua Pod spec | Chỉ cấp quyền API khi ứng dụng thực sự đọc API |
| Quản trị node | Quyền trên nodes và resource cluster-scoped liên quan | Cluster; chỉ nhóm quản trị chuyên trách |

Không nên sao chép quyền của một controller hoặc công cụ sang mọi workload. Mỗi thành phần có thể cần tập API khác nhau. Hãy dựa vào thao tác thực tế, tài liệu của phiên bản đang triển khai và audit log nếu có.

## 10. Ví dụ đầy đủ: pipeline chỉ cập nhật Deployment

Giả sử pipeline cần cập nhật image của Deployment catalog trong namespace store và theo dõi rollout. Pipeline không cần tạo Secret, xóa Pod hoặc quản trị node.

Tạo ServiceAccount và Role:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-deployer
  namespace: store
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-deployer
  namespace: store
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "watch", "patch"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-deployer
  namespace: store
subjects:
  - kind: ServiceAccount
    name: catalog-deployer
    namespace: store
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-deployer
~~~

Role này cho phép đọc và patch Deployment, đồng thời đọc ReplicaSet và Pod để theo dõi rollout. Tùy cách pipeline triển khai và phiên bản kubectl, có thể cần thêm quyền đọc resource khác; cần kiểm tra bằng lệnh authorization và log request. Nếu pipeline dùng lệnh rollout status, các quyền get/list/watch phù hợp với resource mà client truy vấn phải được cấp.

Nếu pipeline chỉ cập nhật một Deployment có tên cố định, có thể giới hạn patch/get Deployment bằng resourceNames. Tuy nhiên, các lệnh list/watch hoặc công cụ rollout có thể cần cách truy vấn khác; phải kiểm thử kỹ trước khi áp dụng giới hạn tên.

ServiceAccount trên minh họa identity trong cluster. Với pipeline chạy bên ngoài cluster, nên dùng cơ chế xác thực ngắn hạn hoặc tích hợp workload identity phù hợp, thay vì lưu token dài hạn trong biến CI hoặc repository. Trường automountServiceAccountToken chỉ áp dụng cho Pod dùng ServiceAccount; nó không tự cấu hình credential cho pipeline bên ngoài.

## 11. Kiểm chứng quyền trước khi triển khai

Không nên chỉ đọc YAML rồi kết luận quyền đã đúng. Hãy dùng API authorization để kiểm tra identity thực tế:

~~~bash
# Kiểm tra một ServiceAccount có được patch Deployment không
kubectl auth can-i patch deployments.apps -n store --as=system:serviceaccount:store:catalog-deployer

# Kiểm tra có được xóa Pod không
kubectl auth can-i delete pods -n store --as=system:serviceaccount:store:catalog-deployer

# Kiểm tra có được đọc Secret không
kubectl auth can-i get secrets -n store --as=system:serviceaccount:store:catalog-deployer

# Liệt kê các quyền của identity trong context hiện tại
kubectl auth can-i --list -n store --as=system:serviceaccount:store:catalog-deployer
~~~

Theo Role ví dụ, lệnh patch Deployment dự kiến trả yes; delete Pod và get Secret dự kiến trả no. Lệnh --as sử dụng impersonation, vì vậy người chạy cần có quyền impersonate subject tương ứng. Nếu bị từ chối impersonation, điều đó chưa chứng minh ServiceAccount đích thiếu quyền; cần phân biệt quyền của người kiểm tra và quyền của identity được kiểm tra.

Có thể xem Role và binding:

~~~bash
kubectl get roles,rolebindings -n store
kubectl describe role catalog-deployer -n store
kubectl describe rolebinding catalog-deployer -n store
kubectl get clusterroles,clusterrolebindings
~~~

Sau khi cấp quyền, nên thử đúng thao tác trong môi trường kiểm thử bằng identity mà workload/pipeline sẽ sử dụng. Authorization review cần bao gồm cả các quyền gián tiếp, như tạo Pod có thể mount Secret hoặc quyền exec vào container.

## 12. RBAC là additive: không có rule deny

Kubernetes RBAC cấp quyền theo các rule cho phép. Các rule từ nhiều RoleBinding và ClusterRoleBinding được cộng lại. RBAC không có rule deny để một RoleBinding từ chối quyền đã được cấp bởi binding khác.

Ví dụ, nếu ServiceAccount được gắn một Role chỉ đọc Pod và đồng thời được gắn ClusterRoleBinding cấp quyền edit toàn cluster, Role chỉ đọc không làm giảm quyền edit. Tổng quyền hiệu lực là hợp của tất cả rule cho phép.

Khi cần giảm quyền:

- Tìm tất cả RoleBinding và ClusterRoleBinding áp dụng cho identity hoặc group.
- Loại bỏ binding rộng hoặc không còn cần thiết.
- Kiểm tra group do authenticator cấp, vì user có thể nhận quyền qua nhiều group.
- Kiểm tra quyền được thừa hưởng qua ServiceAccount hoặc identity liên kết.
- Kiểm tra lại bằng kubectl auth can-i sau khi thay đổi.

Đừng tạo một Role hạn chế rồi cho rằng nó có thể ghi đè quyền rộng từ một binding khác.

## 13. Những quyền có rủi ro nâng quyền cao

Một số quyền có thể dẫn tới truy cập vượt quá phạm vi công việc ban đầu:

| Quyền | Rủi ro |
|---|---|
| create pods hoặc deployments | Có thể tạo workload mount Secret hoặc dùng ServiceAccount có quyền cao trong namespace |
| update/patch pods hoặc workload | Có thể thay image, command, volume, ServiceAccount hoặc cấu hình để thực thi hành vi ngoài dự kiến |
| get/list/watch secrets | Đọc nội dung bí mật trong namespace |
| create/update secrets | Đưa credential mới vào cluster hoặc thay đổi thông tin xác thực |
| pods/exec | Chạy lệnh bên trong container, đọc file và truy cập tài nguyên mà container nhìn thấy |
| create rolebindings hoặc clusterrolebindings | Có thể gắn quyền có sẵn cho identity khác |
| bind hoặc escalate | Có thể cấp role vượt quyền hiện tại hoặc tạo role có quyền cao |
| impersonate users/groups/serviceaccounts | Gửi request dưới identity khác |
| quyền trên nodes, CSR hoặc certificate-related resources | Có thể ảnh hưởng node identity hoặc ranh giới bảo mật cluster tùy quyền cụ thể |

Đặc biệt, quyền tạo Pod trong namespace có thể gián tiếp cho phép truy cập Secret mà Pod được phép tham chiếu. Vì vậy, không thể đánh giá rủi ro chỉ bằng việc một identity có quyền get secrets hay không.

## 14. Namespace scope và ranh giới quản trị

RoleBinding là cách phổ biến để cấp quyền cho một nhóm trong một namespace. Điều này hỗ trợ phân chia trách nhiệm theo team hoặc ứng dụng. Tuy nhiên, namespace không phải ranh giới bảo mật hoàn chỉnh nếu cùng identity có quyền cluster-wide hoặc quyền tạo workload với đặc quyền cao.

Một số nguyên tắc:

- Tách namespace theo ứng dụng, môi trường hoặc miền quản trị khi phù hợp.
- Cấp RoleBinding tại namespace cần thao tác thay vì ClusterRoleBinding nếu không cần quyền toàn cluster.
- Dùng ClusterRoleBinding chỉ cho nhiệm vụ thực sự cần phạm vi cluster.
- Không dùng default ServiceAccount chung cho workload có mức tin cậy khác nhau.
- Kết hợp RBAC với Pod Security, NetworkPolicy, admission policy và quản lý Secret.
- Hạn chế quyền tạo Pod đặc quyền, hostPath, hostNetwork hoặc ServiceAccount có quyền cao.

Khi một người dùng cần thao tác trên nhiều namespace, có thể tạo một ClusterRole chứa quyền namespaced rồi dùng các RoleBinding riêng ở từng namespace. Cách này tái sử dụng rule nhưng vẫn giữ phạm vi cấp quyền rõ ràng.

## 15. Theo dõi, audit và thu hồi quyền

Quyền RBAC cần được xem xét định kỳ vì workload, pipeline và nhóm vận hành thay đổi theo thời gian. Một quy trình quản trị có thể gồm:

1. Ghi lại chủ sở hữu và mục đích của mỗi ServiceAccount, Role, ClusterRole và binding.
2. Đưa manifest RBAC vào Git để review thay đổi và truy vết lịch sử.
3. Dùng audit log để phát hiện request bị từ chối, quyền đọc Secret bất thường hoặc thao tác nhạy cảm.
4. Rà soát quyền get/list/watch Secret, pods/exec, create Pod, bind, escalate và impersonate.
5. Thu hồi RoleBinding hoặc ClusterRoleBinding khi workload, pipeline hoặc nhân sự không còn cần quyền.
6. Rotate hoặc thu hồi credential nếu token hoặc identity có dấu hiệu bị lộ.
7. Kiểm tra lại quyền hiệu lực sau mỗi thay đổi.

Audit policy cần được cấu hình để ghi nhận đủ metadata của request nhạy cảm nhưng tránh ghi body chứa dữ liệu bí mật nếu không cần. Audit log cũng là dữ liệu nhạy cảm và cần có quyền đọc, thời hạn lưu trữ cùng bảo vệ phù hợp.

## 16. Chẩn đoán lỗi authorization

Khi một thao tác kubectl hoặc controller bị từ chối, hãy xác định identity, verb, resource, namespace và tên đối tượng trong request:

~~~bash
# Kiểm tra identity hiện tại theo kubeconfig
kubectl auth whoami

# Kiểm tra quyền đọc Deployment trong namespace
kubectl auth can-i get deployments.apps -n store

# Kiểm tra quyền patch Deployment
kubectl auth can-i patch deployments.apps -n store

# Kiểm tra quyền xem log
kubectl auth can-i get pods/log -n store

# Kiểm tra quyền exec vào Pod
kubectl auth can-i create pods/exec -n store

# Xem binding trong namespace và cluster
kubectl get rolebindings -n store
kubectl get clusterrolebindings
~~~

Một số dấu hiệu:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| 401 Unauthorized | Token, certificate hoặc identity không hợp lệ/hết hạn | Kiểm tra authentication provider và credential |
| 403 Forbidden | Identity hợp lệ nhưng không có rule cho verb/resource/scope | Kiểm tra subject, Role, binding, namespace và API group |
| can-i trả no | Quyền hiệu lực không bao gồm hành động được hỏi | Xác định rule còn thiếu và cấp tối thiểu |
| can-i với --as bị từ chối | Người kiểm tra không có quyền impersonate | Phân biệt quyền impersonation với quyền của subject đích |
| get Pod được nhưng không xem được log | Thiếu quyền trên pods/log | Thêm rule subresource nếu nhiệm vụ cần |
| Có Role nhưng vẫn Forbidden | Role chưa được binding hoặc binding sai namespace/subject | Kiểm tra RoleBinding/ClusterRoleBinding và tên ServiceAccount |
| Có quyền ở namespace A nhưng không ở B | RoleBinding chỉ áp dụng trong namespace A | Tạo binding ở namespace B nếu được phê duyệt |
| Quyền rộng hơn dự kiến | Có binding khác hoặc group bổ sung quyền | Rà soát toàn bộ binding áp dụng cho identity |

Khi một controller gặp lỗi Forbidden, hãy xem log của controller để biết chính xác API request nào bị từ chối. Không cấp cluster-admin chỉ để làm controller hết lỗi; hãy bổ sung đúng resource, verb, subresource và scope mà controller cần.

## 17. Checklist trước khi cấp quyền

- Xác định subject cụ thể và nguồn authentication của subject.
- Liệt kê đúng API group, resource và subresource.
- Chỉ cấp các verb mà thao tác thực tế cần.
- Chọn Role/RoleBinding cho namespace khi có thể.
- Dùng ClusterRoleBinding chỉ khi cần phạm vi cluster.
- Dùng resourceNames khi phù hợp và kiểm thử cách client gửi request.
- Hạn chế quyền đọc Secret, pods/exec, tạo workload và thay đổi RBAC.
- Kiểm tra quyền gián tiếp qua khả năng tạo Pod hoặc chọn ServiceAccount.
- Kiểm thử bằng kubectl auth can-i và thao tác thực tế trong môi trường kiểm thử.
- Ghi nhận chủ sở hữu, mục đích, thời hạn và quy trình thu hồi.

## 18. Tự kiểm tra mức độ hiểu

1. Role có tự cấp quyền cho ServiceAccount không? **Không.** Cần RoleBinding hoặc ClusterRoleBinding gắn subject với Role.
2. RoleBinding tham chiếu ClusterRole có cấp quyền trên toàn cluster không? **Không.** Nó giới hạn quyền namespaced trong namespace của binding.
3. Quyền get pods có tự bao gồm pods/log và pods/exec không? **Không.** Subresource có thể cần rule riêng.
4. RBAC có rule deny để chặn quyền được cấp bởi binding khác không? **Không.** Các rule cho phép được cộng lại; cần gỡ binding cấp quyền rộng.
5. Vì sao quyền create Pod có thể nhạy cảm dù không có quyền get Secret? **Vì Pod mới có thể được cấu hình để mount Secret hoặc chạy dưới ServiceAccount có quyền cao trong namespace.**
6. Khi nào nên dùng ClusterRoleBinding? **Khi subject thực sự cần quyền trên phạm vi cluster, chẳng hạn đọc node hoặc quản lý resource cluster-scoped.**
7. can-i --as bị từ chối có chứng minh ServiceAccount đích không có quyền không? **Không.** Người kiểm tra có thể thiếu quyền impersonate; cần tách hai identity khi chẩn đoán.

Cấp quyền RBAC chính xác cần kết hợp subject, verb, API group/resource/subresource và scope. Role mô tả tập quyền namespaced; ClusterRole có thể tái sử dụng ở nhiều namespace hoặc cấp quyền cluster-wide qua binding phù hợp. Các binding cộng quyền với nhau, vì vậy cần rà soát toàn bộ đường cấp quyền và kiểm tra quyền hiệu lực bằng API authorization. Cấp ít quyền nhất đủ cho nhiệm vụ giúp giảm tác động khi credential bị lộ hoặc workload bị xâm nhập.
