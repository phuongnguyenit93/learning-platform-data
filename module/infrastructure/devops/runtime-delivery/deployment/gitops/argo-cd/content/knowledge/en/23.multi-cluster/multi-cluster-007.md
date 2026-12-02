# Phân biệt quyền quản trị cluster với phạm vi namespace được giao

Một đội được giao namespace `team-a` không đồng nghĩa đội đó, hoặc credential Argo CD dùng cho đội đó, cần quyền quản trị toàn cluster. Quyền cần cấp phải mô tả được những thao tác cụ thể trên những resource cụ thể, trong những namespace cụ thể. Câu nói “Argo CD cần quyền để deploy” chưa đủ để quyết định một ClusterRoleBinding tới `cluster-admin`.

Trong module **DEVOPS_ARGO_CD**, phân phối Kubernetes theo GitOps vẫn phải đi qua các lớp quyền: người dùng yêu cầu Argo CD; Application thuộc AppProject; Argo CD dùng credential kết nối cluster đích; Kubernetes phân quyền và áp chính sách admission. Git là nguồn trạng thái mong muốn, nhưng nội dung trong Git không tự có quyền ghi mọi thứ xuống cluster.

Bài học thiết kế một phép thử nhỏ: Argo CD chỉ được đọc/ghi ConfigMap trong `team-a`, không được ghi sang `team-b`, tạo Namespace hoặc quản lý CRD. Ví dụ dùng hai cluster: `management` cài Argo CD và `workload-dev` là cluster đích. Các tên, URL và dữ liệu credential cần được thay bằng thông tin lab thực tế.

## 1. Xác định ai cần quyền, trên cluster nào

Một hệ thống GitOps thường có nhiều danh tính. Gộp chúng thành một “tài khoản Argo CD” dễ làm quyền bootstrap lan sang vận hành thường xuyên.

| Chủ thể | Nhiệm vụ điển hình | Phạm vi quyền nên được xác định |
|---|---|---|
| Quản trị nền tảng | Tạo namespace, cài CRD/operator, cấp RBAC | Những thao tác cấp cluster đã được giao |
| Người bootstrap đăng ký cluster | Tạo danh tính và cấu hình kết nối | Quyền tạm thời cần cho bước chuẩn bị |
| Credential Argo CD tại cluster đích | Đọc trạng thái và quản lý resource ứng dụng | Namespace, API group, resource, verb cụ thể |
| Người dùng Argo CD của team | Xem diff, yêu cầu sync ứng dụng được giao | Argo CD RBAC và project tương ứng |
| ServiceAccount của Pod ứng dụng | Gọi API khi ứng dụng cần | Nhu cầu runtime của ứng dụng, khác với danh tính triển khai |

Một người quản trị có thể tạo RoleBinding ban đầu mà ServiceAccount triển khai không được phép tự tạo. Tương tự, ServiceAccount dùng để deploy Deployment không cần tự động trở thành ServiceAccount mà Pod ứng dụng sử dụng.

Phải xác định cluster đích khi xem RBAC. RoleBinding ở `management` không cấp quyền ghi resource trên `workload-dev`. Token trong Cluster Secret phải được API server đích chấp nhận và được RBAC của chính cluster đích cấp quyền.

## 2. Resource trong namespace và resource cấp cluster

Kubernetes có resource namespaced và resource cluster-scoped. Namespace là một resource cấp cluster, dù nó chứa các resource namespaced bên trong.

| Resource | Phạm vi | Quyết định thường gặp |
|---|---|---|
| Deployment, Service, ConfigMap | Namespace | Team ứng dụng có thể được giao quyền phù hợp |
| Secret, ServiceAccount | Namespace | Cần xem tác động credential, không cấp theo thói quen |
| Role, RoleBinding | Namespace | Vẫn có tác động phân quyền trong namespace |
| Namespace | Cluster | Nền tảng tạo và quản lý vòng đời theo quy trình |
| CustomResourceDefinition | Cluster | Thay đổi schema/API cho cluster, không thuộc mỗi namespace ứng dụng |
| ClusterRole, ClusterRoleBinding | Cluster | Định nghĩa và cấp quyền theo phạm vi được thiết kế |
| Node, StorageClass, PersistentVolume | Cluster | Thường thuộc quản trị hạ tầng |
| Custom resource của một operator | Tùy CRD | Phải kiểm tra scope và hành vi operator |

Có thể kiểm tra scope API bằng:

```bash
kubectl --context workload-dev api-resources --namespaced=true
kubectl --context workload-dev api-resources --namespaced=false
```

Không suy scope chỉ từ một field `metadata.namespace` trong YAML. Gắn namespace lên một resource cluster-scoped không biến resource đó thành đối tượng chỉ tác động trong namespace.

Helm chart có thể chứa đồng thời Deployment namespaced và CRD/ClusterRole cấp cluster. `destination.namespace: team-a` không tự biến tất cả nội dung chart thành resource của `team-a`. Cần xem manifest render ra và tách phần bootstrap cấp cluster khi cần.

## 3. Role, ClusterRole và loại Binding quyết định gì?

`Role` định nghĩa quyền trong một namespace. `ClusterRole` là object không thuộc namespace, nhưng nội dung của nó có thể dùng để mô tả quyền trên resource namespaced hoặc resource cấp cluster. Binding quyết định quyền đó được trao cho ai và ở phạm vi nào.

| Cấu hình | Phạm vi quyền được trao |
|---|---|
| Role trong `team-a` + RoleBinding trong `team-a` | Quyền tương ứng trong `team-a` |
| ClusterRole chứa quyền Deployment + RoleBinding trong `team-a` | Các quyền namespaced tương ứng chỉ trong `team-a` |
| ClusterRole chứa quyền Deployment + ClusterRoleBinding | Các quyền tương ứng trên toàn phạm vi cluster |
| ClusterRole chỉ cho tạo SelfSubjectAccessReview + ClusterRoleBinding | Chỉ quyền tự đánh giá được mô tả, không tự thành quản trị cluster |

Do đó, **có ClusterRole không đồng nghĩa có cluster-admin**. Ngược lại, một Role tên `viewer` vẫn có thể quá rộng nếu các rule bên trong cấp `*`. Đọc API group, resource, subresource và verb, rồi xem mọi binding liên quan.

Kubernetes RBAC cộng dồn các quyền được cấp; không có rule deny để một Role hẹp thu hồi một ClusterRoleBinding rộng đã tồn tại. Nếu ServiceAccount vừa có Role chỉ ghi ConfigMap vừa nằm trong binding tới cluster-admin, quyền thực tế vẫn rộng. Tham khảo [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Trong ví dụ, danh tính triển khai là `system:serviceaccount:argocd-access:argocd-team-a`. RoleBinding có thể nằm trong `team-a` và tham chiếu ServiceAccount ở `argocd-access`; namespace của ServiceAccount không phải namespace duy nhất mà nó có thể được cấp quyền.

## 4. Ba lớp kiểm soát trong luồng Argo CD

```mermaid
flowchart LR
    U[Người hoặc token yêu cầu sync] --> R{Argo CD RBAC}
    R --> P{AppProject cho repo, đích và loại resource}
    P --> C[Credential của cluster đích]
    C --> K{Kubernetes RBAC}
    K --> A{Admission và chính sách workload}
    A --> W[Resource được ghi vào cluster]
```

Argo CD RBAC quyết định ai được xem, sửa hoặc sync Application. AppProject quyết định Application được dùng repo nào, tới destination nào và quản lý loại resource nào. Kubernetes RBAC quyết định danh tính kết nối có thực hiện được verb trên resource ở đích hay không.

| Tình huống | Kết quả cần hiểu |
|---|---|
| Người không có quyền sync nhưng credential đích rất mạnh | Argo CD phải từ chối yêu cầu từ người đó; credential vẫn cần được thu hẹp riêng |
| AppProject chỉ cho `team-a`, credential có cluster-admin | Luồng Argo CD bị giới hạn theo project, nhưng credential vẫn có quyền rộng nếu dùng ngoài luồng đó |
| AppProject cho phép đích, credential không có quyền create ConfigMap | Kubernetes từ chối thao tác |
| RBAC cho create Pod, admission cấm cấu hình Pod đó | Resource vẫn có thể bị từ chối |

Nên làm các lớp nhất quán: project chỉ cho namespace được giao, đăng ký chỉ quản lý namespace dự kiến, credential cũng chỉ có quyền cần thiết. Không dùng một lớp rộng làm lý do bỏ kiểm tra lớp còn lại.

Những người sửa AppProject, Cluster Secret hoặc cấu hình Argo CD có ảnh hưởng khác người chỉ được sync. Cho team sửa namespace đang chứa Argo CD có thể cho phép sửa credential hoặc thành phần điều khiển triển khai; cần xem đó là quyền quản trị hệ thống GitOps, không phải namespace ứng dụng thông thường.

## 5. Giới hạn namespace trong đăng ký chưa phải Kubernetes RBAC

Cluster Secret có thể khai báo:

```yaml
stringData:
  name: workload-dev-team-a
  server: https://api.workload-dev.example.com:6443
  namespaces: team-a
  clusterResources: "false"
  config: '<JSON_KET_NOI_VOI_CREDENTIAL_DA_CAP>'
```

Đây là fragment của cấu hình đăng ký, không phải Secret đầy đủ để apply. `namespaces` giới hạn phạm vi Argo CD quản lý; khi danh sách này được đặt, `clusterResources` điều khiển việc quản lý thêm tài nguyên cấp cluster. Không dùng `clusterResources: "false"` độc lập khi bỏ trống `namespaces` rồi kết luận đã giới hạn ghi vào namespace.

Các trường này không thay RoleBinding trên cluster đích. Nếu token trong config có cluster-admin và bị dùng trực tiếp qua Kubernetes API, API server không lấy `namespaces: team-a` trong Secret Argo CD làm rule phân quyền cho token đó.

Tương tự, `argocd cluster add --namespace team-a` là lựa chọn phạm vi đăng ký/đường bootstrap của CLI, không phải bằng chứng duy nhất về quyền thực tế. Cần đọc ServiceAccount, Role/ClusterRole và mọi binding đã được tạo hoặc tồn tại từ trước.

Trong môi trường nhiều team, tránh tự ý tạo nhiều đăng ký trùng endpoint với credential rộng rồi xem tên project là hàng rào Kubernetes. Phải thiết kế quan hệ giữa project, đăng ký, namespace và danh tính đích theo tính năng thực tế của phiên bản. Cấu trúc các field được mô tả ở [Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

## 6. Phân biệt quyền đọc trạng thái với quyền ghi ứng dụng

Argo CD cần đọc trạng thái live để xây cache, tính diff và theo dõi health. Nhu cầu đọc có thể khác nhu cầu ghi. Một cấu hình đọc rộng để quan sát không tự đòi quyền ghi rộng; ngược lại, một cấu hình chỉ ghi mà thiếu quyền đọc cần thiết có thể không đối soát được.

Tài liệu [Cluster RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#cluster-rbac) mô tả việc tinh chỉnh quyền để giới hạn write vào namespace/resource cần quản lý. Với các bản hỗ trợ cơ chế tôn trọng RBAC khi khám phá resource, có thể thiết kế cả phạm vi đọc hẹp hơn, nhưng phải kiểm tra cache và cấu hình tương ứng.

Đừng dùng wildcard đọc như một chi tiết vô hại: `get/list/watch` Secret có thể cho phép đọc giá trị credential trong phạm vi được cấp. Nếu yêu cầu cô lập tenant bao gồm không được đọc Secret của tenant khác, quyền đọc cũng là phần của ranh giới cần kiểm chứng.

Có ba hướng thiết kế cần phân biệt:

| Hướng | Đánh đổi cần đánh giá |
|---|---|
| Đọc rộng, ghi hẹp | Dễ quan sát nhiều trạng thái nhưng có thể đọc dữ liệu nhạy cảm ngoài phần ứng dụng |
| Đọc và ghi theo namespace/resource | Cần thiết kế cache/discovery, quyền đọc phụ trợ và health đúng nhu cầu |
| Tách Argo CD instance theo miền tin cậy | Giảm credential dùng chung nhưng tăng công việc vận hành |

Không có một Role tối thiểu dùng nguyên cho mọi chart, mọi custom resource và mọi phiên bản. Cần xuất phát từ danh sách resource render ra, cơ chế quan sát của bản cài và yêu cầu cô lập thực tế.

## 7. Phân chia phần nền tảng và phần ứng dụng

Một phân chia thường dùng là nền tảng quản lý Namespace, quota, policy, CRD và operator dùng chung; team ứng dụng quản lý Deployment, Service, ConfigMap và resource ứng dụng đã được cho phép trong namespace.

| Thay đổi | Chủ sở hữu nên được xác định |
|---|---|
| Tạo `team-a`, đặt quota và chính sách namespace | Nền tảng hoặc luồng cấp namespace |
| Cài CRD và operator cần thiết | Nền tảng, có đánh giá phạm vi toàn cluster |
| Deploy workload của team | Team qua project và credential đã giới hạn |
| Sửa RBAC để mở quyền sang team khác | Quy trình quản trị quyền riêng |
| Thu hồi namespace hoặc xóa dữ liệu | Quy trình vòng đời có người chịu trách nhiệm |

`CreateNamespace=true` yêu cầu Argo CD tạo Namespace nếu chưa có; đây vẫn là thao tác cấp cluster, không tự sinh quyền để làm việc đó. Nếu team chỉ được dùng namespace đã cấp, tạo namespace trước và không bật tùy chọn này. `managedNamespaceMetadata` cũng có thể cần quyền sửa metadata của Namespace; không coi đó chỉ là sửa Deployment. Xem [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace).

Nếu một Helm chart đóng gói CRD/ClusterRole chung với workload, cân nhắc tách phần cài đặt nền tảng thành Application do nền tảng quản lý, sau đó để Application team chỉ chứa phần được giao. Bỏ resource khỏi chart mà không hiểu phụ thuộc cũng có thể làm ứng dụng hỏng; phải xác định rõ thành phần nào cung cấp phụ thuộc đó.

Scope namespaced của một custom resource không bảo đảm tác động chỉ trong namespace. Operator có quyền rộng có thể tạo tài nguyên cloud hoặc resource toàn cluster từ yêu cầu namespaced. Đánh giá cả hành vi controller và chính sách đối với CR, không chỉ cột NAMESPACED trong API discovery.

## 8. Lab: cấp quyền ConfigMap trong một namespace

Chuẩn bị Argo CD lab riêng hoặc một instance được quản trị viên cho phép thay cấu hình quan sát. Cluster `workload-dev` phải là môi trường dùng thử, có hai namespace `team-a`, `team-b` và namespace `argocd-access` chứa danh tính triển khai. Người bootstrap tạo các namespace này nếu chưa có:

```bash
kubectl --context workload-dev create namespace team-a
kubectl --context workload-dev create namespace team-b
kubectl --context workload-dev create namespace argocd-access
```

Nếu namespace đã tồn tại, kiểm tra đúng phạm vi lab rồi bỏ qua lệnh tạo. Không cấp quyền tạo Namespace cho ServiceAccount chỉ để chạy bước bootstrap này.

Manifest `team-a-access.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: argocd-team-a
  namespace: argocd-access
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: team-a-configmap-manager
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: [configmaps]
    verbs: [get, list, watch, create, update, patch, delete]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: team-a-configmap-manager
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: argocd-team-a
    namespace: argocd-access
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: team-a-configmap-manager
```

Apply bằng danh tính bootstrap trên cluster đích:

```bash
kubectl --context workload-dev apply -f team-a-access.yaml
```

Không có rule cho Secret, Pod, Deployment, Namespace hay CRD. Đây là cố ý để phép thử chỉ quản lý ConfigMap. Khi mở rộng sang workload thật, bổ sung từng nhu cầu đọc/ghi và quan sát tương ứng, không thay toàn bộ thành wildcard.

Lab dùng chế độ respect RBAC strict ở phần sau. Nếu danh tính đích chưa được quyền tạo SelfSubjectAccessReview qua các binding sẵn có, nền tảng có thể cấp quyền hẹp sau:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: team-a-self-access-review
rules:
  - apiGroups: [authorization.k8s.io]
    resources: [selfsubjectaccessreviews]
    verbs: [create]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: team-a-self-access-review
subjects:
  - kind: ServiceAccount
    name: argocd-team-a
    namespace: argocd-access
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: team-a-self-access-review
```

Binding này chỉ cấp API tự hỏi về quyền của chính danh tính. Nó không cấp quyền tạo Namespace hoặc đọc Secret toàn cluster. Đây là ví dụ cụ thể cho việc object cấp cluster có thể chứa quyền hẹp mà không trao quyền quản trị cluster. Chỉ người bootstrap được giao quyền mới apply phần RBAC này.

## 9. Chuẩn bị cache và credential đúng danh tính lab

Để controller không tiếp tục cố quan sát các loại resource mà danh tính lab không được list, bản cài hỗ trợ có thể đặt fragment sau trong `argocd-cm`:

```yaml
data:
  resource.respectRBAC: strict
```

Đây là thay đổi cấu hình Argo CD có ảnh hưởng tới hoạt động quan sát, không chỉ một Application. Hợp nhất vào nguồn đang quản lý ConfigMap, triển khai theo quy trình bản cài và kiểm tra hiệu lực trong lab. Không thay toàn bộ `argocd-cm` bằng fragment này.

Tài liệu mô tả `strict` kiểm tra lỗi list rồi đối chiếu bằng SelfSubjectAccessReview; `normal` không thực hiện đối chiếu bổ sung; bỏ trống mặc định là tắt tính năng. Strict cần quyền tạo SelfSubjectAccessReview, và phép đánh giá được mô tả cho verb list, không phải tự xác minh mọi quyền create/patch/delete. Nó giúp xử lý khám phá/cache theo quyền, không cấp thêm quyền ghi. Xem [Auto respect RBAC for controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#auto-respect-rbac-for-controller).

Nếu bản cài không hỗ trợ hoặc chưa cấu hình cơ chế tương ứng, đừng kết luận Role ConfigMap lab chắc chắn đủ cho mọi đường cache. Cần thiết kế resource inclusion/exclusion hoặc cấu hình quan sát thích hợp theo bản cài; không tự chuyển sang cluster-admin để bỏ qua vấn đề.

Đăng ký cluster lab phải dùng **chính ServiceAccount `argocd-team-a`**. Không dùng một đăng ký cũ đang giữ token quản trị rồi kiểm tra Role của ServiceAccount khác. Một cách minh họa là lấy token ngắn hạn và tạo Cluster Secret. Ví dụ PowerShell sau dành cho một đăng ký lab mới, chưa trùng với đăng ký được quản lý bởi nguồn khác:

```powershell
$teamAToken = (kubectl --context workload-dev -n argocd-access `
  create token argocd-team-a --duration=1h).Trim()
if ($LASTEXITCODE -ne 0 -or -not $teamAToken) {
  throw 'Không lấy được credential lab'
}

$targetServer = (kubectl --context workload-dev config view --minify `
  -o jsonpath='{.clusters[0].cluster.server}').Trim()
$targetCa = (kubectl --context workload-dev config view --minify --flatten --raw `
  -o jsonpath='{.clusters[0].cluster.certificate-authority-data}').Trim()
if ($LASTEXITCODE -ne 0 -or -not $targetServer -or -not $targetCa) {
  throw 'Cần endpoint và CA hợp lệ cho lab'
}

$targetConfig = @{
  bearerToken = $teamAToken
  tlsClientConfig = @{ insecure = $false; caData = $targetCa }
} | ConvertTo-Json -Depth 5 -Compress

$targetSecret = @{
  apiVersion = 'v1'
  kind = 'Secret'
  metadata = @{
    name = 'workload-dev-team-a'
    namespace = 'argocd'
    labels = @{ 'argocd.argoproj.io/secret-type' = 'cluster' }
  }
  type = 'Opaque'
  stringData = @{
    name = 'workload-dev-team-a'
    server = $targetServer
    namespaces = 'team-a'
    clusterResources = 'false'
    config = $targetConfig
  }
} | ConvertTo-Json -Depth 8

$targetSecret | kubectl --context management -n argocd apply -f -
if ($LASTEXITCODE -ne 0) { throw 'Không lưu được Cluster Secret lab' }
Remove-Variable teamAToken, targetConfig, targetSecret
```

Endpoint phải truy cập được từ Argo CD, không chỉ từ laptop. Ví dụ yêu cầu CA riêng được xác định trong kubeconfig; nếu dùng trust store công khai, thiết kế TLS phù hợp thay vì thêm CA giả. `--raw` chỉ đi cùng JSONPath chọn CA, không xuất toàn bộ kubeconfig.

Token được yêu cầu một giờ nhưng thời hạn thật do API server quyết định. Token tĩnh trong Secret không tự gia hạn; cần hoàn thành lab trong hạn hoặc cập nhật credential đúng quy trình. Không ghi token vào Git, log hoặc transcript. `automountServiceAccountToken: false` không ngăn người có quyền gọi TokenRequest để phát hành token cho lab.

## 10. AppProject giới hạn repo, namespace và loại resource

Tạo AppProject do nền tảng sở hữu trong namespace Argo CD. Thay repo và URL server bằng giá trị thật của lab:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/team-a/access-lab.git
  destinations:
    - server: https://api.workload-dev.example.com:6443
      namespace: team-a
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: deployer
      groups:
        - team-a-deployers
      policies:
        - p, proj:team-a-lab:deployer, applications, get, team-a-lab/team-a-probe, allow
        - p, proj:team-a-lab:deployer, applications, sync, team-a-lab/team-a-probe, allow
```

Project lab không cho phép resource cấp cluster và chỉ cho ConfigMap ở cấp namespace. Các policy role minh họa quyền get/sync một Application cụ thể; nhóm SSO phải được cấu hình đúng và cần kiểm tra những quyền khác mà người dùng đã có từ cấu hình chung. Không gán sẵn quyền quản trị AppProject hoặc cluster registration cho nhóm chỉ cần deploy ứng dụng.

Việc project cho phép namespace không có nghĩa credential đã được cấp Role. Ngược lại, Role cho phép ghi không tự mở destination trong project. Hai cấu hình cùng cần đúng. Xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Repo lab chứa `probe/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: team-a-probe
data:
  owner: team-a
  marker: v1
```

Application tạo trong namespace quản lý:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: team-a-probe
  namespace: argocd
spec:
  project: team-a-lab
  source:
    repoURL: https://git.example.com/team-a/access-lab.git
    targetRevision: '<COMMIT_SHA_THUC_CUA_LAB>'
    path: probe
  destination:
    name: workload-dev-team-a
    namespace: team-a
```

Thay commit placeholder trước khi apply. Không có `automated`, `CreateNamespace=true` hay Namespace trong repo. `team-a` đã được nền tảng tạo trước. Application dùng tên đăng ký mà Secret lab đã khai báo; AppProject dùng server thực tương ứng.

Trước khi sync, người được giao quyền cần đọc destination và diff. Nếu đang dùng Argo CD admin để chuẩn bị, vẫn phải kiểm tra lại luồng bằng tài khoản team để chứng minh Argo CD RBAC đúng như thiết kế.

## 11. Kiểm chứng quyền được cấp và thao tác thành công

Trước tiên, kiểm tra quyền của đúng ServiceAccount trên cluster đích. Các lệnh sau dùng danh tính bootstrap có quyền impersonation:

```bash
kubectl --context workload-dev auth can-i create configmaps -n team-a \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i list configmaps -n team-a \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i create configmaps -n team-b \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i get secrets -n team-a \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i create namespaces \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i create customresourcedefinitions.apiextensions.k8s.io \
  --as=system:serviceaccount:argocd-access:argocd-team-a
```

Với đúng các binding lab và không có quyền bổ sung, kỳ vọng lần lượt là `yes`, `yes`, `no`, `no`, `no`, `no`. Nếu thấy `yes` ngoài phạm vi, kiểm tra binding khác, quyền theo nhóm và chính sách authorizer đang dùng. Một Role mới hẹp không thu hồi binding rộng có sẵn.

`--as` cần quyền impersonation của người gọi. Nó kiểm tra phân quyền cho danh tính mô phỏng, không kiểm tra token trong Secret còn hạn hay kết nối từ Argo CD. Nếu hệ thống có quyền theo group đặc thù, phải tái hiện đúng user/group hoặc kiểm tra bằng credential thực trong một phiên được bảo vệ.

Sau đó dùng Argo CD sync phép thử:

```bash
argocd cluster list
argocd app get team-a-probe
argocd app diff team-a-probe
argocd app sync team-a-probe
argocd app wait team-a-probe --sync --timeout 120
kubectl --context workload-dev -n team-a get configmap team-a-probe \
  -o jsonpath='{.data.marker}'
```

Kết quả cuối phải là `v1` tại cluster đích. Sửa marker thành `v2` trong Git, cập nhật desired revision theo nguồn quản lý Application, xem diff và sync lại. Đọc ConfigMap live để chứng minh thao tác cập nhật cũng hoạt động, không chỉ create lần đầu.

Không dùng kubeconfig quản trị để apply ConfigMap rồi xem đó là bằng chứng credential Argo CD đủ quyền. Bằng chứng cần đi qua chính luồng sync đang thiết kế.

## 12. Thử các thao tác phải bị từ chối

Một mô hình phân quyền chưa được kiểm chứng đầy đủ nếu chỉ có thao tác thành công. Cần xác nhận cả namespace khác và resource cấp cluster không nhận được quyền ngoài dự định.

Để kiểm tra Kubernetes từ chối ghi sang `team-b` mà không lưu resource, người bootstrap có thể dùng server-side dry-run với impersonation:

```bash
kubectl --context workload-dev -n team-b \
  --as=system:serviceaccount:argocd-access:argocd-team-a \
  create configmap negative-probe --from-literal=marker=blocked \
  --dry-run=server -o name
```

Kỳ vọng là lỗi Forbidden cho create ConfigMap trong `team-b`. Dry-run vẫn đi qua API server và kiểm tra quyền; không dùng `--dry-run=client` vì chỉ render local sẽ không kiểm tra authorizer của cluster đích. Đây vẫn là phép thử danh tính mô phỏng, cần đọc cùng phép sync bằng credential thật ở phần trước.

Ở tầng AppProject, tạo một bản thử riêng của Application với destination `team-b`, giữ project `team-a-lab`, rồi đọc conditions; project phải từ chối destination. Không thay Application baseline đang dùng để “thử nhanh”, vì có thể thay đích của một ứng dụng đã được quản lý.

Nếu repo thử chứa Namespace hoặc CRD, project lab không được cho phép loại resource đó. Trước khi làm phép thử này, bảo đảm repo và Application chỉ dành cho lab; không mở rộng whitelist chỉ để thấy Kubernetes RBAC tiếp tục chặn. Phép can-i và dry-run đã giúp kiểm chứng lớp Kubernetes riêng mà không cần nới project.

| Phép thử | Lớp cần chặn | Bằng chứng |
|---|---|---|
| Người không được giao quyền yêu cầu sync | Argo CD RBAC | Permission denied tại Argo CD |
| Application chọn `team-b` với project hiện tại | AppProject | Destination không được cho phép |
| Danh tính triển khai create ConfigMap tại `team-b` | Kubernetes RBAC | Forbidden hoặc can-i trả no |
| Danh tính triển khai create Namespace/CRD | Kubernetes RBAC | Can-i trả no |
| Role cho phép ConfigMap, manifest hợp lệ trong `team-a` | Luồng hợp lệ | Sync thành công, resource đúng đích |

Thử nghiệm đạt khi các thao tác bị chặn đúng lớp và thao tác hợp lệ vẫn chạy. Một lỗi render Helm, token hết hạn hoặc API timeout không phải bằng chứng RBAC đã chặn đúng phạm vi.

## 13. Những quyền namespaced vẫn có tác động lớn

Phạm vi namespace là một ranh giới quan trọng, nhưng quyền rộng bên trong namespace cũng cần được hiểu đúng. Đọc Secret có thể tiếp cận credential; tạo workload có thể cho phép workload sử dụng ServiceAccount hoặc mount dữ liệu có sẵn trong namespace; quyền exec vào Pod có thể cho phép truy cập dữ liệu của tiến trình.

Vì vậy một namespace chứa ServiceAccount đặc quyền, secret dùng chung hoặc Pod có quyền mạnh không phải vùng an toàn để cấp quyền ghi tùy ý. Cần phối hợp RBAC với admission, chính sách Pod, quản lý ServiceAccount và cách chia namespace. Tham khảo [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Cũng cần xem những quyền như `bind`, `escalate`, `impersonate`, sửa RoleBinding hoặc phát hành token cho ServiceAccount khác. Đừng thêm chúng vào vai trò deploy chung chỉ vì một chart có resource RBAC. Kubernetes có cơ chế hạn chế tạo/bind role vượt quyền, nhưng thiết kế vẫn phải xác định ai được thay đổi phân quyền và tại sao.

Trong quản lý GitOps nhiều team, cần phân biệt quyền sửa repo ứng dụng với quyền sửa repo nền tảng. Người có thể đưa manifest vào một Application đặc quyền có thể tác động theo quyền triển khai của Application đó. Review Git, ownership path và project/credential hẹp phải cùng nhất quán với ranh giới được giao.

Không đặt namespace chứa Argo CD, credential quản lý cluster hoặc controller nền tảng vào cùng phạm vi ghi của team chỉ cần quản lý ứng dụng. Namespace-scoped installation của Argo CD, nếu được dùng, cũng là lựa chọn về cài đặt/thẩm quyền của instance; nó không tự chứng minh credential của mọi cluster từ xa đều đã được giới hạn như nhau.

## 14. Chẩn đoán và duy trì quyền sau thay đổi

Khi sync lỗi, xác định lỗi nằm ở tầng nào trước khi thay RBAC:

| Dấu hiệu | Kiểm tra trước | Không nên suy ra |
|---|---|---|
| Người dùng không được sync | Argo CD RBAC, group và project role | Credential Kubernetes thiếu quyền |
| Repo/destination/resource không được phép | AppProject và manifest render ra | Cần cấp cluster-admin |
| HTTP 401 | Token, audience, thời hạn và cơ chế xác thực | RoleBinding chắc chắn sai |
| HTTP 403 có user/resource/verb cụ thể | RBAC của đúng danh tính đích | Mở wildcard cho mọi API group |
| Cache list resource bị từ chối | Phạm vi đọc, respect RBAC, discovery/cache của phiên bản | Mọi quyền ghi cũng phải mở toàn cluster |
| Namespace không tồn tại | Quy trình cấp namespace và sync options | Team phải được tạo Namespace |
| CRD chưa có | Nguồn bootstrap và chủ sở hữu operator | Workload Application cần tự quản lý CRD |
| Resource bị admission từ chối | Policy và nội dung manifest | RBAC rộng hơn sẽ giải quyết |

Đọc message của operation, Application conditions, log controller và audit Kubernetes khi có. Ghi lại tên ServiceAccount, server, API group, resource/subresource, verb và namespace liên quan; không xuất token hoặc toàn bộ Cluster Secret vào báo cáo.

Khi chart được nâng cấp, xem lại manifest render: bản mới có thể thêm resource, đổi API group, thêm hook Job hoặc bắt đầu quản lý RBAC. Cấp quyền theo nhu cầu mới đã được đánh giá, rồi lặp lại cả phép thử hợp lệ và phép thử bị chặn. Rollback ứng dụng không tự hoàn tác các quyền đã mở thêm hoặc thay đổi cluster-scoped resource do nền tảng triển khai.

Khi thu hồi quyền team, cần xét người/token Argo CD, nguồn Git, Application/ApplicationSet, credential cluster và binding Kubernetes. Xóa một RoleBinding đích có thể làm lần reconcile hoặc prune sau thất bại; xóa Application có finalizer có thể kích hoạt xóa workload. Quyết định giữ/xóa workload và chuyển ownership trước khi thu hồi từng lớp.

Một phạm vi namespace được giao rõ ràng cần trả lời được: ai được yêu cầu sync, Application nào được dùng repo/đích nào, credential đích là ai, được đọc/ghi resource gì, có được quản lý Namespace/CRD không, và bằng chứng nào cho thấy thao tác ngoài phạm vi bị chặn. Khi trả lời được bằng cấu hình cùng kết quả thực hành, đội ứng dụng có thể vận hành phần được giao mà không cần mang theo quyền quản trị toàn cluster.