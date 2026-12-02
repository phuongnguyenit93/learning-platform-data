# Publish-subscribe cho sự kiện có nhiều bên quan tâm

Trong một nền tảng thương mại điện tử, khi đơn hàng được tạo, nhiều hệ thống muốn biết sự kiện đó: dịch vụ thông báo gửi email, phân tích cập nhật báo cáo, kiểm toán lưu dấu vết và kho vận chuẩn bị thực hiện đơn. Nếu dịch vụ đơn hàng gọi trực tiếp từng dịch vụ bằng HTTP, nó phải biết danh sách các bên nhận, quản lý lỗi/timeout của từng bên và thay đổi mã nguồn khi xuất hiện subscriber mới.

**Publish-subscribe (pub/sub)** giải quyết bằng cách cho producer **phát một sự kiện tới exchange**, còn RabbitMQ phân phối sự kiện tới **nhiều queue** dựa trên binding. Mỗi nhóm nghiệp vụ sở hữu một queue riêng và xử lý bản sao thông điệp độc lập; producer không cần biết mỗi nhóm có bao nhiêu consumer. Mẫu này khác **request-reply/RPC**, nơi một bên gửi yêu cầu và mong đợi phản hồi cho một lời gọi cụ thể.

Bài thuộc chương **RPC và mẫu tích hợp** của module RabbitMQ. Ta sẽ thiết kế exchange, queue, binding và routing bằng Java/Spring AMQP, rồi thảo luận ACK, publisher confirm, retry, DLQ, quorum queue, giới hạn tải và vận hành để tránh nhầm pub/sub với broadcast không có bảo đảm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt pub/sub với work queue cạnh tranh consumer và với RPC request-reply.
2. Giải thích tại sao mỗi nhóm subscriber cần **queue độc lập**, còn các instance cùng nhóm thường đọc **chung một queue**.
3. Chọn `fanout`, `direct` hoặc `topic` exchange phù hợp; giải thích routing key và binding key (`*`, `#`).
4. Xây dựng topology Spring Boot có nhiều subscriber nhận một sự kiện theo những quy tắc khác nhau.
5. Cấu hình producer với message ID, publisher confirms và mandatory returns; phân biệt **đã vào broker** với **đã được nghiệp vụ xử lý**.
6. Thiết kế mỗi subscriber có ACK/retry/DLQ và idempotency riêng, tránh việc một bên lỗi phá vỡ logic của bên khác.
7. Chọn durable queue hay ephemeral/anonymous queue, tính đến thời điểm subscribe và khả năng lưu backlog.
8. Chẩn đoán tình huống subscriber không nhận message, duplicate, sai binding, slow consumer và backlog tăng.

## 2. Bản chất: một publish, nhiều queue, nhiều luồng xử lý

Giả sử producer phát sự kiện `orders.created.v1`. Ba nhóm cần nhận: Notification, Analytics và Audit. Một nhóm thứ tư là Fulfillment chỉ quan tâm `orders.paid.v1`.

```mermaid
flowchart TB
    P["Order service: Publisher"] -->|"orders.created.v1"| E["Topic exchange: commerce.events"]
    E -->|"orders.created.*"| N["commerce.notifications.q"]
    E -->|"orders.#"| A["commerce.analytics.q"]
    E -->|"#"| U["commerce.audit.q"]
    E -.->|"orders.paid.* (không khớp sự kiện này)"| F["commerce.fulfillment.q"]
    N --> N1["Notification consumer"]
    A --> A1["Analytics consumer"]
    U --> U1["Audit consumer"]
    F --> F1["Fulfillment consumer"]
```

Exchange là **điểm định tuyến**, không phải một queue chứa backlog chung để mọi subscriber lần lượt đọc. Khi một sự kiện khớp ba binding tới ba queue, RabbitMQ đưa **một bản vào mỗi queue**. Các queue có trạng thái Ready/Unacked, consumer, độ trễ và chính sách xử lý lỗi độc lập.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Publisher | Tạo sự kiện và gửi vào exchange | Order service phát `orders.created.v1` |
| Exchange | Định tuyến tới những queue khớp binding | `commerce.events` loại `topic` |
| Routing key | Phân loại sự kiện theo chủ đề | `orders.created.v1` |
| Binding key | Quy tắc subscriber muốn nhận | `orders.created.*` hoặc `orders.#` |
| Queue | Backlog riêng của một nhóm quan tâm | `commerce.notifications.q` |
| Consumer | Worker xử lý từng delivery từ queue | Notification instance #1, #2... |

**Cần nhớ:** Cùng một queue có thể có nhiều binding cùng khớp message, nhưng RabbitMQ không vì thế lưu message hai lần trong **cùng queue**. Ngược lại, hai queue khác nhau khớp cùng một event thì mỗi queue nhận một bản.

## 3. Pub/sub, competing consumers và RPC khác nhau

| Mô hình | Định tuyến | Ai nhận? | Khi nên dùng |
|---|---|---|---|
| **Publish-subscribe** | Một exchange → nhiều queue | Mỗi nhóm nghiệp vụ có queue riêng, có thể cùng nhận event | `OrderCreated` cho Email, Analytics, Audit |
| **Competing consumers / work queue** | Một queue → nhiều consumer | Thông thường mỗi delivery chỉ do **một** consumer trong nhóm xử lý | Nhiều worker cùng chạy tác vụ gửi email |
| **Request-reply / RPC** | Request tới server; reply qua reply queue hoặc direct reply-to | Client chờ một kết quả tương quan với request | Hỏi trạng thái hạn mức hoặc báo giá ngay lúc gọi |

Ví dụ có hai phiên bản `notification-service` cùng consume `commerce.notifications.q`: chúng **chia công việc**, không phải mỗi phiên bản đều nhận toàn bộ sự kiện. Trong khi đó, `analytics-service` consume queue khác nên vẫn nhận bản sao của sự kiện gửi vào Notification.

Đừng hiểu pub/sub là "mỗi `@RabbitListener` tự có một bản" nếu hai listener cùng chỉ vào một queue. Với fan-out nghiệp vụ, **cần có nhiều queue** được bind.

### Pub/sub là sự kiện, không phải lệnh có người nhận cụ thể

Một sự kiện nên diễn đạt **điều đã xảy ra**, chẳng hạn `OrderCreated`, `PaymentSettled`; các subscriber tự quyết định phản ứng. Ngược lại, `SendWelcomeEmail` là lệnh có trách nhiệm xử lý rõ ràng, thường hợp với work queue. Producer sự kiện không nên chờ ACK nghiệp vụ từ mọi subscriber ngay trong request HTTP ban đầu, vì như vậy lại tạo coupling đồng bộ.

**Correlation ID** hoặc trace ID trong header hữu ích để theo dõi hành trình của sự kiện, nhưng chúng **không** biến pub/sub thành RPC. Một `replyTo` chỉ có ý nghĩa khi ứng dụng chủ động xây dựng request-reply.

## 4. Chọn exchange type cho pub/sub

RabbitMQ định tuyến theo kiểu exchange và binding. Ba loại đặc biệt hữu ích:

| Exchange | Quy tắc | Phù hợp khi | Lưu ý |
|---|---|---|---|
| `fanout` | Gửi tới mọi queue được bind; **bỏ qua routing key** | Broadcast log/config/event tới tất cả subscriber | Subscriber không lọc event bằng binding key |
| `direct` | Routing key **bằng chính xác** binding key | Một vài loại event cố định, mỗi key có thể bind nhiều queue | Vẫn có thể pub/sub nếu nhiều queue bind cùng key |
| `topic` | So khớp routing key có các từ phân tách bằng dấu `.` | Nhiều loại event, subscriber chọn theo pattern | Thiết kế tên event và wildcard cẩn thận |

**Topic pattern:**

- `*` khớp **đúng một** phần của routing key.
- `#` khớp **không hoặc nhiều** phần.
- `orders.created.*` khớp `orders.created.v1` nhưng **không** khớp `orders.created` hay `orders.created.eu.v1`.
- `orders.#` khớp `orders`, `orders.created.v1`, `orders.paid.v1`, nhưng không khớp `inventory.low.v1`.
- `#` có thể khớp mọi routing key.

### Bảng định tuyến mẫu

| Event routing key | Notification: `orders.created.*` | Analytics: `orders.#` | Fulfillment: `orders.paid.*` | Audit: `#` |
|---|---|---|---|---|
| `orders.created.v1` | Có | Có | Không | Có |
| `orders.paid.v1` | Không | Có | Có | Có |
| `orders.cancelled.v1` | Không | Có | Không | Có |
| `inventory.low.v1` | Không | Không | Không | Có |

**Một điều dễ nhầm:** `fanout` không yêu cầu phải publish nhiều lần. Producer gọi `basicPublish` hoặc `RabbitTemplate.send` **một lần**, exchange có thể định tuyến tới nhiều queue. Với `topic`, kết quả tương tự nhưng chỉ tới những queue có pattern phù hợp.

## 5. Ví dụ nhỏ nhất với fanout exchange

Nếu hai hệ thống Search Index và Audit cần **mọi** sự kiện được phát trong một miền, fanout là lựa chọn đơn giản:

```text
                      +--> Queue search.indexing --> Search indexer
Event producer --> fanout exchange
                      +--> Queue audit.events  --> Audit processor
```

Java RabbitMQ client:

```java
try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {
    channel.exchangeDeclare("demo.broadcast", "fanout", true);

    channel.queueDeclare("demo.search.indexing", true, false, false, null);
    channel.queueDeclare("demo.audit.events", true, false, false, null);

    channel.queueBind("demo.search.indexing", "demo.broadcast", "");
    channel.queueBind("demo.audit.events", "demo.broadcast", "");

    byte[] body = "order-created:O-1001".getBytes(StandardCharsets.UTF_8);
    channel.basicPublish(
            "demo.broadcast",
            "ignored.by.fanout",
            MessageProperties.PERSISTENT_TEXT_PLAIN,
            body);
}
```

Đoạn mã giả định đã import `Connection`, `Channel`, `MessageProperties`, `StandardCharsets` và có `ConnectionFactory factory` trỏ tới broker; khối trên dùng **Java AMQP 0-9-1 Client**, khác với ví dụ Spring Boot hoàn chỉnh phía sau. Cả hai queue đều nhận một bản dù routing key được đặt là `ignored.by.fanout`.

**Giới hạn của ví dụ tối giản:** `PERSISTENT_TEXT_PLAIN` và queue durable chỉ thiết lập điều kiện lưu trữ; để biết broker đã chấp nhận lần publish, cần bật publisher confirms. Nếu chưa có queue/binding lúc publish, message có thể không được lưu để phát lại cho subscriber về sau.

## 6. Queue bền vững hay queue tạm thời?

Pub/sub có hai nhu cầu rất khác:

| Nhu cầu | Loại queue thường phù hợp | Subscriber offline sẽ thế nào? |
|---|---|---|
| Consumer nghiệp vụ cần xử lý **mọi event kể từ lúc đăng ký** | Named durable queue; persistent message; confirms | Backlog có thể được giữ trong queue khi không có consumer, tùy broker/policy |
| Live monitoring chỉ quan tâm event **khi đang kết nối** | Exclusive, auto-delete, non-durable queue tên phát sinh | Queue bị xóa khi subscriber/ngữ cảnh sở hữu kết thúc, không giữ lịch sử |

Một ví dụ queue tạm bằng Java client:

```java
String temporaryQueue = channel.queueDeclare().getQueue();
channel.queueBind(temporaryQueue, "demo.broadcast", "");
// Mỗi instance monitoring tạo một queue riêng.
// Khi connection chứa queue exclusive đóng, queue đó bị xóa.
```

Trong Spring AMQP, `AnonymousQueue` có thể dùng để tạo queue có tên ngẫu nhiên, non-durable/exclusive/auto-delete. Nhưng với Email, Billing hoặc Audit cần bảo đảm xử lý sau khi restart, hãy dùng queue **có tên ổn định**, được provision trước khi publish.

**Hai giới hạn quan trọng:**

1. Durable queue **không thể giữ event được publish trước khi queue/binding tồn tại**. RabbitMQ queue thông thường không tự replay lịch sử từ exchange.
2. Durable queue + persistent message vẫn cần publisher confirms, replica phù hợp, ACK đúng cách và kiểm tra policy về TTL/queue-length để tăng độ tin cậy; không có bảo đảm tuyệt đối nếu cấu hình hoặc hạ tầng không phù hợp.

Nếu subscriber mới cần đọc lại lịch sử nhiều tháng, cân nhắc event log/stream, sự kiện lưu ở database hoặc backfill; queue pub/sub thông thường chỉ chứa những message **đã được route tới queue đó** và còn được retention/policy giữ lại.

## 7. Thực hành Spring Boot: bốn subscriber khác nhau

Ta xây dựng ví dụ **Spring Boot 3.5 + Java 17+**, sử dụng Spring AMQP với AMQP 0-9-1. Với Spring Boot 3.5, dependency là `spring-boot-starter-amqp`; với Spring Boot 4.x, dùng `spring-boot-starter-rabbitmq` cho RabbitMQ AMQP 0-9-1. Không dùng nhầm các starter AMQP 1.0 khi triển khai ví dụ này.

### 7.1. Chạy RabbitMQ

```bash
docker run -d --name rabbitmq-pubsub-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Kết nối local sử dụng cổng AMQP `5672` và Management `http://localhost:15672`; tài khoản `guest/guest` chỉ dành cho lab ở môi trường loopback. Nếu đã có broker chạy trên cùng cổng, dùng instance đó hoặc đổi port mapping. Không chạy các thao tác xóa queue của bài lab trên broker production.

### 7.2. Maven và application.yml

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Các dependency khác do Spring Boot BOM quản lý. Cấu hình:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

- `publisher-confirm-type: correlated` bật publisher confirms có `CorrelationData` để biết broker ACK/NACK lần publish.
- `publisher-returns: true` và `mandatory: true` cho phép producer được thông báo khi message không thể định tuyến **tới bất kỳ queue nào**.
- `acknowledge-mode: auto` của Spring AMQP nghĩa là container ACK **sau khi listener thành công**; không nhầm với broker `autoAck=true` của Java client.
- `default-requeue-rejected: false` giúp lỗi không bị requeue ngay vô hạn; khi queue có DLX hợp lệ, broker chuyển message bị reject vào DLQ.

Trong môi trường khác local, hãy dùng tài khoản riêng, vhost đúng, TLS và secrets; không commit credentials.

## 8. Khai báo topic exchange, bốn queue và DLQ riêng

Tạo file `CommerceEventTopology.java`:

```java
package example.pubsub;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CommerceEventTopology {
    public static final String EVENTS = "commerce.events";
    public static final String DLX = "commerce.events.dlx";

    public static final String NOTIFICATIONS = "commerce.notifications.q";
    public static final String ANALYTICS = "commerce.analytics.q";
    public static final String FULFILLMENT = "commerce.fulfillment.q";
    public static final String AUDIT = "commerce.audit.q";

    @Bean
    Declarables commerceDeclarables() {
        TopicExchange events = new TopicExchange(EVENTS, true, false);
        DirectExchange dead = new DirectExchange(DLX, true, false);

        Queue notifyQ = QueueBuilder.durable(NOTIFICATIONS)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("notifications.failed")
                .build();
        Queue analyticsQ = QueueBuilder.durable(ANALYTICS)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("analytics.failed")
                .build();
        Queue fulfillmentQ = QueueBuilder.durable(FULFILLMENT)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("fulfillment.failed")
                .build();
        Queue auditQ = QueueBuilder.durable(AUDIT)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("audit.failed")
                .build();

        Queue notifyDlq = QueueBuilder
                .durable("commerce.notifications.dlq").build();
        Queue analyticsDlq = QueueBuilder
                .durable("commerce.analytics.dlq").build();
        Queue fulfillmentDlq = QueueBuilder
                .durable("commerce.fulfillment.dlq").build();
        Queue auditDlq = QueueBuilder
                .durable("commerce.audit.dlq").build();

        return new Declarables(
                events, dead,
                notifyQ, analyticsQ, fulfillmentQ, auditQ,
                notifyDlq, analyticsDlq, fulfillmentDlq, auditDlq,

                BindingBuilder.bind(notifyQ).to(events)
                        .with("orders.created.*"),
                BindingBuilder.bind(analyticsQ).to(events)
                        .with("orders.#"),
                BindingBuilder.bind(fulfillmentQ).to(events)
                        .with("orders.paid.*"),
                BindingBuilder.bind(auditQ).to(events)
                        .with("#"),

                BindingBuilder.bind(notifyDlq).to(dead)
                        .with("notifications.failed"),
                BindingBuilder.bind(analyticsDlq).to(dead)
                        .with("analytics.failed"),
                BindingBuilder.bind(fulfillmentDlq).to(dead)
                        .with("fulfillment.failed"),
                BindingBuilder.bind(auditDlq).to(dead)
                        .with("audit.failed")
        );
    }
}
```

**Tại sao phải tạo queue và binding cho từng nhóm?** Subscriber Analytics nhận những event `orders.#`, trong khi Notification chỉ chọn created. Nếu Analytics xử lý chậm, backlog dồn vào `commerce.analytics.q` chứ không làm message đã được đưa vào Notification queue biến mất. Tuy nhiên cả hai vẫn sử dụng chung broker và nguồn lực chung, nên backlog quá lớn có thể gây memory/disk alarm và ảnh hưởng toàn cluster.

**Lưu ý:** để có ví dụ chạy ngay, DLX được đặt bằng x-arguments trong code. Với production, RabbitMQ khuyến nghị dùng **policy** cho DLX/TTL và giữ quyền sở hữu topology rõ ràng; hard-coded x-arguments khó thay đổi trên queue đã tồn tại mà không gặp lỗi khai báo không tương đương.

### Khi một event cần hai chức năng cùng quan tâm cùng domain

Nếu thêm Fraud Detector cho `orders.paid.*`, hãy tạo queue mới `commerce.fraud.q` và binding cùng pattern `orders.paid.*`. Cả Fraud và Fulfillment cùng nhận event mà không cần sửa producer; chỉ cần triển khai topology của subscriber mới.

Tuy nhiên, nếu Fraud và Fulfillment dùng **cùng queue** `commerce.fulfillment.q` thì chúng không còn là hai subscriber độc lập: broker sẽ chia delivery giữa các consumer trong queue đó.

## 9. Producer chỉ biết event, không biết subscriber

Tạo file `CommerceEventPublisher.java`. Ví dụ gửi message dạng text để chạy được với converter mặc định, nhưng vẫn đặt `messageId` để các consumer có thể triển khai idempotency.

```java
package example.pubsub;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class CommerceEventPublisher {
    private final RabbitTemplate template;

    public CommerceEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public String publish(String eventRoutingKey, String payload) {
        String eventId = UUID.randomUUID().toString();

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        props.setContentEncoding("UTF-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setHeader("eventType", eventRoutingKey);

        Message event = new Message(
                payload.getBytes(StandardCharsets.UTF_8), props);

        template.send(
                CommerceEventTopology.EVENTS,
                eventRoutingKey,
                event,
                new CorrelationData(eventId));

        // Hàm send chỉ hoàn tất thao tác gửi của client;
        // xác nhận từ broker đến bất đồng bộ qua ConfirmCallback.
        return eventId;
    }
}
```

Sự kiện `orders.created.v1` thường có nhiều trường nghiệp vụ: `eventId`, `occurredAt`, `orderId`, `customerId`, `schemaVersion`. Để bảo toàn tương thích, production nên dùng envelope JSON/Avro/Protobuf được chuẩn hóa và quản lý schema evolution. Với ví dụ text, event ID được lưu ở message properties, payload là một chuỗi dễ quan sát.

**Sự kiện là sự thật đã xảy ra:** publisher nên phát event sau khi transaction nghiệp vụ được bảo đảm. Nếu phải cập nhật database và publish đồng thời, cân nhắc **transactional outbox**: ghi trạng thái và outbox trong cùng transaction DB, sau đó worker gửi RabbitMQ với publisher confirm. Nếu commit DB thành công mà publish bị mất, outbox cho phép gửi lại; các subscriber phải idempotent vì retry có thể tạo bản sao.

## 10. Consumer: một queue cho mỗi nhóm nghiệp vụ

Tạo `CommerceSubscribers.java`:

```java
package example.pubsub;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class CommerceSubscribers {
    private String body(Message message) {
        return new String(message.getBody(), StandardCharsets.UTF_8);
    }

    private void trace(String subscriber, Message message) {
        System.out.printf(
                "[%s] messageId=%s routingKey=%s payload=%s%n",
                subscriber,
                message.getMessageProperties().getMessageId(),
                message.getMessageProperties().getReceivedRoutingKey(),
                body(message));
    }

    @RabbitListener(
            id = "notifications-events",
            queues = CommerceEventTopology.NOTIFICATIONS)
    public void sendNotification(Message event) {
        trace("NOTIFICATIONS", event);
        if (body(event).startsWith("FAIL_NOTIFICATION:")) {
            throw new IllegalArgumentException("Invalid notification data");
        }
        // Production: idempotent send email/SMS, ghi kết quả gửi.
    }

    @RabbitListener(
            id = "analytics-events",
            queues = CommerceEventTopology.ANALYTICS)
    public void updateAnalytics(Message event) {
        trace("ANALYTICS", event);
        // Production: cập nhật projection, chống xử lý trùng eventId.
    }

    @RabbitListener(
            id = "fulfillment-events",
            queues = CommerceEventTopology.FULFILLMENT)
    public void scheduleFulfillment(Message event) {
        trace("FULFILLMENT", event);
        // Production: bảo vệ trạng thái kho vận bằng transaction/version.
    }

    @RabbitListener(
            id = "audit-events",
            queues = CommerceEventTopology.AUDIT)
    public void writeAudit(Message event) {
        trace("AUDIT", event);
        // Production: lưu audit record bền vững, có khóa chống trùng.
    }
}
```

**Hành vi ACK:** trong cấu hình `AcknowledgeMode.AUTO`, container ACK sau khi handler return bình thường. Khi Notification ném exception, do `default-requeue-rejected=false`, container reject/NACK với `requeue=false`; queue `commerce.notifications.q` có DLX nên message đi vào `commerce.notifications.dlq`. Cùng một sự kiện vẫn có thể được Analytics và Audit xử lý thành công; ACK ở các queue kia **không phụ thuộc ACK của Notification**.

**Nhưng lưu ý giới hạn:** ví dụ `FAIL_NOTIFICATION:...` là lỗi vĩnh viễn giả lập, nên đi DLQ ngay. Với lỗi tạm thời như timeout dịch vụ email, hãy gắn retry có giới hạn và backoff trước khi đưa vào DLQ. Đừng dùng requeue vô hạn vì poison message có thể khiến toàn bộ queue bị lặp nóng.

## 11. Publisher confirms và returns của RabbitTemplate

Khi một exchange nhận event, ta cần biết ít nhất liệu broker có nhận lần publish và có route tới **bất kỳ queue nào** hay không.

Trong profile lab, gắn callbacks và gửi event thử bằng `ApplicationRunner`:

```java
package example.pubsub;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("pubsub-lab")
public class PubSubLabSender implements ApplicationRunner {
    private final RabbitTemplate template;
    private final CommerceEventPublisher publisher;

    public PubSubLabSender(
            RabbitTemplate template, CommerceEventPublisher publisher) {
        this.template = template;
        this.publisher = publisher;
    }

    @Override
    public void run(ApplicationArguments args) {
        template.setConfirmCallback((correlation, ack, cause) -> {
            String id = correlation == null ? "(none)" : correlation.getId();
            System.out.printf(
                    "[CONFIRM] eventId=%s ack=%s cause=%s%n", id, ack, cause);
        });

        template.setReturnsCallback(returned -> {
            System.err.printf(
                    "[UNROUTABLE] exchange=%s key=%s code=%d reason=%s%n",
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getReplyCode(),
                    returned.getReplyText());
        });

        publisher.publish("orders.created.v1", "order=O-1001");
        publisher.publish(
                "orders.created.v1", "FAIL_NOTIFICATION:order=O-1002");
        publisher.publish("orders.paid.v1", "order=O-1001");
        publisher.publish("inventory.low.v1", "sku=SKU-7");
    }
}
```

Đây là cách gắn callback đơn giản cho **một RabbitTemplate** trong lab. Trong ứng dụng production, cấu hình callback tập trung và chỉ một thành phần chịu trách nhiệm cài callback trên template được dùng chung; tránh nhiều nơi gọi `setConfirmCallback` ghi đè nhau. Correlation ID riêng theo event giúp ánh xạ confirm về bản ghi outbox hoặc lần gửi.

### Confirm ACK không đồng nghĩa mọi subscriber đã xử lý xong

Ba mức thành công cần phân biệt:

| Mức | Cơ chế theo dõi | Có thể kết luận gì? |
|---|---|---|
| Lệnh publish phía Java trả về | `RabbitTemplate.send(...)` không ném exception | Client đã gửi/đặt lệnh publish theo cơ chế của client; **chưa đủ** để khẳng định broker đã xác nhận |
| Broker confirm ACK | Publisher confirm | Broker đã nhận trách nhiệm đối với publish theo semantics của các queue đích; **chưa** có nghĩa consumer xử lý xong |
| Consumer xử lý thành công | ACK từ consumer và metric nghiệp vụ | Một queue đã hoàn tất delivery; **không** kết luận mọi subscriber khác đã hoàn tất |

Một message **không route được tới queue nào** vẫn có thể nhận publisher confirm ACK vì exchange đã hoàn tất xử lý định tuyến. Khi `mandatory=true`, broker trả `basic.return` cho message không route được, trừ các cơ chế đặc biệt như alternate exchange có thể thay đổi kết quả. Return được gửi trước confirm liên quan theo semantics AMQP 0-9-1.

**Giới hạn quan trọng:** nếu event đã được route vào Analytics nhưng binding của Notification bị thiếu, publisher vẫn có thể nhận confirm ACK và **không có mandatory return** — vì vẫn có ít nhất một queue nhận. Kiểm tra topology/contract và giám sát từng subscriber là bắt buộc; mandatory không chứng minh **tất cả subscriber kỳ vọng** đã được kết nối.

Nếu nghiệp vụ cần biết từng bên đã hoàn tất, hãy thiết kế **trạng thái xử lý riêng cho từng subscriber**, callback event hoặc bảng progress theo event ID; không biến publisher confirms thành cơ chế ACK nghiệp vụ liên dịch vụ.

## 12. Kết quả mong đợi khi chạy lab

Chạy ứng dụng với `pubsub-lab` profile sau khi broker và topology đã sẵn sàng. `RabbitAdmin` của Spring AMQP sẽ khai báo `Declarables` khi connection được mở nếu tài khoản có đủ quyền và auto declaration được bật.

| Lần publish | Queues nhận | Số bản được route |
|---|---|---:|
| `orders.created.v1` — `order=O-1001` | Notifications, Analytics, Audit | 3 |
| `orders.created.v1` — `FAIL_NOTIFICATION:order=O-1002` | Notifications, Analytics, Audit | 3 |
| `orders.paid.v1` — `order=O-1001` | Analytics, Fulfillment, Audit | 3 |
| `inventory.low.v1` — `sku=SKU-7` | Audit | 1 |
| **Tổng** | | **10 delivery tới bốn queue** |

Trong nhóm Notifications, sự kiện lỗi có một bản tại `commerce.notifications.dlq` (sau khi xử lý thất bại). Bản của **chính event ID đó** ở Analytics và Audit vẫn được xử lý và ACK bình thường. Nếu subscriber đang tắt, bản ở queue durable của subscriber đó có thể nằm ở trạng thái Ready cho tới khi consumer trở lại, phụ thuộc các giới hạn TTL, length, loại queue và tính sẵn sàng broker.

Để kiểm tra:

```bash
docker exec rabbitmq-pubsub-lab \
  rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

docker exec rabbitmq-pubsub-lab \
  rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key
```

Mở Management tại `http://localhost:15672`, xem exchange `commerce.events` loại topic, bốn queue và bốn routing patterns. Để quan sát message còn trong queue, có thể dừng một listener tạm thời rồi publish; không suy ra sự kiện không được route chỉ vì queue Ready đã về 0 khi consumer xử lý rất nhanh.

## 13. Thêm subscriber mới mà không sửa producer

Giả sử dịch vụ Fraud mới cần nhận mọi thanh toán hoàn tất:

1. Tạo queue ổn định `commerce.fraud.q`.
2. Bind queue này vào `commerce.events` bằng pattern `orders.paid.*`.
3. Triển khai Fraud consumer để đọc **chỉ queue của nó**.
4. Cấu hình retry và DLQ riêng, schema handling, idempotency và monitoring.
5. Xác minh publish mới tới Fraud queue; thiết lập backfill cho **event cũ** nếu nghiệp vụ yêu cầu.

Chỉ cần thay topology và subscriber mới; producer vẫn phát `orders.paid.v1` như trước.

**Event quá khứ thì sao?** Queue mới không thể đọc lại những message đã từng đi qua exchange **trước khi binding của nó được tạo**. Muốn backfill, cần nguồn event lịch sử bên ngoài như outbox/event store, stream còn giữ dữ liệu hoặc hệ thống dữ liệu gốc. Đừng giả định một exchange durable tự lưu lịch sử.

### Khi bỏ subscriber

Unbind hoặc xóa queue một cách có chủ đích sau khi đã xử lý/backfill/backlog phù hợp. Đừng xóa queue có dữ liệu chỉ vì service tạm ngừng. Nên dùng provisioning pipeline và topology contract thay vì để nhiều ứng dụng cùng tranh quyền khai báo cùng một queue với arguments khác nhau.

## 14. Một subscriber lỗi: độ tin cậy là trách nhiệm theo queue

Giả sử Analytics bị mất kết nối database trong 20 phút:

- Sự kiện mới vẫn có thể được đưa vào `commerce.analytics.q` khi queue/broker còn nhận dữ liệu.
- Notification, Fulfillment và Audit có thể tiếp tục xử lý bản sao từ queue riêng.
- Queue Analytics sẽ có backlog Ready/Unacked tăng; nếu vượt memory/disk/queue limit, broker có thể kích hoạt backpressure hoặc reject publish, ảnh hưởng toàn hệ thống.
- Khi Analytics phục hồi, nó xử lý backlog. Nếu message hết TTL, bị drop bởi queue-length policy hoặc queue không có bảo đảm bền vững, không thể giả định backlog còn đầy đủ.

### Mỗi queue nên có chiến lược lỗi riêng

| Subscriber | Lỗi thường gặp | Hướng xử lý |
|---|---|---|
| Notification | API email/SMS timeout | Retry có backoff, DLQ sau giới hạn, idempotent send |
| Analytics | Database/Kafka sink tạm không sẵn sàng | Giới hạn concurrency/prefetch, retry trì hoãn, checkpoint nghiệp vụ |
| Fulfillment | Đơn hàng thiếu thông tin hoặc kho không hợp lệ | Phân biệt lỗi dữ liệu và lỗi phụ thuộc; DLQ + cảnh báo |
| Audit | Ghi kho lưu trữ thất bại | Ưu tiên lưu bền vững, cảnh báo sớm, replay an toàn |

Trong ví dụ, mỗi work queue có DLX và dead-letter routing key riêng; một message lỗi ở Notification **không tự làm** message tương ứng ở Analytics bị NACK. Điều này giúp tách lỗi nghiệp vụ, nhưng không phải cách ly tài nguyên vật lý tuyệt đối.

### Retry nóng và DLQ

Nếu consumer liên tục `basicNack(..., requeue=true)` đối với lỗi vĩnh viễn, cùng message có thể được giao lại gần như tức thì và chiếm tài nguyên. Với Spring AMQP, dùng retry có giới hạn và `default-requeue-rejected=false` cho lỗi đã cạn; để broker dead-letter, queue cần DLX + binding hợp lệ. Trong production, RabbitMQ khuyến nghị quản lý DLX bằng **policy** thay vì x-arguments hard-coded.

Nếu dùng quorum queue, delivery limit hoặc cấu hình dead-letter at-least-once có thể thay đổi chính sách xử lý thất bại; phải kiểm tra theo phiên bản broker và yêu cầu dữ liệu. Retry/DLQ **không thay thế** subscriber idempotent.

## 15. Idempotency và thứ tự xử lý giữa các nhóm

RabbitMQ có thể giao message lại khi consumer mất kết nối sau khi đã ghi database nhưng trước khi ACK, hoặc khi producer gửi lại vì confirm không rõ kết quả. Với pub/sub, **mỗi subscriber** có thể gặp duplicate vào những thời điểm khác nhau.

Một cách thiết kế:

```text
eventId: evt-abc-102

Notification DB:
  processed_events (subscriber="notification", event_id="evt-abc-102")

Analytics DB:
  processed_events (subscriber="analytics", event_id="evt-abc-102")

Audit DB:
  processed_events (subscriber="audit", event_id="evt-abc-102")

Trong transaction của từng subscriber:
  nếu (subscriber, eventId) chưa có:
      ghi side effect
      đánh dấu processed
  ngược lại:
      bỏ qua side effect trùng
  commit
  ACK delivery hiện tại
```

**Không dùng delivery tag làm idempotency key**: tag được đánh số theo channel và thay đổi sau reconnect. `messageId` hoặc `eventId` nghiệp vụ cần ổn định qua các lần retry.

### Thứ tự không đồng nhất giữa subscriber

Cùng hai event `orders.created.v1` rồi `orders.paid.v1` có thể được Analytics nhận/xử lý theo trình tự phù hợp một queue/consumer, nhưng Fulfillment không nhất thiết thấy event created vì binding của nó chỉ chọn paid. Notification cũng không nhận paid. **Không có một đồng hồ xử lý toàn cục** bảo đảm các subscriber cập nhật trạng thái cùng thời điểm.

Khi nhiều producer hoặc consumer chạy song song, thứ tự side effect còn chịu tác động concurrency/retry; muốn giữ thứ tự theo order ID cần thiết kế sequencing, version, partition/routing theo aggregate hoặc cơ chế xử lý tuần tự thích hợp. Không thể suy ra thứ tự toàn cục từ routing key của topic exchange.

## 16. Đảm bảo hợp đồng sự kiện và tương thích schema

Một event public là **hợp đồng tích hợp** giữa producer và nhiều consumer. Cần xác định:

- **Tên event và phiên bản**: `orders.created.v1`, `orders.created.v2`; không đổi ý nghĩa một key hiện hữu theo cách phá vỡ consumer cũ.
- **Event ID** duy nhất và ổn định để truy vết, dedup, outbox và replay.
- **Aggregate ID** như `orderId` để consumer cập nhật đúng đối tượng.
- **Timestamp** của sự kiện và timezone rõ ràng; không dùng thời điểm nhận làm thời gian nghiệp vụ duy nhất.
- **Payload schema**: trường bắt buộc, trường tùy chọn, kiểu dữ liệu, nội dung PII và chính sách tiến hóa schema.
- **Ownership**: service nào là nguồn sự thật, ai chịu trách nhiệm phát event và khi nào event được coi là hợp lệ.
- **Delivery policy**: timeout, retry, max attempts, DLQ, retention và SLA xử lý của từng subscriber.

Ví dụ envelope JSON cho thiết kế production:

```json
{
  "eventId": "evt-abc-102",
  "eventType": "orders.created.v1",
  "occurredAt": "2026-11-28T03:30:00Z",
  "aggregateId": "O-1001",
  "payload": {
    "orderId": "O-1001",
    "customerId": "C-82",
    "totalMinorUnits": 159900,
    "currency": "VND"
  }
}
```

Trong code demo, ta dùng body dạng text cho đơn giản; khi chuyển sang JSON thật, thiết lập message converter và validation phù hợp cho cả publisher/consumer. Không tùy tiện gửi toàn bộ thông tin khách hàng nhạy cảm vào event chỉ vì nhiều hệ thống muốn nghe; áp nguyên tắc dữ liệu tối thiểu và quyền truy cập queue theo vai trò.

## 17. Quan sát, giới hạn tải và sức chứa broker

**Một publish không có nghĩa chỉ tốn một bản lưu trữ.** Nếu một event được route tới 10 queue, broker phải quản lý các bản trong 10 queue. Khi message lớn hoặc subscriber offline lâu, chi phí disk/IO/replication có thể tăng mạnh.

Ví dụ 500 event/giây, mỗi event 4 KiB và trung bình khớp 5 queue:

```text
Đầu vào publisher: 500 event/s
Delivery vào queue: 500 × 5 = 2.500 bản/s
Dung lượng body vào queue (xấp xỉ): 2.500 × 4 KiB
  = 10.000 KiB/s ≈ 9,77 MiB/s
```

Con số mới chỉ là ước lượng payload logic, **chưa tính** metadata, replication, disk amplification, network, retention và chi phí consumer. Nếu mỗi queue là quorum queue có nhiều replica, nhu cầu tài nguyên thực tế còn lớn hơn.

| Metric | Cần theo dõi để phát hiện |
|---|---|
| Publish rate vào exchange | Tốc độ producer, traffic tăng bất thường |
| Queue `messages_ready` theo subscriber | Subscriber lag hoặc offline |
| Queue `messages_unacknowledged` | Consumer quá chậm, prefetch cao hoặc ACK bị kẹt |
| Consumer count theo queue | Không có consumer, thiếu instance hoặc deploy sai |
| Dead-letter rate / DLQ depth | Lỗi schema, retry cạn hoặc dependency hỏng |
| Publisher confirm NACK/latency | Broker hoặc queue không nhận publish tốt |
| Returns/unroutable | Sai exchange/binding hoặc topology chưa được khai báo |
| Memory/disk alarms, connection blocked | Backpressure toàn broker |
| End-to-end business latency | Event phát xong nhưng subscriber hoàn tất muộn |

**Thiết kế giới hạn tải:** điều chỉnh prefetch/concurrency riêng theo queue; đặt policy TTL/length hợp lý với tính chất dữ liệu; tăng số worker khi downstream chịu được, tránh tăng consumer đồng loạt gây quá tải database. Một subscriber rất chậm có thể gây áp lực lên broker nên phải có monitoring và chính sách ứng phó, dù queue logic là độc lập.

## 18. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
|---|---|---|
| Chỉ một trong hai service nhận event | Hai service consume **cùng một queue** | Tạo queue riêng cho từng nhóm rồi bind vào exchange |
| Producer publish thành công nhưng không subscriber nào thấy | Exchange không có binding, sai vhost/routing key | Kiểm tra exchange/binding; bật mandatory returns |
| Notification không nhận nhưng Analytics có | Pattern `orders.created.*` sai hoặc queue chưa bind | Xem binding của từng queue; mandatory không phát hiện thiếu một queue khi đã route tới queue khác |
| Fanout bỏ qua routing key | Đây là semantics bình thường | Dùng topic/direct nếu cần lọc |
| Topic `orders.*` không nhận `orders.created.v1` | `*` chỉ khớp đúng một đoạn | Dùng `orders.#` hoặc pattern cụ thể |
| Không thấy message khi subscriber mới triển khai | Queue/binding được tạo **sau** event | Dùng event store/backfill nếu cần lịch sử |
| Message chỉ được một worker xử lý | Các instance chung queue là competing consumers | Đây là đúng nếu cùng một nhóm nghiệp vụ |
| Error ở Notification khiến event vào DLQ của Notification | Queue có DLX, handler NACK không requeue | Kiểm tra các queue khác tiếp tục ACK bản của họ |
| DLQ rỗng dù reject | DLX/binding thiếu, policy/arguments sai | Xem queue arguments, DLX và routing key |
| Message lỗi lặp vô hạn | Requeue=true không giới hạn | Dùng retry có giới hạn, backoff và DLQ |
| Cùng event bị xử lý hai lần | Redelivery hoặc producer retry khi mất confirm | Dùng eventId/idempotency và outbox |
| Một subscriber xử lý nhanh hơn subscriber khác | Các queue/consumer hoạt động độc lập | Chấp nhận eventual consistency, giám sát progress |
| Gửi một event làm tăng mạnh disk/network | Event route tới quá nhiều durable/quorum queue | Đo fan-out factor, giảm payload, tối ưu số subscriber |
| Spring báo `PRECONDITION_FAILED` khi redeclare queue | Thuộc tính queue đã có khác code mới | Thống nhất topology; migration thay vì xóa queue có dữ liệu |
| `ACCESS_REFUSED` khi khai báo binding | User thiếu quyền cho topology | Provision bằng account riêng, cấp đúng configure/write/read |
| Application chạy nhưng `@RabbitListener` không nhận | Container chưa start, queue sai tên hoặc chưa tồn tại | Kiểm tra consumer count, logs, queue/vhost và RabbitAdmin |

## 19. Bài tập áp dụng

### Bài tập A — Từ work queue thành pub/sub

Một hệ thống hiện có queue `order.tasks` và hai consumer Email, Analytics cùng đọc queue. Vì sao không phải mọi event đều đến cả hai? Hãy thiết kế exchange `orders.events` với hai queue mới và binding để **mỗi nhóm nhận một bản**; mô tả điều gì xảy ra khi chạy ba instance Email.

### Bài tập B — Thêm rule topic

Thêm event `orders.refunded.v1`. Cho Risk service nhận mọi `orders.paid.*` và `orders.refunded.*` nhưng không nhận `orders.created.*`. Hãy đề xuất hai binding pattern và kiểm tra chúng trên bảng quyết định.

### Bài tập C — Subscriber mới cần dữ liệu lịch sử

Analytics đã chạy từ đầu tháng, Fraud được triển khai hôm nay nhưng cần tất cả event paid trong 30 ngày vừa qua. Tại sao chỉ thêm queue/binding vào RabbitMQ **không đủ**? Đề xuất một chiến lược backfill không tạo hiệu ứng lặp hoặc sai thứ tự nghiệp vụ.

### Bài tập D — Failure injection

Gửi `FAIL_NOTIFICATION:order=O-1002` qua `orders.created.v1`. Quan sát Notification vào DLQ nhưng Analytics/Audit thành công. Sau đó dừng Analytics, gửi thêm event và đo backlog; bật lại Analytics để kiểm tra redelivery, ACK và idempotency.

## 20. Câu hỏi tự kiểm tra

1. Producer gửi một lần đến topic exchange, ba queue khớp routing key. Có bao nhiêu bản vào queue và bao nhiêu consumer nhận được ngay?
2. Hai consumer cùng `@RabbitListener(queues="commerce.notifications.q")` có nhận mỗi event một bản không?
3. `fanout` khác `topic` ở quyết định dùng routing key thế nào?
4. Pattern `orders.*` có khớp `orders.created.v1` không? Tại sao?
5. Nếu publisher có confirm ACK nhưng Notification queue không có binding, có chắc client nhận mandatory return không?
6. Durable exchange, durable queue và persistent message có tự lưu các event phát **trước khi queue được tạo** không?
7. Khi Notification handler NACK event `OrderCreated`, Analytics có bị NACK theo không?
8. Vì sao cần idempotency key riêng cho mỗi subscriber hoặc identity cố định trong mỗi subscriber?
9. Khác biệt giữa publisher confirm, consumer acknowledgement và một ACK nghiệp vụ từ subscriber là gì?
10. Nếu 1.000 message/giây khớp 6 queue, tốc độ enqueue logic xấp xỉ bao nhiêu bản/giây?
11. Tại sao nhóm Fraud mới phải backfill từ nguồn lịch sử thay vì đọc lại exchange?
12. Khi nào pub/sub không phù hợp và nên dùng RPC hoặc command queue?

**Gợi ý đáp án:** (1) Ba bản vào ba queue; số consumer xử lý ngay phụ thuộc consumer online/prefetch, thường một consumer xử lý mỗi delivery của từng queue; (2) không, chúng cạnh tranh; (3) fanout bỏ qua key, topic so pattern; (4) không, có ba đoạn; (5) không, vì còn queue khác nhận; (6) không; (7) không, ACK theo queue độc lập; (8) chống xử lý lặp do redelivery/retry; (9) lần lượt xác nhận broker chấp nhận publish, consumer settle delivery, và nghiệp vụ hoàn tất; (10) khoảng 6.000 bản/giây; (11) exchange không lưu lịch sử; (12) khi cần một kết quả tức thời, chỉ định rõ handler hoặc trách nhiệm xử lý duy nhất.

## 21. Tóm tắt

- Pub/sub trong RabbitMQ thực hiện bằng **exchange + nhiều queue + binding**; mỗi queue tương ứng một **nhóm subscriber** có backlog và ACK riêng.
- Hai instance cùng đọc **một queue** là competing consumers; chúng không đồng thời nhận toàn bộ message như hai queue riêng.
- `fanout` broadcast tới mọi queue, `topic` lọc theo pattern `*`/`#`, `direct` lọc key chính xác và vẫn hỗ trợ nhiều queue cho cùng key.
- **Không có replay tự động** từ exchange cho những subscriber tạo queue sau khi event đã đi qua. Cần durable topology được provision trước hoặc nguồn lịch sử/backfill.
- Publisher confirms và mandatory returns kiểm tra publish/routing ở broker, **không** xác nhận mọi subscriber đã xử lý.
- Thiết kế mỗi subscriber với **retry, DLQ, idempotency, monitoring, giới hạn tải và schema contract** riêng.
- Sự kiện thể hiện điều đã xảy ra và cho phép mở rộng bên quan tâm mà không đổi producer; đừng lạm dụng pub/sub để giả làm RPC đồng bộ.

## Tài liệu tham khảo

- [RabbitMQ — Publish/Subscribe Tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-three-java): exchange fanout, binding và queue tạm thời.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): `direct`, `fanout`, `topic`, routing key, wildcard.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable/exclusive/auto-delete, consumer và lifecycle.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): unroutable messages, `mandatory`, alternate exchange và publish failures.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK ở consumer và publisher, semantics khi route vào nhiều queue.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): NACK/reject, DLX, TTL và policy.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declarables, `RabbitAdmin`, binding và lifecycle.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` và container.
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `RabbitTemplate` và `CorrelationData`.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): auto configuration AMQP 0-9-1 của Spring Boot 3.5.
