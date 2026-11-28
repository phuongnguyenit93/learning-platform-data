# Xác nhận thủ công từ listener và xử lý delivery tag

## Mục tiêu học tập

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, một consumer có thể nhận sự kiện `OrderCreated` nhưng bị lỗi khi ghi hóa đơn vào database. Nếu broker xem message đã hoàn thành ngay lúc giao cho ứng dụng, sự kiện có nguy cơ bị mất. Nếu ứng dụng yêu cầu xử lý lại mọi lỗi mà không giới hạn, nó có thể tạo vòng lặp redelivery liên tục. **Consumer acknowledgement** (xác nhận từ consumer) giúp phân biệt việc *nhận delivery* với việc *hoàn tất xử lý nghiệp vụ*.

Bài thuộc chương **Gửi nhận với Spring AMQP**, tập trung vào `@RabbitListener` và **manual acknowledgement** trong ứng dụng Spring Boot kết nối RabbitMQ qua **AMQP 0-9-1**. Sau bài, bạn có thể:

1. So sánh `AcknowledgeMode.AUTO`, `MANUAL` và `NONE` của Spring AMQP.
2. Nhận `com.rabbitmq.client.Channel` và **delivery tag** của message trong `@RabbitListener`.
3. Dùng đúng `basicAck`, `basicNack`, `basicReject` và các tham số `multiple`, `requeue`.
4. Đảm bảo một delivery được xác nhận trên **đúng channel**, tránh double ack và vô tình xác nhận cả message chưa xử lý.
5. Thiết kế luồng xử lý thành công, payload không hợp lệ, lỗi tạm thời, DLQ và mất kết nối.
6. Kết hợp manual ack với **idempotency**, transaction, prefetch và giám sát message `unacked`.

> **Phạm vi giao thức:** `Channel.basicAck` trong bài là **consumer acknowledgement**, không phải publisher confirm. Với Spring Boot 3.x và 4.0–4.1, RabbitMQ AMQP 0-9-1 sử dụng `spring-boot-starter-amqp`; từ Spring Boot 4.2, starter phù hợp là `spring-boot-starter-rabbitmq`. Bài không dùng RabbitMQ Stream native client.

## 1. Tại sao consumer cần xác nhận thủ công?

Giả sử Billing Service nghe queue `billing.order-created.q`:

```mermaid
sequenceDiagram
    autonumber
    participant O as Order Publisher
    participant R as RabbitMQ
    participant C as Billing @RabbitListener
    participant D as Billing Database
    O->>R: Publish OrderCreated
    R->>C: basic.deliver (deliveryTag=7)
    Note over R,C: Message ở trạng thái unacked
    C->>D: Lưu hóa đơn / ghi trạng thái idempotent
    D-->>C: Commit thành công
    C->>R: basic.ack(tag=7, multiple=false)
    Note over R: Broker có thể loại delivery khỏi queue
```

Broker không biết logic Java đã lưu hóa đơn, gọi API hay gửi email thành công hay chưa. Với **manual ack**, Spring AMQP giao quyền quyết định cho ứng dụng:

- **Thành công:** gọi `basicAck(deliveryTag, false)` sau khi thao tác cần thiết đã hoàn tất.
- **Thất bại cần kết thúc delivery hiện tại:** gọi `basicReject(deliveryTag, false)` hoặc `basicNack(deliveryTag, false, false)`; message sẽ đi tới dead-letter exchange nếu queue có DLX phù hợp, nếu không có thể bị loại bỏ.
- **Muốn broker giao lại:** gọi `basicNack(deliveryTag, false, true)` hoặc `basicReject(deliveryTag, true)`; phải kiểm soát nguy cơ retry vô hạn.
- **Chưa gửi ack/nack:** delivery vẫn **unacked** cho đến khi được xác nhận, hoặc channel/connection kết thúc khiến broker có thể đưa message về queue để giao lại.

**Điểm cốt lõi:** manual ack cho phép ứng dụng chọn thời điểm xác nhận, nhưng không tạo giao dịch nguyên tử giữa RabbitMQ và database. Nếu database đã commit rồi connection hỏng trước khi ack tới broker, message vẫn có thể bị gửi lại.

## 2. Phân biệt các chế độ acknowledgement của Spring AMQP

Spring AMQP sử dụng enum `org.springframework.amqp.core.AcknowledgeMode`:

| Chế độ | Ai xác nhận delivery? | Khi nào thích hợp? |
| --- | --- | --- |
| `AUTO` | **Listener container của Spring** xác nhận khi listener xử lý thành công; xử lý exception theo container/error handler/requeue policy. | Phù hợp phần lớn listener đồng bộ, muốn framework quản lý ack/nack. **Không phải AMQP auto-ack tại broker.** |
| `MANUAL` | **Mã ứng dụng** chịu trách nhiệm gọi `basicAck`/`basicNack`/`basicReject` (hoặc cơ chế async ack do Spring quản lý). | Cần kiểm soát rõ việc ack sau commit và phân loại lỗi. |
| `NONE` | Consumer dùng **broker auto-ack**; message được xem là đã giao mà không chờ ứng dụng ack. | Chỉ phù hợp khi chấp nhận khả năng mất message nếu consumer chết sau khi nhận. |

`AUTO` của Spring AMQP thường tương ứng **manual ack ở mức AMQP 0-9-1 nhưng do container xử lý**, vì vậy không được nhầm với `NONE`. Nếu chọn `MANUAL` mà listener không gửi ack/nack và vẫn giữ channel mở, lượng message `unacked` sẽ tăng đến giới hạn prefetch và consumer có thể ngừng nhận thêm.

Có hai cách áp dụng `MANUAL`:

**Đặt riêng cho một listener** (Spring AMQP hỗ trợ `ackMode` trên annotation):

```java
@RabbitListener(queues = "billing.order-created.q", ackMode = "MANUAL")
public void consume(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    // Xử lý nghiệp vụ...
    channel.basicAck(tag, false);
}
```

**Đặt ở listener container factory** cho một nhóm listener có cùng chính sách:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualAckListenerConfig {
    @Bean("manualAckContainerFactory")
    SimpleRabbitListenerContainerFactory manualAckContainerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(2);
        return factory;
    }
}
```

Rồi dùng `@RabbitListener(containerFactory = "manualAckContainerFactory", ...)` ở consumer mong muốn. Nếu đã có nhiều thiết lập mặc định do Spring Boot cấu hình (converters, retry advice, observation...), khi **tự tạo factory** cần kiểm tra và bổ sung các cấu hình đó phù hợp. Đừng vô tình bỏ những tùy chỉnh đang hoạt động chỉ vì muốn thay acknowledgement mode.

Trong ví dụ chính dưới đây dùng factory riêng để phân biệt manual ack với các listener khác. Trong một ứng dụng nhỏ, dùng `ackMode = "MANUAL"` ngay trên annotation cũng hợp lệ.

## 3. Delivery tag là gì?

Mỗi lần RabbitMQ phát một delivery vào consumer với manual ack, broker gắn cho delivery một **delivery tag**. RabbitMQ Java Client thể hiện nó bằng số nguyên dương kiểu `long`, tăng theo trình tự delivery **trên cùng channel**.

Điều quan trọng nhất: **delivery tag chỉ có ý nghĩa trong phạm vi một channel**. Nó không phải ID nghiệp vụ, offset của stream hay ID toàn cục của message. Hai channel khác nhau có thể cùng nhận tag `1`, `2`...; khi reconnect và tạo channel mới, trình tự tag bắt đầu lại trong phạm vi channel mới.

```text
Connection A
  Channel #1: deliveryTag = 1, 2, 3, 4, ...
  Channel #2: deliveryTag = 1, 2, 3, 4, ...

Connection B
  Channel #1: deliveryTag = 1, 2, 3, 4, ...

ACK của Channel A/#1, tag=2
  -> Chỉ có tác dụng trên delivery chưa ack của Channel A/#1.
  -> Không xác nhận tag=2 trên Channel A/#2 hay Connection B.
```

RabbitMQ yêu cầu ack/nack/reject **trên chính channel đã nhận delivery**. Nếu dùng channel khác, hoặc gửi ack lần thứ hai cho tag đã xử lý, broker có thể đóng channel với lỗi `PRECONDITION_FAILED - unknown delivery tag ...`.

### Lấy delivery tag trong @RabbitListener

**Cách 1 – Từ raw Spring AMQP Message**:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import java.io.IOException;

@RabbitListener(queues = "billing.order-created.q", ackMode = "MANUAL")
public void consume(Message message, Channel channel) throws IOException {
    long deliveryTag = message.getMessageProperties().getDeliveryTag();
    channel.basicAck(deliveryTag, false);
}
```

`Message` ở đây là `org.springframework.amqp.core.Message`, chứa `byte[]` payload và `MessageProperties`. Không nhầm với `org.springframework.messaging.Message<?>` hoặc `com.rabbitmq.client.Delivery` trong RabbitMQ Java Client thuần.

**Cách 2 – Inject trực tiếp qua AMQP header**:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import java.io.IOException;

@RabbitListener(queues = "billing.order-created.q", ackMode = "MANUAL")
public void consume(
        String payload,
        Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
        throws IOException {

    // Xử lý payload...
    channel.basicAck(deliveryTag, false);
}
```

Khi sử dụng `@Header`, Spring lấy thông tin delivery tag từ message metadata. Ở listener chuyển đổi payload sang object Java, **converter có thể thất bại trước khi phương thức listener được gọi**; phần xử lý đó thuộc listener error handler/container, cần được cấu hình kiểm thử riêng thay vì kỳ vọng mã `try/catch` bên trong listener luôn chạy.

Ngoài tag, có thể đọc `message.getMessageProperties().isRedelivered()` để biết cờ redelivery trong envelope. Cờ này chỉ mô tả tình trạng delivery theo broker, **không khẳng định** side effect nghiệp vụ đã hoặc chưa xảy ra; đừng dùng thay cho idempotency key.

## 4. Ba phương thức quyết định số phận delivery

### basicAck — xác nhận xử lý thành công

```java
channel.basicAck(deliveryTag, false);
```

Tham số thứ hai là `multiple`:

- `false`: ack **một delivery** có đúng `deliveryTag`.
- `true`: ack **tất cả delivery còn unacked có tag nhỏ hơn hoặc bằng `deliveryTag` trên cùng channel**.

Với `@RabbitListener` thông thường, hãy mặc định dùng `multiple=false`. Điều đó tránh vô tình ack trước những delivery khác vẫn đang xử lý.

### basicReject — từ chối một delivery

```java
channel.basicReject(deliveryTag, false);
```

Tham số thứ hai là `requeue`:

- `true`: yêu cầu RabbitMQ đưa delivery trở lại queue để có thể giao lại.
- `false`: từ chối không requeue; nếu queue có DLX phù hợp, message sẽ được dead-letter, nếu không thường bị bỏ.

`basicReject` chỉ từ chối **một** delivery và không có tham số `multiple`.

### basicNack — từ chối một hoặc nhiều delivery

```java
channel.basicNack(deliveryTag, false, false);
```

Thứ tự tham số là **`(deliveryTag, multiple, requeue)`**:

| Cách gọi | Ý nghĩa |
| --- | --- |
| `basicNack(tag, false, true)` | Từ chối **một** delivery và yêu cầu requeue. |
| `basicNack(tag, false, false)` | Từ chối **một** delivery, không requeue; dead-letter nếu cấu hình phù hợp. |
| `basicNack(tag, true, false)` | Từ chối **tất cả các delivery còn unacked đến tag này** trên cùng channel, không requeue. |

**Không dùng `basicNack(tag, true, ...)` chỉ vì muốn “nack message hiện tại”.** Với nhiều message in-flight, `multiple=true` có thể ảnh hưởng đến những message được giao trước đó.

### Bảng quyết định thường gặp

| Kết quả nghiệp vụ | Hành động thường phù hợp | Lý do |
| --- | --- | --- |
| Xử lý thành công và trạng thái đã commit | `basicAck(tag, false)` | Kết thúc delivery hiện tại |
| Event đã xử lý từ trước, xác minh bằng idempotency key | `basicAck(tag, false)` | Không cần làm lại side effect |
| Payload vô hiệu / version không hỗ trợ | `basicReject(tag, false)` | Chuyển DLQ để điều tra nếu có DLX |
| Downstream lỗi, hệ thống có DLQ và quy trình retry/backoff | `basicNack(tag, false, false)` | Chuyển sang nhánh xử lý lỗi; không tạo vòng lặp ngay |
| Lỗi tạm thời ngắn và requeue được kiểm soát | `basicNack(tag, false, true)` | Đưa về queue; cần giới hạn/tạm dừng để tránh redelivery loop |
| Connection đã hỏng trước khi ACK | Không thể tự khẳng định ACK đã tới broker | Delivery có thể được giao lại; xử lý idempotent |

## 5. Ví dụ Spring Boot: cấu hình queue và DLQ

Chúng ta dùng ba tài nguyên chính:

```text
orders.events (direct exchange)
    | routing key: order.created
    v
billing.order-created.q (durable queue, DLX=billing.errors)
    | basic.reject(..., false) hoặc basic.nack(..., false, false)
    v
billing.errors (direct exchange)
    | routing key: billing.failed
    v
billing.order-created.dlq (durable queue)
```

Ví dụ topology bằng Spring AMQP:

```java
package com.example.billing;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BillingMessagingTopology {
    public static final String EVENTS_EXCHANGE = "orders.events";
    public static final String QUEUE = "billing.order-created.q";
    public static final String ROUTING_KEY = "order.created";
    public static final String DLX = "billing.errors";
    public static final String DLQ = "billing.order-created.dlq";
    public static final String FAILED_KEY = "billing.failed";

    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange(EVENTS_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange billingDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(FAILED_KEY)
                .build();
    }

    @Bean
    Queue billingDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding billingEventsBinding(
            Queue billingQueue, DirectExchange ordersEventsExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersEventsExchange).with(ROUTING_KEY);
    }

    @Bean
    Binding billingDlqBinding(
            Queue billingDeadLetterQueue,
            DirectExchange billingDeadLetterExchange) {
        return BindingBuilder.bind(billingDeadLetterQueue)
                .to(billingDeadLetterExchange).with(FAILED_KEY);
    }
}
```

Khi `RabbitAdmin` được Spring Boot cấu hình và có quyền phù hợp, nó có thể khai báo các bean topology lên broker. Các queue đã tồn tại phải có tham số tương thích; thay đổi `x-dead-letter-exchange` trên queue hiện hữu bằng cách redeclare có thể tạo `PRECONDITION_FAILED`. Production nên xem xét cấu hình dead-letter bằng **policy** khi cần cập nhật mà không đổi code và cần phân chia quyền quản lý; tuyệt đối không dựa vào DLX như một cơ chế lưu trữ an toàn vô điều kiện.

**Ý nghĩa của ví dụ:** một message bị `nack(..., requeue=false)` có thể sang `billing.order-created.dlq` theo cấu hình. Nếu không cấu hình DLX và binding đích, message bị reject không requeue có nguy cơ bị bỏ; nếu DLX có nhưng đích không sẵn sàng, cũng cần phân tích các bảo đảm độ bền riêng. DLQ giúp điều tra/replay nhưng không tự quyết định khi nào nghiệp vụ được retry.

## 6. Ví dụ listener manual ack có phân loại kết quả

Đoạn mã sau:

- Nhận **đúng Channel** do listener container truyền vào.
- Lấy tag từ `MessageProperties`.
- Reject không requeue với payload không có `messageId` hoặc body rỗng.
- Nack không requeue khi xử lý nghiệp vụ thất bại; với topology ở mục 5, broker có thể đưa message vào DLQ.
- Ack **sau** khi `billingService.process(...)` trả về thành công.
- Không gọi ack/nack **hai lần** cho cùng tag.

```java
package com.example.billing;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@Component
public class BillingOrderListener {
    private final BillingService billingService;

    public BillingOrderListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(
            queues = BillingMessagingTopology.QUEUE,
            containerFactory = "manualAckContainerFactory")
    public void onOrderCreated(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();
        String payload = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // Kiểm tra dữ liệu trước khi gọi nghiệp vụ.
        if (eventId == null || eventId.isBlank()
                || payload.isBlank()) {
            System.err.println("Invalid message, reject tag=" + tag);
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Triển khai thực tế phải có transaction và idempotency.
            billingService.process(eventId, payload);
        } catch (Exception businessError) {
            System.err.println("Processing failed, nack tag="
                    + tag + ": " + businessError);
            // Với DLX ở mục 5: chuyển qua DLQ để điều tra/replay.
            channel.basicNack(tag, false, false);
            return;
        }

        // Chỉ ack sau khi xử lý nghiệp vụ đã thành công.
        channel.basicAck(tag, false);
        System.out.println("ACK tag=" + tag + ", eventId=" + eventId);
    }
}
```

Ở đây `BillingService` là service nghiệp vụ do ứng dụng hiện thực (ví dụ validate schema, ghi database, bảo đảm idempotency). Phương thức `process(eventId, payload)` cần kết thúc **sau khi transaction cần thiết đã commit**; nếu nó chỉ bắt đầu một tác vụ bất đồng bộ rồi trả về ngay, `basicAck` sẽ diễn ra quá sớm. Hãy thực hiện các thao tác database trong một service Spring riêng với `@Transactional` và trả về khi commit thành công.

Ví dụ interface thể hiện rõ hợp đồng:

```java
package com.example.billing;

public interface BillingService {
    // Trả về sau khi nghiệp vụ đã xử lý hoặc đã nhận diện
    // một eventId được xử lý trước đó theo cơ chế idempotent.
    void process(String eventId, String payload);
}
```

Để chạy trọn vẹn lab, cần cung cấp một bean hiện thực `BillingService`; phần nghiệp vụ tùy hệ thống nên không giả định schema database cụ thể. Nếu tích hợp JDBC/JPA, bổ sung Spring Boot JDBC/JPA starter tương ứng và một bảng inbox/idempotency có **unique constraint** cho event ID.

### Vì sao không đặt basicAck trong finally?

Ví dụ sau **sai** vì message hỏng vẫn được xác nhận thành công:

```java
try {
    billingService.process(eventId, payload);
} finally {
    channel.basicAck(tag, false); // SAI nếu business xử lý lỗi
}
```

Không được ack trước transaction:

```java
channel.basicAck(tag, false); // SAI thời điểm
billingService.process(eventId, payload);
```

Nếu service ném exception sau dòng `basicAck`, broker có thể đã xóa delivery nên message không được xử lý lại. Ngược lại, nếu `basicAck` ném `IOException` sau khi database đã commit, **không được kết luận broker chắc chắn chưa nhận ACK**. Trạng thái có thể không xác định do lỗi mạng: rely vào idempotency khi redelivery thay vì cố ack lại cùng tag/channel đang hỏng.

### Khi nào dùng requeue=true?

`channel.basicNack(tag, false, true)` có ích khi lỗi thực sự thoáng qua và hệ thống có cơ chế tránh vòng lặp, ví dụ tạm ngưng consumer, giới hạn nỗ lực, delay hoặc chính sách cấp broker. **Requeue không đồng nghĩa chờ thêm 5 giây.** RabbitMQ có thể giao lại ngay lập tức cho consumer này hoặc consumer khác, tạo vòng lặp lỗi và tiêu tốn CPU, băng thông, I/O.

Một lựa chọn rõ ràng hơn khi cần điều tra là `basicNack(tag, false, false)` đến DLQ và vận hành retry/replay qua một workflow có kiểm soát. Với queue quorum, còn có delivery-limit và cơ chế dead-lettering riêng; đừng phụ thuộc vào cùng một số lần giao lại đối với mọi loại queue.

## 7. Delivery tag, multiple và prefetch khi có concurrency

Một channel có thể có nhiều delivery chưa được xác nhận. Giả sử channel nhận các delivery có tag 21, 22, 23, 24:

| Lệnh trên cùng channel | Kết quả |
| --- | --- |
| `basicAck(24, false)` | Chỉ ack tag 24; 21–23 vẫn unacked |
| `basicAck(24, true)` | Ack tất cả tag **còn unacked ≤ 24** |
| `basicNack(23, false, true)` | Chỉ requeue delivery 23 |
| `basicNack(23, true, false)` | Nack tất cả tag còn unacked ≤ 23; nếu DLX tồn tại có thể chuyển dead-letter |
| `basicReject(22, false)` | Chỉ reject delivery 22, không có tùy chọn multiple |

**Rủi ro của `multiple=true`:** nếu tag 23 xử lý xong trước tag 22, gọi `basicAck(23, true)` sẽ ack cả tag 22 dù xử lý của tag 22 chưa hoàn thành. Nếu sau đó tag 22 bị nack/ack thêm lần nữa, broker có thể đóng channel vì `unknown delivery tag`.

Đối với một listener xử lý từng message rồi xác nhận, **luôn bắt đầu bằng `multiple=false`**. Chỉ dùng multi-ack khi ứng dụng thật sự sở hữu và điều phối đầy đủ mọi delivery chưa ack trên **cùng channel**, bảo đảm chúng đã hoàn thành trước khi gửi lệnh.

### Prefetch là giới hạn in-flight, không phải số lần retry

Trong factory minh họa `setPrefetchCount(10)`, RabbitMQ có thể chuyển cho mỗi consumer số delivery chưa ack tối đa theo giới hạn QoS đang áp dụng. Với `concurrentConsumers=2`, container có thể có hai consumer xử lý song song; mỗi consumer có channel/delivery tag riêng. Đừng cộng tag giữa các channel hoặc dùng một biến `lastDeliveryTag` toàn ứng dụng.

Trên RabbitMQ, `prefetch=0` có ý nghĩa **không đặt giới hạn** ở mức API AMQP 0-9-1, dù loại queue có thể áp giới hạn riêng. Nếu consumer làm việc nặng hoặc xử lý message lớn, prefetch quá cao có thể gây tăng bộ nhớ và nhiều message `unacked`. Nếu prefetch quá thấp, thông lượng có thể giảm.

### Không dùng delivery tag làm khóa idempotency

`deliveryTag=5` hôm nay và `deliveryTag=5` sau reconnect có thể chỉ hai delivery khác nhau. Nếu message `OrderCreated` bị giao lại, tag của lần sau có thể **khác** tag trước. Vì thế:

- Dùng **business event ID** hoặc `messageId` ổn định làm idempotency key.
- Dùng delivery tag chỉ để **xác nhận lần giao hiện tại**.
- Giữ cùng business ID nếu producer retry **cùng một sự kiện logic**.

## 8. Transaction database, mất kết nối và idempotency

Manual ack giúp chọn thời điểm, nhưng vẫn tồn tại khe hở giữa hai hệ thống:

```mermaid
sequenceDiagram
    autonumber
    participant B as Billing Listener
    participant DB as Database
    participant R as RabbitMQ
    B->>DB: INSERT inbox(eventId) + UPDATE billing
    DB-->>B: COMMIT thành công
    Note over B,R: Connection hỏng trước khi basic.ack tới broker
    R-->>B: Redelivery của cùng event (có thể tag mới)
    B->>DB: Kiểm tra eventId theo unique constraint
    DB-->>B: Đã xử lý: không tạo hóa đơn lần hai
    B->>R: basic.ack(tag mới, false)
```

**Một cách triển khai inbox pattern:**

1. Producer cung cấp `eventId` ổn định trong payload/header.
2. Consumer bắt đầu database transaction.
3. Thử ghi `eventId` vào bảng `processed_event` có **unique constraint**; hai consumer cùng nhận một sự kiện sẽ không thể cùng ghi thành công một ID.
4. Nếu ID chưa xử lý, cập nhật hóa đơn trong **cùng transaction** rồi commit; nếu ID đã có, bỏ qua side effect.
5. Chỉ sau khi transaction hoàn tất, gửi `basicAck` cho delivery tương ứng.

Không sử dụng mô hình “`SELECT` xem đã tồn tại rồi mới `INSERT`” mà thiếu unique constraint: hai consumer có thể cùng đọc “chưa tồn tại” rồi đồng thời xử lý. Cũng không được ghi inbox `eventId` đã xử lý trong transaction **khác** với transaction cập nhật hóa đơn nếu điều đó tạo ra khả năng “đánh dấu đã xử lý” nhưng chưa cập nhật nghiệp vụ.

> Với API ngoài không hỗ trợ transaction database (gửi email, thanh toán, HTTP), cần thêm idempotency key tới hệ thống đích hoặc cơ chế outbox và reconciliation. Manual ack **không bảo đảm exactly-once xuyên RabbitMQ và mọi side effect**.

### Khi listener chết mà chưa ack

Nếu process crash, channel đóng hoặc connection mất trong lúc message còn unacked, RabbitMQ sẽ requeue những delivery chưa được xác nhận, sau khi broker phát hiện sự cố. Consumer khác có thể nhận lại message. Trạng thái `redelivered=true` có thể xuất hiện, nhưng không phải chứng cứ đáng tin cậy rằng DB đã commit hay chưa; cách đúng vẫn là kiểm tra event ID.

## 9. Failure modes cần kiểm soát

| Triệu chứng | Khả năng nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Queue có `messages_unacknowledged` tăng liên tục | Listener manual mode quên ack/nack ở một nhánh; xử lý bị treo | Rà soát mọi nhánh kết thúc, timeout nghiệp vụ, prefetch |
| Channel bị đóng với `PRECONDITION_FAILED - unknown delivery tag` | Double ack/nack, dùng sai channel hoặc dùng `multiple=true` không an toàn | Ack một lần/tag trên đúng channel, `multiple=false` |
| Message cứ quay lại ngay sau lỗi | `basicNack(..., requeue=true)` lặp lại không có backoff | Chuyển qua retry/DLQ có giới hạn hoặc tạm dừng consumer |
| Message biến mất sau `basicReject(tag, false)` | Queue không có DLX/route phù hợp | Cấu hình và kiểm thử DLX/DLQ, kiểm tra chính sách |
| DB đã ghi nhưng message vẫn redelivered | Ack mất do channel/network lỗi sau commit | Dùng durable inbox/idempotency; ack lại delivery mới sau khi xác minh |
| Listener không vào method dù message đến | Message converter/validation thất bại trước invocation | Kiểm tra error handler/container; kiểm thử xử lý poison message |
| Nhiều replica xử lý trùng một event nghiệp vụ | Redelivery hoặc producer gửi duplicate | Unique event ID, transaction và idempotency |
| Chỉ một consumer làm việc, throughput thấp | Prefetch/concurrency thấp hoặc logic xử lý chậm | Đo thời gian xử lý, tăng concurrency/prefetch trong giới hạn tài nguyên |
| Consumer đột ngột ngừng nhận message mới | Prefetch đã đầy vì nhiều delivery unacked | Kiểm tra số unacked, exception chưa xử lý và callback ack |
| Ack ném `IOException` | Channel/connection hỏng; trạng thái ACK có thể không chắc chắn | Không tiếp tục dùng channel hỏng; quan sát recovery/redelivery |

### Trường hợp đặc biệt: error handler và async listener

Với `AcknowledgeMode.MANUAL`, **đừng giả định** một exception bị ném từ listener luôn tạo ra đúng `basicNack` bạn muốn; behavior còn phụ thuộc container, error handler và loại lỗi. Bài thực hành dùng `try/catch` phân nhánh ngay trong listener để rõ từng quyết định. Những lỗi xảy ra **trước lúc gọi phương thức** (convert payload, validate argument...) cần được xử lý theo chính sách error handler riêng.

Spring AMQP cũng hỗ trợ `@RabbitListener` trả về `CompletableFuture` hoặc `Mono` ở những phiên bản phù hợp. Khi đó, framework có cơ chế **ack/nack theo kết quả hoàn tất bất đồng bộ** trong manual mode. Nếu sử dụng cơ chế đó, **không tự gọi basicAck lần nữa** cho cùng delivery; tránh trộn hai cơ chế sở hữu acknowledgement trên một listener.

### Consumer acknowledgement khác publisher confirm

| Cơ chế | Ai gửi? | Đích đến | Xác nhận điều gì? |
| --- | --- | --- | --- |
| Publisher confirm | RabbitMQ → publisher | Producer channel | Broker đã chấp nhận/hoàn tất xử lý publish theo ngữ nghĩa xác nhận của queue |
| Consumer ack (`basicAck`) | Consumer → RabbitMQ | Consumer channel | Ứng dụng thông báo delivery có thể xem là đã xử lý |
| Basic return với mandatory | RabbitMQ → publisher | Producer channel | Message không định tuyến đến queue nào theo điều kiện mandatory |

Chúng độc lập: publisher có thể đã nhận confirm **trước khi consumer xử lý**, và consumer vẫn phải ack/nack. Không dùng publish sequence number như delivery tag của consumer.

## 10. Bài thực hành

Chuẩn bị RabbitMQ lab, queue `billing.order-created.q`, DLQ `billing.order-created.dlq` và các bean topology ở mục 5. Dùng Spring Boot starter đúng phiên bản, cấu hình `spring.rabbitmq.host`, port, user/vhost và quyền đủ tạo topology trong môi trường thử nghiệm.

**Bài 1 — Ack thủ công thành công.** Gửi message UTF-8 với `messageId=evt-1001` và payload hợp lệ; sử dụng bean `BillingService` đơn giản trong lab. Kiểm tra log `ACK tag=...` và queue `messages_unacknowledged` trở về 0.

**Bài 2 — Không ack.** Tạm thời bỏ `basicAck` trong bản lab và đặt `prefetch=1`. Gửi hai message; kiểm tra message đầu vẫn unacked và consumer chưa nhận message tiếp theo trên cùng consumer. Khởi động lại consumer; kiểm tra redelivery của message chưa ack. Hoàn nguyên code sau bài tập.

**Bài 3 — Reject payload không hợp lệ.** Gửi message không có `messageId` hoặc body rỗng. Xác minh `basicReject(tag, false)`, queue gốc giảm và DLQ nhận message nếu topology/DLX đã được khai báo đúng.

**Bài 4 — Lỗi nghiệp vụ.** Cho `BillingService.process(...)` ném exception. Xác minh listener gửi `basicNack(tag, false, false)` và message đi tới DLQ; phân biệt với `requeue=true`.

**Bài 5 — Requeue loop trong lab.** Cố tình dùng `basicNack(tag, false, true)` với consumer luôn thất bại, chỉ gửi **một** message và quan sát redelivery liên tục trong thời gian ngắn. Dừng ngay sau khi đo và chuyển sang policy có DLQ/backoff. Không thực hiện trong production.

**Bài 6 — Delivery tag theo channel.** Chạy hai consumer/connection riêng; ghi tag nhận ở từng consumer. Giải thích vì sao hai tag bằng nhau không đại diện cho cùng message.

**Bài 7 — Crash sau DB commit.** Mô phỏng workflow ghi inbox và hóa đơn thành công, nhưng ứng dụng bị ngắt trước ack. Khởi động lại và xác minh delivery mới được xử lý bằng idempotency key, không tạo hóa đơn trùng.

**Bài 8 — Multi-ack nguy hiểm.** Dùng ví dụ tag 21–24 ở mục 7, phân tích điều gì xảy ra nếu tag 24 hoàn tất trước tag 22 và code gọi `basicAck(24, true)`. Không cần cố tình đóng channel bằng lỗi double ack trên môi trường thật.

### Bảng kết quả mong đợi

| Tình huống | Hành động của listener | Kết quả cần kiểm chứng |
| --- | --- | --- |
| Ghi DB thành công | `basicAck(tag, false)` | Delivery được hoàn tất trên broker |
| Message thiếu ID | `basicReject(tag, false)` | Nếu DLX hoạt động, message vào DLQ |
| Lỗi nghiệp vụ, chọn DLQ | `basicNack(tag, false, false)` | Không quay lại queue gốc ngay; kiểm tra DLQ |
| Nack với requeue=true | `basicNack(tag, false, true)` | Có thể redelivery nhanh, phải kiểm soát |
| Process chết trước ack | Không có ack hợp lệ | Delivery có thể được giao lại sau khi channel đóng |
| Ack tag trên channel khác | Thao tác sai giao thức | Có thể gây `unknown delivery tag` và đóng channel |
| Ack tag đã ack | Double acknowledgement | Có thể gây `unknown delivery tag` |

## 11. Checklist triển khai production

- [ ] Chọn `MANUAL` rõ ràng ở factory hoặc từng listener, hiểu khác biệt với Spring `AUTO` và `NONE`.
- [ ] Mỗi delivery kết thúc bằng đúng một quyết định: ack, nack, reject hoặc xử lý đặc biệt theo error policy.
- [ ] Ack/nack/reject đúng tag và **đúng channel**, mặc định `multiple=false`.
- [ ] Ghi trạng thái nghiệp vụ an toàn **trước khi ack**; không ack trong `finally`.
- [ ] Dùng event ID ổn định, unique constraint/inbox và idempotent side effects.
- [ ] Có DLX/DLQ hoặc kế hoạch xử lý poison message; không vô tình drop khi requeue=false.
- [ ] Không tạo vòng lặp requeue=true không giới hạn; dùng retry/backoff và ngưỡng lỗi thích hợp.
- [ ] Đo queue depth, unacked, redelivery, DLQ, thời gian xử lý và lỗi channel.
- [ ] Cấu hình prefetch/concurrency theo tải, không dùng delivery tag làm ID nghiệp vụ.
- [ ] Kiểm thử lỗi converter, exception trước invocation, crash sau commit và mất kết nối trước ack.

## Câu hỏi tự kiểm tra

1. Tại sao `AcknowledgeMode.AUTO` của Spring AMQP không đồng nghĩa `autoAck=true` của RabbitMQ?
2. Vì sao delivery tag `5` trên channel A khác delivery tag `5` trên channel B?
3. Điều gì xảy ra khi gọi `basicAck(tag, true)` trong lúc một message tag nhỏ hơn vẫn đang xử lý?
4. Khi nào nên chọn `basicReject(tag, false)` thay vì `basicNack(tag, false, true)`?
5. Nếu không có DLX, message bị nack với `requeue=false` có thể đi đâu?
6. Tại sao commit database thành công rồi ack vẫn có nguy cơ tạo duplicate side effect sau crash?
7. Vì sao `isRedelivered()` hoặc delivery tag không đủ để xác định event đã xử lý?
8. Prefetch và lượng message `unacked` liên quan như thế nào?
9. Khi message conversion thất bại trước lúc gọi listener, `try/catch` trong listener có chạy không?
10. Publisher confirm có thay thế consumer ack không? Vì sao?

## Tài liệu tham khảo

- [Spring AMQP — Enable Listener Endpoint Annotations: Manual Ack và Delivery Tag](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html)
- [Spring AMQP — Handling Exceptions và Manual Acknowledgements](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html)
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html)
- [Spring AMQP — Asynchronous Consumer, Prefetch và Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Configuration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
