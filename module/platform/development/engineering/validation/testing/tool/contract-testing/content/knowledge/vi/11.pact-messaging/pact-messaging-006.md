# Cấu hình MessageTestTarget và điểm cung cấp thông điệp

Trong kiểm thử hợp đồng bằng **Pact**, consumer không nhất thiết gọi HTTP endpoint của provider. Một dịch vụ có thể nhận sự kiện từ Kafka, RabbitMQ hoặc một hệ thống message broker; dịch vụ khác chịu trách nhiệm tạo và phát sự kiện ấy. Với kiểu tích hợp này, consumer muốn bảo đảm rằng **nội dung thông điệp mà nó sẽ đọc** vẫn có cấu trúc và ngữ nghĩa phù hợp, ngay cả khi hai dịch vụ được phát hành độc lập.

Ở phía provider, Pact JVM có một cách xác minh message bằng **MessageTestTarget**. Thay vì gửi một HTTP request tới máy chủ trên cổng xác định, Pact verifier dùng **điểm cung cấp thông điệp** — thường là phương thức được gắn annotation **@PactVerifyProvider** trong những phiên bản thư viện hỗ trợ cơ chế đó — để lấy payload provider tạo ra. Payload được so khớp với message pact do consumer công bố.

Điểm cốt lõi: **MessageTestTarget không phải Kafka broker, RabbitMQ queue hay địa chỉ HTTP**. Nó là adapter kiểm thử giúp Pact gọi mã nguồn cung cấp message trong môi trường provider. Nếu code cung cấp message dùng đúng serializer và event factory của ứng dụng, bài test bảo vệ định dạng tích hợp thực tế. Nếu nó chỉ trả một chuỗi JSON do test viết tay, kết quả xanh chưa chứng minh producer đang tạo message đúng.

Bài học đặt việc sử dụng MessageTestTarget vào toàn cảnh **Java/Spring, Pact JVM, Pact Broker và Spring Cloud Contract**: cách khai báo interaction, ánh xạ provider state, bảo toàn metadata, cô lập dữ liệu và công bố bằng chứng tương thích trong CI/CD. Cú pháp API cụ thể và các loại interaction được hỗ trợ phụ thuộc phiên bản Pact JVM, Pact Specification và plugin; không nên suy ra hỗ trợ tự động chỉ từ tên class.

## 1. Provider và consumer trong hệ thống nhắn tin

Giả sử có hai dịch vụ:

- **order-service**: sau khi thanh toán thành công, tạo sự kiện **OrderPaid**.
- **notification-service**: tiêu thụ sự kiện **OrderPaid** để gửi thư xác nhận.

Trong quan hệ này, order-service là **message provider/producer**, notification-service là **message consumer**. Kafka hoặc RabbitMQ chỉ phân phối sự kiện, không tự quyết định cấu trúc nghiệp vụ của payload. **Pact Broker** lưu Pact artifact và verification result; nó khác hoàn toàn với Kafka/RabbitMQ đang vận chuyển sự kiện khi hệ thống chạy thật.

Một payload minh họa:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND",
  "occurredAt": "2026-12-12T08:00:00Z"
}
~~~

Consumer cần giải mã các trường ấy theo DTO, enum và JSON mapper hiện có. Thay đổi totalCents từ số nguyên thành chuỗi hoặc đổi status từ PAID thành một giá trị mà consumer không hiểu có thể phá vỡ tích hợp dù đường truyền Kafka vẫn hoạt động.

~~~mermaid
flowchart TB
  A["order-service<br/>Producer"] -->|"Message production"| K["Kafka / RabbitMQ"]
  K --> B["notification-service<br/>Consumer"]
  C["Consumer contract test"] --> D["Message Pact artifact"]
  D --> E["Pact Broker"]
  E --> F["Pact provider verifier"]
  F --> G["MessageTestTarget"]
  G --> H["@PactVerifyProvider<br/>Event factory + serializer thật"]
  H --> F
  F -->|"Kết quả verification"| E
~~~

**Hai đường đi là khác nhau**: production cần bảo đảm delivery, routing và retry; contract verification cần bảo đảm nội dung mà provider tạo ra khớp nhu cầu của consumer. Chúng bổ sung nhau, không thay thế nhau.

### 1.1. Message provider không phải message listener

Một phương thức **@KafkaListener** trong notification-service là điểm **nhận** message. Nó không trở thành điểm cung cấp message của order-service chỉ vì nó nhận cùng sự kiện.

Nếu notification-service lại phát một sự kiện NotificationSent cho dịch vụ khác, nó sẽ là provider trong một quan hệ mới. Vai trò provider/consumer luôn gắn với **hợp đồng của một luồng giao tiếp cụ thể**, không gắn vĩnh viễn với tên microservice.

## 2. MessageTestTarget so với HttpTestTarget

Pact provider verification phải xác định **target**: nơi hoặc cách framework có thể kích hoạt provider để nhận kết quả đem so khớp.

| Khía cạnh | HttpTestTarget | MessageTestTarget |
|---|---|---|
| Dùng cho | HTTP interaction | Message interaction thuộc loại được thư viện hỗ trợ |
| Cách kích hoạt | Gửi request HTTP đến server provider | Gọi nguồn/method tạo thông điệp |
| Địa chỉ | Host, port và đường dẫn | Không mặc nhiên có host/port |
| Dữ liệu nhận | HTTP status, headers, body | Message contents và metadata được hỗ trợ |
| Phụ thuộc broker production | Không | Không |
| Cần provider state | Khi interaction phụ thuộc dữ liệu | Khi message phụ thuộc dữ liệu |
| Chứng minh delivery qua Kafka/RabbitMQ | Không | Không |

Mẫu ý tưởng cho HTTP target:

~~~java
context.setTarget(new HttpTestTarget("localhost", port));
~~~

Mẫu cho message target:

~~~java
context.setTarget(new MessageTestTarget());
~~~

**MessageTestTarget không tự subscribe Kafka topic**, không lấy message từ một queue ngẫu nhiên và cũng không tạo producer event từ tên interaction. Người viết provider test phải chỉ rõ **cách tạo và trả thông điệp** mà Pact sẽ so sánh.

Một Pact message test chạy không có Kafka broker vẫn có thể hoàn toàn hợp lệ trong phạm vi payload contract. Ngược lại, test publish thành công tới Kafka chưa chắc chứng minh message khớp hợp đồng mà consumer mong đợi.

## 3. Điểm cung cấp thông điệp: tên interaction và method Java

Một consumer pact mô tả interaction:

~~~text
Consumer: notification-service
Provider: order-events
Description: "an order-paid event"
Given: "order ORD-42 has been paid"
Expected body:
  orderId    -> string
  status     -> exact PAID
  totalCents -> integer
  currency   -> exact VND
~~~

Phía provider cần ánh xạ **description** đó đến một method, ví dụ:

~~~java
@PactVerifyProvider("an order-paid event")
public byte[] provideOrderPaidMessage() throws Exception {
    OrderPaidEvent event = eventFactory.forOrder("ORD-42");
    return eventSerializer.serialize(event);
}
~~~

Ba khái niệm cần phân biệt:

| Tên | Ví dụ | Vai trò |
|---|---|---|
| Message interaction description | an order-paid event | Tên interaction trong pact mà method cung cấp |
| Provider state | order ORD-42 has been paid | Điều kiện trước khi tạo message |
| Java method name | provideOrderPaidMessage | Tên nội bộ của test, có thể refactor |

**@PactVerifyProvider** gắn với *interaction description*, còn **@State** gắn với *provider state*. Hai chuỗi đó không thể thay thế cho nhau. Nếu description hoặc tên state trong pact không khớp với annotation, framework có thể báo không tìm thấy handler ngay cả khi code serialize event vẫn đúng.

### 3.1. Return type tùy phiên bản Pact JVM

Một hình thức thường thấy của message provider method là trả **byte[]** biểu diễn body. Một số phiên bản hoặc integration còn có cơ chế trả message cùng metadata. Tuy nhiên không nên mặc định mọi phiên bản đều tự hỗ trợ các kiểu như **Spring Message**, **ProducerRecord**, **Mono<byte[]>**, **String** hay những message wrapper tùy ý.

Muốn kiểm tra body và header, phải xác định **kiểu dữ liệu và API mà provider verifier hiện tại chấp nhận**. Nếu chỉ trả byte[] nhưng hợp đồng yêu cầu metadata, không được khẳng định toàn bộ metadata đã được xác minh chỉ vì content test xanh.

## 4. Cấu hình Pact JVM provider verification bằng JUnit 5

Một test Java/Spring có thể có cấu trúc:

~~~java
@Provider("order-events")
@PactBroker
@SpringBootTest
class OrderMessageProviderPactTest {

    @Autowired
    OrderStateFixture fixture;

    @Autowired
    OrderPaidEventFactory eventFactory;

    @Autowired
    OrderEventSerializer eventSerializer;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(new MessageTestTarget());
    }

    @State("order ORD-42 has been paid")
    void paidOrderExists() {
        fixture.ensurePaidOrder("ORD-42", 125000L, "VND");
    }

    @PactVerifyProvider("an order-paid event")
    public byte[] provideOrderPaidMessage() throws Exception {
        OrderPaidEvent event = eventFactory.forOrder("ORD-42");
        return eventSerializer.serialize(event);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đoạn code minh họa kiến trúc của Pact JVM với JUnit 5, **không phải một tệp hoàn chỉnh có thể biên dịch độc lập**. Các class OrderStateFixture, OrderPaidEventFactory và OrderEventSerializer là thành phần do dự án định nghĩa. Dự án cần dependency/import Pact JVM và Spring Boot Test tương thích, cấu hình nguồn Pact Broker, selectors, credentials và các cơ chế publish verification result theo version đang dùng.

Giải thích từng thành phần:

1. **@Provider("order-events")** chỉ định tên provider phải khớp với tên trong pact. Nó không nhất thiết là tên Spring Boot app hay tên Kafka topic.
2. **@PactBroker** yêu cầu provider verifier đọc pact từ Broker theo cấu hình. Có thể dùng nguồn pact khác nếu bộ công cụ và workflow cho phép.
3. **@SpringBootTest** nạp application context với event factory, serializer và các bean cần kiểm tra. Với message target, không phải lúc nào cũng cần khởi động HTTP server.
4. **@BeforeEach** đặt MessageTestTarget trên PactVerificationContext cho mỗi invocation.
5. **@State** chuẩn bị dữ liệu để producer tạo ra sự kiện phù hợp.
6. **@PactVerifyProvider** cho Pact biết code nào cung cấp message của interaction.
7. **@TestTemplate** cùng Pact extension chạy những interaction được chọn.
8. **verifyInteraction()** thực thi verification trên thông điệp được tạo.

### 4.1. Vòng đời một interaction

~~~mermaid
sequenceDiagram
  participant BR as Pact Broker
  participant V as Pact verifier
  participant ST as Provider state handler
  participant MP as Message provider method
  participant S as Event factory/serializer

  V->>BR: Lấy Pact theo selector
  V->>ST: Thiết lập state của interaction
  ST-->>V: Dữ liệu sẵn sàng
  V->>MP: Yêu cầu message theo description
  MP->>S: Tạo event và encode bytes
  S-->>MP: Payload hoặc message được hỗ trợ
  MP-->>V: Message thực của provider
  V->>V: So khớp contents/metadata
  V->>BR: Verification result theo provider version
~~~

Nếu provider state handler thất bại, message method có thể trả nội dung thiếu hoặc sai. Nếu Pact không tìm thấy method, phải kiểm tra ánh xạ tên trước khi sửa JSON. Nếu dữ liệu được chuẩn bị đúng nhưng serializer tạo wrong type, đó mới là lỗi contract cần điều tra ở mã provider.

## 5. Tách đường tạo message khỏi đường publish đến broker

Một thiết kế dễ bảo trì ở Java/Spring:

~~~text
order-service/
  src/main/java/.../domain/Order.java
  src/main/java/.../messaging/OrderPaidEvent.java
  src/main/java/.../messaging/OrderPaidEventFactory.java
  src/main/java/.../messaging/OrderEventSerializer.java
  src/main/java/.../messaging/OrderEventPublisher.java

  src/test/java/.../contract/OrderMessageProviderPactTest.java
  src/test/java/.../contract/OrderStateFixture.java
~~~

Tách hai trách nhiệm:

- **Tạo nội dung sự kiện:** đọc trạng thái nghiệp vụ, map sang public event, serialize theo quy tắc production.
- **Vận chuyển:** chọn topic/exchange, key, partition, retry, headers transport và gửi message.

Ví dụ serializer dùng cùng cấu hình Jackson của Spring:

~~~java
@Component
class OrderEventSerializer {
    private final ObjectMapper mapper;

    OrderEventSerializer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    byte[] serialize(OrderPaidEvent event)
            throws JsonProcessingException {
        return mapper.writeValueAsBytes(event);
    }
}
~~~

Ví dụ publisher dùng chính serializer đó:

~~~java
@Component
class OrderEventPublisher {
    private final OrderPaidEventFactory factory;
    private final OrderEventSerializer serializer;
    private final BrokerSender sender;

    OrderEventPublisher(
            OrderPaidEventFactory factory,
            OrderEventSerializer serializer,
            BrokerSender sender) {
        this.factory = factory;
        this.serializer = serializer;
        this.sender = sender;
    }

    void publishPaid(String orderId) throws Exception {
        OrderPaidEvent event = factory.forOrder(orderId);
        byte[] payload = serializer.serialize(event);
        sender.send("orders.events", orderId, payload);
    }
}
~~~

**BrokerSender là abstraction minh họa do dự án định nghĩa**, không phải API mặc định của Pact hoặc Spring. Nó đại diện cho KafkaTemplate, RabbitTemplate hoặc adapter tương ứng.

Provider test gọi factory và serializer để tạo payload; integration test của publisher kiểm tra BrokerSender. Nhờ vậy đổi tên JSON field, enum hoặc định dạng timestamp ở serializer có thể làm Pact verification fail. Nếu method test tự viết:

~~~java
return """
  {"orderId":"ORD-42","status":"PAID","totalCents":125000}
  """.getBytes(StandardCharsets.UTF_8);
~~~

thì test chỉ so sánh Pact với một chuỗi do test dựng — **không bảo vệ event mapping và serializer production**. Dù bài test xanh, application code vẫn có thể publish sai tên trường.

### 5.1. Chú ý Kafka Serializer và RabbitMQ MessageConverter

Trong một số hệ thống, ObjectMapper không phải điểm cuối cùng quyết định bytes. Những thành phần như Kafka Serializer, Spring Kafka JsonSerializer, Avro/Protobuf encoder, schema registry, RabbitMQ MessageConverter hoặc custom type headers có thể biến đổi dữ liệu sau event factory.

Khi đó, lựa chọn điểm cung cấp thông điệp cần phản ánh **bản chất thật của payload production**:

- Nếu contract bảo vệ JSON object và hệ thống publish chính JSON bytes ấy, dùng serializer thực là hợp lý.
- Nếu production publish Avro/Protobuf có framing/schema ID, không nên trả JSON mô phỏng rồi kết luận bytes production tương thích.
- Nếu metadata được sinh ở publisher adapter, phải đưa quá trình tạo metadata vào đường verification bằng API phù hợp, hoặc kiểm tra ở integration test bổ sung.
- Nếu routing key/topic là cam kết tích hợp, cần test riêng: MessageTestTarget không tự xác minh thuộc tính vận chuyển đó.

## 6. Consumer tạo pact và kiểm thử deserializer thực

Provider verification chỉ có giá trị khi pact xuất phát từ những gì **message consumer thực sự dùng**. Consumer có thể có MessagePact trong Pact JVM để mô tả tương tác, ví dụ rút gọn:

~~~java
@Pact(consumer = "notification-service", provider = "order-events")
MessagePact orderPaidMessage(MessagePactBuilder builder) {
    PactDslJsonBody contents = new PactDslJsonBody()
        .stringType("eventId", "evt-001")
        .stringType("orderId", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalCents", 125000L)
        .stringValue("currency", "VND");

    return builder
        .given("order ORD-42 has been paid")
        .expectsToReceive("an order-paid event")
        .withContent(contents)
        .toPact();
}
~~~

Đây là ví dụ biểu diễn **quan hệ giữa description, state và matching rules** của một kiểu message DSL thường gặp; tên class/phương thức và cách dùng annotation có thể khác khi chọn Pact Specification V4 hoặc module Pact JVM khác. Không được trộn DSL cũ với V4 message builder hay plugin API nếu chưa xác minh khả năng hỗ trợ.

Consumer test cần cung cấp thông điệp Pact mô phỏng vào **deserializer/handler thực** của notification-service. Ví dụ sau dùng kiến trúc handler tách khỏi Kafka listener:

~~~java
// Pseudocode: message được Pact consumer test cung cấp.
byte[] samplePayload = messageFromPact;

OrderPaidEvent event = eventDeserializer.deserialize(samplePayload);
notificationHandler.onOrderPaid(event);

assertThat(notificationStore.wasScheduledFor("ORD-42")).isTrue();
~~~

Dòng messageFromPact là placeholder từ test API tương ứng, không phải class/hàm có sẵn của Pact. Ý nghĩa: nếu DTO Java không đọc được totalCents vì kiểu dữ liệu đổi hoặc enum PAID không hợp lệ, consumer test phải phát hiện vấn đề qua **mã xử lý thật**.

Test chỉ gọi mapper độc lập với JSON mẫu có thể kiểm tra parsing, nhưng không chứng minh listener/handler production xử lý đúng. Ngược lại, một Kafka integration test không đọc Pact artifact cũng chưa chứng minh provider đáp ứng kỳ vọng của các consumer khác phiên bản.

## 7. Đặt provider state theo tình huống có thể chuẩn bị

Message provider state mô tả **điều kiện trước khi producer tạo event**. Ví dụ:

~~~text
"order ORD-42 has been paid"
"order ORD-43 has been cancelled"
"shipment SHP-7 is dispatched"
"payment PAY-21 has been settled"
~~~

Không nên đặt tên:

~~~text
"sendKafkaMessage"
"publishToTopic"
"returnValidJson"
"test3"
"insert_orders_table"
~~~

Các tên kém thiên về lệnh test, transport hoặc chi tiết database; chúng không nói điều kiện nghiệp vụ nào phải đúng trước khi message được tạo.

Một state handler tốt:

~~~java
@State("order ORD-42 has been paid")
void preparePaidOrder() {
    fixture.ensurePaidOrder("ORD-42", 125000L, "VND");
}
~~~

Cần bảo đảm:

1. **Có thể tái tạo:** không dựa vào một đơn hàng có sẵn từ staging hoặc test chạy trước.
2. **Idempotent:** chạy lại handler không tạo sự kiện/thanh toán trùng hoặc dữ liệu mâu thuẫn.
3. **Đọc được:** transaction setup hoàn tất trước khi event factory truy vấn trạng thái.
4. **Cô lập:** các job/interaction song song không ghi đè fixture chung.
5. **Phù hợp request/message:** nếu provider method tạo event cho ORD-42, fixture cũng phải chuẩn bị ORD-42.
6. **Không rò rỉ nội bộ:** consumer chỉ biết tên state, không biết JPA repository, bảng hay Redis key.

Với Spring reactive/R2DBC, một phương thức chuẩn bị state trả Mono có thể chưa chạy nếu không có subscription. Nếu handler đồng bộ do Pact gọi, phải bảo đảm reactive setup đã hoàn tất theo cơ chế phù hợp trước khi trả về, không chỉ tạo publisher rồi bỏ đó. Không block trên event-loop production; nếu cần chờ trong test setup thread, chọn cách thích hợp với runtime và thư viện.

### 7.1. Tránh biến state thành một global mutable variable

Nếu các interaction cùng gọi method event provider, đừng dùng biến static lastOrderId để chuyển dữ liệu giữa @State và @PactVerifyProvider khi test chạy song song. Thiết kế nên chọn fixture theo ID/parameter và scope interaction rõ ràng.

Một số phiên bản Pact JVM hỗ trợ provider state parameters; có thể dùng tên ổn định và map tham số thay vì lặp tên cho từng ID. Tuy nhiên, phải xác minh cú pháp và khả năng truyền tham số theo version. Nếu không có cơ chế nối state parameter vào method cung cấp message một cách an toàn, dùng test fixtures xác định, không tự tạo hành vi chưa được framework bảo đảm.

## 8. Nhiều loại event và nhiều điểm cung cấp

Một provider có thể tạo các event khác nhau. Cách cấu hình minh họa:

~~~java
@PactVerifyProvider("an order-paid event")
public byte[] paidMessage() throws Exception {
    return serializer.serialize(factory.paidFor("ORD-42"));
}

@PactVerifyProvider("an order-cancelled event")
public byte[] cancelledMessage() throws Exception {
    return serializer.serialize(factory.cancelledFor("ORD-43"));
}
~~~

Các phương thức factory là giả định của ứng dụng; chúng không phải API Pact. Tên interaction trong annotation phải khớp những mô tả consumer đã công bố. State tương ứng có thể là order paid và order cancelled.

Đặt method riêng có lợi:

- Truy vết lỗi theo đúng loại message.
- Mỗi event dùng fixture phù hợp, không phụ thuộc thứ tự các interaction.
- Tránh một method với hàng loạt nhánh dựa vào trạng thái toàn cục.
- Dễ mở rộng trong CI khi thêm consumer hoặc event mới.

Tuy nhiên, không cần tạo một method mới cho mỗi ví dụ chỉ khác eventId nếu ứng dụng đã có cơ chế parameter hóa đáng tin. **Tách theo ý nghĩa thông điệp**, tham số hóa dữ liệu nơi được hỗ trợ.

## 9. Payload, metadata và transport không phải một khối

Một message production có thể có cấu trúc:

~~~text
Broker:      Kafka
Topic:       orders.events
PartitionKey: ORD-42

Headers:
  content-type: application/json
  event-type: OrderPaid
  schema-version: 1

Body:
  {
    "orderId": "ORD-42",
    "status": "PAID",
    "totalCents": 125000
  }
~~~

Ba lớp khác nhau:

- **Body:** dữ liệu nghiệp vụ consumer dùng.
- **Metadata/header:** thông tin content type, event type, schema version, tracing, correlation.
- **Transport/routing:** topic, exchange, queue, key, partition, retry, ack, dead-letter.

Một Pact message contract có thể hỗ trợ so khớp body và metadata theo specification và thư viện tương ứng. Nhưng **return byte[] không tự tạo metadata từ Kafka headers**, và MessageTestTarget không tự kiểm tra transport.

| Nội dung cần bảo vệ | Hướng kiểm tra |
|---|---|
| Body có orderId là chuỗi, totalCents là số nguyên | Message Pact matcher + provider method dùng serializer thật |
| Status phải là PAID trong event OrderPaid | Exact matcher trong tương tác cụ thể |
| Content type hoặc event type header | Pact metadata matching nếu API hiện tại hỗ trợ + test header thực |
| Producer chọn đúng topic/exchange | Integration test publisher/broker |
| Kafka key bằng orderId | Publisher integration test |
| Message không bị gửi hai lần | Idempotency/outbox và delivery test |
| Retry và dead-letter routing | Fault injection/broker integration |
| Ordering theo partition key | Transport/integration test và load test phù hợp |
| Protobuf/Avro framing | Serializer/plugin/content matcher theo version |

Nếu component có hỗ trợ trả **message kèm metadata**, hãy dùng kiểu wrapper mà phiên bản Pact JVM/provider integration thực tế chấp nhận và kiểm tra metadata được matcher áp dụng. Tránh tự giả định rằng mọi Spring MessageHeaders có thể được chuyển nguyên xi sang Pact.

## 10. Chọn matching rules cho nội dung event

Event thường chứa dữ liệu động: eventId, orderId, timestamp, total. Nếu provider test yêu cầu các giá trị ví dụ phải bất biến, contract trở nên giòn mà không bảo vệ thêm nhu cầu thật.

| Trường | Matcher gợi ý | Lý do |
|---|---|---|
| eventId | Chuỗi hoặc định dạng ID | Mỗi event có ID khác nhau |
| orderId | Chuỗi; kiểm tra quan hệ nếu consumer cần | ID không thường là literal cố định |
| status | Exact PAID | Event này tượng trưng điều kiện đã thanh toán |
| totalCents | Integer type; bổ sung test số tiền nếu cần | Schema phải giữ kiểu số nguyên |
| currency | Exact VND trong trường hợp VND | Consumer cần hiểu đơn vị |
| occurredAt | Định dạng ISO-8601 hoặc phù hợp parser | String bất kỳ có thể không đọc được |

Ví dụ:

~~~json
{
  "eventId": "evt-1002",
  "orderId": "ORD-84",
  "status": "PAID",
  "totalCents": 250000,
  "currency": "VND",
  "occurredAt": "2026-12-12T08:15:00Z"
}
~~~

Một provider trả khác eventId, orderId hoặc total nhưng cùng kiểu có thể vẫn tương thích, nếu consumer không yêu cầu chính xác giá trị đó. Nhưng status từ PAID thành CANCELLED trong interaction OrderPaid thường là sai lệch có ý nghĩa, nên không nên nới thành matcher string chỉ để verification xanh.

Pact matcher **không tự chứng minh** số tiền tính đúng, event sinh sau commit, hay message chỉ publish một lần. Những tính chất này được bảo vệ bởi test domain và integration test ngoài phạm vi schema compatibility.

## 11. Spring Kafka/RabbitMQ: MessageTestTarget cần và không cần gì?

Với mục tiêu xác minh **nội dung thông điệp**, provider test có thể trực tiếp gọi mã tạo message mà không cần bootstrap Kafka, RabbitMQ hay Testcontainers. Điều này có ưu điểm:

- Chạy nhanh, không phụ thuộc network broker và topic state.
- Dễ chuẩn bị một order ở trạng thái xác định.
- Dễ so khớp DTO/serializer khi provider sửa code.
- Dễ chạy trong CI với nhiều phiên bản service.

Nhưng nó có một giới hạn quan trọng: **publisher adapter chưa chắc được kiểm tra**. Một thay đổi sai cấu hình Kafka topic hoặc routing key sẽ không làm MessageTestTarget fail nếu bytes vẫn tương thích.

Vì vậy hãy dùng kết hợp:

1. **Consumer Pact test:** message giả lập đi vào deserializer/handler thật của consumer.
2. **Provider Pact verification:** provider method tạo bytes/metadata từ code thật, Pact so khớp hợp đồng.
3. **Publisher integration test:** kích hoạt nghiệp vụ phát event qua Kafka/RabbitMQ test broker, assert topic, key, headers và bytes.
4. **End-to-end test có chọn lọc:** kiểm tra luồng publish–consume trong môi trường tương ứng nếu việc kết nối qua nhiều service là rủi ro trọng yếu.

Không cần biến mọi Pact verification thành một E2E test đầy đủ; làm vậy khiến kết quả dễ phụ thuộc vào environment và chậm hơn. Đồng thời, không được dùng riêng Pact message test để tuyên bố producer đã được kiểm thử toàn diện ở hạ tầng.

## 12. Giới hạn theo Pact Specification và thư viện

Các dòng Pact Specification và Pact JVM phát triển theo thời gian. Một số mô hình thường cần phân biệt:

- **Asynchronous message interactions:** provider tạo một message để consumer xử lý.
- **Synchronous message interactions:** có thể bao gồm request và response messages với cấu trúc khác.
- **Plugin/content matcher:** hỗ trợ transport hoặc nội dung ngoài bộ matcher lõi.
- **Legacy message Pact DSL và V4 APIs:** không nhất thiết cùng chữ ký và loại target.

Không nên suy ra rằng mọi Pact JVM version có MessageTestTarget đều hỗ trợ **mọi loại message interaction**. Một ví dụ V3 dùng MessagePactBuilder và @PactVerifyProvider không tự được bảo đảm áp dụng nguyên xi cho V4 synchronous messages hoặc các Pact plugins.

Ma trận quyết định nên ghi:

| Nhu cầu | Cần kiểm tra ở consumer | Cần kiểm tra ở provider |
|---|---|---|
| JSON message body | Pact DSL sinh matcher và ví dụ đúng | Verifier đọc pact, so body thực |
| Provider state | Tên state/parameters được ghi đúng | State handler chạy trước method |
| Message provider method | Interaction description ổn định | Annotation/return type được hỗ trợ |
| Metadata/header | Pact ghi metadata matcher | Provider target trả metadata phù hợp |
| Binary payload | DSL/plugin biểu diễn content đúng | Verifier/plugin hiểu bytes/schema |
| Synchronous message | Model interaction tương ứng | Target có hỗ trợ cả request/response không? |
| Pact Broker | Publish consumer version | Tải pact phù hợp, publish provider version |

Một thử nghiệm năng lực đáng tin nên có **ca dương** và **ca âm**. Ví dụ, provider tạo totalCents là số nguyên cần pass; chủ động tạo totalCents dưới dạng chuỗi phải fail nếu pact đòi integer. Nếu cả hai đều pass, có thể matcher không được sinh hoặc không được verifier áp dụng như mong đợi.

## 13. Pact Broker và CI/CD: thông điệp nào tương thích với bản build nào?

Một pipeline triển khai độc lập có thể tổ chức:

~~~text
notification-service CI
  -> chạy consumer message Pact test
  -> sinh Pact artifact từ nhu cầu đọc event
  -> publish pact + consumer version lên Pact Broker

order-service CI
  -> build provider version P
  -> tải pact thích hợp từ Broker
  -> chuẩn bị provider state cô lập
  -> cấu hình MessageTestTarget
  -> gọi @PactVerifyProvider và so khớp message
  -> publish verification result + provider version P

Pre-deploy
  -> kiểm tra các phiên bản consumer/provider liên quan
  -> dùng can-i-deploy nếu dữ liệu version/environment đã đầy đủ
~~~

**Pact Broker không giao message production**. Nó lưu artifact và bằng chứng giữa những phiên bản ứng dụng. Đừng coi việc Pact được publish là bằng chứng provider đã verify; cũng đừng coi kết quả của provider version cũ là chứng minh version mới sẽ tương thích.

Ví dụ thay đổi:

- Provider đổi totalCents từ JSON number sang JSON string: nếu Pact đòi integer, verification phải phát hiện.
- Provider đổi Kafka topic nhưng giữ body: MessageTestTarget có thể không phát hiện, publisher integration test phải bảo vệ.
- Consumer đổi DTO để xử lý schema version mới: pact cần được tái sinh từ client/handler của consumer version đó rồi được provider verify.
- Provider method trả JSON mẫu cố định không dùng serializer thật: verification xanh nhưng độ tin cậy bằng chứng thấp; cần thiết kế lại điểm cung cấp.

Kết quả can-i-deploy phụ thuộc các pact, verification và deployment record được công bố chính xác. Nó không tự biết một provider test đã bỏ qua serializer hoặc metadata quan trọng.

## 14. Chẩn đoán lỗi khi message verification thất bại

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Test cố gọi HTTP port | Chọn target/interaction không phù hợp | Kiểm tra MessageTestTarget và loại pact |
| Không tìm thấy điểm cung cấp message | Description annotation không khớp | So chuỗi interaction với @PactVerifyProvider |
| Không tìm thấy provider state | Tên @State sai hoặc thiếu handler | So tên state và khả năng tham số |
| Method trả null hoặc bytes rỗng | Fixture, mapping, serialization sai | Kiểm tra đường code tạo event thật |
| Body JSON lệch kiểu | Serializer production đổi cấu hình | Đối chiếu matcher và payload thực |
| JSON đúng nhưng metadata thiếu | Chỉ trả body bytes | Kiểm tra API metadata/return type theo version |
| Local pass, CI fail | Dependency, plugin, broker, fixture hoặc selector khác | Ghi và đối chiếu versions, cấu hình CI |
| Không có interaction chạy | Pact loader hoặc selector rỗng | Xác nhận số interaction được lựa chọn |
| Pact fail với provider hợp lệ | Matcher quá chặt hoặc state khác dự kiến | Xác định giá trị mẫu và ràng buộc thật |
| Pact pass khi provider tạo sai payload | Matcher quá lỏng hoặc code test trả mẫu giả | Dùng serializer thật, kiểm tra âm tính |
| Kafka publish nhầm topic nhưng Pact pass | Transport ngoài phạm vi direct message target | Bổ sung broker integration test |
| Test flakiness | Dữ liệu shared, setup chưa commit, event sinh dữ liệu ngẫu nhiên | Cô lập state, dùng matcher phù hợp |

Có thể phân loại theo thứ tự:

1. Pact được tải đúng provider và đúng phiên bản không?
2. Interaction description được ánh xạ tới method nào?
3. State handler chuẩn bị dữ liệu nào trước khi method chạy?
4. Method trả nội dung được tạo bởi đúng mã serializer production không?
5. Body và metadata có đúng loại mà verifier đang hỗ trợ không?
6. Mismatch có phải lỗi schema/giá trị thực hay chỉ do matcher quá chặt?
7. Verification result được gắn với đúng provider version chưa?

Tránh sửa Pact cho giống một output sai chỉ để có pipeline xanh. Nếu consumer thật phụ thuộc vào trạng thái SETTLED hoặc số nguyên, cần giữ ràng buộc bảo vệ nhu cầu ấy.

## 15. So sánh với Spring Cloud Contract messaging

**Spring Cloud Contract (SCC)** cũng có khả năng mô tả hợp đồng message và sinh kiểm thử phía producer/provider theo DSL, test mode và messaging integration mà phiên bản SCC hỗ trợ. Nó không mặc định dùng **MessageTestTarget**, **@PactVerifyProvider** hay Pact JSON.

| Vấn đề | Pact message contract | Spring Cloud Contract messaging |
|---|---|---|
| Nguồn hợp đồng phổ biến | Consumer test khai báo kỳ vọng và sinh Pact artifact | Contract DSL được quản lý theo quy trình nhóm |
| Kiểm thử provider | Pact verifier gọi message provider method/target phù hợp | Generated provider tests theo SCC configuration |
| Tách dữ liệu | Provider state handler | Test setup/base class hoặc cơ chế phù hợp |
| Chia sẻ artifact | Pact Broker và versioned verification results | Contract source/stub artifacts theo hệ SCC |
| Broker Kafka/RabbitMQ | Direct MessageTestTarget không cần broker để kiểm tra content | Phụ thuộc messaging integration/test mode |

Cả hai cần bảo đảm **mã tạo/serialize thông điệp thật** được kiểm tra. Việc SCC có stub không thay cho bài test provider thật; việc Pact có verification result cũng không thay cho kiểm tra transport nếu topic, header hoặc delivery semantics quan trọng. Không nên dùng hai hệ contract làm hai nguồn sự thật cho cùng một tương tác mà không có chính sách review và versioning.

## 16. Bài thực hành phân tích: PaymentSettled

Một dịch vụ **billing-service** phát message PaymentSettled cho **ledger-service** tiêu thụ:

~~~json
{
  "paymentId": "PAY-7",
  "status": "SETTLED",
  "amountCents": 89000,
  "currency": "VND"
}
~~~

Consumer cần status đúng SETTLED, paymentId là string, amountCents là integer và currency VND. Kafka publisher cũng gửi header event-type = PaymentSettled.

Thiết kế bài test theo bốn lớp:

**Lớp 1 — Consumer contract:** ledger-service tạo message pact mô tả nội dung nó đọc. Consumer test cấp payload mẫu cho deserializer/handler thật để chứng minh mã tiêu thụ hiểu schema.

**Lớp 2 — Provider state:** billing-service có state "payment PAY-7 has been settled"; fixture tạo đúng payment đã settled, transaction hoàn tất.

**Lớp 3 — Provider verification:** MessageTestTarget và phương thức @PactVerifyProvider("a payment-settled event") lấy bytes từ event factory + serializer thật. Nếu Pact yêu cầu metadata, adapter phải trả metadata theo API được hỗ trợ.

**Lớp 4 — Transport integration:** Kafka test broker nhận message thật; test assert topic, key và header event-type. Đây là bằng chứng riêng, không phải chức năng tự động của MessageTestTarget.

Tự phân tích những thay đổi:

- Provider đổi amountCents thành chuỗi "89000": provider message verification nên fail với matcher integer.
- Provider đổi status thành COMPLETED: exact matcher SETTLED nên fail nếu consumer phụ thuộc trạng thái này.
- Provider publish sang topic billing.legacy: direct message verification có thể xanh, nhưng transport integration phải fail.
- Provider chỉ đổi eventId thành ID khác: nếu consumer chỉ cần kiểu string, không nên fail vì giá trị mẫu không còn giống nhau.
- Producer publish trùng message: Pact body có thể vẫn đúng; consumer idempotency/delivery test phải xử lý riêng.

Kết luận từ bài tập: **mỗi ranh giới test phải có bằng chứng riêng**, và method cung cấp message phải gọi đường code thật phù hợp với phạm vi mà contract tuyên bố bảo vệ.

## 17. Checklist triển khai MessageTestTarget

- [ ] Xác định đúng producer/provider và consumer theo luồng message, không nhầm consumer listener là method phát.
- [ ] Chọn loại Pact interaction message được **Pact JVM và specification hiện tại** hỗ trợ.
- [ ] Khai báo MessageTestTarget trong provider verification context phù hợp với JUnit 5 integration.
- [ ] Dùng @PactVerifyProvider để ánh xạ đúng **interaction description** theo API phiên bản đang dùng.
- [ ] Dùng @State cho các tình huống cần dữ liệu; fixture xác định, cô lập, có thể lặp lại.
- [ ] Method cung cấp event sử dụng **mã mapping/serializer production**, không dùng JSON hard-code tự viết trong test.
- [ ] Xác định rõ body, metadata và transport; chỉ tuyên bố phần đã được kiểm tra.
- [ ] Nếu cần metadata, xác minh dạng trả về được verifier hỗ trợ và header có thực sự được so khớp.
- [ ] Consumer test đưa message Pact vào **deserializer/handler thật** để bắt lỗi DTO/enum.
- [ ] Có interaction cho các loại message và trạng thái nghiệp vụ consumer cần.
- [ ] Không dùng matcher string/type quá lỏng cho mã trạng thái, số tiền hoặc schema version quan trọng.
- [ ] Có test broker riêng cho topic, routing key, key/partition, serializer wiring, retry và delivery khi cần.
- [ ] Đối chiếu Pact JVM, Pact Specification, plugin và Spring dependencies; không suy diễn API phiên bản cũ sang phiên bản mới.
- [ ] Đảm bảo Pact Broker lưu pact và verification result kèm đúng consumer/provider version và selectors.
- [ ] Thử ít nhất một trường hợp payload sai kiểu để biết verifier có bắt mismatch thực sự.
- [ ] Không coi kết quả verification xanh là bằng chứng của toàn bộ pipeline nhắn tin production.

**Kết luận:** **MessageTestTarget** nối Pact JVM provider verification với **điểm cung cấp thông điệp** trong mã Java/Spring, thay cho cơ chế gửi HTTP request tới một server. Cần ánh xạ interaction description đúng, chuẩn bị provider state trước khi tạo message và dùng **serializer thực** để kiểm chứng payload mà consumer đang phụ thuộc. Bằng chứng này có thể được version hóa qua Pact Broker và dùng trong CI/CD, nhưng không tự thay thế kiểm thử metadata không được mô tả, routing Kafka/RabbitMQ hay bảo đảm delivery khi hệ thống chạy thật.

