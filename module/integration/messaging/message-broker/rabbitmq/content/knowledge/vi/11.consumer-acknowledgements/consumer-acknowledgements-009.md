# Cờ `redelivered` và vì sao không đủ để phát hiện mọi bản trùng

## 1. Vấn đề thực tế: cùng một đơn hàng bị xử lý hai lần

Giả sử Order Service phát sự kiện `OrderPaid` tới RabbitMQ để Billing Service cập nhật hóa đơn. Billing nhận một delivery có `redelivered=false`, xử lý thành công và ACK. Nhưng sau đó một delivery **khác** cũng có `redelivered=false` xuất hiện với cùng `eventId` và cùng nội dung hóa đơn.

Nếu code viết theo suy luận sau thì hệ thống có thể ghi nhận hai lần:

~~~java
if (!delivery.getEnvelope().isRedeliver()) {
    chargeOrApplyBusinessEffect();
}
~~~

Vấn đề nằm ở chỗ **`redelivered` nói về lịch sử giao lại một message của broker, không nói về tính duy nhất của sự kiện nghiệp vụ**. Publisher có thể gửi cùng một logical event hai lần vì mất publisher confirm, một outbox job chạy lại hoặc thao tác retry do ứng dụng tự thực hiện. Hai publication độc lập có thể đều đến consumer lần đầu với `redelivered=false`.

Ở chiều ngược lại, khi broker giao lại một message với `redelivered=true`, điều đó **không chứng minh consumer trước đã chạy nghiệp vụ**: lần giao trước có thể mất giữa đường do mạng hoặc process chết trước khi handler nhìn thấy nó.

Bài thuộc chương **Xác nhận xử lý**, trong module RabbitMQ về exchange, queue, binding/routing, gửi và nhận message bằng Java Client hoặc Spring AMQP. Bài này liên hệ trực tiếp với publisher confirms, consumer ACK/NACK, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành.

Sau khi học, bạn có thể:

1. Phân biệt **redelivery của một broker message** và **duplicate của cùng một logical business event**.
2. Hiểu chính xác `redelivered=true/false` nói được điều gì và không nói được điều gì.
3. Giải thích cách `basicAck`, `basicNack(requeue=true)`, mất channel/connection và consumer crash tạo redelivery.
4. Nhận diện những duplicate mà cờ `redelivered` **không phát hiện**, kể cả khi nó là `false`.
5. Đọc cờ trên RabbitMQ Java Client và Spring AMQP, phân biệt nó với `deliveryTag`, `messageId`, `correlationId` và `x-death`.
6. Thiết kế consumer **idempotent** bằng unique constraint/transactional inbox, xử lý an toàn khi publisher retry và consumer redelivery.
7. Thiết lập kiểm thử, metrics và runbook cho hệ thống dùng classic/quorum queues, retry và DLQ.

> **Thông điệp quan trọng:** Có thể dùng `redelivered` để **quan sát và tối ưu** việc xử lý, nhưng **không nên dùng nó làm khóa duy nhất hoặc quyết định bỏ qua một nghiệp vụ**.

## 2. Hai loại “trùng” thường bị đánh đồng

Khi nói “message trùng”, cần hỏi **trùng ở cấp nào**.

| Loại hiện tượng | Đơn vị lặp | Ví dụ | `redelivered` có phản ánh chắc chắn không? |
| --- | --- | --- | --- |
| **Broker redelivery** | Một message đã ở queue được giao lại sau khi requeue | Consumer A chưa ACK, connection mất; broker giao cho B | Lần giao lại thông thường có `true` |
| **Logical duplicate** | Hai publication/delivery đại diện cho **cùng một sự kiện hoặc thao tác nghiệp vụ** | Producer gửi `evt-42` hai lần sau timeout publisher confirm | **Không**; cả hai lần giao đầu có thể `false` |
| **Intentional fanout** | Một event được route đến nhiều queue độc lập | Billing và Audit đều nhận `OrderPaid` | Mỗi queue có lần giao đầu riêng, thường `false`; đây không tự là lỗi |
| **Retry/republish** | Tạo một publication mới từ message cũ | Worker chuyển message từ retry store trở lại exchange | Có thể `false` tại queue mới |
| **Business replay/backfill** | Phát lại dữ liệu lịch sử với cùng business ID | Reconciliation phát lại event tuần trước | Có thể `false` dù đã xử lý trước |

Trong RabbitMQ, việc exchange route **một lần publish** đến hai queue không có nghĩa broker tạo hai redeliveries. Hai subscriber có công việc độc lập và **cả hai phải xử lý** theo trách nhiệm của mình. Chỉ khi cùng một business operation bị thực hiện quá số lần mong muốn mới là duplicate nguy hiểm.

### 2.1. Sơ đồ hai con đường tạo bản lặp

~~~mermaid
flowchart TB
    E["Logical event<br/>eventId=evt-42"] --> PUB["Publisher"]
    PUB -->|"basic.publish lần 1"| Q["Queue billing.events"]
    PUB -->|"publish lại cùng eventId"| Q
    Q -->|"broker delivery #1<br/>redelivered=false"| CA["Consumer A"]
    CA -->|"ACK hoặc xử lý xong"| DB["Business DB"]
    Q -->|"delivery của publication #2<br/>redelivered=false"| CB["Consumer B"]
    CB -->|"Phải kiểm tra eventId trước side effect"| DB
    CA -.->|"Nếu chưa ACK và bị requeue"| R["Broker redelivery<br/>redelivered=true"]
    R -.-> CB
~~~

Sơ đồ gom hai nhánh để so sánh: **publisher publish lại** tạo một message khác, còn **broker redelivery** giao lại message đang chờ ACK. Hai nhánh có nguyên nhân và metadata khác nhau.

## 3. `redelivered` thực chất là gì?

Trong AMQP 0-9-1, cờ `redelivered` (một số API gọi `redeliver`) là **delivery metadata** do broker đặt trong `basic.deliver`. Nó **không phải** một application header do publisher gửi, cũng không phải trường `BasicProperties.messageId`.

Tài liệu RabbitMQ phân biệt:

- `redelivered=true`: broker cho biết message đã từng được **giao** và **được đưa trở lại queue**, sau đó được giao lại. Đây là **dấu hiệu có khả năng** consumer nào đó đã thấy message trước; **không bảo đảm** handler từng chạy.
- `redelivered=false`: đối với **message đang được giao này trong phạm vi cơ chế broker**, đây là **lần delivery đầu**, chưa được broker giao trước đó. Nhưng điều đó **không bảo đảm event nghiệp vụ chỉ tồn tại một publication**.

RabbitMQ Reliability Guide nêu cờ true là *hint* vì lần giao trước có thể chưa thật sự đến ứng dụng, và cờ false cho biết **message đó** chưa từng được giao. Phạm vi kết luận dừng ở *message/delivery*, không mở rộng sang các publication độc lập có cùng `eventId` hay cùng body.

### 3.1. Bốn câu nói cần ghi nhớ

| Phát biểu | Đúng? | Lý do |
| --- | :---: | --- |
| “`redelivered=true` nghĩa broker đang giao lại một message.” | ✅ | Phản ánh đường requeue/redelivery |
| “`redelivered=true` nghĩa nghiệp vụ đã chạy thành công lần trước.” | ❌ | Trước đó có thể chỉ gửi qua mạng hoặc crash trước handler |
| “`redelivered=false` nghĩa message broker này chưa có delivery trước.” | ✅ | Theo semantics RabbitMQ cho lần giao đó |
| “`redelivered=false` nghĩa logical event chưa từng được xử lý.” | ❌ | Publisher có thể publish nhiều message cùng business event |

Tài liệu AMQP mô tả `redelivered` là thông tin hỗ trợ, **không được dùng làm căn cứ duy nhất** để quyết định đã xử lý một sự kiện nghiệp vụ hay chưa.

### 3.2. Cờ nằm ở đâu?

Trong Java Client:

~~~java
boolean redelivered =
    delivery.getEnvelope().isRedeliver();

long deliveryTag =
    delivery.getEnvelope().getDeliveryTag();

String messageId =
    delivery.getProperties().getMessageId();
~~~

Trong Spring AMQP:

~~~java
Boolean redelivered =
    message.getMessageProperties().isRedelivered();

String messageId =
    message.getMessageProperties().getMessageId();
~~~

`redelivered` là metadata **nhận message**, còn `messageId` là property do **publisher đặt** nếu publisher chọn cung cấp. `messageId` không tự đảm bảo tính duy nhất.

## 4. Điều gì khiến broker giao lại cùng message?

Với consumer dùng **manual acknowledgement**, các trường hợp phổ biến gồm:

1. Consumer nhận delivery rồi gọi `basicNack(deliveryTag, false, true)`.
2. Consumer gọi `basicReject(deliveryTag, true)`.
3. Channel/connection mang các delivery chưa ACK bị đóng hoặc mất.
4. Process crash/SIGKILL trước khi ACK được broker xử lý.
5. Consumer bị dừng nhưng những delivery unacked không được ACK trước khi channel đóng.
6. Một cơ chế broker/queue chuyển delivery chưa xác nhận trở lại hàng đợi theo điều kiện tương ứng.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as RabbitMQ queue
    participant A as Consumer A
    participant B as Consumer B
    P->>Q: publish(eventId=evt-42)
    Q-->>A: basic.deliver(redelivered=false, tag=11)
    A->>A: Có thể đã chạy hoặc chưa chạy handler
    Note over A,Q: Connection A mất trước ACK
    Q-->>B: basic.deliver(redelivered=true, tag=3)
    B->>B: Check idempotency + process
    B->>Q: basic.ack(tag=3)
~~~

**Lưu ý:** Delivery tag `11` và `3` trong sơ đồ thuộc **các channel khác nhau**. Tag của delivery được cấp lại, không phải business event ID.

### 4.1. `basicCancel` có tự requeue message không?

Không. `basic.cancel(consumerTag)` ngừng subscription nhận delivery mới nhưng **không tự ACK/NACK các delivery đã nhận**. Nếu handler vẫn xử lý và ACK trên channel còn mở, nó có thể hoàn tất bình thường. Nếu channel đóng khi vẫn còn unacked, broker có thể requeue chúng rồi tạo redelivery.

### 4.2. ACK thành công và ACK bị mất

Nếu database đã commit nhưng ACK bị mất do mạng, broker có thể giao lại cùng message. Consumer mới phải kiểm tra **business transaction đã xảy ra chưa**, không nên suy luận chỉ từ redelivered.

Với một message bị broker requeue, lần giao tiếp theo thường có `redelivered=true`. Tuy nhiên điều này vẫn không xác định **tình trạng commit** của transaction bên ngoài RabbitMQ.

## 5. `redelivered=true` không chứng minh nghiệp vụ từng được thực hiện

Hai tình huống trái ngược có thể tạo **cùng cờ true**.

### Trường hợp A: chưa xử lý lần trước

~~~text
T0 Broker gửi delivery tới socket của Consumer A.
T1 Mạng đứt trước khi callback A nhận/giải mã message.
T2 Broker phát hiện connection mất, requeue unacked.
T3 Consumer B nhận redelivered=true.
T4 B mới là consumer đầu tiên thật sự chạy nghiệp vụ.
~~~

Nếu B bỏ qua message chỉ vì `redelivered=true`, sự kiện có thể **không bao giờ được xử lý**.

### Trường hợp B: đã xử lý lần trước

~~~text
T0 Consumer A nhận message.
T1 A ghi DB và COMMIT thành công.
T2 A gọi ACK, nhưng connection chết trước khi broker nhận.
T3 Broker requeue delivery chưa ACK.
T4 Consumer B nhận redelivered=true.
T5 Nếu không có idempotency, B có thể ghi DB/gọi API lần nữa.
~~~

Ở cả hai trường hợp, flag giống nhau. Chỉ có **trạng thái nghiệp vụ được ghi bền vững** hoặc một API idempotent có thể phân biệt xử lý còn thiếu với xử lý đã hoàn tất.

### 5.1. Vì sao không được viết “nếu true thì ACK luôn”?

Code kiểu sau rất nguy hiểm:

~~~java
if (delivery.getEnvelope().isRedeliver()) {
    channel.basicAck(
        delivery.getEnvelope().getDeliveryTag(), false);
    return;
}
processBusinessEvent();
~~~

Trong Trường hợp A, consumer sẽ **ACK bỏ** công việc chưa hề được xử lý. Điều đúng là **kiểm tra khóa nghiệp vụ/event ID** trong cơ chế lưu bền, rồi quyết định bỏ qua side effect hay xử lý.

## 6. `redelivered=false` vẫn có thể là duplicate của nghiệp vụ

Đây là điểm dễ bị bỏ sót nhất khi làm hệ thống message bất đồng bộ.

### 6.1. Publisher retry sau khi mất confirm

~~~mermaid
sequenceDiagram
    participant P as Order publisher
    participant B as RabbitMQ
    participant C as Billing consumer
    P->>B: publish(eventId=evt-42) lần 1
    B-->>P: publisher confirm ACK bị mất trên mạng
    B->>C: delivery publication #1, redelivered=false
    C->>C: Ghi nhận evt-42 và commit
    C->>B: consumer ACK
    Note over P: Không biết broker đã nhận publish chưa
    P->>B: retry publish(eventId=evt-42) lần 2
    B->>C: delivery publication #2, redelivered=false
    Note over C: Cùng logical event; broker message mới
    C->>C: Dedupe evt-42, không chạy side effect lần 2
    C->>B: consumer ACK
~~~

Cả publication #1 và #2 có thể có delivery đầu tiên với `redelivered=false`, vì publisher đã thực sự gửi **hai message**. Do đó `redelivered=false` không phải một “chứng nhận unique event”.

Publisher confirms xác nhận broker đã chấp nhận publish, **không** xác nhận consumer đã xử lý. Khi mất confirm, publisher có thể **không biết** broker đã nhận hay chưa, nên retry an toàn đòi hỏi dedupe phía consumer.

### 6.2. Outbox dispatcher chạy lại

Một transactional outbox có thể lưu event `evt-42`, worker publish nó rồi chết trước khi đánh dấu outbox row là `SENT`. Sau restart, dispatcher publish lại cùng row. Hai publication độc lập có thể cùng mang `eventId=evt-42` và mỗi lần giao đầu đều có flag `false`.

Transactional outbox tránh **mất event giữa DB commit và publish**, nhưng riêng outbox **không tự bảo đảm chỉ phát một lần** trong mọi trường hợp. Consumer vẫn cần idempotency.

### 6.3. Dữ liệu được backfill hoặc replay

Một công cụ reconciliation có thể gửi lại những event cũ để khôi phục một service. Publication mới thường có lần delivery đầu tiên là `redelivered=false`, mặc dù subscriber đã từng cập nhật business state từ event này nhiều ngày trước.

### 6.4. Một handler tự republish bản thất bại

Nếu ứng dụng tạo một publication mới sang retry exchange/queue, đây là **lần publish mới**, không phải cùng một broker delivery được requeue bằng `basicNack(..., true)`. Cờ redelivered ở lần giao mới **không phải bộ đếm tất cả các lần thử nghiệp vụ**.

## 7. Bảng kịch bản: dự đoán flag và quyết định xử lý

| Tình huống | `redelivered` ở delivery đang xét | Có thể là duplicate business? | Quyết định đúng |
| --- | --- | --- | --- |
| Lần giao đầu của một publication mới | `false` | Có thể | Kiểm tra event/business ID nếu side effect cần đúng một lần |
| `basicNack(requeue=true)` rồi nhận lại | Thông thường `true` | Có thể | Kiểm tra state rồi xử lý/ACK |
| Channel bị đóng khi unacked | Lần giao lại thường `true` | Có thể | Idempotency, ACK đúng channel mới |
| Publisher retry tạo publication thứ hai | Lần đầu của publication #2 có thể `false` | **Có** | Dedupe theo logical event |
| Outbox row được publish lại | Lần đầu publication mới có thể `false` | **Có** | Inbox unique constraint |
| Replay dữ liệu lịch sử | Thường `false` | **Có** | Event/version aware dedupe |
| Message được dead-letter rồi route sang queue khác | Không nên dựa vào flag để suy luận số lần xử lý toàn hành trình | Có thể | Xem `x-death` và event ID |
| Một event đi vào Audit và Billing queues khác nhau | Mỗi queue có lần giao đầu riêng, thường `false` | Không nhất thiết là lỗi | Dedupe **theo consumer nghiệp vụ** |
| Cờ true do lần giao trước thất bại trước callback | `true` | **Chưa chắc** đã xử lý | Không skip chỉ dựa vào flag |
| Poison message được requeue lặp | Thường `true` ở những lần sau | Có thể | Bounded retry, DLQ, điều tra lỗi |

**Không biến các chữ “thường” thành cam kết cho mọi plugin, giao thức hoặc phiên bản**. Bảng tập trung vào AMQP 0-9-1 và hành vi RabbitMQ; dữ liệu từ ứng dụng, DLX và tính bền vững còn có semantics riêng.

## 8. Tách bốn định danh dễ bị nhầm

| Trường | Nguồn | Phạm vi | Có phù hợp làm khóa dedupe không? |
| --- | --- | --- | --- |
| `deliveryTag` | Broker, mỗi channel consumer | Một channel, thay đổi giữa các lần giao | **Không** |
| `redelivered` | Broker delivery metadata | Lịch sử giao lại broker message | **Không** |
| `messageId` | Publisher đặt trong AMQP BasicProperties | Một publication hoặc hợp đồng producer | **Có điều kiện** — nếu publisher đảm bảo ổn định và unique theo logical event |
| `eventId` / business operation ID | Hợp đồng nghiệp vụ | Logical event hoặc operation | **Nên dùng**, nếu chuẩn hóa/unique ổn định |
| `correlationId` | Publisher/application | Nhóm request/trace | Thường **không** — nhiều message có thể cùng correlation |
| `consumerTag` | Broker/client khi đăng ký consumer | Subscription runtime | **Không** |

Ví dụ log minh họa:

~~~text
queue=billing.events
consumerTag=amq.ctag-D
deliveryTag=84
redelivered=true
messageId=pub-001
eventId=evt-42
correlationId=checkout-17
~~~

**Cẩn trọng:** Nếu publisher tạo `messageId` **mới mỗi lần retry** thì dùng `messageId` làm dedupe có thể không đủ. Hợp đồng cần nói rõ `eventId` được tạo khi nào, ai sở hữu, có giữ nguyên khi retry/republish không, và phạm vi duy nhất của nó là gì.

### 8.1. Không dedupe theo payload hash một cách máy móc

Hai payment attempts hợp lệ có thể có cùng amount, invoice và body nhưng là hai thao tác độc lập. Ngược lại, cùng một event có thể được serialize thành JSON với thứ tự field khác nhau hoặc bổ sung header/schema version.

Dedupe phải dựa trên **logical operation identity**, không dựa vào “body giống nhau” hoặc một delivery flag đơn lẻ.

## 9. Cơ chế ACK/NACK ảnh hưởng flag như thế nào?

### 9.1. Manual ACK

~~~java
channel.basicConsume(
    "billing.events",
    false,                 // manual ACK
    deliverCallback,
    cancelCallback
);
~~~

Với `autoAck=false`, broker đợi consumer gọi một trong các thao tác phù hợp:

- `basicAck(deliveryTag, false)`: hoàn tất delivery.
- `basicNack(deliveryTag, false, true)`: từ chối và yêu cầu **requeue**.
- `basicNack(deliveryTag, false, false)`: từ chối **không requeue**; có thể dead-letter nếu DLX cấu hình.
- `basicReject(deliveryTag, true/false)`: reject một delivery với lựa chọn requeue.

Nếu ACK được broker xử lý thành công, delivery đó không cần được giao lại. Nếu ACK không tới broker do mất connection, broker có thể requeue và phát delivery mới với `redelivered=true`.

### 9.2. AMQP autoAck khác Spring AUTO

| Chế độ | Hành vi |
| --- | --- |
| Java Client `basicConsume(queue, true, ...)` | **AMQP autoAck**: broker coi delivery được nhận, không chờ handler ACK |
| Java Client `basicConsume(queue, false, ...)` | Ứng dụng ACK/NACK rõ ràng |
| Spring listener `AcknowledgeMode.AUTO` | Framework ACK sau khi listener thành công, tùy container/policy |
| Spring `AcknowledgeMode.MANUAL` | Ứng dụng ACK/NACK trên channel |
| Spring `AcknowledgeMode.NONE` | Không manual ACK; gần với autoAck AMQP |

`redelivered=false` không thể sửa một cấu hình ACK sai. Nếu dùng AMQP autoAck trước khi DB commit, message có thể **mất** khi process chết mà không có cơ hội redelivery.

### 9.3. Requeue nóng có thể gây vòng lặp

Một handler cứ `basicNack(..., true)` rồi nhận lại cùng message có thể lặp nhanh, tăng CPU/network và không giải quyết lỗi dữ liệu. Cần phân loại transient/permanent errors, áp dụng retry có backoff, giới hạn attempts và DLQ. Trong RabbitMQ quorum queue, delivery limit và counters có thêm cơ chế riêng.

## 10. Demo Java Client: thấy `false → true → false` cho cùng event

Ví dụ này cố tình tạo **ba delivery**:

1. Publication đầu của event `evt-42`: broker giao lần đầu, `redelivered=false`. Consumer giả lập lỗi **trước khi tạo side effect**, NACK với `requeue=true`.
2. Broker giao lại **cùng message**, `redelivered=true`. Consumer xử lý một lần và ACK.
3. Publisher gửi **publication thứ hai cùng `eventId`**. Broker giao lần đầu của publication mới, `redelivered=false`. Consumer dựa vào `eventId` để bỏ qua side effect trùng rồi ACK.

Đây là **lab**, không phải chứng nhận chính thức về thứ tự các callback trong mọi deployment. Trong điều kiện test với một queue, một consumer, prefetch 1 và publish tuần tự theo latch, kết quả được thiết kế để dễ tái hiện.

### 10.1. Chạy trên RabbitMQ Java Client

Yêu cầu:

- Java 11+ và dependency Maven `com.rabbitmq:amqp-client` tương thích.
- Broker lab tại `localhost:5672`, user/password qua `RABBITMQ_USER` và `RABBITMQ_PASSWORD`.
- Connection có quyền configure queue và publish vào default exchange trong vhost lab.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class RedeliveredIsNotDedupLab {
    private static final String EVENT_ID = "evt-42";

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);

        try (Connection connection =
                 factory.newConnection("redelivered-lab");
             Channel consumer = connection.createChannel();
             Channel publisher = connection.createChannel()) {

            // Broker sinh queue lab exclusive; cleanup khi
            // declaring connection đóng.
            AMQP.Queue.DeclareOk declared =
                consumer.queueDeclare("", false, true, false, null);
            String queue = declared.getQueue();

            consumer.basicQos(1);

            AtomicInteger deliveries = new AtomicInteger();
            AtomicInteger businessExecutions = new AtomicInteger();
            Set<String> handled = ConcurrentHashMap.newKeySet();

            CountDownLatch firstFinished = new CountDownLatch(1);
            CountDownLatch duplicateFinished = new CountDownLatch(1);

            String consumerTag = consumer.basicConsume(
                queue, false,
                (tag, delivery) -> {
                    int n = deliveries.incrementAndGet();
                    long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                    boolean redelivered =
                        delivery.getEnvelope().isRedeliver();
                    String messageId =
                        delivery.getProperties().getMessageId();

                    System.out.printf(
                        "delivery=%d id=%s redelivered=%s%n",
                        n, messageId, redelivered);

                    if (n == 1) {
                        // Giả lập transient failure trước nghiệp vụ:
                        // broker sẽ giao lại CÙNG message.
                        consumer.basicNack(
                            deliveryTag, false, true);
                        return;
                    }

                    // DEMO ONLY: Set trong RAM không an toàn qua
                    // restart hoặc trên nhiều application instances.
                    if (handled.add(messageId)) {
                        businessExecutions.incrementAndGet();
                        System.out.println("BUSINESS APPLIED: " + messageId);
                    } else {
                        System.out.println("DUPLICATE SKIPPED: " + messageId);
                    }

                    consumer.basicAck(deliveryTag, false);

                    if (n == 2) {
                        firstFinished.countDown();
                    } else if (n == 3) {
                        duplicateFinished.countDown();
                    }
                },
                tag -> System.err.println("Cancelled: " + tag)
            );

            publisher.confirmSelect();

            publish(publisher, queue);
            if (!firstFinished.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "First message was not completed");
            }

            // Publication MỚI, cùng logical event ID:
            publish(publisher, queue);

            if (!duplicateFinished.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Duplicate message was not completed");
            }

            consumer.basicCancel(consumerTag);
            System.out.println(
                "deliveries=" + deliveries.get()
                + " businessExecutions=" + businessExecutions.get());
        }
    }

    private static void publish(Channel publisher, String queue)
            throws Exception {
        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(EVENT_ID)
                .contentType("text/plain")
                .build();

        publisher.basicPublish(
            "",                   // Default exchange
            queue,                // Routing key = queue name
            true,                 // mandatory
            props,
            "one-logical-operation".getBytes(StandardCharsets.UTF_8)
        );
        publisher.waitForConfirmsOrDie(5_000);
    }
}
~~~

### 10.2. Dự kiến quan sát

~~~text
delivery=1 id=evt-42 redelivered=false
delivery=2 id=evt-42 redelivered=true
BUSINESS APPLIED: evt-42
delivery=3 id=evt-42 redelivered=false
DUPLICATE SKIPPED: evt-42
deliveries=3 businessExecutions=1
~~~

Vì console callback bất đồng bộ, thứ tự dòng phụ trợ có thể thay đổi, nhưng phần lõi là **lần giao thứ ba có thể là `redelivered=false` dù event đã được xử lý**.

### 10.3. Những giới hạn bắt buộc hiểu

- `handled` là `ConcurrentHashMap.newKeySet()` **trong RAM** để demo; nó mất khi process restart, không chia sẻ giữa các instance và **không được dùng làm cơ chế dedupe production**.
- Queue broker-generated exclusive là tài nguyên lab, không bền qua connection close.
- Lần giao đầu bị NACK trước side effect; trong thực tế việc đã/ chưa thực hiện nghiệp vụ là bất định nếu consumer crash giữa chừng.
- `messageId` được publisher chủ động đặt cùng `EVENT_ID` trong cả hai publication; RabbitMQ không tự bảo đảm ID này unique.
- Code chỉ dùng một consumer và prefetch 1 để dễ theo dõi, không phải mẫu throughput cao.
- Mã không thay thế transaction và idempotent business operation; nội dung production ở các phần sau.

## 11. Java Client: cách xử lý an toàn trong handler

Một callback production cần có quyết định **dựa trên durable event ID**, không chỉ cờ `redelivered`:

~~~java
String eventId = delivery.getProperties().getMessageId();
long tag = delivery.getEnvelope().getDeliveryTag();
boolean redelivered = delivery.getEnvelope().isRedeliver();

if (eventId == null || eventId.isBlank()) {
    // Hợp đồng yêu cầu ID nhưng publisher không cung cấp.
    // Gửi sang DLQ nếu có cấu hình; không ACK như thành công.
    consumerChannel.basicNack(tag, false, false);
    return;
}

try {
    // service khác thực hiện DB transaction:
    // INSERT unique inbox record + business update trong CÙNG TX.
    processingService.processOnce("billing", eventId,
        delivery.getBody());

    // Dù processOnce trả "already processed" vẫn ACK
    // delivery hiện tại để loại trùng khỏi queue.
    consumerChannel.basicAck(tag, false);
} catch (RecoverableBusinessException e) {
    // Ví dụ: theo hệ thống, dùng bounded retry queue/DLX.
    consumerChannel.basicNack(tag, false, false);
}
~~~

Đây là **đoạn minh họa trong một consumer đã được cấu hình**, không phải Java class độc lập: `consumerChannel`, `processingService` và exception type thuộc ứng dụng. Đặc biệt:

1. **Không bao bọc `basicAck` trong catch rồi NACK cùng delivery khi ACK ném IOException**: broker có thể đã nhận ACK nhưng phản hồi mạng mất, hoặc channel không còn hợp lệ. Hãy để lifecycle/recovery xử lý; nghiệp vụ đã commit phải idempotent.
2. Không dùng `redelivered=true` làm điều kiện skip handler.
3. Khi xử lý thất bại, quyết định transient/permanent và retry/DLQ riêng.
4. Không ACK bằng channel khác vì delivery tag chỉ có phạm vi channel nhận.
5. Có thể log flag để quan sát, nhưng log không phải nguồn sự thật về processed business state.

## 12. Spring AMQP: đọc redelivered và ACK đúng thời điểm

Spring AMQP biểu diễn thông tin redelivery qua `MessageProperties.isRedelivered()` / `getRedelivered()` và có thể truyền qua các message headers do framework ánh xạ. Ví dụ dùng object `Message` để đọc metadata tường minh.

### 12.1. Listener dùng manual acknowledgement

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@Component
public class BillingInboxListener {
    private final BillingInboxService inbox;

    public BillingInboxListener(BillingInboxService inbox) {
        this.inbox = inbox;
    }

    @RabbitListener(
        id = "billingInbox",
        queues = "billing.invoice.paid",
        ackMode = "MANUAL"
    )
    public void onMessage(Message message, Channel channel)
            throws IOException {

        MessageProperties meta = message.getMessageProperties();
        long deliveryTag = meta.getDeliveryTag();

        boolean redelivered =
            Boolean.TRUE.equals(meta.isRedelivered());
        String eventId = meta.getMessageId();

        // Chỉ log metadata để quan sát; đừng dùng
        // redelivered làm điều kiện skip nghiệp vụ.
        System.out.println(
            "eventId=" + eventId
            + " redelivered=" + redelivered
            + " routingKey=" + meta.getReceivedRoutingKey());

        if (eventId == null || eventId.isBlank()) {
            channel.basicNack(deliveryTag, false, false);
            return;
        }

        try {
            String invoiceId = new String(
                message.getBody(), StandardCharsets.UTF_8);

            // @Transactional ở service bean khác đảm bảo
            // unique inbox + business UPDATE atomic trong DB.
            inbox.applyOnce(eventId, invoiceId);

        } catch (Exception problem) {
            // Lab policy: permanent/failed delivery đi DLX
            // nếu queue đã được cấu hình. Production cần
            // phân loại transient lỗi trước khi NACK.
            System.err.println("Processing failed: " + problem);
            channel.basicNack(deliveryTag, false, false);
            return;
        }

        // KHÔNG bắt IOException của ACK rồi NACK cùng tag.
        // Nếu ACK mất, lần giao lại sẽ bị dedupe trong DB.
        channel.basicAck(deliveryTag, false);
    }
}
~~~

**Lưu ý:** Queue `billing.invoice.paid` phải tồn tại; Spring `@RabbitListener` không tự bảo đảm topology hợp lệ. Với `ackMode="MANUAL"`, code có trách nhiệm settle mọi delivery, kể cả duplicate. Nếu NACK `requeue=false` mà queue không có DLX, broker có thể loại message; cần cấu hình DLQ trước production.

### 12.2. Dùng Spring `AcknowledgeMode.AUTO` có được không?

Có, miễn là listener thực hiện **giao dịch đồng bộ** hoặc async mode được framework quản lý đúng:

~~~java
@RabbitListener(queues = "billing.invoice.paid")
public void handle(Message message) {
    inbox.applyOnce(
        message.getMessageProperties().getMessageId(),
        new String(message.getBody(), StandardCharsets.UTF_8)
    );
    // Spring AUTO thường ACK khi method hoàn tất thành công.
}
~~~

Phải phân biệt Spring `AUTO` (container ACK **sau** handler) với AMQP `autoAck=true` (không chờ handler). Nếu một listener đẩy task vào thread pool rồi **trả về ngay**, container có thể ACK quá sớm nếu không dùng đúng cơ chế async consumer của framework.

## 13. Transactional Inbox: phát hiện duplicate bằng dữ liệu bền vững

Cơ chế phổ biến khi nghiệp vụ dùng relational database là **inbox table** với unique constraint.

### 13.1. Schema ví dụ PostgreSQL

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE invoices (
    invoice_id TEXT PRIMARY KEY,
    paid       BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

Khóa tổng hợp `(consumer_name, event_id)` có tác dụng:

- Một Billing subscriber xử lý mỗi event một lần theo business scope.
- Audit subscriber vẫn có thể xử lý **cùng event** trong scope khác.
- Hai instance Billing cùng tranh nhau một event ID không thể tạo hai bản inbox thành công nếu cùng dùng database với unique constraint.

### 13.2. Service Spring có transaction thật

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingInboxService {
    private final JdbcTemplate jdbc;

    public BillingInboxService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(String eventId, String invoiceId) {
        int claimed = jdbc.update(
            """
            INSERT INTO processed_events (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            "billing.invoice.paid", eventId
        );

        if (claimed == 0) {
            // Đã commit trước đó: đây là bản trùng logic.
            return;
        }

        int updated = jdbc.update(
            "UPDATE invoices SET paid = TRUE WHERE invoice_id = ?",
            invoiceId
        );
        if (updated != 1) {
            throw new IllegalStateException(
                "Unknown invoice: " + invoiceId);
        }

        // Khi method thành công, @Transactional commit
        // cả record inbox lẫn business state.
    }
}
~~~

Ví dụ dùng **Java text blocks** (Java 15+), Spring JDBC, transaction manager cho PostgreSQL và bảng theo schema trên. `@Transactional` cần được gọi qua **Spring proxy của bean khác** (như listener gọi `BillingInboxService`), không phải self-invocation làm transaction vô hiệu.

Nếu update thất bại và transaction rollback, **inbox insert cũng rollback**. Không có trạng thái “đã đánh dấu processed nhưng nghiệp vụ chưa chạy” nếu hai thao tác cùng một DB transaction.

### 13.3. Vì sao `SELECT exists` rồi `INSERT` không đủ?

Hai consumer có thể đồng thời:

~~~text
Consumer A: SELECT -> chưa thấy evt-42
Consumer B: SELECT -> chưa thấy evt-42
Consumer A: thực hiện side effect
Consumer B: thực hiện side effect
~~~

Nếu chỉ kiểm tra `SELECT` rồi xử lý bên ngoài transaction, cả hai có thể chạy. **Unique constraint + transactional insert** mới là ranh giới phối hợp giữa nhiều instance. Cơ chế khóa/transaction/isolation cần được thiết kế phù hợp với database đang dùng.

### 13.4. Dedupe key phải có phạm vi và thời hạn rõ

`eventId` cần được sinh từ nguồn đáng tin cậy và giữ nguyên qua retry. Nếu có multi-tenant, hãy dùng phạm vi `tenantId + consumerName + eventId` hoặc cấu trúc định danh tương đương phù hợp. Không dùng input tùy ý từ bên ngoài làm khóa mà không validate.

Nếu xóa các inbox records sau 7 ngày nhưng event replay có thể kéo dài 30 ngày, một event cũ có thể được xử lý lại. **Retention của inbox phải bao phủ** cửa sổ duplicate/replay có ý nghĩa nghiệp vụ, hoặc dùng business state/idempotency key bền hơn.

## 14. Trạng thái nghiệp vụ và tác động ngoài database

Transactional inbox hoạt động tốt khi **inbox record và state update nằm trong cùng database transaction**. Nhưng nếu handler gọi payment gateway, gửi email hoặc upload object storage, các side effect bên ngoài thường **không nằm trong transaction DB**.

Ví dụ:

~~~text
BEGIN DB TRANSACTION
  INSERT processed_events(evt-42)
COMMIT
CALL payment gateway
Process crash trước khi ghi kết quả payment
~~~

Lần xử lý lại thấy inbox record tồn tại và bỏ qua, trong khi payment có thể chưa chạy hoặc kết quả chưa rõ. Đây là một ví dụ **thiết kế inbox sai**: đánh dấu hoàn tất quá sớm.

### 14.1. Phương án an toàn hơn

- Với payment API, gửi **idempotency key** ổn định được payment gateway hỗ trợ.
- Lưu **operation state** như `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED` với quy tắc chuyển trạng thái/lease rõ ràng.
- Dùng transactional outbox để yêu cầu một worker khác thực hiện side effect, không ACK message trước khi lưu bền vững yêu cầu đó.
- Có reconciliation để xác nhận trạng thái bên ngoài khi timeout/connection loss.
- Đừng dùng `redelivered` hay `messageId` do client không đáng tin làm bằng chứng tiền đã được thu.

### 14.2. Exactly-once business effect là thiết kế nhiều lớp

RabbitMQ có publisher confirms và consumer acknowledgements, nhưng chúng không tạo một transaction nguyên tử bao gồm **publisher → broker → consumer → database → external API**. Hãy thiết kế *effectively once* cho từng business operation thay vì tuyên bố AMQP flag có thể chứng minh exactly-once processing.

## 15. Publisher side: outbox, confirms và lý do phát sinh hai publication

Một publisher có thể dùng outbox:

~~~text
Trong DB transaction:
  UPDATE order SET status=PAID
  INSERT outbox(eventId=evt-42, payload=...)
  COMMIT

Dispatcher:
  publish evt-42
  chờ publisher confirm
  đánh dấu outbox row đã gửi
~~~

Nếu dispatcher nhận confirm nhưng crash **trước** khi đánh dấu row là sent, sau restart nó có thể publish lại event. Lúc này consumer có thể nhận một publication mới với `redelivered=false` nhưng `eventId=evt-42` đã xử lý.

**Điều quan trọng:**

1. Giữ event ID ổn định trong outbox row.
2. Bật publisher confirms và xử lý kết quả không chắc chắn khi timeout.
3. Khi nghiệp vụ đòi hỏi route vào queue, bật mandatory returns/alternate exchange monitoring.
4. Đừng xem publisher confirm ACK là consumer ACK.
5. Thiết kế consumer idempotent dù outbox đã được triển khai đúng.

## 16. DLX, retry và `x-death`: đây là các tín hiệu khác

Khi consumer `basicNack(requeue=false)` hoặc message hết TTL/đạt giới hạn liên quan, queue có thể **dead-letter** message sang một dead-letter exchange nếu được cấu hình. RabbitMQ ghi nhận lịch sử dead-letter qua header `x-death` trong AMQP 0-9-1.

~~~mermaid
flowchart LR
    P["Publisher"] --> EX["Exchange chính"]
    EX --> Q["Work queue"]
    Q -->|"NACK requeue=false"| DLX["Dead-letter exchange"]
    DLX --> R["Retry queue với TTL / DLQ"]
    R -->|"TTL / route trở lại"| EX
~~~

Trong tuyến này có thể có **nhiều lần enqueue/delivery qua nhiều queue**. `redelivered` của lần giao hiện tại không phải “tổng số attempts nghiệp vụ trên toàn bộ tuyến”.

### 16.1. `x-death` dùng để làm gì?

`x-death` có thể chứa các thông tin như:

- Tên queue nơi message bị dead-letter.
- Reason: `rejected`, `expired`, `maxlen`, `delivery_limit` theo điều kiện.
- Count theo cặp queue/reason.
- Thông tin exchange/routing và thời điểm tương ứng.

**Nhưng:** `x-death` chỉ ghi nhận các sự kiện **dead-letter**, không đếm mọi `basicNack(requeue=true)`, không đếm publisher retry và cũng không chứng minh một business side effect đã hoàn thành.

Tài liệu RabbitMQ lưu ý các sự kiện x-death được **nén theo queue và reason**, nên không coi nó là log thô từng attempt riêng lẻ theo đúng thứ tự thời gian.

### 16.2. Republish khác broker requeue

| Cơ chế | Có publication mới? | Metadata cần đọc | Ý nghĩa |
| --- | :---: | --- | --- |
| `basicNack(..., requeue=true)` | Không tạo một publish client mới | `redelivered`, delivery tag mới | Broker giao lại message đang chờ |
| DLX nội bộ chuyển message đến exchange khác | Có bước republish nội bộ | `x-death`, routing key sau DLX | Hành trình retry/dead-letter |
| Application consume rồi `basicPublish` lại | **Có** | Event ID, message ID, application attempt header | Publication mới, có thể `redelivered=false` |
| Outbox dispatcher chạy lại | **Có** | Stable event ID, publisher confirms | Duplicate logical event, flag có thể false |

Vì DLX/republish có semantics riêng, **không suy luận số lần business processing chỉ bằng `redelivered` hoặc `x-death`**.

### 16.3. DLQ cần giữ thông tin gốc để điều tra

Nếu message vào DLQ, nên giữ `eventId`, schema version, error type, firstSeenAt và original routing metadata phù hợp. Đừng ghi payload có PII/secret tràn lan vào DLQ dashboard hoặc log; quyền đọc DLQ phải được kiểm soát.

## 17. Quorum queue: delivery counters không thay thế idempotency

RabbitMQ quorum queue có hỗ trợ **poison message handling** và các counter liên quan redelivery/requeue, ví dụ `x-delivery-count`. Nhưng chúng phục vụ **tính toán và giới hạn attempts tại broker**, không cung cấp khóa duy nhất của logical business event.

### 17.1. Khác biệt RabbitMQ 4.3

Tài liệu RabbitMQ 4.3 mô tả hai bộ đếm riêng:

- `acquired-count`: phản ánh số lần message quay trở lại/requeue theo semantics quorum.
- `delivery-count`: tăng đối với những lần **delivery attempt bị coi là thất bại** theo tiêu chí broker.

So với các bản trước, việc **return/requeue** không được tính hoàn toàn giống failed delivery trong mọi trường hợp; cần đọc **tài liệu đúng phiên bản** và policy của quorum queue. Các metadata/header mà client quan sát có thể phụ thuộc protocol và broker version.

Điểm bất biến: dù counter của quorum là 0, 1 hay 20, **publisher vẫn có thể publish một event ID nhiều lần thành các message khác nhau**. Không dùng counter làm dedupe key.

### 17.2. Delivery limit và dead-letter

Khi một quorum queue vượt giới hạn delivery attempts theo chính sách, message có thể bị dead-letter (nếu có DLX phù hợp) hoặc bị loại theo cấu hình. Điều này giúp ngăn poison message requeue vô hạn nhưng **không bảo đảm business effect exactly once**.

Với at-least-once dead-lettering của quorum queue, tài liệu RabbitMQ cũng đề cập khả năng **duplicate ở DLX target queue** trong một số tình huống retry xác nhận. Càng cần giữ event ID bền vững và consumer idempotent.

## 18. Hai queue cùng nhận một event: không được dedupe sai phạm vi

Giả sử publisher phát `OrderPaid(evt-42)` vào topic exchange:

~~~mermaid
flowchart LR
    O["Order Publisher<br/>evt-42"] --> E["commerce.events"]
    E -->|"order.paid"| B["billing.events"]
    E -->|"order.#"| A["audit.events"]
    B --> CB["Billing consumer"]
    A --> CA["Audit consumer"]
    CB --> DB["Billing DB / inbox"]
    CA --> AD["Audit DB / inbox"]
~~~

Một event có thể được **cả Billing và Audit xử lý hợp lệ**. Dedupe kiểu “eventId đã thấy ở bất kỳ service nào thì không ai xử lý nữa” là sai.

Hãy dùng scope **(consumer name, event ID)** trong inbox:

~~~text
("billing.order-paid", "evt-42") -> Billing đã xử lý
("audit.order-events", "evt-42")  -> Audit vẫn cần xử lý
~~~

Ngược lại, nếu ba instance Billing cùng consume **một queue**, chúng là competing consumers. Inbox cùng consumerName và eventId có thể ngăn side effect lặp khi broker redelivery hoặc publisher duplicate.

### 18.1. Ranh giới idempotency theo nghiệp vụ

Cùng một event có thể kích hoạt **hai loại side effect khác nhau** trong cùng service, ví dụ cập nhật ledger và gửi notification. Nếu chúng có vòng đời/retry độc lập, có thể cần hai operation keys hoặc hai inbox consumers riêng. Không ép một flag redelivered thành quyết định “đã xong hết mọi hành động”.

## 19. Có nên tối ưu dựa vào `redelivered` không?

RabbitMQ Reliability Guide giải thích cờ redelivered có thể dùng như **hint**. Một ứng dụng xử lý rất nhiều event có thể dùng cờ để **ưu tiên kiểm tra trùng** ở một đường rẻ hơn, nhưng phải hiểu rõ phạm vi bảo đảm.

### 19.1. Khi nào không nên bỏ qua kiểm tra?

Nếu hệ thống có bất kỳ khả năng nào sau đây thì **không nên bypass inbox dựa trên `redelivered=false`**:

- Publisher retry khi mất confirm.
- Outbox có thể publish lại.
- Replay/backfill định kỳ.
- Consumer tự republish message.
- DLX/retry có thể đưa event qua queue khác.
- Nhiều nguồn producer có thể phát cùng business operation.
- Có yêu cầu kiểm soát side effect chính xác trong nhiều instance.

Đây là phần lớn các hệ thống message phục vụ nghiệp vụ quan trọng.

### 19.2. Khi nào cờ vẫn hữu ích?

- Ghi log, trace và metrics redelivery.
- Phân biệt sự kiện broker requeue thường gặp trong incident.
- Chọn mức độ logging/diagnostics (không log payload nhạy cảm).
- Gợi ý phân tích queue ACK timeout, consumer crash hoặc requeue storm.

**Không dùng flag true để ACK bỏ message. Không dùng flag false để miễn kiểm tra event ID trong hệ thống có duplicate logical event.**

## 20. Kiểm tra đường xử lý theo trạng thái event

Một state machine nghiệp vụ nên phản ánh trạng thái thực thay vì chỉ một boolean transport:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> DUPLICATE: Inbox key đã commit
    RECEIVED --> PROCESSING: Claim key mới
    PROCESSING --> SUCCEEDED: Business transaction commit
    PROCESSING --> RETRYABLE: Transient failure
    PROCESSING --> FAILED: Permanent invalid data
    DUPLICATE --> ACKED: ACK không làm lại side effect
    SUCCEEDED --> ACKED: ACK sau commit
    RETRYABLE --> RETRY: Bounded retry / DLX
    FAILED --> DLQ: NACK requeue=false nếu có DLX
    ACKED --> [*]
    RETRY --> [*]
    DLQ --> [*]
~~~

**Quan trọng:** Một event có thể ở trạng thái `SUCCEEDED` trong DB nhưng lần ACK tương ứng không đến RabbitMQ. Broker vẫn có thể redeliver; lần nhận tiếp theo đi theo nhánh **DUPLICATE → ACKED** dựa trên inbox commit.

### 20.1. Không trộn “delivered”, “processed”, “published”

- Publisher confirm xác nhận broker nhận publish theo semantics broker/queue.
- `redelivered` nói về lịch sử giao lại của một message.
- Consumer ACK xác nhận delivery phía broker.
- DB transaction/outbox nói về business state.
- Trạng thái của external gateway cần được đối soát độc lập.

Các lớp này có thể lệch nhau khi mạng/process lỗi. Không có một flag nào đại diện hoàn toàn cho trạng thái end-to-end.

## 21. Quan sát và cảnh báo trong production

### 21.1. Gợi ý metrics ứng dụng

| Metric gợi ý | Ý nghĩa | Điều cần điều tra khi tăng |
| --- | --- | --- |
| `consumer_redelivered_total` | Delivery có flag true | Channel crash, NACK requeue, shutdown không drain |
| `consumer_duplicate_event_total` | Inbox nhận event ID đã commit | Publisher retry, outbox replay, duplicate publication |
| `consumer_process_once_total` | Event ID được xử lý nghiệp vụ lần đầu theo scope | So khớp lượng business operations |
| `consumer_ack_failures_total` | Không gửi được ACK hoặc channel đóng | Có nguy cơ redelivery |
| `consumer_nack_requeue_total` | Requeue trực tiếp | Hot loop, lỗi downstream |
| `consumer_dlq_total` | Message lỗi sang DLQ | Poison message, schema mismatch |
| `publisher_confirm_timeout_total` | Producer không biết kết quả publish | Có nguy cơ publish lại |
| `publisher_returns_total` | Unroutable mandatory publications | Sai exchange/binding, topology migration |
| `inbox_conflict_total` | Unique constraint cho thấy duplicate logic | Dedupe hoạt động hoặc producer phát lặp |
| `queue_messages_unacked` | Delivery chưa ACK | Handler chậm, prefetch quá cao |
| `queue_messages_ready` | Backlog chưa giao | Consumer thiếu capacity |
| `quorum_delivery_limit_total` | Message vượt giới hạn delivery (nếu instrument được) | Poison message/loop |

Đây là **tên metric gợi ý** chứ không phải toàn bộ tên metric mặc định RabbitMQ/Prometheus. Hãy ánh xạ theo exporter, application tracing và phiên bản broker thực tế.

**Một hệ thống có thể có rất ít `redelivered=true` nhưng vẫn có nhiều `inbox_conflict`** nếu chủ yếu duplicate đến từ producer. Bởi vậy không dùng riêng redelivery rate làm KPI cho “không có duplicate business”.

### 21.2. Log tối thiểu để điều tra

~~~text
service=billing
queue=billing.invoice.paid
consumerTag=amq.ctag-123
deliveryTag=55
redelivered=false
eventId=evt-42
messageId=evt-42
routingKey=order.paid
inboxOutcome=DUPLICATE
ackOutcome=SENT
~~~

Trường `inboxOutcome=DUPLICATE` cùng `redelivered=false` **không mâu thuẫn**: event đã được xử lý trước đó qua một publication khác.

### 21.3. Không dùng metric như bằng chứng tuyệt đối

ACK gửi đi chưa bảo đảm broker đã nhận nếu connection gặp sự cố; số duplicate ghi trong RAM chưa chắc đã flush; message có thể đang retry ở queue khác. Khi incident, đối soát event ID giữa publisher outbox, inbox DB, queue/DLQ và business records.

## 22. Điều tra bằng Management UI và RabbitMQ CLI

Nếu RabbitMQ Management Plugin ở `http://localhost:15672`:

1. Mở **Queues and Streams**, kiểm tra queue đang consume.
2. Quan sát `Ready`, `Unacked`, consumer count, delivery/ack rates và redeliveries theo UI.
3. Kiểm tra có nhiều consumer cùng queue, prefetch/concurrency và consumer shutdown bất thường không.
4. Xem `Exchanges` và bindings để loại trừ fanout hoặc nhiều queue nhận **đúng thiết kế**.
5. Nếu dùng DLX, kiểm tra retry queue/DLQ, `x-death` và chính sách TTL/delivery-limit.
6. Đối chiếu log producer confirm/timeout với inbox conflict tại consumer.
7. Khi nghi trùng do publisher, tìm các publication có **cùng event ID**, không chỉ những delivery có `redelivered=true`.

Với Docker Compose service `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_consumers
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
~~~

Chọn đúng **virtual host** nếu môi trường không dùng `/`. Phiên bản CLI có thể thay đổi field; xem `rabbitmqctl ... --help`.

Không dùng lệnh purge/delete queue để “loại duplicate” trong production: hành động đó cũng xóa những message còn cần được xử lý.

## 23. Kiểm thử xác định: chứng minh hai mặt của vấn đề

### 23.1. Test A: broker requeue → `redelivered=true`

1. Tạo queue lab riêng, manual ACK, prefetch=1.
2. Publish một event `evt-A` vào queue.
3. Consumer nhận `evt-A` lần đầu với `redelivered=false`.
4. Trước khi làm side effect, gọi `basicNack(deliveryTag, false, true)`.
5. Broker giao lại message. Quan sát `redelivered=true`.
6. Xử lý idempotently rồi ACK.

**Kết luận:** Cờ true không chứng minh lần giao đầu đã xử lý; ở test này ta **cố tình chưa xử lý**.

### 23.2. Test B: hai lần publish cùng event ID → cả hai `false`

1. Bắt đầu bằng queue lab mới, không có consumer khác.
2. Publish `evt-B` một lần, nhận và ACK, ghi inbox.
3. Publish `evt-B` lần hai bằng một lệnh publish khác, **giữ nguyên eventId/messageId**.
4. Nhận delivery lần đầu của publication #2.
5. Kiểm tra `redelivered=false` nhưng inbox unique constraint cho thấy `evt-B` đã xử lý.
6. ACK bản trùng mà không tạo side effect mới.

**Kết luận:** Một logical duplicate không bắt buộc có redelivery flag true.

### 23.3. Test C: commit thành công nhưng ACK mất

1. Consumer dùng DB transactional inbox.
2. Publish `evt-C`.
3. Consumer commit inbox + business update thành công.
4. Trong lab, đóng channel/connection **trước khi ACK**.
5. Mở consumer mới; broker giao lại delivery.
6. Consumer thấy `redelivered=true` và inbox đã có `evt-C`.
7. Không thực hiện side effect nữa, ACK bản giao lại.

Đây là tình huống at-least-once bình thường. Cần queue durable riêng và publisher confirm/persistent message khi muốn thử qua restart broker; không dùng exclusive queue ephemeral rồi mong nó tồn tại.

### 23.4. Test D: replay và fanout

1. Tạo hai queue `audit.events` và `billing.events` cùng bind với một event.
2. Publish `evt-D`, kiểm tra mỗi queue nhận bản phân phối độc lập.
3. Đảm bảo inbox Billing không chặn Audit xử lý cùng `evt-D`.
4. Publish lại `evt-D` như một replay từ outbox; mỗi service phải dedupe trong **scope của mình**.
5. Kiểm tra redelivered flag trên publication mới và inbox conflicts.

### 23.5. Bảng ghi kết quả

| Case | Broker message cùng bản cũ? | Event ID đã từng được xử lý? | `redelivered` mong đợi | Business effect lần này |
| --- | --- | --- | --- | --- |
| A: requeue trước xử lý | Có | Chưa | `true` ở lần giao lại | Chạy một lần |
| B: publisher publish lặp | **Không** | Có | `false` ở lần giao đầu của bản mới | Bỏ qua |
| C: commit rồi mất ACK | Có | Có | `true` ở lần giao lại | Bỏ qua |
| D: subscriber khác cùng event | Bản phân phối tại queue khác | Tùy scope | Thường `false` | Audit và Billing mỗi bên xử lý hợp lệ |

**Không làm các test mất connection, requeue, xóa queue hay phát lại payment thật trên môi trường production.** Dùng vhost, queue, database và event ID riêng cho lab.

## 24. Khắc phục sự cố theo triệu chứng

| Hiện tượng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Có duplicate trong DB nhưng mọi delivery log `redelivered=false` | Publisher retry, outbox republish, replay | Tìm cùng `eventId` ở publisher/outbox; thêm inbox |
| `redelivered=true` nhưng inbox chưa có event | Lần giao trước chưa chạy/commit | Xử lý bình thường, không skip |
| `redelivered=true` và inbox đã có event | ACK mất sau commit hoặc đã xử lý trước | ACK bản hiện tại, không side effect lại |
| Duplicate xảy ra sau consumer restart | Unacked requeue hoặc publisher chạy lại | Trace ACK, publisher confirms, inbox |
| `redelivered` luôn false mà retry nhiều lần | Retry bằng republish publication mới | Theo dõi event ID + application attempt |
| `redelivered=true` liên tục | Requeue hot loop, consumer lỗi/crash | Bounded retry + backoff + DLQ |
| Inbox record có nhưng external API chưa chạy | Đánh dấu processed quá sớm | Sửa operation state/outbox, reconciliation |
| Hai service khác nhau bị dedupe mất event | Inbox key không có consumer scope | Khóa `consumer_name + event_id` |
| Hai instance cùng làm side effect | Check-then-act không có transaction/unique constraint | DB unique insert + atomic business update |
| Quorum message rơi DLQ sau nhiều lần | Delivery limit, poison message | Kiểm tra x-delivery-count/x-death và policy theo version |
| ACK trên channel khác báo unknown delivery tag | Delivery tag chỉ có phạm vi channel | ACK đúng channel; không dùng tag làm event ID |
| Message có `messageId=null` | Publisher không đặt property | Quy định event ID bắt buộc, validate và xử lý invalid |

### 24.1. Đừng dùng redelivered để làm counter retry

Nếu yêu cầu “tối đa 5 lần thử” cần một chiến lược rõ ràng:

- Application retry attempts trong event metadata/DB.
- Quorum queue delivery count/limit với semantics phiên bản phù hợp.
- DLX/retry queue và `x-death` trong phạm vi lịch sử dead-letter.
- Bounded retry, backoff, DLQ và cảnh báo poison messages.

Cờ `redelivered` chỉ là **boolean**, không đếm được số attempts cũng không biết lần trước có business commit hay chưa.

## 25. Sai lầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “`redelivered=true` nghĩa xử lý rồi.” | Chỉ là dấu hiệu broker từng giao/requeue; có thể chưa chạy handler |
| “`redelivered=false` nghĩa event chưa từng tồn tại.” | Publication mới có thể là logical duplicate |
| “Nếu true thì ACK luôn để tránh double charge.” | Có thể ACK bỏ event chưa xử lý |
| “Nếu false thì bỏ qua inbox check.” | Publisher retry/outbox replay tạo duplicate với false |
| “`redelivered` do publisher tự set.” | Là delivery metadata do broker cung cấp |
| “`messageId` luôn do RabbitMQ tự sinh unique.” | Publisher thường phải tự cung cấp và giữ ổn định |
| “`deliveryTag` dùng dedupe xuyên restart.” | Chỉ dùng ACK/NACK trên channel hiện tại |
| “`correlationId` luôn là business event ID.” | Correlation có thể gom nhiều event/request |
| “Mọi retry đều làm `redelivered=true`.” | Republish tạo publication mới, lần giao đầu có thể false |
| “`x-death` là số lần consumer xử lý.” | Chỉ ghi lịch sử dead-letter theo queue/reason |
| “Publisher confirms ngăn duplicate hoàn toàn.” | Confirm mất có thể làm producer retry publication đã được nhận |
| “ACK sau commit bảo đảm never duplicate.” | Có cửa sổ commit xong nhưng broker chưa nhận ACK |
| “Inbox trong HashSet RAM là đủ.” | Crash/multiple instances làm mất trạng thái |
| “Một global event ID table chặn cả Billing lẫn Audit.” | Phải dedupe theo consumer nghiệp vụ |
| “Quorum replication loại bỏ duplicate logic.” | Quorum tăng độ tin cậy lưu trữ; không thay idempotency |
| “Không có redeliveries trong metric nghĩa không có business duplicate.” | Cần đo cả inbox conflicts/outbox retries |

## 26. Câu hỏi tự kiểm tra

1. `redelivered` thuộc delivery envelope hay `AMQP.BasicProperties` do publisher điền?
2. Vì sao `redelivered=true` không chứng minh callback đã chạy?
3. Khi publisher mất confirm rồi publish lại cùng event ID, flag của publication thứ hai có thể là gì?
4. Sự khác nhau giữa broker requeue và application republish là gì?
5. Vì sao một event đi vào hai queue khác nhau không tự bị xem là lỗi duplicate?
6. `deliveryTag` có thể dùng làm primary key của `processed_events` không? Vì sao?
7. `messageId` và `eventId` cần có hợp đồng gì để dedupe an toàn?
8. Vì sao `SELECT exists` trước side effect không bảo vệ được hai consumer chạy đồng thời?
9. Tại sao `INSERT ... ON CONFLICT DO NOTHING` và business update nên nằm trong cùng transaction?
10. Nếu DB commit xong nhưng ACK lỗi, consumer mới phải hành động ra sao?
11. Khi external payment API thành công nhưng DB record còn `PENDING`, làm thế nào đối soát?
12. `x-death` có đếm tất cả basicNack(requeue=true) không?
13. Quorum delivery counter có thể thay thế khóa event ID không?
14. Vì sao dừng consumer bằng `basicCancel` chưa xử lý các delivery unacked?
15. Spring `AcknowledgeMode.AUTO` và AMQP `autoAck=true` khác nhau như thế nào?
16. Khi một handler bắt lỗi ACK rồi thử NACK cùng tag, nguy cơ gì xảy ra?
17. Vì sao `redelivered=false` vẫn có thể đi kèm inbox outcome `DUPLICATE`?
18. Nếu giữ inbox records 7 ngày nhưng event replay 30 ngày, rủi ro gì?
19. Làm sao phân biệt tăng broker redelivery vì crash với duplicate publication vì outbox?
20. Cần những metric/log fields nào khi điều tra một event bị xử lý hai lần?

## 27. Checklist trước khi triển khai

- [ ] Producer tạo **eventId/business operation ID** ổn định, duy nhất theo hợp đồng.
- [ ] Mỗi lần retry/republish cùng logical event **giữ nguyên ID**.
- [ ] Consumer không dùng `redelivered` để quyết định đã xử lý hay chưa.
- [ ] Dùng **transactional inbox/unique constraint** hoặc cơ chế idempotency bền vững tương đương.
- [ ] Khóa dedupe có **consumer scope**, tenant scope và retention hợp lý.
- [ ] Business update và đánh dấu processed nằm trong **cùng transaction** khi áp dụng cùng DB.
- [ ] Nếu có external API, dùng idempotency key, operation state và reconciliation.
- [ ] ACK chỉ sau khi xử lý/ghi nhận thành công; ACK đúng delivery tag trên channel nhận.
- [ ] Lỗi transient có retry/backoff/giới hạn; lỗi permanent được đưa DLQ theo policy.
- [ ] Không requeue nóng vô hạn một poison message.
- [ ] Publisher confirms và mandatory returns được xử lý, nhưng không coi confirm là consumer ACK.
- [ ] Có phân biệt broker redelivery, producer duplicate publish, outbox replay và fanout hợp lệ.
- [ ] DLX/`x-death` và quorum delivery counters được hiểu đúng theo broker version.
- [ ] Metrics theo dõi `redelivered` **và** `inbox_conflict`, ACK failures, queue Ready/Unacked.
- [ ] Không log PII, token hoặc payload đầy đủ trong cảnh báo duplicate.
- [ ] Có kiểm thử cả “`true` nhưng chưa xử lý” và “`false` nhưng đã xử lý”.
- [ ] Đã thử nghiệm shutdown/recovery, mất confirm, republish và nhiều consumer trong lab.

## 28. Tổng kết

Cờ **`redelivered`** của RabbitMQ trả lời câu hỏi **“broker có đang giao lại message này không?”**, **không** trả lời câu hỏi **“sự kiện nghiệp vụ này đã từng tạo side effect thành công chưa?”**.

- `redelivered=true` là dấu hiệu giao lại sau requeue nhưng **lần giao trước có thể chưa tới handler**.
- `redelivered=false` cho biết lần giao đầu của broker message này, nhưng **publisher có thể đã publish cùng logical event ở message khác**.
- Cả hai chiều đều cho thấy **không thể sử dụng flag làm cơ chế deduplication hoàn chỉnh**.
- Dedupe production phải gắn với **event/business ID bền vững**, scope của consumer và transaction/idempotent operation phù hợp.
- Publisher confirms, consumer ACK/NACK, retry/DLX, quorum queue và bảo vệ tải giải quyết những vấn đề riêng; chúng không thay thế trạng thái business đã commit.

Trong Java Client, đọc `delivery.getEnvelope().isRedeliver()` để quan sát; trong Spring AMQP, dùng `MessageProperties.isRedelivered()`. Để quyết định có làm lại nghiệp vụ hay không, hãy kiểm tra **inbox/operation state** và chỉ ACK sau khi kết quả xử lý đã được ghi nhận theo hợp đồng.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumers: Delivery Metadata](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — AMQP 0-9-1 Conformance](https://www.rabbitmq.com/docs/specification)
- [RabbitMQ — RabbitMQ 4.3 Release Notes](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [Spring AMQP — MessageProperties API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/core/MessageProperties.html)
- [Spring AMQP — Resilience and Broker Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
