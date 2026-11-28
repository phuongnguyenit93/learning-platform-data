# Quan hệ giữa Spring Boot, Spring AMQP và RabbitMQ Java Client

## 1. Vì sao cần phân biệt ba thành phần này?

Trong một hệ thống gửi nhận thông điệp bất đồng bộ, lập trình viên Java có thể thao tác trực tiếp với RabbitMQ bằng `com.rabbitmq.client.Channel`, hoặc dùng `RabbitTemplate`, `@RabbitListener` và các bean cấu hình của Spring. Các API này cùng phục vụ RabbitMQ nhưng nằm ở **những tầng khác nhau**. Hiểu rõ vai trò của từng tầng giúp chọn đúng nơi cấu hình connection, khai báo topology, xử lý xác nhận thông điệp và khắc phục sự cố.

Đây là bài mở đầu chương **Spring Boot và topology** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module hướng đến xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java hoặc Spring AMQP; các nội dung tiếp theo bao gồm publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn có thể:

- Phân biệt RabbitMQ broker, RabbitMQ Java Client, Spring AMQP và Spring Boot.
- Giải thích đường đi từ `RabbitTemplate`/`@RabbitListener` xuống AMQP và ngược lại.
- Hiểu tại sao thường chỉ cần `spring-boot-starter-amqp` trong ứng dụng Spring Boot.
- Khai báo một exchange, queue, binding và kiểm tra việc định tuyến thông điệp bằng Spring AMQP.
- Chỉ ra nơi áp dụng connection, acknowledgement, publisher confirm, retry và bảo mật.

## 2. Kiến trúc các tầng

```mermaid
flowchart TB
    APP[Code nghiệp vụ của ứng dụng] --> BOOT[Spring Boot<br/>Auto-configuration và cấu hình ứng dụng]
    BOOT --> AMQP[Spring AMQP / Spring Rabbit<br/>RabbitTemplate, @RabbitListener, RabbitAdmin]
    AMQP --> CLIENT[RabbitMQ Java Client<br/>ConnectionFactory, Connection, Channel]
    CLIENT <-->|AMQP 0-9-1 qua TCP/TLS| BROKER[(RabbitMQ broker)]
    BROKER --> EX[Exchange]
    EX -->|Binding + routing key| Q[Queue]
    Q --> CONSUMER[Consumer nhận thông điệp]
```

Sơ đồ cho thấy **quan hệ phụ thuộc điển hình khi ứng dụng dùng Spring Boot starter**. Nó không có nghĩa Spring Boot trực tiếp gửi frame AMQP, và cũng không có nghĩa RabbitMQ broker là một thành phần chạy bên trong JVM của ứng dụng.

| Thành phần | Bản chất và vai trò | Các API/khái niệm cần nhớ |
| --- | --- | --- |
| **RabbitMQ broker** | Máy chủ nhận, định tuyến, lưu giữ và phân phối thông điệp theo cấu hình. Chạy độc lập với ứng dụng Java. | Exchange, queue, binding, routing key, vhost, policy, user/permission. |
| **RabbitMQ Java Client** | Thư viện Java giao tiếp trực tiếp với broker bằng AMQP 0-9-1, quản lý kết nối và kênh AMQP. | `com.rabbitmq.client.ConnectionFactory`, `Connection`, `Channel`, `basicPublish`, `basicConsume`, `basicAck`. |
| **Spring AMQP** | Bộ abstraction tích hợp messaging với hệ sinh thái Spring; **Spring Rabbit** là phần hỗ trợ RabbitMQ. Bọc và sử dụng Java Client ở tầng thấp hơn. | `RabbitTemplate`, `@RabbitListener`, listener container, `RabbitAdmin`, `Queue`, `Exchange`, `Binding`. |
| **Spring Boot** | Thiết lập ứng dụng Spring, dependency management và auto-configuration dựa trên starter/property/bean hiện diện; giúp giảm cấu hình thủ công. | `spring-boot-starter-amqp`, `spring.rabbitmq.*`, auto-configured connection factory/template/listener infrastructure. |

**Một câu dễ nhớ:** Broker thực hiện việc nhận và định tuyến; Java Client nói chuyện với broker; Spring AMQP cung cấp API ứng dụng thuận tiện; Spring Boot lắp ghép và cấu hình các thành phần Spring đó.

### Phân biệt Spring AMQP và Spring Rabbit

*Spring AMQP* là tên dự án tích hợp Spring với AMQP. Trong đó, `spring-amqp` cung cấp các abstraction chung như `Message`, `MessageProperties`, `AmqpTemplate` và các đối tượng biểu diễn topology. `spring-rabbit` cung cấp implementation và infrastructure cho RabbitMQ, ví dụ `RabbitTemplate`, listener container, `RabbitAdmin`, `CachingConnectionFactory`. Còn artifact `com.rabbitmq:amqp-client` là client nền tảng do hệ sinh thái RabbitMQ cung cấp.

Trong một ứng dụng Spring Boot dùng RabbitMQ, dependency thông thường được đưa vào qua starter thay vì tự khai báo từng artifact một.

## 3. Dependency: vì sao chỉ cần starter?

Với dự án đã sử dụng Spring Boot và dependency management tương ứng, thêm Maven dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Hoặc dùng Gradle (Groovy DSL):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

Đối với Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
```

Starter này kéo theo Spring AMQP/Spring Rabbit và các dependency cần thiết của RabbitMQ Java Client theo phiên bản Spring Boot quản lý. Ví dụ **không ghi phiên bản trực tiếp** vì giả định dự án đã dùng Spring Boot parent/BOM hoặc plugin cấu hình dependency management phù hợp. Nếu không dùng cơ chế quản lý phiên bản của Spring Boot, cần cấu hình phiên bản dependency rõ ràng, tương thích nhau.

**Không nên thêm một phiên bản `amqp-client` riêng chỉ để dùng `RabbitTemplate`**: dự án có thể vô tình ghi đè dependency được Spring Boot quản lý, dẫn đến lệch API hoặc lỗi tương thích. Nếu cần truy cập Java Client trực tiếp ở một luồng công việc đặc biệt, hãy kiểm tra dependency tree trước; phần lớn dự án dùng starter đã có thư viện này trên classpath.

## 4. Hai loại `ConnectionFactory` dễ nhầm lẫn

Một trong những lỗi phổ biến nhất khi học cùng lúc Java Client và Spring AMQP là import nhầm `ConnectionFactory`.

```java
// RabbitMQ Java Client: cấu hình kết nối ở tầng AMQP gốc.
com.rabbitmq.client.ConnectionFactory nativeFactory =
        new com.rabbitmq.client.ConnectionFactory();

// Spring AMQP: abstraction cho kết nối, được dùng bởi RabbitTemplate,
// RabbitAdmin và listener container.
org.springframework.amqp.rabbit.connection.ConnectionFactory springFactory;
```

| Thuộc tính | Java Client `ConnectionFactory` | Spring AMQP `ConnectionFactory` |
| --- | --- | --- |
| Package | `com.rabbitmq.client` | `org.springframework.amqp.rabbit.connection` |
| Kiểu | Lớp cụ thể cấu hình và tạo native connection. | Interface; một implementation phổ biến là `CachingConnectionFactory`. |
| Đối tượng được tạo/quản lý | `com.rabbitmq.client.Connection`, `Channel`. | Kết nối/kênh qua abstraction và vòng đời do Spring quản lý. |
| Ai sử dụng? | Code dùng Java Client trực tiếp. | `RabbitTemplate`, listener container, `RabbitAdmin` và các thành phần Spring Rabbit. |
| Có tự cache channel không? | Không tự biến mọi channel thành channel pool dùng chung an toàn. | `CachingConnectionFactory` có cơ chế cache channel và quản lý cách dùng channel cho Spring. |

Khi có starter và cấu hình thông thường, Spring Boot có thể tự tạo một `CachingConnectionFactory` (kiểu Spring) bằng các property `spring.rabbitmq.*`, rồi dùng bean đó để cung cấp `RabbitTemplate` và listener infrastructure. Bạn thường **không cần** tự gọi `new com.rabbitmq.client.ConnectionFactory()`.

Nếu ứng dụng cần nhiều vhost, nhiều broker hoặc chính sách connection khác nhau, có thể khai báo các bean Spring connection factory riêng và cấu hình từng template/listener container tương ứng. Khi tự tạo bean, cần hiểu điều kiện auto-configuration của Boot để tránh các bean trùng hoặc được chọn sai.

## 5. Cấu hình broker trong Spring Boot

Tạo `src/main/resources/application.yml` cho dự án Spring Boot hiện có:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
```

Các biến `RABBITMQ_USERNAME` và `RABBITMQ_PASSWORD` cần được cấp qua môi trường chạy hoặc secret manager. Broker thường nhận kết nối AMQP không mã hóa trên port `5672`; khi bật TLS và broker cấu hình listener tương ứng, thường sử dụng `5671` cùng cấu hình SSL phù hợp. Port quản trị `15672` (nếu bật plugin management) **không phải port kết nối AMQP**.

Các property trên giúp Boot cấu hình factory của Spring; Spring Rabbit dùng Java Client để mở kết nối tới broker. `localhost` chỉ phù hợp khi broker truy cập được từ **môi trường chạy ứng dụng**; trong Docker/Kubernetes phải dùng hostname/service DNS của broker. Đồng thời kiểm tra tài khoản có quyền trên đúng vhost, nhất là khi không dùng vhost `/`.

Quá trình tạo bean Spring không luôn đồng nghĩa broker đã sẵn sàng. Kết nối thực tế có thể được mở khi template được dùng, listener bắt đầu hoạt động hoặc `RabbitAdmin` thực hiện khai báo. Vì thế một ứng dụng có thể khởi tạo được vài bean nhưng vẫn thất bại khi kết nối, xác thực hoặc khai báo topology.

## 6. Topology là gì và ai sở hữu nó?

**Topology RabbitMQ** mô tả các exchange, queue, binding và các thuộc tính liên quan (durable, auto-delete, arguments, dead-letter, TTL, loại queue...). Những thực thể này được quản lý tại **broker**, không nằm trong `RabbitTemplate` hoặc `Channel` của một ứng dụng cụ thể.

Ví dụ chức năng xử lý đơn hàng:

```mermaid
flowchart LR
    P[Order Service<br/>RabbitTemplate] -->|routing key: orders.created| E{{Topic Exchange<br/>orders.events.x}}
    E -->|binding key: orders.created| Q[(Queue<br/>orders.created.q)]
    Q --> L[Notification Service<br/>@RabbitListener]
```

Trong ví dụ này, publisher gửi một thông điệp tới exchange `orders.events.x` với routing key `orders.created`. Broker dựa vào binding để chuyển bản sao thông điệp tới queue `orders.created.q`. Consumer đọc từ queue. **Publisher không cần biết cụ thể consumer nào đang nhận**.

### Khai báo topology bằng Spring bean

Trong cùng ứng dụng Spring Boot, tạo file `OrderTopologyConfig.java`:

```java
package example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopologyConfig {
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
            Queue ordersQueue, TopicExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

Đoạn code trên tạo **các bean mô tả topology** trong ApplicationContext. Khi `RabbitAdmin`/`AmqpAdmin` được cấu hình và có kết nối phù hợp, Spring Rabbit có thể thực thi các lệnh khai báo AMQP tương ứng trên broker. Với cấu hình Spring Boot thông thường, cơ chế khai báo tự động thường được bật (`spring.rabbitmq.dynamic`); nếu quản lý topology hoàn toàn bên ngoài ứng dụng, phải điều chỉnh cơ chế khai báo/ownership phù hợp.

Phân biệt hai thời điểm:

1. **Khởi tạo context:** Spring biết các bean `TopicExchange`, `Queue` và `Binding`.
2. **Khai báo với broker:** RabbitAdmin dùng connection/channel để gửi lệnh `exchangeDeclare`, `queueDeclare`, `queueBind`; có thể xảy ra khi connection được thiết lập và phụ thuộc vào cấu hình admin.

Việc thêm bean **không ép broker âm thầm sửa một queue đã có thuộc tính khác**. Nếu queue cùng tên tồn tại với `durable`, `x-queue-type` hoặc một số argument không tương thích, RabbitMQ có thể trả lỗi `PRECONDITION_FAILED` và đóng channel khai báo. Thay đổi kiểu queue classic/quorum cần một kế hoạch migration cụ thể; không đổi kiểu bằng cách sửa bean rồi kỳ vọng broker cập nhật tại chỗ.

## 7. Publisher và consumer với Spring AMQP

### Publisher: `RabbitTemplate`

```java
package example.orders;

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
                OrderTopologyConfig.EXCHANGE,
                OrderTopologyConfig.ROUTING_KEY,
                orderId
        );
    }
}
```

`convertAndSend` nhận đối tượng Java, dùng `MessageConverter` để tạo AMQP message rồi gửi qua connection/channel được Spring Rabbit quản lý. Với payload `String` trong ví dụ, converter mặc định phù hợp để bắt đầu; khi gửi POJO/JSON cần thống nhất format, content type và `MessageConverter` giữa publisher/consumer.

**Không nhầm lẫn:** `convertAndSend()` thực thi mà không ném lỗi **không chứng minh consumer đã xử lý thành công**. Để biết broker có xác nhận publish, cần cấu hình publisher confirms và quan sát kết quả; để biết message không định tuyến được, cần quan tâm mandatory/returns hoặc các cơ chế phù hợp. Đảm bảo xử lý thành công ở consumer lại là một vòng xác nhận khác.

### Consumer: `@RabbitListener`

```java
package example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(queues = OrderTopologyConfig.QUEUE)
    public void onOrderCreated(String orderId) {
        System.out.println("Received order: " + orderId);
        // Xử lý nghiệp vụ tại đây.
    }
}
```

Trong dự án Spring Boot có starter AMQP, auto-configuration cung cấp infrastructure cho listener và các cấu hình container thông thường. Có thể thêm `@EnableRabbit` trong cấu hình Spring nếu ứng dụng không bật sẵn cơ chế xử lý `@RabbitListener` hoặc cần cấu hình tường minh.

Ví dụ này yêu cầu package `example.orders` nằm trong vùng component scan của Spring Boot và broker/vhost đã sẵn sàng. Sau khi gọi `publishCreated("order-1001")` từ một luồng nghiệp vụ, listener có thể nhận `order-1001` nếu queue đã được khai báo và consumer đang chạy. Phương thức publisher trong ví dụ không được tự gọi ở startup, vì vậy cần chủ động gọi nó qua endpoint, service hoặc test integration để kiểm tra luồng cuối đến cuối.

### So sánh cùng một nghiệp vụ ở hai tầng API

| Việc cần làm | RabbitMQ Java Client thuần | Spring AMQP/Spring Rabbit |
| --- | --- | --- |
| Mở kết nối | `nativeFactory.newConnection()` | Spring `ConnectionFactory` và lifecycle do framework quản lý. |
| Mở channel | `connection.createChannel()` | Template/container mượn/quản lý channel qua factory. |
| Gửi thông điệp | `channel.basicPublish(exchange, key, props, body)` | `rabbitTemplate.convertAndSend(exchange, key, payload)` |
| Đăng ký consumer | `channel.basicConsume(...)` và callback | `@RabbitListener` cùng listener container. |
| Khai báo exchange | `channel.exchangeDeclare(...)` | `TopicExchange` bean và `RabbitAdmin`; hoặc gọi admin tường minh. |
| Khai báo queue/binding | `queueDeclare(...)`, `queueBind(...)` | `Queue`/`Binding` bean và `RabbitAdmin`. |
| Xác nhận consumer | `basicAck`/`basicNack` do code chủ động dùng khi manual ack | Container có `AcknowledgeMode`; có thể chọn auto, manual hoặc none theo nhu cầu. |

## 8. Ack, confirm, concurrency và retry nằm ở tầng nào?

Nhiều hành vi có liên quan nhau nhưng **không tương đương**:

| Cơ chế | Ý nghĩa | Nơi cấu hình/chịu trách nhiệm |
| --- | --- | --- |
| **Publisher confirm** | Broker xác nhận đã xử lý publish ở mức broker theo cơ chế confirms. | Java Client `confirmSelect`/confirm callbacks; Spring Rabbit qua `RabbitTemplate` và cấu hình confirms của connection factory. |
| **Consumer acknowledgement** | Consumer xác nhận delivery đã được xử lý để broker có thể loại nó khỏi trạng thái unacked. | Java Client `basicAck`/`basicNack`; Spring listener container theo ack mode và kết quả callback. |
| **Retry** | Quy tắc thử lại sau lỗi tạm thời. | Ứng dụng/Spring retry interceptor, cơ chế DLX/TTL/delayed exchange hoặc điều phối riêng; không tự phát sinh chỉ vì dùng starter. |
| **Dead-letter** | Chuyển message bị reject, hết TTL hoặc các điều kiện được broker hỗ trợ sang đường xử lý khác. | Chủ yếu ở topology/policy RabbitMQ; Spring có thể khai báo arguments hoặc chọn chiến lược reject. |
| **Prefetch/concurrency** | Giới hạn số delivery chưa ack và số consumer xử lý song song. | `basicQos`/consumer channel ở Java Client; listener container và property Spring Rabbit ở Spring. |
| **Quorum queue** | Loại queue được RabbitMQ triển khai bằng cơ chế sao chép/đồng thuận phù hợp. | Khai báo queue arguments/policy trên broker, không phải một biến thể `RabbitTemplate`. |

### Cảnh báo quan trọng: hai nghĩa của từ “auto ack”

Trong RabbitMQ Java Client, `basicConsume(queue, true, ...)` nghĩa là **broker auto-ack**: delivery được broker coi như đã xử lý mà không chờ ứng dụng gửi ack. Ngược lại, `AcknowledgeMode.AUTO` của Spring listener container thường nghĩa là **container gửi ack sau khi listener trả về thành công**, và xử lý reject/nack khi listener lỗi theo cấu hình. Đừng hiểu `AUTO` của Spring là `autoAck=true` ở `basicConsume`.

`AcknowledgeMode.MANUAL` cho phép code listener chủ động gửi ack/nack, cần chú ý delivery tag và channel; `AcknowledgeMode.NONE` thường tương ứng với broker auto-ack. Khi handler lỗi, cơ chế retry/requeue/reject chịu ảnh hưởng của container, exception handler và broker; mặc định không đảm bảo đã có retry theo backoff hoặc DLQ. Một message lỗi cố định có thể bị giao lại liên tục nếu cấu hình requeue không phù hợp.

### Thread safety của channel: Spring giúp gì?

Với Java Client thuần, **không nên chia sẻ một `Channel` để nhiều thread publish đồng thời**. `RabbitTemplate` được thiết kế để các luồng ứng dụng gọi publish thông qua cơ chế quản lý channel của Spring, và `CachingConnectionFactory` có thể tái sử dụng channel khi thích hợp. Điều đó **không biến một native `Channel` bất kỳ thành thread-safe**. Nếu truy cập `Channel` trực tiếp (ví dụ qua callback cấp thấp), vẫn phải tuân thủ quy tắc ownership, lifecycle và tránh publish đồng thời không kiểm soát.

Consumer `@RabbitListener` được quản lý bởi listener container, bao gồm thread và channel tương ứng. Khi tăng `concurrency` hoặc `prefetch`, cần đo throughput, CPU và các phụ thuộc downstream; tăng số consumer không đồng nghĩa xử lý sẽ nhanh hơn nếu database hoặc API đã bão hòa.

## 9. Quyền sở hữu topology trong hệ thống nhiều service

Giả sử `Order Service` publish sự kiện còn `Notification Service` lắng nghe. Cả hai có thể có dependency Spring AMQP, nhưng **không nhất thiết cả hai đều có quyền khai báo hoặc chỉnh sửa cùng một queue**.

Các mô hình thường gặp:

1. **Ứng dụng tự khai báo:** Bean topology và RabbitAdmin tạo exchange/queue/binding khi khởi động/kết nối. Phù hợp môi trường demo hoặc topology do chính service sở hữu, với quyền được cấp rõ ràng.
2. **Topology do hạ tầng quản lý:** Queue, exchange, binding và policy được cấp trước bằng automation/Infrastructure as Code. Ứng dụng chỉ publish/consume theo contract; cần kiểm soát tính nhất quán tên, loại và quyền giữa môi trường.
3. **Phân chia trách nhiệm:** Service phát sự kiện sở hữu exchange; service tiêu thụ quản lý queue và binding của mình, theo quy ước chung. Cách này hỗ trợ thêm consumer mới mà không buộc publisher biết chi tiết mỗi queue.

Một vhost chứa các tên exchange/queue có thể trùng giữa môi trường nếu dùng chung broker; vì vậy nên tổ chức vhost, quyền user và convention đặt tên rõ ràng. Khi dùng quorum queue, TTL, dead-letter hay giới hạn chiều dài queue, hãy đồng thuận nơi khai báo các thuộc tính đó trước khi triển khai. Sai khác giữa khai báo ứng dụng và cấu hình hiện tại của broker thường gây `PRECONDITION_FAILED`, không phải broker tự di chuyển hoặc nâng cấp dữ liệu.

## 10. Quy trình kiểm chứng từ đầu đến cuối

Với một ứng dụng Spring Boot đã có starter, cấu hình broker và các lớp Java bên trên, thực hiện theo thứ tự:

1. Khởi động RabbitMQ broker, kiểm tra listener AMQP, credentials và vhost; cấp quyền thích hợp cho tài khoản ứng dụng.
2. Chạy Spring Boot; kiểm tra log của connection factory, RabbitAdmin và listener container. Xác minh exchange `orders.events.x`, queue `orders.created.q` và binding `orders.created` tồn tại trên broker.
3. Gọi `orderPublisher.publishCreated("order-1001")` từ một endpoint/test/command của ứng dụng. Xác nhận không có exception ở phía publisher, sau đó quan sát queue và listener.
4. Kiểm tra log `Received order: order-1001`. Nếu consumer đang chạy, message có thể được xử lý rất nhanh nên queue không giữ message ở trạng thái ready lâu.
5. Dừng consumer, gửi thêm một message và kiểm tra message chờ trong queue; khởi động lại consumer và quan sát message được nhận. Với queue durable cùng dữ liệu persistent thích hợp, việc tồn tại qua broker restart còn tùy điều kiện đảm bảo lưu trữ/durability của message.
6. Chủ động thử một tình huống lỗi ở listener tại môi trường phát triển và quan sát trạng thái redelivery/unacked theo cấu hình. Không mặc định đó là một dead-letter workflow đã được thiết kế.

Nếu gặp lỗi, xác định tầng phát sinh thay vì chỉ kiểm tra dependency:

| Triệu chứng | Tầng nghi vấn | Hướng kiểm tra |
| --- | --- | --- |
| `RabbitTemplate`/`@RabbitListener` bean không hoạt động | Spring Boot / Spring AMQP | Starter, component scan, auto-configuration, `@EnableRabbit` khi cần. |
| `Connection refused`, authentication failure | Java Client ↔ broker | Host/port, network, credential, vhost, TLS, quyền truy cập. |
| `PRECONDITION_FAILED` khi declare | Topology trên broker | Kiểu queue, durable, auto-delete, arguments, quyền và định nghĩa cũ. |
| Publish không lỗi nhưng queue rỗng | Routing/exchange/binding | Exchange, routing key, bindings, message bị unroutable, listener đã tiêu thụ nhanh. |
| Listener nhận rồi xử lý lại message | Ack/requeue/reconnect | Ack mode, exception, redelivery, idempotency và chính sách retry. |
| Queue `unacked` tăng, throughput giảm | Consumer/concurrency | Prefetch, thread/container, thời gian xử lý, database/API downstream. |

Một số nguyên tắc khi đưa vào production: không đưa password vào Git/log; cân nhắc TLS và hostname verification; phân quyền user/vhost tối thiểu; theo dõi publish confirms, returns, `ready`/`unacked`, connection/channel, latency xử lý và broker resource alarms. Lựa chọn Java Client trực tiếp hay Spring AMQP không thay thế cho yêu cầu thiết kế **idempotency, retry, dead-letter và quan sát vận hành**.

## 11. Khi nào chọn Spring AMQP và khi nào dùng Java Client trực tiếp?

| Bối cảnh | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| REST/service nền Spring Boot cần gửi sự kiện và nhận queue | Spring AMQP/Spring Rabbit qua starter | Tích hợp DI, cấu hình, lifecycle, listener và converter nhất quán. |
| Cần khai báo exchange/queue/binding bằng Java config | Spring AMQP với `Queue`, `Exchange`, `Binding`, `RabbitAdmin` | Mô tả topology rõ trong Spring context và tận dụng cơ chế quản lý. |
| Ứng dụng Java thuần không dùng Spring | RabbitMQ Java Client | Không cần container Spring; điều khiển connection/channel trực tiếp. |
| Cần sử dụng API AMQP rất thấp hoặc một khả năng chưa được wrapper hỗ trợ | Java Client trực tiếp trong phạm vi được quản lý cẩn thận | Truy cập API gốc, đồng thời tự chịu trách nhiệm thread safety, lifecycle và error handling. |
| Ứng dụng Spring vừa cần phần lớn thao tác thường gặp vừa có một tác vụ đặc biệt | Spring Rabbit làm tầng chính; callback/native API khi thực sự cần | Giữ kiến trúc thống nhất nhưng vẫn có đường xuống thấp hơn có kiểm soát. |

Lưu ý phạm vi: RabbitMQ **Streams** sử dụng mô hình/API riêng khi làm việc với stream protocol và các thư viện tương ứng. Không được mặc định mọi trường hợp dùng “RabbitMQ” đều gửi qua API `Channel` của AMQP 0-9-1.

## 12. Câu hỏi tự kiểm tra

1. Khi ứng dụng gọi `RabbitTemplate.convertAndSend()`, thành phần nào thực sự gửi frame AMQP tới broker? Spring Boot có trực tiếp xử lý routing không?
2. `com.rabbitmq.client.ConnectionFactory` khác `org.springframework.amqp.rabbit.connection.ConnectionFactory` ở điểm nào? `CachingConnectionFactory` thuộc tầng nào?
3. Vì sao tạo một `@Bean Queue` không nhất thiết đã tạo queue tương ứng trên RabbitMQ ngay tại thời điểm khởi tạo bean?
4. Khi `@RabbitListener` dùng chế độ `AUTO`, nó khác gì `basicConsume(..., autoAck=true, ...)` của Java Client?
5. Publisher confirm có chứng minh consumer đã lưu đơn hàng vào database không? Nếu không, cần thêm cơ chế nào?
6. Tại sao đổi `QueueBuilder.durable(...).build()` sang cấu hình quorum queue có thể thất bại nếu queue cùng tên đã tồn tại?
7. Với hệ thống gồm nhiều microservice, ai nên sở hữu việc tạo exchange, queue và binding? Hãy nêu một phương án phù hợp với quyền truy cập và vòng đời triển khai.

**Tiêu chí hoàn thành:** giải thích chính xác mối quan hệ **Spring Boot → Spring AMQP/Spring Rabbit → RabbitMQ Java Client → RabbitMQ broker**, hiểu nơi topology được khai báo và thực thi, cấu hình starter và một luồng publish/consume đơn giản, đồng thời phân biệt được consumer acknowledgement, publisher confirm và khả năng định tuyến. Đây là nền tảng để triển khai các bài thực hành RabbitMQ nâng cao theo đúng tầng trách nhiệm.
