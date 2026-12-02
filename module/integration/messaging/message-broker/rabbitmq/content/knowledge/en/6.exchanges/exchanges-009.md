# Khai báo, kiểm tra tồn tại và xóa exchange trong RabbitMQ

Trong RabbitMQ, **exchange** là nơi publisher gửi message đến trước khi broker định tuyến message tới một hoặc nhiều queue dựa trên **exchange type**, **routing key** và **binding**. Vì exchange là một thành phần của topology dùng chung, việc tạo, kiểm tra và xóa exchange cần được thực hiện có chủ đích: một khai báo sai thuộc tính có thể làm **AMQP channel bị đóng**; một lần xóa nhầm có thể khiến message mới **không còn được định tuyến** dù các queue vẫn tồn tại.

Bài học thuộc chương **Exchange** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, tập trung vào vòng đời exchange trong ứng dụng Java/Spring AMQP và khi vận hành hệ thống nhắn tin bất đồng bộ. Các ví dụ liên hệ tới publisher confirm, consumer acknowledgement, dead-letter, giới hạn tải và cụm RabbitMQ khi chúng ảnh hưởng đến quyết định quản lý topology.

## 1. Hiểu exchange trước khi quản lý vòng đời

Một message không được gửi trực tiếp đến queue bằng tên queue ở thao tác AMQP `basic.publish`. Publisher chỉ định **exchange** và **routing key**; broker tra cứu binding để xác định các queue đích. Trường hợp thường gọi là “publish trực tiếp vào queue” thực chất sử dụng **default exchange** với routing key bằng tên queue.

```mermaid
flowchart LR
    P[Publisher] -->|basic.publish / order.paid| X[Topic exchange: orders.events]
    X -->|Binding order.paid| Q1[Queue: billing.events]
    X -->|Binding order.*| Q2[Queue: analytics.events]
    Q1 --> C1[Billing consumer]
    Q2 --> C2[Analytics consumer]
```

Exchange thông thường **không lưu backlog message**. Message đã được định tuyến và lưu tại các queue tương ứng; nếu không có tuyến phù hợp, message có thể trở thành **unroutable**. Vì vậy, xác nhận exchange tồn tại là điều kiện cần nhưng **chưa đủ** để biết message sẽ đến đúng queue.

| Thành phần | Nhiệm vụ | Vòng đời cần quản lý |
| --- | --- | --- |
| Exchange | Định tuyến message | Declare, xác nhận thuộc tính, binding, delete |
| Queue | Chứa message chờ consumer | Declare, giới hạn tài nguyên, consume, ack/retry |
| Binding | Nối exchange với queue hoặc exchange khác | Tạo/xóa với routing key và arguments phù hợp |
| Publisher | Gửi message tới exchange | Kiểm tra returns/confirms và hợp đồng routing |
| Consumer | Nhận delivery từ queue | Ack/nack, idempotency, retry và dead-letter |

## 2. Các thuộc tính được quyết định khi khai báo

Exchange thường được định danh bởi **tên** trong **một virtual host (vhost)**. Hai exchange cùng tên ở hai vhost khác nhau là hai thực thể độc lập.

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `name` | Tên exchange trong vhost | `orders.events` |
| `type` | Quy tắc routing | `direct`, `fanout`, `topic`, `headers` |
| `durable` | Metadata exchange có được duy trì qua broker restart không | `true` cho topology nghiệp vụ lâu dài |
| `autoDelete` | Tự xóa sau khi binding cuối cùng được gỡ, với điều kiện đã từng có binding | `false` cho exchange dùng chung lâu dài |
| `internal` | Chỉ cho phép exchange nhận message qua định tuyến nội bộ từ exchange khác; client không publish trực tiếp | Dùng cho một số topology trung gian |
| `arguments` | Tham số mở rộng theo loại exchange/tính năng | `alternate-exchange` hoặc tham số phù hợp khác |

**Các loại exchange thường gặp:**

- **Direct:** routing key khớp chính xác binding key, phù hợp lệnh/sự kiện phân tuyến theo tên cố định.
- **Fanout:** phát tới tất cả queue được bind, không xét routing key.
- **Topic:** hỗ trợ binding pattern với `*` (một từ) và `#` (không hoặc nhiều từ), phân cách bằng dấu chấm.
- **Headers:** chọn tuyến theo các thuộc tính header và binding arguments, thay vì so routing key theo cách của direct/topic.

`durable: true` giúp **định nghĩa exchange** tồn tại qua restart, **không bảo đảm bản thân message đã được lưu bền vững**. Độ bền message còn liên quan tới queue type, durability, message persistence, publisher confirms và trạng thái cluster. Không nhầm `autoDelete` của exchange với thời hạn sống của message hoặc queue.

### Tên đặc biệt phải nhận diện

- **Default exchange** có tên rỗng `""`, thuộc loại direct và được RabbitMQ tạo sẵn cho mỗi vhost. Queue được tự động bind với nó bằng tên queue; ứng dụng có thể publish bằng `exchange=""` nhưng không quản lý nó như exchange tự tạo.
- **Các exchange dựng sẵn**, ví dụ `amq.direct`, `amq.fanout`, `amq.topic`, `amq.headers`, được broker cung cấp sẵn. Không nên coi chúng là tài nguyên tự do để xóa hoặc dùng tên tùy tiện.
- Tên bắt đầu bằng `amq.` thuộc không gian tên dành riêng cho broker; với exchange của ứng dụng, nên dùng tên như `orders.events`, `notifications.fanout`, `payments.commands`.

## 3. Khai báo exchange chủ động (active declare)

**Active declare** yêu cầu RabbitMQ bảo đảm exchange có tên và thuộc tính yêu cầu đã tồn tại: nếu chưa có, broker tạo mới; nếu đã có **với thuộc tính tương thích**, thao tác được coi là thành công.

```mermaid
flowchart TD
    A["exchange.declare(name, type, flags, args)"] --> B{Exchange đã tồn tại?}
    B -->|Chưa| C[Tạo exchange trong vhost]
    B -->|Đã có| D{Thuộc tính tương thích?}
    D -->|Có| E[declare-ok]
    C --> E
    D -->|Không| F["PRECONDITION_FAILED / channel đóng"]
```

Đây là lý do có thể **khai báo cùng một exchange trong nhiều lần startup** nếu các ứng dụng dùng chung định nghĩa topology nhất quán. Tuy nhiên, active declare không phải một thao tác “upsert” được phép đổi tùy ý exchange type hoặc `durable`.

### Ví dụ khai báo bằng RabbitMQ Java client

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class ExchangeDeclareExample {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbitmq.internal");
        factory.setVirtualHost("/orders");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("orders-topology-admin");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "orders.events",
                    BuiltinExchangeType.TOPIC,
                    true,     // durable
                    false,    // autoDelete
                    null);    // arguments

            // Nếu method trả về bình thường, broker đã phản hồi declare-ok.
            System.out.println("Exchange đã được khai báo");
        }
    }
}
```

Đoạn code giả định vhost, credential và broker đã được cấu hình; ứng dụng có quyền **configure** phù hợp. Với production cần quản lý TLS, secret và vòng đời connection đúng cách. Khai báo là thao tác quản lý topology; **không tạo queue/binding và không publish message**.

Trong ví dụ, một exchange `topic` được khai báo durable để dùng dài hạn. Nếu muốn định tuyến `order.paid` tới queue, vẫn phải khai báo/bảo đảm tồn tại queue và binding:

```java
channel.queueDeclare("billing.events", true, false, false, null);
channel.queueBind("billing.events", "orders.events", "order.paid");
```

Khi publisher gọi `basicPublish("orders.events", "order.paid", ...)`, binding trên mới khiến message được route đến `billing.events`. Nếu thiếu binding, exchange vẫn tồn tại nhưng message có thể không đến queue nào.

### Nếu khai báo lại với thuộc tính khác?

Giả sử exchange `orders.events` đã tồn tại dưới dạng **topic, durable**. Một service khác chạy:

```java
// Sai so với exchange đang tồn tại:
channel.exchangeDeclare(
        "orders.events",
        BuiltinExchangeType.FANOUT,
        true,
        false,
        null);
```

RabbitMQ thường trả lỗi **`406 PRECONDITION_FAILED`** do khai báo thuộc tính không tương thích. **Channel bị đóng**; các thao tác tiếp theo trên channel cũ không còn hợp lệ. Không tự động xóa exchange rồi tạo lại chỉ để ứng dụng khởi động thành công: như vậy có thể làm mất toàn bộ binding đang phục vụ các publisher khác.

Cách giải quyết là xác định **định nghĩa topology chuẩn**, sửa cấu hình service sai hoặc tiến hành thay đổi có migration rõ ràng. Nếu cần đổi type/routing contract, cân nhắc tạo **exchange tên mới**, chuyển binding và publisher theo từng đợt trước khi dọn tài nguyên cũ.

## 4. Khai báo kiểu passive để kiểm tra exchange tồn tại

**Passive declare** là thao tác kiểm tra exchange có tồn tại hay không, **không tạo exchange mới** và không thay đổi thuộc tính. Với Java client:

```java
channel.exchangeDeclarePassive("orders.events");
```

Nếu exchange tồn tại và thao tác hợp lệ, phương thức trả về thành công. Nếu exchange không tồn tại, broker thường phản hồi **`404 NOT_FOUND` và đóng AMQP channel**. Connection có thể vẫn sống, nhưng channel đã bị đóng **không được tái sử dụng**.

Vì vậy, **đừng dùng channel đang publish/consume để dò thử một exchange có thể không tồn tại**. Hãy tạo một channel ngắn hạn riêng cho phép kiểm tra và đóng nó sau khi hoàn tất.

### Ví dụ kiểm tra tồn tại và phân biệt 404

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ShutdownSignalException;
import java.io.IOException;

public final class ExchangeProbe {
    private ExchangeProbe() {}

    public static boolean exists(Connection connection, String exchangeName)
            throws IOException {
        try (Channel probe = connection.createChannel()) {
            probe.exchangeDeclarePassive(exchangeName);
            return true;
        } catch (IOException exception) {
            if (isExchangeNotFound(exception)) {
                return false;
            }
            // Auth/permission, network, shutdown hay lỗi khác không phải "không tồn tại".
            throw exception;
        }
    }

    private static boolean isExchangeNotFound(Throwable error) {
        for (Throwable cause = error; cause != null; cause = cause.getCause()) {
            if (cause instanceof ShutdownSignalException signal
                    && signal.getReason() instanceof AMQP.Channel.Close close) {
                return close.getReplyCode() == 404;
            }
        }
        return false;
    }
}
```

Ví dụ sử dụng cú pháp **Java 17+** và RabbitMQ Java client có các API tương ứng; khi thử trên một phiên bản client cụ thể, cần xác minh cách ngoại lệ được bọc và đóng channel. Không nên `catch (Exception)` rồi trả `false`, vì lỗi cấp quyền, mất connection hoặc timeout sẽ bị **ngụy trang thành exchange không tồn tại**.

**Giới hạn của passive declare:** nó chứng minh exchange **có tên đó** tồn tại tại thời điểm kiểm tra, nhưng **không trả về type/durability/bindings hữu ích**. Nếu cần kiểm tra chính xác topology, kết hợp đọc Management API/UI hoặc active declare tương thích; thao tác passive không thay thế kiểm chứng hợp đồng routing.

## 5. Chọn cách kiểm tra tồn tại phù hợp

| Nhu cầu | Cách phù hợp | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Ứng dụng cần bảo đảm exchange đã được khai báo với cấu hình chuẩn | **Active declare** với type/flags/args chuẩn | Tạo khi chưa có, phát hiện bất tương thích | Cần quyền cấu hình; lỗi có thể đóng channel |
| Chỉ muốn biết tên exchange có tồn tại | **Passive declare** trên channel riêng | Không thay đổi topology | Thiếu exchange → 404 và channel bị đóng |
| SRE cần xem type, flags, arguments và message rates | **RabbitMQ Management UI/API** | Dễ đối chiếu nhiều thuộc tính | Cần Management Plugin và quyền truy cập |
| Script kiểm kê topology trên broker | **`rabbitmqctl list_exchanges`** | Đọc exchange theo vhost | CLI vận hành có quyền trên node phù hợp |
| Kiểm tra message có route đúng queue | Đọc **bindings**, publisher returns và queue/consumer metrics | Kiểm tra luồng thực tế | Exchange tồn tại riêng lẻ là chưa đủ |

### Xem exchange bằng CLI

Ví dụ cho vhost `/orders`:

```bash
rabbitmqctl list_exchanges -p /orders name type durable auto_delete arguments
```

Lệnh dùng để **đọc** định nghĩa exchange trong vhost; không thay đổi topology. CLI phải được chạy từ môi trường có quyền và kết nối đúng broker node. Tên các cột và khả năng hiển thị phụ thuộc phiên bản RabbitMQ đang triển khai.

### Xem exchange bằng RabbitMQ Management HTTP API

Khi có Management Plugin, API cho phép đọc exchange theo vhost và tên:

```http
GET /api/exchanges/%2Forders/orders.events
```

Với mặc định vhost `/`, thành phần path phải được **URL-encode** thành `%2F`. Các vhost có dấu `/` như `/orders` cũng cần URL-encode theo quy tắc path. Nếu đang viết công cụ, hãy dùng encoder của HTTP client thay vì ghép chuỗi tùy tiện.

Phản hồi cho exchange có thể gồm `name`, `vhost`, `type`, `durable`, `auto_delete`, `internal`, `arguments` và một số metric khi được bật. **HTTP `404`** có thể cho biết tài nguyên không tồn tại trong ngữ cảnh truy vấn; kiểm tra cả URL, vhost, quyền và trạng thái Management API trước khi kết luận. **HTTP `401`/`403`** liên quan đến xác thực hoặc phân quyền, không phải bằng chứng exchange không tồn tại.

## 6. Xóa exchange: cần hiểu tác động trước khi gọi API

Khi xóa exchange, broker loại bỏ **định nghĩa exchange và những binding liên quan**. Các **queue đích không tự bị xóa chỉ vì exchange bị xóa**, và message đã nằm trong queue không tự biến mất theo thao tác này. Tuy nhiên, publisher tiếp tục gửi đến **tên exchange vừa bị xóa** sẽ gặp lỗi; message mới sẽ không được định tuyến như trước.

Điều này có thể ảnh hưởng đến cả hệ thống dù exchange chưa có message tại thời điểm xóa:

- Publisher phát sự kiện `order.paid` vào `orders.events` có thể gặp lỗi vì exchange không còn tồn tại.
- Các consumer vẫn có thể lấy message **đã lưu trong queue** cho tới khi queue được xử lý hết, nhưng sẽ không còn nhận các message mới qua tuyến vừa bị xóa.
- Binding của exchange bị loại bỏ. Tạo lại exchange **cùng tên** không bảo đảm các binding cũ tự trở lại, trừ khi có cơ chế khai báo lại topology đáng tin cậy.
- Một ứng dụng hoặc bộ quản lý topology có thể **tạo lại** exchange sau khi xóa vì cấu hình khai báo tự động hoặc topology recovery.

### Xóa có điều kiện bằng `ifUnused`

Trong RabbitMQ Java client, có hai thao tác khác nhau:

```java
// Chỉ xóa nếu exchange không còn được sử dụng bởi các binding.
channel.exchangeDelete("orders.events", true);

// Xóa bất kể exchange còn bindings hay không.
channel.exchangeDelete("orders.events");
```

Tham số thứ hai trong overload đầu là **`ifUnused`**. Khi đặt `true` và exchange đang được dùng (ví dụ còn binding làm nguồn đến queue hoặc exchange khác), broker từ chối xóa theo điều kiện; thao tác có thể dẫn tới lỗi **channel-level**. Với API của client có phản hồi đồng bộ, khi xóa thành công broker trả `exchange.delete-ok`.

**Ưu tiên `ifUnused=true` cho các bước dọn dẹp cần điều kiện an toàn.** Nhưng điều kiện này chỉ kiểm tra **tình trạng binding trong broker tại thời điểm thao tác**. Nó **không biết** có publisher nào đã cấu hình sẵn tên exchange nhưng tạm thời chưa gửi hoặc có kế hoạch gửi trong vài giờ tới. Exchange có thể chưa có binding nhưng vẫn là tài nguyên cần giữ theo thiết kế.

Không nhầm `ifUnused` của exchange với `ifEmpty` của queue: **exchange không giữ hàng đợi message**, nên không có điều kiện “xóa nếu exchange rỗng message” tương đương.

### Xóa qua Management HTTP API

HTTP Management API cung cấp phương thức:

```http
DELETE /api/exchanges/%2Forders/orders.events?if-unused=true
```

Theo tài liệu HTTP API của RabbitMQ, tham số `if-unused=true` khiến yêu cầu **không thực hiện xóa** nếu exchange còn binding với queue hoặc là nguồn của binding đến exchange khác. **Không nên suy ra rằng phản hồi HTTP thành công luôn có nghĩa exchange đã biến mất** khi dùng điều kiện này; hãy GET kiểm tra lại sau yêu cầu. Cách API HTTP mô tả kết quả khi `if-unused` không thỏa có thể khác cách **AMQP exchange.delete** báo lỗi qua channel.

Không tự động đổi thành `if-unused=false` khi phát hiện exchange còn binding. Đó là tín hiệu cần kiểm kê và làm rõ ai đang sử dụng tài nguyên.

### Default exchange và exchange dựng sẵn

**Không xóa/redeclare default exchange có tên rỗng `""`**; RabbitMQ tạo và quản lý nó như một thành phần đặc biệt của vhost. Không viết script xóa hàng loạt những exchange dựng sẵn hoặc tên thuộc không gian `amq.`. Nếu cần dọn các exchange tự tạo của tổ chức, chỉ chọn danh sách đã có chủ sở hữu và được xác minh.

## 7. Auto-delete exchange không giống xóa thủ công

Khi khai báo với `autoDelete=true`, RabbitMQ có thể tự xóa exchange **sau khi binding cuối cùng mà exchange là nguồn được gỡ**. Cơ chế này đòi hỏi **đã từng tồn tại ít nhất một binding**; một exchange được tạo với `autoDelete=true` nhưng chưa từng được bind sẽ không tự biến mất chỉ vì không có consumer.

```mermaid
flowchart TD
    A["Declare autoDelete=true"] --> B{Đã từng có binding?}
    B -->|Chưa| C[Exchange tồn tại; chưa kích hoạt điều kiện tự xóa]
    B -->|Có| D[Binding còn tồn tại]
    D --> E{Binding cuối cùng đã được gỡ?}
    E -->|Chưa| D
    E -->|Rồi| F[RabbitMQ tự xóa exchange]
```

Với binding **exchange-to-exchange**, cần phân biệt exchange đóng vai trò **source** (có đường ra) và **destination** (nhận định tuyến từ một exchange khác). Điều kiện auto-delete xét các binding mà exchange là **source**; việc một exchange chỉ là destination không làm nó tự được giữ lại vô hạn bằng cơ chế auto-delete.

Không dùng `autoDelete` tùy tiện cho exchange làm bus sự kiện lâu dài: thay đổi topology, gỡ binding hoặc deploy theo nhiều đợt có thể làm exchange tự biến mất ngoài dự kiến. Với exchange nghiệp vụ dùng chung, cấu hình phổ biến là **durable=true, autoDelete=false**; exchange tạm thời mới nên có vòng đời riêng rõ ràng.

## 8. Quản lý exchange bằng Spring AMQP

Trong Spring AMQP, một cách quản lý topology dễ bảo trì là khai báo **Spring beans** đại diện cho exchange, queue và binding; `RabbitAdmin` có thể sử dụng các khai báo đó khi ứng dụng kết nối tới broker.

### 8.1. Khai báo exchange và binding bằng beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderExchangeConfiguration {
    @Bean
    TopicExchange ordersEvents() {
        // durable=true, autoDelete=false
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return new Queue("billing.events", true);
    }

    @Bean
    Binding billingBinding(Queue billingQueue, TopicExchange ordersEvents) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersEvents)
                .with("order.paid");
    }
}
```

Trong môi trường Spring Boot đã bật cấu hình Spring AMQP, `RabbitAdmin` có thể được tạo tự động tùy phiên bản và điều kiện auto-configuration. Khi quản lý nhiều `ConnectionFactory` hoặc nhiều broker, cần xác định **admin nào khai báo vào vhost/cluster nào** và tránh để nhiều admin vô tình dùng các khai báo không tương thích.

**Điểm cần nhớ:** Spring bean mô tả topology mong muốn, còn exchange thật tồn tại trên broker. Chỉ có bean trong application context **chưa đủ kết luận broker đã khai báo thành công**. Cần quan sát lỗi startup, quyền configure, `RabbitAdmin` và topology thực tế.

### 8.2. Khai báo và xóa tường minh với `AmqpAdmin`

Ví dụ một thành phần quản trị được gọi trong một quy trình bootstrap/maintenance phù hợp:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.TopicExchange;

public class ExchangeTopologyService {
    private final AmqpAdmin admin;

    public ExchangeTopologyService(AmqpAdmin admin) {
        this.admin = admin;
    }

    public void ensureOrdersExchange() {
        admin.declareExchange(new TopicExchange("orders.events", true, false));
    }

    public void deleteRetiredExchange() {
        // Chỉ gọi sau khi đã kiểm kê và xác nhận migration.
        admin.deleteExchange("orders.events.legacy");
    }
}
```

`AmqpAdmin.deleteExchange(name)` có thể xóa exchange **không xét còn được sử dụng hay không** theo triển khai RabbitMQ. Vì thế, mã ví dụ là một bước quản trị có kiểm soát, **không đặt trong logic xử lý từng HTTP request/message**. Nếu yêu cầu xóa có điều kiện `ifUnused=true`, sử dụng RabbitMQ Java client hoặc Management HTTP API phù hợp và kiểm tra lại kết quả.

### 8.3. Vòng đời khai báo tự động và rủi ro tái tạo exchange

RabbitAdmin thường khai báo topology đã cấu hình khi mở connection nếu tính năng automatic declaration hoạt động. RabbitMQ Java client cũng hỗ trợ **topology recovery** sau một số lỗi kết nối. Vì vậy, exchange bị xóa thủ công có thể **được tạo lại** nếu service vẫn chạy cấu hình khai báo exchange đó.

Để ngừng dùng exchange một cách bền vững, cần loại bỏ hoặc cập nhật định nghĩa trong **nguồn quản lý topology** và rollout các service liên quan, rồi mới xóa tài nguyên broker. Không dựa vào lệnh xóa một lần trong Management UI để thực hiện migration lâu dài.

## 9. Quy trình thay đổi hoặc xóa exchange an toàn

Trong môi trường production, việc xóa exchange có thể gây gián đoạn định tuyến cho nhiều dịch vụ. Dưới đây là quy trình có thể kiểm tra trước khi thực hiện:

1. **Xác định chủ sở hữu và phạm vi:** tên exchange chính xác, vhost, loại exchange, mọi publisher/consumer đang sử dụng và các cấu hình ở môi trường khác.
2. **Kiểm kê bindings:** danh sách queue hoặc exchange đích, routing keys, arguments, dead-letter/alternate-exchange liên quan và các quy tắc bảo mật. Không suy ra chỉ bằng số queue hiện có.
3. **Xem lưu lượng:** publish-in, publish-out, returned/unroutable message, queue depth, consumer ack rate; xác định có publisher chạy theo lịch không.
4. **Chuẩn bị thay thế:** nếu đổi tên hoặc type, tạo exchange mới và bindings chuẩn, cấu hình publisher mới, bảo đảm consumer có đường nhận message.
5. **Chuyển đổi theo giai đoạn:** kiểm tra publisher confirms và mandatory returns, quan sát backlog, tỷ lệ xử lý thành công; tính đến khoảng thời gian publisher cũ còn chạy.
6. **Dừng tham chiếu tới exchange cũ:** cập nhật cấu hình các ứng dụng, Spring bean/RabbitAdmin và các automation dùng topology cũ.
7. **Gỡ binding đã được duyệt**, kiểm tra exchange không còn được sử dụng, sau đó xóa có `ifUnused=true`; xác minh bằng passive declare trên channel mới hoặc Management API.
8. **Theo dõi sau triển khai:** các lỗi publish tới exchange không tồn tại, unroutable returns, DLQ, độ trễ consumer và metrics nghiệp vụ; giữ phương án phục hồi có kiểm soát.

Một thay đổi topology cần được triển khai giống thay đổi **API contract**: có phiên bản, chủ sở hữu và kế hoạch tương thích. Nếu muốn đổi exchange `orders.events` từ topic thành fanout, **đừng redeclare cùng tên với type mới trong lúc service cũ còn hoạt động**; tạo tên mới, cấu hình bindings tương ứng và chuyển dần.

### Trước và sau khi xóa

```mermaid
flowchart LR
    subgraph Before["Trước migration"]
      P1[Publisher cũ] --> X1["orders.events.v1 (topic)"]
      X1 --> Q1[Queue billing]
    end
    subgraph After["Sau migration"]
      P2[Publisher mới] --> X2["orders.events.v2 (fanout)"]
      X2 --> Q2[Queue billing]
    end
```

Sơ đồ là minh họa về **hai giai đoạn khác nhau**, không ngụ ý một queue mới luôn cần được tạo. Khi migration dùng cùng queue hiện có, có thể tạm thời bind queue vào cả exchange cũ và mới; phải xử lý **message trùng** và thứ tự sự kiện nếu một publisher gửi tới cả hai đường. Không tự động double-publish mà không thiết kế idempotency.

## 10. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| `404 NOT_FOUND` khi passive declare | Exchange chưa tồn tại hoặc sai tên/vhost | Kiểm tra vhost, topology; tạo channel mới sau khi channel kiểm tra bị đóng |
| `406 PRECONDITION_FAILED` khi active declare | Exchange đã tồn tại với `type`, durability, autoDelete hoặc arguments không tương thích | So sánh định nghĩa chuẩn; không tự động xóa để khắc phục |
| `ACCESS_REFUSED` khi declare/delete | User thiếu quyền phù hợp trong vhost | Kiểm tra RabbitMQ permissions và tài khoản ứng dụng/quản trị |
| Exchange tồn tại nhưng message không tới queue | Thiếu binding, routing key sai, exchange type không đúng hoặc queue không sẵn sàng | Xem bindings, mandatory returns, queue và consumer metrics |
| Publish tới exchange không tồn tại | Broker trả channel-level exception, không chỉ là `basic.return` | Tạo lại topology đúng chuẩn, mở channel mới và xử lý publish chưa rõ kết quả |
| `exchangeDelete(name, true)` không xóa | Exchange vẫn còn binding | Kiểm kê nguồn dùng, gỡ binding đã được phê duyệt rồi thử lại |
| Exchange tự biến mất | `autoDelete=true` và binding cuối đã được gỡ | Đổi chính sách vòng đời nếu cần exchange tồn tại lâu dài |
| Xóa xong exchange xuất hiện lại | RabbitAdmin hoặc topology recovery khai báo lại | Sửa nguồn cấu hình/recovery trước khi xóa lần cuối |
| Tạo lại exchange nhưng route vẫn sai | Bindings cũ đã bị gỡ khi xóa | Áp dụng lại topology đầy đủ; verify cả bindings |
| Có confirm nhưng không có delivery | Message không được route hoặc consumer chưa xử lý | Phân biệt publisher confirm, `basic.return`, queue depth và consumer ack |

### `basic.return` và publisher confirm giải quyết vấn đề khác nhau

- **Publisher confirm**: broker xác nhận xử lý publish ở cấp giao thức và các queue đích tương ứng; **không có nghĩa consumer đã xử lý xong**.
- **`basic.return` với `mandatory=true`**: cho publisher biết message **không được route tới queue** trong các trường hợp hỗ trợ, dù exchange tồn tại.
- **Lỗi publish tới exchange không tồn tại**: lỗi ở cấp **channel**, khác với message **unroutable** do exchange hợp lệ nhưng không có binding khớp.
- **Consumer ack**: xác nhận một delivery mà consumer đã xử lý theo hợp đồng của ứng dụng; không liên quan tới việc exchange được khai báo hoặc xóa.

Không dùng `exchangeDeclarePassive()` trên channel publisher chính để “đảm bảo an toàn trước từng message”: exchange có thể bị xóa sau khi kiểm tra (time-of-check/time-of-use), và nếu thiếu exchange, phép thử đóng channel đang dùng. Nên quản lý topology theo quy trình, theo dõi lỗi publish và có cơ chế khôi phục.

## 11. Quyền truy cập, độ tin cậy và vận hành cluster

### Quản trị quyền trong vhost

Ứng dụng khai báo, binding và xóa exchange cần có **quyền phù hợp** theo mô hình RabbitMQ user/vhost/permissions. Nên dùng tài khoản có phạm vi tối thiểu:

- **Ứng dụng publisher:** chỉ có quyền viết tới exchange cần thiết; không cần quyền xóa topology nếu topology được provision bởi quy trình riêng.
- **Ứng dụng consumer:** được phép đọc queue tương ứng, không nhất thiết được phép xóa exchange.
- **Bộ quản lý topology:** được cấp quyền configure cho những tên queue/exchange được quản lý và có kiểm soát quy trình thay đổi.
- **Người vận hành:** dùng role/Management API theo chính sách bảo mật, lưu vết hoạt động chỉnh sửa.

**Không dùng tài khoản quản trị rộng** cho mọi microservice chỉ để khởi tạo exchange thuận tiện. Với môi trường cần tách nhiệm vụ, triển khai topology bằng IaC hoặc một bootstrap job có quyền cấu hình, còn publisher/consumer chạy bằng tài khoản giới hạn hơn.

### Exchange durable khác với message durable

Để pipeline có độ tin cậy phù hợp, cần kết hợp:

1. Exchange/queue được khai báo đúng topology và bền vững khi cần.
2. Message có thuộc tính persistence theo mô hình sử dụng.
3. Queue type được chọn theo yêu cầu, ví dụ quorum queue để sử dụng replication phù hợp.
4. Publisher sử dụng confirms; xử lý trường hợp message **không định tuyến** bằng `mandatory`/returns khi cần.
5. Consumer ack sau khi xử lý và có idempotency, retry giới hạn, dead-letter.

Việc exchange tồn tại hoặc có `durable=true` **không thay thế** bất kỳ bước nào trong chuỗi trên. Khi làm việc với cluster, exchange topology là metadata được cluster quản lý, còn việc queue leader hoặc quorum có sẵn sàng hay không cần quan sát riêng.

### Không lạm dụng thao tác `NoWait`

RabbitMQ Java client có phiên bản khai báo/xóa **no-wait** cho phép gửi lệnh mà không chờ phản hồi từ broker. Những thao tác này có thể phù hợp với trường hợp tạo/xóa topology tần suất cao có thiết kế riêng, nhưng **khó biết thao tác thành công tức thì hay không**. Khi viết script quản trị, bài thực hành hoặc bootstrap cần kiểm soát, nên ưu tiên `exchangeDeclare`, `exchangeDeclarePassive` và `exchangeDelete` **có phản hồi**.

## 12. Bài thực hành có kiểm soát

Thực hiện trên RabbitMQ **development/test** với user có quyền và một vhost dành riêng; không thử xóa exchange nghiệp vụ production. Mỗi bước cần ghi lại tên exchange, thuộc tính, kết quả lệnh và trạng thái channel.

### Thực hành A: Khai báo và kiểm tra tồn tại

1. Mở connection đến vhost test và tạo channel thứ nhất.
2. Gọi `exchangeDeclare("lab.orders", BuiltinExchangeType.TOPIC, true, false, null)` hai lần với **cùng thông số**; ghi nhận cả hai lần thành công.
3. Dùng **channel thứ hai** gọi `exchangeDeclarePassive("lab.orders")`; xác minh thành công.
4. Dùng **channel thứ ba** kiểm tra `lab.nonexistent`; quan sát lỗi `404` và xác nhận channel thứ ba không còn dùng được.
5. Tạo channel mới rồi tiếp tục thao tác; xác minh connection ban đầu không bắt buộc phải đóng do lỗi 404 trên channel thử.

**Tiêu chí đạt:** phân biệt rõ active và passive declaration, hiểu vì sao lỗi giao thức có thể chỉ đóng channel và không tự tạo exchange.

### Thực hành B: Kiểm tra tính tương thích khai báo

Trên một **channel mới**, thử khai báo `lab.orders` thành `fanout` thay vì `topic`. Ghi nhận kết quả `406 PRECONDITION_FAILED` và channel bị đóng. Kiểm tra trong Management UI để thấy exchange `lab.orders` vẫn giữ **kiểu `topic` ban đầu**. Không xóa exchange nhằm che lỗi khai báo.

**Tiêu chí đạt:** giải thích được active declare là tạo **hoặc xác thực thuộc tính tương thích**, không phải API sửa type.

### Thực hành C: Xóa exchange còn binding

1. Tạo queue test `lab.orders.queue` và binding từ `lab.orders` với key `order.*`.
2. Mở **channel cleanup riêng**, gọi `exchangeDelete("lab.orders", true)`; quan sát thao tác không được xóa khi còn binding và kiểm tra channel sau lỗi.
3. Dùng channel mới gỡ binding **đã tạo trong bài tập**, ví dụ `queueUnbind("lab.orders.queue", "lab.orders", "order.*")`.
4. Gọi `exchangeDelete("lab.orders", true)` trên channel hợp lệ và kiểm tra exchange không còn tồn tại.
5. Kiểm tra queue `lab.orders.queue` **vẫn tồn tại** và hiểu rằng message cũ trong queue (nếu đã có) không tự bị xóa theo exchange.

**Tiêu chí đạt:** không nhầm thao tác xóa exchange với xóa queue; biết `ifUnused` giúp bảo vệ điều kiện tại broker nhưng không thay thế kiểm tra phụ thuộc ứng dụng.

### Thực hành D: Exchange tồn tại nhưng không có binding khớp

Tạo một exchange `lab.unroutable` kiểu direct, không tạo binding cho routing key `missing`. Bật `mandatory=true`, gửi một message và kiểm tra **returned message** cùng publisher confirm nếu đã bật. So sánh với publish tới tên exchange **không tồn tại**: trường hợp sau có thể gây lỗi channel thay vì một returned message bình thường.

**Tiêu chí đạt:** biết rằng passive declare thành công không đảm bảo có đường đi đến queue hoặc consumer.

## 13. Câu hỏi ôn tập

1. **Một exchange đã tồn tại, gọi active declare cùng tên/cùng type/cùng thuộc tính thì sao?** Vì sao đây là thao tác thường dùng khi ứng dụng startup?
2. **Passive declare trên exchange không tồn tại tác động đến connection và channel như thế nào?** Vì sao phải chọn channel riêng để kiểm tra?
3. **Exchange `orders.events` là topic, nhưng service khai báo thành direct.** Cách sửa an toàn là gì? Có nên tự động delete/redeclare không?
4. **Một exchange có năm binding và năm queue đích.** Điều gì xảy ra với bindings, queues và message đang chờ nếu exchange bị xóa thành công?
5. **Một exchange được khai báo auto-delete nhưng chưa từng có binding.** Nó có tự xóa vì không có người dùng không? Vì sao?
6. **Một ứng dụng đã nhận publisher confirm nhưng consumer chưa thấy message.** Nên kiểm tra thêm điều gì bên cạnh sự tồn tại của exchange?
7. **Vì sao `ifUnused=true` chưa đủ chứng minh xóa exchange là an toàn cho toàn bộ tổ chức?**
8. **Tại sao exchange có thể xuất hiện lại sau khi vừa xóa trong Management UI?** Cần kiểm tra cơ chế nào ở client và Spring AMQP?

**Gợi ý trả lời:** (1) thành công nếu cấu hình tương thích; (2) lỗi `404` đóng channel, tạo channel mới; (3) thống nhất contract hoặc versioned exchange migration; (4) binding bị gỡ, queue/message đã lưu còn; (5) auto-delete cần đã từng có binding; (6) routing key, bindings, mandatory returns, queue và consumer ack; (7) broker không biết phụ thuộc ngoài hệ thống/batch publisher; (8) RabbitAdmin auto-declare/topology recovery.

## 14. Ghi nhớ

**Active declare** tạo exchange nếu chưa có và xác nhận cấu hình tương thích nếu đã có. **Passive declare** chỉ kiểm tra sự tồn tại, nên dùng trên **channel riêng** vì thiếu exchange thường dẫn tới `404` và đóng channel. **Xóa exchange** gỡ định nghĩa cùng bindings nhưng không tự xóa queue hay message đã nằm trong queue; `ifUnused=true` giúp tránh xóa exchange đang có binding tại thời điểm thao tác.

Để quản lý RabbitMQ an toàn, hãy xem exchange là **hợp đồng định tuyến được nhiều ứng dụng dùng chung**: quản lý tên/vhost/type/flags rõ ràng, kiểm kê bindings, hạn chế quyền cấu hình, theo dõi publisher returns/confirms và thay đổi topology bằng migration có kiểm chứng. Không coi một lần gọi API thành công là bằng chứng toàn bộ luồng gửi nhận nghiệp vụ đã hoàn tất.

### Tài liệu tham khảo

- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): loại exchange, durability, auto-delete và tham số khai báo.
- [RabbitMQ – Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): active/passive declare, channel exceptions và topology recovery.
- [RabbitMQ – Java Client Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): chữ ký `exchangeDeclarePassive`, `exchangeDelete` và các overload.
- [RabbitMQ – Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference): GET/PUT/DELETE exchange, `if-unused` và bindings API.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `AmqpAdmin`, `RabbitAdmin`, khai báo topology bằng Spring beans.
