# Chạy lại thao tác sau khi sửa nguyên nhân thay vì giả định đã quay lui

## 1. Một lần sync thất bại để lại trạng thái nào?

Một sync operation có thể áp dụng được một số resource rồi thất bại ở resource hoặc hook tiếp theo. Thông báo `Failed` mô tả kết quả operation, không phải lời xác nhận rằng mọi thay đổi đã được hoàn tác.

Ví dụ, Argo CD đã đổi ConfigMap từ `release-a` sang `release-b`, sau đó PostSync Job kiểm tra ứng dụng thoát với mã lỗi. Operation thất bại, nhưng ConfigMap có thể vẫn giữ `release-b`. Nếu người vận hành cho rằng hệ thống đã trở về A rồi tiếp tục thao tác trên giả định đó, lần xử lý sau sẽ dựa trên một trạng thái không có thật.

Cách làm cần tập trung vào bằng chứng: xác định điều gì đã thay đổi, đọc nguyên nhân lỗi, sửa đúng đầu vào hoặc điều kiện môi trường, rồi thực hiện lại một operation có phạm vi và revision rõ ràng. Sau đó kiểm chứng trạng thái thực tế và chức năng liên quan.

Bài này hướng tới Application dùng đồng bộ thủ công. Các ví dụ chỉ minh họa thao tác trong môi trường lab; không yêu cầu gây lỗi hoặc đổi quyền ở cluster dùng chung.

## 2. Phân biệt retry, sync mới, terminate và rollback

| Hành động | Mục tiêu | Điều không được suy ra từ hành động đó |
|---|---|---|
| Chạy lại sau khi sửa lỗi | Thử đạt trạng thái mong muốn từ trạng thái hiện tại | Không bảo đảm bắt đầu từ trạng thái trước lần lỗi |
| Gửi một sync mới | Yêu cầu triển khai đầu vào được chọn cho operation mới | Không mặc nhiên giống revision và tùy chọn lần trước |
| Retry theo policy | Thử lại theo số lần và khoảng chờ đã cấu hình | Không tự sửa manifest hoặc lỗi nghiệp vụ |
| Terminate operation | Yêu cầu chấm dứt operation đang chạy | Không tự đảo ngược mọi thay đổi đã áp dụng |
| Rollback | Triển khai lại trạng thái triển khai trước theo cơ chế rollback | Không phải khôi phục dữ liệu hoặc mọi tác động bên ngoài |
| Refresh / Wait | Cập nhật quan sát hoặc chờ điều kiện | Không khởi tạo một lần sửa chữa triển khai |

Trong UI, có thể gặp nút Retry hoặc thao tác Sync mới tùy phiên bản và trạng thái. Hãy kiểm tra revision, tập resource và tùy chọn của yêu cầu thực tế. Không suy luận rằng hai nút có cùng cách chọn đầu vào.

Lệnh `argocd app rollback APPNAME [ID]` là một hành động riêng, dựa trên deployment history. Tài liệu [lệnh rollback](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/) mô tả cách chọn bằng History ID; đó không phải cơ chế tự hoàn tác mỗi khi sync báo lỗi.

## 3. Vì sao sync không phải một giao dịch nguyên tử?

Resource của Application được xử lý qua Kubernetes API và các controller liên quan. Có thể có nhiều bước: kiểm tra trước, áp dụng cấu hình, chờ rollout, chạy hook sau triển khai và xử lý prune theo chính sách. Những bước này không tạo thành một giao dịch chung bao phủ tất cả object, database và dịch vụ bên ngoài.

Một lần lỗi có thể thuộc các trường hợp rất khác nhau:

- Render thất bại trước khi áp dụng resource đích.
- Một API request bị từ chối trong khi request khác đã thành công.
- Workload được tạo nhưng không đạt điều kiện health.
- Manifest chính đã áp dụng, còn PostSync hook thất bại.
- Máy khách mất kết nối trong lúc controller vẫn đang chạy operation.

Không nên thay giả định “tất cả đã hoàn tác” bằng giả định ngược lại rằng “chắc chắn mọi thứ đã thay đổi”. Mức thay đổi phải được xác định từ operation details và live state.

Hooks cũng có giới hạn cụ thể. PreSync thất bại có thể chặn bước triển khai chính; PostSync thất bại có thể đánh dấu operation thất bại sau khi các bước áp dụng chính đã hoàn thành. Cơ chế SyncFail cho phép chạy tác vụ khi lỗi, nhưng tác vụ đó phải được thiết kế; nó không tạo ra một phép hoàn tác tổng quát. Xem [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

## 4. Bước đầu tiên: xác nhận đúng operation và đúng môi trường

Trước khi chạy lại, kiểm tra:

1. Argo CD server/context và danh tính tài khoản.
2. Application, AppProject và namespace chứa Application.
3. Destination cluster và namespace workload.
4. Revision thực tế của operation vừa lỗi, cùng các parameter override.
5. Phạm vi resource, prune, force, replace, strategy và retry policy đã sử dụng.

Các ví dụ dùng Application `retry-lab`, Argo CD context `lab-argocd` và Kubernetes context `lab-cluster`. Đây là tên minh họa, cần thay bằng tên thật của môi trường lab. Argo CD context chọn server quản lý trong chế độ CLI thông thường; Kubernetes context chọn cluster cho lệnh `kubectl` tương ứng.

Đọc Application và operation:

```sh
argocd app get retry-lab --argocd-context lab-argocd --show-operation
argocd app get retry-lab --argocd-context lab-argocd -o yaml
```

Trong đầu ra, tìm phase, message, thời gian, revision và kết quả từng resource. Cờ `--show-operation` được mô tả trong [tham chiếu `argocd app get`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Nếu operation vẫn đang chạy, không lập tức gửi thêm một sync. Cần biết nó đang chờ resource nào, có retry theo lịch hay không và có cần can thiệp hay không. Nhiều người cùng bấm Retry dễ làm việc đối chiếu thời điểm và đầu vào trở nên khó khăn.

## 5. Lập bản đồ những gì đã thay đổi

Với mỗi resource quan trọng, ghi lại trạng thái trước sự cố nếu có, trạng thái target và live hiện tại. Cần phân biệt resource chưa được xử lý với resource xử lý lỗi và resource đã được áp dụng nhưng chưa khỏe.

| Resource | Kết quả operation | Live hiện tại | Việc cần xác minh |
|---|---|---|---|
| ConfigMap | Đã cập nhật | Dữ liệu B | Có đúng đầu vào release muốn đạt không? |
| Deployment | Đã áp dụng | Đang rollout | Có Pod mới, Pod cũ, lỗi scheduling hoặc readiness không? |
| Service | Chưa xử lý hoặc lỗi | Cần đọc lại | Traffic hiện đang đi theo cấu hình nào? |
| PostSync Job | Failed | Job/Pod lỗi còn tồn tại theo lifecycle | Lỗi kiểm tra gì, đã có tác động nào trước khi lỗi? |

Bảng trên là ví dụ phương pháp, không phải thứ tự bắt buộc của mọi Application. Waves, hooks và resource dependencies của ứng dụng thật phải được đọc riêng.

Các lệnh quan sát có thể gồm:

```sh
argocd app get retry-lab --argocd-context lab-argocd --refresh
argocd app diff retry-lab --argocd-context lab-argocd
kubectl --context lab-cluster -n retry-lab get configmap retry-demo -o yaml
kubectl --context lab-cluster -n retry-lab get jobs,pods
```

Không đưa Secret, token hoặc nội dung cấu hình nhạy cảm vào biên bản chia sẻ. Giữ lại thông tin lỗi và bằng chứng đủ để phân biệt các giả thuyết trước khi xóa hook hoặc thay đổi resource.

## 6. Sửa nguyên nhân theo đúng lớp

| Nhóm lỗi | Ví dụ | Hướng xử lý có mục đích |
|---|---|---|
| Nguồn/render | Path sai, chart không render, values không hợp lệ | Sửa nguồn hoặc cấu hình render rồi xem manifest đích mới |
| Repository/artifact | Không lấy được commit, credential hết hiệu lực | Khôi phục kết nối và xác nhận đúng artifact |
| Kubernetes authorization | Forbidden khi tạo resource | Sửa quyền phù hợp với destination, loại resource và phạm vi cần thiết |
| Admission/schema | Policy từ chối, field không hợp lệ | Điều chỉnh manifest theo hợp đồng API/policy |
| Rollout/runtime | Không kéo được image, thiếu tài nguyên, ứng dụng không ready | Xử lý image, môi trường hoặc cấu hình workload |
| Hook | Lệnh kiểm tra lỗi, dependency chưa sẵn sàng | Đọc log và kiểm tra tác động đã thực hiện trước khi chạy lại |
| Prune/delete | Finalizer hoặc chính sách xóa chặn | Xác định quyền sở hữu, dependency và quy trình vòng đời |

Một nguyên nhân tạm thời như endpoint hồi phục có thể cho phép thử lại cùng revision. Một lỗi manifest hoặc script thường cần commit sửa. Nếu sửa ngoài Git vì xử lý khẩn cấp, vẫn cần đưa thay đổi được chấp nhận về nơi khai báo có thẩm quyền để lần đối soát sau không tái tạo lỗi.

Không mở rộng quyền toàn cluster chỉ để làm một request forbidden hết lỗi. Không xóa finalizer hoặc resource lưu trữ nếu chưa hiểu tác vụ đang chờ. Hành động sửa cần tương ứng với nguyên nhân đã xác minh.

Một chẩn đoán tốt chỉ ra được quan hệ giữa lỗi và sửa: “Job chạy `exit 1`, commit C đổi lệnh kiểm tra lab sang `exit 0`”, thay vì “đã đổi một vài tùy chọn rồi thử lại”.

## 7. Chốt đầu vào cho lần chạy tiếp theo

Khi target là branch, nguồn có thể có commit mới trong thời gian điều tra. Vì vậy, cần quyết định lần chạy tiếp theo là thử lại đầu vào cũ sau khi môi trường hồi phục hay triển khai đầu vào đã sửa.

| Tình huống | Đầu vào phù hợp cần kiểm tra |
|---|---|
| Môi trường tạm lỗi, manifest vẫn đúng | Revision cũ cùng tham số đã được xác minh |
| Sửa manifest/script trong Git | Commit mới chứa phần sửa và những thay đổi đi kèm |
| Có nhiều source | Từng revision/chart/values và ánh xạ source tương ứng |
| Có parameter override | Giá trị override thực tế cùng đầu ra render |

Với Application một nguồn Git, có thể gửi sync theo revision cụ thể:

```sh
argocd app sync retry-lab --argocd-context lab-argocd --revision COMMIT_DA_KIEM_TRA
```

Thay `COMMIT_DA_KIEM_TRA` bằng revision thật. Trước đó, xem manifest và diff của chính revision được chọn bằng tùy chọn phù hợp của phiên bản CLI. Cờ `--revision` chọn đầu vào operation và giữ parameter override; nó không tự tạo commit hoặc sửa targetRevision lâu dài. Cách chọn revision cùng các cờ retry có trong [tham chiếu `argocd app sync`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Nếu branch đã tiến tới C nhưng bạn yêu cầu lại B, những sửa chữa chỉ có ở C chưa được sử dụng. Ngược lại, nếu mục tiêu là lặp lại một đầu vào để kiểm tra môi trường nhưng operation lấy commit mới, bạn đã thay đổi thêm một biến trong thử nghiệm.

Ghi rõ revision từng lần để phân biệt sửa nguyên nhân với việc tình cờ triển khai một thay đổi khác.

## 8. Retry có giới hạn và backoff không tự sửa lỗi

Argo CD hỗ trợ retry policy với số lần thử và exponential backoff. Ví dụ cấu trúc cấu hình:

```yaml
spec:
  syncPolicy:
    retry:
      limit: 3
      backoff:
        duration: 10s
        factor: 2
        maxDuration: 1m
```

Đây là một phần Application, cần hợp nhất với cấu hình hiện có qua nơi quản lý Application. Nó minh họa số lần thử hữu hạn và khoảng chờ tăng dần; không phải yêu cầu áp dụng cho mọi hệ thống. Khi retry đang hoạt động, cần tính cả các lần thử tự động trước khi người vận hành gửi một operation khác.

Chính sách còn có tùy chọn refresh để nhận revision mới trong lúc retry. Lựa chọn này làm đầu vào của các lần thử có thể thay đổi theo nguồn. Hãy quyết định theo yêu cầu phát hành và truy vết, không bật chỉ để hy vọng một commit nào đó sẽ làm lỗi biến mất. Xem [Automatic Retry và Retry Refresh](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Cũng phải phân biệt ba lớp thử lại: Kubernetes Job có cơ chế thử Pod riêng, Argo CD có retry operation, còn script/ứng dụng bên trong container có thể tự retry. Nếu mỗi lớp đều thử nhiều lần, tác vụ bên ngoài có thể được gọi nhiều hơn dự kiến.

Với Job, `restartPolicy` và `backoffLimit` không biến tác vụ thành “chỉ chạy đúng một lần”. Kubernetes yêu cầu chương trình xử lý được trường hợp bị khởi động lại hoặc có lần chạy lặp. Điều này đặc biệt quan trọng với migration, gọi API thanh toán hoặc cập nhật dữ liệu. Xem [Jobs của Kubernetes](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

## 9. Xem lại hooks và những tác động có thể lặp

Trước khi chạy lại một operation có hook, trả lời:

- Hook đã tạo/cập nhật dữ liệu hay gọi hệ thống bên ngoài chưa?
- Một lần chạy trước thất bại ở trước hay sau tác động đó?
- Có khóa, dấu mốc hoặc cơ chế chống thực hiện trùng không?
- Hook cũ còn tồn tại không, và deletion policy cho lần tạo tiếp theo là gì?
- Cần lưu log hoặc bằng chứng nào trước khi hook cũ bị dọn?

Với hook có tên cố định, lifecycle như `BeforeHookCreation` có thể khiến object hook cũ bị xóa trước khi tạo object mới. Do đó, hãy thu thập kết quả cần thiết trước khi chạy lại. Không giả định log cũ luôn còn sau operation mới.

Một script có tính lặp an toàn phải nhận biết trạng thái đã hoàn thành và xử lý được bước dở dang theo hợp đồng của tác vụ. Đặt tên Job khác hoặc tăng retry-limit không tạo ra tính chất đó.

Bài lab dưới đây chỉ dùng lệnh ghi một dòng log rồi thoát; không cập nhật dữ liệu bên ngoài. Cơ chế này giúp thử hành vi lỗi/retry mà không phải thiết kế một migration thật.

## 10. Không dùng force, replace hoặc selective sync làm cách thử mù

`--force`, `--replace` và prune thay đổi cách operation tác động tới resource. Chúng cần lý do riêng. Một lỗi immutable field có thể yêu cầu đánh giá quy trình tái tạo, nhưng không có nghĩa toàn Application nên được thay thế để bỏ qua lỗi.

Force/replace có thể dẫn đến việc resource bị thay thế hoặc tái tạo, gây gián đoạn. Các hành vi và giới hạn được mô tả trong [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/). Chỉ thêm một cờ sau khi đã đánh giá resource nào bị ảnh hưởng, dữ liệu nào cần giữ và cách phục hồi nếu thao tác không đạt.

Selective sync cũng không phải cách vượt qua một hook lỗi rồi ghi nhận release đã hoàn tất. Nếu hook là điều kiện kiểm tra quan trọng của quy trình, bỏ qua nó làm thay đổi tiêu chí hoàn thành. Sửa nguyên nhân hoặc thay đổi thiết kế kiểm tra bằng một quyết định được hiểu rõ.

Nếu cần giới hạn operation vì một tình huống cụ thể, ghi lại phần nào được triển khai, phần nào chưa triển khai và cách hoàn tất. Một kết quả thành công trong phạm vi nhỏ không thay thế xác minh toàn release.

## 11. Mất kết nối và hết thời gian chờ

CLI có thể hết thời gian chờ trước khi controller hoàn thành operation. Điều đó khác với Kubernetes từ chối resource hoặc một hook đã kết thúc lỗi.

Sau khi kết nối lại, đọc trạng thái bằng lệnh quan sát trước:

```sh
argocd app get retry-lab --argocd-context lab-argocd --show-operation
argocd app get retry-lab --argocd-context lab-argocd --refresh
```

Nếu operation vẫn đang chạy và có tiến triển phù hợp, tiếp tục theo dõi. Nếu đã hoàn thành, kiểm tra kết quả thay vì chạy lại chỉ vì terminal cũ không nhận được dòng kết thúc.

Khi thật sự cần chấm dứt operation đang chạy, Argo CD có lệnh riêng:

```sh
argocd app terminate-op retry-lab --argocd-context lab-argocd
```

Đọc [tham chiếu `argocd app terminate-op`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/) và kiểm tra đúng operation trước khi sử dụng. Sau terminate, vẫn phải xác minh các resource và tác vụ đã được tạo. Các controller hoặc dịch vụ bên ngoài có thể đã nhận yêu cầu và tiếp tục xử lý theo cơ chế của chúng.

Không xóa trường operation hoặc sửa trực tiếp status để làm dấu hiệu lỗi biến mất. Dấu hiệu cần được giải thích bằng trạng thái thực tế và một quy trình xử lý phù hợp.

## 12. Bài thực hành: ConfigMap đã đổi dù PostSync thất bại

### Điều kiện chuẩn bị

Application `retry-lab` đã tồn tại, trỏ tới thư mục Git `labs/retry`, destination namespace `retry-lab` đã được tạo. Application dùng đồng bộ thủ công, không cấu hình retry tự động trong lab, không có automation khác triển khai thay đổi.

Bạn có quyền sync và xem kết quả. Argo CD có quyền quản lý ConfigMap, Job và các resource cần thiết ở namespace lab. Cluster có khả năng chạy container từ image minh họa hoặc image shell tương đương được môi trường cho phép.

Manifest dưới đây dùng `busybox:1.37` làm ví dụ có `/bin/sh`. Nếu lab yêu cầu mirror hoặc digest, thay image bằng đầu vào đã được chuẩn bị trước khi commit. Đừng diễn giải lỗi kéo image hoặc admission thành lỗi `exit 1` mà bài đang muốn quan sát.

### Bước 1: tạo trạng thái A chạy thành công

Tạo file `configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retry-demo
data:
  release: release-a
```

Tạo file `post-sync-check.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: retry-demo-check
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: check
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "lab check A passed"
              exit 0
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 32Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Hai manifest không đặt namespace, nên phải xác nhận Application đưa chúng vào destination lab. Job không dùng Kubernetes API, không đọc ConfigMap và không kiểm tra nghiệp vụ; nó chỉ mô phỏng một bước sau triển khai. Không dùng kết quả `exit 0` này như kiểm tra ứng dụng thật.

Commit/push trạng thái A. Xem manifest và diff, xác nhận phạm vi rồi đồng bộ toàn Application:

```sh
argocd app get retry-lab --argocd-context lab-argocd --refresh
argocd app diff retry-lab --argocd-context lab-argocd
argocd app sync retry-lab --argocd-context lab-argocd
argocd app get retry-lab --argocd-context lab-argocd --show-operation
```

Kiểm tra ConfigMap có `release-a`, Job có kết quả hoàn thành và operation thành công. Nếu bước nền chưa thành công vì image, scheduling, quyền hoặc policy, xử lý nguyên nhân đó trước khi tạo lỗi cố ý.

### Bước 2: tạo trạng thái B với hook lỗi có chủ đích

Sửa ConfigMap thành:

```yaml
data:
  release: release-b
```

Đây chỉ là phần field cần đổi, không thay toàn bộ file bằng đoạn trích. Trong Job, thay nội dung `args` của container bằng:

```yaml
args:
  - |
    echo "intentional lab check failure at B"
    exit 1
```

Giữ các field còn lại, commit/push và ghi lại commit B. Xem manifest đã render để chắc chắn cả ConfigMap B và lệnh hook `exit 1` thuộc đúng revision muốn thử.

Đồng bộ toàn Application bằng luồng thông thường có chạy hooks:

```sh
argocd app sync retry-lab --argocd-context lab-argocd
```

Trong bước này, lệnh có thể trả kết quả lỗi theo operation thất bại; đó là điều dự kiến của lab. Không đặt nó trong một script triển khai liên tục vốn sẽ tự xóa môi trường hoặc thử lại không giới hạn khi thấy mã thoát khác không.

### Bước 3: thu thập bằng chứng trước khi chạy lại

Đọc operation, ConfigMap, Job và log:

```sh
argocd app get retry-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n retry-lab get configmap retry-demo -o yaml
kubectl --context lab-cluster -n retry-lab get job retry-demo-check -o yaml
kubectl --context lab-cluster -n retry-lab logs job/retry-demo-check
kubectl --context lab-cluster -n retry-lab get pods
```

Kết quả cần được xác nhận thực tế:

| Bằng chứng | Kỳ vọng của kịch bản B |
|---|---|
| Operation | Thất bại ở hook sau triển khai |
| Live ConfigMap | Vẫn có `release-b` |
| Log container | Có dòng lỗi lab có chủ đích |
| Job/Pod | Phản ánh container lỗi, không phải chỉ lỗi kéo image |

Job dùng `backoffLimit: 0` để hạn chế việc Job controller thử lại Pod trong lab; nó không điều khiển retry của Argo CD. `activeDeadlineSeconds` đặt giới hạn hoạt động của Job, không phải thời gian chờ của CLI.

Kết luận từ bằng chứng là: phần ConfigMap đã được áp dụng, hook lỗi khiến operation không đạt tiêu chí thành công, và hệ thống không tự đổi ConfigMap về `release-a`. Không cần gây lỗi nhiều resource đồng thời để thấy được giới hạn của giả định tự rollback.

### Bước 4: sửa nguyên nhân trong Git

Ở bài lab, nguyên nhân đã biết là lệnh `exit 1`. Đổi phần `args` thành:

```yaml
args:
  - |
    echo "lab check C passed after correction"
    exit 0
```

Giữ ConfigMap ở `release-b`. Commit/push thành commit C. Ghi rõ phần sửa là hook và trạng thái muốn đạt vẫn bao gồm ConfigMap B.

Không sửa live Job trực tiếp để giả vờ nó thành công. Một Job đã kết thúc lỗi không trở thành lần chạy mới chỉ vì người vận hành mong muốn vậy; ở bài này, Argo CD quản lý việc tạo lại hook theo lifecycle đã khai báo.

### Bước 5: chạy operation mới với đầu vào đã sửa

Refresh, đọc manifest/diff của revision C, xác nhận không còn operation đang chạy rồi sync toàn Application:

```sh
argocd app get retry-lab --argocd-context lab-argocd --refresh
argocd app manifests retry-lab --argocd-context lab-argocd
argocd app diff retry-lab --argocd-context lab-argocd
argocd app sync retry-lab --argocd-context lab-argocd
argocd app get retry-lab --argocd-context lab-argocd --show-operation
```

Nếu branch có thể nhận thay đổi khác trong thời gian thử, dùng revision cụ thể đã kiểm tra thay vì dựa vào tên branch di chuyển. Xác nhận revision operation mới thực sự là C hoặc đầu vào sửa tương ứng.

`BeforeHookCreation` cho phép hook có tên cố định được tạo lại theo lifecycle thay vì cố cập nhật Pod template của Job cũ. Hãy bảo đảm đã lưu log lỗi trước bước này, vì object hook trước có thể bị xóa.

### Bước 6: xác minh kết quả cuối

Đọc ConfigMap, Job, log và Application:

```sh
kubectl --context lab-cluster -n retry-lab get configmap retry-demo -o yaml
kubectl --context lab-cluster -n retry-lab get job retry-demo-check -o yaml
kubectl --context lab-cluster -n retry-lab logs job/retry-demo-check
argocd app get retry-lab --argocd-context lab-argocd --refresh
```

Kỳ vọng ConfigMap vẫn B, hook mới hoàn thành và operation C thành công. Chú ý thời điểm và UID của Job khi đối chiếu để không đọc nhầm kết quả lần chạy cũ.

Lab kết thúc bằng một lần sửa có thể giải thích: A thành công; B đã đổi cấu hình nhưng thất bại ở kiểm tra sau; C sửa kiểm tra và hoàn thành trạng thái muốn đạt. Bài không yêu cầu xóa namespace hoặc dùng rollback.

## 13. Tiêu chí xác nhận đã xử lý xong

Không chỉ kiểm tra CLI trả mã thành công. Một lần xử lý hoàn chỉnh cần nối được nguyên nhân, phần sửa và kết quả:

1. Revision cùng các đầu vào của lần chạy mới đúng với phần đã kiểm tra.
2. Operation mới hoàn thành thành công, bao gồm hooks cần thiết.
3. Các resource đã thay đổi có live state và health phù hợp.
4. Không còn phần triển khai dở dang ngoài phạm vi dự kiến.
5. Kiểm tra chức năng/dữ liệu liên quan đạt yêu cầu của ứng dụng thật.
6. Cấu hình nguồn vẫn mô tả trạng thái cần giữ sau sự cố.

Có thể dùng lệnh chờ như một bước bổ sung:

```sh
argocd app wait retry-lab --argocd-context lab-argocd --sync --health --timeout 90
```

Lệnh này chờ điều kiện sync và health được chỉ định, theo [tham chiếu `argocd app wait`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/). Không dùng riêng kết quả chờ đó để thay cho việc đọc kết quả operation và hook. Một trạng thái so sánh có thể đã khớp trong khi lần operation trước vẫn thất bại ở bước kiểm tra.

Nếu kết quả chưa đạt, giữ lại bằng chứng mới và quay lại xác định nguyên nhân cụ thể. Không lặp vô hạn cùng một chuỗi thao tác khi mỗi lần chạy có thể tạo thêm tác động.

## 14. Ghi nhận đủ để người tiếp theo tiếp tục đúng trạng thái

Biên bản xử lý nên có Application/destination, operation và revision lỗi, resource đã thay đổi, log hoặc thông báo chính, nguyên nhân xác nhận, commit/cấu hình sửa, revision lần chạy sau và bằng chứng cuối.

Ví dụ ngắn cho bài lab:

> Operation tại B thất bại ở PostSync Job do lệnh lab `exit 1`. ConfigMap `retry-demo` đã có `release-b` và không quay về A. Commit C đổi lệnh hook thành `exit 0`, giữ dữ liệu ConfigMap B. Sync mới dùng C thành công; Job mới Complete và live ConfigMap vẫn B.

Cách ghi này cho thấy trạng thái trung gian và kết quả sửa. Câu “đã retry thành công” thiếu thông tin để phân biệt retry cùng đầu vào, triển khai commit mới hay thay đổi thủ công ngoài Git.

Nếu có tác động dữ liệu hoặc gọi hệ thống ngoài, ghi riêng những gì đã kiểm tra và những gì còn cần xác minh. Không suy luận sự thành công của Kubernetes operation thành xác nhận tính đúng đắn của mọi tác động đó.

## 15. Câu hỏi tự kiểm tra

1. Một operation thất bại sau PostSync có bảo đảm ConfigMap trước đó đã được đưa về giá trị cũ không?
2. CLI mất kết nối trong lúc sync khác gì Job đã có trạng thái lỗi?
3. Khi manifest không đổi nhưng credential vừa được sửa, revision nào cần được xác định cho lần chạy lại?
4. Nếu sửa hook ở commit C nhưng retry vẫn dùng B, nguyên nhân đã được loại bỏ trong lần chạy đó chưa?
5. Vì sao retry của Argo CD và `backoffLimit` của Job cần được xem là hai lớp khác nhau?
6. Trước khi tạo lại hook có tên cố định, cần thu thập bằng chứng gì?
7. Nếu buộc phải khôi phục release cũ, những tác động nào không thể giả định sẽ được đảo ngược bằng YAML?

Câu trả lời cần bắt đầu từ trạng thái thật của hệ thống. Sau đó mới chọn chạy tiếp, dừng, sửa nguồn hay khôi phục theo quy trình phù hợp. Mỗi lần chạy lại phải gắn với một nguyên nhân đã hiểu, đầu vào đã xác nhận và bằng chứng kết quả.