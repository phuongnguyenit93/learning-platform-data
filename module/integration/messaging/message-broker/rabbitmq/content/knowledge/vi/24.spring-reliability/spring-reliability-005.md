# AmqpRejectAndDontRequeueException và ngừng requeue theo chủ đích

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích vì sao một `@RabbitListener` ném exception có thể khiến RabbitMQ **giao lại cùng message liên tục**.
2. Dùng `org.springframework.amqp.AmqpRejectAndDontRequeueException` để yêu cầu listener container từ chối một delivery với `requeue=false`, kể cả khi `defaultRequeueRejected=true`.
3. Phân biệt **reject không requeue**, **đưa sang dead-letter exchange (DLX)**, **retry có giới hạn** và **ACK thành công**; xác định trường hợp message bị loại khỏi queue mà không có DLQ.
4. Xây dựng ví dụ Spring Boot gồm exchange, queue, DLX, DLQ, producer và consumer phân loại lỗi nghiệp vụ.
5. Chọn chính sách phù hợp trong `AcknowledgeMode.AUTO` hoặc `MANUAL`; tránh vòng requeue vô hạn, ACK nhầm và retry gây tác động nghiệp vụ trùng lặp.
6. Quan sát `x-death`, số lần redelivery, số message trong DLQ và kiểm thử các nhánh lỗi trong môi trường lab.

Chương **Độ tin cậy trong Spring** thuộc module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, nơi ứng dụng Java/Spring AMQP sử dụng exchange, queue, binding và routing để gửi nhận thông điệp bất đồng bộ. Sau khi thiết kế publisher confirms và consumer acknowledgement, ta cần quyết định: **khi một message đã đến consumer nhưng chắc chắn không thể xử lý, có nên tiếp tục giao lại không?**

`AmqpRejectAndDontRequeueException` là một công cụ cụ thể để trả lời **không** ở mức listener container. Nó đặc biệt hữu ích khi payload sai schema, vi phạm hợp đồng nghiệp vụ không thể sửa, hoặc một lỗi đã vượt quá số lần thử cho phép.

## 1. Vấn đề: message lỗi bị requeue vô hạn

Giả sử producer gửi sự kiện đơn hàng vào queue `shop.orders.events.q`. Consumer nhận message `OrderCreated` nhưng gặp một bản ghi có `orderId` rỗng:

~~~text
{
  "eventId": "evt-500",
  "orderId": "",
  "type": "OrderCreated"
}
~~~

Không có lần thử lại nào có thể tự bổ sung `orderId` bị thiếu. Nhưng với chế độ `AcknowledgeMode.AUTO` và giá trị mặc định `defaultRequeueRejected=true`, một exception thông thường do listener ném ra có thể dẫn đến chuỗi:

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as Spring @RabbitListener
    B->>L: Deliver evt-500
    L->>L: Validate → thiếu orderId
    L--xB: Listener ném IllegalArgumentException
    Note over B,L: Container reject/nack với requeue=true theo mặc định
    B->>L: Redeliver evt-500
    L->>L: Vẫn thiếu orderId
    L--xB: Exception lần nữa
    Note over B,L: Chu kỳ có thể lặp liên tục
~~~

Kết quả có thể là CPU tăng, log lỗi dày đặc, consumer liên tục bận, message hợp lệ phía sau bị xử lý chậm và retry không tạo ra tiến triển.

**Không phải mọi lỗi đều cần đưa lại queue ngay lập tức.** Tách ít nhất hai nhóm:

- **Lỗi không thể phục hồi bằng việc đọc lại cùng payload:** thiếu trường bắt buộc, định dạng không hợp lệ, loại sự kiện không được hỗ trợ, dữ liệu nghiệp vụ đã xác định là không thể chấp nhận. Nên reject **không requeue**, ghi nhận/đưa DLQ để kiểm tra.
- **Lỗi tạm thời:** database timeout, HTTP 503, network chập chờn, dependency quá tải. Có thể retry nhưng phải có **giới hạn, backoff và đường thoát**, không requeue tức thì vô hạn.

## 2. Exception này làm gì?

Spring AMQP có lớp:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;

throw new AmqpRejectAndDontRequeueException(
    "orderId bắt buộc phải có giá trị"
);
~~~

Trong listener container **quản lý acknowledgement** (thông thường `AcknowledgeMode.AUTO`), exception này báo rằng **message đã nhận nên bị từ chối và không được đưa lại queue nguồn**. Spring chuyển quyết định đó thành thao tác negative acknowledgement hoặc reject có `requeue=false` cho broker.

Các constructor thường dùng:

~~~java
// Chỉ ghi thông điệp lỗi.
new AmqpRejectAndDontRequeueException("Invalid event");

// Giữ nguyên nguyên nhân để debug và phân loại.
new AmqpRejectAndDontRequeueException(
    "Invalid order", validationException
);

// Dành cho tình huống đặc biệt của container/error handler và MANUAL.
new AmqpRejectAndDontRequeueException(
    "Unrecoverable", true, validationException
);
~~~

Constructor thứ ba có tham số `rejectManual`; chỉ nên dùng khi hiểu rõ đường error handler và trách nhiệm settlement trong `MANUAL`. Trong listener MANUAL thông thường, thực hành an toàn, rõ ràng hơn là tự gọi `channel.basicReject(tag, false)` hoặc `channel.basicNack(tag, false, false)`.

### Ý nghĩa của “don't requeue”

`requeue=false` có nghĩa là **không trả delivery đó về queue nguồn như một lần giao lại ngay**. Broker sẽ:

1. Kiểm tra queue nguồn có cấu hình **dead-letter exchange** không.
2. Nếu có, thử dead-letter message sang exchange đó bằng routing key phù hợp; message có thể vào DLQ nếu có binding.
3. Nếu không có DLX hoặc không có đích định tuyến hợp lệ, message có thể **bị loại bỏ**.

Nó **không đồng nghĩa** “chắc chắn đã chuyển vào DLQ”, “message được lưu vĩnh viễn”, hoặc “ứng dụng không thể thấy message này thêm lần nào”. Ví dụ, một tiến trình khác có thể lấy message từ DLQ để replay về queue nguồn theo chủ đích; đó là một **lần publish khác**.

~~~mermaid
flowchart TD
    A["RabbitMQ deliver message"] --> B["Spring @RabbitListener<br/>AUTO"]
    B --> C{"Xử lý thành công?"}
    C -->|Có| D["Container ACK"]
    C -->|Không| E{"Loại lỗi?"}
    E -->|Không phục hồi| F["Ném AmqpRejectAndDontRequeueException"]
    E -->|Tạm thời| G["Retry có giới hạn / backoff"]
    G --> H{"Đã hết lượt?"}
    H -->|Chưa| B
    H -->|Rồi| F
    F --> I["Container reject/nack<br/>requeue=false"]
    I --> J{"Queue có DLX và binding hợp lệ?"}
    J -->|Có| K[("Dead-letter queue / parking")]
    J -->|Không| L["Message có thể bị loại bỏ"]
~~~

### Ba cách chỉ đạo kết quả khi listener gặp lỗi

| Cách thực hiện | Ý nghĩa trong listener `AUTO` | Phạm vi ảnh hưởng |
| --- | --- | --- |
| Ném exception nghiệp vụ thông thường | Requeue theo `defaultRequeueRejected`, mặc định `true` | Quy tắc chung của container |
| Ném `AmqpRejectAndDontRequeueException` | **Không requeue** bất kể `defaultRequeueRejected` | Một lần xử lý message cụ thể |
| Ném `ImmediateRequeueAmqpException` | **Yêu cầu requeue** dù mặc định là `false` | Một lần xử lý message cụ thể |
| Cấu hình `defaultRequeueRejected=false` | Mặc định không requeue các listener exception | Toàn bộ consumer trong container đó, trừ các ngoại lệ quy định khác |
| Method trả về bình thường | Container ACK | Không có reject do listener |

**Bẫy nguy hiểm:** nếu code `catch (Exception ex) { log.error(...); }` rồi **return bình thường**, container `AUTO` coi listener thành công và ACK. Khi đó bạn đã làm mất cơ hội reject hoặc retry. Phải phát tín hiệu lỗi ra container theo chính sách đã chọn.

## 3. Phân biệt requeue và dead-letter

Trong RabbitMQ AMQP 0-9-1, consumer có thể phát:

~~~java
// Hoàn tất message:
channel.basicAck(deliveryTag, false);

// Từ chối và giao lại (không nên lặp vô hạn):
channel.basicNack(deliveryTag, false, true);

// Từ chối không giao lại, DLX nếu đã cấu hình:
channel.basicNack(deliveryTag, false, false);
// hoặc:
channel.basicReject(deliveryTag, false);
~~~

Ở chế độ `AUTO`, Spring container thực hiện ACK/NACK/reject phù hợp thay cho code nghiệp vụ. `AmqpRejectAndDontRequeueException` chính là tín hiệu chọn nhánh **không requeue** khi người dùng không thao tác trực tiếp với `Channel`.

| Kết quả | Message ở queue nguồn | Điều gì tiếp theo? |
| --- | --- | --- |
| ACK | Kết thúc delivery | Không dead-letter do delivery này. |
| NACK/REJECT với `requeue=true` | Có thể trở lại trạng thái ready và được giao lại | Nếu lỗi không hết, dễ thành vòng lặp nhanh. |
| NACK/REJECT với `requeue=false`, DLX hợp lệ | Rời queue nguồn | Broker cố chuyển tới exchange/queue dead-letter. |
| NACK/REJECT với `requeue=false`, không có DLX | Rời queue nguồn | Có thể mất message vĩnh viễn. |
| Connection mất khi delivery còn unacknowledged | Trạng thái phụ thuộc queue còn tồn tại | Với durable queue thông thường, message chưa ACK có thể được giao lại. |

**Chú ý:** DLQ cũng chỉ là một queue bình thường. Muốn DLQ thật sự giữ message, khai báo bền vững, có monitoring, retention và quy trình xử lý; nếu cấu hình DLX/binding sai, việc ném exception không tự giải quyết được.

## 4. Ví dụ Spring Boot đầy đủ: reject có chủ đích và quan sát DLQ

Ví dụ chọn **Spring Boot 3.x / Spring AMQP 3.x**, Java 17+, RabbitMQ chạy ở `localhost:5672` trên vhost lab. Nếu sử dụng Spring Boot 4.x, kiểm tra sự khác nhau của API và cấu hình tương ứng theo phiên bản.

Ta tạo một direct exchange nhận sự kiện, một queue xử lý, một DLX và một DLQ. Consumer chỉ đưa vào DLQ các payload **không có cách tự phục hồi bằng cách đọc lại**.

### 4.1. Phụ thuộc và application.yml

Trong `pom.xml` dùng Spring Boot dependency management:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Trong `src/main/resources/application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 1
        prefetch: 10
        default-requeue-rejected: true
        retry:
          enabled: false
~~~

Ở đây giữ `default-requeue-rejected: true` để **chứng minh** `AmqpRejectAndDontRequeueException` vẫn có thể ngăn requeue trên từng message. Cấu hình `retry.enabled=false` làm ví dụ dễ quan sát: không có Spring Retry interceptor nào che đi hành vi trực tiếp của listener.

Tài khoản `guest/guest` chỉ dùng cho lab local. Ở production, cấp secrets và quyền `configure`, `write`, `read` trên đúng virtual host; không hardcode thông tin xác thực thực tế.

### 4.2. Topology với DLX/DLQ

Tạo `src/main/java/com/example/reliability/ReliabilityTopology.java`:

~~~java
package com.example.reliability;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ReliabilityTopology {

    static final String EXCHANGE = "reliability.orders.x";
    static final String ROUTING_KEY = "order.created";
    static final String QUEUE = "reliability.orders.q";

    static final String DLX = "reliability.orders.dlx";
    static final String DLQ_ROUTING_KEY = "order.rejected";
    static final String DLQ = "reliability.orders.dlq";

    @Bean
    Declarables ordersDeclarables() {
        DirectExchange events = new DirectExchange(
            EXCHANGE, true, false
        );
        DirectExchange deadLetterExchange = new DirectExchange(
            DLX, true, false
        );

        Queue incoming = QueueBuilder.durable(QUEUE)
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey(DLQ_ROUTING_KEY)
            .build();

        Queue failed = QueueBuilder.durable(DLQ).build();

        return new Declarables(
            events,
            deadLetterExchange,
            incoming,
            failed,
            BindingBuilder.bind(incoming)
                .to(events).with(ROUTING_KEY),
            BindingBuilder.bind(failed)
                .to(deadLetterExchange).with(DLQ_ROUTING_KEY)
        );
    }
}
~~~

Mối liên hệ:

~~~mermaid
flowchart LR
    P["Producer"] --> X{"reliability.orders.x<br/>direct"}
    X -->|"order.created"| Q[("reliability.orders.q")]
    Q --> L["Spring Listener"]
    L -->|OK → ACK| OK["Hoàn tất"]
    L -->|Reject, requeue=false| Q
    Q -->|dead-letter| DX{"reliability.orders.dlx<br/>direct"}
    DX -->|"order.rejected"| DQ[("reliability.orders.dlq")]
~~~

Quy tắc: queue `reliability.orders.q` mang các arguments `x-dead-letter-exchange` và `x-dead-letter-routing-key`; broker chỉ sử dụng DLX khi có nguyên nhân dead-letter. **DLX phải tồn tại và có binding phù hợp** ở thời điểm message thực sự bị dead-letter.

Để lab ngắn, ví dụ đặt DLX bằng `QueueBuilder`. Trong production, **RabbitMQ policy** thường tốt hơn hardcode `x-arguments` vì có thể thay đổi mà không phải xóa và khai báo lại queue với arguments xung đột. Các queue ví dụ là durable classic queue; khi dùng quorum queue cần xem thêm replication và dead-lettering guarantees.

### 4.3. Consumer phân loại lỗi

Tạo `src/main/java/com/example/reliability/OrderEventListener.java`:

~~~java
package com.example.reliability;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    @RabbitListener(queues = ReliabilityTopology.QUEUE)
    public void handle(String payload) {
        // "ok:ORD-1001" là sự kiện hợp lệ của bài lab.
        if (payload.startsWith("ok:")
                && payload.length() > "ok:".length()) {
            String orderId = payload.substring("ok:".length());
            System.out.println("Processed order: " + orderId);
            return; // Spring AUTO sẽ ACK delivery.
        }

        // Payload không hợp lệ: retry cùng dữ liệu không giúp ích.
        IllegalArgumentException invalid =
            new IllegalArgumentException(
                "Unsupported or incomplete order event"
            );

        throw new AmqpRejectAndDontRequeueException(
            "Invalid event; send to dead-letter path", invalid
        );
    }
}
~~~

Trong ví dụ, mọi giá trị không thuộc mẫu `ok:ID` hợp lệ đều bị reject có chủ đích. Điều kiện này chỉ dành cho lab; production nên dùng schema validator, phân loại lỗi và mã reason cụ thể, không kiểm tra nghiệp vụ bằng `startsWith` đơn giản.

**Điểm cần nhớ:** method này **không gọi `basicReject`**. Nó ở chế độ `AUTO` nên container sẽ bắt exception, đánh dấu xử lý thất bại và truyền `requeue=false` cho broker. Broker chỉ quyết định DLX sau khi nhận reject/nack; consumer không gửi trực tiếp message vào DLQ.

### 4.4. Chương trình gửi hai message thử nghiệm

Tạo `src/main/java/com/example/reliability/ReliabilityApplication.java`:

~~~java
package com.example.reliability;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class ReliabilityApplication {
    public static void main(String[] args) {
        SpringApplication.run(ReliabilityApplication.class, args);
    }

    @Bean
    CommandLineRunner sendExamples(RabbitTemplate template) {
        return args -> {
            template.convertAndSend(
                ReliabilityTopology.EXCHANGE,
                ReliabilityTopology.ROUTING_KEY,
                "ok:ORD-1001"
            );
            template.convertAndSend(
                ReliabilityTopology.EXCHANGE,
                ReliabilityTopology.ROUTING_KEY,
                "invalid:"
            );
        };
    }
}
~~~

Spring Boot/Spring AMQP có thể sử dụng `RabbitAdmin` để khai báo các exchange, queue và binding từ bean `Declarables` khi kết nối đầu tiên được tạo. Với listener queue được khai báo thành công, ứng dụng xử lý `ok:ORD-1001` và reject `invalid:`.

Kết quả mong đợi khi dùng vhost lab sạch:

~~~text
Processed order: ORD-1001

# Console sẽ có stack trace/ERROR cho AmqpRejectAndDontRequeueException.
# Dữ liệu "invalid:" xuất hiện trong reliability.orders.dlq.
# Message invalid không bị giao liên tục trở lại reliability.orders.q.
~~~

Nếu chạy lại, `CommandLineRunner` gửi **thêm hai message**, vì vậy số DLQ sẽ tăng qua các lần chạy; không dùng tổng message tuyệt đối như bằng chứng khi vhost đã có dữ liệu cũ.

## 5. Chẩn đoán DLQ và header x-death

Khi một message bị reject với `requeue=false`, nếu dead-lettering thành công, RabbitMQ thường ghi dấu lịch sử vào `x-death` đối với message AMQP 0-9-1. Tùy phiên bản và đường đi, header có thể có cấu trúc tương tự:

~~~text
x-death:
  - queue: reliability.orders.q
    reason: rejected
    count: 1
    exchange: reliability.orders.x
    routing-keys: [order.created]
~~~

Đây là **minh họa** trường thường gặp, không phải định dạng YAML được broker bắt buộc trả về. Nếu message trải qua nhiều DLX, các lần chết có thể được gom theo cặp `queue/reason`. Các trường lịch sử khác như `x-first-death-queue` hoặc `x-last-death-reason` cũng có thể xuất hiện.

Đọc đúng ý nghĩa:

- `reason=rejected`: message bị negative acknowledgement/reject không requeue.
- `reason=expired`: message hết TTL (không chứng minh listener đã thất bại).
- `reason=maxlen`: bị loại do giới hạn chiều dài queue.
- `reason=delivery_limit`: vượt giới hạn delivery của quorum queue.

`x-death` là metadata **do broker bổ sung** sau khi dead-letter, không phải log exception Java đầy đủ. Nếu muốn truy vết nguyên nhân nghiệp vụ, nên ghi event ID, mã lỗi, queue, exchange và correlation ID vào log/monitoring. Một `AmqpRejectAndDontRequeueException` không tự thêm stack trace Java vào message được dead-letter.

### Kiểm tra qua RabbitMQ CLI

Trong vhost lab `/`:

~~~bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p / source_name destination_name routing_key
~~~

Đối chiếu với Management UI:

1. `reliability.orders.q` gần như trở về 0 ready/unacked sau khi hai message xử lý xong, nếu không có publisher khác.
2. `reliability.orders.dlq` có message `invalid:` đang ready.
3. DLQ có binding từ `reliability.orders.dlx` với `order.rejected`.
4. Khi inspect message trong DLQ, header `x-death` có reason `rejected`.

**Cảnh báo:** đọc message từ UI với chế độ có acknowledgement có thể làm thay đổi số message trong queue. Khi chỉ điều tra, chọn thao tác quan sát phù hợp hoặc dùng consumer kiểm thử có kiểm soát.

## 6. Khi nào dùng exception và khi nào chỉnh defaultRequeueRejected?

Hai cách này **khác phạm vi**:

~~~yaml
# Ví dụ: chính sách chung cho mọi @RabbitListener dùng simple container.
spring:
  rabbitmq:
    listener:
      simple:
        default-requeue-rejected: false
~~~

`defaultRequeueRejected=false` làm phần lớn listener exception không được requeue, kể cả lỗi dependency tạm thời nếu không có quy tắc khác. Đây là quyết định **toàn container factory**, ảnh hưởng tất cả listener dùng factory đó.

Ngược lại:

~~~java
if (isPermanentlyInvalid(event)) {
    throw new AmqpRejectAndDontRequeueException(
        "Non-retryable validation error"
    );
}
~~~

Exception chỉ áp dụng cho **message/lần xử lý cụ thể**; các lỗi khác vẫn theo chính sách mặc định. Khi service có cả lỗi vĩnh viễn lẫn tạm thời, giữ default `true` và phân loại cụ thể thường giúp biểu đạt ý định tốt. Tuy nhiên điều đó **không tự giới hạn retry lỗi tạm thời**; vẫn cần cơ chế retry/backoff.

| Nhu cầu | Cấu hình/hành động | Rủi ro cần quản lý |
| --- | --- | --- |
| Mỗi message không hợp lệ phải rời queue | Ném `AmqpRejectAndDontRequeueException` | Không có DLX thì có thể bị loại. |
| Mọi exception của listener cần đi DLQ | `defaultRequeueRejected=false` và cấu hình DLX | Cả lỗi tạm thời cũng rời queue nếu chưa retry. |
| Một exception cần requeue dù mặc định false | `ImmediateRequeueAmqpException` | Có thể tạo hot loop nếu lỗi kéo dài. |
| Chỉ reject sau N lần xử lý thất bại | Spring Retry có giới hạn + `RejectAndDontRequeueRecoverer` | Phân loại exception, chi phí retry và trạng thái idempotency. |
| Bắt lỗi trong listener rồi ghi nhận hoàn tất | Return bình thường → AUTO ACK | Mất message nếu xử lý nghiệp vụ chưa thành công. |

### Không nhầm với các exception khác

- `ImmediateRequeueAmqpException` buộc container chọn requeue, trái với `AmqpRejectAndDontRequeueException`.
- `ImmediateAcknowledgeAmqpException` biểu thị trường hợp muốn ACK ngay, không phải chuyển message lỗi sang DLQ. Dùng sai có thể làm mất dữ liệu cần điều tra.
- `ListenerExecutionFailedException` thường là wrapper của exception phát sinh trong listener; Spring kiểm tra cause chain để đưa ra chính sách requeue/reject phù hợp.
- `AmqpException` thông thường hoặc exception nghiệp vụ chưa được phân loại **không tự động mang nghĩa không requeue**.

## 7. Kết hợp retry có giới hạn

Reject ngay thích hợp cho lỗi **không thể phục hồi**. Với lỗi tạm thời, ví dụ `DatabaseUnavailableException`, cần thử lại trong khoảng thời gian hữu hạn. Nếu thử lại nhiều lần vẫn thất bại, cuối cùng có thể chọn reject không requeue để message rời queue chính.

Spring Boot có thể cấu hình listener retry (ví dụ cho Spring Boot 3.x):

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: true
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 1s
          multiplier: 2
          max-interval: 5s
~~~

Với cấu hình retry mặc định thường được Spring Boot cung cấp, sau khi exhausted, `RejectAndDontRequeueRecoverer` sẽ báo cho container không requeue, để broker dead-letter nếu DLX tồn tại. `max-attempts=3` thường bao gồm **lần xử lý đầu và các lần thử lại**, cần đối chiếu chính xác với phiên bản/config retry của ứng dụng.

**Hai điều kiện để retry thật sự đáng tin:**

1. Không chỉ dựa vào `defaultRequeueRejected=true` để retry vô hạn. Khi xảy ra lỗi, cần số lần thử tối đa và khoảng nghỉ, sau đó đường xử lý thất bại.
2. **Phân loại exception trong retry policy.** Một retry interceptor được cấu hình chung có thể thử lại cả `AmqpRejectAndDontRequeueException` nếu policy mặc định cho phép; đừng cho rằng cứ ném exception này sẽ bỏ qua mọi Spring Retry advice phía ngoài. Thường loại lỗi validation khỏi tập retriable, chỉ retry exception kết nối/dependency có thể hồi phục.

### RejectAndDontRequeueRecoverer khác RepublishMessageRecoverer

| Recoverer | Khi retry đã exhausted | Cách message lỗi rời queue |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Ném `AmqpRejectAndDontRequeueException` | Container reject/nack không requeue, broker thử DLX |
| `RepublishMessageRecoverer` | Publish lại message sang exchange lỗi do app chỉ định, bổ sung error headers | Sau khi recoverer thành công, message nguồn thường được **ACK**; broker không tự dead-letter nó |
| `RepublishMessageRecovererWithConfirms` | Republish có xử lý publisher confirms/returns phù hợp | Hữu ích khi cần giảm rủi ro mất message giữa publish lại và ACK nguồn |

Ví dụ: ứng dụng muốn lưu exception type và error headers phong phú có thể chọn `RepublishMessageRecoverer`. Nhưng đây là **một lần publish mới**, không phải RabbitMQ tự dead-letter sau reject. Cần đảm bảo exchange lỗi tồn tại và cân nhắc confirms/returns trước khi coi việc recovery thành công.

## 8. AUTO và MANUAL: trách nhiệm xác nhận khác nhau

### 8.1. AUTO: trường hợp điển hình của exception

~~~java
@RabbitListener(queues = ReliabilityTopology.QUEUE, ackMode = "AUTO")
public void consume(String payload) {
    if (!isValid(payload)) {
        throw new AmqpRejectAndDontRequeueException(
            "Validation failed"
        );
    }
    process(payload); // thành công → container ACK
}
~~~

Đây là mẫu rõ ràng nhất. Container quyết định ACK/NACK theo outcome của listener. Ví dụ code dùng `isValid` và `process` như **hàm nghiệp vụ giả định**; đoạn Java chạy đầy đủ là `OrderEventListener` ở phần 4.

### 8.2. MANUAL: ưu tiên negative acknowledgement rõ ràng

Khi cấu hình `ackMode="MANUAL"`, code nghiệp vụ chịu trách nhiệm kết thúc mỗi delivery. Ví dụ minh họa:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;

@RabbitListener(queues = "orders.manual.q", ackMode = "MANUAL")
public void consumeManually(
        String payload,
        Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {

    if (payload.startsWith("invalid:")) {
        // Kết thúc message không hợp lệ, cho broker xử lý DLX nếu có.
        channel.basicReject(tag, false);
        return;
    }

    // Ví dụ xử lý đồng bộ, chỉ ACK sau khi hoàn tất.
    performBusinessWork(payload);
    channel.basicAck(tag, false);
}
~~~

Phương thức trên được trình bày để minh họa nhánh ACK/NACK và giả định `performBusinessWork` là hàm đã được định nghĩa ở service. Nếu công việc nghiệp vụ ném exception, phải có chính sách xử lý riêng để **không để delivery unacknowledged vô hạn**. Tránh gọi `basicAck` trong `finally` hay gửi cả ACK và NACK cho cùng tag.

**Không coi `throw new AmqpRejectAndDontRequeueException(...)` trong một MANUAL listener thông thường là tương đương tuyệt đối với `basicReject(tag, false)`.** Trách nhiệm settlement và tham số `rejectManual` của error handler ảnh hưởng kết quả; hãy sử dụng thao tác trên `Channel` khi bạn thực sự lựa chọn MANUAL để kiểm soát trực tiếp.

### 8.3. Lỗi xảy ra trước khi listener được gọi

Một payload JSON sai cú pháp hoặc header content type không hợp lệ có thể lỗi ở **message conversion** trước khi code trong `@RabbitListener` chạy. Khi đó listener không thể tự ném exception phân loại.

Spring AMQP mặc định dùng `ConditionalRejectingErrorHandler`. Một số lỗi *fatal* như `MessageConversionException`, lỗi ánh xạ tham số hoặc method signature không phù hợp được framework phân loại thành **reject không requeue**, ngay cả khi mặc định container là requeue. Với Spring AMQP hiện đại, handler có thể xử lý cả trường hợp `MANUAL` qua cấu hình `rejectManual`.

Điểm cần nhớ: **không phải mọi lỗi message đều xuất phát từ dòng code đầu tiên trong listener**. Khi thấy DLQ nhận message dù handler chưa log “received”, kiểm tra lỗi converter, schema, type headers và `ConditionalRejectingErrorHandler` trước khi kết luận broker giao sai message.

### 8.4. Fatal messages đã có x-death

Ở một số thiết kế retry bằng DLQ TTL quay về queue nguồn, message lỗi vĩnh viễn có thể bị đưa vào vòng lặp dead-letter. `ConditionalRejectingErrorHandler` có cơ chế phát hiện `x-death` trên một số lỗi fatal và **loại message** thay vì dead-letter tiếp, để tránh vòng lặp. Thuộc tính `discardFatalsWithXDeath` liên quan đến hành vi này.

Vì thế, **không đảm bảo mỗi lỗi fatal đều tạo thêm một record DLQ mới**. Nếu ứng dụng cần lưu mọi mẫu lỗi phục vụ kiểm toán, hãy thiết kế parking/error storage riêng, ghi metadata có kiểm soát và kiểm thử chính sách error handler của phiên bản Spring đang dùng.

## 9. Ngừng requeue không thay thế idempotency

Một lỗi khác thường xảy ra sau khi consumer **đã ghi database thành công**, nhưng connection mất trước khi broker nhận ACK:

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Spring Consumer
    participant DB as Database
    Q->>C: OrderPaid(eventId=evt-91)
    C->>DB: INSERT/UPDATE thành công
    DB-->>C: Commit
    Note over C,Q: Mất kết nối trước khi ACK đến broker
    Q->>C: Redelivery eventId=evt-91 sau reconnect
    C->>DB: Kiểm tra eventId đã xử lý
    DB-->>C: Đã có
    C-->>Q: ACK sau khi xác minh
~~~

Việc ném `AmqpRejectAndDontRequeueException` **không tạo exactly-once processing**. Bạn vẫn cần:

- **Event ID ổn định** qua các lần publish/retry, lưu trong body hoặc message properties.
- **Consumer idempotent:** bảng `processed_events` với unique key, hoặc thao tác cập nhật nghiệp vụ có điều kiện.
- **Giao dịch database hợp lý:** ghi kết quả và dấu đã xử lý trong cùng transaction khi có thể.
- **Quan sát retry/DLQ:** exception không phải cơ chế lưu lịch sử lỗi lâu dài.
- **Publisher confirms/returns:** kiểm tra đường gửi đến broker và khả năng định tuyến; đây là trách nhiệm riêng so với consumer reject.

Nếu một message có business side effect không thể đảo ngược (thanh toán, gửi email), trước khi phân loại “không thể xử lý” cần xem nó đã thực hiện tác động gì. Reject quá sớm sau một tác động một phần có thể khiến hệ thống thiếu bước hoàn tất hoặc thiếu quy trình bù trừ.

## 10. Thiết kế dead-letter path an toàn

### 10.1. Những sai lầm phổ biến

**Nhầm 1: Có exception là tự động có DLQ.** Sai. Nếu queue nguồn không cấu hình DLX, message reject không requeue có thể bị loại.

**Nhầm 2: DLX tồn tại thì chắc chắn có queue nhận.** Sai. Exchange vẫn cần binding đúng routing key và queue đích còn hoạt động. RabbitMQ có thể không route được dead-letter message.

**Nhầm 3: DLQ là “retry queue” mặc định.** Sai. DLQ chỉ nhận message từ dead-letter path. Muốn retry có delay cần cấu hình TTL/policy/consumer/re-publish hoặc tính năng delayed retry phù hợp; nếu quay về queue chính không giới hạn sẽ phát sinh vòng lặp.

**Nhầm 4: Bỏ requeue loại bỏ mọi duplicate.** Sai. Duplicate có thể đến từ publisher retry, ack thất lạc, recovery hoặc tác vụ nghiệp vụ thiếu idempotency.

**Nhầm 5: Mọi message bị reject đều tồn tại mãi trong DLQ.** Sai. DLQ có thể đầy, xóa, hết TTL hoặc không nhận được publish; phải thiết kế durability, retention và monitoring.

### 10.2. Dead-letter reliability

RabbitMQ thường dead-letter bằng cơ chế republish nội bộ. Tùy loại queue, cấu hình và trạng thái target, message có thể mất nếu đường dead-letter không khả dụng. Quorum queue có thể hỗ trợ **at-least-once dead-lettering** khi cấu hình đúng, dùng nội bộ publisher confirms để tăng mức bảo đảm; nó có điều kiện về queue type, overflow, target và các tham số liên quan. Không suy ra cứ dùng quorum queue là tất cả đường dead-letter luôn at-least-once.

Trong sản xuất, ưu tiên chính sách DLX có thể thay đổi an toàn theo vận hành, phân quyền để queue nguồn được dùng DLX và kiểm thử khi target queue hoặc DLX tạm không có sẵn. Khi yêu cầu không mất một sự kiện nào, cân nhắc thêm outbox, durable error storage hoặc quy trình đối soát ngoài RabbitMQ.

### 10.3. Theo dõi và xử lý message trong DLQ

Một quy trình DLQ tốt cần trả lời:

1. **Ai sở hữu DLQ?** Đội vận hành hay service có consumer riêng?
2. **Khi nào cảnh báo?** Ví dụ DLQ tăng liên tục, message cũ nhất quá ngưỡng, tỷ lệ reject tăng đột biến.
3. **Xem lỗi ở đâu?** Gắn event ID, loại event, schema version và error code trong log/trace; không ghi PII hoặc payload bí mật vào log công khai.
4. **Sửa và replay thế nào?** Chỉ replay sau khi sửa nguyên nhân hoặc chuyển đổi dữ liệu, giữ event ID để consumer chống trùng, đặt giới hạn số lần replay.
5. **Nếu không thể replay?** Ghi nhận quyết định xử lý thủ công, giữ bằng chứng phục vụ đối soát và quản lý retention theo chính sách dữ liệu.

## 11. Chẩn đoán lỗi

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Cùng message lỗi được giao liên tục | Listener ném exception thường, `defaultRequeueRejected=true`; chưa có retry giới hạn | Phân loại lỗi và dùng exception no-requeue cho lỗi vĩnh viễn, thêm retry/backoff cho lỗi tạm thời. |
| Ném `AmqpRejectAndDontRequeueException` mà DLQ trống | Không có DLX, DLX sai tên, binding/routing key sai; hoặc message bị discarding theo fatal x-death | Kiểm tra queue arguments/policies, DLX, bindings, log error handler và thời điểm delivery. |
| Message đến DLQ nhưng không có stack trace exception | Dead-letter do broker không tự thêm stack trace Java | Dùng log/trace với event ID hoặc error storage; tránh tự nhét stack trace nhạy cảm vào headers. |
| Đặt `defaultRequeueRejected=false` rồi message lỗi tạm thời biến mất | Chính sách toàn container reject quá sớm; không cấu hình DLX hoặc retry | Bổ sung retry có giới hạn và đường DLQ hợp lệ, hoặc phân loại per-message. |
| Listener báo lỗi, queue lại giảm mà không thấy DLQ | Handler bắt exception rồi return → AUTO ACK; hoặc DLX bị sai | Đảm bảo lỗi được chuyển ra container; kiểm tra ack mode và topology. |
| MANUAL listener ném exception mà `messages_unacknowledged` tăng mãi | Chưa kết thúc delivery bằng ACK/NACK; đường error handler không settle như mong đợi | Trong MANUAL, sử dụng `basicReject(tag, false)` hoặc `basicNack(tag, false, false)` có chủ đích. |
| Broker đóng channel với `unknown delivery tag` | ACK/NACK hai lần hoặc dùng tag của channel khác | Chỉ settle một lần, đúng channel; tránh xử lý bất đồng bộ không có quản lý delivery. |
| Retry có giới hạn nhưng vẫn xử lý validation nhiều lần | Retry interceptor áp dụng cho mọi exception kể cả no-requeue | Cấu hình exception classifier; loại permanent errors khỏi retriable exceptions. |
| Lỗi JSON trước khi vào listener nhưng DLQ có message | Spring `ConditionalRejectingErrorHandler` phân loại fatal | Kiểm tra converter, content type, schema và type headers. |
| Sau sửa lỗi, replay DLQ tạo duplicate effect | Event đã được xử lý một phần ở lần trước hoặc publisher retry | Áp dụng idempotency theo event ID, đối soát trước khi replay. |

### Chỉ số nên theo dõi

- `messages_ready` và `messages_unacknowledged` của queue chính, số message DLQ và tuổi message cũ nhất.
- Tỷ lệ listener exception phân theo lỗi **transient/permanent/fatal conversion**.
- Số lần reject không requeue, số lần requeue, throughput ACK và xu hướng redelivery.
- Độ trễ xử lý, timeout phụ thuộc ngoài và số lần Spring Retry đã thực hiện.
- DLX routing failures, availability của queue lỗi và log RabbitMQ/Spring.
- Event ID/correlation ID, queue, routing key, application version và schema version.

Đếm số lần exception trong log **không đồng nghĩa** đếm số message lỗi duy nhất: một message có thể gây nhiều exception do retry, trong khi một message bị reject không requeue có thể biến mất khỏi queue nguồn sau một lần duy nhất.

## 12. Bài thực hành tự kiểm tra

Thực hiện trên **RabbitMQ lab**, không thử thao tác phá kết nối hoặc queue của production:

1. Chạy ứng dụng ở phần 4 trên một vhost test mới. Kiểm tra `RabbitAdmin` khai báo `reliability.orders.x`, `reliability.orders.q`, `reliability.orders.dlx` và `reliability.orders.dlq` cùng hai binding.
2. Quan sát `ok:ORD-1001` được xử lý thành công. Xác nhận queue chính không giữ message này sau khi listener return.
3. Quan sát `invalid:` bị listener ném `AmqpRejectAndDontRequeueException`. Kiểm tra DLQ nhận đúng payload, `x-death.reason=rejected`, trong khi queue chính không redeliver vô hạn.
4. Trong vhost **lab khác**, tạm bỏ cấu hình DLX của queue nguồn trước khi tạo queue, chạy lại test và giải thích vì sao message invalid không còn ở queue nhưng cũng không có trong DLQ. Không sửa arguments của queue đang tồn tại bằng redeclare sai thuộc tính.
5. Tạo một handler test ném `IllegalStateException` thông thường với `defaultRequeueRejected=true`, chỉ trong thử nghiệm có giới hạn thời gian. Quan sát khả năng redelivery; dừng thử nghiệm để tránh vòng lặp.
6. Bật cấu hình Spring Retry hữu hạn, kiểm thử lỗi tạm thời và xác nhận sau khi hết lượt message đi tới DLQ theo recoverer. Kiểm tra rằng `max-attempts` thực sự khớp mong đợi ở phiên bản đang dùng.
7. Tách một lỗi validation khỏi retry bằng exception classifier. Xác nhận nó bị reject trực tiếp thay vì thử lại như lỗi kết nối.
8. Thử listener `MANUAL` với `basicReject(tag, false)` và đối chiếu DLQ. Không ACK lại cùng tag sau khi reject.
9. Mô phỏng xử lý DB hoàn tất nhưng ACK thất lạc trên queue durable, xác nhận consumer idempotent không ghi trùng hiệu ứng nghiệp vụ.

**Tiêu chí hoàn thành:** giải thích chính xác vì sao `AmqpRejectAndDontRequeueException` dừng requeue mặc định, DLX làm gì khi nhận một message bị reject, phân biệt quyết định reject riêng lẻ với chính sách toàn container và biết xây dựng retry có giới hạn cho lỗi tạm thời.

## 13. Tài liệu tham khảo

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `AmqpRejectAndDontRequeueException`, `ImmediateRequeueAmqpException`, retry và recoverers.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `defaultRequeueRejected`, `AcknowledgeMode`, container error handling.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, `rejectManual`, `discardFatalsWithXDeath` và fatal conversion exceptions.
- [Spring AMQP API — AmqpRejectAndDontRequeueException](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/AmqpRejectAndDontRequeueException.html): các constructor và thuộc tính `rejectManual`.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `@RabbitListener`, cấu hình retry và xử lý sau exhausted.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): điều kiện dead-letter, `requeue=false`, `x-death`, policies và dead-letter reliability.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK của consumer và ranh giới với publisher confirms.

> **Ghi nhớ:** `AmqpRejectAndDontRequeueException` là quyết định **ngừng giao lại một message không thể xử lý** trong Spring AMQP. Nó khiến container chọn `requeue=false`; việc message có được giữ trong DLQ hay bị loại phụ thuộc topology DLX của RabbitMQ. Lỗi tạm thời cần retry có giới hạn, còn tác động nghiệp vụ vẫn cần idempotency.
