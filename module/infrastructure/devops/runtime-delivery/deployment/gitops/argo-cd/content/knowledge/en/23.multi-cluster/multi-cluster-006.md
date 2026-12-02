# Ghim nguồn và cấu hình khác biệt theo cluster

Khi một Argo CD quản lý nhiều cluster, cần trả lời được hai câu hỏi cho từng nơi triển khai: **cluster này đang dùng phiên bản nào, và những khác biệt cấu hình nào là chủ ý?** Nếu tất cả Application cùng theo nhánh `main`, một commit mới có thể trở thành trạng thái mong muốn của cả đội cluster. Nếu cấu hình riêng chỉ tồn tại dưới dạng chỉnh tay trong UI hoặc `kubectl edit`, lần đồng bộ sau có thể xóa mất khác biệt đó.

Bài này xây dựng một cách biểu diễn rõ ràng: mỗi cluster có một bản ghi trong Git, chỉ ra revision workload đã duyệt và overlay tương ứng. ApplicationSet tạo Application từ các bản ghi ấy. Ta nâng cấp một cluster trước, giữ cluster còn lại ở phiên bản cũ, rồi kiểm chứng cả revision lẫn dữ liệu thực tế.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt revision của Git generator với revision workload của Application được sinh ra.
- Chọn cách ghim phù hợp cho Git, Helm chart và values ở repository khác.
- Tách phần cấu hình dùng chung khỏi khác biệt theo cluster bằng Kustomize hoặc Helm.
- Promotion từng cluster mà không đổi tên Application hay destination ngoài ý muốn.
- Xác minh cấu hình mong muốn, cấu hình thực tế và nguyên nhân `OutOfSync`.
- Hoàn tác phiên bản bằng thay đổi Git có thể truy vết.

Phạm vi thực hành là phân phối một ConfigMap không chứa bí mật. Nó giúp quan sát chính xác nội dung sau render và sau sync, nhưng không chứng minh tính sẵn sàng của một ứng dụng có Pod, Service hay cơ sở dữ liệu.

## 2. Ghim chính xác điều gì?

### 2.1. Git reference và mức ổn định

Với Application lấy manifest từ Git, `spec.source.targetRevision` là reference dùng để lấy nội dung nguồn.

| Giá trị | Hành vi dự kiến | Hệ quả vận hành |
| --- | --- | --- |
| `HEAD` hoặc tên nhánh | Theo đầu reference khi Argo CD làm mới nguồn | Commit tiếp theo có thể thay đổi desired state |
| Tag phát hành | Lấy commit mà tag trỏ tới | Cần chính sách bảo vệ tag; tag Git có thể bị di chuyển |
| Commit SHA đầy đủ | Lấy nội dung tại commit cụ thể | Promotion cần thay SHA trong cấu hình quản lý Application |

Ghim SHA giúp cố định nội dung Git của nguồn đó. Parameter override của Application vẫn là một đầu vào khác, nên không thể chỉ nhìn SHA rồi kết luận toàn bộ cấu hình đã cố định. Cơ chế theo dõi revision được mô tả trong [Tracking and Deployment Strategies của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Trong môi trường cần tái tạo chính xác, dùng SHA đầy đủ do Git trả về, lưu lịch sử xét duyệt và giữ commit còn truy xuất được trên server. Không nhập một chuỗi trông giống SHA để làm dữ liệu giả rồi chạy bài thực hành.

### 2.2. Revision của catalog khác revision của workload

ApplicationSet dùng Git file generator có thể đọc một repository catalog, trong khi Application con triển khai từ một repository workload khác.

```mermaid
flowchart LR
    A[Catalog tại commit C1] --> B[Git file generator]
    B --> C[Application east]
    B --> D[Application west]
    E[Workload commit W1] --> C
    E --> D
    C --> F[Overlay east tới cluster east]
    D --> G[Overlay west tới cluster west]
```

| Trường | Chọn nội dung nào? | Ví dụ trong bài |
| --- | --- | --- |
| `generators[].git.revision` | Các file catalog dùng làm tham số sinh Application | `C1`, rồi `C2` |
| `template.spec.source.targetRevision` sau render | Manifest workload mà từng Application triển khai | East dùng `W2`, west vẫn `W1` |
| `template.spec.source.path` sau render | Thư mục manifest hoặc overlay trong workload revision đó | `apps/demo/overlays/east` |
| `template.spec.destination` sau render | Cluster và namespace đích | API server east, `mc-pin-lab` |

Git file generator đọc dữ liệu JSON/YAML rồi cung cấp tham số cho template. Nó không tự suy ra rằng revision của catalog cũng phải là revision của workload. Trong mô hình này, hai repository và hai vòng xét duyệt được quản lý độc lập. Xem [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

Nếu catalog được ghim ở `C1`, việc merge một file cluster mới lên nhánh chính **chưa làm ApplicationSet nhìn thấy file ấy**. Muốn dùng catalog `C2`, phải cập nhật cả pin của generator trong cấu hình ApplicationSet đang được quản lý.

### 2.3. Một revision không khóa mọi đầu vào

Có thể diễn đạt đầu ra mong muốn như sau:

```text
manifest = render(nguồn, revision, path, values/patches, renderer, API capabilities)
```

Cùng SHA gốc vẫn chưa đủ để tái tạo toàn bộ đầu ra nếu một dependency từ xa còn theo nhánh, chart có dependency không được quản lý ổn định, hoặc tùy chọn render thay đổi. Hãy ghi nhận phiên bản công cụ, build options và các nguồn phụ trong hồ sơ phát hành.

Image trong workload là một lớp riêng. Một tag như `latest` có thể trỏ sang nội dung khác dù YAML trong Git không đổi; image digest giúp chỉ định nội dung image cụ thể. Khi mở rộng bài sang Deployment, quản lý digest cùng cấu hình phát hành. Xem [Container images của Kubernetes](https://kubernetes.io/docs/concepts/containers/images/).

## 3. Cấu hình khác nhau không nhất thiết là drift

Giả sử hai cluster đều chạy bản phát hành `v1`, nhưng có cấu hình sau:

| Thuộc tính | East | West | Cách quản lý |
| --- | --- | --- | --- |
| Tên ConfigMap | `cluster-config` | `cluster-config` | Phần dùng chung |
| Namespace | `mc-pin-lab` | `mc-pin-lab` | Bản ghi destination |
| `release` | `v1` | `v1` | Base của workload |
| `region` | `east` | `west` | Overlay của từng cluster |
| `featureMode` | `standard` | `isolated` | Overlay của từng cluster |
| `apiTimeout` | `5s` | `10s` | Overlay của từng cluster |

East và west có thể cùng `Synced` dù nội dung ConfigMap khác nhau, vì mỗi Application so sánh với đầu ra nguồn của chính nó. Ngược lại, east có thể bị drift nếu ai đó sửa `region` thành `west` trên cluster east.

Định danh tài nguyên cần bao gồm cả cluster. Hai ConfigMap cùng group/kind/namespace/name trên hai cluster khác nhau là hai đối tượng riêng. Đừng thêm hậu tố ngẫu nhiên vào tên Application sau mỗi lần phát hành; giữ identity ổn định và thay revision hoặc cấu hình trong nguồn.

Nên xác định chủ sở hữu cho mỗi loại giá trị:

- Nhóm phát triển quản lý cấu trúc manifest và mặc định hợp lệ.
- Nhóm vận hành quản lý thông số khu vực, kết nối, năng lực và chính sách từng cluster.
- Người phê duyệt phát hành quản lý revision được phép triển khai tại từng nơi.

Đây là phân công tham khảo cho mô hình trong bài. Quyền thực tế cần được thể hiện bằng branch protection, review và quyền Argo CD, thay vì chỉ ghi trong quy ước.

## 4. Chuẩn bị thực hành

### 4.1. Điều kiện và tên sử dụng

Cần một Argo CD đã có ApplicationSet controller, hai cluster lab đã được đăng ký, kết nối TLS/RBAC hoạt động và hai repository Git mà Argo CD đọc được. Bài không thực hiện đăng ký lại cluster hoặc thay credential.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Kubernetes context chứa Argo CD | `mgmt-lab` |
| Namespace cài Argo CD | `argocd` |
| Argo CD CLI context | `lab-control` |
| Kubernetes context cluster east | `lab-east` |
| Kubernetes context cluster west | `lab-west` |
| API server east | `https://api.lab-east.example:6443` |
| API server west | `https://api.lab-west.example:6443` |
| Workload repository | `https://git.example.com/platform/demo-config.git` |
| Catalog repository | `https://git.example.com/platform/fleet-catalog.git` |

Thay các URL/context bằng giá trị thực của lab. Hai API server phải ánh xạ đúng hai cluster khác nhau và khớp thông tin đăng ký trong Argo CD. URL không phải credential; không đặt token, kubeconfig hoặc mật khẩu vào catalog.

Các lệnh bên dưới dùng cú pháp PowerShell. Cờ `kubectl --context` chọn Kubernetes context; cờ `argocd --argocd-context` chọn kết nối Argo CD CLI. Hai loại context không dùng thay cho nhau.

Kiểm tra đích trước khi tạo tài nguyên:

```powershell
kubectl --context mgmt-lab -n argocd get applicationsets.argoproj.io
argocd cluster list --argocd-context lab-control
kubectl --context lab-east get namespaces
kubectl --context lab-west get namespaces
```

Các lệnh Kubernetes từ máy bạn chỉ kiểm tra đường truy cập của máy bạn. Việc Argo CD triển khai được còn phụ thuộc kết nối và quyền của controller tới từng cluster.

Chỉ dùng hai cluster thử nghiệm. Các tên Application, AppProject, ApplicationSet và namespace sau đây phải chưa thuộc ứng dụng khác. Tạo namespace riêng trên từng cluster sau khi đã xác nhận context:

```powershell
kubectl --context lab-east create namespace mc-pin-lab
kubectl --context lab-west create namespace mc-pin-lab
```

Nếu namespace đã tồn tại, kiểm tra ownership và nội dung trước khi dùng lại. Không xóa namespace để làm cho lệnh mẫu chạy lại thành công.

### 4.2. Quy ước revision trong bài

Ta dùng các ký hiệu trong phần diễn giải:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `W1` | Commit workload có `release: v1` |
| `W2` | Commit workload có `release: v2` |
| `C1` | Commit catalog đặt east và west cùng dùng `W1` |
| `C2` | Commit catalog đặt east dùng `W2`, west dùng `W1` |
| `C3` | Commit catalog đặt cả hai cùng dùng `W2` |

Các ký hiệu này không phải Git reference để chép vào manifest. Trong YAML, chuỗi `REPLACE_WITH_WORKLOAD_COMMIT_SHA` và `REPLACE_WITH_CATALOG_COMMIT_SHA` phải được thay bằng SHA thật, đã push và Argo CD truy xuất được.

## 5. Xây workload có base và hai overlay

Trong repository `demo-config`, tạo cấu trúc:

```text
apps/demo/
├── base/
│   ├── kustomization.yaml
│   └── configmap.yaml
└── overlays/
    ├── east/
    │   ├── kustomization.yaml
    │   └── config-patch.yaml
    └── west/
        ├── kustomization.yaml
        └── config-patch.yaml
```

Kustomize tổ chức phần dùng chung thành base, rồi dùng overlay để tạo biến thể bằng tài nguyên bổ sung và patches. Ví dụ dưới đây dùng trường `patches`. Xem [Declarative Management Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

`apps/demo/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

`apps/demo/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cluster-config
  labels:
    learning.example.com/lab: mc-pin
data:
  release: "v1"
  region: "unset"
  featureMode: "unset"
  apiTimeout: "5s"
```

`apps/demo/overlays/east/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: config-patch.yaml
```

`apps/demo/overlays/east/config-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cluster-config
data:
  region: "east"
  featureMode: "standard"
  apiTimeout: "5s"
```

`apps/demo/overlays/west/kustomization.yaml` có cùng cấu trúc với east:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: config-patch.yaml
```

`apps/demo/overlays/west/config-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cluster-config
data:
  region: "west"
  featureMode: "isolated"
  apiTimeout: "10s"
```

Ở thư mục gốc repository workload, render để quan sát:

```powershell
kubectl kustomize apps/demo/overlays/east
kubectl kustomize apps/demo/overlays/west
```

Cả hai đầu ra phải có một ConfigMap `cluster-config`, cùng `release: v1` và đúng ba giá trị riêng trong bảng ở trên. `region: unset` không được còn lại trong overlay đã chọn. Các lệnh này chỉ render; chưa triển khai tài nguyên.

Commit và push các file theo quy trình của repository. Lấy SHA đầy đủ của commit vừa duyệt, gọi là `W1`:

```powershell
git rev-parse HEAD
```

Đảm bảo SHA này là commit chứa đủ cả hai overlay và Argo CD có thể fetch từ remote. Chỉ có commit ở máy cá nhân chưa đáp ứng điều kiện đó.

Application ở phần sau trỏ `source.path` tới overlay. Argo CD nhận diện Kustomize từ `kustomization.yaml`; không thêm `source.directory` để ép thư mục này thành nguồn plain YAML. Khả năng phát hiện và tùy chọn Kustomize được mô tả tại [Kustomize trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

## 6. Lập catalog và ApplicationSet

### 6.1. Hai bản ghi cluster

Trong repository `fleet-catalog`, trước tiên tạo hai file dưới `clusters/`.

`clusters/lab-east.yaml`:

```yaml
clusterKey: lab-east
destination:
  server: https://api.lab-east.example:6443
  namespace: mc-pin-lab
workload:
  revision: REPLACE_WITH_WORKLOAD_COMMIT_SHA
  path: apps/demo/overlays/east
```

`clusters/lab-west.yaml`:

```yaml
clusterKey: lab-west
destination:
  server: https://api.lab-west.example:6443
  namespace: mc-pin-lab
workload:
  revision: REPLACE_WITH_WORKLOAD_COMMIT_SHA
  path: apps/demo/overlays/west
```

Thay hai `revision` bằng cùng SHA `W1`, rồi commit và push catalog. Gọi commit catalog đó là `C1`. `clusterKey` chỉ dùng để tạo tên/label ổn định; địa chỉ triển khai nằm trong `destination.server`. Không đổi `clusterKey` khi chỉ muốn nâng phiên bản.

Giữ các file bootstrap dưới thư mục `bootstrap/`, ngoài pattern `clusters/*.yaml`. Đây là dữ liệu điều khiển đã được phê duyệt, không phải một bản ghi cluster.

### 6.2. Giới hạn AppProject cho lab

Tạo `bootstrap/mc-pin-project.yaml` trong catalog repository, thay URL bằng giá trị thật:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: mc-pin
  namespace: argocd
spec:
  description: Lab ghim revision va overlay cho hai cluster
  sourceRepos:
    - https://git.example.com/platform/demo-config.git
  destinations:
    - server: https://api.lab-east.example:6443
      namespace: mc-pin-lab
    - server: https://api.lab-west.example:6443
      namespace: mc-pin-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project này chỉ cho Application con lấy workload từ repository nêu trên, tới hai destination và quản lý ConfigMap. Nó không cho phép Application con quản lý Namespace, nên namespace đã được chuẩn bị riêng. AppProject hỗ trợ hạn chế nguồn, destination và loại tài nguyên; xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Repository catalog được Git generator đọc qua cấu hình truy cập repository của Argo CD. Nếu repository riêng tư, cấu hình credential phù hợp cho cả catalog và workload. Không thêm repository catalog vào `sourceRepos` chỉ để cho phép generator: danh sách đó kiểm soát nguồn của Application con, vốn đang là workload repository.

### 6.3. Sinh Application với revision riêng

Tạo `bootstrap/mc-pin-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: mc-pin-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://git.example.com/platform/fleet-catalog.git
        revision: REPLACE_WITH_CATALOG_COMMIT_SHA
        files:
          - path: clusters/*.yaml
  template:
    metadata:
      name: 'mc-pin-{{ .clusterKey }}'
      labels:
        learning.example.com/fleet: mc-pin-lab
        learning.example.com/cluster: '{{ .clusterKey }}'
    spec:
      project: mc-pin
      source:
        repoURL: https://git.example.com/platform/demo-config.git
        targetRevision: '{{ .workload.revision }}'
        path: '{{ .workload.path }}'
      destination:
        server: '{{ .destination.server }}'
        namespace: '{{ .destination.namespace }}'
      syncPolicy: {}
  syncPolicy:
    preserveResourcesOnDeletion: true
```

Thay generator `revision` bằng SHA catalog `C1`. Các trường nested trong file cluster được truy cập qua Go template như `.workload.revision`. `missingkey=error` giúp phát hiện thiếu khóa được template sử dụng, nhưng không xác nhận URL đúng, SHA tồn tại hay tên cluster được phê duyệt. Xem [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

Có hai `syncPolicy` ở hai cấp:

- `template.spec.syncPolicy: {}` không bật automated sync cho Application con. Bài dùng sync thủ công để quan sát promotion.
- `spec.syncPolicy.preserveResourcesOnDeletion: true` điều khiển việc giữ workload khi Application bị xóa theo vòng đời ApplicationSet. Nó không ngăn chỉnh sửa workload hay thay destination, cũng không thay thế việc kiểm tra finalizer thực tế trước thao tác xóa.

Hai cấp cấu hình được phân biệt trong [ApplicationSet Specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/).

File ApplicationSet chứa SHA `C1` có thể được commit ở một commit catalog sau đó. Không cần tạo một commit tự chứa chính SHA của nó: generator đang đọc các file `clusters/` tại `C1`, còn bootstrap manifest là cấu hình điều khiển tham chiếu tới snapshot đó.

## 7. Preview và triển khai W1

### 7.1. Kiểm tra Application được sinh ra

Từ thư mục gốc repository catalog, dùng CLI tương thích với server:

```powershell
argocd appset generate bootstrap/mc-pin-appset.yaml --argocd-context lab-control
```

Lệnh này dùng để xem Application được render từ ApplicationSet. Nó không phải lệnh sync workload; xem [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/). Không lấy các Application kết quả rồi apply riêng, vì ApplicationSet phải tiếp tục sở hữu cấu hình của chúng.

Đối chiếu toàn bộ output với bảng sau trước khi triển khai:

| Tên Application phải có | Source SHA | Source path | Server đích | Namespace |
| --- | --- | --- | --- | --- |
| `mc-pin-lab-east` | SHA thật của `W1` | `apps/demo/overlays/east` | API server east | `mc-pin-lab` |
| `mc-pin-lab-west` | SHA thật của `W1` | `apps/demo/overlays/west` | API server west | `mc-pin-lab` |

Output phải có đúng hai Application, project `mc-pin`, repository workload cố định và không bật automated sync. Dừng nếu có tên trùng, thiếu west, cả hai trỏ east, revision còn placeholder hoặc path không đúng overlay. YAML hợp lệ về cú pháp chưa xác nhận được những điều này.

### 7.2. Tạo cấu hình điều khiển trên management cluster

Với lab độc lập chưa có Application cha quản lý hai tài nguyên này, sau khi review có thể áp dụng:

```powershell
kubectl --context mgmt-lab -n argocd apply -f bootstrap/mc-pin-project.yaml
kubectl --context mgmt-lab -n argocd apply -f bootstrap/mc-pin-appset.yaml
```

Nếu nền tảng đã quản lý AppProject/ApplicationSet bằng GitOps, đưa các manifest vào đúng nguồn của Application cha rồi triển khai theo quy trình đó. Chỉ dùng một luồng sở hữu cấu hình, tránh việc sửa tay vừa bị Application cha ghi đè.

Chờ controller tạo Application và kiểm tra:

```powershell
kubectl --context mgmt-lab -n argocd get applicationsets.argoproj.io mc-pin-lab
kubectl --context mgmt-lab -n argocd get applications.argoproj.io -l learning.example.com/fleet=mc-pin-lab
```

Có thể đọc condition khi set không sinh đủ app:

```powershell
kubectl --context mgmt-lab -n argocd get applicationsets.argoproj.io mc-pin-lab -o jsonpath='{.status.conditions}'
```

Trước khi sync, đọc source và destination thực tế của từng Application. Ví dụ kiểm tra east bằng PowerShell:

```powershell
$eastApp = kubectl --context mgmt-lab -n argocd get application mc-pin-lab-east -o json | ConvertFrom-Json
[pscustomobject]@{
  Name = $eastApp.metadata.name
  Project = $eastApp.spec.project
  Repository = $eastApp.spec.source.repoURL
  TargetRevision = $eastApp.spec.source.targetRevision
  Path = $eastApp.spec.source.path
  Server = $eastApp.spec.destination.server
  Namespace = $eastApp.spec.destination.namespace
  Sync = $eastApp.status.sync.status
  ObservedRevision = $eastApp.status.sync.revision
}
```

Lặp lại cho `mc-pin-lab-west`. Trước sync đầu tiên, `OutOfSync` vì ConfigMap chưa tồn tại là điều phù hợp với bài. Nếu nguồn không render được, cần xử lý lỗi nguồn trước khi bàn đến drift.

### 7.3. Kiểm tra diff rồi sync từng Application

Làm mới và xem diff cho từng app:

```powershell
argocd app get mc-pin-lab-east --refresh --argocd-context lab-control
argocd app diff mc-pin-lab-east --argocd-context lab-control
argocd app get mc-pin-lab-west --refresh --argocd-context lab-control
argocd app diff mc-pin-lab-west --argocd-context lab-control
```

Diff có khác biệt thường trả exit code khác 0 để biểu thị khác biệt. Cần phân biệt kết quả đó với lỗi kết nối/render bằng nội dung thông báo. Với lab mới, chỉ mong đợi tạo một ConfigMap trên mỗi cluster. Nếu thấy xóa tài nguyên cũ, đổi namespace hoặc loại tài nguyên khác, dừng để kiểm tra ownership và nguồn.

Đặt biến bằng SHA `W1` thật rồi sync:

```powershell
$workloadW1 = 'REPLACE_WITH_WORKLOAD_COMMIT_SHA'
argocd app sync mc-pin-lab-east --revision $workloadW1 --argocd-context lab-control
argocd app wait mc-pin-lab-east --sync --timeout 120 --argocd-context lab-control
argocd app sync mc-pin-lab-west --revision $workloadW1 --argocd-context lab-control
argocd app wait mc-pin-lab-west --sync --timeout 120 --argocd-context lab-control
```

Không chạy khi biến còn placeholder. Revision truyền cho thao tác sync phải trùng revision đã duyệt trong Application. Nếu hết timeout, đọc trạng thái và lỗi thay vì lặp lại thao tác một cách tự động.

Xác minh tài nguyên trên từng cluster bằng context tường minh:

```powershell
kubectl --context lab-east -n mc-pin-lab get configmap cluster-config -o jsonpath='{.data}'
kubectl --context lab-west -n mc-pin-lab get configmap cluster-config -o jsonpath='{.data}'
```

Kết quả mong đợi:

```text
east: release=v1, region=east, featureMode=standard, apiTimeout=5s
west: release=v1, region=west, featureMode=isolated, apiTimeout=10s
```

Sau refresh, cả hai Application cần `Synced` với observed revision là SHA `W1`. Quan sát thêm operation đã hoàn tất và không có lỗi nguồn/permission. Chỉ nhìn thông báo lệnh sync được chấp nhận chưa xác nhận ConfigMap đã đến đúng cluster.

## 8. Promotion east trước, west sau

### 8.1. Tạo W2 nhưng chưa thay pin

Trong workload repository, chỉ đổi base:

```yaml
data:
  release: "v2"
  region: "unset"
  featureMode: "unset"
  apiTimeout: "5s"
```

Đây là phần `data` mới của `apps/demo/base/configmap.yaml`; giữ nguyên `apiVersion`, `kind`, metadata và hai overlay. Commit, review, push rồi ghi lại SHA đầy đủ `W2`.

Tại thời điểm này, cả hai Application vẫn ghim `W1`, nên việc xuất bản `W2` chưa tự đổi desired state của chúng. Muốn east nâng trước, thay bản ghi east trong catalog, không sửa trực tiếp Application được sinh ra.

### 8.2. Tạo C2 cho một cluster

Trong `clusters/lab-east.yaml`, đổi duy nhất `workload.revision` thành SHA `W2`. West giữ SHA `W1`. Commit và push hai trạng thái catalog hiện có; gọi commit mới là `C2`.

```text
Catalog C2
  lab-east: workload W2, overlay east, destination east
  lab-west: workload W1, overlay west, destination west
```

Tiếp theo cập nhật `generators[0].git.revision` trong `bootstrap/mc-pin-appset.yaml` từ SHA `C1` sang SHA `C2`, rồi review cấu hình điều khiển này. Nếu chỉ sửa catalog mà quên bước này, generator vẫn đọc snapshot `C1`.

Render lại bằng `argocd appset generate`. So với trạng thái trước, kết quả chỉ được đổi source revision của `mc-pin-lab-east` sang `W2`. Cần xác nhận:

- Tập tên Application vẫn đúng hai tên ban đầu, không có thêm/xóa Application.
- Hai destination, namespace, project và source repository giữ đúng giá trị đã duyệt.
- East vẫn chọn overlay east; west vẫn chọn overlay west.
- West tiếp tục dùng SHA `W1`.

Sau đó triển khai bản ApplicationSet mới bằng đúng luồng đã dùng ở bước bootstrap. Với lab độc lập:

```powershell
kubectl --context mgmt-lab -n argocd apply -f bootstrap/mc-pin-appset.yaml
```

Chờ ApplicationSet controller cập nhật `spec.source.targetRevision` của east thành `W2`. Việc controller sửa Application và việc application controller sync workload là hai bước khác nhau. Vì chưa bật automated sync, ConfigMap east chưa đổi chỉ do Application vừa nhận revision mới.

### 8.3. Xác minh diff và triển khai east

Đọc lại spec của hai Application, rồi refresh và diff:

```powershell
argocd app get mc-pin-lab-east --refresh --argocd-context lab-control
argocd app diff mc-pin-lab-east --argocd-context lab-control
argocd app get mc-pin-lab-west --refresh --argocd-context lab-control
argocd app diff mc-pin-lab-west --argocd-context lab-control
```

Ở trạng thái lab không bị chỉnh tay:

| Application | Desired revision | Dữ liệu live trước sync | Kết quả dự kiến |
| --- | --- | --- | --- |
| East | `W2` | `release=v1` | `OutOfSync`, diff chỉ `release` thành `v2` |
| West | `W1` | `release=v1` | `Synced`, không có diff workload |

Đặt SHA `W2` thật rồi sync east:

```powershell
$workloadW2 = 'REPLACE_WITH_NEW_WORKLOAD_COMMIT_SHA'
argocd app sync mc-pin-lab-east --revision $workloadW2 --argocd-context lab-control
argocd app wait mc-pin-lab-east --sync --timeout 120 --argocd-context lab-control
kubectl --context lab-east -n mc-pin-lab get configmap cluster-config -o jsonpath='{.data}'
kubectl --context lab-west -n mc-pin-lab get configmap cluster-config -o jsonpath='{.data}'
```

East phải có `release=v2`, west vẫn `release=v1`; cả hai vẫn giữ đúng `region`, `featureMode`, `apiTimeout` của mình. Sau refresh, east có observed revision `W2`, west có observed revision `W1`.

Đây là trạng thái đội cluster cố ý chạy hai revision khác nhau. Không cần ép west thành `W2` chỉ để dashboard có cùng một SHA. Tiêu chí chấp nhận là từng cluster khớp bản ghi đã được duyệt của chính nó.

Với workload thật, bước quan sát còn cần kiểm tra rollout, readiness, hành vi nghiệp vụ và chỉ số lỗi tại east trước khi chuyển west. Một ConfigMap `Synced` không cung cấp bằng chứng cho các tiêu chí ấy.

### 8.4. Promotion west sau khi chấp nhận east

Đổi `workload.revision` của west sang `W2`, tạo catalog commit `C3`, cập nhật generator pin sang `C3`, preview và triển khai ApplicationSet. Chờ spec của west thành `W2`, xem diff rồi sync riêng west với SHA đó.

Không đổi overlay west thành overlay east trong thao tác promotion. Mục tiêu là nâng cùng phiên bản workload và giữ khác biệt cấu hình đã được phê duyệt.

Có thể lưu một bảng chứng cứ phát hành trong hệ thống review:

| Thời điểm | Catalog pin | East desired/observed | West desired/observed | Kết luận |
| --- | --- | --- | --- | --- |
| Ban đầu | `C1` | `W1 / W1` | `W1 / W1` | Cả hai ở v1 |
| East hoàn tất | `C2` | `W2 / W2` | `W1 / W1` | East v2, west v1 theo kế hoạch |
| West hoàn tất | `C3` | `W2 / W2` | `W2 / W2` | Cả hai ở v2, overlay vẫn riêng |

Trong hồ sơ thật, thay các ký hiệu bằng SHA đầy đủ, liên kết review và kết quả kiểm tra. Desired và observed phải được đọc tại thời điểm phù hợp, sau khi controller đã xử lý thay đổi.

## 9. Rollback có giữ được cấu hình riêng không?

Giả sử east gặp vấn đề ở `W2`. Tạo commit catalog mới đặt east trở lại `W1`, giữ nguyên destination và path overlay east. Với west, giữ revision theo quyết định vận hành hiện tại; không suy ra rằng east rollback thì west cũng phải rollback.

Luồng thực hiện:

1. Đánh giá sự cố thuộc bản phát hành hay cấu hình riêng của east.
2. Tạo thay đổi catalog đặt revision east về SHA đã biết hoạt động, chẳng hạn `W1`.
3. Cập nhật pin generator tới commit catalog mới đó.
4. Preview, kiểm tra identity/destination và các giá trị sẽ render.
5. Triển khai ApplicationSet; chờ spec Application east cập nhật.
6. Xem diff và sync east với SHA đã phê duyệt cho rollback.
7. Kiểm tra nội dung live cùng tiêu chí sức khỏe/nghiệp vụ của workload thật.

Trong lab, quay east về `W1` phải trả `release=v1` và vẫn có `region=east`, `featureMode=standard`, `apiTimeout=5s`.

Rollback revision workload còn có thể khôi phục cả nội dung overlay ở revision cũ. Nếu overlay đã thay đổi giữa `W1` và `W2`, cần đọc diff để biết giá trị riêng nào cũng quay lại. Khi phải quay code cũ nhưng giữ cấu hình mới, nên tạo và duyệt một commit workload thể hiện chính xác tổ hợp đó.

Không chỉ dựa vào thao tác History/Rollback hoặc sửa `targetRevision` trên Application con rồi coi sự cố đã được xử lý bền vững. Cấu hình do ApplicationSet sinh ra sẽ tiếp tục theo catalog; nguồn quản lý ApplicationSet cũng có thể đối soát lại pin của generator. Cần sửa đúng nguồn đang sở hữu desired state.

Hoàn tác manifest không khôi phục dữ liệu ứng dụng, schema database hoặc nội dung volume. Trước rollback workload thật, kiểm tra khả năng tương thích dữ liệu và quy trình khôi phục riêng.

## 10. Áp dụng cùng nguyên tắc khi dùng Helm

### 10.1. Phân biệt chart version với Git SHA

| Dạng nguồn Helm | Trường chọn nguồn | `targetRevision` mang nghĩa gì? |
| --- | --- | --- |
| Chart trong Helm repository | `repoURL` và `chart` | Phiên bản chart, chẳng hạn `2.4.1` |
| Chart nằm trong Git | `repoURL` và `path` | Git reference/SHA chứa chart |

Với chart repository, chọn phiên bản chính xác thay vì range nếu muốn rollout theo từng cluster. Với chart trong Git, ghim SHA và quản lý các dependency mà chart dùng. Bảo đảm kho artifact và chính sách xuất bản không cho thay nội dung cùng version mà không kiểm soát.

Cấu hình theo cluster có thể dùng values file rõ ràng. Ví dụ dưới đây là một source cho chart giả định nằm tại `charts/demo` trong Git; phải tạo chart và các values tương ứng trước khi sử dụng:

```yaml
source:
  repoURL: https://git.example.com/platform/demo-helm.git
  targetRevision: REPLACE_WITH_HELM_GIT_COMMIT_SHA
  path: charts/demo
  helm:
    valueFiles:
      - values-common.yaml
      - values-east.yaml
```

West dùng `values-west.yaml`. Đường dẫn hai values file trong ví dụ là tương đối với thư mục chart. Đặt cluster-specific file sau file chung để các khóa riêng có ưu tiên cao hơn.

Thứ tự ưu tiên cấu hình Argo CD Helm là `parameters > valuesObject > values > valueFiles > values.yaml` của chart; trong nhiều `valueFiles`, file sau thắng khi trùng khóa. Vì vậy một `parameter` lưu trong Application có thể giải thích việc sửa values file mà đầu ra không đổi. Xem [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Chọn một chỗ sở hữu rõ ràng cho các giá trị quan trọng. Nếu bắt buộc có nhiều lớp override, review đầu ra manifest đã render, thay vì suy kết quả từ một file riêng lẻ. Không bật `ignoreMissingValueFiles` để bỏ qua việc thiếu một values file bắt buộc của cluster; việc âm thầm dùng mặc định có thể đưa cấu hình sai vào production.

### 10.2. Chart và values ở hai repository

Khi dùng `spec.sources`, cần ghim từng nguồn liên quan. Ví dụ minh họa, không phải phần mở rộng chạy ngay của lab ConfigMap:

```yaml
sources:
  - repoURL: https://charts.example.com
    chart: demo
    targetRevision: "2.4.1"
    helm:
      valueFiles:
        - $clusterValues/common/demo.yaml
        - $clusterValues/clusters/lab-east/demo.yaml
  - repoURL: https://git.example.com/platform/helm-values.git
    targetRevision: REPLACE_WITH_VALUES_COMMIT_SHA
    ref: clusterValues
```

`$clusterValues` ánh xạ tới repository có `ref: clusterValues` và bắt đầu từ root repository ấy. Nguồn values không có `path` trong ví dụ nên chỉ cung cấp values. Khi khai báo `sources`, trường `source` đơn bị bỏ qua. Xem [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Một hồ sơ phát hành Helm kiểu này cần ghi nhận ít nhất chart version và values commit cho mỗi cluster. Nếu Application được sinh từ catalog, còn có catalog commit chọn hai đầu vào đó. Ghim chart `2.4.1` trong khi values vẫn theo `main` chưa cố định cấu hình của cluster.

Không dùng nhiều source để đặt toàn bộ đội cluster vào một Application. Mô hình trong bài vẫn là một Application cho một đích cluster; ApplicationSet quản lý tập Application.

## 11. Chẩn đoán những tình huống dễ nhầm

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Commit W2 đã push nhưng cả hai vẫn W1 | `spec.source.targetRevision` của từng Application | Nếu pin vẫn W1 thì đúng hành vi; tạo promotion qua catalog |
| Catalog mới đã merge nhưng Application không đổi | `generators[].git.revision` của ApplicationSet live | Đổi pin tới catalog commit mới theo luồng sở hữu cấu hình |
| Generator pin đúng nhưng spec Application vẫn cũ | Condition ApplicationSet, quyền controller và chính sách cho phép update | Xử lý lỗi reconcile; kiểm tra có chính sách `create-only` hoặc trường bị ignore |
| East nhận cấu hình west | `source.path`, values files và nội dung render tại SHA thực | Sửa bản ghi/overlay đúng nguồn; không che bằng ignore diff |
| Application báo không tìm thấy path | Path có tồn tại trong chính revision được ghim không? | Commit cả overlay trước, dùng SHA chứa đủ file và đúng chữ hoa/thường |
| Revision không resolve được | SHA đã có trên remote, repository URL và quyền đọc | Khôi phục khả năng truy cập hoặc chọn revision hợp lệ; không đổi tùy tiện sang HEAD |
| Sync đi nhầm cluster | Application live có đúng `destination.server` và cluster registration không? | Dừng sync, sửa mapping có review và đánh giá tài nguyên đã tạo ở đích sai |
| Sửa values nhưng manifest không đổi | Các lớp override trong Application và nguồn values thực | Loại bỏ xung đột tại nguồn sở hữu, xác minh manifest cuối |
| Hai app cùng Synced nhưng dữ liệu khác nhau | Desired manifest riêng và catalog đã duyệt | Có thể là khác biệt hợp lệ; so sánh từng app với đúng nguồn |
| Cùng SHA nhưng output khác lần trước | Dependencies từ xa, renderer, build options và API capabilities | Xác định đầu vào thay đổi, cố định hoặc ghi nhận nó trong release |
| `region` bị sửa tay trên east | Diff live east so với overlay east | Khôi phục theo Git hoặc đề xuất thay đổi Git nếu đó là nhu cầu thật |

Nếu manifest có `metadata.namespace` hoặc Kustomize đặt namespace khác với `destination.namespace`, đừng giả định destination tự viết lại mọi namespace đã khai báo. Bài lab chủ động không gắn namespace trong base/overlay. Khi bổ sung namespace transformer hoặc chart, kiểm tra đầu ra và quyền project cho các namespace thực tế.

Nếu chỉ một cluster bị lỗi, so sánh đúng những đầu vào của cluster ấy: source revision, overlay, mapping đích, API hỗ trợ và khả năng kết nối. Việc cluster bên cạnh đang `Synced` không xác nhận cluster lỗi có cùng API, cùng quyền hoặc cùng cấu hình.

## 12. Quy tắc vận hành cho một đội cluster

Một catalog tốt cần giúp reviewer nhìn thấy thay đổi có phạm vi rõ ràng. Đối với mỗi bản ghi cluster, nên kiểm tra tên ổn định, server/namespace đúng, revision truy xuất được, overlay tồn tại và tập tài nguyên render phù hợp quyền của project. Khóa `missingkey=error` chỉ giải quyết phần thiếu tham số, không thay các kiểm tra này.

Tách thao tác đổi phiên bản khỏi thao tác chuyển destination khi có thể. Đổi destination là thay nơi quản lý tài nguyên, không phải một cách nâng cấp thông thường và cũng không tự giải quyết vòng đời tài nguyên ở cluster cũ.

Cấu hình bí mật cần có cơ chế quản lý riêng được nền tảng phê duyệt. Catalog, ConfigMap, values file và output diff trong bài đều dành cho dữ liệu không nhạy cảm. Trong workload thật, tránh đưa bí mật vào bằng override rồi để chúng xuất hiện trong Git, manifest render hoặc nhật ký pipeline.

Trong một lần promotion, bằng chứng có ích gồm bốn lớp:

1. Commit catalog được duyệt mô tả cluster nào dùng revision nào.
2. Application live có source, path và destination đúng sau reconcile.
3. Kết quả sync/observed revision phản ánh đúng revision đã chọn.
4. Tài nguyên và hành vi thực tế tại chính cluster đó đáp ứng tiêu chí chấp nhận.

Khi bật automated sync về sau, việc thay pin có thể dẫn tới thay đổi workload ngay sau khi hệ thống phát hiện khác biệt. Khi đó cần đưa thứ tự rollout và điều kiện dừng vào quy trình phát hành hoặc cơ chế rollout đã chọn. Việc ghim revision vẫn xác định nội dung được phép triển khai; nó không tự thiết kế lịch triển khai cho cả đội cluster.

## 13. Tự kiểm tra kết quả bài thực hành

Bài thực hành hoàn tất khi bạn chỉ ra được các bằng chứng sau:

- Ở `C1`, hai Application cùng ghim `W1`, nhưng mỗi nơi có đúng cấu hình riêng.
- Việc tạo `W2` không tự thay desired state khi Application vẫn ghim `W1`.
- Ở `C2`, chỉ east chuyển sang `W2`; west tiếp tục `W1`, không đổi destination hay overlay.
- Ở `C3`, west cũng sang `W2`, trong khi `region`, `featureMode`, `apiTimeout` vẫn theo từng cluster.
- Bạn giải thích được vì sao đổi workload SHA và đổi catalog SHA là hai thao tác khác nhau.
- Bạn có thể lập thay đổi rollback cho east mà không vô tình đổi west hoặc chọn lại destination.

Câu hỏi suy nghĩ: nếu east và west cùng dùng chart `2.4.1`, nhưng values repository của cả hai vẫn theo `main`, ta đã ghim đầy đủ cấu hình chưa? Nếu một overlay east mới chỉ có ở `W2`, việc chọn overlay đó cùng SHA `W1` sẽ cho kết quả gì? Những câu hỏi này giúp kiểm tra tính nhất quán của toàn bộ tổ hợp nguồn, revision và cấu hình đích.

## 14. Dọn lab theo ownership thực tế

Nếu giữ lab để thực hành tiếp, có thể để nguyên ConfigMap và hai Application. Nếu dọn, trước hết kiểm tra nguồn nào đang quản lý ApplicationSet/AppProject và ngừng việc tự tạo lại chúng qua nguồn đó.

Đọc Application, ownerReference và finalizer thực tế trước khi xóa. `preserveResourcesOnDeletion` trong manifest không thay cho việc kiểm tra live state, và cách gọi xóa có thể yêu cầu hành vi cascade khác nhau. Sau khi loại bỏ cấu hình điều khiển theo quy trình đã chọn, xác minh riêng Application nào còn tồn tại và ConfigMap nào còn trên từng cluster.

Chỉ xóa ConfigMap của lab khi đã chắc chắn đúng context, namespace, tên và label. Không xóa namespace, credential cluster hoặc tài nguyên dùng chung chỉ để dọn bài này. AppProject chỉ được loại bỏ sau khi không còn Application cần nó.