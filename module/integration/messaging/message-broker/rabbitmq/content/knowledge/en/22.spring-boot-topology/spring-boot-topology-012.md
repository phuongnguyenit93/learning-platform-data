# Cấu hình có điều kiện và tránh tạo nhầm tài nguyên ở môi trường thật

## 1. Vấn đề: một ứng dụng có thể vô tình sửa topology RabbitMQ

Trong hệ thống nhắn tin bất đồng bộ, RabbitMQ broker lưu các **exchange**, **queue**, **binding**, virtual host và nhiều thuộc tính vận hành. Với Spring Boot và Spring AMQP, người phát triển thường khai báo những tài nguyên này dưới dạng `@Bean` rồi để `RabbitAdmin` tạo chúng tự động khi ứng dụng kết nối đến broker. Cách làm đó thuận tiện trong môi trường học tập, nhưng có thể gây sự cố khi cùng một ứng dụng được triển khai sang staging hoặc production.

Ví dụ, một developer đặt `QueueBuilder.durable("orders.created.q")` trong cấu hình dùng chung. Khi service được khởi động bằng tài khoản có quyền `configure` ở vhost production, `RabbitAdmin` có thể cố khai báo queue đó. Nếu queue chưa tồn tại, một tài nguyên mới xuất hiện ngoài kế hoạch; nếu tên queue đã tồn tại nhưng thuộc tính không tương thích, broker có thể từ chối bằng lỗi `PRECONDITION_FAILED`. Tình huống nghiêm trọng hơn xảy ra khi mã thử nghiệm dùng tên chung, TTL/DLX khác chuẩn hoặc tự gửi message mẫu lúc khởi động.

Bài này thuộc chương **Spring Boot và topology** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Mục tiêu của module là triển khai RabbitMQ qua Java hoặc Spring AMQP, quản lý exchange/queue/binding/routing, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Ở đây ta tập trung vào **điều kiện được phép khai báo tài nguyên**, một yêu cầu nền tảng trước khi đưa các phần còn lại lên môi trường thật.

Sau bài học, bạn có thể:

1. Phân biệt Spring bean mô tả topology với tài nguyên đã được khai báo trên broker.
2. Dùng `@Profile` và `@ConditionalOnProperty` để chỉ tạo bean topology trong môi trường được cho phép.
3. Dùng `spring.rabbitmq.dynamic=false` để tắt bean `AmqpAdmin` do Spring Boot tự cấu hình trong điều kiện thông thường.
4. Thiết kế cấu hình **mặc định không khai báo** và chỉ bật chức năng đó có chủ đích ở local/test.
5. Kiểm chứng bằng log, RabbitMQ Management UI và quyền tài khoản rằng ứng dụng production chỉ dùng các tài nguyên được cấp trước.

## 2. Hiểu đúng điểm có thể phát sinh side effect

`Queue`, `TopicExchange`, `Binding` trong Spring AMQP là **đối tượng Java** dùng để mô tả topology. Tạo chúng thành bean không tự nó gửi lệnh AMQP tới RabbitMQ. `RabbitAdmin` là thành phần thực hiện khai báo `exchange.declare`, `queue.declare` và `queue.bind` qua một Spring `ConnectionFactory`, thường khi một connection mới được mở qua `CachingConnectionFactory` nếu cơ chế tự khai báo được bật.

```mermaid
flowchart TB
    P[Spring Boot khởi động] --> B[Tạo bean Queue / Exchange / Binding]
    B --> C{Có RabbitAdmin tự khai báo<br/>và connection được mở?}
    C -->|Không| J[Chỉ tồn tại mô tả trong JVM]
    C -->|Có| D[RabbitAdmin gửi lệnh declare]
    D --> R[(RabbitMQ broker)]
    R --> S{Tài nguyên và quyền hợp lệ?}
    S -->|Có| O[Topology được tạo hoặc xác nhận tồn tại]
    S -->|Không| E[ACCESS_REFUSED / PRECONDITION_FAILED / lỗi khác]
```

Các điểm cần phân biệt:

- **Spring Boot** quản lý cấu hình ứng dụng và có thể tự tạo `RabbitAdmin` theo điều kiện auto-configuration.
- **Spring AMQP/Spring Rabbit** cung cấp `RabbitAdmin`, `RabbitTemplate`, `@RabbitListener`, abstraction `Declarable` và listener container.
- **RabbitMQ Java Client** ở tầng dưới cùng gửi các lệnh AMQP qua connection/channel tới broker.
- **RabbitMQ broker** mới là nơi xác thực quyền, tạo/so khớp tài nguyên và áp dụng queue policy.

`RabbitAdmin` khai báo khi có kết nối không có nghĩa framework liên tục đối chiếu mọi tài nguyên và tự sửa sai khác. Một khai báo lại queue đang tồn tại chỉ thành công khi các thuộc tính được broker yêu cầu tương thích; việc đổi loại queue hay chuyển dữ liệu phải có quy trình migration riêng.

## 3. Quy tắc thiết kế: mặc định không tạo tài nguyên

Một chính sách dễ kiểm soát là **fail-closed**: nếu không chủ động bật tính năng, ứng dụng chỉ publish/consume qua topology được chuẩn bị từ trước.

| Môi trường | Ví dụ Spring profile | Ai khai báo topology? | `app.messaging.topology.declare` | `spring.rabbitmq.dynamic` |
| --- | --- | --- | --- | --- |
| Local | `local` | Ứng dụng Spring AMQP để thực hành | `true` | `true` |
| Test tích hợp | `test` | Ứng dụng trong broker/vhost cô lập | `true` | `true` |
| Staging | `staging` | Pipeline/IaC hoặc bước triển khai được phê duyệt | `false` | `false` |
| Production | `prod` | Pipeline/IaC hoặc bộ phận sở hữu topology | `false` | `false` |
| Không xác định profile | Mặc định | Không tự khai báo | `false` | `false` |

Đây là **một chính sách mẫu**; team có thể chủ động cho phép ứng dụng khai báo tài nguyên ở staging/production nếu trách nhiệm và quyền được xác định rõ. Điều quan trọng là không để sự lựa chọn đó xảy ra chỉ vì đã thêm starter hoặc quên một biến môi trường.

Nên áp dụng đồng thời ba lớp kiểm soát:

1. **Điều kiện trong code:** chỉ đăng ký các bean topology phù hợp với profile/property được phép.
2. **Điều kiện ở framework:** kiểm soát việc tạo `RabbitAdmin` và tính năng tự khai báo của listener container.
3. **Điều kiện ở broker:** cấp quyền tối thiểu; tài khoản service không có quyền `configure` nếu service không sở hữu việc khai báo.

Hai lớp đầu tránh side effect do cấu hình ứng dụng; lớp thứ ba giới hạn hậu quả nếu một đoạn code hay một cấu hình khác vô tình thực hiện lệnh declare.

## 4. Các công cụ cấu hình có điều kiện của Spring

### 4.1. `@Profile`: giới hạn bean theo môi trường

```java
@Configuration
@Profile({"local", "test"})
class LocalTopologyConfiguration {
    // Các @Bean Queue, Exchange, Binding chỉ được tạo
    // khi ít nhất một trong hai profile local hoặc test đang active.
}
```

`@Profile` được đánh giá khi Spring xây dựng ApplicationContext. Nếu profile không phù hợp, bean cấu hình và những `@Bean` bên trong không được đăng ký. Tên profile là quy ước của ứng dụng, không phải tên môi trường do RabbitMQ tự cung cấp.

Không nên chỉ dùng `@Profile("!prod")` làm rào chắn bảo vệ production: nếu quên bật `prod` hoặc đánh sai tên profile, điều kiện phủ định có thể trở thành `true`. Dùng **danh sách cho phép tường minh** (`local`, `test`) rõ hơn cho các tài nguyên demo.

### 4.2. `@ConditionalOnProperty`: bật bằng một công tắc rõ ràng

```java
@Configuration
@ConditionalOnProperty(
    prefix = "app.messaging.topology",
    name = "declare",
    havingValue = "true",
    matchIfMissing = false
)
class ConditionalTopologyConfiguration {
    // Chỉ kích hoạt khi app.messaging.topology.declare=true.
}
```

Điều kiện này không thỏa khi property thiếu hoặc có giá trị khác `true`. `matchIfMissing=false` được ghi tường minh để thể hiện chủ ý. Đặt property tự định nghĩa dưới namespace `app.*` giúp tách **quyết định ứng dụng có tạo bean topology hay không** khỏi cấu hình tích hợp RabbitMQ của Spring Boot.

### 4.3. `spring.rabbitmq.dynamic`: kiểm soát admin mặc định của Boot

```yaml
spring:
  rabbitmq:
    dynamic: false
```

Trong cấu hình Spring Boot AMQP thông thường, property `spring.rabbitmq.dynamic` điều khiển việc Boot tự tạo `AmqpAdmin` nếu đủ điều kiện. Đặt `false` ngăn cơ chế tự tạo **admin mặc định** đó. Tuy nhiên, nó **không cấm** code khác tự tạo `RabbitAdmin`, gọi `AmqpAdmin.declareQueue(...)` hoặc sử dụng Java Client trực tiếp để declare.

Nếu muốn có admin nhưng chỉ cho phép khai báo thủ công, có thể tạo `RabbitAdmin` riêng và gọi `setAutoStartup(false)`, rồi chủ động gọi `initialize()` hoặc các phương thức `declare...()` trong một luồng cấp tài nguyên đã kiểm soát. Cũng phải kiểm tra listener container: một số cấu hình `autoDeclare` có thể yêu cầu admin khai báo lại khi thiếu queue.

### 4.4. Không nhầm `shouldDeclare` với điều kiện tạo bean

```java
@Bean
Queue externalQueue() {
    Queue queue = QueueBuilder.durable("orders.external.q").build();
    queue.setShouldDeclare(false);
    return queue;
}
```

Với `setShouldDeclare(false)`, bean vẫn tồn tại trong Spring Context nhưng sẽ bị bỏ qua khi `RabbitAdmin` quét declarable để khai báo tự động. `@ConditionalOnProperty`/`@Profile` có thể khiến **bean không tồn tại**; hai cơ chế này giải quyết hai nhu cầu khác nhau.

## 5. Ví dụ hoàn chỉnh: khai báo topology chỉ ở `local` hoặc `test`

Ta xây dựng một Spring Boot service gửi sự kiện đơn hàng tới topic exchange `orders.events.x`, routing key `orders.created`, và một consumer đọc queue `orders.created.q`. Trong local/test, ứng dụng được phép tạo topology. Trong production, exchange/queue/binding phải được hạ tầng tạo trước; ứng dụng dùng đúng tên đó để publish/consume.

```mermaid
flowchart LR
    PUB[Order Service<br/>RabbitTemplate] -->|orders.created| EX{{Topic exchange<br/>orders.events.x}}
    EX -->|binding: orders.created| Q[(Queue<br/>orders.created.q)]
    Q --> CONS[Order Consumer<br/>@RabbitListener]
    ADMIN[RabbitAdmin] -. local/test: declare .-> EX
    ADMIN -. local/test: declare .-> Q
```

### 5.1. Dependency

Trong dự án Maven đã sử dụng Spring Boot parent hoặc BOM để quản lý dependency, thêm:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Hoặc với Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
```

Starter đưa Spring AMQP/Spring Rabbit cùng RabbitMQ Java Client vào classpath. Trong ví dụ này, không cần tự khởi tạo `com.rabbitmq.client.ConnectionFactory`: Spring Boot quản lý `CachingConnectionFactory` và `RabbitTemplate` bằng auto-configuration thông thường.

### 5.2. Cấu hình mặc định: tắt khai báo

Trong `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: false

app:
  messaging:
    topology:
      declare: false
```

Cấu hình dùng biến môi trường cho thông tin broker, vhost và credentials để tránh vô tình kết nối sai broker hay ghi mật khẩu vào repository. Các biến không có giá trị mặc định phải được cung cấp khi chạy. Port `5672` chỉ là port AMQP không TLS phổ biến; khi broker yêu cầu TLS phải cấu hình TLS và listener tương ứng, thường ở port `5671`.

**Điểm quyết định:** `dynamic: false` và `declare: false` là giá trị trong file chung cho mọi môi trường. Không có môi trường nào tự khai báo topology chỉ vì kích hoạt ứng dụng lần đầu.

### 5.3. Bật hai công tắc riêng cho local

Trong `src/main/resources/application-local.yml`:

```yaml
spring:
  rabbitmq:
    dynamic: true

app:
  messaging:
    topology:
      declare: true
```

Đối với `application-test.yml` trong môi trường tích hợp độc lập, có thể dùng các giá trị tương tự, nhưng phải cấu hình broker/vhost **chỉ dành cho test**. Ví dụ này không sử dụng queue chung giữa môi trường thử nghiệm và production.

Khi chạy local, kích hoạt profile `local` qua cấu hình IDE, biến môi trường `SPRING_PROFILES_ACTIVE=local` hoặc tham số chương trình `--spring.profiles.active=local`. Đừng đặt `spring.profiles.active=local` cố định trong `application.yml` dùng chung cho production.

### 5.4. Bean topology chỉ có mặt khi cả hai điều kiện đều đúng

Tạo `src/main/java/example/messaging/OrderTopologyConfiguration.java`:

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile({"local", "test"})
@ConditionalOnProperty(
    prefix = "app.messaging.topology",
    name = "declare",
    havingValue = "true",
    matchIfMissing = false
)
public class OrderTopologyConfiguration {

    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    public TopicExchange orderEventsExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersCreatedQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding ordersCreatedBinding(
            @Qualifier("ordersCreatedQueue") Queue queue,
            @Qualifier("orderEventsExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(ROUTING_KEY);
    }
}
```

Spring kết hợp hai annotation điều kiện trên class theo **AND**: profile phải là `local` hoặc `test`, đồng thời property phải có giá trị `true`. Nếu chỉ một điều kiện thỏa mãn, các bean topology trong class vẫn không được tạo.

Lưu ý: đây là hai điều kiện của **Spring Context**, chưa phải một chính sách bảo mật tuyệt đối. Nếu môi trường production vô tình kích hoạt profile `local` và property `true`, các bean có thể được đăng ký. Do đó cần xác minh profile lúc triển khai, giới hạn quyền trên broker và kiểm tra việc tạo `RabbitAdmin`.

### 5.5. Code publisher và consumer dùng chung ở mọi môi trường

Tạo `src/main/java/example/messaging/OrderPublisher.java`:

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderTopologyConfiguration.EXCHANGE,
                OrderTopologyConfiguration.ROUTING_KEY,
                orderId
        );
    }
}
```

Tạo `src/main/java/example/messaging/OrderConsumer.java`:

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(queues = OrderTopologyConfiguration.QUEUE)
    public void handle(String orderId) {
        System.out.println("Received order: " + orderId);
        // Xử lý nghiệp vụ; bổ sung idempotency và retry khi triển khai thật.
    }
}
```

Và entry point `src/main/java/example/messaging/MessagingApplication.java`:

```java
package example.messaging;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MessagingApplication {
    public static void main(String[] args) {
        SpringApplication.run(MessagingApplication.class, args);
    }
}
```

`@RabbitListener(queues = ...)` tham chiếu tên queue bằng hằng số, **không phụ thuộc việc `OrderTopologyConfiguration` có tạo bean hay không**. Vì thế cùng một publisher/consumer có thể chạy ở production với topology được cấp trước, còn local/test có thể tự khai báo. Với Spring Boot có starter AMQP, listener infrastructure được auto-configure trong cấu hình thông thường; tùy cách xây dựng dự án, có thể cần bật `@EnableRabbit` khi cấu hình không tự kích hoạt annotation processing.

Ví dụ chưa có endpoint gọi `publishCreated`: khi thử nghiệm, hãy gọi phương thức này từ một endpoint hoặc integration test trên broker đã cô lập. Tránh viết `ApplicationRunner` gửi đơn hàng thật ngay khi service khởi động, vì một lần deploy/restart sẽ vô tình phát thêm sự kiện.

## 6. Những kênh khác có thể khai báo tài nguyên ngoài class đã chặn

Chặn `OrderTopologyConfiguration` là cần thiết nhưng chưa đủ để đảm bảo **không có lệnh declare nào** trong toàn ứng dụng. Kiểm tra các nguồn khác sau:

| Nguồn | Vì sao có thể tạo tài nguyên? | Cách kiểm soát |
| --- | --- | --- |
| `RabbitAdmin` do ứng dụng tự định nghĩa | `spring.rabbitmq.dynamic=false` chỉ kiểm soát admin mặc định do Boot tạo. | Rà soát bean `AmqpAdmin`, `RabbitAdmin`, `autoStartup`, phương thức `initialize()` và `declare...()`. |
| `@RabbitListener` dùng `bindings = @QueueBinding(...)` | Annotation có thể khai báo topology trực tiếp qua infrastructure Spring. | Với production đã provision, ưu tiên `@RabbitListener(queues = "...")`; rà soát các annotation khai báo inline. |
| Listener container có `autoDeclare` | Container có thể yêu cầu admin khai báo lại declarable khi phát hiện queue thiếu. | Kiểm tra cấu hình listener container và admin được cung cấp, đặc biệt nếu có admin thủ công. |
| Code tự gọi `amqpAdmin.declareQueue(...)` | Đây là thao tác khai báo tường minh, độc lập với thời điểm Boot tạo admin. | Đặt sau một luồng provisioning được ủy quyền; không gọi từ business path production không được phép. |
| Native `com.rabbitmq.client.Channel` | `channel.queueDeclare(...)` gửi lệnh trực tiếp qua Java Client. | Tìm các lời gọi declare và áp dụng cùng chính sách ownership/quyền. |
| Library hoặc module tích hợp khác | Có thể tự tạo admin/declarable hoặc yêu cầu queue riêng. | Kiểm tra bean thực tế và release notes trước triển khai. |

Ví dụ annotation dưới đây có thể khiến topology được khai báo qua listener infrastructure nếu có admin tương ứng, dù bạn không viết `@Bean Queue` riêng:

```java
// Ví dụ dành cho môi trường được phép tự tạo topology.
@RabbitListener(bindings = @QueueBinding(
    value = @Queue(value = "orders.created.q", durable = "true"),
    exchange = @Exchange(value = "orders.events.x", type = "topic"),
    key = "orders.created"
))
public void handle(String payload) {
    // ...
}
```

Các annotation tương ứng thuộc `org.springframework.amqp.rabbit.annotation`. Đối với production, nơi hạ tầng sở hữu queue và binding, dùng `@RabbitListener(queues = "orders.created.q")` dễ nhận biết trách nhiệm hơn; đồng thời bảo đảm queue tồn tại trước khi listener bắt đầu.

## 7. Quyền trên broker là lớp bảo vệ độc lập

RabbitMQ phân quyền tài khoản theo virtual host và các nhóm `configure`, `write`, `read`. Khi service chỉ cần publish/consume, hãy cấp đúng quyền cần thiết cho exchange/queue dựa trên hoạt động thực tế và **không cấp quyền `configure` rộng rãi**. Tài khoản dùng để provision topology có thể khác tài khoản ứng dụng chạy thường xuyên.

| Vai trò | Việc cần làm | Quyền nên xem xét |
| --- | --- | --- |
| Pipeline/provisioner | Tạo exchange, queue, binding, áp dụng policy có kiểm soát. | Quyền khai báo/quản trị phù hợp, chỉ trong phạm vi được giao. |
| Publisher service | Gửi tới exchange đã tồn tại. | Quyền `write` phù hợp trên exchange, không mặc định cần `configure`. |
| Consumer service | Đọc từ queue đã tồn tại, ack/nack. | Quyền `read` phù hợp trên queue, không mặc định cần `configure`. |
| Service sở hữu queue của chính mình | Có thể khai báo queue/binding theo quy ước. | Quyền `configure` có giới hạn tên tài nguyên và vhost. |

Quyền chính xác còn phụ thuộc thao tác AMQP, binding, exchange và các policy cụ thể. Không suy ra rằng có quyền publish vào exchange thì tự động có quyền khai báo queue. Nếu tài khoản production không được phép declare nhưng code vẫn cố khai báo, bạn sẽ thấy `ACCESS_REFUSED`; đó là tín hiệu cần sửa cấu hình/ownership, không phải lý do để cấp quyền quản trị tràn lan.

**Tách vhost và tài khoản giữa local/test/staging/production.** Đặt tên `orders.created.q` giống nhau trong hai vhost khác nhau là có thể, nhưng không nên dùng cùng một vhost và cùng credential cho test và production. Kiểm tra chính xác `spring.rabbitmq.host`/`addresses`, port, vhost và TLS trước mỗi lần deploy. RabbitMQ Management UI (thường port `15672` nếu bật) phục vụ quan sát/quản trị HTTP, không phải cổng AMQP của Java Client.

## 8. Sai lầm hay gặp với điều kiện và topology

### 8.1. Chỉ đặt `@Profile("!prod")`

Nếu production không được gán profile `prod` (chẳng hạn do sai biến `SPRING_PROFILES_ACTIVE`), class sẽ hoạt động. Với tài nguyên demo, hãy ưu tiên `@Profile({"local", "test"})` và công tắc `app.messaging.topology.declare=true` chỉ được cấp trong môi trường cô lập. Có thể thêm kiểm tra triển khai đảm bảo production không kích hoạt các profile phục vụ thử nghiệm.

### 8.2. Chỉ đặt `spring.rabbitmq.dynamic=false`

Property này điều khiển việc Boot tự tạo `AmqpAdmin` trong điều kiện thông thường; code tự tạo admin hoặc gọi `Channel.queueDeclare` vẫn có thể tác động tới broker. Hãy kết hợp với việc không đăng ký bean demo trên production và phân quyền đúng cho service.

### 8.3. Hiểu sai rằng khai báo là nâng cấp schema

Giả sử broker đã có classic queue `orders.created.q`. Một bản deploy mới đổi bean thành:

```java
QueueBuilder.durable("orders.created.q")
        .quorum()
        .build();
```

RabbitMQ **không tự đổi classic queue sang quorum queue** chỉ vì nhận `queue.declare` cùng tên. Broker có thể từ chối `406 PRECONDITION_FAILED` do `x-queue-type` không tương thích và đóng channel khai báo. Để chuyển loại queue, cần một migration có kế hoạch: tạo queue mới, cập nhật binding/consumer, xử lý message cũ và nghiệm thu trước khi loại bỏ queue cũ.

Tương tự, thay đổi `durable`, `autoDelete`, DLX, TTL hoặc queue arguments khác có thể cần thao tác thay đổi policy hoặc migration tùy thuộc thuộc tính/phiên bản RabbitMQ. Đừng dùng `RabbitAdmin.setIgnoreDeclarationExceptions(true)` để che giấu xung đột ngoài ý muốn.

### 8.4. Coi `@ConditionalOnProperty` là khóa an toàn tuyệt đối

Nếu một operator hoặc deployment pipeline đặt nhầm `app.messaging.topology.declare=true` cùng profile cho phép, bean vẫn được tạo. Property có điều kiện giúp giảm sai sót cấu hình, nhưng vẫn cần quyền broker, CI/CD guardrail, hạ tầng riêng và quy trình review cho thay đổi topology.

### 8.5. Tạo tên queue không gắn với vòng đời dữ liệu

Một queue demo bền vững dùng tên chung có thể giữ dữ liệu sau khi ứng dụng ngừng chạy; nếu lại trỏ tới production, nó có thể tồn tại lâu dài mà không ai sở hữu. Tài nguyên thử nghiệm nên sử dụng vhost/broker cô lập, tên có quy ước rõ ràng và quy trình dọn dẹp **chỉ trong môi trường được cho phép**. Queue auto-delete/exclusive cũng không phải cơ chế thay thế việc quản lý tên và quyền.

## 9. Cách xác minh cấu hình trước khi triển khai

Đừng chỉ kiểm tra ứng dụng có khởi động được. Cần chứng minh **điều kiện khai báo hoạt động đúng ở từng môi trường** và trạng thái broker là điều mong đợi.

### Ma trận kiểm thử cấu hình

| Profile active | Property declare | Boot dynamic | Bean `OrderTopologyConfiguration`? | Kỳ vọng tự khai báo với ví dụ này |
| --- | --- | --- | --- | --- |
| `local` | `true` | `true` | Có | Có khi connection được mở và admin hoạt động. |
| `local` | `false` | `true` | Không | Không có bean topology ví dụ để admin khai báo. |
| `prod` | `true` | `false` | Không | Không tự khai báo bởi cấu hình ví dụ; kiểm tra admin/code khác. |
| `prod` | `false` | `false` | Không | Dùng topology đã được provision. |
| Không active profile | `false` | `false` | Không | Không tự khai báo bởi cấu hình ví dụ. |

Lưu ý quan trọng: việc có bean và có `RabbitAdmin` cũng chưa đồng nghĩa tài nguyên xuất hiện ngay trong broker. Hoạt động declare thường được kích hoạt **khi connection đầu tiên được mở**. Để kiểm thử local một cách có chủ đích, có thể gọi `OrderPublisher.publishCreated(...)` bằng test/endpoint phát triển sau khi đã bật broker; không thêm thao tác publish mẫu vào mỗi lần khởi động production.

### Các bước thực hành theo môi trường

1. **Local:** khởi động broker dành riêng cho dev, đặt `SPRING_PROFILES_ACTIVE=local` cùng biến môi trường kết nối; xác minh `dynamic=true`, `declare=true`, khởi chạy ứng dụng và kích hoạt publish thử. Kiểm tra exchange/queue/binding đúng vhost.
2. **Local với công tắc tắt:** đặt `app.messaging.topology.declare=false`, dùng vhost thử nghiệm mới và khởi động lại. Xác minh các bean topology không xuất hiện trong context và không có tài nguyên mới do cấu hình này sinh ra. Consumer có thể báo lỗi queue thiếu; đó là kết quả phù hợp khi không provision topology.
3. **Staging mô phỏng production:** provision exchange/queue/binding bằng pipeline hoặc công cụ quản trị trước; bật profile `staging`, giữ `dynamic=false`, `declare=false`; cho ứng dụng publish/consume và xác minh không có tài nguyên bất ngờ.
4. **Kiểm tra quyền:** dùng tài khoản publish/consume không được cấp `configure` rộng. Nếu startup có lỗi declare, truy vết nguồn tạo admin hoặc lời gọi declare thay vì cấp thêm quyền ngay lập tức.
5. **Kiểm thử sai khác:** trong một vhost test độc lập, cố ý khai báo tên queue với thuộc tính không tương thích rồi quan sát `PRECONDITION_FAILED`; dùng kết quả để kiểm tra quy trình thay đổi topology, tránh thử trên queue có dữ liệu thật.
6. **Kiểm tra triển khai:** xem giá trị profile và property **sau khi hợp nhất các nguồn config** (file, biến môi trường, command line, config server...) để phát hiện override ngoài dự kiến.

### Các dấu hiệu trong log và trên broker

| Dấu hiệu | Diễn giải cần kiểm tra | Hành động tiếp theo |
| --- | --- | --- |
| Có bean `Queue` nhưng chưa thấy queue trong Management UI | Chưa có connection hoặc không có admin khai báo. | Kiểm tra bean `AmqpAdmin`, vhost và thời điểm mở connection. |
| Resource xuất hiện khi lần đầu publish | `RabbitAdmin` được kích hoạt trên connection đầu tiên. | Xác nhận profile/property/admin có đúng chủ đích. |
| `ACCESS_REFUSED` khi declare | Ứng dụng cố quản lý tài nguyên ngoài quyền được cấp. | Xác định nơi phát sinh declare và ownership. |
| `PRECONDITION_FAILED` khi declare | Thuộc tính của resource đã tồn tại không tương thích. | So sánh queue/exchange/arguments với topology thật và lập kế hoạch migration. |
| Listener không tìm thấy queue | Topology chưa provision, nhầm vhost hoặc listener chạy trước bước cấp tài nguyên. | Đảm bảo resource tồn tại và phụ thuộc triển khai đúng thứ tự. |
| Thấy queue không mong muốn trên production | Có thể còn admin thủ công, declarable khác, listener bindings hoặc job provisioning sai môi trường. | Kiểm tra log admin, audit của broker, config thực tế và tài khoản liên quan. |

## 10. Những điểm cần nhớ về an toàn message và vận hành

Việc tắt tự khai báo **không** tự đảm bảo việc gửi nhận message hoạt động đúng. Trước khi service chạy production, cần provision topology nhất quán với publisher/consumer: exchange type, routing key, binding, queue type (classic/quorum), DLX, TTL, prefetch và các policy liên quan.

- **Publisher confirm** cho biết broker xác nhận publish theo cơ chế confirm; không chứng minh consumer đã xử lý thành công.
- **Consumer acknowledgement** xác nhận delivery theo listener mode; không thay thế cơ chế idempotency khi message có thể bị giao lại.
- **Retry/dead-letter** cần cấu hình có chủ đích ở ứng dụng và broker; không tự hoạt động đúng chỉ vì dùng `RabbitTemplate` và `@RabbitListener`.
- **Quorum queue** cần được khai báo phù hợp với broker và không thể thay đổi kiểu queue đang tồn tại bằng redeclare đơn giản.
- **Giới hạn tải** cần kết hợp prefetch, concurrency, giới hạn worker và quan sát `ready`/`unacked`; bật/tắt admin không phải công cụ kiểm soát tải.
- **Bảo mật** cần quản lý secret, TLS và quyền user/vhost riêng cho từng môi trường.

Một kiến trúc production thông dụng là pipeline hạ tầng khai báo tài nguyên, service ứng dụng chỉ sử dụng exchange/queue được provision, và CI/CD kiểm tra contract giữa hai phía. Nếu tổ chức chủ động cho service tự sở hữu topology, hãy ghi rõ danh sách tài nguyên, quyền configure, cách migration và điều kiện deployment để tránh nhiều service cùng sửa một queue.

## 11. Bài tập và câu hỏi tự đánh giá

**Bài tập 1 — Hai chế độ hoạt động.** Dùng ví dụ Java ở phần 5. Chạy một vhost `local` cho phép auto declare và một vhost `staging` được provision trước. Chứng minh rằng ứng dụng sử dụng cùng `RabbitTemplate` và `@RabbitListener` nhưng chỉ đăng ký bean `OrderTopologyConfiguration` khi có profile/property phù hợp.

**Bài tập 2 — Phát hiện config nguy hiểm.** Giả lập trường hợp người triển khai quên active profile, hoặc chỉ đặt `spring.rabbitmq.dynamic=false` nhưng có bean `RabbitAdmin` tự định nghĩa. Nêu chính xác rào chắn nào còn hiệu lực và rào chắn nào bị bỏ qua.

**Bài tập 3 — Thiết kế ownership.** Một service phát sự kiện đơn hàng và ba service tiêu thụ cần queue riêng. Hãy phân định ai sở hữu exchange, queue/binding của từng consumer, tài khoản nào có quyền configure và cách kiểm thử topology contract trước production.

**Câu hỏi ôn tập:**

1. Vì sao Spring bean `Queue` tồn tại chưa chứng minh broker có queue tương ứng?
2. `@Profile({"local", "test"})` và `@ConditionalOnProperty` kết hợp theo điều kiện nào? Thiếu property có kích hoạt cấu hình ở ví dụ không?
3. `spring.rabbitmq.dynamic=false` có chặn `channel.queueDeclare(...)` của Java Client không? Vì sao?
4. `@RabbitListener(queues = "orders.created.q")` khác gì `@RabbitListener(bindings = @QueueBinding(...))` về ownership topology?
5. Vì sao dùng `@Profile("!prod")` làm bảo vệ duy nhất có thể dẫn đến sai sót?
6. Nếu thay classic queue bằng quorum queue nhưng giữ tên cũ, lỗi nào có thể xảy ra và cách xử lý đúng là gì?
7. Nếu code cho phép khai báo nhưng tài khoản không có `configure` trên vhost, cần giải quyết vấn đề ở đâu?

**Tiêu chí hoàn thành:** triển khai được cấu hình có điều kiện bằng profile và property, xác minh được `RabbitAdmin` chỉ khai báo tài nguyên ở môi trường cho phép, phân biệt được khai báo tự động với provisioning bên ngoài, và chứng minh được production dùng topology đã cấp trước theo quyền tối thiểu. Những nguyên tắc này giúp hệ thống Spring Boot và RabbitMQ mở rộng an toàn khi triển khai retry, dead-letter, quorum queue và các cơ chế nhắn tin đáng tin cậy.
