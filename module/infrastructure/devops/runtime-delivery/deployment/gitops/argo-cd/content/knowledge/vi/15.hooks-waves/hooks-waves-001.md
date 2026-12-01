# Phân biệt giai đoạn hook và số thứ tự sync wave

Giai đoạn hook và sync wave là hai trục dùng để điều phối một lần triển khai trong Argo CD. Giai đoạn trả lời resource tham gia ở mốc nào của quy trình; wave trả lời thứ tự nhóm resource trong giai đoạn tương ứng.

Đọc nhầm hai trục có thể khiến một hook chờ Secret chưa được tạo, một phép thử chạy sai mốc hoặc người vận hành tăng wave mà không thay đổi được nguyên nhân đang chặn triển khai.

Bài học thuộc chương **Hooks và waves** của module **DEVOPS_ARGO_CD**. Bạn sẽ đọc annotation, dự đoán thứ tự, giải thích điều kiện chờ và kiểm chứng một operation bằng thông tin phase, wave cùng kết quả từng tài nguyên.

## 1. Hai câu hỏi khác nhau trong cùng một kế hoạch

Ví dụ một lần phát hành cần chuẩn bị, triển khai và kiểm tra:

```text
Chuẩn bị trước khi cập nhật workload
Triển khai cấu hình và workload theo nhóm
Kiểm tra sau khi tài nguyên đạt điều kiện mong muốn
```

Có thể mô tả bằng hai tọa độ:

| Resource | Giai đoạn | Wave | Ý định |
|---|---|---|---|
| Job kiểm tra điều kiện đầu vào | PreSync | 0 | Thực hiện trước phần triển khai chính |
| ConfigMap cho workload | Sync | -10 | Nhóm cấu hình sớm trong phần triển khai |
| Deployment | Sync | 0 | Workload chính |
| Job smoke test | PostSync | 0 | Kiểm tra sau phần triển khai |

Giai đoạn không phải một số wave được đặt tên. Wave cũng không chuyển resource từ một giai đoạn sang giai đoạn khác.

Cách đọc ngắn:

```text
phase = mốc trong lifecycle của operation
wave  = số thứ tự nhóm bên trong mốc đó
```

## 2. Annotation hook chọn giai đoạn

Ví dụ một Job làm công việc trước sync:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
```

Trong một operation sync thông thường, những giai đoạn hay dùng gồm:

| Hook type | Mốc xử lý |
|---|---|
| `PreSync` | Trước phần áp dụng resource chính |
| `Sync` | Trong phần sync, cùng cơ chế điều phối resource chính |
| `PostSync` | Sau khi phần Sync thành công và đáp ứng điều kiện health |
| `SyncFail` | Nhánh xử lý khi sync thất bại |

`Skip` là chỉ dẫn bỏ áp dụng manifest theo cơ chế hook, không phải một bước công việc chờ thực hiện sau PostSync. Những hook cho lifecycle xóa như PreDelete/PostDelete có phạm vi và hỗ trợ phiên bản riêng; không xem chúng là những bước luôn chạy trong một lần sync có prune. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

### Resource thường có giai đoạn Sync

Deployment, Service hoặc ConfigMap không có annotation hook vẫn được điều phối như resource thông thường của giai đoạn Sync. Trong đường phân loại phase, resource không phải hook được gán Sync. [Phân loại sync phase](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_phase.go).

Một Job không tự trở thành hook chỉ vì kind là Job. Nó cần được khai báo vai trò phù hợp; nếu không, nó là resource thông thường và có lifecycle tương ứng của một resource được quản lý.

## 3. Annotation sync-wave chọn thứ tự nhóm

Ví dụ:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
```

Wave là số nguyên; nên đặt giá trị trong dấu nháy vì giá trị annotation là chuỗi. Trong cấu hình Argo CD thông thường không có annotation hoặc trọng số hook khác liên quan, wave mặc định là `0`.

| Wave mẫu | Cách đọc trong cùng giai đoạn |
|---|---|
| `-10` | Trước `0` |
| `0` | Nhóm mặc định |
| `10` | Sau `0` |
| `20` | Sau `10` |

Không cần đánh số liên tục. Khoảng cách 10, 20 chỉ giúp người đọc có chỗ thêm nhóm khi cần; nó không có nghĩa chờ 10 hay 20 giây.

Giá trị được đọc thành số nguyên trong cơ chế wave. Với chart có Helm hooks/weights, còn cần xem mapping của những annotation nguồn; đừng trộn các hệ annotation rồi chỉ đọc một giá trị riêng lẻ. [Đọc wave từ resource](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/syncwaves/waves.go).

### Wave áp dụng cho cả hook và resource thường

Resource thường:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
data:
  environment: staging
```

Đây là ConfigMap giai đoạn Sync, wave -10. Nó không trở thành PreSync.

Hook:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "10"
```

Đây là hook PreSync, wave 10. Số dương không đưa nó sang giai đoạn Sync hoặc PostSync.

## 4. Thứ tự ưu tiên là phase trước wave

Thứ tự danh nghĩa khi sắp xếp task là:

```text
phase → wave → kind → name
```

Khi phase khác nhau, không so số wave như một danh sách toàn cục độc lập. Sau phase và wave, kind/name hỗ trợ sắp xếp; engine còn có xử lý dependency đặc biệt cho một số loại resource như Namespace và CRD. [Sắp xếp sync tasks](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_tasks.go).

Ví dụ các resource độc lập đã có đầy đủ điều kiện nền tảng:

| Tên | Phase | Wave |
|---|---|---|
| `prepare` | PreSync | 100 |
| `settings` | Sync | -100 |
| `workload` | Sync | 0 |
| `verify` | PostSync | -1000 |

Thứ tự dự kiến:

```text
prepare → settings → workload → verify
```

Hook verify có wave nhỏ nhất về số học nhưng vẫn ở PostSync. Resource settings có wave âm nhưng vẫn đứng sau phần PreSync.

### Ví dụ hai hook cùng phase

```text
PreSync / -10 / prepare-credentials
PreSync /  10 / check-input
```

Lúc này wave mới thể hiện thứ tự chuẩn bị trong cùng giai đoạn. Nếu check-input phụ thuộc tài nguyên đầu, cần thêm điều kiện hoàn tất/health phù hợp, không chỉ đặt hai tên theo thứ tự alphabet.

## 5. Cùng wave không phải hợp đồng chờ từng resource hoàn tất

Một wave là một nhóm xử lý, không phải danh sách bước tuần tự theo từng dòng YAML. Engine có thể xử lý những task trong cùng nhóm theo cách không bảo đảm dependency ứng dụng được thỏa mãn chỉ nhờ tên hoặc vị trí file.

Ví dụ:

```text
Sync / 0 / Deployment api
Sync / 0 / Job use-api
```

Không nên suy rằng Job chắc chắn chỉ chạy khi endpoint API đã phục vụ đúng yêu cầu. Nếu cần một gate sau workload, mô hình hóa mốc phù hợp bằng phase/wave và kiểm tra có ý nghĩa.

### Kind/name không thay kiểm tra sẵn sàng

Kubernetes nhận manifest tạo Service trước hay sau Deployment không đồng nghĩa endpoint đã có backend sẵn sàng. Tên file `01-service.yaml` cũng không tạo một gate về khả năng phục vụ.

Đặt thứ tự rõ cho những nhóm có dependency thực tế, rồi định nghĩa điều kiện kết thúc của nhóm trước. Điều này giúp người vận hành hiểu vì sao nhóm sau chưa được xử lý.

### Không nhầm wave với tiến trình rollout

Wave không biểu thị phần trăm traffic, số replica hoặc chiến lược canary. Một Deployment trong wave 10 vẫn rollout theo spec và controller của nó. Nếu cần điều phối traffic theo giai đoạn phát hành, phải có cơ chế và tín hiệu tương ứng ngoài con số wave.

## 6. Có thứ tự còn cần điều kiện chuyển bước

Một kế hoạch triển khai thường cần cả hai phần:

```text
Thứ tự: nhóm nào được xét trước?
Điều kiện: bằng chứng nào cho phép chuyển sang nhóm tiếp theo?
```

Trong cơ chế sync, task thường có thể được chờ theo health; hook có kết quả thực thi riêng. Resource không có phép đánh giá health không tự cung cấp một gate về trạng thái nghiệp vụ ngoài cluster. [Vòng xử lý task và health](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

Ví dụ:

| Tài nguyên ở bước trước | Điều cần kiểm chứng |
|---|---|
| Deployment | Rollout và điều kiện health phù hợp |
| Job hook | Kết quả công việc, exit code/Job conditions |
| Custom resource | Health được định nghĩa theo hợp đồng trạng thái của controller |
| ConfigMap | Có object không chứng minh một dịch vụ bên ngoài đã sử dụng cấu hình |

Với custom resource, cần health check phản ánh đúng status/conditions. Không gán Healthy quá sớm chỉ để wave sau tiến lên. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

### Delay giữa wave không phải timeout của dependency

Có khoảng đệm giữa những wave để controller khác phản ứng và dữ liệu quan sát được cập nhật. Thời gian được cấu hình ở hệ thống không thể thay phép kiểm tra database, endpoint hoặc việc hoàn tất migration.

Tăng số wave hoặc tăng khoảng đệm có thể chỉ làm việc chờ lâu hơn nếu resource trước không bao giờ đạt điều kiện yêu cầu.

## 7. PreSync phải có dependency đúng lúc

Một lỗi thiết kế hay gặp:

```text
PreSync Job cần Secret credentials
Secret credentials là resource thường Sync / -100
```

Wave âm của Secret vẫn nằm trong Sync. Trong lần triển khai đầu, PreSync Job có thể chưa có Secret cần dùng. Ở lần cập nhật sau, Job có thể dùng bản Secret cũ thay vì dữ liệu của revision mới.

Hướng thiết kế cần cân nhắc:

- Cấp dependency của hook qua một nguồn nền tảng có lifecycle rõ ràng.
- Nếu dependency thuộc công việc hook, thiết kế cùng giai đoạn với wave trước và chính sách giữ/xóa phù hợp.
- Nếu công việc thực sự phải dùng trạng thái được tạo trong Sync, đánh giá lại việc chọn phase của công việc đó.

Không đưa mọi resource thành hook để né thứ tự. Khi đổi vai trò, phải đánh giá cả việc chạy lại, cleanup, ownership và tài nguyên còn cần sau operation.

### Viết một bảng dependency trước annotation

| Công việc | Cần gì tồn tại? | Cần phiên bản nào? | Điều kiện hoàn tất |
|---|---|---|---|
| Kiểm tra đầu vào | Credential và endpoint riêng | Đúng cấu hình được chọn | Kiểm tra có kết quả rõ |
| Triển khai workload | Cấu hình ứng dụng | Revision mới | Health theo resource |
| Smoke test | Đường phục vụ mới | Sau rollout mục tiêu | Tiêu chí kiểm thử đạt |

Bảng giúp chọn phase theo ý nghĩa công việc rồi mới chọn wave trong phase đó.

## 8. Nhánh thất bại không phải một chuỗi thành công dài hơn

Có thể hình dung luồng thông thường và nhánh lỗi:

```mermaid
flowchart LR
    A[PreSync] --> B[Sync theo waves]
    B --> C[Health theo điều kiện]
    C --> D[PostSync]
    A -. Lỗi khi thực thi .-> E[Xử lý thất bại]
    B -. Lỗi khi thực thi .-> E
    D -. Lỗi kiểm tra .-> E
    E --> F[SyncFail theo ngữ cảnh được hỗ trợ]
```

SyncFail phục vụ xử lý khi operation thất bại. Nó không phải bước bắt buộc sau mỗi PostSync thành công, và không tự đảo ngược mọi thay đổi đã thực hiện.

### Resource có thể đã đổi trước khi PostSync lỗi

Nếu deployment đã được áp dụng rồi smoke test thất bại, kết quả operation có thể thất bại trong khi một phần hoặc toàn bộ resource mới vẫn tồn tại. Cần đọc trạng thái thật và lựa chọn phương án xử lý có truy vết.

Đổi wave của smoke test không tạo cơ chế tự rollback dữ liệu hoặc workload. Nó chỉ thay thứ tự trong phạm vi có hiệu lực.

### Hook cần an toàn khi chạy lại

Một lần manual sync, retry hoặc self-heal có thể dẫn tới xử lý lại công việc hook tùy cấu hình. Script cần xác định kết quả mong muốn và chịu được việc thực thi lặp, đặc biệt với migration hoặc thao tác ngoài cluster.

Hook delete policy điều khiển cleanup resource hook, không chứng minh tác dụng bên ngoài đã được hoàn tác. Đọc lifecycle hook như một quyết định riêng với phase/wave. [Hook task và chính sách cleanup](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_task.go).

## 9. Phạm vi là operation của Application đang thực hiện

Hai Application độc lập không tạo một hàng đợi chung chỉ vì dùng wave khác nhau:

```text
Application A: Deployment / wave 0
Application B: Deployment / wave 10
```

Không suy B sẽ chờ A từ hai con số này. Muốn điều phối nhiều Application cần xác định lớp thực sự quản lý chúng và tín hiệu health ở lớp đó.

Nếu Application cha chứa các object Application con, wave của cha điều phối những resource Application mà cha thấy. Việc chờ cho tới khi workload bên trong con sẵn sàng phụ thuộc cách health của Application con được đánh giá/phơi bày. Không mặc định cha biết đệ quy mọi tiêu chí nghiệp vụ của con.

### Selective sync thay đổi hợp đồng hook

Chọn riêng một resource để sync qua UI hoặc CLI là selective sync. Tài liệu nêu hooks không chạy trong kiểu thao tác này và history có giới hạn tương ứng. Vì vậy, không dùng nó để thử nghiệm rằng PreSync/PostSync của một lượt triển khai đầy đủ hoạt động đúng. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

Khi báo cáo kết quả, ghi cả scope operation. “Đã sync Deployment” và “đã chạy trọn quy trình có hook” là hai bằng chứng khác nhau.

## 10. Đặt annotation ở resource đúng lớp

Đối với Job hook, annotation phải nằm ở metadata của Job mà Argo CD xử lý:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: prepare-demo
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "10"
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: prepare
          image: busybox:stable
          command: ["sh", "-c", "echo preparing; exit 0"]
```

Đây là ví dụ tối thiểu. Image cần phù hợp môi trường lab; artifact thật nên được chọn và ghim theo quy trình của hệ thống.

Nếu chỉ đặt annotation trong `spec.template.metadata`, bạn đang gắn nó cho Pod template, chưa khai báo phase/wave của chính Job mà Application quản lý.

### Kiểm tra sau render

Helm/Kustomize có thể thêm, đổi hoặc bỏ metadata. Đọc manifest cuối của Argo CD trước khi dự đoán thứ tự.

Tên annotation, chữ hoa/chữ thường của hook type và giá trị số wave phải đúng. Không dựa vào việc YAML parse thành công để kết luận engine đã đọc được ý định.

## 11. Đọc operation phase, sync phase và hook phase riêng

Ba loại thông tin có thể xuất hiện gần nhau:

| Thông tin | Ví dụ | Ý nghĩa |
|---|---|---|
| Operation phase | Running, Succeeded, Failed | Trạng thái toàn lần thực thi |
| Sync phase | PreSync, Sync, PostSync | Mốc resource/hook trong quy trình |
| Hook phase/kết quả công việc | Running, Succeeded, Failed | Kết quả của hook tương ứng |

Một PostSync hook có thể đang Running, trong khi nhiều resource Sync đã được xử lý thành công. Từ PostSync chưa nói hook đã kết thúc.

Lệnh đọc:

```bash
argocd app get phase-wave-lab --show-operation
argocd app get phase-wave-lab -o yaml
```

CLI hỗ trợ thông tin operation và đầu ra có cấu trúc để xem chi tiết. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Ví dụ PowerShell:

```powershell
$appState = argocd app get phase-wave-lab -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Application' }
$appState.status.operationState |
    Select-Object phase, startedAt, finishedAt, message
$appState.status.operationState.syncResult.resources |
    Select-Object group, kind, namespace, name, syncPhase, hookType, hookPhase, status, message
```

Wave có thể cần đọc trên annotation của manifest/live resource; không giả định mọi cột UI hoặc result đều chứa số wave trực tiếp.

## 12. Lab: phase thắng wave dù con số có vẻ ngược

Lab dùng namespace `gitops-phase-wave-lab` đã tồn tại, repository riêng và Application một nguồn Git. Tất cả hook trong bài chỉ in thông tin và chờ ngắn để quan sát, không thực hiện thao tác bên ngoài cluster.

### 12.1. PreSync wave lớn

Trong path `labs/phase-wave`, tạo manifest Job:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: phase-prepare
  namespace: gitops-phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "50"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: prepare
          image: busybox:stable
          command: ["sh", "-c", "echo PreSync-wave-50; sleep 15; exit 0"]
```

### 12.2. Hai ConfigMap ở hai wave Sync

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: phase-settings
  namespace: gitops-phase-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
data:
  release: lab-v1
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: phase-later
  namespace: gitops-phase-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "10"
data:
  release: lab-v1
```

Cả hai đều không phải hook. Dự đoán trước khi chạy: ConfigMap wave -10 vẫn được xử lý sau PreSync wave 50.

### 12.3. Sync hook wave 0 tạo một khoảng quan sát

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: phase-middle
  namespace: gitops-phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: Sync
    argocd.argoproj.io/sync-wave: "0"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: middle
          image: busybox:stable
          command: ["sh", "-c", "echo Sync-wave-0; sleep 15; exit 0"]
```

### 12.4. PostSync wave âm

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: phase-verify
  namespace: gitops-phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/sync-wave: "-100"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: verify
          image: busybox:stable
          command: ["sh", "-c", "echo PostSync-wave-minus-100; sleep 10; exit 0"]
```

Đây là quan sát thứ tự, không phải smoke test thật. Chọn image lab được phép và các policy Pod cần thiết của môi trường trước khi triển khai.

### 12.5. Application và lượt triển khai đầu

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: phase-wave-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/phase-wave
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-phase-wave-lab
```

Thay repository bằng nguồn thật, kiểm tra project/quyền và tạo Application theo quy trình lab. Không bật automated sync trong ví dụ để có mốc quan sát chủ động.

Commit/push các manifest, review rồi sync bất đồng bộ:

```bash
argocd app get phase-wave-lab --refresh --show-operation
argocd app diff phase-wave-lab
argocd app sync phase-wave-lab --async
```

`--async` gửi yêu cầu mà không chờ toàn operation hoàn tất. Dùng nó để có thể theo dõi trong khi hook đang chờ; đừng coi việc lệnh trả về là kết quả cuối. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

### 12.6. Thu bằng chứng trong lúc chạy

```bash
argocd app get phase-wave-lab --show-operation
kubectl get jobs -n gitops-phase-wave-lab
kubectl get configmaps -n gitops-phase-wave-lab
kubectl logs job/phase-prepare -n gitops-phase-wave-lab
```

Lặp việc đọc ở những mốc phù hợp. Nếu hook thành công đã được dọn, lấy kết quả từ operation hoặc log đã thu khi nó chạy.

Bảng quan sát dự kiến cho lần đầu trên namespace lab sạch:

| Mốc | Dấu hiệu cần tìm |
|---|---|
| PreSync wave 50 đang chạy | Hai ConfigMap lab chưa được áp dụng |
| Sync wave -10 đã qua | phase-settings có mặt |
| Sync hook wave 0 đang chạy | phase-later chưa được xử lý ở wave 10 |
| Sync wave 10 đã qua | phase-later có mặt |
| PostSync wave -100 đang chạy | Hai ConfigMap đã có mặt, operation chưa kết thúc |
| Operation kết thúc | Đọc phase/message cuối và kết quả từng hook |

Không cần những mốc timestamp khớp chính xác một số giây. Queue, scheduling, image pull và controller đều ảnh hưởng thời gian. Mục tiêu là chứng minh quan hệ thứ tự và điều kiện chuyển bước.

## 13. Lab lỗi: đổi wave không cứu được PreSync thất bại

Sau khi lượt đầu thành công, tạo commit mới:

- Đổi hai ConfigMap từ `lab-v1` thành `lab-v2`.
- Đổi lệnh PreSync để kết thúc bằng `exit 1`.
- Giữ những annotation phase/wave đang dùng.

Review rồi chạy sync đầy đủ, quan sát kết quả. Cần phân biệt resource live từ lượt trước với thay đổi của lượt mới:

```text
Có ConfigMap live không chứng minh Sync mới đã chạy.
Kiểm tra data.release để biết lab-v2 đã được áp dụng hay chưa.
```

Trong tình huống lab này, PreSync thất bại phải được giải thích trước khi kỳ vọng phần Sync mới tiến lên. Không hạ wave của ConfigMap xuống -1000 để cố đưa nó vượt qua PreSync.

Ghi lại revision, operation phase, hook message, log Job lỗi và giá trị hai ConfigMap. Sau đó tạo commit sửa hook có chủ đích và sync lại, ghi đây là lượt thực thi khác.

### Thử thêm một câu hỏi dự đoán

Nếu chỉ đổi PostSync từ wave -100 sang -10000, nó có thể chạy trước ConfigMap Sync wave 10 không? Câu trả lời phải dựa vào phase trước wave, rồi kiểm chứng bằng operation phù hợp nếu cần.

## 14. Chẩn đoán dựa vào nơi đang chờ

| Quan sát | Điều cần kiểm tra |
|---|---|
| Wave âm vẫn chưa chạy | Nó thuộc phase nào, phase trước đã xong chưa? |
| PreSync thiếu Secret | Secret đang là resource Sync hay dependency được cấp riêng? |
| Resource sau chưa có dòng kết quả | Chưa tới phase/wave hay ngoài scope operation? |
| Job có mặt nhưng không là hook | Annotation nằm đúng metadata Job không? |
| PostSync chưa được tạo | Phần Sync và health đã đạt điều kiện chưa? |
| Job đã biến mất | Hook cleanup policy và kết quả đã thu |
| Hook thất bại nhưng workload đã đổi | Lỗi xảy ra ở mốc nào, có phải PostSync không? |
| Hai Application không chờ nhau | Có lớp điều phối chung thật sự không? |
| Tăng wave không giải quyết chờ | Health/dependency trước có thể đạt được không? |
| Sync resource riêng không thấy hook | Có đang dùng selective sync không? |

Một chuỗi điều tra hiệu quả là đọc operation, tìm resource/hook đang chờ, xác định phase rồi mới xét wave và dependency. Cách này giữ liên hệ giữa annotation và trạng thái thực thi.

## 15. Kết quả cần đạt khi đọc một kế hoạch phase và wave

Bạn nên dự đoán được thứ tự của các nhóm trong một Application, nói rõ dependency của hook có mặt lúc nào và chỉ ra bằng chứng cho phép bước kế tiếp tiếp tục.

Phase biểu đạt mốc lifecycle, wave biểu đạt thứ tự trong mốc đó, còn health/kết quả hook cung cấp điều kiện quan sát. Kết hợp đúng ba phần giúp quá trình phân phối Kubernetes có thể giải thích và xử lý sự cố bằng dữ liệu thực tế thay vì chỉnh số wave theo phỏng đoán.