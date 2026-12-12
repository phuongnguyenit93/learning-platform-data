# Phân biệt hợp đồng payload với kiểm thử Kafka hoặc RabbitMQ

Một Pact message contract test có thể xanh trong khi ứng dụng thực tế không nhận được thông điệp nào. Ngược lại, một bài integration test có thể xác nhận Kafka đã chuyển được message từ topic sang consumer nhưng vẫn bỏ lọt việc producer đổi trường `orderId` thành `id`, khiến consumer không giải mã được dữ liệu. Đây không phải mâu thuẫn: **hợp đồng payload** và **kiểm thử hệ thống truyền tải thông điệp** trả lời hai nhóm câu hỏi khác nhau.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, bài thuộc chương **Pact thông điệp**. Trọng tâm là Pact JVM trên Java/Spring, sự tương thích giữa message consumer và message provider, cùng giới hạn của Pact khi hệ thống dùng Kafka hoặc RabbitMQ. Bài cũng liên hệ Pact Broker, quản lý version, cô lập môi trường, Spring Cloud Contract và phân chia các lớp kiểm thử trong CI/CD.

**Ý chính:** Pact message test bảo vệ **nội dung thông điệp và metadata được khai báo** mà hai ứng dụng thỏa thuận. Nó không tự chứng minh broker đang hoạt động, ứng dụng publish đúng topic/exchange, consumer subscribe đúng queue, hay retry/acknowledgement được xử lý chính xác.

## 1. Ba câu hỏi cần tách ngay từ đầu

Hãy xem một luồng bất đồng bộ:

```mermaid
flowchart LR
    A[Order Service] -->|Tạo event| B[Serializer / Publisher]
    B -->|Publish| C[Kafka topic hoặc RabbitMQ exchange]
    C -->|Deliver| D[Consumer adapter / Listener]
    D -->|Deserialize + validate| E[Billing application service]
```

Ở đây có ba nhóm bằng chứng khác nhau:

1. **Payload contract:** `Order Service` phát một `order.created` event có field, type, ý nghĩa và metadata mà `Billing Service` yêu cầu không? Consumer có đọc được payload mẫu đúng hợp đồng không?
2. **Transport integration:** `Order Service` có đưa bytes vào đúng topic/exchange và `Billing Service` có nhận được bytes qua topic/queue đúng cấu hình, serializer và binding không?
3. **Delivery behavior:** khi message bị lặp, bị lỗi, bị trễ, mất kết nối hoặc consumer restart, hệ thống có retry, acknowledge, deduplicate, giữ thứ tự cần thiết và dùng DLQ đúng không?

Một Pact message test thường tập trung vào **câu 1**. Các bài kiểm thử Kafka/RabbitMQ và integration/E2E bổ sung giúp chứng minh **câu 2 và câu 3**.

### 1.1. Ma trận trách nhiệm

| Điều cần xác minh | Pact message contract | Kafka/RabbitMQ integration |
|---|---|---|
| JSON có `orderId` và `total.currency` đúng type | Có, nếu khai báo matcher | Có thể kiểm tra thêm |
| Consumer deserialize/handle payload theo contract | Có, nếu test gọi code consumer thực | Có thể kiểm tra qua listener |
| Provider sinh payload phù hợp pact | Có, nếu provider verifier gọi đường sinh message thật | Có thể kiểm tra sau publish |
| Publish vào đúng Kafka topic | Không tự chứng minh | Có |
| Kafka message key/partition và consumer group | Không tự chứng minh | Có |
| RabbitMQ exchange/routing key/queue binding | Không tự chứng minh | Có |
| RabbitMQ ack/nack, requeue và DLQ | Không tự chứng minh | Có |
| Timeout, redelivery, retries, offset commit | Không tự chứng minh | Có |
| Hoạt động khi broker restart | Không | Integration/resilience test |
| Tương thích giữa các version ứng dụng | Có, với pact và verification results được quản lý đúng | Bổ trợ nhưng không thay ma trận phiên bản |

**Pact không phải bản thay thế cho Kafka hoặc RabbitMQ.** Một bài Pact message verification có thể không khởi động broker nào, và đó là thiết kế có chủ đích chứ không phải thiếu sót, nếu mục tiêu chỉ là payload.

## 2. Message contract định nghĩa cái gì?

Thông điệp trong hệ thống thường gồm hai lớp:

- **Payload:** bytes mà ứng dụng truyền, có thể biểu diễn JSON, Avro, Protobuf, XML hoặc định dạng riêng.
- **Envelope/metadata:** headers, content type, type, correlation ID, routing information, timestamp, key hoặc các thuộc tính do broker/framework quản lý.

Tuy nhiên, *không phải mọi thuộc tính envelope đều là pact metadata*, và không phải mọi transport header tự động đi vào pact. Pact chỉ so khớp phần **nội dung và metadata đã khai báo trong interaction**, theo khả năng của Pact specification và bộ thư viện được sử dụng.

Ví dụ ý nghĩa nghiệp vụ mà consumer cần:

```json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "schemaVersion": 1,
  "occurredAt": "2026-12-12T03:00:00Z",
  "order": {
    "orderId": "ORD-42",
    "customerId": "CUS-42",
    "total": {
      "amount": 250000,
      "currency": "VND"
    }
  }
}
```

Payload này mô tả **đơn hàng nào, tổng tiền bao nhiêu và loại event gì**. Nó không tự nêu:

- Kafka topic là `orders.events.v1` hay `orders.events.v2`.
- Kafka record key có phải `ORD-42` không.
- RabbitMQ exchange `orders.events` có binding sang queue `billing.order-created` không.
- Message đã được ack chưa.
- Consumer có được cấp quyền đọc topic/queue không.

Những điều đó thuộc **cấu hình và hành vi transport**, trừ phần nào được đưa thành **metadata có chủ đích** và được kiểm tra bằng công cụ phù hợp.

## 3. Ví dụ xuyên suốt: Order Service và Billing Service

Giả định:

- **Provider (message producer):** `order-service` phát `order.created` khi đơn hàng đã lưu thành công.
- **Consumer:** `billing-service` nhận event để tạo bản ghi thanh toán.
- **Định dạng:** JSON UTF-8.
- **Kênh vận chuyển triển khai:** Kafka; một hệ thống khác có thể dùng RabbitMQ cho cùng nghĩa payload.
- **Giới hạn hợp đồng:** billing cần `eventType`, `schemaVersion`, `eventId`, `order.orderId` và `order.total`; nó không dùng thông tin quản trị nội bộ của order.

Một record Java để biểu diễn payload:

```java
record OrderCreated(
    String eventId,
    String eventType,
    int schemaVersion,
    Instant occurredAt,
    OrderData order
) {}

record OrderData(
    String orderId,
    String customerId,
    Money total
) {}

record Money(
    BigDecimal amount,
    String currency
) {}
```

Spring/Jackson phải được cấu hình hỗ trợ `Instant` và JSON number cho `BigDecimal`. Trong Spring Boot, cấu hình Jackson và các module thực tế của project quyết định bytes trên wire; không giả định mọi `new ObjectMapper()` có sẵn hỗ trợ ngày giờ như mapper production.

### 3.1. Quy tắc hợp đồng theo field

| Đường dẫn | Ràng buộc minh họa | Lý do |
|---|---|---|
| `$.eventType` | Chính xác `order.created` | Consumer dispatch theo loại event |
| `$.schemaVersion` | Chính xác `1` | Định dạng được consumer hỗ trợ |
| `$.eventId` | Chuỗi theo format ổn định | Consumer dùng để deduplicate |
| `$.occurredAt` | Timestamp ISO-8601 parse được | Consumer cần thời điểm phát sinh |
| `$.order.orderId` | Chuỗi không rỗng/định dạng đã quy định | Business key |
| `$.order.total.amount` | JSON number | Dùng tính tiền |
| `$.order.total.currency` | `VND` theo kịch bản này | Tránh hiểu sai đơn vị |
| `$.order.customerId` | Theo nhu cầu thực của billing | Liên kết khách |
| `$.producerBuild` | Không dùng | Không đưa vào pact nếu chỉ để debug |

Các điều kiện như **`amount > 0`** không tự được đảm bảo bởi matcher kiểu `numberType`. Nếu đây là invariant nghiệp vụ, hãy thiết kế validator/unit/integration test bổ sung hoặc matcher có khả năng diễn đạt đúng quy tắc được hỗ trợ.

### 3.2. Contract không phải bản sao toàn bộ event DTO

Provider có thể thêm:

```json
{
  "producerBuild": "ab12cd",
  "order": {
    "marketingTags": ["priority"]
  }
}
```

Nếu billing không đọc các trường mới, một hợp đồng chỉ yêu cầu tập field cần thiết giúp hệ thống mở rộng mà không tạo phụ thuộc giả. Với matching JSON response/message của Pact, quy tắc extra keys phụ thuộc loại interaction, specification và matching rules; hãy kiểm tra bộ Pact JVM ghim thay vì giả định mọi payload đều được so khớp như object đóng.

Mặt khác, nếu một field từng bắt buộc biến mất hoặc đổi type, provider verification cần bắt được lỗi. Đừng đổi matcher sang “bất cứ object nào” chỉ để cho event mới pass.

## 4. Cấu trúc một Pact asynchronous message interaction

Với HTTP Pact, consumer test thường nói **request nào sẽ gửi** và **response nào sẽ nhận**. Với asynchronous message Pact, consumer test mô tả **message nào nó mong nhận**, rồi thử khả năng tiêu thụ nội dung mẫu.

Một interaction có thể mang:

```text
Provider: order-service
Consumer: billing-service
Provider state: order ORD-42 has been created
Description: an order.created event for billing
Contents: JSON event payload
Metadata: content type và các key có thỏa thuận
Matching rules: field, type, regex, cấu trúc object/array
```

**Provider state** ở message Pact có ý nghĩa tương tự HTTP Pact: chuẩn bị trạng thái giúp provider sinh một thông điệp hợp lệ. Nó không làm broker deliver message và không tự khởi động listener.

### 4.1. Pact specification và API phụ thuộc phiên bản

Pact JVM có các API cho message pact, ví dụ `MessagePactBuilder` ở một số dòng và các API asynchronous message của Pact specification V4 ở những dòng hỗ trợ. Không trộn mẫu DSL từ Pact JVM version khác. Khi áp dụng vào project, cần đồng bộ:

- Pact JVM consumer/provider modules và JUnit extension.
- Pact specification thực sự được sinh (V3/V4, interaction type).
- Cách khai báo content type/metadata.
- Cách provider verification cung cấp bytes và metadata.
- Cách publish và chọn pact từ Pact Broker.

Không suy rằng “Pact JVM 4.x” đồng nghĩa mọi tương tác đều được sinh theo Pact specification V4.

## 5. Consumer test: kiểm tra chính code đọc payload

Một message Pact test tốt phải gọi **consumer decoder/handler thật**, không chỉ so sánh hai JSON string trong code test.

Ví dụ adapter thuần Java, độc lập broker:

```java
final class OrderCreatedHandler {
    private final BillingApplicationService billing;
    private final ObjectMapper mapper;

    OrderCreatedHandler(
            BillingApplicationService billing,
            ObjectMapper mapper) {
        this.billing = billing;
        this.mapper = mapper;
    }

    void consume(byte[] jsonPayload) throws IOException {
        OrderCreated event =
            mapper.readValue(jsonPayload, OrderCreated.class);

        if (!"order.created".equals(event.eventType())) {
            throw new IllegalArgumentException(
                "Unsupported event: " + event.eventType()
            );
        }

        if (event.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                "Unsupported schema version"
            );
        }

        billing.recordOrder(
            event.eventId(),
            event.order().orderId(),
            event.order().total().amount(),
            event.order().total().currency()
        );
    }
}
```

`BillingApplicationService` là interface của hệ thống ví dụ. Ở production, handler còn cần null validation, logging an toàn, retry/idempotency và cách phân loại lỗi deserialization. Ví dụ trên tập trung vào đường đi **bytes → Jackson → event → application service**.

Điểm quan trọng là **bài Pact consumer test truyền bytes của message đã được Pact tạo từ interaction** vào `OrderCreatedHandler`, thay vì tự dựng một object `OrderCreated` bỏ qua serializer.

### 5.1. Pact DSL minh họa message

Một mẫu định nghĩa Pact message ở dòng Pact JVM có `MessagePactBuilder`:

```java
@Pact(consumer = "billing-service")
MessagePact orderCreatedPact(MessagePactBuilder builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher(
            "eventId",
            "^evt-[0-9]+$",
            "evt-1001"
        )
        .stringValue("eventType", "order.created")
        .integerValue("schemaVersion", 1)
        .stringType(
            "occurredAt",
            "2026-12-12T03:00:00Z"
        )
        .object("order")
            .stringValue("orderId", "ORD-42")
            .stringValue("customerId", "CUS-42")
            .object("total")
                .numberType("amount", 250000)
                .stringValue("currency", "VND")
            .closeObject()
        .closeObject();

    return builder
        .given("order ORD-42 has been created")
        .expectsToReceive("an order.created event for billing")
        .withMetadata(Map.of(
            "contentType", "application/json"
        ))
        .withContent(body)
        .toPact();
}
```

**Ghi chú áp dụng:** đây là mẫu DSL để giải thích interaction, không phải cam kết mọi phiên bản Pact JVM/JUnit có cùng import, overload hoặc cách mang metadata. Kiểm tra tài liệu tương ứng version của `MessagePactBuilder`, `PactDslJsonBody` và `MessagePact`; Pact specification và API V4 có thể dùng dạng builder khác.

Mẫu này bảo vệ những field có ý nghĩa nhưng có một điểm cần cân nhắc: `stringType("occurredAt")` chỉ xác minh đó là **chuỗi**, không đảm bảo timestamp parse được. Cần regex/format matcher thích hợp hoặc test parsing trong code consumer. Các matcher số cũng không tự đảm bảo tiền dương.

### 5.2. Bài test gọi handler với payload mẫu

Tùy Pact JVM version, JUnit extension có thể cung cấp message object hoặc tập message tạo từ interaction. Ví dụ **luồng kiểm tra minh họa**:

```java
@Test
@PactTestFor(pactMethod = "orderCreatedPact")
void billingCanConsumeOrderCreated(
        List<Message> messages) throws Exception {

    byte[] payload =
        messages.get(0).getContents().getValue();

    BillingApplicationService billing =
        mock(BillingApplicationService.class);

    OrderCreatedHandler handler = new OrderCreatedHandler(
        billing,
        applicationObjectMapper
    );

    handler.consume(payload);

    verify(billing).recordOrder(
        "evt-1001",
        "ORD-42",
        new BigDecimal("250000"),
        "VND"
    );
}
```

Tên type `Message`, phương thức lấy payload và injection vào test tùy Pact JVM/JUnit 5 version; ví dụ cần đối chiếu tài liệu versioned trước khi copy. `applicationObjectMapper` là mapper production hoặc cấu hình tương đương; giả định được tạo trong test setup.

Từ bài test này có thể kết luận **billing đọc được payload hợp contract và chuyển dữ liệu cho application service**. Không thể kết luận `@KafkaListener` đã subscribe đúng topic hoặc `@RabbitListener` đã ack message. Hai điều đó nằm ngoài đường đi test ở trên.

### 5.3. Consumer test cần thực sự đi qua decoder nào?

Nếu application thực tế nhận `OrderCreated` DTO do Spring Kafka deserializer chuyển đổi sẵn, còn test gọi thẳng `handle(OrderCreated)`, nó chưa kiểm tra chuyện đọc bytes JSON. Có thể chọn:

- Chuyển logic decode về adapter do ứng dụng sở hữu để Pact test gọi trực tiếp.
- Bổ sung integration test cấu hình Spring Kafka/RabbitMQ converter thật.
- Kiểm tra serializer/deserializer trong unit test riêng khi dùng Avro/Protobuf.

Không mô tả `handle(dto)` như bằng chứng rằng JSON wire format đã tương thích nếu quá trình decode bị bỏ qua.

## 6. Provider verification: kiểm tra bytes producer tạo ra

Consumer test sinh pact chưa chứng minh `order-service` thực sự có thể tạo event theo yêu cầu. Provider verification phải dùng **đường sinh payload thuộc production code**, ví dụ một serializer/factory được publisher thật gọi.

Thiết kế đơn giản:

```java
@Service
class OrderEventEncoder {
    private final ObjectMapper mapper;

    OrderEventEncoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    byte[] encode(OrderCreated event)
            throws JsonProcessingException {
        return mapper.writeValueAsBytes(event);
    }
}
```

Producer thật có thể dùng `OrderEventEncoder.encode(...)` trước khi gọi KafkaTemplate hoặc RabbitTemplate.

Provider verification mang tính định hướng:

```java
@Provider("order-service")
@PactFolder("pacts")
class OrderMessagePactProviderTest {

    @Autowired
    OrderEventEncoder encoder;

    @Autowired
    OrderContractFixtures fixtures;

    @State("order ORD-42 has been created")
    void existingOrder() {
        fixtures.prepareCreatedOrder("ORD-42");
    }

    @PactVerifyProvider("an order.created event for billing")
    byte[] produceMessageForVerification()
            throws JsonProcessingException {
        OrderCreated event =
            fixtures.toOrderCreated("ORD-42");

        return encoder.encode(event);
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Ở dự án Spring thực tế, thêm Spring test context cần thiết và dependencies; chữ ký `@PactVerifyProvider`, cách trả bytes hoặc `MessageAndMetadata`, phương thức gắn metadata và provider state injection phải tuân thủ Pact JVM version tương ứng. Đặc biệt, nếu pact yêu cầu metadata, provider phải trả metadata đúng qua API hỗ trợ, không chỉ trả `byte[]` rồi kỳ vọng verifier tự sinh header.

**Điều test thực sự bảo vệ:** một event được tạo từ dữ liệu provider và serialize bằng code production có nội dung phù hợp với message pact. **Điều chưa được bảo vệ:** publisher có gọi `KafkaTemplate.send(...)`/`RabbitTemplate.convertAndSend(...)` đúng destination, có transaction/outbox hay không.

### 6.1. Một test xanh giả rất phổ biến

```java
@PactVerifyProvider("an order.created event for billing")
String fakeProviderMessage() {
    return """
        {"eventType":"order.created",
         "schemaVersion":1,
         "order":{"orderId":"ORD-42"}}
        """;
}
```

Nếu method chỉ trả JSON viết tay, verifier có thể xanh dù producer thật tạo `"order_id"` thay vì `"orderId"`. Hãy dùng **serializer/factory do publisher production dùng**, đồng thời giữ provider state và fixture có ý nghĩa.

### 6.2. Không mock toàn bộ producer behavior

Có thể thay hệ thống upstream sau `order-service` để tạo data state ổn định. Nhưng nếu test thay chính hàm biến domain event thành JSON bằng stub trả bytes “đẹp”, việc verification không còn kiểm tra lời hứa của producer. Cần ghi rõ boundary và thêm test bổ sung cho phần đã thay.

## 7. Metadata Pact khác Kafka headers và RabbitMQ properties

Một số metadata có ý nghĩa ở cả message và transport nhưng không phải lúc nào được ánh xạ tự động.

| Thông tin | Pact message metadata | Kafka | RabbitMQ |
|---|---|---|---|
| Content type | Có thể khai báo trong pact | Header hoặc serde/config tùy hệ thống | Message property `contentType` |
| Event type | Có thể khai báo hoặc đưa vào payload | Header hoặc field trong value | Header/property hoặc field trong body |
| Correlation ID | Có thể làm contract nếu consumer cần | Record header | Message property/header |
| Aggregate/order ID | Thường trong payload | Có thể đồng thời là **record key** | Có thể trong payload/routing logic |
| Destination | Không được chứng minh bằng metadata một mình | Topic | Exchange, queue |
| Routing | Không được chứng minh bằng metadata một mình | Partition, key | Routing key, binding |
| Delivery guarantee | Không phải payload matcher | Producer/consumer config | Ack, confirm, durable queue |
| Ordering | Không thể suy từ một interaction | Partition và consumer processing | Queue/consumer/concurrency constraints |

Nếu Pact nói `contentType=application/json`, điều đó không đồng nghĩa Kafka record luôn mang header `contentType` hoặc RabbitMQ message property luôn được set như vậy. Đây là trách nhiệm **publisher adapter và transport integration tests**.

### 7.1. Định danh sự kiện và Kafka key

`order.orderId` trong payload và Kafka record key `ORD-42` có thể cần trùng nhau để các sự kiện của một order được đưa về cùng partition (với partitioner và cấu hình nhất quán). Một Pact message payload test chỉ kiểm tra `orderId` bên trong JSON, **không chứng minh key Kafka đúng**.

Nên có adapter test kiểm tra publisher gọi KafkaTemplate với key được chọn và integration test qua broker để đánh giá phân vùng/tiêu thụ theo yêu cầu. Nếu quan hệ giữa payload và key là hợp đồng liên ứng dụng, ghi chính sách đó rõ ràng và bảo vệ bằng test phù hợp, không giả định Pact tự suy ra quan hệ.

## 8. Kafka: kiểm thử những phần nằm ngoài payload contract

Kafka là hệ thống log phân tán theo topic và partition. Với cùng một payload đúng, luồng vẫn có thể thất bại vì:

- Producer gửi nhầm `orders.events.v1` thành `orders.audit.v1`.
- Consumer dùng group ID sai hoặc không được gán partition mong đợi.
- Key null làm các event cùng order không có tính phân vùng như thiết kế.
- Producer dùng `StringSerializer` thay vì `ByteArraySerializer` hoặc Avro serializer.
- Consumer auto-commit offset trước khi cập nhật DB thành công.
- Retry/redelivery khiến billing tạo hai bản ghi vì thiếu idempotency.
- ACL/topic retention/configuration chưa đúng với môi trường.

Pact message verification không tự khởi động Kafka broker, không xử lý group coordinator và không chứng minh những tình huống trên.

### 8.1. Một publisher adapter minh họa

```java
@Component
class KafkaOrderEventPublisher {
    private final KafkaTemplate<String, byte[]> kafka;
    private final OrderEventEncoder encoder;
    private final String topic;

    KafkaOrderEventPublisher(
            KafkaTemplate<String, byte[]> kafka,
            OrderEventEncoder encoder,
            @Value("${events.order-created.topic}")
            String topic) {
        this.kafka = kafka;
        this.encoder = encoder;
        this.topic = topic;
    }

    CompletableFuture<SendResult<String, byte[]>> publish(
            OrderCreated event) throws JsonProcessingException {

        byte[] payload = encoder.encode(event);

        return kafka.send(
            topic,
            event.order().orderId(),
            payload
        );
    }
}
```

`KafkaTemplate`, serializer settings và send return type phụ thuộc Spring Kafka version. Ví dụ cho thấy **payload encoder** có thể được Pact provider verification kiểm tra, còn `topic`, record key và delivery là phần adapter Kafka.

Không vì Pact test xanh mà cho rằng `publish(...)` đã được gọi hoặc future của KafkaTemplate hoàn tất thành công. Cần kiểm tra hành vi send, xử lý lỗi và retry ở lớp khác.

### 8.2. Kafka integration test cần làm gì?

Một test tích hợp với Kafka riêng biệt (ví dụ Testcontainers hoặc broker test cô lập) có thể:

1. Khởi động Kafka và tạo topic `orders.events.v1` cho test.
2. Khởi động producer/consumer adapters thực với đúng serializer.
3. Publish event thông qua application service hoặc publisher production.
4. Đọc record từ topic và assert đúng topic, record key, headers và bytes/decode.
5. Để `@KafkaListener` xử lý, rồi assert billing DB được cập nhật.
6. Gửi cùng `eventId` hai lần và kiểm tra xử lý trùng khi hệ thống yêu cầu.
7. Với lỗi tạm thời, kiểm tra retry/offset commit/error handler theo chính sách.

Đừng chỉ assert rằng lệnh `send` trả về future: điều đó không chứng minh consumer nhận/deserialize/commit đúng. Và đừng chỉ gửi JSON trực tiếp bằng `KafkaTemplate` trong test nếu mục tiêu là kiểm tra **publisher production chọn destination/key**.

### 8.3. Container không thay production cluster

Một Kafka broker Testcontainers giúp thử đường tích hợp thật nhưng chưa mô phỏng được mọi cấu hình multi-broker, replication, ACL, failover hay throughput production. Những yêu cầu đó cần thêm test môi trường/staging hoặc chaos/resilience phù hợp.

## 9. RabbitMQ: kiểm thử exchange, routing key, binding và ack

RabbitMQ thường có luồng:

```mermaid
flowchart LR
    P[Publisher] -->|exchange + routing key| E[Exchange]
    E -->|binding| Q[Queue]
    Q --> L[Listener]
    L --> H[Application handler]
    Q -.->|reject / TTL / dead-letter policy| DLQ[Dead-letter queue]
```

Payload JSON có thể hoàn toàn đúng nhưng message không đến `billing-service` vì:

- Exchange khác cấu hình.
- Routing key không match binding của queue.
- Queue không tồn tại hoặc không durable theo yêu cầu.
- Message converter đặt content type khác khiến listener không deserialize được.
- Consumer ack quá sớm hoặc `nack(requeue=true)` tạo vòng lặp lỗi.
- Dead-letter exchange/queue không được khai báo hoặc binding sai.
- Publisher confirms/returns không được xử lý cho message unroutable.

Những lỗi này thuộc **RabbitMQ integration/configuration**, không phải Pact payload mismatch.

### 9.1. Rabbit publisher adapter minh họa

```java
@Component
class RabbitOrderEventPublisher {
    private final RabbitTemplate rabbit;
    private final OrderEventEncoder encoder;

    RabbitOrderEventPublisher(
            RabbitTemplate rabbit,
            OrderEventEncoder encoder) {
        this.rabbit = rabbit;
        this.encoder = encoder;
    }

    void publish(OrderCreated event)
            throws JsonProcessingException {

        byte[] bytes = encoder.encode(event);

        MessageProperties properties =
            new MessageProperties();

        properties.setContentType(
            MessageProperties.CONTENT_TYPE_JSON
        );

        Message message = new Message(
            bytes,
            properties
        );

        rabbit.send(
            "orders.events",
            "order.created",
            message
        );
    }
}
```

Ở đây encoder tạo JSON, còn Rabbit adapter quyết định exchange/routing key/content type. Pact provider verification có thể bảo vệ bytes encoder, nhưng **không chứng minh exchange `orders.events` được khai báo/bind đúng**.

### 9.2. RabbitMQ integration test cần bao phủ gì?

Một test dùng RabbitMQ riêng biệt có thể:

1. Tạo exchange, queue, binding giống cấu hình cần kiểm chứng.
2. Gọi publisher production, thay vì tự gửi JSON từ test.
3. Kiểm tra message đến đúng queue/listener.
4. Quan sát `contentType`, headers/correlation ID và body bytes.
5. Xác nhận listener thực deserialize và gọi application service.
6. Gây lỗi có kiểm soát để kiểm tra ack/nack/requeue theo chính sách.
7. Kiểm tra dead-letter routing khi message không thể xử lý.

Nếu hệ thống dùng **manual ack**, test phải kiểm tra khi nào ack được gửi; nếu dùng auto ack của container/listener, cần xác minh hành vi thông qua cấu hình và tình huống thực. Không suy diễn mọi RabbitMQ consumer đều dùng cùng acknowledgement mode.

## 10. Gắn Pact message contract với Spring listener mà không trộn trách nhiệm

Một kiến trúc dễ kiểm thử tách adapter nhận từ broker và handler xử lý event:

```mermaid
flowchart TD
    A[KafkaListener hoặc RabbitListener] --> B[Payload decoder]
    B --> C[OrderCreatedHandler]
    C --> D[BillingApplicationService]
    E[Pact message consumer test] -->|Bytes từ pact| B
    F[Broker integration test] -->|Record/message thực| A
```

### 10.1. Kafka listener đơn giản

```java
@Component
class BillingKafkaListener {
    private final OrderCreatedHandler handler;

    BillingKafkaListener(OrderCreatedHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "${events.order-created.topic}",
        groupId = "${events.billing.group}"
    )
    void onEvent(ConsumerRecord<String, byte[]> record)
            throws IOException {
        handler.consume(record.value());
    }
}
```

Cấu hình `ConsumerFactory` phải dùng byte-array deserializer hoặc kiểu phù hợp để nhận `byte[]`. Listener ví dụ không xử lý retry/error handler/idempotency chi tiết, vì các hành vi đó thuộc cấu hình Spring Kafka và bài integration riêng.

### 10.2. Rabbit listener đơn giản

```java
@Component
class BillingRabbitListener {
    private final OrderCreatedHandler handler;

    BillingRabbitListener(OrderCreatedHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
        queues = "${events.order-created.queue}"
    )
    void onEvent(byte[] body) throws IOException {
        handler.consume(body);
    }
}
```

Consumer test Pact có thể gọi cùng `handler.consume(...)` với bytes của pact, nhưng vẫn không biết topic/queue config và message converter. Broker integration test phải đi qua **listener thật**. Nếu application xử lý metadata từ Kafka headers/Rabbit properties, decoder/adapter phải nhận và validate phần metadata đó; test chỉ truyền `byte[]` không thể kiểm tra metadata.

### 10.3. Không sao chép logic xử lý event vào test

Một test đọc JSON rồi assert `orderId` đúng nhưng không gọi handler production không chứng minh `billing-service` xử lý được payload. Nên kiểm tra callback/application service được gọi với dữ liệu chính xác, và bổ sung test failure path khi schema version lạ.

Ngược lại, test listener với payload cố định tự viết có thể chứng minh binding/deserialize nhưng **không là bằng chứng** producer thực sự phát payload hợp contract. Đó là lý do hai lớp test bổ sung nhau.

## 11. Delivery semantics: retry, thứ tự, lặp và idempotency

Message brokers thường hướng tới delivery đáng tin, nhưng **một message có thể được giao lại** tùy broker/configuration và tình huống lỗi.

| Vấn đề | Pact payload contract có kiểm tra? | Kiểm thử cần thiết |
|---|---|---|
| `eventId` có định dạng và hiện diện | Có, khi khai báo | Consumer/provider pact |
| Hai lần nhận cùng `eventId` chỉ tạo một bản ghi | Không qua một interaction độc lập | Handler/integration test idempotency |
| Kafka giữ thứ tự trên một partition | Không | Kafka integration và kiểm tra key/partition |
| Thứ tự toàn topic Kafka | Không nên mặc định có | Thiết kế phân vùng và kiểm thử workflow |
| Rabbit message requeue sau lỗi | Không | Listener/broker integration |
| Consumer offset commit sau thành công | Không | Kafka integration/error-handler test |
| Rabbit DLQ nhận poison message | Không | Rabbit integration với DLX binding |
| Publisher retry làm publish trùng | Không | Integration/resilience + dedup policy |
| Mất kết nối broker và reconnect | Không | Resilience/staging test |

### 11.1. Idempotency là nghiệp vụ, không chỉ field

`eventId` trong payload tạo cơ sở deduplication, nhưng Pact chỉ xác minh field có mặt và đúng định dạng. Để chứng minh idempotency, test có thể:

1. Gửi cùng một event hai lần qua consumer handler.
2. Kiểm tra chỉ một billing record được tạo.
3. Thử lại sau restart/transaction boundary nếu hệ thống yêu cầu.
4. Đảm bảo dedup marker và business write ở mức transaction thích hợp.

Không thể suy ra "exactly once business effect" chỉ vì Kafka producer bật idempotence hoặc pact chứa `eventId`.

### 11.2. Thứ tự còn tùy khóa phân vùng và concurrency

Kafka bảo đảm thứ tự record **trong mỗi partition** theo offset, nhưng consumer xử lý song song, key distribution và lỗi retry có thể làm thứ tự *tác động nghiệp vụ* khác kỳ vọng. RabbitMQ cũng không bảo đảm mọi workflow nhiều consumer/requeue giữ thứ tự xử lý nghiệp vụ một cách mặc định.

Nếu order.created phải được xử lý trước order.cancelled, cần test logic xử lý out-of-order và cấu hình routing/partition phù hợp; đây không phải điều một message Pact đơn lẻ tự chứng minh.

## 12. JSON, Avro, Protobuf và ranh giới của schema registry

Không phải tất cả payload đều là JSON text.

- **JSON:** có thể dùng Pact matching rules trên object sau khi parse, nếu API Pact/message interaction được cấu hình phù hợp.
- **Avro:** bytes phụ thuộc schema và serializer; có thể kèm schema ID trong wire format nếu dùng schema registry.
- **Protobuf:** bytes biểu diễn tag-number và wire types, không phải JSON object mặc định.
- **CloudEvents:** có thể có envelope chuẩn và transport bindings; cần phân biệt event `data` với envelope/headers.

**Pact không tự biến Avro/Protobuf thành JSON rồi verify toàn bộ serialization protocol.** Nếu consumer thực sự nhận binary bytes, nên test cùng serde production, schema registry compatibility và message shape đã được giải mã; đừng chỉ khai báo một JSON pact rồi cho rằng bytes thật từ Kafka chắc chắn đọc được.

### 12.1. Schema registry giải quyết bài toán khác với Pact Broker

| Công cụ | Quản lý gì? | Không tự đảm bảo |
|---|---|---|
| Pact Broker | Pact giữa các phiên bản consumer/provider và kết quả verification | Kafka topic/queue, ack, record key, schema registry enforcement |
| Kafka schema registry | Schema, schema ID, rules compatibility theo định dạng/chính sách | Consumer business logic hiểu đúng nghĩa field, routing/delivery |
| Pact message test | Nội dung và metadata consumer/provider kỳ vọng | Broker wiring và resilience |
| Kafka/Rabbit integration test | Cấu hình và hành vi truyền tải trong phạm vi test | Mọi cặp phiên bản ứng dụng đều tương thích |

Một Avro schema có thể tương thích ở mức cấu trúc nhưng thay đổi ý nghĩa `amount` từ đồng sang xu mà không đổi type. Pact cũng không tự bắt thay đổi đơn vị nếu contract không mô tả/kiểm tra ngữ nghĩa. **Tương thích cấu trúc và tương thích nghiệp vụ là hai việc khác nhau.**

## 13. Versioning và thay đổi phá vỡ trong thông điệp

Sự kiện bất đồng bộ thường có **nhiều consumer version đang chạy cùng lúc**. Producer không thể giả định mọi consumer nâng cấp đồng bộ.

Ví dụ event V1:

```json
{
  "eventType": "order.created",
  "schemaVersion": 1,
  "order": {
    "orderId": "ORD-42",
    "total": {
      "amount": 250000,
      "currency": "VND"
    }
  }
}
```

Provider định thay bằng:

```json
{
  "eventType": "order.created",
  "schemaVersion": 2,
  "order": {
    "id": "ORD-42",
    "totalInMinorUnits": 250000
  }
}
```

Đây có thể là **breaking change** vì:

- `order.orderId` bị đổi thành `order.id`.
- `total.amount` và `currency` biến mất.
- Trường `totalInMinorUnits` không có nghĩa rõ ràng nếu currency/đơn vị không được quy định.
- Consumer V1 có thể không xử lý `schemaVersion=2`.

Cách chuyển đổi có thể gồm:

1. Giữ các field V1 trong giai đoạn chuyển tiếp và chỉ bổ sung field mới.
2. Phát hai loại/version event có định danh rõ để các consumer chuyển dần.
3. Đưa schema version vào event và cho consumer xử lý các version được hỗ trợ.
4. Xác minh Pact của **những consumer version vẫn được hỗ trợ** trước khi phát hành producer.
5. Kiểm tra routing/topic/queue tương ứng với chính sách rollout; Pact không tự kiểm tra destination.

### 13.1. Trường mới không phải lúc nào cũng vô hại

Ngay cả khi Pact response/message matching cho phép trường bổ sung, một consumer sử dụng Jackson strict unknown fields hoặc schema decoder không chấp nhận evolution vẫn có thể fail. Cần có test consumer decode payload có trường mới và schema compatibility nếu dùng Avro/Protobuf.

Thêm field nhạy cảm cũng có thể tạo rủi ro bảo mật ngay cả khi consumer không đọc nó. Pact không phải công cụ phát hiện rò rỉ dữ liệu khi field không nằm trong contract. Bổ sung kiểm thử chính sách dữ liệu ở phía producer.

### 13.2. Pact specification version khác application event schemaVersion

`schemaVersion: 1` trong payload là **version sự kiện nghiệp vụ** do hệ thống bạn định nghĩa. Nó khác Pact specification V3/V4 và khác version artifact `order-service`/`billing-service`. Không đánh đồng các trục version này.

## 14. Kiểm thử lỗi: mismatch payload hay lỗi vận chuyển?

Khi event không được xử lý, hãy hỏi **lỗi xảy ra trước hay sau khi bytes tới consumer**.

| Triệu chứng | Nghi ngờ trước | Kiểm thử/chẩn đoán |
|---|---|---|
| Pact provider verification báo thiếu `order.orderId` | Producer serializer / DTO / matching rule | Provider Pact verification |
| Pact consumer test không deserialize `schemaVersion=2` | Consumer decoder chưa hỗ trợ | Consumer Pact + decoder test |
| Pact test xanh, Kafka không có record | Publisher không được gọi hoặc topic/config sai | Kafka publisher integration |
| Record có trên topic nhưng listener im lặng | Group, assignment, ACL, deserializer | Kafka integration/logs |
| Kafka listener nhận nhưng DB không đổi | Handler exception, transaction, offset/retry | Handler + Kafka integration |
| Rabbit publish xanh nhưng queue rỗng | Exchange/routing key/binding, confirm | Rabbit integration |
| Rabbit message lặp vô hạn | Nack/requeue/error handler policy | Rabbit listener/queue test |
| Message vào DLQ | Parse error, validation hay lỗi nghiệp vụ | DLQ payload/headers + handler logs |
| Event đúng JSON nhưng amount sai đơn vị | Hợp đồng ngữ nghĩa chưa đủ | Domain validation + contract rules |
| Không có verification result trên Pact Broker | Publish result/versions/selectors sai | CI metadata/pipeline |

### 14.1. Không “sửa” pact để chữa topic sai

Nếu producer publish message vào topic `orders.audit` thay vì `orders.events`, đổi expected `eventType` hoặc xóa matcher `orderId` không giúp consumer nhận dữ liệu. Sửa publisher destination và test broker integration.

Ngược lại, nếu broker đưa message tới đúng queue nhưng consumer không parse nổi `amount` vì producer chuyển number thành string, tăng timeout hoặc retry có thể tạo một **poison message loop**. Cần sửa schema/payload contract tương thích và error handling rõ ràng.

### 14.2. Lỗi retry phải được phân loại

Một lỗi deserialize vĩnh viễn thường không giải quyết được bằng retry vô hạn. Lỗi downstream tạm thời có thể đáng retry. Quy trình Kafka/Rabbit cần phân biệt lỗi tái thử được và lỗi không tái thử được, giới hạn retry, backoff và nơi đưa message sau khi thất bại.

Pact payload test có thể giúp phát hiện schema mismatch trước deployment, nhưng **không chứng minh DLQ policy có hiệu lực**.

## 15. Cô lập dữ liệu và broker trong các loại test

Mục tiêu quan trọng của test contract là **tái lập và chạy nhanh**. Không nên buộc mọi consumer/provider Pact test phải dùng chung Kafka hoặc RabbitMQ staging.

### 15.1. Test dữ liệu cho Pact message

- Consumer side: dùng payload mẫu do Pact tạo, không cần broker.
- Provider side: fixture tạo domain object/state xác định; gọi event factory và serializer production.
- Tránh dùng timestamp ngẫu nhiên không có matcher; khi kiểm tra thời gian động, dùng clock test hoặc định dạng phù hợp.
- Dùng các ID/tenant không nhạy cảm như `ORD-42`, `tenant-test`.
- Không lưu access token, email khách thật hoặc dữ liệu thanh toán production trong pact và log.

### 15.2. Broker integration test độc lập

- Kafka/RabbitMQ chạy qua container hoặc broker test chuyên dụng.
- Tạo topic/exchange/queue/binding riêng, cleanup sau test.
- Ghim serializer/deserializer và config Spring cần kiểm thử.
- Có timeout/asynchronous assertions dựa trên điều kiện, không dùng `Thread.sleep(...)` tùy tiện.
- Không phụ thuộc topic/queue do một test khác tạo trước.
- Không xóa topic, queue hoặc dữ liệu của môi trường chia sẻ.

### 15.3. Provider state không phải broker setup

Provider state `order ORD-42 has been created` nhằm đảm bảo producer có thể tạo payload hợp lệ. Việc `orders.events` topic tồn tại, Rabbit exchange đã bind, hay consumer group hoạt động là **setup của integration test**, không phải trách nhiệm mặc định của `@State` trong Pact provider verification.

Nếu một workflow cố ý publish message thật từ provider verifier để lấy payload, phải đảm bảo test không gây tác dụng phụ và ghi rõ phạm vi. Nhưng **khởi động broker trong provider verification không tự động chứng minh broker behavior** nếu verifier chỉ lấy bytes trả về từ một method.

## 16. Liên hệ Spring Cloud Contract messaging

Spring Cloud Contract cũng có khả năng định nghĩa contract cho messaging và sinh provider-side tests/stubs tùy tích hợp. Với Spring Cloud Stream/Message channels hoặc cơ chế tương ứng của phiên bản SCC, contract có thể mô tả message body và header cần kiểm tra.

Tuy nhiên, cần phân biệt:

- **Contract DSL:** kỳ vọng nội dung message và metadata/header.
- **Generated producer/provider test:** kiểm tra logic sinh và gửi message trong phạm vi framework adapter đã được test cấu hình.
- **Stub/test binder:** giúp giả lập message interaction nhưng không mặc nhiên chứng minh broker thật.
- **Kafka/RabbitMQ integration:** kiểm tra binding, routing, deserializer và delivery trên broker thật hoặc test broker tương đương.

Không suy rằng SCC messaging contract và Pact message contract có cùng DSL, cùng default matcher hay cùng phạm vi kiểm tra. Hãy đọc documentation **theo SCC và Pact JVM version được ghim** rồi chọn tool theo kiến trúc. Nếu một test dùng Spring Cloud Stream test binder, nó vẫn có thể bỏ qua broker Kafka/Rabbit thật.

### 16.1. Khi nào dùng Pact, khi nào dùng Spring Cloud Contract?

Pact phù hợp với mô hình consumer-driven contract và Pact Broker compatibility matrix. Spring Cloud Contract có thể phù hợp khi nhóm xây dựng contract gần provider và muốn generated tests/stubs cùng hệ sinh thái Spring. Trong cả hai trường hợp, điều kiện đủ cho vận hành async vẫn bao gồm **transport integration, retry/dedup và monitoring**.

## 17. Thiết kế CI/CD không đánh đồng các lớp kiểm thử

Một pipeline hợp lý chia thành các gate với bằng chứng độc lập.

```mermaid
flowchart TD
    A[Consumer commit] --> B[Pact message consumer tests]
    B --> C[Publish Pact + consumer version]
    C --> D[Pact Broker]
    E[Provider commit] --> F[Pact message provider verification]
    F -->|Publish result + provider version| D
    E --> G[Kafka / Rabbit integration tests]
    G --> H[Delivery + routing checks]
    D --> I[can-i-deploy compatibility gate]
    H --> J[Release gate]
    I --> J
    J --> K[Deploy + record application version]
```

Ví dụ các lớp CI:

| Lớp | Khi chạy | Phát hiện chủ yếu |
|---|---|---|
| Unit: domain/serializer/handler | Mỗi commit | JSON mapping, validation, business effect |
| Pact consumer message | Mỗi consumer PR | Consumer đọc được contract payload |
| Pact provider verification | Mỗi provider PR/build | Producer phát payload hợp các pact đang hỗ trợ |
| Kafka/Rabbit integration | PR quan trọng hoặc build chính thức | Topic/exchange/queue/key/header/serde/listener |
| Retry/idempotency/resilience | CI định kỳ hoặc release gate | Duplicates, DLQ, restart, recovery |
| Staging smoke/end-to-end | Trước/sau deploy phù hợp | Wiring môi trường và quan sát nghiệp vụ |

Không biến `can-i-deploy` thành lời hứa rằng Kafka cluster đã vận hành tốt: nó chỉ dựa trên version/application deployment metadata và verification evidence của hợp đồng được publish. Ngược lại, Kafka integration test qua broker xanh không chứng minh mọi consumer version cũ còn đọc được event khi producer thay schema.

### 17.1. Những thông tin cần giữ để truy vết

```text
Consumer application version + commit SHA
Provider application version + commit SHA
Pact interaction descriptions and specification version
Pact JVM/Spring test dependency versions
Result of consumer contract tests
Provider verification results published to Pact Broker
Serializer/schema registry versions and schema IDs when relevant
Kafka topic/key/consumer group or Rabbit exchange/routing/queue config
Broker integration test result and CI build ID
Target deployment environment and deployed versions
```

Không nhất thiết ghi toàn bộ vào pact file. Mục tiêu là khi xảy ra lỗi có thể trả lời **hợp đồng nào đã verify, trên phiên bản nào, và transport configuration nào đã được kiểm tra**.

## 18. Những sai lầm thường gặp và cách sửa

**Chỉ test payload bằng cách so sánh JSON string viết tay.** Test đó có thể không gọi decoder hoặc serializer production. Hãy test với bytes do Pact cung cấp và provider encoder thật.

**Dùng Pact xanh để kết luận Kafka/RabbitMQ đã được tích hợp.** Pact không tạo/sử dụng topic, queue và ack mặc định. Thêm integration test qua broker thực/test broker.

**Thêm Kafka topic vào Pact metadata rồi coi routing đã được verify.** Một giá trị metadata được match không chứng minh publisher dùng giá trị đó khi gọi KafkaTemplate. Kiểm tra publisher adapter.

**Tạo message trực tiếp trong broker test, bỏ qua production publisher.** Test có thể xác minh listener nhưng không biết order-service chọn đúng destination/key. Có một bài publisher path test riêng.

**Mock business handler trong mọi bài test.** Listener có thể nhận đúng bytes nhưng không chứng minh cập nhật billing idempotent. Giữ handler thật trong test nghiệp vụ/integration phù hợp.

**Cho Kafka retry vô hạn để chữa JSON parse error.** Lỗi schema không biến mất sau retry; cần DLQ/error classification và tương thích schema.

**Gộp schemaVersion với Pact specification version.** Hai trục phiên bản độc lập; thay đổi ở pact không tự làm producer hỗ trợ event schema mới.

**Coi Kafka exactly-once settings là exactly-once business effect.** Tác dụng ở DB/downstream cần transaction/idempotency được kiểm tra.

**Khóa timestamp/eventId cụ thể dù chúng sinh động.** Dùng matcher phù hợp với format, nhưng giữ các invariant nghiệp vụ chính xác.

**Không kiểm tra các consumer còn chạy khi đổi payload.** Publish/verify các pact version đang được hỗ trợ trước deploy producer và cập nhật rollout plan.

## 19. Bài thực hành: một sự kiện, ba bài kiểm thử

Một hệ thống `shipment-service` phát event:

```json
{
  "eventType": "shipment.dispatched",
  "schemaVersion": 2,
  "eventId": "evt-881",
  "shipment": {
    "shipmentId": "SHIP-42",
    "orderId": "ORD-42",
    "carrier": "VNPOST",
    "dispatchedAt": "2026-12-12T03:00:00Z"
  }
}
```

`notification-service` nhận event và gửi email xác nhận. Production dự kiến:

- Kafka topic: `shipments.events.v2`.
- Record key: `SHIP-42`.
- Consumer group: `notifications`.
- Event có thể bị gửi lại; notification không được gửi email trùng.
- Event thiếu `shipment.orderId` phải bị từ chối hoặc đưa vào đường xử lý lỗi được quy định.

Hãy thiết kế **ba bài test không chồng lẫn trách nhiệm**:

1. **Pact consumer message test:** khai báo các field notification-service cần và gọi decoder/handler production với payload từ pact. Kiểm tra application service nhận đúng shipment/order.
2. **Pact provider verification:** dùng state chuẩn bị shipment và encoder production tạo payload để kiểm tra contract; không viết JSON response cố định thay producer.
3. **Kafka integration:** gọi publisher production, assert topic/key/headers và consumer group nhận qua broker test; gửi trùng `eventId` để kiểm tra idempotency và thử đường xử lý schema lỗi.

Câu hỏi tự đánh giá:

- Nếu thay topic bằng `shipments.audit`, bài test nào phải fail?
- Nếu đổi `orderId` thành `id`, bài nào nên phát hiện mismatch trước khi deploy?
- Nếu `@KafkaListener` không subscribe được vì ACL, Pact có thấy không?
- Nếu event vẫn hợp JSON nhưng `schemaVersion` tăng từ 2 thành 3, consumer nên làm gì?
- Nếu producer đúng payload nhưng message không có record key, hậu quả với ordering là gì?
- Nếu consumer retry gây gửi hai email, vì sao Pact test đơn lẻ không đủ?
- Nếu dùng RabbitMQ thay Kafka, cần kiểm tra exchange, routing key, queue và ack ở test nào?
- Nếu publisher dùng Avro, schema registry compatibility có thể thay thế Pact business matching hoàn toàn không?

**Hướng giải quyết:** thay topic phải bị Kafka integration bắt; đổi field payload phải bị Pact provider verification và/hoặc consumer decoder test phát hiện; ACL/routing/ack nằm ở broker integration; idempotency cần handler/integration test; schema registry giúp kiểm tra tương thích schema ở mức cấu trúc nhưng không thay thế mọi ràng buộc nghiệp vụ.

## 20. Checklist trước khi coi một luồng message đã được kiểm thử

- [ ] Đã xác định ai là producer/provider và ai là consumer của message.
- [ ] Đã có message Pact mô tả **nội dung mà consumer thực sự đọc**.
- [ ] Đã phân biệt metadata hợp đồng với Kafka/Rabbit transport headers/properties.
- [ ] Consumer Pact test gọi decoder/handler production, không chỉ so hai chuỗi JSON.
- [ ] Provider verification dùng event factory/serializer production, không hardcode JSON.
- [ ] Đã kiểm tra matching rule cho field lồng nhau, type, timestamp, schemaVersion và các giá trị nghiệp vụ.
- [ ] Đã chọn đúng Pact JVM/specification version cho asynchronous message.
- [ ] Đã có integration test chứng minh producer publish đúng Kafka topic/key hoặc Rabbit exchange/routing.
- [ ] Đã có integration test chứng minh listener nhận và deserialize bytes qua broker.
- [ ] Đã kiểm tra retry, offset/ack, duplicate, ordering và DLQ khi hệ thống yêu cầu.
- [ ] Đã phân biệt lỗi schema/payload với lỗi network/routing/delivery.
- [ ] Nếu dùng Avro/Protobuf, đã kiểm tra serde và schema compatibility ngoài Pact.
- [ ] Không lưu secret hoặc dữ liệu production nhạy cảm vào pact, logs hoặc fixture.
- [ ] Broker test dùng môi trường riêng và không phụ thuộc trạng thái test trước.
- [ ] Pact Broker có consumer/provider versions và verification results đúng build.
- [ ] CI/CD không dùng Pact compatibility gate thay thế Kafka/RabbitMQ integration gate.
- [ ] Khi đổi event schema, đã xét các consumer version còn đang chạy và kế hoạch rollout.
- [ ] Đã mô tả rõ phạm vi mỗi test để tránh kết luận quá mức về độ tin cậy.

**Hợp đồng payload trả lời “hai ứng dụng có hiểu cùng một thông điệp không?”. Kiểm thử Kafka hoặc RabbitMQ trả lời “thông điệp có được vận chuyển và xử lý theo cơ chế đã thiết kế không?”.** Cả hai đều cần thiết trong hệ thống bất đồng bộ. Kết hợp Pact consumer/provider verification với serializer tests, broker integration, idempotency/retry checks và quản lý version trong CI/CD mới tạo được bằng chứng vững chắc trước những thay đổi có thể phá vỡ tích hợp.
