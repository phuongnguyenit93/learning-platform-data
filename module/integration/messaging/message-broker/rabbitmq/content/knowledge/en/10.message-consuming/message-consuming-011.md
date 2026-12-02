# Consumer bị hủy từ phía broker và cách đăng ký lại

Trong RabbitMQ, consumer thường được đăng ký bằng `basic.consume` và tiếp tục nhận delivery cho tới khi ứng dụng chủ động hủy, channel/connection đóng hoặc broker chấm dứt đăng ký. Một tình huống dễ gây lỗi vận hành là **TCP connection vẫn hoạt động nhưng consumer không còn được đăng ký**: queue vừa bị xóa, một thành phần của broker không còn khả dụng hoặc RabbitMQ đã gửi tín hiệu hủy consumer. Nếu ứng dụng chỉ giám sát `connection.isOpen()`, nó có thể tưởng mình vẫn nhận message, trong khi công việc bị tồn ở queue khác hoặc không còn queue để nhận.

Bài thuộc chương **Nhận thông điệp** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Mục tiêu là hiểu **broker-initiated consumer cancellation** trong AMQP 0-9-1, nhận diện tín hiệu bằng RabbitMQ Java client/Spring AMQP, phân biệt hủy consumer với lỗi channel/connection, và đăng ký lại một cách có kiểm soát. Các nội dung liên quan gồm exchange, queue, binding, routing, acknowledgements, retry/dead-letter, quorum queue, giới hạn tải và vận hành cluster.

> **Quy tắc nền tảng:** khi broker hủy consumer, **đăng ký cũ đã kết thúc**. Không nên tin rằng consumer sẽ tự khôi phục chỉ vì connection vẫn mở; cũng không được tạo consumer mới liên tục mà bỏ qua lý do broker vừa hủy. Cách phục hồi phụ thuộc vào **queue còn tồn tại hay không**, **quyền truy cập**, **trạng thái cluster** và **ai sở hữu topology**.

## 1. Ba tầng cần phân biệt: connection, channel và consumer

RabbitMQ Java client sử dụng **connection** để duy trì liên kết AMQP/TCP, **channel** để multiplex nhiều luồng thao tác trên connection, và **consumer** là một đăng ký nhận delivery từ queue thông qua channel.

```mermaid
flowchart LR
    APP[Ứng dụng Java / Spring] --> TCP["AMQP connection<br/>TCP + heartbeat"]
    TCP --> CH1["Channel 1<br/>consumer A"]
    TCP --> CH2["Channel 2<br/>consumer B"]
    CH1 -->|basic.consume| Q1["Queue orders.jobs"]
    CH2 -->|basic.consume| Q2["Queue invoices.jobs"]
    Q1 -->|basic.deliver| CH1
    Q2 -->|basic.deliver| CH2
```

Một **consumer tag** định danh đăng ký consumer trong phạm vi channel. Consumer tag **không phải** định danh nghiệp vụ bền vững, cũng không phải ID message. Nếu đăng ký lại, tag mới có thể khác; nếu tự đặt tag, phải quản lý va chạm và vòng đời chính xác.

| Đối tượng/trạng thái | Khi gặp vấn đề | Hệ quả điển hình |
| --- | --- | --- |
| Consumer bị hủy, channel vẫn mở | Broker gửi `basic.cancel` khi client hỗ trợ thông báo; hoặc ứng dụng tự `basic.cancel` | Consumer tag đó không còn nhận delivery mới |
| Channel bị đóng do lỗi giao thức | Broker gửi channel-level exception, ví dụ `404 NOT_FOUND` khi consume queue không tồn tại | Mọi consumer trên channel đó chấm dứt; channel cũ không dùng lại |
| Connection bị đóng | Network, heartbeat timeout, broker/node dừng hoặc auth/TLS lỗi | Toàn bộ channel và consumer trên connection ngừng; cần connection recovery |
| Consumer còn đăng ký nhưng không có delivery | Queue không có message, prefetch/in-flight chạm giới hạn, consumer khác lấy việc, downstream bị tắc | Không tự suy ra consumer bị hủy |
| Queue biến mất | Bị xóa thủ công, thay đổi topology hoặc vòng đời queue tạm | Phải kiểm tra có được phép tái tạo queue/binding hay không |

**Không dùng `connection.isOpen()` hoặc `channel.isOpen()` như tín hiệu duy nhất để kết luận consumer còn hoạt động.** Cần kết hợp trạng thái đăng ký consumer, sự kiện cancellation và số consumer được RabbitMQ ghi nhận cho queue.

## 2. Broker-initiated consumer cancellation là gì?

AMQP 0-9-1 có lệnh **`basic.cancel`** để chấm dứt một đăng ký consumer. Trong quy trình thông thường, **client gửi `basic.cancel`** để yêu cầu ngừng nhận message; broker phản hồi **`basic.cancel-ok`**. RabbitMQ còn hỗ trợ mở rộng **consumer cancellation notifications**: broker có thể **chủ động gửi `basic.cancel`** cho consumer mà không phải đợi client yêu cầu.

Client và broker thỏa thuận khả năng nhận thông báo này qua capability **`consumer_cancel_notify`** lúc thiết lập connection. RabbitMQ Java client hiện đại hỗ trợ cơ chế đó, với callback nhận consumer tag bị hủy. Nếu client không hỗ trợ/thỏa thuận, không nên kỳ vọng luôn có sự kiện cancellation chính xác; phải dựa thêm vào kiểm tra tình trạng queue/connection và cơ chế recovery.

### Luồng broker chủ động hủy

```mermaid
sequenceDiagram
    participant C as Java consumer
    participant MQ as RabbitMQ
    participant Q as Queue
    C->>MQ: basic.consume(queue, autoAck=false)
    MQ-->>C: basic.consume-ok(consumerTag)
    MQ-->>C: basic.deliver(message A)
    C->>MQ: basic.ack(A) khi xử lý thành công
    Note over MQ,Q: Queue bị xóa hoặc consumer bị broker hủy
    MQ-->>C: basic.cancel(consumerTag)
    Note over C: CancelCallback / handleCancel được gọi
    Note over C: Không còn delivery mới qua registration này
    C->>C: Ghi nhận cancellation, kiểm tra nguyên nhân
    C->>MQ: basic.consume lại khi queue sẵn sàng
    MQ-->>C: basic.consume-ok(newConsumerTag)
```

Sơ đồ mô tả trường hợp **channel/connection vẫn hoạt động** sau cancellation. Nếu chính channel hoặc connection bị đóng, client có thể chỉ nhận **shutdown notification**, không phải một `basic.cancel` riêng. Không nên thiết kế hệ thống bắt buộc phải nhận cả hai sự kiện theo một thứ tự cố định.

### Ai là người khởi phát?

| Tình huống | Tín hiệu/hành vi phổ biến | Có phải broker-initiated cancel không? |
| --- | --- | --- |
| Ứng dụng gọi `channel.basicCancel(tag)` | Client gửi `basic.cancel`, broker trả `basic.cancel-ok` | **Không**; ứng dụng chủ động |
| RabbitMQ xóa queue đang có consumer | Broker có thể gửi `basic.cancel` cho những consumer còn kết nối | **Có**, khi notification được hỗ trợ |
| Queue trở nên không khả dụng và broker chủ động hủy đăng ký | Có thể có `basic.cancel`, tùy cơ chế queue/phiên bản/sự cố | **Có thể** |
| Channel đóng do `404`, `403`, `406` | Shutdown signal, channel không dùng tiếp | **Không nên coi chỉ là cancel** |
| TCP/heartbeat mất | Connection shutdown, recovery nếu bật | **Không bảo đảm có cancel callback** |
| Consumer stop theo lifecycle Spring | Container hủy đăng ký/đóng channel có kiểm soát | Thường là **client-initiated**, không phải lỗi broker |

RabbitMQ có thể gửi consumer cancellation notification, ví dụ khi **queue bị xóa** hoặc khi một số kiểu **chuyển đổi/failover làm đăng ký không còn hợp lệ**. Tuy nhiên, không phải mọi lần mất queue leader hay thay đổi member quorum queue đều luôn biểu hiện bằng cùng một `basic.cancel`; cơ chế phục hồi và đặc tính của loại queue/phiên bản cần được kiểm thử thực tế.

## 3. Phân biệt `CancelCallback`, `ShutdownListener` và lỗi handler

Với RabbitMQ Java client, ba nhóm sự kiện cần có chiến lược xử lý riêng:

1. **Cancel callback (`CancelCallback`, `Consumer.handleCancel`)**: đăng ký consumer bị broker hủy; connection có thể vẫn sống. Đăng ký mới là thao tác riêng.
2. **Shutdown signal (`ShutdownListener`, `Consumer.handleShutdownSignal`)**: channel/connection chấm dứt; phải phục hồi cấp transport/channel và điều tra reply code/nguyên nhân.
3. **Lỗi trong deliver callback**: consumer có thể vẫn còn đăng ký; nếu message chưa ACK, xử lý retry/nack và lỗi nghiệp vụ theo chính sách. Không tự tạo thêm consumer mỗi khi handler ném exception.

### Ví dụ: callback hủy consumer cơ bản

```java
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

Channel channel = connection.createChannel();
channel.basicQos(20);

DeliverCallback onDelivery = (consumerTag, delivery) -> {
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
    // Gọi handler idempotent và ACK sau khi hoàn tất nghiệp vụ.
    processIdempotently(delivery.getBody());
    channel.basicAck(deliveryTag, false);
};

CancelCallback onCancel = consumerTag -> {
    // Callback này báo registration cũ đã bị hủy bởi broker.
    // KHÔNG block và KHÔNG dùng vòng lặp basicConsume vô hạn ở đây.
    System.err.println("Broker cancelled consumer: " + consumerTag);
    recoveryCoordinator.requestResubscribe(consumerTag);
};

String tag = channel.basicConsume(
        "orders.jobs", false, onDelivery, onCancel);
System.out.println("Subscribed consumer: " + tag);
```

Đây là **mẫu lắp ghép**, chưa phải chương trình hoàn chỉnh: `connection`, `processIdempotently(...)` và `recoveryCoordinator` do ứng dụng cung cấp. Mục đích của đoạn mã là minh họa **vị trí nhận tín hiệu** và **nguyên tắc chuyển xử lý phục hồi ra khỏi callback**.

Không xử lý nghiệp vụ chậm, sleep/backoff dài, chờ DB hoặc gọi vòng lặp AMQP đồng bộ trực tiếp trong `CancelCallback`. Callback thuộc cơ chế dispatch của client; chặn callback có thể gây nghẽn việc xử lý sự kiện khác. Một supervisor/executor riêng nên thực hiện kiểm tra queue, chờ backoff và đăng ký lại.

### `handleCancel` và `handleCancelOk` không giống nhau

Nếu dùng kiểu `DefaultConsumer` của RabbitMQ Java client, có thể override các phương thức như `handleCancel(String consumerTag)` và `handleCancelOk(String consumerTag)` theo phiên bản thư viện:

- **`handleCancel`**: consumer bị **broker chủ động** cancel.
- **`handleCancelOk`**: phản hồi cho yêu cầu **client-initiated `basic.cancel`**.

Khi ứng dụng tự chủ động stop, không nên phản ứng bằng cách lập tức resubscribe vì thấy cancellation: điều đó sẽ tạo vòng lặp **stop → consume lại** và khiến deployment không thể drain.

## 4. Điều gì xảy ra với message đang xử lý khi broker cancel?

Consumer cancellation **không tương đương xác nhận hoàn tất tất cả delivery**. Những delivery đã nhận nhưng chưa ACK cần được xem xét theo trạng thái channel, queue và loại sự cố.

| Trạng thái tại thời điểm cancellation | Cách suy luận an toàn |
| --- | --- |
| Delivery đã được ACK và broker nhận ACK | Thao tác xử lý delivery đã được xác nhận theo semantics consumer acknowledgement |
| Delivery đã xử lý nghiệp vụ nhưng ACK chưa kịp gửi/được broker nhận | Có khả năng **redelivery** nếu queue và channel còn tồn tại; yêu cầu idempotency |
| Delivery còn unacked khi queue bị xóa | Queue có thể không còn để requeue; **không có bảo đảm message được cứu** |
| Delivery đang xử lý và channel vẫn mở | Cần kiểm tra khả năng ACK/NACK hợp lệ, tránh giả định tất cả tag lập tức vô hiệu |
| Channel/connection đóng | Không thể ACK trên channel cũ; delivery chưa hoàn tất có thể được phát lại nếu queue còn và cơ chế cho phép |
| Consumer mới đăng ký vào queue đã được tạo lại cùng tên | Đây là một registration mới; **không tự khôi phục** message đã bị xóa cùng queue cũ |

`deliveryTag` gắn với **channel nơi delivery được nhận**; tag không được dùng để ACK trên channel mới sau reconnect. RabbitMQ có thể đóng channel với lỗi giao thức nếu ACK sai tag. Khi có redelivery, dùng **định danh nghiệp vụ** như `eventId`, `orderId` và transaction/idempotency tại nơi tạo hiệu ứng, không suy luận rằng cờ `redelivered` tự bảo đảm tính duy nhất.

### Publisher confirms khác consumer ACK

- **Publisher confirm** xác nhận broker xử lý publish theo bảo đảm tương ứng; không chứng minh consumer còn đăng ký hoặc đã chạy xong.
- **Consumer ACK** xác nhận delivery từ một queue trên channel đang nhận.
- **Broker-initiated `basic.cancel`** chấm dứt *đăng ký nhận delivery*, không phải publisher confirm NACK và không tự chuyển message sang DLQ.

Nếu ứng dụng nhận notification `basic.cancel` mà vẫn coi số lượng consumer của nó là 1, health check có thể đưa ra kết quả giả. Nếu hệ thống dùng queue durable/quorum để giữ công việc khi consumer offline, queue có thể tồn tại với backlog tăng trong khi phía ứng dụng không còn active consumer.

## 5. Trước khi đăng ký lại, chẩn đoán queue và quyền sở hữu topology

Không phải tất cả trường hợp cancellation đều phù hợp với thao tác `basicConsume(queue)` lặp lại ngay:

| Nguyên nhân | Dấu hiệu quan sát | Hướng phản ứng |
| --- | --- | --- |
| Queue bị xóa bởi deploy/script/operator | Queue không xuất hiện trong vhost; Management/API cho thấy delete | Xác nhận **ai sở hữu queue**, chỉ khai báo lại nếu được ủy quyền và có định nghĩa chuẩn |
| Queue `autoDelete` / `exclusive` mất theo vòng đời | Consumer/connection cuối rời, queue tự bị xóa | Nếu là subscription tạm, tạo **queue mới + bindings + consumer** theo vòng đời phiên |
| Queue/leader không khả dụng tạm thời | Cluster/queue status có sự cố, failover/partition | Backoff, chờ queue sẵn sàng; không tăng consumer vô hạn |
| Sai vhost/queue name | Client dùng vhost khác hoặc tên queue thay đổi | Sửa cấu hình; không thử vô hạn vào tên sai |
| Thiếu permission | `ACCESS_REFUSED`/authz errors | Sửa quyền read/configure; retry nóng không giúp |
| Queue chưa được provision bởi owner | Consumer khởi động trước bootstrap | Đợi readiness/topology; có thể dùng triển khai theo thứ tự |
| Connection/channel đã đóng | Shutdown/recovery events | Khôi phục connection/channel trước; không gọi `basicConsume` trên channel cũ |
| Nhiều instance cùng tranh tài nguyên `exclusive` | `RESOURCE_LOCKED` | Đảm bảo đúng chủ sở hữu connection, không tranh queue exclusive |

### Không tự động sửa topology dùng chung

Nếu `orders.jobs` do một service hạ tầng hoặc job provisioning tạo, consumer nên **kiểm tra sự tồn tại** và cảnh báo owner khi queue bị xóa. Tự `queueDeclare` với sai `durable`, `autoDelete`, `arguments` hoặc queue type có thể tạo một queue **khác hợp đồng**; nếu queue đã tồn tại với thuộc tính không tương thích, broker thường báo **`406 PRECONDITION_FAILED`** và đóng channel.

Ngược lại, nếu consumer thực sự sở hữu một **queue tạm theo phiên** (chẳng hạn subscription từ fanout exchange), quy trình phục hồi hợp lý có thể là **tạo queue mới với tên duy nhất → khai báo binding → basicConsume**. Message được publish vào khoảng giữa hai phiên có thể không có queue đích và không được tự động replay.

### Kiểm tra passive có thể đóng channel

```java
// Chỉ gọi trên channel kiểm tra riêng.
try (Channel probe = connection.createChannel()) {
    probe.queueDeclarePassive("orders.jobs");
    System.out.println("Queue tồn tại tại thời điểm kiểm tra");
} catch (java.io.IOException exception) {
    // 404 NOT_FOUND có thể đóng probe channel; lỗi khác cần xử lý riêng.
    // Không mặc định mọi IOException là queue không tồn tại.
}
```

Vì `queueDeclarePassive` có thể trả **`404 NOT_FOUND` và đóng channel kiểm tra**, dùng **channel mới** cho lần thử tiếp theo. Khi broker vừa xóa queue, một phép passive check thành công/thất bại là ảnh chụp thời điểm: queue có thể bị đổi tiếp ngay sau đó (*time-of-check/time-of-use*). Supervisor phải chịu được race và phân loại reply codes thay vì lấy passive check làm bảo đảm duy nhất.

## 6. Thuật toán đăng ký lại: có kiểm soát, không tạo consumer trùng

Khi broker gửi `basic.cancel`, ứng dụng nên thực hiện **re-subscription** như một quá trình điều phối có trạng thái, thay vì gọi `basicConsume()` liên tiếp trong callback.

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> SUBSCRIBED: basic.consume-ok
    STARTING --> WAITING: Queue chưa sẵn sàng / lỗi tạm thời
    SUBSCRIBED --> CANCELLED: Broker basic.cancel
    SUBSCRIBED --> TRANSPORT_DOWN: Channel hoặc connection đóng
    CANCELLED --> WAITING: Kiểm tra topology và backoff
    WAITING --> STARTING: Đến lượt retry, kết nối khả dụng
    WAITING --> PAUSED: Lỗi quyền / định nghĩa không tương thích
    PAUSED --> WAITING: Operator/config sửa và cho phép thử lại
    TRANSPORT_DOWN --> WAITING: Connection recovery hoàn tất
    SUBSCRIBED --> STOPPING: Ứng dụng chủ động stop
    WAITING --> STOPPING: Ứng dụng chủ động stop
    PAUSED --> STOPPING: Ứng dụng chủ động stop
    STOPPING --> STOPPED: Drain / cancel / close
```

### Những rào chắn quan trọng

1. **Chỉ một supervisor quản lý một registration mong muốn** (hoặc số registration đã được định nghĩa rõ): không để cancel callback, health check và connection recovery đồng thời tạo consumer mới mà không có khóa/generation guard.
2. **Không đăng ký lại khi đang `STOPPING`:** chủ động dừng để deploy không được tạo ra consumer mới.
3. **Mỗi lần thử thất bại có backoff + jitter:** ví dụ tăng từ 1 giây đến 30 giây, nhưng phải phù hợp SLO và báo động khi recovery kéo dài. Đặt deadline hoặc cấp cảnh báo rõ khi vĩnh viễn không thành công.
4. **Phân loại lỗi:** queue chưa được provision có thể phục hồi; `403 ACCESS_REFUSED` hoặc `406 PRECONDITION_FAILED` thường đòi hỏi sửa cấu hình/quyền; lỗi transport phải khôi phục connection trước.
5. **Chỉ tái tạo topology khi có quyền sở hữu:** với queue dùng chung, consumer không được âm thầm tạo queue mới có chính sách khác. Với queue tạm sở hữu riêng, tạo lại cả **exchange/queue/binding** khi được phép.
6. **Quản lý consumer tag và channel theo thế hệ:** callback từ registration cũ không được hủy/ghi đè registration mới.
7. **Xử lý delivery đang chạy:** không đóng channel cũ mù quáng nếu có work chưa ACK mà nghiệp vụ cần graceful drain. Khi bắt buộc đóng, phải chịu được redelivery bằng idempotency.
8. **Giám sát backlog và trạng thái tiêu thụ:** `SUBSCRIBED` mới chỉ có nghĩa consumer đã đăng ký; phải xác minh có thể nhận và ACK khi queue có dữ liệu.

### Luồng phục hồi theo thời gian

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant CB as CancelCallback
    participant R as Recovery supervisor
    participant OPS as Topology owner / SRE
    MQ-->>CB: basic.cancel(tag=consumer-A)
    CB->>R: enqueue Cancelled(generation=A)
    Note over CB: Callback trả về nhanh
    R->>R: Kiểm tra không ở STOPPING, không trùng retry
    R->>MQ: basic.consume(queue)
    MQ-->>R: 404 NOT_FOUND, channel mới đóng
    R->>OPS: Alert: queue missing, owner cần xác minh
    R->>R: Backoff + jitter
    Note over MQ: Queue được provision lại theo cấu hình chuẩn
    R->>MQ: basic.consume(queue) trên channel mới
    MQ-->>R: basic.consume-ok(tag=consumer-B)
    R->>R: Đánh dấu SUBSCRIBED, đo recovery time
```

Sơ đồ cho thấy **sự kiện hủy không tự giải thích nguyên nhân**. Cancel callback có consumer tag, nhưng nguyên nhân gốc cần đối chiếu log broker, trạng thái queue, triển khai hạ tầng và sự kiện cluster. Không nên gán mọi `basic.cancel` thành lỗi network.

## 7. Ví dụ Java client: supervisor đăng ký lại có backoff

Ví dụ sau sử dụng **RabbitMQ Java client** và Java 17+, cho một **queue đã được provision bởi đơn vị sở hữu topology**. Nó minh họa broker cancellation khi **connection đang còn hoạt động**; network recovery sẽ được giải thích riêng ở phần kế tiếp.

Điểm chủ đạo: `CancelCallback` chỉ **gửi tín hiệu** cho một `ScheduledExecutorService` quản lý đăng ký; một `generation` ngăn callback cũ tác động nhầm lên consumer mới; mọi lần `basicConsume` đều dùng **channel mới**, không tái sử dụng channel bị đóng vì lỗi `404`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;
import com.rabbitmq.client.ShutdownSignalException;
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancelAwareConsumer implements AutoCloseable {
    @FunctionalInterface
    public interface Handler {
        void process(byte[] message) throws Exception;
    }

    private final Connection connection;
    private final String queueName;
    private final Handler handler;
    private final ScheduledExecutorService control =
            Executors.newSingleThreadScheduledExecutor();
    private final AtomicBoolean stopping = new AtomicBoolean();

    // Chỉ truy cập những field này từ luồng "control".
    private Channel channel;
    private String consumerTag;
    private long generation;
    private int failures;
    private boolean retryScheduled;

    public CancelAwareConsumer(
            Connection connection, String queueName, Handler handler) {
        this.connection = connection;
        this.queueName = queueName;
        this.handler = handler;
    }

    public void start() {
        control.execute(this::subscribe);
    }

    private void subscribe() {
        if (stopping.get()) return;
        long thisGeneration = ++generation;
        Channel candidate = null;
        try {
            if (!connection.isOpen()) {
                scheduleRetry();
                return;
            }

            candidate = connection.createChannel();
            candidate.basicQos(20);
            Channel deliveriesChannel = candidate;

            DeliverCallback onDelivery = (tag, delivery) ->
                    processDelivery(deliveriesChannel, delivery);

            CancelCallback onCancel = tag -> {
                // Không sleep, khai báo queue hoặc gọi basicConsume ở callback.
                try {
                    control.execute(() -> {
                        if (stopping.get() || thisGeneration != generation) {
                            return; // sự kiện đến trễ của thế hệ cũ
                        }
                        System.err.println("Consumer cancelled: " + tag);
                        closeQuietly(channel);
                        channel = null;
                        consumerTag = null;
                        scheduleRetry();
                    });
                } catch (RejectedExecutionException ignored) {
                    // Supervisor đang dừng: không tạo subscription mới.
                }
            };

            String newTag = candidate.basicConsume(
                    queueName, false, onDelivery, onCancel);
            channel = candidate;
            consumerTag = newTag;
            failures = 0;
            System.out.println("Subscribed " + queueName + " tag=" + newTag);
        } catch (IOException | ShutdownSignalException failure) {
            closeQuietly(candidate);
            channel = null;
            consumerTag = null;
            System.err.println("Subscription failed: " + failure);
            if (isPermanentConfigurationError(failure)) {
                System.err.println("PAUSED: fix auth/topology, alert operator");
                return; // KHÔNG retry vô hạn khi lỗi cố định
            }
            scheduleRetry();
        }
    }

    private void processDelivery(Channel source, Delivery delivery)
            throws IOException {
        long deliveryTag = delivery.getEnvelope().getDeliveryTag();
        try {
            handler.process(delivery.getBody()); // nghiệp vụ phải idempotent
        } catch (Exception problem) {
            System.err.println("Handler failed: " + problem);
            // Chỉ dùng requeue=false nếu queue có DLX/chính sách xử lý lỗi.
            if (source.isOpen()) source.basicNack(deliveryTag, false, false);
            return;
        }
        // ACK ngoài catch xử lý nghiệp vụ: nếu ACK lỗi, kết quả có thể
        // chưa xác định; không thử NACK lại cùng tag một cách mù quáng.
        source.basicAck(deliveryTag, false);
    }

    private void scheduleRetry() {
        if (stopping.get() || retryScheduled) return;
        retryScheduled = true;
        failures = Math.min(failures + 1, 8);
        long backoffMs = Math.min(30_000L, 1_000L << (failures - 1));
        long jitterMs = ThreadLocalRandom.current().nextLong(500);
        control.schedule(() -> {
            retryScheduled = false;
            subscribe();
        }, backoffMs + jitterMs, TimeUnit.MILLISECONDS);
    }

    private static boolean isPermanentConfigurationError(Throwable error) {
        for (Throwable e = error; e != null; e = e.getCause()) {
            if (e instanceof ShutdownSignalException sig
                    && sig.getReason() instanceof AMQP.Channel.Close close) {
                // 403 = ACCESS_REFUSED, 406 = PRECONDITION_FAILED.
                return close.getReplyCode() == 403
                        || close.getReplyCode() == 406;
            }
        }
        return false;
    }

    private static void closeQuietly(Channel ch) {
        if (ch == null) return;
        try {
            if (ch.isOpen()) ch.close();
        } catch (Exception ignored) {
            // Log/metric trong production; không cản đường hồi phục.
        }
    }

    @Override
    public void close() {
        if (!stopping.compareAndSet(false, true)) return;
        CompletableFuture<Void> closed = new CompletableFuture<>();
        try {
            control.execute(() -> {
                try {
                    if (channel != null && channel.isOpen()) {
                        channel.basicCancel(consumerTag);
                    }
                } catch (Exception ignored) {
                    // Channel có thể vừa bị broker đóng.
                } finally {
                    closeQuietly(channel);
                    channel = null;
                    consumerTag = null;
                    closed.complete(null);
                }
            });
            closed.get(5, TimeUnit.SECONDS);
        } catch (Exception stopFailure) {
            System.err.println("Consumer close exceeded deadline: "
                    + stopFailure);
        } finally {
            control.shutdownNow();
            // Connection thuộc đối tượng sở hữu ứng dụng, đóng riêng.
        }
    }
}
```

Sử dụng:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.internal");
factory.setUsername(System.getenv("RABBITMQ_USER"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

Connection conn = factory.newConnection("orders-worker/consumer");
CancelAwareConsumer consumer = new CancelAwareConsumer(
        conn,
        "orders.jobs",
        body -> {
            // Thay bằng service xử lý nghiệp vụ có idempotency và transaction.
            System.out.println("Processing bytes=" + body.length);
        });
consumer.start();

// Trong bước shutdown được điều phối bởi ứng dụng:
consumer.close();
conn.close();
```

### Giới hạn của ví dụ Java

Mã trên tập trung vào **tín hiệu hủy đăng ký và thử lại một cách có kiểm soát**, **chưa** phải một consumer production hoàn chỉnh:

- Nó **không tự tạo queue/binding** khi `404`: queue phải do topology owner provision; nếu không xuất hiện lâu, cần cảnh báo và ngừng retry theo chính sách SLO. `404` là kết quả có thể tạm thời hoặc vĩnh viễn tùy quy trình triển khai.
- `processDelivery` minh họa xử lý **trực tiếp trong callback**. Với nghiệp vụ nặng, cần một executor có giới hạn, kiểm soát in-flight và đóng/mở channel đúng cách; không chia sẻ channel tùy tiện giữa các luồng.
- Việc đóng channel cũ sau cancellation có thể cắt các delivery còn đang xử lý. **Production phải drain outstanding handlers** khi điều kiện cho phép, hoặc đảm bảo idempotency nếu delivery bị phát lại; queue bị xóa có thể khiến message không còn để phát lại.
- `basicNack(..., requeue=false)` chỉ nên dùng khi **DLX/đường xử lý lỗi đã được cấu hình**. Nếu không, message có thể bị loại bỏ. Phân loại lỗi tạm thời/vĩnh viễn và dùng retry có giới hạn thay vì reject mọi lỗi như nhau.
- Đoạn `close()` giả định được gọi từ **luồng lifecycle ngoài supervisor**, không gọi ngay bên trong chính `control` executor; ở ứng dụng thật cần deadline và giám sát trạng thái các handler đang chạy.
- Đoạn mã chưa phục hồi connection sau network failure và không phối hợp với **automatic recovery**. Cần thêm tầng recovery transport hoặc để framework làm phần đó; không chạy hai cơ chế re-register cạnh tranh.
- `Handler` phải có chiến lược **đồng nhất trạng thái nghiệp vụ**: ví dụ kiểm `eventId` bằng unique constraint trước khi ghi hiệu ứng; demo in log không đủ cho exactly-once.

## 8. Automatic recovery của Java client có thay thế broker cancel callback không?

RabbitMQ Java client có cơ chế **automatic connection recovery** và **topology recovery** tùy cấu hình/phiên bản. Khi **mất connection do sự cố**, client có thể tạo kết nối lại, khôi phục channel, queue/binding và đăng ký consumer theo topology mà nó theo dõi.

Nhưng **broker-initiated `basic.cancel` trên connection vẫn mở** là một trường hợp khác: không có transport failure để kích hoạt chu trình tự khôi phục connection. Một consumer bị hủy vẫn cần **ứng dụng hoặc framework** xác định có đăng ký lại hay không.

| Sự kiện | Automatic connection recovery có thể xử lý? | Cần làm gì thêm? |
| --- | --- | --- |
| Mất TCP/heartbeat, connection đóng | Có thể, nếu bật và client còn điều kiện phục hồi | Theo dõi recovery lifecycle, topology và consumer thực tế |
| Broker gửi `basic.cancel`, connection vẫn mở | Không nên trông chờ connection recovery tự khởi động | Supervisor xử lý cancel, đăng ký lại hợp lệ |
| Broker xóa queue đã khai báo trong runtime | Topology recovery **không phải bộ điều khiển liên tục** tự tái tạo mọi tài nguyên xóa ngoài ý muốn | Kiểm tra owner và provision queue/binding |
| Passive declare/consume queue không tồn tại làm channel đóng | Channel cũ không dùng lại | Tạo channel mới sau khi queue sẵn sàng |
| Spring AMQP listener container đang quản lý consumer | Framework có cơ chế khởi động lại theo lifecycle riêng | Ưu tiên chính framework, không thêm loop Java client cạnh tranh |

### Cảnh giác với consumer đăng ký trùng sau reconnect

Nếu ứng dụng vừa:

1. Bật automatic topology recovery của Java client;
2. Tự triển khai một vòng lặp `basicConsume` mỗi khi `ShutdownListener` gọi;
3. Đồng thời có health checker cứ thấy ít delivery là đăng ký tiếp;

thì có nguy cơ **nhiều registration cùng nhận từ một queue**, hoặc ít nhất có những callback/consumer tag khó kiểm soát. Với *competing consumers*, điều này làm tăng concurrency và thay đổi cách phân phối tải ngoài dự kiến.

Chọn **một nơi sở hữu việc khôi phục** cho từng lớp: client/framework phục hồi connection theo cấu hình, một coordinator phụ trách broker cancellation nếu cần, và topology owner quản lý queue/binding. Dùng generation ID, trạng thái `SUBSCRIBED/RECOVERING/STOPPING`, giới hạn retry và metric **actual consumer count** thay vì tạo lại theo cảm giác.

## 9. Spring AMQP: để listener container điều phối phục hồi

Trong Spring Boot/Spring AMQP, các consumer khai báo bằng `@RabbitListener` thường được quản lý bởi **listener container**, chẳng hạn `SimpleMessageListenerContainer` hoặc `DirectMessageListenerContainer`. Container chịu trách nhiệm mở channel, gọi consume, quản lý concurrency và xử lý nhiều tình huống hủy consumer/khởi động lại.

Vì vậy, **không nên** tự lấy channel của container rồi đặt thêm một vòng `basicConsume` tùy ý trong `CancelCallback` hoặc trong bean `@Scheduled`. Làm vậy có thể gây đăng ký trùng, mất khả năng tracking consumer và làm sai lifecycle của Spring.

### 9.1. Một listener bình thường

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderJobListener {
    private final OrderJobService service;

    public OrderJobListener(OrderJobService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "ordersJobListener",
            queues = "orders.jobs",
            containerFactory = "rabbitListenerContainerFactory")
    public void handle(OrderJob event) {
        // Service cần idempotency và transaction nghiệp vụ phù hợp.
        service.processOnce(event.eventId(), event);
    }
}
```

`OrderJob`, `OrderJobService` là các kiểu nghiệp vụ **cần tự khai báo**; ví dụ tập trung vào vòng đời listener. Cấu hình JSON converter, credentials, vhost, TLS và topology phải được bổ sung cho một ứng dụng thật.

Với chế độ `AcknowledgeMode.AUTO` trong Spring AMQP, container thường gửi consumer ACK **sau khi listener hoàn tất bình thường**. Đây **không phải** AMQP `autoAck=true`: khi callback handler vừa nhận delivery, RabbitMQ chưa được xác nhận thành công nếu ứng dụng còn đang xử lý.

### 9.2. Cấu hình container: chờ queue sẵn sàng khi được phép

Một cấu hình minh họa:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderListenerConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(20);
        factory.setMissingQueuesFatal(false);
        return factory;
    }
}
```

Đây là ví dụ cho **`SimpleRabbitListenerContainerFactory`**, không phải mặc định nên áp dụng toàn hệ thống. `missingQueuesFatal=false` có thể cho phép container **không coi việc thiếu queue khi khởi động là lỗi ứng dụng không thể tiếp tục**, trong những workflow có queue được provision chậm hơn. Tùy phiên bản Spring AMQP và cấu hình container, các chu kỳ khai báo lại và restart consumer sẽ có cơ chế retry/log riêng.

**Không dùng `missingQueuesFatal=false` để che một lỗi cấu hình vĩnh viễn.** Nếu queue bị xóa ngoài kế hoạch, ứng dụng có thể tiếp tục chạy trong trạng thái không nhận message; cần metric/cảnh báo và kiểm tra quyền sở hữu topology. Khi câu chuyện nghiệp vụ đòi hỏi queue tồn tại từ trước, **fail-fast** cũng là lựa chọn hợp lý trong triển khai được điều phối chặt.

### 9.3. RabbitAdmin và quyền tự khai báo

Spring AMQP có `RabbitAdmin`/`AmqpAdmin` để khai báo exchange, queue và binding. Khi ứng dụng sở hữu topology, có thể định nghĩa bean:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OwnedOrderTopology {
    @Bean
    DirectExchange jobsExchange() {
        return new DirectExchange("orders.commands", true, false);
    }

    @Bean
    Queue jobsQueue() {
        return new Queue("orders.jobs", true, false, false);
    }

    @Bean
    Binding jobsBinding(Queue jobsQueue, DirectExchange jobsExchange) {
        return BindingBuilder.bind(jobsQueue)
                .to(jobsExchange)
                .with("order.process");
    }
}
```

Khi `RabbitAdmin` tự động khai báo theo cấu hình, topology có thể được **tái tạo trong một số luồng restart/reconnect**. Nhưng sự tồn tại của bean không phải bằng chứng RabbitMQ đã tạo thành công queue. Cần kiểm tra **admin nào** dùng **ConnectionFactory/vhost nào**, quyền `configure`, tình trạng broker và lỗi khi redeclare.

Nếu queue do hạ tầng/nhóm khác quản lý, việc client tự động redeclare một queue **khác thuộc tính** có thể làm sai hợp đồng hoặc gặp `PRECONDITION_FAILED`. Tránh cấp quyền configure quá rộng chỉ để che thiếu định nghĩa topology.

### 9.4. Quan sát container qua `RabbitListenerEndpointRegistry`

Có thể lấy container của một listener theo ID đã khai báo:

```java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;

MessageListenerContainer container =
        registry.getListenerContainer("ordersJobListener");

if (container == null) {
    throw new IllegalStateException("Listener id not registered");
}

boolean running = container.isRunning();
System.out.println("Container running=" + running);
```

`registry` là bean `RabbitListenerEndpointRegistry` được inject vào thành phần quản trị/health check. **`isRunning()` là trạng thái lifecycle của container, không phải bằng chứng đã có đúng số consumer active trên broker**. Để biết ứng dụng thật sự tiêu thụ, kết hợp consumer count trong Management UI/API, Spring container events và thành công nghiệp vụ.

Khi cần chủ động stop/start listener, dùng registry/container lifecycle theo **chủ đích vận hành**, không gọi `start()` lặp lại trong mỗi lần nhận cancel event. Đặc biệt khi ứng dụng đang shutdown, mọi logic recovery phải biết trạng thái **STOPPING** để không đăng ký lại.

### 9.5. Sự kiện Spring AMQP hữu ích

Spring AMQP có các **application events** cho listener container, ví dụ các sự kiện consumer failed/restarted/terminated và channel/concurrency theo phiên bản. SRE có thể gắn listener sự kiện này để xuất metrics và cảnh báo. Tên event và chi tiết payload thay đổi theo Spring AMQP version, nên kiểm tra tài liệu của phiên bản đang dùng thay vì ghi cứng một API không có trong project.

Một số trường hợp ứng dụng nhìn thấy:

- Container cố khởi động consumer nhưng queue chưa tồn tại.
- Consumer đã được broker cancel.
- Channel của consumer đóng vì giao thức, quyền hoặc acknowledgement timeout.
- Connection khôi phục rồi container đăng ký consumer trở lại.

Không gom tất cả thành một metric `connection_error`. Cần phân biệt **consumer cancel**, **consumer startup failure**, **connection down** và **handler processing failure**.

## 10. Đăng ký lại queue tạm, queue durable và quorum queue

Điều kiện phục hồi phụ thuộc loại queue và cách quản lý vòng đời:

| Loại queue | Đặc điểm vòng đời | Phục hồi sau consumer cancel |
| --- | --- | --- |
| **Classic durable** do owner quản lý | Queue có thể giữ backlog khi consumer offline | Chờ queue/topology sẵn sàng, đăng ký consumer mới; không xóa backlog để sửa lỗi |
| **Classic non-durable/auto-delete** | Có thể bị xóa khi consumer cuối rời đi sau khi từng có consumer | Tái tạo queue/binding nếu thuộc sở hữu phiên; chấp nhận giới hạn về message trong khoảng gián đoạn |
| **Exclusive queue** | Gắn với connection khai báo; bị xóa khi connection đó kết thúc | Khi connection mới, tạo queue tạm mới (thường server-named) và bind lại |
| **Quorum queue** | Durable, replicated, có leader/members; không dùng exclusive/auto-delete như classic tạm | Kiểm tra quorum availability, leader/follower và consumer registration; không giả định mỗi failover luôn phát `basic.cancel` |
| **Single active consumer** trên queue hỗ trợ | Chỉ một consumer được chọn active, còn các đăng ký khác có thể chờ | Kiểm tra active status và failover; không tạo thêm consumer vì thấy một standby không nhận message |

### Queue tạm: tên server-named và binding lại

Với subscription tạm riêng theo connection, sử dụng queue do broker đặt tên và nhận tên từ kết quả khai báo:

```java
String queue = channel.queueDeclare(
        "",       // broker sinh tên
        false,    // durable
        true,     // exclusive
        true,     // autoDelete
        null
).getQueue();

channel.queueBind(queue, "events.broadcast", "");
channel.basicConsume(queue, false, deliverCallback, cancelCallback);
```

Ví dụ giả định exchange `events.broadcast` đã tồn tại và có type phù hợp. Sau khi **connection khai báo exclusive queue đóng**, không cố đăng ký lại consumer vào **tên queue cũ** trên connection mới. Hãy **khai báo queue mới**, bind lại và nhận consumer tag mới. Điều này giữ đúng vòng đời của queue tạm; message được publish khi không có queue đã bind có thể không được chuyển cho subscriber vắng mặt.

### Quorum queue: consumer cancel không đồng nghĩa queue phải được tạo lại

Với quorum queue, khi cluster mất leader/quorum hoặc đang phục hồi, hành vi nhận message và kết quả ACK có thể bị gián đoạn. Đừng tự `queueDelete`/redeclare để “sửa” tình trạng consumer không active: thao tác xóa queue durable có thể mất dữ liệu và phá replication. Cần xem **trạng thái quorum, node đang không sẵn sàng, connectivity và consumer cancel/shutdown logs**, rồi để hệ thống phục hồi đúng quy trình.

Nếu nhiều replica consumer cùng subscribe một quorum queue, chúng thường là **competing consumers** (trừ cấu hình như single active consumer). Mỗi delivery chưa ACK có thể được giao lại cho một consumer khác khi lỗi; cần idempotency và prefetch phù hợp, không suy ra “thêm consumer” sẽ khắc phục thiếu quorum.

## 11. ACK, retry và dead-letter khi subscription bị gián đoạn

Chính sách acknowledgement quyết định cách xử lý những delivery đã đến consumer trước khi bị hủy.

### 11.1. Manual ACK trong Java client

Khi dùng `autoAck=false`:

1. Consumer nhận delivery và lưu `deliveryTag` tương ứng với **channel nguồn**.
2. Chạy transaction nghiệp vụ hoặc idempotency check.
3. Chỉ gọi `basicAck(deliveryTag, false)` khi xử lý thành công theo hợp đồng.
4. Khi xử lý lỗi, quyết định **retry có giới hạn**, **dead-letter**, hoặc trạng thái lỗi vĩnh viễn; không requeue vô hạn gây vòng lặp nóng.
5. Nếu channel đã đóng trước ACK, không gọi ACK trên channel khác với tag cũ. Nếu queue còn message, broker có thể redeliver; consumer mới xử lý idempotent.

```mermaid
flowchart TD
    D[Delivery trên channel C1] --> P{Xử lý nghiệp vụ?}
    P -->|Thành công| A[basic.ack trên C1]
    P -->|Lỗi tạm thời| R[Retry có giới hạn, backoff]
    P -->|Lỗi không thể xử lý| L[Reject/Nack không requeue theo DLX policy]
    D --> X{Broker cancel / channel close?}
    X -->|C1 còn mở| K[Xác định kết quả xử lý và ACK/NACK hợp lệ]
    X -->|C1 đóng| U[Không ACK bằng channel mới]
    U --> I[Kiểm tra redelivery và idempotency]
```

**`basic.cancel` không phải `basic.nack`.** Broker cancel chỉ hủy đăng ký, còn kết quả xử lý delivery và DLX/retry phụ thuộc state queue/channel và những ACK/NACK/reject/TTL hoặc policy đã thực sự xảy ra.

### 11.2. Tránh retry nóng

Mẫu nguy hiểm:

```text
Consumer bị cancel
    -> basic.consume lại ngay
    -> queue chưa tồn tại, 404, channel đóng
    -> mở channel mới ngay
    -> lặp hàng nghìn lần mỗi phút
```

Vòng lặp này tạo connection/channel churn, log noise và tải bổ sung cho broker trong thời điểm cluster có thể đang gặp sự cố. Sử dụng **backoff tăng dần, jitter, giới hạn lần thử hoặc cảnh báo**, rồi chỉ tiếp tục khi điều kiện phục hồi hợp lệ.

Tương tự, nếu một message luôn làm handler thất bại, việc `basicNack(requeue=true)` lập tức cũng có thể gây vòng lặp. Cần chính sách retry/dead-letter riêng, không nhầm **retry đăng ký consumer** với **retry xử lý message**.

### 11.3. Tránh lỗi xử lý trùng xuyên lần đăng ký

Giả sử handler đã ghi trạng thái `PAID` cho đơn hàng rồi connection mất trước ACK. Consumer mới có thể nhận lại delivery của cùng sự kiện:

```text
Lần 1: eventId=evt-42 -> update DB thành công -> mất channel trước ACK
Lần 2: eventId=evt-42 -> redelivery -> kiểm tra eventId đã xử lý -> không làm lại
```

Một thiết kế phù hợp có thể lưu `eventId` đã xử lý trong **cùng database transaction** với hiệu ứng nghiệp vụ, dùng unique constraint hoặc một bản ghi trạng thái. Với tác vụ có external API (gửi email, trừ tiền), cần idempotency key ở hệ thống đích hoặc cơ chế điều phối/đối soát riêng; không coi RabbitMQ delivery tag là khóa idempotency.

## 12. Runbook chẩn đoán khi consumer đột ngột dừng nhận

Khi một dịch vụ báo không còn nhận message, đừng khởi động lại pod liên tục trước khi xác định **consumer bị hủy**, **queue trống**, **channel đã đóng**, **connection mất** hay **downstream đang xử lý chậm**.

### Bước 1 — Ghi nhận dấu hiệu và phạm vi

Thu thập:

- Thời điểm cuối cùng nhận `basic.deliver` và ACK thành công.
- Tên service/pod/instance, vhost, queue, consumer tag và client-provided connection name.
- Có log `CancelCallback`, `handleCancel`, `ShutdownSignalException`, `ConsumerCancelledException` hoặc lỗi Spring listener container không?
- Kết quả gần nhất của `basic.consume-ok` và số consumer mà ứng dụng kỳ vọng.
- Số `messages_ready`, `messages_unacknowledged`, `deliver`/`ack` rates và tình trạng các queue liên quan.
- Thay đổi gần nhất về deploy, quyền, queue declaration/policy và tình trạng cluster.

**Một queue `ready=0` không nói rằng consumer còn active**; cũng có thể publisher đã ngừng gửi hoặc binding bị thiếu. Ngược lại, `ready` tăng và `consumers=0` thường cho thấy chưa có ai đang lấy việc từ queue đó, nhưng nguyên nhân cần xác minh qua log/cấu hình.

### Bước 2 — Kiểm tra RabbitMQ Management UI

Trong **RabbitMQ Management**, chọn đúng vhost rồi kiểm tra **Queues and Streams**:

1. Queue có tồn tại không, type/arguments có đúng hợp đồng không?
2. Queue có bao nhiêu consumer, consumer tags, ack mode, prefetch và active status?
3. Message ready/unacked có tăng không, queue có đang không khả dụng không?
4. Connection/channel của service có tồn tại và hoạt động không?
5. Trong cluster, các node/members/leader và cảnh báo memory/disk có vấn đề gì?

Nếu ứng dụng cho biết `SUBSCRIBED` nhưng Management ghi **`consumers=0`**, cần xác minh lại trạng thái nội bộ và điều kiện khôi phục. Nếu dùng **single active consumer**, việc một consumer standby không nhận delivery **không tự động chứng minh bị hủy**; phải xem active status, số registration và queue state.

### Bước 3 — Kiểm tra bằng CLI

Các lệnh đọc trạng thái minh họa trên môi trường có quyền:

```bash
# Các consumer thực sự được RabbitMQ ghi nhận trong vhost.
rabbitmqctl list_consumers -p /orders

# Backlog và lượng consumer của queue.
rabbitmqctl list_queues -p /orders \
  name consumers messages_ready messages_unacknowledged

# Tình trạng connection và channel theo phiên bản RabbitMQ.
rabbitmqctl list_connections name user vhost state
rabbitmqctl list_channels connection name number consumer_count

# Kiểm tra trạng thái broker và cảnh báo tài nguyên.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
```

Dấu `\` nối dòng theo shell POSIX. Trong PowerShell, đặt mỗi lệnh trên **một dòng**. Tên các cột CLI và chi tiết từng lệnh có thể khác theo phiên bản RabbitMQ; đối chiếu `rabbitmqctl help` của bản đang vận hành.

**Cẩn thận:** số consumer trên CLI không cho biết **vì sao** một consumer trước đây biến mất. Phải ghép timeline với log broker, sự kiện Kubernetes và application logs. Trong cluster, kiểm tra các node liên quan thay vì chỉ tin một node mà publisher/consumer kết nối tới.

### Bước 4 — Management HTTP API

Khi Management Plugin đã bật và tài khoản có quyền thích hợp:

```http
GET /api/queues/%2Forders/orders.jobs
GET /api/consumers/%2Forders
GET /api/connections
```

`%2Forders` là vhost `/orders` đã được URL-encode. Hệ thống production cần xử lý auth, TLS, masking secret và URL encoding đúng. API có thể trả thông tin consumer, queue, channel, connection và các trạng thái liên quan; đừng xây logic phụ thuộc vào một trường không được phiên bản đang chạy hỗ trợ.

### Bước 5 — Phân loại và phản ứng

| Dấu hiệu | Kết luận sơ bộ | Hành động được ưu tiên |
| --- | --- | --- |
| `CancelCallback` nhận tag; connection/channel vẫn mở | Broker chủ động hủy registration | Supervisor kiểm tra queue và thử subscribe theo backoff |
| Queue không tồn tại; passive/consume báo `404` | Missing topology | Gọi đúng topology owner; dùng channel mới sau lỗi |
| `403 ACCESS_REFUSED` hoặc authentication failure | Thiếu quyền / credential | Sửa quyền, không retry nóng |
| `406 PRECONDITION_FAILED` khi redeclare | Khai báo queue khác thuộc tính | So sánh contract, không xóa queue để che lỗi |
| `405 RESOURCE_LOCKED` | Queue exclusive đang bị giữ bởi connection khác | Chờ owner cũ giải phóng hoặc dùng đúng mô hình queue tạm |
| Connection bị đóng, heartbeat timeout | Transport down | Chờ/điều phối connection recovery trước khi đăng ký consumer |
| Consumer vẫn registered nhưng unacked tăng | Xử lý downstream chậm, prefetch hoặc handler bị kẹt | Xem database/API dependency, timeout, concurrency và ACK |
| Broker/cluster mất leader hoặc thiếu quorum | Queue chưa đủ sẵn sàng | Phục hồi cluster, không tự xóa quorum queue |
| `consumers>0`, `ready>0` nhưng không ai nhận | Có thể prefetch, single active consumer, flow control hoặc handler kẹt | Xem consumer activity, channel và prefetch |

### Bước 6 — Xác minh phục hồi

Sau khi subscribe thành công:

1. Ghi lại **consumer tag mới**, queue/vhost, channel và generation.
2. Đối chiếu số consumer mong đợi với Management/CLI.
3. Xác nhận **message thực sự được deliver và ACK**, không chỉ `basic.consume-ok`.
4. Theo dõi backlog/tuổi message giảm, retry/DLQ không tăng bất thường.
5. Kiểm tra có hai registration trùng do cả framework và custom supervisor cùng recovery hay không.
6. Nếu trước đó queue bị xóa, **đối soát message bị ảnh hưởng** từ nguồn nghiệp vụ/outbox; chỉ tái tạo queue không làm message cũ quay trở lại.

## 13. Metric và health check cho consumer cancellation

Giám sát cần tách **trạng thái registration** khỏi **khả năng xử lý nghiệp vụ**:

| Metric/trạng thái | Giải thích | Cảnh báo gợi ý |
| --- | --- | --- |
| `consumer_cancel_total{queue}` | Số broker-initiated cancellation ứng dụng quan sát được | Bất kỳ tăng đột ngột nào ở queue quan trọng |
| `consumer_resubscribe_attempt_total` | Số lần thử đăng ký lại | Tăng nhanh, lặp dài dù không thành công |
| `consumer_resubscribe_success_total` | Số lần `basic.consume-ok` sau recovery | Không tăng trong khi attempts tiếp tục |
| `consumer_recovery_duration_seconds` | Thời gian từ cancel tới registration hoạt động lại | Vượt SLO hoặc p95/p99 tăng |
| `consumer_registered` | Trạng thái registration theo supervisor/framework | Bằng 0 trong khi queue được kỳ vọng online |
| `consumer_expected_count` vs `actual_count` | Chênh lệch concurrency thực tế | Ít hơn/ nhiều hơn mục tiêu sau thời gian ổn định |
| `rabbitmq_queue_messages_ready` | Backlog chưa deliver | Tăng khi consumer mất hoặc throughput không đủ |
| `rabbitmq_queue_messages_unacked` | Delivery chưa ACK | Tăng do handler chậm hoặc prefetch quá cao |
| `consumer_ack_rate` và error count | Tốc độ hoàn tất và lỗi xử lý | Giảm mạnh sau cancel/recovery |
| `queue_missing`, `queue_unavailable` | Topology/cluster sẵn sàng hay chưa | Phân biệt sự cố broker và ứng dụng |

Không nên đo thời gian kể từ lần cuối nhận message rồi tự coi consumer đã bị cancel: queue có thể **hợp lệ nhưng rỗng** trong nhiều giờ. Dùng trạng thái đăng ký, queue presence, heartbeat của ứng dụng và kiểm tra các sự kiện thực tế. Với queue có traffic đều, có thể bổ sung cảnh báo theo throughput và message age.

### Health check có ý nghĩa

- **Liveness:** tiến trình có còn chạy và supervisor có còn có khả năng xử lý event? Không nên restart container liên tục chỉ vì queue tạm đang failover.
- **Readiness:** ứng dụng có đủ khả năng thực hiện nhiệm vụ yêu cầu hay không? Với một worker chỉ có một nhiệm vụ consume, queue missing kéo dài có thể khiến readiness fail và tạo cảnh báo. Với ứng dụng có nhiều chức năng, cần phản ánh mức độ suy giảm phù hợp.
- **Business readiness:** công việc đang hoàn thành theo SLO không? Một `SUBSCRIBED` có thể đúng nhưng handler luôn lỗi/không ACK.

Nếu một automation dùng readiness fail để restart pod trong lúc broker đang thiếu quorum, hãy tránh tạo **restart storm**. Cần giới hạn retry/backoff, quan sát queue/cluster và cơ chế can thiệp thủ công khi lỗi kéo dài.

### Log hữu ích nhưng không tiết lộ dữ liệu nhạy cảm

```text
WARN consumer-cancel queue=orders.jobs vhost=/orders
     consumerTag=ctag-82 generation=7 connection=orders-worker-03
INFO consumer-retry-scheduled queue=orders.jobs attempt=1 delayMs=1180
WARN consumer-subscribe-failed queue=orders.jobs replyCode=404
     cause=queue-not-found attempt=2
INFO consumer-resubscribed queue=orders.jobs
     oldGeneration=7 newGeneration=10 consumerTag=ctag-96
INFO consumer-recovery-ok queue=orders.jobs durationMs=12600
```

Các giá trị ở đây là **minh họa**. Đừng tự điền `cause=queue-not-found` chỉ từ cancel callback; nhãn nguyên nhân phải dựa trên **bằng chứng đã phân loại**, ví dụ exception `404` hoặc kết quả kiểm tra topology. Không ghi body message, mật khẩu, token hoặc dữ liệu cá nhân vào log cancellation.

## 14. Giới hạn tải, bảo mật và rủi ro khi tự phục hồi

Một hệ thống recovery tưởng như vô hại có thể gây tải lớn nếu hàng trăm pod cùng retry. Với một queue bị xóa, mỗi pod liên tục mở channel, nhận `404`, log lỗi và lập tức thử lại làm tăng áp lực trên node RabbitMQ vốn đang gặp sự cố.

### Chặn vòng lặp tải cao

- **Exponential backoff + jitter** để tránh các pod retry cùng thời điểm.
- **Giới hạn tốc độ và số lần retry**; sau thời gian dài phải báo `DEGRADED/PAUSED` và cảnh báo.
- **Không mở kết nối mới cho mỗi lần thử** khi connection vẫn khỏe; tạo channel mới khi cần nhưng giới hạn số channel/churn.
- **Không thêm consumer vô hạn** để “bù” số message chưa xử lý; số consumer phải phù hợp concurrency và năng lực downstream.
- **Chỉ bật ACK sau nghiệp vụ thành công**; điều chỉnh prefetch phù hợp, tránh giữ nhiều delivery unacked khi recovery.
- **Không cố xóa/purge queue** để qua lỗi `406` hoặc thiếu leader; đây là cách dễ mất dữ liệu.

### Phân quyền tối thiểu

Consumer cần quyền **read** trên queue, quyền liên quan tới connection/vhost, và chỉ cần quyền **configure** khi nó thực sự sở hữu việc khai báo topology. Tách tài khoản provision topology khỏi tài khoản xử lý message nếu phù hợp. Dùng TLS, quản lý secret và vhost tách môi trường; không coi queue name/consumer tag là thông tin xác thực.

### Cluster và single active consumer

Với quorum queue, xem trạng thái **leader và members**; thiếu quorum có thể làm queue không hoạt động bình thường. Với **single active consumer**, một hoặc nhiều consumer đăng ký làm standby có thể không nhận delivery dù không bị cancel. Do đó, khi thiết kế metric, phân biệt:

1. **Registered consumer count**: số consumer được broker biết.
2. **Active consumer**: consumer đang được phép nhận theo chế độ queue (nếu có).
3. **Processing concurrency**: số handler đang thực hiện công việc.

Không bật thêm nhiều consumer chỉ vì số `deliver` của một standby bằng 0. Ngược lại, khi broker thật sự gửi `basic.cancel`, cần biết consumer tag nào đã bị hủy và trạng thái expected registration còn phải được phục hồi hay không.

## 15. Bài thực hành trên broker thử nghiệm

**Mục tiêu:** quan sát đúng sự khác nhau giữa *broker-initiated cancellation*, *client-initiated cancellation*, channel shutdown và reconnect; xây một cơ chế đăng ký lại không gây vòng lặp.

Chuẩn bị RabbitMQ **development/test** hoặc vhost riêng, RabbitMQ Management UI, user có quyền phù hợp, Java client/Spring AMQP và một queue test không chứa message nghiệp vụ. **Không xóa queue production hoặc thử làm mất quorum trên cluster thật.**

### Bài 1 — Broker xóa queue đang có consumer

1. Khai báo một queue thử `lab.consume.cancel`, ví dụ classic queue durable với cấu hình được phép xóa trong lab.
2. Mở một consumer bằng `basicConsume(..., CancelCallback)`; giữ connection và channel hoạt động.
3. Kiểm tra consumer tag và `consumers=1` trên Management UI.
4. Từ một **channel/admin test khác**, xóa **đúng queue thử** khi consumer vẫn đang đăng ký.
5. Quan sát callback `basic.cancel` từ broker (khi client đã thỏa thuận `consumer_cancel_notify`).
6. Kiểm tra **connection có thể vẫn open** dù consumer tag cũ không còn nhận delivery; queue đã không còn.
7. Để supervisor thử subscribe lại; ghi nhận `404`, channel vừa thử đóng và thời gian backoff.
8. Provision lại queue theo **đúng thuộc tính/binding ban đầu** trong lab; xác nhận supervisor subscribe thành công và nhận message mới.

**Tiêu chí đạt:** không coi callback hủy consumer là lỗi TCP; không gọi `basicConsume` vô hạn; không báo `SUBSCRIBED` trước khi nhận `consume-ok`.

### Bài 2 — Client chủ động hủy consumer

1. Tạo một queue test và đăng ký consumer, lưu `consumerTag`.
2. Gọi `channel.basicCancel(consumerTag)` từ ứng dụng.
3. Phân biệt luồng client gửi `basic.cancel`/nhận `basic.cancel-ok` với broker gửi hủy đăng ký chủ động.
4. Đặt trạng thái `STOPPING` trước khi cancel.
5. Kiểm tra supervisor **không đăng ký lại** trong quá trình ứng dụng dừng.

**Tiêu chí đạt:** shutdown không tạo chuỗi stop → resubscribe → stop và không giữ lại consumer mồ côi.

### Bài 3 — Mất connection và auto recovery

1. Bật/kiểm tra cấu hình automatic recovery của Java client trong lab.
2. Mô phỏng mất kết nối có kiểm soát với broker test.
3. Ghi nhận connection shutdown/recovery callbacks, không giả định luôn nhận `CancelCallback`.
4. Quan sát consumer tag, channel, số consumer sau khi connection phục hồi.
5. Tắt vòng recovery tự viết (nếu trùng với framework), xác minh không có hai registration không chủ đích.

**Tiêu chí đạt:** không nhầm **connection recovery** với **broker cancellation**, không dùng delivery tag cũ để ACK sau reconnect.

### Bài 4 — Queue exclusive hoặc auto-delete

1. Khai báo **server-named exclusive, auto-delete queue** trên connection test.
2. Bind vào fanout exchange test, đăng ký consumer.
3. Đóng connection sở hữu queue; xác minh queue bị xóa theo vòng đời exclusive.
4. Mở connection mới, khai báo **queue mới và binding mới**, rồi consume; không trông chờ tên queue cũ vẫn hợp lệ.
5. Publish trước và sau khi tạo binding mới; ghi nhận những message không có queue đích theo chính sách exchange.

**Tiêu chí đạt:** biết rằng **đăng ký lại consumer không tự khôi phục backlog đã mất do queue bị xóa**.

### Bài 5 — Lỗi quyền và topology không tương thích

1. Trong vhost lab, thử consume bằng user **không có quyền read** phù hợp.
2. Quan sát phản hồi/exception tương ứng và trạng thái channel.
3. Thử redeclare queue cùng tên nhưng có thuộc tính khác với queue đang tồn tại, quan sát `PRECONDITION_FAILED` khi có.
4. Kiểm tra supervisor chuyển `PAUSED` hoặc cảnh báo cần sửa cấu hình, không retry nóng.
5. Sửa quyền hoặc cấu hình ở lab, rồi cho phép đăng ký lại có kiểm soát.

**Tiêu chí đạt:** không gộp lỗi `403`/`406` thành “broker đang chậm nên cứ thử lại”.

### Bài 6 — Delivery đã xử lý nhưng chưa ACK

1. Tạo consumer manual ACK và publish một message có `eventId` cố định.
2. Cho handler ghi hiệu ứng nghiệp vụ vào database thử nghiệm nhưng cố ý làm channel mất trước ACK.
3. Đăng ký consumer mới; quan sát redelivery nếu queue vẫn tồn tại và điều kiện redelivery phù hợp.
4. Áp dụng unique constraint/idempotency để không thực hiện hiệu ứng lần hai.
5. So sánh với tình huống **queue thật sự bị xóa**: message cũ không tự được phục hồi bằng cách declare lại tên queue.

**Tiêu chí đạt:** hiểu mối quan hệ giữa consumer cancel, channel shutdown, ACK và idempotency.

### Bài 7 — Spring AMQP tự phục hồi

1. Tạo Spring Boot test application với `@RabbitListener(id="ordersJobListener", queues="lab.spring.jobs")`.
2. Theo dõi `RabbitListenerEndpointRegistry`, log listener container và RabbitMQ Management.
3. Xóa queue thử từ broker test, quan sát container xử lý thiếu queue.
4. Provision queue/binding lại; xác nhận container đã đăng ký và nhận message theo phiên bản Spring AMQP đang dùng.
5. Thử cấu hình `missingQueuesFatal` phù hợp với yêu cầu; không chủ động `basicConsume` thêm bên ngoài.

**Tiêu chí đạt:** framework là **chủ sở hữu của consumer lifecycle**; có cảnh báo khi container đang `running` nhưng queue thực tế chưa có consumer phù hợp.

## 16. Tình huống điển hình: worker xử lý đơn hàng bỗng ngừng nhận

Một hệ thống dùng `orders.commands` (direct exchange) route `order.process` tới queue durable `orders.jobs`. Có ba replica `orders-worker`; mỗi replica định đăng ký một consumer manual ACK với prefetch 20.

### Diễn biến

```text
09:00  Cả 3 worker đang nhận và ACK message.
09:05  Script triển khai xóa nhầm queue orders.jobs.
09:05  RabbitMQ phát broker-initiated basic.cancel tới các connection hỗ trợ.
09:05  TCP connection vẫn mở; ba callback chỉ ghi log "cancelled".
09:07  Publisher tiếp tục gửi tới exchange nhưng thiếu queue đích.
09:10  Hệ thống báo không có worker xử lý, trong khi cả 3 pod vẫn "Running".
09:12  Topology owner khôi phục queue + binding theo cấu hình chuẩn.
09:13  Recovery supervisor đăng ký lại, consumer count trở về 3.
```

### Vì sao service có thể báo khỏe giả?

Nếu health check chỉ dùng HTTP process `/health` và `connection.isOpen()`, cả ba pod vẫn có thể báo healthy. Đó là **liveness**, không chứng minh queue còn tồn tại hoặc consumer còn đăng ký. Khi queue bị xóa, những message đang lưu trong queue có thể đã mất; những message publish sau đó có thể không được route, tùy publisher mandatory/alternate exchange.

### Cách phản ứng đúng

1. Xác minh **queue không tồn tại**, tìm log/sự kiện xóa và đóng băng thay đổi topology ngoài kế hoạch.
2. Kiểm tra publisher **mandatory returns**, alternate exchange, confirms và các bản ghi outbox để ước lượng event bị ảnh hưởng.
3. Topology owner tạo lại queue và binding **đúng type/durability/arguments**, không tự thay bằng một queue khác hợp đồng.
4. Các worker đăng ký lại với backoff, consumer count về mục tiêu **3**, không tạo 6 hoặc 9 consumer vì nhiều callback cùng kích hoạt.
5. Kiểm thử một message mới với `eventId` và ACK end-to-end.
6. Đối soát các công việc đã mất route hoặc đã nằm trong queue bị xóa từ **database/outbox/source of truth**; không giả định `queueDeclare` sẽ tái tạo message cũ.
7. Bổ sung bảo vệ quyền xóa queue, alert queue missing, CI kiểm tra topology và runbook triển khai.

**Bài học:** phục hồi đăng ký consumer chỉ xử lý **khả năng nhận message từ thời điểm phục hồi trở đi**. Bảo đảm nghiệp vụ không mất việc cần cả publisher confirms/returns, outbox, queue durability phù hợp, acknowledgement và đối soát.

## 17. Những sai lầm cần tránh

| Sai lầm | Tác hại | Cách đúng |
| --- | --- | --- |
| Thấy connection mở nên kết luận consumer active | Consumer có thể đã bị broker hủy | Theo dõi registration, cancel callback và consumer count trên broker |
| Ngay trong `CancelCallback`, gọi `basicConsume` vô hạn | Callback bị chặn, channel churn, tải broker tăng | Chuyển phục hồi sang supervisor với backoff |
| Tái sử dụng channel đã bị `404` đóng | Lỗi liên tiếp và không thể đăng ký thành công | Tạo **channel mới** cho lần thử |
| Mọi cancellation đều bị xem là lỗi mạng | Chẩn đoán sai queue bị xóa hoặc leader không sẵn sàng | Phân loại cancel, shutdown và processing failure |
| Tự redeclare mọi queue dùng chung | Có thể tạo topology sai, xung đột `406`, vi phạm ownership | Chỉ owner khai báo lại đúng contract |
| Retry `403`/`406` từng mili giây | Không sửa được quyền hoặc cấu hình, gây log flood | Chuyển PAUSED/alert, sửa nguyên nhân |
| Spring listener container và custom loop cùng phục hồi | Tạo consumer trùng và phá quản lý concurrency | Một owner điều phối consumer lifecycle |
| Đăng ký lại vào tên exclusive queue cũ | Connection mới không còn quyền hoặc queue đã biến mất | Tạo queue tạm mới và bind lại khi cần |
| Cho rằng cancel tự NACK tất cả in-flight | Sai trạng thái message và nghiệp vụ | Theo dõi ACK, channel và khả năng redelivery |
| ACK deliveryTag cũ trên channel mới | Lỗi protocol, có thể đóng channel mới | ACK chỉ trên channel nhận delivery |
| Cho rằng queue được tạo lại có message cũ | Có thể mất message cùng queue bị xóa | Outbox/reconciliation, không dùng delete để recovery |
| Chỉ đo listener `isRunning()` | Container có thể chạy nhưng consumer chưa được đăng ký | Kết hợp queue presence, actual consumer count, ACK rate |
| Tăng prefetch vô hạn sau recovery | Memory/unacked tăng, downstream quá tải | Kiểm soát concurrency và prefetch theo capacity |
| Đóng/kill liên tục Pod khi broker lỗi | Restart storm và giảm khả năng chẩn đoán | Backoff, alert và vận hành broker/cluster trước |

## 18. Câu hỏi ôn tập và bài tập thiết kế

1. Khi RabbitMQ gửi **broker-initiated `basic.cancel`**, connection có bắt buộc đóng không? Tại sao chỉ dùng `connection.isOpen()` là không đủ?
2. Phân biệt **`handleCancel`**, **`handleCancelOk`** và **`handleShutdownSignal`** trong RabbitMQ Java client.
3. Khi consume queue không tồn tại dẫn tới `404`, có thể gọi `basicConsume` tiếp trên cùng channel không? Vì sao?
4. Một ứng dụng có Java client automatic recovery và đồng thời tự chạy vòng loop đăng ký lại consumer. Rủi ro là gì?
5. Nếu một queue exclusive theo phiên bị xóa khi connection chết, nên tạo lại **tên cũ** hay tạo queue mới? Cần khôi phục thêm những thành phần topology nào?
6. Hai delivery chưa ACK bị mất channel sau khi handler đã commit database. Làm sao tránh cập nhật nghiệp vụ lần nữa khi redelivery?
7. Một Spring `@RabbitListener` container đang `isRunning()`, nhưng RabbitMQ Management báo `consumers=0`. Hãy nêu ít nhất ba nguyên nhân cần kiểm tra.
8. Một quorum queue thiếu quorum và ứng dụng không nhận message. Vì sao xóa rồi tạo queue mới là cách chữa sai? Cần quan sát gì trước?
9. Nếu queue bị xóa và tạo lại cùng tên, những message đang lưu trước khi xóa có trở lại không? Cách đối soát nào phù hợp?
10. Hãy thiết kế alert khi **consumer recovery time** vượt 30 giây nhưng tránh báo giả khi queue dự kiến không có traffic.

**Gợi ý:** (1) không, registration khác connection; (2) broker cancel/client cancel-ok/shutdown; (3) không, channel đã đóng; (4) duplicate registrations/race; (5) queue mới + bindings; (6) event ID và idempotent transaction; (7) queue missing, permission, failed startup/recovery, vhost sai; (8) cần phục hồi leader/members/quorum; (9) không, dùng outbox/source of truth; (10) đo cancel timestamp → consume-ok và actual consumer count, không đo khoảng trống giữa hai message.

## 19. Checklist trước khi đưa cơ chế đăng ký lại vào production

| Câu hỏi | Kỳ vọng |
| --- | --- |
| Client có nhận/quan sát broker-initiated cancellation? | Có `CancelCallback`/listener tương đương khi được hỗ trợ |
| Đã phân biệt broker cancel, client cancel, channel/connection shutdown? | Có trạng thái và log riêng |
| Mỗi consumer có một lifecycle owner rõ ràng? | Có, không chồng custom loop và framework recovery |
| Có bảo vệ `STOPPING` và callback thế hệ cũ? | Có, không đăng ký lại trong shutdown |
| Có backoff/jitter và cảnh báo khi retry kéo dài? | Có, không gây reconnect/channel storm |
| Đã phân loại `404`, `403`, `405`, `406` và mất connection? | Có chính sách phục hồi hoặc tạm dừng phù hợp |
| Có quy định ai được tạo lại queue/binding? | Có, dựa trên ownership và quyền tối thiểu |
| Queue tạm, exclusive và durable/quorum có quy trình riêng? | Có, không áp dụng cùng một cách redeclare |
| Có xử lý delivery in-flight và idempotency? | Có, không ACK sai channel/delivery tag |
| Có giám sát actual consumer count, ACK và backlog? | Có, không chỉ dùng process health |
| Đã thử broker cancel, lost connection và consumer stop? | Có trên vhost/broker test |
| Có phương án đối soát message khi queue từng bị xóa? | Có outbox/source of truth/alert routing |

## 20. Tổng kết

**Broker-initiated consumer cancellation** là lúc RabbitMQ kết thúc một đăng ký tiêu thụ và có thể gửi `basic.cancel` khi client hỗ trợ **`consumer_cancel_notify`**. Nó khác **client chủ động `basic.cancel`**, **channel exception** và **connection failure**. Một connection có thể vẫn mở sau khi consumer bị hủy; do đó, health check cần theo dõi **consumer registration** và trạng thái queue thực tế.

Đăng ký lại an toàn đòi hỏi một **supervisor/container duy nhất** quản lý mỗi registration, có backoff/jitter, phân loại lỗi, chặn retry khi shutdown và chỉ tái tạo topology theo quyền sở hữu. Với Java client, dùng `CancelCallback`/`handleCancel` để chuyển tín hiệu sang coordinator; với Spring AMQP, ưu tiên để listener container quản lý lifecycle. Khi queue bị xóa, **subscribe lại không tự khôi phục message cũ**; cần kết hợp publisher confirms/returns, consumer acknowledgements, idempotency, retry/dead-letter và đối soát nghiệp vụ để vận hành hệ thống bất đồng bộ tin cậy.

### Tài liệu tham khảo

- [RabbitMQ – Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, consumer tags, acknowledgements và đặc điểm tiêu thụ.
- [RabbitMQ – Consumer Cancellation Notifications](https://www.rabbitmq.com/docs/consumer-cancel): phần mở rộng thông báo hủy consumer do broker khởi phát.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue properties, exclusive/auto-delete và vòng đời queue.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ý nghĩa ACK và confirm trên hai chặng.
- [RabbitMQ – Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): callbacks, channel/connection recovery và consumer registration.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leader, quorum availability và các ràng buộc queue.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, recovery và cơ chế nhận message theo Spring.
