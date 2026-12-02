# Kiểm thử consumer ack, nack, requeue và redelivery trong RabbitMQ

## 1. Vì sao phải kiểm thử acknowledgement như một hợp đồng về dữ liệu?

Trong chương **Kiểm thử** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, chúng ta không chỉ kiểm tra publisher gửi được message qua exchange, queue, binding và routing. Phần quan trọng hơn là kiểm chứng **consumer xử lý thành công hay thất bại thì broker giữ, xóa hoặc chuyển message đúng kỳ vọng**.

Một message có thể đã tới consumer nhưng database chưa commit; một consumer có thể đã commit DB rồi mất kết nối trước khi gửi ack; hoặc một handler có thể `nack(requeue=true)` liên tục tạo vòng lặp nóng. Các vấn đề này thường không thể phát hiện chỉ bằng unit test gọi method Java một lần.

Sau bài học, bạn có thể:

1. Phân biệt hành vi của `basicAck`, `basicNack`, `basicReject`, `requeue` và `redelivered` theo AMQP 0-9-1.
2. Thiết kế **test matrix** kiểm tra thành công, lỗi tạm thời, lỗi vĩnh viễn, channel đóng, connection mất và consumer giao lại.
3. Dùng **JUnit 5 + Testcontainers + RabbitMQ Java Client** để chạy integration test thật, xác minh broker đã nhận ack/nack thay vì chỉ xác nhận mock được gọi.
4. Dùng Spring Boot/`@RabbitListener` với `AcknowledgeMode.AUTO` hoặc `MANUAL` và kiểm tra chính sách requeue/DLQ tương ứng.
5. Viết test **ít flaky** bằng queue riêng cho từng test, thời hạn chờ hữu hạn, điều kiện kết thúc rõ và không tranh giành delivery với listener ngoài ý muốn.
6. Phân biệt **redelivery flag** với số lần nghiệp vụ được xử lý; dùng `eventId` và idempotency để kiểm chứng bảo toàn dữ liệu.
7. Kiểm chứng tác động của `prefetch`, nhiều consumer, `multiple=true`, quorum delivery limit và retry/DLX theo phiên bản broker.
8. Xây tiêu chí chấp nhận và chỉ số giám sát cho hệ thống sử dụng Java hoặc Spring AMQP trong production.

> **Phạm vi:** Bài này kiểm thử **consumer acknowledgements AMQP 0-9-1** (RabbitMQ Java Client và Spring AMQP). Publisher confirms cũng có `basic.ack`/`basic.nack` nhưng là một cơ chế **khác** với consumer ack. RabbitMQ Streams có mô hình offset tracking riêng, không dùng `Channel.basicAck(deliveryTag, ...)` như AMQP 0-9-1.

## 2. Semantics cần nắm trước khi viết test

### 2.1. Delivery tag thuộc về channel, không phải message ID

RabbitMQ gắn một **delivery tag** (số dương tăng dần) cho mỗi lần giao message trên **một channel cụ thể**. Consumer dùng tag của lần giao hiện tại để xác nhận trên **chính channel đã nhận**. Khi message được giao lại qua một channel khác, tag có thể khác.

```text
Queue orders.work
      |
      v
Channel A: deliveryTag=7, eventId=E-100
      |
      +-- xử lý DB commit --> basicAck(7,false) trên Channel A

Hoặc nếu Channel A mất trước khi ack:
      |
      v
Channel B: deliveryTag=3, eventId=E-100, redelivered=true
      |
      +-- idempotent check --> basicAck(3,false) trên Channel B
```

**Không** lưu `deliveryTag` làm khóa dedupe trong database; dùng `eventId`/business operation ID ổn định. Ack sai channel, ack hai lần hoặc gửi tag không còn hợp lệ có thể làm broker trả `PRECONDITION_FAILED - unknown delivery tag` và **đóng channel**.

### 2.2. Các lệnh cần kiểm thử

| Lệnh | Tham số | Kết quả mong đợi tại broker | Điều kiện nghiệp vụ |
| --- | --- | --- | --- |
| `basicAck(tag, false)` | `multiple=false` | Xác nhận **một delivery**; broker bỏ trách nhiệm giao lại lần đó | Xử lý/commit thành công |
| `basicAck(tag, true)` | `multiple=true` | Xác nhận **mọi delivery chưa ack có tag ≤ tag trên cùng channel** | Chắc chắn tất cả delivery trước đó đã hoàn thành |
| `basicNack(tag, false, true)` | `multiple=false, requeue=true` | Trả message vào queue để có thể giao lại | Lỗi tạm thời hoặc chủ động trả việc |
| `basicNack(tag, false, false)` | `requeue=false` | Dead-letter nếu DLX phù hợp; nếu không có thể bị loại bỏ | Không xử lý tiếp ở queue chính |
| `basicReject(tag, true)` | `requeue=true` | Trả một delivery vào queue; ảnh hưởng delivery limit của quorum tùy phiên bản | Từ chối một delivery để có thể thử lại |
| `basicReject(tag, false)` | `requeue=false` | Dead-letter nếu được cấu hình, hoặc loại bỏ | Payload lỗi vĩnh viễn |
| Channel/connection đóng khi còn unacked | Không gửi ack | Broker requeue các delivery chưa xác nhận (khi nhận biết sự cố) | Xử lý lại ở consumer hợp lệ |
| `basicConsume(queue, true, ...)` | `autoAck=true` | Broker coi delivery đã được xác nhận khi giao; không đợi handler | Chỉ khi chấp nhận mất message nếu handler crash |

**Lưu ý tên tham số:** Với `basicAck`, boolean thứ hai là `multiple`, **không phải** `requeue`. Với `basicNack`, boolean thứ hai mới là `multiple` và boolean thứ ba là `requeue`. `basicReject` không có `multiple`.

### 2.3. Một số khẳng định không nên biến thành giả định test

- `basicAck` **không có publisher-confirm-like response** cho chính consumer ack. Test nên dùng lệnh RPC tiếp theo như `basicGet` trên cùng channel, hoặc kiểm tra queue state bằng quan sát có timeout; không chỉ assert “lời gọi không ném exception”.
- `requeue=true` không có nghĩa message phải được **giao lại ngay cho cùng consumer**. Nó có thể tới consumer khác và vị trí queue có thể thay đổi do cạnh tranh.
- `Envelope.isRedeliver()` thường là **false** khi lần đầu giao và **true** sau khi message đã được giao và requeue; đó **không phải một bộ đếm**, cũng không chứng minh nghiệp vụ đã chạy xong một lần.
- `x-death` là metadata của **dead-letter events**, không phải header mặc định tăng sau mọi `nack(requeue=true)`. Dùng nó để xác minh DLX, không dùng như bộ đếm retry toàn cục.
- Lỗi ở consumer không tự kích hoạt dead-letter nếu ứng dụng cứ requeue; cần chính sách lỗi cụ thể.
- Một test muốn chắc chắn một message bị loại khỏi queue không thể chỉ xem `Ready=0` khi message **vẫn Unacked** trong channel khác.

## 3. Vòng đời một delivery nhìn từ integration test

```mermaid
flowchart TD
    Q["Message ở queue: Ready"] --> D["Broker giao tới consumer"]
    D --> U["Unacknowledged"]
    U -->|"basicAck(tag,false)"| A["Hoàn tất delivery, không requeue"]
    U -->|"basicNack(tag,false,true)"| R["Requeue"]
    U -->|"basicReject(tag,true)"| R
    R --> Q
    U -->|"basicNack(tag,false,false)"| X["Dead-letter nếu DLX, ngược lại loại bỏ"]
    U -->|"basicReject(tag,false)"| X
    U -->|"Channel/connection đóng"| R
    X --> L["DLQ hoặc discarded"]
```

Một integration test tốt kiểm tra **trạng thái đầu vào → thao tác → kết quả quan sát được → cleanup**. Test không nên chỉ verify `channel.basicAck(...)` bằng Mockito rồi khẳng định rằng broker đã xóa message.

### 3.1. Các tình huống ưu tiên

| ID | Setup | Hành động | Assertion trọng tâm |
| --- | --- | --- | --- |
| ACK-01 | Queue mới, 1 message | `basicGet(autoAck=false)`, `basicAck(tag,false)` | Không còn message để nhận; không có redelivery |
| ACK-02 | Queue mới, 2 message | Ack tag đầu, chưa ack tag sau | Chỉ delivery đầu hoàn tất, delivery sau vẫn unacked |
| NACK-01 | 1 message, không có consumer khác | `basicNack(tag,false,true)` | Nhận lại cùng `eventId`, flag redelivered |
| NACK-02 | Source queue có DLX và DLQ | `basicNack(tag,false,false)` | Message xuất hiện ở DLQ, không quay lại source |
| REJECT-01 | Source queue có DLX/DLQ | `basicReject(tag,false)` | DLQ nhận message, có death metadata |
| REJECT-02 | 1 message | `basicReject(tag,true)` | Có thể redeliver, tùy queue policy/delivery limit |
| CLOSE-01 | Message đang unacked | Đóng **channel nhận** trước ack | Một channel khác nhận lại cùng eventId |
| CLOSE-02 | Message đang unacked | Đóng connection hoặc kill consumer | Broker có thể giao lại khi phát hiện mất kết nối |
| INVALID-01 | Message nhận trên channel A | Ack tag của A trên channel B | B không ack delivery của A; có thể báo unknown delivery tag/đóng B |
| INVALID-02 | Một delivery đã ack | Ack tag đó lần nữa | Protocol exception, channel bị đóng |
| BATCH-01 | Nhiều message cùng channel | Ack tag cuối với `multiple=true` | Toàn bộ delivery chưa ack với tag ≤ tag cuối được ack |
| BATCH-02 | Xử lý bất đồng bộ/out-of-order | Ack dồn khi tag thấp chưa xong | Test phơi bày **mất an toàn**, không đưa pattern này vào production |
| SPRING-01 | Listener `AUTO` | Method trả về sau DB commit | Container ack sau xử lý thành công |
| SPRING-02 | Listener lỗi, `defaultRequeueRejected=false` | Ném exception | Message được reject không requeue và đi DLQ nếu có |
| QUORUM-01 | Quorum queue có delivery limit | Repeated `basic.reject`/failures | Phân loại theo broker version, message có thể dead-letter khi đạt giới hạn |
| RECOVERY-01 | Crash sau DB commit trước ack | Restart consumer | Duplicate delivery nhưng DB chỉ áp dụng một lần |
| LOAD-01 | Prefetch + nhiều consumer | Nack/requeue khi tải cao | Không mất message, không giả định lại đúng consumer hay thứ tự ban đầu |

## 4. Chọn mức test: unit, broker integration và resilience

### 4.1. Unit test

Kiểm tra **quyết định nghiệp vụ** độc lập với RabbitMQ:

- Handler xác định payload hợp lệ, lỗi tạm thời, lỗi vĩnh viễn đúng không?
- Logic phân loại lỗi có chọn `ACK`/`REQUEUE`/`DEAD_LETTER` đúng không?
- Idempotency service xử lý trùng `eventId` có bỏ qua side effect không?
- Retry state machine có giới hạn số lần và thời gian đúng không?

Với Mockito, bạn có thể verify rằng code gọi `basicAck` với tag chính xác, nhưng đó **không phải bằng chứng broker thực hiện ack**. Nên tách hàm quyết định thành thành phần test unit để integration test còn tập trung vào AMQP.

### 4.2. Integration test với broker thật

Dùng RabbitMQ chạy qua **Testcontainers**:

- Tạo queue mới/isolated trên mỗi test.
- Publish message có ID riêng.
- Lấy delivery với `basicGet(queue,false)` hoặc đăng ký consumer thật.
- Gọi ack/nack/reject trên **channel gốc**.
- Đọc lại queue/DLQ hoặc chờ redelivery bằng điều kiện bounded.
- Đóng connection/queue sau test để tránh ô nhiễm lẫn nhau.

Ưu điểm: test thực sự đi qua giao thức AMQP, broker routing, nack/requeue và DLX.

### 4.3. Resilience / chaos test

Để kiểm chứng production-readiness, bổ sung test mất kết nối, kill consumer, broker restart, queue leader failover (quorum) và cạnh tranh nhiều consumer. Các test này nặng, nên chạy trong môi trường cô lập hoặc nhóm CI riêng; không nên làm mọi unit test phụ thuộc vào timing mạng bất định.

## 5. Thiết lập JUnit 5 + Testcontainers RabbitMQ

### 5.1. Dependencies

Ví dụ một dự án Maven dùng **JUnit Jupiter**, **Testcontainers** và **RabbitMQ Java Client**. Phiên bản cụ thể nên do dependency management/BOM của dự án quyết định:

```xml
<dependencies>
    <dependency>
        <groupId>com.rabbitmq</groupId>
        <artifactId>amqp-client</artifactId>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Với Testcontainers dòng 1.x, các artifact/package như dưới. -->
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Nếu dùng **Spring Boot**, `spring-boot-starter-test` thường cung cấp JUnit 5 và thư viện assertion; `spring-boot-starter-amqp` cung cấp Spring AMQP và Java Client. Có thể bổ sung `spring-rabbit-test` cho `@RabbitListenerTest`/hạ tầng giả lập listener.

**Version note:** Testcontainers **2.x** di chuyển một số container modules sang package mới, ví dụ `org.testcontainers.rabbitmq.RabbitMQContainer` thay cho `org.testcontainers.containers.RabbitMQContainer` của 1.x. Đoạn test dưới đây nhắm API dòng **Testcontainers 1.x**; nếu dự án đang ở 2.x, cập nhật import/dependency theo hướng dẫn phiên bản đang dùng. Không trộn mã 1.x và 2.x trong cùng module.

### 5.2. Docker image

Dùng một tag RabbitMQ **được pin** trong CI, ví dụ `rabbitmq:4.3-management` nếu tag đó có sẵn trong registry đã chọn. Tránh `latest` vì đổi phiên bản broker có thể đổi hành vi, đặc biệt **quorum delivery-limit 4.3**.

```text
Test JVM
  |
  +-- Testcontainers -> RabbitMQ Docker image (AMQP port mapping)
  |
  +-- JUnit test -> Java Client Connection -> channel -> test queue
```

Yêu cầu Docker daemon hoặc runtime tương thích; test không chạy được khi môi trường CI không cấp quyền chạy container. Pin image digest nếu tổ chức cần khả năng tái lập chặt hơn, và kiểm tra kết quả với đúng bản RabbitMQ đang dùng ở production.

## 6. Mã integration test: ack, nack, DLX và redelivery

Đây là ví dụ **một lớp JUnit 5 tương đối hoàn chỉnh** cho RabbitMQ Java Client. Mỗi test tạo queue riêng bằng tên do server sinh (`queueDeclare("",...)`), tách khỏi listener đang hoạt động. Các queue thử nghiệm là **exclusive, auto-delete, non-durable**, chỉ phù hợp phòng lab, **không thay thế topology bền vững/quorum của production**.

### 6.1. Lớp `ConsumerAcksIT`

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class ConsumerAcksIT {

    @Container
    static final RabbitMQContainer BROKER =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.3-management"));

    private Connection newConnection() throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(BROKER.getHost());
        factory.setPort(BROKER.getAmqpPort());
        factory.setUsername(BROKER.getAdminUsername());
        factory.setPassword(BROKER.getAdminPassword());
        factory.setAutomaticRecoveryEnabled(false); // kiểm soát test shutdown
        return factory.newConnection("consumer-acks-test");
    }

    private static String newQueue(Channel channel) throws Exception {
        return channel.queueDeclare(
            "", false, true, true, null).getQueue();
    }

    private static void publish(Channel channel, String queue, String body)
            throws Exception {
        channel.basicPublish(
            "", queue, null, body.getBytes(StandardCharsets.UTF_8));
    }

    /**
     * Thăm dò bounded bằng basicGet. Không có consumer cạnh tranh.
     * Không ack tự động: test quyết định terminal ack/nack.
     */
    private static GetResponse getEventually(
            Channel channel, String queue, Duration timeout)
            throws Exception {

        long deadline = System.nanoTime() + timeout.toNanos();
        while (System.nanoTime() < deadline) {
            GetResponse response = channel.basicGet(queue, false);
            if (response != null) {
                return response;
            }
            Thread.sleep(25);
        }
        return null;
    }

    @Test
    void ack_singleDelivery_isRemoved() throws Exception {
        try (Connection connection = newConnection();
             Channel channel = connection.createChannel()) {

            String queue = newQueue(channel);
            publish(channel, queue, "event-ack-1");

            GetResponse received = getEventually(
                channel, queue, Duration.ofSeconds(5));
            assertNotNull(received);
            assertEquals("event-ack-1",
                new String(received.getBody(), StandardCharsets.UTF_8));

            long tag = received.getEnvelope().getDeliveryTag();
            channel.basicAck(tag, false);

            // basicGet là RPC thực hiện sau ack trên CÙNG channel:
            // lệnh trước đã được broker xử lý theo thứ tự channel.
            assertNull(channel.basicGet(queue, false));
        }
    }

    @Test
    void nack_requeueTrue_causesRedelivery() throws Exception {
        try (Connection connection = newConnection();
             Channel channel = connection.createChannel()) {

            String queue = newQueue(channel);
            publish(channel, queue, "event-nack-1");

            GetResponse first = getEventually(
                channel, queue, Duration.ofSeconds(5));
            assertNotNull(first);
            assertFalse(first.getEnvelope().isRedeliver());

            channel.basicNack(
                first.getEnvelope().getDeliveryTag(), false, true);

            GetResponse again = getEventually(
                channel, queue, Duration.ofSeconds(5));
            assertNotNull(again);
            assertEquals("event-nack-1",
                new String(again.getBody(), StandardCharsets.UTF_8));
            assertTrue(again.getEnvelope().isRedeliver());

            // Delivery mới có tag mới; ack chính lần giao mới.
            channel.basicAck(
                again.getEnvelope().getDeliveryTag(), false);
            assertNull(channel.basicGet(queue, false));
        }
    }

    @Test
    void nack_requeueFalse_deadLettersToDlq() throws Exception {
        try (Connection connection = newConnection();
             Channel channel = connection.createChannel()) {

            // Default exchange "" route theo TÊN queue.
            String deadQueue = newQueue(channel);
            Map<String, Object> args = Map.of(
                "x-dead-letter-exchange", "",
                "x-dead-letter-routing-key", deadQueue
            );

            String source = channel.queueDeclare(
                "", false, true, true, args).getQueue();
            publish(channel, source, "event-dead-1");

            GetResponse original = getEventually(
                channel, source, Duration.ofSeconds(5));
            assertNotNull(original);

            channel.basicNack(
                original.getEnvelope().getDeliveryTag(), false, false);

            // Không quay về source.
            assertNull(channel.basicGet(source, false));

            // Được định tuyến qua DLX đến queue đã khai báo.
            GetResponse dead = getEventually(
                channel, deadQueue, Duration.ofSeconds(5));
            assertNotNull(dead);
            assertEquals("event-dead-1",
                new String(dead.getBody(), StandardCharsets.UTF_8));
            assertNotNull(dead.getProps().getHeaders());
            assertTrue(dead.getProps().getHeaders().containsKey("x-death"));

            channel.basicAck(
                dead.getEnvelope().getDeliveryTag(), false);
        }
    }

    @Test
    void unacked_delivery_returnsWhenReceivingChannelCloses()
            throws Exception {

        try (Connection connection = newConnection();
             Channel setup = connection.createChannel()) {

            String queue = newQueue(setup);
            publish(setup, queue, "event-channel-close-1");

            // Channel chỉ nhận message và KHÔNG ACK.
            try (Channel receiving = connection.createChannel()) {
                GetResponse first = getEventually(
                    receiving, queue, Duration.ofSeconds(5));
                assertNotNull(first);
                assertFalse(first.getEnvelope().isRedeliver());
            } // Close receiving -> broker requeue delivery chưa ack.

            // Vẫn là cùng connection, nhưng là CHANNEL KHÁC.
            try (Channel replacement = connection.createChannel()) {
                GetResponse again = getEventually(
                    replacement, queue, Duration.ofSeconds(5));
                assertNotNull(again);
                assertTrue(again.getEnvelope().isRedeliver());
                assertEquals("event-channel-close-1",
                    new String(again.getBody(), StandardCharsets.UTF_8));

                // Không dùng delivery tag cũ; tag của lần giao mới.
                replacement.basicAck(
                    again.getEnvelope().getDeliveryTag(), false);
            }
        }
    }
}
```

**Ý nghĩa của bốn test:**

- **ACK:** sau khi broker xử lý ack, message không được nhận lại.
- **NACK + requeue:** cùng payload/event ID được giao lại, `redelivered=true`; đó là **lần giao mới**, cần ack tag mới.
- **NACK + không requeue:** message được dead-letter qua default exchange `""` tới queue đích nếu đã khai báo DLX/routing đúng; death header xác nhận sự kiện dead-letter.
- **Channel close:** không cần `basicNack`; đóng channel có outstanding delivery khiến RabbitMQ có thể requeue. Ack phải thực hiện trên channel nhận **lần giao hiện tại**.

### 6.2. Vì sao ví dụ dùng `basicGet` thay cho `@RabbitListener`?

`basicGet(queue, false)` giúp test chủ động **chính xác thời điểm nhận** delivery và giữ một message ở trạng thái unacknowledged. Nhờ vậy dễ kiểm thử ack/nack và đóng channel không có callback chạy song song.

**Không** coi `basicGet` là thiết kế consumer production điển hình: polling quá nhanh gây tốn broker/RPC, và mô hình callback `basicConsume` hoặc `@RabbitListener` thường phù hợp hơn. Để xác minh integration với Spring listener, cần thêm một nhóm test riêng như mục 8.

### 6.3. Vì sao không dùng `Thread.sleep(5_000)` rồi assert queue?

Đợi cố định làm test chậm ngay cả khi broker đáp ứng trong 20 ms, đồng thời vẫn flaky trên CI chậm. `getEventually` ở trên dùng **deadline 5 giây và chu kỳ thăm dò ngắn**: test dừng khi điều kiện xảy ra; nếu quá hạn thì fail rõ ràng.

Với callback `basicConsume`, dùng `CountDownLatch`/`BlockingQueue` kèm `await(timeout)` hoặc Awaitility. Không dùng `while(true)` không deadline.

**Cảnh báo khi thăm dò:** `basicGet(..., false)` làm message được lấy ra ở trạng thái unacknowledged. Mỗi lần thăm dò chỉ nên nhận một delivery thực sự rồi **ack/nack rõ ràng**, không để helper lặng lẽ lấy nhiều message gây ảnh hưởng assertion.

## 7. Test bổ sung về `basicReject`, double ack và `multiple`

### 7.1. `basicReject(tag, false)` có ý nghĩa gì?

Với source queue có DLX, có thể thay trong test thứ ba:

```java
channel.basicReject(
    original.getEnvelope().getDeliveryTag(),
    false // không requeue
);
```

Kết quả kỳ vọng tương tự: dead-letter đến DLQ nếu topology đúng, hoặc bị loại bỏ nếu không có DLX. Nếu test không tạo DLX, **không được kết luận message “đã được lưu ở nơi an toàn”** chỉ vì source queue rỗng.

Với `basicReject(tag, true)`, message có thể được giao lại, giống mục đích trả lại delivery. Tuy nhiên với quorum queue phiên bản mới, `basicReject` có thể **tăng delivery count**, còn `basicNack(requeue=true)` có semantics khác từ RabbitMQ 4.3; xem mục 10.

### 7.2. Double ack phải được kiểm tra như protocol error

```java
long tag = first.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false);
channel.basicAck(tag, false); // CỐ Ý SAI: double ack
```

Lệnh `basicAck` là một chiều, nên exception có thể được xử lý **bất đồng bộ** sau dòng thứ hai. Một test chỉ dùng `assertThrows` quanh lệnh ack thứ hai có thể **không bắt được lỗi**. Test đúng cần:

1. Dùng **channel riêng** trong test phá hoại, không chia sẻ với test khác.
2. Đăng ký `ShutdownListener` trên channel hoặc chờ một lệnh AMQP RPC tiếp theo phát hiện channel đã bị đóng.
3. Chờ bounded với `CountDownLatch` và đọc shutdown reason `PRECONDITION_FAILED` / `unknown delivery tag`.
4. Xác minh test không vô tình đóng **connection chung của suite**; vì đây là **channel-level** protocol exception.

Không thực hiện test cố tình double ack trên broker production hay một channel đang xử lý đơn hàng thật.

### 7.3. Ack sai channel

Nếu channel A nhận tag `5` nhưng channel B không có delivery tag `5`, lệnh:

```java
channelB.basicAck(5L, false); // SAI: delivery được nhận trên A
```

có thể gây `PRECONDITION_FAILED` và B đóng. Nếu B cũng có tag 5 outstanding, nguy hiểm hơn: nó có thể **ack delivery khác** trên B. Cần test rằng helper consumer luôn dùng **channel lấy từ callback**, không dùng `Connection.createChannel()` để “ack hộ”.

### 7.4. `multiple=true`: chỉ dùng khi tất cả delivery trước đó đã xong

```text
Channel A đang có:
tag=10 -> DB commit OK
tag=11 -> DB còn đang chạy
tag=12 -> DB commit OK

basicAck(12,true) => ack 10, 11, 12 trên CHÍNH Channel A
                       ^
                       | NGUY HIỂM: tag 11 chưa commit
```

Trong test, dựng một công việc hoàn thành lệch thứ tự rồi kiểm tra rằng ứng dụng chỉ gửi `basicAck(tag,false)` cho task đã hoàn thành; không gửi `basicAck(...,true)` khi có lỗ hổng.

**Không dùng một test cố ý mất dữ liệu rồi coi đó là hành vi đúng.** Test nên đánh dấu pattern `multiple=true` không an toàn với xử lý out-of-order và kiểm chứng adapter/protocol coordinator ngăn nó.

## 8. Kiểm thử `@RabbitListener` trong Spring AMQP

### 8.1. AUTO khác broker autoAck

Spring AMQP có ba `AcknowledgeMode`:

| Mode | Khi nào broker xem delivery đã xử lý? | Hướng test |
| --- | --- | --- |
| `AUTO` | Container thường ack sau khi listener hoàn tất thành công; lỗi xử lý theo error handler | Assertion DB commit/side effect + không redeliver |
| `MANUAL` | Listener gọi `Channel.basicAck/basicNack/basicReject` | Assertion từng nhánh ack/nack và DLQ |
| `NONE` | Broker không chờ consumer ack (AMQP autoAck) | Test crash có thể mất message; không dùng cho công việc cần at-least-once |

**`AcknowledgeMode.AUTO` của Spring không có nghĩa `autoAck=true` của RabbitMQ.** Nó là container tự xác nhận theo kết quả callback. Người học cần phân biệt đúng để tránh test sai.

### 8.2. Factory test dùng manual acknowledgement

Ví dụ Spring Boot với `spring-boot-starter-amqp`:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualAckTestConfig {

    @Bean
    SimpleRabbitListenerContainerFactory manualAckFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(1);
        factory.setConcurrentConsumers(1);
        return factory;
    }
}
```

Listener giả lập ba nhánh **theo payload**:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DecisionListener {

    @RabbitListener(
        queues = "testing.decisions",
        containerFactory = "manualAckFactory"
    )
    public void consume(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String body = new String(
            message.getBody(), java.nio.charset.StandardCharsets.UTF_8);

        if (body.startsWith("ACK:")) {
            // Production: chờ xử lý DB/side effect commit xong.
            channel.basicAck(tag, false);
            return;
        }

        if (body.startsWith("REQUEUE:")) {
            // Demo API. Production: retry giới hạn/backoff, tránh requeue loop.
            channel.basicNack(tag, false, true);
            return;
        }

        if (body.startsWith("DEAD:")) {
            // Chỉ có DLQ nếu queue có DLX binding phù hợp.
            channel.basicReject(tag, false);
            return;
        }

        // Dữ liệu sai format: xử lý như lỗi vĩnh viễn.
        channel.basicReject(tag, false);
    }
}
```

**Đây là fixture minh họa semantics**, không nên triển khai y nguyên trong production: message `REQUEUE:...` sẽ liên tục được trả vào queue và có thể chiếm CPU/network. Trong integration test, nên giới hạn lần requeue bằng bộ đếm test **và đảm bảo callback dừng**, hoặc dùng listener có trạng thái riêng cho từng `eventId` để ack tại lần giao thứ hai.

### 8.3. Không chạy `basicGet` cạnh tranh với listener đang hoạt động

Giả sử test vừa bật `@RabbitListener(queues="testing.decisions")` vừa `basicGet("testing.decisions", false)` để “xem message có còn không”. Hai consumer **cạnh tranh** cùng queue: test có thể lấy mất message trước listener, hoặc listener đã lấy message khiến test thấy `null` dù message còn unacked.

Mẫu tốt hơn:

- **Test native acknowledgement:** không khởi động listener cùng queue; dùng `basicGet` chủ động như mục 6.
- **Test Spring listener:** publish với `eventId` riêng, chờ một **quan sát nghiệp vụ** (DB row, in-memory test observer, latch, DLQ đích) và không tạo thêm consumer kiểm tra trên queue đang được xử lý.
- Dùng queue riêng cho mỗi test (hoặc mỗi lớp) và dọn DLQ/trạng thái rõ ràng.
- Nếu cần kiểm tra listener đã nhận mà chưa ack, dùng test hook có kiểm soát như `CountDownLatch` ở nơi bắt đầu/kết thúc callback, kết hợp broker metric hoặc channel lifecycle, không dùng `Thread.sleep` đoán thời gian.

### 8.4. Test lỗi theo chính sách container

Khi listener ném exception trong `AUTO`, container xử lý theo error handler:

- Mặc định `defaultRequeueRejected=true` có thể requeue message lỗi, gây vòng lặp nếu lỗi không được giải quyết.
- `defaultRequeueRejected=false` yêu cầu không requeue message bị từ chối; với DLX, message có thể đến DLQ.
- `AmqpRejectAndDontRequeueException` thường buộc reject không requeue cho trường hợp cụ thể.
- `ImmediateRequeueAmqpException` có thể yêu cầu requeue dù container mặc định không requeue.
- `ConditionalRejectingErrorHandler` có thể phân loại một số lỗi fatal trước khi phương thức listener được gọi, ví dụ lỗi convert payload.

Test cần xác minh **logic của container** với broker thật, bởi unit test gọi trực tiếp method Java sẽ không chạy error handler, acknowledgement hoặc retry interceptor của Spring.

### 8.5. `spring-rabbit-test` dùng khi nào?

Spring AMQP cung cấp `spring-rabbit-test` và `@RabbitListenerTest` để hỗ trợ quan sát/test listener bằng spy/capture. Nó hữu ích khi cần kiểm tra **method listener được gọi với dữ liệu gì** mà không phải tự viết toàn bộ wiring.

Nhưng `@RabbitListenerTest`/Mockito không thay thế test với broker thật cho:

- Queues và bindings có đúng không.
- Message có thực sự bị requeue/dead-letter không.
- Channel đóng khi double ack/sai delivery tag không.
- Redelivery sau crash/mất connection.

**Chiến lược:** dùng unit/spy test cho code và integration test RabbitMQ cho broker semantics; cuối cùng chạy resilience test cho failover.

## 9. Kiểm chứng at-least-once bằng crash sau DB commit, trước consumer ack

Đây là bài test quan trọng nhất để đánh giá **độ tin cậy nghiệp vụ**, khác hẳn việc kiểm thử câu lệnh `basicNack` thuần túy.

### 9.1. Timeline tạo duplicate hợp lệ

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B
    Q->>A: Deliver eventId=E-500 (tag=17)
    A->>DB: INSERT processed_event E-500 + update business state
    DB-->>A: COMMIT OK
    Note over A: A bị kill trước khi gửi ack
    Q-->>Q: Phát hiện connection đóng, requeue unacked
    Q->>B: Redeliver E-500 (tag=2)
    B->>DB: INSERT processed_event E-500 (unique)
    DB-->>B: Đã xử lý, không áp dụng side effect lần nữa
    B->>Q: basicAck(tag=2, false)
```

### 9.2. Tiêu chí của một resilience test

Bài test không nên assert “listener chỉ được gọi một lần” — **điều đó sai khi có redelivery**. Nên assert:

1. `eventId=E-500` có thể được **deliver ≥ 2 lần** (nếu fault injection đúng vị trí).
2. Bảng `processed_events` chỉ có **một bản ghi duy nhất** theo event ID.
3. Side effect nghiệp vụ (tăng số dư, ghi hóa đơn, cập nhật tồn kho...) xảy ra **đúng một lần** ở DB.
4. Lần giao sau được ack hợp lệ và queue không còn outstanding delivery thuộc sự kiện đó.
5. Có log/metric liên kết attempt, delivery tag/channel, `eventId` và redelivered flag.

**Thiết kế kiểm thử có thể kiểm soát điểm crash:** tạo một hook ngay **sau DB commit nhưng trước ack**, dùng latch hoặc failpoint để test kill tiến trình/đóng channel. Không đặt `Thread.sleep(3000)` và hy vọng crash trúng đúng cửa sổ thời gian.

### 9.3. Idempotent transaction mẫu

```sql
-- Schema minh họa:
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);

-- Trong CÙNG transaction nghiệp vụ:
-- 1. INSERT event_id vào processed_events (unique).
-- 2. Nếu event đã tồn tại, skip cập nhật side effect.
-- 3. Nếu mới, cập nhật business tables.
-- 4. COMMIT.
-- 5. Sau commit mới ack message.
```

Với PostgreSQL có thể dùng `INSERT ... ON CONFLICT DO NOTHING` để kiểm tra idempotency, nhưng phải bảo vệ cả side effect trong cùng transaction và xử lý race giữa các worker. Không đặt `processed_events` ở database khác rồi cho rằng hai DB được commit nguyên tử.

## 10. Quorum queue và delivery limit: test phụ thuộc phiên bản broker

RabbitMQ quorum queue có cơ chế **poison message handling** và delivery limit. Tuy nhiên semantics **thay đổi theo phiên bản**:

- RabbitMQ **4.0+** có mặc định `delivery-limit=20` cho quorum queue nếu không có cấu hình khác.
- Với **RabbitMQ 4.2 trở về trước**, `basic.nack(requeue=true)` có thể tăng counter dùng cho delivery limit.
- **Từ RabbitMQ 4.3**, delivery limit dựa trên `delivery-count` thay vì `acquired-count`; trả delivery bằng `basic.nack(requeue=true)` **không tăng delivery-count**. `basic.reject(requeue=true)` và channel/connection failure có thể tăng delivery count theo quy tắc mới.
- `x-delivery-count` và `x-acquired-count` là các header hữu ích trong quorum queue phiên bản phù hợp; `x-acquired-count` có từ RabbitMQ 4.3 để biết số lần message đã được assigned/acquired.
- Hết delivery limit sẽ dead-letter nếu có DLX phù hợp hoặc loại bỏ theo cấu hình; **không mặc nhiên đến một DLQ an toàn**.

### 10.1. Một test sai thường thấy

```text
for attempt = 1..20:
    consumer.basicNack(tag, false, true)
expect: after 20 nacks, message chắc chắn vào DLQ
```

Đây **không phải** kỳ vọng ổn định trên RabbitMQ 4.3+. Test này có thể fail vì `basicNack` không tiêu thụ delivery limit. Nếu nghiệp vụ cần “thử tối đa 5 lần rồi DLQ”, bạn cần **retry strategy của ứng dụng** hoặc dùng cơ chế failure/dead-letter được broker phiên bản đó hỗ trợ chính xác.

### 10.2. Cách viết integration test chuẩn cho quorum

1. Tạo quorum queue **durable, không exclusive/auto-delete**, unique name cho suite. Chạy trên broker version được pin.
2. Khai báo `x-delivery-limit` nhỏ (ví dụ 3), DLX/DLQ và routing rõ ràng.
3. Publish message có ID duy nhất; dùng consumer thử bằng `basicGet` hoặc `basicConsume`.
4. Với trường hợp **explicit rejection**, gọi `basicReject(tag,true)` để minh họa unsuccessful delivery; kiểm tra theo tài liệu broker version.
5. Với trường hợp **nack requeue**, gọi `basicNack(tag,false,true)` và assert message có thể redeliver, **không assert** nó phải bị dead-letter sau N lần trên 4.3+.
6. Quan sát death headers và delivery/acquired headers nếu có; không hardcode chính xác thứ tự hoặc số lần nếu có các nguồn redelivery khác.
7. Ack các delivery cuối hoặc để DLX xử lý, cleanup queue/DLQ theo tên riêng của test.

Nếu chạy trên cluster, chỉ có **một node** không chứng minh replication và quorum safety. Các test leader failover cần cluster thật, có fault injection và đánh giá quorum majority.

## 11. Prefetch, nhiều consumer và tính xác định của test

### 11.1. Requeue không bảo đảm quay về consumer cũ

Với competing consumers A và B:

```text
RabbitMQ queue
  |
  +-- delivery E-1 --> Consumer A
  |                    A nack(requeue=true)
  |
  +-- E-1 có thể đến Consumer B trước khi A nhận lại
```

Do đó test phải định danh **message bằng `eventId`**, không bắt buộc `consumerTag` giữ nguyên. Khi nhiều consumer chạy, trình tự giao/hoàn tất cũng có thể khác thứ tự publish.

### 11.2. Test prefetch có điều kiện quan sát

Để kiểm chứng `prefetchCount=1`:

1. Tạo queue riêng và consumer manual ack với `basicQos(1)`.
2. Publish hai message `E-1`, `E-2`.
3. Callback E-1 giữ delivery chưa ack bằng latch.
4. Assert E-2 **không được dispatch trước khi E-1 ack** trong một cửa sổ timeout phù hợp, khi chỉ có một consumer trên queue.
5. Giải phóng latch, ack E-1 và quan sát E-2 đến.
6. Dọn latch trong `finally` để test không treo nếu assertion fail.

**Không** dùng `Thread.sleep` một lần để kết luận chắc chắn “không bao giờ có E-2” — assertion negative luôn phải gắn với **cửa sổ thời gian hữu hạn** và tiền điều kiện đủ rõ.

### 11.3. Test round-robin tuyệt đối thường flaky

RabbitMQ phân phối message theo prefetch, consumer credit, processing latency và thời điểm subscription. Test kiểu “message 1 tới A, 2 tới B, 3 tới A” không phải hợp đồng bền vững cho mọi phiên bản/cấu hình.

Nên assert:

- Mỗi `eventId` cuối cùng có kết quả hợp lệ.
- Không mất message sau nack/requeue/failover.
- Không có side effect trùng, dù số lần delivery có thể nhiều.
- Các metric/giới hạn prefetch phù hợp ở mức broker mà test kiểm soát.

## 12. Tránh flaky test: nguyên tắc thực thi

| Nguồn flaky | Phản ví dụ | Cách khắc phục |
| --- | --- | --- |
| Message từ test trước còn trong queue | Dùng `orders.work` chung giữa các test | Tạo queue riêng/unique name, cleanup |
| Listener cạnh tranh với `basicGet` | Test đọc queue đồng thời listener chạy | Tách test native khỏi test Spring listener |
| Chờ bằng sleep cố định | `sleep(1s)` rồi assert DLQ | Awaitility/latch hoặc polling với deadline |
| Chưa chờ topology tạo xong | Publish trước binding | Declare/verify queue+binding trước publish |
| Chỉ assert `convertAndSend` không throw | Publish không route | Publisher confirms + mandatory/returns trong test cần bảo đảm route |
| Race callback/ack | Assert queue state ngay sau publish async | Chờ kết quả cụ thể bằng điều kiện bounded |
| Dựa vào `getMessageCount()` khi có unacked | Ready=0 bị hiểu là đã ack | Kiểm tra cả delivery/channel và queue Unacked |
| Dùng chung connection/channel cho nhiều test | Một test cố ý double ack đóng channel chung | Test isolation; connection/channel riêng |
| Bật automatic recovery ở test kill channel | Client tự recover khiến bài test khó đo | Tắt recovery trong test protocol/close có kiểm soát |
| Quorum test không pin broker version | Nack delivery-count thay đổi giữa CI và local | Pin RabbitMQ version, test semantics theo version |
| Retry vòng lặp nóng | Message lỗi liên tục requeue trong fixture | Giới hạn attempt, retry delayed, latch dừng consumer |
| Assert deliveryTag không đổi qua redelivery | Tag là channel-scoped | So sánh `eventId`, tag lấy theo mỗi delivery |
| Test end-to-end quá nhiều điều kiện | Một test vừa DB, DLX, network, 10 consumers | Tách nhỏ integration tests và nhóm resilience tests |
| Container readiness giả | Port mở nhưng broker chưa sẵn sàng declare | Dựa vào Testcontainers readiness, health/declare RPC |

### 12.1. Quy tắc cleanup

```java
try (Connection c = factory.newConnection();
     Channel ch = c.createChannel()) {
    // declare queue, publish, consume, assert, ack/reject
} // channel và connection đóng an toàn theo thứ tự
```

Nếu suite tạo queue durable có tên cố định, xóa đúng test resources đã tạo **sau khi kiểm chứng**, không xóa queue của môi trường dùng chung. Dùng vhost test/cluster test riêng là tốt nhất. Không chạy các trường hợp cố tình protocol error hoặc kill network trên RabbitMQ production.

### 12.2. Dấu hiệu test thiếu giá trị

- Verify rằng một mock được gọi nhưng không assert trạng thái message trong broker.
- Assert số `Ready=0` ngay sau consumer nhận, bỏ qua `Unacked`.
- Đòi redelivery xảy ra ngay trong 1 ms.
- Cho phép một test return false nhưng không fail test khi timeout.
- Cùng một mã sự kiện được gửi nhiều lần nhưng không có correlation/eventId để phân biệt.
- Không đặt timeout cho `Future`, `Latch`, `getEventually` hoặc API test.
- Dùng `basicAck(tag,true)` trong test nhiều worker mà không kiểm tra dải tag outstanding.
- Coi `redelivered=false` là bằng chứng message **chưa từng** được xử lý nghiệp vụ ở nơi khác.

## 13. Kết quả cần quan sát trong RabbitMQ Management

Khi cần kiểm chứng ngoài code:

| Metric/hiện tượng | Ý nghĩa | Chú ý |
| --- | --- | --- |
| `messages_ready` | Message đang đợi được giao | Không bao gồm các delivery đang unacked |
| `messages_unacknowledged` | Delivery broker đã giao nhưng chưa được ack | Tăng nếu handler treo hoặc test quên ack |
| `messages_total` | Tổng Ready + Unacked theo quan sát | Thay đổi theo thời điểm và sampling |
| Delivery/ack rates | Nhịp broker giao message và nhận ack | Không thay thế assert nghiệp vụ |
| Redelivery rate | Message bị giao lại | Tăng khi nack/requeue hoặc consumer crash |
| DLQ depth | Message lỗi đã được dead-letter đến queue đích | Phụ thuộc DLX/binding chính xác |
| Consumer count | Số consumer đã đăng ký | Không chứng minh message đã xử lý thành công |
| Channel closures | Có channel bị đóng do error hay chủ động | Chẩn đoán double ack/unknown delivery tag |

Management metrics có độ trễ cập nhật; unit/integration test không nên assert giá trị UI thay đổi **ngay tức thì**. Ưu tiên AMQP RPC/đối chiếu DB, dùng metric cho quan sát vận hành và chaos test.

Log gợi ý:

```text
RECEIVED eventId=E-100 channel=5 tag=21 redelivered=false
PROCESSING_FAILED eventId=E-100 failure=TRANSIENT
NACK_SENT eventId=E-100 channel=5 tag=21 multiple=false requeue=true
RECEIVED eventId=E-100 channel=5 tag=22 redelivered=true
DB_COMMITTED eventId=E-100
ACK_SENT eventId=E-100 channel=5 tag=22 multiple=false
```

**`ACK_SENT` không phải broker xác nhận ACK một cách đồng bộ.** Consumer ack là lệnh không có phản hồi thành công riêng; sau mất mạng, message vẫn có thể được giao lại. Không log body nhạy cảm, mật khẩu hay token trong test logs/CI artifacts.

## 14. Bài tập thực hành mở rộng

### Bài tập A — So sánh `AUTO` và `MANUAL`

Tạo hai Spring listeners hoạt động lần lượt trên queue test riêng.

- Với `AUTO`, listener commit DB rồi return. Assert DB state và không redelivery khi xử lý thành công.
- Với `MANUAL`, xử lý xong nhưng **cố ý chưa ack** trong test có latch, quan sát Unacked; sau đó ack trên đúng channel.
- Gây lỗi trong hai listener và kiểm tra chính sách requeue khác nhau.
- Tắt listener/đóng channel ở lúc chưa ack, kiểm tra message được giao lại.

**Tiêu chí:** giải thích được vì sao `AcknowledgeMode.AUTO` không tương đương broker `autoAck=true`.

### Bài tập B — Thử retry và DLQ

1. Tạo source queue có `x-dead-letter-exchange`/routing tới DLQ.
2. Publish message có body sai định dạng.
3. Consumer xác định lỗi vĩnh viễn và gọi `basicReject(tag,false)`.
4. Assert message ở DLQ, death headers có lý do thích hợp.
5. Phát lại có kiểm soát sau khi sửa dữ liệu, không publish vô hạn từ chính DLQ handler.
6. Xác nhận message được xử lý idempotently.

**Tiêu chí:** không cần “message biến mất khỏi source” mà phải chứng minh **message đã tới đích lỗi**.

### Bài tập C — Crash giữa commit và ack

1. Dùng DB test có unique constraint trên `eventId`.
2. Worker A nhận event, commit transaction, bị kill/đóng channel trước ack.
3. Worker B nhận lại cùng `eventId`.
4. Assert DB side effect chỉ có một lần, B ack delivery mới.
5. Đếm số lần delivery và log redelivered flag.

**Tiêu chí:** **at-least-once delivery** không gây **double business effect**.

### Bài tập D — Thử concurrency và prefetch

1. Cấu hình 2 consumer với prefetch 1 rồi 10, publish 100 sự kiện có ID.
2. Chủ động trì hoãn một event của consumer A; để B tiếp tục xử lý.
3. Nack requeue 1 message và quan sát consumer nào nhận lại.
4. Assert tập ID xử lý thành công, không assert thứ tự tiêu thụ cố định.
5. Đo thời gian xử lý, số Unacked và redelivery rate.

**Tiêu chí:** chứng minh được cơ chế cạnh tranh consumer và giới hạn prefetch mà không dựa vào giả định lịch chạy thread.

### Bài tập E — Quorum queue phiên bản 4.3

1. Tạo quorum queue có `delivery-limit=3` và DLQ rõ ràng trong môi trường test.
2. So sánh kết quả sau nhiều lần `basicNack(requeue=true)` với `basicReject(requeue=true)`.
3. Kiểm tra `x-delivery-count`, `x-acquired-count` khi broker hỗ trợ.
4. Đối chiếu với RabbitMQ 4.2 trong một test profile khác nếu hệ thống có kế hoạch nâng cấp.
5. Thiết kế lại retry nghiệp vụ nếu đang trông chờ nack làm tiêu thụ delivery limit.

**Tiêu chí:** không khẳng định `nack(requeue=true)` sẽ tự đẩy message vào DLQ sau N lần trên RabbitMQ 4.3+.

## 15. Câu hỏi tự kiểm tra

1. **Vì sao `basicAck(tag,false)` phải dùng trên channel nhận message?** — Delivery tag chỉ có hiệu lực trong phạm vi channel đó; ack sai channel có thể đóng channel hoặc tác động nhầm delivery khác.
2. **Test gọi `channel.basicAck(...)` không throw đã đủ chứng minh broker xử lý message chưa?** — Chưa. Consumer ack là lệnh một chiều; cần quan sát state qua broker/đích nghiệp vụ.
3. **`basicNack(tag,false,true)` có đồng nghĩa retry sau 5 giây không?** — Không. Nó requeue, có thể được giao lại ngay; muốn delayed retry cần cơ chế khác.
4. **`basicNack(tag,false,false)` đảm bảo message chắc chắn đến DLQ?** — Chỉ khi DLX, binding, đích và quyền hoạt động đúng; nếu không message có thể bị loại bỏ.
5. **Đóng channel còn unacked thì sao?** — Broker requeue các delivery chưa ack khi channel đóng/được phát hiện đã mất.
6. **`redelivered=true` có cho biết số lần xử lý trước?** — Không. Nó là cờ delivery đã từng được giao và requeue, không phải counter nghiệp vụ.
7. **Có thể dùng `x-death` để đếm mọi lần `nack(requeue=true)` không?** — Không, `x-death` phản ánh dead-letter events.
8. **Tại sao `Ready=0` không chứng minh queue đã được xử lý xong?** — Message có thể đang Unacked ở consumer.
9. **Tại sao integration test không nên vừa gọi `basicGet` vừa có `@RabbitListener` cùng queue?** — Hai consumer cạnh tranh; test có thể “ăn mất” message của listener.
10. **Khác biệt của `basicAck(tag,true)`?** — Xác nhận mọi delivery chưa ack có tag ≤ tag trên cùng channel, nguy hiểm khi xử lý out-of-order.
11. **Spring `AcknowledgeMode.AUTO` khác broker autoAck ở đâu?** — Spring container tự ack sau listener thành công; broker autoAck không đợi kết quả listener.
12. **Spring có cách nào buộc không requeue khi listener lỗi?** — `defaultRequeueRejected=false` hoặc `AmqpRejectAndDontRequeueException` theo cơ chế error handling.
13. **Tại sao test redelivery sau crash phải assert DB chỉ cập nhật một lần, không phải listener chỉ được gọi một lần?** — At-least-once cho phép xử lý lại; cần idempotency.
14. **`basicNack(requeue=true)` có tiêu thụ quorum delivery limit trên RabbitMQ 4.3+ không?** — Không theo semantics mới; cần phân biệt `basicReject` và lỗi connection.
15. **Vì sao cần unique queue mỗi test?** — Tránh backlog, consumer và acknowledgement của test khác ảnh hưởng kết quả.
16. **Chờ `Thread.sleep(3000)` rồi assert luôn là phương án tốt?** — Không; dùng bounded await tới khi điều kiện thỏa mãn để nhanh và ít flaky.
17. **Test failover một node đơn có chứng minh quorum HA không?** — Không. Phải thử trên cluster đủ replica/majority.
18. **Lỗi đã đi DLQ có tự đảm bảo nghiệp vụ xử lý hoàn tất?** — Không. Cần quy trình xử lý DLQ, status/alert và replay có kiểm soát.

## 16. Checklist trước khi merge

- [ ] Test sử dụng RabbitMQ instance riêng (Testcontainers hoặc test cluster), không dùng production.
- [ ] Đã phân biệt consumer ack với publisher confirms.
- [ ] Mỗi test có queue/`eventId` riêng, không có consumer cạnh tranh ngoài ý muốn.
- [ ] Có test `basicAck(tag,false)` thành công và xác minh broker state.
- [ ] Có test `basicNack(...,true)` redelivery nhưng không giả định “cùng consumer”.
- [ ] Có test `basicNack(...,false)` và `basicReject(...,false)` đi DLQ khi topology đúng.
- [ ] Có test channel/connection mất khi message chưa ack.
- [ ] Có test invalid tag/double ack cô lập, không làm hỏng channel dùng chung.
- [ ] Không dùng `basicAck(...,true)` khi xử lý message out-of-order.
- [ ] Với Spring: test `AUTO`/`MANUAL` và error handler trong integration, không chỉ mock.
- [ ] Có idempotency test crash sau DB commit, trước ack.
- [ ] Có timeout hữu hạn, cleanup chắc chắn và không phụ thuộc `sleep` cố định.
- [ ] Với quorum queue, đã pin broker version và test đúng delivery-limit semantics.
- [ ] Có metric/log theo `eventId`, channel, tag, redelivered, retry và DLQ.
- [ ] Chưa coi kết quả pass của test ack là bảo đảm exactly-once cho toàn hệ thống.

## 17. Kết luận

Kiểm thử consumer reliability không chỉ là “callback có được gọi” mà là **sau mỗi nhánh xử lý, broker có còn trách nhiệm giao message, trả lại message hay chuyển nó đến nơi xử lý lỗi hay không**. Dùng unit tests để kiểm tra quyết định nghiệp vụ; dùng Testcontainers/RabbitMQ thật để kiểm tra ack/nack/requeue/DLX; cuối cùng dùng resilience tests để chứng minh redelivery sau crash không tạo side effect trùng.

Điểm quan trọng nhất: **một message có thể được giao lại đúng theo thiết kế**, ngay cả khi nghiệp vụ đã commit. Hệ thống chỉ đáng tin cậy khi consumer ack đúng channel, timeout/retry có giới hạn, DLQ có đường đi xác minh được và xử lý nghiệp vụ **idempotent theo ID ổn định**.

## Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ack/nack/requeue, double ack và redelivery.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, `basic.reject`, `multiple` và requeue.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, redelivered flag, ack timeout.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit và khác biệt `nack`/`reject` từ RabbitMQ 4.3.
- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `@RabbitListenerTest` và tích hợp kiểm thử listener.
- [Spring AMQP — Resilience and Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry, `defaultRequeueRejected` và recoverer.
- [Spring AMQP — Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): xử lý exception và hành vi container.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` và `RabbitMQContainer`.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): broker cô lập trong JUnit test.

