# RabbitAdmin và thời điểm tự động khai báo tài nguyên

## 1. Mục tiêu bài học và vấn đề cần giải quyết

Khi lập trình RabbitMQ với Spring Boot, bạn có thể khai báo `Queue`, `TopicExchange` và `Binding` dưới dạng Spring bean, khởi chạy ứng dụng rồi thấy những tài nguyên này xuất hiện trên RabbitMQ Management UI. Điều dễ gây hiểu nhầm là **Spring tạo bean trong JVM** và **RabbitMQ tạo exchange/queue/binding trên broker** là hai hoạt động khác nhau, không nhất thiết xảy ra cùng lúc.

`RabbitAdmin` là thành phần Spring Rabbit thực hiện các lệnh khai báo topology với RabbitMQ. Hiểu *khi nào* `RabbitAdmin` chạy quan trọng khi ứng dụng khởi động trước broker, khi hệ thống có nhiều service cùng khai báo một queue, hoặc khi cập nhật một queue từ classic sang quorum.

Trong chương **Spring Boot và topology** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, bài học kết nối phần cấu hình Spring AMQP với exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, retry, dead-letter và các chủ đề vận hành, bảo mật phía sau.

Sau bài này, bạn có thể:

1. Giải thích nhiệm vụ của `RabbitAdmin` và sự khác nhau giữa **định nghĩa bean** với **khai báo tài nguyên trên broker**.
2. Xác định sự kiện thường kích hoạt khai báo tự động: **kết nối RabbitMQ được tạo qua `CachingConnectionFactory`**.
3. Thiết lập topology bằng `@Bean`, xác minh kết quả, và gọi `RabbitAdmin.initialize()` khi cần điều khiển việc khai báo.
4. Phân biệt `spring.rabbitmq.dynamic`, `RabbitAdmin.autoStartup`, `Declarable.shouldDeclare` và `explicitDeclarationsOnly`.
5. Chẩn đoán khai báo trùng, lỗi `PRECONDITION_FAILED`, thiếu quyền cấu hình và tình huống tài nguyên chỉ tồn tại sau khi ứng dụng bắt đầu gửi/nhận message.

## 2. `RabbitAdmin` là gì?

`org.springframework.amqp.rabbit.core.RabbitAdmin` là một implementation của interface `AmqpAdmin` trong Spring AMQP/Spring Rabbit. Nó dùng Spring `ConnectionFactory` để mở channel và gửi các lệnh AMQP đến RabbitMQ broker, chẳng hạn:

| Thao tác trên broker | Java Client thuần | Spring Rabbit |
| --- | --- | --- |
| Khai báo exchange | `channel.exchangeDeclare(...)` | `RabbitAdmin.declareExchange(...)` hoặc tự động dựa trên bean `Exchange` |
| Khai báo queue | `channel.queueDeclare(...)` | `RabbitAdmin.declareQueue(...)` hoặc tự động dựa trên bean `Queue` |
| Tạo binding | `channel.queueBind(...)` | `RabbitAdmin.declareBinding(...)` hoặc tự động dựa trên bean `Binding` |
| Xóa tài nguyên | `exchangeDelete`, `queueDelete`, `queueUnbind` | Các phương thức xóa/unbind của `AmqpAdmin` |

`RabbitAdmin` không phải message broker, không giữ toàn bộ message trong bộ nhớ ứng dụng và không thay thế `RabbitTemplate` hay listener container. Vai trò chính của nó là **quản trị topology qua kết nối AMQP**. Cụ thể:

- `RabbitTemplate` thường chịu trách nhiệm **publish** và các thao tác request/reply.
- `@RabbitListener` và listener container chịu trách nhiệm **consume** và quản lý vòng đời consumer.
- `RabbitAdmin` chịu trách nhiệm **declare/delete/query** các tài nguyên được hỗ trợ.
- RabbitMQ broker mới là nơi **lưu trạng thái thực** của exchange, queue, binding và policy.

Một dự án Spring Boot thường sử dụng `spring-boot-starter-amqp`, kéo theo Spring Rabbit và RabbitMQ Java Client. Khi điều kiện auto-configuration phù hợp, Boot tạo `RabbitAdmin` để hỗ trợ khai báo topology.

## 3. Bean được tạo khi nào, topology được khai báo khi nào?

Xem luồng điển hình khi `spring.rabbitmq.dynamic=true`, Spring có `RabbitAdmin` bật `autoStartup`, và sử dụng `CachingConnectionFactory`:

```mermaid
sequenceDiagram
    participant Boot as Spring Boot
    participant Ctx as Spring Context
    participant Admin as RabbitAdmin
    participant CF as CachingConnectionFactory
    participant Broker as RabbitMQ broker

    Boot->>Ctx: Đăng ký các bean Exchange / Queue / Binding
    Boot->>Ctx: Tạo RabbitAdmin và ConnectionFactory
    Note over Ctx,Broker: Có bean không đồng nghĩa đã có tài nguyên trên broker
    Ctx->>CF: RabbitTemplate hoặc listener yêu cầu kết nối
    CF->>Broker: Mở kết nối AMQP
    CF->>Admin: Báo có connection mới
    Admin->>Ctx: Tìm các Declarable cần khai báo
    Admin->>Broker: exchange.declare
    Admin->>Broker: queue.declare
    Admin->>Broker: queue.bind
    Broker-->>Admin: Kết quả khai báo hoặc lỗi
    CF-->>Ctx: Kết nối sẵn sàng cho publish/consume
```

**Điểm cốt lõi:** Spring tạo các bean mô tả topology khi xây dựng application context. `RabbitAdmin` thông thường khai báo chúng **khi có connection mới được mở** thông qua `CachingConnectionFactory` mà nó quản lý, thường là lúc `RabbitTemplate`, listener container hoặc thành phần khác cần kết nối. Vì vậy, **không nên khẳng định cứ hoàn tất `@Bean` là exchange/queue đã được tạo trên broker**.

Ba trường hợp thường gặp:

1. **Ứng dụng không publish, không consume và chưa mở connection:** Các bean topology đã tồn tại trong Spring Context nhưng `RabbitAdmin` có thể chưa gửi lệnh declare nào.
2. **Ứng dụng có `@RabbitListener`:** Listener container thường thiết lập connection khi bắt đầu; connection đầu tiên có thể kích hoạt `RabbitAdmin` khai báo tài nguyên. Cơ chế kiểm tra hoặc khai báo queue còn chịu ảnh hưởng của loại listener container và cấu hình của container.
3. **Ứng dụng gọi `RabbitTemplate.convertAndSend(...)`:** Nếu chưa có connection, template làm phát sinh kết nối; `RabbitAdmin` có thể khai báo topology trước khi thao tác publish tiếp tục. Nếu exchange/queue/binding phù hợp đã tồn tại, broker thường chấp nhận khai báo lặp với cùng các thuộc tính.

`RabbitAdmin` cũng có thể khai báo lại khi một connection được tạo lại sau gián đoạn. Điều này **khác với một bộ điều khiển liên tục so sánh và tự sửa mọi chênh lệch topology**: không có nghĩa Spring sẽ tự nâng cấp kiểu queue, xóa tài nguyên cũ hoặc chuyển dữ liệu giữa các queue.

## 4. Ví dụ Spring Boot hoàn chỉnh: khai báo exchange, queue và binding

Giả sử ứng dụng đặt sự kiện đơn hàng vào exchange `orders.events.x`, định tuyến theo key `orders.created` tới queue `orders.created.q`.

```mermaid
flowchart LR
    P[Order Publisher<br/>RabbitTemplate] -->|orders.created| E{{Topic Exchange<br/>orders.events.x}}
    E -->|binding: orders.created| Q[(Durable Queue<br/>orders.created.q)]
    Q --> C[Order Consumer]
    A[RabbitAdmin] -. declare .-> E
    A -. declare .-> Q
    A -. bind .-> Q
```

### 4.1. Dependency

Trong dự án đã cấu hình Spring Boot parent/BOM, thêm dependency vào `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Hoặc trong Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
```

Ví dụ không tự chọn phiên bản starter vì dự án giả định đã dùng cơ chế quản lý phiên bản của Spring Boot. `RabbitAdmin`, `RabbitTemplate`, `Queue`, `Exchange` và `Binding` thuộc Spring AMQP/Spring Rabbit; `Channel` thuộc RabbitMQ Java Client ở tầng thấp hơn.

### 4.2. Cấu hình kết nối

Trong `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: true
```

Biến môi trường `RABBITMQ_USERNAME` và `RABBITMQ_PASSWORD` phải được cung cấp khi chạy ứng dụng. Chỉ dùng `localhost` nếu broker có thể truy cập từ **chính môi trường chạy ứng dụng**; container Docker/Kubernetes thường cần hostname/service DNS. Port `5672` dùng cho AMQP thông thường, `5671` thường dành cho AMQP có TLS nếu broker đã cấu hình; port quản trị HTTP `15672` không dùng làm port AMQP.

`dynamic: true` cho phép Spring Boot **tự tạo bean `AmqpAdmin`/`RabbitAdmin` khi các điều kiện auto-configuration thỏa mãn**. Đây là thiết lập mặc định điển hình. Nó không đảm bảo broker đã sẵn sàng, không cấp quyền user và không đồng nghĩa RabbitMQ sẽ sửa mọi thuộc tính tài nguyên đã tồn tại.

### 4.3. Khai báo topology bằng `@Bean`

Tạo `src/main/java/example/rabbit/OrdersTopology.java`:

```java
package example.rabbit;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    public TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding ordersCreatedBinding(
            @Qualifier("ordersQueue") Queue ordersQueue,
            @Qualifier("ordersExchange") TopicExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

Các đối tượng tạo ra là **Spring bean mô tả topology**:

- `ordersExchange`: topic exchange bền vững (`durable=true`), không tự xóa.
- `ordersQueue`: queue bền vững, không có TTL/DLX/queue type riêng trong ví dụ.
- `ordersCreatedBinding`: binding giữa queue và exchange theo routing key `orders.created`.

Khi `RabbitAdmin` tự khai báo topology, nó có thể tìm các bean tương ứng trong context và gửi các lệnh AMQP theo thứ tự phù hợp: exchange, queue rồi binding. Cấu hình queue durable **chỉ nói về vòng đời của queue**, chưa tự đảm bảo mỗi message được publish có độ bền cần thiết hay đã được broker xác nhận; đó là trách nhiệm của delivery mode, publisher confirms và cấu hình broker.

### 4.4. Khởi động ứng dụng và chủ động kích hoạt kết nối để quan sát

Tạo `src/main/java/example/rabbit/RabbitAdminDemoApplication.java`:

```java
package example.rabbit;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class RabbitAdminDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(RabbitAdminDemoApplication.class, args);
    }

    // Chỉ dùng trong môi trường thực hành:
    // tạo một hoạt động RabbitTemplate để kích hoạt mở connection.
    @Bean
    ApplicationRunner sendDemoMessage(RabbitTemplate template) {
        return args -> {
            template.convertAndSend(
                    OrdersTopology.EXCHANGE,
                    OrdersTopology.ROUTING_KEY,
                    "order-1001"
            );
            System.out.println("Sent demo message");
        };
    }
}
```

Trong cấu hình thông thường, `RabbitTemplate` cần connection để publish, connection được tạo qua `CachingConnectionFactory`, rồi `RabbitAdmin` được thông báo và khai báo các bean topology. Sau đó bản demo gửi `order-1001` đến exchange vừa khai báo. Kiểm tra qua RabbitMQ Management UI hoặc lệnh quản trị RabbitMQ rằng exchange, queue, binding đã xuất hiện và queue có thể nhận thông điệp (nếu không có consumer khác lấy message).

**Lưu ý:** `ApplicationRunner` này **gửi một message mới ở mỗi lần chạy ứng dụng**; nên bỏ phần demo sau khi kiểm tra để tránh tạo sự kiện đơn hàng giả trong môi trường thật. Nếu broker không chạy, tài khoản không có quyền hoặc khai báo conflict, ứng dụng có thể ném exception trong quá trình mở kết nối/khai báo/publish.

## 5. Bốn cách kiểm soát hoạt động khai báo

### 5.1. `spring.rabbitmq.dynamic`: cho phép Boot tạo RabbitAdmin

```yaml
spring:
  rabbitmq:
    dynamic: false
```

Với Spring Boot auto-configuration thông thường, `dynamic: false` nghĩa là Boot **không tự tạo `AmqpAdmin` cho ứng dụng**. Điều này phù hợp khi topology được quản lý bởi hạ tầng. Tuy nhiên, nếu code tự khai báo `RabbitAdmin`, gọi `AmqpAdmin.declare...()` hoặc dùng cấu hình listener có cơ chế khai báo riêng, chỉ đổi property này **không thể bảo đảm mọi thao tác declare đều bị vô hiệu hóa**.

### 5.2. `RabbitAdmin.setAutoStartup(false)`: tắt tự declare qua connection listener

Nếu muốn có `RabbitAdmin` để dùng thủ công nhưng không tự khai báo mỗi khi connection mới được mở, có thể tự đăng ký bean:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitAdminConfig {
    @Bean
    RabbitAdmin rabbitAdmin(ConnectionFactory connectionFactory) {
        RabbitAdmin admin = new RabbitAdmin(connectionFactory);
        admin.setAutoStartup(false);
        return admin;
    }
}
```

Khi có bean `RabbitAdmin` do ứng dụng tự tạo, Boot thường không tạo thêm bean `AmqpAdmin` mặc định. `setAutoStartup(false)` tắt việc `RabbitAdmin` tự động đăng ký cơ chế khai báo khi tạo connection; **bean topology vẫn hiện diện trong context**. Có thể gọi `rabbitAdmin.initialize()` tại thời điểm đã chọn để khai báo các bean đủ điều kiện:

```java
// Gọi từ một công đoạn khởi tạo có kiểm soát,
// sau khi broker sẵn sàng và tài khoản có quyền khai báo.
rabbitAdmin.initialize();
```

Hoặc khai báo một tài nguyên cụ thể bằng `rabbitAdmin.declareQueue(queue)`, `declareExchange(exchange)`, `declareBinding(binding)`. Các thao tác thủ công tác động tới broker **ngay khi được thực hiện** (và có thể phát sinh exception), độc lập với việc có listener tự động nào đang chạy hay không.

> Nếu bật listener container và cơ chế `autoDeclare` của container, container có thể gọi `RabbitAdmin.initialize()` trong một số tình huống như phát hiện queue thiếu. Do đó muốn hoàn toàn kiểm soát việc khai báo, phải xét **cả RabbitAdmin lẫn cấu hình listener container**, không chỉ đặt `autoStartup=false`.

### 5.3. `shouldDeclare`: chọn bean nào được tự khai báo

Một `Queue`, `Exchange` hoặc `Binding` theo abstraction `Declarable` có thể được đánh dấu không tham gia khai báo tự động:

```java
@Bean
public Queue externalOrdersQueue() {
    Queue queue = QueueBuilder.durable("orders.external.q").build();
    queue.setShouldDeclare(false);
    return queue;
}
```

Giữ bean trong Spring Context vẫn có ích cho injection, dùng tên queue hoặc tài liệu hóa topology, nhưng `RabbitAdmin` sẽ bỏ qua nó khi quét các declarable đủ điều kiện. Đoạn trên không xóa queue đã có trên RabbitMQ, và không tự tạo queue nếu queue chưa tồn tại.

### 5.4. `explicitDeclarationsOnly` và `adminsThatShouldDeclare`: tách ownership

Một hệ thống có thể kết nối nhiều broker/vhost, mỗi nơi có một `RabbitAdmin`. Nếu để nhiều admin cùng quét tất cả bean topology, chúng có thể cố khai báo tài nguyên trên sai broker hoặc lặp trên nhiều vhost. Có thể chỉ định admin quản lý một declarable cụ thể:

```java
// Giả sử ứng dụng đã có reportingConnectionFactory là Spring ConnectionFactory.
@Bean
RabbitAdmin reportingAdmin(
        @Qualifier("reportingConnectionFactory") ConnectionFactory factory) {
    RabbitAdmin admin = new RabbitAdmin(factory);
    admin.setExplicitDeclarationsOnly(true);
    return admin;
}

@Bean
Queue reportingQueue() {
    Queue queue = QueueBuilder.durable("reporting.jobs.q").build();
    queue.setAdminsThatShouldDeclare("reportingAdmin");
    return queue;
}
```

Ở đây `ConnectionFactory` là **`org.springframework.amqp.rabbit.connection.ConnectionFactory`**, không phải native `com.rabbitmq.client.ConnectionFactory`; `@Qualifier` là `org.springframework.beans.factory.annotation.Qualifier`. `reportingConnectionFactory` cần được cấu hình riêng từ trước. Đoạn code là minh họa phạm vi quản trị của admin, không phải ứng dụng đầy đủ để chạy độc lập.

`explicitDeclarationsOnly=true` khiến admin đó chỉ khai báo declarable được **chỉ định rõ ràng cho admin**, giúp quản lý topology theo kết nối. Nếu có admin khác vẫn hoạt động và không bị giới hạn tương tự, cần kiểm soát nó nữa; việc gán một admin cho queue không tự động ngăn tất cả các admin khác khai báo queue theo cấu hình của chúng.

### Bảng so sánh nhanh

| Cơ chế | Phạm vi tác động | Dùng khi nào? |
| --- | --- | --- |
| `spring.rabbitmq.dynamic=false` | Ngăn Boot auto-configure admin mặc định trong điều kiện thông thường. | Hạ tầng ngoài ứng dụng sở hữu topology. |
| `admin.setAutoStartup(false)` | Tắt automatic declaration khi connection mới được tạo qua admin đó. | Muốn khai báo thủ công có kiểm soát. |
| `declarable.setShouldDeclare(false)` | Bỏ qua một bean khi `RabbitAdmin` quét declarable tự động. | Bean chỉ mô tả tài nguyên có sẵn hoặc thuộc hệ thống khác. |
| `admin.setExplicitDeclarationsOnly(true)` | Chỉ khai báo bean được gắn rõ với admin đó. | Multi-broker/vhost/multi-admin. |
| `admin.initialize()` | Yêu cầu admin khai báo các bean đủ điều kiện **ngay lúc gọi**. | Khai báo chủ động sau khi broker sẵn sàng. |
| `admin.declareQueue(...)` và phương thức tương tự | Khai báo trực tiếp một tài nguyên được truyền vào. | Provisioning theo luồng nghiệp vụ hoặc thao tác quản trị tường minh. |

## 6. Kết nối bị gián đoạn và RabbitAdmin có tự khai báo lại không?

Với cấu hình tự động thông thường, khi `CachingConnectionFactory` tạo kết nối mới sau sự cố mạng/broker restart, cơ chế connection listener có thể gọi `RabbitAdmin.initialize()` và khai báo lại topology từ các bean còn trong context.

Điều này hữu ích nếu broker bị restart hoặc một tài nguyên bị mất, nhưng cần hiểu giới hạn:

- Exchange/queue/binding có thể **tồn tại sẵn**; khai báo cùng tên và thuộc tính phù hợp thường là thao tác có thể lặp lại.
- Các tham số khác nhau của queue/exchange có thể khiến broker từ chối bằng `PRECONDITION_FAILED` và đóng channel liên quan.
- `RabbitAdmin` **không tự di chuyển message** từ queue cũ sang queue mới, không đổi classic queue thành quorum queue ngay trên queue hiện có, không cấu hình cluster hay đảm bảo broker đã đạt quorum.
- Nếu một queue auto-delete hoặc exclusive không còn tồn tại, quá trình khai báo lại còn phụ thuộc việc queue đó thuộc ứng dụng nào, connection nào và các ràng buộc lifecycle của RabbitMQ.
- Listener container có cơ chế khôi phục consumer riêng; tự động khai báo topology không đồng nghĩa message đã được xử lý thành công hay người tiêu thụ tự động ack.

Spring quản lý vòng đời connection, channel, listener và recovery ở mức framework. Khi dùng Spring Rabbit, nên tránh tự gắn logic quản lý native channel bên ngoài framework mà không hiểu rõ caching/recovery. Với lưu lượng lớn, theo dõi thời gian broker sẵn sàng, số connection/channel, retry kết nối và các alarm về bộ nhớ/đĩa.

## 7. Sai khác giữa cấu hình bean và topology đã có: `PRECONDITION_FAILED`

Đây là tình huống phổ biến trong vận hành. Ban đầu broker đã có queue:

```java
QueueBuilder.durable("orders.created.q").build();
```

Sau đó một lần triển khai mới đổi định nghĩa thành:

```java
QueueBuilder.durable("orders.created.q")
        .quorum()
        .build();
```

Ứng dụng gửi `queue.declare` với **cùng tên nhưng khác loại queue**. RabbitMQ không biến queue đã tồn tại thành quorum queue chỉ bằng cách redeclare. Broker có thể trả về `406 PRECONDITION_FAILED` kèm mô tả thuộc tính không tương thích; channel dùng để declare bị đóng.

Những thuộc tính thường cần kiểm tra khi redeclare gồm `durable`, `exclusive`, `autoDelete`, `x-queue-type`, và các queue arguments khác như dead-letter/TTL; chi tiết so sánh và ngoại lệ phụ thuộc RabbitMQ version và policy đang áp dụng.

**Hướng xử lý đúng:**

1. Đọc lỗi từ log của Spring Rabbit và broker, xác định tên tài nguyên và thuộc tính bị xung đột.
2. Xác minh topology hiện có trong vhost thực tế, cùng policy hoặc operator policy tác động lên queue.
3. Nếu đổi loại queue hoặc cấu trúc không tương thích, tạo queue mới theo chiến lược migration: khai báo tên mới, điều chỉnh binding/routing, chuyển luồng consumer và xử lý dữ liệu cũ có kiểm soát.
4. Khi cần quản lý topology bằng IaC, thống nhất một nguồn cấu hình và cách triển khai trước khi nhiều service cùng khởi động.

`RabbitAdmin.setIgnoreDeclarationExceptions(true)` (hoặc tùy chọn bỏ qua lỗi trên declarable cụ thể) có thể cho phép bước khai báo tiếp tục sau một số lỗi, nhưng **không sửa được tài nguyên không tương thích**. Không dùng lựa chọn đó để che giấu lỗi queue type, permission hoặc sai cấu hình production.

## 8. Phân quyền và ai nên khai báo tài nguyên?

Khi `RabbitAdmin` declare exchange/queue/binding, tài khoản ứng dụng cần các **permission RabbitMQ phù hợp** trên vhost. Các nhóm quyền `configure`, `write`, `read` được kiểm tra tùy loại thao tác và đối tượng. Có user chỉ có quyền publish/consume nhưng **không có quyền declare** thì việc gửi/nhận có thể được cấp phép, còn RabbitAdmin tạo queue/exchange sẽ bị từ chối.

Tổ chức quyền thường theo một trong ba mô hình:

| Mô hình | Người/tiến trình khai báo | Ưu điểm và lưu ý |
| --- | --- | --- |
| Ứng dụng tự quản lý topology | RabbitAdmin từ Spring Boot service. | Thuận tiện demo/dev hoặc service sở hữu tài nguyên; cần permission configure tương ứng. |
| Hạ tầng khai báo trước | IaC, automation, quản trị viên RabbitMQ. | Dễ kiểm soát production, version/migration; ứng dụng chỉ cần quyền phục vụ publish/consume. |
| Phân chia ownership | Publisher sở hữu exchange, consumer sở hữu queue/binding của mình. | Giảm coupling giữa các service; cần quy ước tên, quyền và quy trình triển khai. |

Nếu topology đã được hạ tầng tạo, ứng dụng có thể tắt Boot dynamic admin, tránh khai báo lại ngoài ý muốn và chỉ thực hiện publish/consume qua `RabbitTemplate`/`@RabbitListener`. Tuy nhiên cần đảm bảo queue/exchange/binding đã sẵn sàng trước thời điểm service bắt đầu làm việc; Spring không tự tạo tài nguyên khi RabbitAdmin bị vô hiệu hóa.

Đối với dead-letter exchange, retry queue, TTL, quorum queue hoặc chính sách giới hạn tải, hãy chọn nơi khai báo theo ownership rõ ràng. Đặc biệt các policy ở broker có thể được quản lý tập trung mà không nên sao chép tất cả tham số sang từng ứng dụng.

## 9. Tương tác với listener container và `@RabbitListener`

Ví dụ consumer:

```java
@Component
class OrderConsumer {
    @RabbitListener(queues = OrdersTopology.QUEUE)
    void handle(String orderId) {
        System.out.println("Received: " + orderId);
    }
}
```

Để sử dụng, import `org.springframework.stereotype.Component` và `org.springframework.amqp.rabbit.annotation.RabbitListener`. Class đặt trong vùng component scan của Spring Boot; ứng dụng cần listener infrastructure phù hợp (starter/auto-configuration hoặc cấu hình `@EnableRabbit` khi cần).

Các điểm cần phân biệt:

- `@RabbitListener(queues = "orders.created.q")` **chỉ định tên queue để consume**; bản thân cách dùng này không tự định nghĩa exchange và binding.
- Khi listener container bắt đầu và mở connection, `RabbitAdmin` có thể được kích hoạt như mô tả ở phần 3.
- Một số listener container của Spring Rabbit có tính năng `autoDeclare` để yêu cầu RabbitAdmin khai báo lại các declarable khi phát hiện queue bị thiếu. Khả năng này phụ thuộc container/config và cần admin phù hợp; nó **không phải phương án thay thế chung cho việc thiết kế topology**.
- Nếu queue không tồn tại và không có quyền hoặc không có admin khai báo, listener có thể không khởi tạo/consume được và lặp lại nỗ lực kết nối hoặc báo lỗi tùy cấu hình; không nên mặc định service sẽ tự hồi phục ở mọi trường hợp.
- `@RabbitListener` ack message theo cấu hình acknowledgement của listener container. Hành vi này độc lập với việc `RabbitAdmin` có khai báo thành công exchange/queue/binding hay không.

Trong một hệ thống nhiều consumer và backlog lớn, tránh xử lý lỗi bằng cách tăng vô hạn concurrency hoặc prefetch. Quan sát số message `ready`, `unacked`, latency, khả năng xử lý của database và resource alarms để điều chỉnh chính xác.

## 10. Phòng tránh khai báo lại không mong muốn trong multi-service

Giả sử **Order Service** và **Notification Service** cùng khai báo `orders.created.q`, nhưng một bên dùng classic queue và bên kia dùng quorum queue. Khi hai service mở connection, các `RabbitAdmin` có thể gửi lệnh khai báo mâu thuẫn nhau. Dù cả hai đều chạy Spring Boot và cùng dùng `RabbitTemplate`, lỗi vẫn xuất phát từ topology contract trên broker.

Hãy xác định trước:

1. Ai sở hữu exchange, queue và binding; service nào được phép `configure` trong vhost.
2. Tên, loại queue, durability, dead-letter, TTL, argument và policy nào là contract chung.
3. Có bao nhiêu `RabbitAdmin`; admin nào được quyền khai báo trên broker/vhost nào.
4. Khi triển khai service mới, phải provision topology trước hay cho phép `RabbitAdmin` tạo khi mở connection.
5. Khi migrate queue, cách chuyển message và consumer được phối hợp ra sao để tránh mất/nhân đôi xử lý.

Nếu thực sự cần nhiều admin, sử dụng `adminsThatShouldDeclare` và `explicitDeclarationsOnly` như phần 5 để giới hạn phạm vi. Nếu quản lý topology bằng bên ngoài, tránh tạo `RabbitAdmin` ngầm hoặc bật `autoDeclare` listener mà không xem xét hậu quả.

## 11. Checklist thực hành và quan sát kết quả

Thực hiện trên môi trường RabbitMQ dành cho học tập:

1. Chuẩn bị broker, vhost, tài khoản ứng dụng và quyền khai báo phù hợp. Cấu hình `application.yml`, khởi động ứng dụng có `OrdersTopology`.
2. Bật log của `org.springframework.amqp.rabbit.core.RabbitAdmin` ở mức phù hợp khi cần chẩn đoán, kiểm tra thời điểm các lệnh declare diễn ra so với thời điểm có connection.
3. Chạy `RabbitAdminDemoApplication` với `ApplicationRunner`: xác minh exchange `orders.events.x`, queue `orders.created.q`, binding `orders.created` và message demo xuất hiện đúng vhost.
4. Bỏ `ApplicationRunner` và thử ứng dụng không listener, không publish: quan sát rằng chỉ có bean trong context **không nhất thiết** khiến broker xuất hiện tài nguyên mới.
5. Thử `spring.rabbitmq.dynamic=false` khi **không có `RabbitAdmin` tự khai báo riêng**, sau đó tự provision topology và xác minh ứng dụng vẫn có thể publish khi broker đã có exchange/queue/binding.
6. Trên môi trường thử nghiệm riêng, cố ý khai báo queue cùng tên với thuộc tính không tương thích để quan sát lỗi `PRECONDITION_FAILED`. Khôi phục bằng cách thống nhất tên/thuộc tính, không che lỗi bằng `ignoreDeclarationExceptions`.
7. Kiểm tra lại log khi broker restart hoặc connection bị tạo lại; quan sát sự kiện khai báo mà không chủ động xóa các tài nguyên có dữ liệu thật.

### Các sự cố thường gặp

| Hiện tượng | Khả năng cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Có bean `Queue` nhưng Management UI chưa thấy queue | Chưa có connection; không có `RabbitAdmin`; `dynamic=false`; declarable bị loại trừ. | Kiểm tra thời điểm mở connection, admin, `shouldDeclare`, vhost. |
| Queue xuất hiện sau lần publish đầu tiên | `RabbitAdmin` khai báo khi `RabbitTemplate` kích hoạt connection đầu tiên. | Bình thường theo lifecycle; nếu cần provision sớm, dùng bước khai báo có kiểm soát. |
| `ACCESS_REFUSED` khi declare | User thiếu quyền trên vhost hoặc resource. | Kiểm tra quyền `configure`/`read`/`write` tương ứng và credentials. |
| `406 PRECONDITION_FAILED` | Tên trùng nhưng thuộc tính exchange/queue khác nhau. | Đối chiếu topology cũ và cấu hình bean; thiết kế migration. |
| Service A khai báo được, service B không | Hai admin định nghĩa khác nhau hoặc kết nối nhầm vhost/broker. | Thống nhất contract và quyền sở hữu, kiểm tra admin/factory. |
| Tài nguyên mất hoặc listener lỗi sau broker restart | Queue non-durable, auto-delete/exclusive, connection recovery hoặc redeclare không thành công. | Kiểm tra durability và lifecycle queue; đọc log admin/container/broker. |
| Bean tồn tại nhưng routing không đúng | Chưa tạo binding, routing key/exchange sai, declare bị bỏ qua. | Xác minh topology trên đúng vhost và kiểm tra message unroutable/returns. |

## 12. Câu hỏi tự kiểm tra

1. Vì sao `@Bean Queue` có thể được tạo thành công nhưng RabbitMQ broker chưa có queue tương ứng?
2. Sự kiện nào thường kích hoạt `RabbitAdmin` tự động khai báo trong ứng dụng dùng `CachingConnectionFactory`?
3. `spring.rabbitmq.dynamic=false` và `rabbitAdmin.setAutoStartup(false)` khác nhau ở đâu?
4. Khi hạ tầng tạo trước queue có loại `classic`, việc đổi bean sang `QueueBuilder.durable(name).quorum()` sẽ dẫn đến điều gì?
5. Trong ứng dụng có hai `RabbitAdmin` kết nối hai vhost, làm sao bảo đảm queue A chỉ được khai báo trên vhost A?
6. Vì sao `@RabbitListener(queues = "orders.created.q")` không đồng nghĩa ứng dụng luôn có binding `orders.created`?
7. Khi broker restart, `RabbitAdmin` có đảm bảo message đã publish được xác nhận hay listener đã xử lý nghiệp vụ thành công không? Vì sao?

**Tiêu chí hoàn thành:** giải thích được hai thời điểm **Spring tạo bean** và **RabbitAdmin khai báo tài nguyên trên broker**, triển khai được ví dụ `Queue`/`Exchange`/`Binding` cùng việc quan sát connection đầu tiên, cấu hình được auto/manual declaration và xác định được nguyên nhân các lỗi khai báo phổ biến. Đây là kiến thức nền để quản lý topology RabbitMQ một cách có kiểm soát khi dùng Spring Boot và Spring AMQP.
