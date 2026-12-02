# Lưu kết quả, log và chính sách dọn tài nguyên của tác vụ

## Vì sao tác vụ nền cần chính sách lưu trữ và dọn dẹp?

Job và CronJob thường chạy trong thời gian hữu hạn: tạo báo cáo, nhập dữ liệu, đồng bộ hệ thống, xử lý batch hoặc thực hiện công việc theo lịch. Khi tác vụ hoàn tất, Kubernetes ghi nhận trạng thái của Job và Pod, nhưng việc tác vụ thành công không tự bảo đảm kết quả đã được lưu ở nơi người dùng có thể truy cập, log còn tồn tại đủ lâu hay tài nguyên đã được dọn đúng thời điểm.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu vòng đời của background workload từ lúc tạo, chạy, retry, ghi kết quả đến khi giữ lại hoặc xóa tài nguyên. Một thiết kế vận hành tốt phải trả lời được:

- Kết quả đầu ra được lưu ở đâu và tồn tại bao lâu?
- Log được thu thập trước khi Pod hoặc node bị dọn như thế nào?
- Job thành công hoặc thất bại được giữ lại để điều tra trong bao lâu?
- CronJob giữ lại bao nhiêu lần chạy gần nhất?
- Khi xóa Job, Pod con và tài nguyên liên quan nào bị xóa theo?
- Làm sao tránh xóa dữ liệu cần cho kiểm toán, retry hoặc rollback?

Nên tách ba loại dữ liệu:

| Loại dữ liệu | Ví dụ | Nơi lưu phù hợp |
|---|---|---|
| Trạng thái điều phối | Job Complete/Failed, số lần chạy, thời điểm bắt đầu/kết thúc | Kubernetes API, Job status và events |
| Log vận hành | stdout/stderr, lỗi, tiến độ, request/run ID | Hệ thống log tập trung |
| Kết quả nghiệp vụ | Báo cáo, file xuất, dữ liệu đã xử lý, manifest kết quả | Object storage, database hoặc PersistentVolume theo yêu cầu |

Job status giúp biết controller đã đạt điều kiện hoàn thành hay thất bại. Log giải thích quá trình chạy. Artifact hoặc dữ liệu đầu ra mới là kết quả mà hệ thống khác cần sử dụng. Ba loại này bổ sung cho nhau và có vòng đời lưu giữ khác nhau.

## 1. Job hoàn tất không đồng nghĩa kết quả đã được lưu bền vững

Với Job dùng fixed completions, Kubernetes đánh dấu Job Complete khi số lượng Pod hoàn tất thành công đáp ứng cấu hình completions. Với work-queue Job không đặt completions, một Pod kết thúc thành công có thể hoàn tất Job theo semantics của loại workload này. Job Failed khi đạt điều kiện thất bại theo chính sách của Job, chẳng hạn vượt backoffLimit hoặc activeDeadlineSeconds.

Các trạng thái này mô tả kết quả điều phối của Kubernetes. Chúng không xác nhận rằng:

- File kết quả đã được upload đầy đủ.
- Dữ liệu đã commit vào database.
- Một hệ thống downstream đã nhận và xử lý kết quả.
- Log đã được ship tới hệ thống tập trung.
- Người dùng đã tải được artifact.

Ví dụ, một Job tạo báo cáo có thể ghi file vào emptyDir, sau đó thoát mã 0. Kubernetes đánh dấu Job Complete, nhưng khi Pod bị xóa thì emptyDir cũng bị xóa. Tác vụ thành công về mặt process nhưng không để lại báo cáo bền vững.

Một quy trình nên chỉ cho process thoát mã 0 sau khi dữ liệu đầu ra đã được ghi và xác nhận theo yêu cầu của ứng dụng. Nếu cần gửi kết quả tới hệ thống khác, hãy xác định rõ điều kiện hoàn tất: lưu file, commit transaction, ghi manifest hoặc nhận xác nhận từ dịch vụ đích.

## 2. Phân biệt log, trạng thái và artifact

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Job status | Tác vụ đã hoàn tất theo điều kiện điều phối chưa? | Complete, Failed, startTime, completionTime, succeeded, failed |
| Pod status và Events | Pod được lập lịch, chạy, restart hoặc bị lỗi ở bước nào? | Pending, ImagePullBackOff, OOMKilled, FailedMount |
| Container logs | Tiến trình đã làm gì và gặp lỗi gì? | Bước import, số bản ghi xử lý, stack trace |
| Artifact | Kết quả mà người dùng hoặc hệ thống khác cần dùng là gì? | report.csv, export.json, checksum, manifest |
| Metrics | Tác vụ tiêu thụ tài nguyên và tiến triển ra sao? | duration, rows_processed, retries, memory usage |

Không nên dùng log làm định dạng lưu kết quả nghiệp vụ chính. Log có thể bị cắt, xoay vòng, lọc hoặc xóa theo chính sách của node và hệ thống log. Artifact nên có schema, tên, version và quyền truy cập rõ ràng.

## 3. Lưu kết quả đầu ra ở nơi tồn tại qua vòng đời Pod

Kết quả cần được ghi ra một hệ thống có vòng đời độc lập với Pod nếu phải tồn tại sau khi Job hoàn tất hoặc Pod bị xóa.

Các lựa chọn thường gặp:

| Nơi lưu | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|
| Object storage | File báo cáo, export, archive, artifact lớn | Dùng bucket/path theo run ID, kiểm soát quyền và lifecycle |
| Database | Kết quả có cấu trúc, cần truy vấn hoặc transaction | Quản lý schema, idempotency và transaction |
| PersistentVolumeClaim | Tác vụ cần filesystem hoặc chia sẻ file với workload khác | Quản lý vòng đời PVC riêng với Job; xác định access mode và cleanup |
| Hệ thống artifact của pipeline | Build output, package, kết quả kiểm thử | Retention phụ thuộc chính sách của pipeline |
| External service/API | Kết quả được chuyển trực tiếp sang hệ thống nghiệp vụ | Có retry, timeout, xác nhận và chống ghi trùng |

emptyDir chỉ tồn tại trong vòng đời Pod. Khi Pod bị xóa, dữ liệu trong emptyDir mất. Container filesystem cũng không phải nơi lưu kết quả bền vững: dữ liệu có thể biến mất khi container được tạo lại hoặc Pod bị xóa.

PVC có vòng đời độc lập với Pod nếu được tạo và quản lý riêng. Xóa Job thường xóa các Pod phụ thuộc, nhưng không tự động xóa PVC được khai báo như tài nguyên độc lập trong namespace. Cần quản lý việc xóa PVC theo policy riêng để tránh mất dữ liệu hoặc tích lũy volume không còn dùng.

## 4. Tổ chức artifact theo từng lần chạy

Một Job có thể retry hoặc chạy song song nhiều Pod. Nếu mọi lần chạy ghi đè cùng một file result.csv, một lần retry có thể ghi đè kết quả đã hoàn tất hoặc nhiều Pod có thể tranh chấp dữ liệu.

Nên định danh output theo:

- Tên workload hoặc loại tác vụ.
- Run ID duy nhất.
- Completion index hoặc shard ID nếu Job chạy song song.
- Phiên bản schema hoặc định dạng kết quả.

Ví dụ cấu trúc object storage:

~~~text
reports/
  daily-sales/
    run-2026-12-02T010000Z-8f31/
      shard-000.csv
      shard-001.csv
      manifest.json
~~~

Tên run ID ở trên chỉ là ví dụ. Hệ thống tạo run ID nên bảo đảm duy nhất và được ghi trong log, Job annotation hoặc metadata của kết quả. Không đưa credential, thông tin cá nhân nhạy cảm hoặc dữ liệu bí mật vào tên object.

Với Job có nhiều completion, mỗi Pod nên ghi output riêng theo shard/index. Sau khi tất cả shard thành công, một bước tổng hợp có thể kiểm tra đủ file, checksum và schema rồi tạo manifest đánh dấu bộ kết quả hoàn chỉnh.

### Ghi kết quả theo cách có thể phục hồi

Một quy trình lưu artifact thường gồm:

1. Ghi dữ liệu vào file tạm hoặc object key tạm theo run ID.
2. Flush và đóng file; kiểm tra kích thước, schema hoặc checksum.
3. Upload hoặc commit dữ liệu vào nơi lưu bền vững.
4. Ghi manifest kết quả gồm run ID, phiên bản schema, số bản ghi, checksum và trạng thái.
5. Chỉ đánh dấu tác vụ thành công sau khi các bước bắt buộc hoàn tất.

Đối với object storage, không nên giả định mọi provider hỗ trợ thao tác rename nguyên tử như filesystem. Có thể upload object hoàn chỉnh vào key cuối cùng hoặc ghi một completion marker/manifest sau khi tất cả artifact đã tồn tại và được xác minh. Cách triển khai cần theo semantics của storage provider.

## 5. Retry và tính idempotent của output

Job controller có thể tạo Pod thay thế khi Pod thất bại, tùy restartPolicy, backoffLimit và các điều kiện Job. Một tác vụ có thể được thực hiện lại sau lỗi node, process crash hoặc mất kết nối. Do đó, không nên giả định mỗi business operation chỉ chạy đúng một lần.

Nếu một lần chạy bị ngắt sau khi ghi dữ liệu nhưng trước khi Kubernetes nhận được trạng thái thành công, lần retry có thể thực hiện lại công việc. Output cần có một trong các cơ chế:

- Idempotency key cho mỗi business operation.
- Upsert hoặc transaction có khóa duy nhất.
- Checkpoint để tiếp tục từ vị trí đã commit.
- Output theo attempt ID rồi chọn kết quả hợp lệ sau khi Job hoàn tất.
- Ghi manifest chỉ sau khi xác minh dữ liệu hoàn chỉnh.

Không ghi đè một artifact đã được xác nhận là hoàn chỉnh bằng dữ liệu của attempt chưa được xác minh. Với công việc song song, cần tránh hai Pod cùng ghi một key hoặc cùng cập nhật một bản ghi không có cơ chế khóa.

### Ví dụ Job ghi output ra PVC

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-export
  namespace: analytics
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: exporter
          image: example/report-exporter:v1
          env:
            - name: RUN_ID
              value: "run-20261202-8f31"
          command:
            - /app/export
            - --output
            - /data/$(RUN_ID)/report.csv
          volumeMounts:
            - name: report-data
              mountPath: /data
      volumes:
        - name: report-data
          persistentVolumeClaim:
            claimName: report-output
~~~

Ví dụ giả định PVC report-output đã tồn tại trong namespace analytics và hỗ trợ cách mount mà workload cần. Ứng dụng phải tạo thư mục output, xử lý trường hợp run ID đã tồn tại và chỉ trả exit code 0 sau khi file được ghi đầy đủ. PVC không bị Job tự động xóa chỉ vì Job kết thúc; cần policy dọn volume riêng.

## 6. Thu thập log từ Job và Pod

Container runtime thường ghi stdout/stderr ra log file trên node. kubectl logs đọc log thông qua kubelet/runtime khi Pod và log file còn được giữ. Cách này thuận tiện để debug, nhưng không phải kho lưu trữ dài hạn.

Log có thể mất hoặc không còn truy cập được khi:

- Pod bị xóa sau khi Job/CronJob được dọn.
- Node bị thay thế hoặc filesystem node bị mất.
- Runtime xoay vòng và xóa log cũ theo giới hạn dung lượng.
- Container đã bị restart nhiều lần và log trước đó không còn được giữ.
- Log collector không kịp ship dữ liệu trước khi Pod hoặc node bị dọn.

Với workload quan trọng, nên thu thập log bằng agent ở node hoặc sidecar phù hợp và gửi tới hệ thống log tập trung. Node-level collector dạng DaemonSet thường có thể thu thập stdout/stderr của nhiều Pod mà không phải sửa từng ứng dụng. Sidecar collector có thể hữu ích với định dạng hoặc file log đặc thù nhưng làm tăng số container và tài nguyên của Pod.

### Các trường nên có trong log

- Timestamp có timezone hoặc UTC.
- Tên workload, namespace, Job name và Pod name.
- Run ID và shard/partition ID nếu có.
- Môi trường, phiên bản image hoặc release ID.
- Mức độ log và mã lỗi ổn định.
- Số lượng bản ghi xử lý, checkpoint và thời gian từng giai đoạn.
- Artifact URI hoặc output ID khi kết quả đã được lưu.

Không ghi password, access token, private key, dữ liệu cá nhân hoặc toàn bộ payload nghiệp vụ nếu không cần. Log tập trung thường được nhiều nhóm truy cập và có thể có thời hạn lưu dài; cần áp dụng redaction, RBAC và retention phù hợp.

## 7. Đọc log và trạng thái khi Job đang chạy hoặc đã kết thúc

Các lệnh cơ bản:

~~~bash
# Xem Job và trạng thái tổng quát
kubectl get jobs -n analytics
kubectl describe job report-export -n analytics

# Tìm Pod do Job tạo
kubectl get pods -n analytics -l batch.kubernetes.io/job-name=report-export -o wide

# Đọc log của Pod
kubectl logs <pod-name> -n analytics -c exporter

# Đọc log của lần chạy container trước nếu container đã restart
kubectl logs <pod-name> -n analytics -c exporter --previous

# Xem Pod events và termination reason
kubectl describe pod <pod-name> -n analytics

# Xem thời điểm hoàn tất và conditions của Job
kubectl get job report-export -n analytics -o yaml
~~~

Nhãn batch.kubernetes.io/job-name là nhãn chuẩn trên Pod do Job tạo trong các phiên bản Kubernetes hiện đại. Nếu cluster cũ hoặc workload dùng nhãn tùy chỉnh, kiểm tra label thực tế của Pod trước khi lọc.

kubectl logs job/<job-name> có thể tiện để xem log của một Pod thuộc Job. Với Job nhiều Pod hoặc nhiều container, lệnh này không thay thế việc kiểm tra từng Pod; hãy liệt kê Pod rồi chỉ rõ container cần xem. Nếu Job/Pod đã bị xóa hoặc log node đã bị rotate, kubectl logs không thể khôi phục dữ liệu đã mất; khi đó phải dùng hệ thống log tập trung.

## 8. Job status và metadata phục vụ điều tra

Job status có các trường giúp hiểu kết quả điều phối:

| Trường/condition | Ý nghĩa |
|---|---|
| startTime | Thời điểm Job bắt đầu được xử lý |
| completionTime | Thời điểm Job hoàn tất thành công; trường này không được đặt cho Job kết thúc ở trạng thái Failed |
| succeeded | Số Pod được ghi nhận hoàn tất thành công |
| failed | Số Pod được ghi nhận thất bại |
| active | Số Pod đang hoạt động theo trạng thái controller |
| Complete | Job đã đáp ứng điều kiện hoàn tất |
| Failed | Job đã đạt điều kiện thất bại |
| conditions[].lastTransitionTime | Thời điểm condition Complete hoặc Failed chuyển trạng thái |
| conditions[].reason/message | Nguyên nhân và mô tả trạng thái do controller ghi nhận |

Job metadata cũng có thể chứa label/annotation không nhạy cảm như owner team, run ID, source commit, loại batch và đường dẫn runbook. Metadata giúp tìm kiếm và đối chiếu log. Không lưu credential hoặc dữ liệu nghiệp vụ nhạy cảm vào annotation/label.

Events là nguồn chẩn đoán hữu ích cho lỗi scheduling, image pull, volume mount và retry. Tuy nhiên, events thường có retention ngắn và có thể bị garbage collection; không dùng Events làm audit log dài hạn.

## 9. Dọn Job bằng TTL-after-finished

Kubernetes có TTL-after-finished controller để tự xóa Job đã hoàn tất hoặc thất bại sau một khoảng thời gian. Trường ttlSecondsAfterFinished nằm trong spec của Job và tính thời gian kể từ khi Job chuyển sang Complete hoặc Failed.

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: compact-index
  namespace: search
spec:
  ttlSecondsAfterFinished: 86400
  backoffLimit: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: compact
          image: example/index-tool:v1
          command: ["/app/compact"]
~~~

86400 tương đương 24 giờ. Job được giữ lại khoảng thời gian này sau khi kết thúc để người vận hành kiểm tra status, events và log còn trên node. Sau đó TTL controller yêu cầu xóa Job; garbage collector xóa các dependent object như Pod theo owner reference.

TTL controller chạy bất đồng bộ. ttlSecondsAfterFinished bằng 0 làm Job đủ điều kiện xóa ngay sau khi kết thúc, nhưng không có nghĩa API object biến mất đúng tại thời điểm đó. Nếu không khai báo TTL, Job không tự bị xóa chỉ vì đã Complete hoặc Failed; cần cơ chế cleanup khác.

TTL-after-finished áp dụng cho Job. Với CronJob, có thể đặt trường này trong spec.jobTemplate.spec để Job do CronJob tạo có TTL riêng.

### Ví dụ TTL trong CronJob

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-report
  namespace: analytics
spec:
  schedule: "0 1 * * *"
  jobTemplate:
    spec:
      ttlSecondsAfterFinished: 172800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example/report:v1
              command: ["/app/create-report"]
~~~

Job do CronJob tạo sẽ đủ điều kiện cleanup sau khoảng 48 giờ kể từ khi hoàn tất. Điều này cho phép giữ Job trong một khoảng thời gian để điều tra trước khi TTL controller xóa.

Không nên đặt TTL ngắn hơn thời gian mà hệ thống log/artifact cần để hoàn tất việc thu thập. TTL chỉ xóa Kubernetes Job và dependent objects; nó không xóa object storage, database hoặc PVC độc lập trừ khi có controller/lifecycle policy riêng.

## 10. CronJob history limits

CronJob có hai trường giới hạn số Job đã kết thúc mà controller giữ lại:

- successfulJobsHistoryLimit: số Job thành công gần nhất được giữ lại.
- failedJobsHistoryLimit: số Job thất bại gần nhất được giữ lại.

Giá trị mặc định thường là 3 Job thành công và 1 Job thất bại. Đặt giá trị 0 có nghĩa không giữ lại Job đã kết thúc thuộc nhóm tương ứng sau khi controller thực hiện cleanup.

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: hourly-sync
  namespace: integration
spec:
  schedule: "15 * * * *"
  successfulJobsHistoryLimit: 5
  failedJobsHistoryLimit: 3
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: sync
              image: example/sync:v1
              command: ["/app/sync"]
~~~

Ví dụ giữ lại tối đa 5 Job thành công và 3 Job thất bại gần nhất. Đây là giới hạn số lượng Job đã kết thúc do CronJob quản lý, không phải thời gian lưu log hoặc artifact. Nếu lịch chạy dày, 5 Job có thể chỉ bao phủ một khoảng thời gian ngắn.

### History limit và TTL là hai cơ chế khác nhau

| Cơ chế | Đơn vị kiểm soát | Tiêu chí dọn |
|---|---|---|
| CronJob history limits | Số Job thành công/thất bại gần nhất | Giữ lại N Job gần nhất theo từng nhóm |
| Job TTL-after-finished | Tuổi của từng Job đã kết thúc | Xóa sau số giây kể từ khi Job Complete/Failed |
| Log retention | Thời gian hoặc dung lượng log | Do hệ thống log tập trung/node logging policy quản lý |
| Artifact lifecycle | Tuổi, prefix, tag hoặc policy dữ liệu | Do object storage, database hoặc hệ thống artifact quản lý |
| PVC cleanup | Tài nguyên volume và reclaim policy | Do người vận hành hoặc controller riêng quản lý |

Có thể dùng cả history limits và TTL. Khi đó, Job có thể bị xóa bởi một trong hai cơ chế trước; không nên giả định Job luôn tồn tại đủ TTL nếu history limit đã yêu cầu giữ ít Job hơn. Hãy chọn retention dựa trên mục tiêu điều tra và dung lượng cluster.

## 11. CronJob scheduling, overlap và lần chạy bị bỏ lỡ

CronJob tạo Job theo lịch. Chính sách concurrency ảnh hưởng tới việc nhiều lần chạy có thể chồng lấn:

| concurrencyPolicy | Hành vi |
|---|---|
| Allow | Cho phép nhiều Job từ cùng CronJob chạy đồng thời |
| Forbid | Không tạo Job mới nếu Job trước của cùng CronJob vẫn đang chạy; lần lịch bị bỏ qua có thể được tính là missed |
| Replace | Yêu cầu thay Job đang chạy bằng Job mới khi lịch mới tới |

Forbid và Replace chỉ áp dụng giữa các Job do cùng một CronJob tạo. Chúng không điều phối Job độc lập hoặc CronJob khác. Với tác vụ lâu hơn chu kỳ, cần chọn chính sách phù hợp và thiết kế dữ liệu đầu ra để tránh ghi đè.

startingDeadlineSeconds giới hạn khoảng thời gian CronJob controller được phép bắt đầu một Job bị trễ. suspend: true tạm ngừng tạo Job mới theo lịch; nó không tự dừng các Job đã được tạo và đang chạy. timeZone có thể xác định múi giờ của lịch trong các phiên bản Kubernetes hỗ trợ; nếu không khai báo, lịch được diễn giải theo múi giờ của kube-controller-manager.

CronJob không phải bộ lập lịch thời gian thực chính xác. Controller có thể trễ hoặc bỏ lỡ lần chạy do control plane gián đoạn, suspend, starting deadline hoặc giới hạn xử lý missed schedules. Một lần chạy có thể được tạo lại hoặc bị bỏ qua tùy trạng thái và cấu hình. Vì vậy, tác vụ cần idempotent và có thể xác định run window dựa trên timestamp, không chỉ dựa vào giả định mỗi phút chạy đúng một lần.

## 12. Dọn Pod, Job và tài nguyên phụ thuộc

Job tạo Pod và gắn owner reference để Kubernetes garbage collector biết quan hệ sở hữu. Khi Job bị xóa theo cơ chế cascading deletion, Pod phụ thuộc thường được xóa theo. Có thể dùng propagation policy để điều khiển thứ tự xóa:

- **Foreground:** API object cha được giữ cho tới khi dependent objects được xử lý.
- **Background:** xóa object cha trước, garbage collector xóa dependent objects sau.
- **Orphan:** xóa object cha nhưng giữ dependent objects lại; chỉ dùng khi có kế hoạch tiếp quản rõ ràng.

Ví dụ xóa Job theo foreground:

~~~bash
kubectl delete job report-export -n analytics --cascade=foreground
~~~

Không dùng orphan deletion để giữ log nếu chưa xác định cách quản lý Pod còn lại. Pod bị orphan có thể tiếp tục chạy hoặc trở thành tài nguyên không còn controller quản lý. Muốn giữ log lâu dài, hãy ship log ra ngoài trước khi cleanup.

Các tài nguyên không tự động thuộc vòng đời Job có thể gồm:

- PVC được tạo riêng và tham chiếu từ Pod.
- ConfigMap/Secret được quản lý độc lập.
- Object storage và artifact.
- Database record hoặc message đã ghi.
- Tài nguyên bên ngoài được tạo bởi ứng dụng.

Việc xóa Job không đồng nghĩa các tài nguyên này được xóa. Cần có ownership, label, run ID và cleanup workflow riêng để tránh orphan dữ liệu hoặc xóa nhầm dữ liệu dùng chung.

## 13. Bảo đảm log được ship trước khi dọn Pod

Nếu TTL hoặc history limit xóa Job quá sớm, Pod log có thể biến mất trước khi người vận hành kịp chạy kubectl logs. Hệ thống logging tập trung nên thu thập liên tục thay vì đợi Job kết thúc mới đọc log.

Một thiết kế vận hành có thể:

1. Ứng dụng ghi log có cấu trúc ra stdout/stderr.
2. Node-level agent hoặc sidecar thu thập log và gắn metadata namespace, Pod, Job, run ID.
3. Agent gửi log tới backend tập trung với retry và buffer phù hợp.
4. Backend xác nhận dữ liệu đã nhận và áp dụng retention theo mức độ quan trọng.
5. TTL/history policy chỉ dọn Kubernetes object sau khoảng thời gian cần cho điều tra tại cluster.

Không phải log collector nào cũng bảo đảm không mất dữ liệu khi node tắt đột ngột. Nếu log là bằng chứng kiểm toán quan trọng, cần chọn agent, buffer, delivery semantics và backend phù hợp; đồng thời kiểm tra metric về dropped events, retry và ingestion lag.

### Sidecar collector và shutdown

Nếu dùng sidecar để đọc file log, ứng dụng phải flush và đóng file trước khi sidecar kết thúc. Với sidecar proxy hoặc log agent, thời gian kết thúc container cần được phối hợp với termination grace period. Native sidecar behavior phụ thuộc phiên bản Kubernetes và cách khai báo; không giả định sidecar kiểu cũ luôn kết thúc sau application container.

Với stdout/stderr, node-level agent thường dễ quản lý hơn vì không cần mỗi Job tự ship log. Dù dùng mô hình nào, log collector cần có đủ thời gian gửi buffer trước khi Pod/node bị dọn.

## 14. Chính sách retention cho kết quả và log

Retention nên dựa trên mục đích sử dụng, yêu cầu kiểm toán, chi phí và dữ liệu nhạy cảm. Không có một con số TTL phù hợp mọi tác vụ.

| Loại workload | Job history | Log tập trung | Artifact |
|---|---|---|---|
| Tác vụ thử nghiệm ngắn | Giữ rất ngắn hoặc TTL thấp | Vài ngày tùy nhu cầu debug | Có thể xóa sau khi kiểm tra |
| Báo cáo vận hành hằng ngày | Giữ một số lần chạy gần nhất | Theo chu kỳ vận hành và điều tra | Giữ theo thời hạn người dùng cần truy cập |
| Batch dữ liệu tài chính/kiểm toán | Giữ metadata theo policy và quyền kiểm toán | Theo chính sách lưu trữ/audit | Theo thời hạn pháp lý/nghiệp vụ |
| Đồng bộ dữ liệu định kỳ | Giữ đủ lần chạy để phân tích lỗi | Giữ log phục vụ đối soát | Giữ manifest/checkpoint theo yêu cầu khôi phục |
| Job xử lý dữ liệu nhạy cảm | Giữ metadata tối thiểu cần thiết | Redact và giới hạn quyền truy cập | Mã hóa, giới hạn quyền và lifecycle rõ ràng |

Nên phân biệt:

- **Retention ngắn trong cluster:** giữ Job/Pod để xem trạng thái và log nhanh.
- **Retention log tập trung:** phục vụ tìm kiếm, cảnh báo và điều tra dài hạn.
- **Retention artifact:** phục vụ tải xuống, tái xử lý hoặc kiểm toán.
- **Backup/archival:** bảo vệ dữ liệu quan trọng trước lỗi hoặc xóa nhầm.

Nếu cần lưu kết quả trong nhiều tháng nhưng chỉ cần giữ Job object trong một ngày, có thể dùng TTL ngắn cho Job và lưu artifact/log ở hệ thống độc lập với policy dài hơn.

## 15. Quy trình cleanup an toàn

Trước khi xóa Job hoặc tài nguyên liên quan, cần xác định dữ liệu nào phải được giữ:

1. Xác nhận Job đã ở trạng thái Complete hoặc Failed.
2. Lưu run ID, Job name, start/completion time, conditions và image reference vào hệ thống theo dõi nếu cần.
3. Xác nhận artifact đã được ghi đầy đủ và có manifest/checksum.
4. Xác nhận log đã được ship hoặc chấp nhận thời hạn debug ngắn.
5. Kiểm tra Job/Pod còn được dùng cho điều tra hoặc retry không.
6. Áp dụng TTL hoặc CronJob history limit phù hợp.
7. Dọn PVC, object storage hoặc dữ liệu phụ bằng policy riêng sau khi kiểm tra ownership và retention.
8. Ghi nhận kết quả cleanup để tránh lặp lại hoặc xóa nhầm.

Đối với Job thất bại, nên giữ lâu hơn Job thành công nếu log và trạng thái cần cho điều tra. Tuy nhiên, không giữ vô hạn mọi Pod lỗi; lỗi lặp lại có thể tạo lượng lớn object và log. Kết hợp alert, log tập trung và retention theo nhóm workload.

## 16. Chẩn đoán khi mất log hoặc không tìm thấy kết quả

Bắt đầu bằng việc xác định Job còn tồn tại hay không, Pod có còn không và output được ghi ở đâu:

~~~bash
# Kiểm tra Job và lịch sử CronJob
kubectl get jobs -n analytics
kubectl get cronjobs -n analytics

# Xem chi tiết Job và điều kiện kết thúc
kubectl describe job <job-name> -n analytics

# Tìm Pod theo Job name
kubectl get pods -n analytics -l batch.kubernetes.io/job-name=<job-name> -o wide

# Xem log nếu Pod còn tồn tại
kubectl logs <pod-name> -n analytics

# Kiểm tra PVC và trạng thái mount
kubectl get pvc -n analytics
kubectl describe pvc <claim-name> -n analytics

# Xem Job template của CronJob, gồm TTL/history policy
kubectl describe cronjob <cronjob-name> -n analytics
~~~

Các dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Job Complete nhưng không có file output | Chỉ ghi vào emptyDir/container filesystem hoặc upload chưa hoàn tất | Kiểm tra volume, object URI, exit path và manifest |
| Job bị xóa trước khi debug | TTL thấp hoặc CronJob history limit nhỏ | Kiểm tra cấu hình cleanup và log backend |
| kubectl logs không tìm thấy Pod | Pod đã bị garbage collection hoặc Job đã bị xóa | Tìm log tập trung theo Job/run ID |
| Log thiếu phần cuối | Process bị SIGKILL, buffer chưa flush hoặc collector chưa ship | Kiểm tra termination reason, grace period và ingestion lag |
| PVC còn lại sau khi Job bị xóa | PVC được quản lý độc lập với Job | Kiểm tra claim owner, label và cleanup policy |
| Artifact bị ghi đè | Các lần retry/shard dùng chung key | Dùng run ID, attempt ID hoặc idempotency key |
| CronJob không còn Job cũ | History limit hoặc TTL đã dọn | Kiểm tra history limits, TTL và lịch chạy |
| Nhiều Job/Pod tích lũy | Không có TTL/history policy hoặc cleanup controller lỗi | Kiểm tra TTL controller, CronJob spec và quota |
| Log tập trung không có bản ghi | Agent lỗi, filter sai, buffer đầy hoặc backend không nhận | Kiểm tra agent status, dropped events và ingestion lag |

Nếu Job đã bị xóa và log chưa được ship, Kubernetes không thể khôi phục stdout/stderr đã mất. Nếu artifact không được lưu ở storage bền vững, có thể phải chạy lại tác vụ từ nguồn dữ liệu ban đầu. Vì vậy, output và log cần được bảo vệ ngay trong thiết kế Job, không đợi tới bước cleanup mới xử lý.

## 17. Ví dụ CronJob có retention và output theo run

Ví dụ dưới đây giữ lại một số lần chạy gần nhất, đặt TTL cho từng Job và lưu kết quả vào PVC:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-export
  namespace: analytics
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      ttlSecondsAfterFinished: 604800
      backoffLimit: 2
      activeDeadlineSeconds: 3600
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: exporter
              image: example/exporter:v2
              env:
                - name: OUTPUT_ROOT
                  value: /exports
              command:
                - /app/export
                - --output-root
                - /exports
              volumeMounts:
                - name: export-data
                  mountPath: /exports
          volumes:
            - name: export-data
              persistentVolumeClaim:
                claimName: nightly-export-data
~~~

PVC nightly-export-data được giả định đã tồn tại trong namespace analytics và có capacity phù hợp. Ứng dụng cần tạo thư mục riêng theo run ID để không ghi đè kết quả ngày trước. TTL một tuần và history limits là ví dụ minh họa; Job có thể bị xóa bởi history controller trước khi đủ TTL nếu số lần chạy vượt giới hạn giữ lại. Dữ liệu trên PVC vẫn có thể tồn tại sau khi Job/Pod bị xóa, nên phải có policy riêng để dọn các thư mục export cũ.

timeZone yêu cầu phiên bản Kubernetes hỗ trợ trường này. Nếu cluster không hỗ trợ, cần cấu hình lịch theo múi giờ của controller và ghi rõ quy ước thời gian. Không dùng ví dụ này như một cấu hình production mặc định khi chưa xác minh StorageClass, PVC, tài nguyên và retention requirements.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ ghi output vào emptyDir | Kết quả mất khi Pod bị xóa | Dùng object storage, database hoặc PVC phù hợp |
| Coi stdout là artifact | Log không có schema/retention bảo đảm cho người dùng | Lưu artifact riêng, log chỉ ghi tiến trình và tham chiếu |
| TTL bằng 0 cho mọi Job | Mất nhanh cơ hội xem status/log trong cluster | Chọn TTL theo nhu cầu điều tra; ship log trước |
| CronJob history limit bằng 0 | Không còn Job history trong cluster sau cleanup | Chỉ dùng khi trạng thái/log đã có nơi lưu khác |
| Dùng cùng object key cho mọi retry | Kết quả có thể ghi đè hoặc trộn lẫn | Định danh run/attempt/shard và idempotency |
| Chờ cleanup xóa PVC | Volume tồn tại ngoài dự kiến hoặc bị xóa nhầm | Quản lý PVC độc lập với Job và có owner rõ ràng |
| Chỉ dựa vào Events để audit | Events có thể hết hạn hoặc bị garbage collection | Gửi audit/log tới backend có retention phù hợp |
| Log collector ship sau khi Pod bị xóa | Mất log cuối hoặc toàn bộ log | Thu thập liên tục, buffer và theo dõi ingestion lag |
| Giữ Job vô hạn | Tích lũy API objects và tăng khó khăn vận hành | Dùng TTL/history limits và external observability |

## 19. Tự kiểm tra mức độ hiểu

1. Job Complete có chứng minh file kết quả đã được lưu bền vững không? **Không.** Job status chỉ phản ánh điều kiện hoàn tất của controller; ứng dụng phải xác nhận output đã commit vào nơi lưu phù hợp.
2. Dữ liệu trong emptyDir có còn sau khi Pod bị xóa không? **Không.** emptyDir gắn với vòng đời Pod.
3. ttlSecondsAfterFinished bắt đầu tính từ lúc nào? **Từ khi Job chuyển sang Complete hoặc Failed.**
4. TTL-after-finished có tự xóa PVC độc lập không? **Không.** Nó dọn Job và dependent objects; PVC độc lập cần policy riêng.
5. CronJob history limits kiểm soát điều gì? **Số Job thành công và thất bại gần nhất được giữ lại, không phải thời gian lưu log/artifact.**
6. Vì sao cần run ID cho output của Job retry hoặc chạy song song? **Để tránh ghi đè/trộn kết quả giữa lần chạy, attempt hoặc shard.**
7. kubectl logs có phải kho log dài hạn không? **Không.** Log phụ thuộc Pod, node và runtime; cần log tập trung nếu phải lưu lâu.
8. Nếu history limit và TTL cùng được cấu hình, Job sẽ được giữ theo cơ chế nào? **Job có thể bị xóa bởi cơ chế cleanup nào đủ điều kiện trước; cần thiết kế retention theo cả hai.**

Quản lý kết quả, log và cleanup là ba phần riêng của vòng đời tác vụ nền. Hãy lưu artifact vào hệ thống bền vững theo run ID, ship log liên tục tới backend tập trung và dùng Job TTL/CronJob history limits để giới hạn Kubernetes objects. Job Complete chỉ xác nhận điều kiện điều phối; ứng dụng phải xác nhận dữ liệu đầu ra đã được ghi đầy đủ. Trước khi dọn Job, Pod hoặc PVC, cần kiểm tra ownership và retention để giữ đủ bằng chứng điều tra mà không tích lũy tài nguyên không cần thiết.
