# Công bố và xác minh hợp đồng thông điệp trong cùng vòng đời Broker

## 1. Mục tiêu và tình huống thực tế

Trong kiến trúc microservice Java/Spring, **order-service** phát sự kiện **OrderPlaced** khi đơn hàng được xác nhận. **fulfillment-service** nhận event từ Kafka/RabbitMQ để lập yêu cầu đóng gói. Hai dịch vụ có thể biên dịch và vượt qua unit test độc lập, nhưng một thay đổi tên field, kiểu JSON hoặc message metadata ở producer vẫn có thể làm consumer lỗi.

**Pact message contract testing** nối nhu cầu của consumer với producer bằng một hợp đồng có thể kiểm chứng tự động. Consumer khai báo message interaction và xử lý message mẫu; Pact xuất **pact file**. Producer dùng Pact verifier gọi logic sinh thông điệp thật, kiểm tra payload và metadata theo pact. **Pact Broker** quản lý pact và verification results theo phiên bản ứng dụng để phục vụ CI/CD và quyết định triển khai.

Bài thuộc chương **Pact thông điệp** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Trong phạm vi thực hành contract testing bằng Pact, Pact Broker và Spring Cloud Contract trên Java/Spring, bài này hướng tới **cả vòng đời** từ công bố message pact của consumer, provider verification của producer, versioning đến can-i-deploy. Nội dung cũng làm rõ phần nào của việc vận chuyển Kafka/RabbitMQ **không được Pact kiểm tra**.

Sau bài học, bạn có thể:

- Xác định đúng message consumer, producer/provider và vai trò của Pact Broker.
- Viết interaction Pact cho event JSON, chọn matching rules cho contents và metadata.
- Tổ chức consumer test để xử lý payload mẫu bằng handler thực.
- Tổ chức provider verification dùng message factory/serializer thực thay vì JSON hardcode.
- Publish pact và verification results với consumer/provider version, branch đúng.
- Hiểu pending/WIP pacts, version selectors, can-i-deploy và recording deployments.
- Chẩn đoán sự cố khi pact không được tải, schema sai, thiếu metadata hoặc publish thất bại.

## 2. Pact Broker không phải broker vận chuyển thông điệp

| Thành phần | Công dụng | Dữ liệu vận hành |
| --- | --- | --- |
| **Kafka/RabbitMQ** | Phân phối event nghiệp vụ từ producer đến subscriber. | Topic, queue, partition, offset, key, delivery, ACK. |
| **Pact Broker** | Lưu hợp đồng và kết quả xác minh tính tương thích theo phiên bản. | Pact JSON, pacticipant, consumer version, provider version, verification result, branch. |

Một OrderPlaced event thực được gửi qua Kafka/RabbitMQ; **không publish event nghiệp vụ lên Pact Broker**. Một pact file được publish lên Pact Broker; **không gửi pact file như message nghiệp vụ trên Kafka**. Pact Broker không tự đọc offset, quản lý partition hay quyết định số lần giao event.

Trong ví dụ:

~~~text
order-service (message PROVIDER/producer)
       |
       v
Kafka topic orders.events
       |
       v
fulfillment-service (message CONSUMER/subscriber)
~~~

**Provider name trong pact phải là order-service**, không phải Kafka, orders.events hay tên cluster. Một ứng dụng order-service có thể phát nhiều loại event và nhiều consumer có thể dùng cùng event.

## 3. Thiết kế contract cho sự kiện OrderPlaced

Ví dụ contents:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ORD-2026-101",
  "customerId": "CUS-42",
  "totalAmount": 125000,
  "currency": "VND",
  "occurredAt": "2026-12-12T10:15:30Z"
}
~~~

Ví dụ message metadata:

~~~text
contentType = application/json
eventType   = OrderPlaced
~~~

Fulfillment-service dùng eventType để chọn handler; orderId để tạo yêu cầu đóng gói; totalAmount để áp chính sách nghiệp vụ; eventId để xử lý theo dõi/khử trùng lặp và occurredAt để ghi nhận thời điểm. Nếu consumer chỉ hỗ trợ schemaVersion = 1 thì đó là một giá trị **phân loại** cần được bảo vệ.

Không phải tất cả field có cùng quy tắc:

| Thành phần | Ví dụ | Quy tắc hợp đồng gợi ý |
| --- | --- | --- |
| eventType | OrderPlaced | Equality, vì consumer phân nhánh theo loại event. |
| schemaVersion | 1 | Equality nếu consumer chỉ hỗ trợ v1. |
| eventId | evt-1001 | String/pattern; ID thay đổi từng event. |
| orderId | ORD-2026-101 | String/pattern định danh. |
| customerId | CUS-42 | String/pattern khi consumer dùng. |
| totalAmount | 125000 | Integer/number theo đơn vị tiền đã thống nhất. |
| currency | VND | Equality nếu consumer chỉ hỗ trợ VND. |
| occurredAt | UTC timestamp | Format/regex mà parser consumer hiểu. |
| contentType metadata | application/json | Equality nếu decoder phụ thuộc media type. |

Giá trị mẫu eventId và occurredAt giúp consumer test có dữ liệu xác định; **không buộc producer thật phát đúng ID/thời điểm mẫu**. Ngược lại, matcher chỉ nói eventType là string sẽ quá lỏng: PaymentCaptured cũng là string nhưng fulfillment không xử lý nó như OrderPlaced.

Trong ví dụ totalAmount dùng integer VND. Nếu hai hệ thống hiểu khác đơn vị tiền, một matcher integer không đủ bảo vệ nghiệp vụ; cần thỏa thuận rõ minor units, scale hoặc decimal.

## 4. So sánh với hợp đồng HTTP

| Câu hỏi | HTTP request/response Pact | Asynchronous message Pact |
| --- | --- | --- |
| Consumer làm gì? | Gửi HTTP request và đọc response. | Nhận event và xử lý contents/metadata. |
| Interaction chứa gì? | Method, path, header, status, body. | Message contents, metadata, matchers, provider state. |
| Consumer test dùng gì? | HTTP client thật tới Pact mock server. | Message mẫu từ Pact đi qua handler/decoder thật. |
| Provider verification làm gì? | Gọi HTTP endpoint của provider thật. | Gọi code producer tạo message thật và so khớp. |
| Cần Kafka chạy? | Không liên quan. | Không bắt buộc cho verification payload thuần túy. |
| Kiểm tra topic, key, offset? | Không. | Không mặc định. |

Pact Specification có thể hỗ trợ nhiều kiểu messaging, ví dụ asynchronous và một số synchronous message interactions. Bài sử dụng **asynchronous OrderPlaced event**; API library và cấu trúc pact file cần theo đúng loại interaction và phiên bản thực tế.

## 5. Sơ đồ một vòng đời Pact Broker

~~~mermaid
sequenceDiagram
    participant C as Fulfillment CI
    participant B as Pact Broker
    participant P as Order producer CI
    participant F as OrderEventFactory
    C->>C: Chạy Pact consumer message tests
    C->>C: Sinh pact file chứa message interaction
    C->>B: Publish pact với consumer version/branch
    P->>B: Chọn và tải pact cần xác minh
    B-->>P: Contents + metadata + matchers + states
    P->>P: Chuẩn bị provider state
    P->>F: Sinh message bằng code thật
    F-->>P: Actual payload và metadata
    P->>P: Pact verifier so khớp
    P->>B: Publish result với provider version
    C->>B: can-i-deploy theo environment
    B-->>C: Bằng chứng tương thích
~~~

Có **hai hành động publish** khác nhau:

1. Consumer publish **pact artifact**: phiên bản fulfillment-service yêu cầu contract gì.
2. Provider publish **verification result**: phiên bản order-service nào đã tạo được message đáp ứng contract đó.

Broker không tự chạy provider verifier chỉ vì consumer vừa publish pact. Cần pipeline provider được kích hoạt theo chính sách build, webhook hoặc lịch chạy thích hợp. **Pact được upload không có nghĩa pact đã được xác minh thành công.**

## 6. Chiều phụ thuộc consumer-driven

Order-service có thể phát message cho nhiều subscriber:

~~~text
order-service
   +--> fulfillment-service   cần orderId, totalAmount
   +--> notification-service  cần customerId, orderId
   +--> analytics-service     cần occurredAt, campaignId
~~~

Mỗi consumer có thể tạo pact riêng. Khi order-service muốn đổi JSON schema, provider CI cần lấy và verify **những pact tương ứng các consumer versions đang hoạt động hoặc dự kiến triển khai**, không chỉ một pact của fulfillment.

Contract consumer-driven phản ánh những field mà consumer thực sự sử dụng. Nếu fulfillment không dùng campaignId, không nên sao chép cả DTO producer rồi khóa chặt campaignId chỉ vì nó đang có. Nếu notification dùng customerId, pact của notification phải bảo vệ field đó ngay cả khi fulfillment không quan tâm.

## 7. Phân biệt contents, metadata và transport

~~~text
Message contents:
  {"eventType":"OrderPlaced","orderId":"ORD-2026-101",...}

Application metadata:
  contentType = application/json
  eventType   = OrderPlaced

Kafka transport:
  topic = orders.events
  key = ORD-2026-101
  partition = 3
  offset = 10427
~~~

**Contents** là payload được consumer deserialize; **metadata** là thuộc tính mà contract có thể kiểm tra nếu ứng dụng phụ thuộc nó. **Topic/partition/offset/routing** thuộc transport. Không mặc định một Kafka header được Pact ghi nhận nếu test không cung cấp và verifier không so khớp nó.

Nếu event có body đúng nhưng producer publish nhầm Kafka topic, Pact message verification vẫn có thể PASS. Muốn kiểm tra đúng topic/key/headers thực tế, viết integration test với Kafka/RabbitMQ hoặc Testcontainers.

## 8. Khai báo message Pact bằng Pact JVM

Ví dụ Java Pact DSL cho asynchronous message:

~~~java
import au.com.dius.pact.consumer.MessagePactBuilder;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.core.model.messaging.MessagePact;
import java.util.Map;

@Pact(consumer = "fulfillment-service", provider = "order-service")
MessagePact orderPlacedPact(MessagePactBuilder builder) {
    return builder
        .given("Đơn ORD-2026-101 đã được xác nhận")
        .expectsToReceive("Sự kiện OrderPlaced v1")
        .withMetadata(Map.of(
            "contentType", "application/json",
            "eventType", "OrderPlaced"))
        .withContent(new PactDslJsonBody()
            .stringType("eventId", "evt-1001")
            .stringValue("eventType", "OrderPlaced")
            .integerValue("schemaVersion", 1)
            .stringType("orderId", "ORD-2026-101")
            .stringType("customerId", "CUS-42")
            .integerType("totalAmount", 125000)
            .stringValue("currency", "VND")
            .stringMatcher(
                "occurredAt",
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                "2026-12-12T10:15:30Z"))
        .toPact();
}
~~~

Đoạn trên minh họa **ý nghĩa và luồng consumer DSL**; MessagePactBuilder, API metadata, imports và cách nhận message trong JUnit test có thể thay đổi giữa các phiên bản Pact JVM/Pact Specification. Khi đưa vào project thật, chọn bộ Pact consumer/verifier tương thích và điều chỉnh API theo phiên bản đang sử dụng.

**given** đặt tên điều kiện provider sẽ dựng; **expectsToReceive** đặt mô tả interaction; **withContent** lưu payload và matchers; **withMetadata** mô tả metadata có ý nghĩa với consumer. Không thêm method/path/status HTTP vào asynchronous message contract chỉ vì đã quen với HTTP Pact.

## 9. Consumer handler Java/Spring dùng chính bytes của message

DTO:

~~~java
public record OrderPlacedEvent(
    String eventId,
    String eventType,
    int schemaVersion,
    String orderId,
    String customerId,
    long totalAmount,
    String currency,
    String occurredAt
) {}
~~~

Handler:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;

public final class OrderPlacedHandler {
    private final ObjectMapper mapper;
    private final FulfillmentService service;

    public OrderPlacedHandler(
        ObjectMapper mapper,
        FulfillmentService service
    ) {
        this.mapper = mapper;
        this.service = service;
    }

    public void handle(byte[] payload) throws IOException {
        OrderPlacedEvent event =
            mapper.readValue(payload, OrderPlacedEvent.class);
        if (!"OrderPlaced".equals(event.eventType())
                || event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Unsupported event");
        }
        service.schedulePacking(
            event.eventId(),
            event.orderId(),
            event.totalAmount());
    }
}
~~~

FulfillmentService là dependency nghiệp vụ của ứng dụng, không phải lớp Pact. Trong consumer Pact test, có thể mock FulfillmentService để assert lời gọi, nhưng không mock chính OrderPlacedHandler/JSON decoder đang cần kiểm tra.

Trong production, adapter Kafka có thể gọi cùng handler:

~~~java
@KafkaListener(topics = "orders.events", groupId = "fulfillment")
public void onEvent(byte[] contents) throws IOException {
    handler.handle(contents);
}
~~~

Message Pact consumer test gọi handler trực tiếp bằng bytes mẫu; **không cần Kafka thật** để chứng minh code parse đúng. Nhưng test này không chứng minh Kafka listener đã subscribe đúng topic hay commit offset đúng.

## 10. JUnit 5: consumer xử lý message Pact

Một số phiên bản Pact JVM consumer JUnit 5 hỗ trợ cấp message ví dụ cho test:

~~~java
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.messaging.Message;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import java.util.List;
import static org.mockito.Mockito.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class OrderPlacedConsumerPactTest {
    // Phương thức orderPlacedPact(...) đặt ở lớp test này.

    @Test
    @PactTestFor(pactMethod = "orderPlacedPact")
    void hieuOrderPlaced(List<Message> messages) throws Exception {
        FulfillmentService service = mock(FulfillmentService.class);
        OrderPlacedHandler handler =
            new OrderPlacedHandler(new ObjectMapper(), service);

        byte[] payload =
            messages.get(0).getContents().getValue();
        handler.handle(payload);

        verify(service).schedulePacking(
            "evt-1001", "ORD-2026-101", 125000L);
    }
}
~~~

Trong ví dụ, kiểu message và accessor lấy byte[] phải được đối chiếu với Pact JVM cụ thể; các bản thư viện có thể cấp message theo abstraction khác. Điều quan trọng là **message mẫu thực sự đi qua decoder/handler mà fulfillment sử dụng** và assertion bảo vệ hành vi, không chỉ assert danh sách message khác null.

Nếu test tự new một OrderPlacedEvent mà không deserialize JSON, thay đổi tên field trong payload có thể bị bỏ lọt. Nếu test mock chính handler, test không chứng minh consumer đọc được message. Nếu handler dùng custom Jackson configuration, hãy cung cấp đúng cấu hình đó thay vì một ObjectMapper test không tương đương production.

## 11. Pact file chứa những gì?

Một pact message thường lưu tên consumer/provider, interaction description, provider state, contents, matching rules, metadata và Pact Specification metadata. Ví dụ **lược giản để giải thích**, không phải file Pact JVM sinh nguyên vẹn:

~~~json
{
  "consumer": {"name": "fulfillment-service"},
  "provider": {"name": "order-service"},
  "interactions": [
    {
      "description": "Sự kiện OrderPlaced v1",
      "providerStates": [
        {"name": "Đơn ORD-2026-101 đã được xác nhận"}
      ],
      "contents": {
        "eventId": "evt-1001",
        "eventType": "OrderPlaced",
        "schemaVersion": 1,
        "orderId": "ORD-2026-101",
        "totalAmount": 125000
      },
      "metadata": {"contentType": "application/json"}
    }
  ],
  "metadata": {
    "pactSpecification": {"version": "3.0.0"}
  }
}
~~~

File thực có thể khác bố cục với Pact Specification V4 hoặc plugin message; ví dụ trên cũng lược bỏ matching rules. **Body ví dụ không thay thế matching rules**: field eventId có thể cho phép biến thiên, còn eventType cần giữ giá trị OrderPlaced. Không chỉnh tay JSON artifact để sửa hợp đồng; hãy sửa Pact DSL rồi sinh lại.

## 12. Publish pact file với đúng consumer version

Pact JVM có thể xuất file theo cặp:

~~~text
fulfillment-service-order-service.json
~~~

Artifact thường ở thư mục build như build/pacts hoặc target/pacts hay nơi cấu hình pact.rootDir trỏ đến. CI cần chắc chắn pact được tạo từ **bộ test commit hiện tại**, không phải file stale từ build cũ.

Minh họa lệnh dùng trong CI:

~~~bash
# Chỉ là ví dụ lệnh pipeline; không thực thi trong bài này.
pact-broker publish build/pacts \
  --consumer-app-version "$CI_COMMIT_SHA" \
  --branch "$CI_COMMIT_BRANCH" \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Credentials phải do secret manager/CI cung cấp qua cơ chế Pact Broker CLI hỗ trợ; không hardcode token vào pact JSON hoặc source code.

**Consumer version** nên là commit SHA hoặc build ID đủ cụ thể. Branch có ích để chọn pact đang phát triển, nhưng không thay thế version. Nếu fulfillment bản A và B publish pact khác nhau với cùng một version cố định như latest, Broker không có thông tin đáng tin cậy để phân biệt bản nào yêu cầu trường nào.

**Publish pact chưa chứng minh producer tương thích.** Nó chỉ cho biết một phiên bản consumer kỳ vọng contract gì.

## 13. Provider verification cho message Pact

Khi order-service nhận một pact message từ Broker, verifier thực hiện các bước:

1. Chọn các pact dành cho provider **order-service**.
2. Xác định message interaction và matching rules.
3. Thiết lập provider state trước khi tạo event.
4. Gọi **code order-service chịu trách nhiệm sinh nội dung message**.
5. Lấy payload bytes và metadata phù hợp.
6. So khớp actual contents và metadata với Pact.
7. Tổng hợp pass/fail và publish verification result theo provider version.

**Khác với HTTP Pact**, verifier không mặc định gửi GET hoặc POST tới controller để nhận response. Với asynchronous message, verifier thường gọi một **message provider method** để sinh message thật. Kafka/RabbitMQ cũng không nhất thiết cần khởi động chỉ cho bài kiểm tra hợp đồng này.

~~~text
Order domain service
     |
     v
Order event factory + serializer  <--- Pact message verifier
     |
     v
KafkaTemplate / Outbox publisher  <--- Integration test với broker thật
~~~

Điều quan trọng là message provider method **dùng chung code serialization/assembly với publisher production**. Một method chỉ trả JSON chuỗi được viết thủ công để vừa matcher có thể làm test xanh giả trong khi producer thật phát dữ liệu khác.

## 14. Ví dụ code order-service sinh message

Event DTO ở producer:

~~~java
public record OrderPlacedEvent(
    String eventId,
    String eventType,
    int schemaVersion,
    String orderId,
    String customerId,
    long totalAmount,
    String currency,
    String occurredAt
) {}
~~~

Encoder sử dụng serializer Java/Spring:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class OrderEventEncoder {
    private final ObjectMapper mapper;

    public OrderEventEncoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public byte[] encode(OrderPlacedEvent event)
        throws JsonProcessingException {
        return mapper.writeValueAsBytes(event);
    }
}
~~~

Ví dụ fixture sinh một event:

~~~java
OrderPlacedEvent event = new OrderPlacedEvent(
    "evt-1001",
    "OrderPlaced",
    1,
    "ORD-2026-101",
    "CUS-42",
    125000L,
    "VND",
    "2026-12-12T10:15:30Z"
);

byte[] messageBody = encoder.encode(event);
~~~

Trong ứng dụng thật, producer có thể tạo eventId, thời gian và nội dung theo dữ liệu database hoặc domain event. Pact nên dùng matcher type/format cho những giá trị động. Nếu hệ thống dùng Avro hoặc Protobuf thay vì JSON, cần dùng serializer và Pact plugin/toolchain phù hợp; không thay bằng JSON giả để vượt qua verification.

## 15. Pact JVM JUnit 5 provider verification

Trong các phiên bản Pact JVM hỗ trợ message verification, một lớp provider test thường cần:

- **@Provider** với tên order-service.
- **@PactBroker** hoặc pact loader local.
- **@State** để dựng dữ liệu đầu vào producer.
- **@PactVerifyProvider** có description trùng với message interaction.
- **MessageTestTarget** cho message contract thay vì HttpTestTarget.
- **@TestTemplate** và PactVerificationInvocationContextProvider để gọi verifier.

Ví dụ minh họa:

~~~java
import au.com.dius.pact.provider.junit5.MessageTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.PactVerifyProvider;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("contract-test")
@Provider("order-service")
@PactBroker(url = "https://pact-broker.example.test")
class OrderMessageProviderPactTest {

    @Autowired
    OrderTestFixture fixture;

    @Autowired
    OrderEventEncoder encoder;

    @BeforeEach
    void setup(PactVerificationContext context) {
        context.setTarget(new MessageTestTarget());
    }

    @State("Đơn ORD-2026-101 đã được xác nhận")
    void confirmedOrderExists() {
        fixture.prepareConfirmedOrder(
            "ORD-2026-101", "CUS-42", 125000L);
    }

    @PactVerifyProvider("Sự kiện OrderPlaced v1")
    byte[] produceOrderPlaced() throws Exception {
        OrderPlacedEvent event =
            fixture.orderPlacedEventFor("ORD-2026-101");
        return encoder.encode(event);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Ví dụ mô tả **luồng kỹ thuật**, không phải một project đã biên dịch. OrderTestFixture là helper do ứng dụng xây dựng. Import/package của annotation, loader, MessageTestTarget và kiểu return message (String, byte[], message-with-metadata...) phụ thuộc phiên bản Pact JVM và Pact Specification. Khi đưa vào dự án phải đối chiếu đúng API thư viện được chọn.

### Giải thích vòng đời test

1. JUnit khởi tạo Spring Boot application test context.
2. Pact tải message pact cần verify từ Broker.
3. Verifier nhận diện provider state đã khai báo.
4. Handler @State tạo order và dữ liệu liên quan trong test database.
5. Method @PactVerifyProvider tạo OrderPlacedEvent bằng code order-service.
6. Encoder của ứng dụng serialize thành bytes.
7. Pact so khớp payload với expected contents/matching rules.
8. Verifier tạo result và có thể publish lên Broker nếu được cấu hình.

**Nếu pact có metadata**, ví dụ contentType và eventType, code provider cần trả **cả message contents và metadata** theo API mà phiên bản Pact JVM hỗ trợ. Ví dụ trên chỉ mô tả raw payload; đừng coi nó là bằng chứng metadata đã được so khớp nếu adapter thực tế chưa cung cấp metadata.

## 16. Metadata có thể cần một message-with-metadata adapter

Khi producer thực gửi:

~~~text
contents = JSON OrderPlaced
metadata:
  contentType = application/json
  eventType = OrderPlaced
~~~

ứng dụng có thể biểu diễn:

~~~java
public record OutgoingMessage(
    byte[] body,
    java.util.Map<String, Object> metadata
) {}
~~~

Mã tạo actual message:

~~~java
OutgoingMessage outgoing = new OutgoingMessage(
    encoder.encode(event),
    Map.of(
        "contentType", "application/json",
        "eventType", "OrderPlaced")
);
~~~

Provider verification cần **chuyển outgoing thành kiểu result mà Pact JVM phiên bản này chấp nhận**, có thể là một abstraction gồm bytes và metadata. Không mặc định method trả raw bytes đã kiểm tra Kafka headers. Mặt khác, cũng không nên đưa các transport headers không có ý nghĩa với consumer vào pact chỉ vì chúng luôn xuất hiện trên môi trường test.

Nếu fulfillment dùng metadata eventType để chọn handler, test phải đảm bảo **cả provider logic tạo metadata và consumer logic đọc metadata** được kiểm tra ở tầng phù hợp.

## 17. Provider state và cô lập dữ liệu

Một state như:

~~~text
Đơn ORD-2026-101 đã được xác nhận
~~~

đòi hỏi order-service test setup:

- Order được tạo trong database test.
- Trạng thái nghiệp vụ là CONFIRMED.
- Customer, total amount và currency phù hợp với sự kiện dự định sinh.
- Fixture có thể tạo lại độc lập cho từng interaction.
- Không thao tác dữ liệu production, không dựa vào thứ tự chạy.

Trong hệ thống dùng transactional outbox:

~~~text
Order transaction
    -> ghi order
    -> ghi outbox row/event
    -> outbox publisher gửi Kafka
~~~

Pact verifier nên gọi code sinh event hoặc serialization **thực sự liên quan tới đường sản xuất**. Tuy nhiên, việc outbox row được commit, publisher chạy, gửi vào đúng topic, xử lý retry và consumer ACK cần test tích hợp riêng. **Pact message verification kiểm tra hợp đồng dữ liệu, không mặc định kiểm tra toàn bộ pipeline event.**

Nếu @State setup và logic đọc dữ liệu chạy trên các transaction khác nhau, record chưa commit có thể không được nhìn thấy. Trong Spring/JPA, saveAndFlush không đồng nghĩa transaction đã commit. Cần chiến lược fixture/transaction đúng cho môi trường test thực tế.

## 18. Chọn pact từ Broker theo các consumer versions liên quan

Giả sử Broker có:

~~~text
fulfillment-service v1.4 -> order-service: OrderPlaced v1
fulfillment-service v1.5 -> order-service: OrderPlaced v1 thêm currency
notification-service v3.2 -> order-service: cần customerId
analytics-service v2.7 -> order-service: cần occurredAt
~~~

Provider order-service có thể ảnh hưởng nhiều subscriber cùng lúc. **Chỉ verify pact mới nhất của fulfillment** có thể bỏ sót hợp đồng của notification và analytics, hoặc những fulfillment versions vẫn còn chạy production.

Khi tải pact từ Broker cần:

1. Provider name đúng.
2. Quyền truy cập Broker và credentials hợp lệ.
3. Consumer version selectors phù hợp branch/environment/version đang sử dụng.
4. Phạm vi test rõ: ít nhất một interaction được verify khi có pact liên quan.
5. Pact Specification và message plugin được cả consumer/provider toolchain hỗ trợ.
6. Không thay version của pact đã publish bằng một file không còn tương ứng commit gốc.

Pact Broker có các cơ chế lựa chọn theo branches, environments và tính năng pending/WIP pacts tùy cấu hình và phiên bản. **Pending pact không có nghĩa provider đã tương thích**: đó là chính sách quản lý việc chặn build và quá trình rollout hợp đồng mới, không phải kết quả PASS.

## 19. Công bố verification result gắn đúng provider version

Sau khi order-service verification chạy, pipeline cần publish result với version **chính xác của code producer đã test**. Trong Pact JVM có những cấu hình thường gặp:

~~~properties
# Minh họa: thay placeholder bằng giá trị do CI cung cấp.
pact.verifier.publishResults=true
pact.provider.version=ORDER_SERVICE_COMMIT_SHA
pact.provider.branch=main
~~~

Tên property/khả năng branch có thể khác theo phiên bản Pact JVM. Điều quan trọng là provider version phải là commit SHA hoặc build ID có thể truy vết, **không luôn bằng latest**.

| Định danh | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Consumer version | fulfillment-commit-a12 | Phiên bản sinh pact. |
| Provider version | order-commit-b73 | Phiên bản chạy verifier. |
| Event ID | evt-1001 | Định danh bản tin nghiệp vụ, không phải phiên bản ứng dụng. |
| Schema version trong payload | 1 | Phiên bản cấu trúc event, khác version của app. |

### Hai kiểu lỗi khác nhau

**Verification fail:** nội dung hoặc metadata provider tạo không khớp pact; cũng có thể do state setup, serializer hay mismatch API. **Publish result fail:** verifier có thể xanh local nhưng Broker không nhận kết quả do URL, credentials, network hoặc thiếu version. Trường hợp thứ hai **không có bằng chứng tương thích trên Broker**; không được tự suy PASS từ log build.

Một lần verify PASS cho order-service version B không tự bảo đảm version C vẫn tương thích, và một kết quả cho fulfillment pact A không tự chứng minh fulfillment pact D mới cũng pass.

## 20. can-i-deploy và thông tin môi trường

Sau khi có pact và verification results, pipeline dùng **can-i-deploy** để kiểm tra phiên bản dự định triển khai cùng những phiên bản liên quan trong môi trường đích.

Ví dụ lệnh CI:

~~~bash
# Minh họa, không thực thi trong bài học.
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$ORDER_SERVICE_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Pact Broker cần dữ liệu về deployment/release khi workflow dùng môi trường. Sau khi deploy thành công, CI nên ghi nhận version đã triển khai theo cơ chế Broker hỗ trợ. Nếu dữ liệu môi trường cũ hoặc thiếu, kết quả kiểm tra có thể không phản ánh chính xác phiên bản đang chạy.

**Không dùng kết quả từ environment khác hoặc provider version khác để cấp phép triển khai.** Sự tương thích là quan hệ giữa các version cụ thể và chính sách môi trường, không phải một nhãn toàn cục gắn vào dịch vụ.

## 21. Thay đổi schema message và migration

Giả sử order-service muốn thay:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "orderId": "ORD-2026-101",
  "totalAmount": {
    "minorUnits": 125000,
    "currency": "VND"
  }
}
~~~

Ở v1, fulfillment đọc totalAmount integer. Ở v2, totalAmount là object. Đó là thay đổi cấu trúc, không tự tương thích chỉ vì JSON vẫn hợp lệ. Nếu bỏ customerId, notification-service đang dùng field này cũng có thể hỏng.

Quy trình migration có thể là:

1. Xem consumer versions đang triển khai và các pact của chúng.
2. Giữ hỗ trợ event v1 khi còn consumer cũ, hoặc phát song song v1/v2 theo chiến lược thỏa thuận.
3. Consumer mới hỗ trợ schema v2 và publish pact tương ứng.
4. Provider verify các pact cần thiết cho các version có thể cùng tồn tại.
5. Chỉ loại bỏ v1 khi consumer liên quan đã nâng cấp và can-i-deploy đủ bằng chứng.

**schemaVersion trong event khác app version trên Pact Broker.** Event version mô tả cấu trúc payload; app version nhận diện build/commit của order-service hoặc fulfillment-service. Broker không lấy schemaVersion=2 làm thay thế cho provider version.

## 22. Ma trận phát hiện breaking change

| Thay đổi producer | Kết quả đối với consumer đang dùng v1 | Nguyên nhân |
| --- | --- | --- |
| eventId khác từng lần | Thường tương thích | Matcher string/pattern cho phép ID động. |
| totalAmount 125000 đổi thành 180000 | Thường tương thích khi chỉ match type | Giá trị động được phép thay đổi. |
| totalAmount integer thành chuỗi "125000" | Phá vỡ khi pact yêu cầu integer | JSON type thay đổi. |
| eventType OrderPlaced thành PaymentCaptured | Phá vỡ | Consumer phân nhánh theo eventType. |
| schemaVersion 1 thành 2 | Phá vỡ nếu consumer chỉ hỗ trợ v1 | Parser/DTO có thể không phù hợp. |
| Bỏ orderId | Phá vỡ khi field bắt buộc | Consumer mất định danh đơn hàng. |
| Thêm optional salesChannel | Có thể tương thích | Phụ thuộc decoder/matcher. |
| Bỏ metadata contentType | Phá vỡ nếu consumer phụ thuộc metadata này | Decoder không đủ thông tin. |
| Đúng JSON nhưng sai topic Kafka | Pact payload test có thể không phát hiện | Phải kiểm tra transport. |
| Event đến trùng hai lần | Pact message test không tự phát hiện | Cần kiểm thử idempotency. |

Các đánh giá trên phải dựa vào matching rules và behavior consumer thật. Không mặc định **thêm field luôn tương thích** nếu consumer Jackson bật FAIL_ON_UNKNOWN_PROPERTIES hoặc parser có kiểm tra shape chặt.

## 23. Những gì Pact message contract không kiểm tra mặc định

Pact bảo vệ **message contents/metadata và tính tương thích phiên bản** khi test được viết đúng. Nó không tự chứng minh:

- Producer publish đúng Kafka topic, RabbitMQ exchange/queue.
- Routing key/partition key đúng.
- Broker đang có kết nối và quyền SASL/TLS/ACL phù hợp.
- Consumer nhận message đúng thứ tự.
- Offset commit, ACK/NACK và replay đúng.
- Retry, backoff, dead-letter queue hoạt động.
- At-most-once/at-least-once/exactly-once semantics được đảm bảo.
- Consumer xử lý message trùng một cách idempotent.
- Transactional outbox thực sự được publish ra broker.
- Latency hoặc throughput đáp ứng mục tiêu vận hành.

Một bài test tích hợp bổ sung có thể dùng:

~~~text
order-service thật
    -> Kafka Testcontainers
    -> đọc record từ topic thực
    -> assert topic/key/headers/contents
    -> đưa record đến consumer adapter nếu cần
~~~

**Pact Broker không thay thế Kafka**, và Pact verification không thay thế integration/resilience test. Phân tách các lớp bằng chứng giúp test vừa nhanh vừa không hứa quá mức.

## 24. Spring Cloud Contract, WireMock và schema registry

| Chủ đề | Pact message contract | Spring Cloud Contract messaging | Schema registry |
| --- | --- | --- | --- |
| Nguồn hợp đồng | Consumer mô tả message interaction. | DSL thường ở producer hoặc kho chung. | Schema có version theo subject. |
| Consumer test | Xử lý payload mẫu từ Pact. | Stub/trigger/test theo toolchain SCC. | Decode/validate theo schema nếu tích hợp. |
| Provider test | Producer sinh message thực, verifier so khớp pact. | Generated tests kiểm tra publisher theo DSL. | Kiểm tra serialization/schema compatibility. |
| Artifact | Pact + matchers + metadata. | Contract, generated tests/stubs. | Versioned schema. |
| Version compatibility | Pact Broker và verification results. | Artifact version + CI. | Registry compatibility rules + CI. |

Schema registry có thể bổ trợ Pact; nó không chứng minh một consumer cụ thể xử lý đúng nghiệp vụ khi enum mới xuất hiện hoặc metadata đổi. Spring Cloud Contract cũng có cơ chế messaging contract nhưng không tự sinh Pact artifact hay verification result trên Pact Broker.

**WireMock chủ yếu mô phỏng HTTP**, không mặc định là Kafka broker và không phải một cách tạo message Pact nếu chỉ viết mapping HTTP thông thường.

## 25. CI/CD cho cùng vòng đời Broker

~~~mermaid
flowchart TD
    A["Commit fulfillment"] --> B["Message consumer Pact tests"]
    B --> C{"Test xanh và pact mới hợp lệ?"}
    C -->|Không| X["Dừng publish"]
    C -->|Có| D["Publish pact + consumer version"]
    D --> E["Pact Broker"]
    F["Commit order-service"] --> G["Provider CI tải pact liên quan"]
    E --> G
    G --> H["@State chuẩn bị dữ liệu"]
    H --> I["Code producer sinh message thật"]
    I --> J["Pact verifier so khớp"]
    J --> K["Publish result + provider version"]
    K --> L["can-i-deploy"]
    L --> M{"Đủ bằng chứng cho environment?"}
    M -->|Có| N["Triển khai và ghi nhận deployment"]
    M -->|Không| O["Điều tra mismatch hoặc thiếu verification"]
~~~

**Consumer CI:** chạy message tests, xác nhận pact file thuộc build hiện tại, publish theo commit/branch, dùng secret cho Broker và không bỏ qua lỗi khi test không chạy.

**Provider CI:** chọn đủ pact liên quan, dựng state, sinh message từ serializer thật, verify contents/metadata, publish results theo order-service commit và đánh giá can-i-deploy.

**Không coi 0 interaction đã verify là thành công về tính tương thích.** Một selector sai có thể khiến pipeline không tải được pact nào. Cần báo rõ số hợp đồng/interaction đã thực thi và dữ liệu Broker sau publish.

## 26. Chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Consumer test xanh nhưng không có pact file | Sai test task/output, file ở folder khác | Kiểm tra kết quả JUnit và Pact JVM output. |
| Pact publish 401/403 | Token, URL, quyền Broker sai | Cấp secret đúng, không hardcode credentials. |
| Provider không thấy pact | Sai provider name hoặc selector | Đối chiếu pacticipant/consumer versions. |
| Message verifier không gọi method | Description khác @PactVerifyProvider hoặc target sai | Kiểm tra mapping interaction. |
| Không tìm thấy @State | State name khác giữa pact và test | Đồng bộ tên, dựng fixture đúng. |
| JSON totalAmount sai kiểu | Serializer đổi integer thành string | Sửa code hoặc thống nhất migration. |
| Metadata mismatch | Method chỉ trả bytes, không cung cấp metadata | Kiểm tra adapter metadata của phiên bản Pact JVM. |
| Producer verification xanh nhưng Kafka không gửi event | Routing/topic/publisher lỗi | Thêm integration test với broker. |
| Pact mới không được verifier hiểu | Pact Specification/plugin không tương thích | Đồng bộ tooling. |
| Broker thiếu verification result | Chưa bật publish, thiếu version hoặc mạng lỗi | Kiểm tra cấu hình và kết quả Broker. |
| can-i-deploy từ chối | Chưa đủ verification hoặc deployment data cũ | Kiểm tra version và environment. |
| Test flake | Fixture dùng chung, ID/timestamp bị equality quá chặt | Cô lập dữ liệu, matcher phù hợp. |

Khi debug hãy đọc **pact artifact thực**, matching rules, interaction description, provider state, actual payload/metadata, các version và kết quả publish; chỉ nhìn màu xanh của một build là chưa đủ.

## 27. Bài tập thực hành

Hệ thống có:

~~~text
fulfillment-service F1: nhận OrderPlaced v1
notification-service N1: nhận OrderPlaced v1
order-service O1: phát OrderPlaced v1
~~~

Producer muốn phát O2:

~~~json
{
  "eventId": "evt-2002",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "orderId": "ORD-2026-101",
  "totalAmount": {
    "minorUnits": 125000,
    "currency": "VND"
  }
}
~~~

**Bài tập A:** Hãy xác định những điều F1/N1 có thể bị ảnh hưởng: totalAmount từ integer thành object và customerId bị bỏ. Trình bày vì sao Pact của mỗi consumer phát hiện các lỗi khác nhau.

**Bài tập B:** Điền thứ tự: consumer test → pact file → publish theo consumer version → producer fetch pact → producer message verification → publish result theo provider version → can-i-deploy O2 trước khi triển khai.

**Bài tập C:** Một producer verification trả PASS nhưng chưa có kết quả trên Broker. Hãy kiểm tra publishResults, provider version/branch, credentials, URL, network và selectors. Không coi local PASS là bằng chứng Broker đã nhận.

**Bài tập D:** Nếu O2 không còn hỗ trợ v1, đề xuất lộ trình chuyển tiếp hỗ trợ cả hai event versions hoặc nâng cấp các consumer trước khi loại bỏ v1; liên hệ pact versions và deployment environment.

### Đúng hay sai?

1. Pact Broker nhận event nghiệp vụ OrderPlaced như Kafka.
2. Consumer Pact test có thể xử lý message mẫu mà không cần Kafka thật.
3. Producer verifier có thể gọi event factory/serializer để tạo actual message.
4. Provider verification PASS chứng minh retry và partition của Kafka đúng.
5. Kết quả PASS của provider O1 tự áp dụng cho O2.
6. Nếu consumer phụ thuộc metadata, chỉ assert JSON body là đủ.

**Đáp án:** (1) sai; Pact Broker quản lý hợp đồng. (2) đúng với message contract test thuần túy. (3) đúng. (4) sai, cần integration/resilience test. (5) sai. (6) sai.

## 28. Checklist triển khai thực tế

- [ ] Consumer/provider được xác định đúng theo chiều nhận/phát message.
- [ ] Pact Broker được phân biệt với Kafka/RabbitMQ transport.
- [ ] Consumer test dùng payload mẫu đi qua decoder và handler thật.
- [ ] Contract mô tả contents, metadata và matchers consumer thực sự cần.
- [ ] eventType và schemaVersion không dùng matcher quá lỏng nếu consumer phụ thuộc.
- [ ] Không khóa eventId/timestamp động vào giá trị ví dụ vô cớ.
- [ ] Pact artifact đến từ lần test hiện tại, không chứa secret hay dữ liệu cá nhân thật.
- [ ] Pact được publish với consumer version và branch có thể truy vết.
- [ ] Provider CI chọn pact của các consumer versions liên quan.
- [ ] Provider state được chuẩn bị độc lập, có fixture ổn định.
- [ ] Producer verification sinh message qua code serializer production thật.
- [ ] Method provider message source được gắn đúng interaction description.
- [ ] Metadata được cung cấp và kiểm tra nếu contract yêu cầu.
- [ ] Pact Specification/plugin/JVM versions được hai phía hỗ trợ.
- [ ] Publish verification result gắn chính xác provider version/branch.
- [ ] Không coi kết quả cũ tự áp dụng cho version mới.
- [ ] can-i-deploy sử dụng đúng environment và dữ liệu deployments/releases.
- [ ] Có integration test riêng cho Kafka/RabbitMQ routing, key, retries, offset, idempotency.
- [ ] Pipeline phát hiện tình trạng không tải được pact hoặc không có interaction nào được verify.

## 29. Kết luận

Vòng đời message Pact trong Pact Broker nối hai bằng chứng:

~~~text
Fulfillment consumer test
    -> Pact message file (contents + metadata + matchers)
    -> Publish theo fulfillment version
    -> Pact Broker
    -> Order-service provider verification
    -> Sinh message bằng code producer thật
    -> So khớp và publish result theo order-service version
    -> can-i-deploy theo môi trường đích
    -> Triển khai, ghi nhận deployment
~~~

Ba ranh giới cần nhớ: **Pact Broker không vận chuyển event nghiệp vụ**; **message contract verification không tự kiểm tra Kafka routing/delivery**; và **tính tương thích luôn gắn với những phiên bản pact và provider được xác minh thực sự**.

Khi consumer publish đúng contract, producer verify payload/metadata từ code sản xuất và CI/CD dùng dữ liệu Broker trước khi triển khai, đội kỹ thuật có thể phát hiện sớm thay đổi event phá vỡ tích hợp mà vẫn giữ các kiểm thử Kafka/RabbitMQ ở tầng hạ tầng phù hợp.
