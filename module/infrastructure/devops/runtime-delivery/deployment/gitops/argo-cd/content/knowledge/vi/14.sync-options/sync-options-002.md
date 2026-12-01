# Đánh giá Replace và Force với khả năng tái tạo tài nguyên

`Replace` và `Force` thay đổi cách Argo CD đưa manifest xuống Kubernetes. Chúng có thể phù hợp với một resource cần cập nhật bằng cách khác hoặc cần được xóa rồi tạo lại, nhưng không phải lựa chọn mặc định để xử lý mọi lỗi sync.

Điều cần đánh giá không chỉ là operation có chuyển sang Succeeded hay không. Phải biết đối tượng có giữ UID, tài nguyên phụ thuộc có bị xóa, công việc có bị chạy lại và dữ liệu hoặc dịch vụ có chịu gián đoạn không. Bài này dùng ConfigMap và Job trong namespace thử nghiệm để quan sát những khác biệt đó.

## 1. Tách desired state khỏi phương thức áp dụng

Manifest mô tả trạng thái mong muốn. Sync option quyết định một phần cách trạng thái ấy được gửi tới API.

| Phương thức | Cách hiểu cơ bản |
| --- | --- |
| Client-side apply | Tính và áp dụng thay đổi theo cơ chế apply phía client |
| Server-side apply | API server quản lý việc áp dụng cùng quyền sở hữu trường |
| Replace | Thay cấu hình đối tượng bằng thao tác replace/create theo trạng thái tồn tại |
| Force kết hợp Replace | Có thể xóa đối tượng cũ rồi tạo đối tượng mới cùng tên |

Hai option cuối không làm manifest sai trở thành đúng. Quyền, schema, admission policy, quota và khả năng chạy workload vẫn cần đáp ứng.

Ví dụ, nếu image không tồn tại, tạo lại Job không làm image tải được. Nếu một custom resource có spec bị admission từ chối, xóa bản cũ có thể để lại khoảng trống mà bản mới vẫn không được tạo.

Vì vậy, trước khi chọn phương thức, xác định lỗi đang nằm ở phép áp dụng, một trường immutable, quyền API hay runtime của ứng dụng.

## 2. Replace không có nghĩa luôn xóa và tạo lại

Khi `Replace=true` có hiệu lực, Argo CD dùng nhánh replace cho resource đã tồn tại hoặc create nếu chưa tồn tại, theo triển khai và loại resource.

Ví dụ trên một resource:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Replace=true
~~~

Một cập nhật hợp lệ bằng replace có thể giữ nguyên UID. Không nên mô tả Replace đơn lẻ là “mỗi lần sync đều tạo object mới”.

Tuy nhiên, replace cũng không đồng nghĩa apply với một tên khác. Đây là thao tác cập nhật cấu hình theo phương thức khác, có yêu cầu về nội dung object và vẫn chịu quy tắc API. Một trường bất biến có thể tiếp tục bị từ chối.

Tài liệu Argo CD nêu trường hợp manifest quá lớn làm cơ chế last-applied annotation không phù hợp như một lý do xem xét Replace. Cũng cần đánh giá server-side apply và tác động quyền sở hữu trường thay vì tự động chọn replace cho mọi object lớn. [Replace Resource Instead Of Applying Changes](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#replace-resource-instead-of-applying-changes)

Cụm “có thể phải tái tạo” là điều cần kiểm tra theo kind, option kết hợp và phiên bản, không phải kết luận mọi replace đều đổi UID.

## 3. Force có ý nghĩa trong ngữ cảnh cụ thể

Mẫu thường dùng cho một resource cần xóa rồi tạo lại:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Force=true,Replace=true
~~~

Với Job thông thường trong bài lab, tổ hợp này cho phép thực hiện nhánh force replace để tạo một lần chạy mới. Job mới có thể cùng name nhưng có UID khác.

Không diễn giải `Force=true` độc lập như một phép “chạy lại mọi thứ” trong mọi chế độ:

- Trong nhánh client-side apply, force được xử lý theo cơ chế apply/force tương ứng.
- Trong nhánh replace, force có thể dẫn tới xóa rồi tạo lại.
- Khi dùng server-side apply mà không có Replace, force không trở thành một lệnh xóa/tạo lại.

Tài liệu Argo CD phân biệt tổ hợp Force/Replace với trường hợp server-side apply và `--force-conflicts`. [Force Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#force-sync)

Một từ “force” có thể xuất hiện ở CLI, sync strategy hoặc cơ chế xử lý conflict. Trước khi dự đoán tác động, đọc option nào có hiệu lực và nhánh thực thi nào được chọn.

## 4. Đừng nhầm Force với force-conflicts

`--force-conflicts` của server-side apply liên quan tới xung đột quyền sở hữu trường. Nó không có cùng ý nghĩa với việc xóa đối tượng rồi tạo một UID mới.

Bảng minh họa cho các nhánh phổ biến:

| Replace | Force | Server-side apply | Điều cần dự kiến |
| --- | --- | --- | --- |
| Không | Không | Không | Apply theo cấu hình thông thường |
| Không | Có | Không | Force của client-side apply; không hứa mọi lần đều tái tạo |
| Không | Có | Có | Không suy ra xóa/tạo lại từ Force đơn lẻ |
| Có | Không | Bất kỳ | Replace/create có ưu tiên; vẫn có thể lỗi immutable |
| Có | Có | Bất kỳ | Nhánh force replace có khả năng xóa/tạo lại resource phù hợp |

`Replace=true` được ưu tiên so với `ServerSideApply=true` theo tài liệu. Không đặt cả hai rồi giả định server-side apply sẽ bảo vệ bạn khỏi hành vi replace.

Có những xử lý riêng cho kind trong mã sync engine. Không dùng bảng khái quát như cam kết mọi resource, đặc biệt Namespace hoặc CRD, đều đi qua cùng đường delete/create. [Nhánh áp dụng trong sync engine](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

Nếu mục tiêu chỉ là giải quyết field ownership, hãy điều tra managedFields và thiết kế quyền sở hữu. Không chuyển ngay sang tái tạo resource vì thấy chữ conflict.

## 5. Immutable vẫn là quy tắc của API

Một số trường không được thay đổi trực tiếp sau khi object được tạo. Replace không phải cơ chế bỏ qua mọi validation.

Ví dụ, với Job thông thường đã chạy, thay lệnh trong Pod template thường bị từ chối vì phần template chịu ràng buộc bất biến. Kubernetes có một số ngoại lệ cụ thể theo trạng thái và phiên bản, nhưng không có nghĩa mọi trường của Job đều được cập nhật tùy ý. [Kiểm tra cập nhật Job trong Kubernetes](https://github.com/kubernetes/kubernetes/blob/master/pkg/apis/batch/validation/validation.go)

Cách suy nghĩ:

~~~text
Cần thay trường immutable
          |
          v
Có thể mô hình hóa thành một đối tượng/lần chạy mới không?
          |
          v
Nếu phải tái tạo: đánh giá vòng đời, dữ liệu và phụ thuộc
          |
          v
Chọn phương thức cùng phạm vi cụ thể, rồi kiểm chứng
~~~

Có thể đổi tên cho một Job đại diện một lần chạy mới hoặc sử dụng hook/workflow phù hợp với quy trình. Force/Replace là một lựa chọn trong thiết kế vòng đời, không phải cách duy nhất để “nâng cấp Job”.

Đối với Deployment, nhiều cập nhật Pod template được hỗ trợ thông qua rollout bình thường. Xóa/tạo lại cả Deployment chỉ để đổi image có thể làm mất lợi ích của cơ chế rollout mà Kubernetes đã cung cấp.

## 6. UID là bằng chứng quan trọng của việc tái tạo

Kubernetes name có thể được dùng lại sau khi object cũ bị xóa. UID định danh một lần tồn tại cụ thể của đối tượng.

~~~text
Trước: Job/rerun-demo, UID = U1
Sau:   Job/rerun-demo, UID = U2
U1 khác U2 -> đã có đối tượng khác cùng tên
~~~

Kubernetes cấp UID riêng cho từng object được tạo để phân biệt những lần tồn tại có danh tính tên tương tự. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/#uids)

Các dữ liệu nên ghi:

| Trường | Giá trị chẩn đoán |
| --- | --- |
| `metadata.uid` | Có phải cùng một object không |
| `metadata.creationTimestamp` | Thời điểm tạo của object hiện tại |
| `metadata.resourceVersion` | Phiên bản lưu trữ hiện tại; đổi không đồng nghĩa tái tạo |
| `metadata.ownerReferences` | Resource phụ thuộc đang gắn với owner nào |
| Conditions/status | Kết quả xử lý của controller |
| Event và log | Quá trình xóa, tạo, chạy hoặc lỗi |

Không chỉ dựa vào name hoặc trạng thái Synced. Một object mới cùng tên vẫn có thể đang Pending, thất bại hoặc trỏ tới một tài nguyên bên ngoài khác.

## 7. Những tác động cần đánh giá trước tái tạo

Khi object bị xóa, ảnh hưởng có thể lan theo quan hệ phụ thuộc.

| Loại resource | Điều cần đánh giá |
| --- | --- |
| Job | Công việc có chạy lại và có lặp tác dụng ngoài không |
| Deployment/StatefulSet | Pod, khả năng phục vụ, định danh và cách rollout |
| Service | Endpoint, IP được cấp, client và hệ thống bên ngoài |
| PVC/PV | Binding, reclaim policy, dữ liệu và storage backend |
| Custom resource | Finalizer, tài nguyên con và thao tác của operator |
| Resource dùng chung | Những Application hoặc người dùng khác phụ thuộc vào nó |
| Namespace/CRD | Phạm vi rất rộng và cách xử lý riêng của phiên bản |

Kubernetes sử dụng owner references và garbage collection để xử lý nhiều tài nguyên phụ thuộc khi owner bị xóa. Labels và tên giống nhau không thay thế UID của owner. [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/)

Đối với dữ liệu lưu trữ, việc tạo lại PVC cùng tên không tự bảo đảm gắn lại dữ liệu cũ. Reclaim policy và CSI/controller quyết định thêm nhiều phần của vòng đời. [Persistent Volumes: Reclaiming](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#reclaiming)

Không dùng force replace để thử trực tiếp trên Namespace, CRD hoặc resource dữ liệu chỉ vì một Job lab đã tái tạo được. Mỗi kind cần đánh giá theo API và controller của nó.

## 8. Xóa và tạo lại không phải một giao dịch nguyên tử

Trình tự có thể có khoảng trống:

~~~text
Object U1 tồn tại
       |
       v
Yêu cầu xóa U1
       |
       v
Chờ xóa / finalizer / phụ thuộc
       |
       v
Tạo object U2
       |
       v
Controller xử lý U2 và workload khởi động
~~~

Nếu bước tạo thất bại sau khi object cũ đã mất, không có cơ chế chung tự phục hồi U1 cùng UID và trạng thái cũ.

Các nguyên nhân bản mới chưa được tạo hoặc chưa hoạt động gồm quota, admission, quyền, lỗi image, thiếu volume, dịch vụ ngoài hoặc manifest không còn hợp lệ. Một dry-run không mô phỏng đầy đủ quá trình xóa cùng mọi diễn biến giữa các bước.

Bản mới tạo thành công cũng chưa chứng minh không có gián đoạn. Service có thể chưa có endpoint, Job có thể đang chạy lại hoặc dữ liệu bên ngoài có thể chưa sẵn sàng.

Khi đánh giá khả năng tái tạo, hỏi rõ object có chấp nhận vắng mặt trong một khoảng thời gian không và hệ thống nhận biết phiên bản mới bằng cách nào.

## 9. Chọn phạm vi option hẹp

Replace có thể được đặt ở cấp Application:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - Replace=true
~~~

Cấu hình này có phạm vi rộng. Nếu lý do chỉ liên quan một Job, ưu tiên khai báo option trên chính resource đó:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: rerun-demo
  namespace: replace-force-lab
  annotations:
    argocd.argoproj.io/sync-options: Force=true,Replace=true
~~~

Không nhầm annotation trên resource workload với annotation trên object Application. Muốn ảnh hưởng cách sync một Job, kiểm tra annotation đã xuất hiện trong manifest Job render cuối cùng.

Cờ CLI như `--replace` hoặc `--force` cũng phải được đọc theo scope của operation và các resource được chọn. Một cờ cấp lần sync có thể tác động nhiều resource hơn vấn đề đang xử lý.

Không mặc định `Replace=false` trên một resource sẽ phủ nhận mọi Replace=true cấp Application trong mọi phiên bản. Cần đọc cách kết hợp option thực tế; cách chắc chắn để thu hẹp là bỏ lựa chọn rộng không cần thiết và khai báo đúng các resource đã được đánh giá.

## 10. Kiểm tra option ở cả desired và live

Trước operation, đọc cả hai:

~~~shell
argocd app manifests replace-force-lab --app-namespace argocd
kubectl -n replace-force-lab get job rerun-demo -o yaml
argocd app get replace-force-lab --app-namespace argocd -o yaml
~~~

Trong mã sync engine hiện tại, nhánh chọn Replace/Force còn xét annotation ở đối tượng live bên cạnh target và lựa chọn operation. Do đó, gỡ annotation khỏi Git chưa đủ để khẳng định lần sync đầu tiên sau đó sẽ không dùng hành vi cũ.

Đây là chi tiết phụ thuộc triển khai/phiên bản, cần kiểm tra khi lập kế hoạch thu hồi option. [Cách tính shouldReplace và force](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

Thông tin cần ghi:

- Option của Application.
- Option/cờ của operation sắp chạy.
- Annotation trong manifest render.
- Annotation còn trên live resource.
- Các lựa chọn khác có thể làm resource bị bỏ qua hoặc thay đổi phương thức.

Nếu trường hợp có nhiều nguồn, xem manifest cuối sau ghép nguồn; một file YAML riêng chưa chứng minh annotation cuối cùng trên object là gì.

## 11. Không đồng nhất Replace/Force với prune hoặc hook

Prune xử lý resource được quản lý nhưng không còn trong desired state. Force replace có thể xóa resource vẫn còn trong desired để tạo lại cùng tên.

Vì vậy, `--prune=false` không phải bảo đảm “lần sync này không xóa object nào” nếu resource được xử lý bằng một phương thức có tái tạo.

Hook lại là thiết kế vòng đời khác:

| Cơ chế | Câu hỏi chính |
| --- | --- |
| Replace | Resource được cập nhật theo phương thức nào |
| Force replace | Có xóa/tạo lại trong khi xử lý resource đó không |
| Prune | Resource không còn trong desired có bị xóa không |
| Hook | Resource chạy ở phase nào và được cleanup theo policy nào |
| ApplyOutOfSyncOnly | Resource nào thực sự được áp dụng trong lượt sync |

Một Job có annotation Force/Replace thông thường không tự trở thành PreSync hoặc PostSync hook. Nếu cần migration chạy đúng phase, thiết kế hook và kiểm tra tính chạy lặp của tác vụ.

Khi resource được bỏ qua bởi phạm vi sync hoặc cơ chế tối ưu, không hứa Force khiến nó chạy lại trong mọi operation. Cần xác nhận resource thực sự được đưa vào bước xử lý.

## 12. Chuẩn bị bài lab có thể quan sát

Dùng một Application riêng:

~~~text
Application: replace-force-lab
Namespace chứa Application: argocd
Namespace workload: replace-force-lab
Nguồn: repository và branch thử nghiệm riêng
Resource: một ConfigMap và một Job chỉ ghi log
~~~

Điều kiện:

- Đồng bộ thủ công; không có auto-sync hoặc CI khác gửi operation.
- Không đặt Replace/Force toàn Application.
- Không bật server-side apply hoặc ApplyOutOfSyncOnly cho ca cơ bản.
- Không dùng PVC, hệ thống ngoài, hook hoặc dữ liệu nghiệp vụ.
- Namespace tồn tại hoặc có cơ chế CreateNamespace đã được kiểm tra.
- Image minh họa có thể được tải và đáp ứng policy cluster.
- Lưu revision của mỗi bước và UID trước khi đổi.

Bài không yêu cầu thực hiện lỗi trên hệ thống đang phục vụ. Nếu chưa có môi trường phù hợp, có thể phân tích thuật toán cùng manifest và lập bảng kỳ vọng trước khi thực hành.

Các lệnh sync phía dưới là triển khai thật trong lab. Xem Application, destination và diff trước khi chạy; không sao chép sang Application khác chỉ vì cùng có kind Job.

## 13. Baseline: tạo ConfigMap và Job lần đầu

Manifest nguồn ban đầu:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: replace-marker
  namespace: replace-force-lab
data:
  value: A
---
apiVersion: batch/v1
kind: Job
metadata:
  name: rerun-demo
  namespace: replace-force-lab
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    metadata:
      labels:
        app: rerun-demo
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo lab-run-A
~~~

Không đặt TTL cleanup để giữ Job cùng log phục vụ quan sát. Job chỉ ghi một dòng; nó không gửi request hoặc sửa dữ liệu ngoài cluster.

Commit/push baseline A, kiểm tra nguồn và sync:

~~~shell
argocd app sync replace-force-lab --app-namespace argocd --prune=false --dry-run=false
kubectl -n replace-force-lab wait --for=condition=complete job/rerun-demo --timeout=120s
kubectl -n replace-force-lab logs job/rerun-demo
~~~

Kiểm tra mã thoát từng lệnh. Baseline đạt khi Job hoàn tất và log có `lab-run-A`.

Ghi UID:

~~~powershell
$jobUidA = kubectl -n replace-force-lab get job rerun-demo -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Khong doc duoc UID Job baseline'
}

$configMapUidA = kubectl -n replace-force-lab get configmap replace-marker -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Khong doc duoc UID ConfigMap baseline'
}

Write-Output "Job UID ban dau: $jobUidA"
Write-Output "ConfigMap UID ban dau: $configMapUidA"
~~~

Giữ hai giá trị hoặc ghi chúng vào hồ sơ thực hành trước bước kế tiếp.

## 14. Ca A: Replace trên trường cập nhật được

Trong nguồn, sửa ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: replace-marker
  namespace: replace-force-lab
  annotations:
    argocd.argoproj.io/sync-options: Replace=true
data:
  value: B
~~~

Giữ nguyên Job baseline. Commit/push revision mới, xem diff rồi sync Application lab.

Đọc lại:

~~~shell
kubectl -n replace-force-lab get configmap replace-marker -o yaml
argocd app get replace-force-lab --app-namespace argocd --show-operation -o yaml
~~~

So sánh:

~~~powershell
$configMapUidB = kubectl -n replace-force-lab get configmap replace-marker -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Khong doc duoc UID ConfigMap sau Replace'
}

Write-Output "UID truoc: $configMapUidA"
Write-Output "UID sau: $configMapUidB"
~~~

Với ConfigMap thường có field data cập nhật hợp lệ, kỳ vọng dữ liệu B và UID giữ nguyên. Nếu UID đổi, kiểm tra option/cờ rộng, thao tác đồng thời hoặc việc object đã bị xóa bởi thành phần khác trước khi kết luận Replace đơn lẻ luôn tái tạo.

Ca này chứng minh cần đo danh tính object, không chỉ dựa vào tên phương thức.

## 15. Ca B: thay Pod template của Job bằng apply

Giữ ConfigMap như ca trước. Sửa lệnh của Job trong Git:

~~~yaml
command:
  - sh
  - -c
  - echo lab-run-B
~~~

Chưa thêm Replace hoặc Force vào Job. Commit/push rồi chạy sync thông thường trong lab.

Với Job đã chạy của bài này, kỳ vọng thao tác cập nhật Pod template bị từ chối theo ràng buộc API. Đọc thông báo resource trong operation thay vì chỉ nhìn phase tổng.

Kiểm chứng:

~~~shell
argocd app get replace-force-lab --app-namespace argocd --show-operation -o yaml
kubectl -n replace-force-lab get job rerun-demo -o yaml
kubectl -n replace-force-lab logs job/rerun-demo
~~~

UID Job vẫn cần được đối chiếu với `$jobUidA`. Một operation thất bại không đồng nghĩa mọi resource trong Application giữ nguyên: những thao tác khác có thể đã hoàn tất. Lab phải ghi kết quả từng object.

Không tăng retry vô hạn cho lỗi immutable. Đó là khác biệt về vòng đời/validation, không phải một lỗi mạng tạm thời.

## 16. Ca C: chỉ Replace chưa bỏ được immutable

Thêm annotation riêng trên Job:

~~~yaml
metadata:
  name: rerun-demo
  namespace: replace-force-lab
  annotations:
    argocd.argoproj.io/sync-options: Replace=true
~~~

Giữ Pod template yêu cầu `lab-run-B`, commit/push và sync. Kỳ vọng API vẫn có thể từ chối việc đổi Pod template của Job đã tồn tại; replace đơn lẻ không vô hiệu hóa quy tắc immutable.

Đọc option có hiệu lực cùng message. Nếu Job lại được tạo mới, kiểm tra có Force ở live annotation, cờ operation hoặc một tác vụ khác đã xóa Job không. Đó là lý do bài bắt đầu từ Job không có option và đồng bộ thủ công.

Ghi lại:

| Dữ liệu | Câu hỏi |
| --- | --- |
| Target annotation | Có đúng chỉ Replace=true không |
| Live annotation | Có Force=true còn sót không |
| Operation/cờ CLI | Có bật force ở phạm vi rộng không |
| UID | Có thực sự đổi không |
| Kết quả API | Bị từ chối ở trường nào |
| Log | Có lần chạy mới hay vẫn log cũ |

Việc xem đầy đủ những dữ liệu này giúp phân biệt lỗi immutable với một phép tái tạo đã xảy ra mà người thực hành không nhận biết.

## 17. Ca D: Force kết hợp Replace trên Job lab

Đổi annotation Job tại nguồn thành:

~~~yaml
metadata:
  name: rerun-demo
  namespace: replace-force-lab
  annotations:
    argocd.argoproj.io/sync-options: Force=true,Replace=true
~~~

Giữ nội dung Job chỉ ghi `lab-run-B`. Xem diff, xác nhận đúng một Job cần tái tạo và sync:

~~~shell
argocd app sync replace-force-lab --app-namespace argocd --prune=false --dry-run=false
kubectl -n replace-force-lab wait --for=condition=complete job/rerun-demo --timeout=120s
kubectl -n replace-force-lab logs job/rerun-demo
~~~

Đối chiếu UID:

~~~powershell
$jobUidB = kubectl -n replace-force-lab get job rerun-demo -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Khong doc duoc UID Job sau Force Replace'
}
if ($jobUidB -eq $jobUidA) {
    throw 'Chua co bang chung Job duoc tai tao: UID van nhu baseline'
}

Write-Output "Job cu: $jobUidA"
Write-Output "Job moi: $jobUidB"
~~~

Kết quả mong đợi: Job cùng tên có UID mới, được chạy với lệnh B và có kết quả phù hợp. Kiểm tra thêm Pod mới và ownerReferences trỏ UID Job mới.

Đừng chỉ nhìn `status.succeeded: 1` rồi coi đó là lần chạy B. Trạng thái ấy cũng từng tồn tại ở Job A; UID và log của object hiện tại mới giúp đối chiếu.

Các ví dụ là hướng dẫn thực hành, không phải báo cáo một cluster đã được chạy sẵn.

## 18. Chạy lại cùng manifest có ý nghĩa gì

Trong lab thủ công, có thể thực hiện thêm một lần sync toàn Application với Job Force/Replace vẫn được đưa vào xử lý. Ghi UID trước/sau và log.

Nếu Job được tái tạo, đây là một lần chạy mới dù câu lệnh không đổi. Trong công việc thật, tác dụng có thể gồm gửi email lặp, nạp dữ liệu trùng, chạy migration lại hoặc gọi API thêm lần nữa.

Một tác vụ chấp nhận chạy lại cần có thiết kế phù hợp: idempotency key, trạng thái hoàn tất được lưu, transaction, kiểm tra phiên bản hoặc cơ chế tương đương của hệ thống. Annotation Force không cung cấp những đảm bảo đó.

Ngược lại, nếu scope hoặc ApplyOutOfSyncOnly làm resource không được xử lý, không kỳ vọng cứ có annotation là Job tự chạy theo đồng hồ. Nó vẫn là phần của một operation và kế hoạch thực thi.

Nếu mục tiêu là tác vụ định kỳ, cân nhắc CronJob hoặc hệ thống workflow. Nếu mục tiêu là bước của phát hành, cân nhắc hook cùng thứ tự và cleanup. Lựa chọn cần dựa trên vòng đời công việc.

## 19. Thu hồi option sau bài lab hoặc thao tác một lần

Nếu Force/Replace chỉ phục vụ một lần tái tạo, không để annotation tồn tại vô thời hạn mà không có chủ đích.

Trình tự thu hồi:

1. Giữ chế độ thủ công để kiểm soát lần sync tiếp theo.
2. Gỡ option khỏi nguồn có thẩm quyền và kiểm tra manifest render.
3. Xác nhận không còn Replace/Force cấp Application hoặc cờ operation dự kiến.
4. Đọc annotation còn trên live Job.
5. Nếu phiên bản xét live annotation, thu hồi phần live tương ứng trước sync không tái tạo tiếp.
6. Sync theo phương thức đã chọn và đối chiếu UID.

Trong lab, key trên Job chỉ chứa hai option đã thêm. Sau khi nguồn đã được sửa, có thể xóa đúng annotation live đó:

~~~shell
kubectl -n replace-force-lab annotate job rerun-demo argocd.argoproj.io/sync-options-
~~~

Lệnh trên sửa live Job cụ thể. Chỉ dùng nguyên dạng khi key thực sự không chứa option khác cần giữ. Trong hệ thống thật, đọc và cập nhật nội dung key sao cho bảo toàn những lựa chọn còn có chủ đích.

Không chỉ đặt target `Force=false` rồi bỏ qua một `Force=true` còn trên live nếu phiên bản kết hợp theo cách vẫn xét giá trị live. Kiểm chứng sau thu hồi bằng manifest, live object và operation.

Để kiểm tra không tái tạo, có thể thay một label ở metadata Job, giữ nguyên Pod template rồi sync theo cách bình thường. UID cần giữ nguyên nếu chỉ có cập nhật hợp lệ và không còn luồng tái tạo khác.

## 20. Phân biệt thu hồi option với khôi phục tài nguyên

Gỡ Force/Replace chỉ thay cách xử lý những operation sau. Nó không khôi phục:

- UID của object đã xóa.
- Status hoặc lịch sử chạy của Job cũ.
- Pod/log đã được cleanup.
- Dữ liệu bị tác vụ xóa hoặc ghi.
- IP hay định danh được hệ thống ngoài cấp lại.
- Resource phụ thuộc đã bị garbage collection.

Nếu bản mới tạo thất bại sau khi bản cũ mất, cần kiểm kê trạng thái hiện tại rồi chọn phục hồi bằng manifest hợp lệ, backup hoặc quy trình của controller tương ứng.

Không sửa UID hay ownerReferences thủ công để giả lập một object cũ. Những định danh ấy tham gia cơ chế quản lý của Kubernetes và cần được tạo/thiết lập đúng theo API cùng controller.

Một revert Git có thể đưa desired manifest về bản trước nhưng vẫn tạo object mới hoặc chạy lại công việc. Với dữ liệu ngoài, rollback cấu hình và rollback dữ liệu là hai vấn đề khác nhau.

## 21. Chẩn đoán kết quả không như dự kiến

| Hiện tượng | Cần kiểm tra |
| --- | --- |
| Replace vẫn lỗi immutable | API có cho phép cập nhật trường đó không |
| Force với SSA không tạo UID mới | Có Replace không; có đang nhầm force-conflicts không |
| Gỡ option Git nhưng vẫn tái tạo | Live annotation, cờ operation, option cấp Application |
| Prune=false nhưng object bị xóa | Nhánh tái tạo, hook cleanup hoặc controller khác |
| Job cùng tên nhưng không thấy log mới | UID, Pod owner, command render và trạng thái thật |
| Xóa xong nhưng tạo không được | Admission, quota, quyền, manifest và tài nguyên phụ thuộc |
| Resource còn Terminating | Finalizer, controller cleanup, quan hệ phụ thuộc |
| Application Synced nhưng workload chưa chạy | Health, image, scheduling và controller status |
| Resource không chạy lại | Có bị scope hoặc ApplyOutOfSyncOnly bỏ qua không |
| Nhiều object bị tác động ngoài ý định | Option/cờ được đặt ở phạm vi rộng |

Đọc lỗi cụ thể trước khi thêm nhiều option cùng lúc. Khi thay một biến mỗi lượt và ghi UID, bạn có thể xác định chính xác phương thức nào tạo ra kết quả.

Bài hoàn thành khi có bảng so sánh apply, replace và force replace; có bằng chứng UID cho ConfigMap/Job; giải thích được giới hạn với SSA, immutable, prune và dữ liệu; đồng thời đã thu hồi option thử nghiệm theo kế hoạch.

Lựa chọn phù hợp là lựa chọn có lý do về vòng đời, phạm vi được kiểm soát và bằng chứng sau thực hiện. Một operation Succeeded chỉ là một phần của kết quả cần đánh giá.
