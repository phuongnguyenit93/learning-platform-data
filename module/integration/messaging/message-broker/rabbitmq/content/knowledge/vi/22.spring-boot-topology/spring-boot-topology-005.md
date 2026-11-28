# CachingConnectionFactory và cơ chế tái sử dụng connection, channel trong Spring Boot

Trong hệ thống nhắn tin bất đồng bộ sử dụng RabbitMQ, ứng dụng Spring Boot có thể gửi và nhận hàng nghìn message mà không phải mở một kết nối TCP mới cho từng lần gửi. Thành phần giúp quản lý việc này là **`CachingConnectionFactory`** của Spring AMQP: nó cho phép tái sử dụng kết nối (connection) và kênh AMQP (channel), giảm chi phí mở/đóng tài nguyên trên ứng dụng và broker.

Bài học thuộc chương **Spring Boot và topology**, tập trung vào sự khác biệt giữa connection và channel, cách `RabbitTemplate` và `@RabbitListener` sử dụng chúng, hai chế độ cache, các tham số giới hạn và cách chẩn đoán khi hệ thống chịu tải. Nội dung dùng Spring AMQP cho giao thức **AMQP 0-9-1**, không áp dụng trực tiếp cho cơ chế kết nối riêng của RabbitMQ Streams.

## 1. Mục tiêu

Sau bài này, bạn có thể:

- Mô tả vai trò của connection, channel và `CachingConnectionFactory` trong Spring Boot.
- Phân biệt `CacheMode.CHANNEL` với `CacheMode.CONNECTION`.
- Giải thích chính xác `channelCacheSize`, `channelCheckoutTimeout`, `connectionCacheSize` và `connectionLimit`.
- Cấu hình cache trong `application.yml` và dùng `RabbitTemplate`, `@RabbitListener` đúng vòng đời.
- Tạo topology bằng Spring AMQP và hiểu mối quan hệ với `RabbitAdmin`.
- Đọc thống kê cache, phát hiện channel churn, hết channel hoặc quá nhiều connection.
- Phân biệt tối ưu connection/channel với publisher confirms, consumer acknowledgements và phục hồi sau sự cố.

## 2. Connection, channel và connection factory

RabbitMQ sử dụng một **connection** cho một phiên TCP/AMQP giữa ứng dụng và broker. Trên connection có thể mở nhiều **channel**: mỗi channel là phiên logic để khai báo exchange/queue/binding, publish hoặc consume.

| Khái niệm | Vai trò | Sai lầm phổ biến |
| --- | --- | --- |
| **Connection** | Kết nối mạng, xác thực, heartbeat và phiên AMQP | Mở connection mới cho mỗi HTTP request hoặc message |
| **Channel** | Đơn vị thực hiện các thao tác AMQP trên connection | Dùng tùy tiện cùng một channel cho nhiều thread đồng thời |
| **Spring ConnectionFactory** | Giao diện cấp connection/channel cho Spring AMQP | Nhầm với `com.rabbitmq.client.ConnectionFactory` gốc |
| **CachingConnectionFactory** | Factory của Spring có cơ chế giữ channel/connection để dùng lại | Coi kích thước cache luôn là giới hạn channel cứng |

`org.springframework.amqp.rabbit.connection.ConnectionFactory` là abstraction của Spring; nó bọc các đối tượng từ RabbitMQ Java Client như `com.rabbitmq.client.Connection` và `com.rabbitmq.client.Channel`. Với chế độ mặc định `CacheMode.CHANNEL`, một connection proxy có thể được chia sẻ trong ứng dụng, còn các tác vụ sử dụng những channel riêng thích hợp.

`RabbitTemplate` được thiết kế để nhiều luồng ứng dụng có thể dùng; Spring sẽ quản lý tài nguyên cần thiết cho mỗi thao tác. Điều đó **không có nghĩa** một `Channel` thô của RabbitMQ Java Client an toàn khi nhiều thread cùng publish trên nó.

```mermaid
flowchart TB
    APP["Spring Boot application"] --> PUB["RabbitTemplate<br/>Publisher"]
    APP --> CON["@RabbitListener<br/>Consumers"]
    PUB --> CCF["CachingConnectionFactory<br/>CacheMode.CHANNEL"]
    CON --> CCF
    CCF --> TCP["Connection proxy<br/>AMQP/TCP"]
    TCP --> CH1["Channel A<br/>publish"]
    TCP --> CH2["Channel B<br/>consumer 1"]
    TCP --> CH3["Channel C<br/>consumer 2"]
    CH1 --> MQ["RabbitMQ broker"]
    CH2 --> MQ
    CH3 --> MQ
```

Sơ đồ trình bày trường hợp phổ biến. Một số cấu hình publisher có thể sử dụng connection riêng; khi đó dù đang ở mode CHANNEL, tổng số connection vật lý vẫn có thể lớn hơn một.

## 3. Channel được mượn và trả như thế nào?

Giả sử `OrderService` gọi `rabbitTemplate.convertAndSend(...)`:

1. `RabbitTemplate` yêu cầu connection factory cung cấp một channel.
2. Nếu có channel phù hợp đang rảnh trong cache, Spring tái sử dụng; nếu không, factory có thể tạo channel mới theo giới hạn cấu hình.
3. `RabbitTemplate` publish message qua channel đó.
4. Khi thao tác hoàn thành và các điều kiện liên quan đã thỏa mãn, Spring thực hiện **logical close** để trả channel.
5. Nếu channel vẫn hợp lệ và cache còn chỗ, factory giữ nó cho lần tiếp theo; nếu vượt kích thước cache, một channel dư có thể bị đóng vật lý.

```mermaid
sequenceDiagram
    participant A as OrderService
    participant T as RabbitTemplate
    participant F as CachingConnectionFactory
    participant B as RabbitMQ
    A->>T: convertAndSend(...)
    T->>F: Mượn channel
    alt Đã có channel rảnh
        F-->>T: Trả channel từ cache
    else Chưa có channel phù hợp
        F->>B: Mở channel trên connection
        F-->>T: Channel mới
    end
    T->>B: basic.publish(...)
    T->>F: Trả channel (logical close)
    Note over F: Giữ channel rảnh nếu còn hiệu lực và có chỗ
    A->>T: convertAndSend(...) tiếp theo
    T->>F: Mượn lại channel
```

**Điểm cần nhớ:** Với một channel proxy do `CachingConnectionFactory` cấp, `channel.close()` không nhất thiết đóng channel vật lý; thông thường nó báo Spring rằng channel không còn được sử dụng và có thể trả vào cache. Nếu bạn trực tiếp mượn channel rồi quên `close()`, hệ thống có thể giữ channel mãi và khi có giới hạn checkout sẽ làm các thread khác chờ.

Một channel bị RabbitMQ đóng vì lỗi giao thức, chẳng hạn `404 NOT_FOUND` hoặc `406 PRECONDITION_FAILED`, không phải tài nguyên khỏe mạnh để tái sử dụng. Cache không chữa được lỗi khai báo sai topology.

## 4. Hai chế độ cache

`CachingConnectionFactory` hỗ trợ hai `CacheMode`:

| Tiêu chí | `CacheMode.CHANNEL` | `CacheMode.CONNECTION` |
| --- | --- | --- |
| Connection | Một connection proxy dùng chung cho phần lớn hoạt động trong factory | Mỗi lần `createConnection()` có thể nhận một connection riêng hoặc lấy từ cache |
| Channel | Cache những channel rảnh trên connection | Cache channel theo từng connection |
| Thuộc tính chủ yếu | `channelCacheSize`, `channelCheckoutTimeout` | Thêm `connectionCacheSize`, `connectionLimit` |
| Khi phù hợp | Đa số ứng dụng Spring Boot dùng `RabbitTemplate`, `@RabbitListener` và `RabbitAdmin` | Nhu cầu dùng nhiều connection, chẳng hạn kết nối qua bộ cân bằng tải tới các broker khác nhau |
| Tự khai báo topology bằng `RabbitAdmin` | **Hỗ trợ** | **Không hỗ trợ** cơ chế auto-declare như trong mode CHANNEL |
| Chi phí vận hành | Thường đơn giản hơn | Cần theo dõi thêm số TCP connection, thread và tài nguyên broker |

**Khuyến nghị mặc định:** Sử dụng `CacheMode.CHANNEL` khi ứng dụng dựa vào Spring Boot auto-configuration và `RabbitAdmin` để khai báo topology từ các bean `Queue`, `Exchange`, `Binding`.

Trong `CacheMode.CONNECTION`, `connectionCacheSize` biểu thị số connection **đang rảnh** được giữ lại; nó **không tự đặt trần tổng số connection đang mở**. Nếu cần giới hạn số connection đang hoạt động, dùng `connectionLimit` phù hợp. Khi chạm giới hạn này, factory có thể đợi connection rảnh theo timeout đã cấu hình.

## 5. `channelCacheSize` không phải lúc nào cũng là giới hạn channel

Spring AMQP mặc định dùng `channelCacheSize=25` và `channelCheckoutTimeout=0`. Cần hiểu quan hệ giữa hai tham số này trước khi điều chỉnh.

### 5.1. Checkout timeout bằng 0: chỉ giới hạn số channel giữ lại

Khi `channelCheckoutTimeout=0`, `channelCacheSize` giới hạn số channel **rảnh được cache**, không phải số channel được sử dụng đồng thời. Ví dụ:

- Đặt `channelCacheSize=10`, `channelCheckoutTimeout=0`.
- 30 thao tác cần channel cùng lúc; factory có thể mở tới 30 channel nếu broker và tài nguyên cho phép.
- Khi trả channel, tối đa 10 channel rảnh phù hợp được giữ lại; những channel dư có thể đóng vật lý.
- Ở đợt tải tiếp theo, một số channel phải được tạo mới, làm tăng chi phí tạo/đóng channel.

Vì vậy cấu hình `channelCacheSize=10` **không bảo đảm** RabbitMQ chỉ quan sát 10 channel đang mở. Broker vẫn có thể áp dụng `channel_max` hoặc giới hạn tài nguyên riêng.

### 5.2. Checkout timeout lớn hơn 0: có giới hạn số channel

Khi đặt `channelCheckoutTimeout > 0`, `channelCacheSize` trở thành **giới hạn số channel được cấp trên mỗi connection**. Nếu đã dùng hết số channel đó, thread đến sau chờ đến khi một channel được trả hoặc hết thời gian chờ, lúc đó có thể ném `AmqpTimeoutException`.

- `channelCacheSize=10`, `channelCheckoutTimeout=2_000 ms`.
- 30 tác vụ đồng thời muốn mượn channel trên connection đó.
- Chỉ tối đa 10 channel được cấp theo giới hạn; các tác vụ khác phải chờ, hoặc gặp timeout sau 2 giây.

| Cấu hình | Tình huống 30 thao tác đồng thời | Đánh đổi |
| --- | --- | --- |
| `size=10`, `timeout=0` | Có thể mở hơn 10 channel; giữ tối đa 10 channel rảnh | Ít đợi, nhưng dễ tạo/đóng channel liên tục |
| `size=10`, `timeout=2s` | Tối đa 10 channel trên connection; tác vụ còn lại chờ | Giảm bùng nổ channel nhưng có thể tăng độ trễ |
| `size=40`, `timeout=2s` | Có chỗ cho nhiều tác vụ đồng thời hơn | Tiêu thụ tài nguyên broker/JVM lớn hơn |

Spring AMQP quản lý cache channel **transactional** và **non-transactional** riêng. Không nên ước lượng nhu cầu chỉ từ số thread HTTP; còn phải xem listener concurrency, yêu cầu transaction, request/reply và publisher confirms đang chờ.

## 6. Cấu hình Spring Boot qua `application.yml`

Khi thêm `spring-boot-starter-amqp`, Spring Boot thường tạo `CachingConnectionFactory`, `RabbitTemplate` và những thành phần listener phù hợp. Trong trường hợp thông thường, **đặt property** là đủ:

```yaml
spring:
  application:
    name: orders-service

  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    # Dùng SPRING_RABBITMQ_USERNAME/PASSWORD ở môi trường thực tế.

    cache:
      connection:
        mode: channel
      channel:
        size: 32
        checkout-timeout: 3s

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 6
        prefetch: 20
```

| Property | Ý nghĩa |
| --- | --- |
| `spring.rabbitmq.cache.connection.mode` | Chế độ `channel`/`connection`; giữ `channel` nếu dùng RabbitAdmin auto-declare |
| `spring.rabbitmq.cache.channel.size` | Số channel rảnh được giữ lại, hoặc số channel tối đa theo connection khi timeout > 0 |
| `spring.rabbitmq.cache.channel.checkout-timeout` | Thời gian chờ khi không có channel rảnh; `0s` không bật giới hạn channel bằng cache size |
| `spring.rabbitmq.publisher-confirm-type` | `correlated` để liên kết publisher confirm với các lần gửi |
| `spring.rabbitmq.publisher-returns` | Cho phép nhận callback cho message không được route |
| `spring.rabbitmq.template.mandatory` | Yêu cầu RabbitMQ trả message không route được |
| `spring.rabbitmq.listener.simple.concurrency` | Số consumer khởi điểm của simple listener container |
| `spring.rabbitmq.listener.simple.max-concurrency` | Số consumer tối đa khi container có nhu cầu scale |
| `spring.rabbitmq.listener.simple.prefetch` | Giới hạn số delivery chưa ack được cấp cho consumer |

Các giá trị cache 32, 3 giây, concurrency 2–6 chỉ để minh họa; cần hiệu chỉnh bằng số liệu. Đừng ghi password vào Git. Trên môi trường triển khai, có thể dùng `SPRING_RABBITMQ_USERNAME` và `SPRING_RABBITMQ_PASSWORD`.

**Phân biệt `acknowledge-mode: auto`:** Với **Spring AMQP listener container**, `AUTO` có nghĩa container tự ack **sau khi handler xử lý thành công** (và xử lý lỗi theo chính sách). Nó không giống ý nghĩa `autoAck=true` của RabbitMQ Java Client gốc.

## 7. Ví dụ tự chứa: topology, publisher và consumer

Một hệ thống đơn hàng có topic exchange `orders.events` và quorum queue `billing.orders`. Định nghĩa bằng Spring Bean để `RabbitAdmin` tự khai báo khi connection sẵn sàng.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopologyConfig {

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.orders")
                .quorum()
                .build();
    }

    @Bean
    Binding billingBinding(Queue billingQueue,
                           TopicExchange ordersExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersExchange)
                .with("orders.created");
    }
}
```

Ba bean trên là **định nghĩa topology**, không phải ba connection. Spring Boot hỗ trợ tạo bean `AmqpAdmin`/`RabbitAdmin` để khai báo chúng khi có kết nối; property `spring.rabbitmq.dynamic` ảnh hưởng tới việc tự tạo admin (mặc định bật khi thỏa điều kiện auto-configuration).

Nếu queue `billing.orders` đã tồn tại dưới dạng `classic`, việc khai báo lại thành `quorum` có thể gây `406 PRECONDITION_FAILED`. Cache không thể chuyển queue đã tồn tại sang kiểu mới; dùng vhost riêng để thực hành.

### 7.1. Publisher sử dụng `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                "orderId=" + orderId);
    }
}
```

`RabbitTemplate` dùng channel từ connection factory được Spring quản lý; không cần viết `new ConnectionFactory()`, `newConnection()` hoặc `createChannel()` trong mỗi lần publish. Payload ví dụ là chuỗi văn bản; trong hệ thống thực tế nên định nghĩa định dạng sự kiện và message converter nhất quán.

### 7.2. Consumer dùng `@RabbitListener`

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(queues = "billing.orders")
    public void onOrderCreated(String payload) {
        // Demo xử lý đồng bộ. Production cần transaction và idempotency.
        System.out.println("Billing received: " + payload);
    }
}
```

Listener container thường giữ channel trong suốt **vòng đời của consumer**, không mượn/trả sau từng message giống một thao tác publish ngắn hạn. Khi `concurrency=2`, hai consumer thường cần hai channel. Nếu listener được scale lên sáu consumer, nhu cầu channel tăng theo.

Vì vậy, khi đã bật checkout timeout, hãy tính cả channel dành cho **listener đang chạy** cộng với channel cho **publisher**, request/reply và những công việc AMQP khác. Không gọi `channel.close()` từ handler để đóng kênh do listener container sở hữu.

## 8. Cấu hình bằng Java khi không có Spring Boot auto-configuration

Khi dùng Spring Framework trực tiếp mà không dựa vào Spring Boot, có thể khai báo factory rõ ràng:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StandaloneRabbitConfig {

    @Bean
    CachingConnectionFactory connectionFactory() {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("localhost");
        factory.setPort(5672);
        factory.setUsername("app-user");
        factory.setPassword("replace-with-secret");
        factory.setChannelCacheSize(32);
        factory.setChannelCheckoutTimeout(3_000); // milliseconds
        return factory;
    }
}
```

Đây là **phương án thay thế**, không phải một cấu hình cần thêm vào Spring Boot đã có auto-configuration. Khi bạn cung cấp một bean `CachingConnectionFactory` tùy chỉnh trong Spring Boot, framework có thể không tạo factory mặc định và những property `spring.rabbitmq.*` sẽ không tự gắn vào factory theo cách cũ. Cần tự đảm bảo bảo mật, connection settings và vòng đời bean.

Đừng tạo một factory mới cho mỗi HTTP request hoặc mỗi message. Factory cần được quản lý như bean lâu dài của `ApplicationContext`.

## 9. Chọn kích thước cache dựa trên tải

Giả sử một service có:

- Hai listener, có thể tăng thành sáu consumer khi tải tăng.
- Mười hai request đồng thời cần publish.
- Một số publisher confirm đang chờ, khiến channel publish chưa thể tái sử dụng ngay.

Với `channelCacheSize=8`, `channelCheckoutTimeout=3s`, giới hạn channel trên connection dễ bị chạm, làm các request publish phải chờ hoặc timeout. Tăng kích thước cache giúp nếu nguyên nhân thực sự là thiếu channel; tuy nhiên channel vẫn tiêu thụ tài nguyên broker và JVM, nên không tăng vô hạn.

Quy trình điều chỉnh:

1. Đo số consumer, số tác vụ publish đồng thời, thời gian giữ channel và số publisher confirm chưa xong.
2. Xem checkout timeout có lớn hơn 0 hay không: `0` ảnh hưởng chủ yếu đến cache rảnh; `>0` ảnh hưởng cả số channel cấp được.
3. Quan sát số lần tạo/đóng channel trên RabbitMQ và độ trễ publish.
4. Tăng kích thước vừa đủ, sau đó đo lại latency, throughput, timeout và tài nguyên broker.
5. Nếu hiệu năng vẫn thấp, kiểm tra network, resource alarm, tốc độ handler, prefetch và routing; không quy mọi nút thắt cho channel cache.

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| Channel được tạo/đóng liên tục | Cache rảnh nhỏ hoặc channel lỗi | `channelCacheSize`, error logs, số publish đồng thời |
| `AmqpTimeoutException` khi mượn channel | Checkout timeout được bật, đã dùng hết channel theo limit | Listener concurrency, publisher confirms pending |
| Nhiều TCP connection | Dùng mode CONNECTION, publisher connection riêng hoặc nhiều replica | Cache mode, connection name, số instance |
| Broker báo quá nhiều channel | Tải song song lớn hoặc code tự mượn channel nhưng không trả | `channel_max`, code `createChannel()` thủ công |
| Sau restart listener chưa nhận message | Broker chưa sẵn sàng, recovery/topology chưa hoàn tất | Logs, `RabbitAdmin`, quyền user, vhost |

## 10. Quan sát cache lúc chạy

`CachingConnectionFactory#getCacheProperties()` cung cấp số liệu để tìm nguyên nhân channel churn. Ở mode CHANNEL, các thuộc tính thường gặp gồm:

| Key | Ý nghĩa |
| --- | --- |
| `cacheMode` | Chế độ cache hiện tại |
| `connectionName` | Tên connection để đối chiếu RabbitMQ Management UI |
| `localPort` | Cổng local của connection khi khả dụng |
| `channelCacheSize` | Kích thước cache đang cấu hình |
| `idleChannelsNotTx` | Số channel non-transactional rảnh |
| `idleChannelsTx` | Số channel transactional rảnh |
| `idleChannelsNotTxHighWater` | Mốc cao nhất số channel non-transactional từng rảnh |
| `idleChannelsTxHighWater` | Mốc cao nhất số channel transactional từng rảnh |

Ví dụ quan sát cache trong Spring Boot:

```java
import java.util.Properties;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class RabbitCacheInspector implements ApplicationRunner {
    private final CachingConnectionFactory connectionFactory;

    public RabbitCacheInspector(CachingConnectionFactory connectionFactory) {
        this.connectionFactory = connectionFactory;
    }

    @Override
    public void run(ApplicationArguments args) {
        Properties cache = connectionFactory.getCacheProperties();
        System.out.println("RabbitMQ channel cache: " + cache);
    }
}
```

Ví dụ in trạng thái lúc startup; nó không phản ánh toàn bộ tải cao điểm. Trong production, thu thập metrics theo chu kỳ bằng công cụ giám sát và đối chiếu với trang **Connections**, **Channels** của RabbitMQ Management UI. Khi dùng nhiều factory, hãy đặt tên connection giúp phân biệt.

Không kết luận thiếu channel chỉ vì `idleChannelsNotTx=0`: có thể ứng dụng chưa từng cần tạo channel, hoặc toàn bộ channel đang bận. Cần nhìn đồng thời số channel đang hoạt động, tần suất mở/đóng và lỗi checkout.

## 11. Publisher confirms và consumer acknowledgements

Cache chỉ tối ưu **việc sử dụng connection/channel**. Nó không bảo đảm message được xử lý đúng một lần, không thay publisher confirms hoặc consumer acknowledgements.

### 11.1. Publisher confirms và returns

Với `publisher-confirm-type: correlated`, Spring AMQP bọc channel bằng cơ chế nhận confirm và tương quan với các lần publish. Channel còn **outstanding confirm** không được tái sử dụng tùy tiện trước khi kết quả được xử lý. Vì vậy tải publisher với confirm pending có thể làm mức sử dụng channel cao hơn số thao tác publish đang chạy tức thời.

Nếu bật `publisher-returns: true` và `template.mandatory: true`, ứng dụng có thể nhận thông điệp không route được vào queue nào. **Publisher confirm** báo broker xác nhận publish theo semantics của nó; không tự chứng minh rằng message đã tới queue đích mà ứng dụng mong đợi.

Với dữ liệu quan trọng, kết hợp outbox, retry có kiểm soát và idempotency. Mất kết nối giữa lúc gửi và lúc nhận confirm có thể khiến producer không chắc broker đã lưu message hay chưa.

### 11.2. Consumer ack

`@RabbitListener` với `acknowledge-mode: auto` được container ack sau khi phương thức xử lý thành công. Nếu connection đứt trước khi ack được ghi nhận, broker có thể redeliver message. Các tác vụ thay đổi trạng thái nghiệp vụ nên idempotent theo `eventId` hoặc một khóa bền vững.

Consumer channel thường được listener container giữ lâu theo consumer lifecycle. Nếu muốn manual ack, cấu hình `AcknowledgeMode.MANUAL` và ack/nack trên đúng channel, đúng delivery tag của lần giao hiện tại.

### 11.3. Khi nào tách connection producer và consumer?

Khi RabbitMQ gặp memory/disk alarm, broker có thể block connection để hạn chế publish. Nếu cùng connection được dùng cho producer và consumer, việc block có thể ảnh hưởng hoạt động của consumer. Spring AMQP hỗ trợ cách dùng **publisher connection riêng**, ví dụ qua `RabbitTemplate.setUsePublisherConnection(true)` trong các phiên bản hỗ trợ.

Cần cân nhắc riêng nếu producer tham gia chung transaction/channel với consumer. Tách connection là lựa chọn dựa trên mục tiêu vận hành và kết quả đo đạc, không phải cấu hình bắt buộc cho mọi ứng dụng.

## 12. Khôi phục kết nối, topology và lỗi không thể cache sửa

Spring AMQP có cơ chế phục hồi riêng khi broker mất kết nối. `CachingConnectionFactory` và listener container quản lý việc thiết lập lại connection/channel; `RabbitAdmin` có thể khai báo lại các topology bean phù hợp khi kết nối trở lại.

Java Client gốc cũng có **automatic recovery**, nhưng Spring AMQP thông thường **vô hiệu hóa tính năng này ở native client** để tránh hai tầng recovery cạnh tranh. Không tự bật lại native `setAutomaticRecoveryEnabled(true)` trong Spring Boot chỉ vì cho rằng hai cơ chế đồng thời sẽ an toàn hơn.

Với mode `CHANNEL`, `RabbitAdmin` hỗ trợ khai báo lại các `Queue`, `Exchange`, `Binding` được đăng ký làm bean khi connection được tái lập. Cơ chế tự khai báo này không được hỗ trợ tương tự trong mode `CONNECTION`.

Những lỗi vẫn cần khắc phục thực sự:

- `404 NOT_FOUND`: queue/exchange không tồn tại, sai tên hoặc sai vhost.
- `406 PRECONDITION_FAILED`: tài nguyên đã tồn tại với thuộc tính không tương thích; cần điều chỉnh topology/migration.
- `403 ACCESS_REFUSED`: tài khoản không đủ quyền thao tác.
- Message publish lúc kết nối lỗi hoặc confirm bị mất: phải xử lý trạng thái không chắc chắn, retry và idempotency.

Tăng cache size không chữa được một queue khai báo sai kiểu, không bổ sung quyền vhost và cũng không làm broker nhận lại message chưa từng tới nơi.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Giải pháp |
| --- | --- | --- |
| Coi `channelCacheSize=5` luôn nghĩa chỉ có 5 channel | Với timeout 0 vẫn có thể mở nhiều hơn 5 | Đọc cả `channelCheckoutTimeout` |
| Bật timeout với cache nhỏ hơn nhu cầu đồng thời | Thao tác chờ, `AmqpTimeoutException` | Tính cả listener, publisher và confirm pending |
| Chọn `CacheMode.CONNECTION` nhưng dựa vào `RabbitAdmin` auto-declare | Topology không được khai báo như mong đợi | Giữ `CHANNEL` hoặc thay cách bootstrap |
| Tạo factory cho mỗi request | Mất toàn bộ lợi ích reuse | Dùng singleton bean |
| Quên đóng channel lấy trực tiếp | Channel bị giữ, có thể cạn khi bật limit | Dùng `finally`/try-with-resources cho channel proxy |
| Chia sẻ native `Channel` giữa nhiều publisher thread | Rủi ro lỗi giao thức hoặc trạng thái bất nhất | Dùng `RabbitTemplate` hoặc channel riêng |
| Cho rằng cache bảo đảm exactly-once | Vẫn có thể lost confirm, redelivery | Confirms, ack, retry, outbox, idempotency |
| Xóa queue để hết `406` | Có thể mất message | Điều tra sai lệch và migration có kiểm soát |

## 14. Bài thực hành: quan sát việc tái sử dụng channel

**Chuẩn bị:** RabbitMQ test tại `localhost:5672`, Spring Boot với `spring-boot-starter-amqp`, tài khoản có quyền trong một vhost test và RabbitMQ Management UI để quan sát. Dùng tên queue thử nghiệm, không thao tác gây lỗi với queue production.

### Phần A — Quan sát chế độ CHANNEL

1. Chạy Spring Boot với mode `channel`, cache size mặc định hoặc đặt `size: 25`, `checkout-timeout: 0s`.
2. Khai báo topology theo phần 7; kiểm tra exchange, queue, binding có xuất hiện trên Management UI.
3. Gửi khoảng 100 sự kiện qua `OrderPublisher.publishCreated(...)`.
4. Theo dõi số connection/channel và số lần tạo channel. Giải thích vì sao 100 lượt publish không đồng nghĩa 100 TCP connection.

### Phần B — Kích thước cache có và không có timeout

1. Gửi message bằng nhiều thread đồng thời, ghi nhận số channel và độ trễ.
2. Đặt `size: 2`, `checkout-timeout: 0s`, kiểm tra channel đang mở có thể vượt quá 2 nhưng cache rảnh vẫn nhỏ.
3. Đổi thành `size: 2`, `checkout-timeout: 2s`; tăng tải và quan sát độ trễ hoặc `AmqpTimeoutException` nếu số channel đang bị giữ vượt quá mức cấp phát.
4. Tăng size dần dựa trên số consumer/publisher, đo lại throughput, độ trễ và tài nguyên broker.

### Phần C — Listener concurrency và recovery

1. Bật `@RabbitListener` với hai consumer; theo dõi channel được giữ khi consumer hoạt động.
2. Tăng concurrency nếu có backlog đủ lớn, quan sát tác động đến channel usage.
3. Trên **vhost test**, khảo sát mode `CONNECTION` và quan sát số TCP connection; giải thích vì sao không dựa vào auto-declare của `RabbitAdmin` trong mode này.
4. Restart broker test, kiểm tra connection và listener có phục hồi; xác minh message chưa ack có thể bị giao lại.

**Tiêu chí đạt:** Bạn phân biệt được connection với channel, chứng minh `channelCacheSize` không là hard limit khi timeout 0, mô tả vì sao listener giữ channel lâu và hiểu cách cache liên quan đến RabbitAdmin/recovery.

## 15. Câu hỏi tự kiểm tra

1. Vì sao tạo một TCP connection cho mỗi lần `convertAndSend(...)` là không hiệu quả?
2. Tại sao một ứng dụng có thể có ít connection nhưng nhiều channel?
3. `channelCacheSize=10` và `checkout-timeout=0` có chặn publisher thứ 11 lấy channel không?
4. Khi `channelCheckoutTimeout=2s` và không có channel rảnh, ứng dụng có thể gặp lỗi gì?
5. Vì sao số consumer trong `@RabbitListener` ảnh hưởng phép tính capacity của channel?
6. `connectionCacheSize` trong mode CONNECTION có phải giới hạn tổng connection không?
7. Tại sao Spring Boot dựa vào `RabbitAdmin` nên giữ mode CHANNEL?
8. Sau lỗi `406 PRECONDITION_FAILED`, tăng cache size có giải quyết được không?
9. Khác biệt giữa publisher confirms, consumer ack và channel cache là gì?
10. Cần quan sát những metrics nào khi broker có channel churn?

## Tài liệu tham khảo

- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, hai cache mode, cache size/timeout, thống kê và publisher connection.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): tên property cấu hình connection và channel cache.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin` và automatic declaration cho topology.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, confirms/returns và vòng đời channel.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): kết nối lại, tự khai báo topology và phục hồi listener.

**Ghi nhớ:** `CachingConnectionFactory` giúp Spring Boot **tái sử dụng connection và channel**, giảm chi phí tạo tài nguyên. Trong mode `CHANNEL` và timeout bằng 0, `channelCacheSize` là số channel rảnh tối đa được giữ lại, không phải giới hạn số channel đang dùng. Hãy điều chỉnh theo tải thực, giữ topology nhất quán và dùng confirms, acknowledgements cùng idempotency để bảo vệ dữ liệu.
