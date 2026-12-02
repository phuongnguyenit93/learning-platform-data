# Tách queue theo dịch vụ để mỗi bên nhận đủ sự kiện

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **nhiều consumer trên cùng một queue** với **nhiều queue độc lập cùng nhận sự kiện từ một exchange**.
- Thiết kế topology RabbitMQ để Billing, Notification và Analytics nhận **đủ những loại sự kiện mà mỗi bên đăng ký**, không tranh nhau mất message.
- Chọn binding chính xác hoặc wildcard của **topic exchange**, sử dụng **fanout exchange** khi mọi nhóm thực sự muốn nhận toàn bộ sự kiện.
- Thực hành khai báo exchange, queue và binding bằng **RabbitMQ Java Client** và **Spring AMQP**, quan sát một lần publish đi tới nhiều queue.
- Hiểu những giới hạn của bảo đảm phân phối: queue phải tồn tại đúng thời điểm, publisher confirm khác consumer acknowledgement, redelivery có thể tạo xử lý trùng, và queue riêng không tự tạo khả năng replay lịch sử.
- Lập kế hoạch thêm consumer group, mở rộng số instance, triển khai schema mới và vận hành retry/dead-letter, quorum queue, bảo mật và giới hạn tải.

## 1. Bài toán: một sự kiện, nhiều bên cần biết

Trong hệ thống thương mại điện tử, **Order Service** ghi nhận đơn hàng thành công và phát sự kiện `commerce.order.created.v1`. Có ba dịch vụ độc lập cần xử lý:

1. **Billing Service:** tạo hóa đơn dựa trên `orderId` và số tiền.
2. **Notification Service:** gửi email hoặc thông báo cho khách hàng.
3. **Analytics Service:** cập nhật báo cáo tổng hợp về đơn hàng.

Mỗi dịch vụ có mục đích và thời gian xử lý khác nhau. Billing có thể tạm ngừng vì database bảo trì; Notification vẫn cần hoạt động; Analytics có thể cần tiêu thụ khối lượng lớn theo lô.

**Yêu cầu nghiệp vụ:** khi một sự kiện `order.created` được publish hợp lệ, cả ba **nhóm xử lý** phải có cơ hội nhận và xử lý bản tin đó một cách độc lập, theo hợp đồng đăng ký của mình. Không được để Billing lấy một bản tin rồi khiến Notification hoặc Analytics không còn bản tin để đọc.

Điểm dễ nhầm nằm ở cách RabbitMQ vận hành một queue. **Queue là nơi lưu và phân phối delivery cho các consumer của chính queue đó.** Nếu nhiều consumer cùng đọc một queue, chúng thường **chia nhau công việc**, không nhận một bản sao riêng cho từng consumer.

## 2. Thiết kế sai: ba dịch vụ cùng đọc một queue

Giả sử publisher gửi message qua exchange rồi RabbitMQ đặt message vào một queue `lab.shared.order-events`. Billing, Notification và Analytics đều consume từ queue này:

```mermaid
flowchart LR
    P["Order Service"] --> E{"Exchange"}
    E --> Q[("lab.shared.order-events")]
    Q --> B["Billing"]
    Q --> N["Notification"]
    Q --> A["Analytics"]
```

Trong mô hình này, ba dịch vụ là **competing consumers**. Với mỗi delivery, RabbitMQ thường giao message cho **một consumer** trong số các consumer đang có khả năng nhận. Ví dụ:

| Event được đưa vào queue | Consumer nhận ở lần giao đầu tiên | Hệ quả |
|---|---|---|
| `evt-101` | Billing | Notification và Analytics không tự có bản sao |
| `evt-102` | Notification | Billing và Analytics không tự có bản sao |
| `evt-103` | Analytics | Billing và Notification không tự có bản sao |

Bảng chỉ minh họa một kết quả có thể xảy ra, **không khẳng định RabbitMQ chia chính xác luân phiên** giữa ba consumer. Thứ tự giao phụ thuộc trạng thái consumer, prefetch, acknowledgement và tải thực tế.

Nếu Billing nhận `evt-101` và ack sau khi lập hóa đơn, message được xem là đã xử lý đối với **queue chung**. Notification không thể quay lại queue đó để lấy một “bản sao dành riêng cho Notification” của cùng delivery.

**Không nên chữa bằng cách cho các consumer `basicNack(requeue=true)` sau khi xử lý để “nhường cho bên khác”.** Broker có thể giao lại cho một consumer bất kỳ, tạo vòng lặp, duplicate side effect và backlog. Requeue là cơ chế xử lý thất bại/tái giao, không phải pub/sub theo nhóm.

### Khi nào một queue với nhiều consumer là đúng?

Khi nhiều instance **cùng đảm nhận một nhiệm vụ**. Ví dụ ba instance của Billing Service cùng đọc queue `lab.billing.order-created` để chia tải lập hóa đơn. Mỗi message chỉ cần **một instance** lập hóa đơn, nhưng toàn bộ nhóm Billing vẫn xử lý mọi job được đưa đến queue của nhóm theo chế độ phân phối phù hợp.

```mermaid
flowchart LR
    Q[("lab.billing.order-created")] --> B1["Billing instance 1"]
    Q --> B2["Billing instance 2"]
    Q --> B3["Billing instance 3"]
```

**Một queue cho mỗi nhóm nhiệm vụ; nhiều instance có thể cùng phục vụ queue đó.** Quy tắc này khác với việc tạo một queue riêng cho **mỗi instance**: mỗi instance có queue riêng sẽ khiến một sự kiện có thể bị xử lý lặp ở toàn bộ instance nếu tất cả queue cùng được binding.

## 3. Thiết kế đúng: mỗi dịch vụ/consumer group một queue

Ta tạo một **topic exchange** có tên `lab.topology.events` và ba queue riêng:

- `lab.billing.order-created` dành cho nhóm Billing.
- `lab.notification.order-events` dành cho nhóm Notification.
- `lab.analytics.commerce-events` dành cho nhóm Analytics.

Mỗi queue có **binding riêng** vào cùng exchange:

```mermaid
flowchart LR
    P["Order Service<br/>publisher"] -->|"commerce.order.created.v1"| E{"Topic exchange<br/>lab.topology.events"}
    E -->|"commerce.order.created.v1"| QB[("lab.billing.order-created")]
    E -->|"commerce.order.*.v1"| QN[("lab.notification.order-events")]
    E -->|"commerce.#"| QA[("lab.analytics.commerce-events")]
    QB --> B["Billing instances"]
    QN --> N["Notification instances"]
    QA --> A["Analytics instances"]
```

**Một lần publish** với routing key `commerce.order.created.v1` khớp cả ba binding. Broker định tuyến sự kiện đến **từng queue phù hợp**. Mỗi nhóm xử lý có backlog, trạng thái ack và số consumer độc lập với nhóm khác.

### So sánh hai topology

| Tiêu chí | Một queue chung cho ba dịch vụ | Ba queue cho ba consumer group |
|---|---|---|
| Ai được giao một message? | Thường chỉ một consumer của queue | Mỗi queue phù hợp có một bản sao |
| Billing xử lý xong và ack | Message hoàn tất trong queue chung | Chỉ hoàn tất delivery trong queue Billing |
| Notification tạm ngừng | Dịch vụ khác có thể nhận message mà Notification cần | Queue Notification giữ backlog riêng theo giới hạn/cấu hình |
| Analytics muốn thêm worker | Worker mới tranh nhau đọc cùng queue chung, sai cách phân nhiệm vụ | Thêm worker vào **queue Analytics** để chia tải đúng nhóm |
| Mỗi nhóm cần chính sách retry/DLQ riêng | Khó tách vì chỉ một queue | Dễ quản trị riêng từng queue |
| Tài nguyên lưu trữ | Một queue | Nhiều queue có bản sao logical của message, tăng chi phí |
| Mở rộng nhóm mới | Không tự có bản sao các event | Tạo queue/binding mới cho những event **sắp đến** |

Việc có queue riêng **không tự bảo đảm** mọi sự kiện đã được xử lý. Nó tạo **ranh giới phân phối độc lập**; độ tin cậy còn phụ thuộc việc exchange/binding đã tồn tại đúng thời điểm, tình trạng broker, queue type, publisher confirm, acknowledgement, retry và khả năng xử lý trùng.

### Một message khớp hai binding của cùng queue có bị nhân đôi không?

Ví dụ `lab.notification.order-events` được bind bằng cả `commerce.order.*.v1` và `commerce.order.created.v1`. Khi publisher gửi `commerce.order.created.v1` **một lần**, RabbitMQ thông thường **không đặt hai bản sao vào cùng một queue chỉ vì cả hai binding đều khớp**.

Điều đó khác với publisher publish hai lần, producer retry sau khi chưa nhận confirm, hoặc consumer bị redelivery sau mất kết nối. Các trường hợp này **vẫn có thể dẫn đến message trùng hoặc xử lý trùng**.

## 4. Chọn exchange và binding theo nhu cầu từng dịch vụ

### 4.1. Topic khi các nhóm đăng ký các tập sự kiện khác nhau

Đối với topology trên, quy ước routing key:

```text
<domain>.<entity>.<event>.<schemaVersion>
commerce.order.created.v1
commerce.order.cancelled.v1
commerce.payment.failed.v1
```

Trong **topic exchange**:

- `*` khớp **đúng một thành phần** giữa các dấu chấm.
- `#` khớp **không hoặc nhiều thành phần**.
- Một binding không có wildcard khớp chính xác chuỗi routing key.

| Routing key được publish | Binding Billing `commerce.order.created.v1` | Binding Notification `commerce.order.*.v1` | Binding Analytics `commerce.#` |
|---|:---:|:---:|:---:|
| `commerce.order.created.v1` | ✓ | ✓ | ✓ |
| `commerce.order.cancelled.v1` | – | ✓ | ✓ |
| `commerce.payment.failed.v1` | – | – | ✓ |
| `commerce.order.created.v2` | – | – | ✓ |
| `commerce.order.fulfillment.shipped.v1` | – | – | ✓ |
| `warehouse.stock.low.v1` | – | – | – |

Binding `commerce.order.*.v1` **không** khớp key `commerce.order.fulfillment.shipped.v1` vì key đó có thêm một thành phần. Binding `commerce.#` rộng hơn và **có thể đưa V2 đến Analytics**, ngay cả khi Analytics chưa hỗ trợ schema V2. Mỗi nhóm chỉ nên bind những loại message mà code của nhóm có khả năng đọc và xử lý đúng.

### 4.2. Fanout khi mọi nhóm thực sự muốn tất cả sự kiện

Nếu **mọi consumer group** phải nhận **tất cả message** publish vào exchange, dùng **fanout exchange** đơn giản hơn: fanout bỏ qua routing key và đưa mỗi lần publish vào tất cả queue được binding.

```mermaid
flowchart LR
    P["Publisher"] --> E{"Fanout exchange"}
    E --> QB[("Queue nhóm B")]
    E --> QN[("Queue nhóm N")]
    E --> QA[("Queue nhóm A")]
```

Vẫn cần **một queue mỗi nhóm**. Fanout không tự chuyển một queue chung thành ba đường nhận độc lập. Nếu về sau chỉ một số nhóm cần một loại sự kiện, fanout có thể tạo lưu lượng và backlog dư thừa; khi đó **topic/direct** phù hợp hơn để lọc từ exchange.

### 4.3. Direct và default exchange có thay thế được không?

**Direct exchange** so khớp chính xác routing key với binding key, nhưng **cũng có thể định tuyến đến nhiều queue** khi các queue đó bind cùng key. Vì vậy, tách queue theo nhóm không đòi hỏi bắt buộc phải dùng fanout/topic. Chọn direct nếu các loại event ít và mỗi nhóm đăng ký các key cụ thể.

**Default exchange** tên rỗng `""` định tuyến theo **tên queue**. Nó hữu ích để gửi trực tiếp một queue đã biết, nhưng làm producer phụ thuộc vào tên queue; không thích hợp bằng named exchange khi muốn thêm nhiều consumer group độc lập mà không sửa publisher.

## 5. Điều kiện để mỗi nhóm “nhận đủ” theo hợp đồng

Câu “mỗi dịch vụ nhận đủ sự kiện” cần được hiểu chính xác:

1. **Đúng loại event:** binding của mỗi nhóm phải bao phủ **tất cả và chỉ những loại sự kiện mà nhóm hỗ trợ**. Billing chỉ cần `order.created.v1`, không nhất thiết nhận cả `payment.failed.v1`.
2. **Đúng thời điểm:** queue và binding phải tồn tại **trước khi** event được publish nếu muốn nhận event đó qua queue thông thường. Tạo queue sau không làm broker tự gửi lại toàn bộ lịch sử.
3. **Đúng trạng thái delivery:** publisher cần quan sát confirms/returns; consumer xử lý và ack có kiểm soát. Message có thể được giao lại nếu chưa ack.
4. **Đúng hợp đồng dữ liệu:** body byte/JSON, content type, schema version và ý nghĩa nghiệp vụ phải được publisher/consumer thống nhất.
5. **Đúng khả năng chịu lỗi:** queue type, durability, persistence và cluster phải đáp ứng yêu cầu dữ liệu.
6. **Đúng giới hạn vận hành:** backlog, TTL, queue length, overflow, retry và dead-letter không được làm mất dữ liệu trái với cam kết nghiệp vụ.

Đặc biệt, **RabbitMQ queue thông thường không phải kho sự kiện replay vô hạn**. Khi Billing tạo queue mới sau một tuần, Billing không tự nhận các event đã publish trước đó. Nếu cần lịch sử, phải có **nguồn phát lại có chủ đích** như event store, transactional outbox lưu đủ dữ liệu, hoặc cơ chế stream có retention và offset phù hợp; đừng suy luận từ việc tạo binding mới.

### Sơ đồ thời điểm

```mermaid
sequenceDiagram
    participant O as Order Service
    participant E as Exchange
    participant B as Billing queue
    participant N as Notification queue
    participant A as Analytics queue
    Note over E,A: Các queue/binding đã tồn tại trước khi publish
    O->>E: Publish evt-101 / order.created.v1
    E->>B: Bản sao dành cho Billing
    E->>N: Bản sao dành cho Notification
    E->>A: Bản sao dành cho Analytics
    Note over B,A: Mỗi queue lưu và giao message độc lập
    Note over B: Billing tạm ngừng -> backlog ở queue Billing
    Note over N: Notification ack không xóa message ở Billing/Analytics
```

**Không nhầm ack giữa các queue:** consumer Notification ack delivery trong queue Notification **không làm mất** delivery tương ứng trong queue Billing hoặc Analytics.

## 6. Thực hành với RabbitMQ Java Client

Ví dụ sau sử dụng **RabbitMQ Java Client** (dependency `com.rabbitmq:amqp-client`) và AMQP 0-9-1. Giả sử RabbitMQ đang chạy tại `localhost:5672`, virtual host `rabbitmq_lab`, user `lab_student` đã được cấp quyền cấu hình, ghi, đọc trên các tài nguyên có tiền tố `lab.`. Mật khẩu được cấp qua biến môi trường `RABBITMQ_PASSWORD`.

**Mục đích:** khai báo một topic exchange, ba queue/binding, publish **một sự kiện** rồi đọc ở **từng queue** để kiểm chứng đường phân phối độc lập.

### 6.1. Một lần publish, ba queue nhận

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public class PerServiceQueuesLab {
    private static final String EXCHANGE = "lab.topology.events";
    private static final String BILLING = "lab.billing.order-created";
    private static final String NOTIFICATION = "lab.notification.order-events";
    private static final String ANALYTICS = "lab.analytics.commerce-events";
    private static final String KEY = "commerce.order.created.v1";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Topology: một exchange và ba queue độc lập.
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(BILLING, true, false, false, null);
            channel.queueDeclare(NOTIFICATION, true, false, false, null);
            channel.queueDeclare(ANALYTICS, true, false, false, null);

            channel.queueBind(
                    BILLING, EXCHANGE, "commerce.order.created.v1");
            channel.queueBind(
                    NOTIFICATION, EXCHANGE, "commerce.order.*.v1");
            channel.queueBind(ANALYTICS, EXCHANGE, "commerce.#");

            // Dùng mandatory để biết nếu không queue nào nhận message.
            channel.addReturnListener((code, text, exchange, routingKey,
                    properties, body) ->
                    System.err.println("Unroutable: " + routingKey
                            + ", reason: " + text));

            String event = """
                    {"eventId":"evt-101",
                     "orderId":"ord-9001",
                     "schemaVersion":1,
                     "totalVnd":125000}
                    """;
            byte[] body = event.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId("evt-101")
                            .deliveryMode(2)
                            .build();

            channel.confirmSelect();
            channel.basicPublish(EXCHANGE, KEY, true, props, body);
            channel.waitForConfirmsOrDie(5_000);

            // DEMO: ba lần đọc ở ba queue khác nhau.
            readOneAndAck(channel, BILLING);
            readOneAndAck(channel, NOTIFICATION);
            readOneAndAck(channel, ANALYTICS);
        }
    }

    private static void readOneAndAck(
            Channel channel, String queue) throws Exception {
        GetResponse received = channel.basicGet(queue, false);
        if (received == null) {
            System.out.println(queue + " khong co message ready");
            return;
        }

        String text = new String(
                received.getBody(), StandardCharsets.UTF_8);
        System.out.println(queue + " nhan: " + text);

        // Chỉ ack sau khi phần xử lý minh họa đã hoàn thành.
        channel.basicAck(
                received.getEnvelope().getDeliveryTag(), false);
    }
}
```

**Giải thích:**

1. `exchangeDeclare(..., TOPIC, true)` tạo **topic exchange** bền vững. Ba queue có tên khác nhau và được khai báo durable trong ví dụ.
2. `queueBind` khai báo **ba quy tắc đăng ký** cho ba nhóm. Cả ba cùng khớp `commerce.order.created.v1`.
3. `basicPublish(EXCHANGE, KEY, true, ...)` gửi **một lần** với routing key cụ thể. Cờ `mandatory=true` cho phép nhận `basic.return` nếu message không được route tới queue nào theo đường định tuyến áp dụng.
4. `waitForConfirmsOrDie` đợi **publisher confirm**, không chứng minh consumer đã hoàn thành nghiệp vụ và cũng không thay thế xử lý returned-message.
5. `basicGet(queue, false)` đọc ở chế độ **manual acknowledgement**. Việc ack queue Billing không xóa bản sao ở queue Notification/Analytics.

**Kết quả mong đợi trong lab sạch:** mỗi queue có một message mới từ lần publish này. Nếu queue đã có message từ lần thử trước, `basicGet` có thể đọc bản tin cũ trước; khi chạy code nhiều lần, tổng số message và thứ tự quan sát có thể khác. Ví dụ này **không phải giao thức đồng bộ yêu cầu-trả lời** và không khẳng định message vừa publish chính là message tiếp theo được đọc ở từng queue.

Trong production, **không để publisher trực tiếp consume và ack thay các dịch vụ khác** như phần demo. Mỗi dịch vụ triển khai consumer riêng, xác thực bằng credential của mình và chịu trách nhiệm xử lý, ack/retry, dead-letter cho queue của nhóm đó.

### 6.2. Kiểm chứng trên broker và dừng riêng một nhóm

Nếu broker lab ở container `rabbitmq-lab`, sau khi khai báo topology, có thể quan sát:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name destination_kind routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages_ready messages_unacknowledged consumers
```

Để quan sát backlog độc lập, hãy chạy **các consumer trong chương trình/dịch vụ riêng** thay vì dùng `readOneAndAck` ở đoạn demo, sau đó tắt **chỉ** consumer Notification và tiếp tục publish event phù hợp:

- Queue Notification có thể tăng số `messages_ready` vì không có consumer nhận/ack.
- Billing và Analytics vẫn có thể nhận/ack bình thường nếu hệ thống khỏe.
- Khi Notification hoạt động trở lại, nó xử lý backlog của **queue Notification**, không lấy lại từ queue Billing.

Kết quả phụ thuộc TTL, max length, overflow, DLX, tình trạng broker và cấu hình queue. **Queue tách riêng không đồng nghĩa backlog được giữ vô hạn.**

### 6.3. Nếu muốn consumer chạy liên tục?

Java Client có API `basicConsume` để đăng ký consumer thay vì gọi `basicGet` liên tục. Trên queue nhóm Billing, ví dụ khái niệm:

```java
channel.basicQos(10);
channel.basicConsume(
        "lab.billing.order-created",
        false, // manual acknowledgement
        (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            try {
                String json = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);
                // Parse JSON, validate, xử lý có idempotency, commit dữ liệu.
                System.out.println("Billing event: " + json);
                channel.basicAck(tag, false);
            } catch (Exception processingFailure) {
                // Không requeue vô hạn một payload luôn sai.
                channel.basicReject(tag, false);
            }
        },
        consumerTag -> System.out.println(
                "Billing consumer cancelled: " + consumerTag)
);
```

Đây là **đoạn minh họa nằm trong vòng đời một channel đang mở**, không phải chương trình độc lập hoàn chỉnh. Khi consumer đăng ký, ứng dụng phải giữ connection/channel sống, quản lý shutdown và phục hồi sau lỗi. `basicQos(10)` giới hạn delivery chưa được ack theo phạm vi QoS mà client/broker áp dụng; cần hiệu chỉnh cùng concurrency và tải xử lý.

Trong ví dụ, `basicReject(tag, false)` từ chối và **không requeue**; message chỉ đến DLQ khi queue có **dead-letter exchange** phù hợp. Trong ứng dụng thực tế phải phân biệt lỗi tạm thời (có thể retry/backoff) với lỗi schema vĩnh viễn (reject/dead-letter có kiểm soát), không xử lý mọi exception theo cùng một cách.

## 7. Spring AMQP: mỗi dịch vụ có queue và listener riêng

Spring Boot với `spring-boot-starter-amqp` có thể biểu diễn exchange/queue/binding bằng bean. Ví dụ cấu hình sau tạo **một topology dùng chung về mặt broker** nhưng giữ **queue riêng theo trách nhiệm nghiệp vụ**.

### 7.1. Khai báo topology

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderEventTopology {
    @Bean
    Declarables eventSubscriptions() {
        TopicExchange exchange =
                new TopicExchange("lab.topology.events", true, false);

        Queue billing =
                QueueBuilder.durable("lab.billing.order-created").build();
        Queue notification =
                QueueBuilder.durable("lab.notification.order-events").build();
        Queue analytics =
                QueueBuilder.durable("lab.analytics.commerce-events").build();

        return new Declarables(
                exchange, billing, notification, analytics,
                BindingBuilder.bind(billing).to(exchange)
                        .with("commerce.order.created.v1"),
                BindingBuilder.bind(notification).to(exchange)
                        .with("commerce.order.*.v1"),
                BindingBuilder.bind(analytics).to(exchange)
                        .with("commerce.#")
        );
    }
}
```

Spring AMQP có thể dùng `RabbitAdmin` để khai báo `Declarables` khi connection được khởi tạo nếu chức năng tự động khai báo được bật/phù hợp. **Không nên nhân bản một bộ khai báo topology mâu thuẫn ở mọi dịch vụ**: hãy thống nhất chủ sở hữu topology hoặc đảm bảo mọi bên khai báo cùng thuộc tính. Một queue cùng tên được service khác khai báo với `durable`, queue type hoặc arguments không tương thích có thể khiến broker trả `PRECONDITION_FAILED` và đóng channel.

Trong vận hành, cấu hình này có thể thuộc một module triển khai topology riêng, hoặc được quản lý tập trung. **Từng consumer chỉ cần được cấp quyền đúng queue của nhóm**, không cần quyền khai báo/xóa mọi queue của hệ thống nếu hạ tầng đã tạo sẵn.

### 7.2. Publisher gửi sự kiện một lần

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderCreatedPublisher {
    private final RabbitTemplate template;

    OrderCreatedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publish(String eventId, String orderId) {
        // Demo: dữ liệu minh họa; production nên serialize từ DTO.
        String json = """
                {"eventId":"%s","orderId":"%s","schemaVersion":1}
                """.formatted(eventId, orderId);

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setMessageId(eventId);
        props.setType("commerce.order.created.v1");

        template.send(
                "lab.topology.events",
                "commerce.order.created.v1",
                new Message(
                        json.getBytes(StandardCharsets.UTF_8), props)
        );
    }
}
```

Đây là ví dụ minh họa API `RabbitTemplate.send`. **Không ghép JSON thủ công từ input chưa được kiểm soát trong production**: cần dùng serializer như Jackson để escape, validate, kiểm soát schema version và xử lý các ký tự đặc biệt đúng cách.

Nếu publisher cần bảo đảm trạng thái gửi, hãy cấu hình publisher confirms, returned-message callback khi phù hợp, timeout và cách retry an toàn; `send` không tự bảo đảm consumer Billing/Notification/Analytics đã xử lý.

### 7.3. Consumer Billing và Notification ở hai dịch vụ khác nhau

Ví dụ **trong ứng dụng Billing Service**:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingOrderListener {
    @RabbitListener(queues = "lab.billing.order-created")
    public void onOrderCreated(Message message) {
        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);
        // Production: parse/validate; chống trùng eventId; commit hóa đơn.
        System.out.println("Billing: " + json);
    }
}
```

Ví dụ **trong ứng dụng Notification Service**:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class NotificationOrderListener {
    @RabbitListener(queues = "lab.notification.order-events")
    public void onOrderEvent(Message message) {
        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);
        // Production: parse/validate loại event; gửi thông báo idempotent.
        System.out.println("Notification: " + json);
    }
}
```

Hai class listener được đặt ở **hai ứng dụng deploy riêng** trong mô hình thật. Nếu ghép vào cùng một ứng dụng demo, mỗi listener vẫn đọc **queue được chỉ rõ**, không phải cùng chia một queue. Thêm ba instance Billing Service chỉ làm tăng số consumer của `lab.billing.order-created`, **không tạo ba bản sao sự kiện cho Billing**.

Với acknowledgement mode mặc định **AUTO** trong Spring listener container, Spring thường ack sau khi listener hoàn tất thành công, và xử lý exception theo chính sách container/retry đã cấu hình. **AUTO của Spring không đồng nghĩa** AMQP `autoAck=true` (ack ngay khi giao). Với hệ thống có rủi ro dữ liệu, cần kiểm tra thời điểm commit DB, error handler, default requeue và DLX; nếu exception làm message bị requeue lặp vô hạn, hãy bổ sung retry có giới hạn và nhánh lỗi.

### 7.4. Cấu hình kết nối Spring Boot

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
```

Trong triển khai thực tế, mỗi dịch vụ nên dùng **tài khoản riêng**, được cấp quyền `read` trên queue của chính mình và những quyền cần thiết khác. Nếu Spring Boot chạy trong container khác RabbitMQ, `localhost` là container ứng dụng, nên thay bằng hostname RabbitMQ có thể định tuyến tới qua mạng nội bộ.

## 8. Thêm dịch vụ mới: queue mới không nhận tự động lịch sử cũ

Giả sử sau ba tháng, đội **Fraud Detection** muốn nhận mọi sự kiện tạo đơn để phát hiện giao dịch rủi ro. Thiết kế đúng cho một nhóm độc lập:

1. Tạo queue `lab.fraud.order-created` và binding `commerce.order.created.v1` từ `lab.topology.events`.
2. Triển khai Fraud consumer đọc **queue Fraud**, không đọc queue Billing.
3. Định nghĩa hợp đồng JSON/version và chính sách xử lý trùng cho Fraud.
4. Xác minh queue và binding đã tồn tại **trước thời điểm** cần nhận event mới.
5. Xác định có cần xử lý **sự kiện quá khứ** hay không.

**Quan trọng:** tạo queue/binding hôm nay **không làm RabbitMQ tự sao chép vào queue Fraud** các sự kiện mà exchange đã chuyển cho Billing ba tháng trước. Với classic/quorum queue đã ack và loại khỏi queue, không thể lấy lại lịch sử chỉ bằng thêm binding.

Nếu nghiệp vụ cần dữ liệu quá khứ:

- Xây dựng luồng **backfill** từ event store, cơ sở dữ liệu nghiệp vụ hoặc transactional outbox vẫn còn dữ liệu cần thiết.
- Hoặc dùng **RabbitMQ Streams**/nền tảng event log có retention và cơ chế đọc lại theo offset phù hợp, nếu bài toán yêu cầu replay lâu dài.
- Định nghĩa event ID và chính sách deduplicate khi **backfill chồng lên luồng sự kiện mới**.
- Xem xét thứ tự sự kiện, phân trang, checkpoint, giới hạn tốc độ và khả năng consumer nhận cùng một sự kiện hai lần.

Tách queue giải quyết **phân phối độc lập kể từ lúc queue/binding được thiết lập**, không tự giải quyết nhu cầu lịch sử.

## 9. Đảm bảo độ tin cậy riêng cho từng nhóm dịch vụ

### 9.1. Publisher confirm và returned message không thay thế nhau

Publisher cần biết thao tác gửi có được broker xác nhận không. **Publisher confirms** giúp biết broker đã xác nhận publish theo cơ chế và điều kiện của queue liên quan; tuy nhiên:

- Không chứng minh tất cả **dịch vụ nghiệp vụ đã xử lý** thông điệp.
- Không bảo đảm queue của **mọi nhóm mong đợi** đã tồn tại và được binding đúng.
- Không tự thay cho `mandatory`/return callback hoặc alternate exchange để xử lý thông điệp không định tuyến được.

**Tình huống quan trọng:** trong hệ thống ba nhóm, nếu binding Billing bị xóa nhầm nhưng Notification và Analytics vẫn có binding khớp, message vẫn **được route tới hai queue còn lại**. `mandatory=true` **không trả về** chỉ vì thiếu queue Billing, bởi message đã có ít nhất một đích hợp lệ. Muốn bảo đảm topology đúng, cần quản lý cấu hình và **kiểm thử/giám sát danh sách binding đích**, không chỉ dựa vào publisher confirm/return.

### 9.2. Mỗi queue có acknowledgement và vòng đời riêng

```mermaid
flowchart LR
    E{"Exchange"} --> QB[("Billing queue")]
    E --> QN[("Notification queue")]
    E --> QA[("Analytics queue")]
    QB --> B["Billing: xử lý + ack"]
    QN --> N["Notification: lỗi tạm thời"]
    QA --> A["Analytics: xử lý + ack"]
    N --> R["Retry có giới hạn<br/>hoặc DLQ Notification"]
```

Khi Billing và Analytics ack, bản sao trên queue tương ứng được xem là hoàn tất. Nếu Notification không ack trước khi connection/consumer bị mất, broker có thể **phân phối lại** delivery của queue Notification; hai queue kia không phải “quay lại từ đầu” chỉ vì Notification lỗi.

Việc xử lý sai schema, email gateway hết hạn hoặc database tạm thời lỗi cần chính sách riêng:

| Consumer group | Lỗi ví dụ | Xử lý gợi ý |
|---|---|---|
| Billing | Database tạm thời unavailable | Retry có backoff, giới hạn lần thử; idempotency trước khi lập hóa đơn |
| Notification | Email provider timeout | Retry có giới hạn; tránh gửi email trùng khi chưa rõ kết quả |
| Analytics | Schema version chưa hỗ trợ | Từ chối có kiểm soát, DLQ/luồng điều tra; không requeue ngay vô hạn |

Mỗi queue có thể cấu hình **dead-letter exchange (DLX)** và nhánh lỗi riêng, ví dụ `lab.billing.dlq` và `lab.notification.dlq`. Những queue này **không tự xuất hiện** khi code ném exception. Cần khai báo exchange/queue/binding và cấu hình chính sách dead-letter phù hợp.

### 9.3. Idempotency: nhận đủ không có nghĩa nhận đúng một lần

RabbitMQ thường được sử dụng với cách xử lý **at-least-once** khi ứng dụng cấu hình confirms/ack và retry phù hợp. Một event có thể bị gửi lại nếu producer không nhận confirm, hoặc delivery bị phát lại sau khi consumer xử lý nghiệp vụ nhưng mất kết nối trước ack.

Vì vậy:

- Publisher tạo `eventId` ổn định cho cùng một sự kiện nghiệp vụ.
- Mỗi consumer group lưu trạng thái xử lý theo khóa phù hợp, ví dụ `(consumerGroup, eventId)` hoặc bảng riêng từng dịch vụ.
- Đặt việc ghi dấu đã xử lý và thay đổi dữ liệu nghiệp vụ **trong cùng transaction** khi khả thi.
- Sau đó mới ack, theo chính sách của consumer.

**Không dùng một bảng dedupe toàn hệ thống chung cho cả Billing và Notification theo `eventId` nếu nó khiến Billing xử lý trước rồi Notification bị coi là “đã xử lý”.** Mỗi nhóm độc lập phải có khả năng xác định **chính nó** đã xử lý event hay chưa.

#### Ví dụ xử lý trùng theo nhóm

```text
eventId = evt-101
  Billing store:      (billing, evt-101)      -> đã lập hóa đơn
  Notification store: (notification, evt-101) -> đã gửi thông báo
  Analytics store:    (analytics, evt-101)    -> đã ghi nhận số liệu
```

Lưu trữ chống trùng cũng cần xét thời gian giữ dấu và chu kỳ replay để không bỏ qua event hợp lệ hoặc xử lý lại event cũ sau thời gian quá ngắn.

### 9.4. Khi cần chịu lỗi broker

Đối với tác vụ quan trọng, cân nhắc **quorum queue** cho từng nhóm phù hợp và triển khai trên cluster có đủ replica để đạt mục tiêu chịu lỗi. Ví dụ dùng Java Client để khai báo queue mới:

```java
channel.queueDeclare(
        "lab.billing.order-created.quorum",
        true, false, false,
        java.util.Map.of("x-queue-type", "quorum"));
```

Không thể chuyển queue classic hiện có thành quorum chỉ bằng cách khai báo lại cùng tên với `x-queue-type=quorum`; cần queue mới và kế hoạch migration. Ngay cả với quorum, producer cần publisher confirms, consumer cần acknowledgements, và ứng dụng vẫn cần idempotency.

## 10. Giới hạn tải: các queue độc lập cũng có chi phí

Tách queue giúp nhóm chậm **không chiếm mất delivery** của nhóm khác. Nhưng khi một event được route tới nhiều queue, broker phải quản lý bản sao logical ở mỗi queue. Ví dụ 1.000 event/giây cùng vào 5 queue sẽ tạo **lưu lượng nhập queue tổng cộng khoảng 5.000 lượt enqueue/giây**, dù producer chỉ publish 1.000 event/giây (không suy luận dung lượng đĩa luôn tăng đúng gấp 5 vì cơ chế lưu trữ khác nhau).

| Rủi ro | Biểu hiện | Biện pháp |
|---|---|---|
| Notification ngừng nhiều giờ | Queue Notification tăng `messages_ready` | Theo dõi queue depth, tăng consumer khi phù hợp, đặt cảnh báo |
| Một nhóm quá nhiều worker | DB/mail provider quá tải dù queue giảm nhanh | Giới hạn concurrency, prefetch và throughput |
| Binding quá rộng | Consumer nhận event không hỗ trợ | Thu hẹp binding, versioning, validation |
| Mọi queue dùng chung broker quá tải | RAM/disk alarms ảnh hưởng kết nối/nhóm khác | Capacity planning, resource monitoring, backpressure và phân vùng hạ tầng khi cần |
| TTL/max-length quá nhỏ | Message bị hết hạn/loại bỏ trước khi nhóm kịp xử lý | Tính retention theo backlog xấu nhất, DLX và chính sách nghiệp vụ |
| Redelivery liên tục | Queue không tiến, tốn CPU và mạng | Retry trì hoãn, delivery limit phù hợp, DLQ, phân loại lỗi |

**Độc lập ở tầng queue không đồng nghĩa cách ly tuyệt đối tài nguyên**: các queue trên cùng node/cluster vẫn chia sẻ CPU, RAM, disk, network và giới hạn broker. Một consumer group chậm kéo backlog rất lớn có thể ảnh hưởng tới những nhóm khác qua cảnh báo tài nguyên; cần giám sát và giới hạn tải tổng thể.

Không nên áp đặt `x-max-length` hoặc TTL tùy tiện để “chặn đầy queue” nếu nghiệp vụ yêu cầu không mất sự kiện. Khi đạt giới hạn, overflow/TTL có thể khiến message bị drop/dead-letter tùy cấu hình. Hãy xác định chính sách dữ liệu có chủ đích.

## 11. Quy ước tên, quyền truy cập và trách nhiệm sở hữu topology

### 11.1. Đặt tên theo consumer group, không theo pod/instance

Một quy ước dễ quản lý:

```text
Exchange: lab.topology.events
Queue:    lab.<consumer-group>.<event-family>

lab.billing.order-created
lab.notification.order-events
lab.analytics.commerce-events
```

**Không** đặt tên queue `lab.billing.pod-1`, `lab.billing.pod-2` để mỗi pod nhận một bản sao, trừ khi nghiệp vụ yêu cầu **mỗi pod thật sự cần xử lý cùng sự kiện độc lập**. Khi autoscaling, kiểu thiết kế mỗi pod một queue còn dễ tạo queue thừa và backlog bị bỏ lại sau khi pod biến mất.

### 11.2. Quản lý topology như cấu hình hệ thống

Trước khi đưa vào production, cần xác định ai tạo/sửa:

- Exchange và các tham số như `type`, `durable`, alternate exchange.
- Queue và các tham số `x-queue-type`, DLX, TTL, max length.
- Binding của từng consumer group.
- Policy về retry/dead-letter/quorum/giới hạn.
- Quyền trên vhost, exchange, queue và routing pattern khi cần.

Một thành phần triển khai topology hoặc cấu hình khai báo nhất quán trong các dịch vụ giúp tránh xung đột. Nếu cùng một queue được ứng dụng khác khai báo với thuộc tính không tương đương, RabbitMQ có thể đóng channel với `PRECONDITION_FAILED`. **Không nên xóa queue đang chứa message chỉ để “làm cho khai báo chạy lại”.**

### 11.3. Quyền tối thiểu

Đối với AMQP 0-9-1, RabbitMQ phân quyền theo vhost và các quyền `configure`/`write`/`read`. Một thiết kế quyền thực tế:

| Vai trò | Quyền chính | Không nên cấp mặc định |
|---|---|---|
| Order Publisher | Publish vào exchange được phép và routing pattern cho phép | Toàn quyền xóa tất cả queue |
| Billing Consumer | Đọc queue Billing, thao tác bổ sung nếu cần | Đọc queue Notification/Analytics |
| Notification Consumer | Đọc queue Notification | Xóa queue Billing, quản trị broker |
| Thành phần quản lý topology | Khai báo/binding đúng tài nguyên đã được ủy quyền | Tài khoản `guest` từ xa hoặc quyền toàn hệ thống không cần thiết |

Đối với **topic exchange**, RabbitMQ có cơ chế **topic permissions** để kiểm soát thêm routing key theo user khi phù hợp. Không đặt credential mặc định trong mã nguồn; dùng TLS khi đi qua mạng không tin cậy và quản lý secret theo từng dịch vụ.

## 12. Quy trình mở rộng hoặc đổi topology an toàn

### 12.1. Thêm consumer group mới

Theo thứ tự đề xuất:

1. Định nghĩa nhu cầu sự kiện và schema/version mà nhóm mới hỗ trợ.
2. Tạo queue, binding và DLQ/policy liên quan theo hạ tầng.
3. Kiểm tra quyền, loại queue, trạng thái binding và khả năng chịu tải.
4. Chạy consumer group mới; kiểm tra với event thử nghiệm có `eventId`.
5. Chỉ sau đó mới bật những publisher hoặc luồng sự kiện mà nhóm mới cần.
6. Nếu cần lịch sử, chạy backfill từ nguồn phù hợp với checkpoint và deduplication.

Nếu hệ thống đã publish liên tục trước khi bước 2 hoàn tất, những event quá khứ **không tự vào queue mới**. Đây là lý do cần kế hoạch snapshot/backfill trong migration.

### 12.2. Chuyển cùng nhóm từ một queue sang queue khác

Nếu muốn thay queue type, policy hoặc tên queue:

- Tạo queue mới và binding/consumer tương ứng.
- Xác định thời điểm chuyển publisher/binding hoặc các giai đoạn song song.
- Theo dõi backlog queue cũ đến khi hết hoặc dùng quy trình chuyển message được kiểm chứng.
- Chống trùng nếu một event có thể xuất hiện ở cả queue cũ và queue mới.
- Kiểm tra rollback, retry/DLQ và ranh giới event ID trước khi xóa queue cũ.

**Không có một lệnh `queueDeclare` hay đổi DQT nào tự di chuyển message từ queue cũ sang queue mới.**

### 12.3. Thay đổi routing key/schema

Khi publisher chuyển từ `commerce.order.created.v1` sang `commerce.order.created.v2`:

- Binding Billing chính xác V1 **không nhận V2**.
- Binding Notification `commerce.order.*.v1` **không nhận V2**.
- Binding Analytics `commerce.#` **có thể nhận V2** dù consumer chưa hiểu V2.

Để tránh thông điệp rơi vào queue không có khả năng xử lý, hãy triển khai consumer hỗ trợ V2 trước, hoặc tạo queue/binding V2 riêng. Kiểm thử cả **consumer V2 đọc message V1 cũ** nếu cùng queue giữ backlog V1. Bảo đảm định dạng body và metadata như `contentType`, `schemaVersion`, `messageId` thống nhất với routing key.

## 13. Ma trận kiểm thử topology

| Kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| Một event cho ba nhóm | Publish `commerce.order.created.v1` một lần | Ba queue phù hợp đều có một bản sao logical |
| Notification ngừng xử lý | Dừng riêng listener Notification, tiếp tục publish | Backlog Notification tăng; Billing/Analytics vẫn có thể xử lý |
| Billing mở ba instance | Ba consumer cùng đọc `lab.billing.order-created` | Các instance chia delivery; không phải mỗi instance nhận đủ mọi event |
| Sai routing key | Publish `warehouse.stock.low.v1` | Không vào ba queue mẫu; xử lý unroutable khi đúng điều kiện |
| Thiếu một binding | Xóa binding Billing trong lab cô lập | Billing không nhận event mới dù hai queue kia vẫn nhận; `mandatory` không đủ phát hiện thiếu riêng Billing |
| Hai binding khớp cùng queue | Thêm binding exact cho Notification ngoài wildcard | Một lần publish không nhân đôi message vì có hai binding tới cùng queue |
| Consumer xử lý xong nhưng mất ack | Mô phỏng lỗi kết nối sau khi commit nghiệp vụ | Có thể nhận lại; idempotency chặn tác dụng phụ trùng |
| Thêm queue mới sau sự kiện | Publish trước rồi mới tạo queue/binding | Queue mới không tự nhận lịch sử đã publish |
| Schema V2 | Publish `commerce.order.created.v2` | Analytics có thể nhận; các nhóm còn lại theo binding không nhận |
| Backlog vượt ngưỡng | Giảm tốc độ consumer/giới hạn queue trong lab | Quan sát ready/unacked, alert, TTL/overflow theo cấu hình |

Mỗi bài kiểm thử nên lưu **event ID, routing key, số queue đích kỳ vọng, số ack và trạng thái xử lý nghiệp vụ**. Đừng chỉ kiểm tra queue depth tại một thời điểm: khi consumer đang chạy, message có thể đã được nhận/ack ngay nên `messages_ready=0` là trạng thái bình thường.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Billing và Notification cùng đọc queue `orders.events`. Vì sao có sự kiện chỉ một dịch vụ nhìn thấy?

**Đáp án:** Hai dịch vụ là competing consumers của một queue; mỗi delivery thường được giao một consumer, không được nhân bản theo nhóm dịch vụ.

**Câu 2.** Muốn Billing và Notification đều xử lý mọi `order.created.v1`, có bắt buộc dùng fanout không?

**Đáp án:** Không. Có thể dùng topic/direct exchange với **hai queue riêng** và binding cùng khớp routing key. Fanout phù hợp khi mọi nhóm đã binding đều cần mọi message của exchange.

**Câu 3.** Có nên tạo một queue cho mỗi instance Billing để tăng throughput?

**Đáp án:** Thường không. Nhiều instance của cùng một nhóm nên cùng tiêu thụ từ **một queue nhóm** để chia tải. Một queue riêng cho từng instance dễ gây xử lý sự kiện lặp ở tất cả instance.

**Câu 4.** Nếu Billing ack event, Notification có mất bản sao event của mình không?

**Đáp án:** Không. Ack có tác dụng trên delivery/queue tương ứng; queue Notification độc lập.

**Câu 5.** Publisher nhận confirm và không có `basic.return`. Điều đó có chứng minh tất cả ba nhóm đã có message không?

**Đáp án:** Không. Nếu message được route tới ít nhất một queue, `mandatory` không tự báo rằng queue Billing bị thiếu binding. Cần kiểm tra topology và các queue/consumer riêng.

**Câu 6.** Fraud Service tạo queue mới hôm nay có tự nhận mọi event Order từ tháng trước không?

**Đáp án:** Không. Cần backfill hoặc hệ thống lưu lịch sử/stream có khả năng replay phù hợp.

**Câu 7.** Consumer Notification nhận cùng `eventId` hai lần do mất kết nối trước ack. Có phải RabbitMQ tạo hai bản sao vì tách queue không?

**Đáp án:** Không nhất thiết. Đây có thể là redelivery của cùng queue; cần cơ chế idempotency theo nhóm.

**Câu 8.** Vì sao binding `commerce.#` có thể nguy hiểm khi publisher thêm schema V2?

**Đáp án:** Consumer nhận thêm event V2 dù code chưa hỗ trợ; phải kiểm tra version, hợp đồng dữ liệu và kế hoạch nâng cấp.

## 15. Tổng kết

Để **mỗi dịch vụ nhận đủ những sự kiện mình đăng ký**, hãy sử dụng **một queue độc lập cho mỗi consumer group** và binding của queue đó vào exchange phù hợp. Một topic exchange có thể phân phối **một lần publish** đến nhiều queue; từng nhóm có backlog, consumer, acknowledgement và chính sách lỗi riêng. Ngược lại, nhiều consumer của cùng queue **chia nhau xử lý**, không tự nhận mỗi bên một bản sao.

Trong hệ thống RabbitMQ thực tế, tách queue là điều kiện về **định tuyến và phân chia trách nhiệm**, không phải bảo đảm exactly-once hoặc replay lịch sử. Cần kết hợp quản lý topology, publisher confirms/returns, consumer acknowledgements, retry/dead-letter, idempotency, schema version, quorum queue khi cần, giới hạn tải, phân quyền và giám sát broker/cluster để dữ liệu đến đúng nhóm và được xử lý một cách đáng tin cậy.
