# Nhận theo lô và phân biệt lô gửi với lô do consumer gom

> **Chương:** Gửi nhận với Spring AMQP  
> **Phạm vi:** RabbitMQ qua AMQP 0-9-1, Spring AMQP/Spring Boot, `@RabbitListener` và `BatchingRabbitTemplate`.

## 1. Vì sao có hai kiểu batch?

Một dịch vụ xử lý đơn hàng nhận hàng nghìn sự kiện mỗi giây. Nếu ghi từng sự kiện riêng lẻ vào kho dữ liệu, chi phí tạo transaction và gọi I/O có thể cao. Ta muốn gom nhiều sự kiện để ghi theo lô. Nhưng từ “batch” có thể chỉ **hai thao tác ở hai phía khác nhau của RabbitMQ**:

1. **Producer-created batch (lô do bên gửi tạo):** phía gửi đóng gói nhiều thông điệp logic thành **một AMQP message vật lý** trước khi publish đến RabbitMQ.
2. **Consumer-created batch (lô do consumer gom):** phía gửi publish **từng AMQP message vật lý riêng biệt**; listener container thu thập nhiều lần nhận rồi gọi một lần vào method nhận `List<...>`.

Cả hai đều có thể dẫn đến lời gọi `@RabbitListener` nhận một `List`, nhưng hành vi trên broker, khả năng xử lý lỗi và độ bền dữ liệu khác nhau.

Sau bài học, bạn có thể:

- Nhận diện chính xác batch tạo ở producer, batch gom ở consumer và batch chỉ dùng để điều chỉnh ack/transaction.
- Cấu hình `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, `SimpleRabbitListenerContainerFactory`, `batchListener`, `consumerBatchEnabled` và `batchSize`.
- Viết listener nhận `List<String>`, `List<Message>` hoặc `List<org.springframework.messaging.Message<T>>`.
- Dự đoán batch không đủ số lượng, batch có số phần tử vượt ngưỡng, thời gian chờ, retry, redelivery và tác động của `prefetch`.
- Chọn chiến lược xử lý lỗi và idempotency khi thao tác theo lô.

## 2. Phân biệt thông điệp vật lý và thông điệp logic

**Thông điệp logic** là một sự kiện nghiệp vụ, chẳng hạn `OrderCreated(orderId)`. **Thông điệp vật lý** là một delivery được RabbitMQ đưa vào queue và truyền đến consumer qua giao thức AMQP. Các khái niệm chỉ trùng nhau khi mỗi sự kiện được publish thành một AMQP message riêng biệt.

| Tiêu chí | Producer-created batch | Consumer-created batch |
| --- | --- | --- |
| Ai gom? | `BatchingRabbitTemplate` ở publisher | `SimpleMessageListenerContainer` ở consumer |
| Số AMQP message trên broker | Thường **1** message vật lý chứa **N** payload logic | **N** message vật lý độc lập |
| Queue biết từng bản ghi? | Không; queue giữ payload đã đóng gói | Có; mỗi bản ghi là một message riêng |
| Cách tái tạo danh sách | Spring đọc metadata `springBatchFormat` và tách body | Container thu thập các delivery thành một `List` |
| Thành phần cấu hình quan trọng | `SimpleBatchingStrategy`, `BatchingRabbitTemplate` | `consumerBatchEnabled`, `batchSize`, `receiveTimeout` |
| Khi thất bại một bản ghi | Broker chỉ thấy message vật lý chứa toàn bộ batch | Có thể thiết kế giải quyết từng delivery; callback theo batch cần cẩn trọng |
| Khi phù hợp | Giảm số lượt publish, người gửi và nhận cùng hiểu định dạng batch | Tối ưu xử lý DB/API theo lô nhưng vẫn muốn từng message tồn tại độc lập |

```mermaid
flowchart TB
    subgraph P["Producer-created batch"]
      P1["Event A"] --> PB["BatchingRabbitTemplate"]
      P2["Event B"] --> PB
      P3["Event C"] --> PB
      PB -->|"1 AMQP message có 3 phần"| PQ["RabbitMQ queue"]
      PQ --> PD["Debatching"]
      PD --> PL["List: A, B, C"]
    end
    subgraph C["Consumer-created batch"]
      C1["AMQP message A"] --> CQ["RabbitMQ queue"]
      C2["AMQP message B"] --> CQ
      C3["AMQP message C"] --> CQ
      CQ -->|"3 deliveries"| CC["Consumer container"]
      CC --> CL["List: A, B, C"]
    end
```

**Ghi nhớ:** `List<T>` trong method listener mô tả cách ứng dụng **nhận** dữ liệu, không đủ để kết luận dữ liệu được publish lên broker theo lô.

## 3. Bước chuẩn bị: hai queue để thử nghiệm độc lập

Bài minh họa với `RabbitTemplate`, `BatchingRabbitTemplate` và `@RabbitListener`, trong ứng dụng Spring Boot có dependency Spring AMQP dành cho **RabbitMQ AMQP 0-9-1**. Với Spring Boot 3.x và các bản Boot 4.0/4.1, dùng `spring-boot-starter-amqp`; với Boot 4.2+, xem starter `spring-boot-starter-rabbitmq` theo tài liệu phiên bản tương ứng.

Chạy một RabbitMQ cục bộ và cấu hình connection như bình thường. Phần dưới chỉ tập trung vào batch; ví dụ dùng payload kiểu chuỗi để không phụ thuộc JSON converter.

Khai báo exchange direct cùng hai queue, tránh việc hai listener cạnh tranh tiêu thụ cùng một queue:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BatchTopology {
    public static final String EXCHANGE = "demo.batch.events";
    public static final String PRODUCER_QUEUE = "demo.batch.producer";
    public static final String CONSUMER_QUEUE = "demo.batch.consumer";
    public static final String PRODUCER_KEY = "producer.batched";
    public static final String CONSUMER_KEY = "consumer.discrete";

    @Bean
    DirectExchange demoBatchExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue producerBatchQueue() {
        return QueueBuilder.durable(PRODUCER_QUEUE).build();
    }

    @Bean
    Queue consumerBatchQueue() {
        return QueueBuilder.durable(CONSUMER_QUEUE).build();
    }

    @Bean
    Binding producerBinding(
            @Qualifier("producerBatchQueue") Queue producerQueue,
            DirectExchange demoBatchExchange) {
        return BindingBuilder.bind(producerQueue)
                .to(demoBatchExchange).with(PRODUCER_KEY);
    }

    @Bean
    Binding consumerBinding(
            @Qualifier("consumerBatchQueue") Queue consumerQueue,
            DirectExchange demoBatchExchange) {
        return BindingBuilder.bind(consumerQueue)
                .to(demoBatchExchange).with(CONSUMER_KEY);
    }
}
```

Spring Boot thường tự tạo `ConnectionFactory` và khai báo các bean topology trên broker khi kết nối. Nếu topology được quản lý riêng, hãy bảo đảm exchange/queue/binding tương ứng đã tồn tại trước khi thử.

## 4. Trường hợp A — producer tạo batch trước khi gửi

### 4.1. `BatchingRabbitTemplate` hoạt động thế nào?

`BatchingRabbitTemplate` là biến thể của `RabbitTemplate`. Khi gọi `send`/`convertAndSend`, nó đặt các message vào bộ đệm do `BatchingStrategy` quản lý. Đến khi batch đủ số lượng, vượt giới hạn body, hết timeout hoặc được `flush`, template mới publish payload đã ghép đến RabbitMQ.

`SimpleBatchingStrategy(batchSize, bufferLimit, timeout)` cung cấp ba ngưỡng:

| Tham số | Ý nghĩa |
| --- | --- |
| `batchSize` | Số message logic tối đa dự kiến ghép thành một lần gửi |
| `bufferLimit` | Giới hạn byte để tránh tạo payload ghép quá lớn; có thể làm batch được gửi sớm |
| `timeout` | Thời gian tối đa để giải phóng batch chưa đầy theo chiến lược gửi |
| `flush()` | Chủ động đẩy batch đang tích lũy ra broker |

`SimpleBatchingStrategy` dùng dạng `lengthHeader4`: body gồm các phần, mỗi phần đứng sau một trường độ dài nhị phân 4 byte. Metadata `springBatchFormat=lengthHeader4` báo cho Spring AMQP phía nhận rằng body phải được debatch. Đây là **định dạng batch của Spring AMQP**, không phải cách RabbitMQ tự hiểu nhiều message riêng bên trong một delivery.

Chiến lược đơn giản này gom các message có **cùng exchange và routing key**; nếu cần gửi nhiều tuyến khác nhau, hãy lựa chọn mô hình/template phù hợp thay vì giả định một batch có thể trộn nhiều địa chỉ tùy ý.

### 4.2. Cấu hình một template gửi riêng và một template batching

```java
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration(proxyBeanMethods = false)
public class BatchSenderConfig {
    @Bean
    ThreadPoolTaskScheduler batchTaskScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("rabbit-batch-");
        return scheduler;
    }

    @Bean("plainRabbitTemplate")
    RabbitTemplate plainRabbitTemplate(ConnectionFactory connectionFactory) {
        return new RabbitTemplate(connectionFactory);
    }

    @Bean("batchingRabbitTemplate")
    BatchingRabbitTemplate batchingRabbitTemplate(
            ConnectionFactory connectionFactory,
            ThreadPoolTaskScheduler batchTaskScheduler) {
        return new BatchingRabbitTemplate(
                connectionFactory,
                new SimpleBatchingStrategy(5, 64 * 1024, 1_000),
                batchTaskScheduler
        );
    }
}
```

Các tên bean tách biệt cho phép ví dụ so sánh gửi từng message với gửi batch mà không lẫn template. `batchSize=5`, `bufferLimit=64 KiB` và `timeout=1000 ms` là giá trị thực hành, không phải mặc định hay khuyến nghị dùng nguyên xi ở production. `ThreadPoolTaskScheduler` giúp gửi những batch chưa đầy khi hết hạn.

Gửi 5 sự kiện logic:

```java
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class BatchDemoPublisher {
    private final RabbitTemplate plainTemplate;
    private final BatchingRabbitTemplate batchingTemplate;

    public BatchDemoPublisher(
            @Qualifier("plainRabbitTemplate") RabbitTemplate plainTemplate,
            @Qualifier("batchingRabbitTemplate") BatchingRabbitTemplate batchingTemplate) {
        this.plainTemplate = plainTemplate;
        this.batchingTemplate = batchingTemplate;
    }

    public void sendProducerBatch() {
        for (int i = 1; i <= 5; i++) {
            batchingTemplate.convertAndSend(
                    BatchTopology.EXCHANGE,
                    BatchTopology.PRODUCER_KEY,
                    "P-" + i
            );
        }
        // Đảm bảo đẩy phần còn tồn trong buffer khi muốn kết thúc đợt gửi.
        batchingTemplate.flush();
    }

    public void sendFiveIndependentMessages() {
        for (int i = 1; i <= 5; i++) {
            plainTemplate.convertAndSend(
                    BatchTopology.EXCHANGE,
                    BatchTopology.CONSUMER_KEY,
                    "C-" + i
            );
        }
    }
}
```

Ở lượt gọi `sendProducerBatch()`, 5 lần `convertAndSend` thường tạo **một AMQP message vật lý** chứa 5 chuỗi logic. Nếu message quá lớn hoặc timeout/flush xảy ra trước, sẽ có nhiều batch nhỏ hơn. `sendFiveIndependentMessages()` tạo **5 AMQP message vật lý riêng biệt**.

**Rủi ro quan trọng:** message còn nằm trong bộ nhớ producer có thể mất khi tiến trình chết trước khi được publish. Batching không thay thế publisher confirm, durable queue, lưu trữ nguồn phát hoặc transactional outbox. Publisher confirm xác nhận **message vật lý** đã gửi, không tự xác nhận độc lập từng phần logic.

## 5. Nhận lô do producer tạo

### 5.1. Nhận từng phần như listener thường

Theo mặc định, container có thể tự debatch message chứa `springBatchFormat` và gọi method listener **mỗi lần cho một phần logic**:

```java
@RabbitListener(queues = BatchTopology.PRODUCER_QUEUE)
public void onSinglePart(String payload) {
    System.out.println("Received part: " + payload);
}
```

Với ví dụ 5 phần, dự kiến method được gọi 5 lần mặc dù broker chỉ gửi một delivery vật lý. Không chạy listener này cùng lúc với listener `List` phía dưới trên cùng queue trong lúc thử nghiệm, vì chúng sẽ cạnh tranh lấy message.

### 5.2. Nhận cả danh sách bằng `batchListener`

Để method chỉ được gọi một lần với toàn bộ lô do producer gửi, dùng container factory bật `batchListener`, nhưng **chưa bật** `consumerBatchEnabled`:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ProducerBatchReceiverConfig {
    @Bean("producerBatchListenerFactory")
    SimpleRabbitListenerContainerFactory producerBatchListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setBatchListener(true);
        // Không setConsumerBatchEnabled(true) trong trường hợp này.
        return factory;
    }
}
```

```java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ProducerBatchReceiver {
    @RabbitListener(
            queues = BatchTopology.PRODUCER_QUEUE,
            containerFactory = "producerBatchListenerFactory"
    )
    public void handleProducerBatch(List<String> payloads) {
        System.out.println("Producer batch: " + payloads);
    }
}
```

Kết quả dự kiến: `Producer batch: [P-1, P-2, P-3, P-4, P-5]`.

Ở chế độ này, bộ nhận/adapter tạo `List` bằng cách debatch các phần trong message vật lý của producer. Nó **không chủ động chờ để gom nhiều message vật lý riêng biệt**. Khi `batchListener=true` mà `consumerBatchEnabled=false`, Spring chuyển cách debatching cho listener adapter (thay vì container gọi từng phần).

Nếu có nhu cầu nhận thông tin properties của từng phần, có thể khai báo `List<org.springframework.amqp.core.Message>` để lấy raw bytes; hoặc `List<org.springframework.messaging.Message<T>>` để lấy payload đã chuyển đổi cùng headers.

## 6. Trường hợp B — consumer gom các message gửi riêng lẻ

### 6.1. Các flag phải bật đúng

Đây mới là cơ chế “gom ở phía nhận”:

- `consumerBatchEnabled=true`: cho phép container gom nhiều delivery từ broker.
- `batchListener=true`: listener nhận `List` thay vì xử lý từng message; Spring AMQP 3.0+ cũng tự bật chế độ listener batch khi bật `consumerBatchEnabled`, nhưng khai báo tường minh giúp dễ đọc.
- `deBatchingEnabled=true`: bắt buộc khi consumer gom batch, để các batch do producer gửi được mở thành các phần logic trước khi đưa vào danh sách.
- `batchSize=N`: ngưỡng số **message vật lý** nhận từ broker trước khi giao một lô cho listener.
- `receiveTimeout` và (từ Spring AMQP 3.1.2) `batchReceiveTimeout`: giới hạn chờ một phần hoặc cả quá trình gom, để lưu lượng thấp vẫn được xử lý.

Sử dụng `SimpleRabbitListenerContainerFactory` và `SimpleMessageListenerContainer`. `DirectRabbitListenerContainerFactory` không cung cấp consumer-side batching như `SimpleRabbitListenerContainerFactory`; nó chỉ có thể hỗ trợ debatch các lô từ producer.

### 6.2. Cấu hình factory

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ConsumerBatchReceiverConfig {
    @Bean("consumerBatchListenerFactory")
    SimpleRabbitListenerContainerFactory consumerBatchListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConsumerBatchEnabled(true);
        factory.setBatchListener(true);
        factory.setDeBatchingEnabled(true);
        factory.setBatchSize(4);
        factory.setReceiveTimeout(1_000L);
        factory.setBatchReceiveTimeout(1_500L); // Spring AMQP >= 3.1.2
        factory.setPrefetchCount(8);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false); // demo: tránh requeue vô hạn

        return factory;
    }
}
```

`batchReceiveTimeout` khống chế **tổng thời gian thu thập** batch; `receiveTimeout` ảnh hưởng thời gian chờ tiếp một lần nhận. Khi chỉ đến 2 message, listener không cần đợi mãi cho đủ 4; một phần batch sẽ được giao khi hết điều kiện chờ. Tăng `batchSize` thường cải thiện hiệu quả I/O theo lô nhưng cũng làm tăng độ trễ cho message đầu tiên khi lưu lượng thưa.

Ví dụ listener:

```java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ConsumerBatchReceiver {
    @RabbitListener(
            queues = BatchTopology.CONSUMER_QUEUE,
            containerFactory = "consumerBatchListenerFactory"
    )
    public void persist(List<String> payloads) {
        System.out.printf("Consumer collected %d records: %s%n",
                payloads.size(), payloads);

        // Trong ứng dụng thật: ghi DB theo một lô và kiểm soát idempotency.
        // Trả về bình thường để container xử lý ack ở chế độ AUTO.
    }
}
```

Nếu publish 5 message độc lập, với `batchSize=4` có thể thấy một callback 4 phần tử và một callback 1 phần tử; kết quả cụ thể phụ thuộc thời điểm nhận, timeout, concurrency và lưu lượng. Không nên coi ranh giới callback là phân đoạn nghiệp vụ cố định.

### 6.3. Dùng `application.yml` khi thích cấu hình qua Spring Boot

Tùy phiên bản Boot, có thể bật consumer batching cho **simple listener mặc định** như sau:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        consumer-batch-enabled: true
        batch-size: 4
        receive-timeout: 1s
        prefetch: 8
```

`consumer-batch-enabled` và `batch-size` là cấu hình gom message vật lý; với listener method cụ thể vẫn cần bảo đảm factory tương ứng dùng batch listener. Nếu cần nhiều listener có cấu hình khác nhau, factory riêng như phần trên dễ kiểm soát hơn. `batchReceiveTimeout` cũng có thể được cấu hình trực tiếp trên factory; ở Spring AMQP 4.2+ có thể override `batchSize`/`batchReceiveTimeout` theo từng `@RabbitListener`, nhưng **override không tự bật consumer batching**.

## 7. Vì sao một danh sách có thể lớn hơn `batchSize`?

Đây là tình huống dễ nhầm nhất khi cả producer và consumer đều dùng batch.

Giả sử producer gửi:

- Message vật lý M1 chứa 5 sự kiện logic `A1...A5`.
- Message vật lý M2 chứa 1 sự kiện `B1`.
- Message vật lý M3 chứa 1 sự kiện `C1`.

Consumer dùng `consumerBatchEnabled=true`, `batchSize=3`, `deBatchingEnabled=true`. Container gom **3 message vật lý**, sau đó debatch và đưa **7 phần tử logic** vào một lần gọi listener.

```text
RabbitMQ queue:
  M1 = [A1,A2,A3,A4,A5]   (1 physical delivery)
  M2 = B1                (1 physical delivery)
  M3 = C1                (1 physical delivery)

Consumer batchSize = 3 physical messages
  -> nhận M1, M2, M3
  -> debatch M1
  -> listener(List) = [A1,A2,A3,A4,A5,B1,C1]
  -> list.size() = 7 > batchSize (3)
```

**`batchSize` trong consumer-side batching đếm message vật lý**, không trực tiếp giới hạn tuyệt đối `List.size()`. Đó cũng là lý do không thể dùng `batchSize` để bảo đảm danh sách chiếm ít hơn một lượng RAM cố định. Hãy tính đến giới hạn kích thước payload ở producer và lượng bộ nhớ của consumer.

## 8. `batchSize` không đồng nghĩa với “listener nhận batch”

Trong `SimpleMessageListenerContainer`, `batchSize` còn có các vai trò ngoài việc gom bản ghi:

| Cấu hình | Hành vi |
| --- | --- |
| `batchSize=10`, `consumerBatchEnabled=false`, listener nhận `String` | Listener vẫn có thể được gọi **từng message**; `batchSize` liên quan tần suất ack hoặc số message mỗi transaction |
| `batchListener=true`, `consumerBatchEnabled=false` | Nhận `List` cho **lô do producer tạo**, không gom các delivery độc lập thành lô |
| `consumerBatchEnabled=true`, `batchListener=true` | Gom các delivery vật lý từ broker rồi giao `List`; tự debatch producer batch khi gặp |
| `prefetchCount=10` | Broker có thể gửi trước tối đa khoảng 10 delivery chưa ack cho consumer; không đồng nghĩa callback có 10 phần tử |

Ở chế độ `AcknowledgeMode.AUTO`, framework gửi acknowledgement sau khi listener xử lý thành công theo chính sách của container; điều này không có nghĩa việc lưu toàn bộ batch đã trở thành transaction nguyên tử giữa RabbitMQ và database. Khi `batchSize` lớn hơn `prefetchCount` trong `SimpleMessageListenerContainer`, framework có thể nâng prefetch để tránh không bao giờ gom đủ lô.

Một batch listener không phù hợp với kiểu `@RabbitListener` đa phương thức (`@RabbitHandler` chọn overload), và không hỗ trợ reply trực tiếp theo kiểu RPC có một response tương ứng từng message trong batch.

## 9. Chữ ký listener: List nào để dùng?

```java
// 1) Chỉ cần business payload, không cần message properties:
@RabbitListener(
        queues = BatchTopology.CONSUMER_QUEUE,
        containerFactory = "consumerBatchListenerFactory"
)
public void values(List<String> values) {
    // ...
}

// 2) Cần đọc byte payload + MessageProperties của Spring AMQP:
@RabbitListener(
        queues = BatchTopology.CONSUMER_QUEUE,
        containerFactory = "consumerBatchListenerFactory"
)
public void raw(List<org.springframework.amqp.core.Message> messages) {
    // Message#getBody(), getMessageProperties()
}

// 3) Payload đã chuyển đổi và headers theo Spring Messaging:
@RabbitListener(
        queues = BatchTopology.CONSUMER_QUEUE,
        containerFactory = "consumerBatchListenerFactory"
)
public void typed(
        List<org.springframework.messaging.Message<String>> messages) {
    // Message#getPayload(), getHeaders()
}
```

**Lưu ý:** Ba method trên chỉ minh họa **ba chữ ký thay thế**; khi chạy thử, chỉ kích hoạt **một listener trên queue tương ứng** để không cạnh tranh phân phối. Nếu dùng DTO `OrderEvent` thay `String`, hãy cấu hình JSON `MessageConverter` tương thích Spring AMQP của dự án và thống nhất schema producer–consumer.

Khi cần xác định phần cuối cùng của **producer batch** nhưng vẫn xử lý từng phần, Spring AMQP cung cấp `AmqpHeaders.LAST_IN_BATCH` và `AmqpHeaders.BATCH_SIZE`. Đây là thông tin về phần logic sau debatch, không phải một cơ chế giao dịch mới.

## 10. Acknowledgement, lỗi giữa batch và redelivery

### 10.1. Producer batch: broker chỉ nhìn thấy một delivery

Một producer batch gồm `A`, `B`, `C` nhưng được truyền như một AMQP message vật lý. Nếu callback listener xử lý `A` thành công, `B` thất bại, container phải xử lý lỗi ở mức **delivery vật lý chứa cả batch**. RabbitMQ không thể tự `nack` riêng `B` bên trong payload đã ghép. Nếu requeue, toàn bộ lô vật lý có thể được phát lại; `A` cũng có thể được xử lý lần nữa.

Khi đẩy vào dead-letter exchange, broker cũng dead-letter **message vật lý đã ghép**; nếu mục tiêu là dead-letter từng phần logic, ứng dụng phải triển khai tách, lưu và publish lại từng sự kiện thất bại theo cách có kiểm soát.

### 10.2. Consumer batch: nhiều delivery độc lập nhưng callback là một lần

Ở consumer batch, RabbitMQ vẫn quản lý từng delivery vật lý riêng. Tuy nhiên, nếu method xử lý `List` rồi ném exception, framework có thể áp dụng ack/reject/requeue cho **nhiều delivery đang chờ**; đừng giả định nó tự phát hiện record nào thất bại để retry đúng record đó.

Khi có logic “thử ghi batch rồi fallback ghi từng record”, phải thiết kế rõ cách xác nhận từng message và tránh ack trước khi dữ liệu đã bền vững. Với `AcknowledgeMode.MANUAL`, listener phải dùng delivery tag/channel phù hợp và tự ack/nack chính xác các delivery; nhầm `multiple=true` có thể xác nhận luôn những delivery chưa xử lý. Đừng tự thêm `basicAck` trong listener đã dùng chế độ `AUTO`.

Spring AMQP khuyến cáo **thận trọng với retry interceptor dành cho consumer-created batch**: sau khi batch thất bại, framework không xác định được chính xác phần tử hỏng để recovery từng message. Nếu nghiệp vụ đòi retry/DLQ từng sự kiện, cân nhắc listener xử lý từng message hoặc workflow có trạng thái xử lý riêng từng record.

### 10.3. Bảo đảm idempotency và transaction

Giả sử listener nhận `[evt-1, evt-2, evt-3]`, xử lý xong `evt-1` và `evt-2` nhưng kết nối bị mất trước ack. Khi RabbitMQ giao lại, các sự kiện đã thành công có thể xuất hiện lần nữa.

Một cách tiếp cận đáng tin cậy là gán `eventId` bất biến cho từng sự kiện, rồi lưu việc đã xử lý vào database bằng unique constraint/trong cùng transaction với thay đổi nghiệp vụ:

```text
for each event in delivered batch:
    begin database transaction
      if eventId already processed: skip safely
      else:
        apply business change
        insert processed_event(eventId)
    commit

return success only after all required records are durable
```

Đây là pseudocode mô tả nguyên tắc; cách phân phối transaction thực tế có thể là một transaction bao cả lô hoặc nhiều transaction độc lập. Nếu cần phân loại bản ghi lỗi, nên lưu kết quả theo `eventId` để khi redelivery không gây tác dụng phụ lặp.

## 11. Hiệu năng và giới hạn tải

Batching giúp giảm overhead mỗi lần publish hoặc mỗi lần gọi DB, nhưng đổi lại có chi phí đợi, sử dụng bộ nhớ và tăng độ khó xử lý lỗi.

| Tùy chọn | Tăng lên có thể giúp | Đổi lại cần kiểm soát |
| --- | --- | --- |
| Producer `batchSize` | Ít lần publish hơn | Chờ đầy batch; mất thêm dữ liệu chưa publish nếu process chết |
| Producer `bufferLimit` | Chứa lô lớn hơn | Memory và kích thước AMQP message tăng |
| Producer `timeout` | Tăng khả năng gom đủ lô | Tăng publish latency cho sự kiện đầu tiên |
| Consumer `batchSize` | Giảm số lần gọi xử lý/DB | Độ trễ, lượng message chưa ack, kích thước `List` |
| `batchReceiveTimeout` | Gom thêm message ở lưu lượng thấp | Độ trễ tối đa khi gom |
| `prefetchCount` | Duy trì đủ delivery để xử lý | Nhiều message unacked mỗi consumer, tốn bộ nhớ |
| `concurrency` | Tăng xử lý song song | Thêm kết nối/channel, cạnh tranh tài nguyên và thay đổi thứ tự xử lý |

Cần đo **throughput (msg/s logic)**, **p50/p95/p99 latency từ publish đến xử lý**, **queue depth**, **unacked count**, **batch-size phân phối**, **retry/DLQ rate**, **CPU, RAM** và thời gian commit DB. Không nên so sánh chỉ trên số message hiển thị trong RabbitMQ Management UI vì producer batch làm số message **vật lý** thấp hơn số sự kiện **logic**.

Nếu cần độ trễ thấp, batch cỡ nhỏ và timeout ngắn thường dễ kiểm soát hơn. Nếu yêu cầu nhất quán và xử lý lỗi từng sự kiện nghiêm ngặt, ưu tiên producer gửi các message độc lập rồi để consumer gom cho thao tác DB, kết hợp idempotency và các lựa chọn ack phù hợp.

## 12. Thực hành ba thí nghiệm để phân biệt tận mắt

### Thí nghiệm A — producer gửi một batch vật lý

1. Chạy broker với topology của mục 3, cấu hình `BatchSenderConfig` và `ProducerBatchReceiver` có `producerBatchListenerFactory`.
2. Gọi `sendProducerBatch()` từ một `CommandLineRunner`, test hoặc controller nội bộ.
3. Quan sát listener nhận một danh sách khoảng 5 phần tử: `[P-1, P-2, P-3, P-4, P-5]`.
4. Tạm tắt listener, gửi lại một batch, quan sát số message **ready** trên queue; khi đủ 5 phần, thường thấy **1 message vật lý**.

Thay `batchSize` của `SimpleBatchingStrategy` thành `10`, gửi chỉ 3 phần và đợi timeout; kiểm tra batch ngắn được giải phóng dù chưa đủ 10.

### Thí nghiệm B — consumer gom các message riêng lẻ

1. Chạy `ConsumerBatchReceiver` với `consumerBatchListenerFactory`, `batchSize=4`.
2. Gọi `sendFiveIndependentMessages()`.
3. Quan sát các callback chứa các nhóm `C-...`. Kích thước từng nhóm có thể là 4 rồi 1, hoặc nhỏ hơn do timing.
4. Tạm tắt listener, gửi lại 5 message và xem queue; có **5 message vật lý** riêng biệt.

Tiếp tục gửi 1 message rồi đợi quá thời gian gom; xác nhận listener xử lý lô ngắn, không bị kẹt chờ đủ 4.

### Thí nghiệm C — kết hợp hai cơ chế

Trong một môi trường test riêng, định tuyến một producer-created batch chứa 5 phần và thêm hai message riêng vào **cùng queue** được xử lý bởi consumer factory có `consumerBatchEnabled=true`, `batchSize=3`. Khi 3 delivery được gom đủ, số phần tử logic có thể bằng 7; thử in cả `messages.size()` và số delivery vật lý để chứng minh `batchSize` không phải giới hạn của danh sách logic.

**Tiêu chí đạt:** Học viên giải thích được vì sao 5 bản ghi có thể tương ứng 1 hoặc 5 message trong queue, vì sao `batchSize=3` có thể cho `List` 7 phần tử, và vì sao lỗi 1 phần tử của producer batch không thể `nack` riêng bằng broker.

## 13. Các lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| Listener chỉ nhận một `String` mỗi lần | Chưa bật batch listener hoặc đang dùng factory thường | Xem `containerFactory` và `batchListener` |
| Đặt `batchSize=10` nhưng callback không thành `List` | `consumerBatchEnabled` vẫn `false` | Phân biệt ack batch với consumer batching |
| Bật `batchListener` nhưng message độc lập không được gom | Chỉ kích hoạt producer batch adapter | Bật `consumerBatchEnabled=true` trên simple factory |
| `List.size()` lớn hơn `batchSize` | Có producer batch được debatch | Đếm physical delivery và logical record |
| Không đủ `batchSize` vẫn gọi listener | Timeout làm giao partial batch | Kiểm tra `receiveTimeout`/`batchReceiveTimeout` |
| Bản ghi đã ghi DB bị lặp | Requeue/redelivery sau lỗi hoặc mất ack | Dùng `eventId`, unique constraint và idempotency |
| DLQ chứa một payload lớn thay vì bản ghi lỗi | Producer batch chỉ là một AMQP message | Thiết kế recover/tách sự kiện lỗi ở ứng dụng |
| Không thấy tăng throughput khi tăng batch | Bottleneck ở DB, CPU, mạng, converter hoặc contention | Đo các chỉ số end-to-end thay vì chỉ đếm callback |

## 14. Câu hỏi kiểm tra

1. Producer đã publish 20 sự kiện qua `BatchingRabbitTemplate` với `batchSize=10`. Nếu không vượt buffer/timeout, RabbitMQ nhận bao nhiêu message vật lý?
2. Cùng 20 sự kiện đó được publish riêng qua `RabbitTemplate`; consumer đặt `batchSize=5`, `consumerBatchEnabled=true`. Queue nhận bao nhiêu message vật lý, listener có thể được gọi bao nhiêu lần?
3. `batchListener=true` nhưng `consumerBatchEnabled=false` có tự gom 5 message riêng thành một callback không? Vì sao?
4. Vì sao producer batch với 8 phần tử và consumer batch `batchSize=3` không bảo đảm `List.size() <= 3`?
5. Nếu phần thứ ba trong producer batch lỗi, broker có thể chỉ dead-letter phần đó mà không cần ứng dụng tách lại không?
6. Cần bảo vệ điều gì để khi consumer batch bị retry, dữ liệu đã xử lý không bị ghi trùng?
7. Một hệ thống muốn tối ưu bulk insert nhưng vẫn cần retry từng sự kiện độc lập nên ưu tiên mô hình nào, và cần đánh đổi gì?

## Tài liệu tham khảo

- [Spring AMQP — Sending Messages: Batching](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Batched Messages / Debatching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/de-batching.html)
- [Spring AMQP — @RabbitListener with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Resilience, Retry with Batch Listeners](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
