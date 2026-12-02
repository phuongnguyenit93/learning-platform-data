# AcknowledgeMode NONE, AUTO, MANUAL và ý nghĩa của từng chế độ

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích **consumer acknowledgement** là gì và vì sao broker cần biết một delivery đã được xử lý.
2. Phân biệt ba giá trị `AcknowledgeMode.NONE`, `AUTO` và `MANUAL` của **Spring AMQP listener container**, đặc biệt tránh nhầm `AUTO` của Spring với `autoAck=true` của RabbitMQ Java Client.
3. Dùng `application.yml` và `@RabbitListener(ackMode = "...")` để chọn chế độ ACK cho từng consumer.
4. Xử lý thành công, exception, requeue và dead-letter đúng cách bằng `basicAck`, `basicNack`, `basicReject` hoặc container tự xử lý.
5. Thiết kế consumer an toàn với prefetch, retry, idempotency và quan sát trạng thái `messages_unacknowledged`.

Trong chương **Gửi nhận với Spring AMQP** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, chúng ta xây dựng luồng nhắn tin bất đồng bộ với RabbitMQ: producer gửi message qua exchange, routing key và binding; queue giữ message cho consumer Java/Spring. Sau khi queue đã giao message, một câu hỏi quan trọng xuất hiện: **khi nào RabbitMQ được phép coi message đó đã được xử lý?**

`AcknowledgeMode` là lựa chọn ở **phía consumer Spring AMQP** để trả lời câu hỏi ấy. Nó không thay thế publisher confirms, topology, retry hay dead-letter queue.

## 1. ACK và vòng đời một message

Với một queue AMQP 0-9-1 thông thường, broker giao delivery đến consumer. Nếu consumer dùng **manual acknowledgement ở mức giao thức**, message tạm thời thuộc nhóm `unacknowledged`. RabbitMQ chờ một trong các tín hiệu:

- `basic.ack`: consumer xác nhận đã xử lý; delivery được kết thúc và message có thể được loại khỏi queue.
- `basic.reject` hoặc `basic.nack` với `requeue=false`: từ chối, không đưa lại vào cùng queue; nếu có cấu hình dead-letter exchange (DLX), broker có thể chuyển message đến đó.
- `basic.reject` hoặc `basic.nack` với `requeue=true`: yêu cầu đưa lại vào queue để có thể được giao tiếp.
- Connection/channel bị đóng **trước khi ACK**: các delivery đang unacknowledged thông thường được broker đưa lại vào queue, nếu queue và message vẫn còn.

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"Exchange"}
    E --> Q[("Queue<br/>ready")]
    Q -->|delivery| U["Consumer<br/>unacknowledged"]
    U -->|basic.ack| OK["Xử lý hoàn tất"]
    U -->|basic.nack/reject<br/>requeue=true| Q
    U -->|basic.nack/reject<br/>requeue=false| DLX{"Dead-letter exchange<br/>nếu cấu hình"}
    DLX --> DQ[("DLQ")]
    U -->|mất channel/connection| Q
~~~

**Ngoại lệ quan trọng:** nếu consumer đăng ký ở chế độ `autoAck=true` của AMQP, RabbitMQ **coi delivery đã được xác nhận khi gửi cho consumer**, không đợi callback chạy xong. Lúc đó không còn trạng thái unacknowledged để sau lỗi có thể đưa trở lại.

Trong Spring AMQP, ba chế độ áp dụng cho `SimpleMessageListenerContainer` hoặc `DirectMessageListenerContainer`. `RabbitTemplate` dùng để publish **không có `AcknowledgeMode`**; publisher confirms là cơ chế khác.

## 2. Bảng so sánh NONE, AUTO, MANUAL

| Tiêu chí | `NONE` | `AUTO` | `MANUAL` |
| --- | --- | --- | --- |
| Ai chịu trách nhiệm ACK? | Broker tự coi message đã ACK khi giao | Spring listener container | Code listener |
| AMQP consumer `autoAck` | `true` | `false` | `false` |
| Có gửi `basic.ack` sau xử lý thành công? | Không | Container gửi, có thể theo lô tùy cấu hình | Listener phải gọi |
| Khi listener ném exception | Message đã được broker coi là xử lý; không tự đưa lại bằng consumer NACK | Container áp dụng chính sách exception/requeue/DLX | Listener thường phải chủ động xử lý ACK/NACK; một số lỗi trước listener vẫn do framework xử lý |
| Ảnh hưởng của `prefetch` | Không dùng cửa sổ unacked thông thường | Giới hạn unacked | Giới hạn unacked |
| Độ phức tạp ứng dụng | Thấp nhất | Thấp, phù hợp đa số trường hợp | Cao nhất, kiểm soát rõ từng delivery |
| Trường hợp phù hợp | Dữ liệu có thể bỏ lỡ, telemetry không quan trọng | Work queue/sự kiện nghiệp vụ xử lý đồng bộ, dùng error handler của Spring | Quy trình cần quyết định ACK sau một mốc nghiệp vụ, hoặc tích hợp xử lý bất đồng bộ đặc biệt |

### Bẫy tên gọi: `AUTO` của Spring không phải auto-ack của RabbitMQ

Đây là nhầm lẫn phổ biến nhất:

~~~text
Spring AcknowledgeMode.NONE   → AMQP basic.consume(autoAck=true)
Spring AcknowledgeMode.AUTO   → AMQP basic.consume(autoAck=false)
                                 container gọi ACK sau khi listener thành công
Spring AcknowledgeMode.MANUAL → AMQP basic.consume(autoAck=false)
                                 ứng dụng tự gọi ACK/NACK
~~~

`AUTO` là **container-managed acknowledgement**: “tự động” nghĩa là **Spring tự gửi ACK** sau khi xử lý xong. `NONE` mới tương ứng với “automatic acknowledgements” theo thuật ngữ RabbitMQ. Chế độ mặc định của các Spring listener container thông dụng là **`AUTO`**.

## 3. Chế độ NONE: broker không chờ xử lý thành công

Khi `AcknowledgeMode.NONE` được chọn, listener container đăng ký consumer với `autoAck=true`. RabbitMQ xem message đã được xác nhận ngay lúc delivery được gửi trên mạng; ứng dụng không phải và không được gọi `basicAck` cho delivery đó.

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant L as Spring @RabbitListener (NONE)
    Q->>L: basic.deliver (autoAck=true)
    Note over Q: Không còn chờ consumer ACK
    L->>L: Xử lý dữ liệu
    alt xử lý thành công
        L-->>L: Kết quả nghiệp vụ
    else exception hoặc process chết
        L-->>L: Có thể mất message; không tự redeliver vì lỗi xử lý
    end
~~~

Ưu điểm là giao thức đơn giản, không có unacked window cần quản lý. Nhưng nếu JVM crash sau khi broker gửi delivery mà trước khi ứng dụng ghi database, message có thể **mất** dưới góc nhìn nghiệp vụ.

**Không nên chọn `NONE`** cho thanh toán, đơn hàng hoặc tác vụ bắt buộc xử lý. Nó có thể phù hợp với một số thông báo/metrics mà bỏ lỡ dữ liệu riêng lẻ được chấp nhận. Trong chế độ này, `basicQos/prefetch` không có ý nghĩa điều tiết cửa sổ **chưa ACK** như hai chế độ còn lại; cần quản lý tốc độ tiếp nhận và bộ nhớ bằng các cơ chế khác.

Ngoài ra, `NONE` không tương thích với `channelTransacted=true`. Broker không thể dùng ACK trong một AMQP transaction khi consumer được khai báo auto-ack.

## 4. Chế độ AUTO: Spring container ACK khi listener thành công

Trong `AcknowledgeMode.AUTO`, broker chờ ACK nhưng **code nghiệp vụ không phải gọi `Channel.basicAck`**:

~~~java
@RabbitListener(queues = "orders.projection.q")
public void onOrderCreated(String orderId) {
    updateProjection(orderId);
    // Trả về bình thường: listener container tự ACK.
}
~~~

Container chỉ xác nhận message khi coi xử lý đã thành công; nếu listener ném exception, container dùng `defaultRequeueRejected`, loại exception và `ErrorHandler` để quyết định reject/requeue. Đây là default phù hợp cho nhiều ứng dụng xử lý một message bằng method đồng bộ.

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Spring Container (AUTO)
    participant B as Business Service
    Q->>C: Delivery (autoAck=false)
    C->>B: @RabbitListener(...)
    alt business thành công
        B-->>C: Return bình thường
        C->>Q: basic.ack
    else business lỗi
        B--xC: Exception
        C->>Q: basic.reject/nack (requeue theo policy)
    end
~~~

### 4.1. Exception ảnh hưởng tới ACK thế nào?

| Tình huống | Kết quả thường gặp trong AUTO |
| --- | --- |
| Listener trả về bình thường | Container ACK sau khi hoàn tất (hoặc gộp ACK theo thiết lập batching). |
| Listener ném exception, `defaultRequeueRejected=true` | Message thông thường được reject và **requeue**. |
| Listener ném exception, `defaultRequeueRejected=false` | Message bị reject **không requeue**; nếu queue có DLX thì có thể vào DLQ. |
| Listener ném `AmqpRejectAndDontRequeueException` | Yêu cầu không requeue, bất kể giá trị mặc định. |
| Listener ném `ImmediateRequeueAmqpException` | Yêu cầu requeue bất kể chính sách mặc định. |
| Exception nghiêm trọng khi convert/bind tham số trước khi vào listener | `ConditionalRejectingErrorHandler` mặc định có thể coi là fatal và reject không requeue để tránh vòng lặp vô hạn. |
| Listener tự bắt exception rồi chỉ log và return | Container thấy lời gọi thành công và **ACK**, dù nghiệp vụ thực tế chưa hoàn tất. |

**Hậu quả:** không viết như sau cho nghiệp vụ bắt buộc xử lý:

~~~java
@RabbitListener(queues = "orders.projection.q")
void wrong(String body) {
    try {
        saveToDatabase(body);
    } catch (Exception ex) {
        log.error("DB error", ex);
        // SAI: nuốt exception rồi return → container coi là thành công, ACK.
    }
}
~~~

Hãy cho exception đi tới container hoặc chủ động biểu diễn trạng thái thất bại theo quy trình xử lý. Khi cần retry, dùng retry interceptor có giới hạn, backoff và cơ chế DLQ/parking sau khi hết lượt; không để message lỗi quay về queue vô hạn với `defaultRequeueRejected=true`.

### 4.2. AUTO và công việc bất đồng bộ

Nếu listener khởi tạo `CompletableFuture`/worker thread rồi **trả về ngay**, Spring có thể ACK trước khi công việc thực sự hoàn tất nếu listener được triển khai như một method đồng bộ thông thường. Điều đó không phù hợp khi việc ghi DB hoặc gọi dịch vụ khác là điều kiện thành công.

Spring AMQP hỗ trợ các kiểu trả về bất đồng bộ được framework nhận diện và có cơ chế ACK khi task hoàn tất (tùy version); cấu hình container cần phù hợp, hoặc dùng `MANUAL` và ACK đúng khi tác vụ kết thúc. Không tự tạo `Thread` rồi kết luận AUTO sẽ đợi thread đó.

## 5. Chế độ MANUAL: listener quyết định ACK/NACK

`AcknowledgeMode.MANUAL` làm cho container **không tự ACK sau khi method trả về**. Listener phải có thông tin về `Channel` và `deliveryTag` để xác nhận delivery đã xử lý:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;

@RabbitListener(queues = "orders.payment.q", ackMode = "MANUAL")
public void onPayment(
        String payload,
        Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {

    processPayment(payload);
    channel.basicAck(tag, false); // chỉ ACK sau khi xử lý thành công
}
~~~

`deliveryTag` là định danh **theo channel**. `false` là tham số `multiple`: chỉ ACK delivery có tag đó. Dùng `multiple=true` sẽ xác nhận cả các delivery **đang chờ ACK** có tag nhỏ hơn hoặc bằng tag này trên cùng channel; không nên dùng khi các xử lý chạy chồng lấn, vì có thể ACK nhầm message chưa hoàn thành.

### 5.1. Ba lệnh thiết yếu

~~~java
// Hoàn tất một delivery:
channel.basicAck(tag, false);

// Từ chối, KHÔNG đưa lại vào cùng queue.
// Nếu queue có DLX phù hợp, broker dead-letter message.
channel.basicReject(tag, false);

// Từ chối và yêu cầu đưa lại vào queue để giao lại.
channel.basicNack(tag, false, true);

// NACK không requeue: thường dùng cho lỗi không thể xử lý.
channel.basicNack(tag, false, false);
~~~

| Lệnh | Tham số quyết định | Ý nghĩa |
| --- | --- | --- |
| `basicAck(tag, false)` | `multiple=false` | Xử lý xong delivery này. |
| `basicReject(tag, true)` | `requeue=true` | Từ chối một delivery và đưa lại vào queue. |
| `basicReject(tag, false)` | `requeue=false` | Từ chối một delivery, có thể chuyển DLX. |
| `basicNack(tag, false, true)` | `multiple=false`, `requeue=true` | Từ chối và cho phép giao lại một delivery. |
| `basicNack(tag, false, false)` | `multiple=false`, `requeue=false` | Từ chối không đưa lại vào queue. |
| `basicNack(tag, true, false)` | `multiple=true` | Từ chối **nhiều delivery** đang chờ trên cùng channel đến tag. |

**Quan trọng:** `basicAck` không phải transaction commit của DB. Nếu database commit thành công nhưng mạng mất trước khi broker nhận ACK, message có thể được giao lại trên connection mới. Thiết kế idempotency theo `eventId` hoặc khóa nghiệp vụ là cần thiết trong cả AUTO và MANUAL.

### 5.2. Nếu quên ACK trong MANUAL?

Trong điều kiện listener được gọi thành công nhưng **không gửi ACK/NACK**, RabbitMQ giữ delivery ở trạng thái `unacknowledged`. Khi tổng số unacked chạm giới hạn `prefetch` của consumer, broker tạm ngừng đẩy thêm message cho consumer đó. Nếu channel/connection đóng, các message chưa xác nhận thường được requeue và có thể giao lại.

Tuy nhiên, **không thể khẳng định mọi exception trong MANUAL đều luôn giữ unacked**. Các lỗi xảy ra **trước khi method được gọi** (ví dụ message conversion lỗi nghiêm trọng) có thể được Spring `ConditionalRejectingErrorHandler` reject không requeue ngay cả trong MANUAL. Điều này được kiểm soát một phần bởi cấu hình `rejectManual` của error handler. Cần quan sát lỗi thực tế thay vì mặc định MANUAL vô hiệu hóa mọi error handling của Spring.

### 5.3. Không ACK một tag hai lần

ACK/NACK cho delivery tag không tồn tại hoặc đã được xác nhận thường khiến broker đóng channel với lỗi `PRECONDITION_FAILED - unknown delivery tag`. Lỗi dễ xuất hiện khi:

- Listener đã gọi `basicAck` rồi `finally` lại gọi `basicNack` cho chính tag đó.
- Hai thread cùng ACK một delivery.
- Code giữ tag của channel cũ rồi ACK trên channel mới sau reconnect.
- Gọi `multiple=true` mà không chắc delivery nào đã hoàn tất.

Không chia sẻ `Channel` giữa các thread để gửi frame tùy ý. Với xử lý async, dùng cơ chế listener/async return được Spring hỗ trợ hoặc đồng bộ hóa thao tác trên đúng channel và quản lý vòng đời delivery kỹ lưỡng.

## 6. Ví dụ Spring Boot: ba chế độ ACK trên ba queue riêng

Để so sánh ba mode trong cùng ứng dụng, ta tạo **ba queue độc lập**. Dùng ba queue tránh việc nhiều consumer ở các chế độ khác nhau cạnh tranh cùng một queue và gây khó quan sát.

Ví dụ dùng **Spring Boot 3.x / Spring AMQP 3.x**, Java 17+, RabbitMQ AMQP 0-9-1 tại `localhost:5672`. Cần có dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

### 6.1. Cấu hình application.yml

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 1
        default-requeue-rejected: false
~~~

Ứng dụng dùng `AUTO` làm mặc định, nhưng từng `@RabbitListener` ở phần sau **ghi đè** bằng `ackMode="NONE"` hoặc `ackMode="MANUAL"`. Thiết lập `default-requeue-rejected=false` giúp bài lab không tạo vòng lặp requeue bất tận: lỗi trong AUTO được reject và đi đến DLQ nếu topology cấu hình đúng.

Trong production, sử dụng tài khoản riêng và secrets; `guest/guest` thường chỉ được phép đăng nhập từ loopback và chỉ nên dùng cho lab.

### 6.2. Khai báo topology

Tạo `AckTopology.java` trong package `com.example.acklab`:

~~~java
package com.example.acklab;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class AckTopology {

    static final String EXCHANGE = "ack.lab.exchange";
    static final String DLX = "ack.lab.dlx";
    static final String NONE_QUEUE = "ack.lab.none.q";
    static final String AUTO_QUEUE = "ack.lab.auto.q";
    static final String MANUAL_QUEUE = "ack.lab.manual.q";
    static final String AUTO_DLQ = "ack.lab.auto.dlq";
    static final String MANUAL_DLQ = "ack.lab.manual.dlq";

    @Bean
    Declarables ackTopology() {
        DirectExchange exchange = new DirectExchange(EXCHANGE, true, false);
        DirectExchange deadLetter = new DirectExchange(DLX, true, false);

        Queue none = QueueBuilder.durable(NONE_QUEUE).build();
        Queue auto = QueueBuilder.durable(AUTO_QUEUE)
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey("auto.failed")
            .build();
        Queue manual = QueueBuilder.durable(MANUAL_QUEUE)
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey("manual.failed")
            .build();
        Queue autoDlq = QueueBuilder.durable(AUTO_DLQ).build();
        Queue manualDlq = QueueBuilder.durable(MANUAL_DLQ).build();

        return new Declarables(
            exchange, deadLetter,
            none, auto, manual, autoDlq, manualDlq,
            BindingBuilder.bind(none).to(exchange).with("none"),
            BindingBuilder.bind(auto).to(exchange).with("auto"),
            BindingBuilder.bind(manual).to(exchange).with("manual"),
            BindingBuilder.bind(autoDlq).to(deadLetter).with("auto.failed"),
            BindingBuilder.bind(manualDlq).to(deadLetter).with("manual.failed")
        );
    }
}
~~~

Các queue ở đây là durable classic queue theo mặc định vhost phổ biến. Có thể dùng quorum queue trong ứng dụng thật khi cần replication/delivery-limit; đổi queue type trên một queue **đã tồn tại** phải được xử lý bằng migration phù hợp. Lưu ý DLX arguments khai báo trực tiếp trên queue thuận tiện cho lab, nhưng production có thể quản lý bằng **RabbitMQ policies** để dễ thay đổi mà không redeclare queue với arguments xung đột.

### 6.3. Listener minh họa cả ba mode

Tạo `AckConsumers.java`:

~~~java
package com.example.acklab;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class AckConsumers {

    // NONE tương ứng broker autoAck=true.
    @RabbitListener(queues = AckTopology.NONE_QUEUE, ackMode = "NONE")
    public void consumeNone(String body) {
        System.out.println("[NONE] Received: " + body);
        if (body.endsWith(":fail")) {
            throw new IllegalStateException("NONE demo failure");
        }
        // Không gọi basicAck; broker đã coi delivery là acknowledged.
    }

    // AUTO: Spring container quyết định ACK/NACK.
    @RabbitListener(queues = AckTopology.AUTO_QUEUE, ackMode = "AUTO")
    public void consumeAuto(String body) {
        System.out.println("[AUTO] Received: " + body);
        if (body.endsWith(":fail")) {
            // default-requeue-rejected=false -> reject không requeue,
            // RabbitMQ đưa vào ack.lab.auto.dlq nếu DLX hoạt động.
            throw new IllegalArgumentException("AUTO demo failure");
        }
        // Trả về thành công -> container ACK.
    }

    // MANUAL: ứng dụng phân loại outcome và tự quyết định.
    @RabbitListener(queues = AckTopology.MANUAL_QUEUE, ackMode = "MANUAL")
    public void consumeManual(
            String body,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {

        System.out.println("[MANUAL] Received: " + body);

        if (body.endsWith(":reject")) {
            // Lỗi không thể xử lý: không requeue, chuyển DLQ nếu có.
            channel.basicReject(deliveryTag, false);
            return;
        }

        // Trong lab, không gửi trường hợp :retry để tránh lặp liên tục.
        if (body.endsWith(":retry")) {
            // Minh họa yêu cầu giao lại: phải kiểm soát số lượt
            // retry ở production bằng cơ chế retry/delay/parking.
            channel.basicNack(deliveryTag, false, true);
            return;
        }

        // Thay bằng nghiệp vụ thật: validate, ghi DB, gọi service...
        System.out.println("[MANUAL] Processed: " + body);
        channel.basicAck(deliveryTag, false);
    }
}
~~~

Ví dụ MANUAL không bắt `IOException` từ `basicAck` rồi gửi tiếp `basicNack` cho cùng delivery: sau lỗi gửi ACK, trạng thái frame/connection có thể không rõ, và NACK lại trên tag cũ có thể gây lỗi channel. Logic thực tế phải quyết định ACK/NACK dựa trên **kết quả nghiệp vụ**, trước khi phát frame xác nhận.

### 6.4. Application và publisher gửi dữ liệu mẫu

Tạo `AckDemoApplication.java`:

~~~java
package com.example.acklab;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class AckDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(AckDemoApplication.class, args);
    }

    @Bean
    CommandLineRunner sampleMessages(RabbitTemplate template) {
        return args -> {
            template.convertAndSend(AckTopology.EXCHANGE, "none", "none:ok");
            template.convertAndSend(AckTopology.EXCHANGE, "none", "none:fail");

            template.convertAndSend(AckTopology.EXCHANGE, "auto", "auto:ok");
            template.convertAndSend(AckTopology.EXCHANGE, "auto", "auto:fail");

            template.convertAndSend(AckTopology.EXCHANGE, "manual", "manual:ok");
            template.convertAndSend(
                AckTopology.EXCHANGE, "manual", "manual:reject"
            );
        };
    }
}
~~~

Mỗi lần khởi động app, `CommandLineRunner` **gửi thêm sáu message mới**. Nếu lặp lại bài lab, nên dùng vhost test hoặc dọn dữ liệu lab có chủ đích trước khi so sánh số lượng message. Publisher ở ví dụ tối giản, chưa bật publisher confirms/mandatory returns: khi triển khai thật, cần bổ sung để biết broker đã tiếp nhận publish và routing có đúng hay không.

### 6.5. Kết quả mong đợi

Khi chạy ứng dụng trong vhost lab sạch:

| Message | ACK mode | Kết quả thường thấy |
| --- | --- | --- |
| `none:ok` | NONE | Handler chạy; broker không chờ ACK. |
| `none:fail` | NONE | Handler ném exception; broker đã coi message được ACK, không vào DLQ chỉ vì lỗi này. |
| `auto:ok` | AUTO | Handler trả về bình thường; container ACK. |
| `auto:fail` | AUTO | Handler ném exception; với cấu hình requeue=false, container reject và message vào `ack.lab.auto.dlq`. |
| `manual:ok` | MANUAL | Listener gọi `basicAck(tag, false)`. |
| `manual:reject` | MANUAL | Listener gọi `basicReject(tag, false)`; message vào `ack.lab.manual.dlq`. |

Tùy thời điểm khởi động, thứ tự xử lý và log có thể khác. Kết quả message ready/unacked có thể thay đổi nhanh; nên kiểm tra thêm số lượng trong DLQ và tắt publisher/consumer khi cần quan sát trạng thái tĩnh.

## 7. Prefetch, concurrency và ACK batching

Với AUTO và MANUAL, broker cấp một “cửa sổ” delivery chưa xác nhận. Ví dụ:

~~~text
prefetch = 3

Broker -> Consumer: message A (unacked=1)
Broker -> Consumer: message B (unacked=2)
Broker -> Consumer: message C (unacked=3)
Broker: tạm dừng delivery mới đến consumer này

Consumer -> Broker: basicAck(A)
Broker -> Consumer: message D (một slot được giải phóng)
~~~

Nếu chọn `MANUAL` mà quên ACK, số `messages_unacknowledged` có thể tăng tới prefetch rồi throughput của consumer giảm về 0. Với `AUTO`, container ACK theo sự kiện xử lý hoàn tất và có thể **gộp nhiều ACK** theo `batchSize` hoặc `messagesPerAck` (tùy loại listener container); không nhất thiết gửi một frame ngay sau từng method return.

| Tham số | Ảnh hưởng |
| --- | --- |
| `spring.rabbitmq.listener.simple.prefetch` | Số delivery chưa ACK cho mỗi consumer; điều chỉnh theo kích cỡ payload/tốc độ xử lý. |
| `spring.rabbitmq.listener.simple.concurrency` | Số consumer chạy song song; có thể tăng throughput nhưng ảnh hưởng thứ tự xử lý. |
| `batchSize` (Simple container) | Có thể gộp ACK/transaction theo số message hoặc kết hợp các chế độ batching. |
| `messagesPerAck` (Direct container) | Có thể ACK nhiều message sau khi đủ số lượng hoặc hết `ackTimeout`. |
| `basicAck(tag, true)` | ACK nhiều delivery trên **cùng channel** theo tag; chỉ an toàn khi tất cả delivery trong dải đã xử lý. |

**Không áp dụng prefetch như một hệ thống retry.** Prefetch giới hạn số delivery đang chờ xác nhận, không quyết định số lần xử lý lại. Bài toán retry cần backoff, giới hạn attempts, DLX/quorum delivery limit và idempotency.

Khi yêu cầu thứ tự rất chặt, cần cân nhắc `concurrency=1`, prefetch thấp và khả năng redelivery làm thay đổi thứ tự quan sát. Với nhiều consumer, thứ tự hoàn tất xử lý không nhất thiết giống thứ tự publish.

## 8. Chọn mode theo loại nghiệp vụ

### Trường hợp A: sự kiện đơn hàng cần cập nhật database

Chọn `AUTO` nếu method listener xử lý đồng bộ, báo lỗi rõ ràng khi giao dịch thất bại, có retry giới hạn/DLQ và idempotency. Lợi ích là không cần giữ tham chiếu `Channel` trong business code. Đảm bảo transaction của DB hoàn tất **trước khi listener return**; nếu async background thread tiếp tục xử lý sau return, AUTO có thể ACK quá sớm.

### Trường hợp B: xử lý có nhiều kết quả và cần chủ động ACK

Chọn `MANUAL` nếu phải phân biệt rõ trạng thái:

- Xử lý thành công → `basicAck(tag, false)`.
- Payload không hợp lệ, không thể sửa bằng retry → `basicReject(tag, false)`.
- Sự cố tạm thời → đưa vào **retry có backoff**, không `requeue=true` vô hạn ngay lập tức.

Với MANUAL, thiết kế nhánh xử lý sao cho **mỗi delivery có đúng một quyết định xác nhận cuối cùng**. Tránh để exception bị nuốt hoặc một path thiếu ACK.

### Trường hợp C: telemetry cho phép bỏ lỡ

`NONE` có thể giảm chi phí quản lý ACK khi việc mất một thông báo không quan trọng. Nhưng nếu telemetry vẫn phải được tổng hợp đầy đủ để kiểm toán/SLA, NONE không phù hợp. Không dùng nó chỉ với mục đích tăng tốc khi chưa đo được chi phí và rủi ro.

## 9. Lỗi, redelivery và idempotency

### 9.1. Requeue vô hạn

Nếu `AUTO` dùng `defaultRequeueRejected=true` (mặc định của container) và listener luôn ném exception, message có thể được giao lại liên tục. Tương tự, `MANUAL` gọi `basicNack(tag, false, true)` ngay mỗi lần gặp lỗi sẽ tạo hot loop, tăng CPU, log và load broker.

Thiết kế an toàn hơn:

1. Phân biệt lỗi **tạm thời** (dependency timeout, DB bị khóa) với lỗi **vĩnh viễn** (schema sai, validation fail).
2. Retry có giới hạn với exponential backoff và jitter, hoặc delay queue/policy thích hợp.
3. Khi hết lượt, chuyển DLQ/parking kèm metadata đủ để điều tra.
4. Nếu message được đưa trở lại, bảo đảm consumer xử lý **idempotent**, ví dụ kiểm tra `eventId` trong bảng xử lý có unique constraint.

### 9.2. Mất kết nối sau khi ghi database

~~~mermaid
sequenceDiagram
    participant Broker as RabbitMQ
    participant L as Spring Consumer (AUTO hoặc MANUAL)
    participant DB as Database
    Broker->>L: OrderPaid(eventId=evt-88)
    L->>DB: Commit thanh toán thành công
    DB-->>L: COMMIT OK
    Note over L,Broker: Mất TCP trước khi ACK tới broker
    Broker->>Broker: Requeue delivery chưa ACK
    Broker->>L: Redelivery eventId=evt-88
    L->>DB: Kiểm tra eventId đã xử lý
    DB-->>L: Đã tồn tại → không ghi trùng
    L->>Broker: ACK sau khi xác nhận trạng thái
~~~

ACK ở RabbitMQ và commit database là **hai hệ thống khác nhau**. Dù ở AUTO hay MANUAL, nếu DB commit thành công nhưng ACK thất lạc, broker có thể giao lại. Idempotency mới là cách đảm bảo tác động nghiệp vụ không bị lặp ngoài ý muốn; ACK mode một mình **không tạo exactly-once end-to-end**.

### 9.3. Khi nào MANUAL không phải lựa chọn tốt hơn?

MANUAL cho quyền kiểm soát, nhưng đi cùng nhiều trường hợp lỗi: ACK thiếu, ACK trùng, ACK sai channel, NACK loop và leak unacked. Nếu yêu cầu chỉ là “ACK sau khi method đồng bộ thành công”, AUTO đã làm điều đó. Chỉ nâng lên MANUAL khi logic thực sự cần quyền quyết định ở listener.

### 9.4. Publisher confirm không phải consumer ACK

Hai tín hiệu thường dùng cùng tên `basic.ack` nhưng khác phạm vi:

| Cơ chế | Ai phát tín hiệu? | Ý nghĩa |
| --- | --- | --- |
| Publisher confirms | RabbitMQ → publisher | Broker xác nhận lần publish theo điều kiện của queue đích. |
| Consumer acknowledgements | Consumer → RabbitMQ | Consumer kết thúc việc xử lý một delivery. |

Publisher ACK không đảm bảo consumer đã ghi database. Consumer ACK không thay cho việc publisher kiểm tra confirm/mandatory return. Các khâu reliability phải được thiết kế cùng nhau.

## 10. Quan sát và xử lý sự cố

### 10.1. Kiểm tra trên broker

Trên RabbitMQ Management UI, xem `Ready`, `Unacked`, `Consumers` và message rates của từng queue. Có thể dùng CLI trong vhost lab:

~~~bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

Diễn giải một số tình huống:

| Quan sát | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `messages_unacknowledged` đạt đúng prefetch và không tăng số đã xử lý | MANUAL thiếu ACK/NACK hoặc handler bị chặn lâu | Kiểm tra mọi nhánh return/exception, DB timeout và thread dump. |
| Queue NONE không có unacked nhưng handler báo lỗi | Broker đã coi message được ACK ngay lúc giao | Xem xét chuyển AUTO hoặc MANUAL nếu dữ liệu phải được xử lý. |
| AUTO lặp lại cùng một message và CPU tăng | `defaultRequeueRejected=true`, listener cứ ném exception | Giới hạn retry, chuyển DLQ, phân loại lỗi. |
| Message lỗi không tới DLQ | Chưa có DLX/binding hoặc reject lại requeue=true | Kiểm tra queue arguments, routing key và cờ `requeue`. |
| MANUAL báo `unknown delivery tag` | ACK/NACK trùng, sai tag/channel, hoặc ACK sau reconnect | Chỉ xác nhận một lần trên đúng channel. |
| Listener AUTO log “thành công” nhưng DB không có dữ liệu | Exception bị catch rồi return, hoặc async task chạy sau listener return | Buộc transaction hoàn tất trước return và lan truyền lỗi. |
| Message trùng sau broker reconnect | ACK thất lạc, message chưa xác nhận bị redeliver | Idempotent handler theo `eventId`; không dựa vào `redelivered` như nguồn sự thật tuyệt đối. |
| Startup lỗi khi NONE + transaction | `NONE` không tương thích với `channelTransacted=true` | Đổi ACK mode hoặc cấu hình transaction theo nhu cầu. |

### 10.2. Những chỉ số cần giám sát

- `messages_ready`, `messages_unacknowledged`, số consumer, throughput ACK và reject/nack.
- Tỷ lệ listener exception theo loại lỗi và số lần retry/redelivery.
- Số message trong DLQ, tuổi message cũ nhất, thời gian xử lý p95/p99.
- Số connection/channel shutdown, prefetch/concurrency hiện dùng.
- Business event ID/correlation ID để phân biệt **duplicate delivery** và **duplicate business effect**.

Không ghi body chứa dữ liệu nhạy cảm vào log sản xuất chỉ để theo dõi ACK; ưu tiên event ID, routing key, queue và mã lỗi.

## 11. Bài thực hành

1. Chạy ứng dụng ba queue ở phần 6 trên RabbitMQ lab và xem console khi xử lý sáu message mẫu.
2. Kiểm tra `ack.lab.auto.dlq` và `ack.lab.manual.dlq`: mỗi queue dự kiến có một message bị reject tương ứng. `none:fail` không được chuyển vào DLQ chỉ do listener ném exception trong mode NONE.
3. Đổi `default-requeue-rejected` từ `false` sang `true` **chỉ trong vhost test**, rồi gửi `auto:fail`. Quan sát khả năng message bị giao lại liên tục; sau khi đủ bằng chứng, dừng lab và hoàn nguyên cấu hình.
4. Tạm bỏ dòng `channel.basicAck(deliveryTag, false)` trong handler MANUAL ở một nhánh test riêng, gửi lần lượt hơn `prefetch=10` message `manual:ok`. Quan sát `messages_unacknowledged` tăng tới giới hạn và consumer không còn nhận thêm; hoàn tác code ngay sau thử nghiệm.
5. Đổi handler AUTO để bắt và bỏ qua exception, chạy thử trên môi trường test để chứng minh **return bình thường dẫn tới ACK**, dù mô phỏng nghiệp vụ chưa thành công.
6. Thử `basicNack(tag, false, false)` và `basicReject(tag, false)` với queue có DLX. Đối chiếu số message trong DLQ, tránh tạo vòng requeue vô hạn.
7. Mô phỏng crash sau DB commit nhưng trước ACK bằng bài test tích hợp, thêm khóa `eventId` để xử lý idempotent. Đánh giá khả năng redelivery và kết quả cuối cùng.

**Tiêu chí hoàn thành:** trả lời chính xác `NONE`, `AUTO`, `MANUAL` khác nhau về thời điểm xác nhận; sử dụng đúng `basicAck/basicNack/basicReject`; giải thích được hiệu ứng `defaultRequeueRejected` và các trường hợp duplicate hoặc mất message.

## 12. Tài liệu tham khảo

- [Spring AMQP – Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): định nghĩa `AcknowledgeMode.NONE/AUTO/MANUAL`, `prefetch`, `defaultRequeueRejected` và batching.
- [Spring AMQP – Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): dùng `@RabbitListener(ackMode="MANUAL")` và delivery tag.
- [Spring AMQP – Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): requeue, `AmqpRejectAndDontRequeueException`, `ImmediateRequeueAmqpException` và retry.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal conversion errors và `rejectManual`.
- [Spring AMQP – Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): cách kết hợp xử lý bất đồng bộ và ACK.
- [Spring Boot – Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): cấu hình `spring.rabbitmq.listener.simple.*`.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): cơ chế `basic.ack`, `basic.nack`, `basic.reject`, requeue, prefetch và phân biệt publisher/consumer confirms.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): điều kiện dead-letter và định tuyến sang DLQ.

> **Ghi nhớ:** Trong Spring AMQP, **NONE = broker auto-ack**, **AUTO = Spring ACK khi listener thành công**, **MANUAL = code listener tự ACK/NACK**. ACK đúng thời điểm giúp giảm mất message, còn retry có kiểm soát, DLQ và idempotency giúp hệ thống xử lý an toàn khi xảy ra lỗi.
