# Phân biệt lịch kích hoạt với bảo đảm công việc thực sự đã chạy

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, tác vụ nền thường được kích hoạt theo lịch hoặc chạy một lần để xử lý dữ liệu, tổng hợp báo cáo, đồng bộ hệ thống và bảo trì. Kubernetes CronJob giúp tạo Job theo lịch; Job quản lý Pod thực hiện công việc. Tuy nhiên, một mốc lịch đã đến không có nghĩa Job đã được tạo, Pod đã chạy hoặc nghiệp vụ đã hoàn tất thành công.

Muốn vận hành đáng tin cậy, cần theo dõi toàn bộ chuỗi: lịch dự kiến, CronJob controller tạo Job, Job controller tạo Pod, scheduler đặt Pod lên node, container chạy, tiến trình kết thúc và kết quả nghiệp vụ được ghi nhận. Mỗi bước có thể chậm, thất bại hoặc được thử lại. Vì vậy, cần kết hợp cấu hình deadline, retry, concurrency, idempotency và monitoring để phát hiện công việc bị bỏ lỡ hoặc chạy trùng.

## 1. Lịch kích hoạt không phải là bằng chứng hoàn thành

Một lịch như mỗi ngày lúc 02:00 chỉ mô tả thời điểm hệ thống nên bắt đầu tạo một lần chạy. Lịch không bảo đảm rằng:

- CronJob controller đang hoạt động và quan sát lịch đúng lúc.
- Kubernetes API server chấp nhận việc tạo Job.
- Job controller tạo được Pod.
- Scheduler tìm được node đủ tài nguyên và thỏa ràng buộc.
- Kubelet tải image, mount volume và khởi động container thành công.
- Process hoàn tất trước deadline và trả exit code thành công.
- Dữ liệu hoặc side effect nghiệp vụ đã được commit ở hệ thống đích.

Do đó, cần phân biệt các mốc sau:

| Mốc | Ý nghĩa | Bằng chứng cần quan sát |
|---|---|---|
| Scheduled time | Thời điểm theo cron expression | Lịch cấu hình và timezone |
| Job created | CronJob controller đã tạo Job | Job object, creationTimestamp, ownerReference |
| Pod created | Job controller đã tạo Pod | Pod object, Job status |
| Pod started | Container đã được khởi chạy | Pod conditions, container state, logs |
| Process completed | Tiến trình kết thúc | Exit code, Job Complete/Failed condition |
| Business completed | Kết quả nghiệp vụ được ghi nhận bền vững | Record, checkpoint, transaction hoặc xác nhận từ hệ thống đích |

Ví dụ, CronJob đã tạo Job lúc 02:00 nhưng Pod Pending tới 02:25 vì cluster thiếu CPU. Lịch đã được kích hoạt và Job object tồn tại, nhưng công việc chưa thực sự bắt đầu lúc 02:00. Một trường hợp khác, container thoát mã 0 nhưng dữ liệu chưa được ghi vào database do ứng dụng nuốt lỗi hoặc xác nhận quá sớm; Job Complete không nhất thiết chứng minh toàn bộ mục tiêu nghiệp vụ đã đạt.

## 2. CronJob, Job và Pod có trách nhiệm khác nhau

- **CronJob:** mô tả lịch chạy và chính sách tạo Job. CronJob controller kiểm tra lịch và tạo Job tương ứng.
- **Job:** theo dõi việc hoàn thành một tác vụ hữu hạn. Job controller tạo Pod, theo dõi thành công/thất bại và áp dụng retry policy.
- **Pod:** nơi container thực thi chương trình. Kubelet và container runtime khởi chạy, giám sát container trên node.
- **Ứng dụng:** thực hiện nghiệp vụ, quản lý transaction, idempotency và ghi nhận kết quả.

~~~~mermaid
flowchart TD
    A[Cron schedule đến hạn] --> B[CronJob controller]
    B --> C{Tạo Job thành công?}
    C -->|Không| X[Không có Job / lịch bị bỏ lỡ]
    C -->|Có| D[Job object]
    D --> E[Job controller tạo Pod]
    E --> F[Scheduler chọn node]
    F --> G[Kubelet khởi chạy container]
    G --> H[Process thực thi]
    H --> I{Exit code và Job condition}
    I -->|Thất bại| J[Retry theo Job policy]
    J --> E
    I -->|Thành công| K[Job Complete]
    K --> L[Kiểm tra kết quả nghiệp vụ]
    L --> M[Đánh dấu công việc đã hoàn tất]
~~~~

Các controller hoạt động bất đồng bộ. Việc tạo CronJob object không tạo Job ngay lập tức; Job object không có nghĩa Pod đã chạy; Pod Running không có nghĩa process đã hoàn tất. Cần kiểm tra đúng tầng khi điều tra sự cố.

## 3. Khai báo CronJob cơ bản

Ví dụ sau chạy tác vụ tổng hợp báo cáo hằng ngày lúc 02:15 theo UTC:

~~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-report
  namespace: analytics
spec:
  schedule: "15 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  suspend: false
  jobTemplate:
    spec:
      completions: 1
      parallelism: 1
      backoffLimit: 3
      activeDeadlineSeconds: 1800
      ttlSecondsAfterFinished: 86400
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: ghcr.io/example/report-worker:1.4.0
              args:
                - run-daily-report
              resources:
                requests:
                  cpu: 250m
                  memory: 256Mi
                limits:
                  cpu: "1"
                  memory: 512Mi
~~~~

Các trường chính:

- schedule: cron expression xác định thời điểm dự kiến.
- timeZone: timezone dùng để diễn giải lịch; dùng tên timezone IANA như Etc/UTC hoặc Asia/Ho_Chi_Minh.
- concurrencyPolicy: cách xử lý khi lần chạy trước vẫn còn active.
- startingDeadlineSeconds: cửa sổ cho phép bắt đầu một lịch đã bị lỡ.
- suspend: tạm ngừng tạo Job mới theo lịch.
- backoffLimit: số lần Job được phép thử lại khi thất bại theo cơ chế Job.
- activeDeadlineSeconds: giới hạn tổng thời gian Job được phép hoạt động.
- completions/parallelism: số lần hoàn thành cần có và mức chạy song song.
- ttlSecondsAfterFinished: thời gian chờ trước khi TTL controller xóa Job đã kết thúc.

Các giá trị chỉ là ví dụ. Deadline, retry và tài nguyên phải được chọn theo thời gian xử lý thực tế, khả năng phục hồi và chi phí chạy lại của nghiệp vụ.

## 4. Hiểu cron expression và timezone

Cron expression phổ biến gồm năm trường:

~~~~text
┌──────── phút (0-59)
│ ┌────── giờ (0-23)
│ │ ┌──── ngày trong tháng (1-31)
│ │ │ ┌── tháng (1-12)
│ │ │ │ ┌ ngày trong tuần (0-6, tùy cách biểu diễn)
│ │ │ │ │
* * * * *
~~~~

Ví dụ:

| Schedule | Ý nghĩa |
|---|---|
| 0 * * * * | Đầu mỗi giờ |
| */15 * * * * | Mỗi 15 phút |
| 30 1 * * * | Mỗi ngày lúc 01:30 |
| 0 3 * * 1 | Thứ Hai lúc 03:00 |
| 0 0 1 * * | Ngày đầu mỗi tháng lúc 00:00 |

Nếu không chỉ định timeZone, lịch được diễn giải theo timezone của kube-controller-manager. Nên khai báo rõ timezone để tránh phụ thuộc cấu hình control plane. Trường timeZone của CronJob được hỗ trợ ổn định từ Kubernetes 1.27. Không nhúng TZ hoặc CRON_TZ vào cron expression; hãy dùng trường timeZone.

Với lịch theo giờ địa phương, cần cân nhắc chuyển đổi giờ mùa hè ở những khu vực có DST. Một mốc giờ địa phương có thể không tồn tại hoặc lặp lại khi đồng hồ chuyển đổi. Với tác vụ tài chính hoặc đối soát, lưu timestamp UTC và xác định rõ quy tắc nghiệp vụ theo múi giờ.

## 5. CronJob controller không phải bộ hẹn giờ thời gian thực

CronJob controller định kỳ kiểm tra những lịch đã đến hạn và tạo Job. Nó không đảm bảo Job object xuất hiện chính xác tại giây được ghi trong cron expression. Controller có thể kiểm tra theo chu kỳ, API có thể chậm và cluster có thể bận.

Trong vận hành, có thể có độ trễ giữa scheduled time và creationTimestamp của Job. Độ trễ tiếp theo xuất hiện giữa Job creation và Pod start, rồi giữa Pod start và business completion. Nếu yêu cầu thời gian chính xác tới từng giây hoặc cần bảo đảm không bỏ lỡ từng event, CronJob không nên là cơ chế duy nhất; cần một scheduler/queue có semantics phù hợp và cơ chế đối soát.

CronJob controller kiểm tra khoảng mỗi 10 giây. Nếu startingDeadlineSeconds nhỏ hơn 10 giây, lịch có thể không được controller quan sát và tạo Job như mong muốn. Không nên đặt deadline quá ngắn nếu yêu cầu thực tế cho phép độ trễ lớn hơn.

## 6. startingDeadlineSeconds và missed schedules

startingDeadlineSeconds quy định cửa sổ thời gian để bắt đầu một lịch đã bị lỡ. Nếu controller phát hiện lịch đã quá hạn hơn giá trị này, lần chạy đó bị bỏ qua thay vì tạo Job muộn.

Ví dụ:

- Lịch dự kiến lúc 02:00.
- startingDeadlineSeconds là 600 giây.
- Controller có thể tạo Job muộn nếu phát hiện lịch trong khoảng 10 phút sau 02:00.
- Nếu tới 02:15 mới phát hiện, lịch 02:00 đã quá cửa sổ và bị bỏ qua.

Nếu không cấu hình startingDeadlineSeconds, CronJob controller tính các lịch bị lỡ từ lần kiểm tra trước hoặc từ lịch gần nhất tùy trạng thái. Nếu số lịch bị lỡ vượt quá 100 trong một lần tính, controller không tạo Job và ghi sự kiện cảnh báo về quá nhiều missed schedules. Đây là một lý do cần theo dõi missed schedule và không để CronJob bị suspend hoặc controller ngừng hoạt động quá lâu mà không có kế hoạch catch-up.

startingDeadlineSeconds không phải thời gian tối đa để Job hoàn thành. Nó chỉ kiểm soát việc bắt đầu một lần chạy đã lỡ. activeDeadlineSeconds mới giới hạn thời gian Job hoạt động sau khi đã được tạo.

## 7. Concurrency policy: Allow, Forbid và Replace

Nếu một Job kéo dài hơn khoảng cách giữa hai lần schedule, CronJob cần quyết định có cho phép lần chạy mới bắt đầu hay không.

| Chính sách | Hành vi | Khi phù hợp | Rủi ro |
|---|---|---|---|
| Allow | Cho phép nhiều Job cùng active | Các lần chạy độc lập, có thể chạy song song | Tranh chấp dữ liệu, tải tăng, xử lý trùng |
| Forbid | Không tạo Job mới nếu Job trước cùng CronJob còn active | Tác vụ cần tuần tự hoặc không được chồng lấn | Lịch tiếp theo bị bỏ qua trong khi Job cũ còn chạy |
| Replace | Xóa Job đang active và tạo Job mới cho lịch hiện tại | Chỉ dùng khi lần chạy cũ có thể bị dừng an toàn | Job cũ có thể bị ngắt giữa transaction hoặc side effect |

concurrencyPolicy chỉ điều khiển các Job được tạo bởi cùng CronJob. Nó không ngăn hai CronJob khác nhau hoặc một Job thủ công chạy đồng thời cùng thao tác trên dữ liệu.

Forbid không xếp hàng các lần chạy bị bỏ qua để chạy bù sau khi Job cũ hoàn tất. Nếu cần bảo đảm mỗi kỳ đều được xử lý, hãy lưu kỳ cần xử lý trong database/queue và có worker đối soát, thay vì dựa vào lịch CronJob như một hàng đợi.

Replace yêu cầu ứng dụng xử lý shutdown và transaction an toàn. Xóa Job không bảo đảm process đã ngừng ngay tức thì ở mọi node, đặc biệt khi node mất liên lạc hoặc Pod đang terminating.

## 8. Job tạo Pod và theo dõi kết quả

Job thường dùng completions và parallelism:

- completions: số lần hoàn thành thành công cần đạt.
- parallelism: số Pod có thể chạy đồng thời để đạt mục tiêu.
- backoffLimit: số lần thất bại được phép trước khi Job bị đánh dấu Failed theo retry policy.
- activeDeadlineSeconds: deadline tổng cho Job.

Với một tác vụ duy nhất, completions và parallelism thường là 1. Với xử lý batch chia shard, có thể dùng nhiều completions và parallelism lớn hơn. Nếu dùng completionMode Indexed, mỗi Pod nhận một chỉ số completion; ứng dụng có thể xử lý shard tương ứng.

Job Complete cho biết controller xác định đủ số completion thành công. Job Failed cho biết Job đã vượt điều kiện thất bại hoặc deadline. Trạng thái Job không tự xác minh dữ liệu bên ngoài đã chính xác; ứng dụng phải chỉ đánh dấu completion sau khi commit kết quả.

## 9. Retry, restartPolicy và backoffLimit

Khi container hoặc Pod thất bại, Job có thể thử lại. Pod template của Job thường dùng restartPolicy Never hoặc OnFailure:

| restartPolicy | Cách xử lý |
|---|---|
| Never | Container kết thúc thì Pod kết thúc; Job controller có thể tạo Pod khác để retry |
| OnFailure | Kubelet có thể restart container trong cùng Pod; Job controller vẫn theo dõi số lần thất bại |

backoffLimit mặc định của Job là 6 nếu không khai báo. Thời gian chờ retry tăng theo backoff và có giới hạn. Khi số lần thất bại vượt giới hạn, Job có thể chuyển sang Failed.

Retry hữu ích cho lỗi tạm thời như timeout mạng hoặc dependency restart, nhưng có thể làm lỗi nặng hơn nếu mọi Pod retry đồng thời. Ứng dụng nên dùng exponential backoff có jitter khi tự retry, đặt timeout cho từng request và phân loại lỗi retryable/non-retryable.

Không retry vô hạn với lỗi dữ liệu hoặc cấu hình như schema không hợp lệ, credential sai hoặc input không thể xử lý. Những lỗi này cần alert và xử lý thủ công hoặc đưa bản ghi lỗi vào dead-letter/quarantine.

## 10. activeDeadlineSeconds và thời gian xử lý

activeDeadlineSeconds giới hạn tổng thời gian Job được phép hoạt động. Khi vượt deadline, Job bị đánh dấu thất bại và các Pod đang chạy được kết thúc theo cơ chế của controller.

Ví dụ, tác vụ đối soát bình thường hoàn tất trong 8 phút, p99 là 15 phút. Đặt deadline 30 phút có thể cho phép retry và biến động tải, nhưng vẫn ngăn Job treo vô hạn. Cần đo thời gian thực tế và chọn deadline có headroom.

Không nhầm:

- startingDeadlineSeconds: thời gian tối đa để bắt đầu một schedule đã lỡ.
- activeDeadlineSeconds: tổng thời gian Job được hoạt động sau khi tạo.
- terminationGracePeriodSeconds: thời gian Pod được phép shutdown êm trước khi bị cưỡng chế kết thúc.
- timeout ở client/API: thời gian chờ một thao tác cụ thể.

Các giới hạn này tác động ở những tầng khác nhau. Deadline của Job không tự rollback transaction đã commit trước đó.

## 11. Exactly-once không được bảo đảm chỉ nhờ CronJob

CronJob được thiết kế để tạo Job theo lịch, nhưng trong một số tình huống controller có thể tạo hai Job cho một lần chạy hoặc bỏ lỡ một lần chạy. Vì vậy, tài liệu Kubernetes khuyến nghị thiết kế công việc sao cho idempotent.

Một thao tác idempotent có thể được thực hiện nhiều lần nhưng kết quả cuối cùng tương đương thực hiện một lần. Ví dụ, cập nhật trạng thái một kỳ báo cáo theo khóa duy nhất thay vì cộng thêm một khoản tiền mỗi lần chạy.

Không nên dựa vào tên Job để bảo đảm duy nhất. Cần có khóa nghiệp vụ xác định kỳ xử lý, ví dụ:

- report:2026-12-02
- invoice-close:tenant-42:2026-12
- sync:source-A:checkpoint-1842

Ứng dụng có thể ghi một execution record với unique constraint trong database. Trước khi xử lý, kiểm tra kỳ đó đã Complete chưa; khi bắt đầu, lấy lease/lock có thời hạn; sau khi commit, đánh dấu hoàn tất. Nếu process chết giữa các bước, lần chạy tiếp theo có thể tiếp tục hoặc đối soát dựa trên checkpoint.

Idempotency cần bao phủ side effect bên ngoài. Nếu gửi email, gọi API thanh toán hoặc tạo resource cloud, dùng idempotency key do hệ thống đích hỗ trợ hoặc lưu kết quả thao tác để tránh tạo trùng.

## 12. Tách trạng thái kỹ thuật và trạng thái nghiệp vụ

Một Job có thể Complete nhưng nghiệp vụ chưa đạt mục tiêu nếu process chỉ xác nhận sai hoặc kết thúc trước khi side effect bền vững. Ngược lại, process có thể đã commit kết quả nhưng Pod mất kết nối trước khi Job controller ghi nhận thành công; lần retry có thể chạy lại.

Nên lưu execution ledger riêng:

| Trường | Ý nghĩa |
|---|---|
| task_key | Khóa duy nhất cho kỳ hoặc đơn vị công việc |
| scheduled_for | Mốc lịch dự kiến, lưu dưới dạng timestamp có timezone rõ ràng |
| started_at | Thời điểm worker thực sự bắt đầu |
| completed_at | Thời điểm kết quả nghiệp vụ được xác nhận |
| status | Pending, Running, Succeeded, Failed hoặc trạng thái nghiệp vụ tương ứng |
| attempt | Số lần thử |
| checkpoint | Vị trí xử lý đã commit |
| result_ref | ID hoặc tham chiếu kết quả bền vững |
| error_code | Mã lỗi đã chuẩn hóa, không chứa secret |

Ledger cho phép phát hiện lịch chưa có Job, Job chưa bắt đầu, Job chạy quá lâu hoặc Job đã Complete nhưng thiếu business record. Đây là lớp bằng chứng cần thiết khi lịch chạy gắn với SLA hoặc nghiệp vụ tài chính.

## 13. Xử lý từng kỳ bằng khóa idempotency

Ví dụ một tác vụ đóng sổ ngày. CronJob có thể tạo Job tên khác nhau ở các lần thử, nhưng khóa nghiệp vụ luôn là ngày cần đóng sổ.

~~~~text
task_key = daily-close:2026-12-02

BEGIN TRANSACTION
  Tạo execution record với task_key duy nhất
  Nếu task_key đã SUCCEEDED:
      trả kết quả đã có, không thực hiện lại
  Đọc dữ liệu nguồn cho kỳ 2026-12-02
  Tính kết quả đóng sổ
  Ghi kết quả và checkpoint
  Đánh dấu execution record SUCCEEDED
COMMIT
~~~~

Unique constraint bảo vệ trước hai Job cùng bắt đầu gần như đồng thời. Transaction bảo đảm kết quả và trạng thái hoàn thành được commit cùng nhau nếu cùng nằm trong một database. Với side effect ngoài transaction, cần outbox/inbox, idempotency key hoặc quy trình reconcile.

Nếu một Job xử lý nhiều tenant hoặc nhiều partition, có thể tạo khóa riêng cho từng đơn vị để retry phần thất bại mà không lặp toàn bộ batch.

## 14. Suspend và chạy bù thủ công

Đặt spec.suspend thành true sẽ tạm dừng việc CronJob tạo Job mới. Các Job đang chạy không tự động bị dừng chỉ vì CronJob được suspend. Những lịch phát sinh trong thời gian suspend được tính là missed schedules.

Khi bật lại, CronJob controller có thể tạo Job cho lịch bị lỡ nếu lịch nằm trong cửa sổ startingDeadlineSeconds; nếu không, lịch có thể bị bỏ qua. Nếu có quá nhiều missed schedules, controller có thể không tạo Job như mong muốn. Vì vậy, trước khi resume cần xác định có nên chạy bù, chạy một Job tổng hợp hay bỏ qua các kỳ đã hết hạn.

Có thể tạo Job thủ công từ template của CronJob:

~~~~bash
kubectl create job daily-report-manual-20261202 \
  --from=cronjob/daily-report -n analytics
~~~~

Job thủ công là một Job riêng; nó không sửa lại lịch CronJob và không tự đánh dấu lịch đã được xử lý trong execution ledger. Trước khi chạy bù, cần kiểm tra task_key để tránh xử lý trùng kỳ.

## 15. Lưu giữ Job và dọn dẹp lịch sử

CronJob có hai trường giới hạn lịch sử:

- successfulJobsHistoryLimit: số Job thành công cũ được giữ lại; mặc định thường là 3.
- failedJobsHistoryLimit: số Job thất bại cũ được giữ lại; mặc định thường là 1.

TTL-after-finished controller có thể xóa Job sau một khoảng thời gian kể từ khi Job hoàn tất, dùng ttlSecondsAfterFinished. Hai cơ chế có thể cùng được cấu hình; TTL ngắn có thể xóa Job trước khi history limit giữ được nhiều bản ghi như mong đợi.

Không nên xóa Job quá sớm nếu cần điều tra hoặc đối soát. Hãy lưu log, execution ledger, metrics và result reference ở nơi bền vững trước khi Job bị dọn. Job object không nên là nơi lưu duy nhất kết quả nghiệp vụ.

## 16. Resource requests, quota và scheduling

Job tạo Pod như workload khác. Pod có thể Pending nếu node không đủ CPU/memory, ResourceQuota hết, taint không được toleration, affinity không phù hợp hoặc volume không thể mount.

Với nhiều CronJob cùng chạy vào đầu giờ, tải batch có thể tạo burst lớn trên cluster và database. Nên:

- Khai báo requests/limits dựa trên đo đạc.
- Phân tán lịch để tránh nhiều batch nặng bắt đầu cùng phút.
- Đặt parallelism phù hợp với khả năng database/broker.
- Giới hạn số Job đồng thời bằng concurrencyPolicy hoặc cơ chế queue.
- Dùng PriorityClass có chủ đích nếu tác vụ có mức ưu tiên khác nhau.
- Theo dõi Pod Pending, scheduling latency và resource quota.

Tăng parallelism không nhất thiết làm batch hoàn tất nhanh hơn. Nếu database là bottleneck, nhiều Pod hơn có thể làm connection contention, lock contention và latency tăng.

## 17. Timezone, daylight saving và thời điểm nghiệp vụ

Lịch chạy theo UTC thường dễ đối soát giữa nhiều cluster. Nếu nghiệp vụ yêu cầu giờ địa phương, khai báo timeZone rõ ràng và lưu scheduled_for dưới dạng timestamp có offset/UTC. Không dùng thời điểm Pod start làm đại diện cho kỳ nghiệp vụ; Pod có thể bắt đầu muộn.

Ví dụ, báo cáo doanh thu ngày theo giờ Việt Nam cần xác định kỳ ngày bắt đầu/kết thúc theo Asia/Ho_Chi_Minh. Nếu CronJob chạy lúc 02:15 UTC, giờ địa phương tương ứng khác 02:15. Hãy xác định rõ timezone của schedule và timezone dùng để truy vấn dữ liệu, tránh lệch ngày khi chuyển đổi.

Đối với lịch theo tháng hoặc cuối tháng, không nên giả định mọi tháng có cùng số ngày. Cron expression cần được kiểm tra cho tháng ngắn, năm nhuận và ngày trong tuần. Với nghiệp vụ phức tạp như ngày làm việc cuối tháng hoặc ngày lễ, một scheduler nghiệp vụ có calendar riêng có thể phù hợp hơn cron expression.

## 18. Observability: chứng minh lịch đã chạy và kết quả đã xong

Nên theo dõi ít nhất bốn lớp:

| Lớp | Tín hiệu | Phát hiện |
|---|---|---|
| CronJob | schedule, suspend, lastScheduleTime, lastSuccessfulTime | Không tạo Job đúng lịch hoặc lâu chưa có lần thành công |
| Job | active, succeeded, failed, conditions, startTime, completionTime | Job chưa hoàn thành, vượt deadline hoặc retry nhiều |
| Pod/container | Pending, Waiting, restarts, exit code, logs, node | Scheduling, image pull, mount hoặc process failure |
| Nghiệp vụ | execution ledger, checkpoint, result count, external confirmation | Job kỹ thuật xong nhưng nghiệp vụ chưa hoàn tất hoặc bị trùng |

CronJob status.lastScheduleTime cho biết lần lịch gần nhất được xử lý để tạo Job; lastSuccessfulTime cho biết thời điểm thành công gần nhất được controller ghi nhận. Hai trường này không thay thế việc kiểm tra execution ledger của ứng dụng.

Alert hữu ích:

- Đã qua expected schedule cộng grace period nhưng chưa có Job mới.
- lastSuccessfulTime cũ hơn SLA của tác vụ.
- Job active lâu hơn ngưỡng bình thường.
- Job Failed hoặc số retry tăng bất thường.
- Pod Pending hoặc ImagePullBackOff kéo dài.
- Execution ledger ở Running quá lâu hoặc không có checkpoint mới.
- Kết quả nghiệp vụ thiếu, trùng hoặc sai số lượng.

Metric cần có nhãn task name, environment và version; tránh đưa dữ liệu nhạy cảm hoặc task_key có cardinality quá cao vào label. Chi tiết execution nên được ghi trong log có correlation ID.

## 19. Chẩn đoán khi lịch đến nhưng không có kết quả

Điều tra theo thứ tự từ lịch tới nghiệp vụ:

1. **Cron expression/timezone:** schedule có đúng giờ và ngày cần chạy không?
2. **CronJob state:** CronJob có suspend không; lastScheduleTime và lastSuccessfulTime là khi nào?
3. **Missed schedule:** startingDeadlineSeconds có hết hạn không; có quá nhiều lịch bị lỡ không?
4. **Concurrency:** Job trước có còn active và concurrencyPolicy là Forbid không?
5. **Job creation:** có Job object mới không; ownerReference có trỏ tới CronJob không?
6. **Pod creation/scheduling:** Job có Pod không; Pod Pending vì tài nguyên, quota, affinity hoặc volume?
7. **Container startup:** image pull, secret, config, init container và mount có thành công không?
8. **Process execution:** exit code, log và retry count nói gì?
9. **Job condition:** Job Complete hay Failed; có vượt activeDeadlineSeconds hoặc backoffLimit không?
10. **Business result:** execution ledger, transaction và hệ thống đích xác nhận kỳ đó đã hoàn tất chưa?

Các lệnh cơ bản:

~~~~bash
# Xem lịch và trạng thái CronJob
kubectl get cronjob daily-report -n analytics
kubectl describe cronjob daily-report -n analytics

# Xem các Job được tạo gần đây
kubectl get jobs -n analytics --sort-by=.metadata.creationTimestamp

# Xem chi tiết một Job
kubectl describe job <job-name> -n analytics

# Xem Pod thuộc Job
kubectl get pods -n analytics -l job-name=<job-name> -o wide

# Xem log container
kubectl logs <pod-name> -n analytics

# Xem log lần chạy trước nếu container đã restart
kubectl logs <pod-name> -n analytics --previous

# Xem Events trong namespace
kubectl get events -n analytics --sort-by=.lastTimestamp

# Tạo một lần chạy thủ công sau khi kiểm tra idempotency key
kubectl create job daily-report-manual-20261202 \
  --from=cronjob/daily-report -n analytics
~~~~

Không chỉ nhìn lastScheduleTime rồi kết luận công việc đã chạy thành công. Hãy nối CronJob với Job, Job với Pod và Pod với execution record bằng ownerReference, label, log correlation ID và task_key.

## 20. Tình huống: Job được tạo nhưng chưa thực thi

Một CronJob chạy lúc 02:00. Lúc 02:01, Job object xuất hiện; lúc 02:20 Pod vẫn Pending vì namespace hết quota CPU. CronJob đã tạo Job, nhưng ứng dụng chưa bắt đầu. Nếu alert chỉ kiểm tra Job tồn tại, hệ thống sẽ báo thành công giả.

Khi quota được giải phóng lúc 02:30, scheduler có thể đặt Pod lên node và container bắt đầu. Ứng dụng chạy 12 phút, commit kết quả lúc 02:42 rồi thoát mã 0. Job chuyển Complete sau khi controller quan sát Pod thành công. Execution ledger ghi completed_at là 02:42 và task_key của kỳ báo cáo.

Trong ví dụ này có bốn thời điểm khác nhau: scheduled 02:00, Job created 02:01, process started 02:30 và business completed 02:42. Nếu SLA yêu cầu hoàn tất trước 02:15, tác vụ đã vi phạm SLA dù CronJob và Job cuối cùng đều Complete. Cần alert theo thời gian hoàn tất nghiệp vụ, không chỉ theo trạng thái Kubernetes.

## 21. Tình huống: một kỳ chạy hai lần

Giả sử controller hoặc thao tác vận hành dẫn tới hai Job cho cùng kỳ ngày. Nếu ứng dụng thực hiện lệnh cộng doanh thu vào tổng tháng mỗi lần chạy, dữ liệu có thể bị cộng hai lần.

Thiết kế an toàn hơn:

- Dùng task_key duy nhất cho kỳ báo cáo.
- Lưu execution record với unique constraint.
- Tính kết quả từ dữ liệu nguồn theo cửa sổ thời gian xác định.
- Ghi kết quả bằng upsert/replace theo task_key thay vì cộng dồn không kiểm soát.
- Với side effect ngoài database, truyền idempotency key tới hệ thống đích.
- Sau khi xử lý, đối soát số bản ghi và tổng kiểm tra.

concurrencyPolicy Forbid giảm khả năng hai Job cùng CronJob overlap, nhưng không thay thế idempotency. Một Job có thể bị chạy thủ công, một Job khác có thể đến từ CronJob khác hoặc process cũ có thể tiếp tục trong tình huống node partition.

## 22. Thiết kế tác vụ có thể chạy lại an toàn

Một tác vụ nền đáng tin cậy nên có các thuộc tính:

- **Idempotent:** chạy lại cùng task_key không tạo side effect trùng.
- **Checkpointed:** lưu tiến độ theo lô hoặc partition để tiếp tục sau lỗi.
- **Bounded:** có timeout cho request, deadline cho Job và giới hạn concurrency.
- **Retry-aware:** chỉ retry lỗi tạm thời; lỗi dữ liệu/config được phân loại riêng.
- **Observable:** ghi start, attempt, checkpoint, completion và error code.
- **Recoverable:** có cách chạy bù, resume hoặc reconcile sau khi bỏ lỡ lịch.
- **Auditable:** có thể chứng minh kỳ nào đã xử lý, bởi phiên bản nào và kết quả nào.

Nếu xử lý batch lớn, nên chia thành các đơn vị độc lập có khóa duy nhất. Một Job có thể xử lý nhiều partition song song, nhưng cần xác định cách tổng hợp kết quả và chỉ đánh dấu batch hoàn tất khi tất cả partition cần thiết đã thành công.

## 23. Bảo mật và quyền của tác vụ nền

Job/CronJob chạy với ServiceAccount giống Pod thông thường. Chỉ cấp quyền API Kubernetes cần thiết; nếu tác vụ chỉ truy vấn database bên ngoài, không cần quyền đọc toàn bộ Secret hoặc list Pod.

Các nguyên tắc:

- Dùng ServiceAccount riêng cho từng nhóm tác vụ.
- RBAC least privilege theo namespace và resource cụ thể.
- Lấy credential từ Secret manager hoặc Kubernetes Secret theo chính sách.
- Không in token, password hoặc connection string vào log.
- Đặt resource requests/limits để batch không chiếm hết node.
- Dùng NetworkPolicy giới hạn đích kết nối nếu phù hợp.
- Ghi audit cho thao tác tạo Job thủ công hoặc thay đổi lịch.
- Kiểm soát ai được sửa CronJob vì quyền thay Pod template có thể cho phép chạy image hoặc command tùy ý.

## 24. Checklist vận hành CronJob

- Cron expression và timezone đã được xác nhận với chủ sở hữu nghiệp vụ chưa?
- Có xác định grace period và SLA hoàn tất, không chỉ SLA tạo Job không?
- startingDeadlineSeconds phù hợp với mức trễ chấp nhận được không?
- concurrencyPolicy có phù hợp với khả năng chạy song song và tính idempotent không?
- backoffLimit và activeDeadlineSeconds có dựa trên thời gian xử lý thực tế không?
- Job có resource requests/limits và quota đủ không?
- Ứng dụng có idempotency key, checkpoint và xử lý retry không?
- Có execution ledger hoặc bằng chứng nghiệp vụ bền vững không?
- Có alert khi thiếu Job, Job Pending lâu, Failed hoặc business result quá hạn không?
- Có kế hoạch catch-up khi CronJob bị suspend hoặc controller gián đoạn không?
- Job history và TTL có giữ đủ thông tin phục vụ điều tra không?
- Job thủ công có dùng cùng idempotency key để tránh chạy trùng không?
- ServiceAccount/RBAC/Secret có quyền tối thiểu không?

## 25. Những điểm cần nắm vững

- CronJob schedule là thời điểm dự kiến tạo Job, không phải bảo đảm process bắt đầu đúng giờ.
- CronJob controller tạo Job; Job controller quản lý Pod; kubelet và runtime chạy container; ứng dụng chịu trách nhiệm hoàn tất nghiệp vụ.
- Job object tồn tại không có nghĩa Pod đã chạy; Pod Running không có nghĩa process đã hoàn tất; Job Complete cũng cần đối chiếu với kết quả nghiệp vụ.
- startingDeadlineSeconds giới hạn thời gian bắt đầu lịch bị lỡ; activeDeadlineSeconds giới hạn thời gian Job hoạt động.
- Allow, Forbid và Replace quyết định cách xử lý khi Job cùng CronJob còn overlap; Forbid có thể bỏ qua lịch tiếp theo chứ không xếp hàng chạy bù.
- Retry và CronJob không bảo đảm exactly-once; ứng dụng cần idempotency key, unique constraint, checkpoint và reconcile.
- lastScheduleTime và lastSuccessfulTime là tín hiệu cấp CronJob; cần theo dõi Job, Pod và business ledger để chứng minh hoàn tất.
- Suspend, missed schedules, timezone, controller outage, quota và node capacity có thể làm lịch bị trễ hoặc bỏ lỡ.
- Job history/TTL cần cân bằng giữa dọn dẹp và yêu cầu audit.
- Tác vụ nền đáng tin cậy cần deadline, retry có kiểm soát, observability và quy trình chạy bù an toàn.

Khi phân biệt lịch kích hoạt với việc thực sự thực thi và hoàn tất công việc, người vận hành có thể phát hiện lịch bị bỏ lỡ, xử lý retry hoặc chạy trùng an toàn, đồng thời chứng minh kết quả nghiệp vụ thay vì chỉ dựa vào một Job object.
