# Bảo vệ tài nguyên cần xác nhận hoặc được miễn pruning và deletion

Một Application có thể được xóa mà dữ liệu bên dưới vẫn cần giữ. Ngược lại, một resource có thể bị loại khỏi Git trong khi Application tiếp tục tồn tại. Hai tình huống này đi qua những đường xử lý khác nhau trong Argo CD.

Bảo vệ đúng bắt đầu bằng câu hỏi: **đang muốn chặn pruning khi đồng bộ, hay chặn việc dọn tài nguyên khi xóa Application?** Sau đó mới chọn giữa giữ lại có chủ đích và yêu cầu xác nhận trước khi tiếp tục.

Bài thuộc chương **Vòng đời tài nguyên** của module **DEVOPS_ARGO_CD**. Nội dung tập trung vào `Prune=false`, `Prune=confirm`, `Delete=false`, `Delete=confirm`, cách đưa chúng vào nguồn khai báo và cách kiểm chứng trước khi vận hành tài nguyên quan trọng.

## 1. Phân biệt hai đường làm mất resource

### Pruning trong một lần sync

Giả sử Git từng khai báo ConfigMap `catalog-settings`, resource đã được triển khai và Argo CD còn nhận diện nó thuộc Application. Sau một commit, manifest đó không còn trong desired state.

Một lần sync có bật prune có thể dọn resource thừa tương ứng. Application vẫn tồn tại; điều thay đổi là tập resource mong muốn.

### Dọn resource khi xóa Application

Một người hoặc controller yêu cầu xóa Application. Nếu cơ chế cascading deletion được dùng, application controller dọn những resource thuộc phạm vi xóa của Application trước khi hoàn tất việc xóa Application.

Argo CD sử dụng finalizer cho cơ chế này. Xóa không cascading là một lựa chọn khác, giữ resource và chỉ bỏ Application theo hành vi tương ứng. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

| Tình huống | Nhóm tùy chọn cần đánh giá |
|---|---|
| Resource rời desired state, sync có prune | Prune |
| Application bị xóa và controller dọn resource | Delete |
| Người khác gọi API xóa trực tiếp resource | Không được bảo vệ đầy đủ bằng các tùy chọn Argo CD này |
| Namespace chứa resource bị xóa | Phải xét lifecycle của namespace và mọi tài nguyên bên trong |
| Một workflow apply có thể thay thế/tạo lại object | Phải xét hành vi apply và tác động riêng |

Vì vậy, câu “đã có annotation bảo vệ” chưa đủ. Cần nêu tên tùy chọn, đường thao tác và nguồn phát sinh thao tác đó.

## 2. Ma trận chọn giữ lại hoặc yêu cầu xác nhận

| Ý định | Cấu hình trên resource | Kết quả cần kiểm chứng |
|---|---|---|
| Giữ object khi nó cần được prune | Prune=false | Resource không bị prune qua đường này |
| Cho prune sau một quyết định xác nhận | Prune=confirm | Operation chờ xác nhận phù hợp |
| Giữ object khi Application bị dọn cascading | Delete=false | Resource được bỏ qua trong bước dọn Application |
| Cho dọn khi xóa Application sau xác nhận | Delete=confirm | Việc dọn chờ xác nhận phù hợp |
| Giữ qua cả hai đường | Prune=false,Delete=false | Cả hai tình huống được thử riêng |
| Yêu cầu xác nhận qua cả hai đường | Prune=confirm,Delete=confirm | Kiểm chứng từng loại operation |

Tên và cách dùng bốn tùy chọn được mô tả trong [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/). Ví dụ trong bài đặt cấu hình ở annotation của resource để phạm vi tác động dễ đọc.

### Giữ lại không giống chờ một lần duyệt

`false` thể hiện quyết định bỏ qua việc dọn theo đường đó. Không nên vận hành nó như một bước “đợi duyệt rồi tự chạy”.

`confirm` thể hiện có một hành động đang chờ quyền tiếp tục. Người duyệt phải đọc danh sách resource và ngữ cảnh operation trước khi xác nhận.

Hai nhu cầu thường dẫn đến quy trình khác nhau:

- Một PVC cần sống lâu hơn Application có thể cần retention và chủ sở hữu tiếp nhận.
- Một resource sẽ hết nhu cầu sau migration có thể cần một điểm xác nhận khi điều kiện thu hồi đã đủ.

## 3. Khai báo annotation tại đúng resource

Ví dụ một ConfigMap cần được giữ khi nó rời desired state và khi Application bị xóa:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: durable-settings
  namespace: catalog-prod
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
data:
  lifecycle: retained-until-handover
```

Một resource cần được review ở cả hai đường:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm,Delete=confirm
```

Nếu resource đã có tùy chọn khác trong cùng annotation, hợp nhất vào một giá trị đúng cú pháp. Không tạo hai key `argocd.argoproj.io/sync-options` trùng nhau trong YAML rồi trông chờ cả hai được giữ.

Không gán đồng thời hai giá trị khác nhau cho cùng tên tùy chọn, chẳng hạn `Prune=false,Prune=confirm`. Hãy biểu đạt một quyết định rõ ràng cho mỗi đường thao tác.

### Resource đích và Application chứa nó là hai object khác nhau

Nếu muốn giữ ConfigMap, đặt tùy chọn lên ConfigMap. Annotation trên Application có thể có ý nghĩa đối với Application như một resource của một nguồn cấp trên; nó không tự được sao chép xuống mọi object con.

Tài liệu hiện hành còn có những tùy chọn mặc định ở `spec.syncPolicy.syncOptions` của Application. Nếu dùng cách đó, kiểm tra phiên bản và quy tắc resource override thực tế. Không giả định môi trường cũ hỗ trợ giống tài liệu stable mới; lab dùng annotation từng resource.

## 4. Đưa bảo vệ xuống live trước khi loại manifest

Một lỗi quy trình thường gặp:

```text
Resource live chưa có Prune=false
↓
Một commit vừa dự định thêm bảo vệ vừa xóa file manifest
↓
Desired state không còn object để áp dụng annotation
```

Ý định “đã thêm annotation trong kế hoạch” không có nghĩa API đã nhận nó.

Với một resource đang được quản lý, dùng hai mốc riêng:

1. Sửa nguồn để thêm bảo vệ, review và sync cấu hình này.
2. Đọc live xác nhận annotation đúng; sau đó mới review bước loại manifest hoặc xóa Application.

Một đoạn đọc metadata có mục tiêu:

```powershell
$resourceState = kubectl --context workload-prod get configmap durable-settings `
    -n catalog-prod -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được resource cần bảo vệ' }
[PSCustomObject]@{
    Namespace = $resourceState.metadata.namespace
    Name = $resourceState.metadata.name
    UID = $resourceState.metadata.uid
    SyncOptions = $resourceState.metadata.annotations.'argocd.argoproj.io/sync-options'
    DeletionTimestamp = $resourceState.metadata.deletionTimestamp
}
```

Thay context, loại resource và tên bằng mục tiêu đã xác minh. Không dùng một lượt quét toàn cluster khi chỉ cần xác nhận một nhóm object đã chốt.

### Tại sao phải đọc cả UID và deletionTimestamp?

UID giúp phát hiện object đã bị thay bằng bản khác cùng tên. deletionTimestamp cho biết API đã tiếp nhận yêu cầu xóa; lúc này thêm một annotation không nên được xem như thao tác hoàn tác yêu cầu đó.

Một kế hoạch phục hồi cần xử lý tình trạng đã xảy ra thật, thay vì chỉ đảo commit và kỳ vọng lịch sử API tự quay lại.

## 5. Hiểu trạng thái khi prune bị bỏ qua hoặc chờ duyệt

Một resource còn live nhưng không còn desired vẫn là chênh lệch cần được giải thích. Với `Prune=false`, result có thể cho biết pruning bị bỏ qua và Application vẫn OutOfSync.

Với `Prune=confirm`, operation có thể ở trạng thái chờ xác nhận pruning. Phân biệt điều này với lỗi API, lỗi quyền hoặc việc xóa đã được gửi nhưng resource còn finalizer Kubernetes.

Engine hiện hành có nhánh riêng để phát hiện prune disabled và prune confirmation từ annotation/default tương ứng. [Prune handling trong sync engine](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

| Quan sát | Điều cần đọc tiếp |
|---|---|
| Pruning skipped | Tùy chọn false có đúng ý định và live đã nhận chưa? |
| Waiting for pruning confirmation | Danh sách resource chờ duyệt của operation hiện tại |
| Resource có deletionTimestamp | API đã nhận xóa; xem controller/finalizer liên quan |
| Forbidden | Quyền thực thi, không tự diễn giải thành retention |
| App OutOfSync nhưng resource được giữ | Desired/live và lý do giữ lại đã được ghi rõ chưa? |

### Không dùng màu xanh để thay quyết định lifecycle

`IgnoreExtraneous` là một compare option ảnh hưởng cách tính sync status của resource thừa. Nó không là tùy chọn retention hoặc một bản phê duyệt xóa. Health có thể vẫn ảnh hưởng health của ứng dụng. [Compare Options](https://argo-cd.readthedocs.io/en/stable/user-guide/compare-options/).

Nếu dùng để giảm nhiễu cho một resource được giữ có chủ đích, vẫn cần hồ sơ owner, consumer và tiêu chí thu hồi. Trong lab, giữ nguyên tín hiệu chênh lệch để quan sát rõ hành vi.

## 6. Xác nhận nằm trên Application và gắn với thời điểm operation

Cơ chế được tài liệu mô tả sử dụng annotation sau trên Application:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/deletion-approved: "2026-12-01T09:30:00Z"
```

Timestamp trên chỉ minh họa cấu trúc, không dùng nguyên giá trị mẫu làm quyết định cho một operation thật.

Trong mã hiện hành, hàm kiểm tra yêu cầu timestamp hợp lệ theo RFC3339 và không sớm hơn mốc được truyền vào. Sync truyền thời điểm bắt đầu operation; đường xóa Application dùng thời điểm Application bị yêu cầu xóa. [Approval timestamp trong API](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/types.go), [Sync confirmation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/sync.go).

Hệ quả vận hành:

- Annotation cũ không phải sự chấp thuận chung cho mọi operation về sau.
- Đặt annotation lên resource cần dọn không thay việc xác nhận ở Application.
- Không tạo timestamp xa trong tương lai để né các lần review sau.
- Không đưa một timestamp phê duyệt cố định vào template Git dùng mãi.

### Quyết định duyệt phải có phạm vi review

Trước khi xác nhận, ghi Application, cluster đích, revision hoặc nguồn cấu hình, operation đang chờ và toàn bộ resource liên quan. Annotation cấp Application không biểu đạt một danh sách UID riêng cho từng object.

Nếu phạm vi đã đổi từ lúc review, đọc lại trước khi tạo approval. Không suy rằng bấm một resource trong UI luôn có nghĩa mọi cơ chế chỉ tác động duy nhất resource đó.

Quyền sửa annotation trên Application là một phần của quy trình cho phép tiếp tục. Tách trách nhiệm review và quyền thao tác theo mô hình tổ chức khi cần; một lời nhắn trong ticket chưa phải bằng chứng hệ thống đã nhận approval.

## 7. Delete=false và Delete=confirm trong cascading deletion

Khi Application được xóa cascading, controller phải quyết định resource nào được đưa vào danh sách dọn và resource nào đòi hỏi xác nhận. `Delete=false` được xử lý ở đường này, khác với lựa chọn prune của một lần sync. [Application deletion controller](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/appcontroller.go).

Ví dụ resource chỉ có:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
```

Không kết luận nó được giữ khi Application bị xóa. Nếu lifecycle yêu cầu giữ qua cả hai đường, biểu đạt cả `Prune=false` và `Delete=false`, rồi kiểm chứng riêng.

Tương tự, chỉ có `Delete=false` không phải lý do để cho phép một lần prune mà chưa đánh giá tác động.

### Xác nhận giao diện và xác nhận resource có thể là hai bước

Một hộp thoại hỏi có muốn xóa Application chưa chứng minh resource mang `Delete=confirm` đã được duyệt theo cơ chế cần thiết. Đọc trạng thái Application/controller và danh sách resource chờ sau yêu cầu xóa.

Không bỏ finalizer của Application chỉ vì nó chưa biến mất ngay. Application có thể đang chờ đúng điều kiện mà đội vận hành chủ động đặt ra.

Nếu muốn đổi từ cascading sang giữ resource, phải đánh giá tình trạng hiện tại, những yêu cầu xóa đã gửi và ownership sau đó. Gỡ finalizer không phục hồi object đã mất và không tự tạo kế hoạch nhận quản lý mới.

## 8. Giới hạn cần tính trong thiết kế bảo vệ

Những tùy chọn trong bài là chính sách cho những đường xử lý Argo CD tương ứng. Chúng không bao phủ mọi cách object có thể bị mất hoặc bị thay đổi.

### Namespace và owner/dependent

Một ConfigMap có `Delete=false` vẫn nằm trong lifecycle của namespace chứa nó. Không thiết kế retention dữ liệu với giả định namespace có thể được dọn tùy ý.

Quan hệ ownerReference và garbage collection cũng cần được kiểm tra theo loại resource. Kubernetes có cơ chế dọn dependent riêng; annotation Argo CD không thay định nghĩa của những quan hệ đó. [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

### API trực tiếp và các writer khác

Một tài khoản có quyền xóa trực tiếp resource, một operator hoặc một công cụ khác không nhất thiết đọc chính sách Argo CD. Nếu mục tiêu là ngăn mọi người xóa tùy tiện, cần thiết kế quyền và chính sách API tương ứng, không chỉ thêm annotation.

### Apply và thay thế object

Không suy rằng miễn prune/deletion đồng nghĩa mọi lần apply sẽ giữ nguyên dữ liệu hoặc UID. Các cách replace, force, hook cleanup hay controller chuyên biệt cần được đánh giá theo hành vi của chúng.

### Giữ PVC không đồng nghĩa đã bảo vệ toàn bộ dữ liệu

Một PVC còn tồn tại không tự chứng minh có backup dùng được. Khi đánh giá thu hồi, đọc thêm PV, StorageClass/reclaim policy, cơ chế lưu trữ và quy trình phục hồi thực tế. [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

Retention ở tầng GitOps là một thành phần của lifecycle dữ liệu. Nó không thay bài kiểm chứng restore và không quyết định thay chính sách lưu trữ bên dưới.

## 9. Lab: so sánh bốn chính sách bằng ConfigMap

Lab dùng ConfigMap để dễ quan sát và không cần storage thật. Chuẩn bị:

- Namespace đích `lifecycle-guard-lab` đã tồn tại, dành riêng cho thực hành.
- Argo CD và CLI có quyền phù hợp; context/cluster đích được xác minh.
- Repository lab do người học quản lý; Application trong bài được tạo trực tiếp, không bị một ApplicationSet hoặc app cha tạo lại.
- Namespace đích không được đưa vào cùng tập manifest để dọn trong bài.

Ví dụ dùng Argo CD ở namespace `argocd`, cluster đích in-cluster. Nếu môi trường khác, thay server và context bằng giá trị đã được đăng ký/xác minh.

### 9.1. Project và Application riêng

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: lifecycle-guard-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: lifecycle-guard-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: lifecycle-guard-lab
  namespace: argocd
spec:
  project: lifecycle-guard-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/lifecycle-guards
  destination:
    server: https://kubernetes.default.svc
    namespace: lifecycle-guard-lab
```

Thay repository bằng nguồn thật, tạo project/Application theo quy trình lab. Không bật automated sync để quan sát từng operation. Không đặt `IgnoreExtraneous` trong bài.

### 9.2. Khai báo bốn ConfigMap ở path nguồn

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-exempt
  namespace: lifecycle-guard-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
data:
  role: observe-prune-retention
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-review
  namespace: lifecycle-guard-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm
data:
  role: observe-prune-confirmation
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: delete-exempt
  namespace: lifecycle-guard-lab
  annotations:
    argocd.argoproj.io/sync-options: Delete=false
data:
  role: observe-application-deletion-retention
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: delete-review
  namespace: lifecycle-guard-lab
  annotations:
    argocd.argoproj.io/sync-options: Delete=confirm
data:
  role: observe-application-deletion-confirmation
```

Xác minh những tên này chưa thuộc công cụ khác trong namespace lab. Commit/push rồi review và triển khai:

```bash
argocd app diff lifecycle-guard-lab
argocd app sync lifecycle-guard-lab
argocd app get lifecycle-guard-lab --refresh
kubectl get configmaps -n lifecycle-guard-lab
```

Trước bước tiếp theo, đọc annotation và ghi UID của cả bốn ConfigMap. Nếu live chưa nhận đúng tùy chọn, dừng ở đây để xử lý khác biệt; chưa thực hành xóa.

### 9.3. Loại hai resource thuộc nhóm prune khỏi Git

Sửa nguồn để chỉ còn `delete-exempt` và `delete-review`. Không xóa chúng khỏi API bằng kubectl. Commit/push thay đổi nguồn, đọc diff và danh sách resource.

Sau khi xác nhận phạm vi chỉ là những ConfigMap lab, khởi tạo sync có prune:

```bash
argocd app sync lifecycle-guard-lab --prune
```

Operation có thể chờ xác nhận và CLI chưa trả kết quả cuối. Dùng một phiên terminal khác hoặc UI để đọc:

```bash
argocd app get lifecycle-guard-lab --show-operation
kubectl get application lifecycle-guard-lab -n argocd -o yaml
kubectl get configmaps -n lifecycle-guard-lab
```

Ghi nhận:

| Resource | Mong đợi cần kiểm chứng |
|---|---|
| prune-exempt | Không được prune qua chính sách false |
| prune-review | Chờ xác nhận phù hợp trước khi prune |
| delete-exempt | Vẫn nằm trong desired state |
| delete-review | Vẫn nằm trong desired state |

Không dùng một lệnh sync mới để thay thao tác duyệt cho operation đang chờ. Đọc revision, result và message của chính operation hiện tại.

### 9.4. Duyệt đúng operation pruning của lab

Có thể dùng UI/CLI theo phiên bản đang chạy. Ví dụ cách đặt annotation trực tiếp sau khi đã review toàn bộ phạm vi lab:

```powershell
$approvalTime = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss.fffffffZ')
kubectl annotate application lifecycle-guard-lab -n argocd `
    "argocd.argoproj.io/deletion-approved=$approvalTime" --overwrite
if ($LASTEXITCODE -ne 0) { throw 'Không ghi được approval của operation lab' }
```

Đây là bước cho phép tiếp tục, chỉ thực hiện sau khi đã thấy operation cần duyệt. Đọc trạng thái sau đó:

```bash
argocd app get lifecycle-guard-lab --refresh --show-operation
kubectl get configmaps -n lifecycle-guard-lab
```

Xác minh `prune-review` đã được dọn, `prune-exempt` còn lại và hai resource của nhóm deletion vẫn tồn tại. Application có thể vẫn OutOfSync vì `prune-exempt` còn live nhưng không còn desired.

Không thêm timestamp vào nguồn Git để lần sau tự duyệt. Timestamp của lần prune này cũng không được coi là sự đồng ý cho bước xóa Application phía sau.

### 9.5. Yêu cầu xóa Application cascading

Chỉ tiếp tục khi operation pruning đã hoàn tất và đã ghi kết quả. Lệnh sau dành cho Application lab vừa tạo:

```bash
argocd app delete lifecycle-guard-lab --cascade
```

Đọc câu hỏi của CLI và xác nhận đúng tên/phạm vi lab. Sau yêu cầu này, đọc Application bằng kubectl trong một phiên khác nếu cần:

```bash
kubectl get application lifecycle-guard-lab -n argocd -o yaml
kubectl get configmaps -n lifecycle-guard-lab
```

Kiểm tra deletionTimestamp, finalizer, trạng thái/resource cần xác nhận và log controller phù hợp. Không dùng việc Application còn tồn tại làm lý do tự gỡ finalizer.

Resource `delete-review` được dùng để quan sát điều kiện xác nhận ở đường deletion. Sau khi đọc đúng phạm vi và xác nhận lab có thể dọn, tạo **một approval hiện tại cho yêu cầu xóa này**, theo cùng dạng lệnh annotation ở bước trước.

### 9.6. Đối chiếu kết quả cuối

Sau khi việc dọn Application hoàn tất:

| Resource | Kết quả của kịch bản lab |
|---|---|
| prune-review | Đã được prune ở operation trước |
| prune-exempt | Có thể được dọn khi xóa Application vì chỉ có Prune=false |
| delete-review | Được dọn sau approval phù hợp cho deletion |
| delete-exempt | Được giữ theo Delete=false |

Xác minh bằng API, không chỉ ảnh chụp UI. Ghi UID/dữ liệu của `delete-exempt` còn lại và việc Application đã được xóa.

Nếu kết quả khác, lưu trạng thái hiện tại, kiểm tra đúng version, annotation live và nguồn sở hữu; không lặp lệnh xóa hàng loạt để ép kết quả khớp bảng.

Lab cố ý để lại một resource. Ghi chủ sở hữu và quyết định thu hồi riêng cho nó. Chỉ dọn đúng object lab sau khi kết thúc quan sát; không dùng xóa Namespace như cách mặc định vì namespace có thể chứa tài nguyên khác.

## 10. Khi ApplicationSet hoặc app cha quản lý Application

Một Application có thể được tạo bởi ApplicationSet hoặc nằm trong nguồn của Application cha. Khi đó có nhiều lifecycle liên quan:

```text
Nguồn cấp trên → Application CR → resource ứng dụng → dependent hoặc tài sản bên ngoài
```

Nếu mục tiêu là giữ resource khi Application do ApplicationSet sinh ra bị thu hồi, cần xem cả chính sách ở lớp ApplicationSet và resource-level retention. `preserveResourcesOnDeletion` thuộc lớp ApplicationSet, không phải tên gọi khác của `Prune=false` trên ConfigMap. [ApplicationSet Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Không chỉnh Application sinh tự động rồi bỏ qua template/generator. Nguồn cấp trên có thể tạo lại Application hoặc phục hồi policy, khiến quy trình tưởng đã dừng lại tiếp tục phát sinh thao tác.

Khi review, ghi rõ object nào bị loại khỏi nguồn của object nào. Xóa một child Application khỏi desired của app cha có thể là pruning ở lớp cha, rồi kéo theo deletion ở lớp Application con tùy cơ chế/finalizer.

## 11. Thu hồi một ngoại lệ có chủ đích

Một resource giữ lại lâu dài cần hồ sơ lifecycle, không chỉ một annotation tồn tại vô thời hạn:

| Nội dung | Câu hỏi cần có lời đáp |
|---|---|
| Chủ sở hữu | Ai nhận trách nhiệm sau khi Application biến mất? |
| Consumer | Workload hoặc hệ thống nào vẫn cần resource? |
| Nguồn cấu hình | Còn GitOps quản lý hay đã chuyển sang quy trình khác? |
| Giá trị cần giữ | Dữ liệu, danh tính, endpoint hoặc lịch sử nào quan trọng? |
| Phục hồi | Cách khôi phục đã được kiểm chứng ra sao? |
| Thu hồi | Điều kiện nào cho phép dọn và ai thực hiện? |

Khi muốn bỏ `Prune=false`, nguồn desired có thể đã không còn object đó. Vì vậy không thể chỉ “sửa lại dòng trong file đã xóa” rồi coi live đã đổi.

Chuẩn bị một bước chuyển có phạm vi: đưa resource trở lại nguồn phù hợp để cập nhật policy, hoặc áp dụng một quy trình thay đổi live được tổ chức kiểm soát. Sau đó đọc metadata và review operation thu hồi. Tránh làm cả chuyển quyền, đổi policy và xóa trong một bước không quan sát được.

Nếu resource được chuyển sang Application khác, bảo đảm nguồn cũ không tiếp tục ghi/prune và nguồn mới đã được kiểm thử cách nhận quản lý. Retention chỉ giúp giữ object qua một đường dọn; nó không hoàn tất việc bàn giao ownership.

## 12. Điều tra khi hành vi không như dự kiến

| Hiện tượng | Kiểm tra trước khi sửa |
|---|---|
| Prune=false trong Git nhưng resource vẫn bị prune | Annotation đã từng được sync xuống đúng live object chưa? |
| Chỉ có Delete=false mà mất sau một lần prune | Có nhầm hai đường pruning và Application deletion không? |
| Chỉ có Prune=false mà mất khi app bị xóa | Policy deletion có được khai báo và kiểm chứng riêng không? |
| confirm chờ dù đã đặt annotation | Approval có nằm trên Application, đúng định dạng/thời điểm và đúng instance không? |
| Application đang Terminating | Nó đang chờ approval, API, finalizer, hook hoặc controller nào? |
| Approval đã ghi nhưng không tiếp tục | Đọc message/log, quyền, clock và trạng thái operation hiện tại |
| Resource được giữ nhưng workload mất | Namespace, owner/dependent hoặc tài sản ngoài resource có bị dọn không? |
| Chính sách quay lại giá trị cũ | Nguồn Helm/Kustomize/ApplicationSet hoặc workflow nào đang đối soát? |
| Object cùng tên còn nhưng dữ liệu/UID khác | Có đường xóa/tạo lại hoặc writer khác đã hoạt động không? |

### Không biến waiting thành lỗi cần cưỡng chế

Một operation đang chờ đúng confirmation là hành vi đã được thiết kế. Trước khi bỏ annotation, gỡ finalizer hoặc ép tiến trình kết thúc, xác định ai đặt điều kiện và mục đích của nó.

Ngược lại, một resource đã có deletionTimestamp nhưng bị finalizer khác giữ lại không phải bằng chứng Argo CD đã ngăn yêu cầu xóa. Cần đọc cơ chế đang thật sự chờ, rồi xử lý đúng chủ sở hữu của điều kiện đó.

## 13. Kết quả cần đạt

Bạn cần chọn được đúng cặp Prune/Delete cho từng đường thao tác, đưa bảo vệ xuống live trước thay đổi lifecycle và phân biệt được “giữ lại” với “đang chờ xác nhận”.

Quyết định retention tốt luôn đi cùng chủ sở hữu và kế hoạch thu hồi. Quyết định xác nhận tốt dựa trên operation, revision, danh sách resource và hậu quả thực tế đã được đọc lại. Bốn tùy chọn giúp biểu đạt những quyết định đó trong GitOps, còn việc bảo toàn dữ liệu và bàn giao trách nhiệm cần được kiểm chứng trên toàn bộ lifecycle liên quan.