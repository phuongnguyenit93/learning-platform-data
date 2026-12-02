# Phân chia topology dùng chung với topology do từng dịch vụ sở hữu

## Mục tiêu học tập

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, nhiều dịch vụ cùng giao tiếp qua **exchange, queue, binding và routing key**. Nếu mọi dịch vụ đều có quyền tạo, sửa hoặc xóa mọi tài nguyên, một lần triển khai sai có thể làm gián đoạn các dịch vụ không liên quan. Nếu chỉ một ứng dụng quản lý toàn bộ topology thì thay đổi nhỏ của một consumer có thể buộc nhiều đội phối hợp phát hành.

Bài này thuộc chương **Spring Boot và topology**, tập trung vào việc chia ranh giới quản lý RabbitMQ khi triển khai bằng **Spring AMQP**. Kết thúc bài, bạn có thể:

1. Phân biệt **topology dùng chung** với **topology thuộc quyền sở hữu của từng dịch vụ**, và chọn chủ sở hữu cụ thể cho exchange, queue, binding và DLQ.
2. Thiết kế publisher chỉ phụ thuộc vào hợp đồng exchange/routing, còn consumer tự sở hữu queue nhận sự kiện của mình.
3. Cấu hình Spring Boot để một consumer tự khai báo queue và binding **mà không khai báo lại exchange chung**.
4. Xác định thứ tự triển khai, quyền RabbitMQ, kiểm thử tích hợp, quy trình đổi topology và cách thu hồi tài nguyên an toàn.
5. Nhận diện những thiết kế làm tăng coupling, mất bản tin hoặc gây chia tải không mong muốn.

> Phạm vi ví dụ: **RabbitMQ AMQP 0-9-1** với `RabbitTemplate`, `Queue`, `Binding` và `RabbitAdmin`. Trên Spring Boot 3.x và 4.0–4.1, dùng `spring-boot-starter-amqp`; từ Spring Boot 4.2, dùng `spring-boot-starter-rabbitmq` cho AMQP 0-9-1. Những ví dụ không mô tả RabbitMQ Stream native producer/consumer.

## 1. Một bài toán thực tế: Order, Billing và Notification

Giả sử hệ thống thương mại điện tử có ba dịch vụ:

- **Order Service** phát `OrderCreated` và `OrderCancelled` khi trạng thái đơn hàng thay đổi.
- **Billing Service** cần xử lý `OrderCreated` để lập hóa đơn.
- **Notification Service** cần xử lý cả `OrderCreated` và `OrderCancelled` để gửi thông báo.

Ta chọn **topic exchange** dùng chung `commerce.order.events.v1`. Order Service gửi sự kiện với routing key tương ứng `order.created.v1` hoặc `order.cancelled.v1`. Billing và Notification tạo queue riêng cùng binding riêng:

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"order.created.v1<br/>order.cancelled.v1"| X{{"Topic exchange dùng chung<br/>commerce.order.events.v1"}}
    X -->|"binding: order.created.v1"| BQ[("billing.order-created.v1.q<br/>Billing sở hữu")]
    X -->|"binding: order.*.v1"| NQ[("notification.order-events.v1.q<br/>Notification sở hữu")]
    BQ --> B["Billing consumers"]
    NQ --> N["Notification consumers"]
```

Với `order.created.v1`, **mỗi queue** nhận một bản tin được định tuyến đến nó. Với `order.cancelled.v1`, chỉ queue Notification khớp mẫu đã khai báo. Mẫu `order.*.v1` có dấu `*` khớp **đúng một segment** của topic routing key; nó khác `order.#` (khớp từ không đến nhiều segment).

Hệ thống có hai loại người tiêu thụ cần tách biệt:

**Các dịch vụ khác nhau cần xử lý cùng sự kiện** → mỗi dịch vụ có **queue riêng**. RabbitMQ định tuyến message đến từng queue phù hợp.

**Nhiều replica của cùng một dịch vụ cần chia việc** → các replica thường dùng **chung queue của dịch vụ đó** và trở thành competing consumers. Mỗi lần delivery thông thường được giao cho một consumer; khi lỗi và redelivery, một message có thể được xử lý lại nên nghiệp vụ vẫn cần idempotency.

Đây là nguyên tắc định hình quyền sở hữu: **dịch vụ phát sự kiện không cần biết số lượng, tên hoặc cấu hình queue của những dịch vụ đang đăng ký**.

## 2. Topology dùng chung là gì?

**Topology dùng chung** là phần tài nguyên/hợp đồng mà nhiều dịch vụ cùng dựa vào. Trong ví dụ:

- **Domain exchange** `commerce.order.events.v1` và các thuộc tính như `topic`, `durable=true`, phạm vi vhost.
- **Hợp đồng sự kiện**: các routing key `order.created.v1`, `order.cancelled.v1`; ý nghĩa nghiệp vụ, phiên bản schema, trường định danh, định dạng payload.
- **Quy tắc đặt tên và phân quyền**: tên exchange duy nhất theo vhost, quyền publish, quyền tạo queue và bind.
- **Chính sách vận hành toàn hệ thống**: giới hạn tài nguyên, TLS, permissions, monitoring, operator policies, quy trình thay đổi schema và sự cố.

Chủ sở hữu có thể là **đội sở hữu domain Order** hoặc **đội nền tảng vận hành message broker**. Quan trọng là **chỉ định rõ một nơi có trách nhiệm thay đổi** và thống nhất hợp đồng với các đội sử dụng. Không có quy tắc RabbitMQ bắt buộc mọi exchange phải do platform sở hữu; đó là quyết định kiến trúc.

**Topology do dịch vụ sở hữu** là phần có thể thay đổi theo nhu cầu xử lý riêng của một dịch vụ:

- Queue `billing.order-created.v1.q` của Billing, cùng cấu hình queue (type, durability, giới hạn tải, TTL nếu áp dụng).
- Binding từ exchange chung đến queue Billing, bằng key `order.created.v1`.
- DLQ / retry queue / retry binding do Billing sử dụng, nếu thiết kế yêu cầu.
- Số lượng consumer, prefetch, ack, retry và idempotency trong Billing.

Notification sở hữu bộ tài nguyên tương tự với tên riêng. Các đội không xóa hoặc sửa queue của nhau.

### Bảng trách nhiệm mẫu

| Tài nguyên hoặc quyết định | Chủ sở hữu đề xuất | Ai được phép thay đổi? | Tác động khi đổi |
| --- | --- | --- | --- |
| Vhost, tài khoản, TLS, quotas, operator policies | Platform/Broker Operations | Đội vận hành có thẩm quyền | Có thể ảnh hưởng nhiều dịch vụ |
| `commerce.order.events.v1` (kiểu exchange, durable, alternate exchange) | Order Domain hoặc Platform theo hợp đồng | Đội chủ sở hữu exchange | Có thể ảnh hưởng mọi subscriber |
| Event schema, routing key, version, event ID | Order Domain và người dùng sự kiện thống nhất | Đội quản lý hợp đồng, qua quy trình thay đổi | Có thể làm consumer không hiểu payload/không match |
| `billing.order-created.v1.q` và queue arguments | Billing Service | Billing, trong giới hạn chính sách chung | Chủ yếu ảnh hưởng Billing |
| Binding `order.created.v1` đến queue Billing | Billing Service | Billing | Điều chỉnh những sự kiện Billing nhận |
| Queue và binding của Notification | Notification Service | Notification | Chủ yếu ảnh hưởng Notification |
| DLQ và quy trình reprocess của Billing | Billing Service | Billing và vận hành phối hợp | Ảnh hưởng xử lý lỗi Billing |
| Publisher confirms/mandatory/outbox | Order Service | Order Service | Ảnh hưởng độ tin cậy sự kiện nguồn |
| Consumer ack, prefetch, concurrency, idempotency | Từng consumer service | Từng consumer service | Ảnh hưởng tiến độ và độ an toàn xử lý |

Các quyền có thể được triển khai bằng RabbitMQ permissions, IaC và quy trình review. Tính năng **operator policy** do platform đặt ra có thể giới hạn tài nguyên dù dịch vụ tự tạo queue.

## 3. Vì sao không dùng chung một queue cho mọi dịch vụ?

Giả sử Billing và Notification cùng `@RabbitListener(queues = "orders.q")`:

```text
             +--> Billing instance 1
orders.q ----|
             +--> Notification instance 1
```

Đây là mô hình **competing consumers**: các delivery được chia giữa consumer đang nhận từ **cùng một queue**. Một message `OrderCreated` có thể tới Billing nhưng không tới Notification, hoặc ngược lại. Kết quả không đáp ứng yêu cầu cả hai nghiệp vụ đều phải phản ứng với cùng sự kiện.

| Cách tổ chức | Hành vi | Phù hợp khi |
| --- | --- | --- |
| Hai dịch vụ khác nhau dùng **một queue** | Chia delivery giữa các consumer; mỗi dịch vụ có thể bỏ lỡ sự kiện | Hiếm khi phù hợp; chỉ khi hai nhóm xử lý thực sự thay thế được cho nhau |
| Mỗi dịch vụ có **queue riêng**, bind cùng exchange | Một publish có thể được đưa vào cả hai queue | Tích hợp các nghiệp vụ độc lập cần cùng sự kiện |
| Nhiều replica của **một** dịch vụ dùng cùng queue | Chia tải xử lý cho cùng loại công việc | Scale ngang một consumer group logic |
| Mỗi replica tự tạo queue tạm và bind riêng | Mỗi replica nhận bản sao theo binding | Thích hợp một số broadcast tạm thời, thường **không** phù hợp work queue bền vững |

Đừng tự gán `exclusive=true` hay `autoDelete=true` cho queue nghiệp vụ bền vững để “thuận tiện” khi triển khai replica. Những thuộc tính đó phù hợp một số queue tạm thời, nhưng có thể khiến backlog bị mất khi connection kết thúc. Queue nghiệp vụ dài hạn thường cần tên ổn định và cấu hình độ bền rõ ràng.

## 4. Ranh giới contract giữa producer và consumer

Order Service chỉ cần biết:

```text
exchange     = commerce.order.events.v1
exchangeType = topic
routingKey   = order.created.v1
payload      = OrderCreatedV1
eventId      = id duy nhất, giữ nguyên khi retry cùng sự kiện
```

Không cần biết:

```text
billing.order-created.v1.q
notification.order-events.v1.q
DLQ hoặc retry queue của từng subscriber
Số lượng replica của từng subscriber
```

Consumer cần biết contract chung để bind đúng và giải mã đúng payload. Nên công bố tài liệu contract (ví dụ AsyncAPI/schema registry/tài liệu API nội bộ), bao gồm:

1. **Tên, kiểu, vhost của exchange** và chủ sở hữu.
2. **Routing key và ý nghĩa**, wildcard nào được phép dùng.
3. **Schema sự kiện** và chính sách tương thích (thêm trường, đổi kiểu, bỏ trường, version).
4. **Event ID, thời gian sự kiện, correlation/causation ID** để truy vết và xử lý trùng.
5. **Phân loại dữ liệu**: trường nhạy cảm, bảo mật, retention và vùng triển khai.
6. **Cam kết vận hành**: mức độ bền, độ trễ mục tiêu, phương án khi chưa có subscriber, cách phát lại/backfill và quy trình deprecate.

**Version của exchange** không bắt buộc phải tăng khi thêm một routing key mới. Ngược lại, khi thay đổi không tương thích đến kiểu exchange, quy tắc routing hoặc contract, một exchange mới như `commerce.order.events.v2` có thể giúp triển khai song song an toàn. Quyết định version dựa trên mức độ thay đổi thực tế, không chỉ dựa vào version của code.

## 5. Phân tách việc khai báo bằng Spring Boot

### Chọn dependency phù hợp

Các đoạn code dưới đây dùng `org.springframework.amqp` và `RabbitTemplate` trên giao thức RabbitMQ **AMQP 0-9-1**.

**Spring Boot 3.x và 4.0–4.1**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

**Spring Boot 4.2+**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Spring Boot parent/BOM quản lý version của starter và các thư viện Spring AMQP/RabbitMQ Java Client. Không cần tự ghi version của các dependency đã được BOM quản lý.

### 5.1. Đội sở hữu exchange: khai báo một lần có kiểm soát

Trong môi trường thật, exchange chung thường được **provision bằng IaC/definitions** hoặc một bootstrap service được ủy quyền. Ví dụ đội chủ sở hữu chọn khai báo với Spring AMQP:

```java
package com.example.order.topology;

import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SharedOrderExchangeTopology {

    public static final String EXCHANGE = "commerce.order.events.v1";

    @Bean
    TopicExchange orderEventsExchange() {
        // name, durable, autoDelete
        return new TopicExchange(EXCHANGE, true, false);
    }
}
```

Spring AMQP `RabbitAdmin` có thể phát hiện bean `TopicExchange` để khai báo tài nguyên trên broker khi có connection phù hợp. **Chỉ deploy cấu hình này trong thành phần sở hữu việc khai báo exchange**. Nếu đóng gói `@Configuration` trên vào thư viện dùng chung rồi mọi microservice cùng import, tất cả sẽ cố declare exchange, dẫn tới đòi quyền `configure` rộng và gây phụ thuộc ngoài ý muốn.

Nếu exchange đã được khai báo bằng IaC, ứng dụng Order Service **không cần bean `TopicExchange`**. Nó chỉ cần biết tên exchange để publish. Không nên có hai nguồn cấu hình topology độc lập cùng tự sửa một tài nguyên.

### 5.2. Order Service: publish, không khai báo queue của consumer

```java
package com.example.order.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private static final String EXCHANGE = "commerce.order.events.v1";
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String eventId, String orderId) {
        String payload = "{\"eventId\":\"" + eventId
                + "\",\"orderId\":\"" + orderId + "\"}";

        rabbitTemplate.convertAndSend(
                EXCHANGE,
                "order.created.v1",
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setContentType(
                            "application/json");
                    return message;
                });
    }
}
```

Đoạn code chỉ minh họa API và ranh giới sở hữu. Trong production, dùng serializer JSON phù hợp để tránh ghép chuỗi thủ công, đặt event ID bền vững trong outbox, bật publisher confirms/returns theo yêu cầu và xử lý kết quả publish chưa chắc chắn. Tùy cấu hình `MessageConverter`, `convertAndSend` với `String` sẽ tạo body text; việc đặt `contentType` bằng tay không tự chuyển body thành JSON đã được xác thực hoặc thành byte theo một serializer khác.

Điểm then chốt: **Order Service không khai báo `billing.order-created.v1.q` hoặc `notification.order-events.v1.q`**. Khi có consumer mới, producer không cần sửa code để thêm tên queue hay binding của dịch vụ đó.

### 5.3. Billing Service: chỉ khai báo queue và binding của Billing

```java
package com.example.billing.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BillingTopology {
    private static final String SHARED_EXCHANGE =
            "commerce.order.events.v1";
    private static final String BILLING_QUEUE =
            "billing.order-created.v1.q";

    @Bean
    Queue billingOrderCreatedQueue() {
        return QueueBuilder.durable(BILLING_QUEUE).build();
    }

    @Bean
    Binding billingOrderCreatedBinding() {
        // Queue do Billing sở hữu; exchange là tài nguyên dùng chung
        // đã được provision bởi Order Domain/Platform.
        return new Binding(
                BILLING_QUEUE,
                Binding.DestinationType.QUEUE,
                SHARED_EXCHANGE,
                "order.created.v1",
                null);
    }
}
```

Điểm đáng chú ý là bean `Binding` dùng **tên exchange dưới dạng chuỗi**; Billing **không khai báo bean `TopicExchange`**. Khi được cấu hình phù hợp, `RabbitAdmin` sẽ khai báo bean `Queue` và `Binding` của ứng dụng. Binding tham chiếu đến shared exchange đã tồn tại.

**Nếu exchange chưa được tạo**, khai báo binding sẽ thất bại; đây là lỗi thứ tự triển khai hoặc dependency vận hành. Không giải quyết bằng cách để mọi consumer tự khai báo lại exchange nếu quyền sở hữu đã được phân chia rõ.

Consumer dùng queue riêng:

```java
package com.example.billing.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {
    @RabbitListener(queues = "billing.order-created.v1.q")
    public void onOrderCreated(String payload) {
        // Parse JSON, kiểm tra eventId và xử lý nghiệp vụ idempotent.
        System.out.println("Billing nhận: " + payload);
    }
}
```

Khi có ba replica Billing đang consume từ queue cùng tên, các replica chia tải nhận delivery của Billing. Việc xử lý bị retry/redelivery vẫn có thể xảy ra, do đó cần bảo vệ chống xử lý trùng ở tầng nghiệp vụ.

### 5.4. Notification Service: cùng exchange, queue và binding độc lập

```java
package com.example.notification.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class NotificationTopology {
    private static final String SHARED_EXCHANGE =
            "commerce.order.events.v1";
    private static final String NOTIFICATION_QUEUE =
            "notification.order-events.v1.q";

    @Bean
    Queue notificationQueue() {
        return QueueBuilder.durable(NOTIFICATION_QUEUE).build();
    }

    @Bean
    Binding notificationBinding() {
        return new Binding(
                NOTIFICATION_QUEUE,
                Binding.DestinationType.QUEUE,
                SHARED_EXCHANGE,
                "order.*.v1",
                null);
    }
}
```

Notification chọn binding rộng hơn nên nhận các sự kiện `order.created.v1` và `order.cancelled.v1`. Nếu chỉ muốn nhận một loại, đội Notification thay đổi binding thuộc quyền quản lý của **mình**, không cần thay exchange chung hay queue của Billing. Cần kiểm tra wildcard để tránh vô tình đăng ký sự kiện ngoài mong muốn.

**Chú ý khi thay đổi binding:** bỏ một bean `Binding` hoặc đổi routing pattern trong source **không mặc nhiên gỡ binding cũ trên broker**. `RabbitAdmin` có thể khai báo binding mới, còn binding cũ vẫn tồn tại và tiếp tục nhận message. Vì vậy quy trình đổi subscription cần kiểm tra danh sách binding thực tế và chủ động `unbind` binding cũ sau khi bảo đảm không còn subscriber nào phụ thuộc vào nó.

### RabbitAdmin sẽ làm gì khi ứng dụng chạy?

`RabbitAdmin` là triển khai `AmqpAdmin` của Spring AMQP. Trong cấu hình Spring Boot RabbitMQ thông thường với dynamic declaration được bật, nó tự phát hiện các bean `Queue`, `Exchange`, `Binding` và `Declarables` phù hợp; khi connection được thiết lập, nó cố gắng khai báo những đối tượng đó trên broker.

Do đó:

1. Bean `Queue` trong Billing dẫn đến khai báo **queue Billing**.
2. Bean `Binding` trong Billing dẫn đến khai báo **binding đến shared exchange**.
3. Không có bean `TopicExchange` của shared exchange trong Billing, nên Billing không tự khai báo exchange qua bean này.
4. Sau reconnect, `RabbitAdmin` có thể khai báo lại các bean topology do nó quản lý; việc thiết kế quyền sở hữu phải vẫn đúng sau recovery.

Nếu một application có nhiều `RabbitAdmin` hoặc nhiều broker, Spring AMQP hỗ trợ khai báo có điều kiện bằng `Declarable.setAdminsThatShouldDeclare(...)`, `shouldDeclare` và `explicitDeclarationsOnly` để hạn chế admin nào được khai báo tài nguyên nào. Đây là công cụ phân vùng declaration **trong một ứng dụng**, không thay thế quyền truy cập RabbitMQ ở broker.

Tránh cấu hình “bỏ qua tất cả declaration exceptions” trên production mà không có alert: startup có thể tiếp tục trong khi topology cần thiết không được tạo, khiến consumer không nhận được message.

## 6. Phân quyền theo chủ sở hữu

Với RabbitMQ AMQP 0-9-1, permissions được cấp theo **vhost** và ba nhóm `configure`, `write`, `read`. RabbitMQ kiểm tra quyền theo từng thao tác và từng tài nguyên, không theo tên class Java.

| Thao tác | Quyền cần trên tài nguyên |
| --- | --- |
| `exchange.declare` | `configure` trên **exchange** |
| `queue.declare` | `configure` trên **queue** |
| `queue.bind` | `write` trên **queue**, `read` trên **exchange** nguồn |
| `basic.publish` | `write` trên **exchange** |
| `basic.consume` / `basic.get` | `read` trên **queue** |
| `queue.delete` | `configure` trên **queue** |

Ví dụ chia tài khoản:

- **Topology owner** có `configure` trên `commerce.order.events.v1` để tạo/đổi exchange, không cấp cho mọi dịch vụ.
- **Order publisher** có `write` trên exchange chung để gửi; bình thường không cần `configure` các queue Billing/Notification.
- **Billing runtime** có `configure` trên `billing.order-created.v1.q`, `write` trên queue đó và `read` trên exchange chung để tạo binding; có `read` trên queue của mình để consume.
- **Notification runtime** có các quyền tương tự nhưng chỉ trên tài nguyên `notification.*` do Notification sở hữu.

Nếu topology do platform/IaC triển khai **hoàn toàn** trước khi chạy ứng dụng, runtime có thể được cấp quyền hẹp hơn (chủ yếu publish/consume); khi đó nên tắt hoặc điều chỉnh auto-declaration của ứng dụng một cách chủ đích, vì `RabbitAdmin` có thể vẫn phát lệnh declare.

Các mẫu regex quyền RabbitMQ phải được kiểm thử trên vhost thật, tránh prefix quá rộng khiến Billing có thể xóa queue Notification. Lưu ý quyền `queue.bind` cần **hai loại permission trên hai tài nguyên khác nhau**; chỉ có `configure` queue hoặc chỉ có `read` queue không đủ để bind. Tham khảo [RabbitMQ Access Control](https://www.rabbitmq.com/docs/access-control).

### Ai quản lý DLX, retry queue và quorum queue?

Một cách chia hợp lý:

- **DLX chung của domain hoặc vhost** nếu nhiều ứng dụng được phép dùng theo cùng chính sách; cần chủ sở hữu rõ ràng.
- **DLQ / retry queue của từng consumer** do consumer sở hữu, vì cách phân loại lỗi, retry và replay phụ thuộc nghiệp vụ của chính dịch vụ đó.
- **Queue type** (classic/quorum), thời gian lưu, TTL và giới hạn dung lượng cần nằm trong hợp đồng vận hành giữa owner queue và platform.
- Với tham số có thể thay bằng **policy**, ưu tiên dùng policy khi muốn thay đổi tập trung mà không redeploy; không áp dụng policy như phương án ép thay đổi mọi queue argument.

**Không thể chuyển queue classic hiện hữu thành quorum chỉ bằng cách redeclare cùng tên với `x-queue-type` khác.** Một số thuộc tính queue không thể đổi trực tiếp, và khai báo khác có thể dẫn đến `PRECONDITION_FAILED`. Cần kế hoạch tạo queue mới, chuyển xử lý và xử lý backlog.

## 7. Thứ tự triển khai và các điều kiện dễ mất message

### Quy trình triển khai tối thiểu

```mermaid
flowchart TD
    A["1. Thống nhất exchange + contract + owner"] --> B["2. Platform/domain provision shared exchange"]
    B --> C["3. Billing/Notification khai báo queue và binding"]
    C --> D["4. Chạy smoke test: publish đúng routing key"]
    D --> E["5. Mở lưu lượng production"]
    E --> F["6. Theo dõi confirms/returns, queue depth, consumer lag"]
```

**Exchange phải tồn tại trước khi consumer bind.** Nếu binding được khai báo khi exchange chưa tồn tại, broker có thể đóng channel do lỗi thao tác AMQP. Nếu publisher phát khi exchange chưa tồn tại, publish có thể gây lỗi channel (exchange not found).

**Queue/binding cần có trước khi sự kiện phải được giữ lại.** Một **durable exchange không lưu backlog thay consumer**: exchange định tuyến đến queue đang được bind. Khi chưa có queue match, bản tin có thể bị bỏ, kể cả message persistent; trường hợp phù hợp có thể được phát hiện bằng `mandatory=true` + publisher returns hoặc điều hướng qua alternate exchange nếu đã cấu hình. **Publisher confirm ACK không bảo đảm có consumer queue nhận**, đặc biệt khi message unroutable.

Trong production, có thể chọn một trong các chiến lược tùy cam kết nghiệp vụ: tạo queue/subscription trước thời điểm mở publisher, sử dụng outbox để phát lại event, thiết lập alternate exchange/bãi chứa unroutable hoặc cung cấp nghiệp vụ backfill. Không có phương án “bật durable trên exchange” thay thế các bước này.

### Khi thêm consumer mới

1. Consumer đăng ký contract, tên queue và routing pattern.
2. Chủ sở hữu xác nhận quyền trên shared exchange và namespace queue.
3. Consumer deploy queue + binding của mình; không sửa producer để thêm queue.
4. Kiểm tra một event tương ứng có vào queue mới.
5. Quy định rõ **điểm bắt đầu nhận dữ liệu**: subscriber mới thường chỉ nhận **các publish sau khi binding tồn tại**; RabbitMQ queue mới không tự replay lịch sử từ exchange.

Nếu cần các sự kiện cũ, phải có nguồn event history/backfill hay lưu trữ nghiệp vụ khác. RabbitMQ Streams có cơ chế lưu và replay riêng, nhưng nằm ngoài topology queue kiểu AMQP 0-9-1 trong ví dụ này.

## 8. Thay đổi và xóa topology mà không gây sự cố dây chuyền

### Thay đổi không tương thích

Không thay kiểu của exchange `topic` sang `direct` chỉ bằng việc deploy bean có cùng tên: broker kiểm tra tham số khai báo và có thể trả `PRECONDITION_FAILED`. Việc đổi routing key `order.created.v1` sang `order.created.v2` mà không phối hợp với binding đang dùng sẽ làm consumer không nhận những publish mới.

Một kế hoạch an toàn khi thay đổi contract lớn:

1. Định nghĩa `commerce.order.events.v2` hoặc routing key/schema v2 nếu cần; công bố thời điểm hỗ trợ song song.
2. Tạo exchange/binding/queue mới theo owner và chính sách, tránh thay thuộc tính bất biến tại chỗ.
3. Triển khai consumer có thể đọc v2 trước khi bắt đầu phát v2; chuẩn bị dữ liệu bù nếu cần.
4. Trong thời gian chuyển tiếp, phát v1 và v2 có kiểm soát hoặc dùng bridge/định tuyến được kiểm thử, giữ **event ID** và đảm bảo side effect idempotent.
5. Giám sát backlog, returns, confirm failures, số bản tin được xử lý và tính toàn vẹn nghiệp vụ.
6. Chỉ ngừng v1 sau khi toàn bộ subscriber đã chuyển; sau đó thu hồi tài nguyên theo thủ tục có xác nhận từ các owner.

### Queue cần đổi loại hoặc tham số bất biến

Ví dụ Billing muốn chuyển từ queue classic sang quorum. Không redeclare `billing.order-created.v1.q` với cấu hình khác để mong broker tự đổi. Nên tạo queue mới, ví dụ `billing.order-created.v2.q`, bind phù hợp, triển khai consumer mới, quyết định cách drain queue cũ và chống xử lý trùng khi cả hai có thể nhận event tương đương.

**Dual queue trong giai đoạn chuyển đổi** có thể làm **cùng một sự kiện được xử lý hai lần** nếu ứng dụng chạy đồng thời trên cả hai queue. Đây là vấn đề nghiệp vụ, không được giải quyết chỉ bằng publisher confirms.

### Xóa tài nguyên khi dịch vụ dừng hoạt động

Khi Billing ngừng sử dụng sự kiện:

- Billing và vận hành kiểm tra queue depth, DLQ, trạng thái xử lý còn pending và yêu cầu retention/audit.
- Xác nhận không có consumer khác sử dụng queue hoặc binding mà Billing dự định gỡ.
- Thu hồi binding/queue thuộc Billing theo lịch và quyền đã thống nhất; tránh xóa trong quá trình rollback.
- Không xóa shared exchange chỉ vì Billing đã ngừng subscribe. Chủ sở hữu exchange phải kiểm tra tất cả subscriber.

**Lưu ý:** RabbitMQ thường không tự xóa durable queue chỉ vì process Spring Boot dừng hoặc bean `Queue` bị xóa khỏi code. Mất bean declaration không phải là thao tác `queue.delete`. Nếu muốn xóa, cần quy trình thu hồi có kiểm soát.

## 9. Tổ chức source và cấu hình để giảm coupling

Một cách chia source code:

```text
order-contracts/
  - Event schemas (OrderCreatedV1, OrderCancelledV1)
  - Exchange/routing key definitions; version policy
  - KHÔNG chứa @Configuration tự declare mọi queue

order-service/
  - Publisher / outbox
  - Tham chiếu contract shared exchange và routing keys

billing-service/
  - BillingTopology (Queue + Binding riêng)
  - BillingOrderListener / DLQ / retry policy

notification-service/
  - NotificationTopology (Queue + Binding riêng)
  - NotificationOrderListener / DLQ / retry policy

platform-infrastructure/
  - Vhost, users, permissions, policies, resource limits
  - Shared exchange provisioning (nếu platform là owner)
```

Một thư viện contract chỉ nên chia sẻ những **giá trị và schema cần giao tiếp**, không tự động import tất cả bean `TopicExchange`, `Queue` và `Binding` của mọi service. Nếu dùng một JAR chung với `@Configuration`, việc nâng JAR ở một ứng dụng có thể vô tình khai báo lại topology của ứng dụng khác.

Ở quy mô lớn, có thể định nghĩa exchange/routing keys qua metadata/schema được version hóa trong IaC và sinh constant, kết hợp kiểm tra contract tương thích trên CI. Bất kể cách triển khai nào, phải có **một nguồn sự thật rõ ràng** cho thuộc tính shared exchange; nếu có nhiều công cụ cùng provision thì cần thống nhất thứ tự, quyền và cách phát hiện drift.

### Quyết định platform-managed hay application-managed

| Mô hình | Ưu điểm | Đổi lại phải quản lý |
| --- | --- | --- |
| **Platform/IaC quản lý toàn bộ topology** | Quyền runtime hẹp, review và rollback tập trung | Mỗi queue/binding mới cần phối hợp pipeline hạ tầng, dễ chậm ra mắt consumer |
| **Platform quản lý exchange chung, consumer quản lý queue/binding riêng** | Giữ contract shared ổn định nhưng dịch vụ tự triển khai subscription | Phân quyền hai chiều cho `queue.bind`, thứ tự deploy và kiểm tra policy |
| **Mỗi service tự khai báo tất cả exchange, queue, binding** | Khởi tạo đơn giản ở demo/monolith nhỏ | Dễ xung đột thuộc tính, đòi quyền rộng, khó xác định owner và an toàn khi thay đổi |

Bài này dùng **mô hình thứ hai**. Đây là lựa chọn thường hợp lý cho event-driven microservices nhưng vẫn phụ thuộc tổ chức, yêu cầu bảo mật và mức độ tự động hóa hiện có.

## 10. Thực hành và cách kiểm chứng

Sử dụng **RabbitMQ lab** và ba ứng dụng độc lập (hoặc ba module có tài khoản/vhost phù hợp). Đặt exchange `commerce.order.events.v1` là topic durable, queue Billing và Notification durable như code ở trên.

**Bài 1 — Kiểm chứng định tuyến:** publish `order.created.v1` rồi `order.cancelled.v1`. Ghi lại số message vào từng queue. Kỳ vọng khi mỗi queue ban đầu rỗng và chưa có consumer: Billing nhận 1 message created, Notification nhận cả 2 message.

**Bài 2 — Kiểm chứng queue riêng:** chạy hai replica của Billing cùng nghe `billing.order-created.v1.q`. Gửi 10 message created khác ID. Quan sát cách 10 delivery được chia giữa hai replica (không cam kết chia đều tuyệt đối); Notification vẫn nhận message trong queue riêng.

**Bài 3 — Kiểm chứng độc lập:** tắt Notification, tiếp tục publish created. Nếu queue Notification vẫn durable và binding tồn tại, message vẫn có thể tích lũy trong queue Notification, độc lập với Billing; chú ý publisher confirms, message persistence và cấu hình bảo đảm dữ liệu khi kiểm thử restart.

**Bài 4 — Kiểm chứng quyền:** dùng tài khoản Billing chỉ có quyền tạo/bind/consume queue Billing và quyền cần để bind exchange chung. Thử khai báo một exchange chung mới bằng tài khoản đó. Kỳ vọng bị từ chối do thiếu `configure` exchange; việc bind queue Billing có thể vẫn thành công khi đủ quyền `write` queue và `read` exchange.

**Bài 5 — Kiểm chứng thứ tự deploy:** tạo binding Billing khi exchange chưa tồn tại trong broker lab; ghi nhận lỗi. Sau khi tạo shared exchange, kết nối lại hoặc kích hoạt lại declaration và kiểm tra queue/binding hoạt động.

**Bài 6 — Migration queue:** tạo queue Billing mới `billing.order-created.v2.q` rồi bind cùng routing key. Giải thích cách ngăn việc cập nhật hóa đơn hai lần nếu trong lúc chuyển đổi cả queue cũ và mới đều được xử lý.

### Ma trận kiểm thử nên lưu lại

| Sự kiện / tình huống | Billing queue | Notification queue | Điều cần xác minh |
| --- | --- | --- | --- |
| Publish `order.created.v1` | Có | Có | Hai dịch vụ nhận bản sao độc lập |
| Publish `order.cancelled.v1` | Không | Có | Topic pattern được áp dụng đúng |
| Tắt consumer Notification | Không ảnh hưởng Billing | Backlog có thể tăng | Độc lập lifecycle consumer |
| Billing redeclare exchange với tham số khác (cố ý trong lab) | Có thể fail channel | Không nên bị sửa tự động | Phát hiện vi phạm ownership |
| Billing có quyền bind nhưng không có quyền configure shared exchange | Bind nếu có đủ `read` trên exchange và `write` trên queue | Không liên quan | Quyền tách biệt theo thao tác |
| Xóa riêng binding Billing | Không nhận publish mới qua binding đó | Không đổi | Thay đổi subscriber không phá exchange |

Kiểm tra bằng RabbitMQ Management UI, `rabbitmqctl`/API hoặc consumer test; ghi nhận số message theo queue, binding key, publish return/confirm, log declaration và quyền truy cập. Không chỉ dựa vào log `RabbitTemplate.convertAndSend(...)` để khẳng định queue đã nhận message.

## 11. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Hai service thay phiên nhận message thay vì mỗi service đều nhận | Cùng nghe một queue | Mỗi service tự tạo queue và binding riêng; chỉ replica cùng service mới chia queue |
| Consumer không start được vì binding thất bại | Shared exchange chưa provision hoặc thiếu `read` exchange / `write` queue | Kiểm tra thứ tự deploy, vhost và permissions |
| Chỉ deploy consumer mới nhưng không nhận lịch sử | Exchange không phải kho event có replay | Cần outbox/event history/backfill hoặc thiết kế stream replay riêng |
| Một service redeclare exchange làm lỗi `PRECONDITION_FAILED` | Nhiều owner khai báo exchange khác kiểu/arguments | Một nguồn sự thật cho shared exchange; chỉ owner declare |
| Queue classic/quorum không chuyển được bằng restart app | Thuộc tính queue không thể đổi in-place | Tạo queue mới và migration có kiểm soát |
| Một lần event tạo hai hóa đơn trong giai đoạn migration | Hai queue cùng nhận và hai consumer cùng xử lý | Dùng idempotency key/unique constraint, điều phối chuyển đổi |
| Dịch vụ xóa bean `Queue` nhưng queue vẫn tồn tại | Không còn khai báo bean khác với gửi lệnh delete | Thu hồi queue theo quy trình có kiểm soát |
| Publisher nhận confirm ACK nhưng consumer không có message | Không có binding phù hợp, consumer queue chưa tồn tại, hoặc lỗi xử lý riêng | Theo dõi publisher returns/mandatory và bindings, kiểm tra consumer |
| Consumer giữ queue vĩnh viễn khi ngừng dịch vụ | Không có owner/lifecycle policy rõ ràng | Theo dõi owner, backlog, retention và decommission |
| Thư viện chung deploy kéo theo tất cả topology bean | Đóng gói cấu hình khai báo vào contract library | Chỉ chia sẻ schema/constant; bean khai báo nằm trong dịch vụ sở hữu |

## Câu hỏi tự kiểm tra

1. Trong mô hình Order/Billing/Notification, tại sao Billing và Notification cần hai queue khác nhau?
2. Ai nên sở hữu shared exchange? Có bắt buộc đó là đội platform không?
3. Chủ sở hữu binding nên là publisher hay consumer trong mô hình này? Vì sao?
4. Nếu Billing có quyền `read` exchange nhưng không có quyền `write` queue, nó có tạo binding được không?
5. Vì sao code Billing tạo `Binding` bằng tên exchange nhưng không cần tạo bean `TopicExchange`?
6. Điều gì xảy ra với message published trước khi có queue/binding của một consumer mới?
7. Vì sao durable exchange không đủ để tránh mất message chưa được định tuyến?
8. Khi đổi queue classic sang quorum, vì sao phải tạo queue mới và có kế hoạch xử lý duplicate?
9. Việc loại bean `Queue` khỏi Spring Boot code có đồng nghĩa broker xóa queue không?
10. Làm sao bạn thiết kế quy trình deprecate exchange v1 mà không ngắt đột ngột các subscriber?

## Tài liệu tham khảo

- [RabbitMQ — Exchanges, bindings và topic routing](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Access Control: quyền configure, write, read và queue.bind](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Queues: types, declarations và lifecycle](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — Configuring the Broker và RabbitAdmin](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring Boot — AMQP 0-9-1 và các starter theo giao thức](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
