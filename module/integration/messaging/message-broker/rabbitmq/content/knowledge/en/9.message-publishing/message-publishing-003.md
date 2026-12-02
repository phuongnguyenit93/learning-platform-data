# Gửi vào exchange không tồn tại và hậu quả đối với channel

> **Chương:** Gửi thông điệp  
> **Bài học:** Gửi vào exchange không tồn tại và hậu quả đối với channel  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ qua RabbitMQ; exchange, queue, binding, routing, publisher/consumer Java và Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích điều xảy ra khi publisher gọi `basic.publish` tới **một exchange không tồn tại trong vhost đang kết nối**.
2. Phân biệt lỗi giao thức `404 NOT_FOUND` khiến **channel bị đóng** với tình huống **unroutable message** khi exchange tồn tại nhưng không có queue phù hợp.
3. Đăng ký `ShutdownListener`, phân tích `ShutdownSignalException` và giải thích vì sao `basicPublish` có thể trả về mà thao tác publish vẫn thất bại.
4. Không dùng lại một channel đã bị broker đóng; biết khi nào tạo **channel mới** trên connection còn sống.
5. Thực hành bằng RabbitMQ Java Client, so sánh `channel.close(404)` với `basic.return(NO_ROUTE)`, quan sát qua UI/CLI/API.
6. Thiết kế xử lý lỗi phù hợp với publisher confirms, retry/idempotency, Spring AMQP và quy trình triển khai topology.

**Kết quả nghiệm thu:** publisher cố tình gửi vào exchange có tên ngẫu nhiên chưa được khai báo; quan sát channel shutdown `404` nhưng connection vẫn mở; thử gửi tiếp trên channel đã đóng bị từ chối; tạo channel khác để publish hợp lệ. Trường hợp đối chứng: exchange tồn tại nhưng routing key không khớp binding sẽ gây `basic.return` nếu bật `mandatory=true`, **không phải đóng channel**.

## 2. Exchange là tài nguyên phải tồn tại khi publish

Trong AMQP 0-9-1, publisher không gửi trực tiếp tới queue khi gọi `basic.publish` thông thường: publisher gửi vào một **exchange**, exchange căn cứ type và binding để định tuyến message đến các queue.

```mermaid
flowchart LR
    P["Publisher Java / Spring"] -->|"basic.publish(exchange, routingKey)"| X{"Exchange"}
    X -->|"Binding và quy tắc định tuyến"| Q[("Queue")]
    Q --> C["Consumer"]
```

Ví dụ:

```java
channel.basicPublish(
        "orders.events",    // exchange name
        "orders.created",   // routing key
        properties,
        jsonPayload
);
```

Tên `orders.events` là exchange trong **vhost** của connection; `orders.created` chỉ là routing key. Một exchange kiểu `direct` yêu cầu key khớp chính xác binding key; `topic` cho phép wildcard `*` và `#` trong binding; `fanout` bỏ qua routing key. Broker **không cần mở JSON payload** để tìm queue.

### 2.1 Đừng nhầm với default exchange

RabbitMQ có default exchange tên chuỗi rỗng `""`. Đây là direct exchange đặc biệt đã tồn tại trong vhost. Thông thường mỗi queue được tự động bind với default exchange bằng tên queue; do đó:

```java
channel.basicPublish("", "invoice.queue", null, body);
```

Lệnh này publish tới một **exchange có thật**. Nếu `invoice.queue` không tồn tại thì message có thể **unroutable**; đó **không phải** lỗi “exchange không tồn tại”. Bài này cố tình dùng **tên exchange khác rỗng, chưa declare** để tái hiện lỗi cần học.

### 2.2 Bốn tình huống cần phân biệt

| Tình huống | Exchange có thật? | Routing có đích? | Kết quả |
|---|:---:|:---:|---|
| Publish vào `absent.exchange` chưa được khai báo | **Không** | Không xét được binding | Broker gửi `channel.close` với reply code **`404 NOT_FOUND`**. |
| Publish vào `orders.events` đã có, nhưng key không khớp queue nào | Có | Không | **Unroutable**; có thể nhận `basic.return` nếu `mandatory=true` và không có tuyến thay thế. |
| Publish vào exchange và key khớp binding | Có | Có | Message được định tuyến đến queue đích theo exchange type. |
| Publish vào default exchange `""` với routing key là tên queue chưa tồn tại | Có | Không | Unroutable; không phải lỗi thiếu exchange. |

**Điểm quyết định:** lỗi thiếu exchange xảy ra **trước** giai đoạn xác định queue đích của publish. Broker đóng channel vì publisher tham chiếu tài nguyên không tồn tại. Không có “kho lưu tạm” ở exchange để đợi exchange/queue được tạo sau.

## 3. Trình tự khi publish tới exchange không tồn tại

Giả sử một connection đã mở, channel #1 đang hoạt động và chưa hề có exchange tên `lab.missing.abc123`. Publisher gửi:

```java
channel.basicPublish(
        "lab.missing.abc123",
        "some.key",
        true,
        null,
        "hello".getBytes(StandardCharsets.UTF_8)
);
```

Broker không tìm thấy exchange tên này trong vhost. RabbitMQ gửi frame **`channel.close`** với **`404 NOT_FOUND`**. Java Client ghi nhận shutdown; đối tượng channel trở thành **không dùng lại được**.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant CH as Channel #1
    participant R as RabbitMQ
    P->>CH: basicPublish("lab.missing.abc123", key, body)
    CH->>R: basic.publish + content frames
    R-->>CH: channel.close(404 NOT_FOUND)
    CH-->>P: ShutdownListener / ShutdownSignalException
    Note over P,R: Channel #1 CLOSED; connection có thể vẫn OPEN
    P->>R: Mở Channel #2 trên connection còn sống
    P->>R: Khai báo đúng exchange + queue + binding
    P->>R: Publish một lần mới kèm confirm
```

### 3.1 Hậu quả ở từng đối tượng

| Đối tượng | Hậu quả điển hình |
|---|---|
| **Message đang publish vào exchange thiếu** | Không thể định tuyến qua exchange không tồn tại, không có cơ chế phát lại tự động. |
| **Channel gây lỗi** | Bị broker đóng; `channel.isOpen()` trở thành `false`. Gọi tiếp có thể ném `AlreadyClosedException`. |
| **Connection sở hữu channel** | Có thể vẫn **mở**; các channel khác có thể hoạt động bình thường. |
| **Các channel khác** | Không tự đóng chỉ vì channel #1 bị lỗi `404`; chỉ bị ảnh hưởng nếu có lỗi connection riêng. |
| **Publish outstanding cùng channel** | Kết quả của các lần chưa có confirm phải đánh giá theo trạng thái đã xác nhận và chính sách retry, không suy đoán tất cả cùng thất bại. |
| **Automatic recovery** | Khôi phục connection bị mất không đồng nghĩa sửa channel-level protocol error do thiếu exchange. |

### 3.2 Vì sao `basicPublish` có thể trả về trước khi nhận lỗi?

AMQP `basic.publish` không có một phản hồi RPC đồng bộ “publish-ok” ngay tại lời gọi. Trong RabbitMQ Java Client, lời gọi có thể ghi các frame vào socket rồi **trả về** trước khi broker đọc tên exchange và gửi `channel.close`.

```java
channel.basicPublish("lab.exchange.does.not.exist", "key", null, body);
System.out.println("sent"); // KHÔNG chứng minh broker đã chấp nhận.
```

Có thể thấy console `sent` rồi **sau đó** mới thấy callback shutdown. Một lần chạy khác có thể nhận exception ngay ở lệnh publish hoặc ở lệnh sử dụng channel tiếp theo, tùy timing. Quy tắc broker vẫn là: **exchange không tồn tại → channel-level exception và channel đóng**.

Do đó, không lấy “phương thức Java không ném exception” làm thước đo đáng tin cậy về publish success.

### 3.3 Có nên thử lại trên chính channel cũ?

**Không.** Một AMQP channel đã đóng là tài nguyên có lifecycle đã kết thúc. Không có API “mở lại đúng channel đó” để sửa một lỗi `404`. Nếu connection còn hoạt động, hãy:

1. Xác định tên exchange/vhost thực sự cần dùng.
2. Đảm bảo exchange được khai báo đúng type/thuộc tính bởi thành phần sở hữu topology.
3. Tạo **channel mới** từ connection còn sống.
4. Publish trên channel mới với cơ chế confirm và xử lý retries thích hợp.

Không lặp gọi `basicPublish` trên một `Channel` đã bị broker đóng. Điều đó chỉ tiếp tục sinh lỗi client như `AlreadyClosedException`.

## 4. Đọc nguyên nhân bằng `ShutdownListener`

RabbitMQ Java Client cung cấp listener cho cả connection và channel:

```java
channel.addShutdownListener(signal -> {
    System.err.println("[CHANNEL SHUTDOWN] " + signal);
    System.err.println("hard=" + signal.isHardError());
    System.err.println(
            "byApplication=" + signal.isInitiatedByApplication());

    Object reason = signal.getReason();
    if (reason instanceof AMQP.Channel.Close close) {
        System.err.println("code=" + close.getReplyCode());
        System.err.println("text=" + close.getReplyText());
    }
});

connection.addShutdownListener(signal ->
        System.err.println("[CONNECTION SHUTDOWN] " + signal));
```

Với publish tới missing exchange, log minh họa:

```text
[CHANNEL SHUTDOWN]
hard=false
byApplication=false
code=404
text=NOT_FOUND - no exchange 'lab.missing.abc123' in vhost '/'
```

Reply text và trình tự log có thể khác tùy phiên bản broker và thời điểm callback.

| Thuộc tính | Ý nghĩa |
|---|---|
| `ShutdownSignalException.isHardError() == false` | Shutdown cấp **channel**, không phải connection. Chữ “hard” nói về phạm vi, không phải mức độ nguy hiểm. |
| `isInitiatedByApplication() == false` | Không phải lời gọi `channel.close()` chủ động từ ứng dụng. |
| `getReason() instanceof AMQP.Channel.Close` | Lý do đóng theo giao thức AMQP; đọc `getReplyCode()` và `getReplyText()`. |
| `404 NOT_FOUND` | Tài nguyên được tham chiếu không tồn tại. Cần đối chiếu thao tác publish và reply text để biết chính xác là exchange thiếu. |
| `channel.isOpen()` / `connection.isOpen()` | Hai trạng thái có thể lần lượt là `false` và `true`. |

Không thấy connection listener báo shutdown **không** có nghĩa ứng dụng không gặp lỗi: channel có thể chết riêng lẻ.

### 4.1 Các lỗi tương tự nhưng không giống nhau

| Reply code | Hoàn cảnh minh họa | Cách xử lý chính |
|---|---|---|
| `404 NOT_FOUND` | Publish tới exchange chưa tồn tại; passive declare tài nguyên thiếu | Xác minh tên, vhost và topology; tạo channel mới sau lỗi. |
| `406 PRECONDITION_FAILED` | Declare exchange cùng tên nhưng type khác; queue có thuộc tính không tương thích | Sửa hợp đồng topology, không retry trên channel đã đóng. |
| `403 ACCESS_REFUSED` | User thiếu quyền phù hợp với tài nguyên/vhost | Sửa quyền, không reconnect vô hạn. |
| `320 CONNECTION_FORCED` | Broker/admin chủ động đóng connection | Kiểm tra log broker và chính sách reconnect. |
| Lỗi TCP/heartbeat | Đứt đường truyền, không có AMQP close frame đầy đủ | Connection recovery và kiểm tra publish chưa xác nhận. |

Không dựa vào số `404` đơn lẻ để kết luận thiếu exchange: còn phải xem exchange name, vhost và method đang chạy.

## 5. Missing exchange khác unroutable message như thế nào?

### 5.1 Trường hợp A: exchange không tồn tại

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: basic.publish(exchange="missing", mandatory=true)
    R-->>P: channel.close(404 NOT_FOUND)
    Note over P,R: Channel bị đóng; không phải basic.return
```

Cờ `mandatory=true` **không** làm broker tự tạo exchange; nó cũng không đổi `channel.close(404)` thành một sự kiện `basic.return`.

### 5.2 Trường hợp B: exchange tồn tại, không có binding khớp

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: basic.publish(exchange="existing", key="unmatched", mandatory=true)
    R-->>P: basic.return(312 NO_ROUTE)
    opt Publisher confirms đang bật
        R-->>P: publisher confirm ACK có thể vẫn được gửi
    end
    Note over P,R: Channel vẫn hoạt động
```

| Tín hiệu | Missing exchange | Existing exchange nhưng unroutable |
|---|---|---|
| Tài nguyên exchange | **Không tồn tại** | **Tồn tại** |
| Frame quan trọng | `channel.close` | `basic.return` nếu mandatory và không có route thay thế |
| Mã minh họa | `404 NOT_FOUND` | `312 NO_ROUTE` |
| Channel | Đóng | Vẫn mở trong hành vi bình thường |
| `mandatory=true` | Không sửa lỗi | Giúp phát hiện unroutable |
| Cách sửa | Khai báo/đổi đúng exchange và **tạo channel mới** | Sửa binding/routing key/queue hoặc cấu hình alternate exchange |
| Broker tự phát lại message cũ? | Không | Không |

**Publisher confirm** không tự tạo exchange hoặc binding. Với missing exchange, không mặc định sẽ nhận confirm NACK theo cách giống mọi lỗi khác: kết quả quan trọng là **channel bị đóng**. Những publish chưa có confirm dương tính phải được đánh giá theo từng message.

**Alternate exchange:** nếu đã cấu hình AE cho exchange chính và AE định tuyến được tới queue, kết quả `basic.return` có thể khác vì có route thay thế. Trong bài lab dưới đây **không khai báo AE** để quan sát rõ `NO_ROUTE`.

**Kết luận phần đầu:** hãy phân loại lỗi theo *exchange tồn tại hay không*, *channel có bị đóng không* và *loại AMQP frame broker gửi*, không chỉ theo việc có message xuất hiện ở queue hay không.

## 6. Lab Java hoàn chỉnh: quan sát channel đóng rồi publish trên channel mới

Bài thực hành dùng RabbitMQ Java Client 5.x, JDK 17+ và Maven. Hai mode:

- **`missing`:** publish tới một exchange **chưa được khai báo** với tên ngẫu nhiên, chờ `404`, thử dùng channel cũ rồi tạo channel mới để publish hợp lệ.
- **`unroutable`:** publish tới exchange **đã khai báo** nhưng routing key không có binding, kiểm tra `basic.return` và channel vẫn hoạt động.

**Điều kiện:** có RabbitMQ lab trên `127.0.0.1:5672` hoặc một endpoint do bạn kiểm soát, user có quyền `configure`/`write`/`read` tương ứng trên vhost. Chỉ sử dụng queue/exchange mang tiền tố `lab.publish.`; không chạy trên tài nguyên production.

### 6.1 Cấu trúc dự án và dependency

```text
rabbitmq-missing-exchange-lab/
├── pom.xml
└── src/main/java/demo/MissingExchangeLab.java
```

Nội dung `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-missing-exchange-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Ví dụ dùng `amqp-client` 5.25.0 để minh họa API. Ứng dụng thực tế cần sử dụng phiên bản dependency đã được quản lý và kiểm tra tương thích với RabbitMQ broker.

### 6.2 Mã nguồn `MissingExchangeLab.java`

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.AlreadyClosedException;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class MissingExchangeLab {

    private static final String EXISTING_EXCHANGE =
            "lab.publish.valid.exchange";
    private static final String VALID_QUEUE =
            "lab.publish.valid.queue";
    private static final String VALID_KEY =
            "lab.publish.ok";

    static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    static ConnectionFactory newFactory() {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(
                Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));
        factory.setRequestedHeartbeat(30);

        // Chỉ dùng để minh họa: lỗi channel 404
        // không được auto connection recovery "sửa hộ".
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        return factory;
    }

    static byte[] json(String eventId) {
        String body = """
                {"eventId":"%s",
                 "eventType":"lab.message.sent",
                 "schemaVersion":1}
                """.formatted(eventId);
        return body.getBytes(StandardCharsets.UTF_8);
    }

    static AMQP.BasicProperties properties(String eventId) {
        return new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2)
                .messageId(eventId)
                .build();
    }

    static void logShutdown(ShutdownSignalException signal) {
        System.err.println("hard=" + signal.isHardError()
                + ", byApplication="
                + signal.isInitiatedByApplication());

        Object reason = signal.getReason();
        if (reason instanceof AMQP.Channel.Close close) {
            System.err.println("Channel.Close code="
                    + close.getReplyCode()
                    + ", text=" + close.getReplyText());
        } else if (reason instanceof AMQP.Connection.Close close) {
            System.err.println("Connection.Close code="
                    + close.getReplyCode()
                    + ", text=" + close.getReplyText());
        } else {
            System.err.println("reason=" + reason);
        }
    }

    // Chỉ dùng trong lab. Tài nguyên mới có tiền tố riêng.
    static void setupValidTopology(Channel channel) throws IOException {
        channel.exchangeDeclare(
                EXISTING_EXCHANGE,
                BuiltinExchangeType.DIRECT,
                true
        );
        channel.queueDeclare(
                VALID_QUEUE, true, false, false, null);
        channel.queueBind(
                VALID_QUEUE, EXISTING_EXCHANGE, VALID_KEY);
    }

    static void runMissing(Connection connection) throws Exception {
        String missingExchange = "lab.missing."
                + UUID.randomUUID().toString().replace("-", "");

        Channel broken = connection.createChannel();
        CountDownLatch shutdown = new CountDownLatch(1);

        broken.addShutdownListener(signal -> {
            System.err.println("[CHANNEL SHUTDOWN]");
            logShutdown(signal);
            shutdown.countDown();
        });

        System.out.println(
                "Publishing to absent exchange " + missingExchange);

        try {
            broken.basicPublish(
                    missingExchange,
                    "lab.key",
                    true, // mandatory không cứu missing exchange
                    properties("evt-missing-1"),
                    json("evt-missing-1")
            );
            System.out.println(
                    "basicPublish returned; not a broker confirmation");
        } catch (IOException | AlreadyClosedException error) {
            System.out.println(
                    "Publish call failed: " + error.getMessage());
        }

        if (!shutdown.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "No channel shutdown observed; inspect broker logs");
        }

        System.out.println("Broken channel open? " + broken.isOpen());
        System.out.println("Connection open? " + connection.isOpen());

        // Minh họa không thể sử dụng lại channel đã đóng.
        try {
            broken.basicPublish(
                    "", VALID_QUEUE, null, json("evt-second"));
            System.out.println(
                    "Unexpected: closed channel accepted publish");
        } catch (IOException | AlreadyClosedException expected) {
            System.out.println(
                    "Expected error on closed channel: "
                            + expected.getClass().getSimpleName());
        }

        // Phục hồi đúng phạm vi: tạo channel MỚI trên connection
        // còn mở và khai báo đúng exchange/queue/binding.
        try (Channel healthy = connection.createChannel()) {
            setupValidTopology(healthy);
            healthy.confirmSelect();

            String eventId = UUID.randomUUID().toString();
            healthy.basicPublish(
                    EXISTING_EXCHANGE,
                    VALID_KEY,
                    true,
                    properties(eventId),
                    json(eventId)
            );
            healthy.waitForConfirmsOrDie(5_000);

            System.out.println(
                    "NEW channel publish confirmed: " + eventId);
            System.out.println(
                    "New channel open? " + healthy.isOpen());
        }
    }

    static void runUnroutable(Connection connection) throws Exception {
        try (Channel channel = connection.createChannel()) {
            setupValidTopology(channel);

            String wrongRoutingKey = "lab.unmatched."
                    + UUID.randomUUID().toString().replace("-", "");

            AtomicBoolean seenReturn = new AtomicBoolean(false);
            CountDownLatch returnLatch = new CountDownLatch(1);

            channel.addReturnListener(reply -> {
                seenReturn.set(true);
                System.out.println("[BASIC.RETURN] code="
                        + reply.getReplyCode()
                        + ", text=" + reply.getReplyText()
                        + ", key=" + reply.getRoutingKey());
                returnLatch.countDown();
            });

            channel.addShutdownListener(signal -> {
                System.err.println("[UNEXPECTED CHANNEL SHUTDOWN]");
                logShutdown(signal);
            });

            channel.confirmSelect();
            String eventId = UUID.randomUUID().toString();
            channel.basicPublish(
                    EXISTING_EXCHANGE,
                    wrongRoutingKey,
                    true,
                    properties(eventId),
                    json(eventId)
            );

            channel.waitForConfirmsOrDie(5_000);
            returnLatch.await(3, TimeUnit.SECONDS);

            System.out.println("Return seen? " + seenReturn.get());
            System.out.println(
                    "Confirm received, but no queue matched this key");
            System.out.println("Channel open? " + channel.isOpen());
            System.out.println(
                    "Connection open? " + connection.isOpen());
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1
                || (!args[0].equals("missing")
                && !args[0].equals("unroutable"))) {
            System.out.println(
                    "Usage: MissingExchangeLab missing|unroutable");
            return;
        }

        try (Connection connection =
                     newFactory().newConnection("missing-exchange-lab")) {
            connection.addShutdownListener(signal ->
                    System.out.println(
                            "[CONNECTION SHUTDOWN] "
                                    + signal.getMessage()));

            if (args[0].equals("missing")) {
                runMissing(connection);
            } else {
                runUnroutable(connection);
            }
        }
    }
}
```

### 6.3 Những điểm cần quan sát trong code

- `missingExchange` được sinh ngẫu nhiên. **Không có lệnh `exchangeDeclare`** cho tên này, nên broker sẽ báo missing exchange trong môi trường lab bình thường.
- `broken.addShutdownListener` được đăng ký **trước khi publish**. `CountDownLatch` giúp chờ callback bất đồng bộ, không suy đoán dựa vào sleep.
- `isHardError=false`, `AMQP.Channel.Close` với `404` và `broken.isOpen=false` xác nhận **channel-level protocol exception**.
- `connection.isOpen` có thể vẫn `true` dù channel vừa đóng, nên không cần đóng cả connection để phục hồi một lỗi riêng của channel.
- Cố publish lần thứ hai trên `broken` bị từ chối; không có chuyện channel cũ tự hồi sinh.
- `healthy` là channel **mới**. Chương trình declare exchange `direct`, queue durable và binding thật; sau đó bật publisher confirm, gửi một message có `messageId`.
- `runUnroutable` chỉ dùng exchange đã tồn tại; routing key tạo ngẫu nhiên không khớp binding `lab.publish.ok`, nên `mandatory=true` yêu cầu broker phát `basic.return` trong topology demo.
- `waitForConfirmsOrDie` không thay thế `basic.return`. Một publish unroutable vẫn có thể có confirm ACK.

**Giới hạn minh họa:** code xử lý lần lượt một publish trên một channel; ứng dụng nhiều publisher/outstanding messages phải ghép confirm/return theo **publish sequence number và message ID**. Tránh dùng một biến `AtomicBoolean` chung cho tất cả publish song song.

### 6.4 Cấu hình tài khoản và chạy

Ví dụ mặc định kết nối `127.0.0.1:5672`, vhost `/` với user `guest`. User `guest` thường chỉ được phép đăng nhập từ loopback; với broker ở máy khác phải dùng tài khoản riêng.

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Trong ứng dụng production, dùng secret manager, TLS và tài khoản có quyền tối thiểu thay vì mật khẩu trong source code.

Từ thư mục chứa `pom.xml`, chạy:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.MissingExchangeLab -Dexec.args=missing

mvn -q compile exec:java -Dexec.mainClass=demo.MissingExchangeLab -Dexec.args=unroutable
```

Trên PowerShell, quote các tham số Maven:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.MissingExchangeLab" "-Dexec.args=missing"

mvn -q compile exec:java "-Dexec.mainClass=demo.MissingExchangeLab" "-Dexec.args=unroutable"
```

### 6.5 Kết quả kỳ vọng cho hai mode

**Mode `missing`** — ví dụ log, thứ tự stdout/stderr có thể khác:

```text
Publishing to absent exchange lab.missing.f47c...
basicPublish returned; not a broker confirmation
[CHANNEL SHUTDOWN]
hard=false, byApplication=false
Channel.Close code=404, text=NOT_FOUND - no exchange ...
Broken channel open? false
Connection open? true
Expected error on closed channel: AlreadyClosedException
NEW channel publish confirmed: d68e...
New channel open? true
```

**Mode `unroutable`** — không có alternate exchange/binding nào nhận key ngẫu nhiên:

```text
[BASIC.RETURN] code=312, text=NO_ROUTE, key=lab.unmatched.5e2c...
Return seen? true
Confirm received, but no queue matched this key
Channel open? true
Connection open? true
```

`312 NO_ROUTE` của **`basic.return`** là một kết quả khác với `404 NOT_FOUND` của **`channel.close`**. Không đưa cả hai vào cùng một nhóm lỗi “publish failed” mà không lưu nguyên nhân.

### 6.6 Nếu nhận `406` khi chạy `setupValidTopology`

Đây là dấu hiệu có thể exchange `lab.publish.valid.exchange` hoặc queue `lab.publish.valid.queue` đã tồn tại với thuộc tính **không tương thích**. Không tự động xóa tài nguyên hiện hữu. Đổi cả hai tên lab theo một bộ tên riêng trong code (và nếu cần cả routing key), hoặc phối hợp owner topology. Chạy lại trên channel mới sau khi đã sửa nguyên nhân.

**Chốt phần thực hành:** có thể chứng minh hậu quả missing exchange chỉ bằng Java client và các callback, không cần restart broker, xóa queue production hoặc can thiệp vào trạng thái cluster.

## 7. Quan sát trên Management UI, CLI và HTTP API

### 7.1 Management UI nhìn được những gì?

Nếu RabbitMQ Management Plugin đã bật, mở `http://127.0.0.1:15672` và chọn đúng vhost:

- **Exchanges:** một exchange `lab.missing.<uuid>` được sinh trong nhánh lỗi **không xuất hiện**, vì code không declare exchange đó.
- **Exchanges:** `lab.publish.valid.exchange` xuất hiện sau khi demo tạo topology, type **direct**, durable.
- **Queues and Streams:** queue `lab.publish.valid.queue` có binding từ exchange hợp lệ với routing key `lab.publish.ok`. Sau một lần publish thành công trên channel mới, nếu queue trước đó rỗng và chưa có consumer, có thể thấy `Ready=1, Unacked=0`.
- **Connections/Channels:** trong thời gian ứng dụng còn mở, connection có thể còn hiển thị dù channel gây `404` đã biến mất khỏi danh sách channel.

**Không chỉ dựa vào giao diện:** channel có thể không còn hiển thị vì nhiều nguyên nhân khác (client chủ động đóng, network fault, channel protocol error). Log `ShutdownListener` với reply code mới xác định được nguyên nhân phù hợp.

Ngoài ra, Management UI thường cung cấp thao tác publish trong **trang của exchange có sẵn**. Nếu bạn truy cập trực tiếp một URL của exchange không tồn tại và nhận HTTP 404, đó **không phải** bằng chứng về AMQP `channel.close(404)`. Để quan sát lỗi trong bài, phải phát lệnh **AMQP basic.publish** như đoạn Java.

### 7.2 CLI tại node RabbitMQ

```bash
rabbitmqctl list_exchanges -p / name type durable

rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
```

Nếu broker trong Docker container tên `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p / name type durable

docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

Lưu ý: hai câu lệnh `list_exchanges` và `list_queues` có **cấu trúc cột khác nhau**. Sau khi chạy `missing` thành công, tìm exchange `lab.publish.valid.exchange` ở bảng exchange và queue `lab.publish.valid.queue` ở bảng queue; tên `lab.missing.<uuid>` không được đưa vào danh sách exchange.

Nếu queue đã có dữ liệu lab cũ hoặc consumer đang nhận, chỉ số Ready có thể khác 1. Đừng purge dữ liệu chỉ vì số liệu không đúng kỳ vọng; xem lịch sử publish, người tiêu thụ và vhost trước.

### 7.3 Management HTTP API

Ví dụ đọc exchange và queue qua HTTP API trên Management port `15672`. Vhost `/` được encode thành `%2F` trong đường dẫn:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/exchanges/%2F/lab.publish.valid.exchange"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.publish.valid.queue"
```

HTTP `404` khi GET metadata exchange không tồn tại chỉ là **mã phản hồi của Management HTTP API**, không phải frame AMQP mà publisher Java nhận. Tương tự, `401` hoặc `403` khi gọi API có thể là vấn đề xác thực/quyền truy cập, không phải exchange tự nhiên biến mất.

**Không đưa mật khẩu vào URL, log hoặc lệnh command line lưu trong history.** Dùng tài khoản lab đúng quyền, HTTPS/VPN/allowlist khi truy cập ngoài máy local.

### 7.4 Broker log và app log

Khi điều tra, ghép thông tin:

| Nguồn | Trường dữ liệu hữu ích |
|---|---|
| App publisher | Tên exchange, routing key, vhost, message ID, trạng thái confirm, shutdown signal |
| `ShutdownSignalException` | `isHardError`, `isInitiatedByApplication`, `replyCode`, `replyText` |
| Broker log | Protocol exception, client connection, vhost, tên exchange thiếu |
| Management UI/API | Exchange có tồn tại không, type và binding, channel/connection count |
| Queue metrics | Ready, Unacked, consumer count, publish/deliver/ack rates |
| Monitoring | Tần suất channel close `404`, return `NO_ROUTE`, outstanding confirms |

## 8. Các nguyên nhân thực tế làm exchange không tồn tại

| Nguyên nhân | Dấu hiệu | Cách kiểm tra/sửa |
|---|---|---|
| **Sai chính tả tên exchange** | Producer dùng `order.event` thay cho `orders.events` | Dùng contract/constants, review cấu hình, test tên exchange. |
| **Sai vhost** | Exchange tồn tại trong vhost `/staging` nhưng client kết nối vhost `/` | Đối chiếu `ConnectionFactory.setVirtualHost`, URL, permissions và UI. |
| **Deployment topology chưa hoàn tất** | Phiên bản producer mới chạy trước bước tạo exchange | Tạo exchange/binding trước khi bật publish, có readiness checks. |
| **Exchange bị xóa sau khi app chạy** | Các publish trước hoạt động bình thường, sau thay đổi bắt đầu `404` | Audit thao tác quản trị/IaC và phục hồi theo owner topology. |
| **Spring RabbitAdmin không khai báo** | Bean exchange không tồn tại, admin chưa chạy hoặc không có quyền | Xác minh bean/declaration lifecycle, account và logs. |
| **Đổi tên exchange trong migration** | Producer mới dùng `events.v2` trước khi tạo `events.v2` ở broker | Rollout có thứ tự và xác minh topology ở từng môi trường. |
| **Khai báo exchange thất bại trước đó** | Log `406 PRECONDITION_FAILED` hoặc `403 ACCESS_REFUSED` | Sửa type/arguments hoặc quyền rồi tạo channel khác để thử lại. |
| **Sai endpoint cluster/môi trường** | Exchange có trong cluster A nhưng app trỏ cluster B | Đối chiếu host/port, TLS, vhost và quyền, không thao tác trên production để thử. |

### 8.1 `exchangeDeclarePassive` có phải bước kiểm tra an toàn không?

Java Client hỗ trợ passive declaration:

```java
channel.exchangeDeclarePassive("orders.events");
```

Nếu exchange **tồn tại**, broker xác nhận mà không tạo mới. Nếu exchange **không tồn tại**, chính `exchangeDeclarePassive` cũng có thể gây `404 NOT_FOUND` và đóng **channel đã dùng để kiểm tra**.

Do đó:

- Khi dùng passive preflight, cân nhắc **một channel riêng dành cho việc kiểm tra**, không dùng chung với channel publisher nhiều message outstanding.
- Không dựa vào preflight rồi cho rằng publish sau đó chắc chắn an toàn: exchange có thể bị xóa **giữa lúc check và publish** (race condition).
- Producer vẫn cần xử lý channel shutdown bất đồng bộ thực tế; preflight không thay thế confirms, returns và retry policy.

### 8.2 Thiếu quyền có phải giống thiếu exchange không?

Không. User không được quyền `write` trên exchange có thể gặp lỗi **ACCESS_REFUSED** hoặc hành vi từ chối tương ứng. Đây là vấn đề **authorization**, không phải luôn `404`. Cần đọc reply code và log broker, sửa permission theo vhost/resource; reconnect liên tục hoặc đổi tên exchange không giải quyết lỗi thiếu quyền.

## 9. Phục hồi đúng cách sau channel shutdown

### 9.1 Cây quyết định

```mermaid
flowchart TD
    A["Publish lỗi / Channel shutdown"] --> B{"Có AMQP Channel.Close 404\nsau publish tới exchange thiếu?"}
    B -->|"Không"| X["Phân loại lỗi khác: connection,\npermission, topology, runtime"]
    B -->|"Có"| C["Ngừng sử dụng channel cũ"]
    C --> D{"Nguyên nhân thiếu exchange?"}
    D -->|"Tên/vhost sai"| E["Sửa cấu hình hoặc contract"]
    D -->|"Topology chưa triển khai"| F["Owner bootstrap/IaC khai báo đúng"]
    D -->|"Bị xóa ngoài ý muốn"| G["Điều tra và khôi phục có kiểm soát"]
    E --> H["Tạo channel MỚI"]
    F --> H
    G --> H
    H --> I["Xác nhận exchange + binding + quyền"]
    I --> J["Publish có confirm/returns,\nretry idempotent nếu cần"]
```

### 9.2 Các bước xử lý trong ứng dụng

1. **Ngừng sử dụng channel lỗi:** giữ shutdown signal để phân tích. Không trả channel hỏng vào pool dùng chung.
2. **Phân biệt phạm vi:** nếu connection vẫn mở, mở channel mới từ connection; nếu connection cũng đóng, giao trách nhiệm khôi phục connection cho một tầng sở hữu rõ ràng.
3. **Sửa nguyên nhân thực:** typo, vhost sai, topology chưa khai báo hoặc bị xóa, thiếu permission.
4. **Đảm bảo quyền sở hữu topology:** không tự động tạo bất kỳ exchange nào khi kiến trúc quy định IaC/RabbitAdmin/bootstrapping quản lý.
5. **Xác minh type/attributes của exchange**, queue/binding và namespace vhost; tránh dùng exchange cùng tên nhưng loại sai.
6. **Publish lại trên channel mới** theo chính sách retry, dùng confirms và `mandatory` khi muốn biết có queue đích.
7. **Theo dõi message chưa xác nhận:** không làm mất dữ liệu trong outbox, cũng không phát lại tràn lan những message đã có confirm dương tính.
8. **Backoff và giới hạn retry:** lỗi cấu hình tĩnh không nên tạo vòng reconnect/channel-create hàng nghìn lần mỗi giây.

### 9.3 Automatic recovery có giúp không?

RabbitMQ Java Client có automatic **connection recovery** và topology recovery để đối phó với một số lỗi mạng hoặc connection. Nhưng lỗi publish vào exchange không tồn tại là **channel-level protocol exception** trong khi connection có thể vẫn khỏe:

- Không có cơ chế tự khôi phục một channel đã đóng do `404` chỉ vì bật automatic connection recovery.
- Không có chuyện broker tự tạo exchange bị thiếu.
- Nếu framework quản lý connection/channel pool, cần để framework quản lý lifecycle, nhưng phải sửa topology trước khi retry thông điệp.

### 9.4 Những message nào cần gửi lại?

| Trạng thái | Hướng xử lý |
|---|---|
| Publish vào exchange thiếu đã rõ `404` | Message **không được định tuyến qua exchange đó** ở lần publish ấy. Chỉ gửi lại sau khi sửa topology trên channel mới. |
| Publish khác đã nhận **confirm ACK** | Không retry mù quáng; kết hợp kiểm tra return/route và hợp đồng ứng dụng. |
| Publish khác còn **chưa có confirm** khi channel đóng | Có thể chưa biết kết quả; dùng event ID ổn định, lưu outstanding, retry có chính sách và consumer idempotency. |
| Confirm timeout hoặc connection mất trong lúc gửi | Không kết luận chắc chắn message đã mất; tránh phát lại với ID mới. |
| Consumer đã commit nhưng mất trước ACK | Message có thể được redeliver; consumer cần idempotency theo `eventId`/`messageId`. |

Với yêu cầu độ tin cậy cao, có thể dùng **transactional outbox**: ghi sự kiện cần phát cùng transaction DB, sau đó worker publish có confirm; khi xảy ra lỗi, outbox giữ trạng thái để retry. Consumer vẫn phải chịu được message trùng.

## 10. Spring AMQP: nhìn lỗi tương ứng thế nào?

Trong Spring Boot, `RabbitTemplate` và `CachingConnectionFactory` thường sở hữu vòng đời channel. Cách exception/callback được bộc lộ có thể khác Java Client thuần, nhưng RabbitMQ **không đổi quy tắc giao thức**: publish tới exchange không tồn tại gây `channel.close(404)`.

### 10.1 Publisher gửi tới exchange được cấu hình

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send() {
        String json = """
                {"eventId":"evt-1001",
                 "eventType":"order.created","schemaVersion":1}
                """;

        MessageProperties properties = new MessageProperties();
        properties.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding("UTF-8");
        properties.setMessageId("evt-1001");

        rabbitTemplate.send(
                "orders.events",  // phải tồn tại trong vhost
                "order.created",
                new Message(
                        json.getBytes(StandardCharsets.UTF_8),
                        properties));
    }
}
```

Nếu `orders.events` không tồn tại, broker có thể đóng channel sau khi client phát lệnh. Việc `send()` trả về mà chưa thấy exception **không** chứng minh publish thành công. Cần cấu hình đúng publisher confirm/return và theo dõi channel errors trong logs/metrics.

### 10.2 Confirm callback và returns callback

Đoạn cấu hình khái niệm:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

CachingConnectionFactory factory =
        new CachingConnectionFactory("127.0.0.1");
factory.setUsername("lab-admin");
factory.setPassword(System.getenv("RABBITMQ_PASS"));

factory.setPublisherConfirmType(
        CachingConnectionFactory.ConfirmType.CORRELATED);
factory.setPublisherReturns(true);

RabbitTemplate template = new RabbitTemplate(factory);
template.setMandatory(true);

template.setReturnsCallback(returned ->
        System.err.println("Unroutable routingKey: "
                + returned.getRoutingKey()));

template.setConfirmCallback((correlation, ack, cause) ->
        System.out.println(
                "Publisher confirm ack=" + ack
                        + ", cause=" + cause));
```

Trong ứng dụng thực tế, đăng ký callbacks/`CorrelationData` trong cấu hình bean/connection factory được quản lý, xử lý timeout và ghép kết quả với từng publish. Không hard-code credentials, không dùng một callback duy nhất để suy ra toàn bộ trạng thái end-to-end.

**Hai giới hạn phải nhớ:**

- `ReturnsCallback` là tín hiệu dành cho **unroutable message** của exchange hợp lệ (có xét mandatory và alternate exchange). Nó **không thay thế** việc theo dõi `channel.close(404)`.
- `ConfirmCallback` liên quan xác nhận từ broker, **không phải consumer ACK** hoặc transaction commit ở downstream.

### 10.3 RabbitAdmin có thể tự khai báo exchange

Nếu ứng dụng đăng ký topology bean như:

```java
@Bean
public TopicExchange orderEventsExchange() {
    return new TopicExchange("orders.events", true, false);
}
```

và `RabbitAdmin` được cấu hình thích hợp, Spring có thể tự declare exchange khi kết nối. Nhưng sự hiện diện của bean trong source code **không tự chứng minh exchange đã được khai báo ở mọi môi trường**: còn phụ thuộc bean loading, RabbitAdmin lifecycle, quyền `configure`, thứ tự deploy và tình trạng broker.

Trong hệ thống nhiều service, quy định rõ **ai sở hữu việc khai báo topology** (IaC, bootstrap job hoặc Spring Admin), rồi triển khai exchange/queue/binding trước khi producer bắt đầu gửi. Không dựa vào việc một app khác “tình cờ đã tạo” exchange ở môi trường development.

### 10.4 Không dùng Spring để che lỗi cấu hình

Khi xuất hiện channel close `404`:

- Ghi log exchange, vhost, deployment config và message ID.
- Ngừng retry nóng, kiểm tra topology và quyền.
- Không tự khởi tạo hàng trăm `CachingConnectionFactory`/`RabbitTemplate`.
- Dùng retry template/advice có backoff nếu lỗi tạm thời và có điều kiện dừng.
- Giữ khả năng replay/outbox và kiểm tra duplication ở consumer.

## 11. Kiểm thử và giám sát trước khi triển khai

### 11.1 Checklist integration test

| Hạng mục | Kỳ vọng |
|---|---|
| Missing exchange | Channel nhận shutdown `404 NOT_FOUND`. |
| Connection | Vẫn mở nếu không có lỗi connection riêng. |
| Channel cũ | Không còn dùng để publish tiếp. |
| Channel mới | Có thể tạo sau khi khắc phục nguyên nhân. |
| Exchange type | Được khai báo đúng `direct`/`topic`/`fanout` theo contract. |
| Binding | Có queue đích phù hợp khi publish hợp lệ. |
| Unroutable | Với `mandatory=true` và không có AE, nhận `basic.return` nhưng channel vẫn mở. |
| Publisher confirm | Được theo dõi riêng với return và shutdown. |
| Retry | Có event ID ổn định, backoff, không loop vô hạn trên channel hỏng. |
| Spring AMQP | Xác minh RabbitAdmin/topology lifecycle, publisher callbacks, state của connection factory. |
| Observability | Log/meter phân biệt `404 channel close` và `NO_ROUTE basic.return`. |
| Security | Đúng vhost, tài khoản least privilege, không ghi secrets vào log. |

### 11.2 Các chỉ số quan sát nên có

- `rabbitmq_publisher_channel_shutdown_total`, phân nhóm theo mã lỗi `404`/`406`/`403` và service.
- Số lần publisher return `NO_ROUTE` và số outstanding confirms.
- Confirm ACK/NACK/timeout rate và độ trễ.
- Exchange existence/deployment checks, publish failures theo release.
- Queue Ready/Unacked, consumer count, DLQ depth và độ trễ message.
- Tăng đột biến channel creations/closes (dấu hiệu retry-loop).
- Broker memory/disk alarms và connection/blocking signals khi tải cao.

Không đưa routing key có giá trị PII, password hay raw payload nhạy cảm vào nhãn metric cardinality cao. Dùng labels có giới hạn và event ID trong trace theo quy tắc retention phù hợp.

### 11.3 Nếu có nhiều publisher cùng báo `404`

1. Xác định exchange/vhost và thời điểm phát sinh đầu tiên.
2. Đối chiếu deployment hoặc migration có thay đổi tên exchange không.
3. Xác nhận exchange thực tồn tại đúng loại, binding và quyền.
4. Giới hạn retry/channel churn để tránh làm broker quá tải.
5. Khôi phục topology theo owner và test một publish có confirm/return.
6. Đối soát outbox và những event chưa confirm; xử lý replay có idempotency.
7. Theo dõi các queue subscriber thực sự nhận event sau khi sửa.

## 12. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách đúng |
|---|---|---|
| “`basicPublish` không ném lỗi tức là thành công.” | Publish bất đồng bộ; broker có thể đóng channel sau đó. | Theo dõi shutdown và confirm. |
| “Bật `mandatory` là broker tự tạo exchange thiếu.” | Mandatory chỉ hỗ trợ unroutable routing, không declare exchange. | Đảm bảo exchange tồn tại trước publish. |
| “Exchange thiếu và không có binding là một lỗi.” | Một cái `channel.close(404)`, cái kia có thể `basic.return(NO_ROUTE)`. | Phân biệt theo AMQP frame và channel state. |
| “Mọi lỗi publish đều xử lý bằng reconnect cả connection.” | Channel-level exception có thể không liên quan connection. | Thay channel, sửa topology. |
| “Retry trên channel cũ là đủ.” | Channel đã đóng vĩnh viễn theo lifecycle. | Tạo channel mới. |
| “Automatic recovery tự sửa missing exchange.” | Recovery connection không cấp topology mới ngoài hợp đồng. | Bootstrap/declare đúng tài nguyên. |
| “Khai báo lại exchange bất kỳ type nào cũng ổn.” | Type không tương thích có thể gây `406` và đóng channel. | Giữ type/arguments đúng contract. |
| “HTTP 404 từ Management API là AMQP `404`.” | Khác giao thức và operation. | Đọc shutdown reason tại Java publisher. |
| “Tạo exchange sau lỗi sẽ phát lại message cũ.” | Không có backlog tại exchange không tồn tại. | Publish lại từ outbox/source sau khi sửa. |
| “Confirm ACK là consumer ACK.” | Một cái từ broker, một cái từ consumer, khác tầng. | Thiết kế cả confirms, consumer ack và idempotency. |
| “Confirm timeout chắc chắn message mất.” | Kết quả có thể chưa biết. | Retry có message ID ổn định và consumer dedupe. |

## 13. Bài tập thực hành và nghiệm thu

### Bài tập A — Ghi lại hai loại phản hồi

Trên broker lab, chạy `MissingExchangeLab missing` và `MissingExchangeLab unroutable`, điền:

| Quan sát | Missing exchange | Existing-but-unroutable |
|---|---|---|
| Exchange tồn tại trước publish? | Không | Có |
| `Channel.Close 404`? | Có | Không do routing key không khớp |
| `basic.return NO_ROUTE`? | Không phải tín hiệu chính | Có khi mandatory và không AE |
| Channel còn mở? | Không | Có |
| Connection còn mở? | Có thể có | Có thể có |
| Có message trong queue đúng key? | Không qua exchange thiếu | Không qua key sai |
| Hướng sửa | Declare/đổi đúng exchange + channel mới | Sửa binding/key hoặc AE |

### Bài tập B — Hai channel trên một connection

Viết chương trình tạo hai channel trên cùng connection:

```java
try (Connection connection = factory.newConnection()) {
    Channel first = connection.createChannel();
    Channel second = connection.createChannel();

    // first publish vào missing exchange → first nhận 404 và đóng.
    // second dùng exchange hợp lệ → vẫn có thể publish.
}
```

Giải thích vì sao lỗi ở `first` không nhất thiết ảnh hưởng `second`. Kèm log connection và channel shutdown listeners để kiểm chứng thực tế.

### Bài tập C — Sai vhost

Trong hai vhost lab `/lab-a` và `/lab-b` (nếu được cấp quyền), khai báo exchange chỉ ở `/lab-a`, rồi cấu hình publisher dùng `/lab-b` và publish cùng tên exchange.

**Dự đoán:** exchange tồn tại trên UI tại `/lab-a` nhưng publisher vào `/lab-b` vẫn nhận `404 NOT_FOUND`; tên exchange có phạm vi **vhost**, không tự chia sẻ giữa các vhost.

Không tạo/xóa vhost production để làm bài này.

### Mẫu biên bản

```text
Ngày thực hiện:
Broker / vhost:
Exchange không tồn tại:
Exchange hợp lệ:
Routing key:
Channel trước publish:
Shutdown signal:
  isHardError:
  isInitiatedByApplication:
  replyCode:
  replyText:
Connection còn mở sau 404?:
Lời gọi tiếp trên channel cũ:
Channel mới có publish được không?:
Publisher confirm:
Basic.return code/text:
Ready / Unacked / Total ở queue lab:
Bằng chứng Management UI / CLI / log:
Kết luận PASS / FAIL:
```

## 14. Tự kiểm tra kiến thức

1. Publish vào exchange không tồn tại là lỗi cấp channel hay connection?
2. Reply code thường thấy của broker là gì?
3. Vì sao connection có thể vẫn mở khi channel đã đóng?
4. Tại sao `basicPublish` đôi khi trả về trước khi có shutdown?
5. Có thể gọi lại `basicPublish` trên channel đã nhận `404` không?
6. Exchange được khai báo **sau** lần publish lỗi có tự nhận message cũ không?
7. `mandatory=true` giúp phát hiện missing exchange hay unroutable message?
8. `basic.return(NO_ROUTE)` và `channel.close(NOT_FOUND)` khác nhau ở đâu?
9. Confirm ACK trong trường hợp unroutable chứng minh điều gì và không chứng minh điều gì?
10. Tại sao không nên coi automatic connection recovery là thuốc chữa mọi lỗi channel?
11. `exchangeDeclarePassive` với exchange thiếu có thể gây hậu quả nào?
12. Vì sao phải kiểm tra **vhost** ngoài tên exchange?
13. Khai báo exchange cùng tên nhưng type khác có thể gây mã lỗi nào?
14. Trạng thái publish chưa có confirm khi channel chết nên được xử lý thế nào?
15. Spring AMQP thành phần nào có thể tự declare exchange từ bean topology?
16. Khi consumer nhận lại event đã xử lý sau retry, dùng gì để tránh tác dụng phụ trùng?
17. Vì sao RabbitMQ quorum queue hay clustering không làm lỗi missing exchange biến thành lỗi thiếu binding?
18. Những trường nào nên ghi log để điều tra lỗi `404` mà không lộ thông tin nhạy cảm?

**Đáp án gợi ý:** (1) Channel. (2) `404 NOT_FOUND`. (3) AMQP có nhiều channel trên một connection và lỗi channel có phạm vi riêng. (4) Publish gửi bất đồng bộ; broker phản hồi lỗi sau. (5) Không. (6) Không. (7) Unroutable trên exchange hợp lệ. (8) Return để báo không route; channel close là protocol exception. (9) Broker xử lý publish, không bảo đảm queue/consumer nhận thành công. (10) Recovery connection không sửa topology sai. (11) `404` và đóng channel kiểm tra. (12) Exchange phân vùng theo vhost. (13) `406 PRECONDITION_FAILED`. (14) Duy trì message ID, theo dõi confirm và retry có idempotency. (15) RabbitAdmin. (16) Event ID và transaction/idempotent inbox. (17) Exchange tồn tại là điều kiện định tuyến trước queue. (18) Exchange, vhost, routing key hợp lệ đã sanitize, replyCode, application version, timestamp, message ID.

## 15. Tài liệu tham khảo

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — publish, channel-level protocol exceptions, shutdown listener và automatic recovery.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges) — vòng đời exchange, exchange type, binding và alternate exchange.
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — publisher, exchange, routing và queue.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — publisher confirms, outstanding messages và consumer ACK.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — channel/connection errors, retry và bảo đảm giao nhận.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue metrics, connection/channel và vận hành.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control) — vhost, user permissions và bảo mật.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — RabbitTemplate, RabbitAdmin, confirms/returns và connection factory.

> **Ghi nhớ:** **publish vào exchange không tồn tại → RabbitMQ gửi `channel.close(404 NOT_FOUND)` và channel cũ không thể dùng lại**. Đừng nhầm với exchange tồn tại nhưng **unroutable**, nơi `basic.return(NO_ROUTE)` có thể báo không có queue đích trong khi channel vẫn mở. Sửa topology/vhost và **tạo channel mới**, sau đó publish có confirms/returns và kiểm soát retry/idempotency.



