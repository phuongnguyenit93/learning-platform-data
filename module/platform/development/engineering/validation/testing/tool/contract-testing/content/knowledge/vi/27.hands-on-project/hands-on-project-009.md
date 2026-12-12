# Kiểm thử sự kiện tạo đơn hàng bằng hợp đồng thông điệp

Trong dự án này, bạn sẽ kiểm tra một provider Spring Boot phát sự kiện `OrderCreated` khi đơn hàng được tạo. Một consumer như `shipping-service` dựa vào sự kiện đó để bắt đầu xử lý giao hàng. Hai dịch vụ không gọi nhau trực tiếp bằng HTTP trong luồng này; chúng trao đổi qua một message destination. Contract test cần chứng minh provider phát đúng thông điệp mà consumer đã thỏa thuận.

Bài thực hành dùng **Spring Cloud Contract (SCC) messaging** để mô tả message contract, sinh provider test và xác minh message được phát từ luồng ứng dụng. Bạn sẽ chuẩn bị test base class với `@AutoConfigureMessageVerifier`, viết trigger method gọi nghiệp vụ tạo đơn, cấu hình destination, kiểm soát fixture và thời gian, rồi đọc kết quả generated test. Pact message contract có thể được dùng bổ sung ở phía consumer; hai loại contract và evidence cần được quản lý riêng.

Đây là bài thực hành tổng hợp trong module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module giúp bạn tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, cô lập dữ liệu, quản lý phiên bản contract, phát hiện thay đổi phá vỡ tích hợp và kết nối kiểm thử với CI/CD. Bài tập trung vào một lát cắt cụ thể: **provider phát sự kiện tạo đơn hàng và message verifier xác nhận event đó**.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau bài này, bạn có thể:

- Mô tả một output message contract bằng SCC DSL.
- Xác định destination, payload và headers mà consumer cần.
- Kích hoạt publisher thật qua trigger method trong base test class.
- Cấu hình message verifier và messaging test adapter phù hợp.
- Làm cho test dữ liệu ổn định với ID và clock xác định.
- Phân biệt lỗi contract với lỗi broker/test infrastructure.
- Đưa generated provider message tests vào CI và chỉ publish artifact sau khi verification đạt.

**Tiêu chí hoàn thành:** generated provider test phải kích hoạt hành vi tạo đơn hàng, quan sát được một `OrderCreated` message tại destination đã định, và xác nhận payload/headers theo contract. Một test chỉ tạo sẵn object message rồi so sánh với JSON không đạt mục tiêu này, vì nó bỏ qua publisher của provider.

## 2. Kịch bản nghiệp vụ

Giả sử `order-service` cung cấp thao tác tạo đơn hàng. Khi yêu cầu hợp lệ được xử lý:

1. Provider lưu đơn hàng.
2. Provider tạo event `OrderCreated`.
3. Publisher gửi event tới destination `orders.events`.
4. `shipping-service` nhận event và bắt đầu quy trình giao hàng.

Consumer cần các trường:

| Trường | Ý nghĩa với consumer |
|---|---|
| `eventId` | Định danh event để trace và xử lý idempotent |
| `eventType` | Phân loại event |
| `orderId` | Định danh đơn hàng |
| `customerId` | Xác định khách hàng liên quan |
| `occurredAt` | Thời điểm nghiệp vụ tạo đơn |

Consumer cũng cần biết message là JSON và thuộc schema version được hỗ trợ. Trong ví dụ, event type và schema version được đặt trong headers để minh họa metadata ngoài payload.

### Phạm vi contract

Contract bảo vệ:

- Provider phát message tới đúng destination logic.
- Body có cấu trúc và kiểu dữ liệu consumer cần.
- Header content type/event type/schema version đúng.
- Trigger hợp lệ tạo ra message quan sát được.

Contract không tự chứng minh:

- Broker đảm bảo exactly-once delivery.
- Event luôn đến theo thứ tự trên mọi partition.
- Consumer downstream xử lý event idempotent.
- Outbox retry không bao giờ mất event.
- Tổng tiền đơn hàng đúng với mọi quy tắc kế toán.

Những hành vi đó cần test bổ sung cho provider, broker integration hoặc consumer. Giữ phạm vi rõ giúp contract không trở thành một bài integration test khổng lồ.

## 3. Kiến trúc của bài thực hành

```mermaid
flowchart TD
    A[OrderCreated contract DSL]
    B[SCC plugin generates provider test]
    C[Generated test extends OrderMessagingContractBase]
    D[Base class prepares deterministic fixture]
    E[Trigger calls OrderApplicationService]
    F[Provider saves order and publishes event]
    G[Messaging test adapter captures output]
    H[Message verifier compares destination/body/headers]
    I[Generated provider test PASS or FAIL]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Luồng này có hai nguồn trách nhiệm khác nhau:

- Contract DSL nói **message cần trông như thế nào**.
- Base class nói **làm thế nào để kích hoạt provider và chuẩn bị môi trường xác minh**.

Message verifier là cầu nối giữa generated test và messaging test adapter. Nó không thay thế publisher của ứng dụng.

## 4. Cấu trúc mã nguồn gợi ý

Ví dụ tổ chức các file liên quan:

```text
order-service/
├── src/main/java/com/acme/orders/
│   ├── OrderApplicationService.java
│   ├── OrderEventPublisher.java
│   └── OrderCreated.java
├── src/main/resources/
│   └── application.yml
├── src/test/java/com/acme/orders/contract/
│   ├── OrderMessagingContractBase.java
│   └── OrderContractFixture.java
├── src/test/resources/contracts/
│   └── order-created.groovy
└── build configuration
```

Đường dẫn contract và generated test source thực tế phụ thuộc Maven/Gradle plugin configuration. Cấu trúc trên chỉ giúp phân biệt application code, test base/fixture và contract nguồn. Không sửa generated source bằng tay; hãy sửa contract hoặc cấu hình generator rồi generate lại.

## 5. Chốt event schema trước khi viết contract

Chọn một payload mẫu:

```json
{
  "eventId": "EV-700",
  "orderId": "O-700",
  "customerId": "C-18",
  "occurredAt": "2026-12-12T10:15:30Z"
}
```

Headers của message:

```text
contentType: application/json
eventType: OrderCreated
schemaVersion: 1
```

Hãy thống nhất vị trí của từng thông tin. Nếu consumer đọc `eventType` từ header, không chuyển field này vào body mà vẫn coi contract không đổi. Nếu consumer deserialize `schemaVersion` từ body, header cùng tên không thay thế được field đó.

### Exact value hay matcher?

Trong bài thực hành đầu tiên, dùng fixture xác định nên có thể kiểm tra exact values. Ở hệ thống thật, event ID và timestamp thường động. Khi consumer chỉ cần đúng kiểu/định dạng, dùng type/regex/date-time matcher thay vì khóa một giá trị ngẫu nhiên. Tuy nhiên, matcher rộng không nên che các giá trị mang ý nghĩa nghiệp vụ như `orderId`.

## 6. Tạo event model trong Java

Dùng một DTO/record đại diện event:

```java
package com.acme.orders;

import java.time.Instant;

public record OrderCreated(
    String eventId,
    String orderId,
    String customerId,
    Instant occurredAt
) {
}
```

Nếu project dùng Java version chưa hỗ trợ record, thay bằng class bất biến có constructor/getters. Chọn serializer nhất quán với contract; ví dụ JSON dùng camelCase như `eventId`, `orderId`. Nếu Jackson đang cấu hình naming strategy khác, contract cần phản ánh JSON thực tế consumer nhận được.

Không đưa entity JPA trực tiếp làm event payload. DTO event là schema giao tiếp được quản lý độc lập với cấu trúc bảng nội bộ. Nhờ vậy thay đổi cột database không tự ý làm thay đổi message contract.

## 7. Cài đặt publisher cho output binding

Ví dụ dùng Spring Cloud Stream `StreamBridge` để gửi event qua output binding:

```java
package com.acme.orders;

import org.springframework.cloud.stream.function.StreamBridge;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.stereotype.Component;

@Component
public class OrderEventPublisher {
    private final StreamBridge streamBridge;

    public OrderEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(OrderCreated event) {
        var message = MessageBuilder.withPayload(event)
            .setHeader("eventType", "OrderCreated")
            .setHeader("schemaVersion", 1)
            .build();

        streamBridge.send("orderCreated-out-0", message);
    }
}
```

`orderCreated-out-0` là tên binding logic mà ứng dụng gửi qua `StreamBridge`. Destination vật lý được cấu hình riêng. Trong bài thực tế, kiểm tra đúng Spring Cloud Stream version và binder đang dùng; API message conversion/header mapping có thể khác tùy serializer/binder.

Nếu project không dùng Spring Cloud Stream, giữ cùng application event/publisher abstraction nhưng thay adapter bằng Spring Integration, Kafka, RabbitMQ hoặc transport thực tế. Contract destination phải khớp logical destination mà SCC message verifier có thể quan sát.

## 8. Cấu hình destination trong test và ứng dụng

Một cấu hình Spring Cloud Stream minh họa:

```yaml
spring:
  cloud:
    stream:
      bindings:
        orderCreated-out-0:
          destination: orders.events
          content-type: application/json
```

Ở đây:

- Application gửi tới binding `orderCreated-out-0`.
- Binder ánh xạ binding đó tới destination `orders.events`.
- Test adapter phải capture đúng destination/binding theo integration đang sử dụng.

Không giả định tên binding và tên topic luôn đồng nhất. Nếu verifier adapter nhận diện output channel bằng binding name thay vì physical destination, `sentTo(...)` trong contract phải dùng tên mà adapter yêu cầu. Hãy xác minh cách SCC integration ánh xạ destination ở phiên bản dự án.

### Dùng test binder

Với Spring Cloud Stream, test binder/in-memory binder có thể capture message mà không cần Kafka/RabbitMQ đang chạy. Thêm test binder dependency tương thích với Spring Cloud Stream BOM vào test runtime classpath và cấu hình test profile để chọn binder này.

Test binder phù hợp cho contract test ở abstraction layer. Nếu mục tiêu là xác minh serialization/routing/partition của broker thật, bổ sung integration test với broker container hoặc môi trường broker test. Không để generated test gửi message tới production/staging.

## 9. Viết message contract Groovy

Tạo file contract nguồn, ví dụ `order-created.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Provider publishes OrderCreated after creating an order"
    label "order-created"

    input {
        triggeredBy("triggerOrderCreated()")
    }

    outputMessage {
        sentTo("orders.events")
        headers {
            header("contentType", "application/json")
            header("eventType", "OrderCreated")
            header("schemaVersion", 1)
        }
        body([
            eventId: "EV-700",
            orderId: "O-700",
            customerId: "C-18",
            occurredAt: "2026-12-12T10:15:30Z"
        ])
    }
}
```

Các phần:

- `label` định danh interaction message.
- `triggeredBy` chỉ method được gọi để kích hoạt provider.
- `sentTo` xác định destination cần quan sát.
- `headers` mô tả metadata consumer phụ thuộc.
- `body` mô tả JSON payload.

Tên destination trong ví dụ là logical contract destination. Điều chỉnh theo test adapter/binder integration đang dùng, sao cho contract, output binding và verifier cùng chỉ tới một luồng message.

### Khi nào dùng matcher?

Nếu event ID và timestamp được sinh động, thay exact matcher bằng quy tắc kiểu/định dạng tương ứng mà SCC DSL version hỗ trợ. Giữ exact matcher cho `orderId` nếu consumer cần đúng đơn hàng của scenario. Không dùng matcher kiểu “bất kỳ object nào” cho toàn body vì sẽ không phát hiện field quan trọng bị đổi kiểu hoặc mất.

## 10. Chuẩn bị test base class với message verifier

Base class cung cấp Spring context và message verifier:

```java
package com.acme.orders.contract;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.contract.verifier.messaging.boot.AutoConfigureMessageVerifier;

@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingContractBase {
}
```

`@AutoConfigureMessageVerifier` yêu cầu Spring Cloud Contract cấu hình message verifier phù hợp với messaging test integration trên classpath. Nó không tự cài broker, tạo binding hoặc gọi publisher. Test binder/broker adapter và cấu hình ứng dụng vẫn phải có mặt.

Generated provider test sẽ kế thừa base class này. Đảm bảo FQN/package được cấu hình đúng trong plugin, base class nằm trong test source set và generated test compile được.

## 11. Viết trigger method gọi nghiệp vụ tạo đơn

Contract gọi `triggerOrderCreated()` nên base class phải cung cấp method đó:

```java
package com.acme.orders.contract;

import com.acme.orders.OrderApplicationService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.contract.verifier.messaging.boot.AutoConfigureMessageVerifier;

@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingContractBase {

    @Autowired
    private OrderApplicationService orderApplicationService;

    @Autowired
    private OrderContractFixture fixture;

    public void triggerOrderCreated() {
        fixture.prepareCreateOrder("O-700", "C-18");
        orderApplicationService.createOrder("O-700", "C-18");
    }
}
```

Đây là ví dụ đầy đủ thay cho base class rỗng ở phần trước; không khai báo hai class cùng tên trong cùng source set. Trigger phải gọi application service thật để test đi qua logic lưu đơn và publisher. Không gọi thẳng verifier hoặc tạo message giả trong trigger.

Method cần có visibility mà generated test có thể truy cập. Tên method trong DSL và Java phải trùng chính xác. Nếu đổi tên Java method, cập nhật contract DSL trong cùng thay đổi.

## 12. Chuẩn bị fixture độc lập

Fixture tạo dữ liệu đầu vào cho scenario:

```java
package com.acme.orders.contract;

import com.acme.orders.CustomerRepository;
import org.springframework.stereotype.Component;

@Component
public class OrderContractFixture {
    private final CustomerRepository customers;

    public OrderContractFixture(CustomerRepository customers) {
        this.customers = customers;
    }

    public void prepareCreateOrder(String orderId, String customerId) {
        customers.ensureCustomerExists(customerId);
        // Reset only the order data owned by this scenario.
    }
}
```

Ví dụ này giả định repository có helper phù hợp; thay bằng fixture API thật của project. Nếu `createOrder` cần customer tồn tại, chuẩn bị customer trước khi trigger. Không insert order ở trạng thái cuối cùng nếu mục tiêu là kiểm tra service tự tạo order và phát event.

Các nguyên tắc cô lập:

- Dùng ID riêng cho scenario, ví dụ `O-700`.
- Cleanup đúng dữ liệu do test tạo.
- Không truncate database dùng chung.
- Không chia sẻ fixture mutable giữa generated tests chạy song song.
- Nếu test chạy qua server thread/broker, đảm bảo dữ liệu đã commit trước khi publisher hoặc worker đọc.

## 13. Làm cho ID và timestamp có thể tái lập

Event mẫu dùng `EV-700` và thời gian cố định để test dễ đọc. Production nên dùng ID generator và clock được inject:

```java
public class OrderApplicationService {
    private final Clock clock;
    private final EventIdGenerator eventIds;
    private final OrderEventPublisher publisher;

    public OrderApplicationService(
        Clock clock,
        EventIdGenerator eventIds,
        OrderEventPublisher publisher
    ) {
        this.clock = clock;
        this.eventIds = eventIds;
        this.publisher = publisher;
    }

    public void publishCreated(Order order) {
        var event = new OrderCreated(
            eventIds.nextId(),
            order.id(),
            order.customerId(),
            clock.instant()
        );
        publisher.publish(event);
    }
}
```

Trong test profile, cung cấp `Clock.fixed(...)` và generator trả về `EV-700`. Như vậy provider code vẫn đi qua cùng dependency path, nhưng test có input xác định. Nếu test mục tiêu là chỉ kiểm tra định dạng ID/timestamp thay vì exact value, dùng matching rule tương ứng và không cố định các giá trị đó.

## 14. Sinh provider tests và đọc generated code

Khi chạy SCC plugin theo build lifecycle của project, contract DSL được đọc và generated provider test được tạo. Plugin cần biết base class:

```xml
<configuration>
    <testFramework>JUNIT5</testFramework>
    <baseClassForTests>
        com.acme.orders.contract.OrderMessagingContractBase
    </baseClassForTests>
</configuration>
```

Đây là trích đoạn cấu hình minh họa; đặt trong đúng SCC plugin Maven configuration và khóa version tương thích với Spring Boot/JUnit. Với Gradle, dùng extension/task configuration tương ứng plugin version.

Sau khi generate, mở generated test để xác nhận:

- Class được tạo từ contract `order-created`.
- Class kế thừa `OrderMessagingContractBase`.
- Generated method gọi đúng `triggerOrderCreated()`.
- Test dùng message verifier để nhận message.
- Assertions bao gồm destination, headers và body theo contract.

Generated output có thể khác về tên method/package giữa các phiên bản SCC. Không sửa generated file; nếu inheritance hoặc trigger sai, sửa plugin config/contract/base class rồi generate lại.

## 15. Chạy test theo các bước và phân loại kết quả

Quy trình thực hành:

1. Compile application và test source.
2. Generate provider tests từ contract DSL.
3. Chạy generated message provider test.
4. Xem test report và log message verifier.
5. Nếu PASS, kiểm tra đúng interaction đã được chạy, không phải zero tests.
6. Nếu FAIL, phân biệt trigger/setup, destination, headers, payload và timeout.

Trong Maven project, lệnh build thường được gắn với lifecycle SCC plugin, ví dụ:

```bash
mvn clean verify
```

Chỉ dùng lệnh phù hợp với plugin/task đã cấu hình trong repository thực tế. Đây là hướng dẫn cho người học; bài này không thực thi build.

### Kết quả PASS mong đợi

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Generated test discovery | Có test cho `order-created` |
| Base class | Kế thừa `OrderMessagingContractBase` |
| Trigger | Gọi `triggerOrderCreated()` |
| Provider behavior | Lưu đơn và gọi publisher |
| Message capture | Có message tại destination tương ứng |
| Headers | Content type, event type, schema version đúng |
| Body | Event ID, order ID, customer ID, occurredAt khớp |
| Build report | Test thực thi và PASS |

## 16. Thử nghiệm lỗi để chứng minh contract có tác dụng

Một contract test tốt cần fail khi provider thay đổi hành vi quan trọng. Thử từng biến thể trong một nhánh thực hành riêng rồi khôi phục implementation:

| Thay đổi có chủ đích | Kết quả mong đợi | Lý do |
|---|---|---|
| Gửi tới `orders.cancelled` | FAIL | Sai destination |
| Đổi `orderId` thành `order_id` | FAIL | Consumer không tìm thấy field đã thỏa thuận |
| Gửi `schemaVersion` là string thay vì integer | FAIL nếu contract khóa kiểu integer | Sai kiểu header |
| Bỏ `customerId` | FAIL | Thiếu field consumer cần |
| Đổi `eventType` thành `OrderPlaced` | FAIL | Sai loại event |
| Không gọi publisher | FAIL do không nhận được message | Provider không phát event |
| Thêm header nội bộ không được contract dùng | Có thể PASS | Consumer không phụ thuộc header đó |

Không cố ý sửa contract matcher để test luôn PASS. Mục đích của bài là kiểm tra matcher phân biệt đúng thay đổi có ý nghĩa với thay đổi không ảnh hưởng consumer.

## 17. Kiểm tra trường hợp không tạo đơn hợp lệ

Một yêu cầu tạo đơn không hợp lệ có thể không được phát `OrderCreated`. Đây là business behavior riêng:

- Unit/integration test xác minh service từ chối input và không lưu order.
- Test kiểm tra publisher không phát event khi validation fail.
- Message contract dương tính vẫn mô tả event được phát khi tạo đơn hợp lệ.

Không trộn interaction âm tính vào contract output dương tính bằng cách làm matcher quá lỏng. Nếu consumer cần nhận một event `OrderCreationRejected`, hãy định nghĩa một message contract khác với destination/event type/body tương ứng.

## 18. Xử lý bất đồng bộ, transaction và outbox

Nếu publisher gửi message bất đồng bộ, trigger có thể trả về trước khi verifier nhận được event. Dùng receive/await có timeout hữu hạn của integration, không dùng `Thread.sleep` cố định. Timeout cần đủ cho test binder/broker topology nhưng không quá dài để che lỗi không publish.

Nếu service dùng transactional outbox:

1. Trigger gọi application service tạo order và ghi outbox row.
2. Transaction commit.
3. Outbox publisher đọc row và phát message.
4. Message verifier chờ message tới destination.

Test phải tôn trọng transaction boundary. Một test method rollback transaction trong khi worker chạy ở thread khác có thể khiến worker không nhìn thấy outbox row. Ngược lại, commit thật vào database dùng chung yêu cầu cleanup dữ liệu sau test.

Contract xác nhận message shape/destination. Các bảo đảm atomicity, retry, duplicate delivery và ordering cần integration tests riêng phù hợp với broker/outbox.

## 19. Consumer test sử dụng cùng message schema

Provider contract test ở trên xác minh event được phát. Consumer cũng cần test handler của mình đọc đúng payload và headers:

```java
@Component
public class ShippingOrderCreatedHandler {
    public void handle(OrderCreated event) {
        // Start shipping workflow for event.orderId().
    }
}
```

Trong consumer project, test handler với event fixture và xác nhận workflow được khởi tạo đúng. Nếu dùng Pact message contracts, consumer test có thể tạo message Pact để mô tả message mà consumer mong đợi; provider message verification sau đó xác minh provider phát message tương thích theo Pact message workflow.

SCC DSL/generated provider tests và Pact message contracts là hai cơ chế khác nhau. Không coi SCC stub JAR là Pact file, hoặc coi SCC message verifier result là Pact Broker verification result. Có thể tái sử dụng schema và fixture, nhưng publish/evidence phải theo đúng công cụ.

## 20. Chẩn đoán sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Generated test không được tạo | Contract path/DSL không được plugin đọc | Plugin configuration và contract source directory |
| Generated test không compile | Base class FQN hoặc trigger method sai | Package, visibility, test classpath |
| Không có message | Trigger không gọi publisher hoặc binding chưa cấu hình | Application service và output binding |
| Message xuất hiện ở destination khác | Contract/binding mapping lệch | `sentTo`, binding name và destination |
| Body mismatch | Serializer/naming strategy hoặc fixture khác | JSON thực tế và DTO |
| Header mismatch | Adapter chuyển kiểu header hoặc thiếu metadata | Raw message headers và binder config |
| Timeout | Async worker/broker chưa sẵn sàng hoặc không publish | Readiness, timeout, publisher logs |
| Test flaky khi chạy song song | Shared destination, fixture ID hoặc queue state | Namespace và cleanup |
| Test pass nhưng publisher production không chạy | Trigger tạo message giả trực tiếp | Trigger phải gọi application service/publisher thật |
| CI không có verifier bean | Thiếu SCC messaging integration/test dependency | Test classpath và `@AutoConfigureMessageVerifier` |

### Trình tự khoanh vùng

1. Contract có được đọc và generated test có được tạo?
2. Generated test có kế thừa đúng base class?
3. Trigger method có được gọi?
4. Application service có gọi publisher?
5. Test adapter có capture đúng destination?
6. Message có tới nhưng body/header mismatch, hay không tới trước timeout?
7. Fixture/transaction/async worker có phụ thuộc trạng thái test khác?

Không nới matcher trước khi biết lỗi ở đâu. Nếu không có message, thay đổi regex của body không giải quyết vấn đề.

## 21. Đưa bài thực hành vào CI/CD

Pipeline provider nên thực hiện theo thứ tự:

```mermaid
flowchart TD
    A[Commit application code and message contract]
    B[Compile and generate provider tests]
    C[Verify generated tests are discovered]
    D[Start isolated messaging test adapter]
    E[Run OrderCreated provider verification]
    F{Required interactions PASS?}
    G[Package provider and stub artifact]
    H[Publish versioned artifact]
    I[Fail build and keep diagnostics]
    A --> B --> C --> D --> E --> F
    F -->|Yes| G --> H
    F -->|No| I
```

Các điều kiện quan trọng:

- Khóa SCC plugin, Spring Boot, Spring Cloud Stream/binder và JUnit versions tương thích.
- Test profile dùng test binder hoặc broker container, không dùng production broker.
- Generated tests thực sự được chạy; zero tests không được coi là PASS.
- Fixture và destination được cô lập cho từng job/test run.
- Timeout bất đồng bộ có giới hạn.
- Stub artifact sinh từ cùng contract revision đã được provider verification.
- Version artifact gắn với commit/build bất biến.

Nếu provider verification fail, không publish stub artifact như thể provider đã được xác minh. Nếu lỗi là hạ tầng broker/test container, lưu diagnostics và phân loại đúng thay vì nới contract.

## 22. Bài tập mở rộng

Sau khi scenario cơ bản PASS, thực hiện các thay đổi sau:

1. Thêm field `shippingMethod` vào event và xác định consumer có cần field này không.
2. Thêm schema version 2 và quyết định chiến lược tương thích khi consumer cũ chưa đọc field mới.
3. Thay ID cố định bằng ID động, dùng regex/type matcher phù hợp.
4. Thêm correlation ID vào header và xác minh consumer nhận đúng metadata.
5. Chạy test song song để tìm shared fixture/destination gây nhiễu.
6. Chuyển publisher từ synchronous send sang outbox/async worker và điều chỉnh test synchronization.
7. Tạo Pact message contract ở consumer project và so sánh evidence với SCC provider test.

Mỗi thay đổi cần ghi rõ: contract có thay đổi không, provider implementation có thay đổi không, consumer có cần cập nhật không, và CI gate nào phát hiện incompatibility.

## 23. Checklist hoàn thành dự án

- [ ] Event schema có tên, payload và headers rõ ràng.
- [ ] Provider dùng DTO event riêng, không serialize trực tiếp entity nội bộ.
- [ ] Application service tạo order và gọi publisher thật.
- [ ] Output binding/destination được cấu hình rõ.
- [ ] Contract DSL có label, trigger, destination, body và headers.
- [ ] `triggeredBy` khớp public method trong base class.
- [ ] Base class dùng `@SpringBootTest` và `@AutoConfigureMessageVerifier` phù hợp.
- [ ] Messaging test adapter/binder tương thích dependency version.
- [ ] Fixture tạo input scenario độc lập và cleanup đúng phạm vi.
- [ ] Clock/ID có thể tái lập hoặc được matcher theo định dạng.
- [ ] Generated test kế thừa đúng base class và được thực thi.
- [ ] Test fail khi destination/body/header quan trọng bị thay đổi.
- [ ] Test không phụ thuộc `Thread.sleep` cố định.
- [ ] Transaction/outbox/async lifecycle được xử lý có chủ đích.
- [ ] Test không gửi message tới production/staging.
- [ ] Consumer handler có test riêng cho message schema.
- [ ] Pact message workflow được phân biệt với SCC generated provider tests.
- [ ] CI phát hiện zero tests và chỉ publish artifact sau verification.

**Ghi nhớ:** bài thực hành hoàn thành khi test đi từ trigger nghiệp vụ tạo đơn hàng qua publisher thật, message verifier capture event tại destination và xác nhận payload/headers theo contract. SCC base class chuẩn bị Spring context và trigger; contract DSL mô tả message; test binder/broker adapter cung cấp đường quan sát. Giữ fixture, ID, clock, transaction và async timeout ổn định để kết quả tái lập. Khi provider contract thay đổi, generated tests và CI phải chỉ ra chính xác interaction nào còn tương thích với consumer.
