# Phối hợp phase, wave, loại tài nguyên và health trong thứ tự áp dụng

Một lần sync thường bao gồm nhiều loại resource: cấu hình, quyền truy cập, Job chuẩn bị, workload và bước kiểm tra sau triển khai. Argo CD cần một thứ tự để gửi các thao tác ấy và một cách biết bước trước đã đủ điều kiện để chuyển tiếp.

Phase xác định giai đoạn, wave chia nhỏ thứ tự trong giai đoạn, kind và name giúp sắp các task còn lại, còn health hoặc trạng thái hoàn tất cung cấp tín hiệu chờ. Nếu chỉ đặt số wave mà không thiết kế tín hiệu hoàn tất, quy trình có thể chạy quá sớm hoặc chờ vô hạn. Bài này kết hợp các yếu tố đó thành kế hoạch có thể quan sát.

## 1. Tách thứ tự áp dụng khỏi hoàn thành công việc

Có hai câu hỏi khác nhau:

| Câu hỏi | Ví dụ |
| --- | --- |
| Resource nào được đưa vào xử lý trước? | ConfigMap trước Job sử dụng nó |
| Khi nào công việc được xem là đạt điều kiện? | Job hoàn tất, Deployment đạt trạng thái sẵn sàng phù hợp |

API chấp nhận một Deployment chưa có nghĩa Pod đã tải image và Ready. Tạo một custom resource chưa có nghĩa operator đã cấp xong tài nguyên ngoài. Tạo một Service cũng chưa chứng minh ứng dụng phía sau trả đúng kết quả.

Có thể hình dung:

~~~text
Sắp task cần thực hiện
        |
        v
Gửi thao tác tới Kubernetes API
        |
        v
Controller Kubernetes/operator xử lý
        |
        v
Argo CD quan sát status/health hoặc hoàn tất hook
        |
        v
Quyết định chuyển bước theo kế hoạch
~~~

Số wave hỗ trợ thứ tự, còn dữ liệu status và phép health assessment xác định Argo CD có đủ tín hiệu để chờ hay không.

## 2. Thứ tự cơ sở: phase, wave, kind, name

Thứ tự cơ sở được mô tả theo bốn lớp:

1. Phase.
2. Wave trong phase.
3. Thứ tự kind được công cụ quy định.
4. Tên resource khi các lớp trước cùng mức.

Ví dụ:

| Resource | Phase | Wave |
| --- | --- | ---: |
| Job kiểm tra trước | PreSync | 10 |
| ConfigMap | Sync | -2 |
| Job chuẩn bị | Sync | -1 |
| Deployment | Sync | 0 |
| Job kiểm tra sau | PostSync | -10 |

PreSync wave 10 vẫn đứng trước Sync wave -2. PostSync wave -10 vẫn thuộc giai đoạn sau Sync, không nhảy lên trước chỉ vì số nhỏ hơn.

Không đọc wave như một trục số duy nhất xuyên qua mọi phase. Trước hết xếp theo phase, rồi mới so sánh wave trong phase.

Mã sắp task thể hiện thứ tự cơ sở và một số điều chỉnh phụ thuộc đặc biệt. Tài liệu vận hành cần được đối chiếu với phiên bản đang dùng khi điều tra trường hợp cụ thể. [Thứ tự sync task](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_tasks.go)

## 3. Phase xác định mục đích giai đoạn

Các phase thường gặp trong một lần sync:

| Phase/loại hook | Vai trò |
| --- | --- |
| PreSync | Kiểm tra hoặc chuẩn bị trước phần sync chính |
| Sync | Áp dụng resource thông thường và Sync hook |
| PostSync | Công việc sau khi các điều kiện triển khai trước đó đạt theo cơ chế sync |
| SyncFail | Công việc xử lý khi sync thất bại |
| Skip | Đánh dấu resource không được apply theo cơ chế đó |

Ví dụ annotation:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
~~~

Resource thông thường không có hook annotation tham gia phần Sync. Hook có thể là nhiều loại resource, nhưng Job thường phù hợp khi cần thể hiện một tác vụ có kết quả hoàn tất.

Không đặt mọi thứ thành hook để tạo thứ tự. ConfigMap và Deployment thông thường vẫn có thể được xếp wave; hook nên biểu thị vai trò trong vòng đời operation.

Nếu PreSync kiểm tra thất bại, phần sync chính không được tiếp tục như một lượt thành công. Nếu PostSync thất bại, các resource trước đó có thể đã được triển khai; trạng thái operation thất bại không tự rollback chúng. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

Các hook cho xóa Application thuộc vòng đời khác; không dùng chúng thay cho việc sắp thứ tự áp dụng trong bài này.

## 4. Wave chia nhỏ một phase

Annotation:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-2"
~~~

Wave là số nguyên được biểu diễn bằng chuỗi annotation. Khi không khai báo, wave mặc định là 0. Có thể dùng số âm cho những bước cần trước wave 0 trong cùng phase.

Một cách chia dễ đọc:

~~~text
Sync wave -2: cấu hình và điều kiện đầu vào
Sync wave -1: tác vụ chuẩn bị cần hoàn tất
Sync wave  0: workload chính
Sync wave  1: thành phần phụ thuộc sau, nếu có lý do
~~~

Không cần mỗi resource một wave. Quá nhiều mức làm kế hoạch dài và dễ tạo phụ thuộc vòng. Các resource cùng bước độc lập có thể nằm cùng wave.

Không dùng tên file `00-config.yaml` hoặc thứ tự document trong YAML để thay cho wave. Argo CD xây dựng task từ manifest rồi sắp theo cơ chế của nó; tên file không phải hợp đồng đồng bộ.

Wave cũng không phải một lịch chạy định kỳ. Một Job ở wave -1 không tự được chạy mỗi phút; nó vẫn thuộc một operation và cơ chế vòng đời resource/hook.

## 5. Kind và name là mức sắp sau phase/wave

Trong cùng phase và wave, sync engine có thứ tự kind xác định. Những loại như Namespace, cấu hình, quyền và workload được xử lý theo danh sách của phiên bản, rồi name giúp phân biệt các task cùng mức.

Điều này không có nghĩa bảng chữ cái của kind quyết định tất cả. Cũng không nên đổi tên resource thành `aaa-...` để mô hình hóa một quan hệ phụ thuộc quan trọng.

Ví dụ, nếu Job phải hoàn tất trước Deployment, đặt chúng ở hai wave với tín hiệu hoàn tất rõ. Đặt tên Job là `aaa-prepare` không làm nó trở thành một rào chờ đáng tin cậy khi hai resource vẫn ở cùng mức xử lý.

Cùng wave có thể có nhiều thao tác được xử lý gần nhau hoặc song song theo nhóm. Không xem danh sách sắp xếp như lời hứa:

~~~text
Tạo resource A -> chờ A Healthy -> tạo resource B -> chờ B Healthy
~~~

cho mọi cặp cùng wave.

Nếu cần một bước chờ giữa A và B, thể hiện bằng giai đoạn/wave và tín hiệu status phù hợp. Kind/name hỗ trợ thứ tự cơ sở, không thay thế mô hình phụ thuộc của ứng dụng.

## 6. Có điều chỉnh đặc biệt nhưng không phải dependency graph tổng quát

Sync engine có một số xử lý cho quan hệ Kubernetes quan trọng, chẳng hạn Namespace trước resource tham chiếu namespace và CRD trước custom resource tương ứng. Điều này có thể điều chỉnh vị trí task so với thứ tự cơ sở.

Không suy ra Argo CD tự phân tích mọi tham chiếu như:

- Job cần một Secret theo biến môi trường.
- Ứng dụng cần database hoàn tất migration.
- Một custom resource cần operator đạt Ready.
- Deployment cần ConfigMap chứa dữ liệu tương thích.
- Một PostSync task cần dịch vụ ngoài đã nhận cấu hình.

Những quan hệ đó cần được thiết kế và kiểm chứng riêng. Đừng cố tình đặt Namespace/CRD ở vị trí mâu thuẫn rồi dựa vào một điều chỉnh nội bộ như cơ chế điều phối phổ quát.

Đối với bài lab, namespace được tạo trước để tập trung vào phase, wave và health. Với môi trường thật, bootstrap Namespace, CRD và operator cần có kế hoạch rõ ràng, nhất là khi readiness của API/controller đến sau việc tạo resource.

Không có một dependency graph tổng quát tự được xây chỉ từ tên, label hoặc trường reference trong mọi manifest.

## 7. Health làm điều kiện chuyển tiếp có ý nghĩa

Sau khi gửi thao tác, Argo CD quan sát trạng thái resource và kết quả hook để tiến qua kế hoạch. Một resource còn Progressing ở bước trước có thể giữ bước sau chưa được thực hiện.

Ví dụ:

~~~text
Sync -2: ConfigMap đã được tạo
          |
          v
Sync -1: Job đang chạy -> chưa chuyển workload
          |
          v
Sync 0: Deployment đã apply nhưng chưa Ready
          |
          v
PostSync: chờ điều kiện trước đạt rồi mới chạy
~~~

Cần đọc health ở đúng tầng. Health của resource không tự kế thừa đệ quy từ mọi resource con. Controller của resource phải công bố tín hiệu cần thiết trong status để phép đánh giá của Argo CD dùng được.

Một custom resource không có health check phù hợp có thể không tạo được rào chờ mà nhóm đang kỳ vọng. Nếu muốn chờ operator hoàn thành công việc, cần hợp đồng status cùng health assessment tương ứng, không chỉ đặt CR ở wave thấp. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Ngược lại, health check luôn trả Healthy có thể làm bước sau chạy dù công việc thực chưa hoàn tất. Thiết kế chờ phụ thuộc vào chất lượng tín hiệu, không chỉ cấu trúc annotation.

## 8. Operation Succeeded không thay thế kiểm tra health sau cùng

Không nên rút gọn mọi trường hợp thành “sync luôn chờ tất cả resource Healthy trước khi Succeeded”.

Một số nhánh xử lý, chẳng hạn wave cuối chỉ còn resource thông thường và không còn task cần chuyển tiếp, có thể hoàn tất operation khi việc apply thành công. Workload vẫn có thể tiếp tục khởi động hoặc lỗi sau đó.

Khi có PostSync hook, việc chuyển tới phase đó có các điều kiện về hoàn tất phần Sync và sức khỏe tương ứng. Bài lab sử dụng PostSync để quan sát điều kiện chuyển tiếp ấy. Tuy nhiên, sau operation vẫn cần đọc sync/health riêng và kiểm thử ứng dụng khi mục tiêu đòi hỏi.

Nếu quy trình cần chờ trạng thái tổng thể, có thể dùng:

~~~shell
argocd app wait phase-wave-lab --sync --health --operation --timeout 300
~~~

Wait không tự chứng minh đúng revision hoặc kết quả nghiệp vụ. Đối chiếu operationState và trạng thái resource sau đó.

Nhánh hoàn tất wave trong mã sync engine giúp giải thích vì sao phase operation và health không phải một thông tin duy nhất. [Xử lý tiến độ phase/wave](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

## 9. Phân biệt delay giữa wave với readiness

Argo CD có khoảng đệm giữa các wave để controller khác có cơ hội cập nhật status. Giá trị và cách cấu hình cần đọc theo bản cài đặt; không dùng khoảng đệm đó làm thời gian chờ hoàn thành nghiệp vụ.

Một khoảng nghỉ vài giây không chứng minh:

- Database đã có schema mới.
- Certificate đã được cấp.
- Image đã tải xong.
- Service đã có endpoint đáp ứng đúng.
- API bên ngoài đã hoàn tất thao tác.

Nếu công việc cần 40 giây, tăng delay toàn hệ thống thành 40 giây cho mọi wave là cách điều phối kém chính xác. Dùng Job có kết quả hoàn tất hoặc controller có status và health đúng để chờ điều kiện thật.

Nếu status bị lỗi hoặc không cập nhật, tăng delay cũng không tạo ra tín hiệu còn thiếu. Trước hết đọc message, observedGeneration, conditions và log controller liên quan.

Tương tự, giảm delay để “deploy nhanh hơn” có thể làm hệ thống đọc trạng thái cũ sớm hơn. Đo phần chậm và hiểu hợp đồng status trước khi chỉnh tham số cấp hệ thống.

## 10. Tránh phụ thuộc vòng và phụ thuộc sai phase

Ví dụ phụ thuộc sai:

~~~text
PreSync Job cần Secret được tạo ở Sync wave -20
~~~

Số -20 không đưa Secret thường vượt qua ranh giới phase để có trước PreSync. Với lần triển khai đầu, Secret có thể chưa tồn tại. Với lần sau, Job có thể nhận giá trị cũ thay vì cấu hình mới.

Các lựa chọn thiết kế có thể gồm quản lý đầu vào đó từ trước, đưa thành phần chuẩn bị vào phase phù hợp với lifecycle được kiểm chứng hoặc đổi Job sang một Sync wave sau cấu hình. Chọn dựa trên mục đích và vòng đời thực, không gắn thêm số âm cho tới khi một lần thử tình cờ chạy được.

Ví dụ phụ thuộc vòng:

~~~text
Database CR ở wave -1 chỉ Ready khi ứng dụng tồn tại
Deployment ứng dụng ở wave 0 chờ Database CR Healthy
~~~

Không bước nào thỏa điều kiện để tạo bước còn lại. Cần tách điều kiện bootstrap khỏi điều kiện phục vụ hoặc đổi cách chia trách nhiệm.

Quy trình có thể áp dụng tuần tự nhưng không thể giải một vòng phụ thuộc logic chưa được thiết kế.

## 11. Phạm vi trong một Application và nhiều Application

Wave trên resource chủ yếu điều phối các task của operation Application đó. Không đặt wave 0 ở app-a và wave 1 ở app-b rồi suy ra có thứ tự toàn cục giữa hai controller loop độc lập.

Trong app-of-apps, Application con là resource của cha. Tạo hoặc cập nhật Application con không tự chứng minh workload của con đã Healthy. Nếu cần cha chờ health của con, phải có cơ chế health phù hợp cho resource Application và quy trình quản lý rõ.

Tương tự, ApplicationSet sinh một nhóm Application không tự biến mọi wave nội bộ của các con thành một chuỗi phát hành toàn nhóm. Cần dùng cơ chế điều phối phù hợp với phạm vi nhiều Application nếu mục tiêu là triển khai theo nhóm hoặc theo cluster.

Bài lab chỉ sử dụng một Application để quan hệ phase/wave có thể quan sát trực tiếp, không lẫn với luồng generator hoặc Application cha.

## 12. Chuẩn bị môi trường bài lab

Sử dụng:

~~~text
Application: phase-wave-lab
Namespace chứa Application: argocd
Namespace workload: phase-wave-lab
Nguồn: repository/path thử nghiệm riêng
Sync: thủ công, toàn Application
~~~

Tạo namespace lab trước bằng quy trình của môi trường. Nếu chưa tồn tại và bạn có quyền tạo trong cluster thử nghiệm:

~~~shell
kubectl create namespace phase-wave-lab
~~~

Application trỏ tới thư mục chứa các manifest ở phần sau, với destination namespace phase-wave-lab. Không thêm auto-sync, Force, Replace hoặc skip health trong ca cơ bản.

Image `busybox:1.36.1` là ví dụ phục vụ lệnh shell của bài. Kiểm tra nó tải được và đáp ứng policy cluster trước khi đo thứ tự. Có thể thay bằng image shell được nhóm cho phép nếu giữ nguyên ý nghĩa lệnh.

Tất cả task chỉ ghi log, đọc ConfigMap và chờ tín hiệu local. Không gọi database hoặc dịch vụ ngoài. Bài không mô phỏng một giao dịch production và không cung cấp kiểm thử HTTP thực.

Các manifest được đặt trong nguồn Git; không áp dụng riêng từng file bằng kubectl rồi gọi đó là bằng chứng thứ tự Argo CD.

## 13. PreSync có wave lớn vẫn chạy trước Sync

Manifest Job:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: before-check
  namespace: phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "10"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo phase-presync-start; sleep 5; echo phase-presync-complete
~~~

Job tự đủ đầu vào, không đọc ConfigMap sẽ tạo ở phase sau. Số wave 10 có chủ đích để chứng minh phase được xét trước wave.

`BeforeHookCreation` cho phép lần sync sau xử lý hook cùng tên bằng việc thay thế hook cũ theo lifecycle đó. Bài giữ object/log sau khi chạy để quan sát, không dùng TTL cleanup tự động.

Không thêm `HookSucceeded` trong bài cơ bản nếu mục tiêu là đọc lại log sau operation. Trong môi trường thực, chính sách cleanup cần cân bằng nhu cầu lưu bằng chứng với số resource tồn đọng.

## 14. ConfigMap ở Sync wave -2

Manifest:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-settings
  namespace: phase-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-2"
data:
  message: input-for-sync-job
~~~

Không có hook annotation nên đây là resource thông thường của phần Sync. Wave -2 không đặt nó trước PreSync wave 10.

ConfigMap được tạo không có nghĩa một dịch vụ đã hoàn tất công việc nào. Nó chỉ cung cấp dữ liệu cho task ở wave sau.

Nếu thay bằng Secret hoặc cấu hình có phụ thuộc ngoài, hãy thiết kế điều kiện sẵn sàng của phần tạo dữ liệu. Đừng suy ra mọi ConfigMap/Secret tồn tại đều chứa giá trị đúng chỉ vì API lưu thành công.

## 15. Sync hook Job ở wave -1 chờ dữ liệu đầu vào

Manifest:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: prepare-check
  namespace: phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: Sync
    argocd.argoproj.io/sync-wave: "-1"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: prepare
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - test -s /settings/message && cat /settings/message && sleep 10 && echo phase-sync-job-complete
          volumeMounts:
            - name: settings
              mountPath: /settings
              readOnly: true
      volumes:
        - name: settings
          configMap:
            name: lab-settings
~~~

Job đọc ConfigMap đã được đặt ở wave trước. Lệnh kiểm tra file có nội dung, ghi giá trị rồi hoàn tất sau khoảng chờ minh họa.

Completion của Job là tín hiệu để Argo CD xử lý tiến độ hook. Nếu mount lỗi hoặc lệnh trả mã khác 0, phần sau không được coi như một chuỗi thành công.

Trong môi trường thật, một migration Job cần có cách xác nhận kết quả công việc, timeout và khả năng chạy lặp. Exit code 0 chỉ có giá trị bằng logic mà Job đã thực hiện; bài không dùng một dòng echo để giả làm kiểm tra dữ liệu nghiệp vụ.

## 16. Deployment wave 0 với readiness quan sát được

Manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: delayed-workload
  namespace: phase-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  replicas: 1
  progressDeadlineSeconds: 120
  selector:
    matchLabels:
      app: delayed-workload
  template:
    metadata:
      labels:
        app: delayed-workload
    spec:
      containers:
        - name: worker
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - sleep 20; touch /tmp/ready; sleep 3600
          readinessProbe:
            exec:
              command:
                - sh
                - -c
                - test -f /tmp/ready
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 3
~~~

Pod bắt đầu nhưng readiness chưa đạt cho tới khi file được tạo. Kubernetes cập nhật trạng thái readiness, Deployment controller cập nhật status và Argo CD dùng health assessment tương ứng.

Kubernetes phân biệt readiness với liveness; bài chỉ cần một tín hiệu readiness để quan sát, không dùng liveness tạo vòng restart. [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)

Ứng dụng lab không có HTTP server. Ready ở đây là điều kiện học tập do file local đại diện, không phải chứng minh có endpoint phục vụ người dùng.

Giá trị 20 giây chỉ tạo khoảng quan sát, không phải lời hứa về tổng thời gian rollout. Tải image, lập lịch, controller và điều kiện cluster có thể làm thời gian dài hơn.

## 17. PostSync wave âm vẫn chạy sau Sync

Manifest:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: after-check
  namespace: phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/sync-wave: "-10"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: observe
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo phase-postsync-observed
~~~

Job này ghi nhận nó đã được đưa tới phase PostSync. Wave -10 không đưa nó lên trước ConfigMap Sync -2 hoặc PreSync 10.

Đây là marker quan sát luồng Argo CD, không phải smoke test của Deployment. Nếu cần một smoke test thật, thay logic bằng một phép kiểm tra endpoint/hành vi cụ thể với tiêu chí rõ ràng.

Việc PostSync tạo được Job cũng không chứng minh hệ thống sẽ khỏe mãi. Resource có thể lỗi về sau; observability runtime và kiểm thử sau triển khai vẫn có vai trò riêng.

## 18. Chạy và dựng lại dòng thời gian

Commit/push toàn bộ manifest vào nguồn Application lab, ghi revision đầy đủ. Xem manifest render trước:

~~~shell
argocd app manifests phase-wave-lab --app-namespace argocd
argocd app diff phase-wave-lab --app-namespace argocd
~~~

Gửi sync toàn Application:

~~~shell
argocd app sync phase-wave-lab --app-namespace argocd --async --prune=false --dry-run=false
~~~

Quan sát:

~~~shell
argocd app get phase-wave-lab --app-namespace argocd --show-operation -o yaml
kubectl -n phase-wave-lab get jobs,pods,deployments
~~~

Trong lúc Deployment chưa Ready, đọc health message và kiểm tra after-check đã có lần chạy mới chưa. Sau khi hoàn tất:

~~~shell
argocd app wait phase-wave-lab --app-namespace argocd --sync --health --operation --timeout 300
kubectl -n phase-wave-lab logs job/before-check
kubectl -n phase-wave-lab logs job/prepare-check
kubectl -n phase-wave-lab logs job/after-check
~~~

Kiểm tra mã thoát từng lệnh. Đọc Job startTime/completionTime, Pod conditions, operation resource message và revision để lập bảng:

| Thứ tự cần giải thích | Bằng chứng |
| --- | --- |
| PreSync trước Sync dù wave lớn | Job before-check và operation phase |
| ConfigMap trước prepare-check | Dữ liệu được mount/đọc cùng wave đã khai báo |
| Prepare hoàn tất trước workload bước sau | Completion cùng trạng thái task |
| Deployment chờ readiness | Pod/Deployment status và health |
| PostSync sau điều kiện phần trước | Job after-check của operation hiện tại |

Các timestamp có độ phân giải và thời điểm cập nhật khác nhau; không dùng chúng để khẳng định mọi lời gọi API phải cách nhau một số mili giây cố định.

## 19. Ca lỗi PreSync: chặn trước phần triển khai chính

Trong một revision thử nghiệm riêng, đổi command before-check thành:

~~~yaml
command:
  - sh
  - -c
  - echo presync-failed-for-lab; exit 1
~~~

Đồng thời thay một marker trong Pod template Deployment để có bằng chứng thay đổi mới cần được áp dụng, chẳng hạn:

~~~yaml
metadata:
  annotations:
    lab.example.com/release: blocked-by-presync
~~~

Annotation trên nằm trong `Deployment.spec.template.metadata`, không phải hook annotation.

Sync toàn Application và quan sát operation. Kỳ vọng lần PreSync mới thất bại và phần triển khai chính của lần chạy đó không tiếp tục như một operation thành công.

Nếu workload/ConfigMap từ baseline vẫn còn, đó không phải bằng chứng phase sau vừa được áp dụng. Chúng có thể là resource của lần trước. So sánh template marker, revision operation, UID và thời gian của hook mới.

Không xóa baseline để làm output trống nếu mục tiêu là học cách đọc trạng thái dở. Ghi rõ những object đã tồn tại trước và những thay đổi chưa được triển khai.

Sửa PreSync về lệnh thành công tại nguồn rồi tiếp tục bài. Không dùng selective sync Deployment để né PreSync và gọi đó là một lần thử cùng quy trình.

## 20. Ca health chưa đạt: PostSync không có lần chạy mới

Sau khi baseline khỏe trở lại, tạo một revision lab làm readiness không bao giờ thành công, chẳng hạn đổi đường kiểm tra thành một file không được command tạo ra:

~~~yaml
readinessProbe:
  exec:
    command:
      - sh
      - -c
      - test -f /tmp/never-created
~~~

Giữ command workload chỉ tạo `/tmp/ready` như cũ. Sync toàn Application, quan sát Deployment cùng operation.

Kỳ vọng health của rollout mới không đạt điều kiện cần cho việc chuyển tới PostSync bình thường. Đọc thông báo thực tế; sau thời gian tiến độ, Deployment có thể công bố lỗi theo controller và health assessment của phiên bản.

Điểm cần kiểm tra là after-check chưa có lần chạy mới thuộc operation này. Hook after-check của baseline có thể vẫn tồn tại vì BeforeHookCreation chỉ xử lý khi tới bước tạo hook mới. So UID, creationTimestamp, Job startTime và operation resource result, không dùng riêng sự tồn tại của tên để kết luận đã chạy.

Sửa readiness về đường đúng trong Git, xem diff và chạy lại theo kế hoạch. Sau khi hồi phục, đối chiếu lần chạy PostSync mới.

Bài lỗi chỉ dùng tín hiệu local trong namespace lab; không gây gián đoạn ứng dụng thật để học cách health chặn chuyển tiếp.

## 21. Những lựa chọn có thể làm bài khác đi

| Lựa chọn | Ảnh hưởng cần hiểu |
| --- | --- |
| Selective sync bằng chọn resource | Hook không chạy theo luồng sync đầy đủ |
| Strategy chỉ apply | Có thể không thực hiện hook như quy trình đã thiết kế |
| Option bỏ qua health | Có thể thay điều kiện chờ cần chứng minh |
| Health override tùy chỉnh | Có thể đổi kết luận Healthy/Progressing |
| Force/Replace | Có thể đổi vòng đời object và công việc chạy lại |
| TTL cleanup hook Job | Có thể làm mất resource/log cần đọc |
| Auto-sync hoặc thao tác đồng thời | Có thể có nhiều operation/nguồn thời gian xen nhau |
| Ignore/scope tối ưu | Có thể làm resource không được xử lý như giả định |

Selective sync không chạy hooks theo tài liệu; vì vậy bài yêu cầu sync toàn Application. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

Không dùng dry-run làm bằng chứng thứ tự hoàn tất runtime. Dry-run chưa thực sự chạy Job, khởi động Pod và đợi readiness như ca triển khai.

Nếu kết quả khác kỳ vọng, đọc option cùng phiên bản trước khi thay wave. Một số khác biệt là do quy trình thực thi đã thay đổi chứ không phải giá trị -1 hoặc 0 bị đọc sai.

## 22. Thứ tự prune cần được đánh giá riêng

Khi prune, thứ tự wave có thể được đảo so với chiều tạo: resource ở wave cao được xử lý trước theo cơ chế sync. Mục đích là giảm nguy cơ gỡ đầu vào trước thành phần phụ thuộc.

Tuy vậy, không suy ra mọi quan hệ dữ liệu được bảo vệ chỉ nhờ đảo số. Một Job đã sửa database, một custom resource có finalizer hoặc tài nguyên ngoài vẫn cần quy trình vòng đời riêng.

PruneLast, propagation policy và những option bảo vệ/xác nhận resource có thể làm kế hoạch xóa khác với kế hoạch apply. Bài lab tắt prune ở lệnh sync để tập trung vào thứ tự áp dụng.

Khi dọn lab, xem resource đã được tạo, hook còn lưu log và nguồn Git đang yêu cầu gì. Không dùng xóa namespace như bằng chứng rằng kế hoạch wave đã xử lý mọi resource đúng trình tự.

## 23. Chẩn đoán theo bước đang chặn

| Hiện tượng | Điều cần đọc |
| --- | --- |
| Wave âm vẫn chạy sau hook wave dương | Phase của từng task |
| Resource cùng wave không chờ nhau như dự kiến | Có đang nhầm sort order với rào health không |
| Job không có đầu vào | Phase/wave của ConfigMap, Secret, quyền và mount |
| Chờ mãi ở wave đầu | Health message, conditions, log controller |
| Custom resource được tạo rồi bước sau chạy sớm | Health check có thực phản ánh hoàn tất không |
| PostSync tồn tại dù rollout mới chưa xong | UID/timestamp có phải của operation trước không |
| Hook không chạy | Selective sync, strategy, annotation render và operation |
| Operation Succeeded nhưng app chưa khỏe | Nhánh hoàn tất apply, health runtime và điều kiện wait |
| Namespace/CRD có vị trí khác dự đoán đơn giản | Điều chỉnh phụ thuộc của sync engine và manifest thực |
| Chuỗi không thể tiến | Phụ thuộc vòng hoặc điều kiện không bao giờ được thỏa |

Đừng chỉ tăng wave lên 100 hoặc hạ xuống -100 để sửa một tín hiệu health sai. Số lớn/nhỏ hơn chỉ đổi vị trí trong phạm vi tương ứng; nó không làm controller công bố dữ liệu còn thiếu.

Một kế hoạch tốt nên có ít mức cần thiết, mỗi mức có mục đích và tiêu chí chuyển tiếp có thể kiểm chứng.

## 24. Tiêu chí hoàn thành

Sản phẩm sau bài học gồm:

- Bảng resource với phase, wave, kind và mục đích.
- Giải thích vì sao PreSync wave 10 trước Sync wave -2.
- Bằng chứng Job chuẩn bị hoàn tất và Deployment đi qua trạng thái chưa Ready.
- Bằng chứng PostSync của đúng operation.
- Kết quả ca lỗi PreSync và ca readiness chưa đạt.
- Mô tả giới hạn health, selective sync và phạm vi nhiều Application.
- Cách đưa nguồn lab về trạng thái đã xác định sau thử nghiệm.

Bạn đã hiểu cách phối hợp khi có thể trả lời hai câu hỏi bằng dữ liệu: “Vì sao resource này được đưa vào xử lý ở đây?” và “Argo CD đang dựa vào tín hiệu nào để chuyển bước?”. Thứ tự và điều kiện hoàn tất cần được thiết kế cùng nhau để quy trình triển khai có ý nghĩa vận hành.
