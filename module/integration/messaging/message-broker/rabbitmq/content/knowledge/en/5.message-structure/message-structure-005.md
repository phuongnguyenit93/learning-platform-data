# `replyTo`, `timestamp`, `type` và các thuộc tính ngữ cảnh trong RabbitMQ

## 1. Mục tiêu bài học và tình huống

Trong chương **Cấu trúc thông điệp**, bạn đã biết một thông điệp RabbitMQ không chỉ gồm payload. Ngoài nội dung nghiệp vụ, publisher còn có thể gửi các **message properties** và **headers** giúp ứng dụng nhận hiểu thông điệp, liên kết các bước xử lý và phản hồi đúng yêu cầu.

Bài này tập trung vào ba thuộc tính AMQP 0-9-1:

- **`replyTo`**: địa chỉ logic mà phía gửi mong muốn nhận phản hồi, thường dùng trong mẫu *request/reply* (RPC).
- **`timestamp`**: thời điểm do publisher gắn cho thông điệp; cần quy ước rõ đó là thời điểm gì.
- **`type`**: nhãn loại thông điệp/sự kiện, giúp consumer lựa chọn cách giải mã và xử lý.

Đồng thời, bạn sẽ áp dụng các thuộc tính ngữ cảnh như **`correlationId`**, **`messageId`**, **`appId`**, **`headers`**, **`contentType`** và **`contentEncoding`** để xây dựng luồng bất đồng bộ qua exchange, queue, binding, routing bằng Java hoặc Spring AMQP.

Sau bài học, bạn có thể:

1. Xác định đâu là payload, message properties, application headers và delivery envelope.
2. Trình bày luồng `replyTo` + `correlationId` để ghép đúng response với request.
3. Giải thích nguồn gốc, độ chính xác và các giới hạn của `timestamp`.
4. Đặt tên `type` ổn định cho event, command, response và quản lý phiên bản schema.
5. Thiết kế metadata phục vụ tracing, idempotency, retry, dead-letter và bảo mật.
6. Đọc và ghi các thuộc tính trong RabbitMQ Java client và Spring AMQP.

**Ví dụ xuyên suốt:** `Order Service` phát sự kiện `order.created.v1`; `Billing Service` nhận để chuẩn bị hóa đơn. Khi một ứng dụng thực sự cần **hỏi và nhận đáp án**, ví dụ truy vấn trạng thái hóa đơn, nó có thể dùng request/reply có `replyTo` và `correlationId`. Hai luồng sự kiện và yêu cầu phản hồi có đặc điểm khác nhau.

> Phạm vi nội dung là **AMQP 0-9-1**, phổ biến với RabbitMQ Java client và Spring AMQP. Giao thức AMQP 1.0, MQTT, STOMP và RabbitMQ Stream Protocol có cách biểu diễn metadata riêng.

## 2. Một message có những phần nào?

Giả sử publisher gửi một JSON có nội dung:

```json
{
  "orderId": "ORD-2026-1042",
  "totalAmount": 125000,
  "currency": "VND"
}
```

Các trường JSON ở trên là **payload nghiệp vụ**. Publisher còn có thể gắn:

```text
AMQP BasicProperties
  contentType:     application/json
  contentEncoding: utf-8
  type:            order.created.v1
  messageId:       evt-7d2f...
  correlationId:   flow-91ac...
  timestamp:       2026-11-28T04:00:00Z (truyền bằng AMQP timestamp)
  appId:           order-service
  headers:
    traceparent:       00-<trace-id>-<span-id>-01
    schema-version:    1
    causation-id:      cmd-31...
```

Ở phía broker, các thông tin vận chuyển như **exchange**, **routing key**, **delivery tag** và cờ **redelivered** có vị trí khác với payload và properties:

```mermaid
flowchart LR
    P["Publisher"] -->|"exchange + routing key"| X["Exchange"]
    X -->|"binding quyết định queue"| Q["Queue"]
    Q -->|"delivery envelope<br/>+ BasicProperties + body"| C["Consumer"]
    subgraph MSG["Một thông điệp AMQP"]
      H["BasicProperties<br/>type, replyTo, timestamp,<br/>correlationId, messageId..."]
      A["Application headers<br/>traceparent, schema-version..."]
      B["Body bytes<br/>JSON / Protobuf / text..."]
    end
    P -. "gắn trước khi publish" .-> MSG
```

| Thành phần | Nằm ở đâu? | Ai quyết định? | Dùng để làm gì? |
| --- | --- | --- | --- |
| **Body** | Byte array của message | Publisher | Chứa dữ liệu nghiệp vụ |
| **BasicProperties** | Content header của AMQP 0-9-1 | Chủ yếu publisher | Mô tả content, loại message, tương quan và thời điểm |
| **Application headers** | Field table trong `BasicProperties.headers` | Ứng dụng; một số trường do broker thêm | Tracing, phiên bản schema, ngữ cảnh tùy biến |
| **Exchange + routing key** | Tham số `basic.publish`; khi nhận có trong delivery envelope | Publisher chọn, broker xử lý định tuyến | Xác định queue nào nhận message |
| **Delivery tag, redelivered, consumer tag** | Delivery envelope / sự kiện giao nhận | Broker | Ack/nack đúng delivery, nhận biết giao lại |

**Cần phân biệt:** Trường `type` của `BasicProperties` **không tự thay routing key**. Với direct/topic exchange, broker định tuyến theo **exchange, routing key, binding**; việc publisher điền `type=order.created.v1` không tự tạo binding hoặc queue. Với headers exchange, các khóa nằm trong **headers table** có thể được dùng để định tuyến nếu binding cấu hình tương ứng.

## 3. Bảng các thuộc tính thường dùng

AMQP 0-9-1 định nghĩa `BasicProperties` với nhiều thuộc tính tùy chọn. Java client biểu diễn chúng bằng `AMQP.BasicProperties`; Spring AMQP có `org.springframework.amqp.core.MessageProperties`.

| Thuộc tính | Vai trò điển hình | Điểm cần nhớ |
| --- | --- | --- |
| `replyTo` | Địa chỉ nhận response | **Chỉ là chỉ dẫn**; RabbitMQ không tự tạo response |
| `correlationId` | Ghép request ↔ response hoặc liên kết luồng công việc | Publisher và responder phải thống nhất cách giữ nguyên giá trị |
| `timestamp` | Thời gian do producer gắn | Broker không mặc định đặt hoặc bảo chứng đồng hồ ứng dụng |
| `type` | Tên loại event/command/response | Là ngữ nghĩa ứng dụng, không tự phân luồng qua exchange |
| `messageId` | Định danh một message/sự kiện cụ thể | RabbitMQ không mặc nhiên chống trùng chỉ nhờ trường này |
| `appId` | Tên ứng dụng nguồn, hỗ trợ quan sát | Không phải chứng cứ xác thực danh tính |
| `headers` | Trường mở rộng: trace, schema, tenant, causation | Cần hợp đồng rõ, giới hạn kích thước, bảo mật |
| `contentType` | Định dạng body, ví dụ `application/json` | Giúp consumer chọn decoder phù hợp |
| `contentEncoding` | Mô tả encoding của body | Không có tác dụng tự động biến đổi mọi payload |
| `deliveryMode` | `1` transient, `2` persistent | Liên quan độ bền, không thay publisher confirms/acks |
| `expiration` | TTL mỗi message, dạng chuỗi thời gian mili giây | Không phải timestamp và không phải SLA xử lý |
| `priority` | Độ ưu tiên message | Chỉ có tác dụng theo khả năng/cấu hình queue hỗ trợ |
| `userId` | Thuộc tính định danh người dùng AMQP | Có cơ chế kiểm tra tại broker tùy giao thức/cấu hình; không thay ACL |

Ngoài các trường chuẩn, có thể đặt metadata tùy biến trong **headers**. Không nên nhét dữ liệu nghiệp vụ lớn vào headers vì chúng cũng được truyền trong frame và tiêu thụ tài nguyên của broker.

## 4. `replyTo`: phía gửi muốn nhận phản hồi ở đâu?

### 4.1. Mô hình request/reply

Đối với event `order.created` thông thường, publisher chỉ thông báo một sự kiện; không cần response theo từng message. Nhưng một API nội bộ có thể đặt câu hỏi: “Hóa đơn của đơn này đã được tạo chưa?” và mong một phản hồi.

Lúc đó, requester gửi request tới queue của responder và đặt:

- `replyTo` = tên queue nhận response do requester chuẩn bị.
- `correlationId` = mã request duy nhất trong tập yêu cầu đang chờ.
- `type` = loại request, ví dụ `invoice.status.query.v1`.
- `timestamp` = thời điểm theo quy ước ứng dụng.

Responder nhận request, thực hiện xử lý, sau đó **tự publish** response tới địa chỉ trong `replyTo` và **copy `correlationId` từ request** sang response.

```mermaid
sequenceDiagram
    participant R as Requester
    participant B as RabbitMQ
    participant S as Responder
    R->>B: Khai báo reply queue tạm
    R->>B: basic.consume(reply queue)
    R->>B: Publish request tới invoice.query.q<br/>replyTo=amq.gen-...<br/>correlationId=req-842
    B->>S: Deliver request
    S->>S: Tra cứu trạng thái hóa đơn
    S->>B: Publish response tới replyTo<br/>correlationId=req-842
    S->>B: Ack request sau xử lý an toàn
    B->>R: Deliver response
    R->>R: So khớp req-842 với pending request
    R->>B: Ack response
```

**Broker không nhìn vào `replyTo` để tự động trả lời.** Responder phải đọc thuộc tính này và thực hiện một lần publish mới. **Broker cũng không tự so khớp `correlationId` để trả về một future**: đó là việc của thư viện RPC (nếu có) hoặc code requester.

### 4.2. Quy tắc xử lý `replyTo` an toàn

1. Requester phải **chuẩn bị reply destination và consumer trước khi publish** để giảm rủi ro response đến khi chưa ai sẵn sàng.
2. Responder phải kiểm tra `replyTo` có tồn tại và hợp lệ theo hợp đồng. Không gửi tùy ý vào queue ngoài phạm vi được phép chỉ vì request chỉ định tên queue đó.
3. Responder giữ nguyên `correlationId`; requester chỉ hoàn thành pending request nếu ID khớp.
4. Đặt **timeout** cho mỗi request; xử lý response tới muộn hoặc trùng. Timeout **không đồng nghĩa responder chưa xử lý request**.
5. Nếu cần độ tin cậy cao, xây dựng cơ chế kết quả bền vững, idempotency, publisher confirms và ack thích hợp; queue phản hồi tạm có thể biến mất khi requester ngắt kết nối.

### 4.3. Reply queue thường và RabbitMQ Direct Reply-to

Có hai cách phổ biến:

| Cách phản hồi | Đặc điểm | Phù hợp |
| --- | --- | --- |
| **Queue phản hồi thật** | Requester tạo queue (có thể server-named, exclusive, auto-delete), consume response, đặt tên vào `replyTo` | Lab dễ quan sát; cần kiểm soát vòng đời queue |
| **Direct Reply-to** của RabbitMQ | Cơ chế tối ưu phản hồi nhanh, dùng địa chỉ đặc biệt `amq.rabbitmq.reply-to`, không tạo queue trả lời thông thường | RPC ngắn, lưu lượng lớn và chấp nhận response có thể mất khi requester không còn nhận |

**Direct Reply-to** có điều kiện sử dụng riêng, bao gồm consume với chế độ **automatic acknowledgement**, và phụ thuộc kết nối/session mà requester đang dùng. Response có tính chất **at-most-once**, không được lưu bền để requester quay lại nhận sau. Khi dùng Spring AMQP, `RabbitTemplate` có thể quản lý Direct Reply-to và tương quan phản hồi thay cho code tự thao tác.

**Đừng suy ra rằng mọi RPC nên dùng Direct Reply-to.** Khi kết quả quan trọng và cần phục hồi sau disconnect, cơ chế trả lời qua queue bền vững hoặc mô hình sự kiện kết quả riêng có thể phù hợp hơn.

## 5. `correlationId`, `messageId` và `causation-id` khác nhau thế nào?

Ba loại ID thường bị trộn lẫn:

| Định danh | Trả lời câu hỏi | Vòng đời thường gặp |
| --- | --- | --- |
| **`messageId`** | “Thông điệp/sự kiện cụ thể nào?” | Mỗi event được tạo có một ID ổn định; dùng để dedupe theo nghiệp vụ |
| **`correlationId`** | “Thông điệp này thuộc yêu cầu/luồng công việc nào?” | Giữ nhất quán giữa request và response hoặc trong cùng nghiệp vụ |
| **`causation-id`** (custom header) | “Message nào trực tiếp dẫn tới message này?” | Chỉ tới `messageId` của tác nhân gây ra sự kiện tiếp theo |

Ví dụ:

```text
HTTP checkout request             correlationId = flow-100
  └─ order.created.v1             messageId     = evt-001
                                  correlationId = flow-100
      └─ invoice.created.v1       messageId     = evt-002
                                  correlationId = flow-100
                                  causation-id  = evt-001
```

Nếu một publisher bị mất kết nối sau khi gửi nhưng trước khi nhận publisher confirm, ứng dụng có thể cần publish lại **cùng một sự kiện**. Để consumer có khả năng chống trùng, nên **giữ cùng `messageId` hoặc `eventId`** cho lần gửi lại, thay vì sinh ID mới mỗi lần retry.

**Broker không đảm bảo exactly-once theo `messageId` hay `correlationId`.** Consumer cần bảng deduplication/unique constraint và transaction phù hợp nếu nghiệp vụ không được chạy hai lần.

## 6. `timestamp`: thời gian nào và độ tin cậy đến đâu?

`timestamp` là thuộc tính chuẩn của `BasicProperties`. Trong RabbitMQ Java client, publisher có thể đặt bằng `java.util.Date`:

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .timestamp(new java.util.Date())
        .build();
```

Trong AMQP 0-9-1, timestamp được truyền dưới dạng **Unix time tính theo giây**, nên phần mili giây trong `Date` không được giữ nguyên trên wire. Consumer Java nhận `Date` tương ứng. Nên chuẩn hóa hiển thị và lưu trữ về **UTC**, chẳng hạn ISO-8601 `2026-11-28T04:00:00Z`.

### 6.1. Phân biệt các thời điểm nghiệp vụ

Một quy trình có nhiều thời điểm khác nhau:

```text
10:00:00.120  Người dùng tạo đơn          occurredAt
10:00:00.450  Ứng dụng publish sự kiện     publishedAt / BasicProperties.timestamp
10:00:00.620  Broker nhận và route         thời điểm broker xử lý
10:00:04.800  Consumer nhận               receivedAt
10:00:05.230  Consumer commit nghiệp vụ   processedAt
```

Nếu chỉ dùng `BasicProperties.timestamp`, consumer **không thể tự biết chắc** đó là thời điểm sự kiện xảy ra, lúc producer publish hay lúc broker nhận. Cần ghi rõ hợp đồng.

Một hợp đồng thực tế:

- **`occurredAt` trong payload**: thời điểm sự kiện nghiệp vụ xảy ra, độ chính xác có thể đến mili giây.
- **`BasicProperties.timestamp`**: thời điểm producer tạo/publish message, tùy hợp đồng.
- **`receivedAt`, `processedAt`**: được consumer ghi nhận trong telemetry hoặc database, nếu cần.

**Không dùng `timestamp` để thay thế TTL hoặc xác minh chắc chắn message hết hạn.** TTL là tính năng riêng, ví dụ `expiration` tính bằng mili giây dưới dạng chuỗi, hoặc queue policy. `timestamp` cũng không tự làm RabbitMQ sắp xếp message theo thời gian.

### 6.2. Vấn đề đồng hồ và bảo mật

- Publisher có thể chưa đồng bộ NTP; `timestamp` có thể lệch so với đồng hồ broker/consumer.
- Nhiều message có cùng timestamp đến giây; không dùng nó làm khóa định danh duy nhất.
- Giá trị timestamp do phía gửi cung cấp có thể thiếu, sai hoặc bị giả mạo. Khi cần đo SLA, nên ghi lại **đồng hồ nhận và xử lý** ở bên được tin cậy.
- Nếu hệ thống cần thứ tự nghiệp vụ, dùng version/sequence theo aggregate hoặc cơ chế đảm bảo thứ tự khác; timestamp đơn lẻ không bảo đảm thứ tự xử lý qua nhiều queue/consumer.

## 7. `type`: định danh loại thông điệp, không phải tên class Java

Publisher có thể đặt:

```text
type = order.created.v1
type = invoice.status.query.v1
type = invoice.status.result.v1
```

Đây là **hợp đồng ứng dụng**. `type` giúp consumer nhận ra ý nghĩa của message; RabbitMQ không tự động deserialize JSON theo `type`, không tự tạo object Java và không định tuyến direct/topic exchange dựa vào trường này.

Một chiến lược đặt tên dễ duy trì:

1. Dùng tên nghiệp vụ ổn định như `order.created`, `invoice.issued`, `invoice.status.query`.
2. Ghi phiên bản khi có thay đổi không tương thích: `order.created.v1`, `order.created.v2`.
3. Phân biệt **event** (điều đã xảy ra), **command** (yêu cầu thực hiện) và **response** (kết quả) bằng hợp đồng rõ ràng.
4. Đặt `contentType=application/json` hoặc loại tương đương để mô tả cách giải mã body.
5. Consumer kiểm tra `type`, phiên bản schema và validation của body trước khi chạy nghiệp vụ.

**Không nên đặt `type=com.company.internal.OrderCreatedEvent` như một yêu cầu consumer phải nạp class Java tùy ý.** Tên package/class là chi tiết triển khai, dễ đổi khi refactor và có thể khuyến khích deserialization không an toàn nếu dữ liệu không đáng tin cậy.

`routingKey` và `type` có thể trông giống nhau, nhưng vẫn khác vai trò:

| Trường | Ví dụ | Chức năng |
| --- | --- | --- |
| `routingKey` | `orders.created` | Exchange dùng để chọn queue theo binding |
| `BasicProperties.type` | `order.created.v1` | Consumer diễn giải loại và phiên bản hợp đồng |
| `headers.schema-version` | `1` | Metadata phiên bản, nếu hệ thống tách riêng schema version |
| `contentType` | `application/json` | Chỉ định định dạng byte payload |

Có thể chuẩn hóa cùng một tên cho routing key và type nếu tổ chức muốn, nhưng **không xem chúng là một trường duy nhất**.

## 8. Các thuộc tính ngữ cảnh: nên truyền gì?

### 8.1. Observability và distributed tracing

Trong hệ thống bất đồng bộ, request gốc có thể đi qua HTTP → Order Service → RabbitMQ → Billing Service. Để nối trace:

- **`traceparent`**: ngữ cảnh trace theo W3C Trace Context; thường được truyền qua AMQP headers.
- **`tracestate`**: ngữ cảnh bổ sung theo nhà cung cấp nếu cần.
- **`correlationId`**: ID nghiệp vụ hoặc ID yêu cầu để tra cứu log; có thể cùng hoặc khác trace ID.
- **`messageId` / `causation-id`**: liên kết mối quan hệ giữa message và nghiệp vụ.

Ví dụ header:

```text
traceparent = 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
schema-version = 1
causation-id = evt-001
```

Các ví dụ như `schema-version` và `causation-id` là **application headers**, không phải thuộc tính cốt lõi do RabbitMQ tự tạo. Khi consumer tiếp tục phát message, hãy áp dụng tracing instrumentation phù hợp để tạo span mới và **inject ngữ cảnh** vào message mới.

### 8.2. Ngữ cảnh retry, dead-letter và consumer

- **`messageId`**: hữu ích để deduplicate khi consumer nhận lại delivery.
- **`correlationId`**: gắn các lần thử và sự kiện kết quả với cùng luồng công việc.
- **`timestamp`**: hỗ trợ phân tích độ trễ nếu hợp đồng thời gian rõ; không thay đồng hồ đo của consumer.
- **`x-death`**: metadata RabbitMQ có thể gắn vào headers khi message được **dead-lettered**, ghi lịch sử chết/chuyển queue theo cơ chế broker.
- **`redelivered`**: cờ trong **delivery envelope**, không phải `BasicProperties.type` hay `headers` tùy ý; cờ này chỉ cho biết delivery có thể là lần giao lại, không phải bằng chứng consumer đã xử lý trước.

Nếu triển khai retry bằng cách publish message mới, hãy quyết định rõ metadata nào giữ nguyên (ví dụ ID nghiệp vụ, correlation) và metadata nào biểu diễn **một lần gửi mới** (ví dụ attempt, publish timestamp). Không tự tin tưởng header `x-death` do client tùy ý đặt thay cho lịch sử broker.

### 8.3. Multi-tenant, bảo mật và hạn chế payload/header

Có thể truyền `tenant-id`, `region`, `schema-version` hoặc `source-service` qua header nếu được thống nhất. Tuy nhiên:

- **Không đặt mật khẩu, access token, thông tin cá nhân nhạy cảm hoặc khóa bí mật vào metadata**. Header có thể xuất hiện trong log, màn hình quản trị, dead-letter và hệ thống quan sát.
- **Không coi `appId` hoặc một `tenant-id` tự khai là bằng chứng phân quyền**. Xác thực RabbitMQ, TLS, vhost permissions và xác thực nghiệp vụ phía consumer vẫn phải được áp dụng.
- Kiểm tra **kiểu dữ liệu của headers**. AMQP field table hỗ trợ các kiểu nguyên thủy và tổ hợp nhất định; không phải mọi Java object tùy ý đều serialize trực tiếp được.
- Giữ metadata ngắn. Header quá lớn tăng băng thông/bộ nhớ, có thể chạm giới hạn frame và khiến message bị từ chối.
- Chuẩn hóa trường bắt buộc, trường tùy chọn, cách xử lý trường thiếu và giới hạn phiên bản; tránh để consumer phụ thuộc vào các header không được công bố trong hợp đồng.

**Quy tắc đặt tên:** Nên tránh dùng tùy tiện các tên header `x-*` đang có ý nghĩa đặc biệt với RabbitMQ/plugin/policy, chẳng hạn `x-death`. Tên custom như `schema-version`, `causation-id` hoặc tiền tố thống nhất của tổ chức giúp tránh xung đột.

## 9. Ví dụ RabbitMQ Java client: tạo và đọc metadata

Ví dụ sau có thể dùng với RabbitMQ trên `localhost:5672` và dependency `com.rabbitmq:amqp-client`. Mục tiêu là gửi một event đến direct exchange, sau đó lấy message ra **với manual ack** để kiểm tra thuộc tính.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public class MessageMetadataDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    "orders.metadata.demo.q", true, false, false, null);
            channel.queueBind(
                    "orders.metadata.demo.q", "orders.events", "orders.created");

            String eventId = UUID.randomUUID().toString();
            String flowId = "checkout-flow-1042";

            Map<String, Object> headers = new HashMap<>();
            headers.put("schema-version", 1);
            headers.put("causation-id", "cmd-create-order-1042");
            headers.put("source-service", "order-service");

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .deliveryMode(2)  // Persistent message.
                            .messageId(eventId)
                            .correlationId(flowId)
                            .timestamp(Date.from(Instant.now()))
                            .type("order.created.v1")
                            .appId("order-service")
                            .headers(headers)
                            // Event một chiều: không cần replyTo.
                            .build();

            String json = """
                    {"orderId":"ORD-2026-1042","totalAmount":125000,
                     "currency":"VND"}""";

            channel.confirmSelect();
            channel.basicPublish(
                    "orders.events", "orders.created",
                    properties, json.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);

            GetResponse delivery =
                    channel.basicGet("orders.metadata.demo.q", false);
            if (delivery == null) {
                throw new IllegalStateException("Expected one message");
            }

            long deliveryTag = delivery.getEnvelope().getDeliveryTag();
            try {
                AMQP.BasicProperties received = delivery.getProps();
                System.out.println("type = " + received.getType());
                System.out.println("messageId = " + received.getMessageId());
                System.out.println("correlationId = " + received.getCorrelationId());
                System.out.println("timestamp = " + received.getTimestamp());
                System.out.println("appId = " + received.getAppId());
                System.out.println("headers = " + received.getHeaders());
                System.out.println("exchange = "
                        + delivery.getEnvelope().getExchange());
                System.out.println("routingKey = "
                        + delivery.getEnvelope().getRoutingKey());
                System.out.println("body = " + new String(
                        delivery.getBody(), StandardCharsets.UTF_8));

                // Trong hệ thống thật, ack sau khi nghiệp vụ được lưu an toàn.
                channel.basicAck(deliveryTag, false);
            } catch (Exception ex) {
                // Lab đưa lại queue nếu xử lý thất bại.
                channel.basicNack(deliveryTag, false, true);
                throw ex;
            }
        }
    }
}
```

**Quan sát quan trọng:**

1. `AMQP.BasicProperties.Builder` đặt các thuộc tính chuẩn, còn `headers(Map)` đặt metadata tùy biến.
2. `routingKey` là tham số `basicPublish`; nó không được lấy từ `type`.
3. `timestamp` được tạo ở publisher, không phải do RabbitMQ tự ghi vào message.
4. `replyTo` bị bỏ trống vì đây là **event**, không phải request cần response.
5. `messageId` và `correlationId` là dữ liệu ứng dụng; broker không tự deduplicate hoặc kiểm soát thứ tự bằng hai ID này.
6. Publisher confirm và consumer ack là hai giai đoạn độc lập. Việc lab dùng cùng một process không làm chúng trở thành một tín hiệu duy nhất.

**Lưu ý khi chạy lại:** Đoạn code khai báo queue durable dùng tên cố định và không xóa dữ liệu cũ. Nếu queue đang chứa message từ lần chạy trước, `basicGet` có thể đọc message cũ trước. Khi thực hành, dùng một queue sạch dành riêng cho lab hoặc kiểm tra `messageId` theo giá trị bạn vừa publish.

## 10. Ví dụ request/reply bằng `replyTo` và `correlationId`

Đây là ví dụ **cốt lõi** của `replyTo`. Requester phát `invoice.status.query.v1` tới queue `invoice.status.requests.q`, tạo một reply queue tạm và chờ response có correlation ID chính xác.

### 10.1. Requester: chuẩn bị reply queue, publish và chờ phản hồi

Giả sử `factory` là `ConnectionFactory` đã cấu hình kết nối. Mỗi requester tự tạo response queue:

```java
try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {

    String replyQueue = channel.queueDeclare(
            "", false, true, true, null).getQueue();
    String requestId = UUID.randomUUID().toString();

    CompletableFuture<String> response = new CompletableFuture<>();

    String consumerTag = channel.basicConsume(
            replyQueue, false,
            (tag, delivery) -> {
                String receivedId = delivery.getProperties().getCorrelationId();
                try {
                    if (requestId.equals(receivedId)) {
                        response.complete(new String(
                                delivery.getBody(), StandardCharsets.UTF_8));
                    } else {
                        // Response không thuộc request đang chờ: ghi log/điều tra.
                        System.err.println("Unexpected correlationId: " + receivedId);
                    }
                } finally {
                    channel.basicAck(
                            delivery.getEnvelope().getDeliveryTag(), false);
                }
            },
            tag -> {});

    AMQP.BasicProperties requestProperties =
            new AMQP.BasicProperties.Builder()
                    .replyTo(replyQueue)
                    .correlationId(requestId)
                    .messageId(UUID.randomUUID().toString())
                    .type("invoice.status.query.v1")
                    .contentType("text/plain")
                    .contentEncoding("utf-8")
                    .timestamp(new Date())
                    .build();

    channel.basicPublish(
            "", "invoice.status.requests.q",
            requestProperties,
            "ORD-2026-1042".getBytes(StandardCharsets.UTF_8));

    try {
        String result = response.get(10, TimeUnit.SECONDS);
        System.out.println("Invoice status: " + result);
    } finally {
        channel.basicCancel(consumerTag);
    }
}
```

Các import cần thêm: `com.rabbitmq.client.*`, `java.nio.charset.StandardCharsets`, `java.util.Date`, `java.util.UUID`, `java.util.concurrent.CompletableFuture`, `java.util.concurrent.TimeUnit`. Ví dụ dùng queue server-named, exclusive và auto-delete; response queue tạm **không nhằm lưu kết quả bền vững**. Cần có responder đang chạy và queue `invoice.status.requests.q` đã được khai báo (ví dụ `queueDeclare("invoice.status.requests.q", true, false, false, null)` từ dịch vụ responder).

### 10.2. Responder: đọc request và chủ động publish response

Một responder nhận delivery có thể dùng logic sau. `requestChannel` là channel đã nhận message, `replyChannel` là channel publish **có bật confirms**, cả hai đã được tạo và quản lý vòng đời:

```java
String replyTo = request.getProperties().getReplyTo();
String correlationId = request.getProperties().getCorrelationId();

if (replyTo == null || replyTo.isBlank() ||
    correlationId == null || correlationId.isBlank()) {
    // Request không hợp đồng: reject và chuyển DLQ nếu đã cấu hình.
    requestChannel.basicReject(
            request.getEnvelope().getDeliveryTag(), false);
    return;
}

// Kiểm tra replyTo nằm trong phạm vi đích trả lời được phép.
// Đây chỉ là giá trị từ requester, không phải quyền truy cập đáng tin cậy.

String status = "ISSUED"; // Ví dụ: kết quả tra cứu nghiệp vụ.

AMQP.BasicProperties responseProperties =
        new AMQP.BasicProperties.Builder()
                .correlationId(correlationId) // Copy từ request.
                .type("invoice.status.result.v1")
                .contentType("text/plain")
                .contentEncoding("utf-8")
                .timestamp(new Date())
                .build();

replyChannel.basicPublish(
        "", replyTo, responseProperties,
        status.getBytes(StandardCharsets.UTF_8));

// Trong hệ thống thật: xử lý confirms/returns, lỗi và dedupe
// trước khi quyết định ack request.
requestChannel.basicAck(
        request.getEnvelope().getDeliveryTag(), false);
```

**Hai lưu ý triển khai:** (1) Đoạn responder là *phần thân xử lý delivery*, không phải chương trình chạy độc lập. (2) Việc `basicPublish()` trả về **không chứng minh** response đã được định tuyến/lưu thành công. Với yêu cầu đáng tin cậy, phải xét `mandatory`/returns, publisher confirms, consumer acknowledgements và trạng thái nghiệp vụ trước khi ack request. Ví dụ đơn giản chỉ minh họa luồng metadata.

### 10.3. Khi nào tránh RPC trên message broker?

Nếu Order Service chỉ cần công bố “đơn hàng đã tạo”, phát event một chiều và cho consumer tự xử lý. Dùng request/reply cho mọi tác vụ sẽ khiến requester phải chờ timeout, chịu ảnh hưởng độ trễ và tình trạng responder, làm giảm ưu thế tách rời của kiến trúc bất đồng bộ.

Nếu bắt buộc cần response, hãy có **timeout, retry có kiểm soát, correlation ID, idempotency và cách xử lý reply đến muộn**. Response đến sau khi requester đã đóng queue là một trường hợp hợp lệ cần dự kiến trước.

## 11. Spring AMQP: set và đọc properties

Spring AMQP cung cấp `MessageProperties` và `MessagePostProcessor` để gắn metadata khi sử dụng `RabbitTemplate`.

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

import java.util.Date;
import java.util.UUID;

@Service
class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void publishOrderCreated(String json, String flowId) {
        String eventId = UUID.randomUUID().toString();

        rabbitTemplate.convertAndSend(
                "orders.events", "orders.created", json,
                message -> {
                    MessageProperties props = message.getMessageProperties();
                    props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                    props.setContentEncoding("utf-8");
                    props.setType("order.created.v1");
                    props.setTimestamp(new Date());
                    props.setMessageId(eventId);
                    props.setCorrelationId(flowId);
                    props.setAppId("order-service");
                    props.setHeader("schema-version", 1);
                    props.setHeader("source-service", "order-service");
                    return message;
                });
    }
}

@Component
class OrderAuditConsumer {
    @RabbitListener(queues = "orders.audit.q")
    public void receive(Message message) {
        MessageProperties props = message.getMessageProperties();
        System.out.println("type = " + props.getType());
        System.out.println("timestamp = " + props.getTimestamp());
        System.out.println("messageId = " + props.getMessageId());
        System.out.println("correlationId = " + props.getCorrelationId());
        System.out.println("headers = " + props.getHeaders());

        // Thực tế: kiểm tra contentType, validate JSON, ghi dữ liệu
        // và để listener container ack theo cấu hình.
    }
}
```

Ở đây, **`OrderEventPublisher` là event publisher**, nên không đặt `replyTo`. Việc `convertAndSend` thành công khi gọi phương thức chưa có nghĩa consumer đã xử lý, và publisher confirms cần được cấu hình riêng nếu nghiệp vụ yêu cầu.

Spring AMQP hỗ trợ request/reply qua `RabbitTemplate.convertSendAndReceive(...)`. Khi dùng API này, Spring thường quản lý `replyTo`, consumer nhận response và `correlationId` tương ứng. Đừng tự ghi đè các trường tương quan nội bộ mà không xem hợp đồng của `RabbitTemplate` và cách cấu hình reply container.

```java
Object response = rabbitTemplate.convertSendAndReceive(
        "invoice.requests", "invoice.status.query", "ORD-2026-1042");

if (response == null) {
    throw new IllegalStateException(
            "No reply received before the configured timeout");
}
```

Ở phía responder, một `@RabbitListener` trả về kết quả có thể được Spring chuyển thành reply khi request có `replyTo` phù hợp và listener adapter được cấu hình hỗ trợ. Để bảo đảm ngữ nghĩa retry, ack và gửi reply, cần hiểu transaction boundary và cách container xử lý ngoại lệ. Không xem việc return kết quả từ listener là cam kết exactly-once.

## 12. Những lỗi thiết kế thường gặp

| Tình huống | Vì sao sai hoặc nguy hiểm? | Cách làm đúng |
| --- | --- | --- |
| Đặt `replyTo` rồi chờ RabbitMQ tự phản hồi | Broker chỉ vận chuyển message, không tự chạy logic responder | Responder phải chủ động publish tới reply destination |
| Requester nhận mọi response trên reply queue và lấy response đầu tiên | Có thể nhận response của request khác hoặc reply đến muộn | Dùng `correlationId`, map pending request và timeout |
| Dùng `correlationId` làm ID duy nhất cho mọi event | Nhiều event có thể thuộc cùng một flow | Dùng `messageId`/event ID riêng, correlation ID cho flow |
| Tưởng broker tự đặt `timestamp` | Client thường là bên gắn timestamp | Ghi quy ước timestamp trong contract, đo thời gian nhận riêng |
| Dựa vào timestamp để đảm bảo thứ tự các consumer | Đồng hồ có thể lệch, timestamp có độ phân giải giây | Thiết kế version/sequence hoặc cơ chế xử lý có thứ tự |
| Dùng `type` thay cho routing key | Direct/topic exchange không tự dựa vào `BasicProperties.type` | Chọn exchange và routing key đúng, kiểm tra type ở consumer |
| Dùng `appId` hoặc `tenant-id` làm căn cứ cấp quyền | Trường metadata có thể do client tự khai | Dùng RabbitMQ authentication, ACL/vhost và kiểm tra nghiệp vụ |
| Đặt token hoặc payload lớn trong headers | Dễ lộ dữ liệu, tăng kích thước frame/log | Chỉ truyền ngữ cảnh cần thiết và không nhạy cảm |
| Không quy định schema version | Consumer cũ dễ lỗi khi producer thay đổi JSON | Có hợp đồng versioning và tương thích |
| Không xử lý RPC timeout hoặc duplicate reply | Có thể chờ mãi, ghép nhầm hoặc xử lý lại | Timeout, correlation ID, idempotency, metric về late reply |
| Coi `redelivered=true` là chứng minh đã ghi DB | Cờ chỉ phản ánh việc broker giao lại | Consumer phải kiểm tra trạng thái nghiệp vụ/dedupe riêng |
| Coi publisher confirm là xác nhận response đã được consumer xử lý | Confirm chỉ liên quan publish tới broker | Phân biệt publisher confirm, delivery ack và business response |

## 13. Bài tập tình huống và đáp án

### Tình huống A: hai request chạy đồng thời

Requester tạo cùng một reply queue và gửi hai request có ID `req-1`, `req-2`. Response của `req-2` về trước.

**Câu hỏi:** Requester dựa vào `replyTo` có phân biệt được hai response không?

**Đáp án:** Không. Cả hai response có thể tới cùng queue. Requester cần `correlationId` và bảng pending requests để ghép response đúng; thứ tự trả lời không nhất thiết bằng thứ tự gửi.

### Tình huống B: sự kiện tạo đơn không có `replyTo`

Order Service phát `order.created.v1` kèm `messageId`, `timestamp`, `correlationId`, nhưng không có `replyTo`.

**Câu hỏi:** Đây có phải message sai cấu trúc không?

**Đáp án:** Không. `replyTo` là thuộc tính tùy chọn; event một chiều thường không cần phản hồi theo từng event. Nếu Billing Service cần thông báo kết quả, nó có thể phát một sự kiện kết quả riêng.

### Tình huống C: hai message trùng `timestamp`

Hai publisher tạo event cùng giây, đều có cùng `timestamp` nhưng khác `messageId`.

**Câu hỏi:** Consumer có thể dùng timestamp để lọc trùng không?

**Đáp án:** Không. Timestamp AMQP có độ phân giải giây và không phải khóa duy nhất. Dùng ID sự kiện và idempotency; khi cần đảm bảo thứ tự, dùng sequence/version phù hợp.

### Tình huống D: đổi Java class nhưng không đổi contract

Producer đổi tên class `OrderCreatedEvent` thành `NewOrderEvent`; JSON body và hợp đồng `type=order.created.v1` không đổi.

**Câu hỏi:** Có nhất thiết buộc consumer đổi theo?

**Đáp án:** Không. Nếu type và schema ổn định, tên class Java là chi tiết cài đặt của producer. Khi thay schema không tương thích, cần chiến lược versioning rõ ràng.

### Tình huống E: RPC timeout nhưng responder đã xử lý

Requester đợi 3 giây rồi timeout; responder xử lý mất 4 giây và gửi response sau đó. Requester retry yêu cầu.

**Câu hỏi:** Có thể phát sinh hai hiệu ứng nghiệp vụ không?

**Đáp án:** Có. Timeout không chứng minh yêu cầu đầu tiên chưa thực thi. Responder phải xử lý idempotent theo request ID/khóa nghiệp vụ, đồng thời hệ thống cần xử lý late reply và retry có giới hạn.

### Tình huống F: subscriber nhận event có `type=order.created.v2`

Consumer hiện chỉ hiểu schema `order.created.v1`.

**Câu hỏi:** Consumer có nên đoán cách đọc v2 và ack luôn nếu không có lỗi kỹ thuật?

**Đáp án:** Không nên. Cần xác thực version trước khi xử lý, nâng cấp consumer hoặc đưa message vào tuyến lỗi/dead-letter theo chiến lược triển khai. Ack message chưa được xử lý đúng làm mất cơ hội khôi phục.

## 14. Checklist thiết kế metadata trước khi đưa vào sản xuất

| Quyết định | Gợi ý mặc định | Khi cần điều chỉnh |
| --- | --- | --- |
| Event ID | `messageId` duy nhất và ổn định cho event khi retry publish | Khi một message được biến đổi thành event mới, tạo ID mới và gắn causation |
| Correlation | ID cho luồng công việc; giữ giữa request/response | Khi business flow và tracing có vòng đời khác nhau |
| Reply destination | Chỉ có trên request thực sự cần reply | Queue phản hồi bền vững hoặc Direct Reply-to tùy cam kết kết quả |
| Thời gian | Xác định rõ `timestamp` là publish time; có `occurredAt` trong payload nếu cần | Khi yêu cầu SLA/phân tích audit có độ chính xác cao |
| Loại message | `domain.action.vN` trong `type` | Khi consumer cần tương thích nhiều schema |
| Định dạng | `contentType` và encoding phù hợp body | Khi dùng Protobuf/Avro hoặc chuyển đổi encoding |
| Tracing | `traceparent`, `correlationId`, `causation-id` nhất quán | Khi ranh giới tin cậy yêu cầu bỏ/lọc metadata |
| Bảo mật | Không đưa bí mật vào header, có ACL và validation | Với multi-tenant/cross-domain cần rule chặt hơn |
| Retry/DLQ | ID ổn định, timeout và cách xử lý trùng | Khi retry publish tạo message mới hoặc dead-letter nhiều lần |

## Ghi nhớ

**`replyTo` cho biết nơi muốn nhận phản hồi; `correlationId` giúp ghép đúng request và response; `timestamp` là thời gian do producer cung cấp; `type` mô tả ngữ nghĩa message.** Các trường như `messageId`, `appId`, `contentType` và `headers` bổ sung khả năng đọc hiểu, quan sát và liên kết nghiệp vụ.

Metadata hữu ích khi có **hợp đồng nhất quán** giữa publisher và consumer. Nó không thay thế việc định tuyến qua exchange/binding, publisher confirms, consumer acknowledgements, idempotency, retry/dead-letter, độ bền của quorum queue hay cơ chế bảo mật và giới hạn tải của RabbitMQ.

### Tài liệu tham khảo

- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — RPC Tutorial with Java](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [RabbitMQ — Direct Reply-to](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Message TTL](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/)
