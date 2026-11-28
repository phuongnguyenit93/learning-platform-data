# Kiểm thử direct, topic, fanout và trường hợp không định tuyến được

> **Chương:** Kiểm thử  
> **Bối cảnh:** RabbitMQ, Spring AMQP, Java/Spring Boot. Bài tập trung vào **kiểm thử tích hợp định tuyến trên broker thật**, kết hợp kiểm tra publisher confirms và returns khi message không đến được queue.

## 1. Vì sao cần kiểm thử routing tại RabbitMQ?

Ứng dụng bán hàng publish sự kiện đến exchange, còn RabbitMQ quyết định queue nhận theo **exchange type**, **binding** và **routing key**. Một lỗi đánh máy nhỏ trong key có thể khiến service downstream không nhận được dữ liệu dù phía publisher không ném exception. Ngược lại, message đã vào queue vẫn có thể chưa được consumer xử lý.

Ví dụ hệ thống có ba luồng:

- `orders.created` cần được gửi đến queue chuyên xử lý đơn hàng mới.
- `orders.eu.created` cần được phân phối theo chủ đề khu vực bằng topic exchange.
- Sự kiện thay đổi cấu hình cần đến **mọi queue subscriber** được bind vào fanout exchange.

Bài này hướng dẫn kiểm thử các bất biến đó với RabbitMQ chạy trong Testcontainers; dùng `RabbitTemplate` để publish và nhận trực tiếp từ queue, không cần tạo consumer nghiệp vụ cho test routing.

**Sau bài học, bạn có thể:**

1. Thiết kế ma trận test dương/âm cho `direct`, `topic`, `fanout`.
2. Phân biệt **message đã được broker chấp nhận** với **message thực sự được route vào ít nhất một queue**.
3. Bật `mandatory`, publisher returns và correlated publisher confirms để kiểm thử `NO_ROUTE`.
4. Tạo topology tách biệt và viết integration test Java dùng JUnit 5, Spring Boot, Testcontainers, AssertJ.
5. Tránh flaky test do `Thread.sleep`, queue còn message cũ, nhiều consumer cạnh tranh và chia sẻ callback.
6. Mở rộng bộ test sang routing sai, topology thiếu, dead-letter và consumer acknowledgement.

## 2. Những quy tắc định tuyến phải kiểm chứng

RabbitMQ nhận `basic.publish(exchange, routingKey, body)`, rồi exchange route tới các queue khớp binding của chính exchange đó.

| Exchange type | Tiêu chí route | Ví dụ binding | Routing key | Kỳ vọng |
| --- | --- | --- | --- | --- |
| `direct` | Routing key **bằng chính xác** binding key | `orders.created` | `orders.created` | Khớp |
| `direct` | So sánh chính xác | `orders.created` | `orders.cancelled` | Không khớp |
| `topic` | `*` khớp **đúng một** từ phân cách bởi dấu chấm | `orders.*` | `orders.created` | Khớp |
| `topic` | `*` không khớp hai từ | `orders.*` | `orders.eu.created` | Không khớp |
| `topic` | `#` khớp **không hoặc nhiều** từ | `orders.#` | `orders.eu.created` | Khớp |
| `topic` | `#` khớp cả chuỗi không có phần đuôi | `orders.#` | `orders` | Khớp |
| `fanout` | Bỏ qua routing key | Binding queue vào exchange | `any.key` | Mọi queue đã bind đều nhận bản sao |

**Lưu ý về topic:** Dấu `.` chia routing key thành các từ. `orders.*` khác `orders.#`; topic wildcard nằm trong **binding key**, không phải regex. `orders.*` không khớp `orders.eu.created`.

**Lưu ý về fanout:** Mỗi queue được bind vào exchange nhận **một bản sao** của message cho mỗi publish phù hợp. Nếu có ba consumer cùng đọc **một queue**, đó là competing consumers, không đồng nghĩa fanout đến ba queue. Nếu hai binding cùng dẫn tới một queue, RabbitMQ tránh nhân đôi delivery tới cùng queue cho cùng lần publish.

```mermaid
flowchart LR
    P["Publisher"] --> D{{"Direct exchange"}}
    P --> T{{"Topic exchange"}}
    P --> F{{"Fanout exchange"}}
    D -->|"binding: orders.created"| DQ[("queue created")]
    T -->|"binding: orders.*"| T1[("queue single word")]
    T -->|"binding: orders.#"| T2[("queue any depth")]
    F --> F1[("subscriber A")]
    F --> F2[("subscriber B")]
```

## 3. Ma trận test nên có

Mỗi test cần **tên exchange, binding, key, queue và kết quả quan sát** rõ ràng. Tránh chỉ assert `convertAndSend` không ném lỗi.

| Test case | Gửi tới | Kỳ vọng ở queue | Kỳ vọng publisher |
| --- | --- | --- | --- |
| D1: direct đúng key | `direct` + `orders.created` | Queue created có 1 message, queue cancelled rỗng | Có thể confirm ACK |
| D2: direct khác key | `direct` + `orders.unknown` | Không queue nào nhận | Return `NO_ROUTE` nếu `mandatory=true` |
| T1: topic một từ | `topic` + `orders.created` | Cả queue `orders.*` và `orders.#` nhận | Publish thành công |
| T2: topic nhiều từ | `topic` + `orders.eu.created` | Queue `orders.#` nhận; queue `orders.*` không nhận | Publish thành công |
| F1: fanout | `fanout` + `irrelevant.key` | Hai subscriber queues đều có cùng payload | Publish thành công |
| R1: unroutable | Exchange tồn tại, không binding khớp | Không có message trong các queue | Publisher return, **confirm có thể vẫn ACK** |
| R2: exchange không tồn tại | Publish vào tên exchange chưa khai báo | Không thể định tuyến | Lỗi channel; **không phải** `NO_ROUTE` thông thường |

R1 và R2 phải được phân biệt: **exchange có tồn tại nhưng không có đích** khác với **publish tới exchange không tồn tại**. Test R2 thường cần quan sát exception/shutdown channel bằng cơ chế thích hợp; không nên viết assert cứng “mọi lần gọi `convertAndSend` đều ném exception đồng bộ”.

## 4. Chọn mức kiểm thử phù hợp

| Loại test | Dùng để kiểm tra | Giới hạn |
| --- | --- | --- |
| Unit test mock `RabbitTemplate` | Service gọi đúng exchange/key, đặt headers đúng | Không chứng minh RabbitMQ đã route |
| `TestRabbitTemplate` của Spring AMQP | Gọi listener in-process, mô phỏng một số tương tác không cần broker | Chỉ hỗ trợ routing theo **tên queue**, không mô phỏng đầy đủ direct/topic/fanout |
| Integration test với RabbitMQ thật | Exchange, binding, wildcard, fanout, `mandatory` return và broker confirm | Cần Docker/Testcontainers hoặc broker test riêng |
| End-to-end test | Producer, broker, consumer, database, ACK/DLQ xuyên service | Chậm hơn; cần dữ liệu và môi trường cô lập |

Bài này chọn **integration test với RabbitMQ thật**. Một unit test mock template có thể qua dù key bị sai; broker thật mới chứng minh routing. Spring AMQP `TestRabbitTemplate` hữu ích để test listener behavior, nhưng không nên dùng nó làm bằng chứng exchange loại `topic` định tuyến đúng.

## 5. Chuẩn bị Spring Boot 3.5, JUnit 5 và Testcontainers

Ví dụ đầy đủ bên dưới dùng **Spring Boot 3.5**, Java 17+, Testcontainers 1.x (nhóm dependency và package tương ứng), JUnit Jupiter và AssertJ.

Trong `build.gradle`, với plugin Spring Boot và dependency-management đã có sẵn:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:rabbitmq'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

- `spring-boot-starter-amqp` cung cấp Spring AMQP/Spring Rabbit cho Boot 3.5.
- `spring-boot-testcontainers` hỗ trợ `@ServiceConnection` lấy host/port/credentials từ RabbitMQContainer.
- `junit-jupiter` hỗ trợ quản lý vòng đời container với `@Testcontainers` / `@Container`.
- `rabbitmq` cung cấp `org.testcontainers.containers.RabbitMQContainer` trong **Testcontainers 1.x**.

**Không trộn API Testcontainers 1.x và 2.x.** Các phiên bản Testcontainers 2.x đã tách module/tên package; nếu dự án dùng Boot 4.x và Testcontainers 2.x, cần điều chỉnh dependency và import cho đúng BOM hiện tại. Tại Boot 4.2+ dependency Spring AMQP RabbitMQ AMQP 0-9-1 cũng chuyển thành `spring-boot-starter-rabbitmq`; hãy chọn đúng starter theo phiên bản dự án.

Cần Docker Engine/Container runtime tương thích đang chạy. Không hardcode `localhost:5672` trong test: Testcontainers gán cổng ngẫu nhiên và `@ServiceConnection` cung cấp endpoint thực.

## 6. Lớp integration test tự chứa

Đoạn code sau là một lớp `RoutingIntegrationTest.java` hoàn chỉnh cho các quy tắc đang học. Nó tạo:

- **Ba exchange:** `DirectExchange`, `TopicExchange`, `FanoutExchange`.
- **Sáu queue tách biệt:** hai queue cho mỗi exchange type.
- **Sáu binding:** đủ để kiểm tra cả trường hợp khớp và không khớp.
- **Bốn phương thức test:** direct, topic, fanout, unroutable với confirm/return.

Không có `@RabbitListener` trong lớp này, vì test cần đọc queue để xem chính xác broker đã route gì. Nếu có listener nghiệp vụ cùng consume một trong các queue test, message có thể bị lấy đi trước assertion.

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
        classes = RoutingIntegrationTest.App.class,
        properties = {
                "spring.rabbitmq.publisher-confirm-type=correlated",
                "spring.rabbitmq.publisher-returns=true",
                "spring.rabbitmq.template.mandatory=true"
        }
)
class RoutingIntegrationTest {

    static final String DIRECT_EXCHANGE = "it.routing.direct";
    static final String TOPIC_EXCHANGE = "it.routing.topic";
    static final String FANOUT_EXCHANGE = "it.routing.fanout";

    static final String DIRECT_CREATED = "it.direct.created";
    static final String DIRECT_CANCELLED = "it.direct.cancelled";

    static final String TOPIC_ONE_WORD = "it.topic.one-word";
    static final String TOPIC_ANY_DEPTH = "it.topic.any-depth";

    static final String FANOUT_A = "it.fanout.a";
    static final String FANOUT_B = "it.fanout.b";

    @Container
    @ServiceConnection
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4-management");

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(RoutingTopology.class)
    static class App {
    }

    @Configuration(proxyBeanMethods = false)
    static class RoutingTopology {

        @Bean
        Declarables routingDeclarables() {
            DirectExchange direct =
                    new DirectExchange(DIRECT_EXCHANGE, false, false);
            TopicExchange topic =
                    new TopicExchange(TOPIC_EXCHANGE, false, false);
            FanoutExchange fanout =
                    new FanoutExchange(FANOUT_EXCHANGE, false, false);

            Queue dc = QueueBuilder.nonDurable(DIRECT_CREATED).build();
            Queue dx = QueueBuilder.nonDurable(DIRECT_CANCELLED).build();
            Queue to = QueueBuilder.nonDurable(TOPIC_ONE_WORD).build();
            Queue ta = QueueBuilder.nonDurable(TOPIC_ANY_DEPTH).build();
            Queue fa = QueueBuilder.nonDurable(FANOUT_A).build();
            Queue fb = QueueBuilder.nonDurable(FANOUT_B).build();

            return new Declarables(
                    direct, topic, fanout,
                    dc, dx, to, ta, fa, fb,

                    BindingBuilder.bind(dc)
                            .to(direct).with("orders.created"),
                    BindingBuilder.bind(dx)
                            .to(direct).with("orders.cancelled"),

                    BindingBuilder.bind(to)
                            .to(topic).with("orders.*"),
                    BindingBuilder.bind(ta)
                            .to(topic).with("orders.#"),

                    BindingBuilder.bind(fa).to(fanout),
                    BindingBuilder.bind(fb).to(fanout)
            );
        }
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    AmqpAdmin amqpAdmin;

    @BeforeEach
    void purgeTestQueues() {
        // Mỗi test bắt đầu với các queue trống.
        for (String queue : List.of(
                DIRECT_CREATED, DIRECT_CANCELLED,
                TOPIC_ONE_WORD, TOPIC_ANY_DEPTH,
                FANOUT_A, FANOUT_B)) {
            amqpAdmin.purgeQueue(queue, false);
        }
    }

    private Object receive(String queue) {
        // Bounded wait: test không phụ thuộc Thread.sleep.
        return rabbitTemplate.receiveAndConvert(queue, 3_000L);
    }

    private Object receiveShort(String queue) {
        // Kiểm tra âm: chờ ngắn để chứng minh không có delivery.
        return rabbitTemplate.receiveAndConvert(queue, 250L);
    }

    @Test
    void directRoutesOnlyToExactBinding() {
        rabbitTemplate.convertAndSend(
                DIRECT_EXCHANGE, "orders.created", "d-created");

        assertThat(receive(DIRECT_CREATED)).isEqualTo("d-created");
        assertThat(receiveShort(DIRECT_CANCELLED)).isNull();
    }

    @Test
    void topicDistinguishesOneWordFromAnyDepth() {
        rabbitTemplate.convertAndSend(
                TOPIC_EXCHANGE, "orders.created", "t-flat");
        rabbitTemplate.convertAndSend(
                TOPIC_EXCHANGE, "orders.eu.created", "t-deep");

        // orders.* chỉ nhận key với đúng một từ sau "orders".
        assertThat(receive(TOPIC_ONE_WORD)).isEqualTo("t-flat");
        assertThat(receiveShort(TOPIC_ONE_WORD)).isNull();

        // orders.# nhận cả key một từ lẫn key nhiều từ.
        assertThat(receive(TOPIC_ANY_DEPTH)).isEqualTo("t-flat");
        assertThat(receive(TOPIC_ANY_DEPTH)).isEqualTo("t-deep");
    }

    @Test
    void fanoutCopiesMessageToEveryBoundQueue() {
        rabbitTemplate.convertAndSend(
                FANOUT_EXCHANGE, "ignored.key", "broadcast");

        assertThat(receive(FANOUT_A)).isEqualTo("broadcast");
        assertThat(receive(FANOUT_B)).isEqualTo("broadcast");
    }

    @Test
    void existingExchangeWithNoRouteIsReturnedEvenWhenConfirmed()
            throws Exception {

        String payload = "unroutable-" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(
                UUID.randomUUID().toString());

        rabbitTemplate.convertAndSend(
                DIRECT_EXCHANGE, "orders.unknown",
                payload, correlation);

        // Broker đã xử lý publish; không chứng minh đã route vào queue.
        assertThat(correlation.getFuture()
                .get(5, TimeUnit.SECONDS).isAck()).isTrue();

        // Return được gắn vào CorrelationData trước confirm future hoàn tất.
        ReturnedMessage returned = correlation.getReturned();

        assertThat(returned).isNotNull();
        assertThat(returned.getExchange())
                .isEqualTo(DIRECT_EXCHANGE);
        assertThat(returned.getRoutingKey())
                .isEqualTo("orders.unknown");
        assertThat(returned.getReplyCode()).isEqualTo(312);
        assertThat(returned.getReplyText()).contains("NO_ROUTE");
        assertThat(new String(
                returned.getMessage().getBody(),
                StandardCharsets.UTF_8)).isEqualTo(payload);

        assertThat(receiveShort(DIRECT_CREATED)).isNull();
        assertThat(receiveShort(DIRECT_CANCELLED)).isNull();
    }
}
```

### Giải thích những chi tiết quyết định tính đúng của test

**`@ServiceConnection`:** Spring Boot đọc `RabbitConnectionDetails` từ `RabbitMQContainer`. Test không phải tự nối host/cổng và tránh nhầm cổng ngẫu nhiên của Docker với `5672` trên máy chạy CI.

**`Declarables`:** Spring AMQP `RabbitAdmin` tự khai báo exchange/queue/binding khi connection được thiết lập, nếu auto-declaration đang bật và tài khoản đủ quyền. Các queue test đều không durable vì test broker là môi trường tạm; đó không phải khuyến nghị dùng queue non-durable cho nghiệp vụ production.

**`purgeQueue`:** Đảm bảo các test không nhìn thấy message còn sót lại từ lần thử trước. Chỉ purge queue **của bài test trên broker cô lập**; không purge queue đang phục vụ ứng dụng thật.

**`receiveAndConvert(queue, timeout)`:** Đây là thao tác pull nhận một message và dùng converter. Nó lấy/ack delivery tương ứng, vì vậy không thể dùng lần đọc này để kiểm tra lại cùng message lần hai. Chờ tối đa vài giây khi mong nhận dữ liệu, và chờ ngắn khi mong queue rỗng để giới hạn thời gian chạy.

**Correlated confirm + return:** `CorrelationData.getFuture()` chờ broker confirm, còn `CorrelationData.getReturned()` chứa `ReturnedMessage` khi message không route được. Ở Spring AMQP 3.x, getter thực tế là `getReturned()`; một số trang hướng dẫn cũ có đoạn viết `getReturn()` nhưng cần ưu tiên Java API của phiên bản đang sử dụng.

## 7. Đọc kết quả của bốn test

### 7.1. Direct: khớp chính xác

Binding trong cấu hình:

```text
it.routing.direct
   ├── "orders.created"   -> it.direct.created
   └── "orders.cancelled" -> it.direct.cancelled
```

Gửi một message với `orders.created`. Test phải chứng minh đồng thời:

- `it.direct.created` nhận đúng payload `d-created`.
- `it.direct.cancelled` **không** nhận payload.

Nếu chỉ kiểm tra queue created nhận message, một binding không mong muốn tới queue cancelled có thể không bị phát hiện.

### 7.2. Topic: wildcard thực sự hoạt động

```text
it.routing.topic
   ├── binding "orders.*" -> it.topic.one-word
   └── binding "orders.#" -> it.topic.any-depth

key="orders.created":
   one-word = nhận
   any-depth = nhận

key="orders.eu.created":
   one-word = không nhận
   any-depth = nhận
```

Test này vừa kiểm tra **positive routing** vừa kiểm tra **negative routing**. Việc queue any-depth nhận hai message khác nhau chứng minh `#` nhận được nhiều cấp từ. Thứ tự trong ví dụ dựa trên hai publish tuần tự từ cùng publisher/channel và cùng queue; nếu bài test sinh nhiều producer đồng thời, nên đối chiếu tập ID payload thay vì khẳng định thứ tự toàn cục.

Nên bổ sung thử `orders` (không có dấu chấm) trong bài mở rộng: nó phải khớp `orders.#` nhưng không khớp `orders.*`. Chú ý không dùng key với chuỗi rỗng, dấu chấm liên tiếp hoặc giới hạn độ dài khác chuẩn nếu chưa có chủ ý test hành vi edge case.

### 7.3. Fanout: bỏ qua routing key

```text
it.routing.fanout
   ├── it.fanout.a
   └── it.fanout.b

publish routingKey="ignored.key", payload="broadcast"
   -> queue A: "broadcast"
   -> queue B: "broadcast"
```

Binding fanout không có pattern. Test phải kiểm tra **cả hai queue**, vì một binding bị thiếu vẫn có thể khiến một queue khác nhận thành công và làm test một chiều “có message” báo xanh.

Bộ kiểm thử này xác minh RabbitMQ fanout **theo queue**, không chứng minh từng consumer đã xử lý. Để kiểm tra hành vi listener, cần test riêng consumer acknowledgement, retry, idempotency và hiệu ứng DB.

### 7.4. Unroutable: publisher confirm vẫn có thể ACK

Ở bài test thứ tư, exchange `it.routing.direct` **đang tồn tại**, nhưng không có binding nào với key `orders.unknown`. Vì vậy:

```mermaid
sequenceDiagram
    participant P as RabbitTemplate
    participant E as Direct exchange
    participant Q as Các queue
    P->>E: basic.publish(orders.unknown, mandatory=true)
    Note over E,Q: Không binding nào khớp
    E-->>P: basic.return (312 NO_ROUTE)
    E-->>P: basic.ack (publisher confirm)
    Note over P: confirm ACK = broker đã xử lý publish
    Note over P: return = không queue nào nhận message
```

Hai tín hiệu này không mâu thuẫn:

- **Publisher confirm ACK:** broker đã xử lý lần publish theo bảo đảm của nó.
- **Publisher return `NO_ROUTE`:** exchange không tìm thấy queue đích phù hợp và `mandatory=true` yêu cầu trả message về client.
- **Consumer ACK:** chỉ có khi consumer thực sự nhận và xác nhận message; tình huống này không có delivery tới consumer nào.

Nếu ứng dụng không bật `mandatory`, message không route được thường bị broker **bỏ** (trừ khi alternate-exchange/policy xử lý theo cách khác), trong khi producer vẫn có thể nhận confirm ACK. Vì thế test “publish không ném lỗi” không đủ để khẳng định đã giao message tới queue.

## 8. Điều kiện bắt buộc để nhận publisher return

Ba cấu hình sau cùng tham gia:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

| Thuộc tính | Mục đích |
| --- | --- |
| `publisher-confirm-type: correlated` | Bật publisher confirms, cho phép ghép confirm với `CorrelationData` cụ thể |
| `publisher-returns: true` | Cho phép connection factory xử lý `basic.return` |
| `template.mandatory: true` | Yêu cầu broker trả message không định tuyến được thay vì âm thầm bỏ |

Nếu cần callback tập trung thay vì `CorrelationData.getReturned()`, có thể đăng ký **một** callback:

```java
rabbitTemplate.setReturnsCallback(returned -> {
    System.err.printf(
            "Returned: exchange=%s key=%s code=%d text=%s%n",
            returned.getExchange(),
            returned.getRoutingKey(),
            returned.getReplyCode(),
            returned.getReplyText()
    );
});
```

Chỉ được có **một `ReturnsCallback` trên một `RabbitTemplate`**. Trong test suite nhiều lớp chạy song song, việc thay callback trên template chia sẻ có thể gây race và ghi đè callback của thành phần khác. Sử dụng `CorrelationData` riêng cho từng publish giúp assertion gắn trực tiếp với lần gửi và tránh chờ callback toàn cục bằng `Thread.sleep`.

**Quan trọng:** Publisher return được gửi khi message **không có bất kỳ queue nào** đích. Nếu fanout exchange có ba binding nhưng bị thiếu **một** trong số đó, publisher vẫn thấy message routable tới hai queue còn lại và thường **không có `NO_ROUTE`**. Để chứng minh tất cả subscriber đều được cấu hình, phải kiểm tra cả topology lẫn từng queue, như test fanout phía trên.

## 9. Exchange không tồn tại không giống `NO_ROUTE`

Trường hợp `orders.unknown` với exchange **tồn tại** trả `NO_ROUTE` khi `mandatory=true`. Nếu tên exchange bị sai (chẳng hạn gửi vào `it.routing.dirrect` chưa khai báo), broker sẽ xử lý lỗi AMQP `NOT_FOUND` và đóng **channel**; không gửi `basic.return` kiểu `NO_ROUTE`.

Tình huống này có thể biểu hiện qua:

- Log lỗi protocol của client và Spring AMQP.
- Callback `ChannelListener.onShutDown` hoặc shutdown signal có reply code phù hợp.
- Publisher confirm `nack`/future lỗi do framework khi channel đóng, tùy thời điểm và phiên bản.
- Exception gửi qua `RabbitTemplate` có thể được phát hiện ở lần thao tác sau hoặc tùy cấu hình transaction; không suy ra luôn ném ngay tại lệnh `convertAndSend`.

**Không viết test yếu kiểu:**

```java
// Không đủ chắc chắn cho publish bất đồng bộ:
assertThatCode(() ->
        rabbitTemplate.convertAndSend(
                "exchange-khong-ton-tai", "key", "payload")
).doesNotThrowAnyException();
```

Điều này chỉ chứng minh thread gọi chưa thấy exception đồng bộ. Muốn kiểm thử exchange không tồn tại, tạo test chuyên biệt với quan sát shutdown/error phù hợp, container/correlation riêng và timeout có giới hạn. Không trộn test này vào bốn test cơ bản vì channel closure có thể ảnh hưởng những publish khác cùng lúc.

## 10. Làm test ổn định: cô lập, thời gian chờ và làm sạch dữ liệu

Những lỗi phổ biến khi viết RabbitMQ integration test:

| Triệu chứng | Nguyên nhân thường gặp | Khắc phục |
| --- | --- | --- |
| Test xanh ở máy cá nhân nhưng đỏ trong CI | Dùng `localhost:5672` thay vì mapped port từ Testcontainers | `@ServiceConnection` hoặc `@DynamicPropertySource` |
| Đôi khi queue có message ngoài dự kiến | Test trước để sót dữ liệu, dùng chung broker/queue | Queue có namespace riêng; purge trên broker test |
| Queue không có message dù publish đúng | Consumer khác đã nhận mất | Tránh listener cạnh tranh trong test routing |
| Assertion chạy trước khi broker kịp xử lý | Dùng `receiveAndConvert` không chờ hoặc callback chưa đến | Bounded receive và future có timeout |
| Test chạy chậm vô hạn | Chờ callback vô hạn, dùng `Thread.sleep` không giới hạn | `get(timeout)`, bounded receive, cleanup |
| Test topic báo nhận sai lượng | Trộn `*` với `#` hoặc binding dư | Liệt kê routing matrix dương và âm |
| Fanout nhận ở một queue nhưng thiếu queue khác | Binding bị thiếu | Assert từng queue subscriber |
| Không thấy return dù không có binding | Chưa bật mandatory/returns, hoặc có alternate-exchange | Kiểm tra ba cờ và topology |
| Return xuất hiện nhưng confirm vẫn ACK | Hành vi đúng của broker khi không có route | Diễn giải riêng hai sự kiện |
| Test dữ liệu riêng lẻ bị lỗi khi chạy parallel | Cùng queue name/callback hoặc broker dùng chung | Namespace riêng, isolation hoặc tắt parallel cho nhóm test |

Các kỹ thuật nên dùng:

- **Namespace riêng:** Đặt tên `it.routing.*` hoặc thêm hậu tố chạy test để tránh trùng tài nguyên production.
- **Queue sạch:** Tạo queue mới hoặc purge giữa các test. Chỉ purge khi chắc chắn đó là **test queue cô lập**.
- **Không chia sẻ state tùy tiện:** Nếu chạy test song song với cùng `RabbitTemplate` hoặc cùng queue, phải quản lý queue/callback/correlation riêng.
- **Bắt đầu sau khi topology đã được khai báo:** `RabbitAdmin` tự khai báo bean `Declarables` khi kết nối; nếu topology do hệ thống khác quản lý, phải chờ khai báo hoàn tất trước khi publish.
- **Timeout có giới hạn:** Chọn thời gian chờ đủ cho CI chậm, nhưng không che lỗi mãi. Ghi log correlation ID để phân biệt lần publish.
- **Không test routing qua log consumer đơn thuần:** Consumer có thể nhận message rồi ném lỗi, requeue hoặc ACK, làm log khó đại diện chính xác routing.

Cũng không nên cố gắng đo thời gian nhận message tới từng millisecond trong integration test. Nếu mục tiêu là độ trễ hoặc throughput, đó là benchmark/load test với phương pháp đo riêng.

## 11. Thêm test âm và test thay đổi topology

Bốn test cơ bản là điểm bắt đầu. Những phép thử tiếp theo sẽ phát hiện nhiều lỗi cấu hình thực tế hơn:

### 11.1. Topic `#` khớp zero-or-more

```java
rabbitTemplate.convertAndSend(
        TOPIC_EXCHANGE, "orders", "t-zero");

assertThat(receive(TOPIC_ANY_DEPTH)).isEqualTo("t-zero");
assertThat(receiveShort(TOPIC_ONE_WORD)).isNull();
```

Đoạn này là **một test mới**, cần đặt trong cùng class fixture và bắt đầu với queue sạch như `@BeforeEach`. Nó chứng minh `#` nhận cả **0 từ** sau `orders`; tránh nhầm `#` với “ít nhất một từ”.

### 11.2. Fanout không phụ thuộc key

```java
rabbitTemplate.convertAndSend(
        FANOUT_EXCHANGE, "", "f-empty-key");

assertThat(receive(FANOUT_A)).isEqualTo("f-empty-key");
assertThat(receive(FANOUT_B)).isEqualTo("f-empty-key");
```

Dùng routing key rỗng nhưng fanout vẫn phát vào hai queue đã bind. Với direct/topic, key rỗng có thể không khớp binding đang có.

### 11.3. Một queue nhận message dù nhiều binding cùng khớp

Nếu một queue topic có hai binding `orders.*` và `orders.#` thì một lần publish `orders.created` không làm RabbitMQ đưa **hai bản copy** đến chính queue đó. Có thể tạo thêm binding vào queue trong một test cô lập rồi assert chỉ nhận một message.

### 11.4. Test không route được với fanout rỗng

Tạo một fanout exchange không có binding nào (trên broker test), publish với `mandatory=true` và `CorrelationData` mới. Khi không có alternate exchange, kết quả mong đợi là return `NO_ROUTE` dù fanout bỏ qua routing key.

### 11.5. Test xóa binding có chủ đích

Trên broker test, tháo binding của một queue fanout rồi publish. Queue còn bind nhận được, queue đã tháo không nhận. Không nên kỳ vọng publisher return vì vẫn còn ít nhất một đích đến. Sau test, **khôi phục topology** hoặc dùng exchange/queue riêng để các test khác không bị ảnh hưởng.

### 11.6. Test header, TTL và dead-letter như các lớp riêng

Header `contentType`, JSON converter, TTL, dead-letter exchange (DLX), dead-letter routing key, quorum queue và delivery limit có cơ chế riêng. Không gộp mọi thử nghiệm vào một test routing; mỗi nhóm nên có bộ fixture và kỳ vọng riêng để khi đỏ dễ tìm nguyên nhân.

## 12. Cách chạy và đọc kết quả

Với Docker đang hoạt động và dự án dùng Gradle:

```bash
./gradlew test --tests "*RoutingIntegrationTest"
```

Trên Windows, có thể dùng `gradlew.bat`. Testcontainers sẽ kéo image RabbitMQ khi chưa có cache, khởi động broker tạm, tự cung cấp thông tin kết nối và dừng container sau khi test kết thúc.

Kết quả mong đợi:

```text
RoutingIntegrationTest
  directRoutesOnlyToExactBinding                        PASSED
  topicDistinguishesOneWordFromAnyDepth               PASSED
  fanoutCopiesMessageToEveryBoundQueue                PASSED
  existingExchangeWithNoRouteIsReturnedEvenWhenConfirmed PASSED
```

Dòng trên là **kết quả kỳ vọng khi triển khai ví dụ**, không phải log chạy test thực tế. Nếu Gradle dùng test runner hoặc plugin hiển thị tên khác, tập trung vào số phép kiểm thử và assertion.

Khi test thất bại, xác định loại lỗi:

1. **Container chưa chạy:** kiểm tra Docker runtime, Testcontainers logs và image.
2. **Spring không kết nối được:** kiểm tra `@ServiceConnection`, RabbitConnectionDetails, auth/vhost và port mapping.
3. **Exchange/queue/binding chưa tồn tại:** kiểm tra `Declarables`, `RabbitAdmin`, log `PRECONDITION_FAILED` hoặc `ACCESS_REFUSED`.
4. **Message vào sai queue:** so sánh chính xác exchange type, routing key và binding key.
5. **Return không đến:** kiểm tra `mandatory`, `publisher-returns`, `publisher-confirm-type`, alternate-exchange và sự tồn tại của queue đích.
6. **Confirm không đến trong thời hạn:** xem kết nối, thread callback, timeout broker, channel closure và tình trạng container.

Không nên tăng timeout vô hạn để “sửa” test đỏ. Trước tiên xác minh topology và trạng thái broker; chỉ tăng timeout khi có bằng chứng CI thực sự chậm.

## 13. Các bảo đảm kiểm thử và giới hạn thực tế

Một integration test routing xanh chứng minh message tới đúng queue **trong topology và điều kiện test**, nhưng chưa bảo đảm:

- Message không bị mất khi broker crash trước khi dữ liệu được lưu bền vững.
- Consumer đã xử lý thành công và gửi `basic.ack`.
- Retry và dead-letter hoạt động đúng khi listener ném exception.
- Quorum queue duy trì tính sẵn sàng khi mất leader/node.
- Hệ thống chạy nhiều publisher/consumer không có duplicate.
- Tất cả instance production dùng đúng exchange/queue/binding như fixture.

Để đạt độ tin cậy cao hơn, nối tiếp bằng các bài test **publisher confirms**, **consumer acknowledgements**, **retry/DLQ**, **quorum queue failover**, **idempotency** và giới hạn tải; trong mỗi bài, quan sát đúng tầng bảo đảm cần kiểm tra.

## 14. Bài thực hành

1. **Direct sai key:** thay `orders.created` thành `orders.created.v2` và giải thích vì sao created queue rỗng; quan sát `NO_ROUTE` khi mandatory được bật.
2. **Topic thêm vùng:** gửi `orders.apac.created` vào `orders.*` và `orders.#`; xác minh chỉ queue any-depth nhận.
3. **Topic zero word:** gửi `orders` vào topic exchange; kiểm chứng `#` khớp zero-or-more.
4. **Fanout thiếu binding:** xóa một binding trên broker test, gửi message và kiểm tra queue còn bind vẫn nhận; giải thích vì sao không có publisher return.
5. **Return + confirm:** dùng một correlation ID cho publish không route được. Ghi hai giá trị `confirm.isAck()` và `returned.getReplyText()`; giải thích chúng thuộc hai bảo đảm khác nhau.
6. **Mandatory off:** trên một template test riêng, tắt mandatory, publish key không khớp; xác minh không nhận return và không queue nào có message, dù broker có thể confirm ACK.
7. **Unknown exchange:** tạo test chuyên biệt để quan sát channel-level `NOT_FOUND`, không nhầm với `NO_ROUTE`.
8. **Parallel tests:** chạy hai test sử dụng cùng queue/callback để thấy rủi ro nhiễu, sau đó sửa bằng queue riêng và correlation ID riêng.
9. **Test automation:** cho bộ integration test chạy trong CI có Docker runtime, so sánh với unit test mock template về phạm vi khẳng định.

**Tiêu chí đạt:** Người học có thể dự đoán queue nào nhận từng key trong ma trận; viết được ít nhất một test dương và một test âm cho mỗi exchange type; kiểm tra `NO_ROUTE` bằng return/correlation; giải thích vì sao confirm ACK không chứng minh message đã vào queue.

## 15. Câu hỏi tự kiểm tra

1. Một direct exchange bind `orders.created`. Vì sao key `orders.created.v2` không khớp?
2. Với topic binding `orders.*`, key `orders.eu.created` được định tuyến không? Còn `orders.#`?
3. Topic `#` có thể khớp 0 từ hay phải ít nhất 1 từ?
4. Fanout exchange có dùng routing key để chọn queue không?
5. Nếu hai consumer thuộc cùng một queue, fanout có tự giao một bản copy cho mỗi consumer không?
6. Vì sao `TestRabbitTemplate` không thay thế được broker thật khi kiểm thử topic wildcard?
7. `RabbitTemplate.convertAndSend` chạy không lỗi có chứng minh message đã vào queue chưa?
8. Khi nào publisher return `NO_ROUTE` được gửi? Cần bật cấu hình gì?
9. Vì sao `CorrelationData.getFuture().get(...).isAck()` có thể là `true` nhưng `getReturned()` vẫn có dữ liệu?
10. Exchange không tồn tại khác exchange tồn tại nhưng không có binding ở mức protocol như thế nào?
11. Tại sao fanout thiếu một queue vẫn có thể không tạo publisher return?
12. Vì sao cần kiểm tra **queue không nên nhận** ngoài queue nên nhận?
13. Dùng `Thread.sleep(500)` rồi kiểm tra queue có đáng tin cậy trong CI không? Hãy đề xuất thay thế.
14. Nếu muốn test consumer retry, DLQ và idempotency, bốn test routing ở đây đã đủ chưa?

## Tài liệu tham khảo

- [Spring AMQP — Sending Messages, Publisher Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — AmqpTemplate: Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Testing Support / TestRabbitTemplate](https://docs.spring.io/spring-amqp/reference/testing.html)
- [Spring AMQP 3.2 — CorrelationData API, getReturned()](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/CorrelationData.html)
- [Spring Boot 3.5 — Testcontainers and @ServiceConnection](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html)
- [RabbitMQ — Exchanges: Direct, Topic, Fanout](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
