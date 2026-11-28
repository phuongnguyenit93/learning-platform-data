# Tránh tạo connection, channel, queue liên tục trong đường xử lý nóng của RabbitMQ

## Mục tiêu bài học

RabbitMQ giúp hệ thống Java/Spring AMQP trao đổi message bất đồng bộ qua **exchange, routing key, binding và queue**. Để vận hành ở lưu lượng cao, một quy tắc hiệu năng quan trọng là **không tạo và phá hủy connection, channel hoặc queue cho từng message**. Những thao tác này tiêu thụ tài nguyên và có chi phí quản trị; nếu xuất hiện trong *hot path* (đường xử lý của mỗi request/message), chúng có thể trở thành nút thắt dù phần xử lý nghiệp vụ rất nhẹ.

Bài thuộc chương **Hiệu năng và dung lượng** của module RabbitMQ. Sau khi học, bạn có thể:

1. Phân biệt vòng đời **TCP/AMQP connection**, **AMQP channel**, **queue/exchange/binding** và **consumer subscription**; đánh giá chi phí tạo từng loại.
2. Nhận diện anti-pattern như `newConnection()`, `createChannel()` và `queueDeclare()` trong vòng lặp publish hoặc HTTP request.
3. Tổ chức **kết nối dài hạn**, channel theo worker hoặc channel cache, không chia sẻ bừa một `Channel` giữa các thread.
4. Cấu hình `CachingConnectionFactory` và `RabbitTemplate` trong Spring AMQP; hiểu ý nghĩa thật của `channelCacheSize` và `channelCheckoutTimeout`.
5. Khai báo topology có kiểm soát lúc khởi động/deploy, xử lý queue tạm và RPC reply bằng phương án phù hợp, đặc biệt `amq.rabbitmq.reply-to`.
6. Đo connection/channel/queue churn, xác định nguyên nhân, ước lượng tác động tài nguyên và kiểm chứng bằng load test.

> Ví dụ tập trung vào AMQP 0-9-1, RabbitMQ Java Client và Spring AMQP. Các cấu hình/cú pháp cần được đối chiếu với version thư viện và broker thực tế. Mọi số đo trong bảng tính là **giả định minh họa**, không phải benchmark cam kết.

## 1. Hiểu đúng ba lớp tài nguyên

```text
Một ứng dụng Java / Spring Boot
        |
        | 1 hoặc một vài TCP/AMQP connections dài hạn
        v
 RabbitMQ connection
        |
        +---- Channel publisher worker A ---- basic.publish + confirms
        |
        +---- Channel publisher worker B ---- basic.publish + confirms
        |
        +---- Channel consumer ----------- basic.consume + basic.ack
        |
        +---- Channel quản trị topology -- exchange/queue/binding declare
                                               (lúc startup / recovery)

RabbitMQ vhost "orders-prod"
        |
        +---- Exchange "orders.events" (durable)
        |          |
        |       binding "orders.created"
        |          v
        +---- Queue "orders.created.q" (durable, quorum)
                   |
                   +---- consumer deliveries → xử lý DB → ack
```

| Thành phần | Bản chất | Khi nên tạo | Vòng đời thông thường |
| --- | --- | --- | --- |
| **Connection** | Kết nối TCP (thường TLS), xác thực AMQP, heartbeat, socket và tài nguyên client/broker | Khi khởi động service, khi cần thêm kết nối có chủ đích, hoặc sau failover | **Tương đối dài**, có thể tái sử dụng cho nhiều channels |
| **Channel** | Logical session AMQP multiplex trên một connection, có ID và trạng thái riêng | Khi worker/thread cần một luồng AMQP riêng hoặc qua channel cache | **Tương đối dài** hoặc được cache/pool; không tạo mới cho mọi message |
| **Exchange** | Tài nguyên routing, có metadata trong vhost | Khi deploy/startup hoặc thay đổi topology | Thường tồn tại lâu, với tên và cấu hình cố định |
| **Queue** | Tài nguyên có metadata, tiến trình/state, khả năng giữ message và tùy loại có disk/replica | Khi deploy/startup; riêng queue tạm khi thực sự cần scope riêng | **Tương đối dài** với business queue; queue tạm được quản lý theo session/use case |
| **Binding** | Quan hệ định tuyến từ exchange tới queue/exchange | Khi topology được áp dụng, hoặc khi subscription thực sự thay đổi | Giữ ổn định, tránh bind/unbind theo từng message |
| **Consumer** | Đăng ký `basic.consume`, nhận deliveries qua channel | Khi listener container khởi động hoặc phục hồi | Chạy dài hạn; được framework quản lý lifecycle |

**Connection không phải channel, channel không phải queue.** Nhiều channel có thể dùng chung một connection; một queue có thể được nhiều connection/channel khác nhau publish/consume mà **không cần được khai báo lại**.

### 1.1. "Hot path" là chỗ nào?

Hot path là đoạn code được chạy cho **mỗi message**, **mỗi HTTP request** hoặc **mỗi sự kiện trong một batch**. Ví dụ:

```text
HTTP POST /orders
  ├─ Validate order
  ├─ Save DB transaction / outbox
  ├─ RabbitTemplate.convertAndSend(...)  ← HOT PATH
  └─ Return response

Khởi động Spring Boot / deploy:
  ├─ Create connection factory
  ├─ Declare exchange + queue + binding ← CONTROL PATH
  ├─ Initialize listener container
  └─ Start processing
```

Với tốc độ 2.000 request/giây, một thao tác trong hot path được thực hiện **120.000 lần/phút**. Nếu mỗi request tạo một queue, toàn bộ broker có thể chịu 120.000 lần tạo queue/phút ngay cả khi ứng dụng chỉ cần **một queue lâu dài**.

## 2. Vì sao tạo connection cho từng message tốn kém?

Connection được thiết lập qua TCP, có thể thêm TLS handshake, AMQP protocol handshake, xác thực user/vhost, heartbeat negotiation và đăng ký các tài nguyên liên quan ở broker/client. Trong suốt vòng đời nó còn cần socket/file descriptor, bộ nhớ, Erlang processes và thread/I/O handling tùy Java client.

### 2.1. Anti-pattern: kết nối một lần cho một message

**Không làm trong publisher throughput cao:**

```java
// MINH HỌA ANTI-PATTERN: chạy lại cho MỖI message.
// ConnectionFactory được giả định đã cấu hình host/credentials.
void publishBad(ConnectionFactory factory, byte[] body) throws Exception {
    try (Connection conn = factory.newConnection();
         Channel channel = conn.createChannel()) {
        channel.basicPublish(
            "orders.events", "orders.created", null, body);
    } // TCP/AMQP connection + channel bị đóng ở mỗi message
}
```

Đoạn code có `try-with-resources` nên **không rò rỉ tài nguyên**, nhưng vẫn kém hiệu quả nghiêm trọng: cứ publish một message lại bắt tay mạng/xác thực/tạo channel rồi đóng. Việc đóng sau `basicPublish` cũng **không phải bảo đảm message đã được broker lưu**; ứng dụng còn cần publisher confirms nếu quan trọng dữ liệu.

Hệ quả có thể thấy:

- **Connection churn** cao: nhiều connections mới rồi đóng liên tục dù số active connections trung bình thấp.
- Nhiều TCP/TLS handshakes, tăng CPU, network round trips, ephemeral port/TIME_WAIT và file descriptor pressure.
- Broker phải tạo/giải phóng connection process và báo metrics/management events liên tục.
- Khi xảy ra network hiccup, hàng loạt request cùng retry kết nối mới, tạo **reconnect storm**.
- Publisher khó quản lý confirms/pending messages nhất quán vì mỗi lần gửi lại là một connection mới.

**Mô hình đúng hơn:** khởi tạo `ConnectionFactory` và connection **một lần ở lifecycle ứng dụng**; sử dụng channel riêng cho mỗi worker hoặc mượn từ cache khi cần.

### 2.2. Connection sống lâu, không có nghĩa "một connection bất kể hoàn cảnh"

Một connection dài hạn giúp giảm churn nhưng có thể cần **một số connection riêng**:

- Tách publisher và consumer nếu publisher bị **connection.blocked** do memory/disk alarm; consumer-only connection có thể tiếp tục nhận và ack để giảm backlog.
- Phân tách workload có QoS/latency/độ tin cậy khác nhau hoặc để phân tán connection lên nhiều node cluster.
- Tránh một connection trở thành bottleneck I/O cho quá nhiều channels/publishers; đo năng lực thực tế trước khi tăng.
- Dùng connection riêng cho tác vụ quản trị/batch tạm thời hoặc multi-vhost/multi-credential.

Nhưng "mỗi thread một connection" **không** phải mặc định tối ưu. Bắt đầu với một hoặc vài connection dài hạn theo vai trò, rồi đo broker/client trước khi mở rộng.

### 2.3. Kết nối dài hạn phải có recovery

Network interruption, node restart, TLS cert rotation hoặc load balancer failover khiến connection chết. RabbitMQ Java Client phiên bản hiện đại có **automatic connection/topology recovery** theo cấu hình; Spring AMQP thường **quản lý recovery bằng framework**.

- Java Client tự phục hồi connection/channels/consumer registration khi đủ điều kiện, nhưng **không lưu những message publish trong lúc mất kết nối để tự phát lại**.
- Nếu lần kết nối **đầu tiên** thất bại, Java Client automatic recovery không tự thay thế bootstrap retry của ứng dụng.
- Spring AMQP dùng cơ chế recovery riêng; không ghép vòng reconnect tự viết với listener container nếu có nguy cơ đăng ký consumer trùng.
- Publisher cần **confirms + durable outbox/idempotent retry** để xử lý trường hợp đã gửi mà chưa biết broker xác nhận hay chưa.

Không tạo connection mới ở mọi handler chỉ để "né" trách nhiệm recovery: đó là chuyển một lỗi hiếm thành overhead xảy ra trên **mọi** message.

## 3. Channel: nhẹ hơn connection nhưng không miễn phí

Channel được multiplex qua connection; mở channel vẫn là một thao tác giao thức với broker và cần trạng thái riêng. Tài liệu RabbitMQ Java Client nêu rõ **mở channel mới cho mỗi message là anti-pattern**: thường tốn network round trip, làm giảm throughput và tăng churn.

### 3.1. Anti-pattern: mở và đóng channel mỗi lần publish

```java
// Connection có thể dùng chung; cách này vẫn tốn tạo channel mỗi message.
void publishWithChannelChurn(
        Connection connection, byte[] body) throws Exception {
    try (Channel channel = connection.createChannel()) {
        channel.basicPublish(
            "orders.events", "orders.created", null, body);
    }
}
```

Dù rẻ hơn tạo cả connection, thao tác này vẫn có chi phí. Với hàng nghìn message/giây, nó có thể tạo **hàng nghìn channel opens/closes/giây**, ảnh hưởng broker quản lý metadata, memory và CPU không cần thiết.

### 3.2. Không chia sẻ một `Channel` cho nhiều publisher threads

Ví dụ sai theo chiều ngược lại:

```java
// ANTI-PATTERN: sharedChannel được nhiều thread publish ĐỒNG THỜI.
executor.submit(() -> {
    sharedChannel.basicPublish(
        "orders.events", "orders.created", null, payload1);
    return null; // Callable, nhưng vẫn có race trên sharedChannel
});
executor.submit(() -> {
    sharedChannel.basicPublish(
        "orders.events", "orders.created", null, payload2);
    return null;
});
```

Một `Channel` trong Java Client **không phải một publisher đa luồng mặc định an toàn**. Concurrent `basicPublish` trên cùng channel có thể khiến frames bị xen lẫn trên wire, đóng connection do protocol error; publisher confirms cũng dễ gắn nhầm sequence number. Manual ack dùng delivery tag của channel khác hoặc double-ack có thể gây `PRECONDITION_FAILED`.

**Quy tắc an toàn:**

1. Một worker/thread publish dùng một channel của riêng mình trong giai đoạn hoạt động.
2. Hoặc lấy channel từ **pool/cache**, chỉ một thread sở hữu channel tại một thời điểm, rồi trả lại cache.
3. Consumer callback ack trên đúng channel/tag của delivery đó. Khi xử lý bất đồng bộ trên thread khác, phải thiết kế đặc biệt cho channel ownership, tránh `multiple=true` nếu có nguy cơ double-ack hoặc ack out-of-order.
4. Không tăng số channel chỉ vì có hàng chục nghìn message. **Số channel thường liên quan tới concurrency**, không phải số message đang tồn.

### 3.3. Java Client: một connection, channel theo worker

Ví dụ dưới đây mô tả publisher worker **một luồng**, khởi tạo connection/channel một lần cho một đợt batch thay vì trong vòng lặp từng message. Để đơn giản, ví dụ dùng batch publisher confirms; production throughput cao có thể dùng **asynchronous publisher confirms** và tracking publish sequence number.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class BatchPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rmq.internal");
        factory.setVirtualHost("orders-prod");
        factory.setUsername("orders_app");
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setAutomaticRecoveryEnabled(true);

        // Tạo connection/channel MỘT LẦN cho vòng đời worker.
        try (Connection connection =
                     factory.newConnection("orders-publisher-worker");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();

            for (int i = 0; i < 1_000; i++) {
                String json = "{\"eventId\":\"evt-" + i + "\"}";
                channel.basicPublish(
                    "orders.events",
                    "orders.created",
                    MessageProperties.PERSISTENT_BASIC,
                    json.getBytes(StandardCharsets.UTF_8)
                );

                // Xác nhận theo batch thay vì chờ 1 RTT/message.
                if ((i + 1) % 100 == 0) {
                    channel.waitForConfirmsOrDie(10_000);
                }
            }
        }
    }
}
```

**Điều kiện của ví dụ:** exchange/queue/binding đã tồn tại và worker chỉ sử dụng channel ở **một thread**. Đây là demo batch, không phải publisher production hoàn chỉnh. Khi `waitForConfirmsOrDie` timeout, nack hoặc connection mất, **kết quả publish có thể chưa xác định**; không đơn giản xóa pending events hoặc resend không idempotent. Với throughput lớn và low latency, dùng asynchronous confirms, giới hạn in-flight, outbox và retry có backoff.

Trong môi trường production, dùng TLS với CA/hostname verification, credentials ở secret manager và danh sách node hoặc endpoint failover phù hợp.

### 3.4. Vì sao không `waitForConfirmsOrDie` sau **mỗi message**?

Một publisher thực hiện:

```text
publish(M1) -> đợi confirm
publish(M2) -> đợi confirm
publish(M3) -> đợi confirm
...
```

sẽ chịu độ trễ round trip/flush/commit của từng message. Đây là nút cổ chai riêng dù đã tái sử dụng channel. Có thể **publish theo batch** hoặc **asynchronous confirm**, nhưng phải xử lý message pending và thứ tự/định danh của từng confirm đúng cách.

*Publisher confirms* và *consumer ack* là hai giai đoạn khác nhau: confirm không chứng minh handler của consumer đã commit nghiệp vụ.

## 4. Queue và binding không phải đối tượng tạo theo từng event

Khi khai báo queue, RabbitMQ tạo metadata và các tài nguyên nội bộ; với quorum queue còn có replica/Raft state. Ở cluster, việc tạo/xóa queue liên tục có thể gây áp lực lên metadata store, management metrics, disk và replication, ngay cả khi queue rất ít message.

### 4.1. Anti-pattern: queue độc nhất cho mỗi request

```java
void publishBadRpc(Channel channel, String requestId, byte[] payload)
        throws Exception {
    String replyQueue = "reply." + requestId;

    // Sai ở workload RPC cao: tạo queue mới mỗi request.
    channel.queueDeclare(replyQueue, false, false, true, null);
    channel.basicPublish(
        "", "orders.rpc.request", null, payload);

    // Vẫn còn việc consume/delete replyQueue, tránh orphan queues.
}
```

Ngoài overhead, code còn có thể không gắn `replyTo`/correlation ID đúng và tạo queue không được dọn nếu request lỗi. Ví dụ là **anti-pattern**, không phải triển khai RPC hợp lệ hoàn chỉnh.

Giả sử `500 request/giây` và mỗi request tạo một queue rồi xóa sau xử lý:

```text
500 queue declarations/s
500 queue deletions/s
= 30.000 queue create/delete cycles/phút

Một ứng dụng chỉ cần một request queue cố định có thể đã đủ.
```

Đó là lý do nên chọn **queue ổn định** cho các dòng nghiệp vụ, và giải pháp reply có thể tái sử dụng, thay vì cấp một queue mới theo `orderId` hoặc `requestId`.

### 4.2. Khai báo queue trùng tên vẫn có chi phí

Khai báo queue nhiều lần với **tên và toàn bộ thuộc tính tương đương** thường là **idempotent**: nếu queue đã tồn tại, broker không tạo lại một bản thứ hai. Tuy nhiên, mỗi `queueDeclare` vẫn là **thao tác RPC** đi tới broker, liên quan đến quyền truy cập/kiểm tra metadata và có độ trễ.

```java
// Vẫn là anti-pattern nếu gọi trong mỗi HTTP request:
channel.queueDeclare(
    "orders.created.q", true, false, false, arguments);
channel.basicPublish("orders.events", "orders.created", null, body);
```

Nếu queue đã tồn tại nhưng `durable`, `exclusive`, `autoDelete`, `x-queue-type` hoặc arguments khác không tương đương, broker có thể trả **`406 PRECONDITION_FAILED` và đóng channel**. Trên nhiều threads, việc liên tục redeclare dễ biến thay đổi topology thành sự cố runtime.

**Khác nhau quan trọng:**

- `queueDeclare`: kiểm tra/tạo queue, tạo mới nếu chưa có; không dùng trong hot path.
- `queueDeclarePassive`: xác minh queue tồn tại, **không tạo**; vẫn cần tương tác mạng, nếu không tồn tại có thể **đóng channel**.
- `queueBind`: tạo/cập nhật binding; cũng không nên gọi mỗi publish.
- `basicPublish`: chỉ định exchange/routing key; **không cần declare lại queue**.

### 4.3. Topology nên được quản lý khi nào?

| Trường hợp | Khuyến nghị |
| --- | --- |
| Exchange/queue/binding nghiệp vụ ổn định | Khai báo khi deploy, application startup hoặc qua IaC/Operator |
| Ứng dụng Spring AMQP | Khai báo `Queue`, `Exchange`, `Binding` như bean; `RabbitAdmin`/auto declaration xử lý lúc phù hợp |
| Java Client trực tiếp | Startup initializer/topology provisioner dùng channel quản trị có kiểm soát, không gắn vào `publish()` |
| Queue tạm cho một connection/subscription | Chỉ tạo khi session thật sự cần, ưu tiên server-named/exclusive/auto-delete và lifecycle rõ |
| Per-tenant queues | Tạo khi **onboarding tenant**, có quota và cleanup, không mỗi message |
| RPC reply | Ưu tiên Direct Reply-To nếu có thể mất reply, hoặc một reply queue tái sử dụng theo requester |
| Delayed retry/DLQ | Cấu hình topology/policy ổn định, không tạo queue mới cho mỗi retry attempt |
| Thay đổi queue type hoặc durability | Triển khai migration có kế hoạch, không chỉnh bằng redeclare trong request handler |

**Queue có `durable=true` không có nghĩa tất cả message tự bền vững.** Phải kết hợp message persistence, publisher confirms và semantics queue phù hợp. Ngược lại, tạo hàng nghìn durable queues không tăng durability theo cách tuyến tính mà có thể tạo chi phí lớn cho metadata/queue process.

## 5. Thiết kế topology ở giai đoạn khởi động

### 5.1. Ví dụ khai báo một lần bằng Java Client

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.BuiltinExchangeType;
import java.util.Map;

public final class OrdersTopology {
    public static void provision(ConnectionFactory factory) throws Exception {
        try (Connection connection = factory.newConnection();
             Channel admin = connection.createChannel()) {

            admin.exchangeDeclare(
                "orders.events", BuiltinExchangeType.TOPIC, true);

            Map<String, Object> queueArguments =
                Map.of("x-queue-type", "quorum");

            admin.queueDeclare(
                "orders.created.q", true, false, false, queueArguments);

            admin.queueBind(
                "orders.created.q", "orders.events", "orders.created");
        }
    }
}
```

**Đây là bước startup/provisioning**, được thực hiện khi bootstrap của service hoặc deployment. Nếu RabbitMQ chưa sẵn sàng, dùng retry có kiểm soát ở startup, kèm timeout/log và chính sách rollback phù hợp. Không tự động reset queue hoặc xóa các queue đã có nếu gặp `406 PRECONDITION_FAILED`; phải điều tra configuration drift.

Trong môi trường nhiều service cùng sở hữu topology, nên phân định rõ **owner** để tránh hai version cùng lúc khai báo những thuộc tính khác nhau. RabbitMQ policies phù hợp cho nhiều thuộc tính vận hành thay đổi được; **không phải mọi thuộc tính queue đều có thể đổi online**.

### 5.2. Không đồng nhất topology recovery với "declare mỗi message"

Java Client có topology recovery có thể khôi phục exchange/queue/binding/consumer sau network interruption. Spring `RabbitAdmin` cũng có khả năng redeclare infrastructure beans khi connection trở lại. Đây là **recovery event path**, không phải hot path.

- **Hợp lý:** topology được declaratively quản lý và khôi phục khi thật sự reconnect.
- **Không hợp lý:** mỗi lần publish đều gọi `exchangeDeclare`, `queueDeclare`, `queueBind`.
- **Nguy hiểm:** cả Java Client tự động topology recovery và một vòng custom recovery tự viết cùng tạo consumer/binding trùng hoặc đua nhau delete/redeclare.

Trường hợp queue exclusive/auto-delete có thể có race khi reconnect; ưu tiên server-generated names và theo dõi semantics lifecycle thay vì cố dùng một tên cố định cho queue được gắn với connection cũ.

## 6. Spring AMQP: dùng `CachingConnectionFactory` và `RabbitTemplate` đúng cách

Spring AMQP có sẵn quản lý connection/channel. Thông thường Spring Boot auto-configure một `CachingConnectionFactory`; `RabbitTemplate` và listener container sử dụng cùng cơ chế này.

`CachingConnectionFactory` với `CacheMode.CHANNEL` (thường là mặc định) tạo connection proxy dùng chung và **cache channel**. Khi `RabbitTemplate` hoàn thành một thao tác, channel được trả về cache phù hợp; ứng dụng không cần mở/đóng TCP socket thủ công.

### 6.1. Anti-pattern trong Spring: tạo factory/template trong từng request

```java
// ANTI-PATTERN: không tạo CachingConnectionFactory/RabbitTemplate
// bên trong mỗi HTTP request hoặc mỗi onMessage callback.
public void handleBad(OrderEvent event) {
    CachingConnectionFactory cf =
        new CachingConnectionFactory("rmq.internal");
    RabbitTemplate template = new RabbitTemplate(cf);
    template.convertAndSend("orders.events", "orders.created", event);
    cf.destroy();
}
```

Ngay cả khi `destroy()` giúp dọn tài nguyên, đoạn trên vẫn phá lợi ích cache. Nếu bỏ `destroy()` thì còn có thể **rò rỉ connection**, thread và socket.

Thay bằng các bean application-scoped do Spring quản lý.

### 6.2. Cấu hình Spring Boot tham khảo

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}

    connection-timeout: 10s
    requested-heartbeat: 20s

    cache:
      connection:
        mode: channel
      channel:
        size: 32
        checkout-timeout: 2s

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: manual
        concurrency: 4
        max-concurrency: 8
        prefetch: 50
```

**Giải thích quan trọng:**

- `cache.connection.mode: channel`: thường tái sử dụng một connection proxy cho những kênh làm việc, thay vì tạo connection tùy ý.
- `cache.channel.size: 32`: số lượng **channel nhàn rỗi tối đa được giữ lại** theo cache. Không nhất thiết là hard cap khi `checkout-timeout` bằng `0`.
- `cache.channel.checkout-timeout: 2s`: khi lớn hơn `0`, channel cache size trở thành giới hạn số channel có thể lấy trên connection; khi hết channel, thread đợi tối đa rồi có thể nhận `AmqpTimeoutException`.
- `publisher-confirm-type: correlated`: hỗ trợ publisher confirm callback gắn với `CorrelationData`. Không có tác dụng "tự lưu và resend mọi message khi mạng chết".
- `listener.simple.concurrency` và `max-concurrency`: tác động lên số consumer và số channel dài hạn. Không nâng cache size mà bỏ qua concurrency của consumer/publisher.
- `prefetch: 50`: giới hạn số delivery chưa ack theo consumer, không tương đương số channel.
- Các ví dụ dùng port **5672 cho lab/private network**; production nên dùng TLS và kiểm tra CA/hostname, secrets và chính sách truy cập.

**Lưu ý version:** cách diễn giải và các thuộc tính cache dựa theo tài liệu Spring AMQP/Spring Boot hiện hành; cần xác minh bảng properties của release đang chạy.

### 6.3. `cache.channel.size` có phải là pool size không?

**Khi `checkout-timeout = 0`:** `channelCacheSize` chủ yếu là số **idle channels được giữ**, khi số threads hoạt động lớn hơn cache thì factory vẫn có thể mở thêm channel; channel dư sẽ bị đóng khi trả về. Do đó chỉ tăng cache size nếu đang có churn đáng kể do nhu cầu đồng thời.

**Khi `checkout-timeout > 0`:** `channelCacheSize` trở thành **giới hạn checkout** cho channel trên connection; thread có thể phải đợi hoặc timeout. Đây là cách tạo back-pressure với channel resources nhưng có thể khiến application request latency tăng.

Ví dụ:

```text
cache.channel.size = 32
checkout-timeout = 2s

Consumer đang giữ 20 channels hoạt động
Publisher đang giữ 10 channels
Tổng 30 đang sử dụng, còn khoảng 2 slots checkout

Nếu 20 HTTP threads đồng loạt publish:
    18 threads có thể chờ channel sẵn sàng
    >2s không có channel: có thể lỗi AmqpTimeoutException
```

Đây là mô hình đơn giản để tư duy; thực tế còn channel transactional/non-transactional caches và connection riêng. **Đừng gán số cache quá thấp** rồi kết luận RabbitMQ throughput kém. Trên hệ thống nhiều publishers, đánh giá số concurrent callers, thời gian mượn channel, pending confirms và listener count.

### 6.4. `CacheMode.CONNECTION` không phải cờ "tăng hiệu năng" mặc định

Spring AMQP cho phép `CacheMode.CONNECTION` để cache cả connection. Nhưng:

- `connectionCacheSize` là số **idle connections** được cache, **không tự giới hạn số connection tổng**; muốn giới hạn cần `connectionLimit` và checkout timeout phù hợp.
- Connection mode hữu ích khi phải phân tán connections lên nhiều cluster nodes hoặc các nhu cầu riêng khác, **không nên bật chỉ vì thấy nhiều messages**.
- **Automatic declaration qua `RabbitAdmin` không được hỗ trợ với `CacheMode.CONNECTION`** trong cơ chế Spring AMQP nêu tại tài liệu. Nếu topology beans dựa vào auto declaration, thay mode thiếu kiểm tra có thể khiến queue/binding không được khai báo.

Với phần lớn Spring Boot app, **dùng mặc định `CHANNEL` và đo** trước khi thay.

### 6.5. Spring Bean topology và publisher

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Service;

@Configuration
class OrdersMessagingTopology {
    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created.q")
            .quorum()
            .build();
    }

    @Bean
    Binding ordersCreatedBinding(
            Queue ordersCreatedQueue, TopicExchange ordersExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
            .to(ordersExchange).with("orders.created");
    }
}

@Service
class OrdersEventPublisher {
    private final RabbitTemplate template;

    OrdersEventPublisher(RabbitTemplate template) {
        this.template = template;  // dùng bean/caching factory của Spring
    }

    void publish(byte[] jsonEvent) {
        template.convertAndSend(
            "orders.events", "orders.created", jsonEvent);
    }
}
```

**Ở đây topology beans chỉ được định nghĩa một lần**, còn `publish()` chỉ thực hiện gửi. `RabbitTemplate` là singleton do Spring quản lý; khâu mượn/trả channel không do từng handler tự xây dựng. Ví dụ chưa trình bày confirm callback/tracking, schema JSON, TLS và outbox; các thành phần đó phải được bổ sung khi nghiệp vụ yêu cầu delivery bền vững và deduplication.

### 6.6. Chia sẻ `RabbitTemplate` an toàn khác với chia sẻ `Channel`

Có thể inject/reuse `RabbitTemplate` vào nhiều service/threads vì template sử dụng connection factory, quản lý channel cho các operation. **Không suy luận** rằng ta cũng có thể giữ một `com.rabbitmq.client.Channel` static rồi cho tất cả threads cùng gọi `basicPublish`. Đó là hai cơ chế sở hữu tài nguyên hoàn toàn khác nhau.

Nếu ứng dụng bypass framework và tự gọi `connection.createChannel()` từ `CachingConnectionFactory`, nó phải **trả channel đúng cách**, thường qua `close()` (logical close vào cache khi thích hợp). Nếu không, sẽ có leak hoặc checkout timeout.

## 7. Consumer: giữ subscription lâu dài và xử lý back-pressure

Listener AMQP thường có một hoặc nhiều consumer dài hạn, mỗi consumer liên hệ với channel theo cơ chế listener container. Không nên `basicConsume` → xử lý một message → `basicCancel` → subscribe lại lặp liên tục.

### 7.1. Mẫu Java consumer có channel dài hạn

```java
Connection connection = factory.newConnection("orders-consumer");
Channel channel = connection.createChannel();

channel.basicQos(50);  // prefetch; không phải số queue/channel

channel.basicConsume("orders.created.q", false,
    (consumerTag, delivery) -> {
        long tag = delivery.getEnvelope().getDeliveryTag();

        try {
            // processOnceByEventId phải idempotent và commit thành công
            orderService.processOnceByEventId(delivery.getBody());
            channel.basicAck(tag, false);
        } catch (Exception failure) {
            // Chỉ phù hợp nếu đã cấu hình DLX/retry.
            // Nếu không có DLX, requeue=false có thể làm mất message.
            channel.basicNack(tag, false, false);
        }
    },
    consumerTag -> { /* cancellation callback */ });

// Đừng đóng channel/connection ngay sau basicConsume.
// Giữ chúng tới khi application shutdown, để consumer tiếp tục nhận.
```

Đoạn trên minh họa **lifecycle**, không phải lớp Java biên dịch độc lập; biến `factory` và `orderService` do ứng dụng cung cấp. Đảm bảo ack trên đúng channel/tag, xử lý failure có retry/DLQ/giới hạn attempts và chỉ cleanup resources khi shutdown hoặc recovery được thực hiện có kiểm soát.

### 7.2. Concurrency tăng thì channel count tăng có hợp lý không?

Có. Ví dụ Spring listener cấu hình 8 consumers, mỗi consumer có thể chiếm một channel lâu dài. Khi tăng thành 32 consumers:

- **Số channels đang mở tăng** là kỳ vọng hợp lý.
- **Channel open/close rate** không nên liên tục tăng cùng số message khi system đã ổn định.
- Nếu queue/backend vẫn chỉ xử lý 1.000 ack/s, thêm channels/consumers có thể không tăng throughput mà chỉ gây overhead và DB contention.

Đừng tối ưu chỉ số "số channel càng thấp càng tốt" mà bỏ qua throughput và latency. Đích là **số tài nguyên ổn định, có giới hạn, phù hợp concurrency**, không phải tuyệt đối chỉ có một channel.

## 8. RPC và reply queue: ngoại lệ cần thiết kế đúng

RPC qua RabbitMQ thường có request queue ổn định và cơ chế đưa reply về requester. Anti-pattern truyền thống là **mỗi request tạo một exclusive auto-delete reply queue**, sau đó hủy nó; metadata churn có thể lớn hơn cả xử lý reply.

### 8.1. Ba lựa chọn reply

| Cách triển khai | Chi phí quản trị | Độ tin cậy reply | Khi phù hợp |
| --- | --- | --- | --- |
| **Một reply queue mới/request** | **Cao**; create/delete liên tục | Có queue thật nhưng rất ngắn hạn, vẫn có race/cleanup | Chỉ cho những tình huống đặc biệt; tránh hot path lớn |
| **Một reply queue tái sử dụng/requester instance** | Thấp hơn; khai báo khi startup | Có thể buffer, lựa chọn durable/non-durable theo yêu cầu | RPC cần reply bền hơn hoặc lưu nếu requester tạm offline |
| **Direct Reply-To (`amq.rabbitmq.reply-to`)** | Không tạo queue metadata, không có queue process/disk buffer | **At-most-once replies**: requester mất kết nối thì reply có thể mất | RPC tốc độ cao khi client chịu được timeout và retry |

**Direct Reply-To không tạo queue bền**. RabbitMQ mô tả nó là đường phản hồi ảo, không có buffer và không giữ reply khi requester disconnect. Không dùng khi business contract cần lưu reply đến khi nhận thành công.

### 8.2. Spring `RabbitTemplate` hỗ trợ Direct Reply-To

Spring AMQP dùng Direct Reply-To theo mặc định khi RabbitMQ hỗ trợ và không cấu hình reply queue riêng. `RabbitTemplate.convertSendAndReceive(...)` xử lý correlation và listener cho reply phù hợp; framework có thể tái sử dụng `DirectReplyToMessageListenerContainer`.

```java
@Service
class PricingRpcClient {
    private final RabbitTemplate template;

    PricingRpcClient(RabbitTemplate template) {
        this.template = template;
    }

    Object calculatePrice(Object request) {
        return template.convertSendAndReceive(
            "pricing.rpc", "pricing.calculate", request);
    }
}
```

Ví dụ là lược đồ minh họa: phải cấu hình exchange/queue/binding, message conversion, timeout và xử lý kết quả `null` hoặc exception. Không tạo `RabbitTemplate`, connection và reply queue mới trong `calculatePrice()`.

### 8.3. RPC không tự đảm bảo exactly-once

Nếu requester timeout sau khi service đích đã tính xong nhưng reply thất lạc, việc retry request có thể xử lý nghiệp vụ **hai lần**. Phải dùng:

- `correlationId`/request ID ổn định.
- Idempotency key và dedup state ở responder.
- Timeout/retry có backoff và giới hạn.
- Nếu reply phải được giữ bền, chọn reply queue có lifecycle rõ ràng thay vì Direct Reply-To.
- Với tác vụ dài, cân nhắc **async command + completion event** hơn là giữ RPC synchronous qua broker.

**Tối ưu metadata churn không được đánh đổi mất dữ liệu nghiệp vụ ngoài mong đợi.**

## 9. Kết nối, channel và queue ảnh hưởng tới capacity thế nào?

### 9.1. Chi phí không chỉ tính bằng số message

| Anti-pattern | Tài nguyên tăng | Dấu hiệu |
| --- | --- | --- |
| `newConnection()` mỗi message | TLS/TCP handshake, socket/FD, heartbeat, connection processes, CPU | Connections opened/closed liên tục; nhiều TIME_WAIT |
| `createChannel()` mỗi message | Channel RPC/ID/state, metadata/metrics, CPU | Channel churn cao dù active channels ít |
| `queueDeclare()` mới mỗi message | Metadata store, queue processes, disk/replica state, queue metrics | Queue count/queue churn tăng, startup/recovery chậm |
| `queueBind()/queueUnbind()` mỗi message | Routing topology changes, metadata propagation | Bindings thay đổi liên tục, routing latency bất thường |
| `basicConsume()/basicCancel()` mỗi message | Consumer registration, messages redelivered, channel work | Consumer churn và redeliveries |
| `waitForConfirmsOrDie()` mỗi message | Một lượt chờ confirm/latency cho từng message | Throughput thấp dù connection/channels ổn |
| Một `Channel` static shared cho mọi threads | Race frames, publish confirm correlations, channel exceptions | Protocol error, connection closure, messages ambiguous |

Thí nghiệm giả định ứng dụng publish `1.000 msg/s` trong 10 phút:

```text
Thông lượng  = 1.000 × 600 = 600.000 message

Cách A: connection + channel mới mỗi publish:
    ≈ 600.000 connection handshakes
    ≈ 600.000 channel opens
    ≈ 600.000 connection/channel closes

Cách B: 1 connection dài hạn + 8 publisher workers/channels:
    ≈ 1 connection establish (nếu không sự cố)
    ≈ 8 channel opens lúc startup
    600.000 basic.publish trên các channels đang mở

Cách C: 1 connection + CachingConnectionFactory:
    channels được mở theo concurrency khi cần và trả về cache;
    churn sau warm-up thấp nếu cache đủ.
```

**Đây là so sánh số thao tác**, không phải phép tính tiết kiệm CPU/ms tuyệt đối. Sự cải thiện phụ thuộc TLS, broker node, round-trip latency, connection factory và load. Hãy đo bằng test tương đương trước khi quyết định pool/cache settings.

### 9.2. Đừng biến cache thành unbounded resource leak

Tái sử dụng cần đi kèm **giới hạn và ownership**:

- Mỗi worker có channel riêng, đóng khi worker kết thúc/shutdown hoặc recovery theo thư viện.
- Pool size dựa trên **concurrent usage thực** và giới hạn node, không dựa vào tổng message/ngày.
- Các listener container giữ channel lâu dài; nếu cùng connection factory có hard checkout limit, cần tính cả channel đang bị listener giữ.
- Khi ứng dụng tăng replica/pod, mỗi replica có connection và channel riêng: `total ≈ pods × resources_per_pod`.
- Theo dõi connection/channel leak: **open count tăng nhưng close count không theo** khi không có thêm concurrency.
- Không dùng một pool không giới hạn chỉ để che lỗi không đóng channels hoặc publisher confirmations không bao giờ hoàn tất.

Một hệ thống cần 200 concurrent consumers có thể cần nhiều channels; mục tiêu là **ổn định và phù hợp**, không cố ép về 10 channels.

## 10. Giám sát connection/channel/queue churn và phát hiện leak

RabbitMQ Management UI hiển thị **rate mở/đóng connections/channels** (churn) và số tài nguyên hiện có. RabbitMQ Prometheus exporter cũng có metrics theo phiên bản để theo dõi churn; nên kiểm tra endpoint thực tế trước khi chép tên metric vào alert.

### 10.1. Nhìn số lượng và tốc độ cùng nhau

| Nhóm | Chỉ số | Cách diễn giải |
| --- | --- | --- |
| Connection count | Active connections per node/vhost/app | Tăng theo pod/consumer deployment có thể bình thường |
| **Connection churn** | Opened connections/s, closed connections/s | Cả hai đều cao trong lúc count ổn định → short-lived connections |
| Channel count | Open channels/connection, per app | Tăng theo concurrency là hợp lý |
| **Channel churn** | Opened channels/s, closed channels/s | Cả hai cao mỗi lúc publish → tạo channel theo message |
| Queue count | Số queue theo vhost/type, metadata changes | Tăng tương ứng user/tenant thực có thể hợp lý; tăng theo request ID là bất thường |
| Consumer count/churn | Active consumers, subscribe/cancel rate | Consumer lifecycle per message, retry/reconnect loop |
| Node resource | CPU, Erlang processes, RAM, disk, FD, alarms | Churn gây áp lực thật lên broker tới mức nào |
| Business | Publish confirm latency/nack, consumer ack/s, p95 request latency | Tối ưu có giúp nghiệp vụ không |

**Điểm cần phân biệt:**

- **High churn:** opened/s và closed/s cùng cao, active count có thể thấp.
- **Leak:** opened/s cao hơn closed/s kéo dài, active count tiếp tục tăng.
- **Normal scale-up:** active connections tăng một lần theo số pods mới rồi ổn định; không phải lỗi.

Tài liệu RabbitMQ xem mức **trên khoảng 100 connection hoặc channel open/close operations mỗi giây kéo dài** là dấu hiệu thường đáng điều tra, **không phải ngưỡng toàn cầu bắt buộc**. Ứng dụng tạo 1.000 messages/s nhưng cũng 1.000 connections/s rất đáng nghi.

### 10.2. Các lệnh kiểm tra read-only

```bash
# Trạng thái node, FD/memory/disk resource limits
rabbitmq-diagnostics -n rabbit@rmq-a status
rabbitmq-diagnostics -n rabbit@rmq-a alarms

# Liệt kê connection trên node; xem name để định danh client
rabbitmqctl -n rabbit@rmq-a list_connections \
  name user vhost state channels

# Đếm channel và unacked theo channel để tìm concentration
rabbitmqctl -n rabbit@rmq-a list_channels \
  connection number consumer_count messages_unacknowledged

# Queue count/state (vhost ứng dụng)
rabbitmqctl -n rabbit@rmq-a -p orders-prod list_queues \
  name type durable auto_delete consumers messages_ready

# Liệt kê consumers dài hạn trong vhost
rabbitmqctl -n rabbit@rmq-a -p orders-prod list_consumers
```

CLI snapshots **không cho biết rate mở/đóng theo thời gian** nếu không có sampling lịch sử. Dùng Management charts hoặc Prometheus time series, phân tích theo **client-provided connection name** và thời điểm deploy để tìm ứng dụng gây churn.

### 10.3. Định danh connection để khoanh vùng

RabbitMQ Java Client hỗ trợ **client-provided connection name**. Thay vì tên chung chung, đặt tên mô tả service/instance/role:

```java
Connection connection = factory.newConnection(
    "orders-api-publisher/instance-3");
```

Không đưa password, token hoặc dữ liệu người dùng nhạy cảm vào connection name vì tên này có thể xuất hiện trong management/logs. Khi deploy Kubernetes, có thể kết hợp service name và pod identifier đã được lọc an toàn.

### 10.4. Cảnh báo nên dùng khi vận hành

- `connection_open_rate` hoặc `channel_open_rate` tăng kéo dài **cùng** close rate cao, nhất là sau deployment mới.
- `channel_count` tăng đều trong khi số worker/consumer ổn định → nghi leak.
- `queue_count` tăng tương ứng request rate và không giảm sau TTL/cleanup → queue-per-request.
- `CPU` và `FD` cao nhưng business messages/s không tăng → overhead thay vì throughput.
- `AmqpTimeoutException` khi mượn channel tăng → xem hard checkout limit, long-held channels, pending confirms, leak.
- `PRECONDITION_FAILED 406` sau thay đổi topology → kiểm tra queue equivalence, không tự động recreate hàng loạt.

Metric/label names cụ thể cần được lấy từ exporter/version và dashboard đang chạy; không gắn nhãn "RabbitMQ down" chỉ vì một bảng thống kê mất dữ liệu.

## 11. Kịch bản điều tra: ứng dụng chậm bất thường dù broker còn nhiều CPU

### 11.1. Triệu chứng

Ứng dụng Spring/Java gửi `2.000 message/s`; latency p95 tăng đột ngột sau deploy. Broker Management UI thấy:

```text
connections opened/s ≈ 2.000
connections closed/s ≈ 2.000
active connections   ≈ 5–20
channel opened/s     ≈ 2.000
queue count          ≈ 20
```

**Giả thuyết mạnh:** mỗi lần gửi tạo connection/channel mới. Active count nhỏ **không** có nghĩa không có vấn đề, bởi churn cao gây overhead liên tục.

### 11.2. Quy trình chẩn đoán

1. Xác định đúng instance/service theo connection names, thời điểm triển khai và vhost.
2. Tìm `new ConnectionFactory(...)`, `newConnection()`, `createChannel()`, `new RabbitTemplate(...)` trong request/message handlers.
3. Kiểm tra profile Java: TLS handshakes, socket creation, thread count, connection exceptions, GC.
4. Đối chiếu publisher confirm mode; có đang chờ confirm **từng message** không?
5. Chuyển connection factory và template thành singleton application bean hoặc worker resources; dùng channel cache/pool/thread ownership.
6. Giữ nguyên workload để benchmark trước/sau, so sánh open/close rates, memory/FD, throughput và p95 latency.
7. Kiểm tra publisher confirms, redelivery và idempotency trước khi tuyên bố thay đổi an toàn.

### 11.3. Trường hợp channel churn nhưng connection churn thấp

Nếu:

```text
connections opened/s ≈ 0
channels opened/s    ≈ 5.000
channels closed/s    ≈ 5.000
```

khả năng cao publisher đã tái sử dụng connection nhưng vẫn **mở channel mỗi publish**, hoặc Spring channel cache quá nhỏ so với concurrency/pending confirms. Tìm `connection.createChannel()` trong loop, cấu hình `channelCacheSize`/`checkoutTimeout` và số active publishers.

### 11.4. Trường hợp queue count tăng nhanh

Nếu tên queue có `reply.<UUID>` hoặc `orders.<requestId>`, xem có code `queueDeclare` trong mỗi request/RPC không. Giải pháp:

- Dùng một **request queue cố định**.
- Chuyển replies sang Direct Reply-To nếu chấp nhận mất reply khi disconnect.
- Hoặc tạo **reply queue per requester instance** và tái sử dụng.
- Với temporary queue, đặt lifecycle/expiration phù hợp và quan sát cleanup; **không xóa hàng loạt queue** khi chưa xác minh backlog/message ownership.

## 12. Kiểm thử hiệu năng: thay một biến mỗi lần

Để kiểm chứng lợi ích, thực hiện trên **staging độc lập** với topology/dataset phù hợp:

| Kịch bản | Connection strategy | Channel strategy | Queue strategy | Điều đo |
| --- | --- | --- | --- | --- |
| A — anti-pattern | Mới mỗi message | Mới mỗi message | Queue ổn định | Baseline churn/latency xấu |
| B — tái sử dụng connection | Một connection | Mới mỗi message | Queue ổn định | Phần overhead do connection churn |
| C — tái sử dụng cả hai | Một connection | Channel per worker dài hạn | Queue ổn định | Throughput và latency sau cải thiện |
| D — Spring cache | `CachingConnectionFactory` | Channel cache phù hợp concurrency | Topology bean startup | Mức churn và khả năng quản lý |
| E — queue-per-request (lab rất nhỏ) | Connection ổn định | Channel ổn định | Mỗi request một queue | Metadata cost và queue cleanup |
| F — RPC Direct Reply-To | Connection ổn định | Template/container tái sử dụng | Không tạo reply queue | Giảm queue churn, đo reply timeout/mất reply |

Cố định biến: message payload, publishers/consumers, routing/binding, queue type (classic/quorum), replica count, persistence, publisher confirms, prefetch, DB/API latency, broker/OS resources.

### 12.1. Công thức xác định churn

```text
connection_churn_rate = delta(total_connections_opened) / delta(seconds)
channel_churn_rate    = delta(total_channels_opened) / delta(seconds)

connections_per_message ≈ connection_churn_rate / publish_rate
channels_per_message    ≈ channel_churn_rate / publish_rate
```

Khi một service có `connections_per_message ≈ 1` và publish 1.000/s, đây là dấu hiệu gần như trực tiếp của connection-per-message. Mẫu có thể méo nếu cùng node còn workload khác, nên phân tách theo service/connection name hoặc chạy staging chuyên biệt.

### 12.2. Đừng bỏ qua độ tin cậy khi benchmark

Chạy test không bật confirms/auto-ack có thể cho thông lượng cao nhưng **không phản ánh** hệ thống yêu cầu message bền:

- Publisher dùng confirms, kiểm soát pending và retry idempotent.
- Consumer manual ack sau DB commit, xử lý duplicate.
- Dùng durable/quorum queue đúng yêu cầu; không đổi loại queue chỉ để có điểm benchmark cao.
- Đo CPU/RAM/FD/disk, queue backlog, p95/p99 confirm latency, HTTP latency và lỗi.
- Mô phỏng node failover để chắc chắn cache/recovery không tự tạo duplicate consumers hoặc mất topology.
- Với response path RPC, đánh giá độ bền replies theo business SLA.

**Tái sử dụng tài nguyên chỉ là một tối ưu trong toàn pipeline**. Nếu DB xử lý chậm, tăng pool size/channels không làm tăng tốc DB.

## 13. Những trường hợp ngoại lệ hợp lệ

Không phải mọi việc tạo queue/channel runtime đều là lỗi. Vấn đề là **tần suất và nhu cầu thật**.

| Trường hợp | Có thể tạo động? | Điều kiện để an toàn |
| --- | --- | --- |
| Queue độc nhất cho một consumer session tạm | **Có** | Ưu tiên server-named, exclusive/auto-delete, hạn chế số lượng, cleanup đúng |
| Queue per tenant được cấp khi onboarding | **Có** | Số lượng giới hạn, lifecycle và quotas theo tenant, không tạo mỗi message |
| Channel cho worker thread mới | **Có** | Một lần khi thread/worker bắt đầu, không tạo mỗi message; đóng khi kết thúc |
| Connection mới sau failover | **Có** | Recovery có backoff, không tạo duplicate listeners, xử lý pending confirms |
| Kết nối admin cho topology migration | **Có** | Không nằm trong hot path, chạy một lần có giám sát |
| Exchange/binding thay đổi theo subscription thực | **Có** | Có rate limit, kiểm soát quyền và tránh tạo/vứt topology liên tục |
| Reply queue riêng do yêu cầu dữ liệu bền | **Có** | Reuse per requester instance; durable/non-durable theo contract, cleanup đúng |
| Một connection per process trong batch job rất ngắn | **Có thể** | Xem xét overhead và tải, không biến thành pattern mỗi event trên server lâu dài |

RabbitMQ không cấm dynamic queues; chỉ cần tách **control plane có tần suất thấp** khỏi **data plane có thông lượng cao**.

## 14. Checklist đưa ứng dụng vào production

- [ ] `ConnectionFactory` được tạo và quản lý theo vòng đời service/worker, không trong mỗi HTTP request hoặc mỗi message.
- [ ] Connection được tái sử dụng, có heartbeat, TLS/hostname verification và recovery/reconnect có kiểm soát.
- [ ] Channel có ownership rõ: riêng theo worker/thread hoặc được lấy từ framework cache/pool, không publish đồng thời trên một `Channel` Java chia sẻ.
- [ ] `queueDeclare`/`exchangeDeclare`/`queueBind` nằm ở startup/deploy/recovery, không trong hot path.
- [ ] Topology đã có owner; queue durable/quorum properties tương thích, tránh `406 PRECONDITION_FAILED`.
- [ ] Spring `RabbitTemplate`/`CachingConnectionFactory` là các bean được tái sử dụng; channel cache sizing gắn với concurrency và confirm behavior.
- [ ] `channelCheckoutTimeout` được hiểu đúng: hard limit nếu lớn hơn 0, không đặt thấp đến mức listener/publisher thường xuyên timeout.
- [ ] Consumer subscription chạy dài hạn, prefetch phù hợp, manual ack đúng channel và idempotent handler.
- [ ] RPC không tạo reply queue cho mỗi request nếu có lựa chọn phù hợp; đánh giá Direct Reply-To at-most-once hoặc reply queue per instance.
- [ ] Publisher confirms/returns và outbox pending vẫn hoạt động khi connection bị mất; tự động recovery không bị hiểu nhầm là auto replay.
- [ ] Dashboard theo dõi **connection/channel open-close rates, active counts, queue count, consumers, RAM/FD/CPU, publish confirm latency và redelivery**.
- [ ] Load test trước/sau với production-like persistence/quorum và retry, không chỉ đo throughput trong lab rỗng.
- [ ] Có runbook cho reconnect storm, leaked channels, queue churn và policy/topology drift.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Mỗi event thực hiện `ConnectionFactory.newConnection()` rồi đóng sau `basicPublish`. Có an toàn khi code dùng `try-with-resources` không?

> Có thể không rò rỉ tài nguyên nhưng **rất tốn connection handshakes/churn**, và publish chưa có confirm không được bảo đảm. Nên tái sử dụng connection dài hạn và theo dõi confirms.

**Câu 2.** Một service chỉ có một TCP connection nhưng có hàng nghìn channel open/close mỗi giây. Lý do thường gặp?

> Gọi `connection.createChannel()` trong mỗi lần publish hoặc cache channel quá nhỏ so với concurrency. Chuyển sang channel theo worker hoặc cache/pool phù hợp.

**Câu 3.** Có thể tạo một static `Channel` rồi cho 50 HTTP threads cùng `basicPublish` không?

> Không nên. Concurrent publishing trên cùng Java Client `Channel` có thể gây frame interleaving, protocol exception và confirm correlation issues. Dùng channel theo worker hoặc framework-managed cache.

**Câu 4.** `channelCacheSize = 25` trong Spring có nhất thiết giới hạn số channel đang mở tối đa là 25 không?

> **Không**, nếu `channelCheckoutTimeout = 0` thì giá trị này chủ yếu là giới hạn **idle cached channels**. Khi checkout timeout lớn hơn 0, nó trở thành giới hạn checkout trên connection.

**Câu 5.** Queue đã tồn tại, `queueDeclare` với cùng thuộc tính có bị tạo thêm một queue khác không?

> Không. Declaration tương đương là idempotent; nhưng vẫn tốn thao tác giao thức/metadata. Nếu thuộc tính khác, broker có thể trả `406 PRECONDITION_FAILED`, đóng channel.

**Câu 6.** Spring `RabbitTemplate` có thể được tái sử dụng giữa các service/threads không? Khác gì shared `Channel`?

> Có thể dùng bean `RabbitTemplate` chung; framework quản lý channel. Đó không phải chia sẻ trực tiếp một channel vật lý để nhiều thread publish đồng thời.

**Câu 7.** RPC cần reply, giải pháp nào không tạo reply queue và nhược điểm là gì?

> `amq.rabbitmq.reply-to` (Direct Reply-To) không tạo queue metadata/buffer nhưng reply **at-most-once**, có thể mất khi requester disconnect. Nếu phải lưu reply, dùng reply queue tái sử dụng.

**Câu 8.** Connection count khoảng 10 nhưng opened/s và closed/s đều 1.000. Có thể kết luận connection management ổn vì count thấp không?

> Không. Đây là **high churn**; cần tìm client tạo connection ngắn hạn theo từng message/request.

**Câu 9.** Quorum queue đang chạy, một bản deploy mới redeclare cùng tên nhưng đổi `x-queue-type` sang classic. Điều gì có thể xảy ra?

> **`PRECONDITION_FAILED 406`** vì thuộc tính queue không tương đương (tùy cấu hình equivalence/default queue type). Không tự xóa queue để "sửa"; cần migration có kế hoạch.

**Câu 10.** Thêm 100 consumer workers thì số channels tăng 100. Đó có phải rò rỉ?

> Không nhất thiết. Nếu đó là concurrency chủ ý và channels ổn định, đây là trạng thái hợp lý. Leak thể hiện số channels tăng liên tục khi concurrency không tăng, hoặc không được giải phóng.

## Tài liệu tham khảo

- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connection lifecycle, TCP/TLS handshake, connection churn và monitoring.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifetime, channel churn, concurrency, channel limit và lỗi protocol.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel concurrency safety, automatic recovery, publisher confirms và các anti-pattern.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declare, property equivalence, exclusive/auto-delete và server-named queues.
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): giảm queue churn của RPC và giới hạn at-most-once replies.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): active resource counts, connection/channel churn, monitoring overhead và metrics.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, `channelCacheSize`, `channelCheckoutTimeout`, cache mode và publisher confirms.
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `RabbitTemplate` RPC, Direct Reply-To và reply listener container.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.cache.channel.*` và connection factory configuration.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): tách publisher confirm khỏi consumer ack và tính đúng pending messages.

**Ghi nhớ:** **message là data-plane event, connection/channel/queue là tài nguyên có vòng đời dài hơn.** Đường publish nóng chỉ nên **serialize → publish → theo dõi confirms**, không tự tạo connection, channel hay queue mỗi lần. Giữ connection dài hạn, channel độc quyền theo worker hoặc qua cache/pool, topology khai báo lúc startup, dùng RPC reply phù hợp và đo churn để cải thiện throughput mà không đánh đổi độ tin cậy.
