# Xử lý thất bại, thử lại và giới hạn thời gian chạy

## 1. Vì sao tác vụ nền cần chính sách retry và timeout?

Tác vụ nền thường xử lý công việc không nằm trực tiếp trong request của người dùng: tạo báo cáo, đồng bộ dữ liệu, gửi thông báo, xử lý file, chạy migration hoặc tiêu thụ message từ queue. Những tác vụ này có thể kéo dài, chạy song song và gặp lỗi do mạng, dependency, dữ liệu đầu vào hoặc tài nguyên của node.

Nếu một tác vụ thất bại, hệ thống cần quyết định có nên thử lại hay dừng. Nếu tác vụ chạy quá lâu, hệ thống cần giới hạn thời gian để giải phóng tài nguyên và tránh một lần chạy chiếm worker vô hạn. Retry và timeout phải được thiết kế cùng nhau:

- Retry giúp vượt qua lỗi tạm thời.
- Backoff tránh tạo quá nhiều lần thử trong thời gian ngắn.
- Timeout giới hạn thời gian một lần chạy hoặc toàn bộ công việc.
- Idempotency giúp lần chạy lại không tạo tác dụng phụ trùng lặp.
- Giám sát và lưu log giúp xác định lỗi nào cần sửa, retry hay đưa vào hàng chờ xử lý riêng.

Kubernetes cung cấp Job và CronJob để điều phối các tác vụ hữu hạn hoặc chạy theo lịch. Controller quản lý Pod, số lần hoàn thành và một số chính sách thử lại. Logic nghiệp vụ như retry một API, xác nhận message, chống ghi trùng và xử lý dữ liệu lỗi vẫn thuộc về ứng dụng hoặc hệ thống queue.

## 2. Phân loại lỗi trước khi quyết định retry

Không phải lỗi nào cũng nên thử lại. Một chính sách hiệu quả cần phân loại lỗi theo khả năng tự hồi phục:

| Nhóm lỗi | Ví dụ | Hướng xử lý thường phù hợp |
| --- | --- | --- |
| Lỗi tạm thời | Timeout mạng ngắn, HTTP 503, database failover, rate limit có thời hạn | Retry có giới hạn, backoff và jitter |
| Lỗi cấu hình | Thiếu biến môi trường, sai endpoint, credential hết hạn | Dừng và sửa cấu hình; retry liên tục thường không giúp |
| Lỗi dữ liệu | File hỏng, schema không hợp lệ, bản ghi thiếu trường bắt buộc | Đánh dấu lỗi dữ liệu, đưa vào hàng chờ cách ly hoặc cần xử lý thủ công |
| Lỗi tài nguyên | OOM, thiếu CPU, disk full, Pod không schedule được | Điều tra capacity/requests/limits; chỉ retry khi nguyên nhân có thể được khắc phục |
| Lỗi logic | Exception không được xử lý, vi phạm invariant, bug trong code | Dừng hoặc giới hạn retry; sửa ứng dụng trước khi chạy lại |
| Lỗi hệ thống kéo dài | Dependency mất kết nối lâu, dịch vụ đích ngừng hoạt động | Backoff dài hơn, circuit breaker hoặc tạm dừng consumer |

Retry một lỗi vĩnh viễn chỉ làm tăng tải và chi phí. Ví dụ, một file sai định dạng sẽ không trở nên hợp lệ sau năm lần thử lại. Ngược lại, một lỗi 503 ngắn hạn có thể thành công nếu thử lại sau một khoảng thời gian.

Nên xác định lỗi có thể retry bằng mã lỗi hoặc loại exception rõ ràng. Không dùng một quy tắc “mọi lỗi đều retry” nếu ứng dụng có thể phân biệt lỗi dữ liệu, lỗi xác thực và lỗi hạ tầng.

## 3. Job: điều phối một công việc hữu hạn

Job là tài nguyên thuộc API `batch/v1`, tạo một hoặc nhiều Pod để hoàn thành một số lần chạy thành công. Khi đủ completions, Job chuyển sang trạng thái hoàn tất. Nếu Pod thất bại, Job controller có thể tạo Pod khác theo chính sách retry.

Các trường quan trọng:

- `completions`: số lần hoàn thành thành công cần đạt.
- `parallelism`: số Pod tối đa có thể chạy đồng thời.
- `backoffLimit`: số lần thất bại được phép trước khi Job bị đánh dấu Failed.
- `activeDeadlineSeconds`: giới hạn tổng thời gian Job được phép hoạt động.
- `restartPolicy`: cách kubelet xử lý container kết thúc trong Pod của Job; thường là `Never` hoặc `OnFailure`.
- `ttlSecondsAfterFinished`: thời gian giữ Job sau khi hoàn tất trước khi TTL controller dọn dẹp.

Một Job có thể chạy một Pod duy nhất hoặc nhiều Pod. Ví dụ, `completions: 5` và `parallelism: 2` yêu cầu năm lần hoàn thành, với tối đa hai Pod hoạt động cùng lúc. Nếu một Pod thất bại, controller có thể tạo Pod khác để đạt số lần hoàn thành mong muốn.

### 3.1. Ví dụ Job đơn giản

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: generate-report
  namespace: production
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 4
  activeDeadlineSeconds: 1800
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: registry.example.com/report-worker:2.1.0
          args: ["--date", "2026-12-01"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Job này cần một lần chạy thành công, cho phép tối đa bốn lần thất bại theo backoff policy và giới hạn thời gian hoạt động là 30 phút. Sau khi Job kết thúc, TTL controller có thể xóa Job sau 24 giờ. Thời gian giữ này giúp người vận hành còn cơ hội xem trạng thái và sự kiện; log cần được chuyển tới hệ thống tập trung nếu phải lưu lâu hơn.

`backoffLimit` không có nghĩa Job chắc chắn chạy đúng năm lần. Nó là ngưỡng thất bại mà controller dùng để quyết định khi nào dừng. Lỗi scheduling, thời gian chờ image, trạng thái Pod và deadline có thể ảnh hưởng số lần thực thi thực tế.

## 4. Retry của Job và restart của container khác nhau

Job có hai lớp xử lý lỗi thường gặp:

- Kubelet restart container trong cùng Pod theo `restartPolicy: OnFailure`.
- Job controller tạo Pod mới sau khi Pod thất bại theo chính sách của Job.

Hai cách này có hành vi quan sát và đếm thất bại khác nhau.

| `restartPolicy` | Hành vi khi container thoát khác 0 | Quan sát thường thấy |
| --- | --- | --- |
| `Never` | Pod kết thúc Failed; Job controller có thể tạo Pod mới | Nhiều Pod khác UID cho các lần thử |
| `OnFailure` | Kubelet khởi động lại container trong cùng Pod | Pod có thể giữ UID, số lần restart tăng |
| `Always` | Không hợp lệ cho Pod template của Job | Job yêu cầu `Never` hoặc `OnFailure` |

Với `OnFailure`, container có thể restart nhiều lần bên trong cùng Pod; các lần restart này được tính vào cơ chế backoff của Job. Với `Never`, mỗi Pod thất bại là một đối tượng riêng mà Job controller có thể thay thế. `Never` thường dễ quan sát từng lần thử hơn và cũng cần được dùng khi cấu hình `podFailurePolicy`.

Lựa chọn phụ thuộc nhu cầu chẩn đoán và hành vi ứng dụng. Nếu cần giữ nguyên trạng thái Pod để xem log container trước, `OnFailure` có thể thuận tiện, nhưng phải theo dõi restart count và backoff. Nếu muốn mỗi lần thử là một Pod riêng, dùng `Never`.

## 5. Backoff: tăng khoảng chờ giữa các lần thử

Nếu một Job thất bại liên tục và controller tạo Pod mới ngay lập tức, cluster có thể gặp retry storm. Mỗi lần chạy mới lại gọi dependency đang lỗi, khiến hệ thống đích càng quá tải và sự cố kéo dài.

Job controller dùng exponential backoff cho các lần thử lại. Khoảng chờ thường bắt đầu khoảng 10 giây, tăng gấp đôi qua các lần thử và có giới hạn tối đa khoảng 6 phút. Đây là khoảng chờ của controller; không nên xem nó là cam kết thời gian chính xác cho mọi lần chạy vì lịch scheduling, trạng thái cluster và các điều kiện khác vẫn ảnh hưởng.

Ví dụ minh họa:

| Lần thất bại | Khoảng chờ ước tính trước lần thử tiếp theo |
| ---: | ---: |
| 1 | 10 giây |
| 2 | 20 giây |
| 3 | 40 giây |
| 4 | 80 giây |
| 5 | 160 giây |
| Các lần tiếp theo | Tăng tới giới hạn khoảng 6 phút |

Backoff giúp giảm áp lực nhưng không thay thế retry policy của ứng dụng. Khi nhiều worker độc lập cùng retry một dependency, nên bổ sung jitter (độ lệch ngẫu nhiên) ở tầng ứng dụng hoặc queue để tránh tất cả client thử lại cùng thời điểm.

## 6. Giới hạn số lần thử với `backoffLimit`

`backoffLimit` xác định số thất bại mà Job chấp nhận trước khi chuyển sang Failed. Giá trị mặc định là 6 nếu không chỉ định. Đặt `backoffLimit: 0` khi không muốn Job controller thử lại sau lỗi Pod; giá trị lớn hơn phù hợp với công việc có khả năng gặp lỗi tạm thời nhưng cần giới hạn tổng số lần chạy.

Chọn ngưỡng dựa trên:

- Tỷ lệ lỗi tạm thời quan sát được.
- Thời gian mỗi lần chạy và tổng deadline.
- Chi phí của một lần chạy lại.
- Tác dụng phụ nếu lần trước đã thực hiện một phần công việc.
- Tải mà dependency có thể chịu được khi nhiều Job retry.

Không nên đặt `backoffLimit` rất lớn để “đảm bảo cuối cùng sẽ thành công”. Nếu lỗi là cấu hình sai hoặc dữ liệu không hợp lệ, Job sẽ tiêu tốn tài nguyên trong thời gian dài mà không có khả năng hoàn tất.

### 6.1. Phân biệt lỗi Pod và lỗi công việc

Pod có thể thất bại vì node bị mất, image pull lỗi, OOM hoặc tiến trình trả exit code khác 0. Những nguyên nhân này không có cùng ý nghĩa nghiệp vụ. Ví dụ, một Pod bị gián đoạn do node bảo trì có thể được thử lại; một tiến trình trả exit code 42 vì dữ liệu đầu vào bị từ chối có thể cần dừng Job ngay.

`podFailurePolicy` cho phép Job phân loại một số điều kiện thất bại của Pod để quyết định `FailJob`, `Ignore` hoặc `Count`. Tính năng này yêu cầu `restartPolicy: Never`; khả năng sử dụng cần khớp phiên bản Kubernetes của cluster.

Ví dụ minh họa: exit code 42 là lỗi dữ liệu không thể retry, còn Pod bị đánh dấu disruption có thể được bỏ qua khi tính backoff:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: import-records
spec:
  backoffLimit: 5
  podFailurePolicy:
    rules:
      - action: FailJob
        onExitCodes:
          containerName: importer
          operator: In
          values: [42]
      - action: Ignore
        onPodConditions:
          - type: DisruptionTarget
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: importer
          image: registry.example.com/importer:1.0.0
```

Rule được xét theo thứ tự; khi một rule khớp, action tương ứng được áp dụng. Nếu không có rule nào khớp, thất bại được tính theo hành vi mặc định. `FailJob` kết thúc Job ngay; `Ignore` không tăng bộ đếm backoff cho thất bại phù hợp; `Count` tính thất bại vào giới hạn. Cần thiết kế mã exit code nhất quán với ứng dụng và kiểm tra hỗ trợ API trên cluster trước khi triển khai.

## 7. `activeDeadlineSeconds`: giới hạn thời gian hoạt động của Job

`activeDeadlineSeconds` đặt giới hạn thời gian tổng thể mà Job được phép hoạt động. Khi vượt deadline, Job controller đánh dấu Job thất bại với lý do liên quan tới deadline và kết thúc các Pod đang chạy theo quy trình của Kubernetes.

Điểm cần nhớ:

- Deadline tính cho thời gian hoạt động của Job, bao gồm thời gian chờ và các lần retry trong vòng đời Job.
- `activeDeadlineSeconds` có ưu tiên hơn `backoffLimit`: nếu deadline hết trước khi đủ số lần thất bại, Job vẫn bị kết thúc.
- Đây là giới hạn ở cấp Job, không phải timeout cho từng request HTTP hoặc từng câu lệnh trong ứng dụng.
- Job bị deadline không tự bảo đảm tiến trình bên ngoài đã dừng tức thì; Pod cần đi qua quá trình terminate và ứng dụng cần xử lý tín hiệu dừng.

Ví dụ, Job có `activeDeadlineSeconds: 900` và `backoffLimit: 10`. Nếu tổng thời gian hoạt động vượt 15 phút, Job kết thúc dù chưa sử dụng hết ngưỡng retry.

### 7.1. Timeout của Job khác timeout của ứng dụng

Một tác vụ có thể có nhiều lớp timeout:

| Lớp | Cơ chế | Mục đích |
| --- | --- | --- |
| Request từ client | HTTP/gRPC client timeout | Giới hạn thời gian client chờ phản hồi |
| Ứng dụng | Operation deadline hoặc context deadline | Giới hạn thời gian xử lý một nghiệp vụ |
| Dependency | Database query timeout, API timeout, socket timeout | Ngăn một lời gọi phụ thuộc chờ vô hạn |
| Toàn bộ Job | `activeDeadlineSeconds` | Giới hạn tổng vòng đời Job, gồm retry |
| CronJob | `startingDeadlineSeconds` | Giới hạn độ trễ cho phép khi bắt đầu một lịch đã bị bỏ lỡ |
| Kết thúc Pod | `terminationGracePeriodSeconds` | Thời gian tiến trình có để thoát sau khi nhận tín hiệu kết thúc |

Các timeout cần được thiết kế có quan hệ. Ví dụ, nếu Job có deadline 20 phút, mỗi lần gọi API ngoài nên có timeout ngắn hơn và tổng ngân sách xử lý phải để lại thời gian cho cleanup. Timeout của dependency không nên dài hơn toàn bộ thời gian còn lại của nghiệp vụ.

Timeout chỉ giới hạn thời gian chờ hoặc yêu cầu dừng. Nó không tự hoàn tác giao dịch đã commit ở hệ thống bên ngoài. Khi client timeout nhưng server đã thực hiện thao tác, retry có thể gây ghi trùng nếu không có idempotency key.

## 8. Ứng dụng phải xử lý tín hiệu kết thúc có kiểm soát

Khi Job bị xóa hoặc hết deadline, Kubernetes gửi tín hiệu kết thúc tới container theo cơ chế runtime. Thông thường tiến trình nhận `SIGTERM` và có khoảng thời gian `terminationGracePeriodSeconds` để hoàn tất trước khi bị kết thúc cưỡng bức.

Ứng dụng nên:

1. Ngừng nhận công việc mới.
2. Hoàn tất hoặc ghi checkpoint cho phần công việc đang xử lý nếu có thể.
3. Commit trạng thái hoặc xác nhận message theo đúng thứ tự.
4. Đóng connection, file và resource.
5. Thoát trước khi hết thời gian grace.

Nếu tiến trình bỏ qua SIGTERM, bị deadlock hoặc cleanup quá lâu, kubelet có thể buộc kết thúc container khi hết grace period. Vì vậy, timeout của Job cần phối hợp với thời gian shutdown và khả năng phục hồi từ checkpoint.

## 9. CronJob: chạy Job theo lịch

CronJob tạo Job theo lịch cron. Mỗi lần chạy lịch tạo một Job riêng; Job sau đó dùng các chính sách `backoffLimit`, `activeDeadlineSeconds` và `restartPolicy` như các Job thông thường.

Các trường quan trọng:

- `schedule`: biểu thức cron xác định thời điểm chạy.
- `timeZone`: múi giờ áp dụng cho lịch nếu được khai báo và cluster hỗ trợ.
- `startingDeadlineSeconds`: khoảng thời gian cho phép tạo Job sau thời điểm dự kiến nếu lịch bị bỏ lỡ.
- `concurrencyPolicy`: cách xử lý khi lần chạy trước vẫn đang hoạt động.
- `suspend`: tạm dừng tạo các Job mới theo lịch.
- `successfulJobsHistoryLimit` và `failedJobsHistoryLimit`: số Job thành công/thất bại được giữ lại trong lịch sử.

### 9.1. Ví dụ CronJob

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-reconciliation
  namespace: production
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 600
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 3
      activeDeadlineSeconds: 3600
      ttlSecondsAfterFinished: 86400
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reconcile
              image: registry.example.com/reconciler:1.2.0
              args: ["--mode", "daily"]
```

CronJob trên dự kiến chạy lúc 02:00 UTC mỗi ngày. Nếu controller bỏ lỡ thời điểm chạy, nó chỉ tạo Job trễ trong cửa sổ 600 giây. `Forbid` không cho tạo Job mới nếu Job trước của cùng CronJob vẫn đang chạy; lần lịch bị bỏ qua được tính là missed schedule. Mỗi Job có tối đa ba lần thất bại và deadline một giờ.

`startingDeadlineSeconds` không phải giới hạn thời gian thực thi. Nó quyết định một lịch bị bỏ lỡ còn được phép bắt đầu muộn bao lâu. `activeDeadlineSeconds` mới giới hạn thời gian hoạt động của từng Job.

Controller đếm các lịch bị bỏ lỡ trong cửa sổ xét: từ lần chạy được lập lịch gần nhất nếu không đặt `startingDeadlineSeconds`, hoặc trong khoảng deadline đã cấu hình. Nếu số lịch bị bỏ lỡ vượt 100, CronJob controller sẽ không tạo Job cho đợt đó và ghi nhận lỗi về số lượng missed schedule quá lớn. Cần điều chỉnh deadline, lịch chạy hoặc thời gian hoạt động của Job để tránh tích lũy lịch bị bỏ lỡ.

### 9.2. `concurrencyPolicy`

| Giá trị | Hành vi | Trường hợp phù hợp |
| --- | --- | --- |
| `Allow` | Cho phép các Job của cùng CronJob chạy chồng lấn; đây là mặc định | Các lần chạy độc lập, dữ liệu được phân vùng hoặc tác vụ an toàn khi song song |
| `Forbid` | Bỏ qua lần chạy mới nếu Job trước của cùng CronJob còn hoạt động | Tác vụ không được chạy đồng thời hoặc cần tránh tranh chấp |
| `Replace` | Kết thúc Job đang chạy của cùng CronJob và thay bằng Job mới | Lần chạy mới quan trọng hơn lần cũ và ứng dụng hỗ trợ dừng an toàn |

`concurrencyPolicy` chỉ áp dụng cho các Job được tạo bởi cùng một CronJob; nó không khóa các Job khác hoặc các tiến trình được tạo thủ công. `Replace` có thể làm công việc đang chạy bị ngắt, vì vậy chỉ dùng khi tác vụ có thể dừng an toàn và chạy lại.

Đặt `suspend: true` ngăn CronJob tạo các Job mới trong tương lai; nó không tự động dừng những Job đã được tạo và đang chạy. Muốn dừng Job đang hoạt động, cần xử lý Job đó theo quy trình riêng. Khi bỏ suspend, các lịch bị bỏ lỡ có thể được tạo bù ngay nếu không đặt `startingDeadlineSeconds`, hoặc chỉ được tạo nếu còn nằm trong cửa sổ deadline đã cấu hình.

### 9.3. CronJob không phải bộ lập lịch thời gian thực chính xác tuyệt đối

CronJob controller cố gắng tạo Job gần với thời điểm lịch, nhưng việc tạo Job không phải cam kết chính xác một lần cho mỗi thời điểm. Trong một số tình huống, có thể không tạo Job hoặc tạo nhiều hơn một Job cho cùng thời điểm dự kiến. Tác vụ nên được thiết kế idempotent và không giả định mỗi lịch chỉ chạy đúng một lần.

Nếu controller tính có quá nhiều lịch bị bỏ lỡ trong khoảng thời gian kiểm tra, nó có thể không tạo Job mới và phát cảnh báo về missed schedule. `startingDeadlineSeconds`, thời gian controller gián đoạn và `concurrencyPolicy` đều ảnh hưởng kết quả.

## 10. Retry trong ứng dụng và queue khác retry của Kubernetes Job

Ba lớp retry thường bị nhầm lẫn:

| Lớp retry | Ai thực hiện? | Đối tượng được thử lại |
| --- | --- | --- |
| Container restart | Kubelet | Container trong cùng Pod |
| Job retry | Job controller | Pod hoặc lần hoàn thành của Job |
| Message retry | Queue/broker và consumer | Message chưa được xử lý hoặc chưa được xác nhận |

Nếu một worker tiêu thụ message rồi bị kill trước khi acknowledge, broker có thể giao lại message. Job controller không quản lý vòng đời từng message. Ngược lại, một Job có thể chạy thành công dù một message bên trong bị đưa vào dead-letter queue, tùy cách ứng dụng báo trạng thái.

Với queue worker, cần định nghĩa:

- Khi nào message được acknowledge?
- Lỗi nào được retry và retry tối đa bao nhiêu lần?
- Delay và jitter giữa các lần giao lại là bao nhiêu?
- Message lỗi vĩnh viễn được chuyển vào dead-letter queue (DLQ) ra sao?
- Ai theo dõi message age, queue depth và DLQ?
- Khi worker bị kết thúc, message đang xử lý có được trả lại an toàn không?

DLQ giúp cô lập message không thể xử lý sau nhiều lần thử. Nó không tự sửa dữ liệu; cần quy trình xem xét, sửa payload hoặc logic, rồi phát lại có kiểm soát.

## 11. Idempotency: điều kiện quan trọng để retry an toàn

Một lần chạy có thể thực hiện xong side effect nhưng Pod bị mất trước khi Kubernetes ghi nhận Job hoàn tất. Khi Job controller tạo Pod mới, tác vụ có thể chạy lại. Vì vậy, không thể giả định Job chỉ thực thi đúng một lần về mặt nghiệp vụ.

Một thao tác idempotent có thể được thực hiện nhiều lần mà trạng thái cuối cùng không bị nhân đôi. Ví dụ:

- Ghi kết quả báo cáo theo khóa `report_date` và dùng upsert thay vì tạo bản ghi mới mỗi lần.
- Gửi yêu cầu thanh toán với idempotency key duy nhất do nghiệp vụ cấp.
- Đánh dấu message đã xử lý bằng transaction hoặc bảng deduplication.
- Lưu checkpoint theo partition hoặc khoảng dữ liệu đã hoàn thành.
- Dùng unique constraint để ngăn hai lần chạy tạo cùng một bản ghi nghiệp vụ.

Ví dụ luồng xử lý:

```mermaid
flowchart TD
    A[Nhận công việc với job key] --> B[Kiểm tra trạng thái đã xử lý]
    B --> C{Đã hoàn thành?}
    C -- Có --> D[Trả kết quả trước đó / bỏ qua]
    C -- Chưa --> E[Thực hiện side effect có idempotency key]
    E --> F[Commit kết quả và trạng thái]
    F --> G[Đánh dấu hoàn tất]
    E --> H{Lỗi?}
    H -- Tạm thời --> I[Retry theo backoff]
    I --> B
    H -- Vĩnh viễn --> J[Đưa vào DLQ / cần xử lý]
```

Nếu side effect nằm ở hệ thống bên ngoài, cần truyền idempotency key tới hệ thống đó nếu được hỗ trợ. Nếu không, phải thiết kế cơ chế đối soát để nhận biết kết quả đã được thực hiện hay chưa. Retry không thể tự tạo bảo đảm exactly-once cho một giao dịch phân tán.

## 12. Tránh retry storm và kiểm soát tải lên dependency

Khi một dependency gặp sự cố, hàng trăm Job có thể cùng thất bại và retry. Nếu mọi lần thử đều gọi lại ngay, dependency càng quá tải. Một chính sách retry an toàn nên kết hợp:

- Giới hạn số lần thử (`backoffLimit` hoặc retry limit của ứng dụng).
- Exponential backoff để tăng khoảng chờ.
- Jitter để phân tán thời điểm retry giữa các worker.
- Timeout cho từng lời gọi dependency.
- Circuit breaker hoặc tạm dừng consumer khi tỷ lệ lỗi vượt ngưỡng.
- Giới hạn concurrency và rate limit theo khả năng dependency.
- DLQ hoặc hàng chờ cách ly cho dữ liệu lỗi không thể retry.
- Cảnh báo theo queue age, số lần retry, tỷ lệ thất bại và thời gian hoàn thành.

Không nên chỉ tăng `parallelism` để xử lý backlog. Nếu bottleneck nằm ở database hoặc API bên ngoài, tăng số Pod có thể làm dependency sụp đổ nhanh hơn. Tăng concurrency cần dựa trên throughput đo được và giới hạn tài nguyên của hệ thống phụ thuộc.

## 13. Job song song và retry theo từng phần

Một Job có thể xử lý nhiều phần dữ liệu bằng `completions` và `parallelism`. Với workload có thể chia thành các index độc lập, Job hỗ trợ `completionMode: Indexed`. Mỗi Pod nhận một completion index để biết phần dữ liệu cần xử lý.

Ví dụ:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: partitioned-export
spec:
  completionMode: Indexed
  completions: 12
  parallelism: 4
  backoffLimitPerIndex: 2
  maxFailedIndexes: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: exporter
          image: registry.example.com/exporter:1.0.0
          command: ["/app/export"]
```

Ví dụ này minh họa Job Indexed với 12 phần công việc, tối đa bốn Pod chạy đồng thời và giới hạn retry theo index. `backoffLimitPerIndex` và `maxFailedIndexes` phụ thuộc phiên bản Kubernetes hỗ trợ các trường này; cần kiểm tra API version/feature support của cluster. Ứng dụng phải dùng index để xử lý một partition ổn định và bảo đảm lần chạy lại của cùng index là idempotent.

Chia công việc thành index giúp một partition lỗi không nhất thiết làm mất kết quả của mọi partition khác. Tuy nhiên, kết quả tổng chỉ được xem là hoàn tất theo điều kiện của Job và cách ứng dụng tổng hợp các phần thành công/thất bại.

## 14. Lưu lịch sử và dọn dẹp Job

Job hoàn tất vẫn có thể tồn tại để phục vụ kiểm tra trạng thái, Pod condition và event. Nếu không dọn dẹp, cluster có thể tích lũy nhiều Job và Pod đã kết thúc.

Hai cơ chế thường dùng:

- `ttlSecondsAfterFinished` ở Job: TTL-after-finished controller xóa Job và các dependent Pod sau khoảng thời gian kể từ khi Job hoàn tất.
- `successfulJobsHistoryLimit` và `failedJobsHistoryLimit` ở CronJob: giới hạn số Job lịch sử được giữ lại cho từng trạng thái.

Chọn thời gian lưu đủ để đội vận hành điều tra lỗi và đối chiếu kết quả. Việc xóa Job không bảo đảm log đã được lưu; hãy chuyển log, metric và trace tới hệ thống tập trung trước khi tài nguyên bị dọn.

## 15. Chẩn đoán Job và CronJob

Một số lệnh hữu ích:

```bash
# Xem Job và trạng thái hoàn thành
kubectl get jobs -n production
kubectl describe job generate-report -n production

# Xem Pod do Job tạo
kubectl get pods -n production -l job-name=generate-report

# Xem log của Pod
kubectl logs <pod-name> -n production

# Xem log lần chạy trước nếu container được restart trong cùng Pod
kubectl logs <pod-name> -n production --previous

# Xem CronJob và các Job gần đây
kubectl get cronjobs -n production
kubectl describe cronjob daily-reconciliation -n production

# Tạm dừng các lần tạo Job mới theo lịch
kubectl patch cronjob daily-reconciliation -n production \
  --type merge -p '{"spec":{"suspend":true}}'

# Xem event theo thời gian
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

Lệnh `kubectl logs --previous` hữu ích khi container đã restart trong cùng Pod, đặc biệt với `restartPolicy: OnFailure`. Với `restartPolicy: Never`, mỗi lần thử thường tạo Pod khác; cần xem log từng Pod thuộc Job. Nếu TTL đã xóa Pod, chỉ log tập trung mới còn dữ liệu.

### 15.1. Triệu chứng và hướng điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Job ở trạng thái Failed | Vượt `backoffLimit`, hết `activeDeadlineSeconds` hoặc `podFailurePolicy` kết thúc Job | `describe job`, Job conditions, Pod status và exit code |
| Job không tạo Pod | Quota, admission, sai template hoặc controller/API có vấn đề | Events, namespace quota, Job conditions |
| Pod Pending lâu | Thiếu CPU/memory, PVC chưa bind, taint/affinity không phù hợp | `describe pod`, scheduler events, PVC và node capacity |
| Pod ImagePullBackOff | Sai image/tag, registry credential hoặc network | Pod events, image reference và pull secret |
| Pod OOMKilled | Memory limit thấp hoặc ứng dụng tăng bộ nhớ | Container state, memory metrics, request/limit và log |
| Job retry liên tục cùng exit code | Lỗi cấu hình, dữ liệu hoặc logic không thể retry | Exit code, log và phân loại lỗi; giảm retry hoặc dùng `podFailurePolicy` |
| Job chạy quá lâu | Thiếu timeout ứng dụng, dependency treo hoặc deadline quá rộng | Operation timeout, query timeout, `activeDeadlineSeconds` |
| CronJob bỏ lỡ lịch | Controller gián đoạn, `startingDeadlineSeconds` quá ngắn hoặc Job trước chạy lâu với `Forbid` | `describe cronjob`, missed schedule, concurrency policy |
| Nhiều Job chạy chồng lấn | `concurrencyPolicy: Allow` hoặc Job thủ công khác | Kiểm tra Job đang active và tính idempotency |
| Message xuất hiện nhiều lần | Worker bị retry trước khi acknowledge hoặc xử lý side effect chưa idempotent | Consumer log, ack order, idempotency key và DLQ |

## 16. Tình huống thực tế: Job đồng bộ dữ liệu bị timeout

Giả sử Job `daily-reconciliation` đọc 100.000 bản ghi từ hệ thống nguồn và ghi kết quả vào database đích. Một lần chạy có thể mất 20 phút. Trong lúc database failover, một số truy vấn timeout và Pod thoát với exit code khác 0.

Một thiết kế có kiểm soát có thể làm như sau:

1. Đặt timeout riêng cho mỗi truy vấn và giới hạn tổng thời gian một partition xử lý.
2. Chia dữ liệu thành các partition có checkpoint để không phải xử lý lại toàn bộ 100.000 bản ghi.
3. Dùng idempotency key hoặc upsert theo khóa bản ghi để lần chạy lại không tạo dữ liệu trùng.
4. Cấu hình Job `backoffLimit` ở mức hữu hạn và `activeDeadlineSeconds` lớn hơn thời gian tối đa dự kiến nhưng vẫn có giới hạn.
5. Dùng backoff để database có thời gian phục hồi; thêm jitter nếu nhiều partition retry độc lập.
6. Phân loại lỗi dữ liệu không hợp lệ thành lỗi không retry và đưa bản ghi vào khu vực cách ly.
7. Theo dõi thời gian xử lý, số partition retry, tỷ lệ bản ghi lỗi và database latency.
8. Sau khi Job kết thúc, lưu log tập trung và giữ Job trong khoảng thời gian đủ để hậu kiểm.

Nếu Pod bị mất sau khi đã ghi một phần dữ liệu nhưng trước khi Job ghi nhận completion, Pod mới có thể chạy lại partition. Idempotency và checkpoint bảo đảm lần chạy lại tiếp tục an toàn. `backoffLimit` chỉ giới hạn số lần Job thử; nó không bảo đảm kết quả nghiệp vụ không bị trùng.

## 17. Quy trình thiết kế retry và timeout

Khi thiết kế một tác vụ nền, có thể đi theo trình tự:

1. **Xác định đơn vị công việc:** một Job, một completion, một partition hay một message.
2. **Phân loại lỗi:** lỗi tạm thời, lỗi dữ liệu, lỗi cấu hình, lỗi tài nguyên và lỗi logic.
3. **Định nghĩa retry:** số lần tối đa, backoff, jitter và điều kiện dừng.
4. **Đặt timeout theo lớp:** request, dependency, operation, Job deadline và thời gian shutdown.
5. **Thiết kế idempotency:** khóa nghiệp vụ, deduplication, checkpoint hoặc transaction.
6. **Giới hạn concurrency:** bảo đảm dependency có thể chịu tải khi nhiều Job chạy cùng lúc.
7. **Định nghĩa xử lý lỗi cuối:** trạng thái Failed, DLQ, cảnh báo hoặc quy trình can thiệp.
8. **Định nghĩa retention:** giữ Job, Pod, log và bằng chứng đủ lâu để điều tra.
9. **Kiểm thử failure:** ngắt mạng, làm chậm dependency, kill Pod, gửi dữ liệu lỗi và xác minh lần chạy lại.
10. **Theo dõi:** số lần retry, retry delay, Job duration, deadline exceeded, failure rate, queue age và DLQ depth.

## 18. Câu hỏi tự kiểm tra

1. Job khác Deployment ở mục tiêu vòng đời như thế nào?
2. `restartPolicy: Never` khác `OnFailure` trong cách tạo lại Pod và quan sát lần thử ra sao?
3. `backoffLimit` giới hạn điều gì và vì sao không phải timeout?
4. Exponential backoff giúp tránh retry storm như thế nào?
5. `activeDeadlineSeconds` tương tác với `backoffLimit` ra sao?
6. `startingDeadlineSeconds` của CronJob khác `activeDeadlineSeconds` của Job như thế nào?
7. `Forbid` và `Replace` có thể ảnh hưởng lịch chạy ra sao?
8. Vì sao CronJob không bảo đảm mỗi thời điểm lịch chỉ tạo đúng một Job?
9. Idempotency giúp xử lý tình huống side effect đã xảy ra nhưng Pod chưa ghi nhận hoàn tất như thế nào?
10. Retry của Job khác retry của message queue ở điểm nào?
11. Khi nào nên đưa dữ liệu vào DLQ thay vì tiếp tục retry?
12. Vì sao cần lưu log tập trung trước khi TTL controller xóa Job và Pod?

Job và CronJob cung cấp cơ chế điều phối tác vụ hữu hạn, lịch chạy, retry và giới hạn thời gian ở cấp workload. Ứng dụng cần bổ sung phân loại lỗi, timeout cho từng dependency, idempotency, checkpoint và xử lý kết quả không thể retry. Khi các lớp này được thiết kế cùng nhau, tác vụ nền có thể phục hồi trước lỗi tạm thời mà không tạo retry storm, chạy vô hạn hoặc ghi nhận side effect trùng lặp.
