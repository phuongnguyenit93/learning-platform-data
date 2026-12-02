# Sơ đồ kết nối (topology) và quan hệ giữa exchange, queue, binding

Khi một ứng dụng Java hoặc Spring Boot gửi thông điệp đến RabbitMQ, cần trả lời ba câu hỏi: **publisher gửi vào đâu**, **broker quyết định queue nhận bằng cách nào**, và **consumer thực sự đọc từ đâu**? Ba thành phần trung tâm tạo nên câu trả lời là **exchange**, **queue** và **binding**. Cách những tài nguyên đó được khai báo và liên kết với nhau gọi là **messaging topology** (sơ đồ kết nối hoặc cấu trúc định tuyến).

Bài học thuộc chương **Topology và định tuyến** trong module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, hướng đến hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, Java và Spring AMQP. Người học sẽ thiết kế topology từ nhu cầu nghiệp vụ, mô tả đường đi của message bằng sơ đồ, khai báo bằng mã, kiểm chứng routing và nhận ra ranh giới giữa **định tuyến**, **độ bền**, **publisher confirm**, **consumer acknowledgement**, **retry/dead-letter** và **vận hành cluster**.

## 1. Topology trong RabbitMQ là gì?

Trong ngữ cảnh **AMQP 0-9-1**, topology là tập hợp tài nguyên nhắn tin đã được khai báo trong một **virtual host (vhost)**, cùng các quan hệ định tuyến của chúng. Các phần chính:

| Thành phần | Chức năng | Câu hỏi nó trả lời |
| --- | --- | --- |
| **Exchange** | Tiếp nhận message từ publisher và thực hiện thuật toán routing | Message này có thể được đưa đến đích nào? |
| **Queue** | Giữ message đã được định tuyến, phân phối delivery cho consumer | Message nào đang đợi xử lý? |
| **Binding** | Khai báo liên kết từ exchange tới queue, có thể kèm binding key/arguments | Theo điều kiện nào exchange đưa message tới queue? |
| **Routing key** | Chuỗi publisher gửi kèm message để một số loại exchange đối chiếu | Message thuộc nhóm định tuyến nào? |
| **Virtual host** | Không gian tên và ranh giới quyền của các tài nguyên | Topology này thuộc phạm vi ứng dụng/môi trường nào? |
| **Publisher/consumer** | Các ứng dụng dùng topology; không phải bản thân tài nguyên queue/exchange | Ai gửi và ai xử lý message? |

**Topology messaging không đồng nghĩa topology hạ tầng cluster.** Một topology ứng dụng có thể gồm một exchange và ba queue, trong khi broker chạy một node hoặc nhiều node. Việc thêm queue/binding không tự tạo replica hoặc node vật lý mới.

### Sơ đồ cơ bản

~~~mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"publish(exchange, routingKey)"| E{"Exchange<br/>commerce.events"}
    E -->|"binding: order.created"| N[("notification.q")]
    E -->|"binding: order.*"| A[("analytics.q")]
    N --> C1["Notification consumer"]
    A --> C2["Analytics consumer"]
~~~

Các **mũi tên exchange → queue** biểu diễn **binding và kết quả routing**. Mũi tên **queue → consumer** biểu diễn **delivery**, không phải một binding được khai báo khi consumer kết nối.

## 2. Đường đi của một message từ publisher đến consumer

Xét sự kiện `order.created` do `Order Service` phát ra:

1. Ứng dụng mở **AMQP connection** vào đúng vhost và sử dụng **channel** để publish.
2. Publisher gọi `basic.publish` với **tên exchange**, **routing key**, properties và body.
3. Broker tìm exchange trong vhost đó, đối chiếu message với các binding hiện có theo loại exchange.
4. Message được định tuyến vào **0, 1 hoặc nhiều queue**. Nếu một queue có nhiều binding cùng khớp, nó không cần nhận bản sao riêng cho từng binding.
5. Consumer đã đăng ký trên queue được broker giao message. Consumer xử lý và gửi **ack/nack** tùy cơ chế xác nhận.

~~~mermaid
sequenceDiagram
    participant P as Order Publisher
    participant E as commerce.events (topic)
    participant Q1 as notification.q
    participant Q2 as analytics.q
    participant C as Consumer
    P->>E: basic.publish(order.created)
    E->>Q1: Route theo binding order.created
    E->>Q2: Route theo binding order.*
    Q1->>C: basic.deliver
    C-->>Q1: basic.ack sau khi xử lý
    Note over P,Q2: Broker có thể confirm riêng cho publisher khi bật confirms
~~~

Sơ đồ tập trung vào quan hệ logic. Trong thực tế, publisher kết nối đến RabbitMQ broker, không mở TCP connection trực tiếp đến tiến trình exchange; exchange và queue là các tài nguyên được broker quản lý.

### Phân biệt ba việc thường bị gộp làm một

| Sự kiện | Ý nghĩa | Không có nghĩa là |
| --- | --- | --- |
| **Publish thành công tại client** | Client đã thực hiện lệnh gửi theo API | Broker chắc chắn đã lưu bền và consumer đã xử lý |
| **Exchange route tới queue** | Đã tìm thấy đường định tuyến phù hợp | Consumer đã đọc hoặc ack |
| **Consumer ack delivery** | Consumer đã báo broker xử lý xong theo chính sách ứng dụng | Publisher biết được kết quả nghiệp vụ |

**Publisher confirms** và **consumer acknowledgements** là hai cơ chế khác nhau. Cả hai đều quan trọng nhưng không thay đổi các điều kiện mà binding sử dụng để route message.

## 3. Quan hệ exchange – queue – binding là một đồ thị

Hãy hình dung exchange và queue là **các đỉnh**, còn binding là **cạnh định hướng**. Một exchange có thể có nhiều cạnh tới nhiều queue. Một queue cũng có thể được bind từ nhiều exchange khác nhau.

~~~mermaid
flowchart LR
    E1{"orders.events<br/>Topic"} -->|"order.created"| Q1[("notifications.q")]
    E1 -->|"order.#"| Q2[("audit.q")]
    E2{"billing.events<br/>Direct"} -->|"invoice.paid"| Q2
    E2 -->|"invoice.failed"| Q3[("payment-alerts.q")]
~~~

**`audit.q` có hai đường vào**: một từ `orders.events`, một từ `billing.events`. Consumer audit chỉ cần đọc queue của mình, không cần biết thông điệp ban đầu đi qua exchange nào. Nếu cần phân loại trong consumer, metadata delivery cho biết exchange gốc được broker giao và routing key; body/properties thường cần một `eventType` nhất quán để giải mã đúng schema.

### Một queue có thể có nhiều binding không?

Có. Ví dụ một queue cần nhận hai loại lệnh:

~~~text
Exchange: tasks.direct (direct)
  ├── binding key = image.resize  ──> image.worker.q
  └── binding key = image.crop    ──> image.worker.q
~~~

Message `image.resize` và `image.crop` đều có đường vào `image.worker.q`. Một queue không phải chỉ gắn với một loại công việc duy nhất, nhưng consumer phải biết phân biệt payload và xử lý tương ứng.

### Exchange có thể bind sang exchange khác không?

RabbitMQ hỗ trợ **exchange-to-exchange binding** như một khả năng mở rộng, dùng khi topology cần nhiều bước định tuyến. Tuy nhiên, **đường cơ bản cần nắm vững vẫn là publisher → exchange → queue → consumer**. Không nên thêm tầng exchange trung gian nếu bài toán chỉ cần một exchange và một vài queue; topology nhiều tầng làm debugging khó hơn.

## 4. Binding key và routing key tác động thế nào?

Một **binding** thường được hình thành bằng thao tác:

~~~text
queue.bind(
    destinationQueue,
    sourceExchange,
    bindingKey,
    optionalArguments
)
~~~

**Routing key** nằm ở *message publish*. **Binding key** nằm ở *quy tắc được đăng ký trước*. Cách đối chiếu phụ thuộc **type của exchange**.

| Exchange type | Routing key | Binding key / arguments | Cách quyết định |
| --- | --- | --- | --- |
| **Direct** | Có ý nghĩa | Binding key | Khớp chính xác |
| **Topic** | Có ý nghĩa | Mẫu như `order.*`, `order.#` | Khớp từng từ ngăn bởi dấu chấm |
| **Fanout** | Bị bỏ qua khi route | Binding key không quyết định đường đi | Gửi đến các queue đã bind |
| **Headers** | Bị bỏ qua khi route | Header conditions và `x-match` | So khớp application headers của message |

### Direct exchange: khớp đúng một giá trị

~~~text
Binding: commerce.direct --[order.created]--> notification.q
Publisher: routingKey = "order.created"   => khớp
Publisher: routingKey = "order.cancelled" => không khớp
~~~

Tên `notification.q` không nhất thiết liên quan đến `order.created`. Exchange dùng key của binding, **không tự so sánh với tên queue**.

### Topic exchange: khớp theo mẫu

Routing key của topic exchange thường là một chuỗi nhiều từ phân cách bởi dấu chấm.

- Dấu `*` trong **binding pattern** khớp **đúng một từ**.
- Dấu `#` khớp **không hoặc nhiều từ**.

| Binding pattern | `order.created` | `order.cancelled` | `order.created.eu` | `payment.completed` |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | Có | Không | Không | Không |
| `order.*` | Có | Có | Không | Không |
| `order.#` | Có | Có | Có | Không |
| `*.created` | Có | Không | Không | Không |
| `#` | Có | Có | Có | Có |

Không đặt `order.*` rồi kỳ vọng nó nhận `order.created.eu`; chuỗi đó có **ba từ**, trong khi mẫu chỉ có hai từ.

### Fanout và headers exchange

Fanout lý tưởng khi nhiều ứng dụng phải nhận cùng một sự kiện bất kể routing key. Headers exchange hữu ích khi cần điều kiện như `format=pdf` **và** `tier=vip` (`x-match=all`) hoặc một trong hai (`x-match=any`). Với headers exchange, điều kiện nằm trong **binding arguments** và được so với **application headers**, không phải các trường JSON ở body.

## 5. Default exchange vẫn nằm trong topology

AMQP 0-9-1 có **default exchange**, là direct exchange với **tên rỗng** `""` trong mỗi vhost. Khi queue được khai báo, RabbitMQ tự tạo liên kết ngầm từ default exchange tới queue với binding key bằng chính **tên queue**.

~~~mermaid
flowchart LR
    P["Publisher"] -->|"exchange='', routingKey='jobs.q'"| D{"Default exchange<br/>name = empty string"}
    D -->|"Implicit binding: jobs.q"| Q[("jobs.q")]
~~~

Với Java Client:

~~~java
channel.basicPublish(
    "",
    "jobs.q",
    com.rabbitmq.client.MessageProperties.PERSISTENT_TEXT_PLAIN,
    bodyBytes
);
~~~

Đối với Spring AMQP, một cách gọi phổ biến là:

~~~java
rabbitTemplate.convertAndSend("jobs.q", "JOB-1001");
~~~

Ở cấu hình template mặc định, cú pháp ngắn này publish qua default exchange và sử dụng tên queue làm routing key. **Đó không phải bằng chứng rằng producer có thể bỏ qua exchange**: lệnh publish vẫn có trường exchange, chỉ là giá trị rỗng.

**Không tạo binding thủ công vào default exchange.** RabbitMQ quản lý liên kết ngầm với queue theo ngữ nghĩa riêng của default exchange. Nếu muốn điều kiện định tuyến linh hoạt, hãy khai báo **exchange có tên** và binding tường minh.

## 6. Một topology minh họa cho hệ thống đơn hàng

Ta thiết kế ba tính năng:

- **Notification Service** chỉ nhận `order.created` để gửi thông báo.
- **Analytics Service** nhận mọi sự kiện thuộc miền `order`.
- **Billing Service** chỉ nhận `payment.completed` để ghi nhận thanh toán.

Đề xuất **topic exchange** `commerce.events` và ba queue:

~~~mermaid
flowchart LR
    O["Order / Payment Services<br/>Publishers"] -->|"event routing key"| X{"commerce.events<br/>Topic"}
    subgraph V["Vhost: commerce-dev"]
        X -->|"order.created"| N[("commerce.notification.q")]
        X -->|"order.#"| A[("commerce.analytics.q")]
        X -->|"payment.completed"| B[("commerce.billing.q")]
    end
    N --> NC["Notification"]
    A --> AC["Analytics"]
    B --> BC["Billing"]
~~~

Ma trận kết quả:

| Routing key publisher gửi | Notification | Analytics | Billing |
| --- | :---: | :---: | :---: |
| `order.created` | Nhận | Nhận | — |
| `order.cancelled` | — | Nhận | — |
| `order.created.eu` | — | Nhận | — |
| `payment.completed` | — | — | Nhận |
| `inventory.low` | — | — | — |

**Giả định:** không có binding nào khác, chưa cấu hình alternate exchange và exchange thuộc loại topic. Trong thực tế, kết quả còn phụ thuộc topology đang tồn tại ở thời điểm publish và trạng thái queue.

### Tại sao mỗi chức năng có một queue riêng?

Khi `Notification Service` gặp sự cố, message có thể tích lũy tại `commerce.notification.q` mà không bị `Analytics Service` “lấy mất”. Analytics tiếp tục đọc queue riêng. Các queue độc lập cũng cho phép:

- Thiết lập số consumer, prefetch, TTL hoặc chiến lược lỗi khác nhau.
- Theo dõi backlog và thời gian xử lý riêng cho từng chức năng.
- Triển khai chức năng mới bằng cách **thêm queue + binding**, không cần sửa publisher phát sự kiện.

Tuy nhiên, nếu nhóm analytics thêm binding hôm nay, những message đã phát **trước khi binding có hiệu lực** không tự được phát lại vào queue mới. Exchange thông thường **không giữ lịch sử sự kiện** để các queue đăng ký muộn truy đọc.

## 7. Một queue với nhiều consumer khác nhiều queue độc lập

Đây là khác biệt đặc biệt quan trọng khi vẽ topology:

~~~mermaid
flowchart LR
    E{"orders.events"} --> Q1[("notification.q")]
    E --> Q2[("analytics.q")]
    Q1 --> N1["Notification instance A"]
    Q1 --> N2["Notification instance B"]
    Q2 --> A1["Analytics instance"]
~~~

- **Hai queue** `notification.q` và `analytics.q` nhận message một cách độc lập khi binding khớp.
- **Hai consumer** A/B cùng đọc `notification.q` thường là **competing consumers**: các delivery trong queue được phân phối để chia công việc, không phải mỗi instance đều nhận tất cả message.
- Khi consumer thất bại trước ack, message có thể được redeliver; thứ tự và consumer nhận lại không nhất thiết giống lượt đầu.

Nếu nghiệp vụ cần **hai hệ thống xử lý cùng một sự kiện**, hãy tạo **hai queue riêng**. Nếu cần **tăng thông lượng cho cùng một nhiệm vụ**, có thể tăng consumer trên **một queue**, nhưng cần xem ordering, prefetch, concurrency và idempotency.

## 8. Vhost, quyền truy cập và phạm vi của topology

Mỗi exchange, queue và binding thuộc **một vhost cụ thể**. Exchange `commerce.events` ở `commerce-dev` không phải cùng tài nguyên với exchange cùng tên ở `commerce-prod`.

~~~text
RabbitMQ broker / cluster
├── Vhost commerce-dev
│   ├── Exchange commerce.events
│   └── Queues notification.q, analytics.q
└── Vhost commerce-prod
    ├── Exchange commerce.events
    └── Queues notification.q, analytics.q
~~~

**Không thể bind trực tiếp một queue ở vhost này với exchange ở vhost khác** bằng binding AMQP thông thường. Muốn chuyển message giữa vhost, cần một ứng dụng cầu nối, Shovel/Federation phù hợp hoặc một cơ chế đồng bộ khác.

Việc khai báo và sử dụng topology phụ thuộc quyền RabbitMQ:

| Quyền trên vhost/tài nguyên | Ví dụ tác vụ |
| --- | --- |
| **configure** | Khai báo exchange/queue hoặc một số thao tác thay đổi topology |
| **write** | Publish vào exchange; một số thao tác binding cần quyền bổ sung |
| **read** | Consumer đọc queue; một số thao tác binding cần quyền bổ sung |

Không dùng user quản trị làm tài khoản runtime chỉ vì thao tác declare bị từ chối. Hệ thống production có thể tách tài khoản **bootstrap topology** với publisher và consumer chỉ có quyền cần thiết.

Vhost giúp cô lập tên và quyền, nhưng nhiều vhost vẫn có thể dùng chung node, RAM, đĩa, CPU và miền lỗi. Vhost **không tự tạo cluster riêng**.

## 9. Thuộc tính topology ảnh hưởng vòng đời và khả năng khôi phục

Khi thiết kế exchange hoặc queue, không chỉ chọn tên và binding key:

| Tài nguyên | Thuộc tính | Cần quyết định |
| --- | --- | --- |
| Exchange | `type` | direct, topic, fanout hay headers? |
| Exchange | `durable` | Định nghĩa exchange có cần tồn tại qua restart? |
| Exchange | `autoDelete` | Có phù hợp để broker tự xóa khi thỏa điều kiện vòng đời? |
| Queue | `durable` | Định nghĩa queue có cần khôi phục qua restart? |
| Queue | `exclusive` | Có gắn với một connection, bị xóa khi connection kết thúc? |
| Queue | `autoDelete` | Có bị tự xóa sau điều kiện lifecycle liên quan consumer? |
| Queue | `x-queue-type` / policy | Chọn classic, quorum hoặc kiểu khác theo phiên bản? |
| Binding | key/arguments | Điều kiện routing có đúng hợp đồng publisher? |
| Message | `deliveryMode`, `messageId`, headers | Có cần persistent, truy vết, schema và xử lý trùng? |

**Durable exchange + durable queue không tự bảo đảm message persistent.** Cần kết hợp thuộc tính message, publisher confirms, lưu trữ broker, kiểu queue và thiết kế xử lý lỗi. **Quorum queue** cung cấp replication theo điều kiện quorum, nhưng không thay đổi nguyên lý exchange/binding quyết định đường đi.

### Khai báo lại tài nguyên phải tương thích

Nếu `commerce.events` đã tồn tại dưới dạng `topic`, ứng dụng phiên bản mới cố khai báo nó thành `direct` thường sẽ gặp `PRECONDITION_FAILED` và channel bị đóng. Tương tự, nếu queue cùng tên đã tồn tại với thuộc tính không tương đương, một lần declare có thể thất bại.

**Không sửa topology production bằng cách xóa exchange/queue đang có message rồi chạy lại ứng dụng.** Khi cần thay exchange type, queue type, tên routing key hoặc cấu trúc binding, phải có kế hoạch migration và kiểm soát backlog.

## 10. Khai báo topology bằng RabbitMQ Java Client

Ví dụ sau dùng dependency **`com.rabbitmq:amqp-client`**, giả định broker ở `localhost:5672`, vhost `commerce-dev` đã tồn tại và user có quyền khai báo topology. Toàn bộ tên được thống nhất với sơ đồ mục 6.

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

public final class CommerceTopologyDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("commerce-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            String exchange = "commerce.events";
            channel.exchangeDeclare(
                exchange, BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare(
                "commerce.notification.q", true, false, false, null);
            channel.queueDeclare(
                "commerce.analytics.q", true, false, false, null);
            channel.queueDeclare(
                "commerce.billing.q", true, false, false, null);

            channel.queueBind(
                "commerce.notification.q", exchange, "order.created");
            channel.queueBind(
                "commerce.analytics.q", exchange, "order.#");
            channel.queueBind(
                "commerce.billing.q", exchange, "payment.completed");

            // Confirm phản ánh trạng thái publish ở phía broker;
            // không chứng minh consumer đã hoàn thành.
            channel.confirmSelect();
            String json = "{\"orderId\":\"ORD-1001\","
                + "\"eventType\":\"order.created\"}";
            byte[] body = json.getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .deliveryMode(2)
                .build();

            channel.basicPublish(
                exchange,
                "order.created",
                props,
                body
            );
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Publish confirmed");
        }
    }
}
~~~

Trong code:

1. `exchangeDeclare` khai báo topic exchange bền vững.
2. `queueDeclare` tạo **ba queue riêng**, cùng `durable=true`, `exclusive=false`, `autoDelete=false`.
3. `queueBind` tạo **ba cạnh định tuyến** từ exchange tới các queue.
4. `basicPublish` chỉ nêu tên exchange + routing key, **không nêu queue đích**.
5. `confirmSelect` và `waitForConfirmsOrDie` giúp theo dõi publisher confirm cho ví dụ. Đây chưa phải một publisher production hoàn chỉnh: cần xử lý timeout/nack, message không route được, retry có backoff và idempotency.

Vì `order.created` khớp hai binding `order.created` và `order.#`, hai queue notification/analytics có thể cùng nhận message. Queue billing không nhận. Không chạy lại chương trình nhiều lần nếu muốn đếm chính xác một message ban đầu; mỗi lần chạy tiếp tục publish thêm một bản.

### Ghi chú về channel và quyền

Một connection AMQP chọn đúng **một vhost** khi mở. Channel tạo trên connection đó dùng topology của cùng vhost. Trong ứng dụng đa luồng, không nên chia sẻ một channel Java Client để nhiều publisher dùng đồng thời không kiểm soát. Nên tái sử dụng connection hợp lý và quản lý vòng đời channel.

Nếu publisher runtime không có quyền `configure`, việc chạy các lệnh declare trong ví dụ có thể bị từ chối ngay cả khi quyền publish hợp lệ. Trong production, có thể tách bước triển khai topology sang một tiến trình/tài khoản phù hợp.

## 11. Khai báo topology bằng Spring AMQP

Với **Spring Boot** và `spring-boot-starter-amqp`, ví dụ `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: commerce-dev
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
~~~

Spring AMQP có thể khai báo Exchange, Queue và Binding dưới dạng bean:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CommerceTopologyConfig {
    public static final String EXCHANGE = "commerce.events";
    public static final String NOTIFY_QUEUE = "commerce.notification.q";
    public static final String ANALYTICS_QUEUE = "commerce.analytics.q";
    public static final String BILLING_QUEUE = "commerce.billing.q";

    @Bean
    TopicExchange commerceEvents() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue notificationQueue() {
        return QueueBuilder.durable(NOTIFY_QUEUE).build();
    }

    @Bean
    Queue analyticsQueue() {
        return QueueBuilder.durable(ANALYTICS_QUEUE).build();
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(BILLING_QUEUE).build();
    }

    @Bean
    Binding notificationBinding(
            @Qualifier("notificationQueue") Queue queue,
            TopicExchange commerceEvents) {
        return BindingBuilder.bind(queue)
            .to(commerceEvents).with("order.created");
    }

    @Bean
    Binding analyticsBinding(
            @Qualifier("analyticsQueue") Queue queue,
            TopicExchange commerceEvents) {
        return BindingBuilder.bind(queue)
            .to(commerceEvents).with("order.#");
    }

    @Bean
    Binding billingBinding(
            @Qualifier("billingQueue") Queue queue,
            TopicExchange commerceEvents) {
        return BindingBuilder.bind(queue)
            .to(commerceEvents).with("payment.completed");
    }
}
~~~

Ở đây dùng `@Qualifier` vì có **nhiều bean cùng kiểu `Queue`**. Việc chọn đúng queue cho binding không phụ thuộc tên tham số có còn được giữ lúc compile hay không.

Với cấu hình quản trị topology thích hợp, `RabbitAdmin` có thể declare các bean lên broker khi ứng dụng kết nối. Trong môi trường thật, có thể dùng migration/bootstrapping của nhóm vận hành và không cho tài khoản publisher quyền sửa topology.

### Publisher gửi vào exchange

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class CommerceEventPublisher {
    private final RabbitTemplate template;

    public CommerceEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void orderCreated(String orderId) {
        template.convertAndSend(
            CommerceTopologyConfig.EXCHANGE,
            "order.created",
            orderId
        );
    }
}
~~~

### Consumer đọc từ queue

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationConsumer {
    @RabbitListener(queues = CommerceTopologyConfig.NOTIFY_QUEUE)
    public void handle(String orderId) {
        System.out.println("Notify: " + orderId);
    }
}

@Component
public class AnalyticsConsumer {
    @RabbitListener(queues = CommerceTopologyConfig.ANALYTICS_QUEUE)
    public void handle(String orderId) {
        System.out.println("Analytics: " + orderId);
    }
}
~~~

Đặt **mỗi lớp `public` ở một tệp Java riêng** nếu ghép code vào dự án. Cả publisher và consumer dùng vhost đã cấu hình trong connection factory, nhưng **publisher biết exchange**, còn consumer **biết queue**. Trong chế độ listener acknowledgement `AUTO` thông dụng, Spring AMQP thường ack khi listener hoàn tất thành công; retry/requeue khi exception phụ thuộc cấu hình container.

Ví dụ tập trung vào topology nên chưa xử lý bảo đảm end-to-end. Với sự kiện quan trọng, cần bổ sung xác nhận publisher, xử lý unroutable, error handler, DLQ và idempotency.

## 12. Thực hành: vẽ topology rồi kiểm chứng trên broker

**Mục tiêu:** không chỉ đọc sơ đồ mà tự xác minh mỗi cạnh binding đưa message đến queue nào. Dùng vhost lab riêng `commerce-dev` (hoặc vhost thử nghiệm được cấp), tránh sử dụng dữ liệu production.

### 12.1. Chuẩn bị

Cần RabbitMQ đã bật **Management UI** hoặc có quyền chạy CLI, cùng một tài khoản đủ quyền tạo exchange/queue/binding trên vhost lab.

| Tài nguyên | Thuộc tính cần tạo |
| --- | --- |
| Exchange `commerce.events` | Type = **topic**, durable = true |
| `commerce.notification.q` | Durable queue |
| `commerce.analytics.q` | Durable queue |
| `commerce.billing.q` | Durable queue |
| Binding notification | `commerce.events` → `commerce.notification.q`, key = `order.created` |
| Binding analytics | `commerce.events` → `commerce.analytics.q`, key = `order.#` |
| Binding billing | `commerce.events` → `commerce.billing.q`, key = `payment.completed` |

Tạo bằng **Management UI** hoặc chạy một trong các ví dụ Java/Spring ở trên. Không cần khai báo trùng lặp bằng cả ba cách. Nếu topology đã tồn tại, kiểm tra thuộc tính trước khi khai báo lại.

### 12.2. Kiểm tra binding

Mở exchange `commerce.events` trong Management UI, xem danh sách binding và đối chiếu đủ ba queue. Từ môi trường quản trị RabbitMQ, có thể chạy các lệnh chỉ đọc:

~~~bash
rabbitmqctl list_exchanges -p commerce-dev name type durable
rabbitmqctl list_queues -p commerce-dev name durable messages_ready consumers
rabbitmqctl list_bindings -p commerce-dev
~~~

Nếu broker ở Docker, chạy `rabbitmqctl` thông qua `docker exec <container>` phù hợp; trên Kubernetes, dùng phương thức quản trị pod được tổ chức cho phép.

### 12.3. Gửi bốn message

Trong Management UI, chọn **đúng vhost `commerce-dev`**, mở exchange `commerce.events`, publish lần lượt:

| Message | Routing key | Body minh họa | Queue dự kiến |
| --- | --- | --- | --- |
| **A** | `order.created` | `{"eventId":"A","orderId":"O-1001"}` | Notification, Analytics |
| **B** | `order.cancelled` | `{"eventId":"B","orderId":"O-1001"}` | Analytics |
| **C** | `payment.completed` | `{"eventId":"C","orderId":"O-1001"}` | Billing |
| **D** | `inventory.low` | `{"eventId":"D","sku":"P-1"}` | Không queue nào theo topology này |

Nếu queue ban đầu trống, **chưa có consumer**, không có binding bổ sung và chưa cấu hình alternate exchange:

| Queue | Số message ready mong đợi sau A–D |
| --- | ---: |
| `commerce.notification.q` | **1** |
| `commerce.analytics.q` | **2** |
| `commerce.billing.q` | **1** |

Sau đó chạy consumer để xem message được xử lý. Nếu consumer đã hoạt động, queue có thể hiển thị `messages_ready = 0` vì message được giao và ack rất nhanh; hãy xem log consumer hoặc số liệu delivered/acked trước khi kết luận routing sai.

### 12.4. Thử thay đổi topology

Thêm binding:

~~~text
commerce.events --[inventory.#]--> commerce.analytics.q
~~~

Publish một message `inventory.low` **mới**. Lần này analytics queue nhận được. **Message D đã gửi trước khi thêm binding không tự xuất hiện lại** vì topic exchange không giữ lịch sử để replay.

Nếu không cần binding mới sau lab, gỡ đúng binding vừa thêm; không xóa queue chung đang có dữ liệu chỉ để làm sạch thí nghiệm.

## 13. Message không được định tuyến: vấn đề topology, không nhất thiết là kết nối

Một message có thể được publish vào exchange hợp lệ nhưng **không khớp binding nào**. Khi đó:

~~~mermaid
flowchart LR
    P["Publisher<br/>routingKey=inventory.low"] --> X{"commerce.events"}
    X -->|"Không có binding inventory.*"| N["Không queue nào phù hợp"]
~~~

Nếu `mandatory=false` và không có cấu hình alternate exchange phù hợp, message không route được có thể bị broker loại bỏ. **Không có một consumer nào có thể đọc message đó từ exchange sau này.**

Cần phân biệt:

| Hiện tượng | Nguyên nhân khả dĩ | Hướng điều tra |
| --- | --- | --- |
| Publish vào exchange không tồn tại | Sai tên exchange hoặc vhost | Broker có thể đóng channel với `NOT_FOUND` |
| Exchange tồn tại nhưng không queue nào nhận | Binding key không khớp, chọn sai exchange/type | Kiểm tra routing key và toàn bộ binding |
| Queue nhận nhưng message `ready=0` | Consumer đã nhận/ack ngay | Xem log, delivered/acked, unacknowledged |
| Có hai queue nhận cùng message | Hai binding độc lập khớp | Đúng nếu nghiệp vụ cần fan-out sự kiện |
| Một queue chứa message trùng nghiệp vụ | Redelivery hoặc application retry | Kiểm tra messageId/eventId và idempotency |
| Declare báo `PRECONDITION_FAILED` | Tài nguyên cùng tên đã tồn tại với thuộc tính khác | Kiểm tra topology hiện tại, lập kế hoạch migration |

### `mandatory`, publisher returns và alternate exchange

Publisher có thể đặt **`mandatory=true`** và đăng ký callback xử lý **basic.return** để phát hiện publish vào exchange nhưng không được route tới queue. Với Spring AMQP, có thể cấu hình `publisher-returns`, `RabbitTemplate.mandatory` cùng callback/CorrelationData phù hợp. **Alternate exchange** cũng là một lựa chọn để đưa message chưa có đích sang một exchange khác theo cấu hình.

**Publisher confirm không thay thế publisher return.** Một publish không có đường định tuyến vẫn có thể được broker confirm; confirm không bảo đảm message đã tới **queue mong muốn**. Và ngay cả khi message vào queue, confirm cũng không có nghĩa consumer đã xử lý.

## 14. Topology lỗi thời, deploy thay đổi và vấn đề tương thích

Sơ đồ đúng hôm nay có thể sai sau khi đổi tên service, event hoặc queue. Một số thay đổi cần phân loại:

| Thay đổi | Rủi ro | Cách tiếp cận |
| --- | --- | --- |
| Thêm queue + binding mới | Consumer mới chỉ nhận sự kiện từ thời điểm binding hoạt động | Tạo trước khi bật consumer/publisher phù hợp, nếu cần |
| Gỡ binding cũ | Event mới không còn đến queue đó | Kiểm tra hợp đồng với nhóm tiêu thụ |
| Đổi routing key `order.created` → `orders.created` | Publisher/consumer không khớp | Chuyển tiếp qua thời gian tương thích, cập nhật đồng bộ |
| Đổi direct exchange thành topic cùng tên | Declare có thể lỗi vì type không tương đương | Tạo exchange mới, migration và chuyển publisher |
| Đổi queue classic ↔ quorum cùng tên | Không thể chỉ declare lại để đổi type | Lập kế hoạch queue mới và chuyển lưu lượng |
| Đổi auto-delete/exclusive/durable | Có thể làm queue biến mất hoặc declare lỗi | Thử trên staging; không xóa dữ liệu thiếu kế hoạch |

### Ai nên sở hữu topology?

Trong lab, mỗi ứng dụng có thể tự declare tài nguyên để tiết kiệm thao tác. Trong production cần một **nguồn chân lý** cho tên exchange/queue/binding và schema sự kiện:

- Dùng code/config có version, review và triển khai có kiểm soát.
- Làm rõ ai tạo exchange/queue/binding và ai chỉ publish/consume.
- Đặt tên theo miền nghiệp vụ, không theo tên container hoặc hostname tạm.
- Kiểm thử tương thích publisher/consumer khi thêm hoặc gỡ binding.
- Không cho mọi ứng dụng quyền `configure` rộng nếu không cần.

Hãy phân biệt **topology khai báo được** và **topology đang tồn tại**. Nếu tài nguyên bị xóa thủ công hoặc khai báo thất bại trong một lần deploy, sơ đồ trong repository không phản ánh đúng trạng thái broker; cần đối chiếu Management UI/CLI thực tế.

## 15. Topology cho retry, DLQ và độ tin cậy

**DLQ cũng là một queue** và thường được nối qua một **dead-letter exchange (DLX)**. Khi message bị reject/nack không requeue, hết TTL hoặc đáp ứng điều kiện dead-letter khác, broker có thể publish message theo cơ chế dead-letter đến DLX đã cấu hình để được route vào queue xử lý lỗi.

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"commerce.events"}
    E -->|"order.created"| Q[("notification.q")]
    Q -->|"reject / expire theo chính sách"| D{"notification.dlx"}
    D -->|"binding DLQ"| L[("notification.dlq")]
    Q --> C["Notification consumer"]
~~~

**Không phải mọi `nack` đều đi DLQ**: nếu `requeue=true` thì message có thể được đưa lại vào queue nguồn; nếu thiếu DLX hoặc không có route/điều kiện phù hợp, message bị dead-letter có thể không đến DLQ như mong muốn. RabbitMQ khuyến nghị quản lý một số thông số như DLX bằng **policy** khi thích hợp, thay vì gắn cứng mọi argument vào khai báo ứng dụng.

Một topology chịu lỗi tốt thường còn có:

- **Publisher confirms** và xử lý kết quả không chắc chắn khi mất kết nối.
- **Consumer acknowledgement** sau khi thực sự hoàn thành công việc.
- **Idempotency** qua `eventId` hoặc khóa nghiệp vụ vì retry/redelivery có thể gây trùng.
- **Giới hạn retry** và phân biệt lỗi tạm thời với message lỗi vĩnh viễn.
- **Durable queue / persistent message**, lựa chọn quorum queue và replica phù hợp với yêu cầu chịu lỗi.
- **Giám sát backlog, rate, returned messages, DLQ**, cùng cảnh báo CPU/RAM/đĩa của broker.

Những cơ chế này **bổ sung cho topology**, chứ không thay thế exchange/queue/binding.

## 16. Hiệu năng, bảo mật và quản trị topology

Topology phức tạp ảnh hưởng tới quan sát và vận hành:

| Quyết định | Tác động cần cân nhắc |
| --- | --- |
| Một sự kiện vào nhiều queue | Nhiều bản sao để các consumer độc lập xử lý, nhưng tăng lưu lượng và dung lượng |
| Binding topic quá rộng như `#` | Queue có thể nhận nhiều sự kiện không cần thiết, dẫn đến backlog |
| Quá nhiều queue nhỏ | Tăng số tài nguyên và chi phí theo dõi/quản lý |
| Một queue quá nhiều consumer | Có thể tăng thông lượng, nhưng thứ tự xử lý và độ song song phức tạp hơn |
| Cùng vhost cho nhiều ứng dụng | Dễ vận hành tập trung nhưng cần ACL, giới hạn và quan sát chặt chẽ |
| Chia vhost dev/prod nhưng vẫn cùng cluster | Cô lập namespace, **không cô lập tài nguyên vật lý** |
| Tạo queue ngay trong handler mỗi message | Có thể gây tăng topology vô hạn hoặc cạnh tranh declare |

Một số nguyên tắc:

1. **Đặt tên có ý nghĩa và ổn định**: `commerce.events`, `commerce.notification.q`, `commerce.notification.dlq`.
2. **Giới hạn quyền** theo user, vhost, tên tài nguyên; bật TLS khi kết nối qua môi trường cần mã hóa.
3. **Giám sát theo queue**, không chỉ số tổng của cluster: messages ready, unacknowledged, consumer count, publish/deliver/ack rate.
4. **Dùng prefetch và concurrency** để cân bằng tải consumer; giám sát memory/disk alarm và flow control broker.
5. **Kiểm tra topology sau deploy** bằng Management UI/CLI hoặc bài smoke test publish có định danh và trace.
6. **Không thay đổi trực tiếp production** khi chưa hiểu tác động của delete/bind/unbind với message đang lưu.

## 17. Sai lầm thường gặp khi đọc sơ đồ

**“Publisher gửi trực tiếp vào queue, exchange là không cần thiết.”** Trong AMQP 0-9-1, publish vẫn gửi tới một exchange; khi dùng tên exchange rỗng, đó là **default exchange**.

**“Binding gắn consumer với queue.”** Sai. Binding chủ yếu liên kết **exchange với queue** hoặc một exchange khác. Consumer **subscribe** vào queue.

**“Mỗi binding khớp sẽ tạo một bản sao trong cùng queue.”** Không phải cách hiểu đúng của routing: nếu nhiều binding của cùng một exchange dẫn đến cùng một queue, message không cần được nhân bản theo số binding.

**“Hai consumer của một queue đều nhận cùng message.”** Sai trong mô hình competing consumers thông thường. Muốn hai chức năng nhận mọi sự kiện, hãy dùng queue riêng cho mỗi chức năng.

**“Routing key phải bằng tên queue.”** Chỉ thường trùng trong trường hợp **default exchange**; direct/topic exchange dùng binding key/pattern do thiết kế quyết định.

**“Chọn durable exchange là đủ bảo đảm message không mất.”** Sai. Độ bền message còn phụ thuộc queue, persistence, confirms, storage, TTL, lỗi và topology.

**“Thêm binding sau sẽ nhận lại message đã publish trước.”** Sai. Exchange thông thường không lưu lịch sử để replay.

**“Đã nhận publisher confirm là chắc chắn consumer xử lý xong.”** Sai. Confirm, routing và consumer acknowledgement là các giai đoạn khác nhau.

## 18. Checklist nghiệm thu sơ đồ topology

- [ ] Biết rõ vhost và quyền user dùng cho publisher/consumer.
- [ ] Sơ đồ có exchange, queue, binding và chiều routing đúng.
- [ ] Ghi rõ exchange type và cách khớp routing key hoặc headers.
- [ ] Biết queue nào có bản sao riêng, queue nào có nhiều competing consumers.
- [ ] Đặt rõ tên exchange, queue, routing key và binding key trong code/config.
- [ ] Exchange/queue có thuộc tính durable, auto-delete, exclusive và queue type phù hợp.
- [ ] Đã thử ít nhất một message **khớp** và một message **không khớp** binding.
- [ ] Có cách phát hiện message **unroutable** khi nghiệp vụ yêu cầu.
- [ ] Có phương án confirm, acknowledgement, retry/DLQ, idempotency và giám sát.
- [ ] Có quy trình migration nếu cần đổi exchange type, queue type hoặc routing key.

## 19. Câu hỏi tự đánh giá

1. Hãy mô tả **ba tài nguyên exchange, queue, binding** trên một sơ đồ. Thành phần nào quyết định đường đi và thành phần nào lưu message chờ consumer?
2. Với topic exchange, `order.created` khớp binding `order.*` và `order.#` không? `order.created.eu` thì sao?
3. Một queue được bind từ hai exchange khác nhau có hợp lệ không? Consumer biết nó cần subscribe vào tài nguyên nào?
4. Nếu hai queue cùng bind `order.created`, mỗi queue có thể nhận message không? Nếu hai consumer cùng đọc một queue thì khác thế nào?
5. Vì sao `basicPublish("", "jobs.q", ...)` vẫn sử dụng exchange?
6. Một publisher nhận confirm nhưng không queue nào nhận message. Có thể xảy ra không và cần quan sát cơ chế gì?
7. Khi thêm queue analytics và binding hôm nay, tại sao các sự kiện hôm qua không tự xuất hiện?
8. Nếu phiên bản mới đổi exchange `commerce.events` từ topic thành direct cùng tên, điều gì có thể xảy ra lúc declare?
9. Vhost giúp cô lập những gì? Nó có giúp chống mất dữ liệu khi cả node hoặc ổ đĩa bị hỏng không?
10. Hãy vẽ thêm DLX và DLQ cho notification queue rồi chỉ ra khi nào message sẽ đến DLQ, và vì sao `requeue=true` không đồng nghĩa chuyển vào DLQ.

## 20. Tài liệu tham khảo

- [RabbitMQ — AMQP 0-9-1 Model](https://www.rabbitmq.com/tutorials/amqp-concepts): exchange, queue, routing key và binding.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange type, default exchange và routing.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): vòng đời và thuộc tính queue.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish và message không được định tuyến.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): giới hạn trách nhiệm của publisher và consumer.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): định tuyến message sang DLX/DLQ.
- [RabbitMQ — Java Tutorials](https://www.rabbitmq.com/tutorials): ví dụ routing và publish/subscribe.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): khai báo Exchange/Queue/Binding và `RabbitTemplate`.

### Ghi nhớ

**RabbitMQ messaging topology là đồ thị liên kết exchange, queue và binding trong một vhost.** Publisher publish tới exchange cùng routing key/properties; exchange dùng loại định tuyến và binding để đưa message tới **0, 1 hoặc nhiều queue**; consumer đọc từ queue rồi ack/nack. **Binding không nối consumer với queue**, và nhiều consumer cùng queue không có nghĩa tất cả đều nhận cùng message. Hiểu đúng sơ đồ giúp thêm dịch vụ mà không sửa publisher, nhận diện message unroutable và thiết kế riêng các đường retry/DLQ. Để vận hành tin cậy, cần kết hợp topology với publisher confirms/returns, durable và quorum queues theo yêu cầu, consumer acknowledgements, idempotency, kiểm soát tải, bảo mật và giám sát cluster.
