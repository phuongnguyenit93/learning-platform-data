# Phân biệt tích tụ tạm thời với hàng đợi không thể phục hồi

Một hàng đợi tăng nhanh không nhất thiết là sự cố. Sau một đợt traffic đột biến, một batch lớn hoặc thời gian dependency chậm ngắn, số message chờ xử lý có thể tăng rồi giảm khi worker bắt kịp. Ngược lại, một hàng đợi nhỏ vẫn có thể là sự cố nghiêm trọng nếu message quan trọng bị kẹt, consumer không tiến triển, dữ liệu sắp hết hạn hoặc công việc không thể hoàn thành trước deadline.

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo cho tác vụ nền cần phản ánh khả năng hoàn thành công việc đúng hạn và an toàn. Bài học này hướng dẫn cách phân biệt backlog tạm thời với backlog mất khả năng tự phục hồi bằng cách theo dõi tốc độ message đến, tốc độ xử lý, độ sâu hàng đợi, tuổi message cũ nhất, consumer progress, retry, dead-letter queue và deadline nghiệp vụ. Mục tiêu là tránh page chỉ vì queue tăng nhất thời, đồng thời phát hiện sớm tình huống hàng đợi đang tích tụ đến mức không thể drain kịp hoặc có nguy cơ mất dữ liệu.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt backlog tăng tạm thời với hàng đợi bị kẹt hoặc không thể xử lý kịp hạn.
- Đọc đồng thời queue depth, enqueue rate, completion rate và oldest-message age.
- Ước tính tốc độ drain và thời gian cần để xử lý backlog trong điều kiện tải hiện tại.
- Nhận biết consumer không tiến triển, dependency lỗi, poison message, retry loop và partition bị lệch tải.
- Đánh giá deadline, retention, thứ tự xử lý và hậu quả nghiệp vụ khi message bị chậm.
- Thiết kế cảnh báo theo SLO và khả năng phục hồi thay vì chỉ đặt ngưỡng queue depth.
- Chọn mức phản ứng phù hợp: dashboard, ticket, warning hoặc page.
- Kiểm thử cảnh báo với burst ngắn, backlog kéo dài, consumer dừng, dependency lỗi và DLQ tăng.

## 1. Queue depth cao chưa đủ để kết luận sự cố

### Backlog là lượng công việc chưa hoàn tất

Backlog là số message hoặc job đã được nhận vào hệ thống nhưng chưa hoàn tất xử lý. Một queue có thể có backlog vì:

- Traffic đến theo đợt, ví dụ batch import, lịch chạy báo cáo hoặc chiến dịch bán hàng.
- Tốc độ producer tạm thời cao hơn tốc độ consumer.
- Worker vừa khởi động lại hoặc autoscaling cần thời gian để tăng capacity.
- Dependency chậm khiến mỗi job mất nhiều thời gian hơn.
- Một nhóm message cần xử lý nặng hơn bình thường.
- Consumer bị giới hạn concurrency để bảo vệ database hoặc API downstream.

Backlog không phải lúc nào cũng xấu. Một hàng đợi có thể hấp thụ burst và làm phẳng tải cho hệ thống phía sau. Điều cần quan tâm là backlog có được xử lý trở lại với tốc độ đủ nhanh để đáp ứng deadline hay không.

### Phân biệt ba trạng thái vận hành

| Trạng thái | Dấu hiệu | Ý nghĩa |
|---|---|---|
| Tích tụ tạm thời | Queue depth tăng trong burst, consumer vẫn hoàn tất job, oldest age còn thấp và backlog bắt đầu giảm sau burst | Hệ thống đang hấp thụ tải; có thể chỉ cần theo dõi |
| Backlog kéo dài nhưng còn phục hồi | Queue vẫn cao, tốc độ hoàn tất lớn hơn tốc độ đến, thời gian drain dự kiến nằm trong deadline | Cần theo dõi và có thể tăng capacity có kiểm soát |
| Hàng đợi mất khả năng tự phục hồi | Backlog tăng liên tục hoặc không giảm, oldest age vượt deadline, completion gần bằng 0 hoặc thấp hơn arrival kéo dài, retry/DLQ tăng hoặc message sắp hết retention | Cần điều tra và chuyển cấp; có thể cần can thiệp |

Một queue có 100.000 message vẫn có thể phục hồi nếu consumer xử lý nhanh và deadline còn đủ. Một queue chỉ có 3 message có thể nghiêm trọng nếu cả ba là lệnh thanh toán hoặc công việc kiểm soát dữ liệu bị kẹt vô thời hạn.

### Xác định “không thể phục hồi” theo khả năng hoàn thành

Trong vận hành, “không thể phục hồi” không nhất thiết có nghĩa mọi message đã mất vĩnh viễn. Nó thường có nghĩa hệ thống không thể tự xử lý backlog trong giới hạn thời gian hoặc retention đã chấp nhận, nếu không có hành động như khôi phục dependency, sửa consumer, xử lý poison message hoặc replay dữ liệu.

Hãy phân biệt:

- **Chậm nhưng còn kịp:** backlog sẽ giảm và message vẫn hoàn thành trước deadline.
- **Có nguy cơ trễ hạn:** tốc độ drain hiện tại không đủ; cần tăng capacity hoặc giảm arrival.
- **Bị kẹt:** không có tiến triển, consumer không nhận hoặc không acknowledge message.
- **Không thể xử lý tự động:** message lỗi lặp lại, bị đưa vào DLQ hoặc cần sửa dữ liệu/quy trình thủ công.
- **Không thể khôi phục dữ liệu:** message đã bị mất, hết retention hoặc trạng thái xử lý không thể đối soát. Đây là tình huống cần quy trình nghiêm trọng riêng.

## 2. Đo các tín hiệu cần thiết

Chỉ dùng queue depth thường dẫn đến cảnh báo thiếu ngữ cảnh. Nên kết hợp ít nhất bốn nhóm tín hiệu: lượng công việc chờ, tốc độ đến, tốc độ hoàn tất và tuổi công việc cũ nhất.

### Queue depth và trạng thái message

Tùy công nghệ, cần phân biệt:

- **Ready / visible:** message đang chờ consumer nhận.
- **Unacked / in-flight:** message đã được giao cho consumer nhưng chưa acknowledge hoặc hoàn tất.
- **Delayed / scheduled:** message được trì hoãn theo lịch hoặc retry policy.
- **Dead-letter:** message đã vượt số lần thử hoặc bị từ chối theo chính sách.
- **Consumer lag:** độ trễ giữa vị trí producer và vị trí consumer trong stream/partition.

Không cộng các metric này một cách tùy tiện. Một số hệ thống đã tính message in-flight trong queue depth tổng; một số hệ thống chỉ báo số message ready. Hãy hiểu semantics của broker trước khi so sánh hoặc cộng số liệu.

### Arrival rate và completion rate

- Arrival rate (λ): số message mới được enqueue trong một đơn vị thời gian.
- Completion rate (μ): số message được xử lý thành công và hoàn tất trong một đơn vị thời gian.

Nếu μ lớn hơn λ trong một khoảng ổn định, queue có khả năng giảm. Nếu λ lớn hơn hoặc bằng μ kéo dài, backlog sẽ tiếp tục tăng hoặc không thể giảm trong điều kiện hiện tại.

Đo completion bằng sự kiện hoàn tất nghiệp vụ hoặc acknowledgement thành công phù hợp với định nghĩa queue. Không dùng số lần consumer nhận message làm completion rate nếu message có thể retry hoặc bị từ chối sau khi nhận.

### Oldest-message age

Oldest-message age là tuổi của message chưa hoàn tất lâu nhất. Tín hiệu này thường gắn trực tiếp với deadline nghiệp vụ hơn queue depth.

Ví dụ:

- Queue email có 50.000 message nhưng oldest age 20 giây và SLA cho phép xử lý trong 30 phút: có thể là burst bình thường.
- Queue xử lý xác nhận đơn hàng có 12 message nhưng oldest age 18 phút, trong khi deadline là 5 phút: cần phản ứng ngay.

Oldest age cần được đo từ timestamp enqueue hoặc thời điểm công việc đến hạn. Nếu message bị retry, hãy xác định metric phản ánh tuổi ban đầu hay tuổi từ lần enqueue lại; reset tuổi khi retry có thể che giấu công việc đã chờ quá lâu.

### Consumer health và progress

Theo dõi:

- Số consumer đang hoạt động và số consumer đang nhận việc.
- Số job đang xử lý/in-flight.
- Completion rate theo consumer hoặc partition.
- Thời gian xử lý p50/p95/p99.
- Restart, crash, rebalance và số lần mất lease/lock.
- Retry rate, nack/reject rate và số lần timeout.
- Số message trong DLQ và tốc độ tăng của DLQ.
- Lỗi dependency mà consumer cần gọi.

Consumer process còn sống chưa chắc đang tiến triển. Một worker có thể vẫn trả health check nhưng bị deadlock, kẹt thread pool hoặc liên tục thất bại ở bước ghi dữ liệu. Hãy kiểm tra completion và acknowledgement thực tế.

## 3. Tính khả năng drain của backlog

### Tốc độ tăng ròng

Trong một khoảng đo đủ đại diện, tốc độ thay đổi backlog có thể ước tính bằng:

**Tốc độ tăng ròng = Arrival rate − Completion rate**

- Nếu kết quả dương, backlog đang tăng.
- Nếu gần bằng 0, queue không giảm đáng kể.
- Nếu âm, queue đang drain.

Ví dụ, producer gửi 80 message/giây và consumer hoàn tất 65 message/giây. Backlog tăng ròng khoảng 15 message/giây. Nếu tình trạng kéo dài 10 phút, backlog có thể tăng thêm khoảng 9.000 message, chưa tính biến động tải.

### Ước tính thời gian drain

Khi completion rate lớn hơn arrival rate và các điều kiện khác tương đối ổn định:

**Thời gian drain ước tính = Backlog hiện tại / (Completion rate − Arrival rate)**

Ví dụ:

- Backlog hiện tại: 18.000 message.
- Arrival rate: 40 message/giây.
- Completion rate: 70 message/giây.
- Công suất drain ròng: 30 message/giây.
- Thời gian drain ước tính: 18.000 / 30 = 600 giây, tương đương 10 phút.

Nếu deadline của message là 30 phút và oldest age mới 2 phút, backlog này có thể phục hồi trong điều kiện tải ổn định.

Nếu arrival rate là 80 message/giây trong khi completion rate chỉ 70 message/giây, mẫu số bằng hoặc nhỏ hơn 0 theo công thức drain. Không có thời gian drain hữu hạn với capacity hiện tại; backlog tiếp tục tăng cho đến khi arrival giảm hoặc completion tăng.

### Giới hạn của phép ước tính

Thời gian drain chỉ là dự báo gần đúng. Nó giả định arrival và completion tương đối ổn định, message có chi phí xử lý tương tự và capacity không thay đổi. Kết quả có thể sai khi:

- Message mới nặng hơn message cũ.
- Một partition hoặc tenant bị skew.
- Consumer autoscaling chưa sẵn sàng hoặc bị giới hạn.
- Dependency thay đổi latency hoặc rate limit.
- Retry tạo thêm tải.
- Có batch job ưu tiên hoặc lịch xử lý khác.
- Message cũ bị poison và không thể hoàn tất tự động.

Hãy tính theo từng queue/partition hoặc nhóm công việc có đặc tính tương tự. So sánh dự báo với oldest age và deadline thực tế; không dùng drain-time đơn lẻ làm bằng chứng duy nhất.

## 4. Nhận diện backlog tạm thời

Một đợt tích tụ thường có các dấu hiệu:

1. Arrival rate tăng đột ngột nhưng có nguyên nhân dự kiến, như batch hoặc traffic burst.
2. Consumer vẫn hoạt động và completion rate tăng theo sau.
3. Sau khi burst kết thúc, completion rate cao hơn arrival rate.
4. Queue depth đạt đỉnh rồi giảm liên tục.
5. Oldest-message age vẫn thấp hơn deadline hoặc có xu hướng ổn định.
6. Retry và DLQ không tăng bất thường.
7. SLI nghiệp vụ vẫn đáp ứng hoặc có kế hoạch hoàn thành trước hạn.

Ví dụ, job tạo thumbnail tăng gấp ba lần trong 15 phút sau khi người dùng tải ảnh hàng loạt. Queue depth tăng từ 2.000 lên 20.000, nhưng consumer autoscaling từ 10 lên 30 worker; completion rate đạt 1.500 job/phút trong khi arrival trở về 500 job/phút. Backlog giảm và oldest age vẫn dưới mục tiêu 10 phút. Đây có thể là burst được hệ thống hấp thụ đúng thiết kế.

Trong trường hợp này, dashboard hoặc warning có thể đủ. Page chỉ phù hợp nếu dự báo cho thấy deadline sẽ bị vi phạm, capacity không bắt kịp hoặc có dấu hiệu hỏng khác.

### Không bỏ qua burst có thể gây hậu quả

Một burst vẫn cần page nếu nó làm:

- Công việc quan trọng trễ deadline.
- Queue vượt retention trước khi có thể drain.
- Dependency downstream bị quá tải.
- Dữ liệu bị xử lý trùng hoặc không nhất quán.
- Hàng đợi ưu tiên cao bị chặn bởi công việc ít quan trọng.

Nguồn traffic hợp lệ không có nghĩa hệ thống luôn đủ khả năng phục vụ. Hãy đánh giá kết quả và rủi ro, không chỉ nguyên nhân tạo burst.

## 5. Nhận diện hàng đợi bị kẹt hoặc không thể tự phục hồi

### Không có tiến triển xử lý

Dấu hiệu mạnh:

- Queue depth giữ nguyên hoặc tăng trong nhiều cửa sổ.
- Completion rate gần bằng 0 dù queue có message ready.
- Consumer không hoạt động, crash liên tục hoặc không nhận được message.
- In-flight/unacked tăng nhưng không được acknowledge.
- Consumer lag tăng liên tục.
- Oldest-message age tăng vượt deadline.

Một consumer có thể bị kẹt sau khi nhận message nhưng trước khi acknowledge. Khi đó queue ready có thể thấp, trong khi in-flight cao. Chỉ nhìn ready depth sẽ bỏ sót vấn đề.

### Dependency không phục hồi

Consumer có thể chạy bình thường nhưng không hoàn tất vì dependency không sẵn sàng:

- Database từ chối kết nối hoặc transaction timeout.
- API downstream rate limit hoặc trả lỗi kéo dài.
- Object storage không ghi được dữ liệu.
- DNS, network hoặc credential hết hạn.
- Schema registry hoặc service discovery không truy cập được.

Nếu retry liên tục trong khi dependency vẫn lỗi, retry có thể làm tăng tải và kéo dài phục hồi. Kiểm tra retry backoff, circuit breaker và giới hạn concurrency trước khi tăng worker.

### Poison message và retry loop

Poison message là message luôn thất bại vì dữ liệu không hợp lệ, schema không tương thích hoặc một lỗi xử lý có tính xác định. Nếu hệ thống retry ngay không giới hạn, cùng message có thể chiếm worker, gây starvation hoặc tạo vòng lặp.

Dấu hiệu:

- Cùng message ID hoặc error signature xuất hiện lặp lại.
- Retry count tăng nhanh nhưng completion không tăng.
- Một partition luôn dừng tại cùng offset.
- DLQ tăng liên tục.
- Consumer log lặp cùng lỗi parse, validation hoặc deserialization.

Không xóa message hoặc bỏ qua validation chỉ để làm queue depth giảm. Cần xác định chính sách cách ly, DLQ, sửa dữ liệu hoặc replay có kiểm soát.

### Retention và deadline khiến backlog trở nên không thể phục hồi

Một queue có retention hữu hạn có thể xóa message cũ trước khi consumer xử lý. Nếu oldest age tiến gần retention limit, hệ thống có nguy cơ mất dữ liệu dù queue vẫn còn hoạt động.

So sánh:

- Oldest-message age.
- Retention time còn lại.
- Deadline nghiệp vụ.
- Drain time dự kiến.
- Thời gian cần để sửa nguyên nhân và khởi động lại consumer.

Nếu drain time lớn hơn thời gian còn lại trước retention hoặc deadline, cần chuyển cấp sớm. Đừng chờ message thực sự hết hạn mới page.

## 6. Theo dõi queue theo đặc tính nghiệp vụ

Không phải queue nào cũng có cùng ý nghĩa. Cần xác định loại công việc và thời hạn hoàn thành.

| Loại queue | SLI/điều kiện quan trọng | Tín hiệu nên theo dõi |
|---|---|---|
| Gửi email/thông báo | Tỷ lệ gửi đúng hạn, tỷ lệ delivery thành công | Oldest age, delivery rate, provider error |
| Đơn hàng/thanh toán | Giao dịch hoàn tất chính xác trước deadline | Oldest age, completion, retry, reconciliation |
| Đồng bộ dữ liệu | Độ trễ đồng bộ và tính đầy đủ dữ liệu | Consumer lag, checkpoint, watermark, failed records |
| Xử lý ảnh/video | Thời gian hoàn thành và throughput | Queue depth, job duration, worker capacity |
| Event stream | Consumer lag và thời gian xử lý event | Lag theo partition, offset progress, rebalance |
| Batch/report | Job hoàn tất trước lịch phát hành | Job age, schedule delay, completion duration |

Với queue có nhiều loại message, hãy tách theo priority hoặc workload class nếu deadline khác nhau. Một queue chung có thể khiến job ít quan trọng chiếm capacity của job quan trọng.

### Kiểm tra fairness và partition skew

Tổng completion rate có thể tốt trong khi một partition không tiến triển. Kiểm tra:

- Lag và completion theo từng partition.
- Phân bố message theo tenant/key.
- Consumer assignment và rebalance.
- Hot key hoặc một tenant gửi tải bất thường.
- Ordering constraint có làm một message chặn toàn partition không?

Nếu chỉ một partition bị kẹt, tăng tổng số consumer có thể không giải quyết được. Cần xử lý key skew, poison message hoặc giới hạn tuần tự của workload.

## 7. Thiết kế cảnh báo nhiều cấp

Một chính sách tốt thường có warning cho backlog tăng và page cho nguy cơ không đáp ứng mục tiêu hoặc mất khả năng xử lý.

| Cấp | Điều kiện ví dụ | Phản ứng |
|---|---|---|
| Dashboard | Queue depth dao động nhưng completion vẫn lớn hơn arrival và oldest age thấp | Theo dõi xu hướng |
| Warning | Backlog tăng liên tục, drain time dài hơn baseline nhưng vẫn còn trước deadline | Tạo cảnh báo nhóm hoặc ticket, kiểm tra capacity |
| Page | Oldest age vượt deadline quan trọng, completion không tiến triển hoặc dự báo không drain kịp trước hạn | Gọi đội trực và điều tra ngay |
| Critical escalation | Message sắp hết retention, DLQ chứa dữ liệu quan trọng, xác nhận mất/sai dữ liệu hoặc queue toàn phần bị kẹt | Kích hoạt incident response và bảo vệ dữ liệu |

Các con số cụ thể phải dựa trên SLO, retention, baseline và loại công việc. Không dùng một ngưỡng queue depth chung cho mọi queue.

### Kết hợp backlog với oldest age và completion

Ví dụ rule page khái quát cho queue đơn hàng:

~~~yaml
groups:
  - name: order-queue-alerts
    rules:
      - alert: OrderQueueAtRisk
        expr: |
          queue_oldest_message_age_seconds{queue="orders"} > 900
          and on (service, queue)
          (
            rate(queue_enqueued_total{queue="orders"}[5m])
            >
            rate(queue_completed_total{queue="orders"}[5m])
          )
        for: 5m
        labels:
          severity: page
          service: order-processing
          team: commerce
        annotations:
          summary: "Order queue is not draining before its processing target"
          description: >-
            The oldest order message is older than 15 minutes and arrivals
            exceed successful completions. Check consumer progress, retries,
            downstream dependencies and the order-processing runbook.
~~~

Tên metric và label trong ví dụ là minh họa. Hãy xác nhận completion counter chỉ tăng khi công việc hoàn tất đúng định nghĩa nghiệp vụ. Nếu queue có nhiều partition hoặc priority, tính theo từng nhóm cần bảo vệ.

### Cảnh báo consumer không tiến triển

Một rule khác có thể phát hiện queue có message ready nhưng không có completion:

~~~yaml
groups:
  - name: worker-progress-alerts
    rules:
      - alert: OrderWorkerNoProgress
        expr: |
          queue_messages_ready{queue="orders"} > 0
          and on (service, queue)
          rate(queue_completed_total{queue="orders"}[10m]) == 0
        for: 5m
        labels:
          severity: page
          service: order-processing
          team: commerce
        annotations:
          summary: "Order worker has no completion progress"
          description: >-
            Orders are waiting but no job has completed in the last 10 minutes.
            Check consumer health, in-flight messages and dependency failures.
~~~

Rule này cần thêm xử lý no-data và kiểm tra semantics của counter. Nếu queue không có traffic, absence of completion là bình thường; điều kiện queue_messages_ready > 0 giúp tránh page khi queue rỗng, nhưng vẫn cần alert riêng cho telemetry bị mất hoặc consumer không có mặt khi queue đang hoạt động.

### Cảnh báo retention risk

Nếu có metric retention limit hoặc thời gian còn lại trước khi message hết hạn, cảnh báo nên so sánh oldest age với giới hạn đó. Ví dụ, warning khi oldest age vượt 70% retention và page khi vượt 90%, nếu thời gian drain dự kiến không còn đủ. Không đợi tới khi broker xóa message mới phản ứng.

## 8. Tránh page do backlog tạm thời

### Dùng thời gian xác nhận và xu hướng

Một burst vài phút có thể làm queue depth tăng mạnh. Có thể dùng for, cửa sổ rate hoặc điều kiện kết hợp để xác nhận tình trạng kéo dài. Nhưng for không thay thế việc hiểu deadline: nếu một message quan trọng đã quá hạn, chờ thêm thời gian có thể không phù hợp.

### So sánh với baseline theo chu kỳ

Queue có thể tăng theo lịch:

- Đầu giờ làm việc.
- Cuối ngày khi chạy batch.
- Sau khi mở chiến dịch hoặc phát hành phiên bản.
- Khi đồng bộ dữ liệu theo lịch.

Dùng baseline theo giờ/ngày và lịch batch để phân biệt chu kỳ bình thường với bất thường. Baseline không được dùng để hợp thức hóa việc liên tục vi phạm deadline; nếu workload bình thường cũng không đáp ứng SLO, cần điều chỉnh capacity hoặc cam kết.

### Dùng dự báo drain thay vì queue depth cố định

Nếu có thể tính arrival, completion và backlog, hãy hiển thị:

- Queue depth hiện tại.
- Net drain rate.
- Estimated drain time.
- Oldest age.
- Deadline/retention còn lại.

Một dashboard có thể cho thấy queue depth đang cao nhưng drain time chỉ 8 phút trong khi deadline còn 25 phút. Đây là thông tin hữu ích hơn một ngưỡng depth cố định.

## 9. Xử lý khi queue không tự phục hồi

Khi bằng chứng cho thấy queue đang bị kẹt hoặc sẽ trễ deadline, đi theo quy trình có kiểm soát:

1. Xác định queue, partition, workload và mức độ ảnh hưởng.
2. Kiểm tra consumer đang chạy, nhận message và hoàn tất công việc hay không.
3. Xem log lỗi, retry count, in-flight/unacked và DLQ.
4. Kiểm tra dependency, quota, connection pool, credentials và network.
5. Xác định poison message hoặc hot partition.
6. Đánh giá retention, deadline và thời gian drain dự kiến.
7. Chọn hành động giảm thiểu: khôi phục dependency, tăng consumer có kiểm soát, giảm arrival, tách workload hoặc cách ly message lỗi.
8. Theo dõi completion rate, oldest age, duplicate rate và kết quả nghiệp vụ sau hành động.
9. Nếu có nguy cơ mất dữ liệu, kích hoạt incident response và bảo toàn bằng chứng.

### Tăng consumer không phải lúc nào cũng đúng

Scale consumer có thể tăng completion rate khi bottleneck nằm ở worker capacity. Nhưng nếu dependency đã quá tải, tăng consumer sẽ làm số kết nối và request downstream tăng thêm, khiến hệ thống tệ hơn. Trước khi scale, kiểm tra:

- CPU, memory, thread pool và concurrency của worker.
- Capacity và connection limit của dependency.
- Rate limit của API ngoài.
- Lock contention và transaction duration.
- Partition count hoặc giới hạn consumer group.
- Chi phí xử lý trung bình và tỷ lệ retry.

Tăng capacity theo từng bước, quan sát tác động và có ngưỡng dừng. Đừng tăng concurrency vượt mức dependency có thể phục vụ an toàn.

### Xử lý retry và DLQ

Retry nên có backoff, jitter và giới hạn số lần thử phù hợp. Nếu lỗi mang tính xác định, retry liên tục không giúp phục hồi. Cần:

- Phân biệt lỗi tạm thời và lỗi dữ liệu không thể xử lý.
- Cách ly poison message vào DLQ theo chính sách.
- Ghi nguyên nhân, message ID và số lần thử.
- Có owner rà soát DLQ và quyết định sửa, bỏ hoặc replay.
- Replay theo tốc độ có kiểm soát, bảo đảm idempotency và thứ tự nếu nghiệp vụ yêu cầu.

Không xóa DLQ để làm dashboard đẹp hơn. Không replay toàn bộ DLQ vào production khi chưa xác định nguyên nhân và khả năng chịu tải của consumer/dependency.

## 10. Bảo vệ tính đúng đắn khi khôi phục

Queue phục hồi về depth thấp không đảm bảo mọi công việc đã hoàn tất đúng. Sau khi xử lý backlog, xác minh:

- Message quan trọng đã được acknowledge sau khi hoàn tất đúng.
- Không có message bị mất hoặc hết retention.
- Không có giao dịch bị xử lý trùng.
- Ordering constraint được giữ nếu nghiệp vụ yêu cầu.
- DLQ đã được rà soát và có quyết định cho từng nhóm lỗi.
- Backlog theo tenant/partition không còn bị bỏ sót.
- Dữ liệu downstream đã nhất quán và checkpoint/watermark tiến lên.
- Job trễ đã hoàn tất trước deadline hoặc có thông báo xử lý ngoại lệ.

Với giao dịch tài chính hoặc dữ liệu quan trọng, đối soát số lượng và trạng thái nguồn/đích có thể cần thiết. Không kết luận phục hồi chỉ từ queue depth bằng 0.

## 11. Ví dụ: burst có thể drain và queue bị kẹt

### Trường hợp A — Backlog tạm thời sau batch

- Queue depth tăng từ 5.000 lên 40.000 message sau batch import.
- Arrival rate đạt 200 message/giây trong 3 phút.
- Sau batch, arrival giảm còn 30 message/giây.
- Consumer hoàn tất 150 message/giây.
- Oldest age tăng từ 40 giây lên 3 phút rồi bắt đầu giảm.
- Deadline xử lý là 30 phút; DLQ không tăng.

Net drain sau batch là 120 message/giây. Nếu backlog còn 36.000 message, thời gian drain ước tính khoảng 5 phút. Nếu các điều kiện ổn định và deadline còn đủ, có thể theo dõi bằng dashboard hoặc warning.

### Trường hợp B — Consumer kẹt ở dependency

- Queue depth tăng liên tục từ 2.000 lên 25.000.
- Arrival rate là 60 message/giây.
- Completion rate giảm còn 5 message/giây.
- Oldest age tăng từ 2 phút lên 22 phút.
- Consumer vẫn sống nhưng log có database timeout.
- Retry count và in-flight message tăng.
- Deadline xử lý là 15 phút.

Net backlog tăng 55 message/giây; hệ thống không thể drain với capacity hiện tại. Oldest age đã vượt deadline. Đây là tình huống page: kiểm tra database, giới hạn retry, đánh giá khả năng phục hồi và tránh scale consumer mù quáng.

### Trường hợp C — Một poison message chặn partition

- Tổng queue depth chỉ có 80 message.
- Consumer group xử lý tốt các partition khác.
- Một partition có lag tăng và offset không tiến triển.
- Cùng message schema lỗi xuất hiện nhiều lần.
- DLQ tăng chậm; oldest age của partition vượt deadline.

Tổng queue depth thấp không phản ánh đúng mức độ nghiêm trọng. Cần xác định message gây kẹt, cách ly theo chính sách và kiểm tra thứ tự xử lý trước khi replay. Nếu partition chứa giao dịch quan trọng, có thể cần page ngay.

## 12. Mẫu ghi nhận đánh giá queue

YAML dưới đây là mẫu ghi nhận vận hành, không phải schema cấu hình của một broker cụ thể.

~~~yaml
queue_triage:
  queue: orders
  service: order-processing
  environment: production
  observed_at: "2026-12-01T10:30:00Z"

  backlog:
    ready: 18000
    in_flight: 1200
    oldest_message_age_seconds: 720
    retention_remaining_seconds: 5400

  rates:
    arrival_per_second: 40
    completed_per_second: 70
    net_drain_per_second: 30
    estimated_drain_seconds: 600

  objective:
    processing_deadline_seconds: 1800
    oldest_age_within_deadline: true

  consumers:
    active: 24
    expected: 24
    completion_progress: true
    retry_rate: stable
    dead_letter_growth: false

  assessment:
    state: temporary_backlog
    user_impact: no_confirmed_slo_breach
    confidence: medium
    next_review_at: "2026-12-01T10:35:00Z"

  action:
    type: monitor
    owner: order-processing-oncall
    escalation_if:
      - "oldest age approaches 1800 seconds"
      - "completion rate falls below arrival rate for 10 minutes"
      - "consumer progress stops"
~~~

Các số liệu trong mẫu chỉ là ví dụ. Trạng thái temporary_backlog chỉ hợp lý khi phép đo arrival/completion đáng tin, deadline còn đủ và các tín hiệu consumer/DLQ không cho thấy lỗi nghiêm trọng.

## 13. Kiểm thử cảnh báo queue

Trước khi bật page, kiểm tra các tình huống:

| Kịch bản | Cách mô phỏng | Kết quả mong đợi |
|---|---|---|
| Burst ngắn | Tăng producer trong vài phút rồi giảm | Queue tăng rồi drain; không page nếu deadline vẫn được đáp ứng |
| Backlog kéo dài | Duy trì arrival cao hơn completion | Warning hoặc page theo deadline và burn/drain risk |
| Consumer dừng | Dừng consumer trong môi trường test | Completion về 0, oldest age tăng và alert chuyển cấp |
| Consumer sống nhưng kẹt | Mô phỏng worker không hoàn tất job | Health check còn xanh nhưng progress alert kích hoạt |
| Dependency lỗi | Làm dependency trả timeout có kiểm soát | Retry/backoff hoạt động; cảnh báo chỉ ra dependency và queue risk |
| Poison message | Gửi message sai schema | Message được cách ly/DLQ theo chính sách; không retry vô hạn |
| Partition skew | Dồn message vào một key/partition | Alert theo partition phát hiện lag cục bộ |
| Retention risk | Giảm tốc độ xử lý để oldest age gần retention | Page trước khi message hết hạn |
| No traffic | Queue rỗng và không có producer | Không page do completion rate bằng 0 |
| Telemetry mất | Ngừng exporter/collector | Alert telemetry riêng; không coi queue rỗng |
| Replay DLQ | Replay một nhóm message test | Idempotency, ordering và downstream capacity được bảo vệ |
| Drain sau phục hồi | Khôi phục dependency hoặc consumer | Completion vượt arrival, backlog giảm và oldest age hạ |

Ghi nhận false page, thời gian phát hiện, thời gian drain và số message trễ deadline. Một rule tốt cần phát hiện queue mất khả năng phục hồi đủ sớm, đồng thời không page cho burst bình thường đã có khả năng drain.

## 14. Checklist thiết kế cảnh báo

- [ ] Đã hiểu queue depth gồm ready, in-flight, delayed hay tổng nào.
- [ ] Có arrival rate và completion rate với cùng đơn vị, phạm vi và cửa sổ.
- [ ] Có oldest-message age và deadline nghiệp vụ.
- [ ] Có ước tính net drain và thời gian drain với giả định được ghi rõ.
- [ ] Theo dõi consumer progress, retry, timeout và DLQ.
- [ ] Theo dõi theo partition/tenant/priority nếu tổng hợp có thể che backlog cục bộ.
- [ ] Có cảnh báo riêng cho telemetry missing hoặc stale.
- [ ] Page dựa trên deadline, no-progress, retention risk hoặc tác động người dùng.
- [ ] Không dùng queue depth đơn lẻ làm điều kiện page cho mọi workload.
- [ ] Đã kiểm tra capacity của dependency trước khi scale consumer.
- [ ] Có chính sách poison message, DLQ, replay và idempotency.
- [ ] Có tiêu chí xác nhận phục hồi sau khi queue drain.

## 15. Bài tập thực hành

Một queue xử lý xác nhận đơn hàng có deadline 20 phút. Hiện tại có 24.000 message ready, oldest age 8 phút, arrival rate 50 message/giây và completion rate 90 message/giây. Consumer đang hoạt động, DLQ ổn định.

1. Tính net drain rate và thời gian drain ước tính.
2. Đánh giá liệu backlog có thể phục hồi trước deadline nếu tải giữ ổn định.
3. Xác định thêm dữ liệu cần kiểm tra để xác nhận phép dự báo đáng tin.
4. Giả sử completion giảm xuống 30 message/giây trong 10 phút. Tính tốc độ backlog tăng và đánh giá lại rủi ro.
5. Giả sử completion bằng 0 nhưng queue ready vẫn tăng. Liệt kê kiểm tra consumer, dependency, retry và in-flight.
6. Thiết kế một warning và một page rule; nêu rõ oldest age, completion, deadline và thời gian xác nhận.
7. Đề xuất cách xử lý nếu một partition bị kẹt do poison message.
8. Viết tiêu chí xác nhận phục hồi sau khi backlog giảm về gần baseline.

Sau khi làm bài, hãy giải thích vì sao queue depth cao có thể chỉ là burst tạm thời và vì sao queue depth thấp vẫn có thể cần page. Nếu quyết định của bạn chỉ dựa trên một con số depth, hãy bổ sung arrival/completion, oldest age, deadline và tiến triển consumer.

Một hàng đợi chỉ được xem là phục hồi khi công việc tiếp tục hoàn tất đúng, backlog có thể drain trong giới hạn chấp nhận, message không bị mất hoặc xử lý trùng và kết quả nghiệp vụ đã được xác minh. Theo dõi tốc độ đến, tốc độ hoàn tất, tuổi message và deadline giúp đội vận hành phân biệt một đợt tích tụ bình thường với tình trạng hàng đợi đã mất khả năng tự phục hồi.
