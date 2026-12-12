# Tích hợp Spring Cloud Stream và cơ chế binder kiểm thử

## 1. Bối cảnh: kiểm tra message flow mà không cần broker thật

Một ứng dụng Spring có thể gửi và nhận thông điệp qua Kafka, RabbitMQ hoặc một messaging platform khác. Khi viết contract tests, nhóm phát triển cần xác minh hai điều:

- Ứng dụng tạo đúng message mà consumer mong đợi.
- Ứng dụng nhận message và thực hiện đúng behavior được công bố.

Nếu mỗi lần chạy test đều cần khởi động broker thật, việc phát triển cục bộ và chạy CI sẽ tốn thời gian, dễ phụ thuộc network, credentials và trạng thái hạ tầng. Spring Cloud Stream cung cấp abstraction **Binder** để ứng dụng làm việc với destination mà không gắn chặt code nghiệp vụ vào một broker cụ thể. Dự án cũng cung cấp **Test Binder** để kiểm tra message flow trong bộ nhớ.

Ví dụ inventory-service nhận lệnh giữ hàng và phát event:

~~~text
order-service
    |
    | InventoryReservationRequested
    v
inventory-commands
    |
    v
inventory-service
    |
    | InventoryReserved
    v
inventory-events
    |
    v
fulfillment-service
~~~

Trong test, Test Binder có thể cung cấp các binding và destination in-memory để gửi message vào consumer hoặc thu message từ producer. Điều này cho phép kiểm tra serialization, function wiring và một phần behavior ứng dụng mà không cần Kafka/RabbitMQ đang chạy.

Bài này thuộc chương **Thông điệp với Spring** của module ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING. Module thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract (SCC), từ consumer interactions đến provider verification, sinh stub và CI/CD. Trọng tâm bài là tích hợp Spring Cloud Stream với Test Binder, đồng thời phân biệt binder kiểm thử với cơ chế message verification của SCC.

Sau bài học, bạn có thể:

1. Giải thích vai trò của Binder trong Spring Cloud Stream.
2. Cấu hình Test Binder cho test context.
3. Dùng InputDestination để gửi message vào binding và OutputDestination để thu message đầu ra.
4. Kiểm tra producer dùng StreamBridge hoặc function-based bindings.
5. Phân biệt binding name, destination và consumer group.
6. Kết nối Test Binder với chiến lược provider contract verification.
7. Nhận biết những behavior cần test bổ sung với broker thật.

## 2. Spring Cloud Stream và Binder là gì?

Spring Cloud Stream là framework xây dựng ứng dụng hướng message trên Spring. Nó cung cấp mô hình lập trình cho producer và consumer, cấu hình binding, chuyển đổi message và kết nối tới middleware thông qua binder implementations.

Một **binder** là adapter kết nối các binding của ứng dụng với hệ thống messaging. Ví dụ:

| Binder | Hệ thống thường kết nối |
|---|---|
| Kafka binder | Apache Kafka |
| Rabbit binder | RabbitMQ |
| Test binder | Message channels in-memory dành cho kiểm thử |

Ứng dụng thường làm việc với tên binding và destination logic. Binder chịu trách nhiệm ánh xạ chúng tới transport cụ thể.

### Tách code nghiệp vụ khỏi broker

~~~java
@Component
public class InventoryEventPublisher {

    private final StreamBridge streamBridge;

    public InventoryEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(InventoryReserved event) {
        streamBridge.send("inventoryEvents-out-0", event);
    }
}
~~~

Code nghiệp vụ gọi publish. Tên binding inventoryEvents-out-0 được cấu hình để ánh xạ tới destination inventory-events. Khi chạy production, Kafka/Rabbit binder xử lý việc gửi; trong test, Test Binder có thể cung cấp binding tương ứng.

Không nên tạo KafkaTemplate trực tiếp trong mọi service chỉ để gửi event nếu mục tiêu kiến trúc là dùng abstraction Spring Cloud Stream. Ngược lại, nếu ứng dụng chủ ý dùng Kafka client trực tiếp thì Test Binder không tự thay thế Kafka client đó.

## 3. Ba khái niệm cần phân biệt: binding, destination và group

Đây là nguồn lỗi cấu hình thường gặp.

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Binding name | inventoryEvents-out-0 | Tên binding trong mô hình ứng dụng Spring Cloud Stream |
| Destination | inventory-events | Topic/queue/destination logic mà binder ánh xạ tới |
| Consumer group | inventory-service | Nhóm consumer cùng chia sẻ việc nhận message theo semantics của broker/binder |

Với function-based model, Spring Cloud Stream thường tạo tên binding theo convention:

- reserveInventory-in-0: input binding đầu tiên của function reserveInventory.
- reserveInventory-out-0: output binding đầu tiên của function reserveInventory.

Tên binding là định danh trong ứng dụng; destination là tên logical resource trên middleware. Không tự đổi sentTo('inventory-events') thành sentTo('inventoryEvents-out-0') hoặc ngược lại nếu chưa xác định SCC verifier đang quan sát tên nào.

### Ví dụ cấu hình

~~~yaml
spring:
  cloud:
    function:
      definition: reserveInventory
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands
          group: inventory-service
        inventoryEvents-out-0:
          destination: inventory-events
          content-type: application/json
~~~

Ở đây:

- reserveInventory-in-0 là binding name.
- inventory-commands là destination input.
- inventory-service là consumer group.
- inventoryEvents-out-0 là output binding name được dùng bởi publisher.
- inventory-events là destination output.

Một số cấu hình có thể dùng function Supplier/Function để tạo output binding thay vì StreamBridge. Chọn cách phù hợp với cấu trúc ứng dụng, không tạo binding name tùy ý rồi quên khai báo mapping.

## 4. Test Binder làm gì?

**Spring Cloud Stream Test Binder** là binder implementation dành cho kiểm thử, cho phép ứng dụng gửi/nhận message qua các channel in-memory. Nó giúp kiểm tra wiring và behavior ở ranh giới message mà không cần khởi chạy broker bên ngoài.

Trong test, các abstraction quan trọng gồm:

- InputDestination: gửi message vào input binding của ứng dụng.
- OutputDestination: nhận message từ output binding của ứng dụng.
- @EnableTestBinder: bật Test Binder trong Spring test context theo cách dùng của phiên bản tương ứng.

Luồng consumer test:

~~~text
Test code
  -> InputDestination.send(...)
  -> input binding
  -> function/consumer của ứng dụng
  -> service/repository
  -> assert state hoặc output message
~~~

Luồng producer test:

~~~text
Test code
  -> gọi application service/publisher
  -> StreamBridge hoặc output binding
  -> Test Binder
  -> OutputDestination.receive(...)
  -> assert payload và headers
~~~

Test Binder không phải Kafka giả lập đầy đủ và không thay thế một broker thật trong mọi loại integration test. Nó cung cấp môi trường message in-memory hữu ích cho test logic và binding.

## 5. Thêm dependency Test Binder

Với Maven, dependency test thường có dạng:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-stream-test-binder</artifactId>
    <scope>test</scope>
</dependency>
~~~

Với Gradle:

~~~groovy
dependencies {
    testImplementation("org.springframework.cloud:spring-cloud-stream-test-binder")
}
~~~

Nên quản lý version bằng Spring Cloud release train/BOM tương thích với Spring Boot và Spring Cloud Stream của dự án. Không tự chọn một version Test Binder mới nhất độc lập với các dependency Spring Cloud còn lại.

### Dependency không được đưa vào production runtime ngoài ý muốn

Test Binder là hạ tầng kiểm thử. Đặt dependency trong test scope (test hoặc testImplementation) để tránh đóng gói binder kiểm thử vào ứng dụng production.

Nếu build có nhiều modules, chỉ module cần kiểm tra message flow mới cần dependency này. Không thêm test binder vào mọi module theo thói quen.

## 6. Bật Test Binder trong test context

Một test class có thể dùng:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.stream.binder.test.EnableTestBinder;

@SpringBootTest
@EnableTestBinder
class InventoryMessagingTest {
}
~~~

EnableTestBinder kích hoạt cấu hình Test Binder cho context kiểm thử theo API của Spring Cloud Stream version đang dùng. Khi được cấu hình đúng, test có thể inject InputDestination và OutputDestination.

Một số release train có thể tự cấu hình test binder dựa trên dependency hoặc có khác biệt trong cách bật test infrastructure. Hãy đối chiếu tài liệu đúng version đang khóa trong build. Không copy annotation/import từ một dự án dùng Spring Cloud Stream khác version mà chưa xác nhận.

Không bật Test Binder trong application main class. Nó là lựa chọn của test environment, không phải binder production.

## 7. Kiểm tra producer bằng OutputDestination

Giả sử provider có event model:

~~~java
public record InventoryReserved(
    String reservationId,
    String sku,
    int quantity
) {}
~~~

Publisher:

~~~java
@Component
public class InventoryEventPublisher {

    private final StreamBridge streamBridge;

    public InventoryEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(InventoryReserved event) {
        boolean sent = streamBridge.send("inventoryEvents-out-0", event);
        if (!sent) {
            throw new IllegalStateException("Could not publish inventory event");
        }
    }
}
~~~

Test:

~~~java
@SpringBootTest
@EnableTestBinder
class InventoryEventPublisherTest {

    @Autowired
    InventoryEventPublisher publisher;

    @Autowired
    OutputDestination output;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void publishesInventoryReserved() throws Exception {
        publisher.publish(new InventoryReserved("R-42", "SKU-42", 2));

        Message<byte[]> message =
            output.receive(1000, "inventoryEvents-out-0");

        assertThat(message).isNotNull();

        JsonNode payload = objectMapper.readTree(message.getPayload());
        assertThat(payload.get("reservationId").asText()).isEqualTo("R-42");
        assertThat(payload.get("sku").asText()).isEqualTo("SKU-42");
        assertThat(payload.get("quantity").asInt()).isEqualTo(2);
    }
}
~~~

Đây là ví dụ minh họa. Dự án cần imports, cấu hình binding, Jackson converter và phiên bản Spring Cloud Stream tương ứng. Payload nhận được có thể là byte[] khi message được serialize; kiểu thực tế phụ thuộc converter và test setup.

### Vì sao cần kiểm tra qua OutputDestination?

Unit test chỉ mock StreamBridge có thể chứng minh publisher gọi đúng method với object mong muốn, nhưng không kiểm tra được toàn bộ đường đi qua binding, message conversion và output channel. Test Binder giúp kiểm tra thêm lớp tích hợp này.

Tuy vậy, test vẫn chưa chứng minh Kafka broker thật nhận message hoặc consumer group production đọc được nó.

## 8. Kiểm tra consumer bằng InputDestination

Giả sử ứng dụng có function consumer:

~~~java
@Configuration
class InventoryFunctions {

    @Bean
    Consumer<InventoryReservationRequested> reserveInventory(
            InventoryApplicationService service
    ) {
        return request -> service.reserve(
            request.sku(),
            request.quantity()
        );
    }
}
~~~

Binding:

~~~yaml
spring:
  cloud:
    function:
      definition: reserveInventory
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands
          content-type: application/json
~~~

Test:

~~~java
@SpringBootTest
@EnableTestBinder
class InventoryCommandConsumerTest {

    @Autowired
    InputDestination input;

    @Autowired
    InventoryRepository repository;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void reservesInventoryFromCommand() throws Exception {
        InventoryReservationRequested command =
            new InventoryReservationRequested("SKU-42", 2);

        byte[] payload = objectMapper.writeValueAsBytes(command);
        input.send(
            new GenericMessage<>(payload),
            "reserveInventory-in-0"
        );

        Inventory item = repository.findBySku("SKU-42").orElseThrow();
        assertThat(item.availableQuantity()).isEqualTo(3);
    }
}
~~~

Test gửi message vào binding input. Test Binder định tuyến message tới function consumer, rồi test xác minh kết quả qua repository/service state.

Đây là khung minh họa; repository cần fixture ban đầu, transaction/test cleanup và imports thích hợp. Nếu consumer chạy bất đồng bộ, assertion phải đợi kết quả theo cơ chế đồng bộ hóa có giới hạn, không dựa vào một khoảng sleep tùy tiện.

## 9. Dùng Test Binder với function-based programming model

Spring Cloud Stream hỗ trợ các bean Supplier, Function và Consumer. Tên binding được tạo theo function name và hướng vào/ra.

Ví dụ:

~~~java
@Bean
Function<InventoryReservationRequested, InventoryReserved> reserveInventory() {
    return request -> new InventoryReserved(
        "R-42",
        request.sku(),
        request.quantity()
    );
}
~~~

Binding names theo convention:

~~~text
reserveInventory-in-0
reserveInventory-out-0
~~~

Test có thể:

1. Gửi request qua InputDestination với binding reserveInventory-in-0.
2. Nhận kết quả qua OutputDestination với binding reserveInventory-out-0.
3. Kiểm tra payload sau conversion.

Ví dụ cấu hình:

~~~yaml
spring:
  cloud:
    function:
      definition: reserveInventory
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands
        reserveInventory-out-0:
          destination: inventory-events
~~~

Khi test, ưu tiên binding name do function model tạo ra. Destination là tên logical resource, không nhất thiết là tham số mà InputDestination/OutputDestination cần nhận trong mọi cấu hình. Kiểm tra API test binder của version cụ thể nếu đang dùng explicit binding aliases hoặc dynamic destinations.

## 10. Dùng StreamBridge cho output binding

StreamBridge hữu ích khi ứng dụng gửi message từ một service method thông thường thay vì chỉ trả output từ Supplier/Function.

Ví dụ:

~~~java
public void publish(String sku, int quantity) {
    InventoryReserved event =
        new InventoryReserved("R-42", sku, quantity);

    streamBridge.send("inventoryEvents-out-0", event);
}
~~~

Khi binding được khai báo:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        inventoryEvents-out-0:
          destination: inventory-events
          content-type: application/json
~~~

Test Binder có thể cung cấp output channel cho binding này. Consumer test nhận message bằng OutputDestination theo binding name inventoryEvents-out-0.

Nếu dùng dynamic destination chưa khai báo trước, cách đặt tên, binding creation và cách lấy message cần được xác minh theo StreamBridge/Test Binder version. Với contract test, khai báo binding rõ thường giúp test dễ đọc và ổn định hơn.

## 11. Headers và content type trong Test Binder

Message không chỉ có payload; headers ảnh hưởng routing, conversion và consumer behavior.

Ví dụ gửi message có header:

~~~java
Message<InventoryReserved> message =
    MessageBuilder.withPayload(
        new InventoryReserved("R-42", "SKU-42", 2)
    )
    .setHeader("event-version", "1")
    .setHeader("correlationId", "corr-1009")
    .build();

streamBridge.send("inventoryEvents-out-0", message);
~~~

Trong test, kiểm tra cả payload lẫn các header consumer thực sự sử dụng:

~~~java
Message<byte[]> received =
    output.receive(1000, "inventoryEvents-out-0");

assertThat(received).isNotNull();
assertThat(received.getHeaders().get("event-version")).isEqualTo("1");
~~~

Tên header, kiểu dữ liệu và việc giữ lại header sau serialization phụ thuộc binder/converter. Không assert các header nội bộ do broker sinh như offset, partition hoặc delivery tag nếu chúng không phải contract công khai.

### Content type

Nếu payload là JSON, cấu hình content type phù hợp giúp converter serialize/deserialize nhất quán. Đừng chỉ assert một Java object trước khi gửi; hãy kiểm tra bytes/JSON nhận được để phát hiện sai kiểu hoặc sai field.

## 12. Cô lập dữ liệu và message giữa các test

Test Binder chạy trong Spring test context và message channel in-memory. Điều đó không có nghĩa mọi test luôn có queue trống hoặc state database tự reset.

Các nguyên tắc:

- Dùng dữ liệu riêng cho mỗi test.
- Reset repository/database fixtures.
- Nhận hết các output messages mà test đã tạo.
- Không để message từ test trước bị đọc nhầm ở test sau.
- Dùng destination riêng nếu test chạy song song cần tách biệt.
- Kiểm soát retry/asynchronous consumer behavior.
- Tránh dùng chung mutable singleton fixture giữa các test classes.

Ví dụ một test phát hai event nhưng chỉ nhận một event sẽ có thể để event thứ hai trong output channel. Test tiếp theo có thể nhận nhầm nó nếu dùng chung binding/context.

Nếu test suite cần isolation mạnh, cân nhắc context riêng, destination riêng hoặc cách reset test infrastructure phù hợp với phiên bản. Không giả định DirtiesContext là giải pháp mặc định cho mọi test; nó làm tăng thời gian khởi động context.

## 13. Test Binder và Spring Cloud Contract

Spring Cloud Contract (SCC) có lớp contract DSL và message verifier riêng. Với message output contract, SCC có thể sinh provider test từ outputMessage và triggeredBy(...).

Các lớp có trách nhiệm khác nhau:

| Lớp | Vai trò |
|---|---|
| SCC DSL | Mô tả output message được provider cam kết |
| Generated provider test | Gọi trigger method và kiểm tra output theo contract |
| SCC MessageVerifier abstraction | Cung cấp giao diện gửi/nhận message cho generated verification |
| Spring Cloud Stream | Cung cấp binding abstraction cho producer/consumer |
| Test Binder | Cung cấp binder in-memory cho test context |

Không coi InputDestination/OutputDestination và SCC MessageVerifier là cùng một API. Chúng thuộc các lớp tích hợp khác nhau. Khi dùng SCC generated tests với Spring Cloud Stream, phải có adapter/integration tương thích để message verifier quan sát đúng binding/destination được Test Binder phục vụ.

### Annotation không thay thế nhau

- EnableTestBinder bật Test Binder cho Spring Cloud Stream test context theo version tương ứng.
- AutoConfigureMessageVerifier cấu hình message verification support của SCC khi workflow/version yêu cầu.

Hai annotation giải quyết hai việc khác nhau. Chúng chỉ nên được kết hợp khi SCC messaging integration và Spring Cloud Stream release train đang dùng hỗ trợ tổ hợp đó. Thêm cả hai annotation không tự bảo đảm generated tests kết nối đúng destination.

Trước khi tích hợp, xác nhận:

1. SCC plugin/verifier version.
2. Spring Cloud Stream version.
3. Message verifier adapter có hỗ trợ transport/binder đang dùng không.
4. Test Binder được khởi tạo trong cùng Spring test context.
5. triggeredBy gọi đúng application service/publisher.
6. outputMessage.sentTo(...) khớp destination mà verifier quan sát.

Nếu không có adapter phù hợp, vẫn có thể dùng Test Binder cho application-level message tests và dùng SCC verification mechanism theo cấu hình được hỗ trợ riêng. Không tuyên bố hai đường test tương đương khi chúng không chạy cùng integration path.

## 14. Ví dụ kết hợp SCC contract và Spring Cloud Stream Test Binder

Contract minh họa:

~~~groovy
Contract.make {
    description "Publishes InventoryReserved after reservation"

    input {
        triggeredBy('publishInventoryReserved()')
    }

    outputMessage {
        sentTo('inventory-events')
        body([
            reservationId: 'R-42',
            sku: 'SKU-42',
            quantity: 2
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

Provider base class:

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class InventoryContractBase {

    @Autowired
    ReservationService reservationService;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void prepare() {
        fixture.reset();
        fixture.createSku("SKU-42", 5);
    }

    public void publishInventoryReserved() {
        reservationService.reserve("SKU-42", 2);
    }
}
~~~

Nếu SCC release train và adapter của dự án hỗ trợ dùng Spring Cloud Stream Test Binder, test configuration có thể bật Test Binder trong context đó. Cấu hình binding ánh xạ output đến inventory-events, và message verifier nhận output từ đúng channel/destination.

**Đây là cấu trúc tích hợp khái niệm, không phải cam kết rằng chỉ cần dán hai annotation là mọi phiên bản hoạt động.** Phần adapter/verifier và cấu hình binder phải theo tài liệu của các version đang dùng. Nếu không, generated test có thể timeout dù một test dùng OutputDestination độc lập chạy thành công.

## 15. Test Binder không phải broker thật

Test Binder rất hữu ích, nhưng không mô phỏng đầy đủ mọi semantics của Kafka/RabbitMQ.

| Behavior | Test Binder phù hợp? | Có cần kiểm tra broker thật? |
|---|---|---|
| Function wiring và message flow cơ bản | Có | Không phải lúc nào |
| Payload mapping và nhiều headers ứng dụng | Có, trong phạm vi converter/config được dùng | Có thể cần nếu serializer/binder thật khác |
| Producer/consumer code path | Có | Có |
| Broker authentication/TLS | Không chứng minh được | Có |
| Topic/queue provisioning và ACL | Không chứng minh được | Có |
| Consumer group rebalancing | Không thay thế broker behavior | Có |
| Kafka partition assignment/ordering | Không mô phỏng đầy đủ | Có |
| Retry, DLQ và broker delivery semantics | Chỉ kiểm tra logic đã cấu hình trong phạm vi test binder | Có |
| Transactions/exactly-once behavior | Không chứng minh được semantics production | Có |
| Network failure/broker outage | Không mô phỏng hạ tầng thật | Có |

Một Test Binder test pass có nghĩa message flow được kiểm tra trong in-memory test environment đã đáp ứng expectation. Nó không chứng minh cấu hình Kafka/Rabbit production đúng.

## 16. Khi nào cần test với broker thật?

Thêm integration tests với broker thật hoặc broker container khi behavior phụ thuộc:

- Serialization/deserialization thực tế của binder.
- Partition key, partition count hoặc ordering.
- Consumer groups và offset management.
- Retry, dead-letter topic/queue và error handler.
- Authentication, TLS và ACL.
- Transaction hoặc delivery guarantee.
- Topic/queue provisioning.
- Network timeout và reconnect.

Có thể dùng Testcontainers hoặc môi trường integration chuyên dụng để khởi chạy Kafka/RabbitMQ trong CI. Cách này tốn tài nguyên hơn, nên thường chạy ở một stage riêng thay vì thay thế mọi Test Binder unit/integration tests.

### Chiến lược nhiều lớp

~~~mermaid
flowchart TD
    A["Unit tests: domain logic"] --> B["Test Binder: binding + message flow"]
    B --> C["SCC provider contract verification"]
    C --> D["Broker integration tests"]
    D --> E["Deploy/release gates"]
~~~

Các lớp bổ sung nhau:

- Unit tests xác minh quy tắc nghiệp vụ.
- Test Binder tests xác minh message flow in-memory.
- SCC provider tests xác minh behavior theo contract.
- Broker integration tests xác minh transport semantics.

Không cần mọi test chạy ở tầng broker thật. Chọn tầng test theo rủi ro và behavior cần bảo vệ.

## 17. Cấu hình test profile riêng

Một test profile có thể giữ các binding properties mà ứng dụng cần:

~~~yaml
spring:
  cloud:
    function:
      definition: reserveInventory
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands-test
          content-type: application/json
        inventoryEvents-out-0:
          destination: inventory-events-test
          content-type: application/json
~~~

Destination test riêng giúp phân biệt với môi trường khác khi test infrastructure cần tên resource cụ thể. Với Test Binder in-memory, destination vẫn là logical name được binding sử dụng; không có nghĩa một topic Kafka thật được tạo.

Không copy production broker credentials vào test profile. Test Binder không cần thông tin xác thực Kafka/Rabbit để chạy in-memory.

## 18. Test binder với message có header

Consumer test có thể gửi một Spring Message:

~~~java
Message<byte[]> command = MessageBuilder
    .withPayload("""
        {"sku":"SKU-42","quantity":2}
        """.getBytes(StandardCharsets.UTF_8))
    .setHeader(MessageHeaders.CONTENT_TYPE, MimeTypeUtils.APPLICATION_JSON)
    .setHeader("correlationId", "corr-1009")
    .build();

input.send(command, "reserveInventory-in-0");
~~~

Đoạn code cho thấy:

- Payload là JSON bytes.
- contentType giúp conversion theo định dạng.
- correlationId là header ứng dụng.
- InputDestination gửi vào input binding.

Nếu test gửi plain string nhưng consumer mong đợi JSON object, conversion có thể fail hoặc tạo payload type khác. Hãy test đúng định dạng mà producer thật sẽ gửi.

## 19. Test output với nhiều message

Một thao tác có thể phát nhiều events. Test cần nhận đúng số message và không bỏ sót:

~~~java
Message<byte[]> first =
    output.receive(1000, "inventoryEvents-out-0");
Message<byte[]> second =
    output.receive(1000, "inventoryEvents-out-0");

assertThat(first).isNotNull();
assertThat(second).isNotNull();
~~~

Đây chỉ là khung minh họa. Nếu thứ tự event là một cam kết, assert thứ tự rõ ràng. Nếu thứ tự không được bảo đảm, so sánh theo event identifiers hoặc tập giá trị phù hợp thay vì giả định thứ tự nhận.

Đừng gọi receive quá nhiều lần mà không kiểm tra null; mỗi lần receive có thể chờ đến timeout và làm test chậm. Nếu contract chỉ yêu cầu một event, nhận một event và xác minh không có event ngoài ý muốn bằng cơ chế có giới hạn phù hợp.

## 20. Consumer group và test isolation

Consumer group quyết định cách nhiều consumer instances chia sẻ message trong broker. Test Binder không thay thế đầy đủ semantics group của Kafka/Rabbit.

Trong application config, group có thể được khai báo:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands
          group: inventory-service
~~~

Đối với Test Binder, cần hiểu group property có được áp dụng và có ảnh hưởng tới test binder version đang dùng như thế nào. Không dùng một test binder pass làm bằng chứng rằng consumer group production đã được cấu hình đúng.

Với broker integration test, nên kiểm tra:

- Group ID đúng.
- Hai consumer cùng group có behavior load sharing mong muốn.
- Consumer khác group có nhận bản sao message theo semantics broker không.
- Offset/acknowledgment được commit đúng.

## 21. Kiểm tra lỗi và retry

Một consumer có thể ném exception khi xử lý message. Test Binder có thể hữu ích để kiểm tra một số đường error handling ở mức ứng dụng, nhưng retry/DLQ thực tế còn phụ thuộc binder và broker.

Ví dụ:

~~~java
@Bean
Consumer<InventoryReservationRequested> reserveInventory(
        InventoryApplicationService service
) {
    return request -> service.reserve(
        request.sku(),
        request.quantity()
    );
}
~~~

Nếu service ném lỗi:

- Test có thể xác minh exception hoặc error handler trong application context.
- Broker integration test cần xác minh retry policy, dead-letter routing và acknowledgment.

Không giả định Test Binder tạo DLQ topic/queue như Kafka/Rabbit binder. Hãy kiểm tra behavior hỗ trợ của phiên bản binder cụ thể.

## 22. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không inject được InputDestination | Test Binder dependency/configuration thiếu | Kiểm test scope, EnableTestBinder và version |
| Không inject được OutputDestination | Auto-configuration chưa kích hoạt hoặc context sai | Kiểm test binder setup |
| Input không đến consumer | Sai binding name hoặc function chưa được chọn | Kiểm spring.cloud.function.definition và *-in-0 |
| Output không được thu | Sai output binding/destination hoặc publisher chưa gửi | Kiểm StreamBridge binding name và OutputDestination.receive |
| Payload là bytes thay vì object | Message converter/Content-Type | Decode đúng format hoặc cấu hình converter |
| JSON field thiếu | Serializer/DTO mapping khác kỳ vọng | Kiểm payload trước và sau conversion |
| Header không còn | Header không được propagate hoặc converter lọc | Kiểm message headers và binder behavior |
| Test timeout | Message không được gửi, sai binding hoặc xử lý async | Kiểm producer, consumer, timeout và destination |
| Message từ test trước | Context/channel dùng chung, test không drain | Cô lập destination và nhận hết messages |
| SCC generated test timeout | SCC verifier chưa kết nối Test Binder hoặc sentTo sai | Kiểm adapter/version và destination |
| Test Binder pass, Kafka fail | Khác biệt binder/broker semantics | Thêm broker integration test |
| Test chạy được IDE nhưng fail CI | Dependency/BOM hoặc classpath khác | So dependency management và test profile |
| Port/destination conflict | Nhiều test dùng chung external resource | Dùng context/container/destination riêng |

### Quy trình điều tra

1. Kiểm tra đúng Spring Cloud BOM và version Spring Cloud Stream.
2. Xác nhận spring-cloud-stream-test-binder nằm trong test classpath.
3. Xác nhận Test Binder đã được bật trong test context.
4. Kiểm binding names được tạo từ function definition.
5. Kiểm destination mapping.
6. Kiểm payload type, content type và headers.
7. Nếu dùng SCC, kiểm tra riêng message verifier adapter.
8. Nếu chỉ fail trên broker thật, điều tra binder/broker semantics thay vì sửa Test Binder test một cách mù quáng.

## 23. Tích hợp với Spring Cloud Contract provider tests

Một provider message contract có thể dùng:

~~~groovy
Contract.make {
    description "Publishes InventoryReserved after reservation"

    input {
        triggeredBy('publishInventoryReserved()')
    }

    outputMessage {
        sentTo('inventory-events')
        body([
            reservationId: 'R-42',
            sku: 'SKU-42',
            quantity: 2
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

Provider base class:

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class InventoryContractBase {

    @Autowired
    ReservationService reservationService;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void prepare() {
        fixture.reset();
        fixture.createSku("SKU-42", 5);
    }

    public void publishInventoryReserved() {
        reservationService.reserve("SKU-42", 2);
    }
}
~~~

Để generated SCC tests chạy với Spring Cloud Stream, message verifier cần được nối tới đúng messaging test infrastructure. Nếu dùng Test Binder, bảo đảm adapter tương thích và Test Binder được bật trong cùng test context. AutoConfigureMessageVerifier không phải annotation bật Test Binder; ngược lại, EnableTestBinder không tự sinh contract verification tests.

Một chiến lược thực tế là:

1. Viết application-level Test Binder tests bằng InputDestination/OutputDestination.
2. Viết SCC contracts và generated provider tests qua message verifier adapter được hỗ trợ.
3. Chạy broker integration tests cho những semantics mà in-memory binder không mô phỏng.

Nếu release train không cung cấp tích hợp trực tiếp như mong muốn, không ép các API khác lớp vào một test. Giữ test binder test độc lập và dùng cơ chế verifier được tài liệu SCC version đó hỗ trợ.

## 24. Tích hợp CI/CD

Một pipeline message testing có thể chia thành các stage:

~~~mermaid
flowchart TD
    A["Checkout Spring application + contracts"] --> B["Unit tests"]
    B --> C["Test Binder message-flow tests"]
    C --> D["SCC generated provider contract tests"]
    D --> E{"Contract tests pass?"}
    E -->|Không| F["Fail build và lưu reports"]
    E -->|Có| G["Broker integration tests khi cần"]
    G --> H{"Transport checks pass?"}
    H -->|Không| F
    H -->|Có| I["Package/publish stubs hoặc application artifact"]
    I --> J["Consumer CI dùng artifact version đã pin"]
~~~

Nên lưu:

- Spring Boot và Spring Cloud release train versions.
- Spring Cloud Stream và Test Binder versions.
- SCC plugin/verifier versions.
- Test binder profile/configuration.
- Generated provider test reports.
- Message payload/header mismatch nếu có.
- Broker integration test reports.
- Provider commit và artifact version được publish.

Không coi Test Binder tests xanh là điều kiện đủ cho production deployment nếu hệ thống phụ thuộc Kafka/Rabbit features chưa được kiểm tra.

## 25. Phân biệt Test Binder, Stub Runner và Pact mock server

Ba công cụ này có mục đích khác nhau:

| Công cụ | Mô phỏng điều gì? | Thường dùng ở đâu? |
|---|---|---|
| Spring Cloud Stream Test Binder | Message bindings/channels trong ứng dụng Spring | Test producer/consumer message flow |
| Spring Cloud Contract Stub Runner | HTTP stubs được sinh từ SCC contracts (và workflow được hỗ trợ) | Consumer tests dùng provider stubs |
| Pact mock server | HTTP interactions hoặc message expectations theo Pact consumer SDK | Consumer-driven contract tests |

Không dùng Test Binder để thay WireMock HTTP stub nếu consumer gọi REST API. Không dùng Stub Runner để giả lập Kafka topic nếu boundary là message transport mà project chưa cấu hình workflow tương ứng. Chọn công cụ theo integration boundary.

## 26. Bài tập thực hành: kiểm tra command và event

**Bối cảnh:** inventory-service là Spring Boot provider:

- Nhận InventoryReservationRequested từ binding reserveInventory-in-0.
- Cập nhật tồn kho.
- Phát InventoryReserved qua binding inventoryEvents-out-0.

### Yêu cầu

1. Thêm Test Binder dependency trong test scope.
2. Bật Test Binder trong Spring test context.
3. Gửi một command qua InputDestination.
4. Kiểm tra repository/service state sau khi consumer xử lý.
5. Nhận output qua OutputDestination.
6. Kiểm tra payload JSON và correlationId.
7. Giải thích binding name khác destination như thế nào.
8. Viết SCC outputMessage contract cho event.
9. Giải thích vì sao SCC MessageVerifier và Test Binder là hai lớp khác nhau.
10. Nêu ít nhất ba behavior cần test với Kafka/Rabbit thật.

### Cấu hình tham khảo

~~~yaml
spring:
  cloud:
    function:
      definition: reserveInventory
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands-test
          content-type: application/json
        inventoryEvents-out-0:
          destination: inventory-events-test
          content-type: application/json
~~~

### Khung test tham khảo

~~~java
@SpringBootTest
@EnableTestBinder
class InventoryFlowTest {

    @Autowired
    InputDestination input;

    @Autowired
    OutputDestination output;

    @Test
    void receivesCommandAndPublishesEvent() {
        // 1. Chuẩn bị fixture tồn kho.
        // 2. Gửi JSON command vào reserveInventory-in-0.
        // 3. Nhận event từ inventoryEvents-out-0.
        // 4. Assert event type, SKU, quantity và headers.
        // 5. Assert trạng thái nghiệp vụ sau khi xử lý.
    }
}
~~~

Đây là skeleton để người học hoàn thiện theo DTO, repository và binder version của dự án. Nó không thay thế generated SCC provider test hoặc broker integration test.

## 27. Checklist áp dụng

- [ ] Spring Boot, Spring Cloud release train và Spring Cloud Stream versions tương thích.
- [ ] Test Binder dependency chỉ nằm trong test scope.
- [ ] Test context bật Test Binder theo API version đang dùng.
- [ ] Function definition được khai báo đúng.
- [ ] Binding names *-in-0/*-out-0 được xác định rõ.
- [ ] Destination mapping không bị nhầm với binding name.
- [ ] Consumer test dùng InputDestination gửi đúng message type.
- [ ] Producer test dùng OutputDestination nhận đúng output binding.
- [ ] StreamBridge gửi vào binding/destination đã cấu hình.
- [ ] Content type và serialization được kiểm tra.
- [ ] Payload và các headers ứng dụng quan trọng được assert.
- [ ] Fixture/database state được reset và message cũ không rò giữa test.
- [ ] Async handling có timeout/synchronization hợp lý.
- [ ] SCC MessageVerifier adapter được cấu hình riêng nếu chạy generated contracts.
- [ ] Không nhầm AutoConfigureMessageVerifier với EnableTestBinder.
- [ ] Không giả định Test Binder mô phỏng Kafka/Rabbit đầy đủ.
- [ ] Broker integration tests bao phủ auth, partition/group, retry/DLQ và delivery semantics khi cần.
- [ ] CI lưu dependency versions và test reports.
- [ ] Chỉ publish stub/application artifacts sau các verification gates phù hợp.

## 28. Tổng kết

**Tích hợp Spring Cloud Stream và cơ chế binder kiểm thử** giúp kiểm tra message flow trong ứng dụng Spring mà không phải khởi chạy broker thật cho mọi test. Spring Cloud Stream cung cấp abstraction binding và binder; Test Binder cung cấp các channel in-memory; InputDestination gửi message vào input binding và OutputDestination thu message từ output binding. StreamBridge và function-based programming model đều có thể được kiểm tra qua cơ chế này khi bindings được cấu hình đúng.

Trong contract testing, cần phân biệt Test Binder với message verifier của Spring Cloud Contract. Test Binder lo phần hạ tầng message in-memory, còn SCC DSL/generated tests và MessageVerifier mô tả, kích hoạt và xác minh contract. Hai lớp chỉ hoạt động cùng nhau khi integration adapter và version tương thích; EnableTestBinder không thay thế AutoConfigureMessageVerifier.

Test Binder phù hợp cho binding, conversion và application message flow cơ bản, nhưng không chứng minh broker production đã cấu hình đúng partition, consumer groups, security, retry, DLQ, transaction hay delivery guarantees. Kết hợp Test Binder tests, SCC provider verification và broker integration tests theo rủi ro giúp nhóm Java/Spring kiểm soát message contracts có bằng chứng và duy trì CI/CD ổn định.
