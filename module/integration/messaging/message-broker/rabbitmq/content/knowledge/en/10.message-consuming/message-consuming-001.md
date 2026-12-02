# `basic.consume` và mô hình broker đẩy thông điệp

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích mô hình **broker push** của AMQP 0-9-1: consumer **đăng ký** một queue bằng `basic.consume`, RabbitMQ **chủ động gửi delivery** khi có message và consumer còn khả năng nhận.
- Phân biệt `basic.consume` với `basic.get`, đồng thời hiểu vì sao push không có nghĩa broker gửi vô hạn, mọi message đều lập tức đến hoặc mọi instance đều nhận một bản sao.
- Đọc các thông tin của delivery như **consumer tag**, **delivery tag**, **envelope**, **properties**, **body** và cờ `redeliver`.
- Sử dụng **manual acknowledgement**, `basic.ack`, `basic.nack`/`basic.reject` và **prefetch (`basic.qos`)** để xử lý có kiểm soát.
- Thực hành consumer liên tục bằng **RabbitMQ Java Client**, so sánh với listener container của **Spring AMQP**.
- Thiết kế vòng đời consumer, xử lý lỗi, scale theo competing consumers, retry/DLQ, idempotency, bảo mật và quan sát hệ thống.

## 1. Bối cảnh: publisher đưa vào queue, consumer nhận từ queue

Trong một hệ thống gửi thông điệp bất đồng bộ, Order Service có thể phát lệnh lập hóa đơn vào exchange `lab.consume.commands` với routing key `invoice.issue`. Exchange dựa trên binding đưa message vào queue `lab.consume.invoice-jobs`. Billing Service cần nhận các job từ queue này mà không liên tục hỏi RabbitMQ “có gì mới không?”.

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"basic.publish"| E{"Direct exchange<br/>lab.consume.commands"}
    E -->|"binding: invoice.issue"| Q[("Queue<br/>lab.consume.invoice-jobs")]
    Q -->|"basic.deliver<br/>khi còn credit"| C["Billing consumer<br/>đã basic.consume"]
    C -->|"basic.ack sau xử lý"| Q
```

**Mô hình broker push** giải quyết nhu cầu này: client gửi yêu cầu đăng ký **một lần** bằng `basic.consume`, rồi RabbitMQ **chủ động chuyển các delivery phù hợp** qua connection và channel đang mở. Thư viện Java Client gọi callback của ứng dụng khi message đến.

**Một lần `basic.consume` không lấy đúng một message rồi tự hoàn tất.** Nó tạo một **subscription có trạng thái** (consumer) mà broker duy trì cho đến khi client/broker hủy consumer, channel/connection đóng hoặc sự cố yêu cầu phục hồi.

### 1.1. Trình tự ở mức AMQP 0-9-1

```mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Exchange
    participant Q as Queue
    participant C as Java Consumer
    C->>Q: basic.consume(queue, autoAck=false)
    Q-->>C: basic.consume-ok(consumerTag)
    P->>E: basic.publish(exchange, routingKey, body)
    E->>Q: Route nếu binding khớp
    Q-->>C: basic.deliver + properties + body
    Note over C: Parse, validate, xử lý nghiệp vụ
    C->>Q: basic.ack(deliveryTag)
    Note over Q: Delivery đã được xác nhận ở queue này
```

**Phân biệt ba loại xác nhận**:

| Tín hiệu | Chiều giao tiếp | Nó nói lên điều gì? |
|---|---|---|
| `basic.consume-ok` | Broker → consumer client | Broker đã chấp nhận đăng ký consumer, trả về consumer tag |
| **Publisher confirm** | Broker → publisher | Broker xác nhận thao tác publish theo điều kiện tương ứng |
| `basic.ack` từ **consumer** | Consumer → broker | Consumer xác nhận đã xử lý delivery theo chính sách ứng dụng |

`basic.consume-ok` **không chứng minh có message**, publisher confirm **không chứng minh consumer xử lý xong**, và consumer ack cũng không thay thế các bảo đảm transaction của database.

## 2. `basic.consume` làm gì?

Ở mức AMQP 0-9-1, client gửi phương thức `basic.consume` trên một **channel** và chỉ rõ queue muốn đăng ký. Broker xác nhận bằng `basic.consume-ok`, sau đó dùng `basic.deliver` gửi các message khi có thể.

Trong RabbitMQ Java Client, cách phổ biến là:

```java
String consumerTag = channel.basicConsume(
        "lab.consume.invoice-jobs",
        false,                // autoAck = false
        deliverCallback,      // Callback khi delivery tới
        cancelCallback        // Callback khi consumer bị broker cancel
);
```

Các thành phần đáng chú ý:

| Thành phần | Ý nghĩa |
|---|---|
| `channel` | Kênh AMQP mà consumer được đăng ký; **delivery tag thuộc phạm vi channel** |
| `queue` | Queue có thật trong đúng virtual host, consumer cần quyền đọc |
| `autoAck` | `true` là tự xác nhận khi giao theo chế độ no-ack; `false` yêu cầu client ack/nack/reject |
| `deliverCallback` | Hàm ứng dụng được Java Client gọi khi có delivery |
| `cancelCallback` | Nhận tín hiệu consumer bị broker hủy trong các trường hợp hỗ trợ |
| Giá trị trả về `consumerTag` | Định danh subscription, có thể dùng để gọi `basicCancel` |

Các phiên bản Java Client còn cung cấp các overload và interface `Consumer`/`DefaultConsumer`. Đừng nhầm **consumer tag** với **delivery tag**:

- **Consumer tag:** định danh một subscription/consumer đang đăng ký; thường do broker cấp nếu client không chỉ rõ. Dùng khi hủy đăng ký `basic.cancel`.
- **Delivery tag:** số tăng theo delivery trên **channel**; dùng để xác nhận delivery bằng `basicAck`, `basicNack` hoặc `basicReject`.
- **Message ID:** property ứng dụng có thể đặt khi publish; được dùng cho tracing/idempotency theo thiết kế của ứng dụng. Broker không tự thay delivery tag bằng message ID.

### 2.1. Consumer nhận những gì?

Với callback:

```java
DeliverCallback deliverCallback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    boolean redelivered = delivery.getEnvelope().isRedeliver();
    String exchange = delivery.getEnvelope().getExchange();
    String routingKey = delivery.getEnvelope().getRoutingKey();
    String messageId = delivery.getProperties().getMessageId();
    byte[] body = delivery.getBody();

    // Parse và xử lý body theo contentType/schema do ứng dụng thỏa thuận.
};
```

Với AMQP 0-9-1, một delivery có những phần sau:

```text
Delivery
├── consumerTag          : định danh consumer được broker dùng
├── Envelope
│   ├── deliveryTag      : định danh delivery trên channel
│   ├── redeliver        : cờ đã từng được delivery trước đó
│   ├── exchange         : exchange được publish
│   └── routingKey       : routing key đi kèm publish
├── BasicProperties
│   ├── contentType      : application/json
│   ├── messageId        : evt-101
│   └── headers          : metadata bổ sung
└── Body                 : byte[] (JSON UTF-8, Protobuf, ...)
```

**RabbitMQ không tự parse JSON thành DTO Java.** Consumer hoặc converter Spring AMQP cần giải mã và kiểm tra payload theo hợp đồng. `messageId` có thể thiếu vì publisher không bắt buộc đặt; không dùng giá trị có thể null như khóa idempotency mà không có chính sách xác thực.

### 2.2. `redeliver` không phải số lần retry

`delivery.getEnvelope().isRedeliver()` có thể là `true` nếu message đã được giao trước đó và được phát lại. Nhưng:

- Nó **không** mang số lần delivery hoặc một bộ đếm retry nghiệp vụ đáng tin cậy.
- `false` không cho phép suy luận message nghiệp vụ hoàn toàn mới, vì publisher có thể đã publish bản sao cùng `eventId`.
- `true` không chứng minh nghiệp vụ đã xử lý xong lần trước; có thể consumer đã mất kết nối **trước** khi commit.

Nếu cần đánh giá số lần giao lại của quorum queue, xem những metadata và giới hạn delivery tương ứng phiên bản RabbitMQ, đồng thời thiết kế retry có giới hạn thay vì dùng cờ `redeliver` làm bộ đếm.

## 3. Push khác polling `basic.get` như thế nào?

RabbitMQ cung cấp cách đọc từng message theo yêu cầu bằng `basic.get`:

```java
GetResponse response = channel.basicGet(
        "lab.consume.invoice-jobs", false);
// Nếu chưa có message ready: response == null.
```

Với `basic.get`, ứng dụng phải chủ động **gọi đi gọi lại** nếu muốn kiểm tra message mới. Với `basic.consume`, ứng dụng đăng ký consumer và broker **đẩy delivery** khi có dữ liệu và quyền nhận.

| Đặc điểm | `basic.consume` | `basic.get` |
|---|---|---|
| Mô hình | **Push**, đăng ký callback dài hạn | **Pull/poll**, mỗi lời gọi hỏi một lần |
| Khi queue tạm thời rỗng | Consumer vẫn đăng ký, broker gửi khi có message | Trả về null/`basic.get-empty` |
| Chi phí vận hành liên tục | Không cần polling loop, thường hiệu quả hơn | Poll liên tục tạo thêm round-trip và kiểm tra rỗng |
| Điều tiết delivery bằng prefetch | **Có** với consumer được đăng ký | `basic.get` không chịu prefetch theo cách consumer push |
| Trường hợp nên dùng | Worker/service xử lý liên tục | Lab, chẩn đoán, kiểm tra một message hoặc workflow đặc biệt |
| Cách ack | Auto/manual theo khai báo | Auto/manual theo lời gọi `basic.get` |

**Khuyến nghị:** dịch vụ xử lý job thường xuyên nên dùng `basic.consume` hoặc listener container Spring AMQP, không viết vòng lặp `while(true) basicGet(...)` để “giả lập push”. Nếu buộc phải polling vì yêu cầu riêng, cần kiểm soát backoff và tốc độ gọi để không tăng tải broker vô ích.

Một consumer **không phải webhook HTTP**: RabbitMQ gửi các frame AMQP qua **connection đang mở**, và Java Client dispatch callback. Broker không tự gọi một endpoint REST của ứng dụng chỉ vì bạn đặt tên queue.

## 4. Push không có nghĩa không giới hạn: prefetch và credit

Khi consumer dùng **manual ack**, RabbitMQ theo dõi delivery **chưa được xác nhận**. Nếu broker gửi không giới hạn trong khi app xử lý chậm, message có thể dồn ở bộ nhớ client và làm tăng áp lực xử lý.

**Prefetch** (`basic.qos`) là cơ chế quan trọng:

```java
channel.basicQos(10);
channel.basicConsume(
        "lab.consume.invoice-jobs", false,
        deliverCallback, cancelCallback);
```

Với cấu hình thông thường trên RabbitMQ, `basicQos(10)` đặt tối đa khoảng **10 delivery chưa ack cho mỗi consumer** được đăng ký theo semantics RabbitMQ. RabbitMQ có cách áp dụng prefetch **theo consumer** trong những trường hợp thường gặp, khác cách hiểu AMQP 0-9-1 thuần túy theo channel. Nếu sử dụng biến thể `global`/giới hạn trên channel, phải kiểm tra cách áp dụng và ảnh hưởng hiệu năng cụ thể.

### 4.1. Ví dụ giới hạn unacked

```text
Queue: 50 messages ready
Consumer: manual ack, prefetch = 3

Broker đẩy: M1, M2, M3
   ↳ unacked = 3 → tạm ngừng đẩy thêm cho consumer này
Consumer ack M1
   ↳ unacked = 2 → broker có thể đẩy M4
Consumer ack M2
   ↳ broker có thể đẩy M5
```

**Dữ liệu không mất** chỉ vì broker tạm ngừng push: các message chưa được giao vẫn nằm chờ trong queue, còn message đã giao nhưng chưa ack ở trạng thái **unacked** (theo trạng thái broker). Nếu consumer chết, những delivery chưa ack có thể được requeue/redeliver theo cơ chế AMQP và điều kiện của queue.

### 4.2. Chọn prefetch bao nhiêu?

| Bối cảnh | Điểm xuất phát gợi ý | Cần quan sát |
|---|---|---|
| Tác vụ nặng, DB transaction chậm | Prefetch thấp, ví dụ 1–10 | Unacked, thời gian xử lý, throughput |
| Nhiều thao tác I/O độc lập | Prefetch vừa phải, có concurrency giới hạn | Memory, DB pool, mạng, latency |
| Batch/consumer có xử lý song song thật sự | Prefetch đủ cho số công việc in-flight đã kiểm soát | Backpressure và ack chính xác |
| Consumer dùng `autoAck=true` | Prefetch không chặn unacked theo cơ chế manual ack | Rủi ro quá tải/bị mất delivery sau khi giao |

Đây chỉ là **mốc thử nghiệm**, không phải hằng số bắt buộc. Prefetch quá thấp có thể giới hạn throughput; quá cao có thể khiến message **kẹt ở một consumer** đang xử lý chậm, giảm công bằng giữa các worker.

**Lưu ý:** `basicQos(0)` thường biểu thị **không giới hạn prefetch**. Trong hệ thống có khả năng xử lý hữu hạn, không dùng số 0 với giả định “broker tạm dừng gửi”.

### 4.3. Broker push và competing consumers

Nếu một queue có ba instance Billing Service cùng dùng `basic.consume`, chúng là **competing consumers**. Broker phân phối các delivery cho các consumer có thể nhận theo trạng thái, prefetch và tải:

```mermaid
flowchart LR
    Q[("Queue billing.jobs")] -->|"push M1/M4..."| C1["Billing 1"]
    Q -->|"push M2/M5..."| C2["Billing 2"]
    Q -->|"push M3/M6..."| C3["Billing 3"]
```

Hình vẽ chỉ minh họa phân chia; **không có cam kết chia đều tuyệt đối hoặc bảo đảm mỗi instance nhận mọi message**. Thêm instance vào **cùng queue** để chia tải. Nếu Billing và Notification **đều phải nhận một bản sao mỗi sự kiện**, dùng **queue riêng theo consumer group** và binding cùng exchange, không để hai dịch vụ tranh nhau một queue.

### 4.4. Single Active Consumer là một lựa chọn khác

Một queue có thể được khai báo với optional argument `x-single-active-consumer=true` (với loại queue hỗ trợ). Khi đó chỉ một consumer là **active** để nhận delivery tại một thời điểm; consumer khác có thể đăng ký làm standby cho failover theo quy tắc queue.

Đây là **cấu hình phía queue**, không phải một tham số bí mật của `basic.consume` và không thay thế ack/retry. Chọn khi ứng dụng cần giảm cạnh tranh hoặc giữ trật tự xử lý trong phạm vi thiết kế cụ thể, đồng thời phải hiểu khi chuyển active consumer vẫn có thể có redelivery.

## 5. Manual acknowledgement: delivery chưa phải là thành công nghiệp vụ

Trong `basic.consume`, tham số `autoAck` quyết định ứng dụng có **tự xác nhận** từng delivery hay không.

### 5.1. `autoAck=true`: broker xem delivery đã được xác nhận khi gửi

```java
channel.basicConsume(
        "lab.consume.invoice-jobs",
        true,   // autoAck: không cần gọi basicAck
        deliverCallback, cancelCallback);
```

Cách này đơn giản nhưng **không phù hợp nếu xử lý job quan trọng cần bảo vệ khi consumer lỗi**. Sau khi message được giao theo cơ chế no-ack, nếu JVM crash trước khi ghi database, broker không còn chờ `basicAck` để xác định tác vụ thành công, nên không thể dựa vào redelivery của delivery đó để làm lại công việc.

Đừng nhầm **AMQP `autoAck=true`** với **Spring AMQP listener container `acknowledge-mode: auto`**. Trong Spring, chế độ `AUTO` thường **đợi listener xử lý thành công rồi container gửi ack**; đó không phải AMQP no-ack.

### 5.2. `autoAck=false`: xác nhận sau khi xử lý

```java
channel.basicConsume(
        "lab.consume.invoice-jobs",
        false, // manual ack
        deliverCallback, cancelCallback);
```

Với một delivery:

```java
long tag = delivery.getEnvelope().getDeliveryTag();

// Chỉ gọi sau khi xử lý thành công, commit dữ liệu và
// thực hiện các bước cần thiết theo hợp đồng ứng dụng.
channel.basicAck(tag, false);
```

Tham số thứ hai `multiple=false` nghĩa là xác nhận **chỉ delivery có tag này**. Nếu đặt `multiple=true`, broker sẽ xác nhận **mọi delivery chưa ack có tag nhỏ hơn hoặc bằng tag được chỉ định trên channel đó**; đây không phải lựa chọn an toàn khi callback xử lý song song và công việc hoàn tất khác thứ tự.

**Delivery tag chỉ có ý nghĩa trên channel đã nhận message.** Không nhận trên channel A rồi gọi ack với cùng số tag trên channel B. Ack sai tag, ack hai lần hoặc ack một tag không còn outstanding có thể dẫn tới lỗi AMQP như `PRECONDITION_FAILED` và đóng channel.

### 5.3. Xử lý lỗi bằng reject/nack

Các thao tác thường gặp:

```java
// Thành công: xác nhận delivery này.
channel.basicAck(tag, false);

// Thất bại, yêu cầu broker requeue theo khả năng của queue:
channel.basicNack(tag, false, true);

// Thất bại vĩnh viễn: không requeue.
channel.basicReject(tag, false);

// Không requeue, thao tác có thể áp dụng cho nhiều delivery.
channel.basicNack(tag, false, false);
```

| Thao tác | Ý nghĩa | Khi nên dùng |
|---|---|---|
| `basicAck(tag, false)` | Delivery đã được xử lý theo chính sách ứng dụng | Commit thành công/idempotent được xác nhận |
| `basicNack(tag, false, true)` | Yêu cầu đặt lại message vào queue để có thể giao lại | Lỗi tạm thời và có chính sách backoff/giới hạn phù hợp |
| `basicReject(tag, false)` | Từ chối delivery, không requeue | Payload sai schema, định dạng không hỗ trợ |
| `basicNack(tag, false, false)` | Từ chối một delivery, không requeue | Tương tự reject cho một message |

**Không requeue trực tiếp vô hạn** đối với JSON không hợp lệ hoặc schema version consumer không hiểu. `basicNack(..., requeue=true)` có thể khiến broker giao lại ngay cho cùng/consumer khác, tạo vòng lặp nóng.

Nếu queue đã cấu hình **dead-letter exchange (DLX)**, message bị reject/nack với `requeue=false` có thể được dead-letter theo cơ chế RabbitMQ. Nếu **không có DLX/đường nhận phù hợp**, message có thể bị loại bỏ; gọi `basicReject` **không tự tạo DLQ**.

### 5.4. Vì sao xử lý “at-least-once” cần idempotency?

Giả sử Billing Service đã ghi hóa đơn vào database, nhưng connection tới RabbitMQ bị đứt trước khi broker nhận `basicAck`. RabbitMQ có thể đưa delivery trở lại queue và giao cho consumer khác. **Hóa đơn đã được ghi**, nhưng message vẫn có thể được xử lý lần nữa.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant C as Billing Consumer
    participant DB as Database
    Q-->>C: basic.deliver eventId=evt-101
    C->>DB: INSERT invoice + processed_event
    DB-->>C: Commit thành công
    C--xQ: basic.ack bị mất do connection lỗi
    Note over Q: Message chưa được ack
    Q-->>C: Redelivery eventId=evt-101
    C->>DB: Kiểm tra processed_event
    DB-->>C: Event đã xử lý → không lập hóa đơn lần 2
    C->>Q: basic.ack
```

**Thiết kế đúng:** lưu dấu `eventId` hoặc khóa nghiệp vụ đáng tin cậy và dữ liệu nghiệp vụ trong cùng transaction khi khả thi. Khi redelivery, consumer kiểm tra đã xử lý chưa, không tạo tác dụng phụ lần hai, rồi ack. Chỉ dựa vào việc `basic.consume` đã đăng ký thành công **không** tạo được exactly-once semantics cho database hoặc hệ thống bên ngoài.

## 6. Ví dụ hoàn chỉnh bằng RabbitMQ Java Client

Ví dụ Java 17+ dưới đây dùng dependency:

- `com.rabbitmq:amqp-client` — Java Client cho RabbitMQ.
- `com.fasterxml.jackson.core:jackson-databind` — parse JSON thành DTO (phù hợp phiên bản Java/Jackson đang sử dụng).

Môi trường lab:

- RabbitMQ tại `localhost:5672`.
- Virtual host `rabbitmq_lab`, user `lab_student` có quyền cần thiết trên tài nguyên tên `lab.*`.
- Mật khẩu nằm trong biến môi trường `RABBITMQ_PASSWORD`, không hardcode.
- Exchange `lab.consume.commands` kiểu direct; queue `lab.consume.invoice-jobs`, routing key `invoice.issue`.

Để việc chạy minh bạch, phần publisher và consumer là **hai chương trình Java riêng**. Có thể dùng một lớp helper tạo kết nối/topology trong production, nhưng trong bài này trình bày rõ cả hai đường.

### 6.1. Publisher tạo một job để consumer nhận

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class InvoiceJobPublisher {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            channel.exchangeDeclare(
                    "lab.consume.commands", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    "lab.consume.invoice-jobs", true, false, false, null);
            channel.queueBind(
                    "lab.consume.invoice-jobs",
                    "lab.consume.commands", "invoice.issue");

            String event = """
                    {"eventId":"evt-101",
                     "invoiceId":"inv-101",
                     "schemaVersion":1}
                    """;

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId("evt-101")
                            .deliveryMode(2)
                            .build();

            channel.confirmSelect();
            channel.basicPublish(
                    "lab.consume.commands", "invoice.issue",
                    true, props, event.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker da confirm publish evt-101");
        }
    }
}
```

Publisher tạo exchange, queue và binding **trước khi gửi**. Code bật publisher confirms và `mandatory=true` nhưng **chưa đăng ký return callback**; trên hệ thống production phải xử lý returned messages nếu cần phát hiện không có route. Một publish được confirm **không** chứng minh invoice đã được lập.

Chạy producer một lần trong lab sau khi cấp quyền và cấu hình dependency; message sẽ nằm trong queue nếu chưa có consumer nhận. Nếu tạo nhiều lần với cùng `eventId`, RabbitMQ không tự bỏ bản sao trùng chỉ vì `messageId` giống nhau.

### 6.2. Consumer dùng `basic.consume`, callback và manual ack

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Delivery;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class InvoiceJobConsumer {
    record InvoiceJob(
            String eventId,
            String invoiceId,
            int schemaVersion
    ) {}

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        ObjectMapper mapper = new ObjectMapper();
        CountDownLatch finished = new CountDownLatch(1);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {

            // Queue phải tồn tại: có thể do hạ tầng/Publisher tạo trước.
            // Ví dụ dùng declare tương đương để giữ lab độc lập.
            channel.queueDeclare(
                    "lab.consume.invoice-jobs", true, false, false, null);

            // Trước khi consume: tối đa 5 message chưa ack/consumer.
            channel.basicQos(5);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                try {
                    if (!"application/json".equals(
                            delivery.getProperties().getContentType())) {
                        throw new IllegalArgumentException(
                                "Unsupported content type");
                    }

                    InvoiceJob job = mapper.readValue(
                            delivery.getBody(), InvoiceJob.class);
                    if (job.schemaVersion() != 1
                            || job.eventId() == null
                            || job.eventId().isBlank()
                            || job.invoiceId() == null
                            || job.invoiceId().isBlank()) {
                        throw new IllegalArgumentException(
                                "Invalid invoice job schema");
                    }

                    // DEMO: thực tế phải xử lý idempotent rồi commit DB.
                    System.out.printf(
                            "Received tag=%d redeliver=%s invoice=%s%n",
                            tag, delivery.getEnvelope().isRedeliver(),
                            job.invoiceId());

                    channel.basicAck(tag, false);
                } catch (com.fasterxml.jackson.core.JsonProcessingException
                         | IllegalArgumentException ex) {
                    System.err.println(
                            "Cannot process delivery tag " + tag
                            + ": " + ex.getMessage());
                    // Demo coi lỗi trong callback là lỗi cần điều tra.
                    // Chỉ vào DLQ khi queue đã cấu hình DLX.
                    channel.basicReject(tag, false);
                } finally {
                    finished.countDown();
                }
            };

            CancelCallback onCancel = consumerTag -> {
                System.err.println(
                        "Broker cancelled consumer: " + consumerTag);
                finished.countDown();
            };

            String consumerTag = channel.basicConsume(
                    "lab.consume.invoice-jobs",
                    false, // manual acknowledgement
                    onDelivery, onCancel);
            System.out.println("Subscribed consumerTag=" + consumerTag);

            // Chỉ dành cho lab: nhận tối đa một delivery hoặc timeout.
            // Trong production, giữ consumer chạy bằng lifecycle của service.
            boolean observed = finished.await(30, TimeUnit.SECONDS);
            System.out.println("Observed delivery/cancel=" + observed);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }
}
```

**Đọc đoạn consumer theo thứ tự:**

1. `factory.newConnection()` tạo connection; `conn.createChannel()` tạo channel AMQP.
2. `channel.queueDeclare(...)` bảo đảm queue đã có trong lab. Trong production, một thành phần quản lý topology có thể tạo queue trước và cấp quyền read riêng cho consumer.
3. `channel.basicQos(5)` đặt giới hạn số message chưa ack mà consumer có thể giữ, thay vì cho broker đẩy quá mức.
4. `channel.basicConsume(..., false, onDelivery, onCancel)` đăng ký consumer với **manual ack**, nhận về `consumerTag`.
5. Khi RabbitMQ push message, Java Client gọi `onDelivery`, parse JSON, validate schema, mô phỏng xử lý, sau đó `basicAck`.
6. Khi xảy ra lỗi, ví dụ dùng `basicReject(..., false)` để không requeue tức thì; DLX phải được cấu hình riêng nếu cần lưu message lỗi.
7. `CountDownLatch` giúp chương trình demo giữ connection/channel mở đủ để nhận một delivery hoặc hết thời gian minh họa. Worker production không nên kết thúc chỉ vì timeout 30 giây.
8. `basicCancel(consumerTag)` hủy đăng ký; **không xóa queue** hay xóa sẵn mọi message chưa được xử lý.

**Hai giới hạn của ví dụ:** đây là demo một delivery; callback đếm xuống cả khi lỗi parse. Nhánh `catch` chỉ xử lý lỗi JSON/validation; lỗi của chính thao tác ACK hoặc channel phải được xử lý riêng ở tầng lifecycle, **không được bắt rồi gửi reject lần hai cho một delivery có thể đã ack**. Trong production phải **phân loại lỗi vĩnh viễn** (schema/format) và **lỗi tạm thời** (database/network), lựa chọn ack/nack/retry/DLQ khác nhau.

**Giới hạn thread safety:** trong callback thuộc client dispatch, ví dụ gọi ack bằng **channel đã nhận delivery**. Nếu bạn chuyển việc xử lý sang thread pool và muốn ack trong các worker, phải quản lý **channel access, thứ tự ack và vòng đời delivery**. RabbitMQ Java Client không khuyến nghị chia sẻ tùy tiện một `Channel` giữa nhiều thread; đặc biệt `basicAck(tag, true)` từ các worker hoàn tất khác thứ tự có thể double-ack và đóng channel. Một thiết kế an toàn là phối hợp acks theo channel hoặc sử dụng cơ chế listener container/concurrency được framework quản lý.

### 6.3. Thử thêm một consumer cùng queue

Chạy hai instance của `InvoiceJobConsumer` trên queue `lab.consume.invoice-jobs` rồi publish nhiều job có `eventId` khác nhau. Quan sát:

- Mỗi instance có **consumer tag** riêng.
- Những message được broker giao giữa các consumer còn khả năng nhận. Không bảo đảm mỗi instance nhận đúng một nửa.
- Nếu một instance kết thúc hoặc mất kết nối trước ack, một message chưa ack có thể được phát lại cho consumer khác.
- Nếu cả hai service cần **cùng nhận tất cả event**, không cho họ consume cùng queue; tạo **queue riêng cho từng consumer group** và binding phù hợp.

### 6.4. Kiểm tra RabbitMQ trong lab

Nếu broker đang chạy trong container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count prefetch_count messages_unacknowledged
```

Những thứ nên quan sát:

- `consumers` tăng khi có subscription `basic.consume` hoạt động.
- `messages_ready` là số message đang chờ giao; `messages_unacknowledged` phản ánh delivery đã giao nhưng chưa ack.
- Sau khi callback ack, số unacked có thể giảm; nếu consumer chưa ack hoặc chậm, unacked có thể tăng tới giới hạn prefetch.
- `list_consumers` có thể giúp thấy consumer tag và thông tin prefetch/ack theo phiên bản RabbitMQ.

Kết quả tùy thời điểm vì message có thể được push và ack rất nhanh. **Không suy ra consumer chưa từng nhận message chỉ vì queue có `messages_ready=0`**.

## 7. Spring AMQP: `@RabbitListener` là mô hình broker push được quản lý

Spring AMQP giúp ứng dụng không phải tự quản lý phần lớn vòng đời `Connection`, `Channel`, subscription và callback. Với **`@RabbitListener`**, listener container tạo các consumer AMQP 0-9-1 trên queue, nhận delivery được broker đẩy rồi gọi method của ứng dụng.

**Mô hình vẫn là broker push**. Spring không biến queue thành HTTP polling endpoint; container tiếp tục duy trì consumer `basic.consume` bên dưới, điều phối thread, số consumer, prefetch và ack theo cấu hình.

### 7.1. Khai báo queue/exchange/binding bằng Spring

Ứng dụng Spring Boot có dependency `spring-boot-starter-amqp`. Ví dụ cấu hình chung cho lab:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceConsumeTopology {
    @Bean
    Declarables invoiceJobTopology() {
        DirectExchange exchange =
                new DirectExchange("lab.consume.commands", true, false);
        Queue queue =
                QueueBuilder.durable("lab.consume.invoice-jobs").build();
        return new Declarables(
                exchange, queue,
                BindingBuilder.bind(queue).to(exchange)
                        .with("invoice.issue"));
    }
}
```

Nếu đã tạo topology bằng Java Client, khai báo trong Spring phải **tương đương** về type, durability và arguments. Khi cùng một tên queue/exchange đã tồn tại nhưng khai báo khác thuộc tính, broker có thể trả `PRECONDITION_FAILED` và đóng channel. Trong hệ thống production, nên xác định một thành phần/hạ tầng chịu trách nhiệm quản lý topology và cấp quyền sử dụng phù hợp cho các ứng dụng.

### 7.2. Listener xử lý event với auto acknowledgement của Spring

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceJobListener {
    record InvoiceJob(
            String eventId,
            String invoiceId,
            int schemaVersion
    ) {}

    private final ObjectMapper mapper;

    InvoiceJobListener(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = "lab.consume.invoice-jobs")
    public void handle(Message message) throws Exception {
        if (!"application/json".equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException(
                    "Unsupported content type");
        }

        InvoiceJob job =
                mapper.readValue(message.getBody(), InvoiceJob.class);
        if (job.schemaVersion() != 1
                || job.eventId() == null
                || job.eventId().isBlank()
                || job.invoiceId() == null
                || job.invoiceId().isBlank()) {
            throw new IllegalArgumentException("Invalid invoice job");
        }

        // Production: kiểm tra đã xử lý eventId chưa;
        // thực hiện nghiệp vụ và commit dữ liệu trước khi return.
        System.out.println("Invoice job: " + job.invoiceId());
    }
}
```

Khi listener chạy theo **acknowledge mode AUTO** của Spring container:

1. RabbitMQ push delivery tới consumer của listener container.
2. Spring gọi method `handle`.
3. Nếu method hoàn tất thành công, container thường **gửi AMQP ack** theo chính sách cấu hình.
4. Nếu method ném exception, container áp dụng error handler, retry/requeue/reject được cấu hình; không mặc nhiên coi mọi exception là đã xử lý.

**`AUTO` của Spring không phải AMQP `autoAck=true`.** Spring mặc định có thể sử dụng manual acks bên dưới để bảo đảm listener hoàn tất trước khi xác nhận. Đối với nghiệp vụ quan trọng, hãy kiểm tra mode thực tế của container và thời điểm commit transaction.

### 7.3. `application.yml`: connection, prefetch và concurrency

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
```

Với **SimpleMessageListenerContainer** được Spring Boot cấu hình theo những thuộc tính trên, ứng dụng có thể có từ **2 đến 4 consumer** cho listener theo cơ chế điều chỉnh concurrency của container. Mỗi consumer nhận delivery từ **cùng queue** và chia việc. `prefetch: 10` giới hạn delivery chưa ack theo semantics container/broker phù hợp.

**Chú ý `default-requeue-rejected: false`:** cấu hình này giúp tránh requeue ngay vô hạn đối với lỗi không được xử lý, nhưng nếu **chưa thiết kế DLX/queue lưu lỗi**, message bị reject có thể bị loại bỏ. Không copy cấu hình này vào production mà không bổ sung phân loại lỗi tạm thời, retry có giới hạn và dead-letter phù hợp.

Tùy phiên bản/framework, listener có thể sử dụng **direct container** thay vì simple container; các thuộc tính concurrency và tên cấu hình tương ứng có thể khác. Hãy xác định container factory/kiểu container thật đang dùng, không áp dụng mù quáng một file YAML cho mọi loại listener.

### 7.4. Manual ack trong Spring khi cần kiểm soát tường minh

Nếu muốn method tự quyết định thời điểm ack, có thể dùng **MANUAL acknowledgement**:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class ManualInvoiceListener {
    static class PermanentPayloadException extends Exception {}
    static class TransientDependencyException extends Exception {}

    @RabbitListener(queues = "lab.consume.invoice-jobs",
                    containerFactory = "manualInvoiceFactory")
    public void handle(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        try {
            // Validate, lưu idempotency và commit nghiệp vụ.
            processBusiness(message);
            channel.basicAck(tag, false);
        } catch (PermanentPayloadException ex) {
            // Chỉ dead-letter khi queue có DLX phù hợp.
            channel.basicReject(tag, false);
        } catch (TransientDependencyException ex) {
            // Chỉ minh họa: production cần retry trì hoãn/có giới hạn.
            channel.basicNack(tag, false, true);
        }
    }

    private void processBusiness(Message message)
            throws PermanentPayloadException,
                   TransientDependencyException {
        // Triển khai xử lý nghiệp vụ thực tế.
    }
}
```

Đoạn này minh họa **chữ ký listener nhận thêm `Channel`**. `PermanentPayloadException` và `TransientDependencyException` là **hai exception ứng dụng tự định nghĩa**, không phải class có sẵn của Spring hay Java. Phần `manualInvoiceFactory` cũng phải được cấu hình với `AcknowledgeMode.MANUAL`, ví dụ:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ManualListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory manualInvoiceFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

**Lưu ý:** đây là **mẫu cấu hình minh họa**, không phải toàn bộ hệ thống exception/retry của Spring. Nếu dùng mode MANUAL, lỗi thoát khỏi listener mà không ack/nack có thể để delivery unacked cho đến khi channel đóng hoặc cơ chế timeout/kết thúc phù hợp; phải bảo đảm mọi nhánh xử lý delivery đều có quyết định rõ ràng. Không vừa tự ack trong listener vừa để container cũng ack cùng delivery.

### 7.5. Khi nào dùng Spring thay Java Client trực tiếp?

| Nhu cầu | Java Client với `basic.consume` | Spring AMQP `@RabbitListener` |
|---|---|---|
| Nhìn rõ giao thức AMQP và channel | Rất trực tiếp | Container che bớt chi tiết |
| Quản lý consumerTag, callback, ack | Ứng dụng tự triển khai | Framework quản lý phần lớn, có MANUAL mode |
| Điều chỉnh concurrency | Tự tổ chức channel/consumer/thread | Có container properties/factory |
| Retry/error handler | Ứng dụng tự thiết kế | Có cơ chế tích hợp, vẫn cần cấu hình đúng |
| Tích hợp Spring Boot/DI/metrics | Tự kết nối | Thuận tiện hơn |
| Trường hợp nên dùng | Lab giao thức, service Java thuần, tối ưu riêng | Service Spring Boot với nhiều listener/business workflows |

Dù chọn cách nào, những vấn đề **schema validation, idempotency, DB transaction, DLQ, bảo mật và vận hành** vẫn là trách nhiệm thiết kế ứng dụng.

## 8. Vòng đời consumer: đăng ký, hủy và phục hồi

### 8.1. `basicCancel` hủy subscription, không xóa queue

Khi muốn ngừng nhận **delivery mới** từ consumer đã đăng ký:

```java
String consumerTag = channel.basicConsume(
        "lab.consume.invoice-jobs", false,
        deliverCallback, cancelCallback);

// Sau khi hoàn thành công việc hoặc trong quá trình graceful shutdown:
channel.basicCancel(consumerTag);
```

Trong AMQP, `basic.cancel` yêu cầu broker hủy **consumer subscription**. Nó **không xóa queue**, không tự ack delivery chưa xử lý, và không bảo đảm các callback/in-flight delivery đã hoàn tất ngay tại thời điểm ứng dụng bắt đầu hủy.

**Graceful shutdown** cần:

1. Dừng nhận công việc mới bằng hủy consumer hoặc tạm dừng container.
2. Cho tác vụ đang xử lý có thời gian hoàn tất trong giới hạn triển khai.
3. Ack những tác vụ đã commit; với tác vụ chưa hoàn tất, quyết định nack/requeue có kiểm soát hoặc để channel/connection đóng khiến broker xử lý redelivery.
4. Đóng channel/connection và giải phóng tài nguyên đúng thứ tự.

Không được “ack tất cả cho sạch” trong shutdown khi nghiệp vụ chưa commit. Kết thúc process có thể làm delivery chưa ack được broker giao lại cho consumer khác; vì vậy idempotency vẫn cần thiết.

### 8.2. Consumer có thể bị broker hủy

RabbitMQ có thể phát **consumer cancellation notification**, ví dụ khi queue được xóa trong lúc consumer đang hoạt động (và trong những tình huống khác tùy queue/server). Java Client có `CancelCallback` và những phương thức liên quan để ứng dụng biết subscription không còn hiệu lực.

```java
CancelCallback cancelCallback = tag -> {
    System.err.println("Consumer cancelled by broker: " + tag);
    // Báo cho supervisor/lifecycle manager: consumer cần được xem xét.
};
```

Nếu listener không được gọi nữa, **đừng chỉ giả định queue đang rỗng**. Hãy kiểm tra consumer count, kết nối, channel exception, authentication/permissions, khả năng queue đã bị xóa và logs của broker.

### 8.3. Khi connection mất, automatic recovery có giúp gì?

RabbitMQ Java Client hỗ trợ cơ chế **automatic connection recovery** và **topology recovery** theo cấu hình và phiên bản phù hợp:

```java
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000);
```

Với những cấu hình tương ứng, client có thể khôi phục connection/channel và consumer registrations sau một số lỗi kết nối. Tuy nhiên:

- **Không tự replay** dữ liệu ứng dụng đã commit, và không bảo đảm các in-flight publish hoặc delivery lúc lỗi có kết quả duy nhất.
- **Không biến một lần subscribe lỗi do khai báo queue không tồn tại** thành một topology hợp lệ.
- Không phải mọi lỗi (đặc biệt lỗi giao thức đóng channel vì thao tác sai) đều được sửa bằng connection recovery.
- Consumer callback vẫn phải chịu được **redelivery**, message trùng và thay đổi channel/consumer lifecycle.
- Nếu ứng dụng dùng Spring AMQP listener container, nên để **container quản lý phục hồi**; tránh cấu hình hai tầng recovery chồng chéo mà không kiểm chứng hành vi.

### 8.4. Heartbeat và phát hiện kết nối chết

Connection AMQP 0-9-1 có heartbeat (khi được bật), giúp các bên phát hiện kết nối không còn hoạt động, kể cả trường hợp mạng “half-open”. Heartbeat ở cấp **connection**, không phải một heartbeat riêng cho mỗi consumer.

Một consumer không xử lý message có thể do:

- Queue rỗng hoặc routing/binding sai.
- Consumer đã bị cancel hoặc channel/connection đã đóng.
- Prefetch đã dùng hết credit vì delivery **unacked**.
- Ứng dụng callback bị tắc do database/IO.
- Broker gặp memory/disk alarm hoặc giới hạn tài nguyên.
- Network connection không lành mạnh.

Do đó, hoạt động ổn định cần **kết hợp metrics queue/consumer, heartbeat, log, trạng thái channel và kết quả nghiệp vụ**, không chỉ dựa vào việc callback không nhận message.

## 9. Độ tin cậy và phân loại lỗi khi broker push

**Broker push không có nghĩa là delivery được xử lý thành công.** Quy trình xử lý tốt cần tách rõ những lớp sau:

```mermaid
flowchart TD
    A["Broker push delivery tới consumer"] --> B["Kiểm tra contentType / schema / eventId"]
    B -->|Lỗi cố định| C["Reject không requeue<br/>DLQ nếu cấu hình"]
    B -->|Hợp lệ| D["Kiểm tra idempotency"]
    D -->|Đã xử lý| E["Ack an toàn"]
    D -->|Chưa xử lý| F["Thực hiện nghiệp vụ + commit"]
    F -->|Thành công| E
    F -->|Lỗi tạm thời| G["Retry có giới hạn / backoff"]
    G -->|Hết giới hạn| H["Nhánh lỗi / DLQ"]
```

### 9.1. Phân biệt lỗi vĩnh viễn với lỗi tạm thời

| Tình huống | Nhóm lỗi | Hướng xử lý gợi ý |
|---|---|---|
| JSON sai cú pháp | Không tương thích/định dạng cố định | Reject/điều tra, không requeue ngay vô hạn |
| `schemaVersion=99` nhưng consumer chỉ hiểu V1 | Contract không hỗ trợ | DLQ hoặc parking queue; nâng consumer/chuyển đổi dữ liệu |
| Thiếu `invoiceId` | Validation nghiệp vụ | Reject hoặc chính sách sửa dữ liệu rõ ràng |
| Database tạm thời mất kết nối | Transient | Retry có giới hạn, backoff |
| API lập hóa đơn timeout nhưng chưa rõ đã ghi dữ liệu chưa | Kết quả nghiệp vụ chưa xác định | Idempotency theo khóa nghiệp vụ; retry an toàn |
| Consumer chết sau DB commit nhưng trước ack | Redelivery có thể xảy ra | Deduplicate theo `eventId`, ack nếu đã xử lý |
| Consumer bị cancel do queue bị xóa | Lifecycle/topology | Khôi phục topology/quyền, cảnh báo, không chỉ retry JSON |
| Lỗi `unknown delivery tag` | Sai sử dụng channel/ack | Sửa logic tag/channel; không retry vô hạn |

RabbitMQ có nhiều cơ chế hỗ trợ lỗi như **dead-letter exchanges (DLX)** và giới hạn giao lại trên quorum queue, nhưng đây là những cấu hình độc lập với `basic.consume`. Bản thân push subscription **không tạo DLQ, không tự phân loại exception và không đảm bảo exactly-once**.

### 9.2. DLQ phải được thiết kế trước

Giả sử queue `lab.consume.invoice-jobs` có policy hoặc optional argument chỉ định dead-letter exchange `lab.consume.dlx`; exchange đó được binding đến `lab.consume.invoice-dlq`. Khi consumer reject với `requeue=false`, broker có thể định tuyến message sang DLQ theo cơ chế dead-lettering phù hợp.

Nếu chưa có DLX/queue nhận, message reject có thể bị loại bỏ. Với dữ liệu hóa đơn quan trọng, trước khi sử dụng `basicReject(tag, false)`, hãy xác minh **cấu hình DLX, quyền, binding và hành vi khi DLX không có route**. Có thể dùng **quorum DLX at-least-once** với điều kiện cấu hình/phiên bản thích hợp khi cần tăng độ tin cậy dead-letter, nhưng phải kiểm tra các điều kiện và tác động tài nguyên riêng.

### 9.3. Không trộn retry với consumer push

Consumer push nhận message khi broker có thể giao; **retry** trả lời câu hỏi “phải làm gì sau lỗi”. Một vòng `basicNack(tag, false, true)` ngay lập tức có thể làm cùng message quay lại liên tục, gây nóng CPU, spam log và chặn công việc hợp lệ.

Để retry có backoff:

1. Xác định lỗi **có khả năng phục hồi** và số lần thử tối đa.
2. Dùng cơ chế delay/retry queue, TTL/DLX hoặc scheduler theo kiến trúc, không giả định `requeue=true` tự chờ.
3. Giữ event ID ổn định; nếu tạo message retry mới, cần có quy ước `retryCount`, tracing và trạng thái xác nhận publish.
4. Khi hết giới hạn, chuyển message sang nhánh cần điều tra thay vì lặp vô hạn.

**Cẩn thận khi tự republish trong consumer:** nếu ứng dụng tạo message retry mới rồi ack message cũ, phải xử lý trạng thái republish chưa rõ kết quả bằng confirms/idempotency. Nếu ack message cũ trước khi retry mới được broker nhận, có nguy cơ mất công việc.

## 10. Vận hành consumer push theo tải và bảo mật

### 10.1. Các chỉ số nên theo dõi

| Chỉ số/tín hiệu | Gợi ý diễn giải | Hành động khi bất thường |
|---|---|---|
| `messages_ready` tăng | Message chờ giao vượt khả năng nhận/ack | Kiểm tra consumer count, prefetch, concurrency |
| `messages_unacknowledged` tăng cao | Consumer đã nhận nhưng chưa ack | Kiểm tra DB/IO lâu, deadlock, consumer timeout |
| Consumer count giảm đột ngột | Consumer mất subscription/connection | Kiểm tra cancellation, channel lỗi, network, deploy |
| Ack rate thấp nhưng delivery rate cao | Nhiều message đang xử lý hoặc bị kẹt | Kiểm tra callback, DB pool và prefetch |
| Redelivery rate tăng | Mất kết nối hoặc xử lý lỗi/nack | Điều tra lỗi thực, retry loop, idempotency |
| DLQ tăng | Nhiều message không xử lý được theo chính sách | Phân loại schema, transient failure, topology |
| Connection/channel churn | Kết nối bị đóng/mở liên tục | Kiểm tra heartbeat, network, permissions, lỗi giao thức |
| Memory/disk alarms | Broker thiếu tài nguyên | Capacity planning, backpressure, queue limits có ý thức |

**Lưu ý:** `messages_ready=0` không chứng minh queue chưa từng có message; consumer có thể đã nhận/ack rất nhanh. Ngược lại, `messages_unacknowledged` cao không nhất thiết là mất dữ liệu: message có thể đang xử lý nhưng cần xem thời gian tồn tại của unacked.

### 10.2. Các giới hạn năng lực cần phối hợp

Một consumer có thể bị giới hạn đồng thời bởi:

- **Prefetch** — số delivery chưa ack mà broker được gửi tới consumer.
- **Concurrency** — số consumer/channel hoặc số worker xử lý thực tế của ứng dụng.
- **Database connection pool** — số transaction cùng lúc.
- **Rate limit của dịch vụ ngoài** — ví dụ API lập hóa đơn hoặc gửi email.
- **CPU/RAM ứng dụng** — thời gian parse JSON, giải nén và xử lý nghiệp vụ.
- **Broker resource limits** — memory/disk alarms, queue depth, độ bền/quorum replication.

Ví dụ nếu service có 4 consumer, mỗi consumer prefetch 20, ứng dụng có thể có **nhiều delivery in-flight** hơn số worker DB thực sự xử lý. Không tăng prefetch đến 1.000 khi chỉ có hai connection DB rồi suy luận throughput sẽ tăng tương ứng.

**Cách tiếp cận:** bắt đầu với prefetch/concurrency vừa phải, đo tốc độ ack, độ trễ và backlog, rồi hiệu chỉnh. Broker push chỉ phát huy tác dụng khi **consumer thực sự xử lý và xác nhận** các delivery ở tốc độ phù hợp.

### 10.3. Đặt tên queue/consumer và phân quyền

Queue dành riêng cho consumer group, ví dụ:

```text
exchange : lab.consume.commands
routing  : invoice.issue
queue    : lab.consume.invoice-jobs
consumer : billing-worker-01 (consumerTag để quan sát)
```

Giới hạn quyền theo nguyên tắc tối thiểu:

- Publisher cần quyền **write** trên exchange được phép và quyền khai báo topology nếu ứng dụng thực sự chịu trách nhiệm tạo tài nguyên.
- Consumer cần quyền **read** trên queue; không cần toàn quyền xóa mọi exchange/queue.
- Tài khoản quản lý topology có thể được cấp **configure** đúng tài nguyên theo thiết kế.
- Dùng **virtual host** để tách không gian tài nguyên và quyền; secrets không nằm trong Git.
- Với mạng không tin cậy, dùng TLS và quản lý credential theo từng dịch vụ.

Trong RabbitMQ, quyền được kiểm tra theo **vhost**, tên tài nguyên và thao tác. Nếu consumer bị `ACCESS_REFUSED` khi `basic.consume`, hãy kiểm tra quyền read đúng queue; đừng cấp quyền `.*` toàn bộ broker chỉ để giải quyết lỗi lab.

### 10.4. Kết nối, channel và callback thread

Khi triển khai Java Client:

1. Tái sử dụng connection hợp lý, tránh tạo **một connection mới cho mỗi message**.
2. Quản lý channel theo thread/lifecycle; không chia sẻ vô kỷ luật một channel giữa nhiều thread đang publish/ack.
3. Không để callback consumer bị kẹt quá lâu trong một tác vụ không có timeout; khi cần offload công việc, phải thiết kế lại cách ack/channel access.
4. Dùng heartbeat và recovery hợp lý; log consumer cancellation, channel shutdown, connection shutdown.
5. Khi scale, ưu tiên **nhiều consumer trên cùng queue cho cùng nhóm nhiệm vụ**; queue riêng nếu mỗi nhóm phải nhận một bản sao sự kiện.

**Consumer push không tự bảo đảm thứ tự xử lý nghiệp vụ khi có nhiều consumer, prefetch lớn hoặc retry/redelivery.** Nếu thứ tự rất quan trọng, cần thiết kế phân vùng khóa, một active consumer hoặc cơ chế serialization/sequence ở tầng ứng dụng; không chỉ dựa vào tên queue là FIFO.

## 11. Các lỗi thường gặp khi dùng `basic.consume`

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| `basic.consume` lỗi `404 NOT_FOUND` | Queue chưa được tạo trong vhost đang kết nối | Kiểm tra queueDeclare/topology, vhost đúng |
| `ACCESS_REFUSED` khi subscribe | User thiếu `read` trên queue | Kiểm tra regex quyền và user/vhost |
| Consumer subscribe thành công nhưng không nhận | Queue rỗng, routing sai hoặc message được consumer khác nhận | Kiểm tra exchange/binding, queue depth và consumer count |
| Queue `ready` còn nhiều nhưng callback không chạy | Consumer bị cancel, mất connection hoặc hết credit | Kiểm tra logs, channel/connection, unacked/prefetch |
| Unacked tăng nhưng không giảm | Callback kẹt hoặc quên ack | Kiểm tra thời điểm DB commit và mọi nhánh ack/nack |
| Message lặp vô hạn | Lỗi cố định nhưng requeue ngay | Phân loại lỗi, retry có giới hạn/DLQ |
| Message bị “mất” sau khi consumer crash | Dùng AMQP `autoAck=true` trước khi hoàn thành | Dùng manual ack phù hợp |
| Channel đóng với `unknown delivery tag` | Ack sai channel, sai tag, double-ack hoặc `multiple` sai | Ack đúng tag trên channel nhận; tránh double-ack |
| Chỉ một instance nhận rất nhiều message | Prefetch/concurrency không cân bằng hoặc worker khác chậm | Điều chỉnh prefetch, đo throughput và fairness |
| Cùng một event gây hai hóa đơn | Message redelivery hoặc publisher gửi lại | Idempotency theo event ID/khóa nghiệp vụ |
| Consumer bị cancel khi queue bị xóa | Topology bị thay đổi | Phục hồi queue/binding có kiểm soát và re-subscribe |
| Spring listener ném lỗi rồi queue không tiến | Error handler/requeue loop hoặc dữ liệu luôn sai | Cấu hình retry/backoff/DLQ, giám sát error count |

### 11.1. Kiểm tra theo lớp thay vì đoán

Khi “publisher báo đã gửi nhưng consumer không thấy”:

1. **Publisher:** có publisher confirms? Có basic.return/unroutable không?
2. **Topology:** exchange/queue/binding/routing key có khớp? Đúng vhost?
3. **Queue:** có `ready`/`unacked`? Có TTL/overflow/DLX làm message rời queue?
4. **Subscription:** `basic.consume-ok` đã nhận chưa? Consumer tag còn tồn tại không?
5. **Flow control:** prefetch đã đầy vì delivery chưa ack không?
6. **Ứng dụng:** callback có chạy? JSON/schema có parse được? DB/API có chậm hoặc lỗi không?
7. **Xác nhận:** ack/nack có đi trên đúng channel và delivery tag không?

Một lỗi ở **exchange/binding** không được sửa bằng cách tăng số consumer; một lỗi **quên ack** không được sửa bằng cách publish lại liên tục.

## 12. Bài thực hành tự kiểm tra

### Bài 1 — Quan sát broker push

Chạy `InvoiceJobConsumer` trước, khi queue chưa có message. Sau đó dùng `InvoiceJobPublisher` gửi một job.

**Kết quả kỳ vọng:** consumer đăng ký trước, sau đó callback được gọi khi broker có message. Không cần vòng lặp polling `basicGet`.

### Bài 2 — Quan sát ready/unacked

Trong một consumer lab riêng, thêm thao tác giả lập xử lý tốn thời gian trước `basicAck`, đặt `basicQos(2)` rồi publish nhiều message.

**Quan sát:** broker chỉ đẩy một số message chưa ack tới consumer này theo giới hạn prefetch; những message khác ở trạng thái ready. Khi ack, broker có thể đẩy thêm. Đừng dùng bài này trên queue production hoặc cố ý tạo backlog lớn mà không biết giới hạn.

### Bài 3 — Hai consumer cùng queue

Chạy hai instance Billing consumer với cùng queue `lab.consume.invoice-jobs` rồi publish 10 event ID khác nhau.

**Câu hỏi:** mỗi instance có nhận đủ cả 10 event không? 

**Đáp án:** Không. Các instance cùng nhóm cạnh tranh nhận delivery, tổng số job được phân phối theo khả năng nhận và điều kiện broker. Để hai nhóm nghiệp vụ độc lập cùng nhận mọi event, phải có queue riêng cho mỗi nhóm.

### Bài 4 — Lỗi schema và reject

Publish một body không phải JSON nhưng property `contentType=application/json`. Consumer cố parse và không được requeue vô hạn.

**Kết quả mong đợi:** lỗi được phân loại là không hợp lệ, có log an toàn/metric; nếu đã cấu hình DLX, message được dead-letter theo cơ chế phù hợp. Nếu chưa có DLX, cần hiểu `basicReject(tag, false)` có thể loại message.

### Bài 5 — Mất kết nối sau commit

Giả lập Billing đã ghi `eventId=evt-101` vào database nhưng chưa gửi ack thì kết nối mất. Khi message được giao lại, chạy nhánh kiểm tra processed-event trước khi lập hóa đơn.

**Kết quả mong đợi:** không lập hóa đơn trùng, delivery được ack an toàn sau khi xác nhận trạng thái nghiệp vụ.

### Bài 6 — So sánh Spring AUTO với AMQP autoAck

Trong Spring listener, đặt `acknowledge-mode: auto` và cố ý ném exception khi xử lý một message thử. So sánh với consumer Java Client dùng `autoAck=true`.

**Kết quả cần giải thích:** Spring AUTO áp dụng chính sách ack/nack sau lời gọi listener; còn AMQP `autoAck=true` không chờ callback nghiệp vụ trả về. Việc message có bị requeue/DLQ trong Spring phụ thuộc cấu hình container, retries và policies.

## 13. Câu hỏi ôn tập nhanh

**Câu 1.** Khi queue đang rỗng, `basic.consume` có tự kết thúc subscription không?

**Đáp án:** Không. Consumer tiếp tục đăng ký; broker có thể gửi delivery mới khi queue có message và consumer còn khả năng nhận.

**Câu 2.** `basic.consume` khác `basic.get` ở điểm chính nào?

**Đáp án:** `basic.consume` tạo subscription dài hạn để broker push; `basic.get` là một lần yêu cầu lấy message, ứng dụng phải polling nếu muốn nhận liên tục.

**Câu 3.** `consumerTag` và `deliveryTag` có phải cùng một giá trị?

**Đáp án:** Không. Consumer tag định danh subscription; delivery tag định danh delivery trên channel để ack/nack/reject.

**Câu 4.** `basicQos(5)` có nghĩa broker chỉ được gửi 5 message trong suốt đời consumer?

**Đáp án:** Không. Nó giới hạn số delivery **chưa ack đồng thời** theo semantics prefetch; khi ack, broker có thể gửi thêm.

**Câu 5.** Nếu dùng AMQP `autoAck=true` và process crash trước khi ghi DB, broker có tự biết việc ghi DB thất bại không?

**Đáp án:** Không. Do đó không dùng no-ack cho tác vụ nghiệp vụ cần bảo vệ khi xử lý lỗi.

**Câu 6.** Nếu consumer ack xong rồi callback khác cần cùng message, có dùng lại queue đó được không?

**Đáp án:** Một queue chung không cung cấp bản sao riêng cho mọi nhóm. Nếu hai dịch vụ phải nhận cùng sự kiện, cần queue/binding riêng theo consumer group.

**Câu 7.** Vì sao `basicNack(tag, false, true)` không phải giải pháp retry phù hợp cho mọi lỗi?

**Đáp án:** Nó có thể requeue ngay và tạo vòng lặp nóng với lỗi vĩnh viễn. Cần phân loại lỗi, backoff, giới hạn retry và DLQ.

**Câu 8.** Spring AMQP `acknowledge-mode: auto` có giống AMQP `autoAck=true` không?

**Đáp án:** Không. Spring AUTO thường xác nhận delivery sau khi listener thành công, không phải ack ngay khi broker giao.

**Câu 9.** `basicCancel(consumerTag)` có xóa queue không?

**Đáp án:** Không. Nó hủy consumer subscription; queue vẫn tồn tại theo thuộc tính và vòng đời tài nguyên.

**Câu 10.** Vì sao nhận được cờ `redeliver=false` không bảo đảm event ID chưa từng được xử lý?

**Đáp án:** Publisher có thể publish trùng cùng event ID thành message mới. Cần idempotency ở tầng nghiệp vụ, không suy luận uniqueness từ cờ redeliver.

## 14. Tài liệu tham khảo

Để đối chiếu các chi tiết phụ thuộc phiên bản:

- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer registrations, tags, acknowledgements, prefetch và cancellation.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.nack`, delivery tags, publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): RabbitMQ áp dụng prefetch theo consumer.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicConsume`, callbacks, concurrency và recovery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering và cấu hình DLX.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `@RabbitListener`, acknowledgement mode, concurrency và error handling.

## 15. Tổng kết

**`basic.consume` là API đăng ký consumer dài hạn**, không phải lời gọi lấy một message rồi kết thúc. Với AMQP 0-9-1, RabbitMQ **chủ động đẩy `basic.deliver`** tới consumer đã đăng ký khi queue có message, consumer còn credit và connection/channel còn hoạt động. Ứng dụng nhận delivery qua callback, giải mã `byte[]`, xử lý nghiệp vụ và gửi acknowledgement theo chính sách.

Để dùng broker push đáng tin cậy, cần phối hợp **manual ack, prefetch, concurrency, consumer lifecycle, idempotency, phân loại lỗi, retry/dead-letter và giám sát queue**. Java Client cho phép làm việc trực tiếp với `basic.consume` và channel; Spring AMQP cung cấp `@RabbitListener`/listener container quản lý nhiều chi tiết nhưng **không thay thế trách nhiệm** validate schema, commit dữ liệu, xử lý trùng, bảo mật và vận hành RabbitMQ cluster.
