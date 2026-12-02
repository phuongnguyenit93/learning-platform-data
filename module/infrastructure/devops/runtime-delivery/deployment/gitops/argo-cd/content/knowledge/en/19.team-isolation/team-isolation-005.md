# Đánh giá Applications in any namespace và sourceNamespaces được cho phép

Một đội muốn tự quản lý Application bằng manifest không nhất thiết cần quyền ghi trực tiếp vào namespace control plane của Argo CD. Tính năng **Applications in any namespace** cho phép đặt Application CR ở những namespace bổ sung do quản trị viên cho phép.

Tính năng này cần được đánh giá như một đường tự phục vụ khai báo triển khai. Chỉ bật quan sát namespace toàn hệ thống chưa đủ; AppProject còn phải cho phép Application từ namespace đó sử dụng chính sách của mình qua `sourceNamespaces`.

Bài thuộc chương **Phân tách nhóm** của module **DEVOPS_ARGO_CD**, tập trung vào các lớp cho phép, quyền Kubernetes/Argo CD, định danh Application và cách kiểm chứng ranh giới giữa namespace của các đội.

## 1. Bài toán mà tính năng giải quyết

Trong mô hình tập trung, Application CR thường nằm ở `argocd` và được một nguồn quản trị tạo ra. Các đội có thể yêu cầu tạo app qua quy trình trung tâm hoặc API Argo CD.

Khi cần tự phục vụ khai báo, có thể dành namespace riêng để đội tạo Application của mình:

```text
Namespace control plane: argocd
Namespace chứa Application của Red: team-red-apps
Namespace chứa Application của Blue: team-blue-apps
Namespace workload Red: team-red-workloads
Namespace workload Blue: team-blue-workloads
```

Đội Red được giao quyền khai báo Application ở nơi riêng, thay vì được quyền thay những object quản trị trong `argocd`.

### Đây vẫn là một control plane quản lý ứng dụng

Đặt Application ở namespace của đội không tạo một Argo CD instance độc lập và không tự cô lập process, credential hoặc workload runtime.

Nó thay nơi chứa Application CR và cách quản trị viên cho phép các Application đó sử dụng project. Các giới hạn source/destination/resource và những lớp Kubernetes khác vẫn cần được thiết kế.

### Khi nào chưa cần bật?

Nếu mọi Application đã được quản lý hiệu quả qua một nguồn governance tập trung và đội không cần ghi CR trực tiếp, mô hình hiện tại có thể đáp ứng yêu cầu. Bật thêm namespace chỉ vì tính năng tồn tại có thể tạo thêm đường quyền và đối tượng phải kiểm kê.

Nêu nhu cầu tự phục vụ, owner của namespace và những project đội được dùng trước khi thay cấu hình.

## 2. Ba field dễ nhầm nhưng kiểm soát ba thứ khác nhau

| Field | Đối tượng được kiểm soát | Ví dụ |
|---|---|---|
| sourceRepos | Repository nguồn ứng dụng | https://git.example.com/red/config.git |
| sourceNamespaces | Namespace chứa Application CR được phép dùng project | team-red-apps |
| destinations | Cluster/namespace workload được phép triển khai | Cluster staging/team-red-workloads |

Một AppProject minh họa:

```yaml
spec:
  sourceRepos:
    - https://git.example.com/red/config.git
  sourceNamespaces:
    - team-red-apps
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-red-workloads
```

Đọc thành câu: Application đặt ở `team-red-apps` có thể dùng project này; khi dùng nó, nguồn và nơi triển khai vẫn phải nằm trong chính sách tương ứng.

### sourceNamespaces không cấp quyền tạo Application

Thêm namespace vào field này không tạo RoleBinding Kubernetes cho người dùng và không tự cấp quyền create qua API Argo CD.

Nó cũng không bật namespace đó ở cấp hệ thống. Đây là một điều kiện cho việc sử dụng project, không thay mọi điều kiện còn lại.

### AppProject vẫn ở namespace quản trị

Trong mô hình bài, AppProject nằm ở namespace cài Argo CD. Đội tạo Application trong namespace của mình rồi tham chiếu tên project đã được quản trị cung cấp.

Không tạo một AppProject trùng tên trong namespace đội rồi suy rằng Application sẽ tự dùng bản đó.

## 3. Hai điều kiện cho Application ngoài control plane

Với một Application ở namespace bổ sung, cần đồng thời:

1. Namespace được bật cho những thành phần Argo CD tương ứng ở cấp hệ thống.
2. AppProject được tham chiếu cho phép namespace đó qua `spec.sourceNamespaces`.

Các điều kiện và cách cấu hình được mô tả trong [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

Ví dụ bảng đánh giá cho project Red:

| Nơi đặt Application | Được bật toàn hệ thống? | sourceNamespaces của project Red | Kết luận ở lớp này |
|---|---|---|---|
| team-red-apps | Có | Có | Đủ hai điều kiện ban đầu |
| team-blue-apps | Có | Không | Không được dùng project Red |
| team-extra-apps | Không | Có | Field của project chưa đủ để bật xử lý |
| argocd | Theo cơ chế control plane | Có ngoại lệ tương thích | Phải đánh giá như phạm vi quản trị riêng |

“Đủ hai điều kiện” không có nghĩa sync chắc chắn thành công. Vẫn cần source/destination/resource policy, quyền người dùng và quyền Kubernetes phù hợp.

### Không dùng một kết quả im lặng làm bằng chứng đầy đủ

Một Application ngoài phạm vi quan sát có thể không được reconcile như một app hợp lệ. Một Application trong phạm vi nhưng không được project chấp nhận có thể có lỗi/condition khác.

Đọc cấu hình, quyền và log/condition thực tế để phân biệt hai tình huống, thay vì coi mọi app chưa triển khai đều là cùng một lỗi sourceNamespaces.

## 4. Kiểm tra điều kiện cài đặt trước khi mở namespace

Hướng dẫn tính năng yêu cầu bản cài Argo CD có phạm vi cluster phù hợp; bản cài namespace-scoped không được xem là nền tảng hỗ trợ tương đương cho mô hình này.

Kiểm kê:

```text
Phiên bản Argo CD và CRD:
Kiểu cài: cluster-scoped hay namespace-scoped:
Nguồn Helm/manifests/operator:
Namespace control plane:
Controller/server workload và ServiceAccount:
Tracking method hiện tại:
Namespace bổ sung dự kiến:
Nhóm/automation sẽ được quyền ghi Application:
Project được phép dùng tại mỗi namespace:
```

Không chỉ nhìn thấy CRD `Application` là kết luận mọi bản cài đã sẵn sàng quản lý app ngoài control plane.

### Chọn tracking bằng annotation có chủ đích

Danh tính ứng dụng có thêm ngữ cảnh namespace, nên cần đánh giá resource tracking. Annotation hoặc annotation+label giúp tránh phụ thuộc vào giới hạn độ dài của giá trị label cho danh tính ghép.

Với lab mới, có thể cấu hình rõ:

```yaml
data:
  application.resourceTrackingMethod: annotation
```

Đây không phải chỉ dẫn đổi tracking mode hàng loạt cho hệ thống đang chạy. Nếu môi trường đã có resource theo mode khác, lập kế hoạch chuyển riêng và kiểm chứng metadata/lifecycle.

Cơ chế tracking được mô tả tại [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

## 5. Bật namespace ở controller và server

Ví dụ phần cấu hình trong `argocd-cmd-params-cm`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cmd-params-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  application.namespaces: team-red-apps,team-blue-apps
```

Giữ các key khác của bản cài và sửa đúng nguồn quản lý ConfigMap. Tham số này phục vụ danh sách namespace bổ sung cho Application; namespace cài Argo CD vẫn có cách xử lý riêng. [argocd-cmd-params-cm.yaml example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cmd-params-cm-yaml/).

Controller và server cần nhận cấu hình nhất quán. Nếu chỉ một thành phần nhận danh sách mới, có thể gặp tình trạng API/UI và controller nhìn phạm vi khác nhau.

### Nạp lại tham số theo cách cài thực tế

Hướng dẫn tính năng có bước khởi động lại những workload tương ứng khi đổi startup parameters qua ConfigMap. Với tên mặc định, thường là server Deployment và application-controller StatefulSet; Helm/operator có thể dùng tên hoặc hình thức khác.

Xác minh loại/tên workload và quy trình rollout của nguồn cài đặt. Không coi việc ConfigMap đã có giá trị mới là bằng chứng process đang dùng tham số mới.

### Pattern toàn hệ thống cần được review cả tương lai

Cơ chế hỗ trợ pattern theo phiên bản. Trong lab nên bắt đầu bằng namespace cụ thể.

Nếu dùng `team-*` hoặc `*`, đánh giá cả namespace có thể được tạo về sau và ai kiểm soát việc cấp namespace. Pattern rộng có thể đưa thêm Application vào phạm vi quản lý mà owner chưa kiểm kê.

## 6. Cho phép sử dụng AppProject qua sourceNamespaces

Ví dụ project Red:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-red
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/red/config.git
  sourceNamespaces:
    - team-red-apps
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-red-workloads
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project Blue có danh sách source namespace và destination riêng. Một Application ở namespace Blue không được dùng project Red chỉ vì cả hai namespace đều đã bật toàn hệ thống.

### Đừng cấp project quản trị rộng cho namespace tenant

Nếu namespace do đội kiểm soát được thêm vào sourceNamespaces của một project có quyền rộng, đội đó có thể khai báo Application dùng chính phạm vi rộng ấy.

Hãy review project trước khi mở quyền ghi Application cho tenant: source, destination, loại resource và các quyền liên quan phải phù hợp với trách nhiệm của đội.

### Ngoại lệ tương thích ở namespace control plane

Application trong namespace cài Argo CD có thể tham chiếu project theo cơ chế tương thích, ngay cả khi namespace đó không nằm trong sourceNamespaces.

Mã kiểm tra hiện hành xử lý namespace control plane riêng trước khi matching sourceNamespaces. [AppProject namespace permission implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/app_project_types.go).

Vì vậy `sourceNamespaces` không thay chính sách hạn chế quyền ghi vào `argocd`. Đội tenant không nên được cấp quyền sửa Application trực tiếp trong control plane chỉ để tiện tự phục vụ.

## 7. Tách Kubernetes RBAC của người dùng và của Argo CD

Có hai đường thao tác cần phân biệt:

| Đường | Danh tính được kiểm tra ở đầu vào |
|---|---|
| Người dùng tạo Application bằng kubectl | Kubernetes identity của người dùng/automation |
| Người dùng thao tác qua UI/CLI/API Argo CD | Danh tính Argo CD cùng RBAC, rồi quyền API Kubernetes của server |

Controller cũng cần quyền đọc/đối soát Application và quyền thực thi workload theo mô hình bản cài.

### Quyền của tenant chỉ ở namespace Application được giao

Ví dụ một Role Kubernetes cho lab:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: application-declarer
  namespace: team-red-apps
rules:
  - apiGroups:
      - argoproj.io
    resources:
      - applications
    verbs:
      - get
      - list
      - watch
      - create
      - update
      - patch
```

RoleBinding tới danh tính Kubernetes đã được xác minh sẽ được quản trị viên cung cấp theo cơ chế tổ chức. Một group trong IdP của Argo CD không tự trở thành group Kubernetes có cùng quyền chỉ vì tên giống nhau.

RBAC Kubernetes có phạm vi và binding riêng. [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### Quyền server để quản lý app qua API/UI

Khi server cần đọc/ghi Application ở namespace bổ sung, ServiceAccount của nó cần quyền Kubernetes tương ứng. Không giả định default manifest đã cấp đủ cho mọi cách cài hoặc mọi phiên bản.

Dùng các ví dụ chính thức của đúng phiên bản để thiết kế quyền cần thiết; giữ rõ phạm vi namespace/resource. Quyền của người dùng Red không thay quyền của server, và ngược lại.

### Ghi Application CR là một đường khai báo triển khai

Người có quyền sửa Application có thể thay sync policy hoặc các field khai báo trong phạm vi mà project cho phép. Đừng dựa riêng vào việc người đó thiếu quyền bấm Sync qua API Argo CD để kết luận họ không thể gây triển khai qua đường khai báo được giao.

SourceNamespaces giúp chọn project được dùng, còn project phải tiếp tục giới hạn những lựa chọn triển khai. Hai lớp này cần được thiết kế cùng quyền ghi CR.

## 8. Cập nhật định danh trong CLI, UI, REST và RBAC

Hai namespace có thể chứa Application cùng tên `catalog`. Khi thao tác, dùng namespace để xác định đúng app:

```bash
argocd app get team-red-apps/catalog
argocd app sync team-red-apps/catalog
argocd app get team-blue-apps/catalog
```

Trong REST API, tham số namespace của Application được truyền theo cơ chế API, ví dụ:

```text
GET /api/v1/applications/catalog?appNamespace=team-red-apps
```

Không tự coi dấu `/` trong cách gọi CLI là cấu trúc URL giống hệt cho mọi API endpoint.

### Object identity của RBAC có thêm namespace Application

Ví dụ role đọc/sync đúng phạm vi Red:

```csv
p, role:red-delivery, applications, get, team-red/team-red-apps/*, allow
p, role:red-delivery, applications, sync, team-red/team-red-apps/*, allow
g, org:red-delivery, role:red-delivery
```

Namespace ở giữa là nơi chứa Application CR. Nó khác `team-red-workloads` là nơi resource ứng dụng chạy.

Định dạng object cho Application ngoài namespace control plane được mô tả trong [RBAC — Application in Any Namespaces](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#application-in-any-namespaces).

### Wildcard cũ có thể rộng hơn ý định

Trong glob mode, `/` không tự là separator. Pattern `team-red/*` không nên được coi là cách chắc chắn chỉ khớp Application ở một namespace cụ thể.

Nếu yêu cầu giới hạn theo namespace Application, biểu đạt rõ namespace trong object và kiểm chứng những namespace khác phải bị từ chối.

Ứng dụng ở control plane vẫn có định dạng tương thích được tài liệu mô tả; không chèn `argocd` vào mọi object policy rồi kỳ vọng cách matching cũ được giữ nguyên.

## 9. Đánh giá ApplicationSet, notifications và automation liên quan

Bật Application ở namespace khác không tự bật mọi tính năng đi cùng nó.

### ApplicationSet có cấu hình riêng

ApplicationSet in any namespace là một tính năng riêng với điều kiện cài đặt và chính sách của controller tương ứng. Theo mô hình được tài liệu mô tả, Application được sinh cùng namespace với ApplicationSet; cần phối hợp phạm vi của hai tính năng.

Đừng giả định ApplicationSet trong control plane có thể chỉ đổi template để sinh Application tới bất kỳ namespace tenant nào. Kiểm tra khả năng/giới hạn đúng phiên bản và nguồn đang sinh Application. [ApplicationSet in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Appset-Any-Namespace/).

### Notifications và quyền đọc cấu hình

Nếu dùng notifications theo namespace, review riêng controller RBAC, nguồn cấu hình và secret ở namespace đó. Không tự cấp quyền đọc mọi Secret chỉ vì một Application mới được đặt ngoài control plane.

### Script và inventory phải giữ namespace

Những script chỉ liệt kê Application ở `argocd` có thể bỏ sót các đội. Những script dùng tên app không kèm namespace có thể đọc nhầm hoặc không tìm thấy app mong muốn.

Cập nhật dashboard, alert, log correlation và báo cáo ownership để giữ Application namespace cùng tên/project. Ghi rõ phạm vi inventory thực sự được phép quan sát.

## 10. Lab: hai namespace Application và hai project riêng

Lab dùng một instance cluster-scoped dành cho thực hành. Chuẩn bị trước:

```text
Control plane: argocd
Application namespaces: team-red-apps-lab, team-blue-apps-lab
Workload namespaces: team-red-workloads-lab, team-blue-workloads-lab
Namespace ngoài danh sách nếu cần thử: team-extra-apps-lab
```

Các namespace được quản trị cấp. Tenant không được ghi trực tiếp vào `argocd`. Repository lab có thể được đọc; quyền server/controller và nguồn quản trị đã được kiểm tra theo phiên bản.

### 10.1. Bật đúng hai namespace lab

Trong nguồn `argocd-cmd-params-cm`:

```yaml
data:
  application.namespaces: team-red-apps-lab,team-blue-apps-lab
```

Với lab mới, cấu hình tracking annotation có chủ đích trong nguồn `argocd-cm`. Áp dụng/nạp lại theo cách cài; xác nhận controller và server dùng cùng danh sách.

Trước khi cấp quyền tenant, đọc những project quản trị rộng và bảo đảm chúng không cho phép namespace lab sử dụng ngoài ý định.

### 10.2. Project Red và Blue

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-red-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  sourceNamespaces:
    - team-red-apps-lab
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-red-workloads-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-blue-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  sourceNamespaces:
    - team-blue-apps-lab
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-blue-workloads-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay URL bằng nguồn thật. Lab dùng chung repository để tập trung kiểm tra namespace/project; kết quả của nó chưa chứng minh quyền ghi Git của hai đội đã được phân tách.

### 10.3. Nguồn workload có danh tính khác nhau theo namespace

Path `labs/any-namespace/red` chứa:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: team-settings
  namespace: team-red-workloads-lab
data:
  owner: red
```

Path `labs/any-namespace/blue` chứa ConfigMap cùng tên nhưng namespace `team-blue-workloads-lab`, `data.owner: blue`.

Hai object ở hai namespace workload khác nhau. Không render cùng một danh tính object từ cả hai nguồn.

### 10.4. Hai Application cùng tên demo

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: demo
  namespace: team-red-apps-lab
spec:
  project: team-red-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/any-namespace/red
  destination:
    server: https://kubernetes.default.svc
    namespace: team-red-workloads-lab
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: demo
  namespace: team-blue-apps-lab
spec:
  project: team-blue-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/any-namespace/blue
  destination:
    server: https://kubernetes.default.svc
    namespace: team-blue-workloads-lab
```

Không bật automated sync trong lab. Commit/push nguồn workload rồi tạo Application theo quyền đã cấp tại từng namespace.

Nếu dùng kubectl, ghi rõ context Kubernetes và `metadata.namespace`; không dựa vào namespace mặc định của shell.

## 11. Lab: kiểm chứng từng lớp cho phép và từ chối

### 11.1. Quyền Kubernetes của tenant

Với context Kubernetes của người Red:

```bash
kubectl auth can-i create applications.argoproj.io -n team-red-apps-lab
kubectl auth can-i create applications.argoproj.io -n team-blue-apps-lab
kubectl auth can-i create applications.argoproj.io -n argocd
```

Thiết kế lab mong muốn chỉ namespace Red được cho phép. Đây là kiểm tra quyền Kubernetes của danh tính đang dùng, không phải phép kiểm tra group SSO của API Argo CD.

Nếu kết quả rộng hơn, điều tra RoleBinding/ClusterRoleBinding trước khi tiếp tục. Không dùng context admin để đại diện cho tenant.

### 11.2. Đọc và sync bằng định danh đầy đủ

Sau khi cấu hình Argo CD RBAC đúng phạm vi và xác minh danh tính:

```bash
argocd app get team-red-apps-lab/demo --refresh
argocd app sync team-red-apps-lab/demo
argocd app get team-blue-apps-lab/demo --refresh
```

Lệnh Blue được thực hiện bởi danh tính có quyền Blue hoặc quản trị lab khi kiểm chứng baseline, không phải ép người Red truy cập ngoài quyền.

Đối chiếu Application CR ở namespace tương ứng và ConfigMap ở namespace workload. Ghi UID của mỗi object cùng metadata tracking thực tế.

### 11.3. Namespace được bật nhưng project không cho phép

Để tách kiểm tra sourceNamespaces khỏi lỗi quyền tạo CR, quản trị lab chuẩn bị một Application thử mới ở `team-blue-apps-lab` nhưng tham chiếu `team-red-lab`.

Giữ tên riêng như `cross-project-check`, không sửa Application baseline. Không bật auto-sync và không đổi policy Red để thêm Blue.

Đọc object/condition và message thực tế. Kỳ vọng là Application không được dùng project Red từ namespace Blue theo lớp kiểm tra này.

Đây là kiểm tra ranh giới project bằng một object lab do quản trị chuẩn bị; không phải chỉ dẫn cấp tenant quyền tạo app chéo namespace.

### 11.4. Project cho phép nhưng namespace chưa bật toàn hệ thống

Nếu cần kiểm chứng điều kiện global, dùng namespace `team-extra-apps-lab` trong lab riêng và một project thử có scope hẹp cho phép source namespace này, trong khi danh sách global vẫn chỉ có Red/Blue.

Tạo Application thử không auto-sync bằng quyền quản trị lab. Đối chiếu rằng chỉ thêm sourceNamespaces chưa khiến controller/server xử lý namespace ngoài danh sách global như một app hợp lệ.

Không đòi hỏi nó phải có cùng condition như trường hợp bị project từ chối, vì đối tượng có thể nằm ngoài phạm vi quan sát. Lưu cấu hình, quyền và log/response phù hợp để giải thích kết quả.

Sau thử, thu hồi đúng object/project thử và phục hồi nguồn policy lab. Không thêm namespace vào global chỉ để làm phép thử từ chối thành công.

### 11.5. Argo CD RBAC giữ namespace Application trong object

Dưới danh tính Red được cấp policy mẫu cho `team-red-lab/team-red-apps-lab/*`:

```bash
argocd account can-i get applications team-red-lab/team-red-apps-lab/demo
argocd account can-i sync applications team-red-lab/team-red-apps-lab/demo
argocd account can-i sync applications team-blue-lab/team-blue-apps-lab/demo
```

Kỳ vọng Red chỉ có quyền theo phạm vi đã cấp. Phép hỏi quyền không thực hiện sync chéo thật.

Ghi kết quả riêng cho Kubernetes RBAC, sourceNamespaces và Argo CD RBAC. Một lớp từ chối không tự chứng minh các lớp còn lại đã được cấu hình đúng.

## 12. Di chuyển Application đang chạy cần kế hoạch riêng

Đổi `metadata.namespace` không phải chỉnh sửa namespace của cùng một object Kubernetes. Tạo bản Application ở namespace mới là tạo object với danh tính/UID khác.

Nếu cả bản cũ và bản mới cùng nhắm resource live, có thể xuất hiện hai nguồn đang muốn quản lý cùng tập object. Nếu xóa bản cũ theo đường cascading, resource cần giữ có thể bị ảnh hưởng theo lifecycle đã cấu hình.

### Những phần cần chốt trước chuyển

```text
Danh tính Application cũ và mới:
Nguồn thực sự sinh từng Application:
Tracking method và metadata live:
Automated/manual operation hoặc pipeline đang hoạt động:
Cách giữ resource khi ngừng nguồn cũ:
Đường nhận quản lý ở namespace mới:
RBAC/CLI/API/dashboard/notifications cần đổi:
Dữ liệu, UID và consumer cần giữ:
Phương án phục hồi:
```

Không thử bằng cách copy YAML rồi để hai bên tự reconcile đến khi ổn định. Cần ngăn operation cạnh tranh trong phạm vi chuyển giao và kiểm chứng từng đợt.

### Không tự ghép tracking annotation để ép chuyển quyền

Đọc metadata mà controller thực sự dùng cho Application có namespace. Không stamp hàng loạt một chuỗi tự ghép rồi coi ownership đã chuyển.

Tính năng nhiều namespace và installationID cho nhiều instance là hai vấn đề khác nhau. Nếu môi trường có nhiều instance, còn phải kiểm kê ranh giới instance riêng.

## 13. Điều tra lỗi và tiêu chí quyết định áp dụng

| Quan sát | Điều cần kiểm tra |
|---|---|
| Application CR tạo được nhưng không được đối soát | Global namespace scope, quyền controller và version/cách cài |
| Controller xử lý nhưng UI/API không thấy | Server namespace scope và Kubernetes RBAC của server |
| Lỗi không được dùng project | sourceNamespaces, namespace thật của Application và project đang tham chiếu |
| Đặt sourceNamespaces mà vẫn không hoạt động | Namespace đã bật global và các workload đã nạp tham số chưa? |
| Người Red dùng được project rộng ngoài ý định | Project đó có cho source namespace Red, hoặc app có nằm ở control plane không? |
| Policy cũ cấp rộng qua nhiều namespace | Object pattern và matcher của Argo CD RBAC |
| CLI get tên app trả kết quả không mong muốn | Đã dùng namespace/name đầy đủ chưa? |
| App mới và cũ cùng tác động một resource | Nguồn quản lý/tracking và kế hoạch chuyển giao |
| ApplicationSet không sinh app theo kỳ vọng | Phạm vi ApplicationSet controller và quy tắc namespace tương ứng |
| Báo cáo thiếu app tenant | Inventory có chỉ đọc namespace argocd không? |

### Có thể áp dụng khi những điều kiện vận hành đã rõ

Nhu cầu tự phục vụ cần đi cùng owner namespace, project có scope phù hợp, quyền ghi CR có chủ đích và đường quản trị độc lập. Nhóm phải hiểu họ đang được giao khả năng khai báo triển khai trong phạm vi project.

Nếu nguồn governance tập trung đã đáp ứng nhu cầu, không cần mở thêm một đường chỉ để thay nơi đặt object. Nếu áp dụng, bắt đầu bằng namespace/project lab cụ thể và ma trận kiểm chứng cả đường cho phép lẫn từ chối.

### Thu hồi namespace khỏi phạm vi cũng cần kiểm kê

Trước khi bỏ một namespace khỏi global hoặc sourceNamespaces, tìm Application, automation và resource đang phụ thuộc. Việc ngừng xử lý Application không tự là kế hoạch dọn workload bên dưới.

Chốt retention/bàn giao và khả năng quản lý tiếp trước khi đóng đường đối soát. Đọc lại inventory và quyền sau thay đổi, không chỉ kiểm tra ConfigMap đã bỏ một chuỗi namespace.

## 14. Kết quả cần đạt

Bạn cần phân biệt namespace chứa Application với namespace workload, kiểm tra đồng thời phạm vi toàn hệ thống và sourceNamespaces của project, rồi nối chúng với đúng Kubernetes/Argo CD RBAC.

Một thiết kế đạt yêu cầu cho đội tự khai báo trong phạm vi được giao, chặn việc dùng project ngoài ý định và giữ định danh ứng dụng đầy đủ trong công cụ vận hành. Khi đi cùng ownership, tracking và kế hoạch lifecycle rõ ràng, Applications in any namespace có thể hỗ trợ phân tách nhóm trong GitOps mà không phải trao quyền ghi control plane cho mọi đội.