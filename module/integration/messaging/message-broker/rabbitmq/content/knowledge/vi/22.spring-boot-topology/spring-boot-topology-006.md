# Khai báo Queue, Exchange, Binding bằng Spring bean

> **Chương:** Spring Boot và topology  
> **Phạm vi:** Spring Boot, Spring AMQP và RabbitMQ; mô tả topology bằng các bean `Queue`, `Exchange`, `Binding`; cơ chế khai báo qua `RabbitAdmin`, các lựa chọn định tuyến và lưu ý vận hành.

## 1. Tại sao nên khai báo topology trong Spring Boot?

Giả sử dịch vụ đặt hàng phát một sự kiện `orders.created`. Dịch vụ vận chuyển và dịch vụ gửi thông báo đều cần nhận sự kiện này, nhưng chúng cần được tách thành hai luồng tiêu thụ độc lập. RabbitMQ chuyển thông điệp qua **exchange**, **binding** và **queue**:

- **Exchange** nhận message từ producer, dùng loại exchange và thông tin định tuyến để quyết định queue đích.
- **Queue** chứa các message chờ consumer nhận và xử lý.
- **Binding** nối queue với exchange, có thể kèm binding key hoặc điều kiện trên headers.
- **Routing key** đi cùng message được publisher gửi; cách dùng key phụ thuộc loại exchange.

```mermaid
flowchart LR
    P[Order Service / Publisher] -->|orders.created| E{Topic Exchange}
    E -->|orders.created| Q1[(shipping.orders.q)]
    E -->|orders.*| Q2[(notification.orders.q)]
    Q1 --> C1[Shipping Consumer]
    Q2 --> C2[Notification Consumer]
```

Nếu tạo queue, exchange, binding thủ công bằng RabbitMQ Management UI, một môi trường có thể thiếu binding hoặc cấu hình khác môi trường còn lại. Với Spring AMQP, ta khai báo topology dưới dạng các **Spring bean**. Khi `RabbitAdmin` được kích hoạt và kết nối tới broker, nó sẽ gửi các lệnh khai báo để broker tạo tài nguyên tương ứng.

Cuối bài, người học cần viết được một cấu hình topology đầy đủ, sử dụng topology từ publisher/consumer, phân biệt tên bean với tên tài nguyên RabbitMQ và biết cách thay đổi topology mà không gây lỗi cho queue đang hoạt động.

## 2. Chuẩn bị môi trường

Ứng dụng sử dụng Spring Boot cùng `spring-boot-starter-amqp`. Chẳng hạn, với Maven đã quản lý phiên bản qua Spring Boot parent hoặc BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Tương đương trong Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

Ví dụ cấu hình `application.yml` trong môi trường local:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    username: guest
    password: guest
    dynamic: true
```

Tài khoản `guest` thường chỉ được RabbitMQ cho phép kết nối từ localhost. Trên môi trường thật, dùng thông tin kết nối lấy từ secrets/environment và quyền được cấp cho đúng virtual host. Trong cấu hình Spring Boot thông dụng, `spring.rabbitmq.dynamic=true` cho phép tự tạo một bean `AmqpAdmin` / `RabbitAdmin` để khai báo topology; khi tắt tùy chọn này hoặc thay đổi auto-configuration, cần kiểm tra cách khai báo tài nguyên.

| Đối tượng | Tồn tại ở đâu? | Vai trò |
| --- | --- | --- |
| `@Bean Queue` | Spring ApplicationContext | Mô tả queue mong muốn |
| Queue thật | RabbitMQ broker trong một virtual host | Chứa và phân phối message |
| `@Bean Exchange` | Spring ApplicationContext | Mô tả exchange mong muốn |
| Exchange thật | RabbitMQ broker | Nhận và định tuyến message |
| `@Bean Binding` | Spring ApplicationContext | Mô tả quan hệ giữa exchange và queue |
| `RabbitAdmin` | Ứng dụng Spring | Khai báo các tài nguyên với RabbitMQ qua connection |

**Điểm cốt lõi:** một bean Java không tự biến thành queue hay exchange tồn tại trên broker. Phải có thành phần thực hiện AMQP declare, chẳng hạn `RabbitAdmin`, và cần connection, quyền truy cập, vhost hợp lệ.

## 3. Cấu hình Java đầy đủ: Queue + TopicExchange + Binding

Ví dụ sau xây dựng một queue nhận các sự kiện tạo đơn bằng topic exchange. Có thể đặt cấu hình trong `com.example.orders.config.RabbitTopologyConfig`:

```java
package com.example.orders.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class RabbitTopologyConfig {

    public static final String ORDERS_EXCHANGE = "app.orders.events";
    public static final String ORDER_CREATED_QUEUE = "app.orders.created.q";
    public static final String ORDER_CREATED_KEY = "orders.created";

    @Bean
    public Queue orderCreatedQueue() {
        return QueueBuilder.durable(ORDER_CREATED_QUEUE).build();
    }

    @Bean
    public TopicExchange ordersExchange() {
        return new TopicExchange(ORDERS_EXCHANGE, true, false);
    }

    @Bean
    public Binding orderCreatedBinding(
            @Qualifier("orderCreatedQueue") Queue queue,
            @Qualifier("ordersExchange") TopicExchange exchange) {

        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(ORDER_CREATED_KEY);
    }
}
```

### Giải thích `Queue` bean

```java
QueueBuilder.durable("app.orders.created.q").build();
```

Câu lệnh tạo một đối tượng mô tả queue mang tên `app.orders.created.q`, với `durable=true`, `exclusive=false` và `autoDelete=false`. Queue durable được thiết kế để tồn tại qua broker restart theo khả năng lưu trữ và cấu hình triển khai.

**Durable queue không tự bảo đảm nội dung message luôn bền vững:** với yêu cầu tin cậy, cần xem thêm message persistence, publisher confirms, consumer acknowledgements và chính sách retry.

### Giải thích `TopicExchange` bean

```java
new TopicExchange("app.orders.events", true, false);
```

Ba tham số là tên, `durable` và `autoDelete`. Topic exchange định tuyến bằng pattern các từ phân cách bởi dấu chấm như `orders.created`, `orders.paid`, `orders.cancelled`. Với hệ thống phát nhiều loại event, một topic exchange thường giúp giảm số lượng exchange riêng lẻ.

### Giải thích `Binding` bean

```java
BindingBuilder.bind(queue).to(exchange).with("orders.created");
```

Binding trên gắn queue với topic exchange theo key `orders.created`. Khi publisher gửi một message có routing key tương ứng đến đúng exchange, broker có thể đưa message vào queue này.

Tham số `@Qualifier` trong hàm `orderCreatedBinding` giúp Spring lấy đúng queue/exchange được định nghĩa. Điều này đặc biệt cần khi một application có nhiều bean cùng kiểu `Queue` hoặc `TopicExchange`.

### Tên bean và tên tài nguyên không giống nhau

| Trong code Spring | Trên RabbitMQ |
| --- | --- |
| Bean method `orderCreatedQueue()` | Queue `app.orders.created.q` |
| Bean method `ordersExchange()` | Exchange `app.orders.events` |
| Bean method `orderCreatedBinding()` | Binding exchange → queue theo key `orders.created` |

Publisher và consumer phải dùng **tên broker**, không mặc định lấy tên method `@Bean`. Đưa tên tài nguyên vào constant giúp hạn chế lỗi chính tả.

## 4. Producer và consumer dùng topology vừa khai báo

Khi có cấu hình trên và đã kết nối tới RabbitMQ, Spring Boot cung cấp `RabbitTemplate` cho việc gửi message.

```java
package com.example.orders.messaging;

import com.example.orders.config.RabbitTopologyConfig;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(String orderId) {
        String payload = "{\"orderId\":\"" + orderId + "\"}";

        rabbitTemplate.convertAndSend(
                RabbitTopologyConfig.ORDERS_EXCHANGE,
                RabbitTopologyConfig.ORDER_CREATED_KEY,
                payload);
    }
}
```

Ví dụ dùng String để đơn giản hóa việc chuyển đổi payload; với hệ thống thật nên serialize DTO bằng thư viện JSON hoặc message converter, tránh ghép JSON bằng chuỗi thủ công. Việc gọi `convertAndSend` không phải bằng chứng broker đã lưu message. Khi cần bảo đảm gửi, kết hợp publisher confirms, returned messages và chiến lược retry.

Một consumer Spring AMQP nhận message từ queue:

```java
package com.example.orders.messaging;

import com.example.orders.config.RabbitTopologyConfig;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedConsumer {

    @RabbitListener(queues = RabbitTopologyConfig.ORDER_CREATED_QUEUE)
    public void handle(String payload) {
        System.out.println("Received: " + payload);
    }
}
```

`@EnableRabbit` kích hoạt việc phát hiện `@RabbitListener` trong cấu hình Spring; Spring Boot có thể đã tự bật cơ chế listener thông qua auto-configuration trong một số phiên bản/cách thiết lập.

Luồng chạy:

1. `RabbitTemplate` publish tới exchange `app.orders.events` kèm routing key `orders.created`.
2. Exchange đối chiếu key với binding `orders.created`.
3. Broker đưa message tới queue `app.orders.created.q`.
4. Listener container lấy message từ queue và gọi `handle`.
5. Consumer thực hiện xử lý nghiệp vụ và xác nhận delivery theo chế độ acknowledgement được cấu hình.

**Publisher confirms** và **consumer acknowledgements** là hai khâu riêng: confirm giúp producer biết broker đã chấp nhận trách nhiệm; consumer acknowledgement cho broker biết consumer đã xử lý một delivery.

## 5. Bốn loại exchange và cách bind bằng Spring bean

### DirectExchange: khớp chính xác routing key

```java
@Bean
public DirectExchange paymentsExchange() {
    return new DirectExchange("app.payments.direct", true, false);
}

@Bean
public Queue paymentCompletedQueue() {
    return QueueBuilder.durable("app.payments.completed.q").build();
}

@Bean
public Binding paymentCompletedBinding(
        @Qualifier("paymentCompletedQueue") Queue queue,
        @Qualifier("paymentsExchange") DirectExchange exchange) {

    return BindingBuilder.bind(queue).to(exchange).with("payments.completed");
}
```

Các đoạn ví dụ theo kiểu exchange dưới đây là **mảnh cấu hình bổ sung**, cần import tương ứng từ `org.springframework.amqp.core` và đặt trong lớp `@Configuration` khi sử dụng. Với direct exchange, routing key phải khớp chính xác binding key.

### TopicExchange: pattern `*` và `#`

Topic exchange thường dùng routing key gồm các từ phân cách bởi dấu chấm:

- `*` khớp **đúng một từ**.
- `#` khớp **không hoặc nhiều từ**.

| Binding key | `orders.created` | `orders.paid` | `orders.created.eu` | `orders` |
| --- | --- | --- | --- | --- |
| `orders.created` | Có | Không | Không | Không |
| `orders.*` | Có | Có | Không | Không |
| `orders.#` | Có | Có | Có | Có |
| `#.created` | Có | Không | Không | Không |

Ví dụ muốn queue nhận mọi sự kiện `orders.<action>` với đúng hai thành phần:

```java
@Bean
public Queue notificationsQueue() {
    return QueueBuilder.durable("app.notifications.orders.q").build();
}

@Bean
public Binding notificationsBinding(
        @Qualifier("notificationsQueue") Queue queue,
        @Qualifier("ordersExchange") TopicExchange exchange) {

    return BindingBuilder.bind(queue).to(exchange).with("orders.*");
}
```

Một message có thể được định tuyến vào nhiều queue khi có nhiều binding phù hợp. Đây là cách cho nhiều dịch vụ nhận cùng một event mà vẫn tiêu thụ độc lập.

### FanoutExchange: broadcast tới các queue đã bind

```java
@Bean
public FanoutExchange systemEventsExchange() {
    return new FanoutExchange("app.system.broadcast", true, false);
}

@Bean
public Queue auditQueue() {
    return QueueBuilder.durable("app.system.audit.q").build();
}

@Bean
public Binding auditBinding(
        @Qualifier("auditQueue") Queue queue,
        @Qualifier("systemEventsExchange") FanoutExchange exchange) {

    return BindingBuilder.bind(queue).to(exchange);
}
```

Fanout exchange **bỏ qua routing key khi quyết định queue nhận**. Do đó `BindingBuilder` không có bước `with(routingKey)` cho fanout binding.

### HeadersExchange: so khớp message headers

```java
@Bean
public HeadersExchange documentsExchange() {
    return new HeadersExchange("app.documents.headers", true, false);
}

@Bean
public Queue jsonDocumentsQueue() {
    return QueueBuilder.durable("app.documents.json.q").build();
}

@Bean
public Binding jsonDocumentsBinding(
        @Qualifier("jsonDocumentsQueue") Queue queue,
        @Qualifier("documentsExchange") HeadersExchange exchange) {

    return BindingBuilder.bind(queue)
            .to(exchange)
            .where("format").matches("json");
}
```

Với headers exchange, publisher cần đặt header `format=json` trong message properties để binding trên khớp. Routing key không thay thế được yêu cầu về header.

| Exchange | Class trong Spring AMQP | Cách chọn queue |
| --- | --- | --- |
| Direct | `DirectExchange` | Routing key = binding key |
| Topic | `TopicExchange` | Khớp pattern, hỗ trợ `*` và `#` |
| Fanout | `FanoutExchange` | Mọi queue có binding tới exchange |
| Headers | `HeadersExchange` | Điều kiện dựa trên headers |

## 6. Khai báo nhiều tài nguyên bằng `Declarables`

Khi muốn gom exchange, queue và binding thuộc cùng một nhóm nghiệp vụ vào một bean, dùng `Declarables`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopologyConfig {

    @Bean
    public Declarables billingTopology() {
        DirectExchange exchange =
                new DirectExchange("app.billing.events", true, false);

        Queue queue =
                QueueBuilder.durable("app.billing.settled.q").build();

        Binding binding = BindingBuilder.bind(queue)
                .to(exchange)
                .with("billing.settled");

        return new Declarables(exchange, queue, binding);
    }
}
```

`RabbitAdmin` có thể thu thập các tài nguyên bên trong bean `Declarables` để khai báo với broker. Đây là **cách tổ chức thay thế** cho việc đặt từng queue/exchange/binding vào một bean độc lập, không cần khai báo trùng cùng tài nguyên theo cả hai cách.

Cách này phù hợp với module có nhiều topology liên quan và muốn đóng gói chúng cùng nhau. Đổi lại, nếu các thành phần cần inject từng `Queue` hoặc `Exchange` riêng theo tên bean, cách tách bean hoặc thiết kế cấu hình khác có thể thuận tiện hơn.

## 7. Durable, exclusive và auto-delete

| Thuộc tính | Queue | Exchange |
| --- | --- | --- |
| `durable=true` | Queue được giữ qua broker restart theo cơ chế của broker | Exchange được giữ qua broker restart |
| `exclusive=true` | Chỉ connection khai báo queue có thể sử dụng theo phạm vi độc quyền; queue gắn với vòng đời connection | Không có khái niệm exclusive exchange tương đương |
| `autoDelete=true` | Queue bị xóa sau khi consumer cuối không còn, khi queue đã từng có consumer | Exchange được xóa khi không còn binding, theo điều kiện auto-delete |

Ví dụ queue lâu dài:

```java
Queue durableWorkQueue = QueueBuilder
        .durable("app.orders.work.q")
        .build();
```

Ví dụ queue tạm cho một phiên:

```java
Queue temporaryQueue = QueueBuilder
        .nonDurable("app.session.reply.q")
        .exclusive()
        .autoDelete()
        .build();
```

Trong hệ thống nhiều instance, **không sử dụng một queue tên cố định và exclusive để nhiều instance chia sẻ**. Queue tạm thường nên dùng tên được tạo riêng cho connection/session; Spring AMQP còn có `AnonymousQueue` cho nhu cầu tương tự. Queue nghiệp vụ dùng chung thường nên durable và không exclusive.

Lưu ý: **durable queue** và **persistent message** là các yêu cầu khác nhau; dùng queue durable thôi không đủ để bảo đảm không mất message trong mọi sự cố broker.

## 8. Mở rộng topology với DLX và quorum queue

### Dead-letter exchange và dead-letter queue

Dead-letter exchange (DLX) nhận message bị từ chối với `requeue=false`, hết TTL, vượt giới hạn độ dài hoặc trường hợp dead-letter khác theo queue type và cấu hình. Một sơ đồ đơn giản:

```mermaid
flowchart LR
    P[Publisher] --> E{orders.events}
    E --> Q[(orders.created.q)]
    Q -->|dead-letter| D{orders.dlx}
    D --> DLQ[(orders.dead.q)]
```

Khai báo DLX và DLQ:

```java
public static final String ORDERS_DLX = "app.orders.dlx";
public static final String ORDERS_DLQ = "app.orders.dead.q";
public static final String ORDERS_DEAD_KEY = "orders.dead";

@Bean
public DirectExchange ordersDlx() {
    return new DirectExchange(ORDERS_DLX, true, false);
}

@Bean
public Queue ordersDeadQueue() {
    return QueueBuilder.durable(ORDERS_DLQ).build();
}

@Bean
public Binding ordersDeadBinding(
        @Qualifier("ordersDeadQueue") Queue queue,
        @Qualifier("ordersDlx") DirectExchange exchange) {

    return BindingBuilder.bind(queue).to(exchange).with(ORDERS_DEAD_KEY);
}
```

Sau đó **thay thế** định nghĩa bean `orderCreatedQueue()` bằng:

```java
@Bean
public Queue orderCreatedQueue() {
    return QueueBuilder.durable(ORDER_CREATED_QUEUE)
            .deadLetterExchange(ORDERS_DLX)
            .deadLetterRoutingKey(ORDERS_DEAD_KEY)
            .build();
}
```

Không đặt hai phương thức `@Bean` cùng khai báo queue đó với những argument khác nhau. RabbitMQ có thể từ chối khai báo lại nếu queue đã tồn tại mà các argument quan trọng không tương thích. Với DLX thay đổi theo vận hành, RabbitMQ **policy** thường linh hoạt hơn việc hardcode queue arguments; vẫn cần cấu hình exchange, binding và quyền vhost thích hợp.

### Quorum queue

Nếu yêu cầu hàng đợi có cơ chế sao chép và chịu lỗi theo quorum, có thể khai báo ngay từ khi tạo queue:

```java
@Bean
public Queue orderCreatedQueue() {
    return QueueBuilder.durable(ORDER_CREATED_QUEUE)
            .quorum()
            .build();
}
```

`quorum()` là cú pháp của Spring AMQP để chọn `x-queue-type=quorum`. Đây là **phương án thay thế**, không thêm bên cạnh định nghĩa classic queue ban đầu. Quorum queue cần RabbitMQ và cụm đáp ứng điều kiện triển khai. Không thể chuyển đổi queue classic đang tồn tại thành quorum chỉ bằng cách sửa bean rồi khởi động lại ứng dụng; phải lập kế hoạch tạo queue mới và chuyển dữ liệu/traffic.

## 9. RabbitAdmin khai báo tài nguyên khi nào?

`RabbitAdmin` tìm các bean thuộc loại `Queue`, `Exchange`, `Binding` cùng các khai báo nằm trong `Declarables`, rồi gọi lệnh khai báo tương ứng thông qua connection. Trong cấu hình Spring AMQP điển hình, declaration có thể thực hiện khi connection lần đầu được mở; chỉ khởi tạo bean trong Spring ApplicationContext chưa chứng minh broker đã có topology.

```mermaid
sequenceDiagram
    participant S as Spring Context
    participant A as RabbitAdmin
    participant B as RabbitMQ
    S->>S: Tạo các @Bean topology
    Note over A,B: Kết nối tới broker được thiết lập
    A->>B: exchange.declare
    B-->>A: exchange.declare-ok
    A->>B: queue.declare
    B-->>A: queue.declare-ok
    A->>B: queue.bind
    B-->>A: queue.bind-ok
    Note over B: Topology khả dụng
```

Thông thường Spring Boot đã tự tạo `RabbitAdmin` phù hợp với `CachingConnectionFactory`. Khi cần tự kiểm soát việc khai báo và ứng dụng không dùng bean auto-configured, có thể định nghĩa:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.context.annotation.Bean;

@Bean
public RabbitAdmin rabbitAdmin(ConnectionFactory connectionFactory) {
    RabbitAdmin admin = new RabbitAdmin(connectionFactory);
    admin.setAutoStartup(true);
    return admin;
}
```

Chỉ tạo bean tùy chỉnh khi có chủ đích; không thêm một admin thứ hai không cần thiết. Với hệ thống nhiều broker/vhost/admin, cần chỉ định declarable nào được quản lý bởi admin nào, tránh khai báo nhầm nơi.

Khi connection được khôi phục, admin có thể khai báo lại topology. Việc khai báo cùng tên **với cùng thuộc tính** thường an toàn. Nếu đổi `durable`, `autoDelete`, `x-queue-type` hay các argument không tương thích, RabbitMQ có thể trả `PRECONDITION_FAILED` và đóng channel.

## 10. Thay đổi topology khi tài nguyên đã tồn tại

Ví dụ trên broker đã có queue `app.orders.created.q` với `durable=false`. Ứng dụng sửa cấu hình thành:

```java
QueueBuilder.durable("app.orders.created.q").build();
```

Bản khai báo mới không thể thay đổi thuộc tính durable của queue cũ tại chỗ. RabbitMQ từ chối vì cùng một tên queue nhưng các thuộc tính không tương đương. Điều tương tự xảy ra với những thay đổi khác như queue type hoặc một số queue arguments.

Quy trình thay đổi hợp lý:

1. **Khảo sát trạng thái hiện tại** trong đúng vhost: queue type, durable, auto-delete, binding, arguments và policies.
2. **Phân loại thay đổi**: thêm queue/binding mới hay thay thuộc tính không tương thích của tài nguyên cũ.
3. **Tạo phiên bản topology mới** khi cần, ví dụ `app.orders.created.v2.q`, gắn binding và chuyển producer/consumer có kiểm soát.
4. **Xử lý message còn trong queue cũ**, bảo đảm logic retry, thứ tự và chống xử lý trùng phù hợp nghiệp vụ.
5. **Gỡ cấu hình cũ** sau khi các service liên quan đã chuyển, không còn message cần xử lý và đã đánh giá tác động.

Khi nhiều service chia sẻ một exchange hoặc queue, cần quy ước dịch vụ/bộ phận nào sở hữu cấu hình. Nhiều ứng dụng cùng khai báo một exchange đúng thông số có thể hoạt động, nhưng một ứng dụng thay đổi thuộc tính sẽ ảnh hưởng tới các ứng dụng khác. Trong production, có thể chọn quản lý topology qua hạ tầng độc lập hoặc giới hạn quyền configure của từng ứng dụng.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/xử lý |
| --- | --- | --- |
| Spring đã tạo bean, Management UI chưa có queue | Chưa mở connection, không có `RabbitAdmin` hoạt động, hoặc sai vhost | Kiểm tra logs RabbitAdmin, connection, `spring.rabbitmq.dynamic`, vhost |
| `PRECONDITION_FAILED - inequivalent arg` | Tài nguyên cùng tên đã có thuộc tính khác | Đọc thuộc tính thật trên broker; khớp lại hoặc migration có kế hoạch |
| `NOT_FOUND - no exchange` khi publish | Sai tên exchange hoặc exchange chưa có | Kiểm tra cấu hình khai báo và tên exchange publisher |
| Message không tới queue | Binding thiếu/sai, routing key không khớp | Kiểm tra bindings và routing key |
| `ACCESS_REFUSED` khi declare | Tài khoản không có quyền cấu hình tài nguyên trong vhost | Cấp quyền configure đúng mẫu tên tài nguyên |
| Listener không nhận message | Sai queue name, chưa bật listener, consumer lỗi hoặc không có message route tới queue | Kiểm tra listener container, bindings, consumer và logs |
| Queue exclusive bị conflict | Hai connection/instance dùng chung queue exclusive | Dùng queue tạm riêng hoặc bỏ exclusive nếu cần dùng chung |
| Topology khác mong đợi sau restart | Policy trên broker hoặc nhiều ứng dụng cùng quản lý | Kiểm tra effective arguments, policies và chủ sở hữu cấu hình |

Hai nhầm lẫn phổ biến:

- **Tạo queue không đồng nghĩa đã bind queue vào custom exchange.** RabbitMQ có default exchange và cơ chế định tuyến riêng theo tên queue, nhưng khi dùng `app.orders.events`, bạn vẫn phải cấu hình binding tới exchange này.
- **Nhiều consumer trên cùng một queue không đồng nghĩa mỗi consumer đều nhận mọi message.** Họ thường cạnh tranh nhận delivery từ cùng queue; muốn hai dịch vụ đều thấy một event, nên dùng **hai queue độc lập** cùng bind vào exchange.

## 12. Thực hành kiểm tra và xác minh

Có thể dùng RabbitMQ chạy local với AMQP ở `localhost:5672` và Management UI ở `http://localhost:15672`.

1. Khởi động broker, chạy Spring Boot với `RabbitTopologyConfig` và bảo đảm application có thể kết nối.
2. Vào Management UI trong đúng vhost, xác minh exchange `app.orders.events` có type **topic**, queue `app.orders.created.q` tồn tại và binding key là `orders.created`.
3. Gọi `publishOrderCreated("ORD-1001")` từ API hoặc một entry point ứng dụng đã xây dựng; quan sát consumer nhận payload.
4. Gửi routing key `orders.paid` khi chưa có binding phù hợp; xác minh queue `app.orders.created.q` không nhận message đó.
5. Thêm `notificationsQueue` và binding `orders.*`. Gửi lại `orders.created` và xem hai queue độc lập cùng có thể nhận sự kiện.
6. Khởi động lại ứng dụng mà không sửa định nghĩa bean; kiểm tra khai báo lại không tạo lỗi hay tài nguyên trùng tên.
7. Trong môi trường lab, thử đổi `durable` của queue đang tồn tại; quan sát lỗi `PRECONDITION_FAILED`, sau đó khôi phục cấu hình ban đầu.

Kết quả đạt yêu cầu khi tên exchange, queue, binding trong ứng dụng khớp với tài nguyên thật trên broker, routing vận hành đúng và khai báo lại cùng thuộc tính không gây xung đột.

### Câu hỏi tự kiểm tra

1. Bean `Queue` và queue thật trong RabbitMQ khác nhau như thế nào?
2. Thành phần nào trong Spring AMQP chịu trách nhiệm khai báo topology với broker?
3. Vì sao `@RabbitListener(queues = "orderCreatedQueue")` có thể sai dù Spring có method bean tên `orderCreatedQueue`?
4. Binding `orders.*` có nhận `orders.created.eu` không? So sánh với `orders.#`.
5. Vì sao hai dịch vụ cần nhận cùng một event thường có hai queue khác nhau?
6. Khi đổi queue classic thành quorum hoặc đổi durable trong mã nguồn, điều gì có thể xảy ra nếu queue cũ vẫn còn?
7. Khi nào nên dùng `Declarables` thay vì từng `@Bean` độc lập?
8. Vì sao queue durable chưa đủ để khẳng định toàn bộ hệ thống không mất message?

## 13. Ghi nhớ

**`Queue` + `Exchange` + `Binding`** là bộ ba mô tả đường đi của message trong RabbitMQ, còn **`RabbitAdmin`** giúp hiện thực các khai báo Spring bean thành tài nguyên thật trên broker. Spring Boot và Spring AMQP cung cấp cách lưu cấu hình topology cùng mã nguồn, tiện theo dõi thay đổi và tái hiện giữa các môi trường.

Chọn exchange đúng kiểu định tuyến, giữ nhất quán tên tài nguyên, hiểu vòng đời durable/exclusive/auto-delete và lập kế hoạch khi thay đổi thuộc tính của queue đã tồn tại. Sau khi topology ổn định, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue và bảo mật kết nối là các phần tiếp theo để hệ thống vận hành tin cậy.

## Tài liệu tham khảo

- [Spring AMQP Reference — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP Reference — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring Boot Reference — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
