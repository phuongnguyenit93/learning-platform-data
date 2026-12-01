# Theo dõi tiến trình, kết quả từng tài nguyên và lịch sử thao tác

Sau khi bắt đầu manual sync, người vận hành cần theo dõi được bản nào đang triển khai, thao tác đã tới bước nào, resource nào thành công hoặc đang lỗi và bằng chứng nào còn lại sau đó. Một dòng resource đã apply không chứng minh toàn operation thành công; một dòng history cũng không phải nhật ký đầy đủ mọi lần thử.

Bài học thuộc chương **Đồng bộ thủ công** của module **DEVOPS_ARGO_CD**, tập trung vào quan sát và truy vết thao tác. Bạn sẽ dùng UI, CLI và status Application để đọc tiến trình, khoanh vùng kết quả từng tài nguyên và liên kết một lần triển khai với revision cùng hồ sơ thay đổi.

## 1. Xác định bốn đối tượng thông tin khác nhau

| Thông tin | Câu hỏi cần trả lời | Không được nhầm với |
|---|---|---|
| Yêu cầu sync | Đã yêu cầu triển khai gì, với options và phạm vi nào? | Kết quả cuối cùng |
| Operation | Lần thực thi đang chạy hoặc vừa kết thúc thế nào? | Trạng thái cấu hình mãi về sau |
| Trạng thái hiện tại | Desired/live đang khớp không, resource đang khỏe không? | Kết quả tại thời điểm một operation cũ |
| Deployment history | Những revision triển khai nào còn được lưu trong lịch sử? | Toàn bộ audit mọi hành động và lỗi |

Ví dụ một operation lúc 09:00 thành công. Đến 09:10, có người sửa live và Application thành OutOfSync. Kết quả operation lịch sử vẫn mô tả việc lúc 09:00; trạng thái hiện tại cần được đọc ở thời điểm 09:10.

Nếu chỉ chụp một màn hình xanh rồi dùng lại cho lần phát hành khác, bằng chứng không còn nối với đúng thao tác cần xác minh.

## 2. Ghi nhận mốc trước khi bắt đầu

Trước manual sync đã được chấp nhận theo quy trình môi trường, đề xuất ghi lại:

- Argo CD instance và tên/namespace chứa Application.
- Cluster, namespace đích và project.
- Source revision hoặc bộ revision cho Application nhiều nguồn.
- Phạm vi full sync hay một nhóm resource.
- Những options có ảnh hưởng như prune, apply strategy hoặc retry.
- Liên kết thay đổi/sự cố và người chịu trách nhiệm theo dõi.

Các lệnh đọc minh họa:

```bash
argocd app get payments-staging --refresh --show-operation
argocd app diff payments-staging
argocd app history payments-staging
```

Tên `payments-staging` là ví dụ. Dùng đúng context/namespace ứng dụng của môi trường, đặc biệt khi nhiều hệ thống có Application trùng tên.

Nếu một operation khác đang chạy, cần hiểu nó trước khi phát sinh thao tác mới. Không coi việc terminal của người khác đã đóng là bằng chứng controller đã hết công việc.

## 3. Theo dõi qua CLI sau khi yêu cầu sync

Một cách dùng thông thường:

```bash
argocd app sync payments-staging
```

CLI hiển thị tiến trình và kết quả theo cơ chế của lệnh. Nếu chủ động chạy bất đồng bộ:

```bash
argocd app sync payments-staging --async
```

`--async` cho phép lệnh tiếp tục mà không chờ ứng dụng sync xong. Mã thoát của bước gửi yêu cầu không nên được diễn giải như bằng chứng triển khai đã hoàn tất. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Sau đó theo dõi bằng các thao tác đọc:

```bash
argocd app get payments-staging --show-operation
argocd app get payments-staging -o tree
argocd app wait payments-staging --operation --sync --health --timeout 300
```

`app get` cung cấp thông tin operation và dạng cây tài nguyên; `app wait` chờ các điều kiện được chọn trong thời gian giới hạn. Khi hết timeout, đọc trạng thái thực tế thay vì tự kết luận operation đã dừng. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/), [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

### Refresh là làm mới quan sát

`--refresh` yêu cầu cập nhật thông tin khi đọc. `--hard-refresh` còn làm mới cache nguồn/target manifest liên quan. Không dùng hard refresh như cách thay thế sync hoặc cưỡng ép resource phải thành công.

Khi đang điều tra một operation, thường cần đọc message và resource status trước; hard refresh lặp liên tục không sửa lỗi quota, readiness hoặc hook.

## 4. Đọc operation phase cùng message và thời điểm

Các phase operation thường gặp:

| Phase | Cách đọc |
|---|---|
| `Running` | Operation đang xử lý hoặc chờ một điều kiện |
| `Terminating` | Quá trình kết thúc operation đã được yêu cầu và đang xử lý |
| `Succeeded` | Operation kết thúc thành công theo phạm vi và bước đã thực hiện |
| `Failed` | Operation kết thúc với kết quả thất bại |
| `Error` | Operation kết thúc ở trạng thái lỗi; cần đọc message để xác định nguyên nhân |

Không quyết định nguyên nhân chỉ từ nhãn Failed hay Error. Message, kết quả resource và log mới cho biết lỗi apply, kiểm tra, kết nối hay xử lý ở bước nào. Các trạng thái operation và result code được định nghĩa riêng trong cơ chế sync của Argo CD. [Định nghĩa operation và sync result](https://github.com/argoproj/argo-cd/blob/stable/gitops-engine/pkg/sync/common/types.go).

Cùng đọc:

- `startedAt`: lúc operation bắt đầu.
- `finishedAt`: lúc operation kết thúc nếu đã có.
- `message`: giải thích giai đoạn hiện tại hoặc lỗi.
- Revision của kết quả sync.
- Retry nếu operation có cơ chế thử lại.

Operation Running lâu không tự nghĩa là controller treo. Nó có thể đang chờ Deployment Available, Job hoàn thành, hook được dọn hoặc resource đạt health của wave trước.

## 5. Kết quả từng resource có vai trò riêng

Khi đọc bảng kết quả, trước tiên xác định đầy đủ tài nguyên bằng group, kind, namespace và name. Hai resource cùng tên ở hai namespace không phải cùng một đối tượng.

Những result code thường thấy ở resource thông thường:

| Kết quả | Ý nghĩa nên kiểm tra |
|---|---|
| `Synced` | Tài nguyên đã được xử lý áp dụng thành công trong operation tương ứng |
| `SyncFailed` | Xử lý resource không thành công; đọc message |
| `Pruned` | Tài nguyên đã được xử lý xóa theo thao tác prune |
| `PruneSkipped` | Việc prune không được thực hiện; lý do nằm trong message/options |

`Synced` trên một resource result là kết quả của thao tác, không đồng nghĩa mọi chức năng mà resource tạo ra đã hoạt động. Deployment có thể đã được apply nhưng còn chờ rollout; Service tồn tại chưa chứng minh request qua nó đạt yêu cầu.

Hook có thêm thông tin loại hook, phase sync và trạng thái hook. Field status của resource result có thể không được điền như resource thông thường; ô trống không tự chứng minh hook đã bị bỏ qua hoặc lỗi. Cần đọc đúng cấu trúc hook/result và message. [Cấu trúc ResourceResult trong Argo CD](https://github.com/argoproj/argo-cd/blob/stable/pkg/apis/application/v1alpha1/types.go).

### Không có dòng kết quả chưa chắc đã có lỗi riêng

Resource ở wave sau có thể chưa tới lượt vì wave trước đang chờ. Một scope sync chỉ chọn vài resource cũng không tạo cùng tập kết quả như full sync. Trước khi tìm lỗi ở từng dòng vắng mặt, kiểm tra phạm vi và thứ tự operation.

## 6. Phân biệt operation phase với sync phase của hook

Hai field đều có thể chứa từ “phase” nhưng mô tả hai trục khác nhau:

```text
Operation phase: Running, Succeeded, Failed...

Sync phase của resource/hook: PreSync, Sync, PostSync...
```

Một hook có thể thuộc `PostSync` nhưng trạng thái công việc hiện tại là `Running`. Application có thể đã áp dụng nhiều resource ở Sync và đang chờ chính hook đó kết thúc.

```mermaid
flowchart LR
    A[PreSync hook] --> B[Resource phase Sync theo wave]
    B --> C[Chờ điều kiện health]
    C --> D[PostSync hook]
    D --> E[Kết quả operation]
```

Argo CD tổ chức các bước theo phase, wave và điều kiện tài nguyên. Một lỗi ở bước trước có thể khiến tài nguyên phía sau chưa được apply. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Khi message cho biết chờ completion của một Job, cần đọc trạng thái/log của Job, không chỉ xem Deployment đang Healthy rồi kết luận operation đáng lẽ phải xong.

## 7. Theo dõi trong giao diện mà không phụ thuộc một bố cục cố định

Trong trang Application, tìm những nhóm thông tin sau theo phiên bản UI đang dùng:

1. Source và revision đang theo dõi.
2. Sync status và health hiện tại.
3. Operation đang chạy hoặc kết quả thao tác gần nhất.
4. Danh sách resource cùng message/kết quả.
5. History và các bản triển khai được giữ lại.

Khi mở một resource, đọc manifest live, desired/diff khi có, events và log của workload phù hợp. Tên nút và vị trí panel có thể khác giữa các phiên bản; nội dung cần xác nhận vẫn là operation, revision, định danh resource và lỗi cụ thể.

Đừng nhầm màu của cây resource hiện tại với ảnh chụp kết quả operation cũ. Một tài nguyên có thể đã thay đổi health sau thời điểm operation kết thúc hoặc được một operation khác cập nhật.

Nếu chuẩn bị bằng chứng cho bàn giao, ghi cả tên Application/instance, revision và thời điểm. Chụp một bảng không có định danh dễ khiến người nhận gắn nó với sai môi trường.

## 8. Đọc status Application bằng dữ liệu có cấu trúc

Có thể xem dữ liệu đầy đủ khi quyền truy cập cho phép:

```bash
argocd app get payments-staging -o yaml
kubectl get application payments-staging -n argocd -o yaml
```

Những đường dẫn quan trọng:

| Đường dẫn | Nội dung |
|---|---|
| `status.sync` | Kết quả đối chiếu hiện tại cùng revision liên quan |
| `status.health` | Health hiện tại |
| `status.conditions` | Điều kiện/cảnh báo/lỗi hiện hành |
| `status.operationState` | Chi tiết operation được ghi nhận |
| `status.operationState.syncResult.resources` | Kết quả resource của operation |
| `status.history` | Lịch sử triển khai còn được lưu |

Không sửa status để thay đổi kết quả. Đây là dữ liệu controller ghi nhận, không phải nơi nhập thủ công một nhãn thành công.

### Ví dụ trích thông tin bằng PowerShell

```powershell
$appState = argocd app get payments-staging -o json | ConvertFrom-Json
$appState.status.operationState |
    Select-Object phase, startedAt, finishedAt, message

$appState.status.operationState.syncResult.resources |
    Select-Object group, kind, namespace, name, syncPhase, status, hookType, hookPhase, message
```

Dùng dữ liệu có cấu trúc giúp không phải parse cột từ đầu ra terminal thay đổi độ rộng. Tuy nhiên, cần xác nhận lệnh đọc thành công trước khi dùng kết quả trong script và kiểm tra schema của phiên bản thực tế.

Nếu field không có, phân biệt “chưa có operation/kết quả tương ứng” với “không đọc được Application”. Đừng để một giá trị null trong script tự động trở thành thành công.

## 9. Khoanh vùng lỗi bằng kết quả từng tài nguyên

| Dấu hiệu | Bằng chứng bổ sung nên lấy | Hướng tiếp theo |
|---|---|---|
| `SyncFailed` và `Forbidden` | Message API, danh tính/quyền sync | Sửa quyền hoặc phạm vi được phép |
| Apply bị admission từ chối | Rule/policy và nội dung resource | Sửa khai báo phù hợp hoặc xử lý chính sách với bên sở hữu |
| Chờ health Deployment | Deployment conditions, ReplicaSet và Pod | Tìm readiness, image, scheduling, volume |
| Hook Running lâu | Job status, Pod, event, log và deadline | Xác định công việc đang chạy hay đã kẹt dependency |
| PostSync Failed | Kết quả phép thử và đường truy cập | Kiểm tra phần triển khai đã có tác dụng; không mặc định tự rollback |
| `PruneSkipped` | Prune options, resource policy và message | Xác nhận đây là lựa chọn chủ đích hay phần chưa hoàn tất |
| Resource không có trong kết quả | Scope, phase/wave trước và operation hiện hành | Xem có chưa tới lượt hoặc không thuộc phạm vi sync không |
| CLI timeout | Operation phase và resource hiện tại | Xác định cluster vẫn đang xử lý hay đã kết thúc |

Một chuỗi lệnh đọc minh họa cho workload đang chờ:

```bash
kubectl describe deployment payments -n payments-staging
kubectl get pods -n payments-staging -l app=payments
kubectl get events -n payments-staging --sort-by=.metadata.creationTimestamp
```

Với hook Job:

```bash
kubectl describe job payments-smoke -n payments-staging
kubectl logs job/payments-smoke -n payments-staging
```

Thay tên/selector cho đúng tài nguyên thật. Job có thể đã được cleanup; Events có giới hạn lưu trữ; log Pod cũ có thể không còn. Chuẩn bị thu thập trong khi thao tác nếu dữ liệu này cần cho việc bàn giao.

## 10. Deployment history cho biết gì?

```bash
argocd app history payments-staging
```

Lệnh hiển thị lịch sử triển khai Application được giữ lại, với ID và thông tin revision/thời điểm tùy đầu ra. [argocd app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/).

Cần phân biệt ba mã nhận diện:

| Mã | Phạm vi |
|---|---|
| History ID của Argo CD Application | Một entry trong lịch sử của Application đó |
| Git commit SHA hoặc chart version | Nội dung nguồn được chọn |
| Revision rollout của Kubernetes Deployment | Lịch sử Pod template của workload đó |

History ID không phải Git SHA. Revision của Deployment cũng không tự là số phiên bản phát hành toàn ứng dụng.

Với Application nhiều nguồn, giữ bộ revision theo đúng nguồn tương ứng. Một chart version riêng lẻ chưa mô tả values hoặc manifest bổ sung được dùng trong cùng lần triển khai.

### Kiểm tra đúng nguồn trong entry lịch sử

Đối chiếu history với cấu hình Application và operation. Nếu hiện tại Application đã trỏ nguồn mới, đừng gán source hiện tại cho một entry cũ mà chưa kiểm tra thông tin nguồn được ghi nhận trong entry đó.

Với Git branch, tên branch cho biết ý định theo dõi; SHA được giải quyết ở lần triển khai giúp xác định nội dung cụ thể. Hai lần deploy `main` có thể thuộc hai commit khác nhau.

## 11. Giới hạn: history không phải audit log đầy đủ

`revisionHistoryLimit` giới hạn số entry lịch sử triển khai được lưu. Tài liệu Application mô tả mặc định là `10`; đặt `0` không giữ lịch sử. Đây là cấu hình có ý nghĩa lưu trữ và phục hồi, không nên tăng vô hạn để thay hệ thống ghi nhận thao tác. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Ngoài giới hạn số entry:

- Không nên giả định mọi lần thử thất bại đều có một deployment history entry đầy đủ.
- `operationState` là trạng thái operation được giữ trên object hiện hành, không phải một danh sách bất biến chứa mọi operation từ trước tới nay.
- Resource/hook log có thể bị dọn theo lifecycle riêng.
- Application bị xóa/tạo lại có thể mất ngữ cảnh lịch sử của object cũ.

Selective sync còn có giới hạn rõ: tài liệu Argo CD nêu thao tác này không được ghi vào deployment history và không chạy hooks. Vì vậy, history không có entry chưa chứng minh không ai đã sync một resource. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

Nếu cần bằng chứng lâu dài, phối hợp hồ sơ Git/PR, log Argo CD, audit phù hợp và hồ sơ thay đổi của tổ chức. Metrics tổng hợp hữu ích cho xu hướng nhưng không thay thế kết quả chi tiết của một operation cụ thể.

## 12. Liên kết thao tác với hồ sơ thay đổi

Có thể gắn thông tin thao tác khi sync bằng khả năng CLI hỗ trợ:

```bash
argocd app sync payments-staging --info change=CHG-204 --info incident=INC-318
```

Các mã là ví dụ. Dữ liệu info hỗ trợ liên kết thao tác; không nhập token, mật khẩu hoặc nội dung bí mật vào đó. Xác minh cách lưu/hiển thị trong phiên bản đang vận hành và vẫn giữ nguồn hồ sơ chính của quy trình thay đổi.

Đề xuất một bản ghi ngắn:

```text
Application: payments-staging trên Argo CD của staging
Phạm vi: full sync, options đã được review
Nguồn: revision hoặc bộ revision cụ thể
Hồ sơ: CHG-204
Bắt đầu/kết thúc: thời điểm quan sát
Operation: phase và message cuối
Resource lỗi/chờ: định danh và nguyên nhân nếu có
Sau triển khai: sync status, health và phép thử phục vụ
Người tiếp nhận: đội sở hữu theo quy trình
```

Tính truy vết tốt khi người khác tìm được nội dung đã triển khai và kết quả thực tế mà không phải đoán từ câu “đã sync xong”.

## 13. Lab theo dõi operation thành công và hook thất bại

Lab dùng namespace `gitops-manual-lab` đã tồn tại và repository riêng. Chỉ thao tác trên môi trường thử nghiệm do bạn quản lý.

### 13.1. Resource và hook trong Git

File manifest thuộc thư mục `labs/manual-observe`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: manual-observe
  namespace: gitops-manual-lab
data:
  release: lab-v1
---
apiVersion: batch/v1
kind: Job
metadata:
  name: manual-observe-check
  namespace: gitops-manual-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 60
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: check
          image: busybox:stable
          command:
            - sh
            - -c
            - echo observing-lab-operation; sleep 20; exit 0
```

Đây là hook giả lập để có thời gian quan sát, không chứng minh một tiêu chí nghiệp vụ thật. Image tag chỉ dùng minh họa; thay bằng artifact được phép và ghim theo quy định lab nếu cần.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: manual-observe-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/manual-observe
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-manual-lab
```

Thay repository bằng nguồn thật và bảo đảm project/quyền phù hợp. Lab không bật automated sync để thao tác và mốc quan sát được chủ động.

### 13.2. Lượt thành công: theo dõi khi hook đang chạy

Sau khi tạo Application và review diff:

```bash
argocd app sync manual-observe-lab --async --info change=LAB-OBSERVE-01
argocd app get manual-observe-lab --show-operation
kubectl get jobs -n gitops-manual-lab
kubectl logs job/manual-observe-check -n gitops-manual-lab
```

Trong lúc Job còn chạy, ghi lại ConfigMap đã được xử lý ra sao, operation phase, sync phase của hook và message chờ. Sau đó chờ kết quả:

```bash
argocd app wait manual-observe-lab --operation --sync --health --timeout 120
argocd app get manual-observe-lab --show-operation
argocd app history manual-observe-lab
```

Đối chiếu source revision, mốc bắt đầu/kết thúc và entry lịch sử nếu được tạo theo thao tác tương ứng. Hook thành công có thể đã được dọn, nên việc đọc log sau cùng có thể không còn dữ liệu trực tiếp.

### 13.3. Lượt thất bại: resource đã cập nhật nhưng hook lỗi

Tạo thay đổi Git có chủ đích:

```diff
 data:
-  release: lab-v1
+  release: lab-v2
```

Đồng thời đổi lệnh hook cuối thành `exit 1`. Review và sync bản lab mới, theo dõi bằng cùng bộ lệnh.

Cần trả lời:

1. ConfigMap live đã là `lab-v2` chưa?
2. Hook thuộc PostSync nhưng trạng thái công việc cuối là gì?
3. Operation phase và message phản ánh lỗi thế nào?
4. History có giữ đầy đủ lần thử lỗi như bạn tưởng không?
5. Những bằng chứng nào phải thu thêm trước lần operation kế tiếp?

Không mặc định toàn bộ resource được hoàn tác khi hook thất bại. Lượt thử nhằm chứng minh kết quả từng tài nguyên và kết quả chung của operation cần được đọc riêng.

### 13.4. Sửa có truy vết và xác nhận trạng thái mới

Tạo commit đưa hook về kết quả thành công theo mục tiêu lab, rồi sync lại. Ghi nhận đây là lần operation khác với revision/cấu hình tương ứng, không sửa báo cáo cũ thành “chưa từng lỗi”.

So sánh `operationState` trước/sau và history còn giữ để thấy vì sao cần lưu bằng chứng khi sự cố xảy ra, thay vì chỉ dựa vào trạng thái mới nhất.

## 14. Những điều dễ làm báo cáo sai

| Kết luận vội | Cách kiểm tra đúng |
|---|---|
| Lệnh `--async` thành công nên phát hành hoàn tất | Theo dõi operation cùng health và kiểm tra phục vụ |
| Một dòng ConfigMap Synced nên toàn ứng dụng thành công | Xem resource/hook còn chờ và operation phase cuối |
| Không có history mới nên không có thao tác | Kiểm tra selective sync, kết quả lỗi và nguồn audit khác |
| History ID giống số rollout nên cùng phiên bản | Đối chiếu Git/chart revision và phạm vi từng ID |
| CLI timeout nghĩa cluster đã dừng | Đọc trạng thái operation/Job hiện tại |
| Hook không còn nghĩa nó chưa chạy | Kiểm tra cleanup policy và log đã thu |
| Operation cũ Succeeded nghĩa live hiện tại vẫn ổn | Đọc sync/health hiện tại cùng thời điểm |
| Sync lại ngay sẽ làm rõ lỗi | Thu kết quả hiện tại trước để không mất ngữ cảnh |
| Chỉ giữ screenshot màu xanh là đủ | Giữ định danh, revision, thời điểm và kết quả từng phần |

## 15. Hoàn tất theo dõi bằng một kết luận có phạm vi

Một lần theo dõi manual sync đạt mục tiêu khi bạn có thể mô tả: đã yêu cầu triển khai gì, operation nào thực hiện, resource nào áp dụng hoặc lỗi, vì sao có bước chờ, kết quả cuối cùng và trạng thái ứng dụng sau đó.

History hỗ trợ truy lại revision được triển khai, operation status hỗ trợ điều tra lần thực thi, còn trạng thái hiện tại cùng phép thử phục vụ xác nhận điều đang diễn ra. Dùng cả ba với hồ sơ thay đổi giúp thao tác thủ công vẫn có trách nhiệm và có thể giải thích trong một quy trình GitOps.