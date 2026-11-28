# SimpleMessageListenerContainer và DirectMessageListenerContainer trong Spring AMQP

## 1. Bối cảnh và mục tiêu bài học

Trong chương **Gửi nhận với Spring AMQP** thuộc module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, ứng dụng Spring Boot giao tiếp với RabbitMQ thông qua exchange, queue, binding và routing. Để nhận message bất đồng bộ, lập trình viên thường viết `@RabbitListener`. Phía sau annotation đó là một **message listener container** chịu trách nhiệm tạo consumer, quản lý channel, cấp phát thread, xác nhận message, xử lý lỗi, phục hồi consumer và dừng ứng dụng.

Spring AMQP có hai container phổ biến khi làm việc với **AMQP 0-9-1**:

- **`SimpleMessageListenerContainer` (SMLC)**: listener được gọi trên các thread do container điều phối, tách khỏi thread giao nhận của RabbitMQ Java Client.
- **`DirectMessageListenerContainer` (DMLC)**: listener được gọi trực tiếp trên thread thực thi callback của RabbitMQ Java Client.

Hai container phục vụ cùng một nghiệp vụ nhận message nhưng **cách tổ chức consumer và concurrency khác nhau**. Chọn nhầm hoặc cấu hình sai có thể khiến throughput không tăng, thread thiếu tài nguyên, message bị giao lại nhiều, hoặc nhiều queue bị ảnh hưởng khi thay đổi topology.

Sau bài học, bạn có thể:

1. Mô tả luồng đi của một message qua SMLC và DMLC.
2. Phân biệt `concurrentConsumers`/`maxConcurrentConsumers` với `consumersPerQueue`.
3. Cấu hình hai listener container bằng Spring Boot và `@RabbitListener`.
4. Chọn container dựa trên batching, cách tăng concurrency, cách thêm/bớt queue và ngân sách thread.
5. Thiết lập `prefetchCount`, `AcknowledgeMode`, retry, dead-lettering và dừng container an toàn.
6. Quan sát consumer count, unacknowledged messages, latency và thread usage để tìm nghẽn thực tế.

> **Phạm vi:** Các API trong bài thuộc `spring-rabbit` sử dụng giao thức AMQP 0-9-1, thường qua cổng 5672. **`StreamListenerContainer`** dùng RabbitMQ Stream protocol là một loại container khác, với mô hình offset và consumer riêng; không đánh đồng DMLC với native stream listener.

## 2. Listener container làm việc gì?

Giả sử publisher gửi sự kiện `OrderCreated` vào queue `orders.work`. Một listener đơn giản:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {

    @RabbitListener(queues = "orders.work")
    public void receive(String payload) {
        // Validate, áp dụng nghiệp vụ và ghi DB.
        System.out.println("Received " + payload);
    }
}
```

Ứng dụng không tự gọi `Channel.basicConsume(...)` vì Spring AMQP tạo consumer qua container. Container phụ trách:

- Lấy connection/channel từ Spring `ConnectionFactory`.
- Đăng ký consumer cho các queue được chỉ định.
- Nhận message từ RabbitMQ Java Client, chuyển đổi payload rồi gọi phương thức `@RabbitListener`.
- Theo `AcknowledgeMode`, ack sau khi xử lý thành công hoặc nack/reject khi listener lỗi.
- Điều phối concurrency, prefetch, retry/recovery và vòng đời `start()/stop()`.

**Container không thay thế trách nhiệm nghiệp vụ.** Nếu database commit rồi process crash trước ack, message có thể được giao lại; cả SMLC và DMLC vẫn cần thiết kế **idempotency theo event ID**, cấu hình publisher confirms, retry và DLQ đúng với mức độ quan trọng của dữ liệu.

### 2.1. Quan hệ giữa các thành phần

```text
Producer / RabbitTemplate
         |
  Exchange -> Binding -> Queue
                          |
              RabbitMQ Java Client
                          |
          +---------------+----------------+
          |                                |
       SMLC                             DMLC
   Internal queue                  Direct callback
          |                                |
  Container consumer thread       RabbitMQ Client thread
          |                                |
   @RabbitListener                     @RabbitListener
          |                                |
       DB / API                          DB / API
```

`@RabbitListener` có cùng cú pháp lập trình với cả hai loại; sự khác biệt nằm ở thread, cách consumer được mở và các thuộc tính quản trị của container.

## 3. SimpleMessageListenerContainer (SMLC)

### 3.1. Cơ chế hoạt động

SMLC sử dụng **hàng đợi nội bộ** để chuyển message từ RabbitMQ Java Client đến thread do Spring container quản lý:

```text
RabbitMQ -> TCP Connection -> Channel -> RabbitMQ Client dispatcher
                                         |
                                   enqueue nội bộ
                                         |
                            SMLC consumer thread
                                         |
                                   @RabbitListener
                                         |
                              DB / HTTP / nghiệp vụ
```

Mỗi SMLC consumer có một thread xử lý riêng từ `TaskExecutor` của container. Nếu một SMLC đăng ký **nhiều queue**, mỗi consumer của container có thể nhận message từ **tất cả queue đó** trên cùng channel. Điều này khác với DMLC: DMLC tạo consumer riêng cho từng queue.

Đặc trưng hữu ích:

- Phù hợp với listener xử lý nghiệp vụ có thời gian dài vì có thread container chuyên trách cho callback.
- Hỗ trợ **consumer batching** (`consumerBatchEnabled`) và thuộc tính `batchSize`.
- Hỗ trợ **tự động co giãn số consumer** trong khoảng `concurrentConsumers` đến `maxConcurrentConsumers` dựa trên thời gian hoạt động/nhàn rỗi.
- Là loại mặc định được Spring Boot cấu hình cho `@RabbitListener` khi không chỉ định loại khác.

### 3.2. Concurrency của SMLC

```java
factory.setConcurrentConsumers(2);
factory.setMaxConcurrentConsumers(6);
```

Ý nghĩa:

- Khởi đầu với **2 consumer** cho listener container.
- Khi có đủ chu kỳ hoạt động và đủ khoảng thời gian từ lần tăng trước, SMLC có thể tăng dần lên **tối đa 6 consumer**.
- Khi consumer nhàn rỗi đủ lâu, nó có thể giảm về **tối thiểu 2 consumer**.
- Đây là concurrency **của toàn container**, không phải “2 consumer trên mỗi queue”.

Spring AMQP dùng các thuộc tính điều tiết mức tăng/giảm:

| Thuộc tính SMLC | Tác dụng | Khi nào cần chỉnh |
| --- | --- | --- |
| `concurrentConsumers` | Số consumer tối thiểu/khởi tạo | Nhu cầu xử lý thường xuyên |
| `maxConcurrentConsumers` | Số consumer tối đa khi tăng tải | Giới hạn tài nguyên/DB |
| `consecutiveActiveTrigger` | Số chu kỳ active trước khi cân nhắc mở thêm consumer | Tránh tăng consumer quá nhạy |
| `startConsumerMinInterval` | Thời gian tối thiểu giữa hai lần mở thêm consumer | Hạn chế tăng quá nhanh |
| `consecutiveIdleTrigger` | Số chu kỳ idle trước khi cân nhắc giảm consumer | Tránh giảm khi tải chỉ tạm lắng |
| `stopConsumerMinInterval` | Thời gian tối thiểu giữa hai lần giảm consumer | Ổn định số consumer |
| `receiveTimeout` | Thời gian chờ mỗi lần nhận message nội bộ | Ảnh hưởng nhận diện idle và batch |
| `taskExecutor` | Thread pool nơi SMLC chạy listener | Phải đủ thread cho số consumer dự kiến |

**SMLC không có thuật toán tăng consumer ngay lập tức mỗi khi queue dài.** Cơ chế tăng/giảm dựa trên hoạt động/nhàn rỗi liên tiếp và khoảng thời gian cấu hình. Tăng `maxConcurrentConsumers` lên 100 không đồng nghĩa container sẽ chạy tức thì 100 consumer.

### 3.3. Ví dụ với nhiều queue

Một listener container đăng ký:

```java
@RabbitListener(
    queues = {"orders.work", "orders.retry.ready"},
    containerFactory = "simpleListenerFactory"
)
public void consume(String event) {
    // Một listener xử lý message từ hai queue.
}
```

Nếu `concurrentConsumers=3`, SMLC tạo **3 consumer của container**, mỗi consumer có thể nhận từ cả hai queue. Tổng consumer registration với broker theo các queue có thể nhiều hơn 3 vì mỗi SMLC consumer đăng ký trên cả hai queue, nhưng **chỉ có 3 thread consumer chuyên trách xử lý của container**. Khi bổ sung/bỏ một queue runtime, SMLC phải **tái tạo các consumer liên quan của container**, có thể gây gián đoạn ngắn đến các queue đang dùng.

Điểm quan trọng là phân biệt **số worker xử lý** với **số AMQP consumer registration trên broker**: khi một container lắng nghe nhiều queue, hai con số này không nhất thiết bằng nhau.

## 4. DirectMessageListenerContainer (DMLC)

### 4.1. Cơ chế hoạt động

DMLC bỏ tầng chuyển message qua internal queue của SMLC:

```text
RabbitMQ -> TCP Connection -> Channel
                             |
                   RabbitMQ Client dispatcher thread
                             |
                        @RabbitListener
                             |
                        DB / HTTP / nghiệp vụ
```

Trong DMLC, listener chạy trực tiếp trên thread do RabbitMQ Java Client dùng để gọi callback. DMLC vì vậy tránh một lần bàn giao giữa dispatcher thread và SMLC worker thread. **Không** nên suy ra DMLC luôn nhanh hơn: kết quả phụ thuộc logic listener, số queue, prefetch, thread pool của client, DB và broker.

Các khác biệt thực tế:

- Concurrency điều khiển bằng **`consumersPerQueue`**; không có `maxConcurrentConsumers` để tự co giãn theo tải như SMLC.
- Mỗi consumer cho một queue dùng **channel riêng**.
- Thay đổi danh sách queue runtime thường ít ảnh hưởng hơn: thêm hoặc bỏ consumer của queue đó mà không phải hủy toàn bộ consumer của các queue khác.
- DMLC hỗ trợ `messagesPerAck` và `ackTimeout` để gom acknowledgement trong chế độ phù hợp; **không** có `batchSize`/`consumerBatchEnabled` của SMLC.
- Phải đảm bảo RabbitMQ Java Client dispatcher thread pool đủ sức chạy các callback đang xử lý.

### 4.2. Concurrency của DMLC

```java
factory.setConsumersPerQueue(2);
```

Với một listener container lắng nghe 3 queue, DMLC yêu cầu **2 consumer cho mỗi queue**, tức tổng cộng **6 consumer registration** và về cơ bản mỗi registration có channel riêng. Nếu mỗi queue có 2 consumer, đây vẫn là cách RabbitMQ phân phối message giữa các consumer của **cùng queue**; không phải một message được phát bản sao tới cả hai consumer.

`consumersPerQueue` có thể được **thay đổi bằng code lúc container đang chạy**, số consumer sẽ được điều chỉnh; nhưng DMLC **không có autoscaling tích hợp theo mức active/idle** như SMLC.

### 4.3. Thread pool của DMLC nằm ở đâu?

Với SMLC, `taskExecutor` của container thực sự chạy listener. Với DMLC, callback được gọi từ **executor của RabbitMQ Java Client**, được cấu hình thông qua connection factory. `taskExecutor` đặt trên DMLC chủ yếu phục vụ công việc quản lý/giám sát consumer, **không biến nó thành executor chạy listener**.

Điều này có hậu quả vận hành:

- Nếu listener DMLC block lâu trong DB/API, dispatcher thread bị giữ lâu.
- Nếu nhiều DMLC cùng chia sẻ connection factory, số callback muốn chạy song song có thể vượt số thread client cung cấp.
- Tăng `consumersPerQueue` mà không tăng đủ năng lực executor/DB có thể làm latency **xấu đi**.
- Khi cần custom thread pool, xem phần **Threading and Asynchronous Consumers** của Spring AMQP và cấu hình executor tại `CachingConnectionFactory`/RabbitMQ Java Client theo phiên bản đang dùng.

**DMLC không có nghĩa là chạy đồng bộ trên HTTP request thread hay main thread.** Nó vẫn nhận message bất đồng bộ; “Direct” chỉ nói rằng callback đi thẳng qua thread delivery của RabbitMQ client.

## 5. So sánh SMLC và DMLC theo tiêu chí kỹ thuật

| Tiêu chí | SMLC | DMLC |
| --- | --- | --- |
| Đường đi message | Java Client → internal queue → container consumer thread | Java Client → callback thread → listener |
| Thread chạy listener | Thread của container `TaskExecutor` | Thread của RabbitMQ Java Client executor |
| Cấu hình concurrency chính | `concurrentConsumers` và `maxConcurrentConsumers` | `consumersPerQueue` |
| Tự tăng/giảm consumer theo hoạt động | **Có**, trong khoảng min/max | **Không**; chỉnh count bằng code/config |
| Một container lắng nghe 2 queue | Mỗi worker consumer của container nhận từ cả hai | Consumer riêng từng queue |
| Thêm/bớt queue runtime | Thường recycle toàn bộ consumer của container | Chỉ consumer của queue thay đổi |
| Consumer-side batching | Có `consumerBatchEnabled`/`batchSize` | Không hỗ trợ consumer-side batching của SMLC |
| Gom acks | `batchSize` khi dùng chế độ phù hợp | `messagesPerAck` + `ackTimeout` |
| Transaction kết hợp gom acks | Hỗ trợ batch transaction qua `batchSize` | `messagesPerAck` không dùng với transacted channel |
| Bảo đảm thứ tự khi có nhiều consumer | Không tự có thứ tự toàn cục | Không tự có thứ tự toàn cục |
| Manual ack | Hỗ trợ | Hỗ trợ |
| Quản lý consumer & Spring lifecycle | Có | Có |
| Trường hợp hợp lý | Tải thay đổi, cần autoscale/batch, cách xử lý thread dễ tách | Nhiều queue thay đổi động, muốn giảm handoff, kiểm soát consumer/queue rõ |
| Mặc định của Spring Boot | Thông thường là loại được auto-configure | Chọn bằng property hoặc factory riêng |

Không nên chọn DMLC chỉ vì chữ “Direct”, cũng không nên chọn SMLC chỉ vì chữ “Simple”. Hai container có thể phục vụ classic queue/quorum queue qua AMQP 0-9-1; lựa chọn container khác với lựa chọn **loại queue**.

## 6. Triển khai với Spring Boot: ví dụ chạy được về mặt cấu hình

### 6.1. Dependency và topology tối thiểu

Sử dụng `spring-boot-starter-amqp` với Java 17+ (hoặc phiên bản Java tương thích Spring Boot bạn đang dùng). Spring Boot quản lý phiên bản Spring AMQP qua dependency management.

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

File `application.yml` trong môi trường dev:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    # username/password cấp qua secret hoặc biến môi trường.
```

Tạo hai queue ví dụ dưới đây. Mục đích của bài là container, không phải demo các queue type phức tạp:

```java
package example.messaging;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class WorkQueues {

    @Bean
    public Queue ordersQueue() {
        return QueueBuilder.durable("orders.work").build();
    }

    @Bean
    public Queue alertsQueue() {
        return QueueBuilder.durable("alerts.work").build();
    }
}
```

Spring Boot có thể tạo `RabbitAdmin` và khai báo những `Queue` bean này khi kết nối AMQP được thiết lập, theo cấu hình admin. Đối với môi trường có IaC/provisioning riêng, cần thống nhất nơi quản lý topology để tránh mâu thuẫn với queue đã tồn tại. Nếu vhost có default queue type khác classic, `durable(...).build()` không tự ép queue thành classic.

### 6.2. Khai báo hai container factory riêng

Hai factory dùng chung **Spring `ConnectionFactory`**, nhưng có thiết lập concurrency độc lập.

```java
package example.messaging;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitListenerFactories {

    @Bean("simpleListenerFactory")
    public SimpleRabbitListenerContainerFactory simpleListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // Ví dụ: khi listener ném exception, không requeue vô hạn.
        // Muốn giữ message lỗi phải cấu hình DLX/DLQ trước.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("directListenerFactory")
    public DirectRabbitListenerContainerFactory directListenerFactory(
            ConnectionFactory connectionFactory) {

        DirectRabbitListenerContainerFactory factory =
                new DirectRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setConsumersPerQueue(2);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Đây là ví dụ minh họa tạo factory trực tiếp. Trong ứng dụng Spring Boot thật, nếu cần giữ **mọi cấu hình Boot đã áp dụng cho default factory** như message converter, observation hoặc retry interceptor, cân nhắc dùng `SimpleRabbitListenerContainerFactoryConfigurer` và `DirectRabbitListenerContainerFactoryConfigurer` để khởi tạo factory bổ sung rồi ghi đè những thuộc tính muốn thay.

Lưu ý rằng `setDefaultRequeueRejected(false)` áp dụng khi container xử lý exception và quyết định reject/nack trong chính sách tương ứng. **Nếu không có DLX/DLQ**, message bị reject không requeue có thể mất. Để retry trước khi dead-letter, cấu hình retry advice/recovery hoặc topology retry có giới hạn, không chỉ bật một flag.

### 6.3. Sử dụng hai factory trong listener

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class WorkListeners {

    @RabbitListener(
        id = "order-processing",
        queues = "orders.work",
        containerFactory = "simpleListenerFactory"
    )
    public void handleOrder(String payload) {
        validateAndApply(payload); // hoàn tất trước khi return
    }

    @RabbitListener(
        id = "alert-processing",
        queues = "alerts.work",
        containerFactory = "directListenerFactory"
    )
    public void handleAlert(String payload) {
        sendAlert(payload); // xử lý theo nghiệp vụ, có timeout
    }

    private void validateAndApply(String payload) {
        System.out.printf("Order [%s] thread=%s%n",
                payload, Thread.currentThread().getName());
    }

    private void sendAlert(String payload) {
        System.out.printf("Alert [%s] thread=%s%n",
                payload, Thread.currentThread().getName());
    }
}
```

Ở cả hai phương thức, Spring gọi listener bằng callback bất đồng bộ khi có message. Khác biệt thread sẽ lộ ra qua log `Thread.currentThread().getName()`, nhưng tên thread cụ thể không phải API contract; nên quan sát cùng thông tin bean/container và queue.

Tham số `containerFactory` phải trỏ đúng **tên bean** đã khai báo. Nếu ứng dụng có nhiều factory tùy biến và không có bean mặc định với tên `rabbitListenerContainerFactory`, listener không khai báo `containerFactory` có thể không tìm được factory cần dùng. Trong ví dụ, mỗi listener chỉ định rõ factory để loại bỏ mơ hồ.

### 6.4. Cấu hình nhanh bằng Spring Boot properties

Nếu chỉ muốn **đổi loại container mặc định** cho tất cả listener sử dụng auto-configured factory:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 20
        acknowledge-mode: auto
```

Hoặc để dùng SMLC:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 20
        acknowledge-mode: auto
```

`spring.rabbitmq.listener.type` chọn kiểu **factory mặc định của Boot** nếu ứng dụng để Boot tự cấu hình factory đó. Nó **không tự thay thế** các factory tùy biến `simpleListenerFactory`/`directListenerFactory` được chỉ định tường minh ở `@RabbitListener`.

## 7. Override concurrency ngay trên @RabbitListener

Spring AMQP hỗ trợ thuộc tính `concurrency` trong annotation. Ý nghĩa phụ thuộc container:

```java
// SMLC: từ 2 đến tối đa 5 consumer (tự co giãn trong khoảng).
@RabbitListener(
    queues = "orders.work",
    containerFactory = "simpleListenerFactory",
    concurrency = "2-5"
)
public void processOrder(String payload) {
    // ...
}

// DMLC: 3 consumer TRÊN MỖI QUEUE, không phải min-max.
@RabbitListener(
    queues = "alerts.work",
    containerFactory = "directListenerFactory",
    concurrency = "3"
)
public void processAlert(String payload) {
    // ...
}
```

Các method trên là **biến thể minh họa**, không nên khai báo trùng với listener cùng queue ở mục 6 nếu không chủ đích tạo nhiều consumer cạnh tranh. Giá trị annotation sẽ **ghi đè** concurrency tương ứng trên factory của listener đó.

Cú pháp `"2-5"` hợp lệ với **SMLC**, nhưng **không hợp lệ với DMLC**: DMLC đòi hỏi một số nguyên biểu thị `consumersPerQueue`.

### 7.1. Bài toán nhiều queue: đếm consumer đúng

Giả sử container lắng nghe `orders.work` và `alerts.work`:

| Cấu hình | Worker/consumer logic | Đăng ký consumer trên broker | Hệ quả |
| --- | --- | --- | --- |
| SMLC `concurrentConsumers=3` | 3 thread consumer của SMLC; mỗi consumer nhận cả hai queue | Thường **3 registration/queue**, tổng 6 | Một worker SMLC có thể xử lý message của cả hai queue |
| DMLC `consumersPerQueue=3` | 3 consumer riêng cho mỗi queue | **3 registration/queue**, tổng 6 | Các queue được quản lý consumer tách biệt |

Hai cấu hình cùng có thể tạo 6 consumer registration tại broker nhưng **khác cách thread và channel được dùng**. Khi nhìn Management UI, đừng chỉ đếm tổng consumer mà kết luận chúng đang dùng cùng kiến trúc.

## 8. Prefetch, acknowledgement, lỗi và retry

### 8.1. Prefetch đặt giới hạn công việc chưa hoàn thành

`setPrefetchCount(20)` thường khiến broker cho phép tối đa khoảng **20 delivery chưa được ack trên mỗi consumer** (tùy QoS). Ước lượng sức chứa đang in-flight:

```text
2 consumer x prefetch 20 = tối đa khoảng 40 unacknowledged
6 consumer x prefetch 20 = tối đa khoảng 120 unacknowledged
```

Đây là ước lượng cấp ứng dụng trong tình huống một queue, một listener, không có global QoS hay cấu hình khác. Trong SMLC lắng nghe nhiều queue, mỗi consumer sử dụng channel riêng và giới hạn QoS liên quan tới cách broker áp dụng trên những registration của consumer đó; cần kiểm tra thực tế nếu muốn tính tổng chính xác.

**Tăng prefetch** có thể cải thiện throughput khi handler nhanh, nhưng gây tốn bộ nhớ và message chưa ack bị giữ nhiều. Với message lớn, xử lý chậm, hoặc yêu cầu trật tự nghiêm ngặt, nên thử `prefetch=1` hoặc giá trị nhỏ, đồng thời cân nhắc số consumer.

### 8.2. Ba chế độ acknowledge của Spring AMQP

| `AcknowledgeMode` | Ai xác nhận? | Khi dùng | Điều cần tránh |
| --- | --- | --- | --- |
| `AUTO` (mặc định) | Container ack sau khi listener xử lý thành công; lỗi được quyết định theo error/requeue policy | Đa số `@RabbitListener` đồng bộ | Nhầm với RabbitMQ `autoAck=true` |
| `MANUAL` | Ứng dụng gọi `Channel.basicAck` / `basicNack` / `basicReject` | Khi cần quyết định sau transaction hoặc xử lý đặc biệt | Ack sai channel, ack trùng, quên ack |
| `NONE` | Không gửi consumer ack; tương ứng RabbitMQ auto-ack | Chỉ khi có thể chấp nhận mất xử lý do crash | Dùng cho payment/stock quan trọng |

Ở `AUTO`, Spring **không** tự làm transaction DB + RabbitMQ trở nên exactly-once. Nếu DB commit nhưng mất mạng trước ack, message có thể redeliver. Dùng khóa `eventId`, transaction idempotent hoặc inbox pattern để chống xử lý trùng.

### 8.3. Ví dụ manual ack với DMLC

Đây là biến thể **độc lập** dùng factory manual ack, tránh dùng cùng queue hai listener trong lúc làm bài lab. Ta tạo factory chuyên dụng:

```java
@Bean("directManualFactory")
DirectRabbitListenerContainerFactory directManualFactory(
        ConnectionFactory connectionFactory) {
    DirectRabbitListenerContainerFactory f =
            new DirectRabbitListenerContainerFactory();
    f.setConnectionFactory(connectionFactory);
    f.setConsumersPerQueue(1);
    f.setPrefetchCount(10);
    f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
    return f;
}
```

Listener:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentManualListener {

    @RabbitListener(
        queues = "payments.work",
        containerFactory = "directManualFactory"
    )
    public void consume(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            processPaymentIdempotently(message.getBody());
        } catch (InvalidPaymentException permanent) {
            // Cần DLX + DLQ để lưu message lỗi thay vì bị loại bỏ.
            channel.basicReject(tag, false);
            return;
        } catch (RuntimeException transientFailure) {
            // Demo: requeue ngay; production phải có retry giới hạn/backoff.
            channel.basicNack(tag, false, true);
            return;
        }

        // Dùng chính channel nhận delivery; một tag chỉ ack một lần.
        channel.basicAck(tag, false);
    }

    private void processPaymentIdempotently(byte[] body) {
        // Giả lập xử lý đồng bộ, chờ DB commit trước khi trả về.
    }

    private static final class InvalidPaymentException
            extends RuntimeException { }
}
```

**Quan trọng:** Nếu `basicAck` lỗi do connection thay đổi, **không** mặc định gửi thêm `basicNack` cùng tag trong catch chung. Một message chỉ được kết thúc theo đúng chính sách của từng delivery; dựa vào redelivery và idempotency khi không chắc ack đã đến broker.

Bài mẫu dùng manual ack để cho thấy nguyên lý, không có đủ thành phần retry, DLX, DB transaction và bảo mật cho production.

### 8.4. Lỗi trong listener

Khi listener ném exception trong chế độ `AUTO`, container gọi error handler và quyết định việc reject/requeue theo chính sách. Một số cấu hình quan trọng:

- `defaultRequeueRejected=true` (mặc định) có thể khiến lỗi lặp vô hạn nếu message liên tục thất bại.
- `defaultRequeueRejected=false` có thể đẩy message vào DLQ thông qua DLX nếu topology đúng, hoặc loại bỏ message nếu không có đường dead-letter.
- `AmqpRejectAndDontRequeueException` cho phép chủ động ngăn requeue trong đường xử lý lỗi phù hợp.
- Retry interceptor dùng để thử lại với giới hạn/backoff trước khi reject/dead-letter; cần thống nhất với retry/delivery limit cấp broker, đặc biệt khi dùng quorum queue.
- Lỗi dạng không thể chuyển đổi payload có thể được `ConditionalRejectingErrorHandler` coi là fatal; hãy kiểm tra log và policy hiện hành.

**SMLC và DMLC không tự quyết định đúng “3 lần retry rồi DLQ”** chỉ từ loại container. Đó là cấu hình retry và topology/consumer error handling riêng.

## 9. Batching và các hạn chế quan trọng

### 9.1. `batchSize` của SMLC

Với SMLC, `batchSize` có thể điều chỉnh số message được nhận/xác nhận trong một nhóm khi dùng `AcknowledgeMode.AUTO`, hoặc phạm vi transaction khi dùng channel transacted. Kết hợp `consumerBatchEnabled=true`, nó còn cho phép **consumer-side batching**: gom nhiều message producer gửi riêng lẻ thành một batch để listener xử lý.

Ví dụ ý tưởng:

```java
factory.setBatchSize(20);
factory.setConsumerBatchEnabled(true);
```

Để nhận batch trong listener, phải cấu hình đúng listener adapter/signature tương thích (ví dụ `List<Message>`), debatching, transaction và chiến lược xử lý cả batch. Nếu một message trong batch lỗi, cần hiểu cách container reject và nguy cơ redelivery toàn batch. **Không** sao chép cấu hình này sang DMLC.

### 9.2. `messagesPerAck` và `ackTimeout` của DMLC

DMLC có thể gom nhiều ack để giảm lưu lượng xác nhận:

```java
// Chỉ dùng trong cấu hình ack AUTO phù hợp, không phải MANUAL.
factory.setMessagesPerAck(20);
factory.setAckTimeout(1_000L);
```

`messagesPerAck` = 20 nghĩa là container hướng tới gửi ack sau một nhóm message; `ackTimeout` là ngưỡng thời gian gần đúng để xả các ack còn chờ, được kiểm tra theo các mốc hoạt động/monitor. Khi xử lý lỗi, các ack đang chờ có thể được gửi trước khi reject message lỗi.

Các hệ quả:

- Có thể **tăng số message nhận lại** sau crash vì nhiều message đã xử lý nhưng chưa kịp ack.
- `messagesPerAck` **không dùng với transacted channel**.
- `batchSize` của SMLC và `messagesPerAck` của DMLC **không đồng nghĩa** với API gửi một `List<Message>` tới listener.
- Nếu `prefetchCount` nhỏ hơn số message cần gom, container có thể điều chỉnh prefetch tương ứng.
- Nếu đang dùng manual ack, đừng bật grouped auto-ack mà không kiểm tra rõ semantics của phiên bản Spring AMQP.

Chọn mức batching bằng thử nghiệm về throughput, redelivery sau lỗi, batch latency và độ lớn message; không tối ưu chỉ dựa trên số ack giảm được.

## 10. Quản lý queue động, recovery và lifecycle

### 10.1. Thêm hoặc bỏ queue trong lúc chạy

Cả hai container cho phép thay đổi danh sách queue runtime. Khác biệt:

- **SMLC:** khi thêm/bỏ queue, các consumer của container thường bị hủy và tạo lại sau khi hoàn tất prefetch, vì mỗi consumer đang lắng nghe tập queue chung.
- **DMLC:** thêm hoặc hủy consumer riêng của queue được thay đổi, ít tác động đến consumer những queue còn lại.

Khi hệ thống thường xuyên subscribe/unsubscribe các queue riêng theo tenant hoặc loại công việc, đặc tính của DMLC giúp giảm nhiễu. Tuy nhiên **nhiều queue đồng nghĩa nhiều channel/consumer**, nên cần tính đến giới hạn tài nguyên broker và executor.

Lưu ý: runtime add/remove queue không phải thao tác đổi loại queue, không tự tạo binding mới và không sửa `QueueBuilder`; topology vẫn cần được quản lý độc lập.

### 10.2. Mất kết nối và khởi động lại consumer

Container xử lý lifecycle consumer, bao gồm nỗ lực kết nối lại khi gặp các lỗi có thể phục hồi. SMLC và DMLC có cấu hình recovery khác nhau: SMLC có `recoveryInterval`/`recoveryBackOff`; DMLC có `monitorInterval`, và cùng hỗ trợ theo dõi consumer.

Không nên tự viết vòng lặp gọi `basicConsume` bên trong `@RabbitListener` khi container đã quản lý consumer. Cũng không nên giả định tất cả lỗi đều recover được: authentication, queue thiếu, queue declaration mismatch hoặc permission error cần xử lý nguyên nhân.

### 10.3. Dừng ứng dụng đúng thứ tự

Khi Spring context dừng, listener containers tham gia lifecycle qua cơ chế của Spring. Ứng dụng vẫn cần:

1. Ngừng nhận request và dừng tạo công việc mới.
2. Yêu cầu listener container ngừng nhận message; chờ handler đang chạy theo giới hạn thời gian đã cấu hình.
3. Hoàn tất transaction, ack/nack hợp lệ, publisher confirms nếu có luồng publish phụ thuộc.
4. Đóng các tài nguyên nghiệp vụ liên quan theo lifecycle Spring.

`shutdownTimeout` là thời gian SMLC chờ in-flight khi stop; DMLC có cơ chế lifecycle riêng. Không coi `shutdownTimeout` là giải pháp cho một DB operation treo vô hạn. Cần timeout tại DB/API và đảm bảo graceful termination window của container runtime đủ dài; khi bị kill cưỡng bức, unacked deliveries vẫn có thể redeliver.

## 11. Chọn container theo tình huống thực tế

### 11.1. Kịch bản A: xử lý đơn hàng có tải thay đổi

**Yêu cầu:** Ban ngày 100 message/giây, giờ cao điểm 1.000 message/giây, thời gian xử lý mỗi message 20–80 ms, database có giới hạn connection.

Lựa chọn khởi đầu: **SMLC** với `concurrentConsumers=2`, `maxConcurrentConsumers=8` và `prefetchCount=20`. Quan sát mức active, số thread và thời gian query DB trước khi tăng max.

Lý do: SMLC có cơ chế autoscaling consumer bên trong khoảng đã cấu hình. Tuy nhiên, nếu DB đã bão hòa, tăng consumer chỉ làm queue chờ ở database chuyển thành request tranh chấp tài nguyên.

### 11.2. Kịch bản B: hàng chục queue tenant thay đổi liên tục

**Yêu cầu:** Các queue tenant được thêm/bỏ khi cấu hình thay đổi; muốn queue còn lại ít bị gián đoạn bởi việc thay đổi subscription.

Lựa chọn khởi đầu: **DMLC** với `consumersPerQueue=1` hoặc 2, kiểm tra tổng consumer/channel và executor của RabbitMQ Client. Bổ sung cơ chế quản lý tenant thay đổi danh sách queue một cách có kiểm soát.

Lý do: DMLC quản lý consumer riêng theo queue, ít recycle consumer không liên quan khi danh sách queue đổi. Giá phải trả là số consumer/channel tăng theo số queue.

### 11.3. Kịch bản C: gom hàng loạt message để xử lý batch

**Yêu cầu:** Cần gom nhiều event rời rạc thành một batch để xử lý với transaction hoặc chuyển đổi tổng hợp.

Lựa chọn khởi đầu: **SMLC** với `consumerBatchEnabled` và `batchSize`, sau khi kiểm tra listener batch signature, partial batch timeout và xử lý lỗi từng batch. DMLC không có consumer-side batching tương ứng.

### 11.4. Kịch bản D: low latency, callback ngắn, queue ổn định

**Yêu cầu:** Mỗi message chỉ cập nhật cache/metric nhanh, số consumer cố định, mục tiêu giảm bước chuyển thread.

Lựa chọn có thể thử: **DMLC**. Đo thực tế end-to-end latency và worker saturation so với SMLC; tránh kết luận DMLC luôn vượt trội trong mọi workload.

### 11.5. Trường hợp cần thứ tự theo thực thể nghiệp vụ

Dù là SMLC hay DMLC, đặt 5 consumer cạnh tranh trên một queue **không bảo đảm callback hoàn tất đúng thứ tự gửi**. Nếu các event của cùng một tài khoản/đơn hàng cần thứ tự nghiêm ngặt, cân nhắc:

- Một consumer với prefetch nhỏ, chấp nhận throughput giới hạn; hoặc
- Phân vùng message theo entity key và xử lý tuần tự trong từng partition/shard; hoặc
- Dùng entity version, idempotency và optimistic locking để bảo vệ DB.

`Single Active Consumer` là tính năng RabbitMQ cấp queue/consumer group; nó khác với **SMLC** (“Simple Message Listener Container”). Đừng nhầm hai tên viết tắt.

## 12. Kế hoạch kiểm thử so sánh trực tiếp

Thiết lập hai queue và gửi mỗi queue 1.000 message có `eventId`. Chạy lần lượt một listener SMLC, một listener DMLC để tránh đếm lẫn. Mỗi listener ghi log:

```text
timestamp | containerId | queue | threadName | eventId | processingMs | redelivered
```

Thực hiện kiểm chứng:

| Bài test | Thay đổi | Điều cần đối chiếu |
| --- | --- | --- |
| T1 — 1 consumer | SMLC min=max=1, DMLC consumersPerQueue=1 | Cả hai đều xử lý message; tên thread và độ trễ khác |
| T2 — Tăng tải | SMLC min=2/max=6, DMLC consumersPerQueue=2 | SMLC có thể tự tăng; DMLC giữ số consumer cấu hình |
| T3 — Hai queue | Mỗi container đăng ký hai queue | Số registration, channel và thread thực tế |
| T4 — Thêm queue runtime | Thêm queue thứ ba khi đang hoạt động | SMLC recycle nhiều consumer; DMLC chủ yếu thay consumer queue liên quan |
| T5 — DB chậm | Cho listener sleep/DB chậm có kiểm soát | Queue Ready/Unacked, latency, thread pool saturation |
| T6 — Prefetch | So sánh prefetch 1, 20, 100 | Throughput, bộ nhớ, số unacked và độ công bằng |
| T7 — Listener throw | Giả lập lỗi xử lý | Ack/requeue/DLQ theo error policy, không lặp vô hạn |
| T8 — Kill sau DB commit | Kết thúc process trước ack | Duplicate được chặn bằng eventId |
| T9 — Batch | Bật SMLC consumer-side batching | Số batch, partial batch, lỗi và redelivery |
| T10 — Shutdown | SIGTERM khi còn message đang chạy | Container stop, thời gian drain, số redelivery |

**Không chạy hai listener test trên cùng một queue rồi đo chúng như hai hệ thống độc lập**: chúng trở thành competing consumers, chia message, khiến kết quả benchmark sai. Dùng queue tách biệt hoặc chạy nối tiếp với dữ liệu tái lập được.

### 12.1. Các metric đáng theo dõi

- RabbitMQ `messages_ready`, `messages_unacknowledged`, số consumer, delivery rate và ack rate cho từng queue.
- Số thread thực thi listener, thread pool usage và thời gian callback; riêng DMLC cần kiểm tra executor của RabbitMQ Client.
- Thời gian xử lý DB/API, tỉ lệ exception, retry, redelivery, DLQ depth.
- Số consumer thực tế (min/max), khoảng thời gian SMLC scale lên/xuống và tổng channel per connection.
- Tổng số event xử lý thành công theo `eventId` và số event bị phát hiện xử lý trùng.
- Consumer start/stop/recovery events và thời gian ngừng nhận khi queue được thêm/bỏ.

### 12.2. Một số lỗi cấu hình phổ biến

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `concurrency="2-6"` làm DMLC lỗi | DMLC chỉ nhận số nguyên cho consumersPerQueue | Dùng `"2"` hoặc `"3"` với DMLC |
| Đặt `maxConcurrentConsumers` nhưng DMLC không tự tăng | Thuộc tính chỉ áp dụng SMLC | Dùng SMLC hoặc autoscaling ngoài theo metric |
| Thêm queue khiến consumer các queue khác khởi động lại | SMLC recycle consumer khi thay danh sách queue | DMLC nếu workload cần thay queue động |
| Tăng consumersPerQueue mà throughput không đổi | Client dispatcher pool hoặc DB bị nghẽn | Đo thread/DB, tinh chỉnh executor và prefetch |
| `AUTO` bị hiểu là Rabbit autoAck | Spring AUTO ack sau listener thành công | Phân biệt với `NONE` |
| Manual ack xong vẫn unacked | Tag sai, channel khác, listener thiếu nhánh ack/nack | Log delivery tag/channel và xử lý mọi nhánh lỗi |
| Lỗi business lặp mãi | default requeue hoặc retry không giới hạn | Retry có backoff/max attempts, DLQ |
| Bật `messagesPerAck` với transaction | DMLC không hỗ trợ tổ hợp này | Dùng thiết kế khác hoặc SMLC batchSize |
| Container không nhận message dù app chạy | Queue chưa tồn tại, thiếu permission/binding, consumer startup lỗi | Xem log container + Management UI |
| Nhiều message bị xử lý lại sau crash | Ack theo batch, prefetch lớn hoặc DB commit trước ack | Giảm batch/điều chỉnh prefetch, idempotency |
| Hai message cùng order được xử lý đảo thứ tự | Nhiều consumer/async processing | Giảm concurrency hoặc phân vùng theo key/version |
| Dừng app lâu | Handler DB/API không có timeout hoặc drain budget ngắn | Cấu hình timeout và graceful shutdown |

## 13. Câu hỏi tự kiểm tra

1. **SMLC và DMLC khác nhau cốt lõi ở đâu?** — SMLC bàn giao message qua internal queue sang thread container; DMLC gọi listener trên thread của RabbitMQ Java Client.
2. **DMLC có dùng `maxConcurrentConsumers` để tự scale không?** — Không. Dùng `consumersPerQueue` và điều chỉnh số consumer khi cần.
3. **SMLC đặt `concurrentConsumers=2`, `maxConcurrentConsumers=6` có luôn chạy 6 consumer không?** — Không. Nó khởi đầu ở 2 và có thể tăng/giảm trong khoảng theo activity và thời gian.
4. **DMLC lắng nghe 4 queue với `consumersPerQueue=3` thì có bao nhiêu consumer registration?** — 12 khi tất cả queue/consumer đã đăng ký thành công.
5. **Trong Spring AMQP, `AcknowledgeMode.AUTO` có đồng nghĩa autoAck của broker không?** — Không. Container thường ack sau khi listener hoàn tất; `NONE` mới tương ứng RabbitMQ autoAck.
6. **Container nào hỗ trợ `consumerBatchEnabled`?** — SMLC.
7. **DMLC có cơ chế giảm ack không?** — Có `messagesPerAck` và `ackTimeout` trong điều kiện phù hợp, nhưng không hỗ trợ transaction cho chế độ gom ack đó.
8. **Khi một queue được bỏ runtime, container nào ít ảnh hưởng queue còn lại hơn?** — Thông thường DMLC.
9. **Tăng prefetch từ 20 lên 200 có chắc tăng throughput không?** — Không. Nó còn có thể tăng unacked, bộ nhớ và rủi ro redelivery.
10. **DMLC listener chạy thread nào?** — Thread dispatcher do RabbitMQ Java Client sử dụng; không phải `taskExecutor` của DMLC để chạy listener.
11. **Tại sao cả hai cần idempotency?** — DB có thể commit trong khi ack chưa đến broker, dẫn đến redelivery sau lỗi kết nối.
12. **Muốn thứ tự nghiêm ngặt của một tài khoản với nhiều consumer nên làm gì?** — Thiết kế partition theo key hoặc hạn chế concurrency/kiểm tra version, không chỉ đổi loại container.

## 14. Ghi nhớ

- **SMLC**: dedicated container consumer threads, internal handoff, `concurrentConsumers`/`maxConcurrentConsumers`, autoscaling và consumer-side batching.
- **DMLC**: trực tiếp trên RabbitMQ Client callback thread, `consumersPerQueue`, thay đổi queue ít ảnh hưởng queue khác, không có autoscaling nội bộ theo active/idle.
- **`@RabbitListener` giữ cú pháp chung**; chọn loại bằng `containerFactory`, `spring.rabbitmq.listener.type` hoặc cấu hình container trực tiếp.
- **Ack, prefetch, retry và idempotency áp dụng cho cả hai**, không phải tính năng chỉ một container mới có.
- **Đếm consumer theo queue, đếm thread theo cơ chế của từng container** và luôn kiểm chứng bằng metric thay vì đoán từ cấu hình.
- Lựa chọn nên dựa trên pattern tải, số queue, tính năng batching, yêu cầu latency, năng lực executor, transaction và khả năng vận hành.

## Tài liệu tham khảo

- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): kiến trúc và giới hạn SMLC/DMLC.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): cách điều chỉnh concurrency cho hai container.
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): thread container, RabbitMQ Client executor và lưu ý sizing.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): thuộc tính, acknowledge modes, QoS, batching, recovery và lifecycle.
- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener`, `concurrency` và container factories.
- [Spring AMQP — Listener Container Queues](https://docs.spring.io/spring-amqp/reference/amqp/listener-queues.html): thêm/bớt queue khi container đang hoạt động.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `spring.rabbitmq.listener.type` và auto-configured factory.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ý nghĩa ack/reject, redelivery, publisher confirm.

