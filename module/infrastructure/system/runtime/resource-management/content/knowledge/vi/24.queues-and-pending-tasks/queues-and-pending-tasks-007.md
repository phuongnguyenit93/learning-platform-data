# Thời điểm ack, nack và vòng đời tài nguyên theo message

Một message được broker giao cho consumer không chỉ là dữ liệu cần xử lý. Trong suốt thời gian delivery còn outstanding, hệ thống có thể giữ payload trong heap hoặc buffer, một slot prefetch/in-flight, trạng thái delivery, channel/connection, timer visibility timeout, transaction và các tài nguyên mà handler mượn để xử lý. Thời điểm consumer gửi ack hoặc nack vì vậy ảnh hưởng trực tiếp đến độ tin cậy của message, khả năng redelivery và thời gian giữ tài nguyên runtime.

Ack quá sớm có thể khiến message bị xem là đã xử lý dù database hoặc side effect chưa hoàn tất. Ack quá muộn có thể giữ slot in-flight, buffer, transaction và connection pool lâu hơn cần thiết; nếu consumer chết trước ack, message có thể được giao lại và tạo tác động trùng. Nack hoặc reject sai cách có thể tạo vòng lặp redelivery, làm queue nóng và tiêu tốn CPU, thread, network cùng tài nguyên downstream.

Bài học này phân tích vòng đời message từ lúc broker giao đến lúc ack/nack, liên hệ delivery guarantee với ownership của resource, và xây dựng cách xử lý an toàn khi có transaction, callback bất đồng bộ, retry, cancellation, backpressure và graceful shutdown.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả các trạng thái chính của một message từ enqueue đến terminal outcome.
- Phân biệt ack, nack, reject, timeout và commit offset theo semantics của broker.
- Chọn thời điểm ack dựa trên kết quả nghiệp vụ đã hoàn tất.
- Giải thích at-most-once, at-least-once và giới hạn của exactly-once.
- Nhận diện cửa sổ lỗi giữa commit dữ liệu và ack message.
- Thiết kế idempotency/inbox để xử lý redelivery an toàn.
- Quản lý payload buffer, delivery slot, channel, transaction và connection theo message.
- Giữ ownership đến khi callback hoặc tác vụ bất đồng bộ thực sự hoàn tất.
- Chọn prefetch, concurrency và bounded queue phù hợp.
- Xây dựng retry có giới hạn, backoff và dead-letter queue.
- Xử lý ack/nack theo đúng thứ tự offset hoặc delivery tag của từng broker.
- Dừng consumer có kiểm soát mà không làm mất message đang xử lý.
- Theo dõi unacked message, redelivery, lag, ack latency và resource pressure.

## 1. Vòng đời tổng quát của một message

Một message thường đi qua các giai đoạn:

1. Producer tạo message và gửi tới broker.
2. Broker lưu hoặc chuyển message theo durability/replication policy.
3. Broker giao message cho consumer.
4. Consumer nhận payload cùng delivery metadata/handle.
5. Handler xác thực, parse và thực hiện nghiệp vụ.
6. Handler commit kết quả hoặc xác định lỗi.
7. Đóng các resource xử lý đã hết nhu cầu, như DB cursor/connection hoặc body stream.
8. Consumer ack, nack/reject, commit offset hoặc để delivery timeout tùy broker.
9. Broker hoàn tất delivery, giữ lại để retry hoặc chuyển message sang dead-letter path.
10. Consumer bỏ các reference payload/context còn lại và giải phóng resource theo owner contract.

~~~mermaid
flowchart TD
    A[Producer publishes] --> B[Broker stores/routes]
    B --> C[Broker delivers]
    C --> D[Consumer owns delivery]
    D --> E[Validate and process]
    E --> F{Business outcome}
    F -- Durable success --> G[ACK / commit progress]
    F -- Retryable failure --> H[NACK / retry policy]
    F -- Permanent failure --> I[Reject / dead-letter]
    G --> J[Delivery completed]
    H --> K[Redelivery later]
    I --> L[Dead-letter or terminal failure]
    J --> M[Release message-scoped resources]
    K --> N[New delivery attempt]
    L --> M
~~~

Đây là mô hình chung. Broker cụ thể có thể dùng ack per delivery, commit offset theo partition, delete bằng receipt handle hoặc cơ chế khác. Không có một lệnh ack/nack chung với cùng semantics cho mọi hệ thống.

### Delivery không đồng nghĩa với xử lý thành công

Broker giao message nghĩa là consumer đã nhận trách nhiệm xử lý tạm thời theo protocol. Nó chưa chứng minh nghiệp vụ đã commit.

Một handler có thể đã:

- Đọc payload nhưng chưa parse xong.
- Parse xong nhưng chưa gọi database.
- Gửi request tới downstream nhưng chưa nhận response.
- Ghi database nhưng chưa commit transaction.
- Commit transaction nhưng chưa gửi ack.
- Gửi ack nhưng chưa nhận xác nhận từ broker.
- Hoàn tất nghiệp vụ nhưng vẫn giữ buffer hoặc callback.

Phải xác định rõ mốc nào được xem là durable success và resource nào còn cần sau mốc đó.

## 2. Ack và nack có ý nghĩa gì?

### Ack

Ack là tín hiệu consumer báo cho broker rằng delivery hoặc tiến độ xử lý đã được xác nhận theo semantics của broker.

Tùy hệ thống, ack có thể:

- Loại delivery khỏi queue.
- Xác nhận một delivery tag cụ thể.
- Commit offset để broker không giao lại các record trước offset đó cho consumer group.
- Xóa message bằng receipt handle.
- Giải phóng slot outstanding/prefetch.
- Cho phép broker tiếp tục gửi delivery mới.

Ack thường không có nghĩa mọi reference payload trong process đã được giải phóng. Application vẫn có thể giữ object, byte array, closure hoặc buffer sau ack.

### Nack

Nack là tín hiệu consumer không thể xác nhận delivery thành công. Tùy broker, consumer có thể yêu cầu:

- Requeue message để giao lại.
- Không requeue và chuyển sang dead-letter hoặc loại bỏ.
- Để message hết visibility timeout và tự được giao lại.
- Không commit offset để record được đọc lại sau restart/rebalance.
- Retry qua một queue/topic khác.

Không giả định nack luôn đồng nghĩa “đưa lại message ngay vào đầu queue”. Thứ tự, delay, dead-letter và redelivery phụ thuộc broker cùng cấu hình.

### Reject

Một số broker phân biệt reject một delivery với nack một hoặc nhiều delivery. Ví dụ RabbitMQ có basicReject cho một delivery và basicNack hỗ trợ một hoặc nhiều delivery tag cùng cờ requeue. Tên API không thay thế việc đọc semantics của phiên bản broker/client.

### Ack không phải resource close

Ack kết thúc trách nhiệm delivery ở tầng broker. Nó không tự động:

- Đóng JDBC Connection mà application đã mượn.
- Đóng ResultSet hoặc InputStream.
- Xóa object payload khỏi heap.
- Hủy CompletableFuture hoặc task.
- Đóng channel/connection vật lý của consumer.
- Commit transaction database.
- Giải phóng mọi buffer do thư viện tạo.

Mỗi resource vẫn cần owner và cleanup riêng.

## 3. Chọn thời điểm ack theo durable outcome

Với consumer thực hiện side effect, nguyên tắc an toàn thường là:

**Chỉ ack sau khi kết quả nghiệp vụ cần bảo vệ đã được commit bền vững.**

Ví dụ một message yêu cầu ghi đơn hàng:

1. Nhận message.
2. Validate và parse.
3. Bắt đầu DB transaction.
4. Ghi đơn hàng và inbox/idempotency record.
5. Commit DB transaction.
6. Đóng ResultSet/Statement và trả DB connection.
7. Ack delivery.

Nếu ack trước bước commit, process có thể chết sau ack nhưng trước commit. Broker đã bỏ message trong khi dữ liệu nghiệp vụ chưa được lưu.

Nếu commit DB xong nhưng process chết trước ack, broker có thể giao lại message. Đây là redelivery hợp lệ trong mô hình at-least-once; application phải idempotent.

### Ack sau parse có đủ không?

Chỉ đủ khi nghiệp vụ được định nghĩa là “đã nhận và lưu an toàn vào một durable inbox/local queue”, còn xử lý tiếp theo có ownership và retry riêng.

Nếu parse xong chỉ tạo object trong heap rồi ack, process crash sẽ làm mất công việc chưa được persist.

### Ack sau khi gửi downstream có đủ không?

Cần xác định downstream đã xác nhận durable success hay chỉ nhận request. HTTP 202 hoặc một future hoàn tất có thể chỉ có nghĩa request được tiếp nhận, chưa chắc side effect cuối cùng đã commit.

Contract của downstream phải xác định điểm xác nhận và khả năng deduplicate.

## 4. Ack quá sớm và ack quá muộn

| Thời điểm ack | Rủi ro chính | Hệ quả tài nguyên |
|---|---|---|
| Ngay khi nhận | Message mất nếu process chết trước xử lý | Broker giải phóng slot sớm nhưng công việc không durable |
| Sau parse | Mất dữ liệu nếu chưa persist | Heap object có thể bị mất khi process restart |
| Sau khi submit task | Task có thể chưa chạy hoặc bị drop | Message đã ack nhưng task/queue local còn không bền vững |
| Sau DB commit | Redelivery nếu crash trước ack | Có thể lặp side effect; cần idempotency |
| Sau toàn bộ side effect | Độ tin cậy tốt hơn nếu side effect durable | Delivery slot và payload bị giữ lâu |
| Sau khi response được trả cho caller | Có thể quá muộn nếu caller không liên quan đến durable outcome | Unacked, buffer và connection giữ lâu |

Không có một vị trí ack duy nhất cho mọi message. Chọn theo durability boundary và giới hạn thời gian giữ resource.

### Ack ngay sau submit task là lỗi phổ biến

~~~java
deliveryQueue.submit(() -> process(message));
channel.basicAck(deliveryTag, false);
~~~

Nếu process chết, executor reject task, queue local mất dữ liệu khi restart hoặc task bị cancel, broker đã nhận ack và không giao lại message.

Chỉ ack sau submit nếu local handoff đã được persist bền vững và local worker có cơ chế recovery. Một executor queue trong heap không phải durable handoff.

### Ack quá muộn cũng gây nghẽn

Nếu handler giữ delivery unacked trong khi chờ một tác vụ không liên quan, prefetch slot không được giải phóng. Broker giảm lượng delivery mới, pending queue tăng và throughput giảm.

Giảm thời gian xử lý bằng cách:

- Không chờ thao tác không cần thiết trước durable boundary.
- Dùng bounded concurrency.
- Tách công việc hậu xử lý nếu đã có durable handoff.
- Đóng DB transaction sớm.
- Không giữ connection trong lúc chờ remote callback.
- Đo ack latency và unacked age.

## 5. At-most-once và at-least-once

### At-most-once

Consumer xác nhận hoặc commit tiến độ trước khi hoàn tất xử lý. Message không được giao lại sau một số failure window, nên có thể mất công việc.

Đổi lại, hệ thống tránh một số duplicate processing. Semantics này chỉ phù hợp khi mất message có thể chấp nhận hoặc dữ liệu có nguồn khôi phục khác.

### At-least-once

Consumer chỉ ack/commit sau khi xử lý thành công. Nếu process chết sau khi side effect commit nhưng trước ack, message có thể được giao lại.

Điều này tránh mất message trong nhiều failure window nhưng yêu cầu xử lý duplicate.

### Exactly-once

“Exactly-once” cần được giới hạn theo phạm vi. Một broker có thể hỗ trợ transaction hoặc exactly-once processing trong một pipeline broker-native, nhưng side effect tới database, HTTP service, email hoặc hệ thống khác vẫn cần coordination/deduplication.

Không thể chỉ gọi ack một lần rồi kết luận toàn bộ nghiệp vụ exactly-once.

Các kỹ thuật thường dùng:

- Idempotency key ổn định theo message/business operation.
- Inbox table ghi nhận message đã xử lý trong cùng DB transaction.
- Unique constraint để chặn duplicate business key.
- Transactional outbox cho việc publish event sau DB commit.
- Broker transaction khi pipeline nằm trong cùng transaction domain.
- Reconciliation cho failure không thể xác định kết quả.

## 6. Cửa sổ lỗi giữa DB commit và ack

Một consumer có thể gặp các tình huống:

| Failure point | DB state | Broker state | Điều có thể xảy ra |
|---|---|---|---|
| Trước DB commit | Chưa commit | Unacked | Redelivery |
| Trong transaction | Rollback hoặc connection failure | Unacked | Redelivery |
| Sau DB commit, trước ack | Đã commit | Unacked | Redelivery và duplicate attempt |
| Trong lúc gửi ack | Đã commit | Không rõ client đã nhận confirmation chưa | Redelivery có thể xảy ra |
| Sau broker xác nhận ack | Đã commit | Completed | Không cần xử lý lại delivery đó |
| Ack trước DB commit, rồi process chết | Chưa commit | Completed | Message có thể bị mất |

### Inbox/idempotency pattern

Tạo bảng inbox với unique key theo message ID hoặc business operation ID. Trong một transaction:

1. Insert message ID vào inbox.
2. Nếu unique conflict, message đã được xử lý trước đó.
3. Nếu insert mới, thực hiện business update.
4. Commit transaction.
5. Ack message.

~~~sql
CREATE TABLE processed_message (
    message_id VARCHAR(200) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        boolean firstDelivery =
            insertMessageIdIfAbsent(connection, message.id());

        if (firstDelivery) {
            applyBusinessChange(connection, message);
        }

        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}

acknowledge(message.deliveryHandle());
~~~

Đây là pseudocode minh họa. insertMessageIdIfAbsent cần dựa trên unique constraint và cú pháp database phù hợp; không dựa vào một SELECT rồi INSERT riêng lẻ vì race giữa consumer. Ack phải tuân theo client/broker threading contract. Nếu ack thất bại sau commit, redelivery sẽ gặp message ID đã có và không lặp business change.

Trong production, rollback failure phải được giữ làm suppressed exception hoặc ghi nhận riêng; không che exception gốc.

### Idempotency key phải ổn định

Không tạo UUID mới mỗi lần retry. Key phải được producer tạo ổn định hoặc consumer suy ra từ business operation có tính duy nhất.

Đưa tenant/account/scope vào key nếu cùng message ID có thể tồn tại trong nhiều domain. Không dùng payload hash tùy tiện nếu hai nghiệp vụ hợp lệ có payload giống nhau nhưng phải xử lý riêng.

## 7. Transactional outbox khi consumer phát sinh event mới

Một consumer có thể đọc message, cập nhật DB rồi publish event khác. Nếu commit DB và publish broker là hai thao tác độc lập, sẽ có failure window:

- DB commit thành công nhưng publish thất bại.
- Publish thành công nhưng DB rollback.
- Publish đã xảy ra nhưng producer không nhận confirmation và gửi lại.

Transactional outbox ghi business update và outgoing event vào cùng DB transaction. Một publisher riêng đọc outbox, gửi event và đánh dấu đã publish. Publisher vẫn có thể gửi trùng nếu crash sau publish trước khi đánh dấu, vì vậy consumer downstream cần idempotency.

Outbox giải quyết atomicity giữa DB state và ý định publish trong cùng DB. Nó không tự làm delivery toàn hệ thống exactly-once.

## 8. Resource được giữ trong lúc message unacked

Một delivery có thể giữ nhiều loại resource:

| Resource | Vì sao bị giữ | Điều cần quản lý |
|---|---|---|
| Payload byte array/object | Handler còn reference | Giới hạn payload và lifetime |
| Broker delivery slot | Message chưa ack/commit/delete | Prefetch, visibility timeout, offset progress |
| Consumer channel/session | Protocol delivery và ack đi qua đây | Ownership, serialization và shutdown |
| TCP connection | Consumer còn kết nối broker | Connection lifecycle và heartbeat |
| DB connection | Handler đang query/transaction | Checkout duration, transaction scope |
| ResultSet/LOB stream | Đọc dữ liệu từ DB | Close theo scope |
| Worker thread/task | Handler đang chạy hoặc chờ | Bounded executor và cancellation |
| Retry timer | Chờ retry/backoff | Bounded scheduling |
| Trace/context | Theo dõi delivery | Kết thúc span và bỏ reference |
| Output buffer | Đang tạo response/event | Byte budget và cleanup |

Ack thường giải phóng delivery slot phía broker, nhưng không đóng consumer channel/connection. DB connection phải được trả ngay khi DB work kết thúc, không cần đợi broker ack nếu transaction đã commit và không còn thao tác DB.

### Tách lifetime của resource

Một trình tự tốt:

1. Nhận delivery và sở hữu payload/handle.
2. Parse trong bounded memory.
3. Mượn DB connection trong đúng transaction scope.
4. Commit hoặc rollback DB.
5. Đóng ResultSet/Statement và trả DB connection.
6. Gửi ack/nack theo broker contract.
7. Kết thúc delivery span và bỏ reference payload.
8. Giữ consumer connection sống theo lifecycle của consumer, không theo từng message.

Không giữ DB connection trong khi chờ ack confirmation nếu không còn cần DB. Không đóng channel dùng chung sau mỗi message.

## 9. Prefetch và số message in-flight

Prefetch giới hạn số delivery mà broker có thể gửi cho consumer hoặc channel trước khi các delivery trước được xác nhận, tùy broker và cấu hình.

Prefetch quá lớn:

- Nhiều payload được giữ trong heap.
- Unacked count tăng.
- Một consumer chậm có thể giữ nhiều message.
- Redelivery sau crash có thể tạo burst lớn.
- Thời gian chờ trong local queue tăng.
- DB pool/worker capacity có thể bị vượt.

Prefetch quá nhỏ:

- Broker có thể phải chờ ack trước khi giao message tiếp.
- Consumer không tận dụng được concurrency hoặc network latency hiding.
- Throughput giảm khi xử lý mỗi message lâu.

### Ước lượng in-flight memory

Mô hình sơ bộ:

\[
InFlightMemory \approx
Prefetch \times AveragePayloadBytes \times ExpansionFactor
\]

ExpansionFactor phản ánh object overhead, parse representation, decompression và application context. Nó không phải hằng số; payload JSON 1 MiB có thể tạo object graph lớn hơn đáng kể.

Ví dụ:

- Prefetch: 100.
- Payload trung bình: 256 KiB.
- Expansion factor ước lượng: 3.

In-flight memory sơ bộ khoảng 75 MiB, chưa tính thread/task, buffer của client, retry state và downstream response.

Dùng p95/p99 payload size và burst distribution để lập budget; average có thể che giấu message rất lớn.

### Prefetch không phải concurrency limit hoàn chỉnh

Nếu consumer nhận 100 message rồi đẩy vào executor chỉ có 10 worker, 90 message nằm trong local queue và vẫn có thể unacked. Prefetch cần phối hợp với:

- Active handler concurrency.
- Executor queue capacity.
- DB pool capacity.
- Downstream request limit.
- Total in-flight bytes.
- Message processing deadline.

Đừng chỉ cấu hình prefetch dựa trên số thread.

## 10. Bounded queue và backpressure

Consumer nên có một giới hạn rõ ràng cho số message đang xử lý và số task chờ.

Một mô hình:

~~~mermaid
flowchart TD
    A[Broker deliveries] --> B[Bounded admission]
    B --> C{Capacity available?}
    C -- Yes --> D[Worker handles message]
    C -- No --> E[Pause / reduce demand]
    E --> F[Wait for capacity]
    F --> B
    D --> G[Commit business result]
    G --> H[Ack delivery]
    H --> I[Release in-flight slot]
~~~

Nếu broker hỗ trợ pull hoặc pause/resume, giảm intake khi worker/DB capacity cạn. Với push consumer, dùng prefetch hoặc flow control để giới hạn delivery.

### Không dùng queue vô hạn

Queue local vô hạn có thể giữ payload, ack handle, future, trace context và closure. Khi producer nhanh hơn consumer, heap tăng cho đến khi GC thrash hoặc OOM.

Khi queue đầy:

- Giảm request từ broker.
- Pause consumer nếu API hỗ trợ.
- Không ack message chỉ để giải phóng slot nếu công việc chưa durable.
- Có thể nack/requeue theo policy, nhưng tránh immediate requeue loop.
- Dùng bounded waiting và deadline.
- Phát overload signal/metric.

### Byte-based admission

Message count không đủ khi payload size biến thiên lớn. Có thể giới hạn đồng thời:

- Maximum active messages.
- Maximum pending messages.
- Maximum total payload bytes.
- Maximum decompressed bytes.
- Maximum downstream calls.

Một message 10 MiB có thể tiêu thụ nhiều memory hơn hàng trăm message nhỏ.

## 11. Ack theo broker: RabbitMQ

RabbitMQ consumer nhận delivery tag gắn với channel. Với manual acknowledgement:

- basicAck xác nhận delivery.
- basicNack có thể xác nhận thất bại và chọn requeue.
- basicReject từ chối một delivery.
- Khi channel/connection đóng mà delivery chưa ack, broker có thể requeue các delivery outstanding.
- Delivery tag có phạm vi channel; không dùng tag từ channel khác.

Nếu bật auto-ack/no-ack, broker coi delivery đã được xác nhận khi gửi cho consumer. Consumer không còn cơ hội nack thủ công và có thể mất message nếu process chết trước khi xử lý xong. Với side effect cần bảo vệ, thường dùng manual acknowledgement và chọn ack point theo durable outcome.

### Ack một delivery

~~~java
channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
~~~

Tham số multiple=false xác nhận đúng delivery tag. Nếu multiple=true, channel xác nhận các delivery tag đến và bao gồm tag chỉ định còn outstanding trên channel. Chỉ dùng khi application đã hoàn tất mọi delivery trong phạm vi đó.

### Nack và requeue

~~~java
channel.basicNack(deliveryTag, false, true);
~~~

requeue=true yêu cầu broker requeue delivery. Nếu handler lập tức nhận lại cùng message và lại nack, có thể tạo hot loop.

Với lỗi không thể retry, requeue=false có thể loại message hoặc route sang dead-letter exchange nếu queue có cấu hình phù hợp. Kiểm tra DLX, routing key và policy thực tế.

Nếu không có dead-letter route/policy phù hợp, requeue=false có thể khiến message bị loại bỏ. Hãy kiểm thử routing thực tế thay vì giả định mọi reject đều tự động đi vào DLQ.

### Multiple ack cần xử lý thứ tự hoàn tất

Nếu consumer xử lý song song, delivery tag 12 có thể hoàn tất trước tag 11. Ack multiple đến 12 sẽ xác nhận cả delivery 11 dù nó chưa xong. Với parallel processing, thường ack từng delivery hoặc theo dõi contiguous completed range trước khi ack multiple.

### Channel thread-safety

RabbitMQ Java Channel không nên được gọi đồng thời từ nhiều thread theo cách không được client hỗ trợ; việc gửi ack/nack cần được serialize theo contract client. Worker có thể hoàn tất trên thread khác, nhưng nên gửi lệnh ack qua một owner/dispatcher của channel nếu cần.

Không để hai worker đồng thời thao tác channel và giả định thread-safe. Xác minh tài liệu client version đang dùng.

## 12. Ack theo broker: Kafka

Kafka không dùng per-message ack giống RabbitMQ. Consumer quản lý offset theo partition. Commit offset biểu thị vị trí tiếp theo mà consumer group sẽ đọc; commit offset N thường có nghĩa các record trước N đã được xử lý theo contract của consumer.

### Commit offset sau xử lý

Nếu consumer xử lý record offset 100 rồi commit offset 101, group có thể tiếp tục từ 101 sau restart/rebalance. Nếu commit trước khi xử lý xong, record có thể bị bỏ qua.

Nếu xử lý xong nhưng crash trước commit, record có thể được đọc lại.

### Parallel processing và contiguous offset

Giả sử partition có các offset 100, 101, 102:

- 100 hoàn tất.
- 101 còn chạy.
- 102 hoàn tất.

Không commit offset 103 chỉ vì 102 hoàn tất. Nếu commit 103, consumer group có thể bỏ qua 101 sau crash. Chỉ commit offset kế tiếp sau dãy record đã hoàn tất liên tục: hiện tại có thể commit 101, sau khi 101 hoàn tất mới commit 103.

~~~text
completed records in partition order: 100, 102
incomplete record: 101
safe commit position: 101

after record 101 completes:
completed records in partition order: 100, 101, 102
safe commit position: 103
~~~

Cần quản lý completion watermark theo thứ tự record đã được giao ở từng partition. Offset số học có thể có khoảng trống do compaction hoặc control records; “liên tục” nghĩa là không bỏ qua record đã giao nào chưa hoàn tất, không nhất thiết mọi số offset nguyên đều tồn tại. Khi rebalance, dừng nhận record mới, xử lý hoặc hủy công việc outstanding theo policy, rồi commit chỉ vị trí kế tiếp sau record đã hoàn tất liên tục trong quyền sở hữu partition hiện tại.

KafkaConsumer không thread-safe. Giữ poll, pause/resume và commit trên thread sở hữu consumer; worker xử lý record gửi completion về thread đó để cập nhật watermark và commit an toàn. Không gọi commit đồng thời từ nhiều worker chỉ vì chúng hoàn tất record ở các thời điểm khác nhau.

### Auto commit

enable.auto.commit có thể commit theo chu kỳ độc lập với thời điểm business processing hoàn tất. Với xử lý có side effect, phải hiểu rõ auto-commit timing và nguy cơ commit record chưa xử lý xong. Manual commit thường dễ kiểm soát hơn cho workload cần durable processing boundary.

### Kafka transaction và exactly-once trong pipeline Kafka

Kafka transactions có thể kết hợp output records và consumed offsets trong một transaction cho một số pipeline Kafka-to-Kafka. Điều này không tự bao trùm transaction trong database ngoài Kafka hoặc HTTP side effect.

Khi ghi DB, dùng idempotency/inbox hoặc một integration pattern khác. Không tuyên bố exactly-once end-to-end chỉ vì producer dùng idempotent hoặc transactional API.

## 13. Ack theo broker: Amazon SQS

SQS không dùng lệnh nack per message giống RabbitMQ. Khi consumer nhận message, message trở nên invisible trong một khoảng visibility timeout.

- Nếu consumer xử lý thành công, gọi DeleteMessage bằng receipt handle của lần receive tương ứng.
- Nếu không xóa trước khi visibility timeout hết, message có thể hiển thị lại và được giao lại.
- Consumer có thể thay đổi visibility timeout khi xử lý cần thêm thời gian.
- Receipt handle gắn với lần receive; dùng handle mới nhất theo contract của SQS.
- Redrive policy có thể chuyển message sang DLQ sau số lần receive được cấu hình.

Visibility timeout quá ngắn làm message đang xử lý bị giao lại đồng thời. Timeout quá dài làm recovery sau consumer crash chậm hơn.

Nếu processing duration biến động, có thể gia hạn visibility theo heartbeat có giới hạn và deadline tổng. Không gia hạn vô hạn cho một handler bị treo; cần watchdog và policy terminal.

## 14. Retry, nack và dead-letter queue

Retry phù hợp với lỗi tạm thời như:

- Backend timeout ngắn.
- Network reset.
- Rate limit có retry-after.
- Database failover.
- Dependency tạm thời unavailable.

Không retry vô hạn lỗi dữ liệu hoặc lỗi code:

- Schema không hợp lệ.
- Thiếu field bắt buộc.
- Business invariant vi phạm.
- Message version không hỗ trợ.
- Payload vượt giới hạn.
- Authorization không hợp lệ.

### Retry có giới hạn

Một policy thường có:

- Maximum attempts.
- Exponential backoff.
- Jitter.
- Maximum delay.
- Retry budget theo thời gian.
- Dead-letter route sau khi hết lượt.
- Classification theo lỗi retryable/permanent.

~~~text
delay(attempt) =
    min(max_delay, base_delay * 2^(attempt - 1))
    + random_jitter
~~~

Jitter giúp nhiều message lỗi không cùng retry một thời điểm. Tránh delay overflow khi attempt tăng; cap exponent và delay.

### Requeue ngay có thể gây hot loop

Nếu broker requeue ngay, message có thể được giao lại tức thì. Consumer lặp cùng lỗi, đốt CPU, log, network và DB connection mà không có thời gian phục hồi dependency.

Dùng delayed retry queue, scheduled retry, visibility extension có giới hạn hoặc broker-specific retry mechanism. Tránh sleep trên consumer thread trong khi vẫn giữ delivery resource nếu có thể.

### Dead-letter queue

DLQ giữ message không thể hoặc không nên retry tự động. Cần lưu:

- Original message ID.
- Attempt count/redelivery metadata.
- Failure category.
- First/last failure time.
- Consumer/service version.
- Correlation/trace ID an toàn.
- Reason không chứa secret/payload nhạy cảm.

DLQ cần retention, alert, quyền truy cập và quy trình replay. Replay phải idempotent và có rate limit; không đẩy toàn bộ DLQ trở lại production cùng lúc.

## 15. Poison message và retry budget

Poison message là message luôn thất bại vì payload hoặc logic. Nếu retry không giới hạn, một message có thể chiếm delivery slot liên tục và làm consumer không xử lý được message khác.

Phân loại:

- Permanent data error: dead-letter sớm.
- Transient dependency error: retry có backoff.
- Unknown error: số retry hữu hạn rồi quarantine/DLQ.
- Consumer bug: circuit breaker hoặc pause rollout để tránh retry hàng loạt.

Theo dõi redelivery count và failure fingerprint. Nếu cùng message hoặc cùng schema version lặp lỗi, alert theo nhóm để không tạo hàng triệu alert riêng lẻ.

## 16. Ack batching và trade-off

Một số broker hỗ trợ xác nhận nhiều delivery hoặc commit offset theo batch. Batching có thể giảm protocol overhead nhưng tăng cửa sổ dữ liệu chưa được xác nhận.

Ưu điểm:

- Ít round trip/commit operation.
- Có thể tăng throughput.
- Giảm chi phí metadata/protocol.

Rủi ro:

- Crash làm nhiều message được giao lại.
- Ack multiple có thể xác nhận nhầm delivery chưa hoàn tất nếu xử lý song song.
- Commit offset sai watermark có thể bỏ qua record.
- Batch lớn giữ nhiều payload và transaction/resource cùng lúc.
- Latency ack tăng vì chờ batch đủ lớn.

Chọn batch size và maximum wait time theo memory budget, redelivery tolerance và latency SLO. Không batch ack dựa trên số message đã submit; chỉ batch những message đã hoàn tất theo đúng thứ tự/semantics broker.

## 17. Payload streaming và message resource cleanup

Message payload có thể là byte array, compressed body, stream hoặc buffer do client library quản lý.

Nếu payload nhỏ, parse thành immutable DTO rồi bỏ reference byte array khi xử lý xong. Nếu payload lớn, dùng streaming parser và bounded buffer.

### Không ack rồi tiếp tục dùng payload ngoài scope

Ack không đảm bảo client library giữ payload reference mãi. Một số API dùng buffer có lifetime ngắn hoặc object có thể được tái sử dụng. Không lưu raw buffer rồi xử lý async sau ack nếu API không cam kết buffer lifetime.

Nếu cần xử lý sau ack, copy sang representation độc lập hoặc chuyển ownership resource theo contract. Copy cũng cần byte budget và cleanup.

### Đóng stream và buffer

Nếu message body cung cấp InputStream, ByteBuf, pooled buffer hoặc native slice, đóng/release theo đúng API. Một số buffer dùng reference counting; quên release gây leak, release trùng gây use-after-free.

Không áp dụng cùng một cleanup rule cho mọi thư viện. Xác định ai là owner: framework, callback hay application.

### Payload decompression

Giới hạn cả compressed bytes và decompressed bytes. Một payload nhỏ sau nén có thể bung thành object rất lớn. Đặt maximum message size, maximum decompressed size và processing deadline.

## 18. Transaction và resource scope theo message

Mỗi message nên có transaction scope rõ ràng:

1. Acquire DB connection.
2. Begin transaction.
3. Thực hiện các query/update cần thiết.
4. Ghi inbox/idempotency record.
5. Commit hoặc rollback.
6. Close ResultSet/Statement và trả connection.
7. Ack/nack delivery.

Không mở DB transaction rồi chờ một remote call lâu nếu có thể tách bước. Transaction dài giữ connection pool slot, lock và snapshot.

### Không ack trong khi transaction chưa commit

Nếu ack chạy trước commit, message có thể mất dù DB rollback. Nếu commit chạy trước ack, duplicate có thể xảy ra; idempotency xử lý duplicate.

### Không giữ DB connection đến khi retry delay kết thúc

Khi lỗi transient, rollback và trả connection trước khi chờ retry. Đừng giữ transaction, connection hoặc ResultSet trong thời gian backoff.

## 19. Async handler và ownership của delivery

Nếu handler trả CompletableFuture/CompletionStage, contract cần xác định stage nào đại diện cho việc xử lý đã durable.

Mẫu khái quát:

~~~java
CompletionStage<Outcome> processAsync(Message message);

processAsync(message).whenComplete((outcome, failure) -> {
    if (failure == null && outcome.isCommitted()) {
        ack(message);
    } else {
        retryOrDeadLetter(message, failure);
    }
});
~~~

Đây là pseudocode. Cần bảo đảm:

- Stage chỉ complete success sau durable business commit.
- Exception trong callback được quan sát và xử lý.
- Ack/nack được gửi qua đúng channel/consumer thread contract.
- Cancellation không khiến stage complete trước khi worker thực sự dừng.
- Payload và delivery handle còn hợp lệ đến lúc quyết định ack/nack.
- Resource của handler được đóng trước hoặc sau ack theo ownership contract đã định nghĩa.
- Một delivery chỉ có một terminal decision.

### Future cancellation không chứng minh xử lý đã dừng

Future.cancel(true) có thể chỉ yêu cầu interrupt. JDBC driver, network client hoặc native operation có thể chưa dừng ngay.

Không nack hoặc release buffer khi worker vẫn đang đọc buffer. Cần cancellation token, interrupt-aware operation và cleanup trong finally của owner thực tế.

### Terminal decision chỉ một lần

Ack và nack không được cùng xảy ra cho một delivery. Dùng state machine hoặc atomic guard để bảo đảm chỉ một callback thắng:

~~~text
PENDING -> ACKING -> ACKED
PENDING -> NACKING -> NACKED
PENDING -> CANCELLED / EXPIRED
~~~

Nếu ack gửi lỗi không rõ broker đã nhận hay chưa, không tự gửi nack ngay như thể ack chắc chắn thất bại. Kết quả có thể là redelivery; xử lý bằng idempotency và reconnect/recovery theo broker.

## 20. Thời hạn delivery và processing deadline

Các broker có cơ chế khác nhau:

- RabbitMQ: delivery unacked tồn tại trong channel/connection scope; consumer timeout hoặc connection failure có thể dẫn tới requeue theo cấu hình.
- Kafka: không có per-record visibility timeout tương tự SQS; group membership, poll interval, session timeout và rebalance ảnh hưởng quyền xử lý partition.
- SQS: visibility timeout quyết định lúc message có thể xuất hiện lại.

Application cần deadline riêng cho nghiệp vụ:

- Acquire resource timeout.
- DB query/transaction deadline.
- Downstream call timeout.
- Total message processing deadline.
- Maximum retry age.

Không để delivery timeout ngắn hơn processing time hợp lệ. Ngược lại, không kéo dài delivery vô hạn khi worker bị treo.

### Deadline budget

Ví dụ một message có tổng deadline 10 giây:

| Bước | Budget |
|---|---:|
| Queue/admission wait | 500 ms |
| DB connection acquire | 500 ms |
| DB transaction | 3 s |
| Downstream call | 4 s |
| Commit + ack margin | 2 s |
| Tổng | 10 s |

Đây là ví dụ lập kế hoạch. Deadline từng bước phải chia sẻ một absolute deadline để thời gian chờ trước đó không bị cộng thêm ngoài dự tính.

## 21. Consumer shutdown và graceful drain

Khi deploy hoặc shutdown:

1. Đánh dấu consumer không nhận delivery mới.
2. Pause/stop intake theo API broker.
3. Giữ consumer channel/connection còn mở trong thời gian drain nếu protocol yêu cầu.
4. Chờ in-flight handler đến durable outcome.
5. Ack các delivery đã commit.
6. Nack/release hoặc để broker redeliver các delivery chưa hoàn tất theo policy.
7. Đóng payload stream/buffer và trả DB connection.
8. Commit Kafka offset chỉ đến contiguous completed watermark.
9. Đóng consumer channel/connection.
10. Báo cáo các handler vượt grace deadline.

~~~mermaid
flowchart TD
    A[Consumer RUNNING] --> B[Stop new intake]
    B --> C[Wait for in-flight handlers]
    C --> D{Grace deadline reached?}
    D -- No --> E{Handler completed?}
    E -- Yes --> F[Commit outcome and ACK]
    F --> G{Outstanding count is zero?}
    G -- No --> C
    G -- Yes --> H[Close consumer resources]
    D -- Yes --> I[Cancel remaining work safely]
    I --> J[Leave uncommitted/unacked for recovery]
    J --> H
~~~

Không ack tất cả outstanding chỉ để shutdown nhanh. Message chưa durable phải có cơ hội redelivery.

### Shutdown race

Một delivery có thể được giao đúng lúc consumer bắt đầu pause. Phải đồng bộ trạng thái admission và delivery registration để handler mới không bị bỏ sót khỏi in-flight counter.

Không đóng DB pool trước khi các handler đã commit/rollback và trả connection. Không đóng channel trước khi ack/nack đã được gửi theo contract.

## 22. Observability cho ack/nack lifecycle

Theo dõi các chỉ số:

### Delivery

- deliveries received.
- active/in-flight messages.
- unacked count với broker có manual delivery acknowledgement.
- pending local tasks.
- payload bytes in-flight.
- delivery age.
- redelivery count.
- processing duration.

Unacked là thuật ngữ phù hợp với broker như RabbitMQ; Kafka cần theo dõi application in-flight records cùng consumer lag/committed offset, còn SQS theo dõi message đang invisible, age và receive count. Không so sánh các metric khác semantics dưới cùng một tên.

### Terminal outcome

- ack count.
- nack/reject count theo reason.
- ack latency từ receive đến terminal decision.
- ack send failure/unknown outcome.
- retry count và retry delay.
- dead-letter count.
- duplicate/idempotency hit.

### Queue/consumer

- queue depth và oldest message age.
- consumer lag theo partition với Kafka.
- prefetch utilization.
- visibility timeout expiry với SQS.
- consumer count và rebalance count.
- handler concurrency và executor queue depth.

### Resource

- DB pool active/idle/pending.
- DB connection checkout duration.
- Heap used/live set và allocation rate.
- Payload/in-flight bytes.
- Thread count và blocked time.
- Channel/connection count.
- Direct buffer/native memory.
- GC pause và CPU.

Không gắn raw message ID, customer ID hoặc delivery tag làm metric label. Dùng queue/topic, consumer group, handler type, outcome class và error category ổn định. Message ID có thể xuất hiện trong trace/log có kiểm soát nếu không chứa dữ liệu nhạy cảm.

### Ack latency cần percentile

Average ack latency có thể thấp trong khi một số message giữ resource nhiều phút. Theo dõi p50/p95/p99 và maximum/oldest in-flight age. Alert khi unacked age vượt processing deadline hoặc khi queue depth tăng cùng handler saturation.

## 23. Chẩn đoán unacked tăng và throughput giảm

Khi unacked count tăng:

1. Xem deliveries received và handler completion rate.
2. Xem executor active/queue/rejection.
3. Đo thời gian parse, DB, downstream và commit.
4. Kiểm tra ack callback có bị block hoặc không chạy.
5. Kiểm tra channel/connection health.
6. Xem prefetch có quá lớn so với worker capacity không.
7. Kiểm tra payload size và heap pressure.
8. Xem DB pool pending và checkout duration.
9. Kiểm tra retry/nack loop và redelivery count.
10. Xem handler có giữ delivery qua callback hoặc future không.
11. Kiểm tra shutdown/rebalance đang diễn ra không.
12. Điều chỉnh concurrency/prefetch theo resource budget.

Unacked tăng không nhất thiết do broker lỗi. Nó thường phản ánh consumer đã nhận nhiều công việc hơn khả năng hoàn tất hoặc không gửi terminal decision đúng lúc.

### Chẩn đoán queue depth tăng nhưng unacked thấp

Có thể consumer không nhận đủ message:

- Consumer count thấp.
- Prefetch/concurrency quá nhỏ.
- Consumer paused.
- Acquire queue hoặc downstream admission limit đang chặn.
- Network/broker delivery bị giới hạn.
- Consumer lag tăng do partition assignment hoặc poll loop.

Tăng prefetch chỉ có ích nếu worker và downstream còn capacity.

## 24. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Ack ngay khi nhận | Message mất nếu process chết | Ack sau durable outcome |
| Ack ngay sau submit task | Task có thể bị reject/drop | Chỉ ack sau durable handoff |
| Ack trước DB commit | Message mất khi rollback/crash | Commit rồi ack |
| Commit DB rồi không idempotent | Redelivery gây duplicate side effect | Inbox/unique key |
| Nack requeue ngay vô hạn | Hot loop và backend overload | Backoff, retry budget, DLQ |
| Ack multiple khi xử lý song song | Xác nhận delivery chưa xong | Track contiguous completion |
| Commit Kafka offset cao nhất vừa xong | Bỏ qua offset thấp hơn chưa hoàn tất | Commit contiguous watermark |
| SQS visibility quá ngắn | Delivery đồng thời nhiều lần | Timeout/extend theo deadline |
| SQS visibility gia hạn vô hạn | Message bị giữ mãi khi worker treo | Maximum age và watchdog |
| Prefetch quá lớn | Heap/unacked tăng | In-flight count và byte budget |
| Queue local vô hạn | OOM và latency tăng | Bounded queue/backpressure |
| Giữ DB connection trong retry delay | Pool exhaustion | Rollback/close trước backoff |
| Ack rồi tiếp tục dùng pooled buffer | Use-after-release | Copy hoặc chuyển ownership |
| Cancel Future rồi đóng resource ngay | Worker vẫn có thể đang dùng | Chờ operation thực sự dừng |
| Shutdown ack tất cả outstanding | Mất message chưa commit | Drain và để recovery redeliver |
| Dùng raw ID làm metric label | Cardinality bùng nổ | Label theo nhóm ổn định |

## 25. Checklist code review

- [ ] Đã xác định durable business outcome trước ack.
- [ ] Ack/nack semantics đúng với broker và client version.
- [ ] Mỗi delivery chỉ có một terminal decision.
- [ ] DB commit xảy ra trước ack khi DB là durable boundary.
- [ ] Có idempotency/inbox cho redelivery.
- [ ] Publish event mới dùng outbox hoặc coordination phù hợp.
- [ ] Không ack chỉ vì task đã submit vào executor memory queue.
- [ ] Async stage complete sau khi operation thực sự kết thúc.
- [ ] Cancellation không giải phóng resource khi worker còn dùng.
- [ ] RabbitMQ ack multiple chỉ dùng với contiguous completed deliveries.
- [ ] Kafka commit offset theo contiguous watermark từng partition.
- [ ] SQS visibility timeout phù hợp processing deadline.
- [ ] Retry có giới hạn, backoff, jitter và DLQ.
- [ ] Prefetch phù hợp worker, DB pool và payload byte budget.
- [ ] Local queue bounded và có backpressure.
- [ ] DB transaction/connection đóng trước retry wait.
- [ ] Payload stream/buffer có owner và cleanup rõ ràng.
- [ ] Shutdown dừng intake, drain và xử lý outstanding delivery.
- [ ] Metrics có ack latency, unacked age, redelivery và resource usage.
- [ ] Test crash window, duplicate, nack loop, timeout và shutdown race.

## Kết luận

Ack và nack xác định broker xử lý delivery tiếp theo như thế nào, nhưng chúng không tự quản lý toàn bộ resource trong process. Ack quá sớm có thể làm mất công việc chưa durable; ack quá muộn giữ delivery slot, payload, buffer và các resource liên quan. Nack không có backoff có thể tạo redelivery loop và làm cạn capacity downstream.

Chọn ack point sau durable outcome đã định nghĩa. Với database side effect, commit transaction trước ack và dùng inbox/idempotency để xử lý crash window dẫn đến redelivery. Với Kafka, commit offset theo dãy record đã hoàn tất liên tục; với SQS, quản lý visibility timeout và receipt handle; với RabbitMQ, tôn trọng delivery tag, channel và semantics của multiple ack.

Giới hạn prefetch, worker concurrency, queue depth và bytes in-flight cùng một ngân sách. Đóng DB connection và payload stream theo scope, không giữ resource trong lúc chờ retry hoặc callback không cần thiết. Khi shutdown, dừng intake và drain các message đã nhận; chỉ ack những kết quả đã durable, để phần còn lại được recovery theo broker. Theo dõi ack latency, unacked age, redelivery, queue lag và resource pressure để phát hiện sớm điểm nghẽn trong vòng đời message.

