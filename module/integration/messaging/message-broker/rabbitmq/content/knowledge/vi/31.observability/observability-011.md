# Tracing, firehose và chi phí quan sát nội dung thông điệp

Khi một sự kiện `OrderCreated` được publish vào RabbitMQ nhưng service Email không nhận được, có rất nhiều khả năng: publisher gửi sai exchange, routing key không khớp binding, message đã hết TTL, consumer nhận rồi NACK, hoặc listener đã xử lý nhưng lỗi ghi database. Chỉ xem số `messages_ready` của queue không đủ để phân biệt các tình huống ấy. Người phát triển thường muốn **xem đường đi của một message**, nhưng thao tác “bật tracing để thấy tất cả message” trong môi trường thật có thể tạo bản sao **payload chứa dữ liệu nhạy cảm** và thêm một lượng tải khổng lồ.

Trong chương **Quan sát hệ thống** của module RabbitMQ, bài này phân biệt hai khái niệm hay bị gọi chung là *tracing*: **distributed tracing ở tầng ứng dụng** (Micrometer/OpenTelemetry với trace ID, spans và propagation context) và **RabbitMQ Firehose tracing** (broker tạo bản tin chẩn đoán chứa metadata và có thể nguyên **message body**). Ta sẽ thiết kế cách quan sát an toàn luồng exchange → binding → queue → consumer, hướng dẫn bật/tắt firehose theo node/vhost, phân tích nội dung trace và chi phí CPU, disk, network, dữ liệu nhạy cảm, đồng thời thực hành qua Java Client và Spring AMQP.

Điểm cần nhớ ngay: **không nên bật Firehose toàn cluster vô thời hạn để thay cho metrics, log và distributed traces**. Công cụ này phù hợp với **debug giới hạn thời gian/phạm vi**. Với hệ thống tích hợp bất đồng bộ sử dụng publisher confirms, consumer acknowledgements, retry/DLQ và quorum queues, bằng chứng nghiệp vụ cuối cùng vẫn cần đến application logs, tracing context và trạng thái dữ liệu, không được suy diễn chỉ từ sự kiện `publish` hoặc `deliver` của firehose.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác nhau giữa **metrics**, **broker logs**, **distributed traces**, **Firehose message tracing** và **business audit**.
2. Mô tả cách RabbitMQ Firehose gửi event tới exchange hệ thống `amq.rabbitmq.trace` với routing key `publish.{exchange}` hoặc `deliver.{queue}`.
3. Đọc headers `exchange_name`, `routing_keys`, `properties`, `node`, `redelivered` và hiểu **body trace là body của message gốc**.
4. Sử dụng `rabbitmqctl trace_on -p /` và `trace_off` có chủ đích theo **node/vhost**; hiểu firehose state không được giữ qua restart.
5. Phân biệt Firehose có sẵn trong broker với plugin `rabbitmq_tracing` cung cấp GUI và lưu trace dạng text/JSON.
6. Tạo trace queue/bindings rồi nhận trace bằng RabbitMQ Java Client trong **lab cục bộ với payload giả**.
7. Dùng Micrometer Observation/OpenTelemetry với Spring Boot/Spring AMQP để nối publisher và listener qua trace context mà **không** thu nguyên body.
8. Ước lượng lưu lượng/chi phí trace theo publish rate, fanout, redelivery và kích thước payload; tránh queue trace tồn đọng.
9. Áp quy tắc bảo vệ PII, credentials, token, thanh toán, quyền truy cập, retention, sampling và quy trình dọn dữ liệu chẩn đoán.
10. Thiết kế runbook điều tra `NO_ROUTE`, consumer chậm, retry, redelivery, failover và kiểm tra khi nào **không nên dùng Firehose**.

## 2. “Tracing” có ít nhất hai nghĩa quan trọng

| Công cụ/cấp | Nó quan sát điều gì? | Có body message theo mặc định? | Mục đích chính |
|---|---|---|---|
| **RabbitMQ metrics** | Queue depth, publish/deliver/ACK rates, unroutable, connections, alarms | **Không** | Capacity, SLO, xu hướng, cảnh báo |
| **RabbitMQ broker logs** | Connection, authentication/authorization failures, channel errors và sự kiện broker | **Không log mỗi message** | Sự cố hạ tầng và quyền |
| **OpenTelemetry/Micrometer distributed tracing** | Các **spans** của publisher, consumer, DB, HTTP cùng trace context | **Không cần body** | Tương quan các bước của một yêu cầu/sự kiện |
| **RabbitMQ Firehose** | Bản tin phụ khi message được publish hoặc deliver | **Có thể chứa toàn bộ body** | Debug luồng message ở tầng broker |
| **Plugin `rabbitmq_tracing`** | Giao diện/quy trình ghi Firehose ra file text hoặc JSON | **Có thể chứa body** | Lưu/đọc traffic phục vụ chẩn đoán |
| **Business audit/outbox/inbox** | Event ID, entity, kết quả nghiệp vụ, trạng thái gửi/xử lý | Do ứng dụng chủ động thiết kế | Bằng chứng nghiệp vụ, idempotency, đối soát |

**Firehose không tự sinh một cây spans phân tán**, không theo dõi thời gian thực thi SQL, không biết business transaction đã commit và không phải hệ thống lưu dấu vết tuân thủ pháp lý. Ngược lại, một OpenTelemetry span bình thường không tự mang message payload để bạn đối chiếu JSON hàng trăm KB.

```mermaid
flowchart LR
    HTTP["HTTP: POST /orders"] --> P["Order Service\nProducer span"]
    P -->|"AMQP publish + trace context"| EX["Exchange orders.events"]
    EX -->|"routing key"| Q["Queue orders.created.q"]
    Q --> C["Email Service\nConsumer/processing span"]
    C --> DB["Email audit DB"]
    P -.-> OTEL["OpenTelemetry collector\ntraceId, spans, timing"]
    C -.-> OTEL
    EX -.->|"Firehose publish event"| T["amq.rabbitmq.trace"]
    Q -.->|"Firehose deliver event"| T
    T --> S["Trace queue/file\nmay contain payload"]
```

Trong một luồng hoàn chỉnh, việc bật **một loại telemetry không thay thế toàn bộ** các loại còn lại. Khi nghi ngờ định tuyến sai, bắt đầu từ metrics/returns/topology. Khi nghi ngờ độ trễ xử lý nghiệp vụ, bắt đầu từ consumer spans/DB metrics. Chỉ bật Firehose khi cần nhìn vào sự kiện AMQP thật mà cách quan sát ít xâm nhập hơn không đủ.

## 3. Bản chất của RabbitMQ Firehose

RabbitMQ có một **Firehose Tracer** tích hợp sẵn, mặc định **không bật**. Khi operator bật tính năng này trên một **node và vhost cụ thể**, broker tạo thông báo chẩn đoán cho:

- **Publish**: message đi vào node theo đường publish.
- **Deliver**: message được broker giao ra consumer theo đường delivery.

Các thông báo này được gửi qua **topic exchange hệ thống** `amq.rabbitmq.trace` trong **vhost liên quan**, và có thể có body bằng body của message gốc. Firehose cung cấp một góc nhìn gần với lưu lượng qua broker, bao gồm cả delivery **chưa ACK**.

**Hệ quả về ý nghĩa:**

- Thấy `publish.*` cho một message **không chứng minh** nó đã route vào queue mong đợi.
- Thấy `deliver.*` cho message **không chứng minh** consumer đã ACK hoặc commit database.
- Không thấy một trace event **không tự chứng minh** message chưa tồn tại: tracing có thể chưa bật ở node xử lý, queue capture chưa bind, consumer trace bị nghẽn hoặc data đã hết hạn.
- **Một message gốc có thể tạo nhiều trace events**: một publish và nhiều deliveries tới các queue/consumer khác nhau; redelivery có thể tạo thêm events.
- Bật tracer trên một node **không đồng nghĩa** thu đủ các thao tác xử lý trên mọi node khác của cluster.

### Firehose có sẵn khác với `rabbitmq_tracing` plugin

| Thành phần | Cần plugin riêng? | Nó làm gì? |
|---|---|---|
| **Firehose** | Tính năng tích hợp broker | Khi bật, đưa trace messages vào `amq.rabbitmq.trace` |
| **`rabbitmq_tracing`** | Cần enable nếu dùng GUI | Tạo giao diện trace trong Management, ghi trace ra **file** text/JSON |
| **Management plugin** | Cần nếu dùng Management UI/API | Xem cấu hình và điều khiển giao diện theo quyền |
| **OpenTelemetry collector** | Hệ thống độc lập ở tầng ứng dụng/telemetry | Nhận spans, không có nghĩa broker Firehose đã bật |

Bạn có thể dùng Firehose trực tiếp **không cần plugin `rabbitmq_tracing`**, bằng cách tự bind trace queue tới exchange hệ thống rồi consume bằng AMQP Client. Ngược lại, chỉ cài plugin không làm mọi message automatically trở thành một distributed trace có traceId.

## 4. Trace exchange và routing keys

RabbitMQ gửi Firehose message tới exchange:

```text
amq.rabbitmq.trace  # built-in topic exchange của vhost
```

Routing key của trace event có hai nhóm:

```text
publish.<exchange-name>  # message được publish vào exchange
deliver.<queue-name>     # message được deliver cho consumer từ queue
```

Ví dụ:

| Message gốc | Trace routing key | Đọc thế nào? |
|---|---|---|
| Publish vào `orders.events` | `publish.orders.events` | Broker thấy một publish tới exchange đó |
| Deliver từ `orders.email.q` | `deliver.orders.email.q` | Một delivery từ queue tới consumer |
| Deliver lần nữa sau NACK/reconnect | `deliver.orders.email.q` | Có thể có thêm trace event, xem header `redelivered` |
| Publish vào default exchange | `publish.` | Tên exchange AMQP là chuỗi rỗng |

Vì exchange này là **topic exchange**, binding patterns dùng quy tắc **`*` khớp một từ, `#` khớp từ 0 trở lên** tách bởi dấu chấm, không phải regex:

| Binding key của trace queue | Bao phủ | Rủi ro |
|---|---|---|
| `publish.orders.events` | Publish vào đúng exchange có tên `orders.events` | Hẹp, phù hợp debug |
| `deliver.orders.email.q` | Deliver từ đúng queue `orders.email.q` | Hẹp, phù hợp debug |
| `publish.#` | Tất cả publish trace events được Firehose tạo trong phạm vi tracer | Có thể rất lớn |
| `deliver.#` | Tất cả deliver trace events trong phạm vi tracer | Có thể lớn hơn publish do fanout/redelivery |
| `#` | Mọi trace events | **Không dùng mặc định trên production** |

**Lưu ý quan trọng:** Binding chỉ lọc **bản sao được route tới trace queue của bạn**. Việc bật Firehose có thể khiến broker **tạo trace events cho toàn bộ traffic của node/vhost** trước khi routing lọc theo binding. Vì thế binding hẹp **giảm dữ liệu bạn tiêu thụ/lưu**, nhưng **không đảm bảo giảm tương ứng chi phí thu thập ở broker**; không nên quảng bá binding hẹp như sampling thực sự của Firehose.

## 5. Header và body của trace message

Trace message có **routing key ở trên**, headers chứa thông tin của message gốc và **body có thể là payload gốc nguyên vẹn**.

| Header của trace event | Giá trị/ý nghĩa | Lưu ý |
|---|---|---|
| `exchange_name` | Tên exchange được publish ban đầu | Giúp đối chiếu exchange/routing |
| `routing_keys` | Mảng routing key, có thể gồm `CC/BCC` headers | Có thể chứa thông tin nhạy cảm do ứng dụng thiết kế |
| `properties` | Bảng properties của message gốc | Message ID, correlation ID, headers và metadata khác |
| `node` | Erlang node đã tạo trace event | Quan trọng khi cluster có nhiều node |
| `redelivered` | Cờ delivery được giao lại, áp dụng cho deliver traces | **Không** là số lần xử lý nghiệp vụ thất bại |
| **Body** | Nội dung body của message gốc | **Nguy cơ lộ PII, token, secrets, thông tin thanh toán** |

Giả sử payload gốc chỉ là:

```json
{"eventId":"evt-demo-101","orderId":"O-DEMO-101","status":"CREATED"}
```

Khi Firehose đang chạy, trace queue có thể nhận một publish event và một hoặc nhiều deliver events, mỗi event kèm **bản sao nội dung trên**. Trong hệ thống thực tế, payload còn có thể chứa tên khách hàng, email, địa chỉ hoặc token: **ghi ra file trace cũng là một thao tác lưu dữ liệu nhạy cảm**, dù người vận hành gọi đó là “debug”.

### Firehose không quan sát đủ vòng đời ACK

Ví dụ:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant T as Firehose Trace Queue
    participant C as Consumer
    participant DB as Business DB
    P->>R: basic.publish(evt-101)
    R->>T: publish.orders.events + payload
    R->>C: basic.deliver(evt-101)
    R->>T: deliver.orders.email.q + payload
    C->>DB: xử lý, ghi business state
    DB-->>C: commit thành công
    C->>R: basic.ack
    Note over T: Firehose không sinh mặc định event "business DB committed"
```

Firehose không tự theo dõi `basic.ack` của consumer thành một log nghiệp vụ hoàn chỉnh. Muốn chứng minh handler thành công, dùng consumer application trace/log, transaction DB, eventId/idempotency và ACK metrics. Tương tự, publisher confirm cần được **đo riêng** ở publisher/channel; Firehose publish event không thay confirm outcome.

## 6. Phạm vi bật Firehose và trách nhiệm của operator

Theo tài liệu RabbitMQ, Firehose được bật/tắt **theo node, theo vhost**. Trên một node:

```bash
# Ví dụ CHỈ broker thử nghiệm hoặc incident đã được duyệt.
rabbitmqctl trace_on -p /

# Tắt ngay khi xong:
rabbitmqctl trace_off -p /
```

Muốn chỉ định node từ nơi chạy CLI có quyền Erlang cookie:

```bash
rabbitmqctl -n rabbit@mq-a trace_on -p orders-dev
rabbitmqctl -n rabbit@mq-a trace_off -p orders-dev
```

**Không bật trên cả cluster do thói quen**. Nếu chỉ điều tra một luồng trên `mq-a`, không có lý do mặc định phải kích hoạt tất cả nodes. Ngược lại, nếu điều tra traffic phân bố qua `mq-b` và `mq-c`, bật riêng node A có thể bỏ lỡ phần lưu lượng trên nodes khác — nên đánh giá phạm vi có chủ đích, luôn tính rủi ro dữ liệu.

Firehose state **không persistent**: sau restart broker, tracer mặc định **off**. Vì vậy nếu không thấy trace sau restart, cần kiểm tra trạng thái và quy trình bật; đừng tự động bật lại vô hạn khi chưa đánh giá tác động.

### Thứ tự thao tác an toàn

1. Chọn node/vhost, lý do incident và thời điểm tắt.
2. Provision một **trace queue riêng** trong vhost, với quyền tiếp cận tối thiểu.
3. Bind queue vào `amq.rabbitmq.trace` bằng routing key **hẹp**, và khởi chạy consumer trace có giới hạn.
4. Xác minh consumer có thể nhận trace một message **giả** và hệ thống đủ dung lượng lưu.
5. Chỉ khi sẵn sàng mới chạy `trace_on` trên node/vhost đã định.
6. Tái hiện lỗi **trong thời gian ngắn**, ghi timestamp/trace metadata cần thiết.
7. Chạy **`trace_off` kể cả khi quá trình debug thất bại**.
8. Dừng consumer, xóa/expire trace queue/file theo retention, đối soát phần nội dung nhạy cảm đã thu.

**Đừng dùng Firehose như một công cụ “read-only không tác động môi trường”**: nó tạo thêm message, routing, queue backlog và bản sao payload trên broker.

## 7. Lab an toàn: chạy RabbitMQ cục bộ, không chứa dữ liệu thật

Mục tiêu: bắt **một publish trace** và **một deliver trace** cho sự kiện giả `evt-demo-101`, so sánh với message business đã được consumer ACK. Lab dùng một node nên không có sự mập mờ về node phát trace.

### 7.1. Khởi động RabbitMQ Management image

```bash
# Dành riêng cho máy lab. Các cổng host chỉ bind loopback.
docker run --rm -d \
  --name rabbitmq-trace-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -e RABBITMQ_DEFAULT_USER=trace_lab_user \
  -e RABBITMQ_DEFAULT_PASS=trace_lab_local_only \
  rabbitmq:4-management

# Xác minh broker sẵn sàng.
docker exec rabbitmq-trace-lab rabbitmq-diagnostics status
docker exec rabbitmq-trace-lab rabbitmq-diagnostics listeners
```

Management UI ở `http://127.0.0.1:15673`; AMQP trên host là `127.0.0.1:5673`. Mật khẩu trên là **mật khẩu minh họa yếu, chỉ cho container dùng riêng**, không được dùng cho cluster/shared host/production. Trong hệ thống thật, dùng TLS, secret manager, giới hạn Management network và account được phân quyền cụ thể.

**Chưa bật Firehose vội.** Cần chuẩn bị trace queue và consumer trước.

### 7.2. Chuẩn bị project Java Client

Ứng dụng Java 17+ cần dependency `com.rabbitmq:amqp-client`. Ví dụ Maven (chọn phiên bản phù hợp từ dependency management/BOM của dự án, không ghim version lỗi thời từ bài học):

```xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
  <!-- Version được quản lý bởi BOM/dependencyManagement của dự án -->
</dependency>
```

Tạo class `FirehoseLab.java`. Code dùng **một connection với ba channels riêng** để tách publisher, consumer business và consumer trace. Chỉ gửi payload giả, không ghi payload nhạy cảm.

```java
package example.rabbitobservability;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class FirehoseLab {
    private static final String EXCHANGE = "obs.lab.exchange";
    private static final String QUEUE = "obs.lab.queue";
    private static final String ROUTING = "created";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setPort(5673);
        factory.setVirtualHost("/");
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("firehose-lab");
             Channel setup = connection.createChannel();
             Channel traceConsumer = connection.createChannel()) {

            // Topology business chỉ dùng cho môi trường demo.
            setup.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, false);
            setup.queueDeclare(QUEUE, false, false, false, null);
            setup.queueBind(QUEUE, EXCHANGE, ROUTING);

            // amq.rabbitmq.trace là system topic exchange:
            // không cần tự khai báo exchange này.
            String traceQueue = traceConsumer.queueDeclare(
                    "", false, true, true, null).getQueue();
            traceConsumer.queueBind(
                    traceQueue, "amq.rabbitmq.trace",
                    "publish." + EXCHANGE);
            traceConsumer.queueBind(
                    traceQueue, "amq.rabbitmq.trace",
                    "deliver." + QUEUE);

            CountDownLatch traceEvents = new CountDownLatch(2);
            CountDownLatch businessDelivered = new CountDownLatch(1);

            traceConsumer.basicConsume(
                    traceQueue,
                    true,  // auto-ACK chỉ cho TRACE queue disposable.
                    (tag, delivery) -> {
                        String routing = delivery.getEnvelope().getRoutingKey();
                        Map<String, Object> headers =
                                delivery.getProperties().getHeaders();
                        Object node = headers == null
                                ? "unknown" : headers.get("node");

                        // Chỉ log metadata; KHÔNG in body trong production.
                        System.out.printf(
                                "TRACE routing=%s node=%s bytes=%d%n",
                                routing, node, delivery.getBody().length);
                        traceEvents.countDown();
                    },
                    cancelledTag -> {});

            System.out.println(
                    "Trace queue/bindings READY. Turn firehose ON, "
                  + "then press Enter to publish a SYNTHETIC event.");
            System.in.read(); // Cần chạy với console tương tác.

            // Tạo publisher/consumer channels SAU khi đã bật firehose.
            // Việc này cũng tránh khác biệt theo version trong cách
            // channel mới nhận trạng thái tracing của broker.
            try (Channel publisher = connection.createChannel();
                 Channel businessConsumer = connection.createChannel()) {

                businessConsumer.basicConsume(
                        QUEUE,
                        false, // manual ACK sau xử lý message giả.
                        (tag, delivery) -> {
                            String fakePayload = new String(
                                    delivery.getBody(), StandardCharsets.UTF_8);
                            System.out.println("BUSINESS DEMO: " + fakePayload);
                            businessConsumer.basicAck(
                                    delivery.getEnvelope().getDeliveryTag(),
                                    false);
                            businessDelivered.countDown();
                        },
                        cancelledTag -> {});

                publisher.confirmSelect();
                byte[] body = ("eventId=evt-demo-101;orderId=O-DEMO-101")
                        .getBytes(StandardCharsets.UTF_8);
                publisher.basicPublish(
                        EXCHANGE, ROUTING, true,
                        MessageProperties.TEXT_PLAIN, body);
                publisher.waitForConfirmsOrDie(5_000);

                boolean delivered = businessDelivered.await(
                        5, TimeUnit.SECONDS);
                boolean observed = traceEvents.await(
                        5, TimeUnit.SECONDS);

                System.out.println("Business delivered/acked=" + delivered);
                System.out.println("Two trace events observed=" + observed);
                System.out.println(
                        "Now turn firehose OFF using rabbitmqctl trace_off.");
            }
        }
    }
}
```

**Tại sao cần ba channels?** RabbitMQ Java Client channels không nên bị sử dụng bất cẩn đồng thời từ nhiều thread. Với ví dụ này, publisher publish/confirm trên channel riêng, business callback ACK trên consumer channel riêng và trace callback dùng channel riêng. Mỗi callback chỉ thực hiện việc nhỏ, không đưa database transaction hay tải I/O nặng vào trace callback.

**Cảnh báo về `System.in.read()`:** đây là bước đồng bộ thủ công để **bạn** bật Firehose sau khi bindings đã tồn tại. Nếu chạy qua IDE hoặc CI không có stdin tương tác, thay bằng cơ chế phối hợp test riêng; không tạo vòng chờ vô hạn trên server thật.

### 7.3. Thứ tự chạy chính xác

1. Trong terminal chạy Java, cung cấp biến môi trường `RABBITMQ_USERNAME=trace_lab_user`, `RABBITMQ_PASSWORD=trace_lab_local_only` **chỉ cho lab**; không đưa password production vào CLI history.
2. Chạy `FirehoseLab` và nhìn dòng **Trace queue/bindings READY**.
3. Trong terminal thứ hai, bật Firehose trên broker **lab**:

   ```bash
   docker exec rabbitmq-trace-lab rabbitmqctl trace_on -p /
   ```

4. Quay lại terminal Java, nhấn **Enter** để phát message giả; mong đợi hai dòng `TRACE` với routing `publish.obs.lab.exchange` và `deliver.obs.lab.queue`.
5. Tắt Firehose **ngay** sau khi thử:

   ```bash
   docker exec rabbitmq-trace-lab rabbitmqctl trace_off -p /
   ```

6. Đóng ứng dụng. Trace queue được tạo **exclusive + auto-delete**, được broker loại bỏ khi connection kết thúc. Exchange/queue business lab tạm vẫn ở container; dừng container disposable khi không cần.

```bash
docker stop rabbitmq-trace-lab
```

Vì container chạy với `--rm` và không gắn volume bền vững, broker data lab bị dọn theo container. **Đừng chạy các lệnh dừng/xóa trên broker production.**

### 7.4. Kết quả dự kiến và ngoại lệ

```text
Trace queue/bindings READY. Turn firehose ON, then press Enter...
TRACE routing=publish.obs.lab.exchange node=rabbit@... bytes=37
BUSINESS DEMO: eventId=evt-demo-101;orderId=O-DEMO-101
TRACE routing=deliver.obs.lab.queue node=rabbit@... bytes=37
Business delivered/acked=true
Two trace events observed=true
Now turn firehose OFF using rabbitmqctl trace_off.
```

Thứ tự log của hai trace callbacks và business callback **có thể khác**, vì các channels và worker threads xử lý bất đồng bộ. Số byte/body trên chỉ mang tính minh họa; số thực tế phải dựa vào payload code đang chạy. Nếu `observed=false`, xem mục troubleshooting, **đừng kết luận message business bị mất** khi `businessDelivered=true`.

### 7.5. Đọc headers và body mà không rò dữ liệu

Đối với **payload giả của lab**, có thể in:

```java
String syntheticBody = new String(
        delivery.getBody(), StandardCharsets.UTF_8);
System.out.println("SYNTHETIC PAYLOAD=" + syntheticBody);
```

Không copy thay đổi này sang consumer trace production. Trong môi trường thật, mặc định **không in body hoặc properties headers** có thể chứa secrets; chỉ ghi trace routing key, node, event timestamp, payload byte length và correlation ID **đã được kiểm soát** theo chính sách an toàn dữ liệu.

## 8. Nếu muốn ghi file: plugin rabbitmq_tracing

Plugin `rabbitmq_tracing` là tiện ích mở rộng Management UI dựa trên Firehose. Bật plugin trên môi trường test có Management plugin:

```bash
docker exec rabbitmq-trace-lab \
  rabbitmq-plugins enable rabbitmq_tracing
```

Sau đó mở Management UI, tìm mục Tracing (vị trí menu có thể khác theo version, thường nằm dưới **Admin**), tạo **trace definition** cho vhost/pattern phù hợp rồi xem/đọc file log trace. Các định dạng được plugin hỗ trợ gồm text và JSON.

**Sự khác biệt về trách nhiệm:**

- **Firehose** phát trace messages vào exchange hệ thống; có thể tự viết consumer như mục 7.
- **Plugin** cung cấp cơ chế quản lý trace và **ghi ra file** để con người đọc/điều tra.
- **Trace file không phải broker log mặc định.** Hạn lưu trữ, vị trí file, quyền truy cập và cách dọn phải được quản trị riêng.
- **Không giả định bật plugin là an toàn hơn**: nếu file chứa message body, rủi ro PII/secret và áp lực I/O vẫn còn.
- Khi bật thông qua plugin, kiểm tra trạng thái Firehose/node/vhost và cấu hình trace của plugin để tránh mở nhiều đường capture hơn dự định.

Với trace dài/khối lượng lớn, phải cẩn thận với plugin ghi file: nếu tốc độ nhận trace lớn hơn tốc độ ghi file, **trace queue backlog có thể tăng** và sử dụng disk/memory của broker. Không dùng plugin làm bộ lưu lịch sử tất cả message của ứng dụng production.

### Chọn hướng capture

| Nhu cầu | Hướng nên chọn | Vì sao |
|---|---|---|
| Debug vài events giả trên laptop | Tạo queue trace + Java consumer | Dễ giới hạn phạm vi/biết chính xác dữ liệu |
| QA lưu file ngắn có kiểm soát | Plugin `rabbitmq_tracing` | Có UI, file text/JSON |
| Production cần theo dõi throughput lâu dài | Prometheus/Management metrics | Không tạo bản sao payload |
| Truy vết đường đi nghiệp vụ qua services | OpenTelemetry/Micrometer | Correlate spans, ít dữ liệu nhạy cảm hơn |
| Audit từng quyết định kinh doanh | Outbox/inbox + event ID + business DB logs | Có bằng chứng domain/transaction |

## 9. Điều Firehose không bảo đảm

| Bạn thấy trong trace | Điều có thể kết luận | Điều **không** được kết luận |
|---|---|---|
| `publish.orders.events` | Broker phát hiện một lần publish trên node/vhost được bật | Publish đã được confirm ACK; đã route đúng |
| `deliver.orders.email.q` | Broker giao một delivery ra consumer | Consumer ACK; email đã gửi thành công |
| `redelivered=true` | Đây là một delivery được đánh dấu giao lại | Số lần thất bại nghiệp vụ chính xác |
| Không có `deliver.*` | Không thấy delivery trong cửa sổ capture | Chắc chắn không có consumer hoặc message đã mất |
| Body trace trùng body gốc | Có payload copy trong trace | Mọi bước retry/transform đều bảo toàn body |
| File trace có hai events | Capture ghi được hai traces | Chỉ có đúng hai business events trong toàn cluster |

Firehose chỉ có các nhóm publish/deliver mà tài liệu mô tả, **không cung cấp timeline đầy đủ của** `basic.ack`, `basic.nack`, publisher confirm, message persistence, transaction DB và side effects. Với retry, một message có thể vừa có trace publish, lại có trace deliver, tiếp tục được requeue/redeliver và cuối cùng dead-letter; **không suy ra nguyên nhân retry chỉ bằng đếm trace lines**.

### Khi tracing phát hiện “có publish, không thấy deliver”

Các khả năng bao gồm:

1. Routing key không khớp binding nên exchange không chuyển vào queue.
2. Queue có message Ready nhưng không có consumer, consumer prefetch full hoặc queue không available.
3. Message đã bị TTL/overflow/drop hoặc dead-letter trước lúc deliver.
4. Firehose bật ở **node khác** với nơi delivery được tạo; trace queue không bind `deliver.*` cần thiết.
5. Trace consumer/file writer bị nghẽn hoặc dữ liệu trace bị expire/dropped theo policy.

**Quy trình đúng:** kiểm tra publisher confirms + mandatory returns, exchange/binding definitions, queue Ready/Unacked, consumers, TTL/DLX, node/leader health, rồi mới cân nhắc bổ sung capture.

## 10. Distributed tracing: theo dõi xử lý mà không sao chép body

Trong kiến trúc microservices, distributed tracing trả lời những câu hỏi khác Firehose:

- Request HTTP nào dẫn tới event `OrderCreated`?
- Publisher mất bao lâu để đưa event cho RabbitMQ Client?
- Message nằm trong queue bao lâu, và listener bắt đầu xử lý khi nào?
- Handler đã gọi service Thanh toán/Email, truy vấn database nào, bước nào chậm?
- Khi retry hoặc redelivery, các lần xử lý có liên hệ với cùng business event không?

Một distributed trace gồm các **spans** và quan hệ **parent-child hoặc links**; mỗi span có thời gian bắt đầu/kết thúc, service, operation, status và các attributes được chọn. Message body **không cần** được đưa vào spans; nếu tự gắn body vào span attributes, bạn vừa đánh mất một ưu điểm bảo mật quan trọng.

```mermaid
flowchart TB
    ROOT["traceId = abc...\nPOST /orders HTTP span"] --> DB1["Order Service\nDB transaction span"]
    ROOT --> SEND["Order Service\nRabbit publish span"]
    SEND -.->|"trace context qua AMQP headers"| PROCESS["Notification Service\nMessage processing span/link"]
    PROCESS --> HTTP["Email Provider HTTP span"]
    PROCESS --> DB2["Inbox/processed-event DB span"]
    ROOT --> OUTBOX["Durable outbox / eventId\nbusiness correlation"]
```

**Một số semantics của OpenTelemetry Messaging dùng span links**, không luôn là một chuỗi parent-child đơn giản. Consumer có thể xử lý nhiều messages cùng batch, hoặc message được phát lại sau nhiều giờ trong một trace mới. Khi thiết kế dashboard/tìm kiếm traces, ưu tiên **message creation context, trace IDs, span links và eventId** phù hợp thay vì bắt buộc mọi consumer span phải là “con trực tiếp” của publisher span.

### Trace ID, message ID và correlation ID không phải một

| Trường | Mục đích | Vòng đời/cạm bẫy |
|---|---|---|
| **`traceId`** | Nhóm spans thành một trace/transaction quan sát | Có thể không được export khi sampling; không phải khóa idempotency |
| **`spanId`** | Định danh một span đơn lẻ | Thay theo mỗi operation/retry |
| **W3C `traceparent`** | Truyền trace context qua message headers | Chỉ truyền từ producer sang consumer nếu instrumentation hỗ trợ |
| **`messageId`/`eventId`** | Định danh message/event nghiệp vụ | Nên ổn định qua retry/replay; dùng cho inbox/dedup |
| **`correlationId`** | Liên kết request-response hoặc workflow nghiệp vụ | Không tự bảo đảm một message duy nhất |
| **AMQP `deliveryTag`** | ACK/NACK một delivery trên **channel** | Không toàn cục, không dùng làm business event ID |

**Đừng để traceId làm khóa idempotency**: hai attempts của cùng business event có thể có traces khác nhau. Một subscriber chạy sau retry vẫn phải kiểm tra `eventId` theo contract đã thống nhất.

### Context propagation qua AMQP headers

Một ứng dụng instrumented có thể inject W3C Trace Context (ví dụ `traceparent`) vào message headers khi publish; listener extract nó rồi tạo processing span liên quan. Điều đó cho phép nối trace ngay cả khi publisher/consumer là hai process và có queue ở giữa.

```text
Original business event:
  eventId     = evt-101
  messageId   = evt-101
  traceparent = 00-<trace-id>-<span-id>-01
  exchange    = orders.events
  routingKey  = orders.created.v1
  body        = {"orderId":"O-101"}  # không đưa vào trace attrs mặc định

Consumer:
  extract traceparent
  create processing span (or link, tùy instrumentation)
  record duration/status
  process idempotently by eventId
```

**Không tự đặt trace context bằng chuỗi giả trong production**; dùng propagator/instrumentation đúng chuẩn và đánh giá trust boundary. Headers từ nguồn không đáng tin có thể chứa context độc hại hoặc baggage nhạy cảm; chỉ chấp nhận những fields đã chuẩn hóa và giới hạn kích thước/độ dài.

## 11. Spring Boot 3.5 và Spring AMQP: bật Micrometer Observation

Spring AMQP 3.x hỗ trợ `observationEnabled` trên **RabbitTemplate** và **listener container**. Khi được kết hợp với Micrometer Tracing (OpenTelemetry hoặc Brave), observations có thể tạo spans/trace context cho producer và consumer mà **không cần Firehose**.

### Maven dependencies

Ví dụ cho một dự án **Spring Boot 3.5** sử dụng parent/BOM quản lý phiên bản:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

Chỉ tạo dependency này là **chưa đủ**: cần configure tracing backend/collector và bật observation trên RabbitTemplate/listener factory. Các phiên bản Spring Boot 4.x có starter/tracing property khác; đừng copy cấu hình major version 3.5 sang 4.x mà không đối chiếu.

### Cấu hình gửi spans bằng OTLP

```yaml
spring:
  application:
    name: order-service
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}

management:
  tracing:
    sampling:
      probability: 0.10  # Ví dụ: 10% traces.
  otlp:
    tracing:
      endpoint: ${OTEL_TRACES_ENDPOINT:http://localhost:4318/v1/traces}
```

Đây là cấu hình Spring Boot 3.5 cho một **collector nhận OTLP HTTP**. Cần chạy collector/backend tương ứng trước khi mong đợi có spans. `probability: 0.10` chỉ là mức sampling minh họa, **không phải chế độ bảo đảm mọi message đều có trace**. Dùng 100% trong lab nhỏ nếu cần xem tất cả events giả; production cần tính capacity/retention/cost.

### Bật observation cho publisher và listener

```java
package example.rabbitobservability;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitObservationConfiguration {

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setObservationEnabled(true);
        return factory;
    }
}
```

Khi tự tạo bean `RabbitTemplate`, cần đảm bảo **các thiết lập RabbitTemplate trước đó** (message converter, confirms, returns, mandatory, retry, timeout) được áp lại tương đương. Đoạn code tập trung vào observation; dự án production có thể dùng `RabbitTemplateConfigurer` của Spring Boot hoặc customizer theo cấu hình đang sở hữu template. Đừng khiến tính năng publisher confirms biến mất chỉ vì thêm tracing.

### Publisher và listener demo

```java
package example.rabbitobservability;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishCreated(String eventId, String payload) {
        template.convertAndSend(
                "orders.events", "orders.created.v1",
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                });
        // Không coi return bình thường là broker confirm/consumer ACK.
    }
}
```

```java
package example.rabbitobservability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(String payload) {
        // Micrometer Observation container tạo listener span
        // nếu observationEnabled và tracing backend được cấu hình.
        // Production: parse eventId, xử lý idempotent,
        // commit DB rồi để container ACK theo cơ chế cấu hình.
        processOrder(payload);
    }

    private void processOrder(String payload) {
        // Chỉ minh họa. Không log toàn bộ payload thật.
    }
}
```

Với `@RabbitListener`, observer nằm ở container factory; chỉ bật observation trên `RabbitTemplate` **không tự bật observation ở consumer**. Đối với batch listener containers, Spring AMQP có giới hạn về việc tạo observations do ngữ nghĩa tracing theo batch không rõ ràng; kiểm tra tài liệu đúng version.

### Những gì bạn nên thấy trong tracing backend

- Một **template/publisher span** cho publish operation.
- Một **listener/processing span** khi container bắt đầu xử lý message, với quan hệ context được propagation hỗ trợ.
- Metadata chọn lọc như service name, exchange/queue, thời gian và outcome; có thể có các key theo Micrometer semantic conventions.
- **Không có body message** theo mặc định trừ khi code instrumentation của bạn chủ động thêm.

Đừng nhầm **span hoàn thành** với **message được RabbitMQ confirm**. Thời điểm kết thúc send span có thể chỉ đại diện thời gian gọi API ở client. Nếu cần broker confirmation, bổ sung `CorrelationData`/publisher confirm callback/return callback và **ứng dụng đo riêng** trạng thái ACK/NACK/returned/unknown.

## 12. Chú ý khi trace qua retry, DLQ và nhiều cluster

### Redelivery/retry

Một business event có thể được giao nhiều lần. Với tracing:

- Giữ **business eventId** ổn định qua retry.
- Mỗi attempt có thể có **spanId/attemptId** khác nhau, được link/correlate về event gốc.
- Không sử dụng deliveryTag hoặc traceId để quyết định “đã xử lý” trong DB.
- Khi message được republish sang retry exchange/queue với TTL/DLX, instrument **đường republish** nếu muốn thấy các bước đó.
- Nếu dùng dead-letter nội bộ của broker, nó **không tương đương** một lần application publish có producer span tự động; kiểm tra DLX/queue metrics và headers phù hợp.

### Quorum queue và node failover

Một quorum queue có leader/followers trên nhiều nodes. Firehose được bật theo node nên trace events có thể phân tán qua những node thực thi publish/delivery, không được bảo đảm tập trung tại leader. Khi failover:

- Consumer có thể nhận **redelivered** event sau reconnect.
- Publisher mất connection trước confirm có outcome **UNKNOWN**, dù trace publish có thể đã tồn tại.
- Tắt Firehose trên node A nhưng quên node B/C có thể vẫn tạo trace và chi phí.
- Queue trace nếu lưu trên broker chính vẫn tiêu thụ tài nguyên cùng cluster, có thể ảnh hưởng SLO production.

### Federation/Shovel và các cluster độc lập

Với hai cluster, một message có thể được **consume từ A rồi republish sang B** bởi Shovel/relay, hoặc forward qua Federation. Mỗi broker sở hữu Firehose riêng; không có một `trace_on` chung xuyên cluster. Trace context trong headers cũng phải được **giữ/truyền** qua gateway/relay để các spans còn liên hệ.

**Hai traces cùng business eventId không chứng minh exactly-once delivery**. Cần outbox/inbox, idempotency, forwarding acknowledgements và disaster-recovery reconciliation.

## 13. Chi phí Firehose: dữ liệu gốc được nhân lên như thế nào?

Một mô hình tính nhanh, dùng để ước lượng **lower bound của phần body trace**:

\[
\text{Trace events/s} \approx P \times (1 + D)
\]

Trong đó:

- \(P\) là số **publish operations/second** quan sát được trong phạm vi node/vhost;
- \(D\) là số **deliveries trung bình trên một publish**, gồm fanout, duplicate deliveries/redelivery tính theo cửa sổ;
- một publish có thể tạo một publish trace và nhiều deliver traces.

Nếu body size trung bình là \(B\) byte:

\[
\text{Raw trace-body bytes/s} \approx P \times (1 + D) \times B
\]

**Đây là phép tính ước lượng**, không phải giới hạn tối đa hoặc công thức billing của RabbitMQ: còn message properties, headers, AMQP frames, disk index/replication, storage overhead, retention và các trace events từ những publish nội bộ khác.

### Ví dụ có số

Giả sử workload:

| Thông số | Giá trị giả định |
|---|---:|
| Publish rate | 1.000 message/s |
| Average deliveries sau routing/fanout | 2 delivery/publish |
| Payload trung bình | 2 KiB |
| Trace events ước tính | 3.000 event/s |
| Chỉ phần raw body được copy | Khoảng **5,86 MiB/s** |
| Chỉ raw body trong 24 giờ nếu capture 100% | Khoảng **494 GiB/ngày** |

**494 GiB/ngày là chưa tính** headers, lưu trữ, replica, index, file logs, ship đến SIEM và các bản sao ở nơi quan sát. Nếu một trace event được route tới **hai trace queues**, tổng phần dữ liệu giữ lại có thể tăng thêm. Một bản ghi firehose kéo dài vài ngày có thể tiêu thụ dung lượng tương đương hệ thống dữ liệu nghiệp vụ đang cố chẩn đoán.

### Phân biệt chi phí theo ba giai đoạn

```mermaid
flowchart LR
    B["Broker xử lý message gốc"] --> C["Tạo trace event\nCPU, allocations"]
    C --> R["Route vào trace exchange/queues\nIO, memory, replication"]
    R --> E["Consumer/file/export\nnetwork, storage, SIEM"]
    E --> L["Retention/search\nindexing và access control"]
```

**Chi phí có thể phát sinh ở cả bốn nơi**, không chỉ phí lưu file. Điều này giải thích vì sao việc “bind queue để chỉ lấy một routing key” không biến Firehose thành một tracing sampler rẻ tiền ở broker.

## 14. Fanout, redelivery và payload lớn làm chi phí tăng phi tuyến theo nghiệp vụ

| Kịch bản | Phần trace bổ sung | Rủi ro |
|---|---|---|
| Một publish tới một queue, một delivery | Publish + delivery events | Tối thiểu có thể gấp đôi body trace |
| Một publish fanout tới 10 queues | Một publish + nhiều deliveries | Capture full vhost có thể rất lớn |
| Consumer NACK/requeue liên tục | Nhiều deliver events của cùng message | Retry storm trở thành trace storm |
| Một event được Shovel/Federation qua vùng khác | Publish/deliver tại nhiều broker nếu bật Firehose mỗi bên | Chi phí/PII sao chép xuyên biên giới |
| Message body 1 MiB | Trace body 1 MiB mỗi event | Memory/IO/egress tăng rất nhanh |
| Trace writer chậm | Trace backlog, disk sử dụng tăng | Chính công cụ debug tạo sự cố mới |
| Multiple bindings vào trace exchange | Nhiều bản trace được giữ | Dữ liệu phình ngoài dự đoán |

**Ưu tiên đo publish rate, delivered rate, body-size distribution, số queue fanout, redelivery rate và trace queue depth** trước khi quyết định có đủ headroom. Không dùng con số workload trung bình của một giờ yên tĩnh để dự đoán peak Black Friday hay retry storm.

### So với chi phí distributed tracing

Distributed tracing cũng có overhead (tạo spans, context propagation, exporter, storage, indexing), nhưng thường **không nhân bản payload**. Nó hỗ trợ **sampling** ở tầng SDK/collector và có thể ẩn thuộc tính nhạy cảm. Dùng 1–10% sampling theo điều kiện thích hợp có thể giảm đáng kể chi phí, nhưng **sampling 10% nghĩa là không mọi message đều có trace**. Muốn audit 100% sự kiện, cần nguồn dữ liệu nghiệp vụ durable riêng chứ không ép tracing thành event store.

## 15. Quyền riêng tư và an toàn dữ liệu: phải đánh giá trước khi bật

Firehose có thể biến một exchange/queue dùng để xử lý dữ liệu nghiệp vụ thành một **đường sao chép payload sang queue hoặc file**. Về mặt kiểm soát dữ liệu, đó là một **đầu ra mới**, cần chủ sở hữu, mục đích, quyền truy cập và retention riêng. Việc body nằm trong hệ thống “chỉ monitoring” không có nghĩa nó đã được ẩn danh.

| Loại dữ liệu trong message | Rủi ro khi trace | Cách bảo vệ |
|---|---|---|
| Email, số điện thoại, địa chỉ | PII bị nhân bản và lưu lâu | Không capture body trên production, masking nếu thực sự cần |
| Access token, API key, session ID | Credentials xuất hiện trong trace file | Không gửi secrets trong payload/headers; rotate nếu lộ |
| Payment detail, thông tin tài chính | Vi phạm phạm vi truy cập/retention | Dùng dữ liệu giả, kiểm soát theo chính sách PCI/đơn vị |
| Health/sensitive business data | Nhân bản dữ liệu nhạy cảm sang người khác | Data classification, legal/security review |
| `messageId`, `correlationId`, `traceparent` | Có thể liên kết về người dùng/giao dịch | Giới hạn log/trace access, TTL, masking |
| `headers` tùy biến | Nhiều team nhét dữ liệu nhạy cảm vào metadata | Allowlist header names; không dump toàn bộ |
| Large binary/image/document body | IO và retention cực lớn | Quan sát byte count/hash an toàn, không lưu binary |

### Bảy nguyên tắc kiểm soát

1. **Data minimization:** lấy metric/count, routing key, queue và eventId thay vì payload khi đủ giải thích sự cố.
2. **Authorization:** chỉ tài khoản operator được bật Firehose; trace consumer có quyền đúng vhost và **không cấp quyền xem trace queue cho mọi developer**.
3. **Transport security:** nếu trace consumer chạy từ xa, dùng AMQPS/TLS và xác minh hostname/CA; không xuất port broker/Management UI ra Internet.
4. **Storage security:** mã hóa file/sink tại nơi lưu; kiểm soát đọc, tải xuống, sao chép và backup.
5. **Retention:** đặt thời điểm kết thúc capture và xóa file/queue phù hợp; việc `trace_off` **không xóa những gì đã ghi**.
6. **Audit access:** ghi ai bật/truy cập/tải trace, lý do incident và người phê duyệt; không chia sẻ trace payload qua ticket/chat không được phân quyền.
7. **Boundary:** nếu vhost chứa nhiều tenants hoặc dữ liệu nằm trong vùng pháp lý riêng, tracing cần xét **toàn bộ traffic trong phạm vi node/vhost** và quy định data residency.

**Dễ hiểu sai:** Bạn có thể viết một trace consumer chỉ log `payload.length`, nhưng **Firehose đã tạo một trace event chứa body** và có thể đưa nó qua queue trước khi consumer bỏ qua body. Consumer-level masking giúp giảm dữ liệu lưu tại app, **không loại trừ** hoàn toàn chi phí và rủi ro tồn tại bản sao ngắn hạn tại broker.

### Dữ liệu giả là mặc định của bài lab

Trong thực hành, dùng `evt-demo-101` và `O-DEMO-101`. Nếu bạn muốn debug một payload có schema phức tạp, tạo **synthetic message** với schema và routing key tương tự, thay toàn bộ tên/địa chỉ/token/ID khách hàng bằng giá trị giả **trước khi publish vào broker test**. Đừng sao chép payload thật rồi mới dự định xóa sau.

## 16. Sampling, filtering và giới hạn thu thập

Ba thao tác sau **không tương đương**:

| Cơ chế | Thực hiện ở đâu? | Có giảm chi phí tạo Firehose event? |
|---|---|---|
| **Span sampling** | OpenTelemetry SDK/Collector | Không liên quan Firehose; giảm chi phí OTel export |
| **Trace queue binding filter** | Topic exchange `amq.rabbitmq.trace` | Chủ yếu giảm **route/retain** vào trace queue được chọn; không bảo đảm giảm toàn bộ chi phí phát sinh event |
| **Consumer chỉ giữ 1% trace nhận được** | Trace app sau khi broker đã publish trace | Không loại bỏ chi phí tạo/routing trace trước đó |
| **Bật Firehose đúng node/vhost và thời gian ngắn** | Broker operator | Thực sự giới hạn phạm vi/thời gian phát sinh trace |
| **Không bật Firehose, dùng app metadata tracing** | Tầng Java/Spring | Tránh toàn bộ chi phí Firehose |

**Sampling ở OpenTelemetry** có thể dùng xác suất hoặc chính sách dựa trên lỗi/latency/tên service, nhưng cần test tail-sampling/trace context khi có bất đồng bộ và retry. Nếu chọn sampling quá thấp, truy vấn một `eventId` cụ thể sẽ có thể **không có trace** dù sự kiện đã diễn ra bình thường.

### Gợi ý chính sách thu thập

- Mặc định **Firehose OFF**.
- Metrics và logs lỗi được thu liên tục với rate/retention hợp lý.
- Distributed tracing dùng sampling, giới hạn thuộc tính, không body.
- Khi cần capture message content, ưu tiên **synthetic reproduction** trên staging.
- Chỉ trên incident thật mới cân nhắc Firehose phạm vi hẹp, thời gian ngắn, có approver và người giám sát trực tiếp.
- Không để trace queue durable vô hạn mà không có TTL/length limit; dù có limit, hãy hiểu **limit có thể drop trace events** và trace đó không thể dùng làm audit nguồn đầy đủ.

### Trace queue với guardrails

Trong một lab cần giữ trace để xem trong thời gian ngắn, có thể khai báo queue với TTL/length limit:

```java
String traceQueue = traceChannel.queueDeclare(
        "",
        false,  // nondurable
        true,   // exclusive cho connection hiện tại
        true,   // autoDelete
        Map.of(
                "x-message-ttl", 60_000,
                "x-max-length", 1_000))
        .getQueue();
```

Đoạn trên **khác** code trước ở mục thêm TTL 60 giây và giới hạn 1.000 messages. Khi vượt giới hạn, trace messages có thể bị loại trước khi người điều tra đọc. **Đó là đánh đổi có chủ đích để bảo vệ broker, không phải cách bảo toàn audit**. Xác minh queue type/TTL/overflow semantics theo phiên bản RabbitMQ và không tạo queue này bằng credential quá rộng.

## 17. Quan sát chi phí của chính Firehose

Trước khi bật tracing, ghi baseline **ít nhất vài phút ở cùng tải tương đương**:

| Chỉ số | Trước bật | Trong lúc bật | Sau trace_off |
|---|---|---|---|
| Broker CPU, Erlang scheduler run queue | Baseline | Có tăng đáng kể? | Có về baseline? |
| Node RSS/memory và binary memory | Baseline | Có extra allocation? | Có phục hồi? |
| Disk I/O latency/throughput | Baseline | Trace queue/file có ghi nhiều? | Có ngừng tăng? |
| Network in/out và egress | Baseline | Trace consumer có tạo traffic lớn? | Có hết traffic phụ? |
| RabbitMQ publish/deliver throughput | Baseline | SLO có suy giảm? | Có khôi phục? |
| Publisher confirm p95/p99 | Baseline | Trace có tăng tail latency? | Có giảm lại? |
| Consumer ACK latency/queue Ready | Baseline | Có backlog tăng bất thường? | Có trở lại bình thường? |
| Trace queue Ready/Unacked/bytes | Không có hoặc 0 | Có tăng nhanh? | Đã dọn đúng? |
| Trace writer file size và rate | Không có | Có vượt quota? | Đã đóng và xóa đúng policy? |

**Đừng benchmark Firehose ngay trên production peak** nếu chưa có phương án bảo vệ. Một chương trình trace consumer bị kẹt có thể biến debug thành hệ thống tích trữ một bản sao toàn bộ workload; tăng disk pressure có thể kích hoạt RabbitMQ disk alarm, làm **publishing connections bị blocked** và gây vòng phản hồi xấu.

### Cách định lượng overhead thô

Trong môi trường benchmark riêng, giữ cùng số producers, consumers, message sizes và routing topology:

\[
\text{Throughput impact} = \frac{T_\text{off}-T_\text{on}}{T_\text{off}}\times100\%
\]

Với \(T_\text{off}\) là throughput khi Firehose OFF và \(T_\text{on}\) là throughput khi ON, **ở cùng điều kiện**. Không có một tỷ lệ giảm hiệu năng cố định cho mọi RabbitMQ workload. Nếu test chỉ 100 messages nhưng production 100.000 messages/s, bạn **chưa** có cơ sở khẳng định Firehose không ảnh hưởng.

**Chú ý đo sai:** Nếu trong lúc benchmark bạn đồng thời bật `rabbitmq_tracing` ghi file, thay publisher confirms sang synchronous per-message và tăng consumers, số đo phản ánh **nhiều thay đổi cùng lúc**, không chỉ Firehose.

## 18. Nên chọn metadata-based diagnostic trước khi thu body

Nhiều lỗi RabbitMQ có thể điều tra **không đụng payload**:

| Triệu chứng | Nguồn ưu tiên | Firehose có thực sự cần? |
|---|---|---|
| Publisher báo `NO_ROUTE` | Mandatory returns, bindings, exchange type, routing key | Thường **không** |
| Queue Ready tăng | Queue metrics, consumers, ACK rate, handler duration | Thường **không** |
| Publisher confirm timeout | Publisher telemetry, node alarms, quorum status, network | Thường **không** |
| Consumer NACK/requeue nhiều | App exception, retry count, DLQ, redelivery rate | Thường **không** |
| Consumer đã nhận nhưng DB không ghi | App spans, DB logs/transactions, idempotency | Firehose không thấy DB commit |
| Lỗi schema/serialization hiếm | Schema registry, validation logs, synthetic payload | Có thể cần **payload giả** trong staging |
| Nghi ngờ mapping message headers sai tại broker | App logs + AMQP headers (đã mask) | Chỉ cân nhắc Firehose ngắn hạn |
| Route sai không tái hiện được trong test | Exchange/binding audit, returns, scoped trace | Có thể dùng Firehose với phê duyệt |

### Logging metadata có kiểm soát trong Spring AMQP

Một listener có thể ghi sự kiện **không chứa body**:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SafeMetadataListener {
    private static final Logger log =
            LoggerFactory.getLogger(SafeMetadataListener.class);

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(Message message) {
        var props = message.getMessageProperties();

        log.info(
                "rabbit_delivery messageId={} exchange={} routingKey={} bytes={}",
                props.getMessageId(),
                props.getReceivedExchange(),
                props.getReceivedRoutingKey(),
                message.getBody().length);

        // Business processing + idempotency + commit ở đây.
        // KHÔNG in message.getBody(), headers chứa token hoặc PII.
    }
}
```

Ngay cả `messageId` cũng phải được đánh giá theo data classification: nếu chứa PII, hãy dùng business event ID ngẫu nhiên hoặc hashing/alias phù hợp. Không sử dụng message ID như Prometheus label động; vì mỗi message ID mới tạo thêm một time series, dễ gây high-cardinality.

### Header allowlist

Nếu cần log headers để debug, chỉ chấp nhận một tập nhỏ do hệ thống quy định như `eventType`, `schemaVersion`, `contentType` và service name (không gắn dữ liệu người dùng). Không dump toàn bộ `properties.headers`. Một field tưởng “metadata” có thể chứa bearer token hoặc địa chỉ email khi app trước đây không có quy tắc.

## 19. Runbook bật/tắt Firehose khi xử lý sự cố

Firehose là một **thay đổi trạng thái vận hành broker**, không chỉ thao tác đọc metrics. Trước khi bật, runbook phải trả lời: *Ai cho phép? Theo node/vhost nào? Trong bao lâu? Dữ liệu nào sẽ bị nhân bản? Ai chịu trách nhiệm dọn?*

### Trước capture

1. **Xác định giả thuyết:** message được publish nhưng không route? Nghi ngờ header mapping? Chưa có bằng chứng từ logs/returns?
2. **Chọn phương pháp ít xâm nhập nhất:** broker metrics, routing topology, queue stats, app trace context; nếu đủ thì **không bật Firehose**.
3. **Chốt phạm vi:** cluster, node names, vhost, exchange/queue name, người trực.
4. **Đánh giá dữ liệu nhạy cảm:** vhost có PII, tokens, multi-tenant, payment payload hay không; nếu có, ưu tiên synthetic reproduction.
5. **Tính tải tạm:** publishes/s, deliveries/s, payload p95/max, fanout, disk headroom, capacity của trace consumer.
6. **Tạo trace sink có quota/retention:** queue temporary, binding chính xác, file path/permissions/ACL nếu ghi file.
7. **Đặt deadline tắt:** ví dụ 1–5 phút theo runbook nội bộ và người chịu trách nhiệm, không bật rồi quên.
8. **Chuẩn bị rollback:** lệnh `trace_off` tới đúng node/vhost, dọn trace queues, xóa file theo retention.

### Trong capture

1. Ghi UTC timestamp bật, operator, node/vhost và incident ID.
2. Bật đúng node/vhost bằng `rabbitmqctl -n ... trace_on -p ...`.
3. Tái hiện một **test event có ID rõ ràng** nếu phù hợp; không phát lại toàn bộ dữ liệu thật.
4. Theo dõi broker alarms, publisher confirm latency, trace queue depth/bytes và disk I/O.
5. Nếu trace queue tăng nhanh hoặc có dấu hiệu tăng tail latency/pressure, **tắt ngay**, không đợi hết lịch.
6. Quan sát headers/body **trên hệ thống được bảo vệ**; không tải file thô về máy cá nhân không được phép.

### Sau capture

1. **`trace_off` trên từng node/vhost đã bật**; đọc logs/trạng thái để đối chiếu.
2. Dừng trace collector và dọn queues/bindings không còn dùng. Nếu sink durable, cần xác nhận xóa theo retention.
3. Không nhầm tắt Firehose với xóa trace file, SIEM, backups hoặc message đã bị route vào queue.
4. Đối soát chi phí: CPU, queue depth, disk, network, confirm latency có về baseline chưa?
5. Trích **metadata đã loại dữ liệu nhạy cảm** vào incident report: operation, routing key, message ID đã mask, node, timestamp.
6. Lưu audit ai xem/tải dữ liệu; áp chính sách xóa trace artifacts theo data retention.
7. Ghi nguyên nhân, remediation và điều kiện không phải bật Firehose lần sau.

### Mẫu runbook rút gọn

```text
Incident        : INC-1234
Symptom         : order event không vào queue email
Approved scope  : rabbit@mq-a, vhost orders-dev
Capture method  : Firehose, publish.orders.events + deliver.orders.email.q
Payload policy  : chỉ synthetic event, không raw customer data
Start (UTC)     : 2026-11-28T10:00:00Z (minh họa)
Deadline (UTC)  : 2026-11-28T10:03:00Z (minh họa)
Owner           : platform on-call
Baseline        : confirm p99, node memory/disk, queue ready
Stop            : trace_off node/vhost + verify + delete trace sink
Evidence        : routing metadata + traceId/eventId đã mask
```

**Mốc thời gian trên chỉ là mẫu**, không phải lịch điều phối thực tế và không yêu cầu hệ thống chạy automation. Không gửi mật khẩu hoặc private key trong runbook.

## 20. Xử lý khi bật Firehose nhưng không thấy trace

| Hiện tượng | Nguyên nhân khả dĩ | Hành động đọc-only/thử nghiệm an toàn |
|---|---|---|
| Không có cả publish và deliver trace | Chưa chạy `trace_on` đúng node/vhost | Kiểm tra lệnh/node/vhost, broker logs, tạo synthetic publish |
| Có publish, không có deliver | Không route tới queue, thiếu consumer hoặc trace chỉ ở một node | Kiểm tra binding, Ready, consumers, node phát delivery |
| Có deliver, không có publish | Publish phát ở node khác, trace_on không đồng nhất | Đọc header `node`, endpoints, phạm vi bật |
| Có queue trace nhưng không có message | Bind sai `publish.*`/`deliver.*` hoặc chưa consume | Kiểm tra trace exchange/binding keys |
| Queue trace Ready tăng liên tục | Consumer trace/file writer chậm hoặc đã dừng | Tắt tracing, giới hạn queue/file, xử lý backlog theo policy |
| Trace body nhìn giống binary/gibberish | Payload nén/mã hóa/Protobuf, không phải UTF-8 | Dùng schema/codec trên dữ liệu giả, không in thô vào log |
| Chỉ thấy một số events | Bật node A trong cluster nhiều node; trace queue bị giới hạn | Đánh giá scope/queue TTL, không vội bật toàn cluster |
| Bật/tắt nhưng channel cũ khác kết quả | Lifecycle channel/consumer có thể phụ thuộc phiên bản | Thử tạo channels mới trong lab, kiểm tra docs/version |
| Plugin không thấy mục Tracing | `rabbitmq_tracing` chưa enable hoặc thiếu Management quyền | Xem plugins/Management menu, không mở quyền cho runtime |
| File trace phình nhanh | Throughput/fanout/payload size cao, retention không kiểm soát | Tắt, dọn, sửa kế hoạch capacity |
| Chỉ thấy trace IDs nhưng không có body | Bạn đang xem OpenTelemetry spans, không phải Firehose | Xác định đúng loại telemetry |
| Có Firehose event nhưng email vẫn không gửi | Consumer nghiệp vụ lỗi sau delivery | Kiểm tra consumer span, exception, DB/API audit |

### Quy trình kiểm tra trong lab

```bash
# 1. Đúng node đang chạy chưa?
docker exec rabbitmq-trace-lab rabbitmq-diagnostics status

# 2. Vhost / có exchange/queue/binding phù hợp không?
docker exec rabbitmq-trace-lab rabbitmqctl list_exchanges -p / \
  name type durable
docker exec rabbitmq-trace-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
docker exec rabbitmq-trace-lab rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key

# 3. Logs: chú ý thời điểm bật/tắt tracer và lỗi permissions.
docker logs --since 5m rabbitmq-trace-lab

# 4. Kết thúc không phụ thuộc kết quả debug.
docker exec rabbitmq-trace-lab rabbitmqctl trace_off -p /
```

Trên một số versions, các field CLI hoặc trình bày Management có thể khác; kiểm tra phiên bản RabbitMQ thực tế. Không sửa liên tục queue definitions đang có dữ liệu để ép kết quả lab.

## 21. Bài tập thực hành theo các triệu chứng

### Bài tập A — Confirm ACK và `NO_ROUTE`

Publisher gửi `evt-A01` tới `orders.events` với routing key `order.created.v1` nhưng binding chỉ nhận `orders.created.v1`. Publisher nhận **confirm ACK** và **mandatory return NO_ROUTE**.

Hãy trả lời:

1. Trace `publish.orders.events` có thể xuất hiện không?
2. Có nhất thiết phải có `deliver.orders.created.q` không?
3. Cần xem dấu hiệu nào để xác nhận nguyên nhân **routing key sai**, thay vì consumer chưa xử lý?
4. Nếu chỉ có trace publish mà không có return telemetry, bạn có quyền tuyên bố message đã được enqueue không?

**Gợi ý:** Publish trace có thể có vì broker đã thấy publish. Không có route đến queue nên không có delivery như kỳ vọng. Dựa vào binding definition, mandatory return, queue ingress và publish confirm riêng biệt. Không thể suy ra enqueue từ publish trace.

### Bài tập B — Consumer nhận nhưng không ACK

Queue `payments.work.q` có `messages_ready=0`, `messages_unacknowledged=100`, consumer handler đang chờ API thanh toán 45 giây. Firehose tạo nhiều `deliver.payments.work.q` events.

Hãy giải thích vì sao **Firehose không giúp biết API thanh toán trả lời chưa**, metric/trace nào nên xem tiếp, và nguy cơ khi bạn tăng prefetch/concurrency quá mức.

**Gợi ý:** Firehose ghi delivery, không ghi business commit. Xem consumer spans, external API latency/HTTP status, inbox idempotency, ACK/retry/DLQ rates và giới hạn tải downstream.

### Bài tập C — Fanout và dung lượng

Một event được publish 2.000 lần/giây, body 4 KiB, mỗi event được deliver tới trung bình bốn queues. Hãy ước tính **số Firehose events/s** và **raw trace body bytes/s** nếu bật capture toàn phạm vi. Sau đó liệt kê ba chi phí khác ngoài body.

**Gợi ý:** Xấp xỉ `2000 × (1 + 4) = 10.000 trace events/s`; raw body ≈ `40.000 KiB/s ≈ 39,1 MiB/s`. Cộng headers/index, disk/replication, network, file/collector và retention.

### Bài tập D — Một message được nhận lại

Consumer nhận `evt-R01`, thực hiện DB commit, crash trước ACK; broker redeliver cùng event sau recovery. Firehose ghi **hai deliver events** cho cùng message.

Điều này có chứng minh nghiệp vụ được xử lý hai lần không? Nếu không, thành phần nào bảo đảm side effect chỉ diễn ra một lần?

**Gợi ý:** Hai deliveries khác hai side effects. Cần business event ID bền vững, inbox/dedup transaction và consumer commit trước ACK.

### Bài tập E — Trace không xuất hiện sau restart

Trong lab, bạn bật `trace_on` rồi restart broker, tạo message mới nhưng không thấy traces. Hãy giải thích tính chất nào của Firehose khiến điều đó xảy ra, cách xác minh và tại sao không nên tự bật lại trên production theo cron khi chưa được phê duyệt.

**Gợi ý:** Firehose state không persistent. Chỉ bật khi có mục tiêu/owner/deadline; cần dừng và thu dọn đúng phạm vi.

### Bài tập F — Header nhạy cảm trong trace

Một developer thêm `Authorization: Bearer ...` vào AMQP headers để gọi API downstream. Sau đó operator bật Firehose ghi file JSON.

Hãy mô tả đường lộ dữ liệu từ **business header → Firehose header properties → trace queue/file → log collector/backup**; đề xuất remediation. 

**Gợi ý:** Không gửi bearer token trong message headers; rotate token bị lộ, hạn quyền trace, xóa artifacts theo quy trình, dùng service-to-service auth tại downstream, đánh giá incident security.

### Bài tập G — Không tìm thấy một traceId

Ứng dụng chỉ sample 10% traces bằng Micrometer/OpenTelemetry. Bạn truy vấn backend theo `evt-Z99` và không có trace nào, nhưng outbox xác nhận publish đã ACK và consumer inbox đã ghi event.

Sự kiện có bị mất không? Vì sao không nên dùng tracing backend như ledger duy nhất để kiểm toán?

**Gợi ý:** Sampling có thể loại trace của sự kiện bình thường. Outbox/inbox/DB state mới là bằng chứng nghiệp vụ bền vững, trace chỉ phục vụ chẩn đoán.

## 22. Checklist lựa chọn trước khi dùng Firehose

Hãy trả lời từng câu, ưu tiên **không bật** khi có câu trả lời bất lợi:

| Câu hỏi | Nếu câu trả lời là “không chắc” |
|---|---|
| Vấn đề có thể giải bằng metrics/returns/OTel spans không? | Điều tra cách nhẹ hơn trước |
| Đã xác định node/vhost và routing keys chưa? | Đừng bật để "bắt tất cả" |
| Có khả năng message body chứa PII/secrets không? | Dùng synthetic payload/staging |
| Có quyền phê duyệt và owner của dữ liệu trace không? | Không thu payload |
| Có ước lượng peak publish × fanout × body size chưa? | Không bật trên production |
| Có giới hạn thời gian, queue/file quota và retention chưa? | Không bật khi chưa có guardrails |
| Biết cách tắt Firehose trên **mọi node đã bật** chưa? | Hoàn thiện runbook trước |
| Đã kiểm tra trace queue không chia sẻ với nghiệp vụ chưa? | Dùng queue riêng, ACL chặt |
| Đã kiểm tra không log body/headers trong callback chưa? | Bỏ logging raw data |
| Có kế hoạch đối soát business sau sự cố chưa? | Cần outbox/inbox, không chỉ trace |

### Ma trận ra quyết định

| Nhu cầu | Giải pháp mặc định | Khi nào mới tăng mức quan sát? |
|---|---|---|
| SLO/hiệu năng broker | Prometheus/Grafana | Drill down queue/vhost metrics |
| Xem consumer chậm ở DB | Distributed tracing + DB metrics | Thêm app logs đã mask |
| Publisher publish sai routing key | Mandatory returns + bindings | Firehose synthetic/hẹp nếu không tái hiện được |
| Data payload bị serialize sai | Schema validation/test fixtures | Debug body **giả** trong staging |
| Theo dõi một đơn hàng end-to-end | Event ID + spans + audit DB | Thêm app event logs nếu thiếu |
| Phát hiện retry loop | Redelivery metrics + DLQ + app errors | Scoped short-lived trace nếu cần xác minh bất thường |
| Lưu mọi message để truy hồi | Chọn event store/stream/outbox phù hợp | **Không dùng Firehose như event store** |

## 23. Các anti-pattern phổ biến

| Cách làm sai | Vì sao nguy hiểm | Cách đúng |
|---|---|---|
| Bật `trace_on` cả cluster trong nhiều ngày | CPU/IO/disk/PII tăng không kiểm soát | Scoped, timeboxed, approval |
| Bind trace queue với `#` trên production | Thu mọi event, có thể cực lớn | Binding hẹp và cân nhắc không bật |
| Nghĩ binding hẹp = broker không tạo event khác | Cost của Firehose có thể phát sinh trước binding | Giới hạn node/vhost/time hoặc dùng OTel |
| Log `delivery.getBody()` từ trace consumer | Copy PII/secrets vào logs/collector | Chỉ metadata đã mask, fake payload lab |
| Ghi trace file vào volume không có quota | Fill disk, kích hoạt alarms, chặn publishing | Retention, quota, disk headroom |
| Gọi trace publish là publisher confirm | Hai sự kiện có semantics khác nhau | Theo dõi confirms/returns riêng |
| Gọi trace deliver là consumer ACK | Deliver xảy ra trước xử lý nghiệp vụ | Theo dõi handler/DB/ACK |
| Dùng traceId làm idempotency key | Retries có traces/contexts khác | Stable business eventId |
| Dùng eventId làm Prometheus label | High cardinality, memory tăng | ID trong logs/traces có kiểm soát |
| Không xem `redelivered`/retry | Dễ nhầm nhiều deliver thành nhiều event nghiệp vụ | Correlate eventId và attemptId |
| Chỉ bật Firehose ở một node rồi kết luận không có event | Event có thể đi qua node khác | Kiểm tra node/vhost boundaries |
| Gỡ plugin nhưng quên trace state/queue/file | Resource/data chẩn đoán vẫn còn | Runbook dừng tracer và cleanup riêng |
| Nghĩ `trace_off` đã xóa dữ liệu thu trước đó | File/queue/backups có thể vẫn giữ | Áp retention/data deletion |
| Bật 100% OpenTelemetry sampling để làm audit | Spans có thể drop khi exporter lỗi, không durable | Outbox/inbox/domain audit |
| Ghi toàn bộ AMQP headers vì “chỉ metadata” | Có thể chứa token, PII, baggage | Allowlists và masking |
| Chỉ đo overhead khi test 10 messages | Không phản ánh fanout/burst/large payload | Benchmark tải tương tự peak |

## 24. Câu hỏi tự kiểm tra

1. Firehose tracing khác distributed tracing của OpenTelemetry ở đâu?
2. Firehose routing exchange tên gì và thuộc loại exchange nào?
3. Routing key `publish.orders.events` có nghĩa gì?
4. Routing key `deliver.orders.email.q` có chứng minh consumer ACK không?
5. Trace headers `exchange_name`, `routing_keys`, `properties`, `node`, `redelivered` chứa thông tin gì?
6. Có phải Firehose chỉ ghi metadata mà không sao chép body không?
7. `rabbitmq_tracing` plugin khác tính năng Firehose tích hợp ở đâu?
8. Có thể dùng Firehose mà không bật plugin `rabbitmq_tracing` không?
9. `trace_on` có hiệu lực theo node hay toàn cluster mặc định?
10. Sau node restart, Firehose tiếp tục chạy hay mặc định tắt?
11. Vì sao nên tạo trace queue và binding trước khi bật tracer?
12. Vì sao binding chỉ `publish.orders.events` không được coi là broker-side sampling hoàn chỉnh?
13. Khi queue có 10 deliveries cho một publish, Firehose có thể sinh bao nhiêu events liên quan?
14. Vì sao tracing 100% body của message chứa PII là rủi ro?
15. Chỉ log body length ở trace consumer có ngăn broker đã tạo bản sao payload không?
16. Khi publisher đã confirm ACK nhưng Firehose không thấy deliver event, phải kiểm tra gì trước?
17. W3C `traceparent` được dùng để làm gì trong messaging?
18. Trace ID có phù hợp làm idempotency key không? Vì sao?
19. Spring AMQP bật observation ở RabbitTemplate có tự bật ở listener không?
20. Có cần bật Firehose để Spring Micrometer/OpenTelemetry sinh spans không?
21. Điều gì xảy ra với trace visibility khi sampling 10%?
22. Số raw body trace ước tính phụ thuộc các tham số nào?
23. Vì sao fanout hoặc redelivery có thể làm số trace events cao hơn số publish?
24. Tại sao Firehose không phải event store hoặc compliance audit ledger?
25. Sau khi `trace_off`, cần làm gì với trace queues và files?

**Gợi ý đáp án:** (1) firehose là bản tin broker có thể chứa body, OTel là spans/trace context; (2) topic exchange `amq.rabbitmq.trace`; (3) publish vào exchange; (4) không, chỉ delivery; (5) metadata message/node và cờ redelivery; (6) sai, body có thể giữ nguyên; (7) plugin thêm GUI/lưu file; (8) có, dùng AMQP trace queue; (9) theo node và vhost; (10) off; (11) tránh bỏ lỡ event và kiểm soát sink; (12) broker vẫn có thể sinh trace ngoài binding; (13) khoảng một publish và mười deliver events, tùy hoạt động/trace scope; (14) nhân bản dữ liệu vào sink/log; (15) không; (16) returns, bindings, Ready/Unacked, node/vhost, TTL/DLX; (17) truyền context giữa producer/consumer; (18) không, retry có span/trace khác; (19) không; (20) không; (21) chỉ một phần traces được export; (22) publishes/s, deliveries/publish, body size, thời gian/overhead; (23) một publish có nhiều deliveries/retries; (24) không ghi kết quả nghiệp vụ và có thể thiếu/dropped; (25) dọn queues/files/retention, kiểm tra cost và audit access.

## 25. Ghi nhớ

- **Metrics, logs, OpenTelemetry tracing và RabbitMQ Firehose phục vụ các câu hỏi khác nhau**. Đừng dùng một công cụ làm bằng chứng cho mọi tầng.
- Firehose tạo event `publish.{exchange}` và `deliver.{queue}` trên **`amq.rabbitmq.trace`**, headers có metadata và body **có thể là bản sao toàn bộ payload gốc**.
- Tracer bật/tắt **theo node/vhost**, trạng thái không persistent; sau incident phải `trace_off` và **dọn trace queues/files** riêng.
- **Trace publish ≠ publisher confirm**, **trace deliver ≠ consumer ACK/DB commit**. Outbox, confirms/returns, consumer ACK và idempotency vẫn thiết yếu.
- **RabbitMQ tracing plugin** chỉ là giao diện/file capture trên Firehose; không biến message traffic thành distributed spans.
- **OpenTelemetry/Micrometer Observation** truyền trace context qua AMQP và quan sát thời gian/xử lý giữa các services, thường **không cần message body**.
- **Chi phí Firehose tăng theo publish rate × (1 + deliveries) × payload size**, cộng headers, replication, disk, network và retention; fanout/redelivery làm tăng mạnh.
- Binding trace queue hẹp không thay thế **broker-side sampling**. Cách giảm chi phí rõ nhất là **không bật**, hoặc bật đúng node/vhost và thời gian cần thiết.
- Với dữ liệu nhạy cảm, ưu tiên **synthetic fixtures, metrics, logs đã mask, distributed traces và business audit**, chỉ capture body khi có phê duyệt, quota và retention.

## Tài liệu tham khảo

- [RabbitMQ — Firehose Tracer](https://www.rabbitmq.com/docs/firehose): hoạt động theo node/vhost, `trace_on/trace_off`, routing keys, headers/body, plugin và chi phí.
- [RabbitMQ — Plugins](https://www.rabbitmq.com/docs/plugins): `rabbitmq_tracing`, `rabbitmq_management` và quản lý plugin.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): hệ thống exchange `amq.rabbitmq.trace`, topic routing và routing semantics.
- [RabbitMQ — Logging](https://www.rabbitmq.com/docs/logging): các sự kiện broker log và những sự kiện message không log mặc định.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): quan sát bằng metrics, tác động tài nguyên của monitoring.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): exporter metric families và chi phí per-object metrics.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): publisher confirm, basic.return, consumer ACK/NACK.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): retry, dead-letter routing và giới hạn dữ liệu.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): user/vhost/resource permissions cho trace consumers.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, consumers, recovery, returns và confirms.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): bật `observationEnabled` trên RabbitTemplate/listener container và lưu ý batch.
- [Spring AMQP — Micrometer Observation Documentation](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): span names, attributes và conventions.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing bridge, OTLP exporter và sampling.
- [OpenTelemetry — Semantic Conventions for Messaging Spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/): context propagation, span links và messaging lifecycle.
- [OpenTelemetry — Trace Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): W3C trace context và propagation qua asynchronous boundary.
