# Một queue có nhiều binding và một exchange phục vụ nhiều queue

Trong RabbitMQ, **exchange** nhận message từ publisher và định tuyến đến **queue** theo loại exchange, routing key và các **binding**. Một queue có thể gắn với nhiều binding; ngược lại, một exchange có thể định tuyến cùng một lần publish đến nhiều queue. Đây là nền tảng để thiết kế một hệ thống sự kiện bất đồng bộ trong đó dịch vụ xử lý nghiệp vụ, kiểm toán và phân tích cùng quan tâm đến một sự kiện.

Hai cách cấu hình này dễ bị nhầm lẫn vì đều có nhiều đường nối trên sơ đồ. Quy tắc quan trọng cần ghi nhớ:

- **Một queue có nhiều binding khớp cùng message:** RabbitMQ định tuyến **một bản sao message vào queue đó** cho **một lần publish**, không tự thêm nhiều bản sao chỉ vì nhiều binding cùng khớp.
- **Một exchange có nhiều queue đích khớp:** mỗi queue đích nhận **một bản sao riêng** của message được định tuyến. Các queue này có backlog, consumer và acknowledgement độc lập.

Bài thuộc chương **Topology và định tuyến** của module RabbitMQ: từ mô hình exchange–queue–binding đến khai báo bằng Java/Spring AMQP, kiểm chứng routing, publisher confirm, consumer acknowledgement, retry/dead-letter và quản lý topology trong cluster.

> **Phạm vi:** Ví dụ sử dụng giao thức AMQP 0-9-1 và cách định tuyến qua direct, topic, fanout exchange. Các ví dụ message/binding chỉ minh họa một **lần publish**; giao nhận lại do lỗi, publish lặp và consumer retry là vấn đề khác, được giải thích ở phần bảo đảm giao nhận.

## 1. Exchange, queue và binding có vai trò gì?

| Thành phần | Vai trò | Điều cần phân biệt |
| --- | --- | --- |
| **Publisher** | Gửi message với `exchange`, `routingKey`, payload và properties | Publisher không chỉ định danh sách queue đích trong `basic.publish` |
| **Exchange** | Áp dụng quy tắc định tuyến để tìm queue hoặc exchange đích | Exchange thông thường không giữ backlog như queue |
| **Binding** | Quan hệ giữa exchange nguồn và queue/exchange đích, có binding key/arguments tùy loại | Binding là **quy tắc routing**, không phải một bản sao message |
| **Queue** | Nhận message đã được route, lưu khi cần và phân phối delivery cho consumer | Các queue khác nhau có trạng thái `ready`, `unacked` độc lập |
| **Consumer** | Đăng ký nhận delivery từ queue | Nhiều consumer trong **cùng queue** thường chia việc, không phải ai cũng nhận một bản sao |

Về mặt khái niệm:

```text
Publisher
   |
   | basic.publish(exchange="orders.events", routingKey="order.paid")
   v
Exchange "orders.events"
   |                \
   | binding #1      \ binding #2
   v                  v
Queue "billing"    Queue "audit"
   |                  |
Consumer billing   Consumer audit
```

Với **một lần publish** mà cả hai binding đều khớp, `billing` và `audit` là **hai queue độc lập**. Nếu consumer audit tạm dừng, backlog ở audit có thể tăng trong khi billing tiếp tục xử lý bình thường.

### Từ “nhiều binding” có hai trường hợp

1. **Nhiều binding từ một exchange đến cùng một queue:** ví dụ `orders.events` → `billing.events` theo cả `order.paid` và `order.refunded`.
2. **Một queue nhận từ nhiều exchange:** ví dụ queue `billing.events` có một binding từ `orders.events` và một binding khác từ `payments.events`.

Hai trường hợp đều hợp lệ, nhưng publisher vẫn chỉ publish đến **một exchange được chỉ định** trên mỗi thao tác `basic.publish`. Message chỉ có thể đến queue qua những tuyến binding thực sự phù hợp với exchange nguồn.

## 2. Một queue có nhiều binding: gom nhiều loại sự kiện

Giả sử dịch vụ Billing muốn xử lý hai sự kiện: đơn hàng được thanh toán và đơn hàng được hoàn tiền. Thay vì tạo hai queue, có thể dùng một queue với **hai binding** từ direct exchange:

```mermaid
flowchart LR
    P[Order publisher] --> X["Direct exchange<br/>orders.events"]
    X -->|"binding key: order.paid"| Q["Queue<br/>billing.events"]
    X -->|"binding key: order.refunded"| Q
    Q --> B[Billing consumers]
```

Với **direct exchange**, mỗi binding có key và message được định tuyến khi **routing key khớp chính xác** binding key.

| Routing key của message | Binding khớp tại `billing.events` | Kết quả |
| --- | --- | --- |
| `order.paid` | `order.paid` | Queue nhận **1** bản sao |
| `order.refunded` | `order.refunded` | Queue nhận **1** bản sao |
| `order.cancelled` | Không có | Queue **không nhận** |
| `order.paid.eu` | Không có | Queue **không nhận** vì direct không hiểu `*` hoặc prefix |

Hai binding cho phép **một nhóm consumer xử lý nhiều loại event qua một queue**. Người tiêu thụ cần phân nhánh theo `eventType`/schema hoặc routing key nếu nhận được routing metadata thích hợp.

### Điều gì xảy ra nếu nhiều binding cùng khớp một message?

Với một topic exchange, có thể bind cùng queue với `order.*` và `order.#`. Một message có routing key `order.paid` khớp **cả hai**. Trong RabbitMQ, lần publish này vẫn được route **một lần tới queue đó**, không phải hai delivery vì có hai binding.

Đây là **deduplication khi định tuyến trong cùng một lần publish tới cùng queue**, **không phải exactly-once delivery**. Nếu publisher gửi hai lần cùng sự kiện, RabbitMQ vẫn có thể lưu hai message; nếu consumer mất kết nối trước khi ack, một message có thể được redeliver.

### Nhiều exchange cùng route đến một queue

Ví dụ queue `billing.events` nhận cả sự kiện đơn hàng từ `orders.events` và sự kiện đối soát từ `payments.events`:

```mermaid
flowchart LR
    X1["Exchange<br/>orders.events"] -->|"order.paid"| Q["Queue<br/>billing.events"]
    X2["Exchange<br/>payments.events"] -->|"payment.settled"| Q
    Q --> W[Billing worker]
```

Hai exchange không tự động “đồng bộ với nhau”; mỗi publisher lựa chọn exchange đích và message đi theo những binding khớp ở exchange đó. Các sự kiện từ nhiều nguồn có thể xen kẽ trong một queue; **không suy ra thứ tự toàn cục của hệ thống** chỉ từ việc chúng cùng nằm trong queue.

## 3. Một exchange phục vụ nhiều queue: phân phối tới nhiều chức năng

Một sự kiện `order.paid` có thể quan trọng với nhiều dịch vụ:

- **Billing:** xác nhận thanh toán và chuẩn bị hóa đơn.
- **Audit:** lưu dấu vết nghiệp vụ theo chính sách.
- **Analytics:** tính toán chỉ số và báo cáo.

Các nhóm này thường cần **mỗi nhóm một queue riêng**, cùng bind tới một exchange:

```mermaid
flowchart LR
    P[Orders API] -->|"order.paid"| X["Direct exchange<br/>orders.events"]
    X -->|"order.paid"| QB["Queue<br/>billing.events"]
    X -->|"order.paid"| QA["Queue<br/>audit.events"]
    X -->|"order.paid"| QN["Queue<br/>analytics.events"]
    QB --> B[Billing worker]
    QA --> A[Audit worker]
    QN --> N[Analytics worker]
```

Trong ví dụ, **một message được publish một lần** đến `orders.events` với routing key `order.paid`. Nếu cả ba binding cùng khớp thì mỗi queue nhận một bản sao.

| Queue | Backlog | Ack/retry | Tác động khi consumer dừng |
| --- | --- | --- | --- |
| `billing.events` | Riêng | Riêng | Công việc Billing chờ xử lý |
| `audit.events` | Riêng | Riêng | Audit backlog tăng; Billing không phải chờ Audit ack |
| `analytics.events` | Riêng | Riêng | Analytics backlog tăng; hai nhóm kia vẫn có thể hoạt động |

**Đừng dùng một queue chia sẻ cho cả ba dịch vụ nếu mục tiêu là mỗi dịch vụ đều nhận sự kiện.** Các consumer cùng subscribe **một queue** thường tham gia mô hình *competing consumers*: một delivery được giao cho một consumer của nhóm, không được broadcast tới mọi consumer.

### Một exchange không đảm bảo tất cả queue đều nhận được

Exchange chỉ định tuyến đến các queue có binding **khớp tại thời điểm xử lý publish**. Nếu một queue chưa tồn tại, binding bị xóa hoặc điều kiện routing không khớp, queue đó không tự có bản sao chỉ vì nằm trong sơ đồ kiến trúc. Cần quản lý topology, kiểm tra khai báo và quan sát luồng dữ liệu thực tế.

Một publisher cũng có thể gặp lỗi khi một queue đích không khả dụng, đặc biệt với loại queue có yêu cầu quorum/replication. **Publisher confirm** liên quan kết quả publish theo bảo đảm của broker và các queue đích, nhưng **không chứng minh consumer của từng queue đã hoàn thành nghiệp vụ**.

## 4. Đối chiếu direct, topic, fanout và headers exchange

| Exchange type | Quy tắc khớp | Phù hợp khi |
| --- | --- | --- |
| **Direct** | `routingKey` khớp chính xác binding key | Nhiều loại sự kiện có mã cụ thể; cùng event tới nhiều queue nếu các binding cùng key |
| **Topic** | Routing key là các từ phân tách bằng `.`, binding dùng `*` và `#` | Định tuyến theo nhóm tên sự kiện, miền nghiệp vụ, vùng/phiên bản |
| **Fanout** | Bỏ qua routing key; gửi tới các queue được bind | Cần phát một event tới nhiều subscriber queue mà không lọc theo key |
| **Headers** | Khớp các thuộc tính header theo binding arguments | Định tuyến dựa trên metadata nhiều trường thay vì routing key |

### 4.1. Direct exchange: nhiều queue với cùng binding key

Ví dụ cả `audit.events` và `billing.events` bind `order.paid` vào direct exchange `orders.events`. Một publish với `order.paid` đến **cả hai queue**. Thêm binding `order.refunded` cho `billing.events` không làm `audit.events` tự nhận refund.

### 4.2. Topic exchange: wildcard và binding chồng lấn

Với topic exchange:

- `*` khớp **đúng một từ** trong routing key, ví dụ `order.*` khớp `order.paid`.
- `#` khớp **không hoặc nhiều từ**, ví dụ `order.#` khớp `order`, `order.paid` và `order.eu.paid`.
- Dấu chấm `.` tách các từ. Pattern `order.*` **không** khớp `order.eu.paid`.

Giả sử:

```text
Exchange: orders.topic (topic)

Queue: billing.events
  Binding: order.paid
  Binding: order.refunded

Queue: audit.events
  Binding: order.#
  Binding: order.*

Queue: europe.events
  Binding: order.eu.*
```

| Routing key | `billing.events` | `audit.events` | `europe.events` |
| --- | --- | --- | --- |
| `order.paid` | 1 | **1** (dù khớp `order.#` và `order.*`) | 0 |
| `order.refunded` | 1 | 1 | 0 |
| `order.eu.paid` | 0 | 1 | 1 |
| `order` | 0 | 1 (`order.#`) | 0 |
| `payment.paid` | 0 | 0 | 0 |

Bảng trên mô tả số bản sao **được định tuyến vào mỗi queue cho một lần publish**, không tính retry/redelivery. Nếu audit đã dùng `order.#`, binding `order.*` có thể **không thêm loại message nào** và chỉ làm topology khó hiểu hơn. Nên dọn binding thừa sau khi đánh giá phụ thuộc.

### 4.3. Fanout exchange: mỗi queue được bind nhận một bản

```mermaid
flowchart LR
    P[Publisher] --> F["Fanout exchange<br/>global.notifications"]
    F --> Q1["Queue<br/>web.notifications"]
    F --> Q2["Queue<br/>mobile.notifications"]
    F --> Q3["Queue<br/>audit.notifications"]
```

Fanout không lọc theo routing key; nếu ba queue được bind, message được route tới cả ba. Tạo ba **consumer trên một queue** không thay thế được ba queue riêng nếu muốn ba nhóm đều nhận.

### 4.4. Headers exchange: binding arguments mới quyết định

Headers exchange sử dụng các trường header và điều kiện như `x-match=all` hoặc `x-match=any` theo cấu hình để định tuyến. Nó không có nghĩa một message sẽ tự phân phối tới mọi queue mang cùng header; mỗi queue vẫn cần binding tương ứng. Với những trường hợp chỉ cần phân loại theo tên sự kiện, direct/topic thường dễ quan sát hơn.

## 5. Khai báo topology bằng RabbitMQ Java client

Ví dụ sau tạo một direct exchange `orders.events` và hai queue:

- `billing.events` có **hai binding**: `order.paid` và `order.refunded`.
- `audit.events` có **một binding**: `order.paid`.

Khi publish `order.paid` một lần, **cả hai queue** nhận một bản sao. Khi publish `order.refunded`, **chỉ Billing** nhận một bản sao.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class RoutingTopologyDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("routing-topology-demo");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare("billing.events", true, false, false, null);
            channel.queueDeclare("audit.events", true, false, false, null);

            // Nhiều binding đổ về cùng một queue.
            channel.queueBind("billing.events", "orders.events", "order.paid");
            channel.queueBind("billing.events", "orders.events", "order.refunded");

            // Một exchange định tuyến cùng event tới queue khác.
            channel.queueBind("audit.events", "orders.events", "order.paid");

            // Dò message không đến bất kỳ queue nào khi mandatory=true.
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey, props, body) ->
                            System.err.println(
                                    "Unroutable: " + routingKey + " - " + replyText));

            channel.confirmSelect();
            channel.basicPublish(
                    "orders.events",
                    "order.paid",
                    true, // mandatory
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "order-123 paid".getBytes(StandardCharsets.UTF_8));

            // Chờ broker xác nhận publish, KHÔNG chờ consumer xử lý.
            channel.waitForConfirmsOrDie(5_000);
        }
    }
}
```

**Kết quả mong đợi:** message `order-123 paid` được định tuyến đến cả `billing.events` và `audit.events`, vì hai queue có binding khớp `order.paid`. Các queue đã được khai báo durable và message được đánh dấu persistent; mức đảm bảo lưu bền vững còn phụ thuộc loại queue, trạng thái broker/cluster và publisher confirm.

**Giới hạn ví dụ:** đoạn code không triển khai consumer và chưa phải publisher production. Trong production cần TLS, quyền tối thiểu, giới hạn in-flight, xử lý confirm thất bại/timeout, returned-message callback, idempotency và phương án reconnect/outbox phù hợp. `mandatory=true` báo khi message **không được route tới bất kỳ queue nào** theo ngữ nghĩa routing; nó **không chứng minh rằng mọi queue dự kiến đều đã được cấu hình đúng**.

### 5.1. Thêm binding mà không thêm queue

Để Billing nhận thêm loại event `order.cancelled`, chỉ cần tạo một binding mới trên queue hiện có:

```java
channel.queueBind(
        "billing.events", "orders.events", "order.cancelled");
```

Điều này mở rộng những message có thể được đưa vào `billing.events`, nhưng **không thay đổi** khả năng nhận của `audit.events`. Cần cập nhật logic consumer và schema để xử lý đúng loại sự kiện mới; thêm binding mà consumer không hiểu payload có thể gây lỗi xử lý/retry.

Khai báo lặp lại **cùng một binding** không phải cách gửi hai bản sao vào một queue. Nếu nghiệp vụ muốn hai tác vụ độc lập cho cùng event, hãy thiết kế **hai queue riêng** hoặc logic sinh thêm công việc nghiệp vụ rõ ràng.

### 5.2. Gỡ một binding riêng lẻ

```java
channel.queueUnbind(
        "billing.events", "orders.events", "order.refunded");
```

Sau thao tác này, `billing.events` vẫn tồn tại và vẫn nhận `order.paid` qua binding còn lại. Message đã nằm trong queue không tự bị xóa chỉ vì một binding bị gỡ. Publisher gửi `order.refunded` tới exchange có thể trở thành unroutable **nếu không còn queue nào khác có binding khớp**.

**Không nhầm**:

- `queueUnbind(...)`: gỡ **một quan hệ routing**.
- `queueDelete(...)`: xóa **queue** và message đang lưu trong queue.
- `exchangeDelete(...)`: xóa **exchange** cùng các binding liên quan; không tự xóa những queue độc lập.

Trong hệ thống nhiều ứng dụng, không gỡ binding chỉ vì một service tạm ngừng nhận message; nên xác nhận ai sở hữu topology và tác động tới các nhóm khác.

## 6. Khai báo nhiều binding với Spring AMQP

Spring AMQP cho phép mô tả exchange, queue và binding bằng Spring beans, giúp một cấu hình topology được dùng nhất quán khi ứng dụng khởi động hoặc triển khai. Cấu hình dưới đây tương đương ví dụ Java client ở phần trước:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRoutingConfiguration {
    @Bean("ordersExchange")
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean("billingQueue")
    Queue billingQueue() {
        return QueueBuilder.durable("billing.events").build();
    }

    @Bean("auditQueue")
    Queue auditQueue() {
        return QueueBuilder.durable("audit.events").build();
    }

    @Bean
    Binding billingPaid(
            @Qualifier("billingQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("order.paid");
    }

    @Bean
    Binding billingRefunded(
            @Qualifier("billingQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("order.refunded");
    }

    @Bean
    Binding auditPaid(
            @Qualifier("auditQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("order.paid");
    }
}
```

`@Qualifier` làm rõ bean nào là queue và exchange đích khi có nhiều bean cùng kiểu. `RabbitAdmin`/auto-configuration có thể khai báo topology này với RabbitMQ tùy cấu hình Spring Boot/Spring AMQP. Cần bảo đảm đúng **vhost, credentials và ConnectionFactory**, và kiểm tra lỗi khai báo khi thuộc tính exchange/queue đã tồn tại nhưng không tương thích.

Trong một hệ thống nhiều microservice, **không nhất thiết mọi service cùng khai báo toàn bộ topology**. Có thể để một bootstrap/Infrastructure as Code job quản lý exchange dùng chung, còn từng service quản lý queue/binding do mình sở hữu. Tránh tình huống hai service redeclare cùng tên queue với khác `durable`, `autoDelete` hoặc queue type dẫn tới `PRECONDITION_FAILED`.

### Ví dụ publisher bằng `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void emitPaid(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events", "order.paid", "paid:" + orderId);
    }

    public void emitRefunded(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events", "order.refunded", "refunded:" + orderId);
    }
}
```

Đoạn code gửi **chuỗi** để tập trung vào routing. Trong dự án thực cần payload JSON có version schema, `eventId`, `orderId`, thông tin xử lý và JSON message converter được cấu hình thống nhất. Việc gọi `convertAndSend` trả về bình thường **không đồng nghĩa đã nhận publisher confirm**, càng không đồng nghĩa consumer đã ACK.

Nếu muốn xử lý publisher confirms/returns trong Spring Boot, tham khảo cấu hình cơ bản:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Ứng dụng còn phải thực sự **theo dõi confirm/return** qua callback hoặc future của `CorrelationData` theo phiên bản Spring AMQP. Nếu tự cấu hình ConnectionFactory riêng, các thuộc tính auto-configuration không nhất thiết tự áp dụng cho mọi instance tùy chỉnh.

### Hai nhóm consumer độc lập

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingConsumer {
    @RabbitListener(queues = "billing.events")
    public void onBillingEvent(String event) {
        // Xử lý cả "paid:..." và "refunded:..." đúng hợp đồng nghiệp vụ.
        System.out.println("Billing received " + event);
    }
}

@Component
public class AuditConsumer {
    @RabbitListener(queues = "audit.events")
    public void onAuditEvent(String event) {
        System.out.println("Audit received " + event);
    }
}
```

Các consumer có thể chạy ở **hai ứng dụng/service riêng**; mã đặt cạnh nhau chỉ để minh họa. Cả hai có thể nhận một sự kiện `order.paid` vì **hai queue riêng**. Nếu tạo thêm ba instance `BillingConsumer` cùng đọc `billing.events`, các instance đó **cạnh tranh** nhận delivery trong **một queue Billing**, không tạo ra ba bản sao cho Billing.

Trong Spring AMQP, listener container ở `AcknowledgeMode.AUTO` thường ACK sau khi phương thức listener thành công; khi ném lỗi, reject/requeue/retry phụ thuộc cấu hình. Hệ thống thực cần idempotency và chính sách retry/DLQ rõ ràng, không in log rồi coi xử lý nghiệp vụ đã an toàn.

## 7. Các kiểu kết nối topology cần tránh nhầm

| Cấu hình | Có bao nhiêu bản sao từ **một lần publish**? | Trường hợp sử dụng |
| --- | --- | --- |
| Một queue, hai binding cùng khớp | **1 trong queue đó** | Một nhóm worker nhận nhiều loại event |
| Một exchange, ba queue có binding khớp | **1 ở mỗi queue**, tổng ba queue đích | Ba dịch vụ độc lập đều cần event |
| Một queue, ba consumer | **Một delivery đến một consumer mỗi lần** theo phân phối của queue; có thể redeliver | Scale out cùng một nhóm worker |
| Ba queue, mỗi queue một consumer | **Một bản sao theo từng queue** | Broadcast/fanout đến ba nhóm |
| Một queue nhận từ hai exchange khác nhau | Message từ cả hai nguồn có thể vào cùng queue | Gom loại công việc có cùng cách xử lý |
| Cùng sự kiện được publisher gửi **hai lần** | Có thể là **hai message** ở mỗi queue khớp | Retry publish, outbox relay hoặc lỗi phát trùng |

**Một bản sao được route cho mỗi queue không phải bảo đảm exactly-once end-to-end.** RabbitMQ có thể **redeliver** khi consumer chưa ACK; publisher có thể publish lại khi confirm mất. Cần deduplication/idempotency dựa trên định danh sự kiện và trạng thái bền vững của ứng dụng, không dựa vào số binding.

### Kết hợp nhiều exchange bằng exchange-to-exchange binding

RabbitMQ hỗ trợ binding từ exchange này sang exchange khác để xây dựng tuyến nhiều tầng. Khi một message đi qua chuỗi exchange, RabbitMQ sẽ tiếp tục áp dụng quy tắc routing tại mỗi bước; một queue có thể được tiếp cận từ nhiều đường trong đồ thị topology.

Tính năng này hữu ích cho luồng chung nhiều miền, nhưng làm việc phân tích tuyến khó hơn. Nếu chưa cần, ưu tiên topology **publisher → một exchange → các queue** dễ đọc, rồi mở rộng có kiểm soát. Không suy luận rằng nhiều đường đi tới cùng queue trong cùng lần publish tạo ra số bản sao bằng số đường đi; cũng không áp dụng quy tắc này để che việc publisher phát sự kiện lặp.

## 8. Khi queue/binding bị thiếu: publisher có phát hiện được không?

Giả sử hợp đồng nghiệp vụ yêu cầu mọi `order.paid` đến cả `billing.events` **và** `audit.events`, nhưng binding từ `orders.events` tới `audit.events` bị xóa ngoài ý muốn.

```text
Publisher -- order.paid --> Exchange orders.events
                                   |
                                   +--> billing.events  (binding còn)
                                   |
                                   + -X-> audit.events  (binding bị xóa)
```

Vì vẫn còn binding phù hợp tới Billing, message **vẫn được định tuyến ít nhất một nơi**. Nếu bật `mandatory=true`, broker **không trả `basic.return` chỉ vì Audit bị thiếu**, vì message không hoàn toàn unroutable. Publisher confirm ACK cũng không có nghĩa hợp đồng “phải tới cả hai queue” đã được kiểm chứng.

Phân biệt ba tình huống:

| Tình huống | Có queue đích khớp? | `mandatory=true` | Publisher confirm |
| --- | --- | --- | --- |
| Billing và Audit đều đúng | Có, hai queue | Không return vì vẫn route được | Xác nhận theo bảo đảm publish, **không** đồng nghĩa cả hai consumer đã ACK |
| Mất binding Audit nhưng Billing vẫn đúng | Có, một queue | **Không return chỉ vì thiếu Audit** | Có thể ACK nếu broker đã chấp nhận theo queue đích thực tế |
| Không queue nào khớp `order.cancelled` | Không | Có thể phát **returned message** | Confirm vẫn có thể ACK publish không được route |

Để kiểm tra yêu cầu “phải có N queue đích”, hãy kiểm tra **topology và bindings** trước/đúng lúc triển khai, kết hợp metric từng queue và kiểm thử end-to-end. `mandatory` giúp nhận ra **không có tuyến**, không phải một cơ chế xác nhận sự hiện diện của **toàn bộ tuyến bắt buộc**.

### Các kiểu lỗi khác

- **Exchange không tồn tại:** publish thường dẫn đến lỗi **AMQP channel**, khác với unroutable trên exchange hợp lệ.
- **Queue đích mất hoặc bị auto-delete:** binding tới queue đó bị loại bỏ; các queue khác vẫn có thể nhận event.
- **Queue tồn tại nhưng quorum/leader không sẵn sàng:** kết quả publish/confirm có thể bị ảnh hưởng theo loại queue và trạng thái cluster.
- **Consumer xử lý lỗi:** message đã vào queue nhưng chưa hoàn tất nghiệp vụ; kiểm tra `unacked`, retry/DLQ, logs của consumer thay vì chỉ nhìn publisher confirm.

**Không dùng `exchangeDeclarePassive()` hoặc `queueDeclarePassive()` trên channel publisher chính trước từng lần gửi**: chúng vẫn có thể lỗi rồi đóng channel, và không tránh được race topology thay đổi sau khi kiểm tra.

## 9. Kiểm tra binding trong RabbitMQ Management và CLI

Khi hệ thống chạy đúng sơ đồ trên giấy nhưng dữ liệu không đến đúng nhóm, hãy kiểm tra **topology thực tế trên broker**. Cần phân biệt vhost, exchange type, source, destination, binding key và arguments.

### Management UI

1. Mở RabbitMQ Management bằng tài khoản có quyền quan sát phù hợp.
2. Chọn đúng **vhost**, tìm exchange `orders.events` trong trang **Exchanges**.
3. Đọc loại exchange, durable/arguments và danh sách **Bindings**.
4. Xác nhận các tuyến `order.paid` → `billing.events`, `order.refunded` → `billing.events` và `order.paid` → `audit.events` tồn tại.
5. Mở trang **Queues and Streams**, kiểm tra `billing.events` và `audit.events` có tồn tại, loại queue đúng và consumer mong đợi hay không.
6. Quan sát publish/deliver/ack rates, `messages_ready`, `messages_unacknowledged` và DLQ ở từng queue nếu đã cấu hình.

Một queue có thể xuất hiện ở **nhiều hàng binding**. Đừng cộng số hàng binding để suy ra số message sẽ được lưu. Thứ cần kiểm tra là **tập queue đích duy nhất có ít nhất một tuyến khớp**.

### CLI

Ví dụ trong vhost `/orders`:

```bash
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_queues -p /orders \
    name type messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /orders \
    source_name source_kind destination_name destination_kind routing_key arguments
```

Các dấu `\` ở ví dụ trên dùng để nối dòng trong shell kiểu POSIX. Trong PowerShell, đặt tham số của mỗi lệnh trên một dòng. Tên trường của CLI cần đối chiếu với bản RabbitMQ đang chạy; kết quả `list_bindings` dùng để kiểm kê **bindings tại thời điểm đọc**, không phải lịch sử routing của các message cũ.

### Management HTTP API

Management API cũng có thể liệt kê bindings theo vhost:

```http
GET /api/bindings/%2Forders
```

Trong đó `%2Forders` biểu diễn vhost `/orders` đã URL-encode. Có thể dùng endpoint lọc theo exchange/queue của Management API khi cần. Viết script đối soát định nghĩa mong muốn với topology thực tế cần xử lý xác thực, phân quyền, encode đường dẫn và sự khác nhau giữa các phiên bản API.

### Không có queue tăng `ready` dù có message mới?

Số `messages_ready` không phải tổng lượt message từng đi qua queue. Nếu consumer đang hoạt động nhanh, queue có thể nhận và chuyển message ngay, khiến `ready` luôn gần 0. Hãy kết hợp **publish/deliver/ack rates**, consumer logs và định danh `eventId` để xác minh việc nhận; không chỉ nhìn một ảnh chụp queue depth.

## 10. Bảo đảm giao nhận, retry và dead-letter khi có nhiều queue

Mỗi queue là một luồng giao nhận tương đối độc lập. Khi một message từ `orders.events` được route đến Billing và Audit:

- Broker lưu/điều phối message ở từng queue theo loại queue và khả năng tài nguyên.
- Billing consumer ACK delivery ở `billing.events`; thao tác này **không ACK** delivery bên `audit.events`.
- Audit consumer có thể gặp lỗi và retry, hoặc chuyển message vào **dead-letter exchange** theo policy của queue Audit, trong khi Billing đã xử lý xong.
- Nếu publisher mất confirm và gửi **lại cùng event**, cả hai queue có thể nhận **bản sao từ lần publish mới**, dù trước đó đã xử lý thành công.

```mermaid
flowchart TD
    X[Exchange orders.events] -->|order.paid| QB[Queue billing.events]
    X -->|order.paid| QA[Queue audit.events]
    QB --> B[Billing consumer]
    QA --> A[Audit consumer]
    B -->|Thành công - ACK| DONE[Billing completed]
    A -->|Lỗi tạm thời| R[Retry có backoff / giới hạn]
    R -->|Vẫn lỗi| DLQ[Audit DLQ]
```

**Một nhóm thành công không có nghĩa toàn bộ nhóm khác đã hoàn tất**. Nếu nghiệp vụ cần xác nhận rằng Billing, Audit và Analytics đều hoàn thành, hãy xây dựng **trạng thái workflow/aggregation** bằng database hoặc orchestration phù hợp; RabbitMQ binding không tự tổng hợp trạng thái ấy.

### Cẩn thận với DLQ replay

Nếu message từ **Audit DLQ** được phát lại vào **exchange gốc** `orders.events` với routing key `order.paid`, nó có thể lại được định tuyến sang **cả Billing và Audit**. Khi đó Billing có nguy cơ xử lý lặp dù chưa từng lỗi.

Cách giảm rủi ro:

1. Re-drive tới **tuyến retry chuyên biệt cho Audit** hoặc queue đích phù hợp, thay vì vô tình broadcast lại mọi nhóm.
2. Dùng `eventId` và idempotent consumer dù đã thiết kế tuyến retry riêng.
3. Phân biệt `eventId` gốc với `retryAttempt`/metadata xử lý; không tạo sự kiện nghiệp vụ mới chỉ vì retry delivery cũ.
4. Giới hạn số lần retry, backoff/jitter và giám sát DLQ; tránh vòng lặp nóng giữa queue chính và DLX.

### Độ bền không đến từ số binding

Hai binding tới một queue **không có chức năng replication**. Hai queue cùng nhận message cũng không tự tạo cơ chế failover cho nhau: mỗi queue có tiêu thụ và backlog riêng. Nếu cần chịu lỗi node, hãy chọn loại queue/replication thích hợp, ví dụ **quorum queue** cùng cấu hình quorum phù hợp và giám sát member/leader. Việc có nhiều queue không thay thế publisher confirms, consumer acknowledgements hay khả năng phục hồi cluster.

## 11. Quy tắc thiết kế topology bền vững và dễ quan sát

### Định nghĩa hợp đồng sự kiện

Nên thống nhất:

- **Exchange name** theo domain, ví dụ `orders.events`.
- **Exchange type** phù hợp với nhu cầu routing; khi cần match pattern, dùng topic; khi cần mã khớp chính xác, dùng direct.
- **Routing key** ổn định theo event type, ví dụ `order.paid`, `order.refunded`.
- **Queue name** theo nhóm xử lý, ví dụ `billing.orders`, `audit.orders`, thay vì tên một pod cụ thể.
- **Schema version** trong message và cơ chế xử lý tương thích khi thêm loại sự kiện.
- **Chủ sở hữu topology** có trách nhiệm tạo/di chuyển/xóa bindings; tránh nhiều dịch vụ tự ý thay đổi bus dùng chung.

### Một queue gom nhiều sự kiện khi nào hợp lý?

Phù hợp khi các event:

- Có **cùng nhóm owner** và chính sách vận hành.
- Có **tốc độ/độ ưu tiên gần nhau**, tránh loại sự kiện lưu lượng lớn làm nghẽn loại khác.
- Có **cùng kỳ vọng retry/DLQ và SLO**.
- Có thể được xử lý an toàn bởi **cùng nhóm consumer**.

Nếu hoàn tiền cần xử lý ưu tiên cao còn cập nhật thống kê có thể trễ hàng giờ, dồn chúng vào một queue có thể gây **head-of-line blocking** và khó thiết lập chính sách riêng; tách queue theo yêu cầu nghiệp vụ là lựa chọn đáng cân nhắc.

### Một exchange phục vụ nhiều queue cần gì?

- Kiểm thử **ma trận routing** mỗi khi thay đổi binding.
- Đánh giá chi phí lưu trữ và lưu lượng vì fanout tới N queue tạo N luồng backlog riêng; quorum replication có thể làm chi phí tăng thêm.
- Cấp quyền phù hợp theo vhost và dịch vụ; không coi routing key là cơ chế bảo mật.
- Chú ý message lớn: nếu event cần đưa tệp lớn đến nhiều dịch vụ, nên gửi **tham chiếu tới object storage** thay vì nhúng toàn bộ byte trong message.
- Thực hiện thay đổi topology có kế hoạch, kiểm thử publisher returns/confirms, monitoring và khả năng rollback. Xóa một queue hoặc đổi binding không tự khôi phục message đã bỏ lỡ.

### Đặc tính ordering

Trong một queue, thứ tự đưa message và cách delivery còn chịu ảnh hưởng của nhiều publisher, ưu tiên, prefetch, consumer song song, redelivery và các loại queue. Khi một exchange route cùng event tới **nhiều queue**, **không có đồng hồ xử lý chung** giữa các nhóm. Audit có thể hoàn tất trước Billing hoặc ngược lại. Nếu nghiệp vụ yêu cầu thứ tự và sự phụ thuộc liên nhóm, cần thiết kế workflow theo khóa nghiệp vụ, sequencing/idempotency hoặc một cơ chế điều phối rõ ràng.

## 12. Bài thực hành: kiểm chứng số bản sao và đường định tuyến

Thực hiện trên RabbitMQ **development/test** với vhost riêng, tránh thay đổi exchange/queue của production. Nếu dùng Spring Boot, kiểm tra startup tạo đúng các bean exchange, queue và binding; nếu dùng Java client, thao tác trên các channel hợp lệ với quyền `configure` phù hợp.

### Bài 1 — Một queue, hai binding khác nhau

1. Tạo direct exchange `lab.orders`.
2. Tạo queue `lab.billing`.
3. Bind `lab.billing` vào `lab.orders` với `order.paid` và `order.refunded`.
4. Tạm ngừng consumer, phát một message cho mỗi routing key và một message `order.unknown`.
5. Kiểm tra `lab.billing` chỉ có **hai message được route**, không phải ba. Nếu có consumer hoạt động, quan sát deliveries và ACK thay vì chỉ dùng queue depth.

**Kết quả cần giải thích:** một queue có thể nhận nhiều loại message qua nhiều binding; message không khớp binding không đến queue.

### Bài 2 — Một exchange, ba queue độc lập

1. Tạo `lab.billing`, `lab.audit`, `lab.analytics`.
2. Bind cả ba queue đến direct exchange `lab.orders` với key `order.paid`.
3. Phát **một lần** với routing key `order.paid`.
4. Khi consumer chưa đọc, quan sát mỗi queue nhận một message.
5. Chạy consumer chỉ cho `lab.billing`, ACK delivery, kiểm tra `lab.audit` và `lab.analytics` vẫn còn message của chúng.

**Kết quả cần giải thích:** fan-out theo topology queue có nghĩa các nhóm xử lý có backlog và ACK riêng, ngay cả khi exchange type là **direct**.

### Bài 3 — Hai binding topic chồng lấn

1. Tạo topic exchange `lab.topic` và queue `lab.overlap`.
2. Bind queue với `order.*` **và** `order.#`.
3. Publish **một lần** với `order.paid`.
4. Xác minh queue được route một message, không phải hai.
5. Publish `order.eu.paid`; kiểm tra chỉ pattern `order.#` khớp, nhưng queue vẫn nhận một message.

**Kết quả cần giải thích:** nhiều binding cùng khớp **không nhân đôi bản sao trong cùng queue của một lần publish**. Đừng đánh đồng với publish lại hoặc redelivery.

### Bài 4 — Một queue, nhiều consumer

1. Cho ba consumer riêng cùng subscribe `lab.billing`, mỗi consumer có tên/ID dễ nhận biết.
2. Publish một chuỗi message có `eventId` khác nhau.
3. Kiểm tra mỗi event được giao cho một consumer trong nhóm ở một lần delivery thông thường, không phải tất cả ba consumer cùng nhận.
4. Cho một consumer mất kết nối trước khi ACK trong môi trường thử và quan sát redelivery.

**Kết quả cần giải thích:** *competing consumers* giúp chia tải của cùng một queue; redelivery có thể khiến event được xử lý lặp nếu không thiết kế idempotency.

### Bài 5 — Thiếu một binding quan trọng

1. Giữ `lab.billing` bind `order.paid`, nhưng gỡ binding `order.paid` của `lab.audit`.
2. Publish `order.paid` với `mandatory=true` và publisher confirms.
3. Xác minh message vẫn có thể vào `lab.billing`, không có returned message chỉ vì `lab.audit` bị thiếu.
4. Kiểm tra backlog và log của Audit để nhận biết vi phạm hợp đồng định tuyến.

**Kết quả cần giải thích:** publisher confirm và `mandatory` **không thay thế phép kiểm tra toàn bộ queue đích mong đợi**.

### Bài 6 — Retry riêng của một nhóm

1. Thiết kế queue `lab.billing` xử lý thành công, ACK; queue `lab.audit` cố ý gặp lỗi.
2. Đưa message của Audit vào retry/DLQ theo cấu hình thử nghiệm.
3. Thử re-drive message về **exchange gốc**, quan sát nguy cơ Billing nhận lại nếu routing key vẫn khớp.
4. Thử giải pháp re-drive vào tuyến dành riêng cho Audit, kết hợp `eventId` và idempotency.

**Kết quả cần giải thích:** cơ chế retry phải giữ đúng **phạm vi consumer bị lỗi**, không vô tình phát lại event sang toàn bộ nhóm đã xử lý thành công.

## 13. Chẩn đoán nhanh các sự cố topology

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/hướng sửa |
| --- | --- | --- |
| Billing không nhận `order.refunded` | Thiếu binding `order.refunded` hoặc consumer không hiểu schema | Kiểm tra binding key và log listener |
| Audit nhận cùng event hai lần ở các thời điểm khác nhau | Publisher gửi lặp, redelivery hoặc DLQ replay | Dùng `eventId` đối soát, xem redelivered flag và publish logs |
| Queue có hai binding khớp nhưng chỉ thấy một message | **Đúng theo thiết kế** cho một publish | Không coi là mất message |
| Có ba consumer nhưng chỉ một xử lý event | Cả ba đọc **cùng một queue** | Tạo ba queue riêng khi ba nhóm đều phải nhận |
| Publisher không có `basic.return` dù Audit không nhận | Billing vẫn là một queue đích hợp lệ | Đối chiếu bindings/queue đích bắt buộc |
| Queue có message `ready` tăng nhưng consumer không nhận | Consumer offline, thiếu quyền, queue sai vhost hoặc lỗi downstream | Kiểm tra consumer count, vhost, connection, errors |
| Mở rộng binding khiến consumer liên tục retry | Consumer chưa xử lý được event type mới | Cập nhật schema/handler trước khi đổi routing |
| Exchange đổi type làm startup lỗi `406` | Các service khai báo cùng exchange với type/flags không tương thích | Chuẩn hóa topology hoặc migration bằng exchange tên mới |
| Queue bị xóa nhưng exchange vẫn tồn tại | Queue xóa làm gỡ binding, message có thể không còn tuyến | Xác minh queue, binding, mandatory returns |
| Cùng event đến hai queue nhưng kết quả nghiệp vụ khác nhau | Hai nhóm có retry, backlog và ACK độc lập | Theo dõi trạng thái từng nhóm và workflow tổng |

### Phân biệt số lượng trong ba tầng

```text
1 lần publish
      |
      +-- 2 binding khớp cùng queue A --> 1 message ở A
      |
      +-- 1 binding khớp queue B ------> 1 message ở B
      |
      +-- 1 binding khớp queue C ------> 1 message ở C

Sau đó:
- A có 3 consumer cạnh tranh: một delivery được giao cho một consumer.
- B không có consumer: message có thể chờ ở B.
- C consumer lỗi: message có thể redeliver/retry ở C.
```

Sơ đồ tách rõ **routing vào queue**, **phân phối cho consumer** và **xử lý lỗi**. Nếu quan sát “cùng event” nhiều lần, trước tiên xác định trùng ở **publisher**, **topology queue** hay **redelivery**, vì mỗi nguyên nhân đòi hỏi biện pháp khác nhau.

## 14. Checklist triển khai production

| Câu hỏi | Kỳ vọng |
| --- | --- |
| Mỗi nhóm nghiệp vụ cần bản sao riêng hay chia việc? | Tách **queue theo nhóm** nếu cần nhận độc lập |
| Một queue có nhiều binding có thực sự cùng SLO/retry/owner? | Có hoặc tách queue |
| Đã kiểm tra wildcard topic chồng lấn chưa? | Có; không coi số binding là số message |
| Đã có ma trận routing key → queue đích chưa? | Có, được kiểm thử khi thay topology |
| Tên exchange, queue, routing key, vhost nhất quán? | Có, quản lý bằng cấu hình/IaC đáng tin cậy |
| Publisher phát hiện unroutable và kết quả chưa rõ? | Có `mandatory`/returns, publisher confirms và retry phù hợp |
| Consumer có idempotency, ACK/retry/DLQ? | Có, riêng theo nhóm xử lý |
| DLQ re-drive có thể phát lại sang nhóm đã thành công không? | Đã đánh giá và thiết kế tuyến retry riêng |
| Queue có loại/durability/replication phù hợp? | Có; giám sát quorum nếu cần |
| Có cảnh báo khi một binding/queue quan trọng biến mất? | Có; kết hợp kiểm tra topology và luồng nghiệp vụ |
| Mỗi queue có capacity/prefetch/concurrency phù hợp? | Có; giới hạn tải theo downstream |

## 15. Tổng kết

**Binding là một đường định tuyến, không phải một bản sao message.** Một queue có thể có nhiều binding để nhận nhiều event hoặc nhận event từ nhiều exchange; nếu nhiều binding cùng khớp **một lần publish**, RabbitMQ chỉ đưa **một bản sao vào queue đó**. Ngược lại, khi **một exchange phục vụ nhiều queue**, mỗi queue khớp nhận một bản sao riêng, có backlog, consumer acknowledgement và retry độc lập.

Thiết kế đúng bắt đầu từ câu hỏi **“ai cần nhận toàn bộ sự kiện, ai chỉ cần chia tải?”**: nhóm chức năng độc lập cần queue riêng; các worker chia việc cùng nhóm có thể dùng một queue. Khi triển khai bằng Java/Spring AMQP, phải kiểm tra cả exchange type, routing key, bindings, queue và vhost; dùng publisher confirms/returns và consumer acknowledgements đúng mục đích; kết hợp idempotency, giám sát và chính sách retry/dead-letter để bảo đảm hệ thống hoạt động nhất quán sau sự cố.

### Tài liệu tham khảo

- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types và routing.
- [RabbitMQ – Tutorials, Routing](https://www.rabbitmq.com/tutorials/tutorial-four-java): nhiều routing keys và bindings với Java.
- [RabbitMQ – Tutorials, Topics](https://www.rabbitmq.com/tutorials/tutorial-five-java): `*`, `#` và topic bindings.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): xác nhận publish và delivery.
- [RabbitMQ – Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference): truy vấn exchanges, queues và bindings.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): khai báo exchange, queue, binding bằng Spring.
