# Khai báo chủ động, khai báo thụ động và lỗi khác biệt thuộc tính

Trong RabbitMQ, **queue** là nơi tiếp nhận message được định tuyến từ **exchange** qua **binding**, sau đó giao cho consumer. Ứng dụng Java hoặc Spring AMQP thường cần kiểm tra hoặc khai báo queue trước khi publish/consume. Hai cách thao tác với queue dễ bị nhầm là **khai báo chủ động (active declaration)** và **khai báo thụ động (passive declaration)**. Sự nhầm lẫn này có thể khiến ứng dụng tự tạo tài nguyên ngoài ý muốn, hoặc liên tục gặp lỗi đóng AMQP channel khi queue đã tồn tại với thuộc tính khác.

Bài học nằm trong chương **Hàng đợi** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, phục vụ mục tiêu xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ. Ngoài cách khai báo queue, bài sẽ nối chủ đề này với routing, publisher confirms, consumer acknowledgements, retry/dead-letter, quorum queue, phân quyền và vận hành cluster.

Sau bài học, bạn có thể:

- Phân biệt `queue.declare` chủ động với `queue.declare(passive=true)` trong AMQP 0-9-1.
- Giải thích khi nào việc khai báo lại queue là hợp lệ, khi nào phát sinh `406 PRECONDITION_FAILED`.
- Nhận diện `404 NOT_FOUND` và `405 RESOURCE_LOCKED`, cũng như hậu quả đóng channel.
- Xác định các thuộc tính phải thống nhất giữa producer, consumer, Spring AMQP và hạ tầng.
- Thực hiện kiểm tra queue trong Java Client và Spring AMQP mà không thay đổi tài nguyên ngoài ý muốn.
- Lập kế hoạch thay đổi queue type/arguments an toàn khi hệ thống đang có message.

## 1. Queue và vai trò của thao tác khai báo

Trong AMQP 0-9-1, queue nằm trong **virtual host (vhost)**. Publisher không cần gửi thẳng vào queue: thông thường nó publish vào exchange với routing key; exchange áp dụng bindings để quyết định queue nào nhận message. Consumer đăng ký nhận từ queue bằng `basic.consume`.

```mermaid
flowchart LR
    P["Publisher / RabbitTemplate"] -->|"basic.publish"| E["Exchange"]
    E -->|"Binding + routing key"| Q["Queue"]
    Q -->|"basic.deliver"| C["Consumer / @RabbitListener"]
    ADMIN["Ứng dụng khởi tạo / vận hành"] -.->|"queue.declare hoặc passive check"| Q
```

**Khai báo queue** là thao tác với **topology**, khác với publish message. Nó không đồng nghĩa queue đã có binding đúng, consumer đã hoạt động, hay publisher confirm đã được bật. Cũng không đồng nghĩa queue đang có quorum, backlog bằng 0 hoặc dữ liệu đã bền vững trên đĩa.

Một queue được xác định bởi tên trong vhost, loại queue và các thuộc tính/arguments liên quan. Hai service cùng sử dụng tên `billing.orders` nhưng nối tới **hai vhost khác nhau** là đang truy cập hai tài nguyên logic khác nhau.

## 2. Khai báo chủ động (active queue declaration)

Khai báo chủ động là yêu cầu broker **tạo queue nếu chưa tồn tại**, hoặc **xác nhận tính tương đương** nếu queue đã tồn tại. Trong RabbitMQ Java Client, thao tác phổ biến là:

```java
AMQP.Queue.DeclareOk result = channel.queueDeclare(
    "billing.orders", // Tên queue
    true,             // durable
    false,            // exclusive
    false,            // autoDelete
    null              // optional arguments
);
```

Lời gọi trên tương ứng với `queue.declare` ở chế độ `passive=false` (mặc định trong API minh họa). Nếu khai báo hợp lệ, broker phản hồi `queue.declare-ok`. Client có thể đọc tên queue và các bộ đếm message/consumer tại thời điểm trả lời. Các bộ đếm chỉ là **ảnh chụp trạng thái**, có thể thay đổi ngay vì publisher và consumer chạy đồng thời.

### Khi queue chưa tồn tại

Nếu không có queue `billing.orders` trong vhost hiện tại và tài khoản có đủ quyền, broker tạo queue với các thuộc tính được yêu cầu. Điều này thích hợp cho **bước provisioning topology** hoặc ứng dụng được giao quyền sở hữu vòng đời tài nguyên.

### Khi queue đã tồn tại

Một yêu cầu khai báo chủ động với các thuộc tính tương đương thường hoàn tất thành công mà **không xóa queue, làm trống message hoặc tạo queue thứ hai**. Đây là tính chất giúp khai báo topology có thể lặp lại khi các thành phần khởi động lại.

Nhưng **idempotent không có nghĩa broker tùy ý chấp nhận mọi cấu hình**. Nếu một service khai báo `billing.orders` là durable còn service khác khai báo cùng tên là non-durable, RabbitMQ thường từ chối yêu cầu thứ hai bằng lỗi `406 PRECONDITION_FAILED` và đóng channel thực hiện lệnh.

```text
Lần 1: queue.declare(name=billing.orders, durable=true)
        → queue.declare-ok

Lần 2: queue.declare(name=billing.orders, durable=true)
        → queue.declare-ok

Lần 3: queue.declare(name=billing.orders, durable=false)
        → channel.close(406 PRECONDITION_FAILED)
```

Đặc biệt, **khai báo lại queue không phải cách sửa thuộc tính của queue đang tồn tại**. Muốn đổi những đặc tính bất biến, thường phải tạo queue mới và thực hiện migration có kiểm soát.

## 3. Khai báo thụ động (passive queue declaration)

Khai báo thụ động đặt `passive=true` và có mục đích **kiểm tra queue đã tồn tại**, thay vì yêu cầu tạo mới.

Trong RabbitMQ Java Client:

```java
AMQP.Queue.DeclareOk result =
        channel.queueDeclarePassive("billing.orders");

System.out.println("Queue: " + result.getQueue());
System.out.println("Messages at check time: " + result.getMessageCount());
System.out.println("Consumers at check time: " + result.getConsumerCount());
```

**Nếu queue tồn tại và caller được phép thao tác**, broker trả `queue.declare-ok`. **Nếu queue không tồn tại**, RabbitMQ thường trả lỗi `404 NOT_FOUND` và **đóng channel dùng để kiểm tra**. Lệnh passive **không tự tạo queue** khi thiếu.

Khai báo thụ động hữu ích cho:

- Consumer hoặc công cụ vận hành muốn **xác nhận queue bắt buộc đã được provision** bởi thành phần khác.
- Kiểm tra readiness của một dependency trước khi bắt đầu một luồng xử lý, khi chính sách vận hành không cho ứng dụng tự tạo tài nguyên.
- Chẩn đoán queue bị xóa hoặc nhầm vhost/tên queue mà không làm thay đổi topology.

### Kiểm tra được gì, không kiểm tra được gì?

Passive declaration xác nhận **sự tồn tại và khả năng thực hiện thao tác trong ngữ cảnh hiện tại**. Nó không xác nhận toàn bộ thuộc tính mong muốn như `durable`, `x-queue-type`, TTL hay giới hạn chiều dài, bởi lời gọi `queueDeclarePassive(name)` không cung cấp bộ thuộc tính để so sánh.

| Câu hỏi | Active `queueDeclare(...)` | Passive `queueDeclarePassive(name)` |
| --- | --- | --- |
| Queue chưa có, broker có thể tạo không? | **Có**, nếu hợp lệ và đủ quyền | **Không**; thường lỗi `404` |
| Queue đã có, broker có phản hồi thành công không? | Có nếu khai báo tương đương và được phép | Có nếu queue tồn tại và được phép |
| Có kiểm tra `durable/exclusive/autoDelete` mà caller yêu cầu không? | Có, theo các quy tắc equivalence của broker | **Không**; caller không gửi các thuộc tính đó |
| Có tạo binding tới exchange không? | Không | Không |
| Có đọc body message không? | Không | Không |
| Có cung cấp số message và consumer? | Có trong phản hồi declare-ok | Có trong phản hồi declare-ok |
| Khi broker từ chối, channel có thể bị đóng không? | Có, ví dụ `406` | Có, ví dụ `404` |

**Đừng dùng passive declaration làm bước “xác thực schema queue”**. Nếu cần kiểm tra queue type, durable hoặc arguments khi chuẩn bị triển khai, hãy đối chiếu topology qua công cụ quản trị/API phù hợp, definitions, policies và cấu hình đã được phê duyệt.

## 4. Các thuộc tính dễ gây lỗi khác biệt

Khi khai báo chủ động, các thuộc tính sau cần được thống nhất giữa các service và hạ tầng:

| Thuộc tính / argument | Ý nghĩa | Ví dụ sai khác có thể gây lỗi |
| --- | --- | --- |
| `durable` | Queue tồn tại qua broker restart theo ngữ nghĩa của loại queue | Bên A khai báo `true`, bên B khai báo `false` |
| `exclusive` | Queue dành cho connection sở hữu, có giới hạn truy cập/lifecycle riêng | Bên A khai báo queue exclusive, bên B thao tác từ connection khác |
| `autoDelete` | Queue có thể tự xóa sau khi consumer cuối rời đi, theo điều kiện của lifecycle | Bên A khai báo `true`, bên B khai báo `false` |
| `x-queue-type` | Loại queue như `classic` hoặc `quorum` | Một bên yêu cầu classic, bên kia yêu cầu quorum |
| `x-max-priority` | Cấu hình mức độ ưu tiên của queue loại phù hợp | Một bên khai báo priority queue, bên khác khai báo arguments không tương đương |
| `x-message-ttl` | Thời gian tồn tại tối đa của message trong queue, nếu được cấu hình và hỗ trợ | Có bên đặt TTL bằng client arguments, bên khác khai báo giá trị khác |
| `x-dead-letter-exchange` | Exchange xử lý dead-letter theo cấu hình queue | Các bên đưa ra giá trị khác hoặc thay bằng policy không nhất quán |
| `x-max-length` / `x-max-length-bytes` | Giới hạn backlog theo số message hoặc byte | Khai báo giá trị cố định trái với yêu cầu đã provision |

**Không phải mọi optional argument được xử lý giống nhau ở mọi phiên bản.** RabbitMQ hỗ trợ **policies** và **operator policies** cho nhiều giới hạn/hành vi queue; một số thuộc tính có thể được quản lý bởi policy mà không cần redeclare. Kiểm tra quy tắc tương đương cụ thể, mức ưu tiên giữa client-provided arguments và policy, cùng tài liệu của **phiên bản RabbitMQ đang dùng**.

### 4.1. Durable, persistent message và quorum queue là các khái niệm khác nhau

- `durable=true` nói về vòng đời khai báo của queue; nó **không tự bảo đảm từng message bền vững** trong classic queue.
- Với classic queue, tính bền vững của message còn liên quan đến `deliveryMode`, cơ chế lưu trữ và publisher confirms.
- **Quorum queue** là loại queue replicated dựa trên Raft, có tính chất durable và các yêu cầu cấu hình riêng; không thể biến một classic queue đang tồn tại thành quorum queue chỉ bằng cách khai báo lại cùng tên với `x-queue-type=quorum`.
- Một cluster có nhiều node **không** tự sao chép mọi classic queue lên toàn bộ node; quorum queue cần đa số thành viên hoạt động để tiếp tục các thao tác yêu cầu đồng thuận.

Ví dụ khai báo quorum queue mới:

```java
Map<String, Object> arguments = Map.of("x-queue-type", "quorum");
channel.queueDeclare("billing.quorum", true, false, false, arguments);
```

Đây là một queue **mới** với loại được yêu cầu. Không chạy trực tiếp với tên queue production đang tồn tại mà chưa đối chiếu loại và kế hoạch chuyển đổi. Một số triển khai có **default queue type** và cơ chế nới lỏng kiểm tra tương đương loại queue; vì vậy cần kiểm tra cách broker thực sự xử lý `x-queue-type` theo release/cấu hình, thay vì mặc định mọi trường hợp sai khác đều có cùng kết quả lỗi.

### 4.2. Exclusive và auto-delete không phải “tự dọn sạch mọi lúc”

**Exclusive queue** gắn với connection khai báo nó và bị giới hạn quyền truy cập từ các connection khác; khi connection sở hữu đóng, queue được dọn theo vòng đời tương ứng. Một connection khác cố thao tác với queue exclusive có thể gặp `405 RESOURCE_LOCKED`, không nhất thiết là `406`.

**Auto-delete queue** thường tự xóa sau khi đã có consumer và consumer cuối cùng biến mất, theo điều kiện loại queue/phiên bản; không đồng nghĩa queue chắc chắn bị xóa ngay khi được khai báo mà chưa ai consume. Với reply queue tạm thời, nên dùng queue không durable và phù hợp với lifecycle của connection/consumer.

RabbitMQ Java Client có API rút gọn để xin **server-named temporary queue**:

```java
AMQP.Queue.DeclareOk result = channel.queueDeclare();
String temporaryQueue = result.getQueue();
// Dùng tên broker cấp; đừng tự đoán tên hoặc dùng chung với queue nghiệp vụ.
```

Không dùng server-named/exclusive/auto-delete queue như một cơ chế lưu sự kiện kinh doanh cần tồn tại bền vững khi client offline. Với quorum queue, cần tuân thủ các ràng buộc về durable, non-exclusive và lifecycle của loại queue này.

## 5. Các lỗi điển hình và phạm vi ảnh hưởng

### `404 NOT_FOUND`: passive declare queue không tồn tại

```text
channel.queueDeclarePassive("billing.orders")
→ broker: channel.close(reply-code=404, reply-text=NOT_FOUND ...)
```

Nguyên nhân thường gặp: tên queue sai, vhost khác với dự kiến, topology chưa được deploy, queue tạm thời đã bị xóa, hoặc queue từng tồn tại nhưng đã bị xóa bởi quy trình khác. Không nên xử lý bằng cách **lặp passive declare trên channel đã đóng**; cần xác minh nguyên nhân, rồi kiểm tra lại bằng **channel mới**.

### `406 PRECONDITION_FAILED`: active declare không tương đương

```text
queue đang có:  name=billing.orders, durable=true, autoDelete=false
client yêu cầu: name=billing.orders, durable=false, autoDelete=false

broker: channel.close(
    reply-code=406,
    reply-text="PRECONDITION_FAILED - inequivalent arg 'durable' ...")
```

Đây là lỗi **hợp đồng topology**. Khởi động lại pod, mở channel mới hoặc tăng số lần retry chỉ tạo lại lỗi nếu code vẫn khai báo sai. Cách xử lý là **thống nhất cấu hình hoặc thực hiện migration**, không xóa queue đang có message để “làm hết lỗi” một cách vội vàng.

### `405 RESOURCE_LOCKED`: queue exclusive do connection khác sở hữu

```text
Connection A khai báo queue exclusive
Connection B cố truy cập/khai báo queue đó
→ broker có thể đóng channel B với 405 RESOURCE_LOCKED
```

Cần kiểm tra queue đang có owner nào, có phải queue tạm thời của một connection khác, và liệu thiết kế có đang dùng nhầm tên cố định cho exclusive queue hay không. Thay vì giành quyền sở hữu bằng cách xóa tài nguyên, hãy dùng queue riêng có lifecycle phù hợp.

### Vì sao đóng channel là chi tiết quan trọng?

AMQP 0-9-1 cho phép **nhiều channel logic chia sẻ một TCP connection**. Broker có thể đóng **channel phát lệnh lỗi** trong khi các channel khác vẫn hoạt động. Sau `channel.close`, channel cũ không dùng được cho declare/publish/ACK tiếp.

```mermaid
flowchart TB
    CONN["AMQP connection / TCP"] --> A["Channel A: queue.declare"]
    CONN --> B["Channel B: publish"]
    CONN --> C["Channel C: consumer"]
    ERR["404 / 406 / 405 theo tình huống"] -->|"channel.close"| A
    A --> CLOSED["A đã đóng; phải tạo channel mới"]
    B --> OK["B vẫn có thể hoạt động"]
    C --> OK
```

**Không nhầm với mất connection.** Nếu TCP connection bị đóng/đứt, mọi channel phụ thuộc connection đều không sử dụng được; cần reconnect và khôi phục consumer theo cơ chế của client/framework. Lỗi queue declaration chỉ là một trong nhiều nguyên nhân có thể làm channel đóng.

| Tình huống | Thường có phản ứng gì? | Cách khôi phục đúng |
| --- | --- | --- |
| Passive queue không tồn tại | `404` và đóng channel | Kiểm tra vhost/tên/provisioning; dùng channel mới |
| Active queue khác `durable` | `406` và đóng channel | Sửa code/config hoặc migration queue |
| Queue exclusive từ connection khác | `405` và đóng channel | Kiểm tra ownership/lifecycle; dùng queue riêng |
| Sai credentials hoặc không được vào vhost | Lỗi khi thiết lập connection | Sửa authentication, TLS, vhost access |
| Quyền `configure`/`read` không phù hợp với thao tác | Có thể bị từ chối ở cấp channel/connection tùy thao tác | Kiểm tra permission cụ thể và log broker |
| Broker resource alarm làm chặn publisher | `connection.blocked` / flow control | Xử lý tài nguyên; không mặc định là queue.declare lỗi |

**Mã lỗi và thông báo thực tế** có thể chịu ảnh hưởng của phiên bản RabbitMQ và giao thức/client. Khi chẩn đoán, đọc đầy đủ `reply-code`, `reply-text`, loại thao tác, vhost và thời điểm xảy ra lỗi; không suy nguyên nhân chỉ từ một dòng exception rút gọn.

## 6. Ví dụ Java Client: kiểm tra thụ động, rồi tái tạo lỗi một cách an toàn

Ví dụ dùng một queue tên ngẫu nhiên trên **môi trường thử nghiệm**, tránh đụng queue nghiệp vụ đang có. Nó minh họa khai báo chủ động thành công, khai báo không tương đương phát sinh `406` và passive kiểm tra queue vẫn tồn tại qua channel khác.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.util.UUID;

public class QueueDeclarationDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Cấu hình vhost, TLS và credential thích hợp.

        String queueName = "demo.queue-declare." + UUID.randomUUID();

        try (Connection connection = factory.newConnection()) {
            try (Channel setup = connection.createChannel()) {
                setup.queueDeclare(queueName, false, false, false, null);
                System.out.println("Created: " + queueName);
            }

            try {
                // Dùng channel riêng vì 406 sẽ đóng channel này.
                try (Channel conflicting = connection.createChannel()) {
                    conflicting.queueDeclare(queueName, true, false, false, null);
                }
            } catch (IOException expected) {
                System.out.println("Expected mismatch: " + expected.getMessage());
            }

            try {
                // Channel mới để xác nhận queue chưa bị xóa bởi lỗi 406.
                try (Channel probe = connection.createChannel()) {
                    AMQP.Queue.DeclareOk result =
                            probe.queueDeclarePassive(queueName);
                    System.out.println("Still exists: " + result.getQueue());
                }
            } finally {
                // Chủ động dọn queue DEMO đã tạo.
                try (Channel cleanup = connection.createChannel()) {
                    cleanup.queueDelete(queueName);
                }
            }
        }
    }
}
```

Trong ví dụ, `queueName` không cố định nên tránh va chạm với tài nguyên đang có. Với queue `durable=false` và `exclusive=false`, việc đóng channel setup **không tự xóa queue**. Nếu khai báo conflict tạo `406`, broker đóng **channel conflicting**, nhưng connection có thể vẫn mở để tạo `probe`. Đoạn `finally` xóa queue thử nghiệm; trong hệ thống production, tuyệt đối không sao chép logic xóa này sang queue có message thực.

### Passive kiểm tra queue không tồn tại

Nếu muốn mô phỏng `404`, cần dùng **channel riêng** và xử lý exception, rồi không dùng lại channel ấy:

```java
try (Channel probe = connection.createChannel()) {
    probe.queueDeclarePassive("demo.queue-definitely-missing");
} catch (IOException ex) {
    // Tình huống dự kiến khi queue không tồn tại.
    // Đọc reply-code/reply-text trong shutdown cause và log.
}

// Một lần kiểm tra tiếp theo cần channel khác nếu broker đã đóng probe.
```

Không dùng tên “chắc chắn không tồn tại” như một giả định production. Có thể một service khác đã tạo queue đó; nên tạo namespace thử nghiệm cô lập và dùng broker riêng khi làm lab.

## 7. Spring AMQP: khai báo tự động và xung đột giữa các service

Spring AMQP thường sử dụng các bean `Queue`, `Exchange`, `Binding` và `RabbitAdmin` để khai báo topology. Đây là tiện ích quan trọng, nhưng khi nhiều service cùng khai báo **một tên queue**, chúng phải thống nhất thuộc tính và chủ sở hữu.

### Khai báo queue chủ động bằng Spring

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopology {
    @Bean
    TopicExchange orderEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingOrders() {
        return QueueBuilder.durable("billing.orders").build();
    }

    @Bean
    Binding billingOrdersBinding(Queue billingOrders,
                                 TopicExchange orderEvents) {
        return BindingBuilder.bind(billingOrders)
                .to(orderEvents)
                .with("orders.created");
    }
}
```

Khi Spring có `RabbitAdmin` được cấu hình để tự khai báo các bean trên connection thích hợp, nó sẽ khai báo queue/exchange/binding với broker. Nếu queue `billing.orders` đã tồn tại là `durable=false`, việc ứng dụng tự khai báo bằng `QueueBuilder.durable(...)` có thể gây `406 PRECONDITION_FAILED` trong giai đoạn khởi tạo. **Chỉnh `missingQueuesFatal` hoặc retry không tự sửa queue attribute mismatch.**

Khi triển khai có nhiều service cùng chia sẻ topology, nên xác định một nơi sở hữu định nghĩa chính thức: triển khai bằng hạ tầng/definitions, module contract thống nhất, hoặc một dịch vụ chuyên trách provisioning. Publisher và consumer có thể kiểm tra/consume các queue đã provision thay vì mỗi bên tự đưa ra những thuộc tính khác nhau.

### Kiểm tra thụ động trong Spring AMQP

Khi muốn dùng RabbitTemplate để kiểm tra queue mà **không tự tạo**, có thể thực hiện operation trên channel:

```java
import com.rabbitmq.client.AMQP;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class QueueProbe {
    private final RabbitTemplate rabbitTemplate;

    public QueueProbe(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public AMQP.Queue.DeclareOk check(String queueName) {
        return rabbitTemplate.execute(channel ->
                channel.queueDeclarePassive(queueName));
    }
}
```

`RabbitTemplate.execute(...)` đưa callback vào channel do framework quản lý. Nếu broker đóng channel do queue không tồn tại, exception có thể được Spring chuyển thành một ngoại lệ AMQP tương ứng. Cần xử lý theo **phiên bản Spring** đang dùng, không bắt buộc nó là `IOException` trực tiếp như ở Java Client. Với Spring listener container, việc kiểm tra queue và quy trình tự khôi phục/redeclare có thể được container/RabbitAdmin thực hiện theo các cấu hình như kiểm tra missing queues, retry, auto-declare; **không giả định mọi lỗi passive đều có nghĩa dữ liệu queue đã mất vĩnh viễn**.

Trong các cấu hình kết nối có channel cache, **channel đã bị broker đóng không được tái sử dụng**. Channel mới chỉ giúp tiếp tục sau khi nguyên nhân đã giải quyết. Đặc biệt, người dùng không nên tự triển khai thêm automatic recovery của Java Client theo cách xung đột với cơ chế hồi phục của Spring.

### Spring AMQP và quorum queue

Với phiên bản Spring AMQP hỗ trợ builder phù hợp, queue mới có thể được khai báo với loại quorum:

```java
@Bean
Queue billingQuorumQueue() {
    return QueueBuilder.durable("billing.orders.v2")
            .quorum()
            .build();
}
```

Đây là ví dụ **tạo queue mới có tên khác**. Không sửa bean queue cũ sang `quorum()` và mong RabbitMQ đổi ngay loại của queue đang tồn tại. Hãy kiểm tra khả năng chịu lỗi, chi phí replication và yêu cầu quorum trên cluster trước khi chọn loại queue.

## 8. Khi nào nên dùng active, khi nào nên dùng passive?

| Kịch bản | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Bước bootstrap của một service **sở hữu queue** | Active | Tạo queue nếu thiếu và kiểm tra tương đương thuộc tính |
| Một ứng dụng chỉ **tiêu thụ queue do hạ tầng cấp** | Passive hoặc cơ chế kiểm tra tồn tại của framework | Tránh tự tạo queue với giá trị mặc định ngoài contract |
| Kiểm tra health/readiness | Passive với cơ chế xử lý lỗi an toàn | Biết queue tồn tại; kết hợp thêm kiểm tra type/permissions khi yêu cầu cao |
| Đổi loại classic sang quorum | Tạo queue mới và migration | Các thuộc tính quan trọng không nên đổi bằng redeclare |
| Đổi TTL/limit theo môi trường | Xem policy phù hợp | Tránh hard-code optional arguments xung đột giữa service |
| Mô hình RPC tạm thời với reply queue | Server-named/exclusive/auto-delete theo contract | Không chiếm tên queue nghiệp vụ và dễ quản lý lifecycle |

**Quy tắc vận hành:** active phù hợp khi ứng dụng có quyền sở hữu định nghĩa; passive phù hợp khi ứng dụng chỉ muốn dựa vào tài nguyên đã được provision. Nhưng passive chỉ là kiểm tra tồn tại. Nếu hệ thống yêu cầu kiểm soát chặt **type, durable, arguments, dead-letter, policy**, phải có cơ chế đối soát topology và kiểm thử triển khai tương ứng.

## 9. Runbook chẩn đoán lỗi `404`, `405`, `406`

### Bước 1 — Thu thập lỗi gốc và phạm vi đóng

Ghi nhận `reply-code`, `reply-text`, connection, channel, vhost, resource name, thao tác đang thực hiện và thời điểm xảy ra lỗi. Log thường chứa những cụm như `NOT_FOUND`, `inequivalent arg` hoặc `RESOURCE_LOCKED`. Phân biệt lỗi **channel-level** với mất TCP/TLS hoặc lỗi authentication khi connection chưa hoàn tất handshake.

### Bước 2 — Kiểm tra đúng vhost và trạng thái tài nguyên

Nếu có CLI và quyền trên broker:

```bash
# Danh sách queue cùng những thuộc tính thường cần kiểm tra.
rabbitmqctl list_queues -p / name durable auto_delete arguments policy consumers

# Chính sách quản lý TTL, giới hạn và dead-letter.
rabbitmqctl list_policies -p /

# Exchange/binding để đối chiếu routing sau khi queue khai báo thành công.
rabbitmqctl list_exchanges -p / name type
rabbitmqctl list_bindings -p / source_name destination_name routing_key

# Kiểm tra sức khỏe node/cluster khi lỗi xảy ra đồng thời với failover.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Tên cột và chi tiết CLI có thể khác nhau theo phiên bản RabbitMQ. Lệnh `list_queues` hiện thực cần quyền broker/CLI phù hợp và chỉ quan sát **queue có mặt trong phạm vi có thể truy cập**, không tự tạo queue thiếu. Kiểm tra queue type và số thành viên quorum bằng các công cụ hỗ trợ trên **đúng release**; đừng suy type từ việc queue có `durable=true`.

### Bước 3 — So sánh thuộc tính giữa ba nơi

Đặt cạnh nhau:

1. **Khai báo code:** Java `queueDeclare(...)`, Spring `QueueBuilder`, queue arguments.
2. **Broker hiện tại:** queue đang tồn tại, type, durable, auto-delete, optional arguments, policy đang áp dụng.
3. **Contract/hạ tầng mong muốn:** quyền sở hữu queue, vhost, cấu hình của mọi publisher/consumer, kế hoạch deploy.

Nếu có `406`, phân biệt **khác khai báo client** với **khác chính sách broker**. Nên quản lý những optional arguments có thể thay đổi bằng policy khi phù hợp thay vì nhiều service cùng gắn giá trị cố định trái nhau.

### Bước 4 — Sửa đúng nguyên nhân

- **`404`:** xác nhận có lỗi gõ tên, nhầm vhost, provisioning chưa hoàn tất hay queue tạm thời đã bị xóa. Tạo queue bằng quy trình sở hữu topology nếu đó thực sự là tài nguyên phải có.
- **`405`:** xem queue có `exclusive` không, connection nào sở hữu, và thiết kế consumer có dùng nhầm queue tạm thời của service khác không.
- **`406`:** thống nhất thuộc tính hoặc triển khai migration. Không “chữa” bằng cách mở liên tục channel mới trong vòng lặp.

### Bước 5 — Xác minh đường xử lý end-to-end

Khi queue đã được provision đúng, kiểm tra **exchange**, **binding**, **routing key**, trạng thái publisher confirm/return, số consumer, `messages_ready` và `messages_unacknowledged`. Queue tồn tại chưa chứng minh message đã được route vào queue; còn một queue không có message chưa chứng minh publish thất bại, vì consumer có thể đã ACK ngay.

## 10. Migration khi phải đổi thuộc tính hoặc loại queue

Ví dụ: hệ thống đang có classic queue `billing.orders`, muốn chuyển sang quorum queue để cải thiện khả năng chịu lỗi node. Đổi declaration hiện tại thành `x-queue-type=quorum` cho **cùng tên** không phải phương án migration an toàn.

Một quy trình triển khai điển hình:

1. **Kiểm kê:** snapshot định nghĩa queue hiện tại, policy, bindings, consumers, backlog, routing và quyền. Kiểm tra yêu cầu downtime và thứ tự xử lý.
2. **Tạo queue mới:** ví dụ `billing.orders.v2` với quorum type, durable, DLX, TTL và các arguments được phiên bản RabbitMQ hỗ trợ.
3. **Chuẩn bị consumer:** triển khai phiên bản hiểu cả message cũ/mới, có event ID ổn định và xử lý idempotent. Đo throughput, retry, consumer acknowledgements.
4. **Chuyển tuyến có chủ đích:** cập nhật bindings/publisher theo kế hoạch. Nếu cả hai queue cùng được bind vào một luồng publish, một event có thể xuất hiện ở **cả hai queue**; phải tính đến xử lý trùng hoặc điểm cắt rõ ràng.
5. **Xử lý backlog:** có kế hoạch drain, di chuyển message hoặc tiếp tục phục vụ queue cũ cho tới khi hết. Không xóa queue cũ khi còn message chưa xử lý hoặc chưa xác định kết quả.
6. **Giám sát và đối soát:** theo dõi publish confirm, returns khi unroutable, số message ready/unacked, consumer lag, DLQ, quorum health và kết quả nghiệp vụ.
7. **Hoàn tất/rollback:** chỉ bỏ queue/binding cũ sau khi xác minh không còn client phụ thuộc và dữ liệu đã được xử lý. Chuẩn bị phương án rollback **không giả định tự động đổi ngược queue type**.

### Vì sao cần idempotency khi migration?

Một publish đã vào queue cũ có thể được chuyển/republish sang queue mới; hoặc producer có thể retry khi mất connection trước khi nhận publisher confirm. Nếu consumer xử lý xong business transaction nhưng ACK chưa tới broker, message có thể được giao lại. Những tình huống đó có thể gây duplicate **ngay cả khi queue đã khai báo hoàn toàn đúng**.

Hãy truyền `eventId` ổn định, ghi nhận kết quả xử lý theo một transaction phù hợp và tách xử lý lỗi tạm thời (DB/KMS/API) khỏi lỗi message không hợp lệ. Dùng retry có giới hạn, backoff và dead-letter theo chính sách; quorum queue không tự bảo đảm exactly-once ở cấp nghiệp vụ.

## 11. Lỗi thường gặp trong hệ thống Java/Spring AMQP

| Biểu hiện | Nguyên nhân hay gặp | Hướng kiểm tra |
| --- | --- | --- |
| `PRECONDITION_FAILED - inequivalent arg 'durable'` | Hai service khai báo cùng queue khác `durable` | So sánh code, Spring bean và queue hiện hữu |
| `inequivalent arg 'x-queue-type'` hoặc type không như mong đợi | Có khác biệt giữa classic/quorum hoặc default queue type | Kiểm tra type hiện tại, policy/cấu hình, release, tạo queue mới nếu cần |
| `NOT_FOUND - no queue ...` ở passive | Sai vhost/tên hoặc queue chưa được provision | Kiểm tra connection factory, vhost, tên queue, deployment order |
| `RESOURCE_LOCKED` | Queue exclusive đang thuộc connection khác | Xem lifecycle và tên queue, tránh chia sẻ exclusive queue |
| Ứng dụng khởi động được nhưng consumer không nhận | Queue tồn tại nhưng binding/routing key không đúng hoặc consumer chưa chạy | Kiểm tra exchanges/bindings/consumers và listener status |
| App restart liên tục khi khai báo queue | Lỗi cấu hình topology cố định bị retry nhiều lần | Dừng vòng lặp, đọc exception đầu tiên, sửa contract |
| Consumer rời đi thì queue biến mất | Queue auto-delete/exclusive theo lifecycle | Chọn durable named queue nếu cần giữ backlog khi offline |
| Queue durable vẫn mất message khi sự cố | Nhầm lifecycle queue với độ bền message | Xem delivery mode, confirms, queue type, storage và cluster |
| Queue thụ động kiểm tra OK nhưng thiếu DLX | Passive chỉ xác nhận tồn tại | Đối chiếu arguments/policy và kiểm thử redelivery/DLQ |
| Cùng topology nhưng staging và production khác | Default queue type, policies hoặc phiên bản RabbitMQ khác | Ghi rõ version/contract, quản lý definitions và tests triển khai |

## 12. Bài tập thực hành và tự kiểm tra

**Tình huống A — Hai service cùng khai báo queue:** Billing Service khai báo `billing.orders` là durable, Payment Service khai báo cùng tên non-durable. Lỗi gì có thể xảy ra? Channel nào bị đóng? Vì sao đổi tên tạm hoặc restart pod không giải quyết ownership topology?

**Tình huống B — Passive kiểm tra queue thiếu:** Một health check gọi `queueDeclarePassive("billing.orders")` và nhận `404 NOT_FOUND`. Nó có tạo queue để service tiếp tục chạy không? Vì sao kiểm tra lại trên channel vừa bị đóng là không hợp lệ?

**Tình huống C — Cùng tên nhưng khác vhost:** Publisher dùng vhost `/production`, consumer dùng `/staging`, cả hai thấy queue `billing.orders`. Hai service có nhận chung message không? Làm sao tìm đúng vhost từ connection config?

**Tình huống D — Đổi loại queue:** Ops muốn thay classic queue sang quorum queue với cùng tên, trong khi vẫn còn backlog 50.000 messages. Vì sao redeclare không phải bước migration? Những biện pháp nào giảm mất/trùng message?

**Tình huống E — Không có lỗi declare nhưng dữ liệu không tới:** `queueDeclarePassive` thành công, `queueDeclare` tương đương cũng thành công, nhưng publisher gửi `orders.created` mà queue không tăng. Bạn cần kiểm tra các thành phần nào ngoài queue, và publisher nên xử lý `basic.return` ra sao?

**Tình huống F — Queue exclusive bị khóa:** Hai instance của cùng ứng dụng dùng một queue exclusive tên cố định. Instance đầu hoạt động, instance sau gặp `RESOURCE_LOCKED`. Bạn thay đổi thiết kế queue như thế nào nếu muốn cả hai instance cùng làm worker?

**Câu hỏi nhanh:**

1. Active queue declaration có thể tạo tài nguyên trong trường hợp nào?
2. Passive queue declaration có kiểm tra `durable`, `x-queue-type` và `x-dead-letter-exchange` như kỳ vọng không?
3. `404 NOT_FOUND`, `405 RESOURCE_LOCKED` và `406 PRECONDITION_FAILED` thường gợi ý ba nguyên nhân nào?
4. Vì sao channel đóng do `406` không đồng nghĩa toàn bộ AMQP connection đã mất?
5. Khi nào dùng queue/server-generated exclusive tạm thời? Khi nào cần durable named queue?
6. Sự khác nhau giữa queue durable, persistent message, publisher confirm và quorum replication là gì?
7. Trong Spring AMQP, Bean `Queue`, `RabbitAdmin` và listener container có vai trò gì khi khởi động/reconnect?
8. Những bước nào bắt buộc trước khi xóa queue cũ trong migration sang quorum?

## 13. Ghi nhớ

**Khai báo chủ động (`queue.declare` với `passive=false`) có thể tạo queue hoặc đối chiếu thuộc tính với queue đã tồn tại; khai báo thụ động (`passive=true`) chỉ xác nhận tài nguyên tồn tại và không tự tạo queue.** Khi active declaration khác các thuộc tính bắt buộc tương đương, RabbitMQ thường đóng channel bằng `406 PRECONDITION_FAILED`; passive declaration với queue không tồn tại thường dẫn đến `404 NOT_FOUND`; queue exclusive do connection khác sở hữu có thể dẫn đến `405 RESOURCE_LOCKED`. Không khắc phục các lỗi này bằng retry vô hạn hay xóa queue production một cách tùy tiện. Hãy thống nhất ownership topology, version, policy và contract của mọi service; tạo queue mới khi cần thay đổi đặc tính bất biến; rồi kiểm tra toàn bộ exchange, binding, routing, publisher confirm, consumer ACK, retry/dead-letter và khả năng chịu lỗi của queue để bảo vệ dữ liệu nghiệp vụ.
