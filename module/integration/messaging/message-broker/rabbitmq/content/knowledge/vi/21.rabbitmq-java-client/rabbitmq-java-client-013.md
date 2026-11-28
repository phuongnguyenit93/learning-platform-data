# Đóng tài nguyên, xử lý ngoại lệ và dừng ứng dụng đúng thứ tự trong RabbitMQ Java Client

## 1. Mục tiêu và tình huống thực tế

Trong chương **RabbitMQ Java Client** thuộc module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, chúng ta đã dùng Java hoặc Spring AMQP để kết nối RabbitMQ, định tuyến qua exchange/binding/queue, xuất bản với publisher confirms và nhận message bằng consumer acknowledgements. Khi ứng dụng hoạt động lâu dài, câu hỏi quan trọng tiếp theo là: **làm thế nào dừng ứng dụng mà không bỏ dở message hoặc đóng nhầm tài nguyên đang được sử dụng?**

Sau bài này, bạn có thể:

- Xác định quan hệ sở hữu giữa `ConnectionFactory`, `Connection`, `Channel`, consumer, callback và worker pool.
- Phân biệt đóng bình thường, mất mạng, lỗi protocol, lỗi xử lý nghiệp vụ và tín hiệu dừng tiến trình.
- Giải thích tại sao cần **dừng tiếp nhận việc mới → xử lý hết việc đang chạy → giải quyết ack/nack và publisher confirms → đóng channel → đóng connection**.
- Sử dụng `basicCancel(consumerTag)`, `addShutdownListener(...)`, `try-with-resources` và JVM shutdown hook đúng mục đích.
- Triển khai một consumer Java có **graceful shutdown với thời hạn**, đồng thời hiểu những giới hạn khi xử lý lâu, callback bất đồng bộ hoặc mất kết nối.
- Tổ chức cleanup trong Spring AMQP, nơi lifecycle của connection/channel thường do container quản lý.
- Kiểm thử SIGTERM, timeout, mất kết nối, message chưa ack, publisher chưa confirm và cơ chế chống xử lý trùng.

**Tình huống:** Dịch vụ `order-worker` nhận sự kiện thanh toán từ `orders.work`. Khi deploy phiên bản mới, hệ thống điều phối (Docker/Kubernetes/systemd) yêu cầu tiến trình cũ dừng. Nếu ứng dụng đóng connection trước khi xử lý xong, message chưa ack sẽ có thể được giao lại; nếu ack trước khi DB commit, ứng dụng có thể bỏ sót nghiệp vụ. Ta cần điều phối cả **vòng đời tài nguyên** lẫn **vòng đời một message**.

> **Phạm vi API:** Ví dụ chính sử dụng thư viện `com.rabbitmq:amqp-client` và giao thức **AMQP 0-9-1**. RabbitMQ **Stream Java Client** dùng `Environment`/`Producer`/`Consumer` và tracking offset riêng, không dùng `Channel.basicAck`. Đây là hai cách kết nối khác nhau.

## 2. Mối quan hệ giữa các tài nguyên

```text
JVM: order-worker
│
├── ConnectionFactory  (cấu hình, có thể tạo nhiều connection)
│
└── Connection         (kết nối AMQP/TCP lâu dài)
    │
    ├── Channel consume
    │   └── Consumer + DeliverCallback
    │       └── Xử lý nghiệp vụ / DB
    │
    ├── Channel publish
    │   └── Outstanding publisher confirms
    │
    └── Dispatcher / threads nội bộ của Java Client
       
    Worker pool của ứng dụng ──> các tác vụ đang chạy
```

| Tài nguyên | Tạo như thế nào? | Vòng đời nên có | Khi kết thúc |
| --- | --- | --- | --- |
| `ConnectionFactory` | `new ConnectionFactory()` | Cấu hình trước khi mở connection | Không có `close()` như connection |
| `Connection` | `factory.newConnection(...)` | Dùng lâu dài, chia sẻ cho nhiều channel khi phù hợp | `connection.close()` sau khi các channel không còn việc |
| `Channel` | `connection.createChannel()` | Dùng lâu dài, thường theo producer hoặc consumer | `channel.close()` khi đã hoàn tất công việc liên quan |
| Consumer subscription | `channel.basicConsume(...)` | Nhận message trong suốt thời gian service hoạt động | `channel.basicCancel(consumerTag)` để ngừng đăng ký |
| In-flight delivery | Broker giao, chưa được xác nhận | Đến khi xử lý xong và ack/nack/reject | Không tự biến mất khi gọi `basicCancel` |
| Publisher in-flight | Publish nhưng chưa có confirm | Đến khi xác nhận hoặc được ghi lại để retry an toàn | Chờ confirm với timeout trước khi đóng channel publish |
| Worker pool | `Executors.newFixedThreadPool(...)` | Xử lý tác vụ nền có giới hạn | Ngừng nhận task mới, chờ hoàn tất, cuối cùng đóng/cưỡng bức khi hết hạn |

Connection/channel được RabbitMQ thiết kế để **tái sử dụng**, vì tạo một TCP connection hoặc channel mới cho từng message gây tốn chi phí và làm khó quản lý lỗi. Đóng một `Connection` cũng làm các channel thuộc nó ngừng hoạt động, nhưng chủ động giải quyết công việc và đóng các channel trước sẽ dễ kiểm soát hơn.

### 2.1. Thứ tự đóng: có quan hệ phụ thuộc

```mermaid
flowchart TD
    A["Nhận yêu cầu dừng: SIGTERM / stop"] --> B["Đánh dấu stopping, ngừng nhận request và publish mới"]
    B --> C["basicCancel: ngừng consumer nhận delivery mới"]
    C --> D["Chờ các callback / worker đang xử lý"]
    D --> E{"Hết thời hạn graceful?"}
    E -- "Chưa" --> F["DB commit thành công -> basicAck; lỗi -> nack/reject theo chính sách"]
    F --> G["Chờ publisher confirms còn outstanding"]
    E -- "Rồi" --> H["Ghi log phần chưa hoàn tất; đóng channel để broker xử lý unacked"]
    G --> I["Đóng các channel"]
    H --> I
    I --> J["Đóng connection"]
    J --> K["Giải phóng DB/worker pool và hoàn tất tiến trình"]
```

Đây là **luồng mục tiêu**, không phải lời bảo đảm mọi lệnh sẽ hoàn thành. Mất mạng có thể xảy ra tại bất kỳ bước nào. Vì vậy hệ thống phải cho phép **redelivery và idempotency**.

## 3. Vì sao không đóng connection ngay khi nhận SIGTERM?

Khi dùng manual ack (`autoAck=false`), broker còn giữ các delivery chưa ack trong trạng thái **unacknowledged**. Nếu channel hoặc connection bị đóng trước khi ack hoàn tất, RabbitMQ có thể requeue những delivery chưa được xác nhận cho consumer khác hoặc lần chạy tiếp theo.

Ví dụ:

```text
10:00:00.000  Consumer nhận event e-91 (deliveryTag=37)
10:00:00.050  DB bắt đầu ghi trạng thái thanh toán
10:00:00.060  SIGTERM đến
10:00:00.070  Code gọi connection.close() ngay
10:00:00.500  DB commit xong, nhưng channel đã đóng
10:00:00.600  Event e-91 có thể được giao lại
```

Việc giao lại **không nhất thiết là lỗi**: broker đang bảo vệ message chưa ack. Nhưng nếu xử lý DB không idempotent, event có thể bị áp dụng hai lần. Nếu đảo lại và ack **trước** DB commit, nguy cơ khác xuất hiện: message có thể bị coi là hoàn tất nhưng DB chưa lưu.

Hai yêu cầu độc lập cần cùng đáp ứng:

1. **Đóng có thứ tự** để giảm lượng công việc dang dở khi rollout.
2. **Idempotent** để kết quả vẫn đúng khi lỗi xảy ra giữa DB commit và RabbitMQ nhận ack.

### 3.1. `basicCancel` chỉ ngừng đăng ký, không xóa message đang xử lý

```java
String consumerTag = channel.basicConsume(
    "orders.work",
    false, // manual ack
    deliverCallback,
    cancelCallback
);

// Khi bắt đầu dừng:
channel.basicCancel(consumerTag);
```

Lệnh `basicCancel` yêu cầu broker ngừng gửi **delivery mới** cho consumer tương ứng. Các delivery đang in-flight, đã được broker gửi hoặc đang nằm trong callback/dispatcher, **vẫn phải được xử lý**. Cancel không tự ack, nack, loại bỏ hoặc requeue các delivery đó. Nếu muốn broker trả lại phần chưa xác nhận, ứng dụng phải xử lý chúng theo chính sách hoặc đóng channel.

Vì tồn tại các callback đã xếp hàng, việc thấy số tác vụ đang chạy bằng 0 **ngay lúc gọi cancel** chưa chắc có nghĩa tất cả callback cũ đã được dispatch. Với consumer kiểu `DefaultConsumer`, có thể đợi callback `handleCancelOk`, sau đó chờ xử lý in-flight. Cần giữ riêng bộ đếm công việc nếu callback đẩy tác vụ sang thread pool.

### 3.2. Đóng channel trước connection

Sau khi ngừng nhận việc và giải quyết những delivery đang xử lý:

```java
channel.close();
connection.close();
```

Đây là thứ tự thông thường trong RabbitMQ Java Client. Khi đóng connection, thư viện sẽ đóng các channel liên quan, nên không nhất thiết cần đóng thủ công từng channel để giải phóng socket. Tuy nhiên, đóng từng channel **sau khi drain** giúp quan sát và xử lý lỗi cleanup rõ ràng.

**Không** tạo kết nối/channel mới chỉ để gửi ack cho delivery cũ: `deliveryTag` thuộc về **channel đã nhận delivery**, không thể ack qua channel khác.

## 4. Xử lý ngoại lệ theo đúng loại lỗi

Dừng ứng dụng và phục hồi kết nối là hai đường đi khác nhau. Cách phản ứng phụ thuộc **loại lỗi**:

| Lỗi/tình huống | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Payload không hợp lệ | Validation thất bại cố định | `basicReject(tag, false)` hoặc `basicNack(tag, false, false)` với DLX/DLQ đã cấu hình |
| Lỗi tạm thời của DB/API | Timeout, dịch vụ phụ thuộc chưa sẵn sàng | Retry có giới hạn/backoff; chỉ ack sau thành công |
| Lỗi protocol ở channel | `PRECONDITION_FAILED`, `unknown delivery tag`, khai báo queue sai thuộc tính | Sửa cấu hình/code; channel bị đóng, không giả định tự phục hồi |
| Mất mạng/heartbeat | Shutdown signal của connection, I/O exception | Automatic connection recovery nếu được bật, xử lý redelivery |
| Kết nối lần đầu thất bại | `newConnection()` ném exception | Retry startup có giới hạn ở tầng ứng dụng; auto recovery không chạy cho lần kết nối đầu |
| SIGTERM/deploy | Yêu cầu dừng có chủ đích | Ngừng nhận, drain, đóng đúng thứ tự; không khởi động lại consumer trong shutdown |
| `basicAck` lỗi khi kết nối rớt | Không chắc broker đã nhận ack chưa | Không gửi ack/nack lại tùy tiện với tag cũ; dựa vào redelivery + idempotency |
| Worker quá chậm | In-flight không giảm trước deadline | Ghi log/metric, đóng channel khi hết ngân sách dừng; chuẩn bị xử lý lại |

Phân biệt **exception của nghiệp vụ** với **exception của lệnh ack**. Một mẫu dễ mắc lỗi:

```java
// KHÔNG NÊN: catch cả lỗi của basicAck rồi cố basicNack cùng tag.
try {
    saveToDatabase(message);
    channel.basicAck(deliveryTag, false);
} catch (Exception e) {
    channel.basicNack(deliveryTag, false, true);
}
```

Nếu DB đã commit và `basicAck` gặp lỗi I/O, việc nack tiếp có thể vô nghĩa hoặc khiến logic trạng thái delivery rối hơn. Nên chỉ bắt exception của phần nghiệp vụ để quyết định ack/nack, sau đó gửi **một quyết định terminal** cho delivery; lỗi gửi quyết định phải được ghi nhận và xử lý theo trạng thái connection/channel.

### 4.1. `ShutdownListener` và `ShutdownSignalException`

```java
connection.addShutdownListener(cause -> {
    System.err.printf(
        "Connection closed: appInitiated=%s hardError=%s reason=%s%n",
        cause.isInitiatedByApplication(),
        cause.isHardError(),
        cause.getReason()
    );
});

channel.addShutdownListener(cause -> {
    System.err.printf(
        "Channel closed: appInitiated=%s reason=%s%n",
        cause.isInitiatedByApplication(),
        cause.getReason()
    );
});
```

`ShutdownSignalException` cung cấp:

- `isInitiatedByApplication()`: shutdown do ứng dụng chủ động yêu cầu hay không.
- `isHardError()`: lỗi cấp connection (**hard**) hay cấp channel (**soft**).
- `getReason()`: nguyên nhân theo khung AMQP nếu có, ví dụ `AMQP.Channel.Close`; có thể không có trong lỗi mạng.
- `getCause()`: exception nền nếu shutdown bắt nguồn từ lỗi thư viện/I/O.

**Listener là nơi ghi log/cập nhật trạng thái**, không phải nơi chạy các thao tác cleanup nặng hoặc blocking không giới hạn trên thread callback. Sau khi channel đóng vì protocol exception, `isOpen()` trả về false; gọi tiếp `basicAck` không sửa được lỗi.

### 4.2. `isOpen()` không loại bỏ race condition

```java
if (channel.isOpen()) {
    channel.basicAck(tag, false); // channel có thể đóng sau bước kiểm tra
}
```

`isOpen()` là quan sát tại một thời điểm, **không đảm bảo channel còn mở** tại lệnh kế tiếp. Vẫn phải xử lý exception và thiết kế ứng dụng chịu được delivery được giao lại. Điều này đặc biệt quan trọng khi thread khác đang thực hiện shutdown.

### 4.3. Automatic recovery: khi nào chạy, khi nào không?

RabbitMQ Java Client hỗ trợ **automatic connection recovery** cho lỗi mạng/heartbeat (được bật mặc định từ Java client 4.0). Cơ chế này có thể kết nối lại, mở lại channel và khôi phục consumer/topology theo cấu hình.

Nhưng có các giới hạn:

- Ứng dụng **chủ động gọi `connection.close()`** không kích hoạt automatic recovery. Đó là hành vi mong muốn khi dừng thật.
- **Lỗi cấp channel** do vi phạm giao thức thường không kích hoạt automatic connection recovery. Cần sửa lỗi nguyên nhân và quản lý channel/consumer.
- **Kết nối đầu tiên thất bại** không được automatic recovery tự chạy lại; ứng dụng phải retry startup nếu cần.
- Java client quản lý việc dịch delivery tag sau recovery và bỏ qua ack với stale tag; điều đó **không chứng minh message đã được ack**. Ứng dụng vẫn phải xử lý redelivery.
- Nếu dùng topology recovery, tránh tự tái khai báo/đăng ký consumer trùng với consumer mà client đang phục hồi.
- Với graceful stop, **đừng dựa vào auto recovery** để tái mở tài nguyên bạn vừa chủ động đóng.

## 5. Ví dụ Java hoàn chỉnh: consumer có graceful shutdown

Ví dụ này dùng **Java 11+**, dependency `com.rabbitmq:amqp-client`, RabbitMQ đang chạy tại `localhost:5672` và **queue bền vững `orders.work` đã tồn tại**. Phần xử lý DB chỉ là stub để người học thay bằng transaction thật.

Thiết kế deliberately đơn giản: **một channel, một consumer và callback xử lý đồng bộ**. Nhờ vậy, việc chờ `handleCancelOk` rồi chờ bộ đếm callback về 0 có ý nghĩa rõ ràng. Với handler đẩy task sang executor, bộ đếm phải tính cả task bên ngoài callback.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DefaultConsumer;
import com.rabbitmq.client.Envelope;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class GracefulOrderConsumer {

    private static final String QUEUE = "orders.work";

    private final Connection connection;
    private final Channel channel;
    private final CountDownLatch cancelObserved = new CountDownLatch(1);
    private final AtomicBoolean stopping = new AtomicBoolean(false);
    private final AtomicInteger inFlight = new AtomicInteger(0);
    private final Object drainMonitor = new Object();

    private String consumerTag;

    private GracefulOrderConsumer(Connection connection, Channel channel) {
        this.connection = connection;
        this.channel = channel;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setAutomaticRecoveryEnabled(true);
        factory.setChannelRpcTimeout(5_000); // Giới hạn thời gian RPC

        Connection connection = factory.newConnection("order-worker");
        Channel channel = null;

        try {
            channel = connection.createChannel();
            GracefulOrderConsumer app =
                    new GracefulOrderConsumer(connection, channel);
            app.start();

            Runtime.getRuntime().addShutdownHook(new Thread(
                    () -> app.stopGracefully(Duration.ofSeconds(20)),
                    "rabbitmq-graceful-stop"));

            // Server lâu dài: giữ main thread, shutdown hook được gọi khi JVM dừng.
            new CountDownLatch(1).await();
        } catch (Exception startupError) {
            // Nếu khởi tạo thất bại, cleanup tài nguyên đã mở.
            closeQuietly(channel, "channel");
            closeQuietly(connection, "connection");
            throw startupError;
        }
    }

    private void start() throws IOException {
        channel.queueDeclarePassive(QUEUE); // Yêu cầu queue tồn tại sẵn
        channel.basicQos(10);                 // Prefetch có giới hạn

        channel.addShutdownListener(reason -> {
            if (!reason.isInitiatedByApplication()) {
                System.err.println("Consumer channel stopped: " + reason);
            }
        });

        DefaultConsumer handler = new DefaultConsumer(channel) {
            @Override
            public void handleDelivery(String tag, Envelope envelope,
                    AMQP.BasicProperties properties, byte[] body)
                    throws IOException {

                inFlight.incrementAndGet();
                long deliveryTag = envelope.getDeliveryTag();

                try {
                    // Chỉ catch lỗi nghiệp vụ; lỗi ack/nack sẽ đi ra ngoài.
                    try {
                        processAndCommit(body);
                    } catch (InvalidMessageException invalid) {
                        // Production: bảo đảm DLX/DLQ đã cấu hình trước.
                        channel.basicReject(deliveryTag, false);
                        return;
                    } catch (RuntimeException transientFailure) {
                        // Demo: requeue; production cần retry có backoff và giới hạn.
                        channel.basicNack(deliveryTag, false, true);
                        return;
                    }

                    // DB đã commit thành công -> ack TRÊN CHÍNH channel nhận.
                    channel.basicAck(deliveryTag, false);
                    System.out.println("ACK tag=" + deliveryTag);

                } finally {
                    if (inFlight.decrementAndGet() == 0) {
                        synchronized (drainMonitor) {
                            drainMonitor.notifyAll();
                        }
                    }
                }
            }

            @Override
            public void handleCancelOk(String tag) {
                // Broker đã chấp nhận yêu cầu ngừng consumer.
                cancelObserved.countDown();
            }

            @Override
            public void handleCancel(String tag) throws IOException {
                System.err.println("Consumer cancelled by broker: " + tag);
                cancelObserved.countDown();
            }

            @Override
            public void handleShutdownSignal(
                    String tag, ShutdownSignalException cause) {
                System.err.println("Consumer shutdown: " + cause);
                cancelObserved.countDown();
            }
        };

        consumerTag = channel.basicConsume(QUEUE, false, handler);
        System.out.println("Consumer started: " + consumerTag);
    }

    private static void processAndCommit(byte[] body) {
        String event = new String(body, StandardCharsets.UTF_8);
        if (event.isBlank()) {
            throw new InvalidMessageException("Empty event");
        }

        // DEMO: thay bằng transaction DB idempotent theo eventId.
        // Hàm này chỉ được trả về sau khi commit thành công.
        System.out.println("Processed: " + event);
    }

    private void stopGracefully(Duration budget) {
        if (!stopping.compareAndSet(false, true)) {
            return; // Chỉ thực hiện shutdown một lần
        }

        long deadline = System.nanoTime() + budget.toNanos();
        boolean cancelled = false;

        try {
            // 1. Chặn delivery mới, vẫn để callback cũ hoàn tất.
            if (consumerTag != null && channel.isOpen()) {
                channel.basicCancel(consumerTag);

                // Với consumer đồng bộ trên một channel, cancel callback
                // giúp tránh quan sát inFlight=0 trước khi callback cũ chạy.
                cancelled = cancelObserved.await(
                        remainingNanos(deadline), TimeUnit.NANOSECONDS);

                if (!cancelled) {
                    System.err.println("Timed out waiting for cancel-ok");
                }
            }

            // 2. Chờ callback đang chạy trong ngân sách còn lại.
            synchronized (drainMonitor) {
                while (inFlight.get() > 0) {
                    long left = remainingNanos(deadline);
                    if (left == 0) {
                        break;
                    }
                    TimeUnit.NANOSECONDS.timedWait(drainMonitor, left);
                }
            }

            if (!cancelled) {
                System.err.println(
                        "Cancel not confirmed; cannot guarantee drain");
            } else if (inFlight.get() > 0) {
                System.err.println(
                        "Drain timed out; unfinished messages may redeliver");
            } else {
                System.out.println("Consumer drained");
            }

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            System.err.println("Graceful stop interrupted");
        } catch (IOException | RuntimeException failure) {
            System.err.println("Unable to cancel consumer: " + failure);
        } finally {
            // 3. Dù cancel/drain lỗi, vẫn giải phóng tài nguyên.
            // Channel.close sẽ khiến các delivery chưa ack được broker xử lý.
            closeQuietly(channel, "channel");
            closeQuietly(connection, "connection");
        }
    }

    private static long remainingNanos(long deadline) {
        return Math.max(0L, deadline - System.nanoTime());
    }

    private static void closeQuietly(AutoCloseable resource, String name) {
        if (resource == null) {
            return;
        }
        try {
            resource.close();
        } catch (Exception closeError) {
            System.err.println(
                    "Failed to close " + name + ": " + closeError);
        }
    }

    private static final class InvalidMessageException
            extends RuntimeException {
        InvalidMessageException(String message) { super(message); }
    }
}
```

### 5.1. Vì sao ví dụ không đóng connection trong callback?

`handleDelivery(...)` được gọi khi client dispatch một message. Nếu callback gọi `connection.close()`, nó có thể kết thúc mọi channel chung connection (kể cả publisher và consumer khác), làm các callback còn lại không kịp xử lý. Vòng đời connection nên do thành phần **quản lý ứng dụng** quyết định.

Trong ví dụ, shutdown hook ở một thread riêng yêu cầu ngừng consumer, chờ việc đang chạy, rồi đóng tài nguyên. `handleDelivery` chỉ xử lý đúng message hiện tại.

### 5.2. Vì sao đợi `handleCancelOk`?

Giả sử ngay khi gửi `basicCancel`, biến `inFlight` đang bằng 0 nhưng client đã nhận một delivery và callback chưa được gọi. Kiểm tra `inFlight==0` tức thì có thể dẫn đến đóng channel quá sớm. Với **một consumer đồng bộ trên một channel** và callback được Java Client dispatch có thứ tự, callback xác nhận hủy là một mốc hữu ích để chờ các delivery trước đó đi qua dispatcher.

Các giả định của ví dụ là:

- Chỉ một consumer dùng channel này.
- `handleDelivery` hoàn thành công việc ngay trong callback, không đẩy task ra ngoài rồi trả về.
- `cancelObserved` phải hoàn tất hoặc hết timeout trước khi kết luận drain.
- Trong lỗi mạng, callback cancel có thể không đến; sau timeout cần đóng channel và dựa vào redelivery.

Nếu muốn xử lý bất đồng bộ hoặc nhiều consumer trên cùng channel, phải thiết kế thêm cơ chế quiescence/bộ đếm **tất cả** công việc được giao và quản lý thứ tự callback, không sao chép nguyên xi bộ đếm của ví dụ.

### 5.3. Vì sao cần hạn mức thời gian?

Một task có thể bị treo ở DB hoặc API bên ngoài. Kubernetes thường gửi SIGTERM, đợi một **grace period** rồi gửi SIGKILL. Nếu luôn chờ vô hạn, tiến trình có thể bị kill trước khi chạy cleanup.

Mẫu điều hành:

- Đặt `drainTimeout` nhỏ hơn **ngân sách shutdown thực tế**, dành phần thời gian cuối cho đóng channel/connection và ghi log.
- Đặt timeout riêng cho DB, HTTP client, RPC và publisher confirms, vì timeout drain bên ngoài **không tự hủy** một thao tác blocking vô hạn.
- Nếu vượt hạn, log những công việc chưa hoàn thành, đóng channel để broker có thể giao lại message chưa ack; chấp nhận duplicate và xử lý idempotent.
- Đừng dùng `System.exit()` ngay trong shutdown hook hoặc buộc tắt thread xử lý giữa transaction trừ khi đã cân nhắc dữ liệu dang dở.

> **Giới hạn của ví dụ:** `closeQuietly()` không làm các lệnh close có timeout vô hạn trở nên có hạn; trong production cần cấu hình timeout thích hợp và kiểm soát thời lượng của từng bước. Mẫu có một callback đồng bộ để trình bày nguyên tắc; không phải một framework quản lý lifecycle đầy đủ.

## 6. Với producer: chờ publisher confirms trước khi đóng channel

Một producer có thể đã gọi `basicPublish` nhưng message vẫn đang trên đường tới broker hoặc chưa có publisher confirm. Đóng channel/connection ngay khiến kết quả gửi **không rõ ràng** và có thể làm mất những publish chưa đến broker.

Với một **tác vụ xuất bản ngắn**, `try-with-resources` giúp cleanup theo thứ tự ngược khi khai báo (channel rồi connection):

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class PublishAndClose {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection conn = factory.newConnection("batch-publisher");
             Channel pub = conn.createChannel()) {

            pub.confirmSelect(); // bật publisher confirms

            byte[] body = "OrderPaid:O-101"
                    .getBytes(StandardCharsets.UTF_8);

            pub.basicPublish("", "orders.work", null, body);

            // Có thời hạn, và chỉ thoát thành công khi publish được confirm.
            pub.waitForConfirmsOrDie(5_000);

        } // pub.close() trước, conn.close() sau
    }
}
```

**Chú ý:**

- `waitForConfirmsOrDie(5_000)` chỉ xác nhận phía broker theo cơ chế publisher confirm; **không** đồng nghĩa một consumer đã xử lý nghiệp vụ.
- Nếu bị timeout, mất mạng hoặc confirm thất bại, trạng thái publish có thể **không chắc chắn**; không tự động kết luận message chắc chắn chưa được ghi. Cần cơ chế retry an toàn/idempotent và outbox khi nghiệp vụ đòi hỏi.
- Khi dùng consumer và producer cùng một tiến trình, dừng **nguồn tạo publish mới**, đợi các publish đang gửi được confirm, rồi mới đóng publisher channel.
- Không dùng cùng một `Channel` từ nhiều publisher thread tùy tiện; tránh lỗi interleaving frame/confirm và dùng channel riêng hoặc cơ chế đồng bộ phù hợp.
- Với ứng dụng lâu dài, `try-with-resources` bao quanh **toàn bộ lifespan** của component, không bao quanh từng message.

### 6.1. Dừng ứng dụng có cả producer lẫn consumer

Giả sử consumer đọc `payments.in` rồi tạo kết quả vào `orders.out`. Quy trình đóng cần chú ý phụ thuộc:

1. Ngừng nhận HTTP request hoặc tác vụ mới sẽ tiếp tục publish.
2. Ngừng consumer nhận delivery mới, nhưng để những delivery đang chạy hoàn tất.
3. Với message đang xử lý, publish kết quả, chờ confirm của publisher nếu luồng nghiệp vụ yêu cầu, rồi ack input sau khi điều kiện an toàn được đáp ứng.
4. Đợi tất cả in-flight publish còn lại hoặc lưu chúng vào outbox bền vững.
5. Đóng consumer channel và publisher channel, rồi đóng connection.
6. Đóng những nguồn lực ngoài RabbitMQ khi không còn task nào dùng chúng.

Không có transaction phân tán tự động giữa ack input, publish output và commit DB chỉ nhờ chờ publisher confirm. **Outbox/inbox hoặc idempotency** vẫn cần nếu muốn có thể phục hồi đúng sau khi crash.

## 7. Worker pool và callback bất đồng bộ: cần drain gì?

Với callback đồng bộ, Java Client dispatch message đến `handleDelivery` và callback thực hiện hết việc trước khi trả về. Với `ExecutorService`, callback thường chỉ **submit** công việc rồi kết thúc:

```java
// SAI khi dùng manual ack: ack trước khi task nền commit.
DeliverCallback callback = (tag, delivery) -> {
    executor.submit(() -> saveToDatabase(delivery.getBody()));
    channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
};
```

Ở đây `inFlight` chỉ đếm thời gian callback thì **không đủ**. Phải đếm cả **tác vụ đã submit nhưng chưa hoàn thành**, không ack trước khi task thành công và không đóng channel khi vẫn có tác vụ sẽ cần ack.

### 7.1. Nguyên tắc drain với executor

```text
Ngừng nhận delivery mới
     |
Chờ cancel-ok và các callback đã xếp hàng
     |
Ngừng submit task mới (sau khi callback cũ đã bàn giao xong)
     |
executor.shutdown()   // không nhận task mới, để task hiện tại chạy tiếp
     |
awaitTermination(timeout)
     |     \
     |      \-- timeout --> ghi nhận chưa hoàn thành, đóng channel
     |
Đối chiếu danh sách task đã thành công/thất bại
     |
Gửi terminal ack/nack tương ứng trên ĐÚNG channel nhận
     |
Đóng channel -> connection
```

Một cơ chế thực tế thường giữ **hàng đợi kết quả ack theo channel**, để các worker hoàn thành báo cho một luồng điều phối gửi `basicAck(tag,false)`, `basicNack` hoặc `basicReject`. Không ack dồn `multiple=true` nếu các worker hoàn thành khác thứ tự; có thể xác nhận nhầm message chưa được xử lý.

`ExecutorService.shutdown()` không tương đương với đóng channel. `shutdownNow()` cũng không chắc có thể ngắt tác vụ đang blocking ở DB và không tự giải quyết delivery tag. Khi timeout, đóng channel sẽ cho phép RabbitMQ xử lý lại những delivery chưa ack. Phải chống duplicate bằng khóa nghiệp vụ, ví dụ `eventId`.

### 7.2. Lưu ý về thread và channel

- Consumer callback của Java Client thường chạy trong **dispatcher thread** khác thread tạo channel. Gọi `basicAck` bằng channel của chính consumer trong callback là phù hợp.
- Không mở **channel mới chỉ để ack** từ một worker: delivery tag chỉ hợp lệ trên channel đã nhận.
- Nếu worker khác thread cần ack, giữ đúng channel, dùng `multiple=false` và kiểm soát tương tranh/các điểm đóng channel; tránh chia sẻ channel cho các thao tác publish không được đồng bộ.
- Không gọi các thao tác RPC blocking trong listener của lifecycle nếu điều đó có thể khóa dispatcher hoặc làm deadlock.

## 8. Spring AMQP: để container quản lý lifecycle

Trong Spring AMQP, `SimpleRabbitListenerContainerFactory`, `SimpleMessageListenerContainer` hoặc `DirectMessageListenerContainer` thường chịu trách nhiệm đăng ký consumer, quản lý connection/channel và hủy consumer khi ứng dụng dừng. Trong Spring Boot, lifecycle của bean, listener container và application context được framework phối hợp.

Ví dụ:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentListener {

    @RabbitListener(queues = "payments.in", containerFactory = "manualFactory")
    public void onMessage(
            org.springframework.amqp.core.Message message,
            com.rabbitmq.client.Channel channel) throws java.io.IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            updateDatabaseIdempotently(message.getBody());
        } catch (RuntimeException businessFailure) {
            channel.basicNack(tag, false, true); // sản xuất: retry giới hạn
            return;
        }

        channel.basicAck(tag, false);
    }

    private void updateDatabaseIdempotently(byte[] body) {
        // Ghi DB và chống trùng, chỉ return khi transaction thành công.
    }
}
```

`manualFactory` trong ví dụ là tên **factory do ứng dụng cấu hình với `AcknowledgeMode.MANUAL`**. Chỉ truyền `Channel` được framework cung cấp trong listener vào lệnh ack; không gọi `connection.close()` hoặc `channel.close()` ngay trong listener để “dọn dẹp”.

Khi dừng Spring Boot, xem xét:

- Cấu hình graceful shutdown của ứng dụng và thời gian chờ listener container.
- Giới hạn thời gian thực thi DB/API để các listener đang chạy có cơ hội hoàn tất.
- Theo dõi số message unacked và lỗi trong callback.
- Để container **stop/destroy** theo lifecycle đã cấu hình, tránh vừa tự `basicCancel`/`close` vừa để container lặp lại cleanup.
- Nếu nghiệp vụ còn publish, phối hợp thời gian đóng publisher/connection factory với consumer drain.

**Lưu ý:** Các thuộc tính, callback và cách phối hợp listener container cụ thể phụ thuộc phiên bản Spring AMQP/Spring Boot. Kiểm tra tài liệu phiên bản đang dùng trước khi thay đổi cấu hình production.

## 9. Shutdown hook, container runtime và ngân sách triển khai

### 9.1. JVM shutdown hook nên làm gì?

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    // 1. Ngừng nhận yêu cầu tạo công việc mới.
    // 2. Ngừng consumer và đợi các tác vụ đang chạy có giới hạn thời gian.
    // 3. Hoàn tất ack/nack, publisher confirms còn chờ.
    // 4. Đóng channel, connection, rồi các tài nguyên liên quan.
}, "app-shutdown-hook"));
```

Hook chạy khi JVM shutdown bình thường, ví dụ khi tiến trình nhận SIGTERM (trong cấu hình JVM thông thường). **Không** dựa vào hook nếu tiến trình bị `SIGKILL`, JVM bị crash nặng hoặc máy mất điện. Không chạy mã không giới hạn thời gian trong hook; hệ điều phối có thể cưỡng bức kết thúc.

Không đặt nhiều hook độc lập cùng đóng một connection mà không có điều phối: JVM không bảo đảm thứ tự thực thi các shutdown hook. Tốt nhất giao nhiệm vụ đóng RabbitMQ cho **một coordinator**, có cơ chế idempotent như `AtomicBoolean stopping`.

### 9.2. Kubernetes/Docker cần thời gian drain thật

Giả sử cấu hình:

```yaml
# Ví dụ triển khai; điều chỉnh theo thời lượng xử lý thực tế.
spec:
  terminationGracePeriodSeconds: 40
```

Một ngân sách minh họa:

| Bước | Ngân sách |
| --- | ---: |
| Ngừng nhận request mới / đổi readiness | 3 giây |
| Hủy consumer và drain in-flight | 25 giây |
| Chờ publisher confirms còn lại | 5 giây |
| Đóng channel, connection, flush log | 5 giây |
| Phần dự phòng | 2 giây |

Các con số chỉ là **ví dụ**, không phải mặc định của RabbitMQ/Kubernetes. Thực tế phải đo độ trễ p99 của message, timeout các hệ thống phụ thuộc và khoảng thời gian container nhận SIGTERM trước SIGKILL.

Một điểm hay bị bỏ sót: readiness/liveness probe, HTTP server và RabbitMQ consumer có thể có vòng đời khác nhau. Thay readiness sang “not ready” trước sẽ giảm tác vụ mới đi vào ứng dụng, nhưng **không** tự hủy subscription AMQP; vẫn cần `basicCancel`/container stop.

## 10. Kiểm thử các trường hợp dừng và lỗi

| Kịch bản | Cách mô phỏng | Quan sát mong đợi |
| --- | --- | --- |
| Dừng khi idle | Không có message đang xử lý, gửi SIGTERM | Consumer hủy, channel và connection đóng, tiến trình thoát |
| Dừng khi một message đang xử lý | DB xử lý mất vài giây rồi SIGTERM | Callback hoàn thành, ack hợp lệ, sau đó close |
| Hết timeout drain | DB treo quá thời hạn | Ghi log timeout, close channel; message chưa ack có thể redeliver |
| Mất mạng giữa DB commit và ack | Ngắt connection sau commit | Message có thể giao lại; `eventId` chống cập nhật trùng |
| Lỗi protocol tại channel | Ack sai channel hoặc double ack trong test cô lập | Channel shutdown với reason; automatic connection recovery không tự sửa bug |
| Kết nối startup lỗi | Broker chưa mở cổng khi app start | `newConnection()` lỗi; ứng dụng retry startup theo chính sách |
| Producer chưa confirm | Publish rồi ngắt mạng trước confirm | Kết quả publish không chắc chắn; cơ chế outbox/retry an toàn |
| Nhiều worker async | Một task chậm, một task nhanh | Không ack task chậm trước khi hoàn tất; drain tính mọi task |
| Cancel khi vẫn còn unacked | `basicCancel`, kiểm tra RabbitMQ UI | Unacked vẫn tồn tại; cancel không tự requeue |
| Dừng cưỡng bức | SIGKILL khi DB đang xử lý | Hook không chạy; broker phục hồi unacked sau khi phát hiện mất kết nối |

### 10.1. Các metric nên theo dõi

- **`messages_unacknowledged`** theo queue: số delivery chưa hoàn tất.
- **Ready** và số consumer: có consumer còn đăng ký hay không, backlog có tích tụ không.
- **Thời gian drain** và số task còn in-flight ở thời điểm timeout.
- **Số publisher confirms còn chờ** và số publish thất bại/không rõ kết quả.
- **Connection/channel closures** phân loại ứng dụng chủ động hay bất thường.
- **Retry/redelivery, DLQ size, DB latency**, số sự kiện trùng và số lần shutdown vượt deadline.

Ghi log có correlation ID/`eventId` cùng tên connection, consumer tag và delivery tag; **không lưu delivery tag như định danh nghiệp vụ bền vững** vì tag chỉ thuộc channel/lần giao.

### 10.2. Ví dụ log khi dừng an toàn

```text
2026-11-28T13:50:00+07:00 INFO  shutdown requested reason=SIGTERM
2026-11-28T13:50:00+07:00 INFO  consumer cancelling tag=orders-consumer-1
2026-11-28T13:50:01+07:00 INFO  cancel-ok received inFlight=2
2026-11-28T13:50:03+07:00 INFO  committed eventId=e-91
2026-11-28T13:50:03+07:00 INFO  ack sent eventId=e-91 deliveryTag=37
2026-11-28T13:50:04+07:00 INFO  drain completed inFlight=0
2026-11-28T13:50:04+07:00 INFO  channel closed
2026-11-28T13:50:04+07:00 INFO  connection closed
```

`ack sent` là ghi nhận **lệnh gửi ack** ở phía client, không có callback xác nhận thành công riêng cho mỗi consumer ack theo AMQP 0-9-1. Nếu rớt mạng ngay sau thời điểm ghi log này, broker có thể chưa nhận ack. Vẫn cần idempotency.

## 11. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đóng `connection` ngay trong `handleDelivery` | Các channel khác bị ảnh hưởng, unacked có thể redeliver | Cleanup ở lifecycle coordinator |
| Chỉ gọi `basicCancel` rồi kết luận queue đã sạch | Message đang in-flight vẫn tồn tại | Đợi cancel-ok, drain và giải quyết ack/nack |
| Ack trước khi DB commit | Có thể mất xử lý nếu DB lỗi | Ack sau commit, dùng idempotent DB |
| Chỉ đếm callback khi sử dụng executor | Task nền vẫn chạy dù counter bằng 0 | Đếm mọi task queued/running đến khi hoàn tất |
| Chỉ kiểm tra `channel.isOpen()` | Channel có thể đóng ngay sau kiểm tra | Bắt exception, xử lý redelivery |
| Chia sẻ channel không kiểm soát giữa publisher threads | Rủi ro concurrent protocol operations | Channel riêng cho từng publisher worker hoặc đồng bộ |
| Đóng channel rồi mới chờ publisher confirms | Mất khả năng biết kết quả publish | Chờ confirms trong khi channel còn hoạt động |
| `basicAck(tag, true)` từ nhiều worker | Ack nhầm delivery chưa hoàn thành | `multiple=false` hoặc tracking dải đã hoàn thành liên tục |
| Retry ngay vô hạn bằng `basicNack(..., true)` | Requeue loop tốn CPU/network | Retry có delay/giới hạn và DLQ |
| Tin automatic recovery xử lý mọi loại lỗi | Lỗi startup/channel không tự phục hồi | Phân loại lỗi và có phương án riêng |
| Gọi `System.exit` trước khi hook cleanup xong | Có thể không hoàn tất thủ tục dừng | Một coordinator, ngân sách shutdown đủ rõ ràng |
| Các hook chạy song song đều close cùng connection | Race và log lỗi khó phân tích | Centralize shutdown, idempotent guard |

## 12. Tự kiểm tra kiến thức

1. **Consumer đã nhận 10 delivery, sau đó gọi `basicCancel`. Mười delivery có tự về queue không?** Không. Chúng vẫn in-flight và cần ack/nack/reject; đóng channel sẽ khiến phần chưa ack được broker xử lý lại.
2. **Tại sao phải chờ publisher confirm trước khi đóng channel publish?** Vì `basicPublish` không đồng nghĩa broker đã xác nhận; đóng sớm khiến trạng thái publish không rõ.
3. **Trong `try (Connection conn=...; Channel ch=...)`, cái nào đóng trước?** `ch` trước, rồi `conn` theo thứ tự ngược khai báo.
4. **`ShutdownSignalException.isHardError()` dùng để phân biệt gì?** Lỗi cấp connection với lỗi cấp channel.
5. **`isOpen() == true` có bảo đảm `basicAck` kế tiếp sẽ chạy thành công?** Không; channel có thể đóng giữa hai thao tác.
6. **Kết nối ban đầu thất bại, automatic recovery có chạy không?** Không; ứng dụng tự xử lý retry startup.
7. **Bị SIGKILL, shutdown hook có chắc chạy không?** Không.
8. **Callback submit task rồi trả về; có thể lấy số callback active bằng 0 làm điều kiện đóng?** Không; phải tính cả task nền đang chờ/chạy.
9. **DB đã commit nhưng ack mất mạng, lần sau làm gì?** Message có thể redeliver; kiểm tra `eventId`, bỏ qua cập nhật trùng rồi ack lần giao mới.
10. **Spring AMQP listener có nên tự đóng `Channel` được truyền vào không?** Không; để listener container quản lý tài nguyên, chỉ xác nhận message đúng channel theo chế độ ack.

## 13. Ghi nhớ khi áp dụng vào production

- **Ngừng tạo việc mới, hủy subscription, drain in-flight, resolve ack/nack và publisher confirms, sau đó mới đóng channel rồi connection.**
- `basicCancel` **không** tự ack, nack hoặc requeue các delivery đang in-flight.
- Đặt timeout cho bước drain và cho các lời gọi DB/API; khi quá hạn, chuẩn bị cho **redelivery**.
- Tách rõ **lỗi nghiệp vụ, lỗi channel/protocol, lỗi connection/mạng và yêu cầu stop chủ động**.
- Dùng shutdown listener để biết nguyên nhân, automatic recovery cho lỗi mạng phù hợp, **idempotency** để chịu được trạng thái ack không chắc chắn.
- Với Spring AMQP, để container quản lý connection/channel lifecycle; phối hợp thời hạn dừng với listener và publisher.
- Khi triển khai trên container/orchestrator, kiểm thử cả **graceful SIGTERM** lẫn **forced termination**.

## Tài liệu tham khảo

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connection/channel lifespan, `basicCancel`, shutdown protocol, recovery và exception handler.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): cancel consumer, in-flight deliveries, requeue và acknowledgement timeout.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ack, redelivery, publisher confirms và giới hạn giao dịch.
- [RabbitMQ — Consumer Cancel Notification](https://www.rabbitmq.com/docs/consumer-cancel): broker-initiated cancel, callback và race khi hủy consumer.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifecycle, protocol exceptions và tài nguyên.
