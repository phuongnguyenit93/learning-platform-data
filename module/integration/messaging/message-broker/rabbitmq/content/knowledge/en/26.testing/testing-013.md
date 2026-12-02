# Làm sạch tài nguyên và tránh kiểm thử ảnh hưởng dữ liệu môi trường khác

> **Chương:** Kiểm thử  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, Java, Spring AMQP/Spring Boot, JUnit 5 và Testcontainers. Trọng tâm là cô lập queue, exchange, binding, message và cấu hình broker để bài kiểm thử không làm thay đổi dữ liệu của ứng dụng hay các lần chạy khác.

## 1. Bài toán: một test xanh nhưng môi trường khác mất dữ liệu

Giả sử đội phát triển có queue `orders.created` trong môi trường tích hợp. Một bài test RabbitMQ thực hiện:

```java
rabbitAdmin.purgeQueue("orders.created", false);
rabbitTemplate.convertAndSend("", "orders.created", "test-order");
```

Nếu ứng dụng test kết nối nhầm vào broker chung, lệnh `purgeQueue` sẽ **xóa các message đang đợi** của dịch vụ khác. Nếu test sau đó gọi `deleteQueue("orders.created")`, cả queue, dữ liệu bên trong và các binding liên quan đều bị xóa. Test có thể vẫn chạy thành công nhưng làm gián đoạn hệ thống khác.

Các nguyên nhân thường gặp gồm dùng chung `localhost:5672`, đọc biến môi trường production trong CI, cố định tên queue giữa nhiều test, purge toàn bộ queue ở `@BeforeEach`, hoặc nhầm rằng `@Transactional` sẽ tự rollback thao tác trên RabbitMQ.

Đến cuối bài, bạn có thể:

1. Phân loại tài nguyên RabbitMQ mà bài test tạo hoặc có thể làm thay đổi.
2. Ưu tiên broker/vhost riêng, tên tài nguyên duy nhất và credentials giới hạn quyền.
3. Phân biệt `purgeQueue`, `deleteQueue`, `deleteExchange`, `removeBinding` và các cơ chế tự hết hạn.
4. Viết integration test Spring Boot + Testcontainers có **kiểm tra đúng broker** trước mọi thao tác thay đổi trạng thái.
5. Dọn tài nguyên trong `@AfterEach` kể cả khi assertion thất bại, đồng thời biết giới hạn của cleanup khi tiến trình bị kill.
6. Giảm nhiễu giữa các test chạy song song và thiết lập bằng chứng kiểm tra sự cô lập trong CI.

## 2. Những gì được xem là “tài nguyên” của bài test?

RabbitMQ không chỉ có các message. Một bài kiểm thử có thể để lại nhiều loại tài nguyên:

| Tài nguyên | Ví dụ | Nguy cơ nếu dùng chung |
| --- | --- | --- |
| Virtual host (vhost) | `/`, `/it-run-123` | Cùng vhost cho phép test thao tác nhầm queue/exchange khác |
| Exchange | `orders.events`, `it.routing.direct` | Thay binding làm đổi luồng sự kiện thật |
| Queue | `orders.created` | Purge/delete làm mất message; consumer khác có thể lấy dữ liệu test |
| Binding | `orders.events -> orders.created` | Test tạo hoặc xóa binding làm route sai |
| Message | `test-order-123` | Polling/`basic.get` tiêu thụ dữ liệu ngoài phạm vi test |
| Consumer | `@RabbitListener`, `basic.consume` | Consumer test cạnh tranh với consumer thật, ACK/NACK message |
| Connection/channel | Spring `CachingConnectionFactory` | Tốn tài nguyên broker; bỏ quên listener gây unacked/backlog |
| DLX/DLQ, retry queue | `orders.failed` | Thông điệp thử nghiệm lọt vào luồng cảnh báo/vận hành khác |
| Policy, user, permission | `set_policy`, quyền `configure` | Tác động toàn vhost, khó hoàn nguyên |
| Plugin/feature flag, cluster config | Federation, shovel, quorum settings | Ảnh hưởng hệ thống chia sẻ rộng hơn một test |

**Nguyên tắc sở hữu:** Mỗi tài nguyên phải có một **chủ sở hữu**, **phạm vi sống** và **quy trình xóa rõ ràng**. Bài test không được thao tác hủy dữ liệu nếu chưa chứng minh rằng tài nguyên thuộc chính lần chạy test hiện tại.

```mermaid
flowchart TD
    A["Bắt đầu integration test"] --> B{"Broker riêng của lần chạy?"}
    B -->|"Có"| C["Testcontainers / broker cô lập"]
    B -->|"Không"| D{"Vhost + quyền riêng đã được cấp?"}
    D -->|"Không"| E["Dừng test: thiếu cách ly"]
    D -->|"Có"| F["Tên resource có prefix run ID"]
    C --> F
    F --> G["Khai báo queue/exchange/binding riêng"]
    G --> H["Publish, consume, assert"]
    H --> I["Đóng consumer / cleanup đúng tên"]
    I --> J["Xác minh và hủy broker test"]
```

## 3. Ba tầng cô lập: broker, vhost và tên resource

| Tầng cô lập | Mức bảo vệ | Khi dùng |
| --- | --- | --- |
| **Broker riêng mỗi suite/run** | Mạnh nhất: không có dữ liệu kinh doanh khác trong broker | Integration test tự động, CI, kiểm thử lỗi và chaos |
| **Vhost riêng cho run** | Queue/exchange/binding được tách namespace theo vhost | Môi trường tích hợp chia sẻ broker nhưng cho phép cấp vhost |
| **Tên resource riêng** | Giảm xung đột tên và giúp chỉ xóa tài nguyên test sở hữu | Bảo vệ bổ sung ở mọi môi trường; **không thay cho** broker/vhost riêng |

Ưu tiên thứ tự: **dedicated broker → dedicated vhost → unique names**. Tên prefix `it.` không ngăn một client có quyền cao purge queue thật trong cùng vhost, vì vậy chỉ prefix chưa phải ranh giới bảo mật.

Một cách đặt tên có thể kiểm toán:

```text
it.<suite>.<runId>.<testId>.<resource>

it.cleanup.7a3e...d92.queue
it.cleanup.7a3e...d92.exchange
it.retry.7a3e...d92.dlq
```

Tên chỉ gồm ký tự không gây khó khăn cho topology và đủ ngắn để quan sát trên Management UI. Dùng `UUID` cho lần chạy hoặc từng test giúp tránh hai pipeline cùng đè queue. Không tái sử dụng tên queue production trong test kể cả khi payload được gắn `test=true`.

**Vhost riêng:** RabbitMQ quản lý exchange/queue/binding theo vhost, và người dùng phải được phân quyền tương ứng. Với broker dùng chung, tài khoản test chỉ được `configure/write/read` trong vhost test đã cấp. Việc tạo/xóa vhost là thao tác quản trị ở cấp broker; nên do pipeline provisioning quản lý, **không tự xóa vhost "/" hoặc vhost không thuộc run**. Tạo vhost tự động chỉ an toàn nếu có quyền sở hữu rõ ràng và cleanup ngay cả khi job CI thất bại.

## 4. Hiểu chính xác purge, delete và thời gian sống queue

### 4.1. Các thao tác Spring AMQP có thể làm mất dữ liệu

`AmqpAdmin` / `RabbitAdmin` có các phương thức:

| Thao tác | Tác động | Nên dùng trong test |
| --- | --- | --- |
| `purgeQueue(queueName, false)` | Xóa các message **đang chờ (ready)** khỏi queue; queue và binding vẫn tồn tại | Chỉ với queue test **đã xác minh quyền sở hữu** |
| `deleteQueue(queueName)` | Xóa queue và message của queue, loại bỏ binding liên quan | Dọn queue **do chính test tạo** |
| `deleteQueue(name, unused, empty)` | Yêu cầu broker chỉ xóa khi điều kiện `unused` / `empty` tương ứng đúng | Dọn có điều kiện; cần hiểu test failure có thể để queue không rỗng |
| `removeBinding(binding)` | Gỡ một binding cụ thể | Khi binding đó thuộc test, không dùng cho binding dùng chung |
| `deleteExchange(exchangeName)` | Xóa exchange, làm mất các binding liên quan | Dọn exchange chỉ do test tạo |
| `declareQueue` / `declareExchange` | Khai báo topology; có thể lỗi nếu arguments khác resource đã tồn tại | Dùng tên mới trên broker/vhost test |

**Không dùng `purgeQueue` như cách reset trạng thái của một queue production.** Nó không xóa message đã được broker giao nhưng đang `unacked`; những delivery đó có thể quay lại khi consumer mất kết nối. `purgeQueue` cũng không thể hoàn tác bằng `@Rollback` của database.

Trong Spring AMQP, `purgeQueue(queue, false)` chờ kết quả purge đồng bộ. Đừng đặt `noWait=true` ngay trước assertion rồi giả định message chắc chắn đã được xóa khi lệnh trả về.

### 4.2. Durable, auto-delete, exclusive và `x-expires` không giống nhau

| Thuộc tính | Hành vi chính | Giới hạn khi dọn test |
| --- | --- | --- |
| `durable=true` | Định nghĩa queue tồn tại qua broker restart | Không tự xóa sau test; cần delete hoặc hủy broker |
| `durable=false` | Queue không bền vững qua broker restart | Vẫn tồn tại nếu broker còn chạy; không bảo đảm tự dọn |
| `exclusive=true` | Queue thuộc một connection; broker xóa khi connection đóng | Connection cache có thể sống đến hết test suite; không tự xóa sau từng method |
| `autoDelete=true` | Queue đã từng có consumer, rồi consumer cuối rời đi, sẽ bị xóa | Queue chỉ được poll bằng `basic.get`, chưa từng có consumer, có thể **không bị auto-delete** |
| `x-expires` | Broker xóa queue sau thời gian đủ lâu **không được sử dụng** | Không xóa đúng tức thì khi hết hạn; không dùng thay cho cleanup chủ động |
| Message TTL (`x-message-ttl`) | Message hết hạn trong queue | **Không xóa queue hoặc binding** |
| `AnonymousQueue` của Spring | Queue tên duy nhất, thường transient/exclusive/auto-delete | Tốt cho một số listener/reply; cần hiểu lifecycle và việc consumer đang chạy |

Theo RabbitMQ, `auto-delete` kích hoạt sau khi queue **đã từng có consumer**, rồi consumer cuối cùng bị hủy. Nếu bài test chỉ dùng `RabbitTemplate.receiveAndConvert(queueName)` (polling bằng `basic.get`), `autoDelete` có thể không bao giờ kích hoạt. `x-expires` áp dụng cho trạng thái queue không được sử dụng; hoạt động declare hoặc `basic.get` có thể gia hạn thời hạn.

Ví dụ tạo queue tạm dùng cho listener trong **broker test**:

```java
Queue transientQueue = QueueBuilder
        .nonDurable("it.listener." + UUID.randomUUID())
        .exclusive()
        .autoDelete()
        .build();
rabbitAdmin.declareQueue(transientQueue);
```

Queue `exclusive` chỉ được dùng bởi **connection đã khai báo** và thường phù hợp kiểu tên được broker sinh để tránh race. Với các bài test dùng nhiều connection, cần kiểm tra chính xác phạm vi connection. Trong ví dụ chính của bài, ta chọn **queue durable nhưng nằm trong container riêng** và xóa tường minh để chứng minh việc cleanup không phụ thuộc thuộc tính queue.

## 5. Vì sao Testcontainers là lựa chọn mặc định cho integration test?

Testcontainers khởi tạo RabbitMQ riêng cho vòng đời test suite. Nó giúp:

- Không phụ thuộc RabbitMQ đang chạy trên laptop hoặc broker tích hợp đang có dữ liệu thật.
- Có host/port AMQP được ánh xạ **động**; không hardcode `localhost:5672`.
- Tạo vhost, user, queue và exchange bên trong container mà không đụng môi trường ngoài.
- Dừng và thu hồi container sau suite, kể cả khi assertion thất bại thông thường.
- Chạy cùng phiên bản RabbitMQ mong muốn trong laptop và CI.

**Chốt về quyền truy cập:** Testcontainers kiểm soát tài nguyên Docker, còn Spring Boot `@ServiceConnection` nối ứng dụng test vào container đó. Ta vẫn nên kiểm tra endpoint trước khi chạy bất cứ lệnh `delete/purge` nào, vì cấu hình custom hoặc biến môi trường có thể gây ngộ nhận.

Dùng Spring Boot 3.5, Java 17+, JUnit 5, Testcontainers **1.x** để các dependency và import của ví dụ thống nhất. `build.gradle` (giả sử Spring Boot plugin/dependency management đã được cấu hình):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:rabbitmq'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

`spring-boot-starter-amqp` ở Spring Boot 3.5 dùng RabbitMQ AMQP 0-9-1; với Spring Boot 4.2+, dùng starter phù hợp là `spring-boot-starter-rabbitmq`. Testcontainers 2.x thay đổi module và package ở một số lớp: cần chọn dependency và import theo BOM đúng phiên bản, tránh sao chép package 1.x vào dự án 2.x.

## 6. Ví dụ hoàn chỉnh: test tạo tài nguyên riêng và dọn chắc chắn

Ví dụ sau dùng broker Testcontainers duy nhất cho class, nhưng **mỗi test method** nhận một tên exchange và queue mới qua UUID. Không có `@RabbitListener` trong test này, để việc đọc bằng `receiveAndConvert` không bị consumer khác tranh message.

Lớp `RabbitResourceIsolationTest.java`:

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(classes = RabbitResourceIsolationTest.TestApp.class)
class RabbitResourceIsolationTest {

    @Container
    @ServiceConnection
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4-management");

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApp {
    }

    @Autowired
    AmqpAdmin admin;

    @Autowired
    RabbitTemplate rabbitTemplate;

    private String exchangeName;
    private String queueName;

    // Chỉ true sau khi kiểm tra đúng broker của Testcontainers.
    private boolean targetVerified;

    private void verifyTargetBroker() {
        if (!rabbit.isRunning()) {
            throw new IllegalStateException(
                    "Refusing RabbitMQ operation: test container not running");
        }

        if (!(rabbitTemplate.getConnectionFactory()
                instanceof CachingConnectionFactory connectionFactory)) {
            throw new IllegalStateException(
                    "Refusing operation: unexpected ConnectionFactory");
        }

        // Dành cho fixture một host/port, không dùng custom addresses/router.
        assertThat(connectionFactory.getHost())
                .isEqualTo(rabbit.getHost());
        assertThat(connectionFactory.getPort())
                .isEqualTo(rabbit.getAmqpPort());
    }

    @BeforeEach
    void createOwnedResources() {
        verifyTargetBroker(); // Fail closed trước lệnh declare/delete.

        String id = UUID.randomUUID().toString().replace("-", "");
        String prefix = "it.cleanup." + id;
        exchangeName = prefix + ".exchange";
        queueName = prefix + ".queue";
        targetVerified = true;

        DirectExchange exchange =
                new DirectExchange(exchangeName, true, false);
        Queue queue = QueueBuilder.durable(queueName).build();

        admin.declareExchange(exchange);
        admin.declareQueue(queue);
        admin.declareBinding(
                BindingBuilder.bind(queue)
                        .to(exchange).with("item.created"));
    }

    @Test
    void routesOnlyToQueueOwnedByThisTest() {
        String payload = "event-" + UUID.randomUUID();

        rabbitTemplate.convertAndSend(
                exchangeName, "item.created", payload);

        Object actual =
                rabbitTemplate.receiveAndConvert(queueName, 3_000L);

        assertThat(actual).isEqualTo(payload);
    }

    @Test
    void eachMethodUsesFreshTopology() {
        assertThat(exchangeName).startsWith("it.cleanup.");
        assertThat(queueName).startsWith("it.cleanup.");
        assertThat(admin.getQueueProperties(queueName))
                .isNotNull();
    }

    @AfterEach
    void deleteOnlyWhatThisTestCreated() {
        if (!targetVerified) {
            // Nếu @BeforeEach fail trước khi verify thì không xóa gì.
            return;
        }

        // Kiểm tra lại đích trước các thao tác phá hủy.
        verifyTargetBroker();

        if (!exchangeName.startsWith("it.cleanup.")
                || !queueName.startsWith("it.cleanup.")) {
            throw new IllegalStateException(
                    "Refusing cleanup of unowned RabbitMQ resources");
        }

        // Xóa queue trước, sau đó xóa exchange, kể cả khi xóa queue lỗi.
        try {
            if (!admin.deleteQueue(queueName)) {
                throw new IllegalStateException(
                        "Cannot delete owned queue " + queueName);
            }
        } finally {
            if (!admin.deleteExchange(exchangeName)) {
                throw new IllegalStateException(
                        "Cannot delete owned exchange " + exchangeName);
            }
        }
    }
}
```

### 6.1. Vì sao mã này an toàn hơn purge queue cố định?

- `@ServiceConnection` đưa host/port của RabbitMQContainer vào auto-configuration Spring Boot, nên không phải lấy `spring.rabbitmq.host` từ môi trường ngoài.
- `verifyTargetBroker` kiểm tra container đang chạy và `CachingConnectionFactory` của template trỏ tới **cùng host/port được ánh xạ** trước khi declare hoặc delete.
- Mỗi method tạo tên có UUID, tránh xung đột giữa test khác đang chạy song song.
- `@AfterEach` luôn được JUnit gọi sau method test, kể cả khi assertion thất bại thông thường.
- `targetVerified` ngăn cleanup chạy khi preflight chưa thành công.
- Cleanup xóa **chỉ những tên do method sở hữu**, theo thứ tự queue rồi exchange.
- Testcontainers dừng broker riêng sau suite; đây là lớp thu hồi tài nguyên thứ hai nếu test bị gián đoạn.

**Giới hạn bảo vệ:** So sánh `getHost()`/`getPort()` chỉ phù hợp fixture `CachingConnectionFactory` đơn địa chỉ ở ví dụ. Với `addresses`, connection factory routing, proxy, TLS hoặc configurer riêng, những getter này có thể không phản ánh toàn bộ endpoint thực tế. Khi dùng cấu hình tùy biến, phải kiểm tra endpoint/vhost/identity của connection thật hoặc thiết kế một fixture chỉ cho phép kết nối vào mạng/container test. Không coi kiểm tra chuỗi host/port là cơ chế bảo mật tổng quát.

**Giới hạn thực thi:** Ví dụ được viết cho môi trường Spring Boot 3.5 + Testcontainers 1.x; cần biên dịch và chạy trên dự án thật để xác minh dependency/BOM. Bài STEP 4 tập trung soạn kiến thức; kết quả test được mô tả là **kỳ vọng**, không phải kết quả vừa chạy.

### 6.2. Nếu chỉ muốn dùng một queue tạm được broker cấp tên

Khi không cần binding tên cố định, `RabbitAdmin.declareQueue()` có thể tạo queue **server-named**, exclusive/auto-delete/non-durable. Dùng giá trị trả về thay vì đoán queue name:

```java
import org.springframework.amqp.core.Queue;

Queue created = admin.declareQueue();
if (created == null) {
    throw new IllegalStateException("Queue declaration failed");
}
String actualQueueName = created.getActualName();

try {
    rabbitTemplate.convertAndSend("", actualQueueName, "test-only");
    // Assert dựa trên actualQueueName.
} finally {
    // Chỉ khi broker/test identity đã được xác minh:
    admin.deleteQueue(actualQueueName);
}
```

Chỉ dùng ví dụ trên với admin kết nối **broker test**. Queue exclusive bị ràng buộc với connection khai báo; nếu test sử dụng nhiều connection factory hoặc connection được tạo lại, có thể gặp `RESOURCE_LOCKED`. Với topology fanout/topic, có thể bind queue được cấp tên tới exchange riêng của test.

## 7. Cleanup phải chạy sau assertion thất bại

Một test thường có nhiều điểm có thể ném exception: declare, publish, receive, convert, assertion, callback. Vì vậy, **không đặt delete sau assertion như dòng cuối cùng của method**:

```java
@Test
void fragileTest() {
    admin.declareQueue(new Queue("shared.queue"));
    rabbitTemplate.convertAndSend("", "shared.queue", "payload");

    assertThat(someResult()).isEqualTo("expected");

    admin.deleteQueue("shared.queue"); // Bị bỏ qua nếu assertion lỗi!
}
```

Đặt cleanup ở `@AfterEach` hoặc khối `finally`, đồng thời tạo tài nguyên **sau khi đã xác minh môi trường**. Nếu setup thất bại giữa lúc khai báo exchange và queue, teardown vẫn nên cố dọn phần đã tạo: trong ví dụ chính, `targetVerified=true` trước các lệnh declare và hai tên đã được lưu trước khi gọi broker.

Tuy nhiên, một test process bị kill bằng `SIGKILL` hoặc máy CI mất điện sẽ không chạy `@AfterEach`. Đây là lý do cần một lớp cô lập mạnh hơn ở ngoài ứng dụng: container có vòng đời được quản lý, vhost riêng có hạn sử dụng, hoặc job thu gom tài nguyên test theo **run ID được cấp**. Không dùng job cleanup tìm tất cả queue có chữ `test` rồi xóa, vì dễ xóa nhầm tài nguyên do người khác sở hữu.

### 7.1. Có cần assert thao tác delete thành công?

Nếu cleanup thất bại, nên hiển thị **lỗi cleanup** thay vì âm thầm bỏ qua. Test có thể pass chức năng nhưng fail cleanup; pipeline cần nhìn thấy nguồn tài nguyên còn lại. Ví dụ dùng kết quả boolean của `deleteQueue` và `deleteExchange` để báo lỗi.

Trong code mẫu, nếu cả xóa queue và xóa exchange đều ném lỗi, exception phát sinh từ `finally` có thể che exception ban đầu. Trong test framework production, dùng bộ quản lý cleanup thu thập mọi lỗi rồi báo gộp/suppressed exception; vẫn giữ nguyên nguyên tắc không thao tác quá phạm vi sở hữu.

### 7.2. Không tự động hồi sinh topology sau khi xóa

`RabbitAdmin` có khả năng khai báo lại các bean `Declarable` trong Spring ApplicationContext khi connection được thiết lập mới. Nếu topology test được khai báo thành singleton `@Bean Queue/Exchange/Binding` rồi bạn xóa thủ công trong `@AfterEach`, một lần reconnect sau đó có thể **khai báo lại** đối tượng tưởng đã xóa.

Đối với tài nguyên tạm chỉ tồn tại trong một test method, tạo bằng `admin.declareQueue`/`admin.declareExchange` trực tiếp như ví dụ và **không** đồng thời cung cấp thành các bean persistent. Nếu đã bật `redeclareManualDeclarations` hoặc có admin custom ghi nhớ khai báo runtime, cần kiểm tra chính sách trước khi quyết định xóa. Trên broker Testcontainers, việc dừng container cuối suite giúp xóa sạch những topology còn tồn tại.

## 8. Những biện pháp chưa đủ để chứng minh cách ly

| Biện pháp | Vì sao chưa đủ? | Cách bổ sung |
| --- | --- | --- |
| `@ActiveProfiles("test")` | Test profile vẫn có thể đọc secret/override broker thật | Dedicated broker/endpoint và guard |
| `@Transactional` + `@Rollback` | Rollback DB không hoàn tác message đã publish, ACK, purge hay declare | Tách broker/vhost và cleanup RabbitMQ riêng |
| `@DirtiesContext` | Đóng Spring context **không tự xóa** mọi queue/exchange durable trên broker | Delete resource thuộc test hoặc hủy container |
| `autoDelete=true` | Queue chưa từng có consumer có thể không được tự xóa | Explicit cleanup hoặc queue TTL phù hợp |
| `durable=false` | Queue vẫn tồn tại khi broker đang chạy | Explicit delete hoặc hủy broker |
| `message TTL=5s` | Chỉ message hết hạn; exchange/queue/binding vẫn tồn tại | Queue TTL hoặc delete |
| Đặt tên `test.queue` | Hai pipeline chạy song song vẫn dùng chung tên | Prefix + run ID / UUID |
| Chỉ `purgeQueue` ở `@BeforeEach` | Phá dữ liệu nếu target sai; unacked không bị purge | Tạo queue mới, không purge shared queue |
| Assert test method pass | Không kiểm tra resource còn sót, khác với cleanup pass | Teardown + kiểm chứng rò rỉ resource |

**Lưu ý:** RabbitMQ queue `auto-delete` và `x-expires` phục vụ lifecycle của queue, không bảo đảm message đã được consumer xử lý thành công. Các cấu hình retry, dead-letter và quorum queue có các điều kiện riêng; không dùng chúng như cơ chế cleanup tổng quát.

## 9. Kiểm thử song song và tránh nhiễu chéo

Hai test chạy cùng lúc sẽ dễ lẫn dữ liệu nếu:

- Cả hai dùng một queue tên `it.orders.queue`.
- Một test purge queue trong lúc test kia chờ message.
- Hai listener cùng nhận từ queue; một listener lấy message mà test kia đang assert.
- Một test thay binding hoặc xóa exchange trong khi test kia publish.
- Callback `RabbitTemplate.setReturnsCallback(...)` bị ghi đè trong context chia sẻ.
- Test dùng một vhost chung và cùng khai báo policy hay DLX mặc định.

Cách xử lý:

1. **Mỗi test method** có UUID/prefix riêng nếu thay đổi topology hoặc cần kiểm tra queue rỗng.
2. **Mỗi suite/run** có broker/vhost riêng khi test phá hủy hoặc mô phỏng lỗi.
3. Không bật listener nghiệp vụ consume queue mà test đang dùng để kiểm tra routing thô. Nếu cần test listener, mỗi test có queue riêng và instance/consumer được quản lý vòng đời.
4. Khi publish, gắn `messageId` hoặc `correlationId` độc nhất để xác định message thuộc test nào.
5. Với kiểm thử song song, không dùng biến static mutable lưu `queueName`/`exchangeName` chung giữa các method.
6. Nếu cần test crash/recovery/chaos, một broker/container **riêng cho test đó**, không chia sẻ với suite chạy bình thường.
7. Không dùng `Thread.sleep(500)` để đồng bộ hóa cleanup; dùng latch/event, bounded receive và các điều kiện quan sát có timeout.

Ví dụ lỗi đua:

```text
Test A: publish A --> queue=it.shared
Test B: purge it.shared
Test A: receive timeout
Test B: publish B --> it.shared
Test A: receive B -> assertion sai

Nguyên nhân gốc: hai bài test sở hữu cùng queue.
```

Một bảng định danh resource theo test run nên được ghi log có kiểm soát (run ID, queue, exchange, vhost test). Nó giúp truy vết cleanup lỗi nhưng không được lộ credentials.

## 10. Nếu bắt buộc dùng broker tích hợp chung

Có tổ chức chưa thể tạo container trong CI. Khi đó, không tự ý dùng tài khoản có quyền trên `/` production và cố gắng “dọn cẩn thận”. Cần thiết kế **vhost riêng cho pipeline**:

```text
RabbitMQ broker tích hợp
    /app-shared          <- các dịch vụ tích hợp chung
    /it-run-20261128-a   <- run A, user A giới hạn quyền
    /it-run-20261128-b   <- run B, user B giới hạn quyền
```

Quy trình tối thiểu:

- Pipeline **provision** vhost test và user test tách biệt; ghi lại tên vhost, run ID và owner.
- User test chỉ có quyền `configure/write/read` trong vhost của run. Nếu có thể, giới hạn regex tài nguyên chỉ tới prefix `it.<runId>.`.
- Test chỉ nhận URI/credentials của vhost đã cấp và có guard fail closed nếu thiếu/mismatch.
- Tạo resource có prefix tương ứng, dọn chúng theo danh sách sở hữu. Khi run kết thúc, pipeline teardown vhost **đúng ID** của run.
- Khi pipeline chết, một job quản trị riêng thu gom vhost test quá hạn dựa trên metadata/registry tin cậy, có log/audit. Không match toàn broker bằng prefix chung `test`.
- Cấm thử nghiệm `purgeQueue`, `deleteExchange`, `delete_vhost` hoặc policy toàn cục trên môi trường chung ngoài phạm vi được cấp.

RabbitMQ AMQP 0-9-1 không cung cấp lệnh tạo vhost trực tiếp cho client bình thường; việc provision vhost thực hiện qua công cụ quản trị/Management API với quyền phù hợp. Đừng nhúng credentials quản trị broker vào test code của mỗi nhóm.

Nếu không thể cấp vhost riêng lẫn user test giới hạn quyền, chỉ thực hiện unit test/in-process và báo rõ integration test không có môi trường an toàn để chạy.

## 11. Dữ liệu thử nghiệm và rủi ro ở consumer

Ngay cả khi không purge/delete, test vẫn có thể **tiêu thụ dữ liệu môi trường khác**:

```java
// Nếu orders.created là queue chung, đây là một hành động thay đổi trạng thái!
Object event = rabbitTemplate.receiveAndConvert("orders.created");
```

`receiveAndConvert` đọc và nhận message từ queue; đó không phải thao tác xem trước. Delivery có thể được ACK, khiến consumer nghiệp vụ không còn cơ hội xử lý. Tương tự, một `@RabbitListener(queues = "orders.created")` trong context test có thể trở thành competing consumer với dịch vụ thật.

Cách kiểm thử an toàn:

- Tạo queue **riêng** và bind với exchange **riêng** trên broker test.
- Không đặt listener test vào queue production, kể cả chỉ để log.
- Không dùng dữ liệu người dùng thật hoặc payload production nếu không cần thiết; tạo sự kiện tổng hợp có ID riêng.
- Nếu test cần đọc một mẫu từ hệ thống chia sẻ, dùng API quan sát/metric hoặc bản sao dữ liệu được cấp phép, không `basic.get` trực tiếp trên queue nghiệp vụ.
- Nếu test lỗi retry/DLQ, dùng DLQ, retry queue, delay exchange của **run**, tránh đẩy message thử nghiệm vào luồng báo động thật.
- Nếu test publisher confirm/return, kiểm tra correlation ID và chỉ dùng exchange/queue trong vhost test; không đưa request thử vào fanout exchange thật.

Đặc biệt, `AcknowledgeMode.NONE`, `AUTO` hay `MANUAL` chỉ quyết định thời điểm ACK, **không biến việc đọc queue thành read-only**.

## 12. Dọn đúng cách cho DLQ, retry, TTL và quorum queue

Các bài reliability thường tạo nhiều resource liên quan nhau:

```mermaid
flowchart LR
    P["Producer test"] --> X{{"it.main.exchange"}}
    X --> Q[("it.main.queue")]
    Q -->|"reject requeue=false"| DX{{"it.dead.exchange"}}
    DX --> DQ[("it.dead.queue")]
    DQ -->|"optional retry flow"| RX{{"it.retry.exchange"}}
    RX --> RQ[("it.retry.queue")]
```

Một lần test có thể tạo tới ba exchange, ba queue và các binding. Chỉ xóa queue chính sẽ còn lại DLQ, retry queue và exchange cũ.

Đề xuất quản lý **registry tài nguyên sở hữu**, không hardcode lại tên khi cleanup:

```java
// Pseudocode: chỉ minh họa nguyên tắc registry.
Deque<String> ownedQueues = new ArrayDeque<>();
Deque<String> ownedExchanges = new ArrayDeque<>();

// Khi declare thành công hoặc có thể đã thành công ở broker:
ownedExchanges.push(exchangeName);
admin.declareExchange(exchange);
ownedQueues.push(queueName);
admin.declareQueue(queue);

// @AfterEach trên broker test đã xác minh:
// 1. Dừng/đóng consumer của run.
// 2. Xóa các queue được tạo.
// 3. Xóa các exchange.
// 4. Ghi lại lỗi cleanup và không xóa tài nguyên không thuộc registry.
```

Nếu dùng queue type **quorum**, không giả định nó hỗ trợ mọi tổ hợp `exclusive`, `auto-delete` như classic queue. Quorum queue là queue bền vững, không dành cho kiểu queue tạm chỉ phục vụ một request. Khi test quorum, tạo tên riêng trên broker/cluster thử nghiệm rồi xóa đúng resource theo lifecycle của test.

`x-expires` có ích như **lớp thu hồi dự phòng** cho queue test lâu không dùng, nhưng chỉ xóa queue khi broker xác định nó unused đủ thời gian; không xóa chắc chắn đúng thời điểm assertion xong. Đặt chính sách queue TTL của vhost test với phạm vi rõ ràng; tuyệt đối không đặt policy regex `.*` lên môi trường chung nếu không được phân quyền và phê duyệt cho toàn vhost đó.

Nếu dùng message TTL, message expire có thể dead-letter sang DLQ, khiến dữ liệu test vẫn còn ở broker dưới queue khác. Cleanup phải xét toàn bộ tuyến dead-letter.

## 13. Kiểm soát chạy test và CI

Một pipeline integration test đáng tin cậy gồm các bước kiểm soát phạm vi:

| Thời điểm | Việc cần bảo đảm | Bằng chứng |
| --- | --- | --- |
| Trước test | Container/vhost test đã khởi tạo, credentials tách biệt | Container ID, mapped endpoint, vhost |
| Trước declare/publish | Đích connection đúng môi trường và đúng chủ sở hữu | Guard thành công, run ID rõ |
| Trước purge/delete | Tên resource nằm trong registry của run | Tên chính xác, không dựa trên wildcard |
| Trong test | Không có consumer ngoài test tranh queue; callback tách biệt | Consumer count, correlation ID |
| Sau từng method | Queue/exchange của method được xóa hoặc báo lỗi cleanup | Teardown result |
| Sau suite | Container/vhost test được thu hồi | Testcontainers lifecycle hoặc provisioner |
| Sau sự cố CI | Không còn resource stale vượt quá chính sách giữ | Job cleanup theo run ID, audit |

Một số biện pháp triển khai hữu ích:

- Tách task `unitTest` và `integrationTest`; integration test có Docker requirement rõ ràng và chỉ đọc môi trường test.
- Không dùng test container `withReuse(true)` trong CI nếu mục tiêu là mỗi pipeline có broker sạch hoàn toàn.
- Giữ image/tag RabbitMQ được kiểm soát thay vì tự động đổi sang `latest`; xem xét cập nhật định kỳ có chủ ý.
- Khi chạy pipeline song song, không dùng chung vhost, queue hay callback namespace.
- Thu hồi container thuộc run hiện tại, không gọi `docker system prune` hoặc xóa toàn bộ container trên máy CI dùng chung.
- Chỉ export log và test report đã lọc; không đưa password/URI có credentials vào artifact.
- Khi broker test không tạo được hoặc guard không khớp, **fail test**; không fallback sang RabbitMQ đang chạy ở `localhost:5672`.

**Vì sao không rollback bằng restart context?** Spring context reset có thể đóng connection/consumer nhưng không hoàn tác dữ liệu đã publish. RabbitMQ có thể giữ durable queues và messages sau khi ứng dụng test thoát. Vì vậy cleanup của resource broker phải được xem như một phần của thiết kế test, không chỉ là việc đóng Spring.

## 14. Quan sát rò rỉ tài nguyên sau test

Một suite có thể pass nhưng vẫn tạo ngày càng nhiều queue trên broker test được giữ lâu. Nên thu thập:

| Metric hoặc tín hiệu | Ý nghĩa khi tăng bất thường |
| --- | --- |
| Số queue/exchange có prefix run đã kết thúc | Tài nguyên không được delete hoặc job cleanup thất bại |
| Queue `messages_ready` còn sau test | Dữ liệu test chưa được xử lý/dọn |
| Queue `messages_unacknowledged` | Consumer còn active hoặc ACK bị treo |
| Số consumer/connection còn sống | Listener không được stop hoặc context không đóng |
| `RESOURCE_LOCKED` | Queue exclusive đang bị connection khác sử dụng |
| `PRECONDITION_FAILED` | Test tái sử dụng tên queue với arguments không khớp |
| `ACCESS_REFUSED` | Sai vhost, user thiếu quyền hoặc test trỏ nhầm môi trường |
| CI cleanup failures | Test logic có thể đã pass nhưng resource bị rò rỉ |

**Không dùng danh sách queue production để “kiểm chứng” cleanup** nếu test không có quyền quan sát dữ liệu đó. Trên broker Testcontainers, có thể lấy thông tin từ Management API hoặc `AmqpAdmin.getQueueProperties` cho các queue tên cụ thể thuộc run. Sau khi `deleteQueue`, `getQueueProperties` có thể trả `null` khi queue không còn; nếu nó ném exception do mất kết nối, xử lý thành lỗi infrastructure thay vì tuyên bố cleanup pass.

Nếu cần đo đầy đủ exchange/binding còn sót, dùng Management API với credential chỉ trong vhost test hoặc quan sát broker/container test. Không dùng quyền admin rộng chỉ để assert một queue đã xóa.

## 15. Thí nghiệm thực hành có tiêu chí kiểm chứng

### Thí nghiệm A — mỗi test method có queue riêng

1. Chạy `RabbitResourceIsolationTest` với Docker/Testcontainers.
2. Thêm log `exchangeName`/`queueName` không chứa credential.
3. Kiểm tra hai test method có UUID khác nhau và mỗi method nhận đúng payload.
4. Khi mỗi method kết thúc, xác nhận queue/exchange tương ứng không còn trong broker test.

**Đạt:** Không có tên resource bị tái sử dụng giữa hai method, không còn queue/exchange của method trước.

### Thí nghiệm B — assertion thất bại vẫn cleanup

Thêm một method trong broker Testcontainers:

```java
@Test
void intentionallyFailsToExerciseTeardown() {
    rabbitTemplate.convertAndSend(
            exchangeName, "item.created", "from-failing-test");

    assertThat("actual").isEqualTo("expected"); // Thất bại có chủ đích.
}
```

Sau khi test báo đỏ, kiểm tra teardown `@AfterEach` vẫn chạy và xóa queue/exchange thuộc test. Xóa hoặc disable thí nghiệm này khỏi suite chính sau khi quan sát xong.

**Đạt:** Test thất bại vì assertion nhưng không để lại queue/exchange của nó.

### Thí nghiệm C — kiểm tra fail-closed khi đích không hợp lệ

Trong **fixture test cô lập**, cố ý cấu hình `RabbitTemplate` dùng endpoint không trùng Testcontainers. Gọi `verifyTargetBroker()` trước khi declare. Đảm bảo test dừng, không thực hiện delete hay purge. Chỉ thử bằng broker giả hoặc container test thứ hai; **không** dùng credentials/môi trường thật để “thử xóa nhầm”.

**Đạt:** Guard ngăn thao tác thay đổi trạng thái ngay khi phát hiện sai target.

### Thí nghiệm D — hai test chạy song song

Chạy hai method độc lập, mỗi method tạo UUID resource riêng. Publish vào queue của từng method với payload chứa run ID riêng, kiểm tra nhận đúng. Sau đó so sánh với thiết kế lỗi dùng tên queue cố định để giải thích race, không cần tạo thao tác purge phá hủy thật.

**Đạt:** Không có message lẫn, không có test xóa tài nguyên của test khác.

### Thí nghiệm E — auto-delete khác explicit deletion

Tạo một queue `autoDelete=true` không có consumer, chỉ dùng `receiveAndConvert`; quan sát việc không thể dựa vào auto-delete để nó tự biến mất. Dùng `admin.deleteQueue` **trên queue test đó** để thu hồi. Lặp lại với exclusive queue do broker cấp tên và đóng connection riêng, giải thích điều kiện vòng đời khác nhau.

**Đạt:** Nêu được điểm khác giữa auto-delete, exclusive, queue TTL và thao tác delete chủ động.

### Thí nghiệm F — DLQ/retry cleanup

Tạo một tập queue chính, retry queue, DLQ và hai exchange với prefix của run. Đẩy một message lỗi vào DLQ; kiểm tra registry tài nguyên rồi teardown tất cả. Sau suite, xác nhận không còn message test trong bất kỳ queue nào thuộc run.

**Đạt:** Không chỉ dọn queue chính rồi bỏ lại DLQ/retry queue.

## 16. Tình huống lựa chọn chiến lược

| Tình huống | Chiến lược nên chọn | Không nên làm |
| --- | --- | --- |
| Unit test publisher gọi đúng exchange/key | Mock `RabbitTemplate` hoặc test unit | Khởi động broker rồi purge queue thật |
| Integration test direct/topic/fanout | Testcontainers, queue/exchange unique mỗi test | Dùng exchange chung và thay binding |
| Kiểm thử listener và ACK | Queue riêng, listener test riêng, bounded wait | Gắn listener test lên queue business |
| Test retry và DLQ | Broker/vhost cô lập, đầy đủ retry/DLQ namespace | Dùng DLQ đang phục vụ cảnh báo khác |
| Test quorum failover, kill node | Cluster thử nghiệm riêng có thể phá hủy | Dừng node trong cluster dùng chung |
| CI không có Docker nhưng có broker tích hợp | Vhost test được cấp và user giới hạn quyền | Fallback sang vhost `/` mặc định |
| Chạy parallel nhiều test/suite | UUID/prefix theo run và ownership registry | `purgeQueue("test.queue")` ở `@BeforeEach` |
| Dữ liệu test cần lưu để debug | Giữ broker/container test theo run và thời hạn rõ | Không xóa resource shared để “reset” |
| Pipeline bị kill giữa teardown | Container lifecycle + janitor dựa run ID | Quét wildcard xóa mọi queue có từ `test` |

## 17. Câu hỏi tự kiểm tra

1. Vì sao `@Transactional` và `@Rollback` không hoàn tác một lệnh `RabbitAdmin.purgeQueue`?
2. `purgeQueue` ảnh hưởng `messages_ready` hay cả các message `unacked`?
3. Điều gì có thể xảy ra khi hai bài test dùng cùng queue cố định và một bài purge ở `@BeforeEach`?
4. Vì sao đặt prefix `it.` chưa đủ để bảo vệ dữ liệu khi tài khoản có quyền trên vhost chung?
5. `durable=false` có bảo đảm queue tự xóa ngay sau test không?
6. Queue `autoDelete=true` nhưng chưa bao giờ có consumer có chắc bị xóa không?
7. Khi nào nên dùng queue `exclusive` hoặc server-generated name?
8. Vì sao message TTL không tự dọn exchange và binding?
9. `@DirtiesContext` có bảo đảm mọi durable queue do test khai báo được xóa không?
10. Khi `@BeforeEach` khai báo exchange thành công nhưng queue khai báo thất bại, teardown nên xử lý thế nào?
11. Nếu test fail do sai broker endpoint, cleanup nên xóa tài nguyên nào?
12. Điều gì có thể xảy ra khi test `receiveAndConvert("orders.created")` trên queue được dịch vụ thật sử dụng?
13. Vì sao phải kiểm tra tất cả DLQ/retry queue của run thay vì chỉ queue chính?
14. Testcontainers static container chia sẻ trong class có an toàn cho parallel method không? Còn cần điều kiện gì?
15. Khi test gặp `PRECONDITION_FAILED` lúc declare một tên queue cũ, nên kiểm tra điều gì trước khi “dọn” bằng cách xóa queue?
16. Khi nào cần vhost riêng dù đã có Testcontainers, và ai được quyền tạo/xóa vhost?
17. Một pipeline cleanup bị mất kết nối trước khi xóa resource sẽ để lại trạng thái gì; nên phát hiện ra sao?
18. Nếu broker tạm không có sẵn, tại sao việc fallback tới `localhost:5672` có thể nguy hiểm?

## Tài liệu tham khảo

- [Spring AMQP — Configuring the Broker (RabbitAdmin / AmqpAdmin)](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Asynchronous Consumer and Auto-delete Queues](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot 3.5 — Testcontainers and @ServiceConnection](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html)
- [Spring AMQP 3.2 — AbstractConnectionFactory getHost / getPort](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/AbstractConnectionFactory.html)
- [RabbitMQ — Queues: Exclusive and Auto-delete](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — TTL and Queue Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Access Control: Users and Permissions](https://www.rabbitmq.com/docs/access-control)
- [Testcontainers for Java — RabbitMQ module](https://java.testcontainers.org/modules/rabbitmq/)
