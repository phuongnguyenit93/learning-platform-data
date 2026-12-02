# Hành trình một thông điệp từ lúc gửi đến khi xử lý xong trong RabbitMQ

## 1. Bức tranh tổng thể

Giả sử hệ thống bán hàng vừa tạo đơn hàng `ORD-42`. Thay vì gọi trực tiếp dịch vụ gửi email và dịch vụ cập nhật tồn kho, dịch vụ đặt hàng phát sự kiện `OrderCreated` qua RabbitMQ. Các dịch vụ quan tâm sẽ nhận sự kiện để xử lý độc lập, không buộc luồng tạo đơn hàng phải đợi mọi công việc phía sau hoàn tất.

RabbitMQ là **message broker**: nhận thông điệp từ **publisher (producer)**, định tuyến qua **exchange** đến một hoặc nhiều **queue**, rồi phân phối cho **consumer**. Đường đi cơ bản của một thông điệp là:

```mermaid
flowchart LR
    P["Publisher<br/>Order Service"] -->|"basic.publish<br/>exchange + routing key"| X{"Exchange"}
    X -->|"binding khớp"| Q[("Queue")]
    Q -->|"basic.deliver"| C["Consumer<br/>Email Worker"]
    C -->|"Xử lý nghiệp vụ thành công"| D["Ghi kết quả / commit"]
    D -.->|"basic.ack"| Q
    B["Broker"] -.->|"Publisher confirm"| P
```

**Hai mốc thành công khác nhau** cần phân biệt ngay từ đầu:

- **Publisher confirm** cho publisher biết broker đã nhận trách nhiệm với thông điệp theo cơ chế confirm. Nó **không** có nghĩa consumer đã xử lý xong.
- **Consumer acknowledgement** (`basic.ack`) cho broker biết consumer đã hoàn tất một lần giao thông điệp, để broker có thể loại thông điệp khỏi queue. Nó **không** thay thế việc commit dữ liệu nghiệp vụ.

Một lần gửi thành công có thể dẫn đến nhiều lần giao lại nếu consumer hoặc kết nối gặp sự cố. Vì vậy, với hệ thống cần độ tin cậy cao, nên thiết kế theo hướng **at-least-once delivery** và **xử lý idempotent** (xử lý lặp vẫn cho kết quả đúng).

## 2. Các thành phần xuất hiện trên đường đi

| Thành phần | Vai trò trong hành trình | Điểm cần nhớ |
|---|---|---|
| Publisher | Tạo payload, đặt metadata và gửi thông điệp đến exchange. | Phải xử lý kết quả publish không chắc chắn, xác nhận broker nhận và định tuyến. |
| Connection / Channel | Kết nối TCP và kênh AMQP để publish, consume, ack. | Delivery tag dùng để ack thuộc **channel nhận**; không dùng tag ở channel khác. |
| Exchange | Quyết định thông điệp đi vào queue nào dựa trên loại exchange, binding và routing key. | Publisher thông thường gửi vào exchange, không gửi trực tiếp vào một queue cụ thể. |
| Binding | Quy tắc nối exchange với queue. | Có binding không đồng nghĩa mọi routing key đều khớp. |
| Queue | Lưu các thông điệp đang chờ được giao hoặc đang chờ xác nhận. | Trạng thái `ready` và `unacked` cho biết hai tình huống khác nhau. |
| Consumer | Đăng ký nhận thông điệp, chạy nghiệp vụ và phản hồi `ack`/`nack`/`reject`. | Chỉ ack khi tác vụ cần bảo đảm đã hoàn tất. |
| Dead-letter exchange / queue | Đích cho thông điệp hết hạn hoặc bị từ chối không đưa lại queue, nếu đã cấu hình. | Có DLX chưa đủ: phải có binding và nơi nhận phù hợp. |

### Exchange định tuyến như thế nào?

| Loại exchange | Quy tắc | Ví dụ |
|---|---|---|
| `direct` | Routing key phải khớp chính xác với binding key. | `orders.created` → queue xử lý đơn mới. |
| `topic` | Khớp theo mẫu: `*` là một từ, `#` là không hoặc nhiều từ, phân tách bằng dấu `.`. | `orders.*` khớp `orders.created`; `orders.#` khớp `orders.eu.created`. |
| `fanout` | Gửi đến mọi queue được bind, bỏ qua routing key. | Phát thông báo thay đổi cấu hình cho nhiều dịch vụ. |
| `headers` | Định tuyến theo các header được định nghĩa trong binding. | Chọn consumer theo thuộc tính thông điệp thay vì routing key. |
| Exchange mặc định (`""`) | Direct exchange đặc biệt có binding ngầm theo **tên queue**. | Gửi `routingKey="orders.created.q"` vào queue đó nếu tồn tại. |

Nếu exchange định tuyến cùng một thông điệp đến hai queue, **mỗi queue có bản sao logic riêng** để xử lý. Nếu hai consumer cùng đọc **một queue**, chúng thường chia nhau các lần giao thông điệp (competing consumers); một thông điệp không được phát đồng thời cho cả hai chỉ vì có hai consumer.

## 3. Đi từng bước với sự kiện `OrderCreated`

Giả sử ta cấu hình như sau:

```text
Exchange:    orders.events       (direct, durable)
Routing key: orders.created
Binding:     orders.events --[orders.created]--> orders.created.q
Queue:       orders.created.q    (durable)
Consumer:    Email Worker
```

Payload JSON minh họa:

```json
{
  "eventId": "evt-1001",
  "type": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:00:00Z",
  "orderId": "ORD-42",
  "customerId": "CUS-8"
}
```

`eventId` là định danh nghiệp vụ ổn định để nhận diện sự kiện khi giao lại; `schemaVersion` giúp consumer thay đổi schema có kiểm soát. `messageId`, `contentType`, `deliveryMode` cũng có thể được đưa vào **AMQP properties**. RabbitMQ không tự bảo đảm khử trùng lặp dựa trên `eventId` hoặc `messageId`: ứng dụng phải thực hiện nếu cần.

### Bước 1 — Publisher tạo và gửi thông điệp

Publisher chuẩn bị dữ liệu và gọi `basic.publish`, chỉ rõ `exchange`, `routingKey`, payload, properties và cờ `mandatory` nếu muốn phát hiện tình huống không định tuyến được. Ví dụ:

```text
basic.publish(
  exchange   = "orders.events",
  routingKey = "orders.created",
  mandatory  = true,
  properties = { contentType: "application/json", deliveryMode: 2,
                 messageId: "evt-1001" },
  body       = JSON bytes
)
```

`deliveryMode: 2` yêu cầu lưu thông điệp dạng **persistent**. Để có khả năng phục hồi sau broker restart, cần kết hợp kiểu thông điệp phù hợp với **queue durable** và xác nhận publisher; chỉ đặt một trong các thuộc tính này chưa tạo thành bảo đảm end-to-end. Với quorum queue, cơ chế sao chép và xác nhận phụ thuộc vào việc ghi nhận trên quorum; điều đó vẫn không đồng nghĩa consumer đã xử lý nghiệp vụ.

Lệnh publish gửi qua channel có thể hoàn tất ở phía ứng dụng trước khi broker xử lý xong. Vì vậy, việc ghi log `sent` ngay sau lệnh gọi publish **chưa phải** bằng chứng broker đã nhận thành công.

### Bước 2 — Broker tìm exchange và áp dụng binding

Broker tìm `orders.events`, nhận `orders.created`, kiểm tra binding và đưa thông điệp đến `orders.created.q`.

Nếu publisher dùng một exchange không tồn tại, broker đóng channel với lỗi giao thức; không có chuyện tự động tạo exchange chỉ bằng thao tác publish. Nếu exchange tồn tại nhưng không có queue nào khớp:

- Với `mandatory=true`, broker gửi `basic.return` về publisher khi thông điệp không được định tuyến đến queue nào (sau khi xét cả đường định tuyến thay thế nếu được cấu hình).
- Với `mandatory=false`, thông điệp không định tuyến được có thể bị bỏ đi theo cơ chế exchange, dù publisher vẫn nhận publisher confirm `ack`.
- **Alternate exchange** có thể được cấu hình để thử chuyển những thông điệp không định tuyến được sang một exchange khác.

Đặc biệt, **publisher confirm `ack` không chứng minh thông điệp đã đến đúng queue nghiệp vụ**. Với ứng dụng cần phát hiện sai routing key, cần xử lý cả publisher confirm và `basic.return` (`mandatory=true`).

### Bước 3 — Queue nhận và giữ thông điệp

Khi thông điệp đã được định tuyến vào queue, broker giữ nó cho đến khi được giao cho consumer và xác nhận, bị hết hạn, bị loại bởi chính sách queue, hoặc đi vào một nhánh xử lý khác. Trong bảng điều khiển RabbitMQ, hai bộ đếm rất hữu ích là:

| Trạng thái | Ý nghĩa khi quan sát |
|---|---|
| `messages_ready` | Thông điệp đang ở queue, sẵn sàng giao cho consumer. Tăng khi chưa có consumer hoặc consumer xử lý không kịp. |
| `messages_unacknowledged` | Thông điệp đã giao cho consumer ở chế độ manual ack nhưng broker chưa nhận xác nhận. Tăng khi xử lý lâu, prefetch lớn hoặc consumer mắc kẹt. |

Một thông điệp được giao mà chưa ack không còn nằm trong nhóm `ready` nhưng **vẫn chưa được broker coi là xử lý xong**. Nếu channel/connection của consumer đóng trước khi ack, RabbitMQ thường đưa các lần giao còn `unacked` trở lại để giao tiếp.

### Bước 4 — Broker xác nhận cho publisher

Khi publisher bật **publisher confirms**, broker trả `basic.ack` hoặc `basic.nack` trên **channel publish** theo số thứ tự publish. Broker có thể xác nhận nhiều publish cùng lúc bằng cờ `multiple`.

Trong một luồng đơn giản, publisher đợi confirm rồi cập nhật trạng thái gửi. Trong hệ thống throughput cao, nên xử lý confirm bất đồng bộ và ánh xạ đúng publish sequence number ↔ sự kiện đang chờ xác nhận. Khi publish được định tuyến tới nhiều queue, confirm phản ánh việc broker đã nhận trách nhiệm theo các queue liên quan, tùy loại queue và cơ chế bền vững được sử dụng.

Nếu mất kết nối hoặc hết thời gian chờ khi chưa thấy confirm, kết quả có thể **không xác định**: broker có thể đã nhận thông điệp nhưng confirm bị mất. Gửi lại giúp tránh bỏ sót, song có thể tạo **bản trùng**. Hãy dùng cùng `eventId` và thiết kế consumer idempotent.

### Bước 5 — Consumer đăng ký nhận và broker phân phối

Consumer dùng `basic.consume` để đăng ký đọc queue. Trong môi trường xử lý nghiệp vụ, thường cấu hình:

- `autoAck=false`: consumer tự xác nhận sau khi xử lý.
- `basic.qos(prefetchCount=N)`: giới hạn số delivery chưa ack mà broker được phép đẩy tới consumer (cách RabbitMQ áp dụng prefetch theo consumer phụ thuộc cấu hình `global`).
- Số consumer/concurrency vừa phải: giúp chia tải, nhưng phải phù hợp tốc độ database hoặc API downstream.

Ví dụ với `prefetch=10`, một consumer thường không bị giao vượt quá 10 thông điệp chưa ack cùng lúc; broker có thể giao thêm khi các thông điệp trước được ack. Prefetch không giới hạn tổng số thông điệp đang nằm trong queue, cũng không tự biến consumer thành chương trình xử lý song song.

### Bước 6 — Consumer thực hiện nghiệp vụ

Consumer nhận `basic.deliver`, giải mã JSON, kiểm tra schema, lấy `eventId` và thực hiện tác vụ: chẳng hạn tạo bản ghi `email_delivery` hoặc gửi thông báo. Với thao tác làm thay đổi dữ liệu, mô hình an toàn thường là:

1. Bắt đầu transaction ở cơ sở dữ liệu ứng dụng.
2. Ghi nhận `eventId` với **unique constraint** (inbox/idempotency key), kiểm tra sự kiện đã xử lý chưa.
3. Thực hiện thay đổi nghiệp vụ cần thiết; commit transaction.
4. **Sau commit** mới gửi `basic.ack` đến RabbitMQ.

Nếu `eventId` đã được xử lý, consumer có thể bỏ qua hiệu ứng nghiệp vụ và ack lần giao lại. Với tác động ra hệ thống ngoài (ví dụ gửi email), cần thiết kế cơ chế idempotency tương ứng ở nơi thực thi hoặc ghi trạng thái công việc một cách bền vững; chỉ dùng database transaction cục bộ không tự làm cho API bên ngoài trở nên idempotent.

### Bước 7 — Consumer phản hồi ack, nack hoặc reject

| Tín hiệu | Ý nghĩa | Hệ quả thường gặp |
|---|---|---|
| `basic.ack(deliveryTag, false)` | Đã xử lý xong một delivery. | Broker xóa trách nhiệm theo dõi delivery đó khỏi queue. |
| `basic.nack(deliveryTag, false, true)` | Chưa xử lý xong; yêu cầu đưa lại queue. | Có thể được giao lại ngay, tạo vòng lặp nếu lỗi còn tồn tại. |
| `basic.nack(deliveryTag, false, false)` | Không thể xử lý lần giao này; không requeue. | Dead-letter nếu có DLX phù hợp; nếu không, thông điệp có thể bị loại. |
| `basic.reject(deliveryTag, false)` | Từ chối một delivery, không requeue. | Tương tự nhánh reject không requeue; `basic.reject` không hỗ trợ `multiple`. |

`deliveryTag` là định danh của **lần giao trên channel**, không phải `eventId` hay `messageId`. Với `multiple=true`, `basic.ack`/`basic.nack` có thể ảnh hưởng cả các delivery trước đó chưa xác nhận trên cùng channel; chỉ dùng khi ứng dụng kiểm soát rõ các delivery này.

**Điểm kết thúc hành trình thành công:** nghiệp vụ đã commit, consumer gửi `basic.ack`, broker nhận ack và thông điệp không còn chờ xử lý trên queue đó. Nếu publisher định tuyến sự kiện vào nhiều queue, mỗi queue có tiến độ xử lý và acknowledgement riêng.

## 4. Sơ đồ thời gian: hai đường xác nhận độc lập

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant B as RabbitMQ Broker
    participant Q as orders.created.q
    participant C as Consumer
    participant DB as Business DB
    P->>B: basic.publish(exchange, routingKey, payload)
    B->>Q: Áp dụng binding, đưa vào queue
    B-->>P: Publisher confirm (basic.ack)
    Q-->>C: basic.deliver (autoAck=false)
    C->>DB: Ghi kết quả / kiểm tra eventId
    DB-->>C: Transaction commit
    C-->>B: Consumer basic.ack(deliveryTag)
    B->>Q: Hoàn tất lần giao và loại khỏi queue
```

Thứ tự `confirm` và giao tới consumer **có thể xen kẽ** trong thực tế; sequence diagram chỉ minh họa hai kênh trách nhiệm. Consumer có thể nhận và xử lý rất nhanh trước khi publisher quan sát được confirm. Confirm không đợi business transaction, còn consumer ack không phản hồi ngược về publisher trừ khi ứng dụng tự xây cơ chế kết quả riêng.

## 5. Ví dụ Java RabbitMQ Client: gửi và nhận một sự kiện

Ví dụ minh họa dùng Java và thư viện `com.rabbitmq:amqp-client` (RabbitMQ Java Client). Giả sử một RabbitMQ chạy trên `localhost:5672`, người dùng có quyền khai báo exchange/queue/binding và publish/consume. Hai chương trình chạy riêng biệt. Trong hệ thống thực, topology nên được quản lý nhất quán bằng cấu hình triển khai hoặc cơ chế quản trị hạ tầng.

### 5.1. Publisher: định tuyến, kiểm tra return và đợi confirm

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public class PublishOrder {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare("orders.events", BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare("orders.dlx", BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare("orders.created.dlq", true, false, false, null);
            channel.queueBind("orders.created.dlq", "orders.dlx", "orders.created.dead");

            Map<String, Object> queueArgs = Map.of(
                "x-dead-letter-exchange", "orders.dlx",
                "x-dead-letter-routing-key", "orders.created.dead"
            );
            channel.queueDeclare("orders.created.q", true, false, false, queueArgs);
            channel.queueBind("orders.created.q", "orders.events", "orders.created");

            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println("Unroutable: " + message.getReplyText());
            });

            String payload = """
                {"eventId":"evt-1001","type":"OrderCreated",
                 "schemaVersion":1,"orderId":"ORD-42"}
                """;
            AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
                .messageId("evt-1001")
                .contentType("application/json")
                .deliveryMode(2) // persistent
                .build();

            channel.basicPublish(
                "orders.events", "orders.created", true,
                properties, payload.getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5000);
            if (returned.get()) {
                throw new IllegalStateException("Thông điệp không có queue nhận");
            }
            System.out.println("Broker đã xác nhận publish evt-1001");
        }
    }
}
```

Trong ví dụ này, cờ `mandatory=true` và callback `addReturnListener` xử lý thông điệp không định tuyến được; `waitForConfirmsOrDie` chỉ đợi broker xác nhận. Code dùng API callback của RabbitMQ Java Client 5.x và Java hỗ trợ text block; cần quản lý version tương ứng trong dự án. Đoạn này publish tuần tự một thông điệp để dễ thấy từng bước, chưa phải mẫu tối ưu throughput.

Queue `orders.created.q` có dead-letter exchange trỏ sang `orders.dlx`; khi bị `nack(requeue=false)`, thông điệp có thể đi vào `orders.created.dlq`. Trong môi trường production, RabbitMQ **policy** thường linh hoạt hơn việc cố định `x-dead-letter-*` ngay khi khai báo queue. Nếu queue đã tồn tại với các arguments khác, việc `queueDeclare` lại không tương đương sẽ bị RabbitMQ từ chối; phải dùng cùng định nghĩa topology.

### 5.2. Consumer: manual ack sau xử lý

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class ConsumeOrder {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        Connection connection = factory.newConnection();
        Channel channel = connection.createChannel();

        try {
            channel.basicQos(10); // tối đa 10 delivery chưa ack/consumer
            channel.basicConsume("orders.created.q", false, (consumerTag, delivery) -> {
                long deliveryTag = delivery.getEnvelope().getDeliveryTag();
                try {
                    String json = new String(delivery.getBody(), StandardCharsets.UTF_8);
                    // DEMO: thay bằng kiểm tra eventId, transaction và xử lý idempotent.
                    System.out.println("Đã nhận: " + json);
                    channel.basicAck(deliveryTag, false);
                } catch (Exception error) {
                    System.err.println("Không xử lý được: " + error.getMessage());
                    channel.basicNack(deliveryTag, false, false); // vào DLQ đã cấu hình
                }
            }, consumerTag -> { });

            new CountDownLatch(1).await(); // giữ chương trình demo đang consume
        } finally {
            channel.close();
            connection.close();
        }
    }
}
```

Ví dụ consumer chỉ in thông điệp để minh họa **vị trí gọi ack**. In ra console không phải một business transaction bền vững. Khi thay bằng xử lý thực, chỉ `basicAck` sau khi transaction hoặc công việc yêu cầu bảo đảm đã hoàn tất; thao tác lỗi phải được phân loại thành lỗi tạm thời, lỗi dữ liệu, hoặc lỗi không thể phục hồi. `basicNack(..., requeue=false)` trong ví dụ sẽ sử dụng DLX đã khai báo ở phía topology, không phù hợp với mọi lỗi tạm thời. Tránh chia sẻ cùng một `Channel` tùy tiện cho các luồng xử lý song song; việc ack phải gắn với channel và delivery tag tương ứng.

Trong Spring AMQP, cùng ý tưởng thể hiện qua `RabbitTemplate.convertAndSend(...)`, publisher confirm/return callbacks, `@RabbitListener` và `AcknowledgeMode.MANUAL` khi cần tự ack. Tư duy về exchange → queue → consumer và hai loại xác nhận vẫn như nhau, dù framework che đi nhiều lời gọi AMQP thấp tầng.

## 6. Hỏng ở đâu thì thông điệp sẽ ra sao?

| Thời điểm xảy ra sự cố | Điều có thể xảy ra | Cách ứng dụng nên xử lý |
|---|---|---|
| Trước khi publisher gửi | Thông điệp chưa hề đến broker. | Lưu sự kiện cần phát một cách bền vững nếu nghiệp vụ yêu cầu, ví dụ transactional outbox. |
| Mất mạng sau `basic.publish`, trước publisher confirm | Không biết broker đã nhận hay chưa. | Kết nối lại, gửi lại với `eventId` cũ, cho phép consumer khử trùng lặp. |
| Routing key không khớp binding | Thông điệp không vào queue mong đợi. | `mandatory=true`, theo dõi `basic.return`, kiểm tra exchange/binding/routing key. |
| Broker restart | Thông điệp không được lưu bền vững có thể mất. | Durable topology, persistent messages, publisher confirms; cân nhắc quorum queue cho yêu cầu HA. |
| Consumer chết khi chưa ack | Delivery đang `unacked` thường được đưa lại queue sau khi mất channel/kết nối. | Chấp nhận redelivery; idempotency dựa trên `eventId`. |
| Consumer commit DB xong, nhưng chết trước ack | Giao lại dù nghiệp vụ đã thực hiện. | Unique event ID / inbox để lần chạy tiếp không tạo hiệu ứng trùng. |
| Consumer ack trước khi commit rồi crash | Broker coi đã xong nhưng nghiệp vụ có thể chưa lưu. | Luôn commit trước ack; không dùng auto-ack cho công việc yêu cầu xử lý tin cậy. |
| Nội dung lỗi không thể xử lý | Nack đưa lại liên tục có thể tạo vòng lặp nóng. | Phân loại lỗi, giới hạn retry và chuyển DLQ để điều tra. |
| Consumer xử lý chậm | `messages_ready` hoặc `messages_unacknowledged` tăng, độ trễ cao. | Theo dõi throughput/latency, điều chỉnh prefetch, concurrency và downstream capacity. |

### Ba cửa sổ mất/trùng thường bị bỏ sót

**(1) Database đã tạo đơn, publisher chưa gửi được sự kiện.** Nếu chỉ gọi publish sau khi commit dữ liệu mà tiến trình chết đúng lúc, đơn hàng đã tồn tại nhưng email service không biết. Mẫu **transactional outbox** ghi đơn và bản ghi sự kiện cần gửi trong *cùng một transaction DB*; một tiến trình riêng gửi outbox đến RabbitMQ, đánh dấu đã gửi sau khi nhận confirm và thử lại khi cần. Outbox vẫn có thể phát trùng, vì confirm thất lạc là một tình huống thực tế.

**(2) Broker đã nhận, publisher chưa nhận được confirm.** Publisher không thể suy ra chắc chắn rằng publish thất bại chỉ vì timeout. Retry là hợp lý khi cần tránh mất sự kiện, nhưng consumer phải xử lý trùng. Publisher confirm bảo vệ đường **publisher → broker**; nó không cung cấp exactly-once cho toàn hệ thống.

**(3) Consumer đã commit nghiệp vụ, ack thất lạc.** RabbitMQ có thể giao lại vì chưa nhận ack. `eventId` được lưu trong inbox với unique constraint giúp consumer nhận diện sự kiện này đã áp dụng thành công, rồi ack mà không thực hiện lại tác động. Nếu nhiệm vụ là gửi thông báo, cần xử lý thêm khả năng gửi thành công nhưng chưa ghi nhận trạng thái gửi.

## 7. Retry, dead letter và giới hạn lần giao

`basic.nack(requeue=true)` chỉ nói rằng consumer muốn broker đưa thông điệp lại queue. Nó **không phải một cơ chế retry có độ trễ hoặc giới hạn số lần**; nếu consumer vẫn lỗi, thông điệp có thể bị lấy ra và thất bại liên tiếp, tiêu tốn CPU và làm nghẽn hệ thống.

Một thiết kế thường dùng:

```mermaid
flowchart LR
    Main[("orders.created.q")] --> Consumer["Consumer"]
    Consumer -->|"Thành công: ack"| Done["Đã xử lý"]
    Consumer -->|"Lỗi tạm thời:<br/>retry có giới hạn"| Retry[("Retry queue<br/>TTL / delay")]
    Retry -->|"Hết thời gian chờ,<br/>DLX về queue chính"| Main
    Consumer -->|"Lỗi dữ liệu / hết số lần:<br/>nack không requeue"| DLX{"Dead-letter exchange"}
    DLX --> DLQ[("Dead-letter queue")]
```

Có thể dùng queue retry với TTL + DLX, cơ chế trì hoãn được triển khai phù hợp hạ tầng, hoặc bộ điều phối retry ở ứng dụng. Cần theo dõi số lần thử và thiết kế chống vòng lặp vô hạn; không nên giả định mọi bản cài RabbitMQ đều có sẵn plugin delayed-message. Với **quorum queue**, `delivery-limit` có thể giới hạn số lần giao lại và dead-letter khi vượt ngưỡng, tùy chính sách/phiên bản/cấu hình. Sự kiện cũng có thể bị dead-letter vì hết TTL hoặc queue vượt giới hạn độ dài, ngoài trường hợp consumer reject/nack không requeue.

**DLQ không tự sửa thông điệp.** Đội vận hành cần quan sát nguyên nhân, tránh lộ dữ liệu nhạy cảm trong payload/log, và có quy trình xem xét, sửa dữ liệu hoặc phát lại an toàn. Phát lại phải giữ định danh ổn định nếu nó vẫn là cùng một sự kiện nghiệp vụ.

## 8. Thứ tự xử lý, tải và khả năng phục hồi

RabbitMQ cung cấp thứ tự vào queue trong nhiều tình huống thông thường, nhưng **thứ tự hoàn tất nghiệp vụ** có thể thay đổi khi có nhiều consumer, prefetch lớn, retry, hoặc redelivery. Ví dụ `evt-2` được consumer B xử lý xong trước `evt-1` đang chờ API chậm ở consumer A. Nếu nghiệp vụ yêu cầu thứ tự nghiêm ngặt theo `orderId`, hãy thiết kế cơ chế tuần tự hóa/partitioning, kiểm tra version của sự kiện hoặc xử lý điều kiện cập nhật tại DB; không suy luận thứ tự commit chỉ từ thứ tự publish.

Một số quyết định vận hành tác động đến hành trình:

- **Prefetch** nhỏ giảm số message đang `unacked` nhưng có thể giảm throughput; prefetch quá lớn làm consumer giữ nhiều công việc và tăng thời gian khôi phục sau khi nó chết.
- **Nhiều consumer** giúp chia tải một queue nhưng cũng tăng cạnh tranh tài nguyên; tăng worker vô hạn không chữa được database hoặc API downstream bị nghẽn.
- **Backpressure và hạn chế phía publisher** cần được chú ý khi queue tích lũy nhanh; có thể giới hạn tốc độ phát, sử dụng giới hạn queue/TTL phù hợp và theo dõi cảnh báo bộ nhớ, đĩa của broker.
- **Classic queue và quorum queue** có đặc tính lưu trữ, sao chép, hiệu năng và phục hồi khác nhau. Quorum queue phù hợp nhiều kịch bản yêu cầu sẵn sàng cao, nhưng phải cân nhắc số node, dung lượng, chính sách replication và tính chất tải.
- **Connection và channel** nên được tái sử dụng đúng cách thay vì mở kết nối TCP cho từng thông điệp; cần xử lý reconnect, phục hồi topology và tình huống kết quả publish không chắc chắn.

Độ tin cậy của thông điệp là chuỗi các quyết định nối tiếp: bền vững ở phía publisher, cấu hình exchange/queue, xác nhận của broker, tính sẵn sàng của consumer, transaction nghiệp vụ và ack. Không có một cờ cấu hình riêng lẻ nào bảo đảm mọi bước đều thành công đúng một lần.

## 9. Quan sát hành trình trong thực tế

Mở RabbitMQ Management UI (nếu được bật) để xem exchange, bindings, queue, consumer và tốc độ publish/deliver/ack/return. Trên máy quản trị có công cụ và quyền phù hợp, có thể kiểm tra nhanh:

```bash
rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
```

| Dấu hiệu | Cách đọc bước đầu |
|---|---|
| `messages_ready` tăng liên tục | Lưu lượng vào vượt khả năng nhận/xử lý hoặc chưa có consumer phù hợp. |
| `messages_unacknowledged` cao kéo dài | Consumer đang giữ nhiều delivery, chạy lâu, mắc lỗi hoặc prefetch/concurrency chưa phù hợp. |
| Tăng `redeliver` | Có thể có consumer restart, connection mất, nack requeue hoặc retry. Kiểm tra log theo `eventId`. |
| Có `basic.return` | Publisher đang gửi message không định tuyến được; kiểm tra exchange, binding và routing key. |
| DLQ tăng | Có thông điệp bị từ chối, hết hạn hoặc vi phạm chính sách; cần xác minh nguyên nhân cụ thể. |
| Publish confirm trễ | Broker/queue/đĩa/mạng có thể chịu tải; quan sát kết hợp các metric và loại queue. |

Tạo log có cấu trúc với `eventId`, `messageId`, `routingKey`, `queue`, `consumer`, thời điểm publish, thời điểm nhận, số lần xử lý và kết quả cuối. Chỉ ghi dữ liệu đủ phục vụ truy vết; tránh log nguyên văn payload có thông tin khách hàng hoặc bí mật. Không dùng tài khoản `guest` mặc định cho kết nối từ xa; sử dụng account theo nguyên tắc quyền tối thiểu, vhost riêng khi hợp lý và TLS cho kết nối cần bảo vệ.

## 10. Những nhầm lẫn quan trọng cần tránh

| Nhận định dễ nhầm | Cách hiểu đúng |
|---|---|
| “Gọi `basic.publish` không lỗi là consumer đã nhận.” | Lệnh publish, publisher confirm, consumer delivery và business commit là những mốc khác nhau. |
| “Publisher confirm `ack` chứng minh routing key đúng.” | Broker vẫn có thể confirm một publish không được route; kết hợp `mandatory` và `basic.return` để phát hiện. |
| “Durable queue nghĩa là tất cả message đều an toàn.” | Cần thiết kế publisher confirm, persistence/loại queue và phục hồi theo yêu cầu; luôn xét sự cố và giới hạn hệ thống. |
| “Consumer nhận được message thì RabbitMQ xóa ngay.” | Với manual ack, broker đợi ack; nếu mất consumer trước ack, có thể giao lại. |
| “Ack trước cho nhanh rồi xử lý sau.” | Khi consumer crash, thông điệp có thể mất trong khi nghiệp vụ chưa hoàn tất. |
| “Gửi lại message là lỗi RabbitMQ.” | Redelivery và duplicate có thể xuất hiện hợp lệ trong chiến lược bảo đảm at-least-once. |
| “Nack requeue sẽ tự đợi vài giây.” | Requeue có thể xảy ra ngay; cần cơ chế retry có delay và giới hạn rõ ràng. |
| “Nhiều consumer đảm bảo xử lý theo đúng thứ tự gửi.” | Concurrency và retry có thể thay đổi thứ tự **hoàn tất**; thứ tự nghiệp vụ phải được thiết kế ở ứng dụng. |

**Hành trình được coi là hoàn tất trên một queue** khi thông điệp đã đến đúng queue, consumer đã xử lý hoặc ghi nhận trạng thái nghiệp vụ một cách an toàn, consumer gửi acknowledgement hợp lệ và broker nhận acknowledgement đó. Muốn đạt hành trình đáng tin cậy trong thực tế, hãy kết hợp publisher confirm, phát hiện unroutable, queue phù hợp, manual ack, idempotency, retry/DLQ và quan sát toàn bộ đường đi.
