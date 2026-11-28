# Kiểm thử cụm mất node và kiểm chứng giới hạn bảo đảm dữ liệu

> **Chương:** Kiểm thử  
> **Phạm vi:** RabbitMQ cluster với Java/Spring AMQP; thử mất follower, leader, đa số replica, network partition, kết nối producer/consumer và storage; xác minh bảo đảm dữ liệu qua publisher confirms, ACK, ledger, retry và idempotency.

## 1. Bài toán: “cụm còn hoạt động” có nghĩa là “không mất message”?

Một hệ thống đơn hàng chạy RabbitMQ trên ba node. Nhóm vận hành tắt một node, ứng dụng vẫn gửi/nhận được message rồi tuyên bố “hệ thống chịu lỗi và không mất dữ liệu”. Kết luận đó còn thiếu nhiều thông tin:

- Queue nằm trên node nào, thuộc loại **classic** hay **quorum**?
- Queue có thực sự có **ba replica** không, hay chỉ cluster có ba node?
- Node bị tắt là **leader** hay **follower** của đúng queue đang thử?
- Những message đã được **publisher confirm ACK** có còn được xử lý khi node chết không?
- Những publish attempt **chưa nhận confirm** có bị coi nhầm là mất?
- Consumer đã cập nhật database nhưng chưa ACK thì message có được giao lại không?
- Khi cluster chỉ còn một trong ba replica, nó có được tiếp tục chấp nhận ghi hay phải dừng để bảo toàn nhất quán?
- Nếu hai volume chứa replica bị mất vĩnh viễn thì điều gì xảy ra?

Một bài kiểm thử đúng phải phân biệt **an toàn dữ liệu** (*data safety*), **khả dụng** (*availability*), **ngữ nghĩa giao nhận** và **tính đúng đắn nghiệp vụ**. Cần có bằng chứng từ nhiều tầng, không chỉ quan sát một message xuất hiện trong RabbitMQ Management UI.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích quorum/majority và giới hạn chịu lỗi của quorum queue.
2. Thiết lập điều kiện trước kiểm thử với cluster ba node, đúng số member của queue và đúng topology.
3. Thiết kế thử nghiệm mất follower, mất leader, mất đa số node, network partition và restart.
4. Phân loại publish thành `CONFIRMED`, `RETURNED`, `NACKED` hoặc `IN_DOUBT` thay vì đoán kết quả.
5. Đối soát message bằng event ID bền vững và xác minh consumer idempotent khi redelivery.
6. Phân biệt khả năng phục hồi tạm thời của cluster với mất vĩnh viễn đa số storage.
7. Xây dựng tiêu chí pass/fail, đo recovery time và nêu đúng giới hạn của kết luận kiểm thử.

## 2. Bốn khái niệm phải tách riêng

| Mục tiêu | Câu hỏi | Bằng chứng phù hợp |
| --- | --- | --- |
| **Durability / data safety** | Message đã được broker xác nhận có sống sót sau lỗi trong phạm vi cam kết? | Publisher confirms, member status, tập event ID đã được xử lý/đang lưu |
| **Availability** | Broker có tiếp tục phục vụ request khi mất node? | Tỷ lệ publish/ACK thành công, downtime, thời gian leader election |
| **At-least-once delivery** | Delivery có thể xuất hiện lại sau lỗi? | Consumer redelivery, message ID và retry logs |
| **Business idempotency** | Cùng event được xử lý lại có gây tác động nghiệp vụ hai lần? | Unique event ID và transaction ở database |

Một quorum queue có thể **mất availability để giữ safety** khi thiếu đa số replica. Đây là hành vi có chủ đích: không nên coi test “publish timeout khi mất 2/3 member” là bằng chứng dữ liệu cũ đã mất.

**Không được gộp ba loại xác nhận:**

- **Publisher confirm:** broker thông báo đã chấp nhận trách nhiệm đối với publish theo cơ chế queue đang dùng.
- **Consumer acknowledgement:** consumer báo delivery đã được xử lý; RabbitMQ có thể loại nó khỏi queue.
- **Database COMMIT:** trạng thái nghiệp vụ đã được ghi bền vững ở database.

Không có giao dịch nguyên tử mặc định giữa broker và database. Do đó, DB có thể COMMIT thành công nhưng consumer ACK bị mất; RabbitMQ có thể giao lại message.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant R as RabbitMQ Quorum Queue
    participant C as Consumer
    participant D as Database
    P->>R: Publish eventId=evt-101
    Note over R: Replicate/commit theo majority
    R-->>P: Publisher confirm ACK
    R->>C: Deliver evt-101
    C->>D: Apply business transaction
    D-->>C: COMMIT
    C-->>R: Consumer ACK
```

## 3. Mô hình lỗi (fault model) phải được khai báo

“Chịu được mất một node” chỉ có ý nghĩa khi biết **node nào**, **có còn disk không**, và **replica đã được phân bố thế nào**.

| Fault | Điều xảy ra | Điều cần kiểm tra |
| --- | --- | --- |
| Graceful stop một node | RabbitMQ application dừng, data volume còn | Membership, reconnect, queue availability |
| Kill process/container | Node chết đột ngột | Bầu leader, confirm in-flight, redelivery |
| Disconnect producer | Client mất channel/socket | Publish `IN_DOUBT`, retry đúng ID |
| Disconnect consumer | Delivery chưa ACK còn trên broker | Redelivery, nghiệp vụ không lặp |
| Network partition | Node sống nhưng không nói chuyện được | Majority/minority, chỉ một phía được commit |
| Disk alarm hoặc I/O chậm | Flow control/latency tăng | Confirm latency và backpressure |
| Mất một volume replica | Mất bản sao trên disk | Khôi phục từ majority còn hoạt động |
| Mất đa số volume replica | Không còn đủ bản sao | Ngoài phạm vi bảo đảm chịu lỗi một replica |
| Queue TTL/overflow/reject | Message có thể bị loại theo policy | Không nhầm policy discard với replication loss |

**Điểm mấu chốt:** một bài test kill container rồi start lại **với cùng volume** không tương đương bài test mất vĩnh viễn disk. Không được dùng kết quả của fault thứ nhất để cam kết cho fault thứ hai.

## 4. Quorum queue và điều kiện majority

Quorum queue dùng giao thức đồng thuận kiểu **Raft**, với một leader và các follower theo từng queue. Leader quản lý hoạt động ghi, các replica phối hợp để commit dữ liệu theo majority. Khi leader không còn khả dụng nhưng đa số member còn kết nối, queue có thể bầu leader mới và hoạt động tiếp.

```mermaid
flowchart LR
    P[Publisher] --> A[Node A: queue leader]
    A <-->|Replicate| B[Node B: follower]
    A <-->|Replicate| C[Node C: follower]
    B <-->|Members communicate| C
    A --> D[Consumer delivery]
```

Với **3 queue replicas**:

- Majority là `floor(3 / 2) + 1 = 2`.
- Khi mất **1 replica**, còn 2/3, vẫn có thể đạt majority.
- Khi mất **2 replica**, còn 1/3, không đủ majority để commit ghi mới bình thường.
- Khi node trở lại, các member có thể cần catch up; thời gian phục hồi tùy cluster và workload.
- Nếu mất **vĩnh viễn đa số bản sao**, không thể giả định queue tự phục hồi an toàn.

| Số member thật của queue | Majority | Có thể mất bao nhiêu member mà còn majority? |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

**Chú ý:** cụm có năm node không đồng nghĩa queue có năm replica. Mỗi quorum queue có **membership riêng**. Thêm node vào cluster không mặc nhiên biến mọi queue cũ thành queue có thêm replica. Hãy quan sát membership của **đúng queue** trước khi gây lỗi.

### Classic queue khác quorum queue

Classic queue thông thường không tự có bản sao đồng thuận trên nhiều node. Một classic queue durable có thể không sẵn sàng khi node lưu queue bị mất; khi volume bị mất vĩnh viễn, dữ liệu có nguy cơ bị mất. Không được thử một classic queue rồi diễn giải bằng bảo đảm majority của quorum queue. Các cơ chế classic mirrored queue lịch sử cũng không được coi tương đương với quorum queues hiện đại.

## 5. Môi trường test tối thiểu

Để kiểm tra failover của quorum queue ba replica, cần một **cluster RabbitMQ có ít nhất ba node thực**, không phải một `RabbitMQContainer` đơn lẻ.

| Thành phần | Ví dụ |
| --- | --- |
| RabbitMQ nodes | `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3` |
| Vhost | `/it_failover` |
| Exchange | `it.failover.events` |
| Queue | `it.failover.orders.q`, type `quorum`, ba member |
| Routing key | `orders.created` |
| Producer | Spring Boot/Java client với correlated publisher confirms |
| Consumer | Spring `@RabbitListener`, ACK sau business COMMIT |
| Ledger | PostgreSQL/test storage **ngoài cluster chịu fault** |
| Fault controller | Docker/Kubernetes/chaos test tooling dành riêng cho lab |

Các node phải cùng cluster, mỗi node có storage riêng, hostname/Erlang cookie phù hợp và được cấp tài nguyên đủ để chạy ổn định trước khi thử. Nếu dùng Kubernetes, phân biệt Pod với PVC: xóa pod thường khác hoàn toàn xóa dữ liệu trên volume.

**Không chạy fault injection trên production hoặc cluster test dùng chung với team khác.** Phải có quyền chủ động dừng/khởi động và phục hồi môi trường đã cấp riêng. Test sẽ cố ý gây gián đoạn, timeout và có thể gây mất dữ liệu khi vượt ngoài fault model.

### Điều kiện preflight bắt buộc

1. Xác minh ba node đều là thành viên cluster và giao tiếp được.
2. Queue type là `quorum`, có **ba online member** phân bổ đúng.
3. Biết node nào là **leader** của queue.
4. Không có memory/disk alarm hoặc network partition từ test trước.
5. Có đúng binding, credential, permissions, vhost.
6. Publisher confirms và consumer acknowledgements được bật đúng.
7. Evidence ledger và idempotency store sẵn sàng, không lưu trong volume đang bị thử mất.
8. Có kế hoạch cleanup và đưa cluster về trạng thái khỏe trước test tiếp theo.

## 6. Khai báo quorum queue bằng Spring AMQP

Ví dụ topology dành riêng cho lab (Spring Boot/Spring AMQP):

```java
package com.example.failover.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FailoverTopology {

    public static final String EXCHANGE = "it.failover.events";
    public static final String QUEUE = "it.failover.orders.q";
    public static final String KEY = "orders.created";

    @Bean
    DirectExchange eventExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue quorumWorkQueue() {
        return QueueBuilder.durable(QUEUE)
                .withArgument("x-queue-type", "quorum")
                .withArgument("x-quorum-initial-group-size", 3)
                .build();
    }

    @Bean
    Binding eventsBinding(
            @Qualifier("quorumWorkQueue") Queue queue,
            @Qualifier("eventExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(KEY);
    }
}
```

**Quan trọng:** `x-quorum-initial-group-size` là cấu hình khởi tạo theo hỗ trợ của version/broker; **không phải bằng chứng queue đã có ba replica online**. Chỉ declare sau khi cluster đã có các node cần thiết, rồi kiểm tra membership. Nếu queue cùng tên đã tồn tại với type/argument khác, redeclare có thể lỗi `PRECONDITION_FAILED`; không đổi classic queue thành quorum chỉ bằng sửa code.

Ví dụ application configuration:

```yaml
spring:
  rabbitmq:
    addresses: rmq1:5672,rmq2:5672,rmq3:5672
    virtual-host: /it_failover
    username: it_user
    password: test-secret-from-ci
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Tên host trên chỉ hợp lệ khi client ở mạng có thể phân giải chúng; nếu client chạy bên ngoài container network, dùng endpoints được cấp thực tế. Mật khẩu ở ví dụ là placeholder, không được commit credential thật. `spring.rabbitmq.addresses` cung cấp endpoint cho client **kết nối lại**, không có chức năng tạo cluster hoặc replica.

Với `default-requeue-rejected: false`, lỗi listener không được recovery handler xử lý có thể dẫn tới reject không requeue. Nếu queue không có DLX/DLQ, message lỗi có thể bị loại. Khi test failover, cần payload hợp lệ hoặc thiết kế DLQ riêng để không nhầm data/schema error với replication fault.

## 7. Xem trạng thái cụm, leader và replica

Ví dụ lệnh chạy **trong môi trường RabbitMQ test**:

```bash
# Trạng thái node trong cluster.
rabbitmqctl cluster_status

# Thông tin queue ở vhost test.
rabbitmqctl list_queues -p /it_failover name type state messages_ready messages_unacknowledged

# Leader/member/online state của quorum queue.
rabbitmq-queues quorum_status -p /it_failover it.failover.orders.q
```

Tên field, cú pháp và định dạng có thể khác nhau theo phiên bản RabbitMQ; khi cần, đối chiếu `--help`, Management API hoặc Prometheus exporter. **Không suy leader từ thứ tự container**, cũng không suy quorum queue có ba replica chỉ từ `cluster_status`.

Cần lưu snapshot quan sát trước/sau fault:

- Queue type, vhost, tên queue và routing.
- Leader và các replica members đang online.
- `messages_ready`, `messages_unacknowledged`, consumer count.
- Network partitions, memory/disk alarms.
- RabbitMQ version, thời điểm lỗi, thời điểm leader thay đổi.
- Publisher confirm/return/NACK rates và consumer ACK/redelivery rates.

Nếu queue còn đang phục hồi từ test trước, **không khởi chạy test mới rồi suy luận từ trạng thái ô nhiễm**.

## 8. Ledger: giữ bằng chứng bên ngoài RabbitMQ

Một phép thử phổ biến nhưng sai là publish 1.000 message rồi nhìn thấy queue size bằng 0, từ đó kết luận dữ liệu không mất. Queue ready có thể bằng 0 vì consumer đã ACK, message nằm trong unacked/DLQ, hoặc message bị discard theo retention policy.

Một **event ledger bền vững** phải giữ ít nhất:

```text
event_id
payload_hash
publish_attempt_id
attempt_started_at
attempt_completed_at
publish_outcome
business_processed_at
business_effect_count
fault_run_id
```

Mỗi logical event có `eventId` ổn định. Mỗi lần gọi publish có thể có `publishAttemptId` khác nhau để theo dõi publisher confirm riêng.

| Outcome | Bằng chứng | Cách diễn giải |
| --- | --- | --- |
| `CONFIRMED_ROUTED` | Confirm ACK, không bị mandatory return | Broker đã xác nhận publish với route phù hợp trong test |
| `RETURNED` | Có mandatory return cho attempt | Không được route tới queue mong muốn |
| `NACKED` | Publisher confirm NACK | Broker không ACK trách nhiệm với lần publish |
| `IN_DOUBT` | Timeout/disconnect, không có kết quả chắc chắn | Có thể đã commit hoặc chưa; cần đối soát |
| `BUSINESS_COMMITTED` | Database đã commit hiệu ứng | Nghiệp vụ hoàn tất, không đồng nghĩa broker ACK đã đến |
| `DUPLICATE_DELIVERY` | Consumer thấy lại cùng event ID | Phải xử lý an toàn bằng idempotency |

**Không được tính “số message mất = số attempt gửi − số confirm”**. Attempt `IN_DOUBT` không thể tự động coi là mất. Ngược lại, method `RabbitTemplate.send(...)` trả về không có nghĩa broker đã gửi confirm.

### Nguyên tắc đối soát

Gọi `C` là tập event IDs đã được confirm/routed **trước thời điểm fault**. Khi cluster ổn định, consumer phục hồi và hết thời gian chờ hợp lý:

```text
Với từng id thuộc C:
  business ledger đã COMMIT id
  HOẶC message vẫn tồn tại ở một đường lưu phù hợp,
  chẳng hạn queue chính/retry queue/DLQ đã xác minh.

Không yêu cầu listener chỉ từng được gọi đúng một lần.
Yêu cầu một business event không tạo nhiều side effects.
```

Nếu một event bị discard do TTL, overflow hoặc reject không có DLQ, phải **ghi rõ policy**. Đó là một kết quả thất bại nghiệp vụ có thể hợp lệ theo cấu hình, không nên gộp với mất dữ liệu do failover.

## 9. Publisher Java chờ correlated confirms

Ví dụ sử dụng `RabbitTemplate`, `CorrelationData` và `MessageProperties`:

```java
package com.example.failover.messaging;

import com.example.failover.config.FailoverTopology;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class EvidencePublisher {

    public enum Outcome { CONFIRMED_ROUTED, NACKED, RETURNED, IN_DOUBT }

    private final RabbitTemplate template;

    public EvidencePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public Outcome publish(String eventId, String json)
            throws InterruptedException {

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), props);

        // Business ID cố định, confirm ID riêng mỗi publish attempt.
        CorrelationData attempt = new CorrelationData(
                eventId + ":" + UUID.randomUUID());

        try {
            template.send(
                    FailoverTopology.EXCHANGE,
                    FailoverTopology.KEY,
                    message,
                    attempt);

            CorrelationData.Confirm confirm =
                    attempt.getFuture().get(10, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                return Outcome.NACKED;
            }
            if (attempt.getReturned() != null) {
                return Outcome.RETURNED;
            }
            return Outcome.CONFIRMED_ROUTED;
        } catch (TimeoutException | ExecutionException | AmqpException ex) {
            // Không kết luận broker đã mất message.
            return Outcome.IN_DOUBT;
        }
    }
}
```

Để ví dụ hoạt động có ý nghĩa, bật `publisher-confirm-type=correlated`, `publisher-returns=true` và `mandatory=true`; exchange/binding phải tồn tại. Lệnh `template.send` có thể thất bại vì connection lỗi; một số tình huống broker đã commit nhưng confirm không đến. Khi gặp timeout/connection error, phải ghi `IN_DOUBT` trước khi quyết định retry.

Ví dụ dùng future với timeout để dễ học. Producer tải lớn nên thiết kế confirm async và **giới hạn số publish in-flight** để không chặn từng thread. Nếu bị `InterruptedException`, caller cần khôi phục interrupt, đồng thời giữ trạng thái attempt chưa kết luận trong ledger đã ghi **trước publish**.

**Message ID khác confirm correlation ID:** `messageId` đại diện cho event logic, giữ nguyên qua retry. `CorrelationData` được cấp mới theo từng lần publish để tránh trộn các confirm đang chờ. Publisher confirm ACK **không tự chứng minh consumer đã xử lý xong**.

## 10. Consumer Java với idempotency

Một consumer có thể nhận cùng event nhiều lần, đặc biệt nếu worker đã commit DB nhưng ACK không đến RabbitMQ. Vì thế consumer cần một idempotency key bền vững.

```java
package com.example.failover.messaging;

import com.example.failover.config.FailoverTopology;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class EvidenceConsumer {

    private final EventApplicationService service;

    public EvidenceConsumer(EventApplicationService service) {
        this.service = service;
    }

    @RabbitListener(queues = FailoverTopology.QUEUE)
    public void handle(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // Business transaction phải commit trước khi method return.
        service.applyOnce(eventId, json);
    }
}
```

Bảng PostgreSQL minh họa:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Cách xử lý trong **cùng một transaction database**:

```java
@Transactional
public void applyOnce(String eventId, String jsonPayload) {
    int inserted = jdbcTemplate.update(
            "INSERT INTO processed_events (consumer_name, event_id) " +
            "VALUES (?, ?) ON CONFLICT DO NOTHING",
            "orders-it-consumer", eventId);

    if (inserted == 0) {
        // Duplicate delivery: không lặp side effect.
        return;
    }

    orderRepository.applyChange(jsonPayload);
}
```

`EventApplicationService`, `jdbcTemplate`, `orderRepository` là lớp/dependency do ứng dụng định nghĩa; đoạn này minh họa ý tưởng, cần import Spring transaction và cấu hình đúng transaction manager. Với call tới API bên ngoài database, phải bổ sung idempotency key ở API hoặc outbox/saga; transaction DB không rollback được side effect đã xảy ra ở một dịch vụ khác.

Spring `AcknowledgeMode.AUTO` ACK sau khi listener xử lý thành công, **khác** AMQP broker auto-ack. Nếu consumer ném exception, retry/NACK/DLQ phụ thuộc cấu hình container. Nếu listener chuyển job sang executor rồi return ngay, AUTO có thể ACK trước khi job hoàn tất; đó là antipattern nếu test cần bảo đảm hoàn tất thực.

## 11. Ma trận kiểm thử failover

Giả định trước mỗi test queue là quorum với **3 online members**, không có alarm và traffic chỉ đi vào topology test.

| Kịch bản | Majority còn? | Kỳ vọng availability | Kỳ vọng data safety |
| --- | --- | --- | --- |
| Mất follower | Có, 2/3 | Có thể tiếp tục, có thể gián đoạn ngắn | Confirmed IDs vẫn đối soát được |
| Mất leader | Có, 2/3 | Có election và reconnect rồi phục hồi | Confirmed IDs vẫn đối soát được |
| Mất hai member | **Không**, 1/3 | Không tiếp tục commit publish bình thường | Message cũ có thể chờ quorum phục hồi, không suy ra mất |
| Leader ở minority bị cô lập | Majority ở hai node khác | Majority có thể bầu leader mới; minority không được commit độc lập | Không tạo hai lịch sử commit phân kỳ |
| Publisher disconnect | Tùy trạng thái broker | Client có thể timeout | Attempt thiếu confirm là `IN_DOUBT` |
| Consumer chết sau DB COMMIT trước ACK | Quorum vẫn có thể khỏe | Delivery có thể được giao lại | Side effect chỉ một lần |
| Mất vĩnh viễn hai replica volumes | Không | Không cam kết khả dụng | **Ngoài phạm vi chịu lỗi một replica** |

Không đặt kỳ vọng “không có bất kỳ timeout nào” khi kill leader; network/socket có thể mất đúng lúc chuyển leader. Mục tiêu là **safety**, có thể kèm SLO về thời gian phục hồi tùy môi trường.

## 12. Kịch bản A: kill follower

**Mục tiêu:** thử queue còn majority khi một follower ngừng đột ngột.

1. Dùng `rabbitmq-queues quorum_status` xác định leader và follower của queue đang thử.
2. Lưu snapshot các member online, queue depth, consumer count, confirm latency.
3. Publish tập event ID baseline; ghi outcomes vào ledger.
4. Chỉ kill **follower được xác nhận**, không kill node theo thứ tự đặt tên mặc định.
5. Trong thời gian follower down, tiếp tục publish/consume có giới hạn và lưu confirm.
6. Kiểm tra hai member còn lại đủ quorum, ghi lại latency và số reconnect.
7. Start follower cũ với **volume cũ**, chờ member trở lại online và catch up.
8. Reconcile từng confirmed ID với business ledger và đường lưu message.

Lệnh minh họa **chỉ dành cho Docker lab đã đặt tên container**:

```bash
# Phải xác định rmq2 thực sự là follower trước khi kill.
docker kill --signal=KILL rmq2

# Khôi phục container với volume dữ liệu cũ.
docker start rmq2
```

Nếu orchestration tự tạo container mới khi process chết, cần kiểm tra volume đã được gắn lại đúng; stop/start container không chứng minh storage còn nguyên nếu hạ tầng tạo lại volume. Test cũng phải xác minh **fault thực sự xảy ra**; nếu lệnh kill thất bại, kết quả phải báo inconclusive, không ghi PASS.

### Assertion

- Queue có thể tiếp tục phục vụ khi hai replica cần thiết còn hoạt động.
- Tập event ID đã confirm không biến mất khỏi đường lưu/consume trong phạm vi fault.
- Không duplicate side effects, dù có duplicate delivery.
- Node cũ hồi phục **membership/queue health**, không chỉ trạng thái container `Up`.

## 13. Kịch bản B: kill leader và kiểm tra leader election

Khác thử follower, bài này phải gây lỗi **đúng node leader của queue**.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant A as Node A: old leader
    participant B as Node B
    participant C as Node C
    P->>A: Publish evt-200
    A->>B: Replicate entry
    A->>C: Replicate entry
    Note over A: Crash old leader
    B<->>C: Elect new leader with majority
    P->>B: Reconnect and continue
    B-->>P: Publisher confirms when committed
```

Các bước:

1. Xác định leader hiện tại ngay trước thời điểm fault; nếu leader vừa chuyển, cập nhật mục tiêu.
2. Bắt đầu producer liên tục với ID được lưu trước mỗi publish.
3. Kill leader trong lúc một số publish attempts còn đang chờ confirm.
4. Quan sát mất connection, failure/timeout, election và thay đổi leader.
5. Đợi khi còn hai member khỏe và queue có thể nhận publish mới.
6. Khôi phục node cũ, chờ hệ thống ổn định.
7. Lấy tập ID đã confirm trước fault, đối soát consumer/business state.
8. Với attempt `IN_DOUBT`, tra cứu ledger và retry **cùng event ID** nếu cần.

### Vì sao `IN_DOUBT` có thể dẫn tới duplicate?

```text
T0 Producer gửi evt-250
T1 Leader nhận evt-250
T2 Quorum commit evt-250
T3 Leader chết trước khi confirm đến publisher
T4 Producer thấy timeout, chưa biết broker đã commit
T5 Producer retry evt-250 với cùng eventId
T6 Consumer có thể nhận hai delivery cho cùng logical event
```

Không có cách suy ra chắc chắn “broker chưa nhận message” chỉ từ việc publisher không nhận ACK. Tái gửi là cần thiết nếu muốn khôi phục từ tình trạng chưa chắc chắn, nhưng consumer phải idempotent.

### Những assertion sai

- “Không có publish timeout nào khi leader chết”: không phải bảo đảm.
- “Không có duplicate delivery”: RabbitMQ có thể redeliver.
- “Node B luôn trở thành leader mới”: election không hứa một node cụ thể.
- “Mọi publish attempt phải được confirm”: attempt xảy ra đúng lúc cluster/client lỗi có thể thất bại hoặc `IN_DOUBT`.

## 14. Kịch bản C: mất đa số replica

Queue ba member nhưng dừng hai node sẽ chỉ còn **1/3**. Đây là kịch bản cố ý vượt giới hạn chịu lỗi một replica.

```mermaid
flowchart LR
    Q[Quorum queue: 3 members] --> A[Node A down]
    Q --> B[Node B down]
    Q --> C[Node C online]
    C --> N[Only 1 of 3: no majority]
    N --> S[Cannot normally commit new writes]
```

Quy trình:

1. Ghi snapshot toàn bộ event đã confirm khi queue còn khỏe.
2. Dừng hai member có kiểm soát, giữ nguyên volume.
3. Thử publish với timeout hữu hạn; ghi trạng thái, không mong confirm thành công cho ghi mới khi thiếu majority.
4. Kiểm tra broker process còn lại có thể vẫn online **nhưng queue không có quorum**.
5. Khôi phục ít nhất một member với dữ liệu đúng.
6. Chờ majority, leader election và queue health.
7. Reconcile tập confirmed IDs cũ.

**Điều quan trọng:** queue không ghi được trong thời gian thiếu majority không chứng minh dữ liệu cũ đã mất. Ngược lại, nếu hai replica mất **vĩnh viễn** cùng volume, đây không còn là lỗi tạm thời mà quorum queue được thiết kế để vượt qua như mất một member. Không được tự chạy các lệnh force recovery hoặc xóa member để “làm cho test pass”; chúng có thể thay đổi lịch sử dữ liệu và phải thuộc quy trình khôi phục đặc biệt được đánh giá rủi ro.

## 15. Kịch bản D: network partition

Network partition có thể khiến node **vẫn chạy** nhưng không trao đổi được dữ liệu. Với ba member, chia thành:

- Một phía có **2/3 majority**.
- Một phía có **1/3 minority**.

```mermaid
flowchart TB
    subgraph Majority["Majority side"]
      A[Node A]
      B[Node B]
      A <-->|Connected| B
    end
    subgraph Minority["Minority side"]
      C[Node C]
    end
    A -.->|Partitioned| C
    B -.->|Partitioned| C
    Majority --> Commit[Can elect leader and commit]
    Minority --> Wait[Cannot independently commit]
```

Kỳ vọng của cơ chế đồng thuận là không có **hai phía độc lập** cùng xác nhận những lịch sử ghi xung đột. Phía majority có thể có leader hoạt động; phía minority không được tự commit bản ghi mới theo quorum requirement.

Có thể dùng chaos tooling, network proxy hoặc network policy dành riêng cho môi trường test để tạo partition có thời hạn. Phải có cơ chế **tự gỡ fault** sau bài test, tránh cô lập luôn cluster. Một lệnh `rabbitmq-diagnostics ping` thành công trên node minority chỉ cho thấy process đó sống, **không chứng minh queue có quorum**.

### Cần quan sát

1. Phía nào giữ leader trước fault?
2. Client đang kết nối tới node nào? Client có retry sang endpoints khác không?
3. Confirm ACK chỉ xuất hiện ở đâu và tại thời điểm nào?
4. Sau khi chữa network partition, state các replica có hội tụ đúng không?
5. Có message ID đã được xác nhận mà sau hồi phục không thể đối soát không?

## 16. Kịch bản E: crash consumer giữa DB COMMIT và ACK

Thử nghiệm này nhằm chứng minh **giới hạn của at-least-once**, không phải lỗi quorum.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant A as Consumer A
    participant D as Database
    participant B as Consumer B
    Q->>A: Deliver evt-900
    A->>D: Update + processed_events insert
    D-->>A: COMMIT
    Note over A,Q: Crash A before broker ACK
    Q->>B: Redeliver evt-900
    B->>D: Check unique eventId
    D-->>B: Already processed
    B-->>Q: ACK without duplicate side effect
```

Nên dùng hook/barrier có kiểm soát ở test application để dừng consumer **sau khi transaction đã COMMIT** nhưng trước khi container ACK, thay vì cố chờ theo `Thread.sleep` ngẫu nhiên.

**PASS khi:** message có thể redeliver nhưng business ledger cho `evt-900` chỉ có **một** hiệu ứng; consumer mới nhận diện duplicate rồi ACK hợp lệ. Không yêu cầu tổng số invocation listener là một.

Nếu listener dùng `AcknowledgeMode.NONE` (broker auto-ack) hoặc trả về trước khi việc async thực sự hoàn tất, test không còn kiểm tra đúng ranh giới ACK mà bài này đặt ra.

## 17. DLX, retry, TTL và overflow có thể thay đổi kết quả

Một quorum queue chịu được mất leader trong phạm vi majority nhưng message vẫn có thể **bị loại theo retention/reject policy**. Do đó cần phân biệt các đường đi:

| Tình trạng message | Diễn giải |
| --- | --- |
| Ready ở queue chính | Chưa được giao cho consumer |
| Unacked | Đã được giao, chờ consumer ACK |
| Đã commit nghiệp vụ | Cần xác minh ledger; có thể broker ACK chưa đến |
| Trong retry queue hoặc DLQ | Vẫn còn lưu theo một đường lỗi có chủ đích |
| Hết TTL/overflow hoặc reject không có DLX | Có thể đã bị loại theo policy |
| Publish `IN_DOUBT` | Chưa rõ broker có commit hay không |

**Dead-letter không mặc nhiên có cùng bảo đảm như publish trực tiếp vào quorum queue.** Một số version/cấu hình RabbitMQ hỗ trợ at-least-once dead lettering cho quorum queues khi thỏa điều kiện tương ứng; không giả định đường DLX mặc định luôn bảo đảm không mất dữ liệu nếu queue đích không sẵn sàng.

Quorum queue có cơ chế delivery count/limit cho poison messages; hành vi mặc định có thể thay đổi giữa các phiên bản. Nếu test phụ thuộc số lần retry chính xác, đặt policy rõ và kiểm tra version, thay vì suy từ default.

Một bài test muốn đo dữ liệu còn sau failover **không nên đồng thời để TTL 5 giây và chờ 30 giây**: message biến mất do TTL không phải chứng cứ replication mất message.

## 18. Thời gian phục hồi khác với bảo đảm dữ liệu

Khi mất leader, hệ thống cần thời gian để phát hiện lỗi, elect leader mới, client reconnect, listener đăng ký lại và xử lý backlog. Khoảng thời gian này thay đổi theo network RTT, disk I/O, CPU, số member, tải, phiên bản và cấu hình client.

| Metric | Mục tiêu theo dõi |
| --- | --- |
| Publisher confirm p50/p95/p99 | Broker ACK chậm bao nhiêu |
| Confirm timeout/NACK/return totals | Attempt không có kết quả thành công |
| Queue ready/unacked | Tồn đọng và số delivery đang chờ ACK |
| Queue leader/members online | Có thực sự xảy ra election/recovery |
| Consumer ACK rate | Tốc độ xử lý hoàn tất |
| Redelivery count | Số lần message quay lại consumer |
| Business idempotency hits | Có duplicate nhưng đã chặn side effect |
| Oldest pending age | Độ trễ theo SLA |
| Memory/disk alarms | Resource pressure gây nhiễu test |

Tên metric là mô tả; tùy RabbitMQ Prometheus exporter, Management API và Spring Boot Actuator/Micrometer, một số metric cần tự instrument. Không mặc định mọi tên ở bảng đều có sẵn đúng nguyên văn.

### Throughput đúng

```text
Business throughput =
  số event ID được COMMIT lần đầu / thời gian đo

Không cộng duplicate deliveries như business success mới.
Không cộng publish attempts IN_DOUBT như broker-confirmed.
```

Dùng **bounded eventually assertions** thay vì sleep cố định. Ví dụ “chờ queue khỏe tối đa 90 giây” là một **deadline kiểm thử**, không phải bảo đảm RabbitMQ luôn phục hồi dưới 90 giây trong mọi môi trường.

## 19. Xây dựng test harness có thể lặp lại

Một harness tốt gồm bốn thành phần:

```mermaid
flowchart LR
    T[JUnit Orchestrator] --> P[Producer + Confirm Ledger]
    T --> F[Fault Controller]
    T --> V[Verifier]
    P --> Q[(Three-node Quorum Queue)]
    F --> N[Stop / Kill / Partition]
    Q --> C[Idempotent Consumer]
    C --> DB[(Evidence DB)]
    V --> DB
    V --> Q
    V --> P
```

Khung test Java bên dưới **là pseudocode**, vì các interface `ClusterProbe`, `FaultController`, `EventGenerator` và `EvidenceLedger` phải được dự án test infrastructure tự triển khai:

```java
@Test
void confirmedMessagesSurviveLeaderLoss() {
    clusterProbe.awaitQuorumHealthy(3, Duration.ofSeconds(60));

    String leader = clusterProbe.currentLeader("it.failover.orders.q");

    Set<String> sentBefore = generator.publishBatch(500);
    ledger.awaitSettled(sentBefore, Duration.ofSeconds(30));
    Set<String> confirmedBefore =
            ledger.confirmedRoutedIds(sentBefore);

    try {
        faults.killNode(leader);
        clusterProbe.awaitWritableQuorum(Duration.ofSeconds(90));

        Set<String> sentAfter = generator.publishBatch(500);
        ledger.awaitSettled(sentAfter, Duration.ofSeconds(60));
    } finally {
        faults.restoreNode(leader);
    }

    clusterProbe.awaitQuorumHealthy(3, Duration.ofMinutes(3));
    ledger.reconcileAndRetryInDoubt();

    assertTrue(ledger.awaitAllAccountedFor(
            confirmedBefore, Duration.ofMinutes(2)));
    assertTrue(ledger.hasNoDuplicateBusinessEffects());
}
```

Các interface nói trên không thuộc Spring AMQP; đây là **bản phác thảo cấu trúc test**, không phải file Java standalone. Thời hạn ví dụ cần điều chỉnh cho SLO và CI thực tế.

### Điều kiện một bài test failover đáng tin cậy

- **Precondition:** đúng queue type, leader và số online members.
- **Fault ownership:** chỉ tác động lên node được cấp cho test.
- **Fault verification:** xác nhận node thật sự down và leader đã đổi; nếu không thì test **INCONCLUSIVE**, không PASS.
- **Independent ledger:** trạng thái message không phụ thuộc storage đang bị giết.
- **Bounded waiting:** không sleep vô hạn, phải có timeout và timeline.
- **Recovery:** đưa node trở lại, xác minh member catch-up/queue health.
- **Reconciliation:** so sánh tập confirmed IDs với business state/retry/DLQ.
- **Separate assertions:** safety và availability được báo cáo riêng.
- **Cleanup:** dù assertion fail, fault phải được gỡ theo cơ chế `finally` hoặc test teardown.

Không nên tắt replica rồi chỉ assert HTTP Management API trả 200: endpoint đó không chứng minh queue đã có majority, leader mới và message được giữ.

## 20. Định nghĩa PASS, FAIL và INCONCLUSIVE

| Test | PASS nếu | FAIL/INCONCLUSIVE nếu |
| --- | --- | --- |
| Kill follower | Còn quorum, confirmed IDs đối soát được, không duplicate effect | Mất confirmed ID hoặc fault không diễn ra |
| Kill leader | Có leader/quorum mới, tiếp tục phục vụ, confirmed IDs được giữ | Message đã confirm biến mất không có lý do hoặc không kill đúng leader |
| Mất 2/3 | Không có false successful commits cho ghi mới thiếu majority | Vẫn có xác nhận commit không hợp lệ hoặc fault chưa đúng |
| Disconnect publisher | Attempt IN_DOUBT được ghi/đối soát, retry cùng ID | Timeout bị coi là mất hoặc thành công vô bằng chứng |
| Crash consumer | Redelivery không làm lặp business state | Có double business side effect |
| Node restored | Membership khỏe, backlog tiếp tục được xử lý | Container Up nhưng queue vẫn thiếu member |
| Retry/DLQ | Mỗi event có kết cục được ghi nhận đúng | Silent discard/loop trái chính sách |

Test không thực hiện được fault mong muốn nên là **INCONCLUSIVE**, không phải thành công. Ví dụ bạn tưởng kill leader, nhưng leader đã chuyển trước lúc kill và thực chất chỉ kill follower: cần ghi rõ kết quả không đạt mục tiêu leader-failover.

## 21. Các giới hạn không được tuyên bố quá mức

### 21.1. Mất process khác mất storage

| Fault | Storage state | Bảo đảm có thể nói tới |
| --- | --- | --- |
| Kill/start cùng container và volume | Còn nguyên | Failover/recovery theo node |
| Mất một volume khi 2/3 member còn dữ liệu | Mất một replica | Majority có thể vẫn bảo vệ confirmed data |
| Mất hai volume vĩnh viễn | Mất đa số replica | Ngoài giới hạn chịu lỗi một replica |
| Xóa rồi tạo queue cùng tên | Tạo tài nguyên mới | Không phải dữ liệu queue cũ được phục hồi |
| Restore từ backup | Tùy thời điểm backup | Kiểm tra RPO/RTO backup, khác quorum failover |

Với Kubernetes, `kubectl delete pod` không tự có cùng hậu quả với `kubectl delete pvc`. Không trộn hai thao tác này vào một bài test rồi coi là cùng fault. Với disaster recovery, cần snapshot/backup và quy trình đã kiểm chứng.

### 21.2. Confirm không bảo vệ mọi lỗi

Publisher confirms với quorum queue có ý nghĩa trong phạm vi **replication/quorum và dữ liệu của member còn tồn tại**. Chúng không thể tự bảo vệ khỏi việc operator xóa queue, policy TTL/overflow được cấu hình loại message, data corruption trên đa số replica, hoặc toàn bộ failure scenarios vượt qua khả năng chịu lỗi đã thiết kế.

### 21.3. At-least-once không phải exactly-once

Một message có thể được broker giao lại nếu ACK không đến; producer cũng có thể publish lại sau confirm timeout. **RabbitMQ không loại duplicate chỉ vì message ID giống nhau.** Business idempotency phải được thực hiện và test riêng.

### 21.4. Vhost không cô lập mọi tài nguyên

Một virtual host test giúp cô lập queue/exchange/binding và permissions, nhưng nhiều vhost trên cùng cluster vẫn chia sẻ CPU, disk, memory và broker-level alarms. Chaos test nghiêm túc phải dùng cluster dành riêng, không chỉ vhost riêng trên broker chung.

## 22. Những sai lầm thường gặp

| Sai lầm | Tác động | Khắc phục |
| --- | --- | --- |
| Một RabbitMQContainer nhưng gọi là cluster ba node | Không có failover thực | Provision cluster ba node, queue ba member |
| Cluster ba node nên cho rằng queue có ba replica | Kết luận sai majority | Kiểm tra `quorum_status` từng queue |
| Kill node bất kỳ và gọi là leader failover | Có thể chỉ kill follower | Đo leader ngay trước fault |
| Chỉ kiểm tra `RabbitTemplate.send` không ném lỗi | Thiếu publisher confirm | Chờ correlated confirm, ghi ledger |
| Timeout confirm = message chắc chắn mất | Không biết broker đã commit hay chưa | `IN_DOUBT` và retry cùng event ID |
| Queue ready = 0 nghĩa là không mất | Có thể message unacked/DLQ/discard | Reconcile ledger và mọi đường đi |
| ACK consumer = DB commit nguyên tử | Có cửa sổ crash | Commit trước ACK và idempotency |
| Duplicate delivery được tính là lỗi safety | At-least-once cho phép duplicate | Assert một business effect mỗi event |
| Đòi writable khi mất 2/3 | Trái với majority quorum | Đánh giá safety và availability riêng |
| Xóa volume để mô phỏng restart | Thay đổi fault model, có thể mất data | Tách process failure và disk loss |
| Tự force recover mất quorum | Nguy cơ mất dữ liệu | Chỉ quy trình DR có kiểm soát |
| Không tính TTL/DLX/overflow | Nhầm discard theo policy với replication loss | Cô lập test retention và test failover |
| Kiểm tra node Up nhưng không xem members | Queue có thể chưa catch-up | Đo quorum health thực tế |
| Fixed sleep để đo election | Flaky trên CI | Bounded polling và timeline |
| Không kiểm tra fault có xảy ra không | Test có thể PASS sai | Fault verification và INCONCLUSIVE |
| Chạy thử trên cluster phục vụ team khác | Làm gián đoạn công việc của người khác | Cluster lab riêng |
| Giả định DLX luôn lưu an toàn | Có thể default dead-letter không at-least-once | Kiểm tra dead-letter strategy/policy |
| Retry với event ID mới | Gây duplicate side effects | ID nghiệp vụ ổn định qua retry |

## 23. Bài thực hành tổng hợp

**Bối cảnh:** ứng dụng đơn hàng publish 1.000 event `orders.created`, RabbitMQ có ba node và quorum queue với ba replica. Consumer dùng Spring AMQP, database có bảng `processed_events`. Nhóm cần chứng minh hệ thống chịu mất **một node** trong phạm vi điều kiện đã định và giải thích giới hạn khi mất **hai node**.

### Phần A — Dựng hệ thống

1. Tạo cluster ba node trong lab, vhost và topology riêng.
2. Xác minh queue thực tế có ba members và biết leader hiện tại.
3. Bật correlated confirms, returns, mandatory; mỗi event có ID duy nhất.
4. Tạo ledger producer ngoài RabbitMQ và bảng idempotency ở database.
5. Bật consumer ACK sau business COMMIT; chuẩn bị quan sát queue/cluster metrics.

### Phần B — Baseline

1. Gửi `evt-0001` tới `evt-1000`.
2. Chờ confirms với timeout; ghi từng outcome.
3. Đối soát các confirmed IDs với business ledger.
4. Lưu baseline latency, throughput, consumer ACK rate và queue depth.

### Phần C — Mất follower

1. Xác định một follower thực sự.
2. Kill follower và tiếp tục publish/consume.
3. Kiểm tra còn majority, ghi số confirm/timeouts.
4. Start follower với volume cũ, chờ member online.
5. Đối soát confirmed IDs; xác minh không double business effects.

### Phần D — Mất leader

1. Khôi phục cluster đủ ba member và xác định leader mới.
2. Bắt đầu publisher tải liên tục rồi kill đúng leader.
3. Ghi timeline disconnect, leader election, reconnect và confirm trở lại.
4. Retry các attempts `IN_DOUBT` bằng cùng `eventId`.
5. Kiểm tra tập confirmed trước fault vẫn có kết quả hoặc còn trong đường lưu phù hợp.

### Phần E — Mất majority

1. Đưa cluster về trạng thái khỏe.
2. Dừng hai member, chỉ còn 1/3.
3. Thử publish với timeout hữu hạn; không kỳ vọng successful commit mới khi thiếu majority.
4. Khôi phục member còn dữ liệu, kiểm tra queue hoạt động lại.
5. Nêu rõ trường hợp mất vĩnh viễn hai volumes không thuộc bảo đảm chịu lỗi một member.

### Phần F — Crash sau commit nhưng trước ACK

1. Dùng test hook dừng consumer sau database COMMIT.
2. Cho message redeliver tới consumer khác.
3. Kiểm tra event ID vẫn chỉ gây một business effect.
4. Ghi redelivery như hành vi bình thường của at-least-once.

### Phần G — Báo cáo kết quả

Báo cáo gồm cluster/queue membership, leader trước/sau, faults, số confirmed/returned/nacked/in-doubt, số event IDs business committed, duplicate deliveries, downtime, confirm p95/p99, backlog, retries/DLQ, kết luận safety và availability tách biệt, cùng các giới hạn chưa thử.

### Tiêu chí đạt

Bài thực hành hoàn thành khi chứng minh được **ledger đối soát message đã confirm**, **sự phục hồi khi còn majority**, **sự dừng commit khi mất majority**, **consumer idempotent khi redelivery** và **báo cáo kết quả theo đúng fault model**. Không chấp nhận lập luận “test đã pass nên tuyệt đối không bao giờ mất dữ liệu”.

## 24. Câu hỏi tự kiểm tra

1. Cluster ba node có mặc nhiên nghĩa là mọi quorum queue có ba replica không?
2. Một quorum queue ba replica cần bao nhiêu member còn liên lạc để commit?
3. Tại sao mất 2/3 replica gây mất availability nhưng không tự chứng minh confirmed messages đã mất?
4. Publisher confirm và consumer ACK khác nhau thế nào?
5. Tại sao `RabbitTemplate.send` return không đủ chứng minh durability?
6. Một message `IN_DOUBT` là gì? Vì sao không thể coi nó chắc chắn đã mất?
7. Vì sao `messageId` nên giữ ổn định nhưng `CorrelationData` có thể mới ở từng publish attempt?
8. Thử kill follower có thể chứng minh leader failover không?
9. Vì sao cần kiểm tra queue leader ngay trước fault?
10. Tại sao `messages_ready=0` không đủ kết luận queue đã xử lý hết?
11. Nếu database commit trước ACK và consumer chết, lỗi gì có thể xảy ra?
12. Consumer idempotency giải quyết duplicate delivery bằng cách nào?
13. DLX/DLQ luôn bảo đảm at-least-once không?
14. Stop/start pod với volume cũ khác xóa vĩnh viễn PVC thế nào?
15. Khi nào phép thử phải báo `INCONCLUSIVE` thay vì `PASS`?
16. Sau một bài test mất leader thành công, có thể cam kết zero data loss dưới mọi dạng hỏng storage không?

## 25. Ghi nhớ

Kiểm thử RabbitMQ cluster mất node là việc kiểm chứng **những bảo đảm có điều kiện**, không chỉ xem broker còn lắng nghe TCP. Với quorum queue, phải xác minh **đúng queue type, leader và số replica online**; còn majority thì queue có khả năng phục hồi khi mất một member, thiếu majority thì không thể tiếp tục commit như bình thường.

**Publisher confirm không đồng nghĩa consumer đã hoàn tất**, còn **consumer ACK không tạo exactly-once processing**. Publish attempts thiếu confirm có thể đã được broker commit và phải ghi `IN_DOUBT`; retry bằng business ID ổn định và consumer idempotent mới xử lý được trường hợp duplicate.

Một bài test đạt chất lượng cần **ledger ngoài broker**, fault precondition, fault verification, bounded polling, phục hồi cluster, đối soát từng event ID và báo cáo riêng **safety**, **availability** và **business correctness**. Kết luận chỉ đúng trong phạm vi lỗi, topology và cấu hình đã được kiểm tra.

## Tài liệu tham khảo

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — CLI Tools](https://www.rabbitmq.com/docs/cli)
- [Spring AMQP — Message Sending, Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
