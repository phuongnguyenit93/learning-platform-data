# Chọn classic, quorum, stream qua QueueBuilder và arguments phù hợp

## 1. Mục tiêu và bối cảnh

Trong chương **Spring Boot và topology** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, chúng ta kết hợp Spring AMQP với các khái niệm exchange, queue, binding và routing để xây dựng hệ thống nhắn tin bất đồng bộ. Ngoài cách gửi/nhận message bằng Java hoặc Spring AMQP, quyết định **loại queue** ảnh hưởng trực tiếp đến độ bền dữ liệu, khả năng chịu lỗi, cách retry/dead-letter, giới hạn tải và chiến lược vận hành.

Sau bài học, bạn có thể:

1. Phân biệt **classic queue**, **quorum queue** và **stream** của RabbitMQ dựa trên ngữ nghĩa xử lý message.
2. Dùng `org.springframework.amqp.core.QueueBuilder` để khai báo đúng `x-queue-type` và các `x-arguments` liên quan trong Spring Boot.
3. Tạo `Exchange`, `Queue`, `Binding` bằng Spring Bean/`Declarables` và hiểu cơ chế `RabbitAdmin` khai báo topology lên broker.
4. Chọn `x-message-ttl`, `x-max-length`, `x-dead-letter-exchange`, `x-delivery-limit`, `x-max-age` và `x-max-length-bytes` đúng **loại queue**.
5. Phân biệt khai báo topology với cấu hình consumer: prefetch, manual acknowledgements, consumer offset, retry và publisher confirms là các quyết định bổ sung.
6. Xử lý `PRECONDITION_FAILED - inequivalent arg` khi đổi khai báo, đồng thời lập kế hoạch chuyển loại queue mà không mất dữ liệu.
7. Xây bộ kiểm tra thực hành để chứng minh ba loại queue có hành vi khác nhau.

**Tình huống chung:** Hệ thống thương mại điện tử nhận ba dòng dữ liệu:

- Thông báo trạng thái gửi email/notification, mất một số thông báo thử nghiệm có thể chấp nhận được → cân nhắc **classic**.
- Lệnh ghi nhận thanh toán, cần phục hồi khi node lỗi, kiểm soát retry và dead-letter → cân nhắc **quorum**.
- Dòng sự kiện audit phục vụ nhiều hệ thống, phải lưu dữ liệu lịch sử và phát lại → cân nhắc **stream**.

Ba dòng đều có thể nhận message qua exchange/binding, nhưng việc sử dụng **cùng một loại queue** cho cả ba thường không diễn đạt được đúng yêu cầu.

## 2. Queue nào phù hợp với yêu cầu nào?

### 2.1. Bảng so sánh theo ngữ nghĩa

| Tiêu chí | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| Mục tiêu thiết kế | Queue truyền thống, tính năng đa dạng | Queue được nhân bản, ưu tiên an toàn dữ liệu và nhất quán | Nhật ký sự kiện append-only, throughput/replay và backlog lớn |
| Consumer sau khi ack | Message được loại khỏi hàng đợi theo cơ chế queue | Message được loại khỏi hàng đợi logic theo cơ chế queue | Ack/offset **không xóa message ngay**; retention quyết định khi nào dữ liệu cũ được loại |
| Đọc lại message đã xử lý | Không trực tiếp được; cần bản sao hoặc lưu trữ ngoài | Không trực tiếp được sau khi ack | Được, nếu message còn trong retention |
| Nhân bản qua node | Classic của RabbitMQ 4.x **không được nhân bản** | Replica theo quorum, hoạt động cần đa số thành viên | Có leader/replica; cần đa số replica để duy trì hoạt động |
| Durable | Có thể durable; non-durable tùy phiên bản/chính sách broker | Bắt buộc durable | Bắt buộc durable |
| Exclusive / auto-delete dùng cho queue tạm | Có (theo ràng buộc tương ứng) | Không phù hợp/không hỗ trợ | Không phù hợp/không hỗ trợ |
| Message priority | Hỗ trợ `x-max-priority` | Không hỗ trợ message priority kiểu classic | Không hỗ trợ |
| TTL / DLX | TTL và DLX theo mô hình queue | TTL và DLX, hỗ trợ poison message handling | **Retention** thay cho message TTL; stream không hỗ trợ DLX kiểu queue |
| Số lần xử lý thất bại | Cần tự thiết kế giới hạn retry | Có delivery limit theo cơ chế quorum | Cần quản lý lỗi/offset và luồng xử lý riêng |
| Khai báo bằng Spring `QueueBuilder` | `durable(...).build()` hoặc explicit `x-queue-type=classic` | `durable(...).quorum().build()` | `durable(...).stream().build()` |
| Ứng dụng điển hình | Công việc tạm/đơn giản, thông báo ít critical | Payment commands, công việc quan trọng | Audit trail, phân tích, nhiều consumer độc lập, backfill |

**Lưu ý theo phiên bản:** Classic queues từ **RabbitMQ 4.0** là queue không nhân bản. RabbitMQ 3.x từng có các cơ chế mirror classic đã bị loại bỏ ở 4.x; không nên thiết kế hệ thống mới dựa trên hành vi mirror cũ. Quorum và stream cần mô hình cluster/replica được thiết lập đúng; trên broker một node, khai báo được queue không có nghĩa là đã đạt high availability.

### 2.2. Chọn theo câu hỏi nghiệp vụ

```mermaid
flowchart TD
    A["Hệ thống cần làm gì với message?"] --> B{"Phải đọc lại dữ liệu đã được consumer xử lý?"}
    B -- "Có" --> S["Stream: append-only + retention + offset"]
    B -- "Không" --> C{"Cần chịu lỗi node và an toàn dữ liệu nhờ replica?"}
    C -- "Có" --> Q["Quorum: replicated work queue"]
    C -- "Không" --> D{"Cần priority, queue tạm hoặc các tính năng classic?"}
    D -- "Có" --> K["Classic"]
    D -- "Không" --> E["Đánh giá tải, độ trễ, khả năng vận hành và SLA"]
    E --> K
    E --> Q
```

Quyết định không chỉ là tên queue. Hãy chốt **định mức lưu dữ liệu**, **mất dữ liệu có chấp nhận không**, **mức độ lặp lại khi retry**, **độ trễ/throughput**, **số node**, **chính sách backup** và **cách consumer tiêu thụ**.

### 2.3. Cùng exchange, nhiều queue type

```text
                 RabbitTemplate
                      |
                exchange: shop.events (topic)
                      |
            +---------+---------+
            |         |         |
  notification.#   payment.#   audit.#
            |         |         |
         Classic    Quorum    Stream
         queue      queue     queue
            |         |         |
     Email worker   Payment   Analytics + Audit
                    worker      (nhiều reader,
                                có thể replay)
```

Exchange định tuyến dựa vào routing key và bindings; loại queue là **đặc tính của đích lưu trữ**. Publisher không chọn loại queue thông qua `RabbitTemplate.convertAndSend(...)`. Publisher gửi vào exchange, broker định tuyến message tới các queue đã được bind.

## 3. QueueBuilder tạo ra cái gì?

`QueueBuilder` là API fluent của **Spring AMQP**, sinh ra một đối tượng `Queue` chứa:

- Tên queue.
- `durable`, `exclusive`, `autoDelete`.
- Map arguments, ví dụ `x-queue-type`, `x-message-ttl`, `x-dead-letter-exchange`.

Nó **chưa tự tạo tài nguyên trên RabbitMQ** chỉ vì bạn gọi `.build()`. Khi Spring Bean `Queue` được `RabbitAdmin` hoặc thành phần provisioning tương ứng phát hiện, admin sẽ gửi lệnh AMQP `queue.declare` đến broker.

### 3.1. Các cách khai báo tối thiểu

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue classic = QueueBuilder.durable("sample.classic")
    .withArgument("x-queue-type", "classic")
    .build();

Queue quorum = QueueBuilder.durable("sample.quorum")
    .quorum()
    .build();

Queue stream = QueueBuilder.durable("sample.stream")
    .stream()
    .build();
```

`QueueBuilder.quorum()` điền `x-queue-type=quorum`. `QueueBuilder.stream()` điền `x-queue-type=stream`. Với classic, bạn có thể dùng `QueueBuilder.durable("sample.classic").build()`; tuy nhiên **nếu vhost cấu hình default queue type khác classic**, khai báo không chỉ định type có thể được broker tạo dưới loại mặc định ấy. Muốn bảo đảm rõ loại classic khi tạo queue mới, điền explicit `x-queue-type=classic` như ví dụ.

`QueueBuilder.quorum()` có từ Spring AMQP **2.2.2** và `QueueBuilder.stream()` có từ **2.4**. Ứng dụng dùng phiên bản Spring AMQP cũ hơn cần nâng phiên bản phù hợp hoặc đặt `withArgument("x-queue-type", "...")` nếu broker hỗ trợ.

### 3.2. Các helper so với raw arguments

| `QueueBuilder` | Queue argument được đặt | Ngữ nghĩa |
| --- | --- | --- |
| `.quorum()` | `x-queue-type = quorum` | Chọn quorum |
| `.stream()` | `x-queue-type = stream` | Chọn stream |
| `.withArgument("x-queue-type", "classic")` | `x-queue-type = classic` | Chọn classic rõ ràng |
| `.ttl(60_000)` | `x-message-ttl = 60000` | Message TTL (mili giây) cho queue hỗ trợ |
| `.maxLength(50_000L)` | `x-max-length = 50000` | Giới hạn số message kiểu queue, **không phải stream retention** |
| `.maxPriority(5)` | `x-max-priority = 5` | Priority cho **classic**, không dùng trên quorum/stream |
| `.deadLetterExchange("shop.dlx")` | `x-dead-letter-exchange` | Dead letter của classic/quorum |
| `.deadLetterRoutingKey("payment.failed")` | `x-dead-letter-routing-key` | Routing key khi dead-letter |
| `.deliveryLimit(10)` | `x-delivery-limit = 10` | Hạn mức delivery failure dành cho **quorum** |
| `.withArgument("x-max-age", "7D")` | `x-max-age = 7D` | Stream retention theo tuổi |
| `.withArgument("x-max-length-bytes", 2_000_000_000L)` | `x-max-length-bytes = 2GB` | Với stream: retention theo tổng byte, áp dụng theo segment |
| `.withArgument("x-stream-max-segment-size-bytes", 100_000_000)` | Kích thước segment của stream | Chỉ cấu hình khi thực sự cần điều chỉnh storage |

Các `withArgument(...)` nhận `Object`; hãy dùng **đúng kiểu dữ liệu** broker kỳ vọng (số nguyên, số nguyên dài, chuỗi). Ví dụ `"60000"` dạng `String` khác với `60000` dạng số khi broker so sánh tham số khai báo.

**Cảnh báo:** Các helper không kiểm tra đầy đủ mọi tổ hợp tính năng phù hợp với loại queue. `QueueBuilder.stream().ttl(60000)` tạo ra khai báo mâu thuẫn về ngữ nghĩa; đừng cho rằng Spring sẽ tự chuyển TTL thành retention.

## 4. Ví dụ Spring Boot: khai báo cả ba loại và binding tương ứng

### 4.1. Phụ thuộc và cấu hình kết nối

Với ứng dụng Spring Boot, thêm starter:

```xml
<!-- pom.xml: phiên bản Spring AMQP do Spring Boot BOM quản lý -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Ví dụ `application.yml` cho môi trường dev:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    # username/password nên cấp từ secret hoặc biến môi trường.
    # spring.rabbitmq.dynamic bật thì Boot có thể cấu hình RabbitAdmin.
```

`5672` là cổng **AMQP 0-9-1** thông thường. Native RabbitMQ Stream Protocol thường dùng cổng **5552** và cần Stream client/Environment tương ứng; `QueueBuilder.stream()` chỉ định kiểu topology, không tự chuyển `RabbitTemplate` sang giao thức 5552.

### 4.2. Một lớp cấu hình `Declarables` đầy đủ

Ví dụ dưới đây sử dụng các tham số minh họa để phân biệt ba loại queue. Các giá trị TTL, max length, DLX và retention nên được điều chỉnh theo SLA, dung lượng và vận hành trước khi đưa vào production.

```java
package example.topology;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ShopRabbitTopology {

    @Bean
    public Declarables shopTopology() {

        // Publisher chỉ cần gửi vào một exchange chính.
        TopicExchange events = new TopicExchange(
            "shop.events", true, false);

        DirectExchange dlx = new DirectExchange(
            "shop.dlx", true, false);

        // 1. Classic: thông báo có hạn TTL, nhận được DLX khi hết hạn/lỗi.
        Queue notification = QueueBuilder.durable("shop.notification.classic")
            .withArgument("x-queue-type", "classic")
            .ttl(60_000)              // message TTL = 60 giây
            .maxLength(50_000L)
            .deadLetterExchange("shop.dlx")
            .deadLetterRoutingKey("notification.failed")
            .build();

        // 2. Quorum: xử lý payment, có delivery limit và dead-letter.
        Queue payment = QueueBuilder.durable("shop.payment.quorum")
            .quorum()
            .deliveryLimit(10)        // giới hạn theo hành vi phiên bản broker
            .deadLetterExchange("shop.dlx")
            .deadLetterRoutingKey("payment.failed")
            .build();

        // 3. Stream: audit có khả năng replay, retention theo thời gian/byte.
        Queue audit = QueueBuilder.durable("shop.audit.stream")
            .stream()
            .withArgument("x-max-age", "7D")
            .withArgument("x-max-length-bytes", 2_000_000_000L)
            .build();

        // DLQ là queue riêng: lỗi notification và payment không trộn lẫn.
        Queue notificationDlq =
            QueueBuilder.durable("shop.notification.dlq").quorum().build();

        Queue paymentDlq =
            QueueBuilder.durable("shop.payment.dlq").quorum().build();

        return new Declarables(
            events,
            dlx,
            notification,
            payment,
            audit,
            notificationDlq,
            paymentDlq,

            BindingBuilder.bind(notification)
                .to(events).with("notification.#"),

            BindingBuilder.bind(payment)
                .to(events).with("payment.#"),

            BindingBuilder.bind(audit)
                .to(events).with("audit.#"),

            BindingBuilder.bind(notificationDlq)
                .to(dlx).with("notification.failed"),

            BindingBuilder.bind(paymentDlq)
                .to(dlx).with("payment.failed")
        );
    }
}
```

Các bước hoạt động:

1. Spring khởi tạo Bean `Declarables` với ba Queue chính, hai DLQ, hai exchange và các binding.
2. `RabbitAdmin` được cấu hình trong ứng dụng sẽ gửi khai báo topology khi mở kết nối AMQP theo lifecycle của Spring AMQP.
3. Broker tạo từng queue với `x-queue-type` và arguments tương ứng hoặc kiểm tra tính tương đương nếu chúng đã tồn tại.
4. Khi producer gửi `routingKey="payment.authorized"` vào `shop.events`, message đi đến `shop.payment.quorum`.
5. Nếu payment bị từ chối không requeue hoặc hết điều kiện retry theo cấu hình, broker có thể dead-letter qua `shop.dlx` với key `payment.failed` đến `shop.payment.dlq`.
6. Message `audit.order-created` được định tuyến vào `shop.audit.stream` và có thể được nhiều stream reader đọc lại trong thời hạn retention.

**Giới hạn của demo:** Việc khai báo DLX chưa tự biến mọi lỗi thành bản tin dead-letter. Consumer phải xác định `ack/nack/reject` phù hợp; broker cần cấu hình và quyền để publish dead letter đến đích. Nếu `shop.dlx`/binding/DLQ không tồn tại hoặc không định tuyến được, có rủi ro mất message. Nếu cần độ tin cậy đặc biệt cho dead-letter từ quorum, xem mục 6.3.

### 4.3. Publish theo routing key

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ShopEventPublisher {

    private final RabbitTemplate rabbit;

    public ShopEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void sendNotification(String payload) {
        rabbit.convertAndSend("shop.events", "notification.email", payload);
    }

    public void requestPayment(String payload) {
        rabbit.convertAndSend("shop.events", "payment.authorized", payload);
    }

    public void writeAudit(String payload) {
        rabbit.convertAndSend("shop.events", "audit.order-created", payload);
    }
}
```

`RabbitTemplate` gửi message tới exchange theo AMQP 0-9-1. Để có bảo đảm ghi nhận tốt hơn, bổ sung **publisher confirms** (và returned messages/mandatory phù hợp) cho các sự kiện quan trọng. Queue durable không tự làm một thao tác publish trở thành exactly-once hoặc biến một message chưa đến broker thành bền vững.

### 4.4. Listener cho classic và quorum

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShopWorkers {

    @RabbitListener(queues = "shop.notification.classic")
    public void notifyCustomer(String payload) {
        // Gửi thông báo hoặc cập nhật kết quả gửi.
        // Ném exception nếu chưa xử lý xong theo chính sách của container.
    }

    @RabbitListener(queues = "shop.payment.quorum")
    public void handlePayment(String payload) {
        // Thực hiện nghiệp vụ idempotent trong transaction.
        // Xem xét retry + DLQ khi thất bại.
    }
}
```

Ở `@RabbitListener` tiêu chuẩn, listener container thường quản lý ack theo chế độ `AcknowledgeMode.AUTO` (tên AUTO không đồng nghĩa `autoAck=true` của Java Client; Spring vẫn có thể ack sau khi method hoàn tất). Nếu cần quyết định ack/nack chính xác, cấu hình `AcknowledgeMode.MANUAL` và dùng `Channel` được container truyền cho listener.

**Không** kỳ vọng chỉ gọi `.quorum()` thì Spring listener tự có idempotency, prefetch đúng tải, retry có delay, error handler hoặc DLQ tự hoạt động. Topology và logic xử lý là hai phần riêng.

## 5. Classic queue: TTL, ưu tiên và giới hạn tải

Classic phù hợp khi cần queue truyền thống, chấp nhận rủi ro mất dữ liệu khi node lưu queue hỏng, hoặc cần các tính năng mà quorum/stream không có.

### 5.1. Ví dụ queue ưu tiên

```java
Queue priorityClassic = QueueBuilder.durable("shop.email.priority")
    .withArgument("x-queue-type", "classic")
    .maxPriority(5)
    .build();
```

Producer có thể gửi `priority` trong AMQP message properties. Dù queue hỗ trợ priority, **không bảo đảm xử lý tuyệt đối theo priority**: message đã được giao trước, prefetch, tốc độ consumer và queue backlog vẫn ảnh hưởng thứ tự quan sát.

Không chèn `.maxPriority(5)` vào quorum hay stream; RabbitMQ không hỗ trợ priority message cho hai loại ấy theo cách classic.

### 5.2. Phân biệt TTL, queue expiry và max length

| Khái niệm | Argument | Khi nào có hiệu lực | Kết quả |
| --- | --- | --- | --- |
| Message TTL | `x-message-ttl` / `.ttl(ms)` | Thời gian message được giữ trong queue | Hết hạn → dead-letter nếu có DLX, nếu không có thể loại bỏ |
| Queue expiry | `x-expires` / `.expires(ms)` | Queue không được dùng trong thời gian chỉ định | **Cả queue** có thể bị xóa, không dùng để làm retention sự kiện |
| Max message count | `x-max-length` / `.maxLength(...)` | Queue đạt ngưỡng số message | Theo overflow policy: drop-head hoặc từ chối publish |
| Max byte count | `x-max-length-bytes` | Queue đạt ngưỡng body bytes | Tùy overflow policy |
| Priority | `x-max-priority` | Classic ưu tiên delivery message | Không biến thành các luồng processing chắc chắn theo business version |

Mặc định của queue length limit có thể **loại từ đầu queue** (drop-head), gây mất dữ liệu bất ngờ nếu đặt limit nhưng không cấu hình overflow. Với workload cần bảo vệ message, cân nhắc `x-overflow=reject-publish` cùng publisher confirms, theo dõi negative confirms và quyết định retry/buffer ở producer. Các ngưỡng ảnh hưởng tài nguyên tốt nhất được vận hành qua **policy**, tránh đóng cứng rồi khó đổi.

### 5.3. Durable không đồng nghĩa replica

`QueueBuilder.durable("...")` yêu cầu queue tồn tại qua khởi động lại broker theo giới hạn của loại queue. Với classic trong RabbitMQ 4.x, durable **không tự nhân bản** queue sang node khác; nếu node lưu classic queue gặp sự cố không thể phục hồi, queue/dữ liệu có thể không có bản sao.

Quorum phù hợp hơn nếu bài toán cần **quorum replicated data safety**. Tuy nhiên, trong cả hai trường hợp, publisher cần xác nhận kết quả gửi và consumer cần ack đúng thời điểm.

## 6. Quorum queue: độ bền, retry và dead-letter

### 6.1. Quy tắc khai báo

```java
Queue payment = QueueBuilder.durable("shop.payment.quorum")
    .quorum()
    .deliveryLimit(10)
    .deadLetterExchange("shop.dlx")
    .deadLetterRoutingKey("payment.failed")
    .build();
```

Điều cần biết:

- Quorum queue là **durable** và có các replica Raft; yêu cầu đủ thành viên đa số (quorum) để tiếp tục hoạt động.
- Không cấu hình `exclusive()`, `autoDelete()` hoặc `nonDurable()` cho quorum.
- Quorum phù hợp với work queue có dữ liệu quan trọng; thường có chi phí ghi/đồng bộ lớn hơn classic.
- Một quorum queue có nhiều consumer cạnh tranh (competing consumers); xử lý lại sau crash có thể dẫn đến **at-least-once**, nên message handler vẫn cần idempotent.
- Mặc định nhóm replica thường gồm tối đa 3 member, tùy số node khả dụng và cấu hình broker. **Không** đồng nghĩa 3 instance Spring Boot tạo ra 3 replica; replication là tính năng của **broker cluster**.

### 6.2. `x-delivery-limit`: phải xem phiên bản RabbitMQ

`QueueBuilder.deliveryLimit(10)` khai báo `x-delivery-limit=10` cho quorum. Hạn mức này giúp ngăn một message lỗi luôn được phân phối lại vô hạn, sau đó nó có thể dead-letter hoặc bị loại bỏ tùy topology.

**Các khác biệt phiên bản quan trọng:**

- RabbitMQ **4.0+** đặt default delivery limit cho quorum queues là **20** nếu không cấu hình khác. RabbitMQ 3.x trước đó thường không có hạn mức mặc định.
- Từ RabbitMQ **4.3**, `basic.nack(requeue=true)` không tăng bộ đếm **delivery-count** dùng đánh giá delivery limit; `basic.reject` và một số lỗi delivery thật sự có thể tăng bộ đếm. Với phiên bản 4.2 trở về trước, hành vi của `basic.nack` khác.
- Nếu code retry dựa vào việc `nack(requeue=true)` sẽ luôn làm message hết số lần thử, **phải đánh giá lại khi nâng lên RabbitMQ 4.3+**. Khi cần giới hạn số lần retry nghiệp vụ, hãy dùng cơ chế retry định lượng riêng hoặc chọn đúng hình thức reject và DLX theo tài liệu của phiên bản broker.

Tránh kết luận “quorum tự bảo đảm retry đúng 10 lần”. Delivery limit là cơ chế **phòng poison message cấp broker**, không thay cho chiến lược retry với delay, phân biệt lỗi vĩnh viễn/tạm thời và quan sát dead-letter.

### 6.3. At-least-once dead-lettering không bật chỉ bằng `deadLetterExchange(...)`

Quorum hỗ trợ dead-lettering an toàn hơn trong một số cấu hình, nhưng **chế độ at-least-once dead-lettering cần cấu hình riêng**, thường qua broker policy:

- `dead-letter-strategy = at-least-once`.
- `overflow = reject-publish`.
- `dead-letter-exchange` hợp lệ, binding đến đích tồn tại và đủ khả năng tiếp nhận.
- Phiên bản/tính năng broker phù hợp và các điều kiện cụ thể khác theo RabbitMQ documentation.

Nếu vẫn dùng overflow `drop-head`, chế độ dead-lettering có thể rơi về `at-most-once`. Các message đang chờ chuyển DLX có thể tiếp tục chiếm tài nguyên source quorum queue; khi đích DLQ lỗi, lưu lượng source có thể bị tác động. Vì vậy phải monitor DLQ, backlog nguồn và disk/memory.

**Tại sao ví dụ ở mục 4 không bật ngay at-least-once DLX?** Nó chỉ minh họa `QueueBuilder`; mức bảo đảm dead-letter là quyết định **vận hành toàn topology**, cần policy/giám sát/test đầy đủ. Không nên coi helper của Spring tự cấu hình điều đó.

## 7. Stream: retention và replay, không dùng queue TTL

### 7.1. Khai báo stream bằng `QueueBuilder`

```java
Queue audit = QueueBuilder.durable("shop.audit.stream")
    .stream()
    .withArgument("x-max-age", "7D")
    .withArgument("x-max-length-bytes", 2_000_000_000L)
    .withArgument("x-stream-max-segment-size-bytes", 100_000_000)
    .build();
```

**Các tham số đáng chú ý:**

| Argument | Vai trò | Cần chú ý |
| --- | --- | --- |
| `x-queue-type = stream` | Tạo stream queue | Loại queue không đổi sau khi tạo |
| `x-max-age = 7D` | Giữ message tối đa theo tuổi segment, khoảng 7 ngày | Không tương đương message TTL chính xác từng message |
| `x-max-length-bytes = 2_000_000_000` | Giới hạn dữ liệu stream theo dung lượng | Dữ liệu cũ bị xóa theo **segment**, không theo ack |
| `x-stream-max-segment-size-bytes` | Cấu hình kích thước segment trên disk | Tùy workload; có các hạn chế thay đổi sau khi tạo |
| `x-stream-filter-size-bytes` | Kích thước Bloom filter khi dùng stream filtering | Chỉ dùng khi có yêu cầu filtering/phiên bản hỗ trợ |

Stream vẫn có thể được bind vào exchange và nhận message qua AMQP 0-9-1. Nhưng **cách đọc** khác classic/quorum:

- Mỗi consumer có vị trí đọc **offset**; có thể replay dữ liệu còn trong retention.
- Ack không dẫn đến việc xóa message ngay; dữ liệu được xóa theo retention.
- Stream không hỗ trợ queue-style **message priority, message TTL, DLX, exclusive, autoDelete**.
- Nếu dùng AMQP 0-9-1 để đọc stream, consumer cần **manual acknowledgement** và **QoS/prefetch**, cấu hình điểm bắt đầu bằng consumer argument `x-stream-offset` như `first`, `last`, `next`, offset số hoặc timestamp.
- Nếu không cấu hình offset, consumer mới thường bắt đầu tại `next`; có thể không đọc dữ liệu lịch sử.

### 7.2. Lỗi áp dụng tham số của classic lên stream

```java
// SAI về ngữ nghĩa: Stream không phải queue TTL + DLX truyền thống.
Queue wrongStream = QueueBuilder.durable("shop.audit.stream")
    .stream()
    .ttl(60_000)
    .deadLetterExchange("shop.dlx")
    .maxPriority(5)
    .build();
```

Không dùng đoạn trên. Với stream, hãy chuyển yêu cầu “giữ sự kiện 7 ngày” sang `x-max-age=7D`, và yêu cầu “message lỗi” sang **logic retry, checkpoint, DLQ/quarantine riêng tại tầng xử lý**, thay vì dựa vào cơ chế DLX của queue truyền thống.

### 7.3. Spring AMQP hỗ trợ stream qua hai hướng

**Hướng A — Stream queue qua AMQP 0-9-1:** `QueueBuilder.stream()` khai báo topology và `RabbitAdmin` có thể tạo stream. `RabbitTemplate` cũng có thể publish qua exchange. Khi tiêu thụ stream bằng AMQP, cần xử lý yêu cầu offset và ack theo RabbitMQ Streams; chỉ dùng `@RabbitListener` mặc định có thể không đạt kỳ vọng đọc lại lịch sử.

**Hướng B — Native stream protocol:** thêm dependency `org.springframework.amqp:spring-rabbit-stream` tương thích phiên bản Spring AMQP. Dùng `RabbitStreamTemplate`, `StreamListenerContainer` hoặc `StreamRabbitListenerContainerFactory` cùng `com.rabbitmq.stream.Environment`. Đây là đường đi phù hợp khi cần native offset tracking, thông lượng lớn và các chức năng stream nâng cao.

Ví dụ topology **độc lập** khi ứng dụng chỉ sử dụng native stream client (không tạo cùng stream đồng thời bởi `RabbitAdmin` và `StreamAdmin`):

```java
import java.time.Duration;
import org.springframework.rabbit.stream.support.StreamAdmin;
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;

// Ví dụ minh họa riêng; cấu hình Environment theo stream protocol.
@Bean
StreamAdmin streamAdmin(Environment environment) {
    return new StreamAdmin(environment, creator -> {
        creator.stream("shop.audit.stream")
            .maxAge(Duration.ofDays(7))
            .create();
    });
}
```

Theo tài liệu Spring AMQP, `RabbitAdmin` khai báo các `Queue`/`Declarables` khi có kết nối AMQP được mở. **Ứng dụng chỉ chạy native stream components** có thể không kích hoạt AMQP admin, vì thế nên dùng `StreamAdmin` hoặc provisioning ngoài ứng dụng. Tránh có hai nguồn khai báo cùng một tên nhưng **khác arguments/retention**, vì rất dễ gây declaration mismatch.

## 8. Policy, operator policy và khai báo cứng: chọn nơi quản lý cấu hình

### 8.1. Thông số nào nên ở code, thông số nào nên ở broker?

| Cấu hình | Đề xuất | Lý do |
| --- | --- | --- |
| Tên exchange/queue/binding | Code/IaC hoặc provisioning versioned | Là contract của hệ thống |
| `x-queue-type` | Chốt khi khai báo queue mới (hoặc DQT của vhost có kiểm soát) | **Immutable**; không đổi bằng policy |
| Priority `x-max-priority` | Chốt khi khai báo classic queue | Cấu hình xác định ở thời điểm tạo queue |
| Message TTL, queue length, DLX | Ưu tiên **user policy** khi yêu cầu vận hành cần đổi thường xuyên | Có thể cập nhật mà không cần redeploy app |
| Stream `max-age`, `max-length-bytes` | Ưu tiên policy nếu phù hợp | Dễ điều chỉnh retention theo disk và SLA |
| Stream segment size / filter size | Chốt lúc tạo hoặc quy trình migration phù hợp | Một số thiết lập không được áp dụng lại cho stream đã tồn tại |
| Hard limit ở tổ chức | Operator policy | Cưỡng chế giới hạn tài nguyên ở tầng broker |

Đối với các tham số có thể cấu hình bằng policy, RabbitMQ thường ưu tiên **x-arguments do client khai báo** trước user policy khi cùng một key. **Operator policy** dùng làm guardrail và có độ ưu tiên cao hơn; với nhiều giới hạn dạng số, giá trị thấp hơn sẽ thắng. Vì vậy nếu code đã hardcode `x-max-age` hoặc `x-message-ttl`, thay đổi user policy có thể **không có tác dụng như dự kiến**.

**Trong ví dụ bài học**, arguments được ghi trực tiếp để người học nhìn thấy ý nghĩa của từng field. Trong production, cân nhắc để code chỉ khai báo `x-queue-type` và contract topology, còn phần giới hạn TTL/retention/overflow/DLX tùy tổ chức đưa sang policy do đội vận hành quản lý.

### 8.2. Default Queue Type (DQT) theo vhost

RabbitMQ hỗ trợ **default queue type** ở virtual host và có thể có default cấp node. Nếu client không gửi `x-queue-type`, broker chọn loại mặc định tại thời điểm khai báo queue mới. Điều này có thể khiến cùng code:

```java
Queue queue = QueueBuilder.durable("shop.orders").build();
```

tạo classic trong vhost này và quorum trong vhost khác, tùy DQT. Với topology cần tính dự đoán được, nên dùng `.quorum()`, `.stream()` hoặc đặt rõ `x-queue-type=classic`. **Không suy luận loại queue dựa chỉ vào tên**, và kiểm tra thực tế trên broker.

## 9. Thay đổi queue type: vì sao không thể sửa tại chỗ?

Giả sử phiên bản cũ tạo `shop.payment` dạng **classic**, sau đó developer đổi:

```java
// Phiên bản cũ
Queue oldQueue = QueueBuilder.durable("shop.payment")
    .withArgument("x-queue-type", "classic")
    .build();

// Phiên bản mới — không thể biến classic có sẵn thành quorum!
Queue newQueue = QueueBuilder.durable("shop.payment")
    .quorum()
    .build();
```

Khi `RabbitAdmin` gửi lại `queue.declare` cho `shop.payment` nhưng arguments không tương đương với queue đang tồn tại, broker có thể trả:

```text
PRECONDITION_FAILED - inequivalent arg 'x-queue-type'
for queue 'shop.payment' in vhost '/':
received 'quorum' but current is 'classic'
```

Đây là **xung đột topology**, không phải lỗi của `QueueBuilder`. `x-queue-type` là đặc tính **immutable**; thay đổi code không biến đổi queue cũ. Lỗi có thể khiến channel khai báo đóng và listener/admin khởi động không thành công.

### 9.1. Quy trình migration an toàn hơn

1. Kiểm kê queue hiện có, loại queue, DLX, TTL, binding, số Ready/Unacked và các consumer thực tế.
2. Chọn **tên queue mới**, ví dụ `shop.payment.v2.quorum`, thay vì redeclare tên cũ.
3. Tạo queue mới và binding mới bằng versioned topology. Kiểm tra replica và quyền truy cập.
4. Chuyển hướng publisher bằng thay đổi binding/routing, hoặc phát song song có kiểm soát nếu kế hoạch yêu cầu.
5. Tiếp tục xử lý **backlog của queue cũ** cho đến khi drain; nếu buộc di chuyển dữ liệu, thiết kế công cụ copy/re-publish với publisher confirms và chống trùng.
6. Kiểm tra data reconciliation, DLQ, duplicate và alert; sau đó ngừng consumer cũ.
7. Chỉ xóa queue cũ sau khi có xác nhận vận hành và backup phù hợp. Xóa queue để sửa lỗi khai báo có thể **xóa mọi message đang có**.

Trong migration có thể xuất hiện duplicate giữa hai đường xử lý, vì thế event ID/idempotency là lớp bảo vệ cần thiết. Không mặc định DLX tự di chuyển toàn bộ backlog đang chờ từ queue cũ sang queue mới.

### 9.2. Tại sao chỉ dùng `ignoreDeclarationExceptions` là không đủ?

Một số cấu hình Spring cho phép bỏ qua exception khi khai báo, nhưng nếu app tiếp tục chạy với queue **khác loại/arguments** kỳ vọng, hành vi runtime vẫn có thể sai. Chỉ nên dùng khi đã hiểu và chấp nhận sự khác biệt; tốt hơn là sửa topology hoặc triển khai migration rõ ràng.

## 10. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân đáng kiểm tra | Cách xử lý |
| --- | --- | --- |
| `PRECONDITION_FAILED - inequivalent arg 'x-queue-type'` | Queue có sẵn khác loại | Kiểm tra queue type, dùng tên v2/migration; không cố sửa tại chỗ |
| `PRECONDITION_FAILED - inequivalent arg 'x-message-ttl'` | Code và queue hiện có khác TTL | Kiểm tra arguments và chính sách, thống nhất chủ sở hữu topology |
| Không thấy stream queue được tạo khi chỉ chạy native stream app | `RabbitAdmin` chưa có kết nối AMQP để khai báo | Sử dụng `StreamAdmin` hoặc provisioning ngoài app |
| Khai báo quorum/stream với `exclusive()` | Loại queue không hỗ trợ queue tạm/exclusive | Chuyển sang classic queue phù hợp hoặc bỏ yêu cầu exclusive |
| Stream vẫn giữ message sau khi consumer ack | Đây là **non-destructive read** | Kiểm tra retention, offset và disk usage; không dùng ack để xóa |
| Stream listener không đọc dữ liệu lịch sử | Bắt đầu từ `next` hoặc không đặt offset | Cấu hình `x-stream-offset` hoặc native `OffsetSpecification` |
| Message quorum bị loại bỏ sau nhiều lỗi | Delivery limit và DLX không phù hợp | Kiểm tra phiên bản, header, DLQ và retry policy |
| Lệnh `basicNack(requeue=true)` không chạm delivery limit như kỳ vọng | RabbitMQ 4.3+ thay đổi delivery-count semantics | Dùng retry policy định lượng hoặc reject đúng trường hợp |
| TTL/quá tải nhưng không thấy DLQ | Thiếu exchange/binding, hoặc route sai | Khai báo DLX và DLQ, kiểm tra routing và quyền |
| Tăng số instance Spring Boot nhưng quorum không có thêm replica | Replica do broker cluster quản lý | Quan sát membership/leader trên broker |
| Priority không có tác dụng ở quorum/stream | Tính năng không được hỗ trợ | Dùng classic priority queue hoặc thiết kế queue riêng theo priority |
| DQT thay đổi và tạo sai loại queue | Client không set `x-queue-type` | Khai báo explicit type và kiểm tra vhost DQT |
| User policy chỉnh TTL nhưng không tác dụng | Client x-argument đã khai báo cùng key | Đưa config về một nguồn duy nhất, kiểm tra precedence |
| `RabbitTemplate.convertAndSend` chạy nhưng listener không có message | Binding/routing key không khớp, queue bị lỗi declare | Kiểm tra exchange, binding, unroutable returns và confirms |

## 11. Thực hành kiểm chứng topology

### 11.1. Chuẩn bị

- RabbitMQ có management UI; nếu kiểm tra chịu lỗi cần cluster nhiều node.
- Spring Boot với `spring-boot-starter-amqp` và `RabbitAdmin` hoạt động.
- Nếu thử native stream, thêm dependency `spring-rabbit-stream` tương thích và cấu hình stream plugin/Environment.
- Các tên queue `shop.*` chưa bị khai báo trước với arguments khác hoặc đã được kiểm tra nhất quán.
- Môi trường test riêng vì một số bài thực hành cố tình tạo lỗi declare.

### 11.2. Kịch bản từng bước

**Bước 1 — Khởi chạy topology:** chạy cấu hình `ShopRabbitTopology` ở mục 4. Trong UI, kiểm tra `shop.notification.classic` là classic, `shop.payment.quorum` là quorum, `shop.audit.stream` là stream. Kiểm tra durable, arguments và binding tới `shop.events`.

**Bước 2 — Test routing:** dùng `RabbitTemplate.convertAndSend` gửi ba message với routing key `notification.email`, `payment.authorized`, `audit.order-created`. Quan sát đúng queue nhận. Một routing key không khớp binding có thể không đi vào queue nào; xem returned messages/mandatory và publisher confirms khi cần xác minh delivery.

**Bước 3 — Test classic TTL:** tạm dừng consumer thông báo, publish message và chờ TTL 60 giây. Quan sát message có thể tới `shop.notification.dlq` qua DLX nếu routing đúng. Xác minh chính sách overflow khi đẩy backlog gần giới hạn.

**Bước 4 — Test quorum failure:** nhận một payment event rồi giả lập lỗi; triển khai retry có giới hạn, quan sát redelivery và DLQ. Nếu dùng RabbitMQ 4.3+, kiểm tra riêng hành vi `basic.reject` và `basic.nack` đối với delivery limit; không suy từ tài liệu 4.2.

**Bước 5 — Test stream replay:** publish nhiều audit events, sau đó tạo consumer mới bắt đầu từ `first` và xác nhận đọc được dữ liệu đã ghi. Consumer thứ hai cũng có thể đọc lại; ack của consumer đầu không xóa event khỏi stream. Quan sát retention theo tuổi/dung lượng.

**Bước 6 — Test type mismatch:** trên môi trường test, cố tình redeclare `shop.notification.classic` với `.quorum()` cùng tên. Đọc lỗi `PRECONDITION_FAILED`, xác định nguyên nhân. Khôi phục khai báo cũ, sau đó thử migration theo tên mới `shop.notification.v2.quorum`.

**Bước 7 — Test policy precedence:** định cấu hình TTL hoặc retention qua user policy trên một queue không có x-argument cạnh tranh; quan sát tác dụng. So sánh với queue có hardcoded x-argument cùng key.

### 11.3. Tiêu chí đạt

- Giải thích được tại sao một queue có `x-queue-type=stream` và một queue có `x-queue-type=quorum` dù cùng bind đến `shop.events`.
- Nêu đúng vì sao `.stream().ttl(...)` không phải retention, `.quorum().maxPriority(...)` không phải priority queue và `.durable(...)` không đồng nghĩa replica.
- Nhận diện được khi nào `RabbitAdmin` thực sự gửi khai báo lên broker và lý do stream-only app có thể cần `StreamAdmin`.
- Biết kiểm tra arguments trong management UI, cùng chiến lược xử lý khi queue đã tồn tại nhưng khác type.
- Phân biệt ack, publisher confirms, DLX, retry, delivery limit và retention; không xem một cấu hình đơn lẻ là bảo đảm exactly-once.

## 12. Câu hỏi tự kiểm tra

1. **Một nghiệp vụ phải replay sự kiện của 5 ngày trước cho hệ thống phân tích mới. Chọn loại nào?** Stream với retention đủ dài; đọc theo offset/timestamp.
2. **Queue chứa lệnh thanh toán cần replica qua broker nodes, retry và DLQ. Chọn loại nào?** Quorum, kèm confirms, manual ack/idempotency, retry/DLX và broker cluster phù hợp.
3. **Khi nào classic là lựa chọn tự nhiên?** Khi cần mô hình queue truyền thống, các tính năng như priority hoặc queue tạm và chấp nhận đặc tính không nhân bản của RabbitMQ 4.x.
4. **Gọi `QueueBuilder.durable("q").quorum().build()` có lập tức tạo queue trên broker không?** Chưa. Nó tạo Bean `Queue`; admin/provisioner phải thực hiện khai báo.
5. **Đổi tên method Bean hoặc đổi `x-queue-type` của queue đang tồn tại có chuyển classic thành quorum không?** Không. Loại queue là immutable, cần kế hoạch migration/tên mới.
6. **Vì sao dùng `x-message-ttl` cho stream là sai hướng?** Stream giữ dữ liệu theo retention như `x-max-age`, `x-max-length-bytes`, không theo message TTL của classic/quorum.
7. **`x-delivery-limit` có áp dụng giống nhau với `basic.nack` trên mọi phiên bản RabbitMQ không?** Không; RabbitMQ 4.3 thay đổi delivery-count semantics.
8. **Đã cấu hình `deadLetterExchange(...)` thì quorum mặc nhiên có at-least-once dead-lettering chưa?** Chưa; cần thêm điều kiện về dead-letter strategy, overflow, topology và broker.
9. **Tại sao thay user policy không làm queue đổi TTL?** Có thể client đã hardcode `x-message-ttl` cùng key, được ưu tiên hơn user policy.
10. **RabbitTemplate publish vào exchange, queue type được quyết định ở đâu?** Khi khai báo queue/broker DQT, không do routing key hay RabbitTemplate tự chọn.
11. **Dùng native stream consumer có thể bỏ qua cấu hình offset không?** Có thể, nhưng phải hiểu vị trí mặc định và nguy cơ bỏ qua backlog; yêu cầu replay phải đặt rõ offset.
12. **Quorum queue đặt durable true và chạy trên một broker node có chịu được lỗi node không?** Không. High availability đòi hỏi cluster đủ member/đa số và cấu hình replica phù hợp.

## 13. Ghi nhớ

- **Classic** phù hợp mô hình queue truyền thống, hỗ trợ priority/TTL/queue tạm; trong RabbitMQ 4.x là **không nhân bản**.
- **Quorum** phù hợp lệnh nghiệp vụ quan trọng và replicated work queues; cần thiết kế retry, DLQ, publisher confirms, acknowledgements và idempotency cùng nhau.
- **Stream** phù hợp nhật ký sự kiện, nhiều consumer và replay; cấu hình `x-max-age`/`x-max-length-bytes` thay cho queue TTL và DLX kiểu truyền thống.
- `QueueBuilder` tạo **định nghĩa**, còn `RabbitAdmin`, `StreamAdmin` hoặc IaC/provisioner mới tạo tài nguyên trên broker.
- `x-queue-type` là **immutable**; không đổi classic thành quorum/stream bằng cách redeclare tên cũ.
- Dùng **policy** để quản lý nhiều tham số vận hành thay đổi thường xuyên và tránh x-arguments đóng cứng che khuất user policy.
- Luôn đối chiếu phiên bản RabbitMQ/Spring AMQP, nhất là **delivery limit RabbitMQ 4.3+** và các tính năng native stream client.

## Tài liệu tham khảo

- [Spring AMQP — QueueBuilder API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/core/QueueBuilder.html): `quorum()`, `stream()`, `withArgument(...)`, TTL, DLX, delivery limit.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `QueueBuilder.stream()`, `RabbitAdmin`, `StreamAdmin`, `RabbitStreamTemplate` và stream listener.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, declaration và listener container.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): đặc tính classic queues và giới hạn nhân bản.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, delivery limit, dead lettering, poison messages và thay đổi RabbitMQ 4.3.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): queue arguments, retention, offset và feature matrix.
- [RabbitMQ — Queue and Policy Configuration](https://www.rabbitmq.com/docs/queues): `x-queue-type`, policy precedence và khai báo tham số.
- [RabbitMQ — Default Queue Type / Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): DQT và cấu hình vhost.
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength): overflow, drop-head và reject-publish.
