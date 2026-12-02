# Exchange-to-exchange binding và chuỗi định tuyến

Trong RabbitMQ, một publisher thường gửi message đến **exchange**, exchange sử dụng **binding** và **routing key** để chọn **queue**, rồi consumer nhận và xử lý bất đồng bộ. Khi hệ thống có nhiều miền nghiệp vụ, ta có thể muốn đưa một message qua nhiều tầng định tuyến mà không bắt publisher biết tên mọi queue đích. **Exchange-to-exchange binding (E2E binding)** đáp ứng nhu cầu này: một exchange có thể trở thành đích định tuyến của exchange khác.

Bài học thuộc chương **Exchange** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, gắn với việc xây dựng hệ thống messaging bằng RabbitMQ và Java/Spring AMQP. Trọng tâm là **hướng của binding, cách mỗi exchange tiếp tục áp dụng luật routing, vòng đi của message, giới hạn của mô hình và cách chẩn đoán**. Các cơ chế tin cậy như publisher confirm, consumer acknowledgement, retry, dead-letter và quorum queue vẫn có vai trò riêng; nối thêm exchange không tự đem lại các bảo đảm đó.

Sau bài này, bạn có thể:

- Phân biệt `exchange → queue` với `exchange → exchange` và đọc đúng hướng `source`/`destination`.
- Dự đoán queue nào nhận được message sau nhiều bước định tuyến với `direct`, `topic` và `fanout` exchange.
- Khai báo topology E2E bằng RabbitMQ Java Client hoặc Spring AMQP.
- Giải thích giới hạn về routing key, virtual host, protocol, cluster, lỗi publish và duplicate delivery.
- Kiểm tra topology đang chạy, xác định chặng routing sai và triển khai thay đổi an toàn.

## 1. Tư duy nền tảng: exchange là bộ định tuyến, không phải kho chứa

Với AMQP 0-9-1, publisher gửi `basic.publish` tới một exchange cụ thể, cùng routing key, properties và body. Exchange quyết định các đích theo **loại exchange** và những **binding** hiện có. Queue mới là tài nguyên nhận message để lưu/giao cho consumer.

### Binding thông thường và E2E binding

| Khía cạnh | Exchange-to-queue (E2Q) | Exchange-to-exchange (E2E) |
| --- | --- | --- |
| Đích của binding | Một queue | Một exchange khác |
| Hệ quả khi binding khớp | Message được route đến queue | Message tiếp tục được định tuyến qua exchange đích |
| Có lưu message tại đích ngay lập tức? | Queue xử lý lưu/giao theo loại queue | Không; exchange đích tiếp tục áp dụng các binding của nó |
| Cách dùng | Gắn queue xử lý nghiệp vụ vào exchange | Phân lớp định tuyến, chia miền nghiệp vụ, đưa cùng luồng vào nhiều nhánh |
| Phụ thuộc vào | Loại source exchange, routing key, binding arguments | Loại source exchange tại chặng này, rồi các luật của destination exchange ở chặng sau |

`Exchange-to-exchange binding` là **khả năng mở rộng của RabbitMQ cho AMQP 0-9-1**. Không nên mặc định mọi broker AMQP 0-9-1 khác hoặc mọi giao thức RabbitMQ đều hỗ trợ cùng API và ngữ nghĩa. Với RabbitMQ Java Client, thao tác này thường dùng `exchangeBind`; không phải thao tác `queueBind`.

Sơ đồ tối giản:

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish: routing key"| S["Source exchange"]
    S -->|"E2E binding khớp"| D["Destination exchange"]
    D -->|"E2Q binding khớp"| Q["Queue"]
    Q --> C["Consumer"]
```

**Điểm mấu chốt:** publisher vẫn gửi vào **source exchange**. Binding chỉ chỉ ra khả năng chuyển tiếp qua **destination exchange**; nó không tạo connection mới, không có consumer ẩn và không lưu một bản message tại mỗi exchange trung gian.

### E2E binding có hướng

Giả sử tạo liên kết:

```text
source exchange      = events.ingress
destination exchange = orders.domain
binding key          = orders.*
```

Điều này nghĩa là: khi message được publish vào `events.ingress` và **luật của `events.ingress`** cho rằng binding `orders.*` khớp, RabbitMQ chuyển tiếp để `orders.domain` xử lý định tuyến tiếp. Nó **không tự tạo** một liên kết ngược từ `orders.domain` về `events.ingress`.

Trong Java Client, thứ tự tham số cần chú ý:

```java
channel.exchangeBind(
        "orders.domain",   // destination: exchange nhận route tiếp
        "events.ingress",  // source: exchange mà message đi vào
        "orders.*"         // binding key diễn giải bởi source exchange
);
```

Tên `destination` xuất hiện **trước** `source` trong lời gọi trên. Đảo hai giá trị có thể tạo graph định tuyến sai ngay cả khi cả hai exchange đều tồn tại và method trả về thành công.

## 2. Mỗi chặng sử dụng luật của source exchange tại chặng đó

Một chuỗi E2E có thể bao gồm nhiều loại exchange. Ở **mỗi cạnh**, exchange đang xử lý message áp dụng thuật toán định tuyến của chính nó để quyết định binding nào khớp. Sau đó exchange đích áp dụng các binding **của nó** ở chặng tiếp theo.

| Loại exchange đang làm source | Cách chọn binding ở chặng đó | Ví dụ |
| --- | --- | --- |
| `direct` | Routing key trùng chính xác binding key | `orders.created` chỉ khớp `orders.created` |
| `topic` | So khớp từ theo dấu chấm; `*` là một từ, `#` là 0 hoặc nhiều từ | `orders.*` khớp `orders.created`; `orders.#` khớp `orders.created.eu` |
| `fanout` | Chuyển tới tất cả đích được bind, không xét routing key | Mọi binding ra khỏi fanout đều được xét |
| `headers` | Dùng các điều kiện trên application headers và binding arguments | Kiểu kiểm tra được quyết định bởi header bindings, không chỉ routing key |

**Routing key ban đầu vẫn được dùng khi message đi qua các E2E binding.** Một E2E binding không sửa routing key từ `orders.created` thành `billing.created` và cũng không đổi body, headers hay schema. Nếu cần chuẩn hóa/biến đổi message hoặc đổi routing key, phải thiết kế một thành phần xử lý và **republish** có kiểm soát hoặc cơ chế được hỗ trợ khác cho mục tiêu đó.

### Ví dụ hai tầng: `topic` rồi `direct`

1. Publisher gửi `routingKey=orders.created` tới `events.ingress` (topic).
2. `events.ingress` có E2E binding `orders.*` tới `orders.domain` (topic). Vì `orders.created` gồm hai từ, binding khớp.
3. `orders.domain` có E2E binding `orders.created` tới `billing.dispatch` (direct), nên message đi tiếp.
4. `billing.dispatch` có queue binding `orders.created` đến `billing.order-created`, nên message tới queue.
5. Consumer xử lý message và xác nhận acknowledgement theo chế độ đã thiết kế.

Ngược lại, `routingKey=orders.cancelled` có thể đi qua chặng 2 nhưng không đi qua chặng 3 nếu chỉ có binding `orders.created`. Exchange trung gian không “bỏ qua” luật routing chỉ vì chặng trước đã cho phép message vào.

## 3. Thiết kế một topology có chuỗi và nhiều nhánh

Giả sử Order Service phát các event nghiệp vụ; Billing Service chỉ nhận `orders.created`, còn Audit Service cần tất cả event miền đơn hàng. Topology có bốn exchange và hai queue:

```mermaid
flowchart LR
    P["Order Service / Publisher"] -->|"publish orders.created"| IN["events.ingress<br/>topic"]
    IN -->|"E2E: orders.*"| DOM["orders.domain<br/>topic"]
    DOM -->|"E2E: orders.created"| BILL["billing.dispatch<br/>direct"]
    DOM -->|"E2E: orders.#"| AUD["audit.dispatch<br/>fanout"]
    BILL -->|"E2Q: orders.created"| BQ["billing.order-created<br/>queue"]
    AUD -->|"E2Q: mọi routing key"| AQ["audit.orders<br/>queue"]
    BQ --> BC["Billing consumer"]
    AQ --> AC["Audit consumer"]
```

Đọc đường đi trong sơ đồ từ **trái sang phải**:

| Message publish vào `events.ingress` | Qua `orders.domain`? | Vào `billing.order-created`? | Vào `audit.orders`? | Lý do |
| --- | --- | --- | --- | --- |
| `orders.created` | Có | Có | Có | Khớp `orders.*`, `orders.created` và `orders.#` |
| `orders.cancelled` | Có | Không | Có | Khớp `orders.*` và `orders.#`, nhưng khác `orders.created` |
| `orders.created.eu` | Không | Không | Không | `orders.*` chỉ khớp đúng một từ sau `orders` |
| `payments.completed` | Không | Không | Không | Không khớp binding từ source `events.ingress` |

Kết quả trên **giả định chỉ có các binding đã vẽ**. Nếu thêm binding queue trực tiếp trên `events.ingress`, hoặc E2E binding khác, tập queue nhận message có thể rộng hơn. Khi chẩn đoán cần xem **toàn bộ graph**, không chỉ một đường được thiết kế trên giấy.

### Fanout ở cuối chuỗi

`audit.dispatch` là fanout exchange. Khi `orders.domain` chuyển message tới nó, mọi queue được bind vào `audit.dispatch` đều là đích hợp lệ; `audit.dispatch` không yêu cầu message có routing key cụ thể. Tuy nhiên, **để tới được fanout exchange, message vẫn phải khớp binding `orders.#` ở `orders.domain`**. Không nên suy rằng một fanout exchange ở cuối đồ thị sẽ nhận mọi message publish vào source ban đầu.

### Một message đi nhiều nhánh có tạo nhiều lần xử lý?

Khi cùng một publish được route tới **hai queue khác nhau**, hai consumer group có thể xử lý **hai bản delivery độc lập**; đây là cách fan-out hữu ích trong kiến trúc sự kiện. Cơ chế routing của RabbitMQ có xử lý các đường vòng/đường trùng trong graph nhằm tránh loop định tuyến vô hạn, nhưng điều đó **không phải bảo đảm exactly-once nghiệp vụ**. Publisher retry sau khi mất confirm hoặc consumer bị mất ACK vẫn có thể khiến cùng event được nhận/xử lý lại. Vì vậy, mỗi consumer cần chiến lược **idempotency** theo event ID.

## 4. Khai báo E2E binding bằng RabbitMQ Java Client

Ví dụ Java dưới đây tạo topology ở phần trước. Các exchange và queue đều được khai báo `durable` để cấu hình tồn tại qua lần khởi động lại broker theo các quy tắc tương ứng; message demo dùng `deliveryMode(2)`. Việc này **không thay thế** publisher confirms, quyền truy cập và cơ chế dữ liệu của queue.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class ExchangeChainDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Thay host, vhost, credentials và TLS theo môi trường.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // 1. Khai báo exchange/queue trước khi tạo bindings.
            channel.exchangeDeclare(
                    "events.ingress", BuiltinExchangeType.TOPIC, true);
            channel.exchangeDeclare(
                    "orders.domain", BuiltinExchangeType.TOPIC, true);
            channel.exchangeDeclare(
                    "billing.dispatch", BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    "audit.dispatch", BuiltinExchangeType.FANOUT, true);

            channel.queueDeclare(
                    "billing.order-created", true, false, false, null);
            channel.queueDeclare(
                    "audit.orders", true, false, false, null);

            // 2. Binding E2E: (destination, source, bindingKey).
            channel.exchangeBind(
                    "orders.domain", "events.ingress", "orders.*");
            channel.exchangeBind(
                    "billing.dispatch", "orders.domain", "orders.created");
            channel.exchangeBind(
                    "audit.dispatch", "orders.domain", "orders.#");

            // 3. Binding E2Q: (queue, sourceExchange, bindingKey).
            channel.queueBind(
                    "billing.order-created", "billing.dispatch", "orders.created");
            channel.queueBind(
                    "audit.orders", "audit.dispatch", "");

            // 4. Publisher vẫn gửi vào exchange nguồn.
            byte[] body = "{\"eventId\":\"evt-1001\","
                    .concat("\"orderId\":\"O-1001\"}")
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId("evt-1001")
                    .build();

            channel.confirmSelect();
            channel.basicPublish(
                    "events.ingress", "orders.created", false, properties, body);
            channel.waitForConfirmsOrDie(5000L);
        }
    }
}
```

Để chạy, cần RabbitMQ Java Client trong dependencies, RabbitMQ chạy tại địa chỉ phù hợp và tài khoản có quyền khai báo/publish trên vhost. Đây là **ví dụ tập trung vào graph định tuyến**, dùng `mandatory=false` để mã ngắn gọn. Với đường publish production cần phát hiện message không route đến queue nào, hãy dùng `mandatory=true` và **return listener/callback** tương ứng, xử lý đồng thời publisher confirms và các trường hợp kết quả không chắc chắn.

Trong RabbitMQ Java Client, hai lời gọi không được nhầm:

```java
// Đưa message từ source exchange sang destination exchange:
channel.exchangeBind("orders.domain", "events.ingress", "orders.*");

// Đưa message từ source exchange vào queue:
channel.queueBind("billing.order-created",
                  "billing.dispatch", "orders.created");
```

Nếu cần gỡ một E2E binding cụ thể, thao tác đối ứng là:

```java
channel.exchangeUnbind("orders.domain", "events.ingress", "orders.*");
```

**Không tự động xóa exchange hoặc queue khi muốn bỏ một cạnh trong graph.** Hãy đánh giá cả những publisher/consumer khác đang sử dụng các tài nguyên đó. Thay đổi binding trên hệ thống có traffic có thể tạo giai đoạn chuyển tiếp mà hai tập luật routing khác nhau cùng được quan sát; nếu cần chuyển đổi không mất event, phải thiết kế kế hoạch triển khai/đối soát rõ ràng.

## 5. Cấu hình cùng topology trong Spring AMQP

Spring AMQP có `Exchange`, `Queue`, `Binding` và `RabbitAdmin` để khai báo topology. Một `Binding` có thể chỉ đích là **queue** hoặc **exchange**. Khi muốn biểu diễn E2E một cách tường minh và dễ kiểm tra, có thể tạo `Binding` với `DestinationType.EXCHANGE`.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExchangeChainConfiguration {
    @Bean
    TopicExchange ingressExchange() {
        return new TopicExchange("events.ingress", true, false);
    }

    @Bean
    TopicExchange ordersDomainExchange() {
        return new TopicExchange("orders.domain", true, false);
    }

    @Bean
    DirectExchange billingDispatchExchange() {
        return new DirectExchange("billing.dispatch", true, false);
    }

    @Bean
    FanoutExchange auditDispatchExchange() {
        return new FanoutExchange("audit.dispatch", true, false);
    }

    @Bean
    Queue billingOrderCreatedQueue() {
        return new Queue("billing.order-created", true);
    }

    @Bean
    Queue auditOrdersQueue() {
        return new Queue("audit.orders", true);
    }

    @Bean
    Binding ingressToOrders() {
        return new Binding("orders.domain", Binding.DestinationType.EXCHANGE,
                "events.ingress", "orders.*", null);
    }

    @Bean
    Binding ordersToBilling() {
        return new Binding("billing.dispatch", Binding.DestinationType.EXCHANGE,
                "orders.domain", "orders.created", null);
    }

    @Bean
    Binding ordersToAudit() {
        return new Binding("audit.dispatch", Binding.DestinationType.EXCHANGE,
                "orders.domain", "orders.#", null);
    }

    @Bean
    Binding billingQueueBinding() {
        return new Binding("billing.order-created", Binding.DestinationType.QUEUE,
                "billing.dispatch", "orders.created", null);
    }

    @Bean
    Binding auditQueueBinding() {
        return new Binding("audit.orders", Binding.DestinationType.QUEUE,
                "audit.dispatch", "", null);
    }
}
```

Với `RabbitAdmin` và cơ chế tự khai báo được thiết lập phù hợp, các bean này có thể được sử dụng để khai báo tài nguyên trên RabbitMQ. Cần thống nhất ai chịu trách nhiệm quản lý topology: **deployment/infrastructure**, một service sở hữu contract, hay nhiều service cùng khai báo. Nếu các service khai báo cùng tên exchange nhưng khác loại hoặc thuộc tính `durable`, broker có thể đóng channel với lỗi `406 PRECONDITION_FAILED`.

Publisher có thể tiếp tục dùng:

```java
rabbitTemplate.convertAndSend(
        "events.ingress", "orders.created", orderCreatedJson);
```

Tuy nhiên, `convertAndSend` phụ thuộc **message converter** đã cấu hình; cần bảo đảm body, `contentType`, `contentEncoding` và schema thống nhất với consumer. Đoạn code không phải bằng chứng message đã được consumer xử lý. Đối với Spring AMQP production, cấu hình **correlated publisher confirms**, **returns khi mandatory**, listener acknowledgement, error handler và retry/DLX theo yêu cầu nghiệp vụ.

## 6. Message nào được nhận confirm và ACK?

Thêm các exchange trung gian **không thay đổi bản chất** của các tín hiệu tin cậy trong AMQP 0-9-1.

| Sự kiện | Ai phát tín hiệu? | Ý nghĩa | Không chứng minh |
| --- | --- | --- | --- |
| `basic.return` khi `mandatory=true` | Broker → publisher | Message không được route tới queue nào theo điều kiện mandatory | Consumer đã/đang xử lý |
| Publisher confirm `basic.ack` / `basic.nack` | Broker → publisher channel | Kết quả broker xử lý publish theo cơ chế confirm | Nghiệp vụ ở từng consumer đã commit |
| Consumer `basic.ack` | Consumer → broker channel | Delivery tương ứng được consumer xác nhận hoàn tất | Mọi side effect bên ngoài đã commit nếu ứng dụng ACK sớm |
| Consumer `basic.nack` / `basic.reject` | Consumer → broker channel | Consumer từ chối delivery, với chính sách requeue hoặc dead-letter | Message được retry thành công vô hạn hoặc DLQ tồn tại nếu chưa cấu hình |

Nếu một message được route tới **hai queue**, hai consumer có vòng đời delivery và ACK riêng. Một queue xử lý thành công không khiến message của queue kia tự động ACK. Message chưa ACK khi connection consumer bị mất có thể được giao lại; publisher thiếu confirm cũng có thể gửi lại cùng event. Hãy phát `eventId` ổn định, làm consumer **idempotent**, và phân biệt retry transport với retry nghiệp vụ.

### Không có queue đích dù nhiều exchange trung gian

Xét `orders.created` đi qua ba exchange nhưng **binding cuối từ `billing.dispatch` đến queue bị gỡ**, và không có queue nào khác nhận message. Dù có nhiều E2E hop khớp, kết quả cuối cùng vẫn **không có queue đích**. Đây là lý do cần xem toàn graph khi debug.

Với `mandatory=true`, broker có thể trả message bằng `basic.return` nếu không route được đến queue. **Publisher confirm đơn lẻ không chứng minh message đã vào queue có consumer**, đặc biệt khi ứng dụng không xử lý `basic.return`. Không nên xem “publish method không ném exception” là cam kết dữ liệu đã được xử lý.

## 7. Khác gì với alternate exchange, DLX và liên thông broker?

Các cơ chế đều có chữ “exchange” nhưng giải quyết **những tình huống khác nhau**.

| Cơ chế | Khi nào được áp dụng | Dùng để làm gì? |
| --- | --- | --- |
| **E2E binding** | Trong bước định tuyến thông thường khi binding giữa hai exchange khớp | Phân tầng và chia nhánh luồng event |
| **Alternate exchange (AE)** | Khi exchange có cấu hình AE và message không được route theo các binding hiện có | Xử lý message không tìm thấy đích theo chính sách định tuyến dự phòng |
| **Dead-letter exchange (DLX)** | Khi message bị dead-letter từ một queue do reject, TTL, giới hạn hoặc điều kiện tương ứng | Chuyển message lỗi/hết hạn theo tuyến xử lý khác |
| **Federation / Shovel** | Theo cấu hình liên thông giữa các RabbitMQ broker | Di chuyển/chuyển tiếp message qua ranh giới broker hoặc môi trường |
| **Quorum queue replication** | Tại tầng queue khi message cần được sao chép và đồng thuận giữa các thành viên | Chịu lỗi node cho dữ liệu queue trong điều kiện còn quorum |

**E2E binding không phải alternate exchange.** Trong topology ở phần 3, `orders.cancelled` đến `audit.orders` là kết quả binding bình thường. Nếu không có đường nào đến queue, muốn tạo fallback rõ ràng cần xem cơ chế alternate exchange phù hợp; không thể mong RabbitMQ tự chọn một exchange dự phòng chỉ vì graph E2E có nhiều tầng.

**E2E binding không phải DLX.** Dead-letter bắt đầu từ trạng thái của **message trong queue**, ví dụ consumer reject với `requeue=false` và queue được cấu hình dead-letter. E2E thường xảy ra **trước khi queue giao message**, trong giai đoạn routing một lần publish.

**E2E binding không chuyển message xuyên vhost hoặc broker độc lập.** Source exchange, destination exchange và các queue liên quan trong một binding phải thuộc phạm vi **cùng virtual host**; nếu cần luồng qua broker/cluster khác, đánh giá Federation, Shovel hoặc một service cầu nối có quyền rõ ràng. Khi một RabbitMQ cluster có nhiều node, E2E là **topology logic** được broker chia sẻ theo kiến trúc cluster, nhưng không sao chép dữ liệu từng queue như quorum queue.

## 8. Giới hạn và rủi ro khi xâu chuỗi quá nhiều exchange

### 8.1. Phức tạp khi quan sát đường đi

Khi graph có nhiều tầng, một publish có thể đi tới nhiều queue theo nhiều nhánh khác nhau. Có thể khó trả lời “vì sao queue này nhận message” nếu chỉ nhìn binding trực tiếp với queue. Nên duy trì **sơ đồ graph** hoặc định nghĩa topology kiểm soát bằng code và kiểm tra thay đổi trong CI. Không mặc định consumer có thể truy ngược toàn bộ lịch sử exchange trung gian chỉ từ delivery metadata.

### 8.2. Hiệu năng và độ trễ

Routing qua nhiều binding/exchange yêu cầu thêm các bước so khớp và quản lý graph. Chi phí thực tế phụ thuộc loại exchange, số binding, topology, plugin và tải của node; không có quy tắc cố định rằng “thêm một exchange làm chậm đúng một khoảng thời gian”. Đo **publish rate, queue ingress, CPU, memory, network, resource alarms** và latency ở môi trường đại diện. Đừng dùng E2E để thay thế back-pressure, prefetch hay giới hạn backlog.

### 8.3. Vòng lặp và đường trùng

RabbitMQ có xử lý định tuyến để các graph E2E có chu trình không tạo vòng lặp vô hạn cho **một lần routing**. Dù vậy, **không chủ đích xây graph vòng**: khó chẩn đoán, dễ gây hiểu nhầm quyền sở hữu topology và tăng rủi ro thay đổi binding. Một topology có nhiều đường hội tụ cũng cần được kiểm thử để hiểu đúng kết quả route; không dựa vào điều đó để thay thế deduplication nghiệp vụ.

Một publisher khác gửi lại event hoặc một consumer xử lý message rồi **republish** thì đó là lần publish mới, hoàn toàn có thể tạo message trùng hoặc vòng lặp **ở cấp ứng dụng**. Tránh dùng E2E “chống lặp” cho các vòng lặp do service tự phát message.

### 8.4. Giới hạn của loại exchange

Binding key `orders.*` chỉ mang ý nghĩa wildcard khi **source là topic exchange**. Nếu thay source sang direct, dấu `*` không còn tác dụng wildcard; direct so khớp giá trị nguyên văn. Nếu source là fanout, binding key không lọc message. Nếu sử dụng plugin exchange đặc biệt, phải kiểm tra ngữ nghĩa binding và khả năng tương thích trước khi nâng cấp RabbitMQ/OTP.

### 8.5. Bảo mật và cách ly

Exchange và binding không tự tạo ranh giới phân quyền giữa các consumer. Một message được E2E route sang queue khác có thể khiến **thêm một nhóm dịch vụ nhận được dữ liệu**. Cần rà soát quyền `configure`/`write`/`read` trên tài nguyên, vhost, chủ sở hữu message, quyền Management API và loại dữ liệu trong body/headers. Không nhúng token, mật khẩu hay dữ liệu cá nhân vào routing key hoặc tên exchange/queue.

### 8.6. Tính bền của topology không đồng nghĩa tính bền message

Khai báo `durable exchange` và `durable queue` giúp tài nguyên tồn tại qua broker restart theo semantics của RabbitMQ. Message cần `persistent`, publisher confirms và loại queue/chính sách lưu trữ phù hợp với yêu cầu mất mát chấp nhận được. Nếu là quorum queue, khả năng phục vụ phụ thuộc **đa số thành viên**; thêm E2E hop **không** tăng số replica của queue.

Đồng thời, việc tạo/sửa binding không giống một giao dịch nguyên tử bao phủ đồng thời mọi publisher và consumer trong toàn cluster. Trong thời gian rollout, message có thể được publish trước hoặc sau khi một cạnh thay đổi. Nếu cần bảo đảm không thất lạc trong migration, thiết kế rollout theo giai đoạn, theo dõi return/confirm và đối soát bằng event ID.

## 9. Cách kiểm tra và chẩn đoán graph trên RabbitMQ

Khi phát hiện queue không nhận message dù publisher báo đã publish, hãy kiểm tra từng chặng **từ exchange nguồn tới queue đích**.

```bash
# Xem exchange trong virtual host "/" và các loại exchange.
rabbitmqctl list_exchanges -p / name type durable

# Xem tất cả binding: cần phân biệt destination_kind=exchange hay queue.
rabbitmqctl list_bindings -p / source_name source_kind destination_name destination_kind routing_key

# Xem queue và backlog / consumer.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Kiểm tra node/cluster khi sự cố xảy ra cùng lúc với failover.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Tên cột có thể khác theo release; dùng tài liệu lệnh của **phiên bản đang chạy** nếu có lỗi tham số. Khi có RabbitMQ Management plugin, giao diện/HTTP API có thể hỗ trợ xem exchange và binding, nhưng cần quyền phù hợp và không nên phát tán body message thật vào log/ticket.

Một runbook thực dụng:

1. **Xác minh publisher:** tên exchange, vhost, routing key, message properties và kết quả confirm/return. Kiểm tra producer có đang publish vào default exchange tên rỗng `""` thay vì `events.ingress` không.
2. **Xác minh source exchange:** tồn tại đúng tên, đúng loại (`topic`/`direct`/`fanout`), đúng quyền, và có E2E binding **đi ra** cần thiết.
3. **Kiểm tra từng cạnh:** ghi `source_name`, `destination_name`, `destination_kind`, `routing_key`/arguments. Với topic, kiểm tra số từ của routing key và pattern `*`, `#`.
4. **Kiểm tra destination exchange:** có binding tới chặng tiếp theo hoặc queue hay không. Làm lại tới khi gặp queue cuối; dừng ở exchange trung gian chưa đủ.
5. **Kiểm tra queue:** `messages_ready`, `messages_unacknowledged`, consumer, quyền và loại queue. Message có thể đã đến nhưng consumer xử lý/ACK rất nhanh nên queue depth hiện tại bằng 0.
6. **Kiểm tra lỗi và sự cố:** `404 NOT_FOUND` nếu tài nguyên không tồn tại; `406 PRECONDITION_FAILED` nếu khai báo lại exchange/queue không tương đương; sự cố connection, quorum hoặc flow control.
7. **Thử message có kiểm soát:** phát event có `eventId` duy nhất trên staging hoặc queue thử nghiệm, xác minh từng nhánh, sau đó kiểm tra confirm, return và hành vi consumer.

### Bảng tìm nguyên nhân nhanh

| Triệu chứng | Nguyên nhân đáng nghi | Điều cần kiểm tra |
| --- | --- | --- |
| Java tạo binding thành công nhưng message đi ngược hướng mong đợi | Đảo `destination` và `source` trong `exchangeBind` | Xem thứ tự tham số và bản ghi `list_bindings` |
| `orders.created.eu` không tới `orders.domain` | Source topic có binding `orders.*` | Cần `orders.#` nếu hợp đồng thực sự cho phép nhiều cấp |
| Message đi tới Audit mà không vào Billing | Binding `orders.created` ở `orders.domain` không khớp hoặc thiếu | Kiểm tra E2E từ domain tới billing và E2Q tới queue |
| Publisher confirm thành công nhưng không queue nào nhận | Message không được route, hoặc chỉ đi qua exchange trung gian rồi dừng | Dùng mandatory/return, rà soát graph tới queue |
| Không thấy message tại queue dù consumer có hoạt động | Consumer đã nhận và ACK ngay hoặc message đi nhánh khác | Xem deliver/ack rate, listener log an toàn, binding |
| Sau deploy gặp `PRECONDITION_FAILED` | Cấu hình cùng tên exchange nhưng khác type/durable/arguments | Thống nhất topology và kế hoạch migration |
| Message trùng ở consumer | Publish retry, redelivery trước ACK hoặc ứng dụng republish | Event ID ổn định, idempotent consumer, kiểm tra retry |
| Sau chuyển node, consumer không nhận | Connection, quyền, vhost, topology hoặc queue availability | Kiểm tra client reconnect, cluster và quorum của queue |

## 10. Thiết kế vận hành: điều nên làm và không nên làm

| Mục tiêu | Cách dùng E2E hợp lý | Tránh nhầm |
| --- | --- | --- |
| Tách publisher khỏi nhiều domain queue | Publisher phát vào exchange ingress, mỗi domain exchange sở hữu tầng định tuyến tiếp | Publisher không cần biết queue đích, nhưng vẫn cần hợp đồng event |
| Thêm Audit consumer | Thêm nhánh tới audit exchange và queue với quyền phù hợp | Không đưa dữ liệu nhạy cảm sang Audit chỉ vì dễ thêm binding |
| Chia event theo topic | Dùng topic pattern rõ ràng ở source exchange | `orders.*` khác `orders.#`; không thay đổi routing key theo từng hop |
| Tăng độ tin cậy | Dùng confirm, durable topology, persistent message, quorum khi phù hợp, ACK và idempotency | Thêm exchange trung gian không làm queue có replica |
| Retry xử lý thất bại | Phân loại lỗi, ACK/NACK, DLX/retry có giới hạn | E2E không tự tạo delay/retry và không biến message poison thành hợp lệ |
| Chuyển sự kiện giữa broker khác nhau | Dùng Federation/Shovel hoặc service bridge được thiết kế | E2E binding là định tuyến trong cùng vhost, không phải liên kết WAN |

### Kế hoạch triển khai một thay đổi E2E

**Ví dụ:** hệ thống hiện publish `orders.created` vào `events.ingress` và có một queue tiêu thụ trực tiếp. Nay muốn thêm `orders.domain` và `billing.dispatch`:

1. Khai báo trước exchange và queue đích với loại, durable, quyền và owner rõ ràng.
2. Tạo các E2Q binding cuối, rồi E2E binding từ downstream về phía upstream theo thứ tự dễ kiểm soát.
3. Dùng message thử nghiệm để xác minh mọi nhánh trong môi trường staging, bao gồm cả key **không được phép route**.
4. Khi triển khai production, theo dõi publisher confirms, returns, queue depth, consumer ack rate, resource alarms và độ trễ.
5. Nếu chuyển từ queue cũ sang queue mới, xác định thời điểm ngừng nhận ở queue cũ và cách xử lý backlog. Không xóa queue/binding cũ tùy tiện khi còn message hoặc publisher/consumer đang dùng.
6. Chuẩn bị rollback: xác định những cạnh được thêm mới và thứ tự gỡ; dùng `exchangeUnbind` cho cạnh tương ứng nếu phù hợp, không xóa tài nguyên chung không thuộc quyền sở hữu.

Việc bật song song hai đường routing có thể dẫn đến **hai nhóm queue cùng nhận event**, điều đó có thể đúng hoặc sai tùy nghiệp vụ. Nếu cả hai nhóm consumer ghi cùng một giao dịch, phải giải quyết quyền sở hữu và chống trùng trước khi phát traffic song song.

## 11. Tình huống thực hành

**Tình huống A — Trật tự tham số:** developer gọi `exchangeBind("events.ingress", "orders.domain", "orders.*")`, trong khi publisher chỉ gửi `orders.created` vào `events.ingress`. Tại sao message không đi tới `orders.domain` như thiết kế? Hãy chỉ ra cạnh vừa được tạo và cách sửa.

**Tình huống B — Wildcard topic:** `events.ingress` có E2E binding `orders.*` tới `orders.domain`. Publisher gửi lần lượt `orders.created`, `orders.created.eu` và `orders`. Message nào khớp? Nếu đổi binding thành `orders.#` thì điều gì thay đổi và có rủi ro mở rộng phạm vi dữ liệu không?

**Tình huống C — Chuỗi route dừng ở cuối:** publisher nhận confirm nhưng không có queue nhận message. `events.ingress → orders.domain → billing.dispatch` đều có binding khớp, song `billing.dispatch` không có E2Q binding. Cần kiểm tra và bổ sung ở đâu? Khi bật `mandatory`, publisher nên xử lý tín hiệu gì?

**Tình huống D — Nhiều consumer:** một event đi đến `billing.order-created` và `audit.orders`. Billing đã ACK nhưng Audit chưa ACK thì trạng thái hai delivery có độc lập không? Nếu Audit mất connection, tại sao nó có thể nhận lại message?

**Tình huống E — Cluster:** thêm node RabbitMQ để tăng khả năng chịu lỗi nhưng queue cuối là classic queue chỉ lưu trên một node. Vì sao graph E2E vẫn có thể tồn tại trong khi queue không sẵn sàng khi node đó hỏng? Thay đổi nào thực sự liên quan replication?

**Tình huống F — Thay đổi topology:** một nhóm thêm E2E binding từ exchange nhận toàn bộ event sang queue audit có quyền truy cập rộng. Những kiểm tra dữ liệu, quyền, log, lưu trữ và chính sách xóa nào cần làm trước khi chấp nhận thay đổi?

## 12. Câu hỏi tự kiểm tra

1. E2E binding khác E2Q binding ở điểm nào? Tại sao exchange trung gian không được coi là một queue?
2. Trong `exchangeBind(destination, source, routingKey)`, tham số nào là nơi message sẽ được route tiếp?
3. Ở mỗi chặng, exchange nào quyết định binding key có khớp không? Một E2E binding có thay đổi routing key của message không?
4. Vì sao `orders.*` không khớp `orders.created.eu` nhưng `orders.#` có thể khớp?
5. Nếu source là fanout exchange, binding key còn tác dụng lọc theo routing key không?
6. Vì sao publisher confirm thành công chưa đủ chứng minh có queue/consumer đã xử lý message?
7. E2E, alternate exchange, DLX và Federation giải quyết bốn bài toán khác nhau như thế nào?
8. Khi có vòng trong exchange graph, tại sao vẫn cần chống duplicate delivery ở cấp consumer?
9. Khi một queue cuối là quorum queue, E2E binding có thay thế yêu cầu đa số thành viên quorum không?
10. Một thay đổi binding giữa các nhóm trong cluster có thể ảnh hưởng đến dữ liệu nhạy cảm và quyền truy cập ra sao?

## 13. Ghi nhớ

**Exchange-to-exchange binding tạo cạnh có hướng từ source exchange tới destination exchange; mỗi chặng tiếp tục áp dụng quy tắc routing của exchange đang làm source với routing key gốc.** Nhờ đó, RabbitMQ có thể tổ chức các luồng sự kiện qua nhiều tầng mà publisher không biết tất cả queue đích. Đổi lại, cần quản lý graph, wildcard, quyền và phiên bản topology cẩn thận. Các E2E hop không lưu message, không tự biến đổi payload, không gửi xuyên virtual host/broker khác và không thay thế publisher confirms, consumer acknowledgements, retry/dead-letter, quorum queue hay idempotent processing. Hãy kiểm tra toàn bộ đường từ `basic.publish` tới queue cuối và đo hành vi thực tế trước khi đưa topology vào vận hành.
