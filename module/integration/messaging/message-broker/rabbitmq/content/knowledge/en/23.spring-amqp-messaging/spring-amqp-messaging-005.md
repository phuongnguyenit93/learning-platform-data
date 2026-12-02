# `@RabbitListener`, `@RabbitHandler` và ánh xạ dữ liệu đầu vào

## 1. Tình huống và mục tiêu

Khi xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, publisher gửi dữ liệu dưới dạng một thông điệp AMQP gồm phần thân (`body`), các thuộc tính (`properties`) và các header. Consumer Java cần chuyển những byte nhận được thành dữ liệu mà phương thức nghiệp vụ hiểu được. Với **Spring AMQP**, ta thường để `@RabbitListener` nhận thông điệp, `MessageConverter` chuyển đổi payload và, trong trường hợp một listener xử lý nhiều kiểu dữ liệu, dùng `@RabbitHandler` chọn phương thức tương ứng.

Ví dụ, `Order Service` phát hai sự kiện `OrderCreated` và `OrderCancelled`; một consumer theo dõi vòng đời đơn hàng cần xử lý chúng bằng hai phương thức khác nhau. Nếu chỉ hiểu `@RabbitListener` là “đọc một queue”, người viết rất dễ nhầm cách chọn handler với cách broker định tuyến hoặc cấu hình JSON converter không đồng nhất giữa các service.

Bài thuộc chương **Gửi nhận với Spring AMQP** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Kiến thức này nối trực tiếp với exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue và vận hành an toàn được đề cập trong mục tiêu của module.

Sau bài học, bạn có thể:

1. Sử dụng `@RabbitListener` ở **phương thức** và ở **lớp**, phân biệt vai trò của `@RabbitHandler`.
2. Ánh xạ `body`, routing key và header AMQP vào tham số Java qua `@Payload`, `@Header` và các loại `Message`.
3. Cấu hình JSON converter để nhận DTO/record thay vì byte array hoặc chuỗi JSON thô.
4. Hiểu cơ chế chọn handler theo **kiểu payload đã chuyển đổi**, không nhầm với routing key của RabbitMQ.
5. Xử lý đúng trường hợp thiếu type header, dữ liệu sai schema, lỗi converter, retry và acknowledgement.

## 2. Đường đi của một thông điệp tới phương thức listener

```mermaid
flowchart LR
    P[Publisher<br/>RabbitTemplate] -->|exchange + routing key| X{{RabbitMQ exchange}}
    X -->|binding| Q[(Queue)]
    Q --> LC[Spring listener container]
    LC --> M[AMQP Message<br/>body + properties + headers]
    M --> CV[MessageConverter]
    CV --> PL[Java payload]
    PL --> HM{Chọn handler}
    HM --> A[@RabbitListener method]
    HM --> B[@RabbitHandler method]
```

Ở phía publisher, `RabbitTemplate.convertAndSend(...)` thường thực hiện hai công việc: chuyển một Java object thành AMQP message qua converter, sau đó gửi tới exchange cùng routing key. **Broker dùng exchange và binding để đưa message vào queue**; broker không biết `@RabbitListener` hay `@RabbitHandler` của ứng dụng.

Ở phía consumer, một **listener container** (ví dụ `SimpleRabbitListenerContainerFactory` tạo `SimpleMessageListenerContainer`) nhận delivery, quyết định cách acknowledgement và chuyển message cho listener adapter. Converter và bộ giải quyết tham số (`argument resolver`) biến message thành giá trị Java. Khi `@RabbitListener` được đặt trên lớp, Spring tiếp tục tìm `@RabbitHandler` khớp với **kiểu payload**.

| Thành phần | Trách nhiệm | Không chịu trách nhiệm |
| --- | --- | --- |
| RabbitMQ exchange/binding | Chọn queue nhận message dựa trên exchange, routing key, binding. | Chọn method Java. |
| `@RabbitListener` | Khai báo endpoint tiêu thụ và nối endpoint với listener container. | Tự tạo đầy đủ exchange/binding khi chỉ chỉ định `queues`. |
| `MessageConverter` | Biến payload giữa byte/text/JSON và đối tượng Java theo cấu hình. | Tự đảm bảo nội dung JSON hợp lệ với nghiệp vụ. |
| `@RabbitHandler` | Chọn một method trong class-level listener dựa trên kiểu payload đã được chuyển đổi. | Thay thế cơ chế routing của RabbitMQ. |
| Listener container | Quản lý consumer, luồng callback, prefetch và ack/reject theo cấu hình. | Tự đảm bảo xử lý đúng một lần ở hệ thống nghiệp vụ. |

## 3. `@RabbitListener` ở method và class khác nhau thế nào?

### 3.1. Đặt ở method: một endpoint có một handler rõ ràng

```java
@Component
public class OrderCreatedListener {

    @RabbitListener(queues = "orders.created.q")
    public void onCreated(OrderCreated event) {
        System.out.println("Created order: " + event.orderId());
    }
}
```

Đây là cách phổ biến nhất: khi queue `orders.created.q` có delivery, listener container gọi method `onCreated` sau khi converter và argument resolver chuẩn bị dữ liệu phù hợp. `OrderCreated` là DTO/record ở ví dụ đầy đủ phần sau.

Thông thường một method-level listener có **một kiểu payload đích rõ ràng**, giúp framework suy luận kiểu cần chuyển từ JSON, kể cả khi producer không gửi metadata class đầy đủ, tùy converter và cấu hình. Đặt thêm `@RabbitHandler` lên method-level listener là không cần thiết.

### 3.2. Đặt ở class: nhiều `@RabbitHandler` trên cùng endpoint

```java
@Component
@RabbitListener(queues = "orders.lifecycle.q")
public class OrderLifecycleListener {

    @RabbitHandler
    public void onCreated(OrderCreated event) {
        System.out.println("Created: " + event.orderId());
    }

    @RabbitHandler
    public void onCancelled(OrderCancelled event) {
        System.out.println("Cancelled: " + event.orderId());
    }
}
```

Spring đăng ký **một listener endpoint** cho class và chọn một trong các `@RabbitHandler` dựa trên kiểu payload sau chuyển đổi. Kiểu dữ liệu phải phân biệt được: `OrderCreated` và `OrderCancelled` là hai kiểu Java riêng. Nếu nhiều handler cùng khớp hoặc không có handler phù hợp, quá trình dispatch có thể báo lỗi; có thể khai báo một handler mặc định, trình bày ở phần 7.

> Cảnh báo quan trọng: hai method độc lập cùng ghi `@RabbitListener(queues = "orders.lifecycle.q")` sẽ tạo **hai consumer cạnh tranh** trên cùng queue, không có nghĩa RabbitMQ phân loại event rồi gửi mỗi kiểu tới đúng method. Dùng class-level `@RabbitListener` kết hợp `@RabbitHandler` khi muốn một endpoint phân phối theo kiểu payload.

### So sánh nhanh

| Tiêu chí | Method-level `@RabbitListener` | Class-level `@RabbitListener` + `@RabbitHandler` |
| --- | --- | --- |
| Số handler | Một method cho một endpoint. | Nhiều method cùng thuộc một endpoint. |
| Chọn handler | Method đã xác định khi đăng ký endpoint. | Chọn theo kiểu payload sau chuyển đổi. |
| Suy luận kiểu JSON | Thường thuận tiện vì method có kiểu tham số đích. | Cần đặc biệt quan tâm metadata kiểu/type mapping từ producer. |
| Phù hợp khi | Queue chứa một loại message/schema, handler đơn giản. | Một queue chứa nhiều loại sự kiện với các DTO khác nhau. |
| Lỗi thường gặp | JSON không chuyển được sang kiểu parameter. | Type header thiếu/sai, handler mơ hồ hoặc không khớp. |

## 4. Chuẩn bị dự án Spring Boot và converter

Ví dụ thực hành dưới đây giả định **Java 17+, Spring Boot 3.x và Spring AMQP 3.x**. Dự án đã sử dụng Spring Boot parent hoặc BOM để quản lý phiên bản dependency. Với các major version khác, hãy đối chiếu tên class converter và API tương ứng trước khi sao chép code; đặc biệt các thay đổi liên quan Jackson.

### 4.1. Thêm dependency

Trong `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
```

Hoặc Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
```

Starter cung cấp Spring Rabbit (`RabbitTemplate`, listener container, `RabbitAdmin`) và phụ thuộc RabbitMQ Java Client ở tầng kết nối AMQP 0-9-1. Không cần thêm một phiên bản `amqp-client` độc lập nếu dependency management hiện có đã đáp ứng.

Ví dụ cũng khai báo `jackson-databind` để chắc chắn có thư viện ánh xạ JSON cho `Jackson2JsonMessageConverter` khi dự án chỉ dùng AMQP starter (không có sẵn Jackson từ starter web). Với Spring Boot BOM, phiên bản Jackson 2 được quản lý phù hợp với dòng Spring Boot 3.x đang sử dụng.

### 4.2. Kết nối tới broker

Trong `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

Ví dụ cần một RabbitMQ broker đang chạy, có exchange/queue/binding phù hợp hoặc user có quyền khai báo chúng. Biến `RABBITMQ_USERNAME`, `RABBITMQ_PASSWORD` phải được cấp từ môi trường chạy; không commit secret vào code. Port AMQP không mã hóa thường là `5672`; TLS cần cấu hình listener/chứng chỉ tương ứng (thường trên `5671`). Trong container, `localhost` là container đang chạy ứng dụng, không tự trỏ tới RabbitMQ khác.

Ở đây, `acknowledge-mode: auto` nghĩa là **Spring listener container tự gửi ack sau khi handler thành công**. Nó *khác* `autoAck=true` của native `basicConsume(...)` khiến broker coi message đã xử lý trước khi ứng dụng hoàn tất. `prefetch` và `concurrency` giới hạn luồng nhận, không sửa đổi logic chọn `@RabbitHandler`.

### 4.3. Cấu hình JSON `MessageConverter`

Khi chưa cấu hình JSON converter, một thiết lập Spring AMQP phổ biến dùng `SimpleMessageConverter`, vốn xử lý `String`, `byte[]` hoặc một số trường hợp Java serialization theo content type. Để ánh xạ JSON sang record/DTO, khai báo converter thích hợp:

```java
package example.orders;

import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JsonMessagingConfiguration {
    @Bean
    public MessageConverter amqpMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
```

Trong cấu hình Spring Boot 3.x điển hình, một bean `MessageConverter` phù hợp sẽ được auto-configuration áp dụng cho `RabbitTemplate` và listener container mặc định. Nếu bạn tự tạo `RabbitTemplate`, `RabbitListenerContainerFactory` hoặc có nhiều converter, phải nối converter vào **cả phía gửi và phía nhận** một cách tường minh. Không nên giả định bất kỳ converter nào đều tự được áp dụng cho tất cả listener tự tạo.

`Jackson2JsonMessageConverter` tạo/đọc JSON và các thuộc tính nội dung liên quan; với object publish qua converter này, metadata kiểu (thường header `__TypeId__`) có thể được gửi kèm để giúp consumer biết kiểu đích, đặc biệt trong class-level listener. Nếu producer ở service khác, cần thống nhất schema và cơ chế type mapping; không nên phụ thuộc vào tên package Java của producer như một contract liên dịch vụ lâu dài.

## 5. Xây ví dụ đầy đủ với hai sự kiện đơn hàng

Ta sử dụng một **topic exchange** và hai queue để thấy rõ sự khác biệt giữa **routing tại broker** và **phân phối handler tại JVM**:

```mermaid
flowchart LR
    P[DemoEventPublisher] -->|orders.created| EX{{orders.events.x}}
    P -->|orders.cancelled| EX
    EX -->|orders.created| Q1[(orders.created.q)]
    EX -->|orders.*| Q2[(orders.lifecycle.q)]
    Q1 --> M[@RabbitListener method<br/>OrderCreatedListener]
    Q2 --> H[@RabbitListener class<br/>OrderLifecycleListener]
    H --> HC[@RabbitHandler OrderCreated]
    H --> HX[@RabbitHandler OrderCancelled]
```

Message `orders.created` được đưa vào **cả hai queue** vì khớp hai binding; message `orders.cancelled` chỉ đi vào queue `orders.lifecycle.q`. Đây là hai bản sao delivery trên hai queue, không phải cùng một message được hai listener cạnh tranh trên một queue.

### 5.1. Định nghĩa record dữ liệu

Tạo `src/main/java/example/orders/OrderCreated.java`:

```java
package example.orders;

public record OrderCreated(
        String eventId,
        String orderId,
        long totalCents
) { }
```

Tạo `src/main/java/example/orders/OrderCancelled.java`:

```java
package example.orders;

public record OrderCancelled(
        String eventId,
        String orderId,
        String reason
) { }
```

Các record này phù hợp với Jackson 2 trong phiên bản giả định. Dùng `eventId` để có khóa phục vụ **idempotency** khi message được giao lại; ví dụ chỉ minh họa ánh xạ, chưa cài đặt kho lưu các event đã xử lý. `totalCents` là số tiền ở đơn vị nhỏ nhất để tránh làm tròn số thực trong ví dụ.

### 5.2. Khai báo exchange, queue và binding

Tạo `src/main/java/example/orders/OrdersTopology.java`:

```java
package example.orders;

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
    public static final String CREATED_QUEUE = "orders.created.q";
    public static final String LIFECYCLE_QUEUE = "orders.lifecycle.q";

    @Bean
    public TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue createdQueue() {
        return QueueBuilder.durable(CREATED_QUEUE).build();
    }

    @Bean
    public Queue lifecycleQueue() {
        return QueueBuilder.durable(LIFECYCLE_QUEUE).build();
    }

    @Bean
    public Binding createdBinding(
            @Qualifier("createdQueue") Queue queue,
            @Qualifier("ordersExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("orders.created");
    }

    @Bean
    public Binding lifecycleBinding(
            @Qualifier("lifecycleQueue") Queue queue,
            @Qualifier("ordersExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("orders.*");
    }
}
```

`orders.*` là binding key của **topic exchange**: ký tự `*` khớp đúng một từ ngăn cách bởi dấu chấm, vì vậy khớp `orders.created`, `orders.cancelled` nhưng không khớp `orders.created.email`. Với cấu hình Boot thông thường có `RabbitAdmin` tự khai báo, các bean `TopicExchange`, `Queue`, `Binding` có thể được khai báo lên broker khi connection đầu tiên được mở. Trong production, quyền sở hữu topology có thể thuộc hạ tầng; khi ấy nên provision trước và tắt cơ chế khai báo ngoài ý muốn.

### 5.3. Listener ở method: ánh xạ trực tiếp tới `OrderCreated`

Tạo `src/main/java/example/orders/OrderCreatedListener.java`:

```java
package example.orders;

import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    @RabbitListener(queues = OrdersTopology.CREATED_QUEUE)
    public void handle(
            @Payload OrderCreated event,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {
        System.out.printf("Method listener: %s, order=%s, total=%d%n",
                routingKey, event.orderId(), event.totalCents());
    }
}
```

`@Payload` yêu cầu lấy payload đã chuyển đổi, còn `@Header` lấy metadata từ message. Trong ví dụ, `routingKey` cho biết routing key của delivery, còn `OrderCreated` chứa dữ liệu JSON đã được chuyển sang record. Một listener method-level có thể dùng nhiều tham số header, nhưng **chỉ nên có một payload chính** để argument resolver suy luận rõ ràng kiểu dữ liệu.

### 5.4. Listener ở class: điều phối bằng `@RabbitHandler`

Tạo `src/main/java/example/orders/OrderLifecycleListener.java`:

```java
package example.orders;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitHandler;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
@RabbitListener(queues = OrdersTopology.LIFECYCLE_QUEUE)
public class OrderLifecycleListener {

    @RabbitHandler
    public void onCreated(OrderCreated event) {
        System.out.println("Lifecycle: created order " + event.orderId());
    }

    @RabbitHandler
    public void onCancelled(OrderCancelled event) {
        System.out.println("Lifecycle: cancelled order " + event.orderId());
    }

    @RabbitHandler(isDefault = true)
    public void onUnknown(Object payload) {
        // Chỉ chạy khi payload đã chuyển đổi nhưng không khớp handler cụ thể.
        throw new AmqpRejectAndDontRequeueException(
                "Unsupported event payload: " + payload.getClass().getName());
    }
}
```

Phương thức `onCreated` được chọn khi converter tạo `OrderCreated`, còn `onCancelled` được chọn khi converter tạo `OrderCancelled`. `@RabbitHandler(isDefault = true)` cung cấp handler dự phòng nếu payload đã chuyển đổi mà không khớp hai kiểu cụ thể. Đoạn fallback chủ động **không requeue** thông điệp không hỗ trợ để tránh vòng lặp vô hạn; muốn gửi vào dead-letter queue phải cấu hình DLX/binding tương ứng. Đây là chính sách minh họa, không phải xử lý lỗi mặc định cho mọi nghiệp vụ.

**Chú ý:** Nếu JSON sai cú pháp hoặc converter không thể tạo object, lỗi có thể xảy ra **trước khi bất kỳ `@RabbitHandler` nào được gọi**, kể cả handler mặc định. Fallback không thay thế xử lý lỗi converter ở listener container.

### 5.5. Publisher gửi hai loại sự kiện

Tạo `src/main/java/example/orders/DemoEventPublisher.java`:

```java
package example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public DemoEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishDemo() {
        rabbitTemplate.convertAndSend(
                OrdersTopology.EXCHANGE,
                "orders.created",
                new OrderCreated("evt-001", "order-101", 150_000L));

        rabbitTemplate.convertAndSend(
                OrdersTopology.EXCHANGE,
                "orders.cancelled",
                new OrderCancelled("evt-002", "order-102", "customer-request"));
    }
}
```

Tạo entry point `src/main/java/example/orders/OrderMessagingApplication.java`:

```java
package example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderMessagingApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderMessagingApplication.class, args);
    }
}
```

Ứng dụng **không tự gọi** `publishDemo()` khi khởi động. Hãy gọi phương thức này từ endpoint dành cho dev, integration test hoặc một thao tác thử nghiệm có kiểm soát; tránh gửi sự kiện mẫu vào môi trường thật sau mỗi lần restart/deploy.

Khi chạy với broker hoạt động và topology được khai báo đúng, log có thể tương tự:

```text
Method listener: orders.created, order=order-101, total=150000
Lifecycle: created order order-101
Lifecycle: cancelled order order-102
```

Thứ tự giữa hai consumer/queue **không được đảm bảo** giống thứ tự log trên. Mỗi queue và consumer có nhịp xử lý riêng. Nếu producer không cấu hình JSON converter cùng contract, class-level listener có thể không phân giải được kiểu và gọi fallback thay vì hai handler cụ thể.

## 6. Ánh xạ dữ liệu đầu vào: payload và metadata

Một phương thức listener không chỉ nhận DTO. Spring AMQP hỗ trợ lấy metadata AMQP, message Spring và message thô. Trong các ví dụ dưới đây, hãy hiểu chúng là **những chữ ký phương thức thay thế** cho nhau; không đăng ký tất cả cùng consume một queue nếu bạn muốn kiểm thử mỗi trường hợp tách biệt.

| Dạng tham số | Ví dụ | Khi nên dùng |
| --- | --- | --- |
| DTO/record | `OrderCreated event` | Xử lý nghiệp vụ theo schema rõ ràng. |
| `@Payload` | `@Payload OrderCreated event` | Làm rõ tham số nào là dữ liệu chính. |
| `@Header` | `@Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String key` | Lấy routing key, content type hoặc header được hỗ trợ. |
| `@Headers` | `@Headers Map<String, Object> headers` | Cần xem nhiều header đã được Spring ánh xạ. |
| Spring `Message<T>` | `org.springframework.messaging.Message<OrderCreated>` | Cần cả payload kiểu Java và header theo API Spring Messaging. |
| AMQP `Message` | `org.springframework.amqp.core.Message` | Cần byte body/properties gốc để chẩn đoán hoặc tự giải mã. |
| Native `Channel` | `com.rabbitmq.client.Channel` | Thao tác cấp thấp, đặc biệt khi manual acknowledgement. |

### Ví dụ lấy header tùy chọn

```java
@RabbitListener(queues = OrdersTopology.CREATED_QUEUE)
public void receiveWithHeaders(
        @Payload OrderCreated event,
        @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey,
        @Header(name = "x-trace-id", required = false) String traceId) {
    System.out.println(event.orderId() + " / " + routingKey + " / " + traceId);
}
```

Nhớ import `org.springframework.messaging.handler.annotation.Header`, `Payload`, cùng `org.springframework.amqp.support.AmqpHeaders`. Header `x-trace-id` không được mặc định tạo bởi RabbitMQ; nếu publisher không gửi, tham số có thể là `null` vì `required=false`.

**Không đăng ký đồng thời** ví dụ `receiveWithHeaders` và `OrderCreatedListener.handle` trên `orders.created.q` nếu mục tiêu là quan sát cả hai nhận cùng một message: chúng sẽ trở thành **competing consumers** trên cùng queue; mỗi message thường được giao tới một consumer chứ không broadcast cho cả hai. Muốn cả hai cùng nhận, hãy tạo các queue và binding độc lập.

### Dùng message thô khi cần kiểm tra định dạng

```java
@RabbitListener(queues = "debug.raw.q")
public void inspect(org.springframework.amqp.core.Message message) {
    String contentType = message.getMessageProperties().getContentType();
    byte[] rawBody = message.getBody();
    System.out.println("contentType=" + contentType + ", bytes=" + rawBody.length);
}
```

Đây là đoạn minh họa chữ ký handler; queue `debug.raw.q` phải được khai báo trong vhost trước khi chạy. Trong xử lý production, không in nguyên payload nhạy cảm ra log. Chỉ giải mã JSON theo charset/content type đã thống nhất và xác thực nội dung trước khi dùng dữ liệu.

## 7. Kiểu JSON, `__TypeId__` và cách chọn `@RabbitHandler`

Một AMQP message mang **bytes**, không có “Java object” thật trong broker. Với JSON, phần thân có thể giống:

```json
{
  "eventId": "evt-001",
  "orderId": "order-101",
  "totalCents": 150000
}
```

Spring cần biết đối tượng Java đích để chuyển các trường JSON thành `OrderCreated`. Có hai tình huống quan trọng:

1. **Method-level `@RabbitListener`:** method khai báo tham số `OrderCreated`. Converter và listener adapter thường có thể suy luận kiểu đích từ chữ ký method; tùy converter, sự suy luận này có thể được ưu tiên hơn type header.
2. **Class-level `@RabbitListener` với nhiều `@RabbitHandler`:** khi conversion diễn ra, framework chưa biết handler cuối cùng là `OrderCreated` hay `OrderCancelled`. Vì thế nó thường cần type metadata từ thông điệp (ví dụ `__TypeId__`) hoặc một cơ chế mapping kiểu đã cấu hình; sau khi chuyển thành một trong hai kiểu Java, method selection mới xảy ra.

Khi `RabbitTemplate` và listener cùng dùng JSON converter mặc định trong **một ứng dụng Java** như ví dụ trên, metadata kiểu thường tương thích. Tuy nhiên, giữa hai microservice, package DTO có thể khác nhau hoặc producer không viết header Java class. Nếu class-level listener nhận `Map` thay vì `OrderCreated`, nó không thể tự đoán handler chỉ dựa trên routing key `orders.created`.

### Thiết kế contract khi tích hợp nhiều service

| Cách thiết kế | Lợi ích | Điều cần thống nhất |
| --- | --- | --- |
| Một queue / một kiểu event và method-level listener | Dễ suy luận DTO, code rõ ràng. | JSON schema, version, content type, retry/DLQ. |
| Một queue chứa nhiều kiểu, class-level + type header | Handler phân tách theo DTO, ít `if` trong code. | Ánh xạ type ID ổn định trên cả publisher và consumer, converter và các version schema. |
| Một event envelope với `eventType`, `version`, `data` | Không phụ thuộc tên class Java giữa nhiều ngôn ngữ/service. | Cách giải mã `data`, kiểm tra version và dispatch ở tầng ứng dụng. |

Trong hệ thống nhiều service, nên dùng **logical type IDs** ổn định (ví dụ `order.created.v1`) cùng type mapper/class mapper được cấu hình tương ứng ở mỗi phía, thay vì để `__TypeId__` chứa tên Java class nội bộ của producer làm hợp đồng tích hợp. Nếu event schema thay đổi, cần chính sách tương thích ngược và version hóa. Với dữ liệu từ nguồn không tin cậy, giới hạn các package/kiểu được phép deserialize và tránh Java native serialization không kiểm soát.

**Phân biệt hai loại “routing”:** `routing key` quyết định queue tại broker; `@RabbitHandler` chọn method trong cùng listener theo **kiểu payload đã convert**. Hai cơ chế độc lập. Nếu các event chỉ khác trường `eventType` nhưng được convert về cùng một class `EventEnvelope`, `@RabbitHandler` không tự phân biệt chúng theo nội dung `eventType`; cần code dispatch riêng hoặc cấu trúc DTO/type mapper phù hợp.

## 8. Lỗi ánh xạ, acknowledgement và retry

Một luồng nhận message thành công cần đi qua ba bước: **convert được payload**, **chọn đúng handler**, **chạy nghiệp vụ thành công**. Mỗi bước có loại lỗi và cách phản ứng khác nhau.

| Giai đoạn lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Conversion | JSON hỏng, content type không phù hợp, thiếu metadata kiểu hoặc kiểu không được phép. | Quan sát converter exception và error handler của listener container; kiểm tra schema/converter/header. |
| Chọn handler | Không có `@RabbitHandler` nhận kiểu payload, các method cùng khớp. | Thiết kế chữ ký handler không mơ hồ, type mapping rõ ràng và default handler nếu phù hợp. |
| Nghiệp vụ | Database lỗi tạm thời, API downstream timeout. | Retry có backoff/giới hạn, chống trùng, chuyển DLQ khi vượt ngưỡng. |
| Dữ liệu vĩnh viễn không hợp lệ | Thiếu trường bắt buộc, event version không hỗ trợ. | Reject không requeue theo chính sách, chuyển DLQ để điều tra nếu đã cấu hình DLX. |

### Hiểu `acknowledge-mode: auto` của Spring

- Với listener container ở chế độ **AUTO**, nếu handler chạy thành công, container thông thường gửi `basicAck` tới broker.
- Nếu handler ném exception, container sẽ xử lý việc reject/nack và quyết định requeue tùy cấu hình (`defaultRequeueRejected`, error handler, retry advice...). **Không được mặc định coi mọi exception là đã có retry theo backoff hoặc đã vào DLQ**.
- Một số lỗi conversion được cơ chế error handler của Spring Rabbit xem là lỗi không thể phục hồi và có thể bị reject không requeue; hành vi cụ thể phụ thuộc phiên bản và cấu hình error handler. Nếu không có DLX tương ứng, message bị reject có thể không được giữ lại để điều tra.
- Nếu nghiệp vụ đã commit dữ liệu nhưng kết nối mất trước lúc broker nhận ack, message có thể được giao lại. Vì vậy handler cần **idempotency**, thường dựa vào `eventId` hoặc khóa nghiệp vụ.

Khi chuyển sang **MANUAL acknowledgement**, handler phải nhận delivery tag và `Channel`, chỉ `basicAck` sau khi xử lý thành công, và `basicNack`/`basicReject` có kiểm soát khi lỗi. Không tự ack bằng `Channel` khi listener container đã ở chế độ AUTO vì có thể gây double ack. Đặc biệt, khi nhiều job xử lý đồng thời trên một channel, không tùy tiện dùng `basicAck(tag, true)` vì có thể ack cả delivery chưa xử lý.

### `@RabbitHandler(isDefault = true)` có phải dead-letter handler không?

Không. Handler mặc định chỉ được chọn khi **có một payload đã được convert** nhưng không có handler cụ thể phù hợp. Nó không sửa JSON sai schema hoặc tự cấu hình DLX. Trong ví dụ, `AmqpRejectAndDontRequeueException` yêu cầu không requeue; broker chỉ dead-letter message nếu queue được cấu hình dead-letter exchange/route hoặc có cơ chế dead-letter phù hợp.

## 9. Quan sát và xử lý sự cố thực tế

| Triệu chứng | Khả năng thường gặp | Kiểm tra |
| --- | --- | --- |
| Listener nhận `byte[]` hoặc `String` thay vì DTO | Thiếu JSON converter hoặc content type không đúng. | Bean `MessageConverter` cho template/container, `contentType`, payload thực tế. |
| `@RabbitHandler` không chọn được method | Payload convert thành `Map`/type khác, thiếu `__TypeId__`, method không phù hợp. | Type header, type mapping, chữ ký các handler và log conversion. |
| Hai `@RabbitListener` trên cùng queue chỉ có một nơi nhận | Competing consumers; broker phân phối từng delivery. | Số consumer và binding; tách queue nếu muốn mỗi service nhận bản sao. |
| Routing key đúng nhưng không có message ở queue | Binding thiếu hoặc sai exchange; consumer lấy message ngay sau khi được gửi. | Exchange/queue/binding trên đúng vhost, `ready`/`unacked`, returns. |
| Message lỗi lặp lại liên tục | Consumer exception và requeue không giới hạn. | Chính sách retry/backoff, `defaultRequeueRejected`, DLX, logs. |
| Message lạ bị mất sau khi default handler từ chối | Không cấu hình DLX hoặc không có queue nhận dead-letter. | DLX/binding, metric dropped/dead-letter, cấu hình queue. |
| Chạy được ở dev nhưng lỗi ở service khác | Schema hoặc tên class type header không tương thích. | Producer/consumer converter, logical type mapping, version schema. |
| Queue `unacked` tăng cao | Handler chậm, prefetch/concurrency không phù hợp, downstream bão hòa. | Latency handler, prefetch, consumer count, database/API, broker metrics. |

Nên log `eventId`, message ID (nếu có), routing key, consumer tag, event type và loại exception; không ghi toàn bộ payload nếu dữ liệu có thể nhạy cảm. Để xác nhận broker đã nhận publish, cần **publisher confirm**; việc listener log một message không tự chứng minh toàn bộ workflow xử lý thành công khi có transaction ngoài broker.

## 10. Thực hành từng bước

1. Chuẩn bị broker/vhost test và tài khoản có quyền phù hợp, cấu hình `application.yml`, dependency và JSON converter. Chạy `OrderMessagingApplication`.
2. Xác minh exchange `orders.events.x`, hai queue và hai binding đã tồn tại trong đúng vhost; nếu topology được hạ tầng cấp trước, không bật thêm `RabbitAdmin` tự khai báo ngoài kế hoạch.
3. Gọi `DemoEventPublisher.publishDemo()` từ một integration test hoặc endpoint dev. Quan sát **một** log từ `OrderCreatedListener` và **hai** log từ `OrderLifecycleListener` (với một lượt gửi hai sự kiện, không có retry/trùng).
4. Thử bỏ converter ở môi trường test riêng hoặc gửi JSON không có type header: quan sát khác biệt giữa method-level listener và class-level `@RabbitHandler`, đồng thời ghi nhận lỗi conversion/dispatch nếu phát sinh.
5. Thêm header `x-trace-id` vào message mẫu, đọc bằng `@Header(name = "x-trace-id", required = false)` để hiểu cách nhận metadata.
6. Cho `onCancelled` ném exception có chủ đích trong môi trường cô lập. Quan sát ack/nack, requeue và DLX theo cấu hình thực tế; bảo đảm không sinh vòng lặp lỗi không giới hạn.

### Câu hỏi tự kiểm tra

1. Khi cùng một queue có hai method-level `@RabbitListener`, RabbitMQ có tự phân loại theo kiểu Java để gửi đúng method không?
2. `@RabbitHandler` chọn phương thức dựa trên routing key hay kiểu payload? Converter tác động như thế nào tới lựa chọn đó?
3. Tại sao method-level listener có DTO rõ ràng thường dễ convert JSON hơn class-level listener gồm nhiều DTO?
4. Sự khác nhau giữa `org.springframework.messaging.Message<T>` và `org.springframework.amqp.core.Message` là gì?
5. `@RabbitHandler(isDefault = true)` có bắt được JSON sai cú pháp trước khi convert không?
6. Vì sao `acknowledge-mode: auto` của Spring Rabbit khác `autoAck=true` của native RabbitMQ Java Client?
7. Để các microservice ở nhiều ngôn ngữ dùng chung event, vì sao không nên phụ thuộc lâu dài vào tên class Java trong `__TypeId__`?
8. Khi consumer đã lưu dữ liệu thành công nhưng broker chưa kịp nhận ack, cơ chế nào giúp tránh xử lý trùng khi redelivery?

**Tiêu chí hoàn thành:** triển khai được một method-level `@RabbitListener` nhận record `OrderCreated`, một class-level listener với hai `@RabbitHandler` cho `OrderCreated` và `OrderCancelled`, cấu hình JSON converter ở đúng nơi, đọc được payload/header và giải thích được vì sao lỗi conversion, chọn handler và lỗi nghiệp vụ phải được xử lý khác nhau. Đó là nền tảng để phát triển consumer đáng tin cậy với acknowledgement, retry, dead-letter và quorum queue trong hệ thống RabbitMQ dùng Spring AMQP.
