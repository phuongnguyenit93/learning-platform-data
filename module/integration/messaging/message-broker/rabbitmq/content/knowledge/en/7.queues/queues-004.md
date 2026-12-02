# Exclusive queue và quan hệ với kết nối sở hữu trong RabbitMQ

## 1. Mục tiêu bài học

Trong chương **Hàng đợi** của RabbitMQ, một queue không chỉ được xác định bởi tên và khả năng lưu message. Thuộc tính **`exclusive`** quyết định **connection nào được sử dụng queue** và **khi nào queue bị xóa**. Đây là nền tảng để thiết kế hàng đợi phản hồi RPC, hàng đợi tạm của một phiên client và các consumer gắn với một instance.

Trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, bạn sẽ dùng RabbitMQ để truyền thông điệp bất đồng bộ qua exchange, queue, binding và routing bằng Java/Spring AMQP. Exclusive queue xuất hiện trong các tình huống đơn giản nhưng có liên hệ trực tiếp với publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn có thể:

1. Giải thích **connection sở hữu (declaring/owning connection)** của một exclusive queue.
2. Phân biệt **connection**, **channel**, **consumer** và **publisher** khi truy cập exclusive queue.
3. Dự đoán kết quả khi đóng một channel, hủy consumer, đóng connection hoặc mất kết nối TCP.
4. Phân biệt chính xác `exclusive`, `autoDelete` và `durable` ở cấp queue.
5. Viết ví dụ Java client chứng minh quyền truy cập trên cùng connection và lỗi `RESOURCE_LOCKED` từ connection khác.
6. Dùng hàng đợi tạm với tên do broker hoặc Spring AMQP tạo, đồng thời nhận diện rủi ro khi reconnect.
7. Quyết định lúc nào cần **durable shared queue** thay vì **exclusive temporary queue**.

> **Phạm vi:** Bài dùng AMQP 0-9-1 và RabbitMQ Java client/Spring AMQP. Exclusive queue trong RabbitMQ là queue **classic** gắn với một connection; không thiết kế exclusive quorum queue hay exclusive stream theo nghĩa này.

## 2. Exclusive queue là gì?

Một queue được khai báo với `exclusive=true` thuộc về **chính connection đã khai báo nó**. Khi connection này còn sống, các channel trên cùng connection có thể thực hiện những thao tác phù hợp như declare lại, đăng ký consumer, `basic.get`, `basic.ack`, purge hoặc xóa queue.

Một connection **khác**, dù dùng cùng user và vhost, **không thể sử dụng queue theo các thao tác hạn chế bởi exclusive ownership** như consume, passive declare, purge hoặc delete. RabbitMQ thường trả về lỗi kênh `RESOURCE_LOCKED` (AMQP reply code `405`) khi connection ngoài sở hữu cố truy cập theo cách đó.

**Queue bị xóa khi connection sở hữu đóng hoặc bị mất** (chẳng hạn đứt TCP hoặc heartbeat timeout đã được broker phát hiện). Không cần consumer cuối cùng phải unsubscribe.

```mermaid
flowchart LR
    subgraph OWNER["Connection A: sở hữu queue"]
        CH1["Channel 1<br/>queue.declare(exclusive=true)"]
        CH2["Channel 2<br/>basic.consume / basic.get"]
    end
    subgraph OTHER["Connection B"]
        CH3["Channel 1<br/>queue.declare-passive: RESOURCE_LOCKED"]
        PUB["Publisher<br/>basic.publish tới exchange"]
    end
    Q["Exclusive queue<br/>amq.gen-..."]
    X["Exchange"]
    CH1 -->|"tạo và sở hữu"| Q
    Q -->|"deliver"| CH2
    CH3 -. "không được truy cập trực tiếp" .-> Q
    PUB -->|"publish theo routing key"| X
    X -->|"binding"| Q
```

Điểm khác biệt quan trọng trong sơ đồ: **hạn chế sở hữu không có nghĩa publisher ở connection khác bị cấm gửi message vào queue qua exchange**. RabbitMQ vẫn định tuyến publish theo exchange, binding, routing key và quyền publish của user. Điều bị hạn chế là việc **trực tiếp thao tác với queue** bởi connection không sở hữu.

### Thuộc tính exclusive thuộc về connection, không phải channel

Giả sử connection A mở channel 1 và channel 2:

1. Channel 1 tạo `temp.q` với `exclusive=true`.
2. Channel 2 (cùng connection A) có thể consume từ `temp.q` nếu có quyền phù hợp.
3. Đóng **channel 1** không tự làm queue biến mất, vì **connection A vẫn sống**.
4. Đóng **connection A** làm queue bị xóa, bất kể channel nào còn giữ consumer.

Vì vậy câu “exclusive queue chỉ có một channel” là **sai**. Quy tắc là **chỉ có một connection sở hữu**, không phải chỉ một channel hay chỉ một consumer. Nhiều consumer trên các channel của cùng connection có thể được đăng ký, nhưng thường không cần thiết với một queue tạm dành cho một client.

## 3. Cách khai báo và ý nghĩa từng tham số

AMQP 0-9-1 có phương thức khai báo queue với các thuộc tính:

```java
channel.queueDeclare(
    String queueName,
    boolean durable,
    boolean exclusive,
    boolean autoDelete,
    Map<String, Object> arguments
);
```

Với một **exclusive temporary queue** thông dụng:

```java
String queueName = channel.queueDeclare(
    "",     // Để RabbitMQ tự sinh tên.
    false,  // Không durable.
    true,   // Chỉ connection đang khai báo được sử dụng.
    true,   // Đồng thời auto-delete khi thỏa điều kiện của auto-delete.
    null
).getQueue();
```

Tên trả về có dạng `amq.gen-...`, tùy broker. Đừng đoán tên hoặc tự ghi cứng chuỗi giả định.

| Thuộc tính | Giá trị khuyến nghị cho queue tạm | Ý nghĩa |
| --- | --- | --- |
| `queueName` | `""` khi khai báo để broker tự sinh | Tránh trùng tên, giảm race condition khi reconnect |
| `durable` | `false` | Queue gắn với connection, không có lý do yêu cầu sống qua restart |
| `exclusive` | `true` | Chỉ declaring connection được consume/quản lý queue; mất connection thì xóa |
| `autoDelete` | Thường `true` | Cũng yêu cầu xóa khi consumer cuối cùng rời đi sau khi queue từng có consumer |
| `arguments` | `null` hoặc các argument phù hợp | Cấu hình bổ sung, không thay exclusive ownership |

**`exclusive=true` không yêu cầu `autoDelete=true`**. Nếu `exclusive=true` và `autoDelete=false`, queue **vẫn bị xóa khi connection sở hữu mất**. Bật cả hai phổ biến với reply queue tạm vì muốn giải phóng queue khi không còn consumer, đồng thời chắc chắn giải phóng khi connection biến mất.

### Tên queue do broker tạo

Java client còn có dạng viết gọn:

```java
String queueName = channel.queueDeclare().getQueue();
```

Lệnh này khai báo queue **không durable, exclusive, auto-delete, tên do broker tạo**. Đây là dạng thường thấy trong tutorial RPC với queue phản hồi riêng cho client.

Khi khai báo queue qua `queueDeclare("", ...)`, queue name trong lời gọi là rỗng, nhưng **tên thật của queue sau khi tạo không rỗng**. Publisher/consumer nên dùng `queueName` trả về, hoặc binding tới exchange có tên để phía gửi không phải biết tên ngẫu nhiên.

## 4. Vòng đời: điều gì làm queue biến mất?

Hiểu vòng đời giúp xác định một message đã đi đâu khi ứng dụng reconnect hoặc broker restart.

```mermaid
stateDiagram-v2
    [*] --> Declared: Connection A queue.declare(exclusive=true)
    Declared --> Active: Bind và consume / publish
    Active --> Declared: Consumer cancel nhưng connection còn (autoDelete=false)
    Declared --> Deleted: Connection A đóng hoặc mất
    Active --> Deleted: Connection A đóng hoặc mất
    Active --> Deleted: Consumer cuối rời (nếu autoDelete=true, đã từng consume)
    Deleted --> [*]
```

Sơ đồ mô tả queue exclusive với hai đường xóa khả dĩ. Nếu `autoDelete=true` và đã từng có consumer, hủy consumer cuối cùng cũng có thể xóa queue ngay khi connection còn sống. Nếu không bật auto-delete, hủy consumer **không đủ** để xóa exclusive queue.

| Sự kiện | `exclusive=true, autoDelete=false` | `exclusive=true, autoDelete=true` |
| --- | --- | --- |
| Đóng channel đã khai báo; connection vẫn còn | Queue **còn** | Queue có thể còn nếu chưa kích hoạt điều kiện auto-delete |
| Đóng một consumer nhưng vẫn có consumer khác | Queue **còn** | Queue **còn** khi vẫn có consumer |
| Hủy consumer cuối sau khi queue từng có consumer | Queue **còn** | Queue **bị xóa** |
| Queue chưa từng có consumer | Queue **còn** nếu connection còn | Auto-delete chưa kích hoạt do chưa từng consume |
| Đóng sạch connection sở hữu | Queue **bị xóa** | Queue **bị xóa** |
| Mất TCP/heartbeat, broker phát hiện connection đã chết | Queue **bị xóa** | Queue **bị xóa** |
| Broker/node restart | Queue **không sống qua restart** | Queue **không sống qua restart** |

### Đóng channel không giống đóng connection

Một lỗi thường gặp là tạo queue qua channel ngắn hạn, rồi cho rằng queue chỉ sống đến khi channel đó đóng. Sự thực queue thuộc về **connection**, nên vẫn có thể tồn tại sau khi channel khai báo đã đóng.

Điều này không có nghĩa một consumer trên channel đã đóng vẫn hoạt động. **Consumer subscription gắn với channel**, nên đóng channel sẽ hủy consumer trên channel đó. Queue có biến mất vì việc này hay không còn phụ thuộc cờ `autoDelete` và số consumer còn lại.

### Dọn dẹp khi connection mất có thể không tức thời

Một lần đứt mạng không phải lúc nào broker cũng phát hiện ngay. RabbitMQ có thể cần TCP close, heartbeat timeout hoặc cơ chế khác để nhận biết connection đã chết. Trong khoảng thời gian đó, exclusive queue còn tồn tại và vẫn thuộc connection cũ.

Nếu client reconnect và cố tạo **exclusive queue có tên cố định** trước khi broker dọn queue của connection cũ, broker có thể báo `RESOURCE_LOCKED` hoặc lỗi khai báo. Đây là **race condition**, không nhất thiết do sai user.

Vì vậy RabbitMQ khuyến nghị dùng **tên do broker sinh** cho exclusive queue trong Java client. Khi cần thực hiện recovery, hãy thiết kế sao cho queue cũ biến mất, queue mới có thể được tạo lại và các binding/consumer được khôi phục phù hợp.

## 5. Phân biệt `exclusive`, `autoDelete` và `durable`

Các cờ có tên gần giống nhưng quyết định những chuyện rất khác nhau.

| Thuộc tính | Câu hỏi nó trả lời | Điều kiện chính |
| --- | --- | --- |
| `exclusive` | **Connection nào** được sử dụng queue, và mất connection có xóa queue không? | Chỉ declaring connection được thao tác; connection mất → queue bị xóa |
| `autoDelete` | Queue có tự xóa khi **consumer cuối cùng** rời đi không? | Phải đã từng có ít nhất một consumer |
| `durable` | Định nghĩa queue có sống qua broker restart không? | Độ bền topology; không bảo đảm mọi message bền |
| `x-expires` / queue TTL | Queue không được dùng trong một thời gian có hết hạn không? | Hết khoảng thời gian không sử dụng theo cơ chế broker |
| `exclusive consumer` (\`basic.consume(..., exclusive=true)\`) | Một consumer có chiếm độc quyền quyền **consume** không? | Ràng buộc ở cấp subscription, không phải cờ exclusive của queue |

### Exclusive queue và exclusive consumer là hai khái niệm khác nhau

- **Exclusive queue (`queueDeclare(..., exclusive=true, ...)`):** quyền sở hữu gắn với **connection khai báo queue**. Queue bị xóa khi connection đó mất.
- **Exclusive consumer (`basicConsume(..., exclusive=true, ...)`):** broker hạn chế queue chỉ có một consumer theo ngữ nghĩa subscription; queue **không tự trở thành exclusive queue** và vòng đời queue không tự gắn với connection tạo consumer.

Có thể có **một consumer exclusive trên một queue durable, non-exclusive**, để chỉ một consumer nhận trong một thời điểm; queue vẫn có thể tồn tại lâu dài. Ngược lại, một **exclusive queue** có thể có hơn một consumer trên cùng connection nếu không yêu cầu subscription exclusive.

Để tránh lẫn lộn, trong Java hãy xem cờ `exclusive` nằm ở **`queueDeclare`** hay **`basicConsume`**.

### `durable=true` không làm exclusive queue sống lâu hơn connection

Đặt đồng thời `exclusive=true` và `durable=true` là tổ hợp không hợp lý. Exclusive queue không thể tồn tại sau khi declaring connection mất; trong trường hợp broker restart, connection cũ cũng mất. RabbitMQ xem exclusive queue là **transient classic queue**; không nên thiết kế dữ liệu cần giữ lại lâu dài trên queue này.

Nếu ứng dụng cần **công việc chưa xử lý vẫn còn sau restart, failover hoặc redeploy**, hãy dùng queue **durable, non-exclusive** và gửi message persistent với publisher confirms, consumer acknowledgements, chiến lược retry/DLQ phù hợp.

### `autoDelete=false` cũng không cứu exclusive queue sau disconnect

Một queue có thể được khai báo:

```java
channel.queueDeclare("temp.fixed.name", false, true, false, null);
```

Queue này sẽ không tự xóa chỉ vì consumer cuối cùng rời đi, nhưng **vẫn bị xóa khi connection sở hữu đóng hoặc chết**. Đừng dùng `autoDelete=false` như một biện pháp thay thế durability.

## 6. Cùng connection và khác connection: quyền truy cập thực tế

| Thao tác | Channel khác trên **connection sở hữu** | Channel của **connection khác** |
| --- | --- | --- |
| `queueDeclarePassive(queueName)` | Được nếu queue còn | Thường lỗi `RESOURCE_LOCKED` |
| `basicConsume(queueName, ...)` | Được | Lỗi `RESOURCE_LOCKED` |
| `basicGet(queueName, ...)` | Được | Lỗi `RESOURCE_LOCKED` |
| `queuePurge` hoặc `queueDelete` | Được, nếu đủ quyền | Lỗi `RESOURCE_LOCKED` |
| Bind/unbind dùng queue làm đích | Được khi đủ quyền và đúng topology | Không được thao tác queue thuộc connection khác |
| `basicPublish(exchange, routingKey, ...)` để broker route tới queue | Có thể | **Có thể**, nếu exchange/binding và quyền publish cho phép |

Phân biệt **publish qua exchange** với **thao tác trực tiếp lên queue**. Khi publisher ở connection B gửi tới default exchange `""` với routing key bằng tên exclusive queue do connection A tạo, broker có thể đưa message vào queue của A. Publisher **không được** consume hay purge queue chỉ vì biết tên của nó.

Vì vậy exclusive queue **không phải cơ chế phân quyền publish**. Cần áp dụng vhost isolation, RabbitMQ permissions, TLS, authentication và kiểm tra ngữ cảnh nghiệp vụ. Nếu muốn publisher không phụ thuộc tên queue tạm, hãy bind queue vào một exchange có tên với routing key ổn định.

### Lỗi khi connection khác truy cập queue

RabbitMQ thường trả:

```text
RESOURCE_LOCKED (405)
cannot obtain exclusive access to locked queue
```

Đây là **channel-level exception**. Channel gây lỗi sẽ bị đóng; connection khác hoặc channel khác vẫn có thể hoạt động. Java client có thể nhận lỗi dưới dạng `IOException` chứa shutdown signal; không tiếp tục sử dụng channel đã bị broker đóng.

Sau khi owner connection chết và queue được dọn, connection B kiểm tra `queueDeclarePassive(queueName)` có thể gặp `NOT_FOUND (404)` thay vì `RESOURCE_LOCKED`, vì queue **không còn tồn tại**. Hai lỗi biểu thị hai trạng thái khác nhau.

## 7. Ví dụ Java client: tự kiểm chứng connection sở hữu

Lab dưới đây dùng RabbitMQ Java client (`com.rabbitmq:amqp-client`), giả định broker AMQP chạy ở `localhost:5672`, tài khoản có quyền cấu hình và publish/consume thích hợp trong cùng vhost.

Mục đích:

1. Tạo **hai connection**: A là owner và B là publisher/observer.
2. Tạo queue exclusive qua channel 1 của A.
3. **Đóng channel khai báo** nhưng giữ connection A sống.
4. Từ B publish message qua **default exchange** vào queue của A.
5. Channel 2 của A đọc message; chứng minh queue thuộc **connection**, không thuộc một channel.
6. B cố passive-declare queue và nhận `RESOURCE_LOCKED`.
7. Đóng A, chờ broker dọn queue; B không còn thấy queue.

### 7.1. Mã hoàn chỉnh

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

public class ExclusiveQueueOwnershipDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Nếu không dùng lab guest/guest trên localhost, cấu hình
        // username, password và virtual host thích hợp.

        try (Connection owner = factory.newConnection("owner-A");
             Connection outsider = factory.newConnection("other-B")) {

            String queueName;

            // Queue do connection A sở hữu.
            try (Channel declare = owner.createChannel()) {
                queueName = declare.queueDeclare(
                        "",     // Tên do server sinh.
                        false,  // Không durable.
                        true,   // Exclusive.
                        false,  // Tắt autoDelete để phân biệt việc đóng channel.
                        null
                ).getQueue();

                System.out.println("Created exclusive queue: " + queueName);
            }

            // Channel khai báo đã đóng, nhưng owner connection vẫn mở.
            try (Channel receiver = owner.createChannel();
                 Channel publisher = outsider.createChannel()) {

                // Connection B được publish qua exchange;
                // B không trực tiếp consume hoặc quản lý queue.
                publisher.confirmSelect();
                publisher.basicPublish(
                        "", queueName,
                        MessageProperties.TEXT_PLAIN,
                        "hello-exclusive".getBytes(StandardCharsets.UTF_8));
                publisher.waitForConfirmsOrDie(5_000);

                GetResponse delivery = receiver.basicGet(queueName, false);
                if (delivery == null) {
                    throw new IllegalStateException("Message not found");
                }

                System.out.println("Owner received: " + new String(
                        delivery.getBody(), StandardCharsets.UTF_8));
                receiver.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false);
            }

            // Tạo channel mới trên connection B để thử thao tác bị cấm.
            Channel forbidden = outsider.createChannel();
            try {
                forbidden.queueDeclarePassive(queueName);
                throw new IllegalStateException(
                        "Unexpected success: outsider accessed exclusive queue");
            } catch (IOException expected) {
                System.out.println(
                        "Expected RESOURCE_LOCKED (405): "
                        + expected.getMessage());
                // Channel forbidden đã bị broker đóng khi xảy ra lỗi.
            }

            // Đóng declaring connection A: queue exclusive bị xóa.
            owner.close();

            // Trong lab local, broker thường xử lý close có kiểm soát ngay.
            // Nếu hệ thống có độ trễ, có thể đợi/xem trạng thái broker.
            Channel afterClose = outsider.createChannel();
            try {
                afterClose.queueDeclarePassive(queueName);
                throw new IllegalStateException(
                        "Queue should be deleted after owner close");
            } catch (IOException expected) {
                System.out.println(
                        "Expected NOT_FOUND (404): " + expected.getMessage());
            }
        }
    }
}
```

**Kết quả kỳ vọng** (tên queue và chi tiết exception tùy môi trường):

```text
Created exclusive queue: amq.gen-...
Owner received: hello-exclusive
Expected RESOURCE_LOCKED (405): ...
Expected NOT_FOUND (404): ...
```

Giải thích:

- `declare.queueDeclare("", false, true, false, null)` tạo queue classic, non-durable, exclusive; `autoDelete=false` nhằm chứng minh **đóng channel khai báo chưa đủ để xóa queue**.
- `publisher.basicPublish("", queueName, ...)` xuất phát từ connection B nhưng gửi qua exchange mặc định. Điều này **không vi phạm exclusive ownership** vì connection B không consume hoặc quản lý queue.
- `receiver.basicGet(queueName, false)` chạy trên channel khác nhưng vẫn thuộc connection A. Việc đọc thành công xác nhận queue thuộc **connection**.
- `forbidden.queueDeclarePassive(queueName)` từ connection B bị từ chối bằng `RESOURCE_LOCKED`. Broker đóng channel vi phạm; ta tạo channel mới cho bước tiếp theo.
- `owner.close()` là **đóng connection một cách chủ động**, nên queue bị xóa. Sau đó passive declare từ connection B có thể trả `NOT_FOUND` vì queue đã biến mất.

**Điểm giới hạn của lab:** Ở hệ thống phân tán, xử lý đóng connection và xóa queue có thể có độ trễ. Khi dùng mất mạng đột ngột thay vì `close()`, cần chờ broker phát hiện heartbeat timeout trước khi kết luận queue còn hay mất.

### 7.2. Sơ đồ vòng đời thực hành

```mermaid
sequenceDiagram
    participant A as Connection A (owner)
    participant B as Connection B
    participant R as RabbitMQ
    A->>R: Channel 1: queue.declare("", exclusive=true)
    R-->>A: queueName = amq.gen-123
    A->>R: Đóng Channel 1
    Note over A,R: Queue vẫn còn: connection A vẫn mở
    B->>R: basic.publish("", "amq.gen-123")
    R-->>A: Message chờ trên queue
    A->>R: Channel 2: basic.get("amq.gen-123")
    R-->>A: Delivery
    A->>R: basic.ack
    B->>R: queue.declare-passive("amq.gen-123")
    R-->>B: RESOURCE_LOCKED (đóng channel)
    A->>R: Connection.Close
    R->>R: Xóa exclusive queue
    B->>R: Channel mới: queue.declare-passive
    R-->>B: NOT_FOUND
```

## 8. Java RPC: exclusive reply queue cho từng requester

Một ứng dụng cần query thông tin từ service khác có thể dùng **request/reply** qua RabbitMQ. Mỗi requester tạo một reply queue tạm:

```java
String replyQueue = channel.queueDeclare().getQueue();
// Queue không durable, exclusive=true, autoDelete=true.
```

Sau đó requester:

1. Đăng ký `basicConsume(replyQueue, ...)` **trên channel thuộc connection sở hữu**.
2. Publish request tới queue/exchange xử lý của responder.
3. Đặt `replyTo=replyQueue` và `correlationId` duy nhất cho request.
4. Responder đọc request, thực hiện nghiệp vụ, rồi publish response tới **exchange `""`**, routing key bằng `replyTo`.
5. Requester đọc response, so khớp `correlationId` và ack khi phù hợp.
6. Khi owner connection kết thúc, reply queue bị dọn tự động.

```mermaid
sequenceDiagram
    participant A as Requester (connection A)
    participant R as RabbitMQ
    participant B as Responder (connection B)
    A->>R: queue.declare("", exclusive=true)
    R-->>A: replyQueue=amq.gen-X
    A->>R: basic.consume(amq.gen-X)
    A->>R: Publish request(replyTo=amq.gen-X, correlationId=req-1)
    R->>B: Deliver request
    B->>R: Publish response(exchange="", routingKey=amq.gen-X, correlationId=req-1)
    R->>A: Deliver response
    A->>R: Ack response
    A->>R: Close connection
    R->>R: Xóa amq.gen-X
```

Một phần mã requester:

```java
String replyQueue = channel.queueDeclare().getQueue();
String correlationId = java.util.UUID.randomUUID().toString();

channel.basicConsume(
        replyQueue,
        false,  // Manual ack ở reply queue thật.
        (consumerTag, delivery) -> {
            String receivedId =
                    delivery.getProperties().getCorrelationId();
            if (correlationId.equals(receivedId)) {
                String result = new String(
                        delivery.getBody(),
                        java.nio.charset.StandardCharsets.UTF_8);
                System.out.println("Response: " + result);
            }
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
        },
        consumerTag -> {});

com.rabbitmq.client.AMQP.BasicProperties properties =
        new com.rabbitmq.client.AMQP.BasicProperties.Builder()
                .replyTo(replyQueue)
                .correlationId(correlationId)
                .build();

channel.basicPublish(
        "", "invoice.status.requests.q",
        properties,
        "ORDER-1001".getBytes(java.nio.charset.StandardCharsets.UTF_8));
```

Đây là **mảnh mã minh họa**, giả định channel, connection và request queue đã được chuẩn bị. Trong ứng dụng thật, phải có timeout, xử lý response trùng/đến muộn, publisher confirms/returns, kiểm tra lỗi và vòng đời consumer.

**Vì sao responder thuộc connection B vẫn gửi được response?** Responder **publish qua exchange**, không gọi `basicConsume` hay `queuePurge` đối với exclusive reply queue của requester. Queue vẫn được RabbitMQ định tuyến tới khi tồn tại và user được phép publish.

### Giới hạn độ tin cậy của exclusive reply queue

- Reply queue là **tạm thời**; nếu requester mất connection, queue sẽ bị xóa và response chưa đọc cũng mất.
- Responder có thể đã xử lý request dù requester timeout; timeout **không chứng minh** nghiệp vụ chưa chạy.
- Responder publish sau khi reply queue biến mất có thể tạo **unroutable response**. Khi cần quan sát, dùng `mandatory=true` và returns, thêm publisher confirms.
- Nếu kết quả cần lưu và truy xuất sau reconnect, dùng **reply queue bền vững**, một **event kết quả** hoặc cơ chế lưu trạng thái nghiệp vụ. Exclusive reply queue không phù hợp làm kho kết quả bền.

RabbitMQ còn hỗ trợ **Direct Reply-to**, một phương án request/reply tối ưu không tạo reply queue thật. Đây là lựa chọn khác, có ngữ nghĩa phản hồi at-most-once và hạn chế riêng; **không nhầm** Direct Reply-to với một exclusive queue đã khai báo.

## 9. Spring AMQP: `AnonymousQueue` và connection sở hữu

Trong Spring AMQP, `AnonymousQueue` là lựa chọn thông dụng cho queue tạm dành riêng cho một instance. Spring tạo tên duy nhất như `spring.gen-...`, và queue mặc định **non-durable, exclusive, auto-delete**.

Ví dụ cấu hình:

```java
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TemporaryQueueConfiguration {

    @Bean
    FanoutExchange broadcastExchange() {
        return new FanoutExchange("lab.broadcast", true, false);
    }

    @Bean
    AnonymousQueue instanceQueue() {
        return new AnonymousQueue();
    }

    @Bean
    Binding instanceBinding(
            AnonymousQueue instanceQueue,
            FanoutExchange broadcastExchange) {
        return BindingBuilder.bind(instanceQueue)
                .to(broadcastExchange);
    }
}
```

Consumer có thể nhận theo tên queue của bean:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TemporaryConsumer {
    @RabbitListener(queues = "#{instanceQueue.name}")
    public void receive(String payload) {
        System.out.println("Received: " + payload);
    }
}
```

Với Spring Boot có `spring-boot-starter-amqp`, một `RabbitAdmin` thích hợp sẽ khai báo exchange, queue và binding khi connection được thiết lập, theo cấu hình auto-declaration. Listener container sử dụng connection để nhận message từ queue của instance.

### Vì sao Spring dùng tên tự sinh nhưng không hẳn là tên broker sinh?

Có hai phương án cần phân biệt:

| Phương án | Ai tạo tên queue? | Đặc điểm khi reconnect |
| --- | --- | --- |
| Java client `queueDeclare("", ...)` | **RabbitMQ broker** | Có thể nhận một tên `amq.gen-...` mới sau recovery |
| Spring `new AnonymousQueue()` | **Spring AMQP**, thường tên `spring.gen-...` | Framework giữ tên gắn với bean và khai báo lại khi phục hồi |

Spring thường khuyến nghị `AnonymousQueue` vì tên đã có từ lúc khởi tạo bean, giúp wiring các listener/binding dễ hơn và khai báo lại phù hợp khi connection được phục hồi. Dù có cùng tên bean, queue mới sau reconnect **không chứa những message đã mất khi queue cũ bị xóa**.

### Tại sao shared connection quan trọng?

Một `AnonymousQueue` exclusive được khai báo bởi connection X. Listener muốn consume phải dùng **connection X** đó; nếu ứng dụng dùng nhiều `ConnectionFactory` hoặc cấu hình tách connection cho admin và listener, có thể gặp `RESOURCE_LOCKED`.

Trong Spring AMQP, `CachingConnectionFactory` chế độ channel cache thông dụng cho phép nhiều channel dùng chung một connection. Hãy kiểm tra cấu hình thực tế, đặc biệt khi bật connection cache mode riêng, publisher connection tách biệt hoặc có nhiều listener containers. Nếu cần queue chung cho nhiều instance hoặc nhiều connection, **đừng đánh dấu queue exclusive**.

### Khi Spring tự khai báo lại

Sau khi mất connection, `RabbitAdmin` có thể tái tạo queue/binding từ bean khi connection được khôi phục. Việc queue xuất hiện trở lại **không chứng minh queue cũ vẫn sống**. Nó có thể là một thực thể mới với cùng tên do Spring đặt, trống dữ liệu và có ownership mới.

Java client cũng có **automatic connection/topology recovery**; việc phục hồi consumer và server-named queue phụ thuộc phiên bản và cấu hình. Tránh triển khai **hai cơ chế recovery trùng nhau** khiến cùng consumer/binding được tái khai báo cạnh tranh.

## 10. Khi nào nên và không nên dùng exclusive queue?

| Nhu cầu | Nên dùng exclusive queue? | Lý do |
| --- | --- | --- |
| Reply queue tạm của một requester RPC | **Có**, nếu chấp nhận mất reply khi disconnect | Tự dọn theo connection, không tranh quyền consume |
| Inbox tạm của một client đang online | **Có** | Dữ liệu chỉ có ý nghĩa khi phiên còn sống |
| Subscriber theo từng instance muốn queue riêng | **Có thể**, nếu chấp nhận lifecycle tạm | Mỗi instance có queue tên riêng, bind vào exchange chung |
| Queue công việc dùng chung giữa nhiều worker | **Không** | Các worker thường có connection khác nhau cần consume cùng queue |
| Đơn hàng/thanh toán chưa xử lý phải tồn tại sau restart | **Không** | Cần durable, non-exclusive queue và cơ chế độ tin cậy |
| Queue dự kiến xử lý bằng quorum queue | **Không** | Exclusive queue gắn với một connection/node, RabbitMQ dùng classic queue cho loại này |
| Queue cố định được nhiều service dùng lâu dài | **Không** | Ownership gây `RESOURCE_LOCKED` và race khi reconnect |
| Lưu kết quả cần truy vấn sau requester mất mạng | **Không** | Queue bị xóa cùng connection, dữ liệu không lưu lâu dài |

### So sánh thiết kế

```mermaid
flowchart TD
    A{"Message/queue có cần tồn tại<br/>sau khi client disconnect?"}
    A -->|"Có"| B["Durable, non-exclusive queue<br/>và message persistence"]
    A -->|"Không"| C{"Có phải dữ liệu riêng<br/>cho một connection?"}
    C -->|"Có"| D["Exclusive temporary queue<br/>tên tự sinh"]
    C -->|"Không"| E["Non-exclusive queue;<br/>chọn TTL/auto-delete<br/>theo vòng đời consumer"]
    B --> F["Publisher confirms,<br/>consumer acks,<br/>idempotency và monitoring"]
```

Với nghiệp vụ Order Service → Billing Service, queue `billing.orders.q` thường phải sống lâu và được nhiều replica Billing Service xử lý, nên **durable, non-exclusive** phù hợp hơn. Với response tạm cho một request RPC, một exclusive queue riêng theo requester có thể phù hợp.

## 11. Lỗi thường gặp, chẩn đoán và khôi phục

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `RESOURCE_LOCKED (405)` khi consume/passive-declare | Connection khác đang sở hữu exclusive queue | Xem connection khai báo; dùng đúng connection hoặc tạo queue riêng |
| Lỗi `RESOURCE_LOCKED` khi reconnect vào queue tên cố định | Queue của connection cũ chưa được broker dọn xong | Dùng server-generated/unique name, recovery có delay và retry thích hợp |
| `NOT_FOUND (404)` sau disconnect | Owner connection đã mất và queue bị xóa | Khai báo queue mới, cập nhật binding/consumer/replyTo |
| Queue vẫn tồn tại sau khi đóng channel tạo queue | Connection sở hữu vẫn mở | Đây là hành vi đúng; đóng connection để chứng minh vòng đời |
| Queue biến mất sau khi consumer cuối cancel | `autoDelete=true` và queue từng có consumer | Nếu muốn queue sống tới lúc connection mất, dùng `autoDelete=false` |
| Publish response không có consumer nào nhận | Requester mất connection, reply queue đã bị xóa, hoặc routing sai | Kiểm tra return/confirm, timeout, late reply; không retry vô hạn |
| Hai service muốn consume cùng queue nhưng service B lỗi | Queue exclusive thuộc connection A | Đổi sang non-exclusive shared queue nếu cần competing consumers |
| Có queue mới sau reconnect nhưng message cũ mất | Queue tạm đã bị xóa, framework khai báo lại | Không dùng exclusive queue làm storage bền; dùng queue durable |
| Cấu hình `exclusive=true` với `durable=true` | Các yêu cầu vòng đời mâu thuẫn | Dùng non-durable exclusive hoặc durable non-exclusive |
| Tên queue server-generated bị thay sau recovery | Queue cũ mất; broker cấp tên mới | Dùng name được trả về mỗi lần, khôi phục binding/consumer |
| Spring listener gặp `RESOURCE_LOCKED` | Admin và listener dùng hai connection khác nhau | Kiểm tra CachingConnectionFactory, admin/listener connection ownership |
| Dùng exclusive queue để “bảo mật” đường gửi | Exclusive kiểm soát queue operations, không thay vhost ACL | Kiểm tra quyền publish, vhost, TLS và auth |
| Cố dùng exclusive quorum queue | RabbitMQ không hỗ trợ mô hình đó | Chọn quorum queue non-exclusive cho dữ liệu cần nhân bản |

### Theo dõi trạng thái trong RabbitMQ

Quản trị viên có thể dùng:

```bash
rabbitmqctl list_queues -p / name durable auto_delete exclusive consumers messages_ready
rabbitmqctl list_connections name user vhost channels state
```

Trong Docker Compose với service `rabbitmq`, thêm tiền tố `docker compose exec rabbitmq` trước các lệnh `rabbitmqctl`.

Trong Management UI, chọn **Queues and Streams** để xem tên queue, loại queue, các cờ, số consumer và message. Khi thực hiện lab, quan sát queue do broker tạo **xuất hiện lúc owner connection đang mở** và **biến mất sau khi owner đóng**.

Từng phiên bản RabbitMQ có thể hiển thị tập trường khác nhau trên CLI; nếu lệnh `list_queues` báo cột không hỗ trợ, xem help của lệnh và giao diện Management phù hợp. Khi điều tra lỗi `RESOURCE_LOCKED`, log broker và exception trên channel cho biết chính xác lúc truy cập bị từ chối.

### Phân biệt các lỗi AMQP

- **`RESOURCE_LOCKED (405)`**: queue tồn tại nhưng bị connection khác sở hữu độc quyền.
- **`NOT_FOUND (404)`**: queue đã biến mất hoặc chưa được tạo trong vhost hiện tại.
- **`PRECONDITION_FAILED (406)`**: khai báo lại queue đã có nhưng các thuộc tính (ví dụ exclusive, durable, auto-delete) không tương thích.

Cả ba thường là **channel-level exceptions**. Sau lỗi, không tiếp tục dùng channel đã bị đóng; cần kiểm tra nguyên nhân trước khi tạo channel mới và thực hiện lại thao tác.

## 12. Kết nối với cơ chế độ tin cậy và vận hành

Exclusive queue mang lại vòng đời tự dọn gọn gàng, nhưng có những giới hạn cố ý:

**Publisher confirms:** B cho biết broker đã chấp nhận publish theo ngữ nghĩa confirm, nhưng không chứng minh requester A vẫn đang kết nối hay đã đọc response. Nếu queue tạm biến mất, cần kiểm tra unroutable returns và tình trạng nghiệp vụ.

**Consumer acknowledgements:** A có thể ack sau khi đọc; ack không cứu được message nếu connection A mất và exclusive queue bị xóa. Dữ liệu cần xử lý bền vững phải nằm trên queue khác.

**Retry và dead-letter:** Không dùng exclusive reply queue làm kho retry/DLQ cần phục hồi. Chọn durable, non-exclusive queues có policy phù hợp; tránh requeue vô hạn khi requester đã biến mất.

**Quorum queue và vận hành cụm:** Exclusive queue là classic queue, nằm trên node mà client khai báo kết nối tới. Nó không cung cấp nhân bản quorum hoặc high availability cho message của phiên. Khi node/connection mất, queue có thể bị xóa và reply không còn.

**Giới hạn tải:** Mỗi client tạo queue riêng có thể làm tổng số queue, binding và consumer trên broker tăng nhanh. Đo queue churn, số connection/channels, RAM, CPU, file descriptors, queue count và tốc độ declaration/deletion. Cân nhắc Direct Reply-to hoặc pooling phù hợp nếu có hàng nghìn requester RPC đồng thời.

**Bảo mật:** Exclusive ownership không xác thực message hoặc cấp phép publish. Vhost, TLS, configure/read/write permissions, quản lý mật khẩu và kiểm tra ngữ cảnh ứng dụng vẫn phải áp dụng.

## 13. Bài tập kiểm tra hiểu biết

**Câu 1.** Connection A mở channel 1 để khai báo `exclusive=true`. Sau đó đóng channel 1 nhưng vẫn giữ A. Channel 2 của A có được `basicGet` queue đó không?

**Đáp án:** Có. Exclusive gắn với **connection A**, không gắn với channel 1.

**Câu 2.** Connection B đăng nhập cùng user và vhost, gọi `basicConsume` trên queue do A khai báo exclusive. Điều gì xảy ra?

**Đáp án:** B bị từ chối bằng channel-level exception `RESOURCE_LOCKED (405)`. Cùng user/vhost không làm B trở thành owner.

**Câu 3.** B không được consume exclusive queue của A. B có thể publish response qua default exchange với routing key bằng tên queue đó không?

**Đáp án:** Có thể, miễn queue còn tồn tại, routing hợp lệ và B có quyền publish. Publish qua exchange khác với thao tác trực tiếp lên queue.

**Câu 4.** Queue có `exclusive=true, autoDelete=false`, chưa có consumer. Owner connection đóng. Queue còn không?

**Đáp án:** Không. `exclusive` yêu cầu xóa khi owner connection đóng, độc lập với `autoDelete`.

**Câu 5.** Queue có `exclusive=true, autoDelete=true`. Consumer cuối cùng đã từng nhận message rồi bị cancel, nhưng owner connection vẫn mở. Queue có thể biến mất không?

**Đáp án:** Có. Điều kiện `autoDelete` đã được kích hoạt: queue từng có consumer và consumer cuối cùng rời đi.

**Câu 6.** Tại sao nên tránh tên tĩnh như `rpc.response.q` cho exclusive reply queue?

**Đáp án:** Hai requester có thể tranh cùng tên; khi reconnect nhanh, broker chưa kịp dọn queue do connection cũ sở hữu, gây `RESOURCE_LOCKED`. Tên tự sinh giảm nguy cơ va chạm.

**Câu 7.** Requester RPC mất connection sau khi responder đã xử lý request thành công. Có thể trông chờ response chưa đọc nằm lại trong exclusive queue để đọc khi kết nối lại không?

**Đáp án:** Không. Exclusive queue bị xóa cùng connection. Cần cơ chế trạng thái/kết quả bền vững hoặc mô hình khôi phục nghiệp vụ nếu yêu cầu.

**Câu 8.** Một queue phục vụ năm instance consumer, mỗi instance có connection riêng, cần giữ công việc qua broker restart. Có nên đặt `exclusive=true` không?

**Đáp án:** Không. Chọn **durable, non-exclusive queue**; các consumer khác connection có thể cùng subscribe, dùng manual ack và idempotency để xử lý tin cậy.

## 14. Ghi nhớ

- **Exclusive queue thuộc về connection khai báo**, không thuộc riêng channel hay consumer.
- **Channel khác cùng connection** có thể dùng queue; **connection khác** bị hạn chế consume/quản lý và thường nhận `RESOURCE_LOCKED`.
- **Publisher từ connection khác có thể gửi message qua exchange** nếu route và quyền cho phép.
- **Connection sở hữu đóng/mất → queue bị xóa**, dù `autoDelete=false`. **Đóng channel** chưa chắc xóa queue.
- **Auto-delete** dựa vào consumer cuối cùng sau khi queue đã từng có consumer; **durable** có ý nghĩa cho queue sống lâu, không dành cho exclusive queue.
- **Dùng tên queue tự sinh** và chuẩn bị recovery, tránh race với tên cố định khi reconnect.
- **Exclusive queue phù hợp dữ liệu tạm của một phiên client** (như reply queue RPC), không phù hợp queue công việc bền vững hay quorum queue.

Hiểu rõ connection ownership giúp thiết kế luồng **publisher → exchange → queue → consumer** an toàn hơn, nhất là khi kết hợp publisher confirms, consumer acknowledgements, retry/dead-letter, quản lý tải và phục hồi cụm.

### Tài liệu tham khảo

- [RabbitMQ — Queues: Exclusive (Client Connection-Specific) Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — RPC Tutorial with Java](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [RabbitMQ — Direct Reply-to](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — Configuring the Broker and AnonymousQueue](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Recovering from Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
