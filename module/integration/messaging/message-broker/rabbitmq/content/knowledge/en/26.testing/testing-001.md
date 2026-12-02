# Phân chia unit test, kiểm thử hợp đồng và kiểm thử với broker thật

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **unit test**, **contract test** và **integration test với RabbitMQ thật** theo câu hỏi mỗi lớp kiểm thử có khả năng trả lời.
2. Thiết kế ma trận kiểm thử cho exchange, queue, binding, routing, publisher confirms, mandatory returns, consumer ACK/NACK, retry, DLX/DLQ và idempotency.
3. Viết unit test Java/JUnit/Mockito không khởi động Spring context và không phụ thuộc broker.
4. Kiểm tra **hợp đồng message**: JSON/schema, `eventId`, `contentType`, headers, routing key và tính tương thích khi producer/consumer nâng phiên bản khác nhau.
5. Khởi động RabbitMQ thực trong Testcontainers và xác minh một đường gửi/nhận bằng `RabbitTemplate`, bao gồm trường hợp `RETURN + publisher ACK`.
6. Giảm flaky test bằng cách cô lập tài nguyên, dùng timeout hữu hạn, tránh `Thread.sleep`, không chia sẻ queue đang có consumer cạnh tranh và phân tách test một node với test failover cluster.

Đây là bài thuộc chương **Kiểm thử** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Hệ thống nhắn tin bất đồng bộ với RabbitMQ sử dụng exchange, queue, binding, routing, producer confirms, consumer acknowledgements, retries, dead-lettering, quorum queues và Spring AMQP/Java Client. Để bảo vệ những hành vi này, **không có một loại test duy nhất đủ sức chứng minh mọi điều**.

## 1. Vì sao phải phân lớp kiểm thử?

Giả sử dịch vụ Orders gửi `OrderCreated` qua exchange `orders.events.x` với routing key `order.created`; dịch vụ Inventory đọc từ `inventory.orders.q`, lưu trạng thái vào database và ACK.

~~~mermaid
flowchart LR
    D["Order domain<br/>event & validation"] --> P["Spring RabbitTemplate"]
    P --> E{"orders.events.x"}
    E -->|order.created| Q[("inventory.orders.q")]
    Q --> C["Inventory @RabbitListener"]
    C --> DB[("Database")]
    E -.->|không có binding| R["mandatory RETURN"]
    C -.->|reject không requeue| DLX{"DLX"} --> DLQ[("DLQ")]
~~~

Một unit test có thể xác minh service gọi `RabbitTemplate.convertAndSend("orders.events.x", "order.created", event)`. Nhưng nếu queue không tồn tại, hoặc binding sai, unit test vẫn **xanh**. Ngược lại, một test có RabbitMQ thật có thể chứng minh routing hoạt động, nhưng không tự chứng minh JSON mà producer tạo ra tương thích với **mọi phiên bản consumer**.

### Ba lớp kiểm thử

| Lớp | Đối tượng kiểm tra | Có broker thật? | Tốc độ tương đối | Không thể kết luận |
| --- | --- | --- | --- | --- |
| **Unit** | Validation, mapping DTO, quyết định routing key, phân loại lỗi, idempotency logic, lời gọi publisher mock | Không | Nhanh nhất | Broker có exchange/binding đúng, message đã vào queue, confirm/ACK thật |
| **Contract** | Wire payload, schema, content type/encoding, headers, type mapping, destination, backward/forward compatibility | Thường không; có thể cần adapter/test harness | Nhanh đến trung bình | RabbitMQ thực sự định tuyến hoặc lưu bền vững |
| **Broker integration** | AMQP protocol, khai báo topology, routing, confirms/returns, ACK/NACK, redelivery, DLX/DLQ, queue type | **Có** | Chậm hơn vì khởi động broker và I/O | Toàn bộ cluster chịu lỗi hoặc hệ thống đầu-cuối với database nếu test chỉ chạy một node |

Nên tổ chức thành **nhiều unit test rẻ**, một tập contract test bắt buộc cho mọi thay đổi schema, và số lượng **integration test đủ đại diện cho đường thành công lẫn đường lỗi**. Phân lớp không có nghĩa hợp đồng và tích hợp loại trừ nhau: một bài test có thể kiểm tra cả hai, nhưng cần biết nó đang chứng minh điều gì.

~~~mermaid
flowchart TB
    U["NHIỀU UNIT TEST<br/>logic + mock, mili-giây"]
    C["CONTRACT TEST<br/>schema/headers/compatibility"]
    I["BROKER INTEGRATION<br/>routing, confirms, ACK, DLQ"]
    F["CLUSTER / FAILURE TEST<br/>quorum, reconnect, disk/network faults"]
    U --> C --> I --> F
~~~

Tầng **cluster/failure** thường là một phân nhánh đắt hơn của integration/system test; không cần chạy mọi kịch bản phá node trong mỗi lần commit.

## 2. Xây ma trận kiểm thử trước khi viết code

Đừng chỉ lấy code production và hỏi “có test nào cho method này?”. Với messaging, phải kiểm tra **các ranh giới trách nhiệm** giữa publisher, broker và consumer.

| Hành vi/câu hỏi | Unit | Contract | Broker thật |
| --- | --- | --- | --- |
| `OrderCreated` thiếu `orderId` thì reject? | **Chính** | Có thể kiểm tra mẫu payload invalid | Có thể xác minh DLQ sau reject |
| Sự kiện có `eventId`, `schemaVersion` và JSON đúng định dạng? | Có | **Chính** | Quan sát raw message bổ sung |
| Producer gọi đúng exchange/routing key? | **Chính** | **Chính** khi destination là một phần hợp đồng | **Chính** để kiểm tra binding thực tế |
| Topic pattern `order.*`/direct key có route đúng queue? | Không thể xác nhận broker | Chỉ mô tả hợp đồng | **Chính** |
| `mandatory=true` với key không có binding trả về `NO_ROUTE`? | Chỉ kiểm tra flag/callback handler | Không thể mô phỏng broker chính xác | **Chính** |
| Publisher ACK sau publish persistent vào durable/quorum queue? | Test logic xử lý result | Không | **Chính** |
| Consumer AUTO ACK sau khi hoàn thành? | Test handler, không có frame ACK | Không | **Chính** |
| Manual `basicNack(requeue=false)` có vào DLQ? | Có thể verify lời gọi mock Channel | Không | **Chính** |
| Tác động DB chỉ xảy ra một lần khi delivery trùng? | **Chính** cho logic idempotent | Event ID bắt buộc | Test tích hợp DB + broker |
| Retry dừng sau N lần và dead-letter? | Kiểm tra policy và classifier | Không | **Chính** với broker + listener |
| Quorum queue còn hoạt động khi một node lỗi? | Không | Không | **Cần cluster nhiều node**, không thể kết luận từ RabbitMQContainer một node |
| Reconnect sau broker restart có làm xử lý trùng? | Kiểm tra state machine | Không | Test failure injection phù hợp |

**Mẹo chọn test:** nếu assertion phải chứa câu “RabbitMQ thực sự đã…”, dùng broker thật; nếu chỉ chứa “Java code tính toán/chọn/gọi…”, bắt đầu bằng unit test; nếu chứa “producer A và consumer B có hiểu cùng một event hay không?”, dùng contract test.

## 3. Quy ước sự kiện mẫu

Ví dụ thống nhất:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ORD-42",
  "schemaVersion": 1
}
~~~

Hợp đồng minh họa:

| Thuộc tính | Giá trị / quy tắc |
| --- | --- |
| Exchange | `orders.events.x` |
| Routing key | `order.created` |
| Payload | JSON object, UTF-8 |
| `eventId` | Chuỗi không rỗng, duy nhất trong nghiệp vụ; giữ ổn định khi retry |
| `orderId` | Chuỗi không rỗng |
| `schemaVersion` | Số nguyên dương, consumer nhận version 1 |
| `contentType` | `application/json` |
| Header tùy chọn | `eventType=OrderCreated`, `traceId` |
| Xử lý consumer | Ghi DB idempotent rồi mới ACK |

Không gắn wire schema vào tên class Java nội bộ như một hợp đồng công khai: type headers `__TypeId__` hoặc Jackson trusted packages là **cấu hình serialization**, không thay thế versioned event contract.

### Vì sao phải có eventId?

Khi broker nhận publish nhưng confirm bị mất, producer có thể gửi lại cùng sự kiện. Khi consumer đã commit DB nhưng consumer ACK bị mất, broker có thể giao lại. Một `eventId` **ổn định** giúp logic consumer nhận diện duplicate. Không tạo event ID mới cho mỗi lần retry cùng sự kiện.

## 4. Unit test: không Spring context, không broker

Mục tiêu của unit test là kiểm tra logic **có thể tách khỏi AMQP**, chẳng hạn validation, routing decisions và hành vi publisher khi bị mock.

### 4.1. Domain record và logic routing

~~~java
package com.example.orders;

public record OrderCreated(
    String eventId,
    String orderId,
    int schemaVersion
) {}
~~~

~~~java
package com.example.orders;

import java.util.Objects;

public final class OrderRouting {
    public static final String EXCHANGE = "orders.events.x";
    public static final String CREATED_KEY = "order.created";

    private OrderRouting() {}

    public static String routingKey(OrderCreated event) {
        Objects.requireNonNull(event, "event");
        if (event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException(
                "eventId/orderId must not be blank");
        }
        if (event.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                "Unsupported schema version");
        }
        return CREATED_KEY;
    }
}
~~~

### 4.2. Publisher nhận RabbitTemplate qua constructor

~~~java
package com.example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class OrderPublisher {
    private final RabbitTemplate template;

    public OrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(OrderCreated event) {
        template.convertAndSend(
            OrderRouting.EXCHANGE,
            OrderRouting.routingKey(event),
            event
        );
    }
}
~~~

### 4.3. JUnit 5 + Mockito

~~~java
package com.example.orders;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class OrderPublisherTest {

    private final RabbitTemplate template = mock(RabbitTemplate.class);
    private final OrderPublisher publisher = new OrderPublisher(template);

    @Test
    void publishesValidEventToExpectedDestination() {
        OrderCreated event = new OrderCreated("evt-1", "ORD-42", 1);

        publisher.publish(event);

        verify(template).convertAndSend(
            "orders.events.x", "order.created", event);
        verifyNoMoreInteractions(template);
    }

    @Test
    void rejectsInvalidPayloadBeforePublishing() {
        OrderCreated invalid = new OrderCreated("evt-2", "", 1);

        assertThrows(IllegalArgumentException.class,
            () -> publisher.publish(invalid));
        verifyNoInteractions(template);
    }

    @Test
    void rejectsUnknownSchemaVersion() {
        assertThrows(IllegalArgumentException.class, () ->
            OrderRouting.routingKey(
                new OrderCreated("evt-3", "ORD-42", 99)));
    }
}
~~~

**Giá trị của test:** chứng minh validation và đích được truyền vào API Spring đúng. Nó **không** chứng minh `RabbitTemplate` serialize record thành JSON, exchange tồn tại, queue có binding hay broker đã nhận message. `verify(...)` chỉ ghi nhận **lệnh gọi mock**.

### Nên mock thành phần nào?

- Mock `RabbitTemplate`/`AmqpTemplate` trong unit test của application service, nhưng không mock toàn bộ domain validator và retry classifier nếu đó là logic cần kiểm tra.
- Mock database port/gateway để kiểm tra handler “đã xử lý `eventId` thì không ghi trùng”. Ví dụ lần đầu `markIfNew(id)` trả `true` và lần sau trả `false`; verify `applyBusinessChange(...)` chỉ một lần.
- Dùng mock `Channel` để kiểm tra handler MANUAL gọi `basicAck(tag, false)` hoặc `basicReject(tag, false)`; **không** tuyên bố broker đã requeue hoặc dead-letter.
- Tránh unit test phụ thuộc `Thread.sleep` hoặc reflection vào RabbitTemplate internals khi có thể test behavior qua interface rõ ràng.

## 5. Contract test: cả hai service phải hiểu cùng một message

**Contract test** không phải unit test của một record đơn lẻ. Nó mô tả ranh giới **producer ↔ consumer**, và cần được dùng để ngăn những thay đổi khiến producer mới gửi dữ liệu consumer cũ không đọc được.

Một contract hoàn chỉnh có thể gồm:

1. **Destination:** exchange, routing key, sự kiện liên quan queue/binding nào.
2. **Payload:** required fields, types, allowed enum/values, định dạng ngày giờ, đơn vị tiền tệ và quy tắc giá trị `null`.
3. **Metadata:** content type, content encoding, `messageId`, `eventType`, `schemaVersion`, correlation ID.
4. **Compatibility:** reader phiên bản N-1 đọc được message producer N? Producer N-1 có tiếp tục được consumer N đọc?
5. **Failure behavior:** consumer làm gì với version chưa hỗ trợ hoặc payload không hợp lệ? Không retry vô hạn cùng một dữ liệu.

### 5.1. Ví dụ kiểm thử JSON wire payload không dùng broker

Ở nhánh Spring Boot/Jackson 2 (ví dụ Boot 3.x), dùng `com.fasterxml.jackson.databind.ObjectMapper`. Với Boot 4.x/Jackson 3 cần đổi imports/mapper tương ứng; hợp đồng JSON **không đổi**.

~~~java
package com.example.orders;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrderCreatedContractTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void producerPayloadMatchesContract() throws Exception {
        OrderCreated event =
            new OrderCreated("evt-1001", "ORD-42", 1);

        byte[] json = mapper.writeValueAsBytes(event);
        JsonNode wire = mapper.readTree(json);

        assertTrue(wire.isObject());
        assertEquals("evt-1001", wire.path("eventId").asText());
        assertEquals("ORD-42", wire.path("orderId").asText());
        assertEquals(1, wire.path("schemaVersion").asInt());
        assertTrue(wire.path("schemaVersion").isIntegralNumber());
        assertEquals(3, wire.size()); // Hợp đồng v1 của ví dụ
    }

    @Test
    void consumerCanReadGoldenV1Payload() throws Exception {
        // Fixture này nên được quản lý như một hợp đồng dùng chung.
        String golden = """
          {"eventId":"evt-1001","orderId":"ORD-42","schemaVersion":1}
          """;

        OrderCreated event =
            mapper.readValue(golden, OrderCreated.class);

        assertEquals("evt-1001", event.eventId());
        assertEquals("ORD-42", event.orderId());
        assertEquals(1, event.schemaVersion());
    }
}
~~~

Đây là **contract test tối giản** cho payload. Assert `wire.size()==3` biểu diễn contract v1 **đóng** trong ví dụ; nếu hệ thống cho phép thêm trường tùy chọn, thay assertion này bằng JSON Schema hoặc rule tương thích rõ ràng thay vì cố định số trường. Test ở producer và consumer không nên vô tình cùng sử dụng một serializer có lỗi rồi đều pass: hãy dùng **golden sample/JSON Schema do hai bên thống nhất**, hoặc producer contract verification và consumer verification riêng.

### 5.2. Tương thích schema khi triển khai rolling deployment

| Thay đổi | Rủi ro | Phép thử hợp đồng |
| --- | --- | --- |
| Thêm trường **tùy chọn**, consumer bỏ qua unknown fields | Thường tương thích nếu hai bên cho phép | Producer N tạo sample, consumer N-1 đọc không lỗi |
| Bỏ `orderId` bắt buộc | **Breaking** cho consumer cũ | Consumer N-1 phải fail contract |
| Đổi `orderId` từ string sang number | **Breaking** trừ khi có rule chuyển đổi | JSON Schema type check và consumer parser |
| Đổi `schemaVersion` không cập nhật consumer | Consumer có thể xử lý sai | Kiểm tra định tuyến/phân loại version |
| Đổi content type từ JSON sang binary | Consumer converter không hiểu | Kiểm tra `contentType` và raw payload |
| Đổi routing key `order.created` → `orders.new` | Binding cũ không nhận | Contract destination + broker integration |
| Dùng Java class name trong `__TypeId__` của consumer khác | Tạo phụ thuộc package nội bộ và trusted packages | Test type mapping theo producer/consumer version |

**Đừng dùng một JVM chứa class Java giống nhau ở cả hai bên làm bằng chứng tương thích phiên bản.** Trong kiến trúc microservice, hãy test producer vNext đối với **consumer đã phát hành** (hoặc contract/stub từ phiên bản đã phát hành).

### 5.3. Công cụ và mức độ tự động hóa

- JSON Schema/Avro/Protobuf: xác nhận type/required fields, có thể thêm kiểm tra compatibility trong CI.
- Golden messages: lưu các mẫu `OrderCreated v1/v2` do producer thực phát ra; consumer đọc các mẫu ấy.
- Spring Cloud Contract: định nghĩa contract messaging, sinh producer verification và consumer stubs nếu stack đã tích hợp phù hợp; **không mặc định** test được RabbitMQ routing chỉ bằng DSL.
- Pact message contracts hoặc framework tương đương: hỗ trợ xác minh hợp đồng trao đổi message khi thích hợp.

**Nhiệm vụ của contract test** là kiểm soát định dạng giữa các service, không phải thay thế broker test và không phải đo throughput.

## 6. Broker integration test: dùng RabbitMQ thật trong Testcontainers

Test với broker thật mới có thể kiểm tra những gì RabbitMQ quyết định:

- Exchange type, queue declaration, binding và routing.
- `mandatory`/`basic.return` khi không có queue đích; publisher confirm ACK/NACK.
- Consumer ACK, NACK, requeue, DLX và `x-death`.
- Các arguments như `x-queue-type`, DLX, TTL, limits và `PRECONDITION_FAILED` khi redeclare sai.

**Testcontainers** khởi động RabbitMQ container riêng cho test suite, không đòi hỏi developer có RabbitMQ cố định trên `localhost:5672`. Tuy nhiên CI cần một container runtime tương thích (Docker hoặc runtime được Testcontainers hỗ trợ).

### 6.1. Dependencies — chọn cùng dòng Testcontainers

Ví dụ **Spring Boot 4.2** với RabbitMQ **AMQP 0-9-1**, JDK 17+, và **Testcontainers 2.0.x**:

~~~xml
<!-- Dependency chính cho ứng dụng trên Boot 4.2 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>

<!-- Unit/integration test infrastructure -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-rabbitmq</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>
~~~

**Khác biệt phiên bản cần giữ nhất quán:**

| Stack | RabbitMQ starter | Testcontainers RabbitMQ module | Import RabbitMQContainer |
| --- | --- | --- | --- |
| Boot 3.x / AMQP 0-9-1 | `spring-boot-starter-amqp` | Dòng 1.21.x dùng `org.testcontainers:rabbitmq` | `org.testcontainers.containers.RabbitMQContainer` |
| Boot 4.2 / AMQP 0-9-1 | `spring-boot-starter-rabbitmq` | Dòng 2.0.x dùng `org.testcontainers:testcontainers-rabbitmq` | `org.testcontainers.rabbitmq.RabbitMQContainer` |

Ở Testcontainers 1.x, extension JUnit là `org.testcontainers:junit-jupiter`; ở dòng 2.x dùng `org.testcontainers:testcontainers-junit-jupiter`. Không trộn module 1.x và 2.x chỉ vì tên class gần giống nhau. Dùng BOM của Testcontainers hoặc pin versions đồng bộ với nhau và Boot.

### 6.2. Test đầy đủ: routing và RETURN + ACK

Tạo `src/test/java/com/example/orders/RabbitRoutingIT.java`. Ví dụ này **chỉ có publisher và test code lấy message qua `receive`**; cố tình không có `@RabbitListener` trên queue để tránh consumer tranh lấy message trước test.

~~~java
package com.example.orders;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(
    classes = RabbitRoutingIT.TestApp.class,
    properties = {
        "spring.rabbitmq.publisher-confirm-type=correlated",
        "spring.rabbitmq.publisher-returns=true",
        "spring.rabbitmq.template.mandatory=true"
    }
)
class RabbitRoutingIT {
    static final String EXCHANGE = "test.orders.x";
    static final String QUEUE = "test.orders.q";

    @Container
    static final RabbitMQContainer RABBIT =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management")
        );

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.rabbitmq.host", RABBIT::getHost);
        properties.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        properties.add(
            "spring.rabbitmq.username", RABBIT::getAdminUsername);
        properties.add(
            "spring.rabbitmq.password", RABBIT::getAdminPassword);
    }

    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired RabbitAdmin rabbitAdmin;

    @BeforeEach
    void clearQueue() {
        // Không có consumer nào khác cạnh tranh queue trong test này.
        rabbitAdmin.purgeQueue(QUEUE, false);
    }

    @Test
    void matchingRoutingKeyDeliversMessage() {
        rabbitTemplate.convertAndSend(
            EXCHANGE, "order.created", "ORD-42"
        );

        Message message = rabbitTemplate.receive(QUEUE, 5_000);

        assertNotNull(message);
        assertEquals(
            "ORD-42",
            new String(message.getBody(), StandardCharsets.UTF_8)
        );
    }

    @Test
    void missingBindingReturnsMessageEvenWithPublisherAck()
            throws Exception {
        CorrelationData correlation = new CorrelationData("evt-missing");

        rabbitTemplate.convertAndSend(
            EXCHANGE, "not.bound", "ORD-404", correlation
        );

        CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);

        assertTrue(confirm.isAck(),
            "Publisher ACK chỉ chứng minh broker đã xử lý publish");
        assertNotNull(correlation.getReturn(),
            "mandatory=true phải RETURN khi không queue nào được bind");
        assertEquals(312, correlation.getReturn().getReplyCode());

        // Không message nào được gửi vào queue test qua key not.bound.
        assertNull(rabbitTemplate.receive(QUEUE, 300));
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(Topology.class)
    static class TestApp {}

    @Configuration(proxyBeanMethods = false)
    static class Topology {
        @Bean
        Declarables testingTopology() {
            DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
            Queue queue = QueueBuilder.durable(QUEUE).build();
            return new Declarables(
                exchange,
                queue,
                BindingBuilder.bind(queue).to(exchange)
                    .with("order.created")
            );
        }
    }
}
~~~

**Test đang chứng minh hai sự kiện độc lập:** key đúng đưa được body đến queue thực; key không có binding với `mandatory=true` phát `RETURN 312 NO_ROUTE` **dù publisher nhận ACK**. Đây là hành vi từ broker; Mockito không thể chứng minh.

**Giải thích cấu hình:**

- `@Container` dùng RabbitMQ thật với port được ánh xạ động; đừng hard-code `localhost:5672` trong test.
- `@DynamicPropertySource` cấp host, port và credentials cho Spring Boot. Nó phù hợp khi không dùng `@ServiceConnection`; **không** cấu hình song song cả hai cho một connection nếu không hiểu mức ưu tiên.
- `@EnableAutoConfiguration` và bean `Declarables` cho Spring Boot tự tạo `RabbitTemplate`, `RabbitAdmin` và khai báo topology khi có connection.
- `@BeforeEach` purge queue **với `noWait=false`** để giảm test isolation problems; purge chỉ dùng trong vhost/container test, không gọi trên queue production.
- `receive(QUEUE, timeout)` là polling có timeout hữu hạn, không cần `Thread.sleep`. Vì không có consumer khác, nó lấy đúng message đã publish trong test này.
- `CorrelationData.getFuture()` đợi broker publisher confirm và `getReturn()` quan sát unroutable message. Spring AMQP bảo đảm property return được đặt trước khi confirm future hoàn tất khi cả confirms/returns được bật.
- `rabbitmq:4.1-management` là tag ví dụ; nên **pin tag hoặc image digest** đã kiểm tra trên CI, và thêm test riêng cho broker version production.

**Lưu ý:** Code ví dụ dùng Spring Boot 4.2, Spring AMQP 4.x, Testcontainers 2.x. Nếu đang dùng Boot 3.5, đổi RabbitMQ starter và version/module/import của Testcontainers theo bảng ở trên; không copy mọi dependency/import trực tiếp sang nhánh khác.

### 6.3. Một cách kết nối ngắn hơn: @ServiceConnection

Nếu dự án Spring Boot đã có test dependency `spring-boot-testcontainers`, có thể gắn `@ServiceConnection` vào `RabbitMQContainer`:

~~~java
@Container
@ServiceConnection
static final RabbitMQContainer rabbit =
    new RabbitMQContainer(
        DockerImageName.parse("rabbitmq:4.1-management")
    );
~~~

Khi đó Boot tạo RabbitMQ connection details từ container và có thể bỏ `@DynamicPropertySource` ở ví dụ trên. Cần dependency `spring-boot-testcontainers` (test scope) và import annotation `org.springframework.boot.testcontainers.service.connection.ServiceConnection`. **Đây là biến thể**, không thêm vào cùng class đang dùng `@DynamicPropertySource` nếu không có lý do cụ thể.

Với Spring Boot test context cache, JUnit extension có thể stop container khi test class kết thúc trong khi context vẫn bị reuse. Nếu nhiều test class dùng chung context/container, cân nhắc quản lý container như Spring bean hoặc dùng `@ImportTestcontainers` để vòng đời phù hợp. Đừng coi việc bật reusable containers toàn cục là giải pháp mặc định cho isolation của CI.

## 7. Test consumer ACK, retry và DLQ trên broker thật

Test routing ở trên **chưa** chứng minh consumer ACK/NACK. Để test đường nhận, cần một suite riêng có `@RabbitListener` và queue riêng biệt:

~~~text
test.orders.input.q
    ├── event hợp lệ
    │     └── listener ghi kết quả → AUTO ACK
    └── event sai schema
          └── listener throw AmqpRejectAndDontRequeueException
                └── broker reject(requeue=false)
                      └── test.orders.dlx → test.orders.dlq
~~~

### 7.1. Topology riêng cho failure test

~~~java
@Bean
Declarables failureTopology() {
    DirectExchange source =
        new DirectExchange("test.orders.input.x", true, false);
    DirectExchange dlx =
        new DirectExchange("test.orders.dlx", true, false);
    Queue input = QueueBuilder.durable("test.orders.input.q")
        .deadLetterExchange("test.orders.dlx")
        .deadLetterRoutingKey("order.invalid")
        .build();
    Queue dlq = QueueBuilder.durable("test.orders.dlq").build();

    return new Declarables(
        source, dlx, input, dlq,
        BindingBuilder.bind(input).to(source).with("order.created"),
        BindingBuilder.bind(dlq).to(dlx).with("order.invalid")
    );
}
~~~

Đoạn trên là một bean method đặt trong `@Configuration` và đã lược imports để tập trung vào topology. Khi cần test failure, thêm vào một test app/context riêng, không đưa listener vào suite `RabbitRoutingIT` vì sẽ làm test `receive` bị tranh message.

### 7.2. Listener được kiểm tra

~~~java
@RabbitListener(
    queues = "test.orders.input.q",
    ackMode = "AUTO"
)
public void onOrderCreated(String body) {
    if (body.startsWith("invalid:")) {
        throw new AmqpRejectAndDontRequeueException(
            "Permanent validation error"
        );
    }
    orderService.recordIfNew(body); // thao tác idempotent
    // Chỉ return khi business handling đã hoàn tất.
}
~~~

`orderService.recordIfNew` là interface nghiệp vụ giả định để minh họa; mock/DB test cho nó thuộc lớp unit hoặc system integration. Với `AUTO`, container ACK sau khi method thành công. Nếu lỗi vĩnh viễn bị ném thành `AmqpRejectAndDontRequeueException`, container thường reject không requeue và broker đưa vào DLQ nếu topology đúng.

### 7.3. Các assertion cần thực hiện

| Trường hợp | Publish | Assert từ broker/consumer |
| --- | --- | --- |
| Hợp lệ | `"ORD-42"` | Business handler gọi một lần; queue không giữ unacked sau khi ổn định |
| Poison message | `"invalid:missing-id"` | Message được đưa vào `test.orders.dlq`; `x-death.reason=rejected`; không requeue vô hạn |
| Lỗi tạm thời | Dependency ném lỗi trong vài lượt đầu | Retry đúng giới hạn, cuối cùng ACK nếu phục hồi; nếu exhausted thì reject/parking theo policy |
| ACK sau DB commit bị mất | Cố ngắt connection trong môi trường test | Có thể redelivery; business effect không trùng nhờ `eventId` |
| Manual ACK sai | Dùng tag sai hoặc ACK hai lần trong suite an toàn | Channel lỗi `unknown delivery tag`; đây là negative test riêng, không trộn happy-path suite |

**Đồng bộ test bất đồng bộ:** nên dùng `CountDownLatch` hoặc Awaitility với timeout. Đừng thay bằng `Thread.sleep(2000)` rồi hy vọng callback luôn chạy xong. Cần timeout đủ cho container startup/CI nhưng hữu hạn để test lỗi không bị treo.

Ví dụ một unit/integration assertion kiểm tra callback được gọi:

~~~java
CountDownLatch handled = new CountDownLatch(1);
// Test double / spy của business service sẽ countDown() khi được gọi.
assertTrue(handled.await(10, TimeUnit.SECONDS));
~~~

Với DLQ, test có thể dùng `rabbitTemplate.receive(DLQ, timeout)` **khi không có consumer nào lấy DLQ**. Kiểm tra raw `x-death` headers sau khi đọc; tránh để test poll hai lần và vô tình xác nhận/xóa message lần đầu. Nếu dùng `RabbitListenerTestHarness` của Spring AMQP, chú ý listener phải có `id` để hỗ trợ spy/advice; không nên dùng `Thread.sleep` hoặc spy cuối cùng của một method `final`.

## 8. Test hợp đồng riêng cho publisher và consumer

Trong đội nhiều microservice, cần hai luồng độc lập:

**Producer-side verification:** gọi phương thức phát `OrderCreated` và xác minh message có body, headers, destination theo hợp đồng đã công bố. Có thể dùng test adapter/contract verifier mà không cần broker, miễn là bắt được message thực từ serializer của producer.

**Consumer-side verification:** đưa **golden message từ producer đã phát hành** vào converter/handler của consumer, kiểm tra mapping và hành vi với `schemaVersion` cũ/chưa hỗ trợ. Có thể dùng message stub hoặc một RabbitMQ test broker để đi qua listener thực.

~~~mermaid
flowchart LR
    CONTRACT["Contract v1<br/>schema + headers + destination"]
    P["Producer candidate"] -->|wire message| PV["Producer contract verification"]
    PV --> CONTRACT
    CONTRACT --> CV["Consumer contract verification"]
    CV --> CS["Consumer released/candidate"]
    PV --> IT["Broker integration<br/>routing + ACK"]
    CV --> IT
~~~

### Phân biệt với test hai service chạy cùng lúc

Chạy producer vNext cùng consumer vNext rồi đều pass **chưa đủ** cho rolling deployment. Trong quá trình deploy, producer mới có thể gửi khi consumer cũ vẫn chạy và queue còn message từ phiên bản cũ. Tối thiểu cần **ma trận tương thích chéo**:

| Producer | Consumer | Cần test? | Vì sao |
| --- | --- | --- | --- |
| v1 | v1 | Có | Baseline |
| v2 | v2 | Có | Chức năng mới |
| v2 | v1 | **Có** | Rolling deploy: producer nâng trước |
| v1 | v2 | **Có** | Queue backlog chứa message cũ |

Đối với thay đổi lớn không tương thích, phải nâng version schema/event type hoặc routing destination theo kế hoạch thay vì cố cho consumer cũ hiểu payload mới.

## 9. Kiểm thử quorum queue, retry và failover cần môi trường khác

Một `RabbitMQContainer` đơn node là broker thật, nhưng **không phải RabbitMQ cluster**. Nó đủ để kiểm tra:

- Routing, basic.consume, confirm/return, ACK/NACK, dead-letter trên một node.
- Các lỗi khai báo exchange/queue/binding.
- Một phần semantics quorum queue nếu queue được tạo hợp lệ trên node thử nghiệm.

Nó **không** chứng minh:

- Leader election khi node bị mất.
- Quorum còn đủ khi một replica mất.
- Replication trong cluster nhiều node đã hoàn tất đúng.
- Mạng phân vùng, mất quorum, failover publisher/consumer, recovery khi node khác được chọn.

Muốn xác minh những hành vi này cần **cluster Testcontainers nhiều node hoặc môi trường broker test riêng**, với cookie/Erlang distribution, hostname, stream/quorum policies, persistent storage và công cụ fault injection được cấu hình giống production. Các kịch bản phá node nên chạy ở job **nightly/staging**, không trong mọi unit-test PR.

### Cẩn thận với retry hai lớp

RabbitMQ và Spring có thể đồng thời retry:

1. Retry **trong Spring listener** (cùng delivery, nhiều lần gọi business handler).
2. NACK `requeue=true` từ consumer làm broker **giao lại delivery**.
3. DLQ/TTL/re-publish trở lại queue nguồn.
4. Publisher gửi lại vì confirm không rõ.

Nếu test chỉ đếm số lần handler log “failed” mà không phân biệt bốn lớp, kết luận về `maxAttempts` hoặc quorum delivery limit có thể sai. Phải log/đo **eventId**, message ID, `redelivered`, `x-delivery-count`/`x-death` phù hợp và số lần thực thi business effect.

**Không dùng manual ACK giả trong unit test làm chứng cứ về broker delivery count.** Phần đó cần giao thức thật và, với cluster delivery limit/failover, môi trường nhiều node.

## 10. Tổ chức test suite và CI tránh flaky tests

Một cấu trúc gợi ý:

~~~text
src/test/java/com/example/orders/
├── unit/
│   ├── OrderRoutingTest.java
│   ├── OrderPublisherTest.java
│   └── IdempotentOrderHandlerTest.java
├── contract/
│   ├── OrderCreatedContractTest.java
│   └── JsonCompatibilityTest.java
└── integration/
    ├── RabbitRoutingIT.java
    ├── RabbitConfirmReturnIT.java
    ├── RabbitListenerAckIT.java
    └── RabbitDeadLetterIT.java
~~~

Ở đây tên file là **gợi ý cấu trúc cho dự án thực hành**, không yêu cầu tạo thêm file trong bài này.

### Chiến lược CI

| Pha | Test | Khi nào chạy | Điều kiện pass |
| --- | --- | --- | --- |
| Fast PR | Unit + contract | Mọi commit/PR | Không sai validation/schema/routing mapping |
| Broker PR | Testcontainers 1 node | Mọi PR nếu CI có runtime, hoặc gate trước merge | Routing/confirm/ACK/DLX thực sự đúng |
| Nightly / release | Full integration + cluster/fault injection | Hằng đêm, trước release | Quorum/recovery, idempotency và loss window phù hợp SLO |
| Staging | E2E producer + broker + consumer + DB | Trước production | Business effect, tương thích và observability |

### Bảy quy tắc để test ổn định

1. **Pin broker image/version** (tốt nhất digest nếu CI nghiêm ngặt). Không dùng ngẫu nhiên `latest` vì semantics có thể thay đổi sau update.
2. **Tài nguyên độc lập:** mỗi suite có exchange/queue prefix hoặc vhost riêng, tránh nhiều test song song purge/consume cùng queue.
3. **Không chạy consumer cạnh tranh** khi test muốn `receive` đúng message. Nếu cần listener, dùng queue khác và kiểm tra handler callback thay vì vừa listener vừa polling cùng queue.
4. **Không ngủ cố định:** dùng `CountDownLatch`, Awaitility hoặc `receive(queue, timeout)` hữu hạn. Log timeout và trạng thái broker khi thất bại.
5. **Chỉ assert điều được bảo đảm:** không kỳ vọng confirm luôn theo thứ tự, không kỳ vọng một publish được ACK là đã xử lý xong ở consumer.
6. **Giữ container lifecycle phù hợp Spring context cache**; tránh reuse context trỏ vào container đã stop. Không bật reusable containers để che lỗi resource isolation.
7. **Không thử restart/kill broker trên queue dùng chung** với đồng nghiệp hoặc production. Fault injection chỉ trong môi trường chủ đích, có cleanup.

### Quản lý dữ liệu thử nghiệm

- Tạo `eventId` riêng cho mỗi test; không dùng ID chung giữa hai test chạy song song.
- Purge queue giữa test **chỉ khi chắc chắn không có consumer và producer khác**; purge trên queue production là thao tác mất dữ liệu.
- Với test retry và DLQ, tránh thao tác “get message” từ Management UI làm mất message trước khi assertion.
- Khi test lỗi `PRECONDITION_FAILED` do redeclare khác attributes, tạo channel/connection dành riêng để không phá session dùng cho test khác.
- Ghi broker version, Spring AMQP/Java client version và container logs khi test thất bại để truy vết thay đổi.

## 11. Những khẳng định test xanh không chứng minh được

| Test xanh | **Chưa** chứng minh |
| --- | --- |
| `verify(rabbitTemplate).convertAndSend(...)` pass | Exchange tồn tại, binding đúng, broker nhận message |
| JSON Schema contract pass | Message được route đến queue hoặc consumer đã ACK |
| `rabbitTemplate.receive(...)` trả body đúng | Publisher confirm được bật, consumer nghiệp vụ đã commit database |
| Publisher `confirm.isAck()` | Message không bị return hoặc đã có consumer xử lý |
| Không thấy `redelivered=true` ở một lần test | Không thể xảy ra duplicate khi mất connection |
| Message có `x-death.reason=rejected` | Quy trình replay/DLQ bền vững trong mọi sự cố |
| Một RabbitMQContainer đơn node hoạt động | Quorum có thể sống qua lỗi node/partition |
| Consumer mới đọc event mới tốt | Consumer cũ vẫn đọc được event producer mới gửi |

Đây là lý do phải đặt **mệnh đề cần chứng minh** trước khi chọn cấp test.

## 12. Bài thực hành theo từng cấp

### Lab A — Unit (không broker)

1. Tạo `OrderCreated`, `OrderRouting` và `OrderPublisher` như phần 4.
2. Viết test hợp lệ, `orderId` rỗng, `eventId` rỗng và `schemaVersion` chưa hỗ trợ.
3. Mock `RabbitTemplate` và xác nhận exchange/routing key/object chính xác.
4. Thêm một idempotency service với một repository giả; gửi cùng `eventId` hai lần và xác nhận chỉ có một business effect.

**Pass:** không cần Docker; các test chạy nhanh và không phụ thuộc mạng.

### Lab B — Contract (không broker)

1. Ghim mẫu JSON `OrderCreated v1` và liệt kê required fields, types, content type và destination.
2. Xác minh producer tạo body thỏa hợp đồng.
3. Xác minh consumer hiện tại giải mã được **golden message từ phiên bản trước**.
4. Thêm trường `sourceSystem` tùy chọn trong version 2; test consumer v1 có đọc được không. Nếu không, chọn chiến lược nâng cấp/phiên bản message.
5. Đổi `orderId` thành number để tạo breaking change có chủ đích; test phải fail.

**Pass:** hợp đồng giữa hai dịch vụ được kiểm chứng độc lập, không chỉ dùng chung class DTO ở cùng repo.

### Lab C — Broker thật

1. Khởi động `RabbitRoutingIT` với Testcontainers và xác nhận message đúng key đến queue.
2. Gửi key không có binding với `mandatory=true`; xác nhận **`RETURN 312 NO_ROUTE` và publisher ACK** cùng tồn tại.
3. Dùng suite riêng tạo DLX/DLQ. Cho listener reject message invalid không requeue và kiểm tra `x-death.reason=rejected`.
4. Mô phỏng listener xử lý thành công nhưng ACK thất lạc; xác minh idempotency cho `eventId`.
5. Tạo queue quorum trong môi trường test phù hợp và kiểm tra queue type, nhưng **không tuyên bố đã kiểm tra failover** nếu chỉ có một node.

**Pass:** assertion dựa trên broker thật, có timeout, không tiêu thụ message trong một test bằng hai consumer cạnh tranh.

### Lab D — Cluster / staging

1. Chuẩn bị cụm tối thiểu ba node **dành riêng cho test**; tạo quorum queue với số replica phù hợp.
2. Gửi message persistent có publisher confirm, xử lý bằng consumer manual ACK.
3. Làm lỗi một follower rồi kiểm tra cluster vẫn hoạt động nếu còn quorum.
4. Kiểm tra leader failover, recovery, duplicate delivery, metrics và DLQ theo phiên bản broker thực tế.
5. Thực hiện lại khi mất quorum để hiểu giới hạn, sau đó khôi phục node theo quy trình.

**Pass:** kết luận dựa trên node roles/quorum thật, broker logs và dữ liệu end-to-end; không dựa chỉ vào một Testcontainers container.

## 13. Tài liệu tham khảo

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `@RabbitListenerTest`, `RabbitListenerTestHarness`, `@RabbitAvailable` và test support.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData.getFuture()`, `getReturn()`, confirms và returns.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, `@DynamicPropertySource`, context cache và vòng đời container.
- [Testcontainers Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): phiên bản/module RabbitMQ và cách khởi chạy broker.
- [Testcontainers — JUnit 5 Quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/): `@Testcontainers`, `@Container`, dependencies.
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html): nạp thông tin kết nối container động vào Spring context.
- [Spring Cloud Contract — Messaging](https://docs.spring.io/spring-cloud-contract/reference/project-features-messaging.html): messaging contracts, producer verification, consumer stubs.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): bảo đảm riêng của consumer ACK và publisher confirm.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): mất kết nối, republish và duplicate.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers) và [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): mandatory returns và dead-letter reliability.

> **Ghi nhớ:** **Unit test** chứng minh logic và lời gọi của ứng dụng; **contract test** chứng minh producer và consumer hiểu cùng wire message; **broker integration test** chứng minh RabbitMQ thực sự định tuyến, xác nhận, ACK/NACK và dead-letter. Khi cần chứng minh quorum/failover, phải mở rộng test sang **cluster nhiều node**. Một test xanh chỉ có giá trị trong phạm vi hành vi mà nó thực sự quan sát.
