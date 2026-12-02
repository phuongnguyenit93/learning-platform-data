# Topic exchange và cấu trúc routing key theo từng thành phần

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích cách **topic exchange** định tuyến thông điệp AMQP 0-9-1 qua **routing key** và **binding key**.
- Phân biệt quy tắc `*` (đúng một thành phần) và `#` (không hoặc nhiều thành phần), bao gồm những trường hợp dễ nhầm.
- Thiết kế routing key dạng phân cấp, ví dụ `commerce.order.created.v1`, để các dịch vụ chọn sự kiện cần nhận mà không phụ thuộc nội dung body.
- Tự xây dựng exchange, queue và binding bằng **RabbitMQ Java Client** hoặc **Spring AMQP**; giải thích kết quả phân phối đến nhiều queue.
- Kiểm tra thông điệp không được định tuyến, hạn chế các binding quá rộng và tránh thay đổi routing key gây lỗi tương thích.

## 1. Bài toán: nhiều dịch vụ quan tâm những sự kiện khác nhau

Giả sử một hệ thống thương mại điện tử dùng RabbitMQ làm message broker giữa các dịch vụ:

- **Order Service** phát các sự kiện tạo, hủy và hoàn tất đơn hàng.
- **Billing Service** chỉ cần sự kiện tạo đơn để lập chứng từ.
- **Notification Service** cần mọi thay đổi trạng thái đơn hàng thuộc một phiên bản hợp đồng.
- **Analytics Service** cần các sự kiện kinh doanh từ nhiều miền khác nhau.

Nếu publisher gửi trực tiếp từng bản tin đến từng địa chỉ ứng dụng, Order Service phải biết những dịch vụ nào tồn tại và chịu ảnh hưởng khi thêm hoặc thay đổi một consumer.

Với RabbitMQ, publisher gửi **một thông điệp vào exchange**, ví dụ `lab.events`, kèm routing key `commerce.order.created.v1`. RabbitMQ xét các **binding** giữa exchange và queue để quyết định queue nào nhận bản tin. Các dịch vụ đọc queue của mình theo tốc độ riêng.

**Topic exchange** phù hợp với tình huống này vì nó định tuyến dựa trên **mẫu nhiều thành phần**, cho phép consumer đăng ký chính xác một loại sự kiện, một nhóm sự kiện hoặc cả một miền nghiệp vụ.

## 2. Topic exchange hoạt động ra sao?

### 2.1. Phân biệt bốn thành phần

| Thành phần | Được tạo hoặc sử dụng bởi | Chức năng |
|---|---|---|
| **Topic exchange** | Được khai báo trong RabbitMQ với loại `topic` | Nhận thông điệp và so khớp routing key với binding key |
| **Routing key** | Publisher cung cấp khi publish | Chuỗi cụ thể, ví dụ `commerce.order.created.v1` |
| **Binding key / pattern** | Người cấu hình binding giữa exchange và queue | Mẫu như `commerce.order.*.v1` hoặc `commerce.#` |
| **Queue** | Nơi consumer lấy thông điệp | Giữ thông điệp đã được định tuyến theo cấu hình và khả năng lưu trữ |

Publisher **không gửi trực tiếp tới consumer**. Nó gửi đến exchange cùng routing key. Exchange quyết định message được đưa vào một hoặc nhiều queue dựa trên binding.

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"routing key: commerce.order.created.v1"| E{"Topic exchange<br/>lab.events"}
    E -->|"commerce.order.created.v1"| B[("lab.billing")]
    E -->|"commerce.order.*.v1"| N[("lab.notifications")]
    E -->|"commerce.#"| A[("lab.analytics")]
    B --> BC["Billing consumer"]
    N --> NC["Notification consumer"]
    A --> AC["Analytics consumer"]
```

Ở ví dụ này, cùng một thông điệp khớp **ba binding** và được đưa vào **ba queue khác nhau**. Mỗi queue có thể có consumer và chính sách xử lý riêng.

**Không nhầm hai mô hình:**

1. **Nhiều queue cùng được binding:** một lần publish có thể đưa message vào từng queue phù hợp; đây là cách nhiều hệ thống nghiệp vụ độc lập cùng nhận một sự kiện.
2. **Nhiều consumer trên cùng một queue:** các consumer thường cạnh tranh nhận thông điệp để chia tải; không phải mỗi consumer đều nhận một bản sao.

Nếu **cùng một queue** có nhiều binding cùng khớp một lần publish, RabbitMQ thông thường **chỉ định tuyến một bản sao của lần publish đó vào queue ấy**. Quy tắc này không loại bỏ nguy cơ trùng khi publisher gửi lại hoặc consumer nhận redelivery.

### 2.2. Topic exchange khác direct và fanout như thế nào?

| Loại exchange | Nguyên tắc định tuyến | Ví dụ |
|---|---|---|
| **Direct** | Routing key của publisher khớp **chính xác** binding key | Chỉ nhận `commerce.order.created.v1` |
| **Topic** | So khớp các thành phần và ký tự đại diện `*`, `#` trong binding key | Nhận `commerce.order.*.v1` |
| **Fanout** | Phân phối tới các queue được binding, không xét routing key | Mọi queue được binding đều nhận |
| **Headers** | Xét điều kiện trên AMQP headers thay cho routing key | Định tuyến theo nhóm header được cấu hình |

**Topic exchange không đọc JSON body để định tuyến.** Nếu body có `{"eventType":"order.created"}` nhưng publisher đặt routing key `commerce.payment.failed.v1`, topic exchange vẫn xét **routing key được publish**, không tự sửa theo `eventType` trong JSON.

## 3. Cấu trúc routing key theo từng thành phần

### 3.1. Dấu chấm phân tách các từ (*segments*)

Trong mô hình topic exchange, routing key là một chuỗi gồm nhiều **thành phần** (*words/segments*) ngăn cách bằng dấu chấm `.`.

Ví dụ:

```text
commerce.order.created.v1
   │      │      │     │
   │      │      │     └── Phiên bản hợp đồng dữ liệu
   │      │      └──────── Hành động hoặc loại sự kiện
   │      └─────────────── Thực thể / nhóm nghiệp vụ
   └────────────────────── Miền nghiệp vụ
```

Đây là một **quy ước thiết kế do nhóm ứng dụng đặt ra**, không phải cấu trúc bắt buộc của RabbitMQ. RabbitMQ chỉ cần routing key là chuỗi; exchange loại topic dùng các dấu chấm để so khớp các thành phần.

Ví dụ quy ước `<domain>.<entity>.<event>.<schema-version>`:

| Routing key | Ý nghĩa |
|---|---|
| `commerce.order.created.v1` | Đơn hàng được tạo, hợp đồng V1 |
| `commerce.order.cancelled.v1` | Đơn hàng bị hủy, hợp đồng V1 |
| `commerce.order.paid.v1` | Đơn hàng đã được thanh toán, V1 |
| `commerce.payment.failed.v1` | Thanh toán thất bại, V1 |
| `commerce.inventory.reserved.v1` | Hàng tồn đã được giữ, V1 |
| `commerce.order.created.v2` | Sự kiện tạo đơn dùng hợp đồng V2 |

Khi dùng quy ước bốn thành phần, hãy giữ **số lượng và ý nghĩa từng thành phần ổn định**. Nếu nhóm khác gửi `commerce.order.payment.failed.v1` với năm thành phần, binding `commerce.order.*.v1` dành cho bốn thành phần sẽ **không khớp**, dù nhìn bằng mắt có vẻ cùng nhóm Order.

### 3.2. Quy tắc đặt tên dễ bảo trì

Nên thống nhất một quy ước trên toàn hệ thống:

- Viết thường, dùng những tên ngắn, ổn định như `order`, `payment`, `created`, `cancelled`.
- Mỗi thành phần mang **một ý nghĩa duy nhất**: miền, thực thể, hành động, phiên bản; không tráo vị trí khi phát sinh dịch vụ mới.
- Ưu tiên từ có nghĩa nghiệp vụ thay cho tên class, tên hàm hoặc tên đội phát triển. Tên dịch vụ có thể đổi nhưng sự kiện nghiệp vụ cần ổn định.
- Tránh thành phần rỗng (`commerce..created.v1`), dấu chấm thừa hoặc ký tự khiến người đọc khó nhận ra ranh giới.
- Tránh đưa email, số điện thoại, token, ID người dùng hoặc dữ liệu bí mật vào routing key: metadata này có thể xuất hiện trong log, tracing và hệ thống giám sát.
- Hạn chế gắn các giá trị thay đổi theo từng message (ví dụ một `orderId` khác nhau cho mỗi đơn) vào routing key nếu không cần định tuyến theo chính giá trị đó. Các giá trị nghiệp vụ chi tiết nên nằm trong **body** hoặc metadata đã được kiểm soát.
- Nếu cần thể hiện version, định nghĩa rõ **schema version** của event; không lấy phiên bản RabbitMQ hay version triển khai ứng dụng thay thế.

Trong AMQP 0-9-1, trường routing key dùng kiểu `shortstr` với giới hạn **255 byte**. Hãy giữ key ngắn và ổn định; giới hạn tính theo byte, không phải số ký tự hiển thị.

## 4. Hai ký tự đại diện: `*` và `#`

RabbitMQ topic exchange dùng hai ký tự đại diện **trong binding key**:

- **`*`** khớp **chính xác một thành phần**.
- **`#`** khớp **không hoặc nhiều thành phần**.

Những từ không phải wildcard phải khớp **chính xác**, kể cả chữ hoa/chữ thường.

### 4.1. Wildcard `*`: đúng một thành phần

Binding:

```text
commerce.order.*.v1
```

Các routing key sau:

| Routing key | Khớp? | Lý do |
|---|---|---|
| `commerce.order.created.v1` | Có | `*` khớp `created` |
| `commerce.order.cancelled.v1` | Có | `*` khớp `cancelled` |
| `commerce.order.paid.v1` | Có | `*` khớp `paid` |
| `commerce.order.created.v2` | Không | Thành phần cuối khác `v1` |
| `commerce.order.created.domestic.v1` | Không | Có **thêm một thành phần** so với pattern |
| `commerce.order.v1` | Không | Thiếu thành phần ở vị trí `*` |
| `commerce.payment.created.v1` | Không | `payment` không khớp từ cố định `order` |

Không nên hiểu `*` là “một chuỗi ký tự bất kỳ, kể cả dấu chấm” theo kiểu glob tên tệp. Trong RabbitMQ topic exchange, nó khớp **một từ nằm giữa các dấu chấm**.

### 4.2. Wildcard `#`: không hoặc nhiều thành phần

Binding:

```text
commerce.order.#
```

| Routing key | Khớp? | Lý do |
|---|---|---|
| `commerce.order` | Có | `#` khớp **0** thành phần |
| `commerce.order.created` | Có | `#` khớp một thành phần |
| `commerce.order.created.v1` | Có | `#` khớp hai thành phần |
| `commerce.order.fulfillment.shipped.v1` | Có | `#` khớp nhiều thành phần |
| `commerce.payment.created.v1` | Không | Thành phần `order` cố định không khớp |
| `other.commerce.order.created.v1` | Không | Routing key không bắt đầu bằng `commerce.order` |

Điểm thường bị quên: **`#` có thể khớp không thành phần nào**, nên `commerce.order.#` cũng khớp `commerce.order`. Nếu chỉ muốn các key có chính xác một thành phần phía sau, dùng `commerce.order.*`.

### 4.3. Có thể kết hợp `*` và `#`

| Binding key | Ý nghĩa | Ví dụ khớp |
|---|---|---|
| `commerce.*.created.v1` | Sự kiện tạo thuộc bất kỳ thực thể một thành phần | `commerce.order.created.v1` |
| `commerce.order.*.v1` | Bất kỳ hành động một thành phần của order, chỉ V1 | `commerce.order.cancelled.v1` |
| `commerce.#` | Tất cả key bắt đầu bằng miền commerce | `commerce.payment.failed.v1` |
| `#.created.v1` | Sự kiện created V1 ở cuối key | `commerce.order.created.v1`, `created.v1` |
| `commerce.order.*.#` | Có ít nhất một thành phần sau `commerce.order` | `commerce.order.created`, `commerce.order.created.v2` |
| `#` | Mọi routing key topic hợp lệ | Bất kỳ sự kiện nào exchange đó nhận |

**Wildcard xuất hiện ở binding key.** Publisher nên phát **routing key cụ thể** như `commerce.order.created.v1`, không gửi một pattern `commerce.order.*.v1` để yêu cầu RabbitMQ tự thay ký tự đại diện.

## 5. Bài toán định tuyến hoàn chỉnh

Ta khai báo exchange `lab.events` kiểu `topic` với ba queue:

| Queue | Binding key | Nhóm xử lý |
|---|---|---|
| `lab.billing` | `commerce.order.created.v1` | Chỉ nhận tạo đơn V1 để lập chứng từ |
| `lab.notifications` | `commerce.order.*.v1` | Nhận mọi sự kiện order V1 có đúng một thành phần hành động |
| `lab.analytics` | `commerce.#` | Nhận mọi sự kiện thuộc miền commerce |

Khi publisher phát những routing key khác nhau, dự đoán:

| Routing key được publish | Billing | Notifications | Analytics |
|---|:---:|:---:|:---:|
| `commerce.order.created.v1` | ✓ | ✓ | ✓ |
| `commerce.order.cancelled.v1` | – | ✓ | ✓ |
| `commerce.payment.failed.v1` | – | – | ✓ |
| `commerce.order.created.v2` | – | – | ✓ |
| `commerce.order.fulfillment.shipped.v1` | – | – | ✓ |
| `warehouse.stock.low.v1` | – | – | – |

Giải thích:

- Billing dùng **binding chính xác** nên chỉ nhận `commerce.order.created.v1`.
- Notifications dùng `*` nên không nhận V2 và cũng không nhận key có thêm thành phần `fulfillment`.
- Analytics dùng `commerce.#` nên nhận mọi sự kiện bắt đầu bằng `commerce`, bất kể số thành phần phía sau.
- Key `warehouse.stock.low.v1` không khớp bất kỳ binding nào của ví dụ. Nếu exchange không có binding khác và không cấu hình alternate exchange, thông điệp **không được định tuyến** đến queue nào.

Nếu một queue vừa bind `commerce.order.created.v1` vừa bind `commerce.order.*.v1`, một message có key `commerce.order.created.v1` chỉ được đưa vào queue đó **một lần cho mỗi lần publish**. Nhưng nếu publisher publish hai lần hoặc message bị redeliver, consumer vẫn có thể nhận trùng.

## 6. Thực hành RabbitMQ Java Client

Ví dụ dùng thư viện **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), một RabbitMQ node có listener AMQP 0-9-1 tại `localhost:5672` và vhost `rabbitmq_lab`.

Trong bài lab tài khoản, user `lab_student` được cấp quyền trên tài nguyên mang tiền tố `lab.`. Vì vậy tên exchange và queue dưới đây đều bắt đầu bằng `lab.`. Biến môi trường `RABBITMQ_PASSWORD` lưu mật khẩu, tránh hardcode secret.

### 6.1. Khai báo topic exchange, binding và publish

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class TopicExchangeLab {
    private static final String EXCHANGE = "lab.events";
    private static final String ROUTING_KEY = "commerce.order.created.v1";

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

            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare("lab.billing", true, false, false, null);
            channel.queueDeclare("lab.notifications", true, false, false, null);
            channel.queueDeclare("lab.analytics", true, false, false, null);

            channel.queueBind(
                    "lab.billing", EXCHANGE, "commerce.order.created.v1");
            channel.queueBind(
                    "lab.notifications", EXCHANGE, "commerce.order.*.v1");
            channel.queueBind(
                    "lab.analytics", EXCHANGE, "commerce.#");

            // Quan sát trường hợp mandatory publish không có route.
            channel.addReturnListener((replyCode, replyText, exchange,
                    routingKey, properties, body) -> {
                System.err.println(
                        "Unroutable: " + routingKey + " (" + replyText + ")");
            });

            byte[] body = (
                    "{\"eventId\":\"evt-1001\","
                    + "\"orderId\":\"ord-9001\","
                    + "\"schemaVersion\":1}"
            ).getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId("evt-1001")
                            .deliveryMode(2)
                            .build();

            channel.confirmSelect();
            channel.basicPublish(
                    EXCHANGE, ROUTING_KEY, true, properties, body);
            channel.waitForConfirmsOrDie(5_000);

            System.out.println("Broker confirmed publish of " + ROUTING_KEY);
        }
    }
}
```

Các dòng quan trọng:

1. `exchangeDeclare(..., TOPIC, true)` khai báo exchange loại **topic**, có thuộc tính durable.
2. `queueDeclare` khai báo ba queue riêng biệt; mỗi queue có quyền sở hữu tiến trình consume và backlog riêng.
3. `queueBind` là nơi đặt **binding pattern**. RabbitMQ so khớp những pattern này với `ROUTING_KEY` khi publisher gửi.
4. `basicPublish(EXCHANGE, ROUTING_KEY, true, ...)` publish đến exchange và bật cờ **mandatory** để yêu cầu trả lại khi không thể định tuyến vào queue.
5. `addReturnListener` tiếp nhận thông điệp bị trả về trong trường hợp không định tuyến được. Trong hệ thống thực tế cần ghi nhận/xử lý kết quả trả về một cách đáng tin cậy.
6. `confirmSelect` và `waitForConfirmsOrDie` minh họa **publisher confirm**. Confirm **không thay** việc quan sát returned message khi cần phát hiện sai route, và **không chứng minh consumer xử lý nghiệp vụ thành công**.

Trong ví dụ, routing key `commerce.order.created.v1` khớp cả ba binding, nên broker có thể đặt message vào ba queue. Muốn thử trường hợp **không được định tuyến**, thay routing key phát thành `warehouse.stock.low.v1` trong một lần chạy lab; callback return sẽ giúp thấy sự khác biệt.

**Chú ý về môi trường:** nếu Java chạy trong Docker container khác, `localhost` là container chạy Java, không phải RabbitMQ. Hãy thay hostname bằng tên dịch vụ RabbitMQ có thể truy cập trên mạng nội bộ phù hợp.

### 6.2. Kiểm chứng queue và binding từ RabbitMQ

Nếu container RabbitMQ trong lab có tên `rabbitmq-lab`, chạy:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name destination_kind routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages_ready messages_unacknowledged consumers
```

Kết quả mong đợi sau lần publish ban đầu, khi **chưa có consumer nào đọc**:

- Exchange `lab.events` có loại `topic`.
- Có ba binding từ `lab.events` đến `lab.billing`, `lab.notifications` và `lab.analytics`.
- Mỗi queue có thể có một message `ready`. Nếu môi trường đã có message trước đó, số lượng thực tế có thể nhiều hơn; nếu có consumer đang chạy, số lượng có thể nhanh chóng giảm.

Bạn cũng có thể mở RabbitMQ Management (nếu plugin quản trị được bật) để xem loại exchange, binding, routing key và các message trong queue. **Management không tự giải thích hợp đồng schema của body**; muốn phân tích JSON vẫn cần công cụ hoặc ứng dụng hiểu payload.

### 6.3. Quyền truy cập cần thiết

User lab phải có quyền phù hợp để:

- **Configure** exchange và queue khi chương trình tự khai báo topology.
- **Write** vào exchange để publish.
- **Read** từ queue để consume, cùng những quyền cần cho thao tác binding.

Nếu ứng dụng chỉ cần publish, thường nên để hạ tầng khai báo topology trước và cấp cho publisher **chỉ những quyền cần sử dụng**. Việc cấp quyền truy cập exchange không mặc nhiên là chính sách chi tiết cho từng routing key; RabbitMQ còn có **topic permissions** có thể được cấu hình để giới hạn routing key ở topic exchange trong những trường hợp cần kiểm soát sâu hơn.

## 7. Cấu hình tương đương trong Spring AMQP

Spring AMQP cho phép định nghĩa exchange, queue và binding thành các bean, rồi publish bằng `RabbitTemplate` và consume bằng `@RabbitListener`.

Ví dụ Spring Boot đã có dependency `spring-boot-starter-amqp`, các bean sau sử dụng cùng topology của phần Java Client:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TopicRoutingConfig {
    @Bean
    TopicExchange labTopic() {
        return new TopicExchange("lab.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("lab.billing").build();
    }

    @Bean
    Queue notificationsQueue() {
        return QueueBuilder.durable("lab.notifications").build();
    }

    @Bean
    Queue analyticsQueue() {
        return QueueBuilder.durable("lab.analytics").build();
    }

    @Bean
    Binding billingBinding(@Qualifier("billingQueue") Queue queue,
                           TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("commerce.order.created.v1");
    }

    @Bean
    Binding notificationsBinding(
            @Qualifier("notificationsQueue") Queue queue,
            TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("commerce.order.*.v1");
    }

    @Bean
    Binding analyticsBinding(@Qualifier("analyticsQueue") Queue queue,
                             TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("commerce.#");
    }
}
```

Với các bean này, Spring AMQP thường dùng `RabbitAdmin` để khai báo topology trong RabbitMQ khi kết nối và auto-declaration được cấu hình/bật phù hợp. Nếu exchange hoặc queue **đã tồn tại với thuộc tính khác** (ví dụ sai loại exchange), RabbitMQ có thể từ chối khai báo lại; cần kiểm tra topology đang có thay vì chỉ sửa code và hy vọng broker tự đổi loại exchange.

Một publisher và listener minh họa:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderEventPublisher {
    private final RabbitTemplate template;

    OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publishCreated(String orderId) {
        template.convertAndSend(
                "lab.events", "commerce.order.created.v1", orderId);
    }
}

@Component
class BillingConsumer {
    @RabbitListener(queues = "lab.billing")
    public void handle(String orderId) {
        // Demo dùng payload String; hệ thống thật cần JSON + schema.
        System.out.println("Billing received: " + orderId);
    }
}
```

Ví dụ cuối dùng **String** để tập trung vào định tuyến. Trong hệ thống thực, hãy thiết kế nội dung có `eventId`, `orderId`, `schemaVersion` và serialize JSON UTF-8 bằng converter phù hợp hoặc tạo byte body có properties rõ ràng. **Exchange chỉ định tuyến, không bảo đảm nội dung hợp lệ**.

### Cấu hình kết nối Spring Boot trong lab

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
```

Chỉ dùng `lab_student` nếu user này thực sự được tạo và cấp quyền. Trong môi trường khác, sử dụng account, vhost và hostname đúng theo hạ tầng, giữ bí mật thông qua biến môi trường hoặc hệ quản lý secret.

## 8. Những lỗi định tuyến thường gặp

### 8.1. Nhầm `*` và `#`

Giả sử binding `commerce.order.*.v1` không nhận được `commerce.order.payment.failed.v1`. Lý do là routing key có **năm thành phần**, còn binding chỉ khớp **bốn**.

Không nên sửa bằng cách đổi mọi binding thành `#`. Hãy xác định lại quy ước: mỗi sự kiện có một hành động một thành phần, hay hợp đồng cho phép phân cấp nhiều lớp? Sau đó chọn pattern có phạm vi rõ ràng.

### 8.2. Publisher đổi routing key nhưng quên binding

Producer V1 dùng `commerce.order.created.v1`. Sau khi nâng schema, producer dùng `commerce.order.created.v2` nhưng Billing vẫn bind chính xác V1.

Kết quả: Billing **không nhận V2**. Điều này có thể là chủ đích để cô lập hợp đồng mới, hoặc là lỗi triển khai nếu Billing đã được kỳ vọng xử lý V2. Cần cập nhật binding và consumer **theo kế hoạch tương thích**, không sửa pattern vội vàng.

### 8.3. Binding quá rộng làm consumer nhận sai loại message

Binding `commerce.order.#` phù hợp nếu consumer có khả năng phân loại và xử lý tất cả sự kiện trong miền order. Nếu một consumer chỉ biết `order.created.v1`, binding rộng có thể đưa cả `cancelled`, `paid` hoặc `v2` vào cùng queue.

Nếu consumer cố parse tất cả thành DTO tạo đơn, nó có thể lỗi schema, gây retry không cần thiết hoặc tạo tác dụng phụ sai. Nên giữ binding **đúng phạm vi hợp đồng mà consumer xử lý**.

### 8.4. Sai chữ hoa/chữ thường

`commerce.order.created.v1` và `commerce.Order.created.v1` là hai chuỗi khác nhau. Topic exchange so khớp từng thành phần theo chuỗi; không tự chuyển thành lowercase.

### 8.5. Không có queue phù hợp

Khi publish vào topic exchange mà **không có binding khớp**, thông điệp có thể bị loại nếu không có cơ chế chuyển hướng tương ứng. Để phát hiện hoặc xử lý:

- Publisher có thể gửi với `mandatory=true` và đăng ký callback để nhận `basic.return` cho message không thể định tuyến tới queue.
- Một exchange có thể được cấu hình **alternate exchange** để xử lý những message không được định tuyến theo topology hiện tại.
- Cần quan sát trạng thái publisher confirms, returns và metrics unroutable; confirm **không tự chứng minh** message đã vào đúng queue ứng dụng mong muốn.

Khi dùng `mandatory`, đừng chỉ đặt cờ bằng `true` rồi bỏ qua callback; message không có route vẫn có thể bị bỏ sót ở tầng ứng dụng nếu không xử lý thông báo trả về.

### 8.6. Nhầm quyền thao tác exchange với quyền nhận queue

User có quyền `write` vào exchange không tự nhiên có quyền `read` từ queue. Ngoài ra, quyền khai báo/binding có quy tắc riêng. Khi thấy `ACCESS_REFUSED`, kiểm tra vhost, tài nguyên và thao tác cụ thể; khi không thấy message, kiểm tra **routing** trước khi kết luận hệ thống phân quyền sai.

## 9. Thiết kế routing key có khả năng tiến hóa

### 9.1. Quy ước theo hợp đồng dữ liệu

Đối với hệ thống có nhiều publisher/consumer và triển khai độc lập, nên có tài liệu quy định rõ:

```text
Mẫu         : <domain>.<entity>.<event>.<schemaVersion>
Ví dụ       : commerce.order.created.v1
Exchange    : lab.events (type topic)
Payload     : application/json; UTF-8
Trường bắt buộc: eventId, orderId, schemaVersion
Version     : v1 trong routing key tương ứng schemaVersion=1 trong body
```

Nếu version xuất hiện ở cả key và body, consumer hoặc lớp validation nên **kiểm tra chúng nhất quán**. RabbitMQ không tự so sánh `v1` trong routing key với `schemaVersion:1` trong JSON.

### 9.2. Khi thay schema, không nên tự mở rộng wildcard thiếu kiểm soát

Ví dụ:

| Binding | Khi producer chuyển sang V2 |
|---|---|
| `commerce.order.created.v1` | Không nhận V2; cần cập nhật có kế hoạch |
| `commerce.order.created.*` | **Tự nhận V2**, kể cả khi consumer chưa hỗ trợ |
| `commerce.order.*.v1` | Nhận các sự kiện order V1; loại V2 |
| `commerce.order.#` | Có thể nhận nhiều kiểu, gồm V2 và cấu trúc key dài hơn |

Vì vậy, binding rộng là một **cam kết ở phía consumer**: ứng dụng phải có khả năng nhận biết và xử lý những loại thông điệp được pattern chấp nhận, kể cả các sự kiện mới xuất hiện trong tương lai.

Với thay đổi phá vỡ hợp đồng, một chiến lược là **nâng consumer trước để đọc cả V1 và V2**, kiểm thử với backlog V1 rồi mới đổi publisher. Một chiến lược khác là **tách queue/binding theo version** trong giai đoạn chuyển tiếp; mỗi nhóm xử lý đúng hợp đồng được hỗ trợ.

### 9.3. Không đưa toàn bộ logic nghiệp vụ vào routing key

Routing key chỉ nên biểu đạt những yếu tố cần dùng để **định tuyến**. Đưa quá nhiều dữ liệu vào key sẽ làm:

- Pattern khó đọc và dễ khai báo nhầm.
- Số lượng biến thể tăng mạnh, khó quan sát.
- Thông tin nhạy cảm có nguy cơ lộ qua log và công cụ quản trị.
- Consumer bị phụ thuộc vào cách đặt tên dữ liệu biến động.

Ví dụ một sự kiện tạo đơn nên có key `commerce.order.created.v1`, còn `orderId`, `customerId`, địa chỉ giao hàng, tổng tiền và dữ liệu liên quan nằm trong body với schema/bảo mật phù hợp. Nếu cần định tuyến theo khu vực, hãy thêm thành phần vùng **chỉ khi đó là yêu cầu thực sự**, và cập nhật toàn bộ mẫu binding để tránh sai số lượng thành phần.

## 10. Độ tin cậy, giới hạn tải và vận hành

Topic exchange giải quyết **chọn queue nhận message**. Để hệ thống RabbitMQ hoạt động tin cậy, còn phải thiết kế nhiều lớp khác:

| Mục tiêu | Cơ chế liên quan | Giới hạn |
|---|---|---|
| Publisher biết broker đã xác nhận publish | Publisher confirms | Không thay thế returned-message handling hoặc kết quả nghiệp vụ |
| Consumer xử lý xong mới hoàn tất delivery | Consumer acknowledgements | Khi mất kết nối trước ack có thể nhận lại message |
| Không xử lý trùng khi retry/redelivery | Idempotency theo `eventId` hoặc khóa nghiệp vụ | RabbitMQ không tự làm idempotent logic doanh nghiệp |
| Xử lý payload lỗi/schema không hợp lệ | Retry có giới hạn và dead-letter | DLQ phải được cấu hình; không requeue vô hạn |
| Chịu lỗi node phù hợp yêu cầu | Queue type/durability/quorum queues | Không thay đổi cách wildcard của topic exchange hoạt động |
| Giới hạn tải consumer | Prefetch, concurrency, queue limits, backpressure | Binding `#` có thể tạo nhiều message tới queue không đủ năng lực xử lý |
| Tách quyền truy cập | Vhost, user, resource permissions, topic permissions khi cần | Không đồng nghĩa routing key là dữ liệu đã được xác thực |
| Quan sát và phục hồi | Metrics, logs, connection/channel recovery, cluster monitoring | Không thể kết luận “message đã xử lý” chỉ vì exchange định tuyến thành công |

Một binding quá rộng như `#` có thể khiến một queue nhận **mọi thông điệp từ exchange**. Điều này làm tăng backlog, disk I/O và số message cần parse/loại bỏ; khi có nhiều queue nhận bản sao, tài nguyên lưu trữ/tiêu thụ tăng theo số queue được định tuyến tới. Hãy chỉ tạo binding theo nhu cầu ứng dụng và theo dõi số message ready/unacked, tốc độ publish/deliver/ack và dead-letter.

Khi quy mô tăng, topic exchange vẫn chỉ là một phần của kiến trúc: cần cân nhắc kiểu queue (classic/quorum), số lượng connection/channel, giới hạn tài nguyên, quyền truy cập và cách vận hành cụm. Một topology được thiết kế rõ từ đầu sẽ giảm đáng kể chi phí điều tra lỗi routing và triển khai đổi phiên bản.

## 11. Thực hành tự kiểm tra

### Bài 1 — Dự đoán wildcard

Với routing key `commerce.order.created.v1`, xác định những binding sau có khớp hay không:

1. `commerce.order.created.v1`
2. `commerce.order.*.v1`
3. `commerce.*.created.v1`
4. `commerce.order.#`
5. `commerce.order.*`
6. `#.created.v1`
7. `commerce.payment.#`

**Đáp án:** (1), (2), (3), (4) và (6) khớp; (5) không khớp vì thiếu một thành phần; (7) không khớp vì cố định là `payment` thay vì `order`.

### Bài 2 — Thiết kế binding cho ba nhóm consumer

Đề xuất binding cho:

- Billing chỉ nhận sự kiện tạo đơn V1.
- Notifications nhận mọi sự kiện order V1 có đúng một từ ở vị trí hành động.
- Analytics nhận toàn bộ sự kiện trong miền commerce.

**Gợi ý:** lần lượt `commerce.order.created.v1`, `commerce.order.*.v1` và `commerce.#`. Mỗi nhóm nên có queue riêng nếu cần nhận độc lập.

### Bài 3 — Giải thích sự kiện không tới consumer

Producer publish `commerce.order.shipped.v2` nhưng queue `lab.notifications` chỉ bind `commerce.order.*.v1`. Mở rộng pattern thành `commerce.order.*.*` có thể làm queue nhận message V2.

**Câu hỏi:** có nên sửa binding ngay không?

**Gợi ý:** Chỉ khi consumer đã hỗ trợ schema V2 và ý nghĩa `shipped`. Nếu chưa, cần nâng consumer hoặc tách version/queue trước.

### Bài 4 — Tự kiểm tra với RabbitMQ Management

Trong vhost lab, tạo topic exchange và ba queue như phần 5. Publish lần lượt `commerce.order.created.v1`, `commerce.payment.failed.v1` và `warehouse.stock.low.v1`. Quan sát số message mỗi queue và đối chiếu bảng dự đoán.

**Gợi ý:** message đầu vào cả ba queue, message thứ hai chỉ vào Analytics, message thứ ba không vào queue nào trong topology mẫu; nếu đã bật `mandatory` và xử lý return, publisher có thể phát hiện tình huống không route được.

### Bài 5 — Một queue có hai binding cùng khớp

Thêm binding `commerce.order.#` cho queue `lab.notifications`, trong khi queue này đã có binding `commerce.order.*.v1`. Publish `commerce.order.created.v1` một lần.

**Câu hỏi:** message được định tuyến vào `lab.notifications` mấy lần?

**Đáp án:** Một bản sao cho lần publish này dù hai binding cùng khớp. Nếu ứng dụng publish hai lần hoặc consumer gặp redelivery, vẫn phải có cơ chế xử lý trùng.

## 12. Câu hỏi ôn tập nhanh

**Câu 1.** `*` trong topic binding có khớp `created.domestic` không?

**Đáp án:** Không, vì đó là hai thành phần. `*` chỉ khớp một thành phần.

**Câu 2.** `commerce.order.#` có khớp `commerce.order` không?

**Đáp án:** Có, vì `#` khớp không hoặc nhiều thành phần.

**Câu 3.** Đặt `eventType=order.created` trong JSON body có khiến topic exchange định tuyến theo tên này không?

**Đáp án:** Không. Topic exchange xét routing key đi kèm thao tác publish, không tự đọc body JSON.

**Câu 4.** Khi nhiều consumer cùng đọc một queue, có phải tất cả đều nhận một bản sao của từng message không?

**Đáp án:** Không. Các consumer trên cùng queue thường chia nhau delivery; để các nhóm nhận độc lập, cần queue riêng.

**Câu 5.** Publisher confirm có chứng minh message được consumer xử lý xong không?

**Đáp án:** Không. Confirm chỉ phản ánh broker xác nhận publish tại ranh giới tương ứng; còn routing, delivery và xử lý nghiệp vụ cần được kiểm tra riêng.

**Câu 6.** Vì sao pattern `commerce.order.created.*` có thể nguy hiểm khi thêm schema V2?

**Đáp án:** Nó nhận cả V1 và V2 dù consumer có thể chỉ hiểu V1, nên phải có kế hoạch tương thích và xác minh consumer trước khi mở rộng pattern.

## 13. Tổng kết

**Topic exchange** định tuyến thông điệp dựa trên **routing key có nhiều thành phần** và các **binding key dạng pattern**. Dấu chấm `.` phân tách thành phần; ký tự `*` khớp đúng một thành phần, còn `#` khớp không hoặc nhiều thành phần. Việc lựa chọn pattern quyết định queue nào được nhận message, không thay thế consumer acknowledgement hoặc logic nghiệp vụ.

Trong hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, hãy thiết kế quy ước routing key ổn định như `<domain>.<entity>.<event>.<schemaVersion>`, giới hạn binding đúng nhóm consumer, kiểm thử các trường hợp khớp/không khớp và quản lý thay đổi version. Khi kết hợp cấu trúc exchange–queue–binding rõ ràng với **Java Client/Spring AMQP**, publisher confirms, consumer acknowledgements, retry/dead-letter, quorum queue, backpressure, bảo mật và giám sát cụm, luồng tích hợp sẽ dễ mở rộng và vận hành hơn.
