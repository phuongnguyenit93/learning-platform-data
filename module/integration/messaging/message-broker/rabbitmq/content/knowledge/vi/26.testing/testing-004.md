# Cấp cấu hình broker động và cô lập virtual host, queue giữa các test

> **Chương:** Kiểm thử  
> **Phạm vi:** Kiểm thử tích hợp RabbitMQ với Java, Spring Boot và Spring AMQP; cấp kết nối broker động bằng Testcontainers/`@DynamicPropertySource`, cách dùng `@ServiceConnection`, cô lập tài nguyên bằng virtual host và tên queue riêng, vòng đời tài nguyên, dọn dẹp, chạy test song song và kiểm tra độ tin cậy.

## 1. Vì sao kiểm thử RabbitMQ cần cô lập môi trường?

Một hệ thống sử dụng RabbitMQ thường có nhiều loại test:

- Test logic thuần Java không cần broker.
- Test gửi/nhận thực tế với `RabbitTemplate`, `@RabbitListener`, exchange, queue và binding.
- Test publisher confirms, consumer acknowledgement, retry, DLX/DLQ và các trường hợp network failure.
- Test tải hoặc khả năng phục hồi trên broker/cụm có cấu hình gần production.

Nếu hai test cùng truy cập queue `orders.created.q` trên một RabbitMQ dùng chung, các tình huống sau có thể xảy ra:

1. Test A publish một message và chờ nhận; consumer của test B lấy mất message.
2. Test A gọi `purgeQueue`, làm mất message mà test B vừa publish.
3. Test A khai báo `durable=false`, test B khai báo cùng queue với `durable=true`, broker trả `PRECONDITION_FAILED`.
4. Test bị fail giữa chừng để lại queue, binding, policy hoặc message khiến lần chạy CI sau thất bại.
5. Hai job CI chạy song song dùng chung tài khoản, virtual host và tên exchange/queue; kết quả phụ thuộc thứ tự thực thi.

Các lỗi này làm test **flaky**: chạy riêng thì pass, chạy toàn suite lại fail. Nguyên nhân không nhất thiết nằm trong code nghiệp vụ; đó có thể là **trạng thái broker bị chia sẻ ngoài ý muốn**.

Mục tiêu của bài là cấp cho mỗi nhóm test một môi trường RabbitMQ có thể tái tạo, cấu hình connection một cách động và bảo đảm các test không giẫm lên message, queue hay topology của nhau.

### Mục tiêu học tập

Sau bài, người học có thể:

- Phân biệt cô lập broker, virtual host và queue; chọn cấp phù hợp với thời gian và chi phí test.
- Dùng Testcontainers cấp RabbitMQ và chuyển host/port/user/vhost vào Spring Boot trước khi ApplicationContext khởi tạo.
- Viết integration test thực gửi/nhận bằng `RabbitTemplate` với queue/exchange riêng, dọn tài nguyên an toàn.
- Chủ động tạo và xóa virtual host trong broker dùng chung nếu có quyền quản trị.
- Hiểu vòng đời `@Container`, `@DynamicPropertySource`, `@ServiceConnection`, cache ApplicationContext và test chạy song song.
- Xây dựng checklist xác minh retry, DLX, quorum queue, ACK và publisher confirms trong môi trường đã cô lập.

## 2. Ba cấp độ cô lập khi kiểm thử

```mermaid
flowchart TD
    T[Test suite / CI] --> A[Broker riêng cho mỗi test class hoặc nhóm test]
    T --> B[Broker dùng chung]
    B --> V1[Virtual host: it-orders]
    B --> V2[Virtual host: it-payments]
    V1 --> Q1[(Queue: it.orders.test-a...)]
    V1 --> Q2[(Queue: it.orders.test-b...)]
    V2 --> Q3[(Queue: it.payments.test-c...)]
```

| Cấp cô lập | Cô lập được gì? | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Broker riêng** | Queue, exchange, binding, user, policy, trạng thái và phần lớn tài nguyên broker ở cấp process | Dễ tái tạo, ít cross-test interference nhất | Khởi động container tốn thời gian và tài nguyên |
| **Virtual host riêng** | Namespace AMQP: queue, exchange, binding và permissions theo vhost | Tách topology trong cùng broker; nhiều suite chạy song song được | Chia sẻ CPU, disk, resource alarms và cấu hình cluster cấp broker |
| **Tên queue/exchange riêng** | Tránh trùng tên tài nguyên nếu test không thao tác tài nguyên chung | Rẻ, linh hoạt, không nhất thiết cần admin tạo vhost | Các test vẫn chia sẻ vhost, permissions, policies và tài nguyên khác |

**Nguyên tắc lựa chọn:** dùng broker riêng khi cần thay đổi broker-level setting, thử nghiệm partition/failure hoặc cần cô lập mạnh. Dùng vhost riêng khi chạy nhiều nhóm test trên một broker tập trung. Dùng queue/exchange mang tên duy nhất khi đủ để tránh va chạm và test không đụng đến tài nguyên chung.

### Những gì virtual host không cô lập

Virtual host là namespace logic chứ **không phải một RabbitMQ server riêng**. Các virtual host cùng broker vẫn chia sẻ:

- CPU, RAM, disk và network của node/cluster.
- Alarm bộ nhớ/disk và một số cơ chế resource control ở cấp broker.
- Plugin đã bật, khả năng mạng và thời điểm broker restart.
- Các giới hạn cấp node/cluster, tùy phiên bản và cách cấu hình.

Vì vậy, không nên dùng chỉ vhost riêng rồi kết luận một phép đo hiệu năng không chịu ảnh hưởng từ test khác đang tạo tải trên cùng broker.

## 3. Cấu hình broker phải được cấp vào đúng thời điểm

Một cấu hình local cố định thường là:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    username: guest
    password: guest
```

Cấu hình này rất dễ gặp vấn đề trong CI: container có thể được gán **host port ngẫu nhiên**, Docker daemon có thể chạy qua môi trường khác, nhiều job không thể cùng bind cổng 5672 trên host.

Khi dùng Testcontainers, ta cần lấy cấu hình **từ container đang chạy**, ví dụ:

```text
RabbitMQContainer
  host = container.getHost()
  mapped AMQP port = container.getAmqpPort()
  vhost = cấu hình lúc tạo broker / test setup
  user/password = credential được test cấp
            |
            v
Spring Environment
  spring.rabbitmq.host
  spring.rabbitmq.port
  spring.rabbitmq.virtual-host
  spring.rabbitmq.username
  spring.rabbitmq.password
            |
            v
ConnectionFactory -> RabbitTemplate / RabbitAdmin / @RabbitListener
```

Điều quan trọng là các giá trị cần sẵn sàng **trước khi Spring tạo connection factory, RabbitAdmin và listener containers**. Đặt `System.setProperty(...)` trong một method `@Test` sau khi ApplicationContext đã khởi động thường là quá muộn: connection factory có thể đã lấy cấu hình cũ.

## 4. Phụ thuộc Maven để dùng broker thực trong integration test

Ví dụ dự án Spring Boot có `spring-boot-starter-amqp` cho phần ứng dụng và các test dependencies:

```xml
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
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>rabbitmq</artifactId>
    <scope>test</scope>
</dependency>
```

Đây là tên module thông dụng của **Testcontainers Java 1.x**; cần quản lý version bằng BOM tương ứng với Spring Boot/Testcontainers trong dự án. Với các dòng Testcontainers mới thay đổi group/artifact cho module, dùng chính tên artifact và phiên bản trong tài liệu của dòng đó; không trộn dependency từ hai major versions.

Những import quan trọng trong các ví dụ:

- `org.testcontainers.containers.RabbitMQContainer`.
- `org.testcontainers.utility.DockerImageName`.
- `org.testcontainers.junit.jupiter.Container` và `Testcontainers`.
- `org.springframework.test.context.DynamicPropertyRegistry` / `DynamicPropertySource`.
- `org.springframework.amqp.rabbit.core.RabbitTemplate`.
- `org.springframework.amqp.core.AmqpAdmin`.

**Yêu cầu chạy:** môi trường test cần Docker runtime tương thích Testcontainers; RabbitMQ trong container phải khởi động đủ để nhận AMQP connection. Đây là **integration test với broker thật**, không phải unit test thuần Java. Nếu CI không có Docker, cần cấu hình dịch vụ broker test bằng một cách khác; không chuyển test sang broker production để “chạy cho được”.

## 5. Broker động bằng `RabbitMQContainer` và `@DynamicPropertySource`

Đây là cách trực tiếp, dễ kiểm soát và không cần gắn port cố định trên host. Ví dụ tạo **một broker riêng cho mỗi test class**.

```java
package com.example.messaging;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
@SpringBootTest
class RabbitMqIsolationIT {

    private static final String USER = "it_user";
    private static final String PASSWORD = "it_password";
    private static final String VHOST =
            "/it_orders_" + UUID.randomUUID().toString().replace("-", "");

    @Container
    static final RabbitMQContainer RABBITMQ =
            new RabbitMQContainer(DockerImageName.parse("rabbitmq:4-management"))
                    .withEnv("RABBITMQ_DEFAULT_USER", USER)
                    .withEnv("RABBITMQ_DEFAULT_PASS", PASSWORD)
                    .withEnv("RABBITMQ_DEFAULT_VHOST", VHOST);

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBITMQ::getHost);
        registry.add("spring.rabbitmq.port", RABBITMQ::getAmqpPort);
        registry.add("spring.rabbitmq.username", () -> USER);
        registry.add("spring.rabbitmq.password", () -> PASSWORD);
        registry.add("spring.rabbitmq.virtual-host", () -> VHOST);
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    AmqpAdmin amqpAdmin;

    @Test
    void routesMessageThroughAnIsolatedExchangeAndQueue() {
        String id = UUID.randomUUID().toString();
        String exchangeName = "it.orders.exchange." + id;
        String queueName = "it.orders.queue." + id;
        String routingKey = "orders.created";

        DirectExchange exchange = new DirectExchange(exchangeName, false, false);
        Queue queue = QueueBuilder.nonDurable(queueName).build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with(routingKey);

        try {
            amqpAdmin.declareExchange(exchange);
            amqpAdmin.declareQueue(queue);
            amqpAdmin.declareBinding(binding);

            rabbitTemplate.convertAndSend(
                    exchangeName, routingKey, "event-123");

            Object received =
                    rabbitTemplate.receiveAndConvert(queueName, 5_000L);

            assertEquals("event-123", received);
        } finally {
            amqpAdmin.deleteQueue(queueName);
            amqpAdmin.deleteExchange(exchangeName);
        }
    }
}
```

### Vì sao ví dụ này cô lập được test?

- `RabbitMQContainer` dùng **cổng AMQP được ánh xạ động**. Test không phụ thuộc cổng 5672 cố định của host.
- Container được quản lý theo lifecycle `@Container` static của JUnit/Testcontainers; mỗi test class có container của chính mình nếu không cố ý chia sẻ.
- Vhost trong container được tạo từ biến môi trường `RABBITMQ_DEFAULT_VHOST` **trước khi broker khởi động**. User mặc định `it_user` do container tạo tương ứng với vhost.
- `@DynamicPropertySource` đăng ký các supplier để Spring dùng đúng host/port/vhost/user/password lúc khởi tạo ApplicationContext.
- Mỗi lần chạy method tạo tên exchange/queue mới bằng UUID, ngăn đụng tên nếu method được chạy lại hoặc test chạy song song trên cùng broker.
- `finally` có trách nhiệm cleanup cả khi assertion thất bại.

Đối với code thực tế, đặt image tag cụ thể và được hỗ trợ bởi dự án, không dùng `latest`. Tag `rabbitmq:4-management` ở đây minh họa dòng RabbitMQ 4 với management plugin; để test tương thích production, nên pin một phiên bản cụ thể đã được kiểm tra.

**Điểm cần lưu ý về cleanup:** nếu lệnh `declareExchange` thất bại trước khi queue được tạo, `deleteQueue` có thể không cần thiết. Ví dụ dùng `finally` để thấy nguyên tắc luôn dọn dẹp; trong test infrastructure chuyên dụng có thể kiểm tra tài nguyên tồn tại và log lỗi cleanup riêng để không che khuất assertion thất bại ban đầu.

### Test class nào có quyền tạo topology?

Ví dụ trên chỉ cần `AmqpAdmin` được Spring Boot auto-configure. Nếu ứng dụng đặt `spring.rabbitmq.dynamic=false` hoặc không có `AmqpAdmin`, phải tự cấp bean admin phù hợp hoặc quản lý topology bằng setup của test. Không được giả định rằng gọi `@Bean Queue` là broker chắc chắn đã tạo xong.

## 6. `@ServiceConnection`: lựa chọn gọn hơn trong Spring Boot hỗ trợ

Với Spring Boot **3.1+** có integration Testcontainers, có thể dùng `@ServiceConnection` để tự tạo connection details cho ứng dụng từ container, giảm số property tự đăng ký.

Ví dụ nguyên lý:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class RabbitServiceConnectionIT {

    @Container
    @ServiceConnection
    static final RabbitMQContainer RABBITMQ =
            new RabbitMQContainer(DockerImageName.parse("rabbitmq:4-management"));

    // @Autowired RabbitTemplate / @Test ...
}
```

Cần bổ sung test dependency `spring-boot-testcontainers` tương ứng với Spring Boot, bên cạnh module RabbitMQ của Testcontainers. `@ServiceConnection` cho framework biết container là nguồn **RabbitMQ connection details**. Cách này phù hợp khi chỉ cần broker test với connection settings tiêu chuẩn.

Khi chủ đích tạo **vhost riêng không mặc định** hoặc cần kiểm soát credential, phải xác minh connection details của cấu hình đang dùng cung cấp đúng vhost. Nếu có sự khác biệt do API/container customizer, dùng `@DynamicPropertySource` hoặc cấu hình được hỗ trợ bởi version của Spring Boot để cấp giá trị chính xác. Không nên vừa dùng `@ServiceConnection` vừa tạo một loạt `spring.rabbitmq.*` override mâu thuẫn mà không kiểm soát thứ tự ưu tiên.

| Kỹ thuật | Ưu điểm | Khi nên chọn |
| --- | --- | --- |
| `@DynamicPropertySource` | Tự chủ toàn bộ host/port/vhost/credentials, hoạt động với nhiều phiên bản Spring Test | Test cần vhost riêng, tùy chỉnh tên queue, hoặc môi trường phức tạp |
| `@ServiceConnection` | Ít boilerplate, framework nối đúng loại service | Spring Boot hỗ trợ, broker test tiêu chuẩn |
| Properties cố định ở `application-test.yml` | Đơn giản nếu broker test đã được cấp cố định bởi CI | Chỉ khi endpoint thật sự ổn định và không chia sẻ môi trường không kiểm soát |

## 7. Dùng broker chung nhưng tạo virtual host riêng cho từng suite

Trong CI lớn, đôi khi các test dùng chung một RabbitMQ staging/test broker để giảm thời gian tạo container. Khi đó, **vhost riêng theo test suite hoặc job CI** giúp tách namespace.

Ví dụ danh sách:

```text
it-orders-pull-1023
it-payments-pull-1024
it-shipping-pull-1025
```

Tên vhost phải duy nhất theo **run/suite**; nên tránh chỉ dùng tên service nếu hai pipeline của cùng service có thể chạy đồng thời.

### Luồng cấp vhost

```mermaid
sequenceDiagram
    participant CI as CI Test Setup
    participant Admin as Broker Admin / RabbitMQ Management API
    participant Broker as RabbitMQ
    participant App as Spring Test Application
    CI->>Admin: Tạo vhost với tên duy nhất
    Admin->>Broker: add_vhost
    CI->>Admin: Cấp quyền test user trong vhost
    Admin->>Broker: set_permissions
    CI->>App: Cấp vhost, host, port và credentials
    App->>Broker: Connection tới đúng vhost
    App->>Broker: Declare queue/exchange/binding test
    App->>Broker: Publish/consume và assertions
    App-->>CI: Kết quả test
    CI->>Admin: Cleanup vhost của run này
    Admin->>Broker: delete_vhost
```

Có thể dùng lệnh quản trị của RabbitMQ (chạy ở môi trường broker/container đã cấp quyền) để tạo vhost và cấp quyền:

```bash
rabbitmqctl add_vhost it-orders-run-1023
rabbitmqctl set_permissions -p it-orders-run-1023 it_user ".*" ".*" ".*"

# Chỉ chạy sau khi tất cả tests sở hữu vhost đã dừng:
rabbitmqctl delete_vhost it-orders-run-1023
```

Lệnh trên mang tính **minh họa thao tác quản trị**, không phải lệnh bắt buộc chạy trong mọi test. Broker phải có user `it_user` và quyền quản trị tương ứng; không tạo credential mạnh hoặc cấp mọi quyền lên vhost production từ test. Đối với RabbitMQ Management HTTP API, có thể tạo/xóa vhost và thiết lập permissions với credential quản trị; nếu vhost có ký tự đặc biệt như `/`, URL path cần được percent-encode đúng.

**Thứ tự rất quan trọng:** vhost phải tồn tại và test user có quyền trước khi Spring tạo AMQP connection. Nếu tạo vhost trong `@BeforeEach` nhưng Spring ApplicationContext đã connect từ trước, các listener có thể đã lỗi khởi tạo. Hãy làm provisioning ở **test setup/CI bootstrap trước khi ứng dụng khởi tạo context**.

### Cấp properties tương ứng

```yaml
spring:
  rabbitmq:
    host: test-broker.internal
    port: 5672
    virtual-host: it-orders-run-1023
    username: it_user
    password: test-secret-from-ci
```

File YAML trên minh họa các property. Production không được chứa mật khẩu plaintext trong repository; CI nên inject credential từ secret store. Nếu sử dụng Testcontainers, **không hard-code host/port** tương tự mà lấy chúng từ API của container.

### Quyền trong từng vhost

RabbitMQ có quyền `configure`, `write`, `read` trong phạm vi virtual host. Test cần tạo topology phải có quyền phù hợp. Khi không cần tự declare tài nguyên, có thể cấp quyền hạn chế hơn. Broker administrator dùng để tạo vhost có quyền cao hơn và nên tách khỏi credential mà ứng dụng test sử dụng.

Không nên cấp cho mọi test user quyền quản lý toàn broker để tiện cleanup. Hãy giới hạn user với vhost test của chính run đó, và để teardown của test infrastructure chịu trách nhiệm xóa vhost.

## 8. Cô lập tên queue, exchange và binding trong cùng vhost

Ngay cả khi đã có vhost riêng theo suite, **các test trong suite vẫn có thể chạy song song**. Nếu hai method cùng dùng `it.orders.q`, chúng vẫn có thể tranh nhau message.

### Tạo tên riêng theo test

Một quy ước:

```text
it.<module>.<test-name>.<run-id>.<random-id>
```

Ví dụ:

```text
it.orders.publishCreated.1023.6fb59a...
it.orders.retryToDlq.1023.3bc912...
```

Đặt tên không cần chứa dữ liệu nhạy cảm. Cần xem giới hạn tên tài nguyên của broker/client và quy ước naming thực tế; không nên nhét toàn bộ display name của test vào tên queue nếu quá dài hoặc chứa ký tự khó xử lý.

Java:

```java
String suffix = java.util.UUID.randomUUID().toString();
String queueName = "it.orders.q." + suffix;
String exchangeName = "it.orders.x." + suffix;
String routingKey = "orders.created";
```

Sử dụng tên mới cho cả exchange và queue của test. Nếu test không cần custom exchange, có thể gửi tới **default exchange** bằng routing key chính là tên queue; tuy nhiên test routing qua topic/direct exchange cần khai báo exchange/binding riêng.

### Trường hợp listener có tên queue cố định qua annotation

Ví dụ:

```java
@RabbitListener(queues = "app.orders.created.q")
public void consume(String body) {
    // ...
}
```

Nếu test khởi chạy nhiều ApplicationContext cùng trỏ vào vhost chung với queue cố định, các listener có thể **cạnh tranh tiêu thụ** và phá assertion. Có hai lựa chọn:

1. Dùng tên queue được lấy từ property **trước khi tạo context**, ví dụ `@RabbitListener(queues = "\${app.orders.queue}")`, và cấp `app.orders.queue` riêng cho mỗi test class/context.
2. Dùng broker/vhost riêng để giữ nguyên topology production và không phải thay annotation.

Cách thứ nhất hữu ích với test có kiến trúc cho phép cấu hình tên queue. Nếu nhiều test method trong cùng **một context được cache** cần mỗi method một queue khác nhau, annotation thường không tự đổi queue chỉ vì biến test đổi sau khi listener đã khởi tạo. Khi đó nên cô lập theo test class hoặc chủ động quản lý lifecycle listener container và context.

### Vì sao chỉ `purgeQueue` là chưa đủ?

`purgeQueue` xóa các message **ready** còn trong queue, không giúp tách những message đang **unacked** ở một consumer khác. Trong test chạy song song, purge có thể phá test đang sử dụng cùng queue; cũng không giải quyết binding, policy, consumer còn hoạt động hay xung đột loại queue. Vì vậy **unique queue/vhost** tốt hơn “xóa sạch queue trước mỗi test” khi muốn tránh race.

## 9. Auto-delete, exclusive và cleanup thủ công

RabbitMQ cung cấp các đặc tính vòng đời tài nguyên:

| Cách khai báo | Ý nghĩa | Lưu ý khi dùng trong test |
| --- | --- | --- |
| `durable=false` | Queue không được giữ qua broker restart | Không có nghĩa tự xóa khi test kết thúc |
| `autoDelete=true` | Queue bị xóa sau khi consumer cuối hủy đăng ký, nếu từng có consumer | Test chỉ publish/receive từng lần có thể không kích hoạt điều kiện như kỳ vọng |
| `exclusive=true` | Queue chỉ cho connection tạo queue đó sử dụng; thường bị xóa khi connection đóng | Có thể xung đột nếu `RabbitAdmin`, `RabbitTemplate`, listener dùng các connection khác |
| `AnonymousQueue` | Queue có tên được sinh tự động, thuận tiện cho các trường hợp tạm thời | Phải hiểu lifecycle auto-delete/exclusive và không dùng tên bất biến cho test khác |
| `deleteQueue` | Xóa queue được chỉ định | Không xóa nhầm queue dùng chung hay production |
| `deleteExchange` | Xóa exchange được chỉ định | Chỉ xóa exchange do test sở hữu |

**Quy tắc thực hành:** test tạo tài nguyên gì thì test đó chịu trách nhiệm xóa tài nguyên ấy; nhưng không xóa tài nguyên do test khác hoặc môi trường khác sở hữu.

```java
String queueName = "it.events." + UUID.randomUUID();
Queue queue = QueueBuilder.nonDurable(queueName).build();

amqpAdmin.declareQueue(queue);
try {
    // Arrange -> Act -> Assert
} finally {
    amqpAdmin.deleteQueue(queueName);
}
```

Trong test fail, cleanup cần vẫn được thực thi. Khi test dùng container riêng cho từng class, việc container bị dừng cũng xóa tài nguyên tạm của broker; tuy nhiên explicit cleanup giúp test có kỷ luật, nhất là khi đang chia sẻ container giữa các method.

### Cảnh báo với parallel test

Giả sử test A và B dùng **cùng một** exchange có tên `it.exchange`. A kết thúc trước, gọi `deleteExchange("it.exchange")`; B đang publish sẽ gặp lỗi. Dù queue của hai test là độc lập, exchange vẫn là tài nguyên dùng chung và phải được quản lý theo **scope sở hữu**:

- Tài nguyên chung cấp suite: tạo một lần trước suite, dọn một lần sau suite.
- Tài nguyên riêng từng method: dùng tên riêng cho cả exchange, queue và binding.
- Không dùng một `@AfterEach` chung để xóa “tất cả queue bắt đầu bằng it.” nếu các test khác còn chạy.

## 10. Spring ApplicationContext cache và cấu hình RabbitMQ động

Spring Test có thể **cache ApplicationContext** giữa các test class để tăng tốc. Điều này hữu ích nhưng gây nhầm khi mỗi test class phải kết nối broker/vhost khác nhau.

Ví dụ:

```text
TestClass A -> broker A, vhost A -> Spring context X
TestClass B -> broker B, vhost B -> cần Spring context Y

Nếu Spring reuse X ngoài ý muốn, connection factory của B
có thể vẫn dùng host/port/vhost của A.
```

`@DynamicPropertySource` đăng ký supplier nhưng các property này phải được tiêu thụ khi Spring tạo bean. Nếu các subclass kế thừa cùng method `@DynamicPropertySource` mà giá trị động thay đổi giữa subclass, cache context có thể không phù hợp.

Những cách phòng tránh:

- Dùng **một broker ổn định theo scope ApplicationContext** và không đổi cấu hình giữa các test dùng cùng context.
- Tổ chức mỗi test class/nhóm test có profile, test property hoặc context setup thực sự phân biệt khi cần vhost khác.
- Khi Spring có nguy cơ reuse context với broker mới, sử dụng `@DirtiesContext` cho test class hoặc cấu hình chiến lược cache phù hợp để context được tái tạo.
- Không đổi `spring.rabbitmq.virtual-host` giữa các method và kỳ vọng listener/connection tự tái cấu hình.
- Tránh shutdown container singleton trong khi một context khác còn dùng bean `ConnectionFactory` trỏ vào container đó.

```java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class IsolatedRabbitMqContextIT {
    // Test class này có context/cấu hình broker riêng.
}
```

`@DirtiesContext` là công cụ **kiểm soát tái sử dụng context**, không phải cơ chế tạo vhost hay dọn queue. Dùng tràn lan sẽ làm test chậm vì khởi tạo lại ApplicationContext; chỉ dùng khi cần và đo chi phí.

## 11. Chia sẻ container để tăng tốc: khi nào an toàn?

Có hai xu hướng:

- Tạo broker riêng cho mỗi test class: cô lập tốt nhưng nhiều container được khởi động.
- Chia sẻ một broker/container cho nhiều test class: chạy nhanh hơn sau warm-up nhưng dễ chia sẻ trạng thái.

Nếu dùng một static singleton container cho cả suite, phải:

1. Định nghĩa chính xác lifecycle của container và ngăn nó bị stop khi test khác còn dùng.
2. Cấp vhost riêng hoặc unique names cho mỗi test class/nhóm test.
3. Đảm bảo test không đổi broker-wide policy, plugin, resource limit mà ảnh hưởng nhóm khác.
4. Đăng ký Spring properties đúng scope và tránh cache context trỏ vào broker/vhost đã bị dọn.
5. Cleanup tài nguyên theo owner; không dùng global purge/delete trong lúc test khác chạy.
6. Đặt giới hạn chạy song song theo tài nguyên Docker/RabbitMQ/CI.

**Cẩn trọng với Testcontainers reuse mode:** khả năng tái sử dụng container qua các lần chạy có thể giữ trạng thái broker lâu hơn dự kiến. Không bật reuse chỉ để tăng tốc mà bỏ qua isolation, lifecycle và cleanup. Một broker để lại message từ lần chạy trước là nguồn flaky rất khó chẩn đoán.

Trong CI có nhiều runner, một container dùng chung trong một process JVM không mặc nhiên được chia sẻ giữa những runner đó; nếu thực sự dùng chung broker ngoài CI, phải dùng vhost/run ID riêng.

## 12. Virtual host riêng hay queue tên UUID: quyết định theo loại test

| Bài kiểm thử | Cấp cô lập khuyến nghị | Lý do |
| --- | --- | --- |
| Unit test cho routing key builder, message mapper | Không cần broker | Nhanh; mock hoặc test thuần Java |
| Publish/receive qua default exchange | Unique queue trong broker test | Không tranh chấp delivery |
| Topic exchange routing/binding | Unique exchange và queue | Không va chạm topology |
| Listener nhận sai queue khi chạy song song | Vhost hoặc broker riêng; tên queue cấu hình riêng | Ngăn competing consumers |
| DLX, TTL, retry queue | Vhost riêng hoặc unique toàn topology | Tránh dead-letter ảnh hưởng test khác |
| Classic/quorum queue attribute compatibility | Broker/vhost riêng, tên queue rõ ràng | Không đổi loại queue đang dùng chung |
| Publisher confirm và mandatory returns | Broker test riêng hoặc topology có kiểm soát | Cần khống chế route và thời điểm publish |
| Broker restart, resource alarms hoặc plugin config | **Broker riêng** | Vhost không cô lập broker-level settings |
| Load/performance test | Broker/cụm chuyên dụng | Tránh tranh tài nguyên làm sai số liệu |

Nếu bài test có nhiều queue retry/DLQ, hãy đặt **cùng một suffix** cho toàn bộ topology thuộc test (work exchange, work queue, retry exchange, retry queue, DLX, DLQ, bindings). Chỉ đổi tên work queue nhưng giữ DLQ chung vẫn khiến hai test cạnh tranh message lỗi.

## 13. Chờ kết quả message một cách xác định

RabbitMQ và `@RabbitListener` vận hành bất đồng bộ. Một test kiểu:

```java
rabbitTemplate.convertAndSend("it.exchange", "created", payload);
assertEquals(1, repository.count());
```

có thể thất bại vì assertion chạy **trước** khi listener nhận và commit DB. Tránh dùng `Thread.sleep(2000)` như cách đợi cứng; nó vừa chậm khi máy nhanh, vừa flaky khi CI chậm.

Nên dùng **eventually assertion** với timeout, ví dụ thư viện Awaitility:

```java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

rabbitTemplate.convertAndSend(exchangeName, routingKey, payload);

await().atMost(Duration.ofSeconds(10))
       .pollInterval(Duration.ofMillis(100))
       .untilAsserted(() ->
               assertEquals(1L, repository.countByEventId(eventId)));
```

Đoạn này giả định test có dependency Awaitility, repo và biến `eventId`; đó là ví dụ phương pháp xác minh kết quả cuối, không phải test class đầy đủ. Chọn timeout đủ lớn cho hạ tầng CI và workload, đồng thời không kéo dài vô hạn làm che lỗi.

### Phân biệt những mốc quan sát

1. **Publisher method return:** chỉ biết client đã thực hiện lời gọi, có thể vẫn chưa nhận confirm.
2. **Publisher confirm ACK:** broker đã chấp nhận trách nhiệm theo kiểu queue và cấu hình publish.
3. **Message xuất hiện trong queue:** có thể quan sát hoặc kiểm chứng bằng tiêu thụ.
4. **Listener invocation:** consumer đã bắt đầu xử lý, chưa chắc commit.
5. **Business state committed:** nghiệp vụ hoàn thành ở database.
6. **Consumer ACK:** broker được thông báo delivery đã xử lý.
7. **DLQ chứa message lỗi:** hệ thống đã chuyển lỗi theo topology/policy, chưa phải đã sửa lỗi.

Test cần **assert đúng mốc** với yêu cầu. Nếu bài test xác minh idempotency, chỉ assert broker message count không đủ; phải assert side effect DB/API không bị lặp.

## 14. Kiểm thử isolation với listener trong Spring Boot

Khi dùng `@RabbitListener`, cần quan tâm việc listener container thường tự khởi động lúc ApplicationContext khởi tạo, làm thay đổi trạng thái queue ngay cả trước khi test method chạy.

Một cấu hình listener có thể lấy queue name từ property:

```java
package com.example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    private final OrderService service;

    public OrderCreatedListener(OrderService service) {
        this.service = service;
    }

@RabbitListener(queues = "${app.orders.queue}")
    public void handle(String event) {
        service.handle(event);
    }
}
```

Với test class, cấp `app.orders.queue` là tên queue riêng cho class **trước khi context khởi động**, đồng thời bảo đảm queue đó tồn tại hoặc topology bean tạo đúng tên. Nếu dùng cùng tên trong hai context vẫn sẽ có competing consumers; thay vì đổi property trong từng test method, nên chọn tên cố định theo context.

Nếu test chỉ muốn kiểm tra publish/route bằng `RabbitTemplate.receiveAndConvert(...)`, tránh để listener ứng dụng cùng consume queue mà test sẽ đọc. Có thể sử dụng test-specific queue không có listener, hoặc vô hiệu hóa autostart của listener phù hợp trong test và tự quản lý start/stop container. Đừng phụ thuộc thứ tự may rủi giữa hai consumer.

### Không tái sử dụng queue production cho test

Không để test sử dụng vhost production rồi gọi `purgeQueue` hay `deleteQueue`. Những hành động đó có thể làm mất message thật. Phải dùng broker, vhost và credential test rõ ràng; thiết kế cơ chế bảo vệ như tên `it.*`, quyền giới hạn và kiểm tra môi trường trước khi chạy thao tác dọn tài nguyên.

## 15. Kiểm thử publisher confirms, returns và định tuyến

Khi cần kiểm tra publish đáng tin cậy:

- Bật publisher confirm ở connection factory, ví dụ `spring.rabbitmq.publisher-confirm-type=correlated`.
- Bật `spring.rabbitmq.publisher-returns=true` và thiết lập mandatory trên template nếu muốn phát hiện message không route được.
- Tạo exchange/binding **riêng cho test** để có thể chủ động tạo tình huống route thành công hoặc không thành công.
- Chờ confirm/return bằng API/callback có tương quan, không chỉ chờ method `convertAndSend` return.
- Gắn event ID để nếu retry cùng logical event, consumer có thể deduplicate.

Ví dụ cấu hình:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Một publisher ACK **không tự chứng minh message có queue đích**; có trường hợp publish không route được nhưng broker vẫn confirm. Với mandatory, returned message giúp phân biệt kết quả không route được. Test cũng cần kiểm tra vhost đúng; exchange trùng tên ở vhost khác là tài nguyên **khác**, không phải exchange dùng chung.

### Chọn tình huống kiểm chứng

| Test | Setup | Điều cần assert |
| --- | --- | --- |
| Route thành công | Unique exchange, queue, binding khớp key | Đúng body vào queue |
| Return do không route | Exchange tồn tại, không có binding phù hợp, mandatory | Có thông tin returned message |
| Publisher confirm | Confirm type correlated và correlation data/callback | Kết quả ACK/NACK được quan sát |
| Dead-letter | Unique work queue, DLX, DLQ, lỗi/reject không requeue | Message xuất hiện đúng DLQ |
| Consumer redelivery | Worker không ACK rồi dừng connection | Message được nhận lại, nghiệp vụ không lặp sai |
| TTL message | Queue/TTL phù hợp và đồng hồ có đủ biên | Message hết hạn theo semantics, không kỳ vọng đúng từng mili giây |

Không gộp mọi phép kiểm chứng vào một test khổng lồ. Các failure mode riêng nên có test case riêng để khi thất bại dễ tìm nguyên nhân.

## 16. Kiểm thử DLX/DLQ và retry mà không ảnh hưởng test khác

Một topology thử lỗi gồm:

```mermaid
flowchart LR
    P[Test Publisher] --> E{it.jobs.exchange.X}
    E --> Q[(it.jobs.queue.X)]
    Q -->|reject requeue=false| D{it.jobs.dlx.X}
    D --> DLQ[(it.jobs.dlq.X)]
    DLQ --> A[Test assertion / inspection]
```

Mỗi test cần riêng:

- Work exchange và work queue.
- Dead-letter exchange và dead-letter queue.
- Routing keys/bindings tương ứng nếu có khả năng va chạm.
- Retry queue và TTL/arguments nếu đang kiểm thử delay retry.

Cần chú ý **message `requeue=true` không đi vào DLX**; nó quay lại queue theo broker policy và có thể tạo poison-message loop. Khi muốn assert DLQ, hãy dùng reject/NACK không requeue hoặc loại lỗi/recoverer dẫn tới reject cuối cùng, đồng thời chắc chắn DLX/binding đã được khai báo.

Nếu một test dùng queue `quorum`, broker phù hợp phải hỗ trợ quorum queue và chính sách replicas; test một-node có thể kiểm tra API/topology cơ bản, nhưng **không chứng minh tính chịu lỗi khi mất node**. Muốn kiểm chứng HA, cần broker cluster test chuyên dụng.

## 17. Chạy test song song: tránh những race tinh vi

Ví dụ JUnit Jupiter chạy nhiều method song song:

```text
Test A: declare exchange it.common.x
Test B: declare exchange it.common.x
Test A: delete it.common.x
Test B: publish tới it.common.x -> NOT_FOUND
```

Dù A/B dùng queue có tên khác nhau, **exchange chung vẫn là shared mutable state**. Một số race khác:

1. Một test đổi policy/permissions của vhost khi test khác đang declare queue.
2. Test cleanup quá sớm trong khi listener còn đang xử lý delivery.
3. Spring ApplicationContext cache khiến container A và B cùng connect vào một broker tưởng là khác.
4. Spring auto-declaration tạo lại queue sau khi test vừa delete vì connection được mở lại.
5. Test trước để message trùng event ID làm test sau tưởng code idempotency hoạt động sai.
6. Vhost setup hoặc cleanup chạy khi một job CI khác còn dùng vhost ấy.

Hướng xử lý:

- Tên tài nguyên phải duy nhất theo owner/lifecycle.
- Nếu buộc dùng một tài nguyên chung, sử dụng coordination và test parallelism phù hợp; tránh delete khi còn consumer.
- Dừng listener test đã khởi tạo trước khi dọn queue mà nó tiêu thụ nếu lifecycle yêu cầu.
- Không bật parallel test cho suite dùng chung broker-level setting mà chưa thiết kế isolation.
- Với failure injection như broker stop/restart, dùng broker riêng thay vì chung với test khác.

### Đừng đổi port thủ công sau container restart

Khi stop rồi start lại một container, mapped port có thể thay đổi hoặc connection bị reset. Nếu Spring context tiếp tục giữ connection factory hoặc connection cache từ trước, test có thể fail ngoài ý muốn. Với test về restart, thiết kế vòng đời container và Spring context tương thích, hoặc tạo context mới sau khi broker có endpoint mới. Đừng giả định properties supplier sẽ cập nhật mọi bean đã khởi tạo khi container đổi port.

## 18. Dọn tài nguyên sau test và xử lý rò rỉ

Một chiến lược teardown phù hợp với ownership:

| Tài nguyên | Ai tạo? | Khi dọn? |
| --- | --- | --- |
| Queue/exchange riêng theo method | Test method | `finally` hoặc `@AfterEach` khi không còn consumer liên quan |
| Queue/exchange riêng theo class | `@BeforeAll`/test configuration | `@AfterAll` sau khi listener đã dừng |
| Virtual host riêng theo suite/run | CI/test provisioning | Sau khi toàn bộ suite dùng nó đã kết thúc |
| Broker container riêng theo class | Testcontainers `@Container` | Theo lifecycle class |
| Broker container singleton | Test infrastructure | Khi không còn context/test nào dùng |
| Policy/user test trên broker dùng chung | Admin provisioning | Theo ownership và cleanup có kiểm soát |

Ngoài cleanup bình thường, nên có **reaper** hoặc quy trình định kỳ phát hiện vhost/test queue bị bỏ quên do runner bị kill đột ngột. Chỉ xóa dựa trên tag/prefix hoặc metadata đáng tin cậy sau khi xác minh **không có run đang sống** đang sở hữu chúng. Tự động xóa tất cả vhost tên gần giống mà không kiểm tra quyền sở hữu có thể phá test khác.

Tài khoản test không nên có quyền xóa virtual host của đội khác. Các message thực tế và error header có thể chứa PII; môi trường test nên dùng payload giả và giới hạn quyền truy cập/log.

## 19. Thiết kế một test suite ổn định

Ví dụ cấu trúc bài kiểm thử cho một module RabbitMQ:

```text
RabbitTopologyIT
  - declaresTopicExchangeAndBindings
  - rejectsIncompatibleQueueDeclaration

RabbitPublishingIT
  - routesPersistentMessage
  - returnsUnroutableMandatoryMessage
  - capturesPublisherConfirm

RabbitConsumingIT
  - processesMessageAndAcknowledges
  - redeliversAfterConsumerFailure
  - ignoresDuplicateEventId

RabbitRetryAndDlqIT
  - retriesTemporaryError
  - deadLettersNonRetryableError
  - preservesMessageMetadata

RabbitIsolationIT
  - usesUniqueQueuePerTest
  - neverTouchesOtherVirtualHost
```

Mỗi nhóm nên xác định phạm vi broker/vhost/queue của mình. Ví dụ:

- `RabbitTopologyIT`: broker riêng hoặc vhost riêng, vì nó thử khai báo không tương thích.
- `RabbitPublishingIT`: unique exchange + queue theo method; không cần listener cạnh tranh.
- `RabbitConsumingIT`: tên queue theo class/context và kiểm thử side effect bằng eventually assertion.
- `RabbitRetryAndDlqIT`: namespace đầy đủ cho mọi DLX/retry queue.
- `RabbitIsolationIT`: kiểm chứng hai vhost hoặc hai test class không nhìn thấy tài nguyên của nhau.

Các test mạnh có thể chạy độc lập, chạy lặp, chạy đổi thứ tự và chạy song song **trong phạm vi isolation đã thiết kế**. Chúng không phụ thuộc vào việc một test khác “dọn broker” giúp.

## 20. Bài thực hành: cấp broker động và chạy song song hai test

**Bối cảnh:** Một hệ thống đơn hàng gửi sự kiện `orders.created`. Yêu cầu có hai test method chạy song song, không tranh message và không tạo tài nguyên tồn đọng.

### Phần A — broker động

1. Tạo một `RabbitMQContainer` static cho test class và dùng `@DynamicPropertySource` cấp host, mapped port, user/password và virtual host.
2. Xác minh Spring ApplicationContext kết nối broker được cấp, không dựa vào `localhost:5672`.
3. Viết integration test dùng `AmqpAdmin` để declare một direct exchange, queue và binding.
4. Publish `event-123` bằng `RabbitTemplate`, nhận message và assert body đúng.

### Phần B — cô lập queue theo method

1. Mỗi method tạo suffix UUID riêng.
2. Dùng suffix cho cả exchange và queue.
3. Cho hai method tạo topology và publish cùng lúc.
4. Assert mỗi test chỉ nhận payload của mình.
5. Cleanup trong `finally` rồi kiểm tra tài nguyên test không còn trên broker.

### Phần C — cô lập virtual host

1. Nếu có quyền admin của broker test dùng chung, tạo `it-orders-A` và `it-orders-B`.
2. Cấp hai credential/permissions riêng hoặc tối thiểu bảo đảm mỗi test chỉ truy cập vhost của mình.
3. Đặt cùng một tên queue `orders.created.q` ở **hai vhost khác nhau**.
4. Gửi message vào vhost A; xác minh queue tên tương tự ở B không nhận message đó.
5. Dọn vhost sau khi các connection/consumer của hai test đã đóng.

### Phần D — test lỗi và nhận xét

1. Cố ý dùng chung exchange giữa hai test rồi để một test xóa exchange sớm; quan sát failure và giải thích race.
2. Chạy lại với exchange riêng để loại bỏ failure đó.
3. Với một listener tự khởi động, thử để nó cùng đọc queue với `RabbitTemplate.receiveAndConvert`; giải thích vì sao assertion bị race.
4. Dùng test queue không có listener hoặc cấu hình context theo class để khắc phục.
5. Chạy suite 10 lần và ghi nhận kết quả; không coi một lần pass là bằng chứng isolation đã đúng.

### Tiêu chí hoàn thành

- Connection tới broker được cấp động, không hard-code port.
- Mỗi test có ownership rõ ràng với vhost hoặc queue/exchange.
- Test chạy lặp và song song trong phạm vi cho phép, không phụ thuộc thứ tự.
- Không purge/delete tài nguyên của test khác hoặc production.
- Assertion kiểm tra message/routing/side effect đúng mốc thời gian.
- Khi test fail, cleanup hoạt động hoặc có quy trình phát hiện tài nguyên bị bỏ quên.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Hard-code `localhost:5672` trong test với container | CI lỗi do mapped port khác | Dùng `getHost()` và `getAmqpPort()` |
| Tạo vhost ở `@BeforeEach` sau khi context đã kết nối | Connection factory trỏ tới vhost cũ/chưa có | Provision trước Spring context |
| Chỉ đổi queue nhưng vẫn dùng exchange chung và xóa nó | Race `NOT_FOUND` khi test khác publish | Unique toàn bộ tài nguyên mà test sở hữu |
| Dùng `purgeQueue` trước mọi test như cách cô lập | Xóa message của test khác, không xử lý unacked | Unique queue/vhost |
| Cho hai listener test cùng consume queue cố định | Message bị worker khác lấy | Cấu hình queue theo context hoặc dùng vhost/broker riêng |
| Dùng `exclusive` queue nhưng khai báo/consume qua connection khác | `RESOURCE_LOCKED` hoặc lỗi access | Chọn queue thường hoặc quản lý connection nhất quán |
| Nghĩ `autoDelete` luôn xóa queue ngay sau test | Resource còn lại nếu chưa thỏa điều kiện | Cleanup có chủ đích |
| Không quản lý context cache | Test class mới dùng connection cũ | Cố định config theo context, `@DirtiesContext` khi cần |
| Bật Testcontainers reuse nhưng quên cleanup | Trạng thái test cũ tồn qua nhiều run | Quản lý lifecycle và reaper rõ ràng |
| Coi vhost là cô lập CPU/disk hoàn toàn | Performance test bị nhiễu | Broker/cụm riêng cho load test |
| Dùng `Thread.sleep` cố định để chờ listener | Test flaky hoặc chậm | Eventually assertion và timeout |
| Gọi `deleteQueue` tên chung trong `@AfterEach` | Phá suite chạy song song | Theo owner; tên unique hoặc teardown cấp suite |
| Dùng credential production cho integration test | Nguy cơ phá dữ liệu và lộ thông tin | Broker/vhost/user test riêng |
| Coi publisher confirm là bằng chứng consumer xử lý | Assertion sai mốc | Assert broker confirm, delivery và side effect riêng |
| Thay đổi broker-wide policy trong vhost chia sẻ | Test khác bị ảnh hưởng | Broker riêng cho thay đổi cấp broker |

## 22. Câu hỏi tự kiểm tra

1. Vì sao hai test cùng dùng queue `orders.created.q` có thể fail khi chạy song song dù chạy riêng đều pass?
2. Virtual host cô lập được những tài nguyên RabbitMQ nào? Nó có cô lập RAM và disk usage của broker không?
3. Testcontainers cung cấp endpoint AMQP thế nào để tránh hard-code cổng 5672?
4. `@DynamicPropertySource` cần chạy trước hay sau khi Spring tạo `ConnectionFactory`?
5. Khi nào có thể dùng `@ServiceConnection` thay cho `@DynamicPropertySource`?
6. Vì sao khai báo queue `nonDurable` chưa đủ để tự dọn tài nguyên sau test?
7. Tại sao `exclusive` queue có thể gây lỗi nếu test sử dụng nhiều connection?
8. Vì sao một vhost riêng theo suite chưa bảo đảm hai method trong cùng suite không tranh message?
9. Khi test thay đổi vhost nhưng Spring reuse ApplicationContext cũ, nguy cơ gì xảy ra?
10. Tại sao `Thread.sleep(1000)` là cách yếu để chờ một `@RabbitListener` xử lý xong?
11. Với retry/DLX, những tài nguyên nào phải mang tên riêng để không dính message test khác?
12. Vì sao một test cần xác minh broker restart hoặc resource alarms phải có broker riêng?

## 23. Ghi nhớ

**Kiểm thử RabbitMQ đáng tin cậy bắt đầu từ việc kiểm soát môi trường.** Testcontainers cấp broker với endpoint động; `@DynamicPropertySource` hoặc `@ServiceConnection` đưa connection details vào Spring trước khi ứng dụng kết nối. Broker riêng cho cô lập mạnh nhất; vhost riêng cô lập namespace AMQP; tên queue/exchange riêng giảm va chạm giữa test method trong một vhost.

Với Java/Spring AMQP, đừng chỉ làm test “gửi được một message”: hãy quản lý **lifecycle, ownership, cleanup, context cache, listener cạnh tranh, thời điểm ACK và eventual assertions**. Khi cần kiểm tra publisher confirms, retry, dead-letter hay quorum queue, sử dụng topology riêng và assert đúng mức bảo đảm. Một bộ integration test chất lượng phải chạy lặp được, không phụ thuộc thứ tự và không tác động tới tài nguyên của test khác.

## Tài liệu tham khảo

- [Spring Framework Test — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html)
- [Spring Boot — Testcontainers / Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Testcontainers Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
- [Testcontainers Java — JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Access Control / Permissions](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
