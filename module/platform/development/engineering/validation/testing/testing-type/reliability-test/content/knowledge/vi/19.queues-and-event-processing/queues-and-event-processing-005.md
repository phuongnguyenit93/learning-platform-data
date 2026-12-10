# Consumer lag, backlog và tốc độ tiêu thụ sau phục hồi

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt consumer lag, backlog, message age và thời gian xử lý end-to-end.
- Đo tốc độ message đến, tốc độ consumer hoàn tất và tốc độ backlog được rút sau sự cố.
- Ước lượng thời gian drain backlog khi tải mới vẫn tiếp tục đến.
- Nhận diện các giới hạn khiến tăng consumer không làm throughput tăng tương ứng.
- Thiết kế kịch bản phục hồi sau consumer outage, broker failover, rebalance hoặc quá tải.
- Kiểm tra retry, dead-letter, ordering, idempotency và tính đầy đủ của message sau replay.
- Xác định điều kiện phục hồi dựa trên độ trễ nghiệp vụ, watermark và SLI/SLO, thay vì chỉ nhìn queue depth.

## 1. Vì sao cần đo lag và backlog sau phục hồi

Trong hệ thống xử lý sự kiện, producer có thể tiếp tục ghi message trong khi consumer bị dừng, chậm hoặc mất kết nối. Khi consumer hoạt động trở lại, hệ thống cần xử lý lượng công việc đã tích tụ và đồng thời tiếp nhận message mới. Việc consumer process đã chạy hoặc broker báo healthy không có nghĩa luồng nghiệp vụ đã phục hồi.

Nếu consumer xử lý chậm hơn tốc độ message đến, backlog tiếp tục tăng. Nếu consumer xử lý nhanh hơn tốc độ đến, backlog có thể giảm, nhưng thời gian drain phụ thuộc vào khoảng cách giữa hai tốc độ. Trong thời gian backlog còn lớn, người dùng có thể nhìn thấy trạng thái cũ, báo cáo cập nhật trễ, notification đến muộn hoặc giao dịch chưa hoàn tất. Một queue có thể đang giảm depth nhưng message quan trọng nhất vẫn nằm quá lâu ở cuối hàng đợi.

Vì vậy, kiểm thử reliability cần trả lời:

1. Consumer lag/backlog bắt đầu từ đâu và tăng nhanh đến mức nào?
2. Sau khi phục hồi, consumer có đạt throughput cao hơn arrival rate không?
3. Bao lâu thì backlog và tuổi message trở lại ngưỡng bình thường?
4. Tăng số consumer có cải thiện tốc độ tiêu thụ hay bị giới hạn bởi partition, database hoặc dependency?
5. Replay có làm mất, lặp hoặc đảo thứ tự nghiệp vụ không?
6. Hệ thống có tiếp tục đáp ứng SLI/SLO trong khi drain backlog không?

Phải đo cả tiến độ kỹ thuật lẫn kết quả nghiệp vụ. Consumer lag bằng zero không chứng minh mọi side effect đã hoàn tất; queue depth thấp không chứng minh message cũ không bị kẹt hoặc chuyển sang dead-letter.

## 2. Phân biệt các khái niệm cần đo

Các hệ thống queue và streaming dùng thuật ngữ hơi khác nhau. Cần ghi rõ định nghĩa metric theo nền tảng đang sử dụng.

| Khái niệm | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| Queue depth / backlog | Số message đang chờ hoặc chưa hoàn tất theo semantics của queue | Cho biết khối lượng công việc tồn đọng, nhưng không nói trực tiếp message cũ nhất đã chờ bao lâu. |
| Consumer lag | Khoảng cách giữa vị trí message đã được tạo/ghi và vị trí consumer đã xử lý hoặc commit | Thường đo bằng offset/sequence; cách tính phụ thuộc broker và consumer group. |
| Message age | Tuổi của message chưa được xử lý, thường tính từ enqueue/publish tới hiện tại | Cho biết độ trễ của công việc cũ nhất hoặc phân bố tuổi message. |
| Processing latency | Thời gian từ lúc consumer nhận message tới lúc xử lý xong | Giúp phân biệt consumer chậm do xử lý từng message hay do chờ nhận. |
| End-to-end lag | Thời gian từ lúc sự kiện được tạo tới khi kết quả nghiệp vụ có thể quan sát | Phản ánh trải nghiệm downstream và có thể bao gồm nhiều queue/service. |
| In-flight | Message đã được giao cho consumer nhưng chưa hoàn tất acknowledgment/commit | Có thể chưa nằm trong visible queue depth nhưng vẫn là công việc chưa xong. |
| Retry backlog | Message chờ được thử lại sau lỗi hoặc backoff | Có thể làm tổng công việc tồn đọng tăng dù primary queue giảm. |
| Dead-letter queue (DLQ) | Message bị chuyển sang luồng cách ly sau khi hết retry hoặc theo policy | Không được tính là đã xử lý thành công; cần phân loại và có quy trình replay/điều tra. |

Với broker dựa trên offset, lag thường được tính từ log end offset trừ committed offset theo partition. Đây là khoảng cách vị trí, không nhất thiết bằng chính xác số message chưa xử lý nếu có compacted record, transaction hoặc semantics đặc thù. Với queue kiểu competing consumers, depth có thể không bao gồm message đang invisible/in-flight. Cần hiểu metric của broker trước khi đưa ra kết luận.

### 2.1 Lag không đồng nghĩa với backlog count

Một consumer group có thể có lag lớn theo offset nhưng tốc độ message đến thấp, hoặc lag count nhỏ nhưng message cũ có age rất cao do một partition bị kẹt. Một queue có depth lớn nhưng message mới và xử lý nhanh có thể ít ảnh hưởng hơn queue nhỏ có một message thanh toán bị treo nhiều giờ.

Hãy theo dõi đồng thời:

- Số message/offset còn chờ.
- Tuổi message cũ nhất và phân vị tuổi nếu có.
- Tốc độ arrival và completion.
- In-flight, retry và DLQ.
- End-to-end business latency.

## 3. Mô hình tốc độ đến và tốc độ tiêu thụ

Đặt:

- \(\lambda\): tốc độ message đến, tính bằng message/giây.
- \(\mu\): tốc độ message được xử lý hoàn tất, tính bằng message/giây.
- \(B(t)\): backlog tại thời điểm \(t\).

Trong một khoảng ngắn với tốc độ gần ổn định:

\[
\frac{dB}{dt} \approx \lambda - \mu
\]

Nếu \(\lambda > \mu\), backlog tăng. Nếu \(\lambda < \mu\), backlog có thể giảm. Nếu hai tốc độ xấp xỉ nhau, hệ thống không có nhiều capacity dư để xử lý backlog cũ hoặc burst mới.

Khi consumer đã phục hồi và có throughput \(\mu\) lớn hơn arrival rate \(\lambda\), tốc độ drain ròng là:

\[
r_{drain} = \mu - \lambda
\]

Nếu backlog ban đầu là \(B_0\), giả sử hai tốc độ giữ ổn định và không có retry/partition bottleneck mới, thời gian drain gần đúng:

\[
T_{drain} \approx \frac{B_0}{\mu - \lambda}
\]

Điều kiện quan trọng là \(\mu > \lambda\). Nếu consumer chỉ xử lý đúng bằng tốc độ message mới đến, backlog cũ không giảm. Nếu \(\mu < \lambda\), backlog tiếp tục tăng dù consumer đã chạy.

### 3.1 Ví dụ tính thời gian drain

Giả sử sau một outage:

- Backlog ban đầu: 720.000 message.
- Arrival rate mới: 400 message/giây.
- Consumer cluster xử lý hoàn tất: 1.000 message/giây.

Tốc độ drain ròng:

\[
1.000 - 400 = 600\text{ message/giây}
\]

Thời gian drain lý thuyết:

\[
720.000 / 600 = 1.200\text{ giây} = 20\text{ phút}
\]

Nếu chỉ chia backlog cho throughput consumer (720.000 / 1.000 = 12 phút), ta bỏ qua 400 message/giây mới tiếp tục đến. Kết quả 12 phút sẽ đánh giá quá lạc quan.

Phép tính 20 phút chỉ là ước lượng. Throughput thực tế có thể thay đổi theo payload, key distribution, batch size, dependency latency, rebalance, retry và giới hạn partition. Hãy đo drain rate thực tế trong bài test và so sánh với mô hình.

### 3.2 Tải biến thiên theo thời gian

Trong thực tế, arrival và completion rate không cố định. Backlog tại cuối một khoảng có thể ước lượng bằng:

\[
B(t_1) \approx B(t_0) + \int_{t_0}^{t_1}(\lambda(t)-\mu(t))dt
\]

Khi có nhiều loại message, cần tính riêng theo queue, topic, partition hoặc class of service. Một nhóm message có thể drain nhanh trong khi nhóm khác bị kẹt vì poison message hoặc dependency riêng.

## 4. Consumer throughput và giới hạn capacity

Tăng số consumer không luôn làm throughput tăng tuyến tính. Năng lực tiêu thụ phụ thuộc nhiều giới hạn cùng lúc:

- Số partition hoặc shard có thể xử lý song song.
- Consumer concurrency và số worker thread.
- Thời gian xử lý mỗi message và payload size.
- Database connection pool, lock contention và query latency.
- Dependency rate limit, API quota và timeout.
- Network throughput, broker fetch size và batch configuration.
- CPU, memory, garbage collection và disk I/O.
- Ordering requirement theo key hoặc partition.

Nếu topic chỉ có 8 partition, tăng consumer group lên 32 instance có thể không tạo thêm 24 luồng xử lý hữu ích cho partition đó. Nếu mỗi message cần một transaction database chậm, thêm consumer có thể làm database contention tăng và throughput tổng giảm.

### 4.1 Ước lượng throughput từ service time

Nếu một worker xử lý trung bình một message trong \(s\) giây, throughput lý thuyết của một worker tuần tự gần bằng:

\[
\mu_{worker} \approx \frac{1}{s}
\]

Với \(c\) worker độc lập:

\[
\mu_{cluster} \lesssim c \times \mu_{worker}
\]

Đây là giới hạn gần đúng khi worker không tranh chấp tài nguyên và có đủ partition. Nếu service time là 50 ms, một worker tuần tự có throughput lý thuyết khoảng 20 message/giây. Mười worker có thể đạt tối đa gần 200 message/giây trong điều kiện lý tưởng. Thực tế cần đo vì mỗi worker có thể chia sẻ database, network và broker.

### 4.2 Batch size và hiệu quả

Batch lớn có thể giảm overhead fetch/commit và tăng throughput, nhưng cũng có trade-off:

- Thời gian xử lý một batch dài hơn.
- Memory và số message in-flight tăng.
- Một lỗi trong batch có thể làm retry nhiều message.
- Latency của message đầu batch có thể tăng.
- Rebalance/shutdown có thể phải chờ batch hoàn tất hoặc xử lý lại.

Chọn batch size dựa trên throughput, p99 processing latency, memory, retry behavior và semantics commit. Không tối ưu throughput bằng cách làm vượt giới hạn thời gian xử lý nghiệp vụ.

### 4.3 Partition skew và hot key

Trong hệ thống có ordering theo key, một key nóng có thể tập trung vào một partition. Các partition khác đã drain nhưng một partition vẫn lag lớn. Tổng throughput cluster có thể trông tốt trong khi một nhóm business entity bị chậm.

Theo dõi lag, arrival và completion theo partition/key class. Khi thay đổi partition count hoặc partition key, cần đánh giá lại ordering, data migration và consumer assignment; không chỉ xem đó là thao tác tăng capacity.

## 5. Phân biệt backlog drain với end-to-end recovery

Consumer có thể đã đọc hết message từ broker nhưng downstream chưa hoàn tất công việc. Ví dụ, consumer commit offset sau khi ghi event vào một queue thứ hai; queue downstream vẫn còn backlog. Hoặc message đã được ack nhưng transaction đang ở trạng thái pending tại một service khác.

Để xác định phục hồi nghiệp vụ, cần theo dõi toàn bộ đường đi:

```text
Producer
   |
   v
Broker / Queue A
   |
   v
Consumer A -- commit/ack
   |
   v
Database / Outbox
   |
   v
Broker / Queue B
   |
   v
Consumer B
   |
   v
Business state visible
```

Một message chỉ được xem là hoàn tất theo contract khi side effect cần thiết đã bền vững và có thể quan sát. Nếu pipeline nhiều tầng, mỗi tầng cần watermark/correlation ID để đo end-to-end lag.

Điều kiện phục hồi có thể bao gồm:

- Consumer lag trở lại ngưỡng vận hành.
- Oldest message age dưới giới hạn nghiệp vụ.
- Retry backlog và DLQ được xử lý hoặc có disposition rõ.
- Business transaction được xác nhận trong ledger.
- Downstream queue và workflow đã hội tụ.
- Error rate, p95/p99 và SLI trở lại mục tiêu trong stability window.

Không dùng `queue depth = 0` làm điều kiện duy nhất. Queue có thể rỗng vì message bị chuyển DLQ, bị xóa, consumer commit offset sai hoặc producer đã ngừng gửi.

## 6. Kịch bản backlog hình thành trong outage

Một bài test cần tạo điều kiện đủ đại diện để quan sát cả lúc backlog tăng và lúc hệ thống phục hồi.

### 6.1 Consumer outage hoàn toàn

Producer tiếp tục gửi message trong khi consumer group dừng. Đo:

- Arrival rate và backlog growth.
- Retention headroom và thời điểm có nguy cơ hết retention.
- Queue storage, broker disk và quota.
- Message age theo thời gian.
- Hành vi producer khi broker gần đầy hoặc quota bị chạm.

Khi consumer trở lại, đo thời gian rebalance, thời điểm bắt đầu xử lý thực tế, throughput ramp-up và thời gian drain.

### 6.2 Consumer suy giảm một phần

Không nhất thiết phải dừng toàn bộ consumer. Có thể giảm concurrency, giới hạn CPU hoặc thêm latency cho dependency để kiểm tra backlog tăng chậm. Kịch bản này hữu ích vì production thường gặp suy giảm một phần trước khi outage hoàn toàn.

Đo xem alert có phát hiện lag/age tăng đủ sớm không, autoscaling có phản ứng đúng không và việc tăng consumer có gây quá tải dependency hay không.

### 6.3 Broker failover hoặc rebalance

Broker restart, leader change hoặc consumer membership change có thể làm consumer tạm dừng và xử lý lại message. Kiểm tra:

- Thời gian phát hiện và hoàn tất rebalance.
- Partition assignment và consumer ownership.
- Offset/ack commit behavior.
- Message redelivery và duplicate side effect.
- Lag theo partition trước, trong và sau rebalance.
- Tác động của nhiều rebalance liên tiếp.

### 6.4 Poison message và retry loop

Một message không thể xử lý có thể được retry liên tục, làm chậm partition hoặc chiếm worker. Cần xác định retry policy, backoff, maximum attempts, DLQ routing và quy trình replay sau khi sửa lỗi.

Không coi việc chuyển message sang DLQ là xử lý thành công. DLQ là trạng thái cách ly cần owner, phân loại và quyết định replay, sửa dữ liệu hoặc bỏ theo policy đã phê duyệt.

## 7. Tính toán và xác minh thời gian drain

### 7.1 Đo các tốc độ đúng boundary

Arrival rate nên đo ở broker/queue theo số message được nhận bền vững, không chỉ số request producer cố gửi. Completion rate nên đo tại ranh giới nghiệp vụ đã định, không chỉ số message consumer fetch hoặc số lần handler bắt đầu.

Ví dụ, nếu consumer đọc 1.500 message/giây nhưng chỉ commit thành công 900 message/giây, throughput hoàn tất gần với 900, không phải 1.500. Nếu commit offset trước khi side effect bền vững, metric tiêu thụ có thể đẹp nhưng dữ liệu bị mất.

Đo theo cùng cửa sổ thời gian và cùng đơn vị. Nếu có nhiều partition, tính tổng và phân bố; không để một partition lag cao bị che bởi trung bình.

### 7.2 Đo drain rate từ dữ liệu thực tế

Có thể ước lượng tốc độ drain ròng bằng độ dốc backlog:

\[
r_{drain,observed} \approx -\frac{B(t_2)-B(t_1)}{t_2-t_1}
\]

Khi backlog giảm, giá trị này dương. Công thức này phản ánh thay đổi backlog ròng, tức đã bao gồm message mới đến trong khoảng đo. Cần dùng metric backlog nhất quán và tránh khoảng có retention cleanup hoặc DLQ transfer làm depth giảm giả tạo.

So sánh drain rate quan sát với \(\mu-\lambda\). Chênh lệch lớn có thể do throughput dao động, retry, rebalance, partition skew hoặc metric boundary khác nhau.

### 7.3 Dự báo thời gian drain liên tục

Nếu arrival rate thay đổi theo giờ, có thể dự báo theo từng khoảng:

1. Ước lượng arrival rate tương lai theo workload forecast.
2. Đo completion capacity ở mức consumer và dependency an toàn.
3. Tính drain rate ròng cho từng khoảng.
4. Cộng lượng backlog được rút qua các khoảng.
5. Kiểm tra retention, message expiry và SLO trong suốt quá trình.

Nếu có thời điểm \(\mu(t) \leq \lambda(t)\), backlog không giảm trong khoảng đó. Kế hoạch phục hồi cần capacity dư ở các khoảng tiếp theo hoặc giảm tải đầu vào có kiểm soát.

## 8. Tăng consumer có kiểm soát sau outage

Sau outage, cách tăng consumer có thể ảnh hưởng tới cả thời gian phục hồi và độ ổn định của dependency.

### 8.1 Tăng theo từng nấc

Thay vì khởi động toàn bộ consumer cùng lúc, có thể tăng theo từng nấc và quan sát:

- Throughput hoàn tất tăng bao nhiêu.
- Lag và message age giảm ra sao.
- Database QPS, lock wait và connection pool có vượt guardrail không.
- Dependency latency và error rate có tăng không.
- CPU, memory, GC và network có headroom không.
- Duplicate/retry/DLQ có thay đổi không.

Nếu throughput không tăng khi thêm consumer, cần tìm bottleneck trước khi scale tiếp. Tăng concurrency vô hạn có thể làm database hoặc dependency bão hòa, khiến completion rate giảm.

### 8.2 Autoscaling theo lag và age

Autoscaling có thể dùng lag, queue depth, oldest age hoặc processing utilization. Tuy nhiên, một metric đơn lẻ dễ gây phản ứng sai:

- Lag tăng do producer burst ngắn có thể khiến scale-out quá nhanh.
- Queue depth thấp nhưng message age cao có thể không kích hoạt scale.
- Scale-out có thể vượt partition count.
- Consumer mới tạo connection burst hoặc cache cold start.
- Scale-in quá sớm khi backlog chưa ổn định có thể làm lag tăng trở lại.

Kết hợp metric backlog/age với throughput, resource pressure, partition assignment và dependency capacity. Có cooldown, stabilization window và giới hạn scale để tránh dao động.

### 8.3 Ưu tiên theo loại message

Trong một số hệ thống, có thể tách queue hoặc class of service để message quan trọng không bị chặn bởi công việc ít ưu tiên. Ví dụ, event cập nhật trạng thái thanh toán có thể có SLA khác event analytics.

Ưu tiên cần được thiết kế trước, có capacity isolation và fairness. Nếu chỉ tăng priority cho một nhóm mà không giới hạn, nhóm còn lại có thể starvation. Không thay đổi thứ tự xử lý trong cùng aggregate nếu business invariant yêu cầu ordering.

## 9. Giữ tính đúng đắn khi replay backlog

### 9.1 At-least-once và duplicate

Sau crash hoặc rebalance, message có thể được giao lại nếu consumer đã xử lý nhưng chưa ack/commit offset. Điều này là bình thường trong semantics at-least-once. Handler cần idempotent hoặc có deduplication bền vững.

Đối chiếu:

- Message ID và event ID.
- Transaction ID và idempotency key.
- Consumer offset/ack state.
- Database commit và outbox event.
- Side effect ở downstream/provider.

Không chỉ đếm số lần handler được gọi. Một handler có thể được gọi hai lần nhưng chỉ tạo một kết quả nghiệp vụ nếu idempotency đúng; ngược lại, handler gọi một lần vẫn có thể tạo nhiều side effect nếu code không kiểm soát.

### 9.2 Ordering và partition

Nếu ordering chỉ được bảo đảm trong một partition hoặc theo key, replay và scale consumer phải giữ đúng boundary đó. Gộp nhiều partition vào một worker hoặc thay partition key có thể thay đổi thứ tự quan sát.

Test cần tạo chuỗi event có sequence tăng đơn điệu cho cùng business key, sau đó gây rebalance/restart và xác minh consumer không áp dụng event mới trước event cũ nếu contract yêu cầu ordering.

### 9.3 Retry và dead-letter

Retry cần có giới hạn và backoff. Một message lỗi vĩnh viễn không nên giữ partition hoặc worker vô hạn. Khi đưa vào DLQ, lưu đủ metadata để điều tra và replay có kiểm soát:

- Original message ID và partition/offset.
- Error class và attempt count.
- Thời điểm đầu tiên và lần thử cuối.
- Schema/version và correlation ID.
- Quyết định xử lý, owner và replay batch ID.

Replay DLQ phải tránh side effect trùng. Có thể cần sửa payload, code hoặc dependency trước khi replay. Ghi rõ message nào được replay, message nào được loại bỏ theo policy và ai phê duyệt.

## 10. Observability cho backlog recovery

### 10.1 Metric cơ bản

| Metric | Mục đích | Cách đọc |
| --- | --- | --- |
| Publish/arrival rate | Đo lượng message đến | Theo topic/queue/partition và producer. |
| Successful completion rate | Đo message hoàn tất nghiệp vụ | Đếm sau commit/ack boundary đã định. |
| Consumer lag | Đo khoảng cách offset/sequence | Theo consumer group và partition. |
| Queue depth | Đo số message còn chờ | Phân biệt visible và in-flight nếu broker hỗ trợ. |
| Oldest message age | Đo tuổi công việc cũ nhất | Cảnh báo message quan trọng bị kẹt. |
| Processing latency | Đo thời gian xử lý từng message | Dùng histogram/percentile, không chỉ average. |
| Retry rate/attempts | Đo công việc được thử lại | Phát hiện retry storm hoặc poison message. |
| DLQ count/age | Đo message bị cách ly | Không tính DLQ như completed work. |
| Rebalance duration/count | Đo gián đoạn do membership change | Phát hiện churn consumer group. |
| Dependency pressure | Đo DB/API/lock/pool latency | Bảo đảm scale-out không làm quá tải downstream. |

### 10.2 Dashboard recovery

Dashboard nên thể hiện cùng trục thời gian:

- Arrival rate và completion rate.
- Backlog/lag và oldest age.
- Consumer count, active partition và rebalance.
- Retry/DLQ/in-flight.
- Database/dependency QPS, latency và error.
- CPU/memory/network của consumer và broker.
- Business completion và end-to-end lag.

Một biểu đồ backlog giảm nhưng completion rate thấp có thể là producer đã dừng hoặc message bị chuyển sang DLQ. Đặt các metric cạnh nhau giúp tránh kết luận sai.

### 10.3 Alert theo mục tiêu nghiệp vụ

Alert chỉ khi lag lớn hơn một con số cố định có thể không phù hợp cho mọi queue. Queue analytics có thể chấp nhận trễ vài phút; queue payment hoặc inventory có thể cần ngưỡng age ngắn hơn.

Thiết kế alert theo:

- Message age so với freshness/processing SLO.
- Lag growth rate và thời gian dự kiến tới retention limit.
- Completion rate thấp hơn arrival rate kéo dài.
- Backlog không giảm sau khi consumer đã phục hồi.
- DLQ tăng hoặc có message quan trọng quá tuổi.
- Consumer rebalance liên tục hoặc partition không có owner.
- Dependency pressure chạm ngưỡng khi scale-out.

Alert cần có runbook và owner. Tránh cảnh báo theo depth đơn lẻ nếu không có ngữ cảnh về loại message và tốc độ xử lý.

## 11. Thiết kế reliability test cho backlog recovery

### 11.1 Chuẩn bị workload và baseline

Ghi nhận:

- Arrival rate theo thời gian và theo partition.
- Message size, key distribution và operation mix.
- Consumer count, concurrency, batch size và dependency capacity.
- Processing latency và completion boundary.
- Retention, TTL, retry policy và DLQ behavior.
- Business SLO, freshness objective và recovery deadline.
- Transaction ledger/message ID để đối chiếu correctness.

Đảm bảo load generator không bị giới hạn trước hệ thống đích. Nếu generator phát không đúng arrival schedule, bài test không đo đúng backlog growth.

### 11.2 Ma trận kịch bản

| Kịch bản | Mục đích | Bằng chứng cần có |
| --- | --- | --- |
| Dừng toàn bộ consumer | Đo tốc độ backlog tăng và retention headroom | Arrival rate, depth, age, broker storage. |
| Giảm một phần consumer | Đo khả năng chịu suy giảm và phát hiện lag | Completion rate, lag slope, alert time. |
| Restart/rebalance consumer | Kiểm tra offset, redelivery và thời gian phục hồi | Rebalance duration, duplicate, commit position. |
| Dependency chậm | Kiểm tra consumer throughput khi downstream bottleneck | Processing latency, pool wait, DB/API pressure. |
| Poison message | Kiểm tra retry, partition blocking và DLQ | Attempt count, DLQ metadata, progress của message kế tiếp. |
| Tăng consumer sau outage | Đo hiệu quả scale-out và giới hạn capacity | Throughput theo replica, partition utilization, dependency pressure. |
| Producer tiếp tục peak trong recovery | Xác minh drain khi arrival rate cao | Net drain rate và dự báo thời gian hoàn tất. |
| Replay DLQ | Kiểm tra correctness và duplicate side effect | Replay ledger, idempotency result, business reconciliation. |
| Nhiều queue downstream | Đo end-to-end convergence | Watermark/age ở từng tầng và business completion. |

### 11.3 Trình tự thử nghiệm

1. Chạy baseline với workload đại diện và ghi arrival/completion rate.
2. Tạo outage hoặc giảm consumer capacity trong phạm vi được phép.
3. Duy trì producer theo arrival profile đã định; theo dõi backlog và age.
4. Khôi phục consumer theo từng nấc hoặc theo runbook.
5. Đo thời gian rebalance, throughput ramp-up và drain rate.
6. Theo dõi dependency pressure khi tăng concurrency.
7. Kiểm tra retry, DLQ, duplicate và ordering.
8. Đối chiếu message ledger với kết quả nghiệp vụ.
9. Xác định thời điểm backlog, age và end-to-end SLI trở lại ngưỡng.
10. Tiếp tục quan sát stability window để chắc chắn lag không tăng trở lại.

## 12. Guardrail và điều kiện dừng

Backlog recovery test có thể tạo tải lớn lên broker, database và dependency. Đặt guardrail trước khi chạy:

- Maximum backlog, disk usage và retention headroom.
- Maximum consumer concurrency và connection count.
- Database CPU, lock wait, query latency và connection pool wait.
- Dependency error rate và rate limit.
- Maximum message age theo criticality.
- Duplicate/missing business operation threshold (thường phải bằng zero cho invariant quan trọng).
- DLQ growth và poison-message threshold.
- Phạm vi partition, tenant, region và thời lượng fault.

Dừng tăng tải hoặc scale-out khi dependency chạm ngưỡng an toàn, retention sắp hết, dữ liệu sai hoặc phạm vi fault vượt kế hoạch. Dừng thử nghiệm không đồng nghĩa bỏ message; phải gỡ fault, khôi phục consumer và xử lý backlog theo runbook.

## 13. Ví dụ: phục hồi queue xử lý đơn hàng

Giả sử queue `order-events` nhận trung bình 500 message/giây. Consumer group dừng trong 15 phút trong khi producer vẫn hoạt động ổn định.

Backlog tăng gần đúng:

\[
500 \times 15 \times 60 = 450.000\text{ message}
\]

Khi consumer trở lại, cluster đạt completion rate 1.400 message/giây trong điều kiện downstream chịu được. Producer tiếp tục 500 message/giây, nên drain rate ròng là:

\[
1.400 - 500 = 900\text{ message/giây}
\]

Thời gian drain lý thuyết:

\[
450.000 / 900 = 500\text{ giây} \approx 8\text{ phút }20\text{ giây}
\]

Trong thực tế, team cần đo riêng partition lag vì một partition có thể chứa key nóng. Cũng cần kiểm tra payment, inventory và notification downstream; consumer group `order-events` có thể đã commit hết offset trong khi queue `payment-events` vẫn còn backlog.

Một kế hoạch phục hồi hợp lý:

1. Khởi động consumer với concurrency ban đầu đã kiểm chứng.
2. Xác nhận partition assignment ổn định và không rebalance liên tục.
3. Tăng concurrency theo nấc trong giới hạn database/dependency.
4. Theo dõi completion rate, oldest age và queue downstream.
5. Kiểm tra duplicate bằng event ID/idempotency key.
6. Xác minh trạng thái đơn hàng và side effect thanh toán.
7. Chỉ kết luận phục hồi khi end-to-end order status age đạt SLO và backlog ổn định.

## 14. Đánh giá SLI/SLO sau phục hồi

Một dịch vụ event-driven có thể cần nhiều SLI:

- **Processing availability:** tỷ lệ message hợp lệ được xử lý hoàn tất.
- **Processing latency:** thời gian từ publish tới business completion.
- **Freshness:** tuổi dữ liệu/event khi consumer cập nhật trạng thái downstream.
- **Correctness:** tỷ lệ giao dịch không bị mất, lặp hoặc sai thứ tự theo contract.
- **Recovery:** thời gian từ khi consumer/broker phục hồi tới khi backlog và business lag về ngưỡng.

SLO có thể đặt theo loại event. Không phải event analytics nào cũng có yêu cầu freshness giống event thanh toán. Nếu có nhiều class of service, báo cáo theo từng lớp và tránh để trung bình che khuất nhóm quan trọng.

### 14.1 Recovery complete cần stability window

Một thời điểm backlog chạm zero có thể chỉ là khoảnh khắc trước khi producer burst tiếp theo đến hoặc consumer lại rebalance. Định nghĩa stability window, ví dụ một khoảng đủ bao phủ workload bình thường và ít nhất một chu kỳ job liên quan. Trong cửa sổ đó:

- Arrival và completion rate cân bằng ở trạng thái bình thường.
- Lag/age không tăng theo xu hướng kéo dài.
- Retry/DLQ không tăng bất thường.
- Downstream business state đã hội tụ.
- Error rate và latency nằm trong SLO.

Độ dài stability window cần theo workload và lịch nghiệp vụ; không dùng một giá trị chung cho mọi queue.

## 15. Những lỗi thường gặp khi đánh giá backlog recovery

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ chia backlog cho consumer throughput | Bỏ qua message mới tiếp tục đến, dự báo drain quá ngắn. | Dùng tốc độ ròng \(\mu-\lambda\). |
| Chỉ nhìn queue depth | Bỏ sót message cũ, in-flight, retry hoặc DLQ. | Theo dõi age, lag, in-flight, retry và DLQ. |
| Tăng consumer không giới hạn | Database/dependency quá tải, throughput giảm. | Scale theo nấc và guardrail downstream. |
| Bỏ qua partition skew | Tổng lag giảm nhưng một key/partition vẫn kẹt. | Theo dõi từng partition và hot key. |
| Coi offset commit là business completion | Side effect có thể chưa hoàn tất hoặc bị mất. | Xác định completion boundary và đối chiếu business ledger. |
| Coi DLQ là đã xử lý | Message quan trọng bị bỏ khỏi luồng chính mà không có disposition. | Quản lý DLQ như backlog riêng, có owner và replay policy. |
| Replay không idempotent | Duplicate payment/order/event. | Dùng event ID, idempotency key và reconciliation. |
| Chỉ test khi producer dừng | Không phản ánh điều kiện production vẫn có traffic mới. | Giữ arrival rate đại diện trong recovery test. |
| Kết thúc test khi lag bằng zero | Downstream queue hoặc business state vẫn chưa hội tụ. | Dùng end-to-end SLI và stability window. |
| Không kiểm tra retention | Message có thể hết retention trước khi drain xong. | Tính retention headroom và điều kiện dừng. |

## 16. Checklist trước khi chấp nhận kết quả

- [ ] Định nghĩa queue depth, consumer lag, message age và completion boundary rõ.
- [ ] Arrival rate và successful completion rate được đo cùng đơn vị/cửa sổ.
- [ ] Ước lượng drain dùng tốc độ ròng sau khi trừ message mới đến.
- [ ] Throughput được đo theo partition/queue và có xét hot key.
- [ ] Consumer scaling không vượt partition hoặc capacity downstream.
- [ ] Retry, in-flight, DLQ và redelivery được theo dõi riêng.
- [ ] Replay có idempotency và ordering phù hợp với business contract.
- [ ] Producer tiếp tục gửi tải đại diện trong thời gian phục hồi.
- [ ] Có guardrail cho broker storage, retention, database và dependency.
- [ ] Transaction/event ledger được đối chiếu để phát hiện missing/duplicate.
- [ ] Downstream queue và business state đã hội tụ.
- [ ] Lag, oldest age, SLI/SLO ổn định trong stability window.
- [ ] Báo cáo ghi thời gian drain thực tế, giả định và giới hạn của phép đo.

## Kết luận

Consumer lag và backlog cho biết công việc còn chờ, nhưng tốc độ phục hồi phụ thuộc vào chênh lệch giữa tốc độ xử lý hoàn tất và tốc độ message mới đến. Hãy đo lag, depth, oldest age, retry, DLQ và end-to-end business latency; kiểm tra partition skew và capacity của dependency trước khi tăng consumer. Một bài test đạt yêu cầu phải chứng minh backlog được drain trong mục tiêu, replay không làm mất hoặc lặp nghiệp vụ, downstream đã hội tụ và SLI/SLO ổn định sau phục hồi.
