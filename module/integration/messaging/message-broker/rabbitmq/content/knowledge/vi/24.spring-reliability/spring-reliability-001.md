# Bật correlated publisher confirms và theo dõi `CorrelationData`

## 1. Vấn đề cần giải quyết

Giả sử `Order Service` gửi sự kiện `OrderCreated` qua RabbitMQ để `Inventory Service` xử lý. Lời gọi `rabbitTemplate.convertAndSend(...)` kết thúc mà không ném exception **chưa đủ** để kết luận broker đã xác nhận thông điệp. Kết nối có thể bị đứt sau khi ứng dụng đưa dữ liệu xuống socket, broker có thể từ chối publish, hoặc message đến một exchange nhưng không khớp binding của queue nào.

**Publisher confirms** cho phép broker gửi phản hồi `ack` hoặc `nack` đối với những lần publish đã được bật cơ chế confirm. Với **correlated publisher confirms**, Spring AMQP liên kết kết quả xác nhận với từng lần publish thông qua đối tượng `CorrelationData`. Nhờ đó ứng dụng biết lần gửi nào được broker xác nhận, lần nào bị từ chối hoặc chưa nhận được kết quả.

Đây là bài mở đầu chương **Độ tin cậy trong Spring** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, nơi người học xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java hoặc Spring AMQP; đồng thời thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài này, bạn có thể:

1. Bật `publisher-confirm-type: correlated` trong Spring Boot và phân biệt nó với `publisher-returns`.
2. Gắn `CorrelationData` riêng cho từng lần `RabbitTemplate` publish, nhận kết quả qua `ConfirmCallback` hoặc `CorrelationData.getFuture()`.
3. Phân biệt **broker confirm ACK**, **returned message** và **consumer acknowledgement**.
4. Thiết kế luồng xử lý khi broker `nack`, không thể định tuyến, mất kết nối hoặc chưa nhận được confirm.
5. Chọn chiến lược retry, giới hạn số publish chờ xác nhận và kết hợp outbox/idempotency khi cần độ tin cậy cao.

## 2. Publisher confirm xác nhận điều gì?

Một lần gửi RabbitMQ có thể đi qua nhiều mốc:

```mermaid
sequenceDiagram
    participant P as Order Service / RabbitTemplate
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer

    P->>B: basic.publish(exchange, routingKey, body)
    alt Có binding phù hợp
        B->>Q: Định tuyến message
        B-->>P: Publisher confirm ACK
        Q->>C: Delivery
        C-->>B: Consumer ACK sau xử lý
    else Không có queue khớp, mandatory=true
        B-->>P: basic.return (unroutable)
        B-->>P: Publisher confirm ACK
    end
```

Sơ đồ thể hiện trình tự logic; thời điểm nhận callback ở ứng dụng còn phụ thuộc client và listener. Những xác nhận khác nhau mang các ý nghĩa khác nhau:

| Tín hiệu | Ai phát ra? | Ý nghĩa | Không chứng minh điều gì? |
| --- | --- | --- | --- |
| Publisher **confirm ACK** | RabbitMQ broker gửi cho publisher. | Broker đã xử lý publish ở mức cam kết publisher confirms theo loại exchange/queue và tình trạng định tuyến liên quan. | Consumer đã nhận, commit database hay hoàn thành xử lý. |
| Publisher **confirm NACK** | RabbitMQ broker gửi cho publisher. | Broker không thể xác nhận publish đó; nguyên nhân chi tiết có thể không đầy đủ. | Message chắc chắn chưa từng tác động đến nghiệp vụ nào. |
| **Return** (`basic.return`) | Broker gửi về publisher khi dùng `mandatory` và message không định tuyến được. | Publish đến exchange nhưng không có queue đích phù hợp trong điều kiện return áp dụng. | Kết quả confirm ACK/NACK của publish. |
| **Consumer ACK** (`basicAck`) | Consumer gửi về broker. | Consumer xác nhận delivery của mình theo chính sách xử lý. | Publisher đã nhận được xác nhận từ consumer hoặc hệ thống đạt exactly-once. |

**Điểm rất dễ nhầm:** `ACK=true` **không bảo đảm message đã đến một queue**. Khi exchange tồn tại nhưng routing key không khớp binding, broker vẫn có thể confirm ACK. Để phát hiện tình huống này, cấu hình thêm **publisher returns** và đặt `mandatory=true` cho publish. Khi không có `mandatory`, message không định tuyến được có thể bị broker loại bỏ mà publisher chỉ thấy confirm ACK.

Publisher confirms cũng không tự giải quyết tính bền vững của từng message: cần xem xét queue durable hoặc quorum, delivery mode persistent, trạng thái cluster và chính sách vận hành broker. Quorum queue và các loại queue khác có cam kết xác nhận liên quan đến cơ chế lưu trữ riêng; không nên suy luận rằng một publisher confirm tự bảo đảm kết quả nghiệp vụ cuối cùng.

## 3. Correlated confirms hoạt động như thế nào trong Spring?

Spring Rabbit cung cấp các thành phần chính:

| API | Chức năng |
| --- | --- |
| `CachingConnectionFactory` | Quản lý connection/channel và hỗ trợ kiểu publisher confirm được cấu hình. |
| `RabbitTemplate` | Gửi message qua Spring AMQP; có `ConfirmCallback`, `ReturnsCallback` và các overload nhận `CorrelationData`. |
| `CorrelationData` | Đối tượng gắn với **một lần publish**; chứa `id`, `CompletableFuture<Confirm>` và, trong phiên bản phù hợp, thông tin returned message. |
| `CorrelationData.Confirm` | Kết quả confirm, cho biết `isAck()` và `getReason()`. |
| `ReturnedMessage` | Thông tin message bị trả về, gồm reply code/text, exchange, routing key và bản AMQP message. |

Trong Spring Boot, cấu hình thường dùng:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

Tương đương về mặt ý tưởng, khi tự cấu hình Spring Rabbit, `CachingConnectionFactory` phải bật `ConfirmType.CORRELATED`; cấu hình `publisher-returns` và `mandatory` cần được xử lý tương ứng.

**Phân biệt các chế độ:**

- `NONE`: không bật publisher confirm cho cơ chế Spring này.
- `SIMPLE`: hỗ trợ xác nhận theo luồng dùng `waitForConfirms()`/`waitForConfirmsOrDie()` khi phù hợp với API Spring; không phải chế độ tương quan per-message dùng trong bài.
- `CORRELATED`: cho phép Spring liên kết confirm với `CorrelationData` của từng lần publish, thông qua callback hoặc future.

Đừng tạo `CorrelationData` chỉ để gắn một ID rồi quên xử lý kết quả: trường hợp đó chưa giúp ứng dụng phát hiện thông điệp không được broker xác nhận.

## 4. Cấu hình ứng dụng Spring Boot

Các ví dụ sử dụng Java 17+, Spring Boot 3.x và Spring AMQP 3.x, cùng RabbitMQ broker hỗ trợ AMQP 0-9-1. API hoặc đường dẫn cấu hình có thể thay đổi giữa các major version; nên đối chiếu phiên bản đang dùng khi áp dụng vào dự án thật.

### 4.1. Dependency

Trong dự án Maven đã dùng Spring Boot parent/BOM, thêm:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Hoặc Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
```

Starter bao gồm Spring Rabbit, `RabbitTemplate` và phụ thuộc RabbitMQ Java Client phù hợp qua dependency management của Spring Boot. Không tự gắn thêm phiên bản `amqp-client` không tương thích chỉ để bật correlated confirms.

### 4.2. `application.yml`

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
```

Các biến `RABBITMQ_USERNAME` và `RABBITMQ_PASSWORD` phải được cung cấp qua môi trường chạy hoặc secret manager. Port `5672` là listener AMQP thông thường; nếu dùng TLS, cần cấu hình TLS và listener phù hợp, thường là `5671`. Trong Docker/Kubernetes, `localhost` không tự động trỏ tới container chạy RabbitMQ.

`publisher-confirm-type: correlated` bật đường xử lý confirm có tương quan; `publisher-returns: true` bật nhận returned message ở connection factory của Spring. Để thực sự nhận return khi message không được định tuyến, publisher còn phải đặt **`mandatory=true`** trên `RabbitTemplate`. Cả ba điều kiện cần được kiểm tra thay vì chỉ bật một property rồi giả định đã có đủ độ tin cậy.

Nếu dùng `RabbitTemplate` do Boot tự tạo, có thể cấu hình `spring.rabbitmq.template.mandatory: true`. Ví dụ dưới đây **tự tạo một bean RabbitTemplate** để gắn callback nên gọi `template.setMandatory(true)` trực tiếp; điều này cũng làm rõ cấu hình khi custom template thay thế bean mặc định.

## 5. Ví dụ hoàn chỉnh: theo dõi confirm và returned message

Ta gửi sự kiện dạng chuỗi `order-created:<orderId>` vào direct exchange `orders.events.x` theo routing key `orders.created`. Một queue `orders.created.q` được binding với key này trong môi trường thực hành.

```mermaid
flowchart LR
    PUB[OrderPublisher<br/>RabbitTemplate] -->|routing key: orders.created| X{{Direct exchange<br/>orders.events.x}}
    X -->|binding: orders.created| Q[(Durable queue<br/>orders.created.q)]
    X -. unroutable + mandatory .-> RET[ReturnsCallback]
    X -. confirm ACK / NACK .-> CORR[CorrelationData future]
```

### 5.1. Khai báo topology cho môi trường local

Tạo `src/main/java/example/reliability/LocalOrdersTopology.java`:

```java
package example.reliability;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local") // Chỉ tự khai báo topology ví dụ ở môi trường local.
public class LocalOrdersTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    public DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding ordersBinding(
            @Qualifier("ordersQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(ROUTING_KEY);
    }
}
```

Trong ví dụ này, Spring tạo các bean mô tả topology khi profile `local` hoạt động. Nếu có `RabbitAdmin` tự khai báo và connection được mở, Spring Rabbit có thể khai báo exchange, queue và binding trên broker. Với staging/production, nên quản lý topology và quyền khai báo theo ownership của hệ thống, tránh tự tạo tài nguyên bởi một service không được ủy quyền.

### 5.2. Đăng ký một `RabbitTemplate` với callbacks

Tạo `src/main/java/example/reliability/RabbitPublisherConfiguration.java`:

```java
package example.reliability;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitPublisherConfiguration {

    @Bean
    public RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMandatory(true);

        template.setConfirmCallback((correlationData, ack, cause) -> {
            String attemptId = correlationData == null
                    ? "<unknown>" : correlationData.getId();

            if (ack) {
                System.out.println("Broker confirmed publish attempt=" + attemptId);
            } else {
                System.err.println("Broker NACK attempt=" + attemptId
                        + ", cause=" + cause);
            }
        });

        template.setReturnsCallback(returned -> {
            String eventId = returned.getMessage()
                    .getMessageProperties().getMessageId();
            System.err.println("Unroutable eventId=" + eventId
                    + ", replyCode=" + returned.getReplyCode()
                    + ", replyText=" + returned.getReplyText()
                    + ", exchange=" + returned.getExchange()
                    + ", routingKey=" + returned.getRoutingKey());
        });

        return template;
    }
}
```

Ở đây `ConnectionFactory` là interface của **Spring Rabbit** (`org.springframework.amqp.rabbit.connection.ConnectionFactory`), không phải `com.rabbitmq.client.ConnectionFactory`. Spring Boot auto-configure connection factory dựa trên `application.yml`; vì bài tự tạo bean `RabbitTemplate`, ứng dụng chịu trách nhiệm nối converter, retry policy, observation hoặc các tính năng template khác nếu cần. Ví dụ gửi `String`, phù hợp với converter mặc định của template vừa khởi tạo.

Mỗi `RabbitTemplate` có **một** `ConfirmCallback` và **một** `ReturnsCallback` chính được đăng ký theo cách này. Khi nhiều module muốn biết kết quả, nên xây một bộ điều phối trạng thái xuất bản chung hoặc sử dụng các future `CorrelationData`, tránh việc module sau ghi đè callback của module trước.

`ConfirmCallback` nhận `ack` và `cause` cho mỗi confirm được ghép với publish; nếu code gửi mà không cung cấp `CorrelationData`, tham số correlation có thể là `null`. `ReturnsCallback` có thông tin return và được gọi khi broker trả lại một message không định tuyến được trong điều kiện `mandatory=true` và returns được hỗ trợ.

### 5.3. Publisher gắn `CorrelationData` vào từng lần gửi

Tạo `src/main/java/example/reliability/OrderPublisher.java`:

```java
package example.reliability;

import java.util.UUID;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String publishCreated(String eventId, String orderId) {
        // ID này là duy nhất cho mỗi LẦN gửi; eventId là ID nghiệp vụ ổn định.
        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlationData = new CorrelationData(attemptId);

        correlationData.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                System.err.println("Confirm future failed, attempt=" + attemptId
                        + ", error=" + error);
                return;
            }

            if (confirm == null) {
                System.err.println("Confirm result is unavailable: " + attemptId);
                return;
            }

            if (!confirm.isAck()) {
                System.err.println("Publish NACK, attempt=" + attemptId
                        + ", reason=" + confirm.getReason());
                return;
            }

            // Với correlated confirms và returns được bật, returned message
            // (nếu có) được gắn vào correlation trước khi future hoàn thành.
            ReturnedMessage returned = correlationData.getReturned();

            if (returned != null) {
                System.err.println("Confirmed but unroutable, attempt="
                        + attemptId + ", routingKey=" + returned.getRoutingKey());
            } else {
                System.out.println("Broker ACK, no return observed, attempt="
                        + attemptId + ", eventId=" + eventId);
            }
        });

        try {
            rabbitTemplate.convertAndSend(
                    LocalOrdersTopology.EXCHANGE,
                    LocalOrdersTopology.ROUTING_KEY,
                    "order-created:" + orderId,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        message.getMessageProperties()
                                .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    correlationData
            );
        } catch (AmqpException error) {
            // Lỗi đồng bộ có thể xảy ra TRƯỚC khi có một confirm bất đồng bộ.
            System.err.println("Publish failed synchronously, attempt=" + attemptId);
            throw error;
        }

        // Trả về correlation ID để truy vết; không phải xác nhận thành công.
        return attemptId;
    }
}
```

**Vì sao cần phân biệt `eventId` với `attemptId`?** Một sự kiện nghiệp vụ có thể phải gửi nhiều lần khi kết nối không ổn định. Khi đó `eventId` giữ nguyên để consumer chống xử lý trùng, nhưng **mỗi lần publish mới** phải có `CorrelationData` và `attemptId` mới để theo dõi confirm độc lập. Không tái sử dụng một `CorrelationData` duy nhất cho nhiều lần publish.

`CorrelationData.getFuture()` giúp mỗi lần publish tự có callback hoàn thành riêng, không cần gom tất cả sự kiện vào một `ConfirmCallback` toàn cục. Trong ví dụ, callback template chỉ log; future kiểm tra cả ACK/NACK và `getReturned()`. **Production không nên thực hiện hai luồng retry độc lập** từ cả hai callback, vì sẽ gây gửi trùng không kiểm soát.

### 5.4. Entry point và cách chạy thử

Tạo `src/main/java/example/reliability/ReliabilityDemoApplication.java`:

```java
package example.reliability;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ReliabilityDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(ReliabilityDemoApplication.class, args);
    }
}
```

Đặt `SPRING_PROFILES_ACTIVE=local`, chuẩn bị vhost và tài khoản RabbitMQ phù hợp rồi chạy ứng dụng. Chủ động gọi `orderPublisher.publishCreated("evt-101", "order-101")` từ integration test, endpoint thử nghiệm hoặc một tác vụ local có kiểm soát. **Không gọi publish mẫu vô điều kiện khi service startup**: mỗi lần deploy/restart có thể tạo thêm một sự kiện giả.

Khi broker hoạt động và binding `orders.created` có hiệu lực, có thể thấy hai log bất đồng bộ, ví dụ:

```text
Broker confirmed publish attempt=cd6f... (giá trị thực là UUID)
Broker ACK, no return observed, attempt=cd6f..., eventId=evt-101
```

Thứ tự xuất hiện của hai log là chi tiết triển khai, không dùng log để suy ra chính xác thứ tự các bước tại broker. Lời gọi `publishCreated(...)` trả về `attemptId` thường **trước** khi xác nhận bất đồng bộ đến. Nếu cần API chờ kết quả, phải chờ future có timeout hợp lý và trả trạng thái theo quy tắc ứng dụng.

## 6. Bảng kết quả: kết hợp confirm với return

Một message có thể tạo ra hai tín hiệu khác nhau: confirm và return. Với `mandatory=true`, `publisher-returns=true`, correlated confirm được cấu hình đúng và exchange tồn tại:

| Tình huống | Confirm ACK? | Returned message? | Cách hiểu |
| --- | --- | --- | --- |
| Exchange tồn tại, binding phù hợp, broker xác nhận publish | Có | Không | Broker xác nhận xử lý publish; vẫn chưa biết consumer xử lý ra sao. |
| Exchange tồn tại, không có queue nào khớp routing key | Có thể có ACK (thường là ACK) | Có | Broker đã xử lý publish nhưng message không định tuyến được. |
| Broker NACK vì không thể xác nhận publish | Không, nhận NACK | Có thể không | Không đủ điều kiện xem lần publish là thành công. |
| Gửi đến exchange không tồn tại | Có thể phát sinh lỗi channel/exception; không giả định một kết quả confirm cố định | Không phải trường hợp return thông thường | Cần kiểm tra lỗi publish, channel và log broker. |
| Mất kết nối trước khi nhận confirm | Có thể không nhận kết quả xác định | Không chắc | Trạng thái publish **chưa biết**, có nguy cơ gửi trùng khi retry. |

Ví dụ kiểm tra message không định tuyến được: trong môi trường test, tạm đổi routing key sang `orders.unknown` mà không tạo binding phù hợp. Với direct exchange ở ví dụ, `RabbitTemplate` sẽ nhận `ReturnedMessage`; broker vẫn có thể confirm ACK. Trường hợp này cần xử lý như **không giao được đến queue đích**, dù `confirm.isAck()` là `true`.

Đối với correlated confirms trong Spring AMQP, `CorrelationData.getReturned()` cho phép đọc thông điệp trả về gắn với lần publish đó; thông thường return được xử lý trước khi future confirm tương ứng hoàn thành. Nếu returns chưa bật, `mandatory=false` hoặc producer không gửi kèm correlation, không nên dựa vào `getReturned()==null` để khẳng định chắc chắn đã định tuyến thành công.

## 7. Theo dõi trạng thái bất đồng bộ trong ứng dụng thật

Ví dụ trên chỉ dùng `System.out` cho mục đích học tập. Một hệ thống cần theo dõi publish nên lưu **trạng thái của sự kiện** và **trạng thái từng lần gửi** một cách rõ ràng.

```mermaid
stateDiagram-v2
    [*] --> Pending: Event cần publish
    Pending --> SentAwaitingConfirm: convertAndSend được gọi
    SentAwaitingConfirm --> BrokerConfirmed: ACK và không return
    SentAwaitingConfirm --> Unroutable: Có basic.return
    SentAwaitingConfirm --> Nacked: Broker NACK
    SentAwaitingConfirm --> Unknown: Timeout / mất kết nối
    Nacked --> RetryScheduled: Chính sách retry
    Unroutable --> NeedsRoutingFix: Kiểm tra exchange / binding
    Unknown --> RetryScheduled: Retry có idempotency
    RetryScheduled --> SentAwaitingConfirm: Lần gửi mới + CorrelationData mới
    BrokerConfirmed --> [*]
```

Trạng thái này chỉ mô tả **phía publisher**. Sau `BrokerConfirmed`, consumer vẫn có thể chưa nhận hoặc xử lý thất bại; nếu nghiệp vụ cần xác nhận xử lý cuối cùng, thiết kế một kênh phản hồi/sự kiện kết quả riêng.

### Mã correlation và mã sự kiện

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `eventId` | `evt-101` | Định danh logic của một sự kiện, giữ nguyên qua retry và giúp consumer idempotent. |
| `CorrelationData.id` | UUID mới cho mỗi attempt | Ghép một lần publish cụ thể với confirm/return. |
| `messageId` AMQP | `evt-101` | Đưa ID nghiệp vụ vào properties để truy vết phía consumer và callback return. |
| `routingKey` | `orders.created` | Định tuyến thông điệp tại broker. |
| `timestamp`/attempt count | Thời điểm/đếm trong DB hoặc log | Hỗ trợ backoff, cảnh báo và xử lý quá hạn. |

Để theo dõi sau khi process restart, trạng thái cần nằm trong kho bền vững; map `ConcurrentHashMap<String, CorrelationData>` trong RAM chỉ phù hợp theo dõi tạm thời và có thể mất khi process dừng. Cần dọn các entry đã hoàn tất, timeout hoặc bị hủy để tránh rò rỉ bộ nhớ.

### Có thể chờ future, nhưng không nên chặn mọi publisher

Đoạn minh họa sau **chờ xác nhận cho một lần publish** khi bài toán đòi hỏi kết quả đồng bộ:

```java
CorrelationData correlationData = new CorrelationData("attempt-123");
rabbitTemplate.convertAndSend("orders.events.x", "orders.created",
        "order-created:order-101", correlationData);

CorrelationData.Confirm result =
        correlationData.getFuture().get(15, java.util.concurrent.TimeUnit.SECONDS);

if (!result.isAck()) {
    throw new IllegalStateException("Broker NACK: " + result.getReason());
}
if (correlationData.getReturned() != null) {
    throw new IllegalStateException("Message was returned as unroutable");
}
```

Ví dụ giả định `RabbitTemplate` đã bật correlated confirms và mandatory/returns, như cấu hình ở phần trước. Cần xử lý `TimeoutException`, `ExecutionException`, `InterruptedException` (và khôi phục interrupt khi thích hợp). Khi chờ quá hạn, kết quả là **chưa rõ**, không phải một chứng cứ rằng broker chưa nhận message. Blocking từng lần gửi sẽ làm throughput giảm; với nhiều publisher nên ưu tiên callback/future bất đồng bộ, giám sát số message đang chờ confirm và giới hạn lượng công việc đồng thời.

## 8. Các lỗi thường gặp và cách xử lý

### 8.1. Bật confirm nhưng không truyền `CorrelationData`

Khi gọi `convertAndSend(exchange, key, payload)` không truyền `CorrelationData`, một `ConfirmCallback` vẫn có thể được gọi trong cấu hình phù hợp, nhưng ứng dụng thiếu đối tượng tương quan do mình cung cấp nên khó ghép confirm với sự kiện cụ thể. Với bài toán cần theo dõi **từng message**, dùng overload nhận `CorrelationData` và một ID duy nhất cho mỗi lần gửi.

### 8.2. Nhầm publisher ACK với message đã được consumer xử lý

Publisher ACK là xác nhận ở **broker**. Nếu consumer xử lý xong database rồi connection mất trước `basicAck`, message có thể được giao lại. Vì vậy các nghiệp vụ như thanh toán, cập nhật kho hay gửi email cần thiết kế idempotency theo `eventId`/khóa nghiệp vụ. Publisher confirms, consumer acknowledgements và idempotency là ba lớp bổ trợ nhau.

### 8.3. Không bật `mandatory` và returns

Nếu exchange tồn tại nhưng không có binding khớp, broker có thể xác nhận ACK cho publish rồi loại bỏ message. Khi việc định tuyến tới ít nhất một queue là bắt buộc, hãy kết hợp correlated confirms, returns và `mandatory=true`, sau đó kiểm tra cả `confirm` **lẫn** `CorrelationData.getReturned()` hoặc sự kiện `ReturnsCallback`.

### 8.4. Đăng ký callback nhiều lần trên cùng template

Một `RabbitTemplate` chỉ có một vị trí đăng ký chính cho mỗi loại callback. Hai module cùng gọi `setConfirmCallback(...)` có thể ghi đè logic của nhau. Tập trung xử lý trạng thái ở một component, kết hợp correlation future để mỗi request biết kết quả riêng. Không đăng ký callback mới trước từng lần publish.

### 8.5. Retry ngay sau một timeout không rõ kết quả

Trường hợp broker thực sự đã lưu message nhưng ACK bị mất trên đường trở lại publisher, việc retry sẽ gửi thêm một bản sao. Hãy giữ nguyên **logical `eventId`**, dùng `CorrelationData` mới cho attempt tiếp theo, và cho consumer xử lý idempotent. Với yêu cầu không mất sự kiện khi database transaction và publish xảy ra riêng biệt, dùng **transactional outbox** hoặc một cơ chế đảm bảo gửi lại bền vững phù hợp.

### 8.6. Tăng throughput bằng cách gửi không giới hạn

Nếu phát hàng trăm nghìn publish trong khi confirms đến chậm, số future/in-flight message và bộ nhớ quản lý correlation có thể tăng cao. Giới hạn số publish đang chờ (ví dụ semaphore/bounded queue), đặt ngưỡng cảnh báo thời gian chờ, đo tỷ lệ ACK/NACK/returned và dùng backpressure. Giá trị giới hạn phải dựa trên thử tải và năng lực broker, không lấy một con số cố định cho mọi hệ thống.

## 9. Quy trình kiểm thử trong môi trường cô lập

| Ca kiểm thử | Thao tác | Kỳ vọng quan sát |
| --- | --- | --- |
| **T1 — Route đúng** | Gửi `orders.created` khi exchange và binding tồn tại. | Correlation future hoàn tất ACK, không có return; queue nhận message. |
| **T2 — Không route được** | Gửi `orders.unknown` đến exchange tồn tại nhưng không có binding. | Có `ReturnedMessage` khi mandatory/returns được bật; broker thường vẫn ACK. |
| **T3 — Exchange không tồn tại** | Gửi tới tên exchange sai trong vhost test. | Quan sát lỗi broker/channel/exception; không suy ra mặc định có `basic.return`. |
| **T4 — Broker chưa sẵn sàng** | Chạy publisher khi broker tạm dừng. | Lỗi kết nối hoặc thao tác publish; cần xử lý lỗi đồng bộ và khả năng retry khởi tạo kết nối. |
| **T5 — Mất kết nối khi chờ confirm** | Dùng test fault injection/ngắt kết nối ở vhost/broker test. | Attempt có thể chưa biết kết quả; không khẳng định message thất bại chỉ vì timeout. |
| **T6 — Retry có cùng eventId** | Gửi lại một sự kiện thử với attempt ID mới. | Consumer nhận diện bản sao theo eventId; mỗi attempt có confirm riêng. |

Không thử cố ý phá kết nối hoặc xóa queue có dữ liệu trên broker dùng chung/production. Với T2, xem cả log `ReturnsCallback` và future của đúng `CorrelationData`; có thể thấy **return và confirm ACK cho cùng một lần publish**, điều này hoàn toàn hợp lệ.

Các metric/log hữu ích: `eventId`, `attemptId`, exchange/routing key, thời gian từ publish tới confirm, số in-flight, tỷ lệ confirm NACK, số returned message, timeout chưa rõ kết quả và số lần retry. Không ghi password, URI có secret hoặc payload nhạy cảm vào log.

## 10. Checklist thiết kế production

- Bật `publisher-confirm-type: correlated`; bật returns và `mandatory` nếu cần phát hiện unroutable message.
- Dùng một `CorrelationData` với ID riêng cho **mỗi attempt**; liên kết với `eventId` ổn định của nghiệp vụ.
- Không coi `convertAndSend()` trả về là đã được broker xác nhận.
- Không coi confirm ACK là consumer đã xử lý hoặc message chắc chắn được route khi chưa kiểm tra return.
- Bắt exception đồng bộ khi publish; ghi nhận confirm NACK, return và timeout theo ba hướng xử lý khác nhau.
- Nếu kết quả không rõ do mất kết nối/timeout, retry có backoff và idempotency; với yêu cầu cao, dùng outbox/bền vững trạng thái gửi.
- Giới hạn số lần publish đang chờ xác nhận; đo latency và metric broker.
- Đảm bảo topology, queue durability/quorum, routing, quyền user/vhost và TLS đúng với từng môi trường.
- Thiết kế consumer acknowledgement, retry và dead-letter độc lập với publisher confirms để tránh vòng lặp hoặc mất dữ liệu khi handler lỗi.

## 11. Câu hỏi tự đánh giá

1. Vì sao `RabbitTemplate.convertAndSend()` không ném exception vẫn chưa đủ để coi message đã được RabbitMQ xác nhận?
2. `ConfirmType.CORRELATED` khác `ConfirmType.SIMPLE` ở nhu cầu theo dõi từng lần publish như thế nào?
3. `CorrelationData.id` nên đại diện cho event nghiệp vụ hay một attempt cụ thể? Nếu retry, các ID nên thay đổi ra sao?
4. Tại sao `confirm.isAck() == true` vẫn có thể đi cùng một `ReturnedMessage`?
5. Nếu publisher bị timeout khi đang chờ confirm, có thể kết luận broker chưa nhận message không? Vì sao?
6. Tại sao cần cả publisher confirm, consumer ack và idempotency trong workflow cập nhật đơn hàng?
7. Khi gửi liên tục nhưng broker xác nhận chậm, cần kiểm soát đại lượng nào để tránh đầy bộ nhớ?
8. Nếu hai module độc lập cùng `setConfirmCallback` trên một `RabbitTemplate`, điều gì có thể xảy ra?

**Tiêu chí hoàn thành:** cấu hình được Spring Boot với **correlated publisher confirms**, gắn `CorrelationData` riêng cho từng lần publish, đọc được kết quả ACK/NACK qua `ConfirmCallback` hoặc future, phát hiện returned message khi không định tuyến được và mô tả rõ chiến lược xử lý lỗi đồng bộ, lỗi bất đồng bộ, timeout và gửi lại an toàn. Đây là nền tảng cho các cơ chế nhắn tin đáng tin cậy hơn với Spring AMQP và RabbitMQ.
