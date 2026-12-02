# Quản lý AppProject bằng Git và kiểm tra ảnh hưởng khi siết quyền

Một thay đổi AppProject có thể chỉ xóa vài dòng YAML nhưng ảnh hưởng nhiều Application, người dùng và pipeline. Bỏ một repository khỏi danh sách được phép có thể chặn lần đối soát tiếp theo. Thu hẹp role có thể khiến đội vận hành không còn sync được ứng dụng dù workload vẫn đang chạy.

Quản lý AppProject bằng Git giúp có nguồn khai báo, lịch sử và quy trình review. Để siết quyền có kiểm soát, cần nối thay đổi trong Git với **các bên đang phụ thuộc chính sách hiện tại**, rồi đọc lại hiệu lực sau khi áp dụng.

Bài thuộc chương **AppProject** của module **DEVOPS_ARGO_CD**. Nội dung tập trung vào ownership của policy, kiểm kê ảnh hưởng, triển khai theo đợt và phục hồi khi việc thu hẹp gây gián đoạn vận hành GitOps.

## 1. AppProject là policy sống, không chỉ một file cấu hình

Có ít nhất bốn lớp cần phân biệt:

| Lớp | Câu hỏi |
|---|---|
| Nguồn Git | Commit nào đang định nghĩa project mong muốn? |
| Manifest render | Helm/Kustomize hoặc công cụ khác tạo ra AppProject nào? |
| Object live | Kubernetes API hiện lưu những field gì? |
| Policy hiệu lực | Argo CD đang đánh giá app/người dùng theo những nguồn chính sách nào? |

Một commit đã merge chưa chứng minh object live đã đổi. Object live khớp file chưa chứng minh tất cả người dùng và ứng dụng vẫn thực hiện được nhiệm vụ cần thiết.

### Vì sao nên có một nguồn quản lý rõ ràng?

Nếu project vừa được Helm tạo, vừa được một Application khác áp dụng và thỉnh thoảng bị sửa bằng UI, người vận hành khó biết giá trị nào sẽ thắng sau lần reconcile tiếp theo.

Ghi rõ:

```text
Repository và path policy:
Công cụ render và phiên bản liên quan:
Application hoặc quy trình áp dụng:
Project quản trị cho đường áp dụng:
Owner review và owner vận hành:
Cách phục hồi khi đường GitOps bị chặn:
```

Mục tiêu là một đường quyết định cấu hình có thể theo dõi. Việc có nhiều bản sao YAML trong hệ thống không tạo thêm độ tin cậy nếu các bản sao có thể cùng ghi vào một object.

## 2. Tổ chức nguồn Git theo trách nhiệm quản trị

Một cấu trúc minh họa:

```text
gitops-governance/
  projects/
    catalog-staging/
      project.yaml
    billing-staging/
      project.yaml
  applications/
    project-policy-applications.yaml
```

Đây chỉ là cách tổ chức để người review tìm chính sách và nguồn áp dụng. Điều quan trọng là path render thực tế không vô tình chứa nhiều bản AppProject trùng tên hoặc cả cấu hình bootstrap chưa được dự định quản lý.

### Không đưa nguyên bản export live thành nguồn desired

Manifest nguồn nên biểu đạt metadata/spec cần quản lý. Tránh sao chép nguyên UID, resourceVersion, managedFields và status từ API rồi coi chúng là cấu hình mong muốn.

Đặc biệt, metadata vận hành của token không phải lý do đưa bearer token vào Git. Những giá trị credential phải được quản lý qua cơ chế secret phù hợp; lịch sử policy không thay vòng đời phát hành/thu hồi token.

### Nguồn có thể sửa control plane là nguồn quản trị

Application quản lý AppProject thường cần ghi vào namespace control plane. Tài liệu Argo CD nhấn mạnh rằng project được triển khai vào namespace Argo CD mang phạm vi quyền ở mức quản trị; quyền truy cập nguồn đó cần được kiểm soát tương ứng. [Declarative Setup — Projects](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Không để mọi người có quyền sửa repository ứng dụng thông thường đồng thời tự mở ranh giới project của mình mà chưa có owner review phù hợp.

## 3. Tách project quản trị policy khỏi project workload

Một mô hình dễ đọc:

```mermaid
flowchart TD
    G[Git governance] --> PA[Application quản trị policy]
    AP[Project quản trị] --> PA
    PA --> TP[AppProject của đội ứng dụng]
    AG[Git ứng dụng] --> WA[Application workload]
    TP --> WA
    WA --> K[Resource trên cluster đích]
```

Trong mô hình này, thu hẹp project của đội không tự thu hẹp cùng đường đang dùng để phục hồi policy. Đây là một lựa chọn thiết kế giúp thao tác cứu hộ dễ giải thích hơn.

Project quản trị vẫn cần giới hạn nguồn, người sử dụng và khả năng ghi control plane. Đừng suy rằng nó ít quyền chỉ vì path nguồn hiện tại có một file.

### Tránh tự khóa đường quản lý

Nếu Application quản lý AppProject lại dùng chính project đó, một thay đổi source/destination/resource policy có thể làm đường áp dụng bị ảnh hưởng. Mô hình tự quản trị có thể được thiết kế, nhưng phải có thứ tự bootstrap và khả năng phục hồi rõ ràng.

Không xóa hoặc gỡ finalizer của project để chữa một lỗi quyền khi chưa hiểu những Application đang tham chiếu nó. Bỏ ranh giới cấu hình không phải phương án phục hồi mặc định.

## 4. Đọc diff theo tác động, không chỉ theo số dòng

| Thay đổi | Những phụ thuộc cần kiểm kê |
|---|---|
| Bỏ sourceRepos hoặc thêm rule deny nguồn | Mọi source của app, kể cả Application nhiều nguồn |
| Thu hẹp destinations | Cluster/namespace của app và namespace thật trong manifest |
| Thu hẹp resource kind policy | Manifest render, hook, resource dùng chung và nhu cầu quan sát |
| Bỏ action/object khỏi role | Nhóm người, project token và pipeline đang dùng role |
| Bỏ group binding | Claims và phiên đăng nhập của người dùng liên quan |
| Thu hẹp sourceNamespaces | Application CR ở namespace khác và phạm vi được bật toàn hệ thống |
| Thay sync windows | Lịch phát hành, thao tác thủ công và operation liên quan |
| Đổi label project | Khả năng ảnh hưởng global project hoặc automation chọn theo label |

Ví dụ diff nhỏ nhưng có ý nghĩa lớn:

```diff
 spec:
   destinations:
     - server: https://kubernetes.default.svc
       namespace: catalog-staging
-    - server: https://kubernetes.default.svc
-      namespace: catalog-maintenance
```

Câu hỏi review không chỉ là “namespace maintenance còn cần không?”. Cần tìm app nào dùng destination đó, manifest nào khai báo namespace đó và quy trình nào còn cần quản lý tài nguyên đã triển khai tại đó.

### Policy hiệu lực không nhất thiết nằm trong một file

Global project có thể bổ sung chính sách cho những project khớp cấu hình lựa chọn. Project-scoped cluster cũng có cơ chế destination hiệu lực tương ứng.

Trước khi kết luận đã thu hẹp một phạm vi, đối chiếu cả những nguồn này theo phiên bản thực tế. Một namespace vẫn được phép sau thay đổi chưa chắc là controller bỏ qua Git; có thể nó còn được cho phép từ cấu hình liên quan. [Global Projects và project-scoped resources](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#configuring-global-projects-v18).

## 5. Kiểm kê Application đang phụ thuộc project

Với mô hình Application CR ở namespace control plane, có thể đọc một inventory metadata/spec có mục tiêu bằng PowerShell:

```powershell
$appList = kubectl --context management-prod get applications -n argocd -o json |
    ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được danh sách Application' }
foreach ($appItem in $appList.items) {
    if ($appItem.spec.project -ne 'catalog-staging') { continue }
    $repoUrls = @()
    if ($appItem.spec.sources) {
        $repoUrls = @($appItem.spec.sources | ForEach-Object { $_.repoURL })
    }
    elseif ($appItem.spec.source) {
        $repoUrls = @($appItem.spec.source.repoURL)
    }
    [PSCustomObject]@{
        AppNamespace = $appItem.metadata.namespace
        Application = $appItem.metadata.name
        Project = $appItem.spec.project
        Repositories = $repoUrls -join '; '
        DestinationServer = $appItem.spec.destination.server
        DestinationName = $appItem.spec.destination.name
        DestinationNamespace = $appItem.spec.destination.namespace
        SyncStatus = $appItem.status.sync.status
    }
}
```

Nếu hệ thống dùng Application ở namespace khác, điều chỉnh inventory theo những namespace được phép quan sát. Chỉ đọc `argocd` trong trường hợp đó có thể bỏ sót consumer.

`sourceNamespaces` cần được đọc cùng cấu hình bật Application ở namespace khác của hệ thống. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

### Inventory spec chưa bao phủ manifest render

Application có destination namespace A nhưng một manifest có thể khai báo rõ namespace B. Một chart có thể tạo Job hook, ServiceAccount hoặc loại resource mà file Application không liệt kê trực tiếp.

Đối với loại quyền sắp bị bỏ, lập bảng kết quả render và live liên quan:

| Application | Group/kind | Namespace | Desired còn cần? | Live còn tồn tại? | Hành động trước siết |
|---|---|---|---|---|---|
| catalog-api | apps/Deployment | catalog-staging | Có | Có | Giữ quyền cần thiết |
| migration | batch/Job | catalog-maintenance | Cần đánh giá | Có | Chốt lifecycle |
| platform-link | Service | shared-services | Có consumer khác | Có | Chốt ownership |

Không chỉ tìm tên kind trong một file YAML. Helm dependency, Kustomize overlay và nhiều nguồn có thể tạo tài nguyên không xuất hiện ở file đầu tiên người review đọc.

## 6. Kiểm kê người dùng và automation trước khi sửa roles

Một policy role thay đổi có thể ảnh hưởng mọi token và nhóm đang dựa vào role đó. Với mỗi action/object sắp bỏ, ghi:

```text
Role và policy hiện tại:
Group hoặc loại danh tính sử dụng:
Pipeline/job và owner:
Application/object pattern:
Thao tác cần tiếp tục hoạt động:
Credential/thời hạn liên quan:
Phương án thay thế hoặc tiêu chí ngừng dùng:
```

Không yêu cầu chủ pipeline gửi bearer token để kiểm kê. ID/metadata, nơi lưu secret và một phép kiểm chứng request phù hợp đủ giúp xác định đường phụ thuộc.

### Ma trận quyền trước và sau

| Chủ thể | Request | Trước | Sau mong muốn |
|---|---|---|---|
| Nhóm quan sát | get app API | Cho phép | Cho phép |
| Nhóm phát hành cũ | sync app API | Cho phép | Từ chối sau bàn giao |
| Nhóm phát hành mới | sync app API | Chưa có | Cho phép đã kiểm chứng |
| Pipeline báo cáo | get app API | Cho phép | Cho phép |
| Pipeline cũ | update Application | Có ngoại lệ | Thu hồi khi không còn nhu cầu |

Dùng danh tính thật phù hợp để hỏi quyền:

```bash
argocd account can-i get applications catalog-staging/catalog-api-staging
argocd account can-i sync applications catalog-staging/catalog-api-staging
argocd account can-i update applications catalog-staging/catalog-api-staging
```

Lệnh kiểm tra quyền không thực hiện thao tác update thật. Xem cú pháp tại [argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

### Một role nhỏ không tự thu hẹp tổng quyền

Kiểm tra global RBAC, default policy và group/role khác. Quyền mặc định của người đã xác thực có quy tắc riêng; không coi một deny thêm vào project là cách chắc chắn xóa mọi quyền rộng đã có. [RBAC Default Policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

Khi thử, ghi endpoint, danh tính, action và object. Kết quả từ phiên admin không đại diện cho người dùng bị thu hẹp quyền.

## 7. Biết giới hạn của validation, diff và dry-run

Các lớp kiểm tra giúp trả lời những câu hỏi khác nhau:

| Kiểm tra | Điều nó hỗ trợ | Điều chưa tự chứng minh |
|---|---|---|
| Parse/schema | Cấu trúc YAML và field được hỗ trợ | Mọi app hiện có còn hợp lệ |
| Render | Manifest project cuối được tạo ra | Controller đã áp dụng nó |
| Kubernetes server dry-run | API/admission chấp nhận request dry-run tương ứng | Mọi reconcile và workflow người dùng vẫn chạy |
| Diff project | Giá trị mong muốn khác live ở đâu | Không có consumer phụ thuộc field bị bỏ |
| Kiểm tra policy/request | Một hành động/object được cho phép hay từ chối | Operation runtime thành công qua mọi lớp |
| Thử lab/staging | Hành vi thực tế của kịch bản thử | Đã bao phủ mọi consumer production |

Ví dụ kiểm tra API không ghi object:

```bash
kubectl apply --dry-run=server -f project.yaml
```

Đây là tính năng dry-run của kubectl/API, không phải bộ mô phỏng toàn bộ Argo CD sau thay đổi. [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/).

### Đường API Argo CD và đường apply Kubernetes khác nhau

Mã server Argo CD hiện hành có những kiểm tra khi cập nhật project qua API của nó, chẳng hạn phát hiện một số Application sẽ có source/destination không còn hợp lệ và từ chối request cập nhật đó. [Project update API](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/project/project.go).

Một Application quản trị áp dụng AppProject như resource Kubernetes không mặc định đi qua cùng handler cập nhật project đó. Vì vậy, khi không có lớp admission tương ứng của môi trường, không được dùng giả định “CLI từng chặn nên mọi đường GitOps cũng sẽ chặn giống hệt”.

Đây là suy luận về hai đường thực thi khác nhau: phải kiểm thử chính đường sẽ dùng để triển khai policy, không thay nó bằng một đường tiện hơn rồi kết luận đã an toàn.

### Diff của app quản trị không là impact report đầy đủ

Lệnh diff cho biết manifest mong muốn khác live như thế nào. Nó không tự tổng hợp tất cả người dùng, token, resource ngoài desired hoặc pipeline sẽ bị mất khả năng vận hành. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Đính kèm inventory và ma trận tác động vào review để người duyệt thấy ý nghĩa của những dòng bị bỏ.

## 8. Siết theo trình tự giữ được khả năng chuyển tiếp

### Thu hẹp nguồn repository

Nếu app đang đổi từ repo cũ sang repo mới, chuẩn bị cho phép nguồn mới, xác nhận credential/render và chuyển Application theo kế hoạch. Chỉ bỏ quyền repo cũ khi đã kiểm kê không còn app cần dùng nó.

Với Application nhiều nguồn, kiểm tra cả repo chứa chart/manifest và repo dùng cho values hoặc thành phần nguồn khác. Đừng chỉ kiểm tra một `spec.source` trong script trong khi thực tế dùng `spec.sources`.

### Thu hẹp destination

Chốt resource và consumer ở đích cũ trước khi bỏ quyền quản lý đích đó. Đổi destination không tự chuyển dữ liệu hay hoàn tất thu hồi resource cũ.

Nếu cần migration namespace/cluster, thực hiện kế hoạch migration với quyền chuyển tiếp có chủ đích; sau đó mới bỏ phần quyền cũ không còn dùng.

### Thu hẹp resource kind

Xác định loại object còn trong desired, hook, live và quan hệ controller. Nếu resource cần được chuyển giao hoặc thu hồi, lập kế hoạch khi còn khả năng quan sát/thao tác phù hợp.

Không dùng việc UI không còn hiện một loại resource làm bằng chứng chúng đã biến mất. Giới hạn quan sát và sự tồn tại trên API cần được đối chiếu riêng.

### Thu hẹp role hoặc group

Kiểm chứng đường vận hành thay thế trước khi bỏ đường cũ. Nếu có giai đoạn hai bên cùng được phép, ghi rõ thời gian, phạm vi và tiêu chí kết thúc.

Sau thu hẹp, kiểm chứng quyền cần giữ vẫn còn và quyền cần bỏ đã mất qua request thật. Đồng thời xử lý vòng đời token riêng khi một tích hợp đã ngừng dùng; sửa policy và revoke credential là những hành động liên quan nhưng không đồng nhất.

## 9. Siết quyền không phải cơ chế thu hồi tài nguyên

Workload đang chạy có thể tiếp tục tồn tại sau khi Application không còn được phép đối soát source hoặc destination như trước. Điều mất đi có thể là khả năng cập nhật, phát hiện đầy đủ hoặc thực hiện operation kế tiếp.

Không kết luận “pod vẫn chạy nên không có ảnh hưởng”. Một đội không còn phát hành bản sửa lỗi cũng là ảnh hưởng vận hành quan trọng.

### Cleanup có thể chịu ảnh hưởng của policy mới

Controller hiện hành lọc live resource theo quyền project trong đường thu thập resource cho Application deletion. Thu hẹp trước khi hoàn tất lifecycle có thể làm giả định về bước dọn không còn đúng. [Application controller — permitted live objects](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/appcontroller.go).

Vì vậy, hãy xem xét thu hồi/bàn giao resource trước khi cắt quyền cần cho quy trình đó. Không bảo đảm “xóa Application sau này sẽ dọn sạch” chỉ vì trước đây project từng có quyền rộng.

### Bảo vệ object AppProject không bảo vệ mọi chỉnh sửa spec

Có thể áp dụng chính sách phù hợp như `Prune=confirm` hoặc `Delete=confirm` cho AppProject khi nó là resource do Application quản trị triển khai. Những cơ chế này liên quan các đường prune/deletion tương ứng, không thay review những thay đổi source/destination/role trong spec. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Không dùng việc đã chống xóa nhầm để suy rằng mọi thay đổi chính sách đều vô hại.

## 10. Lab: thu hẹp project do một Application quản trị áp dụng

Lab dùng các object mới, dành riêng cho thực hành. Cần chuẩn bị:

- Argo CD ở namespace `argocd` trên cluster lab.
- Hai namespace workload đã được cấp: `project-policy-lab-a`, `project-policy-lab-b`.
- Repository governance do người quản trị lab kiểm soát và repository ứng dụng lab.
- Quyền bootstrap/read phù hợp, không dùng project production hoặc sửa default.
- Không có global/project-scoped cấu hình bổ sung phạm vi ngoài ý định cho project workload lab.

Application quản trị và workload đều không bật automated sync để quan sát từng bước. Chỉ thực hành khi có đường quản trị độc lập đã được xác minh.

### 10.1. Bootstrap project cho đường quản trị

Ví dụ dành riêng cho lab:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: project-policy-admin-lab
  namespace: argocd
spec:
  description: Đường quản trị AppProject trong môi trường thực hành
  sourceRepos:
    - https://git.example.com/platform/gitops-governance.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: argocd
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: argoproj.io
      kind: AppProject
```

Đây vẫn là đường có quyền quản trị nhạy cảm vì được ghi AppProject trong control plane. Chỉ người quản trị lab được kiểm soát nguồn/quyền sử dụng; không cấp nó cho nhóm sản phẩm chỉ vì allow-list ngắn.

Project bootstrap và Application quản trị bên dưới được cung cấp bởi đường quản trị lab riêng. Không đặt chúng vào chính path sẽ dùng để quản lý project workload trong bài.

### 10.2. Đưa project workload vào governance Git

Tại path `projects/project-policy-lab` của repository governance, chỉ đặt manifest project workload:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: project-policy-lab
  namespace: argocd
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm,Delete=confirm
spec:
  description: Project workload được quản lý bằng Git
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: project-policy-lab-a
    - server: https://kubernetes.default.svc
      namespace: project-policy-lab-b
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay URL bằng nguồn thật, giữ các quyền khác đúng phạm vi bài. Annotation yêu cầu xác nhận dọn không phải giấy phép bỏ qua review spec.

### 10.3. Application quản trị policy

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: project-policy-manager-lab
  namespace: argocd
spec:
  project: project-policy-admin-lab
  source:
    repoURL: https://git.example.com/platform/gitops-governance.git
    targetRevision: main
    path: projects/project-policy-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
```

Commit/push governance, tạo Application theo quy trình bootstrap lab, đọc diff và sync:

```bash
argocd app diff project-policy-manager-lab
argocd app sync project-policy-manager-lab
kubectl get appproject project-policy-lab -n argocd -o yaml
```

Ghi commit/operation đã áp dụng và project live. Đừng tạo thêm một workflow khác cùng viết project workload để “dự phòng” mà không thiết kế ownership.

### 10.4. Workload Application ở namespace A

Trong repository ứng dụng, path `labs/project-policy-consumer` chứa:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: policy-consumer-settings
  namespace: project-policy-lab-a
data:
  revision-note: baseline
```

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: project-policy-consumer-lab
  namespace: argocd
spec:
  project: project-policy-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/project-policy-consumer
  destination:
    server: https://kubernetes.default.svc
    namespace: project-policy-lab-a
```

Commit/push, tạo và review/sync workload lab. Ghi UID, nội dung ConfigMap, Application condition và operation baseline.

### 10.5. Thu hẹp một destination chưa có consumer

Kiểm kê trong phạm vi lab để xác nhận không có Application hoặc manifest cần namespace B. Lập diff governance bỏ riêng entry `project-policy-lab-b`:

```diff
   destinations:
     - server: https://kubernetes.default.svc
       namespace: project-policy-lab-a
-    - server: https://kubernetes.default.svc
-      namespace: project-policy-lab-b
```

Commit/push thay đổi đã review, sync **Application quản trị policy**, rồi đọc lại project live và workload Application.

Kết quả mong muốn: namespace A vẫn được phép, workload app vẫn hợp lệ và ConfigMap giữ UID/nội dung phù hợp. Không có resource nào cần bị xóa để chứng minh một entry policy đã được bỏ.

### 10.6. Quan sát một thay đổi làm consumer hiện tại mất quyền

Chỉ trong lab và sau khi đã xác minh đường phục hồi, chuẩn bị một commit riêng bỏ destination A khỏi project workload, ví dụ để danh sách destination rỗng trong nguồn:

```yaml
spec:
  destinations: []
```

Giữ nguyên các field khác của AppProject. Trước áp dụng, impact report phải dự đoán `project-policy-consumer-lab` không còn destination hợp lệ.

Áp dụng commit này qua Application quản trị trong lab, không thay project của chính Application quản trị. Đọc:

```bash
argocd app get project-policy-manager-lab --refresh --show-operation
kubectl get appproject project-policy-lab -n argocd -o yaml
argocd app get project-policy-consumer-lab --refresh
kubectl get application project-policy-consumer-lab -n argocd -o yaml
kubectl get configmap policy-consumer-settings -n project-policy-lab-a -o yaml
```

Ghi những bằng chứng riêng:

| Đối tượng | Điều cần quan sát |
|---|---|
| App quản trị | Commit và kết quả áp dụng policy |
| Project live | Destination thực tế đã đổi hay bị một lớp khác từ chối? |
| Workload Application | Condition/message về phạm vi không còn hợp lệ |
| ConfigMap live | Còn tồn tại, UID và dữ liệu so với baseline |

Không khởi tạo prune hoặc xóa Application workload. Mục tiêu là quan sát mất khả năng quản lý hợp lệ, không thu hồi tài sản.

Nếu môi trường có admission tùy chỉnh từ chối thay đổi ngay ở bước apply, ghi nhận đường chặn đó thay vì tìm cách né nó. Kết quả này khác với policy đã được lưu rồi làm consumer mất quyền.

### 10.7. Phục hồi qua Git và đường quản trị còn hoạt động

Review một commit mới khôi phục destination A. Có thể dùng revert của đúng commit gây lỗi hoặc sửa rõ field cần khôi phục, tùy những thay đổi đã xuất hiện sau đó.

Đẩy commit phục hồi, diff/sync Application quản trị và đọc lại:

```bash
argocd app diff project-policy-manager-lab
argocd app sync project-policy-manager-lab
argocd app get project-policy-consumer-lab --refresh
kubectl get appproject project-policy-lab -n argocd -o yaml
```

Xác nhận consumer hợp lệ trở lại và ConfigMap vẫn đúng danh tính/dữ liệu cần giữ. Nếu cần chứng minh khả năng phát hành, thay `revision-note` trong nguồn ứng dụng lab, review rồi sync workload sau khi policy đã được phục hồi.

Kết thúc, ghi commit cuối, những object còn tồn tại và owner. Việc dọn AppProject hoặc Application quản trị cần quy trình lifecycle phù hợp; không xóa namespace control plane để dọn bài.

## 11. Lập kế hoạch phục hồi trước khi merge thay đổi quyền

Một phương án phục hồi hữu ích cần nêu:

| Thành phần | Điều cần chốt |
|---|---|
| Nguồn | Commit hoặc nội dung policy cần phục hồi |
| Đường áp dụng | Application/quy trình nào vẫn có khả năng ghi policy? |
| Danh tính | Ai còn đủ quyền thực hiện và kiểm chứng? |
| Phạm vi | Chỉ khôi phục field nào, tránh mở lại quyền không liên quan |
| Credential | Token/phiên nào còn hợp lệ, có cần thu hồi/cấp lại riêng không? |
| Resource | Những operation đã diễn ra, UID/dữ liệu cần kiểm tra |
| Bằng chứng | Request và operation nào xác nhận phục hồi thành công? |

### Git revert không đảo mọi trạng thái ngoài Git

Revert policy có thể khôi phục quyền, nhưng không tự khôi phục resource đã bị xóa, dữ liệu bị thay đổi hoặc token đã hết hạn/thu hồi. Ngược lại, phục hồi một manifest cũ có thể mở lại những quyền đã được chủ động loại bỏ ở thay đổi khác.

Đọc diff của commit phục hồi như một thay đổi quyền mới. Tránh reset/force-push lịch sử dùng chung để che mất sự cố; một commit sửa rõ ràng giúp review diễn biến và trạng thái cuối.

### Sửa live khẩn cấp cần được nối lại với nguồn

Nếu phải dùng đường quản trị độc lập để phục hồi khả năng quản lý, ghi chính xác patch đã thực hiện và đưa trạng thái cuối vào nguồn có owner. Một live fix có thể bị reconcile ghi đè nếu Git vẫn chứa policy gây lỗi.

Không dùng việc “đã chạy được một lệnh” làm tiêu chí kết thúc. Đọc lại project, consumer và ma trận quyền cần giữ/cần bỏ.

## 12. Tiêu chí chấp nhận cho một đợt siết quyền

Một đợt thay đổi có thể được coi là đạt mục tiêu khi có đủ bằng chứng phù hợp với phạm vi:

- Project live khớp manifest đã review từ đúng nguồn/commit.
- Những Application cần tiếp tục hoạt động vẫn có source, destination và resource policy phù hợp.
- Những chủ thể được giữ quyền vẫn thực hiện được request cần thiết.
- Những quyền dự định thu hồi đã bị từ chối bằng kiểm chứng không phá hủy phù hợp.
- Resource cần giữ còn đúng UID/dữ liệu và có owner quản lý tiếp.
- Credential, automation cũ hoặc phạm vi chuyển tiếp đã được xử lý theo kế hoạch.

Không đánh đồng tất cả thành một trạng thái `Synced` của Application quản trị. Trạng thái đó chủ yếu nói về sự khớp của tập manifest mà nó quản lý, không mô tả trọn vẹn trải nghiệm của mọi consumer.

### Nội dung review ngắn nhưng đủ căn cứ

```text
Mục tiêu thu hẹp:
Những field đổi:
Application và chủ thể bị ảnh hưởng:
Phụ thuộc đã chuyển giao/thu hồi:
Trường hợp phải được phép sau thay đổi:
Trường hợp phải bị từ chối sau thay đổi:
Cách áp dụng và đường phục hồi:
Bằng chứng sau áp dụng:
```

Quy mô hồ sơ theo quy mô tác động. Một thay đổi bỏ destination chưa từng được dùng có thể cần ít bằng chứng hơn thay đổi role đang phục vụ nhiều pipeline production.

## 13. Điều tra khi siết quyền gây gián đoạn

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Git đã merge nhưng project chưa đổi | Revision, render, diff và operation của đường quản trị |
| Project đổi rồi workload app lỗi spec | Source/destination hiệu lực và consumer đã được kiểm kê chưa? |
| Người dùng mất cả khả năng xem app | Role, group, object pattern và tổng quyền hiệu lực |
| Policy vẫn rộng sau khi xóa một entry | Global/project-scoped nguồn nào còn bổ sung quyền? |
| Một loại resource biến mất khỏi cây UI | Policy/observability thay đổi hay object thật đã mất trên API? |
| Cleanup không còn như trước | Resource bị loại khỏi phạm vi quyền và quy trình lifecycle hiện tại |
| Patch khẩn cấp bị hoàn tác | Nguồn Git/Helm/Kustomize nào đang đối soát? |
| Restore Git nhưng pipeline vẫn lỗi token | Thời hạn/thu hồi/secret injection là trạng thái ngoài policy Git nào? |
| App quản trị tự không thể sửa policy | Nó có dùng chính project hoặc quyền vừa bị thu hẹp không? |
| Workload vẫn chạy nhưng không phát hành được | Khả năng sync và sửa lỗi đã được kiểm chứng chưa? |

Gắn bằng chứng với thời điểm, commit và danh tính. Một ảnh chụp workload khỏe không phủ định việc control plane đã mất khả năng quản lý nó đúng phạm vi.

## 14. Kết quả cần đạt

Bạn cần xác định được nguồn sở hữu AppProject, chuyển một diff policy thành danh sách consumer bị ảnh hưởng và chọn trình tự thu hẹp giữ được khả năng quản lý cần thiết.

Git cung cấp lịch sử và điểm review cho chính sách. Inventory, kiểm chứng quyền và quan sát resource giúp xác nhận ý định đó đã trở thành hành vi đúng trong hệ thống. Khi đường phục hồi được chuẩn bị cùng với thay đổi, việc siết quyền có thể được thực hiện theo từng bước có bằng chứng trong GitOps.