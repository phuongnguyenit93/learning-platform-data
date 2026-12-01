# Quản lý tên hook, generateName và hook deletion policy

Tên hook quyết định Argo CD nhận diện object nào trong Kubernetes. Hook deletion policy quyết định khi nào object đó được dọn hoặc thay thế trong vòng đời sync. Hai lựa chọn cần được thiết kế cùng nhau: một tên cố định cần cách xử lý lần chạy trước, còn tên được sinh theo operation cần cách hạn chế những object lịch sử còn lại.

Mục tiêu không chỉ là chạy được Job. Cần phân biệt lần chạy bằng name, UID và operation; giữ đủ log khi điều tra; đồng thời tránh việc chạy lại hoặc cleanup tạo ra tác dụng ngoài ý định. Bài này dùng các Job chỉ ghi log trong namespace thử nghiệm để quan sát.

## 1. Ba danh tính cần theo dõi

Một hook có ít nhất ba ngữ cảnh:

| Ngữ cảnh | Ví dụ |
| --- | --- |
| Khai báo trong nguồn | File YAML mô tả Job kiểm tra trước triển khai |
| Object Kubernetes | Namespace/name và UID của Job sống |
| Lần chạy Argo CD | Operation, revision, phase và thời điểm bắt đầu |

Cùng một khai báo có thể tạo nhiều object qua các operation. Cùng một name có thể được dùng lại sau khi object cũ đã bị xóa. Vì vậy, “Job tên migration vẫn còn” chưa cho biết đó là Job của lần nào.

Kubernetes cấp UID riêng cho một lần tồn tại của object. Xóa Job rồi tạo lại cùng tên sẽ có một UID khác. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/)

Khi đọc bằng chứng, giữ cả operation và UID. Revision nguồn giống nhau cũng không chứng minh chỉ có một lần chạy; người vận hành có thể sync lại cùng revision.

## 2. Hook có metadata.name cố định

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: check-before-release
  namespace: hook-lifecycle-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo fixed-name-hook
~~~

Khai báo hướng tới cùng danh tính namespace/name. Nó không tự tạo một dãy Job mới chỉ vì bạn đổi command hoặc chạy sync lần nữa. Vòng đời lần sau phụ thuộc chính sách xóa trước tạo, kết quả lần trước và đường xử lý hook.

Tên cố định có ưu điểm dễ tra cứu:

~~~shell
kubectl -n hook-lifecycle-lab get job check-before-release -o yaml
kubectl -n hook-lifecycle-lab logs job/check-before-release
~~~

Nhược điểm là object cũ cùng tên có thể cần được xử lý trước lần mới. Kubernetes Job cũng có các ràng buộc cập nhật, nên apply một Pod template mới vào Job cũ không phải cách chạy lại đáng tin cậy.

Tên cố định cần duy nhất trong namespace cho loại resource tương ứng. Hai Application cùng tạo Job cố định một tên trong cùng namespace có thể tranh chấp; namespace và quy ước tên cần phản ánh phạm vi quản lý.

## 3. Hook dùng metadata.generateName

Ví dụ thay phần metadata:

~~~yaml
metadata:
  generateName: check-before-release-
  namespace: hook-lifecycle-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
~~~

Prefix giúp tạo tên cho object gắn với lần thực hiện, thay vì giữ một name cố định trong nguồn.

Cần phân biệt semantics API Kubernetes với cách Argo CD chuẩn bị hook. Kubernetes có khả năng sinh tên từ generateName khi create request không có name. Tuy nhiên, sync engine Argo CD hiện có thể tự xây metadata.name từ generateName và ngữ cảnh operation trước khi gửi resource.

Vì thế, không hứa suffix của hook luôn là chuỗi ngẫu nhiên do API server cấp, cũng không viết script phụ thuộc một mẫu suffix nội bộ cố định. Đọc tên thực từ kết quả operation hoặc danh sách resource. [Cách sync engine tạo tên hook](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

Chọn một trong hai cách name hoặc generateName. Đặt cả hai không phải cách yêu cầu “name cố định nhưng mỗi lần thêm suffix”; trong đường xử lý hiện tại, name đã có sẽ được dùng.

GenerateName cũng không có nghĩa mỗi lần refresh hoặc mỗi sự kiện Git tạo ngay Job. Hook chỉ được xử lý khi một operation và phase phù hợp thực sự đi tới nó.

## 4. So sánh hai cách đặt tên

| Tiêu chí | name cố định | generateName |
| --- | --- | --- |
| Tra cứu một object hiện tại | Dễ theo tên biết trước | Cần tên thực hoặc selector |
| Phân biệt nhiều object lịch sử | Dựa thêm UID/bằng chứng đã lưu | Có thể cùng tồn tại nhiều tên |
| Xử lý va chạm lần trước | Cần policy/lifecycle phù hợp | Giảm việc dùng lại cùng tên giữa các operation |
| Kiểm soát tồn đọng | Có thể giữ một object tới lần sau | Cần cleanup rõ để tránh nhiều object cũ |
| Tích hợp script | Không coi cùng tên là cùng lần chạy | Không tự dựng suffix thay controller |
| Tác vụ ngoài | Vẫn cần idempotency | Vẫn cần idempotency |

Dùng prefix ngắn, hợp lệ và phân biệt từng hook khai báo. Hai hook khác nhau dùng cùng prefix, phase và ngữ cảnh operation có thể không tạo được danh tính độc lập như bạn kỳ vọng.

Không dùng generateName như một khóa nghiệp vụ duy nhất bảo đảm exactly-once. Nó hỗ trợ danh tính object, không giải quyết việc một request bên ngoài đã được thực hiện nhưng response bị mất.

## 5. Ba hook deletion policy chính

Cấu hình bằng annotation:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
~~~

Các policy:

| Giá trị | Vai trò cần hiểu |
| --- | --- |
| BeforeHookCreation | Xử lý object hook hiện có trước khi tạo lần cần chạy mới |
| HookSucceeded | Cleanup theo nhánh kết quả thành công mà cơ chế hook/sync xử lý |
| HookFailed | Cleanup theo nhánh kết quả thất bại mà cơ chế hook/sync xử lý |

Có thể ghép bằng dấu phẩy:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
~~~

Đừng coi HookSucceeded là lời hứa mọi hook object lập tức biến mất ngay lúc Pod thoát 0. Trong pipeline nhiều phase, thời điểm cleanup có liên hệ với tiến độ và kết quả sync; một hook PreSync đã hoàn tất có thể còn hiện trong các bước sau.

Với Job đơn giản, kết quả hook và operation thường dễ đối chiếu. Với resource thụ động như ConfigMap hoặc ServiceAccount làm hook, không có cùng mô hình completion như Job. [Hook lifecycle and cleanup](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/#hook-lifecycle-and-cleanup)

## 6. Mặc định không phải là không cleanup

Theo cơ chế hiện tại, khi không có deletion policy được nhận diện, Argo CD dùng `BeforeHookCreation`. Vì vậy, việc bỏ annotation không tự đồng nghĩa “giữ tất cả lần chạy mãi mãi”.

Ví dụ:

~~~yaml
metadata:
  name: check-before-release
  annotations:
    argocd.argoproj.io/hook: PreSync
~~~

Khi lần operation mới xử lý hook cùng tên, cơ chế mặc định có thể xóa object trước rồi tạo lần mới. Log hoặc trạng thái cũ có thể mất vào lúc đó.

Ngược lại, khi đã khai báo một policy hợp lệ như `HookSucceeded`, không mặc định rằng BeforeHookCreation vẫn được cộng vào. Muốn cả hai, ghi rõ cả hai.

Mã đọc policy bổ sung BeforeHookCreation khi danh sách policy nhận diện được rỗng. [Xử lý mặc định hook delete policy](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/hook/delete_policy.go)

Một lỗi gõ tên policy có thể khiến cấu hình không diễn đạt điều bạn muốn; không dùng chuỗi chưa xác minh như cách tạo “policy không xóa”. Đọc policy đúng chữ hoa/thường và kiểm thử theo phiên bản.

## 7. BeforeHookCreation không phải cơ chế dọn theo prefix

Với tên cố định, BeforeHookCreation hướng tới object cùng danh tính mà operation cần xử lý. Đây là cách dễ hiểu cho việc chạy lại một Job có tên ổn định.

Với generateName, object của operation mới có thể mang một tên khác. BeforeHookCreation không có nghĩa “tìm và xóa mọi Job có prefix này”. Các hook cũ có tên khác vẫn có thể còn lại.

Ví dụ:

~~~text
check-<lan-A>: còn từ operation A
check-<lan-B>: còn từ operation B
Operation C cần check-<lan-C>
~~~

BeforeHookCreation của C không nên được xem như một luật quét A và B theo prefix. Muốn hạn chế lịch sử, chọn policy cleanup phù hợp và cơ chế lưu log; khi cần dọn tồn đọng, xác định đúng object lịch sử.

Cũng không coi BeforeHookCreation là distributed lock ngăn mọi thao tác đồng thời. Nó không thay thế cơ chế khóa hoặc idempotency ở tác vụ bên ngoài, nhất là khi nhiều Application có thể chạy công việc tương tự.

## 8. Chọn policy theo mục tiêu quan sát

Một số cấu hình thường gặp:

| Cấu hình | Mục tiêu | Điều đánh đổi |
| --- | --- | --- |
| Named + BeforeHookCreation | Giữ object tới lần chạy kế tiếp | Lần sau có thể mất log cũ |
| Named + BeforeHookCreation,HookSucceeded | Dọn ca thành công; ca lỗi có thể giữ để đọc trước lần sau | Cần lấy log lỗi trước khi chạy lại |
| Generated + HookSucceeded | Dọn khi nhánh thành công được xử lý | Ca lỗi có thể tích lũy |
| Generated + HookFailed | Giữ ca thành công để quan sát trong thiết kế phù hợp | Cần dọn lịch sử thành công |
| HookSucceeded,HookFailed | Dọn cả các nhánh kết quả tương ứng | Cần log/bằng chứng ngoài object |

Bảng mô tả ý định vận hành, không thay thế kiểm tra pipeline cụ thể. Nếu một PreSync hook hoàn tất nhưng phase sau thất bại, kết quả tổng và thời điểm cleanup cần được đọc theo cơ chế của phiên bản.

Đừng chọn xóa cả thành công lẫn thất bại rồi chỉ dựa vào `kubectl logs job/...` sau khi operation đã xong. Nếu object đã được cleanup, nguồn log cục bộ ấy có thể không còn.

Policy xóa là một phần của chính sách bằng chứng: dọn lúc nào phải đi cùng biết dữ liệu cần điều tra được lưu ở đâu.

## 9. Xóa hook không hoàn tác tác vụ

Hook Job có thể làm nhiều việc:

~~~text
Đọc đầu vào
   |
   v
Gửi request tới database/dịch vụ
   |
   v
Nhận kết quả và thoát
   |
   v
Argo CD cleanup Job
~~~

Cleanup Job không tự rollback request đã commit, hủy mọi workflow từ xa hoặc xóa dữ liệu đã tạo. Nếu Job được chạy lại bằng BeforeHookCreation, tác dụng ngoài có thể lặp.

Cần thiết kế tác vụ với trạng thái và tiêu chí rõ:

- Có thể chạy lại sau một lần thành công không?
- Nếu lần trước chỉ hoàn tất một phần thì xử lý thế nào?
- Có khóa/idempotency key hoặc bảng phiên bản migration không?
- Timeout của Job có liên hệ gì với timeout tác vụ ngoài?
- Mã thoát 0 có chứng minh công việc đạt điều kiện không?

Không dùng name hoặc UID Job làm thay cho toàn bộ hợp đồng nghiệp vụ. UID xác định object Kubernetes; nó không tự xác nhận một giao dịch bên ngoài chưa từng xảy ra.

## 10. TTL-after-finished là cơ chế khác

Kubernetes có `spec.ttlSecondsAfterFinished` để dọn Job đã hoàn tất. Bộ đếm TTL bắt đầu theo condition Complete hoặc Failed; controller TTL có thể xóa Job cùng đối tượng phụ thuộc theo vòng đời Kubernetes. [Automatic Cleanup for Finished Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/)

Đối với hook Argo CD, không nên tự ghép TTL ngắn vào bài lab như cách thay thế hook-delete-policy. Argo CD cần đọc status Job để xác định kết quả phase. Nếu Job bị cơ chế khác xóa trước khi controller quan sát được kết quả, operation có thể bị ảnh hưởng.

Tài liệu Argo CD khuyến nghị dùng hook deletion policy cho cleanup hook Job thay vì TTL. Nếu môi trường có admission tự thêm TTL, phải kiểm tra cấu hình ấy khi điều tra hook mất sớm.

Tương tự, một cron/script quét Job hoàn tất ở namespace cũng có thể cạnh tranh với việc Argo CD quan sát. Ghi rõ thành phần nào sở hữu cleanup; không để ba cơ chế cùng xóa mà không biết cơ chế nào đã tác động.

## 11. Finalizer và trạng thái đang xóa

Argo CD có thể thêm finalizer liên quan hook để phối hợp việc quan sát/kết thúc. Sau yêu cầu xóa, object có thể còn một thời gian với deletionTimestamp và finalizers.

Không đồng nhất:

| Quan sát | Điều đã biết |
| --- | --- |
| Có deletionTimestamp | Đã có yêu cầu xóa |
| Object vẫn đọc được | Việc xóa chưa hoàn tất |
| Không còn Job | Job không còn tại API được đọc |
| Pod vẫn có thể xuất hiện | Cần đọc owner và tiến độ cleanup riêng |
| Operation Terminating | Argo CD đang xử lý yêu cầu chấm dứt tương ứng |

Kubernetes finalizer điều phối công việc trước khi object được xóa hẳn. Không bỏ sạch finalizers như bước mặc định khi BeforeHookCreation chờ lâu. [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)

Đọc resource result, controller log và quyền get/update/delete khi cần. Một Job có finalizer của thành phần khác có thể cần controller đó hoàn thành trách nhiệm riêng.

## 12. Chuẩn bị bài lab vòng đời hook

Sử dụng:

~~~text
Application: hook-lifecycle-lab
Namespace chứa Application: argocd
Namespace workload: hook-lifecycle-lab
Nguồn: repository/path riêng
Sync: thủ công, toàn Application
~~~

Tạo namespace qua quy trình lab trước khi chạy PreSync. Không để hook phụ thuộc một Secret/ConfigMap chưa được tạo ở Sync phase.

Trong path ứng dụng, giữ một ConfigMap thường làm dấu mốc:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-anchor
  namespace: hook-lifecycle-lab
data:
  purpose: hook-lifecycle
~~~

Thêm một hook của ca đang thử. Khi chuyển ca, lưu bằng chứng và kiểm kê hook cũ; không giả định bỏ file hook khỏi Git tự dọn mọi object lịch sử.

Không bật auto-sync, retry tùy chỉnh, Force/Replace hay TTL. Image `busybox:1.36.1` phải tải được và phù hợp policy cluster. Tác vụ chỉ ghi log, không gọi hệ thống ngoài.

Các lệnh sync là thao tác thật trong lab. Kiểm tra Application, destination, manifest và revision trước mỗi lượt.

## 13. Ca A: tên cố định với mặc định BeforeHookCreation

Hook ban đầu:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: fixed-check
  namespace: hook-lifecycle-lab
  labels:
    lab.example.com/case: fixed
  annotations:
    argocd.argoproj.io/hook: PreSync
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    metadata:
      labels:
        lab.example.com/case: fixed
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo fixed-run-A; sleep 5; echo fixed-complete-A
~~~

Không khai báo hook-delete-policy để quan sát mặc định. Commit/push baseline, xem manifest rồi sync toàn Application:

~~~shell
argocd app manifests hook-lifecycle-lab --app-namespace argocd
argocd app sync hook-lifecycle-lab --app-namespace argocd --prune=false --dry-run=false
kubectl -n hook-lifecycle-lab get job fixed-check -o yaml
kubectl -n hook-lifecycle-lab logs job/fixed-check
~~~

Ghi UID và creationTimestamp:

~~~powershell
$fixedUidA = kubectl -n hook-lifecycle-lab get job fixed-check -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Khong doc duoc UID fixed-check'
}
Write-Output "UID lan A: $fixedUidA"
~~~

Kết quả cần đọc là Job của operation A đã hoàn tất và vẫn có thể tra cứu sau operation theo policy đang thử. Đối chiếu phase, revision và log thay vì chỉ thấy một Job Complete.

## 14. Chạy lại tên cố định và kiểm tra UID

Đổi command trong nguồn thành các marker B:

~~~yaml
command:
  - sh
  - -c
  - echo fixed-run-B; sleep 5; echo fixed-complete-B
~~~

Commit/push, ghi revision B và sync toàn Application. Sau đó:

~~~powershell
$fixedUidB = kubectl -n hook-lifecycle-lab get job fixed-check -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Khong doc duoc UID fixed-check sau lan B'
}

Write-Output "UID lan A: $fixedUidA"
Write-Output "UID lan B: $fixedUidB"
if ($fixedUidA -eq $fixedUidB) {
    throw 'Chua co bang chung object hook duoc tao moi'
}
~~~

Đọc log B và operationState. Kỳ vọng cùng name nhưng UID khác khi mặc định BeforeHookCreation được thực hiện để chạy hook mới.

Lưu log A trước khi sync B. Nếu chỉ đọc `logs job/fixed-check` sau B, bạn thường đang đọc object B, không phải kho lịch sử tự động của A.

Ca này cũng cho thấy việc thay command không phải phép cập nhật thông thường vào Job cũ. Hook lifecycle đã xử lý object cũ để có lần chạy mới.

## 15. Ca B: dọn thành công, giữ ca lỗi để đọc

Trên hook fixed-check, thêm policy rõ ràng:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
~~~

Giữ một lệnh thành công có thời gian đủ quan sát:

~~~yaml
command:
  - sh
  - -c
  - echo success-cleanup-demo; sleep 10; echo success-cleanup-complete
~~~

Commit/push và sync. Trong lúc Job chạy, có thể đọc log; sau operation thành công, quan sát việc cleanup theo policy. Nếu Job đã NotFound, xem operation result và nguồn log đã lưu thay vì kết luận nó chưa từng chạy.

Sau đó tạo một revision lỗi có chủ đích:

~~~yaml
command:
  - sh
  - -c
  - echo expected-lab-failure; exit 1
~~~

Sync và đọc:

~~~shell
argocd app get hook-lifecycle-lab --app-namespace argocd --show-operation -o yaml
kubectl -n hook-lifecycle-lab get job fixed-check -o yaml
kubectl -n hook-lifecycle-lab logs job/fixed-check
~~~

Với ca PreSync đơn giản này, kỳ vọng lỗi được giữ để điều tra khi chỉ có BeforeHookCreation và HookSucceeded. Trước khi chạy lại, lưu log/status; lần sau BeforeHookCreation có thể xóa object lỗi đang giữ.

## 16. Ca C: cleanup cả nhánh thất bại

Đổi policy:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded,HookFailed
~~~

Giữ lệnh lỗi lab, commit/push và sync. Phần BeforeHookCreation xử lý object cũ theo cơ chế trước tạo; HookFailed cho phép cleanup theo nhánh thất bại tương ứng.

Kết quả cần quan sát:

| Dữ liệu | Kỳ vọng cần kiểm chứng |
| --- | --- |
| Operation | Thất bại vì hook, không biến thành thành công nhờ cleanup |
| Hook resource result | Có tên, phase và message phù hợp |
| Job sau cleanup | Có thể đã bị xóa |
| Log | Cần được lấy trước hoặc lưu tại hệ thống log ngoài |
| Resource phần Sync | Không suy ra vừa được triển khai nếu PreSync thất bại |

Cleanup thành công không làm lỗi công việc biến mất. Một PreSync exit 1 vẫn là lỗi của lần triển khai ngay cả khi Job đã được dọn.

Nếu pipeline cần bằng chứng đầy đủ của ca thất bại sau nhiều ngày, chọn cơ chế log/artefact đủ thời gian lưu. Chỉ hook-delete-policy không cung cấp kho audit lâu dài.

## 17. Ca D: generateName và các object lịch sử

Sau khi ghi nhận ca fixed-check, thay hook nguồn bằng một khai báo generateName cho ca riêng:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  generateName: generated-check-
  namespace: hook-lifecycle-lab
  labels:
    lab.example.com/case: generated
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: HookFailed
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    metadata:
      labels:
        lab.example.com/case: generated
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo generated-success; sleep 5; echo generated-complete
~~~

Policy HookFailed được dùng để ca thành công có thể còn lại cho quan sát trong pipeline lab này. Không xem nó là cấu hình giữ lịch sử không giới hạn nên dùng mặc định.

Thực hiện hai operation thành công riêng biệt, đợi operation trước kết thúc và ghi mốc thời gian trước khi gửi operation sau. Không cần bịa suffix; đọc tên thực:

~~~shell
kubectl -n hook-lifecycle-lab get jobs -l lab.example.com/case=generated
argocd app get hook-lifecycle-lab --app-namespace argocd --show-operation -o yaml
~~~

Đối chiếu name, UID, creationTimestamp và phase/revision của mỗi lượt. Với generateName, kỳ vọng các operation riêng có thể để lại các object mang tên khác nhau.

Nếu không thấy lượt mới, kiểm tra sync có thực sự chạy hook, có chọn selective sync hoặc chỉ xem refresh không. Không kết luận generateName có lỗi chỉ vì chưa có operation đi tới PreSync.

## 18. GenerateName không tự giải quyết tồn đọng

Sau ca D, có thể đổi policy của khai báo generateName sang HookSucceeded và chạy một operation thành công mới trong lab.

Quan sát cần phân biệt:

- Object của lần mới có thể được cleanup theo policy mới.
- Các Job cũ còn từ những operation trước có thể vẫn tồn tại.
- Policy trên khai báo mới không phải một lệnh quét mọi object cũ theo label/prefix.

Lập bảng lịch sử:

| Name thực | UID | Operation/revision | Kết quả | Policy lúc tạo | Còn tồn tại? |
| --- | --- | --- | --- | --- | --- |
| Lượt D1 | Ghi thực tế | Ghi thực tế | Thành công | HookFailed | Quan sát |
| Lượt D2 | Ghi thực tế | Ghi thực tế | Thành công | HookFailed | Quan sát |
| Lượt mới | Ghi thực tế | Ghi thực tế | Thành công | HookSucceeded | Quan sát |

Bảng giúp giải thích vì sao “đã đổi policy” chưa làm mọi lịch sử biến mất.

Với nhiều Application chia sẻ namespace, label chỉ dùng để tìm kiếm và lọc sơ bộ. Trước khi dọn, kiểm tra tên, annotation tracking, UID và trạng thái object đích; không xóa hàng loạt mọi Job có cùng một label chung.

## 19. Lấy log từ hook có tên được sinh

Cách đáng tin cậy là lấy tên từ operation/resource result rồi đọc đúng object:

~~~shell
kubectl -n hook-lifecycle-lab logs job/ACTUAL_GENERATED_JOB_NAME
~~~

Thay placeholder bằng tên thật, không dùng nguyên chuỗi.

Nếu dùng selector, liệt kê trước và chọn đối tượng đúng lượt:

~~~shell
kubectl -n hook-lifecycle-lab get jobs -l lab.example.com/case=generated -o yaml
~~~

Không mặc định “Job mới nhất theo tên sắp xếp” luôn là operation cần điều tra. Tên có thể chứa dữ liệu nội bộ khác nhau theo phiên bản; creationTimestamp, UID và operation đáng tin cậy hơn một biểu thức cắt suffix tự viết.

Với Job có nhiều Pod/lần thử, `logs job/...` có thể chưa bao quát mọi lần thực thi. Xem danh sách Pod và ownerReferences để biết cần log nào. Trong lab backoffLimit=0 giúp đơn giản hóa, còn môi trường thật phải tính cả retry ở cấp Job lẫn Argo CD.

Khi object đã bị cleanup, nguồn log tập trung hoặc artefact đã lưu là nơi cần đọc. Không có một lệnh lấy lại toàn bộ log đã xóa chỉ từ prefix.

## 20. Chạy lại, retry và dừng operation

Một lần hook chạy lại có thể xuất phát từ operation mới, retry theo cơ chế cụ thể hoặc người dùng gửi sync thủ công. Không suy ra số Job bằng số commit.

Các điều cần kiểm tra:

| Tình huống | Câu hỏi |
| --- | --- |
| Sync lại cùng revision | Hook có được đưa vào xử lý và có policy tạo lại không |
| Retry operation | Tên/task/result được phiên bản đó tiếp tục thế nào |
| BeforeHookCreation đang chờ | Object cũ đã xóa hẳn chưa, finalizer/quyền nào chặn |
| Terminate operation | Hook có bị cleanup, tác vụ ngoài còn gì |
| Selective sync | Hook có được chạy trong loại operation ấy không |

Selective sync không chạy hook theo tài liệu, nên không dùng nó như cách kiểm thử cùng lifecycle của sync toàn Application. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

Terminate có luồng xử lý hook riêng và không chỉ là một kết quả thông thường rồi áp policy như mọi ca thành công/thất bại. Sau khi dừng, đọc resource thực cùng tác vụ bên ngoài. Đừng hứa rằng đổi HookFailed sẽ là cách hủy một migration đang chạy ở database.

Không lặp sync liên tục trước khi lưu bằng chứng; named hook có thể xóa object cũ ngay khi lượt sau xử lý bước tạo.

## 21. Policy trên object được render từ Helm

Nếu chart có Helm hook annotations được Argo CD ánh xạ, lifecycle cuối cùng vẫn phải được hiểu theo phase và kết quả sync của Argo CD. Không mang nguyên giả định “Helm release event” sang cách Argo CD dùng manifest.

Trước khi chọn cleanup, đọc manifest cuối:

~~~shell
argocd app manifests hook-lifecycle-lab --app-namespace argocd
~~~

Kiểm tra:

- Có annotation hook kiểu Argo CD, Helm hay cả hai không?
- Name/generateName sau render là gì?
- Delete policy nào đang được nhận diện?
- Chart đã có TTL, finalizer hoặc cleanup khác không?
- Lần sync này có thể chạy tác vụ bao nhiêu lần?

Không thêm một hook-delete-policy vào values mà không biết chart có truyền nó tới metadata Job hay không. Bằng chứng là object render, không phải tên biến trong values.

Nếu cần sửa chart, dùng cơ chế được chart hỗ trợ hoặc patch có target rõ. Tránh common annotation khiến nhiều Job không liên quan nhận cùng policy.

## 22. Dọn bài lab đúng phạm vi

Trước khi cleanup, lưu bảng kết quả và log cần thiết. Kiểm tra không còn operation đang chạy.

Đưa nguồn về trạng thái cuối mong muốn: giữ anchor và các hook muốn giữ cho bài sau, hoặc bỏ hook thử nghiệm theo kế hoạch. Việc bỏ nguồn không được xem như bảo đảm mọi generated Job cũ đã được dọn.

Với các Job lịch sử đã hoàn tất, liệt kê và xác nhận từng tên thực trước khi xóa trong namespace lab. Ví dụ chỉ minh họa một object đã được chọn:

~~~shell
kubectl -n hook-lifecycle-lab delete job ACTUAL_COMPLETED_LAB_JOB_NAME
~~~

Không chạy với tên chưa thay, không dùng wildcard suy từ prefix và không xóa namespace để thay bước xác minh vòng đời.

Nếu object còn Terminating, đọc finalizer và controller chịu trách nhiệm. Giữ điều tra ở phạm vi resource cụ thể; không xóa finalizers hàng loạt để làm danh sách trống.

Trạng thái sau cùng cần được ghi rõ: object nào đã dọn, log ở đâu và khai báo nguồn còn những hook nào.

## 23. Chẩn đoán các trường hợp bất ngờ

| Hiện tượng | Kiểm tra tiếp |
| --- | --- |
| Named hook không có UID mới | Operation có chạy hook, policy nào nhận diện được, object cũ còn không |
| Job biến mất trước khi đọc log | HookSucceeded/HookFailed, TTL hoặc cleanup bên ngoài |
| Không khai báo policy mà Job cũ bị thay | Mặc định BeforeHookCreation |
| Chỉ khai báo HookSucceeded nhưng ca lỗi còn chặn lần sau | BeforeHookCreation không tự được cộng khi đã có policy hợp lệ |
| GenerateName vẫn tích lũy Job | Policy giữ lịch sử và không có cơ chế quét prefix |
| Hai hook tranh tên | Name/prefix, namespace và ngữ cảnh tạo |
| Successful PreSync còn tồn tại giữa operation | Thời điểm cleanup theo phase/result, chưa phải lỗi ngay |
| Job NotFound nhưng operation chưa rõ | Resource result, finalizer, TTL và log controller |
| Log cùng tên nhưng nội dung không đúng lượt | UID, timestamp, operation và retry của Pod/Job |
| Cleanup xong nhưng dữ liệu vẫn đổi | Tác dụng ngoài không được rollback bởi việc xóa Job |

Đọc trạng thái thật trước khi chọn một policy khác. Một thay đổi chỉ làm mất object lỗi có thể làm mất cả bằng chứng mà chưa sửa nguyên nhân công việc thất bại.

Bài hoàn thành khi có thể giải thích tên nào được dùng, object nào là lần chạy hiện tại, khi nào nó bị dọn và dữ liệu nào cần giữ trước cleanup. Sự nhất quán giữa tên, policy và bằng chứng giúp hook có vòng đời dễ vận hành thay vì chỉ là một Job xuất hiện rồi biến mất.
