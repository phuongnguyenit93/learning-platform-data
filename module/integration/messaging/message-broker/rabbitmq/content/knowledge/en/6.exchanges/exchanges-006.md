# Ký tự đại diện `*` và `#` trong topic binding

## 1. Mục tiêu bài học

Trong RabbitMQ, publisher gửi message đến **exchange** kèm một **routing key**; exchange định tuyến message đến những queue được kết nối bằng **binding**. Với exchange loại **topic**, binding key có thể chứa hai ký tự đại diện: `*` và `#`. Chỉ một khác biệt nhỏ giữa hai ký tự này đã có thể làm queue nhận quá nhiều message hoặc bỏ lỡ những message cần xử lý.

Bài thuộc chương **Exchange** trong module xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ qua Java hoặc Spring AMQP. Quy tắc wildcard còn ảnh hưởng đến cách thiết kế publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải và vận hành broker.

Sau khi học, bạn có thể:

1. Phân biệt **routing key** publisher gửi và **binding pattern** của queue.
2. Giải thích chính xác `*` khớp một đoạn, `#` khớp không hoặc nhiều đoạn.
3. Dự đoán những queue nhận mỗi message qua bảng so khớp.
4. Viết và kiểm tra topic binding bằng RabbitMQ Java Client hoặc Spring AMQP.
5. Nhận diện trường hợp không có binding khớp, binding quá rộng và binding trùng nhau.
6. Liên hệ topic routing với publisher returns, acknowledgement, retry và quan sát tải.

## 2. Luồng gửi message qua topic exchange

Giả sử Order Service phát một event với routing key `order.payment.changed`:

~~~mermaid
flowchart LR
    P["Order Service<br/>routing key: order.payment.changed"] --> X["Topic exchange<br/>domain.events"]
    X -->|"order.#: khớp"| QA["Queue audit.orders"]
    X -->|"order.*.changed: khớp"| QB["Queue status.orders"]
    X -.->|"#.failed: không khớp"| QC["Queue monitor.failures"]
~~~

Cả queue audit và queue status đều nhận được message; queue failures không nhận được. Điều này được quyết định bằng **binding key** của từng queue.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Exchange** | `domain.events`, type=`topic` | Áp dụng quy tắc khớp pattern |
| **Routing key** | `order.payment.changed` | Giá trị cụ thể đi cùng mỗi lần publish |
| **Binding pattern** | `order.*.changed` | Mẫu quyết định queue nào nhận message |
| **Queue** | `status.orders` | Giữ message để consumer đọc |
| **Consumer** | Spring `@RabbitListener` | Xử lý message được giao từ queue |

Publisher không gửi trực tiếp đến consumer. Nó cũng không cần biết tên tất cả queue subscriber. Các queue có thể được gắn hoặc bỏ binding khi nhu cầu nhận dữ liệu thay đổi.

**Lưu ý:** Wildcard dùng trong **binding của topic exchange**. Đặt routing key publisher là `order.*` không phải yêu cầu RabbitMQ phát tất cả các event bắt đầu bằng `order`. Publisher nên gửi một routing key **cụ thể** theo hợp đồng.

## 3. Routing key được chia thành các đoạn bằng dấu chấm

Topic exchange coi routing key là các **đoạn (segment/word)** phân tách bởi dấu `.`:

~~~text
order.payment.changed
  │      │      │
  │      │      └── Đoạn 3: changed
  │      └───────── Đoạn 2: payment
  └──────────────── Đoạn 1: order
~~~

Một đoạn có thể là `a` hoặc `very-long-name`; độ dài ký tự của một đoạn không làm thay đổi quy tắc `*`. Dấu chấm mới là dấu phân tách.

Ví dụ ba routing key với số đoạn khác nhau:

| Routing key | Số đoạn |
| --- | ---: |
| `order` | 1 |
| `order.created` | 2 |
| `order.payment.changed` | 3 |
| `order.shipping.address.changed` | 4 |

Để dễ bảo trì, một hệ thống có thể quy định dạng:

~~~text
<domain>.<subdomain>.<action>

order.payment.completed
order.payment.failed
order.shipping.created
inventory.stock.changed
~~~

Không bắt buộc tất cả event phải có ba đoạn; nhưng **publisher và subscriber phải cùng thống nhất** cấu trúc. Tránh viết routing key chứa đoạn rỗng như `order..created` và kiểm tra naming convention ở phía ứng dụng. RabbitMQ không tự biến dấu `/` hoặc `_` thành dấu chấm.

Theo tài liệu AMQP 0-9-1 và RabbitMQ, routing key có giới hạn **255 byte**; nó là metadata định tuyến, không phải nơi lưu JSON, ID phức tạp hoặc payload.

## 4. Quy tắc `*`: khớp chính xác một đoạn

**`*` thay thế đúng một segment**, bất kể segment đó ngắn hay dài. Nó không thay thế 0 đoạn và cũng không thay thế từ 2 đoạn trở lên.

Binding:

~~~text
order.*
~~~

| Routing key | Khớp? | Giải thích |
| --- | :---: | --- |
| `order.created` | ✅ | `*` = `created` |
| `order.cancelled` | ✅ | `*` = `cancelled` |
| `order` | ❌ | Thiếu đoạn thứ hai |
| `order.payment.failed` | ❌ | Dư một đoạn |
| `payment.created` | ❌ | Đoạn đầu khác `order` |

Binding ba đoạn:

~~~text
order.*.changed
~~~

| Routing key | Khớp? | Giải thích |
| --- | :---: | --- |
| `order.payment.changed` | ✅ | `*` = `payment` |
| `order.shipping.changed` | ✅ | `*` = `shipping` |
| `order.changed` | ❌ | Thiếu đoạn giữa |
| `order.shipping.address.changed` | ❌ | Có hai đoạn giữa `order` và `changed` |
| `inventory.payment.changed` | ❌ | Đoạn đầu khác `order` |

**Đừng nhầm với glob hay regex:** `*.java` là ví dụ glob file, còn RabbitMQ topic binding không dùng `*` để đại diện cho vài ký tự trong một đoạn. Pattern `order.creat*` không phải cách viết “mọi event bắt đầu bằng creat”. `*` có ý nghĩa wildcard khi nó là **toàn bộ một đoạn**.

Một binding `*.*` khớp các routing key có **đúng hai đoạn**: `order.created` hoặc `payment.failed`, nhưng không khớp `order` và `order.payment.failed`.

## 5. Quy tắc `#`: khớp 0, 1 hoặc nhiều đoạn

**`#` thay thế không, một hoặc nhiều segment**, kể cả khi có nhiều dấu chấm trong phần được thay thế.

Binding:

~~~text
order.#
~~~

| Routing key | Khớp? | Giải thích |
| --- | :---: | --- |
| `order` | ✅ | `#` khớp **0 đoạn** |
| `order.created` | ✅ | `#` khớp 1 đoạn |
| `order.payment.failed` | ✅ | `#` khớp 2 đoạn |
| `order.shipping.address.changed` | ✅ | `#` khớp 3 đoạn |
| `orders.created` | ❌ | `orders` khác `order` |
| `payment.order.created` | ❌ | Không bắt đầu bằng `order` |

Chi tiết dễ nhầm nhất: **`order.#` khớp chính `order`**, vì `#` không nhất thiết cần một đoạn nào. Nếu phải có **ít nhất một đoạn sau `order`**, có thể dùng:

~~~text
order.*.#
~~~

Binding này buộc `*` khớp đoạn kế tiếp, rồi `#` có thể khớp thêm 0 hoặc nhiều đoạn.

### 5.1. Dùng `#` ở đầu hoặc giữa pattern

Binding:

~~~text
#.failed
~~~

| Routing key | Khớp? | Lý do |
| --- | :---: | --- |
| `failed` | ✅ | `#` = 0 đoạn |
| `payment.failed` | ✅ | `#` = 1 đoạn |
| `order.payment.failed` | ✅ | `#` = 2 đoạn |
| `order.gateway.retry.failed` | ✅ | `#` = 3 đoạn |
| `payment.failure` | ❌ | Không kết thúc bằng đoạn `failed` |

Binding:

~~~text
order.#.failed
~~~

Khớp `order.failed`, `order.payment.failed` và `order.gateway.retry.failed`; **không** khớp `order.payment.completed`.

Nếu cần ít nhất một đoạn giữa `order` và `failed`, có thể dùng `order.*.#.failed`. Khi đó `order.failed` không khớp, nhưng `order.payment.failed` khớp.

### 5.2. Binding chỉ có `#`

Binding `#` trên **topic exchange** sẽ khớp mọi routing key. Một queue bind `#` có thể nhận tất cả message được publish vào exchange đó, tương tự một subscriber toàn phần trên fanout exchange.

Cần thận trọng: `#` nhận cả event mới xuất hiện trong tương lai, dễ tạo backlog, tăng băng thông và khiến consumer phải xử lý những schema không biết trước. Bản thân nó không cấp quyền bảo mật; quyền publish/consume được kiểm soát bởi RabbitMQ permissions và logic ứng dụng.

## 6. So sánh `*` và `#` bằng bảng tổng hợp

| Đặc điểm | `*` | `#` |
| --- | --- | --- |
| Số đoạn có thể khớp | Đúng **1** | **0 hoặc nhiều** |
| Có thể khớp 0 đoạn? | Không | Có |
| Binding điển hình | `order.*` | `order.#` |
| Khớp `order` với mẫu trên? | Không | Có |
| Khớp `order.created`? | Có | Có |
| Khớp `order.payment.failed`? | Không | Có |
| Công dụng | Lọc chặt theo độ sâu cố định | Lọc tiền tố/hậu tố với độ sâu biến đổi |

Bảng kiểm tra các pattern:

| Binding pattern | `order` | `order.created` | `order.payment.changed` | `payment.failed` |
| --- | :---: | :---: | :---: | :---: |
| `order.*` | ❌ | ✅ | ❌ | ❌ |
| `order.#` | ✅ | ✅ | ✅ | ❌ |
| `order.*.changed` | ❌ | ❌ | ✅ | ❌ |
| `order.#.changed` | ❌ | ❌ | ✅ | ❌ |
| `#.failed` | ❌ | ❌ | ❌ | ✅ |
| `*.*` | ❌ | ✅ | ❌ | ✅ |
| `#` | ✅ | ✅ | ✅ | ✅ |

Để tự kiểm tra, hãy tách routing key và pattern tại dấu chấm. Mỗi `*` tiêu thụ **một đoạn**; mỗi `#` có thể tiêu thụ **không đoạn hoặc nhiều đoạn**. Các đoạn cố định phải khớp chính xác.

## 7. Thiết kế routing cho ba service trong một hệ thống

Giả sử Order Service và Payment Service phát các event đến topic exchange `domain.events`. Ba subscriber có yêu cầu:

- **Audit Service** muốn nhận mọi routing key dưới miền `order`: binding `order.#`.
- **Order Status Service** chỉ muốn nhận những event có dạng ba đoạn `order.<tên-miền>.changed`: binding `order.*.changed`.
- **Failure Monitor** muốn nhận mọi event kết thúc bằng đoạn `failed`: binding `#.failed`.

~~~mermaid
flowchart LR
    P["Order & Payment Services"] --> X["Topic exchange<br/>domain.events"]
    X -->|"order.#"| Q1["audit.orders"]
    X -->|"order.*.changed"| Q2["status.orders"]
    X -->|"#.failed"| Q3["monitor.failures"]
    Q1 --> C1["Audit Consumer"]
    Q2 --> C2["Status Consumer"]
    Q3 --> C3["Failure Monitor"]
~~~

Với mỗi lần publish dưới đây, tập queue nhận được dự đoán như sau:

| Routing key | `audit.orders` | `status.orders` | `monitor.failures` |
| --- | :---: | :---: | :---: |
| `order` | ✅ | ❌ | ❌ |
| `order.created` | ✅ | ❌ | ❌ |
| `order.payment.changed` | ✅ | ✅ | ❌ |
| `order.shipping.address.changed` | ✅ | ❌ | ❌ |
| `order.payment.failed` | ✅ | ❌ | ✅ |
| `payment.failed` | ❌ | ❌ | ✅ |
| `inventory.updated` | ❌ | ❌ | ❌ |

Nếu các queue trống, không có consumer, không có TTL/limit hoặc binding bổ sung, sau bảy lần publish một message cho mỗi routing key:

- `audit.orders` có **5 message**.
- `status.orders` có **1 message**.
- `monitor.failures` có **2 message**.
- `inventory.updated` không được route đến queue nào.

**Dữ liệu trong queue không nhất thiết đúng số dự đoán nếu** queue đã có message cũ, consumer đã ack, có queue TTL/overflow, hoặc một message chưa được broker nhận. Đây là bảng **logic routing**, cần phân biệt với thống kê runtime.

## 8. Hai binding cùng khớp một queue thì sao?

Giả sử một queue `audit.orders` có cả:

~~~text
order.#
order.*.changed
~~~

Message `order.payment.changed` khớp **cả hai binding**, nhưng RabbitMQ chỉ định tuyến **một bản logic** đến **cùng queue** cho một lần publish. Không nên nhầm nhiều binding với nhiều lần gửi.

Ngược lại, nếu hai queue riêng biệt cùng khớp, **mỗi queue nhận một bản phân phối**, chẳng hạn Audit và Status Service đều nhận event. Nếu có hai consumer cùng đọc **một queue**, các consumer thường **chia** các lượt giao message (competing consumers); mỗi consumer không tự nhận một bản sao của mọi event.

### 8.1. Topic không chọn “binding phù hợp nhất”

Một message có thể khớp binding rộng `#`, binding trung bình `order.#` và binding cụ thể `order.payment.changed` cùng lúc. Topic exchange định tuyến tới **mọi queue có binding khớp**; binding cụ thể hơn không ghi đè binding rộng.

### 8.2. Topic không có wildcard tương tự exact match

Binding `order.created` trên topic exchange chỉ khớp routing key `order.created`. Khi **không có `*` hoặc `#`**, topic routing giống direct exchange ở khía cạnh exact-match. Điều này cho phép cùng exchange có cả binding cố định và binding wildcard khi có lý do kiến trúc.

## 9. Quy ước thiết kế binding dễ bảo trì

Một binding tốt phải thể hiện **chính xác phạm vi nghiệp vụ mà consumer chịu trách nhiệm**.

| Yêu cầu | Binding đề xuất | Cảnh báo |
| --- | --- | --- |
| Chỉ nhận tạo đơn | `order.created` | Chính xác một loại event |
| Mọi key `order` có đúng hai đoạn | `order.*` | Bỏ qua event ba đoạn |
| Mọi key bắt đầu bằng `order` | `order.#` | Bao gồm cả key chỉ có `order` |
| Event `changed` đúng ba đoạn trong `order` | `order.*.changed` | Bỏ qua `order.shipping.address.changed` |
| Mọi event cuối cùng là `failed` | `#.failed` | Có thể bao trùm rất nhiều miền |
| Event thất bại thuộc `order` ở mọi cấp | `order.#.failed` | Bao gồm `order.failed` |
| Nhận toàn bộ exchange | `#` | Cần đánh giá tải/bảo mật |
| Mọi key đúng hai đoạn | `*.*` | Không phân biệt domain |

Những quy tắc khác:

1. **Kiểu chữ:** nên dùng chữ thường nhất quán; `order.created` và `Order.Created` là các key khác nhau.
2. **Dấu phân cách:** `order/payment/failed` không phải ba đoạn của topic; phải dùng `order.payment.failed`.
3. **Ký tự đại diện:** `*` và `#` được sử dụng như **toàn bộ segment**; pattern `order.creat*` không phải cú pháp “khớp mọi tên bắt đầu creat”.
4. **Metadata:** topic exchange định tuyến bằng routing key, **không** dựa vào JSON body hoặc custom `headers`. Muốn match headers, cần loại exchange khác hoặc xử lý ở consumer.
5. **Hợp đồng thay đổi:** thêm một đoạn vào routing key có thể làm binding `*` cũ không còn khớp. Cần versioning và thử nghiệm tương thích khi đổi tên key.
6. **Tránh làm khóa phân quyền:** tenant identifier trong routing key không thay thế user/vhost permission và kiểm tra danh tính.

## 10. Java Client: khai báo topic exchange và kiểm tra routing

Ví dụ sử dụng RabbitMQ Java Client (dependency Maven `com.rabbitmq:amqp-client`). Broker lab chạy trên `localhost:5672`. Khai báo biến môi trường `RABBITMQ_USER` và `RABBITMQ_PASSWORD` phù hợp; chương trình dùng Java 11+.

### 10.1. Mã Java chạy thử một lần

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class TopicWildcardLab {
    private static final String EX = "lab.topic.events";
    private static final String AUDIT = "lab.topic.audit.orders";
    private static final String STATUS = "lab.topic.status.orders";
    private static final String FAILURES = "lab.topic.monitor.failures";

    private static final String[] KEYS = {
        "order",
        "order.created",
        "order.payment.changed",
        "order.shipping.address.changed",
        "order.payment.failed",
        "payment.failed",
        "inventory.updated"
    };

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Can khai bao RABBITMQ_USER va RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection = factory.newConnection("topic-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(EX, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(AUDIT, true, false, false, null);
            channel.queueDeclare(STATUS, true, false, false, null);
            channel.queueDeclare(FAILURES, true, false, false, null);

            channel.queueBind(AUDIT, EX, "order.#");
            channel.queueBind(STATUS, EX, "order.*.changed");
            channel.queueBind(FAILURES, EX, "#.failed");

            channel.confirmSelect();
            for (String key : KEYS) {
                byte[] body = ("routingKey=" + key)
                    .getBytes(StandardCharsets.UTF_8);
                channel.basicPublish(
                    EX, key,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body
                );
            }
            channel.waitForConfirmsOrDie(5_000);

            printAndDrain(channel, AUDIT);
            printAndDrain(channel, STATUS);
            printAndDrain(channel, FAILURES);
        }
    }

    static void printAndDrain(Channel channel, String queue)
            throws Exception {
        int count = 0;
        GetResponse response;
        while ((response = channel.basicGet(queue, true)) != null) {
            count++;
            System.out.println(queue + " <- " +
                new String(response.getBody(), StandardCharsets.UTF_8));
        }
        System.out.println(queue + " count=" + count);
    }
}
~~~

Với queue chưa có message và không có consumer khác, sau khi publish và drain:

~~~text
lab.topic.audit.orders count=5
lab.topic.status.orders count=1
lab.topic.monitor.failures count=2
~~~

**Lưu ý:** `basicGet(queue, true)` dùng auto-ack để việc minh họa đơn giản; message bị lấy khỏi queue. Trong ứng dụng production, nên consume liên tục và acknowledgement sau khi nghiệp vụ xử lý thành công. `waitForConfirmsOrDie` là **publisher confirm** phía broker, không phải consumer acknowledgement.

Ví dụ tự khai báo queue durable và exchange durable, nhưng cần đúng permissions và topology nhất quán. Khai báo lại exchange cùng tên khác loại hoặc queue cùng tên khác tham số có thể gây `PRECONDITION_FAILED` khiến channel bị đóng.

### 10.2. Vai trò của từng lời gọi

| Java Client | Ý nghĩa |
| --- | --- |
| `exchangeDeclare(EX, TOPIC, true)` | Tạo topic exchange durable |
| `queueDeclare(...)` | Tạo queue để consumer đọc |
| `queueBind(queue, EX, pattern)` | Đăng ký wildcard pattern cho queue |
| `basicPublish(EX, key, properties, body)` | Publish với một routing key **cụ thể** |
| `confirmSelect()` | Bật publisher confirms trên channel |
| `basicGet(queue, true)` | Đọc và auto-ack cho phép thử ngắn |

Để kiểm chứng xử lý thành công sau routing, phải có consumer handler và chính sách ack/nack, retry, DLQ phù hợp; các lời gọi publish ở trên chỉ phục vụ routing smoke test.

## 11. Spring AMQP: khai báo bindings và publish

Với Spring Boot có dependency `spring-boot-starter-amqp`, topology có thể được khai báo tập trung bằng `Declarables`.

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TopicTopology {
    @Bean
    Declarables topicDeclarables() {
        TopicExchange ex =
            new TopicExchange("lab.topic.events", true, false);
        Queue audit = new Queue("lab.topic.audit.orders", true);
        Queue status = new Queue("lab.topic.status.orders", true);
        Queue failures = new Queue("lab.topic.monitor.failures", true);

        return new Declarables(
            ex, audit, status, failures,
            BindingBuilder.bind(audit).to(ex).with("order.#"),
            BindingBuilder.bind(status).to(ex)
                .with("order.*.changed"),
            BindingBuilder.bind(failures).to(ex).with("#.failed")
        );
    }
}
~~~

Spring AMQP có thể khai báo topology trên broker qua `RabbitAdmin` khi ứng dụng được cấu hình phù hợp (Spring Boot starter thường tạo cấu hình mặc định). Nếu không thấy queue/binding trong RabbitMQ, kiểm tra vhost, quyền `configure`, việc bật tự động khai báo và log của ứng dụng.

Publisher:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class TopicPublisher {
    private final RabbitTemplate rabbit;

    TopicPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    void publish(String routingKey, String payload) {
        rabbit.convertAndSend("lab.topic.events", routingKey, payload);
    }
}
~~~

Consumer:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class TopicListeners {
    @RabbitListener(queues = "lab.topic.audit.orders")
    void audit(String body) {
        System.out.println("AUDIT: " + body);
    }

    @RabbitListener(queues = "lab.topic.status.orders")
    void status(String body) {
        System.out.println("STATUS: " + body);
    }

    @RabbitListener(queues = "lab.topic.monitor.failures")
    void failures(String body) {
        System.out.println("FAILURES: " + body);
    }
}
~~~

Nếu đang chạy những listener này, chúng có thể lấy message trước khi Java Client smoke test gọi `basicGet`. Khi muốn so sánh số message ready, hãy dừng các consumer cạnh tranh hoặc dùng vhost/queue lab tách biệt.

Spring listener container với `acknowledge-mode=AUTO` thường ack sau khi listener hoàn tất thành công; nó khác với `autoAck=true` của giao thức AMQP. Topic matching **không quyết định** khi nào consumer được ack.

## 12. Kiểm tra bằng RabbitMQ Management UI và CLI

### 12.1. Management UI

Nếu broker có Management Plugin tại `http://localhost:15672`:

1. Vào **Exchanges**, tạo exchange `lab.topic.events` loại **topic**, durable.
2. Tạo ba queue `lab.topic.audit.orders`, `lab.topic.status.orders`, `lab.topic.monitor.failures`.
3. Tạo binding tương ứng: `order.#`, `order.*.changed` và `#.failed`.
4. Mở exchange rồi publish các routing key trong bảng ở mục 7.
5. Mở **Queues and Streams**, quan sát số message **Ready** và thử **Get messages** để đọc body.

Giao diện có thể khác giữa các phiên bản, nhưng nguyên tắc exchange–binding–queue giữ nguyên.

### 12.2. Quan sát cấu hình từ CLI

Nếu broker chạy với service Compose tên `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
~~~

Kiểm tra đúng **virtual host** và nhớ rằng queue có consumer hoạt động có thể không còn message Ready ngay sau publish.

### 12.3. Thử các trường hợp ranh giới

Hãy thử ba cặp:

- `order.#` với routing key `order`: **khớp**.
- `order.*.changed` với `order.shipping.address.changed`: **không khớp**.
- `#.failed` với `failed`: **khớp**.

Các trường hợp có **0 đoạn** và **dư đoạn** thường phát hiện lỗi nhanh hơn chỉ kiểm thử happy path `order.payment.changed`.

## 13. Nếu không queue nào khớp thì message đi đâu?

Giả sử exchange `lab.topic.events` có ba binding của mục 7, publisher gửi routing key `inventory.updated`. Không có queue nào khớp.

Trong cấu hình thông thường **không có alternate exchange** và không yêu cầu trả về unroutable, broker có thể loại message khỏi luồng routing. Tuy nhiên publisher vẫn có thể nhận **publisher confirm ACK** vì broker đã xử lý publish. Confirm **không chứng minh** đã có queue nhận, càng không chứng minh consumer xử lý thành công.

### 13.1. Phát hiện unroutable bằng `mandatory`

RabbitMQ cho phép publisher publish với cờ `mandatory=true` và đăng ký **publisher return callback** để nhận message không route được theo hành vi cấu hình của exchange.

Ví dụ overload Java Client:

~~~java
channel.basicPublish(
    "lab.topic.events", "inventory.updated", true,
    MessageProperties.PERSISTENT_TEXT_PLAIN,
    "must-route".getBytes(StandardCharsets.UTF_8)
);
~~~

Đoạn trên **chỉ** cho thấy cách bật mandatory trên lời gọi publish. Để thực sự xử lý return, phải đăng ký callback và quan sát các `basic.return`. Không coi `basicPublish` trả về hoặc publisher confirm ACK là bằng chứng business consumer đã xử lý.

Có thể cấu hình **alternate exchange** để route những message không khớp binding vào queue giám sát khi cần. Nhưng việc một event không có subscriber đôi khi là đúng thiết kế; lựa chọn trả về/cảnh báo phải xuất phát từ hợp đồng nghiệp vụ.

### 13.2. Đã vào queue nhưng consumer không xử lý?

Đây là vấn đề **sau bước routing**. Hãy kiểm tra consumer count, `messages_ready`, `messages_unacknowledged`, lỗi listener, quyền đọc queue, ack/nack và dead-letter. Wildcard chỉ quyết định **queue đích**, không điều khiển handler chạy thành công.

## 14. Liên hệ với retry, dead-letter và độ bền

### 14.1. Dead-letter cũng tuân theo routing

Khi message bị reject/nack với requeue=false, hết TTL, hoặc bị dead-letter theo quy tắc khác, RabbitMQ có thể publish message đó đến **dead-letter exchange** (DLX) nếu queue được cấu hình.

DLX có thể là topic exchange. Ví dụ:

~~~text
Work queue: orders.work
DLX: orders.dlx (type=topic)
Dead-letter routing key: order.payment.failed

Error queue: orders.errors
Binding vào orders.dlx: order.#.failed
~~~

Trong ví dụ, `order.#.failed` nhận `order.payment.failed`. Nếu không đặt routing key mới cho dead-letter, RabbitMQ thường dùng routing key gốc theo cơ chế tương ứng; nếu khai báo `x-dead-letter-routing-key`, cần đối chiếu với pattern ở DLX.

Không dùng một binding `#` cho toàn bộ DLQ nếu các miền lỗi cần retention, phân quyền và quy trình xử lý khác nhau.

### 14.2. Quorum queue không thay quy tắc wildcard

Topic exchange định tuyến giống nhau cho queue đích là **classic queue** hay **quorum queue**. Quorum queue bổ sung cơ chế nhân bản/độ bền và chi phí tài nguyên tương ứng. Binding quá rộng có thể kéo nhiều message không cần thiết vào quorum queue, làm tăng storage/network và độ trễ.

Publisher confirm, consumer acknowledgement, idempotency và retry có giới hạn vẫn là các trách nhiệm riêng. Một binding chính xác không bảo đảm exactly-once business processing.

### 14.3. Giới hạn tải và bảo mật

Binding `#` hoặc `order.#` quá rộng có thể làm queue tích lũy nhanh. Nên:

- Dùng pattern hẹp theo nhu cầu nghiệp vụ.
- Giữ mỗi subscriber độc lập trên queue riêng khi cần phát sự kiện đến nhiều service.
- Theo dõi ready/unacked, publish rate, ack rate, backlog bytes và DLQ.
- Chỉnh prefetch và consumer concurrency để bảo vệ database/downstream.
- Phân quyền user/vhost/exchange/queue, bảo vệ đường truyền bằng TLS khi cần.
- Không dựa vào routing key chứa tenant ID để cấp quyền xem dữ liệu.

## 15. Sai lầm thường gặp

| Nhận định sai | Thực tế |
| --- | --- |
| `*` khớp bao nhiêu đoạn cũng được | `*` khớp **đúng một** đoạn |
| `#` phải khớp ít nhất một đoạn | `#` khớp được **0 đoạn** |
| `order.#` không khớp `order` | Nó **khớp** |
| `order.*` khớp `order.payment.failed` | Không, key này có ba đoạn |
| `*.failed` nhận tất cả key kết thúc failed | Chỉ đúng các key **hai đoạn** |
| Topic chỉ gửi cho binding cụ thể nhất | Gửi đến **mọi queue** có binding phù hợp |
| Hai binding khớp thì cùng queue nhận hai bản | Một lần publish chỉ tạo **một bản logic trên cùng queue** |
| Đặt wildcard trong routing key là yêu cầu broadcast | Wildcard chỉ thực hiện so khớp ở **binding pattern** |
| Header `eventType` thay thế routing key topic | Topic định tuyến bằng **routing key** |
| Publisher confirm ACK = business success | Confirm chỉ xác nhận publish ở **broker** |
| Topic binding có thể thay quyền truy cập tenant | Phải kiểm tra **authn/authz** độc lập |

## 16. Bài tập và checklist tự kiểm tra

### 16.1. Dự đoán trước khi thực hành

Cho bốn binding trên cùng một topic exchange:

~~~text
Q_A <- order.*
Q_B <- order.#.failed
Q_C <- *.created
Q_D <- #
~~~

Điền các ô “khớp” rồi mở RabbitMQ Management UI để xác nhận:

| Routing key | Q_A | Q_B | Q_C | Q_D |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | ? | ? | ? | ? |
| `order.failed` | ? | ? | ? | ? |
| `order.payment.failed` | ? | ? | ? | ? |
| `inventory.created` | ? | ? | ? | ? |
| `order.payment.created` | ? | ? | ? | ? |

**Đáp án:**

| Routing key | Q_A | Q_B | Q_C | Q_D |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | ✅ | ❌ | ✅ | ✅ |
| `order.failed` | ✅ | ✅ | ❌ | ✅ |
| `order.payment.failed` | ❌ | ✅ | ❌ | ✅ |
| `inventory.created` | ❌ | ❌ | ✅ | ✅ |
| `order.payment.created` | ❌ | ❌ | ❌ | ✅ |

### 16.2. Câu hỏi ôn tập

1. `*` và `#` khác nhau thế nào khi khớp số đoạn?
2. Vì sao `order.#` nhận `order` nhưng `order.*` không nhận?
3. `order.*.changed` có nhận `order.shipping.address.changed` không?
4. Một queue có cả binding `order.#` và `order.payment.changed` sẽ nhận bao nhiêu bản từ một publish `order.payment.changed`?
5. Vì sao hai service cần hai queue riêng nếu cả hai phải thấy mỗi event?
6. Khi publisher confirm ACK nhưng queue không có message, bạn sẽ kiểm tra điều gì?
7. Đổi routing key từ `order.payment.changed` sang `order.payment.status.changed` ảnh hưởng binding cũ ra sao?
8. Khi nào nên dùng `order.#.failed` thay vì `#.failed`?
9. Điều gì xảy ra với khả năng quan sát và tài nguyên khi mọi subscriber đều bind `#`?
10. Routing key có phải một cơ chế phân quyền dữ liệu không?

### 16.3. Checklist khi thiết kế topology

- [ ] Hợp đồng routing key quy định rõ tên, số đoạn, dấu chấm và chữ hoa/thường.
- [ ] Đã thử cả trường hợp `#` khớp 0 đoạn và `*` không khớp đoạn thiếu/dư.
- [ ] Mỗi binding có bảng key dự kiến **khớp / không khớp**.
- [ ] Mỗi subscriber độc lập có queue riêng nếu cần thấy mọi event.
- [ ] Có xử lý unroutable khi nghiệp vụ yêu cầu, phân biệt confirm với return.
- [ ] Đã đánh giá tác động `#` lên throughput, backlog và quorum queue.
- [ ] Có consumer acknowledgement, retry, DLQ và idempotency phù hợp.
- [ ] Có phân quyền phù hợp; không dùng routing key làm bảo mật.

## 17. Tổng kết

Trong **topic binding** của RabbitMQ, các đoạn được phân cách bởi dấu chấm:

- `*` khớp **đúng một đoạn**.
- `#` khớp **0, 1 hoặc nhiều đoạn**.
- Exchange định tuyến mỗi lần publish đến **tất cả queue có binding khớp**.
- Publisher cung cấp routing key cụ thể; binding mới chứa pattern.
- Topic routing quyết định nơi message đi đến, còn publisher confirms, consumer acknowledgements, retry, dead-letter và độ bền queue giải quyết những vấn đề **khác**.

Khi định nghĩa các key rõ ràng và thử những trường hợp ranh giới, ứng dụng Java hoặc Spring AMQP dễ mở rộng subscriber nhưng vẫn kiểm soát được sự thay đổi của schema, tải broker và tính chính xác của tuyến đường message.

### Tài liệu tham khảo

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Tutorial 5: Topics (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java)
- [RabbitMQ — Tutorial 5: Topics (Spring AMQP)](https://www.rabbitmq.com/tutorials/tutorial-five-spring-amqp)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
