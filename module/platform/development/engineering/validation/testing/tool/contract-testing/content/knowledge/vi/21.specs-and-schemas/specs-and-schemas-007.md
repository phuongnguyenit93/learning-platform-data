# AsyncAPI cho kênh, thao tác và cấu trúc thông điệp

## 1. Vì sao cần đặc tả cho API bất đồng bộ?

Các service không chỉ giao tiếp bằng HTTP. Trong hệ thống hướng sự kiện, một ứng dụng có thể phát message lên Kafka, RabbitMQ hoặc một broker khác; ứng dụng khác đăng ký nhận và xử lý message sau đó. Hai bên thường được triển khai độc lập, có thể dùng ngôn ngữ, framework và lịch phát hành khác nhau.

Ví dụ luồng giữ hàng:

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

Nếu producer đổi tên topic, thay field trong payload hoặc bỏ header correlation mà consumer đang dùng, hệ thống có thể lỗi dù không có HTTP endpoint nào thay đổi. Tài liệu chỉ ghi “service gửi event lên Kafka” chưa đủ để consumer biết chính xác channel, message schema, headers, content type và cách định tuyến.

**AsyncAPI** là một đặc tả mở để mô tả các API bất đồng bộ theo cách có cấu trúc, có thể đọc bằng máy và độc lập với một ngôn ngữ lập trình cụ thể. Tài liệu AsyncAPI mô tả các server, channels, operations và messages; từ đó nhóm có thể chia sẻ cách một ứng dụng gửi hoặc nhận thông điệp.

Bài này thuộc chương **Đặc tả và lược đồ** trong module ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING. Module thực hành tự động hóa contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, quản lý phiên bản và CI/CD. AsyncAPI bổ sung một cách mô tả cấu trúc và giao diện message ở cấp API; bản thân tài liệu AsyncAPI không tự chạy verification thay cho Pact hoặc Spring Cloud Contract.

Sau bài học, bạn có thể:

1. Giải thích vai trò của AsyncAPI trong hệ thống message-driven.
2. Phân biệt server, channel, operation và message.
3. Mô tả payload, headers, content type và correlation ID.
4. Đọc cấu trúc AsyncAPI 2.x và 3.x ở mức cần thiết để hiểu tài liệu.
5. Liên kết đặc tả với Kafka/RabbitMQ và Spring Cloud Stream.
6. Dùng schema để thống nhất cấu trúc event giữa producer và consumer.
7. Nhận biết thay đổi có thể phá vỡ tương thích.
8. Kết hợp AsyncAPI với contract tests và CI/CD.

## 2. AsyncAPI là gì và giải quyết vấn đề nào?

AsyncAPI là một specification mô tả giao diện ứng dụng giao tiếp bất đồng bộ. Nó cung cấp mô hình chuẩn để diễn tả:

- **Servers:** các hệ thống messaging mà ứng dụng có thể kết nối.
- **Channels:** địa chỉ hoặc kênh logic nơi message được gửi/nhận.
- **Operations:** hành động ứng dụng thực hiện trên channel, chẳng hạn send hoặc receive.
- **Messages:** cấu trúc message, gồm headers, payload và metadata.
- **Schemas:** quy tắc dữ liệu cho payload hoặc headers.
- **Bindings:** thông tin đặc thù của giao thức/broker khi cần.

Một tài liệu AsyncAPI có thể được dùng làm nguồn trao đổi giữa producer team, consumer team, kiến trúc sư và nhóm vận hành. Công cụ có thể đọc tài liệu để hỗ trợ validation, tài liệu hóa, tạo code hoặc tạo sơ đồ tùy mức hỗ trợ.

AsyncAPI không yêu cầu ứng dụng phải dùng Java, Spring hay Kafka. Một producer Java/Spring và consumer Go có thể cùng tham chiếu một tài liệu AsyncAPI để hiểu message contract. Ngôn ngữ và framework là chi tiết triển khai; đặc tả tập trung vào giao diện trao đổi.

### Những vấn đề AsyncAPI giúp làm rõ

| Vấn đề | Thông tin cần được mô tả |
|---|---|
| Producer gửi tới đâu? | Server và channel/address |
| Ứng dụng gửi hay nhận? | Operation và action |
| Message có dạng gì? | Message name, headers, payload |
| Dữ liệu có kiểu gì? | Schema, required fields, formats |
| Consumer liên kết request/reply ra sao? | Correlation ID và reply semantics khi dùng |
| Broker cần cấu hình gì? | Protocol-specific bindings |
| Một thay đổi có thể ảnh hưởng ai? | Producer/consumer ownership và versioning policy |

## 3. Mô hình tư duy: server, channel, operation, message

Bốn khái niệm chính có quan hệ nhưng không thay thế nhau:

| Thành phần | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Server | Ứng dụng kết nối tới hệ thống messaging nào? | Kafka cluster kafka.internal:9092 |
| Channel | Message được gửi/nhận qua địa chỉ logic nào? | inventory.events |
| Operation | Ứng dụng thực hiện hành động gì trên channel? | Send InventoryReserved |
| Message | Nội dung được trao đổi có cấu trúc gì? | Event có sku, quantity, reservationId |

Có thể hình dung:

~~~text
AsyncAPI document
  ├── servers
  │    └── Kafka cluster
  ├── channels
  │    └── inventory.events
  │         └── messages
  │              └── InventoryReserved
  │                   ├── headers
  │                   └── payload
  └── operations
       └── publishInventoryReserved
            ├── action: send
            └── channel: inventory.events
~~~

Một channel có thể mang nhiều loại message. Một message schema có thể được tái sử dụng ở nhiều channel nếu semantics thực sự giống nhau. Một ứng dụng có thể có nhiều operations trên cùng một channel.

Không gộp channel và message thành một khái niệm. inventory.events là nơi trao đổi; InventoryReserved là một loại thông điệp được gửi qua nơi đó.

## 4. Channel: kênh hoặc địa chỉ trao đổi

Channel biểu diễn địa chỉ logic mà ứng dụng sử dụng để gửi hoặc nhận message. Tùy protocol, channel có thể tương ứng với:

- Kafka topic.
- RabbitMQ exchange/routing key hoặc queue theo cách binding mô tả.
- MQTT topic.
- WebSocket channel/route.
- Một địa chỉ logic của hệ thống message khác được AsyncAPI hỗ trợ.

Ví dụ:

| Channel address | Ý nghĩa nghiệp vụ |
|---|---|
| inventory.commands | Lệnh yêu cầu thay đổi tồn kho |
| inventory.events | Sự kiện về trạng thái tồn kho |
| orders.accepted | Đơn hàng đã được chấp nhận |
| payments.failed | Thanh toán thất bại |

Tên channel nên phản ánh domain và mục đích trao đổi. Tránh tên mơ hồ như topic1, events-new hoặc data.

### Channel không nhất thiết là Kafka topic

AsyncAPI dùng khái niệm channel chung cho nhiều giao thức. Với Kafka, address thường ánh xạ tới topic. Với RabbitMQ, mô hình exchange, queue và routing key phức tạp hơn; binding tương ứng mới mô tả chi tiết đặc thù. Không dùng quy tắc đặt tên Kafka áp dụng máy móc cho mọi protocol.

### Channel và quyền sở hữu

Mỗi channel nên có owner rõ ràng:

- Team nào chịu trách nhiệm publish?
- Những consumer nào được phép subscribe?
- Ai thay đổi schema?
- Retention, partition hoặc access policy được quản lý ở đâu?
- Ai thông báo khi channel bị ngừng hỗ trợ?

AsyncAPI có thể mô tả giao diện; quyền ACL, retention và vận hành có thể cần tài liệu/cấu hình bổ sung tùy công cụ và broker.

## 5. Operation: ứng dụng làm gì trên channel?

Operation mô tả hành động của ứng dụng. Trong AsyncAPI 3.x, operation có action là send hoặc receive và tham chiếu channel cùng các message liên quan.

- send: ứng dụng trong tài liệu phát message lên channel.
- receive: ứng dụng trong tài liệu nhận message từ channel.

Điểm nhìn là **ứng dụng đang được mô tả**, không phải góc nhìn của broker. Nếu tài liệu mô tả inventory-service, operation send trên inventory.events nghĩa là inventory-service phát message.

Ví dụ:

~~~yaml
operations:
  publishInventoryReserved:
    action: send
    channel:
      $ref: '#/channels/inventoryEvents'
    messages:
      - $ref: '#/channels/inventoryEvents/messages/InventoryReserved'
    summary: Publish an inventory reservation event
~~~

Một consumer khác có thể có tài liệu riêng với operation receive trên cùng channel/message.

Không gọi mọi operation là publish. Một ứng dụng có thể nhận message từ command channel, xử lý rồi gửi event ra channel khác.

## 6. Message: envelope và nội dung

Message là đơn vị dữ liệu được trao đổi. Tùy protocol, message có thể bao gồm:

- Headers hoặc metadata.
- Payload.
- Content type/serialization format.
- Correlation ID.
- Message name hoặc event type.
- Các thuộc tính đặc thù giao thức được mô tả qua bindings.

Ví dụ message:

~~~json
{
  "headers": {
    "contentType": "application/json",
    "correlationId": "corr-1009",
    "eventVersion": "1"
  },
  "payload": {
    "eventType": "InventoryReserved",
    "reservationId": "R-42",
    "sku": "SKU-42",
    "quantity": 2
  }
}
~~~

Đây là cách trình bày khái niệm. Trong AsyncAPI document, headers và payload được khai báo bằng schema riêng; chúng không nhất thiết được đóng gói trong một JSON object tên headers/payload khi message thực tế truyền qua broker.

### Message name và event type

Message name trong AsyncAPI giúp định danh message trong tài liệu. Payload có thể chứa field eventType, nhưng không bắt buộc nếu message type đã được xác định bởi channel/serialization/envelope. Hãy chọn một convention nhất quán và tránh hai nguồn định danh mâu thuẫn.

## 7. Một AsyncAPI 3.x document tối thiểu

Ví dụ dưới đây mô tả ứng dụng inventory-service gửi message InventoryReserved đến channel inventory.events trên Kafka:

~~~yaml
asyncapi: 3.0.0
info:
  title: Inventory Events API
  version: 1.0.0
  description: Events published by inventory-service.

defaultContentType: application/json

servers:
  production:
    host: kafka.internal:9092
    protocol: kafka
    description: Production Kafka cluster

channels:
  inventoryEvents:
    address: inventory.events
    messages:
      InventoryReserved:
        $ref: '#/components/messages/InventoryReserved'

operations:
  publishInventoryReserved:
    action: send
    channel:
      $ref: '#/channels/inventoryEvents'
    messages:
      - $ref: '#/channels/inventoryEvents/messages/InventoryReserved'
    summary: Publish an inventory reservation event

components:
  messages:
    InventoryReserved:
      name: InventoryReserved
      title: Inventory reserved
      contentType: application/json
      headers:
        type: object
        properties:
          correlationId:
            type: string
          eventVersion:
            type: string
        required:
          - correlationId
      payload:
        type: object
        required:
          - reservationId
          - sku
          - quantity
        properties:
          reservationId:
            type: string
          sku:
            type: string
          quantity:
            type: integer
            minimum: 1
~~~

Đây là một ví dụ AsyncAPI 3.0.0 theo cấu trúc channels/operations/components. Trong dự án thực tế, cần bổ sung server security, protocol bindings, message examples, correlation definitions và schema references theo nhu cầu.

### Đọc ví dụ theo thứ tự

1. asyncapi cho biết phiên bản specification dùng để đọc tài liệu.
2. info mô tả tài liệu API và version do nhóm phát hành.
3. servers mô tả Kafka endpoint và protocol.
4. channels.inventoryEvents.address là địa chỉ logic inventory.events.
5. channels.inventoryEvents.messages liên kết channel với message.
6. operations.publishInventoryReserved.action xác định ứng dụng gửi message.
7. components.messages.InventoryReserved mô tả headers và payload.

## 8. AsyncAPI 2.x và 3.x: thay đổi cách mô tả operation

Nhiều dự án hiện có tài liệu AsyncAPI 2.x trong khi dự án mới có thể dùng 3.x. Cần nhận biết cấu trúc để đọc và chuyển đổi có chủ đích.

### Trong AsyncAPI 2.x

Operation publish hoặc subscribe thường nằm trực tiếp bên trong channel:

~~~yaml
asyncapi: 2.6.0
info:
  title: Inventory Events API
  version: 1.0.0
servers:
  production:
    url: kafka.internal:9092
    protocol: kafka
channels:
  inventory.events:
    publish:
      operationId: publishInventoryReserved
      message:
        $ref: '#/components/messages/InventoryReserved'
components:
  messages:
    InventoryReserved:
      name: InventoryReserved
      contentType: application/json
      payload:
        type: object
        required:
          - sku
          - quantity
        properties:
          sku:
            type: string
          quantity:
            type: integer
~~~

Trong mô hình này, publish/subscribe được gắn vào channel object.

### Trong AsyncAPI 3.x

Channel và operation được tách riêng:

~~~yaml
channels:
  inventoryEvents:
    address: inventory.events
    messages:
      InventoryReserved:
        $ref: '#/components/messages/InventoryReserved'

operations:
  publishInventoryReserved:
    action: send
    channel:
      $ref: '#/channels/inventoryEvents'
    messages:
      - $ref: '#/channels/inventoryEvents/messages/InventoryReserved'
~~~

Operation nêu rõ action send hoặc receive, tham chiếu channel và message.

| Nội dung | AsyncAPI 2.x | AsyncAPI 3.x |
|---|---|---|
| Operation | publish/subscribe nằm trong channel | operations là object riêng |
| Hướng ứng dụng | Thể hiện qua publish/subscribe | action: send/receive |
| Channel | Chứa operation và message | Định nghĩa address và messages |
| Message | Thường được tham chiếu từ operation | Channel và operation cùng tham chiếu message |
| Migration | Không thể chỉ đổi trường version | Cần chuyển cấu trúc và kiểm tra lại references |

Không sửa asyncapi: 2.6.0 thành 3.0.0 rồi giữ nguyên nội dung. Đó không phải migration hợp lệ; cấu trúc operation và references đã thay đổi.

## 9. Server và protocol

Server mô tả nơi ứng dụng kết nối. Một API có thể có nhiều servers:

- Local development.
- Integration/test.
- Staging.
- Production.

Ví dụ:

~~~yaml
servers:
  local:
    host: localhost:9092
    protocol: kafka
  staging:
    host: kafka-staging.internal:9092
    protocol: kafka
  production:
    host: kafka.internal:9092
    protocol: kafka
~~~

Không nên commit username/password thật vào AsyncAPI file. Dùng security schemes hoặc tham chiếu đến quy trình cấp credentials được quản lý bên ngoài tài liệu.

protocol xác định loại transport, ví dụ kafka, amqp, mqtt, ws hoặc protocol khác được specification/tooling hỗ trợ. Cách mô tả host, port, security và protocol-specific settings phụ thuộc protocol và AsyncAPI version.

### Server không phải channel

- Server là cluster/endpoint mà client kết nối.
- Channel là địa chỉ logic nơi message được gửi/nhận trên server đó.

Một server Kafka có thể phục vụ nhiều topics; nhiều channels có thể dùng cùng server.

## 10. Protocol bindings

AsyncAPI có khái niệm **bindings** để mô tả chi tiết đặc thù của protocol hoặc broker. Phần chung của document mô tả channel/operation/message; binding bổ sung thông tin riêng như:

- Kafka topic configuration hoặc key semantics khi binding hỗ trợ.
- RabbitMQ exchange/queue/routing details.
- MQTT QoS hoặc thông tin subscription.
- WebSocket-specific operation settings.

Bindings giúp tài liệu gần với cấu hình thực tế hơn, nhưng không nên lạm dụng để đưa toàn bộ infrastructure configuration vào API contract.

### Khi nào cần bindings?

| Tình huống | Có thể cần binding? |
|---|---|
| Consumer chỉ cần biết payload JSON và channel logic | Có thể chưa cần |
| Routing phụ thuộc Kafka key/partition strategy | Có thể cần Kafka binding |
| RabbitMQ exchange type/routing key là một phần tích hợp | Có thể cần AMQP binding |
| MQTT consumer cần QoS rõ ràng | Có thể cần MQTT binding |
| Thay đổi broker-specific behavior có thể phá consumer | Nên mô tả hoặc tham chiếu cấu hình có kiểm soát |

Binding syntax và field được hỗ trợ khác nhau theo protocol binding version. Kiểm tra tài liệu binding tương ứng trước khi thêm các field đặc thù; không giả định mọi broker có cùng thuộc tính.

## 11. Payload schema: cấu trúc dữ liệu message

Payload là nội dung chính mà consumer nhận và xử lý. Với JSON event, schema có thể mô tả:

- Field names.
- Data types.
- Required/optional properties.
- Constraints như minimum, maximum, pattern.
- Nested objects và arrays.
- Enum values.
- Formats khi có ý nghĩa.

Ví dụ payload:

~~~json
{
  "reservationId": "R-42",
  "sku": "SKU-42",
  "quantity": 2,
  "reservedAt": "2026-12-12T10:15:30Z",
  "warehouse": {
    "id": "WH-01",
    "region": "south"
  }
}
~~~

Schema minh họa:

~~~yaml
type: object
required:
  - reservationId
  - sku
  - quantity
properties:
  reservationId:
    type: string
  sku:
    type: string
    pattern: '^SKU-[0-9]+$'
  quantity:
    type: integer
    minimum: 1
  reservedAt:
    type: string
    format: date-time
  warehouse:
    type: object
    required:
      - id
    properties:
      id:
        type: string
      region:
        type: string
~~~

Schema giúp xác định shape và constraints. Nó không tự mô tả đầy đủ mọi quy tắc nghiệp vụ, chẳng hạn quantity không được vượt quá tồn kho hiện tại; quy tắc đó cần được bảo vệ bằng application logic và tests phù hợp.

## 12. Headers: metadata của message

Message headers có thể chứa:

- Correlation ID.
- Event version.
- Tenant identifier.
- Content type.
- Partition/routing key nếu contract thực sự phụ thuộc.
- Trace context theo convention được công bố.

Ví dụ AsyncAPI message headers:

~~~yaml
headers:
  type: object
  required:
    - correlationId
  properties:
    correlationId:
      type: string
    eventVersion:
      type: string
    tenantId:
      type: string
~~~

Headers trong AsyncAPI là schema mô tả metadata của message. Cách chúng được truyền qua Kafka record headers, Rabbit properties hoặc MQTT metadata có thể khác nhau theo protocol/binding.

Không nhầm message headers với HTTP headers. Consumer cần hiểu metadata ở lớp message envelope, không phải request header của một HTTP call khác.

### Chỉ công bố header có ý nghĩa

Không đưa mọi broker-generated metadata vào schema:

- Offset.
- Delivery tag.
- Internal trace/debug fields.
- Retry counters nội bộ.

Nếu consumer dựa vào một field, field đó nên có tên, type, semantics và compatibility policy rõ ràng.

## 13. Correlation ID và request/reply

Correlation ID giúp liên kết một message với request hoặc workflow đã khởi tạo nó. Nó đặc biệt hữu ích trong hệ thống bất đồng bộ vì producer và consumer không hoạt động trong cùng một call stack.

Ví dụ:

~~~text
Request:
  commandId = CMD-42
  correlationId = corr-1009

Reply/event:
  reservationId = R-42
  correlationId = corr-1009
~~~

AsyncAPI message có thể mô tả correlation ID bằng runtime expression tham chiếu header hoặc payload location:

~~~yaml
correlationId:
  location: $message.header#/correlationId
~~~

Đây là cách chỉ ra vị trí correlation value trong message header. Consumer và producer cần thống nhất:

- Ai tạo correlation ID?
- Nó được giữ nguyên hay tạo ID mới qua từng hop?
- Có bắt buộc không?
- Có dùng để ghép request/reply hay chỉ tracing?
- Nếu thiếu hoặc sai format thì xử lý thế nào?

Không coi correlation ID là authorization token. Không đưa credential bí mật vào header chỉ vì nó được truyền xuyên qua nhiều service.

## 14. Event name, message name và schema version

Ba khái niệm có thể bị nhầm:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Message/event name | InventoryReserved | Loại thông điệp |
| AsyncAPI document version | info.version: 1.0.0 | Phiên bản tài liệu API được công bố |
| Event/schema version | eventVersion: "2" hoặc schema artifact version | Phiên bản cấu trúc/semantics message theo policy |

Trường asyncapi: 3.0.0 lại là phiên bản **specification format** của AsyncAPI, không phải phiên bản event.

Không thay asyncapi: 3.0.0 thành 3.1.0 để biểu thị event schema đã tăng version. Cần tách format version, document version và event/schema version.

### Versioning policy

Một tổ chức có thể chọn:

- Event type ổn định và thêm optional fields theo backward-compatible policy.
- Event type/version mới khi semantics thay đổi lớn.
- Schema registry versioning nếu hệ thống dùng registry.
- Document version tăng theo thay đổi của API description.

Chính sách phải thống nhất với serializer, registry, consumers và release process. AsyncAPI mô tả tài liệu; nó không tự áp đặt semantic versioning cho event payload.

## 15. Tái sử dụng schema và components

Khi nhiều messages dùng cùng một cấu trúc, có thể đưa schema vào components/schemas rồi tham chiếu.

Ví dụ:

~~~yaml
components:
  schemas:
    InventoryReservedPayload:
      type: object
      required:
        - reservationId
        - sku
        - quantity
      properties:
        reservationId:
          type: string
        sku:
          type: string
        quantity:
          type: integer
          minimum: 1
  messages:
    InventoryReserved:
      name: InventoryReserved
      contentType: application/json
      payload:
        $ref: '#/components/schemas/InventoryReservedPayload'
~~~

Tái sử dụng giúp giảm duplication, nhưng schema dùng chung phải thực sự cùng semantics. Không gộp hai payload chỉ vì chúng có ba field trùng tên nếu một field có ý nghĩa khác nhau ở hai domain.

components có thể chứa schemas, messages, security schemes, parameters và các reusable objects khác theo AsyncAPI version. Dùng references để tạo document dễ bảo trì, nhưng tránh vòng tham chiếu hoặc refs trỏ tới file/path không tồn tại.

## 16. Message examples

Schema cho biết dữ liệu hợp lệ về cấu trúc; examples giúp người đọc hình dung payload thực tế.

Ví dụ:

~~~json
{
  "reservationId": "R-42",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

Một example có ích nên:

- Tuân thủ schema.
- Dùng identifiers giả lập.
- Có giá trị đại diện cho business scenario.
- Không chứa production data hoặc secret.
- Thể hiện các optional fields khi chúng có ý nghĩa.

Một schema có quantity là integer nhưng example dùng chuỗi "2" là không nhất quán. Example không thay thế schema validation; cả hai nên được kiểm tra tự động nếu tooling hỗ trợ.

## 17. Tách command, event và reply

Message-driven design thường có ba vai trò:

| Message kind | Ý nghĩa | Ví dụ |
|---|---|---|
| Command | Yêu cầu một service thực hiện hành động | ReserveInventory |
| Event | Thông báo một sự việc đã xảy ra | InventoryReserved |
| Reply/result | Phản hồi kết quả cho request/command | InventoryReservationResult |

Tên và semantics nên thể hiện rõ:

- Command thường dùng động từ mệnh lệnh.
- Event thường diễn tả sự việc đã xảy ra.
- Reply mô tả kết quả hoặc trạng thái xử lý.

Ví dụ channel:

~~~text
inventory.commands
inventory.events
inventory.replies
~~~

Đây là convention đặt tên, không phải yêu cầu bắt buộc của AsyncAPI. Một số hệ thống dùng một topic nhiều event types; khi đó schema/message discriminators và routing policy cần mô tả rõ.

Không gọi ReserveInventory là event nếu nó thực chất là yêu cầu từ consumer tới provider. Semantics giúp consumer biết message có thể retry, replay hoặc được xem như sự kiện bất biến hay không.

## 18. Request/reply bất đồng bộ

Một request/reply flow có thể diễn ra qua hai channels:

~~~text
client
  |
  | InventoryReservationRequested
  v
inventory.commands
  |
  v
inventory-service
  |
  | InventoryReservationResult
  v
inventory.replies
  |
  v
client
~~~

Correlation ID liên kết reply với request. Tài liệu nên mô tả:

- Request message schema.
- Request channel.
- Reply channel hoặc reply address convention.
- Correlation ID location.
- Timeout/expiry policy nếu là behavior được công bố.
- Error/rejection message semantics.

AsyncAPI có thể mô tả operations và message relationships; chi tiết request/reply và bindings cần tuân theo model của version đang dùng. Không giả định chỉ có một field replyTo là đủ cho mọi broker.

## 19. Kafka-specific considerations

Với Kafka, một channel thường ánh xạ tới topic. Nhưng message behavior còn có thể phụ thuộc:

- Record key.
- Partitioning.
- Ordering trong partition.
- Consumer group.
- Retention/compaction.
- Headers.
- Serialization.
- Retry và dead-letter policy.

AsyncAPI Kafka bindings có thể mô tả một số thông tin đặc thù. Không phải mọi property vận hành đều nên đưa vào API contract; retention, ACL và cluster policies có thể được quản lý ở platform configuration.

### Record key có ý nghĩa contract

Nếu consumer dựa vào key để bảo đảm các event của cùng SKU đi vào cùng partition, key strategy có thể là một phần quan trọng của integration. Nếu key chỉ là chi tiết triển khai không consumer nào phụ thuộc, không cần khóa contract vào nó.

Một schema payload có sku không tự động có nghĩa Kafka record key cũng là sku. Phải mô tả rõ và test producer thực sự đặt key đúng nếu consumer phụ thuộc.

## 20. RabbitMQ-specific considerations

RabbitMQ có exchange, queue, routing key và binding. Channel abstraction của AsyncAPI cần kết hợp binding phù hợp để mô tả các chi tiết này khi chúng ảnh hưởng tới consumer/provider contract.

Ví dụ khái niệm:

~~~text
Producer
  -> exchange: inventory.events
  -> routing key: inventory.reserved
  -> queue: fulfillment.inventory
  -> Consumer
~~~

Không đồng nhất:

- Exchange: điểm nhận message từ publisher.
- Routing key: thông tin định tuyến.
- Queue: nơi consumer nhận message.

Một tài liệu AsyncAPI nên cho biết giao diện logic và protocol-specific bindings cần thiết; chi tiết provisioning queue/exchange và quyền truy cập có thể được quản lý riêng theo platform.

## 21. Kết nối AsyncAPI với Spring Cloud Stream

Spring Cloud Stream cho phép ứng dụng Spring khai báo functions và bindings, còn AsyncAPI mô tả giao diện message độc lập với implementation.

Ví dụ producer:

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

Binding:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        inventoryEvents-out-0:
          destination: inventory.events
          content-type: application/json
~~~

AsyncAPI có thể mô tả:

- Server protocol Kafka.
- Channel address inventory.events.
- Operation send của inventory-service.
- Message InventoryReserved.
- Payload/header schemas.

Mapping:

| Spring Cloud Stream | AsyncAPI |
|---|---|
| Binder/server connection | Server/protocol |
| Binding destination | Channel address |
| Producer function/StreamBridge send | Operation send |
| Consumer function | Operation receive |
| Event DTO/message | Message payload schema |
| Message headers | Message headers schema |

Đây là mapping khái niệm. Binding name của Spring như inventoryEvents-out-0 không nhất thiết là channel address trong AsyncAPI. Cần tài liệu hóa cả tên binding nếu người vận hành/developer cần, nhưng không thay thế destination.

## 22. Ví dụ consumer Spring nhận message

~~~java
@Configuration
public class InventoryEventFunctions {

    @Bean
    Consumer<InventoryReserved> onInventoryReserved(
            FulfillmentService fulfillmentService
    ) {
        return event -> fulfillmentService.prepareShipment(
            event.reservationId(),
            event.sku(),
            event.quantity()
        );
    }
}
~~~

Binding:

~~~yaml
spring:
  cloud:
    function:
      definition: onInventoryReserved
    stream:
      bindings:
        onInventoryReserved-in-0:
          destination: inventory.events
          group: fulfillment-service
          content-type: application/json
~~~

AsyncAPI cho consumer fulfillment-service có operation receive trên channel inventory.events và message InventoryReserved.

Producer và consumer có thể dùng chung message schema nhưng có operations khác nhau. Nếu consumer chỉ dùng một tập con fields, contract tests vẫn cần xác định field nào thực sự bắt buộc với consumer behavior; schema của provider không nên bắt mọi consumer phụ thuộc tất cả field.

## 23. AsyncAPI và Spring Cloud Contract

Spring Cloud Contract (SCC) cung cấp DSL và generated tests/stubs cho HTTP và message interactions theo workflow hỗ trợ. AsyncAPI là tài liệu đặc tả API bất đồng bộ.

Hai công cụ có thể bổ sung cho nhau:

| Mục tiêu | AsyncAPI | Spring Cloud Contract |
|---|---|---|
| Công bố channels và operations | Có | Không phải mục đích chính |
| Mô tả message payload/header schema | Có | Có thể mô tả expected message trong contract DSL |
| Sinh provider-side verification tests | Không tự thực thi chỉ từ tài liệu | Có |
| Tạo stubs theo workflow SCC | Không tự làm điều đó | Có |
| Mô tả protocol/server/bindings | Có | Phụ thuộc test setup, không phải mô hình API tổng quát tương đương |
| Kiểm tra behavior implementation | Cần công cụ/test khác | Generated tests có thể xác minh provider |

Một cách làm:

1. Dùng AsyncAPI để công bố giao diện event.
2. Dùng SCC message contracts để xác minh provider thực sự phát message đúng.
3. Dùng consumer tests để kiểm tra consumer deserialize và xử lý message.
4. Dùng broker integration tests cho partition, group, security, retry và delivery semantics.

Không tuyên bố file AsyncAPI hợp lệ đồng nghĩa provider runtime đã đáp ứng contract. Validation document và verification implementation là hai việc riêng.

## 24. AsyncAPI và Pact message contracts

Pact message testing theo consumer-driven contract: consumer mô tả message mà nó cần, provider xác minh message production tương ứng. AsyncAPI thường mô tả API/message interface rộng hơn cho nhiều bên.

| Khía cạnh | AsyncAPI | Pact message |
|---|---|---|
| Trọng tâm | Mô tả API bất đồng bộ, channels, operations, messages | Expectations cụ thể của consumer |
| Schema | Message headers/payload schema | Message contents và matching rules theo Pact |
| Consumer/provider relationship | Có thể mô tả operations ở các ứng dụng | Explicit consumer/provider pacticipants |
| Verification | Cần tooling/test strategy tích hợp | Provider message verification của Pact SDK |
| Registry | Có thể lưu document trong repo/portal/registry | Pact Broker lưu Pact artifacts và verification results |

Một tổ chức có thể dùng cả hai:

- AsyncAPI làm tài liệu giao diện công bố.
- Pact để kiểm tra các consumer expectations cụ thể.

Không tự chuyển một AsyncAPI document thành Pact contract rồi giả định đã có consumer verification. Hai artifact có mô hình, semantics và workflow khác nhau.

## 25. Schema formats và JSON Schema

AsyncAPI có thể dùng schema formats khác nhau tùy message và tooling, chẳng hạn JSON Schema, Avro hoặc schema format khác được hỗ trợ. payload mô tả schema của nội dung; headers mô tả schema của metadata.

Với JSON, JSON Schema thường là lựa chọn dễ tiếp cận:

~~~yaml
payload:
  type: object
  required:
    - sku
    - quantity
  properties:
    sku:
      type: string
    quantity:
      type: integer
      minimum: 1
~~~

Với Avro hoặc format khác, cách khai báo và tooling support khác nhau. Cần xác định schema registry, serializer/deserializer và compatibility rules của hệ thống.

Không giả định tất cả AsyncAPI tools đều validate mọi schema format như nhau. Tài liệu có thể parse được nhưng validator hoặc code generator không hỗ trợ một dialect/format cụ thể.

## 26. Thay đổi schema và tương thích consumer

Một thay đổi payload có thể tương thích hoặc phá vỡ tùy cách consumer đọc message.

| Thay đổi | Rủi ro thường gặp |
|---|---|
| Thêm optional field | Thường ít rủi ro nếu consumer bỏ qua field lạ |
| Thêm required field | Có thể phá producer cũ hoặc consumer schema strict |
| Xóa field đang được consumer dùng | Breaking change |
| Đổi field name | Breaking change |
| Đổi type string sang integer | Có thể phá deserialization và logic |
| Thu hẹp enum values | Có thể phá consumer gặp giá trị mới |
| Mở rộng enum values | Consumer strict có thể fail nếu không có unknown-case handling |
| Đổi nullable thành non-null | Có thể phá consumer dựa vào null |
| Đổi semantics nhưng giữ cùng type | Có thể phá logic mà schema validator không phát hiện |
| Đổi channel address | Có thể khiến consumer không nhận được message |

Đây là hướng đánh giá chung, không phải quy tắc bảo đảm cho mọi serializer/schema registry. Compatibility phụ thuộc backward/forward policy, cách consumer deserialize, unknown fields, enum handling và semantics nghiệp vụ.

### Producer và consumer compatibility

- **Backward compatibility:** consumer mới vẫn đọc được messages do producer cũ tạo.
- **Forward compatibility:** consumer cũ vẫn xử lý được messages do producer mới tạo.

Tổ chức phải xác định hướng compatibility cần bảo đảm. Một thay đổi có thể backward-compatible nhưng không forward-compatible.

## 27. Required, optional và nullable

Ba trạng thái cần phân biệt:

1. **Required:** field bắt buộc xuất hiện theo schema.
2. **Optional:** field có thể vắng mặt.
3. **Nullable:** field có thể xuất hiện với giá trị null nếu schema cho phép.

Ví dụ:

~~~yaml
type: object
required:
  - sku
properties:
  sku:
    type: string
  description:
    type: string
  discontinuedAt:
    type:
      - string
      - 'null'
    format: date-time
~~~

Trong ví dụ này, sku bắt buộc; description có thể vắng mặt; discontinuedAt có thể vắng mặt và nếu xuất hiện thì có thể là string hoặc null theo schema dialect đang dùng.

Cú pháp nullable phụ thuộc JSON Schema dialect/schema format mà AsyncAPI document chọn. Khi chuyển dialect hoặc dùng validator khác, phải kiểm tra lại. Không coi optional và nullable là một.

## 28. Correlation, ordering và delivery semantics

Schema mô tả dữ liệu, nhưng message-driven systems còn có các behavior runtime:

- Ordering.
- At-least-once/at-most-once/exactly-once semantics.
- Duplicate delivery.
- Retry và dead-letter handling.
- Partitioning.
- Message expiry/retention.

AsyncAPI và protocol bindings có thể mô tả một phần thông tin tùy protocol, nhưng không thay thế toàn bộ cấu hình vận hành và kiểm thử runtime.

Consumer nên được thiết kế idempotent nếu broker có thể redeliver. Contract test có thể xác minh event identifier hoặc correlation fields, nhưng cần integration tests để kiểm tra duplicate/retry behavior.

Không hứa “mỗi event chỉ được nhận đúng một lần” chỉ dựa trên một schema AsyncAPI. Delivery guarantee thuộc transport, configuration và application processing semantics.

## 29. Error messages và dead-letter flows

Một hệ thống event nên công bố behavior khi xử lý thất bại:

- Producer có phát event rejection không?
- Consumer có gửi error message hoặc reply không?
- Message lỗi có được retry?
- Sau số lần retry, có chuyển dead-letter channel?

Nếu các behavior đó là phần tích hợp giữa teams, mô tả channels/messages tương ứng:

~~~text
inventory.commands
inventory.events
inventory.errors
inventory.dead-letter
~~~

Không nhất thiết mọi ứng dụng đều cần channel riêng cho lỗi. Nếu retry/DLQ hoàn toàn là chi tiết vận hành nội bộ, có thể quản lý trong platform configuration. Nếu consumer hoặc vận hành cần đọc error event, đó là một interface cần mô tả rõ.

Schema error message nên có stable fields như errorCode, message, correlationId và originalMessageId khi consumer thực sự cần. Tránh công bố stack trace hoặc dữ liệu nhạy cảm trong payload lỗi.

## 30. Tổ chức AsyncAPI files trong repository

Một layout ví dụ:

~~~text
inventory-service/
├── src/main/java/
├── src/test/java/
├── src/test/resources/contracts/
└── docs/
    └── asyncapi/
        ├── inventory-events-asyncapi.yml
        └── schemas/
            ├── inventory-reserved.yml
            └── inventory-rejected.yml
~~~

Đây là convention tổ chức dự án, không phải thư mục bắt buộc của AsyncAPI. Có thể đặt document trong api/, spec/ hoặc repository chuyên biệt nếu team có quy ước.

Nguyên tắc:

- Có một source of truth rõ ràng.
- References tới schemas không bị đứt.
- Tên file thể hiện service/API boundary.
- Version và ownership có người chịu trách nhiệm.
- Generated files được phân biệt với source document.
- Không copy một schema vào nhiều nơi rồi sửa độc lập.

Nếu dùng shared schema repository, cần pin version/revision để build tái lập và tránh lấy schema mới ngoài ý muốn.

## 31. Validate AsyncAPI document trong CI

Một pipeline có thể thực hiện:

1. Parse YAML/JSON và xác nhận cú pháp.
2. Validate document theo AsyncAPI version khai báo.
3. Resolve $ref và phát hiện references bị thiếu.
4. Kiểm tra schema/examples nếu tooling hỗ trợ.
5. Kiểm tra naming/ownership conventions.
6. Phân tích breaking changes so với version đã phát hành.
7. Chạy provider message contract tests.
8. Chạy consumer tests và broker integration tests phù hợp.

Sơ đồ:

~~~mermaid
flowchart TD
    A["AsyncAPI source + schemas"] --> B["Parse và validate specification"]
    B --> C{"Document hợp lệ?"}
    C -->|Không| D["Fail CI, sửa document"]
    C -->|Có| E["Schema/examples và compatibility checks"]
    E --> F["SCC/Pact provider verification"]
    F --> G["Consumer tests"]
    G --> H["Broker integration tests khi cần"]
    H --> I["Publish document/artifacts"]
~~~

Một document hợp lệ không chứng minh provider gửi đúng message. Ngược lại, một provider test pass cho một sample cũng không chứng minh AsyncAPI document đầy đủ mọi operations. CI nên kiểm tra cả mô tả và implementation.

## 32. Ví dụ AsyncAPI cho producer và consumer

Giả sử inventory-service phát InventoryReserved và fulfillment-service nhận event.

### Producer view

~~~yaml
asyncapi: 3.0.0
info:
  title: Inventory Producer API
  version: 1.0.0
servers:
  kafka:
    host: kafka.internal:9092
    protocol: kafka
channels:
  inventoryEvents:
    address: inventory.events
    messages:
      InventoryReserved:
        $ref: '#/components/messages/InventoryReserved'
operations:
  publishInventoryReserved:
    action: send
    channel:
      $ref: '#/channels/inventoryEvents'
    messages:
      - $ref: '#/channels/inventoryEvents/messages/InventoryReserved'
components:
  messages:
    InventoryReserved:
      name: InventoryReserved
      contentType: application/json
      payload:
        type: object
        required: [reservationId, sku, quantity]
        properties:
          reservationId:
            type: string
          sku:
            type: string
          quantity:
            type: integer
~~~

### Consumer view

~~~yaml
asyncapi: 3.0.0
info:
  title: Fulfillment Consumer API
  version: 1.0.0
servers:
  kafka:
    host: kafka.internal:9092
    protocol: kafka
channels:
  inventoryEvents:
    address: inventory.events
    messages:
      InventoryReserved:
        $ref: '#/components/messages/InventoryReserved'
operations:
  receiveInventoryReserved:
    action: receive
    channel:
      $ref: '#/channels/inventoryEvents'
    messages:
      - $ref: '#/channels/inventoryEvents/messages/InventoryReserved'
components:
  messages:
    InventoryReserved:
      name: InventoryReserved
      contentType: application/json
      payload:
        type: object
        required: [reservationId, sku, quantity]
        properties:
          reservationId:
            type: string
          sku:
            type: string
          quantity:
            type: integer
~~~

Hai document mô tả hai phía của cùng boundary. Trong thực tế, có thể có một document API chung chứa cả send và receive operations hoặc mỗi application sở hữu một document riêng. Chọn theo ownership và cách publish tài liệu.

Nếu producer và consumer cùng tham chiếu một shared message schema, việc thay đổi schema cần được review với cả hai phía.

## 33. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Nhầm channel với message | Không biết địa chỉ và payload khác nhau thế nào | Tách channel address và message object |
| Nhầm binding name với channel address | Tài liệu không khớp Spring configuration | Ghi rõ mapping binding-to-destination |
| Nhầm asyncapi format version với event version | Versioning sai mục đích | Tách specification/document/schema versions |
| Chuyển 2.x sang 3.x chỉ bằng đổi version | Document không hợp lệ hoặc mất operation | Migrate structure và validate |
| Không khai báo required fields | Consumer không biết field nào bắt buộc | Dùng schema required và tests |
| Dùng example không khớp schema | Tài liệu gây hiểu nhầm | Validate examples |
| Ghi secret vào server/security config | Lộ credentials | Dùng external secret management |
| Công bố mọi broker headers | Contract gắn chặt implementation | Chỉ mô tả metadata consumer cần |
| Cho rằng AsyncAPI tự verify provider | False confidence | Dùng SCC/Pact/provider tests |
| Cho rằng Test Binder chứng minh broker production | Bỏ sót protocol semantics | Có broker integration coverage |
| Đổi channel address mà không migration consumer | Consumer ngừng nhận message | Compatibility review và migration plan |
| Reuse schema khác semantics | Consumer hiểu sai field | Chỉ reuse khi meaning tương đương |

## 34. Bài tập thực hành: đặc tả InventoryReserved

**Bối cảnh:** inventory-service là producer Spring Boot, fulfillment-service là consumer. Producer phát event sau khi giữ hàng thành công.

Payload mẫu:

~~~json
{
  "reservationId": "R-42",
  "sku": "SKU-42",
  "quantity": 2,
  "reservedAt": "2026-12-12T10:15:30Z"
}
~~~

### Yêu cầu

1. Tạo AsyncAPI 3.x document cho producer.
2. Khai báo Kafka server và channel inventory.events.
3. Khai báo operation send tên publishInventoryReserved.
4. Khai báo message InventoryReserved có payload schema.
5. Thêm headers correlationId và eventVersion.
6. Định nghĩa correlation ID location.
7. Tạo consumer operation receiveInventoryReserved.
8. Giải thích mapping giữa Spring binding inventoryEvents-out-0 và channel address inventory.events.
9. Đánh giá tác động khi quantity đổi từ integer sang string.
10. Đề xuất CI stages để validate AsyncAPI và verify provider/consumer behavior.

### Bảng thiết kế gợi ý

| Thành phần | Giá trị đề xuất |
|---|---|
| Server | kafka.internal:9092 |
| Protocol | kafka |
| Channel | inventory.events |
| Producer operation | publishInventoryReserved, action send |
| Consumer operation | receiveInventoryReserved, action receive |
| Message | InventoryReserved |
| Payload fields | reservationId, sku, quantity, reservedAt |
| Headers | correlationId, eventVersion |

### Câu hỏi thảo luận

- Vì sao document hợp lệ không chứng minh provider đã publish message?
- Vì sao một schema pass không chứng minh consumer xử lý đúng nghiệp vụ?
- Khi nào cần SCC message contract, khi nào cần Pact message contract?
- Khi nào Test Binder đủ, khi nào cần Kafka integration test?
- Làm thế nào rollout schema mới mà consumer cũ vẫn hoạt động?

## 35. Checklist trước khi công bố AsyncAPI

- [ ] Đã chọn rõ AsyncAPI 2.x hay 3.x và cấu trúc đúng version.
- [ ] info có title, version và description có ý nghĩa.
- [ ] Servers khai báo protocol/host phù hợp môi trường.
- [ ] Không chứa credentials hoặc secret thật.
- [ ] Channels có address và owner rõ ràng.
- [ ] Operations mô tả đúng ứng dụng send hay receive.
- [ ] Operations tham chiếu đúng channels và messages.
- [ ] Message names có semantics rõ.
- [ ] Payload schema mô tả required/optional/nullability đúng.
- [ ] Headers schema chỉ chứa metadata có ý nghĩa với consumer.
- [ ] Content type và schema format phù hợp serializer.
- [ ] Correlation ID location được mô tả nếu dùng.
- [ ] Examples tuân thủ schema và không chứa dữ liệu thật.
- [ ] Bindings được thêm khi protocol-specific behavior cần công bố.
- [ ] References được resolve và không có file/schema bị thiếu.
- [ ] Version của AsyncAPI format không bị nhầm với document/event version.
- [ ] Compatibility review có producer và consumer owners.
- [ ] CI validate document và schema.
- [ ] Provider contract tests xác minh implementation thực tế.
- [ ] Consumer tests kiểm tra deserialize và behavior cần thiết.
- [ ] Broker integration tests bao phủ transport semantics có rủi ro.
- [ ] Có quy trình deprecation/migration khi channel hoặc message thay đổi.

## 36. Tổng kết

**AsyncAPI cho kênh, thao tác và cấu trúc thông điệp** cung cấp mô hình chung để mô tả giao diện bất đồng bộ giữa producer và consumer. Server chỉ ra hệ thống messaging; channel chỉ ra địa chỉ trao đổi; operation xác định ứng dụng gửi hay nhận; message mô tả headers, payload, content type và metadata. Schemas giúp các nhóm thống nhất cấu trúc dữ liệu, còn bindings bổ sung thông tin đặc thù của Kafka, RabbitMQ hoặc protocol khác khi cần.

AsyncAPI 2.x đặt publish/subscribe operations bên trong channel, trong khi 3.x tách operations thành cấu trúc riêng với action send/receive và references tới channels/messages. Khi chọn hoặc chuyển version, cần giữ đúng cấu trúc và validate document thay vì chỉ sửa trường version.

Trong Java/Spring, AsyncAPI có thể mô tả giao diện mà Spring Cloud Stream triển khai qua bindings, functions và message DTOs. Để bảo vệ behavior thực tế, kết hợp document/schema validation với Spring Cloud Contract hoặc Pact message verification, consumer tests và broker integration tests. Như vậy tài liệu API, message contract và implementation có bằng chứng tương ứng, giúp thay đổi channel hoặc payload được đánh giá trước khi ảnh hưởng tới các consumer đang hoạt động.
