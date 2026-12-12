# Vai trò producer và consumer trong hợp đồng sự kiện

Khi nói đến kiểm thử hợp đồng (contract testing), nhiều người quen với một mô hình HTTP đơn giản: **consumer gửi request, provider trả response**. Nhưng trong hệ thống sử dụng Kafka, RabbitMQ hoặc một message broker, tương tác thường diễn ra theo chiều ngược với trực giác HTTP: **producer chủ động phát sự kiện, consumer nhận và xử lý sự kiện về sau**. Vậy trong Pact, ai là *provider*, ai là *consumer*, ai định nghĩa hợp đồng và ai phải chứng minh mình đáp ứng hợp đồng?

Câu trả lời cốt lõi là: **với message/event contract theo cách tiếp cận consumer-driven, dịch vụ *nhận và dùng message* là Pact consumer; dịch vụ *tạo ra message* là Pact provider, thường đồng thời là message producer**. Message broker vận chuyển dữ liệu, nhưng không tự động trở thành provider của hợp đồng nội dung message.

Bài học này dùng Java/Spring, Pact JVM, Pact Broker và Spring Cloud Contract để làm rõ cách phân vai theo **từng ranh giới giao tiếp**, phương pháp tạo và xác minh hợp đồng sự kiện, trách nhiệm hai phía, quản lý phiên bản và những gì cần kiểm thử bổ sung ngoài payload.

## 1. Từ HTTP sang sự kiện: giữ vai trò hay đổi vai trò?

### 1.1. Với HTTP đồng bộ

Ví dụ `order-service` cần gọi `catalog-service` để đọc giá một sản phẩm:

```mermaid
sequenceDiagram
    participant O as order-service
    participant C as catalog-service
    O->>C: GET /api/products/KB-42
    C-->>O: 200 + priceMinor, currency
    Note over O,C: order = Pact consumer; catalog = Pact provider
```

- **HTTP consumer / Pact consumer:** `order-service`, vì nó gọi API và phụ thuộc response.
- **HTTP provider / Pact provider:** `catalog-service`, vì nó thực hiện API và cung cấp response.
- Consumer test mô tả request mình gửi và response mình cần.
- Provider verification kiểm tra endpoint catalog thật có thể đáp ứng hợp đồng đó.

### 1.2. Với sự kiện bất đồng bộ

Sau khi nhận đơn, `order-service` phát `OrderPlaced`. `inventory-service` đọc sự kiện để giữ hàng:

```mermaid
sequenceDiagram
    participant O as order-service
    participant K as Kafka
    participant I as inventory-service
    O->>K: Publish OrderPlaced
    K-->>O: Broker acknowledgment
    K->>I: Deliver OrderPlaced
    I->>I: Decode + reserve inventory
    Note over O,I: order = message producer/Pact provider
    Note over O,I: inventory = message consumer/Pact consumer
```

- **Message producer:** `order-service`, nơi tạo và phát `OrderPlaced`.
- **Message consumer:** `inventory-service`, nơi đọc `OrderPlaced` và dựa vào các field trong nó.
- **Pact provider:** `order-service`, vì nó phải chứng minh mình có khả năng tạo ra message thỏa những kỳ vọng đã công bố.
- **Pact consumer:** `inventory-service`, vì nó định nghĩa những thông tin mà nó thật sự cần để xử lý event.
- **Kafka/broker:** hạ tầng tiếp nhận, lưu trữ và chuyển phát message; thường không phải Pact provider của *payload contract* giữa hai service.

**Không có quy tắc “service A luôn là consumer, service B luôn là provider” cho cả hệ thống.** Vai trò được quyết định theo **mỗi tương tác**.

## 2. Một dịch vụ có thể là consumer ở chỗ này và producer ở chỗ khác

Trong ví dụ xuyên suốt:

```mermaid
flowchart LR
    C["catalog-service"]
    O["order-service"]
    B1[("Kafka: orders.events")]
    I["inventory-service"]
    B2[("Kafka: inventory.events")]
    N["notification-service"]

    O -->|"GET /api/products/{sku}"| C
    O -->|"publish OrderPlaced"| B1
    B1 -->|"consume OrderPlaced"| I
    I -->|"publish InventoryReserved"| B2
    B2 -->|"consume InventoryReserved"| N
```

Bảng vai trò theo từng ranh giới:

| Ranh giới | Bên dùng dữ liệu | Bên cung cấp dữ liệu | Pact consumer | Pact provider |
|---|---|---|---|---|
| HTTP lấy sản phẩm | `order-service` | `catalog-service` | order | catalog |
| Event `OrderPlaced` | `inventory-service` | `order-service` | inventory | order |
| Event `InventoryReserved` | `notification-service` | `inventory-service` | notification | inventory |

`inventory-service` vừa là consumer của `OrderPlaced`, vừa là producer/provider của `InventoryReserved`. Hai vai trò không xung đột vì chúng thuộc **hai hợp đồng khác nhau**.

Nếu `order-service` cũng lắng nghe `InventoryReserved` để đổi trạng thái đơn, nó sẽ là **Pact consumer của InventoryReserved**. Không nên suy ra vai trò từ tên service, từ thư mục mã nguồn hoặc từ ai “quan trọng hơn” trong quy trình nghiệp vụ.

### Một quy tắc nhớ ngắn

> Hãy xác định **ai sẽ bị hỏng khi hình dạng message thay đổi**: đó là consumer cần phát biểu kỳ vọng. Hãy xác định **ai có khả năng tạo message thật**: đó là producer/provider cần xác minh.

Quy tắc này đặc biệt hữu ích khi tên “producer/consumer” của Kafka, RabbitMQ và “provider/consumer” của Pact xuất hiện trong cùng một cuộc thảo luận.

## 3. Vì sao cần hợp đồng sự kiện?

Hãy xét payload `OrderPlaced` ban đầu:

```json
{
  "eventId": "ad132c62-04db-4387-87c5-12234a631839",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-12-10T09:15:00Z",
  "orderId": "ORD-201",
  "lines": [
    {
      "sku": "KB-42",
      "quantity": 2
    }
  ]
}
```

Inventory cần `eventId` để hạn chế xử lý trùng, `eventType` để chọn handler, `schemaVersion` để chọn decoder và `lines` để biết SKU/số lượng cần giữ. Nếu producer đổi:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ORD-201",
  "lines": [
    {
      "productCode": "KB-42",
      "quantity": "2"
    }
  ]
}
```

JSON vẫn hợp lệ, producer vẫn có thể gọi `KafkaTemplate.send(...)` không lỗi, nhưng inventory có thể không đọc được `sku`, `quantity` trở thành chuỗi và `eventId` biến mất. Đây là **thay đổi phá vỡ tích hợp** dù unit test của cả hai dịch vụ có thể xanh nếu dùng dữ liệu giả riêng.

Hợp đồng sự kiện làm cầu nối giữa nhu cầu thực tế của consumer và dữ liệu producer thực tế sinh ra. Nó giúp phát hiện sai lệch trước khi các phiên bản độc lập được triển khai.

### Những thay đổi đáng chú ý

- Xóa hoặc đổi tên field consumer đang đọc.
- Đổi kiểu dữ liệu: integer → string, object → array, boolean → string.
- Đổi trạng thái *optional*, *required*, *absent* hoặc *explicit null*.
- Đổi tên `eventType`, `schemaVersion` hoặc định dạng ID/timestamp mà consumer dùng để điều hướng xử lý.
- Đổi ý nghĩa một field mà không đổi kiểu, ví dụ `quantity` từ “số sản phẩm” sang “số thùng”.
- Đổi schema/envelope hoặc serializer khiến dữ liệu trên wire khác mong đợi.
- Đổi nơi publish (topic/exchange), routing key hoặc message header khiến consumer không nhận được event, dù payload vẫn đúng.

Không phải lỗi nào trong danh sách cũng được phát hiện bằng **cùng một Pact message matcher**. Cần tách hợp đồng nội dung, hợp đồng metadata và kiểm thử transport.

## 4. Ba lớp thỏa thuận của một message

Một event gửi qua broker gồm nhiều phần có ảnh hưởng khác nhau đến consumer.

| Lớp | Ví dụ | Ai phụ thuộc? | Cách kiểm tra thường dùng |
|---|---|---|---|
| **Payload/body** | `orderId`, `lines[].sku`, `quantity` | Deserializer và business handler | Pact message content matching; schema test |
| **Message metadata/envelope** | `eventType`, `contentType`, `schemaVersion`, `correlationId` | Router, decoder, tracing | Pact metadata matching nếu được cấu hình; test serializer |
| **Transport/delivery** | Kafka topic, partition key, consumer group, retries, DLQ | Cấu hình kết nối và xử lý thực tế | Integration test với broker, kiểm thử resilience |

Ví dụ một quy ước xuất bản:

```text
Topic:        orders.events
Message key:  ORD-201
Headers:
  content-type: application/json
  event-type: OrderPlaced
Body:
  eventId, schemaVersion, occurredAt, orderId, lines[]
```

Nếu `eventType` nằm trong header mà consumer dùng header để route, việc chỉ kiểm tra một field `eventType` trong JSON body không đủ. Cần thống nhất chính xác mỗi phần được đặt ở đâu.

**Pact message contract thường chủ yếu xác minh nội dung và metadata có thể biểu diễn được của message.** Nó không mặc nhiên khởi chạy Kafka, xác nhận producer phát lên topic đúng, bảo đảm consumer group nhận được event hay kiểm tra thứ tự delivery. Các khía cạnh này cần kiểm thử tích hợp bổ sung.

## 5. Producer và consumer có những trách nhiệm khác nhau

### 5.1. Trách nhiệm của message consumer

Consumer sở hữu logic **đọc và dùng** event. Ví dụ inventory-service:

- Biết mình đăng ký nhận loại event nào.
- Deserialize payload và đọc những field cần thiết.
- Định nghĩa ràng buộc về presence, kiểu, định dạng và các giá trị quyết định handler.
- Kiểm thử các nhánh mà mình thực sự xử lý: event hợp lệ, version không hỗ trợ, field thiếu, message trùng nếu cần.
- Công bố hợp đồng mô tả **những gì consumer phụ thuộc**, thay vì chụp snapshot toàn bộ dữ liệu producer.
- Xử lý unknown fields theo chính sách tương thích đã được thống nhất.
- Thiết kế idempotency, retry và error handling, vì delivery có thể lặp hoặc thất bại.

Consumer **không thể** quyết định rằng producer đã phát đúng message chỉ bằng cách dựng JSON mẫu trong test của mình. Test consumer chứng minh code consumer **có thể xử lý một message mẫu phù hợp hợp đồng**; producer verification là bằng chứng riêng.

### 5.2. Trách nhiệm của message producer

Producer sở hữu code **tạo và xuất bản** event. Ví dụ order-service:

- Phát event ở một thời điểm có ý nghĩa nghiệp vụ chính xác.
- Duy trì schema, semantic, event type và version phù hợp với các consumer đang được hỗ trợ.
- Dùng serializer/message factory giống đường chạy production khi xác minh hợp đồng.
- Cung cấp provider state hoặc trigger ổn định để tạo message tương ứng trong test.
- Chạy provider verification trên những Pact của consumer liên quan.
- Công bố kết quả với provider version chính xác khi dùng Pact Broker.
- Thử nghiệm cấu hình topic, headers, keys, outbox, retry ở tầng integration nơi phù hợp.

Producer **không nên** sửa các Pact do consumer công bố chỉ để test pass; mọi thay đổi hợp đồng phá vỡ tương thích cần được phối hợp với consumer.

### 5.3. Broker không thay thế trách nhiệm của hai bên

Kafka có thể nhận dữ liệu bất kể `quantity` là số nguyên hay chuỗi, trừ khi có schema validation hoặc thành phần khác chặn trước. Việc broker trả acknowledgment nghĩa là **broker nhận bản ghi theo cơ chế của nó**, không có nghĩa inventory đã deserialize hoặc giữ hàng thành công.

Tương tự, một schema registry kiểm tra compatibility của định dạng schema không tự chứng minh consumer hiểu đúng ý nghĩa `quantity`, `orderId`, hoặc `eventType`. Contract testing bổ sung một góc nhìn theo **nhu cầu của consumer cụ thể**.

## 6. Consumer-driven contract: ai viết Pact, ai verify?

Trong Pact theo phong cách consumer-driven:

1. **Inventory-service** mô tả một message `OrderPlaced` mà handler của nó cần.
2. Consumer test lấy message mẫu từ Pact và đưa vào **code xử lý thực** của inventory.
3. Pact file được tạo và có thể publish vào Pact Broker dưới version của **inventory-service**.
4. **Order-service** lấy Pact đó, tạo message bằng code producer thật trong bối cảnh provider state được kiểm soát.
5. Pact provider verification so sánh message producer tạo được với body/metadata mà Pact mô tả.
6. Result được publish vào Broker dưới version của **order-service**.
7. Pipeline đánh giá version producer và consumer nào tương thích trước khi deploy.

```mermaid
flowchart TD
    A["inventory-service: viết message consumer test"]
    B["Tạo Pact cho OrderPlaced"]
    C[("Pact Broker")]
    D["order-service: provider verification"]
    E["Dùng producer serializer/message factory"]
    F["So khớp nội dung và metadata"]
    G["Công bố result + producer version"]
    H{"can-i-deploy?"}
    I["Triển khai version tương thích"]
    J["Sửa thay đổi phá vỡ hoặc bổ sung bằng chứng"]
    A --> B --> C --> D --> E --> F --> G --> C
    C --> H
    H -->|"Đủ bằng chứng"| I
    H -->|"Không tương thích / thiếu result"| J
```

Lưu ý thuật ngữ: với event này, **Pact provider name phải là `order-service`**, dù order-service đang là **consumer của HTTP catalog-service** ở ranh giới khác. Pacticipant name được chọn theo ứng dụng, nhưng quan hệ consumer/provider được xác định theo hợp đồng cụ thể.

## 7. Viết hợp đồng ở phía message consumer với Pact JVM

Giả sử `inventory-service` chỉ đọc `eventId`, `eventType`, `schemaVersion`, `orderId` và mỗi dòng hàng gồm `sku`, `quantity`.

Một interaction minh họa bằng Pact JVM message DSL:

```java
@Pact(consumer = "inventory-service", provider = "order-service")
public MessagePact orderPlacedPact(MessagePactBuilder builder) {
    return builder
        .given("order ORD-201 has been placed")
        .expectsToReceive("an OrderPlaced event")
        .withContent(new PactDslJsonBody()
            .uuid("eventId")
            .stringValue("eventType", "OrderPlaced")
            .integerType("schemaVersion", 1)
            .stringValue("orderId", "ORD-201")
            .minArrayLike("lines", 1)
                .stringType("sku", "KB-42")
                .integerType("quantity", 2)
            .closeObject()
            .closeArray())
        .toPact();
}
```

Đây là **minh họa DSL**, cần bổ sung các import và cấu hình consumer test theo phiên bản Pact JVM đang dùng. Tên phương thức của các JSON matcher/array builder, annotation và cách tạo `MessagePact` có thể thay đổi giữa các phiên bản Pact specification và Pact JVM. Ý tưởng chính là mô tả **message shape** mà consumer cần, không phải gọi broker thật.

Có ba điểm quan trọng khi thiết kế matcher:

- `eventType = "OrderPlaced"` nên được đối sánh đúng loại event mà handler xử lý. Nếu sử dụng `stringType` quá rộng, một event sai loại vẫn có thể được coi là hợp lệ về mặt kiểu.
- `schemaVersion = 1` có thể cần đối sánh **giá trị chính xác** nếu consumer chỉ hỗ trợ version 1; `integerType` đơn thuần có thể cho phép các số nguyên khác. Ví dụ dùng `integerType` chủ yếu minh họa kiểu, cần siết ràng buộc phiên bản theo DSL thực tế.
- `quantity` nên có ràng buộc về số lượng phù hợp miền nghiệp vụ; chỉ kiểm tra kiểu integer không chứng minh số lượng dương. Cần matcher tương ứng hoặc business test.
- `eventId` có thể dùng matcher định dạng UUID; không nên khóa tất cả message vào một eventId mẫu.
- Độ dài `lines`, sự tồn tại của field và các dữ liệu tùy chọn phải phản ánh đúng nhu cầu consumer, không sao chép toàn bộ DTO producer.

Một Pact chỉ có ví dụ đẹp chưa chắc là contract tốt. Nó phải cho biết **consumer cần phần nào** và **những biến đổi nào được chấp nhận**.

### Consumer test phải gọi code tiêu thụ thật

Consumer test không nên chỉ làm:

```java
String payload = "{\"orderId\":\"ORD-201\"}";
assertTrue(payload.contains("orderId"));
```

Test này chỉ xác nhận fixture tự viết chứa chuỗi mong muốn; nó không phát hiện handler Java bị sai DTO, sai enum hoặc không đọc `quantity`.

Thay vào đó, cấu trúc test cần thực sự đưa **bytes/body và metadata được Pact cung cấp** qua phần xử lý của inventory-service:

```java
// Pseudocode cho consumer test: cách lấy message từ Pact
// phụ thuộc phiên bản Pact JVM và cấu hình test harness.
byte[] pactMessage = messageFromPactFixture;
Map<String, String> metadata = metadataFromPactFixture;

inventoryEventHandler.handle(pactMessage, metadata);

// Xác minh kết quả hoặc collaborator mà handler thực sự dùng:
verify(reservationService).reserveOnce(
    anyString(),
    eq("ORD-201"),
    eq("KB-42"),
    eq(2)
);
```

Các biến `messageFromPactFixture` và `metadataFromPactFixture` chỉ là ký hiệu minh họa, **không phải API Pact có thể chạy nguyên xi**. Test thật phải dùng API Pact message consumer test tương ứng với bản thư viện đã chọn. Mục tiêu là xác minh handler/decoder/mapper thực, không chỉ xác minh JSON do test tạo thủ công.

Trong hệ thống dùng `@KafkaListener`, có thể tách handler xử lý payload thành một thành phần được gọi bởi listener và tái sử dụng nó trong consumer test. Test với Kafka thật sau đó kiểm tra phần adapter/subscription/serializer còn lại.

## 8. Code consumer Java/Spring: ai sở hữu việc đọc message?

Ví dụ một adapter trong inventory-service:

```java
@Component
public class InventoryOrderListener {

    private final InventoryEventHandler handler;

    public InventoryOrderListener(InventoryEventHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "inventory-service"
    )
    public void onMessage(
            ConsumerRecord<String, String> record) {
        handler.handle(
            record.value().getBytes(StandardCharsets.UTF_8),
            record.headers());
    }
}
```

Đây là một ví dụ cách nối Kafka adapter với handler, giả định handler nhận Kafka headers. Code production cần xử lý exception, offset acknowledgment, retry, dead-letter routing và validation phù hợp. Tên topic và group ID thuộc **transport configuration**; chỉ có consumer contract về JSON body chưa đủ để chứng minh subscription được cấu hình đúng.

Handler có thể dùng Jackson:

```java
public void handle(byte[] body, Headers headers) {
    OrderPlacedEvent event = objectMapper.readValue(
        body,
        OrderPlacedEvent.class
    );

    if (!"OrderPlaced".equals(event.eventType())) {
        return;
    }
    if (event.schemaVersion() != 1) {
        throw new UnsupportedEventVersionException();
    }

    for (OrderLine line : event.lines()) {
        reservationService.reserveOnce(
            event.eventId(),
            event.orderId(),
            line.sku(),
            line.quantity()
        );
    }
}
```

Các kiểu `OrderPlacedEvent`, `OrderLine`, `UnsupportedEventVersionException` và chiến lược idempotency của `reserveOnce` là phần minh họa phải triển khai theo ứng dụng. Trong code thật, `ObjectMapper.readValue` có checked exception, cần xử lý hoặc khai báo phù hợp.

Một consumer test nên chứng minh handler xử lý message Pact đúng kỳ vọng. Một integration test khác nên chứng minh Kafka listener đọc đúng topic/key/headers, chuyển bytes vào handler và thực hiện retry/idempotency theo yêu cầu.

### Lỗi khi chỉ kiểm tra deserialize thành DTO

Jackson có thể ánh xạ cả field vắng mặt và field JSON `null` sang cùng Java `null` với một số DTO. Nếu business logic phân biệt “không có thông tin” và “đã có thông tin nhưng null”, contract và test nên quan sát wire shape bằng `JsonNode` hoặc cơ chế lưu trạng thái field phù hợp. Không để việc deserialize thành công che khuất một khác biệt mà consumer thực sự phụ thuộc.

## 9. Provider verification: producer phải chứng minh mình phát đúng dữ liệu

Khi Pact file đã tồn tại, `order-service` trở thành **provider** của message contract. Vai trò này không có nghĩa order-service phải triển khai HTTP endpoint trả về event. Pact message verification có thể kích hoạt **hàm tạo message** hoặc **trigger nghiệp vụ** để thu nội dung/metadata mà producer thực sự sinh ra.

Một cấu hình minh họa trong các phiên bản Pact JVM provider JUnit 5 có hỗ trợ message target:

```java
@Provider("order-service")
@PactFolder("src/test/resources/pacts")
class OrderMessageProviderPactTest {

    @Autowired
    OrderEventFactory eventFactory;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new MessageTestTarget());
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ORD-201 has been placed")
    void orderExists() {
        fixture.insertPlacedOrder("ORD-201");
    }

    @PactVerifyProvider("an OrderPlaced event")
    public byte[] generateMessage() throws Exception {
        return objectMapper.writeValueAsBytes(
            eventFactory.forPlacedOrder("ORD-201"));
    }
}
```

**Đây là khung cấu hình mang tính minh họa**, không phải file hoàn chỉnh: cần cung cấp các dependency, import, `fixture`, `objectMapper`, Spring test context và phương thức của `OrderEventFactory`. Trong Pact JVM, cách khai báo message provider target, method `@PactVerifyProvider`, trả về bytes/string/message object và metadata có thể khác theo phiên bản specification và thư viện. Khi triển khai, hãy dùng API của đúng phiên bản Pact JVM được dự án chốt.

Điểm nghiệp vụ quan trọng hơn hình thức annotation: `eventFactory.forPlacedOrder(...)` phải dùng **cùng logic mapping và serializer** mà code publish production sử dụng. Nếu provider test chỉ hard-code một JSON mẫu giống Pact, test sẽ xanh ngay cả khi ứng dụng thật phát JSON khác.

### Vì sao phải xác minh producer ở ranh giới gần wire?

Giả sử code production dùng Jackson với `@JsonProperty("productCode")`, còn test gọi trực tiếp getter Java `sku()`. Unit test có thể thấy `sku = "KB-42"`, nhưng wire JSON thực lại có khóa `productCode`. Producer verification nên kiểm tra **message được serialize thật**, không chỉ đối tượng Java trước serialization.

Nếu message còn có header quan trọng như `event-type` hoặc `content-type`, provider verification cần kiểm tra metadata bằng cơ chế phù hợp với Pact version. Đừng đưa header vào body chỉ để làm test xanh nếu consumer đọc header thật.

### Provider state cho message khác provider state cho HTTP ở đâu?

Nguyên tắc giống nhau: chuẩn bị tiền đề cần thiết, có thể lặp lại và độc lập. Nhưng với message, tiền đề thường mô tả một sự kiện nghiệp vụ đã xảy ra:

- `order ORD-201 has been placed`;
- `payment for ORD-201 has completed`;
- `inventory reservation for ORD-201 failed`.

State setup không nên phụ thuộc vào việc một Pact interaction trước đã phát `OrderCreated`, cũng không nên giả định broker sẽ tự deliver message trong quá trình Pact content verification.

## 10. Khi một service vừa consume, vừa produce trong cùng luồng

Xét chuỗi:

1. `order-service` phát `OrderPlaced`.
2. `inventory-service` consume `OrderPlaced` và giữ hàng.
3. `inventory-service` phát `InventoryReserved`.
4. `notification-service` consume `InventoryReserved`.

Cần **hai** hợp đồng độc lập:

**Contract A — OrderPlaced**

```text
Pact consumer: inventory-service
Pact provider: order-service
Message:       OrderPlaced
```

**Contract B — InventoryReserved**

```text
Pact consumer: notification-service
Pact provider: inventory-service
Message:       InventoryReserved
```

Việc inventory-service có hai vai trò không tạo thành một hợp đồng “vòng tròn”. Mỗi interaction được định nghĩa bởi **bên nhận cụ thể**, có producer verification riêng.

Tính đúng đắn của **chuỗi** “đơn được tạo → kho được giữ → notification gửi đi” là một kiểm thử workflow/integration khác. Hai contract pass chỉ chứng minh dữ liệu trao đổi giữa những cặp liên quan đúng theo hợp đồng; chúng không chứng minh event luôn xuất hiện đúng thứ tự hoặc không thất lạc.

## 11. Nhiều consumer cùng nghe một event: ai quyết định hợp đồng?

Giả sử ngoài inventory-service còn có:

- `billing-service` dùng `orderId`, `currency` và `totalMinor`;
- `analytics-service` dùng `eventId`, `occurredAt` và `lines[]`;
- `notification-service` dùng `orderId` và `customerId`.

Cả ba cùng đọc `OrderPlaced` từ order-service, nhưng **mỗi consumer có nhu cầu khác nhau**.

```mermaid
flowchart TD
    O["order-service: producer"]
    K[("orders.events")]
    I["inventory-service: lines, sku, quantity"]
    B["billing-service: orderId, currency, totalMinor"]
    A["analytics-service: eventId, occurredAt, lines"]
    O -->|"OrderPlaced"| K
    K --> I
    K --> B
    K --> A
```

Với Pact consumer-driven, có thể có **nhiều Pact riêng** từ inventory → order, billing → order và analytics → order. Producer nên xác minh các Pact cần hỗ trợ để tránh làm vỡ một consumer khi thay đổi payload.

Bảng mẫu:

| Thay đổi producer | Inventory | Billing | Analytics |
|---|---|---|---|
| Đổi `lines[].sku` thành `productCode` | Có nguy cơ breaking | Có thể không ảnh hưởng | Phụ thuộc phần dữ liệu đang dùng |
| Xóa `totalMinor` | Có thể không ảnh hưởng | Breaking | Có thể không ảnh hưởng |
| Thêm `promotionCode` | Thường tương thích nếu consumer bỏ qua field lạ | Thường tương thích | Thường tương thích |
| Đổi `eventType` | Có thể breaking | Có thể breaking | Có thể breaking |

**Không nên gom mọi field producer hiện có thành một contract cứng của từng consumer.** Một consumer chỉ cần khai báo những dữ liệu mà nó phụ thuộc, để nhà cung cấp có thể mở rộng event mà không khiến tất cả consumer phải sửa vì field không liên quan.

Tuy nhiên, những quy tắc chung như `eventType`, `schemaVersion` hoặc định dạng envelope cần được thống nhất và có test đầy đủ, kể cả khi một consumer hiện chỉ sử dụng một phần body.

## 12. Hợp đồng dữ liệu và ngữ nghĩa nghiệp vụ là hai tầng khác nhau

Một message có `quantity: 2` và `currency: "VND"` có thể khớp kiểu dữ liệu, nhưng chưa chắc khớp ý nghĩa mà consumer hiểu.

Ví dụ producer phát:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ORD-201",
  "quantity": 5
}
```

Nếu trước đây `quantity` nghĩa là “5 sản phẩm” nhưng giờ nghĩa là “5 thùng hàng”, schema không đổi và type matcher vẫn có thể pass. Inventory có thể giữ sai số lượng hàng.

Cần phân tách:

- **Cú pháp/shape:** field, kiểu, cấu trúc JSON/Avro/Protobuf.
- **Ngữ nghĩa:** ý nghĩa, đơn vị đo, điều kiện phát event, trạng thái nghiệp vụ.
- **Vận chuyển:** đích, partition/key, thứ tự trong phạm vi được bảo đảm, retry.
- **Hệ quả:** side effect mà consumer thực hiện sau khi xử lý event.

Contract testing kiểm soát tốt phần shape và những ràng buộc ngữ nghĩa có thể mã hóa thành kỳ vọng. Business logic test, integration test, schema test và quan sát thực tế bổ sung các phần còn lại.

Một quy ước cần ghi rõ cho `OrderPlaced`:

```text
Event type: OrderPlaced
Meaning: Đơn được xác nhận theo trạng thái nghiệp vụ quy định;
         không phải chỉ là người dùng đang mở trang thanh toán.
orderId:  ID duy nhất của đơn.
quantity: Số đơn vị sản phẩm trong từng line, phải là số nguyên dương.
occurredAt: Thời điểm sự kiện được tạo, UTC ISO-8601.
eventId:  ID duy nhất của sự kiện, giúp nhận diện message giao lại.
```

Nếu event được phát trước khi transaction lưu đơn commit, consumer có thể xử lý một event về đơn chưa tồn tại. Đây không phải lỗi shape mà Pact message contract tự chứng minh. Cần thiết kế xuất bản đáng tin cậy (chẳng hạn transactional outbox) và kiểm thử luồng nghiệp vụ thích hợp.

## 13. Vai trò owner của schema không thay đổi vai trò Pact

Có những tổ chức để **producer sở hữu schema** trong schema registry và quyết định tiến hóa schema. Điều đó không mâu thuẫn với việc **consumer sở hữu Pact** trong consumer-driven contract testing:

- Producer chịu trách nhiệm chất lượng và tính ổn định của event công bố.
- Consumer công bố cách mình phụ thuộc event ở dạng Pact.
- Schema registry quản lý định dạng/compatibility theo luật của Avro, Protobuf hoặc JSON Schema.
- Pact Broker quản lý hợp đồng và kết quả verification theo các ứng dụng, phiên bản và môi trường.

Hai công cụ xác minh những điều khác nhau:

| Hạng mục | Schema registry / schema validation | Pact message contract |
|---|---|---|
| Trọng tâm | Định dạng/schema và quy tắc compatibility của schema | Dữ liệu consumer cụ thể cần và producer có thể phát |
| Thường quản lý bởi | Chủ sở hữu schema hoặc nền tảng | Consumer và provider cùng tham gia quy trình Pact |
| Phát hiện | Kiểu/field không khớp luật schema | Mismatch với những field/matcher consumer phụ thuộc |
| Không tự bảo đảm | Handler nghiệp vụ hiểu đúng tất cả giá trị | Routing, broker delivery, thứ tự, retry và mọi luật schema khác |

Nếu hệ thống dùng cả hai, nên đưa schema compatibility test và Pact provider verification vào cùng pipeline, thay vì xem một phép kiểm tra là thay thế hoàn toàn phép còn lại.

## 14. Spring Cloud Contract: một cách tổ chức ownership khác

Spring Cloud Contract cũng hỗ trợ hợp đồng message trong hệ sinh thái Spring, nhưng quy trình thường **provider-driven**: producer/provider quản lý contract DSL, sinh test để xác minh provider và tạo stub cho consumer.

Ví dụ Groovy DSL mang tính minh họa:

```groovy
Contract.make {
    description "order-service publishes OrderPlaced"
    label "orderPlacedV1"

    input {
        triggeredBy("emitOrderPlaced()")
    }

    outputMessage {
        sentTo("orders.events")
        headers {
            messagingContentType(applicationJson())
        }
        body(
            eventType: "OrderPlaced",
            schemaVersion: 1,
            orderId: "ORD-201",
            lines: [[sku: "KB-42", quantity: 2]]
        )
    }
}
```

Ở đây:

- `triggeredBy(...)` diễn tả cách kích hoạt producer trong test.
- `outputMessage` mô tả nội dung/kênh/metadata mà contract mong đợi.
- Provider build có thể sinh test và tạo stub liên quan để consumer test.

Để chạy thật, dự án cần cấu hình plugin Spring Cloud Contract, messaging framework, trigger method, stub/matcher cho dữ liệu động và các dependency tương ứng. Đoạn DSL minh họa không làm Kafka tự xuất bản message và không tự tạo hệ thống retry.

So sánh:

| Câu hỏi | Pact consumer-driven | Spring Cloud Contract thường gặp |
|---|---|---|
| Ai khởi đầu yêu cầu? | Consumer định nghĩa những gì mình dùng | Provider duy trì contract DSL |
| Bên nào phải xác minh? | Message producer là Pact provider | Producer/provider chạy test sinh từ contract |
| Consumer test dùng gì? | Message từ Pact consumer test | Stub/stub runner được sinh |
| Quản lý kết quả theo version | Pact Broker với Pact và verification result | Artifact/stub version cùng CI policy |
| Vai trò thực tế của producer/consumer | Không đổi | Không đổi |

Công cụ quyết định **quy trình lưu và kiểm tra contract**, không thay đổi thực tế rằng order-service phát event và inventory-service xử lý event. Một lần sinh stub Spring Cloud Contract cũng không tự đồng nghĩa đã publish Pact verification result lên Pact Broker.

## 15. Chọn phiên bản và phát hiện thay đổi phá vỡ tích hợp

Trong hệ thống event-driven, các consumer có thể chạy nhiều version cùng lúc; message cũ có thể còn trong broker hoặc được replay sau nhiều ngày. Vì thế cần chính sách tiến hóa event:

1. Đặt version của event/schema rõ ràng và định nghĩa nơi lưu version (body hoặc metadata).
2. Xác định field bắt buộc, field tùy chọn, cách diễn giải `null` và unknown fields.
3. Không đổi ý nghĩa field mà chỉ giữ kiểu để tránh tăng version.
4. Khi cần breaking change, cung cấp đường nâng cấp consumer hoặc hỗ trợ song song event version trong giai đoạn chuyển tiếp.
5. Xác minh producer với Pact của những consumer versions còn hoạt động.
6. Không xóa decoder của phiên bản cũ khi vẫn có khả năng replay event cũ.
7. Gắn provider verification result vào version producer build chính xác.

Ví dụ:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "orderId": "ORD-201",
  "lines": [
    {"productCode": "KB-42", "units": 2}
  ]
}
```

Nếu inventory v1 chỉ đọc `sku` và `quantity`, việc đổi sang `productCode` và `units` có nguy cơ phá vỡ nó. Chỉ thay `schemaVersion` thành 2 không giúp inventory v1 hiểu message mới. Cần kế hoạch tương thích: giữ event v1 trong giai đoạn chuyển tiếp, triển khai decoder v2 trước, hoặc thiết kế cơ chế version/routing riêng và kiểm thử những version consumer thực sự hoạt động.

### Ma trận tương thích minh họa

| Consumer version | Producer v1 | Producer v2 |
|---|---|---|
| inventory v1 (cần `sku`/`quantity`) | PASS | FAIL nếu producer v2 chỉ phát field mới |
| inventory v2 (hiểu cả v1 và v2) | PASS nếu có decoder v1 | PASS |

Dữ liệu trong bảng là **giả định minh họa**; trạng thái PASS/FAIL thật phải đến từ interaction và provider verification thực tế, không được suy ra chỉ từ tên version.

## 16. Pact Broker kết nối release của hai phía thế nào?

Với Pact Broker, `inventory-service` publish Pact dưới consumer version; `order-service` verify rồi publish result dưới provider version. Sau đó release gate như `can-i-deploy` đánh giá tổ hợp phiên bản cần triển khai, dựa trên những record phù hợp.

```mermaid
sequenceDiagram
    participant I as inventory-service CI
    participant P as Pact Broker
    participant O as order-service CI
    participant R as Release pipeline
    I->>P: Publish Pact, inventory version
    O->>P: Fetch selected Pact(s)
    P-->>O: OrderPlaced expectations
    O->>O: Verify actual producer output
    O->>P: Publish result + order version
    R->>P: can-i-deploy target version/environment
    P-->>R: Compatible / incompatible / unknown
    R->>R: Deploy only when policy permits
```

Điểm cần kiểm soát:

- Tên `provider` trong Pact phải đúng là `order-service`, tên `consumer` đúng là `inventory-service` cho event `OrderPlaced`.
- Consumer publish Pact từ **version cụ thể**, không chỉ file không rõ nguồn.
- Producer verification chạy trên **build cụ thể** và publish result với provider version bất biến.
- Broker selectors phải chọn những Pact cần hỗ trợ, gồm consumer versions đang deploy hoặc sắp phát hành theo chính sách.
- Release gate phân biệt PASS, FAIL và UNKNOWN, không tự suy UNKNOWN thành PASS.
- Sau triển khai thành công, pipeline ghi nhận version đã triển khai để những lần kiểm tra sau có dữ liệu chính xác.

Bằng chứng này giúp giảm lỗi do thay đổi payload. Nó không chứng minh producer publish đúng topic trong production nếu test không đi qua Kafka, cũng không đảm bảo broker không mất kết nối hoặc message không bị giao lại.

## 17. Những điều Pact message contract không tự bảo đảm

Contract test giỏi ở chỗ so khớp **dữ liệu mà bên nhận phụ thuộc**. Nhưng một hệ thống bất đồng bộ còn cần kiểm tra:

### 17.1. Routing, topic và message key

Payload đúng nhưng publish vào `orders.archive` thay vì `orders.events` sẽ không tới consumer đúng subscription. Nếu sử dụng Kafka key để bảo đảm các event cùng aggregate được sắp trong một partition, việc đổi key cũng có thể phá vỡ giả định xử lý.

**Kiểm thử bổ sung:** integration test sử dụng Kafka/RabbitMQ test environment, publish bằng adapter thật, đọc bằng consumer đúng topic/queue và xác nhận key/header.

### 17.2. Retry và dead-letter queue

Consumer có thể lỗi khi kết nối database. Message broker và Spring listener có cơ chế retry, backoff, commit/ack và dead-letter. Không thể chứng minh chính sách đó chỉ bằng một Pact payload example.

**Kiểm thử bổ sung:** cố tình làm handler lỗi, xác minh retry/ack/DLQ theo quy tắc vận hành.

### 17.3. Trùng lặp và idempotency

Với delivery theo mô hình at-least-once, consumer có thể nhận lại cùng một `eventId`. Contract có thể yêu cầu `eventId` xuất hiện, nhưng **không tự chứng minh** consumer chỉ giữ kho một lần.

**Kiểm thử bổ sung:** giao cùng event hai lần, xác minh persistence/side effect có tính idempotent. Có thể dùng unique constraint, processed-event table hoặc cơ chế tương đương theo thiết kế.

### 17.4. Thứ tự và eventual consistency

Kafka bảo đảm thứ tự trong **một partition**, không phải một thứ tự toàn cục giữa mọi topic/partition. Nếu ứng dụng cần xử lý `OrderPlaced` trước `OrderCancelled`, phải kiểm tra key/partition, logic version, state machine hoặc khả năng xử lý event đến trễ.

**Kiểm thử bổ sung:** sequence/integration test với nhiều event, duplicate, out-of-order và timeout.

### 17.5. Tính nguyên tử của DB và việc publish event

Nếu order-service ghi đơn vào database rồi crash trước khi publish `OrderPlaced`, inventory không nhận được event dù schema/contract hoàn toàn hợp lệ. Thiết kế outbox hoặc cơ chế đảm bảo publish đáng tin cậy cần được kiểm tra riêng.

**Kết luận:** message contract là một lớp của chiến lược kiểm thử, không phải toàn bộ chiến lược chất lượng hệ thống bất đồng bộ.

## 18. Những nhầm lẫn thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
|---|---|---|
| “Producer Kafka luôn là Pact consumer vì nó tạo event” | **Sai** | Trong message consumer-driven contract, bên **đọc và dùng** event là Pact consumer; bên **tạo event** là Pact provider |
| “Kafka broker là Pact provider” | **Thường sai** | Broker chuyển phát; provider của payload contract thường là service tạo message |
| “Service có một vai trò Pact cố định cho mọi tích hợp” | **Sai** | Vai trò thay đổi theo mỗi interaction |
| “Consumer Pact test xanh thì producer chắc chắn phát đúng JSON” | **Sai** | Cần provider verification trên message producer thực |
| “Producer verification xanh thì Kafka routing chắc chắn đúng” | **Sai** | Cần test với broker/config thực tế cho topic, key, group, retry |
| “Thêm field mới luôn phá hợp đồng” | **Không nhất thiết** | Thường tương thích nếu consumer có thể bỏ qua field lạ và ngữ nghĩa không đổi |
| “Schema registry đã kiểm tra nên không cần Pact” | **Không hoàn toàn** | Schema validation và consumer-specific contract phát hiện các lớp lỗi khác nhau |
| “Event v2 có version mới nên consumer v1 tự đọc được” | **Sai** | Phải có decoder/tương thích hoặc cách triển khai song song rõ ràng |
| “Pact pass chứng minh business workflow end-to-end đúng” | **Sai** | Pact bảo vệ tương tác cụ thể; workflow cần integration/E2E |
| “Spring Cloud Contract đổi vai trò producer và consumer” | **Sai** | Công cụ thay quy trình quản lý contract, không thay hướng dữ liệu |

## 19. Checklist phân định vai trò trước khi viết message Pact

Với mỗi sự kiện, hãy trả lời:

- [ ] Event này diễn tả **sự thật đã xảy ra** hay là một **command yêu cầu thực hiện**? Có ghi rõ ý nghĩa không?
- [ ] Service nào **thực sự tạo và publish** message? Đó là producer và thường là Pact provider của message contract.
- [ ] Service nào **thực sự đọc và dùng** message? Đó là message consumer và là Pact consumer trong consumer-driven Pact.
- [ ] Có nhiều consumer không? Mỗi consumer phụ thuộc những field nào?
- [ ] Tên Pact provider/consumer có phản ánh đúng hai bên của **interaction này** không?
- [ ] Payload, headers và envelope được phân biệt rõ? Trường nào nằm ở đâu?
- [ ] Consumer test có đưa message Pact vào decoder/handler thực không, hay chỉ assert JSON fixture tự viết?
- [ ] Producer verification có tạo message bằng factory/serializer production không, hay chỉ trả một JSON hard-code?
- [ ] Provider state/trigger có tái lập được mà không phụ thuộc interaction trước không?
- [ ] Có quy tắc version, required/optional/null, default và unknown fields không?
- [ ] Pact và verification result có được gắn với consumer/producer version đúng trong Broker không?
- [ ] Topic, key, retry, idempotency, ordering và outbox có integration tests bổ sung không?
- [ ] CI/CD dùng kết quả tương thích để phát hiện breaking change trước khi deploy không?

## 20. Bài tập tình huống

### Tình huống A — Nhầm vai trò vì tên service

`payment-service` gọi HTTP `order-service` để kiểm tra đơn, sau đó phát event `PaymentCompleted` mà `order-service` đọc.

**Câu hỏi:** Ai là Pact consumer và provider của hai ranh giới?

**Đáp án:** Với HTTP “payment gọi order”, `payment-service` là Pact consumer, `order-service` là provider. Với event `PaymentCompleted`, `order-service` là Pact consumer vì nó đọc sự kiện; `payment-service` là Pact provider vì nó tạo message. Hai vai trò đảo chiều theo ranh giới.

### Tình huống B — Producer chỉ kiểm tra KafkaTemplate

Producer có unit test:

```java
verify(kafkaTemplate).send(anyString(), anyString());
```

Consumer Pact cần `quantity` integer nhưng producer phát chuỗi `"2"`.

**Câu hỏi:** Test trên có phát hiện được lỗi không?

**Đáp án:** Không. Nó chỉ kiểm tra một lời gọi tới KafkaTemplate ở mức rất khái quát, không chứng minh content của message thỏa contract. Cần producer verification lấy body được serialize thực và so khớp với Pact của consumer.

### Tình huống C — Message đúng body nhưng sai topic

Order-service phát đúng `OrderPlaced` vào `orders.old`; inventory chỉ subscribe `orders.events`. Pact message provider verification PASS.

**Câu hỏi:** Đây có phải mâu thuẫn không?

**Đáp án:** Không. Pact message content verification có thể không tương tác với broker và không kiểm tra topic/subscription thực tế. Cần integration test chứng minh producer publish và consumer receive đúng destination/key/headers.

### Tình huống D — Có hai consumer với nhu cầu khác nhau

Inventory chỉ cần `lines[].sku` và `lines[].quantity`. Billing cần `totalMinor` và `currency`. Producer đề xuất bỏ `currency`.

**Câu hỏi:** Có thể bỏ vì inventory không dùng không?

**Đáp án:** Không thể kết luận từ inventory contract. Billing phụ thuộc `currency`, nên provider cần verify cả các Pact liên quan; bỏ field có thể phá billing dù inventory hoàn toàn không ảnh hưởng.

### Tình huống E — Consumer đã được nâng version nhưng còn event cũ

Inventory v2 chỉ đọc `OrderPlaced` v2. Kafka còn các event v1 sẽ được replay sau sự cố.

**Câu hỏi:** Pact v2 pass đã đủ an toàn chưa?

**Đáp án:** Chưa. Cần chính sách decoder/compatibility cho event v1, kiểm thử replay và retention, hoặc cách di trú rõ ràng. Hợp đồng version mới không tự bảo đảm consumer vẫn xử lý được dữ liệu lịch sử.

### Tình huống F — Một sự kiện được tạo trước khi transaction commit

Order-service tạo `OrderPlaced` đúng schema rồi publish; sau đó transaction lưu đơn bị rollback. Inventory giữ hàng cho đơn không tồn tại.

**Câu hỏi:** Pact có bắt lỗi này không?

**Đáp án:** Không tự động. Contract chứng minh hình dạng message trong trạng thái được mô tả; tính nguyên tử giữa DB và publish cùng consistency của workflow cần kiểm thử thiết kế outbox/transaction và integration riêng.

## Kết luận

**Trong hợp đồng sự kiện theo Pact consumer-driven, bên nhận và xử lý message là Pact consumer; bên tạo message là Pact provider, thường chính là message producer.** Một service có thể giữ các vai trò khác nhau trên những ranh giới giao tiếp khác nhau. Kafka hoặc RabbitMQ đóng vai trò hạ tầng chuyển phát, không mặc nhiên là provider của hợp đồng dữ liệu.

Quy trình đáng tin cậy là: consumer mô tả đúng những field/metadata mình phụ thuộc và kiểm thử handler thực → producer xác minh nội dung message do code thật tạo ra → Pact Broker lưu hợp đồng và kết quả theo phiên bản → CI/CD đánh giá tương thích trước deploy. Các kiểm thử về topic, key, delivery, retry, ordering, idempotency và consistency vẫn cần thực hiện ở tầng integration hoặc workflow. Phân vai chính xác giúp từng nhóm biết **ai công bố kỳ vọng, ai phải chứng minh khả năng đáp ứng, và thay đổi nào có thể phá vỡ tích hợp**.

