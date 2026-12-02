# Sử dụng ApplyOutOfSyncOnly và phân biệt với selective sync

`ApplyOutOfSyncOnly` giúp giảm những lần apply không cần thiết bằng cách dựa vào kết quả đối chiếu để bỏ qua resource thông thường đã khớp desired. Selective sync theo danh sách resource lại giới hạn phạm vi một operation theo lựa chọn của người vận hành.

Hai cách có thể cùng khiến ít resource được xử lý hơn, nhưng ý nghĩa về hook, deployment history và mức hoàn tất của Application khác nhau. Hiểu đúng sự khác biệt giúp tối ưu đồng bộ mà vẫn đọc được kết quả triển khai.

Bài học thuộc chương **Tùy chọn đồng bộ** của module **DEVOPS_ARGO_CD**, tập trung vào cấu hình, phạm vi và kiểm chứng hành vi trong luồng GitOps.

## 1. Phân biệt bộ lọc theo diff với lựa chọn phạm vi

Giả sử Application có ba resource:

```text
ConfigMap A: Synced
ConfigMap B: OutOfSync
ConfigMap C: OutOfSync
```

Hai yêu cầu sau trả lời hai câu hỏi khác nhau:

| Cách làm | Câu hỏi được trả lời | Ý định |
|---|---|---|
| ApplyOutOfSyncOnly trong một operation toàn Application | Resource nào cần apply theo diff? | Đồng bộ Application, bỏ bớt apply resource đã khớp |
| Chọn riêng B để sync | Tôi muốn operation này tác động resource nào? | Chỉ thực hiện phạm vi được chọn |

Với cách đầu, B và C đều nằm trong phạm vi xem xét. Với cách sau, C có thể tiếp tục lệch dù thao tác cho B kết thúc thành công.

### Tên gọi chưa đủ để nhận diện semantics

Một số mô tả có thể dùng từ “selective” theo nghĩa rộng là chọn lọc resource. Khi vận hành, hãy nói rõ:

```text
Operation toàn Application với ApplyOutOfSyncOnly=true

hoặc

Operation chọn một tập resource bằng UI/CLI
```

Cách ghi này tránh suy diễn cùng một hành vi chỉ vì hai chức năng đều có yếu tố chọn lọc.

## 2. Cấu hình ApplyOutOfSyncOnly ở Application

Ví dụ phần liên quan:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ApplyOutOfSyncOnly=true
```

Tùy chọn hữu ích khi Application có nhiều object nhưng mỗi lần thay đổi chỉ ảnh hưởng một phần nhỏ. Tài liệu hiện hành phân biệt rõ nó với selective sync theo resource: hooks vẫn được xét chạy và operation vẫn thuộc cơ chế ghi history thông thường. [Apply Resources OutOfSync Only](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#apply-resources-outofsync-only).

Có thể cấu hình bằng CLI:

```bash
argocd app set catalog-staging --sync-option ApplyOutOfSyncOnly=true
```

Nếu Application do Git, ApplicationSet hoặc lớp cha quản lý, sửa nguồn sở hữu để lựa chọn tồn tại bền vững. Một thay đổi live có thể bị nguồn cấp trên đưa về cấu hình cũ.

### Tùy chọn trên một lần yêu cầu sync

CLI cũng có cờ cho yêu cầu sync:

```bash
argocd app sync catalog-staging --apply-out-of-sync-only
```

Đây là yêu cầu dùng cách apply theo resource đang lệch; nó không tự chọn một tên resource duy nhất. Đọc các options được hỗ trợ bởi phiên bản CLI/server đang dùng. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

### Không nhầm với bật automated sync

`syncOptions` thay đổi cách một operation xử lý resource. `automated` điều khiển việc controller chủ động khởi phát operation. Một Application dùng manual sync vẫn có thể dùng ApplyOutOfSyncOnly.

## 3. Selective sync theo danh sách resource được yêu cầu thế nào?

Ví dụ CLI chọn một Deployment:

```bash
argocd app sync catalog-staging --resource apps:Deployment:catalog
```

Khi cần phân biệt resource cùng tên ở những namespace khác nhau, dùng định danh namespace phù hợp với cú pháp lệnh:

```bash
argocd app sync catalog-staging --resource apps:Deployment:catalog-staging/catalog
```

Trong UI, người vận hành có thể chọn một phần resource khi chuẩn bị sync. Điều cần ghi nhận là danh sách thực sự được yêu cầu, không chỉ tên Application.

Selective sync theo phạm vi resource có giới hạn được tài liệu nêu rõ: không chạy hooks và không ghi thao tác đó vào deployment history để rollback từ entry tương ứng. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

### Chọn một resource là một quyết định triển khai

Nếu chỉ chọn Deployment mà bỏ ConfigMap hoặc Service cần thay cùng phiên bản, thao tác có thể tạo trạng thái chuyển tiếp không đúng mục tiêu phát hành.

Trước khi chọn subset, cần biết resource được chọn có thể cập nhật độc lập hay không. Đây là trách nhiệm về phạm vi của operation, không phải lợi ích tự động có được từ việc ít API call hơn.

## 4. So sánh hook, history và trạng thái sau thao tác

Bảng dưới giả định operation toàn Application dùng strategy thông thường, không có lựa chọn khác chủ động bỏ hook:

| Tiêu chí | Toàn Application với ApplyOutOfSyncOnly | Selective sync theo resource |
|---|---|---|
| Nguồn chọn resource apply | Kết quả diff cùng logic sync | Phạm vi người dùng chọn, kết hợp điều kiện khác |
| Resource đã khớp | Có thể được bỏ qua ở bước apply | Chỉ xét trong phạm vi đã chọn |
| Sync hooks | Vẫn được xét theo cơ chế hook | Không chạy theo semantics selective sync |
| Deployment history | Được xử lý theo cơ chế history của sync đầy đủ | Thao tác subset không được ghi như bản triển khai đầy đủ |
| Resource khác đang lệch | Vẫn thuộc phạm vi Application | Có thể còn lệch sau thao tác |
| Kết luận thành công | Phải đọc operation và trạng thái sau đó | Chỉ chứng minh phạm vi được thực hiện |

Trong controller hiện hành, cấu hình lọc theo diff và danh sách resource operation được xử lý qua những nhánh riêng. Điều kiện ghi history cũng xét phạm vi operation, kết quả và dry-run. [Sync operation implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/sync.go).

Không hứa mỗi lần gọi lệnh sẽ tạo một history entry mới có thể dùng mãi. Kết quả thao tác, giới hạn lưu history và cấu hình thực tế vẫn có ý nghĩa.

### Những lựa chọn khác vẫn có thể đổi hành vi

Nếu thay strategy, chọn resource, dùng dry-run hoặc thay đổi cách chạy hook, phải đọc toàn bộ operation. Không lấy riêng một dòng ApplyOutOfSyncOnly để kết luận chắc chắn hook nào đã chạy.

## 5. Bộ lọc dựa vào diff, không chỉ vào màu trên UI

Có thể dùng mô hình khái niệm:

```text
Phạm vi Application / phạm vi resource được chọn
        ↓
Kết quả render và đối chiếu resource
        ↓
Bộ lọc apply theo trạng thái thay đổi khi option bật
        ↓
Những bước sync còn lại theo hook, phase, wave và options
```

Trong sync engine hiện hành, resource thông thường có cả desired và live, được xác định không có thay đổi, có thể được bỏ khỏi những task cần apply. Hook, resource thiếu live hoặc task có đặc điểm khác không được hiểu như một resource bình thường đã khớp. [Bộ lọc resource theo diff](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

Đây là lý do không nên mô tả tùy chọn thành “chỉ lấy đúng các dòng màu vàng trên màn hình rồi bỏ mọi thứ còn lại”. Operation có thêm cơ chế điều phối và tài nguyên đặc biệt.

### Không biến Synced thành Healthy

Synced mô tả kết quả so sánh. Một Deployment có cấu hình khớp vẫn có thể gặp lỗi runtime hoặc không sẵn sàng phục vụ.

ApplyOutOfSyncOnly nhắm vào nhu cầu apply theo khác biệt cấu hình. Nó không phải chính sách khởi động lại mọi workload không khỏe và không sửa dependency ngoài cluster bằng cách tự động reapply những resource đã khớp.

## 6. Hook vẫn cần được thiết kế và quan sát

Ví dụ Application có PostSync Job kiểm tra một tiêu chí triển khai. Khi dùng operation toàn Application với ApplyOutOfSyncOnly, việc resource thường không cần apply không tự khiến hook bị vô hiệu hóa.

Những điều cần xác định:

| Câu hỏi | Vì sao cần biết? |
|---|---|
| Hook thuộc phase nào? | Xác định mốc nó được thực thi |
| Hook có thể chạy nhiều lần không? | Một sync mới có thể lại xử lý hook |
| Delete policy giữ log được bao lâu? | Job có thể được dọn sau thành công |
| Hook đang kiểm tra tiêu chí gì? | Job thành công cần có ý nghĩa cụ thể |
| Operation có chọn subset không? | Subset có semantics khác về hook |

Phases và waves điều phối những bước triển khai theo cấu hình. Đọc chúng cùng operation thay vì chỉ đếm số resource được apply. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

### Một số ít thay đổi vẫn có thể có công việc hook đáng kể

Nếu PreSync làm migration hoặc PostSync chạy kiểm thử dài, giảm apply resource thường chưa chắc làm tổng thời gian giảm nhiều. Cần đo phần công việc đang chiếm thời gian thật.

Hook phải có deadline, tiêu chí kết thúc và cách thu bằng chứng phù hợp. Tối ưu API writes không thay việc quản lý những công việc này.

## 7. ApplyOutOfSyncOnly không tự tắt pruning

Xóa resource không còn desired là một quyết định khác với bỏ qua apply resource đã khớp. Khi operation cho phép pruning, vẫn phải đánh giá tập tài nguyên có thể bị xóa.

Ví dụ:

```text
ConfigMap A: desired/live khớp → có thể bỏ apply
ConfigMap B: desired/live khác → cần xử lý cập nhật
ConfigMap C: live còn, desired không còn → đánh giá prune
```

Không diễn giải tên ApplyOutOfSyncOnly thành “chỉ cập nhật, không xóa”. Kiểm tra `prune`, options bảo vệ từng resource, xác nhận, propagation và phạm vi operation riêng.

Một lượt preview sau review revision có thể dùng:

```bash
argocd app sync catalog-staging --apply-out-of-sync-only --prune --dry-run
```

Đây là lệnh minh họa xem trước một operation có cho phép prune. Trước khi thực thi thật, cần hiểu cả phần cập nhật và phần xóa của đúng Application/môi trường.

### Khi kết hợp với chọn resource

Nếu đồng thời chọn subset và bật lọc theo diff, đừng kỳ vọng option mở rộng phạm vi trở lại toàn Application. Ý định chọn resource và điều kiện apply cần được đọc cùng nhau.

Phần còn lại ngoài phạm vi có thể vẫn OutOfSync. Sau thao tác, luôn đọc lại trạng thái Application tổng thể.

## 8. Tùy chọn làm tăng tầm quan trọng của cấu hình diff đúng

Nếu hệ thống dùng kết quả diff để quyết định apply, những quy tắc bỏ qua khác biệt có ảnh hưởng tới tập resource được xem là cần cập nhật.

Ví dụ một field quan trọng bị ignore quá rộng có thể khiến resource trông như đã khớp theo quy tắc so sánh, dù người vận hành kỳ vọng nó được sửa.

Khi điều tra “resource không được apply”, xem:

- Desired manifest cuối cùng, gồm values và overrides.
- Những đường dẫn ignoreDifferences của Application.
- Cấu hình chuẩn hóa hoặc loại trừ ở cấp hệ thống.
- Giá trị live và kết quả diff tại thời điểm operation.
- Những lựa chọn như RespectIgnoreDifferences khi cần phân tích nội dung được gửi.

Argo CD hỗ trợ tùy biến diff theo field và manager; quy tắc nên có phạm vi cụ thể và lý do rõ. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

### Một resource OutOfSync có thể chứa cả field bị ignore

Nếu resource cần apply vì một field khác, phải tiếp tục đánh giá những field nào thực sự được gửi trong sync. Chỉ bật ApplyOutOfSyncOnly không tự diễn đạt toàn bộ ranh giới quản lý field.

Bộ lọc ở cấp resource và chính sách ở cấp field là hai lớp cần phối hợp, đặc biệt khi HPA hoặc operator cùng ghi vào object.

## 9. Lợi ích hiệu năng cần được đo ở đúng lớp

Tùy chọn thường có ích khi nhiều object đã khớp nhưng operation thông thường vẫn apply chúng. Tuy vậy, hệ thống vẫn cần có dữ liệu nguồn và đối chiếu để nhận ra object nào khớp.

Không mặc định nó loại bỏ toàn bộ chi phí render Helm/Kustomize, đọc repository, theo dõi cluster hoặc health assessment.

| Phần việc | Câu hỏi đo lường |
|---|---|
| Render và lấy nguồn | Có phải phần đang chậm nhất không? |
| Diff/so sánh | Quy tắc và số lượng resource ảnh hưởng thế nào? |
| Apply API writes | Số lần ghi có giảm khi ít resource thay đổi không? |
| Hook | Có chiếm phần lớn thời gian operation không? |
| Rollout/health | Resource thực sự cần đổi mất bao lâu để sẵn sàng? |
| Lưu kết quả operation | Tập kết quả và dữ liệu trạng thái thay đổi thế nào? |

So sánh những operation có workload và điều kiện tương đương. Ghi cả số resource, số resource thực sự đổi, revision, options và trạng thái cluster.

### Không dùng resourceVersion làm bằng chứng duy nhất

Một resourceVersion không đổi chưa tự chứng minh không có request apply; request không làm đổi nội dung có thể có hành vi khác nhau tùy API và thao tác. ManagedFields timestamp hay thời gian file local cũng không phải bộ đếm đáng tin cậy cho mọi API writes.

Nếu cần chứng minh giảm request ghi, dùng dữ liệu audit/metrics/log phù hợp với quyền và hệ thống quan sát đã có, rồi đối chiếu định danh resource cùng khoảng thời gian operation.

## 10. Đọc operation để biết thao tác nào đã được yêu cầu

Lệnh quan sát:

```bash
argocd app get catalog-staging --show-operation
argocd app get catalog-staging -o json
argocd app history catalog-staging
```

Các vùng dữ liệu hữu ích:

| Vị trí | Cần đọc |
|---|---|
| `spec.syncPolicy.syncOptions` | Lựa chọn khai báo hiện tại |
| `status.operationState.operation.sync.syncOptions` | Options của operation được ghi nhận |
| `status.operationState.operation.sync.resources` | Phạm vi resource nếu được yêu cầu |
| `status.operationState.syncResult.resources` | Kết quả resource/hook được ghi lại |
| `status.operationState.phase/message` | Tiến trình hoặc kết quả chung |
| `status.sync` và `status.health` | Trạng thái hiện tại sau thao tác |
| `status.history` | Lịch sử triển khai còn được giữ |

Ví dụ PowerShell:

```powershell
$appState = argocd app get catalog-staging -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Application' }
$appState.status.operationState.operation.sync
$appState.status.operationState.syncResult.resources |
    Select-Object group, kind, namespace, name, syncPhase, status, hookType, hookPhase, message
```

Đối chiếu schema và field có mặt trên phiên bản thực tế. Một dòng không có trong kết quả có thể do không thuộc scope, bị bỏ qua hoặc chưa đến bước xử lý; đọc operation trước khi kết luận lỗi.

Giới hạn history là một lựa chọn lưu trữ của Application, không phải kho audit vô hạn. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 11. Lab: ba ConfigMap và một PostSync hook

Lab dùng Application riêng, namespace `gitops-filter-lab` đã tồn tại và repository bạn quản lý. Không bật automated sync để có thể so sánh từng lượt thao tác.

### 11.1. Tạo nguồn ban đầu

Trong path `labs/apply-filter`, khai báo ba ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: filter-a
  namespace: gitops-filter-lab
data:
  release: lab-v1
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: filter-b
  namespace: gitops-filter-lab
data:
  release: lab-v1
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: filter-c
  namespace: gitops-filter-lab
data:
  release: lab-v1
```

Thêm hook riêng:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: filter-observe
  namespace: gitops-filter-lab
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
        - name: observe
          image: busybox:stable
          command:
            - sh
            - -c
            - echo observing-apply-filter; sleep 10; exit 0
```

Hook chỉ giả lập thời gian quan sát, không chứng minh một tiêu chí nghiệp vụ. Thay image bằng artifact được phép của lab và ghim phù hợp nếu môi trường yêu cầu.

### 11.2. Application đầy đủ

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: apply-filter-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/apply-filter
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-filter-lab
  syncPolicy:
    syncOptions:
      - ApplyOutOfSyncOnly=true
```

Thay repository, kiểm tra project/quyền và tạo Application theo mô hình lab. Commit nguồn ban đầu, review rồi sync:

```bash
argocd app diff apply-filter-lab
argocd app sync apply-filter-lab
argocd app get apply-filter-lab --show-operation
argocd app history apply-filter-lab
```

Xác nhận cả ba ConfigMap có `lab-v1`, hook được xử lý và operation thành công trước lượt tiếp theo.

### 11.3. Chỉ đổi B rồi sync toàn Application

Trong Git, đổi `filter-b.data.release` thành `lab-v2`, giữ A và C. Commit và ghi SHA mới.

```bash
argocd app get apply-filter-lab --refresh --show-operation
argocd app diff apply-filter-lab
argocd app sync apply-filter-lab
argocd app get apply-filter-lab --show-operation
argocd app history apply-filter-lab
```

Thu bằng chứng:

- Revision có thay đổi B đã được đọc.
- B được cập nhật còn A/C vẫn ở nội dung ban đầu.
- Operation không yêu cầu một resource subset.
- PostSync hook vẫn được xử lý theo cấu hình.
- History phản ánh cơ chế của sync đầy đủ thành công trong cấu hình lab.

Nếu Job đã được dọn, đọc kết quả hook trong operation hoặc log đã thu khi nó chạy. Không dùng việc Job không còn để kết luận hook bị bỏ qua.

### 11.4. Đổi A và C, nhưng chỉ chọn A

Tạo commit mới đổi A và C thành `lab-v2`. Xác nhận cả hai resource đang lệch, ghi history trước thao tác rồi chạy:

```bash
argocd app history apply-filter-lab
argocd app sync apply-filter-lab --resource :ConfigMap:gitops-filter-lab/filter-a
argocd app get apply-filter-lab --show-operation
argocd app history apply-filter-lab
kubectl get configmap filter-a filter-c -n gitops-filter-lab -o yaml
```

Cần phân tích:

1. A đã cập nhật theo phạm vi được chọn chưa?
2. C còn `lab-v1` dù desired đã là `lab-v2` không?
3. Application còn OutOfSync ở resource nào?
4. Hook có bị bỏ qua theo selective sync không?
5. Có entry deployment history cho riêng thao tác subset này không?

Option ApplyOutOfSyncOnly vẫn nằm trong Application, nhưng việc chọn A làm operation có scope riêng. Không dùng lựa chọn lọc theo diff để suy rằng C cũng được xử lý trong lượt đó.

### 11.5. Hoàn tất Application bằng một operation phù hợp

Review lại toàn bộ diff rồi sync Application không chọn subset:

```bash
argocd app sync apply-filter-lab
argocd app get apply-filter-lab --show-operation
kubectl get configmap filter-a filter-b filter-c -n gitops-filter-lab -o yaml
```

Đối chiếu resource còn lệch, hook và trạng thái sau cùng. Ghi kết quả từng lượt riêng để nhìn rõ thao tác subset có thể thành công trong khi Application chưa hoàn tất desired.

## 12. Khi nào nên dùng từng cách?

| Mục tiêu | Hướng lựa chọn |
|---|---|
| Đồng bộ Application lớn, phần lớn object không đổi | Đánh giá ApplyOutOfSyncOnly cùng dữ liệu đo |
| Giữ quy trình hook của một lượt triển khai toàn app | Operation toàn app với options đã kiểm chứng |
| Xử lý có chủ đích một resource độc lập | Selective sync sau đánh giá dependency |
| Muốn bỏ qua một lỗi mà các resource khác phụ thuộc | Điều tra phụ thuộc trước khi chọn subset |
| Muốn giảm render time nhưng apply vốn nhỏ | Tìm chi phí render/nguồn thay vì giả định option sẽ giải quyết |
| Cần reapply resource đang khớp cho một mục tiêu cụ thể | Đánh giá tạm thay bộ lọc và thực hiện operation có phạm vi rõ |
| Cần bảo đảm không xóa resource | Review prune/options và phạm vi riêng |

Nếu tạm đổi lựa chọn persistent, cập nhật nguồn sở hữu và đọc cấu hình hiệu lực trước thao tác. Sau đó đưa policy về trạng thái mong muốn, có bản ghi lý do và kết quả.

## 13. Những cách diễn giải dễ gây lỗi vận hành

| Diễn giải vội | Cách kiểm tra đúng |
|---|---|
| ApplyOutOfSyncOnly chính là chọn một resource | Đọc scope operation và nguồn bộ lọc |
| Bật option thì hooks sẽ không chạy | Xem strategy/scope và kết quả hook |
| Resource subset có history như deploy đầy đủ | Kiểm tra giới hạn selective sync |
| Operation chọn A thành công nên app đã xong | Đọc resource khác còn lệch |
| Ít dòng kết quả nghĩa controller bị lỗi | Kiểm tra resource bị lọc hoặc ngoài scope |
| Option tự bảo vệ khỏi prune | Đọc pruning riêng |
| Resource Synced chắc chắn đang phục vụ tốt | Đọc health và phép thử phù hợp |
| Bỏ qua diff ở một field luôn ngăn field đó bị ghi | Xem nội dung sync của resource khi field khác thay đổi |
| API writes giảm nghĩa render cũng giảm tương đương | Đo riêng từng phần công việc |

Khi một kiểm tra nghiệp vụ chỉ nằm trong hook, thao tác subset sẽ cần quyết định rõ về cách xác nhận kết quả. Đừng mô tả việc bỏ hook là đã thực hiện cùng quy trình triển khai nhưng nhanh hơn.

## 14. Kết quả cần đạt khi dùng bộ lọc apply

Bạn nên giải thích được resource nào thuộc phạm vi operation, resource nào được bỏ apply vì đã khớp, hook nào được xử lý và phần desired nào còn chưa hoàn tất sau thao tác.

ApplyOutOfSyncOnly giúp giảm công việc apply trong một quy trình đồng bộ đã xác định. Selective sync thể hiện quyết định thu hẹp phạm vi triển khai. Khi ghi rõ hai ý định và kiểm chứng bằng operation, history cùng trạng thái live, việc tối ưu vẫn giữ được khả năng truy vết của GitOps.