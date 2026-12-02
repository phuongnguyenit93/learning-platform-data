# Concurrency, prefetch và giới hạn luồng nghiệp vụ

> **Chương:** Gửi nhận với Spring AMQP  
> **Phạm vi:** Điều chỉnh số consumer xử lý song song trong Spring Boot/Spring AMQP, điều tiết lượng message chưa ACK bằng RabbitMQ prefetch (QoS), kết hợp giới hạn tài nguyên nghiệp vụ, xử lý lỗi và giám sát hiệu năng.

## 1. Vấn đề: tại sao tăng consumer chưa chắc tăng throughput?

Một ứng dụng xử lý sự kiện `orders.created` từ RabbitMQ. Mỗi message yêu cầu tra cứu database, kiểm tra tồn kho rồi gọi API của dịch vụ vận chuyển. Khi chỉ có một consumer, queue tích tụ 20.000 message. Nhóm phát triển tăng consumer từ 2 lên 20 để xử lý nhanh hơn. Hậu quả: database hết connection, dịch vụ vận chuyển trả `429 Too Many Requests`, thời gian xử lý tăng và RabbitMQ liên tục giao lại message lỗi.

Vấn đề nằm ở **ba đại lượng khác nhau**:

1. **Concurrency**: số consumer có thể xử lý song song.
2. **Prefetch**: số message broker cho phép một consumer nhận mà chưa ACK tại cùng thời điểm.
3. **Giới hạn nghiệp vụ**: số thao tác database, request HTTP, transaction hoặc tác vụ CPU mà hệ thống phía sau có thể chịu.

Thay đổi một đại lượng mà không nhìn hai đại lượng còn lại dễ tạo nghẽn cổ chai mới.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích cơ chế concurrency và prefetch, cách chúng tác động đến lượng message `unacked`.
- Cấu hình `SimpleRabbitListenerContainerFactory` hoặc `DirectRabbitListenerContainerFactory`, cũng như các thuộc tính `spring.rabbitmq.listener.*` trong Spring Boot.
- Chọn concurrency và prefetch dựa trên thời gian xử lý, tốc độ message đến và giới hạn database/API.
- Phân biệt Spring acknowledgement mode với AMQP auto-ack và biết khi nào cần manual acknowledgement.
- Thiết kế backpressure, retry và giám sát để hệ thống tăng throughput có kiểm soát.

## 2. Luồng xử lý từ RabbitMQ đến nghiệp vụ

```mermaid
flowchart LR
    P[Producer] --> E{Exchange}
    E --> Q[(orders.created.q)]
    Q --> C1[Consumer 1]
    Q --> C2[Consumer 2]
    Q --> C3[Consumer N]
    C1 --> B[Business Service]
    C2 --> B
    C3 --> B
    B --> D[(Database pool)]
    B --> H[External HTTP API]
    C1 -.->|ACK / NACK| Q
    C2 -.->|ACK / NACK| Q
    C3 -.->|ACK / NACK| Q
```

Một queue RabbitMQ có thể có nhiều consumer cùng đăng ký. Broker phân phối các delivery giữa chúng; **một message trong một queue không mặc nhiên được xử lý bởi tất cả consumer**. Đây là mô hình competing consumers. Nếu nhiều dịch vụ khác nhau cần nhận mỗi sự kiện, thường cần queue riêng cho từng dịch vụ và binding vào cùng exchange.

Khi dùng `@RabbitListener` với listener container chạy đồng bộ, một consumer thường thực thi **một invocation của listener tại một thời điểm**. Thêm consumer có thể tăng số message xử lý song song, nhưng không tạo thêm khả năng cho database hay API đích.

Các khái niệm dễ nhầm:

| Đại lượng | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `concurrency` | consumer | Số consumer hoạt động của một listener container |
| `prefetch` | message/consumer | Hạn mức delivery chưa ACK mà broker có thể cấp cho consumer |
| `ready` | message | Message đang chờ trong queue, chưa được giao cho consumer |
| `unacked` | message | Message đã giao nhưng chưa nhận ACK cuối cùng từ consumer |
| `throughput` | message/giây | Tốc độ xử lý thành công/ACK, không chỉ tốc độ nhận |
| `processing latency` | thời gian/message | Thời gian làm nghiệp vụ cho từng delivery |
| `backlog age` | thời gian | Độ tuổi các message đang chờ xử lý |

**Ví dụ:** 5 consumer với prefetch 8 có thể có tối đa khoảng **40 message đang chờ ACK** cho queue đó trong instance, khi QoS theo consumer và không có ràng buộc khác. Điều này **không có nghĩa 40 tác vụ nghiệp vụ đang chạy song song**: nếu listener đồng bộ, chỉ khoảng 5 invocation đang xử lý, số còn lại có thể đang nằm trong vùng chờ delivery của consumer.

## 3. Concurrency: điều chỉnh số consumer song song

Trong Spring AMQP, `@RabbitListener` được hỗ trợ bởi listener container. Hai kiểu container phổ biến là:

- **`SimpleMessageListenerContainer` (SMLC):** có cơ chế tăng/giảm số consumer động giữa `concurrentConsumers` và `maxConcurrentConsumers`, dựa trên hoạt động của consumer và điều kiện điều chỉnh.
- **`DirectMessageListenerContainer` (DMLC):** điều chỉnh số consumer theo queue bằng `consumersPerQueue`, không dùng cùng cơ chế dải tăng/giảm động của SMLC.

Chọn loại container ảnh hưởng trực tiếp đến cách diễn giải cấu hình concurrency.

### 3.1. Cấu hình bằng `application.yml` cho Simple container

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 8
        prefetch: 10
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Ý nghĩa:

- `concurrency: 2`: khởi chạy với mức consumer nền 2 đối với listener phù hợp.
- `max-concurrency: 8`: SMLC có thể mở rộng tới tối đa 8 consumer khi đạt điều kiện tăng tải.
- `prefetch: 10`: mỗi consumer có thể nhận tới 10 delivery chưa ACK, theo cấu hình QoS mặc định theo consumer.
- `acknowledge-mode: auto`: Spring AMQP tự ACK sau khi listener **xử lý thành công**; đây không phải AMQP auto-ack ngay lúc broker gửi.
- `default-requeue-rejected: false`: nếu listener ném exception không được xử lý bởi retry/error handler đặc biệt, container thường từ chối requeue; khi queue có DLX thích hợp, message có thể chuyển tới DLQ.

Các giá trị ví dụ là điểm khởi đầu để thử tải, **không phải cấu hình tối ưu chung cho mọi ứng dụng**.

Listener đơn giản:

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    private final OrderWorkflow workflow;

    public OrderCreatedListener(OrderWorkflow workflow) {
        this.workflow = workflow;
    }

    @RabbitListener(queues = "app.orders.created.q")
    public void onMessage(String body) {
        // Invocation đồng bộ; hoàn tất thành công mới trả điều khiển cho container.
        workflow.process(body);
    }
}
```

`OrderWorkflow` trong ví dụ là dịch vụ nghiệp vụ tự triển khai; queue và binding phải tồn tại hoặc được khai báo bởi ứng dụng/hạ tầng trước khi nhận.

### 3.2. Ghi đè concurrency theo từng listener

Có thể đặt dải concurrency ngay trên annotation khi container sử dụng SMLC:

```java
@RabbitListener(
        queues = "app.orders.created.q",
        concurrency = "3-6")
public void onMessage(String body) {
    workflow.process(body);
}
```

Khi đó listener này dùng mức 3 đến 6 consumer, thay vì mức toàn cục từ `application.yml`. Tính năng này phù hợp nếu mỗi queue có đặc tính xử lý khác nhau, chẳng hạn queue gửi email được phép song song nhiều hơn queue liên quan giao dịch tiền.

**Không cộng nhầm:** nếu ứng dụng có hai listener container, mỗi container chạy 6 consumer, tổng số consumer của instance có thể là 12. Nếu chạy 3 pod/instance giống nhau, tổng có thể tới 36 consumer. Cấu hình `max-concurrency` là giới hạn **theo container**, không phải một quota duy nhất cho toàn deployment.

### 3.3. Khai báo `SimpleRabbitListenerContainerFactory` cho listener riêng

Với queue quan trọng cần cấu hình khác mặc định, tạo factory riêng:

```java
package com.example.orders.config;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersListenerConfig {

    @Bean
    public SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(3);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Áp dụng:

```java
@RabbitListener(
        queues = "app.orders.created.q",
        containerFactory = "ordersListenerFactory")
public void onMessage(String body) {
    workflow.process(body);
}
```

Một custom factory được cấu hình thủ công như trên **không tự nhận toàn bộ tùy chọn `spring.rabbitmq.listener.simple.*`**. Nếu muốn kế thừa cấu hình Boot rồi ghi đè một vài giá trị, dùng `SimpleRabbitListenerContainerFactoryConfigurer` tương ứng với phiên bản Spring Boot, hoặc khai báo đầy đủ trong factory. Tránh đồng thời sửa nhiều nơi mà không rõ thứ tự ưu tiên.

### 3.4. Cấu hình Direct container

Khi chọn `DirectMessageListenerContainer`:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 3
        prefetch: 10
        acknowledge-mode: auto
```

Ở đây `consumers-per-queue: 3` biểu diễn số consumer **trên mỗi queue** mà container xử lý. Nếu một listener gắn nhiều queue, số consumer có thể tăng tương ứng. Khác với SMLC, DMLC không mở rộng theo dải `concurrency: min-max` của Simple container.

Có thể tạo factory trực tiếp khi cần:

```java
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean
public DirectRabbitListenerContainerFactory directListenerFactory(
        ConnectionFactory connectionFactory) {

    DirectRabbitListenerContainerFactory factory =
            new DirectRabbitListenerContainerFactory();

    factory.setConnectionFactory(connectionFactory);
    factory.setConsumersPerQueue(3);
    factory.setPrefetchCount(10);
    return factory;
}
```

Cần đặt bean vào class `@Configuration` và tham chiếu tên `directListenerFactory` trong `@RabbitListener(containerFactory = "...")`. Cách cấu hình cụ thể và các thuật toán điều phối khác nhau giữa các phiên bản Spring AMQP; luôn kiểm tra cách container đã được lựa chọn trong ứng dụng trước khi giải thích một giá trị concurrency.

## 4. Prefetch: RabbitMQ QoS và giới hạn message chưa ACK

Với AMQP 0-9-1, consumer có thể xác nhận từng delivery sau khi xử lý. Trong lúc chưa được ACK, broker xem delivery là **unacknowledged**. Cơ chế `basic.qos` / prefetch giới hạn số delivery chưa xác nhận được cấp cho consumer.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer (prefetch = 3)
    B->>C: delivery #1
    B->>C: delivery #2
    B->>C: delivery #3
    Note over C: Đã dùng hết 3 credit chưa ACK
    Note over B: Tạm ngừng gửi thêm cho consumer này
    C-->>B: ACK #1
    B->>C: delivery #4
    Note over C: Tiếp tục khi có credit được giải phóng
```

Trong RabbitMQ, khi QoS không dùng cờ `global`, prefetch count thường được áp dụng **theo consumer**. Điều này khác với cách diễn giải giới hạn gộp theo channel trong tài liệu AMQP chung. Khi cấu hình nhiều consumer trên một channel hoặc bật global QoS, phải kiểm tra hành vi và chi phí thực tế theo phiên bản broker/client.

Ví dụ:

| Concurrency thực tế | Prefetch/consumer | Giới hạn delivery chưa ACK xấp xỉ | Số invocation nghiệp vụ đồng bộ đồng thời |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | Tối đa 1 |
| 2 | 10 | 20 | Tối đa 2 |
| 4 | 20 | 80 | Tối đa 4 |
| 8 | 50 | 400 | Tối đa 8 |

Số liệu trên xét **một listener/container, một queue** và điều kiện broker không bị các giới hạn khác chặn. Khi có nhiều instance, tổng hạn mức có thể nhân với số instance. Thực tế còn phụ thuộc acknowledgements, batch, kiểu listener và topology.

### Prefetch không giống concurrency

- Tăng **concurrency** có thể cho phép nhiều công việc nghiệp vụ chạy song song.
- Tăng **prefetch** cho phép broker chuyển trước nhiều message tới consumer, giúp giảm thời gian chờ mạng khi xử lý rất nhanh.
- Với listener **đồng bộ và xử lý lâu**, tăng prefetch lớn không làm một consumer chạy thêm nhiều method invocation song song.
- Prefetch quá cao có thể giữ nhiều message ở trạng thái `unacked`, tăng bộ nhớ và khiến phân phối giữa consumer kém cân bằng, nhất là khi message có thời gian xử lý khác nhau.
- Prefetch quá thấp có thể hạn chế thông lượng nếu message xử lý cực nhanh còn round-trip ACK và độ trễ mạng đáng kể.

Spring AMQP đã từng thay đổi giá trị prefetch mặc định giữa các phiên bản. Vì vậy **không nên dựa vào một con số mặc định khi tối ưu**: khai báo giá trị rõ ràng và đo số `unacked`, thời gian xử lý, tốc độ ACK trên hệ thống đang chạy.

### Prefetch = 0 có ý nghĩa gì?

Ở mức `basic.qos` RabbitMQ, prefetch count bằng 0 thường có nghĩa **không giới hạn bằng prefetch** theo cơ chế này. Đừng dùng 0 với suy nghĩ rằng broker chỉ giao 0 message. Với tác vụ nặng, nên bắt đầu bằng một giá trị dương nhỏ để điều tiết tải.

### Prefetch nhỏ cho message nặng

Với job xử lý ảnh, phát sinh báo cáo hoặc gọi API mất vài giây, `prefetch=1` hoặc `prefetch=2-5` thường dễ kiểm soát và giúp phân phối công việc công bằng hơn. Với message rất ngắn, `prefetch=10-50` có thể hợp lý hơn; phải thử nghiệm dựa trên thời gian xử lý và năng lực hệ thống.

Không phải lúc nào `prefetch=1` cũng tối ưu. Nếu consumer có processing latency vài mili giây và network latency lớn, cấp trước vài message có thể làm throughput tăng rõ rệt.

## 5. Acknowledgement mode quyết định ý nghĩa của prefetch

### Spring `AUTO`

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
```

`AcknowledgeMode.AUTO` của Spring AMQP thường làm container gửi ACK khi method listener **kết thúc thành công**, và xử lý rejection theo lỗi khi listener thất bại. Nó **không phải** chế độ broker `autoAck=true`.

Đây là lựa chọn hợp lý cho listener đồng bộ, xử lý nghiệp vụ xong rồi mới return. Nếu listener đang xử lý mà process chết, delivery chưa ACK có thể được broker giao lại khi connection bị đóng.

### Spring `MANUAL`

Nếu cần tự quyết định ACK/NACK/REJECT, có thể cấu hình:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        prefetch: 5
        acknowledge-mode: manual
```

Và sử dụng chính channel của delivery:

```java
package com.example.orders.messaging;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckOrderListener {

    private final OrderWorkflow workflow;

    public ManualAckOrderListener(OrderWorkflow workflow) {
        this.workflow = workflow;
    }

    @RabbitListener(queues = "app.orders.created.q")
    public void onMessage(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            String body = new String(message.getBody(), StandardCharsets.UTF_8);
            workflow.process(body);
            // Chỉ ACK sau khi nghiệp vụ đã hoàn tất đúng yêu cầu.
            channel.basicAck(tag, false);
        } catch (Exception processingError) {
            // Ví dụ: chuyển lỗi sang DLX đã cấu hình thay vì requeue tức thì.
            // Không ném lại processingError sau khi đã gửi NACK cho delivery này.
            channel.basicNack(tag, false, false);
        }
    }
}
```

`OrderWorkflow` là phần logic nghiệp vụ tự triển khai; đoạn này minh họa ranh giới ACK và cần bổ sung log, phân loại lỗi, transaction và chính sách retry trong ứng dụng thật. Nếu `basicAck` hoặc `basicNack` thất bại do lỗi channel, không thể mặc định broker đã nhận tín hiệu; message có thể được giao lại. `deliveryTag` chỉ có ý nghĩa trong **channel chứa delivery**, không dùng như event ID hay lưu lại để ACK từ channel khác.

### Spring `NONE`

`AcknowledgeMode.NONE` dùng chế độ tự ACK ở mức broker, nghĩa là broker coi delivery đã được chấp nhận khi giao và **không chờ consumer báo xử lý thành công**. Vì vậy không thể dựa vào cơ chế này để redeliver khi ứng dụng crash trong lúc làm nghiệp vụ. Prefetch giới hạn message chưa ACK cũng không còn ý nghĩa như khi dùng ACK thủ công.

| Spring mode | Thời điểm broker được xác nhận | Có cơ chế redelivery nếu crash giữa chừng? | Phù hợp |
| --- | --- | --- | --- |
| `AUTO` | Container ACK sau xử lý thành công | Có, với message chưa ACK | Listener nghiệp vụ đồng bộ thông thường |
| `MANUAL` | Code chủ động `basicAck/basicNack` | Có, nếu chưa ACK cuối cùng | Cần điều phối ACK chuyên biệt |
| `NONE` | Khi giao theo broker auto-ack | Không bảo đảm từ delivery đó | Message có thể mất khi consumer chết |

**Lưu ý rất quan trọng về bất đồng bộ:** nếu listener nhận message, ném công việc sang `Executor` rồi return ngay với `AUTO`, container có thể ACK **trước khi công việc thật hoàn thành**. Muốn async processing, phải dùng cơ chế async listener được hỗ trợ bởi phiên bản Spring AMQP (ví dụ return type bất đồng bộ hợp lệ) và xác nhận theo lifecycle thích hợp, hoặc thiết kế manual acknowledgement cực kỳ thận trọng. Không ACK bằng delivery tag trên channel đã đóng hoặc channel khác.

## 6. Công thức chọn concurrency dựa trên tải

Có thể bắt đầu bằng một ước lượng gần đúng theo định luật Little, với giả định luồng ổn định:

```text
Cần số tác vụ đồng thời ≈ Tốc độ xử lý mục tiêu (message/s)
                        × Thời gian xử lý trung bình (s/message)
```

Ví dụ:

- Producer tạo trung bình **60 message/giây**.
- Một message mất trung bình **200 ms = 0,2 giây** ở dịch vụ nghiệp vụ.
- Cần khoảng `60 × 0,2 = 12` công việc chạy song song để theo kịp lượng vào ở trạng thái ổn định.

Đây là ước lượng ban đầu, **chưa bao gồm** p95/p99 latency, các đợt burst, retry, database pool contention, độ trễ mạng và khoảng thời gian gián đoạn. Nếu API vận chuyển chỉ cho phép 10 request đồng thời, tăng lên 20 consumer không tự làm hệ thống theo kịp 60 message/giây.

Một số phép kiểm tra cho trường hợp trên:

| Giới hạn | Số liệu ví dụ | Ý nghĩa |
| --- | ---: | --- |
| Arrival rate | 60 msg/s | Tốc độ nhận vào |
| Mean processing time | 0,2 s | Nhu cầu concurrency khoảng 12 |
| Database pool | 16 connection | Cần dành kết nối cho web request và tác vụ khác |
| Downstream API | Tối đa 10 request đồng thời | Nghẽn khi tất cả message cần gọi API này |
| Retry/backoff | Có | Tải thực tế có thể vượt lượng event ban đầu |
| Số instance | 3 | Concurrency mỗi instance phải tính theo toàn cụm |

**Không thể chọn chính xác concurrency chỉ từ prefetch**. Cần tính theo năng lực bottleneck và đo đạc. Khi message là CPU-bound, mức parallelism bị giới hạn bởi CPU cores và chi phí GC/context switching. Khi message bị chặn bởi I/O, có thể cần nhiều consumer hơn, nhưng database/API bên ngoài mới là giới hạn quan trọng.

### Một công thức khác để nhìn backlog

Nếu số message vào trung bình `λ_in` lớn hơn số message được xử lý thành công `λ_out`, backlog sẽ tăng xấp xỉ:

```text
Tăng backlog / giây ≈ λ_in - λ_out
```

Ví dụ vào 60 msg/s, ACK thành công 45 msg/s thì queue tăng trung bình 15 msg/s, tức khoảng 900 msg/phút trong điều kiện ổn định. Khi nguồn vào quay lại mức thấp, consumer cần tiếp tục xử lý backlog; chỉ nhìn queue size nhất thời không cho thấy message đã chờ bao lâu.

## 7. Giới hạn luồng nghiệp vụ bằng tài nguyên thực tế

### 7.1. Đừng tính mỗi listener một cách độc lập

Giả sử một pod có hai listener:

- Listener `orders.created`: 8 consumer.
- Listener `payments.completed`: 8 consumer.

Cả hai đều gọi cùng database; tổng số luồng có thể chạy nghiệp vụ đồng thời lên đến 16 trong một pod. Nếu có 3 pod, có thể lên đến 48 tác vụ cạnh tranh tài nguyên. Việc mỗi listener có `prefetch=5` chỉ giới hạn số **delivery chưa ACK**, không giới hạn số connection database hay request HTTP trong toàn bộ ứng dụng.

### 7.2. Dùng semaphore cho tài nguyên chia sẻ

Trong một JVM, có thể khai báo một bộ giới hạn để các listener chia sẻ. Ví dụ chỉ cho tối đa 8 thao tác nghiệp vụ vào vùng tài nguyên khan hiếm **trong một instance**:

```java
package com.example.orders.messaging;

import java.util.concurrent.Semaphore;
import org.springframework.stereotype.Component;

@Component
public class BusinessCapacityGuard {

    private final Semaphore permits = new Semaphore(8, true);

    public void run(CheckedAction action) throws Exception {
        permits.acquire();
        try {
            action.execute();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface CheckedAction {
        void execute() throws Exception;
    }
}
```

Sử dụng ở các listener đồng bộ:

```java
@RabbitListener(queues = "app.orders.created.q", concurrency = "6")
public void onOrder(String body) throws Exception {
    capacityGuard.run(() -> orderWorkflow.process(body));
}

@RabbitListener(queues = "app.payments.completed.q", concurrency = "6")
public void onPayment(String body) throws Exception {
    capacityGuard.run(() -> paymentWorkflow.process(body));
}
```

Ví dụ giả định hai method nằm trong một bean có inject `BusinessCapacityGuard`, `orderWorkflow`, `paymentWorkflow`. Nếu 12 consumer cùng muốn đi vào vùng xử lý, tối đa 8 invocation được chạy qua vùng đó cùng lúc, phần còn lại đợi permit. Việc đợi vẫn chiếm consumer thread và delivery chưa ACK; cần quan sát thời gian đợi để tránh tạo hàng chờ lớn ở client.

**Semaphore là giới hạn *đồng thời*, không phải giới hạn *tốc độ mỗi giây*.** Với API chỉ cho 100 requests/giây, cần rate limiter/token bucket phù hợp, không chỉ semaphore. Semaphore nội bộ JVM cũng không bảo đảm giới hạn toàn deployment: 3 pod × 8 permits có thể tạo 24 request đồng thời. Khi cần quota toàn cụm, phải phân bổ quota mỗi instance, điều phối số pod, hoặc dùng rate limiter tập trung được thiết kế đúng.

### 7.3. Cẩn thận khi đẩy việc sang executor riêng

Một antipattern:

```java
// Không dùng mẫu này với Spring AUTO ACK nếu cần bảo đảm xử lý xong.
@RabbitListener(queues = "app.orders.created.q")
public void unsafe(String body) {
    executor.execute(() -> workflow.process(body));
    // Method trả về; container có thể ACK dù công việc vẫn chạy ở thread khác.
}
```

Dùng executor riêng mà queue tác vụ bên trong **không giới hạn** còn có thể làm RabbitMQ tưởng consumer xử lý rất nhanh, trong khi tác vụ chất đống trong bộ nhớ ứng dụng. Nếu phải xử lý async, chọn mô hình có giới hạn concurrency rõ, điều phối ACK theo kết quả cuối cùng và khả năng phục hồi sau crash; tránh truyền `Channel` không an toàn qua nhiều thread.

## 8. Prefetch, fairness và ordering

### Prefetch cao có thể gây mất cân bằng

Giả sử hai consumer dùng chung queue:

- Consumer A nhận trước 100 message với `prefetch=100` và xử lý chậm.
- Consumer B cũng đang rảnh nhưng broker không thể thu hồi tùy ý 100 delivery đã chuyển cho A.
- Queue có thể trông ít `ready` trong khi `unacked` tăng và những message ở A phải chờ lâu.

Hạ prefetch cho tác vụ lâu sẽ giảm số lượng delivery bị giữ tại consumer chậm, giúp broker có cơ hội giao message cho consumer khác công bằng hơn. Với message nhẹ, prefetch lớn hơn giúp giảm tác động round-trip.

### Nhiều consumer làm giảm bảo đảm thứ tự hiệu ứng nghiệp vụ

RabbitMQ có thứ tự message trong queue theo những điều kiện nhất định, nhưng khi **nhiều consumer cùng xử lý**, thời điểm hoàn tất của chúng có thể đảo nhau.

Ví dụ:

```text
Queue: order.updated(v1), order.updated(v2)

Consumer A nhận v1 → gọi API mất 3 giây
Consumer B nhận v2 → gọi API mất 100 ms

Kết quả side effect: v2 có thể được áp dụng trước v1.
```

Nếu cần giữ thứ tự cập nhật theo `orderId`, cần thiết kế rõ ràng:

- Dùng queue/partition theo khóa nghiệp vụ và xử lý tuần tự trong từng partition.
- Hoặc kiểm tra version và transaction để từ chối cập nhật cũ.
- Hoặc giảm concurrency về một consumer cho luồng thật sự phải tuần tự, cân nhắc `prefetch=1`.

Ngay cả một consumer với prefetch 1 cũng **không tạo bảo đảm exactly-once hoặc ordering tuyệt đối trước mọi failure**, đặc biệt khi có retry, dead-letter, priority hay nhiều luồng publish. Phải xác định thứ tự ở cấp nghiệp vụ và xử lý redelivery phù hợp.

## 9. Retry, NACK, DLQ và những vòng lặp gây quá tải

Một message lỗi có thể được broker giao lại. Trong Spring AMQP, khi listener ném exception, hành vi ACK/reject/requeue phụ thuộc acknowledgement mode, cấu hình error handler/retry advice và ngoại lệ cụ thể.

Nếu một message luôn gây lỗi và được `requeue=true` liên tục, nó có thể bị consumer nhận đi nhận lại rất nhanh:

```mermaid
flowchart LR
    Q[(Queue)] --> C[Consumer]
    C -->|business exception| N{NACK requeue=true}
    N -->|giao lại ngay| Q
```

Hệ quả có thể gồm CPU cao, log dày, tăng `redeliveries`, consumer không xử lý message hợp lệ và hệ thống không có tiến bộ. Prefetch nhỏ không tự khắc phục vòng lặp này.

Một chiến lược kiểm soát hơn:

1. **Phân loại lỗi**: lỗi dữ liệu không hợp lệ hoặc quyền truy cập thường cần điều tra; lỗi mạng downstream có thể retry.
2. **Retry có giới hạn** với backoff và jitter; có thể dùng retry interceptor tại consumer, DLX + TTL/delayed mechanism phù hợp, hoặc lưu lịch retry ở nguồn bền vững.
3. **Quarantine/DLQ** những message hết ngân sách retry hoặc không thể xử lý, kèm cảnh báo và công cụ replay.
4. **Không tăng concurrency vô hạn** khi lỗi do downstream đang quá tải.
5. **Consumer idempotent** để an toàn khi broker giao lại sau khi xử lý thành công nhưng ACK bị mất.

Ví dụ cấu hình không requeue mặc định cho các lỗi listener không được xử lý đặc biệt:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Với cấu hình trên, message bị reject không requeue có thể được chuyển tới DLX **nếu queue được cấu hình DLX phù hợp**; nếu không có cơ chế lưu lỗi, message có thể bị loại bỏ. Vì vậy cần quyết định luồng xử lý lỗi trước khi bật cấu hình trong production.

### Vì sao `prefetch` không thay thế retry policy?

Prefetch là giới hạn **message chưa ACK đang được giao**; nó không giới hạn số lần cùng một message được requeue qua thời gian. Một poison message vẫn có thể chạy vòng lặp hàng nghìn lần dù `prefetch=1`. Phải có chính sách retry, DLQ và giám sát riêng.

## 10. Backpressure theo dòng xử lý

Trong một hệ thống nhắn tin bất đồng bộ, backpressure nghĩa là ngăn nguồn hoặc một công đoạn nhận công việc nhanh hơn năng lực xử lý bền vững.

```mermaid
flowchart TD
    P[Publish rate] --> B[(RabbitMQ backlog)]
    B --> C[Consumer credits = concurrency x prefetch]
    C --> W[Business workflow]
    W --> D[(Database)]
    W --> X[External API]
    D --> M[ACK / NACK]
    X --> M
    M --> B
    L[Concurrency limit / Semaphore / Rate limiter] -.-> W
    O[Metrics & Alerts] -.-> B
    O -.-> W
```

Các biện pháp theo từng tầng:

| Tầng | Cơ chế | Vai trò |
| --- | --- | --- |
| Broker → consumer | Prefetch/QoS | Giới hạn số delivery chưa ACK |
| Spring listener | Concurrency/container type | Giới hạn số invocation song song |
| Trong JVM | Bounded worker pool, semaphore | Giới hạn chiếm dụng CPU/connection |
| API hoặc DB | Rate limiter, connection pool, timeout, circuit breaker | Bảo vệ nguồn lực phụ thuộc |
| Queue | TTL, max-length/overflow, DLX hoặc chính sách retention | Kiểm soát tồn đọng theo quyết định nghiệp vụ |
| Publisher | Publisher confirms, chính sách giới hạn gửi, outbox | Điều phối tốc độ và xử lý trường hợp broker chậm |

Không được coi việc RabbitMQ giữ backlog là **giới hạn tự động vô hạn**: backlog lớn tiêu tốn disk, làm tăng latency và có thể kích hoạt resource alarms, flow control. Nếu business yêu cầu không mất message, phải phân biệt rõ chính sách overflow và TTL nào có thể làm message bị loại, cũng như cách xử lý sự kiện chậm/không còn giá trị.

## 11. Tính tổng concurrency khi scale ứng dụng

Giả sử một listener trên mỗi pod có:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 3
        max-concurrency: 6
        prefetch: 10
```

Và deployment được scale từ 1 lên 4 pod, mỗi pod chạy một listener container trên một queue.

| Pod đang chạy | Tổng consumer nền (3/pod) | Tổng consumer tối đa (6/pod) | Giới hạn unacked ở mức tối đa, prefetch=10 |
| ---: | ---: | ---: | ---: |
| 1 | 3 | 6 | Khoảng 60 |
| 2 | 6 | 12 | Khoảng 120 |
| 4 | 12 | 24 | Khoảng 240 |

Các mức tối đa của SMLC chỉ đạt được nếu container quyết định scale lên trong điều kiện phù hợp; đây là **giới hạn cấu hình**, không phải luôn có đủ consumer đang hoạt động.

Nếu database chỉ có 30 connection, tăng 24 consumer đồng bộ trên toàn cụm có thể vẫn được trong trường hợp mỗi consumer chỉ giữ connection ngắn, nhưng cũng có thể làm pool cạn khi các HTTP request và service khác dùng cùng database. Để định cỡ, đo **concurrent DB acquisitions**, thời gian chờ pool và p95 của nghiệp vụ, không chỉ đếm consumer.

Nếu có hàng trăm queue và mỗi queue được cấu hình nhiều consumer, số consumer, channel và thread tổng thể cũng có thể tăng rất lớn. Với DMLC cần chú ý `consumersPerQueue × số queue × số instance`; với SMLC, xác định số container và queue đang được mỗi container xử lý.

## 12. Quy trình tuning từ đo đạc đến kiểm chứng

### Bước 1: Định nghĩa SLO và giới hạn

Ví dụ: 99% `orders.created` được xử lý trong 30 giây, throughput mục tiêu 60 msg/s, database dành tối đa 12 connection cho worker, API vận chuyển tối đa 10 request đồng thời, mỗi event tối đa 5 lần retry tự động.

Xác định thêm điều kiện bất biến: cùng `eventId` chỉ được áp dụng một lần, message lỗi phải vào DLQ để điều tra, queue không được tồn quá nhiều giờ không phát hiện.

### Bước 2: Đo baseline trước khi tăng

Đặt cấu hình ban đầu như:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
        acknowledge-mode: auto
```

Dùng workload giống thực tế, đo ít nhất các chỉ số:

| Metric | Trả lời câu hỏi |
| --- | --- |
| `messages_ready` | Queue còn bao nhiêu message chưa giao? |
| `messages_unacknowledged` | Bao nhiêu delivery đang chờ ACK? |
| `deliver_get`, `ack` và `redeliver` rates | Hệ thống đang nhận, hoàn tất và xử lý lại nhanh đến đâu? |
| Listener processing latency p50/p95/p99 | Message mất bao lâu trong nghiệp vụ? |
| Error, retry, DLQ counts | Có tăng tải vì lỗi hoặc poison message không? |
| DB pool active/waiters/timeouts | Hệ thống phụ thuộc có bị nghẽn không? |
| HTTP concurrent requests, latency, `429`, `5xx` | Downstream có bị quá tải không? |
| CPU, memory, GC, thread count | Instance có đang quá giới hạn tài nguyên không? |
| Oldest message age hoặc queue waiting time | Backlog có vi phạm thời gian chờ mục tiêu không? |

Có thể thu thập số liệu từ RabbitMQ Management/Prometheus, Spring Boot Actuator/Micrometer và metrics của database/API. Một số metric cần tự instrument tại ứng dụng; tên metric thực tế tùy cách tích hợp, không mặc định tất cả có sẵn.

### Bước 3: Thay một tham số mỗi lần

- Nếu consumer chủ yếu **chờ I/O**, tăng concurrency từng bước nhỏ, theo dõi pool và latency.
- Nếu consumer xử lý **rất nhanh** nhưng tốc độ cấp message chậm, thử tăng prefetch từ 5 → 10 → 20.
- Nếu nhiều message `unacked`, phân phối kém cân bằng hoặc memory cao, thử giảm prefetch.
- Nếu API trả `429`, tăng concurrency thường gây hại; giới hạn request rate và áp dụng retry backoff.
- Nếu CPU > mức mục tiêu, giảm concurrent CPU work hoặc scale phù hợp với khả năng downstream.

### Bước 4: Kiểm thử tình huống xấu

Thử workload burst, database chậm, API trả 5xx, timeout, consumer crash sau commit nhưng trước ACK và broker bị gián đoạn kết nối. Xác minh queue có thể backlog tạm thời nhưng **không bị lặp nghiệp vụ vô hạn, không mất message quan trọng mà không biết**, và backlog giảm khi phụ thuộc hồi phục.

### Bước 5: Đặt guardrail khi release

Cấu hình timeout, rate limit, max attempts, DLQ alert, ngưỡng backlog age và giới hạn scale của deployment. Đặt dashboard thể hiện đồng thời `ready`, `unacked`, ACK rate, retry rate và thời gian chờ. Những chỉ số này giúp phân biệt thiếu consumer với nghẽn database hoặc poison message.

## 13. Các lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tăng `prefetch` lên 500 để có 500 tác vụ song song | Giữ nhiều unacked, tác vụ không tăng tương ứng | Tăng concurrency theo nhu cầu; đặt prefetch theo đo đạc |
| Tăng consumer mà bỏ qua DB connection pool | Pool timeout, retry tăng | Giới hạn tổng concurrency theo capacity |
| Coi `AUTO` của Spring là broker autoAck | Hiểu sai thời điểm ACK | `AUTO` ACK sau listener thành công; `NONE` mới không chờ ACK từ consumer |
| Dùng `Executor.execute` rồi return với `AUTO` | ACK trước khi business job xong | Chọn async listener hỗ trợ lifecycle hoặc manual ack được thiết kế đúng |
| Chỉ tăng max-concurrency nhưng không nhìn scaling SMLC | Không đạt số consumer kỳ vọng ngay | Xem min/max và điều kiện tăng giảm hoạt động |
| Không nhân số consumer với số pod | Vượt quota DB/API toàn cụm | Tính tổng theo instance, listener và queue |
| Dùng `NACK(requeue=true)` liên tục cho poison message | Redelivery loop, CPU/log tăng | Backoff, giới hạn retry, DLQ |
| Cấu hình `default-requeue-rejected=false` nhưng không có DLX | Message lỗi có thể bị loại | Thiết kế đường xử lý lỗi trước |
| Tăng consumer cho workflow cần strict order | Side effect chạy sai thứ tự | Partition theo business key hoặc dùng version/serialization |
| Đặt `prefetch=0` với mục tiêu không nhận message | Mất giới hạn QoS | Dùng số dương, tạm dừng container nếu cần ngừng tiêu thụ |
| Nghĩ semaphore trong mỗi pod là giới hạn toàn hệ thống | Scale pod làm vượt quota | Quota phân tán hoặc chia ngân sách theo số pod |
| Chỉ nhìn queue ready mà bỏ qua unacked | Không thấy consumer bị treo/không ACK | Theo dõi cả ready, unacked, ACK rate, latency |

## 14. Bài thực hành tổng hợp

**Bối cảnh:** một hệ thống đặt hàng có queue `app.orders.created.q`. Mỗi message thực hiện một thao tác ghi DB và một lần gọi dịch vụ vận chuyển. Mức tải trung bình 30 msg/s, thời gian xử lý 150 ms nhưng p95 có thể lên 1,2 giây khi API chậm. Có 2 pod cùng tiêu thụ queue, và API vận chuyển chỉ cho tối đa 12 request đồng thời trên toàn hệ thống.

Yêu cầu thực hành:

1. Tạo listener Spring AMQP và cấu hình SMLC với `concurrency=2`, `max-concurrency=4`, `prefetch=5` ở mỗi pod.
2. Dùng log/metrics để quan sát mức `ready`, `unacked`, thời gian thực thi và số request tới API.
3. Tăng prefetch lên 20 **mà không đổi concurrency**, xem số unacked và throughput thay đổi thế nào.
4. Tăng concurrency lên mức 4–6 mỗi pod, đo xem API có vượt giới hạn 12 request đồng thời hay không.
5. Thêm giới hạn business workflow. Nếu dùng semaphore 6 permit/pod thì 2 pod cho tối đa 12 tác vụ đồng thời đi qua vùng bảo vệ, **với điều kiện vẫn chỉ có đúng 2 pod cùng dùng cấu hình**.
6. Tắt một pod trong khi đang xử lý, quan sát redelivery và bảo đảm idempotency ở consumer.
7. Gây lỗi tạm thời cho API vận chuyển; kiểm tra backoff, DLQ và không có vòng lặp requeue liên tục.
8. Trình bày cấu hình tối ưu dựa trên metrics thu được, gồm lý do lựa chọn concurrency, prefetch, ACK mode và quota API.

### Câu hỏi kiểm tra

1. SMLC và DMLC khác nhau thế nào về mô hình concurrency?
2. Với 4 consumer và prefetch 25, tối đa có bao nhiêu delivery chưa ACK? Có tương đương 100 method invocation song song không?
3. Vì sao tăng prefetch có thể làm throughput tăng với tác vụ nhanh nhưng không cải thiện tác vụ chờ DB rất lâu?
4. `acknowledge-mode: auto` của Spring có phải broker `autoAck=true` không?
5. Khi một listener submit sang executor rồi return, rủi ro nào xuất hiện nếu dùng AUTO ACK?
6. Tại sao phải nhân số consumer theo số pod khi đánh giá quota downstream?
7. Nếu processing latency 0,2 giây và arrival rate 60 msg/s, ước lượng concurrency lý tưởng ban đầu là bao nhiêu?
8. Làm sao phân biệt queue chậm vì thiếu consumer với queue chậm vì DB pool hết connection?
9. Prefetch có ngăn redelivery vô hạn cho poison message không?
10. Khi hai consumer xử lý `order.version=1` và `order.version=2`, có được giả định hiệu ứng nghiệp vụ luôn xảy ra đúng thứ tự không?

## 15. Tổng kết

Trong Spring AMQP, **concurrency quyết định số consumer xử lý song song**, còn **prefetch quyết định số delivery chưa ACK có thể được broker giao trước**. Hai tham số tương tác với nhau nhưng không thay thế được giới hạn thực tế của CPU, database connection pool hoặc API downstream.

Để tối ưu, cần tính **toàn bộ listener và toàn bộ instance**, chọn acknowledgement mode đúng ranh giới hoàn tất nghiệp vụ, xử lý retry có giới hạn, giữ consumer idempotent và theo dõi cả backlog lẫn latency. Mục tiêu không chỉ là nhận thật nhiều message, mà là **hoàn thành được công việc ổn định theo SLO mà không gây quá tải cho các hệ thống phụ thuộc**.

## Tài liệu tham khảo

- [Spring AMQP Reference — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP Reference — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/choose-container.html)
- [Spring AMQP Reference — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP Reference — Asynchronous Consumer / RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring Boot Reference — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
