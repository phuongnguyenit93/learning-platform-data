# Quản lý số lần thực thi song song và điều kiện hoàn tất

## Vì sao Job cần quản lý số lần chạy và mức song song?

Các tác vụ nền thường xử lý một tập công việc hữu hạn: tạo báo cáo, chuyển đổi dữ liệu, xử lý ảnh, nhập dữ liệu, chạy migration hoặc thực hiện phép tính theo lô. Khác với dịch vụ luôn chạy để nhận request, tác vụ nền cần một điều kiện kết thúc rõ ràng: xử lý đủ số phần việc, hoàn tất hàng đợi hoặc dừng khi vượt thời hạn.

Kubernetes cung cấp **Job** để chạy một hoặc nhiều Pod cho đến khi đạt điều kiện hoàn tất. Hai trường quan trọng nhất là:

- **completions:** số lần hoàn tất thành công mà Job cần đạt.
- **parallelism:** số Pod mà Job mong muốn chạy đồng thời.

Hai trường này trả lời hai câu hỏi khác nhau. Một Job có thể cần hoàn thành 100 phần việc nhưng chỉ chạy tối đa 5 phần việc cùng lúc. Ngược lại, một Job xử lý hàng đợi có thể không biết trước tổng số phần việc; nó chạy một nhóm worker song song và kết thúc khi một worker xác nhận hàng đợi đã cạn.

Nếu đặt sai hai trường, Job có thể kết thúc quá sớm, chạy quá nhiều Pod, tiêu thụ vượt năng lực cluster hoặc chờ mãi không đạt điều kiện hoàn tất. Cần hiểu cả cách Job đếm thành công, cách retry khi Pod lỗi và giới hạn của bảo đảm thực thi để thiết kế tác vụ an toàn.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần vận dụng Job để điều phối workload nền, giới hạn mức song song, xác định số lần hoàn tất, lựa chọn cách chia phần việc và chẩn đoán trạng thái Complete hoặc Failed.

## Job theo dõi điều gì?

Job controller quan sát trạng thái Pod do Job quản lý và điều chỉnh số Pod để đạt mục tiêu khai báo. Job không trực tiếp thực hiện phép tính nghiệp vụ; nó tạo và theo dõi Pod, còn container bên trong thực hiện công việc.

Các trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| spec.completions | Số Pod cần kết thúc thành công để Job đạt mục tiêu, nếu được khai báo |
| spec.parallelism | Số Pod mong muốn chạy đồng thời; mặc định là 1 |
| spec.completionMode | Cách xác định từng phần việc: NonIndexed hoặc Indexed |
| spec.backoffLimit | Số lần thất bại được phép trước khi Job bị đánh dấu Failed |
| spec.activeDeadlineSeconds | Thời gian tối đa Job được phép hoạt động trước khi bị đánh dấu thất bại |
| spec.template.spec.restartPolicy | Chính sách khởi động lại container trong Pod; Job chỉ hỗ trợ Never hoặc OnFailure |
| spec.ttlSecondsAfterFinished | Thời gian giữ Job sau khi kết thúc trước khi TTL controller dọn dẹp |

Job có thể ở trạng thái đang chạy khi còn Pod hoạt động hoặc chưa đạt số lần hoàn tất. Khi đạt đủ thành công, Job có condition Complete. Nếu vượt giới hạn lỗi hoặc deadline, Job có condition Failed.

~~~mermaid
flowchart TD
    Job[Job được tạo] --> Controller[Job controller]
    Controller --> Desired[Đọc completions và parallelism]
    Desired --> Create[Tạo Pod theo mức song song]
    Create --> Work[Container thực hiện phần việc]
    Work --> Result{Pod kết thúc thế nào?}
    Result -->|Thành công| Count[Đếm completions thành công]
    Result -->|Thất bại| Retry[Áp dụng retry và backoff]
    Retry -->|Còn ngân sách| Create
    Retry -->|Hết giới hạn| Failed[Job Failed]
    Count --> Enough{Đủ completions?}
    Enough -->|Chưa đủ| Create
    Enough -->|Đủ| Complete[Job Complete]
~~~

Sơ đồ là mô hình khái niệm. Hành vi chi tiết còn phụ thuộc completion mode, chính sách lỗi, restart policy và phiên bản Kubernetes.

## Phân biệt completions và parallelism

### completions: cần bao nhiêu lần thành công?

Khi khai báo completions bằng một số nguyên N, Job cần N Pod hoàn tất thành công. Một Pod thất bại không được tính là một lần hoàn tất thành công; Job có thể tạo Pod thay thế để thử lại phần việc theo mô hình của nó.

Ví dụ, Job cần xử lý 20 tệp. Nếu completions là 20, Job chỉ Complete sau khi ghi nhận đủ 20 lần hoàn tất thành công. Số lần thử có thể lớn hơn 20 vì có Pod thất bại và được thử lại.

Nếu không khai báo completions, Kubernetes mặc định mục tiêu hoàn tất là một Pod thành công. Khi đó, Job thường kết thúc sau khi một Pod thành công.

### parallelism: chạy bao nhiêu Pod cùng lúc?

Parallelism xác định mức song song mong muốn. Giá trị mặc định là 1. Nếu parallelism là 4, Job controller cố gắng duy trì tối đa khoảng 4 Pod đang thực hiện phần việc cùng lúc, tùy trạng thái Pod, lỗi node và quá trình điều khiển.

Parallelism không phải khóa phân tán và không phải cam kết tuyệt đối rằng trong mọi thời điểm chỉ có đúng N tiến trình nghiệp vụ đang chạy. Trong một số tình huống lỗi hoặc phân vùng mạng, Pod cũ có thể chưa dừng trong khi controller tạo Pod thay thế. Vì vậy, ứng dụng vẫn cần an toàn khi một phần việc được giao lại.

Ví dụ, Job xử lý 20 tệp với parallelism bằng 4:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: process-files
  namespace: analytics
spec:
  completions: 20
  parallelism: 4
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: processor
          image: registry.example.com/data/file-processor:v1.0.0
          env:
            - name: INPUT_BUCKET
              value: reports
~~~

Job cần 20 lần hoàn tất thành công và mong muốn có tối đa 4 Pod làm việc đồng thời. Controller tiếp tục tạo Pod cho đến khi đạt đủ completions hoặc Job thất bại theo các điều kiện cấu hình.

### Hai trường tương tác như thế nào?

| completions | parallelism | Hành vi thường gặp |
| --- | --- | --- |
| 1 | 1 | Một Pod thành công là đủ; chạy tuần tự |
| 10 | 1 | Cần 10 lần thành công, mỗi lần chạy một Pod |
| 10 | 3 | Cần 10 lần thành công, tối đa khoảng 3 Pod chạy đồng thời |
| 10 | 10 | Có thể xử lý cả 10 phần việc cùng lúc nếu cluster đủ tài nguyên |
| Không khai báo | 5 | Mô hình hàng đợi; Job kết thúc khi một Pod thành công |
| 0 | Bất kỳ | Tạm dừng việc điều phối Pod mới của Job; kiểm tra trạng thái Pod đang chạy và dùng cơ chế suspend nếu cần dừng Job theo quy trình |

Với Job có completions hữu hạn, tổng số lần hoàn tất thành công quyết định điều kiện Complete; parallelism chỉ ảnh hưởng tốc độ và mức tài nguyên cần thiết. Tăng parallelism không làm giảm số completions cần đạt.

## Mô hình NonIndexed: các Pod xử lý phần việc độc lập

Mặc định, Job dùng completion mode **NonIndexed**. Các Pod được tạo ra không nhận một chỉ số phần việc cố định từ Job. Mỗi Pod có thể tự lấy công việc từ hàng đợi, chọn bản ghi chưa xử lý hoặc xử lý một phần dữ liệu theo logic ứng dụng.

Mô hình này phù hợp khi:

- Công việc được phân phối động qua queue hoặc kho dữ liệu.
- Mỗi worker tự lấy một đơn vị công việc chưa xử lý.
- Các phần việc không cần gắn với chỉ số cố định do Job cấp.
- Hệ thống có cơ chế đánh dấu hoàn thành hoặc chống xử lý trùng.

Ví dụ, một Job có 5 worker lấy các message từ queue. Khi một worker không còn công việc và kết thúc thành công, Job có thể được xem là hoàn tất nếu completions không được khai báo. Điều này có nghĩa các worker khác sẽ bị kết thúc khi Job hoàn tất; vì vậy mô hình queue cần thiết kế sao cho một worker chỉ trả mã thành công khi điều kiện hoàn tất chung đã thực sự đạt.

Nếu cần nhiều worker cùng chạy cho đến khi hàng đợi cạn, mỗi worker phải phối hợp với hệ thống queue hoặc coordinator. Không nên để một worker thoát thành công chỉ vì tạm thời không nhận được message, trong khi message vẫn đang được xử lý hoặc sẽ xuất hiện trở lại.

Ví dụ Job kiểu worker queue:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: image-queue-workers
  namespace: media
spec:
  parallelism: 5
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: registry.example.com/media/queue-worker:v2.0.0
          env:
            - name: QUEUE_NAME
              value: image-transforms
            - name: EMPTY_QUEUE_POLICY
              value: exit-only-when-drained
~~~

Ví dụ không khai báo completions nên Job dùng mô hình hàng đợi. Một Pod thành công có thể làm Job được đánh dấu hoàn tất và các Pod còn lại bị kết thúc. Hành vi của worker cần phối hợp để việc Pod đầu tiên thoát thành công có nghĩa hàng đợi đã được xử lý xong, không chỉ là queue tạm thời rỗng ở một thời điểm.

## Mô hình Indexed: mỗi Pod nhận một chỉ số phần việc

Với **completionMode: Indexed**, Job gán một chỉ số từ 0 đến N-1 cho mỗi phần việc, trong đó N là completions. Pod có thể đọc chỉ số qua biến môi trường JOB_COMPLETION_INDEX. Nếu một Pod xử lý index thất bại, Job có thể tạo Pod khác để thử lại cùng phần việc đó.

Indexed Job phù hợp khi dữ liệu có thể chia thành các phần độc lập, ví dụ:

- Chia tập dữ liệu thành 100 shard.
- Xử lý từng partition theo chỉ số.
- Chạy cùng một phép tính trên các đoạn dữ liệu khác nhau.
- Tạo một kết quả riêng cho mỗi index.

Ví dụ Job chia dữ liệu thành 12 shard và chạy tối đa 3 shard đồng thời:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: aggregate-shards
  namespace: analytics
spec:
  completions: 12
  parallelism: 3
  completionMode: Indexed
  backoffLimit: 4
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: aggregator
          image: registry.example.com/data/shard-aggregator:v1.3.0
          env:
            - name: SHARD_INDEX
              valueFrom:
                fieldRef:
                  fieldPath: metadata.annotations['batch.kubernetes.io/job-completion-index']
~~~

Trong Indexed Job, Kubernetes cung cấp completion index cho Pod; ví dụ lấy annotation qua Downward API để đặt biến SHARD_INDEX. Ứng dụng dùng chỉ số này để xác định shard cần xử lý. Cần kiểm tra cách driver hoặc image đọc biến môi trường và xử lý trường hợp index được chạy lại.

Kubernetes cũng cung cấp biến môi trường JOB_COMPLETION_INDEX cho container của Indexed Job. Ứng dụng có thể đọc trực tiếp biến này khi khởi chạy để xác định shard cần xử lý; cách đó tránh phải ánh xạ lại annotation qua Downward API.

Indexed mode đảm bảo các index cần được hoàn tất, nhưng không đảm bảo mỗi index chỉ được thực thi đúng một lần. Nếu Pod cũ còn hoạt động trong khi Pod thử lại được tạo, cùng index có thể được xử lý trùng. Kết quả ghi cần idempotent hoặc được bảo vệ bằng khóa/transaction ở hệ thống dữ liệu.

## Retry và backoff khi Pod thất bại

Job có thể gặp lỗi tạm thời như node bị mất, image pull thất bại, kết nối đến dependency bị gián đoạn hoặc tiến trình thoát với mã lỗi. Trường **backoffLimit** đặt số lần thất bại được phép trước khi Job bị đánh dấu Failed.

Mặc định, backoffLimit là 6 nếu không cấu hình. Thời gian chờ giữa các lần thử tăng theo cấp số nhân, thường bắt đầu khoảng 10 giây, 20 giây, 40 giây và tăng dần đến giới hạn tối đa khoảng 6 phút. Cơ chế backoff tránh tạo Pod liên tục khi lỗi chưa được khắc phục.

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: nightly-export
  namespace: finance
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: exporter
          image: registry.example.com/finance/exporter:v4.1.0
~~~

Với restartPolicy Never, mỗi Pod kết thúc thất bại được ghi nhận là một lần thất bại của Job. Khi tổng số lần thất bại vượt giới hạn, Job có thể chuyển sang Failed.

Job chỉ cho phép restartPolicy là Never hoặc OnFailure:

- **Never:** container không được khởi động lại trong cùng Pod sau khi kết thúc; Job controller tạo Pod khác khi cần retry. Cách này giúp quan sát rõ từng lần thử qua Pod và log.
- **OnFailure:** kubelet khởi động lại container trong cùng Pod khi tiến trình thoát lỗi. Số lần restart container cũng góp phần vào việc tính backoff của Job.

Với OnFailure, Pod có thể vẫn tồn tại trong khi container restart nhiều lần. Khi điều tra cần xem cả restart count và log của lần chạy trước, không chỉ số Pod thất bại.

### Phân loại lỗi để quyết định retry

Không phải lỗi nào cũng nên thử lại. Một lỗi do dữ liệu đầu vào sai hoặc schema không tương thích thường không tự biến mất khi chạy lại. Trong khi đó, lỗi kết nối tạm thời hoặc node bị gián đoạn có thể phục hồi sau retry.

Có thể dùng **podFailurePolicy** trong các phiên bản Kubernetes hỗ trợ để phân loại một số lỗi Pod, ví dụ bỏ qua một số lỗi nhất định hoặc đánh dấu Job thất bại ngay khi container trả mã thoát cụ thể. Tính năng này yêu cầu cấu hình phù hợp, trong đó restartPolicy phải là Never. Cần kiểm tra phiên bản cluster và thứ tự các rule trước khi áp dụng.

Dù có retry, ứng dụng phải ghi log đủ thông tin về input, phần việc, attempt và kết quả. Tránh để retry tạo ra side effect không thể đảo ngược.

## activeDeadlineSeconds: giới hạn thời gian của toàn Job

BackoffLimit kiểm soát số lần thất bại được phép. **activeDeadlineSeconds** kiểm soát tổng thời gian Job được phép chạy. Khi vượt deadline, Job bị đánh dấu Failed với lý do DeadlineExceeded và các Pod đang hoạt động sẽ bị kết thúc theo quy trình của Kubernetes.

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: monthly-reconcile
  namespace: finance
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 1800
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: reconcile
          image: registry.example.com/finance/reconcile:v1.8.0
~~~

Job có tối đa 30 phút hoạt động. Deadline áp dụng cho toàn Job, không phải cấp lại 30 phút cho mỗi Pod retry. Khi deadline bị vượt, giới hạn thời gian có ưu tiên hơn việc tiếp tục thử đến khi đạt backoffLimit.

Nên đặt deadline dựa trên thời gian xử lý bình thường, kích thước dữ liệu và thời gian retry dự kiến. Deadline quá ngắn làm Job thất bại trong điều kiện tải cao; deadline quá dài làm lỗi kéo dài chiếm tài nguyên và chậm phát hiện sự cố.

## Điều kiện Complete và Failed

Job có thể được theo dõi qua các trường status và condition:

- **active:** số Pod đang được Job xem là hoạt động.
- **succeeded:** số Pod đã hoàn tất thành công.
- **failed:** số Pod được ghi nhận thất bại.
- **conditions:** trạng thái tổng thể như Complete hoặc Failed, cùng lý do và thông điệp.

Với Job có completions hữu hạn, condition Complete được đặt khi số lần hoàn tất thành công đạt mục tiêu. Với Job hàng đợi không khai báo completions, một Pod thành công có thể làm Job Complete và các Pod khác bị kết thúc.

Condition Failed có thể xuất hiện khi vượt backoffLimit, activeDeadlineSeconds hoặc một chính sách lỗi yêu cầu Job dừng. Cần đọc reason/message để biết nguyên nhân thay vì chỉ nhìn trạng thái Failed.

~~~bash
kubectl get jobs -n analytics
kubectl describe job process-files -n analytics
kubectl get pods -n analytics -l batch.kubernetes.io/job-name=process-files
kubectl get job process-files -n analytics -o yaml
~~~

Khi Job Complete, điều đó có nghĩa controller đã ghi nhận điều kiện hoàn tất theo cấu hình. Nó không tự chứng minh kết quả nghiệp vụ đúng, dữ liệu không trùng hoặc mọi tác động bên ngoài đều được commit đúng cách. Ứng dụng cần có kiểm tra đầu ra và xác minh nghiệp vụ riêng.

## Job không bảo đảm exactly-once execution

Một điểm quan trọng khi thiết kế Job là **không giả định mỗi phần việc chỉ chạy đúng một lần**. Job controller hướng tới bảo đảm số lần hoàn tất thành công và có thể tạo Pod thay thế khi Pod trước thất bại. Trong tình huống node mất kết nối, Pod cũ có thể vẫn chạy trong khi control plane không biết trạng thái thực tế. Controller có thể tạo Pod thay thế và phần việc bị thực thi đồng thời.

Do đó, Job không phải cơ chế khóa độc quyền hay hệ thống giao dịch exactly-once. Cần thiết kế phần việc có thể chạy lại an toàn:

- Dùng idempotency key hoặc định danh phần việc ổn định.
- Lưu trạng thái xử lý trong database với transaction và unique constraint.
- Dùng cơ chế claim/lease có fencing token nếu nhiều worker tranh quyền xử lý.
- Ghi kết quả theo kiểu upsert hoặc commit có kiểm soát.
- Tách bước tính toán khỏi bước phát sinh side effect khi có thể.
- Xác minh kết quả trước khi đánh dấu phần việc hoàn tất.

Ví dụ, khi xử lý hóa đơn, khóa idempotency có thể là invoice ID cùng phiên bản tác vụ. Nếu Pod chạy lại, database kiểm tra khóa này và không phát sinh khoản ghi nhận thanh toán lần thứ hai.

## Giới hạn tài nguyên và mức song song

Parallelism càng cao thì càng nhiều Pod có thể chạy đồng thời, kéo theo CPU, memory, network, storage và kết nối đến dependency tăng. Nếu tăng parallelism vượt năng lực cluster, Pod có thể Pending do thiếu tài nguyên hoặc các worker tranh chấp database và queue.

Khi chọn mức song song, cần cân nhắc:

- CPU và memory requests/limits của mỗi Pod.
- Dung lượng node và quota namespace.
- Số kết nối đồng thời mà database hoặc API dependency chịu được.
- Throughput của storage, queue và mạng.
- Kích thước mỗi phần việc và thời gian xử lý.
- Tác động của retry khi một dependency bị lỗi.
- Thời gian deadline và mục tiêu hoàn tất.

Ví dụ, nếu mỗi worker cần 1 CPU và 2 GiB RAM, parallelism 10 cần ít nhất khoảng 10 CPU và 20 GiB RAM khả dụng cho riêng workload, chưa tính hệ thống khác và overhead. Scheduler vẫn quyết định Pod có thể chạy ở đâu dựa trên requests, taints, affinity và tài nguyên còn trống.

Không nên tăng parallelism chỉ để giảm thời gian xử lý nếu bottleneck nằm ở database hoặc storage. Tăng worker trong trường hợp đó có thể làm dependency quá tải và tổng thời gian hoàn tất dài hơn.

## TTL và dọn dẹp Job sau khi hoàn tất

Job hoàn tất hoặc thất bại vẫn có thể tồn tại để người vận hành xem condition, event và Pod. Có thể dùng **ttlSecondsAfterFinished** để tự động dọn Job sau một khoảng thời gian:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: cleanup-reports
  namespace: analytics
spec:
  ttlSecondsAfterFinished: 86400
  completions: 1
  parallelism: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: cleanup
          image: registry.example.com/analytics/report-cleanup:v1.0.0
~~~

Ví dụ giữ Job khoảng 24 giờ sau khi hoàn tất. TTL controller sau đó xóa Job và các dependent Pod theo cơ chế garbage collection. Nếu cần lưu log, kết quả hoặc thông tin phục vụ audit, phải xuất chúng sang hệ thống log/monitoring hoặc kho lưu trữ độc lập trước khi Job bị dọn.

TTL chỉ quản lý vòng đời object Kubernetes; nó không xóa dữ liệu mà container đã ghi vào database hoặc object storage trừ khi ứng dụng thực hiện điều đó.

## Chẩn đoán Job không đạt điều kiện hoàn tất

Khi Job chạy lâu, không đủ completions hoặc chuyển sang Failed, nên kiểm tra từ trạng thái Job đến Pod và log của từng lần thử.

~~~bash
# Xem tiến độ Job
kubectl get jobs -n analytics
kubectl describe job process-files -n analytics

# Liệt kê Pod thuộc Job
kubectl get pods -n analytics -l batch.kubernetes.io/job-name=process-files -o wide

# Xem log một Pod cụ thể
kubectl logs <pod-name> -n analytics
kubectl logs <pod-name> -n analytics --previous

# Xem event gần nhất
kubectl get events -n analytics --sort-by=.lastTimestamp
~~~

Các tình huống thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Job active lâu nhưng succeeded không tăng | Worker bị treo, queue không cạn hoặc phần việc không thoát thành công | Kiểm tra log, health, queue và điều kiện exit |
| Job Failed với BackoffLimitExceeded | Pod thất bại nhiều lần hoặc container restart vượt ngân sách | Xem exit code, log từng attempt, backoffLimit và restartPolicy |
| Job Failed với DeadlineExceeded | Tổng thời gian hoạt động vượt activeDeadlineSeconds | Đo thời gian từng bước, dependency và deadline |
| Pod Pending | Thiếu CPU/memory, quota, node không phù hợp hoặc PVC chưa sẵn sàng | Describe Pod, scheduler events, quota và PVC |
| succeeded thấp hơn completions | Một số phần việc chưa chạy hoặc liên tục thất bại | Kiểm tra index/queue, Pod failed và logic phân phối |
| Nhiều worker xử lý trùng | Retry, node partition hoặc cơ chế claim không an toàn | Kiểm tra idempotency, lease, unique key và log nghiệp vụ |
| Job Complete nhưng kết quả thiếu | Điều kiện exit thành công được báo quá sớm hoặc logic xác minh chưa đủ | Kiểm tra đầu ra và tiêu chí nghiệp vụ của worker |

Với Indexed Job, cần xác định index nào chưa hoàn tất và log của Pod từng xử lý index đó. Với queue worker, kiểm tra trạng thái queue, message đang in-flight, visibility timeout và cơ chế ack. Với Job tạo báo cáo hoặc dữ liệu, xác minh số lượng bản ghi đầu ra thay vì chỉ dựa vào condition Complete.

## Thực hành: xử lý 20 phần việc với 4 worker

Giả sử nhóm dữ liệu cần xử lý 20 shard. Mỗi shard được đánh chỉ số từ 0 đến 19 và có thể xử lý độc lập. Một Job Indexed với completions 20 và parallelism 4 là lựa chọn phù hợp.

Quy trình thực hành:

1. Chia dữ liệu thành 20 shard có định danh ổn định.
2. Tạo Indexed Job với completions bằng 20 và parallelism bằng 4.
3. Worker đọc completion index để xác định shard cần xử lý.
4. Ghi kết quả theo khóa shard và phiên bản tác vụ để lần chạy lại không tạo kết quả trùng.
5. Quan sát active, succeeded, failed và trạng thái từng Pod.
6. Khi một shard lỗi, đọc log và event, sửa nguyên nhân rồi để Job retry trong giới hạn.
7. Khi Job Complete, xác minh đủ 20 shard có kết quả hợp lệ.
8. Lưu log và kết quả cần thiết trước khi TTL controller dọn Job.

Tiêu chí hoàn tất:

- Job đạt 20 completions thành công.
- Mức song song không vượt thiết kế tài nguyên dự kiến trong điều kiện bình thường.
- Mỗi index có kết quả được ghi nhận và có thể truy vết.
- Retry không tạo side effect trùng.
- Job không vượt deadline hoặc backoffLimit.
- Kết quả đầu ra được xác minh ở tầng nghiệp vụ.

## Nguyên tắc vận hành

- Dùng completions để biểu diễn số lần hoàn tất thành công cần đạt.
- Dùng parallelism để điều chỉnh mức công việc đồng thời theo năng lực cluster và dependency.
- Chọn NonIndexed cho worker lấy việc động; chọn Indexed khi mỗi phần việc có chỉ số ổn định.
- Chọn restartPolicy Never hoặc OnFailure dựa trên cách muốn quan sát và retry.
- Đặt backoffLimit và activeDeadlineSeconds theo khả năng phục hồi cùng thời gian xử lý thực tế.
- Phân loại lỗi có thể retry và lỗi dữ liệu/cấu hình không thể tự khắc phục.
- Không xem Job là bảo đảm exactly-once; thiết kế idempotency và deduplication.
- Theo dõi condition Complete/Failed, Pod status, event và log từng attempt.
- Dùng TTL để dọn object sau khi đã lưu log và kết quả cần thiết.
- Xác minh đầu ra nghiệp vụ sau khi Job Complete.

Job kết hợp completions và parallelism để biểu diễn số lần hoàn tất cùng mức thực thi đồng thời. Completion mode quyết định cách phân chia phần việc, còn retry, deadline và restart policy điều khiển cách xử lý lỗi. Khi chọn đúng các tham số và thiết kế tác vụ idempotent, nhóm vận hành có thể xử lý batch workload hiệu quả mà vẫn kiểm soát tài nguyên, tiến độ và tính đúng đắn của kết quả.
