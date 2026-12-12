# Chuẩn bị bộ xác minh thông điệp trong lớp cơ sở

Trong kiểm thử hợp đồng messaging, provider có thể giao tiếp với consumer bằng message/event thay vì HTTP response trực tiếp. Ví dụ, `order-service` phát sự kiện `OrderCreated` lên destination `orders.events` sau khi tạo đơn hàng; một consumer như `shipping-service` nhận sự kiện đó để bắt đầu giao hàng. Contract cần bảo vệ nội dung, headers và destination mà hai phía đã thỏa thuận.

Spring Cloud Contract (SCC) hỗ trợ sinh provider tests cho message contracts. Các test được sinh cần biết cách khởi động ứng dụng Spring, kích hoạt hành vi phát message và quan sát message thực tế. **Lớp cơ sở (base test class)** là nơi chuẩn bị những thành phần đó. Với messaging test, annotation `@AutoConfigureMessageVerifier` giúp cấu hình bộ xác minh thông điệp mà generated test sử dụng để kiểm tra message được gửi ra.

Bài học thuộc chương **Thông điệp với Spring** của module thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Bài tập trung vào cách chuẩn bị message verifier trong base class, nối trigger method với contract DSL, cấu hình destination/body/headers, quản lý fixture và bất đồng bộ, cũng như đưa generated message tests vào CI/CD. Mục tiêu là để generated test chạy trên luồng publish thực của provider, không chỉ kiểm tra một object message được tạo thủ công trong test.

## 1. Message verifier giải quyết vấn đề gì?

Trong HTTP contract test, generated test có thể gửi HTTP request tới ứng dụng và đọc response. Với messaging, provider thường publish message qua abstraction như Spring Cloud Stream, Spring Integration hoặc adapter của broker. Test cần một cơ chế để:

1. Kích hoạt hành vi nghiệp vụ khiến provider publish message.
2. Nhận message đã được gửi qua đường messaging được cấu hình cho test.
3. Chờ trong một khoảng thời gian hữu hạn nếu việc publish bất đồng bộ.
4. Đối chiếu destination, headers và payload với contract.

SCC cung cấp abstraction message verification để generated tests không phải tự viết logic riêng cho từng transport. `@AutoConfigureMessageVerifier` yêu cầu Spring test context cấu hình thành phần message verifier phù hợp với integration và dependency của dự án.

### Các thành phần cần phân biệt

| Thành phần | Trách nhiệm |
|---|---|
| Contract DSL | Mô tả message đầu vào/đầu ra, destination, body, headers và trigger |
| Generated provider test | Gọi trigger hoặc đưa input vào provider, sau đó kiểm tra kết quả |
| Base test class | Khởi động Spring context, cung cấp fixture, trigger methods và cấu hình test |
| Message verifier | Quan sát/nhận message theo cơ chế messaging test được cấu hình |
| Broker/binder/test adapter | Vận chuyển hoặc capture message trong môi trường test |
| Provider application | Code nghiệp vụ và publisher thật được kiểm tra |

Message verifier không thay publisher trong ứng dụng và không tự tạo ra message đúng contract. Nó quan sát message do luồng provider thực sự phát ra, thông qua integration test adapter tương ứng.

## 2. Luồng sinh và chạy message provider test

Một contract output message thường mô tả label, trigger, destination và payload. SCC plugin sinh test từ contract đó. Base class cung cấp ứng dụng và method trigger; message verifier quan sát kết quả:

```mermaid
flowchart TD
    A[Message contract DSL]
    B[SCC generates provider test]
    C[Generated test inherits base class]
    D[Base class starts Spring context]
    E[Generated test invokes trigger method]
    F[Provider business service publishes message]
    G[Message verifier captures message]
    H[Compare destination, headers and body]
    I[Verification PASS or FAIL]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Điểm quan trọng là generated test phải kích hoạt đúng đường đi nghiệp vụ. Nếu base class tự tạo `Message` rồi đưa thẳng vào verifier, test chỉ xác nhận message mẫu, không chứng minh publisher production đã phát đúng message.

## 3. Khai báo message contract với trigger và output

Ví dụ contract Groovy cho provider `order-service` phát sự kiện:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Publish OrderCreated when an order is created"
    label "order-created"

    input {
        triggeredBy("triggerOrderCreated()")
    }

    outputMessage {
        sentTo("orders.events")
        body([
            eventType: "OrderCreated",
            orderId: "O-700",
            customerId: "C-18"
        ])
        headers {
            header("contentType", "application/json")
        }
    }
}
```

Đây là ví dụ DSL minh họa cho một output message contract. Cú pháp header, trigger và cách ánh xạ message destination có thể khác chi tiết theo SCC version và transport module; hãy dùng DSL/API đúng phiên bản plugin đang khóa. Các thành phần mang ý nghĩa:

- `label`: tên định danh message contract, hữu ích cho generated tests và stub metadata.
- `triggeredBy`: tên method mà generated test gọi để kích hoạt hành vi provider.
- `sentTo`: destination mà provider phải gửi message tới.
- `body`: payload JSON mà consumer dựa vào.
- `headers`: metadata cần được giữ đúng như content type, event type hoặc correlation key nếu contract có quy định.

Contract này nói rằng khi trigger chạy, provider phải phát message phù hợp tới `orders.events`. Nó không tự mô tả toàn bộ quy trình lưu đơn, retry, transaction hay consumer downstream.

## 4. Base class tối thiểu cho message verification

Base class thường cần Spring Boot test context và annotation `@AutoConfigureMessageVerifier`. Ví dụ:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.contract.verifier.messaging.boot.AutoConfigureMessageVerifier;

@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingContractBase {
}
```

Annotation này yêu cầu SCC auto-configure message verifier theo messaging integration có trên test classpath và cấu hình của ứng dụng. Base class trống có thể đủ nếu provider đã có một trigger mechanism được SCC gọi và test environment đã cấu hình destination.

Trong nhiều dự án, base class còn cần:

- Inject service/application facade để trigger hành vi nghiệp vụ.
- Chuẩn bị fixture database hoặc fake dependency.
- Cấu hình clock/ID generator xác định.
- Cấu hình broker/binder/test channel.
- Khai báo helper reset state giữa các generated tests.
- Cung cấp method trigger công khai cho contract DSL.

Không thêm annotation hoặc dependency của Kafka, RabbitMQ, Spring Integration hay Spring Cloud Stream một cách máy móc. Chọn integration phù hợp với transport thực của provider và SCC version.

## 5. Cung cấp trigger method trong base class

Contract `triggeredBy("triggerOrderCreated()")` cần một method mà generated test có thể gọi. Ví dụ base class:

```java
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
        fixture.prepareOrder("O-700", "C-18");
        orderApplicationService.publishOrderCreated("O-700");
    }
}
```

Ví dụ giả định ứng dụng có facade `OrderApplicationService` và publisher được gọi trong method nghiệp vụ. Tên method trong contract phải khớp method mà generated test có thể truy cập. Nếu generated class nằm ở package khác, dùng visibility phù hợp (`public` hoặc `protected` theo cách gọi/inheritance thực tế); tránh method package-private khi package không cho phép truy cập.

### Trigger phải chạy qua code provider

Nếu `publishOrderCreated` là application service thực sự, test đi qua publisher adapter production. Nếu trigger chỉ gọi `messageVerifier.send(...)` để gửi message mẫu, nó không kiểm tra provider publish message. Trường hợp đó có thể hữu ích cho một consumer-input test riêng, nhưng không chứng minh output contract của provider.

Nên đặt tên trigger theo hành động nghiệp vụ như `triggerOrderCreated()` thay vì tên transport như `sendKafkaMessage()`. Contract mô tả điều kiện nghiệp vụ; base class quyết định cách kích hoạt hành vi trong test environment.

## 6. Fixture và provider state cho message contracts

Trigger thường cần dữ liệu để publisher tạo event. Fixture nên chuẩn bị đúng dữ liệu của scenario, không phụ thuộc test khác:

```java
@Component
public class OrderContractFixture {
    private final OrderRepository orders;

    public OrderContractFixture(OrderRepository orders) {
        this.orders = orders;
    }

    public void prepareOrder(String orderId, String customerId) {
        orders.deleteById(orderId);
        orders.save(new Order(orderId, customerId, OrderStatus.CREATED));
    }
}
```

Ví dụ này chỉ minh họa fixture; entity/repository phải theo ứng dụng thực. Nếu trigger gọi service tạo đơn mới thay vì publish một đơn đã tồn tại, fixture nên tạo input cần thiết và để service thực hiện transition. Tránh trực tiếp insert trạng thái cuối cùng nếu mục tiêu contract là xác minh business operation phát event đúng lúc.

Các nguyên tắc:

- Dùng ID ổn định hoặc namespace theo scenario.
- Dọn dữ liệu do chính test tạo; không truncate bảng dùng chung.
- Nếu message publish sau transaction commit, fixture phải commit đúng thời điểm để publisher nhìn thấy dữ liệu.
- Không chia sẻ mutable state giữa generated tests chạy song song.
- Nếu message payload chứa timestamp, inject `Clock` để test tái lập.
- Nếu event có ID động, inject ID generator hoặc dùng matcher theo định dạng khi consumer không cần exact ID.

Provider state trong Pact và setup/trigger trong SCC có thể dùng chung fixture nghiệp vụ thuần Java, nhưng cơ chế gọi và lifecycle của hai framework là khác nhau.

## 7. Cấu hình destination và message transport

Message verifier cần quan sát đúng nơi provider gửi message. Trong contract, destination thường được mô tả bằng `sentTo(...)`; trong ứng dụng, destination được cấu hình bằng binding/channel/queue/topic tương ứng.

Ví dụ:

```text
Contract destination: orders.events
Application output binding: orders.events
Test verifier output: orders.events
```

Ba tên trên phải trỏ tới cùng logical destination theo cấu hình của test. Với Spring Cloud Stream, destination có thể được ánh xạ qua binding name; với Spring Integration, nó có thể là channel; với broker adapter khác, nó có thể là topic/queue. Đừng mặc định tên binding luôn bằng tên topic vật lý.

### Spring Cloud Stream và test binder

Nếu ứng dụng dùng Spring Cloud Stream, một test binder/in-memory binder có thể giúp kiểm thử luồng message mà không cần broker ngoài, miễn dependency và SCC integration version hỗ trợ cấu hình đó. Test binder thường cung cấp binding/channel trong process để test capture message.

Các điểm cần kiểm tra:

- Binding output của ứng dụng được bind đúng tên mà contract/verifier sử dụng.
- Test binder được đưa vào test runtime classpath và được chọn trong test profile.
- Không vô tình dùng broker production/staging khi chạy generated tests.
- Message được gửi qua functional bean/producer thực tế của ứng dụng.
- Nếu dùng binder thật trong integration test, topic/queue và consumer group được tạo trong namespace test riêng.

Không phải mọi phiên bản Spring Cloud Stream hoặc SCC đều có cùng test binder API/property. Hãy khóa dependency theo BOM tương thích và cấu hình đúng theo integration được dùng. `@AutoConfigureMessageVerifier` không tự suy ra mọi binding nếu ứng dụng chưa có messaging test support.

### Spring Integration

Với Spring Integration, message có thể đi qua `MessageChannel`, gateway hoặc flow. Base class cần khởi động integration flow thực và message verifier phải capture đúng output channel/destination mà contract chỉ định. Nếu test tự gọi channel test riêng không đi qua flow production, nó chỉ kiểm tra test fixture chứ không bảo vệ provider behavior.

### Kafka, RabbitMQ và broker thật

Với Kafka/RabbitMQ, có thể dùng broker test container hoặc broker test environment nếu cần kiểm tra serialization, partition/routing, acknowledgement hoặc broker-specific behavior. Khi chỉ kiểm tra message payload và headers ở abstraction layer, in-memory/test binder có thể đủ. Chọn test infrastructure theo rủi ro mà contract cần bảo vệ.

## 8. Body và headers của message

Message contract không chỉ có JSON body. Headers có thể chứa metadata mà consumer cần để phân loại, trace hoặc deserialize:

| Header | Ví dụ | Ý nghĩa |
|---|---|---|
| `contentType` | `application/json` | Cách diễn giải payload |
| `eventType` | `OrderCreated` | Loại sự kiện |
| `correlationId` | `corr-700` | Liên kết các bước trong workflow |
| `messageId` | UUID | Định danh message |
| `schemaVersion` | `2` | Phiên bản schema/event |
| `partitionKey` | `customer-18` | Định tuyến/ordering theo key, nếu transport dùng |

Contract nên kiểm tra các header mà consumer thực sự dựa vào. Không cần khóa mọi header nội bộ của broker nếu consumer không nhìn thấy hoặc không phụ thuộc chúng.

### Ví dụ body và headers

```groovy
Contract.make {
    label "order-created"
    input {
        triggeredBy("triggerOrderCreated()")
    }
    outputMessage {
        sentTo("orders.events")
        headers {
            header("contentType", "application/json")
            header("eventType", "OrderCreated")
            header("schemaVersion", "2")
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

Đây là minh họa; kiểu header có thể là string, integer hoặc object tùy messaging transport. Cần đảm bảo contract matcher khớp kiểu dữ liệu thực tế mà adapter truyền, vì một số broker/client chuyển đổi header sang kiểu riêng.

### Không nhầm header transport với field payload

Nếu `schemaVersion` được đặt trong header thì consumer có thể đọc metadata qua message headers. Nếu cùng giá trị được đặt trong body, nó thuộc JSON payload. Đổi vị trí giữa header và body có thể là breaking change dù giá trị nhìn giống nhau. Contract phải thể hiện đúng vị trí mà consumer code đọc.

## 9. Đặt message verifier trong đúng Spring test context

Base class là nơi gắn message verifier vào application context:

```java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingContractBase {
    // Spring Cloud Contract auto-configures the verifier
    // for the messaging test integration on the classpath.
}
```

Generated tests kế thừa base class sẽ sử dụng verifier do SCC auto-configuration cung cấp. Nếu test context có nhiều messaging integrations, cần cấu hình rõ adapter/binder được dùng; không nên để nhiều transport cùng đăng ký và kỳ vọng framework luôn chọn đúng channel.

### Base class cần tách theo transport khi nào?

Tách base class nếu nhóm contract thực sự cần:

- Một transport khác nhau (ví dụ Spring Integration channel và Kafka topic).
- Cách khởi động broker/test binder khác nhau.
- Fixture hoặc application context khác nhau.
- Cơ chế chờ/capture khác nhau.
- Security/configuration profile riêng.

Không cần tách chỉ vì tên destination khác nhau nếu tất cả dùng cùng verifier và cùng test setup. Destination cụ thể thuộc contract và transport configuration; base class cung cấp hạ tầng dùng chung.

### Không tự tạo verifier thay cho auto-configuration

Một anti-pattern là tự khởi tạo một verifier trong base class rồi nghĩ generated test sẽ tự dùng instance đó. Generated code cần integration được SCC cấu hình và inject theo convention của version đang dùng. Nếu thay verifier implementation, phải làm theo extension point chính thức của SCC integration, không chỉ tạo object trong một field không được framework sử dụng.

## 10. Generated test gọi trigger và chờ message

Với output message contract có `triggeredBy`, generated test có thể gọi trigger method trước khi kiểm tra message output. Luồng logic:

```text
given provider test context is ready
when triggerOrderCreated() is invoked
then provider publishes an event
and verifier receives a message from orders.events
and body/headers match the contract
```

Base class phải đảm bảo trigger không trả về trước khi hành vi publish được khởi tạo theo cách làm test mất message. Nếu publish đồng bộ, method có thể trả về sau khi send hoàn tất. Nếu publish bất đồng bộ, verifier phải chờ message theo timeout được cấu hình.

### Không dùng sleep cố định để chờ event

Tránh:

```java
triggerOrderCreated();
Thread.sleep(5000);
assertThat(messageWasPublished()).isTrue();
```

Sleep cố định vừa làm test chậm khi message đến sớm, vừa không đủ khi CI/broker chậm hơn dự kiến. Dùng receive/poll có timeout hữu hạn của message verifier hoặc cơ chế await được integration hỗ trợ. Khi hết timeout, test cần báo rõ destination và interaction để phân biệt “không có message” với “message sai body”.

### Timeout nên có giới hạn

Timeout quá ngắn tạo flaky tests trong CI; timeout quá dài làm feedback chậm khi provider không publish. Chọn timeout dựa trên transport/test topology, giữ cùng policy cho nhóm tương tự và ghi lại lý do nếu một interaction cần thời gian đặc biệt.

## 11. Message contract cho input và output

SCC messaging DSL có thể mô tả cả message được đưa vào provider lẫn message provider phát ra. Cần phân biệt hướng:

| Hướng | Mục tiêu | Thành phần cần có |
|---|---|---|
| Input message | Kích hoạt consumer/listener của provider bằng một message đầu vào | Input destination, payload/headers và cơ chế gửi message vào ứng dụng |
| Output message | Xác minh provider phát message sau một hành động | Trigger method, output destination, payload/headers và verifier capture |

Ví dụ output contract dùng `triggeredBy(...)` và `outputMessage`. Với input contract, DSL và generated test cần cấu hình message source phù hợp với transport; không sao chép output base class rồi giả định generated test sẽ tự gửi input vào listener.

Một provider có thể vừa nhận message từ upstream vừa phát message sang downstream. Khi đó:

1. Test input side xác minh provider có thể xử lý message đầu vào theo giao ước.
2. Test output side xác minh hành động provider phát message đúng giao ước.
3. Nếu input dẫn đến output, integration test có thể kiểm tra toàn tuyến và side effect.

Không phải mọi test suite cần cả ba lớp cho mọi event. Chọn theo rủi ro và ownership của service.

## 12. Base class cho nhiều message contract

Một base class có thể dùng chung cho các output events của cùng provider:

```java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingContractBase {

    @Autowired
    protected OrderApplicationService orderApplicationService;

    @Autowired
    protected OrderContractFixture fixture;

    protected void prepareOrder(String orderId, String customerId) {
        fixture.prepareOrder(orderId, customerId);
    }

    public void triggerOrderCreated() {
        prepareOrder("O-700", "C-18");
        orderApplicationService.publishOrderCreated("O-700");
    }

    public void triggerOrderCancelled() {
        prepareOrder("O-701", "C-19");
        orderApplicationService.cancelAndPublish("O-701");
    }
}
```

Đây là ví dụ minh họa. Nếu các contract có provider states khác nhau, không nên seed mọi state trong một `@BeforeEach` chung. Trigger method nên tự chuẩn bị hoặc gọi fixture scenario riêng để mỗi generated test độc lập.

### Khi nào tách base class?

- Event group có destination/binder khác nhau.
- Một nhóm cần test profile/security context khác.
- Một nhóm cần trigger khác biệt hoặc nhiều dependency đặc thù.
- Shared setup tạo xung đột khi test chạy song song.
- Base class trở thành một lớp chứa quá nhiều điều kiện theo tên event.

Có thể dùng lớp hỗ trợ chung cho helper fixture, nhưng base test class cụ thể nên biểu đạt rõ transport và application context của nhóm.

## 13. Kiểm tra message body và headers trong verifier

Message verifier cần so sánh message thực với contract. Các phần thường có ý nghĩa:

- **Destination**: message được gửi tới đúng topic/queue/channel logic.
- **Payload/body**: cấu trúc JSON, field, kiểu và giá trị consumer sử dụng.
- **Headers**: content type, event type, schema version hoặc correlation metadata.
- **Số lượng**: interaction có yêu cầu một message hay một tập message.
- **Thời điểm**: message phải được phát trong thời gian chờ được quy định.

Ví dụ message thực:

```json
{
  "eventId": "EV-700",
  "eventType": "OrderCreated",
  "orderId": "O-700",
  "customerId": "C-18",
  "occurredAt": "2026-12-12T10:15:30Z"
}
```

Nếu consumer dựa vào `eventType` trong header nhưng provider chuyển nó vào body, payload vẫn có thể là JSON hợp lệ nhưng contract bị phá. Ngược lại, nếu consumer chỉ cần field `orderId` và không đọc header nội bộ, contract không nhất thiết phải khóa mọi header do broker tự thêm.

### Message verifier không phải business rule engine

Verifier có thể xác nhận cấu trúc/giá trị message theo matching rules. Nó không tự chứng minh:

- Order đã được commit đúng transaction trước khi event phát.
- Tổng tiền event bằng tổng dòng order.
- Mỗi order chỉ phát đúng một event trong mọi retry scenario.
- Consumer downstream xử lý event idempotent.
- Message đến đúng thứ tự trong mọi partition/broker topology.

Những invariant đó cần provider unit/integration tests hoặc consumer workflow tests riêng. Contract chỉ mô tả phần giao tiếp mà consumer phụ thuộc.

## 14. Xử lý message bất đồng bộ và race condition

Nhiều publisher gửi message bất đồng bộ. Trigger có thể trả về trước khi message được broker hoặc test binder nhận. Generated test cần dùng cơ chế receive/await có timeout thay vì đọc queue ngay lập tức.

Một race condition điển hình:

```text
Test starts
  -> triggerOrderCreated() returns
  -> verifier checks destination immediately
  -> no message visible yet
  -> async publisher sends message
Test already failed
```

Để giảm flakiness:

1. Dùng message verifier/adapter có receive timeout.
2. Đợi message theo condition, không sleep một khoảng tùy ý.
3. Giới hạn timeout để lỗi publish không làm suite treo.
4. Dùng destination/consumer group riêng cho test khi broker giữ message.
5. Cleanup message còn lại sau interaction.
6. Không dùng một queue dùng chung cho các test song song nếu không có correlation/namespace.

### Chọn timeout theo test topology

In-memory binder có thể phản hồi nhanh; broker container cần thời gian khởi động và network. Timeout phù hợp nên phản ánh topology đang chạy, không chỉ chọn một số lớn cho tất cả. Nếu CI runner thường xuyên chậm, kiểm tra resource contention và broker readiness thay vì chỉ tăng timeout vô hạn.

## 15. Correlation ID và tránh nhận nhầm message

Nếu nhiều generated tests publish tới cùng destination, verifier có thể đọc nhầm message còn sót từ scenario trước. Một correlation key hoặc event ID có thể giúp phân biệt:

```text
Scenario A -> orderId O-700 -> eventId EV-700
Scenario B -> orderId O-701 -> eventId EV-701
```

Contract có thể kiểm tra format hoặc giá trị example của ID; fixture/trigger phải tạo dữ liệu tương ứng. Nếu consumer cần correlation ID khớp request, test phải xác minh quan hệ đó ở logic phù hợp. Matcher chỉ xác nhận giá trị đơn lẻ đúng format không chứng minh nó liên kết với request.

### Không dựa vào queue sạch một cách ngầm định

Trước mỗi test:

- Dùng topic/queue/group namespace theo run hoặc scenario nếu transport cho phép.
- Xác nhận consumer/verifier subscription không nhận event cũ.
- Cleanup đúng message do test tạo.
- Không purge một queue dùng chung mà test khác đang chạy.
- Nếu dùng test binder in-memory, reset channel/collector theo lifecycle được integration hỗ trợ.

## 16. Transaction boundary và thời điểm publish

Provider có thể publish event trong transaction hoặc sau commit. Điều này ảnh hưởng generated test:

| Mô hình | Hành vi | Điều test cần bảo đảm |
|---|---|---|
| Publish ngay trong service method | Message có thể được gửi trước transaction commit | Xác minh semantics phù hợp, không giả định DB đã commit |
| Publish after-commit | Event chỉ gửi khi transaction commit | Trigger/test phải kết thúc transaction đúng cách |
| Transactional outbox | Service ghi outbox row, worker phát message sau | Chờ publisher worker và verifier với timeout hữu hạn |
| Async executor | Trigger enqueue task rồi trả về | Chờ message, kiểm soát executor lifecycle |

Nếu generated test method hoặc base setup chạy trong transaction test rollback, outbox worker có thể không nhìn thấy row chưa commit. Ngược lại, nếu test commit thật vào database dùng chung, cần cleanup sau test. Hiểu transaction boundary trước khi quyết định fixture/annotation.

### Outbox contract test

Với transactional outbox, một base class có thể trigger service tạo order, commit transaction, sau đó đợi outbox publisher phát event. Nếu chỉ gọi repository insert trực tiếp và giả lập message, test không xác minh luồng outbox production.

Contract có thể vẫn chỉ bảo vệ event body/destination. Integration test riêng kiểm tra đảm bảo atomicity giữa order row và outbox row, cũng như khả năng retry publisher.

## 17. Chọn base class theo transport và test profile

Một repository có thể chứa nhiều nhóm:

| Nhóm | Transport/test adapter | Base class gợi ý |
|---|---|---|
| Order events | Spring Cloud Stream test binder | `OrderStreamContractBase` |
| Integration flow | Spring Integration channel | `OrderIntegrationContractBase` |
| Kafka-specific | Kafka test container | `OrderKafkaContractBase` |
| Rabbit-specific | Rabbit test container | `OrderRabbitContractBase` |

Tên class là ví dụ tổ chức, không phải class SCC được cung cấp sẵn. Mỗi base class cần annotation và bean config tương thích với transport tương ứng. Nếu tất cả event contracts cùng dùng một binder/test context, có thể dùng chung base để giảm trùng lặp.

### Tránh lẫn broker test và broker production

Test profile phải chỉ rõ endpoint/test binder. Không để generated tests vô tình gửi event lên Kafka/RabbitMQ production hoặc staging. Dùng test credentials, topic/queue namespace riêng và network policy giới hạn truy cập.

Nếu dùng Testcontainers, base class hoặc shared test configuration có thể quản lý lifecycle container. Đảm bảo container đã ready trước khi Spring context tạo producer/consumer connections; không khởi động container riêng trong từng trigger method.

## 18. Base class và generated source lifecycle

Generated provider tests là output của SCC plugin. Base class phải nằm trong test source set và test classpath mà generated code compile được:

```text
src/test/java/
  com/acme/orders/contract/
    OrderMessagingContractBase.java

target/generated-test-sources/
  .../OrderCreatedTest.java

src/test/resources/contracts/
  order-created.groovy
```

Vị trí generated source khác nhau theo Maven/Gradle plugin configuration và version. Không chỉnh sửa generated test bằng tay vì lần generate sau sẽ ghi đè. Nếu generated code không tìm thấy base class:

1. Kiểm tra FQN/package của base class.
2. Xác nhận class nằm trong test source set.
3. Xác nhận plugin generate test sau khi source test đã được nhận diện.
4. Kiểm tra test compile classpath và package của generated class.
5. Kiểm tra tên trigger method và visibility.

Nếu generated test compile được nhưng không thấy message, lỗi thường nằm ở trigger, destination, verifier integration, fixture hoặc async lifecycle; đó không phải lỗi inheritance.

## 19. Chẩn đoán lỗi message verification

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không có message nhận được | Trigger không gọi publisher hoặc destination sai | Xác nhận trigger và output binding |
| Timeout chỉ trên CI | Broker/binder chậm, resource thiếu, async worker chưa sẵn sàng | Readiness, timeout hữu hạn, logs |
| Nhận message cũ | Queue/channel không cleanup hoặc consumer group dùng chung | Namespace và correlation ID |
| Body mismatch | Serializer/mapper hoặc fixture sai | So payload thực và contract |
| Header mismatch | Content type/schema version/event type khác | Kiểm tra header mapping của adapter |
| Test pass nhưng event production không được gửi | Trigger gửi trực tiếp vào verifier/test channel | Gọi application service/publisher production |
| Generated test không compile | Base class FQN, trigger method hoặc test dependency sai | Generated source, test classpath |
| Không có message verifier bean | Thiếu annotation/dependency/integration config | `@AutoConfigureMessageVerifier` và messaging test module |
| Consumer group không nhận event | Binding/group/topic config sai | Test profile và transport setup |
| Test flaky khi chạy song song | Destination/fixture/shared state dùng chung | Namespace, isolation, serialization |
| Message phát trước commit | Transaction/outbox semantics không rõ | Transaction boundary và after-commit behavior |

### Trình tự khoanh vùng

1. Contract có được SCC plugin đọc và sinh generated test không?
2. Generated test có kế thừa đúng base class không?
3. Trigger method có được gọi và có chạy code provider thật không?
4. Publisher adapter có được khởi tạo với test transport không?
5. Destination trong contract có khớp binding/channel/topic không?
6. Message verifier có được auto-configure và đang capture đúng destination không?
7. Message có đến nhưng body/header sai, hay không đến trước timeout?
8. Fixture, transaction và async worker có độc lập với test khác không?

Phân loại đúng trước khi sửa matcher. Nếu không có message, nới body matcher không giải quyết nguyên nhân.

## 20. CI/CD cho generated message provider tests

Một pipeline provider có thể thực hiện:

```mermaid
flowchart TD
    A[Commit provider code and message contracts]
    B[Compile and generate provider tests]
    C[Check generated tests and base inheritance]
    D[Start Spring test context and messaging test adapter]
    E[Run generated message verification]
    F{All required interactions pass?}
    G[Package provider and stub artifacts]
    H[Publish versioned artifacts]
    I[Fail build and retain diagnostics]
    A --> B --> C --> D --> E --> F
    F -->|Yes| G --> H
    F -->|No| I
```

CI cần:

- Khóa SCC plugin, Spring Boot, messaging integration và test framework versions.
- Cài test dependencies cần cho `@AutoConfigureMessageVerifier`.
- Cấu hình test binder hoặc broker container; không dùng production broker.
- Xác nhận generated message tests thực sự được discovery và chạy, không có zero-test pass.
- Giữ fixture, destination và consumer group riêng theo test run.
- Đặt timeout có giới hạn và lưu logs đủ để debug.
- Publish stub artifact chỉ từ cùng contract revision đã qua provider verification.
- Gắn provider/stub artifact với application version bất biến.

Nếu provider verification fail, không publish artifact như thể đã xác minh. Nếu lỗi do broker container/network, phân loại thành infrastructure failure thay vì tự động nới contract.

## 21. Phân biệt Spring Cloud Contract với Pact message verification

Cả Pact và SCC đều có thể bảo vệ message-based interactions, nhưng cơ chế không giống nhau:

| Khía cạnh | Spring Cloud Contract | Pact |
|---|---|---|
| Contract source | SCC DSL (Groovy/YAML tùy cấu hình) | Pact file do consumer test tạo |
| Provider test setup | Generated tests và base class | Provider verifier + provider state handlers |
| Message trigger | SCC DSL có thể gọi trigger method trên base class | Provider state/verification setup theo Pact framework |
| Message verifier | SCC messaging verifier integration | Pact message provider verification API/handler theo Pact implementation |
| Stub use | SCC stub artifacts/Stub Runner | Pact mock server/message pact workflow tùy transport |
| Broker | Artifact repository cho SCC stubs; Pact Broker nếu tổ chức dùng Pact riêng | Pact Broker lưu Pact và verification/lifecycle metadata |

Không dùng `@AutoConfigureMessageVerifier` như annotation chung cho Pact. Nó thuộc Spring Cloud Contract. Cũng không coi SCC message stub artifact là Pact message contract. Có thể tái sử dụng domain fixture và publisher code, nhưng framework-specific lifecycle phải được cấu hình riêng.

## 22. Checklist chuẩn bị message verifier trong base class

- [ ] Contract mô tả đúng input/output direction, label, destination, body và headers.
- [ ] Output contract dùng trigger method phù hợp, method tồn tại và generated test có thể truy cập.
- [ ] Base class có `@SpringBootTest` hoặc test context phù hợp với provider.
- [ ] Base class có `@AutoConfigureMessageVerifier` khi dùng SCC messaging verification.
- [ ] SCC messaging integration/test dependencies tương thích transport và plugin version.
- [ ] Provider publisher production code được kích hoạt; test không gửi message mẫu trực tiếp để thay thế publisher.
- [ ] Destination/binding/channel/topic trong contract khớp test configuration.
- [ ] Test binder hoặc broker test environment được chọn rõ; không gửi vào production.
- [ ] Body và headers chỉ ràng buộc điều consumer thực sự cần.
- [ ] Fixture tạo dữ liệu độc lập và cleanup đúng phạm vi.
- [ ] Clock, ID và correlation data có thể tái lập khi cần.
- [ ] Async message được chờ bằng verifier/await có timeout hữu hạn, không dùng sleep tùy ý.
- [ ] Transaction/outbox boundary được hiểu rõ và dữ liệu đã commit khi cần.
- [ ] Destination/consumer group không gây nhiễu giữa test chạy song song.
- [ ] Generated tests được sinh, compile và thực sự chạy trong CI.
- [ ] Provider/stub artifacts chỉ publish sau khi verification đạt chính sách.
- [ ] Không nhầm SCC message verifier với Pact message verification.

**Ghi nhớ:** base class của Spring Cloud Contract message tests cung cấp Spring test context, `@AutoConfigureMessageVerifier`, fixture và trigger method; contract DSL xác định message cần phát tới đâu và có body/headers như thế nào. Generated test gọi hành vi provider thật, còn verifier quan sát message qua transport/test adapter. Giữ destination, trigger, fixture, transaction và async timeout rõ ràng giúp kiểm tra message contract đáng tin cậy, đồng thời tránh nhầm một message được tạo thủ công với bằng chứng provider thực sự phát đúng event.

