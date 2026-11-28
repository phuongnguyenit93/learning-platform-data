# Thông điệp biến mất do sai binding, hết hạn hoặc auto acknowledgement

## 1. Một sự cố có ba khả năng hoàn toàn khác nhau

Hệ thống `Order Service` gửi sự kiện `OrderCreated` qua RabbitMQ để `Inventory Service` và `Billing Service` xử lý. Publisher ghi log `sent successfully`, nhưng người vận hành mở RabbitMQ Management UI không thấy message trong queue và database của consumer chưa có bản ghi tương ứng. Đội phát triển nhận định ngay: **“RabbitMQ làm mất message.”**

Trước khi kết luận, phải phân biệt ba con đường:

1. **Message chưa từng được định tuyến vào queue đích:** exchange nhận publish nhưng routing key/binding hoặc vhost sai; có thể bị drop vì unroutable nếu không có đường dự phòng.
2. **Message đã vào queue nhưng hết hạn:** message TTL của queue, expiration trên message hoặc policy làm broker loại message; tùy dead-letter configuration, message có thể đi vào DLQ hoặc bị mất khỏi luồng đang quan sát.
3. **Message đã được delivery rồi được coi là ACK quá sớm:** với RabbitMQ Java Client `autoAck=true` (AMQP `noAck`), broker không chờ consumer xử lý thành công; process chết sau lúc delivery có thể khiến nghiệp vụ chưa xong mà message không còn ở queue.

Ngoài ba nguyên nhân trọng tâm, queue trống có thể do consumer khác đã lấy message, `AcknowledgeMode.AUTO` ACK sau handler thành công, queue bị purge/delete, max-length/overflow policy, DLX, retry, TTL khác tầng, hoặc đơn giản là ứng dụng đang nhìn **sai vhost/cluster/queue**.

Bài thuộc chương **Chẩn đoán sự cố** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing qua Java/Spring AMQP, cùng publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và vận hành cụm.

**Mục tiêu học tập:**

- Xác định chính xác message bị mất ở ranh giới **publish → route → enqueue → expire/dead-letter → deliver → ACK → commit nghiệp vụ**.
- Hiểu publisher confirm ACK **khác** route success, consumer ACK và DB commit.
- Kiểm tra exchange, binding, routing key, vhost bằng những lệnh quan sát an toàn.
- Giải thích queue-level TTL, per-message TTL, dead-lettering, message expiration và giới hạn độ dài queue.
- Phân biệt rõ AMQP `autoAck=true`, Spring `AcknowledgeMode.NONE`, Spring `AcknowledgeMode.AUTO` và `MANUAL`.
- Xây ví dụ tái hiện sự cố và cách sửa bằng Java Client/Spring AMQP, có cơ chế publisher confirms, mandatory returns, idempotency và DLQ.
- Thiết kế test matrix và runbook xử lý mà **không purge/reset queue sản xuất**.

## 2. Bản đồ đời sống một message: “không thấy trong ready” chưa phải đã mất

```mermaid
flowchart TD
    A["Publisher basic.publish"] --> B["Exchange nhận và định tuyến"]
    B --> C{"Có queue phù hợp binding?"}
    C -->|Không| D["Unroutable: return nếu mandatory, hoặc drop/alternate exchange"]
    C -->|Có| E["Queue nhận message"]
    E --> F{"Message hết hạn / queue giới hạn?"}
    F -->|Có| G["Expire/overflow: DLX nếu cấu hình, hoặc bị loại"]
    F -->|Chưa| H["Broker deliver tới consumer"]
    H --> I{"ACK mode?"}
    I -->|"AMQP autoAck / noAck"| J["Broker coi delivery đã được ACK"]
    I -->|"Manual/container-controlled"| K["Chờ consumer ACK/NACK/reject"]
    K --> L["ACK sau xử lý => bỏ khỏi queue"]
    K --> M["NACK/reject: requeue hoặc dead-letter/drop"]
    J --> N["Process có thể crash trước business commit"]
```

### 2.1. Các trạng thái thường thấy

| Quan sát | Có thể có nghĩa gì? | Chưa chứng minh được điều gì? |
| --- | --- | --- |
| `messages_ready=0` | Không có message đang **chờ giao** tại thời điểm đọc. | Không chứng minh message chưa đến hoặc business đã xử lý xong. |
| `messages_unacknowledged > 0` | Có deliveries đã đưa tới consumers nhưng broker đang chờ ACK. | Không có nghĩa message đã DB commit. |
| `messages_ready` giảm đột ngột | Có consumer nhận, TTL/overflow loại, purge, move/retry hoặc thay topology. | Chưa biết nguyên nhân nếu thiếu log, counters, DLQ và audit. |
| Publisher nhận **confirm ACK** | Broker xử lý publish theo điều kiện xác nhận của exchange/queue type. | Không chứng minh queue đích đã nhận nếu chưa xét returned/unroutable. |
| Publisher nhận **basic.return** | Message mandatory không được route tới queue cuối cùng theo semantics routing áp dụng. | Không có nghĩa broker gửi confirm NACK; thường có thể kèm confirm ACK. |
| Consumer `@RabbitListener` log “received” | Handler đã bắt đầu xử lý delivery. | Không chứng minh DB commit hoặc ACK đã tới broker. |
| DLQ tăng | Message bị dead-letter theo một nguyên nhân như rejected, expired, maxlen. | Không xác định nguyên nhân nếu chưa đọc headers/queue policies. |
| DB chưa có record | Business side effect chưa hiện diện hoặc đang pending/rollback. | Không trực tiếp chứng minh RabbitMQ đã drop message. |

### 2.2. Phân biệt năm loại ID phục vụ điều tra

- `messageId` hoặc `eventId`: định danh logic bất biến của **cùng một sự kiện**, nên giữ qua retry.
- `correlationId`: liên kết một request/workflow hoặc RPC; nhiều events thuộc cùng workflow có thể có message IDs khác.
- `attemptId`/`CorrelationData.id`: định danh **mỗi lần publisher gửi**, giúp phân biệt confirm ACK/NACK/timeout.
- `traceId`: nối các spans khi trace context được propagate và sampling phù hợp, không thay khóa chống trùng nghiệp vụ.
- `deliveryTag`: chỉ có ý nghĩa trên **một AMQP channel**, không phải định danh toàn cục để truy một message.

**RabbitMQ không tự tạo một `messageId` duy nhất cho tất cả các messages và không tự deduplicate theo `messageId`.** Publisher cần đặt ID có chủ đích, consumer thực hiện idempotency theo durable store nếu nghiệp vụ yêu cầu.

## 3. Bước đầu incident: xác định scope trước khi thay đổi bất kỳ tài nguyên nào

Trước khi điều tra, chốt năm thông tin:

```text
Environment / cluster:  staging-rmq-a
Virtual host:           orders
Exchange:               orders.events.x
Routing key:            orders.created
Expected queue:         orders.created.q
Event/message ID:       evt-order-2026-0001
Correlation/workflow ID:order-flow-2026-123
Publish time (UTC):     2026-11-28T08:00:00Z (minh họa)
```

**Không** dùng message IDs có PII hoặc bí mật; ví dụ trên là dữ liệu giả.

Với quyền chỉ đọc, chụp snapshot:

```bash
# Các lệnh minh họa với vhost 'orders' đã tồn tại.
# Luôn kiểm tra help/field names theo phiên bản RabbitMQ thực tế.
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics listeners
rabbitmqctl cluster_status

rabbitmqctl list_queues -p orders \
  name type durable messages_ready messages_unacknowledged consumers

rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
rabbitmqctl list_policies -p orders
```

**Đừng chạy `purge_queue`, `delete_queue`, `reset`, `force_reset` hoặc sửa binding ngay lúc mới thấy `messages_ready=0`.** Việc xóa queue/message hoặc thay topology có thể làm mất bằng chứng và gây data loss thật.

### 3.1. Bắt đầu từ chính process publisher và consumer

Với Spring Boot/Java, cần biết:

- `spring.rabbitmq.addresses` hoặc `host/port` thực tế, load balancer và TLS.
- `virtual-host`, account, permissions `write`/`read`/`configure`.
- Exchange và routing key thực tế **ở thời điểm publish**, không chỉ giá trị trong code hiện tại.
- Queue name của `@RabbitListener` (hoặc `basicConsume`), container có bao nhiêu instances/consumers.
- `messageId`, `correlationId`, confirm/return outcome, timestamps và retry attempts.
- TTL/policies/queue arguments, DLX và dead-letter queue.

Một application log ghi `convertAndSend returned` chưa đủ chứng minh broker nhận. Phải phân biệt **đã gọi gửi**, **đã được broker xác nhận**, **đã route**, **đã delivery** và **đã commit nghiệp vụ**.

## 4. Nguyên nhân thứ nhất: sai exchange, routing key, binding hoặc vhost

### 4.1. Exchange nhận message không có nghĩa một queue đã nhận

AMQP publisher gửi đến **exchange**, không gửi trực tiếp đến một queue tùy ý (ngoại trừ dùng default exchange với routing key là queue name). Exchange định tuyến theo **loại exchange** và các bindings hiện tại:

| Exchange type | Quy tắc định tuyến | Sai sót thường gặp |
| --- | --- | --- |
| `direct` | Routing key bằng binding key. | Publish `orders.created.v1` nhưng binding là `orders.created`. |
| `topic` | Dùng pattern `*` (một từ) và `#` (0 hoặc nhiều từ), tách bởi dấu chấm. | Nhầm `orders.*` với `orders.#`, hoặc viết pattern sai cấp. |
| `fanout` | Gửi bản tới mọi queue được bind, bỏ qua routing key. | Queue chưa bind hoặc bind vào exchange khác. |
| `headers` | Match theo header rules; không dựa vào routing key. | Thiếu header hoặc giá trị/kiểu không khớp. |
| Default exchange `""` | Direct exchange có binding ngầm tới queue theo tên queue. | Dùng exchange mặc định nhưng routing key lại là event type, không phải queue name. |

Ví dụ với direct exchange:

```mermaid
flowchart LR
    P["Publisher: orders.created.v2"] --> E["direct exchange: orders.events.x"]
    E --> B{"Binding key = orders.created.v1"}
    B -->|"Không match"| U["Không đến orders.created.q"]
    E -. "Nếu có binding orders.created.v2" .-> Q["orders.created.q"]
```

Một message **unroutable** có thể bị broker bỏ qua nếu publisher không dùng `mandatory` và không có alternate exchange route phù hợp. Đây là lý do queue trống nhưng publisher vẫn tưởng đã gửi thành công.

### 4.2. Publisher confirm ACK không đồng nghĩa routed

Với AMQP 0-9-1:

1. Publisher bật confirm mode và gửi message.
2. Broker xử lý publish tới exchange.
3. Nếu message không được route và `mandatory=false`, broker có thể loại message nhưng vẫn gửi **confirm ACK**.
4. Nếu `mandatory=true` và message không được route sau các routing/alternate-exchange semantics liên quan, broker phát **`basic.return`**; publisher vẫn có thể nhận **confirm ACK** cho lần publish.

Vì vậy, chỉ gắn nhãn `publish_success=true` khi thấy confirm ACK mà không xử lý returns là **sai chuẩn đo lường delivery đến queue yêu cầu**.

| Outcome | Ý nghĩa đúng | Không nên kết luận |
| --- | --- | --- |
| Send call trả về | Client đã thực hiện thao tác gửi không lỗi đồng bộ. | Broker đã lưu hoặc route. |
| Confirm ACK + không return quan sát được | Broker xác nhận publish; không có return theo thiết lập mandatory/returns. | Business đã commit hoặc có đúng queue mong muốn nếu topology sai ngoài contract. |
| Confirm ACK + returned | Broker xử lý publish, nhưng publish mandatory không route đến queue phù hợp. | Consumer đã nhận. |
| Confirm NACK | Broker không xác nhận publish thành công. | Có thể tự retry không giới hạn và chắc chắn không trùng. |
| Timeout/connection closed trước confirm | **Unknown outcome:** broker có thể đã nhận/ghi nhưng confirm không tới client. | Chắc chắn chưa publish. |

### 4.3. Đọc binding đúng vhost

```bash
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
rabbitmqctl list_queues -p orders name type messages_ready consumers
```

So sánh ba tập:

```text
Producer (thực tế): exchange=orders.events.x, routingKey=orders.created
Broker:             source=orders.events.x, destination=orders.created.q
                    binding_key=orders.created
Consumer:           queue=orders.created.q, vhost=orders
```

Nếu producer/consumer dùng khác `vhost` (ví dụ `/` và `orders`), **hai queue trùng tên vẫn là hai tài nguyên độc lập**. Kiểm tra DNS/cluster/virtual host và effective configuration, không chỉ dựa vào tên resource trong screenshot Management UI.

### 4.4. Alternate exchange và default exchange

Khi có **alternate exchange** đã cấu hình, message không route ở exchange chính có thể được chuyển sang alternate exchange rồi vào queue dự phòng. Khi điều tra `mandatory` returns, cần xét toàn bộ routing chain thay vì cho rằng mọi message không match binding đầu tiên đều lập tức được return.

Nếu dùng default exchange `""`, routing key thường là **tên queue**:

```java
// Đúng cho default exchange nếu queue 'orders.created.q' tồn tại
// và producer có quyền publish phù hợp.
rabbitTemplate.convertAndSend("", "orders.created.q", body);
```

**Không** nhầm cách gửi này với direct exchange tùy chỉnh `orders.events.x`, nơi routing key được so với binding key do application/topology owner thiết lập.

## 5. Ngăn silent unroutable: mandatory returns, confirms và topology ownership

### 5.1. Spring Boot configuration

Ví dụ cho Java 17+, Spring Boot 3.x và Spring AMQP 3.x:

```yaml
spring:
  application:
    name: order-publisher
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`publisher-confirm-type: correlated` cho phép theo dõi từng publish attempt bằng `CorrelationData`. `publisher-returns: true` và `mandatory: true` cho phép nhận returned messages khi không route; kiểm tra đường callback/future của đúng phiên bản đang chạy. Vhost, exchange, binding và permissions phải thực sự tồn tại ở broker.

### 5.2. Topology lab: direct exchange và binding chính xác

```java
package example.troubleshooting;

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
public class LabTopology {
    public static final String EXCHANGE = "diag.orders.events.x";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "diag.orders.created.q";
    public static final String DLX = "diag.orders.dlx";
    public static final String DLQ = "diag.orders.failed.q";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("failed")
                .build();
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ordersFailedQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersFailedBinding(
            DirectExchange ordersDlx, Queue ordersFailedQueue) {
        return BindingBuilder.bind(ordersFailedQueue)
                .to(ordersDlx).with("failed");
    }

    @Bean
    Binding ordersBinding(DirectExchange ordersExchange, Queue ordersQueue) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange).with(ROUTING_KEY);
    }
}
```

Code trên khai báo topology chỉ trong profile `local`, gồm cả DLX/terminal DLQ để quan sát message bị reject (`requeue=false`). `RabbitAdmin` có thể tự declare khi auto-declaration được bật và account có quyền `configure`. Trong production cần **topology owner/IaC** rõ ràng, runtime publisher không nên được cấp admin chỉ để tự sửa lỗi binding. Tài nguyên cùng tên có arguments khác nhau có thể gây `PRECONDITION_FAILED`, không nên “xóa đi tạo lại” vì sẽ mất message.

### 5.3. CorrelationData và kết quả returned/confirm theo một publish attempt

Ví dụ `src/main/java/example/troubleshooting/ObservedPublisher.java`:

```java
package example.troubleshooting;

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
public class ObservedPublisher {
    private static final Logger log = LoggerFactory.getLogger(ObservedPublisher.class);

    private final RabbitTemplate template;

    public ObservedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public record SendOutcome(
            String eventId, String attemptId, String status) {}

    public CompletableFuture<SendOutcome> send(
            String eventId, String workflowId, String routingKey) {
        String attemptId = UUID.randomUUID().toString();
        CorrelationData cd = new CorrelationData(attemptId);
        CompletableFuture<SendOutcome> result = new CompletableFuture<>();
        long startedNanos = System.nanoTime();

        cd.getFuture().whenComplete((confirm, error) -> {
            String status;
            if (error != null || confirm == null) {
                status = "UNKNOWN";
            } else if (!confirm.isAck()) {
                status = "NACK";
            } else if (cd.getReturned() != null) {
                status = "RETURNED";
            } else {
                status = "ACK_NO_RETURN";
            }
            result.complete(new SendOutcome(eventId, attemptId, status));
            log.info("publish result eventId={} attemptId={} status={} durationMs={}",
                    eventId, attemptId, status,
                    TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startedNanos));
        });

        try {
            template.convertAndSend(
                    LabTopology.EXCHANGE,
                    routingKey,
                    "{\"eventType\":\"OrderCreated\",\"schemaVersion\":1}",
                    message -> {
                        var props = message.getMessageProperties();
                        props.setMessageId(eventId);
                        props.setCorrelationId(workflowId);
                        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        props.setContentType("application/json");
                        return message;
                    },
                    cd);
            log.info("send API returned eventId={} attemptId={} routingKey={}",
                    eventId, attemptId, routingKey);
        } catch (AmqpException error) {
            // Không suy rằng broker chắc chắn không thấy message.
            result.complete(new SendOutcome(eventId, attemptId, "UNKNOWN"));
            log.warn("send API failed eventId={} attemptId={} errorType={}",
                    eventId, attemptId, error.getClass().getSimpleName());
        }
        return result;
    }
}
```

**Cách hiểu ví dụ:**

- `eventId` giữ nguyên nếu phải gửi lại **cùng sự kiện logic**; `attemptId` mới cho mỗi lần gửi.
- `ACK_NO_RETURN` chỉ cho biết confirm ACK và không quan sát được returned message trong cấu hình mandatory/returns tương ứng; không tự xác nhận business processed.
- `RETURNED` là một kết quả cần điều tra routing, ngay cả khi confirm ACK. Không được đưa nó vào số `delivered_success_total`.
- Lời gọi `convertAndSend` trả về **không** kết luận broker đã route; phải xem callback/future.
- Callback có thể chạy trên thread khác; không đặt DB/HTTP I/O nặng vào callback. Trong ví dụ, log và complete future là thao tác nhẹ.
- `CompletableFuture` trong ví dụ chưa có **timeout riêng**, pending limit, durable outbox hay reconnect strategy. Trong production cần xử lý deadline và trạng thái unknown; timeout không phải bằng chứng broker chưa nhận.
- `CorrelationData.getReturned()` chỉ có ý nghĩa khi publisher returns/mandatory được cấu hình đúng và version Spring AMQP kết hợp kết quả như mong đợi; phải kiểm thử trên version thực tế.

### 5.4. Hai lời gọi để tái hiện binding đúng và binding sai

```java
String eventId1 = UUID.randomUUID().toString();
String eventId2 = UUID.randomUUID().toString();

// Binding đúng (direct exchange).
publisher.send(eventId1, "flow-lab-1", "orders.created");

// Sai key => không match binding "orders.created".
publisher.send(eventId2, "flow-lab-2", "orders.created.v2");
```

Đây là mảnh code cần `publisher` và imports trong lớp gọi. Với `mandatory=true`, lần gửi thứ hai **nên có returned message** nếu không có alternate exchange/binding nào khác route nó. Đừng chạy thử routing key sai trên exchange production nơi có alternate exchange hoặc binding `#` bao phủ mọi key, vì kết quả sẽ khác lab.

### 5.5. Vì sao xác nhận không đủ nếu định nghĩa topology sai?

Ngay cả publish có confirm ACK + không returned vẫn có thể tới **một queue khác với queue nghiệp vụ mong đợi** nếu exchange được bind sai. Broker không biết “đúng theo yêu cầu nghiệp vụ” là queue nào; nó chỉ áp dụng định nghĩa hiện tại.

Vì vậy:

1. Có **topology contract** dạng IaC/version-controlled, ownership và review binding changes.
2. Trong integration test, khai báo exchange/queue/binding theo contract rồi publish event ID test.
3. Consumer xác minh event ID đến đúng queue và business state được commit.
4. Bật publisher confirms, mandatory returns; sử dụng DLQ/alternate exchange theo yêu cầu.
5. Theo dõi `messages_ready`/`unacknowledged`/consumers trên queue đúng **vhost**.

**Không** sửa binding bằng cách thêm `#` cho một topic exchange production nếu điều đó khiến dữ liệu nhạy cảm được fan-out sang queue không có quyền xử lý.

## 6. Nguyên nhân thứ hai: TTL khiến message hết hạn trước khi consumer nhận

RabbitMQ có nhiều kiểu “hạn sử dụng”, cần phân biệt:

| Cơ chế | Áp dụng lên | Hành vi chính | Nhầm lẫn thường gặp |
| --- | --- | --- | --- |
| **Per-message TTL / expiration** | Từng message khi được enqueue. | Message không được giữ trong queue quá thời gian hiệu lực được quy định; có thể expired/dead-lettered. | Nghĩ rằng property này là timeout của `@RabbitListener`. |
| **Queue-level message TTL** (`x-message-ttl` / policy `message-ttl`) | Messages trong queue áp dụng policy/argument. | Giới hạn tuổi tối đa của messages khi chờ ở queue. | Không kiểm tra policy đang áp ngầm lên queue. |
| **Queue expiration** (`x-expires` / policy `expires`) | **Bản thân queue** sau khoảng thời gian không được sử dụng theo semantics RabbitMQ. | Queue có thể tự bị xóa; messages trong queue theo đó không còn. | Nhầm `expires` với message TTL. |
| **Max-length / max-length-bytes** | Sức chứa queue. | Queue overflow có thể loại message hoặc từ chối publish theo chính sách. | Quy lỗi “TTL” khi thực tế queue đã chạm giới hạn. |
| **Consumer application deadline** | Request/processing logic của app. | Ứng dụng ngừng chờ hoặc xử lý timeout theo code. | Tưởng deadline trong Java tự là broker message TTL. |

RabbitMQ message TTL thường tính theo **mili-giây** trong các thuộc tính/policies tương ứng; per-message `expiration` được biểu diễn dưới dạng **chuỗi chứa số mili-giây** ở AMQP basic properties. Cần xác minh version/client semantics và giá trị thực tế, không gửi một object `Duration` hay chuỗi `"5s"` vào AMQP expiration rồi giả định broker sẽ diễn giải như Spring properties.

### 6.1. TTL bắt đầu ở đâu?

Với message được route vào queue:

1. Producer publish message.
2. Exchange định tuyến tới một hay nhiều queues.
3. Mỗi bản trong queue chịu TTL/retention policy của **queue nhận** và per-message expiration nếu có.
4. Nếu message quá tuổi và chưa được giao, broker có thể loại hoặc dead-letter nó theo cấu hình.

Điều này khác với **transaction deadline của consumer**. Nếu message đã được delivery và đang ở trạng thái `unacknowledged`, thay đổi queue TTL không phải một cơ chế đáng tin cậy để ngắt handler đang chạy. Broker không tự undo DB transaction của consumer khi TTL đã quá.

### 6.2. Ví dụ: backlog làm message “biến mất”

```text
T0:             Producer publish evt-101 vào orders.created.q
Queue TTL:      3.000 ms
Consumer:       Down / không có worker trong 6 giây
T0 + 3 s:       evt-101 trở thành expired
T0 + 6 s:       Consumer khởi động, queue không còn evt-101 ở ready
```

Nếu queue **không có DLX phù hợp**, expired message có thể bị bỏ. Nếu có DLX/DLQ được cấu hình đúng, nó có thể nằm ở queue dead-letter thay vì queue chính. Nếu DLX/routing bị sai, message cũng có thể không xuất hiện trong DLQ mong đợi.

### 6.3. Queue TTL và per-message TTL cùng tồn tại

Nếu một queue giới hạn message TTL `10.000 ms`, còn message cụ thể có expiration `3.000 ms`, thời hạn hiệu lực của message thường là **giới hạn chặt hơn**, tức khoảng 3 giây trong ví dụ. Nếu per-message là 60 giây nhưng queue giới hạn 10 giây thì queue-level TTL vẫn có thể khiến message expired sau khoảng 10 giây.

**Không dùng TTL như cơ chế thay thế idempotency hoặc business deadline:** việc message được expired ở broker không hủy side effect đã bắt đầu ở một consumer trước đó.

### 6.4. Thời điểm broker loại expired message có thể không ngay tức thì

Việc message trở thành **eligible for expiry** và thời điểm nó thực sự bị dọn khỏi queue/metrics không phải lúc nào cũng trùng từng mili-giây. Một số queue types và tình huống backlog thực hiện kiểm tra/loại bỏ ở những mốc thích hợp, ví dụ khi message đến đầu hàng đợi hoặc khi có sự kiện queue liên quan.

Vì vậy:

- Không viết assertion integration test: “sau đúng `3.000 ms` message chắc chắn đã biến mất khỏi `messages_ready`”.
- Dùng polling với deadline và kiểm tra message đã vào DLQ hoặc bị loại theo semantics queue type/version.
- Với nhiều message có TTL khác nhau, không suy thứ tự loại bỏ phải hoàn toàn theo expiration timestamp.
- Khi thay TTL policy trên queue đang có backlog, phải đánh giá tác động đến **messages đã enqueue** theo RabbitMQ version và policy behavior, thay vì giả định chỉ message mới chịu ảnh hưởng.

## 7. Cấu hình TTL và DLX trong môi trường lab

Để quan sát message expired mà không mất dấu, có thể cấu hình một **dead-letter exchange (DLX)** và queue chẩn đoán riêng. Mẫu Spring AMQP:

```java
package example.troubleshooting;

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
public class TtlLabTopology {
    public static final String MAIN_X = "diag.ttl.x";
    public static final String MAIN_Q = "diag.ttl.q";
    public static final String DLX = "diag.ttl.dlx";
    public static final String DLQ = "diag.ttl.failed.q";

    @Bean
    DirectExchange ttlExchange() {
        return new DirectExchange(MAIN_X, true, false);
    }

    @Bean
    DirectExchange ttlDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ttlMainQueue() {
        return QueueBuilder.durable(MAIN_Q)
                .ttl(3_000)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("expired")
                .build();
    }

    @Bean
    Queue ttlDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ttlMainBinding(
            Queue ttlMainQueue, DirectExchange ttlExchange) {
        return BindingBuilder.bind(ttlMainQueue)
                .to(ttlExchange).with("orders.created");
    }

    @Bean
    Binding ttlDeadLetterBinding(
            Queue ttlDeadLetterQueue,
            DirectExchange ttlDeadLetterExchange) {
        return BindingBuilder.bind(ttlDeadLetterQueue)
                .to(ttlDeadLetterExchange).with("expired");
    }
}
```

Trong ví dụ:

- Main queue durable, có queue-level message TTL 3.000 ms.
- Khi message expired, broker sẽ cố dead-letter sang `diag.ttl.dlx` với routing key `expired`.
- Binding từ DLX tới DLQ phải tồn tại và publisher/queue configuration phải hợp lệ; **chỉ khai báo DLX không đảm bảo mọi expired message sẽ được lưu an toàn vào DLQ** trong mọi lỗi.
- Ví dụ tạo queue arguments trong code để lab dễ nhìn. Trên production, RabbitMQ thường khuyến nghị **policies** cho TTL/DLX để có thể thay đổi vận hành mà không phải redeclare queue với `x-arguments` khác. Chính sách cần change approval và rollout có kiểm soát.
- Không đặt TTL ba giây lên queue nghiệp vụ thật chỉ để tái hiện sự cố.

### 7.1. Gửi message có expiration riêng

```java
import org.springframework.amqp.core.MessageDeliveryMode;

rabbitTemplate.convertAndSend(
        TtlLabTopology.MAIN_X,
        "orders.created",
        "{\"eventType\":\"OrderCreated\",\"schemaVersion\":1}",
        message -> {
            var props = message.getMessageProperties();
            props.setMessageId("evt-ttl-test-101");
            props.setExpiration("1000"); // 1.000 ms, ngắn hơn queue TTL 3.000 ms
            props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            props.setContentType("application/json");
            return message;
        });
```

Đây là mảnh code tích hợp với `RabbitTemplate` đã có; chưa đợi publisher confirm. Để làm test, hãy đo confirms/returns riêng và **không khởi động consumer main queue** trước khi message expired. Nếu một consumer hoạt động và nhận ngay, message có thể được giao trước khi hết hạn; điều đó **không** phản bác TTL.

### 7.2. Kiểm tra policy và arguments thực tế

```bash
# Lệnh chỉ đọc.
rabbitmqctl list_queues -p orders name arguments policy \
  messages_ready messages_unacknowledged
rabbitmqctl list_policies -p orders
```

Trường `policy` và `arguments` phụ thuộc khả năng `list_queues` của phiên bản; kiểm tra `rabbitmqctl help list_queues`. Một queue được khai báo từ trước có thể đã chịu policy TTL trong Management nhưng source code Java mới không còn nhắc TTL.

Ví dụ policy TTL/DLX chỉ dành cho một queue **lab** (lệnh dưới đây **thay đổi broker state**):

```bash
# CHỈ TRONG LAB: không chạy trên production.
# Kiểm tra syntax rabbitmqctl help set_policy theo phiên bản.
rabbitmqctl set_policy -p orders lab-ttl '^diag[.]ttl[.]q$' \
  '{"message-ttl":3000,"dead-letter-exchange":"diag.ttl.dlx","dead-letter-routing-key":"expired"}' \
  --apply-to queues
```

Khi vừa có `x-arguments` vừa có policy, cách ưu tiên/áp dụng cần được đối chiếu theo docs của RabbitMQ version (thường optional argument do client set có thể ưu tiên regular user policy, còn operator policy đặt giới hạn riêng). Không đặt cả TTL hardcoded trong code và policy khác giá trị rồi tự cho rằng policy luôn thắng.

## 8. Đọc dấu vết expired message và lý do dead-letter

### 8.1. Vì sao message không còn ở main queue nhưng DLQ có dữ liệu?

Dead-lettering là cơ chế broker republish message sang một dead-letter exchange khi xuất hiện điều kiện phù hợp, ví dụ:

- Consumer `basic.reject` hoặc `basic.nack` với `requeue=false`.
- Message expired do TTL.
- Queue vượt giới hạn length/bytes theo overflow strategy tương ứng.
- Một số giới hạn/chính sách riêng của quorum queues, tùy RabbitMQ version.

Dead-letter exchange vẫn là **exchange**: cần binding/routing phù hợp tới DLQ. Nếu khai báo DLX sai tên, không có binding nhận, thiếu permission trong tình huống tương ứng hoặc đích không khả dụng, **không** được cam kết message sẽ luôn nằm trong DLQ.

### 8.2. `x-death` giúp xác định nguồn gốc, nhưng phải đọc đúng

RabbitMQ thường ghi metadata `x-death` vào headers khi dead-letter message. Metadata có thể chứa:

| Trường | Ý nghĩa thường gặp | Lưu ý |
| --- | --- | --- |
| `reason` | Lý do dead-letter, ví dụ `expired`, `rejected`, `maxlen`. | Không suy mọi message DLQ đều do exception handler. |
| `queue` | Queue nơi sự kiện dead-lettering xảy ra. | Có thể có nhiều queues trong chuỗi retry/DLQ. |
| `exchange` | Exchange trước khi dead-letter. | Đối chiếu routing chain/vhost. |
| `routing-keys` | Các routing keys gắn với message trước khi dead-letter. | Có thể bị sửa bởi dead-letter routing key. |
| `count` | Số lần chết được gộp theo một số đặc tính trong headers. | **Không** bằng số lần Spring Retry gọi method. |
| `time` / `first-time` / `last-time` | Các mốc thời gian trong các bản/protocol có hỗ trợ. | Không giả định cùng format ở mọi RabbitMQ versions. |

Ví dụ **minh họa**, không phải JSON RabbitMQ chuẩn được bảo đảm nguyên vẹn:

```json
{
  "messageId": "evt-ttl-test-101",
  "queue": "diag.ttl.failed.q",
  "headers": {
    "x-first-death-queue": "diag.ttl.q",
    "x-first-death-reason": "expired",
    "x-death": [
      {
        "queue": "diag.ttl.q",
        "reason": "expired",
        "count": 1
      }
    ]
  }
}
```

Trong Java AMQP, headers là các giá trị AMQP với kiểu dữ liệu thực tế; không nên lấy một JSON ví dụ rồi giả định `MessageProperties.getHeaders().get("x-death")` đã là một chuỗi JSON. Dùng serializer/logging converter có kiểm soát và chỉ xuất metadata không nhạy cảm. RabbitMQ có thể thêm `x-first-death-*`, `x-last-death-*` hoặc đổi cách trình bày theo phiên bản/protocol.

### 8.3. Không “peek” production queue bằng cách consume dữ liệu thật

RabbitMQ Management UI/API có chức năng lấy message, nhưng **lấy message là thao tác broker delivery**, không phải một phép đọc database hoàn toàn vô tác động. Tùy `ackmode` và giao thức, nó có thể khiến message bị ACK, requeue, thay trạng thái hoặc mất thứ tự.

Trong production:

- Ưu tiên đọc **metadata**, metrics, queue policy, log headers đã redacted và DLQ observation có kiểm soát.
- Nếu thật sự cần lấy payload khỏi DLQ, dùng công cụ quarantine được phê duyệt, account read-only theo yêu cầu (nhưng AMQP “read” vẫn có thể tiêu thụ), chế độ no-destructive/requeue phù hợp và kế hoạch restore/order rõ ràng.
- Không ấn nút “Get messages” tùy tiện rồi chọn **ack** khi mục tiêu chỉ là quan sát.
- Đừng tự re-publish poison message từ DLQ về main queue vô hạn; xác định nguyên nhân, sửa schema/handler rồi replay bounded/idempotent.

### 8.4. TTL, dead-lettering và độ bền không phải lúc nào cũng tuyệt đối

Thông thường DLX được broker xử lý khi dead-letter, nhưng **mức bảo đảm truyền từ source queue sang DLQ** phụ thuộc queue type, phiên bản, dead-letter strategy và trạng thái đích. Đặc biệt, trong một số chế độ việc republish nội bộ có thể không bảo đảm at-least-once khi queue đích không khả dụng; quorum queue có hỗ trợ chế độ at-least-once dead-lettering theo điều kiện cấu hình tương ứng.

Với messages bắt buộc không mất:

1. Chọn queue type và dead-letter strategy có bảo đảm phù hợp.
2. Xác minh DLX/queue/binding/permissions trước deploy.
3. Giám sát dead-letter failures, DLQ capacity và queue overflow.
4. Dùng outbox/replay và reconciliation nếu RPO không cho phép silent loss.
5. Thực hành kịch bản DLX target unavailable trong **lab**, không suy từ việc mọi test happy path đều pass.

## 9. Nguyên nhân thứ ba: consumer auto acknowledgement quá sớm

Trong RabbitMQ có **hai ngữ cảnh sử dụng từ “auto”** thường bị nhầm:

| Cơ chế | Tên trong API | Broker đợi consumer xử lý xong trước khi ACK? | Khi handler crash sau delivery |
| --- | --- | --- | --- |
| **AMQP automatic acknowledgement** | Java Client `basicConsume(queue, true, ...)`; `autoAck=true`/`noAck=true`. | **Không.** Delivery được xem là đã xác nhận ngay khi broker gửi. | Message thường **không** được requeue chỉ vì handler crash. |
| **Spring AMQP NONE** | `AcknowledgeMode.NONE`; `acknowledge-mode: none`. | **Không.** Tương ứng RabbitMQ automatic/noAck. | Có nguy cơ mất message nếu consumer xử lý chưa xong. |
| **Spring AMQP AUTO** | `AcknowledgeMode.AUTO`; `acknowledge-mode: auto`. | **Có cơ chế ACK do listener container quản lý sau khi listener thành công**; không phải broker noAck. | Khi exception, container có thể reject/nack/requeue theo config/recoverer; không tự coi đã hoàn tất. |
| **Spring AMQP MANUAL** | `AcknowledgeMode.MANUAL`; `acknowledge-mode: manual`. | Ứng dụng gọi `basicAck/basicNack/basicReject` một cách rõ ràng. | Nếu chưa ACK và connection/channel đóng, delivery có thể được redeliver. |

**Đây là phần quan trọng nhất của bài:** `@RabbitListener(acknowledge-mode=AUTO)` trong Spring **không** đồng nghĩa Java Client `autoAck=true`. Chúng có semantics khác, nên kết luận “mất message vì auto ACK” phải dựa vào **configuration thực tế**.

### 9.1. Sơ đồ so sánh vòng đời

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant J as Java Client autoAck=true
    participant S as Spring AUTO container
    participant D as Business DB
    B->>J: Deliver evt-101 (noAck)
    Note over B,J: Broker coi delivery là được ACK
    J->>D: DB write (có thể lỗi/crash)
    Note over J: Broker không đợi business result
    B->>S: Deliver evt-102 (chờ ACK)
    S->>D: Gọi handler/service
    D-->>S: Transaction commit
    S-->>B: ACK do container xử lý khi listener thành công
```

Sơ đồ Spring là khái quát cho xử lý thành công. Khi kết hợp external transactions, retry interceptors hoặc async listener, thời điểm ACK tùy configuration và API contract; không nên hiểu container ACK là một giao dịch nguyên tử với database nếu không có thiết kế transaction/idempotency tương ứng.

### 9.2. Java Client `autoAck=true`: cách làm dễ gây silent loss

Mảnh code minh họa:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

Channel channel = connection.createChannel();
DeliverCallback callback = (consumerTag, delivery) -> {
    String payload = new String(delivery.getBody(), StandardCharsets.UTF_8);
    // Dù transaction DB dưới đây chưa commit, broker đã coi delivery được ACK.
    businessService.saveOrder(payload);
};
channel.basicConsume("diag.orders.created.q", true, callback, consumerTag -> {});
```

Đây là mảnh code cần `connection` và `businessService` của một ứng dụng. Tham số thứ hai `true` là **autoAck** ở RabbitMQ Java Client. Nếu `saveOrder(...)` ném exception hoặc process chết sau lúc nhận delivery, broker **không dựa vào lỗi đó để phát lại message** vì không còn outstanding manual ACK.

Mô hình này có thể phù hợp cho dữ liệu **có thể mất** (telemetry best-effort, thông báo có thể dựng lại), nhưng nguy hiểm với thanh toán, đặt hàng, trừ tồn kho hoặc event bắt buộc không mất.

### 9.3. Raw Java Client với manual ACK

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

Channel channel = connection.createChannel();
channel.basicQos(10);

DeliverCallback callback = (consumerTag, delivery) -> {
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
    String payload = new String(delivery.getBody(), StandardCharsets.UTF_8);

    try {
        businessService.commitIdempotently(payload);
        channel.basicAck(deliveryTag, false);
    } catch (InvalidBusinessEventException terminalError) {
        // Nếu queue có DLX, broker có thể dead-letter; nếu không, message bị bỏ.
        channel.basicReject(deliveryTag, false);
    } catch (Exception transientOrUnknownError) {
        // Demo chọn không requeue ngay để tránh vòng lặp nóng.
        // Production: retry bounded, DLQ và phân loại lỗi phải được thiết kế.
        channel.basicNack(deliveryTag, false, false);
    }
};

channel.basicConsume("diag.orders.created.q", false, callback, consumerTag -> {});
```

Đoạn này là logic minh họa; `businessService` và `InvalidBusinessEventException` phải do dự án cung cấp. Ở đây `basicConsume(..., false, ...)` yêu cầu **explicit ACK**. `basicQos(10)` giới hạn các deliveries chưa được ACK theo phạm vi QoS tương ứng; cần xác định concurrency và prefetch cho consumer thực.

**Điểm an toàn:**

- Gọi `basicAck(deliveryTag, false)` trên đúng **channel đã nhận delivery** sau khi business operation bền vững.
- Đừng dùng `deliveryTag` như global event ID hoặc ACK lại một tag đã ACK.
- `basicNack(..., false, true)` requeue tức thì có thể tạo vòng lặp CPU cao với poison message; ví dụ dùng `false` để hướng terminal failure sang DLQ nếu có.
- `basicReject(..., false)` cần DLX nếu muốn giữ message để điều tra; không có DLX thì có thể bị drop.
- RabbitMQ Java `Channel` không thread-safe cho việc dùng tùy tiện đồng thời; nếu đưa delivery sang worker thread, phải quản lý ACK/channel lifecycle đúng, không dùng một channel chung trên nhiều thread không phối hợp.
- `basicAck` là frame client gửi tới broker, **không có publisher-confirm-style ACK hồi đáp**. Nếu connection chết sát thời điểm ACK, redelivery vẫn có thể xảy ra; idempotency là bắt buộc khi cần bảo đảm không lặp side effect.

### 9.4. Spring Boot: `acknowledge-mode` thể hiện semantics

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        default-requeue-rejected: false
```

Ý nghĩa:

- `acknowledge-mode: auto`: Spring listener container quản lý ACK khi method thành công; **không phải AMQP noAck**.
- `default-requeue-rejected: false`: những exceptions được xử lý ở nhánh reject theo container/error-handler thường không requeue vô hạn, có thể dead-letter theo DLX. Nó không thay thế bounded retry/exception classification; đặc biệt failure trong conversion/error handler/recoverer cần test riêng.
- `prefetch: 20`: mỗi consumer có thể giữ nhiều messages chưa ACK; queue `messages_ready` có thể giảm khi messages đã được **delivered** nhưng còn `messages_unacknowledged`.

Trái lại, cấu hình:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: none
```

thường tương ứng RabbitMQ **noAck/autoAck**; nếu handler lỗi sau delivery, broker không tự requeue do handler failure. Đây mới là trường hợp Spring gần giống Java Client `basicConsume(..., true, ...)`.

### 9.5. Spring `@RabbitListener` và commit nghiệp vụ

```java
package example.troubleshooting;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("auto-consumer")
public class OrderListener {
    private static final Logger log = LoggerFactory.getLogger(OrderListener.class);
    private final OrderProcessor processor;

    public OrderListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(queues = LabTopology.QUEUE)
    public void onOrderCreated(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        log.info("consume.received eventId={} redelivered={}",
                eventId, message.getMessageProperties().isRedelivered());

        // Phải commit side effect bền vững / deduplicate trước khi return.
        processor.commitOnce(eventId, message.getBody());
        log.info("consume.business_committed eventId={}", eventId);
        // Khi listener trả về không lỗi, container AUTO xử lý ACK.
    }
}
```

`OrderProcessor` là service ứng dụng được tự triển khai, ví dụ method `@Transactional commitOnce(...)` lưu processed-event row có unique key và cập nhật tồn kho trong cùng transaction DB. Ví dụ này **chưa phải project biên dịch độc lập** vì chưa định nghĩa service/DB, nhưng minh họa đúng thứ tự business commit trước listener return.

Nếu `commitOnce` throw exception, Spring AUTO không đơn giản ACK thành công rồi bỏ qua; container áp dụng retry/nack/requeue/recoverer theo cấu hình. **Đừng catch exception rồi chỉ log** mà không ném lại hoặc có một quyết định ACK/terminal failure rõ ràng:

```java
// ANTI-PATTERN khi dùng Spring AcknowledgeMode.AUTO:
try {
    processor.commitOnce(eventId, payload);
} catch (Exception error) {
    log.error("DB failed but swallowed: {}", error.toString());
}
// Method return "thành công" => container có thể ACK dù DB chưa commit.
```

Đây là dạng **application-level premature ACK** ngay cả khi không dùng RabbitMQ autoAck=true. Cần phân biệt lỗi cấu hình `NONE` với lỗi code **nuốt exception** trong `AUTO`.

## 10. Spring MANUAL: ACK sau business commit và xử lý terminal failure

`AcknowledgeMode.MANUAL` phù hợp khi listener phải quyết định ACK/NACK rõ ràng. Ví dụ Spring Boot 3.x:

```java
package example.troubleshooting;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualListenerConfiguration {
    @Bean
    SimpleRabbitListenerContainerFactory manualRabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

Và một listener minh họa:

```java
package example.troubleshooting;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("manual-consumer")
public class ManualOrderListener {
    private static final Logger log = LoggerFactory.getLogger(ManualOrderListener.class);
    private final OrderProcessor processor;

    public ManualOrderListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
            queues = LabTopology.QUEUE,
            containerFactory = "manualRabbitListenerContainerFactory")
    public void consume(Message message, Channel channel) throws IOException {
        var props = message.getMessageProperties();
        long tag = props.getDeliveryTag();
        String eventId = props.getMessageId();

        try {
            if (eventId == null || eventId.isBlank()) {
                throw new InvalidBusinessEventException("eventId required");
            }
            processor.commitOnce(eventId, message.getBody());
        } catch (InvalidBusinessEventException poison) {
            channel.basicReject(tag, false); // DLX nếu được cấu hình.
            log.warn("consume.rejected eventId={} errorType={}",
                    eventId, poison.getClass().getSimpleName());
            return;
        } catch (Exception error) {
            // Demo terminal reject. Production: retry bounded, backoff và DLQ.
            channel.basicNack(tag, false, false);
            log.error("consume.nacked eventId={} errorType={}",
                    eventId, error.getClass().getSimpleName());
            return;
        }

        // Tách lệnh ACK khỏi try xử lý nghiệp vụ:
        // nếu chính basicAck ném IOException, không cố NACK lại trên channel
        // có thể đang đóng; connection recovery/redelivery sẽ xử lý bất định.
        channel.basicAck(tag, false);
        log.info("consume.ack_requested eventId={}", eventId);
    }
}
```

Các đoạn code này là ví dụ tích hợp, cần tự định nghĩa `OrderProcessor`, `InvalidBusinessEventException` và các beans khác. **Đặc biệt khi `basicAck/basicReject/basicNack` ném IOException hoặc connection bị cắt, đừng coi broker đã chắc chắn ghi nhận trạng thái.** Có thể xảy ra redelivery sau commit; consumer phải idempotent.

### 10.1. Thứ tự bảo đảm nghiệp vụ

```text
Valid message:
  Validate schema/event ID
  -> Transaction BEGIN
  -> INSERT processed_event(eventId) [unique]
  -> Apply business state change
  -> Transaction COMMIT
  -> Channel.basicAck(deliveryTag, false)

Crash trước DB COMMIT:
  -> transaction rollback
  -> broker có thể redeliver nếu chưa ACK

Crash sau DB COMMIT nhưng trước ACK được broker xử lý:
  -> broker có thể redeliver
  -> unique(eventId) chặn side effect trùng
  -> ACK lại một delivery mới với deliveryTag mới
```

Không có **một transaction ACID chung mặc định** giữa RabbitMQ consumer ACK và database commit. Vì thế không thể đảm bảo exactly-once side effects chỉ bằng `acknowledge-mode: manual`; cần durable dedup/transaction và xử lý retry.

### 10.2. Idempotency với unique constraint

Ví dụ schema cho DB quan hệ, minh họa ý tưởng:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Nghiệp vụ xử lý:

1. Tạo transaction DB.
2. Thử `INSERT` khóa `(consumer_name, event_id)`.
3. Nếu duplicate key **đã commit**: không thực hiện side effect lần nữa; return trạng thái “already processed” để ACK delivery mới.
4. Nếu insert thành công: cập nhật database/ledger trong **cùng transaction**.
5. Commit transaction rồi ACK broker.

Nếu database trả duplicate key trong một transaction đã đánh dấu rollback-only, phải xử lý đúng semantics của DB/ORM (ví dụ dùng atomic insert-if-absent rồi kiểm tra kết quả) thay vì tiếp tục commit một transaction lỗi. Với các side effects ngoài DB như gọi payment gateway, cần idempotency key ở hệ thống ngoài, saga hoặc outbox; unique constraint trong DB nội bộ **không tự bảo vệ** side effect HTTP đã xảy ra.

### 10.3. Terminal failure không được nuốt mất

Nếu payload schema sai, consumer nên ghi error classification, routing/headers, event ID và chuyển đến DLQ/quarantine được giám sát; một message luôn fail không nên requeue tức thì không giới hạn.

Với lỗi tạm thời như DB timeout, dùng bounded retry/backoff và terminal DLQ, hoặc delayed retry pipeline được kiểm tra chống vòng lặp. **Không** coi mọi Exception đều “poison” mà drop ngay; cần một retry matrix theo error types.

### 10.4. `messages_unacknowledged` không tự hết nhờ TTL

Một delivery đã được gửi tới consumer và đang chờ ACK có thể khiến queue `messages_ready` về 0 trong khi `messages_unacknowledged` tăng. TTL dành cho messages trong queue **không phải cơ chế cancel công việc của consumer** hoặc time limit cứng cho handler.

Khi một consumer bị treo nhưng connection vẫn mở, message có thể nằm ở trạng thái unacked; RabbitMQ có cơ chế consumer delivery acknowledgement timeout tùy version/configuration, nhưng không nên dựa vào đó thay cho **client application timeout, bounded concurrency và giám sát unacked age**. Nếu timeout làm channel đóng, deliveries chưa ACK có thể được requeued/redelivered.

## 11. Những lý do khác khiến message “không thấy trong main queue”

### 11.1. Consumer cạnh tranh đã nhận trước

Một queue có nhiều competing consumers chỉ gửi **mỗi delivery tới một consumer tại một thời điểm** theo scheduling của broker. Nếu `Billing Service` lỡ subscribe vào `orders.created.q` của Inventory, nó có thể nhận/ACK event thay Inventory. Trường hợp có nhiều ứng dụng cần **mỗi ứng dụng có bản riêng**, hãy dùng **nhiều queues** cùng bind vào exchange, không dùng chung một queue để broadcast.

```mermaid
flowchart LR
    P["Publisher OrderCreated"] --> E["fanout/topic exchange"]
    E --> IQ["inventory.orders.q"]
    E --> BQ["billing.orders.q"]
    IQ --> IC["Inventory consumers: competing cùng một queue"]
    BQ --> BC["Billing consumers: competing cùng một queue"]
```

Nếu hai services vô tình consume cùng một queue, `messages_ready=0` có thể là do service kia đã ACK message. Kiểm tra consumer registration, connection/user/client properties, delivery logs và side effects, không quy ngay cho TTL.

### 11.2. Queue bị xóa, tự xóa hoặc hết hạn

- `auto-delete` queue có lifecycle gắn với consumers theo semantics RabbitMQ; khi queue bị xóa, messages trong đó cũng mất.
- `exclusive` queue chỉ dùng cho connection chủ sở hữu, thường có lifecycle ngắn; khi connection đóng, resource có thể bị xóa.
- `x-expires`/`expires` là **queue expiration**, khác message TTL.
- `purge` và `delete` do người vận hành hoặc automation thực hiện là **thao tác thay đổi dữ liệu**, cần audit.
- `RabbitAdmin`/topology provisioning có thể declare queue sai parameters; đừng xóa queue để “fix” `PRECONDITION_FAILED` nếu nó đang giữ dữ liệu.

Khi queue không tồn tại, phải điều tra **audit/definitions/IaC, app startup hooks, queue flags và phiên bản**; không suy rằng message đã expired.

### 11.3. Queue max-length/overflow policy

Queue có giới hạn:

```text
x-max-length
x-max-length-bytes
overflow = drop-head / reject-publish / reject-publish-dlx (nếu version hỗ trợ)
```

thì message có thể bị loại hoặc publisher bị từ chối theo chiến lược. Dead-lettering của overflow cũng cần DLX/routing phù hợp. Đọc policy và queue arguments, xem publisher NACK/return (nếu có theo semantics) và metrics `drop`/`dead-letter` của version. Không dùng queue `messages_ready` làm bằng chứng duy nhất.

### 11.4. DLX chain hoặc retry queue đang giữ message

Message đã được chuyển từ main queue sang retry queue/DLQ bởi reject, TTL hoặc một republisher ứng dụng. `messageId`/`correlationId` có thể còn, nhưng **queue name/routing key** thay đổi. Khi tìm, phải theo **tất cả các queue liên quan** qua routing/DLX topology:

```text
orders.main.q
  -> orders.retry.q (delay TTL)
  -> orders.main.q (retry bounded)
  -> orders.failed.q (terminal DLQ)
```

**Cảnh báo:** không thiết kế chu trình TTL/DLX lặp vô hạn để “đảm bảo retry” — có thể tạo hot loop, giữ backlog khổng lồ và không bao giờ có terminal failure. Cần attempts budget, idempotency, backoff và giám sát.

### 11.5. Message non-persistent, classic queue/cluster failover

Message được publish `transient` vào một classic queue có thể không còn sau broker restart/crash theo durability semantics. Một queue `durable` chỉ lưu metadata tồn tại qua restart, **không tự biến mọi message transient thành persistent**. Với quorum queue, durability/replication semantics khác classic queue; benchmark/troubleshooting phải ghi rõ queue type và phiên bản.

Nếu nghi mất message sau restart, đối chiếu publisher confirmations, delivery mode, queue type, replica majority, volume/storage và logs. Đừng nhầm tình huống này với sai binding hoặc autoAck.

## 12. Một timeline điều tra không bỏ sót ranh giới

```text
T0  API/DB tạo logical eventId=evt-101
T1  Outbox row persisted (nếu ứng dụng dùng outbox)
T2  Publisher publish attemptId=pub-1, exchange + routingKey
T3  Broker publish outcome: ACK/NACK/returned/unknown
T4  Queue nhận message? [có bằng chứng routing/topology]
T5  Queue retention: TTL/max-length/DLX hay tồn tại?
T6  Consumer delivery: queue/consumer/autoAck/manual ACK mode
T7  Business DB commit: processed_event(eventId)?
T8  Consumer ACK/NACK/requeue, hoặc mất connection
T9  Retry/DLQ/các bản redelivery [nếu có]
```

Tại mỗi mốc, phân biệt **sự kiện đã quan sát** và **điều chỉ suy đoán**. Một log `send_success` không tự tạo bằng chứng T3–T8. Một ảnh queue depth=0 ở T10 cũng không tái hiện được toàn bộ lịch sử.

### 12.1. Logging contract tối thiểu

| Log event | Các trường nên có | Điều tuyệt đối không nên suy ra |
| --- | --- | --- |
| `rabbit.publish.attempt` | `eventId`, `attemptId`, vhost, exchange, key, type. | Broker accepted. |
| `rabbit.publish.confirm_ack` | `eventId`, `attemptId`, return outcome, latency. | Consumer processed. |
| `rabbit.publish.returned` | `eventId`, exchange, key, replyCode/replyText. | NACK luôn xảy ra. |
| `rabbit.consume.received` | `eventId`, correlationId, queue, redelivered, deliveryTag (channel-scoped). | DB committed. |
| `rabbit.consume.failed` | eventId, errorClass, retryAttempt, queue. | Broker đã nack/requeue. |
| `business.transaction.committed` | `eventId`, state change ID, transaction outcome. | Broker ACK được xác nhận. |
| `rabbit.consume.ack_requested` | eventId, queue, channel scoped deliveryTag. | ACK đã tới broker chắc chắn. |
| `rabbit.dlq.observed` | eventId, origin queue, death reason, policy/version. | Mọi events lỗi đều còn ở DLQ. |

**Không log** password, token, private key, raw order/payment payload, AMQP URI chứa credential hoặc PII trong headers. ID dùng cho tìm kiếm không nên chứa dữ liệu cá nhân.

### 12.2. Tracing không thay event ID

Micrometer Observation/OpenTelemetry có thể propagate W3C `traceparent` từ publisher qua message headers tới listener. Tuy nhiên, trace có thể bị sampling, rơi vào retention timeout hoặc đứt khi message được republish qua bridge. Dùng `eventId`/`correlationId` để đối soát lịch sử, `traceId` để xem spans khi còn dữ liệu.

## 13. Decision tree: khi queue trống thì hỏi điều gì trước?

```mermaid
flowchart TD
    A["Không thấy event ở queue đích"] --> B{"Đúng broker cluster/vhost/queue?"}
    B -->|Không| C["Sửa scope theo effective application config"]
    B -->|Có| D{"Có publish attempt + confirm evidence?"}
    D -->|Không| E["Xem outbox/publisher logs, connection, error, pending confirms"]
    D -->|Có| F{"Có basic.return / unroutable?"}
    F -->|Có| G["Kiểm tra exchange, routing key, binding, alternate exchange"]
    F -->|Không| H{"Queue có ready > 0?"}
    H -->|Có| I["Message đang chờ; kiểm tra consumers/capacity"]
    H -->|Không| J{"Unacknowledged > 0?"}
    J -->|Có| K["Đã delivery; kiểm tra ACK mode, consumer, transaction, prefetch"]
    J -->|Không| L{"DLQ/retry queue có event ID?"}
    L -->|Có| M["Đọc x-death, TTL, reject, overflow, retry"]
    L -->|Không| N["Đối soát commits/ACKs, TTL không DLX, purge/delete, queue policy"]
```

Sơ đồ chỉ đưa **hướng điều tra ban đầu**. Một event có thể qua nhiều queues/republishes, và cùng lúc có message khác làm `ready/unacked` thay đổi. **Không suy trạng thái của một ID cụ thể từ counters tổng hợp**; cần kết hợp outbox, publisher logs, per-event consumer logs và trạng thái nghiệp vụ.

### 13.1. Bốn câu hỏi ưu tiên trước khi mở rộng điều tra

1. **Đúng scope chưa?** Kiểm tra application actual endpoint/cluster, `virtual-host`, exchange, key, queue và tenant/environment. Trong staging/prod có thể có queue trùng tên nhưng dữ liệu khác.
2. **Broker đã làm gì với publish?** Phân biệt send call, correlated confirm ACK/NACK/unknown và mandatory returns; tìm `attemptId`.
3. **Queue đã làm gì với message?** Kiểm tra binding, TTL/overflow policies, DLX chain, queue type, x-death và thay đổi definitions.
4. **Consumer đã làm gì?** Đếm competing consumers, ACK mode, redelivery, logs DB transaction, ACK timing và retries.

### 13.2. Ma trận quyết định nhanh

| Bằng chứng | Giả thuyết ưu tiên | Phép kiểm tra tiếp | Tuyệt đối tránh |
| --- | --- | --- | --- |
| `basic.return` với `NO_ROUTE` hoặc equivalent | Routing key/binding/vhost/alternate exchange. | `list_bindings` và exchange type, account đúng vhost. | Bật binding wildcard `#` vội để “làm hết lỗi”. |
| Confirm ACK, không return, queue main trống | Đã route queue khác, consumed/expired/overflow, hoặc no mandatory returns. | Topology contract + consumers + TTL/DLX. | Kết luận đã xử lý nghiệp vụ. |
| `ready=0`, `unacked>0` | Consumer giữ deliveries đang chờ ACK. | Prefetch/concurrency, DB latency, listener logs. | Purge queue để giảm số unacked. |
| `ready=0`, `unacked=0`, DLQ tăng | Dead-letter do expire/reject/maxlen. | Read `x-death`/policy/headers, DLQ binding. | Replay toàn bộ DLQ khi chưa sửa nguyên nhân. |
| Queue policy TTL 3s, consumer down 30s | Expired before delivery. | Correlate enqueue/expiry timestamps, DLQ và metrics. | Tăng timeout HTTP của consumer để sửa TTL. |
| `autoAck=true`, handler crash | Premature ACK/no redelivery. | Java `basicConsume` boolean, Spring `NONE`, worker exception. | Cho rằng retry Spring sẽ gọi lại từ broker. |
| Spring `AUTO`, method nuốt DB exception | Container ACK khi handler return bình thường. | Logs/transaction/exception handling. | Chỉ đổi sang `MANUAL` mà không sửa code/transaction. |
| Consumer logs “success”, DB không có row | Commit rollback/async, log quá sớm, wrong DB/env. | Transaction boundaries, idempotency ledger, DB. | Dựa duy nhất log “received”. |
| Cùng event ID xuất hiện hai lần sau retry | Publish unknown outcome hoặc consumer redelivery. | Outbox attempts, confirm/ACK logs, dedup constraints. | Đổi event ID mỗi retry và tạo side effect trùng. |
| Queue biến mất sau restart | `auto-delete`, `exclusive`, `x-expires`, delete, ephemeral topology. | Queue arguments, audit/IaC/cluster. | Redeclare “trống” rồi tuyên bố event được phục hồi. |
| Queue N=3 thiếu majority | Cluster/queue availability. | Queue member status, partitions, storage alarms. | `force_reset` hoặc discard replica tùy ý. |
| `max-length` policy có hiệu lực | Drop-head/reject-publish policy. | Queue arguments/policy, overflow outcomes và DLQ. | Quy hết cho TTL. |

### 13.3. Đừng tạo lỗi mới khi thu thập bằng chứng

Các hành động rủi ro trong production:

- `rabbitmqctl purge_queue` hoặc xóa queue, vì có thể mất messages còn chờ xử lý.
- `rabbitmqadmin get`/Management “Get messages” với ACK/auto-delete mode không phù hợp; đây là một **consume**, có thể làm thay đổi trạng thái.
- Bật `autoAck=true` để “giải phóng backlog”: sẽ bỏ đảm bảo nhận lại khi consumer crash.
- Tạm tắt TTL/DLX/queue limits trên tất cả queues mà không đánh giá rủi ro disk/memory.
- Bật immediate requeue vô hạn trong lúc poison message chưa được xử lý.
- Quên vhost khi list queues và vô tình thao tác trên vhost mặc định `/`.

**Mẫu điều tra an toàn:** chụp read-only topology/policies/metrics → tìm logs theo event ID → kiểm tra DLQ/retry chain và business state → tái hiện trên lab → phê duyệt fix → giám sát outcome. Không có lý do nào buộc phải purge data chỉ để nhìn rõ nguyên nhân.

## 14. Phân biệt TTL/ACK với lỗi broker khi failover

Một queue không còn message sau rolling restart có thể kết hợp nhiều yếu tố:

| Mốc | Tình huống | Điều tra |
| --- | --- | --- |
| T0 | Event persistent được publish; confirm chưa đến client. | Outcome unknown, không chắc broker chưa nhận. |
| T1 | Queue leader đổi; client reconnect. | Quorum majority/leader, logs, publisher retries. |
| T2 | Consumer nhận delivery trong chế độ autoAck=true. | Broker không còn chờ consumer ACK; nếu consumer chết sau delivery thì có thể mất work. |
| T3 | Một event khác chờ quá TTL khi consumers down. | Kiểm tra DLQ/expired metrics và queue TTL policies. |
| T4 | Publisher retry vì timeout, tạo duplicate event. | Giữ logical event ID, consumer idempotency. |

**Một incident có thể đồng thời có unroutable, expired và autoAck.** Đừng cố gắn toàn bộ sự cố vào một nguyên nhân vì dễ bỏ sót nguồn mất dữ liệu khác.

### 14.1. Quorum queue không sửa được sơ suất ở ứng dụng

Quorum queue cung cấp replicated log, majority và các tính năng độ tin cậy theo version, nhưng:

- Nếu publish không route vào queue, replication không có dữ liệu để bảo vệ.
- Nếu TTL hợp lệ làm message expire, nhiều replicas **không ngăn** cơ chế expiry.
- Nếu consumer dùng noAck/autoAck=true, quorum queue vẫn coi delivery không chờ ACK nghiệp vụ.
- Nếu producer chưa xác minh confirm/returns, application vẫn có unknown/unroutable outcome.
- Nếu consumer không idempotent, redelivery sau crash vẫn có thể tạo side effect lặp.

Vì vậy không có lựa chọn “dùng quorum queue rồi không cần xác nhận, retry và idempotency”.

### 14.2. Audit thay đổi topology là bằng chứng quan trọng

Giữa T0 và T1, một deployment hoặc automation có thể thay:

- Binding key/exchange type/alternate exchange.
- Queue `x-arguments`/policy TTL, DLX, max-length hoặc overflow.
- `@RabbitListener` queue name, vhost, acknowledgement mode, concurrency.
- User write/read permissions.
- Queue declarations dùng `auto-delete`/`exclusive`.

Lưu change IDs, phiên bản cấu hình/IaC, thời điểm áp dụng policy và application image digest. Khi tìm nguyên nhân, so sánh **trạng thái tại thời điểm sự cố** với trạng thái hiện tại; một screenshot sau khi rollback không chứng minh binding lúc publish cũng giống thế.

## 15. Metrics đúng để phát hiện “message biến mất”

| Tập tín hiệu | Ý nghĩa | Vai trò trong điều tra |
| --- | --- | --- |
| Publisher attempted/s | Số lần ứng dụng gọi publish. | Đầu vào quan sát, có thể bao gồm retry trùng. |
| Correlated valid confirm ACK/s | Broker xác nhận publish và không returned theo contract. | Bước xác nhận broker, không bằng business completed. |
| Publisher NACK/returned/unknown/s | Nhận dạng unroutable/reliability errors. | Tìm sai binding hoặc mạng/failover. |
| Queue publish/incoming, deliver/ack rates | Số messages vào/giao/được ACK theo queue. | Phân biệt messages bị route sai với đã giao và ACK. |
| `messages_ready` / `unacknowledged` | Trạng thái hiện tại chờ giao và đang chờ ACK. | Không xác định trực tiếp một event ID riêng. |
| Expired/dead-lettered/dropped counters | Broker loại/chuyển message theo nguyên nhân. | Kiểm tra TTL, overflow và DLQ pipeline. |
| Consumer processed/failed, DB committed/s | Kết quả handler/DB thực. | Phân biệt autoAck sớm với hoàn tất nghiệp vụ. |
| DLQ ready + oldest age | Số message lỗi còn chờ xử lý, freshness. | Phát hiện expiry/rejected/retry loops. |
| Queue max-length, disk/memory alarms | Ranh giới capacity và flow control. | Không nhầm overflow với TTL/ACK. |
| Idempotency duplicate detection | Event đã từng commit. | Chứng minh retry/redelivery không làm side effect trùng. |

Tên metric **chính xác** tùy RabbitMQ Prometheus plugin, Spring AMQP/Micrometer và queue type/version; không giả định tất cả counters đều có cùng tên ở mọi deployment. Metrics tổng hợp cần được kết hợp **logs có `eventId`** để tìm một sự kiện cụ thể.

### 15.1. Tránh metric label cardinality cao

`eventId`/`messageId`/`correlationId`/`traceId` không nên dùng làm label cho mọi Prometheus counter vì mỗi event có thể tạo series mới, gây áp lực lưu trữ và RAM.

```text
# Nên: các dimensions hữu hạn (ví dụ minh họa, không phải metric có sẵn).
messaging_publish_outcome_total{
  service="order-publisher",
  exchange="orders.events.x",
  outcome="returned",
  environment="staging"
}

# Tránh dùng cho mỗi event:
messaging_publish_outcome_total{eventId="evt-each-message-uuid"}
```

### 15.2. Alert không chỉ dựa trên queue depth

Những mẫu alert bổ sung:

1. `publisher_returned_rate > 0` bất thường sau rollout topology.
2. Tỷ lệ messages expired/dead-lettered tăng so baseline.
3. `consumer DB commit rate` giảm nhưng queue ACK rate không giảm tương ứng, gợi ý ACK quá sớm/handler nuốt lỗi hoặc sự kiện không còn cần xử lý theo contract.
4. `messages_unacknowledged` tăng trong khi consumer processing duration p99 xấu.
5. `DLQ oldest age` vượt ngưỡng, messages lỗi không được triage.
6. Outbox pending age tăng dù publisher logs “send success”.
7. Number of active consumers thay đổi bất thường hoặc xuất hiện consumer user/app không đúng quyền sở hữu queue.

**Cần baseline và điều kiện nghiệp vụ**: Một queue dùng autoAck cho best-effort telemetry không nên bị alert như queue thanh toán yêu cầu không mất event. Cảnh báo phải phản ánh contract thực tế.

## 16. Lab tái hiện ba nguyên nhân mất message

**Phạm vi:** RabbitMQ lab riêng với vhost test `orders`, không dùng production. Các bước sau có thể dùng Java 17+, Spring Boot 3.x/Spring AMQP 3.x và RabbitMQ broker có Management plugin để dễ quan sát; phiên bản khác phải kiểm tra tên CLI/options.

### 16.1. Chuẩn bị broker riêng

Một ví dụ Compose dùng port chỉ bind loopback trên host; credentials lấy từ môi trường/secret:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rmq-diagnostics-lab
    environment:
      RABBITMQ_DEFAULT_USER: ${RABBITMQ_USER:?required}
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?required}
      RABBITMQ_DEFAULT_VHOST: orders
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq-diagnostics-data:/var/lib/rabbitmq

volumes:
  rabbitmq-diagnostics-data:
```

Đây là cấu hình lab single-node, **không** có quorum redundancy/TLS. Production cần pin RabbitMQ image version/digest đã kiểm thử, storage, TLS, access control, monitoring và replica strategy riêng. Với Docker Compose, tên service `rabbitmq` được resolve từ các containers cùng Compose network; ứng dụng Java chạy trên host dùng `127.0.0.1:5672` trong ví dụ.

**Lưu ý volume có dữ liệu:** biến `RABBITMQ_DEFAULT_USER/PASS/VHOST` thường chỉ ảnh hưởng bootstrap ban đầu, không tự ghi đè users/vhosts đã tồn tại trên volume. Không kết luận auth sai chỉ vì đổi giá trị environment ở lần chạy thứ hai. Dọn dẹp volume lab chỉ theo chỉ dẫn của người quản lý môi trường và khi xác nhận không còn dữ liệu cần giữ.

### 16.2. Dependencies và cấu hình Spring Boot

Với Maven dùng Spring Boot parent/BOM quản lý versions:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Chạy `LabTopology` và `TtlLabTopology` ở profile `local`, bảo đảm account lab có quyền declare topology:

```yaml
# application-local.yml — dùng cùng thuộc tính broker ở mục 5.
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
```

**Chọn consumer theo profile:** `OrderListener` có `@Profile("auto-consumer")` và `ManualOrderListener` có `@Profile("manual-consumer")`. Trong mỗi thí nghiệm chỉ kích hoạt **một** profile listener hoặc không kích hoạt profile listener nào. Nếu bật cả hai, chúng cạnh tranh trên cùng main queue; số liệu test có thể bị sai.

Ví dụ khi muốn quan sát TTL và binding mà **không có consumer main queue**:

```text
spring.profiles.active=local
```

Khi muốn dùng Spring AUTO consumer:

```text
spring.profiles.active=local,auto-consumer
```

Khi muốn dùng manual listener:

```text
spring.profiles.active=local,manual-consumer
```

Những ví dụ listener cần một `OrderProcessor` bean/DB fixture được triển khai theo contract. Nếu không có processor, Spring app sẽ fail startup — không tự khai báo rằng các đoạn class rời rạc đã tạo nên một ứng dụng hoàn chỉnh.

### 16.3. Test sai binding, không có consumer

1. Xác minh direct exchange `diag.orders.events.x`, binding key `orders.created` tới `diag.orders.created.q` trong vhost `orders`.
2. Chạy publisher trong profile `local`, không kích hoạt consumer.
3. Gửi `evt-route-ok-1` tới key `orders.created` và `evt-route-bad-1` tới key `orders.created.v2`.
4. Quan sát `CorrelationData` future, returned outcome và queue ready.
5. So sánh routing log và `rabbitmqctl list_bindings -p orders`.

Kỳ vọng:

| Event | Routing key | Confirm | Return | Queue chính |
| --- | --- | --- | --- | --- |
| `evt-route-ok-1` | `orders.created` | Thường ACK khi broker khỏe. | Không returned. | Có message ready nếu không consumer/TTL khác. |
| `evt-route-bad-1` | `orders.created.v2` | Vẫn có thể ACK. | **Returned** với mandatory, nếu không alternate exchange/binding khác. | Không nhận message. |

**Kết luận:** confirm ACK không chứng minh event đi tới queue đích; mandatory returns và binding test phân biệt routing failure.

### 16.4. Test TTL và DLQ, không có consumer

1. Dùng `TtlLabTopology` tạo main queue `diag.ttl.q` có TTL 3.000 ms và DLX `diag.ttl.dlx`.
2. Không tạo listener trên `diag.ttl.q` trong lab.
3. Publish message `evt-ttl-test-101` với per-message `expiration="1000"`.
4. Poll metrics/queue trạng thái trong cửa sổ hợp lý (ví dụ tối đa 15–30 giây trong lab), không assert cứng ở mốc 1.000 ms.
5. Đọc **headers được redacted** của message tại DLQ bằng công cụ test tiêu thụ an toàn, xác định `x-death` reason `expired`.

Kỳ vọng: message rời main queue theo TTL chặt hơn, có thể xuất hiện ở terminal DLQ khi DLX/binding và broker hoạt động đúng. Nếu DLQ không có, phải kiểm tra DLX, routing, queue readiness và dead-letter failures; **đừng mặc định message chưa từng được publish**.

### 16.5. Test Java Client `autoAck=true`

1. Dùng queue test khác (không dùng chung với listeners đang chạy).
2. Gửi event `evt-autoack-loss-1` và xác minh publisher confirm.
3. Khởi động raw Java consumer với `basicConsume(queue, true, ...)`.
4. Trong callback test, cố ý làm business handler ném exception **sau delivery**, chỉ trong một process lab cô lập.
5. Quan sát queue `ready/unacked` và processed-event ledger.

Kỳ vọng: broker không chờ explicit ACK; một lỗi business sau delivery có thể khiến event **không còn trong queue**, không có DB commit và không được broker requeue chỉ vì handler exception.

**Không dùng sự kiện thanh toán/thực đơn hàng để thử case này**. Trong chương trình demo, không bắt buộc `System.exit` hay kill broker; có thể làm handler ném exception có kiểm soát. Tránh để test autoAck đang chạy đồng thời với manual consumer trên cùng queue.

### 16.6. Test Spring `AUTO`, `NONE` và `MANUAL`

| Cấu hình / hành động | Kỳ vọng |
| --- | --- |
| Spring `NONE`, handler fail sau delivery. | Không có broker-side pending ACK; có nguy cơ silent loss. |
| Spring `AUTO`, handler success sau DB commit. | Container ACK khi listener thành công theo lifecycle. |
| Spring `AUTO`, handler ném exception. | Retry/error-handler/requeue/reject theo cấu hình, **không** mặc nhiên ACK thành công. |
| Spring `AUTO`, handler nuốt DB exception và return. | Container có thể ACK dù DB chưa commit — bug ở application code. |
| Spring `MANUAL`, `basicAck` sau commit. | Có đường explicit ACK; cần dedup vì crash trước broker nhận ACK. |
| Spring `MANUAL`, `basicNack(requeue=false)`. | Có thể dead-letter nếu queue có DLX/route phù hợp, nếu không thì drop. |
| Spring `MANUAL`, `basicNack(requeue=true)` liên tục. | Có thể tạo hot retry loop, cần backoff/attempt budget thay vì bật vô hạn. |

Với Spring AUTO, nên kiểm tra `default-requeue-rejected`, retry interceptor/recoverer, error handler, listener type (simple/direct) và transaction context. Hai app có cùng `AcknowledgeMode.AUTO` nhưng error handling khác nhau có thể có kết quả khác.

### 16.7. Test một message đã commit nhưng ACK không đến

1. Consumer lab manual ACK ghi `processed_event(eventId)` và business state trong một transaction.
2. Tạo fault tại ranh giới **sau DB commit, trước khi ACK được broker ghi nhận** bằng cơ chế test kiểm soát.
3. Khi connection/channel được phục hồi, message có thể được redeliver với delivery tag mới.
4. Consumer thấy `eventId` đã xử lý, không thực hiện side effect lần nữa và ACK delivery mới.

Đây là **bằng chứng idempotency**, không phải thông điệp “at least once đảm bảo không có message trùng”. Nếu consumer không có durable dedup store, kết quả double charge/double decrement là rủi ro nghiệp vụ thực.

## 17. Ma trận kiểm thử hồi quy: lỗi nào cần chặn ở CI/staging?

Tất cả test dưới đây chạy trên broker test/namespace cô lập. Nếu dùng RabbitMQ Testcontainers, đảm bảo container image và application Spring AMQP đúng version, topology fixture và thời gian polling có deadline.

| ID | Case | Bằng chứng PASS |
| --- | --- | --- |
| **T01** | Publish direct exchange/key/binding đúng. | Confirm ACK + không returned, event tới đúng queue. |
| **T02** | Direct exchange key sai. | Mandatory basic.return, không đánh dấu delivered. |
| **T03** | Topic exchange `orders.*` vs `orders.#`. | Routing đúng ngữ nghĩa từng wildcard. |
| **T04** | Fanout exchange thiếu binding. | Không có bản ở queue chưa bind; binding fixture phát hiện. |
| **T05** | Producer và consumer khác vhost. | Test fail với mismatch, không tự sửa bằng tạo queue prod. |
| **T06** | Default exchange `""` với queue-name routing key. | Đến queue theo tên; key event type sai không route. |
| **T07** | `mandatory=false` trên unroutable message. | Có thể confirm ACK mà queue không nhận; app không suy success sai. |
| **T08** | `mandatory=true` và publisher returns. | Returned event được log với attempt ID; ACK không coi success. |
| **T09** | Alternate exchange có route fallback. | Event vào fallback queue nếu topology route được; không kỳ vọng return sai. |
| **T10** | Queue-level TTL 3.000 ms, không consumer. | Message expire theo semantics version, có DLQ nếu cấu hình. |
| **T11** | Per-message TTL 1.000 ms. | Không áp `expiration="1s"` sai định dạng; expire có deadline test. |
| **T12** | Queue TTL 10.000 ms + per-message TTL 3.000 ms. | Giới hạn chặt hơn có hiệu lực theo queue type/version. |
| **T13** | Policy TTL áp lên queue đã tồn tại. | Đọc policy/arguments thật; app phát hiện config drift. |
| **T14** | DLX binding sai. | DLQ không nhận như mong đợi, monitor/routing test phát hiện. |
| **T15** | DLQ có `x-death` reason expired. | Phân biệt `expired` với `rejected` trong log/quarantine. |
| **T16** | Queue max-length/overflow. | Phân loại overflow/reject/drop khác TTL. |
| **T17** | Queue `x-expires`/auto-delete/exclusive lifecycle. | Phân biệt xóa queue với message TTL; không dùng production. |
| **T18** | Java `basicConsume(..., true, ...)`, handler fail. | Thể hiện nguy cơ không redeliver dù chưa business commit. |
| **T19** | Spring `acknowledge-mode: none`. | Phân biệt broker autoAck với Spring AUTO. |
| **T20** | Spring `acknowledge-mode: auto`, handler success. | Container-controlled ACK sau handler, DB commit đúng. |
| **T21** | Spring AUTO, handler throw/retry. | Reject/requeue/DLQ đúng cấu hình, không ACK sớm. |
| **T22** | Spring AUTO, handler nuốt exception. | Test phát hiện DB chưa commit dù message đã ACK. |
| **T23** | Spring MANUAL, ACK sau commit. | Manual ACK đúng channel/deliveryTag, idempotency. |
| **T24** | Manual NACK requeue=false có DLX. | Message vào terminal DLQ theo thiết kế. |
| **T25** | Crash sau DB commit trước ACK. | Redelivery không tạo duplicate side effect. |
| **T26** | Hai consumers nhầm dùng một queue. | Chỉ một consumer nhận mỗi delivery; contract fanout bị test phát hiện. |
| **T27** | Prefetch cao, messages_ready=0, unacked>0. | Runbook không kết luận lost, đo consumer ACK/commit. |
| **T28** | Confirm unknown sau connection loss. | Retry cùng event ID, attempt ID khác và dedup tại consumer. |
| **T29** | DLQ message replay sau fix schema. | Replay bounded/idempotent, không loop vô hạn. |
| **T30** | Quorum queue leader failover. | Phân biệt quorum availability, consumer redelivery và TTL/routing. |

### 17.1. Chờ điều kiện thật, không chỉ `Thread.sleep`

Với các kiểm thử async, dùng Awaitility, polling API được kiểm soát hoặc metrics/DB assertions có timeout hữu hạn. Ví dụ pseudocode test:

```java
String eventId = UUID.randomUUID().toString();
publisher.send(eventId, "flow-test-1", "orders.created");

await().atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(processedEventRepository.existsByEventId(eventId)).isTrue());
```

Đây là **mảnh tích hợp**, cần imports, Awaitility/AssertJ, repository/consumer test thực. Assertion DB chỉ chứng minh outcome được lưu vào repository theo logic ứng dụng; để chứng minh routing/confirm phải có **assertions riêng** trên publish outcome, returned callback và queue status.

### 17.2. Đánh giá lỗi ngay cả khi snapshot metrics trông bình thường

Một message có thể được publish, delivered và ACK trong vài mili-giây. Khi SRE mở Management UI một phút sau, cả `ready` lẫn `unacknowledged` đều bằng 0. Điều này có thể là **healthy flow**, không phải sự cố.

Ngược lại, event bị autoAck rồi DB fail cũng có thể tạo ra snapshot **giống hệt**. Chỉ có **per-event logs/ledger** và kiểm tra đúng ACK mode/transaction mới phân biệt hai tình huống.

## 18. Runbook xử lý production: ba nhánh khác nhau, ba phương án khắc phục

Một incident cần có **incident ID**, owner, thời gian quan sát (UTC), scope hệ thống và dữ liệu đã xác minh. Không sửa queue/binding/policy trong production khi chưa phân tích tác động đến các messages vẫn đang chờ.

### 18.1. Nhánh A — Bằng chứng `basic.return` hoặc routing sai

**Dấu hiệu:** publisher có event ID, confirm ACK nhưng `CorrelationData.getReturned()` có returned message, hoặc binding đối chiếu với producer routing key không khớp.

**Quy trình:**

1. Chụp publish metadata: vhost, exchange, routing key, event ID, attempt ID, return code/reason, timestamps.
2. Dùng `list_exchanges` và `list_bindings` ở đúng vhost; kiểm tra exchange type, binding key/pattern, alternate exchange và target queue.
3. Kiểm tra deploy history: producer đổi event naming? topology owner đổi binding? queue bị xóa/tự hết hạn? client trỏ sai cluster?
4. Phân loại phạm vi messages ảnh hưởng theo outbox/event ledger, không suy số lượng lost từ queue depth hiện tại.
5. Chuẩn bị fix **thu hẹp**: sửa producer routing key hoặc binding chính xác theo contract; không tự thêm wildcard rộng.
6. Trong staging, gửi synthetic event có mandatory returns và confirms; kiểm tra consumer của đúng queue nhận và business commit.
7. Áp fix có change approval, tiếp tục monitor returns, queue ingress, DLQ và consumer throughput.
8. Nếu những events trước đây bị drop và còn nguồn dữ liệu, **replay từ outbox/source of truth** với logical event IDs ổn định và consumer idempotent.

**Điều kiện đóng incident:** returned/unroutable giảm về baseline, end-to-end test pass, các event chưa xử lý được đối soát/replay hoặc ghi rõ mức dữ liệu không thể khôi phục.

### 18.2. Nhánh B — Bằng chứng TTL/overflow/dead-letter

**Dấu hiệu:** message đã route vào queue nhưng chờ quá TTL, `x-death.reason=expired` trong DLQ hoặc broker metrics cho thấy expired/dead-letter rates tăng.

**Quy trình:**

1. Chụp queue arguments, effective policies, operator policy và queue type/version.
2. Xác định TTL từ **hai nguồn**: per-message `expiration` và queue-level `message-ttl`. Kiểm tra thêm `x-expires`, max-length và overflow.
3. Xem consumer count, throughput, prefetch, DB latency và tình trạng backlog lúc sự cố. Một TTL có thể từng hợp lý khi consumer khỏe nhưng quá ngắn khi downstream outage.
4. Theo dõi DLX routing chain: DLX có tồn tại, có binding tới DLQ, DLQ có capacity/permissions và consumer nào đang consume DLQ không?
5. Đọc metadata `x-death` được redacted để phân biệt `expired`/`rejected`/`maxlen`; không dựa vào một screenshot queue trống.
6. Đánh giá **business event lifetime** với product owner: event có còn giá trị sau 3 giây/10 phút không? Có cần nâng TTL, tách retry queue hoặc không dùng TTL cho event cần xử lý cuối cùng?
7. Thay đổi policy/topology ở staging, kiểm thử messages đã tồn tại và messages mới; xác minh DLQ/retention/capacity.
8. Chỉ áp policy production sau approval; theo dõi expired rate, DLQ, oldest event age, disk usage và backlog.
9. Với expired events có thể replay từ source/outbox, replay bounded và idempotent theo trạng thái nghiệp vụ hiện tại.

**Không** kéo TTL lên vô hạn nếu disk capacity không chịu nổi backlog, và không requeue mọi DLQ event khi consumer vẫn lỗi. Nếu một message có deadline nghiệp vụ (ví dụ giá đã hết hiệu lực), replay phải đánh giá **còn hợp lệ hay không**, không chỉ “còn payload”.

### 18.3. Nhánh C — Bằng chứng ACK sớm hoặc Spring handler return sai

**Dấu hiệu:** message được delivered, `messages_ready`/`unacknowledged` về 0, nhưng consumer DB chưa commit; listener logs có error sau delivery hoặc code dùng `autoAck=true`.

**Quy trình:**

1. Xác định client framework và **effective ACK mode**:
   - Java Client: `basicConsume(queue, true/false, ...)`.
   - Spring `AcknowledgeMode.NONE`: RabbitMQ noAck.
   - Spring `AcknowledgeMode.AUTO`: container ACK theo kết quả method.
   - Spring `MANUAL`: application trực tiếp ACK/NACK.
2. Đọc handler/error path: có catch exception rồi return thành công không? Có gọi `basicAck` trước DB commit hoặc publish downstream không?
3. Xác minh DB transaction boundaries, async tasks, retry interceptor, listener error handler và `default-requeue-rejected`.
4. Xem competing consumer registrations: ai thật sự nhận message? Có queue dùng chung cho hai ứng dụng với hợp đồng khác nhau không?
5. Dùng logs theo event ID để đối chiếu delivery, commit, ACK requested/connection failure; tách `unacked` khỏi `ready`.
6. Reproduce trong lab: message sau delivery + handler fail, so `NONE`/`AUTO`/`MANUAL`, đừng giả định Spring AUTO là noAck.
7. Khắc phục bằng ACK sau durable processing; giữ exception propagation/terminal handling rõ ràng; thêm idempotency và bounded retry/DLQ.
8. Replay những events chưa commit từ outbox/source nếu còn, theo trạng thái nghiệp vụ.

**Không** chỉ đổi `acknowledge-mode` từ `none` sang `manual` rồi deploy nếu listener code **chưa gọi `basicAck`**; message sẽ tích `unacknowledged`, có thể bị redeliver sau timeout/connection close và làm hệ thống đình trệ.

### 18.4. Recovery không được tạo thêm mất mát

| Loại dữ liệu | Nguồn phục hồi khả dĩ | Kiểm tra trước replay |
| --- | --- | --- |
| Unroutable event, publisher có outbox | Outbox events chưa được đánh dấu fully confirmed. | Event ID, workflow state, duplicate side effect, target routing. |
| Expired message đã tới DLQ | DLQ/quarantine với metadata nguyên nhân. | Payload còn hợp lệ? consumer đã sửa? DLQ route đúng? |
| Expired message bị drop, không có DLQ | Source transaction log/outbox hoặc business ledger. | Có đủ dữ liệu tái dựng event? có nguy cơ sai thứ tự? |
| Consumer autoAck nhưng DB fail | Outbox/source of truth hoặc manual business reconciliation. | Broker không còn bản có thể redeliver; phải tìm source độc lập. |
| Publish outcome unknown | Durable outbox hoặc retry ledger. | Giữ cùng logical event ID, dùng idempotent consumer. |
| Message đã commit DB nhưng ACK bị mất | Processed-event unique ledger. | Khi redelivery, bỏ qua side effect trùng và ACK delivery mới. |

Nếu source event không còn và broker đã drop/ACK message, **không hứa “khôi phục từ queue”**. Ghi rõ khả năng mất dữ liệu, phạm vi ảnh hưởng, phương án bù trừ/đối soát và RPO thực tế.

### 18.5. Quy trình xác minh sau khi fix

```text
1. Event ID mới được tạo/persist tại source theo contract.
2. Publish ACK được broker xác nhận; không có return không mong muốn.
3. Đúng binding/queue nhận message (đối chiếu vhost).
4. TTL/retention budget lớn hơn độ trễ xử lý dự kiến.
5. Consumer thực sự nhận event, commit business transaction.
6. Consumer ACK sau xử lý; không nuốt lỗi.
7. Không có DLQ/expired spike bất thường, không duplicate side effects.
8. Pending outbox, backlog và oldest event age giảm về SLO.
9. Các event trong incident window được đối soát/replay hoặc ghi trạng thái rõ.
```

**Fix thành công không chỉ là “queue ready = 0”**. Cần có bằng chứng đúng event và state ở đích.

## 19. Checklist ngăn sự cố tái diễn ở production

### Publisher và routing

- [ ] Publisher đặt `messageId`/`eventId` và workflow `correlationId` rõ ràng; event ID ổn định qua retry.
- [ ] Có correlated publisher confirms cho từng attempt và xử lý NACK/timeout/unknown.
- [ ] Bật `mandatory`/publisher returns khi cần phát hiện unroutable, hoặc đã thiết kế alternate exchange có quan sát.
- [ ] Test đúng direct/topic/fanout/headers/default exchange và các binding keys.
- [ ] Topology owner/IaC kiểm soát exchange/queue/binding thay đổi; không tự tạo wildcard routing rộng trong production.
- [ ] Vhost, cluster, exchange và routing key lấy từ effective configuration đã được giám sát.
- [ ] Không đánh dấu outbox event “đã hoàn tất nghiệp vụ” chỉ vì lời gọi gửi trả về.

### TTL, queue limits và dead-letter

- [ ] Tài liệu hóa queue/message TTL và lý do business chọn thời gian ấy.
- [ ] Tách message TTL, queue `x-expires` và consumer application deadline.
- [ ] Đọc cả queue arguments và policies/operator policies, không suy từ code Java.
- [ ] Mọi DLX/DLQ có exchange, binding, routing, quyền và capacity được test.
- [ ] Phân biệt `x-death` reason expired/rejected/maxlen, không dùng count làm số Spring Retry attempts.
- [ ] Backlog và oldest event age có alert trước khi messages bắt đầu expired hàng loạt.
- [ ] Queue max-length/overflow policies có behavior được chọn có chủ đích.
- [ ] Không có chu trình retry TTL/DLX vô hạn; có terminal DLQ và replay runbook.
- [ ] Nếu yêu cầu at-least-once dead-lettering, đã kiểm chứng queue type/strategy/version phù hợp.

### Consumer ACK và idempotency

- [ ] Không dùng raw AMQP `autoAck=true`/Spring `NONE` cho event nghiệp vụ bắt buộc không mất, trừ khi có cơ chế bù trừ đã được chấp nhận.
- [ ] Spring `AUTO` được hiểu là container-controlled ACK, không bị nhầm với noAck.
- [ ] Listener không nuốt exception làm container coi xử lý thành công.
- [ ] Với `MANUAL`, ACK/NACK trên đúng channel/deliveryTag và sau business commit.
- [ ] Business transaction có unique event/consumer constraint hoặc idempotency strategy phù hợp.
- [ ] Handling redelivery sau crash **giữa DB commit và broker ACK** đã được test.
- [ ] Lỗi poison và transient được phân loại, retry bounded/backoff và DLQ.
- [ ] Prefetch/concurrency phù hợp DB throughput và không tạo unacked backlog quá lớn.
- [ ] Consumer registrations đúng queue owner, không chia sẻ queue khi cần mỗi service một bản event.

### Observability và vận hành

- [ ] Logs có eventId, attemptId, correlationId, queue/vhost, exchange/key, outcome và timestamps UTC.
- [ ] Monitoring theo dõi valid confirms, returned/unroutable, expired/dead-lettered, ready/unacked, DLQ, consumer commits.
- [ ] Metrics tags không có event IDs/cardinality không giới hạn.
- [ ] Có cách đối chiếu outbox, broker state, consumer ledger và business state.
- [ ] Incident runbook bắt đầu từ lệnh **chỉ đọc**; không tự purge/reset/delete queue.
- [ ] Các kịch bản binding sai, TTL ngắn, autoAck crash, Spring swallowed exception và redelivery có integration tests.
- [ ] Có owner/phê duyệt khi thay policies, TTL, routing và ACK mode.
- [ ] Sau release, theo dõi SLO business và DLQ/tracing, không chỉ broker CPU/queue depth.

## 20. Bài tập và câu hỏi tự kiểm tra

### Bài tập A — Sai binding nhưng confirm ACK

Producer phát `OrderCreated` vào direct exchange với key `orders.created.v2`, nhưng queue chỉ bind bằng `orders.created.v1`. Publisher nhận confirm ACK, không bật mandatory. Hãy giải thích vì sao event không tới queue và nêu ít nhất **ba thay đổi** giúp phát hiện sự cố trước production.

### Bài tập B — TTL ngắn hơn outage

Queue có `message-ttl=5.000 ms`; consumer tạm không hoạt động 30 giây. Một message cũng có per-message expiration `2.000 ms`. Hãy nêu thời hạn nào chi phối, các điều kiện ảnh hưởng thời điểm broker thực sự loại message và cách cấu hình DLX để điều tra thay vì mất dấu.

### Bài tập C — Hai loại “auto”

So sánh hai ứng dụng:

```text
App A (Java Client): basicConsume(queue, true, callback)
App B (Spring):      acknowledge-mode: auto
```

Nếu handler của cả hai ném exception trước DB commit, broker có thể redeliver trong trường hợp nào? Phụ thuộc cấu hình gì? Vì sao App B vẫn có thể mất event nếu code catch exception rồi return bình thường?

### Bài tập D — Queue trống, unacked cao

Management UI hiển thị `messages_ready=0` và `messages_unacknowledged=180`, trong khi consumer prefetch 200 và DB đang chậm. Có thể nói messages đã mất không? Hãy thiết kế ba phép đo để phân biệt consumer chậm, ACK lỗi và event đã commit.

### Bài tập E — Crash sau DB commit

Consumer đã update DB nhưng bị đóng connection trước khi ACK tới broker. RabbitMQ redeliver cùng `eventId`. Viết transaction/idempotency pseudocode để tránh tính phí hai lần rồi ACK delivery mới. Vì sao `deliveryTag` không phải khóa chống trùng?

### Bài tập F — Recovery từ ba nguồn

Một incident có 2.000 events unroutable, 500 expired events trong DLQ và 50 messages bị autoAck rồi handler fail. Hãy xây một bảng đối soát từ outbox, DLQ, processed-event ledger, xác định nguồn replay cho từng nhóm, checkpoint business và ngưỡng dừng replay nếu xuất hiện duplicate side effects.

### 20.1. Câu hỏi tự đánh giá

1. Publisher gửi đến exchange hay queue? Trường hợp default exchange khác gì?
2. Direct exchange kiểm tra routing key thế nào? Topic `*` và `#` khác nhau ở đâu?
3. Vì sao publisher confirm ACK không chứng minh message đã vào đúng queue?
4. `mandatory` và `basic.return` có thể giúp nhận biết trường hợp nào?
5. Tại sao một message có thể vừa returned vừa nhận publisher confirm ACK?
6. Alternate exchange có thể thay đổi cách suy luận “unroutable” ra sao?
7. Những bằng chứng nào giúp phân biệt sai binding với sai virtual host?
8. Vì sao `messages_ready=0` không đủ kết luận RabbitMQ đã làm mất message?
9. `messages_unacknowledged` cao cho biết điều gì về consumer?
10. Message TTL khác queue expiration (`x-expires`) và HTTP timeout như thế nào?
11. AMQP per-message `expiration` được biểu diễn theo đơn vị/kiểu dữ liệu nào?
12. Nếu queue TTL 10 giây và per-message TTL 3 giây, thời hạn nào chi phối?
13. Vì sao việc message được expired không bảo đảm nó biến khỏi metrics đúng từng mili-giây?
14. Khi message expired nhưng không có DLX, điều gì có thể xảy ra?
15. `x-death.reason` có thể có những giá trị nào và vì sao cần phân biệt?
16. `x-death.count` có bằng số lần Spring Retry gọi lại method không?
17. Queue max-length/overflow có thể khiến message mất dấu giống TTL thế nào?
18. Vì sao không dùng Management “Get messages” tùy tiện để chỉ quan sát dữ liệu production?
19. Java Client `basicConsume(..., true, ...)` đã ACK theo thời điểm nào?
20. Spring `AcknowledgeMode.NONE` có gần với Java `autoAck=true` không?
21. Spring `AcknowledgeMode.AUTO` có phải RabbitMQ noAck không? Giải thích.
22. Tại sao catch rồi nuốt DB exception trong Spring AUTO có thể gây mất message?
23. Với `AcknowledgeMode.MANUAL`, vì sao ACK nên gửi sau DB commit?
24. Nếu `basicAck` không tới broker sau khi DB đã commit, consumer cần cơ chế gì?
25. Dùng `deliveryTag` như khóa idempotency có đúng không? Vì sao?
26. `basicNack(..., requeue=true)` liên tục có thể gây vấn đề gì?
27. Khi hai consumer services cùng nghe một queue, cả hai có nhận bản sao mỗi message không?
28. Vì sao quorum queues vẫn không thể bảo vệ một publish unroutable hay consumer noAck?
29. Mỗi khi retry publish sau timeout, vì sao phải giữ logical event ID?
30. Incident được xem là khắc phục khi queue trống, hay khi event/business state đã được đối soát?

## 21. Tài liệu tham khảo cho phiên bản đang vận hành

RabbitMQ có sự khác biệt implementation theo queue type và phiên bản; trước khi sửa policies, dead-letter behavior hoặc ACK strategy, đối chiếu tài liệu đúng bản triển khai:

- RabbitMQ **Exchanges**: https://www.rabbitmq.com/docs/exchanges
- RabbitMQ **Publishers / routing, mandatory flag và confirms**: https://www.rabbitmq.com/docs/publishers
- RabbitMQ **Consumer Acknowledgements and Publisher Confirms**: https://www.rabbitmq.com/docs/confirms
- RabbitMQ **Time-to-Live and Expiration**: https://www.rabbitmq.com/docs/ttl
- RabbitMQ **Dead Letter Exchanges**: https://www.rabbitmq.com/docs/dlx
- RabbitMQ **Consumers**: https://www.rabbitmq.com/docs/consumers
- RabbitMQ **Queues**: https://www.rabbitmq.com/docs/queues
- RabbitMQ **Quorum Queues**: https://www.rabbitmq.com/docs/quorum-queues
- Spring AMQP **Reference Documentation**: https://docs.spring.io/spring-amqp/reference/

Các liên kết trên được đưa để người học kiểm tra khả năng/cú pháp của **đúng RabbitMQ, Java Client và Spring AMQP version**, không phải lệnh yêu cầu thay đổi production khi chưa có approval.

**Tiêu chí hoàn thành:** người học không chỉ nhìn `messages_ready=0` mà tái dựng được vòng đời publish → routing → enqueue → TTL/DLX → delivery → ACK → commit; dùng mandatory returns và correlated confirms để phát hiện sai binding; đọc đúng queue-level/per-message TTL, `x-death` và policies; phân biệt Java `autoAck=true`/Spring `NONE` với Spring `AUTO`/`MANUAL`; xử lý exception, retry/DLQ và idempotency để ngăn premature ACK; và đưa ra bằng chứng per-event/outbox/DB khi đối soát sự cố. **Không có một chỉ số đơn lẻ hoặc một lệnh purge nào thay thế được việc chứng minh event đã được định tuyến và nghiệp vụ đã commit đúng.**
