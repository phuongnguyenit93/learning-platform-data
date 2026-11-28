# Kết hợp kết quả confirms, returns và timeout trong luồng gửi

## Mục tiêu học tập

Khi xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ qua **Spring AMQP**, gọi `RabbitTemplate.convertAndSend(...)` hoặc `send(...)` mà không ném exception **chưa đủ để khẳng định sự kiện đã tới queue cần thiết**. Để quyết định một lần gửi có thành công hay cần xử lý tiếp, publisher phải kết hợp **publisher confirms**, **publisher returns** và **thời hạn chờ (timeout)**.

Bài thuộc chương **Độ tin cậy trong Spring**, tập trung vào giao thức RabbitMQ **AMQP 0-9-1**, `RabbitTemplate`, `CorrelationData` và cách dùng chúng trong luồng gửi có thể khôi phục sau sự cố. Học xong, bạn có thể:

1. Phân biệt `basic.ack` / `basic.nack` của **publisher confirms** với `basic.return` và với **consumer acknowledgements**.
2. Bật `publisher-confirm-type: correlated`, `publisher-returns: true` và `mandatory: true`.
3. Dùng `CorrelationData.getFuture()` cùng `getReturn()` để phân loại kết quả từng lần publish.
4. Xử lý đúng bốn kết quả: **confirmed và không bị return**, **confirmed nhưng bị return**, **nack**, **chưa xác định vì timeout/mất kết nối**.
5. Thiết kế retry/backoff, outbox và idempotency để không mất bản tin hoặc ghi lặp nghiệp vụ sau khi confirm bị thất lạc.
6. Kiểm chứng hành vi bằng kiểm thử routing key sai, exchange không tồn tại và sự cố kết nối trong môi trường lab.

> Các ví dụ dùng RabbitMQ AMQP 0-9-1 với `RabbitTemplate`. Trên Spring Boot 3.x và 4.0–4.1, dùng `spring-boot-starter-amqp`; từ Spring Boot 4.2, dùng `spring-boot-starter-rabbitmq` cho cùng giao thức. Bài không sử dụng producer native của RabbitMQ Streams.

## 1. Ba tín hiệu không thể thay thế cho nhau

Giả sử Order Service phát `OrderCreated` lên direct exchange `orders.events`, routing key `orders.created`, dự kiến message được định tuyến đến queue `billing.order-created.q`.

**Publisher confirm** là phản hồi từ RabbitMQ cho lần publish:

- **ACK (confirm)**: broker đã chấp nhận/xử lý việc publish theo ngữ nghĩa publisher confirms của loại queue đích.
- **NACK (confirm)**: broker không thể xác nhận xử lý publish theo ngữ nghĩa đó.
- **Chưa có confirm**: ứng dụng chưa biết kết quả; phải theo dõi tiếp hoặc xử lý trạng thái chưa chắc chắn.

**Publisher return** xảy ra khi ứng dụng gửi message với cờ `mandatory=true` nhưng exchange **không thể định tuyến message tới queue nào** và không có một tuyến khác giữ message. Broker gửi `basic.return` kèm mã và nội dung lỗi, ví dụ `312 NO_ROUTE`. Return cho biết **lỗi routing**, không đồng nghĩa broker gửi publisher NACK.

**Timeout** là một quyết định của ứng dụng sau khoảng chờ xác định, chẳng hạn `get(5, TimeUnit.SECONDS)` trên future. Timeout cho biết **chưa nhận được kết quả trong thời gian chờ**, không chứng minh broker không lưu message. Một confirm có thể đến sau thời hạn chờ, hoặc broker đã lưu nhưng kết nối đứt trước khi confirm tới producer.

```mermaid
flowchart TD
    A["Ứng dụng publish event"] --> B["RabbitMQ exchange"]
    B -->|"Có route"| C[("Queue đích")]
    B -->|"Không có route,<br/>mandatory=true"| D["basic.return / NO_ROUTE"]
    B --> E["basic.ack hoặc basic.nack<br/>publisher confirm"]
    D --> F["Ứng dụng ghi nhận routing thất bại"]
    E --> G["Ứng dụng cập nhật confirm"]
    G --> H{"Đã có đủ thông tin<br/>trước deadline?"}
    F --> H
    H -->|"Có"| I["Phân loại kết quả"]
    H -->|"Không"| J["UNKNOWN<br/>giữ event để đối soát"]
```

Một lần publish có thể tạo **basic.return rồi basic.ack**. ACK lúc này chỉ cho biết broker xử lý publish, **không chứng minh queue mong đợi đã nhận message**. Vì thế quyết định thành công phải xét cả kết quả return và confirm.

### Bảng phân loại cơ bản

| Confirm | Return | Quyết định ở publisher | Diễn giải |
| --- | --- | --- | --- |
| ACK | Không | **CONFIRMED_NO_RETURN** | Broker xác nhận publish và ứng dụng không thấy lỗi routing theo cơ chế đã cấu hình. **Không** có nghĩa consumer đã xử lý thành công. |
| ACK | Có, ví dụ `NO_ROUTE` | **UNROUTABLE** | Broker xử lý publish nhưng không định tuyến được như yêu cầu. Cần điều tra exchange, binding và routing key. |
| NACK | Có hoặc không | **NACKED** | Broker/framework báo kết quả không thành công; ghi nhận cả thông tin return nếu có. |
| Chưa có confirm khi hết hạn | Có hoặc không | **UNKNOWN_TIMEOUT** | Trạng thái lưu/confirm **chưa xác định**; không tự động xóa event nguồn. |
| `send(...)` ném lỗi kết nối/AMQP | Không chắc | **UNKNOWN_OR_FAILED** | Có lỗi ở đường gửi; cần xét nguyên nhân để biết chắc broker đã hay chưa nhận. Với lỗi mạng, bảo thủ giữ là UNKNOWN. |

**Giới hạn của “không có return”:** chỉ có ý nghĩa khi `publisher-returns` và `mandatory` đã bật đúng, callback/thiết lập liên kết return hoạt động và kết quả được thu thập đầy đủ. Nếu exchange có **alternate exchange**, message có thể được định tuyến vào một queue dự phòng; confirm ACK/no-return không chứng minh nó đã tới **queue nghiệp vụ cụ thể**. Muốn xác nhận nghiệp vụ cuối cùng, vẫn cần theo dõi consumer và dữ liệu đích.

## 2. Các điều kiện cần bật trong Spring Boot

Để sử dụng các API `RabbitTemplate` và `CorrelationData` trong bài này, ứng dụng phải có starter RabbitMQ **AMQP 0-9-1** phù hợp:

```xml
<!-- Spring Boot 3.x hoặc 4.0–4.1 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

```xml
<!-- Spring Boot 4.2+ -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Để Spring Boot parent/BOM chọn version Spring AMQP và RabbitMQ Java Client tương thích; tránh ép riêng một số phiên bản lấy từ tài liệu của nhánh khác.

### application.yml

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

| Property | Ý nghĩa | Nếu thiếu |
| --- | --- | --- |
| `spring.rabbitmq.publisher-confirm-type: correlated` | Cấu hình `CachingConnectionFactory` hỗ trợ **correlated publisher confirms**, liên kết ACK/NACK với từng `CorrelationData`. | Không thể giả định `CorrelationData.getFuture()` sẽ nhận kết quả confirm như mong đợi. |
| `spring.rabbitmq.publisher-returns: true` | Cho phép nhận message trả lại khi không route được. | Không thu thập return được theo cơ chế này. |
| `spring.rabbitmq.template.mandatory: true` | Yêu cầu broker return message unroutable khi phù hợp. | Khi `mandatory=false`, message không có queue đích có thể bị loại bỏ mà không có `basic.return`. |

Lưu ý `guest/guest` thường chỉ đăng nhập được qua loopback theo cấu hình RabbitMQ mặc định. Dùng tài khoản riêng, vhost, TLS và quyền phù hợp khi triển khai ngoài máy lab.

**Vì sao `correlated` thay vì `simple`?** `ConfirmType.SIMPLE` phù hợp một số thao tác chờ publisher confirm theo channel. Bài toán phải gắn xác nhận và return vào **từng event và từng lần gửi**, nên `CORRELATED` cùng `CorrelationData` rõ ràng hơn. Nếu chọn một cơ chế khác, phải điều chỉnh luồng code tương ứng.

## 3. CorrelationData: nối kết quả với từng lần gửi

Spring AMQP hỗ trợ `org.springframework.amqp.rabbit.connection.CorrelationData`. Mỗi lần gửi có thể cung cấp một `CorrelationData` để lưu:

- **ID tương quan** của lần publish dùng cho logging và kết nối kết quả.
- **`CompletableFuture<CorrelationData.Confirm>`** từ `getFuture()`; confirm có `isAck()` và `getReason()`.
- **`getReturn()`**: message được return nếu không định tuyến được và các thiết lập returns/mandatory phù hợp.

Ví dụ các bước liên quan:

```java
CorrelationData correlation = new CorrelationData("attempt-001");

rabbitTemplate.send(
    "orders.events",
    "orders.created",
    amqpMessage,
    correlation);

CorrelationData.Confirm confirm =
    correlation.getFuture().get(5, TimeUnit.SECONDS);

boolean confirmed = confirm.isAck();
var returned = correlation.getReturn();
```

**Quan hệ giữa business event ID và correlation ID:**

| Loại ID | Ví dụ | Vòng đời | Mục đích |
| --- | --- | --- | --- |
| `eventId` / idempotency key | `order-created-42` | **Giữ nguyên** nếu retry cùng một sự kiện logic | Consumer nhận diện sự kiện trùng, đối soát outbox/inbox |
| `attemptId` / `CorrelationData.id` | `order-created-42:7c96...` | **Khác nhau** cho từng lần publish | Gắn confirms/returns/timeout với đúng lần thử gửi |
| Publisher confirm sequence number | Số trong protocol trên channel publisher | Phạm vi channel/lần publish | Java/Spring dùng nội bộ để tương quan xác nhận |
| Consumer delivery tag | Ví dụ `deliveryTag=12` | Phạm vi **channel consumer** | Consumer ack/nack lần giao cụ thể; không dùng thay event ID |

Không dùng cùng một đối tượng `CorrelationData` cho nhiều lần gửi **đồng thời**. Tạo đối tượng mới cho mỗi attempt để các future/result không bị ghi đè hoặc khó xác định chủ sở hữu.

### Thứ tự giữa return và confirm

RabbitMQ gửi `basic.return` **trước** `basic.ack` hoặc `basic.nack` tương ứng cho một message không định tuyến được khi bật mandatory. Spring AMQP bảo đảm `CorrelationData.getReturn()` được điền **trước khi complete confirm future** trong điều kiện cơ chế returns được cấu hình đúng.

Tài liệu Spring AMQP còn nêu rằng thứ tự return callback rồi confirm callback được duy trì khi returns callback hoàn tất trong **60 giây**; nếu callback bị kẹt quá lâu, confirm có thể được phát sau mốc này. Vì vậy **returns callback phải ngắn, không block I/O**, và không nên dựa vào log của nhiều luồng để suy thứ tự giao thức.

Nếu gọi `correlation.getFuture().get(...)` hoàn thành bằng ACK, code có thể xem `correlation.getReturn()` ngay sau đó để phân loại quyết định. Đây là cách đơn giản để học và thử nghiệm. Với throughput cao, nên xử lý future bất đồng bộ, quản lý state in-flight và bảo đảm log/persistence không nằm trên luồng callback.

## 4. Ví dụ topology: một queue nhận routing key hợp lệ

Ví dụ dùng **direct exchange** `orders.events`, queue `billing.order-created.q`, binding `orders.created`. Các bean Spring AMQP có thể được `RabbitAdmin` khai báo lên broker nếu tài khoản có quyền và auto-declaration bật:

```java
package com.example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "billing.order-created.q";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding billingBinding(
            Queue billingQueue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

Sơ đồ kiểm tra trong lab:

```text
RabbitTemplate
  exchange   = orders.events
  routingKey = orders.created
                  |
                  v
         durable direct exchange
                  |
                  v
         billing.order-created.q

Thử key = orders.unknown
  -> không có binding tương ứng
  -> basic.return khi mandatory=true
  -> broker vẫn có thể trả confirm ACK
```

Một exchange và queue `durable` cùng message `persistent` là các điều kiện hỗ trợ độ bền, nhưng vẫn phải chờ publisher confirms và kiểm tra chính sách của queue/cluster. **Confirm ACK không chứng minh consumer đã hoàn thành nghiệp vụ.**

## 5. Code hoàn chỉnh: kết hợp confirms, returns và timeout

Ví dụ sau dùng **Java 17+** và Spring AMQP. Giả sử ứng dụng đã có `RabbitTemplate` được Spring Boot auto-configure từ `application.yml` ở mục 2, và topology ở mục 4.

Quy ước:

- `eventId` đại diện cho **một sự kiện logic**, lấy từ outbox hoặc nguồn dữ liệu bền vững.
- `attemptId` sinh mới cho **mỗi lần gửi**, dùng làm `CorrelationData.id`.
- `messageId` được đặt bằng `eventId` và giữ nguyên khi retry.
- `timeout=5 giây` chỉ để bài lab không chờ vô hạn; production phải chọn theo độ trễ thực tế và SLA.

```java
package com.example.orders;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CancellationException;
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
public class ReliableOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ReliableOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public enum PublishState {
        CONFIRMED_NO_RETURN,
        UNROUTABLE,
        NACKED,
        UNKNOWN
    }

    public record PublishResult(
            PublishState state,
            String eventId,
            String attemptId,
            String detail) {
    }

    public PublishResult publish(
            String eventId, String json, String routingKey) {

        // Business event ID không đổi qua các lần retry.
        // Attempt ID mới giúp đối soát từng lần publish.
        String attemptId = eventId + ":" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(attemptId);

        MessageProperties properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8),
                properties);

        try {
            rabbitTemplate.send(
                    MessagingTopology.EXCHANGE,
                    routingKey,
                    message,
                    correlation);

            // Chờ publisher confirm cho đúng attempt.
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            // NACK được ưu tiên phân loại; ghi nhận reason nếu có.
            if (!confirm.isAck()) {
                return new PublishResult(
                        PublishState.NACKED,
                        eventId,
                        attemptId,
                        String.valueOf(confirm.getReason()));
            }

            // Return được điền trước khi future complete nếu
            // confirms + returns + mandatory được cấu hình đúng.
            var returned = correlation.getReturn();
            if (returned != null) {
                return new PublishResult(
                        PublishState.UNROUTABLE,
                        eventId,
                        attemptId,
                        "replyCode=" + returned.getReplyCode()
                            + ", replyText=" + returned.getReplyText()
                            + ", exchange=" + returned.getExchange()
                            + ", key=" + returned.getRoutingKey());
            }

            return new PublishResult(
                    PublishState.CONFIRMED_NO_RETURN,
                    eventId,
                    attemptId,
                    "Broker ACK; không quan sát thấy basic.return");

        } catch (TimeoutException e) {
            return new PublishResult(
                    PublishState.UNKNOWN,
                    eventId,
                    attemptId,
                    "Hết 5 giây mà chưa nhận publisher confirm");

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return new PublishResult(
                    PublishState.UNKNOWN,
                    eventId,
                    attemptId,
                    "Luồng đợi bị interrupt trước khi có kết quả");

        } catch (ExecutionException | CancellationException e) {
            return new PublishResult(
                    PublishState.UNKNOWN,
                    eventId,
                    attemptId,
                    "Confirm future lỗi hoặc bị huỷ: " + e);

        } catch (AmqpException e) {
            return new PublishResult(
                    PublishState.UNKNOWN,
                    eventId,
                    attemptId,
                    "Gửi thất bại/chưa rõ đã tới broker: " + e);
        }
    }
}
```

### Cách gọi cho một event

```java
ReliableOrderPublisher.PublishResult result =
    reliableOrderPublisher.publish(
        "order-created-42",
        "{\"eventId\":\"order-created-42\",\"orderId\":\"DH-42\"}",
        MessagingTopology.ROUTING_KEY);

System.out.printf(
    "eventId=%s attemptId=%s state=%s detail=%s%n",
    result.eventId(),
    result.attemptId(),
    result.state(),
    result.detail());
```

Đây là **mẫu logic có chờ đồng bộ** để thấy rõ ba tín hiệu, không phải phương án thông lượng cao cho hàng nghìn message/giây. Với production, đặt các event vào outbox, gửi bất đồng bộ, giới hạn in-flight và cập nhật state theo confirm/return; nếu phải chờ `get(...)` tuần tự, throughput sẽ bị giới hạn bởi độ trễ xác nhận.

**Hai giới hạn quan trọng của ví dụ:**

1. `UNKNOWN` là **trạng thái cần đối soát**, không phải thất bại chắc chắn. Future có thể hoàn thành sau deadline; code gọi một lần này không quản lý callback trễ. Trong production, hệ thống theo dõi in-flight và quyết định retry qua một bộ điều phối có state bền vững.
2. `CONFIRMED_NO_RETURN` chỉ được xem là đủ cho tiêu chí **broker confirm + không thấy return trong tuyến đã kiểm thử**. Nếu yêu cầu “queue Billing chắc chắn có message”, phải kiểm tra topology/alternate exchange, queue type và những bảo đảm liên quan. Để bảo đảm Billing đã *xử lý* xong, cần consumer acknowledgements và dữ liệu nghiệp vụ phía Billing.

## 6. Callback bất đồng bộ: ConfirmCallback, ReturnsCallback và future

Trong một hệ thống thông lượng cao, không nên block mỗi luồng gửi chờ confirm. Spring AMQP cung cấp ba cơ chế để quan sát:

| API | Nhận tín hiệu | Dùng khi nào |
| --- | --- | --- |
| `RabbitTemplate.setConfirmCallback(...)` | `CorrelationData`, `ack` và `cause` | Muốn callback tập trung quan sát các confirms |
| `RabbitTemplate.setReturnsCallback(...)` | `ReturnedMessage` chứa body, replyCode, replyText, exchange và routingKey | Muốn ghi nhận routing failure tập trung |
| `CorrelationData.getFuture().whenComplete(...)` | Confirm tương ứng **một attempt** | Phù hợp pipeline bất đồng bộ và đối soát theo event |

Ví dụ callback để **ghi log/metric**:

```java
// Đăng ký một lần khi cấu hình RabbitTemplate.
rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    String attempt = correlation == null
            ? "unknown" : correlation.getId();
    System.out.printf(
            "CONFIRM attempt=%s ack=%s cause=%s%n",
            attempt, ack, cause);
});

rabbitTemplate.setReturnsCallback(returned -> {
    String eventId = returned.getMessage()
            .getMessageProperties().getMessageId();
    System.err.printf(
            "RETURN eventId=%s code=%d text=%s exchange=%s key=%s%n",
            eventId,
            returned.getReplyCode(),
            returned.getReplyText(),
            returned.getExchange(),
            returned.getRoutingKey());
});
```

Mỗi `RabbitTemplate` chỉ hỗ trợ **một** `ConfirmCallback` và **một** `ReturnsCallback` tại một thời điểm. Nếu nhiều thành phần muốn theo dõi cùng template, nên có một bộ điều phối tập trung hoặc dùng nhiều template có chủ đích. Đừng đăng ký lại callback mỗi lần publish, vì callback sau có thể thay thế callback trước.

Một cách theo dõi **riêng từng attempt**:

```java
CorrelationData correlation = new CorrelationData(attemptId);
rabbitTemplate.send(exchange, routingKey, message, correlation);

correlation.getFuture().whenComplete((confirm, failure) -> {
    if (failure != null) {
        // Future lỗi: chuyển sang xử lý trạng thái chưa xác định.
        return;
    }
    if (!confirm.isAck()) {
        // Ghi nhận NACK; giữ lại event để xử lý tiếp.
        return;
    }
    if (correlation.getReturn() != null) {
        // ACK + RETURN: không định tuyến được.
        return;
    }
    // ACK + không có RETURN: cập nhật trạng thái đã xác nhận.
});
```

Ví dụ này chỉ diễn tả **điểm nhận kết quả**, chưa triển khai persistence, timeout scheduler hay kiểm soát cạnh tranh. Callback nên chuyển sự kiện sang bộ điều phối có giới hạn và xử lý database riêng; không block callback bằng truy vấn chậm, retry đệ quy, hoặc thao tác RabbitMQ phức tạp.

**Không tạo hai nguồn quyết định:** nếu vừa dùng `ConfirmCallback` vừa dùng `CorrelationData.future`, hãy xác định **một** nơi duy nhất chịu trách nhiệm cập nhật outbox. Nếu cả hai cùng đánh dấu hoặc retry, một event có thể được phát lại hai lần do race condition. Callback còn lại chỉ làm logging/metrics.

### Đặc biệt lưu ý callback đến muộn sau timeout

Giả sử attempt A timeout ở giây thứ 5, bộ điều phối quyết định thử attempt B ở giây thứ 8, rồi ACK của A xuất hiện ở giây thứ 9. Nếu A và B đều ghi vào một trường status mà không xét attempt ID/version, callback A có thể ghi đè state mới của B.

Do đó mỗi attempt cần `attemptId`/`generation` và state machine rõ:

- Lưu `eventId` ổn định và `attemptId` mới khi gửi.
- Chỉ cập nhật trạng thái của **đúng attempt** trong callback.
- Dùng cập nhật có điều kiện theo version/attempt hoặc transaction để tránh callback trễ ghi đè.
- Không xóa event nguồn chỉ vì một dòng log ACK xuất hiện sau deadline; phải đánh giá state hiện tại của toàn bộ event.

## 7. Timeout: vì sao phải giữ trạng thái UNKNOWN?

Giả sử broker ghi nhận `OrderCreated(eventId=42)` thành công nhưng network đứt **sau lúc ghi, trước lúc confirm tới producer**:

```mermaid
sequenceDiagram
    autonumber
    participant P as Spring Publisher
    participant B as RabbitMQ Broker
    participant Q as Queue
    P->>B: basic.publish(eventId=42)
    B->>Q: Append/persist theo queue policy
    B--xP: basic.ack bị mất do mạng
    Note over P: Future chưa complete trước deadline
    P->>P: Timeout -> UNKNOWN, giữ outbox
    P->>B: Retry cùng eventId khi kết nối hồi phục
    B->>Q: Có thể tạo delivery mới
    Note over Q: Consumer cần idempotency
```

Ứng dụng **không có cách suy ra từ timeout rằng message chắc chắn chưa được lưu**. Nếu không retry, có nguy cơ mất event khi thực tế broker chưa nhận. Nếu retry, có thể xuất hiện thêm một bản sao khi broker đã nhận từ lần đầu.

Một thiết kế bền vững thường chọn:

1. Persist event trong **outbox** cùng transaction với thay đổi nghiệp vụ gốc.
2. Gửi bằng publisher confirms/returns và correlation per attempt.
3. **ACK + no return:** đánh dấu đã publish thành công theo tiêu chí định tuyến đã chọn.
4. **RETURN:** giữ event và chuyển sang xử lý lỗi routing/cấu hình, không retry vô hạn bằng cùng key sai.
5. **NACK:** đưa vào trạng thái chờ retry có giới hạn, backoff và cảnh báo.
6. **TIMEOUT/lỗi mạng:** giữ trạng thái `UNKNOWN`, quan sát kết nối/confirm muộn, retry cẩn trọng với **cùng event ID** và idempotent consumer.

### Timeout của publisher không phải TTL và không phải RPC reply timeout

| Khái niệm | Vai trò | Không đồng nghĩa |
| --- | --- | --- |
| `correlation.getFuture().get(5, SECONDS)` | Thời hạn **ứng dụng** chờ confirm | Không làm broker huỷ hoặc rút lại message đã publish |
| `RabbitTemplate.replyTimeout` | Chờ **RPC reply** khi dùng `sendAndReceive`/`convertSendAndReceive` | Không phải timeout của publisher confirms |
| `spring.rabbitmq.template.retry.*` | Retry **lời gọi gửi** theo Spring Retry khi đã cấu hình | Không tự chứng minh broker có/không nhận lần thử trước |
| Message TTL / queue TTL | Chính sách hết hạn bản tin ở broker | Không quyết định lúc publisher future timeout |

Nếu ứng dụng gọi `future.orTimeout(...)` để ép future complete exceptionally, cần hiểu nó **thay đổi trạng thái chính future đó**. Với bài toán cần xử lý confirm đến muộn, nên giữ timeout như một deadline của **bộ điều phối** và quản lý kết quả bất đồng bộ riêng, thay vì coi việc ép complete future là bằng chứng broker đã huỷ publish.

## 8. Outbox: gắn trạng thái kết quả với nghiệp vụ

Ví dụ một bảng lưu lịch sử phát hành:

| Cột | Ý nghĩa |
| --- | --- |
| `event_id` | ID sự kiện logic ổn định, khóa duy nhất |
| `payload`, `exchange`, `routing_key` | Thông tin nguồn để có thể phát lại đúng event |
| `status` | `READY`, `IN_FLIGHT`, `CONFIRMED`, `UNROUTABLE`, `NACKED`, `UNKNOWN` |
| `attempt_id`, `attempt_number` | Theo dõi lần gửi hiện tại và chống callback trễ ghi đè |
| `next_retry_at` | Deadline thử lại với backoff |
| `last_error` | Lỗi gần nhất phục vụ điều tra |
| `created_at`, `updated_at` | Quan sát độ trễ phát hành, backlog và incident |

### Quy tắc chuyển trạng thái

```mermaid
flowchart TD
    R["READY"] -->|"Gửi + tạo attemptId"| I["IN_FLIGHT"]
    I -->|"ACK, không RETURN"| C["CONFIRMED"]
    I -->|"ACK + RETURN"| U["UNROUTABLE"]
    I -->|"NACK"| N["NACKED"]
    I -->|"Timeout/connection lost"| X["UNKNOWN"]
    N -->|"Retry có giới hạn/backoff"| R
    X -->|"Đối soát, retry cẩn trọng"| R
    U -->|"Sửa routing/topology có kiểm soát"| R
```

**Outbox phải bền vững hơn bộ nhớ trong process.** Nếu chỉ dùng một `ConcurrentHashMap` chứa future, khi process crash, mọi trạng thái in-flight trong RAM bị mất. Nếu sự kiện gốc đã commit DB mà chưa persist outbox thì vẫn có lỗ hổng mất event.

Mô hình outbox mạnh thường ghi **business state + outbox event trong cùng DB transaction**, rồi một publisher worker quét record chưa hoàn tất. Sau `CONFIRMED`, record có thể được đánh dấu hoàn thành theo retention policy. Khi `UNKNOWN`, vẫn giữ record và dùng cùng `eventId` khi gửi lại. Consumer nên có **inbox/idempotency key** hoặc unique constraint cho event ID để tránh thực thi side effect lặp.

**Không dùng RabbitMQ messageId làm cơ chế dedup tự động của classic queue:** RabbitMQ không tự loại bản trùng dựa trên thuộc tính `messageId`. ID này giúp ứng dụng consumer tự triển khai idempotency. Những cơ chế publisher dedup đặc thù của **RabbitMQ Streams** là chủ đề khác.

### Retry theo loại lỗi, không theo mọi callback giống nhau

| Tình huống | Cần làm ngay | Cách retry |
| --- | --- | --- |
| `NO_ROUTE` vì key sai, thiếu binding | Cảnh báo nhóm sở hữu topology/routing | Sau khi sửa contract/topology; không lặp nóng với cùng key sai |
| Exchange không tồn tại | Điều tra `NOT_FOUND` và channel shutdown | Đợi tài nguyên được provision, kiểm tra quyền và reconnect |
| `NACK` do broker quá tải/sự cố | Ghi nhận reason, metric và trạng thái broker | Backoff có jitter, giới hạn số attempt và in-flight |
| Confirm timeout | Đánh dấu `UNKNOWN`; giữ event | Retry sau khi kiểm tra kết nối/độ trễ; giữ business ID |
| ACK + không return | Mark `CONFIRMED` | Không retry theo trạng thái publish, nhưng vẫn theo dõi nghiệp vụ phía consumer |
| Consumer xử lý thất bại | Publisher thường đã confirm trước đó | Tầng consumer quyết định ack/retry/DLQ riêng |

Publisher return không tự động đưa message vào **DLQ của consumer**, vì message chưa được định tuyến vào queue để trigger dead-lettering theo cơ chế queue. Hãy dùng outbox/quarantine riêng nếu muốn giữ các message không route được.

## 9. Các trường hợp dễ nhầm khi xem kết quả

### ACK + RETURN vẫn là lỗi theo mục tiêu định tuyến

```mermaid
sequenceDiagram
    autonumber
    participant P as RabbitTemplate
    participant E as Direct Exchange
    P->>E: publish mandatory=true, key=orders.unknown
    E-->>P: basic.return (NO_ROUTE)
    E-->>P: basic.ack (publisher confirm)
    Note over P: Future confirm: ACK; getReturn(): khác null
    Note over P: Quyết định: UNROUTABLE
```

Một sai lầm thường gặp:

```java
if (confirm.isAck()) {
    markEventAsPublished(eventId); // SAI nếu chưa kiểm tra return.
}
```

Đúng hơn: chỉ `markEventAsPublished` khi **ACK và không có return**, với điều kiện return đã được cấu hình và route được kiểm chứng phù hợp.

### Không có return không thay thế kiểm tra topology

Các trường hợp có thể làm mất ý nghĩa suy luận từ `return == null`:

- `mandatory=false` hoặc `publisher-returns=false`.
- Publish vào **alternate exchange** mà message được route đến queue dự phòng, không tới queue nghiệp vụ mong đợi.
- Ứng dụng không liên kết đúng `CorrelationData` hoặc chưa xử lý return callback đầy đủ.
- Một callback bị kẹt hoặc sự cố process khiến quan sát không hoàn chỉnh.

**Publisher confirm không xác nhận consumer đã xử lý xong.** Cần consumer ack, DLQ, inbox/idempotency, metric backlog và các kiểm tra nghiệp vụ độc lập.

### Publish đến exchange không tồn tại

Nếu exchange không có trên broker, đây là **lỗi giao thức/topology**, không phải `NO_ROUTE` từ một exchange hợp lệ. RabbitMQ có thể đóng channel với `NOT_FOUND`, và Java/Spring có thể ghi nhận lỗi qua exception/confirm NACK do framework báo. Không kỳ vọng `ReturnsCallback` luôn được gọi cho trường hợp này.

Tương tự, thiếu quyền publish có thể khiến channel/connection bị đóng. Cần ghi lại `ShutdownSignalException`, permission/vhost và các thay đổi cấu hình; không dùng một vòng retry nóng như thể đây chỉ là vấn đề mạng thoáng qua.

### ACK + persistent + durable chưa bảo đảm exactly-once nghiệp vụ

Publisher ACK hỗ trợ kết luận broker đã nhận trách nhiệm xử lý publish; **persistent message**, durable queue và chính sách loại queue/replication quyết định các chi tiết độ bền. Sau khi queue nhận message, consumer vẫn có thể nhận **redelivery** vì lỗi ack hoặc crash; HTTP/DB side effects cũng có thể lặp. Kết hợp **event ID cố định + transactional inbox/idempotent consumer** để kiểm soát duplicate.

## 10. Kiểm thử tích hợp và quan sát vận hành

### Bộ ca thử tối thiểu

| Ca thử | Cách tạo | Kỳ vọng |
| --- | --- | --- |
| **Hợp lệ** | Exchange/queue/binding có thật, key `orders.created` | Future ACK, `getReturn()==null`; queue có message nếu không bị consumer lấy ngay |
| **Không route** | Exchange có thật, key `orders.unknown`, `mandatory=true` | `getReturn()!=null` với `NO_ROUTE`, confirm thường ACK; quyết định `UNROUTABLE` |
| **Tắt mandatory** | Vẫn key `orders.unknown` nhưng `mandatory=false` | Thường không có return, có thể vẫn ACK; chứng minh cần bật đúng cấu hình |
| **Exchange không tồn tại** | Publish tới `orders.missing.exchange` ở broker lab | Không có queue/return thông thường; channel có thể đóng, future NACK hoặc exception |
| **Mất kết nối sau publish** | Dùng môi trường lab ngắt kết nối trong khoảng chờ confirm | Có thể timeout/UNKNOWN; không kết luận broker chưa nhận, kiểm tra retry cùng event ID |
| **NACK mô phỏng** | Fake/stub đối tượng xử lý kết quả hoặc tạo lỗi broker kiểm soát được | State `NACKED`; không mark `CONFIRMED` |
| **ACK đến sau timeout** | Giả lập future hoàn tất trễ với nhiều attempt | Callback trễ không được ghi đè state của attempt mới |
| **Consumer lỗi** | Publisher gửi hợp lệ, listener Billing lỗi sau nhận | Publisher vẫn có thể ACK; lỗi consumer được xử lý độc lập |

Đối với kiểm thử bằng mock/fake, nhớ phân biệt **logic phân loại kết quả của ứng dụng** và **hành vi thật của broker**. Logic state machine có thể unit test bằng future/returned message giả lập; kiểm thử về routing và thứ tự return/confirm cần broker RabbitMQ thật (ví dụ Testcontainers hoặc broker lab).

### Metric và logging hữu ích

- `publish_attempt_total` theo tên exchange, nhóm routing key và loại kết quả.
- `publisher_confirm_latency` từ lúc gửi đến confirm; đo p50/p95/p99 để chọn timeout hợp lý.
- `publisher_return_total` theo reply code/reply text đã được chuẩn hóa.
- `publisher_nack_total`, `publisher_unknown_timeout_total`, số attempt đang chờ confirm.
- `outbox_pending`, số record `UNKNOWN`, tuổi record lâu nhất và độ trễ retry.
- Số lần connection/channel shutdown, số lần recovery, queue depth và unroutable rates trên broker.

Ghi log có `eventId`, `attemptId`, exchange, routing key, confirm ACK/NACK, return code và deadline; tránh đưa payload chứa dữ liệu nhạy cảm vào log. Không dùng `eventId`/`attemptId` làm **label của metric** vì cardinality có thể rất lớn.

## 11. Checklist triển khai

- [ ] Dùng starter Spring Boot cho đúng giao thức AMQP 0-9-1 và phiên bản Boot.
- [ ] Bật `publisher-confirm-type: correlated`, `publisher-returns: true`, `template.mandatory: true` và kiểm chứng cấu hình có hiệu lực.
- [ ] Gắn `CorrelationData` riêng cho từng attempt; giữ event ID ổn định trên mọi lần retry của cùng sự kiện.
- [ ] Phân loại **ACK + RETURN** thành routing failure; không chỉ nhìn `confirm.isAck()`.
- [ ] Đánh giá **ACK + no RETURN** trong phạm vi routing/alternate exchange/queue policy đã biết.
- [ ] Xem confirm timeout là **UNKNOWN**, không coi là “broker chắc chắn không nhận”.
- [ ] Lưu event/payload/routing key trong outbox bền vững, có state của từng attempt và backoff.
- [ ] Không để callback đến muộn ghi đè trạng thái mới; có kiểm soát version và giới hạn in-flight.
- [ ] Không retry vô hạn những lỗi cấu hình như `NO_ROUTE` và exchange không tồn tại.
- [ ] Callback ngắn, không block mạng/DB hoặc gửi lại lặp ngay trong callback.
- [ ] Consumer có idempotency key, ack/retry/DLQ phù hợp; không nhầm publisher confirm với xử lý hoàn tất.
- [ ] Kiểm thử broker lab các ca route đúng, no route, mandatory off, exchange missing, timeout và restart.

## Câu hỏi tự kiểm tra

1. Vì sao `RabbitTemplate.send(...)` trả về bình thường nhưng message vẫn có thể bị mất vì routing?
2. Một publish nhận `basic.return(NO_ROUTE)` và sau đó `basic.ack`. Nên đánh dấu `CONFIRMED` hay `UNROUTABLE`? Vì sao?
3. Cần cấu hình những property nào để `CorrelationData.getReturn()` và `getFuture()` có thể dùng đúng?
4. Sự khác nhau giữa `eventId` và `CorrelationData.id` là gì khi retry?
5. Khi `future.get(5, SECONDS)` timeout, điều gì có thể đã xảy ra trong broker?
6. Vì sao `spring.rabbitmq.template.reply-timeout` không giải quyết timeout của publisher confirm?
7. Publish vào exchange không tồn tại có nhất thiết gọi `ReturnsCallback` không?
8. Khi có alternate exchange, `ACK + no RETURN` có chứng minh queue nghiệp vụ chính đã nhận message không?
9. Làm thế nào callback confirm đến muộn không phá trạng thái của attempt mới?
10. Tại sao outbox cần bền vững và consumer vẫn cần idempotency dù bật cả publisher confirms, returns và mandatory?

## Tài liệu tham khảo

- [Spring AMQP — AmqpTemplate: Publishing is Asynchronous, Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Connection and Resource Management: Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring Boot — Common Application Properties: RabbitMQ publisher confirms, returns và mandatory](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Spring Boot — AMQP với RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Exchange and Routing Rules](https://www.rabbitmq.com/docs/exchanges)
