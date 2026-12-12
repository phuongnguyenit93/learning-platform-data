# Mô hình input, output và label trong hợp đồng thông điệp

Trong hệ thống hướng sự kiện, một ứng dụng thường nhận một thông điệp, xử lý nghiệp vụ rồi phát ra một thông điệp khác. Ví dụ, **order-service** nhận lệnh tạo đơn từ **orders.commands**, kiểm tra dữ liệu, lưu đơn và phát sự kiện **OrderCreated** tới **orders.events**. Contract testing cần mô tả được đầu vào kích hoạt xử lý, đầu ra được phát ra và cách nhận diện tương tác thông điệp để provider có thể được xác minh và consumer có thể kiểm tra bằng stub.

Với **Spring Cloud Contract (SCC)**, mô hình messaging DSL thường thể hiện ba thành phần quan trọng:

- **input** mô tả điều kiện đầu vào hoặc cách kích hoạt logic phát thông điệp.
- **outputMessage** mô tả thông điệp mà provider phải phát ra, gồm đích nhận, headers và body.
- **label** đặt tên định danh cho message contract để nhận diện tương tác đó trong workflow kiểm thử.

Ba thành phần này có quan hệ với nhau nhưng không thay thế nhau. Input không phải output channel; sentTo là destination của message, không phải label; label cũng không phải Kafka key, topic hay message header trừ khi ứng dụng chủ động ánh xạ nó vào các khái niệm đó.

Bài học thuộc chương **Thông điệp với Spring** trong lộ trình thực hành contract testing Java/Spring bằng **Pact, Pact Broker và Spring Cloud Contract**. Nội dung tập trung vào SCC messaging contract, cách provider test được kích hoạt, cách kiểm tra message output, cách consumer dùng message stub và cách thiết kế label ổn định để CI có thể chạy lại và truy nguyên hợp đồng.

## 1. Vì sao hợp đồng thông điệp cần input, output và label?

HTTP contract thường có một request và một response tương ứng trong cùng một trao đổi. Messaging có thể bất đồng bộ: một ứng dụng nhận command, xử lý sau đó phát event; một message có thể được retry; consumer có thể nhận cùng event nhiều lần; producer và consumer không cần chạy đồng thời.

Ví dụ nghiệp vụ:

~~~text
checkout-service
    |
    | command: CreateOrder
    v
orders.commands
    |
    v
order-service
    |
    | event: OrderCreated
    v
orders.events
    |
    v
inventory-service / notification-service
~~~

Contract cho luồng này cần trả lời ba câu hỏi:

1. **Input:** điều gì làm producer xử lý? Một method được gọi trong test hay một message được gửi vào input channel?
2. **Output:** producer phải phát message nào, tới destination nào, với headers và body ra sao?
3. **Label:** test hoặc công cụ nào dùng tên gì để nhận diện tương tác message cụ thể?

Trong Spring Cloud Contract, các phần này giúp tạo provider-side test và stub message có thể được consumer sử dụng. Contract không chỉ là một JSON mẫu; nó là mô tả của tương tác có thể được kiểm chứng.

### 1.1. Sơ đồ input → output

~~~mermaid
flowchart LR
  A["Input condition<br/>triggeredBy(...) hoặc messageFrom(...)"] --> B["Provider application logic"]
  B --> C["Output message"]
  C --> D["Destination<br/>sentTo(...)"]
  E["label"] -. "định danh contract/message" .-> C
  F["Headers + body"] --> C
~~~

Sơ đồ mô tả luồng logic. Transport thực tế có thể là Spring Integration channel, Spring Cloud Stream binding, Kafka, RabbitMQ hoặc adapter khác. Contract cần xác định đúng boundary đang được kiểm thử.

## 2. Ba khái niệm không được nhầm lẫn

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Input | Điều gì kích hoạt provider logic? | Gọi publishOrderCreated() hoặc gửi command vào orders.commands |
| Output message | Provider phải phát ra message nào? | Event JSON tới orders.events |
| Label | Định danh nào nhận diện message contract? | order-created-event |
| sentTo | Message được gửi tới destination nào? | orders.events |
| Message headers | Metadata nào đi cùng message? | contentType, eventType, correlation ID |
| Message body | Payload nghiệp vụ nào được gửi? | orderId, status, items |

Ví dụ Groovy DSL:

~~~groovy
Contract.make {
    label 'order-created-event'

    input {
        triggeredBy('publishOrderCreated()')
    }

    outputMessage {
        sentTo('orders.events')
        headers {
            header('eventType', 'OrderCreated')
            header('contentType', 'application/json')
        }
        body([
            orderId: 'ORD-42',
            status: 'CREATED'
        ])
    }
}
~~~

Đây là ví dụ minh họa cấu trúc phổ biến. API chi tiết và cách converter ánh xạ header/destination có thể phụ thuộc Spring Cloud Contract release cùng messaging integration mà dự án sử dụng.

Test gọi phương thức được khai báo trong triggeredBy; sau đó verifier quan sát message được phát ra. Message đó phải được gửi tới orders.events, có metadata và body đúng kỳ vọng. order-created-event là label định danh contract, không phải tên topic.

## 3. Mô hình input: kích hoạt producer bằng method

Một cách phổ biến trong provider messaging test là khai báo method được gọi để kích hoạt logic phát message:

~~~groovy
input {
    triggeredBy('publishOrderCreated()')
}
~~~

Trong provider base test class, method tương ứng được cung cấp:

~~~java
public abstract class OrderMessagingBase {

    @Autowired
    private OrderEventPublisher publisher;

    protected void publishOrderCreated() {
        publisher.publish(
            new OrderCreatedEvent(
                "ORD-42",
                "CREATED"
            )
        );
    }
}
~~~

Tên method trong contract cần khớp với method mà generated test có thể gọi theo quy ước của SCC. Method có thể được cung cấp trong base class hoặc lớp test phù hợp theo cấu hình plugin. Không coi triggeredBy là tên method bất kỳ được gọi mà không cần xác minh; generated test và plugin version quyết định cách method được tham chiếu.

### 3.1. Khi nào dùng triggeredBy?

Dùng triggeredBy khi:

- Provider logic được kích hoạt bởi một service method hoặc test hook.
- Muốn kiểm tra message producer mà không cần dựng broker thật.
- Đầu vào nghiệp vụ có thể được chuẩn bị trực tiếp trong test.
- Cần kiểm soát chính xác điều kiện để phát message.
- Contract tập trung vào output message được tạo bởi provider.

Cách này hữu ích cho producer contract test. Nó có thể đi qua service, publisher adapter và message channel thật trong ứng dụng test, tùy base class và test infrastructure.

### 3.2. Không để trigger method chỉ gửi một message giả

Nếu base class có method publishOrderCreated nhưng method chỉ gọi một mock publisher đã được cấu hình trả message mẫu, test có thể không kiểm tra logic producer thực. Trigger nên gọi đường xử lý có ý nghĩa với boundary đang được bảo vệ.

Có thể mock dependency bên ngoài không thuộc phạm vi, nhưng cần giữ thành phần phát message và serialization thật nếu contract muốn xác minh chúng.

## 4. Mô hình input: nhận message từ một destination

Một dạng input khác là gửi một message vào provider để kích hoạt xử lý:

~~~groovy
input {
    messageFrom('orders.commands')
    messageBody([
        orderId: 'ORD-42',
        action: 'CANCEL'
    ])
}
~~~

Cách này mô tả một message đầu vào từ destination/channel có tên orders.commands. Provider nhận message, thực hiện xử lý và có thể phát một output message khác.

~~~mermaid
sequenceDiagram
  participant T as Generated provider test
  participant I as Input destination
  participant P as Provider
  participant O as Output destination

  T->>I: Send command body
  I->>P: Deliver input message
  P->>P: Execute business logic
  P->>O: Publish output event
  T->>O: Observe output message
  T->>T: Assert headers and body
~~~

Cơ chế gửi/nhận cụ thể do SCC messaging integration và base test configuration cung cấp. Nếu contract dùng messageFrom, cần bảo đảm destination trong test khớp với input binding/channel mà provider thực sự lắng nghe.

### 4.1. triggeredBy và messageFrom là hai cách kích hoạt khác nhau

| Tiêu chí | triggeredBy | messageFrom |
|---|---|---|
| Kích hoạt | Gọi method trong test | Gửi message vào input destination |
| Boundary được kiểm tra | Method/service trigger đến output publisher | Input messaging adapter đến xử lý provider |
| Cần message input fixture | Không nhất thiết | Có |
| Có thể kiểm tra input binding | Không trực tiếp | Có, nếu test wiring đi qua binding |
| Thường dùng khi | Test output producer bằng test hook | Test xử lý message đầu vào và output phát sinh |

Không khai báo cả hai chỉ vì muốn “test đầy đủ”. Một contract nên mô tả một trigger có chủ đích. Nếu một nghiệp vụ có nhiều cách kích hoạt khác nhau, hãy tách các tương tác hoặc contract phù hợp, mỗi cái có label và expected output rõ.

### 4.2. Input body và input headers

Với message đầu vào, body thường mô tả payload command/event mà provider nhận. Nếu xử lý phụ thuộc metadata, chẳng hạn content type, event type, correlation ID hoặc tenant, contract cần mô tả header/metadata theo cú pháp được messaging DSL của release hỗ trợ.

Một dạng minh họa:

~~~groovy
input {
    messageFrom('orders.commands')
    messageBody([
        orderId: 'ORD-42',
        action: 'CANCEL'
    ])
    messageHeaders {
        header('eventType', 'CancelOrder')
        header('contentType', 'application/json')
    }
}
~~~

Tên block và API header của input cần đối chiếu phiên bản SCC/messaging adapter đang dùng. Không tự thêm property tùy ý rồi giả định converter sẽ sử dụng nó. Hãy xem generated test và message verifier để xác nhận header nào thực sự được gửi.

## 5. Mô hình outputMessage: message provider phải phát

outputMessage mô tả message được quan sát sau trigger:

~~~groovy
outputMessage {
    sentTo('orders.events')
    headers {
        header('eventType', 'OrderCreated')
        header('contentType', 'application/json')
    }
    body([
        orderId: 'ORD-42',
        status: 'CREATED'
    ])
}
~~~

Các phần chính:

- sentTo(...) xác định destination logic mà message được gửi tới.
- headers { ... } mô tả metadata cần kiểm tra.
- body(...) mô tả payload của message.
- Matching rules quy định field nào exact, field nào cần match theo type/format.

**Destination là một phần quan trọng của contract** nếu consumer được cấu hình lắng nghe một channel/topic cụ thể. Nếu producer phát đúng payload nhưng gửi sang destination sai, consumer không nhận được event. Tuy nhiên, tên logical channel trong contract cần được ánh xạ đúng với binding/topic/queue của hệ thống.

### 5.1. Output body có thể là object, JSON, XML hoặc bytes

Ví dụ body dạng map:

~~~groovy
body([
    orderId: 'ORD-42',
    status: 'CREATED',
    totalCents: 125000
])
~~~

Ví dụ body text:

~~~groovy
body('Order ORD-42 created')
~~~

Với payload binary hoặc file mẫu, cần dùng cơ chế DSL được release hỗ trợ. Đừng mặc định một body string luôn được serialize thành cùng byte sequence hoặc content type. Message converter, serializer và content-type header quyết định cách consumer diễn giải payload.

### 5.2. Output headers là metadata, không phải body fields

Ví dụ message có header eventType=OrderCreated và body có field eventType:

~~~text
Headers:
  eventType = OrderCreated

Body:
  {
    "orderId": "ORD-42",
    "status": "CREATED"
  }
~~~

Hai vị trí này khác nhau. Nếu consumer đọc event type từ header để chọn handler, contract cần kiểm tra header. Nếu consumer đọc field eventType từ JSON, cần kiểm tra body. Không chuyển một field giữa header và body mà không xem xét cách consumer định tuyến/deserialize.

## 6. Label là định danh của message contract

Một messaging contract thường có label:

~~~groovy
label 'order-created-event'
~~~

Label đặt tên cho tương tác message trong workflow contract testing. Nó giúp người đọc nhận ra message nào được mô tả và có thể được dùng bởi công cụ kiểm thử/stub để tìm hoặc kích hoạt message tương ứng.

Label nên:

- Ổn định giữa các lần chạy của cùng một contract.
- Mô tả event/interaction, không phụ thuộc dữ liệu ngẫu nhiên.
- Duy nhất trong phạm vi cần phân biệt của suite/artifact.
- Có ý nghĩa với người maintain contract.
- Không chứa secret, PII hoặc giá trị từ production.

Tên tốt:

~~~text
order-created-event
order-cancelled-event
payment-authorized-event
payment-declined-event
inventory-reservation-rejected
customer-address-updated
~~~

Tên kém:

~~~text
test1
message-20261212-101500
random-uuid-7f8a...
topic-orders
ORD-42
~~~

Tên topic-orders có thể khiến người đọc nhầm label với destination; ORD-42 gắn label với một fixture cụ thể và làm nó khó tái sử dụng. Label nên mô tả loại tương tác, còn order ID là dữ liệu trong body/provider state.

### 6.1. Label không phải destination

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Label | order-created-event | Định danh message contract |
| Destination | orders.events | Nơi message được gửi |
| Kafka key | ORD-42 | Key phân vùng/ordering theo thiết kế Kafka |
| Event type header | OrderCreated | Metadata phân loại message |
| Correlation ID | ct-run-1842 | Nối các bước trong một luồng |
| Message ID | evt-7f31 | Định danh một message instance |

Một ứng dụng có thể chọn cùng chuỗi cho label và event type vì quy ước nội bộ, nhưng hai khái niệm vẫn có vai trò riêng. Không dựa vào việc chúng tình cờ trùng nhau để suy luận semantics.

### 6.2. Label và StubTrigger

Ở phía consumer, Spring Cloud Contract Stub Runner có thể cho phép kích hoạt một message stub theo label thông qua API trigger tương ứng, thường được sử dụng dưới dạng StubTrigger/StubFinder theo phiên bản. Ý tưởng:

~~~java
@Autowired
StubTrigger stubTrigger;

@Test
void handlesOrderCreatedEvent() {
    stubTrigger.trigger("order-created-event");

    // Assert consumer đã xử lý event và cập nhật trạng thái mong đợi.
}
~~~

Đây là ví dụ minh họa cách dùng label trong messaging stub workflow. Tên API, cách inject bean và khả năng trả về kết quả phụ thuộc Stub Runner version. Đích message vẫn do mapping/binding của stub định nghĩa; gọi label không có nghĩa gửi message tới một Kafka topic cùng tên.

## 7. Kết hợp input, outputMessage và label trong một contract

Ví dụ đầy đủ: provider nhận lệnh hủy đơn và phát event xác nhận hủy.

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Cancel an order and publish a cancellation event'
    label 'order-cancelled-event'

    input {
        messageFrom('orders.commands')
        messageBody([
            orderId: 'ORD-42',
            action: 'CANCEL'
        ])
    }

    outputMessage {
        sentTo('orders.events')
        headers {
            header('eventType', 'OrderCancelled')
            header('contentType', 'application/json')
        }
        body([
            orderId: 'ORD-42',
            status: 'CANCELLED',
            reasonCode: 'CUSTOMER_REQUEST'
        ])
    }
}
~~~

Đọc contract theo thứ tự:

1. Label xác định message contract order-cancelled-event.
2. Provider nhận input message từ orders.commands.
3. Input body yêu cầu hủy đơn ORD-42.
4. Provider xử lý nghiệp vụ.
5. Provider phát output tới orders.events.
6. Output headers phân loại event và content type.
7. Output body xác nhận trạng thái CANCELLED và reason code.

Đây là một ví dụ producer contract. Generated provider test phải đưa input vào đúng test destination, rồi quan sát output. Để test có ý nghĩa, provider state/fixture phải đảm bảo order ORD-42 có thể hủy; nếu order đã shipped hoặc không tồn tại, test có thể fail do dữ liệu setup thay vì message contract.

### 7.1. Ví dụ dùng triggeredBy thay cho messageFrom

Nếu test không cần gửi command qua input channel mà muốn kích hoạt service method:

~~~groovy
Contract.make {
    description 'Publish an order-created event'
    label 'order-created-event'

    input {
        triggeredBy('publishOrderCreated()')
    }

    outputMessage {
        sentTo('orders.events')
        headers {
            header('eventType', 'OrderCreated')
        }
        body([
            orderId: 'ORD-42',
            status: 'CREATED'
        ])
    }
}
~~~

Không kết hợp cả triggeredBy và messageFrom trong một input block nếu DSL version không định nghĩa semantics rõ ràng cho trường hợp đó. Nếu cần kiểm tra command ingress và method trigger độc lập, tạo contract riêng cho mỗi boundary.

## 8. Label có cần duy nhất không?

Trong thực tế, label phải đủ duy nhất để công cụ và người đọc chọn đúng message. Nếu nhiều contract dùng cùng label, việc trigger stub có thể trở nên mơ hồ hoặc một mapping có thể ghi đè/được chọn thay vì mapping khác tùy artifact/runtime.

Một quy ước tốt có thể gồm domain + event + scenario:

~~~text
orders.order-created
orders.order-cancelled
payments.payment-authorized
payments.payment-declined
inventory.reservation-rejected
~~~

Nếu cùng event có nhiều biến thể quan trọng:

~~~text
orders.order-created.with-discount
orders.order-created.without-discount
orders.order-created.with-backorder
~~~

Chỉ tạo label riêng khi biến thể là một interaction cần kiểm tra riêng, không tạo một label mới cho từng ID ngẫu nhiên. Label là tên contract, không phải instance identifier.

### 8.1. Đổi label có thể ảnh hưởng consumer tests

Nếu consumer test gọi stubTrigger.trigger("order-created-event") mà provider đổi label thành orders.created, consumer test có thể không còn tìm thấy stub dù destination/body không đổi. Vì vậy label có thể trở thành một phần của test-facing contract interface trong repository.

Khi đổi label:

- Tìm nơi consumer test/StubTrigger sử dụng label.
- Cập nhật đồng bộ test code và artifact.
- Giữ tương thích trong giai đoạn chuyển đổi nếu nhiều consumer phụ thuộc.
- Version hóa stubs artifact mới.
- Không đổi label chỉ để đồng nhất với tên topic nếu không có lợi ích.

## 9. Headers và metadata trong input/output message

Message headers thường mang thông tin định tuyến hoặc xử lý:

| Header/metadata | Vai trò thường gặp | Có nên exact-match? |
|---|---|---|
| Content type | Xác định payload encoding/format | Exact nếu consumer cần decoder cụ thể |
| Event type | Chọn event handler | Exact khi consumer dispatch theo type |
| Correlation ID | Theo dõi một request/event chain | Type/format nếu giá trị động |
| Message ID | Nhận diện message instance | Thường không exact nếu sinh động |
| Tenant ID | Xác định tenant context | Kiểm tra đúng tenant nếu là boundary |
| Schema version | Chọn parser/compatibility | Exact nếu consumer phụ thuộc version |
| Kafka key | Partition/order semantics | Kiểm tra khi consumer phụ thuộc key |
| Timestamp | Thời điểm phát message | Format/type hoặc range theo semantics |

Contract nên chỉ kiểm tra metadata consumer/provider thực sự phụ thuộc. Nếu consumer dùng event type để dispatch, thiếu hoặc sai event type là lỗi quan trọng. Nếu correlation ID luôn thay đổi, exact-match một ID mẫu khiến test không tái lập.

### 9.1. Header và transport mapping

Tên header ở Spring message abstraction có thể được ánh xạ thành native Kafka/RabbitMQ headers hoặc transport metadata. Một header logic trong contract không nhất thiết có cùng representation ở wire protocol của mọi broker.

Ví dụ Kafka có record key, topic, partition và headers; RabbitMQ có exchange, routing key và properties. Nếu contract boundary là Spring Message channel, nó kiểm tra abstraction ở tầng ứng dụng. Nếu mục tiêu là native broker routing, cần test transport integration riêng.

## 10. Body matching: kiểu, giá trị và cấu trúc

Một output message có thể dùng body:

~~~json
{
  "eventId": "evt-7f31",
  "orderId": "ORD-42",
  "status": "CREATED",
  "totalCents": 125000,
  "createdAt": "2026-12-12T10:00:00Z"
}
~~~

Chọn matching rules theo nhu cầu:

- eventId: string/type hoặc format matcher nếu sinh động.
- orderId: string/type nếu ID thay đổi; exact nếu provider state cố định và semantics yêu cầu.
- status: exact enum nếu consumer rẽ nhánh.
- totalCents: JSON number/integer, không phải string.
- createdAt: ISO date-time format, không khóa một timestamp cụ thể nếu động.

Trong Groovy DSL, body matchers có thể được mô tả bằng JSONPath/type/regex theo SCC release. Ví dụ khái niệm:

~~~groovy
outputMessage {
    sentTo('orders.events')
    body([
        eventId: 'evt-7f31',
        orderId: 'ORD-42',
        status: 'CREATED',
        totalCents: 125000
    ])
    bodyMatchers {
        jsonPath('$.eventId', byRegex('[a-z0-9-]+'))
        jsonPath('$.totalCents', byType())
    }
}
~~~

Cú pháp và matcher hợp lệ phụ thuộc version. Xác nhận generated test/stub đang áp dụng đúng matcher và đúng hướng. Không nới matcher cho mọi field; nếu status là giá trị nghiệp vụ, vẫn cần exact expectation.

### 10.1. Missing, null và empty không giống nhau

Các body:

~~~json
{"reasonCode": null}
~~~

~~~json
{}
~~~

~~~json
{"reasonCode": ""}
~~~

khác nhau. Nếu consumer phân biệt chưa có reason, không có reason và reason rỗng, contract phải thể hiện rõ. Tương tự items là [] khác items là null và khác field items bị thiếu.

## 11. Consumer message test với Stub Runner

Provider contract có thể tạo stub artifact để consumer kiểm tra handler. Consumer thường không cần khởi động provider thật. Stub Runner tải stubs và cung cấp message trigger theo label.

Một test minh họa:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme.platform:order-service:1.8.4:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class OrderCreatedConsumerTest {

    @Autowired
    private StubTrigger stubTrigger;

    @Autowired
    private OrderProjectionRepository repository;

    @Test
    void projectsCreatedOrder() {
        stubTrigger.trigger("order-created-event");

        // Await/assert consumer đã nhận message và cập nhật projection.
    }
}
~~~

Đây là skeleton minh họa; annotation/imports và API trigger cần khớp Stub Runner version. Consumer xử lý bất đồng bộ, vì vậy assertion thường cần chờ điều kiện bằng Awaitility/Reactor Test hoặc cơ chế đồng bộ test thích hợp; không dùng sleep cố định làm synchronization.

Consumer test nên kiểm tra:

- Message được trigger từ đúng label.
- Handler nhận đúng body và metadata.
- JSON converter/serializer hoạt động.
- Consumer cập nhật state hoặc phát side effect dự kiến.
- Duplicate/retry behavior nếu đó là trách nhiệm của consumer.
- Không phụ thuộc broker production.

### 11.1. Stub Runner không kiểm tra producer implementation

Stub Runner trả message được sinh từ contract. Nếu consumer test pass, điều đó cho thấy consumer xử lý message stub; nó không chứng minh provider thật phát đúng message. Provider generated test phải chạy riêng để xác minh producer.

## 12. Provider base class và message verifier

SCC provider messaging tests cần một cơ chế gửi input hoặc trigger logic, sau đó nhận output. Base class và message verifier kết nối generated test với messaging infrastructure test.

Tùy integration, có thể sử dụng:

- Spring Integration channels.
- Spring Cloud Stream test binder.
- Message channel/test binder của framework tương ứng.
- Adapter custom được tổ chức triển khai.
- Một trigger method trong base test class.

Không nên trộn API từ các thế hệ Spring Cloud Stream khác nhau. Một số mẫu cũ dùng @EnableBinding/@StreamListener; các dòng hiện đại có functional bean model và binding configuration khác. Chọn test harness phù hợp phiên bản Spring Cloud Stream của ứng dụng.

### 12.1. Trigger method trong base class

Một ví dụ:

~~~java
@SpringBootTest
public abstract class OrderMessagingBase {

    @Autowired
    private OrderCommandService commandService;

    protected void publishOrderCreated() {
        commandService.publishCreatedEvent("ORD-42");
    }
}
~~~

Contract triggeredBy('publishOrderCreated()') cần gọi đúng hook này theo generated test convention. Method phải chuẩn bị điều kiện và gọi đường code production mà test muốn bảo vệ.

### 12.2. Input destination trong test

Với contract dùng messageFrom('orders.commands'), test infrastructure cần bind input destination và đưa message tới đúng handler. Nếu app binding tên orderCommands-in-0 nhưng contract dùng orders.commands, cần một ánh xạ có chủ đích trong test config. Không đổi label để chữa lỗi binding; label và destination có vai trò khác nhau.

## 13. Asynchronous timing và message observation

Message không nhất thiết xuất hiện ngay sau trigger. Một producer có thể dùng executor, scheduler, transactional outbox hoặc broker async publish. Provider test phải đợi output với timeout hợp lý.

Những điểm cần kiểm soát:

- Test bắt đầu observe output trước hoặc đúng lúc trigger.
- Timeout đủ cho test environment nhưng không che lỗi mất message.
- Correlation ID hoặc message key giúp xác định đúng output.
- Không nhận nhầm message tồn từ interaction trước.
- Test queue/channel được reset hoặc namespace riêng.
- Nếu dùng transaction, message publish timing/after-commit được xử lý đúng.

Không dùng Thread.sleep(5000) như giải pháp mặc định. Chờ message theo điều kiện với deadline và diagnostics rõ ràng sẽ ổn định hơn.

### 13.1. Duplicate delivery

Broker có thể giao message nhiều lần. Một output contract thường kiểm tra message được phát ra theo tương tác cụ thể; nó không tự chứng minh consumer idempotent. Nếu duplicate handling là yêu cầu, cần contract/test case riêng thể hiện message ID, deduplication key và kết quả xử lý lặp.

## 14. Provider state và input data

Nếu input là command CANCEL cho order ORD-42, provider cần có order ở trạng thái có thể hủy. State có thể được chuẩn bị bằng fixture hoặc method setup theo test convention.

Ví dụ:

~~~java
void prepareCancellableOrder() {
    repository.save(
        OrderEntity.cancellable("ORD-42")
    );
}
~~~

Một provider messaging test tốt:

- Dùng synthetic ID.
- Chuẩn bị state độc lập cho từng interaction.
- Không đọc database staging/production.
- Có thể chạy lại và chạy song song.
- Commit fixture trước khi message consumer thread đọc.
- Cleanup đúng namespace.
- Ghi rõ state/seed khi điều tra failure.

Không để contract test phụ thuộc một command trước đó đã chạy. Mỗi interaction phải tạo đủ tiền điều kiện hoặc sử dụng immutable seed trong test database riêng.

## 15. Message content type và serialization

Message body trong code có thể là Java object, nhưng contract thường mô tả **nội dung đã được serialize qua messaging boundary**. Cần xác định consumer nhận:

- JSON bytes/string?
- Avro/Protobuf payload?
- CloudEvents envelope?
- Spring Message có payload object cùng headers?
- Text/plain?
- Binary document?

Content type/schema metadata ảnh hưởng converter. Ví dụ JSON:

~~~text
contentType = application/json
payload = UTF-8 bytes representing JSON object
~~~

Nếu producer gửi object Java qua channel nhưng converter serializes thành JSON, contract test cần đi qua serializer/converter thực tế nếu mục tiêu là bảo vệ wire format. Nếu test chỉ observe object trước serialization, nó không chứng minh bytes/headers trên broker đúng.

### 15.1. Schema version

Nếu event có schemaVersion=2, consumer có thể chọn parser hoặc compatibility path. Contract nên kiểm tra version khi consumer phụ thuộc nó. Không exact-match schema version nếu đó chỉ là metadata không ảnh hưởng consumer và có thể tăng tương thích; quyết định theo semantics.

## 16. Label và event versioning

Label thường nên ổn định theo loại tương tác. Event schema version nên được mô tả trong body/header riêng nếu ứng dụng cần. Ví dụ:

~~~groovy
label 'order-created-event'

outputMessage {
    sentTo('orders.events')
    headers {
        header('eventType', 'OrderCreated')
        header('schemaVersion', '2')
    }
    body([
        orderId: 'ORD-42',
        status: 'CREATED'
    ])
}
~~~

Ở đây:

- Label order-created-event nhận diện interaction trong test workflow.
- Header eventType phân loại event.
- Header schemaVersion chỉ ra schema version.
- sentTo xác định destination.

Không đổi label thành order-created-v2 chỉ vì schema version tăng nếu label vẫn biểu diễn cùng interaction và công cụ workflow có thể giữ ổn định. Ngược lại, nếu hai event contract thực sự là hai tương tác khác nhau, label riêng giúp trigger đúng stub. Hãy thống nhất quy ước với consumer test owners.

## 17. Một output hay nhiều output?

Một input có thể tạo một hoặc nhiều event. Nhưng một contract message thường cần có cách xác định rõ output nào đang được kiểm tra. Nếu nghiệp vụ phát OrderCreated và InventoryReservationRequested, cân nhắc các contract riêng hoặc cấu trúc mà SCC version hỗ trợ để mô tả từng output.

~~~mermaid
flowchart TD
  I["CreateOrder input"] --> P["order-service"]
  P --> O1["OrderCreated"]
  P --> O2["InventoryReservationRequested"]
  O1 --> C1["checkout projection"]
  O2 --> C2["inventory-service"]
~~~

Không giả định một outputMessage block tự kiểm tra toàn bộ side effects của service. Xác định từng destination, message body và label; generated tests cần quan sát đúng message. Nếu thứ tự phát event là yêu cầu nghiệp vụ, phải kiểm tra thứ tự bằng test phù hợp; chỉ có hai contract output riêng không tự đảm bảo ordering.

## 18. So sánh Spring Cloud Contract và Pact messaging

Pact cũng hỗ trợ asynchronous message contracts, nhưng mô hình và tooling khác SCC DSL.

| Khía cạnh | Spring Cloud Contract messaging | Pact messaging |
|---|---|---|
| Contract source | Groovy/YAML DSL | Consumer test tạo message pact |
| Input/trigger | triggeredBy hoặc messageFrom trong SCC DSL | Consumer/provider message interaction và provider states theo Pact implementation |
| Output | outputMessage với destination, headers, body | Message contents và metadata |
| Label | SCC message contract identifier/trigger label | Không dùng cùng khái niệm SCC label |
| Provider verification | Generated tests + messaging verifier | Pact message provider verification |
| Consumer stub | Stub Runner và message trigger | Pact message consumer test/mock message |
| Artifact store | Maven stubs artifact/repository theo workflow | Pact Broker |
| Version compatibility | CI governance cho artifact | Broker verification matrix và can-i-deploy theo workflow Pact |

Không lấy cú pháp input/outputMessage/label của SCC rồi dùng trong Pact DSL. Cũng không giả định Pact Broker hiểu label hoặc WireMock mapping của SCC. Nếu tổ chức sử dụng cả hai, quản lý source, artifact, version và verification result riêng.

### 18.1. Khi chọn công cụ

- Chọn SCC khi Spring ecosystem đã quản lý contract DSL, generated tests và stubs JAR theo Maven/Gradle.
- Chọn Pact khi consumer-driven interactions và Broker matrix/branch/deployment workflow là trọng tâm.
- Có thể dùng cả hai nếu có lý do kiến trúc, nhưng tránh tạo hai nguồn contract mâu thuẫn cho cùng message boundary.

## 19. Troubleshooting input/output/label

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Generated test không gọi trigger method | Tên triggeredBy sai hoặc base class không có method | Generated source, package, method visibility |
| Input message không tới handler | messageFrom destination sai hoặc test binding chưa nối | Binding name, test binder, message verifier |
| Output không được nhận | sentTo sai hoặc listener observe nhầm channel | Destination mapping và verifier config |
| Label trigger không tìm thấy stub | Label trong test khác label contract | Stub artifact/version và label string |
| Output body đúng nhưng header sai | Header mapping/converter không truyền metadata | Raw message headers và native broker mapping |
| JSON object bị thành string | Content type/converter không đúng | Serializer, contentType và payload bytes |
| Provider test pass nhưng consumer không nhận | Stub/consumer binding khác destination | Consumer binding và stub message setup |
| Consumer stub test pass nhưng provider test fail | Stub mô tả kỳ vọng, implementation chưa đáp ứng | Provider generated test report |
| Test flaky | Async timeout, message cũ, shared channel | Unique correlation ID, namespace, cleanup |
| Message xuất hiện hai lần | Retry/redelivery hoặc listener side effect | Delivery count, idempotency key |
| Input và output bị nhầm | Contract DSL block/destination đặt sai | Đọc contract theo trigger → output |
| Label bị dùng như topic | Nhầm identifier với transport destination | Tách label và sentTo |
| CI không sinh messaging tests | Plugin/config/test dependency không đúng | Contract discovery, generated source, test count |
| Một số header mất khi chạy broker | Native header mapper hoặc content type conversion | Integration-specific header mapping |

### 19.1. Quy trình chẩn đoán

1. Xác định contract label và đúng artifact/version.
2. Đọc input: method trigger hay message destination?
3. Xác nhận trigger thực sự được thực thi hoặc input message đã được gửi.
4. Xác nhận provider state/fixture tạo đúng điều kiện.
5. Đọc outputMessage.sentTo: destination nào phải nhận message?
6. Quan sát output bằng verifier tại đúng channel.
7. So sánh headers/metadata riêng với body.
8. Kiểm tra JSON token type, content type và serializer.
9. Kiểm tra timeout, duplicate delivery và stale messages.
10. Chạy lại đúng test/version; không nới contract chỉ để che sai binding.

## 20. Thiết kế label, input và output để CI chạy ổn định

Một contract tốt có các đặc điểm:

- Label mô tả event/interaction, ổn định và duy nhất trong phạm vi cần.
- Input trigger thể hiện đúng boundary muốn kiểm tra.
- Output destination ánh xạ được tới binding/channel thật.
- Headers được kiểm tra khi consumer phụ thuộc.
- Body chứa synthetic data và đúng wire type.
- Dynamic IDs/timestamps dùng matcher thích hợp.
- Provider state tự chuẩn bị fixture.
- Async output có timeout và correlation ID.
- Không dùng broker production trong contract test.
- Artifact/version có thể truy nguyên về commit.
- Consumer và provider tests chạy độc lập, không dựa thứ tự.
- Reports ghi label, destination, provider version và mismatch.

### 20.1. Naming convention gợi ý

~~~text
label:
  <domain>-<event>-<scenario>

destination:
  <domain>.<message-kind>

eventType header:
  <PascalCaseEventName>

schemaVersion header:
  <integer or version string>

correlationId:
  <unique test-run identifier>
~~~

Ví dụ:

~~~text
label: orders-order-created
destination: orders.events
eventType: OrderCreated
schemaVersion: 2
correlationId: ct-run-1842
~~~

Quy ước này chỉ là gợi ý; tổ chức cần thống nhất cách đặt tên và tránh dùng một field cho nhiều semantics.

## 21. Bài tập thực hành

### Bài tập A — Command input và event output

Một order-service nhận command hủy đơn và phát event xác nhận.

Yêu cầu:

1. Đặt label order-cancelled-event.
2. Mô tả input từ orders.commands.
3. Body input có orderId và action.
4. Output gửi tới orders.events.
5. Output header có event type và content type.
6. Output body có order ID, status và reason code.
7. Viết provider fixture cho order có thể hủy.
8. Xác định generated test sẽ gửi input và quan sát output ra sao.

Giải thích vì sao label không phải destination và vì sao chỉ kiểm tra body chưa đủ nếu consumer định tuyến theo header.

### Bài tập B — Method trigger

Một service có method publishOrderCreated() phát event sau khi tạo đơn.

Yêu cầu:

1. Dùng triggeredBy trong input.
2. Đặt label ổn định.
3. Khai báo output destination và body.
4. Đặt method trong provider base class theo convention SCC.
5. Bảo đảm method gọi publisher thật của ứng dụng test.
6. Kiểm tra output qua messaging verifier.
7. Phân biệt test này với test nhận command qua input channel.

### Bài tập C — Consumer Stub Runner

Một consumer inventory-service xử lý OrderCreated.

Yêu cầu:

1. Tải stubs artifact đúng version.
2. Trigger message theo label.
3. Kiểm tra consumer handler cập nhật reservation/projection.
4. Dùng synthetic order ID.
5. Chờ kết quả async theo điều kiện, không sleep cố định.
6. Kiểm tra eventType/contentType và body.
7. Chạy test không kết nối Kafka production.

### Bài tập D — Chẩn đoán không nhận được message

Provider test báo output timeout. Hãy kiểm tra theo thứ tự:

- Trigger method có được gọi không?
- Input message có vào đúng destination không?
- Provider state có cho phép logic phát event không?
- Publisher có gửi tới destination khớp sentTo không?
- Test verifier có observe đúng channel không?
- Async executor có hoàn tất trước timeout không?
- Message có bị consume bởi một listener khác hoặc bị cleanup sớm không?
- Header/content type có làm message converter reject payload không?

Không tăng timeout ngay khi chưa biết message bị mất ở bước nào.

## 22. Checklist review messaging contract

### Input
- [ ] Chọn rõ triggeredBy hoặc messageFrom.
- [ ] Trigger method có tồn tại và được generated test gọi đúng.
- [ ] Input destination khớp binding/channel của provider.
- [ ] Input body đúng JSON type và schema.
- [ ] Input headers/metadata được khai báo khi nghiệp vụ cần.
- [ ] Fixture/provider state độc lập và synthetic.

### Output
- [ ] outputMessage mô tả đúng message producer phát.
- [ ] sentTo là destination logic đúng, không nhầm với label.
- [ ] Headers và body được kiểm tra riêng.
- [ ] Content type/serialization đúng wire format.
- [ ] Body matcher bảo vệ đúng type, enum và field consumer dùng.
- [ ] Async output có timeout và correlation strategy rõ.

### Label và lifecycle
- [ ] Label ổn định, có nghĩa và không gắn với ID ngẫu nhiên.
- [ ] Label không chứa secret/PII.
- [ ] Consumer Stub Runner trigger đúng label và artifact version.
- [ ] Đổi label có kế hoạch cập nhật consumer tests.
- [ ] Provider generated tests thực sự chạy.
- [ ] Consumer tests không bị nhầm với provider verification.
- [ ] CI lưu report, contract revision, artifact version và mismatch.
- [ ] Không dùng broker/topic production hoặc dữ liệu production.
- [ ] Pact workflow và SCC workflow được phân biệt đúng nếu cùng tồn tại.

## 23. Tài liệu tham khảo theo phiên bản

- [Spring Cloud Contract — Messaging](https://docs.spring.io/spring-cloud-contract/reference/project-features-messaging.html)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)
- [Spring Cloud Stream — Testing](https://docs.spring.io/spring-cloud-stream/reference/spring-cloud-stream/spring_integration_test_binder.html)
- [Spring Integration — Message channels](https://docs.spring.io/spring-integration/reference/channel.html)
- [Pact — Message testing](https://docs.pact.io/getting_started/how_pact_works)
- [Pact JVM — Message provider](https://docs.pact.io/implementation_guides/jvm/provider)

Tên DSL method, message verifier API, Stub Runner trigger API và binding configuration phụ thuộc **Spring Cloud Contract, Spring Cloud Stream, Spring Integration, Stub Runner và Pact versions**. Đối chiếu tài liệu đúng release và generated test source của dự án trước khi áp dụng ví dụ.

---

**Kết luận:** Trong Spring Cloud Contract messaging DSL, input mô tả cách provider được kích hoạt, outputMessage mô tả message provider phải phát, còn label định danh tương tác để test/stub tham chiếu. sentTo xác định destination; headers và body xác định metadata cùng payload. Khi phân biệt đúng các vai trò này, tạo fixture độc lập, kiểm tra serialization và asynchronous delivery, rồi chạy provider verification cùng consumer Stub Runner tests theo version bất biến, nhóm Java/Spring có thể bảo vệ event contract rõ ràng và truy nguyên được trong CI/CD.

