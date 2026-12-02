# Áp dụng App of Apps cho phạm vi bootstrap được quản trị

App of Apps dùng một Application để quản lý manifest của các Application khác. Một Application gốc có thể thiết lập tập ứng dụng nền tảng ban đầu cho cluster, còn mỗi Application con tiếp tục đối soát workload của mình. Cách tổ chức này hữu ích khi phạm vi bootstrap rõ ràng, số thành phần hữu hạn và nguồn cấu hình được nhóm quản trị kiểm soát.

Điểm quan trọng nhất là quyền: một thay đổi trong repository của Application cha có thể sửa project, nguồn và destination của Application con. Vì thế bootstrap cần được xem là cấu hình điều khiển hệ thống. Bài này xây dựng một root chỉ quản lý hai Application con, tách quyền workload khỏi quyền bootstrap và quan sát riêng từng tầng sync.

## 1. Khi nào dùng App of Apps?

Phù hợp khi bạn muốn:

- Khai báo một tập Application nền tảng có tên và phạm vi ổn định.
- Đưa việc thêm, sửa hoặc bỏ Application qua review của nhóm quản trị.
- Lưu cấu hình bootstrap có thể dựng lại, cùng revision nguồn và chính sách rõ ràng.
- Giữ vòng đời workload riêng cho từng Application thay vì gom tất cả tài nguyên vào một app.

Hướng dẫn Argo CD hiện giới thiệu ApplicationSet, đặc biệt cluster generator, cho nhiều tình huống bootstrap; App of Apps là một phương án khác. Khi cần sinh số lượng lớn Application từ inventory/cluster labels, nên đánh giá ApplicationSet. Bài này tập trung vào tập bootstrap nhỏ, được quản trị trực tiếp. Xem [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

App of Apps không cài được chính Argo CD từ một cluster chưa có controller bằng việc chỉ tạo root Application. Cần một bước khởi tạo ngoài vòng đối soát: cài Argo CD, chuẩn bị quyền/kết nối cần thiết, rồi tạo root. Nếu về sau dùng Argo CD để tự quản lý cài đặt của nó, đó là một phạm vi vận hành bổ sung cần kế hoạch phục hồi riêng.

## 2. Cây quản lý và hai tầng desired state

```mermaid
flowchart TD
    S[Người quản trị tạo root Application] --> R[Root Application]
    G[Repository bootstrap được bảo vệ] --> R
    R --> A[Application con A]
    R --> B[Application con B]
    W[Repository workload] --> A
    W --> B
    A --> X[Tài nguyên workload A]
    B --> Y[Tài nguyên workload B]
```

Trong cây này:

| Tầng | Desired state là gì? | Sync thay đổi điều gì? |
| --- | --- | --- |
| Root | Manifest `Application` của các app con | Tạo/sửa hoặc prune các Application được root quản lý |
| App con | Manifest Kubernetes của workload | Tạo/sửa hoặc prune tài nguyên workload |
| Runtime | Trạng thái controller/Pod/dịch vụ thực tế | Phụ thuộc workload, cluster và các controller tương ứng |

Sync root không có nghĩa là gọi sync đệ quy cho mọi app con. Nếu app con không bật automated sync, root có thể tạo Application con thành công trong khi workload vẫn chưa được triển khai.

Ngược lại, nếu app con bật automated sync, việc root thay source revision của nó có thể dẫn đến một lần triển khai workload sau đó. Đó là vòng đối soát của app con, với quyền, sync window và lỗi riêng.

Quan hệ cha–con là quan hệ quản lý manifest thông qua resource tracking của Argo CD. Không nên suy ra rằng nó luôn tương đương một chuỗi Kubernetes `ownerReferences` tự xóa mọi hậu duệ. Vòng đời xóa còn phụ thuộc pruning, finalizer và cách gọi thao tác xóa.

## 3. Phạm vi bootstrap phải được quản trị như thế nào?

### 3.1. Nguồn cha có ý nghĩa quyền quản trị

Tài liệu Argo CD xác định App of Apps là công cụ dành cho quản trị: khả năng tạo Application trong project tùy ý là năng lực quản trị, và project có quyền vào namespace cài Argo CD có quyền lực tương đương quản trị. Reviewer phải kiểm tra đặc biệt trường `spec.project` của app con. Xem [App Of Apps Pattern](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/#app-of-apps-pattern-alternative).

Hệ quả khi thiết kế:

- Chỉ người/bot tin cậy được ghi hoặc merge vào nguồn bootstrap được root sử dụng.
- Bảo vệ cả root manifest, child Application, pipeline tạo manifest và các file dùng để render chúng.
- Xem thay đổi `project`, `repoURL`, `targetRevision`, `path`, destination, sync policy và finalizer là thay đổi điều khiển.
- Không cho người dùng không tin cậy truyền trực tiếp project/destination/repository vào template bootstrap.
- Không đặt root ở một nhánh thử nghiệm mà pipeline không tin cậy có thể sửa.

Các biện pháp này cần được thực thi bằng quyền Git, review bắt buộc và chính sách nền tảng. Một nhãn `admin-only` hoặc tên thư mục `platform/` không tự tạo giới hạn quyền.

### 3.2. Project của cha và project của con có vai trò khác nhau

Trong lab:

| Project | Dùng cho | Destination được phép | Loại tài nguyên cho phép |
| --- | --- | --- | --- |
| `bootstrap-root-lab` | Root Application | Namespace `argocd` trên cluster lab | `argoproj.io/Application` |
| `bootstrap-workloads-lab` | Hai Application con | Namespace `bootstrap-managed-lab` | `ConfigMap` |

Project của root hạn chế nguồn và loại tài nguyên mà root trực tiếp quản lý. Nó **không kiểm tra thay bạn rằng mọi nội dung `spec` của một Application con đều an toàn**. Ví dụ, một manifest Application vẫn là đúng kind ngay cả khi trường project bên trong bị sửa sang project có quyền rộng hơn.

Project của workload giới hạn nguồn, destination và kind cho các app sử dụng nó. Không cấp cho project workload quyền vào namespace `argocd`. Xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Nếu tổ chức cần cơ chế bắt buộc theo tên Application, project được chọn hoặc destination bên trong Application con, bổ sung policy/admission và kiểm tra CI phù hợp. Danh sách kind trong AppProject không phải một policy kiểm tra toàn bộ nội dung lồng bên trong Custom Resource.

### 3.3. Một tài nguyên nên có một chủ sở hữu đối soát

Một Application con không nên đồng thời do root, một ApplicationSet và một công cụ apply khác sửa cùng các trường. Tương tự, tránh để hai app con quản lý cùng group/kind/namespace/name của workload.

Tên root, tên app con và source path cần ổn định. Đổi tên Application không phải cách nâng revision thông thường; nó có thể biến thay đổi cấu hình thành một lần thêm app mới và loại app cũ, kéo theo câu hỏi về ownership và xóa workload.

Giữ cây bootstrap nông khi có thể. Nhiều tầng root lồng nhau làm việc truy vết quyền, revision và ảnh hưởng xóa khó hơn. Một root cho một phạm vi quản trị rõ ràng thường dễ vận hành hơn một cây sâu chỉ để phản ánh sơ đồ tổ chức.

## 4. Thiết kế lab có phạm vi hẹp

### 4.1. Điều kiện

Cần một cluster lab đã cài Argo CD, CRD Application/AppProject hoạt động, Git repository truy cập được và tài khoản quản trị đủ quyền bootstrap. Bài không tạo cluster, đăng ký lại credential hay cài lại Argo CD.

Các giá trị minh họa:

| Thành phần | Giá trị |
| --- | --- |
| Kubernetes context | `gitops-lab` |
| Argo CD namespace | `argocd` |
| Argo CD CLI context | `lab-control` |
| Bootstrap repository | `https://git.example.com/platform/platform-bootstrap.git` |
| Workload repository | `https://git.example.com/platform/bootstrap-demo-workloads.git` |
| Root Application | `bootstrap-root-lab` |
| Child Application | `bootstrap-demo-a`, `bootstrap-demo-b` |
| Namespace workload | `bootstrap-managed-lab` |

Thay URL/context bằng giá trị thật của lab. `https://kubernetes.default.svc` trong các Application sẽ chọn cluster đang chạy Argo CD. Nếu dùng cluster từ xa, cần sửa destination và quyền project tương ứng.

Lab chỉ triển khai hai ConfigMap không chứa bí mật; không có Pod, database hoặc tài nguyên dùng chung cần xóa. Các tên phải chưa thuộc ứng dụng khác. Cờ `kubectl --context` chọn Kubernetes context, còn `argocd --argocd-context` chọn kết nối CLI Argo CD.

Kiểm tra môi trường:

```powershell
kubectl --context gitops-lab -n argocd get applications.argoproj.io
kubectl --context gitops-lab -n argocd get appprojects.argoproj.io
argocd cluster list --argocd-context lab-control
```

Nếu dùng repository riêng tư, cấu hình quyền đọc cho cả hai repository bằng cơ chế nền tảng. Không đặt Git token, kubeconfig hoặc mật khẩu trong repository mẫu.

### 4.2. Tách ba vùng file

Bootstrap repository:

```text
platform-bootstrap/
├── seed/
│   ├── projects.yaml
│   └── root.yaml
└── roots/
    └── lab/
        ├── child-a.yaml
        └── child-b.yaml
```

Workload repository:

```text
bootstrap-demo-workloads/
└── workloads/
    ├── a/
    │   └── configmap.yaml
    └── b/
        └── configmap.yaml
```

Phân công:

- `seed/`: người quản trị khởi tạo project và root; root không đọc thư mục này.
- `roots/lab/`: root đọc đúng hai Application con; không chứa root tự quản lý chính nó.
- `workloads/a`, `workloads/b`: từng app con đọc tài nguyên của riêng mình.

Không trỏ root vào root repository rồi bật quét đệ quy để tự tìm mọi thứ. Điều đó có thể thu cả seed, workload hoặc file YAML không thuộc phạm vi bootstrap.

## 5. Tạo nguồn workload và ghim W1

Trong workload repository, `workloads/a/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: bootstrap-demo-a
  labels:
    learning.example.com/lab: managed-bootstrap
data:
  component: a
  release: v1
```

`workloads/b/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: bootstrap-demo-b
  labels:
    learning.example.com/lab: managed-bootstrap
data:
  component: b
  release: v1
```

Không gắn namespace trong hai manifest để app con dùng namespace đích đã chuẩn bị. Hai app quản lý hai ConfigMap khác tên, nên không tranh quyền cùng một tài nguyên.

Commit, review và push workload. Lấy SHA đầy đủ của commit đã duyệt từ remote, gọi là `W1`:

```powershell
git fetch origin
git rev-parse origin/main
```

Chạy trong đúng repository workload sau khi thay đổi đã merge. Trong manifest bên dưới, thay `REPLACE_WITH_WORKLOAD_COMMIT_SHA` bằng SHA thật `W1`. Không dùng ký hiệu `W1` như một branch giả hoặc chạy khi placeholder còn nguyên.

## 6. Khai báo hai Application con

Trong bootstrap repository, `roots/lab/child-a.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: bootstrap-demo-a
  namespace: argocd
  labels:
    learning.example.com/bootstrap: managed-lab
spec:
  project: bootstrap-workloads-lab
  source:
    repoURL: https://git.example.com/platform/bootstrap-demo-workloads.git
    targetRevision: REPLACE_WITH_WORKLOAD_COMMIT_SHA
    path: workloads/a
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: bootstrap-managed-lab
  syncPolicy: {}
```

`roots/lab/child-b.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: bootstrap-demo-b
  namespace: argocd
  labels:
    learning.example.com/bootstrap: managed-lab
spec:
  project: bootstrap-workloads-lab
  source:
    repoURL: https://git.example.com/platform/bootstrap-demo-workloads.git
    targetRevision: REPLACE_WITH_WORKLOAD_COMMIT_SHA
    path: workloads/b
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: bootstrap-managed-lab
  syncPolicy: {}
```

Thay cả hai revision bằng `W1` và URL bằng nguồn thật. Các thư mục là plain manifest; không đặt `Chart.yaml` hoặc `kustomization.yaml` vào đây khi đã chọn `source.directory`.

Có hai namespace cần phân biệt:

| Trường | Ý nghĩa |
| --- | --- |
| `metadata.namespace: argocd` của child Application | Nơi lưu đối tượng Application để Argo CD quản lý |
| `spec.destination.namespace: bootstrap-managed-lab` của child Application | Nơi app con triển khai ConfigMap |

Lab không khai báo resource deletion finalizer cho root hoặc app con, đồng thời không bật automated sync/prune. Điều này giúp quan sát từng bước, nhưng không phải một cơ chế ngăn mọi cách xóa. Trước khi dọn, vẫn phải đọc finalizer live và kiểm tra hành vi thao tác xóa được chọn.

Review rồi commit/push hai Application con. Gọi SHA bootstrap chứa các file này là `R1`.

## 7. Seed project và root Application

### 7.1. Hai project có quyền trực tiếp khác nhau

Tạo `seed/projects.yaml` trong bootstrap repository:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: bootstrap-root-lab
  namespace: argocd
spec:
  description: Root bootstrap duoc nhom quan tri so huu
  sourceRepos:
    - https://git.example.com/platform/platform-bootstrap.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: argocd
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: argoproj.io
      kind: Application
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: bootstrap-workloads-lab
  namespace: argocd
spec:
  description: Workload ConfigMap cua lab bootstrap
  sourceRepos:
    - https://git.example.com/platform/bootstrap-demo-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: bootstrap-managed-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project root chỉ cho root apply Application, không cho root trực tiếp tạo AppProject/Secret/Deployment. Đây là thu hẹp phạm vi trực tiếp của ví dụ; root vẫn thuộc miền quản trị vì nó có thể quản lý Application trong namespace Argo CD.

Project workload không có quyền tạo Application hay quản lý namespace `argocd`. Nó cũng không cho tạo Namespace, nên namespace lab được người quản trị chuẩn bị riêng.

### 7.2. Root đọc đúng path chứa app con

Tạo `seed/root.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: bootstrap-root-lab
  namespace: argocd
  labels:
    learning.example.com/bootstrap: root-lab
spec:
  project: bootstrap-root-lab
  source:
    repoURL: https://git.example.com/platform/platform-bootstrap.git
    targetRevision: REPLACE_WITH_BOOTSTRAP_COMMIT_SHA
    path: roots/lab
    directory:
      recurse: false
      include: '*.yaml'
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Thay `targetRevision` bằng SHA `R1`. Root không tự thay pin khi branch có commit mới; muốn dùng snapshot bootstrap mới phải cập nhật seed/root theo luồng quản trị. Ghim SHA cố định nội dung Git của nguồn đó; xem [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

`directory.recurse: false` và path hẹp giới hạn tập file được đọc. Chúng là lựa chọn nguồn render, không phải ACL đối với người có quyền sửa root. Directory source dành cho plain manifest; xem [Directory](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

`FailOnSharedResource=true` làm sync thất bại khi phát hiện tài nguyên đã do Application khác quản lý, giúp nhận ra xung đột ownership. Nó không thay thế quyền truy cập hoặc ngăn mọi công cụ bên ngoài sửa tài nguyên. Xem [Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

Commit chứa `seed/root.yaml` có thể nằm sau `R1`. Không có yêu cầu tạo một commit biết trước SHA của chính nó: root sẽ đọc `roots/lab` tại `R1`, còn file seed chỉ tham chiếu snapshot đã tồn tại ấy.

## 8. Bootstrap và kiểm tra root trước khi sync

### 8.1. Tạo phần seed được phê duyệt

Sau khi xác nhận namespace workload chưa thuộc hệ thống khác:

```powershell
kubectl --context gitops-lab create namespace bootstrap-managed-lab
```

Nếu namespace đã tồn tại, kiểm tra ownership và nội dung trước khi dùng. Không xóa namespace để lệnh mẫu chạy lại được.

Từ thư mục gốc bootstrap repository, sau khi review file seed:

```powershell
kubectl --context gitops-lab -n argocd apply -f seed/projects.yaml
kubectl --context gitops-lab -n argocd apply -f seed/root.yaml
```

Đây là bước khởi tạo do quản trị viên thực hiện. Nếu tổ chức đã có công cụ sở hữu các project/root, đưa thay đổi vào luồng đó; không đồng thời dùng hai công cụ đối soát cùng tài nguyên.

Ở thời điểm này root tồn tại, nhưng chưa cần có app con. Root chưa bật automated sync. Đọc spec live:

```powershell
$root = kubectl --context gitops-lab -n argocd get application bootstrap-root-lab -o json | ConvertFrom-Json
[pscustomobject]@{
  Project = $root.spec.project
  Repository = $root.spec.source.repoURL
  Revision = $root.spec.source.targetRevision
  Path = $root.spec.source.path
  Server = $root.spec.destination.server
  Namespace = $root.spec.destination.namespace
  Finalizers = ($root.metadata.finalizers -join ',')
}
```

Kết quả phải là root project, bootstrap repository, SHA `R1`, path `roots/lab`, destination namespace `argocd`. Nếu giá trị khác, sửa qua nguồn đang sở hữu root trước khi tiếp tục.

### 8.2. Kiểm tra manifest root sẽ áp dụng

```powershell
argocd app get bootstrap-root-lab --refresh --argocd-context lab-control
argocd app manifests bootstrap-root-lab --argocd-context lab-control
argocd app diff bootstrap-root-lab --argocd-context lab-control
```

Output manifest phải có đúng hai đối tượng `Application`:

| Tên | Namespace đối tượng | Project con | Workload revision | Workload path |
| --- | --- | --- | --- | --- |
| `bootstrap-demo-a` | `argocd` | `bootstrap-workloads-lab` | `W1` thật | `workloads/a` |
| `bootstrap-demo-b` | `argocd` | `bootstrap-workloads-lab` | `W1` thật | `workloads/b` |

Cả hai cùng destination namespace `bootstrap-managed-lab`, không bật auto-sync và không có finalizer trong manifest mẫu. Root output không được chứa root, AppProject, Secret, Namespace hay ConfigMap.

Nếu diff báo xóa hoặc sửa Application đã có từ trước, dừng để xác định ownership. Lab mới chỉ mong đợi thêm hai app con. Một exit code báo có diff cần được phân biệt với lỗi render/kết nối bằng nội dung thông báo.

## 9. Sync root và sync con là hai bước

### 9.1. Root tạo Application con

Đặt SHA bootstrap `R1` thật và bắt đầu operation:

```powershell
$bootstrapR1 = 'REPLACE_WITH_BOOTSTRAP_COMMIT_SHA'
argocd app sync bootstrap-root-lab --revision $bootstrapR1 --async --argocd-context lab-control
kubectl --context gitops-lab -n argocd get applications.argoproj.io -l learning.example.com/bootstrap=managed-lab
```

Không chạy khi biến còn placeholder. `--async` trả quyền điều khiển sau khi yêu cầu sync được gửi; nó không phải bằng chứng operation thành công. Chờ xuất hiện đúng hai app con rồi đọc lại root và từng app:

```powershell
argocd app get bootstrap-root-lab --refresh --argocd-context lab-control
argocd app get bootstrap-demo-a --refresh --argocd-context lab-control
argocd app get bootstrap-demo-b --refresh --argocd-context lab-control
```

Trong môi trường chưa có custom health cho Application, root có thể hoàn tất sync trong khi hai child Application `OutOfSync` vì ConfigMap chưa tồn tại. Nếu nền tảng đã có custom health/gate chờ app con, operation root có thể vẫn đang chờ. Đọc nguyên nhân và tiếp tục sync con theo chính sách đã thiết kế; không gỡ health check toàn hệ thống chỉ để lab hiển thị hoàn tất.

Trước khi sync con, xác nhận spec live của từng app vẫn đúng project/repository/revision/path/destination như manifest đã review. Ví dụ:

```powershell
$child = kubectl --context gitops-lab -n argocd get application bootstrap-demo-a -o json | ConvertFrom-Json
[pscustomobject]@{
  Name = $child.metadata.name
  Project = $child.spec.project
  Revision = $child.spec.source.targetRevision
  Path = $child.spec.source.path
  Namespace = $child.spec.destination.namespace
  Sync = $child.status.sync.status
  Operation = $child.status.operationState.phase
}
```

Lặp lại với `bootstrap-demo-b`. Label chỉ giúp tìm đúng tập app; nó không xác nhận nguồn và destination bên trong các app đó.

### 9.2. App con triển khai workload

Xem diff riêng từng app. Đầu ra được phép chỉ tạo ConfigMap tương ứng:

```powershell
argocd app diff bootstrap-demo-a --argocd-context lab-control
argocd app diff bootstrap-demo-b --argocd-context lab-control
```

Đặt SHA workload `W1` thật rồi sync:

```powershell
$workloadW1 = 'REPLACE_WITH_WORKLOAD_COMMIT_SHA'
argocd app sync bootstrap-demo-a --revision $workloadW1 --argocd-context lab-control
argocd app wait bootstrap-demo-a --sync --timeout 120 --argocd-context lab-control
argocd app sync bootstrap-demo-b --revision $workloadW1 --argocd-context lab-control
argocd app wait bootstrap-demo-b --sync --timeout 120 --argocd-context lab-control
```

Nếu có timeout, kiểm tra condition và operation thực tế thay vì tự động lặp sync. Với ConfigMap lab, xác nhận dữ liệu:

```powershell
kubectl --context gitops-lab -n bootstrap-managed-lab get configmap bootstrap-demo-a -o jsonpath='{.data}'
kubectl --context gitops-lab -n bootstrap-managed-lab get configmap bootstrap-demo-b -o jsonpath='{.data}'
```

Kết quả phải có `component=a, release=v1` và `component=b, release=v1`. Refresh lại cả root và hai app con, đọc trạng thái operation. Bootstrap chỉ được coi là hoàn thành khi đúng hai app đã có spec được duyệt, từng app đã sync workload đúng revision và dữ liệu live đúng nơi.

Không cần bật một lệnh sync theo label cho cả tập để hoàn thành lab. Sync đích danh giúp quan sát và kiểm soát hai tầng. Khi dùng automation theo selector sau này, phải xác minh tập tên app được chọn trước thao tác.

## 10. Thay đổi workload qua hai tầng revision

### 10.1. Root pin và workload pin độc lập

| Ký hiệu | Repository | Nội dung được cố định |
| --- | --- | --- |
| `R1`, `R2` | Bootstrap | Manifest Application con, gồm source/path/project/destination/policy |
| `W1`, `W2` | Workload | Manifest ConfigMap hoặc workload mà app con triển khai |

Root đọc bootstrap `R1` không có nghĩa app con phải lấy workload `R1`. Root pin kiểm soát bản khai Application; child pin kiểm soát nội dung workload. Đổi một lớp mà quên lớp kia là nguyên nhân phổ biến của việc “đã merge nhưng chưa thấy thay đổi”.

### 10.2. Nâng A, giữ B ở W1

Trong workload repository, chỉ đổi ConfigMap A:

```yaml
data:
  component: a
  release: v2
```

Giữ nguyên metadata và ConfigMap B. Review, commit, push rồi ghi lại SHA workload mới `W2`. Vì A/B vẫn ghim `W1`, xuất bản `W2` chưa làm chúng chọn revision mới.

Trong bootstrap repository, sửa `roots/lab/child-a.yaml`:

```yaml
spec:
  source:
    targetRevision: REPLACE_WITH_WORKLOAD_COMMIT_W2
```

Đây chỉ là trường cần thay trong file đầy đủ, không phải manifest riêng để apply. Giữ nguyên mọi trường khác của A, và giữ B tại `W1`. Review, commit, push thay đổi bootstrap, gọi là `R2`.

Tiếp theo đổi pin trong `seed/root.yaml` sang SHA `R2`, review rồi triển khai root qua đúng luồng seed đang sở hữu nó. Chỉ merge `R2` lên branch mà không thay root pin sẽ không làm root rời `R1`.

Làm mới và xem manifest/diff root. Thay đổi được phép là revision của A từ `W1` sang `W2`; không có app thêm/xóa, không đổi project, repository, path, namespace hoặc server. Sau đó sync root với SHA `R2` thật:

```powershell
$bootstrapR2 = 'REPLACE_WITH_BOOTSTRAP_COMMIT_R2'
argocd app sync bootstrap-root-lab --revision $bootstrapR2 --async --argocd-context lab-control
```

Chờ `bootstrap-demo-a.spec.source.targetRevision` thành `W2` và xác nhận B vẫn `W1`. Vì app con chưa bật auto-sync, ConfigMap A chưa cần đổi ngay lúc spec của app vừa cập nhật.

Xem diff A: chỉ `release` từ v1 sang v2. Sync riêng A với SHA `W2` thật:

```powershell
$workloadW2 = 'REPLACE_WITH_WORKLOAD_COMMIT_W2'
argocd app sync bootstrap-demo-a --revision $workloadW2 --argocd-context lab-control
argocd app wait bootstrap-demo-a --sync --timeout 120 --argocd-context lab-control
```

Đọc lại hai ConfigMap. A phải v2, B vẫn v1. Bài lab không yêu cầu thay B chỉ để mọi app có cùng revision.

### 10.3. Hoàn tác cần sửa nguồn đang sở hữu cấu hình

Muốn A quay lại `W1`, tạo bootstrap commit mới đặt A về SHA `W1`, cập nhật root pin tới commit bootstrap mới, review/sync root, rồi review/sync A. Giữ B và các trường khác theo quyết định vận hành hiện tại.

Chỉ sửa trực tiếp Application A hoặc dùng History/Rollback ở A không cập nhật manifest mà root đang quản lý. Root có thể ghi lại cấu hình cũ của A trong lần sync sau. Nếu root có self-heal thì thay đổi live còn có thể bị khôi phục sớm hơn.

Với sự cố ảnh hưởng root pin, phải sửa luồng sở hữu seed/root. Với sự cố chỉ ở workload, vẫn cần phản ánh revision mong muốn trong manifest app con. Rollback manifest không khôi phục dữ liệu ứng dụng hay migration database.

## 11. Hiểu đúng health và thứ tự bootstrap

### 11.1. Root Synced chưa xác nhận workload Healthy

`Synced` của root mô tả việc các Application con có khớp manifest root hay không. Health của workload là kết quả đánh giá tài nguyên thuộc app con. Đây là hai câu hỏi khác nhau.

Argo CD đã bỏ health assessment mặc định cho `argoproj.io/Application` từ phiên bản 1.8. Nếu muốn root dùng health của app con để điều phối App of Apps, cần cấu hình health customization phù hợp. Tài liệu đưa ví dụ Lua phản ánh `status.health` của Application con; xem [Resource Health: Argo CD App](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#argocd-app).

Không suy ra rằng root đang xanh là toàn bộ workload đã sẵn sàng. Ngay cả khi đã có custom health, cần xét health đó có thuộc revision hiện tại hay dữ liệu cũ, app có đang OutOfSync không và operation mới đã được xử lý chưa.

Đối với hệ thống thật, tiêu chí hoàn tất bootstrap nên kiểm tra trực tiếp:

- Đúng tập Application con, đúng project/source/destination.
- Từng child đã xử lý desired revision được duyệt.
- Tài nguyên quan trọng và các controller phụ thuộc đã sẵn sàng.
- Kiểm tra chức năng tương ứng đã đạt, nếu bootstrap tạo thành phần có tác động runtime.

ConfigMap trong lab giúp quan sát dữ liệu và ownership, không đo readiness của một dịch vụ.

### 11.2. Sync wave ở root không tự trở thành dependency graph workload

Có thể thêm annotation wave vào một manifest Application con:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "10"
```

Nếu A ở wave `0`, B ở wave `10`, root sẽ xử lý chúng theo thứ tự wave trong operation của root. Điều này sắp xếp tài nguyên Application mà root đang quản lý. Nó không tự gửi thao tác sync cho một app con đang manual, và không tự xác nhận controller bên trong A đã xử lý mọi custom resource.

Muốn dùng wave để chờ bootstrap theo tầng, cần thiết kế cả chính sách sync con và health gate có ý nghĩa. Nếu gate chờ A sẵn sàng trong khi A không được phép tự sync và không có người/automation sync A, root có thể chờ mãi. Xem [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Ví dụ operator/CRD:

1. Cài CRD và operator theo quyền đã duyệt.
2. Kiểm tra CRD được phục vụ, operator/webhook sẵn sàng.
3. Chỉ sau đó triển khai Custom Resource phụ thuộc.

Chỉ tạo Application operator trước Application Custom Resource không chứng minh bước 2 đã hoàn tất. Các tùy chọn bỏ qua dry-run cho CRD chưa có cũng không làm operator trở nên sẵn sàng. Bài lab không dùng waves hoặc sửa `argocd-cm`; nó quan sát và sync từng app rõ ràng.

## 12. Chính sách tự động hóa phải tách theo tầng

| Cấu hình | Điều khiển phạm vi nào? | Ví dụ hệ quả |
| --- | --- | --- |
| Auto-sync của root | Các tài nguyên Application con | Thay manifest child có thể được root áp dụng tự động |
| Prune của root | Application không còn trong desired state root | App con bị loại khỏi tập quản lý có thể bị xóa |
| Auto-sync của child | Workload của child | Revision mới được chọn có thể được triển khai tự động |
| Prune của child | Workload không còn trong desired state child | ConfigMap/Deployment bị bỏ khỏi nguồn có thể bị xóa |
| Self-heal của root | Drift ở manifest Application con | Sửa tay child có thể bị root khôi phục |
| Self-heal của child | Drift ở tài nguyên workload | Sửa tay ConfigMap có thể bị child khôi phục |

Bật auto-sync cho root không đồng thời bật auto-sync cho child. Tương tự, tắt auto-sync của child không dừng root sửa spec child. Chính sách automated sync được mô tả trong [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Nếu cần một chế độ xử lý sự cố tạm thời, xác định rõ có phải tạm dừng root, child hay cả hai. Một thay đổi tạm ở child có thể bị root đối soát lại. Việc dùng ignore differences để cho phép sửa trường nào đó cần có phạm vi, chủ sở hữu và cách khôi phục rõ ràng; không nên ignore toàn bộ `spec` để làm root luôn Synced.

Các chính sách prune và `allowEmpty` của automated sync không phải một khóa an toàn cho mọi đường xóa. Manual sync có prune, thao tác xóa Application và finalizer là những cơ chế cần xem riêng.

## 13. Vòng đời xóa có thể đi qua nhiều tầng

### 13.1. Ba hành động khác nhau

1. **Bỏ file child khỏi Git:** thay đổi tập desired resources của root.
2. **Prune/xóa đối tượng child Application:** gỡ app con ở Kubernetes/Argo CD.
3. **Xóa workload của child:** có thể xảy ra do resource deletion finalizer hoặc thao tác riêng.

Một root không bật prune có thể vẫn nhìn thấy child thừa sau khi file bị bỏ. App con đó chưa biến mất chỉ vì không còn file trong Git.

Khi child Application bị xóa, finalizer `resources-finalizer.argocd.argoproj.io` yêu cầu Argo CD dọn tài nguyên do child quản lý. Nếu không có cơ chế cascade phù hợp, workload có thể vẫn còn. Root và child có finalizer riêng, nên phải xét cả hai tầng.

Các trường hợp khái quát, giả sử không có cơ chế GC/ownerReference khác làm thay đổi vòng đời:

| Thao tác và chính sách | Child Application | Workload của child |
| --- | --- | --- |
| Xóa root theo chế độ không cascade | Được giữ lại | Tiếp tục do child quản lý |
| Cascade root, child không có deletion finalizer | Có thể bị root xóa | Có thể còn lại, không còn child quản lý |
| Cascade root, child có deletion finalizer | Bị yêu cầu xóa | Child controller thực hiện dọn workload |
| Bỏ child khỏi Git nhưng chưa prune root | Vẫn có thể tồn tại | Child tiếp tục quản lý theo spec live |
| Prune child khỏi root | Child nhận yêu cầu xóa | Kết quả phụ thuộc finalizer/chính sách của child |

Đọc finalizer và inventory live trước thao tác. Đừng dựa vào việc file YAML ban đầu không có finalizer: công cụ hoặc người vận hành có thể đã thêm nó sau đó.

### 13.2. Cách gọi xóa có thể thay đổi hành vi

Theo tài liệu Argo CD, `argocd app delete APPNAME` mặc định thực hiện cascade; cờ `--cascade=false` chọn giữ lại tài nguyên được app quản lý. Khi yêu cầu cascade, CLI có thể thêm resource deletion finalizer tự động. Vì vậy không thể kết luận “manifest thiếu finalizer nên mọi lệnh xóa đều giữ workload”. Xem [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Kubernetes `--cascade=orphan` nói về owner references/garbage collection, không tự thay thế việc xử lý finalizer Argo CD. Nếu Application đang kẹt xóa, kiểm tra tài nguyên còn lại, quyền controller, kết nối cluster và lỗi thực tế trước khi bỏ finalizer.

Nếu muốn thêm chốt phê duyệt cho pruning/deletion ở một số tài nguyên, có thể đánh giá `Prune=confirm`/`Delete=confirm` theo phiên bản và quy trình vận hành. Đây là lựa chọn bổ sung, cần kiểm tra ở đúng tầng; không suy ra nó bảo vệ mọi tài nguyên hậu duệ. Xem [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

### 13.3. Retire một app cần là một thay đổi được review

Trước khi bỏ child A khỏi bootstrap:

- Xác định muốn giữ workload hay dọn workload.
- Liệt kê chính xác tài nguyên A quản lý và tài nguyên có dữ liệu cần giữ.
- Kiểm tra child A có finalizer, operation đang chạy hoặc policy bảo vệ nào không.
- Thay đổi nguồn root/pin theo quy trình, review diff phải chỉ tác động child A.
- Thực hiện bước prune/xóa đã chọn rồi xác minh cả Application và workload trên destination.

Không gộp việc thêm một thành phần mới và xóa hàng loạt thành phần cũ trong một PR bootstrap khó quan sát. Giữ phạm vi thay đổi đủ nhỏ để reviewer đánh giá được kết quả và cách phục hồi.

## 14. Chẩn đoán theo đúng tầng

| Hiện tượng | Kiểm tra | Cách hiểu/hướng xử lý |
| --- | --- | --- |
| Root tồn tại nhưng không có child | Root source/path/revision, diff, operation và quyền project | Có thể root chưa sync hoặc nguồn không render đúng |
| Root báo app con bị project từ chối | Root project có cho Application tại namespace Argo CD không? | Sửa chính sách quản trị có review, không chuyển sang project rộng tùy tiện |
| Child tồn tại nhưng không có ConfigMap | Child sync policy, diff và operation | Root tạo child chưa đồng nghĩa child đã sync workload |
| Root Synced, child ComparisonError | Repository/path/revision và credential của child | Root đã áp dụng manifest child; lỗi workload cần xử lý ở child/nguồn child |
| Root chờ trong wave | Health customization và trạng thái app ở wave trước | Kiểm tra gate có tiến triển được với sync policy hiện tại không |
| Sửa tay child rồi bị đổi lại | Root self-heal hoặc operation root mới | Sửa manifest/pin ở nguồn root đang sở hữu cấu hình |
| Đã push R2 nhưng root vẫn quản lý theo R1 | Pin live và luồng sở hữu `seed/root.yaml` | Cập nhật pin có review; branch mới không vượt qua pin SHA |
| Đã push W2 nhưng child vẫn W1 | Revision trong manifest child và root pin | Cập nhật đủ hai tầng theo kế hoạch promotion |
| Sync báo shared resource | Resource tracking và Application khác đang sở hữu | Giải quyết ownership, không tắt guard chỉ để áp dụng được |
| Xóa child nhưng nó xuất hiện lại | Child còn trong nguồn root; root auto-sync/self-heal | Retire qua nguồn quản lý trước khi xóa live |
| Root mất nhưng child vẫn chạy | Kiểu xóa root và finalizer đã dùng | Có thể đúng chế độ giữ tài nguyên; xác minh owner và kế hoạch tiếp tục quản lý |
| Application kẹt Terminating | Finalizer, permission, cluster connectivity, tài nguyên còn lại | Xử lý nguyên nhân trước khi chọn bỏ bảo vệ cascade |

Khi gửi thông tin điều tra, ghi rõ tên root/child, namespace lưu Application, cluster/namespace workload, root revision, child revision và operation hiện tại. Không dump Secret hoặc toàn bộ credential để chứng minh kết nối.

## 15. Dọn lab có chủ đích

Có thể giữ nguyên lab để thử thay revision. Nếu dọn, trước tiên xác định có nguồn cấp cao hơn tạo lại root hay không và dừng vòng tạo lại qua đúng nguồn đó. Lab mẫu không có root tự quản lý chính nó.

Để tháo quản lý mà giữ workload trước khi dọn từng tài nguyên, sau khi xác nhận đúng ba app của lab, dùng chế độ không cascade tường minh:

```powershell
argocd app delete bootstrap-root-lab --cascade=false --argocd-context lab-control
argocd app delete bootstrap-demo-a --cascade=false --argocd-context lab-control
argocd app delete bootstrap-demo-b --cascade=false --argocd-context lab-control
```

Đây là thao tác dọn tùy chọn, chỉ thực hiện sau khi đã kiểm tra ownership và không còn nguồn tạo lại chúng. Xác nhận ba Application không còn, hai ConfigMap vẫn còn và không đang thuộc app khác trước khi dọn đúng tên:

```powershell
kubectl --context gitops-lab -n bootstrap-managed-lab delete configmap bootstrap-demo-a bootstrap-demo-b
```

Không xóa namespace chỉ để dọn hai ConfigMap nếu có tài nguyên khác trong đó. Hai AppProject chỉ được bỏ sau khi xác nhận không còn Application sử dụng. Giữ credential repository/cluster dùng chung theo chính sách nền tảng.

## 16. Bằng chứng hoàn thành

Bài thực hành đạt mục tiêu khi bạn chỉ ra được:

- Root chỉ render hai Application trong path được duyệt, không tự quét seed hay workload.
- Root source thuộc quyền quản trị; reviewer kiểm tra project/source/destination/policy của child.
- Project workload chỉ cho app con quản lý ConfigMap tại namespace lab.
- Sync root tạo/cập nhật Application con; sync con triển khai ConfigMap đúng revision.
- Có thể phân biệt root pin `R1/R2` với workload pin `W1/W2`.
- Nâng A sang W2 không đổi B hoặc destination ngoài kế hoạch.
- Root Synced chưa đủ để kết luận mọi workload đã sẵn sàng.
- Kế hoạch xóa nêu rõ hành vi ở root, child và workload, gồm finalizer thực tế và cách gọi xóa.

Một phạm vi bootstrap được quản trị tốt cần làm rõ ai có quyền thay cây ứng dụng, mỗi tầng sở hữu gì và bằng chứng nào xác nhận các thành phần đã sẵn sàng. Cây App of Apps là cách biểu diễn những quyết định đó trong Git và Argo CD.