# Xử lý thông báo đóng kết nối, đóng channel và consumer bị hủy

> **Chương:** Kết nối và channel  
> **Chủ đề:** Xử lý thông báo đóng kết nối, đóng channel và consumer bị hủy  
> **Phạm vi module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, kết nối qua Java/Spring AMQP, định tuyến exchange–queue–binding, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue và vận hành hệ thống.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **connection shutdown**, **channel shutdown** và **consumer cancellation** trong AMQP 0-9-1/RabbitMQ; biết phạm vi ảnh hưởng và hậu quả của từng sự kiện.
2. Đăng ký callback đúng chỗ với RabbitMQ Java Client: `ShutdownListener`, `Consumer.handleCancel(...)`, `Consumer.handleCancelOk(...)` và `Consumer.handleShutdownSignal(...)`.
3. Đọc `ShutdownSignalException` để phân biệt đóng chủ động, lỗi giao thức và lỗi kết nối; không xử lý nhầm một lần broker hủy consumer thành lỗi toàn bộ connection.
4. Xây dựng hướng phục hồi có kiểm soát: tạo channel mới khi channel bị đóng do lỗi; để thư viện khôi phục connection khi lỗi mạng; khởi tạo lại consumer khi queue được khôi phục và subscription thực sự đã bị hủy.
5. Quan sát tín hiệu trên Management UI, log, CLI; đánh giá rủi ro message chưa ACK, publisher confirm chưa có kết quả và thao tác nghiệp vụ bị lặp.
6. Nhận biết cách Spring AMQP quản lý lifecycle thông qua connection factory, listener container và sự kiện liên quan.

## 1. Vì sao cần xử lý những thông báo này?

Một hệ thống nhắn tin bất đồng bộ không chỉ cần publisher gửi và consumer nhận message thành công lúc khởi động. Trong thực tế, broker có thể ngắt kết nối do mất mạng, administrator có thể đóng connection, một channel có thể bị đóng vì thao tác AMQP không hợp lệ, hoặc consumer có thể bị broker hủy khi queue bị xóa.

Nếu ứng dụng chỉ log lỗi rồi tiếp tục dùng đối tượng cũ:

- Publisher có thể thất bại ở các lần `basicPublish` tiếp theo; các publish chưa được confirm có kết quả **chưa biết**.
- Consumer có thể ngừng nhận message dù ứng dụng vẫn đang chạy.
- Message đã delivery nhưng chưa ACK có thể được đưa lại queue và **giao lại**.
- Một vòng reconnect/re-subscribe không có giới hạn có thể gây quá tải, tạo hàng nghìn channel hoặc log liên tục.
- Việc vội vàng ACK hoặc phát lại không kiểm soát có thể dẫn đến mất message hay xử lý trùng nghiệp vụ.

Cần xác định **đúng đối tượng đã đóng/hủy**, **ai khởi xướng**, **lý do**, và **trách nhiệm phục hồi** của tầng client/framework trước khi hành động.

## 2. Connection, channel và consumer: ba phạm vi sự cố

```mermaid
flowchart TB
    A["Ứng dụng Java"] --> C["Connection: một kết nối TCP/TLS"]
    C --> CH1["Channel #1\nPublisher"]
    C --> CH2["Channel #2\nConsumer A"]
    C --> CH3["Channel #3\nConsumer B"]
    CH1 --> X["Exchange"]
    CH2 --> Q1[("Queue A")]
    CH3 --> Q2[("Queue B")]
    N1["Connection đóng"] -.->|"Ảnh hưởng mọi channel trên connection"| C
    N2["Channel #2 đóng"] -.->|"Chỉ channel #2 và consumer trên đó"| CH2
    N3["Consumer A bị hủy"] -.->|"Subscription ngừng; channel có thể vẫn mở"| Q1
```

| Sự kiện | Phạm vi | Tín hiệu phía Java | Kết quả thường gặp |
|---|---|---|---|
| **Connection bị đóng** | Connection và **mọi channel** nằm trên đó | `Connection.addShutdownListener`; các channel/consumer liên quan cũng nhận shutdown | Mất đường truyền, các delivery chưa ACK có thể được requeue; kết nối cần được thiết lập/phục hồi. |
| **Một channel bị đóng** | Channel và các consumer trên **channel đó** | `Channel.addShutdownListener`; `Consumer.handleShutdownSignal` | Connection còn sống, các channel khác có thể tiếp tục hoạt động; channel đã đóng không thể tái sử dụng. |
| **Một consumer bị server hủy** | Một subscription, thường gắn với một queue | `Consumer.handleCancel` | **Channel có thể vẫn mở**; consumer bị hủy không tự nhận message nữa. |
| **Ứng dụng yêu cầu hủy consumer** | Subscription được xác định bằng consumer tag | `basicCancel(consumerTag)` → `Consumer.handleCancelOk` | Hủy có chủ đích; không nên tự động đăng ký lại khi đây là thao tác dừng bình thường. |

**Phân biệt:** trong tài liệu và log, “shutdown” thường chỉ connection/channel đóng; “cancel” thường là **hủy đăng ký consumer**. Hai sự kiện có thể xảy ra gần nhau nhưng không đồng nghĩa. Một connection bị đóng có thể kéo theo nhiều channel shutdown; một channel lỗi kéo theo consumer shutdown; broker hủy một consumer đơn lẻ **không nhất thiết** đóng channel.

### 2.1 Ai có thể khởi xướng?

- **Ứng dụng:** gọi `connection.close()`, `channel.close()` hoặc `basicCancel(consumerTag)` khi dừng dịch vụ, tái cấu hình hoặc bảo trì.
- **Broker:** gửi `connection.close`/`channel.close` với reply code phù hợp khi phát hiện lỗi, quá giới hạn hoặc có thao tác quản trị.
- **Hệ thống mạng/tiến trình:** TCP reset, firewall/proxy, thiếu heartbeat, node lỗi hoặc restart làm connection mất mà không kịp trao đổi chuỗi đóng AMQP bình thường.
- **Broker hủy consumer:** ví dụ queue được xóa khi consumer đang subscribe; RabbitMQ có thể gửi thông báo `basic.cancel` cho client đã thương lượng capability `consumer_cancel_notify`.

Không phải mọi shutdown đều là lỗi cần khôi phục. Đóng có chủ đích khi ứng dụng dừng là luồng bình thường.

## 3. Bản đồ callback trong RabbitMQ Java Client

| Nhu cầu | API/callback | Khi nào nhận? | Hành động chính |
|---|---|---|---|
| Biết connection đóng | `connection.addShutdownListener(listener)` | Connection đóng chủ động, bị broker đóng hoặc mất đường truyền | Ghi lý do và chuyển trạng thái connectivity; cho recovery layer xử lý nếu phù hợp. |
| Biết channel đóng | `channel.addShutdownListener(listener)` | Channel đóng do ứng dụng, lỗi giao thức hoặc do connection đóng | Xác định có phải lỗi riêng của channel; dừng sử dụng channel đó. |
| Biết consumer bị broker hủy | `Consumer.handleCancel(tag)` | Broker gửi `basic.cancel` cho subscription | Ghi consumer tag/queue; lên lịch đánh giá đăng ký lại nếu không phải dừng có chủ đích. |
| Biết yêu cầu hủy của client đã hoàn tất | `Consumer.handleCancelOk(tag)` | Broker xác nhận `basic.cancel` do client gửi | Kết thúc subscription đã hủy; giải phóng state. |
| Biết consumer ngừng do channel/connection shutdown | `Consumer.handleShutdownSignal(tag, cause)` | Channel/connection liên quan đóng | Không xử lý như broker cancel thông thường; xét shutdown nguyên nhân gốc. |
| Biết connection bắt đầu và hoàn tất tự phục hồi | `RecoveryListener` trên đối tượng `Recoverable` | Automatic recovery được bật và gặp lỗi connection có thể phục hồi | Ghi trạng thái và chờ topology/consumer recovery, tránh tạo trùng subscription. |

RabbitMQ Java Client cung cấp `DefaultConsumer` để kế thừa và override các phương thức consumer trên. Nếu dùng overload `basicConsume` nhận `DeliverCallback` và `CancelCallback`, bạn nhận được callback giao message và broker cancel nhưng nên **đăng ký thêm shutdown listeners** trên connection/channel nếu muốn theo dõi cả nguyên nhân đóng.

### 3.1 `ShutdownSignalException` có những thông tin nào?

```java
connection.addShutdownListener(signal -> {
    System.out.println("Connection shutdown: " + signal);
    System.out.println("hard error: " + signal.isHardError());
    System.out.println("initiated by application: " + signal.isInitiatedByApplication());
    System.out.println("reason: " + signal.getReason());
});

channel.addShutdownListener(signal -> {
    System.out.println("Channel shutdown: " + signal);
    System.out.println("hard error: " + signal.isHardError());
    System.out.println("initiated by application: " + signal.isInitiatedByApplication());
    System.out.println("reason: " + signal.getReason());
});
```

| Thuộc tính | Diễn giải |
|---|---|
| `isHardError()` | Lỗi/đóng ở cấp **connection** (`true`) hay cấp **channel** (`false`). Chữ *hard* chỉ **phạm vi**, không phải thước đo mức độ nghiêm trọng của nghiệp vụ. |
| `isInitiatedByApplication()` | Dấu hiệu đóng do ứng dụng/client chủ động, cần phân biệt với đóng từ broker hoặc mất kết nối. |
| `getReason()` | Method AMQP đóng từ phía giao thức nếu có, chẳng hạn `AMQP.Channel.Close` hoặc `AMQP.Connection.Close`; một số lỗi mất mạng có thể **không có** method đóng từ broker. |
| `getCause()` / `toString()` | Thông tin ngoại lệ/chuỗi mô tả để điều tra, chẳng hạn lỗi I/O hoặc nguyên nhân liên quan. |

Nếu `getReason()` là `AMQP.Channel.Close` hoặc `AMQP.Connection.Close`, có thể đọc `replyCode` và `replyText`:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.ShutdownSignalException;

static void describeShutdown(ShutdownSignalException s) {
    System.out.println("hard=" + s.isHardError()
            + ", byApplication=" + s.isInitiatedByApplication());

    Object reason = s.getReason();
    if (reason instanceof AMQP.Channel.Close close) {
        System.out.println("channel reply=" + close.getReplyCode()
                + " / " + close.getReplyText());
    } else if (reason instanceof AMQP.Connection.Close close) {
        System.out.println("connection reply=" + close.getReplyCode()
                + " / " + close.getReplyText());
    } else {
        System.out.println("reason=" + reason);
    }
}
```

**Không chỉ dựa vào exception class.** Ví dụ `ShutdownSignalException` có thể xuất hiện trong nhiều tình huống khác nhau; cần kết hợp phạm vi, nguồn khởi xướng, reply code và ngữ cảnh sự kiện.

### 3.2 Những reply code phổ biến

| Reply code | Tên thường thấy | Ngữ cảnh gợi ý | Cách xử lý |
|---|---|---|---|
| `404` | `NOT_FOUND` | Dùng `queue.declare-passive` với queue chưa tồn tại, consume queue không tồn tại hoặc truy cập tài nguyên thiếu. | Sửa topology/tên queue; channel bị đóng cần tạo **channel mới**. |
| `403` | `ACCESS_REFUSED` | User không có quyền cần thiết với exchange/queue/vhost. | Sửa phân quyền/configuration trước khi retry; không loop liên tục. |
| `405` | `RESOURCE_LOCKED` | Tài nguyên exclusive đang thuộc kết nối khác. | Kiểm tra quyền sở hữu queue và hợp đồng exclusive; không cố chiếm tài nguyên bằng reconnect liên tục. |
| `406` | `PRECONDITION_FAILED` | Khai báo queue/exchange cùng tên nhưng khác thuộc tính; ACK sai delivery tag hoặc lỗi điều kiện protocol. | Sửa cấu hình và logic; thay channel sau lỗi. |
| `320` | `CONNECTION_FORCED` | Broker/admin yêu cầu đóng connection. | Xác định lý do vận hành và chính sách reconnect phù hợp. |
| `541` | `INTERNAL_ERROR` | Broker báo lỗi nội bộ. | Kiểm tra log node, cảnh báo và khả năng phục hồi; ghi sự kiện để điều tra. |

Những reply code là **ví dụ thường gặp**, không phải bảng ánh xạ duy nhất giữa lỗi và tầng đóng. Phân tích chính xác dựa trên dữ liệu `ShutdownSignalException`, log broker và thao tác thực tế. Với mất mạng đột ngột, bạn có thể không nhận được một `replyText` chuẩn từ broker.

## 4. Ba dòng sự kiện khác nhau

### 4.1 Đóng channel do lỗi giao thức

Ví dụ ứng dụng cố khai báo thụ động một queue không tồn tại:

```mermaid
sequenceDiagram
    participant A as Java app
    participant CH as Channel
    participant B as RabbitMQ
    A->>CH: queueDeclarePassive("missing.q")
    CH->>B: queue.declare(passive=true)
    B-->>CH: channel.close(404 NOT_FOUND)
    CH-->>A: ShutdownListener / ShutdownSignalException
    Note over A,B: Connection còn mở, channel cũ đóng
    A->>A: Sửa nguyên nhân + tạo channel mới khi cần
```

Channel lỗi không tự hồi sinh khi connection vẫn đang mở. Bất kỳ lời gọi tiếp theo trên channel đã đóng có thể ném `AlreadyClosedException`. Không bắt exception rồi lặp lại cùng lời gọi trên **chính channel cũ**.

### 4.2 Connection bị đóng hoặc mất mạng

```mermaid
sequenceDiagram
    participant A as Java app
    participant C as AMQP Connection
    participant B as RabbitMQ
    A->>C: channel + active consumers
    Note over C,B: Mất mạng / node restart / broker đóng connection
    C-->>A: Connection shutdown callback
    C-->>A: Channel / consumer shutdown callbacks
    Note over A: Delivery chưa ACK có thể được requeue
    opt Automatic recovery được bật và điều kiện phục hồi được đáp ứng
        A->>B: Kết nối lại sau khoảng retry
        B-->>A: RecoveryListener callbacks
        Note over A,B: Khôi phục channel/topology/consumer theo cấu hình
    end
```

Sự kiện connection shutdown và các channel shutdown liên quan có thể sinh **nhiều log cho cùng một lỗi gốc**. Hệ thống giám sát nên phân biệt nguyên nhân gốc ở connection với hệ quả ở các channel.

### 4.3 Broker hủy consumer, channel vẫn mở

```mermaid
sequenceDiagram
    participant A as Java Consumer
    participant B as RabbitMQ
    participant Q as Queue
    A->>B: basic.consume(queue)
    B-->>A: basic.consume-ok(consumerTag)
    Note over B,Q: Queue bị xóa / broker hủy subscription
    B-->>A: basic.cancel(consumerTag)
    A->>A: Consumer.handleCancel(tag)
    Note over A,B: Channel có thể còn mở; không có connection shutdown
    A->>A: Ghi nhận consumer INACTIVE
    A->>A: Chờ topology hợp lệ rồi đăng ký lại nếu cần
```

Để nhận thông báo hủy từ broker, client cần thương lượng **consumer cancellation notifications** với RabbitMQ (`consumer_cancel_notify`). RabbitMQ Java Client hỗ trợ tính năng này. Nếu ứng dụng **tự** gọi `basicCancel(tag)`, luồng xác nhận bình thường đi qua `handleCancelOk`, không phải `handleCancel`.

## 5. Ví dụ Java hoàn chỉnh: quan sát cả ba nhóm thông báo

Ví dụ sau dùng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), Java 17+, một queue dành riêng cho bài lab, và một connection/channel. Có thể dùng dependency 5.x đã được xác thực tương thích với môi trường RabbitMQ của bạn. Đoạn code độc lập giúp quan sát callback; trong hệ thống production nên tích hợp lifecycle với một thành phần giám sát, logging và retry tập trung.

**Chuẩn bị:** RabbitMQ đang chạy tại `127.0.0.1:5672` (hoặc thay bằng biến môi trường), có user với quyền configure/read/write trên vhost `/`. Đảm bảo queue tên `lab.lifecycle.events.q` chưa chứa dữ liệu cần giữ.

### 5.1 Mã nguồn `LifecycleDemo.java`

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DefaultConsumer;
import com.rabbitmq.client.Envelope;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class LifecycleDemo {
    private static final String QUEUE = "lab.lifecycle.events.q";

    static String env(String key, String fallback) {
        String value = System.getenv(key);
        return (value == null || value.isBlank()) ? fallback : value;
    }

    static void report(String source, ShutdownSignalException signal) {
        System.out.printf("[%s] hard=%s, byApp=%s%n",
                source,
                signal.isHardError(),
                signal.isInitiatedByApplication());

        Object reason = signal.getReason();
        if (reason instanceof AMQP.Channel.Close close) {
            System.out.printf("  Channel.Close code=%d text=%s%n",
                    close.getReplyCode(), close.getReplyText());
        } else if (reason instanceof AMQP.Connection.Close close) {
            System.out.printf("  Connection.Close code=%d text=%s%n",
                    close.getReplyCode(), close.getReplyText());
        } else {
            System.out.println("  Reason: " + reason);
        }
    }

    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "watch" : args[0];
        if (!mode.equals("watch")
                && !mode.equals("cancel")
                && !mode.equals("channel-close")
                && !mode.equals("connection-close")
                && !mode.equals("channel-error")) {
            System.out.println(
                    "Usage: java LifecycleDemo " +
                    "[watch|cancel|channel-close|connection-close|channel-error]");
            return;
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));

        // Bật tường minh để người học thấy vai trò recovery.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5000);
        factory.setRequestedHeartbeat(30);

        try (Connection connection = factory.newConnection("lifecycle-lab");
             Channel channel = connection.createChannel()) {

            connection.addShutdownListener(
                    signal -> report("CONNECTION SHUTDOWN", signal));
            channel.addShutdownListener(
                    signal -> report("CHANNEL SHUTDOWN", signal));

            if (connection instanceof Recoverable recoverable) {
                recoverable.addRecoveryListener(new RecoveryListener() {
                    @Override
                    public void handleRecoveryStarted(Recoverable ignored) {
                        System.out.println("[RECOVERY STARTED]");
                    }

                    @Override
                    public void handleRecovery(Recoverable ignored) {
                        System.out.println("[RECOVERY COMPLETED]");
                    }
                });
            }

            // Queue chỉ dùng cho bài lab, cần tồn tại khi subscribe.
            channel.queueDeclare(QUEUE, true, false, false, null);

            DefaultConsumer consumer = new DefaultConsumer(channel) {
                @Override
                public void handleDelivery(String consumerTag,
                                           Envelope envelope,
                                           AMQP.BasicProperties properties,
                                           byte[] body) throws IOException {
                    String text = new String(body, StandardCharsets.UTF_8);
                    System.out.println("[DELIVERY] " + text);

                    // Đơn giản hóa nghiệp vụ: coi việc in payload là xử lý xong.
                    // Với ứng dụng thực, ACK sau khi transaction đã thành công.
                    getChannel().basicAck(envelope.getDeliveryTag(), false);
                }

                @Override
                public void handleCancel(String consumerTag) throws IOException {
                    // Hủy do broker gửi tới; channel chưa chắc đã đóng.
                    System.out.println("[SERVER CANCEL] tag=" + consumerTag);
                    System.out.println("  Consumer no longer subscribed.");
                }

                @Override
                public void handleCancelOk(String consumerTag) {
                    // Broker phản hồi yêu cầu basicCancel của client.
                    System.out.println("[CLIENT CANCEL OK] tag=" + consumerTag);
                }

                @Override
                public void handleShutdownSignal(
                        String consumerTag, ShutdownSignalException signal) {
                    report("CONSUMER SHUTDOWN tag=" + consumerTag, signal);
                }
            };

            String tag = channel.basicConsume(QUEUE, false, consumer);
            System.out.println("Listening to " + QUEUE + ", tag=" + tag);
            System.out.println("Mode: " + mode);

            switch (mode) {
                case "cancel" -> {
                    channel.basicCancel(tag);
                    System.out.println("Requested client-side cancellation.");
                }
                case "channel-close" -> {
                    channel.close();   // Đóng có chủ đích.
                    System.out.println("Channel closed by application.");
                }
                case "connection-close" -> {
                    connection.close(); // Đóng có chủ đích.
                    System.out.println("Connection closed by application.");
                }
                case "channel-error" -> {
                    String missing = "lab.missing." + UUID.randomUUID();
                    try {
                        channel.queueDeclarePassive(missing);
                    } catch (IOException expected) {
                        System.out.println(
                                "Expected failure: queue does not exist.");
                    }
                    System.out.println(
                            "Observe channel shutdown; connection can remain open.");
                }
                case "watch" -> System.out.println(
                        "Watch events; remove the lab queue from another terminal " +
                        "to demonstrate broker cancellation.");
                default -> throw new IllegalStateException("Unsupported mode");
            }

            System.out.println("Press Enter to stop this demo...");
            System.in.read();
        }
    }
}
```

**Điểm cần chú ý trong code:**

- `connection.addShutdownListener` và `channel.addShutdownListener` quan sát **hai đối tượng khác nhau**. Một sự kiện connection mất có thể kích hoạt cả hai listener.
- `handleCancel` là notification từ broker. Handler chỉ ghi nhận consumer không còn được đăng ký; trong ứng dụng thật cần chuyển trạng thái, báo health và lên kế hoạch sửa topology/re-subscribe.
- `handleCancelOk` xác nhận yêu cầu `basicCancel` do client gửi. Không tự hồi phục một consumer đã bị ứng dụng chủ động hủy.
- `handleShutdownSignal` nhận lý do consumer bị ngừng do channel/connection shutdown. Tránh nhầm với broker cancel riêng lẻ.
- `RecoveryListener` quan sát vòng khôi phục của connection tự động. Không khởi tạo một publisher/consumer thứ hai một cách mù quáng khi **topology recovery** đã được bật.
- `queueDeclarePassive(missing)` **cố ý** gây lỗi `404 NOT_FOUND` và đóng channel để quan sát; chỉ chạy trong môi trường thử nghiệm. Channel sau lỗi không thể tái sử dụng.
- Trong chế độ `channel-close` hoặc `connection-close`, đóng bởi ứng dụng là **hành vi bình thường**; tự động phục hồi connection không nhằm đảo ngược lệnh đóng có chủ đích.

**Lưu ý về đồng thời:** Java AMQP `Channel` không nên được dùng đồng thời tùy tiện từ nhiều thread. Lab này thực hiện các thao tác đóng/hủy khi queue rỗng; nếu có message đang xử lý, hãy phối hợp shutdown với luồng xử lý và tránh ACK hay publish đồng thời trên cùng channel chưa được đồng bộ. Handler callback cần kết thúc nhanh, tránh chặn I/O lâu hay sleep trực tiếp.

### 5.2 Chạy lần lượt những tình huống nào?

Dùng dependency `com.rabbitmq:amqp-client` trong dự án Maven/Gradle hiện có, hoặc chuẩn bị một Java project nhỏ với Maven. Ví dụ nếu cấu hình `exec-maven-plugin` và đặt lớp vào package `demo`, sửa khai báo package phù hợp rồi chạy các mode qua `-Dexec.args`; cũng có thể compile/run theo công cụ build của bạn.

| Mode | Lệnh/điều kiện | Dấu hiệu cần quan sát |
|---|---|---|
| `watch` | Khởi động; queue còn tồn tại, consumer đang nghe | Không có shutdown/cancel bất thường. |
| `cancel` | Client gọi `channel.basicCancel(tag)` | `[CLIENT CANCEL OK]`; connection/channel vẫn mở cho tới khi dừng demo. |
| `channel-close` | Client gọi `channel.close()` | `[CHANNEL SHUTDOWN]` và consumer shutdown; `byApp=true` ở tín hiệu chủ động. |
| `connection-close` | Client gọi `connection.close()` | Connection shutdown; các channel phụ thuộc cũng đóng. |
| `channel-error` | Passive declare queue ngẫu nhiên không tồn tại | Lỗi `404`, channel shutdown; không nhất thiết có connection shutdown. |
| `watch` + xóa queue lab | Xóa queue `lab.lifecycle.events.q` từ node khác/Management UI | `[SERVER CANCEL]`; có thể không có channel shutdown. |

Để chạy mode `watch` với queue lab dùng riêng và gửi message vào queue khi consumer còn hoạt động, có thể publish qua Management UI vào **default exchange**, routing key `lab.lifecycle.events.q`. Khi message được xử lý xong, consumer gửi `basicAck`.

### 5.3 Mô phỏng broker cancel bằng thao tác an toàn

Chỉ thao tác với queue **riêng cho lab**, không xóa queue production.

1. Chạy chương trình với mode `watch`, giữ terminal mở.
2. Vào RabbitMQ Management UI → **Queues and Streams** → `lab.lifecycle.events.q` và xác nhận đó là queue thử nghiệm, không còn dữ liệu cần giữ.
3. Xóa queue thử nghiệm từ UI, hoặc dùng CLI trên node:

   ```bash
   rabbitmqctl delete_queue -p / lab.lifecycle.events.q
   ```

   Nếu RabbitMQ trong Docker:

   ```bash
   docker exec rabbitmq-lab rabbitmqctl delete_queue -p / lab.lifecycle.events.q
   ```

4. Quan sát callback `[SERVER CANCEL]` của consumer. Connection và channel có thể vẫn hoạt động; không kỳ vọng có `[CONNECTION SHUTDOWN]`.
5. Nhấn Enter để đóng demo, sau đó chạy lại `watch` nếu muốn tạo lại queue mới bằng `queueDeclare`.

Lệnh `delete_queue` sẽ **xóa queue và các message còn nằm trong queue**. Bởi vậy phải kiểm tra tên queue, vhost và nội dung trước khi thực hiện. Đây là tình huống nhân tạo để học callback, không phải giải pháp vận hành khi một consumer không nhận được message.

### 5.4 Cách tạo lỗi channel mà không đóng connection

Chạy mode `channel-error`. Lời gọi `queueDeclarePassive` trên tên queue ngẫu nhiên không tồn tại làm broker trả `channel.close` với `404 NOT_FOUND`. Bạn sẽ thấy:

```text
[CHANNEL SHUTDOWN] hard=false, byApp=false
  Channel.Close code=404 text=NOT_FOUND ...
[CONSUMER SHUTDOWN tag=...] ...
Expected failure: queue does not exist.
Observe channel shutdown; connection can remain open.
```

Đây là **ví dụ diễn giải**, thứ tự callback và nội dung log có thể khác đôi chút theo client, thư viện và lịch thực thi. Quan trọng nhất: **connection có thể còn sống, channel đã đóng**. Ứng dụng muốn tiếp tục gửi/nhận trên connection này phải tạo một channel khác và thiết lập lại những subscription cần thiết sau khi sửa nguyên nhân.

## 6. Chiến lược phục hồi đúng theo loại sự kiện

Dùng cây quyết định sau trước khi bắt đầu reconnect hoặc re-subscribe:

```mermaid
flowchart TD
    A["Nhận lifecycle event"] --> B{"Connection thực sự đã đóng?"}
    B -->|"Có"| C{"Do ứng dụng chủ động dừng?"}
    C -->|"Có"| D["Đóng tài nguyên, ghi log mức phù hợp\nKhông reconnect"]
    C -->|"Không"| E["Đánh dấu degraded\nDùng automatic recovery hoặc reconnect có backoff"]
    E --> F["Đánh giá recovery hoàn tất\nXác minh channel, consumer và topology"]
    B -->|"Không"| G{"Channel đã đóng?"}
    G -->|"Có"| H["Phân tích reply code, sửa nguyên nhân\nTạo channel mới + đăng ký lại nếu cần"]
    G -->|"Không"| I{"Consumer bị broker cancel?"}
    I -->|"Có"| J["Đánh dấu subscription đã hủy\nKiểm tra queue/topology và chính sách resubscribe"]
    I -->|"Không"| K["Có thể là client basicCancel thành công\nhoặc sự kiện khác: không suy đoán lỗi"]
```

### 6.1 Khi mất connection

Các bước hợp lý:

1. Ghi **một sự kiện gốc** cho connection (node/host/vhost, tên connection, lý do và thời điểm), giảm log trùng từ nhiều channel.
2. Chuyển trạng thái health của publisher/consumer phù hợp, tránh tuyên bố ứng dụng đang nhận message bình thường.
3. Nếu dùng RabbitMQ Java Client với **automatic recovery**, để thư viện thiết lập lại connection, channel, topology và consumer theo cấu hình. Theo dõi `RecoveryListener` để biết lúc bắt đầu và kết thúc.
4. Đừng tạo vòng reconnect thứ hai song song lên chính đối tượng/consumer được tự động phục hồi. Nếu tự quản lý kết nối thủ công, tắt auto recovery ở tầng tương ứng để có một đơn vị sở hữu lifecycle rõ ràng.
5. Sau khi hồi phục, xác minh exchange/queue/binding thực sự tồn tại và consumer đang hoạt động. Đừng coi callback recovery complete là bằng chứng mọi queue/quorum/đầu cuối đã đủ điều kiện phục vụ.
6. Dùng retry **có giới hạn tốc độ, backoff và jitter**; phân biệt mất mạng tạm thời với lỗi cấu hình quyền/vhost hoặc topology.

**Phạm vi automatic recovery:** cơ chế này thường được kích hoạt bởi lỗi connection có thể khôi phục; **không** tự sửa một channel-level protocol exception như `406 PRECONDITION_FAILED` hoặc một consumer bị broker hủy độc lập khi connection vẫn khỏe. Nó cũng không khởi tạo lại connection mà ứng dụng đã chủ động đóng.

### 6.2 Khi channel đóng do lỗi giao thức

- Xác định `replyCode` và thao tác gần nhất. `404` khi queue thiếu có cách xử lý khác `406` vì sai thuộc tính queue hoặc ACK không hợp lệ.
- Không sử dụng lại channel đã đóng. Sau khi sửa lỗi, tạo **channel mới** từ connection còn sống hoặc để connection factory/framework quản lý.
- Nếu channel trước đó đang chứa consumer, cần khôi phục đăng ký phù hợp; nếu là channel publisher, cần xem những publish chưa được confirm là **chưa xác định kết quả**.
- Tránh đổ lỗi cho broker hoặc restart toàn node nếu nguyên nhân là topology/ứng dụng sai. Reconnect không thay được việc sửa `queueDeclare` với sai kiểu, durable flag hay arguments.

Ví dụ sai dễ lặp:

```java
try {
    channel.queueDeclarePassive("missing.q");
} catch (Exception ignored) {
    // SAI: channel có thể đã bị broker đóng.
}
channel.basicPublish("", "real.q", null, payload); // có thể AlreadyClosedException
```

Hướng tiếp cận đúng: xử lý nguyên nhân và **tạo channel khác** nếu connection vẫn mở; xây dựng lại phần topology/subscription cần thiết.

### 6.3 Khi broker hủy consumer

Một callback `handleCancel` có thể đến mà không có lỗi connection. Hướng xử lý:

1. Đánh dấu consumer tag/queue đã **inactive**; cập nhật metric về số subscription đang hoạt động.
2. Kiểm tra queue còn tồn tại hay bị xóa, chính sách vận hành có cho phép ứng dụng tự tạo lại queue hay không, và có việc bảo trì/chuyển trạng thái đang diễn ra không.
3. Nếu queue phải do hạ tầng quản lý, **chờ** hệ thống tạo lại topology trước khi subscribe. Nếu ứng dụng được quyền quản lý queue, khai báo lại với thuộc tính đồng nhất.
4. Re-subscribe qua channel hợp lệ (channel cũ nếu vẫn mở, hoặc channel mới nếu đã đóng), lưu lại **consumer tag mới** nếu broker cấp mới.
5. Đặt thời gian chờ và giới hạn số lần thử; nhiều lần `basicConsume` mà không quản lý tag có thể tạo trùng consumer cùng xử lý một queue.

**Tránh tạo queue khi đang có thay đổi chủ đích:** nếu hạ tầng xóa queue vì migrate/chuyển ứng dụng, tự tái tạo ngay có thể đi ngược quy trình vận hành. Chính sách resubscribe cần do nhóm sở hữu topology quyết định.

### 6.4 Khi ứng dụng chủ động hủy hoặc đóng

Trong shutdown bình thường:

- Dừng nhận tác vụ mới theo cơ chế listener/container, chờ xử lý message đang thực hiện theo deadline hợp lý.
- ACK các message **đã xử lý thành công**; với message chưa hoàn thành, theo chiến lược nghiệp vụ phù hợp, tránh ACK trước.
- Gọi `basicCancel` cho consumer cần dừng; đóng channel, rồi đóng connection sau khi hoàn tất.
- Ghi log “normal shutdown” thay vì bắn cảnh báo lỗi cho `isInitiatedByApplication=true`.
- Không restart một consumer ngay sau khi đã nhận `handleCancelOk` vì chính ứng dụng muốn dừng nó.

## 7. Ảnh hưởng đến độ tin cậy message

### 7.1 Consumer acknowledgement chưa gửi

RabbitMQ giữ delivery trong trạng thái `Unacked` khi sử dụng manual acknowledgement (`autoAck=false`). Nếu channel/connection đóng trước khi broker nhận ACK, broker có thể **requeue** và giao lại message cho consumer khác hoặc cho chính ứng dụng sau khi hồi phục.

Tình huống:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant DB as Database
    B->>C: deliver(eventId=evt-123)
    C->>DB: Commit thay đổi nghiệp vụ
    DB-->>C: Commit OK
    Note over C,B: Connection mất trước khi ACK tới broker
    B->>B: Requeue delivery chưa ACK
    B->>C: Redeliver(evt-123) sau khi consumer phục hồi
    C->>DB: Kiểm tra eventId đã xử lý
    DB-->>C: Đã xử lý - bỏ qua tác dụng phụ
    C-->>B: basic.ack
```

**Hệ quả:** cơ chế thường đạt **at-least-once delivery**, không bảo đảm xử lý nghiệp vụ đúng một lần. Muốn tránh trừ tiền/gửi email hai lần cần **idempotency** theo `eventId`/`messageId`, ví dụ đánh dấu event đã xử lý trong cùng transaction với tác vụ nghiệp vụ.

Không ACK một message vừa nhận nếu chưa biết nghiệp vụ thành công. Nếu xử lý thất bại, dùng NACK/reject và cơ chế retry, DLX, backoff được thiết kế riêng; không requeue lập tức vô hạn.

### 7.2 Publisher confirm chưa có kết quả

Khi connection/channel publisher đóng trong lúc còn publish **chưa được confirm**, không thể mặc định tất cả publish ấy đều thất bại hoặc đều đã vào queue. Có thể broker đã ghi nhận message nhưng ACK confirm chưa tới publisher.

Quy trình gửi đáng tin cậy thường gồm:

- Theo dõi publish sequence number, confirm ACK/NACK và các message chưa có confirm, trong phạm vi **channel gửi**.
- Khi mất connection, coi những publish chưa xác nhận là **trạng thái chưa biết** và retry có kiểm soát với định danh message/event ổn định.
- Nếu dùng `mandatory=true`, theo dõi thêm `basic.return` cho trường hợp không được định tuyến; publisher confirm ACK không đồng nghĩa có consumer nhận hoặc xử lý.
- Consumer phải chịu được message trùng; tại giao điểm với DB, có thể cần transactional outbox/inbox tùy yêu cầu nhất quán.

Không chuyển message trong `Unacked` sang `Ready` bằng cách can thiệp quản trị chỉ để làm đẹp dashboard khi chưa hiểu tác động của việc đóng consumer/channel.

### 7.3 Tình huống nhiều consumer cùng queue

Nếu có ba consumer cạnh tranh nhận message trên một queue và một consumer bị hủy:

- Hai consumer còn lại có thể tiếp tục nhận message.
- Nếu consumer bị hủy do channel/connection đóng, delivery chưa ACK của nó có thể được requeue để consumer khác xử lý.
- Nếu broker chủ động cancel subscription trong khi channel còn mở, cần kiểm tra nguyên nhân và trạng thái delivery trước khi kết luận requeue; không mặc định mọi `handleCancel` đều tạo lại connection.
- RabbitMQ management có thể cho thấy consumer count giảm, trong khi channel count vẫn chưa giảm.

Với **Single Active Consumer**, khi consumer active biến mất, broker có thể chuyển quyền nhận cho consumer standby. Cần hiểu cơ chế này theo queue type và cấu hình hiện tại; nó không thay thế logic xử lý callback ở ứng dụng.

## 8. Triển khai với Spring AMQP

Spring AMQP thường quản lý `Connection`, `Channel` và vòng đời listener qua `CachingConnectionFactory`, `SimpleRabbitListenerContainerFactory` hoặc `DirectRabbitListenerContainerFactory`.

Ví dụ listener nghiệp vụ:

```java
@Component
public class PaymentListener {

    @RabbitListener(queues = "payments.events.q")
    public void onMessage(String payload) {
        // Thực hiện nghiệp vụ idempotent.
        // Listener container quản lý việc gọi và ACK theo acknowledge mode.
        System.out.println(payload);
    }
}
```

Điểm khác khi dùng Spring:

1. **Không tự đóng** connection/channel do `CachingConnectionFactory` và container đang quản lý từ bên trong `@RabbitListener`.
2. Theo dõi health, connection lifecycle, consumer failures và các **ApplicationEvent** mà container phát ra (tùy phiên bản Spring AMQP và loại container). Có thể dùng `ConnectionListener`/`ChannelListener` nếu cần theo dõi lifecycle chi tiết.
3. Listener container thường có cơ chế khởi động lại consumer/kết nối với chính sách recovery của Spring. Tránh xây thêm một loop `basicConsume`/`newConnection` trên cùng tài nguyên khi framework đã sở hữu việc phục hồi.
4. Khi queue thiếu, kiểm tra cấu hình về hành vi thiếu queue, ví dụ `missingQueuesFatal` và retry/recovery interval của listener container. Chỉ chọn tự khôi phục khi phù hợp trách nhiệm quản lý topology.
5. Trong Spring, ACK **có thể** do framework tự thực hiện tùy acknowledge mode (`AUTO`, `MANUAL`, `NONE`). Với `MANUAL`, listener phải ACK/NACK thông qua channel theo quy tắc phù hợp; với `AUTO`, callback xử lý lỗi có thể ảnh hưởng requeue/reject theo chính sách container và error handler.
6. Dùng Micrometer/Actuator và event/log của framework để giám sát consumer hoạt động; không suy diễn mọi Spring event thành native `ShutdownListener` một-một.

**Ví dụ khái niệm:** khi listener container phát sự kiện consumer thất bại do queue mất, cần ghi nhận queue, consumer và nguyên nhân, rồi để **container** thực hiện recovery theo cấu hình. Nếu đội vận hành cố ý xóa queue phục vụ migration, cần phối hợp chính sách thay vì để ứng dụng liên tục tạo lại.

## 9. Quan sát trên broker và hệ thống giám sát

Các tín hiệu quan trọng:

| Nguồn | Quan sát | Giúp trả lời |
|---|---|---|
| Java log của `ShutdownListener` | `hard`, `initiatedByApplication`, `replyCode`, `replyText` | Connection hay channel? lỗi cấu hình/giao thức hay dừng chủ động? |
| Java log của `handleCancel` | Queue, consumer tag, thời điểm, recovery state | Broker đã hủy subscription nào? |
| Java log của `RecoveryListener` | Bắt đầu/kết thúc recovery | Connection đã qua vòng khôi phục chưa? |
| Management UI → Connections | Số connection, thời gian, client, trạng thái | Connection có mất hàng loạt hay chỉ một client? |
| Management UI → Channels | Số channel, số consumer, Unacked | Một channel bị đóng hoặc tăng bất thường? |
| Management UI → Queues and Streams | Consumers, Ready, Unacked, redelivery | Queue còn tồn tại, consumer count và backlog thay đổi thế nào? |
| Broker logs | Protocol close, auth/access, network/heartbeat, alarms | Broker báo nguyên nhân gì? |

Một số lệnh CLI để đối chiếu từ **node RabbitMQ**:

```bash
# Liệt kê consumer trong vhost "/"
rabbitmqctl list_consumers -p /

# Số consumer và message của các queue
rabbitmqctl list_queues -p / name consumers messages_ready messages_unacknowledged

# Trạng thái node và listener
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -s listeners
```

Với Docker, thêm `docker exec rabbitmq-lab` trước lệnh nếu đó là tên container của bạn. Nếu không có quyền truy cập node, Management HTTP API có các nhóm endpoint dành cho connections, channels và consumers, nhưng phải dùng tài khoản đủ quyền và tránh truy vấn dồn dập.

### Những metric nên thiết kế ở ứng dụng

- `rabbitmq_connection_recovery_attempts_total` và thời gian từ lỗi tới phục hồi.
- Số **active consumers** theo queue/service và tổng số broker cancel.
- Số channel shutdown theo `replyCode`, phân biệt đóng chủ động.
- Số publish chưa confirm và thời gian confirm.
- Backlog Ready/Unacked, tỷ lệ redelivery, tốc độ xử lý và retry/DLQ.
- Ngưỡng cảnh báo khi consumer dự kiến là 1 nhưng hiện tại là 0 quá khoảng chờ chấp nhận được.

**Bảo mật log:** ghi tên node, vhost, channel/consumer tag và reply code để điều tra; tránh ghi mật khẩu, tokens hoặc toàn bộ payload chứa dữ liệu nhạy cảm.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Thấy consumer không nhận message rồi restart cả broker ngay | Gây gián đoạn các dịch vụ khác và che mất lỗi topology. | Kiểm tra consumer tag, queue, channel, connection và callback trước. |
| Trong `handleCancel` lập tức gọi `basicConsume` liên tục | Vòng lặp khi queue chưa tồn tại; có thể tạo consumer trùng. | Lên lịch phục hồi với backoff, kiểm tra topology và state. |
| Bắt `AlreadyClosedException` rồi retry trên cùng channel | Channel đã đóng vĩnh viễn theo vòng đời của nó. | Sửa nguyên nhân và tạo channel mới. |
| Dùng auto recovery của client đồng thời tự tạo nhiều connection mới | Duplicated subscriptions, leak channel/connection, xung đột ownership. | Một tầng duy nhất chịu trách nhiệm recovery. |
| Coi `handleCancelOk` là lỗi broker | Application vừa hủy consumer đúng ý định. | Phân biệt client cancel với server cancel. |
| Coi `isHardError=true` là lỗi nghiệp vụ nghiêm trọng hơn | Phân loại sai; mất root cause. | Đọc đây là phạm vi connection-level. |
| Coi connection recovery complete là end-to-end ready | Topology/queue/quorum/consumer có thể vẫn không khả dụng. | Kiểm tra subscription thực và readiness nghiệp vụ. |
| ACK ngay trong callback khi chưa xử lý xong | Có nguy cơ mất công việc sau lỗi ứng dụng. | ACK sau nghiệp vụ thành công; idempotency cho redelivery. |
| Tự re-publish mọi message khi connection đứt | Những publish đã tới broker có thể bị gửi trùng. | Theo dõi confirms và trạng thái chưa biết; idempotency. |
| Logging từng sự kiện hậu quả của một connection mất như lỗi riêng | Bão log và cảnh báo trùng khi hàng trăm channel cùng đóng. | Gom sự kiện theo connection/recovery attempt và gắn correlation ID. |

## 11. Bài thực hành đánh giá xử lý sự kiện

Làm từng tình huống trên broker lab có queue `lab.lifecycle.events.q` riêng. Ghi lại callback và kết quả broker. Không cần cố tình gây sự cố lên môi trường dùng chung.

| Thí nghiệm | Thao tác | Kết quả mong đợi | Kết luận phải giải thích |
|---|---|---|---|
| A. Dừng bình thường | `channel-close` | Channel shutdown, chủ động bởi client | Không tự recovery channel. |
| B. Dừng cả connection | `connection-close` | Connection shutdown và các channel liên quan kết thúc | Phạm vi ảnh hưởng lớn hơn channel. |
| C. Lỗi giao thức | `channel-error` | `404 NOT_FOUND`, channel đóng, connection còn sống | Phải sửa lý do và thay channel, không đơn thuần reconnect. |
| D. Client cancel | `cancel` | `handleCancelOk` | Dừng có chủ đích, không tự subscribe lại. |
| E. Broker cancel | `watch`, xóa queue lab có kiểm soát | `handleCancel` | Channel có thể còn mở; subscription không còn hợp lệ. |
| F. Mất mạng tạm thời (tùy chọn) | Thử trong mạng lab cô lập | Shutdown + recovery callbacks khi điều kiện phục hồi phù hợp | Phân biệt auto recovery với khởi tạo thủ công và lưu ý Unacked. |

**Mẫu biên bản:**

```text
Ngày thực hiện:
RabbitMQ node / vhost:
Tên connection:
Tên queue / consumer tag:
Tình huống:
Callback nhận được:
  Connection ShutdownListener: ...
  Channel ShutdownListener: ...
  Consumer handleCancel: ...
  Consumer handleCancelOk: ...
  Consumer handleShutdownSignal: ...
  RecoveryListener: ...
isHardError / isInitiatedByApplication:
AMQP reply code / reply text:
Queue consumers trước/sau:
Unacked/Ready trước/sau:
Phương án phục hồi:
Kết luận PASS / FAIL:
```

**Tiêu chí đạt:** phân loại đúng từng thí nghiệm, giải thích phạm vi tác động, nêu được callback tương ứng và không đề xuất một vòng reconnect vô hạn cho mọi sự kiện. Với thí nghiệm F, cần thực hiện trên môi trường kiểm soát để không ảnh hưởng hệ thống khác.

## 12. Câu hỏi tự kiểm tra

1. Một channel nhận `406 PRECONDITION_FAILED`, còn connection hoạt động: có thể dùng lại channel đó không? Phải sửa điều gì?
2. Vì sao mất một connection có thể khiến hàng chục consumer cùng phát sinh callback shutdown?
3. `handleCancel` khác `handleCancelOk` về bên khởi xướng thế nào?
4. Broker xóa queue; consumer nhận `handleCancel` nhưng không nhận connection shutdown: có mâu thuẫn không?
5. `ShutdownSignalException.isHardError()` có phải nói lỗi nghiêm trọng hơn hay nói phạm vi connection/channel?
6. Khi client Java bật automatic recovery, nó có tự sửa một lần `queueDeclarePassive` trả `404` trong connection vẫn mở không?
7. Vì sao ứng dụng không nên khởi tạo thêm consumer ngay mỗi khi `RecoveryListener` báo hoàn tất mà chưa xem topology recovery?
8. Consumer đã commit dữ liệu nhưng mất connection trước ACK có thể gây hệ quả gì? Thiết kế xử lý thế nào?
9. Publisher chưa nhận confirm trước khi connection mất: có chắc message chưa tới broker không?
10. Với Spring AMQP, thành phần nào thường quản lý việc khởi tạo lại listener và đóng channel?
11. Khi consumer count giảm còn 0 nhưng channel count không giảm, sự kiện nào có thể giải thích?
12. Thông tin tối thiểu nên ghi log để điều tra broker cancel là gì?

**Gợi ý đáp án:** (1) Không; sửa topology/điều kiện gây `406` rồi tạo channel mới. (2) Các channel phụ thuộc connection cùng bị ảnh hưởng. (3) `handleCancel` thường do broker; `handleCancelOk` xác nhận client `basicCancel`. (4) Không; hủy subscription riêng lẻ không nhất thiết đóng channel. (5) Phạm vi. (6) Không; channel-level protocol error không được connection auto recovery sửa. (7) Có thể tạo đăng ký trùng. (8) Redelivery và xử lý trùng; idempotency. (9) Không; trạng thái chưa biết. (10) Connection factory/listener container. (11) Broker cancel hoặc client cancel subscription. (12) Queue, vhost, consumer tag, connection/channel, thời điểm, trạng thái và nguyên nhân liên quan.

## 13. Tài liệu tham khảo

Tài liệu nền tảng để tiếp tục tìm hiểu (kiểm tra phiên bản API với dependency đang dùng):

- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — channel, consumers, shutdown listener và automatic recovery.
- [RabbitMQ Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — delivery acknowledgement và publish confirm.
- [RabbitMQ Consumers](https://www.rabbitmq.com/docs/consumers) — consumer cancellation, consumer lifecycle, exclusive/single active consumer.
- [RabbitMQ AMQP 0-9-1 Protocol Extensions](https://www.rabbitmq.com/docs/extensions) — consumer cancel notify và các phần mở rộng giao thức.
- [RabbitMQ Reliability Guide](https://www.rabbitmq.com/docs/reliability) — kết nối, sự cố, redelivery và phục hồi.
- [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring) — health, metrics, log và trạng thái vận hành.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — connection factory, listener container và recovery.

> **Kết nối với kiến trúc hệ thống:** một connection, một channel và một consumer là ba thực thể có vòng đời riêng. Xử lý đúng thông báo shutdown/cancellation giúp các publisher/consumer Java hoặc Spring AMQP hồi phục có kiểm soát, không làm mất tín hiệu lỗi gốc và giữ được ý nghĩa của confirm, ACK, retry, dead-letter trong hệ thống nhắn tin bất đồng bộ.

