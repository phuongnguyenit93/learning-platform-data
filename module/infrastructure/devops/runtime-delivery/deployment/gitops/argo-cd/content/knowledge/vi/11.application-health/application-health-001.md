# Đọc trạng thái Healthy, Progressing, Degraded, Suspended, Missing và Unknown

Health trong Argo CD là kết quả đánh giá tài nguyên dựa trên logic health check và dữ liệu Kubernetes đang quan sát. Nó giúp trả lời tài nguyên có đạt trạng thái mong muốn về vận hành hay không, nhưng không thay thế việc kiểm tra diff, kết quả sync hoặc chức năng ứng dụng.

Bài học hướng dẫn đọc sáu health status, phân biệt trạng thái resource với Application và đi từ một nhãn tổng quát đến bằng chứng cụ thể. Bài thực hành dùng Job để quan sát những trạng thái có thể tạo có kiểm soát, không cần dựng một hệ thống nhiều thành phần.

Các tên repository, namespace và image trong ví dụ là dữ liệu minh họa. Trước khi chạy lab, dùng image đã được môi trường cho phép và có công cụ được lệnh Job yêu cầu.

## 1. Đọc health cùng sync và operation

Một Application có ba câu hỏi độc lập:

| Trục | Câu hỏi | Ví dụ giá trị |
| --- | --- | --- |
| Sync status | Live configuration có khớp desired state theo phép so sánh không? | Synced, OutOfSync, Unknown |
| Health status | Tài nguyên được health check đánh giá ra sao? | Healthy, Progressing, Degraded |
| Operation state | Một thao tác triển khai đang ở giai đoạn nào và kết quả gì? | Running, Succeeded, Failed, Error |

Ví dụ một Deployment đã nhận đúng image và replica trong Git nhưng Pod chưa ready. Cấu hình có thể đã khớp trong khi health vẫn Progressing hoặc Degraded theo tình trạng rollout.

Ngược lại, một workload đang phục vụ tốt có thể Healthy nhưng OutOfSync vì Git vừa chọn image mới chưa triển khai. Healthy không có nghĩa phiên bản mới nhất trong nguồn đã chạy.

Operation Succeeded là bằng chứng về thao tác được ghi nhận tại thời điểm đó. Nó không bảo đảm workload sẽ luôn khỏe sau đó. Khi đọc operation cũ, đối chiếu revision và thời gian với trạng thái hiện tại.

## 2. Ý nghĩa của sáu trạng thái

| Health | Cách hiểu khi đọc | Bước kiểm tra đầu tiên |
| --- | --- | --- |
| `Healthy` | Đạt điều kiện health check đang áp dụng | Xác nhận đúng revision và kiểm tra chức năng cần thiết |
| `Progressing` | Chưa đạt điều kiện healthy, còn đang chờ hoặc chuyển tiếp | Đọc message và dấu hiệu tiến triển theo thời gian |
| `Degraded` | Health check thấy điều kiện lỗi hoặc quá hạn theo logic của resource | Tìm condition, event, log và tác động workload |
| `Suspended` | Resource đang pause hoặc suspend theo khả năng được health check nhận diện | Kiểm tra đó có phải trạng thái được chủ động yêu cầu không |
| `Missing` | Resource mong đợi không hiện diện trong quan sát cluster | Xác nhận identity, namespace, apply và việc xóa |
| `Unknown` | Chưa đánh giá health đáng tin cậy hoặc đánh giá bị lỗi | Đọc message, conditions, health logic và dữ liệu quan sát |

Các mã trạng thái được định nghĩa trong [health status của GitOps engine dùng trong Argo CD](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/health/health.go).

Đây không phải một chuỗi bắt buộc mà mọi resource phải đi qua. Một resource mới có thể từ Missing sang Progressing rồi Healthy; một resource bị pause có thể chuyển Suspended; một health check lỗi có thể tạo Unknown mà không đi qua Degraded.

Đừng suy ra nguyên nhân chỉ từ nhãn. Hai resource cùng Progressing có thể đang chờ image, chờ volume hoặc chờ controller ghi observed generation — cần những bước xử lý khác nhau.

## 3. Healthy là đạt tiêu chí của health check

Argo CD có health check cho nhiều resource Kubernetes chuẩn và hỗ trợ custom health check. Mỗi loại có điều kiện khác nhau. Xem [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Với Deployment, logic có thể xét generation đã được controller quan sát, số replica cập nhật, số replica còn chờ kết thúc và số replica khả dụng. Với PVC, trạng thái Bound là một thông tin quan trọng. Với Job, thành công được đánh giá theo việc hoàn thành, không phải giữ một Pod chạy mãi.

Do đó, Healthy cần đọc thành: “resource đáp ứng logic kiểm tra hiện đang dùng”. Nó không tự xác nhận:

- Người dùng bên ngoài truy cập được mọi endpoint.
- Dữ liệu trả về đúng nghiệp vụ.
- Dịch vụ phụ thuộc bên ngoài sẵn sàng.
- Mọi yêu cầu hiệu năng hoặc SLO đã đạt.
- Không còn lỗi ở tài nguyên không thuộc phạm vi tổng hợp health.

Một Deployment có readiness probe phù hợp cung cấp tín hiệu hữu ích hơn một container chỉ chạy nhưng chưa sẵn sàng phục vụ. Tuy vậy, readiness cũng cần được thiết kế theo mục tiêu ứng dụng, không tự trở thành một bài kiểm thử đầu cuối.

Khi cần xác nhận bản phát hành, kết hợp health với smoke test, metric và log được quy trình quy định.

## 4. Progressing cần được đọc theo thời gian

Progressing có thể là trạng thái bình thường trong quá trình rollout:

~~~text
Controller chưa quan sát generation mới
    → Pod mới được tạo
    → Container khởi động
    → Readiness đạt
    → Replica khả dụng
    → Healthy
~~~

Các điều kiện này không nhất thiết hoàn tất theo thời gian cố định. Tải image, gắn volume, startup probe và năng lực cluster đều ảnh hưởng.

Một message như “đang chờ replica cập nhật khả dụng” là chỉ dẫn điều tra. So sánh số replica, conditions và events ở hai thời điểm để biết có tiến triển hay đang mắc kẹt.

Progressing không có nghĩa Argo CD đang liên tục apply manifests. Kubernetes controller có thể đang làm việc sau một lần thay đổi spec. Lặp lại sync không nhất thiết tăng tốc rollout.

Cần phân biệt timeout của lệnh chờ với deadline của resource. Lệnh CLI hết thời gian chờ không tự đặt Deployment thành Degraded. Deployment có thể còn Progressing, hoặc đã có condition quá hạn theo logic Kubernetes.

## 5. Degraded chỉ ra thất bại theo logic resource

Với Deployment, khi condition rollout có reason `ProgressDeadlineExceeded`, health check có thể đánh giá Degraded. Trước khi đạt condition đó, cùng vấn đề thiếu Pod ready có thể vẫn được thể hiện là Progressing. Xem [Deployment health implementation](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/health/health_deployment.go).

Các nguyên nhân điều tra thường gặp:

- Image không tải được hoặc container crash.
- Readiness/startup không đạt.
- Không đủ tài nguyên để schedule.
- PVC hoặc dependency chưa sẵn sàng.
- Job thất bại.
- Controller vận hành resource ghi condition lỗi.

Nhãn Pod `ImagePullBackOff` không nhất thiết làm nhãn Deployment lập tức đổi thành Degraded trong cùng thời điểm. Deployment health được đánh giá từ Deployment; controller cần cập nhật trạng thái rollout tương ứng.

Đừng chỉ tăng progress deadline để đổi thời gian chuyển nhãn nếu nguyên nhân là image sai. Cần xem điều kiện nào thật sự ngăn resource đạt mục tiêu.

Tương tự, Deployment báo quá hạn không có nghĩa Kubernetes tự rollback toàn bộ ứng dụng. Quy trình khôi phục và quyết định chọn lại nguồn triển khai là phần việc riêng. Tham khảo [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#failed-deployment).

## 6. Suspended có thể là ý định vận hành

Suspended thường liên quan một resource được pause hoặc suspend. Ví dụ Deployment có `spec.paused: true`; Job có `spec.suspend: true` và được controller ghi nhận trạng thái suspend theo phiên bản hỗ trợ.

Cần hỏi:

1. Ai đã yêu cầu pause hoặc suspend?
2. Yêu cầu nằm trong Git hay là thay đổi trực tiếp?
3. Trạng thái này có thuộc kế hoạch triển khai hiện tại không?
4. Điều kiện nào cho phép tiếp tục?

Suspended không có nghĩa mọi Pod đã dừng hoặc không còn lưu lượng. Pause rollout của Deployment khác với scale số replica về 0. Suspend Job lại có ngữ nghĩa riêng của controller Job.

Đừng đồng nhất việc tắt auto-sync, sync window đang chặn hoặc annotation skip reconcile với resource health Suspended. Những cơ chế đó điều khiển việc Argo CD xử lý Application; chúng không tự thay đổi health của mọi workload thành Suspended.

Với Job, tên field cấu hình là `suspend`. Kiểm tra controller đã ghi nhận thay đổi, không chỉ nhìn một dòng spec vừa được sửa. Xem [Kubernetes Job suspension](https://kubernetes.io/docs/concepts/workloads/controllers/job/#suspending-a-job).

Nếu trạng thái pause là chủ đích, ghi rõ lý do và kế hoạch resume. Không đổi health check để gọi pause là Healthy chỉ để một dashboard trở thành màu xanh.

## 7. Missing là tình trạng của một resource mong đợi

Một resource có trong desired manifests nhưng chưa tồn tại ở live có thể được hiển thị Missing. Ví dụ Application mới được tạo nhưng chưa sync.

Các nguyên nhân cần phân biệt:

| Tình huống | Bằng chứng cần tìm |
| --- | --- |
| Chưa triển khai lần đầu | Không có operation apply tương ứng |
| Apply bị từ chối | Message lỗi validation, policy hoặc quyền |
| Resource bị xóa ngoài quy trình | Event, audit hoặc lịch sử công cụ |
| Sai namespace/cluster | Destination và identity live không trùng dự kiến |
| Đã đổi tên trong nguồn | Desired tên mới; resource cũ có thể còn hoặc chờ prune |
| Quan sát cluster chưa đầy đủ | Lỗi kết nối/cache/quyền đọc cần được điều tra |

Missing không đồng nghĩa Git thiếu file. Nó nói về quan hệ giữa resource mong đợi và quan sát live của resource đó.

Một Pod con bị mất cũng khác với Deployment trực tiếp trong source bị Missing. Deployment controller có thể tạo lại Pod; Application không cần chứa manifests Pod độc lập để quản lý Deployment.

Resource Missing không bảo đảm Application tổng hợp sẽ luôn mang nhãn Missing. Việc tổng hợp còn có các ngoại lệ, resource được tính và thay đổi theo phiên bản. Đọc cả hàng resource, sync status và conditions thay vì dùng health tổng quát làm bằng chứng duy nhất về sự hiện diện.

## 8. Unknown không phải tên gọi chung cho mọi resource lạ

Unknown cho biết Argo CD chưa có kết quả health đáng tin cậy trong ngữ cảnh đang xét. Có thể liên quan lỗi chạy health check, dữ liệu resource không chuyển đổi được hoặc custom health logic chủ động trả Unknown.

Cần tách ba tình huống:

- Health check có kết quả Unknown và message giải thích.
- Resource không có health assessment phù hợp, nên không có một giá trị health riêng.
- Sync status Unknown do không so sánh được nguồn hoặc cluster.

Ba tình huống này không đồng nghĩa. Một CRD chưa có health check không nhất thiết tự trở thành resource Unknown. Nó có thể không đóng góp một health status như mong đợi trong phép tổng hợp.

Nếu Application hiển thị một nhãn Unknown, kiểm tra chính xác trường nào là Unknown: `status.health.status` hay `status.sync.status`. Lỗi tải Git thường cần điều tra comparison/conditions; không nên tự gọi nó là lỗi runtime của ứng dụng.

Không ép tất cả CRD thành Healthy khi chưa hiểu controller. Trước hết đọc status/conditions và tài liệu của resource, rồi xác định có cần health check tùy chỉnh hay không.

## 9. Application tổng hợp health từ phạm vi được tính

Tài liệu mô tả Application health được tổng hợp từ các resource trực tiếp thuộc Application, không phải lấy trạng thái mọi node trong cây UI rồi đếm trung bình. Thứ tự ưu tiên tổng quát được tài liệu trình bày là:

~~~text
Healthy → Suspended → Progressing → Missing → Degraded → Unknown
~~~

Kết quả ưu tiên kém hơn trong những resource được xét ảnh hưởng health tổng hợp. Tuy nhiên có các ngoại lệ như hooks, annotation bỏ health check, resource chưa có health assessment và xử lý Missing của từng phiên bản. Xem [Health Checks](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#health-checks) và [controller tổng hợp health](https://github.com/argoproj/argo-cd/blob/master/controller/health.go).

Điểm quan trọng hơn việc học thuộc thứ tự là hiểu phạm vi:

~~~text
Application
└── Deployment từ nguồn
    ├── ReplicaSet hiện tại
    │   └── Pod đang phục vụ
    └── ReplicaSet cũ
        └── Pod cũ đang lỗi
~~~

Health của Deployment được tính từ dữ liệu Deployment. Nó không tự kế thừa đệ quy từng nhãn health của mọi ReplicaSet và Pod trên cây.

Một Pod của rollout cũ lỗi không nhất thiết làm Deployment hiện tại không Healthy. Ngược lại, một CRD sinh resource con có thể bị đánh giá Healthy dù resource con lỗi nếu controller chưa phản ánh lỗi vào status hoặc health check chưa xét đúng dữ liệu.

Khi cần health con ảnh hưởng resource cha, controller phải cung cấp tín hiệu phù hợp trong status của cha và health check phải sử dụng đúng tín hiệu. Argo CD không tự suy luận mọi quan hệ nghiệp vụ từ ownerReferences.

## 10. Một số loại tài nguyên cần đọc khác nhau

| Resource | Tín hiệu health thường cần xem | Giới hạn cần nhớ |
| --- | --- | --- |
| Deployment | observed generation, replicas, availability, condition rollout | Không phải kiểm tra HTTP từ bên ngoài |
| Job | Complete, Failed, Suspended và message | Pod đang chạy chưa đồng nghĩa Job hoàn thành |
| Service LoadBalancer | Địa chỉ trong status loadBalancer | Có địa chỉ chưa chứng minh lưu lượng thành công |
| Ingress | Trạng thái địa chỉ theo health check | Một số controller có cách công bố status khác |
| PVC | Phase và sự kiện binding | Bound chưa xác nhận ứng dụng đọc/ghi đúng dữ liệu |
| Pod | Readiness, termination, restart policy và trạng thái container | Logic khác giữa Pod dài hạn và Pod chạy đến hoàn thành |
| CRD | Health logic sẵn có hoặc tùy chỉnh theo controller | Không có một schema status chung cho mọi CRD |

Với Ingress hoặc Service LoadBalancer, một endpoint có thể hoạt động theo thiết kế môi trường nhưng health vẫn Progressing nếu controller không ghi status như check mong đợi. Điều tra integration trước khi kết luận lỗi mạng hoặc sửa thành Healthy tùy ý.

Với Job, thành công thường là kết thúc công việc. Một Pod chạy `sleep` mãi không phải cách tạo Job Healthy.

Những chi tiết này phụ thuộc phiên bản health implementation và các override của cài đặt. Khi nâng Argo CD, kiểm tra các health check có liên quan thay vì giả định mọi loại resource giữ nguyên hành vi mãi mãi.

## 11. Đọc trạng thái từ UI và CLI

Một chuỗi quan sát:

~~~powershell
argocd app get orders-dev
argocd app get orders-dev --show-operation
argocd app get orders-dev --output tree=detailed
~~~

Trong UI, bắt đầu từ health tổng hợp rồi mở những resource có health bất thường, đọc message và trạng thái live. Cây resource giúp điều hướng quan hệ, nhưng không có nghĩa mọi resource con đều được tính trực tiếp vào health Application.

Nếu project hoặc cấu hình hiển thị lọc một loại resource, bạn có thể không thấy mọi Pod/ReplicaSet trên cây. Dùng Kubernetes CLI trong namespace đúng để điều tra thêm, theo quyền được giao.

Có thể xem snapshot Application:

~~~powershell
$appSnapshot = kubectl -n argocd get application orders-dev -o json | ConvertFrom-Json

[pscustomobject]@{
  Sync = $appSnapshot.status.sync.status
  Health = $appSnapshot.status.health.status
  HealthMessage = $appSnapshot.status.health.message
  Operation = $appSnapshot.status.operationState.phase
  OperationFinished = $appSnapshot.status.operationState.finishedAt
  ReconciledAt = $appSnapshot.status.reconciledAt
}

$appSnapshot.status.resources |
  Select-Object group, kind, namespace, name, status,
    @{Name='Health'; Expression={$_.health.status}},
    @{Name='HealthMessage'; Expression={$_.health.message}}

$appSnapshot.status.conditions | Select-Object type, message
~~~

Một số cài đặt không lưu toàn bộ resource health vào status theo cùng cách; khi thiếu trường, tiếp tục xem API/UI và cấu hình phiên bản. Không tự điền Healthy cho giá trị vắng mặt.

Các message có thể chứa tên hạ tầng hoặc chi tiết lỗi. Chỉ chia sẻ phần cần thiết sau khi loại bỏ thông tin nhạy cảm.

## 12. Đi từ Deployment đến nguyên nhân Pod

Khi Deployment Progressing hoặc Degraded:

~~~powershell
kubectl -n orders-dev get deployment orders-api -o yaml
kubectl -n orders-dev describe deployment orders-api
kubectl -n orders-dev get replicasets,pods -l app.kubernetes.io/name=orders-api
kubectl -n orders-dev get events --sort-by=.metadata.creationTimestamp
~~~

Sau khi tìm đúng Pod, dùng describe và logs của Pod/container đó. Không lấy tên Pod cũ hoặc namespace khác chỉ vì cùng nhãn ứng dụng.

Các câu hỏi cần trả lời:

1. Deployment controller đã quan sát generation hiện tại chưa?
2. Bao nhiêu replica được cập nhật và khả dụng?
3. Pod mới đang Pending, kéo image, khởi động hay lỗi readiness?
4. Event gần nhất liên quan tài nguyên nào?
5. Image và cấu hình live có đúng revision mong muốn không?

Nếu Pod chưa được tạo, tìm lỗi ReplicaSet, admission, quota hoặc service account. Nếu Pod tạo nhưng không schedule, kiểm tra scheduler events. Nếu container chạy nhưng không ready, kiểm tra probe và ứng dụng.

Refresh có thể cập nhật dữ liệu quan sát; nó không sửa quota, image, probe hoặc node capacity. Chỉ sync lại sau khi hiểu thay đổi nào cần áp dụng.

## 13. Đợi theo điều kiện nhưng vẫn giữ thời gian chờ hữu hạn

Ví dụ:

~~~powershell
argocd app wait orders-dev --sync --health --timeout 300
~~~

Lệnh chờ các điều kiện được chọn, không tự quyết định sửa nguồn hoặc sync thay bạn. Các flag cho sync, health, operation, degraded hoặc suspended được mô tả trong [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

Chọn timeout theo quy trình và hành vi workload. Khi timeout, lưu trạng thái resource, conditions và operation thay vì chỉ báo “deploy thất bại sau 300 giây”.

Nếu chờ riêng `--sync`, điều kiện đó không thay thế `--health`. Nếu chờ health đạt rồi Application có source mới, cần xác nhận revision bạn vừa kiểm tra là revision nào.

Trong automation, kiểm tra mã thoát và lấy bằng chứng lỗi phù hợp. Không coi một dòng log trước đó có chữ Healthy là bằng chứng cho bản phát hành đang chạy ở thời điểm hiện tại.

## 14. Lab Job: quan sát Progressing, Healthy và Degraded

Chuẩn bị một repository lab với thư mục `health-lab`. Image cần có lệnh `sh` và `sleep`; thay placeholder bằng image nội bộ hoặc image đã được chấp nhận.

`health-lab/job-success.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: health-success
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: registry.example.com/training/shell:REPLACE_WITH_APPROVED_TAG
          command:
            - sh
            - -c
            - sleep 20; echo completed; exit 0
~~~

`health-lab/job-failed.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: health-failed
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: registry.example.com/training/shell:REPLACE_WITH_APPROVED_TAG
          command:
            - sh
            - -c
            - echo expected-lab-failure; exit 1
~~~

Hai Job dùng tên khác nhau, không sửa template của cùng một Job đã tạo để chuyển kịch bản. Trường template của Job có giới hạn cập nhật; tạo từng tên riêng giúp tránh nhầm lỗi immutable với lỗi health.

Application mẫu:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: health-lab
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/runtime-config.git
    targetRevision: main
    path: health-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: health-lab
~~~

Chuẩn bị namespace, project cho phép Job và quyền đọc repository. Application chưa bật auto-sync. Hai Job là resource thường, không khai báo hook.

Các bước:

1. Xem desired trước sync; các Job chưa tồn tại có thể được hiển thị Missing ở mức resource.
2. Sync trong môi trường lab đã chuẩn bị.
3. Quan sát `health-success` khi đang chạy rồi hoàn thành.
4. Đọc condition và logs của `health-failed`.
5. Đối chiếu health từng Job với Application tổng hợp.

Các lệnh đọc:

~~~powershell
argocd app get health-lab --show-operation
kubectl -n health-lab get jobs,pods
kubectl -n health-lab describe job health-success
kubectl -n health-lab describe job health-failed
kubectl -n health-lab logs job/health-failed
~~~

Nếu image không kéo được, bài thử đang mắc ở lớp image/runtime; chưa phải bằng chứng Job đã thực thi `exit 1`. Kiểm tra events và image trước khi diễn giải kết quả.

## 15. Lab Suspended và cách quan sát Missing

Thêm `health-lab/job-suspended.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: health-suspended
spec:
  suspend: true
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: registry.example.com/training/shell:REPLACE_WITH_APPROVED_TAG
          command:
            - sh
            - -c
            - echo resumed; exit 0
~~~

Commit và xem diff. Sau khi triển khai, chờ controller Job ghi nhận suspension rồi đọc health resource theo phiên bản Argo CD đang dùng.

Nếu Application còn Degraded vì `health-failed`, Job suspended vẫn có thể có nhãn Suspended riêng. Đây là minh họa rằng health Application không lần lượt đi qua mọi trạng thái resource.

Có thể resume Job lab bằng thay đổi `suspend: false` ở Git rồi sync theo quy trình. Không thao tác trực tiếp trong môi trường dùng chung chỉ để làm nhãn thay đổi.

Để quan sát Missing, ưu tiên trạng thái trước lần sync đầu hoặc thêm một resource mới vào nguồn rồi refresh khi auto-sync đang tắt. Không cần xóa tài nguyên đang phục vụ.

Nếu muốn thử xóa một Job lab đã hoàn thành, trước hết xác nhận Application không tự tạo lại theo policy ngoài ý định. Sau khi xóa, quan sát trạng thái resource và sync status; không áp đặt rằng health tổng hợp phải có một giá trị cố định trên mọi phiên bản.

Unknown có thể được nghiên cứu từ một tình huống thực đã có health message lỗi hoặc từ fixture phục vụ kiểm tra health logic. Không phá cấu hình Lua hệ thống hay làm mất quyền đọc cluster chỉ để ép tạo Unknown trong bài nhập môn.

## 16. Health check cho CRD và custom override

CRD không có một định dạng status chung cho tất cả controller. Một loại có condition `Ready`, loại khác có phase, observed generation hoặc nhiều điều kiện phụ thuộc.

Khi thêm custom health check, cần hiểu:

- Dữ liệu nào nói controller đã xử lý spec mới.
- Điều kiện thành công thật là gì.
- Condition False thể hiện thất bại hay quá trình chờ.
- Message nào giúp người vận hành xử lý.
- Resource con có được phản ánh vào status cha không.

Một check chỉ kiểm tra “object tồn tại” rồi trả Healthy sẽ che mất nhiều tình trạng chưa sẵn sàng. Một check chỉ thấy condition Ready cũ mà không xét generation có thể đánh giá thành công của spec trước.

Cũng cần kiểm tra override hiện có cho các loại chuẩn. Argo CD cho phép custom health thay thế logic built-in theo cấu hình. Vì vậy, cùng một Deployment ở hai cài đặt có thể được đánh giá khác nếu health override khác.

Không dùng annotation bỏ health check như cách sửa mọi resource Degraded. Bỏ một resource khỏi tổng hợp chỉ hợp lý khi đã hiểu vì sao nó không nên quyết định Application health và có cơ chế quan sát thay thế.

Các cơ chế tùy chỉnh và bỏ health của resource được mô tả trong [Custom Health Checks](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#custom-health-checks). Bài này tập trung đọc trạng thái, không yêu cầu thay health logic hệ thống.

## 17. Mẫu xử lý theo trạng thái và bàn giao kết quả

| Trạng thái | Điều cần tránh | Hành động có bằng chứng |
| --- | --- | --- |
| Healthy | Kết luận mọi chức năng/SLO đều đạt | Kiểm tra revision và validation ứng dụng cần thiết |
| Progressing | Sync lặp lại mà chưa đọc message | So sánh tiến triển, replica, conditions và events |
| Degraded | Chỉ đổi timeout hoặc force apply | Xác định nguyên nhân lỗi, tác động và thay đổi khôi phục |
| Suspended | Resume mà không biết chủ ý pause | Kiểm tra nguồn, người chịu trách nhiệm và kế hoạch tiếp tục |
| Missing | Tạo tay resource mà chưa xem ownership | Xác nhận desired identity, apply result và cluster đích |
| Unknown | Ép Healthy để bỏ cảnh báo | Điều tra dữ liệu quan sát và logic health check |

Hồ sơ điều tra ngắn:

~~~text
Application and namespace:
Observed time:
Source revision(s):
Sync status:
Application health/message:
Operation phase and timestamps:
Resource causing concern:
Resource health/message:
Relevant Kubernetes conditions/events:
Observed generation:
Runtime validation:
Next corrective change and owner:
~~~

Bài thực hành đạt yêu cầu khi bạn phân biệt được ba trục sync/health/operation, đọc được lý do của từng resource và giải thích vì sao health tổng hợp có thể khác điều bạn đoán từ một Pod riêng lẻ.
