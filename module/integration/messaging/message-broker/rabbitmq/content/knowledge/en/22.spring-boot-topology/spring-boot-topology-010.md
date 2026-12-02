# Xử lý xung đột khai báo và phân quyền configure

Một ứng dụng **Spring Boot** có thể đăng nhập RabbitMQ thành công nhưng vẫn không gửi hoặc nhận được thông điệp. Hai nguyên nhân đặc biệt thường gặp là **xung đột khi khai báo topology** và **thiếu quyền cấu hình tài nguyên**:

- Broker đã có queue `orders.created` với `durable=true`, nhưng bản triển khai mới khai báo cùng tên với `durable=false`. RabbitMQ trả về `406 PRECONDITION_FAILED` và đóng **channel** chứa lệnh khai báo.
- Ứng dụng đăng nhập bằng một tài khoản chỉ được `read` từ queue, nhưng `RabbitAdmin` cố khai báo queue/exchange/binding. Broker trả về `403 ACCESS_REFUSED` cho lệnh thiếu quyền và đóng **channel** liên quan.

Đây là hai lỗi khác nhau. Xung đột cần **thống nhất mô tả tài nguyên**, còn thiếu quyền cần **điều chỉnh trách nhiệm provisioning hoặc quyền của tài khoản**. Tự xóa queue, retry vô hạn hay bật chế độ bỏ qua tất cả ngoại lệ có thể làm hệ thống không nhận thông điệp mà không dễ phát hiện.

Bài thuộc chương **Spring Boot và topology** của module RabbitMQ. Kiến thức áp dụng cho hệ thống nhắn tin bất đồng bộ sử dụng exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, retry và DLQ qua **Spring AMQP / AMQP 0-9-1** với `spring-boot-starter-rabbitmq`.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Mô tả thời điểm `RabbitAdmin` khai báo exchange, queue và binding, kể cả khi ứng dụng khởi động và kết nối lại.
2. Nhận diện `PRECONDITION_FAILED - inequivalent arg`, `ACCESS_REFUSED` và `NOT_FOUND` từ log, xác định lệnh AMQP bị lỗi.
3. Phân biệt thuộc tính khai báo bất biến, optional queue arguments và những tham số có thể đổi qua policy.
4. Ánh xạ chính xác các quyền `configure`, `write` và `read` cho `exchange.declare`, `queue.declare`, `queue.bind`, publish và consume.
5. Tách **provisioning topology** khỏi tài khoản producer/consumer chỉ cần quyền runtime.
6. Kiểm soát `RabbitAdmin` bằng `spring.rabbitmq.dynamic`, `setIgnoreDeclarationExceptions`, `setShouldDeclare` và theo dõi `DeclarationExceptionEvent`.
7. Khắc phục xung đột an toàn qua thay đổi cấu hình, policy hoặc tạo tài nguyên phiên bản mới; kiểm tra lại sau khi sửa.

## 2. Topology của một ứng dụng Spring Boot được khai báo thế nào?

Trong Spring AMQP, bạn thường khai báo các bean `Exchange`, `Queue`, `Binding`. `RabbitAdmin` phát lệnh AMQP 0-9-1 tới broker để tạo những tài nguyên này trong **virtual host** được cấu hình trên connection.

```mermaid
flowchart LR
    B["Spring Boot ApplicationContext"] --> E["DirectExchange bean"]
    B --> Q["Queue bean"]
    B --> K["Binding bean"]
    E --> A["RabbitAdmin"]
    Q --> A
    K --> A
    A -->|"exchange.declare"| R["RabbitMQ vhost: orders-dev"]
    A -->|"queue.declare"| R
    A -->|"queue.bind"| R
    R --> C["@RabbitListener / RabbitTemplate"]
```

Theo cấu hình chuẩn Spring Boot:

- `spring.rabbitmq.dynamic=true` (mặc định) cho phép Boot tạo bean `AmqpAdmin`; triển khai RabbitMQ tương ứng là `RabbitAdmin`.
- Với `CachingConnectionFactory` dùng cache mode `CHANNEL`, auto-declaration qua `RabbitAdmin` diễn ra **khi connection đầu tiên được mở** (lazy), không nhất thiết ngay lúc tạo các bean.
- Các bean `Exchange`, `Queue`, `Binding` và tập `Declarables` được tìm trong `ApplicationContext`; admin có thể khai báo lại sau khi connection phục hồi.
- `@RabbitListener(queues = "orders.created")` lắng nghe tên queue, nhưng không có nghĩa là ứng dụng luôn có quyền tạo queue đó. Các kiểu annotation tự tạo topology khác như `queuesToDeclare` hoặc `bindings` có ngữ nghĩa riêng và cũng cần quyền tương ứng.

Ví dụ topology có thể chạy với tài khoản được cấp đủ quyền:

```java
package example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with("created");
    }
}
```

Ví dụ này tạo **durable direct exchange** `orders.events`, **durable queue** `orders.created` và binding có routing key `created`. Khi các tài nguyên đã có và **thuộc tính tương đương**, gọi declare lần nữa là hợp lệ; đây là tính chất cần thiết khi nhiều instance của cùng ứng dụng khởi động.

## 3. Xung đột khai báo: broker so sánh thuộc tính như thế nào?

Khi client gửi `queue.declare`, RabbitMQ:

1. Tạo queue nếu tên đó chưa tồn tại trong vhost và client có quyền.
2. Nếu queue đã tồn tại, kiểm tra những thuộc tính/arguments cần **tương đương** với khai báo mới.
3. Nếu tương đương, trả thành công mà không tạo queue khác.
4. Nếu không tương đương, trả `406 PRECONDITION_FAILED` với thông tin như `inequivalent arg 'durable'` hoặc `inequivalent arg 'x-message-ttl'` rồi đóng channel.

Exchange cũng có kiểm tra tương đương, ví dụ không thể khai báo cùng tên một lần là `direct`, lần sau thành `topic` mà coi đây là cùng một exchange.

| Thuộc tính | Ví dụ xung đột | Cách khắc phục |
|---|---|---|
| `durable` của queue | Trên broker `true`; code mới `false` | Sửa code khớp broker hoặc tạo queue mới có tên khác |
| `auto-delete` của queue | Broker `false`; code mới `true` | Làm rõ vòng đời mong muốn, thống nhất cấu hình |
| `exclusive` của queue | Hai connection tranh cùng một queue exclusive | Dùng queue phục vụ đúng vòng đời connection hoặc queue chung không exclusive |
| `x-queue-type` | Broker là `quorum`, code yêu cầu `classic` | Không thể đổi loại queue tại chỗ; thực hiện migration |
| `x-message-ttl` | Broker không có TTL, code thêm TTL cứng bằng x-argument | Xem xét policy hoặc migration cấu hình |
| `x-max-priority` | Số mức ưu tiên được khai báo khác nhau | Tạo queue mới nếu thay đổi bất biến là cần thiết |
| Exchange `type` | Broker `direct`, code `topic` | Đổi lại code hoặc tạo exchange phiên bản mới |
| Exchange `durable` / `auto-delete` | Hai service dùng cùng tên với cấu hình khác nhau | Thống nhất contract khai báo giữa các service |

**Lưu ý về queue type:** RabbitMQ phiên bản mới có **default queue type (DQT)** và có thể cấu hình nới lỏng kiểm tra tương đương riêng cho queue type. Không dựa vào ngoại lệ này để coi `classic`, `quorum` và `stream` có thể đổi qua lại. **Loại queue hiện hữu vẫn bất biến**. Quy trình thay đổi loại queue là tạo queue khác và chuyển dữ liệu/consumer có kiểm soát.

### Đọc thông báo lỗi đúng trọng tâm

Một lỗi thường gặp có dạng:

```text
Shutdown Signal: channel error
reply-code=406, reply-text=
PRECONDITION_FAILED - inequivalent arg 'durable'
for queue 'orders.created' in vhost 'orders-dev':
received 'false' but current is 'true'
class-id=50, method-id=10
```

Các giá trị trong ví dụ chỉ để minh họa. Thông báo thực tế sẽ chỉ ra **queue/exchange nào**, vhost, thuộc tính nào và giá trị broker đang có. Ưu tiên trích xuất những dữ kiện này trước khi thay đổi Spring config.

Đừng nhầm `406 PRECONDITION_FAILED` của khai báo topology với `406` do ACK trùng delivery tag hoặc các lỗi protocol khác: mã lỗi giống nhau nhưng **command, method-id và nội dung reply-text** khác nhau.

### Channel bị đóng ảnh hưởng gì?

Lỗi khai báo tương đương ở mức channel sẽ khiến broker đóng **channel gây lỗi**, chứ không mặc định đóng toàn bộ TCP connection. Các thao tác publish/consume trên channel đó không còn hợp lệ. Trong Spring, lỗi có thể được bọc qua `AmqpIOException`, `AmqpConnectException`, `AmqpException` hoặc các exception liên quan tới listener/container, tùy đường gọi. Hãy xem **nested cause / ShutdownSignalException / reply-text** để tìm mã AMQP thật.

Application có thể vẫn khởi động dù việc auto-declare thất bại ở một thời điểm, đặc biệt khi declaration được kích hoạt muộn. Chỉ thấy tiến trình Java còn sống hoặc health HTTP còn trả lời **không chứng minh topology đã đúng**.

## 4. Vì sao thay đổi TTL hoặc DLX dễ gây xung đột?

Các optional queue arguments có tiền tố `x-` thường được đặt trong code qua `QueueBuilder`:

```java
@Bean
Queue ordersQueue() {
    return QueueBuilder.durable("orders.created")
            .ttl(60_000)                     // x-message-ttl = 60000 ms
            .deadLetterExchange("orders.dlx") // x-dead-letter-exchange
            .build();
}
```

Nếu queue `orders.created` đã tồn tại mà **không có các x-arguments tương ứng**, việc thay đổi khai báo theo đoạn mã này có thể gặp `inequivalent arg`. Cùng tên queue không có nghĩa RabbitMQ tự thêm hay thay optional arguments.

Phân biệt hai nhóm:

| Nhóm | Ví dụ | Cách quản lý |
|---|---|---|
| Bất biến khi khai báo | `x-queue-type`, `x-max-priority` | Cần quyết định ngay khi tạo; đổi bằng migration |
| Hỗ trợ cập nhật động bằng policy | Message TTL, queue length limit, DLX trong các trường hợp hỗ trợ | Ưu tiên policy cho cấu hình vận hành thay đổi theo môi trường |

**Policy** của RabbitMQ giúp thay đổi cấu hình phù hợp cho nhiều queue mà không phải sửa x-arguments trong từng service. Đối với cùng một khóa cấu hình, thông thường **client-provided x-argument có độ ưu tiên cao hơn user policy**; operator policy có quy tắc ưu tiên/giới hạn riêng. Vì vậy nếu muốn quản lý TTL bằng policy, **đừng đồng thời hard-code `x-message-ttl` trong code** và kỳ vọng policy sẽ ghi đè nó.

Ví dụ thiết lập TTL qua policy trong vhost `orders-dev`, chạy từ shell của container RabbitMQ:

```bash
# Chạy các lệnh sau bên trong container RabbitMQ.
rabbitmqctl set_policy \
  -p orders-dev orders-ttl \
  '^orders[.]created$' \
  '{"message-ttl":60000}' \
  --apply-to queues

rabbitmqctl list_policies -p orders-dev
```

Ở đây `message-ttl` là **policy key**, khác `x-message-ttl` trong queue arguments. Nếu queue đã tồn tại mà một service trước đó khai báo TTL cứng, cần giải quyết nguồn cấu hình đó trước khi chuyển ownership sang policy.

> **Cẩn trọng với DLX:** Khi khai báo queue có `x-dead-letter-exchange`, ngoài quyền `configure` trên queue còn phải xét quyền `write` trên DLX và `read` trên queue theo kiểm tra quyền của RabbitMQ. Đừng chỉ cấp quyền read queue rồi thêm DLX trong Spring và kỳ vọng auto-declare thành công.

## 5. Phân quyền RabbitMQ: configure, write, read

RabbitMQ kiểm soát quyền theo **user + virtual host + tên tài nguyên**. Mỗi user có ba regex riêng: `configure`, `write`, `read`. Những regex này được áp dụng cho tên exchange/queue của lệnh AMQP tương ứng, chứ không phải cho tên lớp Java hoặc routing key.

| Lệnh AMQP | configure | write | read |
|---|---|---|---|
| `exchange.declare("orders.events")` | Trên exchange `orders.events` | — | — |
| `queue.declare("orders.created")` | Trên queue `orders.created` | — | — |
| `queue.bind(queue, exchange, "created")` | — | Trên **queue đích** `orders.created` | Trên **exchange nguồn** `orders.events` |
| `basic.publish(exchange, key, ...)` | — | Trên exchange được publish | — |
| `basic.consume(queue, ...)` | — | — | Trên queue được consume |
| `basic.get(queue)` | — | — | Trên queue |
| `queue.delete(queue)` | Trên queue | — | — |

Với queue có DLX/alternate exchange hoặc các thuộc tính đặc biệt, có thêm kiểm tra quyền theo đối tượng phụ thuộc. Bảng này trình bày các lệnh phổ biến nhất để xác định quyền tối thiểu.

**Một nhầm lẫn thường gặp:** với `queue.bind`, user cần **write trên queue đích và read trên exchange nguồn**; không phải write exchange và read queue như luồng publish/consume. Ngược lại, producer cần write exchange, consumer cần read queue.

### Passive declaration và các phiên bản RabbitMQ

Lệnh `queueDeclarePassive()` xác nhận queue có tồn tại, **không** tạo queue mới và không yêu cầu các thuộc tính cấu hình tương đương như active declare. Từ RabbitMQ **4.3.1**, passive declaration yêu cầu user có **ít nhất một quyền** trong `configure/write/read` đối với tài nguyên mục tiêu, trong khi active declaration cần `configure`. Phiên bản broker cũ hơn có thể có hành vi kiểm soát quyền khác; kiểm tra chính sách thực tế của phiên bản đang vận hành.

Do đó, kiểm tra thụ động và khai báo topology là hai hành vi khác nhau. **Không tự cấp thêm quyền configure cho consumer chỉ vì cần kiểm tra queue tồn tại.**

## 6. Tạo vhost và ba tài khoản có trách nhiệm rõ ràng

Giả sử RabbitMQ có vhost `orders-dev`, exchange `orders.events` và queue `orders.created`. Một mô hình quyền phù hợp là:

| Vai trò | configure regex | write regex | read regex |
|---|---|---|---|
| `orders_topology` (provisioner) | `^orders[.](events\|created)$` | `^orders[.]created$` | `^orders[.]events$` |
| `orders_publisher` (runtime) | `^$` | `^orders[.]events$` | `^$` |
| `orders_consumer` (runtime) | `^$` | `^$` | `^orders[.]created$` |

Quyền của provisioner đủ để khai báo exchange, queue và binding ở ví dụ phần 2. Với DLX/retry queue khác, phải bổ sung các tên tài nguyên và những quyền phụ thuộc tương ứng. Regex `^$` được dùng để không cho phép thao tác với tài nguyên có tên thông thường ở nhóm quyền đó.

Lệnh minh họa bên trong shell Linux của RabbitMQ (thay mật khẩu theo trình tự quản lý secret của môi trường):

```bash
# Chỉ thao tác trên broker thử nghiệm hoặc qua pipeline provisioning.
rabbitmqctl add_vhost orders-dev

# Lệnh hỏi password qua terminal tương tác.
rabbitmqctl add_user orders_topology
rabbitmqctl add_user orders_publisher
rabbitmqctl add_user orders_consumer

# Tham số sau username lần lượt là configure, write, read.
rabbitmqctl set_permissions -p orders-dev orders_topology \
  '^orders[.](events|created)$' '^orders[.]created$' '^orders[.]events$'

rabbitmqctl set_permissions -p orders-dev orders_publisher \
  '^$' '^orders[.]events$' '^$'

rabbitmqctl set_permissions -p orders-dev orders_consumer \
  '^$' '^$' '^orders[.]created$'

rabbitmqctl list_permissions -p orders-dev
rabbitmqctl list_user_permissions orders_consumer
```

Trong thực tế, dùng hệ thống provisioning như definitions import, HTTP API hoặc IaC và secret manager. **Không hard-code password vào CLI lịch sử shell, source code hay YAML trong repository.** Một tài khoản runtime không cần tag `administrator` và không nên có toàn quyền `.*` trên mọi tài nguyên chỉ để xử lý lỗi thiếu `configure`.

**Lưu ý:** quyền có thể được cache trên connection/channel ở một số tình huống. Sau khi thay `set_permissions`, tạo lại connection ứng dụng nếu vẫn nhận lỗi quyền cũ. Kiểm tra đúng vhost; hai queue cùng tên ở hai vhost là **hai tài nguyên khác nhau**.

## 7. Spring Boot: cấu hình connection và cách khai báo topology

Trong `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Cấu hình phát triển khi app **có nhiệm vụ khai báo topology**:

```yaml
# application-topology.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: orders-dev
    username: ${RABBITMQ_USERNAME:orders_topology}
    password: ${RABBITMQ_PASSWORD}
    dynamic: true
```

Với `dynamic=true`, auto-configured `AmqpAdmin` có thể khai báo các `Queue`, `Exchange`, `Binding` bean từ `ApplicationContext`. Nếu cả `orders_publisher` và `orders_consumer` đều dùng cùng Java configuration bean mà không tắt auto-declare, chúng sẽ cùng phát lệnh khai báo; cả hai tài khoản runtime ở mục 6 **không đủ quyền** để làm điều đó.

Cấu hình cho ứng dụng **runtime-only** khi đã provision topology bằng tài khoản riêng:

```yaml
# application-runtime.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: orders-dev
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: false
```

`spring.rabbitmq.dynamic=false` ngăn **Spring Boot tự tạo bean AmqpAdmin mặc định**; nó **không xóa** một bean `RabbitAdmin` tùy chỉnh mà chính ứng dụng khai báo. Nếu bạn vẫn tự tạo `RabbitAdmin` có auto-startup, nó có thể tiếp tục khai báo topology. Kiểm tra ApplicationContext để xác định có admin nào đang hoạt động.

Ví dụ publisher và consumer chỉ dùng topology đã provision:

```java
package example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderMessaging {
    private final RabbitTemplate rabbitTemplate;

    public OrderMessaging(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events", "created", "order-created:" + orderId);
    }

    @RabbitListener(queues = "orders.created")
    public void receive(String payload) {
        System.out.println("Received: " + payload);
        // Production: idempotent business handling + errors/retries.
    }
}
```

Ví dụ trên minh họa API dùng chung. Trong triển khai tách role, producer và consumer là những service/deployment riêng, mỗi service chỉ dùng các chức năng đúng quyền. Một **service chứa cả publish và consume** cần tổng hợp quyền `write exchange` và `read queue` cho account của nó.

Khi không tự declare topology, trước khi bật listener cần chắc chắn queue đã tồn tại; nếu chưa, listener container có thể retry hoặc báo thiếu queue. `dynamic=false` không tự tạo queue và cũng không ngăn mọi loại declaration xuất phát từ custom code/annotations khác.

## 8. Xử lý xung đột: quy trình an toàn từng bước

Khi nhận `PRECONDITION_FAILED`, **không xóa queue ngay**. Queue có thể chứa dữ liệu chưa xử lý, trong khi consumer khác đang dùng và có lịch sử ACK/offset, DLQ hoặc chính sách retention.

Quy trình đề xuất:

1. **Lấy đúng lỗi gốc**: reply code, reply text, tên tài nguyên, vhost, thuộc tính xung đột và command đang chạy.
2. **Đọc broker state**: query exchange/queue arguments, durable, type, auto-delete và các policy thực tế, kiểm tra queue depth/consumer count.
3. **So sánh desired topology** ở Spring bean, `@RabbitListener(bindings = ...)`, provisioning definitions và các phiên bản ứng dụng đang chạy.
4. **Xác định nguồn cấu hình có thẩm quyền**: code, broker policy hay provisioning pipeline; tránh hai service cùng quản lý một queue bằng hai contract khác nhau.
5. **Chọn phương án**: sửa code cho khớp topology hiện có; chuyển tham số có thể đổi động sang policy; hoặc tạo queue/exchange phiên bản mới để migration.
6. **Thử trong môi trường riêng**: kiểm tra declare, publish/consume, DLX và độ bền trước khi rollout.
7. **Deploy và kiểm chứng lại**: xác nhận broker không còn lỗi 406, container listener hoạt động, binding đúng, không có message chưa xử lý bị bỏ.

### Tình huống A: code sai, broker đã đúng

Broker có `orders.created` là durable queue. Một service mới vô tình khai báo `QueueBuilder.nonDurable("orders.created")`. Sửa lại thành:

```java
@Bean
Queue ordersQueue() {
    return QueueBuilder.durable("orders.created").build();
}
```

Giữ queue và dữ liệu; rollout phiên bản code thống nhất. Không cần xóa queue.

### Tình huống B: cần thay TTL của queue

Queue đang chạy, không có `x-message-ttl` cứng và policy có thể áp dụng. Chuyển TTL vận hành sang policy `message-ttl` như phần 4, đồng thời bỏ argument TTL hard-coded trong bean để tránh hai nguồn cấu hình. Kiểm tra việc thay TTL ảnh hưởng đến thông điệp cũ: message hết hạn có thể bị xóa hoặc dead-letter theo cấu hình, vì vậy đánh giá tác động nghiệp vụ trước khi áp dụng.

### Tình huống C: thay classic sang quorum

Không thể cập nhật `x-queue-type` của queue hiện tại bằng cách redeclare. Một migration khả thi:

1. Tạo queue mới `orders.created.v2` là quorum bằng provisioning, giữ queue cũ.
2. Tạo binding route phù hợp, xác định thời điểm chuyển producer/consumer để tránh mất/nhân bản message.
3. Cho consumer drain backlog cũ hoặc thực hiện chuyển dữ liệu có đối soát.
4. Kiểm tra idempotency và xác nhận luồng mới hoạt động ổn định.
5. Chỉ ngừng sử dụng/xóa tài nguyên cũ **sau khi đã kiểm kê dữ liệu và có phê duyệt vận hành**.

Quá trình chuyển đổi có thể yêu cầu dual-publish hoặc chuyển routing theo giai đoạn; cụ thể tùy SLA, producer confirms, DLX và yêu cầu thứ tự nghiệp vụ. Không coi đổi tên queue là phép thay loại queue tự động.

### Tình huống D: hai service cùng khai báo một tên khác thuộc tính

Service A dùng `orders.created` `durable=true`, Service B dùng `durable=false`. Hai cấu hình này không tương thích dù cả hai đều có quyền `configure`. Cách lâu dài là có **một topology contract được version hóa** và một chủ sở hữu provisioning rõ ràng. Mỗi service runtime chỉ dùng resource theo contract, không tạo lại theo định nghĩa riêng.

## 9. RabbitAdmin: kiểm soát lỗi khai báo thay vì bỏ qua tùy tiện

Mặc định, `RabbitAdmin` **dừng chuỗi khai báo** khi gặp một declaration exception. Điều này có thể khiến các exchange/queue/binding nằm sau không được tạo và listener chờ queue thiếu.

Spring AMQP cho phép cấu hình:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RabbitAdminConfiguration {
    @Bean
    RabbitAdmin rabbitAdmin(ConnectionFactory connectionFactory) {
        RabbitAdmin admin = new RabbitAdmin(connectionFactory);

        // Mặc định false: lỗi khai báo phải được điều tra.
        admin.setIgnoreDeclarationExceptions(false);
        return admin;
    }
}
```

Nếu đặt `admin.setIgnoreDeclarationExceptions(true)`, admin **log lỗi và tiếp tục khai báo những phần tử khác**. Chế độ này có thể hữu ích với một số thành phần tùy chọn, nhưng không biến khai báo sai thành thành công; tài nguyên gặp lỗi vẫn không được sửa. Với queue bắt buộc cho đơn hàng, nên giữ `false` và dừng rollout/alert khi topology không tương thích.

Ngoài thiết lập global, một số `Declarable` (queue/exchange/binding) cho phép `setIgnoreDeclarationExceptions(true)` **cho đúng phần tử đó**. Đây cũng chỉ là cơ chế bỏ qua lỗi khi khai báo, không phải cách vượt kiểm tra tương đương của RabbitMQ.

### Theo dõi sự kiện DeclarationExceptionEvent

Spring AMQP phát `DeclarationExceptionEvent` khi có lỗi khai báo. Ứng dụng có thể log tên resource và nguyên nhân:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Declarable;
import org.springframework.amqp.rabbit.core.DeclarationExceptionEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class TopologyDeclarationObserver {
    private static final Logger log =
            LoggerFactory.getLogger(TopologyDeclarationObserver.class);

    @EventListener
    public void onDeclarationFailure(DeclarationExceptionEvent event) {
        Declarable element = event.getDeclarable(); // có thể null
        log.error("RabbitMQ topology declaration failed, element={}",
                element, event.getThrowable());
        // Production: gửi metric/alert, đánh dấu unhealthy nếu critical.
    }
}
```

Nhật ký cần giữ root cause: `inequivalent arg` hay `ACCESS_REFUSED`, tên tài nguyên, vhost và giai đoạn auto-declare. Không log mật khẩu hoặc toàn bộ URI chứa credentials.

### Không nên coi ignore-declaration-exceptions là fix

| Cách làm | Hậu quả |
|---|---|
| `ignoreDeclarationExceptions=true` trên admin khi queue critical sai | App có thể tiếp tục, queue/binding chưa đúng; dữ liệu không đi theo route mong muốn |
| Xóa queue để khai báo lại | Nguy cơ mất mọi message đang nằm trong queue và ảnh hưởng consumer khác |
| Cho runtime user quyền `.*` để hết `ACCESS_REFUSED` | Mở rộng quyền vượt yêu cầu nghiệp vụ |
| Retry liên tục cùng khai báo xung đột | Broker tiếp tục đóng channel, tăng log và độ trễ |
| Đồng bộ contract, dùng policy hoặc versioned migration | Kiểm soát được sự thay đổi và bảo toàn dữ liệu |

## 10. Nhiều RabbitAdmin: tránh một bean được khai báo trên mọi broker

Một ứng dụng có thể kết nối nhiều broker hoặc vhost, hoặc có admin riêng cho provisioning. Theo mặc định, các `RabbitAdmin` có thể xử lý các `Declarable` trong cùng context, khiến cùng một queue được khai báo trên broker/vhost không mong muốn.

Cách kiểm soát:

- `RabbitAdmin#setExplicitDeclarationsOnly(true)`: admin chỉ xử lý những đối tượng được chỉ định rõ thuộc admin đó.
- `Declarable#setAdminsThatShouldDeclare(...)`: gắn queue/exchange/binding với admin được chọn.
- `Declarable#setShouldDeclare(false)`: giữ bean phục vụ tham chiếu trong context nhưng **không** tự khai báo từ `RabbitAdmin`.
- `RabbitAdmin#setAutoStartup(false)`: không tự động khai báo trên lần mở connection; có thể khai báo thủ công theo lifecycle riêng.

Ví dụ khi đã provision queue bên ngoài nhưng vẫn muốn inject bean tên queue:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RuntimeQueueReference {
    @Bean
    Queue ordersQueueReference() {
        Queue queue = new Queue("orders.created", true);
        queue.setShouldDeclare(false);
        return queue;
    }
}
```

Lưu ý: nếu cùng context còn `DirectExchange` và `Binding` beans, chúng cũng có thể được admin tự khai báo **trừ khi** được cấu hình tương tự hoặc không đăng ký ở runtime. Quyền runtime-only nên đi cùng cách quản lý topology rõ ràng. Khi có nhiều admin, xác định admin nào nối tới vhost nào và resource nào được phép khai báo.

## 11. Chẩn đoán theo lỗi gốc: 403, 404 hay 406?

Ba thông báo sau thường xuất hiện trong log Spring AMQP nhưng cần hành động khác nhau:

| Lỗi AMQP | Ví dụ | Diễn giải | Bước đầu tiên |
|---|---|---|---|
| `403 ACCESS_REFUSED` | `access to queue 'orders.created' refused for user ...` | Thiếu quyền với thao tác hiện tại hoặc vhost | Xem username, vhost và lệnh AMQP; tra permissions |
| `404 NOT_FOUND` | `no queue 'orders.created' in vhost 'orders-dev'` | Tài nguyên không tồn tại (hoặc sai vhost) | Kiểm tra tên, vhost và provisioning |
| `406 PRECONDITION_FAILED` | `inequivalent arg 'durable' ...` | Tên resource có rồi nhưng thuộc tính/argument không khớp | So sánh broker state với Spring topology |

Đối với `403`, cần biết lệnh là `queue.declare`, `queue.bind` hay `basic.consume`. User có quyền consume có thể vẫn thiếu quyền bind hoặc declare. Với `404`, đừng cấp configure như phản xạ đầu tiên: nếu service chỉ consume, queue phải được tạo từ hệ thống provisioning đúng vhost. Với `406`, tăng quyền cũng không giải quyết khác biệt thuộc tính.

### Lệnh kiểm tra ngay trên broker

Ví dụ chạy trên node/container RabbitMQ với quyền vận hành:

```bash
rabbitmqctl list_vhosts
rabbitmqctl list_user_permissions orders_consumer
rabbitmqctl list_permissions -p orders-dev

rabbitmqctl list_queues -p orders-dev \
  name type durable auto_delete arguments messages consumers

rabbitmqctl list_exchanges -p orders-dev \
  name type durable auto_delete arguments

rabbitmqctl list_bindings -p orders-dev \
  source_name destination_name routing_key

rabbitmqctl list_policies -p orders-dev
```

Kiểm tra thêm RabbitMQ Management ở đúng vhost; không nhầm **policies** với x-arguments do client khai báo. Trong RabbitMQ Management, queue còn hiển thị loại queue, current arguments, effective policy và số message. Các option/field của CLI có thể thay đổi theo phiên bản; dùng `rabbitmqctl list_queues --help` nếu broker của bạn không hỗ trợ một cột.

### Thứ tự điều tra hữu ích

```mermaid
flowchart TD
    S["Spring log: declare/consume lỗi"] --> C{"Mã lỗi broker?"}
    C -->|"403 ACCESS_REFUSED"| P["Kiểm tra user/vhost/regex và lệnh"]
    C -->|"404 NOT_FOUND"| N["Kiểm tra resource tồn tại, vhost, provisioning"]
    C -->|"406 PRECONDITION_FAILED"| M["So sánh durable/type/arguments"]
    C -->|"Mã khác"| O["Đọc reply-text, root cause, network/connection"]
    P --> V["Sửa đúng quyền hoặc tách runtime/provisioner"]
    N --> V2["Provision đúng topology"]
    M --> V3["Sửa contract, policy hoặc migration"]
    V --> R["Redeploy + kiểm tra routing, consumer, dữ liệu"]
    V2 --> R
    V3 --> R
```

## 12. Thực hành: cố ý tạo xung đột trên môi trường demo

Thực hành nên chạy trong broker **thử nghiệm riêng**, không dùng queue nghiệp vụ đang có dữ liệu.

### Bước 1: tạo broker và vhost

```bash
docker run -d --name rabbitmq-declaration-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management

docker exec rabbitmq-declaration-lab rabbitmqctl add_vhost orders-dev
docker exec -it rabbitmq-declaration-lab rabbitmqctl add_user orders_topology
docker exec rabbitmq-declaration-lab rabbitmqctl set_permissions \
  -p orders-dev orders_topology \
  '^orders[.](events|created)$' \
  '^orders[.]created$' '^orders[.]events$'
```

Các cổng mặc định: AMQP 5672, Management 15672. Chạy lệnh trên môi trường Docker có cổng chưa bị chương trình khác chiếm; `add_user` sẽ yêu cầu mật khẩu và cần gõ tương tác.

### Bước 2: khai báo topology chuẩn

Tạo Spring Boot project với starter RabbitMQ, bean `OrdersTopology` ở mục 2 và cấu hình `application-topology.yml` ở mục 7. Cấp password của user `orders_topology` qua `RABBITMQ_PASSWORD` rồi chạy ứng dụng đến khi mở kết nối RabbitMQ.

Kiểm tra trong Management vhost `orders-dev`: `orders.events` là direct exchange durable, `orders.created` là durable queue, binding có key `created`.

### Bước 3: gây lỗi 406 và quan sát

Chỉ trong nhánh demo, sửa bean:

```java
@Bean
Queue ordersQueue() {
    // SAI CÓ CHỦ ĐÍCH: broker đã tạo durable=true.
    return QueueBuilder.nonDurable("orders.created").build();
}
```

Khởi động phiên bản này và tìm trong log `PRECONDITION_FAILED - inequivalent arg 'durable'`. Xem RabbitMQ Management: queue hiện hữu vẫn có `durable=true`. Sau đó **trả code về `QueueBuilder.durable(...)`** và xác nhận khai báo thành công.

### Bước 4: gây lỗi 403 do thiếu configure

Tạo thêm user consumer chỉ có quyền read:

```bash
docker exec -it rabbitmq-declaration-lab rabbitmqctl add_user orders_consumer
docker exec rabbitmq-declaration-lab rabbitmqctl set_permissions \
  -p orders-dev orders_consumer '^$' '^$' '^orders[.]created$'
```

Đổi Spring credentials sang `orders_consumer` nhưng **giữ `dynamic=true` và bean topology**. Trên lần auto-declare, bạn sẽ gặp lỗi quyền cho thao tác declare/bind thay vì 406 do mismatch. Quan sát xem lỗi là trên exchange, queue hay binding.

Sửa hợp lý: provisioning đã hoàn thành ở bước 2, nên dùng `dynamic=false`, bỏ custom `RabbitAdmin` có auto-declare, giữ runtime listener `@RabbitListener(queues = "orders.created")`. Khi đó tài khoản chỉ có `read` queue có thể consume, với điều kiện queue và binding đã có và broker/client hỗ trợ đúng kiểm tra quyền cho các lệnh thụ động.

### Bước 5: xác nhận message được route và tiêu thụ

Dùng một publisher có quyền `write` trên `orders.events` gửi thông điệp với routing key `created`. Consumer nhận được thông điệp từ `orders.created`; kiểm tra RabbitMQ Management giảm số `Ready/Unacked` khi xử lý/ACK hoàn tất.

**Kết quả mong đợi của bài lab:** bạn phân biệt được hai mẫu lỗi qua reply code và nguyên nhân, sửa bằng **khớp topology contract** và **phân tách quyền runtime/provisioning**. Sau đó dừng/xóa broker thử nghiệm theo quy trình riêng để không ảnh hưởng ứng dụng đang dùng môi trường local khác.

## 13. Các tình huống nâng cao trong production

### Nhiều phiên bản ứng dụng cùng tồn tại

Khi rolling deployment, bản cũ và bản mới có thể khởi động đồng thời. Nếu chúng khai báo **cùng tên queue với arguments khác nhau**, bản nào khởi động trước không giải quyết xung đột cho bản còn lại; instance còn lại sẽ nhận `406`. Cần đảm bảo schema topology tương thích qua rollout hoặc chuyển queue/exchange sang tên phiên bản mới với kế hoạch cutover.

### Thay đổi quyền khi connection đã mở

Một user có thể được cấp thêm quyền nhưng channel hiện hữu vẫn hiển thị kết quả access control được cache. Sau khi chỉnh quyền, hãy reconnect để xác nhận hiệu lực và kiểm tra container có thực sự tái đăng ký. Với môi trường dùng credentials rotation, đảm bảo khả năng kết nối mới trước khi đóng connection cũ.

### DLX, retry và quorum queue

Khi queue có DLX, retry TTL, delivery limit hoặc loại quorum, xung đột có thể nằm ở **arguments của queue chính, retry queue, DLQ hoặc exchange DLX**. Phải kiểm kê **cả chuỗi topology**. Các thay đổi chính sách retry có thể dẫn đến việc một số message được dead-letter sớm hơn; không chỉnh hoặc xóa queue chỉ để hết cảnh báo mà chưa đánh giá ảnh hưởng đến message đang xử lý.

### Quyền đối với default exchange

RabbitMQ ánh xạ tên exchange mặc định rỗng (`""`) thành `amq.default` khi kiểm tra ACL. Producer publish trực tiếp bằng default exchange có thể cần `write` cho `amq.default`; quyền `write` chỉ trên `orders.events` không đủ cho thao tác publish qua default exchange.

### Readiness không thể chỉ nhìn connection

Một connection AMQP mở được nhưng binding không tồn tại vẫn có thể khiến producer publish thành công về mặt giao thức và message không được route. Khi triển khai critical flow, kết hợp quan sát declaration events, kiểm tra consumer count, publish với `mandatory` + returns/publisher confirms và kiểm thử routing end-to-end. Publisher confirms **không tự bảo đảm** message đã vào đúng queue.

## 14. Bảng xử lý lỗi nhanh

| Dấu hiệu | Nguyên nhân ưu tiên kiểm tra | Cách sửa đúng |
|---|---|---|
| `inequivalent arg 'durable'` | Khác durable flag của queue | Sửa code cho khớp; không xóa queue có dữ liệu |
| `inequivalent arg 'x-queue-type'` | Khác loại queue | Migration sang queue mới, không chuyển loại in-place |
| `inequivalent arg 'x-message-ttl'` | Code và broker có TTL arguments không tương đương | Dùng policy nếu phù hợp; bỏ hardcoded conflicting argument |
| `inequivalent arg 'type'` với exchange | Exchange name đã có nhưng type khác | Thống nhất exchange type hoặc versioning |
| `ACCESS_REFUSED` tại `queue.declare` | User thiếu `configure` trên queue | Tách provisioning hoặc cấp configure đúng scope |
| `ACCESS_REFUSED` tại `queue.bind` | Thiếu `write` queue hoặc `read` exchange nguồn | Cấp quyền binding đúng resource |
| `ACCESS_REFUSED` tại `basic.consume` | Thiếu `read` queue | Sửa ACL vhost/resource |
| `NOT_FOUND` tại `basic.consume` | Queue chưa có hoặc sai vhost | Provision trước, kiểm tra tên/vhost |
| App không báo lỗi nhưng consumer không có | `RabbitAdmin` bị tắt/ignore exception; queue thiếu | Kiểm tra declaration events, bean, health, broker state |
| Một instance chạy, instance khác lỗi 406 | Hai bản triển khai có topology contract khác nhau | Đồng bộ version/config, sửa rollout |
| Đổi quyền rồi vẫn thấy 403 | Wrong vhost/regex, connection cache quyền | Kiểm tra quyền thực tế, reconnect có kiểm soát |
| Không thấy DLX hoạt động sau đổi config | DLX chưa được khai báo/binding thiếu, quyền hoặc arguments/policy sai | Kiểm tra toàn bộ retry/DLX topology và effective policy |

## 15. Câu hỏi tự kiểm tra

1. Vì sao khai báo lại một queue đã tồn tại là hợp lệ khi thuộc tính tương đương, nhưng có thể trả `406 PRECONDITION_FAILED` khi thay `durable`?
2. Nếu broker có quorum queue và code khai báo classic cùng tên, tăng quyền configure có giải quyết không?
3. `queue.bind("orders.created", "orders.events", "created")` yêu cầu quyền nào trên queue và exchange?
4. Vì sao user chỉ có `read` queue có thể bị `ACCESS_REFUSED` khi Spring Boot khởi động?
5. Sự khác nhau giữa `spring.rabbitmq.dynamic=false` và `RabbitAdmin#setIgnoreDeclarationExceptions(true)` là gì?
6. Nếu admin có `ignoreDeclarationExceptions=true` và queue bắt buộc không được khai báo, hệ thống có tự an toàn không?
7. Tại sao nên quản lý TTL bằng policy, và vì sao hardcoded `x-message-ttl` có thể ngăn user policy ghi đè?
8. Cần làm gì nếu phải chuyển `orders.created` từ classic sang quorum mà vẫn bảo toàn message đang chờ?
9. Có thể có một queue `orders.created` ở vhost `orders-dev` và một queue cùng tên ở `orders-prod` không?
10. Khi log chỉ thấy `AmqpException`, thông tin nào trong root cause giúp phân biệt 403, 404 và 406?

**Gợi ý đáp án:** (1) RabbitMQ kiểm tra thuộc tính tương đương của tài nguyên hiện có; (2) không, queue type bất biến; (3) write trên queue đích và read trên exchange nguồn; (4) Spring `RabbitAdmin` đang auto-declare cần configure; (5) một bên không tạo admin mặc định, một bên vẫn khai báo nhưng bỏ qua lỗi; (6) không, phải kiểm tra hiệu lực topology; (7) policy linh hoạt hơn nhưng x-argument từ client thường ưu tiên hơn; (8) versioned migration, drain/backfill và cutover; (9) có, hai vhost tách biệt; (10) reply-code, reply-text, command, tên resource và vhost.

## 16. Ghi nhớ

- **`406 PRECONDITION_FAILED`** là lỗi thuộc tính khai báo không tương đương; **`403 ACCESS_REFUSED`** là lỗi quyền; **`404 NOT_FOUND`** là lỗi tài nguyên không tồn tại. Đọc root cause trước khi sửa.
- `configure` cần cho khai báo exchange/queue; `queue.bind` cần **write queue** và **read exchange**; publish cần write exchange, consume cần read queue.
- `RabbitAdmin` có thể tự khai báo các bean topology ở lần mở connection; `spring.rabbitmq.dynamic=false` tắt AmqpAdmin mặc định của Boot, nhưng không tắt admin tùy chỉnh.
- `ignoreDeclarationExceptions` giúp tiếp tục khai báo phần tử sau khi có lỗi, **không sửa được xung đột hay cấp lại quyền**.
- Dùng **một topology contract nhất quán**, policy cho các tham số cập nhật động và migration có kiểm soát cho thay đổi bất biến.
- Tách **provisioning** và **runtime** để producer/consumer chỉ có quyền tối thiểu; kiểm chứng kết quả trên broker và qua publish/consume end-to-end.

## Tài liệu tham khảo

- [RabbitMQ — Queues: Declaration and Property Equivalence](https://www.rabbitmq.com/docs/queues): thuộc tính tương đương, `PRECONDITION_FAILED`, x-arguments, chính sách và queue type.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): bảng quyền `configure/write/read` theo từng lệnh AMQP 0-9-1, bao gồm `queue.bind` và passive declaration.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): vhost, default queue type và phạm vi tài nguyên.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user policies, operator policies và cấu hình động.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables`, `ignoreDeclarationExceptions`, conditional declaration và `DeclarationExceptionEvent`.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): starter AMQP 0-9-1, Spring Boot auto-configuration và broker topology.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.dynamic` cùng các connection properties.
- [Spring AMQP — Resilience](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): listener recovery và automatic declaration khi connection phục hồi.
