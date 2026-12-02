# Lỗi kết nối ban đầu và lỗi channel không được phục hồi giống nhau

Một ứng dụng Java gửi sự kiện thanh toán qua RabbitMQ có thể gặp hai lỗi bề ngoài giống nhau: lúc khởi động, `ConnectionFactory.newConnection()` không kết nối được đến broker; hoặc sau khi đã kết nối, một lệnh `queueDeclare` khiến `Channel` bị đóng. Nếu chỉ bật `setAutomaticRecoveryEnabled(true)` rồi chờ, cả hai lỗi đều có thể khiến ứng dụng ngừng hoạt động. **Automatic recovery không xử lý mọi tình huống mất kết nối và không tự sửa lỗi khai báo tài nguyên.**

Bài học thuộc chương **RabbitMQ Java Client**, dùng thư viện `com.rabbitmq:amqp-client` cho giao thức **AMQP 0-9-1** (các API `ConnectionFactory`, `Connection`, `Channel`). Cách xử lý có thể khác khi dùng Spring AMQP hoặc RabbitMQ Stream Java Client. Mục tiêu là xác định **lỗi xảy ra ở giai đoạn nào, đối tượng nào bị đóng và ai có trách nhiệm khắc phục**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt lỗi **kết nối lần đầu**, **mất kết nối sau khi đã hoạt động**, **lỗi channel** và **đóng kết nối có chủ đích**.
- Hiểu phạm vi của automatic connection recovery và topology recovery trong RabbitMQ Java Client.
- Viết vòng retry có giới hạn và backoff cho `newConnection()` khi dịch vụ khởi động.
- Nhận biết các lỗi `404 NOT_FOUND`, `406 PRECONDITION_FAILED`, `403 ACCESS_REFUSED` và `405 RESOURCE_LOCKED` ở cấp channel.
- Tạo channel mới sau khi xử lý nguyên nhân lỗi giao thức, thay vì chờ một channel đã đóng tự phục hồi.
- Quan sát shutdown/recovery qua listener, bảo vệ message bằng publisher confirms, manual acknowledgement và idempotency.

## 2. Bốn tình huống cần phân biệt

| Tình huống | Ví dụ | Phạm vi hỏng | Automatic recovery có tự xử lý? | Ứng dụng cần làm |
| --- | --- | --- | --- | --- |
| **Kết nối lần đầu thất bại** | Broker chưa mở cổng `5672`; DNS lỗi; timeout khi gọi `newConnection()` | Chưa có `Connection` hợp lệ | **Không** | Retry `newConnection()` với backoff, giới hạn, kiểm tra cấu hình |
| **Mất kết nối mạng sau khi đã kết nối** | Broker restart; TCP bị ngắt; mất heartbeat | Connection và các channel đang dùng connection | **Có**, khi đã bật và lỗi đáp ứng điều kiện recovery | Quan sát thời gian gián đoạn, xử lý publish thất bại và message được giao lại |
| **Lỗi giao thức tại channel** | Consume queue không tồn tại (`404`); khai báo sai thuộc tính queue (`406`) | Broker đóng **channel gây lỗi**; connection có thể vẫn sống | **Không** | Sửa nguyên nhân và tạo **channel mới**, khôi phục consumer theo chính sách ứng dụng |
| **Ứng dụng chủ động gọi `close()`** | Dừng dịch vụ bình thường | Connection hoặc channel được đóng có chủ đích | **Không** | Chỉ tạo lại khi ứng dụng thực sự muốn chạy tiếp |

Đây là ranh giới quyết định khi viết cơ chế resilience: một hệ thống chỉ khởi động được nếu có **initial connection retry**; một hệ thống cần chạy lâu phải có **network recovery**; còn lỗi sử dụng sai API hoặc sai cấu hình cần **sửa lỗi nghiệp vụ/triển khai** trước khi tiếp tục.

```mermaid
flowchart TD
    START["Ứng dụng khởi động"] --> CONNECT["factory.newConnection()"]
    CONNECT -->|"Thất bại"| INIT["Chưa có Connection<br/>App retry / kiểm tra lỗi"]
    CONNECT -->|"Thành công"| LIVE["Connection hoạt động<br/>Channel đã mở"]
    LIVE -->|"Mất TCP / heartbeat"| NET["Connection recovery<br/>Reconnect + recover channels/topology"]
    LIVE -->|"404 / 406 / 403 ở channel"| CH["Channel bị đóng<br/>Sửa nguyên nhân + tạo channel mới"]
    LIVE -->|"application.close()"| STOP["Đóng chủ đích<br/>Không auto-recover"]
    NET -->|"Khôi phục thành công"| LIVE
    INIT -->|"Retry hợp lệ thành công"| LIVE
```

## 3. Lỗi kết nối ban đầu: vì sao automatic recovery không chạy?

Khi gọi `factory.newConnection()`, Java Client phải mở socket, bắt tay AMQP, xác thực người dùng và truy cập vhost. **Chỉ sau khi phương thức trả về một `Connection` hợp lệ** thì ứng dụng mới có đối tượng mà cơ chế automatic recovery có thể quản lý.

Ví dụ, RabbitMQ bắt đầu khởi động chậm hơn ứng dụng:

```text
09:00:00  payment-service bắt đầu
09:00:01  newConnection() -> ConnectException: Connection refused
09:00:03  RabbitMQ chưa sẵn sàng
09:00:07  RabbitMQ mở cổng 5672
09:00:10  payment-service vẫn không có Connection nếu không retry
```

`factory.setAutomaticRecoveryEnabled(true)` **không thử lại lệnh `newConnection()` thất bại**. Recovery tự động được kích hoạt bởi sự cố xảy ra với **connection đã tạo thành công**; ngay lần gọi đầu tiên thất bại thì không có connection đang sống để phục hồi.

### 3.1. Những nguyên nhân thường gặp

| Dấu hiệu | Giả thuyết cần kiểm tra | Cách phản ứng |
| --- | --- | --- |
| `ConnectException: Connection refused` | Broker chưa chạy, sai host/port, port chưa được mở | Retry có backoff nếu là lỗi tạm; kiểm tra endpoint |
| `UnknownHostException` | DNS hoặc tên service sai | Kiểm tra DNS/service discovery; chỉ retry nếu DNS chưa sẵn sàng |
| `SocketTimeoutException` khi kết nối/bắt tay | Firewall, network path, broker quá tải | Giới hạn thời gian; quan sát network và sức khỏe broker |
| Lỗi TLS/SSL handshake | Chứng chỉ, hostname verification, truststore hoặc protocol không khớp | Sửa cấu hình TLS; retry vô hạn không giải quyết certificate sai |
| `AuthenticationFailureException`, `ACCESS_REFUSED` lúc mở vhost | Sai tài khoản, mật khẩu, quyền vhost | Dừng retry kiểu tạm thời; sửa quyền/secret |
| Kết nối được nhưng không tạo được channel/queue | Không còn là lỗi `newConnection()`; có thể là channel/protocol error | Kiểm tra lỗi channel theo các phần sau |

Không nên coi mọi `IOException` là lỗi tạm thời. Phân loại lỗi **có thể tự hết** và **lỗi cấu hình cần can thiệp** giúp tránh vòng lặp vô hạn, log tràn và trì hoãn phát hiện sự cố triển khai.

## 4. Viết initial connection retry đúng phạm vi

Đoạn mã sau cho thấy một ứng dụng Java chủ động thử `newConnection()` nhiều lần. Ví dụ dùng Java 11+ và Java Client AMQP 0-9-1; thay `RABBITMQ_URI` bằng endpoint phù hợp với môi trường của bạn.

```java
import com.rabbitmq.client.AuthenticationFailureException;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.util.concurrent.TimeoutException;

public final class RabbitConnectionBootstrap {

    public static Connection connectWithRetry(
            ConnectionFactory factory, int maxAttempts)
            throws IOException, TimeoutException, InterruptedException {

        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be >= 1");
        }

        long delayMillis = 1_000L;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return factory.newConnection("payment-service");
            } catch (AuthenticationFailureException auth) {
                // Lỗi tài khoản/quyền xác thực rõ ràng: yêu cầu sửa cấu hình.
                throw auth;
            } catch (IOException | TimeoutException failure) {
                System.err.printf("RabbitMQ initial connect attempt %d/%d failed: %s%n",
                        attempt, maxAttempts, failure.getClass().getSimpleName());

                if (attempt == maxAttempts) {
                    throw failure; // Để tiến trình / bộ điều phối quyết định tiếp.
                }

                Thread.sleep(delayMillis);
                delayMillis = Math.min(delayMillis * 2, 15_000L);
            }
        }

        throw new IllegalStateException("Unreachable: retry loop ended");
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv().getOrDefault(
                "RABBITMQ_URI", "amqp://guest:guest@localhost:5672/%2F");

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(5_000);
        factory.setRequestedHeartbeat(30);

        // Đặt rõ để người học thấy 2 cơ chế khác nhau:
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        try (Connection connection = connectWithRetry(factory, 6)) {
            System.out.println("Initial RabbitMQ connection established");
            // Demo kết thúc tại đây. Trong service thật, giữ connection
            // xuyên suốt vòng đời của producer/consumer.
        }
    }
}
```

**Điểm cần hiểu trong mã:**

1. Vòng `for` thử tạo connection **lần đầu**; nếu thất bại, ứng dụng tự chờ theo cấp số nhân (1, 2, 4, 8, 15 giây, tối đa 6 lần gọi trong ví dụ).
2. Nếu bắt được `AuthenticationFailureException`, chương trình không mù quáng thử lại một thông tin xác thực rõ ràng là sai. Các lỗi cấu hình khác vẫn cần được phân loại thêm trong production.
3. `setNetworkRecoveryInterval(5_000)` điều khiển chu kỳ **reconnect tự động sau khi connection đã hoạt động rồi bị đứt**; nó **không** thay vòng lặp phía trên.
4. Khi hết số lần retry, chương trình ném lỗi lên tầng gọi để hệ thống triển khai ghi nhận trạng thái chưa sẵn sàng hoặc restart theo chính sách.
5. `Thread.sleep(...)` ném `InterruptedException`: không nuốt ngắt của tiến trình. Khi tích hợp với cơ chế hủy, propagate hoặc khôi phục interrupt status theo thiết kế ứng dụng.

URI có `guest:guest` chỉ dành cho môi trường thử nghiệm cục bộ; mặc định tài khoản `guest` bị giới hạn truy cập qua loopback. Trong production, dùng tài khoản riêng và bí mật được quản lý. Không ghi URI chứa mật khẩu vào log. Với nhiều replica khởi động cùng lúc, nên bổ sung **jitter** vào backoff để tránh mọi instance đồng thời dồn truy cập vào broker.

> **Giới hạn:** Đây là ví dụ cho **initial retry**, không phải framework health check. Trong Kubernetes hoặc hệ thống có service discovery, readiness phải phản ánh việc ứng dụng đã tạo được kết nối và sẵn sàng xử lý, đồng thời phải có timeout và cách dừng tiến trình rõ ràng.

## 5. Mất kết nối sau khi đã chạy: Java Client phục hồi những gì?

Sau khi ứng dụng đã kết nối thành công, sự cố mạng có thể xảy ra vì node RabbitMQ restart, đứt TCP, socket read timeout hoặc bỏ lỡ heartbeat. Với các phiên bản Java Client hiện đại (automatic recovery bật mặc định từ **4.0.0**), client sẽ cố gắng kết nối lại; nếu node chưa sẵn sàng, việc thử lại tiếp tục theo chu kỳ recovery (mặc định **5 giây**).

Với automatic connection recovery và topology recovery được bật, client thường thực hiện theo thứ tự:

1. Mở lại TCP/AMQP connection.
2. Khôi phục các listener và mở lại **những channel còn đủ điều kiện recovery**.
3. Khôi phục cấu hình channel như `basic.qos`, publisher confirms và transaction mode.
4. Khôi phục topology đã được ghi trong cache của connection: **exchange → queue → binding → consumer**.

```mermaid
sequenceDiagram
    participant App as Java application
    participant Client as RabbitMQ Java Client
    participant Broker as RabbitMQ broker
    App->>Client: newConnection() thành công
    Client->>Broker: Mở connection + channel, declare và consume
    Note over Client,Broker: Đứt mạng / mất heartbeat
    Client-->>App: Shutdown listener (sự cố connection)
    Client->>Broker: Tự động thử reconnect theo interval
    Broker-->>Client: Kết nối lại thành công
    Client->>Broker: Reopen channels + restore QoS/confirms
    Client->>Broker: Redeclare exchanges, queues, bindings, consumers
    Client-->>App: Recovery listener: handleRecovery(...)
```

Phạm vi phục hồi có những điều kiện quan trọng:

- **Channel đã bị đóng trước đó** bằng `channel.close()` hoặc vì lỗi giao thức **không được tự phục hồi**, kể cả sau khi connection có sự cố mạng rồi reconnect.
- Cache topology gắn với **connection đó** và những khai báo đã ghi nhận; nó không bảo đảm khôi phục mọi tài nguyên do deployment khác quản lý hoặc sửa mọi xung đột cấu hình.
- Nếu topology recovery tự động đang bật, ứng dụng **không nên đồng thời tự tạo lại cùng consumer** trong recovery listener, vì trùng consumer tag/khai báo có thể gây lỗi mới.
- Client không có hàng đợi vô hạn để giữ các message mà producer cố publish khi mất kết nối. Những lệnh publish trong giai đoạn recovering có thể thất bại; message in-flight có trạng thái không chắc chắn.
- Việc `connection.close()` do ứng dụng chủ động gọi là hành động dừng, **không kích hoạt reconnect**.

**Đánh đổi khi phát hiện sự cố:** Giữa thời điểm TCP thực tế không còn thông và thời điểm client nhận biết lỗi có một khoảng thời gian. Vì vậy không thể dùng `channel.isOpen()` tại một thời điểm làm bằng chứng publish kế tiếp chắc chắn thành công.

## 6. Lỗi ở channel: tại sao automatic recovery không chạy?

Connection là liên kết AMQP đến broker; mỗi connection có thể có nhiều channel. Một số lỗi giao thức được xem là lỗi **ở cấp channel**: broker đóng channel gây lỗi nhưng connection có thể tiếp tục hoạt động với các channel khác.

Những lỗi tiêu biểu:

| Mã lỗi AMQP | Lỗi thường gặp | Ví dụ trong Java | Bước khắc phục |
| --- | --- | --- | --- |
| `404 NOT_FOUND` | Tham chiếu tài nguyên không tồn tại | `channel.queueDeclarePassive("missing.queue")` hoặc consume queue không tồn tại | Kiểm tra vhost/tên; tạo tài nguyên qua quy trình hợp lệ nếu được phép |
| `406 PRECONDITION_FAILED` | Khai báo lại với thuộc tính không tương thích; ack sai delivery tag | Queue vốn `durable=true` nhưng khai báo lại `false` | Sửa hợp đồng topology, hoặc sửa logic ack; không xóa queue tùy tiện |
| `403 ACCESS_REFUSED` | Thao tác không được cấp quyền | User thiếu quyền trên queue/exchange | Điều chỉnh quyền theo chính sách, không thử vô hạn |
| `405 RESOURCE_LOCKED` | Truy cập một exclusive queue thuộc connection khác | Hai instance dùng cùng queue exclusive | Dùng tên server-generated hoặc thiết kế lại ownership |

Sau khi broker đóng channel, mọi thao tác tiếp theo trên **chính channel đó** không còn hợp lệ. Automatic recovery không mở lại nó, vì lỗi thường phản ánh yêu cầu không hợp lệ từ ứng dụng. Chỉ reconnect TCP sẽ không làm biến mất một queue sai kiểu hay thiếu quyền truy cập.

Ví dụ lỗi thường xảy ra khi khởi động consumer:

```java
// Queue tên này không tồn tại trong vhost hiện tại.
channel.basicConsume("orders.missing", false, consumer);
// Broker có thể trả 404 NOT_FOUND và đóng channel.
```

Một trường hợp khác là xung đột thuộc tính:

```java
// Tại broker, jobs.billing đã tồn tại với durable=true.
channel.queueDeclare("jobs.billing", false, false, false, null);
// Lỗi 406 PRECONDITION_FAILED: không được đổi thuộc tính bằng cách redeclare.
```

> **Cẩn thận với thứ tự xuất hiện lỗi:** Một số lệnh AMQP, nhất là publish, hoạt động bất đồng bộ. Lệnh gây lỗi có thể trả về trước khi client nhận `channel.close` từ broker. Hãy quan sát cả exception **và** shutdown listener; đừng giả định mọi lỗi đều ném exception ngay tại dòng phát sinh.

### 6.1. Tạo channel mới sau khi đã khắc phục nguyên nhân

Ví dụ có thể thực hành trên RabbitMQ test. Nó cố tình kiểm tra một queue không tồn tại, ghi nhận channel lỗi rồi mở channel khác trên **cùng connection**.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;

public class ChannelFailureDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection()) {
            Channel broken = connection.createChannel();
            broken.addShutdownListener(cause -> {
                System.err.println("Channel closed, reason=" + cause.getReason());
            });

            try {
                // Đặt một tên chắc chắn chưa được tạo trong vhost test.
                broken.queueDeclarePassive("__lab_queue_does_not_exist__");
            } catch (IOException | ShutdownSignalException expected) {
                System.err.println("Passive declare failed: " + expected);
            }

            // Channel `broken` đã bị broker đóng do 404; không tái sử dụng.
            // Chỉ tiếp tục khi đã xác định lỗi cũ là do queue bị thiếu.
            try (Channel fresh = connection.createChannel()) {
                fresh.queueDeclare("lab.recovery.safe", true, false, false, null);
                System.out.println("New channel declared queue successfully");
            }
        }
    }
}
```

Ở đây, thao tác khôi phục có nghĩa là **đưa ứng dụng trở lại trạng thái hợp lệ**, rồi tạo `Channel` mới. Ví dụ dùng queue lab riêng, không sửa dữ liệu production. Khi lỗi thật đến từ sai loại queue, thiếu quyền hoặc consumer sai cấu hình, **phải sửa nguyên nhân trước**; mở channel mới rồi lặp lại đúng thao tác sai chỉ gây lỗi vô hạn.

**Không dùng vòng lặp bắt `404` rồi `createChannel()` liên tục.** Cần phân loại `404`: sai tên tài nguyên nên fail-fast; hoặc có sự phụ thuộc triển khai chưa sẵn sàng nên xử lý theo quy trình startup được kiểm soát. Với resource được quản lý tập trung, consumer thường chỉ có quyền kiểm tra thụ động thay vì tự ý tạo queue.

## 7. Quan sát lỗi bằng shutdown listener và recovery listener

Khi xảy ra lỗi, log chỉ có dòng `AlreadyClosedException` thường chưa đủ để biết nguyên nhân ban đầu. Java Client cung cấp `ShutdownSignalException` trong shutdown listener và cơ chế recovery listener.

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;

// `connection` đã được newConnection() thành công.
connection.addShutdownListener(cause -> {
    System.err.printf("CONNECTION closed: hard=%s, appInitiated=%s, reason=%s%n",
            cause.isHardError(),
            cause.isInitiatedByApplication(),
            cause.getReason());
});

Channel channel = connection.createChannel();
channel.addShutdownListener(cause -> {
    System.err.printf("CHANNEL closed: hard=%s, appInitiated=%s, reason=%s%n",
            cause.isHardError(),
            cause.isInitiatedByApplication(),
            cause.getReason());
});

if (connection instanceof Recoverable) {
    ((Recoverable) connection).addRecoveryListener(new RecoveryListener() {
        @Override
        public void handleRecoveryStarted(Recoverable recoverable) {
            System.out.println("Connection recovery started");
        }

        @Override
        public void handleRecovery(Recoverable recoverable) {
            System.out.println("Connection recovery completed");
        }
    });
}
```

| Trường/API | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `cause.isHardError()` | `true` là lỗi cấp connection; `false` là lỗi cấp channel | Phân biệt phạm vi hỏng |
| `cause.isInitiatedByApplication()` | Có phải ứng dụng chủ động gây shutdown không | Phân biệt dừng bình thường và lỗi ngoài ý muốn |
| `cause.getReason()` | Lệnh/mã lý do AMQP nếu có, ví dụ `channel.close 404` | Ghi log để khoanh vùng lỗi giao thức |
| `channel.getCloseReason()` | Lý do close đã quan sát được | Hỗ trợ chẩn đoán sau shutdown |
| `handleRecoveryStarted()` | Connection bắt đầu chu kỳ tự phục hồi | Đánh dấu ứng dụng tạm mất khả năng phục vụ |
| `handleRecovery()` | Recovery hoàn thành | Ghi nhận khôi phục, kiểm tra lại tình trạng nghiệp vụ |

**Lưu ý:** `isHardError()` cho biết lỗi ở connection hay channel trong shutdown signal; đây không phải phép phân loại đầy đủ mọi exception ở tầng network. Trong thời điểm `newConnection()` thất bại **không có connection để gắn listener**; ghi log ở vòng initial retry. Khi channel bị đóng bất thường, listener có thể nhận sự kiện bất đồng bộ; không dùng một `isOpen()` check duy nhất để quyết định thao tác kế tiếp vì có race condition.

Nếu cần giám sát chuyên sâu, kết hợp `ExceptionHandler` riêng và các chỉ số connection recovery, channel shutdown, queue/consumer health. Không ghi password, full AMQP URI chứa secret hoặc payload nhạy cảm vào log.

## 8. Xử lý message khi recovery đang diễn ra

Khôi phục thành công TCP/AMQP và topology **không đồng nghĩa mọi message đã được xử lý chính xác một lần**. Có hai phía phải xem riêng.

### 8.1. Producer: không có publish buffering tự động

Trong lúc mất kết nối, một lệnh `basicPublish()` có thể thất bại ngay hoặc được gọi khi client chưa phát hiện TCP đã hỏng. Ngay cả khi lệnh gọi trả về bình thường, message có thể đang nằm trong socket buffer và chưa tới broker. Java Client **không tự lưu những lệnh publish bị mất để gửi lại sau recovery**.

Với dữ liệu quan trọng, producer nên:

1. Dùng **publisher confirms** để biết broker đã chấp nhận message theo semantics của queue/exchange đang dùng.
2. Giữ sự kiện chưa được confirm trong một outbox hoặc bộ lưu trữ bền vững thích hợp.
3. Khi hết lỗi và connection sẵn sàng, gửi lại các sự kiện chưa chắc chắn đã được broker chấp nhận.
4. Mang theo `eventId`/idempotency key để consumer xử lý được message phát lại.

Nếu broker đã nhận message nhưng confirm bị mất trước khi producer nhận, retry có thể tạo **message trùng**. Đó là lý do producer retry và consumer idempotency phải đi cùng nhau. Publisher confirm cũng không thay thế kiểm tra **routing**; message không route có thể vẫn được broker confirm, nên ứng dụng cần sử dụng `mandatory` + return handler hoặc alternate exchange khi phù hợp.

### 8.2. Consumer: message chưa ack có thể được gửi lại

Khi connection bị đứt, RabbitMQ có thể đưa message chưa được acknowledgement trở lại queue để phân phối lại. Sau reconnect, Java Client có cơ chế điều chỉnh delivery tag giữa các lần recovery để tránh gửi ack với tag của channel cũ; các ack với tag cũ có thể bị bỏ qua.

Đối với consumer, nên:

- Sử dụng **manual acknowledgement** sau khi nghiệp vụ hoàn thành, thay vì `autoAck=true` cho công việc cần độ tin cậy.
- Thiết kế idempotency theo `eventId` hoặc khóa nghiệp vụ bền vững; không giả định chỉ được nhận một lần.
- Không lưu delivery tag từ connection/channel cũ rồi coi nó vẫn hợp lệ sau recovery.
- Xử lý retry, dead-letter và giới hạn số lần xử lý nếu message luôn lỗi; không để một poison message gây vòng lặp vô hạn.

`basicAck()` với `deliveryTag` từ lần delivery cũ không thể chứng minh message đã hoàn tất sau khi kết nối mới được khôi phục. Phương án an toàn là chấp nhận khả năng broker redeliver và để tầng nghiệp vụ phát hiện lặp.

## 9. Topology recovery và các giới hạn ít được chú ý

Topology recovery là cơ chế khôi phục exchange, queue, binding và consumer mà client **đã ghi nhận trên connection hiện tại**. Nó không phải hệ thống đồng bộ cấu hình giữa mọi ứng dụng.

Ví dụ, ứng dụng thực hiện:

```java
Connection conn = factory.newConnection();
Channel ch = conn.createChannel();
ch.exchangeDeclare("orders.events", "topic", true);
ch.queueDeclare("billing.orders", true, false, false, null);
ch.queueBind("billing.orders", "orders.events", "orders.paid");
// Nếu network đứt khi conn/ch vẫn hoạt động, client có dữ liệu để recover.
```

Client có thể ghi nhớ các khai báo trên để thực hiện lại sau sự cố connection. Tuy nhiên cần lưu ý:

- Nếu `ch` đã bị đóng do `406` trước lúc mất mạng, **channel đó không được phục hồi**; không suy luận rằng topology recovery sẽ chữa lỗi khai báo sai.
- Nếu ứng dụng tự đóng channel đã dùng để khai báo một tài nguyên, không nên mặc định rằng tài nguyên ấy vẫn được client tự tái khai báo sau reconnect; quản lý vòng đời channel khai báo cho phù hợp.
- Nếu tài nguyên do ứng dụng khác tạo bị thay đổi thuộc tính, topology recovery có thể gặp lỗi mới vì khai báo cũ không tương thích.
- Với queue `exclusive`, queue `auto-delete`, tên queue do broker tự sinh, cần kiểm tra kỹ hành vi khi connection cũ mất và recovery bắt đầu; thời gian server giải phóng tài nguyên có thể gây race condition.
- Không tự đăng ký lại consumer theo cách cạnh tranh với topology recovery đã bật. Nếu dùng **manual recovery** thì cấu hình rõ quyền sở hữu và có chính sách riêng cho channel, topology và consumer.

**Phân biệt quan trọng:** Topology recovery là xử lý cấu trúc đã được client ghi nhận **sau sự cố connection**. Để xử lý lỗi `PRECONDITION_FAILED` do schema queue sai, cần migration có chủ đích chứ không phải khởi động lại connection.

## 10. Chiến lược xử lý lỗi cho ứng dụng Java chạy lâu

Một service có thể chọn cách sau cho từng giai đoạn:

```mermaid
flowchart TD
    A["Service starts"] --> B["newConnection()"]
    B -->|"Fail, potentially transient"| C["Bounded retry + backoff + telemetry"]
    C -->|"Tries available"| B
    C -->|"Budget exhausted / config error"| F["Fail startup / not ready / alert"]
    B -->|"Connected"| D["Open channels; declare/check topology"]
    D -->|"404/406/403"| E["Inspect reason and fix contract / permissions"]
    E --> G["Create new channel after fix"]
    G --> D
    D -->|"Valid"| H["Start publisher/consumer"]
    H -->|"Network failure"| I["Auto recovery + readiness degraded"]
    I -->|"Recovered"| H
```

| Thành phần | Hành vi nên có | Tránh |
| --- | --- | --- |
| Startup | `newConnection()` retry hữu hạn, timeout, backoff, phân loại auth/config | Dựa hoàn toàn vào `setAutomaticRecoveryEnabled(true)` |
| Connection hoạt động lâu | Automatic recovery và monitor heartbeat/shutdown | Tạo connection cho từng message |
| Channel | Giữ channel phù hợp vòng đời tác vụ; ghi nhận shutdown reason | Tái sử dụng channel đã bị broker đóng |
| Topology | Dùng khai báo nhất quán hoặc bootstrap tập trung, kiểm tra vhost/permissions | Xóa queue đang chứa dữ liệu để chạy qua `406` |
| Publisher | Confirms + outbox/retry + idempotency key | Coi `basicPublish()` return là đảm bảo không mất message |
| Consumer | Manual ack + idempotent processing + retry/DLX có kiểm soát | Tin rằng recovery đảm bảo exactly-once |
| Vận hành | Readiness, alert, metrics lỗi theo pha và theo mã AMQP | Đếm mọi lỗi là "network unavailable" |

Trong production, cần đặt ngân sách retry phù hợp vòng đời ứng dụng và chính sách restart của bộ điều phối. Không áp dụng `Thread.sleep()` trực tiếp trong callback listener nếu điều đó làm chặn luồng callback hoặc I/O của client; chuyển xử lý dài sang thành phần quản lý lifecycle riêng khi cần.

## 11. Bài thực hành: mô phỏng ba loại sự cố

**Chuẩn bị:** RabbitMQ test chạy ở `localhost:5672`, plugin Management (không bắt buộc), Java Client `amqp-client`, một user được phép thao tác trong vhost test. Không dùng queue production để cố tình tạo xung đột.

### Thí nghiệm A — Broker chưa khởi động khi ứng dụng chạy

1. Dừng RabbitMQ test; khởi động class `RabbitConnectionBootstrap` ở phần 4.
2. Quan sát `newConnection()` thất bại và vòng retry do ứng dụng tự thực hiện.
3. Khởi động RabbitMQ trước khi hết số lần retry; kiểm tra connection sau đó được tạo thành công.
4. Chạy lại với `setAutomaticRecoveryEnabled(true)` nhưng **bỏ initial retry**: lý giải vì sao lần kết nối thất bại vẫn không tự hồi phục.

**Kết luận mong đợi:** Automatic recovery chỉ hoạt động sau khi `newConnection()` đã thành công ít nhất một lần. Initial retry thuộc trách nhiệm ứng dụng/bộ điều phối.

### Thí nghiệm B — Mất kết nối khi consumer đang chạy

1. Tạo một consumer giữ `Connection` và `Channel` mở, bật automatic recovery và topology recovery, thêm cả shutdown/recovery listener.
2. Gửi một số message có `eventId`; consumer dùng manual ack và idempotent handler.
3. Khi consumer đang chạy, restart RabbitMQ test hoặc tạm ngắt mạng để mô phỏng sự cố.
4. Theo dõi chu kỳ reconnect, thời điểm recovery listener được gọi, consumer được phục hồi và message chưa ack được giao lại.
5. Thử publish trong giai đoạn mất mạng: ghi nhận exception hoặc kết quả chưa được confirm; sau recovery, dùng outbox/retry để kiểm tra tính toàn vẹn dữ liệu.

**Kết luận mong đợi:** Recovery khôi phục kết nối/channels/topology phù hợp; producer và consumer vẫn phải xử lý message không chắc chắn hoặc bị gửi lại.

### Thí nghiệm C — Lỗi `404` và `406` ở channel

1. Chạy `ChannelFailureDemo`; xác nhận gọi `queueDeclarePassive()` với queue không tồn tại dẫn tới `404 NOT_FOUND`, channel bị đóng nhưng connection vẫn còn sử dụng được.
2. Trên **channel mới**, khai báo một queue test `lab.queue.attr` với `durable=true`.
3. Trên một **channel khác**, cố khai báo lại `lab.queue.attr` với `durable=false`. Quan sát `406 PRECONDITION_FAILED`; không thử tiếp trên channel đã đóng.
4. Sửa lại thuộc tính đúng, tạo **channel mới** để xác nhận khai báo thành công.
5. Chờ vài giây với `setAutomaticRecoveryEnabled(true)` và xác nhận library **không tự mở lại channel bị `404/406`**.

**Kết luận mong đợi:** Sửa nguyên nhân và tạo channel mới là trách nhiệm ứng dụng; việc retry networking không tự xử lý lỗi ngữ nghĩa AMQP.

### Câu hỏi sau lab

1. Vì sao initial `newConnection()` failure không kích hoạt `RecoveryListener`?
2. Khi RabbitMQ restart, trường hợp nào topology recovery sẽ tự tạo lại consumer và trường hợp nào không?
3. Sau `queueDeclarePassive()` trả `404`, có thể dùng tiếp `Channel` vừa bị đóng không?
4. Vì sao đổi `durable` từ `false` sang `true` bằng `queueDeclare` không hợp lệ?
5. Nếu publisher đã gửi message nhưng chưa nhận confirm thì sau reconnect nên làm gì? Vì sao phải chịu được duplicate?
6. `isHardError()`, `isInitiatedByApplication()` và `getReason()` giúp phân biệt lỗi như thế nào?
7. Một hệ thống có initial retry và automatic recovery nhưng consumer vẫn không xử lý được vì `ACCESS_REFUSED`. Phải sửa ở đâu?

## 12. Checklist chẩn đoán nhanh khi sự cố xảy ra

| Bước kiểm tra | Câu hỏi | Hành động |
| --- | --- | --- |
| **1. Thời điểm** | Đã `newConnection()` thành công lần nào chưa? | Chưa: xem initial retry; rồi: kiểm tra network/shutdown |
| **2. Phạm vi** | `Connection` đóng hay chỉ `Channel` đóng? | Dùng shutdown listener và `ShutdownSignalException` |
| **3. Mã lỗi** | Có `404`, `406`, `403`, `405` hoặc lý do cụ thể không? | Sửa tài nguyên, thuộc tính hoặc quyền; mở channel mới |
| **4. Recovery** | Có log `handleRecoveryStarted`/`handleRecovery` không? | Chỉ kỳ vọng với network failure sau khi có connection |
| **5. Topology** | Exchange, queue, binding, consumer đã thực sự được restore chưa? | Kiểm tra Management UI/metrics, tránh recreate consumer trùng |
| **6. Dữ liệu** | Có message chưa confirm hoặc chưa ack? | Retry có kiểm soát, outbox, idempotency |
| **7. Readiness** | Service đã sẵn sàng nhận traffic chưa? | Đánh dấu chưa sẵn sàng nếu dependency quan trọng còn lỗi |

## Tài liệu tham khảo

- [RabbitMQ — Java Client API Guide: Automatic Recovery From Network Failures](https://www.rabbitmq.com/client-libraries/java-api-guide#automatic-recovery-from-network-failures): điều kiện kích hoạt recovery, lỗi kết nối ban đầu, giới hạn channel recovery, topology recovery và ảnh hưởng tới publish.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): lifecycle của channel và các mã lỗi `404`, `406`, `403`, `405`.
- [RabbitMQ Java Client — ShutdownSignalException Javadoc](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ShutdownSignalException.html): `isHardError()`, `isInitiatedByApplication()`, `getReason()`.
- [RabbitMQ Java Client — Recoverable Javadoc](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Recoverable.html): listener thông báo khi bắt đầu và hoàn tất recovery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): mất kết nối, publisher confirms, consumer acknowledgements và giới hạn đảm bảo giao nhận.

**Ghi nhớ:** `newConnection()` thất bại ở startup cần **initial retry**. Connection đã mở rồi mất mạng mới thuộc phạm vi **automatic connection recovery**. Channel bị đóng bởi `404/406/403` là lỗi giao thức hoặc cấu hình cần **khắc phục nguyên nhân và tạo channel mới**. Ba đường xử lý này phải được thiết kế riêng để ứng dụng Java với RabbitMQ thực sự phục hồi an toàn.
