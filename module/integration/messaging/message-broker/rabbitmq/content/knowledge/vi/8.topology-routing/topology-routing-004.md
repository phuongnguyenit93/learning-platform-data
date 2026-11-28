# Nhiều consumer cùng queue khác nhiều queue cùng exchange

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, hai sơ đồ nhìn qua khá giống nhau nhưng mang ý nghĩa hoàn toàn khác: **nhiều consumer cùng đọc một queue** và **nhiều queue cùng được bind vào một exchange**. Mô hình đầu tiên thường dùng để **chia việc giữa các worker** (*competing consumers*). Mô hình thứ hai thường dùng để **phân phối cùng sự kiện tới nhiều nhóm xử lý độc lập** (*publish/subscribe*, *fan-out*). Nhầm hai mô hình có thể khiến một service bỏ lỡ sự kiện, xử lý trùng nghiệp vụ, sai thứ tự hoặc tích lũy backlog ngoài dự kiến.

Bài thuộc chương **Topology và định tuyến** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Ta sẽ đi từ exchange, queue, binding và routing key đến cách tổ chức publisher/consumer bằng Java hoặc Spring AMQP, rồi phân tích publisher confirms, consumer acknowledgements, prefetch, retry/dead-letter, quorum queue và vận hành cụm.

Sau bài này, bạn có thể:

- Đọc một topology và xác định mỗi lần publish sẽ vào **queue nào**, rồi **consumer nào có thể nhận**.
- Phân biệt một message được phân phối cho **một worker trong nhóm** với một event được gửi tới **nhiều nhóm subscriber**.
- Giải thích các tình huống redelivery, message trùng và thứ tự xử lý khi tăng consumer hoặc tăng queue.
- Cấu hình hai mô hình bằng RabbitMQ Java Client và Spring AMQP, kể cả publisher confirm và manual/automatic acknowledgement.
- Chọn cấu trúc phù hợp theo mục tiêu scale, độ tin cậy, cô lập lỗi, giới hạn tải và quyền truy cập.

## 1. Exchange quyết định queue; queue quyết định consumer

Một publisher gửi `basic.publish` với **exchange name**, **routing key**, message properties và body. Exchange dựa vào **loại exchange** cùng các **binding** để quyết định **tập queue đích**. Mỗi queue được route tới sẽ quản lý một bản message theo trạng thái riêng; sau đó RabbitMQ phân phối các delivery cho những consumer đang đăng ký trên **queue cụ thể** đó.

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| E["Exchange"]
    E -->|"Routing bằng binding"| Q["Queue"]
    Q -->|"basic.deliver"| C["Consumer"]
    C -->|"basic.ack / basic.nack"| Q
```

Hai quyết định khác nhau cần tách biệt:

1. **Routing:** message có đi vào queue A, queue B hay cả hai không? Điều này phụ thuộc exchange type, binding key, routing key/headers.
2. **Delivery:** nếu queue A có nhiều consumer đang hoạt động, broker giao một delivery cho consumer nào? Điều này phụ thuộc trạng thái đăng ký, prefetch, credit/khả năng nhận và điều kiện xử lý thực tế.

**RabbitMQ không tự nhân một message thành một message cho mỗi consumer cùng queue.** Ngược lại, **một exchange có thể route cùng một lần publish tới nhiều queue**, khi các binding phù hợp. Mỗi queue khi đó có backlog, delivery, acknowledgement và lỗi xử lý riêng.

### Nhìn nhanh hai topology

### Trường hợp A — Ba consumer cùng một queue

```mermaid
flowchart LR
    P["Order Service"] --> E["orders.events / topic"]
    E -->|"orders.created"| Q["billing.jobs / queue"]
    Q --> C1["Billing worker 1"]
    Q --> C2["Billing worker 2"]
    Q --> C3["Billing worker 3"]
```

Với một lần publish `orders.created` được route tới `billing.jobs`, **một bản message** vào queue và thông thường được giao cho **một trong ba worker** tại một thời điểm. Worker nào nhận không được bảo đảm cố định.

### Trường hợp B — Ba queue cùng một exchange

```mermaid
flowchart LR
    P["Order Service"] --> E["orders.events / topic"]
    E -->|"orders.created"| QB["billing.jobs / queue"]
    E -->|"orders.*"| QA["audit.jobs / queue"]
    E -->|"orders.#"| QN["analytics.jobs / queue"]
    QB --> B["Billing consumer"]
    QA --> A["Audit consumer"]
    QN --> N["Analytics consumer"]
```

Với publish `orders.created`, cả ba binding đều khớp, do đó **cả ba queue nhận một bản message riêng**. Billing ACK không làm message trên Audit hoặc Analytics được ACK theo.

## 2. So sánh bản chất hai mô hình

| Tiêu chí | Nhiều consumer cùng một queue | Nhiều queue cùng một exchange |
| --- | --- | --- |
| Đơn vị được nhân lên | Consumer/worker | Queue hoặc nhóm subscriber |
| Một lần publish đến một queue cụ thể | Thường có một delivery đang được xử lý tại một thời điểm; có thể redeliver | Mỗi queue khớp binding nhận một bản độc lập |
| Mục đích phổ biến | **Chia tải công việc** giữa các instance cùng trách nhiệm | **Phân phối sự kiện** đến các trách nhiệm nghiệp vụ khác nhau |
| ACK/NACK | Các worker chia sẻ trạng thái message của **cùng queue** | Mỗi queue có vòng đời ACK/NACK **riêng** |
| Backlog | Chung một queue, chung lượng message chờ | Mỗi queue có backlog và tốc độ xử lý độc lập |
| Scaling | Tăng consumer để tăng số công việc xử lý song song, trong giới hạn queue/CPU/downstream | Thêm queue để thêm subscriber, đồng thời tăng lưu trữ/routing/delivery |
| Khi một consumer dừng | Consumer khác của **cùng queue** có thể nhận message tiếp | Chỉ nhóm consumer của queue tương ứng bị ảnh hưởng |
| Khi một service subscriber dừng | Nếu các worker khác còn hoạt động, queue vẫn được xử lý | Queue của service đó tích backlog nếu vẫn tồn tại và nhận publish |
| Tính độc lập nghiệp vụ | Các worker nên làm **cùng loại việc**, tương đương khả năng xử lý | Mỗi queue có thể thực hiện **việc khác nhau**, với contract riêng |
| Thứ tự xử lý | Song song thường khiến thứ tự **hoàn thành** không bảo đảm | Mỗi queue có dòng delivery riêng; không có thứ tự toàn cục xuyên queue |
| Rủi ro điển hình | Xử lý lặp sau redelivery, phân phối không đều, race condition | Fan-out ngoài ý muốn, nhiều bản lưu, tăng quyền truy cập dữ liệu |

Một quy tắc thực hành: nếu **bất kỳ worker nào** trong nhóm đều có thể hoàn thành cùng một nhiệm vụ thay cho worker khác, cân nhắc **một queue, nhiều consumer**. Nếu **các nhóm nghiệp vụ khác nhau đều phải thấy sự kiện**, dùng **những queue riêng**, bind cùng exchange phù hợp.

## 3. Mô hình một queue và nhiều consumer: competing consumers

Giả sử Order Service phát một event yêu cầu tạo hóa đơn. Billing Service có ba instance `billing-1`, `billing-2`, `billing-3` cùng consume queue `billing.jobs`. RabbitMQ có thể giao mỗi message đang chờ cho một instance có khả năng nhận; các instance **cạnh tranh** để lấy việc.

### Đường đi của 6 message

Một kết quả **minh họa**, không phải lịch phân phối được bảo đảm:

| Message | Worker được giao | ACK cuối cùng |
| --- | --- | --- |
| M1 | billing-1 | ACK |
| M2 | billing-2 | ACK |
| M3 | billing-3 | ACK |
| M4 | billing-1 | ACK |
| M5 | billing-2 | ACK |
| M6 | billing-3 | ACK |

Lịch này trông như **round-robin**, nhưng **không nên coi round-robin tuyệt đối là một bảo đảm của RabbitMQ**. Nếu `billing-1` xử lý chậm, đã nhận nhiều message chưa ACK hoặc có prefetch khác, broker có thể giao message mới cho những consumer khác đang có khả năng nhận. Phân phối thực tế còn phụ thuộc số consumer, channel, prefetch, thời điểm ACK và tốc độ publish.

### Một worker lỗi giữa chừng thì sao?

Nếu worker nhận M3, đã bắt đầu xử lý nhưng kết nối/channel đóng **trước khi broker ghi nhận ACK**, M3 có thể được **requeue/redeliver** cho một worker khác (ví dụ `billing-2`), tùy chính sách queue và trạng thái broker. Lúc này **cùng event nghiệp vụ có thể đã tạo side effect ở worker cũ** trước khi ACK mất.

Do đó:

- Mỗi message cần **event ID/task ID ổn định**.
- Consumer cần **idempotency**, ví dụ lưu dấu event đã xử lý trong transaction phù hợp trước khi ACK.
- Không ACK trước khi dữ liệu nghiệp vụ phải lưu đã được commit.
- Khi lỗi tạm thời, dùng retry có backoff/giới hạn; tránh `nack(requeue=true)` liên tục tạo vòng lặp nóng.
- Khi dữ liệu sai không thể xử lý, cân nhắc reject không requeue và DLX/quarantine đã cấu hình.

### Prefetch và giới hạn tải

`basic.qos`/prefetch đặt giới hạn delivery chưa ACK đối với consumer/channel theo cách RabbitMQ và client áp dụng. Trong RabbitMQ AMQP 0-9-1, giới hạn thường được áp dụng **theo consumer** khi gọi `basic.qos` với `global=false`, khác với một số cách diễn giải mặc định trong tài liệu AMQP chung. Ví dụ có ba consumer, mỗi consumer prefetch 10 thì hệ thống có thể giữ nhiều delivery đang xử lý/chờ ACK trên các consumer đó.

| Prefetch | Ưu điểm | Nguy cơ |
| --- | --- | --- |
| `1` | Một consumer chỉ nhận việc mới sau khi ACK/NACK việc đang giữ; dễ quan sát | Thông lượng thấp nếu thời gian xử lý dài và RTT lớn |
| `10` | Có thể xử lý/pipeline nhiều delivery, tận dụng worker tốt hơn | Một worker chậm có thể giữ nhiều message chưa ACK |
| `100+` | Có thể phù hợp workload rất nhanh và đo kiểm đủ | Tăng số message unacked và tài nguyên phía client, dễ phân phối lệch |

Prefetch cần dựa trên thời gian xử lý, mức độ song song thật sự của ứng dụng, memory, downstream rate limits và giới hạn thời gian acknowledgement. **Tăng prefetch không đồng nghĩa tăng số thread xử lý**, và **tăng consumer không bảo đảm tăng throughput vô hạn** khi một queue, leader, disk hoặc database đang là nút nghẽn.

### Khi yêu cầu thứ tự nghiêm ngặt

Một queue có thứ tự message được broker quản lý theo ngữ nghĩa queue, nhưng **thứ tự xử lý xong nghiệp vụ** có thể thay đổi khi có nhiều consumer xử lý song song. Với M1 và M2, M2 có thể hoàn tất trước M1 dù được giao sau. Redelivery, requeue, ưu tiên message và nhiều publisher cũng có thể làm thứ tự quan sát phức tạp hơn.

Nếu thứ tự theo từng đối tượng là yêu cầu cứng, hãy cân nhắc partition theo khóa như `accountId` vào các queue thích hợp, hoặc dùng **single active consumer** (`x-single-active-consumer`) nếu loại queue/phiên bản hỗ trợ và chấp nhận giới hạn throughput. Single active consumer chọn một consumer hoạt động tại một thời điểm và có thể chuyển sang consumer khác khi cần; **nó không tự xử lý idempotency** và cũng không đảm bảo thứ tự commit nếu ứng dụng song song hóa nội bộ không kiểm soát.

## 4. Mô hình nhiều queue chung một exchange: fan-out cho nhiều subscriber

Giả sử Order Service phát sự kiện `orders.created`. Billing Service cần tạo hóa đơn, Audit Service cần ghi dấu vết, Analytics Service cần cập nhật thống kê. **Cả ba phải biết một đơn hàng được tạo** nên mỗi service sở hữu queue riêng:

- `billing.jobs`: nhận `orders.created`.
- `audit.jobs`: nhận các sự kiện `orders.*` (đúng một cấp sau `orders`).
- `analytics.jobs`: nhận `orders.#` (từ 0 cấp trở lên sau `orders`).

Khi publisher gửi `orders.created` vào topic exchange `orders.events`, các binding này đều khớp. RabbitMQ đưa cùng nội dung publish vào **ba queue**; mỗi queue có thể lưu/giao message theo tốc độ và chính sách riêng.

### Các routing key khác nhau đi đâu?

Giả sử chỉ có ba binding trên:

| Routing key | billing.jobs (`orders.created`) | audit.jobs (`orders.*`) | analytics.jobs (`orders.#`) |
| --- | :---: | :---: | :---: |
| `orders.created` | Có | Có | Có |
| `orders.cancelled` | Không | Có | Có |
| `orders.created.eu` | Không | Không | Có |
| `payments.completed` | Không | Không | Không |

**Tập queue đích phụ thuộc bindings và exchange type.** Cùng tên exchange không có nghĩa mọi queue đều nhận mọi message. Với **fanout exchange**, tất cả queue bind vào fanout được xem là đích cho mỗi publish, không lọc theo routing key. Với **direct exchange**, binding key phải trùng chính xác routing key. Với **headers exchange**, broker đánh giá các điều kiện header/binding arguments tương ứng.

### Mỗi queue lưu trạng thái độc lập

Giả sử publisher gửi 1.000 sự kiện `orders.created` và cả ba queue đều khớp:

- Billing ACK nhanh, queue `billing.jobs` có thể giảm về 0.
- Audit chậm, queue `audit.jobs` có thể còn 400 message `ready` hoặc `unacknowledged`.
- Analytics ngừng hoạt động, queue `analytics.jobs` có thể tích đủ 1.000 message chờ nếu queue còn tồn tại, không có message trước đó và không áp dụng TTL/limit/drop.

Con số là ví dụ minh họa; **không phải cùng một backlog được chia đều cho ba queue**. Một queue hỏng/chậm có thể không chặn trực tiếp ACK của queue khác; nhưng tất cả vẫn chia sẻ **tài nguyên broker/cluster** và một queue backlog quá lớn vẫn có thể gây memory/disk alarm, ảnh hưởng publisher hoặc toàn node.

### Một queue có hai binding đều khớp thì sao?

Ví dụ `analytics.jobs` được bind vào cùng exchange bằng `orders.#` **và** `orders.created`. Cùng một lần publish `orders.created` có hai đường binding khớp tới **cùng queue**. RabbitMQ không vì thế enqueue hai bản message vào **cùng queue** chỉ do hai binding khớp. Ngược lại, nếu có **hai queue khác nhau**, mỗi queue phù hợp nhận bản riêng.

Điểm này khác tình huống publisher thực hiện **hai lần publish** hoặc consumer nhận lại message chưa ACK: đó là những nguồn tạo message/delivery trùng riêng biệt, vẫn cần idempotency.

## 5. Hai mô hình có thể kết hợp

Một kiến trúc phổ biến là **một exchange có nhiều queue**, còn **mỗi queue có nhiều consumer cùng nhiệm vụ**.

```mermaid
flowchart LR
    P["Order Publisher"] --> E["orders.events / topic"]
    E -->|"orders.created"| BQ["billing.jobs"]
    E -->|"orders.#"| AQ["audit.jobs"]
    BQ --> B1["Billing worker 1"]
    BQ --> B2["Billing worker 2"]
    BQ --> B3["Billing worker 3"]
    AQ --> A1["Audit worker 1"]
    AQ --> A2["Audit worker 2"]
```

Một event `orders.created` được route đến **cả `billing.jobs` và `audit.jobs`**. Sau đó trong nhóm Billing, một trong ba worker nhận delivery từ `billing.jobs`; trong nhóm Audit, một trong hai worker nhận delivery từ `audit.jobs`. **Cả hai nhóm xử lý cùng event nhưng thực hiện hai trách nhiệm khác nhau.**

Chọn topology theo **đơn vị sở hữu nghiệp vụ**:

- Các instance Billing nên dùng chung queue Billing để một nghiệp vụ Billing không được xử lý đồng thời như ba job khác nhau chỉ vì chạy ba instance.
- Audit nên có queue riêng, bởi Billing ACK thành công không thay thế việc Audit cần thấy và xử lý sự kiện.
- Khi cần triển khai service mới `Notification`, tạo queue Notification và binding phù hợp thay vì thêm Notification consumer vào queue Billing. Nếu dùng chung queue Billing, hai loại service sẽ **cạnh tranh**, dẫn đến chỉ một trong hai nhận mỗi event.

## 6. Ví dụ RabbitMQ Java Client: khai báo hai queue và nhiều consumer

Mẫu sau minh họa **khai báo topology** một topic exchange với hai queue. Nó chạy trên broker thử nghiệm có AMQP 0-9-1 và tài khoản đủ quyền `configure`/`write`/`read`. Để tránh xung đột với tài nguyên production, hãy chọn vhost/names riêng khi thực hành.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class MultiQueuePublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Thay host/credentials/TLS/vhost phù hợp.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare("orders.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare("billing.jobs", true, false, false, null);
            channel.queueDeclare("audit.jobs", true, false, false, null);

            channel.queueBind("billing.jobs", "orders.events", "orders.created");
            channel.queueBind("audit.jobs", "orders.events", "orders.#");

            byte[] body = """
                    {"eventId":"evt-1001","eventType":"orders.created",
                     "data":{"orderId":"O-1001"}}
                    """.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId("evt-1001")
                    .build();

            channel.confirmSelect();
            channel.basicPublish("orders.events", "orders.created",
                    false, props, body);
            channel.waitForConfirmsOrDie(5000);
        }
    }
}
```

Mã sử dụng **Java text block** (Java 15 trở lên) và thư viện RabbitMQ Java Client. Nếu dự án chạy phiên bản Java cũ hơn, thay text block bằng chuỗi JSON thông thường.

Điểm cần hiểu:

1. `exchangeDeclare` tạo/chứng thực exchange; `queueDeclare` tạo/chứng thực queue theo các thuộc tính. Cùng tên tài nguyên mà khai báo khác thuộc tính có thể bị `406 PRECONDITION_FAILED`.
2. Hai `queueBind` khiến message `orders.created` được route vào **hai queue**, không phải hai bản trong một queue.
3. `deliveryMode(2)` mô tả yêu cầu xử lý message persistent; còn độ bền thực tế cần xét durable queue, loại queue, lưu trữ và confirm.
4. `confirmSelect` và `waitForConfirmsOrDie` kiểm tra kết quả publish theo cơ chế confirm, **không xác nhận hai consumer đã xử lý**.
5. Ví dụ dùng `mandatory=false` cho ngắn gọn. Với publish production cần phát hiện message không route đến queue nào, cấu hình `mandatory=true` cùng **return listener/callback** và publisher confirms. `basic.return` có thể xảy ra ngay cả khi broker gửi confirm cho publish.

### Các consumer cạnh tranh trên cùng queue

Chạy nhiều instance của **cùng chương trình** subscribe `billing.jobs`, mỗi instance mở connection/channel phù hợp. Phần callback minh họa quy tắc ACK:

```java
// Mỗi worker tạo channel riêng từ connection mà worker quản lý.
channel.basicQos(10);
boolean autoAck = false;

channel.basicConsume("billing.jobs", autoAck, (consumerTag, delivery) -> {
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
    try {
        // Phải tự triển khai: xác thực schema, kiểm tra eventId trùng,
        // commit nghiệp vụ trước khi gửi ACK.
        processIdempotently(delivery.getBody());
        channel.basicAck(deliveryTag, false);
    } catch (InvalidMessageException invalid) {
        // Message cố định không hợp lệ: không requeue nóng.
        // Đi DLX nếu queue được cấu hình tương ứng.
        channel.basicNack(deliveryTag, false, false);
    } catch (TransientProcessingException retryable) {
        // Ví dụ chọn tạm thời không requeue trực tiếp để tránh hot loop.
        // Hệ thống thực phải có retry/DLX/quarantine đã thiết kế.
        channel.basicNack(deliveryTag, false, false);
    }
}, consumerTag -> {
    // Callback khi consumer bị hủy.
});
```

Đoạn callback chỉ minh họa **luồng điều khiển**, cần định nghĩa `processIdempotently`, `InvalidMessageException` và `TransientProcessingException` ở code nghiệp vụ. Phải cấu hình DLX/retry đúng để `requeue=false` không vô tình làm mất message cần retry. Mỗi delivery tag có **phạm vi channel**: không ACK delivery của channel A trên channel B, không ACK lại tag đã ACK. Trong Java Client, tránh chia sẻ một `Channel` không được quản lý đồng bộ giữa nhiều publisher thread.

Khi chạy ba process worker giống nhau, mỗi process dùng `basicConsume("billing.jobs", ...)`; RabbitMQ sẽ coi đó là ba consumer của **cùng một queue**. Nếu chạy Audit worker, nó phải subscribe `audit.jobs`, không subscribe `billing.jobs`.

## 7. Cấu hình bằng Spring AMQP

Trong Spring Boot, `RabbitTemplate` giúp publish; `Queue`, `TopicExchange`, `Binding` và `RabbitAdmin` hỗ trợ khai báo topology; `@RabbitListener` đăng ký consumer. Hai mô hình thể hiện rõ trong cấu hình:

### 7.1. Hai queue được bind cùng một topic exchange

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;

@Configuration
class OrderRoutingConfiguration {

    @Bean
    TopicExchange ordersEventsExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingJobsQueue() {
        return QueueBuilder.durable("billing.jobs").build();
    }

    @Bean
    Queue auditJobsQueue() {
        return QueueBuilder.durable("audit.jobs").build();
    }

    @Bean
    Binding billingBinding(
            @Qualifier("billingJobsQueue") Queue queue,
            TopicExchange ordersEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersEventsExchange)
                .with("orders.created");
    }

    @Bean
    Binding auditBinding(
            @Qualifier("auditJobsQueue") Queue queue,
            TopicExchange ordersEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersEventsExchange)
                .with("orders.#");
    }
}
```

Nếu Spring có `RabbitAdmin` tự khai báo đúng cấu hình, các bean topology sẽ được dùng để khai báo exchange, queue và binding. Trong môi trường nhiều service, hãy thống nhất **một nguồn định nghĩa topology chính thức** hoặc cùng dùng contract giống nhau; khai báo queue trùng tên nhưng khác `durable`/arguments có thể gây `406 PRECONDITION_FAILED`.

### 7.2. Ba instance Billing tiêu thụ chung queue

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingJobListener {

    private final BillingService billingService;

    BillingJobListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(queues = "billing.jobs", concurrency = "3")
    public void handleBillingEvent(String json) {
        // Cần parse/validate JSON, kiểm tra eventId,
        // commit giao dịch và xử lý lỗi theo chính sách đã thống nhất.
        billingService.processIdempotently(json);
    }
}
```

Với một application instance, `concurrency="3"` yêu cầu listener container tạo số consumer song song theo cấu hình hỗ trợ. Nếu triển khai **ba pod**, mỗi pod cũng có `concurrency="3"`, tổng cộng có thể có **chín consumer** cùng queue `billing.jobs`. Điều này tăng tính song song nhưng cũng có thể gây vượt giới hạn database/HTTP downstream. Cần tính đồng thời **số replica × concurrency × prefetch** và đo hiệu quả thực tế.

Audit có listener riêng:

```java
@Component
class AuditEventListener {
    private final AuditService auditService;

    AuditEventListener(AuditService auditService) {
        this.auditService = auditService;
    }

    @RabbitListener(queues = "audit.jobs", concurrency = "1")
    public void handleAuditEvent(String json) {
        auditService.recordIdempotently(json);
    }
}
```

`BillingService` và `AuditService` là lớp nghiệp vụ người học tự triển khai. Hai listener này không có nghĩa Billing/Audit phải nằm trong cùng JVM; thông thường chúng thuộc **hai dịch vụ triển khai độc lập**. Code chỉ ghép trong một ví dụ để thấy rõ mối quan hệ giữa queue và consumer.

### 7.3. Prefetch và ACK trong Spring AMQP

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
    publisher-confirm-type: correlated
    publisher-returns: true
```

Đây là ví dụ cấu hình chung, cần chỉnh theo Spring Boot/Spring AMQP phiên bản đang dùng. `acknowledge-mode: auto` của Spring **không phải AMQP `autoAck=true`**: container thường ACK sau khi listener hoàn thành thành công, còn lỗi sẽ được xử lý theo cấu hình container/error handler. Nếu chọn `MANUAL`, chính ứng dụng phải gửi `basicAck/basicNack` trên đúng channel và đúng delivery tag.

`publisher-confirm-type: correlated` không tự tạo queue hoặc đảm bảo consumer đã commit. Muốn biết publish không route được, cần cấu hình mandatory returns và callback xử lý phù hợp.

## 8. Điều gì xảy ra khi consumer hoặc queue gặp lỗi?

### 8.1. Một consumer trong nhóm worker bị mất connection

Giả sử có ba Billing consumer trên `billing.jobs`. Khi một consumer mất connection:

- Broker dừng giao mới cho consumer đó; các consumer khác còn khỏe có thể tiếp tục nhận việc từ queue.
- Delivery chưa được broker ghi nhận ACK trên connection/channel bị mất có thể được **redeliver**.
- Message đã được xử lý ở database nhưng ACK bị mất có thể được xử lý lại bởi consumer khác, vì vậy cần **idempotency**.
- Nếu toàn bộ consumer Billing đều mất, queue tiếp tục giữ backlog theo chính sách lưu trữ/TTL/length limit, còn Audit queue có thể vẫn hoạt động.

Với một queue, **thêm consumer giúp tăng khả năng tiếp tục xử lý khi worker hỏng** nhưng không thay thế replication của queue hoặc khôi phục dữ liệu khi node chứa queue gặp sự cố.

### 8.2. Một queue subscriber tạm ngừng tiêu thụ

Nếu Audit consumer dừng, message vẫn có thể được route vào `audit.jobs` nếu queue còn tồn tại và binding khớp. Billing tiếp tục ACK trên `billing.jobs`. Tuy nhiên, audit backlog tăng dần và có thể chạm giới hạn queue hoặc resource alarm của node. Cần quản lý **TTL, giới hạn backlog, memory/disk monitoring và khả năng drain** của từng queue subscriber.

Một queue `autoDelete` hoặc `exclusive` có vòng đời khác queue durable bình thường; **không dùng queue tạm** nếu subscriber cần bắt kịp sự kiện phát sinh trong thời gian offline mà không có cơ chế khác.

### 8.3. Dead-letter và retry theo từng queue

RabbitMQ chỉ dead-letter message từ **queue** khi điều kiện tương ứng xảy ra, chẳng hạn consumer reject với `requeue=false` hoặc TTL/length/delivery-limit theo cấu hình. Vì Billing và Audit dùng queue riêng, mỗi queue có thể có **dead-letter exchange**, retry policy và lịch xử lý khác nhau.

Ví dụ:

- Billing không thể truy cập database: retry có kiểm soát, tránh hot loop.
- Audit gặp schema sai: đưa vào DLQ/quarantine riêng để điều tra.
- Billing ACK thành công không khiến lỗi Audit tự được khắc phục và cũng không xóa message khỏi Audit queue.

**Đừng nhầm việc một exchange route tới nhiều queue với việc broker tự retry cho mọi queue.** Routing xảy ra khi publish; retry/redelivery xảy ra theo kết quả delivery hoặc policy của từng queue.

### 8.4. Publisher confirm khác consumer ACK

| Tín hiệu | Thời điểm và bên phát | Cho biết điều gì? | Không bảo đảm |
| --- | --- | --- | --- |
| Publisher confirm | Broker → channel publisher | Kết quả broker xử lý publish theo semantics của queue/đường dữ liệu | Mọi consumer ở mọi queue đã hoàn tất |
| `basic.return` khi mandatory | Broker → publisher | Message không route được tới queue theo điều kiện mandatory | Consumer đã xử lý nghiệp vụ |
| Consumer ACK | Consumer → broker | Delivery tương ứng trên một queue đã được consumer xác nhận | Delivery ở queue khác cũng đã ACK |
| Consumer NACK/reject | Consumer → broker | Consumer từ chối delivery với lựa chọn requeue hoặc không | Message tự động đến DLQ nếu không có DLX/binding phù hợp |

Một lần publish fan-out tới ba queue có thể nhận **một dòng publisher confirm theo publish**, thay vì ba xác nhận nghiệp vụ của ba consumer. Muốn biết cả Billing, Audit, Analytics đã xử lý xong, ứng dụng phải thiết kế **theo dõi kết quả nghiệp vụ** riêng cho từng subscriber; publisher confirm không cung cấp “business completion barrier”.

## 9. Hiệu năng, thứ tự, quorum queue và vận hành cụm

### 9.1. Tăng consumer và tăng queue có chi phí khác nhau

**Tăng consumer cùng queue** thường tăng khả năng xử lý đồng thời và số connection/channel/consumer; queue vẫn cần phục vụ nhiều delivery trên đường dữ liệu của nó. Khi queue leader, disk, network hoặc downstream bị nghẽn, tăng worker có thể không giúp thêm.

**Tăng queue cùng exchange** tạo thêm bản message lưu/giao cho mỗi binding khớp, nghĩa là tăng message count, ổ đĩa, replication traffic và các consumer riêng. Điều này cho phép cô lập nhu cầu Billing/Audit/Analytics, nhưng có thể làm tăng tải RabbitMQ. Không nên tạo một queue cho **mỗi instance** của cùng một dịch vụ khi mục tiêu chỉ là chia việc, bởi như vậy mỗi instance có thể xử lý cùng event một lần.

### 9.2. Một queue và thứ tự xử lý

Nếu yêu cầu **đơn hàng cùng `orderId` phải xử lý đúng thứ tự**, nhiều consumer trên cùng queue có thể gây tranh chấp. Dù queue giao M1 trước M2, M2 vẫn có thể hoàn thành sớm. Biện pháp có thể gồm single active consumer, prefetch được kiểm soát, partition theo khóa nghiệp vụ và kiểm tra version/sequence trên consumer.

Trong mô hình **nhiều queue**, Billing và Analytics có thể nhìn cùng event nhưng hoàn tất **ở thời điểm khác nhau**. Không có thứ tự toàn cục giữa các queue; tránh thiết kế trong đó Audit bắt buộc ghi xong trước khi Billing tiếp tục chỉ bằng việc hai queue cùng nhận một event.

### 9.3. Cluster không đồng nghĩa mọi queue có bản sao dữ liệu

RabbitMQ cluster gồm nhiều node và chia sẻ thông tin topology theo kiến trúc broker, nhưng dữ liệu message **không tự nhân bản tới mọi node** chỉ vì có nhiều node.

- **Classic queue** thông thường lưu dữ liệu của queue tại một node theo triển khai và cấu hình liên quan.
- **Quorum queue** dùng replication/đồng thuận Raft giữa các thành viên, cần **đa số thành viên** hoạt động cho các thao tác yêu cầu quorum; có chi phí CPU/network/disk khác classic queue.
- **Thêm consumer** không biến classic queue thành replicated queue.
- **Thêm nhiều queue cùng exchange** không làm các queue đó tự chia sẻ cùng một bản dữ liệu replicated.

Ví dụ Billing dùng quorum queue ba thành viên và Audit dùng classic queue. Khi một node lỗi, **khả năng phục vụ của hai queue có thể khác nhau**. Cần quan sát leader, vị trí thành viên, quorum health, disk alarms và trạng thái reconnect, thay vì chỉ kiểm tra số consumer.

### 9.4. Bảo mật và phạm vi nhận dữ liệu

Một binding mới đến queue Audit có thể khiến **thêm nhóm người/dịch vụ tiếp cận body và headers** của event. Không gửi mật khẩu, token hoặc dữ liệu cá nhân không cần thiết vào message; tách user/vhost/permissions theo yêu cầu và giới hạn quyền `configure`, `write`, `read` phù hợp.

Đặc biệt, một fanout exchange có thể khiến mọi queue đã bind nhận **tất cả message**, kể cả sự kiện không thuộc phạm vi xử lý dự kiến. Nếu dữ liệu có độ nhạy cao, dùng topic/direct với binding chặt chẽ, kiểm tra contract trước khi thêm subscriber và bảo vệ DLQ, log, backup của từng queue.

## 10. Runbook quan sát topology và xử lý sự cố

Các lệnh sau chạy tại môi trường có RabbitMQ CLI và quyền phù hợp:

```bash
# Danh sách exchange và loại exchange trong vhost mặc định.
rabbitmqctl list_exchanges -p / name type durable

# Kiểm tra source, destination và routing key của binding.
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Đếm backlog và consumer của TỪNG queue.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Kiểm tra kết nối và số channel.
rabbitmqctl list_connections name state channels

# Kiểm tra node/cluster khi có lỗi tải hoặc failover.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Các cột CLI có thể thay đổi theo RabbitMQ release; hãy đối chiếu lệnh của phiên bản đang chạy. Công cụ Management (nếu được bật) có thể hiển thị số consumer, queue depth, throughput, bindings, redelivery và resource alarms. **Không cần đọc toàn bộ payload production** chỉ để xác định số queue hay số consumer.

### Khi publisher gửi nhưng Billing không nhận

1. Xác định publisher gửi đúng **exchange**, **routing key** và **vhost** chưa.
2. Đọc loại exchange và **binding tới `billing.jobs`**. Với topic, kiểm tra `orders.*` khác `orders.#`.
3. Kiểm tra `billing.jobs` có tồn tại, có consumer, có backlog `ready` hay `unacknowledged`.
4. Kiểm tra listener log, decode/validation, ACK, DLQ/retry. Một queue có `messages_ready=0` có thể là do consumer xử lý rất nhanh.
5. Kiểm tra publisher return và confirms: không nên suy ra routing thành công chỉ vì method publish trả về.

### Khi mỗi instance xử lý cùng event, dù mong mỗi event chỉ một worker xử lý

Kiểm tra các instance có **đang subscribe các queue riêng** cùng bind tới exchange không. Nếu mỗi pod tạo `billing.jobs.pod-1`, `billing.jobs.pod-2`, `billing.jobs.pod-3` và ba queue đều nhận `orders.created`, thì **đây là fan-out tới ba queue**, không phải competing consumers.

Giải pháp thường là để tất cả Billing instance subscribe **cùng một queue ổn định** `billing.jobs`; vẫn cần idempotency vì redelivery/publisher retry.

### Khi một queue đầy làm cả broker chậm

Với nhiều queue subscriber, một queue tồn đọng có thể làm tăng disk/memory pressure, áp dụng flow control hoặc gây resource alarms. Xác định queue có tốc độ publish lớn hơn tốc độ ACK, queue nào thiếu consumer, queue nào có `unacknowledged` tăng, và policy TTL/length phù hợp. Có thể cần scale đúng nhóm consumer, tối ưu downstream hoặc áp dụng giới hạn tải, không mặc định thêm queue sẽ giải quyết nghẽn.

## 11. Chọn topology bằng một số tình huống

| Nhu cầu | Topology thường phù hợp | Lý do |
| --- | --- | --- |
| 8 worker xử lý các job tạo thumbnail giống nhau | **Một queue, 8 consumer** | Mỗi job thường chỉ cần một worker xử lý tại một thời điểm |
| Billing, Audit và Analytics đều cần event đơn hàng | **Ba queue cùng exchange**, mỗi nhóm có consumer riêng | Mỗi subscriber cần nhận và ACK độc lập |
| Billing cần tăng từ 2 lên 6 pod | Giữ **một queue Billing**, tăng consumer | Scale năng lực xử lý mà không fan-out sáu lần |
| Notification cần theo dõi `orders.created` mà không ảnh hưởng Billing | **Queue Notification mới**, binding thích hợp | Thêm trách nhiệm độc lập |
| Cần xử lý sự kiện theo thứ tự từng tài khoản | Partition theo khóa / single active consumer hoặc kiểm soát concurrency | Giảm race condition và bảo vệ thứ tự theo hợp đồng |
| Audit có nguy cơ backlog lớn hơn các nhóm khác | Queue Audit riêng, giới hạn backlog và scale Audit | Cô lập tốc độ xử lý và chính sách retry/DLQ |
| Cần chịu lỗi node khi lưu tác vụ quan trọng | Chọn loại queue phù hợp, ví dụ **quorum queue** | Năng lực chịu lỗi dữ liệu được xác định ở tầng queue, không chỉ số worker |

## 12. Bài tập tình huống

**Tình huống A — Ba pod Billing:** ba pod cùng gọi `basicConsume("billing.jobs", false, ...)`. Order Service publish một event và binding đưa message tới `billing.jobs`. Có bao nhiêu queue nhận message? Có bao nhiêu pod thường xử lý một delivery? Nếu pod đang xử lý bị mất kết nối trước ACK, điều gì có thể xảy ra?

**Tình huống B — Ba queue Billing:** mỗi pod Billing có queue riêng và cả ba queue bind với routing key `orders.created`. Tại sao một event được xử lý tại cả ba pod? Nên đổi gì nếu yêu cầu là “mỗi event tạo hóa đơn đúng một lần ở cấp nghiệp vụ”?

**Tình huống C — Audit chậm:** Billing ACK xong 10.000 event, Audit không có consumer trong một giờ. Backlog của Billing và Audit có phải cùng một bộ đếm không? Khi Audit bắt đầu lại, message có còn không nếu queue durable, message persistent và không vi phạm TTL/limit?

**Tình huống D — Topic binding:** Analytics queue bind `orders.#`, Billing bind `orders.created`. Publisher gửi `orders.created.eu`. Queue nào nhận? Có thể sửa routing bằng cách tăng consumer Billing không?

**Tình huống E — Không có duplicate từ binding nhưng vẫn có duplicate delivery:** một queue có hai binding đều khớp. Consumer nhận cùng event hai lần khi publisher mất connection và retry. Phân biệt nguồn trùng do nhiều binding với do hai lần publish hoặc redelivery.

**Tình huống F — Cluster 3 node:** Billing có quorum queue ba thành viên, Audit có classic queue; một node mất. Vì sao trạng thái Billing/Audit có thể khác dù cả hai nhận từ cùng exchange? Thêm consumer Audit có khắc phục việc node giữ classic queue hỏng không?

**Tình huống G — Bảo mật:** queue Notification mới được bind bằng `orders.#` để gửi SMS, nhưng publisher đồng thời phát các event đơn hàng có dữ liệu không cần cho Notification. Bạn cần thay đổi contract, binding và quyền thế nào để tránh mở rộng bề mặt lộ dữ liệu?

## 13. Câu hỏi tự kiểm tra

1. Vì sao **một queue với bốn consumer** không giống **bốn queue với mỗi queue một consumer**?
2. Ai quyết định message vào queue nào: exchange/binding hay consumer? Ai quyết định worker nào nhận delivery từ queue?
3. Trong topic exchange, `orders.*` và `orders.#` có khác nhau thế nào?
4. Có chắc RabbitMQ giao message **round-robin** đều tuyệt đối cho các consumer cùng queue không? Prefetch ảnh hưởng ra sao?
5. Khi cùng một message được route vào hai queue, ACK ở queue A có xóa message khỏi queue B không?
6. Vì sao message được route qua hai binding khác nhau tới **cùng một queue** không nhất thiết tạo hai bản trong queue?
7. Publisher confirm, mandatory return và consumer ACK giải quyết những bài toán riêng nào?
8. Trong Spring AMQP, `concurrency=3` trên ba pod tạo bao nhiêu consumer nếu mỗi pod đều chạy cùng listener?
9. Tăng số queue cùng exchange giúp scale loại công việc nào, và khiến resource usage tăng như thế nào?
10. Khi thứ tự xử lý là ràng buộc nghiệp vụ, nên cân nhắc những giới hạn nào trước khi tăng concurrency?
11. Quorum queue giải quyết rủi ro nào mà nhiều consumer hoặc nhiều binding không giải quyết được?
12. Retry, dead-letter, TTL và consumer idempotency cần gắn với **queue** hay với **exchange** trong vận hành?

## 14. Ghi nhớ

**Nhiều consumer cùng một queue** là mô hình **chia một luồng công việc** cho các worker có trách nhiệm tương đương; mỗi lần delivery được gửi tới một consumer, nhưng message có thể được giao lại nên vẫn cần idempotency. **Nhiều queue cùng một exchange** là mô hình **phân phối sự kiện đến các nhóm subscriber độc lập**; mỗi queue có backlog, ACK, retry/DLQ và giới hạn tải của riêng mình nếu binding khớp. Hai mô hình có thể kết hợp: **mỗi nhóm nghiệp vụ sở hữu queue riêng, mỗi queue được scale bằng nhiều consumer**.

Thiết kế đúng phải bắt đầu từ trách nhiệm xử lý và hợp đồng event, sau đó mới chọn exchange type, routing key, binding, số queue và mức độ song song. Publisher confirms, consumer acknowledgements, prefetch, idempotency, dead-letter, quorum queue, phân quyền và giám sát giúp hệ thống RabbitMQ duy trì độ tin cậy khi thực tế xuất hiện lỗi mạng, retry, backlog hoặc node failover.
