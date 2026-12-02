# Queue có tên cố định và queue do broker sinh tên trong RabbitMQ

## 1. Mục tiêu của bài học

Khi dùng RabbitMQ, người phát message gửi đến **exchange** với **routing key**; exchange dùng **binding** để xác định queue nhận message. Queue vừa là địa chỉ để consumer đăng ký, vừa có vòng đời, quyền truy cập và đặc tính lưu trữ riêng. Một quyết định dễ bị xem nhẹ là: **tên queue do ứng dụng xác định từ trước hay được RabbitMQ sinh khi khai báo?**

Ví dụ, `orders.commands` có thể là queue ổn định mà mọi instance của Order Worker cùng đọc. Ngược lại, một dashboard cần nhận sự kiện chỉ trong thời gian một phiên đăng nhập có thể tạo queue tạm với tên do RabbitMQ sinh, chẳng hạn `amq.gen-...`, và bind vào exchange event.

Hai phương án đều dùng AMQP 0-9-1 và có thể được triển khai bằng **RabbitMQ Java Client** hoặc **Spring AMQP**. Tuy nhiên, chúng khác nhau về cách tìm queue, quản lý vòng đời và phục hồi sau mất kết nối. Chọn sai có thể tạo race condition, queue rác, mất message, consumer không tìm thấy queue hoặc một ứng dụng vô tình đọc message của ứng dụng khác.

Sau bài thuộc chương **Hàng đợi**, bạn sẽ:

1. Phân biệt queue **tên cố định** (client-named) và queue **broker-generated name** (server-named).
2. Hiểu vai trò độc lập của `durable`, `exclusive`, `autoDelete`, queue type và TTL.
3. Chọn loại queue cho work queue, event subscriber, phiên tạm và request/reply.
4. Khai báo, bind, publish và consume hai kiểu bằng Java Client.
5. Phân biệt **Spring `AnonymousQueue`** với queue thực sự do RabbitMQ sinh tên.
6. Thiết kế phục hồi connection, tái khai báo/bind và chống message trùng.
7. Xác minh trạng thái bằng Management UI/CLI và xử lý lỗi phổ biến.

**Nguyên tắc xuyên suốt:** *Cách đặt tên không tự quyết định độ bền hay thời điểm xóa queue.* Tên, các thuộc tính queue và vòng đời connection phải được thiết kế cùng nhau.

## 2. Vì sao queue phải có tên?

Queue trong một **virtual host (vhost)** được truy cập bằng tên. Tên này xuất hiện trong các thao tác AMQP như khai báo queue, tạo binding, đăng ký consumer, kiểm tra queue và xóa queue.

~~~mermaid
flowchart LR
    P["Publisher"] -->|"exchange=domain.events<br/>routingKey=order.created"| X["Topic exchange"]
    X -->|"binding=order.created"| Q1["Queue cố định<br/>billing.order.created"]
    X -->|"binding=order.#"| Q2["Queue tạm<br/>amq.gen-..."]
    Q1 --> C1["Billing workers"]
    Q2 --> C2["Một phiên audit"]
~~~

Cả hai queue có thể cùng nhận một event. Nhưng tên của `billing.order.created` đã được ứng dụng biết từ lúc viết cấu hình; tên `amq.gen-...` chỉ có sau khi RabbitMQ trả lời lệnh khai báo.

RabbitMQ giới hạn tên queue **tối đa 255 byte UTF-8**. Các tên bắt đầu bằng tiền tố `amq.` được dành cho RabbitMQ; ứng dụng không nên tự khai báo tên thuộc không gian tên dành riêng này. Phạm vi tên là **vhost**: hai vhost khác nhau có thể có queue cùng tên mà vẫn độc lập.

### 2.1. Queue name khác routing key

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Queue name | `billing.order.created` | Tên tài nguyên broker mà consumer đọc |
| Exchange name | `domain.events` | Điểm publisher gửi message |
| Routing key | `order.created` | Thông tin publisher đưa vào publish |
| Binding key | `order.*` | Quy tắc kết nối exchange → queue |

Một queue có thể được bind tới nhiều exchange/pattern. Một routing key có thể làm message đi đến nhiều queue. **Tên queue không cần giống routing key**, ngoại trừ trường hợp dùng **default exchange**, nơi mỗi queue có sẵn binding bằng chính tên queue.

## 3. Queue tên cố định (client-named) là gì?

**Queue tên cố định** là queue được ứng dụng hoặc người vận hành khai báo bằng **một tên cụ thể**, ví dụ `orders.commands`, `payment.retry` hay `notification.dlq`.

~~~text
Service A khai báo: orders.commands
Service B đọc:      orders.commands
Sau restart:        vẫn tham chiếu orders.commands
~~~

Ví dụ RabbitMQ Java Client:

~~~java
channel.queueDeclare(
    "orders.commands",  // Tên cố định do ứng dụng chọn
    true,               // durable
    false,              // exclusive
    false,              // autoDelete
    null                // arguments
);
~~~

Queue có tên cố định có các đặc điểm:

- Mọi instance sử dụng **cùng hợp đồng tên**; phù hợp để nhiều worker cùng đọc một queue theo mô hình competing consumers.
- Có thể được khai báo lại **idempotently** khi tên và các thuộc tính tương đương; không phải thao tác “tạo thêm queue” mỗi lần khởi động.
- Có thể được quản lý bằng IaC, policy, dashboard và cảnh báo với tên biết trước.
- Nếu là queue **durable**, nó có thể tồn tại qua broker restart; message persistent được bảo vệ theo cơ chế queue và xác nhận publish tương ứng.
- Không tự bị xóa chỉ vì service ngừng chạy nếu queue **không exclusive và không auto-delete**.

Queue tên cố định **không bắt buộc durable**. Tuy nhiên, đối với công việc cần lưu bền hoặc backlog độc lập với số instance, thiết kế thông dụng là queue **durable, non-exclusive, non-auto-delete**.

### 3.1. Khi nào nên dùng tên cố định?

| Trường hợp | Ví dụ | Vì sao |
| --- | --- | --- |
| Hàng đợi công việc chung | `orders.reserve-inventory` | Nhiều worker instance cần cùng nhận công việc từ một queue |
| Inbox sự kiện của một service | `billing.order-created` | Service có queue riêng, duy trì backlog khi service tạm ngừng |
| Retry / delay queue | `payment.retry.30s` | Cần topology và policy vận hành rõ ràng |
| Dead-letter queue | `payment.dead-letter` | Đội vận hành phải tìm, quan sát, phân tích và replay lỗi |
| Quorum queue | `orders.quorum.commands` | Queue bền vững, có replica và vòng đời ổn định |
| Hệ thống giám sát | `audit.critical-events` | Dashboard/alert cần tên và metric ổn định |

**Không nên đặt tên queue bằng ID của từng HTTP request** khi thực chất mọi request có thể dùng một queue chung. Việc tạo vô số queue tên cố định thường tăng metadata, connection/topology churn và gánh nặng cleanup.

## 4. Queue do broker sinh tên (server-named) là gì?

RabbitMQ AMQP 0-9-1 cho phép client yêu cầu **broker chọn tên duy nhất**. Cách yêu cầu rất cụ thể: truyền chuỗi rỗng `""` vào tham số `queue` của lệnh `queue.declare`.

~~~java
AMQP.Queue.DeclareOk declared = channel.queueDeclare(
    "",       // Tên rỗng: RabbitMQ sinh tên
    false,    // durable
    true,     // exclusive
    true,     // autoDelete
    null
);
String actualQueueName = declared.getQueue();
System.out.println("RabbitMQ created: " + actualQueueName);
~~~

Một tên thực tế có thể mang dạng `amq.gen-...`. **Đây là ví dụ dạng tên**, không nên tự ghép chuỗi hay đoán tên. Ứng dụng phải lấy **giá trị trả về** từ broker rồi dùng đúng tên đó.

### 4.1. Vì sao không đặt tên bằng UUID ở ứng dụng?

Nếu ứng dụng tự tạo `session-` + UUID, RabbitMQ sẽ thấy **một tên do client chọn**, dù giá trị hiếm khi trùng. Đây **không phải** queue do broker sinh tên theo giao thức.

Cả hai cách đều có thể có tên duy nhất. Nhưng server-named queue có thêm tiện ích như:

- Broker đảm bảo sinh tên trong phạm vi khai báo.
- Tránh tự thiết kế quy tắc đặt tên/sinh ID cho queue tạm.
- Java Client có cơ chế phục hồi topology dành cho tên do server sinh.
- Có thể truyền tên queue tạm cho responder qua `reply_to` khi dùng request/reply.

**Lưu ý:** Queue server-named thường phục vụ **một connection hoặc một phiên ứng dụng**. Đây là cách sử dụng được khuyến nghị, không phải quy tắc cấm tuyệt đối mọi tổ hợp thuộc tính khác.

### 4.2. Tên không quyết định các thuộc tính

Lệnh sau cũng dùng tên broker sinh nhưng có thuộc tính khác:

~~~java
channel.queueDeclare("", true, false, false, null);
~~~

Nó yêu cầu **durable, non-exclusive, non-auto-delete**. Về mặt lệnh khai báo, **tên do broker sinh không tự có nghĩa queue sẽ bị xóa khi connection đóng**. Tuy nhiên, tạo queue bền vững với tên khó biết lại sau khi ứng dụng restart có thể để lại tài nguyên khó quản lý. **Đừng áp dụng tổ hợp này cho temporary queue nếu không có chiến lược ownership và cleanup cụ thể.**

Đối với queue thực sự tạm dành riêng cho một phiên, cách dùng phổ biến hơn là **`durable=false, exclusive=true, autoDelete=true`**.

### 4.3. “Chuỗi rỗng” trên cùng channel

Theo AMQP 0-9-1, sau khi tạo server-named queue, một số lệnh **trên cùng channel** có thể dùng tên `""` để tham chiếu tới **queue server-named gần nhất** mà channel ghi nhớ. Ví dụ trong Java Client:

~~~java
AMQP.Queue.DeclareOk ok =
    channel.queueDeclare("", false, true, true, null);

String name = ok.getQueue();  // An toàn để lưu trong biến runtime
channel.queueBind(name, "domain.events", "order.#");
~~~

Khuyến nghị thực tế: **lưu `ok.getQueue()` vào biến và truyền tên tường minh**, vì nó rõ ràng khi dùng nhiều queue, nhiều channel hoặc khi refactor code. Cơ chế “queue rỗng gần nhất” không phải tên toàn cục mà mọi channel/connection đều biết.

## 5. So sánh hai cách đặt tên

| Tiêu chí | Tên cố định do client chọn | Tên do broker sinh |
| --- | --- | --- |
| Ví dụ | `orders.commands` | `amq.gen-...` |
| Tên được biết khi nào? | Trước khi kết nối broker | Sau khi `queue.declare-ok` trả về |
| Cú pháp khai báo Java | `queueDeclare("orders.commands", ...)` | `queueDeclare("", ...)` |
| Nhiều service cùng biết tên | Dễ, từ hợp đồng/cấu hình | Chỉ khi tên được truyền/chia sẻ sau khai báo |
| Thường dùng | Work queue, retry queue, DLQ, inbox service | Reply queue tạm, session subscriber, debug client |
| Thường đi kèm | Durable, non-exclusive, non-auto-delete | Non-durable, exclusive, auto-delete |
| Sau reconnect | Tham chiếu lại cùng tên | Queue mới có thể nhận **tên khác** |
| Observability | Dễ đặt alert/query theo tên | Nên bổ sung client/session ID, labels, connection name |
| Cleanup | Theo policy/quản trị hoặc xóa rõ ràng | Thường theo lifetime của declaring connection |
| Rủi ro chính | Xung đột thuộc tính hoặc nhầm queue giữa ứng dụng | Tên cũ không còn hợp lệ sau recovery, leak nếu chọn sai thuộc tính |

Điểm quan trọng: Cột “thường đi kèm” mô tả **mẫu thiết kế**, không phải property bắt buộc của từng loại tên.

## 6. Bốn thuộc tính quyết định vòng đời queue

Khi khai báo một queue AMQP 0-9-1, ngoài tên còn có `durable`, `exclusive`, `autoDelete` và optional arguments.

| Thuộc tính | Khi là `true` | Hiểu sai phổ biến |
| --- | --- | --- |
| `durable` | Queue được lưu để phục hồi sau restart broker theo quy tắc loại queue | Không có nghĩa mọi message đều được giữ nếu publisher gửi non-persistent |
| `exclusive` | Queue thuộc một **connection**; connection khác không được sử dụng theo cách bị hạn chế; queue bị xóa khi connection sở hữu đóng/mất | Không đồng nghĩa “chỉ một consumer” trên connection đó |
| `autoDelete` | Queue tự xóa khi **consumer cuối cùng biến mất**, sau khi queue đã từng có consumer | Không tự xóa ngay chỉ vì queue hiện rỗng |
| `arguments` | Tham số tùy chọn như TTL, queue type, queue length limit | Không phải tất cả arguments đều có thể đổi bằng khai báo lại |

### 6.1. Exclusive là quyền sở hữu của connection, không phải channel

~~~text
Connection A
 ├─ Channel A1: declare queue exclusive "amq.gen-X"
 └─ Channel A2: có thể consume queue đó qua cùng connection

Connection B
 └─ Không thể consume / purge / delete queue exclusive của A
~~~

Exclusive queue được gắn với **connection khai báo**, nên nếu bạn tạo queue bằng Channel A1 rồi dùng Channel A2 **trong cùng connection**, quyền sở hữu vẫn thuộc Connection A. Nhưng một connection khác sử dụng queue exclusive đó có thể gặp lỗi `RESOURCE_LOCKED` (AMQP 405).

Khi **Connection A đóng hoặc broker xác định đã mất kết nối**, exclusive queue bị xóa. Đóng **một channel con** không nhất thiết làm queue exclusive bị xóa nếu connection sở hữu vẫn mở và queue chưa thỏa điều kiện auto-delete.

### 6.2. Auto-delete chỉ kích hoạt sau khi có consumer

Một queue `autoDelete=true` được xóa khi **consumer cuối cùng bị hủy đăng ký hoặc biến mất**, với điều kiện queue đã **có consumer ít nhất một lần**. Vì vậy:

- Một queue auto-delete mới tạo nhưng chưa từng có consumer **có thể vẫn tồn tại**.
- `basicGet` polling không tạo consumer subscription dài hạn; không nên dựa vào polling để kích hoạt auto-delete.
- Nếu queue còn consumer, tự động xóa chưa xảy ra.
- Với `exclusive=true`, queue cũng bị xóa khi declaring connection mất, kể cả khi chưa có consumer.

**Không dùng mỗi `autoDelete=true` để thay toàn bộ chiến lược dọn rác.** Với queue tạm không có consumer hoặc client crash bất thường, cân nhắc exclusive hoặc queue TTL.

### 6.3. Trường hợp RabbitMQ 4.x và transient queue

Tài liệu RabbitMQ hiện hành có lưu ý quan trọng: **classic queue non-durable và non-exclusive** đã bị deprecate; bắt đầu với RabbitMQ **4.3.0**, kiểu queue này mặc định không thể khai báo nếu không bật lại deprecated feature tương ứng. Vì vậy, khi học và triển khai ở các bản mới:

- Với công việc chung: **durable, non-exclusive**.
- Với queue tạm cho connection: **non-durable, exclusive**.
- Với nhu cầu dọn queue có tên lâu dài sau một thời gian không dùng: xem **queue TTL** và chính sách vận hành.

Không nên dạy mô hình `non-durable=true` và `exclusive=false` như một cấu hình mặc định an toàn qua mọi phiên bản RabbitMQ.

### 6.4. Tên cố định + exclusive: dễ gặp race khi recovery

Một queue exclusive đặt tên cứng, ví dụ `reply.session`, có thể gây tình huống:

1. Connection A khai báo `reply.session` exclusive.
2. Mạng đứt; A bắt đầu reconnect.
3. Broker chưa kịp xóa queue cũ gắn với connection A.
4. Connection A' cố khai báo lại **cùng tên**.
5. A' có thể gặp `RESOURCE_LOCKED` do queue vẫn còn thuộc A cũ.

**Đây là lý do RabbitMQ khuyến nghị server-generated names cho exclusive temporary queues**. Mỗi lần tạo một phiên connection mới có thể lấy tên mới và tránh tranh chấp tên tĩnh.

## 7. Chọn loại queue dựa trên bài toán nghiệp vụ

| Nhu cầu | Thiết kế gợi ý | Lý do |
| --- | --- | --- |
| Worker xử lý command đặt hàng | `orders.commands`, durable, non-exclusive | Nhiều instance chia tải cùng queue; message còn khi worker dừng |
| Billing nhận mỗi `OrderPlaced` | `billing.order-placed`, durable, non-exclusive | Queue riêng cho subscriber, có backlog khi Billing offline |
| Một phiên console debug muốn nghe event | Queue broker-named, exclusive, auto-delete | Chỉ sống trong phiên, tên duy nhất |
| RPC reply tạm của một client | Queue broker-named, exclusive, auto-delete hoặc Direct Reply-To | Chỉ cần nhận kết quả trong lifetime request/connection |
| Dead-letter queue | `orders.dlq`, durable và policy rõ ràng | Cần quan sát, phân tích, xử lý lại |
| Quorum queue cho dữ liệu cần replication | Queue có tên cố định, durable, non-exclusive | Replication và vòng đời độc lập với một client |
| Subscriber ephemeral trong Spring AMQP | `AnonymousQueue` do Spring sinh tên | Bean có tên biết sớm, dễ wiring/re-declare khi reconnect |

**Không trộn hai mục tiêu:** “mỗi app instance cần một bản event riêng” và “nhiều app instance chia nhau công việc” là hai topology khác nhau. Queue ephemeral riêng cho mỗi instance có thể làm **mỗi instance** nhận một bản event; queue cố định dùng chung thường làm các consumer **chia lượt delivery**.

## 8. Sơ đồ vòng đời của queue

~~~mermaid
flowchart TD
    A["Ứng dụng kết nối RabbitMQ"] --> B{"Kiểu đặt tên?"}
    B -->|"Cố định"| C["queueDeclare('orders.commands', durable=true)"]
    B -->|"Broker sinh"| D["queueDeclare('', exclusive=true,<br/>autoDelete=true)"]
    C --> E["Bind queue và bắt đầu consume"]
    D --> N["Lấy tên từ DeclareOk.getQueue()"]
    N --> E
    E --> F{"Ngừng ứng dụng / mất connection?"}
    F -->|"Queue durable, non-exclusive,<br/>non-auto-delete"| G["Queue tiếp tục tồn tại"]
    F -->|"Queue exclusive"| H["Broker xóa queue khi owner connection biến mất"]
    F -->|"Queue auto-delete"| I["Xóa khi consumer cuối cùng biến mất<br/>nếu trước đó đã có consumer"]
    G --> J["Lần sau khai báo / consume lại cùng tên"]
    H --> K["Phiên mới cần khai báo queue mới,<br/>có thể được tên khác"]
    I --> K
~~~

Sơ đồ đơn giản hóa các trường hợp để minh họa. Khi queue vừa **exclusive** vừa **auto-delete**, cả điều kiện connection mất và điều kiện consumer cuối rời đi đều có thể dẫn đến xóa. Với queue durable, khả năng tồn tại qua restart còn phụ thuộc kiểu queue và việc ứng dụng không chủ động xóa.

### 8.1. Queue bị xóa khác message được ack

- `basicAck` xác nhận **một delivery** đã xử lý theo hợp đồng consumer; không xóa queue.
- `basicCancel` ngừng **một consumer subscription**; với auto-delete, có thể góp phần kích hoạt xóa queue.
- `channel.close` đóng channel; những consumer trên channel ngừng hoạt động.
- `connection.close` đóng connection; queue exclusive do connection sở hữu bị xóa.
- `queueDelete` yêu cầu xóa **queue**; có thể mất message chưa xử lý.

Giảm backlog về 0 bằng acknowledgement **không** làm queue durable mặc định tự biến mất.

## 9. Java Client: khai báo queue cố định để chia công việc

Ví dụ dùng RabbitMQ Java Client trên broker lab cục bộ, exchange `jobs.direct`. Queue `jobs.worker` có tên cố định, durable và có thể được nhiều worker instance cùng consume.

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class FixedQueuePublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("orders-publisher");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "jobs.direct", BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare(
                "jobs.worker", true, false, false, null);

            channel.queueBind("jobs.worker", "jobs.direct", "job.create");

            channel.confirmSelect();
            channel.basicPublish(
                "jobs.direct", "job.create",
                MessageProperties.PERSISTENT_TEXT_PLAIN,
                "CreateJob:42".getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5_000);
        }
    }
}
~~~

Điểm cần hiểu:

1. `queueDeclare("jobs.worker", true, false, false, null)` khai báo queue với tên do ứng dụng chọn.
2. Lần khởi động sau có thể khai báo lại cùng tên với **thuộc tính tương đương**.
3. Exchange định tuyến key `job.create` vào queue qua binding.
4. Queue không tự xóa khi publisher đóng connection.
5. Để message có cơ hội tồn tại qua restart, cần queue durable, persistent message và publisher confirm phù hợp. Điều này vẫn không đồng nghĩa consumer xử lý đúng một lần.

### 9.1. Hai worker instance trên cùng queue

~~~text
jobs.direct --(job.create)--> jobs.worker
                              |         |
                        Worker A    Worker B
                        (consumer)  (consumer)
~~~

Cả hai worker mở consumer trên `jobs.worker`. RabbitMQ **phân phối delivery** giữa các consumer, không gửi một bản cho mỗi worker. Khi cần công bằng và giới hạn tải, xem `basicQos`/prefetch, consumer concurrency và acknowledgement.

Một worker có thể:

~~~java
channel.basicQos(10);

channel.basicConsume("jobs.worker", false,
    (consumerTag, delivery) -> {
        long tag = delivery.getEnvelope().getDeliveryTag();
        try {
            String job = new String(
                delivery.getBody(), StandardCharsets.UTF_8);
            processIdempotently(job);
            channel.basicAck(tag, false);
        } catch (Exception error) {
            channel.basicNack(tag, false, false);
        }
    },
    consumerTag -> System.out.println("Cancelled: " + consumerTag)
);
~~~

Đoạn trên là **minh họa callback**: `processIdempotently` là hàm nghiệp vụ ứng dụng phải tự cài đặt, và consumer thật phải giữ connection/channel đang mở trong suốt thời gian nhận message. `basicNack(tag,false,false)` có thể dead-letter message nếu queue có DLX thích hợp; nếu không có DLX, message có thể bị loại bỏ. Không dùng requeue vô hạn cho lỗi nghiệp vụ không thể sửa.

## 10. Java Client: queue broker sinh tên cho một subscriber phiên tạm

Một chương trình muốn xem `order.#` trong một phiên debug có thể tạo queue tạm exclusive:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public class TemporaryEventSubscriber {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("audit-session");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "domain.events", BuiltinExchangeType.TOPIC, true);

            AMQP.Queue.DeclareOk declared =
                channel.queueDeclare("", false, true, true, null);

            String queueName = declared.getQueue();
            System.out.println("Temporary queue: " + queueName);

            channel.queueBind(queueName, "domain.events", "order.#");

            DeliverCallback callback = (consumerTag, delivery) -> {
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                System.out.println("Event: " + body);
            };

            String consumerTag =
                channel.basicConsume(queueName, true, callback, tag -> { });

            System.out.println("Press Enter to stop.");
            System.in.read();
            channel.basicCancel(consumerTag);
        } // Đóng channel/connection; exclusive queue mất cùng owner.
    }
}
~~~

Trong ví dụ:

- Tên truyền vào `queueDeclare` là chuỗi rỗng nên **RabbitMQ tự sinh tên**.
- `getQueue()` trả về tên thực tế để dùng tại `queueBind`/`basicConsume`.
- `exclusive=true` ràng buộc queue với declaring connection.
- `autoDelete=true` cho phép broker xóa queue sau khi consumer cuối mất, nếu queue đã có consumer.
- `durable=false` phù hợp vì dữ liệu chỉ phục vụ phiên tạm.
- `basicConsume(..., true, ...)` là **auto-ack của AMQP**, phù hợp cho demo quan sát. Không dùng mẫu này cho công việc quan trọng cần ack sau xử lý.

**Lưu ý vận hành:** code này chỉ minh họa vòng đời. Khi vận hành dài hạn, cần xử lý tín hiệu dừng ứng dụng, error callback và recovery; không dựa vào việc chương trình console luôn kết thúc “đẹp”.

### 10.1. Queue tạm này có nhận event quá khứ không?

Không. Khi queue mới được tạo/bind sau một event `OrderPlaced` đã publish, RabbitMQ **không tự phát lại lịch sử** từ exchange. Queue tạm chỉ nhận những message được định tuyến đến nó **trong lúc queue tồn tại và binding có hiệu lực**. Nếu ứng dụng cần replay, phải thiết kế nguồn dữ liệu/luồng lưu sự kiện phù hợp; exchange thông thường không phải event store.

### 10.2. Nếu hai phiên cùng muốn xem event?

Mỗi phiên gọi `queueDeclare("", false, true, true, null)` trên connection riêng:

~~~text
Topic exchange domain.events
   ├── amq.gen-X ──> Console A
   └── amq.gen-Y ──> Console B
      (đều bind order.#)
~~~

Cả hai queue độc lập đều nhận event khớp. Đây là **fanout logic qua nhiều queue**, khác với hai consumer cùng đọc `jobs.worker`.

### 10.3. Server-named queue và direct reply-to

Khi làm request/reply, requester có thể khai báo queue tạm và đặt **tên thật của queue** vào property `reply_to`. Responder gửi reply về địa chỉ này, giữ `correlation_id` tương ứng.

RabbitMQ còn có cơ chế **Direct Reply-To** dùng địa chỉ đặc biệt `amq.rabbitmq.reply-to`. Cơ chế này **không giống một queue classic do broker sinh tên**: Direct Reply-To là cơ chế tối ưu reply không cần khai báo queue reply thông thường và có đặc tính at-most-once cho reply. Không đồng nhất tên bắt đầu bằng `amq.` với queue tạm do ứng dụng tự tạo.

## 11. Spring AMQP: queue cố định với `QueueBuilder`

Với Spring Boot dùng `spring-boot-starter-amqp`, có thể khai báo queue dùng chung như sau:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class WorkTopology {

    @Bean
    DirectExchange jobsExchange() {
        return new DirectExchange("jobs.direct", true, false);
    }

    @Bean
    Queue jobsWorkerQueue() {
        return QueueBuilder.durable("jobs.worker").build();
    }

    @Bean
    Binding jobsBinding(
            Queue jobsWorkerQueue, DirectExchange jobsExchange) {
        return BindingBuilder.bind(jobsWorkerQueue)
            .to(jobsExchange).with("job.create");
    }
}
~~~

Một listener đọc queue tên cố định:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class JobsListener {

    @RabbitListener(queues = "jobs.worker")
    void process(String job) {
        System.out.println("Handle: " + job);
    }
}
~~~

`RabbitAdmin` hoặc cơ chế auto-declaration được Spring Boot cấu hình có thể khai báo các bean `Queue`, `Exchange`, `Binding` khi có kết nối và đủ quyền. Để xử lý command quan trọng, cần nghiệp vụ idempotent, xử lý exception và chính sách DLQ riêng.

Mọi instance Jobs Service dùng **chung tên `jobs.worker`**. RabbitMQ xem chúng là consumer cùng queue và phân phối các message giữa chúng theo tình trạng tải/consumer capacity.

## 12. Phân biệt Spring `AnonymousQueue` và queue broker-named

Một điểm dễ gây nhầm lẫn trong Spring AMQP: **`AnonymousQueue` có tên được Spring sinh phía ứng dụng**, thường dạng `spring.gen-...`. Vì có tên không cố định đối với mỗi lần tạo bean, người ta có thể gọi nó là “queue vô danh”, nhưng đây **không phải** cơ chế AMQP `queue.declare(name="")` để broker sinh tên.

### 12.1. Spring `AnonymousQueue`: tên do Spring tạo

~~~java
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SessionEventsTopology {

    @Bean
    TopicExchange domainEventsExchange() {
        return new TopicExchange("domain.events", true, false);
    }

    @Bean
    AnonymousQueue sessionEventsQueue() {
        return new AnonymousQueue();
    }

    @Bean
    Binding sessionEventsBinding(
            AnonymousQueue sessionEventsQueue,
            TopicExchange domainEventsExchange) {
        return BindingBuilder.bind(sessionEventsQueue)
            .to(domainEventsExchange).with("order.#");
    }
}
~~~

Listener có thể tham chiếu tên bean thay vì hardcode tên queue:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class SessionEventListener {

    @RabbitListener(queues = "#{@sessionEventsQueue.name}")
    public void handle(String event) {
        System.out.println("Session event: " + event);
    }
}
~~~

Đặc điểm của `AnonymousQueue`:

- Spring tạo một tên duy nhất khi khởi tạo bean.
- Mặc định queue **non-durable, exclusive, auto-delete**.
- Spring có thể biết tên từ khi wiring bean, trước khi RabbitAdmin gửi lệnh declare.
- Trong cùng lần sống của application context, khi connection mất và được thiết lập lại, Spring có thể khai báo lại **cùng tên do Spring tạo** theo cơ chế quản lý topology. Queue trước đó có thể đã bị xóa, và những event trong khoảng mất kết nối có thể bị bỏ lỡ.
- Một lần khởi động ứng dụng mới thường tạo tên mới.

Spring thường khuyến nghị `AnonymousQueue` cho những subscriber tạm có bean/listener cần biết tên từ lúc ứng dụng cấu hình, bởi cách này giúp wiring và recovery dễ quản lý hơn.

### 12.2. Spring cũng có thể dùng queue do broker sinh

Nếu muốn **chính RabbitMQ** chọn tên, Spring cho phép khai báo `Queue` với tên rỗng:

~~~java
import org.springframework.amqp.core.Queue;

Queue brokerNamed = new Queue("", false, true, true);
// RabbitAdmin.declareQueue(brokerNamed) gửi khai báo tới broker.
// Sau khi thành công:
// String actual = brokerNamed.getActualName();
~~~

Với API `RabbitAdmin.declareQueue(Queue)`, Spring nhận tên broker trả về và cập nhật `actualName` của object `Queue`. Nếu thiết lập listener container cho queue này, phải tham chiếu **object `Queue`** (ví dụ `setQueues(queue)`), để container có thể đọc tên `actualName` thay đổi sau khi broker tái khai báo. Chỉ truyền một chuỗi tên lấy sớm có thể khiến listener tiếp tục tìm queue cũ sau reconnect.

Theo tài liệu Spring AMQP, broker-named queue trong listener container còn có lưu ý về `missingQueuesFatal=false` khi có race lúc container restart và queue được khai báo lại. Đừng cho rằng `@RabbitListener(queues = "amq.gen-...")` hardcode là giải pháp an toàn.

### 12.3. Bảng đối chiếu ba loại tên

| Loại | Ai sinh tên? | Tên biết từ lúc nào? | Ví dụ | Khi reconnect |
| --- | --- | --- | --- | --- |
| Queue cố định | Developer/config | Trước khi chạy | `jobs.worker` | Dùng lại cùng tên |
| RabbitMQ server-named | **Broker** | Sau `queue.declare-ok` | `amq.gen-...` | Queue mới có thể nhận tên mới |
| Spring `AnonymousQueue` | **Spring** | Khi bean được tạo | `spring.gen-...` | Có thể re-declare cùng tên trong cùng app context |

Đây là khác biệt về **nguồn gốc tên**, không phải phép phân loại mặc định theo độ bền. Property vẫn cần xem độc lập.

## 13. Cẩn trọng với topology recovery và tên thay đổi

### 13.1. Broker-generated name có thể thay đổi

Giả sử Java Client khai báo queue tạm:

~~~text
Lúc đầu:   amq.gen-AAAA
Mất mạng:  connection cũ biến mất → exclusive queue bị xóa
Phục hồi:  AMQP declare queue tên rỗng → broker sinh amq.gen-BBBB
~~~

Điểm nguy hiểm là ứng dụng vẫn giữ biến string `amq.gen-AAAA` và tiếp tục dùng nó để gửi reply hoặc tạo binding. Tên đó có thể đã không còn tồn tại.

RabbitMQ Java Client có **automatic connection recovery và topology recovery** trong các phiên bản hỗ trợ, bao gồm cơ chế xử lý server-named queue được recovery và tái đăng ký topology do client quản lý. Tuy nhiên, **chuỗi tên do ứng dụng tự cache ở một nơi khác không tự được sửa**. Cần:

- Sử dụng tên hiện hành từ cơ chế khai báo/recovery của client.
- Tránh giữ tên queue tạm như một hằng số cấu hình.
- Đăng ký binding và consumer theo lifecycle có kiểm soát.
- Chấp nhận rằng **message trong khoảng mất kết nối** có thể không được giữ ở ephemeral queue.
- Đừng tự tạo trùng subscriber khi client/framework đã tự recovery.

### 13.2. Recovery của queue cố định

Với queue tên cố định, nhiều service có thể khai báo lại tên và các properties tương đương. Nhưng chỉ **có cùng tên** không đảm bảo queue vẫn tồn tại nếu nó từng bị xóa do policy, lỗi cluster, lệnh quản trị hoặc thay đổi vhost. Ứng dụng phải có quy trình đảm bảo exchange/queue/binding được khai báo khi cần.

Nếu queue đã tồn tại nhưng properties khác, RabbitMQ trả lỗi `PRECONDITION_FAILED` và **đóng channel** thay vì âm thầm thay đổi queue. Đây là biện pháp ngăn các instance khai báo cùng tên nhưng không nhất quán.

### 13.3. Không thể bảo đảm delivery trong thời gian queue tạm biến mất

Một server-named exclusive queue thường bị xóa sau connection loss. Nếu exchange vẫn nhận event trong khoảng subscriber không có queue/binding, các event đó **không được RabbitMQ tự lưu ở exchange** để phát lại. Muốn không mất event khi ứng dụng offline, dùng queue durable có tên ổn định hoặc giải pháp replay/event log phù hợp.

## 14. Request/reply với queue tạm: khi nào nên và không nên

Một requester có thể sử dụng queue do broker sinh tên để nhận reply:

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant R as RabbitMQ
    participant I as Inventory Service
    O->>R: queue.declare name="" exclusive=true
    R-->>O: queue.declare-ok name=amq.gen-X
    O->>R: Publish LookupInventory<br/>reply_to=amq.gen-X<br/>correlation_id=req-42
    R->>I: Giao request từ queue inventory.lookup
    I->>R: Publish reply đến default exchange<br/>routing key=amq.gen-X
    R-->>O: Delivery reply trên amq.gen-X
    Note over O,R: Khi connection O đóng, queue exclusive mất
~~~

Địa chỉ reply được đặt trong property `reply_to`. Responder gửi đến địa chỉ đó, thường qua default exchange với routing key bằng tên queue reply, rồi giữ `correlation_id` để requester ghép kết quả.

**Những điểm phải kiểm soát:**

- Reply có thể đến muộn sau timeout.
- Request có thể đã xử lý thành công nhưng reply bị mất khi requester mất connection.
- Retry request có tác động phụ phải dùng idempotency key.
- Tạo một queue reply riêng **cho từng request** có thể tạo overhead lớn; có thể dùng **một queue reply cho một client/session**, hoặc Direct Reply-To khi hợp đồng chấp nhận đặc tính at-most-once.
- `reply_to` có giá trị hợp lệ không thay thế được bảo mật: responder phải validate request, quyền truy cập và tránh gửi dữ liệu nhạy cảm tùy tiện.

Trong Spring AMQP, `RabbitTemplate.convertSendAndReceive(...)` xử lý correlation và có thể dùng **Direct Reply-To** theo cấu hình framework. Không cần tự tạo broker-named queue cho mọi RPC nếu framework đã có cơ chế phù hợp.

## 15. Queue tạm, retry, DLQ và quorum queue

### 15.1. Vì sao queue cần giữ backlog nên có tên ổn định?

Khi consumer trả `nack(requeue=false)` và queue có dead-letter exchange, message có thể được route đến DLQ. Nếu DLQ là queue tạm exclusive, nó có thể biến mất đúng lúc cần phân tích lỗi. Trong workflow đáng tin cậy, DLQ thường có tên và policy ổn định.

Tương tự, queue dùng retry/TTL cần kiểm soát vòng đời và tồn tại đủ lâu cho đến khi có consumer xử lý lại. Không nên dùng queue ephemeral theo từng request để lưu các message lỗi cần đối soát.

### 15.2. Quorum queue không phù hợp cho exclusive queue

Quorum queue dùng replication để tăng độ bền và tính nhất quán, nên được thiết kế cho vòng đời ổn định. RabbitMQ không hỗ trợ **exclusive quorum queue**: exclusive queue gắn với một connection và được coi là **classic queue** theo cơ chế hỗ trợ của broker.

Nếu cần quorum queue, cấu hình queue type rõ ràng, non-exclusive và durable; chọn tên ổn định để quản trị cluster. Đừng hiểu “tên do broker sinh” như một cách bật replication hoặc tự tạo high availability.

### 15.3. Broker sinh tên không giảm tải miễn phí

Mỗi queue vẫn tiêu tốn tài nguyên quản lý, metadata, binding, thống kê và có thể cả body lưu trữ. Nếu mỗi WebSocket session tạo một queue exclusive rồi tất cả bind `#` vào topic exchange có throughput cao, RabbitMQ có thể phải route mỗi event đến **rất nhiều queue**. Dù queue tự xóa khi connection đóng, số queue/consumer đồng thời vẫn có chi phí lớn.

Cần giám sát số queue, bindings, channels, connection count, byte backlog, publish/deliver rate và tỉ lệ phiên tạo/hủy.

## 16. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `404 NOT_FOUND` lúc consume | Queue tạm đã bị xóa sau reconnect hoặc dùng tên cũ | Lấy tên mới sau declare/recovery, kiểm tra thứ tự tạo/bind/consume |
| `405 RESOURCE_LOCKED` | Connection khác truy cập exclusive queue | Dùng đúng declaring connection; queue tạm nên server-named |
| `406 PRECONDITION_FAILED` lúc declare | Cùng tên nhưng durable/exclusive/autoDelete/arguments khác | Thống nhất topology, sửa cấu hình; không retry vô hạn |
| `403 ACCESS_REFUSED` | Tên bắt đầu `amq.` do ứng dụng tự đặt hoặc thiếu quyền | Không tự dùng tiền tố reserved; kiểm tra vhost permissions |
| Queue auto-delete không biến mất | Chưa từng có consumer, chỉ polling `basicGet` | Dùng exclusive hoặc queue TTL; quản lý cleanup |
| Queue cố định bị xóa sau restart | Được khai báo non-durable hoặc bị policy/admin xóa | Dùng durable và cấu hình đúng, kiểm tra log |
| Nhiều worker cùng nhận một event nhưng mong mỗi worker thấy đủ | Tất cả đọc **cùng một queue** | Nếu cần broadcast, mỗi subscriber cần queue riêng |
| Đổi tên từ `amq.gen-A` sang `amq.gen-B` sau recovery | Tên server-generated theo từng lần khai báo | Không cache tên cũ ngoài lifecycle |
| Thấy hàng nghìn queue `amq.gen-...` | Quá nhiều session/connection còn sống hoặc không cleanup | Giới hạn session, timeout, theo dõi queue/connection |
| Broker trả confirm nhưng queue tạm không thấy message | Queue biến mất hoặc chưa được bind lúc publish; message unroutable | Kiểm tra routing, mandatory returns/alternate exchange |
| Message quan trọng biến mất khi client offline | Dùng exclusive/auto-delete queue cho dữ liệu cần backlog | Chuyển sang queue durable có tên ổn định |

### 16.1. Đừng xóa queue khi chưa hiểu owner

Khi thấy nhiều queue tên `amq.gen-...`, không nên lập tức xóa thủ công. Chúng có thể đang phục vụ RPC/subscriber thật. Hãy dùng connection name, consumer count, tuổi queue, binding và logs để xác định owner. Các thao tác `queueDelete`/`purge` có thể mất message chưa xử lý.

## 17. Quan sát bằng RabbitMQ Management UI và CLI

Với broker chạy bằng Docker Compose service `rabbitmq` và Management Plugin:

1. Truy cập `http://localhost:15672`.
2. Vào **Queues and Streams** để xem tên, durable/exclusive/auto-delete, queue type, ready/unacked và consumer count.
3. Vào **Connections** để liên hệ queue exclusive với connection/ứng dụng đang hoạt động.
4. Xem **Bindings** để biết queue nào đang nhận event.
5. Chạy Java Client `TemporaryEventSubscriber` và quan sát `amq.gen-...` xuất hiện, sau đó dừng connection và kiểm tra queue biến mất.

Dùng CLI:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable auto_delete arguments messages_ready consumers
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
~~~

Không phải mọi phiên bản CLI hỗ trợ cùng tập cột; nếu lệnh không chấp nhận field, xem `rabbitmqctl list_queues --help` của phiên bản đang chạy.

Nếu muốn truy vết độ bền của queue cùng message, hãy quan sát thêm publish confirms, message persistent, trạng thái consumer ack và chính sách dead-letter/TTL. Một queue tồn tại chưa chứng minh từng message đã được xử lý thành công.

## 18. Bài thực hành: kiểm chứng hai kiểu queue

### 18.1. Chuẩn bị

Sử dụng broker RabbitMQ lab cục bộ (Docker/Compose), một user có quyền cấu hình queue/exchange trong vhost thử nghiệm. Không thực hành việc xóa queue trên môi trường đang chứa dữ liệu thật.

### 18.2. Lab A: queue cố định

1. Khai báo `lab.fixed.jobs` với `durable=true`, `exclusive=false`, `autoDelete=false`.
2. Publish một message persistent vào default exchange, routing key `lab.fixed.jobs`.
3. Tắt publisher và kiểm tra queue vẫn có mặt trong Management UI.
4. Nếu muốn thử độ bền qua restart, dừng rồi khởi động lại broker và kiểm tra message với điều kiện cơ chế lưu trữ đáp ứng; **không xóa Docker volume**.
5. Chạy hai consumer cùng queue. Quan sát message được phân chia giữa các consumer; không phải mỗi consumer nhận toàn bộ bản sao.

### 18.3. Lab B: queue broker sinh tên

1. Mở một connection, khai báo `queueDeclare("", false, true, true, null)`.
2. In `DeclareOk.getQueue()` và xác nhận tên do RabbitMQ sinh trong UI.
3. Bind queue vào topic exchange `lab.topic.events` với key `order.#`.
4. Publish event `order.created`; xác nhận queue nhận event.
5. Đóng declaring connection và kiểm tra exclusive queue đã biến mất.
6. Mở connection mới, khai báo queue tên rỗng lần nữa. So sánh tên mới với tên cũ.
7. Thử dùng tên cũ để consume; dự kiến gặp lỗi vì queue không còn, trừ khi có một nguồn khác vô tình tạo queue cùng tên (không nên dựa vào trường hợp này).

### 18.4. Lab C: Spring AnonymousQueue

1. Tạo bean `AnonymousQueue` và binding đến `lab.topic.events`.
2. Quan sát tên trong Management UI, thường có tiền tố `spring.gen-`.
3. Dừng/khởi động ứng dụng và xem tên queue của phiên mới thay đổi.
4. Phân biệt queue này với queue được sinh từ AMQP declare tên rỗng, thường dùng tiền tố `amq.gen-`.
5. Nếu đang thực hành reconnect trong cùng application context, xem cách RabbitAdmin tái khai báo và listener container phục hồi.

### 18.5. Bảng kết quả nên ghi

| Bước | Tên queue | Durable | Exclusive | Auto-delete | Tồn tại sau connection close? |
| --- | --- | :---: | :---: | :---: | :---: |
| Fixed queue | `lab.fixed.jobs` | true | false | false | Có, nếu không bị xóa bởi chính sách/lệnh |
| Broker-generated queue | Tên do `getQueue()` trả về | false | true | true | Không |
| Spring AnonymousQueue | Tên từ bean `AnonymousQueue` | false | true | true | Không, trên declaring connection hiện hành |

**Tiêu chí hoàn thành:** Bạn giải thích được tên được sinh ở đâu, ai sở hữu queue, điều kiện queue biến mất và tại sao queue công việc chung cần topology bền vững khác với subscriber phiên tạm.

## 19. Câu hỏi kiểm tra hiểu biết

1. Trong RabbitMQ Java Client, truyền tên queue `""` cho `queueDeclare` có tác dụng gì?
2. Queue có tên do RabbitMQ sinh có bắt buộc `exclusive=true` không?
3. Vì sao một queue `autoDelete=true` chưa từng có consumer có thể vẫn tồn tại?
4. Exclusive queue thuộc **connection** hay channel? Hai channel trong cùng connection có thể truy cập không?
5. Khi reconnect, vì sao khai báo lại queue exclusive bằng **tên cứng** dễ gặp `RESOURCE_LOCKED`?
6. `AnonymousQueue` của Spring AMQP có phải tên do RabbitMQ sinh không?
7. Khi queue broker-named đổi tên sau recovery, điều gì xảy ra với biến chuỗi tên cũ trong ứng dụng?
8. Một queue durable có tên ổn định liệu có đảm bảo message non-persistent sống qua broker restart không?
9. Tại sao dead-letter queue thường không nên là queue tạm exclusive?
10. Hai instance đọc cùng `jobs.worker` khác gì hai instance mỗi bên có một queue ephemeral cùng bind `order.#`?
11. Direct Reply-To `amq.rabbitmq.reply-to` khác với một queue `amq.gen-...` như thế nào?
12. Khi queue tạm mất lúc reconnect, RabbitMQ có tự phát lại event được publish trong khoảng queue không tồn tại không?

## 20. Các nguyên tắc nên nhớ

- **Queue tên cố định** phù hợp khi nhiều instance/service cần tham chiếu một queue ổn định hoặc lưu backlog qua việc ngừng/chạy lại ứng dụng.
- **Queue broker-generated** được tạo bằng `queue.declare` với tên `""`; tên thực tế có trong `DeclareOk.getQueue()`.
- **Tên không quyết định durability**; phải xem đồng thời `durable`, `exclusive`, `autoDelete` và queue type.
- **Exclusive queue thuộc declaring connection**; connection mất thì queue bị xóa. Queue exclusive thường nên server-named để tránh race khi reconnect.
- **Auto-delete** chỉ kích hoạt khi consumer cuối rời đi **sau khi queue đã từng có consumer**.
- **Spring `AnonymousQueue` sinh tên phía Spring**, còn `new Queue("", false, true, true)` có thể yêu cầu broker sinh tên khi RabbitAdmin declare.
- **Queue tạm không giữ event trong lúc biến mất**; work queue, retry queue và DLQ cần có chiến lược bền vững phù hợp.
- Queue type như **quorum** có yêu cầu riêng; không ghép quorum với exclusive queue.
- **Publisher confirms, consumer ack, retry, dead-letter, idempotency, prefetch và phân quyền** vẫn cần được thiết kế độc lập với cách đặt tên queue.

## 21. Tài liệu tham khảo chính thức

- [RabbitMQ — Queues: Names, Properties, Temporary and Exclusive Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Tutorial 3: Publish/Subscribe (Java)](https://www.rabbitmq.com/tutorials/tutorial-three-java)
- [RabbitMQ — Tutorial 6: RPC (Java)](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — Configuring the Broker and AnonymousQueue](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Containers and Broker-Named Queues](https://docs.spring.io/spring-amqp/reference/amqp/containers-and-broker-named-queues.html)
