# Giới hạn bảo đảm chạy đúng một lần và yêu cầu chống xử lý trùng

Một tác vụ nền có thể được khởi chạy nhiều lần dù người vận hành chỉ tạo một Job hoặc khai báo một lịch CronJob. Container có thể hoàn thành thao tác ghi dữ liệu nhưng mất kết nối trước khi Kubernetes ghi nhận Pod đã hoàn tất. Job controller nhìn thấy lần chạy chưa được xác nhận và tạo Pod thử lại. Lần thử mới có thể thực hiện lại cùng một thao tác, khiến hóa đơn bị ghi hai lần, email được gửi lặp hoặc một khoản tiền bị trừ nhiều lần.

Kubernetes Job và CronJob quản lý vòng đời tác vụ, số lần hoàn tất, lịch chạy và retry. Chúng không cung cấp giao dịch nguyên tử xuyên suốt từ tiến trình trong Pod đến database, message broker hoặc API bên ngoài. Vì vậy, không thể suy ra bảo đảm exactly-once chỉ từ việc Job có một completion, CronJob có một schedule hoặc Pod kết thúc với exit code 0.

Để vận hành tác vụ nền an toàn, cần phân biệt lần chạy với thao tác nghiệp vụ, dự đoán khả năng retry và thiết kế xử lý trùng. Một hệ thống thường đạt được hiệu ứng **effectively-once** bằng cách kết hợp delivery có retry với idempotency key, deduplication, transaction và kiểm soát đồng thời. Đây là trách nhiệm của ứng dụng và hệ thống lưu trữ/phụ thuộc, bên cạnh cơ chế điều phối của Kubernetes.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu vòng đời workload, tự phục hồi, scheduling và điều phối tác vụ trên cluster. Bài học này tập trung vào giới hạn bảo đảm chạy đúng một lần và yêu cầu chống xử lý trùng đối với Job/CronJob, từ đó thiết kế tác vụ có thể retry an toàn và kiểm chứng được kết quả.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt at-most-once, at-least-once, exactly-once và effectively-once.
- Giải thích vì sao Job/CronJob không bảo đảm một side effect chỉ xảy ra đúng một lần.
- Nhận diện các tình huống tạo retry, duplicate Job hoặc overlapping execution.
- Chọn concurrencyPolicy, backoffLimit, activeDeadlineSeconds và startingDeadlineSeconds phù hợp.
- Thiết kế idempotency key ổn định và cơ chế deduplication ở nơi lưu trạng thái nghiệp vụ.
- Áp dụng transaction, unique constraint, inbox/outbox, lease và fencing để kiểm soát xử lý trùng.
- Kiểm thử retry, crash, timeout và chạy đồng thời mà không tạo side effect lặp.

## 1. Phân biệt lần chạy và thao tác nghiệp vụ

Một lần chạy (execution attempt) là một lần tiến trình hoặc Pod thực hiện chương trình. Một thao tác nghiệp vụ (logical operation) là công việc cần được hoàn thành, chẳng hạn thanh toán hóa đơn tháng 11 cho khách hàng A hoặc tổng hợp báo cáo của ngày 2026-12-01.

Một thao tác nghiệp vụ có thể được thực hiện qua nhiều lần chạy:

- Lần đầu ghi dữ liệu thành công nhưng Pod bị mất trước khi Job controller ghi nhận trạng thái hoàn tất.
- Lần thứ hai chạy lại vì controller chưa biết thao tác trước đã thành công.
- Lần thứ ba được tạo bởi người vận hành khi thấy Job ở trạng thái chưa rõ.
- Một CronJob khác hoặc một hệ thống bên ngoài cũng có thể gửi cùng yêu cầu.

Nếu chương trình coi mỗi lần chạy là một công việc mới, các lần thử có thể tạo ra nhiều kết quả. Nếu chương trình nhận diện cùng một thao tác bằng một định danh ổn định và kiểm tra kết quả đã xử lý, nó có thể bỏ qua lần lặp hoặc trả lại kết quả cũ.

### Bốn cách mô tả delivery semantics

| Semantics | Ý nghĩa | Rủi ro chính |
|---|---|---|
| At-most-once | Một thao tác được thử tối đa một lần | Có thể mất thao tác nếu lần thử thất bại hoặc kết quả không được xác nhận |
| At-least-once | Hệ thống tiếp tục thử cho đến khi có xác nhận hoặc hết chính sách retry | Một thao tác có thể được thực hiện nhiều lần |
| Exactly-once | Một thao tác tạo đúng một hiệu ứng được ghi nhận trong phạm vi đã xác định | Cần phối hợp nguyên tử giữa định danh, trạng thái và side effect |
| Effectively-once | Có thể có nhiều lần thử, nhưng hệ thống chỉ ghi nhận một hiệu ứng nghiệp vụ | Cần idempotency, deduplication và ranh giới transaction rõ ràng |

Exactly-once phải luôn gắn với một phạm vi cụ thể. Ví dụ, database có thể bảo đảm một idempotency key chỉ tạo một hàng dữ liệu nhờ unique constraint và transaction. Điều đó không tự bảo đảm email bên ngoài chỉ được gửi một lần nếu email provider không hỗ trợ idempotency hoặc không tham gia cùng transaction.

Trong hệ thống phân tán, việc gửi request và nhận xác nhận là hai sự kiện riêng. Nếu client timeout sau khi server đã commit, client không thể chỉ dựa vào timeout để biết thao tác thất bại hay thành công. Retry mà không có định danh thao tác sẽ có nguy cơ tạo hiệu ứng lặp.

## 2. Job không bảo đảm side effect chỉ xảy ra một lần

Kubernetes Job theo dõi số lượng Pod hoàn tất thành công theo cấu hình. Khi Pod thất bại, Job controller có thể tạo Pod khác để thử lại, tùy restart policy, backoff limit và các chính sách liên quan.

Một Job đơn giản có thể khai báo:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: invoice-reconcile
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
        - name: reconcile
          image: registry.example.com/finance/reconcile:1.3.0
          args: ["--period", "2026-11"]
~~~

Trong ví dụ:

- completions bằng 1 yêu cầu một lần hoàn tất thành công được Job ghi nhận.
- parallelism bằng 1 giới hạn số Pod chạy đồng thời theo mục tiêu của Job.
- backoffLimit giới hạn số lần Job được phép thử lại sau thất bại theo cơ chế retry.
- activeDeadlineSeconds giới hạn tổng thời gian Job được phép hoạt động.
- ttlSecondsAfterFinished cho phép dọn Job sau khi hoàn tất hoặc thất bại.
- restartPolicy Never khiến Pod kết thúc thay vì restart container bên trong cùng Pod khi container thoát.

Những trường này kiểm soát vòng đời và retry. Chúng không biến thao tác ghi hóa đơn hoặc gọi API thanh toán thành thao tác exactly-once.

### Cửa sổ không chắc chắn sau side effect

Hãy xét trình tự:

1. Pod gửi yêu cầu ghi một giao dịch vào hệ thống đích.
2. Hệ thống đích commit giao dịch thành công.
3. Mạng bị ngắt trước khi Pod nhận response, hoặc Pod bị kill trước khi ghi trạng thái hoàn tất.
4. Job controller không nhận được bằng chứng Pod đã hoàn thành và khởi tạo lần thử mới.
5. Pod mới gửi lại yêu cầu tương tự.

Kubernetes không thể biết hệ thống đích đã commit ở bước 2 hay chưa. Nếu chương trình gửi một yêu cầu mới không có idempotency key, hệ thống đích có thể ghi giao dịch lần thứ hai.

### Parallelism không loại bỏ duplicate

parallelism bằng 1 giúp hạn chế các Pod của cùng Job chạy đồng thời theo cấu hình, nhưng không bảo vệ khỏi:

- Một lần chạy trước đã commit side effect nhưng chưa được xác nhận.
- Người vận hành tạo một Job khác cho cùng khoảng dữ liệu.
- Hai CronJob khác nhau cùng xử lý một đối tượng.
- Một hệ thống bên ngoài gọi lại cùng thao tác.
- Pod cũ vẫn đang kết thúc trong lúc một lần chạy mới bắt đầu.

Ngay cả khi chỉ có một worker chạy tại một thời điểm, retry tuần tự vẫn có thể lặp side effect. Idempotency vẫn cần thiết.

## 3. CronJob có thể tạo lần chạy trùng hoặc bỏ lỡ lịch

CronJob tạo Job theo lịch. Controller kiểm tra lịch định kỳ và tạo Job tương ứng; đây là điều phối theo thời gian, không phải bộ lập lịch thời gian thực có cam kết chạy đúng tại một giây tuyệt đối.

Các tình huống cần dự đoán:

- Controller hoặc API server gián đoạn khiến lịch được xử lý muộn.
- Một Job trước chạy lâu hơn chu kỳ schedule.
- Người vận hành tạo Job thủ công trong lúc CronJob cũng đang chạy.
- Controller cần xử lý lại trạng thái sau khi khởi động hoặc mất kết nối.
- Job được tạo nhưng Pod chưa chạy vì thiếu tài nguyên.
- Lịch chạy bị bỏ qua do starting deadline hoặc quá nhiều lần lịch bị lỡ.

Tài liệu Kubernetes cảnh báo chương trình của CronJob cần idempotent vì trong một số tình huống có thể có hai Job được tạo hoặc không có Job nào được tạo cho một lịch. Do đó, không nên dùng tên Job hoặc số lần chạy làm bằng chứng duy nhất rằng thao tác nghiệp vụ đã xảy ra đúng một lần.

### Ví dụ CronJob

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-settlement
  namespace: finance
spec:
  schedule: "15 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      completions: 1
      parallelism: 1
      backoffLimit: 4
      activeDeadlineSeconds: 3600
      ttlSecondsAfterFinished: 86400
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: settlement
              image: registry.example.com/finance/settlement:2.1.0
              args: ["--business-date", "from-schedule"]
~~~

Ví dụ này chạy theo lịch 02:15 UTC, không cho một Job khác do cùng CronJob tạo ra bắt đầu khi Job trước vẫn hoạt động, và chỉ cho phép bắt đầu muộn trong khoảng deadline đã đặt. Tác vụ vẫn phải tự xác định business date và dùng idempotency key ổn định cho ngày xử lý.

Trường timeZone được hỗ trợ trong các phiên bản Kubernetes hiện đại; cần xác nhận phiên bản cluster trước khi dùng. Nếu không khai báo, lịch được diễn giải theo múi giờ của kube-controller-manager, không nên giả định đó là múi giờ địa phương của người vận hành.

### concurrencyPolicy kiểm soát điều gì?

CronJob có ba concurrency policy:

| Policy | Hành vi | Điều cần lưu ý |
|---|---|---|
| Allow | Cho phép các Job từ cùng CronJob chạy đồng thời | Có thể chồng lấn và xử lý trùng nếu các khoảng dữ liệu giao nhau |
| Forbid | Không tạo Job mới nếu Job trước do CronJob đó tạo vẫn đang hoạt động | Lịch mới có thể bị bỏ qua; không phải hàng đợi bảo đảm chạy bù vô hạn |
| Replace | Yêu cầu thay Job đang chạy bằng Job mới | Xóa Job cũ không đồng nghĩa side effect đã dừng tức thì |

Concurrency policy chỉ áp dụng giữa các Job được tạo bởi cùng một CronJob. Nó không khóa các Job thủ công, Job từ CronJob khác hoặc tiến trình bên ngoài cùng truy cập dữ liệu.

Với Replace, việc xóa Job/Pod thường đi qua quy trình termination. Ứng dụng có thể cần thời gian dừng, và một request đã gửi đến hệ thống ngoài vẫn có thể hoàn tất sau khi Pod nhận tín hiệu dừng. Nếu Job mới bắt đầu trước khi side effect cũ kết thúc, hai lần chạy có thể chồng lấn ở hệ thống đích.

### startingDeadlineSeconds và missed schedules

startingDeadlineSeconds xác định khoảng trễ tối đa mà CronJob controller được phép tạo Job cho một lịch đã bị lỡ. Nếu lịch bị lỡ quá thời hạn, lần chạy đó sẽ bị bỏ qua. Trường này giúp tránh chạy một tác vụ cũ không còn ý nghĩa sau khi controller gián đoạn lâu.

Nếu không khai báo, CronJob có thể tính các lịch bị lỡ từ lần schedule gần nhất. Khi số lần lịch bị lỡ quá nhiều trong một lần tính toán, controller không tạo Job cho các lịch đó và ghi nhận lỗi liên quan đến quá nhiều missed schedules. Vì vậy, tác vụ cần có chính sách catch-up riêng nếu bỏ lỡ một kỳ là không chấp nhận được.

### suspend và lịch bị bỏ qua

Đặt suspend thành true ngăn CronJob tạo Job mới trong thời gian tạm dừng; các Job đang chạy không tự động bị dừng chỉ vì suspend thay đổi. Khi bật lại, controller có thể xem các lịch trong khoảng tạm dừng là missed schedules, tùy startingDeadlineSeconds và giới hạn xử lý lịch.

Nếu cần chạy bù, hãy thiết kế rõ khoảng thời gian cần xử lý và tạo thao tác backfill có định danh theo kỳ. Không nên bật lại CronJob rồi giả định tất cả kỳ bị bỏ lỡ sẽ tự chạy chính xác một lần.

## 4. Retry và backoff không thay thế idempotency

Retry là cần thiết để vượt qua lỗi tạm thời như timeout, network reset hoặc node failure. Tuy nhiên, retry làm tăng khả năng cùng một thao tác được gửi nhiều lần.

Một Job có thể thất bại do:

- Process thoát với mã lỗi.
- Pod bị evict hoặc node mất kết nối.
- Container bị OOMKilled.
- Lệnh gọi API timeout trong khi hệ thống đích đã xử lý.
- Ứng dụng bị kill trong lúc đang ghi dữ liệu.
- Dependency tạm thời không khả dụng.

backoffLimit giới hạn số lần thất bại được retry; nó không giới hạn số side effect đã xảy ra ở hệ thống đích. activeDeadlineSeconds giới hạn thời gian Job hoạt động, nhưng việc hết deadline cũng không tự hoàn tác các thao tác đã commit.

Restart policy cũng ảnh hưởng nơi retry xảy ra:

- Never: container kết thúc thì Pod kết thúc; Job controller có thể tạo Pod mới để retry.
- OnFailure: kubelet có thể restart container trong cùng Pod khi container thất bại; Job controller theo dõi trạng thái Pod và điều kiện hoàn tất.

Chọn policy theo nhu cầu quan sát và retry, nhưng cả hai trường hợp đều cần ứng dụng xử lý được việc chương trình chạy lại.

## 5. Idempotency: cùng một yêu cầu nhiều lần, một hiệu ứng nghiệp vụ

Một thao tác là idempotent nếu thực hiện lặp lại cùng yêu cầu không làm thay đổi kết quả cuối nhiều hơn một lần so với thực hiện một lần.

Ví dụ:

- Đặt trạng thái hóa đơn thành PAID theo mã hóa đơn có thể idempotent nếu cập nhật có điều kiện và ghi nhận duy nhất.
- Tăng số dư thêm 100.000 đồng không idempotent nếu gửi lại cùng lệnh sẽ cộng thêm lần nữa.
- Tạo bản ghi báo cáo cho một ngày có thể idempotent nếu database có unique key theo ngày và loại báo cáo.
- Gửi email là side effect không tự idempotent; cần một provider hỗ trợ idempotency hoặc một cơ chế dedup/dispatch riêng.

### Idempotency key phải đại diện cho thao tác nghiệp vụ

Key cần ổn định qua các lần retry. Không tạo UUID ngẫu nhiên mới ở mỗi lần chạy vì như vậy mỗi lần retry sẽ bị coi là thao tác khác.

Một key có thể được tạo từ:

- Loại tác vụ.
- Định danh đối tượng nghiệp vụ.
- Kỳ dữ liệu hoặc ngày xử lý.
- Tenant hoặc phạm vi dữ liệu.
- Partition hoặc index của phần việc.

Ví dụ:

~~~text
settlement:merchant-42:2026-12-01
invoice-close:tenant-7:invoice-8831
report:daily-sales:2026-12-01:region-south
reconcile:account-918:statement-2026-12
~~~

Nếu Job chạy lại cho cùng merchant và cùng business date, key vẫn phải giống nhau. Nếu tạo key từ Pod name, Job UID hoặc timestamp của lần retry, cơ chế deduplication sẽ không nhận ra đây là cùng một thao tác.

### Xác định phạm vi duy nhất

Key cần có phạm vi rõ ràng. Ví dụ, một báo cáo theo ngày có thể cần duy nhất theo cặp report type và business date; báo cáo theo tenant cần thêm tenant ID. Nếu key quá rộng, hai thao tác hợp lệ có thể bị gộp nhầm. Nếu key quá hẹp, cùng thao tác có thể có nhiều key và vẫn tạo duplicate.

## 6. Deduplication bằng unique constraint và transaction

Với side effect nằm trong cùng một database, một cách vững chắc là lưu idempotency key và thay đổi dữ liệu nghiệp vụ trong cùng transaction. Unique constraint bảo đảm chỉ một transaction có thể chiếm key.

Ví dụ bảng lưu các thao tác đã xử lý:

~~~sql
CREATE TABLE processed_operations (
    idempotency_key TEXT PRIMARY KEY,
    operation_type TEXT NOT NULL,
    result JSONB,
    completed_at TIMESTAMPTZ
);
~~~

Luồng xử lý khái quát:

~~~sql
BEGIN;

INSERT INTO processed_operations (
    idempotency_key,
    operation_type
)
VALUES (
    'settlement:merchant-42:2026-12-01',
    'daily-settlement'
)
ON CONFLICT DO NOTHING;

-- Ung dung kiem tra so dong duoc insert.
-- Neu key da ton tai, doc ket qua da luu va khong lap lai side effect.
-- Neu key moi, thuc hien thay doi du lieu nghiep vu trong transaction nay.

UPDATE merchant_balances
SET settled_amount = settled_amount + 125000
WHERE merchant_id = 'merchant-42';

UPDATE processed_operations
SET result = '{"status":"completed"}',
    completed_at = NOW()
WHERE idempotency_key = 'settlement:merchant-42:2026-12-01';

COMMIT;
~~~

Đây là ví dụ minh họa luồng transaction; ứng dụng phải kiểm tra kết quả INSERT trước khi chạy UPDATE số dư. Nếu key đã tồn tại, phải đọc kết quả đã lưu và kết thúc mà không thực hiện lại thay đổi. Nếu UPDATE nghiệp vụ hoặc transaction thất bại, cả việc chiếm key và thay đổi dữ liệu phải rollback cùng nhau.

Không nên thực hiện side effect database rồi mới ghi idempotency key trong một transaction riêng. Nếu tiến trình chết giữa hai thao tác, lần retry không thấy key và có thể lặp side effect.

### Tránh trạng thái processing bị kẹt

Một số hệ thống ghi nhận key ở trạng thái PROCESSING trước khi thực hiện công việc dài. Khi đó cần thiết kế:

- Lease hoặc thời hạn sở hữu để phát hiện worker đã chết.
- Chủ sở hữu và fencing token để worker cũ không tiếp tục ghi sau khi lease hết hạn.
- Quy tắc retry hoặc chuyển sang trạng thái FAILED có thể phục hồi.
- Lưu kết quả hoàn tất để retry có thể trả lại kết quả cũ.
- Cơ chế xử lý key đang PROCESSING khi có request đồng thời.

Nếu chỉ lưu cờ PROCESSING mà không có lease hoặc cơ chế recovery, một lần crash có thể làm thao tác bị kẹt vĩnh viễn. Nếu cho phép worker mới chiếm lease nhưng không có fencing, worker cũ có thể tiếp tục thực hiện side effect sau khi worker mới đã bắt đầu.

## 7. Khi side effect nằm ngoài database: Inbox và Outbox

Một database transaction không thể tự động bao trùm một API thanh toán, email provider hoặc message broker độc lập. Nếu ứng dụng commit database rồi gọi API ngoài, tiến trình có thể chết ở giữa hai bước. Nếu gọi API ngoài trước rồi commit database, tiến trình cũng có thể chết sau side effect nhưng trước khi lưu kết quả.

### Transactional outbox

Transactional outbox ghi thay đổi nghiệp vụ và một sự kiện cần gửi vào cùng transaction database. Một dispatcher đọc outbox và gửi sự kiện đến broker hoặc API. Nếu dispatcher chết sau khi gửi nhưng trước khi đánh dấu đã gửi, nó có thể gửi lại; consumer vẫn phải deduplicate.

~~~text
Business transaction
    |
    +-- Update business data
    |
    +-- Insert outbox event with stable event_id
    |
    +-- Commit both atomically

Outbox dispatcher
    |
    +-- Read unsent event
    +-- Publish event_id and payload
    +-- Mark sent after acknowledgement
            |
            +-- If acknowledgement is uncertain, retry same event_id
~~~

Outbox tránh mất sự kiện giữa commit dữ liệu và gửi message, nhưng bản thân dispatcher vẫn có thể publish lặp. Vì vậy, bên nhận cần inbox hoặc deduplication theo event_id.

### Inbox hoặc deduplication ở consumer

Consumer lưu event_id đã xử lý với unique constraint. Việc ghi nhận event_id và thay đổi dữ liệu nghiệp vụ của consumer nên nằm trong cùng transaction. Nếu event đến lại, consumer nhận ra key đã tồn tại và không lặp side effect.

Với API bên ngoài, ưu tiên gửi idempotency key ổn định nếu provider hỗ trợ. Cần hiểu phạm vi và thời gian lưu key của provider; một key chỉ được deduplicate trong một cửa sổ nhất định có thể không bảo vệ được retry sau nhiều ngày.

### Phạm vi của effectively-once

Outbox/inbox có thể tạo hiệu ứng effectively-once cho một luồng xử lý nếu:

- Event có định danh ổn định.
- Producer lưu business change và outbox trong cùng transaction.
- Consumer lưu deduplication record và side effect trong cùng transaction.
- Retry giữ nguyên event_id.
- Record deduplication tồn tại đủ lâu để bao phủ mọi lần retry hoặc replay có thể xảy ra.

Nếu luồng đi qua một hệ thống không hỗ trợ idempotency và không tham gia transaction, cần xác định rõ ranh giới mà hệ thống có thể bảo đảm và chấp nhận khả năng cần reconciliation.

## 8. Kiểm soát đồng thời: khóa, lease và fencing token

Idempotency xử lý việc cùng một thao tác được gửi lặp, nhưng hệ thống vẫn cần kiểm soát hai worker cùng chạy đồng thời trên cùng dữ liệu.

Các phương án thường dùng:

- **Unique constraint:** bảo đảm một key hoặc một bản ghi nghiệp vụ không được tạo trùng.
- **Optimistic concurrency:** cập nhật có điều kiện theo version hoặc trạng thái hiện tại.
- **Database row lock:** khóa bản ghi trong transaction để tuần tự hóa thay đổi.
- **Lease:** cấp quyền xử lý trong một khoảng thời gian, có thể hết hạn nếu worker mất kết nối.
- **Fencing token:** mỗi lần nhận lease có token tăng dần; hệ thống đích từ chối thao tác từ worker có token cũ.
- **Partition ownership:** chia dữ liệu thành partition để một worker chịu trách nhiệm một phạm vi tại một thời điểm.

Distributed lock chỉ an toàn nếu hệ thống đích cũng kiểm tra quyền sở hữu hoặc fencing token. Một worker có thể bị pause lâu, lease hết hạn và worker mới được cấp quyền; sau đó worker cũ tỉnh lại và tiếp tục ghi. Nếu không có fencing, cả hai có thể cùng thực hiện side effect.

Không nên dựa vào tên Pod, hostname hoặc việc parallelism bằng 1 để tạo khóa phân tán. Những thông tin đó không đại diện cho quyền sở hữu nghiệp vụ bền vững.

## 9. Job song song và Indexed completion

Job có thể chia công việc thành nhiều phần bằng parallelism và completions. Với completionMode Indexed, mỗi Pod nhận một completion index. Điều này hữu ích khi xử lý partition, shard hoặc tập dữ liệu được chia trước.

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: monthly-export
spec:
  completionMode: Indexed
  completions: 12
  parallelism: 4
  backoffLimit: 6
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: export
          image: registry.example.com/data/exporter:1.8.0
          env:
            - name: JOB_COMPLETION_INDEX
              valueFrom:
                fieldRef:
                  fieldPath: metadata.annotations['batch.kubernetes.io/job-completion-index']
~~~

Mỗi index đại diện cho một phần việc logic. Tuy nhiên, một index có thể cần retry nếu Pod thất bại; trong một số tình huống lỗi hoặc phân vùng mạng, có thể có nhiều Pod được khởi chạy cho cùng index trước khi trạng thái được hội tụ. Ứng dụng phải bảo đảm mỗi partition được ghi nhận bằng một key duy nhất, chẳng hạn export:2026-11:partition-07.

Khi chia song song, cần xác định:

- Partition có ranh giới không chồng lấn hay không.
- Hai worker có thể cùng ghi một đối tượng không.
- Kết quả một partition được commit và checkpoint như thế nào.
- Retry một partition có thể chạy lại an toàn không.
- Có thể resume từ checkpoint mà không bỏ sót hoặc xử lý trùng không.

Không nên đánh dấu completion trước khi side effect của partition đã được commit bền vững. Ngược lại, nếu commit side effect rồi Pod chết trước khi Job ghi nhận completion, lần thử tiếp theo vẫn phải nhận diện partition đã xong.

## 10. Chọn concurrencyPolicy và retry theo ý nghĩa nghiệp vụ

Không có một policy đúng cho mọi CronJob. Hãy xem xét thời gian chạy, mức độ chồng lấn dữ liệu và cách xử lý missed schedule.

| Tình huống | Gợi ý thiết kế | Vì sao |
|---|---|---|
| Mỗi kỳ phải chạy tuần tự, không được bỏ qua âm thầm | Forbid kết hợp cảnh báo và quy trình backfill | Tránh overlap từ cùng CronJob; cần xử lý kỳ bị skip |
| Mỗi kỳ độc lập và có thể chạy song song | Allow cùng partition/key riêng cho từng kỳ | Không cần chờ kỳ trước nếu dữ liệu không giao nhau |
| Kỳ mới thay thế công việc cũ không còn giá trị | Replace chỉ khi ứng dụng hỗ trợ cancellation an toàn | Xóa Job không hoàn tác side effect đã gửi |
| Tác vụ dài và có thể bị gián đoạn | Retry có backoff, checkpoint và idempotency | Có thể tiếp tục mà không lặp toàn bộ hiệu ứng |
| Backfill nhiều kỳ | Tạo Job có business key theo từng kỳ | Phân biệt rõ từng thao tác và tránh duplicate |

Nếu Forbid bỏ qua một lịch khi Job trước còn chạy, cần có cảnh báo missed schedule và cách tạo backfill cho kỳ đó. Nếu Allow tạo nhiều Job đồng thời, mỗi Job phải xử lý một phạm vi dữ liệu riêng hoặc dùng khóa/deduplication để không tranh chấp.

BackoffLimit nên dựa trên khả năng phục hồi của dependency và thời gian còn lại trong activeDeadlineSeconds. Retry quá dày có thể tạo retry storm; retry quá ít có thể khiến lỗi tạm thời biến thành tác vụ thất bại cần can thiệp. Dùng exponential backoff, jitter ở tầng ứng dụng và giới hạn tổng thời gian xử lý nếu phù hợp.

## 11. Dọn dẹp Job không đồng nghĩa xóa lịch sử nghiệp vụ

Job history limits của CronJob và TTL-after-finished giúp giới hạn số resource Kubernetes được giữ lại. Chúng không nên là nơi duy nhất lưu trạng thái đã xử lý.

Khi Job bị dọn:

- Pod logs có thể không còn truy cập qua Kubernetes.
- Status và Events liên quan có thể mất theo resource.
- Người vận hành khó xác định kỳ nào đã hoàn thành nếu không có audit record bên ngoài.
- CronJob vẫn có thể tạo lại một kỳ theo lịch hoặc người vận hành có thể chạy backfill.

Hãy lưu business operation key, kết quả, thời điểm, phiên bản chương trình và trạng thái xử lý trong database hoặc hệ thống audit phù hợp. Job name và Pod UID hữu ích để truy vết execution attempt, nhưng không nên dùng làm định danh duy nhất của thao tác nghiệp vụ.

## 12. Quy trình thiết kế một tác vụ nền an toàn khi retry

Trước khi triển khai Job hoặc CronJob, hãy xác định:

1. **Logical operation:** một thao tác nghiệp vụ là gì? Một ngày, một hóa đơn, một khách hàng hay một partition?
2. **Stable key:** key nào được giữ nguyên qua retry và manual rerun?
3. **Side effects:** chương trình ghi database, gửi message, gọi API, gửi email hay cập nhật file ở đâu?
4. **Atomic boundary:** phần nào có thể nằm trong cùng transaction? Phần nào cần outbox/inbox hoặc idempotency từ provider?
5. **Concurrency:** hai Job có thể chạy cùng lúc không? Nếu có, chúng có thể đụng cùng dữ liệu không?
6. **Retry policy:** lỗi nào được retry, lỗi nào cần dừng, backoff và deadline bao lâu?
7. **Checkpoint:** nếu tác vụ dài, có thể tiếp tục từ đâu mà không bỏ sót hoặc lặp hiệu ứng?
8. **Reconciliation:** làm sao đối chiếu trạng thái nội bộ với hệ thống đích khi response bị mất?
9. **Retention:** giữ deduplication key và audit record bao lâu để bao phủ retry, replay và backfill?
10. **Alerting:** ai nhận cảnh báo khi Job thất bại, lịch bị bỏ qua hoặc tác vụ chạy lâu bất thường?

## 13. Quan sát và chẩn đoán xử lý trùng

Các lệnh cơ bản:

~~~bash
kubectl get cronjob -n finance
kubectl describe cronjob daily-settlement -n finance
kubectl get jobs -n finance --sort-by=.metadata.creationTimestamp
kubectl get pods -n finance -l job-name=<job-name>
kubectl describe job <job-name> -n finance
kubectl logs job/<job-name> -n finance
kubectl get events -n finance --sort-by=.lastTimestamp
~~~

Khi điều tra một side effect bị lặp, cần đối chiếu:

- Scheduled time, Job creation time, Job UID và Pod UID.
- Business operation key và kỳ dữ liệu.
- Số lần retry, exit code, Pod termination reason và log của từng attempt.
- Request ID hoặc idempotency key gửi đến hệ thống đích.
- Database transaction, unique constraint conflict và audit record.
- Thời điểm side effect được commit so với thời điểm Job/Pod được đánh dấu hoàn tất.
- CronJob concurrency policy, starting deadline và các Job được tạo thủ công.

| Biểu hiện | Nguyên nhân có thể | Bằng chứng cần tìm |
|---|---|---|
| Một hóa đơn có hai giao dịch | Retry sau khi commit nhưng mất response | Operation key, transaction ID, request log |
| Hai Job xử lý cùng business date | Allow, manual run hoặc lịch bị xử lý lại | CronJob, Job labels, scheduled time |
| Job mới bắt đầu khi Job cũ đang dừng | Replace và termination bất đồng bộ | Pod deletion timestamp, SIGTERM log, side effect timestamps |
| Một partition xuất dữ liệu hai lần | Retry cùng Indexed completion hoặc checkpoint không bền vững | Completion index, partition key, output manifest |
| Job Complete nhưng kết quả nghiệp vụ thiếu | Completion được ghi trước khi side effect bền vững | Job logs, transaction commit, downstream status |
| CronJob không có Job cho một kỳ | Forbid, suspend hoặc starting deadline | CronJob Events, missed schedule, active Job |
| Retry liên tục làm dependency quá tải | Backoff quá ngắn hoặc lỗi không thể phục hồi | Retry count, request rate, dependency latency |

Job Complete chỉ cho biết Kubernetes ghi nhận completion theo điều kiện của Job. Muốn xác minh nghiệp vụ, hãy đối chiếu kết quả bằng business key ở hệ thống đích.

## 14. Kiểm thử các cửa sổ lỗi có thể tạo duplicate

Một bài kiểm thử idempotency nên cố ý tạo ra những tình huống mà response và side effect không cùng được xác nhận:

- Kill Pod ngay sau khi database commit nhưng trước khi chương trình thoát thành công.
- Làm client timeout sau khi API đích đã nhận và xử lý request.
- Chạy lại cùng Job với cùng business key.
- Tạo hai Job cùng xử lý một kỳ để kiểm tra unique constraint hoặc lock.
- Cho CronJob chạy lâu hơn chu kỳ schedule với từng concurrency policy.
- Restart node hoặc mô phỏng mất network khi Job đang ghi dữ liệu.
- Replay cùng message hoặc outbox event nhiều lần.
- Khởi động lại worker sau khi checkpoint được ghi nhưng trước khi completion được báo về Kubernetes.

Tiêu chí đạt:

- Số execution attempt có thể lớn hơn một nhưng chỉ có một hiệu ứng nghiệp vụ được ghi nhận.
- Retry trả lại kết quả đã lưu hoặc tiếp tục từ checkpoint đúng.
- Hai worker đồng thời không thể tạo hai side effect cho cùng operation key.
- Tác vụ không bị kẹt vĩnh viễn ở trạng thái PROCESSING sau crash.
- Có log/audit đủ để truy vết các lần thử và kết quả cuối.
- Backfill và manual rerun không tạo giao dịch trùng.

## 15. Những hiểu lầm thường gặp

**completions bằng 1 nghĩa là chạy đúng một lần.** Nó yêu cầu một completion được ghi nhận; Pod có thể chạy lại và side effect có thể đã xảy ra trước khi completion được xác nhận.

**parallelism bằng 1 loại bỏ duplicate.** Nó hạn chế số Pod chạy đồng thời trong một Job, nhưng không loại bỏ retry tuần tự, Job thủ công hoặc hệ thống khác cùng gọi thao tác.

**Forbid bảo đảm không bao giờ overlap.** Nó chỉ điều khiển các Job từ cùng CronJob; Job khác và tiến trình ngoài cluster vẫn có thể chạy cùng dữ liệu.

**Replace hủy ngay mọi side effect cũ.** Việc xóa Pod cần thời gian termination và không thể thu hồi một request đã được hệ thống đích commit.

**Job Complete nghĩa là dữ liệu đã được xử lý đúng một lần.** Completion là trạng thái điều phối; tính duy nhất và tính toàn vẹn cần được xác minh ở hệ thống nghiệp vụ.

**Retry chỉ xảy ra khi ứng dụng thoát lỗi.** Timeout, mất response, node failure và trạng thái không chắc chắn cũng có thể khiến cùng thao tác được gửi lại.

**Một UUID mới cho mỗi lần thử là idempotency key.** Key phải đại diện cho cùng thao tác nghiệp vụ và được giữ nguyên qua mọi lần retry.

**Đánh dấu đã xử lý trước khi thực hiện side effect là đủ.** Nếu worker chết sau khi ghi cờ nhưng trước side effect, công việc có thể bị mất. Nếu ghi cờ sau side effect trong transaction riêng, retry có thể lặp. Cần transaction hoặc protocol phù hợp với ranh giới side effect.

**Replication hoặc outbox tự động tạo exactly-once end-to-end.** Các cơ chế này cần deduplication ở consumer và xác định rõ transaction boundary; delivery vẫn có thể lặp.

## 16. Nguyên tắc vận hành

- **Tách execution attempt khỏi logical operation:** Pod/Job UID phục vụ truy vết lần chạy; business key nhận diện thao tác cần hoàn tất.
- **Mặc định dự đoán retry:** thiết kế chương trình để chạy lại an toàn khi kết quả trước đó không chắc chắn.
- **Dùng idempotency key ổn định:** giữ nguyên key qua retry, manual rerun và replay.
- **Đặt unique constraint tại nơi lưu trạng thái:** dùng transaction để ghi deduplication record và side effect database cùng nhau.
- **Dùng outbox/inbox cho luồng nhiều hệ thống:** lưu sự kiện nguyên tử với dữ liệu nguồn và deduplicate ở consumer.
- **Kiểm soát đồng thời:** dùng transaction, lock, lease và fencing khi nhiều worker có thể xử lý cùng dữ liệu.
- **Cấu hình CronJob theo ý nghĩa lịch:** chọn Allow, Forbid hoặc Replace; xử lý missed schedule và backfill rõ ràng.
- **Giới hạn retry và thời gian:** kết hợp backoff, backoffLimit, activeDeadlineSeconds và cảnh báo.
- **Giữ audit record độc lập với Job resource:** lưu business key, kết quả và transaction ID đủ lâu để đối chiếu.
- **Kiểm thử crash và timeout sau commit:** xác minh side effect không bị lặp khi trạng thái hoàn tất chưa được Kubernetes ghi nhận.

Job và CronJob cung cấp cơ chế điều phối tác vụ, retry và lịch chạy, nhưng không thể tự bảo đảm một hiệu ứng nghiệp vụ xảy ra đúng một lần xuyên qua các hệ thống độc lập. Thiết kế an toàn cần coi retry và kết quả không chắc chắn là tình huống bình thường. Khi thao tác có idempotency key ổn định, deduplication được bảo vệ bằng transaction, xử lý đồng thời có kiểm soát và kết quả được đối chiếu ở hệ thống đích, nhiều lần thực thi có thể tạo ra một hiệu ứng nghiệp vụ duy nhất và có thể kiểm chứng.
