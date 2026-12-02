# Phục hồi consumer với queue do broker sinh tên

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Khai báo **server-named queue** trong RabbitMQ Java Client và phân biệt **tên queue**, **consumer tag** với **routing key**.
2. Giải thích vòng đời của queue `exclusive`, `auto-delete` khi connection bị ngắt và kết nối trở lại.
3. Hiểu chuỗi **automatic connection recovery → topology recovery → consumer recovery** và cách Java Client xử lý tên queue mới.
4. Viết consumer Java có thể phục hồi sau lỗi mạng mà không tạo trùng queue/consumer trong callback.
5. Nhận biết giới hạn của phục hồi tự động, lựa chọn queue bền vững cho nghiệp vụ cần giữ message và kiểm thử failover đúng cách.

Trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, kiến thức exchange, queue, binding, routing và consumer acknowledgement giúp xây dựng luồng nhắn tin bất đồng bộ bằng Java/Spring AMQP. Bài này giải quyết một tình huống đặc thù của **RabbitMQ Java Client**: consumer đăng ký vào **queue được broker tự sinh tên**, rồi connection bị mất. Sau phục hồi, queue mới có thể mang tên khác nhưng subscription vẫn phải nhận được message qua binding tương ứng.

## 1. Server-named queue là gì?

Thay vì yêu cầu RabbitMQ khai báo một tên cố định như `orders.audit.q`, ứng dụng truyền **chuỗi rỗng** khi tạo queue. Broker sẽ sinh tên duy nhất (ví dụ `amq.gen-...`) và trả lại trong `queue.declare-ok`:

~~~java
// Viết ngắn: RabbitMQ Java Client tạo queue non-durable, exclusive, auto-delete.
String queueName = channel.queueDeclare().getQueue();
System.out.println("Tên do broker sinh: " + queueName);
~~~

Cách viết dài tương đương về ý nghĩa:

~~~java
String queueName = channel.queueDeclare(
    "",     // yêu cầu broker cấp tên
    false,  // durable
    true,   // exclusive
    true,   // autoDelete
    null    // arguments
).getQueue();
~~~

Nếu chỉ muốn broker sinh tên nhưng tự chọn thuộc tính khác, cũng truyền `""` vào đối số tên và cấu hình các đối số còn lại. Tuy nhiên với **temporary queue riêng cho một consumer instance**, cấu hình không bền vững, exclusive và auto-delete là cách dùng điển hình.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Queue name | Định danh tài nguyên lưu message, broker cấp khi khai báo tên rỗng | `amq.gen-X7...` |
| Exchange name | Định danh điểm nhận publish và thực hiện routing, thường ổn định | `events.fanout` |
| Routing key | Khóa để exchange quyết định chuyển message vào queue; với fanout có thể là `""` | `orders.created` |
| Consumer tag | Định danh subscription trên channel, dùng khi `basicCancel`; **không phải** queue name | `amq.ctag-...` |

Queue do broker sinh tên có thể được sử dụng để nhận cập nhật tạm thời cho một phiên ứng dụng, subscription fanout riêng theo instance hoặc queue phản hồi trong RPC. Tên kiểu này thường **chỉ có ý nghĩa trong vòng đời connection hiện tại**; không lưu thành cấu hình cố định cho ứng dụng khác.

### Vòng đời của queue tạm

Với `exclusive=true`, chỉ connection khai báo được sử dụng queue đó. Khi connection đóng hoặc broker xác định connection đã mất, queue sẽ bị xóa. `autoDelete=true` cũng yêu cầu queue đã có consumer được xóa sau khi consumer cuối cùng hủy đăng ký/biến mất. **Auto-delete chỉ phát huy khi queue từng có consumer**; queue chưa có consumer không bị xóa đơn giản vì chưa từng được subscribe.

Một queue exclusive là **classic queue** gắn với connection; không sử dụng kiểu quorum hoặc stream cho queue exclusive. Với tác vụ cần lưu message dài hạn và nhiều consumer chia sẻ, cần thiết kế queue có **tên ổn định, durable, không exclusive** phù hợp với loại queue chọn.

### Tại sao nên để broker cấp tên?

Giả sử ứng dụng định nghĩa queue exclusive cố định `audit-instance-1`. Sau mất mạng, broker cũ có thể **chưa kịp xóa** queue trong khi kết nối mới đã khai báo lại cùng tên. Hai thao tác tạo/xóa tranh chấp; kết nối mới có thể gặp `RESOURCE_LOCKED` hoặc queue bị xóa ngay sau khi được khai báo.

Nếu dùng server-named queue, mỗi connection mới nhận tên khác: `amq.gen-old` bị dọn dẹp độc lập với `amq.gen-new`. Điều này tránh tranh chấp **tên tài nguyên** khi khôi phục queue tạm.

## 2. Điều gì xảy ra khi consumer mất kết nối?

Giả sử instance Java đã tạo queue `amq.gen-OLD`, bind vào exchange `events.fanout` và đăng ký một consumer:

~~~mermaid
sequenceDiagram
    participant App as Java Client
    participant Broker as RabbitMQ
    App->>Broker: queue.declare(name="")
    Broker-->>App: queue.declare-ok(name=amq.gen-OLD)
    App->>Broker: queue.bind(amq.gen-OLD, events.fanout)
    App->>Broker: basic.consume(amq.gen-OLD)
    Broker-->>App: Deliver events
    Note over App,Broker: TCP connection bị gián đoạn
    Broker-->>Broker: Xóa queue exclusive cũ khi phát hiện connection mất
    App->>Broker: Kết nối lại, mở lại channel
    App->>Broker: Topology recovery: queue.declare(name="")
    Broker-->>App: queue.declare-ok(name=amq.gen-NEW)
    App->>Broker: Tự khôi phục binding đến amq.gen-NEW
    App->>Broker: Tự khôi phục consumer trên amq.gen-NEW
    Broker-->>App: Deliver events mới
~~~

Các bước được Java Client thực hiện **khi đã bật automatic recovery và topology recovery**:

1. Phát hiện lỗi I/O, socket read timeout hoặc missed heartbeat của **connection đang hoạt động**.
2. Đợi khoảng recovery (mặc định thường 5 giây), thử kết nối lại; có thể thử tiếp nếu broker chưa sẵn sàng.
3. Khôi phục channel và các thiết lập trên channel như `basic.qos`, confirm mode hoặc transaction mode nếu có.
4. Khôi phục topology theo thứ tự: **exchanges → queues → bindings → consumers**.
5. Với queue vốn khai báo bằng tên rỗng, broker cấp tên mới. Java Client cập nhật **cache topology nội bộ**, chuyển binding và consumer đã ghi nhận từ tên cũ sang tên mới rồi đăng ký lại.
6. Consumer tiếp tục nhận các message được route vào queue mới.

Điểm quan trọng: **client có thể tự khôi phục subscription mà application không phải gọi lại `queueDeclare`, `queueBind` hoặc `basicConsume`** trong callback recovery. Java Client giữ một cache theo connection để ghi nhớ các khai báo trên connection đó.

### Những gì được khôi phục và không được khôi phục

| Thành phần | Sau kết nối lại |
| --- | --- |
| TCP connection và channel | Java Client cố gắng tạo kết nối và channel hoạt động thay thế; object `Connection`/`Channel` phía ứng dụng là wrapper hỗ trợ recovery. |
| Exchange đã khai báo | Có thể được khai báo lại theo bản ghi topology của client, trừ các exchange mặc định. |
| Server-named queue | Tạo mới với **tên mới** và thuộc tính đã ghi nhận. |
| Binding queue ↔ exchange | Được tạo lại để trỏ đến tên queue mới. |
| Consumer đã đăng ký | Được đăng ký lại sau khi queue và binding sẵn sàng. |
| Local Java variable `queueName` | **Không tự thay đổi**: `String` đã gán vẫn chứa tên từ lần khai báo đầu. |
| Message nằm trong queue exclusive cũ | **Không được chuyển** sang queue mới; các message chưa xử lý trên queue cũ có thể mất khi queue cũ bị xóa. |
| In-flight consumer delivery | Có thể bị gián đoạn, ack không đến được broker hoặc được gửi trùng khi hồi phục; nghiệp vụ phải xử lý trường hợp này. |

**Không được nhầm phục hồi topology với phục hồi dữ liệu.** Queue tạm là nơi chứa dữ liệu của một phiên. Khi phiên đó mất, việc tự tạo queue mới **không đảm bảo** ứng dụng đọc lại các sự kiện phát trong khoảng downtime.

## 3. Ví dụ Java hoàn chỉnh: consumer tự khôi phục

### 3.1. Chuẩn bị

Cần RabbitMQ chạy qua AMQP 0-9-1 ở `localhost:5672`, JDK 17+ và thư viện Java Client:

~~~xml
<!-- Ví dụ dependency Maven, kiểm tra phiên bản tương thích với broker/JDK. -->
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.28.0</version>
</dependency>
~~~

Ví dụ dùng exchange fanout có tên ổn định `events.recovery.demo`. Ứng dụng publisher chỉ cần biết exchange này; mỗi instance consumer sẽ nhận một queue riêng do broker cấp tên. Để quan sát dễ dàng, dùng vhost lab và tài khoản có quyền `configure`, `read`, `write`. Tài khoản mặc định `guest` chỉ phù hợp cho kết nối local phục vụ thực hành.

### 3.2. Consumer Java

Tạo lớp `ServerNamedQueueConsumer.java`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DefaultConsumer;
import com.rabbitmq.client.Envelope;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

public class ServerNamedQueueConsumer {
    private static final String EXCHANGE = "events.recovery.demo";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        // Các cài đặt này cũng được bật mặc định ở Java Client hiện đại.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);
        factory.setRequestedHeartbeat(15);

        // Giữ connection và channel mở trong suốt vòng đời consumer.
        try (Connection connection =
                 factory.newConnection("server-named-queue-consumer");
             Channel channel = connection.createChannel()) {

            // Callback chỉ theo dõi trạng thái, không tự khai báo lại topology.
            ((Recoverable) connection).addRecoveryListener(
                new RecoveryListener() {
                    @Override
                    public void handleRecoveryStarted(Recoverable recoverable) {
                        System.out.println("Bắt đầu khôi phục connection...");
                    }

                    @Override
                    public void handleRecovery(Recoverable recoverable) {
                        System.out.println(
                            "Đã khôi phục kết nối và thực hiện topology recovery");
                    }
                }
            );

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.FANOUT, true
            );

            // queueDeclare() không đối số: name do broker sinh,
            // durable=false, exclusive=true, autoDelete=true.
            String firstQueueName = channel.queueDeclare().getQueue();
            channel.queueBind(firstQueueName, EXCHANGE, "");
            channel.basicQos(20);

            System.out.println(
                "Tên queue lúc khởi tạo = " + firstQueueName
            );

            AtomicReference<String> activeConsumerTag =
                new AtomicReference<>();

            DefaultConsumer consumer = new DefaultConsumer(channel) {
                @Override
                public void handleConsumeOk(String consumerTag) {
                    // Có thể được gọi lại khi consumer được đăng ký lại.
                    activeConsumerTag.set(consumerTag);
                    System.out.println(
                        "Consumer đang hoạt động: " + consumerTag
                    );
                }

                @Override
                public void handleDelivery(
                        String consumerTag,
                        Envelope envelope,
                        AMQP.BasicProperties properties,
                        byte[] body) throws IOException {

                    String event = new String(
                        body, StandardCharsets.UTF_8
                    );

                    // Demo: in sự kiện là thao tác xử lý nghiệp vụ.
                    System.out.println("Received: " + event);
                    // Ack sau khi xử lý thành công.
                    getChannel().basicAck(
                        envelope.getDeliveryTag(), false
                    );
                }

                @Override
                public void handleCancel(String consumerTag) {
                    System.err.println(
                        "Broker đã hủy consumer: " + consumerTag
                    );
                }

                @Override
                public void handleShutdownSignal(
                        String consumerTag, ShutdownSignalException signal) {
                    System.err.println(
                        "Consumer bị gián đoạn: " + signal.getMessage()
                    );
                }
            };

            channel.basicConsume(
                firstQueueName,
                false, // autoAck=false; manual acknowledgement
                consumer
            );

            System.out.println(
                "Consumer sẵn sàng. Nhấn ENTER để thoát."
            );
            System.in.read();
        }
    }
}
~~~

**Điểm cần chú ý:**

- `channel.queueDeclare()` gọi phương thức không đối số, để broker tự cấp tên. Với overload có tên cố định, recovery có thể tiếp tục dùng chính tên cố định và vướng vòng đời queue temporary.
- `channel.queueBind(firstQueueName, EXCHANGE, "")` và `channel.basicConsume(firstQueueName, ...)` được ghi nhận trong cache topology để client khôi phục. Trong quá trình recovery, Java Client tự cập nhật các tham chiếu nội bộ tới tên queue mới.
- `firstQueueName` là **ảnh chụp tại thời điểm tạo queue đầu tiên**; sau recovery giá trị này không tự được ghi đè. Code chỉ dùng nó lúc khai báo binding/consumer ban đầu, không dùng về sau để gọi `queueDelete`/`queueBind` hoặc truyền cho publisher.
- `handleRecoveryStarted` và `handleRecovery` chỉ ghi log. **Không** gọi thêm `queueDeclare`/`basicConsume` trong đây; làm vậy có thể tạo nhiều subscription, race condition hoặc lỗi duplicate consumer tag.
- `handleConsumeOk` giúp quan sát **consumer tag đang có hiệu lực** qua các lần đăng ký. Consumer tag cũng có thể đổi sau recovery, vì thế không nên cố định nó vào cấu hình lâu dài.
- `basicQos(20)` và manual ack hỗ trợ giới hạn message đang xử lý. Khi kết nối mất giữa delivery và ack, vẫn có thể xảy ra giao hàng lại hoặc message chưa xử lý bị mất khi queue exclusive cũ bị xóa.
- Khi người dùng nhấn ENTER, `try-with-resources` đóng channel/connection có chủ đích; **automatic recovery không chạy** sau thao tác đóng này.

### 3.3. Publisher độc lập để kiểm thử

Tạo lớp `PublishRecoveryEvent.java` để gửi message đến **exchange ổn định**, không cần biết tên queue tạm:

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.time.Instant;

public class PublishRecoveryEvent {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            String exchange = "events.recovery.demo";
            channel.exchangeDeclare(
                exchange, BuiltinExchangeType.FANOUT, true
            );
            channel.confirmSelect();

            String event = "OrderCreated at " + Instant.now();
            channel.basicPublish(
                exchange, "",
                null,
                event.getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Published: " + event);
        }
    }
}
~~~

Chạy consumer trước, sau đó chạy publisher trong terminal khác. Console consumer sẽ xuất hiện thông điệp `Received: OrderCreated at ...`.

Đây là kịch bản **fanout tạm thời**. Nếu gửi message khi không có consumer/queue nào được bind, publisher vẫn có thể nhận confirm, nhưng sự kiện có thể **không được lưu vào queue nào**. Publisher confirm xác nhận broker đã xử lý lần publish, không khẳng định một consumer sẽ nhận được. Nếu không chấp nhận bỏ lỡ sự kiện, dùng queue bền vững hoặc cơ chế lưu/replay khác.

## 4. Kịch bản lỗi và phục hồi theo thời gian

~~~mermaid
flowchart TD
    A["Consumer mở connection"] --> B["Khai báo server-named queue<br/>amq.gen-OLD"]
    B --> C["Bind exchange và basicConsume"]
    C --> D{"Connection bị đứt?"}
    D -->|Không| E["Tiếp tục nhận message"]
    D -->|Có| F["Broker dọn queue exclusive cũ"]
    F --> G["Java Client tự reconnect và khôi phục channel"]
    G --> H["Re-declare queue tên mới<br/>amq.gen-NEW"]
    H --> I["Cập nhật binding và consumer trong topology cache"]
    I --> J["basicConsume được khôi phục"]
    J --> E
~~~

| Tình huống | Kết quả nên mong đợi |
| --- | --- |
| Connection gián đoạn tạm thời, broker vẫn hoạt động | Java Client retry, khai báo queue mới, phục hồi binding và consumer nếu topology cache còn hợp lệ. |
| Broker restart làm queue exclusive biến mất | Client khởi tạo queue tạm mới; message chưa xử lý của queue cũ không được bảo toàn. |
| Queue bị xóa thủ công trong khi connection vẫn bình thường | Broker có thể hủy consumer; **không mặc định** kích hoạt automatic connection recovery. |
| Connection không tạo được ngay lần đầu | `factory.newConnection()` ném exception; automatic recovery **không thay** retry startup của ứng dụng. |
| Ứng dụng gọi `connection.close()`/`channel.close()` | Đóng có chủ đích; không có automatic recovery cho connection đã đóng. |
| Thao tác queue/consumer sai làm broker đóng channel | Lỗi channel như `NOT_FOUND` hoặc `PRECONDITION_FAILED` không tự kích hoạt connection recovery. |
| TCP sống nhưng route dữ liệu bị gián đoạn ngắn | Recovery chỉ bắt đầu khi client **phát hiện** lỗi I/O/heartbeat/timeout; có khoảng trống trước đó. |

### Lỗi do tên queue cũ

Một lỗi phổ biến là lưu tên ban đầu và dùng nó sau khi connection được khôi phục:

~~~java
String initialName = channel.queueDeclare().getQueue();
channel.queueBind(initialName, "events.recovery.demo", "");
channel.basicConsume(initialName, false, consumer);

// Sau khi mất connection và recovery, queue mới có thể đổi tên.
// KHÔNG giả định initialName vẫn trỏ đến queue hiện tại:
// channel.queueDelete(initialName);
// channel.basicConsume(initialName, false, consumer);
~~~

Gọi các thao tác với `initialName` sau khi queue đó đã bị xóa có thể gây `NOT_FOUND`; tệ hơn, việc tự tạo thêm consumer vào callback recovery có thể dẫn tới trùng subscription hoặc protocol exception.

**Cách thiết kế phù hợp:** những bên publish gửi đến **exchange/routing key ổn định**; consumer để Java Client quản lý tên queue tạm trong topology cache. Nếu ứng dụng cần dùng tên queue như một **địa chỉ công khai** (ví dụ property `replyTo` trong RPC), phải có chiến lược cập nhật địa chỉ sau recovery. Không cho rằng Java biến `String initialName` sẽ tự đồng bộ với tên queue mới.

### Nếu thực sự cần biết tên queue sau recovery thì sao?

API phục hồi topology công khai của Java Client được thiết kế để khôi phục **subscription đã đăng ký**, không cung cấp cho ứng dụng một biến `String` tự thay đổi. Một số lớp trong package `com.rabbitmq.client.impl.recovery` có listener cho tên queue mới nhưng được đánh dấu **không thuộc public API**, nên không thích hợp làm nền tảng logic nghiệp vụ ổn định.

Các lựa chọn tốt hơn:

1. **Không cần tên mới:** publish đến exchange ổn định và để client phục hồi binding/consumer; đây là lựa chọn của ví dụ trên.
2. **Cần destination ổn định:** dùng named durable queue (không exclusive) cho consumer dùng chung hoặc yêu cầu đảm bảo dữ liệu.
3. **Cần reply queue tạm cho RPC:** dùng `amq.rabbitmq.reply-to` (RabbitMQ Direct Reply-to) khi phù hợp hoặc triển khai vòng đời request/reply có thể tái thiết lập và cấp lại `replyTo` sau reconnect; không phát tiếp `replyTo` cũ.
4. **Cần quản lý cụ thể tên tạm:** thiết kế lại vòng đời theo application-managed topology và lựa chọn rõ trách nhiệm recovery, tránh đồng thời bật automatic topology recovery cho cùng tài nguyên.

## 5. Các giới hạn của automatic recovery

### 5.1. Automatic recovery không phải là khôi phục mọi lỗi

Java Client 4.0 trở lên bật automatic connection recovery mặc định, kèm topology recovery. Mất connection bất ngờ (lỗi I/O/heartbeat) sẽ kích hoạt nỗ lực khôi phục. Nhưng:

- **Không** tự retry lần tạo connection đầu tiên thất bại. Cần retry/backoff ở điểm khởi động service.
- **Không** tái mở channel do ứng dụng đã đóng, hoặc channel bị broker đóng vì lỗi ngữ nghĩa AMQP.
- **Không** giữ message thuộc queue exclusive đã bị xóa.
- **Không** tạo lại tài nguyên từng bị ứng dụng xóa/cancel hợp lệ: cache topology được cập nhật theo các thao tác của client; thao tác trên connection khác hoặc TTL queue có thể khiến cache khó phản ánh đúng trạng thái thực.
- **Không** tự xử lý xong các việc nghiệp vụ đang chạy trong callback; phải có cách kiểm soát idempotency và trạng thái bên ngoài callback nếu cần.

### 5.2. Recovery khi đã dùng manual acknowledgement

AMQP delivery tag có phạm vi **một channel**. Sau reconnect, broker cấp delivery tag mới. Java Client có cơ chế ánh xạ/loại bỏ các ACK cũ để giảm lỗi do stale delivery tag, nhưng điều đó **không bảo đảm exactly-once**.

Ví dụ, consumer đã lưu dữ liệu vào database nhưng mất mạng trước khi broker nhận `basicAck`. Với **durable queue**, một message có thể được giao lại, nên handler cần idempotent (chẳng hạn unique key trên `eventId`). Với **exclusive temporary queue**, queue cũ thường bị xóa khi connection mất, nên message chưa ACK có thể mất thay vì redeliver trên queue mới.

Không sử dụng chính queue tạm làm kho lưu sự kiện bắt buộc phải xử lý. Đó là lựa chọn về **mô hình dữ liệu**, không phải vấn đề có thể giải quyết chỉ bằng tăng network recovery interval.

### 5.3. Không tự khôi phục thủ công một lần nữa

Không viết kiểu sau trong `RecoveryListener` khi topology recovery đang bật:

~~~java
@Override
public void handleRecovery(Recoverable source) {
    // SAI cho consumer được Java Client quản lý:
    // channel.queueDeclare();
    // channel.queueBind(...);
    // channel.basicConsume(...);
}
~~~

Các thao tác này có thể cạnh tranh với cache topology đang phục hồi, tạo duplicate consumer/binding hoặc consumer tag trùng. Recovery listener thích hợp để ghi log, đo thời gian downtime và phát tín hiệu trạng thái đến monitoring; không nên tái khai báo những tài nguyên mà Java Client đã quản lý.

Giữ **channel đã khai báo topology** mở suốt vòng đời ứng dụng. Nếu khai báo queue/binding trên một channel rồi đóng nó để “dọn tài nguyên”, Java Client sẽ không thể khôi phục topology gắn với channel đã đóng ở lần recovery sau.

### 5.4. Kiểm soát retry, timeout và shutdown

- Cấu hình `factory.setNetworkRecoveryInterval(5_000)` hoặc `RecoveryDelayHandler` khi có yêu cầu backoff; không đặt chu kỳ retry quá ngắn khiến broker vừa restart bị tạo áp lực.
- Theo dõi `RecoveryListener`, lỗi topology recovery và `ExceptionHandler` thay vì chỉ kiểm tra `connection.isOpen()` ở một thời điểm.
- Đặt heartbeat phù hợp môi trường mạng và timeout; phát hiện lỗi mạng có độ trễ, không đảm bảo xử lý tức thì.
- Khi service dừng bình thường, đóng channel/connection, để queue exclusive được xóa. Đừng tiếp tục retry sau khi operator chủ động dừng ứng dụng.
- Với cluster, cung cấp nhiều broker endpoint hoặc một load balancer phù hợp để connection có thể kết nối lại node còn hoạt động.

## 6. Chọn mô hình queue phù hợp

| Nhu cầu | Queue khuyến nghị | Điều gì xảy ra khi consumer mất connection? |
| --- | --- | --- |
| Mỗi instance muốn nhận broadcast **chỉ trong lúc online** | Server-named, non-durable, exclusive, auto-delete | Tạo queue mới và đăng ký lại; chấp nhận bỏ lỡ sự kiện trong downtime. |
| Xử lý đơn hàng / thanh toán bắt buộc lưu message | Named durable quorum queue (hoặc loại bền vững phù hợp) | Queue tồn tại độc lập với một consumer instance; message chưa ack có thể giao lại. |
| Nhiều worker cạnh tranh nhận việc | Named durable queue không exclusive | Các worker cùng consume một queue, chia tải theo khả năng xử lý. |
| RPC reply ngắn hạn, chịu được at-most-once reply | Direct Reply-to hoặc reply queue tạm có quy trình tái thiết lập | Request đang chờ có thể timeout; cần correlation ID và timeout hợp lý. |
| Cần replay toàn bộ sự kiện lịch sử | RabbitMQ Stream và offset/retention phù hợp | Consumer đọc lại theo vị trí; khác cơ chế queue temporary. |

**Không nhầm `queueDeclare()` không đối số với một API tạo queue durable.** Overload này dùng mặc định non-durable, exclusive, auto-delete. Ngay cả khi client tự phục hồi subscription, dữ liệu đi qua queue tạm vẫn không có bảo đảm lưu giữ như quorum queue hoặc stream.

## 7. Bài thực hành: mô phỏng mất kết nối

Thực hiện trên RabbitMQ local hoặc cluster **test**, không làm gián đoạn broker production.

1. Chạy `ServerNamedQueueConsumer` và ghi lại giá trị `Tên queue lúc khởi tạo`. Chạy `PublishRecoveryEvent` vài lần; quan sát callback `Received`.
2. Trong RabbitMQ Management UI, lọc queue có tên `amq.gen-...` và kiểm tra thuộc tính `exclusive`, `auto-delete`, số consumer và binding từ `events.recovery.demo`.
3. Tạo gián đoạn kết nối trong lab (ví dụ restart RabbitMQ test hoặc tạm chặn kết nối TCP); **giữ tiến trình consumer Java đang chạy**. Chờ broker/client phát hiện disconnect và ứng dụng in thông điệp từ `RecoveryListener`.
4. Khôi phục broker/mạng. Kiểm tra client kết nối lại, topology được tạo lại; trong Management UI tìm **queue mới**, không mặc định là tên cũ. Kiểm tra consumer mới và binding tới exchange.
5. Chạy `PublishRecoveryEvent` lần nữa; xác minh consumer cũ trong cùng process Java tiếp tục in `Received` mà không có lệnh tự gọi lại `basicConsume` ở application.
6. Gửi thử sự kiện trong lúc consumer offline. Sau khi consumer khôi phục, so sánh event nhận được; giải thích tại sao queue temporary không giữ dữ liệu của khoảng downtime.
7. Tắt consumer bằng ENTER. Xác nhận queue exclusive của instance đó biến mất; không có lần auto recovery nào được khởi chạy.

Có thể quan sát bằng RabbitMQ CLI trên môi trường test:

~~~bash
# Liệt kê tên, số consumer và trạng thái queue
rabbitmqctl list_queues -p / name consumers exclusive auto_delete
~~~

**Tiêu chí hoàn thành:** bạn mô tả được vì sao queue mới đổi tên, giải thích bước Java Client cập nhật bindings/consumers trong cache, viết được consumer không đăng ký trùng lúc recovery, và chọn được queue durable nếu nghiệp vụ phải xử lý mọi message.

## 8. Chẩn đoán sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Sau restart, `queueName` trong log app vẫn là tên cũ | App giữ `String` lấy từ lần khai báo đầu | Hiểu đó là biến local cố định; publish qua exchange ổn định, không dùng biến cũ để gọi thêm thao tác queue. |
| Client reconnect nhưng consumer không nhận message | Topology recovery tắt, channel khai báo queue đã đóng, binding chưa được phục hồi | Kiểm tra hai cờ recovery, lifecycle channel, callback/`ExceptionHandler` và Management UI. |
| Consumer được tạo hai lần hoặc connection lặp recovery | Application tự đăng ký `basicConsume` trong recovery listener, hoặc dùng trùng consumer tag | Để Java Client khôi phục consumer từ cache; không đăng ký bổ sung. |
| Lỗi `RESOURCE_LOCKED` | Queue exclusive có tên cố định còn do connection trước giữ | Chuyển sang server-named queue cho subscription tạm, đợi broker cleanup. |
| Lỗi `NOT_FOUND` trên queue | Dùng tên `amq.gen-OLD` sau khi queue cũ bị xóa, hoặc queue bị xóa ngoài connection | Tránh cache tên queue như ID bền vững; theo dõi server cancellation và topology recovery. |
| Queue tạm bị mất message trong downtime | Queue exclusive cũ bị xóa cùng connection | Dùng named durable queue hoặc RabbitMQ Stream nếu cần bảo toàn/replay. |
| Không tự reconnect khi startup thất bại | Automatic recovery chỉ áp dụng sau khi đã có connection | Thêm retry/backoff cho `newConnection()` ở startup. |
| Connection đã đóng nhưng không phục hồi | App gọi `close()`, hoặc channel đã bị đóng do lỗi AMQP | Đây là hành vi dự kiến; kiểm tra loại lỗi và tạo channel mới khi phù hợp. |
| Sau khi recover vẫn có sự kiện bị xử lý hai lần | ACK cũ không tới broker trên queue durable, hoặc publisher retry | Áp dụng idempotency theo event ID; không trông chờ recovery bảo đảm exactly-once. |

### Các câu hỏi tự kiểm tra

1. `channel.queueDeclare().getQueue()` khác gì `channel.queueDeclare("jobs.q", true, false, false, null)`?
2. Tại sao queue exclusive nên dùng tên do broker cấp khi ứng dụng có thể reconnect?
3. Java Client khôi phục các thành phần theo thứ tự nào, và tại sao phải khôi phục binding trước consumer?
4. Sau recovery, biến `String firstQueueName` còn dùng để gọi `queueDelete` được không?
5. Nếu consumer đang xử lý `OrderPaid` và mạng mất trước ACK, điều gì có thể xảy ra với queue durable so với queue exclusive?
6. Vì sao không nên gọi `basicConsume` lần nữa trong `handleRecovery`?
7. Nếu dịch vụ không được phép bỏ lỡ sự kiện trong 10 phút offline, thiết kế server-named exclusive queue có phù hợp không?

## Tài liệu tham khảo

- [RabbitMQ Java Client API Guide – Using Exchanges and Queues](https://www.rabbitmq.com/client-libraries/java-api-guide#using-exchanges-and-queues): `queueDeclare().getQueue()`, các thuộc tính mặc định và `basicConsume`.
- [RabbitMQ Java Client API Guide – Automatic Recovery From Network Failures](https://www.rabbitmq.com/client-libraries/java-api-guide#automatic-recovery-from-network-failures): các bước connection/topology recovery, giới hạn và RecoveryListener.
- [RabbitMQ Queues – Server-named Queues](https://www.rabbitmq.com/docs/queues#server-named-queues): yêu cầu tên rỗng, vòng đời queue tạm và định tuyến qua exchange.
- [RabbitMQ Queues – Avoid Temporary Queues with Well-Known Names](https://www.rabbitmq.com/docs/queues#avoid-temporary-queues-with-well-known-names): race condition của queue tự xóa có tên cố định.
- [RabbitMQ Consumers – Connection Recovery](https://www.rabbitmq.com/docs/consumers#connection-recovery): khôi phục consumers sau khi queue và binding sẵn sàng.
- [RabbitMQ Tutorials – Work Queues (Java)](https://www.rabbitmq.com/tutorials/tutorial-two-java): manual acknowledgement, delivery tags và durable queue trong mô hình công việc.

> **Ghi nhớ:** Với server-named exclusive queue, **đừng giữ tên queue cũ như địa chỉ cố định sau reconnect**. RabbitMQ có thể cấp một tên mới, còn Java Client tự phục hồi các binding và consumer đã ghi trong topology cache. Khả năng này đảm bảo **tiếp tục nhận sự kiện mới**, không bảo đảm giữ lại message nằm trong queue tạm đã mất.
