# Dùng Declarables để tổ chức topology theo chức năng

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Giải thích `Declarable`, `Declarables` và `RabbitAdmin` trong Spring AMQP, cũng như mối quan hệ giữa chúng với exchange, queue và binding trên RabbitMQ.
2. Tổ chức cấu hình topology thành các nhóm **theo chức năng nghiệp vụ** (ví dụ Orders và Notifications) bằng các bean `@Bean Declarables`.
3. Khai báo đồng bộ exchange, queue, binding và dead-letter topology; dùng tên tài nguyên chung với `RabbitTemplate` và `@RabbitListener`.
4. Hiểu thời điểm tự khai báo, hành vi sau reconnect và giới hạn của việc thay đổi topology bằng code.
5. Thiết kế cấu hình có điều kiện, kiểm soát nhiều `RabbitAdmin` và xác minh topology ngoài broker để tránh nhầm lẫn giữa các chức năng.

Đây là bài thuộc chương **Spring Boot và topology** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module hướng tới xây dựng messaging bất đồng bộ với RabbitMQ, hiểu exchange–queue–binding–routing và dùng Java/Spring AMQP để triển khai publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue cùng các yêu cầu vận hành. Khi dự án có hàng chục queue và binding, khai báo từng bean rải rác dễ khiến lập trình viên khó xác định **chức năng nào sở hữu tài nguyên nào**. `Declarables` giúp đóng gói các khai báo liên quan trong một nhóm có ý nghĩa rõ ràng.

## 1. Ba lớp khái niệm: tài nguyên, nhóm và người khai báo

Trong RabbitMQ, topology là tập hợp những tài nguyên và quan hệ định tuyến:

- **Exchange** nhận message từ producer và tìm destination phù hợp.
- **Queue** lưu message cho consumer; lựa chọn classic/quorum/stream phụ thuộc yêu cầu.
- **Binding** gắn exchange với queue hoặc exchange khác, kèm routing key hoặc pattern.

Trong Spring AMQP, các lớp tương ứng là `Exchange` (như `DirectExchange`, `TopicExchange`, `FanoutExchange`), `Queue` và `Binding`. Chúng triển khai interface `org.springframework.amqp.core.Declarable`, chứa thông tin dùng để khai báo trên broker.

`org.springframework.amqp.core.Declarables` là **đối tượng chứa nhiều `Declarable`**. Nó cho phép đặt cả exchange, queue và binding của một chức năng vào **một Spring bean**:

~~~java
@Bean
Declarables exampleTopology() {
    DirectExchange exchange = new DirectExchange("sample.x", true, false);
    Queue queue = QueueBuilder.durable("sample.q").build();
    Binding binding = BindingBuilder.bind(queue)
        .to(exchange)
        .with("sample.created");
    return new Declarables(exchange, queue, binding);
}
~~~

`RabbitAdmin` (triển khai `AmqpAdmin`) sẽ tìm các `Declarable` độc lập **và** các `Declarables` bean trong `ApplicationContext` để khai báo tài nguyên khi kết nối đến broker. Trong Spring Boot dùng `spring-boot-starter-amqp`, thông thường framework đã tự tạo `AmqpAdmin`; cấu hình `spring.rabbitmq.dynamic=true` cho phép tính năng này (mặc định là `true`).

~~~mermaid
flowchart TD
    A["Spring Boot ApplicationContext"] --> B["@Bean ordersTopology(): Declarables"]
    A --> C["@Bean notificationsTopology(): Declarables"]
    B --> D["Order exchange, order queue, DLX, DLQ và bindings"]
    C --> E["Notification exchange, email/SMS queues và bindings"]
    D --> F["RabbitAdmin"]
    E --> F
    F -->|AMQP 0-9-1 declare| G[("RabbitMQ broker")]
    G --> H["Exchange"]
    G --> I["Queue"]
    G --> J["Binding"]
~~~

Điểm phân biệt:

| Thành phần | Vai trò | Có là tài nguyên tồn tại trên broker không? |
| --- | --- | --- |
| `Queue` / `Exchange` / `Binding` | Mô tả một tài nguyên hoặc quan hệ định tuyến | **Có**, nếu được admin khai báo thành công. |
| `Declarable` | Interface của đối tượng có thể được khai báo | **Không**; đó là API của Spring. |
| `Declarables` | Gom nhiều đối tượng khai báo, thuận tiện theo chức năng | **Không**; broker không có đối tượng tên “Declarables”. |
| `RabbitAdmin` | Gửi lệnh declare/delete/query qua connection | **Không**; là thành phần trong ứng dụng Spring. |
| `@RabbitListener` | Đăng ký consumer cho queue | **Không tự đồng nghĩa** đã định nghĩa toàn bộ exchange/binding theo ý muốn. |

**Quan trọng:** `Declarables` **không** phải transaction. Nếu một binding khai báo lỗi, RabbitMQ không tự rollback các exchange hoặc queue đã tạo trước đó. Tính idempotent của khai báo phụ thuộc **cùng tên, cùng loại và cùng thuộc tính/arguments**, không phải việc mọi đối tượng nằm chung một `Declarables`.

## 2. Thiết kế cấu trúc theo chức năng

Giả sử ứng dụng thương mại điện tử gồm hai chức năng:

1. **Orders** xử lý sự kiện `order.created` trên `shop.orders.events.x`, lưu vào queue `shop.orders.projection.q` và chuyển những message bị dead-letter sang `shop.orders.failed.q`.
2. **Notifications** nhận yêu cầu email và SMS qua `shop.notifications.commands.x`, với hai queue `shop.notifications.email.q` và `shop.notifications.sms.q`.

Mỗi chức năng sẽ có **một lớp cấu hình** và **một bean `Declarables`**:

~~~text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrdersTopologyConfig.java
│   ├── OrderEventPublisher.java
│   └── OrderProjectionListener.java
└── notifications/
    ├── NotificationsTopologyConfig.java
    └── EmailNotificationListener.java
~~~

Sơ đồ định tuyến:

~~~mermaid
flowchart LR
    P1["Order publisher"] --> OX{"shop.orders.events.x<br/>topic"}
    OX -->|"order.created"| OQ[("shop.orders.projection.q<br/>quorum")]
    OQ -->|dead-letter| DLX{"shop.orders.dlx<br/>direct"}
    DLX -->|"order.failed"| DLQ[("shop.orders.failed.q")]
    P2["Notification sender"] --> NX{"shop.notifications.commands.x<br/>direct"}
    NX -->|"notification.email"| EQ[("shop.notifications.email.q")]
    NX -->|"notification.sms"| SQ[("shop.notifications.sms.q")]
~~~

**Nguyên tắc sở hữu:** một chức năng chịu trách nhiệm nhất quán cho tên exchange/queue, binding, durability, queue type và dead-letter routing của nó. Khi tài nguyên do nhiều ứng dụng chia sẻ, xác định rõ **chủ sở hữu hợp đồng topology** thay vì mỗi dịch vụ tự đặt một tập thuộc tính khác nhau cho cùng tên queue.

## 3. Chuẩn bị Spring Boot

Sử dụng JDK 17+ và dự án Spring Boot hỗ trợ AMQP 0-9-1 với starter:

~~~xml
<!-- Trong pom.xml, version do Spring Boot BOM quản lý -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Ví dụ `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    dynamic: true   # Boot tạo AmqpAdmin để khai báo topology; mặc định true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
~~~

Tài khoản `guest/guest` chỉ dùng cho lab local; trong môi trường triển khai, cấp credentials qua secret manager/environment và quyền `configure`, `write`, `read` phù hợp trên vhost. Các đoạn Java tiếp theo dùng Spring AMQP 3.x như một API điển hình; khi nâng phiên bản lớn, đối chiếu API Spring đang sử dụng.

Ứng dụng cần có cấu hình Spring Boot cơ bản:

~~~java
@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

Nếu hai lớp topology nằm trong cây package được component scan bởi `ShopApplication`, Spring tự tạo các bean `Declarables`. Không cần tạo `RabbitAdmin` mới chỉ để khai báo hai nhóm này khi dùng một broker và auto-configuration mặc định.

## 4. Nhóm topology Orders: exchange, quorum queue, DLX và binding

Tạo `orders/OrdersTopologyConfig.java`:

~~~java
package com.example.shop.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersTopologyConfig {

    public static final String EVENTS_EXCHANGE = "shop.orders.events.x";
    public static final String CREATED_KEY = "order.created";
    public static final String PROJECTION_QUEUE = "shop.orders.projection.q";

    public static final String DLX = "shop.orders.dlx";
    public static final String FAILED_KEY = "order.failed";
    public static final String FAILED_QUEUE = "shop.orders.failed.q";

    @Bean
    public Declarables ordersTopology() {
        TopicExchange events = new TopicExchange(
            EVENTS_EXCHANGE, true, false
        );
        DirectExchange deadLetterExchange = new DirectExchange(
            DLX, true, false
        );

        // Quorum queue để giữ message bền vững; message bị dead-letter
        // sẽ được route tới DLX qua routing key order.failed.
        Queue projection = QueueBuilder
            .durable(PROJECTION_QUEUE)
            .quorum()
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey(FAILED_KEY)
            .build();

        Queue failed = QueueBuilder
            .durable(FAILED_QUEUE)
            .quorum()
            .build();

        Binding createdBinding = BindingBuilder
            .bind(projection)
            .to(events)
            .with(CREATED_KEY);

        Binding failedBinding = BindingBuilder
            .bind(failed)
            .to(deadLetterExchange)
            .with(FAILED_KEY);

        return new Declarables(
            events,
            deadLetterExchange,
            projection,
            failed,
            createdBinding,
            failedBinding
        );
    }
}
~~~

Một số điều cần hiểu chính xác:

- `TopicExchange` so khớp routing key theo pattern; `order.created` ở đây là một key cụ thể. Khi cần nhận cả `order.created`, `order.cancelled`, có thể bind `order.*` theo hợp đồng nghiệp vụ, nhưng đừng dùng wildcard quá rộng khiến một queue nhận sự kiện ngoài phạm vi.
- `QueueBuilder.durable(...).quorum()` khai báo queue dạng **quorum**, không mặc định classic. RabbitMQ phải hỗ trợ loại queue này và cấu hình node phù hợp; không thể chuyển một classic queue đang tồn tại thành quorum chỉ bằng sửa code.
- `deadLetterExchange(DLX)` và `deadLetterRoutingKey(FAILED_KEY)` gắn arguments vào **queue nguồn**. Bản thân chúng không làm message tự thất bại; message chỉ tới DLX khi xảy ra một điều kiện dead-letter (ví dụ reject/nack không requeue, TTL, queue limit hoặc delivery limit đối với quorum queue).
- Queue `shop.orders.failed.q` là nơi đỗ lỗi cho quy trình quan sát/khắc phục. Nó **không tự động retry** sau vài giây, và khi chạy production cần định nghĩa quy trình kiểm tra, reprocess hoặc parking rõ ràng.
- Đây là **một bean Spring**, chứa **sáu** đối tượng `Declarable`. RabbitAdmin sẽ khai báo exchanges/queues/bindings qua giao thức AMQP khi có connection. Việc khai báo nhiều đối tượng không làm tăng số message hoặc tạo nhiều consumer.

Với broker đã tồn tại và có queue `shop.orders.projection.q` nhưng khác loại hoặc arguments, RabbitMQ có thể trả `PRECONDITION_FAILED`. Đừng bật `ignoreDeclarationExceptions` để che sự không tương thích; cần một kế hoạch migration topology hoặc một queue mới có tên/contract phù hợp.

## 5. Nhóm Notifications: nhiều queue trong cùng chức năng

Tạo `notifications/NotificationsTopologyConfig.java`:

~~~java
package com.example.shop.notifications;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class NotificationsTopologyConfig {

    public static final String EXCHANGE = "shop.notifications.commands.x";
    public static final String EMAIL_KEY = "notification.email";
    public static final String SMS_KEY = "notification.sms";
    public static final String EMAIL_QUEUE = "shop.notifications.email.q";
    public static final String SMS_QUEUE = "shop.notifications.sms.q";

    @Bean
    public Declarables notificationsTopology() {
        DirectExchange exchange = new DirectExchange(
            EXCHANGE, true, false
        );
        Queue email = QueueBuilder.durable(EMAIL_QUEUE).quorum().build();
        Queue sms = QueueBuilder.durable(SMS_QUEUE).quorum().build();

        Binding emailBinding = BindingBuilder
            .bind(email)
            .to(exchange)
            .with(EMAIL_KEY);
        Binding smsBinding = BindingBuilder
            .bind(sms)
            .to(exchange)
            .with(SMS_KEY);

        return new Declarables(
            exchange,
            email,
            sms,
            emailBinding,
            smsBinding
        );
    }
}
~~~

Cách phân nhóm trong ví dụ:

| Bean `Declarables` | Exchange | Queue | Binding | Chức năng |
| --- | --- | --- | --- | --- |
| `ordersTopology` | `shop.orders.events.x` và `shop.orders.dlx` | `shop.orders.projection.q`, `shop.orders.failed.q` | `order.created`, `order.failed` | Xử lý và theo dõi lỗi đơn hàng |
| `notificationsTopology` | `shop.notifications.commands.x` | `shop.notifications.email.q`, `shop.notifications.sms.q` | `notification.email`, `notification.sms` | Tách yêu cầu gửi email/SMS |

Nếu sau này tính năng Notifications thêm push notification, chỉ cần sửa **nhóm Notifications** (thêm queue + binding và listener liên quan). Cấu hình Orders giữ nguyên. Khi mỗi chức năng thành một microservice độc lập, có thể chuyển nguyên lớp topology sang service sở hữu chức năng đó, sau khi thống nhất nơi quản trị tài nguyên được chia sẻ.

## 6. Liên kết topology với code gửi và nhận message

### Publisher sử dụng hằng số tên exchange/routing key

Tạo `orders/OrderEventPublisher.java`:

~~~java
package com.example.shop.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void created(String orderId) {
        rabbitTemplate.convertAndSend(
            OrdersTopologyConfig.EVENTS_EXCHANGE,
            OrdersTopologyConfig.CREATED_KEY,
            orderId
        );
    }
}
~~~

### Consumer tham chiếu đúng tên queue

Tạo `orders/OrderProjectionListener.java`:

~~~java
package com.example.shop.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {

    @RabbitListener(queues = OrdersTopologyConfig.PROJECTION_QUEUE)
    public void onOrderCreated(String orderId) {
        // Demo: handler thành công thì Spring container ACK message
        // theo acknowledge-mode=auto.
        System.out.println("Order projection received: " + orderId);
    }
}
~~~

Tương tự, consumer email chỉ cần dùng `NotificationsTopologyConfig.EMAIL_QUEUE`. Publisher gửi lệnh email tới `NotificationsTopologyConfig.EXCHANGE` với routing key `NotificationsTopologyConfig.EMAIL_KEY`.

**Hai ranh giới quan trọng:**

1. `Declarables` định nghĩa **topology**; `RabbitTemplate`/`@RabbitListener` định nghĩa **luồng gửi/nhận**. Khai báo một queue không tự tạo consumer; tạo listener không đồng nghĩa có đầy đủ topology nếu tên queue chưa được định nghĩa ở nơi phù hợp.
2. `rabbitTemplate.convertAndSend(...)` gửi message, **không tự chứng minh broker đã xác nhận ghi bền vững hoặc consumer xử lý thành công**. Khi cần độ tin cậy cao, cấu hình publisher confirms và returns, theo dõi `CorrelationData`, thiết kế idempotency/outbox và consumer error handling riêng. Topology đúng chỉ là điều kiện đầu tiên.

Trong ví dụ, body là chuỗi `orderId` để tránh phụ thuộc serialization. Với sự kiện JSON thật, định nghĩa schema/version và cấu hình message converter thích hợp, không coi Java serialization mặc định là hợp đồng giữa các service.

## 7. Khi nào RabbitAdmin khai báo các Declarables?

Quy trình:

~~~mermaid
sequenceDiagram
    participant Spring as Spring Boot
    participant A as RabbitAdmin
    participant B as RabbitMQ broker
    Spring->>Spring: Tạo bean ordersTopology và notificationsTopology
    Spring->>A: ApplicationContext chứa các Declarables
    Note over A,B: Khi ConnectionFactory mở connection
    A->>B: exchange.declare
    A->>B: queue.declare
    A->>B: queue.bind
    B-->>A: Declare-ok hoặc lỗi
    Spring->>B: RabbitTemplate publish / @RabbitListener consume
~~~

Đặc điểm cần nhớ:

- Auto declaration của `RabbitAdmin` thường **lazy**: diễn ra khi connection được mở, không phải ngay tại thời điểm method `@Bean` trả về. Trong app có `@RabbitListener`, listener container thường mở connection khi khởi động và kích hoạt quá trình này.
- Khi application có connection mới sau sự cố, admin có thể **khai báo lại** topology được biết trong context. Với durable queue/exchange có thuộc tính nhất quán, thao tác declare lặp là hợp lệ; đây không phải cơ chế tự migrate dữ liệu queue.
- `RabbitAdmin` nhận diện cả các bean riêng lẻ kiểu `Queue`/`Exchange`/`Binding` lẫn các đối tượng bên trong bean `Declarables`. Đừng tạo **cùng một tài nguyên bằng hai khai báo khác nhau** trong cùng ứng dụng.
- Không thay thế `Declarables` bằng `@Bean List<Queue>` hoặc `@Bean Collection<Declarable>` chỉ để Spring tự đoán: cách khai báo collection cũ bị ngừng mặc định do có thể quét nhầm collection bean không liên quan. Dùng `Declarables` như API chủ đích.
- Các thành phần trong `Declarables` là những object bên trong container. Nếu một method khác cần lấy queue cho `SimpleMessageListenerContainer`, có thể dùng `getDeclarablesByType(Queue.class)` trên bean đúng chức năng, hoặc tham chiếu tên queue theo hằng số đã xác định.

### Chỉnh sửa topology có an toàn khi restart không?

| Thay đổi trong code | Khi deploy/reconnect | Cần lưu ý |
| --- | --- | --- |
| Thêm queue mới và binding mới với tên duy nhất | RabbitAdmin có thể khai báo thêm | Kiểm tra quyền và consumer đã sẵn sàng. |
| Khai báo lại cùng tên, cùng arguments | Thường hợp lệ/idempotent | Không làm message đang có biến mất. |
| Đổi `durable`, `exclusive`, `autoDelete`, queue type hoặc `x-arguments` của queue hiện tại | Thường gây lỗi không tương thích `PRECONDITION_FAILED` | Thiết kế migration/queue mới và chuyển consumer phù hợp. |
| Xóa một queue khỏi Java config | RabbitAdmin không còn tự khai báo queue đó từ bean | **Không tự xóa** queue đang tồn tại trên broker. |
| Đổi routing key của binding | Khai báo binding mới | Binding cũ trên broker có thể vẫn tồn tại; cần quản lý việc gỡ bỏ. |
| Tắt cả tính năng qua feature flag | Bean topology/consumer có thể không được tạo | Tài nguyên durable đã tồn tại trên broker không tự bị xóa. |

Với production, nên quản lý thay đổi topology như **một hợp đồng có phiên bản và quy trình migration**, đặc biệt đối với quorum queue, DLX, TTL, policy và routing key được nhiều dịch vụ sử dụng.

## 8. Dùng Declarables theo môi trường và feature flag

Ví dụ tính năng Notifications chỉ được bật ở một số triển khai. Thêm điều kiện cho **cả nhóm topology**:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(
    prefix = "features.notifications",
    name = "enabled",
    havingValue = "true",
    matchIfMissing = true
)
public class NotificationsTopologyConfig {
    // Cùng bean notificationsTopology() ở ví dụ phần 5.
}
~~~

~~~yaml
features:
  notifications:
    enabled: false
~~~

Đây là minh họa việc **bổ sung annotation** vào class ở phần 5, không phải tạo thêm class trùng tên. Khi flag là `false`, bean `notificationsTopology` không xuất hiện trong context, nên admin không nhận các khai báo của nhóm này.

**Cần đồng bộ consumer:** nếu tắt topology bằng flag mà `EmailNotificationListener` vẫn được component scan và khởi động với queue chưa tồn tại, listener có thể chờ queue hoặc thất bại tùy cấu hình. Đặt điều kiện phù hợp cho cả listener/producer liên quan, hoặc thiết kế một owner duy nhất cho việc tạo topology. `@Profile` có thể áp dụng tương tự nếu nhóm chỉ dùng trong `dev`/`test`.

**Feature flag không dọn tài nguyên:** khi tắt `notificationsTopology` trên lần deploy sau, queue durable đã tồn tại trong RabbitMQ vẫn còn. Muốn xóa cần thao tác quản lý riêng, cân nhắc message chưa xử lý và các service phụ thuộc.

### Externalize tên tài nguyên có chọn lọc

Trong hệ thống nhiều môi trường, có thể thêm tiền tố theo vhost hoặc tên ứng dụng, ví dụ `dev.shop.orders.projection.q`. Nhưng nếu producer gửi theo tên khác consumer đang listen, việc khai báo có thể vẫn thành công trong khi routing thất bại. Hãy tập trung tên vào một class/hợp đồng config, cùng version giữa ứng dụng sở hữu exchange và ứng dụng nhận sự kiện.

## 9. Nhiều broker hoặc nhiều RabbitAdmin

Khi app kết nối **một RabbitMQ cluster** bằng một `ConnectionFactory`, cách đơn giản ở các phần trước thường đủ. Nếu có **nhiều broker/cluster** hoặc nhiều `RabbitAdmin`, cần chỉ định ai được phép khai báo từng tài nguyên.

Theo mặc định, một `RabbitAdmin` có thể khai báo tất cả các `Declarable` trong context khi auto-startup bật. `Declarables` **chỉ nhóm**, không tự ràng buộc tài nguyên của nhóm vào admin cụ thể.

Ví dụ có một bean `RabbitAdmin` tên `auditAdmin` đã được tạo từ đúng `ConnectionFactory` của audit broker. Trong một `@Configuration` riêng:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarable;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean
Declarables auditTopology(@Qualifier("auditAdmin") RabbitAdmin admin) {
    DirectExchange exchange = new DirectExchange(
        "shop.audit.x", true, false);
    Queue queue = QueueBuilder.durable("shop.audit.events.q").build();
    Binding binding = BindingBuilder.bind(queue)
        .to(exchange)
        .with("audit.event");

    for (Declarable resource :
            new Declarable[] {exchange, queue, binding}) {
        resource.setAdminsThatShouldDeclare(admin);
    }

    return new Declarables(exchange, queue, binding);
}
~~~

Đoạn trên là **method minh họa đặt trong một `@Configuration`**, giả định `auditAdmin` đã tồn tại; nó không phải một file Java chạy độc lập. Có thể cấu hình thêm `admin.setExplicitDeclarationsOnly(true)` cho `auditAdmin` để chỉ khai báo các tài nguyên được gán rõ cho admin đó.

Lưu ý cả **những admin còn lại**: nếu chúng vẫn giữ hành vi khai báo tất cả tài nguyên không giới hạn và có cấu hình lệch, topology có thể xuất hiện ở broker không mong muốn. Khi thiết kế nhiều broker, gán mọi `Declarable` liên quan (exchange, queue **và binding**) đúng owner, điều chỉnh `explicitDeclarationsOnly` trên từng admin cần thiết, đồng thời cấu hình `RabbitTemplate` và listener container dùng đúng connection factory.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng khắc phục |
| --- | --- | --- |
| Bean `Declarables` có trong Spring nhưng broker chưa thấy queue | Chưa có connection đến RabbitMQ, `AmqpAdmin` không tồn tại hoặc bị tắt | Kiểm tra `spring.rabbitmq.dynamic`, connection factory, log kết nối và RabbitAdmin. |
| `PRECONDITION_FAILED - inequivalent arg` | Queue/exchange cùng tên đang tồn tại với loại/thuộc tính khác | So sánh `durable`, queue type và arguments; thiết kế migration thay vì bỏ qua lỗi. |
| Listener báo queue không tồn tại | Config topology không được component scan, bean bị điều kiện hóa, hoặc declaration lỗi | Kiểm tra bean và binding trên Management UI/CLI, quyền `configure` và log startup. |
| Publish không vào queue | Routing key không khớp binding, sai exchange/vhost hoặc publisher gửi trước khi topology sẵn sàng | Đối chiếu exchange type, binding key, queue và publisher routing key. |
| Message reject nhưng không vào DLQ | Chưa có DLX/binding, queue chưa cấu hình dead-letter hoặc message bị requeue | Kiểm tra `x-dead-letter-exchange`, `x-dead-letter-routing-key` và chính sách nack/requeue. |
| Queue được tạo trùng logic | Một chức năng khai báo ở cả `Declarables` và `@RabbitListener(bindings=...)`, hoặc nhiều service sở hữu khác nhau | Chỉ định một nguồn cấu hình có trách nhiệm, thống nhất tên và arguments. |
| Đổi code rồi queue cũ vẫn tồn tại | RabbitAdmin không phải công cụ dọn rác/migration | Lập kế hoạch xóa/migrate có kiểm tra message và consumer trước khi thao tác. |
| Topology bị khai báo lên broker sai | Nhiều `RabbitAdmin` đều quét các `Declarable` | Gắn `setAdminsThatShouldDeclare` và dùng `explicitDeclarationsOnly` khi phù hợp. |
| Consumer xử lý đi xử lý lại message lỗi | `Declarables` không quy định retry/ack; listener mặc định có thể requeue lỗi | Cấu hình retry policy, DLX/parking và xử lý idempotent riêng. |

### Kiểm tra trực tiếp trên RabbitMQ

Trong môi trường lab, sau khi ứng dụng tạo connection, có thể chạy:

~~~bash
# Các exchange theo chức năng, loại và durability
rabbitmqctl list_exchanges -p / name type durable

# Các queue theo tên, durability và arguments
rabbitmqctl list_queues -p / name durable arguments

# Quan hệ routing thực tế giữa exchange và queue
rabbitmqctl list_bindings -p / source_name destination_name routing_key
~~~

Kết quả cần có:

- `shop.orders.events.x` (topic), `shop.orders.dlx` (direct) và `shop.notifications.commands.x` (direct).
- `shop.orders.projection.q`, `shop.orders.failed.q`, `shop.notifications.email.q`, `shop.notifications.sms.q`.
- Binding `order.created` vào projection, `order.failed` vào DLQ, `notification.email` vào email queue và `notification.sms` vào SMS queue.
- Queue projection có `x-queue-type=quorum` và dead-letter arguments; các queue khác có `x-queue-type=quorum` theo ví dụ.

Đừng chỉ dựa trên log “Spring started”: khi auto declaration thất bại hoặc người dùng kết nối nhầm vhost, ứng dụng có thể khởi động một phần nhưng vẫn thiếu topology cần cho luồng nhắn tin.

## 11. Bài thực hành

1. Tạo ứng dụng có dependency `spring-boot-starter-amqp`, thêm hai lớp `OrdersTopologyConfig` và `NotificationsTopologyConfig` rồi khởi chạy RabbitMQ lab.
2. Chạy ứng dụng; dùng CLI/Management UI xác nhận **ba exchange**, **bốn queue** và **bốn binding** được khai báo chính xác.
3. Gọi `OrderEventPublisher.created("order-1001")` từ một entry point lab (chẳng hạn `CommandLineRunner`). Xác nhận `OrderProjectionListener` đọc được `order-1001`; nếu đã cấu hình confirm thì đối chiếu thêm publisher confirm.
4. Gửi một command vào `shop.notifications.commands.x` với routing key `notification.email`. Xác nhận chỉ email queue nhận; thử `notification.sms` để kiểm tra queue còn lại.
5. Bật cờ `features.notifications.enabled=false` **và đồng thời tắt listener của chức năng đó**. Triển khai sang vhost lab trống để quan sát chỉ nhóm Orders được khai báo. Đừng kỳ vọng queue đã có trong vhost cũ tự bị xóa.
6. Thử đổi `PROJECTION_QUEUE` sang tên mới ở **một vhost thử nghiệm khác**, rồi triển khai để quan sát quy trình tạo queue và cập nhật listener. Không sửa `x-queue-type` của queue production đang chứa dữ liệu chỉ để kiểm tra.
7. Viết bảng sở hữu topology: chức năng, tên exchange/queue, routing key, queue type, DLX, consumer, điều kiện bật/tắt. Giải thích ai chịu trách nhiệm migration khi một dịch vụ khác muốn dùng chung exchange.

**Tiêu chí hoàn thành:** nêu được lý do dùng `Declarables` thay vì rải rác bean, chỉ ra danh sách tài nguyên chính xác của từng chức năng, giải thích quá trình `RabbitAdmin` khai báo và giới hạn của việc tự cập nhật topology, đồng thời kiểm tra được routing thật trên RabbitMQ.

## 12. Tài liệu tham khảo

- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables`, builder API, điều kiện khai báo và xử lý lỗi.
- [Spring AMQP 3.2 – Declaring Collections of Exchanges, Queues, and Bindings](https://docs.spring.io/spring-amqp/reference/3.2/amqp/broker-configuration.html#declaring-collections-of-exchanges-queues-and-bindings): bean `Declarables` chứa nhiều exchange/queue/binding.
- [Spring Boot – Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.dynamic` và cấu hình connection/listener.
- [Spring AMQP – Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `autoDeclare`, RabbitAdmin và xử lý queue thiếu.
- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges) và [Queues](https://www.rabbitmq.com/docs/queues): routing, khai báo và các ràng buộc của broker.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): nguyên nhân dead-letter, routing và lưu ý trong vận hành.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): yêu cầu durability, replication và điều kiện vận hành.

> **Ghi nhớ:** `Declarables` là cách **tổ chức các khai báo topology theo chức năng trong Spring**, còn `RabbitAdmin` mới là thành phần gửi lệnh khai báo tới RabbitMQ. Nhóm đúng giúp dễ quản lý quyền sở hữu, rà soát routing, thêm chức năng và vận hành; tính bền vững, retry, publisher confirm và migration vẫn cần được thiết kế rõ ràng ở các lớp tương ứng.
