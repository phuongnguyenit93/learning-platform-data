# Exchange là gì và vì sao producer thường gửi qua exchange

Khi viết một hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, lập trình viên thường thấy hai khái niệm xuất hiện cùng nhau: **producer (publisher)** tạo thông điệp, còn **consumer** nhận thông điệp từ **queue**. Vậy tại sao producer không đơn giản gửi thẳng vào queue, mà phần lớn ví dụ lại dùng thêm **exchange**?

Trong RabbitMQ sử dụng giao thức **AMQP 0-9-1**, **exchange là điểm tiếp nhận thông điệp do publisher gửi và quyết định thông điệp sẽ đi tới queue nào** theo loại exchange cùng các quy tắc liên kết (*binding*). Nó cho phép producer phát một sự kiện mà không cần biết có bao nhiêu dịch vụ quan tâm, chúng đang tiêu thụ queue nào hoặc sẽ được mở rộng như thế nào. Hiểu exchange là nền tảng của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** để thiết kế routing, viết publisher/consumer Java hoặc Spring AMQP và tiếp tục học publisher confirm, acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Exchange nằm ở đâu trong đường đi của một message?

Một luồng phổ biến gồm bốn thành phần chính:

~~~mermaid
flowchart LR
    P["Order Service<br/>Producer / publisher"] -->|"basic.publish<br/>exchange + routing key"| E{"orders.events<br/>Exchange"}
    E -->|"Binding: order.created"| Q1[("notification.q")]
    E -->|"Binding: order.created"| Q2[("analytics.q")]
    Q1 --> C1["Notification Service<br/>Consumer"]
    Q2 --> C2["Analytics Service<br/>Consumer"]
~~~

Trong sơ đồ:

1. `Order Service` tạo sự kiện `order.created`.
2. Producer **publish** thông điệp đến exchange `orders.events`, kèm **routing key** `order.created`.
3. Exchange đối chiếu cấu hình binding và định tuyến đến `notification.q` cùng `analytics.q`.
4. Consumer của từng queue nhận và xử lý thông điệp của mình; hai dịch vụ có thể hoạt động với tốc độ khác nhau.

Thông điệp không được consumer đọc trực tiếp từ exchange. **Consumer tiêu thụ từ queue.** Exchange làm nhiệm vụ định tuyến khi thông điệp được publish; queue mới là nơi giữ thông điệp chờ được giao hoặc xử lý theo cấu hình. Exchange thông thường **không phải kho lưu trữ message để consumer đến đọc lại**.

### Các khái niệm không nên nhầm

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Publisher/producer** | Tạo và gửi message | `Order Service` |
| **Exchange** | Nhận message và chọn đích theo thuật toán routing | `orders.events` |
| **Queue** | Giữ message và giao cho consumer | `notification.q` |
| **Binding** | Quy tắc nối một exchange với queue (hoặc một exchange khác trong cấu hình hỗ trợ) | `orders.events → notification.q` |
| **Routing key** | Chuỗi producer đặt để exchange dùng khi định tuyến | `order.created` |
| **Binding key** | Chuỗi/mẫu gắn với binding, được diễn giải theo loại exchange | `order.*` |
| **Consumer** | Nhận delivery từ queue, xử lý rồi ack/nack | `Notification Service` |

**Routing key không phải tên queue** theo quy tắc chung. Một số cấu hình, đặc biệt **default exchange**, khiến hai giá trị trùng nhau nên dễ dẫn đến hiểu nhầm.

## 2. Vì sao không buộc producer biết từng queue?

Giả sử ban đầu đơn hàng chỉ cần gửi email, sau đó doanh nghiệp bổ sung thống kê, phòng chống gian lận và đồng bộ CRM.

**Cách phụ thuộc trực tiếp vào đích:**

~~~text
Order Service
  ├── gửi đến notification.q
  ├── gửi đến analytics.q
  ├── gửi đến fraud.q
  └── gửi đến crm.q
~~~

Khi đó producer phải biết danh sách từng queue, có thể phải phát lại cùng một sự kiện vào nhiều đích và cần sửa mã khi bổ sung chức năng. Cách này gắn chặt nhà phát sự kiện với chi tiết triển khai của nhà nhận.

**Cách dùng exchange:**

~~~text
Order Service -> orders.events (routing key: order.created)
                   ├── notification.q
                   ├── analytics.q
                   ├── fraud.q
                   └── crm.q
~~~

Khi thêm một dịch vụ, nhóm vận hành hoặc ứng dụng triển khai có thể tạo queue và binding phù hợp. Producer vẫn phát `order.created` đến một exchange đã được quy ước.

Những lợi ích trực tiếp:

- **Tách rời địa chỉ (decoupling):** producer biết exchange và hợp đồng sự kiện, không phải từng queue hay instance consumer.
- **Định tuyến linh hoạt:** một message có thể được gửi vào **0, 1 hoặc nhiều queue** tùy quy tắc binding, loại exchange và cấu hình.
- **Dễ thêm bên nhận:** một consumer mới có thể có queue riêng để đọc cùng sự kiện mà không sửa publisher.
- **Phân tách trách nhiệm:** publisher mô tả *điều xảy ra*; exchange và topology quyết định *ai nhận*.
- **Thay đổi năng lực tiêu thụ:** mỗi dịch vụ có thể sở hữu queue riêng và tăng/giảm số instance consumer độc lập.

**Đánh đổi:** phải quản lý topology và hợp đồng routing key cẩn thận. Nếu cấu hình binding sai, message có thể không đến queue mong muốn. Exchange không tự sửa sai hợp đồng giữa các dịch vụ.

## 3. Binding là cầu nối giữa exchange và queue

RabbitMQ định tuyến theo những **binding** đã được khai báo, thay vì tự đoán queue cần gửi. Với `direct exchange`, binding key thường phải **khớp chính xác** routing key.

Ví dụ:

| Exchange | Queue đích | Binding key |
| --- | --- | --- |
| `orders.events` | `notification.q` | `order.created` |
| `orders.events` | `analytics.q` | `order.created` |
| `orders.events` | `billing.q` | `order.paid` |

Nếu đây là direct exchange:

- Publish routing key `order.created` sẽ vào `notification.q` và `analytics.q`.
- Publish routing key `order.paid` sẽ vào `billing.q`.
- Publish routing key `order.cancelled` sẽ **không vào queue nào theo ba binding trên**, trừ khi còn binding khác hoặc cơ chế định tuyến thay thế.

Một queue có thể nhận từ **nhiều exchange** qua các binding khác nhau. Một exchange có thể nối tới **nhiều queue**. Với routing một thông điệp khớp nhiều binding dẫn đến **cùng một queue**, RabbitMQ không chủ đích tạo một bản sao riêng cho từng binding trong queue đó.

### Hai queue khác nhau hay hai consumer của cùng queue?

Đây là hai nhu cầu khác biệt:

| Mục tiêu | Thiết kế thường dùng | Hành vi |
| --- | --- | --- |
| **Mỗi dịch vụ cần xử lý cùng một sự kiện** | Mỗi dịch vụ có **queue riêng**, cùng nhận qua một exchange | Mỗi queue có bản sao message được route tới |
| **Một dịch vụ cần nhiều instance để chia tải** | Nhiều consumer cùng tiêu thụ **một queue** | Các message của queue được phân phối giữa các consumer, không phải mỗi instance nhận một bản |

Ví dụ `notification.q` có ba instance `Notification Service` sẽ giúp chia công việc thông báo. Nếu `Analytics Service` cũng phải thấy toàn bộ sự kiện, nó cần queue độc lập như `analytics.q`.

## 4. Bốn loại exchange phổ biến

**Loại exchange quyết định cách sử dụng routing key, binding và/hoặc headers.** RabbitMQ AMQP 0-9-1 thường dùng bốn loại dựng sẵn sau:

| Loại | Quy tắc định tuyến | Tình huống phù hợp |
| --- | --- | --- |
| **Direct** | Routing key khớp **chính xác** binding key | Phân phối theo loại tác vụ hoặc sự kiện cụ thể |
| **Fanout** | Phát đến **tất cả queue đã bind**, không xét routing key | Broadcast sự kiện hoặc thông báo cho nhiều bên |
| **Topic** | Khớp routing key với mẫu binding theo từng từ phân cách bằng dấu chấm | Phân phối nhiều loại sự kiện theo nhóm/miền |
| **Headers** | Dựa trên thuộc tính trong message headers và binding arguments | Định tuyến khi cần nhiều điều kiện header |

### 4.1. Direct exchange: khớp routing key chính xác

~~~mermaid
flowchart LR
    P["Publisher"] -->|"routingKey=payment.success"| E{"Direct exchange<br/>payments.direct"}
    E -->|"payment.success"| Q1[("receipt.q")]
    E -->|"payment.failed"| Q2[("failed-payment.q")]
~~~

Message `payment.success` đi đến `receipt.q`. Một queue có thể có nhiều binding key nếu cần nhận nhiều loại thông điệp. Direct exchange đơn giản, phù hợp khi tập hợp routing key ổn định.

### 4.2. Fanout exchange: phát cho tất cả queue đăng ký

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"Fanout exchange<br/>system.announcements"}
    E --> Q1[("email-announcement.q")]
    E --> Q2[("push-announcement.q")]
    E --> Q3[("audit-announcement.q")]
~~~

Publisher không cần chọn routing key có ý nghĩa; mọi queue đã bind sẽ nhận message. **Không có queue nào bind** thì exchange fanout cũng không tự tạo nơi lưu trữ.

### 4.3. Topic exchange: khớp mẫu định tuyến

Ví dụ routing key được chuẩn hóa thành các từ ngăn cách bằng dấu chấm:

~~~text
order.created
order.cancelled
payment.completed
payment.failed
~~~

Binding key có thể dùng:

- `*` — khớp **đúng một từ**.
- `#` — khớp **không hoặc nhiều từ**.

| Binding key | `order.created` | `order.cancelled` | `order.created.eu` | `payment.completed` |
| --- | :---: | :---: | :---: | :---: |
| `order.*` | Có | Có | Không | Không |
| `order.#` | Có | Có | Có | Không |
| `*.created` | Có | Không | Không | Không |
| `#` | Có | Có | Có | Có |

Topic exchange phù hợp hệ thống có nhiều sự kiện theo miền, nhưng cần quy tắc đặt routing key nhất quán. Không đưa thông tin bí mật hoặc dữ liệu nhạy cảm vào routing key vì khóa này thường xuất hiện trong log và dashboard.

### 4.4. Headers exchange: khớp metadata

Thay vì so sánh routing key, headers exchange sử dụng các cặp key/value trong **application headers** của thông điệp và arguments của binding; `x-match` thường nhận `all` hoặc `any` cho các điều kiện thông thường.

Ví dụ, message có headers `format=pdf` và `priority=high` có thể được route tới một queue cần đúng cả hai điều kiện. Headers exchange hữu ích cho một số bài toán lọc theo thuộc tính, nhưng có thể khó quản lý hơn so với chuẩn hóa routing key và dùng topic exchange.

**Lưu ý:** danh sách bốn loại là nền tảng thường gặp. Một số plugin RabbitMQ có thể cung cấp loại exchange khác, song không phải yêu cầu để hiểu mô hình cốt lõi.

## 5. Default exchange: gửi “thẳng vào queue” thực chất vẫn qua exchange

RabbitMQ cung cấp một **default exchange** trong từng virtual host. Đây là **direct exchange có tên là chuỗi rỗng** `""`. Khi queue được tạo, broker tự có liên kết ngầm từ default exchange tới queue với routing key bằng **tên queue**.

Ví dụ, queue `notification.q` đã tồn tại:

~~~java
// Default exchange: exchange name = "".
channel.basicPublish(
    "",
    "notification.q",
    null,
    payloadBytes
);
~~~

Trong Spring AMQP, dạng gọi đơn giản:

~~~java
rabbitTemplate.convertAndSend("notification.q", "hello");
~~~

thường gửi đến default exchange với routing key bằng tên queue, nếu không có tùy biến mặc định khác cho template.

**Vậy producer có gửi trực tiếp vào queue được không?** Về API AMQP 0-9-1, producer vẫn **publish tới một exchange**; trường hợp trên sử dụng **default exchange**, làm cho nó trông giống gửi thẳng đến queue. Đây là ngoại lệ tiện dụng, không phải dấu hiệu exchange là không cần thiết.

### Khi nên dùng default exchange?

- Bài lab nhỏ hoặc tác vụ đơn giản có một queue đích cố định.
- Publisher biết trước chính xác tên queue và không cần định tuyến cho nhiều dịch vụ.
- Thiết kế dạng command trực tiếp đến một worker queue.

Khi muốn mở rộng theo sự kiện, thêm consumer độc lập hoặc thay đổi topology mà không sửa publisher, dùng **exchange có tên rõ ràng** thường dễ bảo trì hơn.

**Chú ý:** default exchange không phải một hàng đợi. Không thể chỉ publish đến một routing key tùy ý rồi trông đợi broker tự tạo queue. Queue đích phải tồn tại; nếu không định tuyến được, xử lý phụ thuộc `mandatory` và cấu hình liên quan.

## 6. Một message có thể được định tuyến đến 0, 1 hay nhiều queue

Kết quả publish phụ thuộc topology thực tế tại thời điểm broker định tuyến:

| Kết quả routing | Ví dụ | Điều cần hiểu |
| --- | --- | --- |
| **0 queue** | Exchange tồn tại nhưng không có binding khớp | Message có thể bị bỏ nếu không có cơ chế định tuyến thay thế hoặc xử lý unroutable |
| **1 queue** | Direct binding `invoice.created → invoice.q` | Một queue nhận message |
| **Nhiều queue** | Hai queue cùng bind `order.created` | Mỗi queue có bản sao riêng để consumer của nó xử lý |

Exchange không giữ lại message chờ “có queue đăng ký sau”. Nếu publisher phát sự kiện khi chưa có queue/binding phù hợp, queue được tạo **sau thời điểm publish** không tự lấy lại sự kiện đã mất. Nếu nghiệp vụ cần replay lịch sử, phải có cơ chế lưu sự kiện hoặc kiến trúc khác đáp ứng yêu cầu đó.

### Exchange có thể mất message không?

Cần phân biệt ba việc:

1. **Message chưa vào broker:** lỗi mạng hoặc kết nối khiến publisher chưa biết broker có nhận hay không.
2. **Message vào exchange nhưng không route được:** exchange tồn tại nhưng không có queue phù hợp.
3. **Message vào queue nhưng chưa được consumer xử lý:** có thể đang chờ, consumer chết, bị reject hoặc sẽ được redeliver.

Ba tình huống trên cần các cơ chế giám sát và xử lý khác nhau. **Publisher confirm** không đồng nghĩa có queue nhận, còn **consumer ack** không có nghĩa publisher đã được bảo vệ trước mọi lỗi gửi.

## 7. Exchange, virtual host, độ bền và vòng đời

Exchange được khai báo **trong một virtual host (vhost) cụ thể**. Ví dụ `orders.events` ở `orders-dev` và `orders-prod` là hai exchange riêng, dù có cùng tên và loại. Publisher đã kết nối vào vhost này không thể dùng binding ở vhost khác.

Khi khai báo exchange, thường gặp các thuộc tính:

| Thuộc tính | Ý nghĩa | Gợi ý thiết kế |
| --- | --- | --- |
| **name** | Tên exchange trong vhost | Đặt tên theo miền và mục đích, ví dụ `orders.events` |
| **type** | Thuật toán định tuyến | Chọn direct/topic/fanout/headers theo nhu cầu |
| **durable** | Định nghĩa exchange tồn tại qua broker restart theo cơ chế tương ứng | Thường dùng `true` cho topology lâu dài |
| **auto-delete** | Exchange có thể tự bị xóa khi không còn binding theo điều kiện lifecycle của broker | Dùng thận trọng, tránh xóa bất ngờ |
| **internal** | Nếu bật, exchange không nhận publish trực tiếp từ client; có thể dùng làm bước định tuyến từ exchange khác | Thích hợp một số topology trung gian |
| **arguments** | Tham số mở rộng, ví dụ cấu hình alternate exchange khi được hỗ trợ | Cần thống nhất với chính sách triển khai |

**Durable exchange không đồng nghĩa durable message**: nó chủ yếu nói về sự tồn tại của **định nghĩa exchange**. Để bảo vệ thông điệp đã nhận, cần xét kiểu queue, tính bền của queue, message persistence, publisher confirms, cấu hình broker/cluster và chính sách xử lý lỗi. **Quorum queue** có thể giúp tăng khả năng chịu lỗi cho queue theo điều kiện quorum; thay đổi loại exchange không tự tạo replica cho message.

Khai báo lại exchange **cùng tên nhưng khác type hoặc thuộc tính không tương thích** có thể dẫn đến lỗi `PRECONDITION_FAILED` và đóng channel liên quan. Vì vậy, topology cần được quản lý nhất quán giữa các phiên bản ứng dụng.

## 8. Ví dụ hoàn chỉnh bằng RabbitMQ Java Client

Ví dụ tối giản dưới đây dùng thư viện **`com.rabbitmq:amqp-client`**, giả định RabbitMQ có vhost `orders-dev`, tài khoản ứng dụng có quyền khai báo exchange/queue/binding trong vhost và broker đang lắng nghe ở `localhost:5672`.

Mục tiêu: khai báo **topic exchange**, tạo hai queue và bind sao cho cùng một sự kiện `order.created` có thể được tiêu thụ bởi hai dịch vụ khác nhau.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public final class OrderEventPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Exchange định tuyến sự kiện, durable=true.
            channel.exchangeDeclare("orders.events", "topic", true);

            // Mỗi dịch vụ có một queue riêng.
            channel.queueDeclare("orders.notification.q",
                true, false, false, null);
            channel.queueDeclare("orders.analytics.q",
                true, false, false, null);

            channel.queueBind("orders.notification.q",
                "orders.events", "order.created");
            channel.queueBind("orders.analytics.q",
                "orders.events", "order.*");

            // Publish vào exchange, không nhắc tên queue.
            String body = "{\"eventType\":\"order.created\","
                + "\"orderId\":\"ORD-1001\"}";
            channel.basicPublish(
                "orders.events",
                "order.created",
                MessageProperties.PERSISTENT_TEXT_PLAIN,
                body.getBytes(StandardCharsets.UTF_8)
            );

            System.out.println("Published order.created");
        }
    }
}
~~~

Sau khi chạy thành công, nếu chưa có consumer, cả `orders.notification.q` và `orders.analytics.q` thường có một message đang chờ. Queue analytics nhận do mẫu `order.*` khớp `order.created`. Nếu publisher gửi `order.cancelled`, chỉ queue analytics nhận theo hai binding ở trên.

### Ý nghĩa và giới hạn của ví dụ

- `exchangeDeclare` tạo hoặc xác minh exchange `orders.events` thuộc vhost của connection.
- `queueDeclare` tạo hoặc xác minh **hai queue độc lập**.
- `queueBind` tạo quy tắc routing. **Queue không tự được bind vào một exchange có tên** chỉ vì tên tương tự.
- `basicPublish(exchange, routingKey, properties, body)` không chứa tên queue trong tham số đầu tiên. Broker quyết định queue nào sẽ nhận.
- `PERSISTENT_TEXT_PLAIN` đánh dấu message persistent, nhưng chương trình này **chưa triển khai publisher confirms, publisher returns, retry hoặc idempotency**, nên chưa phải luồng production an toàn khi gửi sự kiện quan trọng.

Nếu có nhiều thread cùng publish, cần tuân thủ quy tắc sử dụng **channel** của RabbitMQ Java Client; tránh dùng chung một channel để publish đồng thời một cách không an toàn. Ứng dụng chạy liên tục nên tái sử dụng connection và quản lý channel có kiểm soát.

## 9. Ví dụ Spring AMQP: producer không biết queue đích

Trong Spring Boot có dependency **`spring-boot-starter-amqp`**, ứng dụng có thể khai báo topology bằng các bean Spring:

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
public class OrdersMessagingConfig {
    public static final String EXCHANGE = "orders.events";

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue notificationQueue() {
        return QueueBuilder.durable("orders.notification.q").build();
    }

    @Bean
    Queue analyticsQueue() {
        return QueueBuilder.durable("orders.analytics.q").build();
    }

    @Bean
    Binding notificationBinding(
            @Qualifier("notificationQueue") Queue notificationQueue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(notificationQueue)
                .to(ordersExchange).with("order.created");
    }

    @Bean
    Binding analyticsBinding(
            @Qualifier("analyticsQueue") Queue analyticsQueue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(analyticsQueue)
                .to(ordersExchange).with("order.*");
    }
}
~~~

Vì có hai bean cùng kiểu `Queue`, ví dụ dùng `@Qualifier` để chọn đúng queue cho từng binding; không phụ thuộc việc Spring suy luận tên tham số lúc biên dịch. Với cấu hình Spring AMQP phù hợp, `RabbitAdmin` có thể khai báo exchange, queue và binding khi ứng dụng kết nối. Tài khoản dùng để declare cần quyền `configure` cùng các quyền cần thiết cho binding. Ở production, nhóm vận hành có thể quản lý topology riêng và thu hẹp quyền của tài khoản publisher/consumer.

Publisher chỉ cần biết exchange và routing key:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void onOrderCreated(String orderId) {
        rabbitTemplate.convertAndSend(
            OrdersMessagingConfig.EXCHANGE,
            "order.created",
            orderId
        );
    }
}
~~~

Mỗi consumer lắng nghe queue của chính nó:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationConsumer {
    @RabbitListener(queues = "orders.notification.q")
    public void handle(String orderId) {
        System.out.println("Notify order: " + orderId);
    }
}

@Component
public class AnalyticsConsumer {
    @RabbitListener(queues = "orders.analytics.q")
    public void handle(String orderId) {
        System.out.println("Record event for order: " + orderId);
    }
}
~~~

Các lớp `public` trong những đoạn mã mẫu cần được đặt ở các tệp Java riêng khi đưa vào dự án. Ví dụ trên tập trung vào routing, chưa tích hợp xử lý lỗi nghiệp vụ, xác nhận, retry và DLQ. Hai queue có thể được tiêu thụ với tốc độ và số lượng instance khác nhau; sự cố tại một consumer không trực tiếp làm thay đổi binding của queue còn lại.

### Đổi từ một sang hai dịch vụ nhận sự kiện

Nếu chỉ có `NotificationConsumer` lúc ban đầu, về sau thêm `AnalyticsConsumer` cùng queue riêng và binding mới là đủ cho **các sự kiện phát sau khi binding được tạo**. Những message đã được publish trước đó không tự được phát lại vào queue analytics mới.

## 10. Tình huống khó: publish thành công nhưng queue không có message

Đây là lỗi rất thường gặp khi mới học exchange. Xem xét luồng:

~~~mermaid
flowchart LR
    P["Publisher"] -->|"routing key order.refunded"| E{"orders.events"}
    E -->|"Chỉ có binding order.created"| Q[("notification.q")]
    E -->|"Không có binding khớp"| D["Không đến queue này"]
~~~

Publisher có thể gửi message thành công ở phía client, exchange tồn tại, nhưng không có binding nào khớp `order.refunded`. Khi không có cơ chế định tuyến thay thế, thông điệp **không được queue nào nhận**.

**Phân biệt hai nhóm lỗi:**

- **Exchange không tồn tại trong vhost:** publish tới một exchange có tên không tồn tại thường dẫn tới lỗi giao thức và **channel bị đóng** (ví dụ `NOT_FOUND`).
- **Exchange tồn tại nhưng không route tới queue:** nếu `mandatory=false` và không có alternate exchange phù hợp, message có thể bị loại bỏ mà publisher không nhận một lỗi định tuyến riêng.

Để phát hiện message không có queue đích, publisher có thể sử dụng cờ **`mandatory`** và xử lý **basic.return** (publisher returns). Với Spring AMQP, có thể cấu hình `publisher-returns` cùng `mandatory` và callback phù hợp. Một lựa chọn khác là **alternate exchange (AE)** được cấu hình để thử định tuyến các message không route được sang exchange khác.

### Publisher confirm có chứng minh routing thành công không?

**Không.** Publisher confirm xác nhận broker đã xử lý publish đến mức được cơ chế confirm định nghĩa; nó **không chứng minh consumer đã nhận hoặc xử lý** và không đồng nghĩa message chắc chắn tới queue mong muốn. Với message không route được, broker vẫn có thể gửi publisher confirm (ack). Khi cần phát hiện unroutable, hãy dùng returns/`mandatory` hoặc alternate exchange theo cấu hình.

Đối với luồng nghiệp vụ quan trọng:

1. Bật **publisher confirms** để theo dõi broker ack/nack hoặc mất kết nối khi publish.
2. Cấu hình **publisher returns** với `mandatory` khi phải phát hiện routing không có đích.
3. Quy định hành vi khi timeout/không chắc chắn, retry có giới hạn và consumer **idempotent**.
4. Cấu hình queue và độ bền message phù hợp (ví dụ queue durable, persistent message, quorum queue nếu cần khả năng chịu lỗi theo cụm).
5. Đặt cảnh báo cho những message return, publish nack, queue backlog và số lượng message vào DLQ.

Exchange giải quyết **routing**, nhưng độ tin cậy xuyên suốt publisher → broker → queue → consumer đòi hỏi nhiều cơ chế phối hợp.

## 11. Kiểm tra topology và đường đi của message

Một bài thực hành nhỏ trên RabbitMQ lab:

1. Tạo virtual host thử nghiệm, chẳng hạn `orders-dev`, cấp quyền ứng dụng theo phạm vi phù hợp.
2. Khai báo topic exchange `orders.events` và hai queue `orders.notification.q`, `orders.analytics.q`.
3. Bind notification với `order.created`; bind analytics với `order.*`.
4. Publish một message có routing key `order.created`. Nếu chưa có consumer, kiểm tra cả hai queue tăng `messages_ready`.
5. Publish `order.cancelled`. Kiểm tra chỉ analytics queue nhận theo hai binding này.
6. Publish `payment.failed`. Kiểm tra không queue nào nhận theo hai binding; thử `mandatory` hoặc alternate exchange nếu lab hỗ trợ.
7. Khởi động hai instance consumer cùng đọc **orders.notification.q** để quan sát chúng phân chia message thay vì mỗi instance đều nhận tất cả.

Trong Management UI, chọn **đúng vhost** khi mở trang Exchanges, Queues hoặc Bindings. Nếu được quyền CLI trên broker, có thể đọc topology bằng:

~~~bash
rabbitmqctl list_exchanges -p orders-dev name type durable
rabbitmqctl list_queues -p orders-dev name messages_ready consumers
rabbitmqctl list_bindings -p orders-dev
~~~

Lệnh ở trên minh họa khi `rabbitmqctl` chạy trong môi trường quản trị RabbitMQ. Nếu broker chạy trong Docker, dùng cơ chế `docker exec` phù hợp; nếu ở Kubernetes, dùng phương thức truy cập pod được tổ chức cho phép.

**Lưu ý khi xem số liệu:** `messages_ready = 0` không đủ để kết luận message chưa đến queue, vì consumer có thể nhận và ack rất nhanh. Hãy đối chiếu log consumer hoặc thông số publish/deliver/ack. Khi thử nghiệm routing, nên tạm dừng consumer hoặc dùng queue thử nghiệm chưa có consumer để quan sát rõ ràng.

## 12. Những thiết kế nên cân nhắc

| Nhu cầu | Hướng chọn | Lý do |
| --- | --- | --- |
| Một producer gửi lệnh vào một queue đích cố định | Default exchange hoặc direct exchange | Mô hình đơn giản, routing rõ |
| Nhiều loại công việc riêng theo key | Direct exchange | Khớp chính xác binding key |
| Broadcast thông báo đến các chức năng độc lập | Fanout exchange | Mọi queue đăng ký nhận message |
| Sự kiện nghiệp vụ theo nhóm `order.*`, `payment.*` | Topic exchange | Có thể mở rộng đăng ký theo mẫu |
| Phân phối theo nhiều header | Headers exchange khi cần | Routing dựa trên metadata |
| Xử lý nghiệp vụ từ nhiều instance cùng chức năng | Một queue, nhiều consumer | Chia tải giữa các instance |
| Mỗi chức năng độc lập phải thấy toàn bộ sự kiện | Mỗi chức năng một queue, cùng bind exchange | Tránh competing consumers lấy mất message của nhau |

### Một số sai lầm phổ biến

**“Exchange lưu thông điệp cho đến khi consumer tới nhận.”** Sai. Exchange định tuyến; queue lưu và giao message theo cấu hình.

**“Producer publish tới queue, exchange chỉ là phần phụ.”** Với AMQP 0-9-1, publish luôn chỉ rõ exchange, kể cả exchange mặc định tên rỗng.

**“Một exchange chỉ nối được một queue.”** Sai. Exchange có thể định tuyến đến nhiều queue.

**“Một queue có ba consumer thì cả ba nhận cùng message.”** Sai trong mô hình competing consumers thông thường. Mỗi delivery thuộc queue được phân phối cho một consumer tại một thời điểm; redelivery có thể xảy ra khi xử lý lỗi.

**“Chỉ cần durable exchange là message không mất.”** Sai. Phải xem queue, persistence, confirm, định tuyến, xử lý lỗi và hạ tầng.

**“Publisher confirm ack nghĩa là email đã gửi xong.”** Sai. Consumer xử lý nghiệp vụ và acknowledgement là các bước khác.

**“Thêm binding hôm nay sẽ lấy được message từ tuần trước.”** Sai. Exchange không giữ lịch sử để chuyển lại message theo binding vừa tạo.

## 13. Câu hỏi tự đánh giá

1. Exchange là gì? Nó khác queue ở điểm nào về trách nhiệm và khả năng lưu message?
2. Vì sao producer gửi đến exchange giúp `Order Service` không cần biết số lượng dịch vụ đăng ký sự kiện `order.created`?
3. Nếu hai queue cùng bind với key `order.created`, mỗi queue có nhận cùng sự kiện không? Điều gì xảy ra khi hai consumer cùng đọc một queue?
4. Hãy so sánh direct, fanout, topic và headers exchange. Với routing key `order.created.eu`, mẫu `order.*` có khớp không? Còn `order.#`?
5. Tại sao câu lệnh `basicPublish("", "notification.q", ...)` vẫn được xem là publish qua exchange?
6. Nếu exchange tồn tại nhưng không có binding khớp, message có thể đi đâu? Cơ chế nào giúp producer biết tình huống không định tuyến?
7. Publisher confirm và consumer acknowledgement trả lời hai câu hỏi khác nhau như thế nào?
8. Một ứng dụng dev và prod có exchange `orders.events` cùng tên. Chúng có chung binding không nếu kết nối vào hai vhost khác nhau?
9. Vì sao việc bổ sung queue analytics không tự phát lại những message đã gửi trước đó?
10. Trong hệ thống quan trọng, cần bổ sung gì ngoài exchange để kiểm soát mất kết nối, message trùng, consumer lỗi và backlog?

## 14. Tài liệu tham khảo

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange, default exchange, binding và các loại routing.
- [RabbitMQ — AMQP 0-9-1 Model](https://www.rabbitmq.com/tutorials/amqp-concepts): publisher, exchange, queue và binding.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish, routing, mandatory và publisher returns.
- [RabbitMQ — Publisher Confirms](https://www.rabbitmq.com/docs/confirms): phân biệt publisher confirms với consumer acknowledgements.
- [RabbitMQ Java tutorials](https://www.rabbitmq.com/tutorials): ví dụ publish/subscribe và routing.

### Ghi nhớ

**Exchange là lớp định tuyến giữa producer và queue**: producer publish tới exchange cùng routing key; exchange đối chiếu các binding để chuyển message đến **0, 1 hoặc nhiều queue**. Producer vẫn sử dụng exchange khi “gửi thẳng” đến tên queue qua **default exchange**. Exchange giúp tách rời người gửi và người nhận, bổ sung chức năng và thay đổi topology dễ hơn; tuy nhiên, nó không tự lưu lịch sử thông điệp hoặc bảo đảm phân phối thành công. Muốn hệ thống RabbitMQ hoạt động đáng tin cậy cần kết hợp queue/binding đúng, publisher confirms và returns, consumer acknowledgements, retry/DLQ, idempotency, giới hạn tải, bảo mật và vận hành cluster.
