# Kiểm thử TTL, DLX, retry và đường tới queue cách ly

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Phân biệt **message TTL**, **queue expiration**, **dead-letter exchange (DLX)**, **retry queue** và **queue cách ly (parking/quarantine queue)**.
2. Thiết kế đường đi message từ queue nghiệp vụ, qua delay queue có TTL, trở lại queue nghiệp vụ, rồi dừng ở queue cách ly sau số lần thử cho phép.
3. Viết integration test với **RabbitMQ thật** bằng Testcontainers, kiểm tra định tuyến, `basic.reject(requeue=false)`, `x-death` và terminal parking.
4. Dùng polling có timeout hữu hạn thay cho `Thread.sleep` cố định; tránh sai lệch do độ trễ expire, lịch chạy CI và consumer cạnh tranh.
5. Hiểu khi nào nên dùng Spring Retry trong listener, khi nào nên dùng broker-delayed retry, và vì sao không thể giới hạn vòng lặp bằng `basic.nack(requeue=true)` đơn thuần.
6. Kiểm thử các trường hợp tiêu cực: thiếu DLX, sai binding, sai routing key, hết retry, replay trùng và lỗi khi publish sang queue cách ly.

Đây là bài thuộc chương **Kiểm thử** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, hướng đến hệ thống nhắn tin bất đồng bộ dùng exchange, queue, binding, routing với Java hoặc Spring AMQP. Các cơ chế publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue và giới hạn tải chỉ đáng tin khi được kiểm chứng trên **broker**, không chỉ qua Mockito.

## 1. Bốn khái niệm dễ bị trộn lẫn

| Cơ chế | Do ai quyết định? | Tác dụng | Giới hạn |
| --- | --- | --- | --- |
| **Message TTL** | Broker theo `x-message-ttl`/policy hoặc per-message `expiration` | Message hết hạn trong queue, có thể bị dead-letter | Không phải bộ hẹn giờ chính xác đến mili-giây. |
| **DLX** | Broker theo policy/arguments của **queue nguồn** | Route lại message khi reject không requeue, expired, vượt length/delivery limit | Không tự đảm bảo queue đích tồn tại hoặc nhận bền vững. |
| **Retry** | Listener, retry interceptor, broker-delayed flow hoặc ứng dụng | Xử lý lại message sau lỗi có thể hồi phục | Nếu không giới hạn có thể tạo vòng lặp nóng. |
| **Queue cách ly** | Kiến trúc ứng dụng/đội vận hành | Giữ message đã hết cơ hội tự phục hồi để điều tra, sửa và replay | Không phải kiểu queue đặc biệt; cần retention, cảnh báo và quy trình replay. |

**Điểm phân biệt quan trọng:**

- `x-message-ttl=800`: message ở queue chịu TTL tối đa khoảng 800 ms trước khi được broker loại hoặc dead-letter theo semantics của queue; broker không hứa chính xác 800 ms là callback sẽ chạy.
- `x-expires=800`: **chính queue** hết hạn sau thời gian không được sử dụng; khi toàn queue bị xóa vì hết hạn, message trong đó **không được dead-letter**.
- `basic.reject(tag, false)`/`basic.nack(tag, false, false)`: negative acknowledgment **không requeue**; nếu queue nguồn có DLX hợp lệ, message sẽ được republish theo cấu hình DLX.
- `basic.nack(tag, false, true)`: đưa lại message vào queue nguồn, **không tự tạo delay**.
- `AmqpRejectAndDontRequeueException` trong listener `AUTO` yêu cầu Spring container reject không requeue; kết quả tiếp theo phụ thuộc DLX, không tự động là “đến DLQ”.

RabbitMQ có thể dead-letter vì `rejected`, `expired`, `maxlen` hoặc `delivery_limit` (quorum queue). Vì vậy cần kiểm tra **lý do** trên `x-death`, không chỉ thấy message xuất hiện ở queue nào đó.

## 2. Kiến trúc bài lab: retry chậm rồi cách ly

Thiết kế ba exchange direct và ba queue:

~~~mermaid
flowchart LR
    P["Publisher"] --> WX{"test.retry.work.x"}
    WX -->|"work"| WQ[("test.retry.work.q<br/>queue nghiệp vụ")]
    WQ --> C{"Consumer<br/>phân loại lỗi"}
    C -->|OK| A["ACK"]
    C -->|Lỗi tạm thời<br/>reject requeue=false| WQ
    WQ -->|"DLX: retry.x / retry"| RX{"test.retry.delay.x"}
    RX --> DQ[("test.retry.delay.q<br/>x-message-ttl=800 ms")]
    DQ -->|"expire → DLX work.x / work"| WX
    C -->|Hết retry hoặc<br/>lỗi vĩnh viễn| PARK["Republish có confirm<br/>rồi ACK nguồn"]
    PARK --> PX{"test.retry.parking.x"}
    PX -->|"park"| PQ[("test.retry.parking.q<br/>queue cách ly")]
~~~

Tài nguyên của ví dụ:

| Vai trò | Tên | Cấu hình chủ đạo |
| --- | --- | --- |
| Work exchange | `test.retry.work.x` | Direct, key `work` |
| Work queue | `test.retry.work.q` | Durable; DLX `test.retry.delay.x`, dead-letter key `retry` |
| Delay exchange | `test.retry.delay.x` | Direct, key `retry` |
| Delay queue | `test.retry.delay.q` | Durable; `x-message-ttl=800`; DLX `test.retry.work.x`, dead-letter key `work`; **không consumer** |
| Parking exchange | `test.retry.parking.x` | Direct, key `park` |
| Parking queue | `test.retry.parking.q` | Durable; không TTL, không tự route trở lại work |

### Một message lỗi tạm thời đi qua những bước nào?

1. Producer publish `evt-42` vào work exchange, broker route tới work queue.
2. Consumer gặp lỗi tạm thời và **reject không requeue**; broker dead-letter từ work queue sang delay exchange, key `retry`.
3. Delay queue giữ message mà **không có consumer**. Khi message hết TTL, broker dead-letter nó về work exchange, key `work`.
4. Broker lại route vào work queue. Consumer có cơ hội thử lại; header `x-death` ghi lịch sử `rejected` ở work queue và `expired` ở delay queue.
5. Nếu lỗi vẫn tồn tại và vượt ngưỡng, consumer **không thể chỉ reject lần nữa** để đến parking, bởi vì DLX của work queue luôn chỉ đến delay exchange. Ứng dụng phải có cơ chế **định tuyến terminal riêng**, ví dụ republish được xác nhận sang parking exchange, rồi ACK delivery nguồn.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant W as Work queue
    participant C as Consumer
    participant D as Delay queue
    participant Q as Parking queue
    P->>W: evt-42
    W->>C: attempt 1
    C-->>W: basic.reject(requeue=false)
    W->>D: DLX, x-death: rejected
    Note over D: TTL hết hạn; không có consumer
    D->>W: DLX, x-death: expired
    W->>C: attempt 2
    C-->>W: basic.reject(requeue=false)
    W->>D: DLX lần hai
    Note over D: TTL hết hạn
    D->>W: DLX lần hai
    W->>C: attempt 3, vượt ngưỡng
    C->>Q: Publish có confirms + mandatory returns
    Q-->>C: Broker xác nhận publish
    C-->>W: ACK delivery nguồn
~~~

**Lưu ý độ tin cậy:** Publish sang parking rồi ACK nguồn **không phải một transaction nguyên tử giữa hai message**. Nếu publish sang parking thành công nhưng consumer mất kết nối trước ACK nguồn, work message có thể được giao lại và đẩy vào parking lần thứ hai. Giữ `eventId` ổn định và thiết kế idempotency/deduplication cho consumer/parking processor.

## 3. Hiểu chính xác TTL trước khi viết assertion

### 3.1. TTL của message khác TTL của queue

~~~java
// TTL cho các message được lưu trong một queue
Queue delay = QueueBuilder.durable("delay.q")
    .ttl(800)
    .deadLetterExchange("work.x")
    .deadLetterRoutingKey("work")
    .build();
~~~

`QueueBuilder.ttl(800)` tạo `x-message-ttl=800` theo mili-giây. Khi message trong `delay.q` hết hạn, RabbitMQ có thể gửi sang DLX. Ngược lại, cấu hình `expires(800)`/`x-expires` xóa **queue không còn được sử dụng** và **không** gửi toàn bộ message còn trong queue sang DLX.

### 3.2. Không assert “đúng 800 ms”

TTL là điều kiện về thời gian tồn tại trong queue; việc dọn expired messages và dead-lettering có thể chịu độ trễ. Với classic queue, message hết hạn thường được dọn khi tới **đầu queue**; expired messages nằm sau message chưa expired vẫn có thể hiện trong thống kê đến khi đủ điều kiện dọn. Với quorum queue, semantics quét TTL và ưu tiên có thể khác theo phiên bản.

**Sai** khi viết:

~~~java
Thread.sleep(800);
assertEquals(1, rabbitAdmin.getQueueProperties("work.q")
    .get("QUEUE_MESSAGE_COUNT"));
~~~

Đoạn này chỉ minh họa anti-pattern: queue count có thể chưa kịp cập nhật, CI chạy chậm, message có thể được một consumer khác lấy, và test phải ngủ cố định dù message đến sớm hơn.

**Đúng hơn:** chờ điều kiện quan sát được với timeout hữu hạn:

~~~java
// Không có consumer cạnh tranh trên work.q:
Message returned = rabbitTemplate.receive("work.q", 10_000);
assertNotNull(returned);
// Kiểm tra x-death.reason=expired trong message thực nhận.
~~~

Nếu cần kiểm tra thời gian, chỉ assert **không được giao trước một ngưỡng hợp lý** và **cuối cùng phải đến trong thời hạn rộng**, chứ không assert độ trễ đúng 800 ms. Tránh poll nhận message từ **delay queue** để “xem thử”: một `basic.get` trước hạn có thể lấy message ra, làm nó **không còn** ở đó để tự expire.

### 3.3. TTL per-message và TTL per-queue

AMQP 0-9-1 cho phép producer đặt `MessageProperties.expiration` (chuỗi mili-giây) riêng cho từng message; queue cũng có thể áp dụng `x-message-ttl`. Khi cả hai tồn tại, giới hạn hiệu lực là giá trị ngắn hơn. Message khi được dead-letter sẽ **bỏ thuộc tính expiration gốc** để không tự hết hạn ngay ở queue tiếp theo; RabbitMQ có thể ghi `original-expiration` vào `x-death`.

Ví dụ kiểm tra per-message TTL:

~~~java
rabbitTemplate.convertAndSend(
    "test.retry.delay.x", "retry", "evt-expire-fast",
    message -> {
        message.getMessageProperties().setExpiration("150");
        message.getMessageProperties().setMessageId("evt-expire-fast");
        return message;
    }
);
~~~

Không kiểm tra “queue TTL 800 nên message buộc chờ đủ 800”: trường hợp này per-message TTL 150 ms làm message đủ điều kiện expire sớm hơn. Không tự dựng `x-death` giả trong publisher để mô phỏng retry count: RabbitMQ 4.x không coi lịch sử dead-letter tự khai báo là nguồn tin cậy.

## 4. Ma trận kiểm thử cần có

| Case | Hành động | Assertion chính | Lớp kiểm thử |
| --- | --- | --- | --- |
| T01 | Gửi thẳng vào delay queue, không consumer | Sau TTL, message xuất hiện ở work queue, `x-death.reason=expired` | Broker integration |
| T02 | Gửi vào work rồi `basic.reject(requeue=false)` | Message đi qua delay, sau TTL quay lại work; có cả `rejected` và `expired` | Broker integration |
| T03 | Lỗi tạm thời hồi phục sau 1–2 lượt | Consumer xử lý thành công rồi ACK, không đến parking | Listener + broker |
| T04 | Lỗi vẫn tồn tại quá ngưỡng | Có đúng đường terminal đến parking; không tiếp tục vòng retry | Listener + broker |
| T05 | Payload lỗi vĩnh viễn | Không thử lại vô hạn; đi parking theo chính sách | Unit + broker |
| T06 | Delay queue có consumer ngoài ý muốn | Message bị lấy trước khi expire → không quay lại work như dự kiến | Negative integration |
| T07 | DLX không tồn tại / không có binding | Message có thể mất; test phải phát hiện thiếu đường đến đích | Negative integration, vhost riêng |
| T08 | Parking routing key sai | Mandatory return và/hoặc phát hiện thất bại; **không ACK nguồn như thành công** | Broker integration |
| T09 | Publish parking thành công, ACK nguồn thất lạc | Có thể duplicate; parking processor idempotent theo event ID | Failure injection |
| T10 | Header `x-death` qua nhiều vòng | Count theo queue/reason, không phải một entry mới cho mọi lần chết | Broker integration |
| T11 | Thay TTL policy động | Message không bị deliver sau expiry, không phụ thuộc độ chính xác millis | Broker integration |
| T12 | Quorum delivery limit / native delayed retry | Kết quả đúng trên **broker và cluster version thực tế** | Cluster/failure test |

Với T07/T08, không phá binding hoặc xóa exchange đang được các test khác dùng. Tạo một topology **riêng** trong vhost lab, tránh test chạy song song làm thay đổi kết quả của nhau.

## 5. Chuẩn bị Spring Boot + Testcontainers

Ví dụ runnable dưới đây dùng **Spring Boot 4.2**, Java 17+, Spring AMQP AMQP 0-9-1 và Testcontainers 2.x. Đối với Spring Boot 3.x, RabbitMQ starter là `spring-boot-starter-amqp`; đối với Boot 4.2+, starter 0-9-1 là `spring-boot-starter-rabbitmq`. Testcontainers 1.x cũng sử dụng group/module và package import khác với 2.x.

Trong `pom.xml` của dự án Spring Boot 4.2 (Spring Boot BOM quản lý dependencies phù hợp):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-rabbitmq</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-rabbitmq</artifactId>
        <version>2.0.5</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-junit-jupiter</artifactId>
        <version>2.0.5</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Ví dụ dùng `org.testcontainers.rabbitmq.RabbitMQContainer` (dòng 2.x). Với Testcontainers 1.x, module có artifact `rabbitmq` và class `org.testcontainers.containers.RabbitMQContainer`. Không trộn các import/dependencies giữa hai dòng. Test cần Docker hoặc container runtime tương thích; vì đây là bài học biên soạn nội dung, các đoạn test **chưa được chạy tại bước này**.

## 6. Ví dụ broker integration đầy đủ: TTL → DLX → retry → parking

Phần này chủ ý dùng **raw `basicGet` với `autoAck=false`** trên một channel trong test để mô phỏng consumer đưa ra quyết định. Vì không có `@RabbitListener` cạnh tranh cùng work queue, test kiểm soát được thứ tự và giữ được delivery tag để negative acknowledge. Nó chứng minh **broker routing**; để kiểm tra listener production thật, cần thêm suite dành cho `@RabbitListener` ở phần 8.

Tạo `src/test/java/com/example/reliability/RetryTtlParkingIT.java`:

~~~java
package com.example.reliability;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.GetResponse;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(classes = RetryTtlParkingIT.TestApplication.class)
class RetryTtlParkingIT {
    static final String WORK_X = "test.retry.work.x";
    static final String WORK_Q = "test.retry.work.q";
    static final String DELAY_X = "test.retry.delay.x";
    static final String DELAY_Q = "test.retry.delay.q";
    static final String PARK_X = "test.retry.parking.x";
    static final String PARK_Q = "test.retry.parking.q";

    static final String WORK_KEY = "work";
    static final String DELAY_KEY = "retry";
    static final String PARK_KEY = "park";

    @Container
    static final RabbitMQContainer RABBIT =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"));

    @DynamicPropertySource
    static void connectionProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add("spring.rabbitmq.username",
            RABBIT::getAdminUsername);
        registry.add("spring.rabbitmq.password",
            RABBIT::getAdminPassword);
    }

    @Autowired RabbitTemplate template;
    @Autowired RabbitAdmin admin;

    @BeforeEach
    void cleanQueues() {
        // Chỉ chạy khi không có producer/consumer ngoài test.
        admin.purgeQueue(WORK_Q, false);
        admin.purgeQueue(DELAY_Q, false);
        admin.purgeQueue(PARK_Q, false);
    }

    @Test
    void expiredMessageMovesFromDelayQueueToWorkQueue() {
        template.convertAndSend(DELAY_X, DELAY_KEY, "evt-ttl");

        // Có thể nhận sau ~800ms, nhưng không assert đúng 800ms.
        Message received = template.receive(WORK_Q, 10_000);

        assertNotNull(received);
        assertEquals("evt-ttl",
            new String(received.getBody(), StandardCharsets.UTF_8));
        assertTrue(hasDeath(received.getMessageProperties()
            .getHeaders(), DELAY_Q, "expired"));
    }

    @Test
    void rejectWithoutRequeueTriggersDelayedRetry() {
        template.convertAndSend(WORK_X, WORK_KEY, "evt-retry");

        Integer attempts = template.execute(channel -> {
            GetResponse first = takeManual(channel, WORK_Q);
            assertEquals("evt-retry", body(first));

            channel.basicReject(first.getEnvelope()
                .getDeliveryTag(), false);

            // Broker: work DLX -> delay queue -> TTL -> work.
            GetResponse second = takeManual(channel, WORK_Q);
            assertEquals("evt-retry", body(second));
            assertEquals(1L,
                deathCount(second.getProps().getHeaders(),
                    WORK_Q, "rejected"));
            assertEquals(1L,
                deathCount(second.getProps().getHeaders(),
                    DELAY_Q, "expired"));

            channel.basicAck(second.getEnvelope()
                .getDeliveryTag(), false);
            return 2;
        });
        assertEquals(2, attempts);
    }

    @Test
    void afterTwoDelayedRetriesMessageIsParked() {
        template.convertAndSend(
            WORK_X, WORK_KEY, "evt-poison",
            message -> {
                message.getMessageProperties()
                    .setMessageId("evt-poison-1");
                return message;
            });

        Integer attempts = template.execute(channel -> {
            for (int attempt = 1; attempt <= 3; attempt++) {
                GetResponse delivery = takeManual(channel, WORK_Q);
                assertEquals("evt-poison", body(delivery));

                if (attempt <= 2) {
                    // Test mô phỏng lỗi tạm thời của consumer.
                    channel.basicReject(
                        delivery.getEnvelope().getDeliveryTag(), false);
                    continue;
                }

                // Sau hai vòng delay hoàn chỉnh.
                assertEquals(2L,
                    deathCount(delivery.getProps().getHeaders(),
                        DELAY_Q, "expired"));

                // Work queue chỉ có DLX đến delay queue,
                // nên terminal parking đòi hỏi PUBLISH RIÊNG.
                AtomicReference<String> returned =
                    new AtomicReference<>();
                channel.addReturnListener(ret ->
                    returned.set(ret.getReplyText()));
                channel.confirmSelect();

                AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                        .messageId(delivery.getProps().getMessageId())
                        .contentType("text/plain")
                        .deliveryMode(2)
                        .headers(Map.of(
                            "failureReason", "retry_exhausted",
                            "retryCycles", 2))
                        .build();

                channel.basicPublish(
                    PARK_X, PARK_KEY, true,
                    properties, delivery.getBody());

                channel.waitForConfirmsOrDie(5_000);
                assertNull(returned.get(),
                    "Parking message không được unroutable");

                // ACK nguồn CHỈ SAU khi publish parking được xác nhận.
                channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
                return attempt;
            }
            throw new AssertionError("Không tới nhánh parking");
        });

        assertEquals(3, attempts);
        Message parked = template.receive(PARK_Q, 10_000);
        assertNotNull(parked);
        assertEquals("evt-poison",
            new String(parked.getBody(), StandardCharsets.UTF_8));
        assertEquals("evt-poison-1",
            parked.getMessageProperties().getMessageId());
        assertEquals("retry_exhausted",
            parked.getMessageProperties().getHeaders()
                .get("failureReason"));
        assertNull(template.receive(WORK_Q, 250));
    }

    // basicGet với autoAck=false, polling hữu hạn trên CÙNG thread
    // sở hữu channel. Không tạo consumer cạnh tranh.
    private static GetResponse takeManual(
            Channel channel, String queue) {
        AtomicReference<GetResponse> latest = new AtomicReference<>();
        await().pollInSameThread()
            .pollInterval(Duration.ofMillis(40))
            .atMost(Duration.ofSeconds(15))
            .until(() -> {
                latest.set(channel.basicGet(queue, false));
                return latest.get() != null;
            });
        return latest.get();
    }

    private static String body(GetResponse delivery) {
        return new String(
            delivery.getBody(), StandardCharsets.UTF_8);
    }

    private static boolean hasDeath(
            Map<String, Object> headers,
            String queue,
            String reason) {
        return deathCount(headers, queue, reason) > 0;
    }

    private static long deathCount(
            Map<String, Object> headers,
            String queue,
            String reason) {
        if (headers == null) {
            return 0;
        }
        Object raw = headers.get("x-death");
        if (!(raw instanceof List<?> entries)) {
            return 0;
        }
        for (Object item : entries) {
            if (item instanceof Map<?, ?> details
                    && queue.equals(String.valueOf(details.get("queue")))
                    && reason.equals(String.valueOf(details.get("reason")))) {
                Object count = details.get("count");
                if (count instanceof Number number) {
                    return number.longValue();
                }
            }
        }
        return 0;
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(Topology.class)
    static class TestApplication {}

    @Configuration(proxyBeanMethods = false)
    static class Topology {
        @Bean
        Declarables retryTopology() {
            DirectExchange work = new DirectExchange(WORK_X, true, false);
            DirectExchange delay = new DirectExchange(DELAY_X, true, false);
            DirectExchange parking = new DirectExchange(PARK_X, true, false);

            Queue workQueue = QueueBuilder.durable(WORK_Q)
                .deadLetterExchange(DELAY_X)
                .deadLetterRoutingKey(DELAY_KEY)
                .build();

            Queue delayQueue = QueueBuilder.durable(DELAY_Q)
                .ttl(800)
                .deadLetterExchange(WORK_X)
                .deadLetterRoutingKey(WORK_KEY)
                .build();

            Queue parkingQueue = QueueBuilder.durable(PARK_Q).build();

            return new Declarables(
                work, delay, parking,
                workQueue, delayQueue, parkingQueue,
                BindingBuilder.bind(workQueue)
                    .to(work).with(WORK_KEY),
                BindingBuilder.bind(delayQueue)
                    .to(delay).with(DELAY_KEY),
                BindingBuilder.bind(parkingQueue)
                    .to(parking).with(PARK_KEY)
            );
        }
    }
}
~~~

### 6.1. Những gì đoạn test đã kiểm chứng

**T01 — Expiration:** `expiredMessageMovesFromDelayQueueToWorkQueue` gửi message đến delay exchange; không consumer nào lấy message ở delay queue, RabbitMQ để nó expire, dead-letter qua work exchange và lưu vào work queue. Test kiểm tra message **thực tế** cùng `x-death.reason=expired`, thay vì chỉ chờ đủ 800 ms.

**T02 — Reject và retry:** `rejectWithoutRequeueTriggersDelayedRetry` thực hiện `basicReject(tag,false)` trên message lấy bằng `basicGet(..., false)`. Khi broker đã route message đi một vòng, test nhận lại từ work queue và kiểm tra **hai nguyên nhân** `rejected`/`expired` trong header. Nhờ đó phát hiện được lỗi DLX, binding và TTL.

**T04 — Ngưỡng retry và terminal parking:** `afterTwoDelayedRetriesMessageIsParked` thực hiện hai vòng retry rồi xác nhận `x-death` ở delay queue có `count=2`. Sau đó test gửi message vào parking exchange bằng `mandatory=true` và publisher confirms, mới ACK delivery ở work queue. Không có DLX quay từ parking về work nên message được **cách ly**.

**Giới hạn của ví dụ:** vòng `for` trong test mô phỏng quyết định consumer bằng một kịch bản xác định. Nó **không tự kiểm thử `@RabbitListener` production**, Spring Retry interceptor hay transactional outbox. Khi cần bảo đảm toàn bộ luồng application, tích hợp listener thật và chạy suite ở phần 8; test có broker không đồng nghĩa mọi phần của application đã được chạy.

### 6.2. Vì sao không dùng `RabbitTemplate.receive` để nhận rồi reject?

`RabbitTemplate.receive(queue, timeout)` là API lấy message và hoàn tất thao tác nhận theo semantics của template; trong tình huống bình thường nó **không trao cho test một unacked delivery tag đang chờ trên channel** để làm `basicReject`. Vì thế đoạn T02/T04 cố ý dùng `Channel.basicGet(queue, false)` và gọi `basicReject/basicAck` trên **chính channel đó**. Đây là điều kiện để broker biết đúng delivery cần settle.

Với T01, `RabbitTemplate.receive` lại là lựa chọn phù hợp: ta chỉ muốn kiểm tra message có đến queue đích và đọc payload.

### 6.3. Vì sao dùng `pollInSameThread`?

RabbitMQ `Channel` không được thiết kế để nhiều thread publish/ack/get đồng thời không có điều phối. Awaitility có thể chạy điều kiện trên thread riêng; `pollInSameThread()` giữ `basicGet` trên thread của callback đang sở hữu channel. Nó poll mỗi 40 ms với thời hạn 15 giây, tránh `Thread.sleep` cố định và tránh sử dụng delivery tag trên channel khác.

Test định nghĩa queue names cố định để dễ theo dõi; vì vậy không chạy các class khác cùng lúc chia sẻ cùng broker/vhost và cùng tên queue. Trong CI lớn, mỗi test suite có thể dùng tên prefix riêng hoặc tạo RabbitMQContainer/vhost riêng để cô lập.

### 6.4. Ý nghĩa publisher confirm trong nhánh parking

`waitForConfirmsOrDie` chỉ xác nhận broker xử lý publish; nó **không** đảm bảo consumer parking đã xử lý. Cờ `mandatory=true` và return listener giúp phát hiện message không route được; một message có RETURN vẫn có thể có publisher ACK.

Khi dùng code production, cần quản lý luôn timeout, mất connection trước confirm, sự cố disk/cluster và trạng thái **UNKNOWN**. Nếu không biết parking publish đã tới hay chưa, **không được tùy tiện ACK nguồn như đã lưu thành công**, mà phải có retry/đối soát. Cũng không được tuyên bố exactly-once giữa hai publish/ack.

## 7. Đọc x-death và đánh giá số lần retry

RabbitMQ thường thêm header `x-death` cho message AMQP 0-9-1 sau dead-lettering. Các mục được **gộp theo cặp `queue + reason`**, do đó không được đo số lần retry bằng độ dài mảng `x-death`.

Sau hai vòng retry của kiến trúc trên, message quay về work queue có thể có thông tin tương tự:

~~~text
x-death:
  - queue: test.retry.delay.q
    reason: expired
    count: 2
  - queue: test.retry.work.q
    reason: rejected
    count: 2
x-first-death-queue: test.retry.work.q
x-first-death-reason: rejected
x-last-death-queue: test.retry.delay.q
x-last-death-reason: expired
~~~

Đây là **minh họa**, không phải JSON/YAML broker phải trả nguyên văn; thứ tự entry, kiểu dữ liệu và các trường phụ có thể thay đổi theo protocol/version. Kiểm tra `queue`, `reason` và `count` bằng kiểu số thực nhận, thay vì dựa vào vị trí phần tử cố định.

### Dùng x-death để quyết định bao nhiêu lượt?

Trong đúng kiến trúc **mỗi lần reject từ work đều vào delay và chỉ trở về sau expire**, số vòng delay hoàn tất bằng giá trị `x-death.count` có `queue=delay.q`, `reason=expired`. Đây là **quy ước riêng của đường đi hiện tại**:

- Lần xử lý đầu tiên: chưa có `expired` từ delay queue ⇒ 0 vòng.
- Lần xử lý thứ hai: 1 vòng.
- Lần xử lý thứ ba: 2 vòng ⇒ đưa vào parking nếu max retry cycles = 2.

Nếu trong thực tế có thêm requeue trực tiếp, thay đổi DLX, người vận hành replay DLQ, hoặc publisher republish message mới, đếm `x-death` có thể không còn tương ứng với “số lần handler được gọi”. Khi cần đếm chắc chắn qua nhiều đường đi, thiết kế **application retry metadata** riêng, kiểm soát ai cập nhật và kiểm thử sau migration. Không tự giả mạo header broker `x-death`.

### Phân biệt x-death với redelivered

`Envelope.isRedeliver()`/header `redelivered` mô tả delivery được broker xem là giao lại; nó không phải bộ đếm retries đáng tin cho một message đi qua DLX/republish. Lịch sử `x-death` phản ánh những lần dead-letter, nhưng cũng không ghi số lần retry bên trong Spring Retry interceptor khi **cùng delivery** chưa rời consumer.

**Một sự kiện có thể được xử lý nhiều lần nhưng chỉ có một hoặc không có entry x-death** nếu các lần thử đều diễn ra bên trong process. Vì thế test phải quan sát cả **số lần gọi handler**, **số vòng DLX** và **kết quả nghiệp vụ**.

## 8. Kiểm thử listener thật: tách thử nghiệm Spring khỏi mô phỏng Channel

Để kiểm tra end-to-end với Spring AMQP, nên có một test class riêng bật `@RabbitListener` trên **work queue của class đó** và không đồng thời gọi `basicGet` từ test thread:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.core.Message;

@RabbitListener(
    queues = "test.retry.work.q",
    ackMode = "AUTO"
)
public void consume(Message message) {
    String eventId = message.getMessageProperties().getMessageId();
    String payload = new String(
        message.getBody(), java.nio.charset.StandardCharsets.UTF_8);

    if (isValidAndProcessed(payload, eventId)) {
        return; // Spring container ACK khi thành công.
    }

    if (isTemporaryFailure(payload)) {
        // Work queue đã gắn DLX đến delay queue.
        throw new AmqpRejectAndDontRequeueException(
            "Send to delayed retry");
    }

    // Terminal parking cần đường publish riêng, có confirms/returns.
    // Chỉ return (AUTO ACK nguồn) sau khi lưu parking thành công.
    publishToParkingAndWaitForConfirmation(message);
}
~~~

Ba hàm `isValidAndProcessed`, `isTemporaryFailure` và `publishToParkingAndWaitForConfirmation` là **các hàm nghiệp vụ giả định**, không phải code đầy đủ để compile. Ứng dụng thực cần phân loại số retry cycles, đảm bảo không retry mãi và xử lý trường hợp publish parking thất bại. Chỉ cần ném `AmqpRejectAndDontRequeueException` cho cả lỗi tạm thời **và** lỗi vĩnh viễn khi DLX work luôn trỏ đến delay sẽ khiến tất cả message quay vòng, không phải tự tới parking.

### 8.1. Assertions cho listener thực

| Nhánh listener | Cách điều khiển test | Assertion |
| --- | --- | --- |
| Thành công ở lượt 1 | Stub nghiệp vụ trả success | Business effect một lần; AUTO ACK; parking trống |
| Thất bại tạm thời lượt 1, thành công lượt 2 | Stub lần đầu ném transient, lần sau trả success | Qua delay một vòng; listener được gọi hai lần; work/parking cuối cùng trống |
| Thất bại vĩnh viễn | Validator trả permanent error | Parking nhận message với failure code; không tiếp tục TTL loop |
| Hết 2 retry cycles | Stub luôn transient | Sau lượt thứ 3 terminal parking; không còn message work/retry |
| Parking publish timeout/RETURN | Tạo parking exchange/binding lỗi trong vhost test riêng | Không ACK message nguồn như thành công; giám sát/khôi phục theo policy |
| ACK nguồn thất lạc | Fault injection có kiểm soát | Có thể duplicate delivery/parking; processor idempotent |

**Chú ý:** Một Spring Retry interceptor với `max-attempts`/`max-retries` có thể gọi listener nhiều lần trong **cùng một delivery**, trong khi broker delay queue tạo **delivery mới sau TTL**. Tránh vừa cấu hình mỗi cơ chế 3 lần vừa giả định toàn hệ thống chỉ có 3 lần xử lý: hai lớp retry có thể nhân số lần.

### 8.2. Retry nào phù hợp?

| Phương án | Điểm mạnh | Điểm cần kiểm thử |
| --- | --- | --- |
| Spring Retry trong listener | Retry cục bộ với backoff, thường không đổi broker topology | Thời gian giữ consumer/delivery; exhausted recoverer; exception classifier |
| Broker TTL + DLX loop | Delay không giữ thread consumer; quan sát đường retry ở broker | TTL không chính xác tuyệt đối, `x-death`, DLX/binding, terminal parking |
| Quorum native delayed retry (broker hỗ trợ) | Giảm republish/at-most-once DLX loop trong một số thiết kế mới | Broker version, delivery limit, headers/scheduling, cluster failure |
| Scheduled re-publish service | Chủ động thiết kế tăng dần backoff và metadata | Confirm/returns, nguyên tử với ACK nguồn, duplicate/idempotency |

Với RabbitMQ 4.4+, quorum queues hỗ trợ những cách native delayed retry mới; không áp dụng kết luận từ một classic queue + TTL test cho cơ chế quorum mới. Chọn broker version production để kiểm thử riêng.

## 9. Negative tests: cách phát hiện message có thể bị mất

**Trường hợp A — DLX không tồn tại:** queue nguồn cấu hình DLX nhưng exchange bị xóa hoặc chưa được khai báo khi cần dead-letter. Message reject không requeue **có thể bị mất**, không tự quay về source. Test nên phát hiện không có message ở retry/parking và kiểm tra broker logs/topology; không cố ý làm sai topology trong một suite shared.

**Trường hợp B — DLX tồn tại nhưng không có binding:** message được dead-letter sang exchange nhưng không queue nào nhận. Không thể dùng việc thấy `basic.reject` thành công để kết luận message đã vào retry.

**Trường hợp C — nhầm x-expires với x-message-ttl:** queue delay bị xóa do không sử dụng, message chứa trong queue đó **không được dead-letter**. Kiểm tra các queue arguments/policy thay vì đợi mãi ở work queue.

**Trường hợp D — có consumer trên delay queue:** consumer lấy message trước hạn, nên không còn trong delay queue để hết TTL. Đảm bảo delay queue **không được bind với `@RabbitListener`** hoặc basic.consume nhầm.

**Trường hợp E — per-message TTL thay đổi:** một message có `expiration="100"` có thể hết hạn sớm hơn queue TTL 800 ms. Test không nên coi mọi message đều chờ cùng khoảng thời gian.

**Trường hợp F — vòng dead-letter tự động không có reject:** RabbitMQ phát hiện một số dead-letter cycles không có rejection trong toàn vòng và có thể drop để tránh lặp vô hạn. Đường work → delay → work của bài này **có basic.reject(requeue=false)** mỗi vòng, nhưng vẫn phải có giới hạn retry ở ứng dụng.

**Trường hợp G — parking publish ACK nhưng unroutable:** nếu publisher chỉ chờ confirm mà bỏ qua `mandatory return`, có thể ACK work message dù parking queue không nhận gì. Test phải kiểm tra **return + confirm**, không chỉ confirm.

**Trường hợp H — mất kết nối sau parking confirm:** publish parking có thể thành công nhưng consumer ACK nguồn không tới broker. Lúc reconnect có thể gửi parking lần nữa. Test bằng event ID ổn định và idempotent parking/replay processor.

**Trường hợp I — quorum delivery limit:** giới hạn lượt giao có thể dead-letter trước khi application counter đạt ngưỡng nếu broker và Spring listener dùng NACK/requeue theo cơ chế khác. Chạy trên broker/version và queue type cụ thể trước khi triển khai.

## 10. Thử nghiệm CI ổn định và không phá dữ liệu

### 10.1. Không phụ thuộc vào giây ngủ cố định

Không dùng `Thread.sleep(800)` làm oracle. Có thể dùng:

- `RabbitTemplate.receive(queue, timeout)` khi **không có consumer cạnh tranh**.
- Awaitility `await().atMost(...).until(...)` khi kiểm tra callback, queue state hoặc điều kiện nghiệp vụ.
- `CountDownLatch` khi muốn chờ listener đã gọi handler/đưa event vào một test probe.
- `@RabbitListenerTestHarness`/spy khi test listener thực, với danh tính listener và callback được cấu hình.

Mọi await phải có timeout hữu hạn. Nếu timeout, log broker version, topology, queue depth, `x-death` và consumer errors; **không “sửa” bằng tăng sleep vô hạn**.

### 10.2. Cô lập topology

RabbitMQContainer của Testcontainers trong bài dùng tag `rabbitmq:4.1-management` như một **phiên bản test cụ thể**. CI cần pin image version/digest phù hợp với broker đang chạy production; không dùng `latest` mơ hồ. Mỗi suite nên có vhost riêng hoặc prefix queue/exchange riêng.

Với topology được khai báo bằng `QueueBuilder` có `x-message-ttl`, `x-dead-letter-exchange` và `x-dead-letter-routing-key`, **không redeclare cùng queue khác arguments** sau test: RabbitMQ sẽ báo `PRECONDITION_FAILED`. Tạo tên mới hoặc vhost khác. Trong production, ưu tiên **policies** cho TTL/DLX để thay đổi dễ hơn, tránh hardcode optional arguments.

### 10.3. Tách test theo mức độ rủi ro

| Pha | Phạm vi | Khi chạy |
| --- | --- | --- |
| Unit | Error classification, retry limit decision, idempotency, routing constants | Mỗi commit |
| Contract | event ID, JSON schema, headers, routing keys, error metadata | Mỗi commit/PR |
| Broker integration | TTL expire, reject/DLX, retry cycle, terminal parking, mandatory returns | Trước merge/release |
| Fault injection | Broker restart, mất connection giữa parking publish và ACK, đầy disk/quorum mất leader | Nightly/staging |
| Production observability | Queue depth, DLX failures, parking oldest age, retry rate | Liên tục; không phá broker |

**Không test restart broker/kill node bằng cách phá một cluster production**. Một RabbitMQContainer đơn node đủ kiểm tra protocol và DLX trong bài, **không chứng minh quorum leader failover** hay at-least-once dead-lettering khi target queue không khả dụng.

### 10.4. Các metric cần theo dõi

- `messages_ready`/`messages_unacknowledged` ở work, delay, parking queues.
- Tỷ lệ `rejected`, `expired`, `delivery_limit` trên `x-death`, không nhập nhằng với số method calls.
- Số vòng retry tới hạn và tỷ lệ parked/processed.
- Tuổi message cũ nhất trong parking; cảnh báo quá ngưỡng và quy trình xử lý thủ công.
- Publisher confirm latency, NACK, mandatory returns, số lần reconnect và số trạng thái UNKNOWN.
- Event ID/correlation ID dùng để đối soát duplicate và idempotency.

Ví dụ CLI chỉ dành cho vhost test `/`:

~~~bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers arguments
rabbitmqctl list_bindings -p / source_name destination_name routing_key
~~~

Trong RabbitMQ Management UI, kiểm tra queue arguments và các bindings; không dùng thao tác `Get messages` với ACK nếu mục đích chỉ là quan sát, vì lấy message có thể làm đổi trạng thái queue.

## 11. Checklist bài thực hành

1. Chạy RabbitMQContainer và ba test trong `RetryTtlParkingIT` trên một vhost/test broker cô lập.
2. Từ T01, giải thích vì sao `x-death.reason=expired` chứng minh được nhánh TTL → DLX, trong khi chỉ nhìn thấy work queue tăng chưa đủ.
3. Từ T02, kiểm tra cả `x-death.reason=rejected` và `expired`; chỉ ra lỗi nào xuất hiện nếu binding delay queue sai.
4. Từ T04, xác nhận hai vòng expired và message đi parking ở lượt thứ ba. Giải thích vì sao work queue DLX không thể tự rẽ sang parking theo số lần retry.
5. Đổi `x-message-ttl` ở một **topology lab mới** (ví dụ 1.500 ms), giữ assertion theo event và timeout hữu hạn, không thay bằng sleep chính xác.
6. Thêm test payload `invalid` đi thẳng parking, không qua delay; dùng logic phân loại lỗi nghiệp vụ và xác nhận event ID.
7. Thêm test thiếu parking binding với `mandatory=true`. Không ACK work như thành công khi có RETURN.
8. Viết integration test riêng cho `@RabbitListener` AUTO/MANUAL và chứng minh ACK, reject, retry, idempotency.
9. Khi có quorum cluster test thật, kiểm tra cơ chế delivery limit/native delayed retry trên đúng broker version, không lấy kết luận từ classic queue một node.

**Tiêu chí hoàn thành:** giải thích được **đường đi thật** của message qua work/retry/parking, phân biệt message TTL với queue expiration, chỉ ra ý nghĩa các `x-death` entries, kiểm soát số vòng retry, kiểm tra return/confirm trước khi ACK nguồn và biết giới hạn của test trên một broker đơn node.

## 12. Tài liệu tham khảo

- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): `x-message-ttl`, per-message `expiration`, queue expiration và cơ chế xử lý expired messages.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): nguyên nhân dead-letter, `x-death`, delayed retry cycles và điều kiện định tuyến sang DLQ.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): khác biệt publisher confirm và consumer ACK, negative acknowledgement, delivery tags.
- [RabbitMQ — Reliability and Data Safety](https://www.rabbitmq.com/docs/reliability): mất connection, redelivery và duplicate publish.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum delivery limit, replication và dead-lettering guarantees.
- [Spring AMQP — Resilience](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): listener retry, `AmqpRejectAndDontRequeueException` và recoverers.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publish, confirms, returns và `receive`.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): module RabbitMQ, dependencies và container test.
- [Testcontainers — JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Container` và vòng đời Testcontainers trong test suite.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@DynamicPropertySource`, `@ServiceConnection` và cấu hình kết nối động cho test.

> **Ghi nhớ:** Test TTL/DLX/retry cần **broker thật** và phải assert cả **message đích lẫn nguyên nhân `x-death`**. `requeue=false` từ work đưa message tới DLX đã cấu hình, không tự quyết định đi parking; nhánh terminal phải được thiết kế riêng. Retry có hạn, publish sang parking có confirm/return, ACK nguồn có thứ tự và idempotency mới tạo nên một đường xử lý lỗi có thể kiểm chứng.
