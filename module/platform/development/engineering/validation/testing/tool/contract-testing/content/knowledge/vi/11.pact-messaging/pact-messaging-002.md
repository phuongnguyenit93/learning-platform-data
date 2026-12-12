# Hợp đồng thông điệp bất đồng bộ trong Pact

Khi các microservice Java/Spring giao tiếp qua Kafka, RabbitMQ hoặc một message broker khác, consumer không gửi HTTP request trực tiếp tới provider để chờ response. Thay vào đó, **producer xuất bản thông điệp**, broker chuyển thông điệp tới subscriber, và consumer xử lý message tại một thời điểm có thể cách xa thời điểm phát. Việc hai service đều kết nối được broker không chứng minh payload, metadata hoặc ý nghĩa sự kiện đã tương thích.

**Pact message contract testing** cho phép consumer mô tả thông điệp mà nó cần nhận và chạy mã xử lý thông điệp của chính mình với message mẫu được sinh từ hợp đồng. Ở phía producer, Pact provider verification lấy các kỳ vọng đó để đối chiếu **message thật do mã producer tạo ra**, giúp phát hiện thay đổi tên field, kiểu dữ liệu, giá trị phân biệt sự kiện và định dạng metadata trước khi triển khai.

Bài học này nằm trong phần **Pact thông điệp** của module kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Nội dung tập trung vào **hợp đồng message bất đồng bộ trong Pact**, từ cách biểu diễn kỳ vọng, viết consumer test với Pact JVM/JUnit Jupiter, xác minh producer, quản lý phiên bản đến giới hạn của phép kiểm tra khi đưa Kafka/RabbitMQ vào CI/CD. Các đoạn code dùng phong cách Pact JVM 4.x và là ví dụ triển khai: cần chốt phiên bản thư viện, Pact specification và các API cụ thể của dự án khi áp dụng.

## 1. Từ HTTP contract sang asynchronous message contract

Ở HTTP request/response, Order Service gọi Inventory Service để giữ hàng rồi nhận trạng thái `201` hoặc `409` trong cùng một tương tác. Ở giao tiếp bất đồng bộ, Inventory Service có thể phát sự kiện `ReservationCreated` sau khi reservation được tạo; Order Service hoặc Shipping Service lắng nghe để cập nhật mô hình dữ liệu của mình.

```mermaid
sequenceDiagram
    participant I as Inventory Service (producer)
    participant K as Broker / topic
    participant O as Order Service (consumer)
    I->>I: Tạo reservation
    I->>K: Publish ReservationCreated
    Note over K: Có thể lưu, giao lại, chuyển tiếp
    K-->>O: Deliver message
    O->>O: Deserialize + cập nhật order projection
```

Điểm khác biệt cốt lõi:

| Khía cạnh | HTTP request/response Pact | Asynchronous message Pact |
|---|---|---|
| Ranh giới tương tác | Consumer gửi request và nhận response | Consumer nhận một message do producer phát |
| Đối tượng kỳ vọng | Method/path/header/body và response status/body | Message content và metadata có ý nghĩa với consumer |
| Bài test consumer | Gọi HTTP adapter qua Pact mock server | Lấy message mẫu từ Pact và đưa qua message handler/decoder |
| Bài test provider | Phát HTTP request tới provider thật, so HTTP response | Gọi đường sinh message của producer và so message được tạo |
| Phụ thuộc broker | Không cần broker để chạy mock contract test | Không nhất thiết cần broker để chạy message contract test |
| Cần kiểm tra bổ sung | Authorization, transaction, timeout, retry... | Topic/queue, routing, partition, delivery, ordering, retry, DLQ... |

Trong Pact messaging, cách gọi **provider** thường tương ứng với **message producer**, còn **consumer** tương ứng với **subscriber**. Không nhầm “provider” trong Pact với Kafka broker: broker là hạ tầng vận chuyển, không phải service tạo nội dung nghiệp vụ `ReservationCreated`.

Một thông điệp có thể được publish thành công nhưng consumer vẫn lỗi vì không parse được payload. Ngược lại, consumer Pact test xanh có thể chỉ chứng minh handler hiểu một mẫu sự kiện, chưa chứng minh producer thực sự phát được sự kiện đó qua broker.

## 2. Những thuật ngữ cần thống nhất

**Message:** đơn vị dữ liệu được gửi qua ranh giới bất đồng bộ. Thông thường chứa content/payload và metadata; cách broker thể hiện metadata thành header, property hoặc envelope tùy công nghệ.

**Event:** thông điệp phản ánh một sự kiện nghiệp vụ đã xảy ra, ví dụ `ReservationCreated`. Không phải mọi message đều là event; có thể có command, notification hoặc message yêu cầu tác vụ.

**Producer/provider:** ứng dụng tạo message theo hợp đồng; ví dụ Inventory Service.

**Subscriber/consumer:** ứng dụng cần đọc và xử lý message; ví dụ Order Service.

**Message interaction:** kỳ vọng về một loại message cụ thể, với mô tả, provider state nếu cần, content, metadata và matching rules.

**Pact mock message:** message mẫu mà consumer-side tooling cung cấp theo hợp đồng. Nó không nhất thiết đi qua Kafka/RabbitMQ.

**Provider verification:** bằng chứng rằng producer code có thể tạo message đáp ứng hợp đồng consumer, không chỉ rằng test producer tự dựng một JSON khác.

**Transport contract:** những cam kết như topic, key, partition, header broker, retry, ordering, DLQ, delivery semantics. Một phần metadata có thể được mô tả trong Pact nếu phù hợp, nhưng **không mặc định mọi quy tắc transport đều được kiểm tra bởi message payload matching**.

**AsyncAPI:** đặc tả giao tiếp bất đồng bộ bao quát channel/operation/message/protocol, bổ sung cho các interaction cụ thể do Pact consumer-driven test tạo ra.

## 3. Tình huống thực tế: ReservationCreated

Sau khi Inventory Service tạo reservation thành công, nó phát một event như sau:

```json
{
  "eventId": "47ab3a48-f2b7-4475-a47c-d15822bdc925",
  "eventType": "ReservationCreated",
  "eventVersion": 1,
  "occurredAt": "2026-12-12T10:15:30Z",
  "reservation": {
    "reservationId": "res-1001",
    "orderId": "ord-1001",
    "sku": "SKU-1001",
    "quantity": 2
  }
}
```

Một quy ước vận chuyển có thể đi kèm:

```text
Topic: inventory.reservation.events
Key:   res-1001

Content-Type: application/json
Message-Type: ReservationCreated
Schema-Version: 1
Correlation-Id: ord-1001
```

Đây là **hình thức minh họa**: không phải mọi broker hỗ trợ các trường header theo cách giống nhau. Kafka record key, Kafka headers, RabbitMQ routing key và AMQP properties có ý nghĩa khác nhau. Muốn bảo vệ chúng bằng test phải xác định cách adapter thực map các trường ấy.

### 3.1. Consumer phụ thuộc vào những gì?

Order Service cần đủ thông tin để liên kết reservation với order và cập nhật trạng thái:

| Trường | Vì sao consumer cần? | Quy tắc gợi ý |
|---|---|---|
| `eventType` | Chọn đúng handler/nhánh xử lý | Exact `ReservationCreated` |
| `eventVersion` | Chọn schema/decoder tương thích | Exact hoặc tập version được hỗ trợ |
| `eventId` | Phát hiện message trùng | String đúng định dạng ID; tính duy nhất test riêng |
| `occurredAt` | Ghi thời điểm sự kiện | Timestamp có offset/UTC đúng định dạng |
| `reservation.reservationId` | Liên kết reservation | String/opaque ID theo cam kết |
| `reservation.orderId` | Tìm order cần cập nhật | String/định dạng order ID |
| `reservation.sku` | Cập nhật đúng sản phẩm | String hoặc pattern phù hợp |
| `reservation.quantity` | Cập nhật số lượng giữ | Integer dương theo API |
| `Content-Type` | Chọn JSON deserializer | Media type thích hợp |
| Topic và key | Định tuyến, phân vùng, thứ tự | Kiểm tra qua broker adapter/integration test |

Hợp đồng không nhất thiết cần kiểm tra mọi field producer có thể cung cấp. Nhưng các field quyết định logic phải được bảo vệ đủ chặt. Ví dụ match `eventType` bằng “bất kỳ chuỗi nào” sẽ không phát hiện việc producer đổi sang `ReservationCancelled` trong một interaction tạo reservation.

### 3.2. Event không giống bản ghi database

Một event nên là giao diện tích hợp có ý nghĩa ổn định, không đơn giản serialize nguyên JPA entity. Nếu publish trực tiếp entity, đổi quan hệ lazy-load, đổi tên property hoặc thay schema persistence có thể vô tình trở thành breaking change với mọi consumer.

Nên có event DTO và bộ chuyển đổi do producer sở hữu, đặt tên nghiệp vụ rõ ràng và quản lý version độc lập với bảng nội bộ.

## 4. Phân biệt payload, envelope và metadata

Hệ thống thực tế có ít nhất ba cách tổ chức:

1. **Nội dung JSON bao gồm event envelope:** `eventType`, `eventVersion`, `eventId` nằm cùng `reservation` trong payload.
2. **Payload chỉ chứa dữ liệu nghiệp vụ, metadata trong broker headers:** message body chỉ là `reservation`, header mang `type`/`version`/`correlationId`.
3. **Kết hợp:** vài field nằm trong body và vài field trong headers, ví dụ `eventId` trong body, `traceparent` trong Kafka headers.

Không có cách nào mặc định đúng cho mọi tổ chức. Quan trọng là contract phải mô tả **đúng ranh giới mà consumer thực sự nhận được**.

Ví dụ nếu consumer phân nhánh dựa trên Kafka header `eventType` nhưng Pact chỉ có `eventType` trong body, test có thể xanh mà không bảo vệ field mà production handler dùng. Ngược lại, đưa mọi header vận chuyển vào Pact khi consumer không phụ thuộc có thể khiến test quá cứng.

Nên thống nhất rõ:

- Tên sự kiện và version nằm ở đâu?
- Định dạng payload là JSON, Avro, Protobuf hay text?
- Content type do broker adapter truyền như thế nào?
- Event ID và correlation ID được tạo ở đâu?
- Consumer nhận một body byte array, JSON object hay DTO đã được deserializer tạo?
- Field nào bắt buộc và field nào tùy chọn?
- Những metadata nào thuộc cam kết tích hợp, metadata nào chỉ dùng cho observability?

## 5. Cấu hình Pact JVM message consumer với JUnit Jupiter

Đối với Pact JVM 4.x, bài test dùng thư viện consumer tích hợp JUnit 5; Maven hoặc Gradle phải chạy JUnit Platform.

Ví dụ Gradle Groovy DSL:

```groovy
// Bổ sung vào dự án đã có Spring Boot và dependency management
def pactVersion = providers.gradleProperty("pactVersion").get()

dependencies {
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation(
        "au.com.dius.pact.consumer:junit5:" + pactVersion
    )
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
    systemProperty(
        "pact.rootDir",
        layout.buildDirectory.dir("pacts").get().asFile.absolutePath
    )
}
```

`pactVersion` phải được cung cấp và **chốt vào phiên bản đã kiểm tra tương thích** với Java, JUnit Jupiter và Pact specification của dự án. Không dựa vào phiên bản “latest” trong CI. Các ví dụ bên dưới dựa trên những khái niệm và API phổ biến của Pact JVM dòng 4.x; tên method/kiểu import có thể có khác biệt giữa các release nên cần đối chiếu dependency đã chọn khi đưa vào codebase.

Với Maven, dependency tương ứng có tọa độ:

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version><!-- version Pact JVM đã chốt --></version>
    <scope>test</scope>
</dependency>
```

Đảm bảo Maven Surefire/JUnit Jupiter engine thực thi tests. Không trộn `org.junit.Test` của JUnit 4 với `PactConsumerTestExt` dành cho Jupiter.

### 5.1. Không cần khởi chạy Kafka để test hợp đồng payload

Một message consumer test có thể lấy message body mà Pact xây dựng, sau đó đưa body qua hàm xử lý/decode của chính Order Service. Trong trường hợp đó không cần Kafka broker, producer service, consumer group hay topic thật. Đây là ưu điểm về tốc độ và tính cô lập của contract test.

Tuy nhiên, nếu consumer handler phụ thuộc Kafka headers, offset hoặc Kafka-specific deserializer thì cần **adapter test hoặc integration test bổ sung** để bảo vệ phần mapping không có mặt trong message test. Không biến việc mock broker thành lý do bỏ luôn kiểm tra broker integration.

## 6. Định nghĩa Message Pact interaction từ phía consumer

Một interaction ở mức message cần mô tả **loại sự kiện mà consumer mong nhận**, thay vì HTTP method/path/status. Ví dụ:

```java
import au.com.dius.pact.consumer.MessagePact;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.MessagePactBuilder;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;

@Pact(consumer = "OrderService", provider = "InventoryService")
MessagePact reservationCreated(MessagePactBuilder builder) {
    return builder
        .given("a reservation has been created for order ord-1001")
        .expectsToReceive("a reservation created event")
        .withContent(new PactDslJsonBody()
            .stringMatcher(
                "eventId",
                "^[0-9a-fA-F-]{36}$",
                "47ab3a48-f2b7-4475-a47c-d15822bdc925")
            .stringValue("eventType", "ReservationCreated")
            .integerValue("eventVersion", 1)
            .stringMatcher(
                "occurredAt",
                "^[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
                "2026-12-12T10:15:30Z")
            .object("reservation")
                .stringType("reservationId", "res-1001")
                .stringValue("orderId", "ord-1001")
                .stringValue("sku", "SKU-1001")
                .integerValue("quantity", 2)
            .closeObject())
        .toPact();
}
```

Các import trên minh họa lớp chính; khi dùng đúng release Pact JVM của dự án cần xác nhận package của annotation và DSL tương ứng. Đoạn regex ID ở đây chỉ mô tả **hình dạng** UUID-like chứ không kiểm tra toàn bộ các phần, version hoặc tính duy nhất. Nếu UUID theo RFC thực sự là một cam kết, nên dùng matcher UUID phù hợp hoặc regex rõ từng nhóm hex và thêm kiểm tra parse.

Giải thích các thành phần:

- `@Pact(consumer=..., provider=...)`: tên hai ứng dụng phải ổn định và khớp khi publish/verify.
- `MessagePactBuilder`: builder cho asynchronous message interaction theo dòng API đang dùng.
- `given(...)`: tiền điều kiện producer cần thiết khi provider verification. Nó không tự seed database khi chạy consumer test.
- `expectsToReceive(...)`: tên thông điệp/tương tác để người đọc và verifier xác định đúng nhánh.
- `withContent(...)`: nội dung mẫu của message cùng các matcher.
- `stringValue(...)`/`integerValue(...)`: những giá trị có ý nghĩa cần so chính xác trong interaction.
- `stringType(...)`: bảo vệ kiểu chuỗi nhưng cho phép producer phát ID khác mẫu.
- `stringMatcher(...)`: thêm regex khi consumer cần một định dạng.
- `toPact()`: tạo artifact mô tả kỳ vọng.

Đây là một **message interaction**, không có method `POST` hay response status `201`. Status HTTP nếu có ở giai đoạn gọi API tạo reservation là một hợp đồng HTTP **riêng**.

### 6.1. Value matcher hay type matcher?

Đối với `eventType=ReservationCreated`, match exact vì consumer dùng nó để chọn handler. Với `reservationId`, ID của từng lần tạo thường thay đổi nên matcher kiểu hoặc pattern có thể phù hợp. Với `eventVersion=1`, nếu handler hiện tại chỉ hiểu version 1, exact là lựa chọn tốt hơn “bất kỳ số nguyên nào”.

**Đừng nới matcher để làm test xanh** khi producer đổi `eventType` hoặc `eventVersion` mà consumer chưa hỗ trợ.

### 6.2. Message matcher chưa chứng minh dữ liệu có nghĩa

Pact regex timestamp có thể chấp nhận một ngày không tồn tại nếu regex chỉ kiểm tra cấu trúc. `integerValue("quantity", 2)` xác minh field cụ thể trong interaction, nhưng không chứng minh tồn kho thực sự đã trừ 2 hoặc đơn hàng tồn tại. Những bất biến đó cần producer integration test và stateful test riêng.

## 7. Chạy message qua handler thật của consumer

Consumer test nên kiểm tra **mã nhận và xử lý message thực của consumer**, không chỉ kiểm tra `ObjectMapper` có parse được một JSON tự tạo độc lập với Pact.

Một thiết kế dễ test là tách **broker adapter** và **application handler**:

```java
record ReservationCreated(
    String eventId,
    String eventType,
    int eventVersion,
    Instant occurredAt,
    ReservationData reservation
) {}

record ReservationData(
    String reservationId,
    String orderId,
    String sku,
    int quantity
) {}

final class ReservationEventHandler {

    private final ObjectMapper mapper;
    private final OrderProjection projection;

    ReservationEventHandler(
            ObjectMapper mapper, OrderProjection projection) {
        this.mapper = mapper;
        this.projection = projection;
    }

    void handleJson(String json) throws JsonProcessingException {
        ReservationCreated event =
            mapper.readValue(json, ReservationCreated.class);

        if (!"ReservationCreated".equals(event.eventType())
                || event.eventVersion() != 1) {
            throw new IllegalArgumentException(
                "Unsupported event type or version");
        }

        projection.markReservationCreated(
            event.reservation().orderId(),
            event.reservation().reservationId(),
            event.eventId()
        );
    }
}
```

`OrderProjection` là giao diện ứng dụng do dự án định nghĩa, không phải thư viện Pact. Ví dụ giản lược khâu xử lý duplicate/retry và error policy để tập trung vào contract; khi triển khai cần xác định hành vi của projection nếu event đã được xử lý.

Một Kafka adapter trong Spring có thể gọi handler:

```java
@Component
final class ReservationKafkaListener {

    private final ReservationEventHandler handler;

    ReservationKafkaListener(ReservationEventHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "inventory.reservation.events",
        groupId = "order-service"
    )
    void onMessage(String json) throws JsonProcessingException {
        handler.handleJson(json);
    }
}
```

Trong ví dụ này Spring Kafka listener nhận body JSON dạng chuỗi. Tùy deserializer thực tế, listener có thể nhận byte array, DTO, record hoặc toàn bộ `ConsumerRecord` cùng headers. Khi đó message contract test phải đi qua phần xử lý thực sự có ý nghĩa với consumer; không được giả định adapter luôn cung cấp `String`.

### 7.1. JUnit Jupiter consumer message test

Ví dụ cách liên kết Pact message với handler:

```java
@ExtendWith(PactConsumerTestExt.class)
class ReservationMessageConsumerPactTest {

    @Pact(consumer = "OrderService", provider = "InventoryService")
    MessagePact reservationCreated(MessagePactBuilder builder) {
        return builder
            .given("a reservation has been created for order ord-1001")
            .expectsToReceive("a reservation created event")
            .withContent(new PactDslJsonBody()
                .stringValue("eventType", "ReservationCreated")
                .integerValue("eventVersion", 1)
                .stringType("eventId", "event-1001")
                .stringType("occurredAt", "2026-12-12T10:15:30Z")
                .object("reservation")
                    .stringType("reservationId", "res-1001")
                    .stringValue("orderId", "ord-1001")
                    .stringValue("sku", "SKU-1001")
                    .integerValue("quantity", 2)
                .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(
        pactMethod = "reservationCreated",
        providerType = ProviderType.ASYNCH
    )
    void consumesReservationCreated(List<Message> messages)
            throws Exception {

        RecordingOrderProjection projection =
            new RecordingOrderProjection();

        ObjectMapper mapper = new ObjectMapper()
            .findAndRegisterModules();

        ReservationEventHandler handler =
            new ReservationEventHandler(mapper, projection);

        assertEquals(1, messages.size());
        handler.handleJson(messages.get(0).contentsAsString());

        assertEquals("res-1001",
            projection.reservationFor("ord-1001"));
    }
}
```

Ví dụ này dùng các kiểu thông dụng của Pact JVM như `PactConsumerTestExt`, `PactTestFor`, `ProviderType.ASYNCH` và danh sách message do extension cấp; imports và `RecordingOrderProjection` được lược bỏ vì lớp projection là fake test do dự án xây dựng. Tùy Pact JVM release, kiểu message/import/cách truy xuất content cần được đối chiếu với API đang cài. Mục tiêu không phải khẳng định một overload cho mọi phiên bản, mà là cho thấy **Pact tạo mẫu message, sau đó consumer xử lý mẫu ấy bằng mã thật**.

`findAndRegisterModules()` minh họa khả năng nạp Jackson modules, trong đó có hỗ trợ `java.time` nếu dependency đã có. Ở dự án Spring, nên tái sử dụng cấu hình `ObjectMapper` tương đương production; không test bằng mapper dễ tính hơn mapper của ứng dụng thật.

### 7.2. Kiểm tra kết quả xử lý, không chỉ “không ném exception”

Một test chỉ chạy `mapper.readTree(...)` và kết luận contract pass có thể bỏ sót lỗi mapping nghiệp vụ. Tốt hơn nên assert handler đã liên kết đúng order và reservation, không cập nhật một order khác hoặc bỏ sót field quan trọng.

Dù vậy, fake `OrderProjection` chỉ kiểm tra đường logic của handler. Để chứng minh database projection thực tế được ghi đúng, cần integration test với repository/transaction riêng.

## 8. Message metadata và headers

Một số phiên bản Pact JVM message DSL hỗ trợ khai báo metadata cho message, ví dụ `contentType`. Minh họa cách biểu diễn ở mức contract:

```java
MessagePact eventWithMetadata(MessagePactBuilder builder) {
    return builder
        .expectsToReceive("a reservation created event")
        .withMetadata(Map.of(
            "contentType", "application/json",
            "eventType", "ReservationCreated"
        ))
        .withContent(new PactDslJsonBody()
            .stringValue("eventType", "ReservationCreated"))
        .toPact();
}
```

Khi dùng metadata matcher, cần kiểm tra các điểm sau:

- Những metadata này là **message metadata trong Pact**, không tự có nghĩa chúng đã được đặt làm Kafka headers hoặc RabbitMQ properties khi publish.
- Producer verification phải cung cấp metadata tương ứng qua API mà Pact provider test version hỗ trợ; nếu chỉ trả body bytes thì có thể chưa xác minh metadata.
- Mỗi loại transport có định dạng khác nhau cho key, value, byte encoding hoặc content-type mapping.
- Nếu consumer đọc header để phân nhánh, test cần kiểm tra **broker adapter chuyển header vào handler** một cách đúng đắn.
- Không lưu authorization token thực hoặc khóa bí mật trong message Pact.

Ví dụ `eventType` vừa có trong body vừa ở metadata chỉ hợp lý nếu giao diện thật cam kết tính nhất quán đó. Nếu nó xuất hiện ở cả hai nơi, một Pact matcher đơn giản chưa chắc chứng minh **hai bản sao luôn bằng nhau**; cần integration test hoặc validation nghiệp vụ bổ sung.

## 9. Xác minh producer: nội dung thật phải được tạo bởi code provider

Consumer test và producer verification giải quyết hai câu hỏi khác nhau:

| Bằng chứng | Câu hỏi |
|---|---|
| **Consumer message test** | Khi nhận message theo hợp đồng, mã consumer có deserialize/xử lý đúng không? |
| **Producer/provider verification** | Khi producer ở state yêu cầu, mã producer có tạo message phù hợp kỳ vọng consumer không? |
| **Broker integration test** | Producer có publish đúng topic/routing key/header và consumer có nhận được không? |
| **End-to-end/eventual consistency test** | Sau tác vụ nghiệp vụ, event có được phát và ảnh hưởng đúng dữ liệu của subscriber không? |

Với Pact JVM provider verification cho asynchronous messages, một mô hình phổ biến là cấu hình **message test target** và một method có annotation chỉ ra message description mà nó có thể tạo.

Ví dụ khung JUnit Jupiter:

```java
@Provider("InventoryService")
@PactFolder("src/test/resources/pacts")
class InventoryMessageProviderPactTest {

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        if (context != null) {
            context.setTarget(new MessageTestTarget());
        }
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyMessages(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("a reservation has been created for order ord-1001")
    void reservationExists() {
        fixture.replaceReservation(
            "ord-1001", "res-1001", "SKU-1001", 2);
    }

    @PactVerifyProvider("a reservation created event")
    byte[] reservationCreatedMessage() throws Exception {
        Reservation reservation =
            repository.findByOrderId("ord-1001")
                .orElseThrow();

        return reservationEventFactory
            .serializeReservationCreated(reservation);
    }
}
```

Các lớp `fixture`, `repository`, `reservationEventFactory` được ứng dụng Inventory Service tự triển khai; không phải API mặc định của Pact. Phần import và wiring được lược bỏ, ví dụ mô tả đường verification chứ không thay thế cấu hình dự án thực.

Ý nghĩa:

- `@Provider` phải khớp provider name trong Pact.
- `@PactFolder` cung cấp Pact files cho môi trường test; có thể lấy từ Broker ở CI.
- `MessageTestTarget` chỉ định verifier so một message được producer tạo.
- `@PactVerifyProvider(...)` gắn method tạo message với interaction description.
- `@State(...)` chuẩn bị reservation có thật trong nguồn dữ liệu test.
- `reservationEventFactory.serializeReservationCreated(...)` cần đi qua **cùng logic mapping/serialization mà producer sử dụng**.
- `context.verifyInteraction()` kích hoạt xác minh tương ứng.

**Lưu ý về metadata:** ví dụ trả `byte[]` để minh họa body. Nếu Pact interaction có metadata bắt buộc, provider test phải trả hoặc cung cấp metadata theo cơ chế phù hợp với version Pact JVM, không giả định `byte[]` tự chứa broker headers. Một số API hỗ trợ wrapper content+metadata; phải chọn đúng loại được bản đang dùng hỗ trợ.

### 9.1. Không trả JSON hardcode chỉ để “pass Pact”

Phản ví dụ:

```java
@PactVerifyProvider("a reservation created event")
byte[] fakeMessage() {
    return """
        {"eventType":"ReservationCreated",
         "eventVersion":1,
         "reservation":{"orderId":"ord-1001"}}
        """.getBytes(StandardCharsets.UTF_8);
}
```

Method này có thể khớp hợp đồng mẫu nhưng không chứng minh code publisher/event mapper thật tạo được message ấy. Tốt hơn là gọi **factory/serializer thực tế**, dùng reservation được setup trong provider state và giữ những phụ thuộc ngoài ranh giới test dưới dạng test double có kiểm soát.

Tuy nhiên, message Pact verification không nhất thiết phải khởi chạy broker; vì thế nó không chứng minh publisher cuối cùng gửi đúng Kafka topic hay RabbitMQ routing key. Đó là lớp kiểm tra riêng.

## 10. Cách xử lý provider state cho message

Trong HTTP Pact, provider state thường seed dữ liệu để request được xử lý. Trong message Pact, state giúp producer tạo message theo tình huống mà consumer kỳ vọng.

Ví dụ các state:

- “Reservation `res-1001` đã được tạo cho order `ord-1001`”.
- “Reservation `res-1001` đã bị hủy”.
- “Stock reservation thất bại vì SKU hết hàng”.
- “Order không thuộc tenant hiện tại”.

Một state handler cần:

1. Tạo đúng dữ liệu trong database test hoặc một aggregate có kiểm soát.
2. Đảm bảo hàm sinh message có thể quan sát state đó.
3. Không dựa vào việc interaction khác chạy trước.
4. Không sử dụng production database hoặc tenant thật.
5. Không giả lập chính payload nếu mục tiêu là kiểm tra serializer/mapping thật.
6. Tách state theo từng loại event khi cấu trúc hoặc ngữ nghĩa khác nhau.
7. Giới hạn quyền ghi của fixture để tránh xóa dữ liệu ngoài phạm vi test.

Ví dụ với `ReservationCreated`, state setup tạo reservation ở trạng thái `RESERVED`; provider message method dùng reservation ấy để xây event. Nếu state là `CANCELLED` mà event factory vẫn phát `ReservationCreated`, verification nên làm lộ mâu thuẫn ở nơi mà contract có thể quan sát.

### 10.1. State không bảo đảm event đã được publish

Việc seed một reservation trong database test **không chứng minh outbox row đã được commit, producer đã publish hay Kafka đã nhận message**. Để kiểm chứng những hành vi đó, cần test khác quan sát transaction, outbox, publication path và broker adapter.

Trong hệ thống dùng transactional outbox, phân biệt:

- **Event mapping test:** dữ liệu reservation chuyển thành JSON event đúng schema.
- **Outbox persistence test:** transaction nghiệp vụ ghi event vào outbox đúng thời điểm.
- **Publisher integration test:** process đọc outbox và publish đúng message với key/headers.
- **Consumer integration test:** subscriber nhận message và cập nhật dữ liệu với chính sách retry/idempotency.

Pact chủ yếu bảo vệ điều kiện **tương thích nội dung message giữa hai ứng dụng**; các lớp còn lại bảo vệ đường vận chuyển và vận hành.

## 11. Pact message matching: field cố định, dynamic và cấu trúc lồng nhau

Một contract quá chặt sẽ fail vì timestamp/ID thay đổi hợp lệ. Một contract quá lỏng sẽ bỏ lọt breaking change.

| Thành phần | Matching rule hợp lý | Khi nào không nên dùng matcher rộng |
|---|---|---|
| `eventId` | String đúng cú pháp ID | Nếu ID phải thỏa một version/variant cụ thể |
| `eventType` | Exact `ReservationCreated` | Vì subscriber phân nhánh theo event type |
| `eventVersion` | Exact 1 hoặc tập version consumer hỗ trợ | Khi consumer hiện chỉ có decoder v1 |
| `occurredAt` | Timestamp có offset/UTC theo policy | Khi producer đổi thành local string không offset |
| `reservationId` | String/opaque ID | Nếu consumer cần prefix/UUID chính thức |
| `orderId` | String mẫu hoặc giá trị gắn với tình huống | Nếu business logic cần đúng order của event |
| `quantity` | Integer hợp lệ | Khi consumer phụ thuộc quantity dương, không được chỉ kiểm tra kiểu |
| `lineItems[]` | Array với element schema/matcher | Khi thứ tự hoặc số phần tử mang ngữ nghĩa |

Với JSON, thứ tự thuộc tính và whitespace không phải cam kết nghiệp vụ. Đừng so raw JSON string rồi fail vì đổi thứ tự field, trong khi producer vẫn đúng schema.

Các ràng buộc như “`eventId` không trùng qua các event”, “`occurredAt` sau thời điểm commit” hay “tổng quantity bằng số lượng order” thường **vượt quá** khả năng của một matching rule trên một message đơn lẻ; cần integration/stateful tests.

### 11.1. Null, absent và empty

Ba payload sau có thể khác ngữ nghĩa:

```json
{}
```

```json
{"reservationId": null}
```

```json
{"reservationId": ""}
```

Nếu consumer phải dùng reservation ID để tra cứu, không nên coi các trường hợp này tương đương. Một matcher string theo kiểu có thể không bảo vệ non-empty; phải đặt quy tắc phù hợp với nhu cầu thực tế.

Khi thêm field tùy chọn, cần xác định field **vắng mặt**, **null** và **có default** được consumer deserializer xử lý thế nào. Java record với kiểu primitive có thể âm thầm nhận default không mong muốn nếu dữ liệu thiếu, tùy cấu hình mapper.

## 12. Schema evolution: message phiên bản mới và consumer cũ

Trong event-driven architecture, producer và subscriber thường được triển khai lệch thời điểm. Một event `ReservationCreated` phiên bản 2 có thể xuất hiện khi vẫn còn nhiều subscriber chỉ hiểu phiên bản 1.

Ví dụ v1:

```json
{
  "eventType": "ReservationCreated",
  "eventVersion": 1,
  "reservation": {
    "reservationId": "res-1001",
    "orderId": "ord-1001",
    "quantity": 2
  }
}
```

Một phương án v2:

```json
{
  "eventType": "ReservationCreated",
  "eventVersion": 2,
  "reservation": {
    "reservationId": "res-1001",
    "orderId": "ord-1001",
    "quantity": 2,
    "warehouseId": "HCM-01"
  }
}
```

**Thêm `warehouseId` chưa chắc phá vỡ client** nếu client bỏ qua unknown fields. Nhưng nếu consumer Java/Jackson dùng strict deserializer hoặc switch theo `eventVersion` chỉ chấp nhận 1, message v2 có thể bị từ chối.

Các thay đổi rủi ro:

| Thay đổi producer | Nguy cơ với consumer |
|---|---|
| Đổi `reservationId` thành `id` | Deserializer/mapping không tìm thấy field |
| Đổi `quantity` từ number thành string | Parse sai kiểu hoặc logic tính toán lỗi |
| Đổi `eventType` | Message được route vào sai handler hoặc bị bỏ |
| Đổi `eventVersion` không có cơ chế fallback | Consumer cũ từ chối event |
| Thêm field tùy chọn | Có thể phù hợp nếu consumer bỏ qua unknown fields |
| Thêm field bắt buộc mà consumer cũ chưa gửi/đọc theo protocol | Cần xét hướng dữ liệu và policy version |
| Bỏ field consumer đang dùng | Breaking change trực tiếp |
| Đổi đơn vị `amount` nhưng giữ number | Sai nghiệp vụ, schema matching có thể bỏ sót |
| Đổi timezone/precision của timestamp | Parser hoặc logic thời gian có thể lỗi |
| Đổi schema/encoding JSON sang Avro | Consumer JSON decoder không còn đọc được |

Đừng tự tuyên bố thay đổi “backward compatible” chỉ vì linter/schema registry báo không có breaking change. Cần kiểm tra những consumer thật đang được hỗ trợ và các message tồn đọng trong broker.

### 12.1. Hai chiều tương thích

- **Producer mới → consumer cũ:** consumer cũ có đọc được message producer mới phát?
- **Producer cũ / message cũ → consumer mới:** consumer mới có xử lý được message được lưu hoặc replay trước khi nâng cấp?

Với topic có retention dài hoặc dead-letter replay, message cũ có thể được đọc sau khi consumer nâng cấp. Vì vậy, kể cả khi đã triển khai đồng bộ producer/consumer mới, việc bỏ hỗ trợ message cũ có thể gây lỗi.

### 12.2. Đổi schema nhưng giữ eventType

Nếu biến đổi mang ý nghĩa khác hẳn, đôi khi nên tạo **event type mới** hoặc version mới thay vì thay định nghĩa ngầm của cùng tên. Ví dụ `ReservationCreated` mang nghĩa “đã commit thành công” không nên bị đổi thành “request vừa được nhận” mà vẫn giữ tên và version cũ.

Pact có thể bảo vệ các field đã khai báo, nhưng đổi ý nghĩa mà dữ liệu vẫn cùng schema cần test nghiệp vụ và review hợp đồng ở cấp domain.

## 13. Không nhầm Pact messaging với khả năng bảo đảm delivery

Đây là ranh giới quan trọng nhất của contract testing bất đồng bộ.

| Thuộc tính | Message Pact đơn lẻ có chứng minh trực tiếp không? | Test bổ sung |
|---|---|---|
| Payload chứa field và giá trị theo matcher | Có, với interaction đã mô tả | Có thể bổ sung schema test |
| Producer serializer tạo đúng body | Có, nếu provider test gọi code serializer thật | Producer component test |
| Metadata được map đúng theo Pact | Có, khi khai báo và verifier hỗ trợ metadata | Broker adapter test nếu có header riêng |
| Kafka topic/partition đúng | Không mặc định | Test publisher với broker |
| RabbitMQ exchange/routing key đúng | Không mặc định | Broker integration test |
| Message được gửi sau commit | Không | Transactional outbox/integration test |
| At-least-once delivery | Không | Broker/system integration test |
| Exactly-once business effect | Không | Idempotency và stateful test |
| Thứ tự giữa các event | Không mặc định | Partitioning/ordering test |
| Retry/backoff đúng | Không | Consumer integration test |
| Dead-letter routing | Không | DLQ test |
| Producer luôn phát event khi nghiệp vụ xảy ra | Không chỉ từ message verification | Domain event publishing/outbox test |

Pact message verifier kiểm tra thông điệp **nếu** producer được gọi để tạo nó trong tình huống cụ thể. Nó không chứng minh rằng mọi execution path ngoài đời đều phát thông điệp đó.

## 14. Duplicate delivery, idempotency và ordering

Nhiều hệ thống messaging có thể giao cùng một event nhiều lần khi consumer crash sau khi xử lý nhưng trước khi ack/commit offset. Vì vậy, `eventId` thường quan trọng với subscriber.

Ví dụ handler có cơ chế deduplication:

```java
void handle(ReservationCreated event) {
    if (processedEventRepository.existsById(event.eventId())) {
        return; // Đã xử lý trước đó.
    }

    // Trong hệ thống thật phải phối hợp transaction và
    // unique constraint để tránh race giữa các consumer.
    orderProjection.apply(event);
    processedEventRepository.save(event.eventId());
}
```

Đây là pseudocode nghiệp vụ, **chưa phải thiết kế idempotency production-safe**. Nếu lưu `eventId` và cập nhật projection không nguyên tử, hoặc hai consumer chạy song song, có thể xảy ra duplicate effect. Cần transaction, uniqueness và cơ chế xử lý retry phù hợp.

Một Pact message test có thể khẳng định `eventId` có mặt và parse được. Để chứng minh idempotency, phải phát **cùng event hai lần** trong integration/stateful test rồi đo tác động lên database hoặc domain state.

Tương tự, ordering không được chứng minh bằng một Pact interaction đơn lẻ. Nếu `ReservationCancelled` đến trước `ReservationCreated`, consumer cần chính sách rõ: buffer, retry, ignore hoặc xử lý dựa trên version/sequence number. Việc này cần test nhiều message, kiểm tra partition key/routing và storage state.

## 15. Consumer xử lý message không hợp lệ như thế nào?

Pact interaction thường đại diện các message **được producer cam kết phát**. Nhưng consumer còn phải an toàn khi gặp message hỏng hoặc version không hỗ trợ.

Ví dụ những dữ liệu cần kiểm thử bổ sung:

```json
{
  "eventType": "ReservationCreated",
  "eventVersion": 1,
  "reservation": {
    "reservationId": null,
    "orderId": "ord-1001",
    "quantity": "2"
  }
}
```

Consumer phải có chính sách cho:

- Dữ liệu thiếu field cần thiết.
- Sai kiểu JSON, body không parse được.
- Event version mới chưa được hỗ trợ.
- Message chứa PII hoặc field không được phép.
- Event duplicate hoặc out-of-order.
- Poison message liên tục fail.
- Retryable vs non-retryable processing failures.

**Không cần đưa mọi payload sai vào Pact** nếu producer không bao giờ được phép phát chúng; có thể dùng unit tests cho decoder/validation và broker integration tests cho retry/DLQ. Pact giữ vai trò kiểm tra **thỏa thuận giữa producer và consumer**; robustness test giải quyết tình huống ngoài hợp đồng.

### 15.1. Fail fast hay bỏ qua?

Không có chính sách mặc định đúng cho mọi hệ thống. Với event kế toán hoặc tồn kho, âm thầm bỏ qua message chưa hiểu có thể gây mất dữ liệu. Với notification ít quan trọng, một chiến lược khác có thể chấp nhận được. Nên ghi rõ:

- Message nào được retry?
- Sau bao nhiêu lần sẽ gửi DLQ?
- Khi nào cần cảnh báo và xử lý thủ công?
- Consumer commit offset/ack tại thời điểm nào?
- Có cơ chế replay an toàn, chống duplicate side effect hay không?

Những cam kết này thuộc integration/operational contract, không phải chỉ JSON matching.

## 16. Pact Broker và quản lý phiên bản message contracts

Với hai repository độc lập, có thể sử dụng Pact Broker như với HTTP Pact:

```mermaid
flowchart TD
    A[OrderService consumer CI] --> B[JUnit Jupiter message contract test]
    B --> C[Pact message artifact]
    C --> D[Publish Pact theo consumer version]
    D --> E[InventoryService provider CI]
    E --> F[Generate message bằng producer code thật]
    F --> G[Verify content/metadata với Pact]
    G --> H[Publish result theo provider version]
    H --> I[can-i-deploy theo môi trường đích]
    I --> J[Triển khai khi đủ bằng chứng tương thích]
```

Một hợp đồng cần được gắn với:

- Tên consumer/subscriber ổn định.
- Tên provider/producer ổn định.
- Consumer version, commit và branch.
- Provider version và kết quả verification.
- Pact content/specification version.
- Thông tin môi trường triển khai nếu dùng matrix compatibility.

**Consumer publish Pact không đồng nghĩa producer đã verify.** Producer CI phải lấy tương tác liên quan, sinh message từ code thật và công bố kết quả. `can-i-deploy` dùng ma trận bằng chứng được Broker biết; không chứng minh topic, retry, ordering hoặc dữ liệu nghiệp vụ chưa được kiểm tra.

Nếu tồn tại nhiều consumer (OrderService, ShippingService, BillingService), producer cần xét những Pact của phiên bản subscriber còn được hỗ trợ. Một sự kiện v2 có thể phù hợp với ShippingService nhưng phá vỡ OrderService v1 vẫn đang chạy.

### 16.1. Đánh giá thời điểm rollout

Đối với HTTP, producer/provider và consumer có thể nâng cấp độc lập. Với event-driven systems, còn thêm **message đã nằm trong broker**:

1. Producer mới có thể phát event khiến subscriber cũ không hiểu.
2. Subscriber mới có thể phải đọc event cũ còn trong retention.
3. DLQ replay có thể đưa message của schema cũ quay lại sau nhiều ngày.
4. Một consumer group có thể gồm pod chạy hai phiên bản trong giai đoạn rolling deployment.

Khi đánh giá deploy, phải xét cả **phiên bản ứng dụng đang chạy** và **dữ liệu lưu trong broker**, không chỉ cặp Pact consumer/provider mới nhất.

## 17. Phối hợp Pact với AsyncAPI và Schema Registry

**AsyncAPI** mô tả API bất đồng bộ ở phạm vi rộng: server/broker, channels, operations, messages, payload và bindings. **Pact** tập trung vào những interaction cụ thể mà consumer thực sự cần. Hai công cụ bổ sung nhau:

| Công cụ | Giá trị chính | Giới hạn |
|---|---|---|
| Pact message | Kiểm tra kỳ vọng consumer và khả năng producer sinh message đúng theo matching rules | Không tự bảo đảm broker delivery/routing hoặc mọi message type |
| AsyncAPI | Tài liệu/giao diện cho channel, message, protocol binding và luồng giao tiếp | Đặc tả đúng không tự chứng minh implementation |
| JSON Schema | Validation cấu trúc và kiểu của JSON payload | Không chứng minh side effect, deduplication, ordering |
| Schema Registry | Quản lý schema/version và chính sách compatibility theo format công bố | Không tự chứng minh mọi consumer code xử lý nghiệp vụ đúng |
| Broker integration test | Xác minh topic, headers, consumer subscription, publish/receive | Có thể chậm, cần hạ tầng cô lập |

Nếu sử dụng Avro hoặc Protobuf, không nên tự động giả định Pact JSON body matcher sẽ xác minh đầy đủ wire format binary. Pact plugins và các tính năng nội dung phù hợp có thể hỗ trợ một số trường hợp, nhưng **phải kiểm tra version/spec/plugin compatibility và khả năng verifier hai phía**. Ngoài Pact, vẫn có thể dùng schema registry compatibility checks và integration tests qua serializer/deserializer thực tế.

### 17.1. Một nguồn sự thật hay nhiều hình thức hợp đồng?

Tổ chức có thể có AsyncAPI cho tài liệu, JSON Schema/Avro cho payload và Pact cho các interaction của từng consumer. Nếu không có quy trình kiểm tra chéo, ba hình thức có thể trôi lệch.

Ví dụ AsyncAPI khai báo `eventVersion` là integer, nhưng một consumer Pact vẫn cho phép string; hoặc producer schema mới bỏ field mà Pact cũ vẫn yêu cầu. Nên có người sở hữu schema và pipeline kiểm tra compatibility giữa công bố và implementation, thay vì kỳ vọng một công cụ tự đồng bộ mọi nguồn.

## 18. Spring Cloud Contract cho messaging là lựa chọn khác

Spring Cloud Contract (SCC) có khả năng hỗ trợ **messaging contracts**, sinh generated tests và stubs tùy stack/integration được cấu hình. Một workflow SCC thường provider-driven: phía producer mô tả contract và dùng generated tests để kiểm tra ứng dụng, phía consumer nhận stub/message fixture để test handler.

Pact messaging là consumer-driven khi consumer khai báo các message cần xử lý và provider verification kiểm tra message được tạo từ code producer. Cả hai đều phục vụ mục tiêu tương thích, nhưng:

- DSL và matching rules của SCC không tương đương trực tiếp với Pact.
- Một SCC stub sinh thành công không chứng minh producer thực tế publish đúng broker nếu chưa test đường publish.
- Một Pact message mock xanh không chứng minh producer thật đã được verify.
- Stub/contract artifacts phải gắn version và có nguồn sở hữu nhất quán.
- Nếu dự án dùng cả hai, cần tránh tạo hai hợp đồng mâu thuẫn cho cùng message mà không có cơ chế review.

Không nên chọn một tool chỉ vì nó có tên “contract”; hãy xác định rõ ai sở hữu tương tác, ai xác minh implementation và bằng chứng cần có trước deploy.

## 19. Cô lập môi trường và dữ liệu test khi xác minh producer

Một message verifier có thể cần provider state như “reservation đã được tạo”. Nên dựng dữ liệu tổng hợp trong test DB/container, tránh dùng production, đảm bảo test có thể chạy lại mà không ảnh hưởng tương tác khác.

Điểm thực hành:

1. Seed một reservation có order ID, SKU, quantity xác định.
2. Gọi **event mapper/factory thật** để lấy message.
3. Không publish message sang production topic chỉ để chạy provider verification.
4. Dùng Clock cố định nếu timestamp quan trọng trong stateful test; dùng matcher phù hợp cho timestamp động.
5. Sử dụng event ID/tenant test thuộc namespace riêng.
6. Không đưa token, khóa ký, email thực hoặc PII vào Pact artifact.
7. Không để parallel jobs xóa/đổi chung reservation fixture.
8. Dọn tài nguyên sau test bằng namespace hoặc hủy container test; không chạy lệnh xóa toàn bộ broker dùng chung.

Nếu muốn xác minh publish path thực tế, dựng broker test cô lập (ví dụ container Kafka/RabbitMQ) và dùng topic/queue riêng. Test này nên nằm ở lớp integration test, tách với message Pact component test nếu yêu cầu về tốc độ và cô lập khác nhau.

## 20. Chẩn đoán mismatch giữa consumer Pact và producer message

Một provider verification failure có thể báo sai khác ở:

- Message description/tên interaction.
- Content type hoặc metadata.
- Payload thiếu field.
- Field sai kiểu.
- Giá trị literal không đúng.
- Regex định dạng không khớp.
- Object/array không còn đúng cấu trúc.
- Provider state setup lỗi hoặc method sinh message không được gọi.

Ví dụ báo cáo minh họa, không phải log nguyên văn của một Pact JVM release:

```text
Interaction: a reservation created event
Provider: InventoryService
Consumer: OrderService

Expected:
  $.eventType = "ReservationCreated"
  $.eventVersion = 1
  $.reservation.reservationId : string
  $.reservation.quantity : integer

Actual:
  $.eventType = "ReservationSaved"
  $.eventVersion = 2
  $.reservation.id = "res-1001"
  $.reservation.quantity = "2"

Result: FAILED
```

Cách điều tra theo thứ tự:

1. Đảm bảo consumer test thực chạy và Pact interaction đúng đã được publish.
2. Đảm bảo provider verifier nạp đúng Pact và xác định đúng message description.
3. Kiểm tra provider state có dữ liệu cần thiết và method producer có gọi code thật.
4. So actual payload với expected theo từng JSON path.
5. Đọc matching rules để phân biệt field cần exact hay chỉ cần type/regex.
6. Xác nhận thay đổi là bug hay schema evolution có chủ đích.
7. Nếu producer sai so với hợp đồng còn được dùng, sửa producer.
8. Nếu consumer thật đã thay đổi nhu cầu, cập nhật consumer test/Pact rồi publish version mới và verify lại.
9. Không ghi đè nội dung Pact của cùng một consumer version bất biến để che kết quả cũ.
10. Sau khi verification xanh, vẫn kiểm tra broker adapter và reliability ở lớp test phù hợp.

### 20.1. Các failure thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng sửa |
|---|---|---|
| Không có message từ provider method | State/factory không tạo được event | Kiểm tra fixture và code sinh message |
| Message method không được tìm thấy | Description `@PactVerifyProvider` không khớp | Đồng bộ interaction name |
| Body sai field | Producer DTO/serializer đổi | So mapping thực với contract |
| `eventVersion` sai literal | Producer đổi schema nhưng consumer chưa hỗ trợ | Review migration/version strategy |
| Metadata mismatch | Thiếu content type/transport mapping | Tạo metadata đúng trong provider verification |
| Timestamp mismatch | Offset/precision khác chính sách | Chốt format và sửa serializer/matcher đúng |
| Consumer test xanh, producer verification đỏ | Producer chưa đáp ứng Pact | Điều tra actual message producer |
| Producer verification xanh, Kafka consumer vẫn lỗi | Topic/key/headers/deserializer/broker behavior | Broker integration test |
| Test chỉ chạy 0 interaction | Sai source Pact, selector hoặc JUnit setup | Không coi là pass; sửa CI |
| Message test flaky | Shared fixture, clock, parallel state mutation | Cô lập state và versions |

## 21. Thực hành theo từng lớp kiểm thử

Một bài thực hành phù hợp với Java/Spring:

**Lớp A — Consumer contract.** Tạo `MessagePact` cho `ReservationCreated`. Dùng Pact mock message để gọi `ReservationEventHandler` thật. Assert projection liên kết `ord-1001` với `res-1001`; cố tình đổi `eventType` hoặc bỏ `reservationId` để quan sát lỗi.

**Lớp B — Producer verification.** Ở Inventory Service, setup reservation bằng provider state; dùng event factory thật serialize thông điệp và trả cho Pact verifier. Cố tình đổi field `reservationId` thành `id` rồi quan sát mismatch.

**Lớp C — Broker adapter integration.** Với broker test cô lập, thực hiện thao tác tạo reservation, kiểm tra publisher gửi đúng topic/routing, key và headers; cho subscriber nhận message qua deserializer thật.

**Lớp D — Reliability/stateful.** Gửi lại cùng `eventId` hai lần, đo projection không bị cập nhật trùng. Đưa message sai schema hoặc không hỗ trợ version vào handler và kiểm tra retry/DLQ theo chính sách.

**Lớp E — CI/CD.** Publish Pact với consumer version/branch, publish producer verification với provider version, kiểm tra `can-i-deploy` và ghi nhận deploy. Đừng coi kết quả lớp A thay thế B–D.

```mermaid
flowchart LR
    A[Message Pact consumer test] --> B[Provider message verification]
    B --> C[Broker adapter integration]
    C --> D[Idempotency/retry/DLQ tests]
    D --> E[CI compatibility + deploy]
```

Các lớp có thể chạy ở các pipeline khác nhau để cân bằng tốc độ, tài nguyên và độ tin cậy. Phải phân biệt loại bằng chứng trong báo cáo để người phát triển không nhầm “message JSON matches” với “đã bảo đảm end-to-end delivery”.

## 22. Checklist thiết kế hợp đồng thông điệp bất đồng bộ

- [ ] Phân biệt producer/provider, subscriber/consumer và broker.
- [ ] Đặt tên message interaction có ý nghĩa nghiệp vụ, không chỉ “receive a message”.
- [ ] Xác định payload, envelope và metadata/header thuộc ranh giới consumer cần.
- [ ] Đã chọn schema/encoding (JSON, Avro, Protobuf...) và toolchain thực sự hỗ trợ.
- [ ] Pact consumer test chạy với JUnit Jupiter và API message Pact phù hợp phiên bản.
- [ ] Test đưa message mẫu qua handler/decoder thật, không chỉ parse một JSON giả độc lập.
- [ ] `eventType` và `eventVersion` được match đúng nhu cầu phân nhánh.
- [ ] ID, timestamp và field động có matcher phù hợp, không đóng băng giá trị runtime.
- [ ] Các field bắt buộc, null/absent, kiểu dữ liệu, array/object lồng nhau được mô tả.
- [ ] Metadata quan trọng được kiểm tra cùng cách mapping sang broker adapter.
- [ ] Producer verification dùng code event factory/serializer thật, không trả JSON hardcode.
- [ ] Provider state dựng dữ liệu tổng hợp, cô lập, có thể chạy lại.
- [ ] Đã kiểm tra producer mới với consumer cũ còn hỗ trợ.
- [ ] Đã xét khả năng consumer mới đọc message cũ trong retention hoặc DLQ replay.
- [ ] Có test khác cho topic, routing key, partition, header, delivery và retry/DLQ.
- [ ] Có test stateful cho duplicate handling, idempotency và ordering khi nghiệp vụ cần.
- [ ] Không lưu credential, token, secret hoặc dữ liệu cá nhân thật trong Pact/log.
- [ ] Pact artifact và verification results gắn với commit/build/version tương ứng.
- [ ] CI không coi “0 interactions verified” hay “consumer mock xanh” là provider-compatible.
- [ ] `can-i-deploy` chỉ được dùng theo bằng chứng có thật, không thay cho broker integration tests.
- [ ] Thay đổi message contract được review và version hóa, có phương án rollout/replay rõ ràng.

**Kết luận:** Pact asynchronous message contract kiểm tra **thỏa thuận về thông điệp** giữa ứng dụng phát và ứng dụng nhận, chứ không phải chỉ kết nối tới broker. Consumer test cần chứng minh handler thật xử lý được message mẫu; producer verification cần chứng minh code producer thật tạo được message đúng content và metadata theo những quy tắc mà consumer đã công bố. Khi kết hợp hai phía với quản lý phiên bản trên Pact Broker, schema evolution có kiểm soát và các test bổ sung cho topic, routing, idempotency, retry và delivery, nhóm có thể triển khai độc lập an toàn hơn mà không nhầm một message hợp lệ về cấu trúc với một hệ thống bất đồng bộ đã vận hành đúng.
