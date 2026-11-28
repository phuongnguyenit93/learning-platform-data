# Khai báo exchange, queue và binding bằng RabbitMQ Java Client

Trong một hệ thống nhắn tin bất đồng bộ dùng RabbitMQ, ứng dụng gửi sự kiện thường không biết trước những ứng dụng nào sẽ xử lý chúng. Thay vì hard-code danh sách consumer trong producer, ta khai báo một **exchange** để nhận message, các **queue** để chứa message và các **binding** quy định đường đi từ exchange đến queue. Với Java, có thể tạo toàn bộ cấu trúc này bằng API của thư viện `com.rabbitmq:amqp-client`.

Bài học tập trung vào **RabbitMQ Java Client cho AMQP 0-9-1** (`com.rabbitmq.client.ConnectionFactory`, `Connection`, `Channel`). Đây là những API khai báo topology trực tiếp qua kết nối RabbitMQ, khác với RabbitMQ Stream Java Client và khác với cách cấu hình bằng Spring AMQP.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của exchange, queue, binding và routing key trong một topology RabbitMQ.
- Kết nối RabbitMQ từ Java và dùng `Channel` để khai báo exchange, queue, binding.
- Chọn đúng loại exchange và thuộc tính `durable`, `exclusive`, `autoDelete`, `arguments` cho nhu cầu sử dụng.
- Tạo một ví dụ có thể chạy: sự kiện đơn hàng được phân phối đến hai nhóm xử lý độc lập.
- Kiểm tra topology đã khai báo và xử lý các lỗi phổ biến như `PRECONDITION_FAILED`, tài nguyên không tồn tại hoặc message không được route.
- Biết khi nào dùng queue tạm, queue quorum, passive declaration và policy.

## 2. Mô hình exchange → binding → queue

Ví dụ hệ thống thương mại điện tử phát sinh ba sự kiện: `orders.created`, `orders.paid`, `orders.cancelled`.

- `order-service` là **producer**, gửi sự kiện tới exchange `orders.events`.
- `billing-service` nhận sự kiện `orders.created` và `orders.paid` qua queue `billing.orders`.
- `analytics-service` nhận mọi sự kiện bắt đầu bằng `orders.` qua queue `analytics.orders`.

```mermaid
flowchart LR
    P["order-service<br/>Producer"] -->|"basicPublish<br/>routingKey=orders.created"| X{{"orders.events<br/>topic exchange"}}
    X -->|"orders.created<br/>orders.paid"| B["billing.orders<br/>quorum queue"]
    X -->|"orders.#"| A["analytics.orders<br/>quorum queue"]
    B --> BC["billing-service<br/>Consumer"]
    A --> AC["analytics-service<br/>Consumer"]
```

| Thành phần | Trách nhiệm | API Java |
| --- | --- | --- |
| **Exchange** | Nhận message do producer publish và quyết định route dựa trên loại exchange cùng các binding | `channel.exchangeDeclare(...)` |
| **Queue** | Giữ message để consumer đọc và xác nhận xử lý | `channel.queueDeclare(...)` |
| **Binding** | Tạo quan hệ định tuyến từ exchange đến queue | `channel.queueBind(...)` |
| **Routing key** | Chuỗi producer gửi kèm message; ý nghĩa phụ thuộc loại exchange | Tham số của `channel.basicPublish(...)` |

**Phân biệt cần nhớ:** Exchange không phải là một queue. Việc khai báo exchange thành công không đồng nghĩa message đã có nơi lưu. Nếu không có binding phù hợp, message có thể không đến được queue nào; với cách publish thông thường, message không route được sẽ bị bỏ đi (trừ khi có cấu hình/cơ chế xử lý khác).

## 3. Chuẩn bị dự án và kết nối

Yêu cầu cơ bản:

1. Có RabbitMQ Server đang chạy, ví dụ tại `localhost:5672` (cổng AMQP 0-9-1).
2. Dự án Java đã thêm dependency Maven `com.rabbitmq:amqp-client`, chọn phiên bản Java Client tương thích với môi trường chạy.
3. Tài khoản có quyền **configure** trên exchange/queue cần khai báo, và quyền thích hợp để tạo binding; có quyền **write/read** khi gửi hoặc nhận message.
4. Xác định đúng **virtual host (vhost)**: tài nguyên cùng tên ở hai vhost là hai tài nguyên khác nhau.

Các đối tượng thường dùng:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setPort(5672);
factory.setVirtualHost("/");
factory.setUsername("guest");
factory.setPassword("guest");

try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {
    // Khai báo exchange, queue, binding ở đây.
}
```

`guest/guest` chỉ phù hợp với môi trường thử nghiệm cục bộ; mặc định tài khoản `guest` bị giới hạn kết nối từ loopback. Khi triển khai thực tế, lấy thông tin kết nối từ biến môi trường hoặc hệ thống quản lý bí mật và cấp quyền tối thiểu cho ứng dụng.

**Connection** là kết nối TCP/AMQP với broker, thường tồn tại lâu và có thể phục vụ nhiều channel. **Channel** là kênh logic dùng để thực hiện khai báo, publish và consume. Không nên tạo connection mới cho mỗi message. Đoạn ví dụ trên tự đóng hai tài nguyên khi rời khỏi `try`; các exchange và queue **durable** đã được tạo không biến mất chỉ vì client đóng kết nối.

## 4. Khai báo exchange bằng `exchangeDeclare`

Chữ ký phổ biến:

```java
channel.exchangeDeclare(String exchange,
                        BuiltinExchangeType type,
                        boolean durable);

channel.exchangeDeclare(String exchange,
                        BuiltinExchangeType type,
                        boolean durable,
                        boolean autoDelete,
                        Map<String, Object> arguments);
```

Ví dụ khai báo exchange phục vụ sự kiện đơn hàng:

```java
import com.rabbitmq.client.BuiltinExchangeType;

channel.exchangeDeclare("orders.events", BuiltinExchangeType.TOPIC, true);
```

Trong lệnh trên:

- `orders.events` là tên exchange trong vhost đang kết nối.
- `TOPIC` cho phép route bằng mẫu như `orders.*` hoặc `orders.#`.
- `true` nghĩa là **durable**: định nghĩa exchange được giữ qua lần khởi động lại broker.
- Dùng overload ba tham số thì exchange **không tự xóa** (`autoDelete=false`).

Các loại exchange cần biết:

| Loại | Quy tắc định tuyến | Ví dụ phù hợp |
| --- | --- | --- |
| `DIRECT` | Routing key phải **trùng chính xác** với binding key | `payment.success` chỉ đến queue bind `payment.success` |
| `TOPIC` | So khớp chuỗi các từ phân cách bằng dấu chấm (`.`), dùng `*` và `#` | `orders.*`, `orders.#` |
| `FANOUT` | Gửi đến tất cả queue được bind; bỏ qua routing key | Phát thông báo tới nhiều consumer |
| `HEADERS` | Khớp theo thuộc tính trong header và binding arguments; routing key không quyết định route | Route theo `region`, `format`, `source` |

### Ý nghĩa của `durable` và `autoDelete`

`durable=true` giúp định nghĩa exchange tồn tại sau khi broker khởi động lại. Nó **không tự đảm bảo message an toàn**; để bảo vệ message cần xét thêm queue durable, chế độ lưu message và publisher confirms.

`autoDelete=true` làm exchange có thể bị xóa khi binding cuối cùng bị gỡ, sau khi exchange từng có ít nhất một binding. Với exchange dùng lâu dài giữa nhiều dịch vụ, thường chọn `durable=true` và `autoDelete=false`.

> Khi một exchange cùng tên đã tồn tại, khai báo lại với cùng thuộc tính là thao tác có thể lặp lại. Nếu kiểu hoặc thuộc tính được broker kiểm tra khác nhau, RabbitMQ sẽ từ chối bằng lỗi channel thay vì tự chuyển đổi exchange cũ.

## 5. Khai báo queue bằng `queueDeclare`

API khai báo queue được dùng phổ biến:

```java
channel.queueDeclare(String queue,
                     boolean durable,
                     boolean exclusive,
                     boolean autoDelete,
                     Map<String, Object> arguments);
```

Ý nghĩa từng tham số:

| Tham số | Ý nghĩa | Thường dùng cho queue nghiệp vụ |
| --- | --- | --- |
| `queue` | Tên queue, ví dụ `billing.orders` | Tên rõ ràng, ổn định |
| `durable` | Queue tồn tại sau broker restart | `true` |
| `exclusive` | Chỉ connection khai báo được dùng; queue bị xóa khi connection đó đóng | `false` |
| `autoDelete` | Queue bị xóa khi consumer cuối cùng rời đi, sau khi đã từng có consumer | `false` |
| `arguments` | Thuộc tính mở rộng, ví dụ kiểu queue | Tùy yêu cầu; có thể `null` hoặc map |

### Queue phục vụ công việc lâu dài

```java
channel.queueDeclare("billing.orders", true, false, false, null);
```

Lệnh trên tạo một queue durable, không độc quyền và không tự xóa. Khi `arguments=null`, kiểu queue cụ thể phụ thuộc **default queue type** và thiết lập của vhost/server; đừng mặc định suy luận rằng mọi môi trường đều tạo cùng một kiểu queue.

### Khai báo quorum queue

Nếu hệ thống muốn dùng **quorum queue** cho dữ liệu nghiệp vụ quan trọng, chỉ định kiểu ngay khi tạo:

```java
import java.util.Map;

Map<String, Object> args = Map.of("x-queue-type", "quorum");
channel.queueDeclare("billing.orders", true, false, false, args);
```

Quorum queue phải là durable, không hỗ trợ exclusive, và không nhằm phục vụ queue tạm theo connection. Kiểu `x-queue-type` là thuộc tính chọn **tại lúc khai báo**; không thể chuyển một queue `classic` đã tồn tại thành `quorum` bằng cách gọi lại `queueDeclare` với cùng tên và map mới. Cần kế hoạch migration có chủ đích nếu muốn đổi kiểu queue.

Các `arguments` khác như TTL hoặc dead-letter có thể được cấu hình khi tạo, nhưng RabbitMQ khuyến nghị ưu tiên **policy** cho các thông số cần thay đổi lúc vận hành. Ví dụ `x-message-ttl` đặt trực tiếp trong source code có thể khiến việc thay đổi sau này phải sửa ứng dụng và gây xung đột khi khai báo lại. Riêng `x-queue-type` không thiết lập bằng policy.

### Queue tạm do server đặt tên

Khi ứng dụng chỉ cần nhận thông báo trong lúc đang kết nối, có thể tạo queue tạm:

```java
String temporaryQueue = channel.queueDeclare().getQueue();
System.out.println("Temporary queue: " + temporaryQueue);
```

`queueDeclare()` không tham số tạo queue **non-durable, exclusive, auto-delete** và RabbitMQ tự sinh tên (ví dụ `amq.gen-...`). Đây là lựa chọn hợp lý cho một phiên nhận thông báo riêng, không dùng cho công việc cần lưu qua restart. Không tự đặt tên cố định cho exclusive queue nếu không cần thiết, vì dễ xảy ra tranh chấp khi reconnect.

## 6. Tạo binding bằng `queueBind`

Sau khi đã khai báo exchange và queue, tạo quan hệ định tuyến:

```java
channel.queueBind(String queue,
                  String exchange,
                  String routingKey);
```

**Thứ tự tham số quan trọng:** `queue` đứng trước, `exchange` đứng sau. Ví dụ:

```java
channel.queueBind("billing.orders", "orders.events", "orders.created");
channel.queueBind("billing.orders", "orders.events", "orders.paid");
channel.queueBind("analytics.orders", "orders.events", "orders.#");
```

Với exchange `TOPIC`, mỗi routing key được chia thành các từ bởi dấu chấm:

- `*` khớp **đúng một** từ: `orders.*` khớp `orders.created`, nhưng không khớp `orders.eu.created`.
- `#` khớp **không hoặc nhiều** từ: `orders.#` khớp `orders`, `orders.created`, `orders.eu.created`.
- Mẫu không có wildcard, ví dụ `orders.paid`, khớp đúng routing key đó.

Kết quả định tuyến từ ba binding trên:

| Routing key được publish | `billing.orders` | `analytics.orders` | Giải thích |
| --- | :---: | :---: | --- |
| `orders.created` | Có | Có | Khớp chính xác `orders.created` và mẫu `orders.#` |
| `orders.paid` | Có | Có | Khớp chính xác `orders.paid` và mẫu `orders.#` |
| `orders.cancelled` | Không | Có | Chỉ khớp `orders.#` |
| `inventory.updated` | Không | Không | Không khớp binding nào |

Một message có thể được route tới **nhiều queue**; mỗi queue có tiến độ tiêu thụ và acknowledgement độc lập. Trong một queue có nhiều consumer cạnh tranh, message được phân phối theo mô hình queue consumer, không tự nhân một bản cho từng consumer.

Với `FANOUT`, thường dùng `channel.queueBind(queueName, fanoutExchange, "")`: tham số routing key được truyền nhưng bị bỏ qua. Với `HEADERS`, Java Client có overload nhận `Map<String, Object> arguments` để biểu đạt điều kiện khớp header, chẳng hạn `x-match=all` hoặc `x-match=any`.

> Binding có tác dụng với các message **được publish sau khi** binding tồn tại. Nếu trước đó exchange đã nhận message nhưng không route vào queue nào, tạo binding muộn không kéo lại các message đã bỏ lỡ.

### Default exchange: trường hợp đặc biệt không cần tự bind

RabbitMQ luôn có **default exchange** với tên là chuỗi rỗng (`""`) và kiểu `direct`. Khi tạo queue, broker tự bind queue đó với default exchange bằng routing key chính là **tên queue**:

```java
channel.queueDeclare("demo.tasks", true, false, false, null);

// Publish qua default exchange, routing key bằng tên queue.
channel.basicPublish("", "demo.tasks", null,
        "hello".getBytes(java.nio.charset.StandardCharsets.UTF_8));
```

Đây là cách dùng tiện lợi cho một queue công việc đơn giản. Không gọi `exchangeDeclare("", ...)` để tạo default exchange và không cần `queueBind` thủ công với nó. Khi cần nhiều quy tắc định tuyến giữa các dịch vụ, hãy khai báo một exchange có tên riêng như `orders.events`.

## 7. Ví dụ hoàn chỉnh: triển khai topology cho đơn hàng

Tệp `OrderTopologyBootstrap.java` sau có thể chạy trong dự án Java đã thêm RabbitMQ Java Client. Chương trình tạo **một topic exchange**, **hai quorum queue** và **ba binding**.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.Map;

public class OrderTopologyBootstrap {
    private static final String EXCHANGE = "orders.events";
    private static final String BILLING_QUEUE = "billing.orders";
    private static final String ANALYTICS_QUEUE = "analytics.orders";

    public static void main(String[] args) throws Exception {
        String uri = System.getenv().getOrDefault(
                "RABBITMQ_URI",
                "amqp://guest:guest@localhost:5672/%2F"); // vhost "/"

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // 1) Producer sẽ gửi sự kiện vào topic exchange này.
            channel.exchangeDeclare(EXCHANGE, BuiltinExchangeType.TOPIC, true);

            // 2) Tạo hai queue bền vững, có kiểu quorum ngay từ đầu.
            Map<String, Object> queueArgs = Map.of("x-queue-type", "quorum");
            channel.queueDeclare(BILLING_QUEUE, true, false, false, queueArgs);
            channel.queueDeclare(ANALYTICS_QUEUE, true, false, false, queueArgs);

            // 3) Billing nhận hai loại sự kiện cần lập/cập nhật hóa đơn.
            channel.queueBind(BILLING_QUEUE, EXCHANGE, "orders.created");
            channel.queueBind(BILLING_QUEUE, EXCHANGE, "orders.paid");

            // 4) Analytics nhận toàn bộ các sự kiện trong miền orders.
            channel.queueBind(ANALYTICS_QUEUE, EXCHANGE, "orders.#");

            System.out.println("Created/verified exchange: " + EXCHANGE);
            System.out.println("Created/verified queues: "
                    + BILLING_QUEUE + ", " + ANALYTICS_QUEUE);
            System.out.println("Created/verified 3 bindings");
        }
    }
}
```

**Cách chạy:** Khởi động RabbitMQ, cài dependency `com.rabbitmq:amqp-client`, biên dịch/làm chạy class bằng công cụ build của dự án. Biến `RABBITMQ_URI` cho phép chỉ định host, thông tin xác thực và vhost thực tế, ví dụ `amqps://user:password@rabbitmq.example:5671/my-vhost` khi đã cấu hình TLS phù hợp. URI mặc định trong ví dụ là cục bộ và dùng vhost `/`, được encode thành `%2F`.

Sau khi chương trình kết thúc, đóng connection **không xóa** hai queue quorum hay exchange durable. Chạy lại cùng mã và cùng vhost có thể xác minh lại cấu trúc nếu các thuộc tính khớp với tài nguyên đang có.

**Lưu ý khi sử dụng môi trường sẵn có:** Nếu `billing.orders` hoặc `analytics.orders` đã được tạo kiểu `classic`, đoạn bootstrap sẽ không âm thầm chuyển chúng thành `quorum`; RabbitMQ có thể trả `PRECONDITION_FAILED`. Khi thực hành, hãy dùng vhost riêng hoặc tên tài nguyên riêng đã được chuẩn bị, tránh tác động nhầm queue đang phục vụ nghiệp vụ.

## 8. Thử publish và kiểm tra đường đi của message

Sau khi bootstrap hoàn tất, producer có thể gửi một sự kiện với routing key `orders.created`:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

byte[] payload = "{\"orderId\":\"O-1001\",\"event\":\"created\"}"
        .getBytes(StandardCharsets.UTF_8);

AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .deliveryMode(2) // persistent
        .build();

// `channel` là kênh đang mở tới đúng vhost đã khai báo topology.
channel.confirmSelect();
channel.basicPublish(
        "orders.events",
        "orders.created",
        properties,
        payload);
channel.waitForConfirmsOrDie(5_000);
```

Với topology của phần 7, **cả `billing.orders` và `analytics.orders` đều nhận một bản message**. Nếu publish bằng routing key `orders.cancelled`, chỉ `analytics.orders` nhận được.

Trong ví dụ, `deliveryMode(2)` đánh dấu message là persistent, `contentType("application/json")` mô tả payload JSON, còn `confirmSelect()`/`waitForConfirmsOrDie(...)` dùng publisher confirms để xác nhận broker đã xử lý publish. Đây là phần kiểm tra tối thiểu; trong hệ thống thực tế cần xử lý cả lỗi kết nối, retry có idempotency và message không route được. **Publisher confirm không tự chứng minh message đã đến queue mong muốn**; cần quan sát routing hoặc dùng `mandatory=true` kèm cơ chế nhận returned message khi không có route.

Để kiểm tra bằng RabbitMQ Management UI:

1. Mở **Exchanges** và tìm `orders.events`; xác nhận `type=topic`, `durable=true`.
2. Mở **Queues and Streams**; xác nhận `billing.orders`, `analytics.orders` có loại **quorum** và durable.
3. Mở exchange `orders.events`, xem mục **Bindings**: `orders.created`, `orders.paid` và `orders.#` trỏ đúng queue.
4. Publish một message kiểm thử; quan sát `Ready` / tổng số message ở từng queue khi chưa có consumer. Nếu consumer đang chạy, message có thể được lấy đi ngay, nên số `Ready` không nhất thiết tăng.

Có thể xem danh sách bằng `rabbitmqctl list_exchanges`, `rabbitmqctl list_queues` và `rabbitmqctl list_bindings` trên máy có quyền quản trị broker. Với nhiều vhost, luôn chọn đúng vhost khi kiểm tra.

## 9. Passive declaration: kiểm tra tồn tại, không tạo mới

Khi một service chỉ được phép **sử dụng topology có sẵn** và không nên tự sửa topology, có thể kiểm tra thụ động:

```java
channel.exchangeDeclarePassive("orders.events");
channel.queueDeclarePassive("billing.orders");
```

`exchangeDeclarePassive` và `queueDeclarePassive` **không tạo** tài nguyên còn thiếu. Nếu tài nguyên không tồn tại, broker trả lỗi `404 NOT_FOUND` và **đóng channel**. Sau lỗi này, cần mở channel mới để thực hiện thao tác tiếp theo; không tiếp tục dùng channel đã bị đóng.

Lệnh passive hữu ích để phát hiện lỗi triển khai sớm, nhưng nó chủ yếu kiểm tra **sự tồn tại**, không thay cho bước xác minh đầy đủ mọi thuộc tính của exchange, queue và binding. Nếu cần kiểm tra quyền, kiểu queue, binding hoặc cấu hình hiệu lực, kết hợp Management API / công cụ quản trị phù hợp.

## 10. Các vấn đề thường gặp khi khai báo lại

### 10.1. `406 PRECONDITION_FAILED`: cùng tên, khác thuộc tính

Ví dụ queue đã tồn tại là quorum/durable nhưng code khác chạy:

```java
// Minh họa trường hợp sai: định nghĩa không khớp queue đã tồn tại.
channel.queueDeclare("billing.orders", false, false, false, null);
```

RabbitMQ so sánh những thuộc tính bắt buộc và nhiều argument có tính cố định của queue. Nếu không tương thích, broker đóng channel với `PRECONDITION_FAILED`. **Không tự động xóa queue** để "sửa" lỗi này: việc xóa có thể làm mất message và gián đoạn consumer. Trước tiên xác định cấu hình đúng, chủ sở hữu topology, tác động dữ liệu và kế hoạch chuyển đổi nếu cần.

### 10.2. `404 NOT_FOUND`: exchange hoặc queue chưa tồn tại

Binding yêu cầu nguồn exchange và queue đích tồn tại. Publish tới exchange không tồn tại cũng tạo lỗi channel. Kiểm tra thứ tự bootstrap (exchange, queue rồi binding), vhost và tên tài nguyên. Nếu lỗi làm channel đóng, tạo **channel mới** sau khi đã khắc phục nguyên nhân.

### 10.3. `403 ACCESS_REFUSED`: thiếu quyền

Khai báo exchange/queue và tạo binding cần các quyền phù hợp trên tài nguyên và vhost. Tài khoản chỉ được phép publish không nhất thiết được phép khai báo mới. Kiểm tra quyền `configure`, `write`, `read` theo từng hoạt động; trong production có thể tách quyền tạo topology ra khỏi quyền gửi/nhận message.

### 10.4. Publish thành công nhưng queue không nhận message

Các nguyên nhân hay gặp: dùng sai exchange; routing key không khớp binding; thao tác ở sai vhost; queue chưa được bind; hoặc consumer nhận message quá nhanh để nhìn thấy trong số liệu `Ready`. Kiểm tra từ tên exchange → binding key → queue → consumer, sau đó dùng message thử có ID riêng để đối chiếu.

Nếu message **không được route**, mặc định broker có thể bỏ message và producer không biết queue nào thiếu. Với ứng dụng không được phép làm mất sự kiện âm thầm, cân nhắc `mandatory=true` và callback nhận returned message hoặc cấu hình **alternate exchange**. Không nhầm lẫn publisher confirm với xác nhận đã được route.

### 10.5. Kết nối được nhưng không thấy topology

Một nguyên nhân phổ biến là dùng sai vhost. Exchange `orders.events` trong vhost `/` độc lập với exchange cùng tên trong vhost `orders-dev`. Hãy kiểm tra `RABBITMQ_URI`, thông tin đăng nhập và bộ lọc vhost trên Management UI trước khi kết luận thao tác khai báo thất bại.

## 11. Những quyết định quan trọng khi thiết kế topology

| Nhu cầu | Cách lựa chọn | Lý do |
| --- | --- | --- |
| Mỗi loại sự kiện có consumer riêng | `TOPIC` + binding theo mẫu | Producer không phải biết tên queue đích |
| Cần phát thông báo cho tất cả nhóm nhận | `FANOUT` + một queue cho mỗi nhóm | Mỗi nhóm có luồng tiêu thụ riêng |
| Cần route theo giá trị chính xác | `DIRECT` | Quy tắc ngắn gọn, dễ kiểm soát |
| Công việc quan trọng cần giữ sau restart | Durable exchange + durable queue, cân nhắc quorum | Giảm nguy cơ mất topology / dữ liệu khi cấu hình đầy đủ |
| Chỉ cần queue trong phiên kết nối | `queueDeclare()` do server đặt tên | Không phải quản lý tên và vòng đời thủ công |
| Cần thay TTL hoặc DLX trong quá trình vận hành | RabbitMQ policy | Giảm xung đột giữa cấu hình động và code triển khai |
| Nhiều microservice cùng khởi động | Quy định một hợp đồng topology nhất quán | Tránh tranh chấp tên và khai báo khác thuộc tính |

### Ai là chủ sở hữu topology?

Có hai cách phổ biến:

**Ứng dụng tự khai báo khi startup.** Phù hợp với topology nhỏ, rõ ràng và các tài nguyên mà ứng dụng sở hữu. Với thuộc tính thống nhất, thao tác khai báo có thể lặp lại sau restart. Đổi lại, mỗi ứng dụng cần quyền khai báo và phải giữ nhất quán tên, loại exchange, kiểu queue, `arguments`.

**Công cụ triển khai/quản trị khai báo trước.** Phù hợp với nhiều đội phát triển, yêu cầu phân quyền chặt chẽ hoặc cần migration topology có kiểm soát. Consumer có thể kiểm tra tồn tại bằng passive declaration và chỉ dùng quyền cần thiết để làm việc với message.

Trong cả hai trường hợp, nên lưu định nghĩa topology trong mã nguồn hoặc cấu hình được quản lý phiên bản; có tài liệu rõ ràng về exchange, queue, binding key, queue type và người phụ trách. Không coi việc `queueDeclare` thành công là bằng chứng hệ thống đã kiểm tra đầy đủ luồng nghiệp vụ.

### Khôi phục topology khi mất kết nối

RabbitMQ Java Client có **automatic connection recovery** và **topology recovery** được bật mặc định ở các phiên bản hiện đại. Với connection tồn tại lâu và còn mở, client có thể khôi phục các exchange, queue, binding từng khai báo qua connection đó sau sự cố mạng.

Tuy nhiên, topology recovery **không thay cho bootstrap hoặc migration**: connection vừa tạo chưa biết các tài nguyên do chương trình khác khai báo; việc khai báo sai thuộc tính gây lỗi channel không phải tình huống mà connection recovery tự sửa được. Nếu đóng connection ngay sau bootstrap như ví dụ phần 7, nó cũng không còn connection sống để thực hiện recovery.

## 12. Thực hành có hướng dẫn

**Bối cảnh:** Đơn hàng mới tạo phải được cả billing và analytics xử lý; đơn hàng bị hủy chỉ cần analytics ghi nhận. Nhóm vận hành muốn cấu trúc bền vững và dễ xác minh.

1. Tạo vhost test riêng (nếu có quyền), cấu hình `RABBITMQ_URI` và chạy `OrderTopologyBootstrap` ở phần 7. Kiểm tra hai queue và ba binding.
2. Chạy lại bootstrap mà không đổi thuộc tính. Ghi nhận các tài nguyên hiện có được xác nhận lại, không xuất hiện queue trùng tên.
3. Gửi `orders.created`, `orders.paid`, `orders.cancelled` lần lượt; kiểm tra nhóm queue nhận theo bảng ở phần 6.
4. Gửi `inventory.updated` đến `orders.events` và giải thích vì sao không queue nào nhận, dù exchange vẫn tồn tại.
5. Tạo một queue tạm với `channel.queueDeclare().getQueue()`, bind vào một fanout exchange thử nghiệm, rồi đóng connection để quan sát vòng đời queue.
6. Trong vhost test, cố ý khai báo lại một queue đã tồn tại với thuộc tính `durable` khác; quan sát lỗi `406 PRECONDITION_FAILED` và việc channel đóng. **Không làm bước này trên queue production.**
7. Thay đổi mã để chỉ chạy `queueDeclarePassive` với queue chưa tồn tại; quan sát lỗi `404 NOT_FOUND`, sau đó tạo channel mới khi cần tiếp tục.

**Tiêu chí đạt:** Bạn có thể chỉ ra trên Management UI nơi exchange, queue và binding được khai báo; dự đoán đúng message nào đến queue nào; và lý giải được lỗi xảy ra khi `queueDeclare` không tương thích với tài nguyên đang tồn tại.

## 13. Câu hỏi tự kiểm tra

1. Đổi routing key khi publish có làm RabbitMQ tự tạo binding mới không? Vì sao?
2. Vì sao một topic exchange có hai binding khác nhau có thể gửi cùng một message vào hai queue?
3. `orders.*` và `orders.#` khác nhau thế nào khi message có key `orders.eu.created`?
4. Đóng connection sau khi khai báo queue `durable=true` có làm queue bị xóa không? Trường hợp nào queue có thể bị xóa khi đóng connection?
5. Vì sao một queue đã là `classic` không thể thành `quorum` bằng cách khai báo lại cùng tên?
6. Khi `queueDeclarePassive` báo queue không tồn tại, có nên tiếp tục dùng channel đó không?
7. Nếu `basicPublish` được publisher confirm, có thể kết luận chắc chắn message đã đến `billing.orders` không? Cần kiểm tra thêm điều gì?
8. Khi quản lý TTL/DLX cho nhiều queue, vì sao policy thường linh hoạt hơn việc hard-code `x-arguments` trong Java?

## Tài liệu tham khảo

- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): tạo connection/channel, khai báo topology, phục hồi kết nối và topology.
- [RabbitMQ Java Client `Channel` Javadoc](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): chữ ký `exchangeDeclare`, `queueDeclare`, `queueBind` và passive declaration.
- [RabbitMQ Tutorials — Publish/Subscribe (Java)](https://www.rabbitmq.com/tutorials/tutorial-three-java): exchange, queue tạm, binding và default exchange.
- [RabbitMQ Docs — Exchanges](https://www.rabbitmq.com/docs/exchanges): các loại exchange, routing, binding, durability và default exchange.
- [RabbitMQ Docs — Queues](https://www.rabbitmq.com/docs/queues): thuộc tính queue, khai báo lại và lỗi `PRECONDITION_FAILED`.
- [RabbitMQ Docs — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): sử dụng `x-queue-type=quorum` và những thuộc tính được hỗ trợ.
- [RabbitMQ Docs — Policies](https://www.rabbitmq.com/docs/policies): quản lý những cấu hình queue/exchange có thể thay đổi động.

**Ghi nhớ:** Exchange xác định *cách định tuyến*, queue xác định *nơi giữ message*, còn binding xác định *đường nối giữa chúng*. Khai báo đúng topology ngay từ đầu giúp producer và consumer tách biệt trách nhiệm, dễ mở rộng và tránh lỗi khi triển khai lại.
