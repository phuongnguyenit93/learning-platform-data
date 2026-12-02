# Durable queue và vòng đời qua lần khởi động lại broker

Giả sử `Order Service` gửi một sự kiện `order.created` vào RabbitMQ lúc 10:00. Đến 10:01, broker phải khởi động lại để bảo trì. Lúc hệ thống hoạt động trở lại, queue chứa sự kiện có còn không? Thông điệp đang chờ có còn không? Nếu consumer đã nhận nhưng chưa ack, chuyện gì xảy ra? Câu trả lời phụ thuộc **không chỉ vào cờ `durable` của queue**, mà còn vào cách publish message, kiểu queue, trạng thái xác nhận, nơi lưu dữ liệu và nguyên nhân broker ngừng hoạt động.

Bài học thuộc chương **Hàng đợi** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Nội dung tập trung vào **durable queue**, vòng đời khi RabbitMQ restart và cách kiểm chứng bằng RabbitMQ Java Client, Spring AMQP. Đây là nền tảng để thiết kế luồng gửi nhận bất đồng bộ có publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu học tập

Sau bài này, bạn cần:

1. Phân biệt **định nghĩa queue bền vững** với **tính bền vững của message**.
2. Dự đoán vòng đời của durable queue, transient queue, message persistent và message transient khi broker restart.
3. Hiểu ảnh hưởng của **ack**, message đang `ready`, message `unacknowledged` và hành vi redelivery.
4. Khai báo queue durable bằng **AMQP Java Client** hoặc **Spring AMQP**.
5. Thực hiện một lab khởi động lại broker và **đối chiếu kết quả thực tế**.
6. Nhận diện vì sao **durable queue không đồng nghĩa high availability, exactly-once hoặc backup dữ liệu**.

## 2. Bản chất của durable queue

RabbitMQ dùng **queue** để nhận message đã được exchange định tuyến và giữ chúng chờ giao cho consumer. Khi khai báo queue trong AMQP 0-9-1, publisher/consumer hoặc quy trình tạo topology có thể chỉ định thuộc tính `durable`.

- **`durable=true`**: định nghĩa queue được RabbitMQ quản lý theo chế độ bền vững để tồn tại qua **broker restart** khi dữ liệu của node còn nguyên và điều kiện khôi phục được đáp ứng.
- **`durable=false`**: queue thuộc loại không bền (*transient*); RabbitMQ không cam kết giữ định nghĩa queue qua broker restart. Với một lần khởi động lại thông thường, queue này bị mất và cần được khai báo lại.

~~~mermaid
flowchart LR
    P["Publisher"] -->|"persistent / transient message"| E{"Durable exchange<br/>orders.events"}
    E -->|"binding"| Q[("Durable queue<br/>orders.created.q")]
    Q -->|"delivery"| C["Consumer"]
    Q -.->|"metadata + dữ liệu đáp ứng điều kiện"| D[("Node storage")]
    R["Restart RabbitMQ<br/>giữ nguyên dữ liệu"] -.->|"khôi phục định nghĩa queue"| Q
~~~

**`durable` mô tả vòng đời của chính queue**, không phải một tùy chọn để broker “lưu tất cả thông điệp mãi mãi”. Một queue durable có thể hoàn toàn trống, có message bị ack và xóa, có message hết TTL, bị giới hạn chiều dài hoặc bị chuyển dead-letter.

### So sánh nhanh

| Đặc tính | Durable queue | Transient queue |
| --- | --- | --- |
| Khai báo AMQP 0-9-1 | `durable=true` | `durable=false` |
| Định nghĩa tồn tại qua restart khi dữ liệu node được giữ | **Được thiết kế để tồn tại** | **Không được bảo đảm**, thường bị loại |
| Bản thân queue bảo đảm message trong đó không mất? | **Không** | **Không** |
| Phù hợp công việc nền cần tiếp tục sau bảo trì | Thường phù hợp | Thường không |
| Phù hợp queue tạm cho một phiên kết nối | Không nhất thiết | Thường phù hợp, kết hợp exclusive/auto-delete theo yêu cầu |
| Tự tạo bản sao trên nhiều node? | **Không** | **Không** |

**Lưu ý:** `durable`, `exclusive` và `autoDelete` là những thuộc tính khác nhau; mỗi thuộc tính kiểm soát một phần vòng đời.

## 3. Durable queue khác persistent message ở điểm nào?

Một **durable queue** làm cho *định nghĩa queue* có khả năng được khôi phục sau restart. Một **persistent message** là message do publisher đánh dấu lưu bền bằng thuộc tính `delivery_mode=2` của AMQP 0-9-1. Với **classic queue**, để bảo vệ cả queue lẫn message qua restart thông thường, nên kết hợp queue durable và message persistent, đồng thời theo dõi publisher confirms.

~~~mermaid
flowchart TB
    A{"Queue durable?"}
    A -->|"Không"| B["Queue không được bảo đảm tồn tại sau restart"]
    A -->|"Có"| C{"Message persistent?"}
    C -->|"Không"| D["Queue tồn tại;<br/>message không có bảo đảm bền"]
    C -->|"Có"| E["Có thể khôi phục message<br/>khi điều kiện ghi nhận và lưu trữ được đáp ứng"]
    E --> F["Vẫn cần confirms, ack, storage và phương án sự cố"]
~~~

### Ma trận cho classic queue

| Queue | Message | Sau restart khi dữ liệu broker còn nguyên | Nhận định |
| --- | --- | --- | --- |
| **Non-durable** | Non-persistent | Queue không được giữ theo cam kết | Phù hợp dữ liệu có thể tạo lại |
| **Non-durable** | Persistent | Queue không được giữ theo cam kết | Cờ persistent không cứu một queue transient |
| **Durable** | Non-persistent | Queue có thể được khôi phục; message **không được cam kết còn** | Không dùng cho công việc bắt buộc giữ lại |
| **Durable** | Persistent | Queue và message được thiết kế để khôi phục, **nếu broker đã ghi nhận và lưu dữ liệu theo bảo đảm tương ứng** | Mẫu phổ biến cho công việc bền |

Không nên hiểu hàng cuối là “bất khả mất dữ liệu”. Chẳng hạn, nếu publisher chưa nhận confirm thì chưa biết chắc broker đã hoàn tất trách nhiệm đối với message; nếu ổ đĩa bị xóa, volume bị mất, hoặc phần lớn replica của quorum queue không thể phục hồi thì durable flag không đủ.

### Mẫu publish với message persistent

~~~java
// Queue được khai báo durable:
channel.queueDeclare("orders.created.q", true, false, false, null);

// Message được đánh dấu persistent:
channel.basicPublish(
    "orders.events",
    "order.created",
    com.rabbitmq.client.MessageProperties.PERSISTENT_TEXT_PLAIN,
    payload.getBytes(java.nio.charset.StandardCharsets.UTF_8)
);
~~~

`PERSISTENT_TEXT_PLAIN` đặt `deliveryMode=2` cùng một số thuộc tính nội dung. RabbitMQ **không tự biến queue thành durable** chỉ vì publisher gửi message persistent; chúng là các cấu hình độc lập.

## 4. Vòng đời đầy đủ: từ khai báo đến xóa

Một queue có thể đi qua các bước:

~~~mermaid
stateDiagram-v2
    [*] --> Declared: queue.declare
    Declared --> Empty: Queue được tạo
    Empty --> Ready: Exchange route message vào queue
    Ready --> Unacked: Broker giao message với manual ack
    Unacked --> Empty: Consumer ack
    Unacked --> Ready: Nack requeue / mất channel, tùy trạng thái
    Ready --> Empty: TTL / giới hạn / xóa message
    Empty --> Deleted: queue.delete hoặc điều kiện lifecycle
    Ready --> Deleted: queue.delete / điều kiện lifecycle
    Deleted --> [*]
~~~

Sơ đồ minh họa trạng thái thông điệp trong một queue đơn giản, không phải state machine nội bộ chính thức của RabbitMQ. **Restart** là tác động lên broker/node, không phải một trạng thái message độc lập. Khi broker hoạt động trở lại, nó cố gắng khôi phục **metadata của durable queue** và **các message đã được lưu bền phù hợp** từ dữ liệu còn nguyên.

### Các thuộc tính có thể làm thay đổi vòng đời

| Thuộc tính/cơ chế | Tác dụng | Liên hệ với restart |
| --- | --- | --- |
| `durable=true` | Giữ định nghĩa queue qua restart | Cần dữ liệu node còn nguyên |
| `exclusive=true` | Queue gắn với connection khai báo; bị xóa khi connection kết thúc hoặc mất | Không thích hợp làm queue bền qua việc connection bị ngắt |
| `autoDelete=true` | Queue có thể bị tự xóa sau khi đã có consumer và consumer cuối cùng rời đi | Có thể bị xóa trước restart |
| `x-message-ttl` / message expiration | Message hết hạn sẽ bị loại bỏ hoặc dead-letter theo cấu hình | Restart không đặt lại cam kết giữ message vô thời hạn |
| `x-expires` | Queue không được dùng trong khoảng thời gian quy định có thể bị xóa | Durable không vô hiệu cơ chế hết hạn queue |
| `x-max-length` / `x-max-length-bytes` | Giới hạn lượng message trong queue theo chính sách | Message có thể bị loại trước restart |
| Consumer `basicAck` | Báo broker có thể loại delivery đã xử lý | Message đã ack không được khôi phục chỉ vì queue durable |
| Consumer `basicNack`/`basicReject` | Requeue hoặc reject/dead-letter | Tùy `requeue` và DLX |
| `queue.delete` | Xóa queue có chủ đích | Durable không ngăn được việc xóa |

**Exclusive durable queue** là một thiết kế mâu thuẫn về mục đích: khi connection bị mất do restart, queue exclusive sẽ bị xóa theo vòng đời của nó. Một queue phục vụ xử lý nền lâu dài thường dùng `durable=true`, `exclusive=false`, `autoDelete=false`.

## 5. Exchange và binding cũng cần được khôi phục

Một queue durable chỉ hữu ích khi các publisher vẫn có thể đưa message tới nó sau khi hệ thống chạy lại. Do đó cần xem xét toàn bộ **topology**:

~~~mermaid
flowchart LR
    P["Publisher"] -->|"order.created"| E{"orders.events<br/>durable exchange"}
    E -->|"durable topology / binding"| Q[("orders.created.q<br/>durable queue")]
    Q --> C["Consumer"]
~~~

Trong AMQP 0-9-1, binding nối exchange với queue (hoặc exchange khác). Với topology lâu dài, nên khai báo **exchange durable**, **queue durable**, rồi binding giữa chúng. Binding phù hợp được RabbitMQ quản lý cùng định nghĩa topology để được khôi phục; không nên kỳ vọng binding dựa vào tài nguyên transient tồn tại sau restart.

Tình huống cần kiểm tra sau restart:

1. **Queue vẫn có nhưng exchange mất:** publisher có thể không publish được tới exchange có tên dự kiến.
2. **Exchange và queue có nhưng binding không còn hoặc sai routing key:** publish có thể thành công nhưng queue không nhận message.
3. **Queue được ứng dụng khai báo lại với thuộc tính khác:** broker có thể trả `PRECONDITION_FAILED` và đóng channel.
4. **Publisher/consumer dùng sai vhost:** các tên giống nhau nhưng thuộc những không gian tên khác nhau; topology của vhost này không tự nối với vhost khác.

Để giảm lỗi triển khai, hãy quản lý topology bằng một cấu hình được kiểm soát và kiểm tra thuộc tính queue/exchange trên đúng vhost. Không coi việc khai báo lại như một cách “sửa” queue đã tồn tại với loại khác.

## 6. Khi broker dừng bình thường và khi bị crash

Cùng là “khởi động lại”, nhưng các kịch bản sau có mức rủi ro khác nhau:

| Kịch bản | Điều gì xảy ra? | Kỳ vọng cần kiểm chứng |
| --- | --- | --- |
| **Restart có kiểm soát**, dữ liệu node không đổi | Broker dừng và bật lại, đọc dữ liệu bền của nó | Durable queue và message đã bảo đảm lưu bền có thể được khôi phục |
| **Crash hoặc mất điện** | Broker có thể chưa hoàn tất một số ghi hoặc xác nhận | Publisher confirm và cơ chế lưu trữ quyết định mức chắc chắn; unconfirmed publish cần xử lý như trạng thái không xác định |
| **Xóa data directory / Docker volume** | Mất dữ liệu lưu trên node | Durable queue không thể tự phục hồi từ ổ đĩa đã mất |
| **Tạo broker khác với dữ liệu trống** | Một instance mới không tự kế thừa dữ liệu node cũ | Queue có thể được declare lại nhưng backlog cũ không xuất hiện |
| **Node trong cluster gặp sự cố** | Khả năng phục hồi phụ thuộc loại queue và vị trí dữ liệu/replica | Classic và quorum queue có hành vi chịu lỗi khác nhau |
| **Consumer mất connection** nhưng broker còn chạy | Delivery chưa ack có thể được đưa lại để giao | Không suy ra việc xử lý nghiệp vụ đã thất bại hoàn toàn |

**Durable không phải backup.** Backup định nghĩa topology cũng **không đồng nghĩa** backup nội dung message. Khi yêu cầu khôi phục sau mất node/đĩa hoặc thảm họa, cần kiến trúc cluster, loại queue, cơ chế sao lưu và quy trình khôi phục đã kiểm thử.

## 7. Message ở trạng thái ready, unacked và acknowledged

Giả sử queue `orders.created.q` đang có ba message:

- **M1 — ready:** chưa được consumer nhận, vẫn chờ trong queue.
- **M2 — unacknowledged:** đã giao cho consumer nhưng broker chưa nhận `basicAck`.
- **M3 — acknowledged:** consumer đã ack; broker có thể loại nó khỏi queue.

Khi connection consumer bị mất:

- M2 có thể được **requeue/redeliver** nếu broker vẫn còn dữ liệu message và delivery chưa được xác nhận; consumer mới có thể nhận lại.
- M1 vẫn là message đang chờ, **nếu nó được lưu bền theo bảo đảm tương ứng** khi broker restart.
- M3 **không trở lại** chỉ vì queue là durable.

### Vì sao “at least once” thường xuất hiện?

Consumer có thể cập nhật database xong nhưng mất kết nối **trước khi ack tới broker**. Broker không có bằng chứng xử lý thành công nên có thể giao lại M2. Nếu consumer không có idempotency, một đơn hàng có thể bị tính tồn kho hoặc gửi thông báo hai lần.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant DB as Database
    B->>C: Deliver eventId=E-001
    C->>DB: Commit thay đổi nghiệp vụ
    DB-->>C: Thành công
    Note over C,B: Connection lỗi trước basicAck
    B->>C: Redeliver E-001 sau recovery
    C->>DB: Kiểm tra eventId/idempotency
    DB-->>C: Đã xử lý, không áp dụng lần hai
    C->>B: basicAck
~~~

Để xử lý an toàn, dùng khóa sự kiện ổn định (`eventId` hoặc `messageId` theo hợp đồng), unique constraint và transaction nghiệp vụ khi phù hợp. **`deliveryTag` chỉ có ý nghĩa trong phạm vi channel của consumer**, không nên dùng làm khóa chống trùng toàn hệ thống.

## 8. Publisher confirms: biết khi nào broker đã chấp nhận trách nhiệm

Nếu publisher gọi `basicPublish` và không nhận lỗi tức thì, điều đó **không chứng minh** message đã được lưu bền. Trong một số lỗi mạng, publisher thậm chí không biết broker có nhận được message hay chưa.

Với AMQP 0-9-1, bật **publisher confirms** để nhận `ack`/`nack` phía producer:

~~~java
channel.confirmSelect();
channel.basicPublish(
    "orders.events", "order.created",
    com.rabbitmq.client.MessageProperties.PERSISTENT_TEXT_PLAIN,
    messageBody
);
channel.waitForConfirmsOrDie(5_000); // timeout tính bằng mili giây
~~~

Khi broker gửi confirm cho message persistent đã được route vào durable queue, confirm gắn với mức hoàn tất mà cơ chế queue/broker định nghĩa. Nhưng:

- **Confirm không phải consumer ack.** Nó không chứng minh consumer đã xử lý đơn hàng.
- **Confirm không tự chứng minh route đến queue mong muốn.** Nếu exchange tồn tại nhưng không có binding phù hợp, một publish không route được vẫn có thể được confirm. Dùng cờ `mandatory` và publisher returns hoặc alternate exchange để kiểm tra đường định tuyến.
- **Confirm timeout không chứng minh message chắc chắn mất.** Nếu không nhận confirm đúng hạn, publisher có thể phải retry cùng sự kiện; consumer cần idempotency.
- **Confirm không thay thế ổ đĩa/volume, replica hoặc bảo vệ dữ liệu ngoài broker.**

Vì vậy, “queue durable + message persistent + publisher confirm” là **một phần quan trọng** của giải pháp đáng tin cậy, không phải lời hứa exactly-once toàn tuyến.

## 9. Classic queue và quorum queue có giống nhau không?

RabbitMQ cung cấp nhiều loại queue với cơ chế lưu trữ và chịu lỗi khác nhau. Hai lựa chọn quan trọng cho luồng công việc:

| Tiêu chí | **Classic queue** | **Quorum queue** |
| --- | --- | --- |
| Kiểu `x-queue-type` | `classic` | `quorum` |
| Khai báo durable | Có thể `true` hoặc `false` tùy use case | **Quorum queue phải durable** |
| Cơ chế dữ liệu | Lưu trên node sở hữu queue | Sao chép theo cơ chế quorum/Raft giữa các replica |
| Chịu lỗi node | Durable **không tự tạo replica** | Có thể tiếp tục khi đủ **đa số replica** còn hoạt động |
| Mức sẵn sàng khi mất node | Phụ thuộc dữ liệu và node sở hữu queue | Phụ thuộc số replica và quorum |
| Tính phù hợp | Workload đa dạng, khi chấp nhận phạm vi chịu lỗi của classic queue | Công việc quan trọng cần replication và semantics phù hợp |

Quorum queue được thiết kế làm queue durable và sao chép message; nó **không biến hệ thống thành exactly-once**. Khi mất đa số replica hoặc gặp sự cố hạ tầng lớn, khả năng đọc/ghi có thể bị ảnh hưởng. Một quorum queue chỉ có một replica cũng không bảo vệ trước mất node như nhóm nhiều replica.

Không thể đổi queue classic đã tồn tại sang quorum bằng cách **declare lại cùng tên** với `x-queue-type=quorum`. Loại queue là đặc điểm cần chọn ngay khi tạo; muốn chuyển đổi phải lập kế hoạch tạo queue mới, chuyển dòng message/traffic và kiểm soát backlog.

## 10. Java Client: khai báo durable queue và gửi message

Ví dụ sau sử dụng thư viện **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`). Giả định vhost `orders-dev` đã được tạo, user có quyền khai báo exchange/queue/binding và kết nối tới broker tại `localhost:5672`.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class DurableQueuePublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Durable exchange để topology được khôi phục sau restart.
            channel.exchangeDeclare("orders.events", "direct", true);

            // durable=true, exclusive=false, autoDelete=false.
            channel.queueDeclare(
                "orders.created.q", true, false, false, null);
            channel.queueBind(
                "orders.created.q", "orders.events", "order.created");

            String eventId = UUID.randomUUID().toString();
            String json = "{\"eventId\":\"" + eventId + "\","
                    + "\"orderId\":\"ORD-1001\"}";
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            // Publish ở chế độ persistent và chủ động đợi confirm.
            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .deliveryMode(2)
                .messageId(eventId)
                .build();
            channel.confirmSelect();
            channel.basicPublish(
                "orders.events", "order.created",
                props, body);
            channel.waitForConfirmsOrDie(5_000);

            System.out.println("Confirmed eventId=" + eventId);
        }
    }
}
~~~

**Phân tích các đối số của `queueDeclare`:**

~~~java
channel.queueDeclare(queueName, durable, exclusive, autoDelete, arguments);
~~~

| Tham số | Giá trị trong lab | Ý nghĩa |
| --- | --- | --- |
| `queueName` | `orders.created.q` | Tên queue thuộc vhost hiện tại |
| `durable` | `true` | Giữ định nghĩa queue qua broker restart |
| `exclusive` | `false` | Không buộc queue vào vòng đời riêng của connection khai báo |
| `autoDelete` | `false` | Không tự xóa khi consumer cuối rời đi |
| `arguments` | `null` | Không đặt thuộc tính mở rộng |

**Ví dụ này tạo topology và publish một message**, không tự tạo consumer. Khi chạy lại nó sẽ sinh **một eventId mới**, vì vậy phù hợp thử nghiệm thêm message nhưng không mô phỏng đúng trường hợp retry *cùng một sự kiện*. Trong triển khai có outbox, `eventId` thường được tạo và lưu **trước lần publish đầu tiên**, rồi giữ nguyên xuyên retry.

Nếu queue đang tồn tại với `durable=false` hoặc có kiểu queue khác, lệnh declare `durable=true` cùng tên có thể gây `PRECONDITION_FAILED`. Không xóa queue đang chứa dữ liệu chỉ để làm cho mã ví dụ chạy.

## 11. Java Client: consume, ack và kiểm tra sau restart

Ví dụ dùng `basicGet` **một lần** để đọc một delivery theo chế độ manual ack; phù hợp lab, nhưng hệ thống thật nên dùng consumer bất đồng bộ thay vì liên tục polling:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public class DurableQueueReadOnce {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // autoAck=false: đọc nhưng chưa xóa message.
            GetResponse response = channel.basicGet(
                "orders.created.q", false);
            if (response == null) {
                System.out.println("Queue hiện không có message ready");
                return;
            }

            String body = new String(
                response.getBody(), StandardCharsets.UTF_8);
            long tag = response.getEnvelope().getDeliveryTag();
            System.out.println("Received: " + body);

            // Chỉ ack sau khi công việc nghiệp vụ đã hoàn tất.
            channel.basicAck(tag, false);
            System.out.println("Acknowledged deliveryTag=" + tag);
        }
    }
}
~~~

`basicAck(tag, false)` xác nhận một delivery trên **channel hiện tại**. Khi ack đã được broker xử lý, message không còn nằm chờ chỉ vì queue durable. Nếu tiến trình chết **trước khi ack**, message có thể được redeliver khi broker phát hiện channel/connection kết thúc; ứng dụng phải xử lý trùng lặp an toàn.

Nếu cần thử trường hợp unacked, hãy **không gọi `basicAck` trong một bản thử nghiệm riêng**, quan sát `messages_unacknowledged` khi connection vẫn mở, rồi đóng connection để quan sát message có thể trở lại `messages_ready`. Không dùng một vòng lặp nack/requeue vô hạn trên queue production.

## 12. Spring Boot và Spring AMQP: cấu hình durable queue

Trong Spring Boot dùng dependency `spring-boot-starter-amqp`, cấu hình broker theo môi trường:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: orders-dev
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Không commit mật khẩu; hai giá trị trên là **tham chiếu biến môi trường** được cấu hình ngoài mã nguồn.

Khai báo topology:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersQueueConfig {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersCreatedBinding(
            Queue ordersCreatedQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
            .to(ordersExchange).with("order.created");
    }
}
~~~

Spring AMQP có thể dùng `RabbitAdmin` để khai báo exchange, queue và binding từ các bean. **QueueBuilder.durable** khai báo queue bền, không tự bật tất cả biện pháp an toàn cho publisher. Nếu tài khoản ứng dụng không có quyền `configure` hoặc quyền tạo binding, việc tự declare có thể thất bại; ở production có thể tách khâu khai báo topology khỏi tài khoản chạy nghiệp vụ.

Publisher:

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;
import java.util.UUID;

@Service
public class OrderCreatedPublisher {
    private final RabbitTemplate template;

    public OrderCreatedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String orderId) {
        String eventId = UUID.randomUUID().toString();
        template.convertAndSend(
            OrdersQueueConfig.EXCHANGE,
            "order.created",
            orderId,
            message -> {
                message.getMessageProperties()
                    .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                message.getMessageProperties().setMessageId(eventId);
                return message;
            }
        );
    }
}
~~~

Consumer:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedConsumer {
    @RabbitListener(queues = OrdersQueueConfig.QUEUE)
    public void handle(String orderId) {
        // Xử lý nghiệp vụ idempotent; ví dụ chỉ log để học.
        System.out.println("Processed order: " + orderId);
    }
}
~~~

Với acknowledgement mode `AUTO` thường dùng, listener container ack sau khi phương thức xử lý thành công và xử lý exception theo cấu hình. Nếu muốn manual ack, phải cấu hình chế độ acknowledge phù hợp và dùng channel/delivery tag đúng cách.

`publisher-confirm-type: correlated` bật cơ chế correlated publisher confirms, nhưng để biết từng message đã được xác nhận hay chưa, ứng dụng **phải quan sát callback hoặc `CorrelationData`/future phù hợp với phiên bản Spring AMQP**. Chỉ đặt property này chưa khiến mọi lệnh `convertAndSend` tự chặn cho tới khi broker confirm.

## 13. Lab: so sánh durable và transient qua broker restart

**Mục tiêu:** đo riêng khả năng sống sót của định nghĩa queue và của message. Thực hiện trên RabbitMQ **lab**, không trên cluster production.

### 13.1. Chuẩn bị broker bằng Docker Compose (tùy chọn)

Tạo `compose.yaml` trong thư mục thực hành:

~~~yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    container_name: rabbitmq-durable-lab
    hostname: rabbitmq-durable-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: labadmin
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_ADMIN_PASSWORD}
    volumes:
      - rabbitmq_durable_data:/var/lib/rabbitmq

volumes:
  rabbitmq_durable_data:
~~~

Đặt biến `RABBITMQ_ADMIN_PASSWORD` thành mật khẩu đủ mạnh ở môi trường chạy Compose hoặc file `.env` **không commit** vào Git, sau đó khởi động:

~~~bash
docker compose up -d
docker exec rabbitmq-durable-lab rabbitmq-diagnostics ping
~~~

Management UI tại `http://localhost:15672`; listener AMQP tại `localhost:5672`. Hai port được bind vào loopback cho lab, tránh mặc định mở broker ra mạng ngoài.

**Quan trọng:** volume `rabbitmq_durable_data` là nơi giữ dữ liệu broker. Cùng một container khởi động lại với volume còn nguyên khác hoàn toàn với xóa volume hoặc tạo node mới từ dữ liệu rỗng. Đừng dùng `docker compose down -v` khi đang kiểm tra khả năng giữ dữ liệu.

### 13.2. Tạo hai queue có vòng đời khác nhau

Đăng nhập UI bằng user quản trị của lab và chọn vhost **/**. Trong **Queues and Streams**, tạo:

| Thuộc tính | `lab.durable.q` | `lab.transient.q` |
| --- | --- | --- |
| Queue name | `lab.durable.q` | `lab.transient.q` |
| Type | `classic` | `classic` |
| Durable | **true** | **false** |
| Exclusive | false | false |
| Auto-delete | false | false |

Nếu phiên bản RabbitMQ hoặc UI có tùy chọn queue type mặc định, hãy đảm bảo cả hai queue dùng **classic** để so sánh thuộc tính durable. **Quorum queue không được khai báo transient**; nó không phù hợp với nhánh kiểm chứng `durable=false`.

Để đơn giản hóa publish qua UI, dùng **default exchange** (tên rỗng) với routing key đúng tên queue. RabbitMQ tự tạo cơ chế định tuyến mặc định phù hợp khi queue được khai báo trong vhost. Không cần tự khai báo exchange cho phần lab này.

### 13.3. Gửi các message thử nghiệm

Sử dụng phần Publish message của Management UI, đảm bảo đang ở **vhost /**:

| Lần thử | Exchange | Routing key | Body | Delivery mode |
| --- | --- | --- | --- | --- |
| **A** | Default exchange (`""`) | `lab.durable.q` | `A: durable queue + persistent` | **2 (persistent)** |
| **B** | Default exchange (`""`) | `lab.durable.q` | `B: durable queue + transient` | **1 (transient)** |
| **C** | Default exchange (`""`) | `lab.transient.q` | `C: transient queue + persistent` | **2 (persistent)** |

UI quản trị có thể biểu diễn delivery mode bằng lựa chọn “persistent/transient” hoặc thuộc tính `delivery_mode` tùy phiên bản. Nếu không có khả năng điều chỉnh, dùng Java Client và đặt `AMQP.BasicProperties.Builder().deliveryMode(1 hoặc 2)` để tạo đúng ba ca thử.

Ví dụ helper Java dùng cho lab. Đặt lớp này trong dự án có RabbitMQ Java Client, rồi gọi `LabMessages.sendThree(channel)` từ một chương trình đã mở channel **đúng vhost /**:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class LabMessages {
    private static void publishLab(
            Channel channel, String queue, String body, int mode)
            throws IOException {
        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .deliveryMode(mode)
            .contentType("text/plain")
            .build();
        channel.basicPublish(
            "", queue, props, body.getBytes(StandardCharsets.UTF_8));
    }

    public static void sendThree(Channel channel) throws IOException {
        publishLab(channel, "lab.durable.q",
            "A: durable queue + persistent", 2);
        publishLab(channel, "lab.durable.q",
            "B: durable queue + transient", 1);
        publishLab(channel, "lab.transient.q",
            "C: transient queue + persistent", 2);
    }
}
~~~

Lớp trên chỉ là helper tạo ba message; chương trình gọi phải thiết lập connection/channel và tạo hai queue theo bước 13.2. Với tình huống cần độ tin cậy, bật publisher confirms và xác minh thông điệp được broker xác nhận trước khi chủ động restart.

Trước khi restart, bảo đảm **không có consumer** để tránh message bị ack và rời queue; dự kiến `lab.durable.q` có 2 message ready, `lab.transient.q` có 1.

### 13.4. Khởi động lại RabbitMQ

~~~bash
docker compose restart rabbitmq
docker exec rabbitmq-durable-lab rabbitmq-diagnostics ping
~~~

Khi broker sẵn sàng, đăng nhập UI và kiểm tra danh sách queue trong vhost **/**. Dùng CLI:

~~~bash
docker exec rabbitmq-durable-lab rabbitmqctl list_queues -p / name durable type messages_ready messages_unacknowledged consumers
~~~

**Kết quả mong đợi** khi dữ liệu volume được giữ nguyên và không có cơ chế hết hạn/giới hạn ngoài lab:

| Đối tượng | Kỳ vọng sau restart | Lý do |
| --- | --- | --- |
| `lab.durable.q` | **Còn tồn tại** | Queue durable, dữ liệu node còn |
| `lab.transient.q` | **Không được bảo toàn**, thường không còn | Queue non-durable |
| Message **A** | **Được thiết kế để tồn tại** nếu đã được broker lưu/confirm theo bảo đảm tương ứng | Durable queue + persistent message |
| Message **B** | **Không có bảo đảm tồn tại** | Dù queue durable, message transient |
| Message **C** | Không thể dựa vào nó còn | Queue chứa nó không durable |

Nếu có khác biệt, kiểm tra queue type, việc message đã được consume/ack, `delivery_mode` thực tế, timeout/TTL, cấu hình volume và log broker. **Đừng kết luận rằng RabbitMQ đã vi phạm bảo đảm chỉ từ một lần thử không có publisher confirms**.

### 13.5. Kiểm chứng thêm với consumer ack

1. Publish một message **D** (persistent) vào `lab.durable.q`.
2. Dùng consumer nhận D và **ack thành công**, hoặc dùng UI **Get messages** với tùy chọn phù hợp.
3. Restart broker trong cùng volume.
4. Kiểm tra D **không xuất hiện lại**: durable queue không khôi phục message đã được broker ack và loại khỏi hàng đợi.

Một bài thử bổ sung là nhận message với **manual ack nhưng chưa ack**, quan sát `messages_unacknowledged` rồi làm mất connection; message có thể được trả về trạng thái ready để giao lại. Muốn kiểm tra tình huống này, không nên dùng UI với chế độ tự ack ngay.

## 14. Lỗi thực tế thường gặp

### 14.1. Queue còn sau restart nhưng message mất

Nguyên nhân có thể là publisher dùng `deliveryMode=1`, message chưa được confirm khi broker crash, message đã ack, hết TTL, bị giới hạn chiều dài hoặc bị reject/dead-letter. Kiểm tra từng nguyên nhân thay vì chỉ nhìn `durable=true`.

### 14.2. Khai báo cùng tên nhưng durable khác trước

Một dịch vụ cũ tạo queue với `durable=false`, phiên bản mới khai báo `durable=true`. Broker có thể đóng channel với `PRECONDITION_FAILED` vì thuộc tính không tương đương. Cần kế hoạch thay topology; không xóa queue đang chứa dữ liệu production để “hết lỗi”.

### 14.3. Docker Compose được restart nhưng broker thành dữ liệu trống

Kiểm tra container có dùng **cùng volume**, thư mục dữ liệu, hostname/node identity phù hợp và bạn có vô tình dùng `down -v` hay thay tên volume/project không. Cấu hình image và node khác nhau có thể làm broker không sử dụng đúng dữ liệu trước đó. Không thử khôi phục bằng cách xóa thêm dữ liệu.

### 14.4. Durable queue vẫn không xử lý được do consumer không có mặt

Sau khi broker lên lại, queue durable có thể tồn tại với backlog nhưng **consumer chưa reconnect**. Kiểm tra connection/channel, auto recovery, readiness, credentials, vhost, số consumer và trạng thái ứng dụng. Tái kết nối tự động không biến một lần publish chưa xác nhận thành exactly-once.

### 14.5. Quorum queue không sẵn sàng mặc dù durable

Nếu thiếu đa số replica hoặc có vấn đề cluster, quorum queue có thể tạm không xử lý bình thường. Kiểm tra trạng thái replica/leader, tài nguyên node, disk alarm và tình trạng cluster, thay vì chỉ xác minh cờ durable.

### 14.6. Nhầm durable với “message không bao giờ hết hạn”

Policy queue có thể áp dụng TTL, max-length, DLX hoặc giới hạn khác. Một message persistent trong durable queue vẫn có thể hết hạn hay bị dead-letter theo chính sách. Tính bền và chính sách giữ message là **hai trục thiết kế khác nhau**.

## 15. Thiết kế production: một checklist thực tế

| Câu hỏi thiết kế | Cần xác định |
| --- | --- |
| Queue tồn tại sau restart? | `durable`, `exclusive`, `autoDelete`, TTL của queue |
| Message tồn tại sau restart? | Message persistence, loại queue, publisher confirm, lưu trữ |
| Broker có tự giữ dữ liệu khi tái tạo container? | Data directory, volume, hostname/node identity, quy trình deploy |
| Nếu mất một node? | Classic/quorum queue, replica placement, quorum, recovery |
| Nếu publisher mất confirm? | Retry có giới hạn, `eventId` ổn định, idempotency |
| Nếu routing key sai? | Binding, `mandatory`/returns, alternate exchange |
| Nếu consumer xử lý xong nhưng mất ack? | Idempotency, redelivery, manual/auto ack |
| Nếu consumer thất bại liên tục? | Retry/backoff, DLX/DLQ, poison message, observability |
| Nếu backlog quá lớn? | Prefetch, concurrency, queue length limit, cảnh báo memory/disk |
| Nếu chứa dữ liệu nhạy cảm? | TLS, phân quyền vhost/user, secret management, retention |

**Không lấy “đã tạo durable queue” làm điều kiện nghiệm thu duy nhất** cho hệ thống thanh toán, đơn hàng hoặc thông báo quan trọng. Cần kiểm thử tối thiểu việc restart có kiểm soát, consumer crash, publish timeout, không có binding, hết TTL, backlog, mất node phù hợp mức độ quan trọng và quy trình khôi phục dữ liệu.

## 16. Câu hỏi tự đánh giá

1. `durable=true` trên queue bảo vệ **định nghĩa queue** hay tự bảo đảm mọi message đều được giữ? Hãy giải thích.
2. Nếu queue durable nhưng publisher gửi message với `deliveryMode=1`, sau restart điều gì được bảo đảm và điều gì không?
3. Vì sao publish message persistent vào queue non-durable không giúp queue đó tồn tại qua restart?
4. Một consumer đã nhận message, cập nhật database thành công nhưng mất kết nối trước khi ack. RabbitMQ có thể làm gì với message và consumer cần bảo vệ nghiệp vụ ra sao?
5. Tại sao publisher confirm không thay thế consumer acknowledgement hoặc publisher returns?
6. Trường hợp nào `exclusive=true` hoặc `autoDelete=true` làm queue biến mất dù đã chọn durable?
7. Khi restart container Docker, điều kiện nào của volume/data directory quan trọng hơn việc chỉ giữ tên container?
8. Tại sao một classic queue durable không tự có khả năng tiếp tục phục vụ khi node chứa queue mất hoàn toàn? Quorum queue cải thiện khía cạnh nào và có giới hạn gì?
9. Khi service phiên bản mới khai báo cùng tên queue nhưng chuyển `durable=false` thành `true`, lỗi gì có thể xảy ra?
10. Hãy lập một test tối thiểu để chứng minh trường hợp `durable queue + persistent message` khác với `transient queue + persistent message`.

## 17. Tài liệu tham khảo

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable, exclusive, auto-delete và vòng đời queue.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): lưu message và dữ liệu khi broker khởi động lại.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): đặc điểm classic queue và giới hạn chịu lỗi.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, durability và quorum.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ý nghĩa xác nhận ở phía gửi và nhận.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): xử lý message bị reject, TTL hoặc giới hạn.
- [RabbitMQ Java Client Tutorials](https://www.rabbitmq.com/tutorials/tutorial-two-java): durable queues, persistent messages, acknowledgements và worker queues.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): khai báo queue, consumer và publisher confirms.

### Ghi nhớ

**Durable queue giúp RabbitMQ khôi phục định nghĩa queue qua lần khởi động lại khi dữ liệu broker còn nguyên, nhưng không tự bảo đảm mọi thông điệp trong queue sống sót.** Với classic queue, cần kết hợp queue durable, message persistent và publisher confirms để tăng độ chắc chắn cho message đã publish; đồng thời duy trì exchange/binding phù hợp và lưu trữ bền. Consumer acknowledgement quyết định delivery đã được xử lý, nên message đã ack không tự quay lại sau restart, còn message chưa ack có thể được giao lại. Quorum queue có replication nhưng vẫn phụ thuộc đa số replica, hạ tầng và thiết kế vận hành. Độ tin cậy toàn tuyến đòi hỏi thêm routing đúng, retry/DLQ, idempotency, giám sát tải, TLS, phân quyền và phương án backup/khôi phục đã kiểm thử.
