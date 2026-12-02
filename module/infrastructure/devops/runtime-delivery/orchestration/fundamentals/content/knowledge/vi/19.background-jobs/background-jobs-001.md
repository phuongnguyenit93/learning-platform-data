# Phân biệt dịch vụ dài hạn với công việc chạy đến khi hoàn tất

Trong một cluster Kubernetes, có workload cần chạy liên tục để phục vụ request và có workload chỉ cần thực hiện một nhiệm vụ rồi kết thúc. API backend, web server hoặc worker nhận message liên tục thường là tiến trình dài hạn. Tạo báo cáo cuối ngày, xử lý một lô dữ liệu, chạy migration hoặc gửi email theo lịch là công việc hữu hạn.

Hai kiểu workload có mục tiêu vòng đời khác nhau. Kubernetes thường dùng Deployment (hoặc StatefulSet/DaemonSet theo đặc tính ứng dụng) để duy trì tiến trình dài hạn; dùng Job để chạy một hay nhiều Pod cho tới khi nhiệm vụ hoàn tất; dùng CronJob để tạo Job theo lịch. Kubernetes Service là tài nguyên mạng cung cấp địa chỉ truy cập ổn định cho các Pod được chọn, không phải bộ điều khiển vòng đời tiến trình.

## 1. Hai kiểu workload, hai mục tiêu vận hành

| Đặc điểm | Dịch vụ dài hạn | Công việc hữu hạn |
| --- | --- | --- |
| Mục tiêu | Luôn có tiến trình sẵn sàng phục vụ hoặc xử lý liên tục | Hoàn thành một nhiệm vụ xác định |
| Vòng đời | Tiếp tục chạy cho tới khi được cập nhật, scale hoặc dừng | Bắt đầu, thực hiện công việc, kết thúc thành công hoặc thất bại |
| Controller thường dùng | Deployment, StatefulSet, DaemonSet | Job, CronJob |
| Cách đánh giá | Replica Ready, availability, latency, error rate, throughput | Số lần hoàn tất, trạng thái Complete/Failed, thời gian chạy và kết quả |
| Khi Pod kết thúc | Controller tạo Pod thay thế để duy trì số replica | Job controller quyết định có cần thử lại hoặc tạo Pod khác hay không |
| Nhận traffic | Thường qua Service, Ingress hoặc Gateway | Thường không cần Service; có thể dùng queue, object storage hoặc API để nhận/gửi dữ liệu |
| Ví dụ | Web API, frontend, database member, message consumer chạy liên tục | Export dữ liệu, batch processing, migration, cleanup, tác vụ theo lịch |

Điểm phân biệt quan trọng là **điều kiện hoàn tất**. Dịch vụ dài hạn được xem là khỏe khi tiến trình tiếp tục chạy và có thể phục vụ. Job được xem là thành công khi nhiệm vụ đã hoàn tất theo điều kiện của Job, kể cả khi container kết thúc với exit code `0`.

### Không nhầm Kubernetes Service với dịch vụ dài hạn

Trong Kubernetes, `Service` là đối tượng API thuộc nhóm core/v1, cung cấp endpoint ổn định và phân phối kết nối tới các Pod khớp selector. Service không khởi chạy tiến trình và không tự giữ số replica. Deployment/StatefulSet quản lý Pod; Service cung cấp cách truy cập Pod đó qua mạng.

Ví dụ một API dài hạn thường có cả Deployment và Service:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: example.com/shop/catalog-api:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

Deployment duy trì ba Pod; Service chọn các Pod có label `app: catalog-api` và cung cấp địa chỉ truy cập ổn định. Nếu một Pod bị thay thế, Service tiếp tục chọn các endpoint Ready phù hợp.

## 2. Deployment dành cho tiến trình chạy liên tục

Deployment mô tả trạng thái mong muốn của một nhóm Pod stateless. Controller tạo ReplicaSet và ReplicaSet duy trì số Pod theo `spec.replicas`. Khi container kết thúc trong Pod dùng `restartPolicy: Always`, kubelet khởi động lại container; khi Pod bị xóa, ReplicaSet có thể tạo Pod mới.

Một tiến trình dài hạn thường:

- Chạy server hoặc worker loop liên tục.
- Chỉ kết thúc khi nhận tín hiệu dừng, lỗi không thể phục hồi hoặc bị thay thế trong rollout.
- Có readiness probe để báo thời điểm có thể nhận request.
- Có liveness probe nếu cần phát hiện tiến trình bị treo và có thể phục hồi bằng restart.
- Xử lý `SIGTERM` và graceful shutdown để dừng nhận công việc mới, hoàn tất request đang mở và đóng tài nguyên.

Deployment thường dùng `restartPolicy: Always`; đây là giá trị duy nhất được chấp nhận cho Pod template của Deployment, StatefulSet và DaemonSet. Nếu ứng dụng server kết thúc thành công với exit code `0`, kubelet vẫn khởi động lại container vì controller kỳ vọng tiến trình tiếp tục chạy.

Nếu một worker liên tục nhận message và xử lý mãi, nó cũng có thể là tiến trình dài hạn dù không mở HTTP port. Worker đó thường chạy trong Deployment, có thể không cần Kubernetes Service nếu nó tự kết nối tới message broker.

## 3. Job dành cho công việc có điểm kết thúc

Job tạo và quản lý Pod để hoàn thành một nhiệm vụ. Khi số lần hoàn tất thành công đạt yêu cầu, Job chuyển sang trạng thái Complete. Nếu các lần chạy thất bại vượt giới hạn hoặc thời gian chạy vượt deadline, Job có thể chuyển sang Failed.

Ví dụ một Job tạo báo cáo một lần:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: daily-report
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: example.com/analytics/report:2.0
          args: ["--date", "yesterday"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Trong ví dụ:

- `completions: 1` yêu cầu một lần hoàn tất thành công.
- `parallelism: 1` cho phép tối đa một Pod chạy đồng thời.
- `backoffLimit: 3` giới hạn số lần thất bại được phép trước khi Job bị đánh dấu Failed theo cơ chế retry của Job controller.
- `activeDeadlineSeconds: 900` giới hạn tổng thời gian Job được phép hoạt động; deadline có ưu tiên hơn việc tiếp tục retry.
- `restartPolicy: Never` để Pod kết thúc sau một lần chạy, sau đó Job controller có thể tạo Pod khác nếu cần retry.

Khi chương trình hoàn tất thành công, container thoát với exit code `0` và Job ghi nhận completion. Không cần giữ container chạy chỉ để chứng minh tác vụ đã xong.

## 4. Job completion, parallelism và các mẫu xử lý

Job có hai trường chính để mô tả số lượng công việc:

- `completions`: số lần hoàn tất thành công cần đạt. Nếu bỏ trống, hành vi phụ thuộc mẫu Job; với work queue Job, không đặt số completion cố định.
- `parallelism`: số Pod tối đa có thể chạy đồng thời. Giá trị mặc định là 1.

Các mẫu thường gặp:

| Mẫu | `completions` | `parallelism` | Ý nghĩa |
| --- | ---: | ---: | --- |
| Một nhiệm vụ | 1 | 1 | Một Pod thực hiện một nhiệm vụ |
| Nhiều phần việc độc lập | N | P | Cần N lần hoàn tất thành công, tối đa P Pod chạy đồng thời |
| Work queue | Bỏ trống | P | Các worker lấy việc từ hàng đợi; Job hoàn tất khi điều kiện hoàn tất của work queue được thỏa |

### Fixed completion count

Ví dụ cần xử lý 100 shard dữ liệu, mỗi Pod xử lý một shard. Có thể dùng `completions: 100` và `parallelism: 10`. Job controller tạo tối đa 10 Pod hoạt động cùng lúc, sau đó tiếp tục tạo Pod cho đến khi đạt 100 completion thành công hoặc Job thất bại.

Với tác vụ có thứ tự hoặc cần biết shard nào đang xử lý, có thể dùng `completionMode: Indexed` (API batch/v1) để mỗi Pod nhận completion index. Ứng dụng có thể dùng index đó để xác định phần dữ liệu cần xử lý. Cần bảo đảm cách ghi kết quả theo index là idempotent vì một index có thể được thử lại sau lỗi.

### Work queue

Với mô hình work queue, các worker lấy item từ queue chung và xử lý cho tới khi queue hết. Không đặt `completions` cố định; `parallelism` xác định số worker đồng thời. Với kiểu Job này, khi một Pod kết thúc thành công, Job controller xem Job là hoàn tất và kết thúc các Pod còn lại. Vì vậy, ứng dụng phải chỉ cho worker trả exit code `0` khi điều kiện hoàn tất chung đã đạt, chẳng hạn queue thực sự hết việc và không còn item đang được xử lý. Ứng dụng hoặc queue phải quản lý việc phân phối item, acknowledgement, visibility timeout và xử lý item bị worker bỏ dở.

Job controller không biết từng item nghiệp vụ nào đã được xử lý. Nó chỉ quan sát trạng thái Pod và điều kiện hoàn tất. Queue worker cần bảo đảm item không bị mất và việc xử lý lặp lại không gây tác dụng phụ sai.

## 5. Restart policy và retry của Job

Job chấp nhận `restartPolicy: Never` hoặc `OnFailure`:

| Policy | Hành vi | Điểm cần quan sát |
| --- | --- | --- |
| `Never` | Container kết thúc thì Pod kết thúc; Job controller có thể tạo Pod mới cho lần thử tiếp theo | Dễ giữ Pod thất bại để xem log và exit code; mỗi lần thử thường có Pod riêng |
| `OnFailure` | Kubelet restart container trong cùng Pod khi container lỗi | Pod có thể ở trạng thái Running trong khi container restart; restart count tăng |

Job controller dùng backoff tăng dần giữa các lần thử thất bại. Mặc định `backoffLimit` thường là 6 nếu không khai báo; thời gian chờ tăng dần và có giới hạn. Khi đạt giới hạn, Job chuyển sang Failed. Giá trị thực tế và điều kiện đếm thất bại phụ thuộc restart policy cùng loại lỗi Pod.

Retry phù hợp với lỗi tạm thời như timeout ngắn tới API bên ngoài hoặc node tạm thời mất kết nối. Retry không sửa lỗi xác định như sai tham số, thiếu Secret, thiếu quyền hoặc image không tồn tại.

### Idempotency và tác dụng phụ

Job có thể chạy lại sau lỗi, node failure hoặc timeout. Một lần chạy có thể đã ghi một phần dữ liệu rồi mới thất bại. Vì vậy, công việc nên có khả năng thực hiện lặp an toàn:

- Dùng khóa duy nhất hoặc idempotency key cho từng tác vụ.
- Ghi kết quả theo transaction hoặc cơ chế commit rõ ràng.
- Dùng checkpoint để tiếp tục từ phần đã hoàn thành.
- Đánh dấu trạng thái item đã xử lý trong database hoặc queue.
- Không gửi thanh toán, email hoặc lệnh ghi dữ liệu trùng chỉ vì Pod bị retry.

Nếu không thể làm tác vụ idempotent, cần thiết kế bước đối soát và phục hồi để xác định phần việc đã hoàn thành trước khi chạy lại.

## 6. Deadline, giới hạn retry và cleanup

Một Job production thường cần giới hạn cả số lần thử và thời gian chạy:

| Trường | Tác dụng |
| --- | --- |
| `backoffLimit` | Giới hạn số lần thất bại được phép trước khi Job bị đánh dấu Failed |
| `activeDeadlineSeconds` | Giới hạn thời gian hoạt động tổng thể của Job; deadline có ưu tiên hơn retry budget |
| `ttlSecondsAfterFinished` | Yêu cầu TTL controller xóa Job sau một khoảng thời gian kể từ khi Job Complete hoặc Failed |
| `completions` | Số lần hoàn tất thành công cần đạt |
| `parallelism` | Số Pod tối đa chạy đồng thời |

Ví dụ Job có deadline và tự dọn sau khi hoàn tất:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: reconcile-inventory
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 600
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: reconcile
          image: example.com/warehouse/reconcile:1.4
```

TTL controller cần được bật trong cluster để thực hiện cleanup. TTL chỉ kiểm soát vòng đời object Job sau khi kết thúc; nó không phải cơ chế backup log hoặc kết quả nghiệp vụ. Hãy gửi log, metric và kết quả tới hệ thống lưu trữ/quan sát phù hợp trước khi Job bị dọn.

CronJob còn có `successfulJobsHistoryLimit` và `failedJobsHistoryLimit` để giới hạn số Job đã kết thúc được giữ lại. Đây là cơ chế quản lý lịch sử của CronJob; khác với TTL-after-finished trên từng Job.

## 7. CronJob: tạo Job theo lịch

CronJob là controller tạo Job theo biểu thức lịch. Nó phù hợp với báo cáo định kỳ, đồng bộ dữ liệu, cleanup, backup hoặc batch task chạy theo giờ/ngày/tuần.

Ví dụ chạy tác vụ đồng bộ mỗi ngày lúc 02:15 theo giờ Việt Nam:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-sync
  namespace: operations
spec:
  schedule: "15 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 900
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: sync
              image: example.com/operations/sync:1.2
              args: ["--mode", "nightly"]
```

`timeZone` được hỗ trợ ổn định từ Kubernetes 1.27. Nếu cluster cũ hơn, cần kiểm tra phiên bản API và timezone của kube-controller-manager; không dùng `TZ` hoặc `CRON_TZ` trong trường `schedule` để thay timezone. Biểu thức cron trong ví dụ chạy lúc 02:15 mỗi ngày theo múi giờ `Asia/Ho_Chi_Minh`.

### Các trường lịch quan trọng

| Trường | Ý nghĩa |
| --- | --- |
| `schedule` | Biểu thức cron xác định thời điểm tạo Job |
| `timeZone` | Múi giờ dùng để diễn giải lịch, nếu phiên bản hỗ trợ |
| `startingDeadlineSeconds` | Khoảng trễ tối đa cho phép để tạo Job bị lỡ lịch |
| `concurrencyPolicy` | Cách xử lý khi Job trước vẫn đang chạy lúc tới lịch tiếp theo |
| `suspend` | Tạm ngừng tạo Job mới từ lịch |
| `successfulJobsHistoryLimit` | Số Job thành công đã kết thúc được giữ lại |
| `failedJobsHistoryLimit` | Số Job thất bại đã kết thúc được giữ lại |

### ConcurrencyPolicy: Allow, Forbid và Replace

| Giá trị | Hành vi khi Job trước vẫn đang chạy | Khi phù hợp |
| --- | --- | --- |
| `Allow` | Vẫn tạo Job mới; nhiều lần chạy có thể chồng lấn | Tác vụ độc lập, có thể chạy song song an toàn |
| `Forbid` | Bỏ qua lịch mới nếu Job trước còn hoạt động | Tác vụ không được phép chạy đồng thời |
| `Replace` | Kết thúc Job đang chạy rồi tạo Job mới | Lịch mới phải thay thế lần chạy cũ theo yêu cầu nghiệp vụ |

`Forbid` không đợi Job cũ hoàn tất rồi tự chạy bù mọi lịch đã bỏ qua. Lịch bị bỏ qua được tính là missed schedule; việc có tạo lại trong giới hạn hay không còn phụ thuộc `startingDeadlineSeconds` và cách controller đánh giá missed schedules.

`Replace` có thể ngắt công việc đang chạy. Ứng dụng cần xử lý termination và checkpoint để tránh mất phần việc đã làm. Không dùng `Replace` nếu công việc đang chạy có transaction dài hoặc tác dụng phụ không thể rollback.

### Lịch bị lỡ và giới hạn thời gian bắt đầu

CronJob controller không bảo đảm tạo Job đúng từng giây tại thời điểm schedule. Control loop có thể trễ khi control plane bận hoặc controller tạm ngừng. Nếu một lịch bị lỡ, `startingDeadlineSeconds` quyết định cửa sổ thời gian controller còn được phép tạo Job đó.

Nếu trường này không được đặt, controller có thể xem xét các lịch bị lỡ trong khoảng dài hơn; nếu có quá nhiều lịch bị lỡ (trên 100) kể từ lần schedule gần nhất, controller không tạo Job và ghi nhận sự kiện để tránh tạo một lượng lớn công việc dồn dập. Nếu `startingDeadlineSeconds` được đặt, chỉ các lịch trong cửa sổ đó được tính. Giá trị quá nhỏ, đặc biệt dưới chu kỳ kiểm tra của controller, có thể khiến lịch bị bỏ qua.

CronJob có thể tạo Job trùng hoặc bỏ lỡ Job trong một số tình huống hiếm, chẳng hạn controller restart hoặc trạng thái API cập nhật không đúng lúc. Vì vậy, chương trình được CronJob khởi chạy phải idempotent và không dựa vào giả định “mỗi lịch chắc chắn chạy đúng một lần”.

## 8. Tạm dừng và chạy thử CronJob

Có thể tạm ngừng tạo Job mới bằng `spec.suspend: true`. Việc này không tự xóa các Job đang chạy; các Job hiện có tiếp tục theo cấu hình của chúng.

```bash
# Tạm dừng lịch
kubectl patch cronjob nightly-sync -n operations \
  --type=merge -p '{"spec":{"suspend":true}}'

# Bật lại lịch
kubectl patch cronjob nightly-sync -n operations \
  --type=merge -p '{"spec":{"suspend":false}}'

# Tạo Job thủ công từ template CronJob để kiểm tra
kubectl create job nightly-sync-manual \
  --from=cronjob/nightly-sync -n operations
```

Job tạo thủ công là một object riêng và không được xem như lần chạy lịch tự động. Dùng tên khác để tránh nhầm lẫn với Job do CronJob controller tạo.

## 9. Scheduling và tài nguyên cho background jobs

Job Pod được scheduler lập lịch như Pod thông thường. Nếu request CPU/memory quá lớn hoặc có affinity, taint/toleration, topology constraint không phù hợp, Job có thể ở Pending dù tác vụ chưa bắt đầu.

Khi thiết kế batch workload:

- Khai báo CPU/memory requests để scheduler đặt Pod hợp lý.
- Đặt limit phù hợp để một batch task không chiếm toàn bộ node.
- Chọn `parallelism` theo năng lực database, queue, storage và API phụ thuộc.
- Dùng priority thấp hơn workload phục vụ request nếu batch có thể trì hoãn.
- Cân nhắc `activeDeadlineSeconds` để tránh Pod chạy treo vô hạn.
- Theo dõi image pull, volume mount và thời gian chờ scheduler.

Không nên đặt `parallelism` thật lớn chỉ vì có nhiều shard. Một trăm Pod cùng chạy có thể làm database, object storage hoặc API bên ngoài quá tải. Cần giới hạn concurrency ở cả Kubernetes và tầng ứng dụng.

### Dữ liệu đầu vào và kết quả

Job thường đọc dữ liệu từ object storage, database, queue hoặc PVC; kết quả có thể được ghi vào database, object storage hoặc hệ thống báo cáo. Không dựa vào writable layer của container để giữ kết quả sau khi Pod kết thúc.

`emptyDir` phù hợp cho file tạm trong một Pod. Nếu nhiều Pod cần chia sẻ dữ liệu, dùng object storage, database, queue hoặc volume có access mode phù hợp. Nếu Job cần giữ dữ liệu qua lần thử lại hoặc Pod replacement, cần dùng storage bền vững hoặc checkpoint ngoài Pod.

### Job và Service Discovery

Job Pod có thể gọi Service khác trong cluster như một client thông thường. Nhưng bản thân Job thường không cần tạo Service để nhận request từ client. Nếu Job cần được điều khiển hoặc báo tiến độ, có thể gửi trạng thái tới API, queue, database hoặc hệ thống quan sát thay vì giữ một cổng HTTP mở chỉ để Pod tồn tại.

## 10. Job, CronJob và lỗi có thể retry

Retry của Job chỉ hữu ích khi lần thử sau có cơ hội thành công. Phân biệt nguyên nhân:

| Lỗi | Có thể retry? | Hướng xử lý |
| --- | --- | --- |
| API phụ thuộc timeout ngắn | Có, với backoff và timeout tổng | Retry có jitter, giới hạn số lần và giữ idempotency |
| Node tạm thời mất kết nối | Có thể | Để controller tạo Pod thay thế; kiểm tra dữ liệu trung gian |
| Registry tạm thời không truy cập được | Có thể | Kiểm tra registry và để kubelet/controller thử lại theo backoff |
| Tham số command sai | Thường không | Sửa args hoặc manifest trước khi chạy lại |
| Secret/credential thiếu hoặc hết hạn | Không nếu chưa thay đổi credential | Cấp lại credential và cập nhật workload |
| RBAC/IAM bị từ chối | Không nếu quyền không đổi | Cấp đúng quyền tối thiểu hoặc sửa danh tính |
| Dữ liệu đầu vào sai schema | Thường không | Sửa dữ liệu hoặc logic validation; không lặp vô hạn |
| Database quá tải | Có thể, nhưng cần thận trọng | Backoff, giới hạn parallelism và giảm áp lực lên dependency |

Job có thể được tạo lại hoặc chạy lại sau khi sửa lỗi. Tuy nhiên, nếu lần chạy trước đã tạo một phần kết quả, cần có checkpoint hoặc quy trình dọn/đối soát trước khi bắt đầu lại.

## 11. Quan sát và vận hành

Với dịch vụ dài hạn, tập trung vào availability và chất lượng phục vụ. Với Job/CronJob, tập trung vào completion, thời gian chạy, số lần retry và kết quả nghiệp vụ.

| Nhóm | Chỉ số/trạng thái nên theo dõi |
| --- | --- |
| Deployment/service | Desired/available replicas, Pod Ready, request rate, latency, error rate, restart count |
| Job | Active, Succeeded, Failed, thời gian chạy, retry count, exit code và kết quả tác vụ |
| CronJob | LastScheduleTime, LastSuccessfulTime, missed schedule, active Jobs và lịch sử thành công/thất bại |
| Dependency | Queue backlog, database connections, API error rate, storage latency và quota |
| Cluster | Pod Pending, node pressure, image pull, volume attach/mount và tài nguyên allocatable |

Các lệnh thường dùng:

```bash
# Quan sát dịch vụ dài hạn
kubectl get deployments,pods,services -n commerce
kubectl rollout status deployment/catalog-api -n commerce

# Quan sát Job
kubectl get jobs,pods -n operations
kubectl describe job daily-report -n operations
kubectl logs job/daily-report -n operations

# Quan sát CronJob và lịch chạy
kubectl get cronjobs -n operations
kubectl describe cronjob nightly-sync -n operations
kubectl get jobs -n operations --sort-by=.metadata.creationTimestamp

# Xem sự kiện namespace
kubectl get events -n operations --sort-by=.metadata.creationTimestamp
```

Log của Pod Job có thể bị mất khi Pod/Job được dọn. Với tác vụ quan trọng, gửi log và kết quả tới hệ thống lưu trữ tập trung; không phụ thuộc vào việc giữ Pod vô thời hạn để tra cứu.

## 12. Những nhầm lẫn thường gặp

- **Kubernetes Service giữ server chạy liên tục:** không đúng. Service chỉ cung cấp endpoint mạng; Deployment hoặc controller khác quản lý Pod.
- **Job là Deployment có một replica:** không đúng. Job có điều kiện hoàn tất và retry; Deployment duy trì số replica chạy liên tục.
- **Container exit code `0` luôn khiến Pod bị xóa ngay:** Job có thể ghi nhận completion; Pod/Job object vẫn được giữ để quan sát theo chính sách cleanup.
- **Job luôn chạy đúng một lần:** không đúng. Retry, node failure hoặc CronJob scheduling có thể khiến code chạy lại; ứng dụng cần idempotency.
- **`backoffLimit` là thời gian tối đa:** không đúng. Nó giới hạn số lần thất bại; `activeDeadlineSeconds` giới hạn thời gian hoạt động tổng thể.
- **`parallelism` là số completion cần đạt:** không đúng. `parallelism` giới hạn số Pod chạy đồng thời; `completions` là số lần thành công cần đạt.
- **CronJob bảo đảm lịch chạy chính xác và duy nhất:** không đúng. Controller có thể trễ, bỏ lỡ hoặc tạo Job trùng trong một số tình huống.
- **`Forbid` sẽ tự chạy bù mọi lịch đã bỏ qua:** không đúng. Nó bỏ qua lịch mới khi Job trước còn chạy; missed schedule chịu giới hạn và quy tắc deadline.
- **Xóa Job là cách duy nhất để dừng CronJob:** không đúng. Dùng `suspend` để ngừng tạo Job mới; xử lý Job đang chạy riêng.
- **Tăng parallelism luôn rút ngắn thời gian:** không đúng. Dependency có thể quá tải, scheduler thiếu capacity hoặc lock contention làm tổng thời gian tăng.
- **Kết quả ghi trong container filesystem sẽ còn sau khi Job kết thúc:** không đúng. Cần ghi vào hệ thống lưu trữ phù hợp trước khi Pod bị dọn.

## Tự kiểm tra

**Tình huống 1:** Một API cần luôn có ba bản sao sẵn sàng nhận request. Nên dùng Deployment, Job hay CronJob? Vì sao cần thêm Kubernetes Service?

**Tình huống 2:** Một tác vụ cần xử lý 50 shard, tối đa 5 shard chạy cùng lúc. Hãy chọn `completions`, `parallelism` và giải thích điều kiện Job hoàn tất.

**Tình huống 3:** Job thất bại ba lần với cùng lỗi `Forbidden`. Vì sao tăng `backoffLimit` không giải quyết được vấn đề? Cần kiểm tra điều gì?

**Tình huống 4:** CronJob chạy mỗi 10 phút, nhưng lần chạy trước kéo dài 25 phút. Hãy so sánh hành vi của `Allow`, `Forbid` và `Replace`.

**Tình huống 5:** Một CronJob gửi email hàng ngày. Controller có thể tạo Job trùng trong một tình huống hiếm. Làm thế nào tránh gửi cùng email hai lần?

**Tình huống 6:** Job đã Complete nhưng cần giữ log và kết quả trong 30 ngày. Có nên chỉ dựa vào `ttlSecondsAfterFinished` không?

Gợi ý trả lời:

1. Dùng Deployment với `replicas: 3` để duy trì tiến trình dài hạn. Kubernetes Service cung cấp địa chỉ ổn định và chọn endpoint Ready cho client.
2. Dùng `completions: 50`, `parallelism: 5`. Job cần đạt 50 lần hoàn tất thành công và không chạy quá 5 Pod đồng thời.
3. `Forbidden` là lỗi quyền xác định; retry cùng ServiceAccount không đổi kết quả. Kiểm tra danh tính Pod, Role/RoleBinding, namespace, API resource và verb cần thiết.
4. `Allow` tạo Job mới chồng lấn; `Forbid` bỏ qua lịch mới khi Job trước còn chạy; `Replace` kết thúc Job cũ rồi tạo Job mới. Chọn theo việc tác vụ có an toàn khi chồng lấn hoặc bị ngắt hay không.
5. Dùng idempotency key hoặc bảng ghi nhận lần gửi theo ngày/người nhận, transaction/outbox và kiểm tra trạng thái trước khi gửi. Không dựa vào giả định CronJob chạy đúng một lần.
6. Không. TTL chỉ dọn object Job/Pod; log và kết quả cần được chuyển tới hệ thống lưu trữ có retention 30 ngày trước khi cleanup.

Hãy chọn controller theo điều kiện hoàn tất của công việc. Dịch vụ dài hạn cần được duy trì và có thể nhận traffic; Job cần kết thúc khi hoàn thành; CronJob tạo Job theo lịch. Kết hợp retry có giới hạn, deadline, concurrency phù hợp, idempotency và lưu kết quả bên ngoài Pod để background task vận hành an toàn.
