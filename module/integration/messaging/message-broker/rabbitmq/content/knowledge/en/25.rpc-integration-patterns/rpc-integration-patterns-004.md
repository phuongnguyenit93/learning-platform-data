# Request-reply qua reply queue và `correlationId`

## 1. Bài toán: nhận kết quả từ một lời gọi bất đồng bộ

RabbitMQ thường được dùng để phát sự kiện một chiều: publisher gửi message đến exchange, broker định tuyến qua binding vào queue, consumer xử lý mà publisher không cần chờ. Nhưng có những nghiệp vụ cần **gửi yêu cầu và nhận một kết quả tương ứng**, chẳng hạn `Pricing Service` hỏi `Tax Service` số thuế của đơn hàng, hoặc `Order Service` yêu cầu hệ thống kho kiểm tra tính khả dụng trước khi xác nhận đơn.

Mẫu **request-reply (RPC qua messaging)** tổ chức một lượt trao đổi hai chiều trên hạ tầng AMQP:

1. Client tạo message yêu cầu, ghi **địa chỉ nhận phản hồi** vào thuộc tính `replyTo`.
2. Client gắn **mã tương quan** `correlationId` để nhận biết phản hồi của chính yêu cầu đó.
3. Server nhận request từ request queue, thực hiện xử lý rồi publish response tới địa chỉ `replyTo`, **giữ lại `correlationId` gốc**.
4. Client nhận message từ reply queue, tra `correlationId` để hoàn thành đúng yêu cầu đang chờ.

Bài học thuộc chương **RPC và mẫu tích hợp** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, hướng tới hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing qua Java hoặc Spring AMQP; đồng thời thực hành publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn sẽ có thể:

- Diễn giải vai trò của `replyTo` và `correlationId` trong một lượt RPC.
- Tạo **reply queue tạm thời** cho client bằng RabbitMQ Java Client, viết server phản hồi đúng correlation ID.
- Quản lý nhiều yêu cầu đồng thời bằng một tập các request chờ phản hồi mà không nhầm response giữa chúng.
- Nhận diện timeout, phản hồi đến muộn, duplicate request/response và giới hạn của RPC qua broker.
- Phân biệt mẫu Java Client thủ công với `RabbitTemplate.convertSendAndReceive(...)` của Spring AMQP.

## 2. RPC qua RabbitMQ khác lời gọi HTTP thông thường ra sao?

Một lời gọi HTTP thường gắn request và response với một kết nối/stream do giao thức quản lý. Trong RabbitMQ, **request và response là hai message AMQP độc lập**, có thể đi qua những queue khác nhau, và cả hai phía đều phải quản lý correlation, timeout, dữ liệu lỗi cùng vòng đời kết nối.

```mermaid
sequenceDiagram
    autonumber
    participant C as RPC Client
    participant RQ as Request queue
    participant S as RPC Server
    participant REP as Reply queue

    C->>REP: Khai báo queue tạm + đăng ký consumer
    C->>RQ: Publish request [replyTo, correlationId=abc-123]
    RQ->>S: Giao request
    S->>S: Xử lý nghiệp vụ
    S->>REP: Publish response [correlationId=abc-123]
    S-->>RQ: ACK request sau thao tác phản hồi
    REP->>C: Giao response
    C->>C: Tra abc-123 và hoàn thành future
```

Trong sơ đồ, request queue có thể là một queue bền vững có nhiều server cạnh tranh xử lý; reply queue thường thuộc về **một client hoặc một instance client**. Việc server ACK request sau khi publish response không chứng minh client đã nhận response: muốn bảo đảm chắc hơn, phải kết hợp publisher confirms, idempotency và cơ chế xử lý trường hợp không biết kết quả.

| Thành phần | Nhiệm vụ | Ghi chú |
| --- | --- | --- |
| **Request exchange / queue** | Nhận và phân phối yêu cầu tới server. | Trong ví dụ dùng default exchange `""` và queue có tên rõ ràng. |
| **`replyTo`** | Chỉ địa chỉ mà server sẽ gửi response. | Với queue reply thông thường, thường là tên queue; đây là property AMQP, không phải header tùy ý. |
| **`correlationId`** | Gắn request với response. | Phải được server sao chép chính xác vào response. |
| **Reply queue** | Giữ response cho client. | Có thể tạm thời, exclusive/auto-delete; không phải request queue. |
| **Pending map/future** | Ghép response vào lời gọi đang chờ. | Phải xóa entry khi thành công, lỗi hoặc timeout. |
| **Timeout** | Giới hạn thời gian chờ kết quả. | Không tự hủy nghiệp vụ đang chạy ở server. |

**`correlationId` không phải routing key.** RabbitMQ dùng exchange, routing key và binding để chọn queue; mã tương quan được **ứng dụng** dùng để tìm đúng lời gọi. Nếu chỉ có `replyTo` mà thiếu `correlationId`, client có nhiều yêu cầu song song sẽ không biết response thuộc yêu cầu nào.

## 3. Chọn reply queue như thế nào?

### 3.1. Queue tạm, riêng cho một connection/client

Trong Java Client, một lựa chọn gọn cho bài thực hành:

```java
String replyQueue = channel.queueDeclare("", false, true, true, null)
                           .getQueue();
```

Các tham số của `queueDeclare(queue, durable, exclusive, autoDelete, arguments)`:

| Tham số | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Tên queue | `""` | Yêu cầu broker cấp tên duy nhất, ví dụ `amq.gen-...`; client lấy tên trả về. |
| `durable` | `false` | Queue không được giữ qua broker restart. |
| `exclusive` | `true` | Queue thuộc connection khai báo; connection khác không được sử dụng như queue thường. |
| `autoDelete` | `true` | Queue có thể được xóa khi consumer cuối cùng hủy đăng ký sau khi đã từng có consumer. |
| `arguments` | `null` | Không thêm TTL/giới hạn khác trong demo. |

Queue **exclusive** còn bị xóa khi connection sở hữu kết thúc. Điều này phù hợp với lời gọi tương tác ngắn; một response đến sau khi client đã đóng connection có thể không còn nơi nhận.

RabbitMQ mặc định có **default exchange** (`""`) với binding tới từng queue theo chính tên queue. Vì vậy server có thể gửi response như sau:

```java
channel.basicPublish("", replyTo, replyProperties, responseBytes);
```

Ở đây `replyTo` là tên queue do client cung cấp, dùng làm routing key của default exchange. Đây **không phải** broker tự đọc `replyTo` rồi chuyển response: server phải chủ động publish đến địa chỉ này.

### 3.2. Reply queue cố định hoặc dùng chung

Trong dịch vụ chạy lâu, có thể tạo **một reply queue cho mỗi instance client** và dùng lại cho nhiều lượt RPC. Các instance cần có reply queue tách biệt hoặc một chiến lược phân phối response đủ chặt chẽ. Nếu nhiều instance đặt consumer cạnh tranh trên **cùng một reply queue**, instance A có thể lấy response dành cho instance B; khi đó pending map của A không chứa correlation ID và response có thể bị bỏ qua, khiến B timeout.

Không nên giải quyết bằng cách requeue mọi response lạ vô hạn. Hãy xác định quyền sở hữu reply queue, dọn các request timeout, quan sát late replies và xây cơ chế scale-out phù hợp. Queue cố định/durable cần chiến lược lưu trữ, giới hạn số message và cleanup; không nên mặc định reply response tồn tại lâu như một sự kiện nghiệp vụ.

### 3.3. Direct Reply-To

RabbitMQ còn có cơ chế **Direct Reply-To** với địa chỉ đặc biệt `amq.rabbitmq.reply-to`. Nó tối ưu hóa RPC bằng cách cho phép trả lời mà không cần một queue reply thông thường được khai báo cho từng client. Tuy nhiên Direct Reply-To không có cùng đặc tính lưu trữ như durable reply queue và có thể mất phản hồi nếu client không sẵn sàng; không dùng như kho bảo đảm response.

Trong bài này, ta cố ý dùng **reply queue thật** để hiểu tường minh `replyTo`, binding mặc định và vòng đời queue. Khi dùng Spring AMQP, `RabbitTemplate` có thể tự sử dụng Direct Reply-To trong cấu hình/broker phù hợp; sự khác biệt được trình bày ở phần 8.

## 4. Ví dụ Java Client thuần: RPC tính bình phương

Ta triển khai một server nhận chuỗi `square:7` và trả `49`. Đây là ví dụ tập trung vào cơ chế message, không đại diện cho phép tính cần thiết phải gọi RPC qua mạng. Java 17+ và RabbitMQ Java Client 5.x là đủ để thực hành.

### 4.1. Dependency và cấu hình kết nối

Trong dự án Maven độc lập:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.22.0</version>
</dependency>
```

`5.22.0` là **phiên bản minh họa**, không phải khẳng định phiên bản mới nhất. Dự án thực tế phải chọn bản tương thích và có chính sách cập nhật dependency riêng.

Hai chương trình dưới đây nhận `RABBITMQ_HOST`, `RABBITMQ_PORT`, `RABBITMQ_VHOST` (có giá trị local mặc định) và bắt buộc `RABBITMQ_USERNAME`, `RABBITMQ_PASSWORD` từ môi trường. Không ghi credentials vào source hoặc repository. Broker cần sẵn sàng trên port AMQP (`5672` thường dùng nếu không TLS), còn tài khoản cần quyền trong vhost đã chọn.

### 4.2. Server: đọc request, sao chép correlation ID

Tạo `src/main/java/example/rpc/SquareRpcServer.java`:

```java
package example.rpc;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public final class SquareRpcServer {
    private static final String REQUEST_QUEUE = "demo.rpc.square.requests";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(requiredEnv("RABBITMQ_USERNAME"));
        factory.setPassword(requiredEnv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("square-rpc-server");
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(REQUEST_QUEUE, true, false, false, null);
            channel.basicQos(10);

            channel.basicConsume(REQUEST_QUEUE, false, (consumerTag, delivery) -> {
                long deliveryTag = delivery.getEnvelope().getDeliveryTag();
                String replyTo = delivery.getProperties().getReplyTo();
                String correlationId = delivery.getProperties().getCorrelationId();

                if (replyTo == null || replyTo.isBlank()
                        || correlationId == null || correlationId.isBlank()) {
                    // Request thiếu contract RPC: không requeue vô hạn.
                    channel.basicReject(deliveryTag, false);
                    return;
                }

                try {
                    String request = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);
                    String response = calculate(request);

                    AMQP.BasicProperties replyProps =
                            new AMQP.BasicProperties.Builder()
                                    .correlationId(correlationId)
                                    .contentType("text/plain")
                                    .build();

                    // replyTo là routing key tới queue reply qua default exchange.
                    channel.basicPublish(
                            "", replyTo, replyProps,
                            response.getBytes(StandardCharsets.UTF_8));

                    // Đã gọi publish response; chưa bảo đảm client đã nhận.
                    channel.basicAck(deliveryTag, false);
                } catch (Exception failure) {
                    System.err.println("RPC handling failed: " + failure);
                    // Demo chọn điểm dừng; cấu hình DLX nếu muốn giữ request lỗi.
                    channel.basicNack(deliveryTag, false, false);
                }
            }, consumerTag -> System.out.println("Consumer cancelled: " + consumerTag));

            System.out.println("RPC server listening. Press Enter to stop.");
            System.in.read();
        }
    }

    private static String calculate(String request) {
        if (!request.startsWith("square:")) {
            return "ERROR:unknown-operation";
        }
        try {
            long input = Long.parseLong(request.substring("square:".length()));
            return Long.toString(Math.multiplyExact(input, input));
        } catch (NumberFormatException | ArithmeticException invalid) {
            return "ERROR:invalid-number-or-overflow";
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment variable: " + key);
        }
        return value;
    }
}
```

Điểm quan trọng của server:

- `basicConsume(..., false, ...)` sử dụng **manual acknowledgement**. Server không ACK ngay khi nhận request.
- Server lấy `replyTo` và `correlationId` từ **properties của request**; response giữ đúng `correlationId` đó.
- Server xử lý input lỗi một cách xác định bằng response `ERROR:...`, tránh retry lặp vô ích do dữ liệu sai.
- `basicQos(10)` giới hạn số delivery chưa ack trong phạm vi prefetch tương ứng; một instance server có thể chạy nhiều consumer/channel nếu cần scale.
- Server chọn `basicNack(..., requeue=false)` cho exception không kiểm soát để tránh lặp vô hạn; muốn điều tra lỗi phải cấu hình DLX/DLQ cho request queue.

**Giới hạn độ tin cậy của code demo:** `basicPublish` chỉ gửi response; sau đó `basicAck` request, nhưng **chưa bật publisher confirms** cho response. Nếu mất kết nối đúng thời điểm, client có thể không nhận được response dù server đã ACK request. Production cần thiết kế chính sách confirm/return và xử lý duplicate phù hợp, chứ không coi đoạn demo này là exactly-once RPC.

### 4.3. Client: tạo reply queue và chờ đúng correlation ID

Tạo `src/main/java/example/rpc/SquareRpcClient.java`:

```java
package example.rpc;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class SquareRpcClient {
    private static final String REQUEST_QUEUE = "demo.rpc.square.requests";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(requiredEnv("RABBITMQ_USERNAME"));
        factory.setPassword(requiredEnv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("square-rpc-client");
             Channel channel = connection.createChannel()) {

            // Với bài thực hành, khai báo cùng thuộc tính với server.
            // Production thường provision request queue bằng một chủ sở hữu rõ ràng.
            channel.queueDeclare(REQUEST_QUEUE, true, false, false, null);

            String replyQueue = channel.queueDeclare(
                    "", false, true, true, null).getQueue();
            String correlationId = UUID.randomUUID().toString();
            CompletableFuture<String> responseFuture = new CompletableFuture<>();

            // Đăng ký nhận reply TRƯỚC khi publish request để tránh race.
            channel.basicConsume(replyQueue, true, (consumerTag, delivery) -> {
                String receivedId = delivery.getProperties().getCorrelationId();
                if (!correlationId.equals(receivedId)) {
                    // Không hoàn thành sai request.
                    System.err.println("Ignored unknown correlationId: " + receivedId);
                    return;
                }
                responseFuture.complete(new String(
                        delivery.getBody(), StandardCharsets.UTF_8));
            }, consumerTag -> {
                responseFuture.completeExceptionally(
                        new IllegalStateException("Reply consumer cancelled"));
            });

            AMQP.BasicProperties requestProps =
                    new AMQP.BasicProperties.Builder()
                            .replyTo(replyQueue)
                            .correlationId(correlationId)
                            .contentType("text/plain")
                            .deliveryMode(2) // Persistent request cho durable queue.
                            .build();

            channel.basicPublish(
                    "", REQUEST_QUEUE, requestProps,
                    "square:7".getBytes(StandardCharsets.UTF_8));

            try {
                String response = responseFuture.get(5, TimeUnit.SECONDS);
                System.out.println("RPC response=" + response
                        + ", correlationId=" + correlationId);
            } catch (TimeoutException timeout) {
                System.err.println("RPC timeout; server might still be processing "
                        + correlationId);
                // Không thể suy ra request chắc chắn chưa được xử lý.
            }
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment variable: " + key);
        }
        return value;
    }
}
```

**Tại sao client cần tạo consumer trước khi gửi?** Server có thể xử lý rất nhanh. Nếu client publish request rồi mới đăng ký nhận reply, reply đã đến có thể nằm trong queue và sẽ được đọc khi consumer khởi động, nhưng việc tạo/kiểm tra vòng đời request sẽ dễ phát sinh race hoặc timeout ngoài ý muốn khi quản lý nhiều yêu cầu. Quy trình rõ ràng là **khai báo queue → đăng ký consumer → ghi pending request → publish**.

Ví dụ chỉ gửi **một request**, vì vậy `CompletableFuture` duy nhất và so sánh một `correlationId` đã đủ. Với nhiều request đồng thời, không tạo một listener mới cho mọi request; dùng chung reply consumer và một `ConcurrentHashMap` để ghép phản hồi. Phần tiếp theo trình bày mô hình này.

### 4.4. Kết quả kỳ vọng và các giới hạn

Chạy server trong terminal, sau đó chạy client bằng cấu hình environment phù hợp. Nếu topology và quyền trên broker hợp lệ, client có thể in:

```text
RPC response=49, correlationId=550e8400-e29b-41d4-a716-446655440000
```

UUID ở trên chỉ là ví dụ; giá trị thực sẽ khác. Nếu client hết thời gian chờ nhưng server sau đó vẫn tính xong, response có thể bị gửi đến reply queue đã bị xóa khi connection client đóng. Đây là **late response**, không phải chứng cứ server không xử lý request.

`autoAck=true` tại reply consumer khiến broker xem response đã được giao mà không đợi ứng dụng xác nhận lưu kết quả. Điều này đơn giản hóa một RPC có thời gian sống ngắn nhưng không phù hợp khi response cần được giữ bền vững. Request publisher cũng chưa dùng publisher confirms; `deliveryMode(2)` giúp yêu cầu message persistent nhưng **không thay thế confirm** và phụ thuộc vào queue/broker.

## 5. Nhiều yêu cầu đang chờ trên cùng một reply queue

Trong một service thực tế, nhiều thread có thể gọi RPC trong cùng khoảng thời gian. Nếu mỗi lời gọi tự mở connection và queue riêng, tài nguyên broker tăng nhanh. Mẫu thông dụng là **một reply consumer trên mỗi instance**, nhiều pending request phân biệt theo `correlationId`:

```java
// Mã minh họa cấu trúc, không phải một class chạy độc lập.
ConcurrentMap<String, CompletableFuture<String>> pending =
        new ConcurrentHashMap<>();

// Khi bắt đầu một request mới:
String correlationId = UUID.randomUUID().toString();
CompletableFuture<String> future = new CompletableFuture<>();
pending.put(correlationId, future); // Đăng ký TRƯỚC khi publish.

// Khi callback của một reply consumer duy nhất nhận response:
String receivedId = delivery.getProperties().getCorrelationId();
CompletableFuture<String> waiting = pending.remove(receivedId);
if (waiting != null) {
    waiting.complete(new String(delivery.getBody(), StandardCharsets.UTF_8));
} else {
    // Response lạ, duplicate hoặc đến sau khi request timeout.
    logUnknownReply(receivedId);
}

// Khi timeout/hủy một request:
pending.remove(correlationId, future);
```

Những tên `delivery` và `logUnknownReply` là giả định trong callback của một lớp client đầy đủ. Khi triển khai, cần đảm bảo cả đường thành công, timeout, hủy và lỗi publish đều dọn entry để tránh **rò rỉ bộ nhớ**.

**Quan trọng về channel thread safety:** RabbitMQ Java Client không nên dùng một `Channel` để nhiều thread gọi `basicPublish` đồng thời. Nếu nhiều thread phát RPC, hãy serialize thao tác publish trên channel chuyên trách hoặc cấp channel publisher riêng cho từng worker; chúng vẫn có thể dùng chung một `Connection` phù hợp. Callback xử lý reply nên chủ yếu tra pending map và hoàn thành future; tránh chạy nghiệp vụ chặn lâu ngay trong callback.

### Bảng trạng thái một lời gọi RPC

| Trạng thái | Sự kiện | Hành động client |
| --- | --- | --- |
| `PENDING` | Đã tạo correlation ID và đăng ký future. | Publish request, bắt lỗi gửi đồng bộ. |
| `WAITING` | Request đã gửi, chưa thấy reply. | Chờ trong khoảng timeout đã cấu hình. |
| `SUCCEEDED` | Nhận response đúng correlation ID. | Hoàn thành future và xóa pending entry. |
| `REMOTE_ERROR` | Server gửi response mô tả lỗi nghiệp vụ. | Trả lỗi có cấu trúc cho caller, không tự coi là broker NACK. |
| `TIMED_OUT` | Hết hạn chờ. | Xóa pending; ghi nhận outcome chưa xác định; xem xét retry/idempotency. |
| `CANCELLED` | Người gọi hủy request. | Xóa pending; xử lý late reply; không giả định server đã dừng. |

Khi client ngừng hoạt động, các future còn pending nên được hoàn thành với lỗi phù hợp. Với queue exclusive, connection kết thúc cũng làm reply queue biến mất; request trên broker có thể vẫn được xử lý sau đó.

## 6. Timeout, retry và correlation không giải quyết được exactly-once

**Timeout là giới hạn thời gian chờ, không phải một lệnh hủy từ xa.** Sau timeout, ít nhất ba tình huống có thể xảy ra:

1. Request chưa đến broker hoặc bị từ chối: server có thể chưa từng thấy nó.
2. Server đã nhận và đang xử lý: kết quả sẽ đến muộn.
3. Server đã xử lý xong, nhưng response không định tuyến được, reply queue đã bị xóa hoặc client không nhận được.

Client **không thể suy ra** trường hợp nào đã xảy ra chỉ từ một `TimeoutException`. Nếu tự gửi lại yêu cầu “trừ tiền” hay “giữ tồn kho” mà không có bảo vệ nghiệp vụ, server có thể thực hiện tác động hai lần.

### Phân biệt request ID nghiệp vụ với `correlationId`

| ID | Vòng đời | Mục đích |
| --- | --- | --- |
| `businessRequestId` / idempotency key | Giữ nguyên qua retry của cùng một yêu cầu logic. | Server nhận diện đã xử lý và có thể trả lại kết quả đã ghi nhận. |
| `correlationId` | Có thể tạo mới cho **mỗi attempt**, miễn response giữ đúng ID của attempt đó. | Client ghép message reply với future đang chờ của lần gọi cụ thể. |
| `messageId` AMQP | Tùy contract, thường gắn với lần publish hoặc message logic. | Truy vết; bản thân nó không bắt broker chống trùng. |

Một thiết kế idempotent thường lưu `businessRequestId`, trạng thái xử lý và response (hoặc reference đến kết quả) trong kho dữ liệu bền vững, gắn với transaction nghiệp vụ. Khi nhận cùng ID lần nữa, server không thực hiện lại side effect mà trả kết quả đã biết. Nếu chưa có kết quả, cần định nghĩa cách trả trạng thái `IN_PROGRESS` hoặc chờ có giới hạn.

Publisher confirms giúp biết broker đã xử lý publish ở cấp broker; consumer acknowledgements giúp broker biết delivery đã được consumer xác nhận; idempotency giúp chống lặp side effect. **Không cơ chế đơn lẻ nào biến RPC qua RabbitMQ thành exactly-once toàn hệ thống.**

### Retry ở server và DLQ

Nếu server xử lý request thất bại tạm thời, có thể dùng Spring Retry hoặc chính sách retry riêng, nhưng phải giới hạn lần thử và quyết định khi nào chuyển request sang DLQ. Một request bị dead-letter **không tự tạo response** cho client; client vẫn có thể timeout. Nếu nghiệp vụ cần báo lỗi nhanh, server có thể tạo response lỗi có cấu trúc khi đủ điều kiện, đồng thời ghi trạng thái cho việc điều tra.

Tránh vòng lặp `reject requeue=true` không giới hạn. Với RPC, số lần thử lại tại caller cộng với số lần server retry và broker redelivery có thể khiến số lần thực thi nhân lên nhanh chóng.

## 7. Bảo mật và giới hạn tải của request-reply

`replyTo` do client gửi trong message; vì vậy server không nên coi đó là địa chỉ đáng tin cậy tuyệt đối. Một producer không được ủy quyền có thể cố yêu cầu server gửi dữ liệu tới queue ngoài phạm vi mong muốn.

Các biện pháp đáng cân nhắc:

- Cấp quyền theo **vhost**, exchange và queue ở mức tối thiểu; dùng credentials/secret riêng cho producer và server.
- Xác thực/ủy quyền request ở tầng ứng dụng, xác thực định dạng payload và **không đưa dữ liệu nhạy cảm vào response** nếu danh tính caller không được bảo đảm.
- Giới hạn kích thước message, timeout xử lý, số request in-flight, prefetch và số worker; đo queue depth và độ trễ RPC.
- Kiểm soát tên/phạm vi `replyTo` theo contract và quyền broker. Với một mạng nhiều tenant, không cho server tự do publish vào mọi queue chỉ vì client khai báo tên queue.
- Sử dụng TLS và xác minh chứng chỉ khi kết nối qua môi trường không tin cậy; không log password hoặc payload chứa bí mật.
- Đối với reply queue tạm thời, đóng connection/channel đúng vòng đời để broker dọn tài nguyên; với queue có tên cố định, cần TTL/giới hạn lưu trữ và quy trình cleanup phù hợp.

**Tại sao RPC làm tăng tải?** Mỗi request tạo tối thiểu một message gửi đi và một message phản hồi, cộng với tài nguyên chờ kết quả. Nếu mọi luồng web chặn để đợi một downstream chậm, số thread/connection chờ có thể tăng, gây lan truyền sự cố. Đặt timeout rõ ràng, giới hạn concurrency, dùng bulkhead/circuit breaker ở nơi thích hợp và ưu tiên mô hình event-driven khi không thực sự cần trả kết quả tức thời.

## 8. Spring AMQP: `RabbitTemplate.convertSendAndReceive(...)`

Spring Rabbit cung cấp API request-reply để giảm phần code quản lý `replyTo`, consumer reply và correlation. Ứng dụng Spring Boot thường chỉ cần `spring-boot-starter-amqp` và cấu hình broker.

### 8.1. Dependency và cấu hình

Trong Maven có Spring Boot parent/BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Ví dụ `application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
```

### 8.2. Gateway phía client

```java
package example.rpc.spring;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SquareRpcGateway {
    private final RabbitTemplate rabbitTemplate;

    public SquareRpcGateway(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String square(long input) {
        Object reply = rabbitTemplate.convertSendAndReceive(
                "", "demo.rpc.square.requests", "square:" + input);

        if (reply == null) {
            throw new IllegalStateException("RPC timed out without a reply");
        }
        return (String) reply;
    }
}
```

Trong cấu hình thông thường, `RabbitTemplate` tự quản lý correlation và đường nhận reply cho `convertSendAndReceive(...)`; nếu hết `replyTimeout`, method có thể trả `null` thay vì nhận một response. Cần đặt **reply timeout** theo yêu cầu SLA, chẳng hạn `spring.rabbitmq.template.reply-timeout: 5s` khi Boot quản lý template, hoặc cấu hình trực tiếp `rabbitTemplate.setReplyTimeout(5000L)` trên template riêng.

Một `RabbitTemplate` có thể dùng **Direct Reply-To** khi broker/client hỗ trợ. Điều này không nhất thiết tạo reply queue tạm kiểu `queueDeclare("",...)` như code Java Client ở phần 4. Nếu ứng dụng cần reply queue cố định/khả năng đặc biệt, phải cấu hình `replyAddress` và listener container nhận reply tương ứng theo cơ chế của Spring Rabbit; không chỉ điền một tên queue vào property rồi kỳ vọng framework tự vận hành mọi thứ.

### 8.3. Server phía Spring với `@RabbitListener`

```java
package example.rpc.spring;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SquareRpcHandler {

    @RabbitListener(queues = "demo.rpc.square.requests")
    public String handle(String request) {
        if (!request.startsWith("square:")) {
            return "ERROR:unknown-operation";
        }
        try {
            long input = Long.parseLong(request.substring("square:".length()));
            return Long.toString(Math.multiplyExact(input, input));
        } catch (NumberFormatException | ArithmeticException invalid) {
            return "ERROR:invalid-number-or-overflow";
        }
    }
}
```

Với listener adapter và message conversion mặc định phù hợp, Spring lấy request đã chuyển đổi vào method, rồi **dùng giá trị trả về để tạo reply** đến `replyTo` do caller cung cấp. Framework hỗ trợ quản lý reply/correlation; bạn không cần tự gọi `basicPublish` với `replyTo` trong handler đơn giản. Nếu tự tạo message reply, custom message converter hoặc dùng các container cấu hình thủ công, cần kiểm tra hợp đồng header/correlation cho từng phiên bản và cách wiring.

Trong ứng dụng demo, request queue phải được tạo trên broker trước khi listener bắt đầu, hoặc được khai báo thông qua topology bean/RabbitAdmin có kiểm soát. `@RabbitListener(queues = "...")` tự nó **không định nghĩa exchange, binding và queue đầy đủ**. Với production, bảo đảm topology do đúng owner provision và tránh tạo nhầm tài nguyên bởi service không có quyền quản trị.

### So sánh Java Client và Spring AMQP

| Nhu cầu | Java Client thuần | Spring AMQP |
| --- | --- | --- |
| Publish request | `channel.basicPublish(...)` với `replyTo`, `correlationId`. | `RabbitTemplate.convertSendAndReceive(...)`. |
| Tạo reply queue/consumer | Tự `queueDeclare`, `basicConsume`. | `RabbitTemplate` thường quản lý reply path; có thể dùng Direct Reply-To. |
| Ghép correlation | Tự kiểm tra response property và quản lý pending map. | Template xử lý correlation nội bộ trong trường hợp tiêu chuẩn. |
| Server trả response | Tự publish đến request `replyTo` và sao chép `correlationId`. | `@RabbitListener` return value được adapter chuyển thành reply. |
| Timeout, duplicate, idempotency | Ứng dụng chịu trách nhiệm. | Vẫn là trách nhiệm ứng dụng; template không tạo exactly-once. |
| Kiểm soát cấp thấp | Linh hoạt nhưng nhiều code vòng đời/kết nối. | Ít boilerplate; cần hiểu cấu hình converter/container/template. |

## 9. Khi nào nên dùng RPC, khi nào nên dùng event?

RPC qua RabbitMQ hữu ích khi hệ thống đã dùng broker, request có thời gian xử lý chấp nhận được và caller thật sự cần một kết quả. Tuy nhiên nó **vẫn tạo phụ thuộc thời gian**: caller phải chờ server đủ lâu hoặc chấp nhận timeout.

| Tình huống | Mẫu thường phù hợp | Lý do |
| --- | --- | --- |
| Người dùng cần giá tính thuế để hiển thị ngay | HTTP/gRPC hoặc RPC messaging có timeout rõ ràng | Cần câu trả lời trực tiếp. |
| Gửi email sau khi tạo đơn hàng | Event một chiều | Caller không cần giữ request chờ email gửi xong. |
| Xử lý xuất báo cáo mất vài phút | Command + `jobId` + event/trạng thái hoàn thành | Giảm thread chờ và rủi ro timeout. |
| Tra cứu nhỏ giữa hai service đã tích hợp RabbitMQ | Request-reply qua Spring Rabbit/Java Client | Có thể tái sử dụng hạ tầng messaging, nhưng phải quản lý correlation và deadline. |
| Thanh toán hoặc chuyển tiền | API/command có idempotency và trạng thái bền vững | Timeout không chứng minh chưa thực hiện; không thể chỉ dựa vào correlation ID. |

Tránh xây một chuỗi RPC đồng bộ sâu qua nhiều service trên RabbitMQ mà không có timeout tổng, giới hạn tải và fallback. Bảo đảm độ tin cậy của một **message** không đồng nghĩa đảm bảo độ sẵn sàng của toàn bộ chuỗi nghiệp vụ.

## 10. Kiểm thử và chẩn đoán request-reply

| Ca thử | Cách thực hiện | Kỳ vọng |
| --- | --- | --- |
| **T1 — Luồng thành công** | Chạy server rồi client gửi `square:7`. | Nhận `49` cùng correlation ID khớp. |
| **T2 — Server chưa chạy** | Chạy client trước, không có consumer server. | Request có thể nằm ở request queue; client timeout; server chạy sau vẫn có thể xử lý request. |
| **T3 — Input lỗi** | Gửi `square:abc` hoặc `unknown:7`. | Server trả lỗi có cấu trúc và giữ correlation ID, không requeue vô hạn. |
| **T4 — Trả response trễ** | Tạm tăng thời gian xử lý server vượt timeout. | Client timeout; response đến sau có thể bị bỏ qua hoặc queue reply đã bị xóa. |
| **T5 — Sai correlation ID** | Trong vhost test, gửi một reply mang ID khác vào reply queue. | Client không hoàn thành nhầm future; ghi nhận unknown reply. |
| **T6 — Nhiều request song song** | Dùng pending map và các correlation ID riêng. | Mỗi response chỉ hoàn thành đúng future; không rò rỉ pending khi timeout. |
| **T7 — Client restart** | Đóng client khi server còn xử lý. | Exclusive reply queue bị xóa; server có thể không gửi response đến nơi còn tồn tại. |
| **T8 — Retry cùng nghiệp vụ** | Gửi lại một request với ID nghiệp vụ cũ, attempt/correlation mới. | Server idempotent không lặp side effect; theo dõi được từng attempt. |

### Triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Cần kiểm tra |
| --- | --- |
| Client luôn timeout | Request có vào đúng queue/vhost? Server có consume? `replyTo` có hợp lệ? Quyền publish response? Reply consumer đã đăng ký? |
| Server log đã xử lý nhưng client không nhận | Reply queue bị xóa/không còn consumer, routing key sai, response đến muộn, correlation ID sai. |
| Client nhận nhầm hoặc mất response khi scale | Nhiều instance dùng chung một queue reply như competing consumers; mapping correlation không thống nhất. |
| Request bị xử lý nhiều lần | Requeue/redelivery, client retry sau timeout, thiếu idempotency key. |
| Số lượng reply queue/connection tăng nhanh | Tạo một queue/connection cho mỗi request mà không dọn; nên tái sử dụng theo instance hoặc cân nhắc Direct Reply-To. |
| CPU/latency tăng cao | Quá nhiều caller chờ, server chậm, prefetch/concurrency thiếu phù hợp, reply handler chạy nghiệp vụ nặng. |

Khi debug, nên log **`correlationId`, `businessRequestId`, exchange/routing key, reply queue, thời gian bắt đầu/kết thúc, timeout và exception class**. Tránh log credentials hoặc payload nhạy cảm; trên broker kiểm tra `messages_ready`, `messages_unacknowledged`, consumer count và connection/channel count của đúng vhost.

## 11. Những nguyên tắc triển khai production

1. **Có deadline:** caller không chờ vô hạn; truyền hoặc quản lý timeout tổng theo SLA.
2. **Ghép response chính xác:** dùng một correlation ID độc lập cho mỗi lời gọi/attempt, giữ nó trong response và xóa pending state đúng vòng đời.
3. **Có idempotency:** server nhận biết yêu cầu nghiệp vụ trùng khi caller retry hoặc broker redeliver.
4. **Không giả định reply bền vững:** exclusive queue và Direct Reply-To có thể mất khi client mất kết nối; nếu cần kết quả lâu dài, lưu trạng thái nghiệp vụ riêng.
5. **Xử lý lỗi tường minh:** định nghĩa response lỗi và đường DLQ/retry; một message bị dead-letter không mặc nhiên trả được lỗi về caller.
6. **Kiểm soát tải:** dùng prefetch, bounded worker pool, giới hạn in-flight request và quan sát độ trễ.
7. **Bảo vệ `replyTo`:** xác thực caller, giới hạn quyền broker và không phát tán dữ liệu nhạy cảm tới địa chỉ reply tùy ý.
8. **Tách bảo đảm của message và nghiệp vụ:** publisher confirms, manual ack, durable request queue, DLX/quorum queue và outbox giúp tăng độ tin cậy nhưng không tự tạo exactly-once RPC.

## 12. Câu hỏi tự đánh giá

1. `replyTo` nằm ở đâu trong message AMQP và server sử dụng nó như thế nào để publish response?
2. RabbitMQ dùng `correlationId` để định tuyến tới queue hay ứng dụng dùng nó để ghép response?
3. Vì sao hai client instance không nên dùng chung một reply queue có competing consumers mà không có thiết kế phân phối tương ứng?
4. Queue `queueDeclare("", false, true, true, null)` có các thuộc tính nào và điều gì xảy ra khi connection sở hữu đóng?
5. Client timeout có chứng minh server chưa xử lý request không? Retry cần giữ ID nào để bảo đảm idempotency?
6. Vì sao phải đăng ký reply consumer và pending request **trước** khi publish trong thiết kế RPC?
7. Nếu server ACK request ngay sau `basicPublish` response nhưng connection đứt, điều gì có thể xảy ra? Publisher confirms giúp đến mức nào?
8. `RabbitTemplate.convertSendAndReceive(...)` có nhất thiết tạo reply queue thật như Java Client demo không?
9. Khi nào nên trả `jobId` và phát event hoàn thành thay cho một RPC chờ lâu?

**Tiêu chí hoàn thành:** tự viết được một RPC client tạo reply queue, truyền `replyTo` và `correlationId`; một RPC server trả response đúng queue, đúng correlation ID; giải thích được cách quản lý nhiều future đang chờ, xử lý timeout/late reply và lựa chọn phù hợp giữa Java Client, Spring AMQP RPC và event-driven messaging. Đây là nền tảng để kết hợp request-reply với publisher confirms, consumer acknowledgements, retry, dead-letter và các cơ chế vận hành RabbitMQ đáng tin cậy.
