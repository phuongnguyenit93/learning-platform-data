# Phân biệt publish thành công ở client với broker đã tiếp nhận

Một API đơn hàng gọi `channel.basicPublish(...)` rồi ghi log **“Message published successfully”**. Vài giây sau, người dùng không nhận được email xác nhận. Khi kiểm tra, RabbitMQ không có message trong queue. Điều gì sai? Có thể code không ném exception nhưng dữ liệu mới chỉ được ứng dụng bàn giao cho thư viện hoặc kết nối mạng; cũng có thể broker đã tiếp nhận message nhưng exchange không tìm thấy binding phù hợp. **“Client gọi publish xong” không đồng nghĩa “broker đã xác nhận nhận message”, càng không đồng nghĩa “consumer đã xử lý”.**

Bài học nằm trong chương **Gửi thông điệp** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Mục tiêu là hiểu ranh giới trách nhiệm của publisher, RabbitMQ và consumer trong luồng bất đồng bộ; sử dụng **publisher confirms**, **`mandatory`/publisher returns**, **Java Client** và **Spring AMQP** để thiết kế kết quả gửi chính xác. Những khái niệm này liên quan trực tiếp tới exchange, queue, binding, routing, retry, dead-letter, quorum queue, bảo mật và vận hành broker.

## 1. Có ít nhất bốn mức “thành công” khác nhau

Hãy tách câu “gửi thành công” thành những mệnh đề có thể kiểm chứng:

| Mức | Điều đã xảy ra | Bằng chứng thường dùng | **Chưa được chứng minh** |
| --- | --- | --- | --- |
| **A. Client gọi publish xong** | API gửi không báo lỗi đồng bộ | Hàm `basicPublish` trả về; log ứng dụng | Broker đã nhận, lưu hoặc route message |
| **B. Broker xác nhận publish** | RabbitMQ gửi publisher confirm `basic.ack` cho lần publish trên channel đã bật confirms | Confirm listener hoặc `waitForConfirmsOrDie`; `CorrelationData` ở Spring | Queue nghiệp vụ mong muốn đã nhận; consumer đã xử lý |
| **C. Message được route tới queue** | Exchange tìm được queue đích qua binding (hoặc qua alternate exchange) | Đọc topology, returns, số liệu queue, log đích | Consumer đã chạy xong công việc |
| **D. Consumer xử lý và ack** | Consumer báo broker đã xử lý delivery theo chính sách ứng dụng | Consumer log, nghiệp vụ/DB, `basicAck` hoặc container ack | Tác dụng nghiệp vụ ngoài broker chắc chắn không trùng nếu thiếu idempotency |

Đặc biệt, **publisher confirm ACK** và **consumer acknowledgement ACK** cùng dùng chữ “ack” nhưng được phát ở **hai phía, hai thời điểm và vì hai mục đích khác nhau**.

~~~mermaid
sequenceDiagram
    participant P as Publisher (Java / Spring)
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer
    P->>B: basic.publish(exchange, routingKey, properties, body)
    Note over P: basicPublish() có thể trả về<br/>trước khi broker phản hồi
    B->>Q: Route / chấp nhận message theo topology
    B-->>P: Publisher confirm basic.ack (nếu đã bật)
    Q->>C: basic.deliver
    C->>C: Xử lý nghiệp vụ
    C-->>B: Consumer basic.ack
~~~

Đây là thứ tự *minh họa* một trường hợp thành công. Trong thực tế, việc delivery và publisher confirm có thể xen kẽ khác nhau tùy queue, tải hệ thống, cách xử lý và lịch trình mạng. **Đừng suy diễn một thứ tự tuyệt đối giữa confirm và việc consumer bắt đầu chạy.**

## 2. Vì sao `basicPublish()` trả về chưa đủ?

Với **RabbitMQ Java Client**, publisher thường gọi:

~~~java
channel.basicPublish(
    "orders.events",
    "order.created",
    properties,
    bodyBytes
);
System.out.println("Published"); // Chưa phải xác nhận của broker
~~~

`basicPublish` là thao tác phía client để phát lệnh AMQP. Nó có thể ghi dữ liệu qua thư viện, socket và các bộ đệm mạng; **một lần gọi không ném exception không phải bằng chứng RabbitMQ đã xử lý thành công và nhận trách nhiệm với message**. Nếu connection đứt vào thời điểm nhạy cảm, client có thể không biết message đã tới broker hay chưa.

### Thí dụ dòng thời gian có thể gây hiểu nhầm

~~~text
10:00:00.000 Ứng dụng tạo order.created
10:00:00.002 basicPublish(...) trả về, log "success"
10:00:00.003 Kết nối bị ngắt
10:00:00.010 Publisher phát hiện lỗi connection

? Không biết chắc broker đã nhận đủ message hay chưa.
? Không biết chắc message đã vào queue hay chưa.
~~~

Ngay cả **TCP ACK** của hệ điều hành hoặc một socket vẫn được xem là kết nối tốt cũng không thay thế được **publisher confirm ở cấp giao thức RabbitMQ**.

**Hệ quả thiết kế:** không nên cập nhật một cột `event_sent=true` hoặc xóa sự kiện chưa gửi khỏi transactional outbox **chỉ vì `basicPublish` trở về bình thường** nếu yêu cầu kinh doanh cần bằng chứng broker tiếp nhận.

## 3. Publisher confirms: cơ chế xác nhận từ phía broker

**Publisher confirms** là phần mở rộng của AMQP 0-9-1 được RabbitMQ dùng để thông báo kết quả một lần publish cho publisher. Khi bật confirm mode trên **channel** bằng `confirmSelect()`, RabbitMQ gửi các frame **`basic.ack`** hoặc **`basic.nack`** cho publish sequence number của channel đó.

~~~mermaid
flowchart TD
    P["Publisher gọi basicPublish"] --> F{"Channel đã bật confirms?"}
    F -->|"Không"| U["Không có publisher-confirm ACK/NACK<br/>cho lần publish"]
    F -->|"Có"| B["Broker xử lý lần publish"]
    B -->|"basic.ack"| A["Confirm ACK"]
    B -->|"basic.nack"| N["Confirm NACK"]
    B -->|"Mất kết nối / quá deadline"| T["Chưa biết kết quả"]
    A --> C["Tiếp tục kiểm tra routing và<br/>nghiệp vụ consumer nếu cần"]
    N --> R["Ghi nhận và xử lý lỗi<br/>theo chính sách có giới hạn"]
    T --> I["Xử lý trạng thái không chắc chắn<br/>với eventId + idempotency"]
~~~

### Confirm ACK có ý nghĩa chính xác gì?

Confirm ACK cho biết broker **đã chấp nhận trách nhiệm đối với lần publish theo ngữ nghĩa xác nhận của RabbitMQ**. Mức đảm bảo liên quan tới **kiểu queue, độ bền message, sự định tuyến thực tế và cấu hình broker**:

- Với message **persistent** được route đến **durable queue**, RabbitMQ xác nhận theo cơ chế lưu bền của queue tương ứng.
- Với **quorum queue**, confirm cho publish đã được chấp nhận gắn với ngữ nghĩa sao chép/commit của nhóm replica theo quorum; đây là một phần của khả năng chịu lỗi, không phải sự bảo đảm tuyệt đối trước mọi thảm họa.
- Với message không route được đến queue, broker **vẫn có thể gửi confirm ACK**. Vì vậy ACK không phải là chứng nhận “đã vào queue nghiệp vụ”.
- **ACK không phải xác nhận từ consumer**; việc gửi email, ghi hóa đơn hoặc cập nhật database xảy ra sau đó và có thể thất bại.

Không nên viết log chung chung **“Order processed”** khi vừa nhận publisher confirm. Log đúng hơn là **“Broker confirmed publish attempt”** và giữ ID của lần publish.

### Confirm NACK không giống unroutable

Publisher confirm **NACK** phản ánh broker không thể hoàn tất xử lý publish theo cơ chế xác nhận, ví dụ một vấn đề nội bộ. **Unroutable** chỉ nói exchange không tìm được queue đích. Một message unroutable có thể được **confirm ACK**, chứ không mặc nhiên gây confirm NACK.

### Confirm sequence number khác messageId

- **Publish sequence number** do cơ chế confirm quản lý, có ý nghĩa trên **channel publishing cụ thể**.
- **`messageId`** là property ứng dụng đặt trên message AMQP; broker không bắt buộc sinh cho mọi message.
- **`eventId`** có thể là ID bất biến của một sự kiện nghiệp vụ dùng để retry và chống xử lý trùng.

Không dùng publish sequence number như khóa idempotency nghiệp vụ hoặc cho rằng nó còn nguyên khi mở lại channel khác.

## 4. Confirm ACK không bảo đảm message đã tới queue nào

RabbitMQ cho phép publisher phát vào một **exchange** bằng routing key. Exchange đối chiếu **binding** rồi chuyển message đến **0, 1 hoặc nhiều queue**.

~~~mermaid
flowchart LR
    P["Publisher<br/>order.refunded"] --> E{"orders.events<br/>Direct exchange"}
    E -->|"Chỉ có binding order.created"| Q[("orders.created.q")]
    E -.->|"Không tìm thấy queue đích"| X["Unroutable"]
    E -.->|"Vẫn có thể confirm ACK"| P
~~~

Ví dụ exchange `orders.events` tồn tại, nhưng chỉ có binding `order.created → orders.created.q`. Khi publisher gửi routing key `order.refunded`, exchange không tìm ra queue. Nếu `mandatory=false` và không có alternate exchange, message **có thể bị broker loại bỏ**, mặc dù publisher vẫn nhận confirm ACK.

**Muốn phát hiện unroutable**, cần xem cơ chế **`mandatory` và publisher returns**, hoặc thiết kế **alternate exchange** có queue dự phòng. Không thể chỉ đọc kết quả confirm rồi kết luận route thành công tới queue nghiệp vụ.

## 5. `mandatory=true` và publisher returns giúp phân biệt lỗi routing

Khi publish với **`mandatory=true`**, RabbitMQ có thể trả về **`basic.return`** nếu message không được định tuyến tới bất kỳ queue nào theo các đường định tuyến được hỗ trợ.

~~~java
channel.basicPublish(
    "orders.events",
    "order.refunded",
    true,               // mandatory
    properties,
    bodyBytes
);
~~~

| Tình huống | Publisher confirm | `basic.return` khi `mandatory=true` | Kết luận |
| --- | --- | --- | --- |
| Exchange route vào queue nghiệp vụ | Thông thường ACK nếu xử lý thành công | Không return do unroutable | Có đường route |
| Exchange không có binding, không có AE | **Vẫn có thể ACK** | Có thể nhận return `NO_ROUTE` | Chưa đến queue |
| Exchange chính không route, nhưng **alternate exchange** route tới fallback queue | Có thể ACK | Không return do unroutable | Đã vào **fallback**, chưa chắc queue mong muốn |
| Exchange chính và AE đều không có queue cuối | Có thể ACK | Có thể nhận return | Cả đường chính và dự phòng không có queue |
| Exchange **không tồn tại** | Channel có thể đóng vì `NOT_FOUND` | Không được coi là ca return thông thường | Lỗi tên exchange/topology |

**Return và confirm là hai tín hiệu riêng**. Với RabbitMQ, `basic.return` cho một message mandatory unroutable được phát **trước** publisher confirm tương ứng, nhưng client có thể xử lý callback bất đồng bộ. Khi xây dựng trạng thái nghiệp vụ, cần quản lý thứ tự callback và quan hệ giữa return với publish ID thay vì chỉ dựa vào dòng log nào in trước.

### AE không phải bằng chứng queue nghiệp vụ nhận

Khi **alternate exchange (AE)** cứu message bằng một queue dự phòng, broker đã định tuyến được tới **một queue**, nên thường **không trả `basic.return`** dù binding nghiệp vụ ban đầu không khớp. Nếu hệ thống bắt buộc message vào `billing.q`, việc nó vào `unroutable.q` không đồng nghĩa mục tiêu nghiệp vụ hoàn thành.

**Phương án giám sát:** đo cả publisher confirms/returns, message vào fallback queue, queue nghiệp vụ và trạng thái consumer.

## 6. Ma trận: khi nào được nói “gửi thành công”?

| Sự kiện quan sát | Có thể tuyên bố | Không nên tuyên bố |
| --- | --- | --- |
| `basicPublish` trở về bình thường | Đã gọi API publish mà không có lỗi đồng bộ | Broker đã tiếp nhận |
| Confirm ACK, chưa quan sát returns | Broker đã confirm publish theo ngữ nghĩa của nó | Chắc chắn queue nghiệp vụ đã nhận |
| Confirm ACK + không có return trên tuyến không có AE, `mandatory=true` và đã đồng bộ trạng thái callback đúng | Không thấy tín hiệu unroutable trong cơ chế đang dùng | Consumer đã xử lý thành công |
| Message có trong queue | Routing vào queue đã xảy ra | Broker đã nhận consumer ack |
| Consumer nhận message nhưng chưa ack | Có delivery đang xử lý | Đã hoàn thành nghiệp vụ |
| Consumer xử lý và ack | Consumer đã thông báo xử lý delivery thành công | Không bao giờ có duplicate side effect |
| Không nhận confirm trước timeout | **Trạng thái không chắc chắn** | Message chắc chắn bị mất |

Một hợp đồng API nên định nghĩa trạng thái rõ:

~~~text
ACCEPTED_BY_APPLICATION  - Dữ liệu yêu cầu đã được nhận và lưu bởi ứng dụng
PUBLISH_PENDING          - Đang chờ gửi / chờ publisher confirm
BROKER_CONFIRMED         - Đã nhận publisher confirm ACK
UNROUTABLE               - Đã quan sát publisher return / không có queue đích
PUBLISH_NACK             - Broker báo confirm NACK
PUBLISH_UNKNOWN          - Timeout / mất connection, chưa xác định kết quả
BUSINESS_PROCESSED       - Đã xác minh nghiệp vụ consumer ở cấp ứng dụng
~~~

Đây là **trạng thái mẫu của ứng dụng**, không phải status mà RabbitMQ tự ghi cho từng message trong một bảng lưu trữ. Đặc biệt `BROKER_CONFIRMED` không tự suy ra `BUSINESS_PROCESSED`.

## 7. Java Client: ví dụ nhỏ về confirm + mandatory return

Ví dụ dùng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) với một **direct exchange** và một **durable queue**. Giả định RabbitMQ lab đã tạo vhost `orders-dev`, user có quyền khai báo và publish, broker lắng nghe ở `localhost:5672`. Dùng Java 11 trở lên.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class PublishResultDemo {
    private static final String EXCHANGE = "orders.events.demo";
    private static final String QUEUE = "orders.created.demo.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            // Đăng ký để quan sát các message mandatory không route được.
            channel.addReturnListener(returned -> {
                System.err.printf(
                    "RETURN reason=%s exchange=%s routingKey=%s messageId=%s%n",
                    returned.getReplyText(),
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getProperties().getMessageId()
                );
                // Production: cần ghi nhận bền vững kết quả return.
            });

            channel.confirmSelect(); // Bật publisher confirms trên channel.

            publish(channel, "order.created", "evt-1001");
            publish(channel, "order.unknown", "evt-1002");

            // Chờ broker confirm cho các publish chưa được xác nhận.
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed both publish attempts");
            // Không có nghĩa evt-1002 đã vào QUEUE.
        }
    }

    private static void publish(
            Channel channel, String key, String eventId) throws Exception {
        String json = "{\"eventId\":\"" + eventId + "\","
            + "\"eventType\":\"" + key + "\"}";

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(UUID.randomUUID().toString())
            .contentType("application/json")
            .deliveryMode(2)
            .build();

        channel.basicPublish(
            EXCHANGE,
            key,
            true,  // mandatory=true
            props,
            json.getBytes(StandardCharsets.UTF_8)
        );
        System.out.println("basicPublish returned for " + eventId);
    }
}
~~~

**Kỳ vọng trong topology chỉ có binding `order.created`:**

- `evt-1001` được route tới `orders.created.demo.q`.
- `evt-1002` không khớp binding, có thể nhận callback **`basic.return`** cho `order.unknown`.
- Broker vẫn có thể confirm ACK **cả hai** publish, nên `waitForConfirmsOrDie` vẫn thành công.

**Quan trọng về bất đồng bộ:** return callback chạy trên đường xử lý callback của client. Mẫu trên in log để quan sát, không xây dựng một transaction đảm bảo kết quả return được ghi bền trước khi chương trình kết thúc. Trong ứng dụng thực, dùng cấu trúc trạng thái/outbox để lưu kết quả theo ID và chờ hoàn tất callback theo cơ chế phù hợp. Tránh dùng kết quả `waitForConfirmsOrDie` *một mình* làm kết luận route.

### Vì sao `deliveryMode(2)` không đủ?

`deliveryMode=2` yêu cầu message persistent, nhưng mức giữ dữ liệu còn phụ thuộc **durable queue, queue type, lưu trữ broker và việc đã nhận publisher confirm**. Mất volume, sự cố node không có replica phù hợp hoặc việc không có binding không thể được giải quyết chỉ bằng thuộc tính persistent.

## 8. Java Client: confirm bất đồng bộ ở throughput cao

Chờ `waitForConfirmsOrDie` **sau mỗi message** thường làm giảm throughput vì phải chờ một vòng phản hồi qua mạng. Với khối lượng publish lớn, RabbitMQ Java Client hỗ trợ **asynchronous confirms**: đăng ký callback ACK/NACK rồi theo dõi publish sequence numbers của channel.

~~~java
import com.rabbitmq.client.Channel;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

// Mỗi channel cần bộ trạng thái confirm riêng.
ConcurrentNavigableMap<Long, String> outstanding =
    new ConcurrentSkipListMap<>();

channel.confirmSelect();
channel.addConfirmListener(
    (deliveryTag, multiple) -> {
        if (multiple) {
            var affected = outstanding.headMap(deliveryTag, true);
            for (String eventId : affected.values()) {
                System.out.println("CONFIRMED eventId=" + eventId);
            }
            affected.clear();
        } else {
            String eventId = outstanding.remove(deliveryTag);
            System.out.println("CONFIRMED eventId=" + eventId);
        }
        // Production: lưu ACK theo eventId bền vững trước khi xóa outbox.
    },
    (deliveryTag, multiple) -> {
        if (multiple) {
            var affected = outstanding.headMap(deliveryTag, true);
            for (String eventId : affected.values()) {
                System.err.println("NACK eventId=" + eventId);
            }
            affected.clear();
        } else {
            String eventId = outstanding.remove(deliveryTag);
            System.err.println("NACK eventId=" + eventId);
        }
        // Production: lưu sự kiện retry có giới hạn vào workflow khác.
    }
);

String eventId = "evt-1003";
long sequence = channel.getNextPublishSeqNo();
outstanding.put(sequence, eventId);
channel.basicPublish("orders.events.demo", "order.created",
    true, properties, bodyBytes);
~~~

Đây là **đoạn mã minh họa kỹ thuật**, không phải publisher production hoàn chỉnh. Các lệnh `println` chỉ minh họa cách đối chiếu ACK/NACK với `eventId`, không thay việc ghi trạng thái bền. Ứng dụng thật cần xử lý publish exception, return callback, khóa và cập nhật trạng thái bền, thứ tự callback, channel đóng/mở lại, timeout và memory growth của bản đồ `outstanding`. Không republish trực tiếp từ callback trên cùng channel khi chưa thiết kế cơ chế thread/channel an toàn.

**`multiple=true`** nghĩa là confirm có thể áp dụng đồng thời cho những sequence number chưa được xác nhận **tới và bao gồm deliveryTag** trên channel đó. Đừng nhầm `deliveryTag` trong confirm callback của publisher với delivery tag của consumer: chúng cùng tên trường giao thức nhưng có **phạm vi channel và ý nghĩa khác nhau**.

## 9. Spring Boot: bật correlated publisher confirms và returns

Với **Spring AMQP**, `RabbitTemplate` hỗ trợ publisher confirms và publisher returns. Ví dụ cấu hình Spring Boot:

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

Giữ credentials trong biến môi trường hoặc secret manager, không ghi mật khẩu thật trong repository.

**Ý nghĩa các cấu hình:**

| Cấu hình | Vai trò |
| --- | --- |
| `publisher-confirm-type: correlated` | Bật publisher confirms có thể liên hệ từng publish qua `CorrelationData` |
| `publisher-returns: true` | Cho phép xử lý returned message |
| `template.mandatory: true` | Khi gửi, yêu cầu return nếu message không có đường định tuyến cuối |

Chỉ bật `publisher-confirm-type` **không làm mọi lệnh `convertAndSend` tự đợi confirm**. Phải đọc callback hoặc future và xử lý kết quả.

### Ví dụ nhận ACK/NACK cùng returned message

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringOrderPublisher {
    private final RabbitTemplate template;

    public SpringOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void sendAndCheck(String eventId, String routingKey, String json)
            throws Exception {
        CorrelationData correlation = new CorrelationData(
            UUID.randomUUID().toString()); // ID của lần publish

        template.convertAndSend(
            "orders.events.demo",
            routingKey,
            json,
            message -> {
                var p = message.getMessageProperties();
                p.setMessageId(UUID.randomUUID().toString());
                p.setContentType("application/json");
                p.setHeader("eventId", eventId);
                return message;
            },
            correlation
        );

        // Lab/synchronous example: chờ confirm có timeout.
        CorrelationData.Confirm confirm =
            correlation.getFuture().get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason());
        }

        if (correlation.getReturned() != null) {
            var returned = correlation.getReturned();
            throw new IllegalStateException(
                "Unroutable: " + returned.getReplyText()
                + ", key=" + returned.getRoutingKey());
        }

        System.out.println("Confirm ACK without returned message");
        // Chưa chứng minh consumer đã xử lý.
    }
}
~~~

Trong các phiên bản Spring AMQP có hỗ trợ `CorrelationData.getFuture()` và `getReturned()`, returned message liên quan đến publish được ghi nhận để ứng dụng kiểm tra cùng kết quả confirm. Hãy dùng phiên bản Spring Boot/Spring AMQP phù hợp và xác minh API trong dự án cụ thể.

**Chú ý:**

1. `CorrelationData` là dữ liệu theo dõi publisher confirm/return ở **phía Spring client**; nó không mặc nhiên giống AMQP property `correlationId` dùng cho request/reply.
2. Ví dụ chờ đồng bộ để dễ quan sát; publisher throughput cao nên dùng callback/future không chặn hoặc outbox worker.
3. Nếu `future.get` timeout hoặc connection bị mất, kết quả publish là **unknown**, không thể khẳng định message đã mất; cần chính sách retry với `eventId` ổn định.
4. Nếu dùng **alternate exchange** và message được đưa vào fallback queue, `getReturned()` thường vẫn `null`. Phải quan sát fallback queue thay vì kết luận đã đến đúng queue nghiệp vụ.
5. Nếu dùng converter để chuyển đối tượng sang JSON, hãy cấu hình converter và schema rõ ràng; đừng giả định mọi đối tượng `String` tự trở thành dữ liệu JSON kiểu domain.

### Producer API nên trả trạng thái gì?

Với tác vụ bất đồng bộ, HTTP endpoint có thể trả **202 Accepted** sau khi đã lưu yêu cầu/outbox theo hợp đồng, chứ **không tuyên bố consumer đã xử lý**. Nếu API cần đợi broker confirm, cần quy định deadline và lỗi khi kết quả không chắc chắn; vẫn không nên gọi trạng thái đó là “đơn hàng đã hoàn tất”.

## 10. Mất kết nối hoặc timeout: trạng thái *unknown* là vấn đề lớn nhất

Giả sử publisher gửi `eventId=E1`, RabbitMQ đã lưu message và gửi confirm, nhưng confirm bị mất do connection đứt.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Durable Queue
    P->>B: Publish eventId=E1
    B->>Q: Chấp nhận E1
    B--xP: Confirm ACK bị mất do connection
    Note over P: Không nhận confirm<br/>trạng thái UNKNOWN
    P->>B: Retry E1 (publish mới)
    B->>Q: Có thể nhận E1 lần nữa
    Note over Q: Consumer phải xử lý trùng an toàn
~~~

**Kết luận:** timeout không chứng minh thất bại; ngược lại, việc thử lại sau timeout có thể tạo **bản sao nghiệp vụ**. Điều này giải thích tại sao hệ thống dùng RabbitMQ thường thiết kế theo **at-least-once processing với idempotency**, thay vì dựa vào kết luận exactly-once từ một lời gọi publish.

### Không tái sử dụng publish sequence number qua recovery

Khi channel mới được tạo hoặc connection được khôi phục, confirm sequence numbers thuộc **ngữ cảnh channel mới**. Ứng dụng nên liên hệ retry với **eventId / outbox record** ổn định, không dựa vào số confirm cũ.

### Vì sao auto recovery không phải là retry nghiệp vụ?

RabbitMQ Java Client có chức năng phục hồi connection/topology trong một số điều kiện, nhưng **không tự đảm bảo replay đúng mọi message đã publish khi connection bị gián đoạn**. Ứng dụng phải quyết định xử lý những publish có kết quả không chắc chắn bằng nguồn dữ liệu bền, thời hạn và chính sách retry phù hợp.

## 11. Transactional outbox và idempotency sau confirm timeout

Giả sử `Order Service` ghi đơn hàng thành công trong database rồi publish sự kiện. Nếu commit database và publish RabbitMQ là hai thao tác độc lập, lỗi giữa hai thao tác có thể làm **đơn hàng đã có nhưng sự kiện không phát**.

**Transactional outbox** giúp ghi thông tin đơn hàng và bản ghi sự kiện cần phát **trong cùng một transaction database**:

~~~mermaid
flowchart LR
    A["Order API"] --> DB[("Orders + Outbox<br/>cùng DB transaction")]
    DB --> R["Outbox relay"]
    R -->|"basic.publish eventId=E1"| E{"RabbitMQ Exchange"}
    E --> Q[("orders.created.q")]
    E -.->|"publisher confirm"| R
    Q --> C["Consumer idempotent"]
~~~

Ví dụ outbox record:

~~~json
{
  "eventId": "evt-2026-001",
  "eventType": "order.created",
  "aggregateId": "ORD-1001",
  "payload": {"orderId": "ORD-1001"},
  "state": "PENDING",
  "attemptCount": 0
}
~~~

Outbox relay có thể thực hiện:

1. Đọc sự kiện `PENDING` có khóa `eventId` bất biến.
2. Publish message (có ID/headers liên kết) qua RabbitMQ.
3. Chờ publisher confirm hoặc xử lý callback theo cấu trúc bất đồng bộ.
4. Đánh dấu `BROKER_CONFIRMED` khi có confirm theo hợp đồng **và** đã xử lý thông tin return theo yêu cầu routing.
5. Với NACK hoặc trạng thái `UNKNOWN`, giữ bản ghi để kiểm tra và retry có backoff/giới hạn; không sinh `eventId` mới cho cùng sự kiện.

Nếu relay crash **sau khi broker confirm nhưng trước khi outbox cập nhật trạng thái**, lần chạy sau có thể publish lại. Consumer cần **idempotency** (ví dụ unique key `(consumer_name, eventId)` trong transaction nghiệp vụ) để tránh thực hiện side effect hai lần.

**Outbox không tự bảo đảm exactly-once.** Nó giúp chống mất sự kiện do khoảng trống transaction giữa DB và broker, nhưng vẫn cần retry, idempotency, giám sát và chính sách xử lý sự kiện mắc kẹt.

## 12. Message vào queue rồi: consumer acknowledgement là tầng khác

Sau khi publisher được confirm và message ở queue, consumer vẫn có thể:

- Chưa hoạt động: message tồn trong backlog theo đặc tính queue và chính sách giữ.
- Đang xử lý nhưng chưa ACK: broker ghi nhận delivery chưa được xác nhận.
- Xử lý thành công rồi ACK: broker có thể loại message khỏi queue.
- NACK/reject với `requeue=true`: message có thể quay lại queue và được giao lại.
- NACK/reject với `requeue=false`: message có thể chuyển sang DLX/DLQ nếu cấu hình phù hợp, hoặc bị loại bỏ.
- Bị mất connection trước ACK: message chưa ack có thể được giao lại khi broker nhận biết connection/channel kết thúc.

| Cơ chế | Nơi phát tín hiệu | Định danh dùng để đối chiếu | Ý nghĩa |
| --- | --- | --- | --- |
| Publisher confirm | **Broker → Publisher** | Publish sequence number trên channel; `CorrelationData` ở Spring | Kết quả xử lý publish |
| Publisher return | **Broker → Publisher** | Message properties/headers và callback return | Không có đường định tuyến đến queue cuối |
| Consumer acknowledgement | **Consumer → Broker** | `deliveryTag` trên consuming channel | Delivery được xác nhận xử lý theo chính sách |
| Event idempotency | **Ứng dụng/DB** | `eventId` hoặc khóa nghiệp vụ | Ngăn tác dụng nghiệp vụ trùng khi redelivery/retry |

**Dead-letter exchange (DLX)** thường xử lý message đã vào queue nhưng bị loại theo các điều kiện như reject/nack không requeue, TTL hoặc queue length limit. **Alternate exchange (AE)** xử lý message không được exchange định tuyến đến queue ngay từ đầu. Hai cơ chế có cùng mục tiêu bảo toàn/giám sát luồng lỗi ở những **giai đoạn khác nhau**.

## 13. Lab: tái hiện “client thành công nhưng broker/queue chưa được chứng minh”

Thực hành trên **vhost lab** `orders-dev`. Không sử dụng queue sản xuất. Cần một RabbitMQ broker, quyền khai báo topology và công cụ Java Client, Spring AMQP hoặc Management UI tương đương.

### 13.1. Chuẩn bị topology

Tạo:

| Tài nguyên | Khai báo |
| --- | --- |
| Exchange | `orders.events.demo`, `direct`, durable |
| Queue | `orders.created.demo.q`, durable, non-exclusive, non-auto-delete |
| Binding | `orders.events.demo` → `orders.created.demo.q`, key `order.created` |

Không tạo binding `order.unknown`. Không cấu hình alternate exchange cho lab phần đầu; phải phân biệt nó với một fallback hợp lệ khi chạy thực tế.

### 13.2. Thử bốn trường hợp

| Test | Lệnh publish | Kỳ vọng quan sát |
| --- | --- | --- |
| **A** | `order.created`, không bật confirms, `mandatory=false` | Lệnh client có thể trả về, nhưng **chưa có bằng chứng confirm** từ broker |
| **B** | `order.created`, bật confirms, `mandatory=true` | Có confirm ACK khi broker xử lý thành công; queue có message nếu chưa có consumer |
| **C** | `order.unknown`, bật confirms, `mandatory=false` | Có thể nhận confirm ACK **dù message không vào queue** |
| **D** | `order.unknown`, bật confirms, `mandatory=true` và return listener | Có thể nhận **`basic.return`** cùng **confirm ACK** |

**Đếm queue:** khi test theo thứ tự A–D, nếu chưa có consumer, không có message cũ và broker xử lý A/B bình thường, queue dự kiến có các message từ **A và B**, không phải C/D. Test A không có confirm không có nghĩa chắc chắn message không tới broker; nó chỉ thiếu bằng chứng xác nhận. Cần hiểu khác biệt này khi diễn giải kết quả.

### 13.3. Dùng Management UI/CLI kiểm chứng

Trên môi trường quản trị RabbitMQ:

~~~bash
rabbitmqctl list_exchanges -p orders-dev name type durable
rabbitmqctl list_queues -p orders-dev name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p orders-dev
~~~

Management UI giúp xem exchange, binding và queue. Nếu có consumer đang chạy, `messages_ready=0` không chứng minh routing đã thất bại; message có thể đã được giao và ack rất nhanh. Đối chiếu log consumer và counters phù hợp.

### 13.4. Thử timeout hoặc lỗi connection có kiểm soát

Trong lab, tạo delay/fault ở đường mạng hoặc dừng client khi đang publish để nghiên cứu trường hợp **không nhận confirm**. Không thực hiện trên broker production; không dựa vào thời gian cụ thể để giả định một frame chắc chắn bị mất. Sau thử nghiệm, đối chiếu message `eventId` trong queue, log broker và outbox để nhận ra **“không biết kết quả” không tương đương “broker chắc chắn chưa nhận”**.

Nếu thử publish lại cùng `eventId`, hãy kiểm tra consumer idempotent để bảo đảm tác dụng nghiệp vụ chỉ thực hiện một lần.

### 13.5. Thử alternate exchange

Thêm **AE fanout + fallback queue** và khai báo AE trên exchange thử nghiệm khác hoặc dùng migration/policy đúng cách. Publish `order.unknown` với `mandatory=true`:

- Nếu AE đã route message đến fallback queue, publisher **không nhận return do unroutable**.
- Confirm ACK vẫn không chứng minh queue nghiệp vụ `orders.created.demo.q` nhận.
- Quan sát số lượng và metadata ở fallback queue để phân loại sự kiện chưa có binding.

**Không đổi arguments của một exchange đang tồn tại bằng cách redeclare không tương thích**; RabbitMQ có thể đóng channel với `PRECONDITION_FAILED`.

## 14. Quan sát và ghi log chính xác các mốc publish

Nên ghi log có cấu trúc, phân biệt **request gửi** với **publish result** và **consumer result**. Ví dụ:

~~~json
{
  "service": "order-service",
  "eventId": "evt-2026-001",
  "messageId": "msg-625a",
  "publishAttemptId": "pub-17",
  "exchange": "orders.events",
  "routingKey": "order.created",
  "vhost": "orders-prod",
  "publishState": "BROKER_CONFIRMED",
  "confirmation": "ACK",
  "routeState": "NOT_INDEPENDENTLY_VERIFIED",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Đây là **mẫu log của ứng dụng**, không phải JSON RabbitMQ tự tạo. `routeState` không có giá trị mặc định ở broker; hệ thống phải tự xác định dựa trên returns/AE/topology và xác minh tại queue khi yêu cầu.

Nên có các số liệu:

| Số liệu | Phát hiện |
| --- | --- |
| Số publish attempts và số confirm ACK/NACK | Mức xác nhận broker tiếp nhận |
| Số publish pending/confirm timeout | Kết nối chậm, broker quá tải, sự kiện trạng thái chưa chắc chắn |
| Số publisher returns | Routing không có queue cuối khi dùng `mandatory` |
| Số message vào fallback queue | Có message không tới đường nghiệp vụ mong muốn dù không return |
| Queue `ready`, `unacknowledged`, consumer count, deliver/ack rate | Backlog, consumer chưa xử lý, tắc nghẽn |
| TTL/DLX/DLQ, retry rate | Message đã vào queue nhưng không được xử lý bình thường |
| Disk/memory alarms và flow control | Áp lực tài nguyên có thể ảnh hưởng tốc độ publish và confirm |

Không dùng **`messageId` hoặc `eventId` làm nhãn Prometheus cho từng message** vì độ phân biệt quá cao. Hãy để ID trong logs/traces, còn metrics tổng hợp theo service, exchange, queue, loại kết quả và môi trường.

## 15. Các lỗi nhận thức thường gặp

**“Không có exception từ `basicPublish` nghĩa là broker đã lưu message.”** Sai. Cần publisher confirm để có tín hiệu broker, cùng cấu hình queue/persistence phù hợp.

**“Publisher confirm ACK nghĩa là mọi consumer đã làm xong.”** Sai. Đây là xác nhận phía publisher, không phải consumer acknowledgement.

**“Publisher confirm ACK nghĩa là message phải nằm trong queue nghiệp vụ.”** Không luôn đúng. Message unroutable vẫn có thể ACK; AE có thể đưa sang queue khác.

**“Message không có binding sẽ tạo publisher confirm NACK.”** Không mặc nhiên. Unroutable và broker confirm NACK là hai hiện tượng khác nhau.

**“Dùng `mandatory=true` rồi không thấy return là đủ kết luận.”** Không đầy đủ: cần xử lý callback đồng bộ đúng và kiểm tra khả năng message đi qua alternate exchange.

**“Timeout là publish thất bại, cứ sinh eventId mới gửi lại.”** Sai. Broker có thể đã nhận message; sinh eventId mới làm consumer khó nhận ra sự kiện trùng.

**“Có durable queue và persistent message là không thể mất dữ liệu.”** Không đúng. Cần publisher confirms, kiểu queue/lưu trữ, policy, replica và kiểm soát sự cố.

**“Connection auto recovery sẽ tự bảo đảm replay chính xác publish đang dở.”** Không nên mặc định như vậy. Cần outbox, retry và idempotency ở ứng dụng.

**“Một HTTP 200 từ publisher chứng minh công việc hoàn tất.”** Không phải nếu endpoint chỉ xếp công việc vào message broker. Hợp đồng API phải nêu rõ trạng thái được xác nhận.

## 16. Checklist vận hành publisher đáng tin cậy

- [ ] Đã phân biệt `CLIENT_SENT`, `BROKER_CONFIRMED`, `UNROUTABLE`, `UNKNOWN` và `BUSINESS_PROCESSED`.
- [ ] Publisher sử dụng confirm mode hoặc Spring correlated publisher confirms phù hợp.
- [ ] Có deadline và xử lý ACK/NACK/timeout/mất connection; không đánh dấu thành công từ `basicPublish` đơn lẻ.
- [ ] Có `mandatory`/returns hoặc AE khi cần phát hiện không có binding, và phân biệt **fallback queue** với **queue nghiệp vụ**.
- [ ] Message cần lưu bền có cấu hình persistence, durable queue, loại queue và bảo vệ lưu trữ phù hợp.
- [ ] Có event ID bất biến, outbox/nguồn sự kiện bền và consumer idempotent khi retry.
- [ ] Có consumer acknowledgement và retry/DLX/DLQ cho lỗi xảy ra **sau** routing.
- [ ] Có log/traces cho `eventId`, `publishAttemptId`, exchange, routing key, vhost và kết quả confirm/return.
- [ ] Có chỉ số confirm latency, publish returns, backlog, DLQ và memory/disk alarms.
- [ ] Có phân quyền vhost/user, TLS theo yêu cầu, secret manager và hạn chế metadata nhạy cảm.
- [ ] Có test smoke publish key khớp, key không khớp, confirm timeout và consumer redelivery trong môi trường kiểm thử.

## 17. Câu hỏi tự đánh giá

1. Vì sao `basicPublish` trả về không đủ chứng minh broker đã chấp nhận trách nhiệm với message?
2. Publisher confirm ACK xác nhận điều gì và **không** xác nhận điều gì? Nó khác consumer ACK ra sao?
3. Một message `order.unknown` không khớp binding nào nhưng publisher nhận confirm ACK. Đây có phải lỗi bất thường không?
4. `mandatory=true` và `basic.return` giúp xử lý tình huống nào? Chúng có thay thế publisher confirms không?
5. Khi exchange chính không route được nhưng alternate exchange đưa message vào fallback queue, publisher có nhất thiết nhận `basic.return` không?
6. Nếu không nhận confirm trước timeout, vì sao không được kết luận message chắc chắn bị mất?
7. Tại sao một lần retry nên giữ `eventId` cũ, ngay cả khi tạo `messageId` mới cho lần publish?
8. Một consumer đã cập nhật database nhưng mất kết nối trước ack. Điều này có liên hệ gì với kết luận “broker đã confirm publish”?
9. Hãy phân biệt DLX/DLQ và AE theo giai đoạn kích hoạt. Khi nào message đã vào queue có thể đi DLX?
10. Thiết kế một API nhận đơn hàng bất đồng bộ: trạng thái nào bạn trả về sau khi lưu outbox, sau publisher confirm, và sau khi consumer xác nhận kết quả nghiệp vụ?

## 18. Tài liệu tham khảo

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): hai cơ chế ACK, phạm vi và độ tin cậy.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish, `mandatory`, returns và xử lý lỗi.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): routing key, binding và message unroutable.
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae): đường dự phòng cho message không route được.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): kết nối, phục hồi và các vùng không chắc chắn.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): độ bền và replication theo quorum.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel`, confirm/return callbacks và `BasicProperties`.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): tra mục publisher confirms/returns và `RabbitTemplate` để đối chiếu các API/cấu hình theo phiên bản Spring AMQP đang sử dụng.

### Ghi nhớ

**Một lệnh publish chạy xong ở client không chứng minh broker đã tiếp nhận message.** Muốn có tín hiệu từ broker, dùng **publisher confirms**, nhưng **confirm ACK chỉ xác nhận lần publish theo ngữ nghĩa của broker, không chứng minh message đã đến queue mong muốn hoặc consumer đã xử lý**. Dùng **`mandatory`/publisher returns** và quan sát alternate exchange khi cần phát hiện unroutable; dùng **consumer acknowledgements** để quản lý delivery. Khi confirm timeout hoặc mất kết nối, kết quả là **không chắc chắn** và retry có thể gây trùng: giữ `eventId` ổn định, cân nhắc transactional outbox, xử lý idempotent và giám sát toàn tuyến từ publisher tới queue và consumer.
