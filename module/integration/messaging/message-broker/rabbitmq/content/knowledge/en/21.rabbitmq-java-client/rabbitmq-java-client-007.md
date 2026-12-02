# Quản lý executor và tránh chia sẻ channel không an toàn

## 1. Mục tiêu và tình huống thực tế

Trong hệ thống nhắn tin bất đồng bộ dùng RabbitMQ, ứng dụng Java thường có nhiều luồng gửi sự kiện, nhiều consumer xử lý công việc và một hoặc nhiều `ExecutorService` quản lý các tác vụ chạy song song. Nếu hiểu sai phạm vi sử dụng `Channel`, ứng dụng có thể gửi thông điệp lỗi, mất kết nối hoặc gặp các lỗi khó tái hiện khi tăng tải.

Bài này thuộc chương **RabbitMQ Java Client** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Kiến thức ở đây hỗ trợ các bài thực hành exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, bảo mật, giới hạn tải và vận hành cụm. Các ví dụ tập trung vào **Java Client thuần** (`com.rabbitmq:amqp-client`, giao thức AMQP 0-9-1); Spring AMQP có thêm cơ chế quản lý và cache channel riêng.

Sau bài này, bạn có thể:

1. Phân biệt **thread I/O của client**, **executor chạy consumer callback** và **executor thực hiện nghiệp vụ**.
2. Giải thích vì sao không nên để nhiều thread cùng publish trên một `Channel`.
3. Thiết kế một `Connection` dùng lâu dài kết hợp các `Channel` độc lập cho publisher và consumer.
4. Cấu hình executor có kiểm soát tài nguyên, shutdown đúng thứ tự và điều chỉnh `prefetch` để hạn chế công việc tồn đọng.
5. Nhận diện rủi ro khi chuyển việc xử lý consumer sang worker thread rồi gửi `basicAck`/`basicNack`.

## 2. Phân biệt connection, channel và executor

`ConnectionFactory` chứa thông tin kết nối; `Connection` là một kết nối AMQP/TCP đến broker; `Channel` là một kênh logic để khai báo tài nguyên, publish, consume hoặc acknowledgement. Một `Connection` có thể mở nhiều `Channel`.

Trong một tiến trình Java, có thể đồng thời tồn tại các nhóm thread sau:

| Nhóm thực thi | Nhiệm vụ | Ai quản lý? |
| --- | --- | --- |
| Thread I/O của RabbitMQ Java Client | Đọc/ghi dữ liệu AMQP qua socket, điều phối các sự kiện kết nối. | Java Client quản lý; không nên chạy nghiệp vụ chặn lâu ở tầng này. |
| Executor dispatch consumer callback | Chạy các callback được đăng ký qua `basicConsume`, chẳng hạn `DeliverCallback`. | Java Client tạo mặc định, hoặc ứng dụng truyền một executor phù hợp. |
| Executor xử lý nghiệp vụ | Xử lý đơn hàng, gọi API, ghi database, tính toán hoặc publish công việc từ các worker. | Ứng dụng tự tạo, giới hạn và đóng. |

```mermaid
flowchart TB
    A[Ứng dụng Java] --> E[Executor của ứng dụng]
    E --> W1[Worker 1]
    E --> W2[Worker 2]
    W1 --> C1[Channel 1]
    W2 --> C2[Channel 2]
    C1 --> CONN[Connection dùng chung]
    C2 --> CONN
    CONN <--> BROKER[(RabbitMQ broker)]
    BROKER --> IO[Thread I/O của Java Client]
    IO --> CB[Executor dispatch callback]
    CB --> K[Consumer callback]
```

Sơ đồ mô tả **vai trò** của các thread, không phải đường đi nguyên trạng của từng frame mạng. Java Client tự điều phối nhận dữ liệu và dispatch callback. **Dùng chung `Connection` là mô hình phổ biến; dùng chung `Channel` để publish đồng thời từ nhiều thread là một rủi ro cần tránh.**

## 3. Vì sao chia sẻ channel giữa các publisher thread nguy hiểm?

Một channel có trạng thái giao thức riêng: sequence number của publisher confirm, consumer tag, delivery tag, các giao dịch và luồng frame publish. Một lần `basicPublish` có thể gồm nhiều frame AMQP (method, header, body). Nếu hai thread gọi `basicPublish` trên cùng một channel mà không có cơ chế đồng bộ phù hợp, các thao tác có thể xen kẽ và gây lỗi frame/protocol hoặc kết quả khó dự đoán.

### Mẫu code cần tránh

```java
// Ví dụ minh họa lỗi thiết kế: hai thread cùng dùng một channel để publish.
Channel sharedChannel = connection.createChannel();

ExecutorService workers = Executors.newFixedThreadPool(2);
workers.submit(() -> {
    // Thread A sử dụng sharedChannel.
    publishOrder(sharedChannel, "order-A");
});
workers.submit(() -> {
    // Thread B cũng sử dụng sharedChannel ở cùng thời điểm.
    publishOrder(sharedChannel, "order-B");
});
```

Hàm `publishOrder(...)` ở đây chỉ tượng trưng cho thao tác publish. Đoạn code có ý nghĩa **chỉ ra anti-pattern**, không phải chương trình hoàn chỉnh để chạy. Sự cố có thể không xuất hiện khi lưu lượng thấp nhưng xảy ra khi hai worker publish gần như đồng thời.

Tác động có thể gặp:

- Lỗi giao thức dẫn tới RabbitMQ đóng connection hoặc channel; những publisher khác dùng connection đó cũng bị ảnh hưởng.
- Kết quả publisher confirm khó ghép với nghiệp vụ nếu chương trình quản lý sequence number thiếu đồng bộ.
- Lỗi phát sinh không ổn định theo thời gian chạy và tải, khiến việc kiểm tra bằng thử nghiệm tuần tự không phát hiện ra.

**Nguyên tắc thực hành:** một luồng publisher sở hữu riêng một `Channel` trong khoảng thời gian làm việc của nó; các luồng có thể dùng chung một `Connection` nếu quy mô và yêu cầu cách ly phù hợp. Không tạo `Connection` mới cho từng message.

> `Channel` không được xem là một đối tượng thread-safe tổng quát. Dù có thể đồng bộ hóa riêng thao tác publish bằng `synchronized` hoặc cơ chế khóa tương đương, cách này làm giảm song song hóa và dễ bỏ sót những thao tác khác phụ thuộc cùng trạng thái channel. Với nhiều publisher thread, phương án đơn giản hơn là cấp channel độc lập cho mỗi worker.

## 4. Publisher an toàn: mỗi worker có channel riêng

Ví dụ dùng Java 17+, thư viện `com.rabbitmq:amqp-client` phiên bản 5.x tương thích, một broker đã chạy và một tài khoản có quyền khai báo/gửi tới vhost. Dependency Maven:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.22.0</version>
</dependency>
```

Phiên bản `5.22.0` chỉ dùng để minh họa, không biểu thị phiên bản mới nhất. Chọn version theo chính sách dependency của dự án.

Lưu file `src/main/java/example/ChannelPerWorkerDemo.java`:

```java
package example;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class ChannelPerWorkerDemo {
    private static final String QUEUE = "demo.java.executor.jobs";
    private static final int WORKERS = 4;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(envOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(envOrDefault("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(envOrDefault("RABBITMQ_VHOST", "/"));
        factory.setUsername(requiredEnv("RABBITMQ_USERNAME"));
        factory.setPassword(requiredEnv("RABBITMQ_PASSWORD"));
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(true);

        ExecutorService publisherPool = Executors.newFixedThreadPool(WORKERS);

        try (Connection connection = factory.newConnection("publisher-workers-demo")) {
            // Khai báo queue một lần bằng channel dùng cho khởi tạo.
            try (Channel setupChannel = connection.createChannel()) {
                setupChannel.queueDeclare(QUEUE, true, false, false, null);
            }

            List<Future<?>> futures = new ArrayList<>();

            for (int workerId = 0; workerId < WORKERS; workerId++) {
                final int id = workerId;
                futures.add(publisherPool.submit(() -> {
                    // Mỗi task giữ channel riêng trong toàn bộ vòng publish.
                    try (Channel channel = connection.createChannel()) {
                        channel.confirmSelect();

                        for (int index = 0; index < 10; index++) {
                            String message = "worker=" + id + ", message=" + index;
                            channel.basicPublish(
                                    "", QUEUE,
                                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                                    message.getBytes(StandardCharsets.UTF_8)
                            );
                        }

                        // Chờ broker xác nhận batch do channel này publish.
                        channel.waitForConfirmsOrDie(10_000);
                        System.out.println("Worker " + id + ": 10 publishes confirmed");
                    } catch (Exception e) {
                        throw new IllegalStateException("Publisher worker " + id + " failed", e);
                    }
                }));
            }

            // Chỉ kết thúc connection sau khi tất cả worker hoàn tất.
            for (Future<?> future : futures) {
                future.get(); // Phản ánh exception trong worker về main.
            }
        } finally {
            publisherPool.shutdown();
            if (!publisherPool.awaitTermination(15, TimeUnit.SECONDS)) {
                publisherPool.shutdownNow();
            }
        }
    }

    private static String envOrDefault(String key, String fallback) {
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

Đặt các biến môi trường `RABBITMQ_HOST`, `RABBITMQ_PORT`, `RABBITMQ_VHOST`, `RABBITMQ_USERNAME`, `RABBITMQ_PASSWORD` trong cấu hình chạy IDE hoặc môi trường thực thi. Mật khẩu phải đến từ secret/biến môi trường, không commit vào repository. Với broker cục bộ, các giá trị thông thường là `localhost`, `5672`, `/`; tài khoản phải có quyền phù hợp.

### Tại sao ví dụ trên an toàn hơn?

- `publisherPool` có đúng **4 worker thread**; mỗi task tự gọi `connection.createChannel()`. Không có `Channel` nào được chia sẻ qua các task.
- Tất cả publisher có thể dùng chung `Connection`, giảm overhead so với tạo kết nối TCP/AMQP mới cho mỗi message.
- Queue được khai báo trước khi publish. Dùng default exchange (`""`) và routing key bằng tên queue, nên thông điệp được định tuyến vào queue đã khai báo.
- `confirmSelect()` cùng `waitForConfirmsOrDie(...)` xác nhận batch publish trên **chính channel của worker**. Cơ chế confirm giúp phát hiện những lần publish không được broker xác nhận; confirm không thay thế việc xử lý lỗi và chống trùng nghiệp vụ.
- `Future.get()` đợi task kết thúc và làm lộ lỗi trong worker. `shutdown()`/`awaitTermination()` giải phóng thread pool.

**Giới hạn của ví dụ:** Mỗi task chỉ publish 10 message rồi đóng channel. Với publisher chạy liên tục, nên cấp một channel sống lâu hơn cho từng worker hoặc sử dụng pool/channel manager có cơ chế mượn-trả và đảm bảo **một channel không được dùng đồng thời**. Ví dụ tập trung minh họa tính sở hữu channel, chưa cài đặt đầy đủ shutdown khi bị interrupt, retry lỗi publish hoặc chính sách gửi lại thông điệp chưa được xác nhận. Nếu một `Future` lỗi khiến luồng main thoát sớm, ứng dụng production cần hủy/đợi các worker còn lại trước khi đóng connection.

## 5. Executor cho consumer callback khác executor nghiệp vụ

RabbitMQ Java Client dispatch các consumer callback qua một executor tách khỏi luồng đọc socket. Điều này cho phép callback thực hiện các lệnh AMQP thích hợp, nhưng callback **chạy quá lâu** vẫn khiến việc xử lý các delivery tiếp theo trên channel bị chậm. Tùy trường hợp, có thể tăng số consumer/channel hoặc chuyển nghiệp vụ nặng sang worker pool riêng.

### Cấu hình callback executor dùng chung

```java
ExecutorService callbackExecutor = Executors.newFixedThreadPool(8);

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.internal");
factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
factory.setSharedExecutor(callbackExecutor);

try (Connection connection = factory.newConnection("consumer-service")) {
    // Đăng ký consumer trên các channel và giữ service hoạt động.
    // Phần thiết lập consumer được mô tả bên dưới.
} finally {
    // Executor do ứng dụng cấp phải được ứng dụng đóng sau khi connection dừng.
    callbackExecutor.shutdown();
}
```

`setSharedExecutor(...)` yêu cầu client dùng executor được cung cấp cho việc dispatch callback. Khi nhiều connection chia sẻ executor này, **không đóng pool khi connection khác vẫn cần callback**. Trong thực tế còn phải đợi task kết thúc và xử lý interrupt theo chính sách shutdown của service. Đây là executor dành cho callback, **không phải** cách khiến một `Channel` trở nên an toàn nếu được nhiều publisher thread sử dụng đồng thời.

Một callback pool quá nhỏ có thể làm các consumer chờ nhau; một pool quá lớn có thể tăng số thread, bộ nhớ và khả năng gây áp lực lên dịch vụ phía sau. Không mặc định dùng cùng một pool vừa dispatch callback vừa chạy nghiệp vụ chặn lâu (database, HTTP, xử lý CPU nặng): các task dài có thể chiếm hết thread và làm delivery/ack chậm lại.

## 6. Consumer: một channel cho mỗi consumer worker

Với nhiều consumer cần xử lý song song, mô hình dễ kiểm soát là mở **mỗi consumer một channel riêng**, dùng chung connection khi phù hợp. Ví dụ sau minh họa phần đăng ký consumer sau khi đã có một `Connection` đang hoạt động:

```java
List<Channel> consumerChannels = new ArrayList<>();

for (int workerId = 0; workerId < 4; workerId++) {
    Channel channel = connection.createChannel();
    consumerChannels.add(channel);

    // Giới hạn số message chưa ack được giao cho consumer.
    channel.basicQos(10);

    channel.basicConsume("demo.java.executor.jobs", false,
        (consumerTag, delivery) -> {
            long deliveryTag = delivery.getEnvelope().getDeliveryTag();
            try {
                processBusinessMessage(delivery.getBody());
                channel.basicAck(deliveryTag, false);
            } catch (Exception businessError) {
                // Ví dụ: chuyển đến DLX nếu queue đã được cấu hình DLX.
                // Không requeue vô hạn message luôn luôn gây lỗi.
                channel.basicNack(deliveryTag, false, false);
            }
        },
        consumerTag -> System.out.println("Consumer cancelled: " + consumerTag)
    );
}

// Khi service dừng: ngừng nhận, đợi callback đang xử lý rồi đóng channel.
// processBusinessMessage(...) là hàm nghiệp vụ do ứng dụng triển khai.
```

Các callback trên **cùng một channel** thường được client dispatch tuần tự; các callback trên **những channel khác nhau** có thể chạy song song tùy executor. `basicQos(10)` giới hạn số delivery chưa ack theo phạm vi áp dụng prefetch của RabbitMQ, tránh ứng dụng nhận quá nhiều message chưa xử lý. Đặt nhiều consumer với prefetch phù hợp thường hiệu quả hơn chia sẻ channel cho nhiều thread.

**Quan trọng về vòng đời:** Các `Channel` ở ví dụ này cần được giữ sống trong suốt thời gian consumer hoạt động. Tránh đóng channel ngay sau `basicConsume()` như cách viết `try-with-resources` cho một tác vụ publisher ngắn. Trong shutdown, ngừng nhận thêm công việc, chờ xử lý đang chạy, sau đó đóng channel/connection; nếu đóng sớm, message chưa ack sẽ trở lại trạng thái cần giao lại khi broker phát hiện channel bị đóng.

## 7. Chuyển consumer xử lý sang worker pool: các bẫy phổ biến

Giả sử callback nhận delivery rồi đẩy ngay công việc sang `ExecutorService`:

```java
// Minh họa ý tưởng offload: còn thiếu quản lý lỗi và lifecycle.
deliverCallback = (consumerTag, delivery) -> {
    businessPool.submit(() -> processBusinessMessage(delivery.getBody()));
    channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
};
```

Mẫu này **sai về nghiệp vụ**: broker được báo thành công **ngay khi job vừa được đưa vào executor**, dù công việc có thể đang chờ trong queue của pool, bị reject hoặc chạy thất bại. Khi quy trình cần xử lý đáng tin cậy, chỉ ack **sau khi xử lý thành công**.

Khi thiết kế offload, cần giải quyết đồng thời:

1. **Ack sau xử lý:** `basicAck(deliveryTag, false)` chỉ khi kết quả xử lý đã hoàn tất. Nếu lỗi, quyết định `basicNack`/`basicReject` với `requeue` theo chính sách retry, dead-letter và idempotency của hệ thống.
2. **Không dùng `multiple=true` tùy tiện:** Những job xử lý song song có thể kết thúc khác thứ tự nhận. `basicAck(tag, true)` có thể xác nhận cả những delivery có tag nhỏ hơn **chưa xử lý xong**, hoặc gây xác nhận trùng khi worker khác ack riêng.
3. **Quản lý truy cập channel:** Ack từ luồng khác với callback có những khác biệt so với publish đồng thời; tuy nhiên vẫn phải kiểm soát vòng đời, các phương thức đồng thời, delivery tag và trường hợp channel được khôi phục sau mất kết nối. Khi cần bảo đảm một chủ sở hữu rõ ràng, trả kết quả worker về một luồng chuyên thực hiện ack cho channel đó.
4. **Giới hạn backlog:** Pool hữu hạn thread nhưng queue công việc không giới hạn vẫn có thể làm đầy bộ nhớ. Kết hợp `basicQos(prefetch)` với bounded queue và chính sách `RejectedExecutionException` có xử lý, thay vì bỏ qua lỗi submit.
5. **Shutdown và khôi phục:** Khi stop/reconnect, tránh ack trên channel đã đóng; message chưa ack có thể bị giao lại. Handler phải an toàn khi xử lý trùng (idempotent), kể cả khi consumer đã hoàn thành công việc nhưng mất kết nối trước lúc ack đến broker.

Nếu lượng công việc cho phép, xử lý và ack ngay trong callback của từng channel riêng có ít trạng thái đồng thời hơn. Khi xử lý lâu hoặc cần tăng throughput, chỉ offload sau khi thiết kế rõ cơ chế ack, giới hạn hàng đợi và shutdown.

## 8. Chọn kích thước pool, prefetch và cách giới hạn tải

| Thành phần | Gợi ý xuất phát | Theo dõi và điều chỉnh |
| --- | --- | --- |
| Publisher worker pool | Số worker cố định, mỗi worker/channel sở hữu độc lập. | Tốc độ publish, thời gian confirm, độ dài hàng đợi tác vụ, số channel. |
| Consumer callback executor | Đủ thread cho số consumer hoạt động, hạn chế callback chặn lâu. | Latency callback, thread bận, thời gian chờ dispatch. |
| Business worker pool | Kích thước dựa vào CPU/I/O và năng lực hệ thống phía sau. | CPU, độ trễ database/API, queue depth, task reject. |
| `basicQos(prefetch)` | Bắt đầu nhỏ (ví dụ 5–20 message/consumer), rồi thử tải. | Unacked, throughput, thời gian xử lý, phân phối giữa consumer. |
| Số connection/channel | Dùng lại connection; phân bổ channel theo worker/consumer. | Channel/connection count, memory, network, chi phí reconnect. |

Các con số là **điểm bắt đầu cho đo đạc**, không phải thiết lập tối ưu cho mọi hệ thống. Ví dụ 4 consumer với prefetch 10 có thể nhận tối đa khoảng 40 delivery chưa ack theo cấu hình prefetch riêng cho mỗi consumer của RabbitMQ. Tăng prefetch không tạo thêm CPU; nếu consumer xử lý chậm và không đủ thread, số message chưa ack chỉ tăng mà throughput có thể không cải thiện.

### Pool nghiệp vụ có queue hữu hạn

```java
ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Để dùng đoạn trên, import `java.util.concurrent.ThreadPoolExecutor`, `ArrayBlockingQueue` và `TimeUnit`. `AbortPolicy` ném `RejectedExecutionException` khi pool đã đầy hoặc đang shutdown; tầng nhận delivery phải bắt trường hợp này, không ack như đã xử lý thành công. Nếu chọn `CallerRunsPolicy`, callback thread sẽ trực tiếp chạy công việc khi pool đầy; cách đó tạo backpressure nhưng cũng có thể làm callback bị chặn lâu. Việc dùng loại queue/rejection nào phải dựa trên yêu cầu độ trễ và khả năng khôi phục của dịch vụ.

## 9. Xử lý sự cố và kiểm tra vận hành

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Kết nối/channel bị đóng khi nhiều publisher cùng chạy | Nhiều thread publish trên một channel, lỗi giao thức hoặc ngoại lệ không được ghi nhận. | Cấp channel riêng theo worker, kiểm tra stack trace và log RabbitMQ. |
| Message đã ack nhưng công việc thất bại | Ack ngay sau khi `submit()` vào pool. | Ack sau khi nghiệp vụ thành công, có đường xử lý thất bại và chống trùng. |
| Unacked tăng cao, tốc độ xử lý thấp | Prefetch quá cao, callback chặn lâu, pool thiếu worker hoặc backend chậm. | Giảm prefetch, giới hạn backlog, quan sát các bottleneck và đo tải. |
| Nhiều thread nhưng không tăng throughput | Thread context switching, contention, channel sharing, dịch vụ phía sau đã bão hòa. | Đo từng tầng, tăng số channel/consumer hợp lý, không chỉ tăng thread. |
| Deadlock hoặc shutdown treo | Callback/worker chờ nhau, đóng executor trước khi dừng consumer, task chặn vô hạn. | Định nghĩa rõ thứ tự shutdown, timeout chờ và xử lý interrupt. |
| Message bị xử lý lại sau reconnect | Broker giao lại message chưa ack; ack cũ chưa được xác nhận. | Idempotency theo message/business key; đừng giả định exactly-once chỉ vì bật automatic recovery. |

Nên log các thông tin hữu ích: tên connection, channel/consumer ID, routing key, message ID, thời gian xử lý, số việc đang chờ, lỗi publish/ack. Tránh log credential hoặc payload nhạy cảm. Trên broker, theo dõi số connection/channel, số message `ready` và `unacked`, consumer utilisation/capacity, alarm tài nguyên và tốc độ publish/deliver/ack.

## 10. Bài tập thực hành và tự đánh giá

**Bài tập 1 — Kiểm chứng channel ownership:** Chạy `ChannelPerWorkerDemo` với 4 worker, mỗi worker gửi 10 message. Xác nhận queue nhận đủ số message khi broker hoạt động ổn định, inspect publisher confirms và tăng số worker theo các bước nhỏ. Không thực hiện gửi lặp vô hạn vào broker chia sẻ.

**Bài tập 2 — Xử lý song song:** Tạo 4 consumer với các channel khác nhau, `basicQos(5)` và manual ack. Cho mỗi message mất một khoảng thời gian xử lý giả lập; đo throughput, `unacked` và ảnh hưởng của prefetch khi thay 5 thành 10.

**Bài tập 3 — Mô phỏng lỗi:** Cho một message xử lý thất bại; chứng minh rằng ack ngay sau `submit()` là sai. Thay bằng ack sau khi xử lý thành công, xử lý `nack` theo chính sách retry hoặc dead-letter; đảm bảo không sinh requeue loop vô hạn.

**Câu hỏi tự kiểm tra:**

1. Vì sao nhiều thread dùng chung `Connection` có thể chấp nhận được nhưng chia sẻ `Channel` để publish đồng thời lại nguy hiểm?
2. `factory.setSharedExecutor(...)` có biến `Channel` thành thread-safe không? Executor đó phục vụ nhóm việc nào?
3. Với 8 consumer, mỗi consumer prefetch 10, điều gì có thể xảy ra nếu database xử lý rất chậm?
4. Tại sao `basicAck(deliveryTag, true)` có rủi ro khi nhiều worker xử lý delivery ngoài thứ tự?
5. Sau khi app gọi `basicAck` nhưng connection mất ngay lập tức, vì sao vẫn cần xử lý message idempotent?

**Tiêu chí hoàn thành:** giải thích được ba loại executor, thiết kế publisher mỗi worker một channel, dùng `Future` quan sát lỗi, tách executor callback/nghiệp vụ khi cần, xử lý manual ack đúng thời điểm và có kế hoạch giới hạn tải/shutdown. Những nguyên tắc này là nền tảng để triển khai publisher confirm, consumer acknowledgement, retry và quorum queue an toàn hơn với RabbitMQ Java Client.
