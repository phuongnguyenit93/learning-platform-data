# Giả lập mất mạng, dừng consumer và khởi động lại broker

## Mục tiêu học tập

Trong một hệ thống RabbitMQ ổn định, publisher gửi sự kiện qua exchange, broker định tuyến vào queue và consumer xử lý rồi ACK. Nhưng khi hệ thống gặp lỗi mạng, consumer dừng đột ngột hoặc broker khởi động lại, **message nào còn trong queue, message nào được phát lại, và publish nào có kết quả chưa chắc chắn?** Những câu hỏi này không thể được kiểm chứng đầy đủ chỉ bằng mock `RabbitTemplate` hoặc gọi `basicAck` trong unit test.

Bài thuộc chương **Kiểm thử** của module RabbitMQ, hướng dẫn kiểm thử sự cố có kiểm soát bằng **Java, Spring Boot, Testcontainers và Toxiproxy**. Nội dung nối kết topology (exchange, queue, binding), publisher confirms, consumer acknowledgements, retry, dead-letter, queue bền vững, giới hạn tải và vận hành khi một thành phần tạm ngừng hoạt động.

Kết thúc bài, bạn có thể:

1. Phân biệt **mất mạng phía ứng dụng**, **dừng listener có kiểm soát**, **consumer crash**, **dừng ứng dụng RabbitMQ** và **tạo lại container**.
2. Dựng RabbitMQ test broker bằng Testcontainers và chạy test Java/JUnit 5 trên cổng động.
3. Chủ động `stop()` / `start()` một `@RabbitListener` thông qua `RabbitListenerEndpointRegistry`.
4. Chứng minh delivery **chưa ACK** có thể được redeliver sau khi channel/connection đóng.
5. Dùng Toxiproxy tạo gián đoạn đường TCP và kiểm tra ứng dụng phục hồi kết nối, không nhầm timeout với message đã mất.
6. Dùng `rabbitmqctl stop_app` / `start_app` để kiểm thử khởi động lại ứng dụng RabbitMQ **trong cùng container**, xác nhận message persistent đã được broker confirm trước đó.
7. Viết test có deadline, cleanup, idempotency và dữ liệu độc lập để chạy ổn định trong CI.

> **Phạm vi:** RabbitMQ **AMQP 0-9-1**, Java Client và Spring AMQP. Trên Spring Boot 3.x/4.0–4.1, dùng `spring-boot-starter-amqp`; từ Spring Boot 4.2, dùng `spring-boot-starter-rabbitmq` cho `RabbitTemplate` / `@RabbitListener` classic. Những phép thử một node không chứng minh được failover của cụm quorum nhiều node.

## 1. Phân loại các sự cố trước khi viết test

| Phép thử | Điều bị ảnh hưởng | Điều cần quan sát | Không được suy diễn |
| --- | --- | --- | --- |
| Chặn đường TCP client ↔ RabbitMQ | Publisher/consumer mất kết nối hoặc I/O đình trệ | Timeout, shutdown/recovery, confirm chưa nhận, redelivery | Timeout nghĩa là broker chắc chắn chưa nhận message |
| `RabbitListenerEndpointRegistry` dừng một listener | Ngừng tiêu thụ từ **một container listener** | Consumer count giảm, backlog tăng, tiếp tục sau `start()` | Dừng có kiểm soát giống process crash |
| Channel đóng khi còn delivery unacked | Broker không còn consumer/channel sở hữu delivery | Message có thể quay về queue và được giao lại | Redelivery đồng nghĩa nghiệp vụ chưa commit |
| `rabbitmqctl stop_app` → `start_app` | Ứng dụng RabbitMQ dừng/khởi động trong **cùng Erlang VM và container** | Mất kết nối, reconnect, dữ liệu durable/persistent | Đã kiểm tra full Docker container recreation/volume disaster |
| Docker container bị xóa/tạo lại | Process, filesystem, network identity có thể thay | Tính đúng đắn của provisioning/volume, khởi tạo topology | Dữ liệu tự động tồn tại nếu không giữ volume |
| Dừng một node trong cluster | Khả năng bầu leader/quorum và định tuyến tới node khác | Replication, availability, reconnect | Một broker Testcontainer đơn node đủ để chứng minh HA |

Sơ đồ luồng tình huống:

```mermaid
flowchart TD
    P["Publisher<br/>eventId=E1001"] --> X{{"Exchange"}}
    X --> Q[("Durable queue")]
    Q --> C["Consumer / @RabbitListener"]
    C --> DB[("Database")]
    C -.->|"basic.ack sau commit"| Q
    N["Lỗi mạng"] -.-> P
    N -.-> C
    S["Stop listener / crash"] -.-> C
    R["Stop/start broker app"] -.-> X
    R -.-> Q
```

**Nguyên tắc an toàn dữ liệu:** broker có thể **redeliver** những delivery chưa ACK khi channel/connection đóng. Nếu publisher mất kết nối trước confirm, kết quả publish có thể **UNKNOWN** vì broker đã nhận nhưng confirm chưa tới publisher. Bởi vậy kiểm thử phải có **event ID**, **publisher confirms** và **consumer idempotency**, không chỉ kiểm tra số message còn lại.

## 2. Chuẩn bị môi trường Testcontainers và dependency

Yêu cầu:

- JDK phù hợp với Spring Boot, Maven hoặc Gradle, JUnit Jupiter.
- Docker Engine hoặc container runtime được Testcontainers hỗ trợ, với quyền truy cập từ tiến trình test và CI.
- Khả năng pull image RabbitMQ/Toxiproxy từ registry được phép.
- Dùng **host và mapped AMQP port** do Testcontainers trả về; không hardcode `localhost:5672`.

Ví dụ dưới đây minh họa **Spring Boot 4.2.0, Testcontainers Java 2.0.5, Java 17**. Đây là một bộ version để người học nhận biết API; dự án thật cần chọn phiên bản đã được tổ chức phê duyệt và kiểm tra compatibility.

### Maven: những dependency cần thêm

Giả sử project đã dùng `spring-boot-starter-parent` phiên bản `4.2.0`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>2.0.5</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <!-- Classic RabbitMQ AMQP 0-9-1 on Spring Boot 4.2+. -->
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
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-testcontainers</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-toxiproxy</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Chờ điều kiện trong integration test thay cho sleep cố định. -->
    <dependency>
        <groupId>org.awaitility</groupId>
        <artifactId>awaitility</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Đoạn trên là **phần cần chèn vào một POM hợp lệ**, không phải cả `pom.xml`. Nếu Spring Boot BOM đã quản lý đúng Testcontainers version mà dự án chọn, có thể dùng BOM đó; hãy kiểm tra dependency tree. **Không trộn module 1.x với 2.x**:

| Testcontainers 1.x | Testcontainers 2.x |
| --- | --- |
| `org.testcontainers:rabbitmq` | `org.testcontainers:testcontainers-rabbitmq` |
| `org.testcontainers:toxiproxy` | `org.testcontainers:testcontainers-toxiproxy` |
| `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |
| `org.testcontainers.containers.RabbitMQContainer` | `org.testcontainers.rabbitmq.RabbitMQContainer` |
| `org.testcontainers.containers.ToxiproxyContainer` | `org.testcontainers.toxiproxy.ToxiproxyContainer` |

Spring Boot 3.x/4.0–4.1 sử dụng `spring-boot-starter-amqp` cho RabbitMQ AMQP 0-9-1. Các import Testcontainers phải theo **version Testcontainers thực tế được resolve**, không theo version Spring Boot đoán từ tên starter.

### Cấu hình Gradle tương đương

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'

    testImplementation platform(
        'org.testcontainers:testcontainers-bom:2.0.5')
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'
    testImplementation 'org.testcontainers:testcontainers-rabbitmq'
    testImplementation 'org.testcontainers:testcontainers-toxiproxy'
    testImplementation 'org.awaitility:awaitility'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Cấu hình `plugins` của Gradle phải sử dụng Spring Boot plugin tương thích; đoạn trích chỉ tập trung dependencies. Khi dùng Spring Boot dependency-management plugin, cần tránh BOM Testcontainers khác version cạnh tranh không chủ đích. Xác minh:

```bash
./mvnw dependency:tree -Dincludes=org.testcontainers
./gradlew dependencyInsight --dependency testcontainers-rabbitmq \
    --configuration testRuntimeClasspath
```

Chạy lệnh phù hợp với build tool của project, không cần chạy đồng thời cả Maven và Gradle. Trên Windows PowerShell, wrapper thường là `.\mvnw.cmd` hoặc `.\gradlew.bat`.

## 3. Chuẩn chung cho một bài test lỗi

Mỗi test nên định nghĩa:

1. **Điểm bắt đầu:** topology tồn tại, queue sạch, kết nối đã sẵn sàng và consumer thuộc đúng test.
2. **Dữ liệu duy nhất:** `eventId` ổn định, queue/test namespace riêng hoặc purge có chủ đích.
3. **Fault injection:** stop listener, đóng channel, chặn proxy hoặc stop_app; xác định **thời điểm** tạo lỗi.
4. **Quan sát:** queue depth, `unacked`, ACK/NACK, confirm, listener callback, DB/inbox; dùng polling có deadline.
5. **Kỳ vọng:** không mất event đã confirmed theo điều kiện bền vững; redelivery có thể xảy ra; side effect không bị lặp.
6. **Khôi phục:** `finally` mở lại proxy/listener/broker, hủy tài nguyên test và ghi log khi assertion thất bại.

Không sử dụng `Thread.sleep(5000)` làm điều kiện khẳng định thành công. Với hệ thống bất đồng bộ, cần **bounded wait** (ví dụ Awaitility hoặc `BlockingQueue.poll(timeout)`) và điều kiện kiểm tra rõ ràng. Chờ đến khi condition đúng, hoặc fail có deadline và message đủ thông tin.

### Ví dụ topology trong các bài lab

```text
Exchange:   it.failure.orders.events         (direct)
Routing:    order.created
Queue:      it.failure.orders.created.q      (durable)
Payload:    eventId=E1001, orderId=DH-1001

Producer:
  persistent message
  publisher confirm -> ACK/NACK/UNKNOWN

Consumer:
  database/inbox idempotent
  ACK sau khi commit
  khi connection mất trước ACK -> có thể redeliver
```

**Durable queue** không tự làm mọi message bền vững. Muốn kiểm thử survive restart đúng nghĩa cần xét cả **message delivery mode persistent** và **publisher confirm**, sau đó xác minh bằng consumer/broker. Không coi publisher ACK là bằng chứng consumer đã xử lý.

## 4. Test 1: Dừng và khởi động lại @RabbitListener

Đây là kiểm thử **graceful stop**, không phải crash. Trong Spring AMQP, listener khai báo bằng `@RabbitListener` được quản lý qua `RabbitListenerEndpointRegistry`; từng endpoint có `id` để truy xuất và gọi `stop()`/`start()`.

### Spring Boot integration test có listener riêng

Ví dụ trong một test source độc lập, với Testcontainers Java 2.x:

```java
package com.example.rabbit.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.UUID;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

@Testcontainers
@SpringBootTest(classes = {
        ListenerPauseTest.TestApp.class,
        ListenerPauseTest.TestBeans.class})
class ListenerPauseTest {
    static final String QUEUE = "it.failure.listener.q";

    @Container
    @ServiceConnection
    static final RabbitMQContainer BROKER =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableRabbit
    static class TestApp {
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestBeans {
        @Bean
        Queue pauseTestQueue() {
            return QueueBuilder.durable(QUEUE).build();
        }

        @Bean
        ProbeListener probeListener() {
            return new ProbeListener();
        }
    }

    static class ProbeListener {
        private final BlockingQueue<String> seen =
                new LinkedBlockingQueue<>();

        @RabbitListener(
                id = "pause-test-listener",
                queues = ListenerPauseTest.QUEUE)
        public void onMessage(String payload) {
            seen.offer(payload);
        }

        String poll(long timeoutMs) throws InterruptedException {
            return seen.poll(timeoutMs, TimeUnit.MILLISECONDS);
        }
    }

    @Autowired
    RabbitTemplate template;

    @Autowired
    AmqpAdmin admin;

    @Autowired
    ProbeListener probe;

    @Autowired
    RabbitListenerEndpointRegistry registry;

    @Test
    void queuedMessageIsConsumedAfterListenerRestarts()
            throws Exception {

        // Đảm bảo queue đã tồn tại; test chỉ dùng một method.
        admin.declareQueue(QueueBuilder.durable(QUEUE).build());

        var listener = registry.getListenerContainer(
                "pause-test-listener");
        assertNotNull(listener);

        listener.stop(); // chờ graceful stop hoàn tất
        try {
            String eventId = "event-" + UUID.randomUUID();

            // Default exchange route bằng tên queue.
            template.convertAndSend("", QUEUE, eventId);

            // Trong thời gian listener dừng, probe không nhận.
            assertNull(probe.poll(300));

            // Queue giữ delivery cho đến khi có consumer trở lại.
            listener.start();
            assertEquals(eventId, probe.poll(10_000));
        }
        finally {
            // Không để listener ngừng chạy nếu assertion thất bại.
            if (!listener.isRunning()) {
                listener.start();
            }
        }
    }
}
```

**Đọc đúng kết quả:**

- Khi listener đã `stop()`, broker vẫn giữ message trong queue (nếu queue và message còn tồn tại), không có consumer từ listener này nhận thêm.
- Khi `start()`, consumer đăng ký lại và xử lý message đang chờ.
- Test kiểm chứng **khả năng pause/resume và backlog**, không chứng minh ACK/requeue khi consumer crash.

**Chú ý:** graceful stop thường cho phép listener xử lý xong các delivery đã prefetch trước khi dừng. Không nên gọi `stop()` rồi giả định mọi message unacked lập tức requeue. `forceStop=true` của một số listener container có thể thay đổi hành vi đối với những delivery prefetched, nhưng vẫn không tương đương việc kill process. <https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html>

Trong hệ thống thật có nhiều replica, dừng **một** listener không ngăn replica khác tiêu thụ từ cùng queue. Muốn chứng minh backlog không được consume, test phải đảm bảo **không có consumer khác** trên queue đó.

## 5. Test 2: Consumer nhận rồi đóng channel trước ACK

Một phép thử **redelivery** rõ hơn graceful stop là dùng RabbitMQ Java Client thuần:

1. Publish message persistent lên queue durable.
2. Consumer lấy message với `autoAck=false` nhưng **chưa gọi `basicAck`**.
3. Đóng channel nhận; broker phát hiện delivery chưa được ACK.
4. Mở channel mới, nhận lại message và ACK trên channel mới.

### JUnit 5 Testcontainers với Java Client

```java
package com.example.rabbit.testing;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

@Testcontainers
class UnackedRedeliveryTest {

    @Container
    static final RabbitMQContainer BROKER =
            new RabbitMQContainer("rabbitmq:4.1-management");

    private ConnectionFactory factory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost(BROKER.getHost());
        f.setPort(BROKER.getAmqpPort());
        f.setUsername(BROKER.getAdminUsername());
        f.setPassword(BROKER.getAdminPassword());
        return f;
    }

    @Test
    void deliveryIsRedeliveredAfterChannelClosesWithoutAck()
            throws Exception {
        String queue = "it.unacked." + UUID.randomUUID();
        String eventId = "event-5001";

        try (Connection conn = factory().newConnection()) {
            try (Channel producer = conn.createChannel()) {
                producer.queueDeclare(
                        queue, true, false, false, null);
                producer.confirmSelect();
                producer.basicPublish(
                        "", queue, true,
                        MessageProperties.PERSISTENT_TEXT_PLAIN,
                        eventId.getBytes(StandardCharsets.UTF_8));
                producer.waitForConfirmsOrDie(10_000);
            }

            // Nhận lần 1 nhưng không ACK.
            try (Channel firstConsumer = conn.createChannel()) {
                GetResponse first = firstConsumer.basicGet(queue, false);
                assertNotNull(first);
                assertEquals(
                        eventId,
                        new String(first.getBody(),
                                StandardCharsets.UTF_8));
                // Không gọi basicAck: try-with-resources đóng channel.
            }

            try (Channel secondConsumer = conn.createChannel()) {
                AtomicReference<GetResponse> redelivered =
                        new AtomicReference<>();

                // Tránh sleep cố định; chờ broker requeue delivery.
                await().atMost(Duration.ofSeconds(10))
                        .pollInterval(Duration.ofMillis(100))
                        .until(() -> {
                            GetResponse candidate =
                                    secondConsumer.basicGet(queue, false);
                            if (candidate != null) {
                                redelivered.set(candidate);
                                return true;
                            }
                            return false;
                        });

                GetResponse second = redelivered.get();
                assertNotNull(second);
                assertTrue(second.getEnvelope().isRedeliver());
                assertEquals(
                        eventId,
                        new String(second.getBody(),
                                StandardCharsets.UTF_8));

                // Delivery tag của lần 2 thuộc channel thứ 2.
                secondConsumer.basicAck(
                        second.getEnvelope().getDeliveryTag(), false);
            }
        }
    }
}
```

**Điều đã chứng minh:** một delivery chưa ACK được RabbitMQ requeue khi channel đóng và có thể được giao lại. Cờ `redelivered` thường là `true` trong kịch bản này; đây chỉ là tín hiệu của broker, **không cho biết database đã commit hay chưa**. Khi consumer xử lý cùng business event ID lần thứ hai, ứng dụng phải có **idempotency**.

**Không dùng delivery tag cũ để ACK lần nhận mới:** delivery tag thuộc **channel**. `basicAck` trên sai channel hoặc ACK hai lần có thể khiến broker đóng channel với `unknown delivery tag`.

## 6. Test 3: Giả lập mất mạng bằng Toxiproxy

Để thử riêng sự cố **network giữa client và broker**, không cần tắt RabbitMQ. Một TCP proxy được đặt ở giữa cho phép ngắt/chậm kết nối có kiểm soát.

```mermaid
flowchart LR
    J["Java/Spring client"] -->|"Mapped host:port"| P["Toxiproxy<br/>bật/tắt đường truyền"]
    P -->|"Docker network"| R[("RabbitMQ broker")]
    T["JUnit test"] -. "fault injection" .-> P
```

**Testcontainers Java 2.x** cung cấp `org.testcontainers.toxiproxy.ToxiproxyContainer`. Để tránh nhầm phiên bản, dùng artifact `org.testcontainers:testcontainers-toxiproxy` cùng BOM Testcontainers 2.x. Library `eu.rekawek.toxiproxy` cung cấp control client và `Proxy`.

### Thiết lập hai container trong cùng Docker network

```java
import eu.rekawek.toxiproxy.ToxiproxyClient;
import eu.rekawek.toxiproxy.model.Proxy;
import org.testcontainers.containers.Network;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.toxiproxy.ToxiproxyContainer;

// Mẫu setup/cleanup; đặt trong @BeforeAll/@AfterAll
// hoặc helper quản lý lifecycle riêng, không chép vào production.
Network network = Network.newNetwork();

RabbitMQContainer rabbit = new RabbitMQContainer(
        "rabbitmq:4.1-management")
        .withNetwork(network)
        .withNetworkAliases("rabbitmq-lab");

ToxiproxyContainer toxiproxy = new ToxiproxyContainer(
        "ghcr.io/shopify/toxiproxy:2.12.0")
        .withNetwork(network);

try {
    rabbit.start();
    toxiproxy.start();

    ToxiproxyClient admin = new ToxiproxyClient(
            toxiproxy.getHost(),
            toxiproxy.getControlPort());
    Proxy amqpProxy = admin.createProxy(
            "rabbitmq-amqp",
            "0.0.0.0:8666",
            "rabbitmq-lab:5672");

    String proxiedHost = toxiproxy.getHost();
    int proxiedPort = toxiproxy.getMappedPort(8666);

    // CẤU HÌNH client dùng proxiedHost/proxiedPort,
    // KHÔNG kết nối trực tiếp rabbit.getAmqpPort().

    // Sau khi client đã kết nối:
    amqpProxy.setEnabled(false); // cắt đường TCP qua proxy

    // Test quan sát timeout/disconnect/recovery...
    // (điều kiện kiểm tra có deadline riêng).

    amqpProxy.setEnabled(true);  // mở lại đường truyền
}
finally {
    toxiproxy.stop();
    rabbit.stop();
    network.close();
}
```

Đây là **đoạn minh họa setup/fault injection**, không phải một JUnit class đầy đủ. Việc tái dùng container và lỗi xảy ra sau lệnh `setEnabled(false)` phải được xử lý tại cấu trúc test riêng. Trong JUnit, đặt **lệnh mở lại proxy** ở `finally` bên trong phần test trước khi dừng container để các test sau không thừa hưởng trạng thái bị chặn.

### Điều cần kiểm chứng khi đường TCP bị cắt

1. **Consumer đang kết nối:** connection/channel có thể báo lỗi sau khi TCP bị cắt hoặc heartbeat timeout; listener container tự khôi phục khi đường truyền mở lại nếu Spring được cấu hình phù hợp.
2. **Publisher gửi trong lúc lỗi:** lời gọi có thể ném exception, bị block hoặc timeout tùy thời điểm và cấu hình socket; không giả định một kết quả cố định cho mọi lần chạy.
3. **Publisher confirm đang chờ:** nếu chưa nhận ACK, ghi trạng thái `UNKNOWN`; broker có thể đã lưu message nhưng confirm bị mất.
4. **Message unacked:** khi broker phát hiện connection cũ không còn, delivery có thể được requeue và redeliver; thử nghiệm phải chờ cả phía broker phát hiện sự cố.
5. **Sau phục hồi:** xác nhận ứng dụng xử lý được **message mới** và các event chưa hoàn tất; không suy rằng auto-recovery tự retry tất cả publish đang dở.

**Không dùng `setEnabled(false)` để chứng minh lập tức tất cả connection đã đóng:** tùy loại fault và phiên bản proxy, có thể cần thời gian để client/broker phát hiện lỗi. Để thử network blackhole hoặc latency tinh vi hơn, dùng `Toxics` (`timeout`, `latency`, `bandwidth`...) và kiểm soát thời hạn riêng. Tham khảo [Testcontainers Toxiproxy module](https://java.testcontainers.org/modules/toxiproxy/).

### Cấu hình Spring Boot để đi qua proxy

Với `@DynamicPropertySource`, không cần thay file production:

```java
@DynamicPropertySource
static void rabbitProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.rabbitmq.host", toxiproxy::getHost);
    registry.add("spring.rabbitmq.port",
            () -> toxiproxy.getMappedPort(8666));
    registry.add("spring.rabbitmq.username",
            rabbit::getAdminUsername);
    registry.add("spring.rabbitmq.password",
            rabbit::getAdminPassword);
}
```

Đoạn này **giả định** `rabbit` và `toxiproxy` là các static test fields đã tạo và proxy `8666` được thiết lập **trước khi Spring ApplicationContext kết nối**. Nếu chỉ gắn `@ServiceConnection` lên RabbitMQContainer, Spring Boot có thể đi **thẳng tới RabbitMQ**, bỏ qua Toxiproxy, khiến việc ngắt proxy không có tác dụng. Với test network fault, phải xác minh thực tế endpoint mà client dùng là **proxied endpoint**.

**Không thử network fault với broker production**. Toxiproxy chỉ phục vụ một đường kết nối được kiểm soát trong test; các trường hợp partition cluster nhiều node cần môi trường chuyên biệt.

## 7. Test 4: Dừng rồi khởi động ứng dụng RabbitMQ trong cùng container

Để mô phỏng broker tạm thời không phục vụ AMQP mà vẫn **giữ data directory và container**, dùng:

```bash
rabbitmqctl stop_app
rabbitmqctl start_app
```

Theo tài liệu RabbitMQ:

- `stop_app` dừng **RabbitMQ application**, giữ Erlang VM chạy.
- `start_app` khởi động lại RabbitMQ application.
- `stop` hoặc `shutdown` lại có thể kết thúc cả Erlang node, vì vậy **không thay chúng cho `stop_app`** trong test muốn chạy `start_app` bằng `execInContainer` sau đó.

### Bài test kiểm chứng message persistent đã được confirm

```java
package com.example.rabbit.testing;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

@Testcontainers
class BrokerApplicationRestartTest {
    @Container
    static final RabbitMQContainer BROKER =
            new RabbitMQContainer("rabbitmq:4.1-management");

    private ConnectionFactory factory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost(BROKER.getHost());
        f.setPort(BROKER.getAmqpPort());
        f.setUsername(BROKER.getAdminUsername());
        f.setPassword(BROKER.getAdminPassword());
        f.setConnectionTimeout(3_000);
        return f;
    }

    @Test
    void confirmedPersistentMessageSurvivesApplicationRestart()
            throws Exception {
        String queue = "it.restart." + UUID.randomUUID();
        String eventId = "event-R-42";

        try (Connection conn = factory().newConnection();
             Channel ch = conn.createChannel()) {
            ch.queueDeclare(queue, true, false, false, null);
            ch.confirmSelect();
            ch.basicPublish(
                    "", queue, true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    eventId.getBytes(StandardCharsets.UTF_8));
            ch.waitForConfirmsOrDie(10_000);
        }

        org.testcontainers.containers.Container.ExecResult stopped =
                BROKER.execInContainer("rabbitmqctl", "stop_app");
        assertEquals(0, stopped.getExitCode(), stopped.getStderr());

        try {
            // Broker đang không phục vụ AMQP; không publish thêm
            // trên đường nối cũ rồi suy diễn kết quả đã thành công.
        }
        finally {
            org.testcontainers.containers.Container.ExecResult started =
                    BROKER.execInContainer("rabbitmqctl", "start_app");
            assertEquals(0, started.getExitCode(), started.getStderr());
        }

        await().atMost(Duration.ofSeconds(45))
                .pollInterval(Duration.ofMillis(500))
                .until(() -> {
                    try (Connection c = factory().newConnection()) {
                        return c.isOpen();
                    }
                    catch (Exception notReadyYet) {
                        return false;
                    }
                });

        try (Connection conn = factory().newConnection();
             Channel ch = conn.createChannel()) {
            // Không declare lại queue để che giấu mất topology.
            GetResponse received = ch.basicGet(queue, false);
            assertNotNull(received,
                    "Message đã confirm phải còn sau stop/start_app");
            assertEquals(
                    eventId,
                    new String(received.getBody(),
                            StandardCharsets.UTF_8));
            ch.basicAck(
                    received.getEnvelope().getDeliveryTag(), false);
        }
    }
}
```

**Chú ý khi copy ví dụ:** `org.testcontainers.junit.jupiter.Container` là annotation quản lý lifecycle trong JUnit, còn `org.testcontainers.containers.Container` là **interface** chứa `ExecResult`. Đoạn Java trên cố ý dùng tên đầy đủ `org.testcontainers.containers.Container.ExecResult` để tránh xung đột khi import hai kiểu cùng tên. Không cần import interface đó nếu chỉ sử dụng `ExecResult` theo tên đầy đủ.

**Phân biệt các mức thử nghiệm:**

- Bài test này **dừng và khởi động ứng dụng RabbitMQ bên trong cùng container**; nó xác minh behavior qua một đợt broker app outage. Nó **không** thử việc thay container/volume hoặc node identity mới.
- `rabbit.stop(); rabbit.start();` trong Testcontainers có thể tạo lại Docker container và volume/cấu hình khác. **Không coi việc mất dữ liệu trong container mới là lỗi độ bền RabbitMQ**, trừ khi test có chủ đích gắn persistent volume với cùng node identity và quy trình phục hồi.
- Message durable/persistent đã được confirm trước lỗi là điều kiện phù hợp để thử survive restart. Message **chưa confirm** vẫn cần được publisher coi là chưa chắc chắn.
- Nếu muốn kiểm thử full process crash/reschedule hoặc failover cụm, cần test hạ tầng riêng với persistent storage, các node và readiness phù hợp.

### Kiểm tra broker đã sẵn sàng sau khi restart

Chỉ thấy container `isRunning()` không đủ: Erlang VM có thể đang chạy nhưng RabbitMQ application chưa phục vụ kết nối. Phép thử nên chờ bằng cách **mở một AMQP connection mới và xác nhận thành công** như ví dụ, hoặc dùng health check sẵn có.

## 8. Đo redelivery và độ tin cậy bằng idempotency

Giả sử consumer xử lý `OrderCreated(eventId=E1001)`, ghi database thành công nhưng kết nối chết trước ACK. Sau recovery, RabbitMQ có thể gửi lại **cùng event ID** với **delivery tag mới**.

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ
    participant L as Billing Listener
    participant DB as Billing DB + Inbox
    R->>L: Deliver eventId=E1001 / tag=5
    L->>DB: Commit invoice và inbox(E1001)
    L--xR: ACK bị mất do disconnect
    R->>L: Redelivery E1001 / tag=1 trên channel mới
    L->>DB: Đã có inbox(E1001), không tạo hóa đơn mới
    L->>R: ACK tag=1
```

**Một mô hình dữ liệu có thể kiểm thử**:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(150) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE invoices (
    invoice_id VARCHAR(150) PRIMARY KEY,
    event_id VARCHAR(150) NOT NULL UNIQUE,
    order_id VARCHAR(150) NOT NULL
);
```

Trong **cùng DB transaction**, claim `eventId` bằng unique constraint và tạo invoice nếu chưa xử lý; nếu đã tồn tại, xem delivery là trùng và ACK an toàn. Không dùng `SELECT` rồi `INSERT` tách biệt mà thiếu unique constraint, vì hai consumer có thể đồng thời đọc “chưa có”.

| Tình huống | Điều test cần assert | Không được dùng làm bằng chứng |
| --- | --- | --- |
| Consumer nhận và ACK bình thường | Invoices có một record, queue không còn delivery | Chỉ một dòng log `received` |
| Consumer đã DB commit nhưng ACK chưa tới | Invoices vẫn một record sau redelivery | `redelivered=true` tự bảo đảm DB trạng thái gì |
| Publisher confirm thất lạc | Event có thể được gửi lại, consumer không tạo duplicate | Publisher timeout nghĩa là publish thất bại chắc chắn |
| Replay sau restart | Từng eventId được xử lý tối đa một lần về **side effect** | Tổng số delivery RabbitMQ đúng bằng số event |

Với consumer dùng `@RabbitListener`, đừng ACK trước DB commit. Nếu dùng Spring `AcknowledgeMode.AUTO`, container xác nhận theo kết quả listener; nếu dùng `MANUAL`, ứng dụng phải ACK/NACK bằng **đúng delivery tag/channel** sau khi xử lý. Test cần xác định chính xác mô hình acknowledgement đang áp dụng.

## 9. Kiểm thử publisher confirms khi mất kết nối

Nếu producer gửi `E1002` rồi đường TCP bị cắt trước khi nhận confirm:

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: basic.publish(E1002)
    R->>R: Có thể đã ghi persistent message
    R--xP: confirm ACK thất lạc khi lỗi mạng
    Note over P: Hết deadline: UNKNOWN
    P->>P: Giữ eventId trong outbox
    P->>R: Retry E1002 sau recovery
    Note over R: Có thể có hai delivery vật lý
```

Ở Spring Boot, cần cấu hình:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Tạo một `CorrelationData` **riêng cho mỗi attempt**, chờ `getFuture()` với deadline, xem `getReturn()` nếu confirm ACK, đồng thời ghi `eventId` bền vững trong outbox. Trong test inject lỗi:

1. Gửi một event trong lúc kết nối đang hoạt động.
2. Ngắt đường truyền bằng Toxiproxy tại cửa sổ trước confirm (khó điều khiển chính xác trong test đơn giản; có thể lặp dưới điều kiện latency được kiểm soát).
3. Nếu không nhận confirm trước deadline, đánh dấu `UNKNOWN`; **không xóa bản ghi outbox**.
4. Sau recovery, retry cùng `eventId` với `attemptId` mới.
5. Assert logic consumer idempotent không tạo side effect hai lần dù RabbitMQ có thể giao trùng.

**Không viết một test flaky đòi “phải mất đúng ACK” trong mọi lần chạy.** Lỗi mạng ở mức socket có nhiều race condition. Muốn test deterministically “confirm bị mất” cho state machine publisher, dùng một **stub/fake confirm future** trong unit test; dành broker integration test cho các property thực tế như reconnect, routing, returns và recovery sau lỗi.

## 10. Ma trận kiểm thử lỗi cần có trong dự án

| Sự cố | Cách đưa lỗi vào | Kỳ vọng phù hợp | Kiểm tra thêm |
| --- | --- | --- | --- |
| Listener dừng có kiểm soát | `registry.getListenerContainer(id).stop()` | Message mới được lưu trong queue; listener nhận sau `start()` | Không còn consumer khác; queue depth |
| Channel đóng khi unacked | `basicGet(..., false)` rồi `channel.close()` | Message redeliver ở channel khác | Tag mới, ACK đúng channel |
| Process consumer chết giữa DB và ACK | Kill process thử nghiệm hoặc mô phỏng ở tầng service | Có thể redelivery và duplicate physical delivery | DB inbox/unique event ID |
| Client mất TCP | Toxiproxy disable proxy/timeout toxic | Connection lỗi, phục hồi sau mở lại | Recovery latency, unacked, in-flight |
| Publisher confirm mất | Cắt đường truyền lúc publish hoặc fake confirm | Timeout **UNKNOWN**, event còn trong outbox | Retry cùng event ID |
| Broker app ngừng rồi bật | `stop_app`/`start_app` | Client reconnect; message persistent confirmed còn nếu broker data được giữ | Health check, topology, consumer |
| Container bị xóa/tạo lại | Testcontainer lifecycle có volume cấu hình riêng | Phụ thuộc storage/provisioning của test | Node identity và persistence |
| Quorum queue mất leader | Cluster test nhiều node, dừng leader | Chỉ còn phục vụ khi đủ majority/leader có thể được bầu | Không kết luận từ một RabbitMQContainer |
| Queue không có DLX nhưng NACK false | `basicNack(tag, false, false)` | Message có thể bị loại, không tự sang DLQ | Cấu hình DLX, routing, alerts |
| Retry liên tục khi broker lỗi | Worker cố gửi lại không backoff | Nguy cơ tăng tải và nhiều bản trùng | Backoff, jitter, rate limit, circuit breaker |

### Metric và log cần thu thập

- Số lần mất kết nối, thời gian reconnect/recovery, heartbeat timeout.
- Số message `ready`, `unacked`, publish/confirm/return rates, nack, redelivery.
- Độ trễ publisher confirms, số outbox record `UNKNOWN` và tuổi lâu nhất.
- Consumer processing latency, số lần nhận duplicate business event ID và tỷ lệ DLQ.
- Queue depth trước/sau listener stop, broker restart và thời gian drain backlog.

Log nên gắn `eventId`, `attemptId`, tên queue/exchange, timestamp, loại fault, trạng thái confirm và kết quả xử lý. Không đưa payload nhạy cảm vào logs và không dùng event ID làm **metric label** gây cardinality quá cao.

## 11. Nguyên tắc tránh kiểm thử flaky trong CI

1. **Tạo queue/tên event riêng:** dùng `UUID` hoặc namespace per test. Không purge queue có consumer test khác đang chạy.
2. **Giữ lifecycle nhất quán:** Testcontainers `@Container static` chia sẻ container trong một test class; Spring ApplicationContext cache có thể sống lâu hơn container nếu cấu hình không thống nhất.
3. **Không trộn host/port trực tiếp và qua Toxiproxy:** mọi connection của ứng dụng đang kiểm thử fault phải đi qua **một proxy đã cấu hình**.
4. **Wait bằng điều kiện:** kiểm tra AMQP connection mới thành công, event xuất hiện trong queue hoặc probe nhận event; đừng dựa vào một lệnh `sleep` duy nhất.
5. **Có timeout tối đa:** nếu broker không phục hồi, test fail với thông tin chẩn đoán thay vì treo vô hạn.
6. **Khôi phục trong `finally`:** bật lại proxy và start listener/broker để giảm ảnh hưởng đến test khác.
7. **Không chạy song song phép thử thay đổi cùng broker:** `stop_app` ảnh hưởng tất cả client trong container; phải cách ly container hoặc chạy tuần tự.
8. **Giới hạn fault injection:** chỉ bật network fault/broker outage ở môi trường Testcontainers/lab riêng. Không chạy lệnh `stop_app` trên broker production.
9. **Thu test artifacts:** broker logs, test reports, thời điểm fault, snapshot queue metrics và trạng thái recovery.
10. **Tách cấp kiểm thử:** test logic state machine/UNKNOWN bằng fake deterministic; test tích hợp broker dùng faults thật nhưng chấp nhận outcome nondeterministic trong phạm vi đã định nghĩa.

### Chạy integration test

```bash
# Maven: những class đặt hậu tố Test.java (Surefire mặc định)
./mvnw test
./mvnw -Dtest=ListenerPauseTest test
./mvnw -Dtest=UnackedRedeliveryTest test
./mvnw -Dtest=BrokerApplicationRestartTest test

# Gradle: nếu project dùng Gradle thay Maven
./gradlew test --tests '*ListenerPauseTest'
```

Trên Windows PowerShell, dùng `.\mvnw.cmd` và `.\gradlew.bat`. Testcontainers cần Docker/container runtime hoạt động; không cần dùng RabbitMQ broker bên ngoài đang chạy ở port cố định.

## 12. Bài tập thực hành

**Bài 1 — Dừng listener:** chạy test `ListenerPauseTest`, ghi lại `consumer count` và số message `ready` khi listener dừng, sau đó kiểm tra event được tiêu thụ khi start lại.

**Bài 2 — Unacked redelivery:** chạy `UnackedRedeliveryTest`, xem tag của lần giao đầu và lần giao sau; giải thích vì sao không được ACK tag cũ trên channel mới.

**Bài 3 — Đường TCP gián đoạn:** đặt Toxiproxy giữa Java Client và RabbitMQ; ngắt proxy, ghi nhận lỗi hoặc timeout, mở lại và kiểm tra connection mới có thể publish/consume.

**Bài 4 — Latency/toxics:** thêm latency và jitter ở Toxiproxy rồi đo độ trễ publisher confirm; chứng minh timeout cần chọn theo SLA và không đồng nghĩa message bị mất.

**Bài 5 — Broker app restart:** chạy test `BrokerApplicationRestartTest`, xác minh broker application dừng, start và message persistent confirmed còn tồn tại.

**Bài 6 — Container recreation:** dùng test container riêng có/không có volume bền vững để phân biệt dữ liệu mất vì lifecycle test với dữ liệu mất vì RabbitMQ; không được coi đây là thử nghiệm thay thế cluster failover.

**Bài 7 — Crash sau DB commit:** thêm DB lab và inbox `eventId` unique, mô phỏng consumer mất kết nối trước ACK, xác minh side effect vẫn chỉ xuất hiện một lần sau redelivery.

**Bài 8 — Confirms UNKNOWN:** tạo unit test với fake confirm future hết hạn, xác minh event còn trong outbox; integration test cắt mạng để ghi nhận các outcome thực tế mà không assert một race outcome duy nhất.

**Bài 9 — DLQ:** tạo queue có dead-letter exchange, consumer `basicNack(tag, false, false)` và assert message vào DLQ; lặp lại khi không có DLX để phân biệt lỗi cấu hình.

**Bài 10 — Kịch bản CI:** chạy hai test class riêng và bật parallel execution có chủ đích; sửa queue namespace, test isolation và Spring context lifecycle để cả hai ổn định.

### Checklist hoàn thành

- [ ] Phân biệt graceful listener stop, channel close, TCP failure, RabbitMQ stop_app và container recreation.
- [ ] Dựng RabbitMQ Testcontainers, dùng host/mapped port động.
- [ ] Pause/resume `@RabbitListener` qua `RabbitListenerEndpointRegistry`.
- [ ] Kiểm tra message chưa ACK có thể redeliver sau khi channel đóng.
- [ ] Thử lỗi mạng bằng Toxiproxy với endpoint Spring/Java thật sự đi qua proxy.
- [ ] Thử `stop_app/start_app` và message persistent **đã confirm** trong cùng container.
- [ ] Không suy timeout publisher nghĩa là broker chắc chắn chưa nhận message.
- [ ] Kiểm tra side effect idempotent bằng event ID và unique constraint.
- [ ] Sử dụng deadline, assertions trên state thực và cleanup `finally`.
- [ ] Không tác động broker production hoặc shared CI broker ngoài phạm vi test.

## Câu hỏi tự kiểm tra

1. Vì sao `RabbitListenerEndpointRegistry.stop()` không tương đương với kill consumer process?
2. Nếu dừng một listener trong lúc còn replica khác cùng queue, message mới sẽ đi đâu?
3. Tại sao message chưa ACK có thể redeliver sau khi channel đóng?
4. Delivery tag trước và sau reconnect có còn cùng ý nghĩa không?
5. Vì sao phải đặt Toxiproxy **giữa** Java/Spring client và RabbitMQ, thay vì chỉ chạy proxy container mà client vẫn kết nối broker trực tiếp?
6. Khi mất mạng sau publish nhưng trước confirm, vì sao state đúng thường là `UNKNOWN`?
7. `rabbitmqctl stop_app` khác `rabbitmqctl stop` và `Docker container stop/start` như thế nào?
8. Durable queue, persistent message và publisher confirm có vai trò gì khi thử broker restart?
9. Làm sao kiểm chứng rằng một sự kiện có thể redeliver nhiều lần nhưng hóa đơn chỉ được tạo một lần?
10. Tại sao một RabbitMQContainer đơn node không kiểm chứng được Raft quorum failover?
11. Vì sao integration test không nên bắt buộc “confirm ACK phải mất” ở một thời điểm race không điều khiển chính xác?
12. Những gì phải được cleanup trong `finally` của bài test fault injection?

## Tài liệu tham khảo

- [RabbitMQ — Reliability Guide: network, confirms và redelivery](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — rabbitmqctl: stop_app, start_app và stop](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [Spring AMQP — Container Management: start/stop listener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
- [Testcontainers for Java — Toxiproxy Module](https://java.testcontainers.org/modules/toxiproxy/)
- [Testcontainers for Java — JUnit Jupiter Extension](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [Spring Boot — Testcontainers and @ServiceConnection](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
