# `basic.publish` và các tham số `exchange`, `routing key`, `properties`, `body`

Trong hệ thống nhắn tin bất đồng bộ, publisher không gọi trực tiếp một phương thức Java trên consumer. Publisher gửi một **message** tới RabbitMQ; broker dựa vào **exchange**, **routing key** và **binding** để chọn queue, rồi consumer nhận delivery từ queue đó. Đối với AMQP 0-9-1, thao tác gửi cơ bản là **`basic.publish`**.

Bài thuộc chương **Gửi thông điệp** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Nội dung tập trung vào ý nghĩa chính xác của các thành phần trong một lần publish, cách dùng RabbitMQ Java Client và Spring AMQP, và những điều phải bổ sung để có publisher confirm, xử lý message không route được, consumer acknowledgement, retry, dead-letter và vận hành ổn định.

Sau bài học, bạn có thể:

- Giải thích đường đi từ `basic.publish` tới exchange, binding, queue và consumer.
- Phân biệt các tham số của **lệnh AMQP** với **properties/body** đi kèm message.
- Chọn exchange và routing key phù hợp với `direct`, `topic`, `fanout` và default exchange.
- Đặt `contentType`, `contentEncoding`, `deliveryMode`, `messageId`, headers và body đúng hợp đồng dữ liệu.
- Dùng `mandatory` cùng publisher confirms/returns để nhận biết các trạng thái publish; tránh nhầm confirm với consumer ACK.
- Chẩn đoán lỗi `404 NOT_FOUND`, `NO_ROUTE`, queue không nhận message, kết quả không chắc chắn và giới hạn tải.

## 1. Một lần publish thực sự đi qua những đâu?

```mermaid
flowchart LR
    P["Order Service / publisher"] -->|"basic.publish: exchange + routing key"| E["orders.events / topic exchange"]
    E -->|"binding: orders.created"| Q1["billing.orders / queue"]
    E -->|"binding: orders.*"| Q2["audit.orders / queue"]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Audit consumer"]
    E -.->|"unroutable: mandatory return hoặc drop/AE"| U["Nhánh không có queue phù hợp"]
```

Trong sơ đồ, publisher gửi sự kiện `orders.created` đến `orders.events`. Nếu hai binding được tạo như trên, **cả hai queue đều có thể nhận một bản message**; mỗi queue và nhóm consumer của nó có trạng thái ACK riêng. Việc có hai queue đích không có nghĩa có hai lần gọi `basic.publish`.

Các vai trò không được nhầm lẫn:

| Thành phần | Vai trò | Không phải |
| --- | --- | --- |
| **Publisher** | Tạo payload, đặt metadata, gửi tới broker | Nơi quyết định consumer nào xử lý |
| **Exchange** | Chọn queue đích theo loại exchange và các binding | Kho chứa message để consumer đọc trực tiếp |
| **Routing key** | Chuỗi định tuyến đi kèm publish | Tên queue bắt buộc, trừ trường hợp đặc biệt của default exchange |
| **Binding** | Quy tắc nối exchange với queue hoặc exchange khác | Một consumer hay một lần ACK |
| **Queue** | Nhận message đã được route, lưu/giao theo loại queue | Tự đọc JSON và kiểm tra schema nghiệp vụ |
| **Consumer** | Nhận delivery, xử lý và ACK/NACK theo quy tắc | Bên tạo publisher confirm |

Một message có thể được route tới **nhiều queue**, nhưng nhiều consumer cùng một queue là mô hình chia việc: một delivery được giao cho một consumer tại một thời điểm; khi chưa ACK hoặc kết nối lỗi, message có thể được giao lại. Do đó, **routing, publish confirmation và consumer acknowledgement** là ba vấn đề khác nhau.

## 2. `basic.publish` ở mức AMQP 0-9-1

Ở cấp phương thức AMQP, `basic.publish` mang các trường chính:

| Trường phương thức | Kiểu/giá trị | Ý nghĩa |
| --- | --- | --- |
| `exchange` | Tên exchange, có thể là chuỗi rỗng `""` | Exchange mà message được gửi tới |
| `routing-key` | Chuỗi routing key | Giá trị để exchange so khớp các binding |
| `mandatory` | Boolean | Yêu cầu broker **trả lại** message không được route tới queue, theo quy tắc định tuyến |
| `immediate` | Boolean trong đặc tả AMQP 0-9-1 | RabbitMQ **không hỗ trợ** chế độ immediate; không sử dụng |

**`properties` và `body` không phải hai trường nằm trong chính method frame của `basic.publish`.** Chúng được truyền trong phần **content header** và **content body frames** đi theo message. Khi lập trình, RabbitMQ Java Client gom chúng vào tham số của hàm `basicPublish(...)` để API dễ sử dụng.

```mermaid
sequenceDiagram
    participant P as Publisher / Java Client
    participant R as RabbitMQ
    participant Q as Queue
    participant C as Consumer
    P->>R: basic.publish(exchange, routingKey, mandatory)
    P->>R: Content header: basic properties + body size
    P->>R: Content body frame(s): byte[] payload
    R->>R: Exchange áp dụng bindings
    R->>Q: Route khi khớp
    R-->>P: Publisher confirm (nếu bật)
    Q->>C: basic.deliver + body + properties
    C-->>R: basic.ack / basic.nack theo cách xử lý
```

Sơ đồ là đường đi thành công mang tính logic, **không mô tả đầy đủ mọi frame** và không có nghĩa hai chiều confirm/consumer ACK liên kết một-một. Trên mạng, body lớn có thể được chia thành nhiều frame theo `frame-max`; các frame thuộc **một lần publish** vẫn tạo thành một message. Sau khi gọi API publish, client không mặc nhiên nhận một kết quả “message đã vào queue” nếu chưa bật và xử lý cơ chế quan sát tương ứng.

### Hàm trong RabbitMQ Java Client

Một overload phổ biến:

```java
// Các biến exchange, routingKey, mandatory, props, body đã được chuẩn bị.
channel.basicPublish(exchange, routingKey, mandatory, props, body);
```

Trong API Java:

- `exchange` và `routingKey` là **tham số định tuyến**.
- `mandatory` quy định cách broker xử lý message **không có queue đích sau routing**.
- `props` là **basic properties/headers**; có thể là `null` khi không cần metadata, nhưng production nên quy định rõ các trường quan trọng.
- `body` là **byte array do publisher đã serialize**, không phải object Java được broker tự chuyển đổi.

Không dùng overload `immediate=true` kiểu cũ để yêu cầu giao thẳng cho consumer online. RabbitMQ không hỗ trợ immediate publishing; dùng kiểu queue, TTL, back-pressure và logic nghiệp vụ phù hợp thay vì cố bật tính năng không được hỗ trợ.

## 3. Tham số `exchange`: gửi đến đâu?

`exchange` là tên của exchange **trong vhost của AMQP connection hiện tại**. Cùng một tên exchange ở hai vhost khác nhau là hai tài nguyên độc lập.

### 3.1. Gửi tới một exchange có tên

Giả sử topology được khai báo:

```text
exchange:    orders.events     type=topic
queue:       billing.orders
binding:     orders.events --[orders.created]--> billing.orders
publish:     exchange="orders.events", routingKey="orders.created"
```

`orders.events` phải tồn tại, đúng vhost, có loại exchange/binding phù hợp và publisher phải có quyền cần thiết. Nếu publish tới **exchange không tồn tại**, broker thường đóng **channel** với lỗi `404 NOT_FOUND`; đây **không phải** trường hợp unroutable thông thường mà `mandatory` giải quyết.

Không thể suy ra tên exchange dựa trên tên queue. Exchange `orders.events` có thể route tới nhiều queue, và một queue có thể nhận message từ nhiều exchange qua các binding khác nhau.

### 3.2. Default exchange: chuỗi tên rỗng

RabbitMQ có **default exchange** là direct exchange được định danh bằng tên rỗng `""`. Mỗi queue được tạo trong một vhost có binding mặc định theo **tên queue**. Vì vậy, có thể publish trực tiếp tới queue bằng:

```java
channel.basicPublish(
        "",                 // Default exchange
        "billing.orders",   // Routing key bằng đúng tên queue
        true,               // mandatory
        properties,
        body);
```

Điều này **không biến `routingKey` thành “tên queue” trong mọi trường hợp**. Nó chỉ đúng với binding mặc định của default exchange. Khi publisher gửi vào một topic/direct/fanout exchange có tên, routing key được diễn giải theo binding của exchange đó.

Nếu default exchange không tìm thấy queue mang tên đúng với routing key, message là **unroutable**; với `mandatory=true` broker có thể trả `basic.return`. Không cần và không thể khai báo lại default exchange theo cách thông thường.

### 3.3. Không nên tự ý khai báo exchange có tên dành riêng

RabbitMQ cung cấp các exchange dựng sẵn với tiền tố `amq.`; một số tên được dành riêng cho broker. Dùng tên ứng dụng rõ ràng như `orders.events`, `payments.commands` hoặc namespace được nhóm vận hành phê duyệt, tránh trùng tên có quy tắc đặc biệt.

## 4. `routing key`: một chuỗi, nhiều cách hiểu

Routing key là chuỗi publisher gửi cùng lệnh publish. **Loại exchange quyết định cách diễn giải**:

| Exchange type | Ví dụ publish | Binding ví dụ | Message có khớp không? |
| --- | --- | --- | --- |
| **Direct** | `orders.created` | `orders.created` | Có, so khớp chính xác |
| **Direct** | `orders.created.eu` | `orders.created` | Không |
| **Topic** | `orders.created` | `orders.*` | Có; `*` khớp đúng một từ giữa dấu chấm |
| **Topic** | `orders.created.eu` | `orders.#` | Có; `#` khớp không hoặc nhiều từ |
| **Topic** | `orders.created.eu` | `orders.*` | Không; có hai từ sau `orders` |
| **Fanout** | Bất kỳ chuỗi | Bất kỳ binding tới queue | Exchange fanout không lọc theo routing key |
| **Headers** | Bất kỳ chuỗi | Binding arguments trên headers | Quyết định theo điều kiện headers, không chỉ routing key |
| **Default exchange** | `billing.orders` | Queue tên `billing.orders` | Có khi queue đó tồn tại trong vhost |

Với **topic exchange**, cần thiết kế quy ước routing key ổn định, ví dụ `orders.created`, `orders.cancelled`, `payments.completed`. Một dấu chấm thừa hoặc sai cấp có thể làm message không đến queue dự kiến.

Ví dụ:

```text
Exchange orders.events (topic)
  binding orders.created -> billing.orders
  binding orders.*       -> audit.orders
  binding orders.#       -> analytics.orders

Publish "orders.created"
  => billing.orders, audit.orders, analytics.orders

Publish "orders.created.eu"
  => analytics.orders

Publish "payments.completed"
  => không queue nào qua các binding trên
```

**Chú ý:** bảng và ví dụ giả định chỉ có các binding đã nêu. Thêm binding mới, alternate exchange hay một tầng exchange-to-exchange sẽ làm tập queue đích thay đổi. Đừng chỉ xem một binding riêng lẻ khi chẩn đoán thông điệp “mất”.

### Routing key không phải chỗ cất dữ liệu nhạy cảm

Tên routing key có thể xuất hiện trong log, công cụ quản trị, trường returned message và thông tin vận hành. Tránh gắn email, JWT, địa chỉ hoặc token vào `routingKey`. Nếu cần phân vùng theo tenant hoặc ID, cân nhắc ranh giới vhost, chính sách quyền và khả năng dữ liệu bị liên kết/tái định danh.

## 5. `properties`: metadata gắn với message

Trong AMQP 0-9-1, `BasicProperties` chứa các thuộc tính chuẩn và bảng `headers` do ứng dụng định nghĩa. Chúng đi cùng message đến consumer (theo semantics của broker và các cơ chế bổ sung); **RabbitMQ không tự đọc JSON trong body để tạo properties tương ứng**.

| Property | Ví dụ | Vai trò thực tế | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| `contentType` | `application/json` | Gợi ý định dạng payload | Không chứng minh body thực sự là JSON hợp lệ |
| `contentEncoding` | `UTF-8` | Convention về cách biểu diễn byte | Không tự encode/giải nén; các client phải thống nhất cách hiểu |
| `deliveryMode` | `2` | Chỉ thị message persistent | Cần kết hợp queue/dữ liệu và confirms, không bảo đảm exactly-once |
| `messageId` | `evt-123` | ID ổn định của một event | Broker không tự deduplicate theo ID này |
| `correlationId` | ID ngẫu nhiên | Liên kết request/reply hoặc truy vết | Không dùng access token/PII làm correlation ID |
| `replyTo` | `reply.billing` | Địa chỉ nhận phản hồi trong RPC-style messaging | Consumer chỉ phản hồi nếu ứng dụng được thiết kế như vậy |
| `type` | `orders.created` | Loại sự kiện do ứng dụng quy ước | Không tự chuyển thành routing key |
| `timestamp` | Thời điểm event | Metadata thời gian | Không thay thế đồng hồ/timestamp nghiệp vụ đã chuẩn hóa |
| `expiration` | `"30000"` | TTL tính theo mili-giây ở per-message TTL của RabbitMQ | Không phải scheduler đảm bảo giao đúng sau 30 giây |
| `priority` | `5` | Mức ưu tiên khi loại queue/cấu hình hỗ trợ | Không làm mọi queue tự trở thành priority queue |
| `headers` | `schema-version: 1` | Metadata tùy biến | Không nhúng mật khẩu, token hoặc payload nhạy cảm |

### Ví dụ properties cho một event JSON

```java
AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .contentEncoding("UTF-8")
        .deliveryMode(2)
        .messageId("evt-123")
        .correlationId("trace-456")
        .type("orders.created")
        .headers(Map.of("schema-version", 1))
        .build();
```

**`messageId` là một quy ước nghiệp vụ.** Nếu publisher retry một event vì chưa nhận được confirm, cần giữ cùng event ID qua các lần retry để consumer nhận biết trùng. Sinh message ID mới **cho mỗi lần thử** khiến việc deduplicate khó hơn.

### `headers` khác `routingKey` và `contentType`

Các header như `schema-version` do ứng dụng tự đặt không phải trường chuẩn `contentType`; routing bằng **headers exchange** có thể xem xét một số header theo binding arguments. Với direct/topic/fanout thông thường, thêm header `region=apac` **không làm thay đổi routing** trừ khi cấu hình exchange hoặc plugin cụ thể sử dụng nó.

### `expiration`, priority và persistent message

**Per-message TTL** thường được đặt bằng chuỗi số mili-giây, ví dụ `expiration("30000")`. Nó giới hạn tuổi message theo ngữ nghĩa RabbitMQ queue, có thể dẫn đến expiry/dead-letter khi có policy phù hợp; **không phải delay 30 giây rồi tự publish lại**. Với delayed processing, cần thiết kế retry/delay và dead-letter phù hợp.

`deliveryMode=2` thường dùng cho message cần persistent storage; cùng với **durable queue**, publisher confirm và loại queue thích hợp mới đáp ứng tốt hơn mục tiêu tránh mất dữ liệu. **Quorum queue** có replication/đồng thuận riêng và chi phí riêng; property persistent không tự biến classic queue thành quorum queue.

## 6. `body`: dữ liệu thật được gửi dưới dạng `byte[]`

RabbitMQ không nhận trực tiếp POJO Java qua wire. Ứng dụng cần **serialize** object thành byte, rồi consumer deserialize theo contract. Hai phía phải thống nhất:

- Định dạng: JSON, plain text, Avro, Protobuf hoặc binary riêng.
- Charset: ví dụ JSON UTF-8; không dựa vào default charset của JVM.
- Schema/version: tên event, những field bắt buộc, kiểu, giá trị null/default và chiến lược nâng cấp.
- Giới hạn: kích thước body, độ sâu JSON, payload sau giải nén, memory downstream.
- Bảo mật: tối thiểu hóa PII/bí mật, TLS, quyền, log/tracing và DLQ.

Ví dụ JSON:

```json
{
  "eventId": "evt-123",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:10:00Z",
  "data": {
    "orderId": "O-1001",
    "totalMinor": 259900,
    "currency": "VND"
  }
}
```

Publisher dùng Jackson `ObjectMapper.writeValueAsBytes(...)` hoặc một serializer phù hợp, hoặc chủ động `getBytes(StandardCharsets.UTF_8)` nếu đã có JSON hợp lệ. **Đặt `contentType=application/json` không làm chuỗi bất kỳ trở thành JSON hợp lệ**. Nếu mã hóa/nén, phải cập nhật contract và metadata để consumer giải mã đúng thứ tự.

Tránh:

```java
byte[] body = object.toString().getBytes(); // Có thể không phải JSON; charset ngầm.
```

Hãy dùng serializer được kiểm thử, kiểm tra size trước khi publish và **không log toàn bộ body** khi có dữ liệu nhạy cảm. Với payload lớn, có thể lưu file/object trong storage phù hợp rồi gửi **tham chiếu + checksum + quyền truy cập** thay vì đưa toàn bộ nội dung qua queue.

## 7. `mandatory` và hành vi khi không có queue đích

Đây là điểm dễ hiểu nhầm khi mới dùng `basic.publish`: **exchange có tồn tại không đồng nghĩa message được queue nào nhận**.

Giả sử publisher gửi `payments.completed` tới topic exchange `orders.events`, nhưng các binding chỉ nhận `orders.#`.

| Tình huống | Kết quả routing | Điều publisher có thể thấy |
| --- | --- | --- |
| Có ít nhất một queue đích | Message được route vào queue theo quy tắc broker | Publisher confirms nếu bật; không có `basic.return` vì unroutable |
| Không có queue đích, `mandatory=false` | Message có thể bị loại bỏ nếu không có đường đi thay thế | Publish vẫn có thể được broker confirm thành công; không mặc định có lỗi cho caller |
| Không có queue đích, `mandatory=true` | Broker trả message về publisher qua `basic.return` | Return listener/callback nhận mã, text, routing data, properties và body |
| Exchange tên không tồn tại | Lệnh publish không hợp lệ | Broker thường đóng channel bằng `404 NOT_FOUND`, không phải return `NO_ROUTE` bình thường |
| Exchange cấu hình alternate exchange (AE) | Broker có thể thử route qua AE | Kết quả return còn phụ thuộc message cuối cùng có được route tới queue qua AE hay không |

Một return thông thường có mã như `312 NO_ROUTE` khi message không tìm được queue đích. **`basic.return` không phải publisher `basic.nack`**: một publish unroutable có thể nhận **return** rồi vẫn được broker gửi **publisher confirm ACK**. Vì vậy, với requirement “message chắc chắn đã được định tuyến tới queue”, cần đánh giá cả **return** lẫn **confirm**.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Exchange
    P->>E: basic.publish(mandatory=true, key không khớp)
    E->>E: Không có queue nào nhận
    E-->>P: basic.return(312 NO_ROUTE, properties, body)
    E-->>P: basic.ack publisher confirm nếu đã bật và xử lý thành công
```

Sơ đồ là thứ tự thông điệp liên quan trên kênh publisher cho tình huống minh họa; code thực tế cần đăng ký callback trước khi publish và xử lý kết quả bất đồng bộ. **Không coi một confirm ACK là xác nhận consumer đã đọc message**.

## 8. Ví dụ RabbitMQ Java Client: publish JSON có confirm và return

Đoạn dưới đây tạo topology demo để có một queue nhận `orders.created`, sau đó gửi message JSON UTF-8. Ví dụ sử dụng RabbitMQ Java Client; chạy trong vhost thử nghiệm với quyền phù hợp. Các tên exchange/queue và credentials cần điều chỉnh khi dùng thật.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public class ReliableBasicPublishDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Trong hệ thống thực: cấu hình vhost, user riêng và TLS phù hợp.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "billing.orders", true, false, false, null);
            channel.queueBind(
                    "billing.orders", "orders.events", "orders.created");

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener((replyCode, replyText, returnedExchange,
                                       returnedKey, returnedProps, returnedBody) -> {
                returned.set(true);
                // Chỉ log metadata không nhạy cảm; không in returnedBody.
                System.err.println("Unroutable publish: " + replyCode
                        + " " + replyText + " exchange=" + returnedExchange
                        + " routingKey=" + returnedKey);
            });

            channel.confirmSelect(); // Bật publisher confirms cho channel.

            String json = """
                    {"eventId":"evt-123","eventType":"orders.created",
                     "data":{"orderId":"O-1001"}}
                    """;
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId("evt-123")
                    .type("orders.created")
                    .headers(Map.of("schema-version", 1))
                    .build();

            channel.basicPublish(
                    "orders.events", "orders.created", true, props, body);

            channel.waitForConfirmsOrDie(5000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Publish confirmed but no queue received the message");
            }
            System.out.println("Broker confirmed a routed publish");
        }
    }
}
```

Đoạn code dùng **Java text blocks (Java 15+)**; với phiên bản Java cũ, thay `"""..."""` bằng chuỗi JSON thông thường. API `addReturnListener` và cấu hình confirm cần phù hợp version RabbitMQ Java Client đang dùng.

**Các điểm quan trọng của ví dụ:**

1. `exchangeDeclare` và `queueDeclare` ở đây chỉ để tạo topology demo. Trong production, có thể quản lý topology tập trung và chỉ publish/kiểm tra queue đã provision.
2. `channel.confirmSelect()` bật confirm **trước** khi publish. `waitForConfirmsOrDie` chỉ minh họa đồng bộ đơn giản, không phù hợp throughput cao vì chờ theo từng batch/mỗi publish.
3. `mandatory=true` yêu cầu broker trả message nếu cuối cùng không được route đến queue, còn return listener tiếp nhận thông tin đó. Nếu không xử lý return, vẫn có thể đánh dấu publish sai là “thành công”.
4. `deliveryMode(2)`, durable queue và confirm là các phần của bảo đảm phía broker; **không chứng minh Billing consumer đã commit DB**.
5. `messageId("evt-123")` chỉ minh họa. Với retry production, phải giữ ID **ổn định theo event**, không dùng ngẫu nhiên mới cho mọi lần gửi lại.
6. Một lỗi mạng có thể khiến producer **không biết kết quả** dù broker đã nhận message. Không đồng nhất “không nhận được confirm” với “message chắc chắn chưa được gửi”.

### Publish tới default exchange với Java Client

Khi thật sự muốn định tuyến bằng đúng tên queue:

```java
channel.basicPublish(
        "",               // Default exchange
        "billing.orders", // Routing key == queue name
        true,
        props,
        body);
```

Nếu queue chưa tồn tại, `mandatory=true` giúp producer quan sát việc message không route được; nó **không tự tạo queue**. Nên phân biệt lỗi **khai báo topology** với lỗi **không có binding**.

## 9. Spring AMQP: `send` và `convertAndSend`

Spring AMQP thường sử dụng `RabbitTemplate`. Hai nhóm API đáng phân biệt:

- `send(exchange, routingKey, Message)`: gửi **body byte[] và MessageProperties đã tạo**; phù hợp khi publisher tự kiểm soát chính xác dữ liệu và metadata.
- `convertAndSend(exchange, routingKey, Object)`: dùng `MessageConverter` để chuyển object thành Message trước khi publish; kết quả `contentType`, headers và format tùy converter.

### 9.1. Khai báo exchange, queue và binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderPublishingTopology {
    @Bean
    TopicExchange orderEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.orders").build();
    }

    @Bean
    Binding billingOrdersBinding(Queue billingQueue, TopicExchange orderEvents) {
        return BindingBuilder.bind(billingQueue)
                .to(orderEvents)
                .with("orders.created");
    }
}
```

Khi `RabbitAdmin` hoặc cơ chế tự khai báo phù hợp được bật, Spring dùng những bean này để khai báo topology. Nếu nhiều service cùng khai báo tài nguyên có tên giống nhau nhưng `durable`/type/arguments khác nhau, RabbitMQ có thể trả `406 PRECONDITION_FAILED` và đóng channel. Hãy xác định rõ **quyền sở hữu topology**, không coi `basic.publish` là thao tác khai báo queue.

### 9.2. Publisher chủ động tạo byte và properties

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String validatedJson, String eventId) {
        byte[] bytes = validatedJson.getBytes(StandardCharsets.UTF_8);

        Message message = MessageBuilder.withBody(bytes)
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId)
                .setHeader("schema-version", 1)
                .build();

        rabbitTemplate.send(
                "orders.events", "orders.created",
                message, new CorrelationData(eventId));
    }
}
```

Tham số `validatedJson` ở đây phải là JSON đã được serialize/validate bởi ứng dụng. `RabbitTemplate.send(...)` sẽ gửi những byte đã có; nó **không parse lại JSON để bảo đảm schema đúng**. `CorrelationData` giúp ứng dụng liên kết callback confirm với một lần publish; nó không tự động deduplicate hoặc thay thế lưu trạng thái event/outbox.

### 9.3. Cấu hình confirms, returns và mandatory

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Đây là ví dụ thuộc tính Spring Boot phổ biến; cần đối chiếu phiên bản Spring Boot/Spring AMQP đang sử dụng. Trong production, bổ sung user/vhost/TLS/secret và chính sách network phù hợp.

Một `RabbitTemplate` có thể được cấu hình callbacks:

```java
// Gắn callbacks trong bước cấu hình RabbitTemplate, trước khi bắt đầu publish.
rabbitTemplate.setConfirmCallback((correlationData, ack, cause) -> {
    // Đối chiếu ack/nack với eventId/outbox, xử lý kết quả.
    // Không coi ack này là consumer đã xử lý xong.
});

rabbitTemplate.setReturnsCallback(returned -> {
    // returned.getReplyCode(), getReplyText(), getExchange(), getRoutingKey()
    // Message có thể chứa body nhạy cảm: không dump returned.getMessage().
    // Đánh dấu lỗi routing; kiểm tra exchange, binding, vhost và quyền.
});
```

Callbacks trên cần được kết nối vào **đúng instance `RabbitTemplate`** được ứng dụng dùng và quản lý một cách thread-safe, có xử lý lỗi/bất đồng bộ phù hợp. Nếu cần bảo đảm theo từng event, lưu trạng thái gửi/outbox bền vững và ghép kết quả confirm/return theo correlation ID; **không chỉ ghi log rồi coi nghiệp vụ đã hoàn tất**.

Với `convertAndSend`, hãy lựa chọn `Jackson2JsonMessageConverter` hoặc converter phù hợp với thư viện/version và DTO của dự án, sau đó xác minh byte và metadata thực nhận ở consumer. Đừng trông chờ converter mặc định luôn tạo JSON UTF-8 chỉ vì object là POJO.

## 10. Publisher confirms, consumer acknowledgements và retry: ba lớp khác nhau

| Cơ chế | Tín hiệu đi theo chiều nào? | Trả lời được câu hỏi gì? | Không trả lời được gì? |
| --- | --- | --- | --- |
| `basic.publish` | Publisher → broker | Publisher đã phát lệnh gửi vào channel | Broker có chắc đã tiếp nhận/lưu/route không? |
| `basic.return` | Broker → publisher khi `mandatory` và không route được | Có ít nhất một trường hợp message không đến queue đích | Consumer đã xử lý hay chưa |
| Publisher `basic.ack`/`basic.nack` (confirm mode) | Broker → publisher | Broker xác nhận/xử lý lỗi publish theo semantics RabbitMQ | Business transaction của consumer |
| Consumer `basic.deliver` | Broker → consumer | Một delivery được gửi cho consumer | Nghiệp vụ đã commit |
| Consumer `basic.ack` | Consumer → broker | Delivery trên queue/channel đó được xác nhận xử lý | Publisher ở đâu hay queue khác đã ACK |
| Consumer `basic.nack`/`basic.reject` | Consumer → broker | Consumer từ chối và chọn requeue hay không | Message luôn được lưu vào DLQ nếu chưa cấu hình DLX |

### Tình huống kết quả không chắc chắn

Giả sử `Order Service` gọi `basic.publish` và broker nhận event, nhưng **TCP đứt trước khi confirm quay về client**. Publisher chỉ biết nó **chưa quan sát được confirm**; không thể kết luận chắc message chưa được lưu. Nếu ứng dụng retry ngay với event ID mới, Billing có thể tạo hóa đơn hai lần.

Một thiết kế tin cậy thường bao gồm:

1. **Event ID ổn định** và contract payload rõ ràng.
2. **Outbox** để ghi event cần phát cùng transaction tạo dữ liệu nghiệp vụ, sau đó publisher đọc và publish.
3. **Publisher confirm/return** để ghi nhận trạng thái đã xác nhận, lỗi routing và kết quả chưa chắc chắn.
4. **Retry có backoff và giới hạn**, tránh vòng lặp nóng khi broker/network hoặc permission gặp lỗi.
5. **Consumer idempotent**, lưu dấu event đã xử lý cùng transaction nghiệp vụ và ACK sau khi kết quả cần thiết đã commit.
6. **DLX/DLQ** cho lỗi không thể xử lý, cấu hình rành mạch theo queue; bảo vệ dữ liệu trong DLQ và quy trình replay.

Chưa có cơ chế nào trong số này **tự tạo exactly-once end-to-end** giữa RabbitMQ và database của consumer. Khi ứng dụng dùng lại event ID và đối soát idempotency đúng, rủi ro side effect trùng được giảm đáng kể.

## 11. Những lỗi thường gặp với `basic.publish`

| Triệu chứng | Nguyên nhân đáng kiểm tra | Bước xử lý |
| --- | --- | --- |
| `404 NOT_FOUND - no exchange ...` | Publish vào exchange chưa tồn tại hoặc sai vhost/tên | Kiểm tra tên exchange, vhost, provisioning và thời điểm khởi tạo; mở channel mới sau khi sửa |
| `406 PRECONDITION_FAILED` khi ứng dụng khởi động | Khai báo lại queue/exchange với thuộc tính khác | So sánh topology và code khai báo, không retry vô hạn |
| Publisher không thấy exception nhưng queue rỗng | Binding không khớp, routing key sai, hoặc consumer ACK nhanh | Kiểm tra topology, mandatory return, metrics publish/deliver/ack |
| `basic.return(312 NO_ROUTE)` | Exchange có nhưng không route được tới queue nào | Kiểm tra binding, routing key, alternate exchange và vhost |
| Confirm ACK thành công mà nghiệp vụ không chạy | Confirm không phải consumer ACK; có thể message unroutable | Kiểm tra returns và luồng consumer/DLQ |
| Gửi message bị chặn/lâu bất thường | Broker memory/disk alarm hoặc connection blocked/flow control | Kiểm tra alarm, backlog, queue policy, throughput, resource limits |
| Payload JSON không parse được | `body` hoặc `contentType/contentEncoding` không khớp contract | Kiểm tra serializer, UTF-8, schema version, nén và giới hạn byte |
| Consumer xử lý trùng event | Publisher retry thiếu confirm hoặc delivery bị redeliver | Event ID ổn định, consumer idempotent, ACK đúng thời điểm |
| Message vào DLQ | Lỗi ở queue/consumer như reject, TTL, giới hạn delivery | Đọc chính sách DLX và nguyên nhân; không quy mọi DLQ cho publish |
| Publish thất bại sau failover | Connection/channel mất, queue hoặc quorum chưa sẵn sàng | Kiểm tra reconnect, topology, quorum majority, xác nhận publish chưa rõ kết quả |

**Không nhầm `channel.close` với `connection.close`.** Publish vào exchange không tồn tại có thể làm channel bị đóng (`404`), trong khi những channel khác trên cùng connection vẫn có thể hoạt động. Mất TCP/TLS hoặc broker node dừng làm mọi channel phụ thuộc connection đó mất liên lạc. Sau khi channel đã đóng, không retry publish trên chính channel ấy; mở mới sau khi giải quyết nguyên nhân.

## 12. Giám sát đường gửi message và khắc phục sự cố

Trên node RabbitMQ có CLI và quyền tương ứng, các lệnh sau giúp quan sát tài nguyên và trạng thái:

```bash
# Xem exchange / loại exchange trong vhost mặc định.
rabbitmqctl list_exchanges -p / name type durable

# Kiểm tra source exchange, queue đích và routing key ở bindings.
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Kiểm tra queue đã tồn tại, backlog và consumer chưa.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Quan sát connection khi publisher có lỗi mạng/flow control.
rabbitmqctl list_connections name state channels

# Sức khỏe node/cluster.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Tên cột/CLI có thể khác theo RabbitMQ release. Trong production, nên quan sát **publish rate**, **return rate**, confirm latency/nack, queue ingress, `messages_ready`, `messages_unacknowledged`, consumer count, memory/disk alarms và connection state bằng hệ thống metrics phù hợp (Management/Prometheus nếu có).

### Runbook từ publisher đến consumer

1. **Chụp context publish an toàn:** event ID, exchange, routing key, vhost, kích thước body, content type, thời điểm gửi và mã lỗi. Không dump token, PII hoặc toàn bộ body.
2. **Kiểm tra exchange tồn tại:** đúng tên, type, quyền publish và vhost. Nếu `404`, sửa resource trước khi retry.
3. **Duyệt binding:** với direct/topic/fanout, tính chính xác routing key nào khớp và queue nào phải nhận. Đối với E2E binding, theo dõi đến queue cuối.
4. **Phân loại return/confirm:** return cho biết unroutable, confirm phản ánh kết quả broker; đừng chỉ dựa vào một trong hai.
5. **Kiểm tra queue/consumer:** queue có đang tích message, consumer online, prefetch/ACK phù hợp, DLX có hoạt động, message có expired không.
6. **Xem trạng thái node và queue:** disk/memory alarm, network/TLS, quorum majority, reconnect và khả năng lưu message.
7. **Thử end-to-end an toàn:** gửi message với event ID duy nhất trên môi trường thử nghiệm hoặc một luồng được kiểm soát, xác minh queue đích, return/confirm và consumer ACK. Không gửi payload nhạy cảm tới queue test thiếu quyền.

### Chẩn đoán một routing key với binding thực tế

Giả sử `orders.events` là topic exchange:

```text
binding -> billing.orders   key=orders.created
binding -> audit.orders     key=orders.*
binding -> analytics.orders key=orders.#
```

Khi publish `orders.created.eu`, chỉ `analytics.orders` khớp trong topology này. Nếu Billing báo mất sự kiện, cần hỏi: **yêu cầu của Billing có thực sự bao gồm event khu vực (`orders.created.eu`) không?** Nếu có, thay đổi hợp đồng routing/binding có kiểm soát; **tăng số Billing consumers không sửa được việc binding không khớp**.

## 13. Bảo mật, giới hạn tải và vận hành an toàn

**Bảo mật ở publisher:**

- Dùng tài khoản RabbitMQ riêng có quyền `write` phù hợp trên exchange, và quyền khai báo topology chỉ khi ứng dụng thật sự sở hữu tài nguyên.
- Dùng TLS xác minh certificate và hostname, quản lý credentials qua cơ chế secret của môi trường; không hardcode mật khẩu vào code/log.
- Chỉ đưa dữ liệu cần thiết vào body, tránh token/PII trong routing key, headers, `correlationId` hoặc `messageId`.
- Khi cần giữ nội dung bí mật với trung gian lưu chuyển, dùng mã hóa payload ở ứng dụng và quản lý khóa phù hợp; TLS chỉ bảo vệ các chặng mạng đã được cấu hình.

**Giới hạn tải:**

- Giới hạn kích thước payload, số publish đồng thời và số message đang chờ confirm; tránh giữ vô hạn trong bộ nhớ producer.
- Xử lý `connection.blocked`/flow control khi broker memory hoặc disk alarm; một lời gọi publish không bị lỗi ngay không đồng nghĩa broker không quá tải.
- Dùng batching hoặc asynchronous confirms khi có nhu cầu throughput lớn và thư viện hỗ trợ, nhưng phải giữ mapping giữa confirm sequence và event ID.
- Chọn loại queue phù hợp (classic/quorum), chính sách message TTL/length, consumer prefetch, retry/DLX và năng lực downstream để tránh backlog tăng không giới hạn.

**Vận hành cluster:**

- Một connection client gắn với một node RabbitMQ tại một thời điểm. Node ngừng hoạt động khiến connection đó mất; reconnect tới node khác không tự bảo đảm mọi message chưa confirm đã thất bại hoặc đã lưu.
- Quorum queue cần đa số thành viên khả dụng để duy trì các thao tác cần quorum; kết nối AMQP thành công không bảo đảm mọi quorum queue đều đang có khả năng phục vụ.
- Publisher confirms và message persistence cần đánh giá cùng trạng thái cluster, thay vì dựa vào việc có ba node mà kết luận mọi message đã có ba bản sao.

## 14. Bài tập thực hành từng bước

**Lab 1 — Publish thành công qua topic exchange**

1. Tạo topic exchange `orders.events` và durable queue `billing.orders` trong vhost lab.
2. Bind `billing.orders` bằng key `orders.created`.
3. Publish JSON UTF-8 với `exchange=orders.events`, `routingKey=orders.created`, `contentType=application/json`, `deliveryMode=2`.
4. Bật confirms và xử lý returns; xác nhận broker đã nhận/routing theo các tín hiệu quan sát được.
5. Tạo consumer nhận message và chỉ ACK sau khi validate/ghi kết quả; theo dõi `ready` và `unacknowledged`.

**Lab 2 — Routing key không khớp**

1. Giữ nguyên binding chỉ nhận `orders.created`.
2. Publish `orders.cancelled` với `mandatory=true` và return listener.
3. Quan sát `basic.return`; phân biệt nó với publisher confirm ACK.
4. Thêm binding phù hợp rồi thử lại, kiểm tra queue nhận message.

**Lab 3 — Exchange không tồn tại**

1. Trên một channel **thử nghiệm riêng**, publish tới `orders.missing`.
2. Quan sát channel shutdown/`404 NOT_FOUND` ở broker và client.
3. Sửa tên exchange hoặc tạo exchange đúng trước khi mở channel mới; không lặp thao tác sai trên channel đã đóng.

**Lab 4 — Kết quả không chắc chắn khi mất connection**

Giả lập tình huống publisher gửi nhưng không quan sát được confirm do ngắt network. Thiết kế bảng trạng thái event/outbox, giữ `eventId` cố định khi retry và chứng minh consumer idempotent không tạo hóa đơn hai lần. Đây là bài kiểm tra nghiệp vụ, **không thể chứng minh đúng chỉ bằng việc đếm số callback confirm**.

## 15. Câu hỏi tự kiểm tra

1. Trong AMQP 0-9-1, `basic.publish` mang những trường method nào? `properties` và `body` được truyền ở phần nào của message?
2. Vì sao `exchange=""` có thể route bằng tên queue, nhưng `exchange="orders.events"` không bắt buộc `routingKey` bằng tên queue?
3. Với topic exchange, `orders.*` và `orders.#` khác nhau khi gặp `orders.created.eu` như thế nào?
4. Nếu message vào topic exchange tồn tại nhưng không có binding khớp, điều gì xảy ra với `mandatory=false` và `mandatory=true`?
5. Vì sao `basic.return(312 NO_ROUTE)` và publisher confirm ACK có thể xuất hiện cho cùng một lần publish?
6. Property `deliveryMode=2` có tự đảm bảo message được lưu và consumer xử lý đúng một lần không?
7. Tại sao `contentType=application/json` không làm `body` trở thành JSON và `messageId` không tự chống trùng?
8. Trong Spring AMQP, `send` khác `convertAndSend` ở đâu? Converter ảnh hưởng metadata/payload ra sao?
9. Nếu publish tới exchange chưa tồn tại và broker đóng channel, có thể tiếp tục publish trên channel đó không?
10. Mất confirm sau khi gửi có phải bằng chứng broker chưa nhận message? Producer/consumer cần thiết kế gì để retry an toàn?
11. Publisher confirm, consumer ACK và DLX giải quyết những giai đoạn khác nhau ra sao?
12. Khi memory/disk alarm tăng hoặc quorum queue không có đa số thành viên, việc `basic.publish` có thể chịu ảnh hưởng gì?

## 16. Ghi nhớ

**`basic.publish` gửi một message vào exchange được chọn bằng `exchange`, cung cấp `routing key` cho quy tắc định tuyến, mang `properties` mô tả metadata và `body` là byte đã được ứng dụng serialize.** Mỗi binding của exchange có thể đưa message tới một hoặc nhiều queue; queue và consumer xử lý delivery/ACK ở các bước sau. `mandatory` cùng `basic.return` giúp phát hiện không có queue đích; publisher confirms giúp xác nhận kết quả xử lý publish ở broker; **cả hai không thay thế consumer ACK hay kết quả giao dịch nghiệp vụ**.

Để gửi message tin cậy bằng RabbitMQ Java Client hoặc Spring AMQP, hãy quản lý topology và vhost rõ ràng, thống nhất content type/encoding/schema, sử dụng confirm + return, giữ event ID ổn định khi retry, làm consumer idempotent và giám sát queue/cluster. Phân biệt đúng **gửi**, **định tuyến**, **lưu/giao** và **xử lý xong** là nền tảng của một hệ thống nhắn tin bất đồng bộ đáng tin cậy.
