# Kiểm thử confirms, returns và thời gian chờ chưa xác định

Trong một hệ thống nhắn tin bất đồng bộ sử dụng **RabbitMQ**, producer gọi `RabbitTemplate.convertAndSend(...)` hoặc `Channel.basicPublish(...)` rồi chương trình không ném ngoại lệ. Điều đó **chưa chứng minh** broker đã nhận trách nhiệm lưu thông điệp, đã định tuyến vào queue mong đợi, hay consumer đã xử lý thành công. Một thông điệp có thể bị mất đường đi vì routing key sai, bị broker từ chối, hoặc đã được broker tiếp nhận nhưng **publisher không nhận được xác nhận** do kết nối đứt.

Vì vậy, kiểm thử độ tin cậy của publisher cần kiểm tra đồng thời ba tín hiệu:

- **Publisher confirms**: broker gửi `basic.ack` hoặc `basic.nack` cho lần publish.
- **Publisher returns**: broker gửi `basic.return` cho thông điệp `mandatory=true` không thể định tuyến tới queue nào.
- **Thời gian chờ chưa xác định (unknown outcome)**: hết hạn đợi confirm hoặc kết nối hỏng trước khi client biết kết quả, không thể suy luận chắc chắn thông điệp đã hay chưa tới broker.

Bài thuộc chương **Kiểm thử** của module RabbitMQ. Ta sẽ xây dựng ma trận test, viết kiểm thử tích hợp **Spring Boot + Spring AMQP + Testcontainers**, kiểm thử đơn vị cho tình huống timeout và xác định chiến lược retry/idempotency. Những kỹ thuật này phục vụ các luồng exchange, queue, binding, routing, publisher confirm, consumer ACK, retry, dead-letter, quorum queue và vận hành cluster.

## 1. Mục tiêu học tập

Sau khi học bài này, bạn có thể:

1. Phân biệt ACK của **publisher confirm** với ACK của **consumer** và ACK hoàn tất nghiệp vụ.
2. Giải thích vì sao một publish **unroutable** vẫn có thể nhận `basic.ack` từ broker.
3. Cấu hình Spring AMQP với `publisher-confirm-type: correlated`, `publisher-returns: true` và `template.mandatory: true`.
4. Phân loại bốn kết quả: **CONFIRMED_ROUTED**, **CONFIRMED_UNROUTABLE**, **NACK** và **UNKNOWN** mà không đánh đồng chúng.
5. Viết integration test xác nhận message thật được đưa vào queue; viết test `NO_ROUTE` với confirm vẫn ACK.
6. Kiểm thử định tính `TimeoutException` bằng future chưa hoàn tất, không phụ thuộc timing của máy CI.
7. Lập kế hoạch fault injection để mô phỏng mất confirm, mất connection, broker restart và nhận confirm trễ.
8. Thiết kế outbox, correlation ID, message ID và consumer idempotency để retry an toàn sau kết quả **UNKNOWN**.

## 2. Ba lớp xác nhận khác nhau

```mermaid
sequenceDiagram
    participant P as Spring Publisher
    participant X as RabbitMQ Exchange
    participant Q as RabbitMQ Queue
    participant C as Consumer
    P->>X: basic.publish(exchange, key, mandatory=true)
    X->>Q: Route tới queue phù hợp
    Q-->>X: Queue chấp nhận message
    X-->>P: basic.ack (publisher confirm)
    Q->>C: basic.deliver
    C->>C: Thực hiện business side effect
    C-->>Q: basic.ack (consumer acknowledgement)
```

Trong sơ đồ, hai gói tin cùng có tên `basic.ack` nhưng mang **ngữ nghĩa khác nhau** và xuất hiện trên các chiều giao tiếp khác nhau:

| Tín hiệu | Ai gửi? | Xác nhận điều gì? | Không xác nhận điều gì? |
|---|---|---|---|
| Publisher `basic.ack` | RabbitMQ → producer | Broker đã chấp nhận trách nhiệm đối với lần publish theo semantics của các queue được route | Consumer xử lý xong, đã gửi email hay đã commit database |
| Publisher `basic.nack` | RabbitMQ → producer | Broker không thể chấp nhận trách nhiệm cho publish đó | Có thể thay thế cho lỗi nghiệp vụ của consumer |
| `basic.return` | RabbitMQ → producer | Publish `mandatory` không có queue phù hợp trong điều kiện định tuyến thông thường | Broker nhất thiết phải NACK; nhiều trường hợp vẫn confirm ACK |
| Consumer `basic.ack` | Consumer → RabbitMQ | Delivery trên queue đã được consumer xác nhận | Producer nhận confirm hoặc toàn bộ các subscriber đã xử lý |

**Không nhầm sequence number.** Publisher confirms dùng publish sequence number trên channel của publisher. Consumer acknowledgements dùng delivery tag trên channel của consumer. Cả hai không phải `messageId` nghiệp vụ, và các số này không dùng làm khóa chống xử lý trùng.

### Publisher confirm ACK được gửi lúc nào?

Với message persistent được route tới durable queue, RabbitMQ xác nhận sau khi queue chấp nhận message theo bảo đảm lưu trữ của loại queue. Với quorum queue, xác nhận liên quan đến sự chấp nhận từ quorum replica. **Không có SLA cứng** rằng confirm sẽ luôn về trong một số mili giây cố định; disk flush, tải, network và failover đều có thể làm chậm.

Confirm có thể đến **không đúng thứ tự publish**. Test nhiều message phải ghép kết quả bằng correlation/publish sequence number, không dùng "confirm thứ nhất thuộc message thứ nhất" nếu callback không gắn định danh.

## 3. Ma trận kết quả bắt buộc phân biệt

Giả sử publisher publish tới exchange `it.publisher.events`, mong đợi queue `it.publisher.orders`, đã bật confirms/returns và `mandatory=true`.

| Broker confirm | Returned? | Cách phân loại | Ý nghĩa đối với bản publish |
|---|---|---|---|
| ACK | Không | **CONFIRMED_ROUTED** | Broker chấp nhận publish; không có return với routing hiện hành |
| ACK | Có, `NO_ROUTE` | **CONFIRMED_UNROUTABLE** | Broker đã xử lý publish, nhưng không đưa tới queue nào |
| NACK | Không hoặc có lỗi liên quan | **NACK** | Broker/framework báo lần publish không được chấp nhận |
| Chưa có confirm trước deadline | Chưa thể kết luận | **UNKNOWN** | Có thể broker đã nhận, confirm chưa tới; cũng có thể chưa nhận |
| Channel/connection hỏng trước khi có kết luận | Có thể không có thông tin đáng tin | **UNKNOWN** hoặc lỗi xác định theo bằng chứng | Không mặc định coi là message chưa từng tới broker |

**Tại sao `ACK + NO_ROUTE` không mâu thuẫn?** Publisher confirm ACK nói rằng **exchange đã xử lý publish**. Nếu message không route tới queue nào và `mandatory=true`, broker phát `basic.return` rồi mới confirm ACK. Vì vậy chỉ viết `assertThat(confirm.isAck()).isTrue()` là **thiếu test routing**.

**Giới hạn của mandatory:** returns chỉ cho biết **không route được tới queue nào**. Nếu event kỳ vọng vào ba queue nhưng chỉ một binding còn hoạt động, confirm vẫn có thể ACK và **không có return**. Muốn chứng minh đã tới **đúng từng queue**, phải kiểm tra topology và từng queue/consumer.

**Alternate exchange:** nếu primary exchange cấu hình alternate exchange có đường route phù hợp, thông điệp có thể được alternate exchange tiếp nhận mà không phát return. Đặt kỳ vọng test theo topology thực tế, không suy luận rằng sai routing key luôn tạo `NO_ROUTE`.

## 4. Ranh giới quan trọng: timeout là UNKNOWN

Tình huống nguy hiểm:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: Publish message M, messageId=evt-42
    B->>Q: Queue nhận M, ghi/replicate
    B--xP: Publisher confirm ACK bị mất trên mạng
    Note over P: Đợi 5 giây rồi TimeoutException
    Note over P: Kết luận đúng = UNKNOWN
    P->>B: Retry M, vẫn dùng messageId=evt-42
    B->>Q: Có thể tồn tại 2 bản của M
    Note over Q: Consumer phải idempotent
```

Nếu sau 5 giây client chưa nhận confirm, **không thể kết luận broker không nhận message**. `TimeoutException` chỉ chứng minh **ứng dụng không quan sát được kết quả trong deadline**, không chứng minh publish thất bại.

Ba tình huống có thể xảy ra:

1. Message chưa được gửi khỏi máy client.
2. Message đã tới broker nhưng broker chưa chấp nhận, đang chờ I/O hoặc replication.
3. Broker đã chấp nhận và phát ACK, nhưng ACK bị mất hoặc chậm tới client.

Vì client không biết mình đang ở trường hợp nào, hành động an toàn là **ghi nhận UNKNOWN**, không đánh dấu thành công cũng không xóa bản ghi outbox. Retry phải dùng **message ID và idempotency key ổn định** để consumer có thể bỏ qua side effect trùng.

**Một timeout ngắn không khiến broker gửi NACK.** Đừng viết `catch (TimeoutException e) { markFailedAndDrop(); }` hoặc `assertFalse(received)` chỉ dựa trên timeout.

## 5. Test pyramid cho reliability publisher

Ta không nên dùng toàn bộ integration test làm nơi kiểm thử mọi trường hợp lỗi. Nên chia:

| Tầng | Mục đích | Trường hợp kiểm thử |
|---|---|---|
| **Unit test** | Chính sách phân loại và retry/outbox | ACK, NACK, return, future pending → UNKNOWN, late confirm, stable event ID |
| **Integration test (broker thật)** | Kiểm chứng AMQP semantics, topology, confirms/returns | Message vào queue thật; ACK + NO_ROUTE; routing theo binding; missing exchange |
| **Fault injection / resilience test** | Quan sát hành vi với sự cố timing và mạng | Drop connection trước confirm, broker restart, partition, reconnect, retry |
| **End-to-end test** | Bảo đảm dữ liệu và side effect nghiệp vụ | Producer outbox → RabbitMQ → consumer dedup → DB commit |
| **Load/soak test** | Độ trễ confirm và sức chứa | Publish burst, confirm p95/p99, unconfirmed count, backpressure |

**Quy tắc:** integration test với RabbitMQ thật cho ngữ nghĩa broker; unit test với future có điều khiển cho timeout và state machine; fault injection chuyên dụng cho những trường hợp mạng mà thứ tự packet vốn không xác định. Không phụ thuộc `Thread.sleep(...)` rồi dự đoán broker chắc chắn đã/dở dang ACK.

## 6. Chuẩn bị Spring Boot và Testcontainers

Ví dụ Java sử dụng **Spring Boot 3.5**, **Java 17+**, Spring AMQP 3.2.x và **Testcontainers 1.21.x** được quản lý phù hợp với BOM của dự án. Với Spring Boot 4 hoặc Testcontainers 2.x, hãy đối chiếu tên dependency/package của phiên bản thực tế trước khi sao chép ví dụ.

### Maven dependencies

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Testcontainers 1.21.x (Spring Boot BOM quản lý version). -->
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Trong **Testcontainers 2.x**, module RabbitMQ đã chuyển sang artifact `org.testcontainers:testcontainers-rabbitmq` và package `org.testcontainers.rabbitmq.RabbitMQContainer`; ví dụ bên dưới cố ý chọn **1.21.x**, nơi class nằm ở `org.testcontainers.containers.RabbitMQContainer`.

### Cấu hình publisher confirmations

```yaml
# application-test.yml (hoặc truyền properties trực tiếp từ @SpringBootTest)
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    cache:
      channel:
        size: 25
```

Phân biệt từng dòng:

- `publisher-confirm-type: correlated` cho phép gắn `CorrelationData` với từng publish, lấy confirm qua `CompletableFuture`.
- `publisher-returns: true` bật xử lý message bị broker trả về.
- `template.mandatory: true` yêu cầu broker trả về publish không route được (khi không có alternate exchange hấp thụ message).
- `cache.channel.size` giúp giảm tình trạng tạo/đóng channel quá nhiều, đặc biệt khi cần chờ confirms.

**Không dùng `publisher-confirm-type: simple`** nếu test dựa vào `CorrelationData.getFuture()` như trong bài: loại đó phù hợp cơ chế wait confirms trên channel chuyên dụng hơn, không phải correlated confirms.

### Dùng exchange/queue riêng cho kiểm thử

Test sẽ tạo:

```text
direct exchange: it.publisher.events
  binding key: order.created
       |
       v
durable queue: it.publisher.orders

Publisher test:
  route key order.created     -> tới queue -> confirm ACK
  route key never.matches     -> NO_ROUTE + confirm ACK
  exchange không tồn tại      -> channel error, không phải NO_ROUTE
```

Không đặt `@RabbitListener` trên queue của test này. Consumer tự động sẽ lấy mất message trước khi test đọc trực tiếp, dẫn đến kết quả phụ thuộc race condition.

## 7. Tạo lớp phân loại kết quả publisher

Trước khi viết integration test, tạo một phần logic thuần túy để nhận kết quả. Đó là nơi **UNKNOWN** phải được phân biệt rõ với **NACK**.

Tạo `PublishDecision.java`:

```java
package example.testing;

import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.rabbit.connection.CorrelationData;

public final class PublishDecision {
    public enum Outcome {
        CONFIRMED_ROUTED,
        CONFIRMED_UNROUTABLE,
        NACK,
        UNKNOWN
    }

    private PublishDecision() {}

    public static Outcome await(
            CorrelationData correlation, Duration timeout) {
        try {
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(
                            timeout.toMillis(), TimeUnit.MILLISECONDS);

            if (!confirm.isAck()) {
                return Outcome.NACK;
            }

            // Khi publisher returns + mandatory được cấu hình đúng,
            // Spring AMQP điền return trước khi hoàn thành confirm future.
            return correlation.getReturned() == null
                    ? Outcome.CONFIRMED_ROUTED
                    : Outcome.CONFIRMED_UNROUTABLE;
        } catch (TimeoutException e) {
            return Outcome.UNKNOWN;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return Outcome.UNKNOWN;
        } catch (ExecutionException e) {
            // Cần lưu exception để điều tra; chưa có ACK đáng tin.
            return Outcome.UNKNOWN;
        }
    }
}
```

**Giới hạn phạm vi:** `CONFIRMED_ROUTED` ở đây có nghĩa "broker confirm ACK và không có basic.return" với **template/connection được cấu hình returns+mandatory**. Nó **không** chứng minh message vào một queue cụ thể, hoặc consumer đã commit nghiệp vụ. Nếu callback return bị cấu hình sai, xử lý quá chậm hoặc topology có alternate exchange, kết luận cần xem xét lại.

**Đừng âm thầm bỏ exception:** trong production, ngoài enum còn cần log nguyên nhân, request/correlation/message ID, exchange, routing key, timeout và attempt; không ghi secret hoặc toàn bộ payload nhạy cảm.

### Vì sao Spring đưa returned message vào CorrelationData?

Khi bật correlated confirms và returns, Spring AMQP gắn returned message vào `CorrelationData` trước khi hoàn thành confirm future, với điều kiện callback xử lý return kịp thời theo giới hạn framework (tài liệu nhắc ngưỡng khoảng **60 giây** cho callback). Không chạy tác vụ blocking dài trong `ReturnsCallback`; đó không phải nơi gọi API chậm hoặc chờ một confirm khác.

## 8. Kiểm thử đơn vị: timeout chắc chắn cho ra UNKNOWN

Mạng thật không cung cấp một thời điểm "mất ACK đúng sau broker commit" có thể tái tạo tuyệt đối trong mọi lần chạy CI. Thay vào đó, kiểm thử **quy tắc phân loại** bằng cách tạo một `CorrelationData` có future chưa hoàn tất.

Tạo `PublishDecisionTest.java`:

```java
package example.testing;

import static example.testing.PublishDecision.Outcome.*;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.connection.CorrelationData;

class PublishDecisionTest {
    @Test
    void noConfirmBeforeDeadlineIsUnknownNotNack() {
        CorrelationData correlation = new CorrelationData("evt-timeout-01");

        // Không complete future: mô phỏng việc chưa quan sát được confirm.
        assertThat(PublishDecision.await(
                correlation, Duration.ofMillis(20)))
                .isEqualTo(UNKNOWN);
    }

    @Test
    void observedAckWithoutReturnIsConfirmedRouted() {
        CorrelationData correlation = new CorrelationData("evt-ack-01");
        correlation.getFuture().complete(
                new CorrelationData.Confirm(true, null));

        assertThat(PublishDecision.await(
                correlation, Duration.ofSeconds(1)))
                .isEqualTo(CONFIRMED_ROUTED);
    }

    @Test
    void observedNackIsDifferentFromUnknown() {
        CorrelationData correlation = new CorrelationData("evt-nack-01");
        correlation.getFuture().complete(
                new CorrelationData.Confirm(false, "simulated broker refusal"));

        assertThat(PublishDecision.await(
                correlation, Duration.ofSeconds(1)))
                .isEqualTo(NACK);
    }

    @Test
    void confirmMayArriveAfterTheOriginalDeadline() {
        CorrelationData correlation = new CorrelationData("evt-late-01");

        assertThat(PublishDecision.await(
                correlation, Duration.ofMillis(20)))
                .isEqualTo(UNKNOWN);

        // Chỉ mô phỏng late confirm của future, không phải broker thật.
        correlation.getFuture().complete(
                new CorrelationData.Confirm(true, null));

        assertThat(PublishDecision.await(
                correlation, Duration.ofSeconds(1)))
                .isEqualTo(CONFIRMED_ROUTED);
    }
}
```

**Test này chứng minh điều gì?** Chính sách phân loại không nhầm `TimeoutException` với NACK và có thể tiếp nhận kết quả đến muộn. Nó **không chứng minh** một RabbitMQ thật có thể bị cắt kết nối sau commit; việc đó cần fault injection riêng.

Trong một outbox dispatcher chạy thực tế, nếu đã đánh dấu bản ghi `UNKNOWN` thì callback ACK đến muộn cần cập nhật state **có điều kiện**: không chuyển ngược một bản ghi đã được replay/xử lý theo đường khác một cách mù quáng.

## 9. Integration test: RabbitMQ thật với Testcontainers

Sau khi kiểm tra logic thuần, cần xác minh **protocol thật**. Testcontainers khởi chạy RabbitMQ trong Docker riêng cho suite; test không phụ thuộc queue ở môi trường developer và không để message của bài test lẫn vào dữ liệu production.

Ví dụ dưới đây sử dụng **Testcontainers 1.21.x**. Tạo `PublisherConfirmReturnIT.java`:

```java
package example.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(
        classes = PublisherConfirmReturnIT.TestApp.class,
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = {
                "spring.rabbitmq.publisher-confirm-type=correlated",
                "spring.rabbitmq.publisher-returns=true",
                "spring.rabbitmq.template.mandatory=true"
        })
class PublisherConfirmReturnIT {
    static final String EXCHANGE = "it.publisher.events";
    static final String QUEUE = "it.publisher.orders";
    static final String GOOD_KEY = "order.created";

    // Chỉ dùng broker test. Testcontainers sẽ dừng container sau suite.
    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:4.1-management"))
                    .withAdminUser("it_publisher")
                    .withAdminPassword("it_password");

    @DynamicPropertySource
    static void rabbitmqProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add("spring.rabbitmq.username", RABBIT::getAdminUsername);
        registry.add("spring.rabbitmq.password", RABBIT::getAdminPassword);
        registry.add("spring.rabbitmq.virtual-host", () -> "/");
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApp {
        // Chỉ auto-configure RabbitTemplate/RabbitAdmin; không có listener
        // cạnh tranh lấy message đang được kiểm tra.
    }

    @Autowired
    RabbitTemplate template;

    @Autowired
    RabbitAdmin admin;

    @BeforeEach
    void declareCleanTopology() {
        DirectExchange exchange = new DirectExchange(
                EXCHANGE, true, false);
        Queue queue = new Queue(QUEUE, true);

        admin.declareExchange(exchange);
        admin.declareQueue(queue);
        admin.declareBinding(
                BindingBuilder.bind(queue).to(exchange).with(GOOD_KEY));

        // Chỉ được purge queue riêng của test trong container riêng.
        admin.purgeQueue(QUEUE, false);
    }

    private CorrelationData publish(String key, String payload) {
        String id = UUID.randomUUID().toString();
        MessageProperties properties = new MessageProperties();
        properties.setMessageId(id);
        properties.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        Message message = new Message(
                payload.getBytes(StandardCharsets.UTF_8), properties);

        CorrelationData correlation = new CorrelationData(id);
        template.send(EXCHANGE, key, message, correlation);
        return correlation;
    }

    @Test
    void routedMessageReceivesConfirmAndReallyEntersQueue()
            throws Exception {
        CorrelationData correlation =
                publish(GOOD_KEY, "order-created:1001");

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(15, TimeUnit.SECONDS);

        assertThat(confirm.isAck()).isTrue();
        assertThat(correlation.getReturned()).isNull();
        assertThat(PublishDecision.await(
                correlation, Duration.ofSeconds(1)))
                .isEqualTo(PublishDecision.Outcome.CONFIRMED_ROUTED);

        Message fromQueue = template.receive(QUEUE, 5_000);
        assertThat(fromQueue).isNotNull();
        assertThat(new String(
                fromQueue.getBody(), StandardCharsets.UTF_8))
                .isEqualTo("order-created:1001");
        assertThat(fromQueue.getMessageProperties().getMessageId())
                .isEqualTo(correlation.getId());
    }

    @Test
    void unroutableMandatoryPublishCanStillReceiveAck()
            throws Exception {
        CorrelationData correlation =
                publish("this.key.has.no.binding", "order-created:1002");

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(15, TimeUnit.SECONDS);

        // Đây là đặc điểm QUAN TRỌNG của confirms + returns.
        assertThat(confirm.isAck()).isTrue();
        assertThat(correlation.getReturned()).isNotNull();
        assertThat(correlation.getReturned().getReplyCode())
                .isEqualTo(312); // RabbitMQ NO_ROUTE
        assertThat(correlation.getReturned().getReplyText())
                .isEqualTo("NO_ROUTE");

        assertThat(PublishDecision.await(
                correlation, Duration.ofSeconds(1)))
                .isEqualTo(PublishDecision.Outcome.CONFIRMED_UNROUTABLE);

        assertThat(template.receive(QUEUE, 200)).isNull();
    }
}
```

**Giải thích thiết kế test:**

1. Mỗi lần chạy suite có broker RabbitMQ riêng; không thể vô tình purge queue nghiệp vụ.
2. `@DynamicPropertySource` truyền host và **cổng được Docker map động** cho Spring Boot; không hard-code port 5672 trên máy host.
3. `RabbitAdmin` khai báo đúng **direct exchange, queue và binding** trước mỗi test rồi purge backlog.
4. Không có `@RabbitListener` lấy message, nên `template.receive(...)` có thể xác minh payload thật đã được route.
5. Test `NO_ROUTE` **khẳng định cả hai điều**: publisher confirm ACK và publisher return tồn tại; đây là khác biệt so với chỉ test `ack=true`.
6. `15 giây` là deadline của **kiểm thử confirm** để test không treo vô hạn; timeout do CI quá tải sẽ làm integration test fail, nhưng **không chứng minh broker không nhận publish**.

**Chạy kiểm thử** (trong một project Maven có dependency đầy đủ, không phải một lệnh mà bài học này đã thực thi):

```bash
# Nếu Maven Surefire có cấu hình chạy các lớp *IT:
./mvnw test -Dtest=PublisherConfirmReturnIT,PublishDecisionTest

# Nếu dùng Failsafe convention riêng:
./mvnw verify
```

Theo cấu hình Maven mặc định, những lớp `*IT` không nhất thiết được Surefire tự phát hiện; cần sử dụng `-Dtest=...` hoặc cấu hình Failsafe thích hợp. CI phải có Docker/Testcontainers và quyền kéo image; nếu đây là test bắt buộc cho reliability, **không nên im lặng skip khi Docker không có**.

## 10. Test "exchange không tồn tại" khác test NO_ROUTE

Một trường hợp dễ viết assertion sai là publish vào exchange không tồn tại:

```java
CorrelationData correlation = new CorrelationData("evt-bad-exchange");
template.convertAndSend(
        "exchange.does.not.exist",
        "order.created",
        "some-body",
        correlation);
```

RabbitMQ không thể định tuyến vì **exchange không tồn tại**, nhưng đây **không phải** trường hợp exchange tồn tại mà không có binding. Broker gửi lỗi channel (thường `404 NOT_FOUND`) và **đóng channel**. Không mong đợi `basic.return(NO_ROUTE)`; Spring có thể báo ngoại lệ hoặc một confirm NACK tổng hợp từ framework, tùy điểm lỗi và timing.

Vì thế một test tích hợp phù hợp sẽ:

- Đảm bảo **test broker và connection riêng** để channel bị đóng không ảnh hưởng bài khác.
- Theo dõi `ChannelListener`, broker log và nguyên nhân `ShutdownSignalException`.
- Khẳng định không có message trong queue đích, đồng thời có **bằng chứng channel error**.
- Không viết assertion bắt buộc `CorrelationData.getReturned().getReplyCode()==312` cho exchange không tồn tại.

Nếu cần test chính xác sự kiện shutdown, dùng listener/latch và kiểm tra reply code bên trong shutdown reason thay vì cố dự đoán liệu lời gọi `convertAndSend` sẽ ném exception ngay hay callback đến sau.

## 11. Thêm test xác minh route đúng khi có nhiều queue

Một broker confirm ACK + không return chỉ cho biết message có đường đi hợp lệ theo topology. Với pub/sub, điều này **không** bảo đảm mọi subscriber dự kiến đều có queue/binding.

Ví dụ:

```text
topic exchange: commerce.events
  routing key: orders.created.v1

Queue analytics.q        binding orders.#
Queue notification.q     binding orders.created.*
Queue audit.q            binding #

Nếu binding tới notification.q biến mất:
  - Analytics và Audit vẫn nhận message.
  - Publisher confirm vẫn có thể ACK.
  - Mandatory return KHÔNG xuất hiện.
  - Notification nhận 0 bản.
```

Test nâng cao cần **kiểm tra riêng từng queue**. Không chỉ assert confirm; kiểm tra binding bằng quản trị topology và/hoặc đọc một bản trên mỗi queue trong broker test. Với nhiều consumer đang chạy đồng thời, đo business processed events ở từng subscriber hoặc dùng queue kiểm thử riêng để tránh race.

**Không dùng "có bao nhiêu consumer" làm điều kiện mandatory.** RabbitMQ route vào **queue**, kể cả queue chưa có consumer trực tuyến.

## 12. Test publisher NACK: nên kiểm ở đâu?

Broker-generated publisher NACK là trường hợp bất thường, không dễ gây ra một cách **ổn định** chỉ bằng gửi một routing key sai. Sai routing key tạo **return + ACK** chứ không tạo NACK.

Để kiểm tra **ứng dụng xử lý NACK đúng**, dùng unit test tương tự `observedNackIsDifferentFromUnknown()` ở phần 8 bằng `new CorrelationData.Confirm(false, ...)`. Kết quả mong muốn:

- Không đánh dấu bản ghi outbox là confirmed.
- Ghi lý do NACK (nếu có), queue/exchange, correlation và attempt.
- Áp dụng retry có giới hạn/backoff và giữ cùng idempotency key.
- Phát alert nếu NACK nhiều hoặc liên tục; không tự suy luận rằng business side effect đã thất bại.

**Đừng cố làm broker lỗi storage/cluster để tạo NACK trong bài test đơn vị.** Đó là fault injection vận hành có chi phí cao và có thể làm test CI thất thường; dùng suite resilience riêng với cơ chế cô lập.

## 13. Fault injection: muốn kiểm thử UNKNOWN như thế nào?

Một kiểm thử UNKNOWN đầy đủ phải chứng minh **policy của ứng dụng vẫn an toàn dưới cả hai khả năng broker đã hoặc chưa nhận message**. Để gây sự cố, có thể dùng:

- **Toxiproxy / network proxy** để cắt đường truyền hoặc thêm latency giữa publisher và broker.
- **Restart/pause RabbitMQ** trên broker thử nghiệm trong khi có publish outstanding.
- **Chặn đường ACK về publisher** bằng fault proxy được cấu hình chính xác theo hướng traffic; không thể bảo đảm vị trí packet chỉ bằng việc sleep một thread.
- **Test double** cho adapter trả confirm để điều khiển future và tạo kết quả UNKNOWN có thể lặp lại.

Các trường hợp cần bao phủ:

| Thời điểm injection | Điều có thể xảy ra | Assertion đúng |
|---|---|---|
| Trước khi publish được ghi ra socket | Client có thể ném I/O error; broker chưa thấy message | Ghi bằng chứng từ adapter/network; không suy luận từ exception đơn thuần |
| Sau khi broker nhận nhưng trước confirm đến client | Producer timeout hoặc disconnect, broker có message | Trạng thái local UNKNOWN; retry cùng ID; consumer không áp side effect trùng |
| Trước broker chấp nhận publish | Publish chưa được broker xác nhận | Outbox còn pending/unknown, có thể retry sau recovery |
| Broker ACK, app nhận ACK sau deadline | Late confirm | Có thể reconcile từ UNKNOWN sang confirmed nếu chưa có quyết định mâu thuẫn |
| Broker restart với quorum queue | Recovery/failover, confirm có thể chậm hoặc mất | Giữ outbox, kiểm tra dữ liệu và dedup sau restart |
| Consumer đã commit DB nhưng ACK bị mất | Redelivery cùng message | Side effect chỉ thực hiện một lần nhờ idempotency |

**Kỳ vọng không nên áp đặt:** "Cắt network thì chắc chắn nhận `TimeoutException`" hoặc "restart broker thì chắc chắn publisher NACK". Tùy thời điểm, client có thể nhận exception, confirm ACK, confirm framework NACK hoặc timeout. Test phải kiểm tra **bất biến độ tin cậy**, không đoán một đường đi của packet.

### Pseudocode cho fault scenario ổn định

```text
given outbox row(eventId = evt-42, state = PENDING)
and a publisher adapter whose confirm future never completes

when relay publishes and deadline expires
then row state becomes UNKNOWN (hoặc giữ PENDING với unknown flag)
and row is NOT marked SENT
and business eventId is still evt-42

when relay safely retries with attemptId = evt-42:attempt-2
then business messageId remains evt-42
and consumer dedup key remains evt-42

when both original and retried publishes are delivered
then consumer commits business side effect only once
```

Pseudocode trên cần adapter, outbox DB và consumer thực tế để trở thành end-to-end test. Nó làm rõ tiêu chí đầu ra hơn cách kiểm thử chỉ bằng số lần gọi `RabbitTemplate.send()`.

## 14. Khi kết quả UNKNOWN: chiến lược retry không mất dữ liệu

Đừng gắn sự thật nghiệp vụ vào future trong bộ nhớ. Một publisher quan trọng nên lưu ý định phát message trong **outbox bền vững**:

```text
PENDING
   |
   +-- publish command/event
   v
IN_FLIGHT
   +-- broker ACK, không return --> CONFIRMED_ROUTED
   +-- broker ACK + return -----> UNROUTABLE (cần sửa routing)
   +-- broker NACK -------------> RETRYABLE_FAILURE / alert
   +-- timeout/disconnect ------> UNKNOWN

UNKNOWN
   +-- late confirm hợp lệ -----> CONFIRMED_ROUTED
   +-- còn bất định, đến hạn ---> retry với CÙNG event ID
                                      |
                                      v
                              Có thể duplicate delivery
                                      |
                                      v
                              Consumer dedup + idempotency
```

**Phân biệt hai ID:**

- `messageId / eventId`: định danh **nghiệp vụ ổn định** qua tất cả retry, để consumer dedup.
- `CorrelationData.id`: định danh **một attempt publish** đang chờ confirm; dùng giá trị riêng như `evt-42:attempt-1`, `evt-42:attempt-2` để ghép callback.

Không gán một `CorrelationData` duy nhất cho nhiều publish outstanding hoặc xóa bản ghi outbox khi chỉ thấy lời gọi `RabbitTemplate.send(...)` trả về.

### Pseudocode outbox relay có kiểm tra cả confirm và return

```java
public void dispatch(OutboxRow row) {
    int attempt = row.nextAttempt();
    String attemptId = row.eventId() + ":attempt-" + attempt;
    CorrelationData correlation = new CorrelationData(attemptId);

    Message message = buildPersistentMessage(
            row.payload(),
            row.eventId()); // MessageProperties.messageId = eventId ổn định.

    try {
        rabbitTemplate.send(
                row.exchange(),
                row.routingKey(),
                message,
                correlation);

        PublishDecision.Outcome outcome = PublishDecision.await(
                correlation, Duration.ofSeconds(10));

        switch (outcome) {
            case CONFIRMED_ROUTED -> outbox.markConfirmed(row.id(), attemptId);
            case CONFIRMED_UNROUTABLE ->
                    outbox.markRoutingFailure(row.id(), attemptId);
            case NACK -> outbox.scheduleRetry(row.id(), attemptId);
            case UNKNOWN -> outbox.markUnknown(row.id(), attemptId);
        }
    } catch (RuntimeException sendError) {
        // Chỉ có exception ở client không phải lúc nào cũng đủ bằng chứng
        // để kết luận broker chưa từng nhận publish.
        outbox.markUnknown(row.id(), attemptId);
        logAndAlert(sendError, row, attemptId);
    }
}
```

**Pseudocode có chủ đích:** `OutboxRow`, `outbox`, `buildPersistentMessage` và `logAndAlert` là các abstraction cần triển khai. Với production, đánh dấu trạng thái qua transaction DB có kiểm soát concurrency/lease, tránh relay khác đánh dấu `SENT` hoặc retry cùng lúc không có chủ đích.

### Vì sao một lần ACK vẫn không có nghĩa exactly-once?

Outbox relay có thể nhận confirm ACK rồi **crash trước khi đánh dấu SENT** trong database. Khi restart, nó publish lại cùng message. Consumer có thể nhận hai bản. Một cách chống trùng:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Trong cùng transaction nghiệp vụ của consumer, insert khóa `(consumer_name, event_id)` một lần và chỉ thực hiện side effect nếu insert mới; commit rồi mới ACK delivery. Một duplicate được giao lại có thể được ACK mà không chạy side effect lần hai. Với external API, dùng idempotency key tương ứng hoặc thiết kế outbox/đối soát riêng.

## 15. Không dùng thời gian chờ quá ngắn để "thử sức" broker

Nếu integration test chờ confirm 30 ms nhưng broker đang flush durable message theo batch, test có thể thất bại ngẫu nhiên dù hệ thống hoàn toàn bình thường. Với test tích hợp:

- Đặt deadline **đủ rộng**, ví dụ 10–15 giây trong ví dụ nhỏ; chọn theo SLA và CI environment thật.
- Đo độ trễ confirm ở tải thực: median, p95, p99, p99.9 và spikes khi failover/disk pressure.
- Nếu muốn kiểm tra quy tắc **timeout = UNKNOWN**, unit test future chưa complete với deadline ngắn, không ép broker thật "nhận đúng sau 20 ms".
- Tách timeout của **broker confirm** với timeout mở connection, socket timeout, reply timeout của RabbitMQ RPC và timeout business workflow.
- Không dùng `Thread.sleep(1000)` rồi assert queue size. Dùng publisher future, consumer latch/await và queue inspection theo điều kiện cần đạt.

### Chiến lược assertion bền vững với asynchronous events

| Cần khẳng định | Cách nên làm |
|---|---|
| Publish đã broker confirm | Await `CorrelationData.getFuture()` có deadline |
| Không route được | Kiểm tra `CorrelationData.getReturned()`/returns callback |
| Đúng queue nhận message | `RabbitTemplate.receive(queue, timeout)` trên queue test không consumer khác |
| Handler đã xử lý nghiệp vụ | Latch, DB state hoặc event sink được kiểm soát trong test |
| Outbox không mất message khi timeout | Kiểm tra row vẫn pending/UNKNOWN |
| Duplicate không tạo side effect lặp | Kiểm tra unique key/business state sau gửi lại |

Đừng assert chỉ bằng "không có lỗi ở log"; callback có thể đến bất đồng bộ **sau khi** phương thức test đã kết thúc.

## 16. Kiểm thử callback và vấn đề concurrency

Spring AMQP cho phép:

```java
rabbitTemplate.setConfirmCallback((correlation, ack, reason) -> {
    // Chạy bất đồng bộ khi có publisher confirm.
    System.out.printf(
            "attempt=%s ack=%s reason=%s%n",
            correlation == null ? "none" : correlation.getId(),
            ack, reason);
});

rabbitTemplate.setReturnsCallback(returned -> {
    System.err.printf(
            "returned exchange=%s key=%s code=%d reason=%s%n",
            returned.getExchange(),
            returned.getRoutingKey(),
            returned.getReplyCode(),
            returned.getReplyText());
});
```

Trên mỗi `RabbitTemplate` chỉ hỗ trợ **một ConfirmCallback và một ReturnsCallback**. Trong ứng dụng production, khai báo callback tập trung trong cấu hình, không để nhiều component gọi setter ghi đè nhau. Với test dùng `CorrelationData.getFuture()` và `getReturned()`, không bắt buộc phải đăng ký callback toàn cục để nhận kết quả cho từng attempt.

Callbacks được xử lý trên executor do connection factory/framework quản lý; **không thực hiện công việc chậm hoặc chờ block** trong callback. Việc block quá lâu có thể làm confirm/return khác bị chậm, ảnh hưởng kết luận test và throughput. Nếu cần lưu DB trạng thái outbox, chuyển thông tin sang executor/queue có giới hạn và có cơ chế xử lý lỗi, không dựa vào callback duy nhất là nơi giữ state bền vững.

### Confirm đến không đúng thứ tự

Khi publish hàng loạt:

```text
Publish A (eventId=A, attempt=A:1)
Publish B (eventId=B, attempt=B:1)
Publish C (eventId=C, attempt=C:1)

Confirm B, Confirm A, Confirm C (thứ tự có thể khác publish)

Đúng: cập nhật theo CorrelationData.id
Sai: lấy phần tử đầu tiên trong ArrayDeque pending để gắn confirm B
```

Khi test nhiều message, giữ map `attemptId -> CorrelationData` hoặc outbox attempt tương ứng, đợi tất cả future cần thiết và kiểm tra từng kết quả. Không assert thứ tự callback nếu hợp đồng nghiệp vụ không yêu cầu.

## 17. Kiểm thử nhiều loại queue và cluster

Lưu trữ và thời điểm confirm phụ thuộc queue:

| Bối cảnh | Điều cần test |
|---|---|
| Classic queue durable + persistent publish | Confirm sau queue chấp nhận theo semantics; restart, persistent message, routing |
| Quorum queue | Broker confirm sau điều kiện chấp nhận của quorum; failover, tải, recovery |
| Stream / super stream | Cơ chế publish/confirm của **stream protocol** khác AMQP 0-9-1; phải dùng công cụ/API đúng |
| Topic exchange tới nhiều queue | Confirm không đủ bảo đảm mọi nhóm mong muốn có queue/binding |
| TTL/queue length/DLX | Confirm thành công không có nghĩa message sẽ được giữ vô hạn; cần kiểm thử retention và dead-letter riêng |
| Cluster node down | Trạng thái confirm có thể chậm/mất; publisher retry với ID ổn định và consumer dedup |

RabbitMQ **Streams** qua Java Stream Client không dùng chính xác `RabbitTemplate` và `CorrelationData` của bài này; muốn kiểm thử stream publisher confirmation phải dùng API stream tương ứng. Đừng sao chép test AMQP 0-9-1 rồi tuyên bố đã kiểm thử stream offset/retention.

## 18. Bộ kịch bản kiểm thử đề xuất

| ID | Setup / trigger | Expected outcome | Test layer |
|---|---|---|---|
| P01 | Direct exchange + binding đúng | ACK, no return, queue nhận payload | Integration |
| P02 | Exchange tồn tại, routing key không khớp | **Return NO_ROUTE + confirm ACK** | Integration |
| P03 | Exchange không tồn tại | Channel error (404), không phải return NO_ROUTE | Integration/diagnostic |
| P04 | Confirm future chưa complete tới deadline | **UNKNOWN**, không biến thành NACK | Unit |
| P05 | Confirm future complete NACK | **NACK**, không đánh dấu confirmed | Unit |
| P06 | Confirm ACK đến sau deadline | UNKNOWN trước, late ACK sau, state transition an toàn | Unit/state-machine |
| P07 | Publish thành công nhưng relay crash trước mark SENT | Retry có thể duplicate; consumer side effect duy nhất | End-to-end |
| P08 | Mất kết nối sau khi broker nhận publish | UNKNOWN, retry cùng business ID | Fault injection |
| P09 | Nhiều queue, thiếu một binding | ACK, no return nhưng thiếu một subscriber | Integration |
| P10 | Multiple concurrent publishes | Ghép confirm theo attemptId, không theo thứ tự callback | Load/Integration |
| P11 | Quorum queue failover | Không mất outbox; eventual recovery và dedup | Resilience |
| P12 | Consumer commit DB rồi ACK bị mất | Broker redelivery, no duplicate business effect | End-to-end |
| P13 | Return callback xử lý chậm | Confirm có thể trì hoãn; metric phát hiện quá tải | Performance |
| P14 | DLX hoặc TTL làm message hết hạn sau khi publish | Publisher confirm vẫn phản ánh publish; retention/consumer là thử nghiệm riêng | Integration |

### Trọng tâm của code review

Nếu test suite chỉ kiểm tra P01, nó **chưa đủ** cho lời hứa reliable publisher. Ít nhất P01, P02, P04, P05 và P07 cần có trong kiểm thử chung của hệ thống quan trọng. Với nhiều subscriber, thêm P09 để tránh hiểu sai `mandatory returns`.

## 19. Những anti-pattern cần loại bỏ

| Anti-pattern | Vì sao sai | Thay thế |
|---|---|---|
| `send()` không throw nên `markSent()` ngay | Lệnh gửi async, có thể mất trước confirm | Chờ confirm + return rồi cập nhật |
| Chỉ assert `confirm.isAck()` | ACK vẫn xảy ra khi NO_ROUTE | Kiểm tra returned message |
| Timeout = FAILED, xóa message | Broker có thể đã nhận message | UNKNOWN + outbox + retry có idempotency |
| Timeout = SUCCESS | Có thể broker chưa nhận | Không mark confirmed khi chưa có bằng chứng |
| Dùng random messageId mới sau mỗi retry | Consumer không nhận ra duplicate business event | Giữ eventId ổn định, attemptId riêng |
| Test NO_ROUTE bằng exchange không tồn tại | Missing exchange tạo channel error, không phải basic.return | Dùng exchange **có tồn tại** nhưng routing key không khớp |
| Dựa vào publisher confirm để chứng minh consumer ACK | Hai cơ chế độc lập | Đo business state/consumer outcomes riêng |
| Bật `mandatory=false` rồi chờ return | Broker không bị yêu cầu trả message unroutable | Bật mandatory và publisher returns |
| Dùng một RabbitTemplate nhưng nhiều nơi ghi đè callback | Confirm/return handler bị mất | Cấu hình callback tập trung |
| Test bất đồng bộ bằng `Thread.sleep` cố định | Flaky trên CI và máy chậm | Future/latch/await condition |
| Purge queue dùng chung trong integration test | Có thể làm mất message của test khác/ứng dụng khác | Broker/queue riêng, tên ổn định và isolated |
| Chạy fault injection trên broker production | Nguy cơ mất kết nối và dữ liệu thật | Test environment riêng |
| Mọi exception khi gửi đều là broker NACK | Có lỗi I/O và trạng thái không rõ | Phân loại theo bằng chứng, UNKNOWN khi chưa kết luận |
| Mặc định FIFO cho confirms nhiều channel | Confirm bất đồng bộ có thể đảo thứ tự | CorrelationData theo attempt |
| Cho rằng queue durable lưu message vô hạn | TTL/length policy hoặc loại queue có thể xóa/di chuyển | Kiểm tra retention, DLQ và SLA |

## 20. Thực hành tổng hợp và bài tập

### Bài tập A — Confirm ACK nhưng queue không nhận

Tạo direct exchange `it.publisher.events` và queue chỉ bind bằng `order.created`. Publish bằng `order.unknown` với `mandatory=true`. Giải thích vì sao test phải assert **cả `confirm.isAck()==true` và `getReturned()!=null`**; sau đó kiểm tra queue trống.

### Bài tập B — Timeout có kết quả không xác định

Trong unit test, tạo `CorrelationData` future chưa complete, chờ 20 ms và trả `UNKNOWN`. Sau đó complete bằng ACK và kiểm tra state có thể cập nhật. Thiết kế cập nhật optimistic-lock để late confirm không ghi đè attempt mới.

### Bài tập C — Một trong ba subscriber bị mất binding

Tạo topic exchange `commerce.events` với Analytics, Notification và Audit queue. Xóa binding của Notification rồi publish sự kiện vẫn khớp hai queue còn lại. Kiểm tra publisher **không** nhận return nhưng Notification không có message; bổ sung assertion theo queue.

### Bài tập D — Duplicate do retry outbox

Ghi event `evt-42` trong outbox, giả lập broker confirm đã tới relay nhưng relay crash trước khi mark SENT. Cho relay gửi lại `evt-42`, xác nhận consumer chỉ ghi một bản ghi nghiệp vụ nhờ unique constraint.

### Bài tập E — Sự cố khi broker đang nhận message

Dùng proxy chuyên dụng cắt mạng khi publish đang outstanding, quan sát rằng exception/timeout có thể thay đổi theo thời điểm. Kết luận cần test là **outbox không mất message và consumer không áp side effect trùng**, không phải "luôn ném đúng một exception".

## 21. Câu hỏi tự kiểm tra

1. Publisher confirm `basic.ack` nói gì và không nói gì về consumer?
2. Khi `mandatory=true` và exchange tồn tại nhưng không có binding phù hợp, broker có thể vừa `basic.return` vừa `basic.ack` không?
3. Tại sao không thể test NO_ROUTE bằng cách publish tới exchange không tồn tại?
4. Nếu `CorrelationData.getFuture().get(5, SECONDS)` timeout, message đã chắc chắn bị mất chưa?
5. Điều gì có thể xảy ra nếu broker đã nhận message nhưng ACK confirm bị mất trên mạng?
6. `CorrelationData.getReturned()` có thể được đọc khi nào so với confirm future trong cấu hình chuẩn?
7. Vì sao Testcontainers integration test cần queue riêng và không đặt listener tự động cạnh tranh tiêu thụ?
8. Nếu hai queue nhận event nhưng một queue thứ ba không có binding, `mandatory` có phát return không?
9. `messageId` và `CorrelationData.id` nên giống hay khác nhau khi retry cùng event nhiều lần?
10. Vì sao `publisher-returns: true` chưa đủ nếu `template.mandatory=false`?
11. Lỗi client I/O trước khi có confirm nên được coi là NACK hay UNKNOWN trong mô hình bảo thủ?
12. Làm sao kiểm tra kết quả "consumer nghiệp vụ hoàn tất" thay vì chỉ publisher broker ACK?
13. Khi chạy 1.000 publish concurrent, vì sao không gắn confirm với message theo thứ tự arrival?
14. Outbox relay crash giữa broker ACK và cập nhật database sẽ tạo rủi ro gì?
15. Publisher confirm ACK của message persistent tới quorum queue mang tính bền vững nào, và có thay thế consumer idempotency không?

**Đáp án gợi ý:** (1) broker nhận trách nhiệm publish, không chứng minh consumer xử lý; (2) có, return trước confirm; (3) broker đóng channel 404 thay vì return NO_ROUTE; (4) chưa; (5) retry có thể tạo duplicate; (6) returned được gắn trước future complete khi callback hoạt động đúng; (7) tránh race và phá dữ liệu; (8) không nếu còn ít nhất một queue nhận; (9) eventId ổn định, attemptId riêng; (10) mandatory mới yêu cầu broker trả publish không route; (11) UNKNOWN nếu chưa có bằng chứng chắc chắn; (12) kiểm tra DB/handler ACK và kết quả nghiệp vụ; (13) confirm async và có thể đảo thứ tự; (14) publish lại nên cần dedup; (15) được quorum replica chấp nhận theo semantics, không thay idempotency.

## 22. Ghi nhớ

- **Publisher confirm ACK, publisher return và consumer ACK là ba cơ chế khác nhau.** Không có một boolean "sent successfully" đủ để mô tả mọi tình huống.
- **ACK + NO_ROUTE** là một trạng thái hợp lệ: broker đã xử lý publish nhưng không có queue đích. Với Spring AMQP, cần kiểm tra cả `CorrelationData.getFuture()` và `getReturned()`.
- **Timeout trước confirm là UNKNOWN, không tự động là thất bại.** Khi retry có thể tạo duplicate vì broker có thể đã nhận lần gửi trước.
- Test **broker thật** bằng Testcontainers cho routing, confirm và return; test **logic timeout** bằng future có thể điều khiển; dùng fault injection chuyên dụng cho mất mạng/failover.
- Không suy luận "không có return" đồng nghĩa **mọi** subscriber mong đợi đều nhận. Mandatory kiểm tra khả năng route tới **ít nhất một queue**.
- Muốn reliable publisher thực sự, dùng **outbox bền vững, correlated confirms, mandatory returns, retry có giới hạn và messageId nghiệp vụ ổn định**; consumer phải idempotent.

## Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): thời điểm confirm, broker ACK/NACK, mandatory return trước confirm và tính bất đồng bộ.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): retransmit khi không nhận confirm, nguy cơ duplicate và idempotent consumer.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): unroutable publish, mandatory và alternate exchange.
- [Spring AMQP — RabbitTemplate, Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): cấu hình publisher confirms/returns, `CorrelationData.getFuture()` và `getReturned()`.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, publisher confirms/returns và channel caching.
- [Spring AMQP — CorrelationData API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/CorrelationData.html): confirm future, correlation ID và returned message.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): RabbitMQ AMQP 0-9-1 và các thuộc tính publisher.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): kiểm thử với container, dynamic properties và service connections.
- [Testcontainers — RabbitMQ module](https://testcontainers.com/modules/rabbitmq/): khởi tạo RabbitMQ container cho integration test.
