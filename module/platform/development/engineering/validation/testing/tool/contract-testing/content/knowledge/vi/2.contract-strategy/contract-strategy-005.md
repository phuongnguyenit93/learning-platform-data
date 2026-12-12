# Hợp đồng cho HTTP đồng bộ và thông điệp bất đồng bộ

Trong một hệ thống microservices Java/Spring, không phải mọi tích hợp đều là lời gọi REST. Có dịch vụ gọi API và chờ phản hồi ngay; có dịch vụ xuất bản sự kiện lên Kafka hoặc một message broker để dịch vụ khác xử lý sau. **Cả hai đều có hợp đồng**, nhưng đối tượng được kiểm thử, chiều phụ thuộc và những kiểu lỗi có thể xảy ra khác nhau.

Giả sử hệ thống bán hàng có ba dịch vụ:

- `order-service` quản lý đơn hàng, đồng thời là **consumer** khi gọi HTTP đến `catalog-service`.
- `catalog-service` là **provider** HTTP, trả về thông tin sản phẩm.
- Sau khi xác nhận đơn, `order-service` phát sự kiện `OrderPlaced`; `inventory-service` nhận sự kiện đó để giữ tồn kho. Ở tương tác này, `order-service` là **message producer/provider**, còn `inventory-service` là **message consumer**.

Nếu chỉ kiểm thử thành công API của catalog và hàm publish của order, ta vẫn chưa biết order có hiểu response catalog hay inventory có đọc đúng sự kiện được phát không. Contract testing đưa kỳ vọng của hai phía vào các phép xác minh tự động. Với Java/Spring, Pact, Pact Broker và Spring Cloud Contract là những công cụ thường dùng cho công việc này.

Mục tiêu bài học là xác định hợp đồng nào cần thiết cho từng kiểu giao tiếp, biết cách xây dựng tương tác kiểm thử tiêu biểu, quản lý thay đổi an toàn và đặt các phép xác minh vào CI/CD. Đây là bài về **chiến lược lựa chọn và thiết kế hợp đồng**; ví dụ mã ngắn nhằm minh họa ý tưởng, còn chi tiết cấu hình phụ thuộc phiên bản thư viện và hạ tầng của dự án.

## 1. Hai kiểu tích hợp, hai đơn vị hợp đồng

### HTTP đồng bộ: request dẫn đến response

Client chủ động gửi request đến một endpoint và quan sát response trong cùng một lần trao đổi. Bản hợp đồng cần mô tả điều consumer gửi **và** điều consumer kỳ vọng nhận về.

```mermaid
sequenceDiagram
    participant O as order-service (HTTP consumer)
    participant C as catalog-service (HTTP provider)
    O->>C: GET /api/products/KB-42
    C-->>O: 200 + product JSON
    Note over O,C: Hợp đồng ràng buộc request và response
```

Một hợp đồng HTTP thường bao gồm:

1. HTTP method và đường dẫn endpoint; các query parameter cần thiết.
2. Request header và request body nếu có.
3. Response status, các header liên quan và những field trong response body mà consumer dựa vào.
4. Điều kiện dữ liệu (`provider state`) để provider tạo ra kết quả có thể lặp lại.
5. Quy tắc đối sánh: giá trị phải bằng nhau, đúng kiểu, đúng định dạng hoặc thỏa biểu thức mẫu.

Ví dụ, order cần SKU, giá và đơn vị tiền tệ. Nó có thể không quan tâm provider lưu sản phẩm ở bảng nào, dùng ORM gì hay trả thêm thông tin SEO trong JSON. Những chi tiết không ảnh hưởng consumer thường không nên bị khóa thành điều kiện bắt buộc của hợp đồng.

### Bất đồng bộ: producer phát message, consumer nhận sau

Producer xuất bản một message hoặc event mà không chờ consumer xử lý xong trong cùng chu kỳ request. Bản hợp đồng thường mô tả **nội dung và metadata của thông điệp mà consumer có thể nhận**, đồng thời cần xác định các quy tắc chuyển giao liên quan như destination, routing key và schema version.

```mermaid
sequenceDiagram
    participant O as order-service (message producer)
    participant B as Message broker
    participant I as inventory-service (message consumer)
    O->>B: Publish OrderPlaced
    B-->>O: Broker xác nhận nhận message
    B-->>I: Deliver OrderPlaced
    I->>I: Validate, reserve inventory
    Note over O,I: Producer không nhận trực tiếp kết quả nghiệp vụ của consumer
```

Đối với message, vai trò dễ bị nhầm:

- **Provider của hợp đồng message** là thành phần có khả năng **tạo ra** message thực tế, thường là producer.
- **Consumer của hợp đồng message** là thành phần **đọc và sử dụng** message, chẳng hạn inventory-service.
- Consumer có thể phát biểu kỳ vọng dựa trên field mà nó dùng; producer cần xác minh có thể tạo message thỏa kỳ vọng đó.
- Nếu consumer sau đó phát một event khác, nó lại trở thành producer/provider của một hợp đồng **khác**.

Một message hợp lệ về JSON chưa chắc được nhận đúng: publish lên sai topic, dùng message key sai hoặc đổi headers có thể làm consumer không thấy nó. Phần payload là lõi của message contract; phần transport cần được kiểm tra bằng cơ chế phù hợp với broker và loại hợp đồng.

### Bảng so sánh

| Khía cạnh | HTTP đồng bộ | Message/event bất đồng bộ |
|---|---|---|
| Ai khởi đầu? | HTTP consumer gửi request | Producer tạo và publish message |
| Đơn vị giao tiếp | Request + response cùng một tương tác | Một message/event; có thể là chuỗi các sự kiện độc lập |
| Bên nhận cần gì? | Status, headers, body trả về đúng kỳ vọng | Message body, headers, key, version và ý nghĩa event đúng kỳ vọng |
| Cách biểu diễn lỗi | Thường dùng HTTP status và error response | NACK/retry/DLQ, consumer error, hoặc event phản hồi riêng |
| Phụ thuộc thời gian | Consumer thường chờ response/timeout | Producer thường không chờ xử lý nghiệp vụ phía consumer |
| Phiên bản | Endpoint, request/response schema, hành vi | Event type, payload schema, envelope, routing, schema version |
| Vùng contract test bao phủ tốt | Lời gọi API và phản hồi cụ thể | Hình dạng và dữ liệu message mà producer phát / consumer đọc |
| Vùng cần kiểm thử bổ sung | Mạng, auth thực tế, timeout, tải, chuỗi nghiệp vụ | Broker thật, phân vùng, thứ tự, trùng lặp, retry, DLQ, eventual consistency |

Điểm phân biệt cốt lõi: **HTTP contract hỏi “khi tôi gọi như thế này, bạn có trả lời như tôi cần không?”; message contract hỏi “khi sự kiện này xảy ra, bạn có phát ra dữ liệu mà tôi xử lý được không?”**.

## 2. Một tình huống xuyên suốt

Hệ thống dùng hai ranh giới giao tiếp:

```mermaid
flowchart LR
    O["order-service"]
    C["catalog-service"]
    B[("Kafka: orders.events")]
    I["inventory-service"]
    O -->|"HTTP GET /api/products/{sku}"| C
    O -->|"Publish OrderPlaced"| B
    B -->|"Consume OrderPlaced"| I
```

Khi khách đặt một bàn phím SKU `KB-42`, order-service lấy giá từ catalog-service để tính tổng tiền. Khi đơn được chấp nhận, order-service phát `OrderPlaced` để inventory-service giữ hàng. Ta sẽ thiết kế **hai hợp đồng tách biệt**:

- Hợp đồng HTTP giữa **order-service ↔ catalog-service**.
- Hợp đồng event giữa **inventory-service ↔ order-service**, với inventory là bên nhận cần đảm bảo khả năng đọc message.

Một bản hợp đồng thường không nên gom cả chuỗi gọi HTTP rồi phát Kafka thành một khẳng định duy nhất. Tách theo ranh giới giúp biết dịch vụ nào làm sai kỳ vọng nào. Các vấn đề về thứ tự và tính nhất quán của toàn luồng sẽ được kiểm thử ở lớp integration hoặc end-to-end.

## 3. Thiết kế hợp đồng HTTP theo nhu cầu consumer

### 3.1. Bắt đầu từ code sử dụng response

Giả sử order-service cần dữ liệu sau:

```http
GET /api/products/KB-42 HTTP/1.1
Accept: application/json
```

Response đáp ứng hợp đồng:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "KB-42",
  "priceMinor": 129000,
  "currency": "VND",
  "available": true
}
```

Trong ví dụ này, `priceMinor` là **số tiền ở đơn vị nhỏ nhất được hệ thống quy ước**, còn `currency` xác định loại tiền. Việc ghi rõ đơn vị hạn chế lỗi diễn giải giá. Consumer sử dụng `sku`, `priceMinor`, `currency` và `available` nên cả bốn cần xuất hiện trong contract. Các field khác của catalog-service không nhất thiết phải ràng buộc.

Các điều kiện tiêu biểu:

| Thành phần | Kỳ vọng của order-service | Lý do |
|---|---|---|
| Request method | `GET` | Đọc dữ liệu sản phẩm |
| Path | `/api/products/KB-42` | Xác định đúng tài nguyên |
| Accept | `application/json` | Định dạng consumer hỗ trợ |
| Response status | `200` khi SKU tồn tại | Phân biệt nhánh thành công |
| Response `sku` | Chuỗi đúng SKU được yêu cầu | Bảo vệ việc ánh xạ sai sản phẩm |
| Response `priceMinor` | Số nguyên không âm, theo quy ước miền | Consumer dùng để tính tiền |
| Response `currency` | Mã tiền tệ được hỗ trợ | Không cộng nhầm các đơn vị tiền |
| Response `available` | Boolean | Consumer quyết định tiếp nhận đơn |

Hợp đồng ở tầng cú pháp có thể xác minh kiểu số nguyên; quy tắc `priceMinor >= 0`, tính hợp lệ của tiền tệ hoặc các quy tắc tính giá đôi khi cần thêm test nghiệp vụ. Đừng giả định type matcher đã chứng minh mọi ràng buộc miền.

### 3.2. Phía consumer: Pact kiểm tra client và phát hành hợp đồng

Trong Pact, consumer dựng kỳ vọng về request/response với một mock server do Pact quản lý. Test **phải gọi HTTP client thực sự được ứng dụng dùng**, không chỉ kiểm tra giá trị JSON tự viết trong test. Khi client gửi sai method/path/header/body, mock server có thể phát hiện sự lệch.

Ví dụ phác thảo Pact JVM với DSL request-response:

```java
@Pact(consumer = "order-service", provider = "catalog-service")
public RequestResponsePact productLookup(PactDslWithProvider builder) {
    return builder
        .given("product KB-42 exists")
        .uponReceiving("order-service reads KB-42")
        .path("/api/products/KB-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "KB-42")
            .integerType("priceMinor", 129000)
            .stringValue("currency", "VND")
            .booleanType("available", true))
        .toPact();
}
```

Đây là phần định nghĩa interaction; test đầy đủ còn cần Pact JUnit extension, mock server và lời gọi client ứng dụng vào URL của mock server. Các API DSL và annotation chính xác có thể khác nhau giữa các phiên bản Pact JVM.

Chú ý lựa chọn matcher:

- `sku` là giá trị định danh gắn với request ví dụ, nên có thể ràng buộc chính xác.
- `priceMinor` cần đúng kiểu và đúng ý nghĩa nghiệp vụ; nếu consumer chỉ cần số nguyên hợp lệ, dùng matcher kiểu thay vì khóa toàn bộ giá của mọi sản phẩm.
- `currency` có thể cần kiểm tra tập tiền tệ được hỗ trợ; chỉ kiểm tra `stringType` sẽ quá yếu nếu consumer chỉ hỗ trợ VND.
- Field `available` là boolean; test khác có thể cần trường hợp hết hàng.
- Đừng khóa tất cả header hạ tầng (như Date, Server) nếu consumer không sử dụng.

Ngoài response `200`, nếu order-service phân biệt “không tìm thấy sản phẩm”, hãy định nghĩa tương tác `404` cùng định dạng lỗi tương ứng. Chỉ viết happy path sẽ để trống chính các nhánh mà consumer cần xử lý.

### 3.3. Phía provider: xác minh implementation thực

Provider verification cần đưa request từ hợp đồng vào API catalog-service thật trong môi trường kiểm thử, sau đó so sánh response với kỳ vọng. Để ổn định:

1. Thiết lập `provider state` “product KB-42 exists” bằng dữ liệu test hoặc repository giả kiểm soát được.
2. Khởi tạo ứng dụng Spring với HTTP layer/serialization mà consumer sử dụng.
3. Chạy Pact provider verification trên các hợp đồng cần hỗ trợ.
4. Publish kết quả verification kèm phiên bản provider khi dùng Pact Broker.

Provider state là điều kiện chuẩn bị dữ liệu cho phép xác minh, **không phải** một HTTP header hay query parameter trong request nghiệp vụ. Phải cô lập state giữa các interaction để test không phụ thuộc dữ liệu chạy trước đó.

Đoạn kiểm thử controller nội bộ trả đúng object Java chưa đủ để kiểm tra wire format. Contract test HTTP nên đi qua đường serialization thực tế của Spring để phát hiện đổi tên field, enum hay `null`.

## 4. Thiết kế hợp đồng cho sự kiện bất đồng bộ

### 4.1. Chọn đúng event và diễn tả ý nghĩa

Sau khi đơn đã được hệ thống order-service tiếp nhận, producer phát `OrderPlaced`. Tên sự kiện nên biểu đạt **một sự thật đã xảy ra**. Một event được phát trước khi giao dịch lưu đơn thực sự được cam kết sẽ dễ gây lệch trạng thái. Cơ chế publish đáng tin cậy (ví dụ transactional outbox) là bài toán thiết kế hệ thống cần kiểm tra thêm, ngoài hình dạng hợp đồng.

Payload minh họa:

```json
{
  "eventId": "99a91e30-5215-4ae0-ae7e-8493d0cd731d",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-12-10T08:30:00Z",
  "aggregateId": "ORD-201",
  "data": {
    "orderId": "ORD-201",
    "lines": [
      { "sku": "KB-42", "quantity": 2 }
    ]
  }
}
```

Đối với inventory-service, những phần cần làm rõ gồm:

- `eventType` có đúng loại sự kiện mà handler xử lý?
- `schemaVersion` cho biết cách giải mã payload nào? Khi nhận version chưa biết, handler làm gì?
- `eventId` có định dạng phù hợp để hỗ trợ phát hiện message trùng?
- `aggregateId` và `data.orderId` có nhất quán với đơn hàng được đề cập?
- `lines[].sku` và `lines[].quantity` có kiểu và quy tắc miền phù hợp?
- `occurredAt` có UTC, định dạng ISO-8601 và ý nghĩa là thời điểm gì?

Những điều kiện như “số lượng phải lớn hơn 0”, “aggregateId trùng orderId” hoặc “eventId không trùng trong một lần xử lý” cần được mã hóa bằng matcher hoặc test nghiệp vụ tương ứng. Ví dụ JSON tự thân chưa chứng minh chúng.

### 4.2. Phân biệt ba lớp thỏa thuận

Khi nói “hợp đồng Kafka”, cần tách:

**Lớp dữ liệu (payload/schema).** Tên field, kiểu, cấu trúc, optionality, enum, phiên bản. Đây là lớp thường được biểu diễn rõ nhất trong Pact message contract hoặc schema contract.

**Lớp message envelope/metadata.** Event type, timestamp, trace ID, correlation ID, content type và các header ứng dụng. Có hệ thống nhúng chúng vào body; có hệ thống đặt trong broker headers. Hợp đồng phải xác định đúng vị trí mà consumer thực sự đọc.

**Lớp chuyển phát (transport).** Topic/queue/exchange, key/partition, routing, delivery semantics, retries, dead-letter queue và cách consumer group được cấu hình. Không phải công cụ contract testing nào cũng xác minh đầy đủ lớp này khi chạy mà không có broker; cần integration test với Kafka/RabbitMQ thật hoặc môi trường test tương đương.

Ví dụ một quy ước có thể là:

| Yếu tố | Ví dụ | Ai cần thống nhất? |
|---|---|---|
| Topic | `orders.events` | Bên publish và cấu hình subscription |
| Key | `ORD-201` (order ID) | Producer và consumer cần xử lý theo khóa |
| Event type | `OrderPlaced` | Router hoặc handler |
| Content type | `application/json` | Serializer/deserializer |
| Schema version | `1` | Bộ giải mã và quy tắc nâng phiên bản |
| Body | `eventId`, `data.orderId`, `data.lines[]` | Consumer phụ thuộc nội dung |
| Delivery | Có thể nhận lại message đã xử lý | Consumer và quy trình vận hành |

**Contract về body đúng không chứng minh broker đã route message đến consumer.** Vì thế, khi chiến lược yêu cầu xác nhận topic/key, hãy có kiểm thử transport riêng.

### 4.3. Phía message consumer: đọc đúng event thực sự mong đợi

Trong Spring, một consumer Kafka có thể nhận thông điệp qua `@KafkaListener`:

```java
@Component
public class OrderPlacedListener {
    private final ObjectMapper objectMapper;
    private final InventoryReservationService reservations;

    public OrderPlacedListener(ObjectMapper objectMapper,
                               InventoryReservationService reservations) {
        this.objectMapper = objectMapper;
        this.reservations = reservations;
    }

    @KafkaListener(topics = "orders.events", groupId = "inventory-service")
    public void onMessage(ConsumerRecord<String, String> record)
            throws JsonProcessingException {

        OrderPlacedEvent event =
            objectMapper.readValue(record.value(), OrderPlacedEvent.class);

        if (!"OrderPlaced".equals(event.eventType())) {
            return;
        }

        reservations.reserveOnce(
            event.eventId(),
            event.data().orderId(),
            event.data().lines()
        );
    }
}
```

Mã minh họa giả định đã có các record `OrderPlacedEvent`/`OrderPlacedData` và service `reserveOnce`. Trong hệ thống thật, `reserveOnce` cần bảo vệ tính idempotent bằng lưu trữ đáng tin cậy và transaction phù hợp; tên phương thức không tự tạo ra thuộc tính đó.

Một consumer contract test nên đưa **message body và metadata mẫu được kiểm soát** vào code xử lý/decoder thực của inventory-service, rồi xác minh handler xử lý chúng như mong đợi. Không chỉ assert rằng JSON là hợp lệ: JSON có thể hợp lệ nhưng thiếu field mà logic giữ kho phụ thuộc.

Ví dụ các nhánh kiểm thử độc lập:

- `OrderPlaced` v1 với hai dòng hàng → handler đọc được đúng SKU và quantity.
- Cùng `eventId` được giao lại → cơ chế idempotency không giữ kho hai lần (test nghiệp vụ/tích hợp).
- `schemaVersion` không hỗ trợ → hành vi từ chối/quarantine có chủ đích, không diễn giải sai.
- Trường tùy chọn mới xuất hiện → consumer đang dùng version cũ vẫn deserialize được nếu đó là mục tiêu tương thích.

### 4.4. Message contract với Pact

Trong cách tiếp cận consumer-driven, inventory-service công bố mẫu message mà nó cần. Pact hỗ trợ message interactions; API cụ thể phụ thuộc phiên bản Pact specification và Pact JVM. Ý tưởng diễn ra theo hai phía:

1. **Consumer test:** mô tả `OrderPlaced` với matcher thích hợp rồi dùng message do Pact cung cấp để chạy code consumer; kết quả tạo ra pact file.
2. **Producer/provider verification:** gọi một trigger/hàm ở order-service có thể tạo ra message đại diện, thu được content/metadata đã phát và so sánh với pact.
3. **Broker/CI:** publish pact và kết quả verification kèm phiên bản, rồi đánh giá tổ hợp consumer/producer trước khi deploy.

Một dạng khai báo ý tưởng của Pact JVM message DSL:

```java
@Pact(consumer = "inventory-service", provider = "order-service")
public MessagePact orderPlacedContract(MessagePactBuilder builder) {
    return builder
        .expectsToReceive("OrderPlaced version 1")
        .withContent(new PactDslJsonBody()
            .uuid("eventId")
            .stringValue("eventType", "OrderPlaced")
            .integerType("schemaVersion", 1)
            .stringType("aggregateId", "ORD-201"))
        .toPact();
}
```

Đây là ví dụ rút gọn cho một phần envelope; trong bài kiểm thử thực cần khai báo thêm `data.lines` và những field mà inventory-service sử dụng, đồng thời cấu hình kiểm thử và provider verification theo **phiên bản Pact JVM đang cài đặt**. Matcher chỉ dựa vào kiểu số nguyên `schemaVersion` là chưa đủ nếu consumer chỉ giải mã version 1: trong trường hợp đó nên yêu cầu giá trị **1** một cách tường minh.

Hợp đồng message trong Pact nhìn chung xác minh **nội dung của message producer tạo ra**, không tự khởi chạy Kafka và chứng minh message đến đúng consumer group. Tính đúng đắn của topic, partition key và retry phải được bảo vệ bằng test transport/integration phù hợp.

### 4.5. Message contract với Spring Cloud Contract

Spring Cloud Contract có thể quản lý contract ở phía provider, dùng chúng để sinh bài test xác minh output message và sinh stub cho bên consumer. Với message, contract thường chỉ rõ một `triggeredBy` để kích hoạt producer và một `outputMessage` mong đợi.

Ví dụ Groovy DSL mang tính minh họa:

```groovy
Contract.make {
    description "order-service emits OrderPlaced v1"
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
            aggregateId: "ORD-201",
            data: [
                orderId: "ORD-201",
                lines: [[sku: "KB-42", quantity: 2]]
            ]
        )
    }
}
```

Trong một dự án cụ thể, để test được sinh chạy thành công cần cấu hình messaging integration, phương thức trigger, transformer/converter và matcher phù hợp cho các giá trị động như `eventId`, `occurredAt`. Chỉ viết file DSL không làm broker tự phát thông điệp.

Sự khác biệt về quy trình so với Pact là đáng chú ý:

- Với **Pact**, consumer định nghĩa kỳ vọng; producer xác minh rằng mình tạo được message phù hợp.
- Với **Spring Cloud Contract**, contract thường do producer/provider duy trì; từ contract sinh test cho provider và stub để consumer dùng.
- Cả hai đều đòi hỏi gắn contract/stub với phiên bản và phải kiểm tra implementation thật. Stub chưa được xác minh không phải bằng chứng tương thích.

## 5. Chọn mức ràng buộc cho từng kiểu hợp đồng

Một hợp đồng hiệu quả phải đủ mạnh để phát hiện phá vỡ tích hợp, đồng thời tránh khóa những chi tiết triển khai không ảnh hưởng bên nhận.

### 5.1. Chính xác ở nơi quyết định hành vi

Với HTTP, các giá trị thường cần chính xác gồm method, path, status của từng tình huống và field mà consumer diễn giải theo giá trị cụ thể. Ví dụ `currency = VND` cần được khóa nếu consumer chỉ tính toán bằng VND.

Với message, `eventType = OrderPlaced` và `schemaVersion = 1` có thể phải chính xác vì chúng quyết định consumer chọn handler hay decoder nào. Tên topic và key cũng cần kiểm tra ở mức phù hợp nếu chúng quyết định nơi message được nhận.

### 5.2. Linh hoạt ở nơi dữ liệu vốn thay đổi

Identifier, timestamp và giá trị phát sinh theo môi trường thường nên dùng matcher về kiểu, regex hoặc định dạng. Không nên yêu cầu mọi message có cùng `eventId`, cùng thời điểm hay cùng `orderId` chỉ vì fixture được tạo một lần.

Tuy nhiên, matcher linh hoạt không được làm mất logic nghiệp vụ. Nếu consumer yêu cầu `quantity` nguyên dương, chỉ kiểm tra kiểu integer mà cho qua số 0 hoặc âm là quá yếu. Nếu tính nhất quán giữa các field là một phần nghĩa nghiệp vụ, hãy thêm test phù hợp bên ngoài matcher đơn trường.

### 5.3. Tránh hợp đồng biến thành bản sao toàn bộ DTO

Giả sử producer thêm `customerLoyaltyTier` vào `OrderPlaced` nhưng inventory không đọc field này. Nếu deserializer của inventory hỗ trợ bỏ qua field không biết, thay đổi có thể tương thích mà không cần sửa contract consumer. Nếu mọi field đều bị bắt buộc bằng so sánh toàn bộ object, thay đổi vô hại cũng làm pipeline thất bại.

Ngược lại, xóa `data.lines[].quantity` hoặc đổi nó từ integer sang chuỗi có thể phá vỡ inventory và phải được phát hiện.

## 6. Quản lý phiên bản và thay đổi tương thích

### 6.1. HTTP: tiến hóa request và response

Những thay đổi có nguy cơ phá vỡ hợp đồng:

- Đổi `GET /api/products/{sku}` sang path khác mà không còn hỗ trợ path cũ.
- Đổi `priceMinor` từ integer sang object hoặc đổi đơn vị từ VND sang một đơn vị không được ghi rõ.
- Bắt buộc thêm header/request field mà consumer đang triển khai không gửi.
- Đổi status `404` thành `200` kèm body lỗi, khiến nhánh xử lý consumer sai.
- Đổi semantic của `available` mà không đổi schema.

Một cách tiến hóa an toàn thường là **giữ behavior cũ trong giai đoạn chuyển đổi**, thêm API/field mới, cho consumer migrate, kiểm chứng consumer cũ không còn chạy rồi mới loại bỏ path/field cũ. Khả năng tương thích thực tế phụ thuộc behavior deserialize và logic của từng consumer, không chỉ hình dạng JSON.

### 6.2. Message: schema version và event version

Với event bất đồng bộ, nhiều phiên bản consumer có thể chạy cùng lúc hoặc xử lý event tồn trong broker lâu hơn một chu kỳ deploy. Vì thế cần chính sách version rõ ràng:

- Tăng version khi ý nghĩa/shape thay đổi theo cách consumer cũ không thể hiểu; không chỉ đổi số mà thiếu decoder.
- Giữ đường đọc bản cũ trong khoảng thời gian phù hợp với retention và những consumer chưa nâng cấp.
- Khi thêm field, xác định nó là bắt buộc hay tùy chọn, có default hay không, và consumer có bỏ qua field lạ được không.
- Không tái sử dụng tên event cũ cho ý nghĩa nghiệp vụ khác. Đổi ý nghĩa là breaking change ngay cả khi schema không đổi.
- Với Avro, Protobuf hoặc JSON Schema, quy tắc compatibility của schema registry hữu ích nhưng không tự chứng minh handler nghiệp vụ chấp nhận event mới.

Ví dụ ma trận thay đổi:

| Thay đổi | HTTP | Message |
|---|---|---|
| Thêm field response/event không được dùng | Thường có thể tương thích nếu consumer chấp nhận unknown fields | Thường có thể tương thích nếu decoder chấp nhận unknown fields |
| Xóa field consumer đang đọc | Thường phá vỡ | Thường phá vỡ |
| Đổi kiểu integer thành string | Nguy cơ phá vỡ | Nguy cơ phá vỡ |
| Đổi ý nghĩa một field mà giữ nguyên kiểu | Có thể rất nguy hiểm | Có thể rất nguy hiểm |
| Đổi endpoint hoặc topic | Có thể khiến consumer không gọi tới | Có thể khiến message không đến consumer |
| Đổi enum/loại sự kiện | Phụ thuộc khả năng xử lý giá trị lạ | Phụ thuộc routing và decoder theo version |

### 6.3. Phiên bản của contract khác phiên bản của schema

Hợp đồng của một consumer chỉ chứa những tương tác consumer đó sử dụng. Schema registry có thể quản lý một schema chung cho tất cả producer/consumer, nhưng một schema “backward compatible” chưa đảm bảo consumer xử lý đúng giá trị enum, quantity hay metadata mới.

Khi cùng dùng Pact Broker, hãy lưu:

- Phiên bản build/commit của consumer công bố pact.
- Phiên bản build/commit của HTTP provider hoặc message producer đã verify pact.
- Kết quả verification tương ứng.
- Môi trường/phiên bản thực sự đang triển khai để đánh giá can-i-deploy.

Một kết quả provider verification xanh ở nhánh phát triển không tự chứng minh production chạy một tổ hợp tương thích nếu thông tin phiên bản và trạng thái deploy chưa chính xác.

## 7. Kiểm thử những thuộc tính ngoài hợp đồng

Contract testing không nên được dùng để khẳng định điều mà nó chưa kiểm chứng.

### 7.1. HTTP: timeout, retry và tính sẵn sàng

Pact HTTP có thể chứng minh consumer gửi request hợp lệ và provider trả body/status theo contract. Nó thường không tái hiện được lỗi DNS, TLS thực tế, mất mạng, timeout nhiều lớp hay chính sách retry. Các lỗi đó cần integration/resilience test.

Nếu một POST có side effect được retry, phải xem xét idempotency key và tác động của request lặp. Contract test có thể kiểm tra header và response được quy ước, nhưng bảo đảm không tạo giao dịch trùng thường cần test nghiệp vụ hoặc test tích hợp với persistence.

### 7.2. Message: delivery, ordering và idempotency

Broker có thể gửi lại message. Event có thể đến trễ hoặc bị xử lý không theo thứ tự toàn cục. Hợp đồng payload không tự xác minh:

- Cơ chế at-least-once delivery và việc consumer chấp nhận duplicate.
- Partition key khiến những event cùng aggregate đi qua cùng partition.
- Giới hạn thứ tự: Kafka chỉ bảo đảm thứ tự trong phạm vi một partition, tùy cấu hình và luồng gửi.
- Chiến lược retry, backoff và dead-letter queue khi consumer thất bại.
- Commit offset/ack sau khi ghi dữ liệu để tránh mất hoặc lặp tác vụ.
- Tính nguyên tử giữa cập nhật DB và publish event.

Vì vậy, với inventory-service, hãy có ít nhất một test cho xử lý duplicate `eventId`, một test lỗi tạm thời có retry phù hợp và test luồng với broker thật để xác minh topic, serializer, key và subscription. Đây là kiểm thử bổ sung, không nên nhồi toàn bộ vào một Pact message interaction.

### 7.3. Event có thể hợp schema nhưng sai thời điểm

Ví dụ, order-service phát `OrderPlaced` trước khi commit đơn. Inventory giữ hàng thành công nhưng order-service rollback, dẫn tới giữ hàng cho đơn không tồn tại. Cả message contract và schema có thể vẫn hoàn toàn hợp lệ.

Để tránh lỗi đó, cần kiểm tra chính sách phát event sau commit hoặc transactional outbox, cộng với kiểm thử tích hợp tính nhất quán. Đây là lý do contract test và end-to-end test phục vụ các câu hỏi khác nhau.

## 8. Đặt HTTP và message contract vào CI/CD

Một quy trình khả thi cho ví dụ ở trên:

```mermaid
flowchart TD
    A["order-service consumer test HTTP"]
    B["Publish HTTP pact"]
    C["catalog-service provider verification"]
    D["inventory-service consumer test message"]
    E["Publish message pact"]
    F["order-service message provider verification"]
    G["Pact Broker: version + verification results"]
    H{"can-i-deploy với môi trường đích?"}
    I["Cho phép deploy phiên bản tương thích"]
    J["Chặn và sửa hợp đồng/implementation"]
    A --> B --> C --> G
    D --> E --> F --> G
    G --> H
    H -->|"Có bằng chứng tương thích"| I
    H -->|"Thiếu hoặc thất bại"| J
```

Với Pact Broker, các pact và verification result cần gắn với phiên bản **thực** của từng bên. Lệnh `can-i-deploy` kiểm tra khả năng tương thích của các phiên bản cần triển khai dựa trên kết quả và deployment record; khi triển khai xong cần ghi nhận deployment/release để dữ liệu cho lần sau chính xác.

Nếu dùng Spring Cloud Contract thay Pact, pipeline tương đương thường gồm:

1. Provider build và chạy test được sinh từ hợp đồng.
2. Sinh, version và publish stub artifact cùng provider build.
3. Consumer lấy đúng phiên bản stub để chạy test tích hợp ở ranh giới.
4. Kiểm soát điều kiện phát hành theo kết quả provider/consumer và phiên bản tương ứng.

Hai cách không nhất thiết phải kết hợp cùng lúc cho một ranh giới. Điều quan trọng là chọn **một nguồn hợp đồng rõ ràng**, xác minh implementation và liên kết artifact với version. Tránh việc contract được cập nhật ở một nơi nhưng consumer vẫn dùng stub cũ hoặc provider chưa verify.

### Chính sách kiểm soát release đề xuất

| Cổng kiểm tra | Mục đích |
|---|---|
| Consumer contract tests | Xác nhận client/handler đang dùng đúng tương tác đã khai báo |
| Provider/producer verification | Xác nhận API/message thực sự thỏa contract |
| Contract và artifact versioning | Tránh kiểm thử nhầm phiên bản |
| Kiểm tra tương thích trước deploy | Ngăn tổ hợp chưa có bằng chứng phù hợp vào môi trường đích |
| Integration tests với HTTP/broker thật | Phát hiện cấu hình network, auth, serialization, topic, key, consumer group |
| Tests về lỗi và phục hồi | Phát hiện timeout, duplicate, retry, ordering và mất đồng bộ |

Không nên chặn release chỉ dựa trên việc file hợp đồng có tồn tại. **Chỉ có test chạy thành công trên những implementation và phiên bản liên quan mới tạo ra bằng chứng có ích.**

## 9. Mẫu quyết định khi lựa chọn chiến lược

Khi chuẩn bị tạo hợp đồng mới, trả lời theo thứ tự:

1. **Ai phát và ai nhận?** Với HTTP: caller là consumer, endpoint là provider. Với event: bên phát là message provider, bên đọc là message consumer.
2. **Dữ liệu nào bên nhận thật sự sử dụng?** Đưa các field, status, headers và giá trị quyết định hành vi vào contract.
3. **Phần nào cần ràng buộc chính xác?** Khóa event type, protocol status, schema version có ý nghĩa; dùng matcher phù hợp cho ID, timestamp và dữ liệu động.
4. **Cần dữ liệu trạng thái nào để verify?** Tạo provider state hoặc trigger có thể phát message ổn định và cô lập dữ liệu.
5. **Điều gì nằm ngoài contract?** Lập kế hoạch integration, resilience và business tests cho topic, retry, idempotency và tính nhất quán.
6. **Làm sao phát hiện breaking change trước deploy?** Publish contract, verify provider/producer, gắn version và dùng kết quả compatibility trong pipeline.
7. **Các consumer cũ tồn tại bao lâu?** Xem lại độ dài thời gian triển khai chồng lấn, sự kiện lưu trong broker và chính sách version/retention.

## 10. Bài tập suy luận

Tình huống: order-service vừa được sửa để phát event:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "data": {
    "orderId": "ORD-201",
    "lines": [
      { "sku": "KB-42", "quantity": "2" }
    ]
  }
}
```

Trong khi inventory-service chỉ hỗ trợ `quantity` dạng số nguyên và yêu cầu `eventId` để chống xử lý trùng.

**Câu hỏi 1.** Nếu test của order-service chỉ kiểm tra “publish không ném exception” và test của inventory dùng event tự tạo với `quantity: 2`, hai bộ test có thể cùng xanh không?

Có. Mỗi bộ test được chạy với một giả định riêng. Không test nào xác minh event producer tạo ra tương thích với handler consumer.

**Câu hỏi 2.** Message contract nào có thể phát hiện lỗi?

Hợp đồng do inventory định nghĩa cần yêu cầu `eventId` và `data.lines[].quantity` là integer (và các điều kiện giá trị cần thiết). Producer verification trên message thực tế phải thất bại khi thiếu `eventId` hoặc phát `quantity` là chuỗi.

**Câu hỏi 3.** Nếu message contract xanh, có thể bỏ hết integration test Kafka không?

Không. Contract test không tự xác minh producer phát lên đúng topic, key được tạo đúng, consumer group nhận được message hay cơ chế retry/idempotency hoạt động với broker thật.

**Câu hỏi 4.** Nếu muốn đổi `quantity` thành chuỗi để hỗ trợ định dạng mới, cần làm gì?

Xác định đây là thay đổi có thể phá vỡ consumer cũ. Có thể giữ field cũ và giới thiệu field/version mới, hoặc triển khai consumer hỗ trợ cả hai định dạng trong giai đoạn chuyển tiếp. Viết contract cho các phiên bản consumer còn hoạt động, verify producer trước khi loại bỏ định dạng cũ.

## Kết luận

**Hợp đồng HTTP** bảo vệ thỏa thuận request/response tại thời điểm client gọi API. **Hợp đồng message** bảo vệ nội dung và metadata của event mà consumer sẽ xử lý độc lập về thời gian; các quy tắc chuyển phát cần được kiểm thử thêm ở tầng transport. Trong cả hai, nguyên tắc xuyên suốt là: bắt đầu từ những gì bên nhận thực sự phụ thuộc, kiểm tra implementation của bên cung cấp, quản lý hợp đồng theo phiên bản và dùng kết quả verification làm tín hiệu cho CI/CD.

Pact và Pact Broker phù hợp với quy trình consumer-driven và đánh giá tương thích giữa các phiên bản. Spring Cloud Contract phù hợp với quy trình hợp đồng do provider quản lý và sinh test/stub cho hệ sinh thái Spring. Dù chọn công cụ nào, chiến lược kiểm thử hiệu quả vẫn cần sự kết hợp của contract tests, integration tests và kiểm thử hành vi nghiệp vụ.

