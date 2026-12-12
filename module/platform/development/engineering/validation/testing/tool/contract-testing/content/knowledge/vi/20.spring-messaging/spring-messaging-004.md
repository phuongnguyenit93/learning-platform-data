# Khai báo destination, header và payload

## 1. Mục tiêu và bối cảnh

Một hệ thống Spring không chỉ trao đổi dữ liệu qua HTTP. Các service còn gửi và nhận thông điệp qua Kafka, RabbitMQ hoặc broker tương thích JMS. Ví dụ checkout-service phát sự kiện OrderCreated, inventory-service nhận ReservationRequested, còn notification-service nhận thông tin để gửi email. Những service này có thể được triển khai và phát hành độc lập; vì vậy một thay đổi destination, header hoặc payload có thể làm hỏng tích hợp dù không có HTTP request nào thất bại.

Trong contract testing cho messaging, cần mô tả rõ ba thành phần:

- **Destination:** thông điệp được gửi tới logical channel/topic/queue nào.
- **Headers:** metadata đi cùng thông điệp, ví dụ content type, event type, schema version, correlation ID hoặc partition key.
- **Payload:** nội dung nghiệp vụ mà producer gửi và consumer phải đọc được.

Nếu chỉ kiểm tra payload mà bỏ qua destination, producer có thể gửi đúng JSON tới sai topic. Nếu chỉ kiểm tra destination mà không kiểm tra headers, consumer có thể không phân biệt được loại event hoặc không deserialize đúng content type. Nếu chỉ kiểm tra headers mà payload sai cấu trúc, consumer vẫn có thể lỗi khi xử lý.

Bài thuộc chương **Thông điệp với Spring** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interaction đến provider verification, sinh stub, cô lập dữ liệu, quản lý phiên bản hợp đồng và kết nối CI/CD.

Trọng tâm của bài là cách khai báo message contract bằng **Spring Cloud Contract (SCC) messaging DSL**, cách ánh xạ destination với Spring Cloud Stream/Kafka/Rabbit, và cách mô tả header cùng payload để kiểm thử producer/consumer. Bài có đối chiếu Pact message testing để phân biệt hai mô hình.

Sau bài học, bạn có thể:

1. Phân biệt destination, binding name, broker address và consumer group.
2. Khai báo destination cùng header/payload trong SCC messaging DSL.
3. Phân biệt producer contract dùng outputMessage/sentTo với consumer contract dùng input/messageFrom.
4. Thiết kế header có ý nghĩa và tránh đưa metadata transport không cần thiết vào contract.
5. Mô tả payload JSON có object, array, field bắt buộc và dữ liệu tùy chọn.
6. Ánh xạ destination với Spring Cloud Stream functional bindings.
7. Xác minh producer gửi đúng message và consumer xử lý message đúng cách.
8. Tổ chức test data, versioning và CI để tránh message contract bị lệch giữa các service.

## 2. Cấu trúc của một message contract

Một message trên broker thường có thể hình dung:

~~~text
Message
  |
  +-- Destination / topic / queue
  |
  +-- Headers / metadata
  |      +-- content type
  |      +-- event type
  |      +-- schema version
  |      +-- correlation id
  |      +-- transport-specific metadata
  |
  +-- Payload / body
         +-- event id
         +-- aggregate id
         +-- occurred at
         +-- business data
~~~

Ví dụ producer gửi sự kiện:

~~~text
Destination: orders.v1
Headers:
  contentType: application/json
  eventType: OrderCreated
  schemaVersion: 1
  correlationId: corr-1001
Payload:
  eventId: evt-1001
  orderId: ORD-1001
  status: CREATED
~~~

Contract nên tập trung vào những phần consumer thực sự dựa vào. Broker-specific delivery tag, offset, redelivery count hoặc connection metadata thường không phải business contract, trừ khi consumer code trực tiếp sử dụng chúng và nhóm chủ động cam kết hành vi đó.

## 3. Destination, binding name và broker address là ba khái niệm khác nhau

Các thuật ngữ thường bị dùng lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Destination** | Logical destination của message trong contract/messaging integration | orders.v1 |
| **Spring Cloud Stream binding name** | Tên binding mà function/consumer bean sử dụng | orderCreated-out-0 |
| **Broker resource** | Topic/queue/exchange thực tế do broker quản lý | Kafka topic orders.v1 |
| **Broker address** | Địa chỉ máy chủ/cluster | kafka.internal:9092 |
| **Consumer group** | Nhóm consumer cùng chia sẻ việc đọc partition/message | checkout-projection |

Ví dụ cấu hình Spring Cloud Stream:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        orderCreated-out-0:
          destination: orders.v1
        orderCreated-in-0:
          destination: orders.v1
          group: checkout-projection
~~~

Trong ví dụ:

- orderCreated-out-0 và orderCreated-in-0 là binding names.
- orders.v1 là destination được ánh xạ tới topic/queue theo binder.
- checkout-projection là consumer group.
- Địa chỉ Kafka broker được cấu hình ở một phần khác, thường theo môi trường.

Nếu contract nói destination orders.v1 thì không nên thay bằng kafka.internal:9092. Broker address là hạ tầng kết nối, không phải tên logical message destination.

### Vì sao consumer group thường không phải destination?

Một Kafka topic có thể có nhiều consumer groups độc lập. checkout-projection và reporting-projection có thể cùng đọc orders.v1 nhưng có offset/lifecycle riêng. Nếu gộp group vào tên destination, contract dễ gắn chặt với một topology triển khai cụ thể và không phản ánh đúng topic mà producer gửi.

Tuy nhiên, nếu consumer group hoặc routing key là một phần của hành vi được cam kết, hãy kiểm thử nó ở đúng tầng adapter/configuration. Không tự coi mọi metadata của broker đều nằm trong message contract.

## 4. Producer contract trong Spring Cloud Contract: outputMessage và sentTo

Với producer, SCC messaging DSL thường mô tả message được phát ra bằng khối outputMessage. Destination được khai báo bằng sentTo, còn header và body mô tả message được gửi.

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    label "order_created"
    input {
        triggeredBy("publishOrderCreated()")
    }
    outputMessage {
        sentTo("orders.v1")
        headers {
            header("contentType", applicationJson())
            header("eventType", "OrderCreated")
            header("schemaVersion", "1")
        }
        body(
            eventId: "evt-1001",
            orderId: "ORD-1001",
            status: "CREATED"
        )
    }
}
~~~

Ý nghĩa:

- **label** nhận diện message scenario trong contract.
- **triggeredBy** chỉ ra hành động test cần gọi để kích hoạt producer.
- **sentTo** mô tả destination mà producer phải gửi tới.
- **headers** mô tả metadata được mong đợi.
- **body** mô tả payload.

Generated producer test cần một base class hoặc test configuration để thực thi phương thức publishOrderCreated() và quan sát message được phát. Contract không tự tạo business event trong application; nó mô tả hành vi cần xác minh.

Tên label và cách viết message contract cần theo phiên bản Spring Cloud Contract đang được dự án sử dụng. Cú pháp trên minh họa Groovy messaging DSL phổ biến; đồng bộ plugin, test framework và messaging integration theo Spring Cloud release train.

## 5. Destination trong producer contract phải khớp nơi producer gửi

Giả sử producer code:

~~~java
public class OrderEventPublisher {
    private final StreamBridge streamBridge;

    public OrderEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(OrderCreated event) {
        streamBridge.send("orderCreated-out-0", event);
    }
}
~~~

Binding được cấu hình:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        orderCreated-out-0:
          destination: orders.v1
~~~

Trong contract, sentTo("orders.v1") mô tả destination của message. Producer code gửi qua binding name orderCreated-out-0, còn binding ánh xạ sang orders.v1.

Đây là lý do không nên thay sentTo("orders.v1") bằng sentTo("orderCreated-out-0") chỉ vì đó là tên xuất hiện trong Java code. Destination và binding name có thể trùng nhau trong cấu hình đơn giản, nhưng không phải cùng một khái niệm.

Với adapter hoặc binder khác, cách quan sát destination có thể khác. Cần cấu hình message verifier để kiểm tra đúng logical destination mà integration layer sử dụng.

## 6. Consumer contract trong Spring Cloud Contract: input và messageFrom

Ở phía consumer, contract mô tả message mà consumer nhận từ destination và shape mà consumer cần xử lý. SCC DSL có thể dùng khối input với messageFrom, messageHeaders và messageBody.

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    label "order_created_received"
    input {
        messageFrom("orders.v1")
        messageHeaders {
            header("contentType", applicationJson())
            header("eventType", "OrderCreated")
            header("schemaVersion", "1")
        }
        messageBody(
            eventId: "evt-1001",
            orderId: "ORD-1001",
            status: "CREATED"
        )
    }
}
~~~

Đọc contract theo chiều consumer:

- Consumer nhận message từ logical destination orders.v1.
- Header xác định content type, loại event và schema version.
- Payload có eventId, orderId và status.

Một consumer contract không nên khai báo field mà consumer không đọc hoặc không có lý do để phụ thuộc. Nếu consumer chỉ cần orderId và status, không cần khóa mọi trường telemetry nội bộ của producer.

## 7. Producer và consumer DSL không phải hai cách viết thay thế tùy ý

| Mục đích | Producer contract | Consumer contract |
| --- | --- | --- |
| Hành vi | Producer phát message | Consumer nhận và xử lý message |
| Khối DSL thường dùng | outputMessage | input |
| Destination | sentTo(...) | messageFrom(...) |
| Headers | headers { ... } | messageHeaders { ... } |
| Payload | body(...) | messageBody(...) |
| Kích hoạt test | triggeredBy(...) hoặc base test setup | Message được cung cấp vào consumer adapter/test |
| Điều cần xác minh | Producer phát đúng message | Consumer xử lý đúng message đã nhận |

Đừng viết sentTo trong consumer contract chỉ vì consumer gửi message tới một hàm listener. Consumer nhận message từ destination; producer gửi message tới destination.

Một ứng dụng có thể vừa producer vừa consumer. Ví dụ order-service phát OrderCreated và nhận PaymentAuthorized. Khi đó cần các contract scenario riêng cho hai chiều, với destination/header/payload đúng theo từng message type.

## 8. Khai báo headers trong DSL

Header là metadata đi kèm message. Một event JSON có thể có:

~~~text
contentType: application/json
eventType: OrderCreated
schemaVersion: 1
correlationId: corr-1001
~~~

Ví dụ SCC:

~~~groovy
headers {
    header("contentType", applicationJson())
    header("eventType", "OrderCreated")
    header("schemaVersion", "1")
    header("correlationId", "corr-1001")
}
~~~

Header name và type phải khớp với cách message verifier/binder chuyển đổi metadata. Với một số transport, header value có thể được encode thành byte array hoặc string; không nên giả định mọi header đều được broker lưu dưới dạng Java String.

### Những header có thể có ý nghĩa contract

| Header | Khi nào consumer cần | Ví dụ |
| --- | --- | --- |
| contentType | Chọn serializer/deserializer hoặc converter | application/json |
| eventType | Dispatch tới handler phù hợp | OrderCreated |
| schemaVersion | Chọn schema/compatibility logic | 1 |
| correlationId | Theo dõi một flow qua nhiều service | corr-1001 |
| tenantId | Chọn phạm vi tenant nếu đây là routing/security contract | tenant-a |
| partitionKey | Yêu cầu ordering theo aggregate trên Kafka | order-1001 |
| traceparent | Tracing context nếu consumer propagate/inspect | W3C trace context |

Không phải tất cả header trên đều phải được đưa vào contract. Chỉ khóa những header có ý nghĩa quan sát được hoặc ảnh hưởng behavior của consumer.

## 9. contentType và cách deserialize payload

Với payload JSON, content type thường được thể hiện là application/json. Nếu header sai hoặc thiếu, consumer có thể không chọn JSON converter, nhận byte[] thay vì DTO, cố parse bằng serializer khác, bỏ qua message hoặc chuyển sang error handler/dead-letter flow tùy cấu hình.

~~~groovy
headers {
    header("contentType", applicationJson())
}
~~~

Consumer Spring Cloud Stream có thể khai báo function nhận object đã deserialize:

~~~java
@Bean
Consumer<OrderCreated> orderCreatedConsumer(OrderProjection projection) {
    return event -> projection.apply(event);
}
~~~

Kiểu Java được inject phụ thuộc content type, binder/converter và cấu hình. Contract nên bảo vệ message format ở boundary; test consumer nên xác minh message được chuyển thành kiểu dữ liệu đúng trong application.

### JSON payload không phải Java object trong broker

Trong nhiều transport, message body thực tế là bytes. DSL body mô tả payload logic (ví dụ JSON object); converter sẽ serialize/deserialize. Một test chỉ gọi trực tiếp Consumer.accept(new OrderCreated(...)) bỏ qua header contentType và serialization boundary. Nếu mục tiêu là message contract, phải có test qua messaging adapter/converter hoặc cơ chế message verification phù hợp.

## 10. Header nghiệp vụ và header transport

Nên phân biệt:

**Header nghiệp vụ hoặc integration metadata**

- eventType;
- schemaVersion;
- correlationId;
- tenantId nếu là một phần routing/authorization semantics;
- partition key nếu ordering theo aggregate được cam kết.

**Header/metadata do transport quản lý**

- Kafka offset;
- partition assignment;
- broker delivery tag;
- redelivery counter;
- consumer group generation;
- connection/session metadata.

Consumer thường không nên phụ thuộc vào giá trị offset cụ thể hay delivery tag cụ thể. Chúng thay đổi theo môi trường và cách broker vận hành. Nếu consumer cần retry count hoặc dead-letter metadata, hãy xác định rõ đó là behavior của transport adapter và test ở tầng phù hợp.

Không biến mọi header quan sát được trong một lần chạy local thành contract bắt buộc. Điều đó làm consumer bị khóa vào broker implementation.

## 11. Header tùy chọn và header bắt buộc

Giả sử correlationId có thể vắng mặt khi message được tạo từ một batch import, nhưng eventType và contentType luôn bắt buộc.

| Header | Bắt buộc? | Lý do |
| --- | --- | --- |
| contentType | Có | Consumer cần deserialize payload. |
| eventType | Có | Consumer dispatch đúng handler. |
| schemaVersion | Có | Consumer xác định schema. |
| correlationId | Tùy luồng | Chỉ có khi message thuộc request/trace flow. |

Không nên chỉ tạo một example có đủ mọi header rồi kết luận correlationId luôn bắt buộc. Cần xác định behavior consumer khi header vắng mặt.

Với SCC, có thể mô tả matcher hoặc tạo scenario riêng tùy DSL/version và khả năng message verifier. Nếu header tùy chọn tạo ra behavior khác (ví dụ consumer tạo correlation context mới), viết interaction/test riêng để bảo vệ nhánh đó.

### Không gửi credentials trong headers của contract example

Không đưa token, API key, cookie session hoặc thông tin cá nhân vào fixture/contract artifact. Nếu một transport cần auth metadata, dùng test credentials giả lập và cơ chế secret phù hợp. Contract chỉ cần mô tả header an toàn mà consumer thực sự phải đọc.

## 12. Khai báo payload object và field lồng nhau

Một OrderCreated event:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "occurredAt": "2026-12-12T10:30:00Z",
  "status": "CREATED",
  "customer": {
    "customerId": "CUS-10"
  },
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2
    }
  ]
}
~~~

SCC message body:

~~~groovy
body(
    eventId: "evt-1001",
    orderId: "ORD-1001",
    occurredAt: "2026-12-12T10:30:00Z",
    status: "CREATED",
    customer: [
        customerId: "CUS-10"
    ],
    items: [
        [
            sku: "SKU-123",
            quantity: 2
        ]
    ]
)
~~~

Trong Groovy DSL:

- Map đại diện object JSON.
- List đại diện array JSON.
- Map lồng trong map đại diện nested object.
- Map nằm trong list đại diện object element.

Không nhầm items: [sku: "SKU-123"] (object) với items: [[sku: "SKU-123"]] (array chứa object). Một thay đổi kiểu này có thể làm consumer deserializer lỗi dù message vẫn tới đúng destination.

## 13. Payload event nên chứa dữ liệu nghiệp vụ cần thiết

| Field | Mục đích | Có phải luôn bắt buộc? |
| --- | --- | --- |
| eventId | Deduplication/idempotency | Thường cần nếu consumer xử lý trùng |
| orderId | Aggregate identity | Có nếu event thuộc order |
| occurredAt | Thời điểm nghiệp vụ | Tùy event semantics |
| eventType | Loại event | Có thể đặt ở header hoặc payload theo convention |
| schemaVersion | Version schema | Có thể đặt ở header hoặc payload; chọn một quy ước rõ |
| status | Trạng thái nghiệp vụ | Chỉ có nếu event định nghĩa trạng thái |
| items | Chi tiết line items | Có nếu event cần dữ liệu dòng |

Không nhân đôi cùng một metadata ở cả header và payload nếu không có quy tắc đồng bộ rõ. Ví dụ eventType ở header là OrderCreated nhưng payload.type là PaymentAuthorized sẽ khiến consumer không biết nguồn nào có thẩm quyền.

### Event envelope và business payload

Một số tổ chức dùng envelope:

~~~json
{
  "id": "evt-1001",
  "type": "OrderCreated",
  "specversion": "1.0",
  "source": "/orders",
  "time": "2026-12-12T10:30:00Z",
  "data": {
    "orderId": "ORD-1001",
    "status": "CREATED"
  }
}
~~~

Đây là kiểu envelope theo phong cách CloudEvents. Nếu dùng CloudEvents, cần quyết định attributes nào nằm trong message headers và attributes nào nằm trong payload theo binding/format đã chọn. Không trộn hai encoding modes một cách tùy tiện.

## 14. Schema version trong header và payload

Giả sử producer phát:

~~~text
eventType: OrderCreated
schemaVersion: 1
~~~

Payload v1:

~~~json
{
  "orderId": "ORD-1001",
  "status": "CREATED"
}
~~~

Payload v2 thêm customerSegment:

~~~json
{
  "orderId": "ORD-1001",
  "status": "CREATED",
  "customerSegment": "BUSINESS"
}
~~~

Consumer có thể chấp nhận field mới nếu JSON deserializer bỏ qua unknown properties, chọn handler/DTO theo schemaVersion, từ chối version không hỗ trợ hoặc đưa message không hợp lệ sang error/DLQ path.

Contract cần mô tả policy được cam kết, không chỉ đặt schemaVersion=1 trong example. Nếu consumer phải hỗ trợ cả v1 và v2, hãy tạo contract cases tương ứng hoặc matcher phù hợp. Đổi schemaVersion mà không đổi payload semantics cũng cần xem xét consumer routing logic.

## 15. Ví dụ hoàn chỉnh: producer phát OrderCreated

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    label "order_created_v1"
    input {
        triggeredBy("publishOrderCreated()")
    }
    outputMessage {
        sentTo("orders.v1")
        headers {
            header("contentType", applicationJson())
            header("eventType", "OrderCreated")
            header("schemaVersion", "1")
            header("correlationId", "corr-1001")
        }
        body(
            eventId: "evt-1001",
            orderId: "ORD-1001",
            status: "CREATED",
            items: [
                [
                    sku: "SKU-123",
                    quantity: 2
                ]
            ]
        )
    }
}
~~~

Base class có thể cung cấp trigger:

~~~java
public class OrderMessagingBase {
    @Autowired
    OrderEventPublisher publisher;

    public void publishOrderCreated() {
        publisher.publish(new OrderCreated(
            "evt-1001",
            "ORD-1001",
            "CREATED",
            List.of(new OrderItem("SKU-123", 2))
        ));
    }
}
~~~

Base class trên chỉ là ví dụ. Cách cấu hình message verifier, output channel và binder test support phụ thuộc adapter messaging của dự án. Điều cần giữ là generated test kích hoạt đúng producer code và quan sát message trên destination đã khai báo.

### Những gì producer test cần xác minh

1. Producer được kích hoạt đúng một lần theo scenario.
2. Message đi tới destination orders.v1.
3. Header contentType/eventType/schemaVersion đúng.
4. Payload có eventId, orderId, status và items đúng shape.
5. Giá trị động được matcher theo format/semantics thay vì khóa cứng nếu không cần equality.
6. Test không gửi nhầm tới broker thật hoặc destination khác.

## 16. Ví dụ consumer nhận OrderCreated

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    label "checkout_receives_order_created"
    input {
        messageFrom("orders.v1")
        messageHeaders {
            header("contentType", applicationJson())
            header("eventType", "OrderCreated")
            header("schemaVersion", "1")
        }
        messageBody(
            eventId: "evt-1001",
            orderId: "ORD-1001",
            status: "CREATED",
            items: [
                [
                    sku: "SKU-123",
                    quantity: 2
                ]
            ]
        )
    }
}
~~~

Consumer handler:

~~~java
@Bean
Consumer<OrderCreated> orderCreatedConsumer(OrderProjection projection) {
    return event -> projection.apply(event);
}
~~~

Consumer verification nên kiểm tra không chỉ listener được gọi mà còn projection/application state thay đổi đúng. Ví dụ OrderCreated phải tạo bản ghi projection với orderId ORD-1001 và status CREATED.

### Consumer test phải qua adapter message khi muốn kiểm tra contract boundary

Nếu test chỉ gọi orderCreatedConsumer.accept(event) trực tiếp, nó kiểm tra logic handler nhưng bỏ qua header mapping, content type conversion, serialization/deserialization, binding/destination và error handling của messaging adapter.

Đó có thể là unit test hữu ích, nhưng không phải bằng chứng đầy đủ rằng message contract được tích hợp đúng. Dùng SCC messaging test support hoặc test binder phù hợp để kiểm tra message boundary.

## 17. Ánh xạ destination trong Spring Cloud Stream functional model

Với Spring Cloud Stream, function bean có thể được gắn với binding tự sinh:

~~~java
@Bean
Supplier<OrderCreated> orderCreatedSupplier(OrderService service) {
    return service::nextOrderCreatedEvent;
}
~~~

Binding name có thể theo convention:

~~~text
orderCreatedSupplier-out-0
~~~

Ánh xạ destination:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        orderCreatedSupplier-out-0:
          destination: orders.v1
~~~

Consumer function:

~~~java
@Bean
Consumer<OrderCreated> orderCreatedConsumer(OrderProjection projection) {
    return projection::apply;
}
~~~

Binding:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        orderCreatedConsumer-in-0:
          destination: orders.v1
          group: checkout-projection
~~~

Trong ví dụ, function bean name kết hợp input/output index tạo binding name; property destination ánh xạ binding sang topic/queue logic; contract destination phải phù hợp với message channel được kiểm tra.

Nếu đổi function bean name, binding name có thể đổi dù destination giữ nguyên. Nếu đổi destination, producer và consumer có thể không còn gặp nhau. Hãy xem hai thay đổi này như hai thay đổi cấu hình riêng.

## 18. StreamBridge: gửi qua binding được đặt tên

Với StreamBridge:

~~~java
streamBridge.send("orderEvents-out-0", message);
~~~

orderEvents-out-0 là binding name. Cấu hình:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        orderEvents-out-0:
          destination: orders.v1
          content-type: application/json
~~~

Contract có thể mô tả destination orders.v1. Nếu test message verifier quan sát output channel theo binding name, adapter/test configuration phải ánh xạ binding đó sang destination được contract kỳ vọng.

Đừng sửa tên destination trong contract chỉ để làm cho một binding name khác xuất hiện trong test log. Xác định đúng lớp đang được kiểm tra: producer application gửi tới binding nào, binder chuyển tới destination nào, và verifier quan sát message ở đâu.

## 19. Kafka: destination, key, partition và headers

Với Kafka:

- Destination thường ánh xạ tới topic.
- Message key có thể quyết định partition.
- Partition có thể giữ thứ tự trong phạm vi partition.
- Consumer group điều phối việc chia partition giữa các instances.
- Headers là metadata của record.

Ví dụ:

~~~text
Topic: orders.v1
Key: order-1001
Headers:
  eventType=OrderCreated
  schemaVersion=1
Payload:
  orderId=ORD-1001
~~~

Nếu consumer cần mọi event của cùng order được xử lý theo thứ tự, key/partitioning có thể là một phần quan trọng của integration contract. Chỉ khai báo destination orders.v1 không đủ để bảo vệ ordering policy.

### Partition key không phải header tùy ý trong mọi binder

Spring Cloud Stream Kafka binder có cấu hình partitioning riêng, có thể dùng partition key expression hoặc partition key extractor. Một số setup chuyển key qua message header trước khi binder gửi record. Contract cần mô tả key semantics theo cơ chế adapter thực tế, không giả định một header tên partitionKey luôn tự động được broker dùng làm record key.

Ví dụ consumer cần orderId làm key:

~~~text
business key: orderId
expected partition affinity: same orderId -> same partition
~~~

Để xác minh, cần test binder/producer configuration hoặc integration test với Kafka phù hợp. Một SCC body assertion không tự chứng minh record key được tính đúng.

## 20. RabbitMQ: exchange, routing key và queue

Với RabbitMQ, topology có thể gồm:

~~~text
Producer
   |
   v
Exchange: orders.events
   |
   | routing key: order.created
   v
Queue: checkout.order-created
   |
   v
Consumer
~~~

Ở đây exchange, routing key và queue không hoàn toàn tương đương destination. Một abstraction Spring Cloud Stream có thể cấu hình destination và binder-specific properties để map sang exchange/queue topology.

Contract nên tập trung vào destination/route mà integration boundary cam kết. Nếu consumer phụ thuộc routing key cụ thể hoặc dead-letter behavior, hãy khai báo và kiểm tra nó rõ ràng ở đúng tầng Rabbit binder. Không thay destination bằng broker hostname hoặc connection URL.

## 21. Header và payload: đặt thông tin ở đâu?

Một nguyên tắc:

- **Header** dành cho metadata cần định tuyến, phân loại, trace hoặc diễn giải message trước khi đọc business body.
- **Payload** dành cho dữ liệu nghiệp vụ mà event mang theo.

| Thông tin | Vị trí thường phù hợp | Lý do |
| --- | --- | --- |
| eventType | Header hoặc envelope theo convention | Dispatch event handler |
| schemaVersion | Header hoặc envelope | Chọn schema |
| correlationId | Header | Truy vết flow |
| orderId | Payload | Dữ liệu nghiệp vụ |
| items | Payload | Nội dung đơn hàng |
| occurredAt | Payload hoặc envelope | Thời điểm nghiệp vụ |
| Kafka offset | Transport metadata | Do broker quản lý |

Nếu eventType được đặt ở cả header và payload, quy định nguồn có thẩm quyền. Ví dụ consumer dispatch theo header, còn payload.type chỉ là bản sao phục vụ log; khi đó hai giá trị phải nhất quán và có test nếu consistency quan trọng.

## 22. Header optional và backward compatibility

Một producer cũ phát:

~~~text
eventType: OrderCreated
schemaVersion: 1
~~~

Producer mới bổ sung correlationId:

~~~text
correlationId: corr-1001
~~~

Nếu consumer cũ bỏ qua header lạ và không yêu cầu correlationId, việc thêm header có thể tương thích. Nhưng nếu consumer mới bắt buộc correlationId mà producer cũ không phát, consumer có thể không xử lý được message.

| Thay đổi | Đánh giá thường gặp |
| --- | --- |
| Thêm header optional consumer bỏ qua | Thường tương thích |
| Xóa header consumer dùng để dispatch | Breaking |
| Đổi eventType | Có thể làm handler không nhận message |
| Đổi schemaVersion nhưng không hỗ trợ ở consumer | Breaking |
| Đổi contentType | Có thể làm converter lỗi |
| Đổi tên destination | Producer/consumer có thể mất kết nối |
| Thêm field payload mà consumer bỏ qua unknown field | Thường tương thích |
| Xóa field payload consumer cần | Breaking |

Đánh giá tương thích phụ thuộc serializer, binder, consumer configuration và policy. Không có quy tắc chung rằng thêm header luôn an toàn hoặc thêm field JSON luôn an toàn.

## 23. Thay đổi destination và chiến lược versioning

Giả sử topic hiện tại là orders.v1. Khi schema thay đổi lớn, có thể tạo orders.v2 và chạy song song trong thời gian migration:

~~~text
Producer
  +--> orders.v1 --> Consumer v1
  |
  +--> orders.v2 --> Consumer v2
~~~

Trong giai đoạn chuyển đổi:

1. Producer phát song song hai version nếu policy cho phép.
2. Consumer mới được triển khai và subscribe orders.v2.
3. Theo dõi consumer group lag và trạng thái xử lý.
4. Xác nhận không còn consumer được hỗ trợ phụ thuộc orders.v1.
5. Ngừng phát/retire orders.v1 theo lịch migration.

Đổi destination không chỉ là đổi string trong SCC contract. Cần cập nhật Spring Cloud Stream bindings, broker topology, ACL, monitoring và deployment configuration.

### Không version hóa destination một cách máy móc

Nếu chỉ thêm một field optional tương thích, có thể giữ orders.v1. Tạo topic v2 cho mọi thay đổi nhỏ sẽ làm topology và vận hành phức tạp. Chọn version boundary khi semantics/schema thay đổi không tương thích hoặc tổ chức cần lifecycle tách biệt.

## 24. Payload có field tùy chọn, null và dữ liệu thiếu

Ví dụ payload:

~~~json
{
  "orderId": "ORD-1001",
  "status": "CREATED",
  "note": null,
  "items": []
}
~~~

Cần phân biệt:

- note: null — key có mặt với JSON null.
- Không có key note — producer không gửi field.
- note: "" — string rỗng.
- items: [] — collection có mặt nhưng không có phần tử.
- Không có key items — payload không gửi collection.

Các trạng thái này có thể deserialize khác nhau tùy DTO/Jackson configuration. Nếu consumer chỉ đọc orderId và status, không nhất thiết phải khóa note. Nếu consumer phân biệt missing và null để áp dụng default, contract/test phải thể hiện rõ.

Ví dụ DTO:

~~~java
public record OrderCreated(
    String eventId,
    String orderId,
    String status,
    String note,
    List<OrderItem> items
) {}
~~~

Một consumer test nên deserialize message payload qua converter thật, rồi xác minh behavior với field optional. Không chỉ gọi handler với một Java object đã được tạo sẵn, vì cách đó bỏ qua JSON representation.

## 25. Message payload có mảng và object lồng nhau

SCC body có thể biểu diễn:

~~~groovy
body(
    eventId: "evt-1001",
    orderId: "ORD-1001",
    items: [
        [
            sku: "SKU-123",
            quantity: 2,
            price: [
                amount: 125000,
                currency: "VND"
            ]
        ],
        [
            sku: "SKU-456",
            quantity: 1,
            price: [
                amount: 89000,
                currency: "VND"
            ]
        ]
    ]
)
~~~

Contract cần quyết định:

- items phải là array hay có thể là missing?
- Mảng có thể rỗng không?
- Mỗi item cần sku, quantity và price không?
- price.amount là integer hay decimal?
- currency có phải enum cố định?
- Consumer có phụ thuộc thứ tự item không?

Nếu consumer chỉ cần từng item độc lập, không nên khóa thứ tự và số lượng ví dụ. Nếu thứ tự mang ý nghĩa nghiệp vụ, hãy thể hiện rule và test riêng.

## 26. Kiểm thử event type không hợp lệ và message không hỗ trợ

Một consumer có thể chỉ nhận OrderCreated. Nếu nhận eventType=PaymentAuthorized, có thể bỏ qua message, chuyển sang generic handler, đưa vào error channel/DLQ hoặc ghi log và tiếp tục.

Behavior nào là contract phụ thuộc chính sách consumer. Không nhất thiết viết SCC message contract cho mọi message lạ trên broker; nhưng nếu producer và consumer cùng cam kết một routing/error behavior, hãy có test phù hợp.

Đừng coi eventType header là bảo đảm duy nhất về payload type. Nếu eventType OrderCreated nhưng body thiếu orderId, consumer vẫn có thể thất bại. Contract cần kết hợp header và payload.

## 27. Message idempotency và correlation

Broker có thể giao lại message. Consumer nên xử lý theo semantics được thiết kế:

- eventId có thể dùng để deduplicate.
- orderId nhận diện aggregate.
- correlationId liên kết message với flow ban đầu.
- occurredAt có thể hỗ trợ audit, nhưng không nên thay thế ordering guarantee của broker.

Ví dụ:

~~~text
Headers:
  correlationId = corr-1001
Payload:
  eventId = evt-1001
  orderId = ORD-1001
~~~

Không gộp correlationId với eventId. Một correlation có thể theo dõi nhiều event; một event ID cần nhận diện message/event cụ thể.

Contract có thể bảo vệ presence và format của eventId/correlationId nếu consumer phụ thuộc. Nhưng test idempotency thực sự cần phát cùng event nhiều lần và kiểm tra side effects không bị nhân đôi; một message contract đơn lẻ không chứng minh được behavior đó.

## 28. Generated producer test và message verifier

Với SCC producer contract, generated test thường cần một base class để khởi tạo application context/binder test, kích hoạt hành động được chỉ ra trong triggeredBy, quan sát output message và xác minh destination, headers, payload.

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class MessagingBase {

    @Autowired
    OrderEventPublisher publisher;

    public void publishOrderCreated() {
        publisher.publish(OrderCreatedFixtures.confirmedOrder());
    }
}
~~~

Annotation/import và test support cụ thể phụ thuộc SCC version và binder. Dự án phải có test message verifier phù hợp; chỉ khai báo outputMessage trong DSL mà không thiết lập cách trigger/observe output sẽ không tạo ra một kiểm chứng hoàn chỉnh.

### Vì sao không mock publisher?

Nếu base class mock OrderEventPublisher rồi chỉ verify publish() được gọi, generated contract test không quan sát message thực tế. Nó bỏ qua serializer, header mapping và destination. Mock có thể dùng cho unit test riêng, nhưng producer contract test cần đi qua message-producing adapter mà contract muốn bảo vệ.

## 29. Consumer verification với test binder

Spring Cloud Stream cung cấp test binder để kiểm tra luồng message trong test mà không cần broker thật. Tùy version, test có thể gửi message vào input destination/binding và đọc output channel tương ứng.

~~~text
Test input message
  |
  v
Consumer binding / test binder
  |
  v
Spring function/listener
  |
  v
Application service / projection
  |
  v
Assert side effect hoặc output message
~~~

Test binder phù hợp để kiểm tra wiring và message conversion ở tầng ứng dụng. Nó không chứng minh Kafka cluster production có ACL, partition assignment, replication hoặc network topology đúng. Những thuộc tính đó cần integration/operational checks riêng.

| Tầng | Điều kiểm tra |
| --- | --- |
| Unit test handler | Business logic với object đã deserialize |
| Consumer message contract test | Headers/payload được chuyển vào consumer và xử lý đúng |
| Binder integration test | Binding, converter và test binder wiring |
| Broker integration test | Kafka/Rabbit thật, topology và transport behavior |

Chọn tầng theo rủi ro. Không gọi một unit test trực tiếp method là end-to-end message contract test.

## 30. Phân biệt Spring Cloud Contract messaging và Pact message testing

Pact hỗ trợ asynchronous message interactions theo mô hình consumer-driven. Consumer mô tả message content và metadata mà nó cần; provider message verification chứng minh provider có thể tạo message phù hợp. SCC có messaging DSL và sinh provider-side tests/stubs theo contract.

| Nội dung | Spring Cloud Contract messaging | Pact message |
| --- | --- | --- |
| Định nghĩa producer message | outputMessage/sentTo/body/headers | Message interaction do consumer mô tả |
| Định nghĩa consumer input | input/messageFrom/messageBody/messageHeaders | Expected message contents + metadata |
| Destination | Có thể khai báo trong DSL messaging | Thường là metadata/transport concern tùy integration, không đồng nhất với Pacticipant |
| Danh tính | Provider/consumer theo dự án và workflow SCC | Consumer/provider pacticipants |
| Verification | Generated tests và message verifier | Provider message verification |
| Artifact | Stub/contract artifact theo SCC workflow | Pact document publish lên Pact Broker |
| Deployment compatibility | Tùy pipeline và versioned artifacts | Broker selectors và can-i-deploy |

Không giả định sentTo("orders.v1") tương đương một trường destination chuẩn trong mọi Pact message. Trong Pact, message metadata có thể chứa thông tin transport-specific nếu consumer/provider thống nhất, nhưng Pacticipant identity và Broker versioning là một lớp khác.

## 31. Các lỗi destination/header/payload thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Producer test không thấy message | triggeredBy không gọi đúng producer hoặc output channel chưa được cấu hình | Kiểm tra base class và binder/test verifier. |
| Message tới sai topic | Binding name bị nhầm với destination | Kiểm tra bindings.*.destination và sentTo. |
| Consumer không deserialize được | contentType hoặc converter sai | Kiểm tra header, payload encoding và converter. |
| Consumer không dispatch event | eventType thiếu/sai | Xác minh header và handler mapping. |
| Schema version không hỗ trợ | Consumer không có handler cho version mới | Tạo migration/version policy và contract cases. |
| Payload thiếu field | Producer DTO/serializer thay đổi hoặc fixture thiếu | Kiểm tra serialized body, không chỉ Java object. |
| Header value sai kiểu | Binder encode/decode khác giả định | Xác minh header representation qua adapter. |
| Test pass với mock nhưng production fail | Test bỏ qua serialization/destination | Dùng message verifier/test binder phù hợp. |
| Message tới đúng topic nhưng consumer group không nhận | Group/ACL/subscription/topology sai | Kiểm tra broker integration config. |
| Partition ordering sai | Key/partitioning policy không được bảo vệ | Kiểm tra record key và binder configuration. |
| Duplicate event tạo side effect hai lần | Consumer thiếu idempotency | Test duplicate delivery và deduplication policy. |
| Consumer đọc nhầm event type | Header và payload metadata mâu thuẫn | Chọn nguồn thẩm quyền và kiểm tra consistency. |
| Message bị DLQ ngoài dự kiến | Deserialization hoặc handler exception | Kiểm tra error channel, retry và DLQ policy. |

## 32. Versioning và tương thích message contract

Message có thể được lưu trữ, replay hoặc tiêu thụ trễ. Vì vậy một consumer cũ có thể nhận message được producer mới phát ra sau khi consumer đã deploy từ trước.

Khi thay đổi schema:

1. Xác định consumer versions còn được hỗ trợ.
2. Xác định field/header mới có optional với consumer cũ không.
3. Thêm field theo hướng tương thích nếu có thể.
4. Giữ semantics cũ trong khoảng thời gian migration.
5. Nếu breaking, version event/destination/schema và triển khai consumer hỗ trợ trước hoặc theo chiến lược song song.
6. Chỉ xóa header/field cũ khi không còn consumer cần nó.

Ví dụ:

~~~text
OrderCreated v1:
  orderId, status

OrderCreated v2:
  orderId, status, customerSegment
~~~

Nếu consumer v1 bỏ qua field lạ, payload v2 có thể tương thích về mặt JSON. Nhưng nếu schemaVersion=2 làm consumer v1 reject message, thêm field chưa chắc là compatible. Hãy kiểm tra behavior thật chứ không chỉ so sánh số field.

## 33. CI/CD cho producer và consumer message contracts

Producer pipeline:

~~~text
Compile producer
   |
   v
Generate SCC messaging tests
   |
   v
Trigger producer method
   |
   v
Capture destination + headers + payload
   |
   v
Verify message contract
   |
   v
Publish versioned artifact / reports
~~~

Consumer pipeline:

~~~text
Resolve contract/message fixture
   |
   v
Send message through test binder/adapter
   |
   v
Deserialize + route + handle
   |
   v
Assert business side effect
   |
   v
Publish test evidence
~~~

Nếu dùng Pact Broker cho asynchronous Pact, thêm bước publish consumer pact, provider message verification và can-i-deploy theo participant version. Không mặc định việc publish SCC stub JAR sẽ tự tạo Pact Broker verification result.

### Những thông tin nên gắn vào CI artifact

- Producer/consumer application name.
- Build version/commit SHA.
- Branch.
- Destination/event type.
- Schema version.
- Contract artifact version.
- Test report và generated stub version.

Không ghi credentials, payload chứa dữ liệu cá nhân thật hoặc message secret vào report công khai.

## 34. Ví dụ thực hành: ReservationRequested

Checkout-service phát message khi người dùng xác nhận đơn:

~~~text
Destination: reservations.requested.v1
Headers:
  contentType: application/json
  eventType: ReservationRequested
  schemaVersion: 1
  correlationId: corr-2001
Payload:
  eventId: evt-2001
  orderId: ORD-2001
  items:
    - sku: SKU-123
      quantity: 2
~~~

SCC producer contract:

~~~groovy
Contract.make {
    label "reservation_requested_v1"
    input {
        triggeredBy("publishReservationRequested()")
    }
    outputMessage {
        sentTo("reservations.requested.v1")
        headers {
            header("contentType", applicationJson())
            header("eventType", "ReservationRequested")
            header("schemaVersion", "1")
            header("correlationId", "corr-2001")
        }
        body(
            eventId: "evt-2001",
            orderId: "ORD-2001",
            items: [
                [
                    sku: "SKU-123",
                    quantity: 2
                ]
            ]
        )
    }
}
~~~

Inventory consumer contract:

~~~groovy
Contract.make {
    label "inventory_receives_reservation_requested"
    input {
        messageFrom("reservations.requested.v1")
        messageHeaders {
            header("contentType", applicationJson())
            header("eventType", "ReservationRequested")
            header("schemaVersion", "1")
        }
        messageBody(
            eventId: "evt-2001",
            orderId: "ORD-2001",
            items: [
                [
                    sku: "SKU-123",
                    quantity: 2
                ]
            ]
        )
    }
}
~~~

Review câu hỏi:

1. Producer có gửi tới đúng destination không?
2. Inventory binding có map tới cùng destination không?
3. eventType và schemaVersion có được consumer dùng để dispatch không?
4. items có đúng là array of objects không?
5. Quantity có cần > 0 không, và rule đó được kiểm tra ở đâu?
6. correlationId có bắt buộc cho mọi event không?

## 35. Bài tập phân tích lỗi

Một producer gửi:

~~~text
Binding name: reservation-out-0
Configured destination: reservations.requested.v1
Actual header eventType: OrderCreated
Actual contentType: text/plain
Actual payload: JSON bytes
~~~

Consumer contract mong đợi:

~~~text
Destination: reservations.requested.v1
eventType: ReservationRequested
contentType: application/json
Payload: ReservationRequested schema
~~~

### Nhiệm vụ A — phân loại

- Binding name và destination đúng quan hệ cấu hình.
- eventType sai.
- contentType sai dù body bytes chứa JSON.
- Payload phải được đối chiếu với schema ReservationRequested.

### Nhiệm vụ B — vì sao có thể không deserialize?

Converter có thể chọn cách đọc dựa vào content type. JSON bytes nhưng contentType text/plain không bảo đảm consumer nhận ReservationRequested object.

### Nhiệm vụ C — sửa

Đặt eventType thành ReservationRequested, contentType thành application/json, bảo đảm payload đúng shape và producer binding ánh xạ đúng destination.

### Nhiệm vụ D — kiểm thử

Chạy producer message verification để xác minh message phát ra; chạy consumer test qua adapter/test binder để xác minh message được deserialize và xử lý. Unit test trực tiếp method không đủ chứng minh cả hai boundary.

### Câu hỏi tự kiểm tra

1. Destination khác binding name thế nào?
2. Consumer group có phải topic không?
3. Vì sao contentType là một header quan trọng?
4. sentTo và messageFrom thuộc phía nào?
5. Có nên đưa Kafka offset vào contract payload không?
6. Vì sao mock publisher không thay cho producer message verification?
7. Khi nào partition key là một phần của contract?
8. Thêm field JSON có luôn backward compatible không?

**Đáp án:** (1) Destination là logical resource; binding name là tên binding trong Spring Cloud Stream. (2) Không. (3) Nó ảnh hưởng converter/deserializer. (4) Producer gửi tới destination; consumer nhận từ destination. (5) Không, trừ khi consumer thật sự phụ thuộc metadata đó và contract chủ động cam kết. (6) Mock bỏ qua message serialization, headers và destination. (7) Khi consumer phụ thuộc ordering/partition affinity theo key. (8) Không; còn tùy deserializer, schema policy và consumer behavior.

## 36. Checklist review message contract

- [ ] Destination là logical topic/queue/channel, không phải broker hostname.
- [ ] Phân biệt destination với Spring Cloud Stream binding name.
- [ ] Không nhầm consumer group với destination.
- [ ] Producer dùng outputMessage/sentTo cho message được phát.
- [ ] Consumer dùng input/messageFrom cho message được nhận.
- [ ] Header contentType đúng với payload encoding.
- [ ] eventType và schemaVersion nhất quán với payload.
- [ ] correlationId/eventId có semantics rõ, không dùng thay nhau.
- [ ] Chỉ đưa integration metadata mà consumer thực sự cần vào contract.
- [ ] Không khóa transport metadata biến động như offset/delivery tag.
- [ ] Payload object/list được khai báo đúng JSON shape.
- [ ] Field bắt buộc, optional, null và missing có policy rõ.
- [ ] Dữ liệu ví dụ ổn định, không chứa secret hoặc PII thật.
- [ ] Producer test trigger application code thật và quan sát message thật.
- [ ] Consumer test qua converter/adapter khi cần bảo vệ message boundary.
- [ ] Test binder không bị hiểu nhầm là kiểm thử Kafka/Rabbit production topology.
- [ ] Nếu dùng Kafka key/partition, test đúng policy partitioning.
- [ ] Nếu dùng Rabbit routing key/exchange, cấu hình binder được xác minh.
- [ ] Message version và destination migration có kế hoạch.
- [ ] CI gắn đúng producer/consumer build version và artifact version.
- [ ] Pact Broker verification không bị nhầm với SCC stub artifact publish.
- [ ] Reports không lộ credentials hoặc dữ liệu nhạy cảm.

## 37. Tổng kết

**Một message contract cần mô tả đúng nơi message đi tới, metadata dùng để diễn giải và payload mà consumer cần xử lý.** Trong Spring Cloud Contract messaging DSL, producer thường dùng outputMessage với sentTo, còn consumer mô tả input bằng messageFrom, messageHeaders và messageBody.

~~~text
Producer application
  |
  +-- Spring binding name
  |
  +-- destination mapping
  |
  v
Message verifier / broker boundary
  |
  +-- destination
  +-- headers
  +-- payload
  |
  v
Consumer binding
  |
  +-- content conversion
  +-- event dispatch
  +-- business handling
~~~

Ba nguyên tắc cần ghi nhớ:

1. **Đúng destination:** không nhầm binding name, topic/queue, consumer group và broker address.
2. **Đúng metadata:** header có ý nghĩa cho dispatch, conversion, version hoặc correlation phải được mô tả và kiểm tra; không khóa metadata transport không cần thiết.
3. **Đúng payload:** shape, kiểu dữ liệu, optional fields và semantics phải phản ánh nhu cầu consumer, đồng thời được kiểm tra qua serialization boundary.

Khi contract bảo vệ cả destination, headers và payload, nhóm Java/Spring có thể phát hiện sớm lỗi định tuyến, deserialize và schema evolution trước khi message đến môi trường triển khai, đồng thời giữ quy trình producer/consumer verification có thể truy vết trong CI/CD.
