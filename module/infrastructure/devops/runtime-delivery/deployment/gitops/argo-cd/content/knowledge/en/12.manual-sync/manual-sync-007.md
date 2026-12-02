# Dừng thao tác đang chạy và kiểm tra trạng thái thực còn lại

Khi một lần sync triển khai nhầm revision, chờ hook quá lâu hoặc cần nhường quyền xử lý cho người vận hành, có thể cần chấm dứt operation đang chạy. Trong Argo CD, thao tác này được thực hiện qua `argocd app terminate-op` hoặc hành động tương ứng trong giao diện.

Dừng operation không đưa cluster trở về trạng thái trước khi triển khai. Một số manifest có thể đã được áp dụng, một số resource có thể đã bị prune, và controller Kubernetes có thể tiếp tục xử lý cấu hình đã nhận. Vì vậy, kết quả cần đạt gồm hai phần: operation đích không còn chạy và trạng thái thực sau khi dừng đã được kiểm kê đủ để chọn bước tiếp theo.

## 1. Phân biệt các lớp có thể dừng

Một lần triển khai có nhiều tiến trình khác nhau. Mỗi thao tác chỉ tác động một phạm vi:

| Thao tác | Phạm vi chính | Điều còn phải kiểm tra |
| --- | --- | --- |
| Nhấn Ctrl+C ở terminal | Tiến trình CLI đang chạy hoặc đang chờ | Operation phía server có tiếp tục không |
| Wait hết timeout | Bước chờ của người gọi | Sync, hook và workload còn làm việc gì |
| Terminate operation | Operation của Application trong Argo CD | Thay đổi đã áp dụng và công việc trong cluster |
| Tạm dừng auto-sync | Khả năng khởi động sync tự động theo chính sách | Operation đã chạy và controller workload |
| Pause Deployment | Hành vi rollout của Deployment tương ứng | Argo CD, Job, operator và tài nguyên khác |
| Hủy tác vụ ở hệ thống ngoài | Tác vụ của dịch vụ đó | Trạng thái Kubernetes và kết quả đã phát sinh |

Ví dụ, CLI đang `app wait` bị đóng không tự gửi yêu cầu terminate. Ngược lại, terminate operation có thể khiến Argo CD xử lý việc dừng hook, nhưng không đồng nghĩa một giao dịch database mà hook đã gửi sẽ được hoàn tác.

Trước khi hành động, mô tả đúng mục tiêu: “chấm dứt operation của Application X” khác với “dừng mọi tiến trình đang sử dụng dữ liệu Y”.

## 2. Hiểu cơ chế terminate-op

Cú pháp:

~~~shell
argocd app terminate-op APPNAME --app-namespace APPLICATION_NAMESPACE
~~~

Với Application minh họa:

~~~shell
argocd app terminate-op catalog-dev --app-namespace argocd
~~~

`argocd` ở đây là namespace chứa Application, không phải namespace của toàn bộ workload. CLI gửi yêu cầu tới Argo CD; quyền cần thiết và kết quả phụ thuộc bản cài đặt. [Tham chiếu terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/)

Ở cách triển khai hiện tại, API đánh dấu operation là `Terminating`, rồi application-controller xử lý phần kết thúc. API có kiểm tra quyền sync đối với Application. Nếu không còn operation phù hợp, API có thể trả thông báo rằng không có operation đang chạy. [Xử lý TerminateOperation tại API server](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go)

Đây là quá trình bất đồng bộ. Lệnh trả thành công xác nhận yêu cầu đã được xử lý ở bước API; không đủ để kết luận mọi resource liên quan đã ngừng hoạt động. Cần đọc lại operation và cluster.

Tên phase cuối có thể khiến người mới nhầm: operation do người vận hành terminate thường kết thúc bằng `Failed` kèm thông báo xác nhận đã terminate, hoặc `Error` nếu phần kết thúc gặp lỗi. Không yêu cầu phase phải là `Succeeded` để công nhận yêu cầu dừng đã có hiệu lực.

## 3. Những gì đã xảy ra không được tự hoàn tác

Một operation có thể thực hiện nhiều thao tác trước khi nhận terminate:

~~~text
ConfigMap mới đã áp dụng
        |
        v
Deployment đã đổi Pod template
        |
        v
Job đang chạy
        |
        v
Một wave tiếp theo chưa được thực hiện
        |
        v
Yêu cầu terminate được gửi
~~~

Trạng thái còn lại có thể là tổ hợp của bản cũ và bản mới. Đây là điều phải kiểm tra, không phải một trạng thái lỗi duy nhất được suy ra từ phase operation.

Các ví dụ:

- ConfigMap đã cập nhật vẫn giữ giá trị mới.
- Deployment đã nhận template mới có thể tiếp tục rollout theo controller Kubernetes.
- Job thông thường đã được tạo có thể tiếp tục chạy theo Job controller.
- Hook đang chạy có thể được Argo CD xử lý xóa khi terminate.
- Resource đã nhận yêu cầu xóa có thể còn Terminating do finalizer.
- Một yêu cầu cấp database hoặc chạy workflow bên ngoài có thể đã được tiếp nhận.
- Volume hoặc dữ liệu ngoài đã thay đổi không trở về bản cũ nhờ terminate.

Terminate cũng không phải một lệnh xóa toàn bộ resource của Application. Nếu cần xóa hoặc khôi phục tài nguyên cụ thể, đó là quyết định tiếp theo dựa trên kiểm kê thực tế.

## 4. Kiểm tra operation trước khi yêu cầu dừng

Đầu tiên xác minh đúng context và Application:

~~~shell
argocd context
argocd app get catalog-dev --app-namespace argocd --show-operation -o yaml
~~~

Trong output, đọc:

| Trường hoặc nhóm thông tin | Điều cần ghi nhận |
| --- | --- |
| Tên và namespace Application | Đúng đối tượng cần dừng |
| Project và destination | Đúng cluster, namespace và phạm vi quản lý |
| `operation` | Có yêu cầu đang được xử lý không |
| `status.operationState.phase` | Running, Terminating hay đã kết thúc |
| `startedAt`, `finishedAt` | Mốc thời gian để phân biệt đợt triển khai |
| `syncResult.revision` hoặc `revisions` | Nguồn cụ thể operation đang thực hiện |
| `syncResult.resources` | Resource đã xử lý, hook, phase và thông báo |
| `operationState.operation` | Dry-run, prune, lựa chọn sync và retry của operation |

Không dựa vào thông báo cũ trên terminal nếu Application có thể đã được người khác thao tác. Một lần sync mới có thể đã thay operation mà bạn đang nghĩ tới.

Với Application nhiều nguồn, ghi cả bộ revision và ánh xạ nguồn tương ứng của operation. Không lấy `spec.sources` vừa thay đổi để gắn máy móc với danh sách revisions của một operation cũ.

Mốc bắt đầu, revision và resource đang chờ giúp người vận hành giải thích vì sao cần dừng và kiểm chứng sau đó đã dừng đúng lần chạy.

## 5. Lưu bằng chứng cần thiết trong thời gian cho phép

Nếu cần dừng khẩn cấp để hạn chế tác động tiếp theo, ưu tiên yêu cầu dừng phù hợp rồi lấy chẩn đoán ngay sau đó. Trong tình huống có thời gian quan sát, lưu trạng thái trước terminate để không mất thông tin hook khi cleanup diễn ra.

Những bằng chứng có ích gồm:

- Application YAML hoặc JSON.
- Danh sách resource cùng thông báo operation.
- Manifest nguồn ở revision operation đang dùng.
- Log của hook hoặc workload đang chặn.
- Status của custom resource, Job hoặc Deployment liên quan.
- Mốc thời gian gửi terminate và người thực hiện.

Có thể đọc resource bằng:

~~~shell
argocd app resources catalog-dev --app-namespace argocd
~~~

Nếu dùng kubectl để lấy log hoặc status, kiểm tra kube-context độc lập với context Argo CD. Kubernetes client trỏ nhầm cluster sẽ cho dữ liệu không liên quan, dù tên namespace và Deployment giống nhau.

Giữ bằng chứng tại nơi có quyền truy cập phù hợp. Log và manifest có thể chứa thông tin kết nối hoặc dữ liệu nhạy cảm; chỉ đưa phần cần thiết vào bản ghi sự cố.

## 6. Gửi terminate và kiểm tra kết quả CLI

Ví dụ PowerShell:

~~~powershell
$application = 'catalog-dev'
$applicationNamespace = 'argocd'

argocd app terminate-op $application --app-namespace $applicationNamespace
$terminateExitCode = $LASTEXITCODE

if ($terminateExitCode -ne 0) {
    argocd app get $application --app-namespace $applicationNamespace --show-operation -o yaml
    throw "Yeu cau terminate khong thanh cong. Ma goc: $terminateExitCode"
}
~~~

Kiểm tra `$LASTEXITCODE` ngay sau lệnh terminate. Lưu nó trước khi chạy lệnh đọc vì lệnh đọc có thể thay mã thoát đang giữ.

Nếu nhận “không có operation đang chạy”, đọc lại trạng thái thay vì lặp terminate liên tục. Có thể operation vừa kết thúc, chưa được controller khởi tạo đầy đủ tại thời điểm gửi hoặc bạn đang trỏ sai Application. Kết luận dựa trên trạng thái mới cùng kết quả workload, không chỉ chuỗi thông báo.

Nếu bị từ chối quyền, xác định account, project và Application đang thao tác. Có quyền đọc không tự đồng nghĩa có quyền terminate. Không chuyển sang sửa trực tiếp status chỉ để tránh cơ chế quyền của API.

Trong giao diện, mở đúng Application, kiểm tra operation đang hiển thị rồi chọn hành động terminate tương ứng. Cách bố trí nút có thể khác theo phiên bản, nhưng việc đọc lại trạng thái sau thao tác vẫn cần thực hiện.

## 7. Chờ operation kết thúc theo đúng nghĩa

Sau khi gửi yêu cầu, có thể chờ operation không còn đang xử lý:

~~~shell
argocd app wait catalog-dev --app-namespace argocd --operation --timeout 120
~~~

Chọn riêng `--operation` có chủ đích. Một lệnh wait mặc định còn có thể chờ Synced và Healthy; sau terminate, các điều kiện đó có thể không đạt vì Application còn triển khai dở. Việc chờ toàn bộ điều kiện sẽ làm người vận hành nhầm rằng yêu cầu dừng chưa được xử lý.

Sau đó đọc lại:

~~~shell
argocd app get catalog-dev --app-namespace argocd --refresh --show-operation -o yaml
~~~

Cần xác nhận:

- Operation đích đã có phase kết thúc phù hợp.
- Thông báo cho biết terminate hay lỗi kết thúc nào khác.
- Có thời điểm kết thúc và không còn yêu cầu operation đích đang hoạt động.
- Không có một operation mới vừa bắt đầu thay thế nó.
- Những resource bị cleanup đã được kiểm tra riêng.

`wait --operation` không yêu cầu operation Succeeded và không xác nhận toàn bộ tiến trình bên ngoài đã dừng. Nó chỉ là một bước quan sát trạng thái operation. [Tham chiếu app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

Timeout của bước wait chỉ giới hạn việc chờ ở CLI. Nếu hết thời gian, lấy trạng thái mới và chẩn đoán nguyên nhân; không kết luận rằng toàn bộ hệ thống đã tự dừng do timeout.

## 8. Hiểu cách Argo CD xử lý hook

Không nên nói “terminate chỉ dừng chờ, hook chắc chắn vẫn chạy”. Cách triển khai trong sync engine hiện tại có xử lý kết thúc hook đang chạy, gồm thao tác cleanup liên quan và yêu cầu xóa khi cần. Quá trình này bất đồng bộ và có thể gặp lỗi. [Cơ chế Terminate của sync engine](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

Cũng không nên nói “terminate sẽ bảo đảm mọi việc hook làm đều dừng”. Phải phân biệt:

| Đối tượng | Điều có thể quan sát sau terminate |
| --- | --- |
| Hook Job trong Kubernetes | Được yêu cầu xóa, đang xóa, đã xóa hoặc cleanup lỗi |
| Pod của hook | Có thể còn trong thời gian kết thúc hoặc chưa được dọn |
| Job không phải hook | Không thuộc cùng quy tắc cleanup hook |
| Tác vụ bên ngoài do hook tạo | Cần kiểm tra tại hệ thống đã tiếp nhận tác vụ |
| Thay đổi dữ liệu đã commit | Cần quy trình dữ liệu riêng nếu phải sửa hoặc hoàn tác |

Nếu hook đã gửi một yêu cầu chạy migration từ xa, xóa Pod chỉ chấm dứt tiến trình ở phía Pod theo quá trình Kubernetes thực hiện. Database hoặc dịch vụ từ xa có thể tiếp tục, đã hoàn tất một phần hoặc đã commit kết quả.

Tài liệu về hook lưu ý công việc ngoài cluster và tác vụ dài cần có khả năng báo tiến độ cùng cách xử lý lặp lại. Việc kết thúc operation không tự dừng mọi tác động mà hook đã khởi tạo. [Các lưu ý về hook trong Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

## 9. Kiểm kê trạng thái Kubernetes còn lại

Sau khi operation kết thúc, lấy trạng thái sống thay vì suy ra từ manifest nguồn:

~~~shell
kubectl -n catalog-dev get deployments,replicasets,pods,jobs,services
kubectl -n catalog-dev get configmaps
~~~

Danh sách loại resource ở trên chỉ là ví dụ. Bổ sung PVC, custom resource, Ingress hoặc tài nguyên cấp cluster nếu Application có quản lý chúng. `kubectl get all` cũng không phải cách liệt kê đầy đủ mọi loại đối tượng liên quan.

Với mỗi resource chịu tác động, ghi một hàng:

| Danh tính | Đã thay đổi gì | Trạng thái hiện tại | Công việc còn chạy | Bước cần quyết định |
| --- | --- | --- | --- | --- |
| Deployment API | Template đã đổi | Pod mới Progressing | Deployment controller còn rollout | Giữ bản mới hay khôi phục |
| ConfigMap | Dữ liệu mới đã áp dụng | Tồn tại | Ứng dụng có thể đã đọc giá trị mới | Xác minh tính tương thích |
| Hook Job | Đã tạo | Đang xóa hoặc đã xóa | Kiểm tra Pod và tác vụ ngoài | Xác nhận cleanup |
| Resource prune | Đã yêu cầu xóa | Vắng mặt hoặc Terminating | Finalizer/controller còn xử lý | Đánh giá khả năng phục hồi |

Một output operation có dòng Synced cho Deployment chỉ cho biết thao tác áp dụng đã được ghi nhận; nó không mô tả hết tiến độ Pod. Đọc Deployment và ReplicaSet để biết template mới đã được xử lý tới đâu.

Với custom resource, kiểm tra generation, observedGeneration và conditions theo hợp đồng operator. Terminate Argo CD không tắt operator đó; controller có thể tiếp tục tạo, thay đổi hoặc xóa tài nguyên con theo spec đã nhận.

## 10. Kiểm tra riêng Job, Pod và đối tượng đang xóa

Với một Job cụ thể:

~~~shell
kubectl -n catalog-dev get job catalog-check -o yaml
kubectl -n catalog-dev get pods -l batch.kubernetes.io/job-name=catalog-check
kubectl -n catalog-dev describe job catalog-check
~~~

Tên và label cần lấy từ Job/Pod thực tế; ví dụ không chứng minh mọi cluster đều có Job tên đó. Nếu cần log, đọc trước khi Pod bị cleanup khi điều kiện cho phép.

Kubernetes Job có controller quản lý Pod và việc hoàn tất công việc. Một Job thông thường có thể tiếp tục theo chính sách của nó dù operation Argo CD đã chấm dứt. [Jobs của Kubernetes](https://kubernetes.io/docs/concepts/workloads/controllers/job/)

Đối tượng có `metadata.deletionTimestamp` vẫn có thể còn tồn tại. Đọc `metadata.finalizers`, ownerReferences, events và controller chịu trách nhiệm. Kubernetes dùng finalizer để hoàn tất công việc cần thiết trước khi xóa hẳn đối tượng. [Finalizers của Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)

Không xóa sạch finalizer như bước mặc định để “cho terminate xong”. Làm vậy có thể bỏ qua cleanup hoặc bảo vệ tài nguyên. Trước hết xác định finalizer thuộc thành phần nào và vì sao chưa hoàn tất.

Cũng không xóa hàng loạt mọi Job/Pod có nhãn Application để dừng một hook. Nhãn có thể dùng chung; danh tính resource và quan hệ sở hữu phải được kiểm chứng trước hành động riêng.

## 11. Kiểm tra tự động hóa có thể tạo operation tiếp theo

Terminate chỉ nhắm operation đang chạy. Nó không sửa nguồn Git hoặc vô hiệu hóa mọi con đường tạo sync mới.

Đọc các nguồn điều khiển:

| Nguồn | Điều cần kiểm tra |
| --- | --- |
| Auto-sync | Có đang bật và có revision/parameters mới không |
| Self-heal | Live state khác desired có thể dẫn tới đối soát nào |
| Retry | Operation đích đang retry hay đã kết thúc hẳn |
| CI/CD | Job nào có thể gửi yêu cầu sync khác |
| ApplicationSet | Template/controller nào quản lý spec Application |
| Application cha | Định nghĩa Application có bị đưa về cấu hình cũ không |
| Người vận hành khác | Có thao tác đồng thời vào cùng Application không |

Không khẳng định auto-sync chắc chắn lập tức chạy lại cùng commit sau terminate. Argo CD có quy tắc về revision, parameters, kết quả trước và chính sách tự động. Ngược lại, cũng không coi terminate là bảo đảm sẽ không có sync khác. Revision mới, thay đổi nguồn khác hoặc một yêu cầu từ CI vẫn cần được kiểm soát. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Phân biệt retry của operation hiện tại với operation mới. Mã controller hiện tại không đưa operation đi qua nhánh retry thông thường khi đang xử lý terminate, nhưng đây không phải công tắc tắt toàn bộ tự động hóa bên ngoài. [Xử lý operation và retry tại controller](https://github.com/argoproj/argo-cd/blob/master/controller/appcontroller.go)

Nếu mục tiêu sự cố là ngăn triển khai tiếp trong một khoảng điều tra, áp dụng cơ chế tạm dừng phù hợp tại nguồn quản lý thật và kiểm chứng cấu hình có hiệu lực. Với Application do ApplicationSet quản lý, sửa trực tiếp Application con có thể bị ghi đè. Ghi nhận cách bật lại sau khi xử lý.

## 12. Vì sao terminate không thay thế pause hoặc rollback

Nếu Deployment đã nhận Pod template mới, Deployment controller có trách nhiệm xử lý rollout. Terminate sync không tự đặt `spec.paused` trên Deployment. Khi cần pause rollout, đó là một hành động riêng với semantics Kubernetes và cần được phối hợp với GitOps để không bị đối soát trở lại. [Paused Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#paused)

Tương tự, terminate không chọn một revision cũ rồi áp dụng lại. Khôi phục thường cần lựa chọn rõ:

| Hướng xử lý | Khi phù hợp |
| --- | --- |
| Sửa lỗi và tiếp tục tới trạng thái mong muốn | Bản mới vẫn là đích đúng, lỗi có thể khắc phục |
| Revert thay đổi tại nguồn Git | Cần đưa desired state về cấu hình đã biết |
| Chọn lại bộ revision nguồn | Cần tái lập một cấu hình cụ thể, có thể gồm nhiều nguồn |
| Khôi phục dữ liệu | Dữ liệu đã bị thay đổi hoặc xóa, manifest cũ không đủ |
| Cleanup resource còn lại | Có đối tượng tạm hoặc tác vụ dư đã được xác định |

Nếu định nghĩa mong muốn vẫn yêu cầu bản lỗi, một sửa tay trên cluster có thể chỉ tồn tại tạm thời. Nếu rollback manifest nhưng schema dữ liệu không tương thích, ứng dụng vẫn có thể lỗi. Vì vậy, chọn bước khôi phục sau khi biết resource và dữ liệu đang ở trạng thái nào.

Không yêu cầu trạng thái Application chuyển xanh ngay sau terminate để coi xử lý dừng là hoàn tất. OutOfSync hoặc Degraded có thể là mô tả đúng của tình trạng triển khai dở cần xử lý tiếp.

## 13. Bài thực hành tạo trạng thái dở có kiểm soát

Bài thực hành dùng một Application riêng tên `terminate-lab`, namespace workload `terminate-lab` và repository do bạn quản lý. Không dùng dữ liệu nghiệp vụ hoặc hook gọi dịch vụ ngoài.

Mục tiêu là quan sát ba điều:

1. Một ConfigMap ở wave trước đã thay đổi.
2. Một hook Job ở wave giữa đang chạy khi terminate.
3. Deployment ở wave sau vẫn giữ cấu hình cũ nếu chưa được xử lý.

Chuẩn bị một branch thử nghiệm, chẳng hạn `lab-terminate`, và thư mục `terminate-lab` chứa manifest. Tạo Application trỏ vào thư mục đó với sync thủ công; xác nhận không có ApplicationSet, Application cha hoặc CI khác tự sửa nó. Namespace cần tồn tại hoặc bản cài đặt có cơ chế tạo namespace đã được nhóm chấp thuận cho bài lab.

Một định nghĩa Application minh họa, thay repository và destination bằng giá trị thật:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: terminate-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/argocd-labs.git
    targetRevision: lab-terminate
    path: terminate-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: terminate-lab
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
~~~

Repository trên là địa chỉ minh họa, không phải nguồn tải sẵn. Project phải cho phép nguồn, cluster, namespace và resource cần dùng. Bài chỉ sử dụng ConfigMap, Deployment và Job trong namespace lab.

Trước khi bắt đầu, kiểm tra lại Application hiệu lực: không auto-sync, không retry tùy chỉnh, không force/replace và không có hook ngoài phạm vi bài.

## 14. Tạo trạng thái ban đầu A

Trong thư mục nguồn, tạo ConfigMap và Deployment:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: termination-marker
  namespace: terminate-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
data:
  stage: A
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: termination-demo
  namespace: terminate-lab
  annotations:
    argocd.argoproj.io/sync-wave: "1"
spec:
  replicas: 1
  selector:
    matchLabels:
      app: termination-demo
  template:
    metadata:
      labels:
        app: termination-demo
      annotations:
        lab.example.com/stage: A
    spec:
      containers:
        - name: sleeper
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - sleep 3600
~~~

Image là ví dụ cho môi trường lab; xác nhận registry có thể truy cập và image đáp ứng chính sách cluster trước khi thực hành. Workload chỉ ngủ để minh họa trạng thái Kubernetes, không đại diện một dịch vụ đã được kiểm thử phục vụ người dùng. ConfigMap là dấu mốc quan sát, không được mount vào Deployment.

Commit và push trạng thái A, ghi lại commit đầy đủ. Xem manifest/diff và sync trong Application lab đã kiểm tra:

~~~shell
argocd app sync terminate-lab --app-namespace argocd --prune=false --dry-run=false
argocd app wait terminate-lab --app-namespace argocd --sync --health --operation --timeout 300
~~~

Chỉ tiếp tục khi đọc được ConfigMap A và annotation A trên Pod template của Deployment:

~~~shell
kubectl -n terminate-lab get configmap termination-marker -o yaml
kubectl -n terminate-lab get deployment termination-demo -o yaml
~~~

Nếu baseline chưa đạt, xử lý image, quyền hoặc manifest trước khi tạo tình huống terminate.

## 15. Tạo trạng thái B cùng hook chờ

Sửa hai giá trị trong nguồn Git:

~~~text
ConfigMap termination-marker: data.stage từ A thành B
Deployment termination-demo: Pod template annotation lab.example.com/stage từ A thành B
~~~

Thêm một Job hook ở wave 0:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: termination-hold
  namespace: terminate-lab
  annotations:
    argocd.argoproj.io/hook: Sync
    argocd.argoproj.io/sync-wave: "0"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  template:
    metadata:
      labels:
        app: termination-hold
    spec:
      restartPolicy: Never
      containers:
        - name: hold
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo lab-hook-started; sleep 600; echo lab-hook-finished
~~~

Dòng lệnh trong Job chỉ ghi log và ngủ, không gọi hệ thống ngoài. Thời gian 600 giây tạo khoảng quan sát; đây không phải hook cần dùng cho một quy trình production.

Commit và push B, ghi lại commit đầy đủ. Kiểm tra branch đang trỏ B và không có thay đổi khác xen vào. Xem diff, rồi gửi sync bất đồng bộ tới commit B thật:

~~~powershell
$revisionB = 'YOUR_FULL_COMMIT_B'

if ($revisionB -eq 'YOUR_FULL_COMMIT_B') {
    throw 'Hay thay bang commit B day du trong repository lab'
}

argocd app sync terminate-lab --app-namespace argocd --revision $revisionB --async --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) {
    throw 'Khong khoi dong duoc operation lab'
}
~~~

Quan sát đến khi ConfigMap là B, Job đang hoạt động và Pod template Deployment vẫn là A. Nếu hook đã hoàn tất hoặc Deployment đã chuyển B, không dùng kết quả ấy để kết luận terminate thất bại; tình huống dừng giữa các wave chưa được tạo đúng thời điểm.

## 16. Terminate và đối chiếu trạng thái lab

Lưu trạng thái operation và log hook nếu còn đọc được:

~~~shell
argocd app get terminate-lab --app-namespace argocd --show-operation -o yaml
kubectl -n terminate-lab logs job/termination-hold
~~~

Gửi terminate rồi chờ operation:

~~~shell
argocd app terminate-op terminate-lab --app-namespace argocd
argocd app wait terminate-lab --app-namespace argocd --operation --timeout 120
argocd app get terminate-lab --app-namespace argocd --refresh --show-operation -o yaml
~~~

Trong script, kiểm tra mã thoát từng lệnh, không chỉ dòng cuối. Đối chiếu revision B và thời điểm bắt đầu của operation vừa terminate.

Đọc trạng thái thực:

~~~shell
kubectl -n terminate-lab get configmap termination-marker -o yaml
kubectl -n terminate-lab get deployment termination-demo -o yaml
kubectl -n terminate-lab get job termination-hold -o yaml
kubectl -n terminate-lab get pods
~~~

Với thời điểm dừng đúng, các quan sát dự kiến là:

| Đối tượng | Quan sát cần kiểm chứng |
| --- | --- |
| Operation B | Đã kết thúc với thông báo terminate hoặc ghi nhận lỗi cleanup |
| ConfigMap | Vẫn có stage B; không tự trở lại A |
| Deployment | Pod template còn stage A nếu wave 1 chưa thực hiện |
| Hook Job | Có thể đã vắng mặt hoặc đang bị xóa theo cleanup của bản đang chạy |
| Pod hook | Kiểm tra riêng có còn chạy hoặc đang kết thúc không |
| Application | Có thể OutOfSync vì desired B còn khác Deployment A |

Thông báo NotFound cho Job là dữ liệu quan sát rằng đối tượng đã không còn, không phải lỗi phải sửa bằng cách tạo lại Job ngay. Nếu Job còn tồn tại, đọc deletionTimestamp, finalizer, status và thông báo cleanup trước khi quyết định hành động.

Bài thực hành đạt mục tiêu khi chứng minh được sự khác nhau giữa operation đã dừng và trạng thái cluster đã nhận một phần B.

## 17. Chọn bước tiếp theo từ trạng thái còn lại

Sau bài lab, có hai hướng rõ ràng để tiếp tục học:

**Giữ trạng thái B.** Sửa hoặc loại bỏ hook chờ trong Git, xem diff và tạo một revision mới có chủ đích. Sau đó sync toàn bộ theo kế hoạch để Deployment đạt trạng thái B. Việc chạy lại phải tính đến hook có thể chạy lại; không giả định operation cũ tiếp tục nguyên từ từng dòng đã dừng.

**Trở về ý định A.** Revert các thay đổi lab tại nguồn Git để ConfigMap và Deployment cùng được yêu cầu là A, đồng thời loại bỏ hook chờ khỏi nguồn theo kế hoạch. Xem diff và đồng bộ revision khôi phục. Không coi terminate tự thực hiện nhánh này.

Trong hệ thống thật, quyết định còn phụ thuộc dữ liệu, tương thích phiên bản và tài nguyên bị prune. Trước lần sync kế tiếp, xem lại scope, revision và tùy chọn; không tự thêm prune hoặc force chỉ để loại bỏ mọi dấu vết của operation trước.

Với hook tạm còn lại, xác định đúng tên và quan hệ sở hữu rồi xử lý theo kế hoạch cleanup đã kiểm chứng. Không dùng lệnh xóa namespace để hoàn thành bước quan sát: thao tác đó có phạm vi lớn hơn dừng operation và làm mất bằng chứng cần phân tích.

## 18. Chẩn đoán khi operation vẫn Terminating

Nếu trạng thái Terminating kéo dài, phân loại nơi đang bị chặn:

| Nhóm nguyên nhân | Bằng chứng nên đọc |
| --- | --- |
| Application-controller không xử lý được | Pod, log, leader/shard và hàng đợi liên quan theo bản cài đặt |
| Không dựng được trạng thái sync | Lỗi source, repo-server, manifest hoặc project trong thông báo |
| Không truy cập cluster đích | Cluster connection, API server và lỗi chứng thực |
| Cleanup hook bị từ chối | Quyền get/update/delete trên resource hook cụ thể |
| Finalizer hoặc xóa chưa hoàn tất | deletionTimestamp, finalizers, events, controller sở hữu |
| Đã có operation khác | startedAt, revision và initiatedBy mới |
| UI hoặc dữ liệu đang cũ | Đọc lại Application qua CLI và đối chiếu timestamp |

Restart controller không phải một lệnh rollback hay terminate thay thế. Sau khi hoạt động lại, controller có thể tiếp tục đối soát trạng thái đã lưu. Nếu cần khởi động lại thành phần để sửa lỗi hạ tầng, ghi rõ mục đích và tiếp tục kiểm chứng operation sau đó.

Không xóa `status.operationState` hoặc `operation` trực tiếp như bước xử lý đầu tiên. Làm biến mất dấu vết operation không chứng minh cleanup đã chạy, hook đã dừng hay trạng thái dữ liệu nhất quán. Những biện pháp sửa trạng thái thủ công chỉ nên được cân nhắc theo bằng chứng và hướng dẫn vận hành đúng phiên bản sau khi hiểu nguyên nhân.

## 19. Tiêu chí hoàn thành và bàn giao trạng thái

Một bản ghi kết quả hữu ích cần trả lời được:

- Application, cluster và operation nào đã được yêu cầu terminate?
- Operation dùng revision hoặc bộ revision nào?
- Yêu cầu API thành công chưa, phase và message cuối là gì?
- Resource nào đã thay đổi, bị xóa hoặc chưa xử lý?
- Hook, Pod, Job và tác vụ ngoài nào còn hoạt động?
- Auto-sync, CI hoặc controller nào còn khả năng tạo thay đổi tiếp?
- Trạng thái mong muốn sau xử lý là giữ bản mới hay trở về cấu hình nào?
- Bước khôi phục đã được thực hiện hay vẫn còn cần làm gì?

Hoàn thành bài khi có bằng chứng operation đích đã kết thúc, đã kiểm tra trạng thái thực và có một quyết định tiếp theo dựa trên kiểm kê đó. Không dùng riêng chữ Failed của operation để suy ra toàn hệ thống hỏng, cũng không dùng riêng chữ Healthy để bỏ qua một cấu hình mới chỉ được áp dụng một phần.

Kỹ năng quan trọng là đọc đúng ranh giới giữa yêu cầu dừng, xử lý của Argo CD và công việc còn lại trong Kubernetes hoặc hệ thống ngoài. Ranh giới ấy giúp người vận hành dừng đúng đối tượng và khôi phục từ trạng thái đang tồn tại.
