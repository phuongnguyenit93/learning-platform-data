# Xử lý lịch bị lỡ, độ trễ và các lần chạy chồng lấn

Tác vụ nền thường chạy theo lịch để tổng hợp báo cáo, đồng bộ dữ liệu, dọn dữ liệu hết hạn hoặc xử lý batch. Trong Kubernetes, CronJob tạo Job theo biểu thức lịch; Job controller quản lý Pod cho tới khi công việc hoàn tất hoặc thất bại. Tuy nhiên, lịch cron không phải cam kết rằng một tiến trình sẽ bắt đầu chính xác vào giây đã định.

Một lần chạy có thể bắt đầu muộn vì controller đang bận, Pod chưa schedule được, node phải được cấp mới, image kéo chậm hoặc lần chạy trước chưa kết thúc. Một lịch có thể bị bỏ qua khi vượt thời hạn cho phép hoặc chính sách concurrency không cho phép tạo Job mới. Hai lần chạy cũng có thể chồng lấn nếu công việc kéo dài hơn chu kỳ, được kích hoạt từ nhiều nguồn hoặc bị tạo trùng.

Để vận hành tác vụ nền ổn định trong cluster, cần thiết kế rõ thời điểm chạy, giới hạn độ trễ, chính sách xử lý lần chạy trước, khả năng retry, tính idempotent và cách quan sát mỗi lần thực thi. CronJob giúp lập lịch và tạo Job; logic đảm bảo một công việc không bị xử lý sai hoặc lặp tác động vẫn thuộc về ứng dụng.

## 1. CronJob, Job và Pod có trách nhiệm khác nhau

Ba tài nguyên thường phối hợp như sau:

| Tài nguyên | Trách nhiệm | Vòng đời |
| --- | --- | --- |
| `CronJob` | Xác định lịch và tạo Job vào các thời điểm dự kiến | Tồn tại lâu dài; controller theo dõi lịch và trạng thái các Job liên quan |
| `Job` | Theo dõi một lần thực thi cho tới khi đạt số lần hoàn tất mong muốn hoặc thất bại | Được tạo cho từng lượt chạy; có thể retry Pod theo chính sách |
| `Pod` | Chạy container thực hiện công việc | Được Job controller tạo và quản lý; có thể bị thay thế khi thất bại |

CronJob không trực tiếp chạy mã ứng dụng. Khi đến lịch, CronJob controller tạo một Job từ `jobTemplate`; Job controller tạo Pod; scheduler đặt Pod lên node; kubelet khởi động container. Do đó, thời điểm CronJob dự kiến tạo Job và thời điểm mã thực sự bắt đầu chạy là hai mốc khác nhau.

```mermaid
flowchart TD
    A[CronJob schedule đến hạn] --> B[CronJob controller đánh giá lịch]
    B --> C{Có được phép tạo Job?}
    C -->|Không: Forbid hoặc quá deadline| D[Bỏ qua lần chạy]
    C -->|Có| E[Tạo Job]
    E --> F[Job controller tạo Pod]
    F --> G[Scheduler chọn node]
    G --> H[Container thực hiện tác vụ]
    H --> I{Kết quả?}
    I -->|Thành công đủ completions| J[Job Complete]
    I -->|Thất bại| K[Retry theo backoffLimit]
    K --> H
    K -->|Hết retry hoặc deadline| L[Job Failed]
```

## 2. Đọc lịch và xác định thời điểm chạy

CronJob dùng biểu thức cron gồm năm trường:

```text
minute hour day-of-month month day-of-week
```

Ví dụ:

| Biểu thức | Lịch chạy |
| --- | --- |
| `*/5 * * * *` | Mỗi 5 phút |
| `0 * * * *` | Đầu mỗi giờ |
| `30 2 * * *` | 02:30 mỗi ngày |
| `0 3 * * 1` | 03:00 mỗi thứ Hai |
| `0 0 1 * *` | 00:00 ngày đầu mỗi tháng |

Biểu thức cron xác định thời điểm dự kiến, không chỉ định thời gian tối đa mà Job phải hoàn thành. Nếu một công việc chạy 40 phút nhưng lịch lặp mỗi 15 phút, các lượt tiếp theo có thể đến khi lượt trước vẫn đang hoạt động. Khi đó, `concurrencyPolicy` quyết định CronJob xử lý lịch mới ra sao.

### 2.1. Chọn múi giờ tường minh

Trường `.spec.timeZone` cho phép xác định múi giờ của lịch. Nếu bỏ trống, lịch được diễn giải theo múi giờ local của kube-controller-manager; múi giờ này không nhất thiết trùng với timezone của container, node hoặc người vận hành.

Ví dụ dùng UTC:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-reconciliation
  namespace: operations
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reconcile
              image: example/reconcile:1.0
```

`timeZone` được hỗ trợ ổn định từ Kubernetes 1.27. Với cluster cũ hơn, cần kiểm tra phiên bản API và hành vi controller trước khi dùng. Không nhúng `TZ` hoặc `CRON_TZ` vào trường `schedule`; hãy dùng trường `timeZone` được API hỗ trợ.

Với lịch theo giờ địa phương có thay đổi daylight saving time (DST), một thời điểm có thể bị bỏ qua hoặc xuất hiện hai lần tùy quy tắc chuyển giờ. Nếu tác vụ cần lịch đều đặn, có thể dự đoán và đối soát dễ dàng, UTC thường là lựa chọn đơn giản hơn. Nếu nghiệp vụ bắt buộc theo giờ địa phương, phải định nghĩa cách xử lý ngày chuyển DST.

### 2.2. Schedule không phải thời gian bắt đầu chính xác

CronJob controller kiểm tra lịch theo chu kỳ, không khởi chạy một tiến trình đúng từng giây. Sau khi Job được tạo, Pod vẫn cần qua admission, scheduling, image pull, volume mount và startup. Không dùng CronJob cho tác vụ yêu cầu độ chính xác mili giây hoặc deadline thời gian thực nghiêm ngặt.

Nếu công việc cần chạy đúng thời điểm theo nghiệp vụ, hãy thiết kế hệ thống có hàng đợi, scheduler chuyên dụng hoặc dịch vụ điều phối phù hợp; Kubernetes CronJob có thể đóng vai trò bộ kích hoạt định kỳ nhưng không thay thế bộ lập lịch thời gian thực.

## 3. Lịch bị lỡ (missed schedule) là gì?

Một lịch bị lỡ là thời điểm chạy dự kiến mà CronJob controller không tạo Job tương ứng. Điều này có thể xảy ra vì:

- CronJob đang bị `suspend`.
- `concurrencyPolicy: Forbid` và Job trước vẫn đang hoạt động.
- Controller manager hoặc API server tạm thời không hoạt động.
- Controller không thể tạo Job do lỗi API, quota hoặc admission.
- Lịch bị trễ vượt quá `startingDeadlineSeconds`.
- Có quá nhiều lịch bị lỡ để controller xử lý theo giới hạn an toàn.

Lịch bị lỡ không đồng nghĩa Kubernetes sẽ tự xếp hàng tất cả các lượt cũ để chạy bù. Cần hiểu `startingDeadlineSeconds`, `suspend` và giới hạn số missed schedules để chọn hành vi phù hợp.

### 3.1. `startingDeadlineSeconds` giới hạn độ trễ cho phép

`startingDeadlineSeconds` là khoảng thời gian tối đa sau thời điểm lịch dự kiến mà CronJob còn được phép bắt đầu Job. Nếu controller phát hiện lịch quá hạn so với giá trị này, lần chạy đó bị xem là missed và không tạo Job.

Ví dụ:

```yaml
spec:
  schedule: "*/10 * * * *"
  startingDeadlineSeconds: 120
```

Với lịch mỗi 10 phút và deadline 120 giây, nếu controller chỉ phát hiện lần chạy sau thời điểm dự kiến 30 giây thì vẫn có thể tạo Job trễ. Nếu phát hiện sau 3 phút, lịch đó đã quá hạn và bị bỏ qua.

Deadline là giới hạn chấp nhận trễ, không phải cam kết Job sẽ bắt đầu trong 120 giây. Pod vẫn có thể Pending hoặc chờ node cấp mới sau khi Job được tạo.

CronJob controller thường kiểm tra lịch khoảng mỗi 10 giây. Vì vậy, không nên đặt `startingDeadlineSeconds` nhỏ hơn 10 giây; giá trị quá nhỏ có thể khiến controller không có cơ hội quan sát lịch trong cửa sổ cho phép. Chu kỳ thực tế phụ thuộc phiên bản và trạng thái control plane.

### 3.2. Giới hạn hơn 100 lịch bị lỡ

Khi không đặt `startingDeadlineSeconds`, controller tính số lịch bị lỡ từ lần chạy gần nhất. Khi đặt deadline, controller chỉ xét các lịch nằm trong cửa sổ đó. Nếu số lịch bị lỡ vượt 100, controller không tạo Job và ghi nhận lỗi về việc có quá nhiều missed schedules.

Ví dụ CronJob chạy mỗi phút và controller không hoạt động trong nhiều giờ. Khi khôi phục, số lần dự kiến bị lỡ có thể vượt 100. Controller sẽ không tạo hàng trăm Job cùng lúc. Cần xử lý backlog bằng quy trình riêng nếu nghiệp vụ yêu cầu phát lại từng khoảng thời gian.

Không nên dùng CronJob như hàng đợi lưu mọi sự kiện. Nếu mỗi kỳ cần được xử lý chính xác một lần hoặc cần phát lại toàn bộ kỳ còn thiếu, hãy lưu các kỳ cần xử lý trong database/queue với trạng thái, khóa duy nhất và cơ chế retry riêng.

## 4. Xử lý CronJob bị suspend và chạy bù

`spec.suspend: true` ngăn CronJob tạo các Job mới trong thời gian bị suspend. Các Job đã chạy không bị dừng chỉ vì CronJob chuyển sang suspend.

Khi bỏ suspend:

- Các lịch diễn ra trong thời gian suspend được tính là missed schedules.
- Nếu không đặt `startingDeadlineSeconds`, controller có thể tạo một Job cho lịch bị lỡ gần nhất nếu số missed schedules chưa vượt giới hạn.
- Nếu có deadline, controller chỉ xem xét các lịch còn nằm trong cửa sổ deadline.
- Controller không tạo một Job riêng cho từng lịch bị lỡ như một hàng đợi replay đầy đủ.

Ví dụ tạm dừng CronJob trong thời gian bảo trì:

```bash
kubectl patch cronjob daily-reconciliation -n operations \
  --type merge -p '{"spec":{"suspend":true}}'

# Sau khi bảo trì và xác minh hệ thống
kubectl patch cronjob daily-reconciliation -n operations \
  --type merge -p '{"spec":{"suspend":false}}'
```

Trước khi unsuspend, cần quyết định có nên chạy bù hay không. Một tác vụ gửi hóa đơn hoặc tính phí có thể không an toàn nếu chạy muộn cho mọi kỳ đã qua. Tác vụ tổng hợp báo cáo có thể cần chạy lại kỳ gần nhất. Quyết định này thuộc nghiệp vụ, không thể suy ra chỉ từ trạng thái CronJob.

Nếu cần xử lý các kỳ bị lỡ, nên tạo một quy trình backfill rõ ràng với khoảng thời gian bắt đầu/kết thúc, giới hạn concurrency, idempotency key và trạng thái tiến độ. Không tạo hàng trăm Job thủ công mà không kiểm soát tải lên database và dependency.

## 5. Ngăn các lần chạy chồng lấn bằng concurrencyPolicy

CronJob hỗ trợ ba chính sách:

| Chính sách | Hành vi khi Job trước vẫn hoạt động | Phù hợp khi |
| --- | --- | --- |
| `Allow` | Cho phép tạo Job mới; nhiều Job có thể chạy đồng thời | Mỗi lượt độc lập và ứng dụng chịu được concurrency |
| `Forbid` | Bỏ qua lịch mới khi Job trước chưa hoàn tất | Chỉ nên có một lượt của CronJob hoạt động tại một thời điểm |
| `Replace` | Yêu cầu thay thế Job đang hoạt động bằng Job của lịch mới | Lượt mới quan trọng hơn lượt cũ và công việc có thể bị dừng an toàn |

Mặc định là `Allow` nếu không khai báo. `concurrencyPolicy` chỉ áp dụng cho các Job do cùng một CronJob tạo ra. Nó không ngăn Job được tạo thủ công, từ CronJob khác hoặc từ hệ thống bên ngoài chạy đồng thời với Job hiện tại.

### 5.1. `Allow`: chỉ dùng khi lượt chạy độc lập

`Allow` thích hợp khi mỗi Job xử lý một partition hoặc một khoảng dữ liệu riêng, hoặc ứng dụng đã thiết kế để nhiều worker cùng chạy mà không tranh chấp.

Nếu mọi Job cùng quét và cập nhật một bảng, `Allow` có thể gây:

- Hai lượt cùng xử lý một bản ghi.
- Ghi trùng hoặc gửi thông báo lặp.
- Tranh chấp lock và tăng tải database.
- Một lượt đọc dữ liệu chưa được lượt trước commit.
- Kết quả không xác định khi các lượt cập nhật cùng đối tượng.

Hãy phân vùng dữ liệu, dùng claim/lease hoặc khóa duy nhất và đảm bảo thao tác idempotent trước khi cho phép concurrency.

### 5.2. `Forbid`: bỏ qua lượt mới, không xếp hàng tất cả lượt

Với `Forbid`, nếu Job trước vẫn hoạt động tại thời điểm lịch mới đến, CronJob không tạo Job mới cho thời điểm đó. Lịch bị bỏ qua được tính là missed schedule.

Ví dụ tác vụ chạy mỗi 15 phút nhưng có một lần chạy kéo dài 40 phút. Các lịch tới trong lúc Job cũ còn hoạt động có thể bị bỏ qua. Khi Job cũ hoàn tất, controller có thể tạo một Job cho một lịch bị lỡ còn hợp lệ theo deadline; không có nghĩa mọi lịch bị bỏ qua sẽ được chạy tuần tự.

`Forbid` hữu ích khi không muốn hai lượt cùng CronJob chồng lấn. Tuy nhiên, nó không bảo đảm mutex toàn hệ thống vì một người vận hành vẫn có thể tạo Job thủ công hoặc một CronJob khác có thể gọi cùng logic.

### 5.3. `Replace`: thay thế không phải hủy tức thì

`Replace` yêu cầu controller thay Job đang hoạt động bằng Job của lịch mới. Pod của Job cũ vẫn cần thời gian kết thúc theo grace period; tiến trình có thể đang thực hiện side effect hoặc chưa kịp rollback transaction.

Không chọn `Replace` chỉ để “luôn chạy lượt mới nhất”. Nếu công việc cũ không hỗ trợ hủy an toàn, Job mới có thể bắt đầu trong khi tác động bên ngoài của Job cũ chưa được hoàn tất hoặc chưa được xác nhận dừng. Hãy dùng checkpoint, cancellation handling, idempotency và fencing nếu chọn chính sách này.

### 5.4. Ví dụ cấu hình Forbid

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: hourly-report
  namespace: analytics
spec:
  schedule: "0 * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example/report:2.1
```

Trong ví dụ, mỗi giờ CronJob dự kiến tạo một Job. Nếu Job trước còn hoạt động, lịch mới có thể bị bỏ qua; deadline 300 giây giới hạn khoảng trễ được chấp nhận. Job có tối đa hai lần retry theo `backoffLimit` và giới hạn thời gian hoạt động 30 phút.

## 6. `backoffLimit` và `activeDeadlineSeconds` giải quyết vấn đề khác nhau

Job có thể thất bại do lỗi tạm thời như network timeout, Pod bị node eviction hoặc dịch vụ phụ thuộc không phản hồi. Job controller có thể tạo Pod thử lại theo `backoffLimit`.

- `backoffLimit` giới hạn số lần thất bại được phép trước khi Job bị đánh dấu Failed.
- `activeDeadlineSeconds` giới hạn tổng thời gian Job được phép hoạt động tính từ khi Job bắt đầu; khi vượt ngưỡng, Job bị đánh dấu thất bại và các Pod liên quan bị kết thúc.

`activeDeadlineSeconds` có mức ưu tiên cao hơn `backoffLimit`: nếu deadline hết trước khi đủ số lần retry, Job vẫn bị kết thúc. Thời gian này không phải `startingDeadlineSeconds`; một trường giới hạn thời gian bắt đầu sau lịch, trường còn lại giới hạn thời gian hoạt động sau khi Job bắt đầu.

Ví dụ:

```yaml
jobTemplate:
  spec:
    backoffLimit: 4
    activeDeadlineSeconds: 3600
    template:
      spec:
        restartPolicy: Never
        containers:
          - name: importer
            image: example/importer:1.0
```

Backoff retry của Job tăng dần theo thời gian, thường theo chuỗi 10 giây, 20 giây, 40 giây và tiếp tục tăng tới giới hạn 6 phút. Không nên xem retry là cơ chế sửa lỗi logic; một lỗi dữ liệu hoặc bug xác định có thể lặp lại ở mọi lần thử.

### 6.1. Chọn deadline theo mục tiêu nghiệp vụ

Deadline cần đủ dài cho một lượt chạy bình thường, bao gồm thời gian queue, xử lý, retry hợp lý và shutdown. Nếu quá ngắn, Job khỏe có thể bị kết thúc khi tải cao. Nếu quá dài, một Job bị treo có thể giữ `Forbid` và làm bỏ qua nhiều lịch kế tiếp.

Hãy xác định:

- Thời gian chạy p50/p95/p99 của tác vụ.
- Thời gian retry và backoff tối đa.
- Thời gian chờ dependency và timeout cho từng request.
- Thời gian cần để checkpoint hoặc kết thúc an toàn.
- Khoảng cách giữa các lịch và mức trễ nghiệp vụ cho phép.

## 7. Job completions, parallelism và tác vụ dài

Job hỗ trợ điều khiển số lần hoàn tất mong muốn và số Pod chạy song song:

- `completions`: số lần hoàn tất thành công cần đạt.
- `parallelism`: số Pod tối đa được chạy đồng thời để hoàn thành Job.
- `completionMode: Indexed`: gán index cho từng phần việc khi chia một Job thành nhiều task có index.

Ví dụ một Job cần xử lý 100 partition với tối đa 10 worker đồng thời:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: reindex-catalog
  namespace: maintenance
spec:
  completions: 100
  parallelism: 10
  completionMode: Indexed
  backoffLimit: 5
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: reindex
          image: example/reindex:1.0
          env:
            - name: JOB_COMPLETION_INDEX
              valueFrom:
                fieldRef:
                  fieldPath: metadata.annotations['batch.kubernetes.io/job-completion-index']
```

Ví dụ minh họa việc chia task theo index; ứng dụng cần xác định partition từ index và lưu trạng thái hoàn thành một cách idempotent. Nếu một index chạy lại, worker không được tạo tác động trùng.

Với tác vụ dài hơn chu kỳ cron, cần cân nhắc:

- Tăng khoảng cách lịch nếu mỗi lượt cần hoàn tất trước lượt kế tiếp.
- Dùng `Forbid` nếu có thể bỏ qua kỳ mới trong lúc lượt cũ còn chạy.
- Dùng `Allow` chỉ khi các lượt độc lập và có giới hạn concurrency.
- Dùng hàng đợi/worker lâu dài nếu công việc thực chất là xử lý liên tục.
- Tách tác vụ thành các partition/checkpoint để tiếp tục sau khi Pod bị thay thế.

CronJob không phải hệ thống workflow cho chuỗi bước dài có dependency phức tạp, fan-out/fan-in, approval hoặc retry từng bước. Với nhu cầu đó, nên cân nhắc workflow engine hoặc hàng đợi chuyên dụng.

## 8. Ngăn xử lý trùng bằng idempotency và khóa phân tán

CronJob cung cấp cơ chế lập lịch gần đúng, không cam kết exactly-once. Trong một số tình huống, hai Job có thể được tạo cho cùng một thời điểm hoặc không Job nào được tạo. Do đó, chương trình chạy trong Job phải chịu được việc thực thi lặp.

### 8.1. Idempotency key theo kỳ công việc

Tạo một khóa duy nhất cho mỗi đơn vị nghiệp vụ cần xử lý, ví dụ:

```text
daily-invoice:customer-481:2026-12-02
```

Database có thể dùng unique constraint trên khóa này để bảo đảm một kỳ chỉ được ghi nhận một lần. Khi Job chạy lại, ứng dụng đọc trạng thái đã xử lý và trả kết quả cũ hoặc tiếp tục phần chưa hoàn tất.

Idempotency key cần đại diện cho kỳ nghiệp vụ, không chỉ Job UID. Nếu Job được tạo lại cho cùng kỳ, UID khác nhau nhưng key nghiệp vụ vẫn phải giống nhau.

### 8.2. Claim công việc bằng transaction hoặc lease

Nếu nhiều worker có thể cùng nhận một partition, dùng cơ chế claim có tính nguyên tử. Ví dụ database transaction có thể insert một row với unique key; chỉ một worker thành công. Với lease, worker nhận quyền xử lý trong một khoảng thời gian và gia hạn khi còn làm việc.

Lease cần có:

- Chủ sở hữu (owner) hoặc token nhận dạng lượt chạy.
- Thời điểm hết hạn và quy tắc gia hạn.
- Cơ chế takeover khi worker chết.
- Fencing token tăng đơn điệu để hệ thống đích từ chối writer cũ sau khi lease đã được cấp cho writer mới.
- Checkpoint và trạng thái hoàn tất được lưu bền vững.

Chỉ dùng một file lock trong filesystem của Pod không bảo vệ được nhiều Pod trên node khác nhau. Lock phải nằm trong một hệ thống chia sẻ có tính nhất quán phù hợp.

### 8.3. Không giữ lock vô thời hạn

Nếu Pod bị kill hoặc node mất kết nối, lock không có thời hạn có thể làm công việc bị khóa vĩnh viễn. Dùng lease timeout, heartbeat và fencing để worker mới có thể tiếp quản an toàn. Cũng cần xử lý trường hợp worker cũ sống lại sau khi lease đã hết hạn.

### 8.4. Transaction và side effect bên ngoài

Một Job có thể commit database rồi bị mất kết nối trước khi ghi nhận thành công. Job controller thấy Pod thất bại và chạy lại; lần chạy mới không biết transaction trước đã commit hay chưa.

Với thao tác có side effect như gửi email, tạo hóa đơn hoặc gọi payment API:

- Dùng idempotency key được dịch vụ đích hỗ trợ.
- Lưu trạng thái request và response trong database.
- Dùng outbox pattern khi cần ghi database và phát sự kiện.
- Không đánh dấu hoàn tất trước khi side effect được xác nhận.
- Có quy trình đối soát cho trạng thái không xác định.

## 9. Lịch bị lỡ cần xử lý theo ngữ nghĩa nghiệp vụ

Không phải mọi missed schedule đều nên chạy bù.

| Loại tác vụ | Cách xử lý khi lỡ lịch |
| --- | --- |
| Tổng hợp snapshot trạng thái hiện tại | Có thể chỉ cần chạy một lượt mới nhất nếu kết quả bao phủ dữ liệu hiện tại |
| Tính báo cáo theo từng ngày | Cần xác định từng ngày bị thiếu và backfill theo khoảng ngày |
| Gửi hóa đơn hoặc thanh toán định kỳ | Phải kiểm tra kỳ đã phát sinh side effect chưa; dùng khóa duy nhất và đối soát trước khi chạy bù |
| Dọn dữ liệu hết hạn | Có thể chạy lại nếu thao tác idempotent và có batch limit |
| Đồng bộ incremental | Cần checkpoint/offset để tiếp tục từ vị trí đã xác nhận |
| Refresh cache | Có thể bỏ qua lượt cũ nếu lượt mới tạo được snapshot đầy đủ và thay thế an toàn |

Với backfill, truyền khoảng thời gian cần xử lý như tham số rõ ràng thay vì dựa vào `now()` trong container. Lưu `period_start`, `period_end`, source watermark và trạng thái hoàn tất để có thể retry đúng phạm vi.

## 10. Quan sát độ trễ và trạng thái từng lần chạy

Để chẩn đoán, cần tách các mốc thời gian:

| Mốc | Ý nghĩa |
| --- | --- |
| Scheduled time | Thời điểm cron dự kiến kích hoạt |
| Job creation time | Thời điểm API server ghi nhận Job |
| Pod creation time | Thời điểm Job controller tạo Pod |
| Pod scheduled time | Thời điểm scheduler gán node |
| Container start time | Thời điểm container bắt đầu chạy |
| Completion time | Thời điểm Job hoàn tất hoặc thất bại |

Các chỉ số nên theo dõi:

- Schedule lateness: Job creation time trừ scheduled time.
- Queue/scheduling delay: Pod scheduled time trừ Pod creation time.
- Startup delay: container start hoặc Ready trừ scheduled time.
- Runtime duration: completion time trừ container start time.
- Job success/failure rate và retry count.
- Số Job active, missed schedules và Job bị bỏ qua do concurrency.
- Overlap count, lease conflict và idempotency duplicate count.
- Backlog/backfill age và thời gian xử lý từng kỳ.

CronJob có các trường trạng thái như `lastScheduleTime` và `lastSuccessfulTime`. Chúng hữu ích để kiểm tra lần tạo Job và lần thành công gần nhất, nhưng không thay thế metrics chi tiết cho từng Pod hoặc kỳ nghiệp vụ.

Gắn nhãn hoặc annotation theo `cronjob`, `job`, `schedule-period`, `application-version` và correlation ID. Tránh dùng Job UID làm idempotency key nghiệp vụ vì mỗi lần tạo lại có UID khác.

## 11. Cleanup Job và giữ lịch sử

CronJob giữ lịch sử Job hoàn tất bằng:

- `successfulJobsHistoryLimit`: số Job thành công gần nhất được giữ lại.
- `failedJobsHistoryLimit`: số Job thất bại gần nhất được giữ lại.

Giá trị mặc định thường là 3 Job thành công và 1 Job thất bại. Đặt về 0 có nghĩa controller không giữ các Job tương ứng sau khi hoàn tất theo cơ chế dọn history. Nếu cần điều tra lỗi, không nên xóa lịch sử quá sớm.

Job cũng hỗ trợ `ttlSecondsAfterFinished` để TTL-after-finished controller xóa Job sau một khoảng thời gian kể từ khi hoàn tất. Ví dụ:

```yaml
spec:
  successfulJobsHistoryLimit: 5
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      ttlSecondsAfterFinished: 86400
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: cleanup
              image: example/cleanup:1.0
```

Retention của CronJob history và TTL của Job cần được phối hợp. TTL ngắn có thể xóa Job trước khi đội vận hành thu thập log hoặc audit. Log và metrics nên được chuyển tới hệ thống quan sát tập trung có retention độc lập.

## 12. Các nguyên nhân thường gặp khiến lịch trễ hoặc không chạy

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không có Job ở thời điểm dự kiến | CronJob suspend, timezone sai, controller lỗi hoặc schedule không hợp lệ | `kubectl describe cronjob`, kiểm tra `suspend`, `schedule`, `timeZone` và controller events |
| Job không được tạo sau thời gian outage dài | Hơn 100 missed schedules hoặc deadline đã hết | Kiểm tra event/log controller và `startingDeadlineSeconds` |
| Job bị bỏ qua khi lượt trước còn chạy | `concurrencyPolicy: Forbid` | Kiểm tra Job active và missed schedule |
| Job mới thay Job cũ nhưng tác vụ vẫn có side effect | `Replace` không dừng ngay hoặc ứng dụng không hỗ trợ cancellation | Kiểm tra termination, external request và idempotency |
| Job tạo đúng giờ nhưng Pod Pending | Thiếu CPU/memory, quota, taint, affinity hoặc PVC | `kubectl describe pod`, node allocatable, ResourceQuota và events |
| Pod start chậm | Image pull, init container, volume mount hoặc node provisioning | Pod events, container state và node autoscaler |
| Job chạy quá lâu và chặn lịch sau | Thiếu deadline, deadlock hoặc dependency chậm | Runtime metrics, logs, `activeDeadlineSeconds`, timeout và lease |
| Job thất bại rồi retry lặp lại cùng lỗi | Bug logic, dữ liệu sai hoặc dependency không phục hồi | Pod logs, backoff, `backoffLimit`, dependency health |
| Hai Job cùng xử lý một kỳ | Allow, Job thủ công, CronJob khác hoặc controller tạo trùng | Job owner references, idempotency key, lock/lease và audit |
| Job bị xóa trước khi điều tra | History limit hoặc TTL quá ngắn | CronJob spec, Job TTL và centralized logs |

## 13. Lệnh kiểm tra và vận hành

```bash
# Xem lịch và trạng thái CronJob
kubectl get cronjobs -n operations
kubectl describe cronjob daily-reconciliation -n operations

# Xem các Job được tạo và trạng thái
kubectl get jobs -n operations --sort-by=.metadata.creationTimestamp
kubectl describe job <job-name> -n operations

# Xem Pod, event và log
kubectl get pods -n operations -l job-name=<job-name>
kubectl describe pod <pod-name> -n operations
kubectl logs job/<job-name> -n operations

# Tạm dừng hoặc tiếp tục lịch
kubectl patch cronjob daily-reconciliation -n operations \
  --type merge -p '{"spec":{"suspend":true}}'

kubectl patch cronjob daily-reconciliation -n operations \
  --type merge -p '{"spec":{"suspend":false}}'

# Tạo một Job thủ công từ CronJob để kiểm tra
kubectl create job manual-reconciliation \
  --from=cronjob/daily-reconciliation -n operations
```

Job tạo thủ công từ CronJob không nằm trong cùng phạm vi điều khiển concurrency của CronJob. Trước khi chạy lệnh manual, hãy kiểm tra xem lượt scheduled có đang hoạt động hay không và bảo đảm ứng dụng có idempotency/lock nếu chạy đồng thời có thể gây tác động trùng.

## 14. Quy trình thiết kế một CronJob đáng tin cậy

1. **Xác định kỳ nghiệp vụ:** công việc chạy cho khoảng thời gian nào và có cần chạy bù từng kỳ không?
2. **Chọn schedule và timezone:** ưu tiên UTC nếu phù hợp; định nghĩa cách xử lý DST nếu dùng giờ địa phương.
3. **Đặt giới hạn trễ:** chọn `startingDeadlineSeconds` theo mức lateness được chấp nhận.
4. **Chọn concurrency policy:** Allow, Forbid hoặc Replace dựa trên khả năng chạy song song và hủy công việc.
5. **Đặt runtime deadline và retry:** cấu hình `activeDeadlineSeconds`, `backoffLimit`, timeout và backoff phù hợp.
6. **Thiết kế idempotency:** dùng khóa duy nhất theo kỳ, transaction, lease hoặc fencing token nếu nhiều worker có thể tranh chấp.
7. **Thiết kế checkpoint:** lưu tiến độ bền vững để có thể tiếp tục sau restart hoặc timeout.
8. **Giới hạn tài nguyên:** đặt requests/limits, concurrency và batch size để không làm quá tải dependency.
9. **Thiết kế observability:** ghi nhận scheduled time, actual start, completion, lateness, retry và kết quả nghiệp vụ.
10. **Thiết kế cleanup:** giữ đủ Job history để điều tra và chuyển log ra hệ thống tập trung.
11. **Xác định runbook missed schedule:** quyết định bỏ qua, chạy lượt mới nhất hay backfill từng kỳ.
12. **Diễn tập overlap/failure:** thử chạy lâu hơn chu kỳ, Pod bị kill, controller gián đoạn và Job bị tạo lại.

## 15. Ví dụ hoàn chỉnh: CronJob đồng bộ dữ liệu theo giờ

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: partner-sync
  namespace: integrations
spec:
  schedule: "5 * * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 180
  concurrencyPolicy: Forbid
  suspend: false
  successfulJobsHistoryLimit: 5
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 3
      activeDeadlineSeconds: 2400
      ttlSecondsAfterFinished: 86400
      template:
        metadata:
          labels:
            app: partner-sync
        spec:
          restartPolicy: Never
          containers:
            - name: sync
              image: example/partner-sync:3.2.0
              args:
                - "--period=previous-hour"
              env:
                - name: IDEMPOTENCY_SCOPE
                  value: partner-sync
              resources:
                requests:
                  cpu: "250m"
                  memory: "256Mi"
                limits:
                  cpu: "1"
                  memory: "1Gi"
```

Trong ví dụ:

- Job dự kiến chạy ở phút thứ 5 mỗi giờ theo UTC.
- Nếu controller phát hiện trễ quá 180 giây, lượt đó không còn được bắt đầu.
- `Forbid` bỏ qua lịch mới khi Job trước chưa kết thúc.
- Job có tối đa ba lần thất bại được phép và giới hạn hoạt động 40 phút.
- Job history giữ lại một số lần chạy gần nhất; TTL cho phép dọn Job sau một ngày.
- Ứng dụng phải tự xác định khoảng giờ trước đó, lưu idempotency key theo kỳ và hỗ trợ retry an toàn.

Các giá trị trong ví dụ là điểm bắt đầu để thảo luận, không phải cấu hình tối ưu cho mọi workload. Cần hiệu chỉnh theo thời gian chạy, độ trễ nguồn dữ liệu, quota, downstream rate limit và mức trễ nghiệp vụ cho phép.

## 16. Bài thực hành

### Bài 1: Quan sát missed schedule

Tạo CronJob lab chạy mỗi phút, đặt `startingDeadlineSeconds` ngắn vừa đủ cho môi trường thử nghiệm. Tạm suspend CronJob trong vài phút rồi unsuspend. Quan sát Job nào được tạo, event và trạng thái `lastScheduleTime`.

Trả lời: Kubernetes có tạo lại từng Job cho mọi phút bị lỡ không? Deadline ảnh hưởng thế nào tới lượt chạy được xem xét?

### Bài 2: So sánh concurrencyPolicy

Tạo CronJob chạy mỗi phút nhưng chương trình ngủ trong 90 giây. Thử lần lượt `Allow`, `Forbid` và `Replace` trong namespace lab. Quan sát số Job active, Pod terminating, missed schedules và tác động tới log.

Trả lời: Chính sách nào cho phép overlap? Vì sao `Replace` không đồng nghĩa process cũ dừng tức thì?

### Bài 3: Xử lý Job trùng idempotently

Viết tác vụ lab ghi một kết quả theo khóa `task-name + period`. Tạo hai Job cùng kỳ, sau đó bảo đảm database chỉ ghi nhận một kết quả nghiệp vụ. Thử dừng Pod sau commit nhưng trước khi Job báo Complete rồi cho Job retry.

Trả lời: Vì sao Job UID không phù hợp làm khóa idempotency cho kỳ nghiệp vụ?

### Bài 4: Retry và active deadline

Tạo Job có lỗi tạm thời rồi tự phục hồi, cấu hình `backoffLimit` và `activeDeadlineSeconds`. Quan sát thời gian retry và trạng thái cuối. Sau đó tạo lỗi xác định để xem retry có giúp ích không.

### Bài 5: Backfill một khoảng thời gian

Tạo một danh sách các kỳ dữ liệu bị thiếu trong lab. Viết lệnh hoặc Job tham số hóa `period_start`/`period_end`, xử lý từng kỳ với concurrency giới hạn và idempotency key. Đối chiếu kết quả sau khi chạy lại.

## 17. Checklist vận hành

- [ ] Schedule và timezone đã được xác định tường minh chưa?
- [ ] Có hiểu độ chính xác thực tế của CronJob controller và độ trễ Pod startup không?
- [ ] `startingDeadlineSeconds` phù hợp với lateness được chấp nhận chưa?
- [ ] Đã tính giới hạn hơn 100 missed schedules và hành vi khi suspend/unsuspend chưa?
- [ ] Có runbook quyết định bỏ qua, chạy lượt mới nhất hay backfill từng kỳ không?
- [ ] `concurrencyPolicy` phù hợp với thời gian chạy và khả năng overlap không?
- [ ] Đã hiểu `Forbid` bỏ qua lịch thay vì xếp hàng mọi lượt chưa?
- [ ] Có xử lý an toàn việc hủy Job nếu dùng `Replace` không?
- [ ] `backoffLimit`, `activeDeadlineSeconds` và timeout phù hợp chưa?
- [ ] Job có idempotency key theo kỳ nghiệp vụ và cơ chế chống xử lý trùng không?
- [ ] Lease/lock có expiry, heartbeat và fencing nếu cần không?
- [ ] Có checkpoint để tiếp tục sau restart hoặc retry không?
- [ ] Resource requests/limits và parallelism có bảo vệ dependency không?
- [ ] Có quan sát schedule lateness, start delay, runtime, failures và overlap không?
- [ ] Job history/TTL có giữ đủ dữ liệu điều tra và log đã được lưu tập trung chưa?
- [ ] Đã thử controller outage, Pod failure, missed schedule và duplicate execution trong lab chưa?

Người học nắm vững chủ đề khi có thể giải thích vì sao CronJob có thể chạy trễ hoặc bỏ lỡ lịch, chọn đúng `startingDeadlineSeconds` và `concurrencyPolicy`, đồng thời thiết kế Job chịu được retry và thực thi trùng. Mục tiêu là bảo đảm mỗi kỳ nghiệp vụ được xử lý có kiểm soát, có thể quan sát, chạy bù an toàn và không tạo side effect lặp khi cluster hoặc tiến trình gặp sự cố.
