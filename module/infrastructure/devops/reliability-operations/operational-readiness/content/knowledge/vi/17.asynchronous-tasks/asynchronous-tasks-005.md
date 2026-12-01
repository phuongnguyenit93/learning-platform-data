# Theo dõi độ trễ xử lý, thông điệp tồn và tốc độ tăng hàng đợi

Hàng đợi giúp tách thời điểm tiếp nhận công việc khỏi thời điểm xử lý, hấp thụ các đợt tải tăng và giảm phụ thuộc đồng bộ giữa các thành phần. Tuy nhiên, một queue vẫn có thể nhận message thành công trong khi hệ thống phía sau không xử lý kịp. Khi consumer chậm, số message tồn tăng, tuổi message lớn nhất kéo dài và kết quả nghiệp vụ đến muộn. Nếu chỉ theo dõi trạng thái broker hoặc số message hiện tại, đội vận hành có thể phát hiện vấn đề quá trễ hoặc nhầm một đợt backlog ngắn với tình trạng mất năng lực kéo dài.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Theo dõi độ trễ xử lý, thông điệp tồn và tốc độ tăng hàng đợi giúp chứng minh dịch vụ bất đồng bộ có thể hoàn thành công việc trong thời gian nghiệp vụ chấp nhận được, có đủ năng lực xử lý tải và có cách phản ứng khi backlog tăng.

Bài học này hướng dẫn cách phân biệt queue depth, backlog, message age và processing latency; đo tốc độ message đến và hoàn tất; dùng Little’s Law để hiểu quan hệ giữa backlog, throughput và thời gian chờ; đánh giá năng lực consumer, partition và dependency; thiết kế alert, autoscaling, backpressure và runbook. Trọng tâm là biến các metric hàng đợi thành tín hiệu vận hành gắn với SLI/SLO và kết quả nghiệp vụ.

## 1. Hiểu trạng thái của một công việc bất đồng bộ

Một công việc bất đồng bộ thường đi qua nhiều trạng thái: được tạo, publish, nhận bởi broker, chờ consumer, đang xử lý, hoàn tất hoặc thất bại. Tùy nền tảng, message có thể được giữ trong queue, partition, subscription, stream hoặc một kho công việc riêng.

### Các khái niệm cần phân biệt

- **Queue depth:** số message hiện đang được broker báo là chờ xử lý. Cách tính cụ thể phụ thuộc broker và trạng thái message.
- **Backlog:** lượng công việc đã được tiếp nhận nhưng chưa hoàn tất. Backlog có thể bao gồm message chưa được giao, message đang xử lý và công việc bị giữ lại theo semantics của hệ thống.
- **Oldest message age:** tuổi của message cũ nhất chưa hoàn tất hoặc chưa được xác nhận. Đây là tín hiệu trực tiếp về việc công việc đang chờ lâu đến mức nào.
- **Queue wait time:** thời gian từ lúc message được chấp nhận vào queue tới lúc consumer bắt đầu xử lý.
- **Processing duration:** thời gian consumer thực hiện công việc sau khi bắt đầu.
- **End-to-end completion latency:** thời gian từ lúc nghiệp vụ phát sinh công việc tới lúc kết quả cuối cùng được ghi nhận.
- **Arrival rate:** tốc độ message hoặc công việc mới đi vào hệ thống.
- **Completion rate:** tốc độ công việc được hoàn tất thành công.
- **Retry rate:** tốc độ công việc được thử lại sau lỗi hoặc timeout.
- **Consumer lag:** khoảng cách giữa vị trí message mới nhất và vị trí consumer đã xử lý/commit, thường dùng trong hệ thống stream hoặc log-based broker.

Các khái niệm trên không thể thay thế lẫn nhau. Queue depth thấp không đảm bảo oldest message age thấp nếu một message bị kẹt hoặc partition bị đói xử lý. Consumer lag có thể tăng dù queue depth không được hiển thị theo cùng cách. Completion rate cao cũng có thể che giấu backlog nếu arrival rate còn cao hơn.

### Vòng đời message

~~~mermaid
flowchart LR
    A[Producer tạo công việc] --> B[Broker chấp nhận message]
    B --> C[Message chờ xử lý]
    C --> D[Consumer nhận message]
    D --> E[Đang xử lý]
    E --> F{Kết quả}
    F -- Thành công --> G[Commit hoặc ACK]
    F -- Lỗi có thể retry --> H[Retry hoặc requeue]
    F -- Lỗi cuối --> I[Dead-letter hoặc quarantine]
    H --> C
~~~

Khi đo latency, cần xác định mốc bắt đầu và kết thúc theo semantics của hệ thống. Một số broker chỉ giảm queue depth sau acknowledgement; một số hệ thống ghi nhận message đã được giao nhưng vẫn tính là outstanding. Nếu không hiểu semantics, dashboard có thể diễn giải sai.

## 2. Chọn SLI cho dịch vụ bất đồng bộ

Người dùng thường quan tâm công việc được hoàn tất khi nào, chứ không chỉ message đã được publish thành công. Vì vậy, SLI của luồng bất đồng bộ nên phản ánh kết quả nghiệp vụ đầu cuối.

### Các SLI hữu ích

- Tỷ lệ công việc hoàn tất thành công trong thời hạn mục tiêu.
- Tỷ lệ message được xử lý trước deadline hoặc age threshold.
- End-to-end completion latency theo p50, p95 và p99.
- Tỷ lệ message thất bại cuối hoặc đi vào dead-letter queue.
- Tỷ lệ công việc bị mất, trùng hoặc xử lý sai nếu có thể đo.
- Tỷ lệ queue publish/accept thành công.
- Tỷ lệ consumer xử lý thành công trong lần đầu và sau retry.

Ví dụ SLI: “99% yêu cầu tạo hóa đơn được hoàn tất trong vòng 2 phút kể từ khi được tiếp nhận”. SLI này cần một operation ID hoặc correlation ID nối thời điểm tiếp nhận với thời điểm kết quả được ghi nhận.

### Phân biệt latency các giai đoạn

End-to-end completion latency có thể phân rã:

1. Producer preparation: thời gian tạo và chuẩn bị message.
2. Publish latency: thời gian gửi và nhận xác nhận từ broker.
3. Queue wait: thời gian message chờ consumer.
4. Processing duration: thời gian consumer xử lý.
5. Retry delay: thời gian chờ giữa các lần thử.
6. Finalization: thời gian commit kết quả và acknowledgement.

Không phải mọi hệ thống đều có thể đo từng giai đoạn. Hãy đo những mốc có thể thu thập đáng tin cậy và ghi rõ giới hạn. Tổng end-to-end latency nên được đo độc lập nếu nghiệp vụ cần SLO đầu cuối.

### SLO cần phản ánh deadline nghiệp vụ

Một số công việc có deadline cứng hoặc cửa sổ xử lý:

- Gửi OTP hoặc thông báo xác nhận.
- Hoàn tất thanh toán hoặc đối soát.
- Cập nhật tồn kho.
- Tạo hóa đơn.
- Xử lý lệnh đồng bộ dữ liệu.
- Tạo báo cáo theo giờ hoặc cuối ngày.

SLO có thể định nghĩa theo tỷ lệ công việc hoàn tất trong deadline, thay vì chỉ đặt p95 processing duration. Một consumer xử lý nhanh khi bắt đầu nhưng message chờ 30 phút vẫn có thể vi phạm trải nghiệm người dùng.

## 3. Đo queue depth, backlog và oldest message age

### Queue depth

Queue depth hữu ích để biết lượng message đang chờ tại thời điểm quan sát. Tuy nhiên, cần xác định broker đang tính:

- Chỉ message chưa được giao.
- Message chưa được acknowledgement.
- Message đang bị lock hoặc invisible trong visibility timeout.
- Message trong retry delay.
- Message ở các partition hoặc subscription cụ thể.

Dashboard nên ghi rõ semantics của từng metric. Không cộng các nhóm trạng thái nếu chúng có thể chồng lặp hoặc broker đã tính chúng trong một tổng khác.

### Backlog theo trạng thái

Nếu nền tảng cho phép, phân tách:

- Ready/pending: message có thể được giao.
- In-flight/unacknowledged: consumer đã nhận nhưng chưa hoàn tất.
- Delayed/retry: message đang chờ lần thử tiếp theo.
- Dead-letter/quarantine: message đã vượt chính sách retry hoặc cần can thiệp.
- Scheduled/future: công việc chưa tới thời điểm được phép xử lý.

Việc phân tách giúp xác định backlog tăng do thiếu consumer, xử lý chậm, retry storm hay một nhóm message lỗi.

### Oldest message age

Oldest message age đo khoảng thời gian từ khi message cũ nhất trong nhóm chưa hoàn tất được tạo hoặc tiếp nhận tới thời điểm hiện tại. Nó thường phản ánh mức độ trễ nghiệp vụ tốt hơn một con số queue depth đơn lẻ.

Ví dụ, queue có 50.000 message nhưng tất cả mới đến trong 5 giây có thể chỉ là burst ngắn. Queue có 100 message nhưng message cũ nhất đã chờ 45 phút có thể cho thấy một partition hoặc loại công việc đang bị kẹt.

Với hệ thống có message scheduled hoặc delay có chủ đích, cần loại trừ thời gian chờ hợp lệ theo chính sách. Không cảnh báo một message chưa đến hạn xử lý như backlog bất thường.

### Đo theo queue, partition và loại công việc

Tổng hợp toàn hệ thống có thể che giấu một queue hoặc partition đang gặp vấn đề. Nên phân tích theo:

- Queue/topic/subscription.
- Partition hoặc shard.
- Consumer group/worker pool.
- Loại công việc hoặc event type.
- Priority class.
- Tenant hoặc nhóm khách hàng phù hợp chính sách.
- Region/cluster.

Giới hạn label có cardinality cao. Không đưa message ID, user ID hoặc order ID vào metric label; dùng log/trace để điều tra từng công việc.

## 4. Đo arrival rate, completion rate và tốc độ tăng backlog

Queue tăng khi công việc đến nhanh hơn khả năng hoàn tất. Để hiểu xu hướng, cần đo cả dòng vào và dòng ra trong cùng khoảng thời gian.

### Arrival rate

Arrival rate là số message được broker chấp nhận hoặc số công việc được tạo trong một đơn vị thời gian. Nên phân biệt:

- Producer attempt rate: số lần producer thử publish.
- Accepted rate: số message broker chấp nhận.
- Unique business operation rate: số ý định nghiệp vụ mới.
- Redelivery/retry rate: số lần message cũ được gửi hoặc giao lại.

Nếu tính retry như công việc mới, arrival rate có thể bị thổi phồng. Ngược lại, nếu chỉ đo producer attempt mà bỏ qua broker rejection, đội ngũ có thể đánh giá quá cao số công việc đã được tiếp nhận.

### Completion rate

Completion rate nên tính theo công việc hoàn tất thành công, không chỉ message được ACK. Một consumer có thể ACK sau khi đưa công việc sang hệ thống khác nhưng nghiệp vụ cuối cùng chưa hoàn tất. Cần chọn mốc hoàn tất phù hợp với SLI.

Phân biệt:

- Processed rate: số message consumer đã xử lý.
- Acknowledged rate: số message đã ACK/commit.
- Successful completion rate: số công việc đạt kết quả nghiệp vụ.
- Terminal failure rate: số công việc kết thúc thất bại hoặc bị dead-letter.

### Queue growth rate

Trong một khoảng thời gian, tốc độ tăng backlog gần đúng bằng arrival rate trừ completion rate, sau khi tính đúng retry, drop và các thay đổi trạng thái:

**Backlog growth rate = Accepted arrival rate − Successful completion rate**

Nếu arrival rate là 900 công việc/giây và completion rate là 750 công việc/giây, backlog tăng khoảng 150 công việc/giây. Nếu chênh lệch duy trì 10 phút, lượng công việc tồn tăng khoảng 90.000.

Đây là phép ước lượng theo cửa sổ đo. Cần tính đến message bị xóa, hết hạn, chuyển dead-letter, batch ACK, duplicate và công việc đang in-flight để reconciliation chính xác.

### Xu hướng quan trọng hơn một snapshot

Theo dõi backlog theo thời gian:

- Đang tăng nhanh.
- Tăng chậm nhưng kéo dài.
- Ổn định ở mức cao.
- Đang giảm và thời gian drain dự kiến.
- Tăng theo chu kỳ tải.
- Tăng đột ngột sau release hoặc dependency outage.

Backlog ổn định ở mức cao không nhất thiết là bình thường. Cần xác định baseline, giới hạn dung lượng, oldest age và thời gian drain để quyết định có chấp nhận được hay không.

## 5. Dùng Little’s Law để hiểu queue

Little’s Law mô tả quan hệ giữa số lượng công việc trung bình trong hệ thống, tốc độ công việc đi qua và thời gian trung bình một công việc ở trong hệ thống:

**L = λ × W**

Trong đó:

- L: số công việc trung bình trong hệ thống (backlog hoặc work-in-system theo phạm vi đã chọn).
- λ: throughput trung bình, số công việc hoàn tất trong một đơn vị thời gian ở trạng thái ổn định.
- W: thời gian trung bình công việc ở trong hệ thống.

Có thể biến đổi:

**W = L / λ**

Ví dụ, nếu có trung bình 12.000 công việc trong hệ thống và hoàn tất 400 công việc/giây, thời gian trung bình theo mô hình xấp xỉ 30 giây.

Little’s Law hữu ích để ước lượng thời gian chờ hoặc kiểm tra tính hợp lý của metric, nhưng chỉ nên áp dụng khi các đại lượng dùng cùng phạm vi, cùng đơn vị và hệ thống ở trạng thái tương đối ổn định. Trong giai đoạn backlog tăng nhanh, throughput biến động hoặc có nhiều lớp queue, phép tính có thể không phản ánh đúng thời gian của message cũ nhất.

### Thời gian drain backlog

Nếu ngừng nhận công việc mới và consumer duy trì throughput ổn định, thời gian drain gần đúng:

**Drain time ≈ Backlog / Net drain rate**

Trong vận hành bình thường vẫn có arrival mới, net drain rate là completion rate trừ arrival rate:

**Net drain rate = Completion rate − Arrival rate**

Nếu completion rate không lớn hơn arrival rate, backlog không thể giảm. Nếu backlog là 120.000, completion rate 800/giây và arrival rate 500/giây, net drain rate là 300/giây, thời gian drain ước tính khoảng 400 giây.

Ước lượng này giả định workload đồng nhất và throughput ổn định. Nếu message có chi phí xử lý khác nhau, cần tính theo work units hoặc phân nhóm theo loại công việc.

## 6. Đo processing latency và thời gian chờ

Processing duration và queue wait time cần được đo riêng để xác định nguyên nhân chậm.

### Queue wait time

Queue wait time = thời điểm consumer bắt đầu xử lý − thời điểm broker/producer ghi nhận message được chấp nhận.

Thời điểm bắt đầu phải được ghi nhất quán. Nếu producer clock và consumer clock lệch nhau, phép trừ timestamp có thể sai. Nên đồng bộ thời gian và cân nhắc timestamp do broker cấp hoặc đo duration trong một hệ thống thời gian nhất quán.

### Processing duration

Processing duration = thời điểm xử lý kết thúc − thời điểm consumer bắt đầu xử lý.

Đo riêng:

- Thời gian lấy message.
- Thời gian xử lý logic.
- Thời gian gọi database/dependency.
- Thời gian commit kết quả.
- Thời gian tới acknowledgement.

Nếu processing duration tăng nhưng queue wait ổn định, có thể consumer hoặc dependency chậm. Nếu processing duration ổn định nhưng queue wait tăng, thường cần xem arrival rate, consumer capacity, partition assignment hoặc scheduling.

### End-to-end latency

End-to-end latency bắt đầu từ thời điểm nghiệp vụ phát sinh công việc và kết thúc khi kết quả nghiệp vụ được xác nhận. Nó có thể bao gồm publish, queue wait, retry delay, processing và các bước downstream.

Nên dùng histogram để tính p50/p95/p99, phân tích theo loại operation và priority. Mean có thể che giấu nhóm message bị chờ lâu. Với công việc có deadline, đo thêm tỷ lệ hoàn tất trước deadline và oldest overdue age.

## 7. Đánh giá năng lực consumer và điểm nghẽn

Consumer capacity phụ thuộc số worker, concurrency, thời gian xử lý mỗi message, khả năng song song hóa và giới hạn của dependency.

### Ước lượng năng lực cơ bản

Nếu một consumer xử lý trung bình 20 message/giây và có 10 consumer hoạt động độc lập, năng lực lý thuyết gần 200 message/giây. Thực tế có thể thấp hơn do:

- Message có độ phức tạp khác nhau.
- Consumer chờ database hoặc provider.
- Partition/key affinity giới hạn song song.
- Lock, transaction contention hoặc connection pool.
- Rate limit, quota và concurrency limit ở dependency.
- Retry, timeout và batch overhead.
- CPU, memory, network hoặc I/O saturation.

Không nhân đơn giản số consumer với throughput một consumer nếu chúng cùng tranh chấp một dependency hoặc không thể xử lý song song.

### Metric consumer

Theo dõi:

- Active/idle consumer count.
- Messages processed và successful completions.
- Processing duration histogram.
- In-flight/unacknowledged count.
- Retry, timeout, failure và dead-letter rate.
- Consumer restart, crash và rebalance count.
- CPU, memory, thread, connection pool và dependency wait.
- Partition assignment và số partition đang không có consumer.

### Phân biệt consumer capacity với dependency capacity

Tăng consumer có thể làm backlog giảm trong thời gian ngắn nhưng khiến database, API hoặc provider quá tải. Hãy theo dõi saturation và error rate của dependency khi thay đổi concurrency.

Nếu consumer đang chờ database lock, tăng worker chỉ làm tăng số transaction chờ. Nếu provider có quota 500 request/giây, tăng consumer vượt mức này có thể tạo thêm timeout và retry.

### Partition và parallelism

Với broker dựa trên partition, mức song song thường bị giới hạn bởi số partition hoặc semantics của key ordering. Có nhiều consumer hơn partition không đồng nghĩa throughput tăng. Một partition nóng hoặc key có lưu lượng lớn có thể tạo backlog cục bộ dù các partition khác rảnh.

Theo dõi lag, arrival rate và processing duration theo partition. Nếu cần tăng partition, đánh giá ảnh hưởng tới ordering, key distribution, consumer group và migration dữ liệu.

## 8. Retry, redelivery và dead-letter queue

Retry giúp xử lý lỗi tạm thời nhưng có thể khuếch đại tải khi dependency đang suy giảm. Một retry policy thiếu giới hạn có thể khiến backlog tăng nhanh hơn.

### Những metric cần theo dõi

- Retry attempt rate.
- Số lần thử trung bình trên mỗi operation.
- Tỷ lệ retry thành công.
- Message redelivery count.
- Retry delay và thời gian message ở retry queue.
- Dead-letter ingress rate và depth.
- Tuổi message cũ nhất trong DLQ.
- Số message bị poison hoặc thất bại lặp lại.

### Chính sách retry

Một chính sách cần xác định:

- Lỗi nào có thể retry và lỗi nào là terminal.
- Số lần retry tối đa.
- Exponential backoff và jitter.
- Deadline tổng của operation.
- Giới hạn concurrency của retry.
- Khi nào chuyển sang dead-letter/quarantine.
- Cách replay sau khi sửa nguyên nhân.

Không retry ngay lập tức với tốc độ không giới hạn. Backoff và jitter giúp tránh nhiều consumer cùng gọi lại dependency theo nhịp đồng bộ.

### DLQ không phải nơi kết thúc trách nhiệm

Dead-letter queue giữ message không thể xử lý theo chính sách bình thường. Cần có owner, alert, quy trình phân loại, thời hạn xử lý và cách replay an toàn.

Trước khi replay, xác minh schema, nguyên nhân lỗi, trạng thái nghiệp vụ và idempotency. Không replay toàn bộ DLQ nếu một số message có side effect đã xảy ra hoặc không còn hợp lệ.

## 9. Backpressure và kiểm soát tốc độ tiếp nhận

Backpressure là cơ chế phản hồi tình trạng quá tải để giới hạn hoặc điều tiết công việc đi vào hệ thống. Mục tiêu là bảo vệ consumer và dependency, tránh backlog vượt giới hạn và giữ các chức năng quan trọng hoạt động.

### Các lựa chọn

- Giới hạn tốc độ publish ở producer.
- Dùng quota theo tenant hoặc loại công việc.
- Giới hạn số message in-flight.
- Giảm concurrency của consumer khi dependency bão hòa.
- Tạm dừng hoặc trì hoãn loại công việc không critical.
- Đưa công việc vào queue riêng theo priority.
- Từ chối sớm hoặc trả trạng thái retryable cho producer khi đạt ngưỡng.
- Dùng load shedding cho công việc có thể bỏ hoặc trì hoãn theo chính sách.

### Thiết kế theo priority

Nếu tất cả công việc dùng chung một queue, một nhóm message lớn hoặc chậm có thể chặn các công việc quan trọng hơn. Có thể tách queue hoặc worker pool theo priority, nhưng cần tránh starvation cho nhóm ưu tiên thấp.

Ghi rõ:

- Priority class và SLA/deadline của từng nhóm.
- Tỷ lệ capacity tối thiểu cho nhóm critical.
- Cách phân bổ worker khi tải tăng.
- Quy tắc fairness theo tenant.
- Hành vi khi queue critical và non-critical cùng quá tải.

### Bảo vệ producer

Producer cần hiểu khi broker từ chối hoặc chậm:

- Timeout và retry có giới hạn.
- Publish confirmation được xử lý đúng.
- Có outbox hoặc durable buffer nếu cần bảo đảm không mất công việc.
- Không tạo retry storm.
- Có metric cho publish failure và producer-side queue.

Backpressure chỉ hiệu quả khi được truyền xuyên suốt. Nếu producer chỉ retry vô hạn trong memory, queue broker có thể ổn định nhưng ứng dụng producer vẫn cạn bộ nhớ hoặc mất công việc khi restart.

## 10. Autoscaling consumer theo backlog và độ trễ

Autoscaling consumer có thể giúp tăng capacity khi backlog tăng. Tuy nhiên, chỉ dùng queue depth có thể phản ứng sai nếu message có chi phí khác nhau hoặc dependency đã đạt giới hạn.

### Tín hiệu autoscaling

- Queue depth hoặc backlog.
- Oldest message age.
- Consumer lag.
- Arrival/completion rate gap.
- CPU hoặc worker utilization.
- Processing duration và số worker bận.
- Deadline miss rate.

Đối với công việc đồng nhất, backlog trên mỗi consumer có thể là tín hiệu hữu ích. Với workload không đồng nhất, oldest age, work units hoặc processing duration có thể phản ánh nhu cầu tốt hơn.

### Các giới hạn cần cấu hình

- Minimum và maximum consumer count.
- Số partition và mức parallelism tối đa.
- Concurrency mỗi consumer.
- Target backlog/consumer hoặc target lag.
- Scale-out step và evaluation window.
- Cooldown/stabilization khi scale-in.
- Dependency quota và connection budget.
- Provisioning/startup/readiness delay.

Không đặt maximum consumer vượt khả năng database hoặc provider. Autoscaler cần biết giới hạn downstream và có thể giảm concurrency hoặc giữ backlog trong mức kiểm soát.

### Scale-in an toàn

Scale-in cần:

- Ngừng nhận message mới vào worker sắp loại bỏ.
- Drain hoặc hoàn tất công việc in-flight.
- Commit/ack theo đúng thứ tự.
- Không làm mất lease hoặc lock.
- Cho phép redelivery an toàn nếu worker bị dừng.
- Theo dõi rebalance và partition reassignment.

Nếu scale-in giết worker đang xử lý, broker có thể giao lại message. Consumer phải idempotent để tránh side effect trùng.

## 11. Alert theo backlog và thời gian hoàn tất

Alert cần phản ánh tác động tới người dùng hoặc deadline, không chỉ cảnh báo queue có nhiều message.

### Nhóm alert nên có

- Oldest message age vượt ngưỡng cảnh báo hoặc deadline.
- Backlog tăng liên tục trong nhiều cửa sổ đo.
- Arrival rate lớn hơn completion rate kéo dài.
- Estimated drain time vượt giới hạn.
- Consumer lag tăng hoặc không tiến triển.
- Completion rate giảm trong khi publish vẫn bình thường.
- Retry/DLQ rate tăng đột biến.
- Một partition có lag cao bất thường.
- Consumer count thấp hơn mức tối thiểu hoặc worker crash liên tục.
- Dependency saturation hoặc quota làm giảm consumer capacity.

### Kết hợp điều kiện

Queue depth đơn lẻ có thể tạo alert giả trong burst ngắn. Có thể kết hợp:

- Oldest age vượt ngưỡng trong một khoảng liên tục.
- Backlog growth rate dương và tăng.
- Completion rate thấp hơn arrival rate.
- SLO deadline miss hoặc burn rate tăng.

Ví dụ, một alert có thể kích hoạt khi oldest age vượt 60 giây trong 5 phút và completion rate thấp hơn arrival rate trong cùng khoảng. Các con số phải được xác định từ SLO và workload thực tế, không sao chép máy móc.

### Alert phải có hành động

Mỗi alert cần:

- Severity và owner.
- Queue/topic/consumer/partition bị ảnh hưởng.
- Metric và dashboard liên quan.
- Runbook và bước kiểm tra đầu tiên.
- Điều kiện escalation.
- Điều kiện resolve.

Không alert chỉ vì DLQ depth lớn nếu DLQ có thể chứa lịch sử đã xử lý và không có message mới. Theo dõi ingress rate, oldest age và trạng thái xử lý để alert có ý nghĩa.

## 12. Dashboard cho queue và worker

Dashboard cần cho người trực biết backlog có tăng không, tăng ở đâu, công việc chờ bao lâu và consumer có đủ năng lực không.

### Dashboard tổng quan

Nên hiển thị:

- Accepted arrival rate và successful completion rate.
- Backlog/queue depth theo queue.
- Oldest message age.
- Backlog growth rate.
- Estimated drain time.
- End-to-end completion latency p50/p95/p99.
- Deadline success rate.
- Retry và DLQ ingress rate.
- Consumer count, active/in-flight và processing duration.
- Dependency latency, error rate và saturation.

### Dashboard chi tiết

Cho phép drill-down theo:

- Queue/topic/subscription.
- Partition/shard.
- Consumer group và worker pool.
- Event type/priority class.
- Tenant hoặc nhóm tải được phép.
- Release version và region.

Không đặt message ID hoặc user ID làm metric dimension. Khi cần điều tra một message cụ thể, dùng log/trace explorer với ID có kiểm soát.

### Biểu đồ xu hướng

Hiển thị arrival và completion trên cùng trục thời gian giúp nhìn thấy lúc nào hệ thống bắt đầu mất cân bằng. Thêm backlog và oldest age giúp phân biệt burst ngắn với sự cố kéo dài.

Nên hiển thị deployment event, dependency incident và thay đổi autoscaling cùng thời gian để tìm tương quan. Tương quan không tự chứng minh nguyên nhân; cần xác minh bằng trace/log và thay đổi cụ thể.

## 13. Runbook khi backlog tăng hoặc message bị kẹt

Runbook cần đưa người trực từ tín hiệu tới hành động có kiểm soát.

### Bước 1: Xác định phạm vi

- Queue/topic/subscription nào bị ảnh hưởng?
- Toàn bộ hệ thống hay chỉ một partition/tenant/event type?
- Oldest age, backlog và growth rate đang thay đổi thế nào?
- Công việc có deadline nghiệp vụ nào đang bị đe dọa?

### Bước 2: So sánh arrival và completion

- Accepted arrival rate có tăng đột biến không?
- Successful completion rate có giảm không?
- Retry/redelivery có làm tăng tải không?
- Backlog có đang giảm hay tiếp tục tăng?
- Drain time ước tính có nằm trong giới hạn không?

### Bước 3: Kiểm tra consumer

- Consumer có đủ số lượng và đang hoạt động không?
- Có crash, rebalance, lock hoặc partition assignment bất thường không?
- Processing duration tăng ở bước nào?
- Worker có bị giới hạn CPU, memory, thread hoặc connection pool không?

### Bước 4: Kiểm tra dependency

- Database, API hoặc provider có chậm, lỗi hoặc rate limit không?
- Có connection exhaustion, lock contention hoặc quota exhaustion không?
- Release/config mới có làm tăng retry hoặc processing duration không?

### Bước 5: Chọn hành động

- Tăng consumer nếu downstream còn capacity và workload có thể song song.
- Giảm producer rate hoặc áp dụng backpressure nếu hệ thống quá tải.
- Tách hoặc ưu tiên queue critical nếu policy cho phép.
- Tạm dừng retry storm hoặc điều chỉnh backoff theo runbook.
- Cách ly poison message và điều tra DLQ.
- Khôi phục dependency hoặc rollback release nếu có bằng chứng liên quan.

### Bước 6: Xác minh phục hồi

- Completion rate vượt arrival rate đủ lâu để backlog giảm.
- Oldest message age giảm về ngưỡng.
- Estimated drain time phù hợp deadline.
- Retry/DLQ rate trở về baseline.
- Dependency không còn saturation.
- Công việc hoàn tất đúng nghiệp vụ và không tạo side effect trùng.

Không xóa queue, reset offset hoặc bỏ message để làm dashboard về 0 nếu chưa có phê duyệt và đánh giá tác động dữ liệu.

## 14. Kiểm thử năng lực và diễn tập backlog

Trước production, cần kiểm tra queue có thể hấp thụ burst, consumer có thể drain backlog và hệ thống phản ứng đúng khi dependency chậm.

### Kịch bản kiểm thử

- Tải ổn định với arrival rate dự kiến.
- Burst ngắn lớn hơn capacity bình thường.
- Tải duy trì cao để xác định sustainable throughput.
- Consumer bị giảm một phần hoặc dừng hoàn toàn.
- Dependency latency tăng hoặc rate limit.
- Một partition nóng hoặc message có chi phí xử lý cao.
- Retry storm hoặc poison message.
- Autoscaler scale-out và scale-in.
- Worker restart trong khi đang xử lý.
- Broker/Collector metric bị chậm hoặc mất.

### Tiêu chí chấp nhận

- Arrival/completion metrics chính xác và cùng semantics.
- Backlog không vượt giới hạn an toàn đã phê duyệt.
- Oldest message age và deadline success đáp ứng SLO.
- Consumer capacity đủ trong tải bình thường và failure scenario.
- Retry không khuếch đại sự cố ngoài kiểm soát.
- DLQ có alert, owner và quy trình xử lý.
- Autoscaling không vượt downstream quota.
- Scale-in không làm mất hoặc nhân đôi side effect.
- Backlog có thể drain trong thời gian mục tiêu sau burst.
- Runbook giúp người trực xác định bottleneck và hành động đúng.

### Thử nghiệm drain backlog

Tạo backlog có kích thước đã xác định trong môi trường thử nghiệm, sau đó đo:

- Thời gian tới khi oldest age giảm.
- Completion rate khi không có arrival mới.
- Net drain rate khi vẫn có arrival.
- Mức tiêu thụ tài nguyên và tải dependency.
- Tỷ lệ lỗi/retry trong quá trình drain.
- Thời điểm backlog trở về baseline.

Không dùng dữ liệu hoặc traffic production gây side effect nếu chưa được phê duyệt. Dùng synthetic message hoặc test tenant với cơ chế dọn dẹp rõ ràng.

## 15. Ví dụ: backlog tăng ở payment worker

Giả sử payment worker nhận trung bình 500 message/giây và hoàn tất 520 message/giây. Trong một đợt khuyến mại, arrival tăng lên 900 message/giây nhưng completion chỉ còn 700 message/giây. Backlog tăng khoảng 200 message/giây.

Sau 5 phút, backlog tăng thêm xấp xỉ 60.000 message. Oldest age vượt 90 giây, trong khi SLO yêu cầu 99% payment operation được hoàn tất trong 2 phút.

Nhóm trực kiểm tra:

1. Dashboard xác nhận arrival tăng, completion không theo kịp và oldest age tăng.
2. Phân tích theo partition cho thấy một partition nóng chiếm phần lớn backlog.
3. Trace của payment worker cho thấy thời gian gọi provider tăng và retry tăng.
4. Provider metric cho thấy quota gần chạm giới hạn; tăng consumer lúc này có thể làm lỗi nhiều hơn.
5. Nhóm giảm retry concurrency, áp dụng backoff có jitter và giới hạn producer rate cho công việc không critical.
6. Sau khi provider ổn định, nhóm tăng consumer dần trong giới hạn quota.
7. Completion rate vượt arrival rate, backlog bắt đầu giảm và oldest age trở về ngưỡng.
8. Nhóm đối soát payment operation, xác minh idempotency và cập nhật incident record.

Ví dụ minh họa cho thấy tăng consumer không phải lúc nào cũng là hành động đúng. Cần tìm điểm nghẽn và hiểu năng lực dependency trước khi tăng concurrency.

## 16. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận luồng bất đồng bộ có thể được theo dõi, dự báo và phục hồi khi tải tăng hoặc consumer/dependency suy giảm.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Queue inventory | Queue/topic, owner, producer, consumer và business function |
| SLI/SLO | Completion deadline, success rate và latency objective |
| Metric definitions | Queue depth, backlog, oldest age, arrival/completion semantics |
| Capacity test | Sustainable throughput, burst handling và drain time |
| Consumer design | Concurrency, partition, in-flight limit và dependency budget |
| Retry/DLQ policy | Retryable/terminal error, backoff, max attempts và replay |
| Backpressure policy | Producer rate limit, quota, priority và load shedding |
| Autoscaling policy | Signal, min/max, cooldown và downstream limits |
| Dashboard/alerts | Growth rate, age, lag, completion gap và actionable alert |
| Runbook | Điều tra backlog, kẹt message, dependency và phục hồi |
| Failure rehearsal | Consumer outage, dependency slowdown, retry storm và drain |
| Ownership | Owner queue, consumer, dependency và người phê duyệt thay đổi |

### Câu hỏi ORR

- SLI đo thời gian hoàn tất nghiệp vụ hay chỉ thời gian consumer xử lý?
- Queue depth và oldest message age có được định nghĩa đúng theo broker semantics không?
- Arrival rate và completion rate có cùng phạm vi và loại công việc không?
- Có thể ước lượng backlog growth và drain time không?
- Consumer capacity đã được thử với dependency thực tế chưa?
- Partition nóng, retry, redelivery và DLQ có được theo dõi không?
- Autoscaling có giới hạn theo quota và downstream capacity không?
- Backpressure bảo vệ hệ thống khi consumer không theo kịp không?
- Alert có owner, runbook và điều kiện resolve không?
- Người trực đã diễn tập xử lý backlog và xác minh kết quả nghiệp vụ chưa?

Nếu chỉ có dashboard queue depth mà không đo oldest age, completion rate hoặc deadline success, ORR chưa có đủ bằng chứng để đánh giá độ trễ nghiệp vụ của luồng bất đồng bộ.

## 17. Checklist trước khi bàn giao

Trước khi xác nhận theo dõi queue và consumer đã sẵn sàng:

- [ ] Queue/topic, producer, consumer, owner và loại công việc đã được lập danh mục.
- [ ] SLI/SLO phản ánh thời gian hoàn tất nghiệp vụ và deadline.
- [ ] Queue depth, backlog, in-flight, retry và DLQ có semantics rõ ràng.
- [ ] Oldest message age được đo và phân nhóm phù hợp.
- [ ] Arrival, accepted, retry và successful completion rate được phân biệt.
- [ ] Backlog growth rate và estimated drain time được hiển thị.
- [ ] Processing duration và queue wait time được đo riêng.
- [ ] Metric được phân tích theo queue, partition, consumer và priority.
- [ ] Consumer capacity và downstream dependency limit đã được kiểm chứng.
- [ ] Retry/backoff, idempotency, DLQ và replay policy đã được xác nhận.
- [ ] Backpressure, quota và load shedding có owner và ngưỡng.
- [ ] Autoscaling có min/max, cooldown, partition và dependency budget.
- [ ] Scale-in drain message an toàn và xử lý redelivery đúng.
- [ ] Dashboard và alert có link runbook, owner và điều kiện resolve.
- [ ] Đã thử burst, consumer outage, dependency slowdown và drain backlog.
- [ ] Bằng chứng, gap và người chịu trách nhiệm được ghi trong ORR.

## Kết luận

Queue depth cho biết lượng công việc đang chờ theo semantics của broker; oldest message age cho biết công việc cũ nhất đã chờ bao lâu; arrival và completion rate cho biết hệ thống đang tích lũy hay giải phóng backlog; processing duration và end-to-end latency cho thấy người dùng phải đợi bao lâu để nhận kết quả.

Khi các metric được đo cùng phạm vi, liên kết với SLI/SLO và phân tích theo queue, partition, consumer cùng dependency, đội vận hành có thể phát hiện sớm tình trạng mất cân bằng. Capacity test, retry policy, backpressure, autoscaling và runbook giúp xử lý backlog có kiểm soát. Bằng chứng quan trọng trong Operational Readiness Review là hệ thống có thể hấp thụ tải, hoàn tất công việc trong deadline và phục hồi backlog mà không làm mất hoặc nhân đôi tác dụng phụ nghiệp vụ.
