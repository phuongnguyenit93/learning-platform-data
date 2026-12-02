# Tự động xác nhận và nguy cơ mất công việc khi ứng dụng dừng

Một ứng dụng nhận message từ RabbitMQ không có nghĩa đã **hoàn tất công việc** tương ứng. Consumer có thể mới nhận một lệnh tạo hóa đơn, đang đọc JSON, đang chờ database hoặc chưa kịp gọi dịch vụ thanh toán. Nếu ứng dụng bị dừng ngay lúc này, RabbitMQ cần biết có nên **giao lại** message cho một consumer khác hay không. Cơ chế **consumer acknowledgements (ACK)** quyết định phần lớn câu trả lời.

Trong AMQP 0-9-1, **tự động xác nhận** thường được gọi là **automatic acknowledgement / auto-ack mode**, tương ứng với tham số `autoAck=true` khi đăng ký consumer bằng RabbitMQ Java Client. Broker xem delivery đã hoàn tất ngay khi gửi nó đi, **không chờ ứng dụng xử lý xong và không chờ một `basic.ack` riêng**. Điều này nhanh và đơn giản, nhưng nếu consumer dừng sau khi message được broker xem là đã giao, công việc đó có thể **mất khỏi queue**, dù database chưa được cập nhật.

Bài học thuộc chương **Xác nhận xử lý** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Trọng tâm là hiểu chính xác thời điểm RabbitMQ xóa trách nhiệm giao message, so sánh auto-ack với manual ACK và chế độ AUTO của Spring AMQP, rồi liên hệ với exchange/routing, publisher confirm, retry, dead-letter, quorum queue, giới hạn tải và vận hành hệ thống.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác biệt giữa **message đã được broker giao**, **message đã được ứng dụng xử lý**, và **message đã được broker nhận ACK**.
- Phân biệt AMQP `autoAck=true` với `autoAck=false` và với `AcknowledgeMode.AUTO`/`NONE`/`MANUAL` trong Spring AMQP.
- Dự đoán kết quả khi consumer **crash**, bị kill, mất channel/connection hoặc ném exception ở từng chế độ.
- Chọn chế độ xác nhận phù hợp với yêu cầu mất dữ liệu, độ trùng lặp, throughput và back-pressure.
- Viết code Java Client/Spring AMQP, cấu hình prefetch, xử lý redelivery và thiết kế consumer idempotent.
- Quan sát queue metrics, kiểm thử lỗi an toàn và khắc phục vòng lặp retry/poison message.

## 2. Đặt ACK vào đúng đường đi của một message

Publisher gửi `basic.publish` đến **exchange** với routing key, body và properties. Exchange dựa vào bindings để route message tới một hoặc nhiều queue. Consumer đăng ký đọc **queue**, và RabbitMQ giao delivery qua `basic.deliver`. Từ đây mới xuất hiện câu hỏi: **khi nào message được coi là đã xử lý xong ở phía queue?**

```mermaid
flowchart LR
    P["Order Service / publisher"] -->|"basic.publish"| E["orders.events / topic"]
    E -->|"binding orders.created"| Q["billing.orders / queue"]
    Q -->|"basic.deliver"| C["Billing consumer"]
    C -->|"Xử lý hóa đơn / DB"| DB[("Billing DB")]
    C -.->|"basic.ack khi manual"| Q
    P -.->|"publisher confirm từ broker"| E
```

Trong sơ đồ có **hai loại xác nhận độc lập**:

1. **Publisher confirm:** broker phản hồi cho publisher về lần publish theo cơ chế confirm, **không bảo đảm consumer đã xử lý xong**.
2. **Consumer acknowledgement:** consumer/container xác nhận với broker rằng delivery trên queue/channel tương ứng đã hoàn tất theo chính sách xử lý.

Hai tín hiệu không thay thế nhau. `deliveryMode=2` và durable/quorum queue có thể giúp message tồn tại khi chưa được xử lý, nhưng **không cứu được một công việc mà broker đã xem là được giao xong bằng auto-ack**.

### Một message có thể nằm ở những trạng thái nào?

| Trạng thái quan sát | Với manual acknowledgement | Với AMQP auto-ack |
| --- | --- | --- |
| `messages_ready` | Message đang chờ được giao | Message đang chờ được giao |
| Delivery được gửi tới consumer | Chuyển sang `unacknowledged` khi đang chờ ACK/NACK | Broker coi như đã giao xong; không giữ delivery ở `unacknowledged` để chờ |
| Ứng dụng đang xử lý DB | Message thường vẫn chưa ACK | Broker đã không còn chờ ứng dụng xác nhận |
| Connection mất trước khi xử lý xong | Delivery chưa ACK có thể được requeue/redeliver | Không có delivery chưa ACK để broker tự giao lại |
| Ứng dụng xử lý xong | Gửi `basic.ack` để broker giải phóng trách nhiệm delivery | Không gửi ACK riêng; broker đã giải phóng trách nhiệm từ trước |

Các trạng thái phụ thuộc queue type, TTL, policy và điều kiện hệ thống. Với manual ACK, requeue không có nghĩa mọi message chắc chắn tồn tại mãi: non-durable queue, TTL, delivery limit, queue bị xóa hoặc mất quorum vẫn ảnh hưởng khả năng tiếp tục xử lý.

## 3. AMQP auto-ack hoạt động như thế nào?

Trong RabbitMQ Java Client, lời gọi:

```java
channel.basicConsume("billing.orders", true, deliverCallback, cancelCallback);
```

đặt `autoAck=true`. Broker giao message mà không đòi hỏi một `basic.ack` sau đó. RabbitMQ coi delivery là hoàn tất **khi đã gửi delivery cho consumer ở mức giao thức**, chứ không chờ callback Java return hoặc transaction database commit.

### Dòng thời gian gây mất công việc

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant N as AMQP connection
    participant C as Billing consumer
    participant DB as Billing database
    Q->>N: basic.deliver(M1) với autoAck=true
    Note over Q: M1 không còn chờ consumer ACK
    N->>C: Delivery đến callback
    C->>C: Parse JSON, bắt đầu tạo hóa đơn
    Note over C: Process crash / kill / mất điện
    C--xDB: Chưa commit hóa đơn
    Note over Q,DB: Broker không tự redeliver M1 từ queue
```

Điều nguy hiểm là **khoảng trống giữa “đã được giao” và “đã commit nghiệp vụ”**. Trong khoảng đó, nếu tiến trình chết, không có một delivery `unacknowledged` nào để RabbitMQ khôi phục. Ngay cả khi message được publish persistent và queue durable, broker đã kết thúc trách nhiệm giao delivery từ trước.

Vì vậy, trong kịch bản này hệ thống có thể quan sát:

- Publisher **đã nhận confirm ACK** vì publish được broker chấp nhận.
- `messages_ready=0` và `messages_unacknowledged=0` trên queue.
- Consumer **chưa tạo hóa đơn** trong DB.
- **Không có redelivery tự động** cho M1 chỉ vì process crash sau auto-ack.

**Đếm queue bằng 0 không chứng minh công việc đã hoàn thành.** Đây là sai lầm vận hành phổ biến khi dùng auto-ack.

### Tại sao chế độ này tồn tại?

Auto-ack cắt giảm việc trao đổi các ACK frame và công việc theo dõi message chưa ACK; có thể phù hợp với **dữ liệu có thể mất**, ví dụ một số sự kiện telemetry không quan trọng hoặc tín hiệu theo thời gian thực mà hệ thống không yêu cầu xử lý bù. Tuy nhiên, mode này làm tăng nguy cơ quá tải consumer khi broker gửi liên tục mà không có cơ chế giới hạn từ các ACK chưa nhận.

**Không dùng auto-ack cho công việc bắt buộc hoàn tất**, chẳng hạn thanh toán, tạo hóa đơn, cập nhật tồn kho, email giao dịch không có cơ chế bù, hoặc event quan trọng phải được xử lý khi service phục hồi.

## 4. Manual acknowledgement bảo vệ khoảng trống đó ra sao?

Với `autoAck=false`, RabbitMQ giao message nhưng **giữ delivery trong trạng thái chưa xác nhận** cho đến khi consumer gửi `basic.ack`, `basic.nack` hoặc `basic.reject`, hoặc đến khi channel/connection không còn tồn tại.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Billing consumer A
    participant DB as Billing database
    participant B as Billing consumer B
    Q->>C: basic.deliver(M1, autoAck=false)
    Note over Q: M1 = unacknowledged
    C->>DB: Bắt đầu giao dịch
    Note over C: Process A crash trước commit và trước ACK
    Q--xC: Connection A đóng/mất
    Note over Q: M1 chưa ACK -> có thể được requeue
    Q->>B: Redeliver M1
    B->>DB: Xử lý/commit M1
    DB-->>B: COMMIT OK
    B-->>Q: basic.ack(M1 delivery tag của channel B)
```

Khi connection/channel bị đóng mà còn delivery chưa ACK, RabbitMQ có thể **requeue** message, rồi giao lại cho consumer khác hoặc cho consumer cũ sau khi reconnect. Cơ chế này giúp phục hồi công việc chưa được xác nhận.

Nhưng nếu consumer A **đã commit DB thành công** rồi crash **trước khi ACK tới broker**, M1 vẫn có thể redeliver đến B. Do đó manual ACK đem lại nền tảng cho **at-least-once delivery trong điều kiện queue được bảo vệ phù hợp**, nhưng **không tự đảm bảo exactly-once side effect**. Consumer vẫn cần **idempotency**.

### Hai khoảng thời gian rủi ro đối lập

| Thời điểm lỗi | AMQP auto-ack | Manual ACK sau commit |
| --- | --- | --- |
| Trước khi delivery đến ứng dụng | Broker có thể đã coi là giao xong → có nguy cơ mất công việc | Chưa ACK → có thể giao lại |
| Đang parse payload hoặc xử lý DB | Có nguy cơ mất công việc | Chưa ACK → có thể giao lại |
| DB đã commit nhưng chưa kịp ACK | Broker đã coi là giao xong; không cần ACK | Có thể redelivery → **nguy cơ trùng nghiệp vụ** |
| Broker đã ghi nhận ACK | Không có ACK riêng | Message được broker coi là hoàn tất trên queue tương ứng |
| Publisher retry cùng event | Có thể nhận message mới trùng (do publish lại) | Cũng có thể nhận trùng; cần idempotency |

Không nên mô tả auto-ack như “exactly-once vì message không redeliver”: nó có thể **làm mất công việc**, và duplicate từ **publisher retry/republish hoặc luồng khác** vẫn có thể xảy ra.

## 5. Spring AMQP: `AUTO` không phải AMQP auto-ack

Tên chế độ trong Spring rất dễ gây hiểu nhầm. Spring AMQP sử dụng `AcknowledgeMode` với những giá trị như `NONE`, `AUTO` và `MANUAL`. **`AcknowledgeMode.AUTO` của Spring thường dùng AMQP manual acknowledgements ở tầng broker**, nhưng chính listener container gửi ACK thay cho code nghiệp vụ khi listener hoàn tất.

| Chế độ ở ứng dụng | Cách tương tác với broker | Lúc nào broker coi delivery đã hoàn tất? | Mức rủi ro khi listener crash |
| --- | --- | --- | --- |
| RabbitMQ Java Client `basicConsume(..., true, ...)` | AMQP automatic ACK / no explicit `basic.ack` | Khi broker gửi delivery, không chờ callback hoàn tất | **Có thể mất công việc** |
| Spring `AcknowledgeMode.NONE` | Dùng AMQP auto-ack/no-ack | Khi broker gửi delivery, không chờ method return | **Có thể mất công việc** |
| Spring `AcknowledgeMode.AUTO` | Container ACK/NACK theo kết quả listener | Thường ACK sau method hoàn tất thành công; khi lỗi xử lý theo container/error handler | Delivery chưa ACK thường có thể được giao lại khi channel mất |
| Spring `AcknowledgeMode.MANUAL` | Code listener gửi `basicAck/basicNack` | Sau khi broker nhận ACK do code gửi | Tùy thời điểm ACK và xử lý exception |
| RabbitMQ Java Client `basicConsume(..., false, ...)` | AMQP manual ACK | Sau khi broker nhận ACK/NACK đúng channel | Có cơ chế redelivery khi chưa ACK |

**Ghi nhớ ngắn:**

```text
Java Client basicConsume(autoAck=true)  ≈ Spring acknowledge-mode=NONE
Java Client basicConsume(autoAck=false) ≈ Spring AUTO hoặc MANUAL ở tầng broker

Spring AUTO   = container chịu trách nhiệm ACK sau khi listener xử lý.
Spring MANUAL = ứng dụng chịu trách nhiệm gọi basicAck/basicNack.
```

Hành vi khi listener ném exception trong Spring `AUTO` phụ thuộc phiên bản, error handler, `defaultRequeueRejected`, loại exception và cấu hình retry. Không nên suy rằng “AUTO luôn retry ba lần” hoặc “AUTO luôn đưa lỗi vào DLQ”: retry/DLX là những cơ chế phải thiết kế riêng.

### Cấu hình Spring Boot tương ứng

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

Đây là ví dụ cho **SimpleRabbitListenerContainerFactory** trong các cấu hình Spring Boot phổ biến; tên thuộc tính và cơ chế có thể khác khi dùng Direct Listener Container hoặc Spring AMQP release khác. `acknowledge-mode: auto` ở đây **không** có nghĩa broker được phép xóa message ngay lúc giao trước khi method return. Nếu đổi thành `none`, mới tương ứng AMQP no-ack và phát sinh khoảng trống mất công việc đã phân tích.

## 6. Java Client: thử nghiệm chứng minh mất message với auto-ack

Ví dụ dưới đây dành cho **broker/vhost thử nghiệm**. Nó tạo queue có tên lab, gửi một message thử, rồi chạy consumer nhận theo `autoAck=true`. Trong callback, ta cố ý chờ để tạo cơ hội quan sát việc process bị dừng giữa lúc “đang xử lý”.

### 6.1. Tạo queue và publish message synthetic

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class AckLabPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(
                    "ack.lab.jobs", true, false, false, null);

            String json = "{\"eventId\":\"lab-001\","
                    + "\"task\":\"write-synthetic-invoice\"}";

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId("lab-001")
                    .build();

            channel.confirmSelect();
            channel.basicPublish(
                    "",             // Default exchange
                    "ack.lab.jobs",  // Routing key bằng tên queue
                    false,          // Lab: không kiểm tra mandatory returns
                    props,
                    json.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000L);
        }
    }
}
```

Publisher demo dùng `basic.publish` tới default exchange. Để tránh nhầm kết quả routing, queue đã được khai báo trước; với production nên cấu hình `mandatory=true` và xử lý returned messages. Publisher confirm ACK **không** chứng minh người xử lý invoice đã làm xong.

### 6.2. Consumer không an toàn — AMQP `autoAck=true`

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class AutoAckUnsafeWorker {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            DeliverCallback callback = (consumerTag, delivery) -> {
                String payload = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);
                System.out.println("RECEIVED (not processed yet): " + payload);
                try {
                    // Giả lập công việc tốn thời gian.
                    Thread.sleep(10_000L);
                    System.out.println("SIMULATED WORK DONE");
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    System.out.println("Interrupted before finishing");
                }
                // KHÔNG basicAck: broker đã coi delivery là hoàn tất.
            };

            channel.basicConsume(
                    "ack.lab.jobs",
                    true,            // autoAck=true: NO-ACK MODE
                    callback,
                    consumerTag -> {});

            new CountDownLatch(1).await(); // Giữ lab worker hoạt động.
        }
    }
}
```

**Thí nghiệm có kiểm soát:**

1. Trên vhost lab, chạy `AckLabPublisher` để queue có một message synthetic.
2. Chạy `AutoAckUnsafeWorker` và chờ dòng `RECEIVED`.
3. Khi worker đang `sleep`, dừng **process lab** trước khi nó in `SIMULATED WORK DONE`.
4. Kiểm tra số message trong queue, sau đó khởi động worker trở lại.
5. Message đã được broker xem là giao xong ở chế độ auto-ack nên **không tự xuất hiện lại** chỉ vì process bị dừng; nếu muốn tái hiện lại, cần publish một message thử mới.

Chỉ thực hành với dữ liệu synthetic. **Không kill consumer production** hoặc dùng queue thật có giao dịch nhạy cảm để “chứng minh” lỗi.

### 6.3. Consumer có manual ACK sau xử lý

Đổi worker sang `autoAck=false` và ACK **sau** thời gian xử lý giả lập:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class ManualAckLabWorker {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(1); // Giới hạn một delivery chưa ACK.

            DeliverCallback callback = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String text = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);
                System.out.println("RECEIVED, still unacked: " + text);

                try {
                    Thread.sleep(10_000L); // Mô phỏng xử lý/commit.
                    System.out.println("SIMULATED WORK DONE");
                    channel.basicAck(tag, false);  // ACK sau xử lý.
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    // Demo: không ACK; channel/connection được đóng khi thoát.
                    // Với production, phân loại lỗi và NACK/DLX có kiểm soát.
                }
            };

            channel.basicConsume(
                    "ack.lab.jobs", false, callback, consumerTag -> {});
            new CountDownLatch(1).await();
        }
    }
}
```

Để so sánh hai chế độ, **publish message synthetic mới** sau mỗi lần chạy lab. Khi process manual ACK bị dừng trước khi broker ghi nhận ACK, message còn `unacknowledged` cho đến khi broker nhận biết channel/connection đã đóng, rồi **có thể** được giao lại. Độ trễ phát hiện mất connection tùy mạng, TCP và heartbeat.

Mã lab **chưa thao tác với DB**, nên chữ “work done” chỉ là điểm giả lập. Production phải dùng transaction hoặc cơ chế nghiệp vụ bảo đảm dữ liệu được commit bền vững trước khi gửi ACK. Chỉ một thread/callback đang dùng channel trong ví dụ; không chia sẻ một `Channel` để ACK từ những thread không được phối hợp.

## 7. Spring AMQP: ví dụ nguy hiểm và cách sửa

### 7.1. Listener no-ack: `ackMode="NONE"`

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RiskyInvoiceListener {
    private final InvoiceService invoiceService;

    public RiskyInvoiceListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(queues = "billing.orders", ackMode = "NONE")
    public void receive(String json) {
        // Khi method này chạy, broker không còn chờ explicit ACK.
        invoiceService.createInvoice(json);
    }
}
```

Đây là cấu hình **không phù hợp cho nghiệp vụ tạo hóa đơn phải hoàn tất** nếu không có cơ chế phục hồi độc lập: broker đã coi message là giao xong, dù `createInvoice` có thể lỗi, process crash hoặc DB timeout. Bắt exception và log lại trong listener **không khiến broker tự requeue** một delivery đã được auto-ack.

### 7.2. Dùng Spring `AUTO` khi container có thể quản lý kết quả

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceListener {
    private final InvoiceService invoiceService;

    public InvoiceListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(queues = "billing.orders", ackMode = "AUTO")
    public void receive(String json) {
        // Phải kiểm tra schema và thực hiện nghiệp vụ idempotent.
        // Phương thức này chỉ return sau khi transaction đã hoàn tất.
        invoiceService.createInvoiceIdempotently(json);
        // Khi method thành công, container thường gửi basic.ack.
    }
}
```

Ở đây `InvoiceService` là thành phần nghiệp vụ **do ứng dụng tự triển khai**. Listener không nên nuốt mọi exception rồi return bình thường: nếu transaction thất bại nhưng code lại return thành công, container có thể gửi ACK và message mất khỏi queue dù công việc chưa hoàn thành.

**Khi listener ném exception**, Spring container/error handler quyết định NACK/requeue/reject theo cấu hình. Đừng để exception cố định như schema sai bị requeue vô hạn; cần phân loại với `AmqpRejectAndDontRequeueException` hoặc chính sách retry/DLX tương ứng.

### 7.3. Khi nào cần `MANUAL`?

Chọn Spring `MANUAL` khi ứng dụng cần tự quyết định thời điểm ACK hoặc NACK, ví dụ xử lý nhiều bước, một số luồng bất đồng bộ hoặc cơ chế giao dịch cần kiểm soát cụ thể.

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualInvoiceListener {
    private final InvoiceService invoiceService;

    public ManualInvoiceListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(queues = "billing.orders", ackMode = "MANUAL")
    public void receive(Message message, Channel channel) throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();

        try {
            invoiceService.createInvoiceIdempotently(message.getBody());
            channel.basicAck(deliveryTag, false);
        } catch (InvalidInvoiceEventException invalid) {
            // Chỉ an toàn khi có chính sách DLQ/quarantine thích hợp.
            channel.basicNack(deliveryTag, false, false);
        } catch (TransientInvoiceException transientFailure) {
            // Minh họa lựa chọn requeue; cần tránh vòng lặp nóng.
            channel.basicNack(deliveryTag, false, true);
        }
    }
}
```

`InvalidInvoiceEventException`, `TransientInvoiceException` và `InvoiceService` trong ví dụ là **loại/lớp nghiệp vụ ứng dụng tự định nghĩa**; cần bổ sung khi tích hợp code. Trong production, thêm xử lý các ngoại lệ ngoài dự kiến, tránh **double ACK/NACK** và có quy trình ứng phó khi `basicAck/basicNack` không thể gửi vì channel đã đóng. Không gọi `basicAck` sau `basicNack` cho cùng delivery tag.

Nếu callback tự gửi ACK/NACK **trước khi transaction thực sự commit**, mode MANUAL cũng có thể làm mất công việc. Tên mode không thay thế việc đặt đúng **thời điểm xác nhận**.

## 8. Prefetch và back-pressure: vì sao auto-ack có thể gây quá tải?

Với manual acknowledgements, broker biết có bao nhiêu delivery đã gửi nhưng **chưa được ACK**. `basic.qos`/`prefetch` giới hạn số message đang outstanding theo semantics của RabbitMQ, giúp producer-consumer tránh đẩy quá nhiều việc vào bộ nhớ worker.

Ví dụ:

```java
channel.basicQos(10);
channel.basicConsume("billing.orders", false, callback, cancelCallback);
```

Consumer đang giữ 10 delivery chưa ACK thường không được broker gửi thêm cho đến khi có credit lại. Với nhiều consumer, mỗi consumer có giới hạn prefetch phù hợp theo cấu hình.

Với **AMQP auto-ack**, broker **không giữ delivery đang chờ ACK**. Vì thế giới hạn prefetch dựa trên số message `unacknowledged` **không phát huy vai trò bảo vệ tương tự**; consumer có thể nhận nhanh hơn nhiều so với khả năng xử lý, khiến bộ đệm callback, thread pool hoặc memory tăng áp lực.

| Tình huống | Auto-ack | Manual ACK + prefetch |
| --- | --- | --- |
| 1.000 message đến, app chỉ xử lý 10 message/giây | Broker có thể liên tục giao vào phía consumer; cần giới hạn khác | Prefetch giới hạn số delivery chờ ACK theo cấu hình |
| Consumer bị kill giữa batch | Các delivery đã gửi có thể không được broker giao lại | Delivery chưa ACK có thể được redeliver |
| `messages_unacknowledged` trên queue | Thường không phản ánh workload đang xử lý của auto-ack consumer | Phản ánh các delivery broker vẫn chờ ACK |
| Broker nhận ACK frame | Không có explicit consumer ACK | Có `basic.ack`/`basic.nack` |
| Áp lực memory phía ứng dụng | Dễ phát sinh nếu thiếu giới hạn tiếp nhận/đồng thời | Có thể kiểm soát tốt hơn nhờ prefetch |

**Không suy “prefetch=1 bảo đảm một việc tại một thời điểm” khi đang chạy auto-ack.** Để giới hạn xử lý thực sự, chọn manual acknowledgements, cấu hình prefetch phù hợp, đồng thời giới hạn thread pool, kích thước message và tốc độ downstream.

## 9. Độ bền queue, publisher confirm và khả năng giao lại

Tính tin cậy của RabbitMQ có nhiều lớp:

| Cơ chế | Bảo vệ điều gì? | Không bảo vệ điều gì? |
| --- | --- | --- |
| **Durable queue** | Tồn tại của định nghĩa queue qua broker restart theo semantics tương ứng | Không chứng minh consumer đã hoàn tất task |
| **Persistent message** | Yêu cầu lưu message theo cơ chế persistent của broker/queue | Không ngăn message bị coi là xong do auto-ack |
| **Publisher confirm** | Broker xác nhận lần publish theo cơ chế confirm | Không xác nhận consumer đã xử lý/commit DB |
| **Manual consumer ACK** | Giữ trách nhiệm delivery cho đến khi được xác nhận | Không tự bảo đảm exactly-once khi ACK bị mất |
| **Quorum queue** | Replication/consensus nhằm tăng khả năng chịu lỗi queue | Không lấy lại message đã hoàn tất delivery theo auto-ack |
| **Idempotent consumer** | Tránh lặp side effect khi cùng event được xử lý lại | Không tự khôi phục event bị mất do auto-ack |

**Ví dụ phản trực giác:** dùng quorum queue ba thành viên, persistent message và publisher confirm thành công. Sau đó consumer đăng ký `autoAck=true`, broker giao message, consumer crash trước khi lưu hóa đơn. Dù queue có replica, công việc vẫn có thể **mất khỏi queue** vì broker đã coi delivery xong. Replication không có chức năng “khôi phục một message đã được xác nhận theo chế độ auto-ack”.

### Khi nhiều queue cùng nhận một event

Một exchange có thể route một lần publish tới `billing.orders` và `audit.orders`. Mỗi queue có vòng đời delivery/ACK riêng. Nếu Billing dùng auto-ack và crash, Billing có thể mất công việc trong khi Audit manual ACK vẫn xử lý được. Audit hoàn thành **không có nghĩa Billing đã hoàn thành**; nếu nghiệp vụ bắt buộc cả hai bên xong, cần theo dõi business outcome riêng.

## 10. Nếu muốn không mất việc, cần thêm điều gì ngoài manual ACK?

**Manual ACK giảm nguy cơ mất việc do consumer dừng**, nhưng không giải quyết toàn bộ lỗi hệ thống. Một thiết kế tốt thường cần:

1. **Message ID/event ID ổn định:** để consumer nhận ra cùng event sau publisher retry hoặc redelivery.
2. **Idempotency:** ghi dấu event đã xử lý trong cùng transaction DB với side effect, hoặc sử dụng idempotency key tại downstream API.
3. **ACK sau commit:** không ACK khi dữ liệu mới chỉ nằm trong bộ nhớ hoặc một request bất đồng bộ chưa kết thúc.
4. **Phân loại lỗi:** schema hỏng, quyền sai, dữ liệu không hợp lệ → xử lý không requeue; database/API lỗi tạm → retry có backoff/giới hạn.
5. **DLX/DLQ/quarantine:** giữ message lỗi có khả năng điều tra/replay khi queue được cấu hình thích hợp; chú ý retention và quyền truy cập.
6. **Prefetch và giới hạn đồng thời:** tránh worker nhận quá nhiều unacked messages, giảm đợt redelivery lớn khi failover.
7. **Liveness/consumer timeout:** phát hiện consumer treo; không ACK thay cho consumer đang chạy dở.
8. **Monitoring:** quan sát delivery/ACK/redelivery và trạng thái nghiệp vụ, không chỉ queue depth.

### Ví dụ transactional deduplication

Billing Service xử lý event `evt-1001`. Một mô hình phổ biến là lưu dấu `processed_events` và dữ liệu hóa đơn **trong cùng transaction database**:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

-- Pseudocode cho một transaction:
BEGIN;
-- 1. Thử INSERT (billing, evt-1001) vào processed_events.
-- 2. Nếu INSERT mới thành công, thực hiện thay đổi hóa đơn.
-- 3. Nếu event đã tồn tại, bỏ qua side effect trùng lặp.
COMMIT;
-- 4. Chỉ sau COMMIT thành công mới gửi basic.ack cho RabbitMQ.
```

SQL ở trên minh họa cấu trúc và thứ tự xử lý, không phải script tự chạy được: cần lệnh insert/upsert/unique-constraint handling phù hợp với hệ quản trị DB, locking và transaction. Nếu các thay đổi nghiệp vụ có side effect ngoài DB transaction, phải dùng cơ chế idempotency/đối soát riêng. Nếu ACK mất sau commit, event có thể redeliver nhưng **không được tạo hóa đơn lần thứ hai**.

## 11. Retry, NACK, dead-letter và consumer timeout

### Các lựa chọn với một delivery chưa ACK

| Lựa chọn manual | Hành vi chính | Phù hợp khi |
| --- | --- | --- |
| `basicAck(tag, false)` | Xác nhận delivery đã xử lý | Transaction thành công hoặc event trùng đã được xác minh |
| `basicNack(tag, false, true)` | Từ chối và yêu cầu requeue | Lỗi tạm thời, nhưng cần tránh hot retry loop |
| `basicNack(tag, false, false)` | Từ chối và không requeue trực tiếp | Lỗi cố định hoặc retry được điều phối bởi DLX |
| `basicReject(tag, false)` | Từ chối một delivery không requeue | Tương tự một trường hợp NACK một message |
| Đóng channel/connection khi chưa ACK | Broker có thể requeue delivery còn outstanding | Worker bị crash hoặc không thể tiếp tục an toàn |

**Dead-letter không tự xuất hiện khi NACK `requeue=false`**: phải cấu hình DLX, routing/bindings và queue đích phù hợp; nếu không, message có thể bị loại bỏ. Queue có TTL, max length hoặc delivery limit cũng có thể dead-letter theo điều kiện tương ứng.

Với **quorum queue**, cơ chế delivery limit có thể giúp giới hạn poison-message redelivery trong những phiên bản/cấu hình hỗ trợ; nhưng điều này không thay thế phân biệt lỗi cố định/tạm thời. Quá nhiều redelivery có thể dẫn đến dead-letter hoặc drop theo topology/chính sách đã cấu hình.

### Tại sao `basicNack(requeue=true)` liên tục là vấn đề?

Khi một consumer gặp lỗi DB rồi NACK requeue ngay, broker có thể giao lại chính message ấy nhanh chóng. Nhiều consumer cùng thất bại tạo ra **vòng lặp giao–NACK–giao**, tăng CPU/network và khiến backlog message hợp lệ bị chậm. Giải pháp là retry queue có delay, backoff và giới hạn attempt, hoặc trình điều phối retry khác phù hợp.

### Consumer acknowledgement timeout không giống auto-ack

RabbitMQ có cơ chế giám sát thời gian consumer giữ message chưa ACK, theo cấu hình/phiên bản. Nếu consumer giữ delivery quá lâu, broker có thể đóng channel với lỗi liên quan timeout; delivery chưa ACK có thể được giao lại sau khi channel đóng. Cơ chế này **không cứu được auto-ack delivery**, bởi broker không còn chờ ACK.

Timeout cũng không chứng minh code nghiệp vụ đã dừng: một worker mất AMQP channel nhưng thread xử lý DB/HTTP có thể tiếp tục chạy trong một thời gian. Consumer cần **idempotency**, và với yêu cầu một writer duy nhất có thể cần transaction/fencing ở tầng nghiệp vụ.

## 12. Giữ thứ tự xử lý và Single Active Consumer

**Single Active Consumer (SAC)** cho phép nhiều consumer đăng ký một queue nhưng broker chỉ chọn một consumer active nhận delivery mới trong một thời điểm. SAC có thể giảm xử lý đồng thời giữa các consumer trên **cùng queue**, nhưng không làm auto-ack an toàn hơn:

- SAC + `autoAck=true`: consumer active nhận message rồi crash trước xử lý → broker đã coi delivery hoàn tất; standby không tự nhận lại message ấy.
- SAC + manual ACK: consumer active crash trước ACK → message chưa ACK có thể redeliver cho active mới khi queue khả dụng.
- SAC + prefetch lớn và xử lý song song nội bộ: thứ tự **commit** vẫn có thể khác thứ tự delivery.

SAC cũng **không phải distributed lock** ngăn process cũ thực hiện side effect sau khi mất kết nối. Nếu thứ tự theo account/orderId là yêu cầu cứng, cần kiểm tra sequence/version tại database, idempotency và kiểm soát concurrency/partition thích hợp.

## 13. Vận hành và chẩn đoán: tại sao queue trống nhưng công việc chưa xong?

Các lệnh CLI sau chỉ quan sát topology và trạng thái, không đọc payload:

```bash
# Queue có bao nhiêu message chờ và bao nhiêu delivery chưa ACK?
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Danh sách consumer để xem ACK required và prefetch (theo phiên bản).
rabbitmqctl list_consumers -p /

# Khi consumer bị mất kết nối, xem connection/channel đang còn sống.
rabbitmqctl list_connections name state channels

# Node/cluster state khi xảy ra failover hoặc memory/disk alarm.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Tên cột và tùy chọn chi tiết có thể thay đổi theo phiên bản RabbitMQ. Trong Management UI hoặc metrics, cần nhìn **deliver rate**, **ack rate**, **redeliver rate**, `messages_ready`, `messages_unacknowledged`, số consumer và các log lỗi ứng dụng. Nếu consumer dùng no-ack, **ack rate thấp hoặc 0 không nhất thiết là lỗi** vì broker không nhận ACK riêng.

### Runbook khi nghi mất công việc

1. **Xác định chế độ thực tế:** Java Client có `basicConsume(..., true, ...)` không? Spring listener là `NONE`, `AUTO` hay `MANUAL`? Đừng đoán từ từ “auto”.
2. **Kiểm tra thời điểm crash:** consumer dừng trước khi callback chạy, đang xử lý hay sau DB commit? Có một dấu vết transaction nghiệp vụ không?
3. **Xác minh broker:** `messages_ready`/`messages_unacknowledged` và delivery/ack/redelivery rate. Queue trống không chứng minh business đã xong.
4. **Kiểm tra producer:** publisher confirm/mandatory return, routing key/binding, message ID; tránh nhầm event chưa từng vào queue với event mất sau auto-ack.
5. **Kiểm tra log ứng dụng an toàn:** mã lỗi, event ID đã kiểm soát, khoảng thời gian xử lý; không dump body chứa PII/token.
6. **Kiểm tra trạng thái downstream:** DB đã có hóa đơn/event record chưa? Nếu không có, xác định khả năng khôi phục event từ outbox/upstream hoặc nguồn sự thật khác.
7. **Quyết định bù dữ liệu:** chỉ replay event sau khi xác minh idempotency; tránh phát lại hàng loạt gây trùng.
8. **Sửa cấu hình và kiểm thử:** chuyển nghiệp vụ quan trọng sang manual/container-managed ACK, bổ sung prefetch, retry/DLQ và giám sát trên môi trường lab.

### Cảnh báo: ack metric không đủ

| Metric/quan sát | Với auto-ack | Với manual ACK |
| --- | --- | --- |
| Queue `ready=0` | Có thể toàn bộ message đã bị coi là delivered dù chưa xử lý | Có thể đã giao và đang unacked hoặc đã ACK |
| Queue `unacked=0` | Bình thường, không có ACK cần đợi | Có thể tốt nếu đã commit/ACK, nhưng phải đối chiếu |
| Consumer count lớn | Không đảm bảo dữ liệu xử lý thành công | Cũng không đảm bảo dữ liệu xử lý thành công |
| Redelivery gần 0 | Có thể do auto-ack khiến broker không giao lại | Có thể xử lý ổn, hoặc chưa có sự cố |
| Số nghiệp vụ thành công | Phải lấy từ hệ thống nghiệp vụ | Phải lấy từ hệ thống nghiệp vụ |

Đặt thêm metrics **processed_success**, **processed_failure**, **business_commit_latency** và số event quá SLA. Chỉ nhìn RabbitMQ broker metrics có thể không đủ để biết tiến trình có hoàn tất hay không.

## 14. Khi nào dùng auto-ack và khi nào không?

| Workload | Chế độ thường phù hợp | Lý do |
| --- | --- | --- |
| Thanh toán, ghi sổ, tạo hóa đơn | **Manual ACK hoặc Spring AUTO** sau commit | Không chấp nhận mất việc khi worker crash |
| Cập nhật tồn kho bắt buộc chính xác | **Manual/managed ACK + idempotency** | Redelivery an toàn hơn mất event |
| Gửi email giao dịch phải có khả năng retry | **Manual/managed ACK + retry/DLX** | Service/mail API có thể lỗi tạm thời |
| Telemetry sampling không quan trọng, có thể mất | Cân nhắc **auto-ack** sau đánh giá SLA | Chấp nhận mất một phần dữ liệu để giảm độ phức tạp |
| Feed UI thời gian thực chỉ cần giá trị mới nhất | Có thể cân nhắc auto-ack hoặc kiến trúc phù hợp hơn | Giá trị cũ có thể không còn hữu ích |
| Batch lâu, tốn nhiều RAM khi nhận trước | Manual ACK + prefetch được đo kiểm | Giới hạn lượng việc đang outstanding |
| Nhiều worker xử lý job độc lập | Manual/managed ACK + competing consumers | Giao lại khi worker lỗi, tăng thông lượng |
| Một worker active, nhiều standby | SAC + manual/managed ACK | Có chuyển quyền và redelivery khi active mất |

**Quy tắc lựa chọn:** chỉ cân nhắc AMQP auto-ack khi **mất một số message sau khi được giao mà chưa xử lý là chấp nhận được**, có khả năng tái tạo/đối soát từ nguồn khác nếu cần, và đã tính đến áp lực tải lên consumer. Với nghiệp vụ bắt buộc hoàn tất, lựa chọn an toàn hơn thường là **ACK sau kết quả nghiệp vụ được commit**.

## 15. Bài tập thực hành

### Lab A — Auto-ack và process crash

1. Tạo queue `ack.lab.jobs` trong vhost riêng và gửi message synthetic có event ID.
2. Chạy `AutoAckUnsafeWorker` với `autoAck=true`; chờ `RECEIVED`.
3. Dừng process trước `SIMULATED WORK DONE`.
4. Quan sát queue metrics và khởi động lại worker.
5. Giải thích vì sao RabbitMQ không có unacked delivery để redeliver.

### Lab B — Manual ACK và redelivery

1. Publish message synthetic **mới** vào queue lab.
2. Chạy `ManualAckLabWorker` với `autoAck=false` và `basicQos(1)`.
3. Kiểm tra `messages_unacknowledged` khi worker đang xử lý.
4. Dừng process trước dòng `SIMULATED WORK DONE` và `basicAck`.
5. Sau khi broker phát hiện mất connection/channel, chạy worker khác và quan sát redelivery.
6. Thay `Thread.sleep` bằng transaction với bảng processed-event để bảo đảm chỉ có một side effect khi message được nhận lại.

### Lab C — So sánh Spring `NONE` và `AUTO`

1. Tạo hai listener chạy trên queue lab khác nhau, một listener `ackMode="NONE"` và một listener `ackMode="AUTO"`.
2. Cho cả hai xử lý chậm, quan sát `ready`/`unacknowledged`.
3. Dừng các listener khi chưa hoàn tất và đối chiếu message được giao lại.
4. Ném exception schema cố định trong Spring AUTO; cấu hình retry/DLX để tránh vòng lặp requeue.

### Lab D — Kiểm tra prefetch

1. Publish một batch 100 message synthetic.
2. Với manual ACK và prefetch 1, đo số unacked và tốc độ xử lý.
3. Tăng prefetch lên 10 rồi đo throughput, bộ nhớ và thời gian chờ ACK.
4. Thử AMQP auto-ack trên vhost riêng, so sánh việc prefetch không còn giới hạn outstanding ACK theo cùng cách.
5. Ghi rõ điều kiện thử nghiệm, không tuyên bố “prefetch 10 luôn nhanh hơn” khi không có số liệu.

## 16. Câu hỏi tự kiểm tra

1. Với `basicConsume(autoAck=true)`, RabbitMQ chờ callback Java return thành công mới coi message đã xử lý xong hay không?
2. Nếu worker nhận message rồi crash trước khi commit DB trong chế độ auto-ack, tại sao queue có thể trống mà không có hóa đơn?
3. `AcknowledgeMode.AUTO` của Spring khác `autoAck=true` ở cấp AMQP thế nào? Chế độ Spring nào tương đương no-ack?
4. Với manual ACK, vì sao message chưa ACK có thể redeliver khi channel hoặc connection bị đóng?
5. Vì sao manual ACK không loại bỏ duplicate side effect khi worker crash ngay sau DB commit?
6. `deliveryMode=2`, durable queue, quorum queue và publisher confirm có cứu được công việc đã mất sau auto-ack không?
7. Tại sao `prefetch=1` không đem lại cùng mức back-pressure khi chạy AMQP auto-ack?
8. Spring listener `ackMode=AUTO` nuốt exception rồi return bình thường có thể tạo lỗi gì?
9. Điều gì xảy ra với message bị `basicNack(tag, false, false)` nếu chưa cấu hình DLX phù hợp?
10. Vì sao vòng lặp `basicNack(requeue=true)` liên tục có thể làm queue nghẽn?
11. Single Active Consumer có làm auto-ack an toàn hơn khi active crash không? Tại sao?
12. Khi queue trống và không có unacked, cần thêm chứng cứ nào để kết luận việc nghiệp vụ đã hoàn tất?
13. Consumer acknowledgement timeout giúp điều gì trong manual ACK? Vì sao nó không thể phục hồi no-ack delivery?
14. Hai queue Billing/Audit cùng nhận một event, ACK hoặc auto-ack ở Billing có ảnh hưởng tới message của Audit không?

## 17. Ghi nhớ

**AMQP auto-ack (`autoAck=true`) coi message là đã giao xong khi broker gửi delivery, không chờ consumer hoàn thành xử lý.** Nếu ứng dụng dừng trước khi commit nghiệp vụ, message có thể bị mất khỏi queue mà RabbitMQ không tự giao lại. **Spring `AcknowledgeMode.AUTO` không phải chế độ này**: container thường gửi ACK sau khi listener hoàn tất thành công; Spring `NONE` mới tương ứng cơ chế no-ack ở broker.

Với công việc quan trọng, hãy dùng **manual ACK hoặc container-managed ACK sau commit**, điều chỉnh prefetch để kiểm soát outstanding deliveries, phân loại retry/DLX và thiết kế **consumer idempotent** nhằm xử lý redelivery khi ACK bị mất. Publisher confirms, durable/quorum queue và cluster bảo vệ các giai đoạn khác của đường gửi nhưng không thay thế thời điểm xác nhận ở consumer. Hiểu đúng **khi nào RabbitMQ không còn chịu trách nhiệm giao một message** là nền tảng để tránh mất công việc khi ứng dụng dừng đột ngột.
