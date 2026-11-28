# Dừng ứng dụng an toàn khi listener và publisher còn công việc trong Spring AMQP

## 1. Mục tiêu và bối cảnh

Bài học thuộc chương **Độ tin cậy trong Spring** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, nơi chúng ta xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ qua exchange, queue, binding, routing và Java/Spring AMQP. Ở các bước trước, ứng dụng có thể đã dùng publisher confirms, publisher returns, manual/automatic consumer acknowledgement, retry, dead-letter queue (DLQ), quorum queue và giới hạn tải. Những cơ chế đó chỉ thực sự hữu ích trong vận hành nếu lúc **dừng tiến trình** ta không làm mất việc đang xử lý hoặc kết luận nhầm rằng message đã gửi thành công.

**Vấn đề:** Một phiên bản mới của `order-service` được triển khai. Hệ điều phối gửi `SIGTERM` tới phiên bản cũ khi hệ thống đang có:

- 6 message đã được listener nhận nhưng vẫn đang ghi vào cơ sở dữ liệu;
- 4 lần publish qua `RabbitTemplate` chưa có publisher confirm;
- một worker quét outbox đang chuẩn bị gửi batch tiếp theo;
- một số HTTP request đã được nhận và đang tạo sự kiện;
- một connection và nhiều channel do Spring AMQP quản lý.

Nếu chỉ dùng `@PreDestroy` để gọi `connection.close()` thật nhanh, liệu tất cả dữ liệu đã an toàn? **Không.** Message đang ở nhiều trạng thái và mỗi trạng thái có cách phục hồi riêng.

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **drain listener**, **đợi publisher confirm** và **đóng connection/channel**.
2. Mô tả quy trình **ngừng tạo công việc mới → dừng nhận message → hoàn tất phần đang xử lý → đợi publish pending → để Spring giải phóng tài nguyên**.
3. Cấu hình `shutdownTimeout`, `forceStop`, `prefetch`, graceful shutdown của Spring Boot và thời hạn dừng container.
4. Dùng `RabbitListenerEndpointRegistry` và `ContextClosedEvent` để minh họa một quy trình dừng có thứ tự khi cần phối hợp nhiều thành phần.
5. Theo dõi các lần publish bằng `CorrelationData`, publisher confirms/returns và đợi kết quả **có timeout**.
6. Phân biệt hành vi **AUTO** và **MANUAL acknowledgement** của listener khi dừng.
7. Áp dụng **outbox, idempotency** để chịu được mất kết nối hoặc bị `SIGKILL` giữa commit và ack/confirm.
8. Thiết kế các tình huống kiểm thử và metric chứng minh shutdown đang hoạt động đúng.

> **Phạm vi:** Bài dùng Spring Boot + `spring-boot-starter-amqp` với giao thức AMQP 0-9-1. Listener native RabbitMQ Streams có mô hình offset/checkpoint khác; không thay `Channel.basicAck` bằng stream offset và ngược lại.

## 2. Dừng đúng nghĩa là dừng cái gì?

### 2.1. Một message có thể đang ở nhiều nơi

```text
HTTP / Scheduler / Outbox worker
              |
              v
      RabbitTemplate publisher
              |
       [publish đang gửi]
              |
       [chờ broker confirm]
              |
        Exchange / Binding
              |
              v
         RabbitMQ queue
              |
       [Ready] -> [Unacked]
                       |
                @RabbitListener
                       |
                  DB / API call
                       |
               ACK hoặc NACK
```

Một lần deploy không chỉ đóng một socket. Nó phải phối hợp ba đường việc:

- **Ingress:** nguồn tạo việc mới — HTTP, scheduler, outbox poller, consumer có tạo thêm event.
- **Consumer/listener:** những message broker đã giao nhưng ứng dụng chưa xử lý xong hoặc chưa ack.
- **Publisher:** những publish đã bắt đầu mà broker chưa xác nhận hoặc chưa biết có định tuyến được không.

Cần quy định ranh giới rõ ràng giữa **đang nhận việc**, **đang drain**, **không chấp nhận thêm việc** và **đã đóng**.

### 2.2. Các tín hiệu không tương đương

| Tín hiệu / trạng thái | Nó chứng minh điều gì? | Nó **không** chứng minh gì? |
| --- | --- | --- |
| `RabbitTemplate.convertAndSend(...)` trả về | Phía client thực thi lời gọi publish mà không ném lỗi đồng bộ | Broker đã lưu, message đến queue hoặc consumer đã xử lý |
| Publisher confirm `ack=true` | Broker xác nhận xử lý publish theo ngữ nghĩa confirms | Message đã vào đúng queue nếu không kiểm tra returns; consumer đã hoàn tất |
| `CorrelationData.getReturned() != null` | Có message bị trả về khi `mandatory` và publisher returns cấu hình phù hợp | Publish bị broker nack; DB đã xử lý |
| Listener xử lý DB xong | Nghiệp vụ/transaction có thể đã commit | Broker đã nhận consumer ack |
| Consumer `basicAck(...)` được gọi | Client cố gửi acknowledgement cho delivery | Có phản hồi thành công đồng bộ riêng cho ack; callback DB được rollback nếu mất mạng |
| `RabbitListenerEndpointRegistry.stop(...)` hoàn tất | Các listener container do registry quản lý đã stop theo semantics của chúng | Tất cả publisher confirm, outbox, HTTP request của ứng dụng đã hoàn tất |
| `ApplicationContext` đóng | Bean/lifecycle được đóng theo cơ chế Spring | Không có dữ liệu bị giao lại hoặc duplicate trong sự cố |

**Kết luận:** Drain listener và drain publisher là **hai điều kiện khác nhau**; cả hai còn phụ thuộc ngân sách thời gian và kiểu lỗi. Một hệ thống tốt phải chống được việc không đạt đủ cả hai điều kiện.

## 3. Chuỗi sự kiện khi ứng dụng dừng

### 3.1. Lưu đồ khuyến nghị

```mermaid
flowchart TD
    A["SIGTERM / yêu cầu đóng ApplicationContext"] --> B["Đặt cờ stopping; ngừng nhận việc mới"]
    B --> C["Ngừng HTTP intake / scheduler / outbox claim mới"]
    C --> D["Stop RabbitListener containers; cancel consumers"]
    D --> E{"Listener đã drain xong trước deadline?"}
    E -- "Có" --> F["Giữ publisher mở cho các publish còn pending"]
    E -- "Không" --> G["Ghi log công việc chưa xong; chuẩn bị redelivery"]
    G --> F
    F --> H["Cấm đăng ký publish mới, chờ CorrelationData confirms/returns"]
    H --> I{"Đã nhận đủ kết quả?"}
    I -- "Có" --> J["Persist trạng thái outbox / xác định kết quả"]
    I -- "Timeout" --> K["Giữ UNKNOWN/PENDING trong outbox, không giả định thất bại chắc chắn"]
    J --> L["Để Spring đóng RabbitTemplate/connection factory và tài nguyên liên quan"]
    K --> L
    L --> M["Tiến trình kết thúc hoặc hết termination grace period"]
```

Đây là **thứ tự mục tiêu** khi các producer/consumer nằm trong cùng ứng dụng và tất cả nguồn tạo việc đều đi qua cơ chế điều phối. Với hệ thống đơn giản chỉ có consumer hoặc chỉ có publisher, bỏ những bước không liên quan.

Thứ tự có thể cần thay đổi theo luồng nghiệp vụ, đặc biệt là **consume → transform → publish → ack**. Nếu listener phải publish output trước khi ack input thì **không được tắt publisher trước khi listener drain**. Nếu listener chỉ ghi DB + outbox trong một transaction, có thể để công việc gửi outbox chưa hoàn tất cho instance mới xử lý.

### 3.2. Timeline minh họa

```text
T+0s   SIGTERM; đánh dấu stopping, ngừng nhận yêu cầu mới
T+1s   Stop listener; broker không cấp delivery mới sau cancel
T+2s   3 callback vẫn đang chạy DB, 2 message còn ở client prefetch
T+5s   Các callback thành công; container xử lý/ack theo cấu hình
T+6s   Listener container dừng
T+7s   Publisher không nhận lần gửi mới; còn 4 in-flight confirms
T+9s   3 confirms ack, 1 return NO_ROUTE -> outbox đánh dấu lỗi định tuyến
T+10s  Không còn publisher pending; bean lifecycle tiếp tục đóng tài nguyên
T+11s  JVM kết thúc trước deadline
```

Cũng có thể publisher confirm không bao giờ đến trước timeout. Không được suy ra rằng broker chắc chắn chưa nhận message; kết quả có thể là **UNKNOWN** và cần idempotency khi retry.

## 4. Spring Boot và vòng đời ứng dụng

### 4.1. `SIGTERM`, `ContextClosedEvent`, `SmartLifecycle` và `@PreDestroy`

Ở shutdown bình thường, ví dụ khi Spring Boot ứng dụng nhận `SIGTERM` và JVM thực hiện orderly shutdown, Spring sẽ đóng `ApplicationContext`.

Các mốc quan trọng:

1. `ContextClosedEvent` được phát ra trong quá trình đóng context. Với event multicaster mặc định đồng bộ, listener của sự kiện có thể chuẩn bị/điều phối stop **trước** khi lifecycle processor thực hiện stop các `SmartLifecycle` bean.
2. `SmartLifecycle` được Spring dừng **theo phase giảm dần**; component có phase lớn dừng sớm hơn, phase nhỏ dừng muộn hơn.
3. `RabbitListenerEndpointRegistry` quản lý nhiều listener container được tạo từ `@RabbitListener` và bản thân tham gia `SmartLifecycle`.
4. Sau lifecycle stop, Spring tiếp tục destroy singleton bean, thực hiện `@PreDestroy` / `DisposableBean` / destroy method theo cơ chế của framework.
5. Quá trình dừng không bảo đảm xảy ra khi bị `SIGKILL`, mất điện, JVM crash hoặc container bị cưỡng bức kết thúc.

**Không lạm dụng `@PreDestroy` để đợi publisher confirm:** Đến giai đoạn bean destruction, những bean cần thiết khác có thể đã stop hoặc đang đóng. Nếu có phụ thuộc thứ tự giữa listener và publisher, hãy điều phối tại lifecycle phase hoặc một thành phần nhận `ContextClosedEvent` được thiết kế rõ ràng.

**Không nên tự gọi `connectionFactory.destroy()` hoặc `channel.close()` bên trong `@RabbitListener`**. Spring quản lý những tài nguyên này; đóng chúng sớm có thể phá các callback/publisher còn hoạt động.

### 4.2. Graceful shutdown HTTP không tự động drain RabbitMQ

Spring Boot có khả năng graceful shutdown cho embedded web server. Ví dụ:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
```

Ý nghĩa:

- Web server giảm/không nhận request mới và cho request đang chạy có cơ hội hoàn tất theo cơ chế của server.
- `spring.lifecycle.timeout-per-shutdown-phase` là **ngân sách cho mỗi phase dừng** trong Spring lifecycle, **không phải deadline duy nhất cho toàn tiến trình**.
- Các Rabbit listener, outbox worker và publisher có thể vẫn đang hoạt động theo lifecycle riêng. HTTP đã dừng **không đồng nghĩa** RabbitMQ đã drain.

Tùy phiên bản Spring Boot, graceful web shutdown có thể là mặc định hoặc cần bật rõ `server.shutdown=graceful`. Đặt tường minh giúp cấu hình dễ đọc, nhưng vẫn cần kiểm tra phiên bản Spring Boot đang sử dụng.

### 4.3. Chọn phương pháp điều phối

| Cách tiếp cận | Ưu điểm | Giới hạn / lưu ý |
| --- | --- | --- |
| Dựa vào Spring container lifecycle mặc định | Ít code, phù hợp ứng dụng listener đơn giản | Không mặc nhiên biết mọi HTTP/outbox/publisher đang pending |
| Định nghĩa `SmartLifecycle` riêng và phase có chủ ý | Tích hợp trực tiếp trật tự start/stop | Phải hiểu phase của listener/producer và dependency |
| `ContextClosedEvent` + `RabbitListenerEndpointRegistry.stop(Runnable)` | Có thể tuần tự drain listener rồi publisher theo deadline cụ thể | Có nguy cơ lặp thao tác stop do lifecycle sau đó; phải idempotent, event handling đồng bộ |
| Shutdown hook tự tạo và `close()` thủ công | Hợp ứng dụng Java không dùng Spring | Trong Spring có thể race với context close và đóng connection quá sớm |
| Outbox bền vững + lifecycle mặc định | Chịu được crash/kill tốt, giảm phụ thuộc shutdown hoàn hảo | Cần DB, dispatcher, dedupe và đối soát |

Bài sẽ dùng **outbox + một coordinator nhận `ContextClosedEvent`** để minh họa chủ đích thứ tự. Không phải ứng dụng nào cũng cần coordinator tùy chỉnh; hệ thống đơn giản nên ưu tiên cơ chế stop mặc định, cấu hình `shutdownTimeout` và kiểm thử thực tế.

## 5. Dừng listener: ack, prefetch và timeout

### 5.1. `RabbitListenerEndpointRegistry` quản lý gì?

Các listener khai báo bằng `@RabbitListener` được container đăng ký trong `RabbitListenerEndpointRegistry`. Có thể tìm theo ID hoặc thao tác cả nhóm:

```java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;

RabbitListenerEndpointRegistry registry = /* inject từ Spring */;

// Một listener cụ thể:
MessageListenerContainer orders =
    registry.getListenerContainer("orders-listener");

if (orders != null) {
    orders.stop(); // dừng listener riêng
}

// Toàn bộ listener do registry quản lý:
registry.stop(); // hoặc registry.stop(callback)
```

`stop(Runnable callback)` là API của `SmartLifecycle`. Callback giúp biết khi các container trong registry đã thực hiện stop xong theo semantics của chúng, thay vì chỉ suy luận từ việc vừa gửi lệnh stop. Nó **không quản lý** những Rabbit consumer được tạo trực tiếp bằng Java Client bên ngoài registry.

### 5.2. Stop và prefetch

Giả sử `prefetch=10`, hai listener đang xử lý và RabbitMQ đã giao trước nhiều message khác vào client buffer. Khi yêu cầu stop:

- Mặc định, Spring AMQP thường cancel consumer rồi **xử lý những message prefetched còn lại** trước khi hoàn tất stop.
- `shutdownTimeout` giới hạn thời gian chờ message in-flight được xử lý (mặc định tài liệu Spring AMQP mô tả là **5 giây**).
- Nếu hết timeout và `forceCloseChannel=true` (mặc định trong các phiên bản được tài liệu hỗ trợ), channel có thể bị đóng; **message chưa ack được RabbitMQ requeue**.
- `forceStop=true` (tính năng có từ các nhánh Spring AMQP 2.4.14/3.0.6) cho phép stop **sau khi message đang xử lý hoàn tất**, thay vì drain mọi message đã prefetch; message prefetched còn lại được requeue.

| Chiến lược | Khi phù hợp | Cần chú ý |
| --- | --- | --- |
| `forceStop=false` (mặc định) | Muốn xử lý hết cả prefetch đã nhận nếu thời gian cho phép | Có thể kéo dài drain khi prefetch lớn / handler chậm |
| `forceStop=true` | Muốn chuyển tải nhanh sang instance khác, đặc biệt single-active/exclusive consumer | Prefetch chưa xử lý được requeue, instance khác xử lý; cần idempotency |
| `shutdownTimeout` tăng | Handler hợp lệ cần nhiều thời gian | Còn bị giới hạn bởi termination grace period thực tế |
| `prefetchCount` giảm | Message lớn hoặc drain khó dự đoán | Có thể giảm throughput nếu quá nhỏ |

**Không** xem `forceStop=true` như “xóa công việc” hoặc “đánh dấu message đã xử lý”: phần chưa ack có thể bị giao lại. Đối với quorum queue, requeue/delivery limit còn có ngữ nghĩa phụ thuộc broker version và chính sách poison message.

### 5.3. `AcknowledgeMode.AUTO` khác `NONE`

```java
@RabbitListener(id = "orders-listener", queues = "orders.in")
public void onOrder(String eventJson) {
    orderService.commitBusinessChangeAndOutbox(eventJson);
    // Khi method hoàn tất bình thường, container AUTO có thể ack.
}
```

Trong chế độ Spring `AcknowledgeMode.AUTO`, container ack **sau khi listener thực thi thành công** (và theo transaction/batch configuration). Nó **không đồng nghĩa** RabbitMQ autoAck. Spring `AcknowledgeMode.NONE` mới là chế độ không gửi consumer acknowledgement, phù hợp rất ít trường hợp cần độ tin cậy.

Nếu listener ném exception, container xử lý reject/requeue theo error handler và retry configuration. Phần việc có thể được xử lý lại sau restart; vì thế cần idempotent DB transaction.

### 5.4. `AcknowledgeMode.MANUAL` và xử lý async

Nếu dùng manual ack:

```java
@RabbitListener(
    id = "payments-listener",
    queues = "payments.in",
    containerFactory = "manualAckFactory"
)
public void handlePayment(
        org.springframework.amqp.core.Message message,
        com.rabbitmq.client.Channel channel) throws java.io.IOException {

    long tag = message.getMessageProperties().getDeliveryTag();

    try {
        paymentService.commitIdempotently(message.getBody());
    } catch (PermanentValidationException e) {
        channel.basicReject(tag, false);   // DLX/DLQ phải cấu hình trước
        return;
    } catch (RuntimeException e) {
        channel.basicNack(tag, false, true); // demo: production phải có retry giới hạn
        return;
    }

    channel.basicAck(tag, false); // chỉ sau khi DB transaction thành công
}
```

Mẫu trên minh họa listener đồng bộ; `manualAckFactory` là Bean do ứng dụng cấu hình với `AcknowledgeMode.MANUAL`; `PermanentValidationException` là loại lỗi nghiệp vụ do ứng dụng tự định nghĩa.

**Điểm đặc biệt khi shutdown:**

- Ack/nack phải gửi trên **đúng `Channel`** gắn với delivery; không tạo channel mới trong shutdown hook rồi ack bằng delivery tag cũ.
- Nếu listener đưa việc vào `ExecutorService`, việc callback trả về **chưa chắc công việc đã hoàn tất**. Trước khi dừng, phải drain cả task đã enqueue, không chỉ callback của framework.
- Tránh `basicAck(tag, true)` khi nhiều worker hoàn thành không theo thứ tự; có nguy cơ ack những delivery chưa xử lý.
- Nếu đóng channel trong lúc worker đang tính toán, ack trễ có thể không còn hiệu lực. Đừng cố dùng lại delivery tag sau reconnect; dựa vào redelivery + idempotency.
- Nếu DB commit xong nhưng ack không tới broker do kết nối mất, delivery có thể bị giao lại; không có bảo đảm exactly-once chỉ nhờ manual ack.

## 6. Publisher chưa có confirm: vấn đề khác với listener drain

### 6.1. Tại sao `RabbitTemplate.convertAndSend(...)` trả về chưa đủ?

RabbitMQ publish là **bất đồng bộ**. Khi `RabbitTemplate.convertAndSend(...)` trả về, có thể message chưa được broker confirm. Nếu đóng connection lúc này, có những kết quả không chắc chắn:

```text
Producer                       RabbitMQ
   |                              |
   |-- basic.publish(event-17) -->|
   |                              |-- ghi vào queue?
   |<-- connection bị cắt -------X|
   |
   | Không nhận được publisher confirm!
   | Trạng thái: UNKNOWN, không phải chắc chắn FAIL
```

Nếu broker đã ghi nhưng confirm mất, retry có thể tạo bản sao. Nếu broker chưa ghi, không retry thì mất event. Cách xử lý tin cậy là lưu event trong **transactional outbox** và cho consumer **idempotent theo eventId**.

### 6.2. Cấu hình Spring Boot

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 6
        prefetch: 10
```

Ba cấu hình publisher phục vụ các mục đích khác nhau:

- `publisher-confirm-type=correlated` cho phép ghép confirm đúng lần publish bằng `CorrelationData`.
- `publisher-returns=true` + `template.mandatory=true` để phát hiện exchange **không định tuyến được message tới queue nào**.
- Confirm `ack=true` **vẫn có thể đi cùng publisher return**; khi quyết định thành công cần kiểm tra `CorrelationData.getReturned()`.

Nếu exchange **không tồn tại**, lỗi thường là channel-level exception; đừng chờ `NO_ROUTE` return như tình huống exchange có thật nhưng binding không khớp.

### 6.3. Bốn kết quả cần phân biệt

| Broker confirm | Returned message | Kết quả publish | Hành động trước shutdown |
| --- | --- | --- | --- |
| `ack=true` | `null` | `ROUTED_CONFIRMED` theo cấu hình mandatory/returns hiện hành | Có thể đánh dấu outbox đã qua bước route; không tuyên bố consumer đã xử lý |
| `ack=true` | Khác `null` | `UNROUTABLE` | Giữ/sửa bản ghi outbox; kiểm tra routing/binding |
| `ack=false` | Bất kỳ | `NACK` | Ghi cause nếu có, retry có kiểm soát |
| Không có confirm trước timeout | Chưa biết | `UNKNOWN` | Giữ outbox pending để đối soát/retry idempotent |

`CorrelationData` nhận ID riêng theo từng lần publish. Callback của confirm/return có thể chạy trên thread khác; không nên chờ confirm bằng cách block ngay bên trong `ReturnsCallback` hoặc callback chạy trên executor hẹp.

**Nếu không bật confirms, không có bằng chứng tương đương để tuyên bố mọi publish đã được xác nhận trước khi đóng.** Drain publisher trở thành việc điều phối ứng dụng/outbox chứ không thể giải quyết chỉ bằng `RabbitTemplate.convertAndSend`.

## 7. Ví dụ Spring Boot: cấu hình listener có timeout dừng

### 7.1. Dependency

```xml
<!-- Spring Boot BOM quản lý phiên bản Spring AMQP tương thích -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

### 7.2. Chỉ cấu hình các tùy chọn cần thiết

Ví dụ Spring Boot 3.x / Spring AMQP 3.x với Java 17+. Mỗi lớp `public` đặt trong file Java tương ứng của dự án (bài chỉ cung cấp snippet, không tự tạo các file Java ngoài Markdown được giao).

```java
package example.reliability;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ListenerShutdownConfiguration {

    @Bean(name = "rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer bootConfigurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

        // Giữ các thiết lập từ application.yml, converters, retry nếu có.
        bootConfigurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(10);

        // false: khi stop, thường xử lý cả prefetched messages.
        // true: stop sau current message; requeue phần prefetched.
        factory.setForceStop(false);

        // shutdownTimeout nằm trên container, không phải API factory trực tiếp.
        factory.setContainerCustomizer(container -> {
            container.setShutdownTimeout(15_000);   // ms
            container.setForceCloseChannel(true);  // khi vượt timeout
        });
        return factory;
    }
}
```

**Không mặc định đặt `forceStop(true)` cho mọi workload.** Nếu mỗi message xử lý nhanh và số prefetch ít, drain đủ prefetched có thể hữu ích. Nếu muốn chuyển quyền active nhanh hoặc message dài, có thể bật force stop và chuẩn bị redelivery.

`shutdownTimeout` của container là **thời gian chờ nội bộ khi stop**, không thay thế grace period của Spring lifecycle hay Kubernetes. Khi nhiều container dừng song song/theo phase, tính ngân sách theo cách chúng thực sự shutdown; không đơn giản cộng một con số rồi giả định quá trình luôn đúng hạn.

### 7.3. Listener: transaction nghiệp vụ + outbox

```java
package example.reliability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    private final OrderDatabaseService orderDatabaseService;

    public OrdersListener(OrderDatabaseService orderDatabaseService) {
        this.orderDatabaseService = orderDatabaseService;
    }

    @RabbitListener(id = "orders-listener", queues = "orders.in")
    public void onEvent(String eventJson) {
        // Service khác Bean, @Transactional hoạt động qua Spring proxy.
        orderDatabaseService.applyEventAndInsertOutbox(eventJson);

        // Khi method trả về bình thường, Spring AUTO ack theo container.
        // Nếu DB transaction lỗi, method ném exception, container quyết định retry.
    }
}
```

Mã service mang ý nghĩa nghiệp vụ (interface/minh họa):

```java
public interface OrderDatabaseService {
    // Triển khai @Transactional ở Spring-managed service:
    // 1. Tìm eventId; đã xử lý rồi thì không áp dụng lại.
    // 2. Cập nhật trạng thái đơn hàng.
    // 3. INSERT outbox(id, exchange, routingKey, payload, state='PENDING').
    // 4. COMMIT trong cùng DB transaction, rồi mới return.
    void applyEventAndInsertOutbox(String eventJson);
}
```

Vì listener **chỉ ghi DB+outbox** mà không publish đồng bộ trong callback, khi shutdown phần outbox chưa gửi vẫn được lưu để instance khác xử lý sau. Đây thường là thiết kế dễ phục hồi hơn so với việc listener đồng thời cập nhật DB, publish output rồi ack input mà không có cơ chế bền vững.

**Giới hạn:** `@Transactional` trên service phải thực sự dùng transaction manager cho DB liên quan; nếu tự gọi method trong cùng object dẫn đến bỏ qua proxy hoặc dùng nhiều nguồn dữ liệu không liên kết, lời hứa commit nguyên tử có thể không còn đúng. Mỗi event phải có ID ổn định, unique constraint/inbox hoặc kiểm tra idempotency có transaction.

## 8. Ví dụ: theo dõi từng publisher confirm đang chờ

Để đóng publisher có kiểm soát, ta xây một wrapper quanh `RabbitTemplate`. Mục tiêu của mã ví dụ là:

- **Đăng ký** một lần publish đang chờ **trước** khi gọi `convertAndSend`.
- **Không nhận lần publish mới** sau khi bắt đầu drain.
- Gắn kết quả confirm/return với **đúng `eventId`**, không trộn callback của các message khác nhau.
- Đợi các future đã đăng ký với timeout; nếu còn pending, log `UNKNOWN` và **giữ outbox bền vững** thay vì xóa event.

### 8.1. `TrackedRabbitPublisher`

```java
package example.reliability;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class TrackedRabbitPublisher {

    public enum Outcome {
        ROUTED_CONFIRMED,
        UNROUTABLE,
        NACK,
        UNKNOWN
    }

    private final RabbitTemplate rabbitTemplate;
    private final Object admissionLock = new Object();

    private boolean accepting = true;

    private final ConcurrentMap<String, CompletableFuture<Outcome>> pending =
        new ConcurrentHashMap<>();

    public TrackedRabbitPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public CompletableFuture<Outcome> publish(
            String eventId, String eventJson) {

        CorrelationData correlation = new CorrelationData(eventId);
        CompletableFuture<Outcome> result = new CompletableFuture<>();

        // Cửa đăng ký được khóa chung với closeAdmission():
        // không có lần publish nào bị 'lọt' giữa snapshot và việc cấm nhận.
        synchronized (admissionLock) {
            if (!accepting) {
                throw new RejectedExecutionException(
                    "Publisher is draining; keep event in outbox");
            }
            if (pending.putIfAbsent(eventId, result) != null) {
                throw new IllegalArgumentException(
                    "Event is already in flight: " + eventId);
            }
        }

        correlation.getFuture().whenComplete((confirm, failure) -> {
            Outcome outcome;
            if (failure != null || confirm == null) {
                outcome = Outcome.UNKNOWN;
            } else if (!confirm.isAck()) {
                outcome = Outcome.NACK;
            } else if (correlation.getReturned() != null) {
                outcome = Outcome.UNROUTABLE;
            } else {
                outcome = Outcome.ROUTED_CONFIRMED;
            }

            // Ứng dụng thực tế: ghi kết quả này vào outbox có kiểm soát
            // trước khi tuyên bố đã hoàn tất toàn bộ quy trình publish.
            result.complete(outcome);
            pending.remove(eventId, result);
        });

        try {
            rabbitTemplate.convertAndSend(
                "shop.events",
                "orders.created",
                eventJson,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                correlation
            );
        } catch (RuntimeException sendError) {
            // Lệnh gửi lỗi chưa chứng minh broker chắc chắn không lưu message.
            result.complete(Outcome.UNKNOWN);
            pending.remove(eventId, result);
        }

        return result;
    }

    public boolean closeAdmissionAndAwait(Duration timeout)
            throws InterruptedException {

        CompletableFuture<?>[] snapshot;

        synchronized (admissionLock) {
            accepting = false; // từ đây không được đăng ký publish mới
            snapshot = pending.values().toArray(new CompletableFuture<?>[0]);
        }

        try {
            CompletableFuture.allOf(snapshot).get(
                Math.max(1L, timeout.toMillis()), TimeUnit.MILLISECONDS);
            return true;
        } catch (TimeoutException | ExecutionException incomplete) {
            return false;
        }
    }

    public int pendingCount() {
        return pending.size();
    }
}
```

**Ý nghĩa:** `closeAdmissionAndAwait` không đóng `ConnectionFactory`. Nó chỉ ngăn **đăng ký** publish mới và đợi confirm của những publish đã đăng ký. Spring tiếp tục sở hữu connection factory và sẽ giải phóng theo lifecycle.

**Giới hạn của code mẫu cần bổ sung trước production:**

1. `result.complete(...)` được coi là hoàn tất theo **tín hiệu broker/client**, không đồng nghĩa bản ghi trạng thái outbox đã được lưu. Nếu outcome phải ghi DB bất đồng bộ, hãy đưa **future ghi DB** vào tập công việc phải drain hoặc lưu synchronously trước khi hoàn tất future.
2. Nếu `result` timeout và không được hoàn thành, snapshot sẽ còn đợi; lúc hết budget, event phải tiếp tục nằm trong outbox để retry ở lần chạy sau.
3. Nếu code đã nhận một request nhưng chưa gọi `publish` trước thời điểm admission đóng, wrapper sẽ từ chối. **Nguồn request phải ghi outbox trước**, rồi worker publish khi được phép; nếu không, application gate có thể làm rơi việc.
4. Không dùng `eventId` trùng nhau cho hai lần publish song song trong cùng instance; dùng ID ổn định cho nghiệp vụ, nhưng đảm bảo chỉ một attempt đang in-flight cho một event tại một thời điểm.
5. Khi cần **end-to-end persisted result**, hãy đặt outbox state machine (`PENDING`, `IN_FLIGHT`, `ROUTED_CONFIRMED`, `UNROUTABLE`, `UNKNOWN`), quan sát và retry. Tránh xóa outbox chỉ vì lệnh `convertAndSend` trả về.

### 8.2. Future timeout và kết quả không rõ ràng

```text
CONFIRM_RECEIVED     -> phân loại ROUTED_CONFIRMED / UNROUTABLE / NACK
SEND_EXCEPTION       -> UNKNOWN trừ khi có bằng chứng thất bại chắc chắn
NO_CONFIRM_BY_DEADLINE -> UNKNOWN
```

Nếu broker nhận publish trước khi connection rớt nhưng confirm đến sau deadline, một instance khác retry outbox có thể tạo bản sao. Thiết kế consumer **idempotent theo `eventId`**, hạn chế retry nóng và ghi log attempt.

Nếu dùng `RabbitTemplate.invoke(...)` cùng `waitForConfirmsOrDie(timeout)`, bạn có thể đợi một **nhóm publish trên channel chuyên dụng** trong một scope. Không nên gọi `waitForConfirms` tùy tiện bên ngoài `invoke(...)` trên một `RabbitTemplate` dùng channel cache; ngữ nghĩa chờ đúng channel cần được bảo đảm. Với ứng dụng nhiều nguồn publish song song, `CorrelationData` thường dễ theo dõi từng message hơn.

## 9. Ví dụ coordinator: dừng listener trước, publisher sau

### 9.1. Cửa nhận việc mới

Chỉ dừng listener thôi là chưa đủ, vì HTTP endpoint hoặc scheduler có thể tiếp tục tạo event. Ví dụ dùng một cờ `IngressGate` để đánh dấu ứng dụng đang dừng:

```java
package example.reliability;

import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.stereotype.Component;

@Component
public class IngressGate {

    private final AtomicBoolean acceptingNewWork = new AtomicBoolean(true);

    public void close() {
        acceptingNewWork.set(false);
    }

    public boolean acceptsNewWork() {
        return acceptingNewWork.get();
    }
}
```

**Quan trọng:** Cờ này chỉ có tác dụng nếu **mọi nguồn tạo công việc** (HTTP controller, `@Scheduled` poller, queue consumer có publish bổ sung) thực sự kiểm tra/gắn với nó. Với request đã được nhận, đừng trả success nếu chưa lưu việc cần làm; dùng transactional outbox để giữ dữ liệu khi gate đóng.

### 9.2. `ContextClosedEvent` coordinator

Trong Spring Framework thông thường, `ContextClosedEvent` được phát trước khi lifecycle processor dừng các `SmartLifecycle` beans. Có thể dùng một listener đồng bộ để chỉ đạo **stop registry → drain publish** với thời gian giới hạn.

```java
package example.reliability;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.context.ApplicationListener;
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.stereotype.Component;

@Component
public class RabbitStopCoordinator
        implements ApplicationListener<ContextClosedEvent> {

    private final IngressGate ingress;
    private final RabbitListenerEndpointRegistry registry;
    private final TrackedRabbitPublisher publisher;

    private final AtomicBoolean stopping = new AtomicBoolean(false);

    public RabbitStopCoordinator(
            IngressGate ingress,
            RabbitListenerEndpointRegistry registry,
            TrackedRabbitPublisher publisher) {
        this.ingress = ingress;
        this.registry = registry;
        this.publisher = publisher;
    }

    @Override
    public void onApplicationEvent(ContextClosedEvent event) {
        if (!stopping.compareAndSet(false, true)) {
            return; // idempotent: tránh chạy hai lần
        }

        // 1. Nguồn tạo việc mới phải kiểm tra gate này.
        ingress.close();
        System.out.println("Shutdown: external intake disabled");

        // 2. Dừng Rabbit listeners, đợi callback khi chúng đã stop.
        CountDownLatch listenersStopped = new CountDownLatch(1);
        registry.stop(listenersStopped::countDown);

        try {
            boolean stopped = listenersStopped.await(18, TimeUnit.SECONDS);

            if (!stopped) {
                System.err.println(
                    "Listener drain timed out; unacked deliveries may redeliver");
            } else {
                System.out.println("Listener containers stopped");
            }

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            System.err.println("Interrupted while draining listeners");
        }

        // 3. Không chấp nhận publish attempt mới, chờ những attempt
        // đã đăng ký trước đó có kết quả từ broker hoặc hết deadline.
        try {
            boolean confirmsDone =
                publisher.closeAdmissionAndAwait(Duration.ofSeconds(8));

            if (!confirmsDone) {
                System.err.printf(
                    "Publisher confirms pending=%d; keep outbox for retry%n",
                    publisher.pendingCount());
            } else {
                System.out.println("Publisher tracking drained");
            }

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            System.err.println("Interrupted while draining publisher");
        }

        // 4. KHÔNG tự đóng RabbitTemplate / ConnectionFactory / Channel ở đây.
        // Spring context tiếp tục dừng lifecycle và destroy beans.
    }
}
```

**Điều kiện để ví dụ đúng về thứ tự:**

- Handler listener trong mục 7 **ghi transaction DB + outbox** và **không phụ thuộc trực tiếp vào một publish phải hoàn tất trong callback**. Nếu listener publish output inline trước ack input, cần đảm bảo publisher vẫn được phép gửi cho tới khi listener đã drain hoặc có outbox bền vững thay thế.
- Nguồn HTTP/outbox/scheduler **tôn trọng `IngressGate`** và không tự gửi qua `RabbitTemplate` sau lúc `closeAdmissionAndAwait` đã snapshot.
- Các `@RabbitListener` liên quan do **`RabbitListenerEndpointRegistry`** quản lý. Consumer được tự tạo ngoài Spring cần xử lý lifecycle riêng.
- `ContextClosedEvent` được dispatch **đồng bộ** theo cấu hình event multicaster thông thường. Nếu ứng dụng thay multicaster sang async, ví dụ cần thiết kế lại thứ tự.
- `registry.stop(...)` dùng callback stop của các container; nếu một container lỗi khiến callback không tới, bộ đếm chờ sẽ timeout. Không được coi timeout là thành công.
- Khi shutdown processor sau đó thực hiện lifecycle stop, thao tác stop trên container có thể được gọi tiếp; phải để các component stop idempotent và tránh tự đóng tài nguyên dùng chung.

**Vì sao không dùng `Thread.sleep(30_000)`?** Đợi một thời gian cố định không chứng minh listener/confirm đã hoàn thành, đồng thời kéo dài shutdown không cần thiết. Cần biết **trạng thái thực** và dùng deadline cho tình huống lỗi.

### 9.3. Phân biệt ví dụ kỹ thuật và giải pháp production

Mã `TrackedRabbitPublisher` và `RabbitStopCoordinator` thể hiện cơ chế quiescence/drain, nhưng chưa là triển khai production hoàn chỉnh. Cần bổ sung:

- Bộ lưu outbox bền vững và chuyển trạng thái outcome transaction-safe.
- Cơ chế stop/pause scheduler bằng `SmartLifecycle` hoặc job manager, không chỉ một cờ nếu đang có task chạy.
- Chính sách xử lý request đã được chấp nhận nhưng còn in-flight.
- Một **ngân sách thời gian chung** và deadline truyền xuống mọi bước; code ví dụ dùng hai timeout rời (18 + 8 giây) để dễ học.
- Timeout cho DB/HTTP, kể cả request đã chạy trước khi shutdown.
- Structured logging, metric, alert và thử nghiệm `SIGTERM`/`SIGKILL`.
- Nếu tự triển khai thêm `SmartLifecycle`, cần tính phase/`depends-on` để không đóng resource producer trước khi các consumer cần nó.

## 10. Trường hợp listener đồng thời publish output trước khi ack input

Không phải ứng dụng nào cũng có transactional outbox. Một consumer có thể chuyển message từ `orders.in` thành sự kiện `orders.processed`:

```text
Consume orders.in
     |
Validate / DB transaction
     |
Publish orders.processed
     |
Chờ confirm + kiểm tra return
     |
Ack orders.in
```

Tình huống này phải đánh đổi và quản lý những ranh giới lỗi:

- **Publish output thành công nhưng ack input mất mạng:** input bị giao lại; output có thể phát **hai lần**.
- **DB commit thành công nhưng publish chưa confirm:** sau restart phải biết cách tái phát output.
- **Dừng publisher quá sớm:** callback còn xử lý không thể phát output; nên input chưa được ack và phải redeliver.
- **Ack input trước khi publish output đủ an toàn:** nếu crash sau ack nhưng trước output thì **mất** sự kiện downstream.

Mô hình phù hợp nhất cho nhiều workload quan trọng là **inbox/outbox**:

1. Listener dùng transaction ghi nghiệp vụ và outbox cho output.
2. Chỉ sau khi transaction DB commit, listener hoàn thành và container ack input.
3. Outbox dispatcher độc lập phát output với correlated confirms + returns.
4. Chỉ đánh dấu outbox hoàn tất khi có kết quả theo chính sách và lưu được trạng thái.
5. Dù process dừng giữa bước 2 và 3, event vẫn nằm trong DB để instance mới gửi tiếp.
6. Nếu publish đã ghi thành công nhưng confirm bị mất, retry có thể phát trùng; consumer đích chống trùng theo event ID.

Không có transaction nguyên tử tự động bao gồm **RabbitMQ consumer ack + DB commit + RabbitMQ publish** chỉ vì dùng Spring AMQP hoặc đặt `@Transactional` lên listener.

## 11. Dừng scheduler và HTTP ingress: điểm hay bị bỏ sót

Một instance có thể tạo publish theo nhiều đường:

| Nguồn | Khi nhận SIGTERM | Nếu vẫn chạy sau khi publisher đóng |
| --- | --- | --- |
| `@RabbitListener` | Container stop/drain qua registry | Listener có thể cố publish output và lỗi |
| `@Scheduled` outbox poller | Ngừng lấy thêm batch; đợi batch đang gửi hoặc giữ outbox | Bản ghi `IN_FLIGHT` có thể bị bỏ quên nếu không có lease timeout |
| HTTP controller | Trả 503 hoặc không nhận request mới; request đã nhận phải xử lý theo contract | API có thể báo thành công dù message chưa gửi |
| WebSocket/streaming request | Hoàn tất, hủy có kiểm soát và persist pending | Background callback có thể publish sau deadline |
| `@Async` / `ExecutorService` | Ngừng submit task mới, `shutdown()` rồi `awaitTermination` hữu hạn | Tác vụ còn sống có thể dùng connection đã đóng |
| Consumer dùng thư viện Java Client trực tiếp | Tự `basicCancel`/drain/close đúng channel | Registry Spring không biết consumer này |

**Quy tắc:** “Publisher pending bằng 0” chỉ có nghĩa không còn publish đã **đăng ký theo dõi**. Nếu một scheduler vẫn có thể tạo lần publish mới, điều kiện đã kiểm tra sẽ không còn đúng. Phải **khóa nguồn phát** trước khi chụp trạng thái pending.

Nếu hệ thống dùng outbox poller lease, ví dụ:

```text
PENDING -> CLAIMED (lease đến T) -> PUBLISHING
      -> ROUTED_CONFIRMED
      -> RETRY / UNKNOWN khi lỗi hoặc lease hết hạn
```

Khi shutdown, poller không claim row mới. Những row đang claim nhưng không có confirm trước deadline trở lại trạng thái có thể retry qua lease/recovery mechanism. Không xóa row chỉ vì worker đã gọi `RabbitTemplate.convertAndSend`.

## 12. Cấu hình thời gian trong Docker/Kubernetes

### 12.1. Phân biệt các loại timeout

| Timeout | Ai áp dụng? | Bảo vệ điều gì? |
| --- | --- | --- |
| DB/HTTP operation timeout | Business client | Không để callback bị treo vô hạn |
| Listener `shutdownTimeout` | Spring AMQP container | Thời gian chờ xử lý in-flight khi stop |
| Publisher await timeout | Coordinator/Outbox dispatcher | Thời gian chờ broker confirm/return |
| `spring.lifecycle.timeout-per-shutdown-phase` | Spring lifecycle processor | Thời gian chờ theo **từng phase**, không phải toàn bộ |
| Web graceful shutdown timeout | Embedded web server/Spring lifecycle | Thời gian request đang xử lý được phép hoàn tất |
| `terminationGracePeriodSeconds` | Kubernetes | Tổng thời gian từ khi bắt đầu termination đến khi có thể `SIGKILL` |
| External deployment timeout | Orchestrator/pipeline | Thời gian hệ thống chờ rollout; không trực tiếp là AMQP ack timeout |

Nếu từng timeout riêng lẻ đều dài hơn termination grace period, quá trình shutdown vẫn có thể bị cưỡng bức dừng trước khi hoàn tất.

### 12.2. Ví dụ ngân sách

Giả định một pod có thời gian grace 50 giây:

```yaml
# Fragment Kubernetes Deployment PodSpec minh họa:
spec:
  terminationGracePeriodSeconds: 50
```

Ngân sách mục tiêu:

| Giai đoạn | Thời gian dự kiến tối đa |
| --- | ---: |
| Dừng ingress, readiness/HTTP drain | 4 giây |
| Listener stop/drain | 18 giây |
| Publisher confirm/outbox result | 8 giây |
| Spring close connections, flush metrics/logs | 6 giây |
| Phần dự phòng cho jitter/SIGTERM scheduling | 14 giây |

**Các số trên là ví dụ, không phải giá trị mặc định**. Trong thực tế, các phase có thể chồng thời gian hoặc có nhiều SmartLifecycle beans, do đó phải đo bằng trace/metric thay vì chỉ cộng giấy. Đặt timeout DB/API nhỏ đủ để không vượt budget, và dự kiến xử lý duplicate sau crash.

### 12.3. Readiness không thay thế hủy Rabbit consumer

Kubernetes đưa pod ra khỏi Service endpoints sau thay đổi readiness giúp giảm HTTP traffic, **không tự ngừng** RabbitMQ consumer. RabbitMQ tiếp tục giao message cho tới khi listener container cancel hoặc channel đóng. Ngược lại, chỉ stop Rabbit listener không ngăn HTTP/scheduler tiếp tục publish. Cần cả hai phía.

Nếu có preStop hook, phải hiểu nó **tiêu tốn chính grace period của pod** và có thể chạy trước SIGTERM. Tránh một `sleep` dài ở preStop khiến ứng dụng không đủ thời gian drain thật.

### 12.4. SIGKILL và crash

Không cơ chế Java/Spring shutdown hook nào chạy được khi `SIGKILL` hoặc host mất điện. Kết luận an toàn phải dựa trên:

- RabbitMQ giữ message chưa ack và có thể requeue sau khi mất connection;
- DB dùng transaction và idempotency để chống cập nhật trùng;
- outbox bền vững giữ sự kiện publisher chưa chắc đã được xác nhận;
- producer retry có kiểm soát, consumer xử lý duplicate;
- giám sát và đối soát để phát hiện sự kiện bị kẹt.

**Graceful shutdown là tối ưu hóa để giảm redelivery và giảm công việc dang dở, không phải giao thức exactly-once.**

## 13. Quan sát shutdown và đo được thế nào là “drained”

### 13.1. Metric nên có

| Metric / sự kiện | Ý nghĩa | Gợi ý cảnh báo |
| --- | --- | --- |
| `shutdown_phase_duration_seconds` | Thời gian từng bước dừng | Vượt ngân sách phân bổ |
| `listener_inflight_count` | Callback/task xử lý đang chạy | Không về 0 sau deadline |
| RabbitMQ `messages_unacknowledged` | Delivery chưa được broker ack | Unacked cao khi rollout hoặc sau stop |
| `publisher_pending_confirm_count` | Publish đã gửi, chưa nhận kết quả | Không về 0 trước publisher deadline |
| `publisher_confirm_nack_total` | Broker/framework không xác nhận thành công | Tăng bất thường |
| `publisher_return_total` | Message không route được | Topology/routing thay đổi |
| `outbox_pending_age_seconds` | Độ tuổi outbox chưa phát an toàn | Event bị kẹt |
| `consumer_redelivery_total` | Message được giao lại | Tăng cao sau deploy, double processing |
| `shutdown_timeout_total` | Số lần listener hoặc publisher stop quá hạn | Cần sizing hoặc đổi chính sách |
| `duplicate_event_skipped_total` | Idempotency phát hiện duplicate | Tăng sau lỗi network/stop |

Không dùng delivery tag hoặc correlation ID ngẫu nhiên làm label metric có cardinality không giới hạn. Dùng chúng trong structured logs với giới hạn bảo mật.

### 13.2. Log mẫu dễ phân tích

```text
2026-11-28T15:05:00+07:00 INFO  shutdown.begin reason=SIGTERM pod=orders-v2-5
2026-11-28T15:05:00+07:00 INFO  ingress.closed newWorkAccepted=false
2026-11-28T15:05:01+07:00 INFO  listeners.stop.started registryCount=2
2026-11-28T15:05:03+07:00 INFO  listener.business.committed eventId=evt-41
2026-11-28T15:05:03+07:00 INFO  listener.ack.sent eventId=evt-41
2026-11-28T15:05:05+07:00 INFO  listeners.stop.completed
2026-11-28T15:05:05+07:00 INFO  publisher.admission.closed pending=3
2026-11-28T15:05:07+07:00 INFO  publisher.outcome eventId=evt-51 result=ROUTED_CONFIRMED
2026-11-28T15:05:07+07:00 WARN  publisher.outcome eventId=evt-52 result=UNROUTABLE
2026-11-28T15:05:08+07:00 INFO  publisher.drained pending=0
2026-11-28T15:05:08+07:00 INFO  shutdown.coordination.completed
```

`listener.ack.sent` chỉ cho biết client đã **gửi** ack, không có confirm thành công riêng cho consumer ack. Nếu mất mạng đúng thời điểm gửi, broker có thể chưa nhận; message vẫn có thể được giao lại. Giữ event ID để đối soát.

### 13.3. Khi nào có thể kết luận thành công?

Trong một lần shutdown có kiểm soát:

- Tất cả nguồn phát mới đã dừng hoặc công việc của chúng được giữ bền vững.
- Listener stop callback đã đến trước deadline; không còn tác vụ nghiệp vụ chưa được theo dõi.
- Những publisher **đang theo dõi** đã có confirm/return hoặc đã được đánh dấu UNKNOWN/PENDING bền vững.
- Spring giải phóng connection/channel theo thứ tự lifecycle; tiến trình kết thúc trước SIGKILL.
- Sau restart, outbox chưa xong được tiếp tục, message giao lại không làm thay đổi nghiệp vụ hai lần.

Nếu chỉ thỏa mãn “process đã exit code 0” hoặc “consumer count = 0” thì chưa đủ kết luận không mất dữ liệu.

## 14. Kiểm thử thực hành

### 14.1. Chuẩn bị

- RabbitMQ có queue `orders.in`, exchange `shop.events` và binding `orders.created`; bật publisher confirms và returns.
- Spring Boot ứng dụng có listener như mục 7, outbox theo event ID và `TrackedRabbitPublisher`.
- Một môi trường test có thể gửi SIGTERM, ngắt kết nối hoặc giả lập lỗi broker.
- Một bản ghi thử gồm `eventId`, `orderId`, timestamp và số lần xử lý để kiểm tra idempotency.
- Nếu dùng `@Scheduled` để phát outbox, đảm bảo nó tôn trọng gate/lease trong bài lab.

### 14.2. Ma trận tình huống

| Test | Mô phỏng | Kết quả đúng cần kiểm chứng |
| --- | --- | --- |
| T1 — Idle shutdown | Không có message/publish pending, gửi SIGTERM | Stop nhanh, không lỗi; đóng resource đúng lifecycle |
| T2 — Listener đang ghi DB | Cho DB xử lý 3 giây, SIGTERM giữa chừng | Callback có cơ hội commit rồi ack trước timeout |
| T3 — Listener quá deadline | DB sleep lâu hơn `shutdownTimeout` | Container có thể force-close channel; message chưa ack được requeue |
| T4 — Prefetch còn nhiều | Prefetch 50, handler xử lý chậm, stop | So sánh `forceStop=false` vs `true`; phần chưa xử lý có thể redeliver |
| T5 — Publisher confirm đến chậm | Broker/network trì hoãn confirm | Coordinator chờ đến timeout đã đặt; không đóng sớm |
| T6 — Confirm bị mất | Ngắt kết nối sau publish trước confirm | Outbox giữ `UNKNOWN`; retry idempotent ở lần chạy sau |
| T7 — Unroutable publish | Gửi sai routing key với mandatory | Return + confirm được phân loại `UNROUTABLE`; không đánh dấu thành công |
| T8 — Scheduler chưa stop | Cố tạo thêm publish sau gate đóng | Gate từ chối, outbox còn bản ghi để gửi sau, không mất việc |
| T9 — HTTP đã được nhận | Request đang chạy khi SIGTERM đến | Chỉ trả success khi transaction lưu nghiệp vụ/outbox đã commit |
| T10 — Consume→publish inline | Listener publish output rồi ack input | Không dừng publisher trước listener; kiểm thử tình huống duplicate |
| T11 — Manual ack thread pool | Handler submit async, callback trả sớm | Drain tính cả worker đang chạy, ack đúng channel, không double ack |
| T12 — SIGKILL | Cưỡng bức dừng khi DB/outbox đang xử lý | Hook không chạy; restart phục hồi message/outbox an toàn |
| T13 — Broker không hoạt động | Dừng app trong lúc broker rớt | Không chờ vô hạn; log UNKNOWN, giữ outbox |
| T14 — Hai instance rolling update | Stop instance A khi B vẫn chạy | B nhận redelivery có thể có, không xử lý trùng sự kiện |

**Lưu ý:** Không chạy test phá broker/force kill trên môi trường production. Lưu kết quả từ RabbitMQ Management UI, log, database và outbox để kiểm chứng đường đi message.

### 14.3. Bài tập mở rộng

1. Thử `prefetchCount=1` và `prefetchCount=50` với thời gian xử lý mỗi event 1 giây. Đo thời gian stop khi `forceStop` bật/tắt.
2. Sửa `TrackedRabbitPublisher` để trả về `CompletionStage<Outcome>` và ghi outcome vào outbox transaction-safe **trước** khi cho drain kết thúc.
3. Thêm một scheduled outbox dispatcher có lease/expiry; kiểm chứng row được instance B nhận lại sau khi A chết.
4. Đổi listener từ `AUTO` sang `MANUAL`, thêm lỗi xử lý và xử lý mọi nhánh `ack/nack/reject` trên đúng channel.
5. Tạo một routing key không có binding; chứng minh `publisher confirm ack=true` vẫn có thể kèm `return=NO_ROUTE`.
6. Tạo integration test kiểm tra **không có event bị bỏ**, chấp nhận có message bị giao lại, và state DB luôn idempotent.

**Tiêu chí đạt:** người học chứng minh được việc “dừng sạch” dựa trên trạng thái listener/publisher/outbox, không chỉ dựa trên log “Spring context closed”.

## 15. Troubleshooting: lỗi phổ biến trong shutdown

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| App exit nhanh nhưng outbox vẫn còn event chưa gửi | Đóng connection trước khi confirm hoặc outbox worker không drain | Giữ row PENDING/UNKNOWN; tích hợp publisher tracking và worker resume |
| Spring listener stop lâu hơn dự tính | Prefetch nhiều, handler DB chậm, timeout backend lớn | Điều chỉnh prefetch, `forceStop`, deadline và DB timeout |
| Sau rollout thấy message xử lý hai lần | DB commit trước ack nhưng ack mất; channel đóng | Idempotency theo eventId, không dùng delivery tag làm ID bền vững |
| Cấu hình publisher confirms nhưng thấy pending mãi | Hạ tầng callback lỗi/mất mạng, tracker không đăng ký hoặc không nhận completion | Kiểm tra `publisher-confirm-type=correlated`, connection, future, monitoring |
| Kết quả `ack=true` nhưng message không vào queue | Exchange không route được, có publisher return | Bật mandatory + returns, kiểm tra `getReturned()` và bindings |
| App stop rồi nhưng scheduler vẫn publish | Chưa khóa mọi nguồn phát mới | Dùng gate/lease và quản lý scheduler lifecycle |
| `@PreDestroy` gọi `RabbitTemplate` gặp lỗi connection closed | Bean connection factory đã/đang bị đóng | Chuyển drain sang lifecycle phase/ContextClosedEvent |
| Lúc dừng, manual ack báo unknown delivery tag | Ack trên channel khác hoặc callback async ack sau reconnect/close | Ack đúng channel, không giữ tag quá vòng đời delivery |
| Consumer vẫn còn processing sau registry stop | Custom thread pool không được container quản lý hoặc stop timeout | Track/drain worker pool riêng; timeout và idempotency |
| `forceStop=true` nhưng Ready tăng sau shutdown | Prefetched chưa ack được requeue | Hành vi được kỳ vọng, theo dõi redelivery |
| `SIGKILL` xảy ra trước khi log stop hoàn tất | Grace period nhỏ hơn thực tế, preStop hook tốn thời gian | Tăng/tối ưu ngân sách, kiểm tra timeout từng bước |
| Pod bị removed khỏi Service nhưng Rabbit listener vẫn nhận | Readiness chỉ tác động HTTP | Gọi container stop và chờ callback |
| Xóa outbox ngay khi `convertAndSend` trả về | Chưa có confirm/return chắc chắn | Chỉ chốt trạng thái outbox theo broker outcome, hoặc giữ UNKNOWN |
| Nhiều callback cùng ghi outbox status sai thứ tự | Race confirm, retry và timeout | State transition idempotent theo event ID / attempt ID |
| Dùng cùng timeout 30s cho mọi bước | Tổng vượt termination grace period | Dùng deadline chung, phân chia ngân sách hợp lý |

## 16. Câu hỏi tự kiểm tra

1. **Spring Boot graceful HTTP shutdown có tự ngừng `@RabbitListener` và đợi publisher confirms không?** Không; listener/producer có lifecycle riêng, cần cấu hình và điều phối thích hợp.
2. **Vì sao ngừng nhận việc mới phải làm trước khi đợi publisher pending về 0?** Vì một scheduler hoặc HTTP handler có thể tạo thêm publish ngay sau khi chụp snapshot, khiến kết luận drained sai.
3. **`RabbitListenerEndpointRegistry.stop(Runnable)` chờ gì?** Callback được gọi khi các container do registry quản lý hoàn thành stop theo semantics của chúng; không bao gồm outbox/publisher/consumer ngoài registry.
4. **`forceStop=true` có ack mọi message prefetched không?** Không. Nó có thể stop sau message hiện tại và requeue phần prefetched chưa xử lý.
5. **`shutdownTimeout` và `terminationGracePeriodSeconds` khác nhau ra sao?** Tham số đầu là chờ nội bộ listener container; tham số sau là deadline termination ở Kubernetes/pod.
6. **Spring `AcknowledgeMode.AUTO` có tương đương RabbitMQ autoAck không?** Không; container thường ack sau khi listener xử lý thành công. `NONE` mới tương ứng autoAck.
7. **Nếu DB đã commit rồi connection mất trước consumer ack thì sao?** Message có thể redeliver. Consumer phải idempotent theo event ID.
8. **Publisher confirm timeout có nghĩa message chưa hề vào broker?** Không. Trạng thái là UNKNOWN; retry có thể tạo bản sao.
9. **Publisher confirm ack=true có nghĩa message đã route đúng không?** Chưa đủ; kiểm tra return khi mandatory/returns bật.
10. **Tại sao không đóng connection factory bằng tay trong `@RabbitListener` hoặc `@PreDestroy`?** Có thể cắt ngang các callback/publisher còn pending và race với Spring lifecycle.
11. **Nếu listener chỉ ghi DB + outbox, dừng trước khi outbox gửi có làm mất message không?** Không nếu transaction commit bền vững và dispatcher có cơ chế resume.
12. **Có thể bảo đảm chạy graceful shutdown khi `SIGKILL` không?** Không. Cần redelivery/outbox/idempotency để chịu crash.
13. **`spring.lifecycle.timeout-per-shutdown-phase=25s` có đồng nghĩa toàn ứng dụng chỉ có 25 giây không?** Không, đó là thời gian cho **mỗi phase**; còn deadline của orchestrator.
14. **Đã stop registry rồi nhưng một custom Java Client consumer vẫn nhận message, tại sao?** Registry không quản lý consumer được tạo bên ngoài `@RabbitListener`.
15. **Tại sao cần monitor độ tuổi outbox?** Vì số publisher pending bằng 0 không chứng minh các sự kiện chưa bắt đầu publish đã được xử lý.

## 17. Ghi nhớ để áp dụng production

- **Ngừng tạo công việc mới trước, drain listener rồi publisher, sau đó để Spring giải phóng tài nguyên.**
- Với ứng dụng có consume→publish, tránh cắt publisher trước khi listener hoàn tất hoặc chuyển luồng sang **transactional outbox**.
- `shutdownTimeout`, `forceStop`, prefetch, worker pool và timeouts DB/API cần được thiết kế cùng **termination grace period**.
- Theo dõi publish bằng `CorrelationData` và xử lý **confirm + return**, không kết luận từ `convertAndSend`.
- Khi confirm hoặc ack không rõ kết quả, **giữ outbox và chấp nhận redelivery**; không tự coi message đã mất hay đã thành công.
- **Idempotency** là bắt buộc nếu muốn phục hồi đúng sau mất mạng, rollback, SIGKILL và rolling deployment.
- `ContextClosedEvent` hoặc `SmartLifecycle` có thể điều phối thứ tự, nhưng phải tránh gọi stop/close trùng và phải kiểm soát toàn bộ nguồn tạo việc.
- Kiểm thử thực tế với SIGTERM, timeout, broker disconnect, publisher return và forced termination; đánh giá bằng DB/outbox/queue metrics.

## Tài liệu tham khảo

- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `shutdownTimeout`, `forceStop`, `forceCloseChannel`, prefetch và acknowledgement modes.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `RabbitListenerEndpointRegistry`, quản lý stop/start và xử lý prefetched messages.
- [Spring AMQP — AmqpTemplate / Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, publisher confirms/returns, `RabbitTemplate.invoke` và scoped operations.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): `server.shutdown` và `spring.lifecycle.timeout-per-shutdown-phase`.
- [Spring Framework — Lifecycle and `SmartLifecycle`](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html): start/stop phases và callback.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery ack, publisher confirm và redelivery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): mất kết nối, message safety và idempotency.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connection/channel lifecycle và recovery.

