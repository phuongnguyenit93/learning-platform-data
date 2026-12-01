# Giới hạn phạm vi thay đổi và tránh một Application chứa tài nguyên không liên quan

Một Application nên có phạm vi đủ rõ để người vận hành trả lời được: thay đổi này tác động thành phần nào, ai chịu trách nhiệm và khi rollback hoặc xóa thì những gì đi cùng nhau? Nếu một Application gom API đặt hàng, bộ gửi email, ingress controller và chính sách toàn cluster chỉ vì chúng nằm cùng repository, một lần sync có thể tác động nhiều vòng đời vốn độc lập.

Giới hạn phạm vi thay đổi cần được thể hiện ở đầu ra manifest, quyền project, nguồn cấu hình và cách vận hành. Chia thư mục hoặc đặt tên Application nhỏ hơn chỉ có ích khi các tài nguyên thực tế cũng được phân công đúng chủ sở hữu.

## 1. Application là một đơn vị quản lý vòng đời

Một Application có nguồn để render manifest, destination, project, trạng thái sync/health và các operation riêng. Các tài nguyên thuộc nó cùng chịu ảnh hưởng của các quyết định như sync, prune, chọn revision hoặc xóa Application có cascade.

Vì vậy, câu hỏi thiết kế không phải “tối đa bao nhiêu YAML trong một app?” mà là:

- Các tài nguyên này có cùng người sở hữu và quy trình review không?
- Chúng có thường được phát hành, kiểm tra và rollback cùng nhau không?
- Chúng có cùng mức quyền, môi trường và destination phù hợp không?
- Khi một thành phần lỗi, có cần triển khai phần còn lại độc lập không?
- Khi retire dịch vụ này, tài nguyên nào thực sự phải đi theo nó?

Một Deployment, Service, ConfigMap và Job migration phục vụ cùng một dịch vụ có thể thuộc cùng Application nếu vòng đời và quy trình yêu cầu như vậy. Không cần tách mỗi object Kubernetes thành một Application.

Ngược lại, một ingress controller dùng chung và một dịch vụ kinh doanh có thể chạy trong cùng cluster nhưng khác người sở hữu, quyền và vòng đời. Vị trí cùng cluster hoặc cùng Git repository không đủ lý do để gộp chúng.

## 2. Tác hại của một Application quá rộng

Giả sử có cấu trúc:

```text
all-production/
├── orders-api/
├── notification-worker/
├── ingress-controller/
├── database-operator/
└── cluster-policy/
```

Một Application trỏ vào `all-production` với quét đệ quy có thể thu tất cả tài nguyên vào một đơn vị quản lý.

| Tình huống | Khó khăn do phạm vi gộp |
| --- | --- |
| Chỉ cần sửa timeout của orders | Reviewer phải loại trừ ảnh hưởng ở nhiều dịch vụ/thành phần khác |
| Notification đang lỗi | Trạng thái tổng hợp khó nói rõ orders có đủ điều kiện phát hành hay không |
| Rollback orders | Revision cũ của cả app có thể mang theo cấu hình cũ của thành phần không liên quan |
| Bỏ một thư mục khỏi nguồn | Prune có thể xóa tài nguyên nằm ngoài ý định của người sửa |
| Cấp quyền sync cho nhóm ứng dụng | Operation thuộc Application rộng có thể tác động cả thành phần nền tảng |
| Xóa Application có cascade | Phạm vi dọn tài nguyên vượt quá một dịch vụ |
| Thêm file YAML vào cây được quét | File mới có thể tự trở thành desired resource của app |

Một sync không nên được xem là giao dịch nguyên tử bảo đảm mọi resource cùng thành công hoặc tự hoàn tác toàn bộ. Có thể có tài nguyên đã được áp dụng trước khi operation gặp lỗi ở tài nguyên khác. Càng nhiều phần không liên quan trong cùng operation, càng khó đánh giá trạng thái trung gian.

## 3. Chọn ranh giới theo đơn vị thay đổi có ý nghĩa

### 3.1. Ma trận quyết định

| Đặc điểm | Thường nên cùng Application | Thường nên tách Application |
| --- | --- | --- |
| Ownership | Cùng nhóm chịu trách nhiệm vận hành | Khác nhóm/quyền phê duyệt |
| Phát hành | Cần thay đổi và xác nhận cùng một đơn vị | Có thể phát hành độc lập |
| Rollback | Cần quay lại cùng cấu hình để tương thích | Một bên cần rollback mà bên kia phải giữ nguyên |
| Quyền | Cùng mức quyền workload | Một bên cần cluster-wide/admin, bên kia chỉ namespaced |
| Destination | Phù hợp cùng đích và phạm vi namespace | Khác cluster hoặc miền quản lý rõ rệt |
| Retire | Có thể dọn cùng một vòng đời | Một bên là hạ tầng/dữ liệu dùng chung cần tiếp tục tồn tại |
| Chính sách sync | Cùng window/gate và mức tự động hóa | Cần lịch triển khai hoặc quy trình riêng |

Đây là tiêu chí để đánh giá, không phải một hàm tự động. Hai microservice tương thích phiên bản chặt chẽ có thể được phát hành theo một kế hoạch chung nhưng vẫn dùng hai Application. Ngược lại, tách các object cần kiểm tra chung thành quá nhiều Application có thể tạo thêm dependency và công việc điều phối.

### 3.2. Ví dụ ranh giới hợp lý

```mermaid
flowchart TD
    P[Nhóm nền tảng] --> I[App ingress controller]
    P --> O[App database operator]
    P --> C[App cluster policy]
    A[Nhóm orders] --> R[App orders prod]
    B[Nhóm notifications] --> N[App notifications prod]
    R --> R1[Deployment Service ConfigMap của orders]
    N --> N1[Deployment ConfigMap của notifications]
```

Operator database và Custom Resource của một database cần quan hệ phụ thuộc, nhưng không vì thế bắt buộc thuộc một Application. Có thể giao operator cho nhóm nền tảng, còn tài nguyên của dịch vụ cho nhóm sở hữu dịch vụ, với điều kiện đã thiết kế cách xác nhận dependency sẵn sàng.

App of Apps hoặc ApplicationSet có thể giúp quản lý tập Application. Chúng không yêu cầu đưa toàn bộ workload của tập đó vào một Application duy nhất. Cần giữ rõ tầng quản lý Application và tầng quản lý workload.

## 4. Phạm vi render phải khớp phạm vi đã quyết định

### 4.1. Thu hẹp path thay vì quét root

Một cấu trúc rõ ràng:

```text
config-repo/
├── apps/
│   ├── orders/
│   │   └── prod/
│   └── notifications/
│       └── prod/
├── platform/
│   ├── ingress/
│   └── policy/
└── control/
    ├── projects/
    └── applications/
```

Application orders trỏ vào `apps/orders/prod`, thay vì `apps` hoặc root repository. Với directory source, `recurse` mặc định không quét thư mục con; bật nó sẽ mở rộng tập file được nạp dưới path đã chọn. Directory source chỉ dùng cho plain manifest. Xem [Directory](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Include/exclude có thể lọc file, nhưng cây thư mục hẹp và dễ review thường thể hiện phạm vi rõ hơn một pattern phức tạp. Mọi file khớp pattern đều cần được xét như đầu vào triển khai, kể cả file vừa được thêm sau này.

### 4.2. Path nhỏ vẫn có thể render phạm vi lớn

Với Kustomize, một overlay nhỏ có thể kéo nhiều resource từ base. Với Helm, một chart có thể tạo cả ClusterRole, CRD hoặc thành phần tùy chọn. Phải xem đầu ra render tại revision và values thực tế, không chỉ đếm file ở thư mục Application.

Một thay đổi base dùng chung có thể ảnh hưởng nhiều overlay. Nhiều Application cùng theo một branch không có nghĩa mỗi PR chỉ tác động một app. Để giới hạn đúng một đợt phát hành, cần kiểm tra các app bị ảnh hưởng hoặc dùng revision được chọn độc lập theo chính sách promotion.

### 4.3. Nhiều source không phải cách gom mọi ứng dụng

`spec.sources` có ích khi các nguồn cùng tạo nên một Application, ví dụ chart và values của chính chart đó. Tài liệu Argo CD nêu rõ tính năng này không dành cho việc gom các ứng dụng không liên quan; nếu nguồn lặp cùng resource identity, nguồn sau có thể thắng và xuất hiện `RepeatedResourceWarning`. Xem [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Nếu mục tiêu là “một nơi nhìn được toàn bộ dịch vụ”, dùng cách tổ chức tập Application phù hợp. Đừng đổi nhu cầu tổng hợp dashboard thành một đơn vị prune/rollback quá rộng.

## 5. Giới hạn quyền và loại tài nguyên đi cùng thiết kế

### 5.1. AppProject kiểm soát nguồn, đích và kind

Tách Application có thể giúp cấp quyền vận hành theo app/project rõ hơn, nhưng cần thực thi bằng chính sách. AppProject hỗ trợ hạn chế repository nguồn, destination và loại tài nguyên. Xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Một workload project không cần quyền quản lý ClusterRole hoặc namespace cài Argo CD chỉ để tạo Deployment của dịch vụ. Quyền rộng làm một lỗi render có thể vượt qua ranh giới dự kiến.

`sourceRepos` là allow-list repository, không phải ACL theo `source.path` trong repository. Khi nhiều nhóm dùng cùng config monorepo, cần kiểm soát quyền ghi/review và cấu hình Application; việc đặt mỗi nhóm vào một thư mục không tự cách ly quyền.

### 5.2. Tài nguyên dùng chung cần chủ sở hữu riêng

| Tài nguyên | Cách sở hữu thường phù hợp |
| --- | --- |
| Deployment/Service riêng của orders | Application orders |
| ConfigMap riêng của notifications | Application notifications |
| Namespace dùng chung | Nhóm nền tảng hoặc luồng quản lý namespace đã thống nhất |
| Ingress controller, CRD, cluster policy | Application/luồng nền tảng có quyền tương ứng |
| Database dùng chung nhiều dịch vụ | Chủ sở hữu dữ liệu/hạ tầng và vòng đời riêng |

Không để hai Application cùng khai báo một Namespace chung rồi cho rằng chỉ metadata của riêng mình sẽ được quản lý. Namespace là một đối tượng cluster-scoped, còn nhiều tài nguyên bên trong có thể thuộc app khác. Xóa namespace có thể tác động tài nguyên trong đó. Xem [Namespaces của Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

Tách namespace có thể giảm nhầm lẫn và hỗ trợ phân quyền, nhưng không tự tạo cách ly mạng, tài nguyên hoặc tin cậy hoàn chỉnh. Các chính sách tương ứng phải được thiết kế riêng.

### 5.3. Phát hiện xung đột ownership

Bật tùy chọn sau cho các app cần dừng khi gặp resource đã do Application khác quản lý:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Tùy chọn này dựa trên việc nhận diện resource được app khác quản lý. Nó không phải khóa phân tán cho mọi công cụ ghi vào cluster và không thay thế quyền Kubernetes. Nếu guard phát hiện xung đột, kiểm tra nguồn, destination và ownership trước khi quyết định chuyển chủ sở hữu.

Không mặc định tắt guard khi chia app cũ; xung đột có thể là bằng chứng cùng resource đang bị hai nguồn đối soát.

## 6. Lab: hai đơn vị thay đổi độc lập trong cùng repository

### 6.1. Mục tiêu và điều kiện

Lab dùng hai Application, hai project và hai namespace. Mỗi app chỉ có một ConfigMap để quan sát phạm vi; trong hệ thống thật một Application có thể chứa nhiều object liên quan.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Repository | `https://git.example.com/platform/scope-demo.git` |
| Kubernetes context | `gitops-lab` |
| Namespace Argo CD | `argocd` |
| Argo CD CLI context | `lab-control` |
| Application orders | `scope-orders-lab` |
| Application notifications | `scope-notifications-lab` |
| Namespace orders | `scope-orders-lab` |
| Namespace notifications | `scope-notifications-lab` |

Cần Argo CD đã hoạt động, repository đọc được và quyền quản trị để seed hai project/Application. Thay URL/context bằng giá trị thực. Các namespace/tài nguyên phải là tài nguyên lab riêng, chưa thuộc app khác. Bài không triển khai Pod và không kiểm tra độ sẵn sàng của dịch vụ thật.

Cấu trúc repository:

```text
scope-demo/
├── apps/
│   ├── orders/
│   │   └── configmap.yaml
│   └── notifications/
│       └── configmap.yaml
└── control/
    ├── projects.yaml
    ├── orders-app.yaml
    └── notifications-app.yaml
```

`control/` được quản trị qua luồng seed riêng. Không có Application nào trỏ root repository hoặc quét `control/`.

### 6.2. Tạo hai workload nhỏ

`apps/orders/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
  labels:
    learning.example.com/lab: application-scope
    learning.example.com/service: orders
data:
  release: v1
  requestTimeout: "3s"
```

`apps/notifications/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: notification-settings
  labels:
    learning.example.com/lab: application-scope
    learning.example.com/service: notifications
data:
  release: v1
  batchSize: "20"
  retryDelay: "5s"
```

Commit, review và push hai manifest. Lấy SHA đầy đủ trên remote, gọi là `C1`:

```powershell
git fetch origin
git rev-parse origin/main
```

Các Application ở bước sau ghim SHA này. Ký hiệu `C1` chỉ dùng để diễn giải; thay placeholder bằng commit thật có thể fetch được.

### 6.3. Project theo destination cụ thể

Tạo `control/projects.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: scope-orders-lab
  namespace: argocd
spec:
  description: Pham vi ConfigMap cua orders trong lab
  sourceRepos:
    - https://git.example.com/platform/scope-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: scope-orders-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: scope-notifications-lab
  namespace: argocd
spec:
  description: Pham vi ConfigMap cua notifications trong lab
  sourceRepos:
    - https://git.example.com/platform/scope-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: scope-notifications-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Hai project cùng cho phép một repository, nhưng destination khác nhau và chỉ cho ConfigMap. Vì vậy đây không phải cách ly người ghi từng path trong Git; quyền Git/review vẫn phải được quản trị. Namespace được chuẩn bị ngoài Application vì các project không cho tạo Namespace.

`https://kubernetes.default.svc` trong lab chọn cluster cài Argo CD. Nếu dùng cluster khác, cần thay server và kiểm tra đăng ký/kết nối tương ứng.

### 6.4. Application chỉ đọc đúng thư mục workload

`control/orders-app.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: scope-orders-lab
  namespace: argocd
  labels:
    learning.example.com/lab: application-scope
spec:
  project: scope-orders-lab
  source:
    repoURL: https://git.example.com/platform/scope-demo.git
    targetRevision: REPLACE_WITH_CONFIG_COMMIT_C1
    path: apps/orders
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: scope-orders-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

`control/notifications-app.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: scope-notifications-lab
  namespace: argocd
  labels:
    learning.example.com/lab: application-scope
spec:
  project: scope-notifications-lab
  source:
    repoURL: https://git.example.com/platform/scope-demo.git
    targetRevision: REPLACE_WITH_CONFIG_COMMIT_C1
    path: apps/notifications
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: scope-notifications-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Thay URL và hai placeholder bằng giá trị thật `C1`. Hai app không bật automated sync/prune để có thể quan sát từng lần thay đổi. Không đặt finalizer trong mẫu; hành vi xóa vẫn phải xét lại theo live state và cách gọi thao tác.

Commit chứa file control có thể nằm sau `C1`: app chỉ đọc workload tại snapshot `C1`, nên không có vấn đề phải chèn SHA của một commit vào chính nó. Với hệ thống đã có App of Apps/ApplicationSet sở hữu các app này, đưa manifest vào luồng đó thay vì apply thêm một bản cấu hình cạnh tranh.

## 7. Kiểm tra inventory trước khi triển khai

### 7.1. Tạo phạm vi lab

Xác nhận context và các tên tài nguyên trước:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab -n argocd get applications.argoproj.io
```

Chỉ tạo namespace khi đã chắc chắn đó là phạm vi lab chưa được sử dụng:

```powershell
kubectl --context gitops-lab create namespace scope-orders-lab
kubectl --context gitops-lab create namespace scope-notifications-lab
```

Nếu namespace đã có, kiểm tra ownership/nội dung thay vì xóa để chạy lại lệnh. Từ thư mục repository, review rồi áp dụng cấu hình control:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/projects.yaml
kubectl --context gitops-lab -n argocd apply -f control/orders-app.yaml
kubectl --context gitops-lab -n argocd apply -f control/notifications-app.yaml
```

Với repository riêng tư, Argo CD cần cấu hình quyền đọc phù hợp; không đưa token vào manifest mẫu. Cờ `kubectl --context` và `argocd --argocd-context` chọn hai loại kết nối khác nhau.

### 7.2. Đối chiếu spec và manifest được render

Làm mới, xem manifest và diff từng app:

```powershell
argocd app get scope-orders-lab --refresh --argocd-context lab-control
argocd app manifests scope-orders-lab --argocd-context lab-control
argocd app diff scope-orders-lab --argocd-context lab-control
argocd app get scope-notifications-lab --refresh --argocd-context lab-control
argocd app manifests scope-notifications-lab --argocd-context lab-control
argocd app diff scope-notifications-lab --argocd-context lab-control
```

Bảng inventory mong đợi:

| Application | Group/kind | Tên resource | Namespace đích | Không được chứa |
| --- | --- | --- | --- | --- |
| Orders | core/ConfigMap | `orders-settings` | `scope-orders-lab` | Notification, Application, Namespace, tài nguyên platform |
| Notifications | core/ConfigMap | `notification-settings` | `scope-notifications-lab` | Orders, Application, Namespace, tài nguyên platform |

Đầu ra manifest chưa có `metadata.namespace` trong ví dụ; namespace hiệu lực cần được đối chiếu với Application destination và trạng thái tài nguyên. Không chỉ nhìn tên ConfigMap rồi bỏ qua namespace/server.

Có thể xem inventory mà Argo CD đang đánh giá bằng PowerShell:

```powershell
$ordersApp = argocd app get scope-orders-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$ordersApp.status.resources | Select-Object group, kind, namespace, name, status
$notifyApp = argocd app get scope-notifications-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$notifyApp.status.resources | Select-Object group, kind, namespace, name, status
```

Mỗi app phải có đúng resource của mình. Spec live phải dùng đúng project, path, SHA `C1` và destination. Với namespace mới, diff chỉ được tạo ConfigMap tương ứng; nếu thấy xóa hoặc nhận quản lý tài nguyên cũ thì dừng để kiểm tra ownership.

Lệnh diff có thể trả exit code khác 0 khi có khác biệt; đọc nội dung để phân biệt với lỗi render/kết nối. Một output manifest hợp lệ về cú pháp vẫn có thể sai phạm vi nghiệp vụ.

## 8. Sync ban đầu và ghi nhận đường cơ sở

Đặt SHA `C1` thật rồi sync đích danh:

```powershell
$configC1 = 'REPLACE_WITH_CONFIG_COMMIT_C1'
argocd app sync scope-orders-lab --revision $configC1 --argocd-context lab-control
argocd app wait scope-orders-lab --sync --timeout 120 --argocd-context lab-control
argocd app sync scope-notifications-lab --revision $configC1 --argocd-context lab-control
argocd app wait scope-notifications-lab --sync --timeout 120 --argocd-context lab-control
```

Không chạy khi còn placeholder. Nếu timeout, đọc condition/operation thay vì lặp sync tự động.

Đọc dữ liệu thực tế:

```powershell
kubectl --context gitops-lab -n scope-orders-lab get configmap orders-settings -o jsonpath='{.data}'
kubectl --context gitops-lab -n scope-notifications-lab get configmap notification-settings -o jsonpath='{.data}'
```

Mong đợi orders `release=v1, requestTimeout=3s`; notifications `release=v1, batchSize=20, retryDelay=5s`. Sau refresh, cả hai app cần `Synced` với revision đang ghim.

Lưu trạng thái notification trong phiên PowerShell để so sánh sau:

```powershell
$notifyBefore = kubectl --context gitops-lab -n scope-notifications-lab get configmap notification-settings -o json | ConvertFrom-Json
$notifyBefore.metadata.uid
$notifyBefore.data
```

UID giúp nhận ra resource có bị tạo lại hay không, còn dữ liệu giúp nhận ra cấu hình có đổi không. Không dùng một mình `resourceVersion` làm bằng chứng nội dung nghiệp vụ không đổi, vì metadata hoặc thao tác khác cũng có thể làm phiên bản tài nguyên thay đổi.

## 9. Thay đổi orders và chứng minh notifications không bị kéo theo

### 9.1. Chỉ đổi nguồn của orders

Sửa `apps/orders/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
  labels:
    learning.example.com/lab: application-scope
    learning.example.com/service: orders
data:
  release: v2
  requestTimeout: "5s"
```

Giữ nguyên file notifications. Review diff Git, commit và push; gọi SHA workload/config mới là `C2`.

```powershell
git diff -- apps
git fetch origin
git rev-parse origin/main
```

Ở thời điểm app vẫn ghim `C1`, việc xuất bản `C2` chưa làm desired revision của app nào thay đổi. Tiếp theo chỉ sửa `control/orders-app.yaml` để `spec.source.targetRevision` trỏ SHA `C2`, review rồi áp dụng đúng nguồn đang sở hữu Application orders.

Với lab seed độc lập:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/orders-app.yaml
```

Không đổi notifications app, project hoặc destination. Nếu Application do cha/ApplicationSet quản lý, phải sửa nguồn của cha/set; không dùng apply tay để tạo một thay đổi tạm sẽ bị ghi đè.

### 9.2. Kiểm tra cả hai phía trước sync

Refresh/diff orders phải chỉ có hai trường dữ liệu mong muốn; notifications không có diff:

```powershell
argocd app get scope-orders-lab --refresh --argocd-context lab-control
argocd app diff scope-orders-lab --argocd-context lab-control
argocd app get scope-notifications-lab --refresh --argocd-context lab-control
argocd app diff scope-notifications-lab --argocd-context lab-control
```

Ngoài dữ liệu, đối chiếu source/path/destination và inventory live:

| App | Desired revision | Resource inventory | Hành vi dự kiến |
| --- | --- | --- | --- |
| Orders | `C2` | Chỉ `orders-settings` tại namespace orders | OutOfSync trước sync |
| Notifications | `C1` | Chỉ `notification-settings` tại namespace notifications | Tiếp tục Synced |

Nếu orders xuất hiện notification, resource cluster-scoped hoặc một tên mới ngoài kế hoạch, đừng sync chỉ vì thay đổi ở file orders trông nhỏ. Đầu ra render và inventory mới là tập tài nguyên mà operation có thể tác động.

### 9.3. Sync riêng orders rồi kiểm chứng

```powershell
$configC2 = 'REPLACE_WITH_CONFIG_COMMIT_C2'
argocd app sync scope-orders-lab --revision $configC2 --argocd-context lab-control
argocd app wait scope-orders-lab --sync --timeout 120 --argocd-context lab-control
kubectl --context gitops-lab -n scope-orders-lab get configmap orders-settings -o jsonpath='{.data}'
$notifyAfter = kubectl --context gitops-lab -n scope-notifications-lab get configmap notification-settings -o json | ConvertFrom-Json
$notifyAfter.metadata.uid -eq $notifyBefore.metadata.uid
$notifyAfter.data
```

Orders phải là `v2`/`5s`. UID notification phải giữ nguyên trong lab không có tác động ngoài, và dữ liệu vẫn `v1`/`20`/`5s`. Sau refresh, notifications vẫn theo SHA `C1`, orders theo `C2`.

Đây là bằng chứng thay đổi có phạm vi đúng ở lớp Kubernetes lab. Với ứng dụng thật, còn cần kiểm tra rollout và chức năng tương ứng; ConfigMap đã cập nhật không chứng minh chương trình đã nạp cấu hình hoặc dịch vụ không bị ảnh hưởng gián tiếp.

Nếu hai app cùng theo branch `main` thay vì SHA riêng, observed Git revision của notifications có thể tiến lên `C2` dù manifest notification không đổi. Khi đó cần đối chiếu cả manifest/live data, không kết luận từ SHA chung rằng notifications đã được phát hành phiên bản mới.

## 10. Tách Application không xóa mọi quan hệ phụ thuộc

Orders có thể gọi API của notifications hoặc dùng chung database. Hai Application độc lập giúp kiểm soát operation và quyền tốt hơn, nhưng thay đổi một dịch vụ vẫn có thể ảnh hưởng dịch vụ khác qua giao thức, dữ liệu, network policy hoặc hạ tầng dùng chung.

Nên phân biệt:

| Phạm vi | Ví dụ | Bằng chứng cần xem |
| --- | --- | --- |
| Phạm vi Git | Một file hoặc một overlay được sửa | Diff Git và dependency của nguồn |
| Phạm vi render | Tài nguyên mà thay đổi làm đầu ra khác đi | Manifest theo app/revision thực tế |
| Phạm vi quản lý | Tập tài nguyên thuộc Application | Inventory và resource tracking |
| Phạm vi runtime | Thành phần có thể bị ảnh hưởng bởi hành vi mới | Contract, dependency, rollout và kiểm tra nghiệp vụ |

Một PR một dòng đổi ConfigMap dùng chung có thể ảnh hưởng nhiều consumer. Ngược lại, một PR cập nhật nhiều file của cùng dịch vụ có thể vẫn là một thay đổi có phạm vi rõ.

Các dependency cần được mô tả và xác nhận riêng. Sync waves sắp thứ tự tài nguyên trong operation của một Application; chúng không tự tạo dependency graph đầy đủ giữa mọi Application độc lập. Xem [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Nếu cần triển khai CRD/operator trước Custom Resource, có kế hoạch xác nhận controller/CRD sẵn sàng. Nếu cần API tương thích giữa hai dịch vụ, dùng cách thay đổi contract và rollout phù hợp; việc gộp chúng vào một Application không làm hai rollout trở nên nguyên tử.

## 11. Không dùng sync chọn lọc để che một ranh giới sai

| Cơ chế | Mục đích | Giới hạn cần nhớ |
| --- | --- | --- |
| Tách Application | Tách ownership, policy, operation và vòng đời | Vẫn phải quản lý dependency/runtime |
| Chọn một số resource để sync | Thao tác có phạm vi tài nguyên trong một app | Không tạo quyền/vòng đời riêng cho mỗi nhóm tài nguyên |
| `ApplyOutOfSyncOnly=true` | Chỉ apply tài nguyên OutOfSync khi sync app | Không thay đổi tập tài nguyên thuộc app hoặc phạm vi prune |
| Include/exclude nguồn | Chọn file được render | Không tự kiểm tra quan hệ nghiệp vụ hay quyền Git |

Selective sync bằng cách chọn resource trong UI/CLI không chạy hooks và không được ghi như một lần sync trong history để rollback bằng lịch sử ấy. Vì vậy, một quy trình triển khai luôn phải nhớ “chỉ chọn đúng ba object, bỏ qua tất cả phần còn lại” là dấu hiệu nên xem lại cấu trúc Application. Xem [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

`ApplyOutOfSyncOnly` là tùy chọn khác. Theo tài liệu hiện tại, hooks của sync vẫn chạy và operation được ghi history. Nó giúp giảm số lần apply, nhưng không làm một Application rộng trở thành nhiều đơn vị phát hành độc lập. `FailOnSharedResource` cũng chỉ là guard phát hiện resource do app khác quản lý. Xem [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Không đặt ignore differences cho cả thư mục/tập dữ liệu rộng để app luôn hiển thị Synced. Nếu một trường do controller khác quản lý, mô tả quyền sở hữu trường đó và cấu hình phạm vi ignore chính xác. Nếu tài nguyên không thuộc dịch vụ này, xem lại nguồn và ownership của nó.

## 12. Tách một Application lớn đã tồn tại

Lab tạo hai app mới nên không có chuyển ownership. Với hệ thống đang chạy, việc chuyển file giữa thư mục hoặc đổi tên Application có thể làm app cũ muốn prune resource, trong khi app mới muốn nhận cùng resource. Cần một kế hoạch bàn giao riêng.

### 12.1. Kiểm kê trước khi di chuyển

Với mỗi resource, ghi ít nhất:

```text
cluster, group, kind, namespace, name, UID
Application hiện sở hữu
Application dự kiến nhận
nguồn/revision hiện tại và nguồn/revision đích
vòng đời dữ liệu, ownerReferences, finalizer liên quan
```

Không dump giá trị Secret để lập inventory. Phân loại tài nguyên riêng của từng dịch vụ, tài nguyên dùng chung và tài nguyên do controller sinh ra. Các resource sinh ra từ Deployment/operator không nhất thiết là manifest cần chuyển trực tiếp sang app mới.

Render app mới và so sánh identity/spec với live state. Nếu mục tiêu chỉ bàn giao quyền quản lý, tránh đồng thời đổi tên, namespace, image và schema trong cùng đợt. Giữ thay đổi ownership tách khỏi thay đổi hành vi giúp xác định nguyên nhân khi có sự cố.

### 12.2. Kiểm tra cơ chế resource tracking đang dùng

Argo CD hỗ trợ tracking bằng annotation, label hoặc annotation kết hợp label; cấu hình thực tế có thể khác giữa môi trường. Với annotation tracking, `argocd.argoproj.io/tracking-id` chứa thông tin app và identity resource. Khi dùng tracking label, phải biết đúng label key được cấu hình. Xem [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Đọc các khóa cấu hình liên quan, không thay cả ConfigMap Argo CD để làm migration:

```powershell
$argoConfig = kubectl --context gitops-lab -n argocd get configmap argocd-cm -o json | ConvertFrom-Json
$argoConfig.data.'application.resourceTrackingMethod'
$argoConfig.data.'application.instanceLabelKey'
$argoConfig.data.installationID
```

Nếu khóa không được đặt, đối chiếu mặc định của phiên bản đang cài và metadata live; không suy ra từ một bài hướng dẫn cho phiên bản khác. Tên label ứng dụng thông thường chưa chắc là trường tracking đang có hiệu lực.

### 12.3. Các điều kiện cho một lần bàn giao có kiểm soát

Một trình tự cần được cụ thể hóa theo phiên bản và công cụ sở hữu Application:

1. Duyệt danh sách resource sẽ chuyển và cách khôi phục nếu bàn giao không hoàn tất.
2. Tạm dừng các nguồn có thể kích hoạt sync/prune của app cũ, app mới và cha/ApplicationSet liên quan; kiểm tra operation đang chạy đã kết thúc.
3. Chuẩn bị nguồn app mới với cùng identity/spec, chưa bật tự động hóa.
4. Loại resource khỏi desired state app cũ theo kế hoạch, giữ app cũ không được sync/prune trong cửa sổ bàn giao.
5. Chuyển tracking/ownership đúng các resource được duyệt bằng thủ tục phù hợp của môi trường, rồi sync app mới và kiểm chứng.
6. Refresh inventory của cả hai phía, xác nhận app cũ không còn coi resource là tài nguyên cần prune và app mới quản lý đúng.
7. Chỉ bật lại tự động hóa sau khi đã kiểm tra UID, dữ liệu, health và đường rollback.

Bước 5 không phải một lệnh xóa mọi label/annotation. Chẳng hạn trong môi trường đã xác minh dùng annotation tracking, thủ tục có thể yêu cầu loại tracking annotation cũ ở đúng resource trong lúc app cũ đã bị chặn đối soát, để app mới thiết lập tracking của nó. Với tracking label/custom key hoặc nhiều Argo CD instance, cần thủ tục tương ứng. Không xóa selector label, ownerReferences hay managedFields để “làm sạch” hàng loạt.

Nếu `FailOnSharedResource` chặn app mới, đó là điểm dừng để kiểm chứng tracking cũ và trạng thái freeze. Không mặc định tắt guard toàn hệ thống rồi để hai app cùng viết resource. App cũ dù đã bị xóa vẫn có thể để lại metadata tracking trên resource; tên Application không còn trong danh sách không tự chứng minh ownership đã bàn giao xong.

Với resource có dữ liệu hoặc controller phức tạp, diễn tập trên môi trường tương đương trước. Nếu không đủ khả năng bảo đảm cửa sổ bàn giao, chọn phương án migration có kế hoạch downtime/khôi phục được chấp nhận thay vì hy vọng thao tác đổi thư mục là vô hại.

### 12.4. Prune và cascade cần được xem riêng

Tắt automated prune không ngăn một người gọi manual sync có prune hoặc xóa Application theo kiểu cascade. Nếu thêm cơ chế `Prune=false`/confirmation trong quá trình migration, phải xác nhận nó đã có hiệu lực ở resource/tầng đúng trước khi thay nguồn.

Theo Argo CD, xóa app bằng CLI mặc định có cascade; chế độ `--cascade=false` dùng để giữ tài nguyên. Finalizer xóa tài nguyên và metadata tracking là hai khái niệm khác nhau: giữ workload sau khi xóa app chưa đồng nghĩa app mới đã nhận quản lý workload. Xem [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Khi rollback migration, trước hết ngăn app mới tiếp tục đối soát rồi mới trả nguồn/tracking cho app cũ theo kế hoạch. Không bật cả hai phía và để chúng tranh nhau đưa tài nguyên về hai desired state khác nhau.

## 13. Kiểm tra phạm vi trong quy trình review và CI

Một review cấu hình nên trả lời được:

- Những Application nào bị ảnh hưởng trực tiếp hoặc qua base/chart/values dùng chung?
- Tập resource render thêm, sửa, xóa là gì, có đúng destination không?
- Có resource cluster-scoped, Namespace, CRD hay quyền RBAC mới không?
- Có identity trùng giữa các Application không?
- Có đổi source path/pattern làm mở rộng inventory không?
- Khi rollback, tài nguyên nào sẽ thay đổi và phần nào phải giữ nguyên?

Một pipeline có thể render các app bị ảnh hưởng và đối chiếu danh sách identity theo cluster/group/kind/namespace/name. Nếu manifest không có namespace, phải tính namespace hiệu lực dựa trên destination và đặc tính kind; đừng xem hai resource khác namespace là trùng chỉ vì cùng tên.

Kiểm tra path thay đổi là đầu vào để chọn phạm vi render, không phải bằng chứng cuối cùng. Sửa một base hoặc chart library có thể ảnh hưởng nhiều app; sửa policy hoặc bootstrap có thể ảnh hưởng cả quyền quản lý. Ghi nhận tập app bị ảnh hưởng để reviewer thấy rõ mức lan truyền.

Một PR tốt có thể mô tả cụ thể:

```text
Application: scope-orders-lab
Nguồn: C1 -> C2, path apps/orders
Resource dự kiến đổi: ConfigMap orders-settings trong namespace orders
Dữ liệu: release v1 -> v2, timeout 3s -> 5s
Không có thay đổi identity hoặc resource thêm/xóa
Bằng chứng quan sát: notifications giữ UID và dữ liệu cũ trong lab
Rollback: trả orders về revision đã duyệt, kiểm tra diff trước sync
```

Trong hệ thống thật, bổ sung kiểm tra runtime thích hợp. Đừng biến biểu mẫu này thành cam kết rằng một thay đổi ứng dụng không thể ảnh hưởng consumer của nó.

## 14. Dấu hiệu cần xem lại cấu trúc Application

| Dấu hiệu | Câu hỏi cần giải quyết |
| --- | --- |
| Một app có nhiều đội phải phối hợp mọi lần sync | Các tài nguyên có thật sự cần cùng vòng đời không? |
| Luôn phải selective sync để né phần không liên quan | Có nên tách đơn vị phát hành? |
| Một app cần quyền cluster-wide vì một object duy nhất | Object đó có thuộc luồng nền tảng riêng không? |
| Xóa một dịch vụ có nguy cơ xóa tài nguyên dùng chung | Ownership và chính sách retire đã đúng chưa? |
| Bất kỳ thay đổi base nào cũng tạo diff ở mọi sản phẩm | Phần dùng chung có được phiên bản hóa/triển khai theo phạm vi không? |
| Nhiều app cùng khai báo một resource | Ai là chủ sở hữu duy nhất và consumer sử dụng nó thế nào? |
| Dashboard chỉ báo một app lớn Degraded | Có cần trạng thái/operation riêng cho từng thành phần độc lập? |
| Tách quá nhiều app chỉ để mỗi file có một app | Các thành phần cùng vòng đời có bị phân mảnh quá mức không? |

Số lượng resource chỉ là tín hiệu vận hành. Một app nhiều tài nguyên nhưng cùng trách nhiệm/vòng đời có thể hợp lý hơn một app vài tài nguyên nhưng trộn cả quyền nền tảng và workload kinh doanh.

## 15. Hoàn thành và dọn lab

Bạn đạt mục tiêu khi chứng minh được:

- Mỗi Application chỉ render và quản lý đúng ConfigMap của nó tại destination đã duyệt.
- Hai project không cho workload tạo tài nguyên ngoài kind/namespace được cấp.
- Orders chuyển từ `C1` sang `C2`; notifications vẫn theo `C1` và giữ dữ liệu/UID trong lab.
- Có thể giải thích vì sao thu hẹp path, tách Application và giới hạn project là những lớp bổ sung cho nhau.
- Phân biệt selective sync với `ApplyOutOfSyncOnly` và với việc thiết kế đơn vị vòng đời.
- Khi tách app đang chạy, có kế hoạch cho prune, tracking và chuyển ownership.

Nếu dọn lab, kiểm tra nguồn sở hữu Application để tránh bị tạo lại. Chọn rõ giữ hay xóa workload, đọc finalizer live và dùng chế độ xóa phù hợp. Sau khi hai app đã ngừng quản lý và không còn nguồn tạo lại, chỉ dọn đúng hai ConfigMap có ownership của lab. Không xóa namespace có tài nguyên khác hoặc credential Git/cluster dùng chung. Project chỉ được bỏ khi không còn app sử dụng.