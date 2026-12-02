# Properties chuẩn và headers tùy chỉnh trong AMQP

## 1. Mục tiêu bài học

Khi một ứng dụng Java gửi dữ liệu qua RabbitMQ, thứ xuất hiện ở phía consumer không chỉ là chuỗi JSON hay mảng byte. Một message AMQP 0-9-1 có **body** và các **properties** mô tả dữ liệu, thời hạn, định danh, độ ưu tiên, địa chỉ phản hồi. Trong nhóm properties có một **headers table** để ứng dụng đưa thêm metadata phù hợp với hợp đồng trao đổi.

Phân biệt đúng **properties chuẩn**, **headers tùy chỉnh**, **envelope/routing metadata** và **body** giúp các dịch vụ hiểu message nhất quán, tránh dùng sai thuộc tính khi thiết kế exchange, queue, binding, routing hoặc request/reply. Đây cũng là cơ sở cho publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải và quan sát hệ thống.

Trong chương **Cấu trúc thông điệp** của module RabbitMQ, sau bài này bạn có thể:

1. Chỉ ra thành phần nào thuộc BasicProperties và thành phần nào chỉ có khi broker giao message.
2. Nêu ý nghĩa và điều kiện sử dụng các properties như `content_type`, `delivery_mode`, `message_id`, `correlation_id`, `reply_to`, `expiration` và `priority`.
3. Phân biệt metadata chuẩn với các cặp khóa–giá trị trong `headers`.
4. Thiết lập, publish và đọc properties/headers bằng RabbitMQ Java Client và Spring AMQP.
5. Giải thích khi nào một header có tác động tới headers exchange và khi nào hoàn toàn không liên quan đến routing.
6. Tránh nhầm metadata ứng dụng với thông tin do RabbitMQ quản lý như `x-death` hoặc thông tin delivery như `redelivered`.
7. Đề xuất cấu trúc message dễ mở rộng, có thể kiểm chứng, bảo mật và quan sát được.

## 2. Message AMQP gồm những lớp thông tin nào?

Xét sự kiện một đơn hàng đã được tạo:

~~~json
{
  "eventId": "evt-102",
  "orderId": "O-102",
  "totalAmount": 450000,
  "currency": "VND"
}
~~~

Phần JSON trên chỉ là **payload/body**. Khi publish, publisher còn chọn exchange và routing key, đồng thời có thể gửi các BasicProperties.

~~~mermaid
flowchart TB
    P["Publisher Java / Spring AMQP"] --> PUB["basic.publish<br/>exchange = domain.events<br/>routing key = order.created"]
    PUB --> B
    PUB --> BP
    subgraph MSG["Message"]
      B["Body: UTF-8 bytes<br/>JSON orderId, totalAmount, ..."]
      BP["BasicProperties<br/>content_type, message_id,<br/>delivery_mode, correlation_id, ..."]
      HT["headers table<br/>schemaVersion=1<br/>source=order-service"]
      BP --> HT
    end
    B --> EX["Exchange + bindings"]
    BP --> EX
    EX --> Q["Queue"]
    Q --> D["Delivery tới consumer<br/>delivery tag, redelivered,<br/>consumer tag, exchange, routing key"]
~~~

**Bốn khái niệm cần tách biệt:**

| Thành phần | Ví dụ | Ai thiết lập/chịu trách nhiệm? |
| --- | --- | --- |
| **Publish envelope** | Exchange `domain.events`, routing key `order.created`, cờ `mandatory` | Publisher truyền qua lệnh publish |
| **BasicProperties** | `content_type=application/json`, `message_id=evt-102`, `delivery_mode=2` | Chủ yếu publisher chọn khi publish |
| **Custom headers** | `schemaVersion=1`, `source=order-service` | Publisher đưa vào trường `headers` của BasicProperties |
| **Body** | Dãy byte UTF-8 chứa JSON | Publisher serialize và consumer deserialize |
| **Delivery metadata** | `deliveryTag=7`, `redelivered=true`, `consumerTag=...` | Broker/client cung cấp khi message được giao |

Dòng **delivery metadata** là dữ liệu của *lần giao*, không phải trường BasicProperties có sẵn trong message khi publish. Chẳng hạn `deliveryTag` chỉ có ý nghĩa trong **channel consumer đã nhận message đó**.

**Quan trọng:** RabbitMQ thông thường định tuyến dựa vào **exchange, routing key và binding**, chứ không đọc JSON body để tự quyết định queue. Với exchange kiểu `headers`, broker có thể xét một số header, nhưng đó là cơ chế cụ thể của exchange loại này.

## 3. BasicProperties là gì?

AMQP 0-9-1 định nghĩa một tập **Basic content properties** dành cho message. Trong RabbitMQ Java Client, chúng xuất hiện qua `com.rabbitmq.client.AMQP.BasicProperties`; Spring AMQP biểu diễn các trường thường dùng qua `org.springframework.amqp.core.MessageProperties`.

Đây là metadata ở mức **giao thức**, nhưng phần lớn giá trị mang **ý nghĩa quy ước ứng dụng**. RabbitMQ không tự sinh mọi ID hoặc kiểm tra dữ liệu JSON tương ứng với `content_type`.

### 3.1. Các trường BasicProperties chuẩn

| Property AMQP 0-9-1 | Ý nghĩa và cách dùng | Lưu ý quan trọng |
| --- | --- | --- |
| `content_type` | Kiểu nội dung như `application/json`, `text/plain` | Broker không tự xác minh body đúng định dạng |
| `content_encoding` | Cách mã hóa/chuyển đổi nội dung, ví dụ `utf-8` hoặc `gzip` theo hợp đồng | Đừng nhầm charset với nén; consumer phải xử lý nhất quán |
| `headers` | Bảng metadata khóa–giá trị mở rộng | Không phải là trường JSON body; kiểu dữ liệu chịu quy tắc AMQP field table |
| `delivery_mode` | `1` = non-persistent, `2` = persistent | Không phải bảo đảm xử lý nghiệp vụ đúng một lần |
| `priority` | Độ ưu tiên message | Chỉ có tác dụng theo khả năng/cấu hình của loại queue |
| `correlation_id` | Ghép request với reply hoặc liên hệ nghiệp vụ | Ứng dụng phải thiết lập và duy trì |
| `reply_to` | Địa chỉ dành cho reply khi dùng request/reply | Không tự sinh phản hồi; chỉ có ý nghĩa khi responder xử lý |
| `expiration` | TTL theo message, dưới dạng **chuỗi số mili giây** | Message hết hạn không tự trở thành lịch hẹn xử lý chính xác |
| `message_id` | ID của message | Broker không mặc định tạo ID duy nhất hoặc tự loại message trùng |
| `timestamp` | Mốc thời gian do publisher cung cấp | Không tự đồng nghĩa thời gian broker nhận message |
| `type` | Tên loại message theo hợp đồng ứng dụng | Không có schema validation tự động tại broker |
| `user_id` | Định danh user ở mức property | RabbitMQ kiểm tra tương quan với user được xác thực khi dùng trường này |
| `app_id` | Tên hoặc mã ứng dụng phát message | Giá trị hỗ trợ quan sát, không phải chứng nhận nguồn tin cậy |
| `cluster_id` | Trường lịch sử của AMQP 0-9-1 | Hầu như không dùng cho thiết kế ứng dụng RabbitMQ hiện đại |

**Tên trong Java/Spring thường là camelCase:** `contentType`, `correlationId`, `messageId`, `replyTo`, `deliveryMode`; khi thảo luận giao thức thường viết `content_type`, `correlation_id`, `message_id`. Đừng tạo hai trường trùng ý nghĩa nếu không cần.

Một số properties **không có giá trị mặc định do publisher thiết lập**: ví dụ, Java Client gửi `messageId=null` khi không có ID, và broker không tự điền ID như một message UUID.

### 3.2. Phân nhóm theo mục đích

| Mục đích | Các property tiêu biểu |
| --- | --- |
| Giải mã/đọc payload | `content_type`, `content_encoding`, `type` |
| Định danh, truy vết | `message_id`, `correlation_id`, `timestamp`, `app_id` |
| Request/reply | `reply_to`, `correlation_id` |
| Độ bền và vòng đời | `delivery_mode`, `expiration` |
| Ưu tiên xử lý | `priority` |
| Mở rộng hợp đồng | `headers` |

Với RabbitMQ, một property **có thể ảnh hưởng broker** (ví dụ TTL hoặc persistent delivery) trong khi property khác **chủ yếu phục vụ ứng dụng** (ví dụ `type`, `app_id`). Cần đọc hợp đồng cụ thể thay vì cho rằng mọi trường đều được broker hiểu.

## 4. Ba property thường bị nhầm: content_type, type và headers

### 4.1. `content_type` nói cách diễn giải body

Publisher gửi:

~~~text
content_type = application/json
content_encoding = utf-8
body = {"orderId":"O-102","totalAmount":450000}
~~~

Consumer hiểu đây là dữ liệu JSON có biểu diễn ký tự UTF-8. Nhưng **RabbitMQ không chuyển JSON thành Java object** giúp bạn. Việc parse và kiểm tra schema do Java/Spring converter hoặc mã consumer thực hiện.

Nếu body là protobuf, bạn có thể dùng một media type phù hợp như `application/protobuf` theo hợp đồng của hệ thống. Hai service phải thống nhất loại payload và cách deserialize trước khi trao đổi.

### 4.2. `type` mô tả message theo ngữ nghĩa ứng dụng

~~~text
type = order.created.v1
content_type = application/json
~~~

`type` cho consumer biết **loại thông điệp**; `content_type` cho biết **định dạng**. Hai message `order.created.v1` và `payment.succeeded.v1` có thể cùng mang `application/json` nhưng có schema khác nhau.

RabbitMQ không tự động từ chối message nếu `type` ghi `order.created.v1` mà body lại chứa một đối tượng khác. Consumer phải validate.

### 4.3. `headers` là vùng metadata tùy chỉnh

~~~text
headers:
  schemaVersion: 1
  source: "order-service"
  tenantCode: "tenant-a"
  traceId: "trace-93a7"
~~~

Header phù hợp cho thông tin liên quan đến cách tiếp nhận hoặc diễn giải message nhưng không nhất thiết là dữ liệu nghiệp vụ cốt lõi. Ví dụ `schemaVersion`, `source` hoặc mã truy vết có thể được nhiều service dùng chung.

Ngược lại, `orderId`, `customerAddress` hoặc danh sách hàng hóa thường thuộc **body** vì chúng là dữ liệu nghiệp vụ mà consumer cần xử lý. Ranh giới chính xác phụ thuộc hợp đồng; không nên đưa toàn bộ payload lên headers.

### 4.4. Một ví dụ đối chiếu

| Trường cần truyền | Chỗ đặt hợp lý | Lý do |
| --- | --- | --- |
| `orderId` | Body | Dữ liệu nghiệp vụ trực tiếp |
| `totalAmount` | Body | Thuộc trạng thái đơn hàng |
| `content_type` | Standard property | Mô tả định dạng body |
| `message_id` | Standard property | ID phục vụ truy vết/khử trùng lặp phía ứng dụng |
| `type` | Standard property | Loại sự kiện hoặc command |
| `schemaVersion` | Custom header hoặc trường envelope của payload | Phiên bản hợp đồng do ứng dụng quản lý |
| `correlation_id` | Standard property | Ghép request/reply hoặc liên kết một chuỗi xử lý |
| `traceId` | Custom header | Theo dõi request qua các service |
| `reply_to` | Standard property khi có reply | Địa chỉ gửi kết quả |
| `routing key` | Tham số publish, không thuộc BasicProperties | Exchange dùng để chọn routing |

## 5. Kiểu dữ liệu và quy tắc đặt tên trong headers

### 5.1. Headers là AMQP field table, không phải JSON tùy ý

Trong Java Client, custom headers được cung cấp qua `Map<String, Object>`. Giao thức AMQP field table hỗ trợ một tập các kiểu như:

- Chuỗi theo kiểu `longstr` của AMQP.
- Boolean; các kiểu số nguyên và số thực/decimal được hỗ trợ.
- Byte array, timestamp.
- Array/list và table/map lồng nhau trong giới hạn kiểu được thư viện hỗ trợ.
- Giá trị null theo khả năng biểu diễn của field table.

**Không đưa trực tiếp mọi loại Java object vào `headers`.** Ví dụ `LocalDateTime`, entity JPA hay object tự viết thường phải chuyển đổi sang kiểu mà Java Client hiểu (chuỗi ISO-8601, số nguyên, byte array hoặc field table hợp lệ).

Khi **đọc lại**, một số giá trị AMQP long string có thể được Java Client biểu diễn bằng `LongString` thay vì Java `String` thông thường. Đừng cast mọi header thành `String` hoặc `Integer` nếu hợp đồng chưa thống nhất kiểu và bộ converter.

~~~java
Map<String, Object> headers = Map.of(
    "schemaVersion", 1,
    "source", "order-service",
    "traceId", "trace-93a7"
);
~~~

Đối với metadata timestamp, nếu cần ngày giờ mang ý nghĩa nghiệp vụ và yêu cầu độ chính xác cao, nên quy định định dạng rõ ràng như ISO-8601 trong body hoặc header chuỗi. Property AMQP `timestamp` có độ phân giải theo giây và thường phù hợp với metadata mức thông điệp.

### 5.2. Quy ước đặt tên

Một hợp đồng đơn giản, nhất quán:

| Nhóm | Gợi ý |
| --- | --- |
| Phiên bản schema | `schemaVersion` hoặc `schema-version`, thống nhất trên toàn hệ thống |
| Dịch vụ nguồn | `sourceService` |
| Tracing | `traceId` hoặc các trace-context headers tiêu chuẩn nếu hệ thống dùng OpenTelemetry |
| Tenant | `tenantCode` nếu cần để định tuyến logic/kiểm tra quyền |
| Tùy chọn xử lý | `processingMode`, `businessRegion` khi có hợp đồng rõ |

Lưu ý:

1. Chọn **một** cách đặt tên (camelCase hoặc kebab-case) và dùng nhất quán; key là chuỗi nên khác biệt chữ hoa/chữ thường dễ làm consumer đọc sai.
2. Header không nên chứa secret, access token, password, dữ liệu cá nhân không cần thiết hoặc toàn bộ object nghiệp vụ.
3. Giới hạn số lượng và kích thước headers; header lớn gây tăng lưu lượng, bộ nhớ và chi phí chuyển message.
4. Phân biệt tên header do ứng dụng đặt và tên do thư viện/broker sử dụng. Tránh tự ghi đè `x-death`, `x-delivery-count`, `__TypeId__` nếu không hiểu rõ ý nghĩa của chúng.
5. Header **không đáng tin tuyệt đối** chỉ vì có tên `sourceService` hay `tenantCode`. Consumer phải kiểm tra quyền và hợp đồng, đặc biệt trong hệ thống đa tenant.

### 5.3. Chọn property chuẩn trước khi tạo header tương đương

Đừng tự thêm các header sau trừ khi có lý do tương thích rõ ràng:

~~~text
headers:
  messageId: "evt-102"
  replyTo: "reply.q"
  ttl: 30000
  priority: 5
~~~

AMQP đã có `message_id`, `reply_to`, `expiration` và `priority`. RabbitMQ **không** mặc nhiên dùng bốn custom header ví dụ trên để thực hiện tính năng tương ứng. Đặt vào property chuẩn giúp broker và thư viện sử dụng đúng cơ chế đã định.

## 6. Property ảnh hưởng trực tiếp đến độ bền, TTL và ưu tiên

### 6.1. `delivery_mode`: persistent không có nghĩa exactly-once

AMQP 0-9-1 có hai giá trị thường dùng:

| Giá trị | Ý nghĩa |
| --- | --- |
| `1` | Non-persistent message |
| `2` | Persistent message |

Một message persistent đi vào queue durable thường phù hợp khi cần giữ dữ liệu qua restart. Tuy nhiên, **chỉ đặt `delivery_mode=2` không bảo đảm toàn bộ luồng an toàn**:

- Queue phải được cấu hình bền vững phù hợp, và cơ chế bền vững khác nhau theo kiểu queue.
- Publisher nên dùng **publisher confirms** để theo dõi broker đã xác nhận publish.
- Consumer nên dùng acknowledgement đúng thời điểm, đồng thời xử lý được redelivery.
- Ứng dụng vẫn phải có **idempotency**; persistent message không đồng nghĩa chỉ thực hiện nghiệp vụ đúng một lần.

Quorum queue và classic queue có cơ chế lưu trữ khác nhau. Lựa chọn loại queue, policy, cấu hình replication và trạng thái cluster ảnh hưởng độ an toàn của dữ liệu; `delivery_mode` không thể thay thế thiết kế đó.

### 6.2. `expiration`: TTL của từng message

Ví dụ:

~~~text
expiration = "30000"
~~~

Đây là **chuỗi chứa số mili giây**, nghĩa là message có TTL 30 giây. Khi TTL hết hạn trước khi message được xử lý theo cơ chế của queue, broker có thể loại bỏ message hoặc dead-letter nó **nếu đã cấu hình DLX phù hợp**.

Cần tránh ba nhầm lẫn:

1. `expiration` là property của **từng message**; TTL ở queue (`message-ttl`/`x-message-ttl`) là cấu hình ở **mức queue/policy**.
2. Message TTL **không phải bộ lập lịch** đảm bảo consumer nhận đúng thời điểm 30 giây sau; thời điểm xác định và loại message đã hết hạn còn chịu ảnh hưởng cách queue hoạt động.
3. Nếu không có DLX thích hợp, message hết hạn có thể bị loại bỏ thay vì xuất hiện ở “retry queue”.

Không dùng TTL thay cho timeout request/reply ở phía người gọi: requester vẫn cần giới hạn thời gian chờ và xử lý kết quả chưa xác định.

### 6.3. `priority`: có điều kiện, không phải lệnh ưu tiên toàn cục

Ví dụ:

~~~text
priority = 5
~~~

Giá trị này **không** bảo đảm được xử lý trước mọi message có `priority=1`. Cần queue có hỗ trợ và cấu hình ưu tiên phù hợp; thứ tự còn bị ảnh hưởng bởi message đã được giao cho consumer, prefetch và cách các loại queue hỗ trợ priority theo phiên bản.

Không tự thêm priority rồi cho rằng publisher có thể ép consumer xử lý message khẩn cấp. Hãy kiểm chứng hành vi với **đúng loại queue** và tải thực tế.

## 7. Correlation ID, Message ID, Reply-To và tracing

### 7.1. Phân biệt các loại định danh

| Metadata | Vai trò | Ví dụ |
| --- | --- | --- |
| `message_id` | Định danh một message do publisher phát | `evt-7a12` |
| `correlation_id` | Ghép một reply với request hoặc liên kết chuỗi nghiệp vụ | `req-903` |
| Custom `traceId` | Theo dõi luồng xuyên service | `trace-d9c8` |
| `orderId` trong body | Định danh đối tượng nghiệp vụ | `O-102` |

Các ID **có thể có liên quan** nhưng không đồng nghĩa với nhau. `message_id` phục vụ audit hoặc chống xử lý trùng *nếu ứng dụng thực hiện cơ chế lưu dấu*. `correlation_id` giúp bên chờ reply tìm đúng kết quả. Một trace ID có thể gắn nhiều message thuộc cùng lần xử lý.

RabbitMQ **không tự thực thi exactly-once** chỉ vì message có `message_id`.

### 7.2. Ví dụ request/reply

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant R as RabbitMQ
    participant I as Inventory Service
    O->>R: LookupInventory<br/>message_id=req-903<br/>correlation_id=req-903<br/>reply_to=order.reply
    R->>I: Delivery request
    I->>R: Reply kết quả<br/>correlation_id=req-903
    R-->>O: Delivery tới order.reply
    Note over O: Ghép reply theo correlation_id
~~~

Requester có thể đặt `reply_to` là queue phản hồi hoặc dùng cơ chế **Direct Reply-To** được RabbitMQ/Spring hỗ trợ. Responder cần trả reply đến địa chỉ đó và giữ `correlation_id` theo hợp đồng.

**Quan trọng:**

- `reply_to` **không tự tạo reply**, không tự xác minh việc xử lý thành công.
- `correlation_id` **không phải** publisher confirm hay consumer ack.
- Reply có thể đến muộn sau timeout hoặc bị mất tùy cơ chế reply; requester phải xử lý khi không nhận được câu trả lời.
- Direct Reply-To tối ưu việc phản hồi nhẹ nhưng có ngữ nghĩa at-most-once đối với reply; không dùng nó nếu cần giữ reply bền vững mà chưa đánh giá rủi ro.

### 7.3. Truy vết hệ thống

Khi nhận một message, consumer có thể ghi log:

~~~text
messageId=evt-7a12
correlationId=req-903
traceId=trace-d9c8
type=order.created.v1
routingKey=order.created
consumer=order-audit
~~~

**Tránh log toàn bộ body hoặc headers** nếu có dữ liệu nhạy cảm. Metadata có cấu trúc hỗ trợ quan sát publisher/consumer, dead-letter và retry mà không cần tiết lộ payload.

## 8. Routing key không phải header, nhưng headers exchange là ngoại lệ quan trọng

### 8.1. Direct, topic, fanout exchange

Với direct/topic exchange, routing dựa trên routing key và binding key/mẫu binding; với fanout exchange, routing key thường bị bỏ qua.

~~~text
basic.publish(exchange="domain.events", routingKey="order.created")
properties.headers = {
  "schemaVersion": 1,
  "source": "order-service"
}
~~~

Trong ví dụ này, **thay `schemaVersion` không đổi đường đi của message** qua một topic exchange đang bind bằng `order.created`. RabbitMQ không dùng header đó để quyết định queue cho topic exchange.

### 8.2. Headers exchange xét các trường trong headers table

Headers exchange cho phép binding dựa vào một tập header thay vì dựa vào routing key. Ví dụ một consumer chỉ quan tâm hóa đơn dạng PDF:

~~~text
Exchange: documents.headers (type=headers)

Queue: billing.pdf
Binding arguments:
  x-match = all
  documentType = "invoice"
  format = "pdf"

Message properties.headers:
  documentType = "invoice"
  format = "pdf"
  schemaVersion = 1
~~~

Để định tuyến vào `billing.pdf`, các header điều kiện trên phải khớp theo cách `x-match=all` quy định. Với `x-match=any`, một trong các điều kiện đủ là có thể khớp. `x-match` thuộc **binding arguments**, còn `documentType`/`format` là headers **trên message**.

Trong Java Client:

~~~java
Map<String, Object> bindingArgs = new HashMap<>();
bindingArgs.put("x-match", "all");
bindingArgs.put("documentType", "invoice");
bindingArgs.put("format", "pdf");

channel.exchangeDeclare("documents.headers", BuiltinExchangeType.HEADERS, true);
channel.queueDeclare("billing.pdf", true, false, false, null);
channel.queueBind("billing.pdf", "documents.headers", "", bindingArgs);
~~~

Cơ chế này hữu ích khi routing theo nhiều thuộc tính, nhưng phải thống nhất **kiểu dữ liệu header**. Ví dụ `schemaVersion` số nguyên `1` có thể không so khớp với giá trị chuỗi `"1"` ở binding. Không nên chọn headers exchange chỉ vì muốn lưu thêm metadata; phần lớn bài toán publish event vẫn có thể dùng topic exchange và custom headers đồng thời.

## 9. Java Client: tạo và đọc BasicProperties đầy đủ

Ví dụ sau dùng RabbitMQ Java Client và gửi một event JSON. Để tập trung vào cấu trúc message, mã tạo một exchange/queue thử nghiệm, publish rồi lấy lại message bằng `basicGet`. Đây là **smoke test một luồng**, không phải cách consume liên tục trong production.

### 9.1. Ví dụ một chương trình Java chạy độc lập

Yêu cầu Java 17 trở lên (ví dụ dùng Java text block), có dependency `com.rabbitmq:amqp-client` tương thích với RabbitMQ broker trong dự án. Trước khi chạy, thiết lập `RABBITMQ_USER`, `RABBITMQ_PASSWORD` phù hợp với user của lab, broker ở `localhost:5672`.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public class BasicPropertiesExample {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Can dat RABBITMQ_USER va RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection = factory.newConnection("metadata-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "demo.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                "demo.order.audit", true, false, false, null);
            channel.queueBind(
                "demo.order.audit", "demo.events", "order.created");

            Map<String, Object> customHeaders = new HashMap<>();
            customHeaders.put("schemaVersion", 1);
            customHeaders.put("source", "order-service");
            customHeaders.put("traceId", "trace-93a7");

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("utf-8")
                    .deliveryMode(2)
                    .type("order.created.v1")
                    .messageId(UUID.randomUUID().toString())
                    .timestamp(new Date())
                    .appId("order-service")
                    .headers(customHeaders)
                    .build();

            String json = """
                {"eventId":"evt-102","orderId":"O-102",
                 "totalAmount":450000,"currency":"VND"}
                """;
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            channel.confirmSelect();
            channel.basicPublish(
                "demo.events", "order.created", properties, body);
            channel.waitForConfirmsOrDie(5_000);

            // BasicGet phu hop de minh hoa; consumer thuc te
            // thuong su dung basicConsume va callback.
            GetResponse delivery = channel.basicGet(
                "demo.order.audit", false);

            if (delivery == null) {
                throw new IllegalStateException("Chua thay message trong queue");
            }

            try {
                AMQP.BasicProperties received = delivery.getProps();
                Map<String, Object> h = received.getHeaders();

                System.out.println("type = " + received.getType());
                System.out.println("contentType = " + received.getContentType());
                System.out.println("messageId = " + received.getMessageId());
                System.out.println("schemaVersion = " +
                    (h == null ? null : h.get("schemaVersion")));
                System.out.println("exchange = " +
                    delivery.getEnvelope().getExchange());
                System.out.println("routingKey = " +
                    delivery.getEnvelope().getRoutingKey());
                System.out.println("body = " +
                    new String(delivery.getBody(), StandardCharsets.UTF_8));

                // Thuc te can validate body va xu ly nghiep vu truoc ack.
                channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            } catch (RuntimeException ex) {
                channel.basicNack(
                    delivery.getEnvelope().getDeliveryTag(), false, false);
                throw ex;
            }
        }
    }
}
~~~

Ở đây, `basicPublish` truyền **exchange** và **routing key** thành các tham số riêng; `BasicProperties.Builder` chỉ tạo content properties. Các trường `schemaVersion`, `source`, `traceId` nằm trong map `headers`.

Chương trình chỉ sử dụng một channel theo trình tự trong một thread, thích hợp cho ví dụ. Khi cần nhiều publisher thread, không chia sẻ tùy tiện cùng một `Channel` vì có thể gây lỗi xen kẽ frame.

### 9.2. Đọc dữ liệu theo nhóm rõ ràng

| Nguồn trong Java Client | Trường ví dụ |
| --- | --- |
| `delivery.getProps()` | `getContentType()`, `getMessageId()`, `getCorrelationId()`, `getHeaders()` |
| `delivery.getBody()` | Mảng byte payload |
| `delivery.getEnvelope()` | `getExchange()`, `getRoutingKey()`, `getDeliveryTag()`, `isRedeliver()` |
| `Delivery.getConsumerTag()` | Chỉ có trong đối tượng `Delivery` của callback consumer; `GetResponse` từ `basicGet` không có consumer tag |

**Lưu ý với `basicGet`:** Lời gọi này thực hiện polling một message. Nó phù hợp kiểm tra nhanh hoặc công cụ kiểm tra; để xử lý liên tục với thông lượng tốt, nên dùng `basicConsume` và consumer callback/listener container.

### 9.3. Khi nào nên bổ sung `correlationId`, `replyTo` hoặc `expiration`?

Chỉ bổ sung khi thực sự có yêu cầu tương ứng:

~~~java
AMQP.BasicProperties requestProperties =
    new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .correlationId("req-903")
        .replyTo("order.reply")
        .expiration("30000")
        .headers(Map.of("schemaVersion", 1))
        .build();
~~~

`replyTo` mô tả địa chỉ reply, `correlationId` ghép cặp, còn `expiration` có thể giới hạn thời gian tồn tại trong queue. **Không** nên dùng `expiration` để thay timeout và xử lý khi người gọi không nhận reply.

## 10. Spring AMQP: thiết lập MessageProperties và đọc ở listener

Spring AMQP có lớp `org.springframework.amqp.core.Message` gồm:

- `byte[] body`: phần payload.
- `MessageProperties messageProperties`: các properties theo mô hình Spring, bao gồm map headers và metadata nhận được.

`RabbitTemplate` giúp publish; listener container và `@RabbitListener` giúp nhận/ack theo cấu hình.

### 10.1. Publish với metadata rõ ràng

Trong dự án Spring Boot có `spring-boot-starter-amqp`, dùng ví dụ:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.UUID;

@Service
class OrderEventPublisher {
    private final RabbitTemplate rabbit;

    OrderEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publishCreated(String json) {
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setType("order.created.v1");
        props.setMessageId(UUID.randomUUID().toString());
        props.setTimestamp(new Date());
        props.setAppId("order-service");
        props.setHeader("schemaVersion", 1);
        props.setHeader("source", "order-service");

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props);

        rabbit.send("demo.events", "order.created", message);
    }
}
~~~

Trong ví dụ, `demo.events` là exchange cần tồn tại và được bind đến queue phù hợp. Spring AMQP có thể khai báo topology qua bean `Exchange`, `Queue`, `Binding` hoặc RabbitAdmin tùy cấu hình.

Nếu dùng `RabbitTemplate.convertAndSend(...)` với một **message converter**, converter có thể tự tạo body và thiết lập content type/headers phục vụ serialization. Tránh vừa tự gán một schema metadata không nhất quán vừa để converter gán metadata khác.

**Phân biệt hai API:**

- `send(...)` nhận một `Message` đã có byte[] và MessageProperties.
- `convertAndSend(...)` nhận object và thường thực hiện conversion trước khi gửi.

### 10.2. Nhận message và đọc metadata

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;

@Component
class OrderAuditListener {
    @RabbitListener(queues = "demo.order.audit")
    public void receive(Message message) {
        MessageProperties p = message.getMessageProperties();

        String type = p.getType();
        Object version = p.getHeaders().get("schemaVersion");
        String key = p.getReceivedRoutingKey();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        if (!"order.created.v1".equals(type)) {
            throw new IllegalArgumentException("Unknown message type: " + type);
        }

        System.out.println("type=" + type +
            ", version=" + version +
            ", routingKey=" + key);
        System.out.println("payload=" + body);
        // He thong thuc te can parse, validate schema va xu ly nghiep vu.
    }
}
~~~

Spring `MessageProperties` có các trường **`received...`** như `receivedExchange` hoặc `receivedRoutingKey` để chứa thông tin broker cung cấp lúc nhận. Chúng khác với các trường BasicProperties do publisher chọn.

**Không nên giả định** mọi Java header luôn có đúng kiểu gốc khi đi qua converter hoặc qua framework khác. Bên gửi/bên nhận cần thống nhất schema, phép chuyển kiểu và trường bắt buộc.

### 10.3. Header do converter dùng: `__TypeId__`

Khi dùng JSON converter tích hợp của Spring AMQP, các header như `__TypeId__` (và một số type headers liên quan) có thể phục vụ suy luận kiểu đối tượng khi deserialize.

Điều này khác với AMQP Basic property `type` và khác với custom header `schemaVersion` do ứng dụng tự chọn. Hai ứng dụng **không nhất thiết chia sẻ Java class giống nhau**; khi tích hợp nhiều ngôn ngữ hoặc nhiều service, ưu tiên schema/hợp đồng dữ liệu rõ ràng hơn là dựa hoàn toàn vào tên class Java của bên gửi.

Không cấu hình deserialization tin cậy mọi class/type header từ nguồn không kiểm soát. Giới hạn allowed/trusted types và validate payload theo hợp đồng để tránh rủi ro deserialization không an toàn.

## 11. Headers do RabbitMQ quản lý: dead-letter và redelivery

### 11.1. `x-death` là metadata lịch sử dead-letter

Khi một message bị **dead-lettered**, RabbitMQ có thể gắn hoặc cập nhật `x-death` cùng các thông tin liên quan. Metadata này mô tả các lần message đi qua cơ chế dead-letter, thường gồm queue, lý do và số lần theo nhóm tương ứng.

Ví dụ minh họa **hình dạng khái niệm** (không phải JSON wire-format nguyên văn):

~~~json
{
  "x-death": [
    {
      "queue": "payment.commands",
      "reason": "rejected",
      "count": 2
    }
  ]
}
~~~

Trong RabbitMQ Java Client, `x-death` thường được biểu diễn thành một cấu trúc AMQP field table/list, chứ không mặc định là JSON string như ví dụ. Chi tiết metadata có thể thay đổi theo phiên bản RabbitMQ, loại queue và điều kiện dead-letter.

**Không tự tăng hay tự ghi `x-death`** như một bộ đếm retry đáng tin cậy. Với retry phức tạp, hãy thiết kế số lần retry theo cơ chế ứng dụng/policy phù hợp, có giới hạn và backoff; đồng thời kiểm tra chính sách DLX và hành vi trên loại queue thực tế.

### 11.2. `x-delivery-count` và cờ redelivered

Với **quorum queue**, RabbitMQ có thể gắn `x-delivery-count` để chỉ ra số lần message được giao lại trong các tình huống phù hợp. Đây là metadata phục vụ quản lý delivery limit, khác với `x-death` là lịch sử dead-letter.

Cờ `redelivered` thuộc **envelope của một delivery**, không phải custom header của message. Cờ này giúp consumer biết message **có khả năng** đã được giao trước đó, nhưng không chứng minh việc xử lý nghiệp vụ trước đó đã thành công.

### 11.3. DLX, retry và thứ tự xử lý

~~~mermaid
flowchart LR
    P["Publisher"] --> Q["Work Queue"]
    Q --> C["Consumer"]
    C -->|"ack khi thành công"| OK["Hoàn thành"]
    C -->|"nack/reject, requeue=false"| DX["Dead-letter exchange (nếu cấu hình)"]
    DX --> DQ["Dead-letter queue"]
    DQ --> AUDIT["Quan sát / khắc phục / retry có kiểm soát"]
~~~

Nếu queue không có cấu hình DLX phù hợp, message bị từ chối với `requeue=false` có thể bị loại bỏ. Nếu tự đặt header `retryCount`, broker không tự đọc giá trị đó để delay, retry hay dead-letter. **Ứng dụng phải thực thi chính sách retry của mình** hoặc dùng các cơ chế queue/policy tương ứng.

Các property như `expiration` hoặc headers có thể ảnh hưởng cách bạn *thiết kế* retry, nhưng không thay thế consumer acknowledgement, xử lý lỗi và giám sát DLQ.

## 12. Xây dựng hợp đồng message an toàn và dễ mở rộng

Một hợp đồng gợi ý cho event `OrderCreated`:

| Lớp dữ liệu | Trường | Quy tắc |
| --- | --- | --- |
| Publish | Exchange `domain.events` | Topic exchange cho sự kiện nghiệp vụ |
| Publish | Routing key `order.created` | Được khai báo trong hợp đồng routing |
| Property | `content_type=application/json` | Thống nhất cách parse body |
| Property | `delivery_mode=2` | Khi cần persistent delivery với queue phù hợp |
| Property | `message_id=evt-102` | Ổn định trong các lần retry cùng logical message |
| Property | `type=order.created.v1` | Tên loại message rõ nghĩa |
| Property | `timestamp` | Mốc do publisher cung cấp |
| Header | `schemaVersion=1` | Thống nhất kiểu số nguyên và khả năng tương thích |
| Header | `source=order-service` | Phục vụ observability, không thay xác thực |
| Header | `traceId=trace-93a7` | Liên kết log/span qua các service |
| Body | `eventId`, `orderId`, `totalAmount` | Dữ liệu nghiệp vụ đã validate |

### 12.1. Quy tắc về phiên bản

Khi schema thay đổi:

1. Ưu tiên thay đổi **tương thích ngược** nếu consumer cũ vẫn phải chạy.
2. Duy trì thông tin version ở nơi thống nhất, có thể là `type` hoặc header `schemaVersion`; định nghĩa rõ mối quan hệ nếu dùng cả hai.
3. Consumer nên từ chối hoặc đưa vào luồng lỗi có kiểm soát khi gặp version không hỗ trợ.
4. Khi có nhiều ngôn ngữ, không buộc bên nhận phải biết tên Java class của bên gửi.
5. Không thay đổi ý nghĩa của `order.created.v1` một cách âm thầm.

### 12.2. Quy tắc về kích thước và hiệu năng

Custom headers nằm trong message metadata nên có chi phí truyền mạng, serialization và lưu trữ. Header dài làm giảm hiệu quả batch và tăng áp lực bộ nhớ.

- Dùng header **ngắn, đúng mục đích**.
- Không đẩy body thành hàng trăm header rời.
- Tránh gắn token, stack trace dài hoặc file nhị phân lớn vào headers.
- Với payload lớn, cân nhắc lưu nội dung ở object storage và publish tham chiếu có kiểm soát nếu kiến trúc cho phép.
- Có chính sách giới hạn message size, prefetch, concurrency và tránh queue tích tụ vô hạn.

### 12.3. Quy tắc về bảo mật

BasicProperties và headers không phải chữ ký số hay chứng thực định danh. Đối tượng có quyền publish có thể tự đặt `source`, `app_id`, `type` hoặc custom `tenantCode`.

Vì vậy:

- Xác thực và phân quyền RabbitMQ theo **vhost, exchange, queue** với user/service riêng.
- Khi cần bảo mật đường truyền, dùng TLS; AMQP thông thường không tự mã hóa body và headers.
- Không tin header `tenantCode` để cấp quyền nếu thiếu kiểm tra danh tính và quyền sở hữu dữ liệu.
- Định nghĩa whitelist schema/fields và loại bỏ metadata không hợp lệ.
- Tránh dùng `__TypeId__` chưa kiểm soát để tải và tạo object Java tùy ý.
- Với dữ liệu nhạy cảm, hạn chế quyền đọc Management UI, DLQ và log.

## 13. Các lỗi thường gặp và cách nhận diện

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Consumer không parse được JSON | `content_type` hoặc encoding không khớp body; schema thay đổi | Kiểm tra byte body, charset, converter, version |
| Message đến sai queue | Sai exchange/routing key/binding | Kiểm tra publish envelope và topology; custom header không sửa được routing topic/direct |
| Không thấy reply của request | Sai `reply_to` hoặc `correlation_id`; consumer timeout | Kiểm tra queue reply, correlation và thời hạn chờ |
| Message vẫn được giao dù gán `priority` | Queue không hỗ trợ/cấu hình priority như kỳ vọng hoặc message đã được prefetched | Xem loại queue, policy và prefetch |
| Message biến mất sau TTL | `expiration` hết hạn; không có hoặc sai DLX | Kiểm tra TTL, dead-letter policy, DLQ |
| Đã đặt `message_id` mà consumer vẫn thấy trùng | Broker không tự deduplicate bằng ID | Thiết kế inbox/idempotency ở consumer |
| Header `schemaVersion` đọc sai kiểu | Một bên gửi số, bên kia mong chuỗi, hoặc converter đổi kiểu | Log kiểu đã nhận, quy định schema |
| Broker không route theo `tenantCode` | Dùng topic/direct exchange hoặc không có headers binding phù hợp | Kiểm tra loại exchange, `x-match` và header values |
| Thấy `x-death` nhưng không có header `retryCount` | `x-death` do dead-letter tạo; `retryCount` là quy ước ứng dụng | Tách metadata broker và app |
| RabbitMQ confirm nhưng consumer không xử lý | Confirm chỉ ở phía publisher, không phải business acknowledgement | Kiểm tra listener, queue, ack/nack, DLQ |

Một nguyên tắc chẩn đoán hiệu quả: đọc lần lượt **địa chỉ publish → properties → headers → body → delivery envelope → trạng thái consumer**. Cách này tránh đổ lỗi cho headers khi nguyên nhân thực sự là binding hoặc lỗi acknowledgement.

## 14. Thực hành kiểm chứng và câu hỏi tự ôn

### 14.1. Bài thực hành

Bạn có RabbitMQ chạy qua Docker hoặc Docker Compose với Management Plugin, cùng một ứng dụng Java hoặc Spring AMQP. Hãy:

1. Tạo topic exchange `demo.events`, queue durable `demo.order.audit` và binding `order.created`.
2. Publish message JSON `{"orderId":"O-102"}` với `content_type=application/json`, `type=order.created.v1`, `delivery_mode=2`, `message_id` riêng và custom header `schemaVersion=1`.
3. Mở queue trong Management UI, quan sát properties, headers, body và routing key. Ghi lại trường nào thuộc BasicProperties và trường nào thuộc delivery.
4. Consume bằng `basicGet` hoặc Spring `@RabbitListener`, in `getMessageId()`, `getType()`, `getHeaders()` và routing key. Ack sau khi xử lý thành công.
5. Publish lần nữa với `schemaVersion=2` nhưng giữ nguyên routing key. Xác nhận **topic exchange** vẫn định tuyến theo binding; consumer phải tự đánh giá hỗ trợ schema.
6. Thử headers exchange riêng với `x-match=all`, `documentType=invoice` và `format=pdf`; publish message thiếu một trong hai header rồi so sánh kết quả.
7. Tạo một queue thử nghiệm có TTL/DLX nếu muốn quan sát `expiration` và metadata dead-letter. Không thử trên queue production.

**Đạt yêu cầu** khi bạn giải thích được giá trị trong BasicProperties, header table và envelope khác nhau thế nào; đồng thời lý giải tại sao `message_id`, `correlation_id`, `expiration`, `priority` không tương đương với các custom headers trùng tên.

### 14.2. Câu hỏi tự kiểm tra

1. `routingKey` có phải một trường của `AMQP.BasicProperties` không? Vì sao?
2. `headers` là standard property hay là một tập custom properties độc lập?
3. Để consumer giải mã đúng JSON UTF-8, bạn nên thỏa thuận những thông tin nào?
4. Khi nào `correlation_id` cần thiết hơn `message_id`?
5. Nếu đặt `headers["ttl"] = 30000`, broker có tự hết hạn message không?
6. Vì sao `delivery_mode=2` vẫn cần publisher confirm, consumer ack và idempotency?
7. `schemaVersion` có thay thế được `__TypeId__` của một Spring JSON converter không? Chúng phục vụ mục đích gì khác nhau?
8. Vì sao `x-death` và `redelivered` không phải là một thông tin?
9. Message mang `type=payment.completed.v1` có chắc body hợp lệ không?
10. Bạn sẽ thiết kế metadata như thế nào khi một event phải được nhiều service ở nhiều ngôn ngữ cùng xử lý?

## 15. Kết luận

Trong AMQP 0-9-1, **BasicProperties** cung cấp các thuộc tính tiêu chuẩn; **headers** là field table nằm trong BasicProperties để mở rộng metadata; **body** chứa payload; còn **exchange/routing key và delivery envelope** mô tả đường đi hoặc từng lần giao message.

Hãy ưu tiên property chuẩn khi đã có ý nghĩa phù hợp: `content_type`, `delivery_mode`, `message_id`, `correlation_id`, `reply_to`, `expiration`, `priority`. Dùng headers cho metadata do hợp đồng ứng dụng quy định, thống nhất kiểu, kích thước, tên và phiên bản. Khi tích hợp RabbitMQ qua Java Client hoặc Spring AMQP, xử lý đúng metadata giúp thiết kế routing rõ ràng, debug thuận tiện và xây dựng các cơ chế tin cậy như confirm, ack, retry, dead-letter và quorum queue.

### Tài liệu tham khảo

- [RabbitMQ — AMQP 0-9-1 Model](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Message TTL](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
