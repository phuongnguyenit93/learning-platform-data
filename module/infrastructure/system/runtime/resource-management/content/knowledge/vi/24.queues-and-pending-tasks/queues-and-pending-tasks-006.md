# Message broker prefetch và số message đang được xử lý

Message broker giúp tách producer khỏi consumer và hấp thụ dao động tải bằng queue. Tuy nhiên, broker chỉ bảo vệ được một phần tài nguyên. Khi consumer nhận message nhanh hơn khả năng xử lý, message có thể tích lũy trong client buffer, executor queue hoặc danh sách delivery chưa được acknowledge. Những message này giữ heap, buffer, thread, connection và có thể giữ cả database transaction hoặc network resource.

**Prefetch** giới hạn số delivery mà broker được phép gửi trước khi consumer xác nhận các delivery trước đó. Nó tạo một giới hạn cho message đang in-flight, nhưng không đồng nghĩa với số worker thực sự đang xử lý. Nếu prefetch lớn hơn concurrency và queue capacity, nhiều message sẽ nằm chờ trong bộ nhớ của consumer. Nếu prefetch quá nhỏ, worker có thể thiếu việc trong khi broker vẫn còn message.

Thiết kế consumer cần phối hợp ít nhất bốn giới hạn:

- Số message broker được giao nhưng chưa acknowledge.
- Số worker xử lý đồng thời.
- Số task được phép chờ trong queue nội bộ.
- Tổng byte payload và object graph mà consumer đang giữ.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học tập trung vào vòng đời delivery, prefetch/QoS, unacked message, worker concurrency, bounded queue, acknowledge/requeue, backpressure, memory budget, shutdown và metrics. RabbitMQ được dùng làm ví dụ chính; Kafka và SQS có cơ chế điều tiết khác cần phân biệt.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt message ready, delivered/unacked, queued locally và actively processing.
- Giải thích prefetch và QoS trong RabbitMQ.
- Phân biệt giới hạn per-consumer với channel-level prefetch.
- Chọn prefetch dựa trên worker concurrency, queue capacity và thời gian xử lý.
- Ước lượng số message in-flight và memory budget.
- Acknowledge sau khi công việc hoàn tất bền vững.
- Xử lý nack, requeue, dead-letter queue và poison message.
- Tránh acknowledge out-of-order sai khi xử lý song song.
- Áp dụng backpressure và giới hạn tải cho nhiều consumer.
- Phân biệt RabbitMQ prefetch với Kafka poll/fetch và SQS visibility timeout.
- Dừng consumer và drain các task đang xử lý an toàn.
- Theo dõi ready/unacked, worker queue, ack rate, redelivery và memory.

## 1. Vòng đời message trong consumer

Một message thường đi qua nhiều trạng thái từ lúc producer publish tới lúc consumer xác nhận:

~~~mermaid
flowchart TD
    A["Producer publish"] --> B["Broker queue: ready"]
    B --> C["Broker deliver tới consumer"]
    C --> D["Client nhận message: unacked"]
    D --> E["Local worker queue"]
    E --> F["Worker xử lý"]
    F --> G{"Kết quả"}
    G -->|Thành công bền vững| H["ACK"]
    G -->|Lỗi có thể retry| I["NACK / retry policy"]
    G -->|Lỗi không thể xử lý| J["Dead-letter"]
    H --> K["Broker loại delivery khỏi unacked"]
    I --> B
    J --> L["DLQ / quarantine"]
~~~

Ba khái niệm cần tách biệt:

- **Ready:** message còn nằm trong broker và chưa được giao cho consumer.
- **Unacked/in-flight:** broker đã giao message nhưng chưa nhận acknowledgement hợp lệ.
- **Actively processing:** worker của ứng dụng đang thực thi logic cho message.

Một message có thể đã unacked nhưng vẫn đang nằm trong queue nội bộ, chưa bắt đầu xử lý. Ngược lại, nếu ứng dụng acknowledge quá sớm, message không còn nằm trong unacked dù worker vẫn đang xử lý nó.

### 1.1. Vì sao unacked quan trọng với tài nguyên?

Message unacked có thể giữ:

- Payload byte[] hoặc buffer được client library cấp phát.
- Object đã deserialize và object graph liên quan.
- Delivery metadata, headers, correlation ID và tracing context.
- Task/Runnable trong executor queue.
- Reference tới connection/channel hoặc callback.
- Transaction, file, response body hoặc dependency resource mà worker đang sử dụng.

Nếu consumer nhận quá nhiều message cùng lúc, heap tăng và queue latency kéo dài. Nếu acknowledge trước khi xử lý xong, broker tưởng message đã hoàn tất và không thể dùng unacked count để giới hạn công việc thực tế nữa.

## 2. Prefetch và QoS trong RabbitMQ

Trong RabbitMQ, consumer acknowledgement và prefetch phối hợp để giới hạn số delivery chưa được acknowledge. Với manual acknowledgement, broker không gửi vượt giới hạn prefetch tương ứng cho consumer/channel cho tới khi các delivery trước đó được acknowledge hoặc được giải phóng khỏi trạng thái unacked.

### 2.1. Prefetch count

Prefetch count là số delivery tối đa được phép outstanding theo phạm vi QoS. Ví dụ:

~~~java
channel.basicQos(20);
~~~

Với RabbitMQ Java client, overload basicQos(int) đặt prefetch per consumer (global=false). Khi một consumer có 20 message chưa ack, broker tạm ngừng giao thêm cho consumer đó. Khi consumer ack một message, một slot được mở để broker có thể gửi delivery tiếp theo.

Trong RabbitMQ, prefetch count bằng 0 có nghĩa không giới hạn. Không dùng 0 như một cách tắt prefetch cho consumer có payload lớn hoặc thời gian xử lý dài nếu chưa có một giới hạn khác đủ chặt.

### 2.2. Per-consumer và channel-level prefetch

RabbitMQ hỗ trợ hai phạm vi QoS:

| Cấu hình | Phạm vi giới hạn |
|---|---|
| basicQos(prefetch, false) | Mỗi consumer trên channel có giới hạn riêng |
| basicQos(prefetch, true) | Một giới hạn được chia sẻ bởi các consumer trên channel |

basicQos(prefetch) tương đương phạm vi per-consumer trong RabbitMQ Java client. Nếu có nhiều consumer trên cùng channel, per-consumer prefetch được áp dụng riêng cho từng consumer. Channel-level QoS có thể bổ sung một giới hạn tổng dùng chung cho channel.

Ví dụ, một channel có 4 consumer, mỗi consumer prefetch 10: tổng unacked có thể lên tới khoảng 40 nếu không có channel-level limit thấp hơn. Nếu mỗi consumer nằm trên channel riêng, tổng service-wide unacked còn phụ thuộc số channel và số replica.

Không nhầm channel-level limit với giới hạn toàn service hoặc toàn cluster. Muốn giới hạn toàn service, phải tính tổng consumer trên tất cả connection/channel/replica hoặc dùng admission control ở tầng ứng dụng.

### 2.3. Manual ack và auto ack

Với manual acknowledgement:

~~~java
channel.basicConsume(queueName, false, deliverCallback, cancelCallback);
~~~

Tham số false yêu cầu consumer tự acknowledge. Broker giữ delivery ở trạng thái unacked cho tới khi ứng dụng ack/nack/reject hoặc channel đóng.

Với auto acknowledgement, broker coi delivery đã được xử lý ngay khi gửi cho consumer. Broker không chờ worker hoàn tất. Vì vậy, auto ack không cung cấp cùng cơ chế giới hạn unacked trong lúc xử lý dài và có thể mất message nếu process crash sau khi nhận nhưng trước khi hoàn thành.

Với tác vụ cần xử lý đáng tin cậy hoặc giữ resource trong thời gian dài, manual ack thường phù hợp hơn. Tuy nhiên, manual ack cần timeout, retry, idempotency và dead-letter policy rõ ràng.

## 3. Prefetch không phải số worker đang chạy

Giả sử consumer có:

- 8 worker xử lý song song.
- Queue nội bộ có capacity 24 task.
- Prefetch bằng 32.

Tối đa khoảng 8 message có thể actively processing và tối đa 24 message khác đang chờ trong queue nội bộ. Nếu client library giữ thêm delivery trước khi callback handoff, chúng vẫn thuộc tổng in-flight được broker giới hạn bởi prefetch.

Mối quan hệ cơ bản:

\[
N_{\text{unacked}} \le P
\]

Trong đó P là prefetch per consumer. Nếu mỗi delivery được handoff vào worker executor và không ack cho tới khi xử lý xong, cần cấu hình tương thích:

\[
P \le C + Q + R
\]

Trong đó:

- C: số worker có thể chạy đồng thời.
- Q: capacity queue nội bộ dành cho delivery đang chờ.
- R: capacity hữu hạn của dispatch buffer nội bộ trong client library; nếu callback chuyển delivery ngay và không có backlog ở lớp này, R có thể xem là 0.

Nếu nhiều consumer dùng chung executor, phải cộng prefetch của tất cả consumer trước khi chọn queue capacity.

### 3.1. Prefetch quá lớn

- Client nhận và giữ nhiều payload trong heap.
- Nhiều message unacked chờ lâu trước khi worker xử lý.
- Một consumer có thể giữ phần lớn message, làm consumer khác thiếu việc.
- Khi consumer chết, broker phải redeliver một lượng lớn message.
- Memory pressure và GC tăng, làm thời gian xử lý càng dài.

### 3.2. Prefetch quá nhỏ

- Worker có thể rảnh trong khi chờ broker gửi delivery tiếp.
- Network round trip và acknowledgement latency ảnh hưởng throughput.
- Một consumer có thể không giữ đủ message để hấp thụ dao động thời gian xử lý.

### 3.3. Prefetch bằng worker count hay lớn hơn?

Nếu thời gian xử lý ổn định, prefetch gần worker count thường là điểm bắt đầu dễ kiểm soát. Nếu thời gian xử lý dao động, có thể đặt prefetch cao hơn một chút để giữ worker bận khi một số message chậm. Phần chênh lệch phải vừa với queue capacity và memory budget.

Không có một giá trị tối ưu chung. Đo worker utilization, queue wait, payload size, processing latency và backend capacity trước khi tăng.

## 4. Ước lượng concurrency và prefetch

### 4.1. Dùng Little's Law

Một ước lượng hữu ích là:

\[
N \approx \lambda \times W
\]

Trong đó:

- λ: throughput mục tiêu, tính bằng message/giây.
- W: thời gian xử lý trung bình, tính bằng giây.
- N: số message cần in-flight trung bình để duy trì throughput đó.

Ví dụ: mục tiêu 200 message/giây và thời gian xử lý trung bình 50 ms:

\[
N \approx 200 \times 0.05 = 10
\]

Khoảng 10 tác vụ đồng thời có thể cần thiết để đạt throughput đó nếu không có bottleneck khác. Có thể bắt đầu với 10-12 worker rồi đo thực tế. Prefetch có thể cao hơn worker count một lượng nhỏ để bù dao động, nhưng phải nằm trong queue và memory budget.

Little's Law mô tả hệ thống ổn định; nó không chứng minh backend có thể chịu throughput đó. Nếu mỗi message cần một database connection và database chỉ còn 6 connection cho consumer, đặt 20 worker sẽ chỉ làm tăng chờ acquire.

### 4.2. Tính tổng qua nhiều consumer

Giả sử:

- 3 replica.
- Mỗi replica có 2 channel.
- Mỗi channel có 2 consumer.
- Prefetch mỗi consumer là 16.

Tổng giới hạn unacked lý thuyết:

\[
3 \times 2 \times 2 \times 16 = 192
\]

Con số này chưa bao gồm message ready trong broker và cũng không đồng nghĩa 192 worker đang chạy. Nó cho biết có thể có tới 192 delivery được giữ bởi toàn bộ consumer nếu các phạm vi prefetch đều độc lập.

### 4.3. Tính memory budget theo byte

Prefetch count giới hạn số message, không giới hạn tổng byte. Một message 1 KiB và một message 20 MiB chiếm tài nguyên rất khác nhau.

Ước lượng bảo thủ:

\[
B_{\text{in-flight}} \approx P \times S_{\text{budget}} \times E
\]

Trong đó:

- P: prefetch count.
- S_budget: kích thước payload đại diện theo p95/p99 hoặc hard max.
- E: hệ số mở rộng do deserialize, object graph, copy và buffer.

Ví dụ, prefetch 20, payload budget 2 MiB và hệ số mở rộng 2.5 có thể giữ khoảng 100 MiB cho một consumer. Đây là ước lượng để lập budget, không phải phép đo chính xác.

Nếu payload có kích thước rất khác nhau, cần giới hạn message size và tổng pending bytes. Có thể dùng weighted semaphore dựa trên byte, hoặc stream payload lớn xuống disk/object storage thay vì materialize toàn bộ vào heap.

## 5. Handoff delivery vào bounded worker pool

Không nên nhận delivery rồi submit vào một executor queue vô hạn. Nếu worker chậm, queue sẽ tăng cho tới khi heap bị áp lực.

Một consumer có thể dùng:

- Worker count C hữu hạn.
- Queue capacity Q hữu hạn.
- Prefetch P không vượt tổng khả năng giữ C+Q+R.
- Manual ack sau khi xử lý bền vững.
- Ack command được serialize trên owner thread của channel.

### 5.1. Ví dụ cấu hình

~~~java
int workers = 8;
int queueCapacity = 16;
int prefetch = workers + queueCapacity;

ThreadPoolExecutor processingPool = new ThreadPoolExecutor(
        workers,
        workers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new ThreadPoolExecutor.AbortPolicy());

channel.basicQos(prefetch); // RabbitMQ: per-consumer
~~~

Ví dụ này giả định callback handoff ngay, không có dispatch backlog riêng (R xấp xỉ 0), và executor được dành cho consumer đó. Nếu nhiều consumer cùng submit vào một executor, tính tổng prefetch và tổng queue/worker capacity thay vì dùng công thức riêng từng consumer.

### 5.2. Acknowledge sau khi worker hoàn tất

Pseudocode minh họa delivery handoff và ack serialization:

~~~java
DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    byte[] body = delivery.getBody();

    try {
        processingPool.execute(() -> {
            ProcessingResult result;
            try {
                processAndCommitBusinessEffect(body);
                result = ProcessingResult.success();
            } catch (Exception failure) {
                result = ProcessingResult.failure(failure);
            }

            channelOwner.execute(() -> {
                try {
                    if (result.isSuccess()) {
                        channel.basicAck(tag, false);
                    } else {
                        // Cần cấu hình dead-letter/retry routing.
                        channel.basicNack(tag, false, false);
                    }
                } catch (IOException channelFailure) {
                    closeChannelAndRecover(channelFailure);
                }
            });
        });
    } catch (RejectedExecutionException overloaded) {
        channelOwner.execute(() -> {
            try {
                // Không requeue ngay trong vòng lặp nóng.
                channel.basicNack(tag, false, false);
            } catch (IOException channelFailure) {
                closeChannelAndRecover(channelFailure);
            }
        });
    }
};
~~~

Đây là pseudocode thể hiện ownership; channelOwner là serial executor/thread chịu trách nhiệm gọi các method của channel. Không gọi channel đồng thời từ nhiều worker thread. Các thao tác basicAck, basicNack, basicCancel và close phải được điều phối theo contract của client library. Queue của channelOwner cũng cần giới hạn; vì mỗi delivery chỉ tạo một ack command, capacity phải đủ cho số delivery outstanding và shutdown phải drain hoặc đóng channel nếu không thể gửi ack.

Trong ví dụ, basicNack(..., requeue=false) chỉ phù hợp khi broker đã cấu hình dead-letter exchange/retry route; nếu không, message có thể bị loại bỏ. Production code phải chọn rõ policy cho lỗi nghiệp vụ và lỗi overload.

### 5.3. Vì sao không ack ngay sau khi submit?

Nếu ack ngay khi đưa task vào executor queue:

1. Broker loại message khỏi unacked.
2. Worker có thể chưa bắt đầu xử lý.
3. Process crash hoặc executor bị shutdown.
4. Message đã ack nên broker không redeliver.

Với manual ack, chỉ ack sau khi side effect cần bảo đảm đã commit hoặc đã được ghi bền vững theo contract.

### 5.4. Delivery tag thuộc channel

RabbitMQ delivery tag chỉ có ý nghĩa trên channel đã giao message. Không dùng tag từ channel này để ack trên channel khác. Nếu channel đóng, các delivery chưa ack trên channel đó được broker xử lý lại theo semantics redelivery.

## 6. Ack, nack, requeue và dead-letter

### 6.1. Ack sau commit

Nếu message yêu cầu cập nhật database, trình tự thường là:

1. Nhận delivery.
2. Xác thực và xử lý.
3. Commit database transaction.
4. Gửi ack cho broker.

Nếu process crash sau commit nhưng trước ack, broker có thể redeliver và nghiệp vụ có thể chạy lại. Đây là đặc tính at-least-once; consumer cần idempotency key, unique constraint hoặc inbox/deduplication record.

Ack trước commit có thể làm mất message nếu database rollback sau đó.

### 6.2. Nack và requeue

Nack với requeue=true đưa message trở lại queue. Nếu consumer liên tục nhận rồi thất bại, message có thể redeliver ngay và tạo vòng lặp nóng, chiếm worker và network.

Với lỗi tạm thời, dùng retry có delay/backoff qua retry queue hoặc dead-letter routing. Với lỗi dữ liệu không thể xử lý, chuyển message vào DLQ để điều tra thay vì retry vô hạn.

### 6.3. Poison message

Poison message là message liên tục làm consumer thất bại. Cần:

- Giới hạn số lần retry.
- Ghi nhận reason và correlation ID.
- Đưa message vượt ngưỡng vào DLQ/quarantine.
- Không log payload nhạy cảm đầy đủ.
- Có công cụ replay có kiểm soát sau khi sửa lỗi.

### 6.4. Multiple ack và xử lý song song

RabbitMQ basicAck(deliveryTag, multiple=true) xác nhận tất cả delivery tag tới tag được chỉ định trên channel. Khi worker xử lý song song, tag lớn hơn có thể hoàn tất trước tag nhỏ hơn. Ack multiple ở tag lớn có thể xác nhận message nhỏ hơn dù worker của message nhỏ hơn chưa hoàn tất.

Với xử lý song song/out-of-order, thường dùng multiple=false cho từng delivery. Nếu muốn batch ack, phải theo dõi contiguous completed range trên cùng channel và chỉ ack tới delivery tag lớn nhất mà mọi tag trước đó đã hoàn tất.

## 7. Prefetch và fairness giữa consumer

Broker thường phân phối delivery cho các consumer đang đăng ký. Prefetch lớn có thể khiến một consumer nhận và giữ nhiều message trong khi consumer khác rảnh. Điều này làm giảm fairness và có thể kéo dài thời gian chờ của message.

Prefetch nhỏ hơn giúp broker phân phối lại công việc thường xuyên hơn khi consumer ack. Prefetch lớn có thể tăng throughput khi network/ack latency đáng kể, nhưng cũng làm tăng message hoarding và memory retention.

Khi consumer có tốc độ xử lý khác nhau:

- Dùng prefetch vừa phải.
- Theo dõi consumer utilization và unacked theo từng consumer.
- Cân nhắc consumer priority nếu nghiệp vụ cần.
- Không để một consumer chậm giữ lượng delivery quá lớn.
- Giữ concurrency phù hợp với downstream capacity.

Prefetch không phải rate limit. Nếu cần giới hạn message/giây, dùng token bucket, rate limiter hoặc broker policy riêng. Prefetch giới hạn số message outstanding, không giới hạn tốc độ dài hạn.

## 8. Backpressure khi worker hoặc dependency quá tải

Backpressure ngăn producer/broker tiếp tục đẩy công việc vào consumer nhanh hơn khả năng xử lý.

### 8.1. Broker-side backpressure qua unacked limit

Với manual ack, prefetch tạo cửa sổ outstanding. Khi đầy, broker tạm dừng giao thêm delivery cho consumer. Khi worker hoàn tất và ack, broker có thể gửi message tiếp.

### 8.2. Consumer-side backpressure

Ứng dụng có thể:

- Pause/cancel consumer tạm thời khi queue nội bộ gần đầy.
- Giảm worker concurrency nếu backend bắt đầu bão hòa.
- Từ chối task mới theo policy rõ ràng.
- Giới hạn tổng pending bytes.
- Tạm ngừng nhận message khi dependency circuit breaker open.

Nếu dùng pause/cancel, phải hiểu semantics của client library và xử lý delivery đã gửi trước đó. Cancel consumer không tự động thu hồi delivery đã unacked.

### 8.3. Dependency bulkhead

Nếu mỗi message gọi database, concurrency consumer không nên vượt số connection mà service dành cho workload đó. Nếu gọi HTTP dependency, giới hạn riêng số request đang chạy tới dependency.

Không giữ message processing thread trong lúc chờ một semaphore không giới hạn thời gian. Dùng acquire timeout/deadline và policy retry hoặc reject rõ ràng.

## 9. Message size và memory budget

Prefetch count chỉ đếm số message. Với message lớn, một prefetch nhỏ vẫn có thể giữ quá nhiều byte.

### 9.1. Giới hạn message size

Đặt hard max payload size ở producer, broker và consumer nếu các layer hỗ trợ. Validate kích thước trước deserialize để tránh cấp phát object graph rất lớn từ payload không tin cậy.

### 9.2. Weighted byte budget

Một consumer có thể duy trì budget theo byte:

1. Đọc payload size từ delivery metadata/body.
2. Reserve byte budget trước khi đưa vào worker queue.
3. Nếu không đủ budget, pause/reject theo policy.
4. Release byte reservation sau khi worker đóng/giải phóng mọi buffer và hoàn tất.

Không chỉ release budget khi handler return nếu worker còn giữ payload, stream hoặc direct buffer trong callback bất đồng bộ.

### 9.3. Stream payload lớn

Với payload lớn, cân nhắc message chỉ chứa object key/URI và metadata; nội dung thực tế nằm trong object storage hoặc file service. Consumer stream dữ liệu theo chunk với backpressure và giới hạn pending bytes.

Nếu phải nhận body trong message, dùng parser streaming khi có thể và không copy toàn bộ payload qua nhiều tầng.

## 10. Consumer timeout và message redelivery

Nếu consumer không ack trong thời gian broker cho phép, broker áp dụng acknowledgement timeout policy. Với RabbitMQ, consumer acknowledgement timeout khi được cấu hình có thể khiến broker đóng channel; broker khác có thể có semantics riêng. Khi channel đóng, các message unacked có thể được redeliver cho consumer khác.

Đặt timeout phải tính tới:

- Queue wait trước khi worker bắt đầu.
- Thời gian xử lý nghiệp vụ.
- Thời gian chờ database/HTTP dependency.
- Thời gian commit.
- Độ trễ gửi acknowledgement.

Nếu thời gian xử lý có thể vượt acknowledgement timeout, phải thiết kế lại chunking/lease/heartbeat hoặc timeout policy theo broker; không giả định prefetch tự gia hạn thời gian xử lý.

Message redelivered có thể chạy song song với một worker cũ nếu worker cũ chưa thực sự dừng sau khi channel mất. Idempotency và fencing/lease ở tầng nghiệp vụ giúp ngăn side effect trùng.

## 11. Phân biệt RabbitMQ, Kafka và SQS

Các broker đều cần giới hạn công việc consumer giữ trong bộ nhớ, nhưng không dùng cùng thuật ngữ/API.

| Hệ thống | Cơ chế liên quan | Điều nó giới hạn |
|---|---|---|
| RabbitMQ | Consumer prefetch/QoS | Số delivery unacked theo consumer hoặc channel |
| Kafka | max.poll.records | Số record tối đa trả về trong một lần poll |
| Kafka | max.partition.fetch.bytes, fetch.max.bytes | Kích thước dữ liệu fetch theo partition/request, với các ngoại lệ để tiến triển |
| SQS | ReceiveMessage batch size | Số message trả về trong một lần receive, tối đa 10 |
| SQS | Visibility timeout | Thời gian message bị ẩn khỏi consumer khác sau khi receive |

### 11.1. Kafka

Kafka consumer pull dữ liệu qua poll; max.poll.records giới hạn số record được trả về trong một lần poll, không phải một prefetch/unacked window giống RabbitMQ. Consumer có thể còn dữ liệu đã fetch trong client buffer.

max.poll.interval.ms giới hạn khoảng cách giữa các lần poll trước khi consumer bị xem là không tiến triển và có thể rời group. Nếu xử lý message lâu, cần tách poll khỏi worker execution, pause partition khi có đủ in-flight records và tiếp tục poll theo contract để giữ membership.

Khi xử lý song song, commit offset phải phản ánh các record đã hoàn tất theo thứ tự liên tục của từng partition. Không commit offset cao hơn trong khi record thấp hơn chưa xử lý xong, nếu điều đó có thể làm mất record sau restart.

### 11.2. Amazon SQS

SQS trả một batch message khi ReceiveMessage; batch size không phải giới hạn tổng message đang xử lý trên toàn consumer. Visibility timeout làm message tạm ẩn sau khi nhận. Nếu xử lý lâu hơn timeout mà không extend visibility, message có thể xuất hiện lại và được consumer khác xử lý đồng thời.

Cần giới hạn số receive/worker, gia hạn visibility theo deadline khi phù hợp và xử lý duplicate bằng idempotency.

### 11.3. Không áp dụng tên cấu hình của broker này sang broker khác

RabbitMQ prefetch, Kafka poll/fetch và SQS visibility/batch đều tác động tới message lifecycle, nhưng semantics khác nhau. Đọc đúng contract của client và broker trước khi chọn giới hạn.

## 12. Shutdown và drain consumer

Shutdown cần ngừng nhận delivery mới và cho các worker đang chạy đủ thời gian hoàn tất.

Một trình tự thường dùng:

1. Đánh dấu consumer không nhận thêm công việc.
2. Cancel consumer hoặc pause nhận delivery mới.
3. Giữ channel hoạt động trong grace period để worker hoàn tất và ack.
4. Chờ ack command đã được serialize gửi xong.
5. Khi hết deadline, cancel task còn lại theo policy.
6. Đóng channel để broker redeliver delivery còn unacked.
7. Shutdown worker executor và byte-budget tracker.
8. Ghi nhận số task hoàn tất, bị hủy và số delivery sẽ được redeliver.

Không ack message chỉ để shutdown nhanh nếu business effect chưa hoàn tất. Nếu worker tiếp tục chạy sau khi channel đã đóng, nó có thể tạo side effect dù broker đã redeliver message; consumer phải có idempotency và cancellation/lease rõ.

## 13. Observability và chẩn đoán

Theo dõi broker state và application state cùng lúc:

| Metric | Ý nghĩa |
|---|---|
| Ready messages | Message đang chờ broker giao |
| Unacked messages | Delivery đã gửi nhưng chưa ack |
| Prefetch configured | Giới hạn QoS cấu hình |
| Active workers | Worker đang xử lý |
| Worker queue depth | Task đang chờ worker |
| Consumer capacity/utilization | Tỷ lệ thời gian queue có thể giao message ngay cho consumer theo định nghĩa metric của broker; không phải CPU utilization |
| Delivery rate | Tốc độ broker gửi message |
| Ack rate | Tốc độ consumer xác nhận |
| Processing latency | Thời gian xử lý một message |
| Queue wait latency | Thời gian delivery chờ worker |
| Redelivery count | Số lần message được giao lại |
| Nack/DLQ rate | Tỷ lệ lỗi và dead-letter |
| Payload bytes in-flight | Tổng byte payload đang được giữ |
| Connection/channel count | Số connection/channel của consumer |
| Downstream pool wait | Thời gian chờ DB/HTTP resource |
| Heap/direct memory and GC | Áp lực bộ nhớ của consumer |

### 13.1. Unacked cao, worker bận

Nếu active workers gần max, processing latency cao và downstream pool wait tăng, consumer có thể bị giới hạn bởi backend. Tăng prefetch sẽ chủ yếu làm queue nội bộ lớn hơn. Kiểm tra database/HTTP capacity trước khi tăng concurrency.

### 13.2. Unacked cao, worker rảnh

Delivery có thể đang chờ trong client buffer hoặc local executor queue; worker có thể bị block bởi một resource khác, hoặc handoff không đúng. So sánh active worker count với unacked và queue depth.

### 13.3. Ready cao, unacked thấp

Consumer có thể thiếu, bị pause/cancel, prefetch quá thấp hoặc không kết nối được. Kiểm tra consumer count, connection health và consumer utilization.

### 13.4. Redelivery tăng

Kiểm tra channel closure, acknowledgement timeout, consumer crash, requeue loop và retry policy. Redelivery cao có thể tạo thêm tải ngay cả khi producer rate không đổi.

## 14. Các lỗi thường gặp

- **Coi prefetch là worker count:** unacked message có thể đang chờ trong client queue.
- **Prefetch bằng 0 không giới hạn:** consumer có thể giữ payload không kiểm soát.
- **Chỉ tính một consumer:** tổng unacked nhân lên theo consumer/channel/replica.
- **Ack ngay sau submit:** message bị broker loại trước khi worker hoàn tất.
- **Auto ack cho tác vụ dài:** broker không còn theo dõi completion của worker.
- **Requeue ngay liên tục:** poison message tạo vòng lặp nóng.
- **Ack multiple=true với completion out-of-order:** có thể xác nhận message chưa xử lý xong.
- **Gọi channel đồng thời từ nhiều worker:** vi phạm ownership/thread-safety contract của client.
- **Dùng prefetch count để giới hạn byte:** message size khác nhau có thể làm memory vượt budget.
- **Tăng prefetch để chữa backend chậm:** queue và memory tăng mà throughput không tăng.
- **Không tính tổng qua replica:** cấu hình mỗi consumer nhỏ nhưng tổng service vẫn quá lớn.
- **Đóng channel trước khi drain:** delivery chưa ack bị redeliver trong khi worker cũ có thể vẫn chạy.
- **Không có idempotency:** crash sau commit trước ack có thể tạo side effect trùng.
- **Nhầm Kafka max.poll.records với RabbitMQ prefetch:** semantics khác nhau.

## 15. Quy trình chọn prefetch và concurrency

**1. Xác định broker semantics.** Làm rõ prefetch per consumer/channel, manual/auto ack và delivery timeout.

**2. Đo processing latency.** Dùng average và p95/p99, không chỉ lấy một con số trung bình.

**3. Xác định throughput mục tiêu.** Ước lượng in-flight cần thiết bằng Little's Law.

**4. Xác định worker capacity.** Chọn concurrency theo CPU, database/HTTP pool và downstream SLO.

**5. Đặt queue capacity.** Dùng bounded queue, giới hạn task chờ và pending bytes.

**6. Chọn prefetch.** Bắt đầu gần worker count hoặc cao hơn vừa phải; bảo đảm tổng prefetch phù hợp worker + queue + dispatch buffer nội bộ nếu có.

**7. Tính tổng service-wide.** Nhân theo consumer, channel và replica; tính thêm payload byte budget.

**8. Đặt ack policy.** Ack sau durable completion; dùng nack/DLQ/retry có backoff và idempotency.

**9. Thử tải.** Đo throughput, worker utilization, queue wait, unacked, redelivery và memory.

**10. Điều chỉnh từ từ.** Tăng hoặc giảm prefetch từng bước và quan sát backend pressure.

**11. Kiểm thử shutdown/failure.** Xác minh delivery chưa ack được redeliver và không có side effect trùng không kiểm soát.

## 16. Checklist vận hành

- [ ] Hiểu rõ ready, unacked, queued locally và actively processing.
- [ ] RabbitMQ manual ack được bật cho tác vụ cần completion tracking.
- [ ] Prefetch được đặt rõ ràng, không dùng 0 vô hạn nếu không có budget khác.
- [ ] Phân biệt per-consumer và channel-level QoS.
- [ ] Tổng prefetch được tính qua mọi consumer/channel/replica.
- [ ] Worker count và executor queue đều có giới hạn.
- [ ] Prefetch không vượt khả năng giữ của worker + queue + dispatch buffer nội bộ.
- [ ] Message size và tổng pending bytes có hard budget.
- [ ] Ack chỉ sau khi side effect cần bảo đảm đã commit.
- [ ] Nack/retry có backoff, DLQ và poison-message policy.
- [ ] Concurrent completion dùng ack từng delivery hoặc contiguous ack tracking.
- [ ] Channel operations được serialize theo client contract.
- [ ] Downstream DB/HTTP concurrency có bulkhead.
- [ ] Consumer timeout và shutdown grace period được cấu hình.
- [ ] Redelivery được xử lý idempotently.
- [ ] Kafka/SQS được cấu hình theo semantics riêng, không sao chép prefetch setting.
- [ ] Theo dõi ready/unacked, worker queue, ack rate, latency, redelivery và memory.
- [ ] Đã kiểm thử overload, worker failure, channel close và graceful shutdown.

Prefetch là cửa sổ giới hạn số delivery chưa acknowledge, còn worker concurrency quyết định số message thực sự được xử lý cùng lúc. Một consumer an toàn phải cân bằng prefetch với worker, queue và byte budget; ack sau khi công việc hoàn tất bền vững; đồng thời tính tổng in-flight qua mọi consumer và replica. Khi các giới hạn này được đo cùng ready/unacked, queue latency, redelivery và downstream pool usage, có thể điều chỉnh throughput mà không biến client buffer hoặc executor queue thành một kho message vô hạn.
