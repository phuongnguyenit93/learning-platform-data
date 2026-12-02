# Chờ điều kiện bất đồng bộ thay vì phụ thuộc `sleep` cố định

## 1. Vấn đề trong kiểm thử RabbitMQ

Sau khi publisher gọi `RabbitTemplate.convertAndSend(...)`, thông điệp còn đi qua RabbitMQ exchange, binding, queue, listener, logic nghiệp vụ và database. Các giai đoạn có tốc độ không cố định. Ở máy local, consumer có thể xử lý sau 20 ms; trên CI, tải CPU, I/O, khởi động container hoặc network có thể khiến kết quả xuất hiện sau vài giây.

Một anti-pattern phổ biến là:

```java
rabbitTemplate.convertAndSend("", "test.orders.q", "evt-101");
Thread.sleep(2_000);
assertThat(processedEvents.contains("evt-101")).isTrue();
```

`Thread.sleep(2_000)` không chứng minh điều gì về trạng thái nghiệp vụ:

- Nếu consumer xử lý xong trong 30 ms, test vẫn lãng phí gần hai giây.
- Nếu consumer xử lý xong sau 2,1 giây, test thất bại ngẫu nhiên (*flaky*), dù hệ thống có thể hoạt động đúng.
- Nếu consumer log “received” rồi ghi database lỗi, test chỉ chờ lâu hơn chứ không tự phát hiện nơi thất bại.
- Nếu nhiều test chạy song song, một queue dùng chung và ID cố định có thể khiến test xác nhận nhầm message từ lượt trước.

Bài thuộc chương **Kiểm thử** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, tập trung vào hệ thống messaging bất đồng bộ với RabbitMQ, exchange/queue/binding/routing, Java hoặc Spring AMQP và các cơ chế publisher confirm, acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật, vận hành cụm.

**Mục tiêu:** sử dụng điều kiện quan sát được, timeout hữu hạn, cơ chế đồng bộ và dữ liệu test cô lập để kiểm thử luồng RabbitMQ chính xác, nhanh và dễ chẩn đoán.

## 2. Tư duy đúng: chờ trạng thái, không chờ thời gian

Giả sử ta cần kiểm tra một sự kiện đã làm đơn hàng chuyển sang `PROCESSED`. Test đáng tin cậy phải mô tả **điều kiện cuối**, và chờ tới khi đạt hoặc hết deadline:

```java
// Mẫu minh họa: repository và publisher do ứng dụng định nghĩa.
publishOrderEvent(eventId);

await().atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertThat(orderRepository.getStatus(eventId))
                        .isEqualTo("PROCESSED"));
```

Các import thông dụng:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Duration;
```

Awaitility chạy lại assertion theo chu kỳ và **dừng sớm** khi điều kiện đạt. Nếu quá 10 giây mà vẫn chưa đúng, test thất bại với lỗi timeout. Chọn `pollInterval` dựa trên chi phí truy vấn: polling database 1 ms/lần có thể gây tải không cần thiết, còn polling 100 ms/lần thường là điểm khởi đầu hợp lý để thử nghiệm.

**Không đồng nhất các mốc thành công:**

| Mục tiêu kiểm thử | Điều kiện quan sát phù hợp | Điều không đủ để kết luận |
| --- | --- | --- |
| Handler được gọi | Probe/spy có ID của chính message test. | Chỉ thấy queue `ready=0`. |
| Nghiệp vụ hoàn tất | DB/query thấy bản ghi đã commit và trạng thái đúng. | Log “received” ở đầu listener. |
| Broker xác nhận publish | Confirm future của đúng `CorrelationData` đã hoàn thành. | `convertAndSend` không ném exception. |
| Consumer đã ACK | Quan sát delivery/consumer theo cơ chế thích hợp, không suy từ probe trước ACK. | Publisher confirm ACK. |
| Message lỗi vào DLQ | Đúng ID xuất hiện trong queue lỗi theo observer đáng tin cậy. | Listener chỉ ném exception. |
| RPC hoàn thành | Future của đúng `correlationId` nhận response mong đợi. | Có message bất kỳ trong reply queue. |
| Workflow nhiều bước hoàn thành | Trạng thái bền vững `COMPLETED` cho đúng `workflowId`. | Các queue đang rỗng. |

`messages_ready=0` có thể do message đã chuyển thành `unacked`, bị consumer khác đọc, không định tuyến được hoặc đã bị reject. Vì vậy, **queue rỗng không có nghĩa nghiệp vụ thành công**.

## 3. Khi nào dùng Awaitility, latch và future?

### 3.1. Awaitility: chờ một kết quả có thể query

`untilAsserted` phù hợp nhất cho DB, API, read model hoặc probe:

```java
await("event should be processed")
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            assertThat(repository.findByEventId(eventId))
                    .isPresent()
                    .get()
                    .extracting(ProcessedEvent::status)
                    .isEqualTo("PROCESSED");
        });
```

Đây là đoạn minh họa cần class `ProcessedEvent` và repository của ứng dụng. Điều kiện phải là một phép **đọc**, không publish thêm message hoặc thay đổi database ở mỗi lượt poll.

### 3.2. CountDownLatch: chờ một callback trong cùng JVM

Khi test trực tiếp kiểm soát code callback:

```java
CountDownLatch completion = new CountDownLatch(1);
registerCallback(eventId, completion::countDown);
publishEvent(eventId);

assertThat(completion.await(5, TimeUnit.SECONDS))
        .as("completion for %s", eventId)
        .isTrue();
```

`registerCallback` và `publishEvent` là các method giả định. Phải **đăng ký callback trước khi gửi**, tránh bỏ lỡ tín hiệu. Latch có thể trả về ngay khi được đếm xuống 0, không cần poll. Nhưng nếu `countDown` xảy ra trước khi DB commit, latch chỉ chứng minh callback được gọi, **không** chứng minh transaction thành công.

### 3.3. CompletableFuture: kết quả của một request có correlation ID

RPC qua RabbitMQ thường dùng một future cho mỗi request đang chờ:

```java
ConcurrentMap<String, CompletableFuture<String>> pending =
        new ConcurrentHashMap<>();

String correlationId = UUID.randomUUID().toString();
CompletableFuture<String> reply = new CompletableFuture<>();
pending.put(correlationId, reply);
publishRequest(correlationId, requestPayload);

try {
    assertThat(reply.get(5, TimeUnit.SECONDS))
            .isEqualTo("APPROVED");
} finally {
    pending.remove(correlationId, reply);
}
```

Đây là mảnh logic của một RPC client, không phải Java class chạy độc lập. Callback reply cần lấy `receivedCorrelationId`, tìm đúng future bằng `pending.remove(receivedCorrelationId)` rồi hoàn thành nó. Không nhận nhầm response cũ/đến muộn. Timeout không chứng minh server chưa xử lý request; khi retry cần một logical request ID ổn định và idempotency.

| Cơ chế | Phù hợp nhất | Giới hạn |
| --- | --- | --- |
| Awaitility | Kết quả query được qua database/API hoặc read model. | Tốn chi phí poll, không nên query quá dày. |
| `CountDownLatch` | Tín hiệu một lần tại một điểm trong cùng process. | Không tự đảm bảo commit nếu callback báo sớm. |
| `CompletableFuture` | RPC, confirms, trả kết quả theo correlation ID. | Cần timeout và cleanup pending state. |

## 4. Integration test Spring Boot với RabbitMQ Testcontainers

Ví dụ dùng Java 17+, Spring Boot 3.x, Spring AMQP 3.x, JUnit 5, Awaitility và Testcontainers. Message là `String` nên chưa cần JSON converter. Broker chạy trong container test độc lập để kiểm tra publish/consume thật thay vì chỉ mock `RabbitTemplate`.

### 4.1. Dependency Maven và Gradle

Trong dự án Maven đã có Spring Boot parent/BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.awaitility</groupId>
        <artifactId>awaitility</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Với Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.awaitility:awaitility")
    testImplementation("org.testcontainers:rabbitmq")
    testImplementation("org.testcontainers:junit-jupiter")
}
```

Ví dụ giả định BOM quản lý các phiên bản tương thích. Nếu không dùng BOM, cần khai báo version rõ ràng. Testcontainers cần Docker hoặc container runtime tương thích và có khả năng tải image. Image `rabbitmq:4.1-management` dùng dưới đây là **tag minh họa**; nên pin tag/digest được dự án kiểm thử và hỗ trợ.

### 4.2. Ứng dụng và queue thử nghiệm

Tạo `src/main/java/example/testing/AsyncTestApplication.java`:

```java
package example.testing;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class AsyncTestApplication {
    public static void main(String[] args) {
        SpringApplication.run(AsyncTestApplication.class, args);
    }
}
```

Tạo `src/main/java/example/testing/AsyncQueueConfig.java`:

```java
package example.testing;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncQueueConfig {
    public static final String QUEUE = "testing.orders.q";

    @Bean
    public Queue testOrdersQueue() {
        // Queue chỉ dùng trong broker test cô lập.
        return QueueBuilder.nonDurable(QUEUE).build();
    }
}
```

Spring Rabbit `RabbitAdmin` có thể khai báo bean queue khi kết nối đầu tiên được mở, nếu auto declaration bật. Default exchange `""` định tuyến theo routing key đúng tên queue. Với production, cần quy định ownership và quyền khai báo riêng, không dùng queue demo.

### 4.3. Consumer và probe thread-safe

Tạo `src/main/java/example/testing/ProcessedOrderProbe.java`:

```java
package example.testing;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ProcessedOrderProbe {
    private final Set<String> completed =
            ConcurrentHashMap.newKeySet();

    @RabbitListener(queues = AsyncQueueConfig.QUEUE)
    public void consume(String eventId) {
        // Demo: vị trí hoàn tất logic mà test muốn quan sát.
        completed.add(eventId);
    }

    public boolean hasCompleted(String eventId) {
        return completed.contains(eventId);
    }
}
```

`ConcurrentHashMap.newKeySet()` giúp thread test nhìn thấy trạng thái do listener thread ghi một cách an toàn. Nhưng probe này **chỉ chứng minh handler đã đi tới điểm ghi nhận**, không chứng minh DB transaction đã commit hoặc ACK đã đến broker. Trong ứng dụng thật, hãy query DB hoặc trạng thái nghiệp vụ tương ứng.

### 4.4. Test chờ đúng ID

Tạo `src/test/java/example/testing/OrderAsyncIntegrationTest.java`:

```java
package example.testing;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Testcontainers
@SpringBootTest(classes = AsyncTestApplication.class)
class OrderAsyncIntegrationTest {

    @Container
    static final RabbitMQContainer rabbit = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"));

    @DynamicPropertySource
    static void configureRabbit(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    ProcessedOrderProbe probe;

    @Test
    void shouldEventuallyProcessMessage() {
        String eventId = UUID.randomUUID().toString();

        rabbitTemplate.convertAndSend(
                "", AsyncQueueConfig.QUEUE, eventId);

        await("consumer processes event " + eventId)
                .atMost(Duration.ofSeconds(10))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(probe.hasCompleted(eventId))
                                .isTrue());
    }
}
```

`@DynamicPropertySource` lấy host/mapped port thực của RabbitMQ container, không gắn cứng `localhost:5672`. Testcontainers quản lý khởi động container; Spring AMQP tạo connection và listener; Awaitility đợi đúng event ID. Không cần `Thread.sleep` trước lần assertion.

**Điều được chứng minh:** listener đã ghi nhận ID vào probe. Để kiểm tra kết quả bền vững, thay probe bằng một truy vấn database đã commit. Cũng không nên xem test này là bằng chứng publisher confirm đã bật hoặc consumer ACK đã đến broker.

## 5. Nâng assertion lên kết quả nghiệp vụ thật

Ví dụ ứng dụng có bảng `ProcessedEvent` chứa `eventId` và `status`. Một integration test có thể dùng:

```java
String eventId = UUID.randomUUID().toString();
publishOrderEvent(eventId);

await().atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            ProcessedEvent item = repository.findByEventId(eventId)
                    .orElseThrow();
            assertThat(item.getStatus()).isEqualTo("PROCESSED");
        });
```

Đây là snippet tích hợp vào code ứng dụng, cần repository/publisher/class riêng, không phải file độc lập trong ví dụ phía trên. Phép đọc này phản ánh trạng thái cuối **nếu transaction của consumer đã commit**.

### Bẫy `@Transactional` trong Spring test

Một test method `@Transactional` có thể chuẩn bị fixture nhưng chưa commit. Listener chạy trên thread và transaction khác, vì vậy **không nhìn thấy fixture chưa commit**. Dù tăng `sleep` bao lâu, isolation vẫn có thể khiến consumer không tìm thấy record.

Hãy commit fixture trước publish hoặc dùng `TransactionTemplate`/test transaction với ranh giới rõ ràng. Query trạng thái cuối từ một transaction phù hợp, tránh đọc nhầm entity đã cache trong persistence context của test. Ngoài ra, một probe cập nhật ngay trong listener có thể xảy ra **trước commit**, nên không dùng nó thay cho DB assertion.

### Isolation giữa các test

- Tạo `eventId` hoặc `workflowId` khác nhau cho mỗi ca.
- Kiểm tra theo ID, không chỉ đếm tổng số message/record.
- Cô lập broker/vhost/queue, đặc biệt khi thay đổi topology hoặc chạy song song.
- Không để consumer khác tranh lấy message từ cùng queue test.
- Dọn fixture, pending future và test resources có kiểm soát; không xóa dữ liệu của test khác.

## 6. Điều khiển race bằng latch, không phải đoán thời điểm

Đôi khi test cần dừng consumer ở một giai đoạn để quan sát trạng thái `in-flight`. Với một fake dependency được inject vào handler, có thể dùng hai latch:

```java
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

void simulatedSlowDependency() throws InterruptedException {
    entered.countDown();
    if (!release.await(10, TimeUnit.SECONDS)) {
        throw new IllegalStateException("test gate timeout");
    }
}

// Phần test (các hàm publish/assert do ứng dụng cung cấp):
publishEvent(eventId);
assertThat(entered.await(5, TimeUnit.SECONDS)).isTrue();
try {
    assertInFlightState(eventId);
} finally {
    release.countDown();
}
```

Mỗi phép chờ đều có timeout, và `finally` bảo đảm giải phóng thread dù assertion thất bại. Đây là cơ chế **test-only**; không giữ listener production chờ latch vô hạn. Nếu kết quả nằm ngoài JVM, Awaitility query DB/API thường phù hợp hơn.

## 7. Chờ confirm, RPC và DLQ theo đúng tín hiệu

### 7.1. Correlated publisher confirms

Với Spring Boot cấu hình `spring.rabbitmq.publisher-confirm-type: correlated` và template phù hợp, chờ future của **một publish cụ thể**:

```java
CorrelationData data =
        new CorrelationData(UUID.randomUUID().toString());

rabbitTemplate.convertAndSend(
        "orders.events.x", "orders.created", eventId, data);

CorrelationData.Confirm confirmation =
        data.getFuture().get(10, TimeUnit.SECONDS);
assertThat(confirmation.isAck()).isTrue();
```

Import `org.springframework.amqp.rabbit.connection.CorrelationData`. Nếu timeout, publish có thể đã đến broker nhưng confirm bị mất; không mặc định gửi lại với ID nghiệp vụ mới. Broker ACK cũng không chứng minh consumer đã nhận hay xử lý thành công. Nếu yêu cầu phát hiện unroutable, bật mandatory + returns và kiểm tra `CorrelationData.getReturned()`.

### 7.2. RPC response

Một reply queue có thể có phản hồi trễ hoặc phản hồi từ request khác. Khi test request-reply, dùng `correlationId` để tìm đúng future, kiểm tra payload/schema rồi xóa pending. Không dùng `sleep` rồi đọc “bất kỳ message nào” từ reply queue. Timeout của client không hủy công việc server, nên retry phải có logical request ID để bảo vệ idempotency.

### 7.3. Retry và dead-letter queue

Test lỗi consumer cần biết **kết quả cuối**: message được xử lý thành công sau retry hữu hạn, hoặc bị reject với `requeue=false` để đi vào terminal DLQ. Có thể dùng test-only listener trên DLQ ghi nhận `messageId`/`eventId` rồi phát tín hiệu; nếu dùng API `basicGet` hoặc `RabbitTemplate.receive`, hãy nhớ đó là thao tác **tiêu thụ**, có thể thay đổi trạng thái queue.

Số lần Spring Retry gọi handler trong một delivery **không bằng** số lần broker redelivery hoặc `x-death`; test không nên đồng nhất chúng. Một poison message bị requeue mãi có thể làm test “thấy lỗi” nhưng chưa chứng minh hệ thống có điểm dừng.

## 8. Timeout, polling và kiểm thử phủ định

| Tham số | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| `atMost(10s)` | Deadline tổng cho điều kiện. | Phải hữu hạn và tính đến retry/backoff dự kiến. |
| `pollInterval(100ms)` | Tần suất thăm dò. | Đừng tạo tải DB/broker quá lớn. |
| `pollDelay(...)` | Chờ trước poll đầu tiên nếu thực sự cần. | Không bắt buộc dùng; có thể kiểm tra ngay. |
| `during(...)` | Điều kiện liên tục đúng trong cửa sổ. | Không chứng minh “không bao giờ”. |
| `latch.await(timeout)` | Chờ signal nội bộ. | Signal phải tương ứng điểm hoàn tất. |
| `future.get(timeout)` | Chờ một kết quả đã định danh. | Dọn pending sau timeout. |

Nếu retry ba lần với backoff 500 ms rồi 1 giây, riêng backoff đã 1,5 giây, chưa tính xử lý hoặc broker. Đặt `atMost(1s)` sẽ không thể chờ kết quả sau cả chuỗi retry. Nhưng tăng mọi timeout lên 5 phút có thể che các sự cố hiệu năng thật.

**Kiểm thử phủ định:** `hasDuplicate(eventId) == false` tại một thời điểm không chứng minh duplicate sẽ không xuất hiện sau đó. Có thể dùng một khoảng quan sát:

```java
await().during(Duration.ofSeconds(1))
        .atMost(Duration.ofSeconds(3))
        .untilAsserted(() ->
                assertThat(repository.hasDuplicate(eventId)).isFalse());
```

Đây chỉ là kiểm tra trong cửa sổ 1 giây. Với side effect nghiêm trọng, cần unique constraint/idempotency và fault injection để kiểm chứng cơ chế chống trùng, chứ không chỉ dựa vào việc “chưa thấy duplicate”.

## 9. Chẩn đoán khi điều kiện không đạt

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Có log listener nhưng Awaitility timeout | Log ở đầu method; handler lỗi hoặc DB chưa commit. | Chờ trạng thái cuối, xem lỗi và transaction. |
| Chỉ flaky trên CI | Container readiness, resource contention, DB lock, network. | Tách thời gian khởi động khỏi thời gian xử lý và thu logs. |
| Nhầm dữ liệu test cũ | Dùng ID cố định hoặc consumer tranh queue. | ID riêng, cô lập topology và dữ liệu. |
| `@Transactional` test timeout | Consumer không thấy dữ liệu chưa commit. | Commit fixture rồi mới publish. |
| Queue `ready=0` mà business chưa xong | `unacked`, DLQ, routing lỗi, consumer khác. | Xem binding, ready/unacked, listener logs. |
| Broker ACK nhưng test chưa hoàn tất | Confirm không phải consumer ACK hay DB commit. | Kiểm tra từng lớp xác nhận riêng. |
| Latch không được signal | Đăng ký muộn, correlation sai, code không tới callback. | Đăng ký trước publish; trace ID. |
| DLQ không có message | Chưa retry xong, requeue, DLX/binding sai. | Kiểm tra recoverer, topology, broker logs. |

Thêm tên điều kiện để thông báo fail có bối cảnh:

```java
await("processed eventId=" + eventId)
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(repository.isProcessed(eventId)).isTrue());
```

Khi test fail, ghi lại `eventId`/`workflowId`, queue/routing key, listener exception, số lần retry, DB transaction và metric broker như `messages_ready`/`messages_unacknowledged`. Không log password hoặc payload chứa dữ liệu nhạy cảm.

## 10. Ma trận thực hành

| Ca | Thao tác | Điều kiện chờ |
| --- | --- | --- |
| **T1 — Thành công** | Publish event ID mới. | Probe/DB đúng ID chuyển sang hoàn tất. |
| **T2 — Consumer chậm** | Chặn fake dependency bằng latch. | Chờ đã vào handler, giải phóng, chờ kết quả. |
| **T3 — Retry tạm thời** | Handler lỗi hai lần rồi thành công. | Chờ state cuối và đếm attempts nếu cần. |
| **T4 — Poison message** | Handler luôn lỗi, reject không requeue. | Chờ đúng message ở terminal DLQ. |
| **T5 — Publisher confirm** | Publish với `CorrelationData`. | Future trả ACK/NACK cho đúng attempt. |
| **T6 — RPC** | Gửi request có `correlationId`. | Chờ response có đúng correlation/payload. |
| **T7 — Redelivery** | Ngắt consumer trên broker test. | Chờ kết quả phục hồi, kiểm tra idempotency. |
| **T8 — Parallel tests** | Nhiều event ID khác nhau. | Mỗi test xác nhận đúng event của mình. |
| **T9 — Routing sai** | Gửi routing key không khớp. | Quan sát publisher return khi bật mandatory. |
| **T10 — Transaction** | Chuẩn bị DB fixture đã commit. | Consumer thấy fixture, kết quả được commit. |

Checklist:

- [ ] Test có điều kiện nghiệp vụ quan sát được, không chỉ khoảng chờ cố định.
- [ ] Mọi phép đợi có timeout hữu hạn và thông báo fail rõ.
- [ ] Không dùng `Thread.sleep` làm dấu hiệu thành công.
- [ ] Probe được cập nhật sau công việc cần chứng minh; DB commit có assertion riêng.
- [ ] Mỗi test dùng ID riêng; tránh một queue có competing consumers ngoài ý muốn.
- [ ] Callback, latch hoặc future đăng ký trước publish.
- [ ] Tách readiness của broker/container khỏi điều kiện business.
- [ ] Không nhầm broker publisher confirm, consumer ACK và kết quả nghiệp vụ.
- [ ] Retry/DLX/DLQ có điểm kết thúc; dọn test resources sau khi hoàn tất.

## 11. Câu hỏi tự kiểm tra

1. Vì sao `Thread.sleep(2000)` vừa có thể làm test chậm vừa khiến test flaky?
2. Awaitility có phải luôn chờ hết `atMost(10s)` không? Khi nào nó dừng?
3. Khi nào dùng `CountDownLatch` tốt hơn Awaitility polling?
4. Listener cập nhật `completed=true` trước DB commit: test có thể kết luận đã lưu dữ liệu thành công không?
5. Vì sao `messages_ready=0` không chứng minh consumer xử lý xong?
6. Tại sao phải dùng `correlationId` riêng khi kiểm thử nhiều RPC đồng thời?
7. `@Transactional` trên test method có thể làm listener không thấy fixture vì sao?
8. Khi producer được publisher confirm ACK, còn bước nào cần test nếu yêu cầu consumer hoàn thành nghiệp vụ?
9. Có thể dùng `x-death` để đếm số lần Spring Retry gọi handler trong cùng delivery không?
10. Kiểm tra “không có duplicate trong 1 giây” có chứng minh exactly-once không? Cần cơ chế nào mạnh hơn?

**Bài tập:** thay `ProcessedOrderProbe` bằng repository lưu `ProcessedEvent(eventId, status)`. Viết ba test: event thành công, lỗi tạm thời được retry rồi thành công, và lỗi vĩnh viễn đi vào terminal DLQ. Với mỗi test, chỉ rõ điều kiện chờ, timeout, event ID, điểm commit, số attempts và cách tránh dùng `sleep` cố định.

**Tiêu chí hoàn thành:** người học viết được integration test RabbitMQ/Spring AMQP bằng Awaitility hoặc tín hiệu đồng bộ có timeout, xác định đúng kết quả cuối thay vì dựa trên thời gian chờ, và chẩn đoán được flakiness từ consumer, queue, transaction, retry hoặc CI.
