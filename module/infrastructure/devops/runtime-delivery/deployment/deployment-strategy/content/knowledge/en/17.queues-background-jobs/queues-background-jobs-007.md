# Theo dõi backlog, tuổi thông điệp, thông lượng và dead-letter queue

Hàng đợi giúp tách thời điểm nhận yêu cầu khỏi thời điểm xử lý, nhưng cũng tạo ra một vùng chờ có thể tích tụ khi producer gửi nhanh hơn consumer xử lý. Một hệ thống có API vẫn trả HTTP 200 không có nghĩa công việc phía sau đang hoàn tất đúng hạn. Backlog có thể tăng âm thầm, thông điệp cũ có thể nằm chờ quá lâu và message lỗi có thể bị retry liên tục hoặc chuyển vào dead-letter queue (DLQ) mà không ai phát hiện.

Bài học này thuộc chương **Hàng đợi và tác vụ nền** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Nội dung giúp người học theo dõi backlog, tuổi thông điệp, thông lượng, consumer lag, message đang xử lý và DLQ; xây dashboard/alert có ý nghĩa; chẩn đoán queue bị nghẽn; điều chỉnh consumer có kiểm soát; và đánh giá tác động của những chỉ số này trong quá trình triển khai phiên bản mới trên Kubernetes hoặc cloud.

## 1. Bốn tín hiệu cần theo dõi

Khi quan sát một queue, không nên chỉ nhìn số lượng message đang chờ. Cần kết hợp ít nhất bốn nhóm tín hiệu:

1. **Backlog / queue depth:** có bao nhiêu message chưa được xử lý hoặc chưa được consumer xác nhận?
2. **Message age:** message cũ nhất đã chờ bao lâu? Thời gian chờ có đang vượt SLA/SLO nghiệp vụ không?
3. **Throughput:** producer đưa message vào và consumer hoàn tất message ra với tốc độ bao nhiêu?
4. **Dead-letter queue:** có bao nhiêu message bị loại khỏi luồng xử lý bình thường vì lỗi, hết hạn hoặc vượt giới hạn retry?

Các tín hiệu bổ sung gồm số consumer hoạt động, số message in-flight/unacknowledged, consumer lag theo partition, retry rate, thời gian xử lý, kích thước payload, queue storage, lỗi dependency và tỷ lệ xử lý thành công.

| Tín hiệu | Câu hỏi vận hành | Khi xấu đi có thể báo hiệu |
| --- | --- | --- |
| Backlog | Số message đang chờ có tăng liên tục không? | Consumer thiếu capacity, dependency chậm hoặc producer tăng đột biến |
| Tuổi message | Công việc cũ nhất đã chờ bao lâu? | Người dùng nhận kết quả trễ dù queue depth không quá lớn |
| Throughput | Tốc độ nhận và hoàn tất có cân bằng không? | Consumer xử lý chậm, retry tăng hoặc producer tạo tải vượt năng lực |
| Consumer lag / in-flight | Consumer có theo kịp nguồn dữ liệu và có đang giữ quá nhiều message không? | Partition bị lệch, worker treo, ack chậm hoặc concurrency không phù hợp |
| DLQ | Có message bị chuyển sang luồng lỗi không? | Payload lỗi, code regression, schema không tương thích hoặc dependency thất bại |

Không có một con số backlog “tốt” dùng chung cho mọi hệ thống. Queue xử lý email có thể chấp nhận chờ vài phút; queue xử lý thanh toán hoặc cấp quyền có thể cần thời gian tính bằng giây. Hãy đặt ngưỡng theo cam kết nghiệp vụ và thời hạn hoàn thành công việc.

## 2. Backlog và queue depth

**Backlog** là lượng công việc đã được nhận nhưng chưa hoàn tất. Cách broker đếm backlog khác nhau: có broker đếm message đang ready, broker khác đếm offset chưa được consumer commit, còn một số dịch vụ cloud tách message visible, in-flight và delayed.

Để hiểu xu hướng, so sánh tốc độ message đến với tốc độ xử lý hoàn tất:

\[
\Delta Q \approx (\lambda_{in} - \lambda_{done})\,\Delta t
\]

Trong đó:

- (Q): backlog theo cách định nghĩa của queue.
- (lambda_{in}): tốc độ message được enqueue/publish.
- (lambda_{done}): tốc độ message được xử lý và xác nhận hoàn tất.
- (Delta t): khoảng thời gian quan sát.

Nếu tốc độ đến lớn hơn tốc độ hoàn tất trong một khoảng đủ dài, backlog sẽ tăng. Nếu consumer hoàn tất nhanh hơn tốc độ đến, backlog có thể giảm. Một burst ngắn không nhất thiết là sự cố nếu hệ thống có đủ capacity và backlog được xử lý trước deadline nghiệp vụ.

Ví dụ, producer tạo 120 message/giây và consumer hoàn tất 100 message/giây. Backlog tăng khoảng 20 message/giây; sau 10 phút, có thể tăng khoảng 12.000 message nếu tốc độ duy trì và không có yếu tố khác. Nếu sau đó consumer hoàn tất 150 message/giây trong khi producer trở về 100 message/giây, backlog giảm khoảng 50 message/giây.

### Đừng nhầm queue depth với số công việc chưa bắt đầu

Một số broker tách message thành nhiều trạng thái:

- **Ready/visible:** message đang chờ consumer nhận.
- **In-flight/unacknowledged/invisible:** consumer đã nhận nhưng chưa xác nhận hoàn tất; có thể đang xử lý hoặc bị treo.
- **Delayed/scheduled:** message chưa tới thời điểm được giao.
- **Completed/acknowledged/committed:** message đã được xác nhận hoặc offset đã được commit theo semantics broker.
- **Dead-lettered:** message bị chuyển sang queue lỗi.

Nếu dashboard chỉ hiển thị Ready, số liệu có thể giảm ngay khi consumer nhận message, dù công việc chưa hoàn tất. Khi đó cần theo dõi thêm in-flight, processing duration và ack/commit rate.

## 3. Tuổi thông điệp và thời gian chờ

**Message age** thường là khoảng thời gian từ lúc message được tạo/enqueue tới thời điểm hiện tại hoặc thời điểm consumer bắt đầu xử lý. Với queue có nhiều trạng thái, cần ghi rõ đang đo tuổi của message còn chờ, tuổi của message in-flight hay độ trễ end-to-end.

Chỉ số thường hữu ích nhất cho cảnh báo backlog là **age của message cũ nhất chưa xử lý**. Nó cho biết công việc đang bị bỏ chờ lâu đến mức nào. Tuy nhiên, một message cũ có thể là message bị poison hoặc bị trì hoãn có chủ đích; cần xem thêm phân bố tuổi và loại message.

Các phép đo nên phân biệt:

| Chỉ số | Định nghĩa | Ý nghĩa |
| --- | --- | --- |
| Oldest message age | Tuổi của message cũ nhất đang chờ | Phát hiện công việc bị mắc kẹt hoặc chậm kéo dài |
| Queue wait time | Thời gian từ enqueue tới lúc consumer bắt đầu xử lý | Đo thời gian chờ trước khi được worker nhận |
| Processing duration | Thời gian từ lúc bắt đầu xử lý tới khi hoàn tất/ack | Đo tốc độ xử lý của worker và dependency |
| End-to-end completion time | Từ lúc nghiệp vụ tạo công việc tới khi kết quả hoàn tất | Đo trải nghiệm và SLA nghiệp vụ thực tế |
| Age percentiles | p50/p95/p99 của tuổi message trong tập đo phù hợp | Thể hiện phân bố thay vì chỉ một message cực trị |

Ví dụ, queue depth chỉ có 30 message nhưng oldest age là 25 phút; nếu SLA là hoàn tất trong 2 phút, đây vẫn là sự cố. Ngược lại, backlog 50.000 message trong một batch import có thể bình thường nếu batch được lên lịch, deadline là 2 giờ và throughput hiện tại đủ hoàn thành đúng hạn.

### Timestamp phải đáng tin cậy

Để đo tuổi chính xác, cần timestamp tạo message hoặc timestamp enqueue do broker cung cấp. Nếu dùng timestamp từ producer, kiểm tra clock skew giữa các máy và timezone. Với Kafka, record timestamp có thể phản ánh thời điểm create hoặc append tùy cấu hình. Với message bị retry/requeue, phân biệt thời điểm tạo ban đầu với lần giao gần nhất.

Không ghi đè timestamp gốc mỗi lần retry nếu cần biết message đã tồn tại bao lâu. Có thể lưu riêng `created_at`, `first_enqueued_at`, `last_attempt_at` và `attempt_count` trong metadata phù hợp.

## 4. Throughput: tốc độ đến và tốc độ hoàn tất

Throughput là số lượng hoặc khối lượng message được xử lý trong một đơn vị thời gian. Nên đo cả message/giây và byte/giây nếu payload có kích thước biến động đáng kể.

Các rate quan trọng:

- **Publish/enqueue rate:** message mới được đưa vào queue mỗi giây.
- **Delivery/receive rate:** message được broker giao cho consumer mỗi giây.
- **Completion/ack/commit rate:** message được xử lý xong và xác nhận mỗi giây.
- **Retry rate:** message được giao lại hoặc thử xử lý lại mỗi giây.
- **Dead-letter rate:** message chuyển vào DLQ mỗi giây.
- **Redelivery rate:** message đã được giao trước đó nhưng được giao lại.

Delivery rate không đồng nghĩa completion rate. Một consumer có thể nhận 1.000 message/giây nhưng chỉ hoàn tất 700 message/giây; phần còn lại đang in-flight hoặc sẽ retry. Nếu chỉ nhìn receive rate, dashboard có thể tạo cảm giác throughput cao dù backlog thực tế không giảm.

### Tính throughput trong cửa sổ đo

Với counter tích lũy, rate được tính từ chênh lệch counter trong khoảng thời gian, có xử lý counter reset khi process restart. Ví dụ khái niệm:

\[
\text{Completion rate} = \frac{\text{Số message hoàn tất trong cửa sổ}}{\text{Độ dài cửa sổ (giây)}}
\]

Nếu 18.000 message được ack trong 5 phút, completion rate trung bình là 60 message/giây. Cần phân biệt trung bình với peak rate và xem cửa sổ đủ ngắn để phát hiện biến động.

### Little's Law và mối quan hệ giữa backlog với thời gian chờ

Trong hệ thống ổn định, với các điều kiện đo phù hợp, định luật Little mô tả:

\[
L = \lambda W
\]

Trong đó (L) là số công việc trung bình trong hệ thống, (lambda) là throughput trung bình và (W) là thời gian trung bình một công việc ở trong hệ thống. Ví dụ, nếu hệ thống ổn định xử lý 50 message/giây và trung bình có 500 message đang chờ/được xử lý, thời gian trong hệ thống xấp xỉ 10 giây.

Đây là quan hệ trung bình trong trạng thái ổn định, không phải dự báo chính xác cho burst, queue không ổn định hoặc message có thời gian xử lý rất khác nhau. Không dùng nó để thay thế oldest age hoặc percentile latency.

## 5. Consumer lag và message đang xử lý

Consumer lag là khoảng cách giữa vị trí dữ liệu đã được tạo/ghi vào broker và vị trí consumer đã xử lý/commit. Khái niệm này đặc biệt phổ biến với Kafka và hệ thống log/stream có offset.

Với Kafka, lag thường được tính theo số record giữa log end offset và committed offset của consumer group trên từng partition. Lag tăng có thể do producer ghi nhanh hơn consumer, consumer bị dừng, rebalance kéo dài hoặc partition bị lệch tải. Lag theo số record không trực tiếp cho biết thời gian chờ; cần thêm timestamp/record age để ước lượng mức trễ theo thời gian.

Với RabbitMQ hoặc queue kiểu competing consumers, thường quan sát messages ready, messages unacknowledged, consumer count, delivery/ack rate và redelivery. Không gọi mọi message unacknowledged là backlog chờ: một phần đang được worker xử lý, phần khác có thể bị giữ lâu do worker treo.

Với Amazon SQS, các metric phổ biến phân biệt message visible, not visible và delayed; `ApproximateAgeOfOldestMessage` giúp ước lượng tuổi message cũ nhất. Đây là metric approximate và có semantics riêng, cần đọc cùng số lượng message và DLQ.

| Broker/kiểu queue | Tín hiệu cần xem | Lưu ý diễn giải |
| --- | --- | --- |
| RabbitMQ | `messages_ready`, `messages_unacknowledged`, consumer count, publish/deliver/ack rate, redelivery | Ready không bao gồm mọi message đã giao nhưng chưa ack; unacked có thể phản ánh xử lý chậm hoặc worker mất phản hồi |
| Kafka | Consumer group lag theo partition, committed offset, log end offset, records consumed rate, record timestamp age | Lag tính theo record/offset; partition skew có thể bị che bởi tổng lag |
| Amazon SQS | ApproximateNumberOfMessagesVisible, ApproximateNumberOfMessagesNotVisible, ApproximateNumberOfMessagesDelayed, ApproximateAgeOfOldestMessage | Metric approximate; visibility timeout và redrive policy ảnh hưởng cách đếm |
| Azure Service Bus | Active, scheduled, dead-letter, transfer dead-letter và message age/active message metrics tùy tier | Phân biệt subscription/queue và transfer DLQ; metric sẵn có phụ thuộc tier |
| Google Cloud Pub/Sub | Undelivered message backlog, oldest unacked message age, ack/dead-letter metrics theo subscription | Theo dõi theo subscription; ack deadline và retry policy ảnh hưởng redelivery |

Không so sánh trực tiếp một metric tên giống nhau giữa các broker nếu semantics khác nhau. Dashboard nên ghi chú metric nguồn và trạng thái message mà nó đại diện.

## 6. Dead-letter queue là gì?

**Dead-letter queue (DLQ)** là nơi nhận message không thể tiếp tục xử lý theo luồng bình thường sau khi đạt một điều kiện được cấu hình. Tùy broker, message có thể bị dead-letter khi consumer reject/nack không requeue, vượt số lần giao, hết TTL, queue vượt giới hạn hoặc subscription áp dụng redrive policy.

DLQ giúp cô lập message lỗi để không chặn queue chính và cho phép điều tra. Nó không tự sửa lỗi, cũng không phải nơi lưu trữ vô thời hạn để quên đi.

Các trường hợp thường gặp:

- Payload không đúng schema hoặc thiếu trường bắt buộc.
- Message chứa giá trị enum/format mà consumer hiện tại không hỗ trợ.
- Lỗi nghiệp vụ không thể retry, ví dụ mã tham chiếu không tồn tại.
- Dependency thất bại nhiều lần và message vượt ngưỡng retry.
- Message hết TTL hoặc quá hạn xử lý.
- Consumer phát hiện poison message có thể làm worker crash hoặc retry vô hạn.
- Queue overflow hoặc policy của broker chuyển message sang DLQ.

### Retry và dead-letter khác nhau

Retry phù hợp với lỗi tạm thời như timeout, rate limit hoặc dependency unavailable. DLQ phù hợp khi message đã vượt chính sách retry hoặc cần con người/hệ thống điều tra trước khi xử lý lại.

Không nên retry ngay lập tức trong vòng lặp vô hạn. Retry không có backoff có thể tạo hot loop, tăng tải dependency và làm queue ngày càng tắc. Dùng exponential backoff, jitter, giới hạn số lần thử và phân loại lỗi tạm thời/vĩnh viễn.

## 7. Theo dõi DLQ và metadata phục vụ điều tra

Một dashboard DLQ tối thiểu nên có:

- Tổng số message trong DLQ và xu hướng tăng/giảm.
- Tốc độ message mới đi vào DLQ.
- Tuổi của message cũ nhất trong DLQ.
- Phân bố theo reason/error code, source queue, consumer version và loại message.
- Số lần thử trước khi dead-letter.
- Thời điểm đầu tiên lỗi và thời điểm chuyển vào DLQ.
- Số message đang được điều tra, replay, loại bỏ có chủ đích hoặc đã giải quyết.

Metadata nên giữ đủ để điều tra mà không làm lộ thông tin nhạy cảm:

| Trường | Mục đích |
| --- | --- |
| `message_id` / event ID | Định danh duy nhất và hỗ trợ deduplication |
| `correlation_id` / trace ID | Liên kết với request hoặc workflow gốc |
| `created_at` / enqueue time | Đo tuổi và xác định thời điểm phát sinh |
| `source_queue` / topic / subscription | Biết luồng ban đầu |
| `attempt_count` | Xác định số lần giao/thử xử lý |
| `first_failure_at`, `last_attempt_at` | Phân biệt lỗi ban đầu và lần retry gần nhất |
| `error_code` / reason | Phân loại lỗi có thể hành động |
| `producer_version`, `consumer_version` | Phát hiện schema hoặc regression theo release |
| `schema_version` | Xác định format event/payload |
| `tenant_key` hoặc entity key giả danh | Nhận diện nhóm dữ liệu mà không ghi thông tin cá nhân thô |

Không đưa toàn bộ payload, token, email, số điện thoại hoặc dữ liệu thanh toán vào label metric hay log công khai. Nếu cần giữ payload để replay, áp dụng quyền truy cập hạn chế, mã hóa, retention và audit phù hợp.

## 8. Chẩn đoán backlog tăng

Backlog tăng không phải lúc nào cũng có cùng nguyên nhân. Hãy đọc các chỉ số theo quan hệ với nhau để tìm đúng nút thắt.

| Quan sát | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| Publish rate tăng đột biến, completion rate ổn định | Producer burst hoặc campaign/batch mới | Kiểm tra nguồn phát, lịch batch và khả năng queue hấp thụ burst |
| Publish ổn định, completion rate giảm | Consumer lỗi, chậm hoặc dependency suy giảm | Xem processing duration, error, CPU/RAM, DB latency và thread/connection pool |
| Ready tăng, unacked thấp, consumer count giảm | Consumer không chạy hoặc không nhận message | Kiểm tra Deployment/Job, autoscaler, subscription, auth và network |
| Ready giảm nhưng unacked tăng mạnh | Worker nhận nhiều message nhưng xử lý chậm/treo | Kiểm tra prefetch, concurrency, timeout, ack và dependency |
| Delivery rate cao nhưng ack/commit thấp | Retry/redelivery hoặc xử lý không hoàn tất | Kiểm tra error rate, ack timeout, poison message và idempotency |
| Kafka lag tăng ở một partition | Partition key skew hoặc consumer instance lỗi | Xem lag từng partition, key distribution và rebalance |
| Oldest age tăng dù depth nhỏ | Một message bị kẹt, partition bị chặn hoặc queue ưu tiên thấp | Kiểm tra message cũ, consumer ownership và scheduling |
| DLQ tăng cùng một error code | Regression hoặc schema không tương thích | Phân nhóm theo consumer release, payload schema và source |
| DLQ tăng sau deploy | Consumer mới lỗi hoặc contract thay đổi | So sánh release, rollback/disable consumer theo kế hoạch và giữ message |
| Queue storage tăng nhanh nhưng count không tăng tương ứng | Payload lớn hoặc message size tăng | Theo dõi bytes, compression, payload changes và retention |

### Trình tự điều tra

1. Xác định queue/topic/subscription nào bị ảnh hưởng và bắt đầu từ thời điểm nào.
2. So sánh enqueue rate với completion/ack/commit rate.
3. Xem oldest age, percentile wait time và lag theo partition/queue.
4. Kiểm tra consumer count, in-flight/unacked, restart, CPU/RAM và processing duration.
5. Kiểm tra lỗi downstream như database, API, rate limit, DNS và network.
6. Phân tích retry/redelivery và DLQ theo error code, schema version và consumer release.
7. Đối chiếu với thời điểm deploy, config change, migration hoặc traffic campaign.
8. Chọn biện pháp giảm tải/khôi phục, rồi xác minh backlog và age đang giảm.

Không tăng số consumer ngay khi backlog tăng mà chưa xác định bottleneck. Nếu database đã quá tải, tăng worker có thể làm số connection và lock tăng, khiến throughput thực tế giảm thêm.

## 9. Capacity và cách ước lượng thời gian xả backlog

Để biết backlog có thể được xử lý trước deadline hay không, ước lượng tốc độ xử lý ròng:

\[
\text{Drain rate} = \text{Completion rate} - \text{Arrival rate}
\]

Nếu backlog hiện tại là (Q) và drain rate dương, thời gian xả gần đúng:

\[
T_{drain} \approx \frac{Q}{\text{Drain rate}}
\]

Ví dụ: queue có 36.000 message, consumer hoàn tất 180 message/giây và producer tiếp tục tạo 60 message/giây. Drain rate là 120 message/giây; thời gian xả xấp xỉ 300 giây (5 phút), giả sử throughput ổn định và mọi message có chi phí xử lý tương tự.

Nếu completion rate nhỏ hơn hoặc bằng arrival rate, backlog không thể giảm trong điều kiện hiện tại. Cần tăng capacity, giảm tốc độ producer, xử lý dependency bottleneck hoặc thay đổi cách chia tải.

### Ước lượng số consumer

Một ước lượng thô:

\[
N \approx \frac{\lambda_{target}}{\mu_{worker}}
\]

Trong đó (lambda_{target}) là throughput mục tiêu và (mu_{worker}) là throughput ổn định của một worker. Ví dụ cần hoàn tất 240 message/giây, một worker đo được 30 message/giây ở mức tài nguyên cho phép, ước lượng ban đầu là 8 worker. Thực tế cần thêm headroom và đo lại khi scale vì contention, shared dependency, partition count và message size có thể làm throughput mỗi worker giảm.

Đây chỉ là điểm bắt đầu cho load test, không phải công thức capacity chính xác. Nếu worker xử lý message có chi phí rất khác nhau, nên đo theo loại công việc hoặc weighted workload thay vì chỉ đếm message.

## 10. Điều chỉnh consumer có kiểm soát

Các biện pháp phổ biến để xử lý backlog:

- Tăng replica/concurrency nếu bottleneck nằm ở worker và dependency còn capacity.
- Tăng prefetch/batch size khi overhead giao nhận lớn, nhưng giới hạn số message in-flight và memory.
- Giảm concurrency nếu database, API downstream hoặc broker đang quá tải.
- Tối ưu query, connection pool, serialization và thời gian xử lý mỗi message.
- Dùng backoff và jitter để tránh retry storm.
- Giới hạn tốc độ producer hoặc áp dụng admission control khi queue vượt ngưỡng.
- Tách queue theo loại workload hoặc priority để công việc quan trọng không bị chặn bởi batch chậm.
- Tăng partition hoặc thay key strategy với Kafka khi có partition skew; cần kế hoạch thay đổi topology và consumer group.

### Backpressure

Backpressure là cơ chế phản hồi tải ngược về producer hoặc upstream khi consumer/queue gần quá giới hạn. Ví dụ, API có thể từ chối tạm thời yêu cầu mới, trả `429`/`503` với retry guidance hoặc giảm tốc độ publish. Với batch producer, có thể pause, giảm concurrency hoặc giới hạn tốc độ.

Nếu producer luôn gửi nhanh hơn consumer, chỉ tăng queue retention sẽ trì hoãn sự cố chứ không giải quyết nguyên nhân. Queue có giới hạn dung lượng, retention hoặc chi phí; backlog có thể chiếm disk, tăng latency và làm message hết hạn.

## 11. Autoscaling consumer theo backlog và age

Autoscaling consumer có thể dùng queue depth, consumer lag, oldest age hoặc custom metric. Chỉ dùng CPU có thể không hiệu quả với worker chủ yếu chờ I/O: CPU thấp nhưng backlog tăng mạnh.

Một policy nên xem xét:

- Backlog trên mỗi consumer hoặc lag trên mỗi partition.
- Oldest message age so với deadline nghiệp vụ.
- Arrival/completion rate và drain rate.
- Consumer processing duration và lỗi.
- Capacity của database/API/broker phía sau.
- Giới hạn concurrency/partition và thời gian scale-up.
- Scale-down stabilization để tránh dao động replica.

Ví dụ KEDA ScaledObject cho một queue, minh họa cách scale Deployment theo số message:

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: invoice-worker-scaler
  namespace: billing
spec:
  scaleTargetRef:
    name: invoice-worker
  minReplicaCount: 2
  maxReplicaCount: 20
  pollingInterval: 15
  cooldownPeriod: 120
  triggers:
    - type: rabbitmq
      metadata:
        protocol: amqp
        queueName: invoice-jobs
        mode: QueueLength
        value: "100"
      authenticationRef:
        name: rabbitmq-trigger-auth
```

Đây là ví dụ minh họa cho KEDA với RabbitMQ scaler; cần kiểm tra phiên bản KEDA, schema trigger, vhost, TLS, authentication và cách cấp secret theo môi trường. `value: "100"` là mục tiêu queue length trên replica theo semantics của scaler, không phải ngưỡng cảnh báo phổ quát. `maxReplicaCount` cần dựa trên capacity downstream; scale lên 20 worker có thể gây quá tải database nếu mỗi worker mở nhiều connection.

### Hạn chế autoscaling theo một metric duy nhất

Nếu scale chỉ theo depth, autoscaler có thể tăng replica khi queue chứa message delayed hoặc message có thể không xử lý được. Nếu scale chỉ theo age, một message poison có thể giữ oldest age cao và khiến hệ thống scale tối đa vô ích. Kết hợp depth, age, throughput, consumer health và DLQ để quyết định.

Với Kafka, số consumer hoạt động song song trong một consumer group thường bị giới hạn bởi số partition đang được assign. Tăng replica vượt số partition không nhất thiết tăng throughput; có thể chỉ tạo consumer idle và rebalance thêm. Với queue khác, concurrency còn bị giới hạn bởi broker, prefetch và dependency.

## 12. Dead-letter policy và retry có kiểm soát

DLQ cần có policy rõ ràng. Trước khi message được chuyển vào DLQ, cần biết lý do và số lần đã thử. Một policy điển hình:

1. Phân loại lỗi: transient, throttling, dependency unavailable, invalid payload hoặc business rejection.
2. Retry lỗi tạm thời với exponential backoff và jitter.
3. Giới hạn số lần thử hoặc tổng thời gian retry.
4. Sau ngưỡng, dead-letter message cùng metadata lỗi.
5. Cảnh báo theo DLQ rate, depth và oldest age.
6. Điều tra nguyên nhân, sửa code/data/config rồi mới replay.

Ví dụ backoff minh họa:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

Giới hạn số lần retry và thêm jitter giúp tránh nhiều worker cùng retry dependency tại một thời điểm. Với một số broker, delay có thể được triển khai bằng retry queue/TTL, scheduled message hoặc visibility timeout; semantics khác nhau và cần tránh tạo vòng lặp dead-letter qua lại.

### Không phải mọi lỗi đều nên retry

| Loại lỗi | Hành động gợi ý |
| --- | --- |
| Timeout, network reset, dependency 5xx | Retry có backoff, giới hạn attempts và timeout tổng |
| HTTP 429 / throttling | Tôn trọng `Retry-After` nếu có, giảm concurrency |
| Database deadlock/transient conflict | Retry transaction theo giới hạn, dùng idempotency |
| Schema/payload không hợp lệ | Dead-letter hoặc quarantine để điều tra; không retry vô hạn |
| Business rule từ chối vĩnh viễn | Ghi nhận kết quả nghiệp vụ; chỉ DLQ nếu cần xử lý thủ công |
| Credential/permission sai | Pause hoặc alert; retry liên tục thường không giúp ích |
| Code regression theo release | Dừng rollout/consumer mới, giữ message và xử lý tương thích trước replay |

## 13. Xử lý và replay message từ DLQ

Replay là đưa message đã dead-letter trở lại luồng xử lý sau khi nguyên nhân được giải quyết. Replay không đơn giản là copy toàn bộ DLQ về queue chính.

Trước khi replay:

- Xác định nguyên nhân gốc và xác nhận code/config/schema đã được sửa.
- Kiểm tra message có còn hợp lệ theo nghiệp vụ và thời hạn không.
- Xác minh consumer mới hiểu schema version của message.
- Kiểm tra message đã được xử lý một phần ở lần thử trước chưa.
- Đảm bảo idempotency/deduplication để replay không tạo side effect trùng.
- Chọn batch nhỏ, rate limit và quan sát throughput/DLQ mới.
- Giữ bản gốc hoặc audit record để có thể truy vết.

Không replay toàn bộ DLQ cùng lúc nếu số lượng lớn. Replay có thể tạo burst mới, cạnh tranh với traffic bình thường và làm dependency quá tải. Nên thử một nhóm nhỏ, kiểm tra kết quả rồi tăng dần.

### Tránh vòng lặp DLQ

Nếu message được chuyển từ DLQ về queue chính nhưng lỗi chưa được sửa, nó có thể quay lại DLQ. Cần gắn replay count, nguồn replay và thời điểm; đặt giới hạn số lần replay và có trạng thái xử lý thủ công cho message vẫn thất bại.

Không xóa message khỏi DLQ trước khi xác nhận kết quả nghiệp vụ hoặc có quyết định lưu trữ/loại bỏ được phê duyệt. Với message chứa dữ liệu cá nhân, áp dụng retention và deletion policy phù hợp.

## 14. Dashboard và alert có thể hành động

Dashboard cần giúp trả lời nhanh: queue nào đang tích tụ, công việc cũ nhất chờ bao lâu, consumer có xử lý được không, và message lỗi có đang tăng không.

### Dashboard theo queue

| Panel | Metric/visualization | Cách đọc |
| --- | --- | --- |
| Backlog | Ready/visible/lag và in-flight theo thời gian | Phân biệt message chờ với message đã giao |
| Oldest age | Tuổi message cũ nhất và p95 wait time | So sánh với deadline/SLO |
| Rate | Publish, delivery, ack/commit, retry và DLQ rate | Xác định arrival/completion imbalance |
| Consumer health | Active consumer, replica, restart, processing duration | Phát hiện worker thiếu hoặc bị treo |
| Partition/tenant skew | Lag hoặc depth theo partition/tenant group | Phát hiện một nhóm bị nghẽn |
| DLQ | Depth, oldest age, incoming rate và reason | Phát hiện poison message/regression |
| Dependency | DB latency, connection pool, API errors, throttling | Tìm bottleneck ngoài broker |
| Capacity | Queue bytes, disk, broker utilization và retention | Phát hiện nguy cơ hết dung lượng |

### Thiết kế alert

Alert nên gắn với tác động và xu hướng, không chỉ một ngưỡng tĩnh:

- Oldest message age vượt thời hạn nghiệp vụ trong một khoảng liên tục.
- Backlog tăng liên tục và completion rate thấp hơn arrival rate.
- Drain time ước lượng vượt deadline hoặc cửa sổ xử lý.
- DLQ incoming rate tăng bất thường hoặc có message mới ở queue quan trọng.
- Consumer count bằng 0 trong khi queue còn message.
- Kafka lag tăng liên tục ở partition quan trọng hoặc consumer group mất progress.
- In-flight/unacked tăng kéo dài và ack rate giảm.
- Queue storage/broker disk tiến gần giới hạn.
- Retry/redelivery rate tăng đột biến sau một release.

Ngưỡng phải dựa trên SLO và baseline của queue. Có thể dùng warning khi age tăng nhưng chưa vi phạm deadline, critical khi công việc quan trọng sắp quá hạn hoặc consumer dừng hoàn toàn. DLQ có thể cần cảnh báo ngay cả khi chỉ có một message nếu queue xử lý thanh toán hoặc dữ liệu quan trọng.

Không tạo alert chỉ cho biết “queue depth > 10.000” nếu không ai biết hành động tiếp theo là gì. Mỗi alert cần owner, runbook, mức độ nghiêm trọng và thông tin queue/consumer/release liên quan.

## 15. Metric theo release để phát hiện regression khi deploy worker

Trong deployment strategy, queue metric là một phần của release health. Một consumer mới có thể làm API health vẫn xanh nhưng throughput giảm, retry tăng hoặc message chuyển vào DLQ.

Khi triển khai worker mới bằng Rolling Update, Blue-Green hoặc Canary, cần gắn metadata `consumer_version`/`release_id` vào log và metric. So sánh trước/sau deploy:

- Completion rate trên mỗi replica và tổng consumer group.
- Processing duration p50/p95/p99.
- Retry, redelivery, nack/reject và DLQ rate.
- Error code theo consumer version và schema version.
- Queue age và lag trước, trong và sau rollout.
- Dependency load: database, API downstream, connection pool và broker.
- Số message in-flight khi Pod bị terminate.

### Rolling Update worker

Worker cũ và mới có thể cùng nhận message trong lúc rollout. Vì vậy, cả hai phải hiểu schema message trong cửa sổ tương thích. Khi Pod dừng, cần graceful shutdown: ngừng nhận message mới, hoàn tất hoặc nack/requeue message đang xử lý theo semantics an toàn, rồi mới terminate. Không giảm replica quá nhanh nếu có job dài.

### Canary consumer

Có thể chạy một nhóm nhỏ consumer mới hoặc route một phần loại message tới candidate. Theo dõi throughput, age và DLQ theo version. Đảm bảo stable consumer không mất quyền xử lý message mà candidate không nhận, và candidate không tạo side effect trùng.

### Rollback consumer

Nếu worker mới lỗi, dừng nhận message mới ở candidate và đưa workload về phiên bản ổn định. Nhưng message candidate đã ack/commit hoặc đã thực hiện side effect không tự được xử lý lại. Trước rollback, kiểm tra in-flight, offset commit, idempotency và message đã xử lý một phần.

## 16. Ví dụ truy vấn và quan sát trên Kubernetes

Kubernetes không tự cung cấp backlog của mọi broker; cần exporter, integration hoặc metric do ứng dụng phát ra. Các lệnh sau giúp kiểm tra workload consumer và log, nhưng phải kết hợp với dashboard broker:

```bash
kubectl get deployment invoice-worker -n billing
kubectl get pods -n billing -l app=invoice-worker -o wide
kubectl describe deployment invoice-worker -n billing
kubectl logs deployment/invoice-worker -n billing --since=15m
kubectl get events -n billing --sort-by=.lastTimestamp
```

Kiểm tra HPA/KEDA nếu có:

```bash
kubectl get hpa -n billing
kubectl get scaledobject -n billing
kubectl describe scaledobject invoice-worker-scaler -n billing
```

Đối chiếu thời điểm backlog tăng với Pod restart, rollout, OOMKilled, autoscaling event và lỗi dependency. Một Deployment có đủ replica không chứng minh consumer đang nhận message; cần xác minh broker subscription, consumer group, queue binding, quyền truy cập và progress.

### Gắn metric ứng dụng

Ứng dụng consumer nên phát metric có tên và label ổn định, ví dụ:

- `worker_messages_completed_total{queue,consumer_version}` — counter số message hoàn tất.
- `worker_messages_failed_total{queue,error_class,consumer_version}` — counter lỗi theo nhóm.
- `worker_processing_duration_seconds{queue,consumer_version}` — histogram thời gian xử lý.
- `worker_inflight_messages{queue,consumer_version}` — gauge số message đang xử lý.
- `worker_retries_total{queue,consumer_version}` — counter số lần retry.

Đây là tên metric gợi ý, không phải metric mặc định của Kubernetes hoặc broker. Không thêm `message_id`, user ID hoặc order ID làm label vì cardinality có thể tăng không giới hạn. Dùng trace/log có kiểm soát để truy vết từng message.

## 17. Ví dụ truy vấn PromQL mang tính khái niệm

Tên metric broker/exporter thay đổi theo phiên bản và cách cài đặt. Các biểu thức dưới đây minh họa cách tính từ counter/gauge do hệ thống của bạn cung cấp; cần thay bằng tên metric thực tế.

Completion rate:

```promql
sum by (queue) (
  rate(worker_messages_completed_total[5m])
)
```

Retry rate theo queue và consumer version:

```promql
sum by (queue, consumer_version) (
  rate(worker_retries_total[5m])
)
```

Tỷ lệ lỗi trên tổng message đã xử lý, tránh chia cho 0:

```promql
sum by (queue, consumer_version) (
  rate(worker_messages_failed_total[5m])
)
/
clamp_min(
  sum by (queue, consumer_version) (
    rate(worker_messages_completed_total[5m])
    + rate(worker_messages_failed_total[5m])
  ),
  0.001
)
```

Số message in-flight:

```promql
sum by (queue) (worker_inflight_messages)
```

Không dùng metric gợi ý này như thể nó đã tồn tại trong cluster. Xác minh exporter, metric type, label và semantics trước khi đưa biểu thức vào alert. Với counter, dùng `rate()`/`increase()` để xử lý reset; với gauge như queue depth, không dùng `rate()` thay cho giá trị hiện tại.

## 18. Thực hành: điều tra backlog tăng và DLQ sau khi deploy worker mới

**Bối cảnh:** `invoice-worker:v1` xử lý message từ queue `invoice-jobs`. Nhóm triển khai `v2` bằng Rolling Update để thêm logic thuế mới. Sau rollout, API vẫn trả request bình thường nhưng oldest message age tăng, completion rate giảm và DLQ bắt đầu nhận message có lỗi parse `tax_region`.

### Phần A — Đọc tín hiệu

1. Ghi backlog/ready, in-flight/unacked hoặc consumer lag theo broker.
2. Đo oldest message age và queue wait time so với SLA xử lý hóa đơn.
3. So sánh publish, delivery, completion/ack và retry rate trước/sau deploy.
4. Xem consumer count, replica, restart, processing duration và dependency latency.
5. Phân nhóm DLQ theo error code, schema version và consumer release.

### Phần B — Xác định nguyên nhân

1. Kiểm tra message chứa `tax_region` có schema version nào.
2. Xác minh `v2` có parser mới nhưng producer hoặc message cũ có thể chưa gửi field này.
3. Kiểm tra consumer `v1` và `v2` có cùng nhận message trong rollout không.
4. Kiểm tra lỗi parse có làm message retry liên tục hoặc bị dead-letter sau ngưỡng không.
5. Xác định dependency có bị quá tải hay throughput giảm chủ yếu do code regression.

### Phần C — Giảm tác động và khắc phục

1. Pause rollout hoặc ngừng scale candidate nếu lỗi gắn với `v2`.
2. Giữ message trong DLQ cùng metadata; không xóa hoặc replay hàng loạt.
3. Nếu schema cho phép, đưa consumer về phiên bản tương thích hoặc phát hành bản sửa có fallback cho `tax_region` thiếu.
4. Kiểm tra in-flight message, ack/commit và side effect trước khi terminate Pod candidate.
5. Sau khi sửa, replay một batch nhỏ từ DLQ với rate limit và theo dõi idempotency.

### Phần D — Xác minh phục hồi

1. Xác nhận completion rate cao hơn arrival rate đủ để backlog giảm.
2. Xác nhận oldest age đang giảm và nằm trong SLO.
3. Xác nhận retry/redelivery và DLQ incoming rate trở về baseline.
4. Đối soát số hóa đơn đã xử lý, tránh thiếu hoặc trùng giao dịch.
5. Ghi lại release version, thời điểm lỗi, nguyên nhân và hành động phục hồi.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Queue identity | Broker, queue/topic/subscription, consumer group và owner |
| Backlog | Ready/visible/lag, in-flight và xu hướng theo thời gian |
| Age | Oldest age, wait time p95/p99 và SLA |
| Throughput | Publish, delivery, completion/ack, retry và DLQ rate |
| Consumer | Replica, active consumers, processing duration, restart và release |
| DLQ | Depth, oldest age, reason/error code, schema version và attempt count |
| Root cause | Producer/schema, consumer regression, dependency hay partition skew |
| Recovery | Pause/rollback/fix, replay batch, rate limit và idempotency |
| Verification | Backlog drain, age, DLQ trend, SLO và đối soát nghiệp vụ |

## 19. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Phân biệt backlog, ready/visible, in-flight/unacknowledged, delayed và consumer lag.
2. Đo và diễn giải oldest message age, queue wait time, processing duration và end-to-end completion time.
3. So sánh publish, delivery, completion/ack, retry, redelivery và dead-letter throughput.
4. Giải thích backlog tăng bằng mối quan hệ arrival rate và completion rate.
5. Phân biệt semantics metric queue của RabbitMQ, Kafka, SQS và các broker cloud.
6. Nhận diện poison message, retry loop và nguyên nhân DLQ tăng.
7. Thiết kế dashboard/alert theo SLO, age, backlog trend, throughput và DLQ.
8. Điều chỉnh consumer/autoscaling có xét tới capacity của dependency và giới hạn partition.
9. Replay DLQ theo batch có kiểm soát, bảo đảm idempotency và đối soát kết quả.
10. Đánh giá queue health theo release khi triển khai Rolling Update, Canary hoặc rollback worker.

Backlog cho biết lượng công việc còn tồn, message age cho biết công việc đã phải chờ bao lâu, throughput cho biết hệ thống đang xử lý nhanh tới mức nào, còn DLQ cho biết phần công việc đã rời luồng bình thường vì không thể xử lý theo policy. Theo dõi đồng thời các tín hiệu này giúp đội vận hành phát hiện nghẽn sớm, xác định đúng bottleneck và mở rộng hoặc phục hồi consumer mà không tạo thêm tải hay xử lý trùng.
