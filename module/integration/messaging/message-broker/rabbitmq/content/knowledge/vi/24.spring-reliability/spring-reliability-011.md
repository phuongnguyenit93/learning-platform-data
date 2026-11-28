# Phục hồi kết nối do Spring quản lý và tránh chồng cơ chế recovery

> **Chương:** Độ tin cậy trong Spring  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, Spring AMQP/Spring Boot, `CachingConnectionFactory`, `RabbitAdmin`, `@RabbitListener` và RabbitMQ Java client.

## 1. Tại sao cần hiểu cơ chế phục hồi kết nối?

Một ứng dụng xử lý đơn hàng gửi sự kiện `order.created` tới RabbitMQ rồi nhận thông điệp qua `@RabbitListener`. Khi broker khởi động lại hoặc mạng giữa ứng dụng và broker gián đoạn trong 20 giây, kết nối TCP và channel cũ không còn dùng được. Ứng dụng cần:

1. Phát hiện kết nối/channel đã mất hiệu lực.
2. Thiết lập kết nối và channel hợp lệ khi broker hoạt động trở lại.
3. Đăng ký lại consumer để tiếp tục đọc queue.
4. Khôi phục các exchange, queue, binding **do ứng dụng sở hữu**, khi chúng thực sự đã biến mất và được phép khai báo lại.
5. Xác định số phận các message đã gửi hoặc đã nhận ngay trước sự cố.

Spring AMQP đã có cơ chế phục hồi riêng. RabbitMQ Java client cũng có `automaticRecoveryEnabled` và `topologyRecoveryEnabled`. Nếu bật song song cả hai mà không hiểu quyền sở hữu, hai cơ chế sẽ cùng xử lý một kết nối cũ theo cách không đồng bộ, gây khó chẩn đoán và làm tăng thời gian khôi phục.

**Mục tiêu học tập:**

- Giải thích trách nhiệm riêng của `CachingConnectionFactory`, listener container, `RabbitAdmin` và RabbitMQ Java client.
- Trình bày vì sao Spring thường **tắt automatic recovery của Java client** và khi nào cần tạo connection factory riêng.
- Cấu hình hợp lý `recoveryInterval` hoặc `recoveryBackOff` mà không nhầm với message retry.
- Hiểu topology nào được `RabbitAdmin` khai báo lại và giới hạn của auto-delete/exclusive queue.
- Viết ví dụ Java/Spring Boot, kiểm tra consumer restart, publisher confirm, redelivery và idempotency.
- Phân biệt sự cố tạm thời (mạng, broker restart) với lỗi cấu hình không thể giải quyết bằng reconnect.

## 2. Bốn tầng dễ bị gọi chung là “recovery”

| Tầng | Thành phần quản lý | Khôi phục điều gì? | Không tự bảo đảm điều gì? |
| --- | --- | --- | --- |
| Kết nối và channel | `CachingConnectionFactory` của Spring AMQP | Tạo/nhận connection mới và channel hợp lệ khi tiếp tục hoạt động | Không phát lại chắc chắn message đã publish ở thời điểm mất kết nối |
| Vòng đời consumer | `SimpleMessageListenerContainer` hoặc `DirectMessageListenerContainer` | Tạo lại consumer, đăng ký `basic.consume`, tiếp tục lắng nghe queue | Không quyết định nghiệp vụ đã hoàn tất khi ACK bị mất |
| Topology | `RabbitAdmin` | Khai báo queue/exchange/binding được cấu hình cho admin khi có connection mới | Không tự tạo lại **mọi** queue từng tồn tại hoặc phục hồi message đã mất |
| RabbitMQ Java client thuần | `com.rabbitmq.client.ConnectionFactory` với automatic recovery | Theo dõi/reconnect connection, channel và có thể topology/consumer theo cache riêng của client | Không biết đầy đủ vòng đời listener/Spring bean |

Ngoài bốn tầng trên còn có **message retry**, **publisher confirm**, **consumer acknowledgement**, **dead-letter/requeue** và **quorum queue replication**. Chúng có mục tiêu khác nhau và phải được lựa chọn riêng.

```mermaid
flowchart LR
    A["Ứng dụng Spring Boot"] --> B["RabbitTemplate / @RabbitListener"]
    B --> C["CachingConnectionFactory"]
    B --> D["Listener container"]
    E["RabbitAdmin"] -->|"ConnectionListener"| C
    C --> F["RabbitMQ Java client"]
    D --> C
    F --> G[("RabbitMQ broker")]

    G -. "TCP bị ngắt" .-> F
    C -. "Connection/channel mới" .-> F
    D -. "Restart consumer" .-> G
    E -. "Khai báo lại topology phù hợp" .-> G
```

**Nguyên tắc:** Nếu ứng dụng dùng `RabbitTemplate`, `@RabbitListener` và `RabbitAdmin`, hãy để **Spring** chịu trách nhiệm phục hồi connection/consumer/topology. Java client chỉ thực hiện những thao tác AMQP mà Spring yêu cầu trên kết nối mới.

## 3. Chuỗi sự kiện khi broker rớt rồi hoạt động lại

Giả sử container đang consume `orders.created.queue` và `CachingConnectionFactory` sử dụng chế độ cache channel mặc định:

```text
T0: Spring mở connection C1, channel CH1, đăng ký consumer.
T1: Broker mất kết nối; C1/CH1 không dùng được.
T2: Consumer nhận shutdown/error; container hủy consumer đang lỗi.
T3: SimpleMessageListenerContainer chờ recovery interval/backoff.
T4: Container thử tạo consumer -> mượn connection/channel từ Spring.
    Nếu broker chưa sẵn sàng, thử lại theo cấu hình container.
T5: Broker sẵn sàng -> Spring tạo connection C2, channel mới.
T6: ConnectionListener của RabbitAdmin có thể khai báo lại
    các Declarable bean phù hợp trên C2.
T7: Container thực hiện basic.consume trở lại.
T8: RabbitMQ tiếp tục giao message tồn tại trong queue và
    có thể redeliver delivery chưa ack trước khi mất kết nối.
```

Một số điểm cần hiểu chính xác:

- `CachingConnectionFactory` cung cấp connection proxy và quản lý cache channel. Nó **không phải hàng đợi ngoài broker** để lưu những message mà publisher muốn gửi trong lúc broker mất kết nối.
- Với listener container, các lần thử khôi phục consumer tạo ra **cơ hội tái kết nối**. Với publisher `RabbitTemplate`, một lần `convertAndSend` trong lúc mất kết nối vẫn có thể ném `AmqpConnectException` hoặc lỗi channel.
- Một connection mới có thể đã được thiết lập trước khi consumer hoạt động lại, vì consumer còn phụ thuộc vào queue, quyền, số lượng consumer, cấu hình `prefetch` và trạng thái broker.
- `RabbitAdmin` khai báo topology theo cơ chế lắng nghe connection; khai báo lại không có nghĩa broker xóa rồi tạo mới một durable queue đã tồn tại.
- `RabbitMQ Management UI` có thể hiển thị connection/channel mới và consumer tag mới sau recovery. Đây là hành vi bình thường; đừng dựa vào consumer tag cũ như một ID bất biến.

## 4. Tránh hai hệ thống automatic recovery trên cùng kết nối

### 4.1. Java client tự làm những gì?

RabbitMQ Java client từ phiên bản 4.0.0 bật `automaticRecoveryEnabled` theo mặc định khi dùng trực tiếp. Khi network mất, nó có thể:

1. Kết nối lại broker.
2. Khôi phục channel, listener, QoS, confirm/transaction mode.
3. Nếu topology recovery được bật, khai báo lại exchange, queue, binding và đăng ký consumer mà client đã ghi nhớ.

Cơ chế này phù hợp khi bạn viết **Java client thuần** và tự quản lý `com.rabbitmq.client.Connection`, `Channel`, `basicConsume` cùng vòng đời của chúng.

### 4.2. Vì sao Spring không dựa vào nó?

Spring AMQP có riêng:

- `CachingConnectionFactory` xử lý connection/channel;
- listener container giám sát và tái tạo consumer;
- `RabbitAdmin` quyết định khai báo lại hạ tầng thông qua Spring bean và cấu hình admin.

Tài liệu Spring AMQP khuyến nghị tắt `amqp-client` automatic recovery khi dùng Spring. Với connection factory do Spring khởi tạo thông thường, **Spring đặt `automaticRecoveryEnabled=false`**. Điều này tránh tình trạng Java client giữ connection đang chờ phục hồi theo timer trong khi Spring muốn thiết lập connection mới ngay.

Hệ quả thường gặp khi cố bật lại client recovery là những lỗi như `AutoRecoverConnectionNotCurrentlyOpenException` dù broker đã có thể nhận kết nối. Spring và Java client còn có thể nhìn thấy thời điểm connection hồi phục khác nhau, tạo thêm lần đóng/mở channel và khó giải thích kết quả khi failover qua node khác.

**Không bật `automaticRecoveryEnabled=true` chỉ để sửa lỗi mất kết nối trong Spring Boot.** Nếu ứng dụng chỉ inject `RabbitTemplate`/`@RabbitListener`, cấu hình mặc định của Spring thường đã đủ cho tầng reconnect.

### 4.3. Khi phải tự tạo `CachingConnectionFactory`

Nếu có lý do hợp lệ để cung cấp **low-level client factory** riêng cho Spring, hãy tắt client recovery **trước khi** đưa nó vào `CachingConnectionFactory`:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualRabbitConnectionConfig {
    @Bean
    CachingConnectionFactory connectionFactory() {
        com.rabbitmq.client.ConnectionFactory client =
                new com.rabbitmq.client.ConnectionFactory();

        client.setHost("localhost");
        client.setPort(5672);
        client.setUsername("guest"); // Chỉ dùng cục bộ
        client.setPassword("guest"); // Chỉ dùng cục bộ
        client.setRequestedHeartbeat(30);

        client.setAutomaticRecoveryEnabled(false);
        client.setTopologyRecoveryEnabled(false);

        return new CachingConnectionFactory(client);
    }
}
```

Đây là **phương án thay thế** auto-configuration, không cần thêm vào dự án nếu Spring Boot đã tạo connection factory giúp bạn. Một bean `ConnectionFactory` tùy chỉnh có thể làm Spring Boot lùi khỏi một số auto-configuration và **không tự nhận** toàn bộ giá trị `spring.rabbitmq.*` như trước; phải tự cung cấp địa chỉ, credentials, TLS, timeout, metrics, publisher confirms và cấu hình liên quan theo nhu cầu thực tế.

Nếu cùng một hệ thống còn có mã sử dụng **Java client trực tiếp**, hãy tạo **low-level connection factory và connection riêng** cho phần đó, chịu trách nhiệm recovery của nó một cách độc lập. Đừng lấy channel/connection do Spring cache để đăng ký consumer thuần tồn tại lâu dài, rồi mong Java client hoặc Spring tự hiểu hết vòng đời consumer này.

## 5. Cấu hình Spring Boot tối thiểu cho khả năng phục hồi

Với Spring Boot sử dụng starter RabbitMQ AMQP 0-9-1 đúng phiên bản, thông thường **không cần viết một reconnect loop bằng tay**. Ví dụ cấu hình:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
    connection-timeout: 5s
    requested-heartbeat: 30s

    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 2
        prefetch: 10
        # Chỉ bật khi chủ động chấp nhận queue được tạo sau lúc ứng dụng start:
        # missing-queues-fatal: false

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Một vài ý nghĩa khác nhau:

| Cấu hình | Đo đạc/quyết định | Không nên nhầm với |
| --- | --- | --- |
| `connection-timeout` | Giới hạn thời gian **một lần thiết lập TCP connection** | Khoảng chờ giữa các lần recovery |
| `requested-heartbeat` | Heartbeat được **thương lượng** với broker để phát hiện peer không còn phản hồi | Consumer retry hoặc thời gian publish thành công |
| `listener.simple.concurrency` | Số consumer đồng thời | Số lần Spring thử reconnect |
| `listener.simple.prefetch` | Số delivery chưa ACK có thể nằm trên consumer | Giới hạn số message broker còn lưu |
| `publisher-confirm-type: correlated` | Cho phép theo dõi broker confirm từng lần publish | Consumer ACK hoặc chắc chắn DB commit |
| `publisher-returns` + `mandatory` | Phát hiện message publish không route được đến queue | Mất kết nối khi chưa publish được |

Các giá trị trên chỉ là **mốc thực hành**, cần chọn theo độ trễ, tải, cơ chế cân bằng kết nối và giới hạn hệ thống. Không nên giảm heartbeat quá thấp hoặc đặt nhiều vòng retry cùng khoảng rất ngắn khiến hàng trăm instance cùng reconnect dồn dập sau một sự cố.

**Dependency:** Spring Boot 3.x/4.0/4.1 thường dùng `spring-boot-starter-amqp` cho RabbitMQ AMQP 0-9-1; với Spring Boot 4.2+, xem `spring-boot-starter-rabbitmq`. Kiểm tra BOM và reference tài liệu chính xác phiên bản đang chạy.

## 6. Ví dụ topology khai báo qua Spring bean để tự hồi phục

Spring AMQP cho phép khai báo `Queue`, `Exchange` và `Binding` thành bean; `RabbitAdmin` có thể tự khai báo và khai báo lại khi connection được thiết lập.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RecoveryTopology {
    public static final String EXCHANGE = "recovery.events";
    public static final String QUEUE = "recovery.jobs";
    public static final String ROUTING_KEY = "job.created";

    @Bean
    DirectExchange recoveryExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue recoveryQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding recoveryBinding(
            Queue recoveryQueue,
            DirectExchange recoveryExchange) {
        return BindingBuilder.bind(recoveryQueue)
                .to(recoveryExchange)
                .with(ROUTING_KEY);
    }
}
```

Trong ứng dụng Spring Boot có AMQP auto-configuration thông thường, `RabbitAdmin` được tạo khi phù hợp và khai báo topology lúc mở connection. Khi mất rồi có connection mới, admin có thể chạy lại các khai báo của bean `Declarable`.

**Điều kiện quan trọng:** Auto-declaration của `RabbitAdmin` được thiết kế cho `CachingConnectionFactory.CacheMode.CHANNEL` (mặc định). Khi chuyển sang `CacheMode.CONNECTION`, cơ chế khai báo tự động này **không được hỗ trợ** theo tài liệu Spring AMQP. Không đổi cache mode chỉ vì nghĩ nhiều connection sẽ phục hồi nhanh hơn; cần hiểu tác động đến topology, số connection, số channel và thread.

### 6.1. Những đối tượng nào được khai báo lại?

| Cách tạo topology | Tự được `RabbitAdmin` khai báo lại sau connection mới? |
| --- | --- |
| Bean `Queue`, `Exchange`, `Binding`, `Declarables` trong ApplicationContext và thuộc phạm vi admin | **Có** theo chính sách auto-declaration |
| Gọi `admin.declareQueue(...)` trong code tại runtime | **Không mặc định** |
| Khai báo thủ công qua RabbitMQ Management UI | **Không thuộc quyền sở hữu tự động** của Spring |
| Queue broker tự tạo với tên ngẫu nhiên và được quản lý theo cách khác | Phụ thuộc cơ chế đặt tên và cấu hình listener |
| Queue được xóa có chủ đích hoặc thay đổi đặc tính xung đột | Không mặc định sửa lại theo ý muốn bằng reconnect |

Đối với `RabbitAdmin` từ Spring AMQP 2.4 trở lên, có thể bật `setRedeclareManualDeclarations(true)` để admin nhớ những đối tượng được khai báo bằng các phương thức thủ công do chính admin đó quản lý. Dùng khi có yêu cầu rõ ràng; đừng tự động khai báo lại tất cả tài nguyên động nếu đã cố ý xóa chúng.

### 6.2. Queue durable không đồng nghĩa message “bất tử”

Queue bền vững có thể tồn tại sau khi broker restart, nhưng muốn giảm rủi ro mất message còn cần publish persistent, broker xác nhận publish, queue/cluster có đặc tính độ bền phù hợp và giám sát disk/replication. `RabbitAdmin` chỉ **khai báo đối tượng topology**; nó không thể tái tạo message đã bị mất khỏi broker.

Với queue exclusive/auto-delete, broker có thể xóa queue khi connection/consumer cuối rời đi; khi reconnect, Spring có thể khai báo lại nếu bean và admin đủ điều kiện. Điều đó **không phục hồi các message đã nằm trong queue bị xóa**. Các queue dùng tên do broker cấp đòi xử lý khác với `AnonymousQueue` do Spring quản lý tên. Khi chạy nhiều instance, không dùng một queue exclusive có tên cố định mà mong các instance có thể cùng consume.

### 6.3. Không che lỗi mismatch topology

Nếu queue tên `recovery.jobs` đã tồn tại nhưng ứng dụng khai báo khác `durable`, `x-queue-type`, TTL hay arguments không tương thích, broker có thể đóng channel với `PRECONDITION_FAILED`. Đây là **lỗi cấu hình/topology**, không phải mất kết nối thoáng qua; cứ reconnect liên tục sẽ không sửa được.

Cần so sánh cấu hình giữa ứng dụng và broker, khớp loại queue, arguments, policy và quyền khai báo; chỉ thực hiện thay đổi cấu trúc theo quy trình migration phù hợp.

## 7. Listener container chủ động tạo lại consumer

`@RabbitListener` không trực tiếp mở một `Channel` bất biến. Nó đăng ký endpoint qua **listener container**. Container quản lý đăng ký consumer và theo dõi lỗi ở mức kết nối/channel.

Hai họ container có chiến lược khác nhau:

| Loại | Cách phục hồi | Tham số cần hiểu |
| --- | --- | --- |
| `SimpleMessageListenerContainer` (SMLC) | Thử khởi động lại consumer theo lịch khi gặp lỗi không fatal | `recoveryInterval` hoặc `recoveryBackOff` |
| `DirectMessageListenerContainer` (DMLC) | Theo dõi consumer bằng cơ chế monitor và tạo lại consumer bị hỏng | `monitorInterval` và các tham số khởi tạo lại liên quan |

Mặc định của SMLC thường là **5 giây giữa các lượt recovery**, với khả năng retry lặp lại khi broker không sẵn sàng. `recoveryInterval` và `recoveryBackOff` là hai cách cấu hình **loại trừ nhau**; nếu muốn khoảng chờ/thời gian thử theo chiến lược tùy chỉnh, dùng `BackOff`.

### 7.1. Cấu hình listener có recovery backoff

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.util.backoff.FixedBackOff;

@Configuration(proxyBeanMethods = false)
public class RecoveryListenerConfig {
    @Bean("recoveryListenerFactory")
    SimpleRabbitListenerContainerFactory recoveryListenerFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);

        // Chờ 5 giây giữa các lần thử khôi phục consumer.
        factory.setRecoveryBackOff(new FixedBackOff(
                5_000L, FixedBackOff.UNLIMITED_ATTEMPTS));

        // Giữ mặc định fatal khi queue dự kiến phải tồn tại.
        factory.setMissingQueuesFatal(true);
        return factory;
    }
}
```

Listener minh họa:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RecoveryJobListener {
    @RabbitListener(
            queues = RecoveryTopology.QUEUE,
            containerFactory = "recoveryListenerFactory"
    )
    public void handle(String payload) {
        if (!payload.startsWith("job:")) {
            throw new IllegalArgumentException("Unexpected payload");
        }
        // Thực thi nghiệp vụ idempotent theo eventId.
        System.out.println("Handled " + payload);
    }
}
```

Đây là cấu hình cho **consumer restart khi gặp sự cố**, không phải retry method `handle` khi `IllegalArgumentException` xảy ra. Nếu method ném lỗi nghiệp vụ, Spring xử lý theo acknowledgement/error handler/requeue hoặc retry advice khác.

**Ghi chú:** `FixedBackOff.UNLIMITED_ATTEMPTS` thích hợp cho môi trường kỳ vọng broker có thể tạm thời mất kết nối nhưng rồi quay lại. Nếu dùng `BackOff` có giới hạn lần thử, container có thể **dừng** sau khi hết retry; cần hệ thống vận hành biết điều đó, nếu không consumer có thể im lặng ngừng tiêu thụ. Đồng thời, lỗi credentials, virtual host hoặc queue không tồn tại do cấu hình sai cần được xử lý thay vì hy vọng retry vô hạn sẽ tự chữa.

### 7.2. Lỗi queue không tồn tại và lỗi xác thực

Khi broker hoạt động nhưng queue cần consume chưa tồn tại, `missingQueuesFatal` ảnh hưởng khả năng application/container dừng hay đi vào vòng recovery. Spring Boot có thuộc tính `spring.rabbitmq.listener.simple.missing-queues-fatal`. Chỉ đặt `false` nếu topology **được kỳ vọng xuất hiện trễ** và đã có giám sát; nếu một queue bắt buộc biến mất ngoài dự kiến, chế độ fail-fast dễ bộc lộ vấn đề hơn.

Tương tự, lỗi authentication/authorization có thể được coi là **fatal** tùy loại container và cấu hình `possibleAuthenticationFailureFatal`. Không gộp mọi `ACCESS_REFUSED` vào nhóm sự cố mạng; reconnect không thể làm mật khẩu sai trở thành đúng.

## 8. Phân biệt connection recovery với ba loại retry thông dụng

Từ “retry” trong một cấu hình RabbitMQ/Spring có thể chỉ ba việc khác nhau:

| Cơ chế | Nguyên nhân kích hoạt | Đơn vị được thử lại | Rủi ro cần xử lý |
| --- | --- | --- | --- |
| Consumer connection recovery | TCP/channel/consumer lỗi, broker unavailable | Tạo lại consumer/connection | Chờ kéo dài, thiếu queue, sai cấu hình |
| Listener method retry | Method xử lý message ném exception | Chạy lại **nghiệp vụ** cho message | Side effect trùng, poison message, requeue vô hạn |
| Publisher operation retry | Gọi `RabbitTemplate` gửi thất bại/timeout | Thực hiện lại publish | Message có thể đã đến broker dù publisher không biết |

**Ví dụ đối chiếu:**

```text
(1) Broker down:
    SMLC không đăng ký được consumer
    -> chờ recoveryBackOff -> tạo consumer lại.

(2) Broker vẫn online, database timeout:
    @RabbitListener ném exception
    -> retry advice hoặc reject/requeue/DLQ
    -> không cần tạo lại TCP connection.

(3) Producer publish, ACK xác nhận bị mất do TCP đứt:
    trạng thái publish không chắc chắn
    -> không được suy ra message chắc chắn chưa tới broker
    -> cần confirm + eventId + retry/outbox có kiểm soát.
```

Đặt `spring.rabbitmq.listener.simple.retry.enabled=true` (và các giới hạn retry tương ứng phiên bản Boot) chỉ tác động tới **retry lời gọi listener**; nó không thay thế cấu hình connection recovery. Tương tự, `spring.rabbitmq.template.retry.enabled` điều khiển **retry thao tác publish**, không tự sửa consumer bị dừng.

Nếu lỗi xử lý dữ liệu có thể là tạm thời, dùng bounded retry/backoff rồi đưa vào DLQ khi quá giới hạn. Nếu lỗi là poison message, reject không requeue theo chính sách. Nếu broker mất kết nối, ưu tiên cơ chế Spring listener container; không gọi `Thread.sleep` rồi viết vòng vô hạn trong `@RabbitListener`.

## 9. Mất kết nối lúc publish: recovery không phát lại chắc chắn

Giả sử producer gửi sự kiện `evt-700`:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant C as Consumer
    P->>B: basic.publish(evt-700)
    B--xP: publisher confirm ACK bị mất do TCP đứt
    Note over P: Publisher không chắc broker đã nhận
    Note over B: Queue có thể vẫn giữ evt-700
    P->>B: reconnect và publish lại evt-700
    B->>C: giao một hoặc nhiều bản của evt-700
    Note over C: Cần idempotency theo eventId
```

Khi `convertAndSend` trả về không ném lỗi ngay, chưa thể kết luận broker đã xác nhận publish, exchange đã định tuyến tới queue hay consumer đã xử lý. Cần phối hợp:

- **Publisher confirm** (`publisher-confirm-type: correlated`) để biết broker xác nhận xử lý publish.
- **Publisher returns + mandatory** để phát hiện message không thể route tới queue.
- **Event ID ổn định** để consumer nhận biết retry trùng.
- **Transactional outbox** nếu phải bảo đảm sự kiện không mất khi transaction database và publish diễn ra ở hai hệ thống.
- **Retry có giới hạn/bền vững** đối với trạng thái publish thất bại hoặc mơ hồ; không tạo message ID mới mỗi khi retry cùng một sự kiện.

Ví dụ truyền correlation ID cho publish:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReliableJobPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ReliableJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String jobId) {
        rabbitTemplate.convertAndSend(
                RecoveryTopology.EXCHANGE,
                RecoveryTopology.ROUTING_KEY,
                "job:" + eventId + ":" + jobId,
                new CorrelationData(eventId)
        );
        // CorrelationData dùng để ghép publisher confirm về sau;
        // method này không có nghĩa đã chờ ACK từ broker.
    }
}
```

Nếu publisher yêu cầu chờ xác nhận, dùng API confirm/future phù hợp **đúng phiên bản Spring AMQP**, xử lý timeout/nack và cả returned message. Với `RabbitTemplate` có callback chung, không đặt callback mới cho từng request mà ghi đè callback của thành phần khác.

**Khôi phục connection chỉ tạo điều kiện để phát sự kiện tiếp theo.** Nó không thay thế kho lưu sự kiện cần publish, không cho biết chắc số lần broker đã nhận message trước khi TCP bị cắt và không tạo exactly-once semantics.

## 10. Mất kết nối lúc consumer xử lý: redelivery và ACK

```text
T0: RabbitMQ giao event E cho consumer qua channel CH1.
T1: Consumer ghi transaction DB thành công.
T2: TCP mất kết nối trước khi broker nhận basic.ack.
T3: Spring tạo consumer mới trên CH2.
T4: RabbitMQ có thể giao lại E vì delivery trước chưa được ACK.
```

Bởi vậy, recovery tốt vẫn có thể tạo **at-least-once delivery** và làm lộ dữ liệu trùng nếu nghiệp vụ không idempotent.

Khuyến nghị:

1. Gắn `eventId` bất biến ngay ở phía publisher.
2. Ghi `processed_event(event_id)` với unique constraint **trong cùng transaction** với cập nhật nghiệp vụ.
3. Khi nhận sự kiện đã xử lý, trả về thành công để container ACK và không thực hiện tác dụng phụ lần nữa.
4. Không bật `AcknowledgeMode.NONE` cho nghiệp vụ cần khả năng redelivery.
5. Với `AcknowledgeMode.MANUAL`, dùng đúng delivery tag/channel **hiện tại** sau reconnect; tag thuộc phạm vi channel, không phải ID toàn cục và không thể đem từ channel cũ sang channel mới.

Ví dụ mô hình xử lý:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class IdempotentJobListener {
    private final JobService jobService;

    public IdempotentJobListener(JobService jobService) {
        this.jobService = jobService;
    }

    @RabbitListener(
            queues = RecoveryTopology.QUEUE,
            containerFactory = "recoveryListenerFactory"
    )
    public void onJob(String payload) {
        // Ví dụ payload: job:evt-700:job-42
        String[] parts = payload.split(":", 3);
        if (parts.length != 3 || !"job".equals(parts[0])) {
            throw new IllegalArgumentException("Invalid job event");
        }
        jobService.processOnce(parts[1], parts[2]);
    }
}
```

`JobService.processOnce` là contract nghiệp vụ giả định: phải commit cập nhật DB và dấu vết `eventId` trong một transaction. **Không đồng thời bật `RecoveryJobListener` và `IdempotentJobListener` trên cùng queue** trong bài demo vì hai listener sẽ cạnh tranh nhận message; chỉ kích hoạt một listener khi thực hành.

Nếu broker khởi động lại trong lúc xử lý, phần message chưa ACK có thể được redeliver; tùy thuộc durability của queue, persistence của message, cấu hình quorum/classic, thời điểm ghi đĩa và số node còn hoạt động. Đừng kết luận mất message hay có duplicate chỉ dựa trên một exception ở client; cần đối chiếu confirm, queue và trạng thái nghiệp vụ.

## 11. RabbitAdmin, topology recovery và quyền sở hữu tài nguyên

Khi ứng dụng cùng lúc sử dụng policy do đội vận hành tạo và bean `Queue` của Spring, cần thống nhất **ai sở hữu schema của broker**.

### 11.1. Cấu hình đơn giản — một application quản lý topology của mình

- Định nghĩa queue/exchange/binding thành bean `Declarable`.
- Dùng một `RabbitAdmin` phù hợp `ConnectionFactory`; để auto-declaration bật theo mặc định nếu môi trường cho phép.
- Giữ `CacheMode.CHANNEL`.
- Đảm bảo quyền `configure`, `write`, `read` chính xác với vhost; thiếu quyền không thể giải quyết bằng reconnect.
- Khi dùng `Declarables`, khai báo đúng queue type (`classic`, `quorum`), arguments và binding ngay từ đầu.

### 11.2. Hạ tầng khác quản lý topology

Nếu broker topology được tạo bởi Helm/Terraform/policy hoặc một dịch vụ quản lý tập trung, ứng dụng có thể chỉ consume/publish vào tài nguyên đã tồn tại. Lúc này, quyết định tắt automatic declaration hoặc chỉ khai báo một tập con có chủ đích. Nếu có nhiều `RabbitAdmin` trong cùng ApplicationContext, sử dụng `explicitDeclarationsOnly` và `setAdminsThatShouldDeclare` khi cần chọn chính xác admin cho từng `Declarable`.

Đừng dựa vào reconnect để áp dụng thay đổi arguments mâu thuẫn lên queue đã tồn tại. Một lần khai báo `x-queue-type` khác với broker sẽ tạo lỗi channel thay vì tự migration từ classic sang quorum.

### 11.3. Xử lý tài nguyên tạm

`AnonymousQueue` do Spring tạo tên ổn định trong vòng đời bean và thường là exclusive/auto-delete; sau reconnect, admin có thể khai báo lại queue/binding. Tuy nhiên, nếu queue tạm bị xóa, message cũ không được phục hồi. Với queue broker-generated name (`""`), tên thực có thể thay đổi theo lần khai báo; phải sử dụng cơ chế Spring hỗ trợ để listener tham chiếu đúng tên mới thay vì hardcode tên cũ.

## 12. Khôi phục khi dùng nhiều node RabbitMQ

Trong một cluster, Spring có thể được cấu hình nhiều địa chỉ broker để có đường kết nối khác khi node hiện tại gặp sự cố:

```yaml
spring:
  rabbitmq:
    addresses: "rabbit-a.example.internal:5672,rabbit-b.example.internal:5672,rabbit-c.example.internal:5672"
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /
    requested-heartbeat: 30s
    connection-timeout: 5s
```

Đây là **ví dụ hostname giả định**, thay bằng các endpoint thật của cluster. Khi dùng `addresses`, nó quyết định địa chỉ đích thay vì dùng một `host/port` đơn. Có thể cân nhắc load balancer/DNS phù hợp thay cho danh sách node.

Phân biệt các khái niệm:

- **Kết nối sang node khác**: client có đường mạng mới đến broker; không bảo đảm queue leader đã bầu lại xong.
- **Quorum queue leader failover**: broker dùng cơ chế đồng thuận/quorum riêng; Spring không tự thay broker leader.
- **Message availability**: phụ thuộc queue type, replica còn sống, xác nhận publish và trạng thái lưu trữ.
- **Topology mismatch**: reconnect đến node khác trong cùng cluster không thay đổi schema queue đã tồn tại.
- **Network partition/cluster unavailable**: có thể tạo chuỗi reconnect hoặc timeout; cần metric và runbook thay vì coi mọi lần reconnect là healthy.

RabbitMQ multi-node cluster và Spring connection recovery bổ trợ nhau, nhưng giải quyết các vấn đề ở **hai lớp** khác nhau.

## 13. Quan sát recovery qua event, log và metrics

Spring AMQP phát `ListenerContainerConsumerFailedEvent` khi consumer hỏng. Event có lý do, `fatal` và exception. Bạn có thể ghi log và tạo cảnh báo:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitRecoveryObservability {
    private static final Logger log =
            LoggerFactory.getLogger(RabbitRecoveryObservability.class);

    @EventListener
    public void onConsumerFailed(ListenerContainerConsumerFailedEvent event) {
        log.warn(
                "Rabbit consumer failure: fatal={}, reason={}",
                event.isFatal(),
                event.getReason(),
                event.getThrowable()
        );
    }
}
```

Đây là quan sát **vòng đời consumer**. Nếu một connection phục vụ nhiều consumer, lỗi hệ thống có thể sinh nhiều event; đừng đếm số event như số broker outage duy nhất.

Các event liên quan có thể gồm `AsyncConsumerStartedEvent`, `AsyncConsumerRestartedEvent`, `AsyncConsumerStoppedEvent`, `MissingQueueEvent` và `ConsumeOkEvent`. Để theo dõi connection, `CachingConnectionFactory` hỗ trợ `ConnectionListener` với `onCreate`, `onClose` và `onShutDown`; việc bổ sung listener nên phục vụ quan sát, tránh lồng logic tự reconnect ngay trong callback.

| Tín hiệu | Ý nghĩa thực dụng |
| --- | --- |
| Số connection/channel hiện tại | Có kết nối mới sau outage; channel có bất thường tăng liên tục không? |
| Số consumer trên queue | Listener đã đăng ký trở lại và thực sự consume chưa? |
| `messages_ready` | Message đang chờ consumer, có bị backlog không? |
| `messages_unacknowledged` | Delivery đang xử lý, có tồn đọng/ACK bị treo không? |
| `redelivered`, DLQ, delivery limit | Có nhiều lần xử lý trùng hoặc poison message sau recovery không? |
| Publisher confirm `ack/nack` và return | Publisher có biết message được broker chấp nhận/định tuyến chưa? |
| Connection error, auth error, declaration exception | Sự cố mạng hay lỗi cấu hình cố định? |
| Latency từ publisher đến xử lý | Bao lâu mới phục hồi **dịch vụ nghiệp vụ** sau broker outage? |

Một dấu hiệu connection đã mở thành công chưa đủ để xác nhận toàn bộ luồng publish → route → consume → commit → ACK hoạt động trở lại. Đối với SLO quan trọng, nên có phép kiểm tra end-to-end qua một sự kiện thử có correlation ID riêng.

## 14. Những cách làm dễ dẫn tới sự cố kéo dài

| Anti-pattern | Vì sao có vấn đề? | Cách xử lý |
| --- | --- | --- |
| Bật `automaticRecoveryEnabled=true` trên Java client bên trong Spring `CachingConnectionFactory` | Hai cơ chế quản lý cùng connection/channel, dễ gặp trạng thái recovery không đồng bộ | Để Spring quản lý và tắt client recovery |
| Mỗi lần publish tự tạo `new ConnectionFactory()` và connection | Tốn kết nối, khó pool/channel reuse và không được Spring quản lý vòng đời | Dùng `RabbitTemplate` với `CachingConnectionFactory` |
| Trong `@RabbitListener` tự vòng lặp reconnect/sleep | Giữ thread nhận, có thể gây ACK chậm, che lỗi fatal | Để listener container restart consumer |
| Tăng `listener.retry.max-*` để chữa mất TCP connection | Retry nghiệp vụ và recovery kết nối là hai cơ chế khác nhau | Điều chỉnh recovery interval/backoff và connection timeouts đúng tầng |
| `RabbitAdmin.declareQueue()` lúc runtime rồi tin Spring luôn redeclare | Khai báo thủ công không mặc định được nhớ cho lần recovery | Khai báo bằng bean hoặc bật `redeclareManualDeclarations` khi cần |
| Đổi sang `CacheMode.CONNECTION` để “tăng HA” | Hạn chế auto-declaration và thay đổi quản lý connection | Giữ `CHANNEL` trừ khi có lý do và thiết kế riêng |
| Reconnect xong coi publish trước outage là thất bại chắc chắn | Broker có thể đã nhận message nhưng confirm bị mất | Publisher confirm + event ID + outbox/idempotency |
| Reconnect xong coi delivery trước outage đã xử lý xong chắc chắn | ACK có thể chưa tới broker; message có thể được redeliver | Consumer idempotent và xác nhận sau commit |
| Dùng cùng queue exclusive cho nhiều instance | Connection khác không thể đồng thời sở hữu exclusive queue | Dùng durable/shared queue hoặc mỗi instance một anonymous queue |
| Coi auth failure/queue mismatch là lỗi mạng | Retry mãi không sửa được credentials, permissions hay arguments | Phát hiện fatal, alert và sửa cấu hình |

## 15. Thực hành: broker restart và những gì Spring thực sự khôi phục

### 15.1. Chuẩn bị

Chạy RabbitMQ local với Management UI:

```bash
docker run -d --name rabbit-recovery-demo \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Ứng dụng dùng `RecoveryTopology`, `RecoveryListenerConfig`, `RecoveryJobListener` và `ReliableJobPublisher`. Tại môi trường dev, dùng `guest/guest`; production phải có credentials, vhost và TLS phù hợp. Các thao tác restart/stop chỉ thực hiện ở broker **test**, không gây sự cố lên môi trường dùng chung.

### 15.2. Kịch bản A — consumer hồi phục sau broker restart

1. Khởi chạy ứng dụng và kiểm tra Management UI: exchange `recovery.events`, queue `recovery.jobs`, binding routing key `job.created`, ít nhất một consumer.
2. Gửi sự kiện `job:evt-a:job-1`; xác minh listener in log.
3. Stop broker:
   ```bash
   docker stop rabbit-recovery-demo
   ```
4. Xem log: container phát hiện mất kết nối, sinh consumer failed event (có thể một event mỗi consumer) và bắt đầu recovery theo backoff.
5. Start broker:
   ```bash
   docker start rabbit-recovery-demo
   ```
6. Kiểm tra connection/channel/consumer mới đã xuất hiện và gửi thêm `job:evt-b:job-2`. Xác minh listener xử lý thành công mà **không khởi động lại ứng dụng**.

**Tiêu chí đạt:** Consumer hoạt động lại sau reconnect; topology tồn tại hoặc được khai báo lại theo đúng quyền; không có vòng lặp tự reconnect viết trong listener.

### 15.3. Kịch bản B — publish trong lúc broker down

1. Stop broker test.
2. Thử gọi `ReliableJobPublisher.publish("evt-c", "job-3")`; ghi lại exception hoặc trạng thái publish chưa chắc chắn.
3. Start broker; gửi một sự kiện mới và kiểm tra confirm/route.
4. Giải thích vì sao Spring không tự lưu và gửi bù chắc chắn event `evt-c`. Nếu nghiệp vụ yêu cầu đảm bảo, thiết kế outbox và publisher worker để phát lại theo `eventId` ổn định.

**Tiêu chí đạt:** Phân biệt reconnect thành công với publish thành công và chứng minh rằng retry publish có thể tạo duplicate khi confirm bị mất.

### 15.4. Kịch bản C — phân biệt consumer retry với connection recovery

1. Để broker chạy ổn định.
2. Gửi payload không bắt đầu bằng `job:`, khiến listener ném `IllegalArgumentException`.
3. Quan sát exception: connection **không cần** bị thiết lập lại; message được xử lý theo chế độ ACK/requeue của listener.
4. Thiết lập DLX hoặc retry hữu hạn trong môi trường test để tránh message lỗi quay vòng vô hạn.

**Tiêu chí đạt:** Nêu được lý do một exception của business method không phải tín hiệu hỏng TCP connection.

### 15.5. Kịch bản D — kiểm tra lỗi cấu hình

1. Trên vhost thử nghiệm, khai báo trước queue `recovery.jobs` với arguments không khớp bean của ứng dụng, hoặc dùng credentials thiếu quyền `configure`.
2. Chạy ứng dụng và xem log `PRECONDITION_FAILED` hoặc `ACCESS_REFUSED` phù hợp.
3. Sửa topology/permissions theo quy trình, không xóa queue bừa bãi; thử lại.
4. Đối chiếu số lần reconnect với trạng thái thật của consumer và broker.

**Tiêu chí đạt:** Nhận biết lỗi cấu hình không được giải quyết chỉ bằng tăng `recoveryInterval` hay thêm Java client auto recovery.

## 16. Câu hỏi tự kiểm tra

1. Sau khi RabbitMQ restart, thành phần nào tạo lại connection, thành phần nào đăng ký consumer và thành phần nào khai báo exchange/queue/binding?
2. RabbitMQ Java client đã hỗ trợ automatic recovery; vì sao Spring AMQP mặc định vẫn tắt tính năng đó?
3. Khác biệt giữa `recoveryBackOff` của listener container và `spring.rabbitmq.listener.simple.retry` là gì?
4. Có nên tạo một `new ConnectionFactory()` cho mỗi lần gọi `convertAndSend` để dễ reconnect không? Vì sao?
5. Một `Queue` được tạo trong runtime bằng `RabbitAdmin.declareQueue()` có chắc tự khai báo lại sau reconnect không? Cần điều kiện bổ sung nào?
6. Vì sao chuyển `CachingConnectionFactory` sang `CacheMode.CONNECTION` có thể làm thay đổi khả năng tự khai báo topology?
7. Nếu client gửi message nhưng mất connection trước khi nhận publisher confirm, message đang ở trạng thái nào theo góc nhìn publisher?
8. Nếu consumer đã commit database rồi mất connection trước ACK, điều gì có thể xảy ra khi container hoạt động lại?
9. Vì sao broker vẫn online mà listener liên tục bị `PRECONDITION_FAILED` thì nên kiểm tra topology thay vì tăng số lần retry?
10. Trong cluster nhiều node, việc reconnect tới một node khác có đồng nghĩa mọi quorum queue đã sẵn sàng không?
11. Bạn sẽ dùng metric/event nào để phân biệt “đã mở connection mới” với “đã phục hồi khả năng xử lý nghiệp vụ end-to-end”?
12. Khi nào nên dùng một client connection factory riêng thay vì trộn auto recovery Java client vào cùng connection của Spring?

## Tài liệu tham khảo

- [Spring AMQP — Connection and Resource Management; RabbitMQ Automatic Connection/Topology recovery](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Configuring the Broker; Recovering Auto-Delete Declarations](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html)
- [Spring Boot — AMQP Support](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Java Client API Guide: Automatic Recovery](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
