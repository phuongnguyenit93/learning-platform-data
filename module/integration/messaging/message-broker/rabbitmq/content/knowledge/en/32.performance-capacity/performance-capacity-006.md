# Ảnh hưởng của persistent, confirms và số bản sao tới độ trễ

## 1. Tình huống: khi tăng độ bền thì publisher chậm hơn

Một `Order Service` dùng Spring AMQP phát sự kiện `OrderCreated` tới RabbitMQ. Ban đầu nhóm phát triển thử nghiệm trên một broker, gửi message `non-persistent`, không đợi publisher confirm và nhận thấy ứng dụng “gửi” rất nhanh. Sau đó hệ thống chuyển sang message persistent, dùng quorum queue có ba thành viên trên ba máy, bật correlated publisher confirms và theo dõi rằng p95/p99 thời gian nhận xác nhận tăng. Nhóm kết luận: “RabbitMQ chậm khi bật độ tin cậy”.

Nhận định đó thiếu bối cảnh. Lần thử thứ nhất có thể chỉ đo **thời gian lời gọi client trả về**, còn lần thử thứ hai đo **thời gian broker thừa nhận trách nhiệm đối với publish** sau một đường ghi có thể bao gồm lưu bền và replication. Hai phép đo có ý nghĩa và bảo đảm khác nhau. Tối ưu hiệu năng cần định nghĩa rõ yêu cầu độ bền trước khi so sánh các số latency.

Bài học thuộc chương **Hiệu năng và dung lượng** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module tập trung xây dựng hệ thống messaging bất đồng bộ với exchange, queue, binding, routing, Java Client/Spring AMQP; kết hợp publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và vận hành cluster.

**Mục tiêu sau bài học:**

1. Phân biệt `queue durable`, `message persistent`, publisher confirm, consumer ACK và replica membership.
2. Giải thích đường đi của một publish từ client đến exchange, queue, storage, các replicas và tín hiệu confirm.
3. Biết vì sao số bản sao, RTT liên node, disk I/O, queue type và cơ chế batching ảnh hưởng latency và throughput.
4. Viết publisher Spring AMQP theo dõi correlated confirms, returned messages, logical event ID và thời gian xác nhận.
5. Tính các giới hạn throughput đơn giản, dự báo dung lượng lưu trữ và đánh giá p50/p95/p99.
6. Thiết kế benchmark công bằng, phân biệt tối ưu an toàn với việc vô tình tắt bảo đảm reliability.

## 2. Đường đi của publish: đo đúng mốc thời gian

Một lời gọi `RabbitTemplate.convertAndSend(...)` thường phát lệnh gửi đến connection/channel của client; nó **không phải đồng nghĩa** consumer đã nhận, message đã được lưu bền, hay broker đã phát publisher confirm. Đối với một publish có confirms:

```mermaid
sequenceDiagram
    participant P as Java / Spring AMQP Publisher
    participant X as RabbitMQ Exchange
    participant Q as Queue leader / Storage
    participant R as Replica members
    participant C as Consumer
    P->>X: basic.publish(message)
    X->>Q: Route đến queue
    opt Queue type có replication
        Q->>R: Replicate theo cơ chế queue
        R-->>Q: Thành viên đáp ứng điều kiện commit
    end
    Note over Q: Queue type / durability / disk / batching
    Q-->>P: Publisher confirm ACK/NACK
    Q->>C: Deliver message
    C-->>Q: Consumer ACK sau xử lý
```

Sơ đồ chỉ là **mô hình khái niệm**. RabbitMQ có thể dispatch consumer trước/sau những mốc nội bộ khác nhau tùy queue type và tình huống; đừng xem từng mũi tên như một lịch trình tuyệt đối của mọi phiên bản.

### Những đại lượng độ trễ khác nhau

| Tên đo | Bắt đầu | Kết thúc | Trả lời câu hỏi |
| --- | --- | --- | --- |
| **Send-call latency** | Ngay trước `convertAndSend`. | Lời gọi trả về hoặc ném lỗi đồng bộ. | Client xử lý lệnh gửi nhanh đến đâu? |
| **Publisher confirm latency** | Trước lần publish cụ thể. | Nhận confirm ACK/NACK hoặc timeout, gắn đúng `CorrelationData`. | Broker trả kết quả xác nhận publish sau bao lâu? |
| **Queueing delay** | Message vào queue theo cách đo có thể quan sát. | Bắt đầu delivery tới consumer. | Message đã chờ trong backlog bao lâu? |
| **Consumer processing latency** | Consumer nhận delivery. | Business operation commit/hoàn tất. | Handler/DB/API đích xử lý mất bao lâu? |
| **End-to-end business latency** | Sự kiện nghiệp vụ được tạo hoặc outbox ghi nhận. | Hậu quả nghiệp vụ được commit tại đích. | Người dùng/hệ thống thấy kết quả sau bao lâu? |

Nếu chỉ đo send-call latency ở cấu hình A nhưng confirm latency ở cấu hình B, kết luận “B chậm hơn A” là **không công bằng**. Cần giữ nguyên đại lượng, workload, cơ chế confirmation, durable/queue type và độ tải trước khi so sánh.

### Publisher confirm không phải consumer acknowledgement

- **Publisher confirm:** broker gửi thông báo xác nhận hoặc từ chối ở **channel publish** khi dùng confirm mode.
- **Consumer ACK:** consumer thông báo đã xử lý delivery trên **channel consume** theo quy trình của ứng dụng.
- **Returned message:** với `mandatory=true`, broker có thể trả lại message không định tuyến được đến queue. Một publish vẫn có thể nhận **confirm ACK cùng returned message**; xác nhận không có nghĩa định tuyến thành công.
- **DB commit:** không được xác nhận chỉ bằng confirm hoặc consumer ACK. Hệ thống cần transaction/idempotency riêng.

Khi tuning, phải biết đang tối ưu **lời gọi gửi**, **độ trễ xác nhận**, **độ trễ tiêu thụ** hay **kết quả nghiệp vụ**.

## 3. Bốn quyết định độ tin cậy không được gộp thành một

| Cơ chế | Điều điều khiển | Điều **không** bảo đảm độc lập |
| --- | --- | --- |
| **Durable queue/exchange** | Khả năng khôi phục định nghĩa tài nguyên sau restart theo semantics của broker. | Không tự làm mọi message trong queue bền vững. |
| **Persistent message** | Với queue type hỗ trợ phân biệt delivery mode, publisher yêu cầu message được xử lý như dữ liệu persistent (`delivery_mode=2`). | Không tự bảo đảm không mất message nếu chưa được broker xác nhận hoặc queue/disk lỗi nghiêm trọng. |
| **Publisher confirms** | Cho publisher biết broker đã chấp nhận/không chấp nhận publish theo điều kiện của queue/exchange và phiên bản. | Không chứng minh consumer xử lý, DB commit hoặc message đã route tới queue nếu chưa kiểm tra returns. |
| **Replicated queue (quorum/stream)** | Nhân bản dữ liệu/consensus theo đặc tính queue type và membership được bố trí. | Không tự tạo giao dịch exactly-once xuyên các service; không giúp nếu mất đa số replicas. |

### 3.1. `durable` không đồng nghĩa `persistent`

Trên classic queue truyền thống, hãy phân biệt:

```text
Queue durable = true
Message delivery_mode = 2 (persistent)
Publisher confirms = enabled
Consumer ACK = after business processing
```

Đây là một tập cấu hình hợp lý cho nhiều kịch bản cần reliability, **không phải** lời cam kết tuyệt đối trước mọi loại sự cố, ví dụ mất đồng thời các bản sao, lỗi bộ nhớ/đĩa, cấu hình sai hoặc người vận hành xóa queue.

Với quorum queues, RabbitMQ sử dụng một mô hình replicated log bền vững, khác classic queue; quorum queue phải là durable và các message được xử lý theo semantics bền vững của loại queue. **Không suy luận** rằng thay `delivery_mode` từ persistent sang transient sẽ tạo phép thử “quorum queue không ghi disk” tương đương classic queue. Khi benchmark, luôn ghi rõ **queue type và phiên bản RabbitMQ**.

### 3.2. Delivery mode trong Java

Java Client 5.x:

```java
import com.rabbitmq.client.AMQP;

// AMQP.BasicProperties cho message persistent (delivery_mode = 2).
AMQP.BasicProperties persistentProps =
        new AMQP.BasicProperties.Builder()
                .deliveryMode(2)
                .messageId("evt-order-101")
                .contentType("application/json")
                .build();

// channel.basicPublish(exchange, routingKey, true, persistentProps, body);
// Với confirms cần channel.confirmSelect() và xử lý ACK/NACK riêng.
```

Spring AMQP:

```java
import org.springframework.amqp.core.MessageDeliveryMode;

rabbitTemplate.convertAndSend(
        "perf.orders.x",
        "orders.created",
        jsonPayload,
        message -> {
            message.getMessageProperties()
                    .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            message.getMessageProperties().setMessageId("evt-order-101");
            return message;
        });
```

Hai đoạn trên chỉ minh họa **message property**, không phải publisher có xử lý confirm/return/retry hoàn chỉnh. Spring AMQP thường mặc định message là persistent trong những đường gửi phổ biến, nhưng code rõ ràng giúp bài kiểm thử thể hiện lựa chọn. Điều kiện durable và cách xử lý trên **queue type thực tế** vẫn phải được đối chiếu.

## 4. Vì sao lưu bền có thể tăng latency?

Khi broker chỉ nhận một message trong RAM, đường xử lý có thể ngắn hơn so với thao tác cần lưu bền và/hoặc sao chép dữ liệu. Với persistent messages, các yếu tố có thể nằm trên đường tới publisher confirm:

1. Phân tích AMQP frame, routing qua exchange và binding.
2. Điều phối queue leader hoặc queue process, xử lý metadata, memory.
3. Ghi dữ liệu vào cấu trúc storage của queue type.
4. Disk I/O, batching, flush/commit theo cơ chế độ bền của phiên bản.
5. Nếu có replication, truyền log/data tới các members và xác định điều kiện commit.
6. Trả confirm qua channel publish và network tới publisher.

**Không đồng nhất mỗi persistent message với một lệnh `fsync` riêng.** RabbitMQ và hệ điều hành/storage có buffering, batching và các cơ chế tối ưu khác nhau theo queue type; broker có thể xác nhận nhiều publishes cùng một đợt. Cần đọc semantics durable/confirm của phiên bản và **đo trên cùng loại storage** chứ không suy từ một sơ đồ lý tưởng.

### Batching làm thay đổi phép so sánh

Nếu publish từng message rồi chặn thread đợi confirm, rất nhiều thời gian có thể bị tiêu tốn vì chờ mỗi round-trip riêng. Nếu gửi nhiều messages trong flight, broker có thể xử lý/đĩa ghi theo lô, client nhận ACKs bất đồng bộ và tận dụng mạng tốt hơn. Đổi lại:

- Số message pending khi process crash tăng nếu không có durable outbox.
- Cần giới hạn outstanding confirms để tránh tăng RAM và mất kiểm soát khi broker chậm.
- Khi một publish gặp outcome **unknown**, retry phải giữ logical event ID để consumer deduplicate.
- Không nên gộp cả batch thành một cờ “thành công” nếu một số message bị NACK/returned.

### Tốc độ disk và p99

Hai ổ đĩa đều có throughput 500 MB/s tuần tự nhưng có thể khác xa về **sync latency**, random I/O, shared-volume contention và p99 dưới tải. Khi benchmark persistent/quorum queues, đo:

- Disk write/flush latency, utilization, IOPS và độ dài hàng đợi I/O.
- Số lần disk alarm, free-space margin và ảnh hưởng từ snapshot/backup.
- CPU/GC, memory và network giữa các replica nodes.
- Publisher confirm latency p50/p95/p99, không chỉ average.
- Queue depth và consumer rate để tránh nhầm workload backlog với lỗi storage.

Một benchmark chỉ cho thấy p50 tốt trong 30 giây đầu khi dữ liệu còn ít có thể không phản ánh hành vi khi broker đã vào trạng thái steady-state hoặc disk bắt đầu cạnh tranh tài nguyên.

## 5. Publisher confirms: trả chi phí để biết kết quả broker xử lý publish

Publisher confirms của AMQP 0-9-1 được bật trên channel publish (ví dụ Java Client `confirmSelect()`). Broker gửi `basic.ack` hoặc `basic.nack` cho những publish sequence numbers trên channel ấy. Đây là cơ chế khác với consumer `basic.ack`.

### Ba chiến lược phổ biến

| Chiến lược | Cách gửi | Ảnh hưởng lên throughput/latency | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Không dùng confirms** | Client gửi rồi không chờ xác nhận broker. | Send-call có thể nhanh; không có mốc broker accepted để đo. | Khó biết publish nào đã đến broker khi connection gặp lỗi. |
| **Wait mỗi message** | Gửi một message, chặn thread chờ confirm, mới gửi tiếp. | Đơn giản nhưng chịu ảnh hưởng mạnh của RTT, disk/replication và serialization. | Dễ trở thành nút cổ chai với từng message nhỏ. |
| **Batch wait** | Gửi một nhóm, chờ confirm cho cả nhóm rồi gửi nhóm tiếp. | Tăng thông lượng và tận dụng batching; message đầu nhóm chờ lâu hơn. | Nếu chờ batch mơ hồ, cần biết ACK/NACK của từng publish; không được giả định mọi message thành công. |
| **Asynchronous/correlated confirms** | Nhiều publishes in-flight, nhận callback/future theo từng lần gửi. | Thường phù hợp throughput cao hơn với latency có thể đo từng publish. | Phải giới hạn outstanding confirms, xử lý timeout, NACK, returns và reconnect. |

Không có chiến lược nào đảm bảo nhanh nhất trong mọi workload: với message lớn, queue quorum, disk bão hòa hoặc mạng chậm, tăng concurrency có thể làm p99 xấu hơn. **Không đo chỉ throughput**; đối chiếu thêm pending confirms, RAM, queue backlog, đĩa, retries và độ ổn định.

### 5.1. Correlated confirm trong Spring Boot

```yaml
# application.yml — ví dụ cho môi trường thử nghiệm.
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

- `publisher-confirm-type: correlated` cho phép theo dõi confirm gắn với `CorrelationData`.
- `publisher-returns: true` và `mandatory: true` giúp nhận biết publish không có binding dẫn tới queue, trong phạm vi semantics của returns.
- Không hardcode mật khẩu hoặc AMQP URI chứa credentials vào Git. Trong mạng không tin cậy, phải có TLS theo chính sách.
- Cấu hình phải được kiểm tra trên **đúng broker/vhost**; việc bật confirm không tạo queue hoặc binding.

### 5.2. Vì sao correlated confirms cần ID riêng cho từng attempt?

Giả sử ứng dụng phát logical event `evt-101`. Lần gửi 1 nhận timeout, nhưng broker có thể đã nhận publish; ứng dụng thử gửi lại:

```text
eventId = evt-101          # logical event ID, KHÔNG đổi khi retry
workflowId = flow-77       # correlationId nghiệp vụ nếu cần
attemptId = pub-001        # CorrelationData.id cho lần gửi 1

Retry:
eventId = evt-101          # giữ nguyên
workflowId = flow-77
attemptId = pub-002        # tạo mới cho lần gửi 2
```

Nếu lần gửi đầu thành công nhưng confirm thất lạc, consumer có thể nhận **hai bản của cùng event**. Vì vậy đo confirm chính xác **không thay thế** idempotent consumer, transactional outbox hoặc cơ chế chống trùng nghiệp vụ.

### 5.3. Trạng thái confirm cần được đặt tên chính xác

| Kết quả | Diễn giải | Hành động thường cần |
| --- | --- | --- |
| **Confirm ACK, không returned** | Broker đã xác nhận publish theo đường xử lý tương ứng; không có return được quan sát. | Ghi trạng thái publish confirmed; **chưa** gọi là consumer completed. |
| **Confirm ACK và returned** | Broker xác nhận publish nhưng message bị trả lại theo `mandatory`. | Xem exchange/routing/binding; không coi đã giao đến queue yêu cầu. |
| **Confirm NACK** | Broker không xác nhận thành công publish. | Ghi attempt thất bại, retry/outbox theo policy, giám sát broker. |
| **Send exception** | Thao tác client gặp lỗi khi gọi gửi. | Kiểm tra connection/channel; tùy thời điểm lỗi, không được khẳng định broker chắc chắn chưa thấy message. |
| **Timeout/disconnect chưa rõ kết quả** | Không có bằng chứng ACK/NACK trong thời hạn. | Đánh dấu outcome **unknown**, giữ event ID khi retry và dự phòng duplicate. |

Khi có nhiều queues được route hoặc topology phức tạp, điều kiện nhận confirm phản ánh semantics cụ thể của exchange/queue type và version; không suy ra toàn bộ consumers đã xử lý. Trường hợp không có queue nhận được message cần `mandatory`/returns hoặc alternate exchange/kiểm tra topology theo thiết kế.

## 6. Quorum queue: nhiều bản sao thay đổi đường ghi và khả năng chịu lỗi

Với quorum queues, mỗi queue có một **leader** và một tập voting members/replicas. Queue sử dụng Raft để giữ replicated log và đạt tính nhất quán; mỗi ghi cần đáp ứng điều kiện commit theo majority, không yêu cầu tất cả member còn sống phải phản hồi ở mọi lần publish.

```mermaid
flowchart TB
    P[Publisher] --> E[Exchange]
    E --> L["Quorum queue leader: node A"]
    L --> B["Replica member: node B"]
    L --> C["Replica member: node C"]
    B -. phản hồi tiến độ .-> L
    C -. phản hồi tiến độ .-> L
    L --> F["Publisher confirm theo điều kiện commit"]
    F --> P
```

### 6.1. Số member và majority

| Số voting members `N` | Majority `⌊N/2⌋ + 1` | Tối đa số members có thể mất mà vẫn có majority | Nhận xét |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Không có dự phòng khi mất member. |
| 2 | 2 | 0 | Cả hai phải khả dụng để có majority. |
| 3 | 2 | 1 | Cấu hình phổ biến để chịu một lỗi member khi phân bố failure domains hợp lý. |
| 4 | 3 | 1 | Không tăng khả năng chịu lỗi so với 3 theo phép đếm majority đơn giản. |
| 5 | 3 | 2 | Có thể chịu hai lỗi members, đổi lại chi phí lưu trữ, mạng và quản trị cao hơn. |

Bảng chỉ xét **majority toán học**, giả định members còn lại có kết nối và năng lực cần thiết. Nó không hứa hẹn zero-downtime khi leader mất: leader election, reconnect, storage và tài nguyên có thể tạo gián đoạn hoặc tăng p99.

### 6.2. Vì sao từ ba lên năm replicas có thể tăng chi phí?

Khi thêm members cho quorum queue:

- Mỗi member thêm thường giữ một bản sao dữ liệu/log theo semantics của queue, tiêu tốn **disk và I/O**.
- Leader có thêm replication traffic/housekeeping; network bytes và áp lực CPU có thể tăng.
- Majority của năm cần **3/5** phản hồi đáp ứng điều kiện thay vì **2/3** ở ba members.
- Một member chậm không nhất thiết làm mỗi commit phải đợi nó nếu majority khác đủ khỏe; nhưng đường tới đa số, network scheduling, replication/catch-up và disk contention có thể làm tail latency thay đổi.
- Quorum queue không mặc nhiên chọn năm members chỉ vì cluster có năm nodes; **replica placement phải kiểm chứng cho từng queue**.

Quan trọng: **số cluster nodes ≠ số voting members của một queue**. Thêm một RabbitMQ node không tự động chuyển mọi quorum queue từ N=3 lên N=4 hoặc N=5. Dùng tooling/Management API phù hợp phiên bản để kiểm tra và thay đổi queue membership theo kế hoạch.

### 6.3. Khoảng cách mạng và failure domains

Quorum queues dựa vào đồng thuận; khi replicas nằm trong các vùng có RTT cao, mất gói hoặc WAN partition, độ trễ ghi và rủi ro mất majority có thể tăng. Không kéo giãn RabbitMQ cluster qua WAN chỉ để có thêm “bản sao dự phòng” mà chưa phân tích:

1. RTT p50/p95/p99 giữa các queue members.
2. Sự ổn định của network, retransmission, bandwidth và khả năng partition.
3. Disk latency của leader và members còn lại.
4. Replica placement giữa các failure domains/AZ, leader location và quyền chuyển đổi node.
5. SLO xác nhận publish, mức chịu lỗi và RTO/RPO thực tế.

Một cluster có 3 members phân bố **hai ở vùng A, một ở vùng B** vẫn mất majority ở vùng B khi toàn bộ A mất, dù B còn một bản sao. Dùng hai RabbitMQ clusters độc lập với Shovel/Federation/application bridge có thể phù hợp hơn cho tích hợp liên vùng không yêu cầu consensus xuyên WAN; trade-off là eventual delivery và idempotency.

### 6.4. Quorum queue, classic queue và stream không có cùng performance profile

| Queue type | Đặc điểm hiệu năng liên quan | Không nên suy luận |
| --- | --- | --- |
| **Classic queue** | Thực thi queue truyền thống; đặc tính lưu bền và vị trí dữ liệu phụ thuộc cấu hình/version. | “Cluster 3 nodes = classic queue có 3 replicas”. |
| **Quorum queue** | Replicated log/Raft, majority commit, durability và khả năng chịu lỗi thành viên. | “N=5 chắc chắn nhanh hơn N=3 vì nhiều máy hơn”. |
| **Stream** | Log-oriented storage, cơ chế replication/retention và client/consumer model khác; phù hợp một số tải cao/đọc lặp. | “Stream protocol latency y hệt AMQP quorum queue”. |

Benchmark phải giữ queue type như một **biến độc lập chính**, không trộn số liệu của classic, quorum và stream vào cùng một biểu đồ rồi chỉ gắn nhãn “RabbitMQ”.

## 7. Đường tới xác nhận: điều gì thực sự ảnh hưởng p99?

Một mô hình tư duy đơn giản:

```text
Publisher confirm latency
  ≈ client scheduling/serialization
  + client → broker network
  + broker routing/queue scheduling
  + storage/replication/commit path tùy queue type
  + broker → client confirm network
  + callback scheduling
```

Đây là **mô hình phân rã**, không phải phép cộng độc lập có thể đo trực tiếp từ một metric; nhiều pha diễn ra đồng thời, có batching và queueing. Cùng một publish có thể route tới nhiều queues, nên đường xác nhận còn phụ thuộc routing topology/queue types và mức độ bận của các đích.

### Tác nhân thường gặp

| Tác nhân | Khi latency tăng | Cách xác minh |
| --- | --- | --- |
| **RTT publisher → broker** | Client ở xa hoặc mạng chập chờn. | Đo RTT, retransmissions, TLS/network logs, timeouts. |
| **RTT leader → replicas** | Replicas ở AZ xa, inter-node network nghẽn. | Đo inter-node latency, partitions, replication health. |
| **Storage sync/batching** | Disk bị tranh chấp, flush tail latency cao. | Disk latency/IOPS/utilization, confirm latency khi giữ cùng tải. |
| **Queue depth** | Broker/consumer không bắt kịp, resource contention tăng. | `messages_ready`/`unacknowledged`, consumer throughput, memory/disk alarms. |
| **Publish outstanding quá nhiều** | In-flight memory, channel contention, scheduling tăng. | Pending confirms, heap, GC, p99 và throughput cùng lúc. |
| **Payload lớn** | Serialization, copy, network/disk bytes tăng. | Message-size distribution và byte/s, không chỉ messages/s. |
| **Queue/leader hot spot** | Một leader hoặc node nhận quá nhiều writes. | Per-node metrics, queue leader distribution và CPU. |
| **Consumer DB chậm** | Queue backlog, redelivery/retry nhiều. | End-to-end latency và DB timings, không gán tất cả cho confirm. |

### Đọc p50/p95/p99 đúng cách

- **p50** mô tả publish trung vị, không phản ánh những outliers hiếm.
- **p95/p99** cho biết tail latency khi một phần nhỏ publishes gặp queueing, disk flush, GC hoặc replication slow paths.
- **Throughput** cho biết số publishes được xác nhận thành công theo thời gian; không được tính “attempts” thành “delivered” nếu NACK/returned/unknown còn tồn tại.
- **SLO** nên định nghĩa theo số message **được xác nhận hợp lệ** và mốc thời gian chính xác, ví dụ “p99 broker-confirm latency dưới ngưỡng X với payload Y, queue quorum N=3 và throughput Z”, thay vì “publish nhanh”.

## 8. Ví dụ Spring Boot: đo confirm latency đúng theo từng message

Ví dụ dùng Java 17+, Spring Boot 3.x và Spring AMQP 3.x. Nó minh họa một producer sử dụng quorum queue **trong môi trường lab** và Micrometer để ghi histograms theo **outcome có cardinality hữu hạn**. Kiểm tra tương thích API nếu sử dụng phiên bản khác.

### 8.1. Khai báo topology test có chủ đích

Với Spring Boot starter `spring-boot-starter-amqp` và `spring-boot-starter-actuator`, một file `src/main/java/example/performance/PerfTopology.java`:

```java
package example.performance;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
public class PerfTopology {
    public static final String EXCHANGE = "perf.orders.x";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "perf.orders.quorum.q";

    @Bean
    DirectExchange perfExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue perfQueue() {
        return QueueBuilder.durable(QUEUE).quorum().build();
    }

    @Bean
    Binding perfBinding(Queue perfQueue, DirectExchange perfExchange) {
        return BindingBuilder.bind(perfQueue)
                .to(perfExchange).with(ROUTING_KEY);
    }
}
```

Ở đây `QueueBuilder.durable(...).quorum()` thiết lập **queue type**, không đảm bảo mọi RabbitMQ cluster tự có ba voting members. Replica placement và số members thực tế phụ thuộc broker configuration, queue leader/membership và phiên bản RabbitMQ. Cần kiểm tra thay vì suy từ code. Việc khai báo/khởi tạo topology qua application trong ví dụ chỉ dành cho local; production nên dùng IaC/topology owner với quyền `configure` phù hợp, còn publisher runtime chỉ cần quyền write.

### 8.2. Correlated publisher với histogram latency

Tạo `src/main/java/example/performance/ConfirmedOrderPublisher.java`:

```java
package example.performance;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(ConfirmedOrderPublisher.class);

    private final RabbitTemplate rabbitTemplate;
    private final MeterRegistry registry;

    public ConfirmedOrderPublisher(
            RabbitTemplate rabbitTemplate, MeterRegistry registry) {
        this.rabbitTemplate = rabbitTemplate;
        this.registry = registry;
    }

    public enum Outcome {
        ACK, RETURNED, NACK, UNKNOWN
    }

    public record PublishResult(
            String eventId, String attemptId, Outcome outcome) {}

    public CompletableFuture<PublishResult> publishAsync(
            String eventId, String jsonBody) {
        // Caller/outbox sở hữu eventId và giữ nó khi retry cùng event.
        String attemptId = UUID.randomUUID().toString();
        long startedNanos = System.nanoTime();
        CorrelationData confirmation = new CorrelationData(attemptId);
        CompletableFuture<PublishResult> result = new CompletableFuture<>();

        // Đăng ký callback trước khi gửi để không bỏ lỡ confirm quá nhanh.
        confirmation.getFuture().whenComplete((confirm, error) -> {
            Outcome outcome;
            if (error != null || confirm == null) {
                outcome = Outcome.UNKNOWN;
            } else if (!confirm.isAck()) {
                outcome = Outcome.NACK;
            } else if (confirmation.getReturned() != null) {
                outcome = Outcome.RETURNED;
            } else {
                outcome = Outcome.ACK;
            }
            completeOnce(result, eventId, attemptId, outcome, startedNanos);
        });

        try {
            rabbitTemplate.convertAndSend(
                    PerfTopology.EXCHANGE,
                    PerfTopology.ROUTING_KEY,
                    jsonBody,
                    message -> {
                        message.getMessageProperties()
                                .setMessageId(eventId);
                        message.getMessageProperties()
                                .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        message.getMessageProperties()
                                .setContentType("application/json");
                        return message;
                    },
                    confirmation);
        } catch (AmqpException sendError) {
            // Lỗi sync không chứng minh broker chắc chắn chưa thấy message.
            completeOnce(result, eventId, attemptId,
                    Outcome.UNKNOWN, startedNanos);
            log.warn("rabbit.publish.send_error eventId={} attemptId={} errorType={}",
                    eventId, attemptId, sendError.getClass().getSimpleName());
        }

        return result;
    }

    private void completeOnce(
            CompletableFuture<PublishResult> future,
            String eventId, String attemptId,
            Outcome outcome, long startedNanos) {
        PublishResult value = new PublishResult(eventId, attemptId, outcome);
        if (!future.complete(value)) {
            return; // Tránh ghi hai lần nếu send exception và confirm đua nhau.
        }

        Timer.builder("rabbitmq.publisher.confirm.latency")
                .description("Time from publish attempt to confirm outcome")
                .tag("queue_type", "quorum")
                .tag("outcome", outcome.name().toLowerCase())
                .publishPercentileHistogram()
                .register(registry)
                .record(System.nanoTime() - startedNanos, TimeUnit.NANOSECONDS);

        log.info("rabbit.publish.outcome eventId={} attemptId={} outcome={}",
                eventId, attemptId, outcome);
    }
}
```

Các điểm quan trọng:

1. `eventId` là khóa logic để consumer chống trùng; `attemptId` là `CorrelationData.id` riêng cho **mỗi lần gửi**.
2. `System.nanoTime()` phù hợp đo elapsed duration trong một process; không dùng timestamp wall-clock làm latency đo trên cùng JVM.
3. `whenComplete(...)` có thể chạy trên thread khác. Callback này làm việc ngắn: ghi metric/log, **không chặn** bằng HTTP/DB hoặc `Thread.sleep`.
4. Outcome `UNKNOWN` được dùng thận trọng nếu thiếu confirm hoặc có lỗi đồng bộ; thực tế cần tách loại lỗi chi tiết cho runbook. Với timeout không có callback, lớp gọi phải áp dụng **deadline/scheduler riêng** và giữ trạng thái pending một cách bền vững.
5. `RETURNED` cần bật `mandatory`/`publisher-returns`, và phải kiểm tra implementation Spring AMQP version bảo đảm returned message gắn với `CorrelationData` trước khi future hoàn tất. Khi không dùng returns, ACK không chứng minh queue đã nhận.
6. Histogram chỉ có nhãn `queue_type` và `outcome`, **không** dùng mỗi `eventId`/`attemptId` làm metric tag vì gây cardinality rất lớn.
7. Đây là demo đo kết quả, **chưa** giới hạn in-flight confirms, chưa quản lý retry/outbox, TTL của pending futures hay publisher lifecycle; thêm các phần đó trước production.

Một ví dụ sử dụng trong controller hoặc service:

```java
String eventId = UUID.randomUUID().toString();
publisher.publishAsync(eventId, "{\"eventType\":\"OrderCreated\"}")
        .thenAccept(result -> {
            // Chỉ ghi nhận event published theo business contract
            // nếu outcome == ACK. RETURNED, NACK, UNKNOWN phải xử lý riêng.
            if (result.outcome() != ConfirmedOrderPublisher.Outcome.ACK) {
                log.warn("Publish chưa hoàn tất eventId={} outcome={}",
                        result.eventId(), result.outcome());
            }
        });
```

Đoạn gọi là mảnh code minh họa, cần imports/dependency và `publisher`/`log` do lớp chứa nó cung cấp. **Không** gọi `publishAsync(...).join()` trên mọi request thread nếu mục tiêu benchmark là gửi nhiều messages in-flight; làm thế có thể vô tình trở thành mô hình wait-per-message.

### 8.3. Diễn giải dữ liệu đo từ ví dụ

- Metric `rabbitmq.publisher.confirm.latency` đo từ lúc publisher chuẩn bị attempt tới khi future confirm hoàn thành hoặc lỗi đồng bộ được ghi nhận; tức có cả **client overhead**.
- Không gắn metric này với `consumer processing latency`.
- Những attempts **chưa có confirm và chưa timeout** chưa xuất hiện trong histogram; nếu bỏ qua chúng, p99 có thể trông rất tốt ngay khi broker treo. Phải giám sát **pending confirms, timeout/unknown count và in-flight age** song song.
- Khi so sánh các phiên bản hoặc queue types, cần tách các attempts theo outcome. Không trộn ACK với NACK/RETURNED rồi báo “p99 thành công”.
- Định nghĩa cả success rate và SLO deadline: ví dụ broker-confirm ACK trong giới hạn thời gian, **không returned**, dưới mức tải xác định.

## 9. Tính toán nhanh: latency, concurrency và throughput

### 9.1. Đợi confirm từng message giới hạn thông lượng

Giả sử một publisher thread gửi từng message rồi **chờ xong mới gửi tiếp**; độ trễ confirm trung bình giả định 15 ms:

```text
Throughput lý thuyết tối đa theo cửa sổ 1:
  ≈ 1 / 0,015 giây
  ≈ 66,7 confirmed messages/giây
```

Đây không phải benchmark của RabbitMQ; nó mô tả giới hạn khi client tự serialize công việc trên một luồng. Nếu broker nhanh hơn và nhiều publishers/channels làm việc song song, giới hạn sẽ khác.

### 9.2. Pipelining cải thiện khả năng sử dụng đường ghi

Theo Little's Law cho **giá trị trung bình trong trạng thái ổn định**, số message in-flight gần đúng:

\[
L \approx \lambda W
\]

Trong đó `L` là số publishes đang chờ confirm, `λ` là số confirm thành công/giây, `W` là thời gian trung bình từ gửi tới confirm tính bằng giây.

Ví dụ muốn đạt `5.000 confirm/giây` với `W = 20 ms`:

```text
L ≈ 5.000 × 0,020 = 100 outstanding publishes.
```

Nếu cửa sổ tối đa chỉ có `10` in-flight ở mức latency đó, throughput bị ràng buộc trên lý thuyết khoảng `10 / 0,020 = 500 confirmed messages/giây`, trước cả khi tính năng lực của broker. Đặt cửa sổ khoảng 100 hoặc cao hơn có thể giảm bottleneck do client, **không bảo đảm** broker thật sự đạt 5.000/s.

**Không thay `W` bằng p99 rồi áp dụng công thức như một định luật chính xác:** Little's Law sử dụng **giá trị trung bình** dưới các điều kiện phù hợp. Để chịu biến động p99, cần headroom và bộ điều khiển in-flight bounded, đồng thời thử tải thực tế.

### 9.3. Số replicas và chi phí bytes

Giả định một queue nhận `4.000 message/giây`, payload trung bình `2 KiB`:

```text
Logical ingress payload:
  4.000 × 2 KiB = 8.000 KiB/s ≈ 7,81 MiB/s

N = 3 (một bản trên mỗi member):
  Tổng payload bản sao theo mô hình thô ≈ 3 × 7,81 = 23,44 MiB/s

N = 5:
  Tổng payload bản sao theo mô hình thô ≈ 5 × 7,81 = 39,06 MiB/s
```

Đây chỉ là **ước tính bậc một về payload bytes có thể phải lưu trên các replicas**, không phải số IOPS, network throughput hay disk write rate chính xác. Cần tính thêm AMQP framing, log/metadata, filesystem, batching, replication protocol, GC, rebalancing, consumers và disk amplification thực tế.

Từ N=3 lên N=5 giúp tăng khả năng chịu lỗi thành viên theo majority từ 1 lên 2, nhưng cùng workload có thể tạo thêm network/disk work. **Không có cơ sở kết luận p99 chắc chắn tăng theo tỷ lệ 5/3**, vì quorum commit cần majority và hệ thống có batching, parallelism cùng những thành phần bottleneck khác.

### 9.4. Khi consumer chậm hơn publisher

Giả sử:

- Publisher xác nhận được `3.000 message/giây`.
- Consumer thực tế chỉ commit và ACK được `2.200 message/giây`.
- Chênh lệch kéo dài `15 phút`.

```text
Backlog growth ≈ (3.000 - 2.200) × (15 × 60)
               = 720.000 messages
```

Tăng số publisher threads lúc này có thể làm queue lớn nhanh hơn và đẩy p99 xấu đi do disk/resource pressure. Cần xét consumer concurrency, prefetch, DB throughput, retry, DLQ, storage capacity và chính sách giảm tải. **Publisher confirm ACK không có nghĩa downstream đã xử lý kịp.**

## 10. Thiết kế benchmark công bằng cho persistent, confirms và replicas

Để so sánh cấu hình, phải giữ nguyên các yếu tố ngoài biến đang thử nghiệm. Nếu đổi cả queue type, số replicas, số publisher connections và kích thước message trong cùng lần chạy, không thể quy kết p99 tăng do yếu tố nào.

### 10.1. Định nghĩa workload trước khi thử

Ghi một bản kế hoạch tối thiểu:

| Thuộc tính | Ví dụ dành cho lab | Vì sao quan trọng |
| --- | --- | --- |
| RabbitMQ / Erlang version | Pin cùng một cặp version trên tất cả lần thử. | Storage/queue semantics và performance có thể khác version. |
| Queue type | `classic` hoặc `quorum`, không trộn. | Đường lưu dữ liệu và replication khác nhau. |
| Số quorum members | `N=1, N=3, N=5` nếu cluster test đáp ứng. | Đo riêng ảnh hưởng replica factor. |
| Durable/persistent | Durable queue + persistent publish hoặc cấu hình classic transient có chủ đích. | Xác định reliability đang được đo. |
| Confirm strategy | None, wait-one, batch wait hoặc correlated async. | Biến lớn ảnh hưởng client throughput. |
| Message size | `1 KiB`, `8 KiB`, `64 KiB` làm các bộ thử riêng. | Băng thông/serialization/disk theo bytes. |
| Publisher concurrency | Số connections/channels/worker threads cụ thể. | Window và contention có thể thay đổi throughput. |
| In-flight limit | Ví dụ `64/128/256` pending confirms. | Tách client bottleneck khỏi broker saturation. |
| Consumer rate | Consumer nhanh, consumer chậm hoặc chủ động không consume. | Tách đường ghi khỏi backlog/read contention. |
| Payload/body | Dữ liệu test ổn định, schema tương tự giữa runs. | Tránh bias do nén, kích thước và content converter. |
| Placement | Node leader/replicas và cùng loại disks/AZs. | Network RTT/storage là biến rất lớn. |
| Thời lượng | Warm-up rồi steady-state, kiểm tra giai đoạn sau khi queue đã tích dữ liệu. | Không chọn duy nhất vài giây đẹp nhất. |

**Trục so sánh đúng:**

- **Classic durable queue:** so transient và persistent message khi các điều kiện còn lại giống nhau, ghi rõ độ bền khác nhau.
- **Cùng classic persistent workload:** so không chờ confirm, wait-one, batch và async; báo **send-call rate** riêng với **confirmed rate**.
- **Quorum queue cùng payload/confirm policy:** so N=1/N=3/N=5, kiểm tra members/leader đúng; không coi việc thêm RabbitMQ node là đã tăng replica factor.
- **Cùng N=3:** so storage/network placements hoặc disk class, giữ load và số workers như nhau.

Không tạo “một đồ thị transient classic vs persistent quorum N=5” rồi kết luận riêng tính năng `persistent` làm tăng latency bao nhiêu: bạn đã thay **nhiều biến** cùng lúc.

### 10.2. Định nghĩa các metrics để ghi

| Metric | Thu thập ở đâu | Cách đọc |
| --- | --- | --- |
| `publish_attempts_per_second` | Publisher application/load generator. | Tổng attempts, gồm cả retry và lỗi. |
| `broker_confirmed_per_second` | CorrelationData/future/confirm listener. | ACK hợp lệ, không returned khi contract yêu cầu routing. |
| `publish_confirm_latency_ms` p50/p95/p99 | Publisher, `nanoTime` trước send đến confirm. | Tail latency của broker-accept path. |
| `confirm_nack_rate` / `unknown_rate` | Publisher outcome ledger/metrics. | Không thể coi attempts này là successful. |
| `inflight_confirms` và tuổi in-flight lớn nhất | Publisher outstanding map/window. | Phát hiện broker kẹt mà histogram ACK vẫn đẹp. |
| `messages_ready` / `messages_unacknowledged` | RabbitMQ Management API/Prometheus hoặc CLI. | Backlog và pending deliveries, không phải business completion. |
| `consumer_processed_per_second` và business p99 | Consumer/DB, metrics ứng dụng. | Tốc độ công việc thực sự hoàn tất. |
| CPU, heap/GC, disk latency, network bytes | Node broker, OS và client. | Xác định resource bottleneck. |
| Quorum leader/members và replication health | Broker queue status/version tooling. | Kiểm chứng đúng topology đang benchmark. |
| Error rates, redelivery, DLQ | Broker + application. | Độ tin cậy có bị đánh đổi để đạt TPS hay không? |

Một metric `publish_attempts_per_second` cao không tương đương `broker_confirmed_per_second` cao nếu client bỏ qua NACK, returned hoặc unknown. Một tiêu chí đo công bằng là **số sự kiện logic được broker xác nhận hợp lệ trên mỗi giây**, không chỉ số lần gọi `convertAndSend`.

### 10.3. Thứ tự thực hiện

1. Chuẩn bị cluster/broker test **không dùng chung** với workload người khác, data volumes riêng và quyền phù hợp.
2. Kiểm tra RabbitMQ/Erlang version, queue type, actual quorum members, leader, exchange/binding và delivery mode.
3. Khởi động publisher/consumer test với một baseline nhẹ; xác minh confirms, returns, DLQ và business result đều chính xác.
4. Làm warm-up hợp lý, bỏ số đo của giai đoạn startup khi cần, nhưng vẫn giữ riêng số liệu về cold start/catch-up.
5. Chạy từng mức offered load tăng dần trong khoảng thời gian đủ đại diện; ghi số successful confirms và errors.
6. Quan sát khi throughput **không tăng tiếp**, trong khi p99, pending confirms hoặc resource utilization tăng.
7. Lặp lại với cùng input/placement để đánh giá mức biến động; không chọn duy nhất lần nhanh nhất.
8. Với mỗi config, ghi thêm test **một member lỗi** và khi phục hồi/catch-up trong cluster test nếu HA là yêu cầu.
9. Khi kết thúc, đóng clients, thu dọn test queues theo runbook, bảo đảm không để backlog hoặc tài nguyên rơi vào production.

### 10.4. Công cụ và CLI quan sát

Nếu phiên bản RabbitMQ cung cấp các trường tương ứng, trên broker lab:

```bash
rabbitmq-diagnostics status
rabbitmqctl cluster_status

# Quan sát queue type và backlog; kiểm tra field names qua help
# vì các bản RabbitMQ khác nhau có thể có biến thể CLI.
rabbitmqctl list_queues -p perf \
  name type durable messages_ready messages_unacknowledged

# Kiểm tra cú pháp và replica/leader của quorum queue
# trước khi chạy lệnh thật ở bản broker đang dùng.
rabbitmq-queues help quorum_status
rabbitmq-queues quorum_status -p perf perf.orders.quorum.q
```

Cấu hình `-p perf` chỉ có ý nghĩa nếu vhost `perf` đã tồn tại; file `application.yml` ở ví dụ trước mặc định có thể dùng vhost `/`, nên **không trộn** các kết quả mà chưa đồng nhất vhost. Tooling, option names và trường dữ liệu cần được xác minh qua `help` hoặc Management API của chính phiên bản triển khai. Các lệnh này chỉ quan sát, không tạo vhost hoặc queue.

Nếu dùng RabbitMQ PerfTest hoặc một load generator khác, kiểm tra công cụ đó có sẵn và version được hỗ trợ. Cấu hình rõ publish confirms, message persistence, queue type, connection/channel count, rate và message size; không dựa vào default không được ghi lại. Đặc biệt, **đừng cho generator tự đổi topology giữa runs** khi định so sánh một biến khác.

### 10.5. Mẫu bảng kết quả

Điền số liệu **đo thực tế**, không dùng các số bên dưới như kết quả benchmark sẵn có:

| Scenario | Queue/replicas | Delivery mode | Confirm strategy | Confirmed/s | p50/p95/p99 | Timeout/NACK/returned | Disk/network |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | Classic | Persistent | Sequential | *Điền sau test* | *Điền sau test* | *Điền sau test* | *Điền sau test* |
| S2 | Classic | Persistent | Async bounded | *Điền sau test* | *Điền sau test* | *Điền sau test* | *Điền sau test* |
| S3 | Quorum N=3 | Persistent semantics | Async bounded | *Điền sau test* | *Điền sau test* | *Điền sau test* | *Điền sau test* |
| S4 | Quorum N=5 | Persistent semantics | Async bounded | *Điền sau test* | *Điền sau test* | *Điền sau test* | *Điền sau test* |

Không so sánh S1 và S4 để kết luận “chỉ persistence làm chậm bao nhiêu”, vì S4 còn đổi queue type, replication và confirm strategy.

## 11. Tối ưu hiệu năng nhưng giữ nguyên mục tiêu reliability

Khi một cấu hình không đạt SLO, xử lý theo thứ tự:

1. **Cố định bảo đảm yêu cầu:** queue type, durable/persistent semantics, số voting members, publisher confirms, DLQ, consumer ACK/idempotency. Không tắt từng bảo đảm chỉ để làm đẹp benchmark.
2. **Xác nhận vấn đề nằm ở đâu:** client send path, confirm latency, broker storage/replication, downstream consumer hay backlog.
3. **Giảm client-side serialization:** chuyển từ wait-one sang async confirms có bounded in-flight nếu client đang bị RTT giới hạn.
4. **Kiểm soát concurrency:** tăng dần số publishers/channels hoặc in-flight, đo p99 và pending; dừng khi throughput không tăng hoặc error rate xấu.
5. **Cân bằng leader và tài nguyên:** kiểm tra hot queues/hot nodes, CPU/GC, disks và network; phân bố workload theo topology đúng.
6. **Tối ưu payload:** giảm kích thước event hợp lý, tránh gửi file/binary quá lớn qua queue thường khi có object store/reference phù hợp.
7. **Giảm contention storage:** dùng disk có latency/IOPS phù hợp; tránh snapshot/backup nặng ngay trên queue leader lúc peak nếu kiến trúc cho phép.
8. **Cải thiện consumer:** prefetch/concurrency/DB để tránh backlog và redelivery; không chỉ tối ưu publisher rồi tăng áp lực lên queues.
9. **Đánh giá replica factor theo nhu cầu chịu lỗi:** chọn N=3/N=5 dựa trên SLO/failure domains, không tăng hoặc giảm replicas chỉ vì một biểu đồ TPS.
10. **Thử lỗi thật:** mất một voting member, reconnect, confirm timeout, disk alarm và backlog catch-up trong staging, đo cả availability lẫn p99.

### Những “tối ưu” dễ làm sai ngữ nghĩa

| Thao tác | Vì sao dễ thấy nhanh hơn | Rủi ro |
| --- | --- | --- |
| Tắt publisher confirms | Không đợi broker ACK cho publish. | Không biết publish đã được broker chấp nhận hay chưa khi connection lỗi. |
| Đổi persistent → transient | Bớt phần yêu cầu lưu bền ở queue type hỗ trợ. | Message có thể mất sau restart/crash theo semantics transient. |
| Đổi quorum N=3 → queue classic đơn | Bỏ replication/consensus path. | Mất mục tiêu chịu lỗi node của quorum queue. |
| Giảm N=3 → N=2 | Giảm một bản sao và có thể giảm write overhead. | Majority 2/2, **không chịu được một lỗi member**. |
| Tăng in-flight vô hạn | Tạm thời tăng số lệnh gửi trong flight. | OOM client, pending confirmations lớn, timeout storm và p99 xấu. |
| ACK consumer trước DB commit | Queue giảm unacked nhanh. | Nếu process chết sau ACK trước commit, có thể mất side effect nghiệp vụ. |
| Bỏ DLQ/retry budget | Ít overhead ở happy path. | Poison message làm retry vô hạn hoặc mất đường điều tra. |
| Giảm disk free margin/disable alarms | Broker tiếp tục nhận messages lúc gần đầy đĩa. | Tăng nguy cơ lỗi lưu trữ và mất khả năng phục vụ. |

Không có “cấu hình miễn phí” vừa tối thiểu latency, vừa tối đa throughput, durability và availability trong mọi điều kiện. Bản thiết kế tốt **tối ưu bên trong ranh giới reliability đã được thống nhất**.

## 12. Backpressure: giữ pending confirms trong giới hạn

Một publisher dùng asynchronous confirms có thể tạo nhiều lần gửi chưa được xác nhận. Nếu broker bị chậm vì disk/replication, số pending tăng trong khi histogram **chỉ thu kết quả của các publish đã xong**, có thể tạo cảm giác hệ thống vẫn khỏe.

### Quy tắc điều khiển cửa sổ

```text
Khi pending_confirms < MAX_IN_FLIGHT:
    nhận/gửi thêm một publish attempt
    cấp một slot pending cho attempt đó

Khi publish được confirm ACK/NACK/returned:
    ghi outcome và latency
    giải phóng đúng slot pending

Khi timeout hoặc connection lỗi:
    phân loại outcome unknown
    giữ logical event trong outbox để đối soát/retry
    xử lý giải phóng slot theo chính sách timeout rõ ràng

Khi pending >= MAX_IN_FLIGHT:
    backpressure lên nguồn hoặc tạm ngừng nhận work mới
    KHÔNG queue vô hạn trong RAM
```

Đây là pseudocode. Khi hiện thực bằng `Semaphore`, `CompletableFuture` hoặc outstanding map, cần bảo đảm một slot được giải phóng **đúng một lần** dù send exception, timeout và late confirm có thể xảy ra gần nhau. Không xử lý blocking DB/HTTP ở callback xác nhận của RabbitMQ; đưa công việc dài sang executor có kiểm soát, giữ callback nhẹ.

### Deadline không phải bằng chứng message chưa được nhận

Nếu callback chưa đến sau `5 giây`:

- Có thể broker chưa nhận, đã nhận nhưng confirm thất lạc, queue đang chịu disk/replication pressure hoặc connection đã ngắt.
- Khi retry cùng logical event ID, phải có **consumer idempotency**.
- Không được xóa outbox event chỉ vì “đã gọi gửi”; chỉ đánh dấu published khi có confirm hợp lệ theo contract.
- Không để event pending vô hạn: có timeout policy, cảnh báo và đối soát trạng thái.

Đối với ứng dụng Spring AMQP production, quản lý reconnect và topology change phải phối hợp với bounded in-flight và producer lifecycle. Nếu endpoint A mất, client có thể kết nối tới node khác của cluster; **đường publish và confirms đang chờ** vẫn cần chiến lược phục hồi riêng.

## 13. Phân tích nguyên nhân khi confirm p99 tăng

### 13.1. Quan sát đúng sự khác biệt trước–sau

Khi có alert “confirm p99 vượt ngưỡng”, ghi rõ:

- Service, RabbitMQ cluster/vhost, exchange, routing key, queue type và số queue được route.
- Mốc bắt đầu/sau sự cố, version ứng dụng và broker, có deploy/leader rebalance/backup gần đó không?
- Offered load, confirmed rate, số pending confirms và các loại outcome.
- Message payload size distribution, số publisher channels/connections.
- Queue backlog, consumer rate, disk/memory alarms và tình trạng quorum members.
- Vùng mạng của publisher, vị trí leader/replicas và inter-node RTT.

Không chỉ nhìn `rabbit.publish.confirm_ack` trung bình: nhiều publishes pending có thể **chưa được tính vào latency histogram**, trong khi client đã bắt đầu timeout.

### 13.2. Bảng chẩn đoán

| Triệu chứng | Giả thuyết cần kiểm tra | Hành động phù hợp |
| --- | --- | --- |
| Send-call nhanh, confirm p99 cao | Storage/replication/queue scheduling/RTT là phần lớn thời gian chờ. | Đo disk latency, replica health, network và pending confirms. |
| Send-call cũng tăng mạnh | Client serialization, network buffer, connection/channel contention hoặc backpressure. | Profiling JVM, CPU/GC, thread dumps và connection metrics. |
| N=5 p99 cao hơn N=3 | Thêm member/network/disk load, majority path khác. | Kiểm tra actual queue members, placement, leader, disk và RTT; so workload giống nhau. |
| N=3 nhưng chỉ còn 1 member online | Quorum queue mất majority. | Khôi phục member/network theo playbook; đừng cố ép publish thành công bằng timeout dài hơn. |
| Confirm ACK nhưng message không có ở queue đích | Không có binding/mandatory return hoặc topology sai. | Bật returns, kiểm tra exchange/routing/binding và queue type. |
| Confirm timeout đột ngột sau thay node | Leader election, replica catch-up hoặc client reconnect. | Kiểm tra cluster/quorum status và historical events; retry với event ID ổn định. |
| Throughput tăng nhưng p99 xấu và pending tăng | In-flight quá lớn, hệ thống đã vượt điểm bão hòa. | Giảm concurrency/limit, backpressure và đo lại steady-state. |
| CPU broker thấp nhưng confirm chậm | Disk latency, network link hoặc lock/contention khác là bottleneck. | Quan sát IO wait, disk queues, RTT, connection scheduling. |
| Queue ready tăng đều | Consumer thấp hơn publisher, retries hoặc downstream DB chậm. | Đo consumer commit/s, redelivery, DLQ; không chỉ tăng producers. |
| Thỉnh thoảng p99 vọt cao sau backup | Snapshot hoặc storage share contention. | So sánh thời điểm disk IO với latency; điều chỉnh lịch/cơ chế backup. |
| Broker disk alarm | Broker áp dụng flow control/chặn publish theo cơ chế tài nguyên. | Giải phóng dung lượng hợp lệ, giảm ingest, xử lý backlog/capacity. |
| Persisted queue nhưng mất message sau crash | Confirms/delivery mode/queue type chưa đúng hoặc publish chưa được xác nhận; có thể là lỗi lưu trữ nghiêm trọng. | Kiểm tra bằng chứng confirms, logs, retention, storage và incident playbook; không kết luận từ một setting. |
| Consumer nhận trùng sau failover | ACK chưa đến broker hoặc producer retry sau unknown confirm. | Durable idempotency, outbox, dedup keys, phân tích retry windows. |
| Độ trễ từ OrderCreated đến InventoryReserved tăng, confirm bình thường | Bị queueing hoặc consumer/DB chậm. | Đo ready/unacked và end-to-end transaction, không tối ưu publisher sai chỗ. |
| Latency histogram thấp nhưng failures tăng | Chỉ đo ACK thành công, bỏ qua pending/NACK/unknown. | Theo dõi cả outcome rates, timeout và outstanding age. |

### 13.3. Runbook sáu bước

1. **Xác nhận tính đúng của số đo:** metric có tính từ publish attempt tới confirm chưa, có đủ mẫu p99, có lọc ACK vs returned/timeout không?
2. **Tách nút cổ chai:** đo send-call latency, confirm latency, end-to-end latency và backlog cùng một cửa sổ.
3. **Kiểm tra topology:** queue type, durable/persistent semantics, actual quorum members/leader và routing bindings có đúng lần chạy ban đầu không?
4. **Kiểm tra tài nguyên:** disk IO, CPU/GC, memory/disk alarms, network retransmissions, inter-node RTT, queue leader distribution và consumer rate.
5. **Can thiệp có giới hạn:** giảm offered load nếu cần để bảo vệ durability; tăng/tune bounded in-flight hoặc capacity theo nguyên nhân đã xác định.
6. **Xác minh lại:** so p50/p95/p99, confirmed/s, pending, NACK/returned/unknown và resilience khi mất một replica, không chỉ một chỉ số throughput.

Nếu production đang có disk alarm hoặc mất majority, đây là **sự cố availability/reliability**, không phải chỉ một bài toán tối ưu throughput. Dừng những phép thử tải không kiểm soát và ưu tiên khôi phục queue theo playbook hiện hành.

## 14. Ma trận kiểm thử hiệu năng và độ tin cậy

Chỉ thực hiện các ca cố ý tắt node, làm chậm disk, ngắt network hoặc tạo backlog lớn trong một cụm **lab/staging cô lập** có dữ liệu giả. Không gây disk alarm hoặc network partition trên broker production/dùng chung.

| Ca | Cấu hình/hành động | Điều cần chứng minh |
| --- | --- | --- |
| **T1 — Baseline classic transient** | Classic queue test, non-persistent message, workload cố định. | Ghi send-call throughput, xác định ranh giới không đảm bảo durability; không so trực tiếp với quorum để quy lỗi persistent. |
| **T2 — Classic persistent** | Cùng classic queue durable, message delivery mode persistent. | Confirm/throughput/latency khác T1 thế nào với điều kiện đo tương đương? |
| **T3 — Sequential confirms** | Mỗi message chờ ACK trước khi gửi tiếp. | Nhận diện giới hạn RTT/confirm của client, không nhầm với broker max capacity. |
| **T4 — Batch confirms** | Gửi nhiều messages rồi chờ một nhóm confirm phù hợp API. | Tăng confirmed/s hay không, batch tail latency và cách xử lý NACK riêng. |
| **T5 — Async correlated** | Nhiều in-flight, correlation ID theo attempt, giới hạn cửa sổ. | Đo confirmed/s và p99 theo từng publish, không mất follow-up unknown/returned. |
| **T6 — In-flight sweep** | Thử giới hạn `16, 64, 128, 256`. | Tìm điểm throughput ổn định trước khi pending/GC/p99 tăng vọt. |
| **T7 — Quorum N=1** | Quorum queue một member trong lab, persistent/confirm như các ca sau. | Baseline queue type quorum, không có khả năng chịu lỗi member. |
| **T8 — Quorum N=3** | Ba members, leader/replicas trên storage/network tương thích. | Majority 2/3 và số liệu throughput/p99 under load. |
| **T9 — Quorum N=5** | Năm members, cùng message size/offered load/confirm policy. | Majority 3/5, thêm replication cost và khả năng chịu hai lỗi members. |
| **T10 — Slow replica** | Trong lab, làm chậm một member của quorum N=3/5. | Phân biệt một member chậm với majority bị chậm; đo p99 và catch-up. |
| **T11 — Lose leader** | Dừng leader trong cluster test có đủ members còn lại. | Leader election, client reconnect, confirm outcome unknown và business idempotency. |
| **T12 — Lose majority** | Chỉ trong cluster lab, mô phỏng mất đa số members. | Nhận diện queue không thể commit bình thường; timeout dài không “sửa” majority. |
| **T13 — Storage pressure** | Thay đổi disk class/workload contention trong lab. | Tác động tới p95/p99, disk IO và publisher-confirm latency. |
| **T14 — Message size sweep** | `1 KiB` → `8 KiB` → `64 KiB`, giữ nguyên queue/confirm strategy. | Xác định bottleneck theo bytes/s vs messages/s. |
| **T15 — Routing failure** | Mandatory publish đến exchange không có binding. | Returned và confirm ACK có thể cùng xảy ra; không tính là delivery thành công. |
| **T16 — Consumer slowdown** | Giảm consumer throughput/DB capacity. | Queue backlog tăng dù confirm còn hoạt động; độ trễ business khác confirm. |
| **T17 — Client restart** | Restart publisher có pending confirms trong lab. | Nhận diện unknown outcomes, retry cùng event ID, consumer không lặp side effects. |
| **T18 — Long-running steady-state** | Chạy workload đủ lâu, quan sát retention/disk/GC và periodic tasks. | p99 và errors không chỉ đẹp ở warm-up/cold cache. |

### Bộ dữ liệu báo cáo sau mỗi ca

```text
Scenario ID:
RabbitMQ version / Erlang version:
Queue type / durable / delivery mode:
Actual quorum members / leader / placement:
Publisher concurrency / outstanding max:
Confirm mode / mandatory returns:
Message size (p50/p95/max) / offered rate:
Confirmed ACK/s / NACK/s / returned/s / unknown/s:
Confirm latency p50 / p95 / p99 (ms):
Client send-call latency p50 / p99 (ms):
In-flight max / age of oldest pending:
Ready / unacked / consumer committed/s:
Broker disk IO / CPU / network / alarms:
Fault injection performed (if any):
End-to-end business outcome / duplicate counts:
```

Không ghi credentials, Erlang cookie, internal host secrets hoặc payload nghiệp vụ nhạy cảm trong báo cáo test. Với metrics Prometheus, **không** dùng message ID/attempt ID làm label; các ID cá thể nên nằm trong structured logs/traces hoặc ledger có quyền truy cập phù hợp.

## 15. Lỗi diễn giải số liệu và cách tránh

### 15.1. “Năm replicas làm chậm hơn ba lần”

Nhận xét thường dựa trên việc tổng số bytes lưu trữ lớn hơn. Nhưng đường xác nhận của quorum queue phụ thuộc majority, parallel replication, network, disk, queue leader và batch behavior. **Có thể đo thấy p99 tăng hoặc giảm** tùy tải và placement; không thể suy ra hệ số chính xác từ số bản sao.

Điều có thể nói chắc về cấu hình majority: N=3 chịu được tối đa một member không khả dụng khi các điều kiện khác cho phép; N=5 chịu tối đa hai. Phần latency/throughput phải **đo** trên hệ thống dự kiến.

### 15.2. “Tắt confirm giúp RabbitMQ chạy nhanh gấp nhiều lần”

Số lượng `convertAndSend` trả về mỗi giây có thể tăng vì client không đợi xác nhận. Nhưng bạn đã đổi định nghĩa “thành công” từ **broker confirmed** sang **client invoked send call**. Nếu cần reliability, đây không phải tối ưu tương đương. Giữ confirm và tối ưu chiến lược **asynchronous correlated** trước khi chấp nhận thay đổi bảo đảm.

### 15.3. “Persistent làm disk fsync cho từng message”

Persistent yêu cầu cơ chế durability theo queue type, còn cách RabbitMQ batching/ghi log/flush phụ thuộc implementation/version. Không xây một mô hình latency “mỗi message = một fsync + 2 network RTT” như định luật. Hãy đo disk latency, confirm timing và workload thật, giữ rõ queue type.

### 15.4. “Confirm ACK là người dùng đã nhận đơn”

Confirm ACK chỉ thuộc ranh giới broker publish. Một queue có thể giữ event đã được xác nhận nhưng consumer đang mất kết nối hoặc DB đích lỗi. Muốn chứng minh nghiệp vụ, cần consumer transaction, status record, idempotency và monitoring end-to-end.

### 15.5. “P99 tốt tức là hệ thống không vấn đề”

Nếu hệ thống chỉ ghi histogram cho các confirms đã đến, khi broker treo các messages pending có thể **không nằm trong thống kê latency**. Cần nhìn cả outstanding age, timeout/error rate, confirmed throughput và logical event backlog. P99 cũng cần đủ mẫu; với một đợt test vài chục publishes, một percentile 99 không đáng tin để đưa ra kết luận capacity.

## 16. Bài tập thực hành

### Bài A — Hai phép đo tưởng giống nhau

Trong RabbitMQ lab riêng, dùng cùng một publisher Java:

1. Gửi 1.000 events kích thước 1 KiB với send-call timer. Ghi số calls/s và thời gian method trả về.
2. Bật correlated confirms, theo dõi `CorrelationData` và ghi ACK/NACK/returned/unknown theo từng attempt.
3. Đo **confirm latency** từ trước lúc gọi gửi tới lúc nhận future kết quả.
4. Tính tỷ lệ success thực, số pending lớn nhất và so sánh hai loại latency.

**Câu hỏi cần giải thích:** Vì sao số send calls/s ở bước 1 không thể dùng như “RabbitMQ accepted messages/s” nếu không có xác nhận broker? Nếu lời gọi gửi bị lỗi hoặc kết nối đứt, bạn sẽ xử lý unknown publish outcomes thế nào?

### Bài B — So sánh classic persistent và non-persistent

Chuẩn bị một classic queue test phù hợp với phiên bản RabbitMQ, giữ exchange/binding, payload, consumer và publisher concurrency giống nhau. Chạy hai kịch bản với delivery mode khác nhau và **cùng chiến lược confirm** để có baseline. Báo cáo:

- Confirmed/s và p50/p95/p99 confirm latency.
- Disk IO, queue ready/unacked, số retries.
- Chính sách durability chấp nhận được của mỗi kịch bản.

Không khởi động lại broker có dữ liệu thật để “chứng minh mất message” và không suy từ kết quả classic transient rằng quorum queue có cùng đường ghi.

### Bài C — So sánh quorum N=3 với N=5

Chỉ dùng cluster test đủ năm nodes/failure domains. Provision một quorum queue có ba members, xác minh leader/members và benchmark. Sau đó tạo hoặc di chuyển sang một quorum queue tương đương có năm members **theo tooling RabbitMQ version hỗ trợ**; đợi replica ổn định, giữ workload/producer/consumer conditions tương đương.

Ghi:

1. Actual membership và majority tại mỗi lần đo.
2. Confirmed/s và p99 với cùng offered load.
3. Bytes/s inter-node, disk utilization của từng member.
4. Độ trễ khi có một member chậm trong cluster lab.
5. Khả năng chịu lỗi lý thuyết và kết quả failover quan sát được.

**Không chạy thay đổi queue membership cùng lúc với benchmark** rồi quy kết mọi biến động cho replica count: quá trình catch-up/reconfiguration tự nó tạo thêm tải. Cần phân biệt một phép thử steady-state với một phép thử rolling membership change.

### Bài D — Tìm điểm bão hòa in-flight confirms

Với quorum queue N=3 trong lab, tăng giới hạn publishes in-flight tuần tự `16 → 64 → 128 → 256`. Ở mỗi mức, ghi:

- Confirmed throughput (không chỉ gửi attempts).
- p50/p95/p99 latency và pending confirm age.
- CPU/GC ở publisher, RAM và disk/network của broker.
- Unknown/timeout/NACK/returned rate.

Vẽ bảng hoặc đồ thị confirmed/s và p99 theo giới hạn in-flight. Chọn một mức có **headroom** thay vì mức tạo ra con số TPS lớn nhất nhưng p99/timeout tăng dốc.

### Bài E — Thử mất connection và chống trùng

Trong cluster test, phát một event có `eventId` bền vững và cố ý ngắt kết nối publisher trong lúc chưa nhận confirm. Khi hồi phục:

1. Ghi outcome **unknown** của attempt đầu.
2. Retry cùng logical event ID, tạo `CorrelationData.id` mới.
3. Dùng một consumer có `processed_event(eventId)` unique constraint trong transaction để ngăn side effect trùng.
4. Kiểm tra số business commits cuối cùng và so với số lần nhận message.

**Mục tiêu:** chỉ ra vì sao confirms giúp biết broker xử lý một lần gửi nhưng không tạo exactly-once business side effect.

### Bài F — Capacity và queue backlog

Với offered load `3.000/s`, consumer commit `2.200/s` và payload `2 KiB`:

1. Tính backlog sau 15, 30 và 60 phút (giả định các tốc độ giữ nguyên).
2. Ước lượng payload bytes trước overhead/replication, rồi đề xuất ngưỡng disk margin.
3. Giả sử consumer được cải thiện lên `4.000/s` khi publisher vẫn tạo `3.000/s`. Tính tốc độ xả backlog ròng và thời gian để backlog sau 60 phút về 0.
4. Đề xuất policy/backpressure nếu disk gần đầy, không dùng `drop-head` cho event bắt buộc không mất.
5. So sánh thời gian publisher confirm với thời gian business completion trong thời gian backlog lớn.

## 17. Checklist production: nhanh hơn nhưng vẫn đáng tin cậy

### Xác định bảo đảm và topology

- [ ] Đã định nghĩa RPO/RTO và loại mất dữ liệu nào được chấp nhận theo nghiệp vụ.
- [ ] Ghi rõ classic/quorum/stream và RabbitMQ/Erlang version của queue benchmark.
- [ ] Phân biệt durable resource, message persistence, confirms, consumer ACK và replication.
- [ ] Với quorum queues, actual N, leader, voting members, AZs và majority được xác minh.
- [ ] Không tăng/giảm replica factor chỉ dựa trên số broker nodes hoặc TPS.
- [ ] Đã đánh giá storage class, disk latency, network RTT và failure domains.

### Đo latency và throughput

- [ ] Sử dụng cùng mốc đo cho các cấu hình: send-call hoặc broker confirm, không trộn.
- [ ] Confirm outcome phân biệt ACK, NACK, returned, timeout/unknown và lỗi gửi.
- [ ] Có histogram p50/p95/p99 với đủ mẫu và thời gian chạy đại diện.
- [ ] Đo successful confirmed/s, không chỉ publish attempts/s.
- [ ] Theo dõi số pending confirms, tuổi pending lớn nhất và timeout rate.
- [ ] Benchmark ghi offered rate, payload size distribution, concurrency và in-flight limit.
- [ ] So sánh từng biến một; các lần thử khác nhau giữ workload/topology đủ tương đồng.
- [ ] Thử dưới tải steady-state, backlog và failover, không chỉ đo lúc queue rỗng.

### Spring AMQP và reliability

- [ ] Dùng `publisher-confirm-type: correlated` khi cần xác nhận theo từng attempt.
- [ ] Dùng `mandatory`/returns hoặc cơ chế định tuyến phù hợp khi cần biết message không có binding.
- [ ] Giữ logical `eventId` xuyên retries; `CorrelationData.id` riêng cho mỗi lần gửi.
- [ ] Không chặn callback confirms bằng DB/HTTP/logic nặng.
- [ ] Có bounded pending confirms và cơ chế timeout/cleanup tránh leak bộ nhớ.
- [ ] Unknown outcome không bị đánh dấu “chắc chắn thất bại”; retry có dedup ở consumer.
- [ ] Consumer ACK sau điểm xử lý bền vững, dùng idempotency/transaction/outbox khi cần.
- [ ] Không coi confirm ACK là consumer finished hoặc DB committed.

### Vận hành và cảnh báo

- [ ] Monitoring có confirm latency, throughput, unknown/NACK/return, ready/unacked và DLQ.
- [ ] Có disk/CPU/memory/GC/network/replication metrics theo từng node.
- [ ] Không đặt `eventId`/`attemptId` làm label Prometheus cardinality cao.
- [ ] Có runbook khi disk alarm, leader election, mất majority hoặc callback confirm chậm.
- [ ] Thử phục hồi một node/connection trong lab, kiểm tra duplicate và p99 sau failover.
- [ ] Có capacity headroom, chính sách giảm tải và kế hoạch nâng cấp/version compatibility.
- [ ] Đã ghi điều kiện tối ưu được duyệt, không âm thầm tắt persistence/confirms để “giảm latency”.

## 18. Câu hỏi tự đánh giá

1. Một durable queue có tự đảm bảo mọi non-persistent message vẫn tồn tại sau restart không?
2. `delivery_mode=2` có ý nghĩa gì với classic queue? Có thể dùng nó để biến quorum queue thành in-memory queue không?
3. Publisher confirm ACK cho biết điều gì? Nó có chứng minh consumer đã ACK hay DB đã commit không?
4. Tại sao một message có thể được confirm ACK nhưng vẫn bị returned khi `mandatory=true`?
5. Vì sao send-call latency không thể đem so trực tiếp với publisher-confirm latency?
6. Cần phân biệt `CorrelationData.id` với `messageId` như thế nào nếu publisher retry?
7. Tại sao wait-one-confirm-per-message có thể giới hạn thông lượng khi RTT/confirm latency cao?
8. Với confirm trung bình 20 ms và window 10, giới hạn theo mô hình Little's Law khoảng bao nhiêu confirmations/giây, chưa xét broker bottleneck?
9. Nếu muốn đạt 5.000 confirms/s với mean confirm latency 20 ms, số in-flight trung bình gần đúng là bao nhiêu?
10. Có phải mỗi persistent message tương ứng chính xác một lần `fsync` không? Vì sao?
11. Majority của quorum queues N=3 và N=5 lần lượt là bao nhiêu?
12. Một quorum queue có năm voting members có thể chịu mấy member không khả dụng mà vẫn đạt majority?
13. Vì sao thêm một broker node vào cluster không tự làm mọi queue có thêm replica?
14. Một replica chậm có nhất thiết khiến mỗi commit phải chờ replica đó không? Cần kiểm tra điều kiện nào?
15. Vì sao N=5 tạo nhiều disk/network work hơn N=3 nhưng p99 không thể ước lượng bằng tỷ lệ 5/3 một cách máy móc?
16. Những thành phần nào có thể làm publisher-confirm p99 tăng: disk, network, leader contention hay client callback?
17. Vì sao p99 của ACK confirms có thể rất đẹp trong lúc số pending confirms đang tăng mạnh?
18. Khi broker confirm timeout, có thể khẳng định message chưa được broker chấp nhận không?
19. Tại sao consumer cần idempotency khi publisher retry sau outcome unknown?
20. Khi producer 3.000/s còn consumer chỉ xử lý 2.200/s, backlog tăng bao nhiêu sau 15 phút?
21. Một benchmark giữa classic transient và quorum N=5 cho phép kết luận chính xác chi phí của riêng persistent message không?
22. Khi benchmark, tại sao phải ghi nhận queue leader, replicas, payload size, confirms và offered load?
23. Nếu queue ready tăng nhưng publisher confirm còn nhanh, nên tối ưu publisher trước hay kiểm tra downstream capacity?
24. Trong một phiên chạy có NACK/returned/timeout, “successful throughput” nên được tính theo attempts hay theo confirms hợp lệ?
25. Tối ưu nào có thể làm chỉ số latency đẹp hơn nhưng **thực chất làm giảm độ bền dữ liệu**?

**Tiêu chí hoàn thành:** người học giải thích được vì sao persistent storage, publisher confirms và quorum replication tạo các đường ghi/xác nhận với chi phí khác nhau; phân biệt send-call latency, confirm latency và end-to-end business latency; đo được confirmed throughput cùng p50/p95/p99, pending, returns và errors; dùng Spring AMQP correlated confirms để theo dõi từng publish attempt; và lựa chọn số replicas, in-flight budget, disk/network capacity theo mục tiêu availability/durability đã đặt. Một kết quả tối ưu chỉ có giá trị khi **đạt hiệu năng mong muốn mà không che giấu NACK/unknown, mất quorum, message loss hoặc duplicate business side effect**.
