# Xử lý hook lỗi, treo hoặc bị chạy lại

Khi một hook không kết thúc như mong muốn, người vận hành cần biết công việc chưa được tạo, đã thất bại, còn đang xử lý hay đã được tạo lại bởi một lượt khác. Những tình huống này có thể cùng xuất hiện dưới một operation Running, nhưng nguyên nhân và cách khôi phục khác nhau.

Bài học thuộc chương **Hooks và waves** của module **DEVOPS_ARGO_CD**. Trọng tâm là thu bằng chứng, xác định phạm vi tác động và sửa có truy vết trước khi thử lại, đặc biệt khi hook đã tác động tới database hoặc hệ thống ngoài Kubernetes.

## 1. Đọc ba loại trạng thái riêng

| Lớp | Ví dụ | Câu hỏi nó trả lời |
|---|---|---|
| Operation Argo CD | Running, Succeeded, Failed, Error | Toàn lần thực thi đang ở đâu? |
| Hook trong quy trình | PreSync, Sync, PostSync | Công việc thuộc mốc triển khai nào? |
| Resource thực thi | Job/Pod conditions, exit code, events | Kubernetes đã chạy công việc như thế nào? |

Một PostSync hook đang Running không có nghĩa phần workload Sync chưa được apply. Một PreSync hook chưa thành công có thể làm những resource phía sau chưa được xử lý.

Nếu PostSync thất bại sau khi workload đã đổi, không mặc định Argo CD đã đưa workload về phiên bản trước. Phase giúp xác định phần nào có thể đã có tác dụng trước lúc lỗi.

### Phân loại tình huống đầu tiên

```text
Không thấy hook resource
Có hook nhưng chưa có tiến trình chạy
Có tiến trình nhưng chưa kết thúc
Job đã Failed hoặc Complete
Có resource khác mang cùng tên nhưng khác UID
```

Bắt đầu từ một quan sát cụ thể rồi kiểm tra operation liên quan, thay vì sync thêm để xem lần sau có tự hết lỗi không.

## 2. Thu bằng chứng trước khi cleanup hoặc tạo lượt mới

Một bộ dữ liệu tối thiểu:

- Argo CD instance, Application và namespace chứa Application.
- Revision hoặc bộ revision, cấu hình source và operation đang được điều tra.
- Phase, wave, tên/namespace/UID của hook.
- Job spec, status, conditions, deadline và các Pod thuộc Job.
- Logs, exit code, events và thời điểm quan sát.
- Những tác động ngoài cluster đã xác nhận hoặc chưa xác định.

Lệnh đọc minh họa:

```bash
argocd app get catalog-staging --show-operation
argocd app get catalog-staging -o yaml
kubectl get job catalog-precheck -n catalog-staging -o yaml
kubectl describe job catalog-precheck -n catalog-staging
kubectl get pods -n catalog-staging -l batch.kubernetes.io/job-name=catalog-precheck
```

Thay tên cho đúng tài nguyên thật. `app get` hỗ trợ thông tin operation và output có cấu trúc để nối kết quả với đúng lần thực thi. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

### Logs phải thuộc đúng Pod và container

```bash
kubectl logs POD_NAME -n catalog-staging -c step --timestamps
kubectl describe pod POD_NAME -n catalog-staging
```

Nếu container trong cùng Pod đã restart và log trước còn được giữ, có thể đọc thêm:

```bash
kubectl logs POD_NAME -n catalog-staging -c step --previous --timestamps
```

`--previous` không lấy log của mọi Pod cũ. Với nhiều Pod của một Job, xác định từng Pod cần đọc; lệnh logs theo Job có thể không đại diện đủ mọi lần thử. [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/).

Đối chiếu ownerReferences/UID để không trộn Pod của Job cũ với Job mới cùng tên.

## 3. Dùng một cây quyết định ngắn để chọn hướng điều tra

```mermaid
flowchart TD
    A[Hook chưa đạt kết quả mong muốn] --> B{Có Job hoặc resource hook?}
    B -- Không --> C[Scope, phase, render, quyền tạo, cleanup]
    B -- Có --> D{Job có kết quả cuối?}
    D -- Failed --> E[Conditions, exit code, events và tác động đã có]
    D -- Chưa --> F{Pod đã chạy được chưa?}
    F -- Chưa --> G[Scheduling, image, volume, admission]
    F -- Rồi --> H[Log tiến độ, dependency, timeout, lock]
    D -- Complete --> I[Đối chiếu operation, kết quả thực và cleanup]
    E --> J[Quyết định sửa và thử lại có điều kiện]
    G --> J
    H --> J
    I --> J
```

Cây chỉ định hướng lấy dữ liệu. Một Job có thể trải qua nhiều lỗi theo thời gian; cần đọc message và timestamp thay vì giữ chẩn đoán đầu tiên mãi.

Khi hook tác động hệ thống ngoài cluster, thêm một nhánh kiểm tra ở hệ thống đó trước khi kết luận chạy lại là an toàn.

## 4. Không thấy hook: chưa đến lượt hay đã được dọn?

Những khả năng cần phân biệt:

| Khả năng | Bằng chứng cần tìm |
|---|---|
| Hook không có trong manifest cuối | Render từ đúng revision, values và overlays |
| Annotation sai chỗ hoặc sai giá trị | Metadata của resource Argo CD quản lý |
| Phase/wave trước chưa xong | Operation message và kết quả task trước |
| Đang sync một resource subset | Scope operation và semantics selective sync |
| API từ chối tạo Job | Sync result, admission/RBAC message |
| Job đã được cleanup | Delete policy, operation result, log đã lưu |
| Đang chờ xóa hook trước khi tạo lượt mới | Deletion timestamp, finalizer, message Pending deletion |

Nếu PreSync cần Secret mới nhưng Secret còn là resource thường của phase Sync, hook có thể chưa dùng được dependency đúng phiên bản. Đổi số wave mà không sửa mốc lifecycle chưa chắc giải quyết được.

### Bằng chứng trống không phải kết quả thành công

Không có Job và không có log có thể chỉ là hệ quả cleanup. Hãy lấy kết quả operation hoặc dữ liệu quan sát đã lưu, không điền giả một kết luận “hook chưa chạy”.

## 5. Job Failed: phân biệt nguyên nhân ban đầu với cơ chế dừng

| Dấu hiệu | Cần đọc sâu hơn |
|---|---|
| Exit code khác 0 | Lỗi ứng dụng, đầu vào, dependency hoặc kiểm tra nào? |
| OOMKilled | Giới hạn/tài nguyên và hành vi tiến trình |
| BackoffLimitExceeded | Những Pod/container nào thất bại trước đó? |
| DeadlineExceeded | Công việc không xong trong thời hạn vì sao? |
| Forbidden/admission từ chối | Danh tính và chính sách tại bước nào? |
| ImagePull hoặc volume error | Công việc đã thực sự chạy code hay chưa? |

`BackoffLimitExceeded` và `DeadlineExceeded` mô tả cơ chế kết thúc, chưa thay chẩn đoán nguyên nhân. Cần log và events để tìm lỗi đầu tiên có thể hành động được.

Kubernetes Job có thể thử lại theo backoff, dùng deadline giới hạn thời gian và có những trường hợp tiến trình được khởi động hơn một lần. Vì thế, Job không cung cấp lời hứa “chạy đúng một lần” cho tác dụng nghiệp vụ. [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

### Không ép exit 0 để vượt gate

Nếu script không đạt tiêu chí nhưng trả 0, Argo CD có thể nhận kết quả thành công của hook trong khi mục tiêu chưa hoàn tất. Sửa tiêu chí và cách báo kết quả thay vì làm mất tín hiệu lỗi.

Với PostSync smoke test, xác minh phép thử nhắm đúng endpoint, namespace, revision và dữ liệu. Một test cấu hình sai không chứng minh workload lỗi, nhưng vẫn cần được sửa có thể truy vết.

## 6. Running lâu: xác định công việc có đang tiến triển không

Trước tiên tìm Pod. Nếu Pod chưa chạy, đọc scheduling, image pull, mount volume, Secret và admission. Nếu container đã chạy, tìm tín hiệu tiến độ thay vì chỉ nhìn duration.

Bảng điều tra:

| Dấu hiệu | Câu hỏi tiếp theo |
|---|---|
| Không có Pod | Job controller có tạo được Pod không? |
| Pending | Thiếu tài nguyên, node phù hợp hay volume? |
| ContainerCreating | Mount, image hoặc runtime còn chờ gì? |
| Init container chưa xong | Dependency nào đang chặn trước tiến trình chính? |
| Log dừng ở kết nối | Có timeout mạng, DNS, credential hay endpoint sai? |
| Log chờ lock | Ai giữ lock, công việc cũ còn chạy không? |
| Tiến trình chờ tương tác | Script có đòi nhập mật khẩu/xác nhận không? |
| Thời gian tăng nhưng không có mốc | Có timeout và log tiến độ đủ để vận hành không? |

Không tăng wave để sửa một kết nối database đang treo. Wave xác định thứ tự nhóm, không giới hạn thời gian một request mạng.

### Chọn nhiều lớp thời hạn có mục đích

```text
Timeout thao tác ngoài: một request hoặc bước cụ thể
Deadline Job: giới hạn công việc Kubernetes
Timeout lệnh CLI: thời gian người gọi chờ phản hồi
Retry operation: chính sách thử lại của Argo CD
```

Các lớp có ý nghĩa khác nhau. Lệnh CLI hết thời gian chờ không tự chứng minh Job đã dừng. Deadline Job cũng không chứng minh công việc bên ngoài đã bị hủy nếu request trước đó đã được chấp nhận.

Một hook nên kết thúc với thông điệp đủ để biết bước nào chưa đạt, thay vì chờ vô hạn và buộc người vận hành đoán.

## 7. Chạy lại ở tầng nào? So danh tính trước khi sửa

Có ít nhất ba tầng lặp:

| Tầng | Dấu hiệu phân biệt | Điều nên kiểm tra |
|---|---|---|
| Container/Pod trong Job | Cùng Job UID, container restart hoặc Pod khác | restartPolicy, backoff, node failure |
| Retry của operation | Cùng ngữ cảnh operation, có thông tin retry | syncPolicy.retry, message, đầu vào đang dùng |
| Một operation khác | Mốc bắt đầu/revision/người khởi phát mới | Manual sync, auto-sync, self-heal, source change |

Cùng tên Job không có nghĩa cùng lần chạy. `BeforeHookCreation` có thể dẫn tới Job mới cùng tên nhưng UID khác.

### Ghi một bảng lineage đơn giản

```text
Application + revision/bộ revision
Operation startedAt + người/cơ chế khởi phát
Hook namespace/name/UID
Pod name/UID + container restart count
Mã công việc hoặc migration ở hệ thống đích
```

Bảng giúp trả lời liệu cùng chương trình đã bị restart, Job được tạo lại hay một lần phát hành khác đang dùng cùng tên hook.

### self-heal và revision mới khác với retry vô hạn

Manual sync, một lần triển khai đầu vào mới hoặc self-heal có thể làm hook được xử lý lại theo operation. Cấu hình retry cũng tạo những lần thử trong phạm vi riêng; các quy tắc tránh lặp cùng revision/tham số vẫn cần được đọc.

Đừng suy auto-sync bật thì một lỗi sẽ được thử lại mãi. Xem policy và kết quả lần trước của đúng Application. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 8. Cleanup policy ảnh hưởng cả việc chạy lại và bằng chứng

Những lựa chọn thường gặp:

| Policy | Ý nghĩa cần xét khi điều tra |
|---|---|
| `BeforeHookCreation` | Hook cũ có thể bị xóa trước khi tạo lượt mới |
| `HookSucceeded` | Hook đủ điều kiện được dọn sau thành công theo lifecycle |
| `HookFailed` | Hook lỗi có thể bị dọn, cần nguồn log/bằng chứng khác |

Trong cơ chế hiện hành, không khai báo policy có thể dẫn tới giả định BeforeHookCreation. Đừng dùng sự thiếu một dòng annotation như bằng chứng object cũ sẽ luôn được giữ. [Hook delete policies](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/hook/delete_policy.go).

Ví dụ giữ hook thất bại để đọc trước lần tiếp theo:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
```

Ngay cả với cấu hình này, lần sync tiếp theo có thể xóa bản lỗi trước. Thu log và status trước khi gửi yêu cầu mới.

### Không để TTL tranh việc đọc kết quả hook

Kubernetes hỗ trợ TTL cleanup cho Job đã kết thúc. [Automatic Cleanup for Finished Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/).

Với hook Job, nên dùng lifecycle cleanup do Argo CD điều phối. Tài liệu hiện hành lưu ý Job có thể bị TTL dọn trước lúc Argo CD đọc kết quả, làm việc quan sát/xử lý hook khó hơn. [Hook lifecycle and cleanup](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/#hook-lifecycle-and-cleanup).

Nếu cần lưu lâu, dùng log tập trung và hồ sơ operation, không để một Job thành nơi lưu duy nhất cho bằng chứng sự cố.

## 9. Kết thúc operation có phạm vi riêng

Sau khi thu bằng chứng và quyết định không tiếp tục operation hiện hành, có thể dùng thao tác điều khiển phù hợp:

```bash
argocd app terminate-op catalog-staging
argocd app get catalog-staging --show-operation
```

Đọc trạng thái sau yêu cầu; đừng coi lệnh trả về là bằng chứng toàn bộ công việc đã chấm dứt. [argocd app terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/).

Trong implementation hiện hành, termination có xử lý những hook đang chạy, bao gồm việc dọn tài nguyên hook liên quan. Tuy nhiên, tác dụng đã gửi tới hệ thống ngoài không tự được đảo ngược bởi việc xóa Pod/Job. [Terminate hook tasks](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

Ví dụ một hook gửi yêu cầu tạo tác vụ database rồi bị dừng: tác vụ đó có thể còn tiến hành ở phía database. Kiểm tra trạng thái đích trước khi tạo thêm một hook làm cùng việc.

### Tắt automation không thay thao tác hủy

Đổi policy tự động điều khiển việc khởi phát tiếp theo, không phải một transaction rollback của operation đã chạy. Nếu Application do lớp cha/ApplicationSet quản lý, thay policy phải đi qua nguồn sở hữu tương ứng.

Chỉ xóa Job trực tiếp cũng có thể làm controller xử lý lại hoặc làm mất bằng chứng. Quyết định cleanup cần khớp trạng thái operation và ý định chạy lại.

## 10. Quyết định thử lại theo mức chắc chắn về tác dụng

| Tình trạng đã xác minh | Hướng xử lý |
|---|---|
| Code chưa chạy do image/permission | Sửa dependency rồi kiểm tra lại scope |
| Công việc đọc thuần thất bại tạm thời | Retry có giới hạn và bằng chứng nguyên nhân |
| Công việc ghi có mã idempotency đã kiểm tra | Xác nhận trạng thái đích rồi thử theo cùng hợp đồng |
| Không biết yêu cầu ngoài đã hoàn tất chưa | Tra trạng thái hệ thống đích trước |
| Đã ghi một phần dữ liệu | Phục hồi/tiếp tục theo quy trình của ứng dụng |
| Hai tiến trình có thể cùng làm một việc | Giải quyết concurrency/lock trước khi thử thêm |
| Hook kiểm tra sai tiêu chí | Sửa nguồn và báo riêng kết quả cũ |

Một lần thử lại cần có điều kiện bắt đầu, giới hạn và tiêu chí kết thúc. Bấm Sync liên tiếp không tạo thêm thông tin nếu nguyên nhân và tác dụng vẫn chưa được xác định.

### Sửa nguồn theo revision có thể truy lại

Nếu lỗi ở script, image, command hoặc dependency khai báo, tạo thay đổi ở nguồn sở hữu. Đọc manifest mới và revision trước khi sync; một commit mới không có tác dụng nếu Application vẫn dùng cấu hình cũ hoặc giá trị bị override.

Không sửa status Application/Job để biến thất bại thành thành công. Kết quả thực thi là bằng chứng, không phải nơi nhập kết luận mong muốn.

## 11. Thiết kế hook chịu được việc lặp và cạnh tranh

Những thành phần thường cần khi hook thực hiện ghi:

- Khóa nghiệp vụ ổn định cho một công việc, chẳng hạn migration ID.
- Nơi lưu bền vững kết quả đã hoàn tất.
- Cơ chế tránh hai tiến trình cùng thực hiện một tác vụ không thể song song.
- Cách nhận biết và xử lý trạng thái đang làm dở.
- Timeout, log mốc tiến độ và kết quả kiểm tra sau ghi.

Mã giả cho một hợp đồng có chủ đích:

```text
Đọc trạng thái công việc theo business key
Nếu đã hoàn tất đúng mục tiêu: trả kết quả thành công có kiểm chứng
Nếu đang do lượt khác xử lý: chờ có giới hạn hoặc báo trạng thái rõ
Nếu cần thực hiện: giành quyền xử lý theo cơ chế hệ thống đích
Thực hiện thay đổi và xác minh kết quả
Lưu kết quả bền vững trước khi báo hoàn tất
```

Đây là mô hình thiết kế, không phải một script bảo đảm transaction cho mọi database/API. Cơ chế thật phải dựa trên khả năng của hệ thống đích.

### Job UID không phải khóa nghiệp vụ ổn định

UID mới cho mỗi lượt tạo lại giúp truy vết lần chạy, nhưng nếu dùng nó làm mã nghiệp vụ duy nhất thì hệ thống đích có thể coi mọi retry là công việc mới.

Ngược lại, chỉ dùng tên Application cho mọi migration có thể làm các thay đổi khác nhau bị nhầm thành một. Chọn business key theo tác vụ, dùng operation/Job/Pod ID cho lineage.

## 12. Lab: lỗi, deadline, sửa và chạy lại

Lab dùng một PreSync Job và ConfigMap ở namespace `gitops-hook-recovery-lab` đã tồn tại. Công việc chỉ in thông tin và kết thúc/chờ; không gọi hệ thống bên ngoài.

### 12.1. Hook thất bại có chủ đích

Trong path `labs/hook-recovery`, tạo:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: hook-recovery-step
  namespace: gitops-hook-recovery-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 45
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: step
          image: busybox:stable
          command: ["sh", "-c", "echo lab-attempt-failed; exit 1"]
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: hook-recovery-result
  namespace: gitops-hook-recovery-lab
data:
  release: lab-v1
```

Image dùng minh họa; thay bằng artifact được phép/ghim phù hợp và bổ sung policy Pod theo môi trường lab.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: hook-recovery-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/hook-recovery
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-hook-recovery-lab
  syncPolicy:
    retry:
      limit: 0
```

Thay repository, kiểm tra project/quyền/schema và tạo Application theo mô hình lab. Không bật automated sync; retry được đặt rõ để tách những lượt thử của bài.

Commit/push và ghi SHA A, review rồi sync:

```bash
argocd app diff hook-recovery-lab --revision REPLACE_WITH_SHA_A
argocd app sync hook-recovery-lab --revision REPLACE_WITH_SHA_A --async
argocd app get hook-recovery-lab --show-operation
kubectl get job hook-recovery-step -n gitops-hook-recovery-lab -o yaml
kubectl logs job/hook-recovery-step -n gitops-hook-recovery-lab -c step --timestamps
kubectl get configmap hook-recovery-result -n gitops-hook-recovery-lab
```

Với tên mới chưa tồn tại trong lab, ConfigMap phía Sync chưa được tạo sau PreSync lỗi. Ghi Job UID, Pod UID, exit code và message trước lượt tiếp theo.

### 12.2. Hook chờ lâu nhưng có deadline

Sau khi operation A đã kết thúc và bằng chứng được giữ, tạo commit B đổi command:

```yaml
command: ["sh", "-c", "echo lab-waiting; sleep 300; exit 0"]
```

Giữ Job deadline 45 giây. Review và sync B. Trong khi Pod đang chạy, lấy log, Job conditions và operation message.

Nếu tiến trình tới được lệnh sleep, deadline của Job dự kiến kết thúc công việc trước khi nó ngủ xong. Đọc reason thực tế thay vì chờ hơn 300 giây rồi cho rằng hook treo vô hạn.

Nếu Pod chưa chạy vì image/scheduling, kết quả quan sát phải ghi nguyên nhân đó. Một deadline hết hạn chưa chứng minh tiến trình chính đã chạy 45 giây.

### 12.3. Sửa thành công qua commit C

Thu bằng chứng B và xác nhận operation đã kết thúc. Tạo commit C:

```yaml
command: ["sh", "-c", "echo lab-completed; sleep 5; exit 0"]
```

Đồng thời đổi ConfigMap thành `release: lab-v2`. Review/sync C và đối chiếu:

```bash
argocd app sync hook-recovery-lab --revision REPLACE_WITH_SHA_C --async
argocd app get hook-recovery-lab --show-operation
kubectl get configmap hook-recovery-result -n gitops-hook-recovery-lab -o yaml
```

Hook thành công có thể được dọn theo policy; thu log khi nó còn chạy hoặc dùng kết quả operation đã ghi nhận. Xác nhận ConfigMap lab-v2 và operation cuối thay vì chỉ thấy Job biến mất.

### 12.4. Sync đầy đủ lại cùng C và quan sát danh tính

Sau khi C đã thành công, thực hiện một lượt manual sync đầy đủ nữa trong lab. Không chọn riêng ConfigMap, vì mục tiêu là quan sát lại workflow có hook.

Ghi mốc operation mới và Job UID/Pod UID trong lúc Job chạy. Đối chiếu với lượt C trước để thấy nội dung ConfigMap có thể không đổi nhưng công việc hook vẫn cần được thiết kế chịu lặp theo lifecycle.

Đừng dùng bài thực hành này để suy rằng một script ghi dữ liệu thật có thể lặp an toàn. Script lab chỉ echo/sleep; ứng dụng thật cần hợp đồng idempotency và concurrency riêng.

## 13. Những cách khắc phục dễ làm mất kiểm soát

| Phản ứng vội | Vấn đề còn lại |
|---|---|
| Sync liên tục khi hook lỗi | Có thể tạo thêm lượt mà chưa hiểu tác dụng |
| Xóa Job trước khi đọc log | Mất dữ liệu điều tra và có thể kích hoạt xử lý tiếp |
| Thêm HookFailed để làm sạch ngay | Cần nguồn giữ bằng chứng khác |
| Tăng mọi timeout | Lỗi dependency có thể vẫn không thể tự hết |
| Tăng wave để chữa kết nối treo | Thứ tự không sửa được request không có giới hạn |
| Trả exit 0 dù kiểm tra không đạt | Gate báo thành công sai |
| Dùng force để sửa mọi lỗi immutable Job | Chưa quyết định đúng lifecycle và khả năng chạy lại |
| Tắt auto-sync rồi coi mọi tiến trình đã dừng | Operation cũ và công việc ngoài có phạm vi riêng |
| Xóa finalizer theo thói quen | Có thể bỏ qua cleanup và mất liên hệ trách nhiệm |
| Dùng Pod UID làm mã tác vụ mới mỗi retry | Có thể thực hiện lại tác dụng nghiệp vụ |

Một cách sửa tốt phải chỉ ra đã xử lý nguyên nhân nào và vì sao điều kiện thử tiếp theo khác với lần thất bại trước.

## 14. Chuẩn bị hook để vận hành được từ trước sự cố

Một hook có thể vận hành nên có chủ sở hữu, mô tả công việc, tiêu chí thành công và cách xử lý thất bại. Mỗi dependency cần có timeout phù hợp; mọi bí mật phải được cấp theo cơ chế được quản lý, không in vào log.

Log nên chứa mã tác vụ, mốc bước và kết quả có thể đối chiếu. Những dữ liệu nhạy cảm như credential, token hoặc nội dung riêng của người dùng không cần xuất hiện để chứng minh hook đang hoạt động.

Với công việc rất dài hoặc nhiều bước có trạng thái, cân nhắc controller/workflow thể hiện tiến độ qua API phù hợp thay vì giữ một shell hook chờ vô hạn. Argo CD có thể dùng trạng thái tài nguyên đó trong kế hoạch phân phối, còn chủ công việc quản lý vòng đời thực thi.

### Bản ghi bàn giao ngắn

```text
Hook và phase/wave:
Revision/operation đang điều tra:
Job/Pod UID và những lần thử đã xác định:
Nguyên nhân lỗi hoặc bước chờ:
Tác dụng đã xảy ra/chưa xác định ở hệ thống đích:
Biện pháp đã áp dụng và nguồn thay đổi:
Điều kiện thử lại cùng giới hạn:
Kết quả sau khôi phục và phần việc còn lại:
```

## 15. Kết quả cần đạt khi xử lý hook sự cố

Bạn nên giải thích được hook đang ở trạng thái nào, tầng nào gây chạy lại, tác dụng nào đã xảy ra và điều kiện nào cho phép thử tiếp.

Thu bằng chứng trước cleanup, sửa nguyên nhân trong nguồn sở hữu và kiểm tra kết quả thực giúp một lần khôi phục vẫn có thể truy vết. Hook được thiết kế chịu lặp cùng giới hạn rõ ràng sẽ giúp việc triển khai và xử lý sự cố Kubernetes dễ kiểm soát hơn trong GitOps.