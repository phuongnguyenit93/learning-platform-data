# Chạy RabbitMQ Testcontainers trong kiểm thử Java, Spring Boot

## Mục tiêu học tập

Một ứng dụng dùng RabbitMQ có thể vượt qua hàng trăm unit test nhưng vẫn lỗi khi chạy thật: exchange chưa được khai báo, binding sai, consumer không ACK, message bị return, queue có tham số không tương thích hoặc cấu hình kết nối Spring Boot dùng nhầm broker. Những tình huống này khó kiểm chứng đầy đủ bằng mock `RabbitTemplate`.

**Testcontainers for Java** cho phép JUnit khởi động một RabbitMQ broker thật trong container có vòng đời gắn với bài test. Spring Boot sau đó kết nối đến host/port động của container và thực hiện thao tác publish, route, consume như trong môi trường chạy thực tế.

Sau bài học trong chương **Kiểm thử**, bạn sẽ biết:

1. Chuẩn bị container runtime và dependencies Testcontainers cho Java/JUnit 5.
2. Dùng `RabbitMQContainer` tạo broker tạm thời; lấy host, mapped AMQP port và thông tin xác thực đúng.
3. Kiểm thử RabbitMQ Java Client thuần với exchange, queue, binding và publisher confirms.
4. Tích hợp Spring Boot bằng `@DynamicPropertySource` hoặc `@ServiceConnection`.
5. Viết integration test xác minh một message đi qua `RabbitTemplate` và topology RabbitMQ thật.
6. Mở rộng kiểm thử cho `@RabbitListener`, publisher returns, consumer ack, retry, dead-letter và quorum queue.
7. Tránh test không ổn định (flaky) do thời gian chờ, trạng thái dùng chung, thứ tự khởi động và môi trường CI.

> **Phạm vi:** RabbitMQ **AMQP 0-9-1** với Java Client và Spring AMQP. Nếu dùng Spring Boot 4.2+, starter classic RabbitMQ là `spring-boot-starter-rabbitmq`; trên Spring Boot 3.x/4.0–4.1 là `spring-boot-starter-amqp`. Không nhầm API AMQP 0-9-1 với RabbitMQ Streams native client.

## 1. Vì sao không chỉ dùng unit test?

| Cấp kiểm thử | Công cụ thường dùng | Phát hiện được gì? | Giới hạn |
| --- | --- | --- | --- |
| Unit test | JUnit + Mockito | Quyết định nghiệp vụ, mapping payload, phân loại exception, cách gọi `RabbitTemplate` | Mock không chạy exchange/queue/binding thật |
| Integration test | **Testcontainers RabbitMQ** + JUnit | Kết nối AMQP, routing, topology, publisher confirm/return, listener, DLQ | Chậm hơn unit test, cần container runtime |
| Component test | Spring Boot + RabbitMQ + DB containers | Transaction/outbox, idempotency, database và broker phối hợp | Tốn tài nguyên và cần kiểm soát trạng thái |
| End-to-end | Hệ thống nhiều dịch vụ ở môi trường test | Contract và workflow tổng thể | Khó tìm nguyên nhân, tốn thời gian |

Ví dụ `verify(rabbitTemplate).convertAndSend(...)` chỉ cho thấy **Java đã gọi method**. Nó không chứng minh `orders.events` tồn tại, binding `orders.created` đúng, queue có nhận payload, hay consumer đã ACK. Integration test với broker thật lấp khoảng trống này.

```mermaid
flowchart LR
    T["JUnit 5 integration test"] --> TC["RabbitMQContainer<br/>Testcontainers"]
    TC --> R[("RabbitMQ broker<br/>trong container")]
    T --> S["Spring Boot Context<br/>RabbitTemplate / RabbitListener"]
    S <-->|"AMQP 0-9-1"| R
    T --> A["Assert message / state<br/>trên broker hoặc ứng dụng"]
```

Testcontainers tạo môi trường **gần thực tế hơn mock**, nhưng **không chứng minh production cluster có cùng tính chất**. Một container RabbitMQ đơn lẻ không mô phỏng đầy đủ quorum queue với nhiều node, partition mạng phức tạp, TLS policy, giới hạn tài nguyên hoặc hành vi failover của cluster.

## 2. Điều kiện chạy Testcontainers

Máy phát triển hoặc CI cần:

- **JDK phù hợp với nhánh Spring Boot**, công cụ Maven/Gradle và JUnit Jupiter.
- **Docker Engine** hoặc container runtime được Testcontainers hỗ trợ, đang hoạt động và có quyền truy cập từ tiến trình test.
- Khả năng tải image RabbitMQ từ registry được phép; CI nội bộ có thể dùng registry mirror được phê duyệt.
- CPU, RAM và dung lượng đĩa đủ cho RabbitMQ và những container phụ thuộc khác.
- Kết nối mạng đến **host và mapped port** mà Testcontainers cung cấp; không giả định luôn là `localhost:5672`.

Kiểm tra Docker trước khi chạy test:

```bash
docker info
docker version
docker pull rabbitmq:4.1-management
```

Image `rabbitmq:4.1-management` chỉ là lựa chọn minh họa cho lab. Trong dự án thực, hãy cố định **tag patch hoặc image digest** được kiểm thử và được phép sử dụng, để môi trường CI không thay đổi bất ngờ giữa các lần chạy. Không dùng `rabbitmq:latest` trong kiểm thử cần tái lập.

**Port mapping:** RabbitMQ trong container lắng nghe cổng AMQP `5672`. Testcontainers thường map sang **cổng ngẫu nhiên trên host**. Hãy dùng:

```java
String host = rabbit.getHost();
int port = rabbit.getAmqpPort();
String username = rabbit.getAdminUsername();
String password = rabbit.getAdminPassword();
```

Không hardcode `localhost:5672` hoặc tự đặt `withFixedExposedPort(...)` chỉ để test chạy được. Cổng cố định dễ xung đột khi hai pipeline CI chạy đồng thời. `getHost()` cũng không nhất thiết trả `localhost` trong mọi môi trường Docker.

## 3. Chọn đúng phiên bản Testcontainers và Spring Boot

### Thay đổi quan trọng ở Testcontainers Java 2.x

Từ Testcontainers Java **2.0**, các module được đổi tên artifact và nhiều container class được chuyển package:

| Testcontainers 1.x | Testcontainers 2.x |
| --- | --- |
| `org.testcontainers:rabbitmq` | **`org.testcontainers:testcontainers-rabbitmq`** |
| `org.testcontainers:junit-jupiter` | **`org.testcontainers:testcontainers-junit-jupiter`** |
| `org.testcontainers.containers.RabbitMQContainer` | **`org.testcontainers.rabbitmq.RabbitMQContainer`** |

Nếu copy một bài viết Testcontainers 1.x vào build dùng 2.x, thường gặp lỗi `Cannot resolve symbol RabbitMQContainer` hoặc không resolve được artifact. **Ví dụ chính của bài dùng Testcontainers Java 2.0.5 và package mới**; phiên bản này chỉ để cố định ví dụ, không phải khẳng định phiên bản mới nhất của mọi thời điểm.

Tài liệu chính thức: [Testcontainers Java RabbitMQ module](https://java.testcontainers.org/modules/rabbitmq/) và [Testcontainers 2.0 release notes](https://github.com/testcontainers/testcontainers-java/releases).

### Maven — ví dụ Spring Boot 4.2.0 + Testcontainers 2.0.5

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>rabbitmq-testing</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <!-- Dùng cùng version cho tất cả Testcontainers 2.x module. -->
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
        <!-- RabbitMQ AMQP 0-9-1: Boot 4.2+ -->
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
    </dependencies>
</project>
```

**Giải thích:**

- `spring-boot-starter-rabbitmq` đưa `RabbitTemplate`, Spring AMQP và RabbitMQ Java Client vào ứng dụng test.
- `spring-boot-starter-test` cung cấp JUnit Jupiter và hỗ trợ test của Spring Boot.
- `spring-boot-testcontainers` chỉ cần khi dùng những tính năng tích hợp của Spring Boot như **`@ServiceConnection`**; nếu chỉ dùng `@DynamicPropertySource` thì có thể bỏ dependency này.
- `testcontainers-junit-jupiter` quản lý vòng đời container bằng `@Testcontainers` / `@Container`.
- `testcontainers-rabbitmq` cung cấp class `RabbitMQContainer`.
- BOM 2.0.5 bảo đảm các module Testcontainers cùng version. Nếu Spring Boot BOM đang quản lý bộ Testcontainers phù hợp và bạn chọn dùng phiên bản đó, không cần import BOM riêng; **không trộn module Testcontainers 1.x và 2.x**.

Trên Spring Boot **3.x hoặc 4.0–4.1**, thay starter bằng `spring-boot-starter-amqp` và chọn bộ Testcontainers tương thích với BOM/nhánh đang dùng. Nếu dùng Testcontainers 1.x, cả **artifact** và **import package** phải theo bảng ở trên. Không chỉ thay số version mà bỏ qua thay đổi package.

### Gradle Groovy DSL

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencyManagement {
    imports {
        mavenBom 'org.testcontainers:testcontainers-bom:2.0.5'
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'
    testImplementation 'org.testcontainers:testcontainers-rabbitmq'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Với Gradle native BOM, có thể thay `dependencyManagement` bằng `testImplementation platform('org.testcontainers:testcontainers-bom:2.0.5')` và khai báo version Spring Boot phù hợp. Chọn **một** cơ chế quản lý dependencies và xác minh cây phụ thuộc thực tế trước khi chạy test.

## 4. Test RabbitMQ bằng Java Client thuần và JUnit 5

Ví dụ này không cần Spring Context. Nó chứng minh Java Client có thể kết nối với broker container, declare topology, publish và nhận một message thật.

Tạo file `src/test/java/com/example/RabbitJavaClientTest.java`:

```java
package com.example;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@Testcontainers
class RabbitJavaClientTest {

    // static: một broker cho các test method của class.
    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Test
    void sendsAndReceivesThroughDirectExchange() throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(RABBIT.getHost());
        factory.setPort(RABBIT.getAmqpPort());
        factory.setUsername(RABBIT.getAdminUsername());
        factory.setPassword(RABBIT.getAdminPassword());

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            String exchange = "it.orders.events";
            String key = "orders.created";

            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, false);

            // Queue server-named, exclusive, auto-delete:
            // không để lại state dùng chung giữa các test.
            String queue = channel.queueDeclare(
                    "", false, true, true, null).getQueue();
            channel.queueBind(queue, exchange, key);

            String payload = "Đơn hàng đã tạo: DH-42";
            channel.confirmSelect();
            channel.basicPublish(
                    exchange,
                    key,
                    true,
                    null,
                    payload.getBytes(StandardCharsets.UTF_8));

            // Confirm ACK là kết quả publisher;
            // assertion basicGet mới kiểm tra queue có message.
            channel.waitForConfirmsOrDie(5_000);

            GetResponse delivery = channel.basicGet(queue, true);
            assertNotNull(delivery);
            assertEquals(
                    payload,
                    new String(
                            delivery.getBody(), StandardCharsets.UTF_8));
        }
    }
}
```

### Diễn giải vòng đời

`@Testcontainers` kích hoạt JUnit 5 extension của Testcontainers; `@Container` trên field **static** khiến broker được khởi động một lần cho các test method của class rồi dừng sau class. Nếu field không static, container được khởi động/dừng theo từng test method. Không gọi thêm `RABBIT.start()` bên trong method khi extension đã quản lý.

`queueDeclare("", false, true, true, null)` tạo queue tên do broker sinh, không durable, exclusive theo connection và auto-delete. Điều này giúp test cô lập và không làm lẫn trạng thái từ những bài test khác. `basicGet(queue, true)` dùng broker auto-ack để lấy message trong demo; đây **không phải** ví dụ kiểm thử consumer manual ack.

**Assertion quan trọng:** `waitForConfirmsOrDie` xác nhận phía publisher; `basicGet` xác nhận message thực tế đã được route tới queue đích. Publisher ACK một mình **không chứng minh routing thành công** khi mandatory publish không route được.

## 5. Spring Boot + @DynamicPropertySource

`@DynamicPropertySource` cho phép cung cấp host/port/credential do Testcontainers cấp ngay khi Spring Boot tạo ApplicationContext. Đây là lựa chọn rõ ràng và hoạt động với nhiều phiên bản Spring Boot có hỗ trợ annotation này.

### 5.1. Ứng dụng Spring Boot tối thiểu

```java
package com.example.messaging;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RabbitExampleApplication {
    public static void main(String[] args) {
        SpringApplication.run(RabbitExampleApplication.class, args);
    }
}
```

Chỉ để test, dùng một exchange, queue và binding riêng. Không để test khai báo trùng tên queue production trên broker bên ngoài.

### 5.2. Test Spring Boot với topology thật

Tạo `src/test/java/com/example/messaging/RabbitRoundTripTest.java`:

```java
package com.example.messaging;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(classes = RabbitExampleApplication.class)
@Import(RabbitRoundTripTest.TestTopology.class)
@Testcontainers
class RabbitRoundTripTest {
    static final String EXCHANGE = "it.spring.orders";
    static final String QUEUE = "it.spring.orders.created";
    static final String ROUTING_KEY = "order.created";

    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add(
                "spring.rabbitmq.username", RABBIT::getAdminUsername);
        registry.add(
                "spring.rabbitmq.password", RABBIT::getAdminPassword);
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    AmqpAdmin amqpAdmin;

    @Autowired
    DirectExchange itOrderExchange;

    @Autowired
    Queue itOrdersQueue;

    @Autowired
    Binding itOrdersBinding;

    @BeforeEach
    void declareAndPurge() {
        // Khai báo các bean topology trước assertion để không phụ thuộc
        // thời điểm auto-declaration của RabbitAdmin.
        amqpAdmin.declareExchange(itOrderExchange);
        amqpAdmin.declareQueue(itOrdersQueue);
        amqpAdmin.declareBinding(itOrdersBinding);
        rabbitTemplate.execute(channel -> {
            channel.queuePurge(QUEUE);
            return null;
        });
    }

    @Test
    void routesPublishedPayloadToTheExpectedQueue() {
        String payload = "OrderCreated:DH-42";

        rabbitTemplate.convertAndSend(
                EXCHANGE, ROUTING_KEY, payload);

        // receiveAndConvert dùng blocking receive tối đa 5 giây,
        // không sleep cố định và không hardcode cổng.
        Object result = rabbitTemplate.receiveAndConvert(
                QUEUE, 5_000);

        assertEquals(payload, result);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestTopology {
        @Bean
        DirectExchange itOrderExchange() {
            return new DirectExchange(EXCHANGE, false, false);
        }

        @Bean
        Queue itOrdersQueue() {
            return QueueBuilder.nonDurable(QUEUE).build();
        }

        @Bean
        Binding itOrdersBinding(
                Queue itOrdersQueue,
                DirectExchange itOrderExchange) {
            return BindingBuilder.bind(itOrdersQueue)
                    .to(itOrderExchange).with(ROUTING_KEY);
        }
    }
}
```

**Vì sao cách này kiểm thử tốt?** Spring tạo `RabbitTemplate` và `AmqpAdmin` (thường được triển khai bởi `RabbitAdmin`) trên **broker thật trong container**. `TestTopology` định nghĩa tài nguyên bằng các bean Spring AMQP; phần `@BeforeEach` khai báo chúng tường minh theo thứ tự exchange → queue → binding rồi kiểm tra message đi qua đúng topology đó. Cách làm này cũng giúp bài test dễ phân tích nếu ứng dụng thay đổi cấu hình tự động khai báo topology.

`@DynamicPropertySource` được chạy trước khi ApplicationContext kết nối RabbitMQ, cung cấp giá trị động **không cần sửa `application.yml` của production**. Các property chỉ áp dụng trong test context, nhưng nếu bạn có nhiều class test dùng chung context cache và các container có vòng đời khác nhau, phải lưu ý tái sử dụng kết nối đã trỏ đến container cũ.

### Test điều gì và chưa test điều gì?

Test trên chứng minh:

- Spring Boot kết nối đến broker được khởi động bởi Testcontainers.
- Exchange, queue, binding và định tuyến AMQP hoạt động.
- `RabbitTemplate` publish và đọc được payload đúng từ queue.

Nó **chưa kiểm tra** `@RabbitListener`, manual ACK, redelivery, DLX, quorum queue hay tính nhất quán với database. Những kiểm thử này cần thêm test riêng, không suy ra từ một round-trip thành công.

## 6. Spring Boot + @ServiceConnection

Từ Spring Boot 3.1, **`@ServiceConnection`** giúp Spring Boot tự tạo bean thông tin kết nối tương ứng với loại Testcontainer. Khi dùng `RabbitMQContainer` và module `spring-boot-testcontainers`, không cần tự đăng ký bốn property host, port, username, password.

```java
package com.example.messaging;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(classes = RabbitExampleApplication.class)
@Testcontainers
class RabbitServiceConnectionTest {

    @Container
    @ServiceConnection
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Autowired
    RabbitTemplate template;

    @Autowired
    AmqpAdmin admin;

    @Test
    void sendsViaServiceConnection() {
        String queue = "it.service.connection." + UUID.randomUUID();
        admin.declareQueue(QueueBuilder.nonDurable(queue).build());

        try {
            // Empty exchange = AMQP default direct exchange;
            // routing key = queue name.
            template.convertAndSend("", queue, "test-ok");
            assertEquals(
                    "test-ok",
                    template.receiveAndConvert(queue, 5_000));
        }
        finally {
            admin.deleteQueue(queue);
        }
    }
}
```

`@ServiceConnection` được xử lý bởi các `ContainerConnectionDetailsFactory` của Spring Boot và **thông tin kết nối từ container được ưu tiên hơn các property tương ứng**. Cần khai báo `spring-boot-testcontainers` trong test dependencies; chỉ có Testcontainers RabbitMQ module thì annotation này chưa đủ để Spring Boot tự tạo connection details.

Trong Spring Boot 4.2, `RabbitMQContainer` còn có thể được xem là nguồn cho các loại connection details khác, nhưng **RabbitMQ Streams** phải được lựa chọn rõ khi cần. Bài này sử dụng `RabbitTemplate` classic AMQP 0-9-1, không tự đổi sang giao thức stream.

### Nên chọn @ServiceConnection hay @DynamicPropertySource?

| Trường hợp | Lựa chọn phù hợp |
| --- | --- |
| Spring Boot đã nhận diện đúng container, muốn cấu hình gọn | `@ServiceConnection` |
| Cần map nhiều property tùy chỉnh hoặc không có connection details factory | `@DynamicPropertySource` |
| Dự án Spring Boot chưa có cơ chế service connection | `@DynamicPropertySource` |
| Có nhiều bean connection factory/custom routing tự xây | Xem cấu hình thực tế, kiểm tra connection details hoặc đưa property thủ công |

**Không cần khai báo cả hai cho cùng kết nối**. Nếu khai báo hai cách với giá trị khác nhau, việc connection details ưu tiên hơn property có thể khiến test trỏ tới một broker khác với suy nghĩ của người viết.

## 7. Kiểm thử @RabbitListener bất đồng bộ một cách xác định

Test `receiveAndConvert` ở trên dùng một thao tác đọc đồng bộ. Nếu production code dùng `@RabbitListener`, hãy thử đúng listener nhưng **không gọi `Thread.sleep(1000)` rồi hy vọng callback đã chạy**.

Một kỹ thuật kiểm thử là dùng `BlockingQueue` làm probe riêng cho test, hoặc sử dụng Awaitility để chờ điều kiện trong timeout tối đa. Ví dụ:

```java
package com.example.messaging;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventProbe {
    // Demo test probe, không phải queue xử lý nghiệp vụ.
    private final BlockingQueue<String> observed =
            new LinkedBlockingQueue<>();

    @RabbitListener(queues = "it.listener.orders.q")
    public void onEvent(String event) {
        observed.offer(event);
    }

    public BlockingQueue<String> observations() {
        return observed;
    }
}
```

Trong test, cần khai báo queue `it.listener.orders.q` và binding hoặc dùng default exchange, đồng thời đưa bean `OrderEventProbe` vào Spring test context. Sau đó:

```java
template.convertAndSend(
        "", "it.listener.orders.q", "OrderCreated:DH-43");

String received = probe.observations().poll(
        5, java.util.concurrent.TimeUnit.SECONDS);
assertEquals("OrderCreated:DH-43", received);
```

**Lưu ý:** Đây là **hai đoạn ghép vào một integration test có cấu hình topology**, không phải hai class có thể chạy độc lập mà không khai báo queue. Probe nên được đặt trong **test source** hoặc dùng `@TestConfiguration`; không mang trạng thái `BlockingQueue` của test sang ứng dụng production.

`poll(timeout)` giúp test kết thúc ngay khi callback tới và đưa ra fail rõ khi quá thời gian. `Thread.sleep` cố định vừa chậm vừa flaky trên máy CI tải cao.

### Listener startup và tranh chấp consumer

Nếu một test vừa sử dụng `@RabbitListener` vừa gọi `receiveAndConvert` trên **cùng queue**, hai consumer sẽ cạnh tranh lấy message; kết quả test không ổn định. Hãy tạo **queue riêng cho probe**, hoặc tắt auto-startup của listener khác trong test đang kiểm tra queue bằng `basicGet`/`receiveAndConvert`.

Trước khi assert “listener đã nhận”, hãy bảo đảm container sẵn sàng, topology đã được khai báo và listener đã start. Có thể kiểm tra trạng thái `RabbitListenerEndpointRegistry` khi cần, hoặc viết test theo cơ chế polling/await chứ không mặc định một delay cố định là đủ.

## 8. Những phép thử độ tin cậy cần broker thật

Testcontainers đặc biệt hữu ích khi kiểm thử những tính năng liên quan **routing, acknowledgement, retry, dead-letter, quorum queue và giới hạn tải**.

### 8.1. Publisher confirms và returns

Với Spring Boot, bật trong cấu hình test:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Các test nên xác nhận:

1. Routing key hợp lệ → publisher nhận confirm **ACK** và message thực sự vào queue.
2. Routing key không khớp, `mandatory=true` → broker gửi **basic.return** (ví dụ `NO_ROUTE`); publisher vẫn có thể nhận confirm ACK.
3. Exchange không tồn tại → đây thường là lỗi channel/AMQP protocol, **không** phải basic.return do thiếu queue.
4. Confirm timeout → trạng thái kết quả publish **không xác định**, không tự xem là broker chưa nhận.

Dùng `CorrelationData.getFuture()` và `getReturn()` để tương quan theo từng attempt. Không dùng assertion `confirm.isAck()` đơn độc làm bằng chứng queue đã nhận message. Một integration test chỉ dùng mock `ConfirmCallback` không xác nhận được routing thực tế.

### 8.2. Manual ack và redelivery

Tạo một test consumer có `AcknowledgeMode.MANUAL`, nhận `Channel` và delivery tag, **không ack** rồi đóng connection trong môi trường lab. Sau khi tạo consumer mới, kiểm tra message có thể redeliver. Với mỗi delivery, ACK phải dùng **đúng channel** và delivery tag của lần đó.

Đừng dùng delivery tag làm ID nghiệp vụ, vì nó chỉ tồn tại trong phạm vi channel; sau reconnect tag có thể thay đổi. Kiểm tra idempotency bằng một **event ID bền vững** và store riêng, không suy ra consumer chưa xử lý từ `redelivered`.

### 8.3. Nack → dead-letter queue

```text
it.orders.q
   | basicNack(tag, false, false)
   v
it.orders.dlx
   | routing key=it.failed
   v
it.orders.dlq
```

Test cần khai báo **cả DLX, DLQ và binding**, gửi một message, consumer `nack` với `requeue=false`, rồi assert message có trong DLQ. Nếu không có DLX/binding phù hợp, message bị reject có thể biến mất, khiến test tạo cảm giác “nack thành công” nhưng không kiểm tra hậu quả nghiệp vụ.

Nếu thử retry với `requeue=true`, nên giới hạn số lần và deadline. Requeue có thể tạo vòng lặp redelivery rất nhanh; Testcontainers không tự chặn vòng lặp retry.

### 8.4. Quorum queue và failover

Có thể dùng container RabbitMQ để kiểm thử **queue arguments** như `x-queue-type=quorum`, khả năng khai báo và ACK/reject. Nhưng **một RabbitMQContainer đơn node không chứng minh failover Raft/quorum khi mất node**. Cần môi trường nhiều broker node với cluster được cấu hình và các kịch bản lỗi riêng nếu muốn kiểm thử leader election, majority availability hay replication.

Không tự lấy một queue classic đã có rồi redeclare thành quorum trong test: broker có thể trả `PRECONDITION_FAILED` vì type không tương thích. Sử dụng tên queue mới hoặc môi trường sạch cho mỗi thay đổi bất biến.

### 8.5. Outbox và duplicate handling

Nếu nghiệp vụ dùng DB + RabbitMQ, có thể bổ sung một Testcontainer database để xác minh:

- Một transaction ghi business record **và outbox** cùng commit/rollback.
- Publisher worker đọc outbox, gửi message và đánh dấu thành công sau correlated confirms.
- Khi ACK của publisher mất hoặc consumer ACK thất lạc, cùng event ID có thể xuất hiện thêm lần nữa.
- Consumer dùng **unique constraint/inbox** để không thực hiện side effect lần hai.

Không dùng `Thread.sleep` để đoán thời điểm worker hoàn tất; chờ một điều kiện database/broker cụ thể với timeout và mô phỏng lỗi rõ ràng.

## 9. Quản lý vòng đời container và cô lập dữ liệu kiểm thử

Testcontainers có hai vòng đời thường gặp:

```text
@Container static RabbitMQContainer:
  - khởi động một lần cho test class
  - dùng chung trong các test method của class
  - dừng khi test class kết thúc

@Container RabbitMQContainer (instance field):
  - khởi động/dừng cho từng test method
  - cô lập tốt hơn nhưng thường chậm hơn
```

**Không giả định container riêng nghĩa là test luôn độc lập.** Các test trong cùng class có thể cùng dùng exchange/queue và làm thay đổi backlog. Giải pháp:

- Tạo tên queue/consumer test riêng hoặc dùng server-named queue.
- Xóa/purge có chủ đích **trước mỗi test**, chỉ trong broker test.
- Không chạy song song các test thay đổi cùng một queue, đặc biệt khi dùng một static container.
- Đảm bảo queue được tạo trước khi publish và subscriber đã bind trước khi yêu cầu dữ liệu không được mất.
- Dùng `@AfterEach`/`finally` cho tài nguyên tạo thủ công, tránh phụ thuộc duy nhất vào thứ tự test.

### Cảnh báo về Spring ApplicationContext cache

Spring Test có thể **cache ApplicationContext** giữa nhiều test class. Với `@Container static`, JUnit dừng container khi class test kết thúc, trong khi một context được cache có thể vẫn chứa connection factory trỏ đến container đã dừng. Test sau có thể thất bại ngẫu nhiên do tái sử dụng context cũ.

Tài liệu Spring Boot khuyến nghị cân nhắc **container được quản lý như Spring bean** hoặc dùng `@ImportTestcontainers` khi muốn container và ApplicationContext có vòng đời tương thích. `@DirtiesContext` cũng có thể dùng để chủ động bỏ cache ở ranh giới test, nhưng làm tăng chi phí khởi tạo context; không dùng như cách chữa chung cho mọi lỗi.

## 10. Chạy test bằng Maven, Gradle và CI

Với tên file kết thúc bằng `Test.java`, Maven Surefire thông thường sẽ chạy trong pha `test`:

```bash
./mvnw test
./mvnw -Dtest=RabbitJavaClientTest test
./mvnw -Dtest=RabbitRoundTripTest test
```

Với Gradle:

```bash
./gradlew test
./gradlew test --tests '*RabbitRoundTripTest'
```

Trên Windows PowerShell, dùng `.\mvnw.cmd` hoặc `.\gradlew.bat`. Nếu đặt tên `*IT.java` theo convention của **Maven Failsafe**, cần cấu hình Failsafe và chạy pha `integration-test`/`verify`; đừng ngạc nhiên khi `mvn test` không chạy class có tên `*IT` theo cấu hình mặc định.

### Những yêu cầu của pipeline CI

- Runner phải có container runtime được Testcontainers hỗ trợ và quyền truy cập runtime socket/API tương ứng.
- Cho phép pull image RabbitMQ đã chốt version; sử dụng registry mirror khi policy yêu cầu.
- Cấp đủ dung lượng và thời gian cho startup broker, đặc biệt với runner cold cache.
- Không chạy tất cả integration tests với shared queue hoặc fixed host port trong parallel build.
- Không tắt cơ chế cleanup container chỉ vì muốn test nhanh hơn. Cấu hình reuse container là tính năng dành cho trường hợp có chủ đích và cần đánh giá mức độ cô lập.
- Thu thập log RabbitMQ/test khi lỗi để phân biệt “container không start” với lỗi nghiệp vụ.
- Không lưu password hoặc payload nhạy cảm vào CI logs; tài khoản mặc định của container là dữ liệu lab, không phải cấu hình production.

Ví dụ workflow mô tả ở mức khái niệm:

```text
CI runner
  1. Checkout source
  2. Thiết lập JDK và cache Maven/Gradle
  3. Xác minh Docker/container runtime sẵn sàng
  4. Chạy unit test
  5. Chạy integration test RabbitMQ Testcontainers
  6. Thu test reports và broker logs khi lỗi
  7. Dọn container theo lifecycle của Testcontainers
```

Không cần chạy `docker compose up` một broker dùng chung chỉ để phục vụ từng integration test nhỏ; Testcontainers đã quản lý môi trường theo đúng phiên chạy test. Với bài kiểm thử cluster nhiều node hoặc đặc thù hạ tầng, Docker Compose/CI environment riêng có thể cần thiết.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| `Could not find a valid Docker environment` | Docker runtime chưa chạy, thiếu quyền hoặc CI thiếu socket/API | Kiểm tra Docker info, quyền runner và cấu hình Testcontainers |
| `Cannot resolve org.testcontainers.rabbitmq.RabbitMQContainer` | Dùng artifact `rabbitmq` của 1.x hoặc chưa thêm module 2.x | Dùng `testcontainers-rabbitmq` cùng BOM Testcontainers 2.x |
| Import cũ `org.testcontainers.containers.RabbitMQContainer` báo deprecated | Dùng class kiểu 1.x trong project 2.x | Đổi sang `org.testcontainers.rabbitmq.RabbitMQContainer` |
| `Connection refused localhost:5672` | Hardcode port hoặc Spring config vẫn trỏ RabbitMQ bên ngoài | Lấy `getHost()`/`getAmqpPort()`; `@DynamicPropertySource` hoặc `@ServiceConnection` |
| Test lúc chạy được lúc không | `sleep` cố định, queue dùng chung, test song song, context cache | Chờ điều kiện cụ thể, cô lập queue, quản lý vòng đời |
| Spring Boot context không có `RabbitTemplate` trên Boot 4.2 | Dùng nhầm `spring-boot-starter-amqp` generic AMQP 1.0 | Dùng `spring-boot-starter-rabbitmq` cho AMQP 0-9-1 |
| `@ServiceConnection` không áp dụng | Thiếu `spring-boot-testcontainers`, kiểu container không được nhận diện | Thêm test dependency, kiểm tra class loại container hoặc dùng `@DynamicPropertySource` |
| `PRECONDITION_FAILED` khi declare queue | Test dùng tên queue cũ với tham số bất biến khác | Dùng queue riêng, môi trường sạch và không đổi queue type bằng redeclare |
| Confirm ACK nhưng test không nhận message | Sai routing key/binding hoặc chưa khai báo queue | Assert queue thật, kiểm tra returns khi mandatory |
| DLQ vẫn rỗng sau NACK | Không có DLX/DLQ/binding, dùng nhầm `requeue=true` | Kiểm tra topology và tham số reject/nack |
| Test thứ hai lỗi sau khi test thứ nhất kết thúc | Spring cached context còn kết nối container đã dừng | Điều chỉnh Spring-managed container/lifecycle hoặc xử lý cache rõ ràng |
| CI hết thời gian hoặc image pull chậm | Không cache image, registry bị giới hạn hoặc thiếu tài nguyên | Cố định image, dùng mirror hợp lệ và đo startup time |

### Không lạm dụng timeout

Nếu test cần tăng timeout từ 5 giây lên 120 giây để “thỉnh thoảng qua”, trước hết hãy kiểm tra:

1. Broker container đã thực sự ready?
2. Queue/binding đã được declare trước khi publish?
3. Có consumer khác tranh chấp message không?
4. Test có tạo message không định tuyến được nhưng vẫn nhận publisher confirm ACK?
5. Có pending delivery `unacked` giữ prefetch đầy không?
6. Có context cache đang trỏ đến container đã dừng không?

Chỉ tăng timeout sau khi hiểu nguyên nhân và xác định SLA thực tế của CI.

## 12. Bài thực hành

**Bài 1 — Java Client:** Dùng `RabbitJavaClientTest` ở mục 4, thay payload thành tiếng Việt có dấu và xác minh byte UTF-8 đọc lại chính xác.

**Bài 2 — Port mapping:** In `getHost()`, `getAmqpPort()` và so sánh với port `5672` trong container. Giải thích vì sao hardcode localhost:5672 sẽ gây lỗi trên CI.

**Bài 3 — Spring Boot properties:** Chạy `RabbitRoundTripTest` bằng `@DynamicPropertySource`. Tắt phần đăng ký properties trong môi trường lab rồi quan sát lỗi kết nối hoặc việc app trỏ tới broker khác.

**Bài 4 — Service connection:** Viết lại test bằng `@ServiceConnection` và `spring-boot-testcontainers`. Xác minh không cần hardcode host, port, username, password.

**Bài 5 — Routing failure:** Thử publish routing key không có binding với `mandatory=true` và publisher returns. Kiểm tra confirm ACK có thể xuất hiện song song với return.

**Bài 6 — Listener bất đồng bộ:** Gắn `@RabbitListener` với một queue riêng và sử dụng `BlockingQueue.poll(timeout)` để assert callback thay vì `Thread.sleep`.

**Bài 7 — Dead-letter:** Khai báo DLX/DLQ trong container, cố ý `basicNack(tag, false, false)` và xác minh nội dung message chuyển sang DLQ.

**Bài 8 — Consumer ACK:** Mô phỏng consumer chết trước ack, tạo consumer mới và kiểm tra redelivery. Thêm event ID để kiểm chứng idempotent processing.

**Bài 9 — Cấu hình quorum:** Khai báo queue quorum mới trong RabbitMQContainer, chứng minh khai báo thành công; giải thích tại sao test này chưa chứng minh cluster failover.

**Bài 10 — CI và song song:** Cho hai test class dùng tên queue giống nhau trong broker được chia sẻ để nhận diện test flaky; sửa bằng tên queue riêng hoặc cấu hình dọn state đúng, và nêu giới hạn của JUnit extension khi chạy test song song.

### Checklist hoàn thành

- [ ] Container runtime đáp ứng yêu cầu và JUnit 5 khởi động/dừng RabbitMQContainer tự động.
- [ ] Dependency Testcontainers và package import khớp version 1.x hoặc 2.x, không trộn.
- [ ] Test dùng host/port do container cấp; không hardcode `localhost:5672`.
- [ ] Spring Boot kết nối được bằng `@DynamicPropertySource` hoặc `@ServiceConnection`.
- [ ] Integration test assert được message đã route đến queue thật.
- [ ] Kiểm thử được ít nhất một tình huống lỗi routing hoặc DLX.
- [ ] Các assertion bất đồng bộ dùng deadline/bounded wait, không dựa vào `Thread.sleep` cố định.
- [ ] Test không can thiệp vào broker production, queue của test khác hoặc context cache không tương thích.
- [ ] CI lưu lại test reports/log có thể phân tích khi thất bại.

## Câu hỏi tự kiểm tra

1. Vì sao unit test với Mockito không thay thế được RabbitMQ Testcontainers trong việc kiểm tra routing?
2. `RabbitMQContainer.getAmqpPort()` giải quyết vấn đề gì so với port `5672` cố định?
3. Testcontainers Java 2.x đổi artifact/module và package `RabbitMQContainer` thế nào so với 1.x?
4. `@Container` trên field static và instance khác nhau về vòng đời ra sao?
5. Khi nào dùng `@ServiceConnection` thay vì `@DynamicPropertySource`?
6. Vì sao publisher confirm ACK chưa đủ để khẳng định message đã vào queue mong đợi?
7. Nếu consumer có `@RabbitListener`, vì sao test không nên đồng thời `receiveAndConvert` cùng queue?
8. Làm sao xác minh dead-letter thực sự xảy ra sau `basicNack(..., requeue=false)`?
9. Spring ApplicationContext cache có thể gây lỗi gì với container bị dừng sau mỗi test class?
10. Một RabbitMQContainer đơn node có đủ chứng minh quorum failover và HA cluster không? Vì sao?

## Tài liệu tham khảo

- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
- [Testcontainers for Java — JUnit 5 Integration](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [Testcontainers for Java — Quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/)
- [Testcontainers Java — Release Notes, 2.x module/package migration](https://github.com/testcontainers/testcontainers-java/releases)
- [Spring Boot — Testcontainers, @ServiceConnection và container lifecycle](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Spring Boot — AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
