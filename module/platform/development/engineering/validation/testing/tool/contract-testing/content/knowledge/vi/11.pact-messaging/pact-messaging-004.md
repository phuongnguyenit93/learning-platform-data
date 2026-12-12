# Đưa thông điệp mẫu vào bộ xử lý thật của consumer

Trong kiểm thử hợp đồng thông điệp (*message contract testing*), một lỗi thiết kế test khá phổ biến là tạo được JSON đúng mẫu rồi chỉ so chuỗi, so schema hoặc tự deserialize ra một DTO, trong khi **bộ xử lý thông điệp thực tế của consumer chưa bao giờ được gọi**. Bài test có thể xanh nhưng khi ứng dụng nhận event qua Kafka, phần xử lý vẫn lỗi vì cấu hình Jackson, tên trường, mapping hoặc một quy tắc nghiệp vụ mà test không đi qua.

Cách thực hành hữu ích là: **dùng Pact tạo thông điệp mẫu theo hợp đồng, rồi chuyển chính nội dung thông điệp đó vào điểm nhận dữ liệu thật của consumer**. Kiểm thử phải quan sát được kết quả của bộ xử lý, chẳng hạn một yêu cầu gửi thông báo, một cập nhật trạng thái hoặc một lệnh ghi dữ liệu.

Bài thuộc phần **Pact thông điệp** của chương trình kiểm thử hợp đồng Java/Spring. Trọng tâm là Pact message consumer test, cách tổ chức handler trong Spring, cô lập dependency và kết nối bằng chứng phía consumer với provider verification, Pact Broker và CI/CD.

## 1. Tình huống: consumer xử lý sự kiện order.created

Giả sử hệ thống có hai dịch vụ:

- **`order-service` (producer/provider)**: phát sự kiện `order.created` sau khi đơn hàng được xác nhận.
- **`notification-service` (consumer)**: nhận sự kiện và yêu cầu gửi thông báo xác nhận đơn cho khách hàng.

Nội dung thông điệp được thỏa thuận:

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-501",
  "amount": 120000,
  "currency": "VND"
}
```

Ở phía consumer, cần chứng minh hai điều khác nhau:

1. **Hợp đồng dữ liệu phù hợp:** thông điệp có các trường, kiểu và quy tắc mà consumer phụ thuộc, ví dụ `orderId` dạng chuỗi, `amount` là số nguyên và `currency = VND` theo yêu cầu hiện tại.
2. **Consumer thật xử lý được thông điệp đó:** adapter nhận event thực hiện deserialize, gọi handler thật, áp dụng kiểm tra dữ liệu và tạo tác động mà nghiệp vụ mong đợi.

Mục tiêu bài học là chứng minh cả hai điều này trong phạm vi consumer test, **không cần khởi động Kafka hoặc producer thật**.

```mermaid
flowchart LR
    Pact[Pact message builder] -->|Sinh payload mẫu| Msg[Message bytes + metadata]
    Msg -->|Đưa trực tiếp vào| Listener[Adapter / listener thật]
    Listener --> Json[Deserializer thật]
    Json --> Handler[Business handler thật]
    Handler --> Port[Outgoing port]
    Port --> Fake[Fake/spy kiểm thử]
    Fake --> Assert[Assert tác động nghiệp vụ]
```

Sơ đồ mô tả đường đi mà một consumer contract test có chủ đích nên kiểm tra. Với môi trường production, trước listener còn có Kafka broker, consumer group, offset và container adapter; các phần đó thuộc kiểm thử tích hợp với broker khi cần.

## 2. “Thông điệp mẫu” trong Pact thực sự là gì?

Khác với HTTP contract có request và response, một **asynchronous message interaction** chủ yếu mô tả thông điệp mà consumer mong muốn **nhận** từ provider. Thông điệp có thể gồm:

- **Body/payload:** nội dung JSON, Avro, protobuf hoặc định dạng khác mà ứng dụng xử lý.
- **Metadata:** thông tin đi kèm do Pact biểu diễn, ví dụ `contentType` hoặc thuộc tính được ứng dụng cần để diễn giải payload.
- **Provider state:** tiền điều kiện để producer tạo được thông điệp trong provider verification.
- **Matching rules:** những giá trị và kiểu dữ liệu được coi là hợp lệ theo nhu cầu consumer.

Ví dụ, Pact có thể giữ một mẫu `orderId = ord-501` nhưng dùng matcher cho phép các mã đơn hợp lệ khác. Consumer test nhận mẫu cụ thể để đưa vào code thật; provider verification sau này kiểm tra dữ liệu do **`order-service` thực sự tạo ra** có phù hợp matcher đó không.

| Thành phần | Nó phục vụ gì? | Điều không nên suy ra |
|---|---|---|
| Body ví dụ | Là dữ liệu kiểm thử để consumer parse và xử lý | Không tự bảo đảm producer thật phát cùng nội dung |
| Matcher | Định nghĩa biến thiên được chấp nhận khi so hợp đồng | Không tự chứng minh quy tắc nghiệp vụ, ví dụ số tiền luôn dương |
| Metadata | Mô tả thuộc tính đi kèm nếu consumer phụ thuộc | Không mặc nhiên bao gồm mọi Kafka header, key, partition hay offset |
| Provider state | Giúp producer verification tái tạo trạng thái tạo event | Không thay thế test xử lý nghiệp vụ của consumer |
| Consumer test | Chứng minh code consumer xử lý được mẫu theo Pact | Không chứng minh Kafka listener container thực sự nhận event qua mạng |
| Provider verification | Chứng minh provider tạo message đúng hợp đồng | Không chứng minh consumer đã xử lý thành công trong môi trường triển khai |

Điểm mấu chốt: **Pact tạo dữ liệu có thể thực thi như đầu vào của test**, chứ không chỉ tạo một tài liệu mô tả schema để đọc bằng mắt.

## 3. Chọn đúng điểm đưa message vào consumer

Một consumer Spring Kafka có thể được chia thành ba lớp:

```text
Kafka broker / consumer container
             |
             v
@KafkaListener adapter
  - nhận payload
  - deserialize / validate ở ranh giới
             |
             v
OrderCreatedHandler
  - kiểm tra bất biến và quy tắc nghiệp vụ
  - quyết định tác động
             |
             v
NotificationPort / repository / API client
```

Có ba mức thực hành với thông điệp mẫu:

| Cách đưa thông điệp mẫu | Phần code chạy thật | Giá trị và giới hạn |
|---|---|---|
| Deserialize payload rồi assert DTO | Chỉ ObjectMapper/codec | Bắt lỗi cấu trúc, nhưng chưa đi qua handler |
| Gọi handler bằng DTO tạo sẵn | Handler và các dependency được giữ thật | Kiểm tra nghiệp vụ, nhưng có thể bỏ qua lỗi mapping JSON |
| **Gọi adapter nhận payload bằng bytes/string từ Pact** | **Deserialize + adapter + handler thật** | Phù hợp với mục tiêu bài: kiểm tra luồng vào của consumer mà chưa cần broker |
| Publish payload lên Kafka test container | Consumer container, broker, deserialize, handler | Bổ sung bằng chứng hạ tầng, offset, serializer, retry; thường chậm và cần setup nhiều hơn |

Với mục tiêu “đưa thông điệp mẫu vào bộ xử lý thật”, nên chọn **điểm gần nhất với dữ liệu consumer nhận từ transport mà vẫn có thể gọi trực tiếp và kiểm soát được**.

Nếu consumer production nhận `byte[]`, hãy đưa byte array từ Pact qua codec mà production dùng. Nếu listener thực nhận `String` JSON, có thể chuyển bytes thành UTF-8 string rồi gọi listener. Nếu listener nhận sẵn DTO do Spring Kafka message converter tạo, test nên chủ động chạy **cùng converter/deserializer thực tế** trước khi gọi handler, hoặc bổ sung một integration test bao phủ converter trong Kafka container. Tránh viết đường chuyển đổi chỉ tồn tại trong test mà ứng dụng không dùng.

## 4. Tổ chức consumer Java/Spring để có thể kiểm thử thật

Một cách thiết kế dễ kiểm thử là để `@KafkaListener` mỏng, chuyển JSON sang event, rồi giao việc cho một handler nghiệp vụ có thể gọi độc lập. Dependency đầu ra được đặt sau interface/port để test cô lập các tác động bên ngoài mà không mock chính handler.

### 4.1. DTO sự kiện

Ví dụ dùng Java record và Jackson, phù hợp với một ứng dụng Spring Boot sử dụng phiên bản Jackson hỗ trợ record:

```java
public record OrderCreatedEvent(
    String eventId,
    String orderId,
    long amount,
    String currency
) {}
```

Các tên trường trong record thể hiện những tên consumer đang đọc. Nếu producer đổi `orderId` thành `id` mà không giữ tương thích, Jackson có thể không map đúng vào cấu trúc mong đợi; một consumer test đi qua deserialize là cơ hội phát hiện lỗi đó.

Lưu ý `amount` là `long` chỉ phản ánh cách biểu diễn số, không chứng minh số tiền không âm hay đúng theo nghiệp vụ. Những bất biến đó do handler và các bài business test đảm nhiệm.

### 4.2. Port đầu ra và handler nghiệp vụ thật

Ứng dụng có thể định nghĩa một interface để gọi hệ thống gửi thông báo:

```java
public interface NotificationPort {
    void sendOrderCreated(String orderId, long amount, String currency);
}
```

Handler thật kiểm tra sự kiện và quyết định thực hiện tác động:

```java
import org.springframework.stereotype.Service;

@Service
public class OrderCreatedHandler {

    private final NotificationPort notificationPort;

    public OrderCreatedHandler(NotificationPort notificationPort) {
        this.notificationPort = notificationPort;
    }

    public void handle(OrderCreatedEvent event) {
        if (event.eventId() == null || event.eventId().isBlank()) {
            throw new IllegalArgumentException("eventId is required");
        }
        if (event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (event.amount() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (!"VND".equals(event.currency())) {
            throw new IllegalArgumentException("unsupported currency");
        }

        notificationPort.sendOrderCreated(
            event.orderId(), event.amount(), event.currency());
    }
}
```

Đây là handler thật của ứng dụng: nó quyết định thông điệp có hợp lệ theo nghiệp vụ và có gửi yêu cầu thông báo hay không. Trong consumer contract test, **không mock `OrderCreatedHandler`**, vì nếu mock handler thì test sẽ không còn kiểm chứng bước xử lý mà bài học hướng đến.

Các dự án thực tế thường có thêm idempotency theo `eventId`, transaction, trạng thái thông báo hoặc outbox. Chúng có thể được kiểm tra bằng business/integration test chuyên biệt tùy rủi ro.

### 4.3. Listener/adapter nhận dữ liệu thật

Ví dụ consumer nhận JSON string từ một Kafka listener:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedMessageListener {

    private final ObjectMapper mapper;
    private final OrderCreatedHandler handler;

    public OrderCreatedMessageListener(
            ObjectMapper mapper,
            OrderCreatedHandler handler) {
        this.mapper = mapper;
        this.handler = handler;
    }

    @KafkaListener(
        topics = "orders.created",
        groupId = "notification-service")
    public void onMessage(String json) throws JsonProcessingException {
        OrderCreatedEvent event =
            mapper.readValue(json, OrderCreatedEvent.class);
        handler.handle(event);
    }
}
```

Trong môi trường production, Spring Kafka sẽ gọi method này theo cấu hình listener/container. Trong bài contract test, ta có thể **gọi chính method này** với payload mẫu do Pact cấp. Như vậy đường đi JSON → DTO → handler là code production thực sự.

Ví dụ giả định Kafka đã có cấu hình chuyển payload thành `String`. Nếu hệ thống thực dùng `ConsumerRecord<String, byte[]>`, deserializer đặc thù, header hoặc CloudEvent envelope, hãy dùng đúng phương thức adapter tương ứng; đừng chỉ chuyển thành chuỗi rồi bỏ qua những thuộc tính bắt buộc mà consumer thật dựa vào.

## 5. Tạo message Pact ở phía consumer

Pact JVM cung cấp API message contract cho consumer. Với dạng asynchronous message của Pact specification v3, một cách diễn đạt thường gặp là `MessagePactBuilder` cùng `PactDslJsonBody`. API và package cụ thể có thể khác giữa các phiên bản Pact JVM; đoạn dưới minh họa cấu trúc dùng trong một test JUnit 5.

```java
@Pact(consumer = "notification-service", provider = "order-service")
MessagePact orderCreatedPact(MessagePactBuilder builder) {
    return builder
        .given("an order has been confirmed")
        .expectsToReceive("an order.created event")
        .withContent(new PactDslJsonBody()
            .stringType("eventId", "evt-1001")
            .stringType("orderId", "ord-501")
            .integerType("amount", 120000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

Ở đây:

- `consumer` là dịch vụ **nhận sự kiện**: `notification-service`.
- `provider` là dịch vụ **phát sự kiện**: `order-service`. Trong message Pact, provider là producer của event; không cần có HTTP endpoint.
- `given(...)` đặt tên provider state mà producer sẽ dùng khi chạy **provider verification**. Nó không tự chuẩn bị Kafka broker cho consumer test.
- `expectsToReceive(...)` diễn đạt tương tác mà consumer cần nhận.
- `withContent(...)` mô tả payload mong đợi và sinh dữ liệu ví dụ.
- `stringType`/`integerType` dùng matcher cho giá trị biến thiên; `stringValue("currency", "VND")` giữ giá trị cụ thể vì consumer hiện chỉ hỗ trợ VND.
- `toPact()` xây dựng message Pact để test sử dụng và có thể công bố lên Pact Broker.

Giá trị ví dụ `evt-1001`, `ord-501` và `120000` được dùng làm đầu vào cho kiểm thử consumer. Trong provider verification, provider có thể phát giá trị khác nếu các matcher cho phép và vẫn đáp ứng contract.

**Không nên ràng buộc mọi ID/timestamp động bằng so sánh chính xác**, vì điều đó dễ tạo lỗi giả khi producer thay đổi dữ liệu hợp lệ. Ngược lại, không chọn matcher quá rộng cho trường điều khiển logic, ví dụ `currency` hoặc `eventType`, nếu consumer thực sự chỉ xử lý một tập giá trị.

### Metadata có liên quan không?

Có, nếu consumer cần nó để giải mã payload hoặc định tuyến. Chẳng hạn định dạng `contentType = application/json` hay một event type trong header là một phần của giao tiếp có thể được mô tả bằng metadata/headers theo khả năng phiên bản Pact và API được dùng.

Tuy nhiên, việc Pact lưu metadata **không tự chứng minh** broker gửi Kafka headers đúng, partition key đúng, offset được commit hoặc serializer vận hành chính xác. Nếu handler cần metadata, consumer test phải đưa chính metadata mẫu vào adapter thực, hoặc có integration test riêng cho việc Spring Kafka chuyển metadata vào method listener.

## 6. Đưa nội dung Pact vào listener và handler thật

Mục tiêu của test là tránh tự viết lại JSON trong `@Test`. Thay vào đó, test nhận message mẫu do Pact tạo ra, lấy bytes của nó rồi đưa vào **chính listener nhận JSON của production**.

Một phương án dùng JUnit 5 + Pact consumer extension (minh họa theo kiểu Pact message v3) có cấu trúc:

```java
@ExtendWith(PactConsumerTestExt.class)
class OrderCreatedConsumerPactTest {

    @Pact(consumer = "notification-service", provider = "order-service")
    MessagePact orderCreatedPact(MessagePactBuilder builder) {
        return builder
            .given("an order has been confirmed")
            .expectsToReceive("an order.created event")
            .withContent(new PactDslJsonBody()
                .stringType("eventId", "evt-1001")
                .stringType("orderId", "ord-501")
                .integerType("amount", 120000)
                .stringValue("currency", "VND"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "orderCreatedPact")
    void shouldProcessPactMessageWithRealConsumer(
            List<Message> messages) throws Exception {

        assertEquals(1, messages.size());

        // Port đầu ra là fake; adapter và handler là code thật.
        RecordingNotificationPort outgoing =
            new RecordingNotificationPort();
        OrderCreatedHandler handler = new OrderCreatedHandler(outgoing);
        OrderCreatedMessageListener listener =
            new OrderCreatedMessageListener(new ObjectMapper(), handler);

        byte[] body = messages.get(0).getContents().value();
        String json = new String(body, StandardCharsets.UTF_8);

        // Đưa payload từ Pact vào đúng điểm vào ứng dụng.
        listener.onMessage(json);

        // Quan sát tác động của handler thật.
        assertEquals(1, outgoing.sent.size());
        assertEquals(
            new SentNotification("ord-501", 120000L, "VND"),
            outgoing.sent.get(0));
    }
}
```

Ví dụ trên giả định:

- Các import JUnit Jupiter, Pact JVM, Jackson và `StandardCharsets` được thêm tương ứng.
- `Message`/`getContents().value()` là dạng lấy nội dung message trong API Pact JVM được chọn; **kiểu tham số được inject và phương thức lấy bytes cần đối chiếu với phiên bản thư viện thực tế**, đặc biệt khi dùng Pact v4 message API.
- `RecordingNotificationPort` và `SentNotification` là fake/record đơn giản được minh họa ngay dưới đây; chúng chỉ thay **đầu ra bên ngoài**.
- `new ObjectMapper()` phù hợp với payload đơn giản chỉ gồm chuỗi và số. Nếu ứng dụng dùng cấu hình Jackson đặc thù (snake_case, ngày giờ, enum, custom module), **hãy dùng ObjectMapper của Spring context thực** để tránh test bỏ qua cấu hình production.
- Test trực tiếp gọi method listener, do đó không khởi động Kafka broker và cũng không xác minh các Kafka container semantics.

Fake port quan sát tác dụng phụ:

```java
record SentNotification(
    String orderId,
    long amount,
    String currency
) {}

final class RecordingNotificationPort implements NotificationPort {
    final List<SentNotification> sent = new ArrayList<>();

    @Override
    public void sendOrderCreated(
            String orderId, long amount, String currency) {
        sent.add(new SentNotification(orderId, amount, currency));
    }
}
```

Cần import `java.util.List` và `java.util.ArrayList` trong test. Dùng fake đầu ra là một lựa chọn có chủ đích: ta vẫn kiểm tra **logic thật** đến cổng gửi thông báo, nhưng không phát email/SMS hay gọi service bên ngoài trong consumer contract test.

### Các bước kiểm tra thực sự đã diễn ra

1. Pact builder tạo payload phù hợp với thông điệp mà consumer muốn nhận.
2. JUnit/Pact extension đưa message đó vào phương thức test.
3. Test chuyển **bytes của Pact** thành dạng đầu vào mà adapter production tiếp nhận.
4. Listener thật sử dụng Jackson để map payload thành `OrderCreatedEvent`.
5. `OrderCreatedHandler` thật xác thực trường và quyết định gửi thông báo.
6. Fake notification port ghi nhận lời gọi có `orderId`, `amount` và `currency`.
7. Assertion xác nhận **kết quả xử lý** của consumer, thay vì chỉ kiểm tra cấu trúc JSON.

Sự kết nối giữa bước 3–6 là phần quan trọng nhất. Một test chỉ kết luận `messages.size() == 1` hoặc `mapper.readValue(...) != null` chưa đạt mục tiêu kiểm tra handler thật.

## 7. Làm gì khi consumer dùng Spring context thay vì tạo object thủ công?

Tạo listener và handler bằng constructor làm test nhỏ và dễ cô lập. Nhưng ứng dụng Spring Boot có thể dùng:

- `ObjectMapper` cấu hình đặc biệt, modules hoặc naming strategy.
- Validation annotations và exception handling qua bean.
- Event dispatcher, transaction, metrics hoặc interceptor trong service.
- Các dependency thực được Spring tự động inject.

Khi những yếu tố đó quan trọng, nên dùng **Spring application context** chứa bean listener/handler thật và override **chỉ các dependency đầu ra**. Ví dụ ở mức cấu trúc:

```java
@SpringBootTest
class OrderCreatedConsumerSpringPactTest {

    @Autowired
    OrderCreatedMessageListener listener;

    // Fake/test bean cho NotificationPort được cấu hình riêng.
    // Pact message test truyền payload Pact vào listener.onMessage(...).
    // Sau đó assert tác động được RecordingNotificationPort ghi nhận.
}
```

Với dạng test này, cần:

1. Xác định bean `NotificationPort` duy nhất dùng trong context test, có thể thông qua `@TestConfiguration`.
2. Đảm bảo không khởi động listener container kết nối vào Kafka ngoài ý muốn khi test chỉ muốn gọi adapter trực tiếp, ví dụ cấu hình `spring.kafka.listener.auto-startup=false` cho test profile nếu phù hợp.
3. Dùng `ObjectMapper` do Spring quản lý để kiểm tra đúng serialization policy của ứng dụng.
4. Cô lập repository, scheduler hoặc side effect ngoài phạm vi bằng fake/test bean.
5. Giữ `OrderCreatedMessageListener` và `OrderCreatedHandler` là **bean thật**, tránh mock cả hai.
6. Nếu một lớp hoạt động dựa vào Spring AOP proxy (ví dụ `@Transactional`), phải cân nhắc rằng việc `new` object thủ công và gọi bean qua Spring proxy là hai mức bằng chứng khác nhau.

Không phải consumer message contract test nào cũng cần `@SpringBootTest`. Chọn mức khởi động nhỏ nhất vẫn đi qua phần code production mà bạn cần chứng minh.

## 8. Sai lầm: mock handler thì mất giá trị bài test

Cách sau có thể xác nhận listener parse thành công, nhưng **không chứng minh handler thực xử lý được message**:

```java
OrderCreatedHandler handler = mock(OrderCreatedHandler.class);
OrderCreatedMessageListener listener =
    new OrderCreatedMessageListener(mapper, handler);

listener.onMessage(sampleJson);

verify(handler).handle(any(OrderCreatedEvent.class));
```

Test chỉ biết listener đã gọi một phương thức trên mock. Nó có thể bỏ sót việc handler:

- Truy cập `event.orderId()` nhưng giá trị bị null.
- Không xử lý được `currency`.
- Tính sai số tiền, gửi sai dữ liệu cho notification port.
- Bỏ qua kiểm tra idempotency hoặc trạng thái đơn hàng.
- Ném exception khi xử lý trong môi trường chạy thật.

Để đạt mục tiêu bài học, **giữ handler thật** và kiểm tra tác động ở ranh giới đầu ra. Nếu handler cần repository hoặc HTTP client, có thể fake các **dependency** đó. Việc mock toàn bộ `OrderCreatedHandler` phù hợp với một listener unit test tách biệt, nhưng không thay thế test đưa mẫu Pact qua handler thực.

Một lỗi khác là viết JSON mẫu riêng trong method test. Nếu JSON test và Pact được định nghĩa độc lập, chúng có thể lệch nhau theo thời gian. Truyền **message do Pact cấp** giúp đảm bảo cùng một nguồn dữ liệu phục vụ cả consumer execution và hợp đồng sẽ được công bố.

## 9. Kiểm thử cả cách consumer hiểu nội dung, không chỉ số lần gọi

Một assertion kiểu `verify(notificationPort).sendOrderCreated(...)` mạnh hơn việc chỉ kiểm tra handler được gọi. Tuy nhiên, cần lựa chọn điều quan sát có ý nghĩa:

| Điều cần chứng minh | Assertion gợi ý | Tại sao hữu ích |
|---|---|---|
| JSON được parse đúng | Handler nhận `orderId = ord-501`, số tiền `120000` | Phát hiện mapping field hoặc kiểu dữ liệu sai |
| Quy tắc đầu vào được áp dụng | `currency = VND` được chấp nhận; giá trị không hỗ trợ bị từ chối | Kiểm tra dữ liệu đi qua chính sách thực |
| Tác động đúng | Notification port nhận đúng đơn và số tiền | Chứng minh handler thực đã tạo hành vi mong muốn |
| Tác động không được xảy ra | Khi payload không hợp lệ, port không được gọi | Ngăn gửi thông báo sai |
| Dữ liệu biến thiên hợp lệ | Consumer xử lý được các ID hợp lệ khác nhau | Tránh chỉ phụ thuộc một ID mẫu |
| Tương thích schema thay đổi | Trường bổ sung hợp lệ không phá consumer khi chính sách cho phép | Hỗ trợ producer phát triển độc lập |

**Không nên đặt toàn bộ quy tắc nghiệp vụ vào Pact matcher.** Pact xác minh thỏa thuận giao tiếp. Các tình huống như số tiền âm, đơn đã hủy, currency không được hỗ trợ hoặc gửi trùng sự kiện nên có business tests riêng, có thể tái sử dụng cùng handler thật.

### Ví dụ kiểm tra dữ liệu không hợp lệ

Giả sử quy tắc của consumer yêu cầu `amount > 0`. Một test nghiệp vụ bổ sung có thể gọi listener với JSON không hợp lệ:

```java
String invalid = """
    {
      "eventId": "evt-invalid",
      "orderId": "ord-501",
      "amount": -1,
      "currency": "VND"
    }
    """;

assertThrows(
    IllegalArgumentException.class,
    () -> listener.onMessage(invalid)
);
assertTrue(outgoing.sent.isEmpty());
```

Đây là **business/consumer behavior test**, không nhất thiết là một tương tác Pact bổ sung. Producer verification có thể xác nhận định dạng số nguyên nhưng chưa chứng minh quy tắc số tiền phải dương. Việc tách trách nhiệm giúp hợp đồng không trở nên quá chặt với những điều không thuộc thỏa thuận giao tiếp.

## 10. Đầu vào thực tế có thể là bytes, String, DTO hoặc envelope

Không phải mọi consumer đều nhận raw JSON string trong `@KafkaListener`. Các cấu hình thực tế gồm:

| Đầu vào của consumer | Cách đưa mẫu Pact hợp lý | Lỗ hổng nếu làm sai |
|---|---|---|
| `String json` | Decode payload bằng charset thỏa thuận, gọi listener thật | Bỏ qua khác biệt charset hoặc metadata nếu consumer cần |
| `byte[] payload` | Đưa bytes nguyên vẹn qua deserializer thật | Convert bằng codec tự viết trong test có thể che lỗi |
| `OrderCreatedEvent dto` | Deserialize bằng converter ứng dụng rồi gọi handler/listener | Nếu tự tạo DTO, không kiểm tra lỗi JSON field |
| `ConsumerRecord<K,V>` | Dựng record test có body, key và headers cần thiết | Chỉ test value có thể bỏ sót event type/key/header |
| CloudEvent envelope | Dùng codec và envelope adapter production | Lấy riêng data, bỏ qua id/source/type mà logic sử dụng |
| Avro/Protobuf | Dùng đúng serializer/deserializer/schema tooling | So JSON mẫu trong test không chứng minh binary wire format |

**Chọn điểm vào theo cấu trúc thật của consumer.** Khi bài test không đưa được key/headers/metadata qua adapter tương ứng, phải nói rõ phần đó còn cần kiểm thử riêng.

### Charset và định dạng dữ liệu

Trong ví dụ JSON, `UTF-8` là giả định nên được thể hiện rõ. Nếu producer phát payload JSON với encoding hoặc content type khác, consumer phải dùng cơ chế giải mã phù hợp. Khi event có `Instant`, `LocalDateTime` hoặc enum, cần dùng đúng Jackson modules/configuration đang vận hành, không thay bằng một mapper mặc định rồi kết luận tương thích.

Một anti-pattern là deserialize message Pact bằng mapper trong test, tạo lại DTO bằng giá trị hard-code, rồi truyền DTO đó cho handler. Khi ấy thông điệp mẫu chỉ được “đọc qua”, chưa thực sự quyết định hành vi của consumer.

## 11. Provider verification cho message cần gì để khép kín hợp đồng?

Consumer test tạo Pact và xác minh **consumer xử lý được message mẫu**. Để biết producer `order-service` có khả năng tạo message đáp ứng kỳ vọng đó, cần chạy **message provider verification**.

Với Pact JVM, provider thường khai báo cách tạo hoặc lấy một message cho một interaction; verifier yêu cầu provider tạo payload, sau đó so nội dung/metadata với matcher trong Pact. Cách khai báo cụ thể tùy phiên bản Pact: những API/annotation như `@PactVerifyProvider` hoặc cơ chế message target tương ứng được dùng trong một số cấu hình.

Ở mức luồng:

```mermaid
flowchart TD
    CT[Consumer test] -->|Tạo Pact| PB[Pact Broker]
    PB -->|Hợp đồng của notification-service| PV[Producer/provider verification]
    PV --> PS[Thiết lập provider state]
    PS --> Producer[Code thật tạo order.created]
    Producer --> Payload[Payload + metadata]
    Payload --> Match[So với matching rules trong Pact]
    Match --> Result[Verification result theo provider version]
    Result --> PB
```

Về trách nhiệm:

- **Consumer test:** nhận dữ liệu ví dụ từ Pact và đưa vào listener/handler thật.
- **Producer/provider verification:** tạo thông điệp từ code thật của producer và so với kỳ vọng đã được consumer công bố.
- **Broker integration test:** gửi/nhận thông điệp qua Kafka/RabbitMQ thật để xác minh vận chuyển, serialization, cấu hình và xử lý bất đồng bộ.

Ba lớp này bổ sung nhau; đừng dùng một lớp để khẳng định bằng chứng mà lớp đó không tạo ra.

### Provider state cho thông điệp

Ví dụ state `"an order has been confirmed"` giúp producer verification tạo dữ liệu để phát sự kiện. Nó cần được chuẩn bị độc lập: một đơn ở trạng thái đã xác nhận, ID hợp lệ và các dữ liệu cần thiết để producer tạo message. Không nên dùng dữ liệu ngẫu nhiên phụ thuộc môi trường hoặc production.

State ở phía provider **không làm consumer tự nhận message**. Consumer test vẫn cần lấy thông điệp Pact tạo ra và chuyển vào code consumer như đã minh họa.

## 12. Xử lý metadata, Kafka headers và routing

Một hệ thống Kafka thường có nhiều thông tin hơn JSON body:

- Topic, ví dụ `orders.created`.
- Message key, ví dụ `orderId` để bảo toàn thứ tự theo đơn trong một partition.
- Headers như `eventType`, `schemaVersion`, `correlationId`.
- Timestamp, partition và offset do broker/client cung cấp.
- Content type hoặc dấu hiệu định dạng Avro/JSON.
- Các header phục vụ tracing, xác thực hoặc idempotency.

Không phải trường nào cũng nhất thiết thuộc Pact contract. Hãy mô tả những gì **consumer thực sự phụ thuộc** và chọn cơ chế test phù hợp.

Ví dụ consumer phân nhánh theo header `eventType = order.created`. Nếu contract chỉ mô tả JSON body nhưng test gọi trực tiếp handler bằng DTO, test sẽ không phát hiện producer đổi header thành `order.new`. Khi ấy cần thêm metadata vào hợp đồng theo khả năng công cụ, đưa metadata vào adapter thực trong consumer test, và dùng Kafka integration test để xác minh converter/container map header đúng.

Trong trường hợp Kafka consumer chỉ lắng nghe một topic và không đọc header event type, việc cố ràng buộc mọi header có thể khiến hợp đồng dễ vỡ mà không tăng bảo vệ cho consumer.

**Phân biệt payload compatibility và transport configuration.** Pact message contract tập trung vào thông điệp mà consumer cần; topic tồn tại, ACL, retry policy, consumer group, message ordering và offset commit thường cần kiểm thử hạ tầng riêng.

## 13. Idempotency, retry và xử lý trùng sự kiện

Trong hệ thống bất đồng bộ, thông điệp có thể được gửi lại hoặc xử lý lại. Consumer thường cần hành vi **idempotent** dựa trên `eventId` hoặc một khóa nghiệp vụ ổn định.

Một message Pact mẫu chỉ được đưa vào handler một lần không chứng minh:

- Khi nhận lại cùng `eventId`, consumer không gửi thông báo trùng.
- Khi handler lỗi giữa chừng, message được retry theo chính sách.
- Offset chỉ được commit sau khi tác động được xử lý theo yêu cầu.
- Dead-letter topic nhận được message không thể xử lý sau nhiều lần retry.
- Hai consumer instance không cùng tạo tác động trùng trong một race condition.

Để bao phủ những rủi ro này, nên phân tách:

1. **Business test:** gọi handler thật hai lần với cùng event, assert một tác động nếu đó là quy tắc; có thể fake kho lưu idempotency để kiểm tra logic.
2. **Integration test:** dùng PostgreSQL/Testcontainers kiểm tra unique constraint và transaction đảm bảo chặn trùng dưới xử lý đồng thời.
3. **Kafka integration test:** phát event qua broker test và kiểm tra retry, DLQ, ack/offset theo container configuration thật.
4. **Contract test:** xác nhận `eventId` và các trường consumer cần tồn tại với định dạng phù hợp; đưa mẫu hợp đồng vào handler thật để kiểm tra luồng cơ bản.

Không nên đồng nhất “test consumer xử lý một Pact message thành công” với “hệ thống đạt exactly-once processing”. Cam kết xử lý đúng một lần cần xem xét toàn bộ thiết kế và hành vi của storage/transport; chỉ matcher hoặc mock listener không chứng minh được.

## 14. Cô lập dữ liệu và dependency khi test handler thật

Một test đưa Pact message vào code production vẫn có thể độc lập và nhanh nếu lựa chọn ranh giới cô lập hợp lý.

### Giữ thật những phần nào?

- DTO/event model dùng trong production.
- Deserializer/converter mà production sử dụng, đặc biệt nếu có cấu hình khác mặc định.
- Adapter và handler chịu trách nhiệm xử lý thông điệp.
- Các kiểm tra nghiệp vụ và mapping quyết định tác động.

### Cô lập những phần nào?

- Notification API, email/SMS gateway hoặc HTTP downstream client.
- Repository bên ngoài phạm vi kiểm tra; nếu cần chứng minh database thật, dùng test tích hợp riêng.
- Clock, random ID generator, message publisher và scheduler gây tác động phụ.
- Kafka listener container khi test chỉ cần gọi adapter trực tiếp.

### Những quy tắc để test ổn định

- Không chia sẻ state mutable giữa các method test nếu không reset rõ ràng.
- Dùng message mẫu do Pact cung cấp làm đầu vào duy nhất của đường xử lý chính.
- Nếu dùng fake port ghi nhận lệnh, reset hoặc tạo instance mới cho mỗi test.
- Không để consumer contract test gửi email, thanh toán hoặc event production.
- Khi handler phụ thuộc thời gian, inject `Clock` để kiểm tra điều kiện đúng thời điểm.
- Nếu consumer xử lý bất đồng bộ ngay cả sau khi gọi handler, chờ theo trạng thái với timeout và assert kết quả, tránh `Thread.sleep(...)` cố định.
- Đưa trường metadata cần thiết vào test input và giữ đúng codec theo môi trường.

**Cô lập dependency đầu ra khác với mock hành vi đang kiểm tra.** Test có thể dùng fake `NotificationPort` mà vẫn kiểm chứng handler thật. Nếu mock listener, mock deserializer và mock handler cùng lúc, bài test gần như không còn bằng chứng về đường xử lý message.

## 15. Những thay đổi phá vỡ tích hợp cần phát hiện

Giả sử producer thay đổi thông điệp theo thời gian.

| Thay đổi ở producer | Contract/provider verification | Consumer test với handler thật | Nhận xét |
|---|---|---|---|
| Xóa `orderId` | Có thể thất bại nếu đây là trường bắt buộc trong Pact | Có thể parse được giá trị null nhưng handler thật sẽ từ chối | Hai lớp bổ sung bằng chứng quan trọng |
| Đổi `amount` từ số sang chuỗi | Matcher kiểu có thể phát hiện mismatch | Jackson mapping sang `long` có thể lỗi hoặc có coercion tùy cấu hình | Dùng mapper thật, không giả định coercion giống nhau ở mọi môi trường |
| Đổi `currency` sang `USD` | Nếu contract yêu cầu `VND`, verification sẽ báo không tương thích | Handler thật từ chối currency không hỗ trợ | Value matcher nên phản ánh giá trị consumer dùng |
| Bổ sung `customerSegment` tùy chọn | Có thể vẫn tương thích nếu Pact/matching rules chấp nhận | Thường không ảnh hưởng nếu mapper cho phép trường mới | Cần hiểu chính sách unknown properties của ObjectMapper thật |
| Đổi tên header `eventType` | Chỉ phát hiện nếu header/metadata được hợp đồng mô tả | Chỉ phát hiện nếu đưa header qua adapter thực | Không chỉ test body khi consumer dùng header |
| Đổi Kafka topic | Message payload Pact có thể vẫn khớp | Direct handler test vẫn xanh | Cần Kafka/container integration test |
| Gửi lại cùng `eventId` | Contract có thể vẫn hợp lệ | Test một lần vẫn xanh | Cần kiểm tra idempotency riêng |
| Đổi date format | Nếu matcher có ràng buộc định dạng sẽ phát hiện | Mapper thật có thể lỗi parse | Đưa định dạng vào contract nếu consumer phụ thuộc |
| Thay đổi field chỉ phục vụ producer nội bộ | Không nhất thiết liên quan hợp đồng | Consumer thường không bị ảnh hưởng | Tránh ràng buộc mọi trường không dùng |

Một contract tốt bảo vệ **các kỳ vọng mà consumer thực sự phụ thuộc**, không sao chép nguyên toàn bộ DTO nội bộ của producer. Test đưa mẫu Pact qua handler thật cho biết dữ liệu hợp đồng đó có thể được code consumer tiêu thụ và xử lý được.

## 16. Liên kết Pact Broker và CI/CD

Để thông điệp mẫu trở thành một phần của chiến lược tích hợp an toàn:

```mermaid
flowchart TD
    A[Consumer commit] --> B[JUnit Pact message consumer test]
    B --> C[Đưa sample payload vào handler thật]
    C --> D{Consumer xử lý đúng?}
    D -->|Không| E[Sửa deserializer / handler / contract]
    D -->|Có| F[Publish Pact + consumer version]
    F --> Broker[(Pact Broker)]
    Broker --> G[Producer/provider verification]
    G --> H[Generate message từ code producer thật]
    H --> I[So với message Pact]
    I --> J[Publish verification + provider version]
    J --> Broker
    Broker --> K[can-i-deploy theo môi trường đích]
    K --> L[Triển khai nếu đủ bằng chứng]
```

Trong thực hành:

- **Consumer CI:** chạy test lấy message từ Pact builder, chuyển qua adapter và handler thật; khi pass, công bố hợp đồng gắn với consumer version.
- **Producer CI:** lấy những Pact liên quan từ Broker, chạy provider verification với code tạo thông điệp thật, công bố kết quả gắn với provider version.
- **Trước triển khai:** dùng thông tin phiên bản, kết quả verification và môi trường trên Broker để đánh giá `can-i-deploy`.
- **Sau triển khai:** ghi nhận version đã triển khai theo quy trình và dùng smoke/integration test cho broker, ACL, topic, retry hoặc config ngoài phạm vi contract.

**Một consumer message test xanh không đủ để ra quyết định triển khai producer mới.** Cần provider verification của producer phiên bản đó với những Pact được consumer liên quan công bố. Ngược lại, producer verification xanh không bảo đảm consumer xử lý nghiệp vụ đúng nếu consumer test chỉ kiểm tra JSON mà không chạy handler.

Các phiên bản Pact JVM có sự khác nhau về cách tạo message contract v3/v4, DSL, message metadata và callback. Khi đưa ví dụ vào dự án, cần chọn đúng API cho phiên bản hiện tại và bảo đảm test thực thi/ghi nhận đúng những interaction dự định; không suy ra thành công chỉ từ build không có test thất bại.

## 17. Liên hệ với Spring Cloud Contract

Spring Cloud Contract cũng hỗ trợ **messaging contracts**, sinh kiểm thử hoặc stub phù hợp với hệ sinh thái Spring. Tùy cấu hình, contract có thể mô tả payload, headers và destination của message, đồng thời hỗ trợ kiểm tra producer/consumer qua các công cụ tích hợp.

Tư duy áp dụng cho **consumer xử lý message mẫu** vẫn nhất quán:

1. Có hợp đồng định nghĩa dữ liệu mà consumer cần.
2. Tạo sample message hoặc stub phù hợp hợp đồng.
3. Đưa dữ liệu đó qua **converter/handler thật** của consumer.
4. Assert hành vi mà consumer phải tạo ra.
5. Kiểm chứng producer thật tạo thông điệp hợp đồng ở chiều ngược lại.
6. Giữ các bài integration test riêng cho broker, offset, retry và wiring.

Không trộn API của Pact `MessagePactBuilder` với DSL của Spring Cloud Contract trong cùng đoạn code vì đây là hai cơ chế khác nhau. Nếu tổ chức dùng cả hai, cần xác định nguồn hợp đồng và cách quản lý phiên bản rõ ràng để tránh tiêu chuẩn giao tiếp mâu thuẫn.

## 18. Chẩn đoán khi consumer test thất bại

| Triệu chứng | Vị trí cần điều tra | Cách xử lý |
|---|---|---|
| Pact tạo sample nhưng test không thấy message | Pact method/annotation/extension không tương ứng | Kiểm tra test method, pactMethod và danh tính interaction |
| JSON parse lỗi | Payload, charset, ObjectMapper hoặc DTO | So body thực từ Pact với converter production và tên field |
| DTO có `orderId = null` | Trường bị đổi tên, mapping thiếu hoặc unknown property policy | Kiểm tra contract, record/DTO và cấu hình deserialization |
| Handler bị gọi nhưng không có tác động | Handler bị mock, logic nhánh sai hoặc port sai instance | Giữ handler thật, assert fake port nhận lệnh |
| Test xanh dù handler thật không được gọi | Chỉ assert schema/DTO hoặc mock handler | Chuyển payload vào adapter thật, assert kết quả nghiệp vụ |
| Test lỗi vì gọi dịch vụ email thật | Dependency đầu ra chưa được cô lập | Thay email/SMS client bằng fake port/test bean |
| Pact message hợp lệ nhưng production lỗi khi nhận Kafka | Container/deserializer/topic/header/offset khác test | Viết Kafka integration test qua broker thật |
| Provider verification FAIL nhưng consumer test PASS | Producer mới tạo message không còn đáp ứng Pact | Phối hợp sửa producer hoặc thay đổi contract/consumer có kiểm soát |
| Test pass với JSON mẫu nhưng lỗi khi thêm field mới | ObjectMapper production có chính sách nghiêm ngặt | Đánh giá khả năng chấp nhận field bổ sung của consumer |
| Test không ổn định theo thứ tự | Fake state dùng chung, clock/random hoặc async không đồng bộ | Reset data và cô lập dependency mỗi test |
| CI không có bằng chứng tương thích producer | Pact chưa publish hoặc provider chưa verify đúng version | Kiểm tra Pact Broker, verification results và môi trường |

### Ví dụ truy tìm một lỗi thực tế

Giả sử producer bỏ trường `orderId` và thay bằng `id`. Test Pact consumer vẫn sử dụng mẫu có `orderId`, và test handler pass; điều đó **chỉ chứng minh consumer xử lý được hợp đồng đã công bố**.

Nếu provider verification thực sự lấy Pact đó và dùng message được sinh từ code producer mới, kết quả phải bộc lộ mismatch nếu `orderId` là trường bắt buộc. Khi publish kết quả với đúng provider version, Broker có thông tin để từ chối việc triển khai tổ hợp không tương thích.

Nếu producer vẫn phát đúng contract nhưng consumer thật lại lỗi vì cấu hình Kafka deserializer mới, message contract có thể vẫn pass; cần kiểm tra lại đường Kafka integration và configuration ở môi trường triển khai. Không sửa matcher một cách vô lý để che lỗi hạ tầng.

## 19. Checklist triển khai một test message consumer có giá trị

Trước khi coi consumer message contract test là hoàn thành, hãy đối chiếu:

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Consumer/provider được đặt tên đúng chưa? | `notification-service` là consumer, `order-service` là provider của message |
| Test có lấy sample từ Pact không? | Input được lấy từ `MessagePact`/interaction, không tự hard-code một JSON khác |
| Input vào có đúng dạng production không? | Bytes/string/record/envelope được xử lý qua adapter/codec tương ứng |
| Listener/handler thật có chạy không? | Test gọi đúng đường xử lý production, không mock handler |
| Kết quả có được quan sát không? | Assert port đầu ra, repository state hoặc tác động nghiệp vụ phù hợp |
| Dependency ngoài phạm vi đã cô lập chưa? | Email/SMS, broker và API ngoài được fake/test config có kiểm soát |
| Matcher có đúng nhu cầu consumer không? | Trường quan trọng có kiểu/giá trị/format phù hợp |
| Header/metadata cần thiết có được kiểm tra không? | Metadata consumer phụ thuộc được truyền hoặc có integration test bổ sung |
| Lỗi dữ liệu và nhánh nghiệp vụ có test riêng không? | Có tests cho trường thiếu, currency sai, idempotency hoặc các rủi ro quan trọng |
| Producer thật đã được xác minh chưa? | Provider verification chạy với code tạo message thật và đúng phiên bản |
| Có bằng chứng trên Broker không? | Pact và verification results được công bố đúng consumer/provider versions |
| Các rủi ro Kafka đã được kiểm tra riêng chưa? | Có integration test cho serializer, broker, headers, retry và offset khi cần |

**Ghi nhớ:** cách kiểm thử có giá trị là lấy **payload do Pact tạo ra** và đưa vào **đường xử lý thật của consumer**, từ adapter và deserializer tới handler nghiệp vụ, rồi assert tác động ở đầu ra đã cô lập. Test đó chứng minh consumer *có thể tiêu thụ* thông điệp mẫu mà mình yêu cầu. Producer verification chứng minh producer *có thể tạo* thông điệp đáp ứng hợp đồng; integration test chứng minh thông điệp được truyền và xử lý đúng qua broker. Khi phối hợp ba lớp cùng Pact Broker và CI/CD, nhóm Java/Spring nhận được bằng chứng rõ ràng để phát hiện breaking change và triển khai các dịch vụ độc lập an toàn hơn.
